# Giới hạn khi một consumer phụ thuộc nhiều provider

Một consumer trong hệ thống microservices hiếm khi chỉ gọi một dịch vụ. Ví dụ, `checkout-app` có thể gọi `customer-service` để lấy hồ sơ khách hàng, `inventory-service` để kiểm tra tồn kho, `pricing-service` để tính giá và `payment-service` để tạo thanh toán. Contract testing giúp bảo vệ từng giao tiếp giữa consumer và provider, nhưng **một tập Pact đều PASS không đồng nghĩa toàn bộ workflow nhiều dịch vụ chắc chắn hoạt động đúng**.

Lý do là mỗi contract thường mô tả một ranh giới consumer–provider cụ thể. Pact có thể xác minh request/response giữa `checkout-app` và `inventory-service`, rồi một Pact khác giữa `checkout-app` và `payment-service`. Những hợp đồng đó không tự chứng minh thứ tự gọi dịch vụ, tính nhất quán giữa dữ liệu nhiều provider, khả năng rollback một giao dịch phân tán, hoặc hành vi khi một provider timeout sau khi provider khác đã hoàn tất side effect.

Bài học thuộc chương **Tích hợp nhiều dự án** của module thực hành contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Bài tập trung vào giới hạn của mô hình pairwise, cách quản lý nhiều Pact cho cùng một consumer version, thiết kế CI/CD gate bao phủ mọi provider liên quan, tách provider state và test orchestration, cũng như xác định khi nào cần integration/E2E test bổ sung.

## 1. Một consumer, nhiều provider: mô hình giao tiếp

Giả sử checkout app thực hiện luồng tạo đơn:

```mermaid
flowchart TD
    C[checkout-app]
    U[customer-service]
    I[inventory-service]
    P[pricing-service]
    Pay[payment-service]
    O[order-service]
    C -->|GET customer| U
    C -->|check/reserve stock| I
    C -->|calculate quote| P
    C -->|authorize payment| Pay
    C -->|create order| O
```

Mỗi mũi tên là một ranh giới tích hợp có request/response hoặc message contract riêng. Nếu checkout app gọi năm provider, consumer có thể sở hữu năm nhóm Pact interactions, thường được publish dưới cùng consumer application version nhưng với provider names khác nhau.

| Consumer | Provider | Ví dụ interaction |
|---|---|---|
| `checkout-app` | `customer-service` | Đọc hồ sơ và địa chỉ giao hàng |
| `checkout-app` | `inventory-service` | Kiểm tra hoặc giữ hàng |
| `checkout-app` | `pricing-service` | Tính giá, thuế và chiết khấu |
| `checkout-app` | `payment-service` | Tạo authorization |
| `checkout-app` | `order-service` | Tạo và đọc đơn hàng |

Consumer có thể có nhiều client adapter, mỗi adapter phụ trách một provider. Việc tách adapter giúp xác định rõ hợp đồng, timeout, retry, authentication và cách mapping dữ liệu cho từng dependency.

## 2. Contract testing bảo vệ ranh giới nào?

Một Pact consumer contract mô tả điều consumer gửi và điều consumer cần nhận từ **một provider cụ thể**. Provider verification sau đó xác minh implementation của provider đó đáp ứng interaction.

Ví dụ:

```text
Pact A: checkout-app -> inventory-service
  POST /reservations
  request: sku, quantity
  response: reservationId, status

Pact B: checkout-app -> payment-service
  POST /authorizations
  request: orderReference, amount, currency
  response: authorizationId, decision
```

Pact A không xác minh payment service. Pact B không xác minh inventory service. Hai provider có thể verify độc lập, triển khai độc lập và có lịch phát hành riêng.

**Phạm vi pairwise là ưu điểm và cũng là giới hạn:**

- Ưu điểm: test nhanh, lỗi được khoanh vùng theo provider, không cần khởi chạy toàn bộ hệ thống.
- Giới hạn: không mô phỏng đầy đủ sự phối hợp runtime giữa nhiều provider trong một business transaction.
- Hệ quả: cần test riêng logic orchestration của consumer và một số luồng tích hợp xuyên dịch vụ có rủi ro cao.

Không nên biến một Pact thành kịch bản tổng hợp giả định rằng nhiều provider là một provider duy nhất. Mỗi participant cần sở hữu contract và verification evidence đúng ranh giới.

## 3. Nhiều Pact của cùng một consumer version

Giả sử commit checkout app có version `C42`. Consumer test tạo Pact với các provider:

| Consumer version | Provider | Pact được publish |
|---|---|---|
| `checkout-app C42` | `customer-service` | Customer Pact |
| `checkout-app C42` | `inventory-service` | Inventory Pact |
| `checkout-app C42` | `pricing-service` | Pricing Pact |
| `checkout-app C42` | `payment-service` | Payment Pact |
| `checkout-app C42` | `order-service` | Order Pact |

Các Pact phải được publish với **cùng định danh consumer version C42** nếu chúng được sinh từ cùng một artifact/commit. Không dùng version khác nhau cho từng provider chỉ vì các test chạy ở job khác nhau. Nếu làm vậy, Broker có thể hiểu nhầm đó là các consumer application versions khác nhau và ma trận compatibility không còn phản ánh đúng bản checkout app được triển khai.

Pipeline nên:

1. Tạo một consumer version bất biến từ commit/artifact.
2. Chạy contract tests cho từng provider adapter.
3. Publish tất cả Pact được sinh dưới đúng consumer version.
4. Xác nhận không có provider contract quan trọng bị bỏ qua do job thất bại hoặc test không được discovery.
5. Chỉ phát hành artifact consumer sau khi các gate cần thiết đã đánh giá đủ provider dependencies.

Nếu một provider Pact không được tạo hoặc publish, Broker không thể tự đoán dependency đó từ source code. Danh sách provider phụ thuộc cần được quản lý và đối chiếu trong CI.

## 4. Không gộp nhiều provider vào một contract giả

Một anti-pattern là dựng một mock server duy nhất trả response cho cả customer, inventory, payment và order rồi xem đó là một contract. Cách này làm mất thông tin participant và khiến provider verification không biết implementation nào phải chịu trách nhiệm.

Nên giữ các ranh giới rõ:

```text
checkout-app
  CustomerClient  <-> Pact with customer-service
  InventoryClient <-> Pact with inventory-service
  PaymentClient    <-> Pact with payment-service
  OrderClient      <-> Pact with order-service
```

Mỗi Pact có:

- Provider name đúng với participant.
- Interaction mô tả request/response của provider đó.
- Provider state chỉ chuẩn bị dữ liệu mà provider đó sở hữu.
- Verification result gắn với provider version đã chạy test.

Nếu consumer cần một workflow gọi lần lượt nhiều client, workflow đó thuộc test orchestration ở consumer hoặc integration test. Không nên nhồi tất cả provider responses vào một Pact interaction vì như vậy test không còn đại diện đúng một provider boundary.

## 5. Thiết kế adapter riêng trong Java/Spring

Consumer nên tách các client ra khỏi orchestration service:

```java
public interface CustomerClient {
    CustomerProfile getProfile(String customerId);
}

public interface InventoryClient {
    Reservation reserve(String sku, int quantity);
}

public interface PaymentClient {
    PaymentAuthorization authorize(
        String orderReference,
        Money amount
    );
}

public interface OrderClient {
    OrderReceipt create(CreateOrderRequest request);
}
```

Orchestration service dùng các port này:

```java
public class CheckoutService {
    private final CustomerClient customers;
    private final InventoryClient inventory;
    private final PaymentClient payments;
    private final OrderClient orders;

    public CheckoutService(
            CustomerClient customers,
            InventoryClient inventory,
            PaymentClient payments,
            OrderClient orders) {
        this.customers = customers;
        this.inventory = inventory;
        this.payments = payments;
        this.orders = orders;
    }

    public OrderReceipt checkout(CheckoutCommand command) {
        CustomerProfile customer =
            customers.getProfile(command.customerId());

        Reservation reservation =
            inventory.reserve(command.sku(), command.quantity());

        PaymentAuthorization payment =
            payments.authorize(
                command.orderReference(),
                command.amount()
            );

        return orders.create(
            CreateOrderRequest.from(
                customer, reservation, payment, command
            )
        );
    }
}
```

Đây là khung minh họa về ranh giới và luồng gọi, chưa mô tả đầy đủ xử lý lỗi/compensation. Mỗi adapter HTTP thực tế có cấu hình riêng cho base URL, authentication, serialization, timeout và error mapping. Contract test cho từng adapter có thể dùng Pact mock server để kiểm tra URL/path/header/body mà client thực sự gửi và cách nó đọc response.

Tách adapter giúp thay mock server hoặc test double cho một provider mà không phải dựng tất cả provider còn lại. Nó cũng làm rõ provider nào đang gây lỗi khi contract verification thất bại.

## 6. Một consumer test cho từng provider

Với Pact JVM, một test class hoặc nhóm test có thể khai báo provider tương ứng. Ví dụ minh họa cho inventory:

```java
@Pact(consumer = "checkout-app", provider = "inventory-service")
RequestResponsePact reserveInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 has sufficient stock")
        .uponReceiving("reserve two units")
            .method("POST")
            .path("/reservations")
            .headers("Content-Type", "application/json")
            .body(Map.of("sku", "SKU-42", "quantity", 2))
        .willRespondWith()
            .status(201)
            .body(Map.of(
                "reservationId", "R-700",
                "status", "RESERVED"
            ))
        .toPact();
}
```

Một Pact khác dành cho payment:

```java
@Pact(consumer = "checkout-app", provider = "payment-service")
RequestResponsePact authorizePayment(PactDslWithProvider builder) {
    return builder
        .given("payment authorization is accepted")
        .uponReceiving("authorize an order payment")
            .method("POST")
            .path("/authorizations")
            .headers("Content-Type", "application/json")
            .body(Map.of(
                "orderReference", "O-700",
                "amount", 125000,
                "currency", "VND"
            ))
        .willRespondWith()
            .status(201)
            .body(Map.of(
                "authorizationId", "A-700",
                "decision", "APPROVED"
            ))
        .toPact();
}
```

Hai ví dụ dùng cùng consumer version khi publish, nhưng khác provider. Các annotation/import và cách khởi tạo mock server phụ thuộc Pact JVM version; đây là minh họa DSL, không phải lớp test hoàn chỉnh để chép nguyên xi. Test thực tế phải gọi **adapter production** (ví dụ `InventoryHttpClient` hoặc `PaymentHttpClient`) với URL mock server mà Pact test cung cấp.

Không chỉ assert response mẫu bằng cách tự dựng DTO trong test. Mục tiêu là kiểm tra request do HTTP client tạo ra và response được client deserialize/mapping đúng.

## 7. Một provider Pact không thay thế test orchestration

Pact inventory có thể chứng minh adapter gửi đúng SKU/quantity và hiểu response reservation. Pact payment có thể chứng minh adapter gửi amount/currency và đọc authorization. Nhưng chúng không chứng minh `CheckoutService` gọi inventory trước payment, hoặc không tạo order khi payment bị từ chối.

Orchestration test có thể dùng fake client có hành vi xác định:

```java
@Test
void doesNotCreateOrderWhenPaymentIsDeclined() {
    when(customers.getProfile("C-1"))
        .thenReturn(customer);
    when(inventory.reserve("SKU-42", 2))
        .thenReturn(reservation);
    when(payments.authorize("O-700", amount))
        .thenReturn(PaymentAuthorization.declined());

    assertThrows(
        PaymentDeclinedException.class,
        () -> checkout.checkout(command)
    );

    verify(orders, never()).create(any());
}
```

Test này kiểm tra **logic điều phối trong consumer**, không kiểm tra HTTP contract. Hai loại test bổ sung cho nhau:

| Test | Phụ thuộc | Bảo vệ điều gì? |
|---|---|---|
| Pact consumer test | Một provider mock server | Request/response của một adapter |
| Provider verification | Một provider implementation | Provider đáp ứng Pact của consumer |
| Orchestration unit test | Fake các client port | Thứ tự gọi, nhánh nghiệp vụ và compensation trigger |
| Integration test | Nhiều service thật hoặc container | Một số tương tác runtime giữa các thành phần |
| End-to-end test | Môi trường gần production | Workflow quan trọng xuyên hệ thống |

Nếu bỏ orchestration tests, các Pact riêng lẻ có thể đều PASS trong khi consumer ghép kết quả sai hoặc gọi dịch vụ theo thứ tự không an toàn.

## 8. Provider state phải độc lập theo từng provider

Provider state là tiền điều kiện thuộc phạm vi provider đang được verify. Khi checkout app phụ thuộc nhiều provider, không nên tạo một state tổng hợp yêu cầu tất cả provider cùng có dữ liệu trong một verification run.

Ví dụ:

| Pact | Provider state | Dữ liệu do provider sở hữu |
|---|---|---|
| Customer Pact | Customer C-1 exists | Hồ sơ và địa chỉ khách hàng |
| Inventory Pact | SKU-42 has stock | Số lượng tồn kho |
| Payment Pact | Authorization is accepted | Kết quả giả lập của payment provider |
| Order Pact | Order O-700 can be created | Dữ liệu order và quy tắc tạo đơn |

Provider verification của `inventory-service` chỉ cần chuẩn bị tồn kho phù hợp. Nó không nên gọi `payment-service` để tạo authorization hoặc seed database của `order-service`. Làm như vậy khiến một contract phụ thuộc hạ tầng ngoài provider và biến lỗi setup thành lỗi khó phân loại.

Trong Pact JVM, state handler được gắn với provider đang verify. Nếu một Pact có state parameters, chỉ truyền những tham số cần thiết cho fixture của provider đó. Không chia sẻ một static mutable fixture giữa các provider test classes nếu chúng có thể chạy song song.

## 9. Pact Broker lưu nhiều quan hệ, không tự khám phá dependency graph

Với consumer version C42, Broker có thể lưu các Pact riêng:

```text
checkout-app C42 -> customer-service
checkout-app C42 -> inventory-service
checkout-app C42 -> pricing-service
checkout-app C42 -> payment-service
checkout-app C42 -> order-service
```

Broker biết những quan hệ đã được publish. Nó không đọc source code checkout app để phát hiện rằng một code path mới bắt đầu gọi `tax-service`. Nếu Pact cho provider mới chưa được tạo hoặc publish, quan hệ đó không có trong dữ liệu Broker.

Vì vậy, **Broker chỉ có thể đánh giá độ tương thích trong phạm vi hợp đồng và lifecycle metadata đã được công bố**. Consumer team cần quản lý dependency inventory có chủ đích: provider nào được gọi, Pact nào bảo vệ adapter, job nào tạo/publish Pact, và consumer version nào chứa thay đổi.

Một manifest nội bộ hoặc cấu hình CI có thể liệt kê provider dependencies, nhưng đó là dữ liệu của pipeline/repository; không nên giả định Broker tự suy luận đầy đủ từ tên Pacticipant.

## 10. Ma trận compatibility cho một consumer có nhiều provider

Giả sử checkout app version C42 cần triển khai production. Các provider versions đang được ghi nhận:

| Provider | Version production | Verification của C42 | Kết quả minh họa |
|---|---|---|---|
| customer-service | U18 | Customer Pact | PASS |
| inventory-service | I31 | Inventory Pact | PASS |
| pricing-service | PR9 | Pricing Pact | FAIL |
| payment-service | PA22 | Payment Pact | PASS |
| order-service | O52 | Order Pact | Chưa có evidence |

Consumer C42 chưa thể được coi là tương thích với toàn bộ provider dependencies: pricing Pact có mismatch và order Pact thiếu verification evidence. Bốn trong năm cặp xanh không xóa được lỗi ở cặp thứ năm.

### Cổng triển khai consumer cần xét toàn bộ dependency liên quan

Khi triển khai consumer, gate cần đánh giá candidate consumer version với các provider versions được ghi nhận trong environment đích. Ví dụ ý nghĩa lệnh Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-app \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Lệnh trên là ví dụ cho một consumer candidate. Broker đánh giá các Pact đã biết của consumer version với các provider versions được ghi nhận trong environment theo semantics của Broker/CLI version. Nó không phải lệnh “ping tất cả service” và không tự phát hiện provider chưa có Pact.

Nếu pipeline có các dependency tùy chọn hoặc chỉ được gọi theo feature flag, phải xác định chính sách rõ: provider đó có nằm trong compatibility gate cho candidate không, hay chỉ là dependency của một feature/cohort cụ thể. Không âm thầm bỏ qua provider quan trọng vì Pact của nó đang fail.

### Provider deploy cũng cần xét consumer versions

Ở chiều ngược lại, khi deploy `inventory-service I32`, provider gate cần bảo vệ các consumer versions đang deployed/released có Pact với inventory. Việc checkout app có năm provider không làm thay đổi nguyên tắc: mỗi provider pipeline xác minh Pact thuộc những consumer versions liên quan đến chính provider đó.

Hai hướng gate khác nhau:

- Deploy consumer C42: đánh giá C42 với provider versions đang hoạt động trong môi trường đích.
- Deploy provider I32: đánh giá I32 với consumer versions đang hoạt động và các Pact được chọn cho inventory service.

Không thay một hướng bằng hướng còn lại. Consumer có thể tương thích với provider hiện tại nhưng provider candidate mới vẫn có thể phá consumer khác đang dùng cùng provider.

## 11. Publish và version hóa nhiều Pact trong CI

Khi consumer test chạy theo nhiều job, cần bảo đảm tất cả Pact được gắn với cùng consumer version. Ví dụ:

```text
CONSUMER_VERSION = immutable commit SHA

Job customer-contract:
  test CustomerClient
  publish Pact checkout-app@CONSUMER_VERSION -> customer-service

Job inventory-contract:
  test InventoryClient
  publish Pact checkout-app@CONSUMER_VERSION -> inventory-service

Job payment-contract:
  test PaymentClient
  publish Pact checkout-app@CONSUMER_VERSION -> payment-service

Job order-contract:
  test OrderClient
  publish Pact checkout-app@CONSUMER_VERSION -> order-service

Release gate:
  require all mandatory provider-contract jobs
  evaluate can-i-deploy for consumer version
```

Đây là sơ đồ công việc, không phải cú pháp CI của một nền tảng cụ thể. Trong pipeline thực tế:

- Mỗi job cần báo trạng thái rõ ràng: test chạy, số Pact sinh ra, publish thành công.
- Không coi job thành công nếu không có interaction nào được tạo do test discovery sai.
- Không publish Pact từ build khác nhưng gắn nhầm cùng version.
- Không để một job publish Pact mới rồi job khác publish Pact cũ từ artifact cache.
- Chỉ mở release gate khi mọi job bắt buộc đã hoàn tất và version thống nhất.

Nếu Pact publish từng phần rồi pipeline fail, Broker có thể đã chứa một phần Pact của candidate. Điều đó không có nghĩa candidate được phép deploy. Release gate phải theo dõi trạng thái toàn bộ consumer contract suite, không chỉ việc tồn tại một Pact bất kỳ.

## 12. Nhiều provider có thể thay đổi độc lập

Giả sử checkout app C42 tương thích với inventory I31 và payment PA22. Hai đội provider có thể phát hành I32 và PA23 ở những thời điểm khác nhau. Consumer không cần đợi tất cả provider cùng phát hành một release nếu các hợp đồng vẫn tương thích.

Ma trận:

| Consumer | Inventory | Payment | Có thể tiếp tục? |
|---|---|---|---|
| C42 | I31 PASS | PA22 PASS | Có evidence cho cặp hiện tại |
| C42 | I32 PASS | PA22 PASS | Có thể dùng inventory mới theo gate |
| C42 | I32 PASS | PA23 FAIL | Không đủ tương thích toàn bộ |
| C42 | I32 thiếu result | PA23 PASS | Chưa đủ bằng chứng cho inventory |

Điều quan trọng là không gộp version provider thành một “platform version” giả nếu chúng được phát hành độc lập. Ghi nhận từng provider version và đánh giá đúng environment giúp nhóm biết cặp nào gây cản trở.

### Tránh kiểm tra một ma trận lỗi thời

Nếu consumer C42 được kiểm tra lúc 10:00 nhưng provider PA23 deploy lúc 10:05, candidate có thể cần được đánh giá lại trước khi rollout lúc 10:30. Kết quả compatibility phụ thuộc các versions được ghi nhận trong Broker tại thời điểm gate. Pipeline nên gọi gate gần thời điểm deploy và dùng dữ liệu lifecycle cập nhật.

Pact Broker không khóa mọi dịch vụ để ngăn thay đổi đồng thời sau khi gate trả lời. Với hệ thống có nhiều pipeline deploy song song, cần chính sách coordination, rollout order hoặc gate lại ngay trước bước quan trọng.

## 13. Fan-out, latency và giới hạn của contract

Consumer gọi nhiều provider có thể tạo fan-out. Nếu một request gọi năm dịch vụ tuần tự, thời gian phản hồi có thể gần bằng tổng latency của các dependency. Nếu gọi song song, thời gian có thể gần latency lớn nhất, nhưng lỗi và cancellation phức tạp hơn.

Pact xác minh request/response theo contract; nó không chứng minh:

- Tổng latency của năm provider nằm trong SLO.
- Các timeout được đặt phù hợp với deadline của request tổng.
- Retry không nhân tải lên dependency đang quá tải.
- Circuit breaker mở/đóng đúng lúc.
- Hủy các lời gọi còn lại khi một provider thất bại.
- Thread pool/connection pool đủ năng lực khi nhiều dependency cùng chậm.

Những vấn đề này cần test resilience/performance riêng. Tuy nhiên, **error response và timeout semantics mà consumer dựa vào** vẫn có thể được mô tả ở mức contract nếu đó là behavior quan sát được, ví dụ provider trả 429/503 hoặc lỗi nghiệp vụ có schema xác định.

## 14. Một provider lỗi: fallback và compensation thuộc lớp nào?

Trong luồng checkout:

1. Inventory đã giữ hàng thành công.
2. Payment provider timeout.
3. Consumer không biết authorization có được tạo ở phía payment hay không.
4. Consumer cần quyết định retry an toàn, tra cứu trạng thái hoặc hủy reservation.

Pact inventory có thể bảo vệ request tạo reservation và response chứa reservation ID. Pact payment có thể bảo vệ request authorization, response accepted/declined và error responses đã được định nghĩa. Nhưng **Pact riêng lẻ không chứng minh compensation workflow** hủy reservation khi payment timeout.

Workflow đó cần orchestration tests và integration tests:

```mermaid
sequenceDiagram
    participant C as checkout-app
    participant I as inventory-service
    participant P as payment-service
    participant O as order-service
    C->>I: reserve stock
    I-->>C: reservation R-700
    C->>P: authorize payment
    P--xC: timeout / unknown outcome
    C->>P: query authorization status (if supported)
    C->>I: release reservation if safe
    Note over C,O: Order creation waits for a valid outcome
```

Sơ đồ chỉ minh họa một chiến lược; hệ thống thật có thể dùng saga, outbox, idempotency key hoặc trạng thái pending. Test phải kiểm tra side effect và khả năng retry an toàn theo kiến trúc đã chọn. Không giả định timeout đồng nghĩa provider chưa xử lý request.

## 15. Mô tả lỗi và hành vi fallback riêng cho từng provider

Mỗi provider có thể có error semantics khác nhau:

| Provider | Lỗi quan sát được | Hành vi consumer cần kiểm tra |
|---|---|---|
| customer-service | 404 customer not found | Từ chối checkout với lỗi nghiệp vụ rõ |
| inventory-service | 409 insufficient stock | Hiển thị hết hàng, không gọi payment |
| pricing-service | 503 quote unavailable | Có thể retry hoặc báo thử lại; không tự dùng giá cũ nếu không được phép |
| payment-service | Declined / timeout / unknown outcome | Phân biệt từ chối rõ với kết quả chưa xác định |
| order-service | 409 duplicate order reference | Tra cứu đơn hiện có hoặc trả kết quả idempotent theo contract |

Consumer Pact nên có interactions cho các response lỗi mà adapter phải xử lý. Ví dụ inventory có một Pact cho reservation thành công và một Pact cho hết hàng; payment có thể cần riêng declined và authorization accepted. Những interactions này vẫn thuộc provider tương ứng.

Test orchestration xác minh cách consumer kết hợp lỗi đó. Chẳng hạn, inventory trả 409 thì consumer không được gọi payment. Payment timeout sau khi giữ hàng thì consumer phải theo chính sách compensation. Không cố nhồi các response lỗi của mọi provider vào một Pact duy nhất.

## 16. Shared schema và provider-to-provider dependency

Nhiều provider có thể trả cùng một khái niệm dữ liệu như `Money`, `Address` hoặc `CustomerReference`. Dùng chung Java DTO hoặc schema artifact có thể giảm lặp, nhưng nó cũng tạo coupling nếu mọi service phải nâng version cùng lúc.

Một số nguyên tắc:

- **Contract là giao tiếp quan sát được**, không nhất thiết là Java class dùng chung.
- Nếu dùng shared schema, version và compatibility policy của schema cần rõ.
- Consumer không nên deserialize một payload của provider A bằng DTO giả định do provider B sở hữu nếu hai contract khác nhau.
- Thay đổi một thư viện DTO dùng chung có thể ảnh hưởng nhiều adapter; cần test các provider boundaries liên quan.
- Provider A không nên phụ thuộc trực tiếp vào database hoặc test fixture của provider B chỉ để verify Pact.

Ví dụ, `Money` của pricing service có thể có `amount` và `currency`, còn payment service có thêm `minorUnits` hoặc `paymentAmount`. Dù tên trường giống nhau, semantics và scale phải được contract mô tả rõ. Dùng chung một DTO có thể vô tình che khác biệt.

### Consumer gọi provider gián tiếp qua provider khác

Nếu checkout app chỉ gọi order-service, còn order-service gọi inventory và payment, checkout app không sở hữu Pact trực tiếp với inventory/payment trừ khi nó thực sự gọi chúng. Khi đó:

- Checkout ↔ order: contract thuộc checkout app và order-service.
- Order ↔ inventory: contract thuộc order-service và inventory-service.
- Order ↔ payment: contract thuộc order-service và payment-service.

Không tạo Pact checkout-app ↔ inventory-service chỉ vì inventory nằm phía sau order-service. Hãy mô hình hóa đúng participant trực tiếp gửi request/message.

## 17. Spring Cloud Contract trong hệ thống nhiều provider

Spring Cloud Contract có thể được dùng độc lập cho từng ranh giới producer/consumer. Nếu checkout app gọi nhiều provider, mỗi provider có thể quản lý contract DSL và generated provider tests trong repository của chính nó; stub artifacts được publish với tọa độ/version riêng.

Ví dụ:

| Provider project | Contract/stub artifact | Consumer dùng |
|---|---|---|
| inventory-service | `com.acme:inventory-service:stubs:2.8.0` | InventoryClient tests |
| payment-service | `com.acme:payment-service:stubs:5.1.2` | PaymentClient tests |
| order-service | `com.acme:order-service:stubs:3.4.0` | OrderClient tests |

Consumer test dùng Stub Runner có thể tải nhiều stub artifacts nếu cấu hình và version SCC hỗ trợ. Mỗi stub vẫn đại diện một provider. Không nên dùng một artifact tổng hợp mà không truy nguyên được contract nguồn của từng provider.

SCC generated provider tests bảo vệ từng provider implementation. Orchestration logic trong checkout app vẫn cần test riêng. Nếu tổ chức đồng thời dùng Pact Broker cho lifecycle/compatibility, cần quy định rõ hệ thống nào là nguồn sự thật cho từng quan hệ; không coi SCC stub artifact là Pact Broker contract.

## 18. Chiến lược CI/CD khi một consumer có nhiều provider

Một pipeline consumer có thể chia thành các job độc lập:

```mermaid
flowchart TD
    A[Build checkout-app C42]
    B[Customer adapter Pact]
    C[Inventory adapter Pact]
    D[Pricing adapter Pact]
    E[Payment adapter Pact]
    F[Order adapter Pact]
    G[Publish all Pact files as C42]
    H[Orchestration tests]
    I[Consumer compatibility gate]
    J[Package and deploy C42]
    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
    B --> G
    C --> G
    D --> G
    E --> G
    F --> G
    A --> H
    G --> I
    H --> I
    I --> J
```

Các job có thể chạy song song để rút ngắn thời gian, nhưng release gate phải đợi mọi job bắt buộc. Một job publish Pact thành công không có nghĩa các Pact khác đã được publish.

Một pipeline có kiểm soát:

1. Tạo `CONSUMER_VERSION` từ commit hoặc artifact identity bất biến.
2. Chạy adapter contract tests riêng cho từng provider.
3. Publish mọi Pact được sinh với cùng consumer version.
4. Chạy orchestration tests cho các nhánh nghiệp vụ quan trọng.
5. Gọi `can-i-deploy` cho consumer candidate tới environment đích.
6. Kiểm tra các provider dependencies bắt buộc đều có evidence và không có job bị bỏ qua.
7. Deploy đúng artifact đã được kiểm tra.
8. Record deployment sau khi deploy thành công.

Nếu một dependency là tùy chọn theo feature flag, gate có thể cần đánh giá theo cohort hoặc deployment scope. Quy tắc phải được thể hiện rõ trong pipeline, không suy ra từ việc một Pact file vắng mặt.

## 19. `can-i-deploy` không chứng minh toàn bộ workflow runtime

Pact Broker tổng hợp compatibility evidence cho các Pact đã publish và deployment/release records đã ghi nhận. Điều đó rất hữu ích khi một consumer phụ thuộc nhiều provider, nhưng vẫn có giới hạn:

- Broker không khám phá dependency bị thiếu trong source code.
- Broker không chạy checkout workflow gọi năm provider.
- Broker không kiểm tra thứ tự gọi hoặc transaction orchestration.
- Broker không chứng minh timeout/retry/circuit breaker hoạt động đúng.
- Broker không chứng minh dữ liệu giữa provider A và B nhất quán.
- Broker không kiểm tra performance, capacity hoặc network topology.
- Broker không tự bảo đảm deployment records luôn phản ánh traffic thực tế.

Một kết quả compatibility đạt chỉ có nghĩa **các quan hệ hợp đồng được Broker biết và được đánh giá có evidence phù hợp**. Nó không phải chứng nhận toàn bộ business process.

Với candidate consumer C42, nên gọi:

```bash
pact-broker can-i-deploy \
  --pacticipant checkout-app \
  --version "$CONSUMER_VERSION" \
  --to-environment production
```

Lệnh ví dụ cần dùng đúng Broker CLI, participant, version và environment của tổ chức. Nếu Pact của một provider quan trọng không tồn tại hoặc metadata deployment thiếu, kết quả không thể bù bằng một Pact PASS khác.

## 20. Khi nào cần integration test hoặc end-to-end test?

Không cần biến mọi consumer workflow thành E2E suite. Hãy chọn theo rủi ro:

| Rủi ro | Contract test pairwise | Orchestration test | Integration/E2E |
|---|---|---|---|
| Client gửi sai URL/header/body | Rất phù hợp | Không cần | Không cần cho mọi trường hợp |
| Provider đổi response schema | Rất phù hợp | Có thể bổ sung | Không phải lớp chính |
| Consumer gọi sai thứ tự provider | Không đủ | Rất phù hợp | Có thể kiểm tra luồng thực |
| Payment timeout sau reservation | Chỉ bảo vệ từng error contract | Kiểm tra nhánh compensation logic | Cần cho side effect và integration thực |
| Hai provider có dữ liệu không nhất quán | Không đủ | Có thể kiểm tra quyết định consumer | Cần integration/consistency test |
| Tổng latency vượt SLO | Không | Hạn chế | Performance/load test |
| Authentication giữa các service | Có thể bảo vệ header/claim contract | Kiểm tra cấu hình client | Cần security/integration coverage |

Ưu tiên contract test rộng cho từng adapter vì nhanh và khoanh vùng lỗi tốt. Thêm orchestration tests cho các quyết định nghiệp vụ của consumer. Dùng integration/E2E có chọn lọc cho các workflow nhiều provider, side effect, consistency và failure mode mà test pairwise không thể mô tả.

## 21. Anti-pattern và cách xử lý

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Một Pact giả đại diện cho nhiều provider | Mất participant ownership và không thể verify từng provider đúng cách | Một Pact boundary cho từng provider |
| Mỗi job dùng consumer version khác nhau | Broker coi là nhiều application versions | Dùng chung immutable consumer version |
| Chỉ publish Pact của provider dễ test | Dependency quan trọng bị bỏ sót | Quản lý danh sách provider bắt buộc trong CI |
| Dùng một provider state để seed mọi hệ thống | Coupling giữa provider verification | State handler chỉ chuẩn bị dữ liệu provider sở hữu |
| Tất cả Pact PASS nên bỏ orchestration test | Workflow vẫn có thể gọi sai thứ tự hoặc ghép sai dữ liệu | Test orchestration riêng |
| Dùng E2E thay toàn bộ Pact tests | Suite chậm, khó khoanh vùng | Pairwise contract + orchestration + E2E chọn lọc |
| Bỏ qua provider optional mà không policy | Feature flag/cohort có thể gọi provider chưa verify | Ghi rõ scope dependency và gate |
| Retry mọi lỗi giống nhau | Duplicate side effect hoặc tải tăng khi provider lỗi | Contract error semantics và retry/idempotency policy riêng |
| Dùng `latest` cho nhiều stub/provider versions | Kết quả không tái lập | Pin version và artifact digest |
| Chỉ gate một provider | Các provider còn lại có thể không tương thích | Gate toàn bộ dependency bắt buộc |
| Xem `can-i-deploy` là E2E certification | Bỏ sót runtime coordination và resilience | Bổ sung test đúng lớp rủi ro |
| Consumer gọi provider gián tiếp nhưng tạo Pact trực tiếp sai ranh giới | Mô hình dependency sai | Contract theo caller thực sự của API/message |

## 22. Checklist cho consumer phụ thuộc nhiều provider

- [ ] Liệt kê các provider mà consumer gọi trực tiếp, phân biệt dependency bắt buộc và tùy chọn.
- [ ] Mỗi provider boundary có Pact/contract riêng và provider name chính xác.
- [ ] Tất cả Pact từ cùng một consumer artifact dùng cùng consumer version bất biến.
- [ ] Mỗi adapter test gọi client production qua mock server/stub của provider tương ứng.
- [ ] Provider states chỉ chuẩn bị dữ liệu thuộc provider đang verify.
- [ ] Không gộp nhiều provider vào một Pact hoặc một provider state tổng hợp.
- [ ] CI xác nhận tất cả contract jobs bắt buộc đã chạy và publish thành công.
- [ ] `can-i-deploy` được gọi cho consumer candidate với đúng environment đích.
- [ ] Provider deploy pipeline cũng verify các consumer versions liên quan của chính provider đó.
- [ ] Orchestration tests kiểm tra thứ tự gọi, nhánh lỗi và compensation trigger.
- [ ] Error responses, timeout và idempotency semantics được xác định riêng theo provider.
- [ ] Workflow có side effect xuyên provider được kiểm tra bằng integration tests phù hợp.
- [ ] Performance, resilience và consistency được kiểm tra ở lớp thích hợp.
- [ ] Deployment/release records phản ánh đúng consumer/provider versions đang hoạt động.
- [ ] Stub/Pact artifacts được pin version và truy nguyên về commit/build.
- [ ] Không kết luận toàn bộ workflow an toàn chỉ từ việc các Pact pairwise PASS.

**Ghi nhớ:** khi một consumer phụ thuộc nhiều provider, contract testing nên được tổ chức thành **nhiều hợp đồng pairwise độc lập**, mỗi hợp đồng bảo vệ một adapter và một provider. Pact Broker giúp tập hợp evidence và đánh giá compatibility của consumer/provider versions đã được công bố, nhưng không khám phá dependency bị thiếu hay kiểm chứng orchestration xuyên dịch vụ. Kết hợp Pact/Spring Cloud Contract với orchestration tests và integration/E2E có chọn lọc sẽ giữ được tốc độ phản hồi nhanh mà vẫn kiểm soát những rủi ro chỉ xuất hiện khi nhiều provider cùng tham gia một workflow.

