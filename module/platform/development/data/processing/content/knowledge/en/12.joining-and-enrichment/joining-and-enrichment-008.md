# Giới hạn tra cứu dịch vụ ngoài theo từng bản ghi

> **Chương:** Ghép và làm giàu  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp với Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán và quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi, kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao gọi dịch vụ ngoài **mỗi bản ghi một lần** có thể tạo vấn đề *N+1 lookups*, gây độ trễ, tắc nghẽn và chi phí cao.
2. Phân biệt **số bản ghi**, **số khóa tra cứu duy nhất**, **số lượt gọi API**, **giới hạn đồng thời** và **giới hạn tốc độ**.
3. Thiết kế các phương án giảm lượt gọi: lọc sớm có điều kiện, trích khóa duy nhất, API batch, cache, hợp nhất yêu cầu trùng và join với dữ liệu tham chiếu nội bộ.
4. Viết Java 17 để làm giàu tập đơn hàng có nhiều khóa khách hàng trùng bằng batch lookup, giữ thứ tự và kiểm chứng đầu ra với cách gọi theo từng bản ghi.
5. Xử lý rõ trường hợp khóa không tồn tại, lỗi timeout, đáp ứng thiếu một phần, retry, giới hạn tải, circuit breaker và bản ghi đến muộn.
6. Đánh giá tính đúng và hiệu quả của chiến lược trong batch, streaming và xử lý phân tán, gồm kiểm soát thời gian hiệu lực của dữ liệu tham chiếu.

## 2. Làm giàu dữ liệu bằng dịch vụ ngoài là gì?

Giả sử nguồn có đơn hàng `Order(orderId, customerId, status, amountVnd)`. Báo cáo cần thêm `customerTier` (hạng khách hàng) do một dịch vụ hồ sơ khách hàng cung cấp. Công đoạn làm giàu có thể được hình dung:

```mermaid
flowchart LR
    S[(Đơn hàng)] --> V["Validate + chuẩn hóa"]
    V --> F["Lọc đơn cần báo cáo"]
    F --> E["Tra cứu hồ sơ khách hàng"]
    P[("Customer Profile API")] --> E
    E --> G["EnrichedOrder"]
    G --> A["groupBy(tier) + sum(amount)"]
    A --> K[(Sink báo cáo)]
    V -->|Sai schema| Q[(Quarantine)]
    E -->|Không thể làm giàu| R[(Retry / sink lỗi)]
```

Khi `customerId` là khóa dùng chung giữa đơn hàng và bảng khách hàng, đây là một **join theo khóa**. Nếu thông tin khách hàng đã ở trong một `Map`, database hoặc snapshot có thể đọc cục bộ thì join thường rẻ. Nếu phải gọi HTTP/gRPC hoặc một dịch vụ qua mạng cho **mỗi** đơn, chi phí truy cập ngoài có thể lớn hơn nhiều so với parse, filter hay `map` trong Java.

Ví dụ năm đơn có khóa khách hàng lần lượt:

```text
c-01, c-02, c-01, c-03, c-02
```

Một vòng lặp gọi `GET /customers/{id}` năm lần trong khi chỉ có **ba khóa khác nhau**. Nếu dịch vụ hỗ trợ lấy nhiều ID trong một request, có thể chỉ cần hai lần gọi khi giới hạn mỗi request là hai khóa; nếu có snapshot đã chuẩn bị sẵn, số lượt gọi từ vòng xử lý đơn có thể bằng 0.

Điểm quan trọng: tối ưu không chỉ là “gọi nhanh hơn”, mà là **không tạo những lượt tra cứu không cần thiết mà vẫn giữ đúng ý nghĩa dữ liệu**.

## 3. Vấn đề N+1 và chi phí thực tế

Một đoạn code tự nhiên nhưng dễ tạo điểm nghẽn:

```java
for (Order order : orders) {
    CustomerProfile profile =
        profileClient.getByCustomerId(order.customerId());
    write(enrich(order, profile));
}
```

Nếu có `N` đơn hàng và mỗi lần lặp tạo một request, tổng số request là `N`. Cụm từ *N+1* xuất phát từ mẫu quen thuộc “một lượt lấy danh sách cha, sau đó N lượt lấy thông tin liên quan”; trong pipeline, ngay cả khi không có “+1” vẫn có **N remote lookups**.

Đặt:

- `N`: số bản ghi nguồn cần làm giàu.
- `U`: số khóa tra cứu **duy nhất** sau chuẩn hóa và lọc hợp lệ.
- `B`: số khóa tối đa trong một yêu cầu batch.
- `L`: độ trễ trung bình/điển hình một request theo bối cảnh đang đo.

Trong tình huống lý tưởng chỉ tính chi phí mạng tuần tự:

| Phương án | Số lượt gọi tra cứu gần đúng | Đặc điểm |
|---|---:|---|
| Gọi mỗi bản ghi | `N` | Dễ code nhưng nhiều request trùng |
| Tra cứu từng khóa duy nhất | `U` | Giảm nếu nhiều bản ghi chung khóa |
| Tra cứu khóa duy nhất theo batch | `ceil(U / B)` | Giảm thêm nếu API thực sự hỗ trợ batch |
| Cache đã được làm nóng hoàn toàn | Gần 0 request cho các khóa đã có | Phải quản lý TTL, sai lệch dữ liệu và phạm vi cache |
| Join với snapshot cục bộ | 0 request mạng **trong vòng xử lý từng bản ghi** | Có chi phí đồng bộ snapshot, bộ nhớ và nhất quán |

Với `N = 1.000.000`, `U = 20.000`, `B = 500`, số lượt gọi có thể từ **1.000.000** xuống **40** nếu toàn bộ các khóa duy nhất được gom và API đáp ứng đầy đủ. Đây là so sánh lượt gọi về mặt mô hình; không phải dự báo tốc độ thực tế vì response batch lớn hơn, giới hạn payload, tốc độ xử lý và mức song song thay đổi.

**Độ trễ, thông lượng và chi phí API là ba vấn đề riêng:** số request ít hơn thường giảm chi phí cố định, nhưng một response lớn có thể tốn CPU parse và bộ nhớ, làm tăng thời gian chờ của bản ghi đầu tiên. Một kế hoạch tốt cần đo đồng thời request count, response bytes, p95 latency và độ trễ của pipeline.

## 4. Trước khi tối ưu: xác định hợp đồng làm giàu

Không nên biến việc gọi API thành một `Map.get` nếu chưa giải quyết những câu hỏi nghiệp vụ:

| Câu hỏi | Ví dụ quy tắc cần ghi rõ |
|---|---|
| Khóa tra cứu là gì? | `(tenantId, customerId)`, không chỉ `customerId` nếu ID có thể trùng giữa các tenant |
| Chuẩn hóa khóa ra sao? | Bỏ khoảng trắng/đổi hoa thường **chỉ khi hợp đồng cho phép** |
| Trường làm giàu nào bắt buộc? | `tier` có bắt buộc để xuất báo cáo không? |
| Không tìm thấy khóa nghĩa là gì? | `404/NOT_FOUND` hợp lệ về mặt dữ liệu hay lỗi cần điều tra? |
| Dịch vụ lỗi có được gán `UNKNOWN` không? | Thường **không**: lỗi mạng khác với khách hàng không tồn tại |
| Dữ liệu tham chiếu thuộc thời điểm nào? | Hạng khách hàng hiện tại hay hạng tại thời điểm đơn phát sinh? |
| Một khóa có thể cho nhiều bản ghi không? | Nếu tra cứu trả lịch sử, cần chọn bản hiệu lực hoặc thiết kế join một-nhiều |
| Đầu ra có giữ thứ tự đơn đầu vào không? | Các bản ghi cần giữ encounter order hay có thể phát theo lúc hoàn thành? |
| Khi retry có làm phát trùng xuống sink không? | Cần khóa ghi idempotent, checkpoint và version |
| Đầu vào có thông tin nhạy cảm không? | Không log thông tin cá nhân/credential tùy tiện |

Đặc biệt, **cache theo mỗi `customerId` hiện tại** không nhất thiết đúng với yêu cầu “hạng khách hàng **tại thời điểm mua hàng**”. Nếu dữ liệu có thời gian hiệu lực, cần tra cứu *as-of* theo `eventTime`, `validFrom/validTo` hoặc snapshot/version đúng hợp đồng.

## 5. Chiến lược 1: không làm giàu các bản ghi không cần thiết

Nếu một báo cáo chỉ dùng đơn `PAID`, nên cân nhắc đặt điều kiện `PAID` trước công đoạn tra cứu hồ sơ:

```java
var selected = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .toList();

// Chỉ làm giàu các đơn PAID cho nhánh báo cáo doanh thu.
```

Việc này **chỉ an toàn khi** trạng thái đã được chuẩn hóa, điều kiện lọc không phụ thuộc hồ sơ khách hàng và các nhánh còn lại (audit, thống kê `PENDING`, validation, sink lỗi) không bị cắt mất. Nếu cần xác thực mọi `customerId` bất kể trạng thái, lọc trước tra cứu có thể làm thay đổi báo cáo chất lượng dữ liệu.

Phân biệt:

- **Lọc nghiệp vụ:** bản ghi hợp lệ không thuộc mục tiêu nhánh này, có thể bỏ qua tra cứu tốn kém cho chính nhánh đó.
- **Validation:** bản ghi sai hợp đồng nguồn vẫn phải đi vào luồng lỗi phù hợp.
- **Routing:** bản ghi có thể cần gửi sang nhiều sink; tối ưu một nhánh không được phá các nhánh khác.

Đừng tự động đẩy điều kiện lọc lên trước một join nếu điều kiện thực sự phụ thuộc dữ liệu từ join. Ví dụ `customerTier == GOLD` không thể kiểm tra trước khi có tier, trừ khi đã có nguồn khác cung cấp cùng dữ liệu.

## 6. Chiến lược 2: tra cứu các khóa duy nhất, không lặp lại từng bản ghi

Với một tập đơn hữu hạn, có thể trích khóa từ các đơn cần làm giàu và loại trùng theo **khóa tra cứu đã chuẩn hóa**:

```java
List<String> uniqueCustomerIds = selected.stream()
    .map(Order::customerId)
    .distinct()
    .toList();
```

`List.stream()` có encounter order, nên `distinct()` giữ khóa ở lần xuất hiện đầu. Nếu cần thứ tự gọi API xác định, đây là một lợi ích; nếu dịch vụ batch yêu cầu thứ tự khác, có thể sắp khóa **sau khi** đã chốt ngữ nghĩa.

Sau khi nhận kết quả tra cứu:

```java
Map<String, CustomerProfile> profiles = fetchProfiles(uniqueCustomerIds);

List<EnrichedOrder> enriched = selected.stream()
    .map(order -> {
        CustomerProfile profile = profiles.get(order.customerId());
        return merge(order, profile);
    })
    .toList();
```

Đây là **join nhiều-một** giữa mỗi đơn và một hồ sơ duy nhất, không phải join một-một của toàn bộ hai tập. Thứ tự đầu ra có thể giữ theo `selected` nếu `map` không làm thay đổi encounter order, khác với việc duyệt `profiles.values()` vốn chỉ có thứ tự theo cấu trúc Map.

**Chi phí bộ nhớ:** map tra cứu giữ khoảng `O(U)` hồ sơ, ngoài bộ nhớ nguồn `O(N)` nếu ứng dụng đã giữ tất cả đơn trong List. Khi nguồn lớn hoặc vô hạn, không nên tích lũy tất cả khóa mãi mãi; dùng lô có giới hạn, cache có chính sách lưu giữ hoặc snapshot/state store tùy bài toán.

## 7. Chiến lược 3: batch lookup với giới hạn số ID và số byte

Nếu API hỗ trợ `POST /customer-profiles:batchGet` trả hồ sơ của nhiều ID trong một lần gọi, có thể chia tập khóa duy nhất thành những lô không vượt giới hạn:

```text
unique keys = [c-01, c-02, c-03, c-04, c-05]
maxKeysPerCall = 2

Request 1: [c-01, c-02]
Request 2: [c-03, c-04]
Request 3: [c-05]  ← lô cuối không đủ kích thước vẫn phải gửi
```

Một API batch tốt nên xác định:

1. `maxKeysPerCall` và **max request/response bytes**; nhiều ID có chuỗi rất dài vẫn có thể vượt payload limit.
2. Cách ánh xạ phản hồi về **ID**, không dựa vào thứ tự mảng phản hồi nếu dịch vụ không cam kết.
3. Hành vi với **ID trùng**, ID không tồn tại, bản ghi lỗi riêng lẻ và batch lỗi toàn bộ.
4. Cách phân trang/continuation nếu kết quả trả về chưa đầy đủ; có thể có giới hạn kích thước response.
5. Giới hạn tốc độ, timeout và chính sách retry; một batch lớn bị lỗi có thể cần chia nhỏ.
6. Quy tắc snapshot/version để không nhận hồ sơ ở những thời điểm hiệu lực không nhất quán.

`Batch lookup` không phải là gửi đồng thời B request đơn lẻ; nó là **một request hỗ trợ nhiều khóa**. Nếu dịch vụ không có API batch, vẫn có thể giảm lượt gọi bằng cache hoặc chuyển dữ liệu tham chiếu sang nơi join cục bộ.

## 8. Ví dụ Java 17 hoàn chỉnh: giảm 4 lượt gọi xuống 2

Ví dụ dưới đây dùng **dịch vụ giả lập** có hợp đồng `fetchBatch` để tập trung vào chiến lược; chương trình chạy được bằng Java 17 mà **không cần HTTP thật**. Đầu vào có năm đơn, một đơn `PENDING` được loại khỏi **nhánh báo cáo doanh thu** sau validation; bốn đơn `PAID` còn lại có **ba** `customerId` duy nhất. Giới hạn mỗi batch là **2** khóa.

Để phép so sánh công bằng, cách ngây thơ và cách tối ưu gọi vào **cùng một danh mục hồ sơ bất biến**, và thứ tự đầu ra phải bằng nhau.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class BoundedEnrichmentExample {
    enum Status { PAID, PENDING, FAILED }

    record Order(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record CustomerProfile(String customerId, String tier) {}
    record EnrichedOrder(Order order, String customerTier) {}

    interface ProfileService {
        // Trả profile theo key; ID không có trong danh mục bị lược bỏ.
        // Lỗi dịch vụ phải ném exception, không được giả thành "không tìm thấy".
        Map<String, CustomerProfile> fetchBatch(List<String> customerIds);
    }

    static final class FakeProfileService implements ProfileService {
        private final Map<String, CustomerProfile> source;
        private final int maxBatchSize;
        private int requestCount;

        FakeProfileService(
                Map<String, CustomerProfile> source, int maxBatchSize) {
            if (maxBatchSize <= 0) {
                throw new IllegalArgumentException("maxBatchSize > 0");
            }
            this.source = Map.copyOf(source);
            this.maxBatchSize = maxBatchSize;
        }

        @Override
        public Map<String, CustomerProfile> fetchBatch(
                List<String> customerIds) {
            if (customerIds.isEmpty()
                    || customerIds.size() > maxBatchSize) {
                throw new IllegalArgumentException("BATCH_LIMIT");
            }
            requestCount++;
            Map<String, CustomerProfile> result = new HashMap<>();
            for (String id : customerIds) {
                CustomerProfile profile = source.get(id);
                if (profile != null) {
                    result.put(id, profile);
                }
            }
            return result;
        }

        int requestCount() {
            return requestCount;
        }
    }

    // Quy tắc bài học: profile thực sự không tồn tại -> tier UNKNOWN.
    // Trong hệ thống thật, phải phân biệt NOT_FOUND và lỗi dịch vụ.
    static EnrichedOrder merge(
            Order order, CustomerProfile profile) {
        String tier = profile == null ? "UNKNOWN" : profile.tier();
        return new EnrichedOrder(order, tier);
    }

    // Phương án N+1: mỗi đơn gọi service một lần.
    static List<EnrichedOrder> perRecord(
            List<Order> orders, ProfileService service) {
        List<EnrichedOrder> out = new ArrayList<>();
        for (Order order : orders) {
            CustomerProfile profile = service
                .fetchBatch(List.of(order.customerId()))
                .get(order.customerId());
            out.add(merge(order, profile));
        }
        return List.copyOf(out);
    }

    // Phương án 2 bước: lấy khóa duy nhất -> gọi API theo lô -> join.
    static List<EnrichedOrder> batched(
            List<Order> orders,
            ProfileService service,
            int maxKeysPerCall) {
        if (maxKeysPerCall <= 0) {
            throw new IllegalArgumentException("maxKeysPerCall > 0");
        }
        List<String> uniqueIds = orders.stream()
            .map(Order::customerId)
            .distinct()
            .toList();

        Map<String, CustomerProfile> byId = new HashMap<>();
        for (int start = 0; start < uniqueIds.size();
                start += maxKeysPerCall) {
            int end = Math.min(start + maxKeysPerCall, uniqueIds.size());
            List<String> batch = uniqueIds.subList(start, end);
            byId.putAll(service.fetchBatch(batch));
        }

        return orders.stream()
            .map(order -> merge(order, byId.get(order.customerId())))
            .toList();
    }

    public static void main(String[] args) {
        List<Order> all = List.of(
            new Order("o-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Order("o-02", "c-02", Status.PENDING,
                new BigDecimal("50000")),
            new Order("o-03", "c-01", Status.PAID,
                new BigDecimal("30000")),
            new Order("o-04", "c-03", Status.PAID,
                new BigDecimal("70000")),
            new Order("o-05", "c-02", Status.PAID,
                new BigDecimal("10000"))
        );

        Map<String, CustomerProfile> catalog = Map.of(
            "c-01", new CustomerProfile("c-01", "GOLD"),
            "c-02", new CustomerProfile("c-02", "SILVER"),
            "c-03", new CustomerProfile("c-03", "BASIC")
        );

        // Giả định tất cả Order đã được validate/normalize ở stage trước.
        List<Order> paid = all.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        FakeProfileService baselineService =
            new FakeProfileService(catalog, 2);
        FakeProfileService optimizedService =
            new FakeProfileService(catalog, 2);

        List<EnrichedOrder> baseline = perRecord(
            paid, baselineService);
        List<EnrichedOrder> optimized = batched(
            paid, optimizedService, 2);

        if (!baseline.equals(optimized)) {
            throw new AssertionError("ENRICHMENT_CHANGED_RESULT");
        }
        Map<String, BigDecimal> byTier = optimized.stream()
            .collect(Collectors.toMap(
                EnrichedOrder::customerTier,
                row -> row.order().amountVnd(),
                BigDecimal::add
            ));

        System.out.println("Paid records: " + paid.size());
        System.out.println("Per-record calls: "
            + baselineService.requestCount());
        System.out.println("Batch calls: "
            + optimizedService.requestCount());
        System.out.println("Same ordered result: "
            + baseline.equals(optimized));
        new TreeMap<>(byTier).forEach((tier, amount) ->
            System.out.println(tier + ": " + amount.toPlainString()));
    }
}
```

Kết quả kỳ vọng:

```text
Paid records: 4
Per-record calls: 4
Batch calls: 2
Same ordered result: true
BASIC: 70000
GOLD: 150000
SILVER: 10000
```

### Điểm cần đọc kỹ trong ví dụ

- `filter(PAID)` loại một đơn không thuộc **nhánh báo cáo này**, vì quy tắc nghiệp vụ chỉ yêu cầu doanh thu `PAID`.
- `distinct()` giảm bốn đơn cần làm giàu thành ba khóa: `c-01`, `c-03`, `c-02`. Với batch size 2, cần hai lượt gọi.
- Bản đồ `byId` giữ một hồ sơ cho mỗi khóa, sau đó `map` trên `orders` để giữ **thứ tự đơn hàng gốc** và tái sử dụng hồ sơ cho các đơn chung khách hàng.
- Hai phiên bản dùng hai service giả lập độc lập để đo số lượt gọi không lẫn nhau. Trong dịch vụ thực, cần đo thêm thời gian, payload, retry và lỗi.
- `HashMap` không cam kết thứ tự duyệt; điều này **không ảnh hưởng** vì mã xuất kết quả theo `orders.stream()`, không duyệt `byId.values()`.
- Quy tắc `UNKNOWN` trong hàm `merge` chỉ áp dụng cho một **missing key được service trả về thành công** theo hợp đồng minh họa. Trả timeout/HTTP 500/429 thành `UNKNOWN` sẽ che lỗi vận hành và làm sai báo cáo.
- `batched` là ví dụ cho **tập dữ liệu hữu hạn đã nằm trong List**, chưa phải triển khai streaming giữ bộ nhớ giới hạn. Với nguồn lớn, cần dùng bộ đệm lô, cache giới hạn dung lượng hoặc một join cục bộ.

## 9. Chiến lược 4: cache, negative cache và hợp nhất yêu cầu đồng thời

API batch không phải lựa chọn duy nhất. Nếu nhiều đơn xuất hiện vào các thời điểm khác nhau với cùng `customerId`, **cache theo khóa** có thể tránh gọi lại trong những lô khác nhau:

| Kiểu cache | Lợi ích | Rủi ro / ràng buộc |
|---|---|---|
| Cache **trong một lô** | Tránh tra cứu cùng khóa nhiều lần trong lô | Không tái sử dụng giữa các lô |
| Cache **theo job** | Giảm request xuyên các chunk của job batch | Tốn bộ nhớ theo số khóa, cần policy làm mới |
| Cache **có TTL và giới hạn dung lượng** | Hữu ích cho luồng dài hạn | Dữ liệu có thể cũ; bản ghi bị eviction cần tra cứu lại |
| Cache kết quả **NOT_FOUND** (*negative cache*) | Tránh lặp lại tra cứu khóa thật sự không tồn tại | Không cache vô hạn vì đối tượng có thể được tạo sau |
| **Single-flight** theo khóa | Nhiều tác vụ đồng thời cùng tra cứu một khóa chia sẻ một request đang chạy | Phải xử lý khi future lỗi và xóa state chờ đúng lúc |
| **Reference snapshot**/local lookup | Đọc cục bộ, tránh API request từng record | Chi phí tải snapshot, version, memory và thời điểm hiệu lực |

**Cache key** phải chứa mọi thuộc tính ảnh hưởng kết quả: có thể gồm `tenantId`, `customerId`, `profileVersion`, `effectiveDate`, locale hoặc quyền truy cập. Chỉ dùng mỗi `customerId` khi dịch vụ đa tenant có thể làm rò rỉ dữ liệu và trả nhầm hồ sơ.

### Cache hit không đồng nghĩa với tính đúng

Một profile cập nhật từ `SILVER` lên `GOLD` lúc 10:00. Báo cáo “hạng hiện tại” cần dữ liệu mới khi chính sách yêu cầu; cache TTL 24 giờ có thể trả `SILVER` sai. Ngược lại, báo cáo “hạng tại thời điểm mua” cần tra cứu snapshot lịch sử, không phải luôn trả `GOLD` hiện tại.

Khi có khả năng sửa nguồn, định nghĩa chính sách cache theo **độ mới chấp nhận được** hoặc theo **version**. TTL chỉ là cơ chế kỹ thuật; độ mới là cam kết nghiệp vụ.

### Đừng dùng `computeIfAbsent` một cách máy móc cho remote I/O

`Map.computeIfAbsent` có thể hữu ích cho cache đơn giản nhưng gọi mạng bên trong hàm tính có thể chặn luồng lâu, gây cạnh tranh khóa trong một số cấu trúc và khó kiểm soát timeout/retry. Trong concurrent cache, cần phân tích chính sách một request/khóa, xử lý exception, xóa future lỗi và giới hạn tổng số lookup đang chạy. Với stream phân tán, cache riêng mỗi worker không tự tạo cache toàn cục.

## 10. Chiến lược 5: local join hoặc làm giàu theo snapshot

Khi thông tin tra cứu thay đổi không quá thường xuyên và số lượng khóa có giới hạn, có thể:

1. Tải một snapshot có version và thời điểm hiệu lực từ nguồn tham chiếu trước khi xử lý.
2. Xây `Map<Key, Profile>` hoặc bảng tra cứu cục bộ, kiểm tra khóa duy nhất.
3. Duyệt nguồn đơn hàng và dùng `Map.get(key)` để làm giàu, không gọi mạng trong từng record.
4. Đối soát snapshot, lưu version đã dùng và có quy trình refresh có kiểm soát.

```mermaid
flowchart TB
    R[(Reference service / database)] --> S["Lấy snapshot/version"]
    S --> M["Map<Key, Profile> hoặc bảng local"]
    O[(Orders source)] --> V["Validate + filter"]
    V --> J["Local join theo key"]
    M --> J
    J --> A["Group / aggregate"]
    A --> D[(Sink)]
```

Với **batch**, snapshot giúp nhiều bản ghi trong job tham chiếu cùng phiên bản dữ liệu, thuận tiện kiểm chứng và chạy lại. Với **phân tán**, một snapshot nhỏ có thể được broadcast đến worker; snapshot lớn cần cơ chế phân vùng hoặc external state store. Với **streaming**, việc thay snapshot cần chiến lược version/broadcast state và làm rõ một event sẽ dùng phiên bản nào.

Không áp dụng local snapshot khi dữ liệu có yêu cầu cực mới mà không có cơ chế cập nhật phù hợp, hoặc khi bảng tham chiếu quá lớn so với tài nguyên worker. Nếu join một-nhiều, `Map<Key, Profile>` một giá trị/khóa sẽ làm mất hàng; cần mô hình quan hệ/hồ sơ hiệu lực thay vì lựa đại diện tùy tiện.

## 11. Giới hạn tốc độ khác giới hạn đồng thời và giới hạn kích thước lô

Ba khái niệm thường bị gọi chung là “rate limit” nhưng kiểm soát ba yếu tố khác nhau:

| Cơ chế | Khống chế cái gì? | Ví dụ |
|---|---|---|
| **Batch size** | Số khóa trong **một request** | Tối đa 100 ID/request |
| **Concurrency / in-flight limit** | Số request **đang chạy cùng lúc** | Tối đa 4 request |
| **Rate limit** | Số request hoặc đơn vị quota trên **mỗi khoảng thời gian** | Tối đa 20 request/giây |

Giới hạn đồng thời `C` không bảo đảm tốc độ dưới `R` request/giây. Nếu server trả lời cực nhanh, 4 request đồng thời vẫn có thể tạo hàng trăm request/giây. Ngược lại, giới hạn 20 request/giây không bảo đảm số request đang chờ sẽ thấp khi độ trễ rất lớn.

Một mô hình thông lượng sơ bộ với request kéo dài trung bình `L` giây:

\[
\text{throughput request/giây} \lesssim \min\left(R,\frac{C}{L}\right)
\]

Đây là cách nhìn gần đúng trong điều kiện ổn định; không thay thế đo p95/p99 latency, biến động tải, thời gian chờ và quota thực tế. Cần giới hạn **cả số request, số ID và byte payload** nếu API đặt cả ba loại quota.

### Kế hoạch chạy có kiểm soát

Giả sử dịch vụ cho tối đa 20 request/giây, bốn request đồng thời và mỗi batch 100 khóa:

```text
Nguồn → lấy 100 khóa hoặc hết thời gian đợi
      → xếp vào hàng đợi CÓ GIỚI HẠN
      → lấy quota gửi request (20 req/s)
      → chỉ chạy nếu còn slot in-flight (4)
      → kiểm tra response + trả kết quả về các bản ghi
      → ghi sink / checkpoint theo hợp đồng
```

Với nguồn lớn, không submit toàn bộ một triệu công việc rồi mới giới hạn luồng chạy: executor có queue không giới hạn có thể ngốn bộ nhớ. Nên **giới hạn số request chờ**, hoặc chỉ nhận thêm dữ liệu sau khi hoàn tất một số request trước đó.

### Phác thảo Java 17: giới hạn số tác vụ đang chạy

Ví dụ dưới chỉ mô tả cơ chế bounded in-flight cho một nguồn hữu hạn các `request`. Đây không phải một client HTTP hoàn chỉnh và chưa có rate limiter theo giây:

```java
ExecutorService pool = Executors.newFixedThreadPool(4);
ExecutorCompletionService<BatchResult> done =
    new ExecutorCompletionService<>(pool);
int inFlight = 0;

try {
    for (BatchRequest request : requests) {
        if (inFlight == 4) {
            BatchResult finished = done.take().get();
            persist(finished); // Cần phân biệt lỗi/commit theo hợp đồng.
            inFlight--;
        }
        done.submit(() -> callBatchApi(request));
        inFlight++;
    }
    while (inFlight > 0) {
        persist(done.take().get());
        inFlight--;
    }
} finally {
    pool.shutdown();
}
```

Ví dụ giả định `BatchRequest`, `BatchResult`, `requests`, `persist` và `callBatchApi` do ứng dụng định nghĩa; cần import từ `java.util.concurrent`. Khi dùng `CompletionService`, kết quả được lấy theo **thứ tự hoàn thành**, không mặc định theo thứ tự nguồn. Nếu sink yêu cầu thứ tự, phải gắn `sequenceId` và dựng lại thứ tự trước khi ghi, với giới hạn bộ đệm và chính sách xử lý request bị treo.

Trong hệ thực, đặt **timeout** cho mỗi request và có cơ chế hủy/thoát khi tác vụ thất bại; đừng để các request treo giữ slot mãi. Rate limiter theo giây là **một lớp riêng** ngoài ví dụ này.

## 12. Timeout, retry, backoff, circuit breaker và backpressure

Điểm yếu của remote lookup là biến một pipeline đọc dữ liệu tốc độ cao thành pipeline phụ thuộc hạ tầng bên ngoài. Cần phân loại lỗi trước khi quyết định làm gì:

| Tình huống | Phản ứng nên cân nhắc | Điều không nên làm |
|---|---|---|
| Khóa không tồn tại và API trả `NOT_FOUND` hợp lệ | Xử lý missing theo hợp đồng: `UNKNOWN`, quarantine hoặc bỏ riêng | Giả định đây là timeout |
| `429 Too Many Requests` | Tuân thủ `Retry-After` khi phù hợp, giảm tốc, backoff có jitter | Retry tức thì và không giới hạn |
| Timeout, lỗi mạng tạm thời | Retry có giới hạn, timeout rõ, idempotency nếu request gây hiệu ứng ghi | Chặn toàn bộ worker vô hạn |
| `5xx` tạm thời | Retry có backoff/jitter theo ngân sách và chính sách API | Tăng mạnh concurrency trong lúc server quá tải |
| `400` do batch chứa ID sai định dạng | Sửa/quarantine dữ liệu, chia batch để cô lập lỗi nếu API hỗ trợ | Retry y nguyên vô hạn |
| `401/403` | Sửa quyền/credential/config, báo lỗi vận hành | Thử vô hạn hoặc gắn `UNKNOWN` |
| Trả một phần ID | Đối chiếu ID requested/returned/error, retry đúng phần thất bại | Mặc định mọi ID thiếu đều “không tồn tại” |

Một request có thể **timeout ở phía gọi sau khi server đã xử lý**. Với hoạt động đọc không gây tác dụng phụ, retry thường có thể chấp nhận; nếu dịch vụ lookup thực chất ghi nhận lượt sử dụng, tính phí, làm đổi trạng thái hoặc request kích hoạt thao tác ghi, cần chính sách idempotency chính xác.

### Retry phải có ngân sách

Ví dụ một request thử tối đa ba lần, backoff tăng dần cùng jitter để nhiều worker không retry đồng loạt. Tổng thời gian retry phải nằm trong SLA của bản ghi/job. Với rate limit, cần **giảm tải** thay vì chỉ gửi thêm request. Cần tính cả số request phát sinh do retry vào quota.

### Circuit breaker và bulkhead

- **Circuit breaker:** khi tỷ lệ lỗi/quá hạn vượt ngưỡng, tạm thời không gửi thêm vào dịch vụ không khỏe; sau một thời gian thử phục hồi có kiểm soát. Điều kiện/ngưỡng cần đo thực tế.
- **Bulkhead:** giới hạn số worker/connection/slot dành riêng cho dịch vụ hồ sơ; khi dịch vụ này nghẽn không được làm cạn toàn bộ tài nguyên của pipeline.
- **Backpressure:** nếu queue tra cứu hoặc sink kết quả đầy, giảm hoặc tạm dừng tốc độ đọc nguồn; không giữ một danh sách chờ không giới hạn trong RAM.

```mermaid
flowchart TD
    A["Bản ghi đã validate"] --> Q{"Queue bounded còn chỗ?"}
    Q -->|Không| B["Backpressure / tạm dừng đọc"]
    Q -->|Có| C["Batch & lấy quota"]
    C --> D{"Circuit breaker cho phép?"}
    D -->|Không| E["Defer / xử lý fallback theo hợp đồng"]
    D -->|Có| F["Call service với timeout"]
    F --> G{"Kết quả"}
    G -->|Thành công| H["Join & ghi sink"]
    G -->|Not found| I["Đường missing riêng"]
    G -->|Lỗi tạm| J{"Còn retry budget?"}
    J -->|Có| K["Backoff + jitter"]
    K --> C
    J -->|Không| L[(DLQ / cảnh báo)]
```

**Fallback cần bảo toàn ngữ nghĩa:** nếu `customerTier` chỉ dùng để trang trí giao diện, có thể trả trạng thái “chưa có dữ liệu” khi lookup lỗi nếu giao diện cho phép. Nếu báo cáo tính doanh thu `GOLD`/`SILVER`, tự gán `UNKNOWN` khi service 500 sẽ làm sai số liệu; thường phải giữ bản ghi chờ, báo lỗi hoặc dừng theo SLA dữ liệu.

## 13. Batch, streaming và phân tán: tối ưu ở nhiều mức

### Batch hữu hạn

Trong job đêm, có thể trích các khóa khách hàng duy nhất, đọc profile thành snapshot rồi join cục bộ. Nếu nguồn quá lớn, có thể gom khóa theo chunk hoặc dùng bảng tạm chứa distinct keys; tránh `collect(toList())` toàn bộ nguồn khi không có giới hạn bộ nhớ.

**Ranh giới chunk không phải ranh giới cache:** nếu cùng khóa xuất hiện ở lô 1 và lô 100, cache chỉ trong lô sẽ gọi lại; cache theo job hoặc snapshot có thể tái sử dụng. Đổi lại, cần giới hạn dung lượng, TTL và snapshot/version để không giữ profile quá cũ.

### Streaming liên tục

Không thể chờ đủ tất cả khóa duy nhất của một luồng không kết thúc. Có thể dùng **micro-batch theo số khóa hoặc thời gian đợi**, cache TTL, request coalescing và async I/O có giới hạn số in-flight.

Nếu enrichment cần giữ thứ tự của **mỗi partition hoặc mỗi khóa**, các request chạy song song có thể hoàn thành ngược thứ tự sự kiện. Khi đó cần gắn sequence/offset, tái sắp kết quả ở ranh giới đúng và giới hạn bộ đệm reorder. Không được nhận định `CompletableFuture` tự bảo toàn thứ tự.

Đối với join theo **event time**, một profile hiện tại có thể không phù hợp với sự kiện đến muộn. Cần bảng tham chiếu có hiệu lực thời gian hoặc version, đặc biệt nếu trạng thái khách hàng được thay đổi sau khi sự kiện xảy ra.

### Phân tán

Nếu mỗi worker có concurrency limit = 4 nhưng hệ thống chạy **20 worker**, toàn hệ thống có thể có **80 request đồng thời** đến cùng service. Tương tự, 20 worker mỗi worker 20 req/s có thể tạo tới 400 req/s, vượt quota chung.

Thiết kế quota phải xét **toàn cụm**: đặt shared rate limiter, quota phân bổ theo worker, hoặc dùng gateway/adapter tập trung phù hợp. Từ góc độ latency, tránh một điểm nghẽn đơn; từ góc độ tính đúng, một bản ghi có thể chuyển partition sau retry hay rescale và vẫn phải dùng cùng hợp đồng khóa/cache/version.

Trong hệ phân tán, cache mỗi worker có thể tăng hit-rate cục bộ nhưng cũng tạo các request trùng đến source trên nhiều worker. Có thể phân vùng theo `customerId` hoặc sử dụng dữ liệu tham chiếu được broadcast nếu phù hợp, với chi phí shuffle và duy trì state cần đo.

## 14. Các lỗi tính đúng dễ bỏ sót khi tối ưu lookup

### 14.1. Missing khác unavailable

Nếu service trả `404` cho `c-404` có thể là khách hàng chưa đăng ký — một dữ kiện hợp lệ. Nếu service trả `503` thì **không biết** `c-404` có tồn tại hay không. Cả hai không nên trở thành `tier=UNKNOWN` nếu hợp đồng phân biệt chúng.

### 14.2. Batch trả dữ liệu không theo thứ tự yêu cầu

Giả sử gửi `[c-01, c-02]`, API trả `[profile(c-02), profile(c-01)]`. Nếu ghép bằng **chỉ số mảng**, đơn hàng bị gắn nhầm tier. Hãy xây map theo khóa và xác minh response không có ID ngoài danh sách đã yêu cầu.

### 14.3. Join một-nhiều làm thay đổi số hàng

Nếu API trả **nhiều** hợp đồng hiệu lực cho một khách hàng, join có thể tạo nhiều hàng. Đưa dữ liệu vào `Map<String, Profile>` một giá trị/ID sẽ âm thầm làm mất các bản còn lại. Phải chọn đúng profile theo thời gian hoặc mô hình `Map<Key,List<Profile>>` và định nghĩa ngữ nghĩa nhân bản hàng.

### 14.4. Trộn profile giữa các tenant

Một cache keyed chỉ bằng `customerId` có thể trả nhầm tier và rò rỉ dữ liệu nếu `c-01` tồn tại ở hai tenant. Dùng khóa truy cập đúng phạm vi và xác nhận quyền của dịch vụ; không chia sẻ cache không phân vùng giữa các nhóm truy cập không tương thích.

### 14.5. Race khi profile thay đổi

Nếu trong cùng job một nửa đơn được làm giàu lúc `c-01` còn `SILVER`, nửa sau lúc đã `GOLD`, việc nhóm theo tier có thể không tái lập được khi replay. Cần **snapshot consistency**, version hoặc thời điểm hiệu lực tùy bài toán. Cache chỉ làm thay đổi thời điểm đọc; không tự bảo đảm tính nhất quán.

### 14.6. Lọc và dedup sai thứ tự

Nếu cần xác thực tất cả đơn, lọc `PAID` trước validation có thể che bản ghi sai. Nếu cùng một đơn có nhiều khoản thanh toán hợp lệ, dedup theo `orderId` sẽ mất dữ liệu; nếu cùng `eventId` được replay, không dedup trước tổng hợp sẽ nhân đôi tiền. Các phép lọc/dedup phải được đặt theo hợp đồng trước khi tối ưu số request.

### 14.7. Retry rồi ghi trùng sink

Ngay cả khi tra cứu profile là read-only, một bản ghi đã enriched và ghi thành công xuống sink có thể được xử lý lại nếu checkpoint bị lỗi. Ghi sink nên dùng khóa idempotent/upsert hoặc transaction tương ứng. Giảm số lượt gọi API **không tự bảo đảm exactly-once** cho toàn pipeline.

## 15. Đo hiệu năng và kiểm chứng kết quả

Để đánh giá một tối ưu, giữ **cùng nguồn, cùng phiên bản hồ sơ và cùng quy tắc làm giàu** khi chạy hai phương án. Trước tiên so tính đúng, sau đó mới so hiệu năng:

| Nhóm kiểm chứng | Điều cần so |
|---|---|
| Đầu ra nghiệp vụ | `orderId`, `customerId`, `tier`, `amount` và **số hàng** |
| Thứ tự | Encounter order của đơn được giữ hay hợp đồng cho phép đổi |
| Kết quả tổng hợp | `groupBy(tier)`, sum/count và tổng toàn cục giống nhau |
| Đường lỗi | ID thiếu, response thiếu một phần, `429/500`, timeout, malformed payload |
| Số request | `request_count`, `batch_size`, số ID duy nhất, `cache_hit_rate` |
| Hạn mức | Peak in-flight, request/giây, response byte, queue length |
| Độ trễ | Thời gian đến kết quả đầu tiên, p50/p95/p99 lookup, throughput |
| Tài nguyên | Heap, CPU, GC, số lượng cache entries và queue pending |
| Độ mới | Profile version/age, tỷ lệ dữ liệu hết hạn |
| Khôi phục | Kết quả replay, số retry, sink idempotency và checkpoint |

### Bảng ca kiểm thử khuyến nghị

| Ca | Dữ liệu | Kỳ vọng |
|---|---|---|
| Không có đơn cần tra cứu | `[]` hoặc tất cả đơn bị lọc | 0 request; 0 đầu ra trong nhánh này |
| Một khóa lặp ở nhiều đơn | `[c-01,c-01,c-01]` | Một lookup nếu cache/batch trong cùng phạm vi |
| Ba khóa, batch size 2 | `[c-01,c-02,c-03]` | 2 request, xử lý lô cuối 1 khóa |
| API trả profile đảo thứ tự | `[c-02,c-01]` | Join theo ID, không gắn nhầm |
| ID không tồn tại | `c-404` | Chính sách missing đã định, không lẫn với lỗi dịch vụ |
| Response thiếu một phần | Một số ID không xuất hiện | Phân biệt missing và partial failure; kiểm tra coverage |
| `429` và `Retry-After` | Service quá quota | Giảm nhịp theo chính sách, retry có giới hạn |
| Timeout/`503` | Lookup lỗi tạm thời | Không tự gán tier nghiệp vụ làm sai tổng |
| Profile đổi phiên bản giữa job | `SILVER → GOLD` | Kết quả theo snapshot/as-of đã cam kết |
| Hai tenant có cùng customerId | `tenant-A/c-01` và `tenant-B/c-01` | Không chia sẻ cache hoặc trả nhầm |
| Nhiều worker chạy đồng thời | 20 worker, mỗi worker 4 slot | Global limit không vượt quota thực |
| Phát lại sau lỗi checkpoint | Cùng đơn được làm giàu lại | Sink không nhận hai đóng góp cho cùng khóa nếu nghiệp vụ cấm |

### Đối soát số lượng

Trong một stage đã validate, nếu mọi bản ghi hợp lệ được định tuyến vào đúng một nhánh:

\[
\text{recordsValid}=\text{recordsSelected}+\text{recordsNotSelected}.
\]

Sau bước làm giàu, nếu hợp đồng là join **một-vào-một hoặc nhiều-vào-một** và mỗi đơn được phân loại chính xác một lần:

\[
\text{recordsSelected}=\text{enrichedSuccess}
+\text{missingOrDeferred}
+\text{enrichmentFailed}.
\]

Các hạng phải **loại trừ nhau**. Không được coi một bản ghi bị retry là một đơn hàng mới khi đối soát. Với join một-nhiều, phải thiết kế phép đối soát số hàng khác vì mỗi đơn có thể sinh nhiều kết quả.

### Kiểm tra budget API

Một ngân sách request sơ bộ trong một job hữu hạn có thể tính:

\[
\text{requestsExpected}\approx
\left\lceil \frac{\text{uniqueKeysMissCache}}{\text{maxKeysPerBatch}}\right\rceil
+\text{retries}.
\]

Trong thực tế, phân chia request theo byte, quota riêng từng tenant, response lỗi một phần và nhiều worker làm con số tăng. Đo `request_count` thực tế để kiểm tra giả định thay vì chỉ dựa vào công thức.

## 16. Quy trình thiết kế giới hạn tra cứu theo bản ghi

1. **Chốt nhu cầu enrichment:** trường cần bổ sung, khóa join, tính bắt buộc, thời điểm hiệu lực và xử lý thiếu dữ liệu.
2. **Đo hiện trạng:** số record, số unique keys, hit-rate tiềm năng, calls/record, p95 latency và lỗi/quota.
3. **Giảm đầu vào cần tra cứu:** validate/normalize khóa, chỉ lọc sớm khi không làm đổi kết quả hoặc làm mất nhánh audit.
4. **Chọn mức tái sử dụng:** dedup keys theo chunk, cache TTL/version, batch API hoặc snapshot/local join.
5. **Giới hạn tài nguyên:** request size, concurrency, rate limit, queue depth, timeout và retry budget; xét quota toàn cụm.
6. **Thiết kế đường lỗi:** missing, unavailable, partial failure, schema mismatch, circuit breaker, DLQ và chính sách dữ liệu cũ.
7. **Bảo toàn ngữ nghĩa:** join theo khóa (không theo vị trí response), giữ thứ tự khi cần, bảo toàn tenant/snapshot/as-of và không làm mất hàng hợp lệ.
8. **Kiểm chứng và vận hành:** so với phương án mốc, thử lỗi, đo request/CPU/latency, đối soát sink và kiểm tra replay/checkpoint.

Đầu ra thiết kế nên là hợp đồng API/key, sơ đồ luồng, ngân sách quota, cache policy, test case lỗi và một phép đối chiếu kết quả trên cùng snapshot dữ liệu.

## 17. Bài tập vận dụng

**Bài 1 — Tính lượt gọi.** Một job đọc 2 triệu đơn, 10% thuộc trạng thái cần báo cáo. Trong tập đơn cần báo cáo có 15.000 khóa khách hàng duy nhất. API cho phép 250 ID/request, tối đa 30 request/giây. Tính số request lý thuyết khi gọi theo bản ghi, khi tra cứu từng khóa và khi dùng batch. Giải thích những yếu tố khiến thời gian thật khác `requests/30`.

**Bài 2 — Hoàn thiện Java.** Sửa `BoundedEnrichmentExample` để `ProfileService.fetchBatch` trả về cấu trúc gồm `found`, `notFound` và `failed` theo từng khóa. Viết kiểm thử chứng minh timeout hoặc lỗi `503` không bị biến thành `UNKNOWN` và không làm thay đổi tổng doanh thu của các nhóm `GOLD/SILVER/BASIC` một cách âm thầm.

**Bài 3 — Đọc streaming.** Một nguồn Kafka có 5.000 sự kiện/giây, nhiều sự kiện cùng `customerId`. Thiết kế micro-batch tối đa 100 khóa, ngưỡng flush sau thời gian đợi hợp lý, cache TTL, bounded queue và global rate limiter. Mô tả khi nào cần chặn nguồn bằng backpressure và cách xử lý một request bị treo.

**Bài 4 — Dữ liệu tham chiếu theo thời gian.** Khách `c-01` được nâng từ `SILVER` lên `GOLD` ngày 28/11. Một giao dịch tạo ngày 27/11 được xử lý ngày 29/11. Báo cáo cần hạng khách hàng **tại thời điểm mua**. Hãy chọn cache key/as-of join hoặc snapshot version; chỉ ra vì sao `GET current-tier(c-01)` có thể sai.

**Bài 5 — Phân tán.** 25 worker mỗi worker cấu hình 5 in-flight và 10 req/s. Service chỉ cho phép 50 in-flight và 100 req/s trên toàn tài khoản. Chỉ ra nguy cơ vượt quota và đề xuất cách phối hợp toàn cụm, dự trù retry, thay đổi số worker khi autoscale.

**Bài 6 — Kiểm chứng pipeline.** Tạo bộ dữ liệu có cùng `customerId` nhiều lần, một ID không tồn tại, một API response trả thứ tự đảo và một batch lỗi tạm. So hai phương án per-record và batched khi API khỏe; sau đó viết bảng kết quả mong đợi khi API lỗi. Không chỉ so tổng tiền chung — hãy so cả tier từng đơn, số hàng, thứ tự, request count và sink lỗi.

### Ghi nhớ

**Giới hạn tra cứu dịch vụ ngoài theo từng bản ghi là tối ưu cả về hiệu năng lẫn tính đúng.** Hãy lọc đúng nhánh, tái sử dụng tra cứu theo khóa duy nhất, ưu tiên batch lookup hoặc local join khi phù hợp, và kiểm soát cache, quota, concurrency, timeout, retry cùng backpressure. Luôn phân biệt **không tìm thấy** với **dịch vụ không sẵn sàng**, giữ đúng snapshot/thời điểm hiệu lực và kiểm chứng kết quả trước khi kết luận giảm lượt gọi là một tối ưu an toàn.
