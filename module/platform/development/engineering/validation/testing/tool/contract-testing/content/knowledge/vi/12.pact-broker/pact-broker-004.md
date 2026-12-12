# Khái niệm pacticipant, phiên bản ứng dụng và nội dung hợp đồng

Trong hệ thống microservice, câu hỏi “Order Service có tương thích với Inventory Service hay không?” chưa đủ chính xác. Cần hỏi: **phiên bản nào của Order Service, phiên bản nào của Inventory Service, và những kỳ vọng hợp đồng nào đã được xác minh?**

Pact Broker giúp quản lý mối quan hệ đó. Broker không chỉ lưu một tệp JSON Pact; nó lưu các **pacticipant** (ứng dụng tham gia trao đổi hợp đồng), **phiên bản ứng dụng**, **nội dung hợp đồng** được publish, **kết quả provider verification**, đồng thời ghi nhận các phiên bản đang được triển khai hoặc phát hành nếu nhóm sử dụng tính năng quản lý môi trường. Dựa trên các liên kết này, CI/CD có thể quyết định có đủ bằng chứng tương thích để triển khai hay không.

Bài học tập trung vào ba khái niệm dễ nhầm nhất:

1. **Pacticipant:** danh tính ổn định của một ứng dụng tham gia hệ sinh thái contract testing.
2. **Application version:** một phiên bản bất biến, truy vết được tới build hoặc commit của ứng dụng đó.
3. **Pact content:** những tương tác và matching rules mô tả kỳ vọng consumer đặt lên provider.

Hiểu rõ ba lớp này là nền tảng để sử dụng Pact JVM, Pact Broker và `can-i-deploy` đúng cách trong dự án Java/Spring. Những ví dụ bên dưới dùng Order Service, Inventory Service và Shipping Service; định danh, phiên bản và lệnh đều là dữ liệu minh họa, không phải kết quả đã chạy trên một Broker cụ thể.

## 1. Bối cảnh: consumer-driven contract không giống shared schema

Giả sử Order Service sử dụng một API của Inventory Service:

```http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-1201","quantity":2}
```

Consumer mong response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-1201","status":"RESERVED"}
```

Trong **Pact consumer test**, Order Service mô tả interaction và chạy HTTP client thật trước Pact mock server. Pact JSON được tạo ra phản ánh **điều consumer cần**. Trong **Pact provider verification**, Inventory Service đọc Pact và kiểm tra ứng dụng provider thật trả đúng với kỳ vọng đó ở provider state tương ứng.

Để điều phối nhiều repository, hai nhóm publish và verify contract qua Pact Broker:

```mermaid
flowchart LR
    A[OrderService commit A] --> B[Pact consumer test]
    B --> C[Pact content X]
    C --> D[Pact Broker]
    E[InventoryService commit P] --> F[Provider verification]
    D --> F
    F --> G[Verification result]
    G --> D
    D --> H[Compatibility decision]
```

Một Pact thành công phía consumer chưa chứng minh provider thật đã đáp ứng nó. Ngược lại, một kết quả verification thành công trên provider build cũ không mặc nhiên chứng minh build mới tương thích. Broker cần **gắn đúng bằng chứng với các phiên bản**.

Pact Broker không thay thế OpenAPI, JSON Schema, AsyncAPI hay Spring Cloud Contract. Các công cụ đó cũng có thể mô tả interface, nhưng Pact Broker đặc biệt hữu ích khi phải liên kết **consumer-generated interactions** với kết quả **provider verification** trong các luồng triển khai độc lập.

## 2. Pacticipant là gì?

**Pacticipant** là danh tính một ứng dụng/hệ thống tham gia vào một hoặc nhiều quan hệ hợp đồng Pact. Trong phần lớn hệ thống Java/Spring, một pacticipant tương ứng với một service triển khai độc lập, ví dụ:

- `OrderService` — consumer của Inventory API.
- `InventoryService` — provider của Inventory API.
- `ShippingService` — consumer của Inventory API và có thể là provider của service khác.
- `BillingService` — một ứng dụng khác tương tác với Order hoặc Inventory.

**Pacticipant không phải** là user đăng nhập vào Broker, CI runner, Kafka topic, repository Git hoặc một phiên bản của ứng dụng. Nó là tên logic ổn định để Broker tổ chức contract relations và application versions.

### 2.1. Một ứng dụng có thể là consumer và provider cùng lúc

Ví dụ:

```mermaid
flowchart LR
    O[OrderService] -->|consumer của| I[InventoryService]
    S[ShippingService] -->|consumer của| I
    B[BillingService] -->|consumer của| O
```

`OrderService` là **consumer** khi gọi Inventory API, nhưng là **provider** khi Billing Service gọi Order API. Broker vẫn chỉ cần một pacticipant tên `OrderService`; vai trò là thuộc tính của **quan hệ contract** chứ không phải hai danh tính bắt buộc.

Điều này rất quan trọng khi một CI pipeline vừa publish Pact của service với tư cách consumer vừa publish verification results của service với tư cách provider. Không nên tạo `OrderServiceConsumer` và `OrderServiceProvider` chỉ vì cùng một ứng dụng có hai vai trò, nếu nhóm thực sự triển khai chúng như một đơn vị version chung.

### 2.2. Pacticipant khác môi trường triển khai

`InventoryService` triển khai ở `dev`, `staging` và `production` thường vẫn là **cùng một pacticipant**, với các application versions khác nhau ở mỗi môi trường.

Không nên tự tạo ba pacticipant `InventoryServiceDev`, `InventoryServiceStage`, `InventoryServiceProd` chỉ để biểu diễn ba môi trường. Làm vậy sẽ chia cắt lịch sử hợp đồng và khiến Broker khó biết các phiên bản đã triển khai thuộc cùng một ứng dụng. Môi trường nên được biểu diễn bằng tính năng ghi nhận deployment/release khi workflow sử dụng chúng.

Ngoại lệ chỉ hợp lý nếu đây thực sự là các ứng dụng độc lập có tên và vòng đời riêng, không chỉ một service chạy ở các namespace khác nhau.

## 3. Đặt tên pacticipant có chiến lược

Tên pacticipant được dùng để nối các thao tác:

- `@Pact(consumer = "OrderService", provider = "InventoryService")`.
- Pact JSON được sinh từ consumer test.
- `@Provider("InventoryService")` trong provider verification.
- Bản ghi application version và hợp đồng trên Broker.
- Các lệnh kiểm tra tương thích và ghi nhận deployment.

Một lỗi ký tự nhỏ có thể làm Broker xem đó là một ứng dụng khác:

| Tên đã dùng | Tên mới vô tình xuất hiện | Rủi ro |
|---|---|---|
| `InventoryService` | `inventory-service` | Hai pacticipant khác nhau nếu Broker phân biệt chính xác tên |
| `OrderService` | `order-service-v2` | Lịch sử phiên bản bị chia, trừ khi v2 là ứng dụng độc lập thật |
| `ShippingService` | `ShippingAPI` | Pipeline publish/verify không nối đúng quan hệ |
| `BillingService` | `BillingService-staging` | Trộn danh tính ứng dụng với môi trường |

Khuyến nghị:

1. Chốt **một tên chính thức** cho mỗi service triển khai độc lập.
2. Đặt nó trong cấu hình được tái sử dụng bởi consumer và provider tests.
3. Dùng chính xác tên đó trong Broker publish, verification và deployment recording.
4. Có quy trình quản trị khi đổi tên; không chỉ sửa một annotation rồi để Pact cũ mất liên kết.
5. Không nhét commit hash, branch hoặc environment vào tên pacticipant. Những thông tin đó thuộc về **phiên bản** và **metadata**.

Với API gồm nhiều service triển khai độc lập, không nhất thiết đặt mọi thứ chung một pacticipant chỉ vì cùng repository hoặc cùng nhóm phát triển. Ranh giới hữu ích là **đơn vị có thể build, verify và triển khai độc lập**.

## 4. Application version là gì?

Một pacticipant có thể có nhiều **application versions**. Mỗi version nên định danh một trạng thái mã nguồn/build **bất biến** của chính pacticipant đó.

Ví dụ:

```text
Pacticipant: OrderService
  Version: 8a6b1f2   (commit consumer A)
  Version: b7e20cd   (commit consumer B)
  Version: 6d92a10   (commit consumer C)

Pacticipant: InventoryService
  Version: 2c91e33   (commit provider P)
  Version: 72bb4a0   (commit provider Q)
```

`8a6b1f2` chỉ là version string minh họa, không phải SHA thật. Trong hệ thống thực tế, có thể dùng Git commit SHA đầy đủ, build ID bất biến, release identifier hoặc một cách kết hợp đã được chuẩn hóa.

### 4.1. Version thuộc về từng pacticipant

Hai service có thể cùng string `1.8.0` mà đó vẫn là hai application versions **khác nhau**:

```text
OrderService       version 1.8.0
InventoryService   version 1.8.0
```

Broker gắn phiên bản với tên pacticipant. Không có khái niệm rằng mọi service version `1.8.0` đều dùng chung một build hoặc một contract. Khi truy vấn tương thích, luôn phải quan tâm **cặp pacticipant + version**, không chỉ version string.

### 4.2. Version không phải branch, tag hay environment

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Pacticipant | `OrderService` | Ứng dụng nào? |
| Application version | `8a6b1f2...` | Build/commit nào? |
| Branch | `feature/reservation-v2`, `main` | Version được xây dựng từ nhánh nào? |
| Tag (legacy hoặc bổ sung khi dùng) | `release-1.8` | Nhãn để phân loại một version |
| Environment | `staging`, `production` | Version nào đang được triển khai/phát hành ở đâu? |
| Pact content | Nội dung JSON và matching rules | Consumer version này cần provider làm gì? |
| Verification result | Provider version P verified Pact X = pass/fail | Bằng chứng tương thích của implementation |

Một branch có thể chứa nhiều commits. Một môi trường có thể thay đổi version nhiều lần. Do đó dùng `main` hoặc `production` làm **application version string** làm mất khả năng truy vết và dễ dẫn tới sai tương thích.

### 4.3. Chọn version có tính bất biến

Giả sử CI dùng:

```text
OrderService version = latest
```

Hôm nay “latest” trỏ commit A; ngày mai cùng version string “latest” lại trỏ commit B. Nếu hai commit sinh Pact khác nhau, Broker không thể diễn giải một version nhất quán và kết quả xác minh trước đó có thể bị hiểu nhầm.

Tốt hơn:

```text
OrderService version = commit SHA hoặc build ID bất biến
```

Nếu cần hiển thị version dễ đọc, có thể giữ release label hoặc tag song song nhưng không thay thế định danh build chính. Với deployment trên container, cũng nên bảo đảm version có thể nối tới image digest hoặc image build tương ứng, tránh một Docker tag trôi nổi bị gán lại.

## 5. Pact content là gì?

**Pact content** là nội dung hợp đồng mô tả những interaction giữa **một consumer và một provider**. Với HTTP Pact, thường gồm:

- Consumer name và provider name.
- Danh sách interactions: description, provider state(s), request và response.
- HTTP method, path, query, headers, body theo những gì consumer thực sự dựa vào.
- Matching rules để phân biệt literal cần đúng chính xác với dữ liệu động.
- Generators nếu được sử dụng và được toolchain hỗ trợ.
- Metadata về Pact specification và thư viện đã tạo hợp đồng.

Với message Pact, content có thể mô tả message body, metadata và interactions bất đồng bộ, thay vì HTTP request/response. Broker quản lý cả hai loại nội dung theo khả năng và specification được hỗ trợ.

### 5.1. Ví dụ Pact JSON rút gọn

```json
{
  "consumer": {"name": "OrderService"},
  "provider": {"name": "InventoryService"},
  "interactions": [
    {
      "description": "create a reservation for available stock",
      "providerStates": [
        {"name": "SKU-1201 has at least two units available"}
      ],
      "request": {
        "method": "POST",
        "path": "/api/reservations",
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "sku": "SKU-1201",
          "quantity": 2
        }
      },
      "response": {
        "status": 201,
        "headers": {
          "Content-Type": "application/json"
        },
        "body": {
          "reservationId": "res-1201",
          "status": "RESERVED"
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
```

Ví dụ **lược bớt matching rules/generators và metadata chi tiết** để giải thích cấu trúc, không phải artifact đầy đủ được tạo từ một phiên bản Pact JVM cụ thể. Trong thực tế, nếu `reservationId` được định nghĩa bằng type matcher, Pact file sẽ có matching rule tương ứng. Không nên xóa matching rules khỏi một artifact sinh thật rồi tự publish bản đã giản lược này.

Trong nội dung trên:

- `consumer.name` và `provider.name` là danh tính pacticipant.
- `description` là tên interaction giúp con người xác định mục đích.
- `providerStates` là những tiền điều kiện provider phải chuẩn bị khi verification.
- `request` mô tả lời gọi consumer kỳ vọng gửi.
- `response` mô tả response consumer cần nhận.
- `metadata.pactSpecification.version` chỉ ra **phiên bản định dạng/specification của Pact**, **không phải** version OrderService hay InventoryService.

### 5.2. Pact JSON thường không phải nơi định nghĩa application version

Tên file ví dụ:

```text
build/pacts/OrderService-InventoryService.json
```

chỉ thể hiện cặp ứng dụng; nó không nhất thiết chứa commit SHA. Khi **publish lên Broker**, pipeline gửi thêm thông tin `consumer-app-version` và thường là branch. Broker liên kết **application version** với **Pact content** được publish.

Đó là lý do không nên suy version ứng dụng từ tên tệp Pact. Một tệp có tên giống nhau có thể được sinh ở các commit khác nhau, với nội dung giống nhau hoặc khác nhau.

### 5.3. Nội dung hợp đồng là dữ liệu kiểm thử, không phải toàn bộ mô tả API

Một Pact có thể chỉ gồm một số endpoint mà OrderService dùng. Inventory Service có thể cung cấp hàng chục endpoint khác không xuất hiện trong Pact ấy.

Pact không tự thay thế OpenAPI hoặc toàn bộ regression suite. Nó trả lời câu hỏi: **provider version này có đáp ứng những interaction do consumer version kia công bố hay không?**

## 6. Quan hệ giữa pacticipant, application version và Pact content

Hãy xét ba commits của OrderService:

| Consumer version | Thay đổi mã consumer | Pact content |
|---|---|---|
| `O-A` | Initial reservation client | `P1` |
| `O-B` | Refactor logging, không đổi giao tiếp | `P1` |
| `O-C` | Consumer bắt đầu đọc thêm `expiresAt` | `P2` |

Cả `O-A` và `O-B` đều là hai **application versions** khác nhau, nhưng có thể publish **cùng Pact content P1**. `O-C` tạo content P2 vì kỳ vọng response thay đổi.

```mermaid
flowchart LR
    OA[OrderService O-A] --> P1[Pact content P1]
    OB[OrderService O-B] --> P1
    OC[OrderService O-C] --> P2[Pact content P2]
    P1 --> IP[InventoryService]
    P2 --> IP
```

Đây là điểm quan trọng: **một application version không đồng nghĩa một Pact content duy nhất mới**, và **mỗi commit không bắt buộc phải tạo contract khác nội dung**.

Pact Broker có thể sử dụng danh tính/nội dung tương đương để tối ưu lưu trữ và tái sử dụng các bằng chứng verification phù hợp. Về mặt logic, hãy hình dung mỗi publication liên kết một consumer application version với một phiên bản nội dung hợp đồng; đừng suy ra từ việc một tệp JSON được sinh lại rằng một provider implementation phải chạy lại mọi xác minh nếu các điều kiện tương đương đã được Broker ghi nhận.

Tuy nhiên, việc **tái sử dụng kết quả** phụ thuộc vào cách Broker xác định nội dung tương đương, quan hệ provider version và chính sách selectors/compatibility. Không có nghĩa verification của một provider build cũ luôn hợp lệ cho build mới.

### 6.1. Một consumer version có thể có nhiều hợp đồng

OrderService có thể gọi cả Inventory Service và Payment Service. Cùng một consumer application version `O-C` có thể publish:

```text
OrderService O-C
  -> Pact content P2 with InventoryService
  -> Pact content Q5 with PaymentService
```

Không nên nhầm việc một consumer version gắn với nhiều Pact **cho các provider khác nhau** với việc một consumer version được phép tùy tiện đổi nội dung Pact **của cùng cặp ứng dụng** sau khi đã publish. Trên CI nên áp dụng tính bất biến và quản trị re-publication rõ ràng.

### 6.2. Nhiều consumer có thể đặt kỳ vọng khác nhau lên cùng provider

```text
OrderService O-C  -- Pact P2 --> InventoryService
ShippingService S-A -- Pact R1 --> InventoryService
BillingService B-D  -- Pact T3 --> InventoryService
```

InventoryService muốn triển khai phiên bản mới phải xét **các consumer versions đang cần hỗ trợ**, không chỉ Pact của OrderService. Nếu ShippingService còn cần field `warehouse` mà OrderService không dùng, việc bỏ `warehouse` có thể phá ShippingService dù contract OrderService vẫn xanh.

## 7. Ba loại phiên bản tuyệt đối không nên đánh đồng

Trong báo cáo CI thường xuất hiện nhiều version string:

| Version | Thuộc về | Ví dụ | Dùng để trả lời câu hỏi |
|---|---|---|---|
| **Consumer application version** | Consumer pacticipant | `OrderService / O-C` | Consumer build nào đang yêu cầu contract? |
| **Provider application version** | Provider pacticipant | `InventoryService / I-Q` | Provider build nào đã chạy verification? |
| **Pact specification version** | Định dạng và matcher semantics của Pact | `V3` hoặc `V4` theo công cụ | Verifier có hiểu artifact và matcher không? |
| **Business API version** | Giao diện nghiệp vụ do đội API công bố | `/v1/reservations` | Consumer đang dùng version API nào? |
| **Event schema version** | Payload sự kiện bất đồng bộ | `eventVersion = 2` | Decoder dùng dạng message nào? |
| **Artifact/content identity** | Một nội dung Pact cụ thể | `P2` / mã định danh content | Những interaction và rules nào đã được verify? |

Một Pact specification version cao hơn không đồng nghĩa application version cao hơn; một Spring Boot application version `2.7.0` cũng không phải Pact spec v2.7. Tương tự, `eventVersion=2` nằm trong payload Kafka không có nghĩa toàn bộ InventoryService đang ở application version 2.

### 7.1. Vì sao cần biết Pact specification version?

Pact V2/V3/V4 có các khả năng khác nhau liên quan interactions, matching rules, generators và messaging. Consumer JVM có thể sinh một Pact artifact mà provider verifier cũ không hiểu đầy đủ.

Khi đó lỗi có thể thuộc **toolchain compatibility**, không phải provider response. Cần thống nhất phiên bản Pact JVM consumer/provider và các plugin hoặc specification cần thiết. Không “hạ” matcher bằng cách xóa các rules quan trọng mà chưa đánh giá lại yêu cầu consumer.

## 8. Publishing không phải verification

Một lifecycle đầy đủ:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    C->>C: Chạy Pact consumer tests
    C->>B: Publish Pact content + consumer version/branch
    Note over B: Gắn nội dung contract với version consumer
    P->>B: Lấy Pact của các consumer liên quan
    P->>P: Setup provider state, verify implementation
    P->>B: Publish result + provider version
    Note over B: Lưu bằng chứng theo quan hệ version/content
    C->>B: can-i-deploy trước release
    B-->>C: Đánh giá dựa trên bằng chứng đã biết
```

Có ba thao tác phải tách biệt:

1. **Publish Pact:** đăng kỳ vọng của một consumer version.
2. **Publish verification result:** ghi bằng chứng một provider version đáp ứng hoặc không đáp ứng một Pact content.
3. **Record deployment/release:** thông báo một application version đang được sử dụng trong môi trường nào để Broker có đủ ngữ cảnh đánh giá.

Chỉ thực hiện bước 1 không tạo ra kết quả tương thích. Chỉ chạy verification cục bộ nhưng không publish result có thể khiến Broker **chưa biết** bằng chứng đó. Và nếu không ghi nhận deployment/release, các phép kiểm tra theo môi trường có thể thiếu thông tin về những version đang chạy thực tế.

## 9. Ví dụ Java/Spring: consumer tạo Pact content

Một Pact consumer test với JUnit Jupiter dùng tên pacticipant ổn định:

```java
import au.com.dius.pact.consumer.Pact;
import au.com.dius.pact.consumer.dsl.PactDslJsonBody;
import au.com.dius.pact.consumer.dsl.PactDslWithProvider;
import au.com.dius.pact.consumer.MockServer;
import au.com.dius.pact.consumer.junit5.PactConsumerTestExt;
import au.com.dius.pact.consumer.junit5.PactTestFor;
import au.com.dius.pact.core.model.RequestResponsePact;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(PactConsumerTestExt.class)
class InventoryClientPactTest {

    @Pact(
        consumer = "OrderService",
        provider = "InventoryService"
    )
    RequestResponsePact reserveStock(PactDslWithProvider builder) {
        return builder
            .given("SKU-1201 has at least two units available")
            .uponReceiving("a request to reserve available stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("sku", "SKU-1201")
                .integerValue("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of("Content-Type", "application/json"))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-1201")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveStock")
    void canReserve(MockServer mockServer) {
        InventoryClient client =
            new InventoryClient(mockServer.getUrl());

        ReservationResponse result =
            client.reserve("SKU-1201", 2);

        assertEquals("RESERVED", result.status());
        assertNotNull(result.reservationId());
    }
}
```

`InventoryClient` và `ReservationResponse` là các lớp phía OrderService do dự án tự xây dựng; ví dụ nhấn mạnh cấu trúc Pact, không phải source class độc lập nếu chưa có adapter.

Ở đây:

- Tên pacticipant được khai báo trong `@Pact`.
- Interaction và matching rules được sinh thành **Pact content**.
- Application version **không** được xác định bởi tên test class; CI cung cấp version khi publish.
- `given(...)` là provider state sẽ cần được InventoryService triển khai khi verify.
- Consumer test chỉ gọi Pact mock server; nó không chứng minh InventoryService hiện đang trả `201`.

### 9.1. Không viết test chỉ để có JSON trông đúng

Nếu test tự tạo một request khác với HTTP adapter production, Pact có thể xanh trong khi OrderService thật gửi path/header sai. Hãy gọi **client thật** như `InventoryClient.reserve(...)`, với URL được inject từ `mockServer.getUrl()`.

Nếu test chạy nhưng chưa hề gửi request vào mock hoặc tương tác được định nghĩa không được thực thi, không nên publish Pact rồi gắn “consumer contract pass”. Cần đọc toàn bộ kết quả test và bảo đảm interaction đã được sử dụng thành công.

## 10. Publish Pact với application version và branch

Một lệnh minh họa khi dự án đã có Pact Broker CLI và artifact từ Gradle:

```bash
pact-broker publish build/pacts \
  --consumer-app-version "<immutable-consumer-version>" \
  --branch "main" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

Lệnh trên minh họa cú pháp publish thường dùng; CLI version, đường dẫn artifact, token và các tùy chọn xác thực phải phù hợp hạ tầng đang dùng. Với Maven có thể dùng thư mục Pact artifact khác, ví dụ `target/pacts`.

Quan trọng:

- `--consumer-app-version` xác định **phiên bản OrderService**, không phải phiên bản InventoryService.
- `--branch` biểu diễn branch chứa consumer version; nó không thay thế version.
- Các Pact JSON có trong thư mục được publish cùng consumer application version tương ứng.
- Broker URL và token thuộc cấu hình CI/secret store; không commit credential hoặc in token thật vào log.
- Nếu workflow dùng plugin Gradle/Maven để publish Pact thay vì CLI, các khái niệm version và branch **không đổi**.

### 10.1. Đặt version từ commit build, không từ thời điểm chạy CLI

Một chính sách khả thi:

```text
consumer-app-version = Git commit SHA của OrderService build
consumer branch      = branch gốc của commit đó
contract artifacts   = sinh từ test run của chính commit đó
```

Nếu pipeline publish artifact của commit A với version B, Broker sẽ lưu một mối quan hệ sai. Điều này có thể khiến `can-i-deploy` đưa ra đánh giá dựa trên bằng chứng không đại diện cho binary sắp triển khai.

Để phòng tránh, pipeline có thể:

1. Build và chạy consumer tests từ commit xác định.
2. Sinh Pact artifacts trong cùng job hoặc lấy build artifact có provenance rõ.
3. Publish đúng artifacts với version của commit ấy.
4. Gắn image/binary triển khai với cùng version hoặc một ánh xạ bất biến.
5. Không publish Pact từ thư mục build đã chứa kết quả của lần chạy trước.

## 11. Vì sao một Pact content có thể gắn với nhiều application versions?

Ví dụ OrderService có hai commits:

```text
Commit O-A:
  Change: thêm log cho retry
  Pact: P1

Commit O-B:
  Change: đổi cấu hình metrics
  Pact: P1
```

Nếu hai lần chạy consumer test sinh **nội dung hợp đồng tương đương**, Broker có thể liên kết cả hai consumer application versions tới cùng một pact content. Provider verification của content P1 với provider version I-P có thể đóng góp bằng chứng cho quan hệ với cả O-A và O-B theo cách Broker xử lý các liên kết nội dung và kết quả.

Điểm này có hai lợi ích:

- Không bắt provider thực thi lại toàn bộ tests chỉ vì consumer đổi code không ảnh hưởng contract, nếu bằng chứng phù hợp đã tồn tại.
- Không đánh đồng commit mới với thay đổi giao diện; lịch sử cho biết **mã triển khai đổi nhưng expectation vẫn như cũ**.

Nhưng không có nghĩa:

- Provider version I-Q mới tự nhận kết quả xanh của I-P.
- Consumer version O-C có Pact P2 tự nhận bằng chứng dành cho P1.
- Một interaction bị sửa trên branch khác sẽ tự được coi là tương đương chỉ vì tên file Pact giống nhau.

Nên coi Pact content identity như một yếu tố của ma trận compatibility, không phải một version string có thể chọn tùy ý.

### 11.1. Content giống nhau về “ý nghĩa” có chắc được Broker xem là giống nhau?

Không nên mặc định. Hai artifact có thể diễn đạt yêu cầu gần giống nhưng khác tên interaction, metadata, thứ tự phần tử, matching rules hoặc định dạng serialization. Cơ chế nhận diện/khử trùng lặp nội dung của Broker hoạt động theo quy tắc triển khai và phiên bản của chính Broker.

Vì thế đừng đổi description, matcher hoặc metadata một cách tùy tiện và kỳ vọng Broker chắc chắn tái sử dụng mọi verification. Cần đánh giá artifact được publish và thông tin Broker thực sự lưu.

## 12. Khi nội dung hợp đồng thay đổi nhưng phiên bản ứng dụng không đổi

Một tình huống sai quy trình:

```text
Ngày thứ nhất:
  OrderService version O-A -> Pact content P1

Ngày thứ hai:
  OrderService vẫn version O-A -> Pact content P2
```

Nếu cùng một version string được dùng cho hai build hoặc hai nội dung contract khác nhau, các báo cáo không còn chứng minh một trạng thái ứng dụng bất biến. Tùy cấu hình/phiên bản Broker, một phép publish có thể bị từ chối, gây lỗi hoặc tạo quan hệ khó diễn giải.

**Chính sách nên áp dụng:** một consumer application version đại diện cho một trạng thái build bất biến; không tùy tiện sửa và republish contract của cùng version sau khi đã dùng để ra quyết định triển khai.

Nếu cần cập nhật contract vì consumer đã thay đổi thực sự:

1. Sửa mã/test consumer.
2. Tạo application version mới tương ứng.
3. Chạy lại Pact consumer tests.
4. Publish Pact content mới gắn với version mới.
5. Provider lấy content mới để verify.
6. Dùng kết quả của version mới để đánh giá triển khai.

Không “sửa Pact JSON trực tiếp trên Broker” như một cách điều chỉnh kỳ vọng cho hợp với implementation lỗi; điều đó làm mất quan hệ giữa hợp đồng và hành vi consumer đã kiểm tra.

## 13. Version provider và verification result

Ở phía InventoryService, Pact provider test có thể dùng JUnit Jupiter test template:

```java
@Provider("InventoryService")
@PactFolder("src/test/resources/pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        if (context != null) {
            context.setTarget(
                new HttpTestTarget("localhost", port)
            );
        }
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU-1201 has at least two units available")
    void stockAvailable() {
        inventoryFixture.replaceAvailable("SKU-1201", 5);
    }
}
```

Đoạn mã là khung minh họa, giả định đã có imports, Spring Boot provider implementation thật và `inventoryFixture` riêng cho test. Có thể cấu hình Broker làm nguồn Pact trong CI thay vì `@PactFolder` cục bộ. Mục đích ở đây là làm rõ **provider version** liên quan đến build đang chạy class này.

Ví dụ:

```text
InventoryService version I-P:
  verified Pact P1 -> PASS

InventoryService version I-Q:
  verified Pact P1 -> FAIL
```

Không mâu thuẫn: một refactor trong I-Q có thể đổi response và làm hỏng P1, dù I-P đã verify thành công. Vì thế CI phải gắn result với đúng **provider application version**.

Provider verification result không phải là đặc tính vĩnh viễn của Pact content nói riêng; nó là bằng chứng kết hợp **provider implementation version + contract content đã xác minh + outcome** theo dữ liệu và khả năng lưu trữ của Broker.

### 13.1. Provider state phải đúng, nếu không result có thể gây hiểu nhầm

Pact interaction có `given("SKU-1201 has at least two units available")`. Nếu test database hết hàng và handler không reset state, actual response sẽ là `409` thay vì `201`. Cần phân biệt:

- Implementation provider sai so với contract.
- Test setup/provider state không được chuẩn bị đúng.
- Request routing, authentication hay serialization trong môi trường verification khác production.

Kết quả đỏ cần được điều tra có ngữ cảnh, không sửa Pact cho hợp với dữ liệu fixture sai. Kết quả xanh cần được kiểm tra trên implementation thật; đừng mock toàn bộ provider endpoint chỉ để trả response mẫu.

## 14. Ma trận tương thích: không phải một cờ true/false cho toàn bộ hệ thống

Ví dụ:

| Consumer version | Pact content | Provider version | Verification | Diễn giải |
|---|---|---|---|---|
| OrderService `O-A` | `P1` | InventoryService `I-P` | PASS | Bằng chứng I-P đáp ứng P1 |
| OrderService `O-B` | `P1` | InventoryService `I-P` | PASS hoặc bằng chứng nội dung tương đương | O-B có thể cùng expectation với O-A |
| OrderService `O-C` | `P2` | InventoryService `I-P` | FAIL | I-P thiếu yêu cầu mới |
| OrderService `O-C` | `P2` | InventoryService `I-Q` | PASS | I-Q đáp ứng P2 |
| ShippingService `S-A` | `R1` | InventoryService `I-Q` | Chưa biết | Chưa đủ thông tin để kết luận |

Bảng minh họa; trường “PASS hoặc bằng chứng nội dung tương đương” phụ thuộc khả năng và dữ liệu Broker đã ghi nhận, không phải một phép gán thủ công.

**Thiếu verification không tương đương PASS.** Nếu I-Q đã verify P2 nhưng chưa verify R1 của ShippingService, không thể kết luận ShippingService S-A tương thích với I-Q. Tùy chính sách Broker/CI, `can-i-deploy` có thể trả kết quả chưa đủ bằng chứng hoặc phản ánh các quy tắc tương thích đã được cấu hình.

Các câu hỏi đúng là:

- Version nào đang thực sự chạy trong môi trường đích?
- Chúng tương tác theo những Pact content nào?
- Provider versions sắp triển khai đã có kết quả verification tương ứng chưa?
- Có consumer nào còn hỗ trợ Pact cũ mà provider mới đã phá vỡ không?
- Có version nào được release/triển khai nhưng chưa ghi nhận trên Broker không?

## 15. Branch và tag liên quan thế nào tới application version?

**Branch** tổ chức quá trình phát triển, ví dụ `main` hoặc `feature/reservation-expiry`. Một branch có nhiều application versions theo thời gian.

```text
Branch main:
  OrderService O-A -> Pact P1
  OrderService O-B -> Pact P1
  OrderService O-C -> Pact P2

Branch feature/payment-audit:
  OrderService O-F -> Pact Q1
```

Để provider CI chọn Pact liên quan, Broker hỗ trợ các cách chọn phiên bản consumer (selectors) dựa trên branch, mainline và những tiêu chí phù hợp tùy workflow/version. Các tag legacy cũng có thể được một số hệ thống dùng; đừng coi tag và first-class branch là một khái niệm hoàn toàn giống nhau.

Một số lựa chọn chính sách phổ biến:

- Provider trên main xác minh các Pact có ý nghĩa với consumer main branch và consumer đang deployed/released.
- Feature branch có thể verify Pact từ feature branch tương ứng theo workflow phối hợp.
- WIP/pending mechanisms, khi được cấu hình, giúp provider CI nhận biết contract mới chưa được provider hỗ trợ mà không che mất thông tin incompatibility.
- Cổng triển khai cuối cùng phải dựa vào matrix compatibility phù hợp với **môi trường và phiên bản**, không chỉ màu xanh của một job lựa chọn vài Pact.

### 15.1. Pending Pact không có nghĩa tương thích

Một Pact mới có thể được đánh dấu/present như pending trong provider verification workflow. Cơ chế pending (nếu dùng) giúp một provider branch không bị chặn liên tục bởi một contract mới chưa được hỗ trợ; **kết quả xác minh thất bại vẫn là thất bại về tương thích với contract đó**.

Không nên xem “CI provider xanh vì failure được xử lý như pending” là bằng chứng `can-i-deploy` chắc chắn cho cặp phiên bản. Khi quyết định phát hành, cần xem outcome thực tế và sự đầy đủ của verification results.

## 16. Môi trường triển khai: version nào đang có mặt?

Một ví dụ:

```text
Production:
  OrderService O-B
  InventoryService I-P
  ShippingService S-A

Staging:
  OrderService O-C
  InventoryService I-Q
  ShippingService S-A
```

Để kiểm tra `InventoryService I-Q` có thể triển khai vào production, Broker cần biết các consumer versions ở production (ví dụ OrderService O-B, ShippingService S-A), các Pact content tương ứng và kết quả verification của I-Q đối với chúng.

Nếu chỉ biết các branch mới nhất mà không biết version nào đã deploy, việc kết luận “version mới nhất tương thích” có thể bỏ qua một consumer cũ đang chạy ở production.

Broker có các workflow ghi nhận deployment hoặc release cho pacticipants và environments, tùy loại phân phối ứng dụng. Dữ liệu này không nên được suy từ commit mới nhất trên Git, mà phải được **pipeline triển khai ghi nhận sau khi thực sự deploy/release**.

### 16.1. Deploy và release là hai sự kiện vận hành khác nhau

Với một microservice chạy trên Kubernetes, “deployment” thường là bản được triển khai vào môi trường cụ thể. Với một thư viện hoặc ứng dụng phân phối cho bên khác cài đặt, “release” có thể phù hợp hơn vì nhiều version được sử dụng đồng thời mà nhóm không biết từng runtime.

Lựa chọn cách ghi nhận nên phản ánh mô hình vận hành. Nếu một consumer có nhiều instance/version cùng hoạt động trong rolling deployment, phải cân nhắc các phiên bản cùng tồn tại trong thời gian chuyển tiếp.

Không nên mặc định một môi trường chỉ có đúng một application version mọi lúc; thực tế blue/green, canary và rolling update có thể cần kiểm tra tương thích với nhiều version.

## 17. Dùng can-i-deploy đúng cách

`can-i-deploy` là cơ chế hỏi Broker: **dựa trên những contract và verification results đã biết, version ứng dụng này có đủ bằng chứng tương thích với những version liên quan tại nơi muốn triển khai không?**

Một lệnh minh họa nếu nhóm dùng Pact Broker CLI:

```bash
pact-broker can-i-deploy \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --to-environment "production" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

Đây là ví dụ cách đưa **pacticipant + application version + môi trường đích** vào cùng một câu hỏi. Cú pháp/tùy chọn cần đối chiếu Pact Broker CLI version đang triển khai; không nên copy token thật vào script.

Khi lệnh trả “không thể deploy” hoặc “không đủ dữ liệu”, cần xem:

- Broker có biết consumer version đó không?
- Pact content đã được publish chưa?
- Provider versions ở môi trường đích đã được record chưa?
- Kết quả verification có thuộc về **provider version và content hiện tại** không?
- Có consumer/provider nào thiếu tương tác đã verify?
- Có failure thật hay chỉ thiếu bằng chứng?
- Pipeline chọn đúng environment và đúng pacticipant chưa?

**Không dùng `can-i-deploy` để thay thế việc chạy test.** Nó đánh giá dữ liệu đã publish, không tự khởi động Spring Boot provider, setup database hay gửi HTTP request.

### 17.1. Sau khi deploy, cần ghi nhận version thực

Một lệnh minh họa khác:

```bash
pact-broker record-deployment \
  --pacticipant "OrderService" \
  --version "<immutable-consumer-version>" \
  --environment "production" \
  --broker-base-url "https://pact-broker.example.test" \
  --broker-token "<ci-secret>"
```

Chỉ ghi deployment sau khi việc triển khai tương ứng đã thực sự hoàn tất theo tiêu chí vận hành của nhóm. Ghi trước hoặc ghi sai version sẽ khiến các lần kiểm tra sau dựa trên trạng thái môi trường không đúng.

Với những ứng dụng phù hợp mô hình release hơn, cần sử dụng cơ chế ghi nhận release tương ứng thay vì biến một release thành deployment giả. Việc này ảnh hưởng tới cách Broker xác định các version đang được sử dụng.

## 18. Một case study: content không đổi, version thay đổi

Giả sử:

1. `OrderService O-A` publish Pact `P1`. InventoryService `I-P` verify P1 thành công.
2. `OrderService O-B` chỉ sửa logging, sinh lại Pact P1 tương đương.
3. InventoryService `I-P` chưa thay đổi.
4. Nhóm muốn deploy O-B vào production đang chạy I-P.

Điểm cần xét:

- O-B là **application version mới**.
- Nội dung Pact mà O-B cần có thể **không đổi**.
- I-P đã có bằng chứng về P1, có thể hữu ích nếu Broker công nhận content tương đương.
- Cổng deployment vẫn phải kiểm tra quan hệ trong Broker chứ không chỉ suy “mã không đổi API nên chắc tương thích”.
- Sau khi O-B deploy thành công, pipeline phải ghi nhận version đó ở môi trường tương ứng.

Nếu O-B dùng một HTTP client mới nhưng Pact test không gọi client thật, P1 có thể được sinh không phản ánh request production. Đây là lỗi **chất lượng consumer contract test**, không phải lỗi Broker. Versioning đúng không cứu được một test mô tả sai hành vi consumer.

## 19. Case study: content thay đổi, provider chưa hỗ trợ

OrderService O-C bắt đầu đọc `expiresAt` để hủy reservation quá hạn:

```json
{
  "reservationId": "res-1201",
  "status": "RESERVED",
  "expiresAt": "2026-12-12T12:30:00Z"
}
```

Consumer test mới thêm một matcher yêu cầu `expiresAt` là timestamp UTC theo định dạng đã công bố. Pact P2 khác P1, vì kỳ vọng của consumer tăng lên.

Nếu InventoryService I-P vẫn trả response không có `expiresAt`, provider verification của I-P với P2 sẽ fail. Cách xử lý có thể là:

- Nâng provider lên I-Q để bổ sung field cần thiết, verify P1 và P2 khi còn các consumer cũ.
- Triển khai provider I-Q trước nếu giữ tương thích ngược với consumer O-B.
- Sau đó triển khai consumer O-C khi Broker ghi nhận đủ bằng chứng.
- Ghi nhận deployments ở mỗi giai đoạn.

Đừng vì muốn O-C deploy ngay mà xóa matcher `expiresAt` nếu OrderService thực sự đọc field ấy. Cũng đừng thay P1 của O-B thành P2 sau khi O-B đã deploy; O-B vẫn cần lịch sử kỳ vọng mà nó được build cùng.

### 19.1. Thêm field không phải lúc nào cũng breaking đối với mọi consumer

Provider bổ sung `expiresAt` vào response có thể tương thích với O-B nếu O-B bỏ qua unknown fields. Ngược lại, provider xóa `reservationId` có thể phá vỡ O-B và O-C.

Đó chính là lý do Broker quản lý **hợp đồng do từng consumer phiên bản công bố** chứ không gắn cho provider một danh sách field “đúng cho tất cả ứng dụng”.

## 20. Những lỗi quy trình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đặt version là `latest` | Không gắn được build bất biến | Dùng commit SHA/build ID |
| Đặt tên pacticipant theo environment | Tách một service thành nhiều danh tính không cần thiết | Giữ tên ứng dụng ổn định; record environment riêng |
| Consumer và provider dùng tên khác nhau | Pact không được nạp/verify như dự kiến | Thống nhất chính xác định danh |
| Publish Pact của commit A bằng version B | Bằng chứng không truy vết đúng binary | Sinh và publish từ cùng commit/build |
| Chỉnh Pact JSON thủ công không chạy consumer test | Không còn biết hợp đồng có phản ánh client thật không | Chạy Pact consumer test để sinh artifact |
| Dùng Pact cũ từ build folder | CI publish kỳ vọng lạc hậu | Dọn build artifacts và xác nhận provenance |
| Cùng một version string cho nhiều build khác nhau | Mơ hồ phiên bản, khó tin verification history | Enforce immutable version policy |
| Nhầm Pact spec version với app version | Cấu hình compatibility sai | Tách các lớp version |
| Coi publish Pact là provider verified | Thiếu bằng chứng từ provider | Chạy và publish provider verification result |
| Coi pending verification như pass | Có thể deploy contract provider chưa đáp ứng | Đọc outcome và can-i-deploy |
| Bỏ qua consumer cũ còn ở production | Provider mới có thể breaking | Dùng environment state/selectors phù hợp |
| Không record deployment sau release | Broker thiếu thông tin về runtime | Ghi nhận deploy/release đúng thời điểm |
| Tự gán PASS cho quan hệ chưa verify | False confidence | Chỉ dùng kết quả thực do verifier publish |
| Chỉ nhìn một Pact của một consumer | Không phát hiện phá vỡ consumer khác | Verify tập contract liên quan |
| Chỉ xem tên file để nhận diện nội dung | Bỏ sót nội dung thay đổi/không đổi | Xem publication và content relationship trên Broker |

### 20.1. Không phải mọi lỗi can-i-deploy đều do code incompatibility

Một kết quả không đủ điều kiện có thể xuất phát từ:

- Contract mới chưa được provider verify.
- Provider đã verify nhưng chưa publish result.
- Kết quả gắn sai provider version.
- Broker chưa biết version nào đang deployed.
- Tên pacticipant bị đổi chính tả.
- Pipeline hỏi sai môi trường hoặc hỏi một build không tồn tại.
- Contract provider đã verify khác với content consumer vừa publish.

Do đó cần phân biệt **incompatibility đã được chứng minh** với **thiếu bằng chứng tương thích**. Cả hai đều có thể chặn deploy, nhưng nguyên nhân và hành động khắc phục khác nhau.

## 21. Nội dung hợp đồng cũng là artifact cần quản trị

Pact JSON có thể chứa headers, request body, response examples, provider state parameters và metadata. Vì vậy, artifact có thể vô tình mang dữ liệu nhạy cảm:

- Authorization token thật.
- Cookie phiên.
- Thông tin cá nhân của khách hàng.
- Payload chứa địa chỉ, email, số tài khoản.
- Secrets nằm trong provider-state params.
- URL nội bộ hoặc dữ liệu định danh chỉ nên sử dụng trong test.

Cần dùng dữ liệu tổng hợp, ID test, matcher và giá trị mẫu không nhạy cảm. Broker token phải được lấy từ secret store của CI, không hardcode trong file Pact hoặc ví dụ được publish.

Quyền trên Broker cũng nên được giới hạn:

| Danh tính CI | Thao tác điển hình | Không cần thiết |
|---|---|---|
| Consumer CI | Publish Pact cho consumer của mình | Quyền quản trị toàn Broker |
| Provider CI | Đọc Pact liên quan, publish verification result | Quyền thay contract của consumer khác |
| Deployment pipeline | Hỏi can-i-deploy, ghi nhận deployment/release | Quyền sửa Pact JSON |
| Người đọc/chủ sở hữu API | Tra cứu Pact, lịch sử, verification matrix | Quyền publish hoặc xóa dữ liệu nếu không được giao |

Pact Broker quản lý chứng cứ tích hợp, nên quyền ghi sai có thể gây ảnh hưởng tới quyết định triển khai. Việc tổ chức roles/token cụ thể phụ thuộc Broker được dùng và chính sách truy cập của doanh nghiệp.

## 22. Pact Broker và Spring Cloud Contract: ranh giới quản lý version

Trong Spring Cloud Contract (SCC), nhiều nhóm đặt contract ở repository của provider và phát hành **stub artifact** có version tương ứng với build. Consumer có thể dùng Stub Runner tải stub để test; provider chạy generated contract tests.

Pact Broker quản lý **Pact content do consumer tạo** và kết quả **provider verification theo version của provider**. Hai workflow chia sẻ mục tiêu kiểm thử tương thích nhưng không dùng cùng một mô hình artifact:

| Khía cạnh | Pact/Pact Broker | Spring Cloud Contract |
|---|---|---|
| Nguồn khai báo điển hình | Consumer mô tả interactions cần thiết | Provider/nhóm quản lý contract mô tả API và message |
| Consumer test | Pact mock server/message fixture | Stub Runner/consumer tests dùng stub |
| Provider verification | Đối chiếu Pact với implementation provider | Generated verifier tests |
| Artifact quan trọng | Pact content + liên kết consumer version | Contract/stub artifacts theo release |
| Điều phối nhiều version | Pacticipant, branch, verification matrix, environments | Version của contract/stub và build artifact |
| Ý nghĩa của stub test xanh | Chưa chứng minh provider thật | Cũng chưa chứng minh generated tests provider đã pass |

Không nên trộn `consumer-app-version` của Pact với Maven artifact version của SCC rồi coi hai giá trị mặc nhiên đồng nghĩa. Nếu tổ chức dùng cả hai, cần một ánh xạ rõ từ build ứng dụng tới cả Pact publication và stub artifact để đối chiếu bằng chứng.

## 23. Tổ chức pipeline Java/Spring theo đúng ba khái niệm

Một pipeline gợi ý cho **consumer**:

```text
Checkout OrderService commit O-C
   |
Build Java/Spring code
   |
Run JUnit Jupiter Pact consumer tests
   |
Generate OrderService-InventoryService.json (P2)
   |
Publish P2 with pacticipant OrderService + version O-C + branch
   |
Ask can-i-deploy for target environment
   |
Deploy app version O-C if policy allows
   |
Record actual deployment of O-C
```

Pipeline cho **provider**:

```text
Checkout InventoryService commit I-Q
   |
Build provider and isolated test environment
   |
Select relevant Pact contents from Broker
   |
Setup provider states and run Pact JVM verification
   |
Publish results for InventoryService version I-Q
   |
Ask can-i-deploy for provider I-Q and target environment
   |
Deploy I-Q if policy allows
   |
Record actual deployment of I-Q
```

Việc chọn các Pact liên quan phải theo workflow của tổ chức: branches phù hợp, deployed/released consumer versions và policy pending/WIP nếu được sử dụng. Nếu không chọn đúng tập Pact, một provider verification job xanh có thể bỏ sót consumer đang chạy thực tế.

### 23.1. Ghi nhận các sự kiện ở đúng nơi

**Source/build pipeline** chịu trách nhiệm gắn content với application version. **Provider verification pipeline** chịu trách nhiệm gắn kết quả với provider version. **Deployment pipeline** chịu trách nhiệm báo version nào thực sự đang chạy trong environment.

Không nên để một build job đoán môi trường production dựa trên branch tên `main`, vì một commit ở main có thể chưa hề được triển khai.

## 24. Bài thực hành: đọc một ma trận Broker bằng tư duy version/content

Giả sử hệ thống đang có:

```text
Pacticipants:
  OrderService
  InventoryService
  ShippingService

Consumer versions:
  OrderService O-A -> Pact P1 with InventoryService
  OrderService O-B -> Pact P1 with InventoryService
  OrderService O-C -> Pact P2 with InventoryService
  ShippingService S-A -> Pact R1 with InventoryService

Provider versions:
  InventoryService I-P
  InventoryService I-Q

Verification:
  I-P verifies P1: PASS
  I-P verifies P2: FAIL
  I-Q verifies P2: PASS
  I-Q verifies R1: NOT YET VERIFIED
```

Hãy tự trả lời:

**Câu 1: O-A và O-B có phải cùng application version?** Không. Chúng là hai build/commit khác nhau nhưng có thể tham chiếu cùng Pact content P1.

**Câu 2: I-P có đáp ứng O-C không?** Bằng chứng cho thấy I-P thất bại với P2 mà O-C yêu cầu; không nên triển khai O-C dựa trên giả định I-P vẫn tương thích.

**Câu 3: I-Q có chắc triển khai an toàn với ShippingService S-A không?** Chưa. Chưa có bằng chứng I-Q đáp ứng R1, nên cần verification hoặc các dữ liệu tương thích thích hợp trước khi kết luận.

**Câu 4: I-Q verify P2 pass thì có tự chứng minh I-Q đáp ứng P1 không?** Không mặc nhiên. P2 có thể bổ sung, sửa hoặc bỏ expectation so với P1. Phải dựa vào kết quả và nội dung mà Broker có, hoặc verify P1 nếu còn consumer cần hỗ trợ.

**Câu 5: Đổi tên pacticipant OrderService thành OrderServiceV2 có làm mọi contract đã chuyển theo không?** Không nên giả định. Đổi danh tính có thể tạo một pacticipant khác; cần quy trình migration và thống nhất tên, không đổi âm thầm.

**Câu 6: Vì sao tên file `OrderService-InventoryService.json` chưa đủ?** Nó không chỉ ra version nào publish file, nội dung có thay đổi không, provider version nào đã verify, hay phiên bản nào đang deployed.

Bài tập hoàn thành khi có thể nhìn một bảng Broker và phân biệt rõ **danh tính ứng dụng**, **application version**, **content contract** và **kết quả verification** mà không dùng những từ đó thay thế lẫn nhau.

## 25. Checklist trước khi đưa Pact Broker vào CI/CD

- [ ] Mỗi ứng dụng triển khai độc lập có pacticipant name ổn định.
- [ ] Một ứng dụng là consumer/provider theo quan hệ contract, không bị tạo danh tính trùng không cần thiết.
- [ ] Tên `@Pact` và `@Provider` khớp chính xác.
- [ ] Application version là build/commit bất biến có thể truy vết.
- [ ] Không dùng branch, `latest` hay environment làm application version.
- [ ] Hiểu rằng một application version có thể publish Pact cho nhiều providers.
- [ ] Hiểu rằng nhiều application versions có thể có Pact content tương đương.
- [ ] Không nhầm Pact specification version, business API version và app version.
- [ ] Contract artifacts được sinh từ Pact consumer tests thực sự chạy qua client/handler.
- [ ] Matching rules, provider states và metadata quan trọng được giữ nguyên trong Pact artifact.
- [ ] Không publish artifact cũ hoặc sửa Pact thủ công làm sai provenance.
- [ ] Consumer CI publish Pact với đúng consumer version và branch.
- [ ] Provider CI chọn đúng Pact contents của consumer versions đang cần hỗ trợ.
- [ ] Provider verification chạy trên implementation thật và được gắn đúng provider version.
- [ ] Verification failure, pending và missing evidence được phân biệt.
- [ ] CI không coi một Pact publish là provider verified.
- [ ] `can-i-deploy` được hỏi với đúng pacticipant, version và môi trường đích.
- [ ] Deployment/release được ghi nhận sau khi thực sự xảy ra.
- [ ] Khi rollout có nhiều versions đồng thời, compatibility được xét đủ các version liên quan.
- [ ] Broker token và Pact artifact không chứa secrets/PII production.
- [ ] Thay đổi Pact content được gắn với version consumer phù hợp, không ghi đè version bất biến.
- [ ] Những hành vi chưa có trong Pact vẫn có integration/security/stateful tests bổ sung.

**Kết luận:** trong Pact Broker, **pacticipant trả lời “ứng dụng nào”**, **application version trả lời “build nào”**, còn **Pact content trả lời “consumer build đó cần những tương tác gì”**. Provider verification bổ sung bằng chứng rằng **một provider version cụ thể** có đáp ứng **nội dung hợp đồng cụ thể** hay không. Khi gắn các khái niệm này với branch, môi trường triển khai và cổng `can-i-deploy`, nhóm Java/Spring có thể ra quyết định phát hành trên bằng chứng tương thích có thể truy vết, thay vì dựa vào tên tệp Pact, màu xanh của một test mock hoặc nhận định “hai service đều đang ở bản mới nhất”.
