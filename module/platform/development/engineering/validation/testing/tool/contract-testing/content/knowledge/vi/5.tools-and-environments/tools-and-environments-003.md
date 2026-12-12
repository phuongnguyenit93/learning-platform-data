# Vai trò của WireMock trong quy trình hợp đồng

## 1. Mục tiêu và bối cảnh

Trong hệ thống microservices Java/Spring, một dịch vụ thường cần gọi API của dịch vụ khác. Nếu mọi bài kiểm thử đều gọi sang môi trường thật, kết quả dễ phụ thuộc vào mạng, dữ liệu dùng chung, tình trạng triển khai, quyền truy cập và thời điểm chạy. **WireMock** giúp dựng một HTTP server giả lập có hành vi kiểm soát được để kiểm thử cách ứng dụng gửi request và xử lý response.

Nhưng cần phân biệt: **mô phỏng HTTP** và **xác minh hợp đồng** là hai công việc có liên quan, không đồng nhất. WireMock có thể phát lại response theo quy tắc, kiểm tra request đã gửi, tạo tình huống lỗi và đóng vai trò stub server. Chỉ riêng việc consumer test chạy xanh với WireMock **chưa chứng minh provider thật đáp ứng đúng hợp đồng**.

Bài này thuộc chương **Công cụ và môi trường** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Phạm vi thực hành gồm Java/Spring, Pact, Pact Broker, Spring Cloud Contract (SCC), provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản và CI/CD.

Sau bài học, bạn có thể:

- Giải thích WireMock đóng vai trò gì trong các giai đoạn kiểm thử hợp đồng.
- Tạo stub HTTP khớp request và trả response xác định; dùng stub trong test Java/Spring.
- Phân biệt stub WireMock viết thủ công, stub sinh từ Spring Cloud Contract và Pact mock server.
- Nhận diện giới hạn của mock/stub, tránh tạo kiểm thử xanh giả khi provider thay đổi.
- Đặt WireMock đúng vị trí trong quy trình consumer test, provider verification, xuất bản artifact và CI/CD.

## 2. WireMock là gì và không làm thay những gì?

WireMock là công cụ mô phỏng HTTP API. Khi được chạy như một HTTP server, nó nhận request từ ứng dụng đang test, tìm **stub mapping** khớp điều kiện và trả response đã cấu hình. Nó còn có thể ghi nhận request, kiểm tra request đã xảy ra, điều chỉnh độ trễ, trả lỗi, điều khiển trạng thái theo scenario và hỗ trợ mô phỏng tình huống mạng.

Một stub mapping gồm hai phần chính:

1. **Request matching:** method, URL/path, query, header, cookie, body hoặc các điều kiện khác.
2. **Response definition:** HTTP status, header, body và hành vi mô phỏng như delay/fault.

Ví dụ:

~~~text
checkout-service                 WireMock
      |                             |
      | GET /api/stocks/SKU-123     |
      |---------------------------->|
      |                             | tìm stub matching
      | 200 application/json        |
      | {"sku":"SKU-123", ...}      |
      |<----------------------------|
      | parse, kiểm tra, xử lý       |
~~~

WireMock giúp bài test consumer kiểm soát response của phụ thuộc. Tuy nhiên, WireMock **không tự đọc suy nghĩ của consumer**, không tự xác định một matcher đúng với nhu cầu nghiệp vụ và không tự chạy provider thật để chứng minh provider tương thích.

Trong kiểm thử hợp đồng, các nhiệm vụ được tách rõ:

| Nhiệm vụ | Công cụ/cách thực hiện | Bằng chứng có được |
| --- | --- | --- |
| Mô phỏng provider để test HTTP client của consumer | WireMock stub thủ công hoặc stub sinh từ SCC | Consumer gửi request và xử lý response mô phỏng như mong đợi. |
| Tạo tương tác do consumer định nghĩa trong Pact | Pact consumer test với Pact mock server | Consumer dùng được tương tác đã khai báo, pact artifact được tạo. |
| Xác minh provider thật đáp ứng pact | Pact provider verification, có provider state | Provider thật trả response khớp các matcher của pact. |
| Xác minh provider theo SCC DSL | Test được SCC sinh và chạy trên ứng dụng provider | Endpoint provider được kiểm tra theo contract SCC. |
| Quản lý bản hợp đồng và kết quả tương thích Pact | Pact Broker và quy trình publish/verify/can-i-deploy | Trạng thái tương thích giữa các phiên bản đã được kiểm tra. |

**Điểm mấu chốt:** WireMock là **môi trường mô phỏng** rất hữu ích; tính đúng đắn của hợp đồng vẫn cần nguồn định nghĩa hợp đồng và bước xác minh provider thích hợp.

## 3. Ba vị trí thực tế của WireMock trong quy trình

### 3.1. Stub provider khi kiểm thử consumer

Giả sử **checkout-service** gọi **inventory-service** để hỏi số lượng tồn kho. Trong consumer test, thay base URL của inventory-service bằng URL của WireMock. Khi đó có thể kiểm tra:

- Checkout có gọi đúng method, path, query và header không?
- Checkout có deserialize JSON đúng DTO Java không?
- Checkout có xử lý 200, 404, 409 hoặc 503 theo hành vi đã định không?
- Checkout có xử lý timeout, mảng rỗng, dữ liệu thiếu hoặc response lỗi được không?

WireMock cho phản hồi nhanh, tái lập được và không cần inventory-service khởi động. Đây là lợi thế lớn khi chạy test thường xuyên trong CI.

### 3.2. Chạy stub được sinh từ Spring Cloud Contract

Trong quy trình SCC, hợp đồng được định nghĩa bằng DSL, thường nằm cùng provider hoặc ở kho hợp đồng quản lý chung. SCC có thể:

1. Sinh test để kiểm tra provider.
2. Sinh **stub artifact** với mapping HTTP (thường dựa trên WireMock) để consumer sử dụng.
3. Cho consumer chạy stub thông qua **Spring Cloud Contract Stub Runner** hoặc cơ chế khởi chạy stub tương đương.

Khi đó WireMock là **runtime phục vụ các response được sinh từ hợp đồng**, giảm công việc viết tay lại cùng một mô tả request/response cho từng consumer test. Điều này giúp giảm nguy cơ contract và stub thủ công bị lệch.

### 3.3. Cô lập dịch vụ phụ thuộc trong provider test

Giả sử inventory-service đang được **xác minh như provider** đối với checkout-service, nhưng nội bộ nó lại gọi pricing-service. Có thể dùng WireMock giả lập pricing-service để inventory-service chạy ổn định trong provider verification.

~~~text
Pact verifier / SCC-generated test
               |
               | HTTP request theo contract
               v
       inventory-service THẬT
               |
               | request nội bộ
               v
       WireMock (pricing-service)
~~~

Vị trí này hoàn toàn khác với việc thay inventory-service bằng stub. Trong **provider verification**, endpoint cần xác minh vẫn phải là provider thật. Nếu verifier chỉ gọi vào WireMock mô phỏng chính inventory-service, bạn đang kiểm tra stub do mình viết, không chứng minh inventory-service thật đáp ứng contract.

## 4. Thiết kế một stub đúng với tương tác HTTP

Consumer gọi:

~~~http
GET /api/stocks/SKU-123 HTTP/1.1
Accept: application/json
X-Client-Id: checkout-service
~~~

Provider cam kết một phản hồi thành công:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "available": 7,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

Một stub WireMock tốt cần thể hiện **đúng những thành phần mà consumer thật sự sử dụng**:

| Thành phần | Cách mô phỏng | Vì sao cần |
| --- | --- | --- |
| Method | GET | Phân biệt thao tác đọc với POST/DELETE. |
| URL/path | /api/stocks/SKU-123 | Consumer phải gọi đúng resource. |
| Header request | Accept tương thích JSON nếu contract yêu cầu | Phát hiện client gửi định dạng không được hỗ trợ. |
| Status response | 200 | Consumer xử lý nhánh thành công. |
| Header response | Content-Type: application/json | Cho phép client giải mã JSON. |
| JSON body | sku, available, backorder, updatedAt | Kiểm tra cách consumer đọc dữ liệu. |

Tuy nhiên, **mức chi tiết của stub mapping không phải lúc nào cũng bằng mức độ cam kết trong contract**. Ví dụ WireMock có thể trả fixed value available = 7 để consumer test dễ đoán, trong khi hợp đồng provider chỉ yêu cầu available là số nguyên. Đừng suy từ dữ liệu mẫu rằng production provider phải luôn trả 7.

### URL matching: đúng endpoint, đúng mức độ

WireMock có các kiểu so khớp khác nhau:

- **urlEqualTo:** khớp toàn bộ URL path và query string theo chuỗi được cấu hình; phù hợp khi request rất cụ thể.
- **urlPathEqualTo:** khớp path, tách biệt query; thường kết hợp với **withQueryParam** nếu query có ý nghĩa.
- **urlPathMatching:** khớp path bằng regex; hữu ích cho path chứa ID biến thiên.
- **Header/body matchers:** kiểm tra request chỉ khi consumer thật sự phải gửi đúng thông tin.

Nếu API là GET /api/stocks?sku=SKU-123, chỉ khớp path /api/stocks mà không khớp query sku sẽ để lọt một consumer gửi sai SKU. Ngược lại, nếu query có thêm tham số không ảnh hưởng đến hành vi consumer, so khớp nguyên chuỗi URL có thể quá chặt.

## 5. Ví dụ chạy WireMock với JUnit 5 và Java

Ví dụ dưới đây dùng WireMock server chạy **cổng động** để các test chạy song song không tranh cổng. Đoạn code minh họa cho Java và WireMock hiện đại; cần chọn dependency và import đúng phiên bản dự án.

~~~java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.Test;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.junit.jupiter.api.Assertions.*;

class InventoryClientWireMockTest {

    @Test
    void docTonKhoVaGuiDungRequest() {
        WireMockServer mock = new WireMockServer(wireMockConfig().dynamicPort());
        mock.start();

        try {
            mock.stubFor(get(urlEqualTo("/api/stocks/SKU-123"))
                .withHeader("Accept", containing("application/json"))
                .willReturn(aResponse()
                    .withStatus(200)
                    .withHeader("Content-Type", "application/json")
                    .withBody("""
                        {
                          "sku": "SKU-123",
                          "available": 7,
                          "backorder": false,
                          "updatedAt": "2026-12-10T09:00:00Z"
                        }
                        """)));

            // InventoryClient là HTTP client thật của checkout-service.
            InventoryClient client = new InventoryClient(mock.baseUrl());

            StockResponse response = client.getStock("SKU-123");

            assertEquals("SKU-123", response.sku());
            assertEquals(7, response.available());
            assertFalse(response.backorder());

            mock.verify(1, getRequestedFor(urlEqualTo("/api/stocks/SKU-123"))
                .withHeader("Accept", containing("application/json")));
        } finally {
            mock.stop();
        }
    }
}
~~~

Test này cho thấy ba khả năng:

1. **Arrange:** WireMock dựng response xác định theo request.
2. **Act/Assert:** InventoryClient thật gửi HTTP rồi deserialize thành StockResponse và đi qua các assertion.
3. **Verify request:** kiểm tra client thực sự gọi đúng endpoint, đúng header và số lần cần thiết.

**Lưu ý:** InventoryClient và StockResponse là thành phần ứng dụng minh họa, không phải class do WireMock tự cung cấp. Với client Spring sử dụng WebClient, RestClient hoặc RestTemplate, cần cấu hình base URL đến **mock.baseUrl()** bằng dependency injection hoặc cấu hình của test. Nếu test vô tình vẫn dùng URL môi trường thật, kết quả không phản ánh stub vừa dựng.

### Vì sao phải dùng cổng động?

Đặt cứng cổng 8089 cho mọi test có thể gây lỗi “port already in use” trên máy phát triển hoặc CI chạy song song. **dynamicPort()** yêu cầu WireMock tìm một cổng còn trống; client nhận URL ở runtime qua **mock.baseUrl()**. Khi dùng Spring Boot, có thể truyền URL này vào property của HTTP client trong lúc khởi tạo test context.

### Vì sao không chỉ assert response?

Nếu chỉ assert số tồn kho bằng 7, test có thể bỏ sót client gọi sai query param, thiếu header Authorization hoặc gửi trùng request. **verify** kiểm tra request mà stub nhận được. Ngược lại, việc request khớp cũng chưa đủ: test vẫn phải kiểm tra consumer có hiểu body và các nhánh xử lý.

## 6. Stub mapping dạng JSON: tài sản có thể tái sử dụng

WireMock có thể đọc stub mapping ở dạng JSON. Ví dụ một mapping cho GET tồn kho:

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/api/stocks/SKU-123",
    "headers": {
      "Accept": {
        "contains": "application/json"
      }
    }
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "sku": "SKU-123",
      "available": 7,
      "backorder": false,
      "updatedAt": "2026-12-10T09:00:00Z"
    }
  }
}
~~~

Khi dùng standalone WireMock với file mappings, những mapping như trên thường nằm trong thư mục **mappings/**; phần body lớn có thể tách thành file trong **__files/** và tham chiếu từ mapping. Trong CI, cùng một tập mapping có thể được dùng bởi nhiều môi trường test nếu được cấu hình và quản lý phiên bản đúng.

**Ưu điểm:** dễ xem diff, tái sử dụng và chạy độc lập với mã test Java. **Rủi ro:** mapping viết tay có thể lệch contract thật khi provider thay đổi. Nếu đội đã dùng SCC, ưu tiên tiêu thụ **stub được sinh từ contract và có version** cho những interaction do SCC quản lý; mapping thủ công phù hợp cho tình huống giả lập bổ sung hoặc phụ thuộc không có contract artifact.

### Request body matching

Khi consumer gửi POST, chỉ khớp method và URL có thể chưa đủ:

~~~http
POST /api/reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-123","quantity":2}
~~~

Ví dụ WireMock:

~~~java
mock.stubFor(post(urlPathEqualTo("/api/reservations"))
    .withHeader("Content-Type", containing("application/json"))
    .withRequestBody(matchingJsonPath("$.sku", equalTo("SKU-123")))
    .withRequestBody(matchingJsonPath("$.quantity"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Location", "/api/reservations/RSV-701")
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"reservationId":"RSV-701","status":"CONFIRMED"}
            """)));
~~~

Ở đây matchingJsonPath kiểm tra **sku** và sự tồn tại của **quantity**; nó **chưa bảo đảm quantity là số nguyên dương**. Nếu consumer/provider cam kết quy tắc chặt hơn, phải thêm matcher hoặc kiểm thử phù hợp. Giá trị 201, Location và body mô tả một tình huống tài nguyên được tạo thành công, không phải mặc định cho mọi POST.

Các cách khớp khác gồm **equalToJson** để so khớp cấu trúc JSON với tùy chọn bỏ qua phần tử bổ sung hoặc thứ tự mảng (tùy cấu hình), cũng như regex, contains và JSONPath. Chọn matcher theo **phụ thuộc thực tế của API**, tránh khóa cứng thứ tự field trong JSON khi thứ tự không có ý nghĩa.

## 7. Dùng WireMock để kiểm thử các response khác nhau

Không phải mọi test consumer đều kiểm tra 200 OK. Contract có thể bao gồm nhiều interaction và mỗi interaction cần phản hồi có ý nghĩa:

| Tình huống | Stub WireMock | Điều consumer cần chứng minh |
| --- | --- | --- |
| Đọc SKU tồn tại | 200 + JSON đúng cấu trúc | Deserialize và sử dụng lượng tồn. |
| Tạo reservation thành công | 201 + Location + body nếu API cam kết | Lưu ID và truy xuất tài nguyên mới. |
| Chấp nhận công việc bất đồng bộ | 202 + jobId nếu có trong contract | Không coi công việc đã hoàn tất. |
| Hủy reservation thành công | 204, **không có body** | Không cố parse JSON khi response rỗng. |
| SKU không tồn tại | 404 + error body theo API | Xử lý tình huống tài nguyên không có. |
| Thiếu hàng | 409 hoặc mã lỗi đã thống nhất | Hiển thị/xử lý từ chối giữ hàng. |
| Provider tạm unavailable | 503, có thể kèm header Retry-After | Chạy nhánh retry/fallback khi được thiết kế. |
| Phụ thuộc phản hồi chậm | Stub thêm delay | Kiểm tra timeout và khả năng phục hồi của client. |

### Ví dụ response lỗi và delay

~~~java
mock.stubFor(get(urlEqualTo("/api/stocks/SKU-MISSING"))
    .willReturn(aResponse()
        .withStatus(404)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"code":"STOCK_NOT_FOUND","message":"SKU không tồn tại"}
            """)));

mock.stubFor(get(urlEqualTo("/api/stocks/SKU-SLOW"))
    .willReturn(aResponse()
        .withStatus(200)
        .withFixedDelay(2500)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"sku":"SKU-SLOW","available":3,"backorder":false}
            """)));
~~~

Delay là một cách chủ động gây điều kiện timeout; ngưỡng timeout phụ thuộc cấu hình HTTP client. Kiểm thử timeout, retry, circuit breaker và fallback thường thuộc **resilience/integration testing**, dù WireMock cùng phục vụ việc dựng môi trường. Không nên đưa mọi ngưỡng timing vào contract như cam kết cứng nếu hệ thống không quy định SLA tương ứng.

### Những response mà WireMock không nên che giấu

Một mapping quá rộng như “bất kỳ GET nào cũng trả 200” khiến consumer gọi sai endpoint vẫn xanh. Một mapping khác luôn trả JSON hoàn hảo có thể che tình trạng consumer không xử lý null, field thiếu, mảng rỗng hoặc error body.

Hãy thiết kế stub đủ rõ để **request sai bị phát hiện**, tạo case cần thiết cho các nhánh consumer sử dụng và để unmatched request lộ thành lỗi test, thay vì trả success chung chung.

## 8. WireMock scenarios và trạng thái thay đổi theo thời gian

Một số API không trả mãi một response cố định. Ví dụ, GET /api/report-jobs/JOB-901 lần đầu trả **QUEUED**, lần sau trả **COMPLETED**. WireMock có thể dùng **scenario** để mô phỏng trạng thái của stub.

~~~java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

mock.stubFor(get(urlEqualTo("/api/report-jobs/JOB-901"))
    .inScenario("report-job-901")
    .whenScenarioStateIs(Scenario.STARTED)
    .willReturn(okJson("""
        {"jobId":"JOB-901","status":"QUEUED"}
        """))
    .willSetStateTo("completed"));

mock.stubFor(get(urlEqualTo("/api/report-jobs/JOB-901"))
    .inScenario("report-job-901")
    .whenScenarioStateIs("completed")
    .willReturn(okJson("""
        {"jobId":"JOB-901","status":"COMPLETED"}
        """)));
~~~

Như vậy, consumer có thể được kiểm thử khi poll job theo thời gian. Tuy nhiên:

- Scenario state thuộc **WireMock test server**, không phải job thật của provider.
- Phải reset scenario và request journal giữa các test để tránh state còn sót làm kết quả phụ thuộc thứ tự chạy.
- Không vì scenario đã mô phỏng QUEUED → COMPLETED mà kết luận provider production thực sự hoàn tất công việc đúng hạn. Workflow thực cần được kiểm tra bằng integration/end-to-end test khi phù hợp.

WireMock còn có thể mô phỏng fault kết nối và response theo dữ liệu request; hãy chỉ thêm độ phức tạp khi tình huống đó bảo vệ một hành vi của consumer.

## 9. WireMock và Spring Cloud Contract: từ DSL đến stub dùng được

Xét contract SCC định nghĩa GET tồn kho:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_sku_123'
    request {
        method 'GET'
        url '/api/stocks/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            available: 7,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

Contract mô tả request, status và response; **bodyMatchers** phân biệt giá trị cố định và dữ liệu được phép biến thiên. SCC có thể tạo:

1. **Provider-side generated tests**: gọi endpoint provider thật trong test và so khớp response theo contract.
2. **Stub mappings**: biểu diễn các tương tác đã khai báo để WireMock phục vụ consumer test.
3. **Stub artifact có version**: dùng cùng version của provider/contract đã phát hành trong hệ sinh thái Maven/Gradle, tùy quy trình nhóm.

Luồng khái niệm:

~~~text
SCC contract DSL
      |
      +------> Generated provider test ------> inventory-service thật
      |
      +------> WireMock stub mappings ------> Stub artifact (versioned)
                                                    |
                                                    v
                                            checkout-service test
~~~

Stub có thể được khởi chạy bằng **Spring Cloud Contract Stub Runner**. Khi consumer test dùng Stub Runner, không cần chép lại tất cả mapping bằng tay. Để tiêu thụ đúng stub, nhóm cần thống nhất **group ID, artifact ID, version, classifier stubs, repository/mode tải artifact và port**. Các thông số ấy phụ thuộc cấu hình build cụ thể, không nên giả định artifact tên gì chỉ từ tên microservice.

Ví dụ minh họa một consumer test theo mô hình SCC Stub Runner:

~~~java
@SpringBootTest(properties = {
    "inventory.client.base-url=http://localhost:8099"
})
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:1.4.0:stubs:8099",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class CheckoutUsingGeneratedStubTest {
    // Gọi client HTTP thực đang đọc inventory.client.base-url
    // rồi kiểm tra cách consumer xử lý response stub.
}
~~~

Ở ví dụ trên, port 8099, tọa độ artifact và property client **được chọn để minh họa**. Khi chạy thực tế, chúng phải khớp artifact tồn tại trong repository local của Maven và cách ứng dụng cấu hình HTTP client. Nếu cần lấy artifact từ repository từ xa, chọn stub mode và repository phù hợp. Cố định port ở nhiều suite chạy song song có thể gây xung đột; sử dụng cơ chế lấy port được Stub Runner cấp khi thiết kế test phức tạp hơn.

**Giá trị chính của hướng SCC:** provider test và stub consumer cùng sinh từ một nguồn contract, giúp hạn chế tình trạng consumer thử trên một stub viết tay khác với yêu cầu provider đang được kiểm tra.

### Stub sinh ra có phải là “provider đã được xác minh”?

**Không tự động.** Việc sinh stub thành công chỉ cho thấy công cụ đã xử lý định nghĩa contract. Cần chạy generated provider tests trên provider thật và đảm bảo build phát hành gắn với kết quả kiểm thử phù hợp. Một stub sinh từ contract sai hoặc chưa được provider đáp ứng vẫn có thể giúp consumer test xanh trong khi tích hợp thật thất bại.

## 10. WireMock và Pact: hai cơ chế cần phân biệt

Với **Pact**, consumer mô tả các interaction trong Pact DSL và chạy test bằng **Pact mock server**. Pact mock server là một phần của công cụ Pact; nó không cần phải được thay bằng WireMock để sinh pact.

~~~text
Pact consumer test
    |
    | HTTP request qua Pact mock server
    v
Pact interaction + matching rules
    |
    v
Pact file --> Pact Broker --> Provider verification trên provider thật
~~~

Với **WireMock**, consumer test thường dùng mapping/stub:

~~~text
Consumer test --> WireMock --> Response định trước
                            \
                             \ mapping không tự sinh Pact file
~~~

So sánh nhanh:

| Tiêu chí | WireMock | Pact |
| --- | --- | --- |
| Trọng tâm | Stub/mock HTTP để cô lập phụ thuộc và kiểm tra client. | Consumer-driven contract testing có quy trình xác minh provider. |
| Khai báo dữ liệu | Mapping HTTP hoặc DSL Java, có thể lấy từ SCC-generated stubs. | Interaction, provider state, matcher trong Pact DSL/artifact. |
| Consumer test | Chạy với WireMock server. | Chạy với Pact mock server. |
| Provider verification | Không phải chức năng tự động suy ra từ mapping viết tay. | Pact verifier gọi provider thật theo pact và matching rules. |
| Quản lý artifact/version | Tùy nhóm; hoặc SCC stub artifact có version. | Pact Broker quản lý pact, version và kết quả verification. |
| Tạo lỗi/delay/stateful responses | Mạnh, phù hợp kiểm thử client resilience. | Có tương tác và provider state; mục tiêu chính là hợp đồng tích hợp. |

Không cần chạy đồng thời hai mock server cho cùng một request chỉ vì dự án sử dụng cả Pact và WireMock. Có thể dùng **Pact mock server cho consumer-driven contract test**, còn WireMock cho **test client với lỗi mạng, dependency thứ cấp**. Nếu chọn SCC, WireMock là runtime quen thuộc cho stub được SCC sinh.

### Một sai lầm cần tránh

**Sai:** tạo WireMock mapping hoàn hảo cho inventory-service, cho checkout-service gọi và thấy test xanh; sau đó tuyên bố inventory-service tương thích.

**Đúng:** test trên WireMock chứng minh checkout-service xử lý được response mẫu. Sau đó cần **Pact provider verification** hoặc **SCC-generated provider tests** để chứng minh inventory-service thật đáp ứng hợp đồng mà consumer dựa vào.

## 11. Cô lập dữ liệu và ranh giới test với WireMock

WireMock không cần database production, điều này giúp bài test consumer tránh dữ liệu thay đổi khó đoán. Tuy vậy, nó cũng có **trạng thái test**: request journal, scenario state, các stub được đăng ký động và đôi khi response được cấu hình theo dữ liệu test. Cần quản lý vòng đời rõ ràng:

- Khởi động server riêng cho test hoặc test suite theo chiến lược phù hợp.
- Reset stub và request journal giữa những test có thể ảnh hưởng nhau.
- Reset scenario state khi dùng luồng nhiều bước.
- Cấu hình base URL qua injection, tránh trỏ nhầm dịch vụ thật.
- Dùng dữ liệu giả, không lưu access token hay dữ liệu khách hàng trong mapping/artifact.
- Không dùng chung một WireMock instance stateful giữa các test chạy song song nếu không có cơ chế cô lập.

Với **provider verification**, WireMock chỉ cô lập các phụ thuộc mà provider đang gọi. Provider state của Pact/SCC vẫn phải chuẩn bị dữ liệu nghiệp vụ của chính provider bằng database dành riêng cho test, transaction hoặc fixture có thể tái lập. WireMock không thay thế việc dựng provider state.

### Đâu là ranh giới bằng chứng?

| Kết quả test | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Consumer + WireMock xanh | Client xử lý tốt những response mẫu đã thiết lập. | Provider thật đang trả các response đó. |
| Consumer Pact test xanh | Client thực hiện tương tác đã khai báo và tạo pact. | Provider đã verify pact. |
| Provider Pact verification xanh | Provider phiên bản đã test đáp ứng các interaction/matcher được verify. | Mọi phiên bản đang triển khai và mọi tình huống nghiệp vụ đều an toàn. |
| SCC provider tests và consumer stub tests xanh | Provider và consumer đã được kiểm tra theo contract/stub tương ứng. | Tất cả dữ liệu production, network và dependency đều đã được bao phủ. |

Đặt tên test và báo cáo rõ ràng để người đọc không hiểu nhầm một bài mock test thành kiểm chứng tương thích toàn hệ thống.

## 12. Quản lý phiên bản stub và phát hiện contract drift

**Contract drift** là tình trạng mô tả trong stub/contract không còn phản ánh hành vi provider hoặc cách consumer đang sử dụng API.

Ví dụ:

1. Checkout service dùng mapping WireMock trả body có **available** là integer.
2. Inventory service thay đổi API thành **available** là string.
3. Consumer test trên mapping cũ vẫn xanh.
4. Khi triển khai, checkout-service có thể lỗi deserialize hoặc xử lý sai.

Đó là lý do test chỉ dựa trên stub không đủ. Cần thêm lớp provider verification và quản lý artifact:

- Dùng hợp đồng có phiên bản hoặc stub artifact có version; tránh phụ thuộc tùy ý vào bản “latest”.
- Với SCC, chạy generated provider tests trước khi coi stub artifact là tin cậy để tiêu thụ.
- Với Pact, publish pact theo version consumer, verify trên provider version và ghi kết quả lên Pact Broker.
- Sử dụng **can-i-deploy** của Pact Broker để đối chiếu tương thích phiên bản triển khai, thay vì suy rằng “test xanh trên mock” là có thể deploy.
- Khi một API thay đổi kiểu/status/path hoặc bỏ field, xem lại matcher, consumer behavior và tập test theo đúng phiên bản liên quan.

**Pact Broker không phải WireMock stub registry theo mặc định.** Broker chủ yếu quản lý pact, các pacticipant/phiên bản và kết quả verification. SCC stub artifact thường được phân phối theo repository/artifact management của Java. Không trộn lẫn hai cơ chế lưu trữ.

## 13. Gợi ý phân lớp kiểm thử và CI/CD

Một pipeline cho hệ thống Java/Spring có thể tổ chức:

~~~text
                   Pull request checkout-service
                              |
                              v
               Unit test + HTTP client test
                     (WireMock)
                              |
                              v
               Contract consumer test
                 (Pact hoặc SCC stub)
                              |
                              v
               Publish pact / chọn version stub

                   Pull request inventory-service
                              |
                              v
               Unit + integration tests
               (có thể WireMock phụ thuộc)
                              |
                              v
               Pact provider verification
                 hoặc SCC-generated tests
                              |
                              v
               Ghi nhận kết quả, phát hành artifact
                              |
                              v
                    Deployment gate
~~~

Không bắt buộc mọi dự án phải dùng cả Pact và SCC. Nếu dùng Pact, phần publish/verification/can-i-deploy đi theo Pact Broker. Nếu dùng SCC, nguồn contract và stub artifact phải được quản lý đồng bộ với provider tests. WireMock dùng xuyên suốt nơi cần mock phụ thuộc.

### Những điểm nên quan sát trong CI

- **Test nhanh và ổn định:** cổng động, fixture cô lập và không cần môi trường thật cho consumer unit/integration test.
- **Request mismatch nhìn thấy rõ:** log request WireMock thực sự nhận, unmatched requests và stub mapping dự kiến.
- **Provider verification được chạy:** không chỉ consumer test dùng mock.
- **Artifact có nguồn gốc:** biết stub sinh từ phiên bản contract/provider nào hoặc mapping do ai sở hữu.
- **Thay đổi hợp đồng được phát hiện trước deploy:** check tương thích với các consumer/provider version liên quan.

Tránh chỉ đặt success 200 cho mọi URL để pipeline luôn xanh; test như vậy không bảo vệ được tích hợp.

## 14. Chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| WireMock trả 404 dù có stub | URL, query, header hoặc body không khớp mapping. | Xem request journal và unmatched request; so với matcher. |
| Test gọi provider thật thay vì WireMock | Base URL không được thay trong test context. | Kiểm tra cấu hình client và địa chỉ cổng động. |
| Test pass khi chạy riêng, fail khi chạy cả suite | Stub/requests/scenario state bị rò giữa test hoặc xung đột cổng. | Cô lập server, reset state, dùng dynamic port. |
| Consumer test xanh nhưng provider verification đỏ | Provider không đáp ứng contract hoặc provider state thiếu. | Kiểm tra mismatch cụ thể trên provider, không sửa stub để che lỗi. |
| SCC stub không tải được | Sai tọa độ group/artifact/version/classifier hoặc chế độ repository. | Kiểm tra thông số Stub Runner và artifact đã publish. |
| Stub có response nhưng client lỗi deserialize | JSON shape/type hoặc Content-Type không đúng kỳ vọng. | Kiểm tra DTO/Jackson và response body mẫu. |
| Không tái hiện được timeout | Client timeout chưa thấp hơn delay hoặc client có retry. | Kiểm tra cấu hình timeout/retry, thời điểm và số request. |
| Pact Broker báo thiếu verification | Pact đã publish nhưng provider version chưa verify/publish kết quả. | Xác minh pipeline provider và quan hệ version/branch. |

Đặc biệt, WireMock mặc định có thể trả **404** khi không có mapping khớp. Trong ngữ cảnh consumer test, đây thường là dấu hiệu **stub chưa match request**, không nhất thiết là response 404 nghiệp vụ mà provider thật sẽ trả. Khi muốn test consumer xử lý “SKU không tồn tại”, hãy khai báo **một stub 404 tường minh** và kiểm tra request đúng.

## 15. Bài thực hành: xác định khi nào WireMock là đủ

Giả sử checkout-service có ba nhu cầu:

**A. Đọc tồn kho khi SKU tồn tại**

Request GET /api/stocks/SKU-123; kết quả mong đợi 200 với sku, available và backorder.

**B. Đặt giữ hàng khi không đủ tồn kho**

Request POST /api/reservations; provider theo API được thiết kế để trả 409 với error code OUT_OF_STOCK.

**C. Kiểm tra checkout-service retry khi inventory-service trả 503**

Client retry tối đa theo chính sách cấu hình, sau đó trả lỗi có thể hiển thị cho người dùng.

Hãy tự lập ba stub WireMock tương ứng và phân biệt mục tiêu kiểm thử:

| Tình huống | WireMock giúp gì? | Bước khác cần có |
| --- | --- | --- |
| A | Trả 200 JSON cố định, kiểm tra URL/Accept, kiểm tra DTO consumer. | Provider verification bảo đảm API thật trả đúng cấu trúc đã cam kết. |
| B | Trả 409 và error body theo contract; test client phân nhánh xử lý thiếu hàng. | Xác minh provider thật trả 409 theo state thiếu tồn kho. |
| C | Trả 503 hoặc delay, ghi số lần request, kiểm tra retry/fallback. | Test resilience phù hợp; không coi số lần retry là phần mặc định của contract provider. |

Sau đó đặt ra các thay đổi:

1. Provider đổi **available** từ number sang string: Consumer test với stub cũ có tự phát hiện không?
2. Stub WireMock GET chỉ match path và bỏ query sku: consumer gửi sai SKU có thể vẫn pass không?
3. Provider verification được cấu hình để gọi WireMock thay cho endpoint provider thật: kết quả xanh có chứng minh provider tương thích không?
4. SCC sinh stub v1.4.0 nhưng checkout test vô tình chạy stub v1.2.0: rủi ro là gì?
5. Client thử gọi POST một lần nhưng WireMock ghi hai request: nên kiểm tra logic nào trước?

Gợi ý:

- (1) **Không**, nếu stub vẫn giữ dữ liệu cũ; cần provider verification hoặc kiểm tra khác với provider thật.
- (2) **Có thể**, vì matcher không bảo vệ query quan trọng; thêm withQueryParam nếu consumer phụ thuộc.
- (3) **Không**, vì đã thay đối tượng cần xác minh bằng bản giả lập.
- (4) Test có thể xanh trên hợp đồng lỗi thời; nên gắn stub version với đúng nhánh/phiên bản mà quy trình yêu cầu.
- (5) Kiểm tra retry, interceptor và request matching; dùng request journal để xác định request thực tế.

## 16. Ghi nhớ

WireMock là **HTTP mock/stub server** giúp consumer test chạy nhanh, ổn định và tái lập; cũng giúp cô lập các dịch vụ phụ thuộc khi kiểm thử provider. Nó cho phép mô tả request matcher, response status/header/body, tình huống lỗi, độ trễ, scenario và xác minh request đã gửi.

Trong **Spring Cloud Contract**, WireMock thường phục vụ **stub được sinh từ contract** để consumer kiểm thử, trong khi generated provider tests xác minh API thật. Trong **Pact**, consumer test thông thường chạy với **Pact mock server** và tạo pact file; provider verification mới kiểm tra provider thật, còn Pact Broker quản lý pact và kết quả tương thích giữa các phiên bản.

Khi xây dựng quy trình hợp đồng cho Java/Spring, hãy xác định rõ **đối tượng đang được test**, **nguồn định nghĩa response** và **bằng chứng tương thích còn thiếu**. Một consumer test xanh với WireMock là bước kiểm chứng cần thiết cho hành vi client, nhưng chỉ khi kết hợp kiểm thử provider và quản lý phiên bản hợp đồng phù hợp, nhóm mới có cơ sở phát hiện thay đổi phá vỡ tích hợp trước khi triển khai.
