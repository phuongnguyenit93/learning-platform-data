# Kiểm soát số lần gọi gateway và tránh adapter gây N+1 qua mạng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện mẫu N+1 khi use case hoặc adapter gọi gateway bên ngoài trong vòng lặp.
- Thiết kế output port hỗ trợ truy vấn theo lô và gom các ID cần thiết trước khi gọi provider.
- Đặt giới hạn kích thước batch, xử lý kết quả thiếu và tránh fan-out không giới hạn.
- Chọn cache, request-scoped loader hoặc bounded concurrency đúng tình huống.
- Kiểm thử số lần gọi gateway, dữ liệu được gom và hành vi khi provider lỗi.

Trong Clean Architecture, application quyết định dữ liệu nào cần cho một use case; output port mô tả khả năng cần thiết; adapter chịu trách nhiệm gọi dịch vụ bên ngoài hiệu quả. Mục tiêu là tránh để chi tiết giao tiếp mạng làm số request tăng theo số entity được duyệt.

## 1. N+1 qua mạng là gì?

N+1 xuất hiện khi hệ thống thực hiện một lần lấy danh sách rồi tiếp tục gọi dịch vụ ngoài một lần cho mỗi phần tử.

Ví dụ, trang đơn hàng lấy 30 đơn từ database. Mỗi đơn có hai dòng hàng và adapter gọi Catalog API để lấy tên sản phẩm cho từng dòng:

~~~text
GET /orders                 1 lần
GET /products/p-01          1 lần
GET /products/p-02          1 lần
...
GET /products/p-60          60 lần
--------------------------------
Tổng cộng                   61 lần gọi
~~~

Đây là N+1 qua mạng. Nó giống N+1 trong ORM nhưng chi phí thường lớn hơn vì mỗi request có DNS/TLS, serialization, latency, rate limit, xác thực và khả năng lỗi từ xa.

Nếu độ trễ trung bình mỗi request là 80 ms và các request được thực hiện tuần tự, 60 lần gọi bổ sung có thể làm thời gian chờ tăng vài giây. Gọi song song không giới hạn có thể giảm thời gian chờ trong một số trường hợp, nhưng vẫn tạo 60 request, tăng tải provider và có nguy cơ chạm rate limit.

Dấu hiệu cần điều tra:

- Số request outbound tăng gần tuyến tính theo số order, item hoặc resolver được xử lý.
- Một use case gọi cùng gateway nhiều lần với các ID khác nhau.
- Log hoặc trace cho thấy nhiều span HTTP lặp lại dưới cùng một request.
- Độ trễ tăng mạnh khi kích thước danh sách tăng, dù truy vấn database vẫn nhanh.

## 2. Xác định đúng dữ liệu cần lấy trước khi gọi gateway

Trước khi thêm batch hoặc cache, hãy hỏi liệu use case có thực sự cần dữ liệu hiện tại từ provider hay không.

Ví dụ, tên sản phẩm và giá tại thời điểm đặt hàng thường là dữ liệu lịch sử. OrderLine nên lưu snapshot của tên, đơn giá và tiền tệ tại thời điểm giao dịch. Khi hiển thị hóa đơn, không nên gọi Catalog API để lấy lại tên hoặc giá hiện tại; sản phẩm có thể đã đổi tên hoặc đổi giá.

Chỉ gọi gateway khi use case thực sự cần dữ liệu bên ngoài, chẳng hạn trạng thái tồn kho hiện tại, thông tin vận chuyển mới nhất hoặc trạng thái thanh toán. Giảm một dependency không cần thiết thường tốt hơn tối ưu số lần gọi dependency đó.

Sau khi xác định nhu cầu, lập danh sách dữ liệu theo use case:

| Dữ liệu | Nguồn phù hợp | Lý do |
|---|---|---|
| Tên và giá tại thời điểm đặt hàng | Snapshot trong OrderLine | Giữ đúng lịch sử giao dịch |
| Tồn kho hiện tại | Inventory gateway | Thay đổi theo thời gian |
| Tên sản phẩm hiện tại | Catalog gateway hoặc cache | Có thể cần cập nhật theo catalog |
| Trạng thái vận đơn | Shipping gateway | Thuộc hệ thống vận chuyển |

## 3. Đặt batch capability trong output port

Không để use case gọi một phương thức lấy một ID trong vòng lặp. Nếu provider hỗ trợ API truy vấn nhiều ID, hãy biểu diễn khả năng đó trực tiếp trong output port.

Ví dụ kiểu dữ liệu application:

~~~java
package com.acme.shop.order.application.model;

import com.acme.shop.order.domain.ProductId;

public record ProductSummary(
    ProductId id,
    String name,
    boolean available
) {}
~~~

Output port:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.domain.ProductId;

import java.util.Map;
import java.util.Set;

public interface ProductCatalogPort {
    Map<ProductId, ProductSummary> findSummaries(Set<ProductId> productIds);
}
~~~

Trong ví dụ này, Order giữ một ProductId như tham chiếu đến sản phẩm bên ngoài:

~~~java
package com.acme.shop.order.domain;

public record ProductId(String value) {
    public ProductId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Product ID is required");
        }
    }
}
~~~

Port của repository và các kiểu kết quả dùng bởi use case có thể được định nghĩa như sau:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Order;
import java.util.List;

public interface OrderRepository {
    List<Order> findByCustomer(CustomerId customerId);
}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.ProductId;
import java.util.List;

public record OrderLineItem(
    ProductId productId,
    String productName,
    boolean available,
    int quantity
) {}
~~~

~~~java
package com.acme.shop.order.application;

import com.acme.shop.order.domain.OrderId;
import java.util.List;

public record OrderListItem(OrderId orderId, List<OrderLineItem> lines) {}
~~~

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.OrderListItem;
import com.acme.shop.order.domain.CustomerId;
import java.util.List;

public interface ListCustomerOrdersUseCase {
    List<OrderListItem> execute(CustomerId customerId);
}
~~~

Hợp đồng nên quy định rõ:

- Input là tập ID duy nhất; port có thể chuẩn hóa hoặc loại trùng trước khi gọi provider.
- Input rỗng trả map rỗng và không phát sinh request.
- Kết quả được lập chỉ mục theo ProductId, không phụ thuộc thứ tự response.
- ID không xuất hiện trong kết quả có nghĩa là provider không tìm thấy sản phẩm hoặc không trả sản phẩm đó; application phải xử lý trường hợp thiếu theo quy tắc use case.
- Lỗi toàn bộ batch và lỗi từng phần phải có semantics rõ ràng; không âm thầm biến lỗi provider thành sản phẩm không tồn tại.

Port thuộc application và dùng kiểu nội bộ. Không đưa URL, HTTP request, DTO hoặc enum riêng của provider vào chữ ký này.

## 4. Gom ID một lần trong use case

Use case tải danh sách đơn, thu thập các ProductId khác nhau rồi gọi port một lần:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import com.acme.shop.order.application.OrderListItem;
import com.acme.shop.order.application.OrderLineItem;
import com.acme.shop.order.application.port.in.ListCustomerOrdersUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.CustomerId;
import com.acme.shop.order.domain.Order;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public final class ListCustomerOrdersService
        implements ListCustomerOrdersUseCase {
    private final OrderRepository orders;
    private final ProductCatalogPort catalog;

    public ListCustomerOrdersService(
        OrderRepository orders,
        ProductCatalogPort catalog
    ) {
        this.orders = orders;
        this.catalog = catalog;
    }

    @Override
    public List<OrderListItem> execute(CustomerId customerId) {
        List<Order> customerOrders = orders.findByCustomer(customerId);

        Set<ProductId> productIds = customerOrders.stream()
            .flatMap(order -> order.lines().stream())
            .map(line -> line.productId())
            .collect(Collectors.toCollection(LinkedHashSet::new));

        Map<ProductId, ProductSummary> summaries = productIds.isEmpty()
            ? Map.of()
            : catalog.findSummaries(Set.copyOf(productIds));

        return customerOrders.stream()
            .map(order -> new OrderListItem(
                order.id(),
                order.lines().stream()
                    .map(line -> {
                        ProductSummary product = summaries.get(line.productId());
                        return new OrderLineItem(
                            line.productId(),
                            product == null
                                ? "Sản phẩm không còn khả dụng"
                                : product.name(),
                            product != null && product.available(),
                            line.quantity()
                        );
                    })
                    .toList()
            ))
            .toList();
    }
}
~~~

Điểm quan trọng là lời gọi findSummaries nằm ngoài vòng lặp order và line. Nếu có 30 đơn nhưng chỉ 12 sản phẩm khác nhau, use case gửi 12 ID duy nhất thay vì gọi gateway 60 lần.

Các record kết quả và repository được minh họa ở trên để làm rõ hợp đồng. Fixture của domain cần tạo Order hợp lệ trước khi chạy use case. Khi sản phẩm không có trong map, use case áp dụng chính sách đã định nghĩa, ở đây hiển thị nhãn không khả dụng. Nếu thiếu dữ liệu khiến nghiệp vụ không thể tiếp tục, use case phải trả lỗi phù hợp thay vì dùng giá trị mặc định tùy tiện.

## 5. Adapter thực hiện batch và giới hạn kích thước request

Provider thường giới hạn số ID trong một batch. Adapter phải chia tập ID thành các chunk có kích thước giới hạn, thay vì gửi một request quá lớn hoặc quay lại gọi từng ID.

Ví dụ, provider cho phép tối đa 100 ID mỗi request. Adapter dùng Spring RestClient để gọi endpoint batch:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.acme.shop.order.application.model.ProductSummary;
import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import org.springframework.web.client.RestClient;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class HttpProductCatalogAdapter implements ProductCatalogPort {
    private static final int MAX_IDS_PER_REQUEST = 100;

    private final RestClient client;

    public HttpProductCatalogAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public Map<ProductId, ProductSummary> findSummaries(
        Set<ProductId> productIds
    ) {
        if (productIds.isEmpty()) {
            return Map.of();
        }

        List<ProductId> ids = new ArrayList<>(productIds);
        ids.sort(Comparator.comparing(ProductId::value));

        Map<ProductId, ProductSummary> result = new LinkedHashMap<>();

        for (int start = 0; start < ids.size(); start += MAX_IDS_PER_REQUEST) {
            int end = Math.min(start + MAX_IDS_PER_REQUEST, ids.size());
            List<String> chunk = ids.subList(start, end).stream()
                .map(ProductId::value)
                .toList();

            ProviderBatchResponse response = client.post()
                .uri("/v1/products:batchGet")
                .body(new ProviderBatchRequest(chunk))
                .retrieve()
                .body(ProviderBatchResponse.class);

            if (response == null || response.items() == null) {
                throw new ProviderContractException(
                    "Provider returned an empty batch response"
                );
            }

            Set<String> requestedIds = Set.copyOf(chunk);
            Set<String> seenIds = new HashSet<>();
            for (ProviderProduct item : response.items()) {
                if (item == null || item.id() == null || item.id().isBlank()
                        || item.name() == null || item.name().isBlank()
                        || item.status() == null || item.status().isBlank()) {
                    throw new ProviderContractException(
                        "Provider returned an incomplete product"
                    );
                }
                if (!requestedIds.contains(item.id()) || !seenIds.add(item.id())) {
                    throw new ProviderContractException(
                        "Provider returned an unexpected or duplicate product ID"
                    );
                }
                if (!Set.of("ACTIVE", "INACTIVE").contains(item.status())) {
                    throw new ProviderContractException(
                        "Provider returned an unknown product status"
                    );
                }

                ProductId id = new ProductId(item.id());
                ProductSummary summary = new ProductSummary(
                    id,
                    item.name(),
                    "ACTIVE".equals(item.status())
                );
                result.put(id, summary);
            }
        }

        return Map.copyOf(result);
    }
}
~~~

Adapter chuyển lỗi hợp đồng thành exception riêng:

~~~java
package com.acme.shop.order.adapter.out.catalog;

public final class ProviderContractException extends RuntimeException {
    public ProviderContractException(String message) {
        super(message);
    }
}
~~~

DTO chỉ thuộc adapter:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

record ProviderBatchRequest(
    @JsonProperty("product_ids") List<String> productIds
) {}

record ProviderBatchResponse(List<ProviderProduct> items) {}

record ProviderProduct(
    String id,
    String name,
    String status
) {}
~~~

Ví dụ giả định provider trả về mỗi sản phẩm đúng một lần và ID luôn hợp lệ. Adapter thực tế cần xác thực response: ID không rỗng, tên có định dạng hợp lệ, status được hiểu theo chính sách an toàn. Nếu response chứa ID không thuộc batch đã gửi hoặc có ID trùng, cần từ chối hoặc ghi nhận lỗi hợp đồng theo semantics đã thống nhất; không để dữ liệu ngoài ý muốn ghi đè kết quả.

Với n ID khác nhau và giới hạn b ID mỗi request, số lần gọi HTTP tối đa là:

\[
\left\lceil \frac{n}{b} \right\rceil
\]

Nếu có 235 ID và giới hạn 100, adapter gọi 3 request. Khi không có ID, adapter gọi 0 request. Đây là số lần gọi theo batch, không phải số lần gọi theo từng sản phẩm.

## 6. Nếu provider không hỗ trợ batch API

Không phải nhà cung cấp nào cũng có endpoint truy vấn theo lô. Hãy phân biệt các kỹ thuật:

| Kỹ thuật | Giảm số request? | Tác dụng chính |
|---|---|---|
| Bulk endpoint | Có | Một request trả nhiều tài nguyên |
| Gom ID và loại trùng | Có nếu dùng endpoint batch | Tránh gửi cùng ID nhiều lần |
| Request-scoped DataLoader | Có khi backend hỗ trợ batch; nếu không thì chủ yếu deduplicate | Gom các lần load trong cùng request, tránh gọi lặp cùng key |
| Cache | Có với dữ liệu đã có trong cache | Tránh gọi lại dữ liệu còn hiệu lực |
| Bounded concurrency | Không | Giới hạn số request đồng thời và thời gian chờ |
| Circuit breaker | Không trực tiếp | Ngăn tiếp tục gọi provider đang lỗi |

Nếu provider chỉ có endpoint lấy một sản phẩm, có thể dùng bounded concurrency để giảm thời gian chờ, nhưng số request vẫn là N. Đừng mô tả việc chạy 100 request song song là đã loại bỏ N+1; nó chỉ thay đổi cách tạo tải.

Trong trường hợp đó:

- Dùng semaphore hoặc concurrency limiter để giới hạn số request đang chạy.
- Đặt timeout cho từng request và deadline tổng của use case.
- Giới hạn retry; không retry vô hạn khi provider chậm.
- Deduplicate ID trước khi gọi, để hai order dùng cùng sản phẩm không tạo hai request.
- Cache dữ liệu có thể tái sử dụng với TTL và invalidation phù hợp.
- Trao đổi với provider về bulk endpoint nếu use case thường xuyên cần nhiều tài nguyên.

Với GraphQL, DataLoader có thể gom các key được resolver yêu cầu trong cùng một request thành một lần dispatch. DataLoader phải có scope theo request để tránh rò dữ liệu giữa người dùng hoặc tenant. Nếu batch function bên dưới vẫn gọi provider từng ID, số HTTP request chưa giảm; cần batch endpoint hoặc adapter tối ưu tương ứng.

## 7. Cache hỗ trợ batching, không thay thế hợp đồng batch

Cache hữu ích khi cùng một sản phẩm được đọc nhiều lần trong khoảng thời gian ngắn. Có thể đặt cache decorator bên ngoài adapter hoặc dùng cache chuyên biệt cho dữ liệu catalog.

Một số quy tắc:

- Cache theo ProductId và thêm tenant, locale hoặc currency vào key nếu kết quả phụ thuộc các thuộc tính đó.
- Đặt TTL dựa trên mức độ thay đổi và yêu cầu freshness.
- Có invalidation khi nhận event cập nhật catalog nếu cần dữ liệu mới nhanh.
- Không cache lỗi timeout hoặc response sai schema như thể đó là dữ liệu hợp lệ.
- Không dùng cache dùng chung để lưu quyết định authorization cá nhân nếu chưa có chiến lược phân tách key và thu hồi quyền.
- Cache miss vẫn nên gom các key còn thiếu thành một batch, không quay về gọi từng key.

Ví dụ: trong một trang có 40 dòng hàng nhưng chỉ 8 sản phẩm khác nhau, cache có thể cung cấp 3 sản phẩm; adapter chỉ cần batch 5 ID còn thiếu. Cách làm này vừa tận dụng cache vừa giữ số request có giới hạn.

## 8. Kiểm thử để ngăn N+1 quay trở lại

### Unit test use case: xác minh số lần gọi port

Dùng mock hoặc fake để xác minh use case gọi port một lần với tập ID đã loại trùng. OrderFixtures là factory test của dự án, tạo aggregate hợp lệ theo domain:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.port.out.ProductCatalogPort;
import com.acme.shop.order.domain.ProductId;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.CustomerId;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.Map;
import java.util.Set;

import static org.mockito.ArgumentMatchers.anySet;
import static org.mockito.Mockito.*;

final class ListCustomerOrdersServiceTest {
    private static final CustomerId CUSTOMER_ID = new CustomerId("c-1");

    @Test
    void loadsDistinctProductsWithOneBatchCall() {
        var orders = List.of(
            OrderFixtures.withProducts("o-1", "p-1", "p-2"),
            OrderFixtures.withProducts("o-2", "p-1", "p-3")
        );

        var repository = mock(OrderRepository.class);
        when(repository.findByCustomer(CUSTOMER_ID)).thenReturn(orders);

        var catalog = mock(ProductCatalogPort.class);
        when(catalog.findSummaries(anySet())).thenReturn(Map.of());

        var service = new ListCustomerOrdersService(repository, catalog);
        service.execute(CUSTOMER_ID);

        verify(catalog, times(1)).findSummaries(Set.of(
            new ProductId("p-1"),
            new ProductId("p-2"),
            new ProductId("p-3")
        ));
    }

    @Test
    void doesNotCallCatalogWhenThereAreNoOrders() {
        var repository = mock(OrderRepository.class);
        when(repository.findByCustomer(CUSTOMER_ID)).thenReturn(List.of());
        var catalog = mock(ProductCatalogPort.class);

        new ListCustomerOrdersService(repository, catalog).execute(CUSTOMER_ID);

        verifyNoInteractions(catalog);
    }
}
~~~

Test đầu tiên bảo vệ số lần gọi theo use case và chứng minh ID trùng được loại bỏ. Test thứ hai ngăn một request batch vô ích khi không có dữ liệu cần bổ sung.

### Contract test adapter: xác minh số request HTTP

Với WireMock, stub endpoint batch và xác minh adapter chỉ gửi một request cho một tập ID nhỏ hơn giới hạn:

~~~java
package com.acme.shop.order.adapter.out.catalog;

import com.acme.shop.order.domain.ProductId;
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class HttpProductCatalogAdapterTest {
    private WireMockServer provider;
    private HttpProductCatalogAdapter adapter;

    @BeforeEach
    void setUp() {
        provider = new WireMockServer(options().dynamicPort());
        provider.start();
        var client = RestClient.builder()
            .baseUrl(provider.baseUrl())
            .build();
        adapter = new HttpProductCatalogAdapter(client);
    }

    @AfterEach
    void tearDown() {
        provider.stop();
    }

    @Test
    void sendsOneBatchRequestForSeveralProductIds() {
        provider.stubFor(post(urlEqualTo("/v1/products:batchGet"))
            .willReturn(okJson("""
                {
                  "items": [
                    {"id":"p-1","name":"Keyboard","status":"ACTIVE"},
                    {"id":"p-2","name":"Mouse","status":"ACTIVE"}
                  ]
                }
                """)));

        var result = adapter.findSummaries(Set.of(
            new ProductId("p-1"),
            new ProductId("p-2")
        ));

        assertEquals(2, result.size());
        provider.verify(1, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ).withRequestBody(equalToJson("""
            {"product_ids":["p-1","p-2"]}
            """)));
    }

    @Test
    void returnsEmptyMapWithoutCallingProviderForNoIds() {
        var result = adapter.findSummaries(Set.of());

        assertTrue(result.isEmpty());
        provider.verify(0, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ));
    }

    @Test
    void chunksTwoHundredAndOneIdsIntoThreeRequests() {
        provider.stubFor(post(urlEqualTo("/v1/products:batchGet"))
            .willReturn(okJson("{\"items\": []}")));

        Set<ProductId> ids = IntStream.range(0, 201)
            .mapToObj(index -> new ProductId("p-" + index))
            .collect(Collectors.toSet());

        adapter.findSummaries(ids);

        provider.verify(3, postRequestedFor(
            urlEqualTo("/v1/products:batchGet")
        ));
    }
}
~~~

Cần có test chunking: với 201 ID và giới hạn 100, adapter phải phát sinh đúng 3 request; với 100 ID phải phát sinh 1 request. Cũng cần kiểm tra response thiếu ID, ID lạ, status chưa biết, response rỗng và lỗi HTTP. Các trường hợp này chứng minh adapter tuân thủ hợp đồng thay vì chỉ tối ưu happy path.

### Kiểm thử hiệu năng và quan sát production

Unit test bảo vệ số lần gọi trong một use case; integration test xác minh HTTP thật theo contract. Ở production, theo dõi:

- Số lần gọi gateway trên mỗi use case hoặc trace.
- Batch size trung bình, p95 và tỷ lệ batch đạt giới hạn.
- Số ID duy nhất so với tổng số ID được yêu cầu.
- Cache hit/miss, timeout, retry và lỗi provider.
- Thời gian use case theo kích thước danh sách đầu vào.

Một chỉ số hữu ích là gateway_calls_per_use_case. Nếu số này tăng gần tuyến tính theo số order hoặc product, hãy kiểm tra lại vòng lặp và resolver. Đừng chỉ nhìn tổng request mỗi phút vì lưu lượng người dùng tăng cũng làm chỉ số đó tăng.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi gateway trong vòng lặp entity | N+1 request và latency tăng theo kích thước danh sách | Gom ID rồi gọi batch port |
| Chỉ chạy song song N request | Vẫn tạo N request và có thể vượt rate limit | Ưu tiên bulk API; nếu không có, giới hạn concurrency |
| Để provider DTO trong application | Schema ngoài lan vào use case | Map qua adapter và output port |
| Không giới hạn batch size | Request quá lớn, timeout hoặc provider từ chối | Chunk theo giới hạn đã công bố |
| Không loại ID trùng | Lấy cùng dữ liệu nhiều lần | Dùng Set hoặc distinct trước khi gọi |
| Giả định response luôn đủ mọi ID | Thiếu dữ liệu gây null hoặc kết quả sai | Quy định semantics cho ID không có trong response |
| Cache không xét tenant/locale | Trả dữ liệu của ngữ cảnh khác | Thiết kế cache key đầy đủ |
| Dùng dữ liệu catalog hiện tại cho hóa đơn cũ | Mất tính chính xác lịch sử | Lưu snapshot tại thời điểm giao dịch |

## 10. Checklist review

- [ ] Use case xác định rõ dữ liệu ngoài thực sự cần, không gọi gateway để lấy lại snapshot lịch sử.
- [ ] Output port hỗ trợ batch nếu nghiệp vụ thường cần nhiều tài nguyên.
- [ ] Use case thu thập và loại ID trùng trước khi gọi port.
- [ ] Không gọi gateway trong vòng lặp entity hoặc resolver.
- [ ] Adapter chunk theo giới hạn provider và trả kết quả được lập chỉ mục theo ID.
- [ ] Quy tắc xử lý ID thiếu, ID lạ, enum mới và lỗi từng phần được xác định.
- [ ] Nếu không có batch endpoint, concurrency, timeout và retry có giới hạn.
- [ ] Cache key, TTL và invalidation phù hợp với tenant và freshness.
- [ ] Unit test xác minh số lần gọi port; adapter test xác minh số request HTTP.
- [ ] Telemetry theo dõi số lần gọi, batch size, latency và lỗi theo use case.

## 11. Bài tập vận dụng

Một màn hình lịch sử mua hàng hiển thị 25 đơn. Mỗi đơn trung bình có 3 dòng hàng. Hiện tại use case tải danh sách đơn rồi gọi Catalog API một lần cho từng dòng. Có 75 dòng nhưng chỉ 18 ProductId khác nhau. Provider mới hỗ trợ endpoint batch tối đa 10 ID mỗi request.

Hãy đề xuất cách tái cấu trúc theo Clean Architecture.

Trong bài làm:

1. Xác định phần dữ liệu nào nên lưu snapshot trong OrderLine và phần nào cần lấy từ Catalog hiện tại.
2. Thiết kế ProductCatalogPort để nhận tập ID và trả map theo ProductId.
3. Mô tả cách use case thu thập 18 ID duy nhất và gọi port ngoài vòng lặp.
4. Tính số request HTTP cần thiết khi adapter chia batch tối đa 10 ID.
5. Đề xuất unit test xác minh một lần gọi port, contract test xác minh số request và test xử lý sản phẩm bị thiếu.
6. Nêu cách xử lý nếu provider chỉ hỗ trợ API đơn lẻ, và giải thích vì sao bounded concurrency không loại bỏ N+1.

Thiết kế tốt phải kiểm soát được số lần gọi gateway theo số batch, giữ hợp đồng nội bộ độc lập với provider và chứng minh bằng test rằng việc thêm nhiều order không làm adapter phát sinh một request cho mỗi dòng hàng.
