# WireMock để kiểm soát phản hồi chậm, lỗi và dữ liệu bất thường

Một dịch vụ có thể hoạt động tốt khi dependency phản hồi nhanh và đúng định dạng, nhưng thất bại khi dependency trả lỗi tạm thời, phản hồi chậm, đóng kết nối hoặc gửi dữ liệu không hợp lệ. Những tình huống này khó kiểm thử ổn định nếu phải chờ một dịch vụ bên ngoài thực sự gặp sự cố. Chúng cũng khó tái hiện nếu dùng cách ngắt mạng thủ công hoặc thay đổi trạng thái của dependency dùng chung.

WireMock là công cụ tạo HTTP service giả (stub/mock server) để kiểm soát request và response trong kiểm thử. Ta có thể cấu hình endpoint giả trả HTTP status cụ thể, body tùy ý, header, độ trễ cố định, lỗi kết nối và các chuỗi phản hồi theo trạng thái. Nhờ vậy, kiểm thử có thể tái tạo lỗi dependency một cách có chủ đích, lặp lại được và có thể xác minh số lần gọi cùng nội dung request.

Trong kiểm thử độ tin cậy, WireMock giúp kiểm tra timeout, retry, circuit breaker, fallback, xử lý dữ liệu bất thường, idempotency và hành vi phục hồi. Công cụ mô phỏng hành vi HTTP ở phía dependency; nó không thay thế kiểm thử packet loss, bandwidth, DNS, routing hoặc failover ở tầng mạng và hạ tầng.

## 1. WireMock dùng để kiểm thử điều gì?

WireMock đứng ở vị trí dependency HTTP mà ứng dụng gọi đến. Thay vì gửi request đến dịch vụ thật, ứng dụng gửi đến WireMock. Test điều khiển WireMock trả về kết quả cần thiết và quan sát phản ứng của ứng dụng.

Các tình huống có thể mô phỏng:

- HTTP 4xx hoặc 5xx như 400, 401, 404, 429, 500, 502, 503 và 504.
- Phản hồi chậm để kích hoạt client timeout hoặc slow-call policy.
- Body JSON thiếu field, sai kiểu dữ liệu hoặc chứa giá trị ngoài miền hợp lệ.
- Header thiếu hoặc sai, content type không đúng và response rỗng.
- Kết nối bị reset, response bị đóng hoặc dữ liệu phản hồi không hợp lệ theo khả năng fault của WireMock.
- Một lần lỗi rồi các lần sau thành công.
- Nhiều lần lỗi liên tiếp rồi phục hồi.
- Response khác nhau theo path, query parameter, header hoặc body request.
- Kiểm tra request thực tế đã gửi, số lần retry và payload.

WireMock phù hợp khi muốn kiểm soát hợp đồng HTTP và hành vi của client. Ví dụ, ta cần chứng minh InventoryClient timeout sau 300 ms, retry tối đa hai lần khi nhận 503 và không retry khi nhận 400. Test có thể cấu hình từng phản hồi và xác minh chính xác số request đã đến stub.

## 2. Mô hình hoạt động: stub, request matching và verification

Một bài test WireMock thường có ba phần:

1. **Stub:** định nghĩa request nào sẽ được khớp và response nào được trả về.
2. **Request matching:** xác định method, URL, query, header và body để phân biệt các request.
3. **Verification:** kiểm tra request có được gửi đúng số lần, đúng endpoint, đúng header và payload hay không.

Luồng đơn giản:

```text
Test case
   |
   | cấu hình stub
   v
WireMock HTTP server <----- HTTP request ----- Ứng dụng đang kiểm thử
   |
   | trả status/body/delay/fault
   v
Ứng dụng xử lý timeout, retry, fallback hoặc lỗi
   |
   | assertions
   v
Test kiểm tra kết quả và số request WireMock đã nhận
```

Stub cần khớp đủ chính xác. Nếu stub không khớp request thật, WireMock thường trả response mặc định không được cấu hình, khiến test thất bại vì một lý do khác với fault dự định. Khi test thất bại, cần kiểm tra unmatched request và request journal trước khi kết luận ứng dụng xử lý lỗi sai.

## 3. Thêm WireMock vào kiểm thử Java

Chọn artifact và phiên bản WireMock tương thích với Java, JUnit và dependency management của dự án. WireMock 3 có artifact riêng; một số dự án cũ dùng artifact hoặc integration khác. Không trộn API của các thế hệ thư viện trong cùng ví dụ. Đặt dependency ở test scope để server giả không trở thành dependency runtime của ứng dụng.

Ví dụ khai báo Maven cho WireMock 3, dùng placeholder version được quản lý tại dự án:

```xml
<dependency>
    <groupId>org.wiremock</groupId>
    <artifactId>wiremock</artifactId>
    <version>WIREMOCK_VERSION</version>
    <scope>test</scope>
</dependency>
```

Thay WIREMOCK_VERSION bằng phiên bản đã được dự án phê duyệt. Với Gradle, khai báo tương ứng trong testImplementation và quản lý version ở version catalog hoặc dependency constraints của dự án.

Một server có thể chạy trên cổng động để tránh xung đột giữa các test hoặc với dịch vụ đang dùng trên máy:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer dependency = new WireMockServer(options().dynamicPort());
dependency.start();

String dependencyBaseUrl = dependency.baseUrl();

// Cấu hình ứng dụng kiểm thử dùng dependencyBaseUrl.

dependency.stop();
```

Trong test thực tế, quản lý vòng đời server bằng JUnit extension, rule hoặc lifecycle hook phù hợp. Luôn dừng server trong cleanup kể cả khi assertion thất bại. Nếu test chạy song song, cân nhắc server riêng cho từng test hoặc một cơ chế cô lập stub và request journal.

### 3.1. Cấu hình endpoint dependency

Ứng dụng nên nhận base URL của dependency qua cấu hình có thể thay đổi trong test. Ví dụ, InventoryClient dùng property inventory.base-url. Khi chạy test, truyền URL động từ WireMock. Không hard-code endpoint production vào client.

Việc inject endpoint giúp:

- Test không gọi nhầm dịch vụ thật.
- Mỗi test có thể dùng server và port riêng.
- Có thể tạo nhiều dependency giả với các hành vi khác nhau.
- Có thể kiểm tra failover giữa primary endpoint và endpoint dự phòng nếu ứng dụng hỗ trợ.

Trước khi chạy, xác minh toàn bộ HTTP client của ứng dụng đã trỏ đến WireMock. Một số ứng dụng có nhiều base URL hoặc tạo client ở nhiều nơi; chỉ thay một property không bảo đảm mọi call đều được chuyển hướng.

## 4. Stub response thành công và lỗi HTTP

Ví dụ stub endpoint trả JSON thành công:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory/SKU-42"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"sku\":\"SKU-42\",\"available\":8}")
        )
);
```

Ví dụ trả 503 Service Unavailable:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory/SKU-42"))
        .willReturn(
            aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"code\":\"TEMPORARILY_UNAVAILABLE\"}")
        )
);
```

Có thể dùng các helper như okJson, serverError hoặc badRequest nếu chúng phù hợp với API của phiên bản WireMock trong dự án. Dùng response tường minh giúp người đọc test hiểu rõ status, header và body đang được mô phỏng.

### 4.1. Phân biệt loại HTTP error

Không nên kiểm tra chung một nhánh “mọi lỗi đều retry”. Hành vi cần dựa trên hợp đồng dependency:

| Response | Cách xử lý thường cần xem xét |
|---|---|
| 400 Bad Request | Request không hợp lệ; thường không retry cùng payload |
| 401 Unauthorized | Kiểm tra token/credential; refresh chỉ khi policy cho phép |
| 403 Forbidden | Quyền bị từ chối; không retry liên tục |
| 404 Not Found | Có thể là dữ liệu không tồn tại hoặc endpoint sai; phụ thuộc nghiệp vụ |
| 409 Conflict | Có thể cần đọc lại trạng thái hoặc giải quyết conflict |
| 429 Too Many Requests | Tôn trọng Retry-After và retry budget |
| 500 Internal Server Error | Có thể tạm thời hoặc do lỗi cố định; áp dụng policy đã định |
| 502/503/504 | Thường liên quan gateway hoặc availability; kiểm tra retry có giới hạn |

WireMock giúp xác minh mapping status thành exception hoặc kết quả nghiệp vụ. Test cần khẳng định 400 không bị retry vô ích, 429 không bỏ qua Retry-After nếu client hỗ trợ, và 503 không làm retry vô hạn.

## 5. Kiểm soát request matching

Một stub có thể khớp theo:

- HTTP method.
- URL đầy đủ hoặc path.
- Query parameter.
- Header.
- Basic auth hoặc các điều kiện xác thực được hỗ trợ.
- Body bằng chuỗi, JSON equality, JSONPath hoặc matcher phù hợp.

Ví dụ khớp request có header và query:

```java
dependency.stubFor(
    get(urlPathEqualTo("/inventory"))
        .withQueryParam("sku", equalTo("SKU-42"))
        .withHeader("X-Correlation-Id", matching(".+"))
        .willReturn(okJson("{\"available\":8}"))
);
```

Ví dụ khớp body JSON theo field:

```java
dependency.stubFor(
    post(urlPathEqualTo("/reservations"))
        .withRequestBody(matchingJsonPath("$.orderId", equalTo("ORD-501")))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"reservationId\":\"RES-501\"}")
        )
);
```

Matcher quá rộng có thể khiến request sai vẫn nhận response thành công. Matcher quá hẹp có thể làm request hợp lệ rơi vào response mặc định. Nên khớp các field có ý nghĩa hợp đồng và xác minh phần còn lại bằng verification.

## 6. Mô phỏng response chậm và timeout

Một dependency chậm có thể gây tác động lớn hơn lỗi trả về nhanh. Request giữ worker, connection và buffer; số request in-flight tăng; caller có thể timeout rồi retry trong khi request đầu vẫn đang chạy.

WireMock có thể chèn độ trễ cố định vào response:

```java
dependency.stubFor(
    get(urlPathEqualTo("/pricing"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1500)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"price\":120000}")
        )
);
```

Nếu client timeout sau 300 ms, test có thể xác minh request kết thúc theo timeout đã cấu hình thay vì chờ 1,5 giây. Thời gian thực tế cần đo bằng clock phù hợp và có tolerance cho scheduler, CI load và network loopback.

### 6.1. Kiểm tra timeout theo từng lớp

Một request tổng thể có thể có nhiều timeout:

- Connection timeout khi thiết lập kết nối.
- Response/read timeout khi chờ dữ liệu.
- Timeout ở HTTP client.
- Deadline của RPC hoặc request nghiệp vụ.
- Timeout ở gateway hoặc caller.

Test cần xác định timeout nào đang được kích hoạt. Nếu chỉ đo tổng thời gian và thấy request kết thúc sớm, chưa đủ biết connection timeout hay read timeout hoạt động đúng.

### 6.2. Kiểm tra retry trong lúc request đầu chưa kết thúc

Một lỗi nguy hiểm là caller timeout rồi gửi retry trong khi server giả vẫn đang chờ hết delay. Request đầu có thể tiếp tục xử lý ở dependency thật; retry có thể tạo tác dụng phụ thứ hai.

Kịch bản nên kiểm tra:

1. WireMock trả response chậm hơn timeout của client.
2. Client retry theo policy.
3. WireMock ghi nhận số request đã nhận.
4. Ứng dụng dùng cùng idempotency key cho cùng operation nếu hợp đồng yêu cầu.
5. Trạng thái nghiệp vụ cuối không bị nhân đôi.

Không chỉ assert client nhận timeout. Phải kiểm tra số lần request và tác dụng nghiệp vụ phía ứng dụng.

## 7. Mô phỏng lỗi kết nối và response bất thường

HTTP status không bao phủ mọi lỗi transport. WireMock hỗ trợ một số fault response để mô phỏng kết nối đóng hoặc phản hồi lỗi ở tầng HTTP server.

Ví dụ reset connection:

```java
import static com.github.tomakehurst.wiremock.http.Fault.CONNECTION_RESET;

dependency.stubFor(
    get(urlPathEqualTo("/profile"))
        .willReturn(aResponse().withFault(CONNECTION_RESET))
);
```

Các fault khác có thể có trong API WireMock, tùy phiên bản, gồm response rỗng, response malformed hoặc gửi dữ liệu ngẫu nhiên rồi đóng kết nối. Xác minh enum và semantics trong phiên bản dự án đang dùng trước khi dựa vào một fault cụ thể.

### 7.1. Connection reset

Kiểm tra client:

- Có phân loại lỗi transport đúng không?
- Có retry chỉ trong ngân sách đã định không?
- Có giải phóng connection lỗi khỏi pool không?
- Có giữ request deadline tổng không?
- Có log/trace đủ để phân biệt reset với HTTP 503 không?

### 7.2. Empty hoặc malformed response

Dependency có thể đóng kết nối trước khi gửi body hoặc trả dữ liệu không parse được. Kiểm tra:

- Client không coi response rỗng là kết quả hợp lệ.
- Parser không làm process crash.
- Lỗi schema được phân loại rõ.
- Retry chỉ xảy ra nếu lỗi có khả năng phục hồi theo policy.
- Không lưu dữ liệu một phần vào trạng thái nghiệp vụ cuối.

### 7.3. Content type và schema bất thường

Có thể trả:

- Content-Type sai so với body.
- JSON thiếu field bắt buộc.
- Field có kiểu dữ liệu khác.
- Enum không được client biết.
- Giá trị null ở field bắt buộc.
- Payload lớn hơn giới hạn.
- Ngày giờ hoặc encoding không hợp lệ.

Test cần xác minh ứng dụng xử lý có kiểm soát, không ghi dữ liệu sai hoặc đưa một giá trị mặc định nguy hiểm vào nghiệp vụ. Với contract versioning, xác định field nào bắt buộc và field nào có thể bỏ qua.

## 8. Stateful scenarios: lỗi rồi phục hồi

Một dependency thực tế có thể lỗi trong một khoảng thời gian rồi phục hồi. WireMock hỗ trợ scenario để response thay đổi theo trạng thái.

Ví dụ, request đầu nhận 503, request tiếp theo nhận 200:

```java
dependency.stubFor(
    get(urlPathEqualTo("/catalog"))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(
            aResponse().withStatus(503)
        )
        .willSetStateTo("recovered")
);

dependency.stubFor(
    get(urlPathEqualTo("/catalog"))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("recovered")
        .willReturn(
            okJson("{\"items\":[]}")
        )
);
```

Scenario này hữu ích để kiểm tra retry thành công sau một lỗi tạm thời. Với nhiều lỗi liên tiếp, có thể thiết kế chuỗi state hoặc dùng cơ chế test hỗ trợ số lần gọi phù hợp. Tránh dựa vào thứ tự request không xác định khi test chạy song song.

### 8.1. Kiểm tra circuit breaker

Một bài test circuit breaker có thể:

1. Cấu hình WireMock trả lỗi hoặc delay đủ lâu để vượt ngưỡng.
2. Gửi đủ số request để đạt minimum calls và failure/slow-call threshold.
3. Xác minh breaker chuyển OPEN.
4. Gửi thêm request và xác minh WireMock không nhận lời gọi mới ngoài probe theo thiết kế.
5. Chuyển scenario sang response thành công.
6. Chờ open duration và xác minh HALF-OPEN cho phép số probe giới hạn.
7. Xác minh breaker CLOSED khi đủ probe thành công.
8. Kiểm tra latency, error rate, fallback và retry không tạo burst.

Không dùng WireMock request count thay cho breaker state. Cần quan sát cả metric/state của breaker và số request thực sự đến stub. Nếu breaker được chia theo instance, test phải xác minh phạm vi state đúng với kiến trúc.

### 8.2. Reset scenario giữa các test

Scenario giữ trạng thái trong server. Nếu không reset, test sau có thể nhận response của trạng thái trước và tạo kết quả không ổn định. Reset stub, scenario state và request journal theo lifecycle phù hợp. Với test song song, dùng server riêng hoặc cô lập scenario name và request matcher.

## 9. Kiểm tra retry, backoff và số lần gọi

WireMock ghi nhận request để test xác minh số lần ứng dụng đã gọi dependency.

Ví dụ kiểm tra client chỉ gọi hai lần:

```java
dependency.verify(
    exactly(2),
    getRequestedFor(urlPathEqualTo("/inventory/SKU-42"))
);
```

Các tiêu chí nên kiểm tra:

- Số lần retry không vượt max attempts.
- Lỗi không retryable không bị retry.
- Mỗi lần retry dùng đúng method, path, header và body.
- Idempotency key không đổi qua các lần retry của cùng operation.
- Retry có backoff và jitter theo policy.
- Tổng thời gian retry nằm trong deadline của caller.
- Khi hết retry budget, ứng dụng trả lỗi có thể quan sát và không tiếp tục thử vô hạn.

Backoff có jitter làm thời điểm retry không cố định. Vì vậy, test nên xác minh khoảng thời gian hoặc giới hạn tổng thay vì assert một timestamp chính xác đến mili giây. Dùng clock giả hoặc scheduler test nếu ứng dụng hỗ trợ để giảm tính ngẫu nhiên.

### 9.1. Không nhầm số request với số lần nghiệp vụ

Một request có thể bị gửi nhiều lần nhưng chỉ tạo một tác dụng nghiệp vụ nếu server idempotent. Ngược lại, WireMock chỉ quan sát HTTP request; nó không biết payment hoặc reservation thật đã được ghi ở database khác.

Để xác minh end-to-end, kết hợp:

- WireMock verify số request.
- Kiểm tra idempotency key và body.
- Kiểm tra trạng thái operation trong ứng dụng.
- Đối soát ledger hoặc database thử nghiệm.
- Kiểm tra event và side effect downstream.

## 10. Kiểm tra fallback và graceful degradation

Khi dependency không khả dụng, ứng dụng có thể:

- Trả lỗi rõ ràng.
- Trả dữ liệu cache có đánh dấu freshness.
- Dùng giá trị mặc định an toàn.
- Đưa công việc vào queue bền vững.
- Bỏ qua một chức năng phụ.
- Chuyển sang dependency dự phòng.

WireMock có thể kiểm tra từng phản hồi của dependency để kích hoạt fallback. Nhưng tiêu chí đạt phải dựa trên nghiệp vụ:

- Fallback có đúng dữ liệu và thời hạn không?
- Dữ liệu stale có được đánh dấu không?
- Ứng dụng có vô tình trả thành công cho thao tác chưa commit không?
- Queue có giới hạn và có idempotency không?
- Khi dependency phục hồi, backlog được drain có kiểm soát không?
- Có tránh retry storm khi chuyển về normal mode không?

Ví dụ, khi dịch vụ khuyến mãi lỗi, ứng dụng có thể tiếp tục xem catalog nhưng không được tự ý áp dụng mức giảm giá mặc định nếu điều đó gây sai số tiền. Khi dịch vụ thanh toán lỗi, không được giả định payment thành công chỉ để giữ luồng đặt hàng.

## 11. Kiểm tra failover giữa primary và fallback endpoint

Nếu client hỗ trợ nhiều endpoint, WireMock có thể chạy hai server hoặc hai port:

- Primary trả 503 hoặc connection reset.
- Secondary trả response hợp lệ.
- Client chuyển sang secondary theo policy.
- Khi primary phục hồi, client có chuyển về hay giữ endpoint hiện tại theo thiết kế?

Kiểm tra:

- Failover chỉ xảy ra với loại lỗi được cấu hình.
- Không chuyển sang endpoint dự phòng vì lỗi validation của caller.
- Endpoint dự phòng có cùng contract và dữ liệu phù hợp.
- Không gửi thao tác ghi đến hai endpoint cùng lúc nếu không có idempotency/coordination.
- Thời gian phát hiện và chuyển endpoint nằm trong mục tiêu.
- Khi primary trở lại, quá trình failback không tạo request trùng hoặc split ownership.

WireMock xác minh logic lựa chọn endpoint ở client. Nó không chứng minh routing, DNS, health check hoặc replication của hai vùng thật hoạt động đúng. Những phần đó cần kiểm thử trong môi trường hạ tầng tương ứng.

## 12. Kiểm tra dữ liệu bất thường và contract drift

Một dependency có thể trả response hợp lệ về cú pháp nhưng sai về ngữ nghĩa. Ví dụ:

- Tồn kho âm.
- Giá bằng số âm hoặc vượt giới hạn.
- Currency không được hỗ trợ.
- Timestamp nằm ngoài khoảng hợp lệ.
- ID bị thiếu hoặc không khớp request.
- Trạng thái nghiệp vụ không thuộc enum đã biết.
- Response có version cũ.
- Danh sách có phần tử trùng.

WireMock có thể tạo body chứa các giá trị này. Kiểm thử cần xác minh ứng dụng validate trước khi sử dụng hoặc lưu dữ liệu. Không chỉ kiểm tra JSON parse thành công.

Với schema evolution, thử:

- Field mới được thêm.
- Field tùy chọn bị thiếu.
- Field bắt buộc bị thiếu.
- Enum mới chưa được client hỗ trợ.
- Kiểu dữ liệu thay đổi.
- Null thay cho value.
- Response version không tương thích.

Kết quả mong đợi phụ thuộc contract: bỏ qua field không biết, từ chối schema không hợp lệ, hoặc chuyển sang trạng thái cần xử lý. Không nên âm thầm map dữ liệu sai thành giá trị mặc định nếu có thể làm sai nghiệp vụ.

## 13. Ví dụ JUnit: retry sau 503 rồi thành công

Ví dụ minh họa dùng server động và scenario. Cấu hình ứng dụng trong test phải trỏ InventoryClient đến base URL của server.

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.stubbing.Scenario;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

class InventoryClientReliabilityTest {
    private WireMockServer dependency;
    private InventoryClient client;

    @BeforeEach
    void setUp() {
        dependency = new WireMockServer(options().dynamicPort());
        dependency.start();
        client = new InventoryClient(dependency.baseUrl());
    }

    @AfterEach
    void tearDown() {
        if (dependency != null) {
            dependency.stop();
        }
    }

    @Test
    void retriesTemporaryFailureAndThenSucceeds() {
        dependency.stubFor(
            get(urlPathEqualTo("/inventory/SKU-42"))
                .inScenario("temporary-outage")
                .whenScenarioStateIs(Scenario.STARTED)
                .willReturn(aResponse().withStatus(503))
                .willSetStateTo("available")
        );

        dependency.stubFor(
            get(urlPathEqualTo("/inventory/SKU-42"))
                .inScenario("temporary-outage")
                .whenScenarioStateIs("available")
                .willReturn(okJson("{\"available\":8}"))
        );

        InventoryResult result = client.getInventory("SKU-42");

        assertEquals(8, result.available());
        dependency.verify(
            exactly(2),
            getRequestedFor(urlPathEqualTo("/inventory/SKU-42"))
        );
    }
}
```

InventoryClient và InventoryResult là kiểu của ứng dụng minh họa, không phải lớp WireMock. Ví dụ giả định client retry đúng một lần và không có request khác dùng chung scenario. Trong dự án thật, inject client qua dependency injection và cấu hình retry policy từ cấu hình test để không tạo một implementation riêng chỉ cho ví dụ.

## 14. Ví dụ kiểm tra timeout và circuit breaker

Một test timeout có thể cấu hình response chậm hơn read timeout:

```java
dependency.stubFor(
    get(urlPathEqualTo("/rates"))
        .willReturn(
            aResponse()
                .withStatus(200)
                .withFixedDelay(1200)
                .withBody("{\"rate\":1.2}")
        )
);

long startedAt = System.nanoTime();

assertThrows(
    DependencyTimeoutException.class,
    () -> client.getRate()
);

long elapsedMillis =
    java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startedAt
    );

assertTrue(elapsedMillis < 900);
dependency.verify(
    exactly(1),
    getRequestedFor(urlPathEqualTo("/rates"))
);
```

Ngưỡng 900 ms chỉ minh họa cho timeout client nhỏ hơn delay 1.200 ms. Trong test thật, chọn tolerance dựa trên timeout cấu hình và overhead môi trường; tránh assertion quá sát khiến CI chập chờn.

Với circuit breaker, test cần gọi qua application service có breaker thật, sau đó đọc state hoặc metric do thư viện breaker cung cấp. WireMock chỉ cung cấp lỗi và ghi nhận request. Cần xác minh:

- Breaker chuyển OPEN sau số mẫu và ngưỡng đã định.
- Request bị chặn khi OPEN không tiếp tục đến WireMock.
- HALF-OPEN chỉ cho phép số probe giới hạn.
- Probe thất bại đưa breaker trở lại OPEN.
- Probe thành công đủ điều kiện đưa breaker về CLOSED.
- Sau CLOSED, SLI và latency trở về baseline.

Không kiểm tra breaker chỉ bằng cách thấy exception được ném. Một client không có breaker cũng có thể ném exception tương tự.

## 15. WireMock và kiểm thử fault dài hạn

WireMock phù hợp cho test ngắn, deterministic và tích hợp trong CI. Với kiểm thử chạy dài hạn, có thể dùng nó làm một dependency giả ổn định để tạo các cửa sổ:

- Một giai đoạn response bình thường.
- Một giai đoạn latency tăng.
- Một giai đoạn trả 5xx.
- Một giai đoạn connection fault.
- Một giai đoạn phục hồi.

Trong mỗi giai đoạn, đo:

- Request success/error rate.
- p50/p95/p99 latency.
- Retry rate và số lần gọi thực tế.
- Circuit breaker state.
- In-flight request và connection pool.
- Queue depth và backlog age.
- Bộ nhớ, thread và worker utilization.
- Thời gian phục hồi sau khi stub chuyển về response bình thường.

Không nên dùng một test JUnit kéo dài hàng giờ nếu mục tiêu là soak test toàn hệ thống. Có thể dùng WireMock như dependency controlled trong một môi trường test/staging, còn load generator và observability chạy theo chiến dịch riêng. WireMock server phải đủ tài nguyên để không trở thành bottleneck không chủ ý.

### 15.1. Đo overhead của mock server

WireMock cũng là một process có CPU, memory, connection và giới hạn throughput. Khi tải lớn, latency có thể đến từ WireMock thay vì ứng dụng hoặc fault được mô phỏng.

Để tránh kết luận sai:

- Theo dõi CPU, memory và connection của WireMock.
- Đo baseline của WireMock khi không chèn delay.
- Giữ payload và request rate phù hợp.
- Tách tải của mock server khỏi service under test nếu cần.
- Ghi rõ giới hạn của test environment.
- Không dùng response time của WireMock làm đại diện trực tiếp cho latency của dependency production.

## 16. Tính cô lập và tính lặp lại của test

Test reliability chỉ hữu ích khi có thể lặp lại. Một số nguyên nhân làm test WireMock không ổn định:

- Port cố định bị test khác chiếm.
- Server dùng chung state giữa các test song song.
- Scenario không được reset.
- Stub quá rộng khớp nhầm request.
- Request journal cũ làm verification đếm cả lần chạy trước.
- Client vẫn giữ connection pool trỏ đến server đã dừng.
- Test kết thúc trước khi request retry hoàn tất.
- Clock/scheduler làm thời điểm retry biến động.

Thực hành tốt:

1. Dùng dynamic port.
2. Dùng server riêng cho mỗi test hoặc cô lập rõ scenario.
3. Reset stubs, scenarios và request journal trước test.
4. Dừng server trong teardown/finally.
5. Chờ operation bất đồng bộ hoàn tất trước verification.
6. Dùng request ID riêng để phân biệt test.
7. Đặt timeout tổng cho test để tránh treo.
8. Khi test song song, không dùng static global WireMock configuration nếu có thể gây race.

## 17. Những gì WireMock không chứng minh

WireMock mô phỏng HTTP behavior. Nó không thay thế:

- Packet loss hoặc jitter thật trên network interface.
- Giới hạn bandwidth và bufferbloat.
- DNS propagation hoặc resolver cache.
- TLS handshake failure, certificate rotation và mTLS topology nếu không cấu hình môi trường tương ứng.
- Network partition giữa nhiều vùng.
- Database replication lag và quorum loss.
- Broker leader election hoặc partition reassignment.
- Failover của load balancer, route hoặc service mesh.
- Giới hạn tài nguyên của dependency thật.

Một test WireMock chứng minh client phản ứng đúng với response 503 hoặc delay được tạo ra. Nó không chứng minh đường mạng production có thể tạo đúng fault đó hoặc hạ tầng failover đúng. Kết hợp test cấp client với integration test và chaos/fault injection ở tầng hạ tầng khi cần.

## 18. Các lỗi thường gặp khi dùng WireMock

- **Chỉ stub 500:** bỏ qua timeout, reset, malformed response và 429.
- **Không xác minh request count:** client có thể retry quá nhiều mà test vẫn pass.
- **Matcher quá rộng:** request sai vẫn nhận response thành công.
- **Matcher quá hẹp:** request hợp lệ không khớp stub và nhận 404 mặc định.
- **Dùng fixed sleep:** test chậm và không ổn định; nên chờ điều kiện hoặc dùng clock test.
- **Không reset scenario:** trạng thái từ test trước ảnh hưởng test sau.
- **Dùng server chung cho test song song:** request journal và state bị trộn.
- **Chỉ kiểm tra exception:** không chứng minh fallback, breaker hoặc dữ liệu đúng.
- **Không kiểm tra idempotency:** retry sau timeout có thể tạo tác dụng phụ trùng.
- **Đồng nhất HTTP stub với network chaos:** bỏ sót lỗi DNS, routing, bandwidth và packet loss.
- **Không đo mock server:** WireMock quá tải làm sai kết quả latency.
- **Không kiểm tra response phục hồi:** test chỉ chứng minh lỗi được phát hiện, không chứng minh dịch vụ hoạt động lại.

## 19. Checklist thiết kế test

| Nhóm | Câu hỏi xác minh |
|---|---|
| Dependency | Client nào được chuyển hướng đến WireMock? Có call path nào vẫn gọi dịch vụ thật không? |
| Version | API và artifact WireMock có tương thích Java/JUnit của dự án không? |
| Matching | Method, path, query, header và body có khớp đúng request cần mô phỏng không? |
| Fault | Đã thử status, delay, reset, empty/malformed response và dữ liệu bất thường phù hợp chưa? |
| Timeout | Connection/read/request deadline được phân biệt và kiểm chứng chưa? |
| Retry | Max attempts, backoff, jitter, retryable status và deadline có đúng không? |
| Breaker | OPEN/HALF-OPEN/CLOSED có được xác minh cùng request count không? |
| Fallback | Kết quả degraded có an toàn về nghiệp vụ và freshness không? |
| Idempotency | Retry cùng operation có giữ key và không tạo side effect trùng không? |
| Recovery | Stub chuyển về bình thường thì ứng dụng có phục hồi và SLI trở lại không? |
| Isolation | Dynamic port, scenario reset, request journal và parallel test có cô lập không? |
| Evidence | Request count, body, header, timestamp, latency và application state có được lưu không? |
| Limits | Có phân biệt HTTP stub với network/hạ tầng fault injection không? |

## 20. Mẫu kết luận

**Dependency và contract:** [service, endpoint, method, request/response schema].

**Môi trường test:** [Java, JUnit, WireMock version, port, application config].

**Fault được tạo:** [HTTP status, delay, connection fault, response bất thường hoặc scenario].

**Client behavior:** [timeout, retry, backoff, breaker, fallback và failover].

**Request evidence:** [số request, path, header, body, idempotency key và timestamp].

**Business correctness:** [trạng thái operation, dữ liệu, event và side effect sau fault].

**Recovery:** [thời điểm stub phục hồi, probe, SLI và backlog sau phục hồi].

**Giới hạn:** [network fault hoặc hạ tầng chưa được kiểm tra, overhead mock server, khác biệt môi trường].

**Kết luận:** [tiêu chí đạt/không đạt và hành động tiếp theo].

## 21. Ghi nhớ

WireMock giúp tạo dependency HTTP có hành vi được kiểm soát: response thành công, HTTP error, delay, lỗi kết nối, body bất thường và chuỗi trạng thái lỗi rồi phục hồi. Request matching làm test tác động đúng endpoint và payload; verification giúp xác minh số lần gọi, header và nội dung request.

Một bài kiểm thử đáng tin cậy phải kiểm tra phản ứng của ứng dụng chứ không chỉ cấu hình stub. Cần đo timeout, retry, breaker, fallback, failover, idempotency và dữ liệu cuối; sau đó chuyển dependency giả về trạng thái bình thường để xác minh phục hồi. Test cần cô lập server, scenario và request journal để có thể lặp lại. Cuối cùng, phải ghi rõ giới hạn: WireMock chứng minh hành vi ở lớp HTTP, còn packet loss, bandwidth, DNS, routing, replication và failover hạ tầng cần được kiểm tra ở môi trường tương ứng.
