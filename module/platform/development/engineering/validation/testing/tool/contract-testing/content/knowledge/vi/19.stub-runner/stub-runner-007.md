# Lấy cổng động và kết nối client tới đúng stub

## 1. Mục tiêu và bối cảnh

Trong contract testing với Java/Spring, consumer thường muốn kiểm thử client thật mà không phụ thuộc việc provider đã khởi động, dữ liệu staging còn đúng hay mạng giữa các service có sẵn. Spring Cloud Contract Stub Runner giúp khởi động các HTTP stub từ artifact do provider phát hành. Mỗi stub có thể chạy tại một cổng được cấp **động**. Tại thời điểm viết test, ta không nên giả định cổng luôn là 8080, 8090 hay một con số đã dùng ở máy phát triển.

Ví dụ: checkout-service cần gọi inventory-service để lấy tồn kho. Stub của inventory-service được Stub Runner khởi động tại cổng 12843 trong lần chạy đầu, nhưng tại 12917 trong lần chạy tiếp theo. Nếu RestClient vẫn trỏ tới http://localhost:8080 thì test có thể:

- Kết nối nhầm ứng dụng inventory thật đang chạy trên máy;
- Kết nối tới một WireMock khác của test suite;
- Nhận Connection refused và báo lỗi giả;
- Tình cờ chạy xanh ở máy developer nhưng thất bại trong CI song song.

**Nguyên tắc cốt lõi:** lấy địa chỉ stub từ chính Stub Runner sau khi nó khởi động, xác định stub bằng **groupId và artifactId của provider**, sau đó truyền địa chỉ đó tới client đang được kiểm thử. Không dùng cổng tĩnh làm mặc định ngầm; không tìm cổng bằng cách đoán.

Bài thuộc chương **Stub Runner** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, bao gồm consumer interactions, provider verification, stub generation, quản lý phiên bản, cô lập dữ liệu và CI/CD. Bài tập trung vào dynamic port discovery, wiring HTTP clients, nhiều provider stubs, phân biệt artifact identity với service URL và tránh các bẫy về lifecycle Spring TestContext.

Sau bài này, bạn có thể:

1. Giải thích vì sao Stub Runner dùng cổng động và lợi ích của nó khi chạy song song.
2. Khai báo đúng stub artifact theo tọa độ Maven và chọn chế độ tìm stub thích hợp.
3. Lấy URL/cổng bằng StubFinder hoặc cơ chế injection được framework hỗ trợ.
4. Cấu hình RestClient, WebClient, RestTemplate và client ứng dụng để gọi đúng stub.
5. Phân biệt discovery tại runtime với property resolution lúc Spring context khởi tạo.
6. Xác minh request thật sự đi tới stub của provider mong muốn.
7. Chẩn đoán lỗi không tìm thấy stub, cổng sai, version sai, path không khớp và xung đột CI.

## 2. Stub Runner nằm ở đâu trong vòng đời contract testing?

Một quy trình Spring Cloud Contract tiêu biểu:

~~~text
Provider: inventory-service
  |
  | Viết hợp đồng HTTP (Groovy/YAML DSL)
  v
Sinh provider-side tests + stub mappings
  |
  | Provider tests xác minh implementation
  v
Đóng gói / publish artifact inventory-service-stubs
  |
  | Maven/Gradle repository hoặc classpath
  v
Consumer test: checkout-service
  |
  | Stub Runner tải/đọc stub artifact
  | WireMock HTTP server khởi động trên cổng động
  v
StubFinder trả URL theo provider artifact identity
  |
  v
HTTP client thật của checkout-service
  |
  v
Assert behavior của consumer
~~~

Trong chuỗi trên, **stub artifact** không đồng nghĩa với stub server đang chạy. Artifact là dữ liệu hợp đồng/mappings được đóng gói; Stub Runner biến dữ liệu đó thành một HTTP endpoint tại runtime.

Nếu provider thay đổi contract, consumer có thể dùng version stub mới để biết code client có tương thích với behavior mới hay không. Tuy nhiên, chỉ chạy consumer với stub không thay thế bước provider kiểm thử implementation thật với generated tests.

## 3. Cổng động nghĩa là gì?

Cổng HTTP là một phần của địa chỉ TCP mà client cần để gửi request:

~~~text
http://127.0.0.1:12843/api/stocks/SKU-123
       |        |
       |        +--- Cổng mà Stub Runner cấp cho HTTP stub
       +------------ Host đang chạy stub
~~~

Trong một lần chạy khác, cổng 12843 có thể đã bị chiếm. Stub Runner có thể tìm cổng khả dụng khác trong dải cấu hình. **Port number là dữ liệu runtime**, không phải một thuộc tính cố định của pact hay contract file.

Ưu điểm của cổng động:

- Giảm va chạm khi các test chạy đồng thời.
- Không buộc toàn bộ nhóm phát triển giữ trống một cổng cố định.
- Cho phép nhiều provider stubs hoạt động trong cùng suite.
- Dễ cô lập quá trình chạy giữa các CI jobs/test suites.

Cổng động không tự bảo đảm isolation tuyệt đối. Các test vẫn có thể va chạm nếu chia sẻ cùng mock state, fixture, file output hoặc một stub server bị tái sử dụng ngoài ý muốn.

### Địa chỉ nào là nguồn sự thật?

Nguồn sự thật là URL thực tế được Stub Runner cung cấp **sau khi server đã được khởi động**. Không suy ra địa chỉ chỉ từ tên service, số thứ tự trong mảng ids hoặc mặc định server.port của Spring Boot application.

## 4. Danh tính stub và tọa độ artifact

Trong Spring Cloud Contract, một stub jar thường được nhận diện bằng các thành phần Maven:

~~~text
groupId:artifactId:version:classifier
~~~

Ví dụ:

~~~text
com.acme:inventory-service:1.4.2:stubs
com.acme:pricing-service:2.1.0:stubs
~~~

| Thành phần | Ý nghĩa | Giá trị ví dụ |
| --- | --- | --- |
| groupId | Namespace Maven/Gradle artifact | com.acme |
| artifactId | Tên artifact provider | inventory-service |
| version | Phiên bản stub artifact | 1.4.2 |
| classifier | Biến thể artifact chứa stubs | stubs |

Trong thực tế artifact stubs thường dùng classifier stubs; tên artifact vật lý có thể giống inventory-service-1.4.2-stubs.jar trong repository Maven. Không nhầm tên artifact với URL:

~~~text
Artifact identity: com.acme:inventory-service:1.4.2:stubs
Runtime URL:      http://127.0.0.1:12843
~~~

Artifact identity giúp Stub Runner biết **stub nào** cần khởi chạy. URL giúp HTTP client biết **stub đang chạy ở đâu**. Hai khái niệm liên kết với nhau qua service discovery của Stub Runner, không phải qua một phép đoán port.

## 5. Cú pháp stub id và lựa chọn cổng

Stub Runner hỗ trợ khai báo ID có phần cổng tường minh tùy cú pháp cấu hình. Dạng quen thuộc:

~~~text
groupId:artifactId:version:classifier
groupId:artifactId:version:classifier:port
~~~

Ví dụ:

~~~text
com.acme:inventory-service:1.4.2:stubs
~~~

Ở dạng không chỉ định cổng, runner chọn cổng trong phạm vi được cấu hình. Nếu cố định cổng:

~~~text
com.acme:inventory-service:1.4.2:stubs:8091
~~~

thì test phải bảo đảm cổng đó chưa được sử dụng. Với nhiều job chạy song song, cổng cố định là nguồn xung đột phổ biến.

### Khi nào dùng version cụ thể?

Trong ví dụ học có thể thấy wildcard version như:

~~~text
com.acme:inventory-service:+:stubs
~~~

Wildcard hữu ích để thí nghiệm khi chỉ muốn version mới nhất đang có theo repository resolution. **Trong CI cần tính tái tạo**, nên pin version từ dependency management hoặc pipeline input rõ ràng. Một test xanh hôm qua nhưng hôm nay tự kéo bản stub khác sẽ khó truy nguyên hơn test dùng artifact version cố định.

## 6. Chọn đúng chế độ lấy stub: CLASSPATH, LOCAL, REMOTE

Stub Runner có nhiều chế độ tìm artifact, thường gọi là StubsMode:

| Chế độ | Nguồn stub | Khi hữu ích | Cạm bẫy |
| --- | --- | --- | --- |
| CLASSPATH | Stub resources/JAR đã có trên test classpath | Test local hoặc build cùng repo có stub dependency | Thiếu dependency thì không tìm ra mapping. |
| LOCAL | Local Maven repository | Provider được install trước khi consumer test | CI runner sạch không có stub artifact. |
| REMOTE | Remote Maven-compatible artifact repository | CI đa dự án, provider/consumer tách repo | URL, credentials, connectivity hoặc version không đúng. |

Ví dụ khai báo LOCAL:

~~~java
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

LOCAL **không có nghĩa** Stub Runner tự khởi chạy inventory-service implementation; nó lấy artifact stub từ local repository rồi tạo server giả lập. REMOTE không có nghĩa client sẽ gọi provider remote: remote chỉ là nguồn tải artifact; stub HTTP server thường vẫn chạy tại nơi thực thi test.

Nếu dùng classpath mode, phải bảo đảm mapping/resources đúng format mong đợi của phiên bản SCC nằm trong test runtime classpath. Không chỉ thêm artifact bất kỳ rồi giả định runner sẽ tự phát hiện.

## 7. Ví dụ đầy đủ: JUnit 5, Spring Boot và StubFinder

Giả sử consumer checkout-service dùng Spring Boot và cần kiểm tra GET tồn kho.

~~~java
package com.acme.checkout.contract;

import java.net.URL;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.stubrunner.StubFinder;
import org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner;
import org.springframework.cloud.contract.stubrunner.spring.StubRunnerProperties;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientContractTest {

    @Autowired
    StubFinder stubFinder;

    record StockResponse(String sku, int available) {}

    @Test
    void readsStockFromInventoryStub() {
        URL stubUrl =
            stubFinder.findStubUrl("com.acme", "inventory-service");
        assertNotNull(stubUrl, "Inventory stub must be running");

        RestClient restClient =
            RestClient.create(stubUrl.toExternalForm());

        StockResponse result = restClient.get()
            .uri("/api/stocks/{sku}", "SKU-123")
            .retrieve()
            .body(StockResponse.class);

        assertNotNull(result);
        assertEquals("SKU-123", result.sku());
        assertEquals(7, result.available());
    }
}
~~~

Ví dụ giả định stub mapping của inventory-service có interaction GET /api/stocks/SKU-123 trả HTTP 200 với JSON fields sku và available. Phải có artifact version 1.4.2 theo LOCAL mode trước khi chạy.

Điểm quan trọng:

1. **Không hard-code cổng** vào RestClient.
2. StubFinder được lấy từ Spring test context do Stub Runner cấu hình.
3. findStubUrl xác định đúng **groupId + artifactId** của provider.
4. Base URL được lấy sau khi runner đã sẵn sàng trong test lifecycle.
5. RestClient gọi HTTP thật tới stub, sau đó deserialize JSON thật.

Các import, API và classifier conventions cần phù hợp với phiên bản Spring Cloud Contract và Spring Boot cụ thể của dự án. RestClient là API của Spring Framework 6.1+, không dùng nguyên xi trong dự án Spring phiên bản cũ hơn.

## 8. findStubUrl trả gì, và vì sao nên dùng toàn bộ URL?

StubFinder cung cấp cơ chế tìm server theo artifact identity. Ví dụ:

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");

String baseUrl = inventoryUrl.toExternalForm();
int port = inventoryUrl.getPort();
String host = inventoryUrl.getHost();
~~~

Giá trị thực có thể là:

~~~text
baseUrl = http://127.0.0.1:12843
host    = 127.0.0.1
port    = 12843
~~~

**Ưu tiên chuyển toàn bộ URL nếu client nhận base URL.** Tự ghép "http://localhost:" + port giả định protocol là HTTP và host luôn localhost. Trong nhiều test Stub Runner local, giả định đó thường đúng, nhưng nhận nguyên URL làm code ít phụ thuộc cấu hình hơn.

Nếu một client library yêu cầu host và port tách rời, lấy từ URL:

~~~java
URI uri = inventoryUrl.toURI();
String hostName = uri.getHost();
int stubPort = uri.getPort();
~~~

Kiểm tra port là số hợp lệ trước khi truyền cho client. Nếu lookup trả null hoặc không có stub, **fail-fast**; không fallback sang production URL hoặc localhost:8080.

## 9. Lấy cổng qua @StubRunnerPort

Trong môi trường/version Spring Cloud Contract hỗ trợ annotation injection, có thể lấy cổng theo stub identity:

~~~java
@StubRunnerPort("com.acme:inventory-service")
int inventoryPort;
~~~

Hãy dùng import tương ứng với phiên bản SCC của dự án, thường thuộc gói stubrunner.spring. Annotation này hữu ích nếu code chỉ cần số port; nhưng nó không tự cung cấp một client được cấu hình đúng.

### Khi nào ưu tiên StubFinder?

- Test chạy nhiều provider stubs và cần tra cứu URL cụ thể.
- Client nhận base URL.
- Không muốn tự ghép scheme/host/port.
- Cần log URL không nhạy cảm khi debug.

### Khi nào dùng port injection?

- Một integration helper cần port để cài đặt mock server endpoint.
- Bạn đang dùng một API chỉ nhận port.
- Annotation contract và cách resolve identity đã được kiểm tra trong phiên bản framework.

Không nhầm giá trị injected port với server.port của ứng dụng checkout-service hoặc provider thật. Đây là cổng WireMock stub mà Stub Runner chạy.

## 10. Đặt client code sau một abstraction có thể cấu hình

Ứng dụng production cần gọi inventory-service thật, còn consumer contract test cần gọi stub. Một thiết kế tốt là tập trung base URL vào cấu hình:

~~~java
public final class InventoryHttpClient {
    private final RestClient restClient;

    public InventoryHttpClient(String baseUrl) {
        this.restClient = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockResponse getStock(String sku) {
        return restClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .body(StockResponse.class);
    }
}
~~~

Khi chạy production, inject URL từ service discovery hoặc configuration. Khi chạy contract test, truyền URL do StubFinder tìm được:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);
InventoryHttpClient client =
    new InventoryHttpClient(url.toExternalForm());

StockResponse stock = client.getStock("SKU-123");
assertEquals(7, stock.available());
~~~

Code HTTP thực được tái sử dụng, không tạo một client giả chỉ trả DTO hard-code. Nếu test chỉ tự tạo new StockResponse("SKU-123", 7), nó không kiểm tra mapping JSON, HTTP path, header, URI encoding hay xử lý status.

Ở mức hệ thống, có thể đăng ký InventoryHttpClient thành Spring bean qua configuration properties; tuy nhiên cần chú ý thời điểm context khởi tạo khi định truyền URL của stub động, được phân tích ở phần sau.

## 11. Nối WebClient tới URL động

WebClient là client reactive của Spring WebFlux. Nó cũng chấp nhận base URL:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);

WebClient webClient = WebClient.builder()
    .baseUrl(url.toExternalForm())
    .build();

Mono<StockResponse> stockMono = webClient.get()
    .uri("/api/stocks/{sku}", "SKU-123")
    .retrieve()
    .bodyToMono(StockResponse.class);
~~~

Trong reactive test, dùng StepVerifier nếu dự án có reactor-test:

~~~java
StepVerifier.create(stockMono)
    .assertNext(stock -> {
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
    })
    .verifyComplete();
~~~

Không dùng block() trong reactive application path chỉ để làm test đơn giản. Nếu dùng block() ở ranh giới test non-reactive, phải hiểu timeout và lifecycle; với code reactive, StepVerifier diễn đạt rõ behavior hơn.

Đối với WebClient đang được Spring quản lý, tránh tạo một client test mới có filter, codec hoặc authentication khác production đến mức bỏ sót lỗi quan trọng. Tốt hơn là tái sử dụng builder/configuration tương tự production nhưng thay thế đúng base URL.

## 12. Nối RestTemplate và RestClient theo cách nhất quán

RestTemplate cũ vẫn có thể gọi stub:

~~~java
URL stubUrl = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(stubUrl);

RestTemplate template = new RestTemplate();
String endpoint = stubUrl.toExternalForm() +
    "/api/stocks/SKU-123";

StockResponse stock =
    template.getForObject(endpoint, StockResponse.class);

assertNotNull(stock);
~~~

Nếu RestTemplate trong ứng dụng có interceptors, error handlers, custom serializers hoặc timeouts, test cũng nên dùng những cấu hình đó. Chỉ thay đổi nơi gửi request; không thay mọi hành vi HTTP client bằng một instance không tương đương.

Với RestClient, có thể sử dụng RestClient.Builder bean đã cấu hình bởi Spring Boot, sau đó gọi baseUrl(dynamicUrl) cho client test. Lưu ý RestClient.Builder có thể bị mutate; khi dùng chung giữa nhiều clients, ưu tiên clone hoặc tạo builder riêng để tránh base URL của provider này tràn sang provider khác.

## 13. Dùng OpenFeign: URL phải đúng lúc bean khởi tạo

Một Feign client thường được khai báo:

~~~java
@FeignClient(
    name = "inventory-service",
    url = "${inventory.base-url}"
)
public interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockResponse getStock(@PathVariable("sku") String sku);
}
~~~

Trong ví dụ, placeholder tương đương Spring property inventory.base-url. Điểm cần chú ý là Feign bean thường được tạo khi ApplicationContext khởi động. Nếu property lúc đó đang là http://localhost:8080 và Stub Runner chỉ khởi động rồi công bố port động sau đó, việc đặt property muộn trong @BeforeEach **không bảo đảm Feign bean tự đổi endpoint**.

Có ba hướng tiếp cận:

1. Sử dụng cơ chế tích hợp Stub Runner/Spring property injection được hỗ trợ trong đúng phiên bản framework, để URL/port có sẵn khi bean được tạo.
2. Tạo Feign client bằng builder trong test sau khi đã lấy URL từ StubFinder, đồng thời giữ decoder/encoder/error handling giống production.
3. Thiết kế ứng dụng với một abstraction có thể cấu hình ở test scope để dùng URL stub runtime mà không sửa global system properties.

Không tự suy rằng mọi property key có dạng stubrunner.runningstubs.* đều tồn tại trong mọi phiên bản và startup mode. Nếu dùng properties do Stub Runner xuất bản, xác nhận tên key/độ ưu tiên và thời điểm chúng có mặt bằng hướng dẫn của phiên bản dự án.

## 14. Bẫy lifecycle của @DynamicPropertySource

Spring TestContext cho phép:

~~~java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("inventory.base-url", () -> "...runtime URL...");
}
~~~

Điều này hữu ích khi runtime URL đã có thể lấy được **trước khi Spring context cần property**, ví dụ một Testcontainers server được khởi động bằng static container trong test class. Nhưng trong ví dụ Stub Runner chạy **bên trong chính Spring ApplicationContext**, StubFinder là bean của context đó.

Không thể giả định một phương thức @DynamicPropertySource static có thể:

- @Autowired StubFinder vào instance test vốn chưa được tạo;
- Dùng bean của context đang được xây dựng để cấp URL cần trước khi context được xây dựng;
- Đặt System.setProperty sau khi một Feign bean đã khởi tạo rồi buộc bean đó tự cập nhật.

### Sai lầm điển hình

~~~text
Context cần inventory.base-url
      |
      v
DynamicPropertySource muốn gọi StubFinder bean
      |
      v
StubFinder lại chỉ có sau khi context tạo xong
      |
      v
Vòng phụ thuộc thời điểm khởi tạo
~~~

**Giải pháp an toàn cho bài thực hành:** lấy URL trong test method hoặc giai đoạn đã bảo đảm runner sẵn sàng, rồi truyền nó tới HTTP client/adapter cần kiểm thử. Với application integration sâu hơn, dùng cơ chế property export/lifecycle integration mà phiên bản SCC hỗ trợ hoặc khởi tạo stub runner ngoài context trước khi tạo ứng dụng.

Không chọn @DynamicPropertySource chỉ vì thấy nó phù hợp với Testcontainers; điều kiện startup của Stub Runner và container tĩnh không giống nhau.

## 15. Mở nhiều provider stubs đồng thời

Checkout-service có thể gọi inventory-service và pricing-service:

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.acme:inventory-service:1.4.2:stubs",
        "com.acme:pricing-service:2.1.0:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

Lấy từng URL theo danh tính:

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");
URL pricingUrl =
    stubFinder.findStubUrl("com.acme", "pricing-service");

assertNotNull(inventoryUrl);
assertNotNull(pricingUrl);

InventoryHttpClient inventory =
    new InventoryHttpClient(inventoryUrl.toExternalForm());
PricingHttpClient pricing =
    new PricingHttpClient(pricingUrl.toExternalForm());
~~~

Hai URL có thể khác port và có thể thay đổi qua lần chạy:

~~~text
inventory-service -> http://127.0.0.1:12716
pricing-service   -> http://127.0.0.1:12783
~~~

Không dựa vào vị trí phần tử đầu/giữa trong ids để suy ra port. Không dùng một biến chung STUB_PORT cho cả hai providers. Nếu hai artifact dùng cùng artifactId nhưng khác groupId, luôn lookup bằng đủ groupId + artifactId để giảm nhập nhằng.

## 16. Thế nào là "đúng stub" khi tên service và artifact khác nhau?

Một tổ chức có thể có:

~~~text
Spring service name: inventory-api
Maven coordinates:   com.acme.platform:inventory-provider:1.4.2:stubs
Feign client name:   inventory-gateway
Docker service:      inventory
~~~

Đây không nhất thiết là lỗi. Nhưng StubFinder lookup dùng danh tính artifact mà runner quản lý; không thể lấy tên Feign, Docker hostname hoặc tên Kubernetes service rồi mặc định ánh xạ được tới cùng stub.

Ví dụ:

~~~java
URL url = stubFinder.findStubUrl(
    "com.acme.platform", "inventory-provider"
);
~~~

Nếu lookup theo inventory-api trong khi artifactId là inventory-provider, kết quả có thể không tìm thấy.

### Quy ước hữu ích

Ghi rõ mapping trong tài liệu/test configuration:

| Vai trò | Ví dụ |
| --- | --- |
| Logical downstream | Inventory |
| Stub groupId | com.acme.platform |
| Stub artifactId | inventory-provider |
| Stub version | 1.4.2 |
| Production service discovery | inventory-api |
| Client property | inventory.base-url |

Các giá trị này có thể được lưu tập trung trong cấu hình test, nhưng không đổi danh tính artifact của provider trong quá trình lookup.

## 17. Port discovery và version resolution là hai bước riêng

Một lỗi tinh vi là test tra đúng host/port của inventory stub nhưng dùng **sai phiên bản contract**. Ví dụ:

~~~text
Artifact yêu cầu: com.acme:inventory-service:1.4.2:stubs
Artifact đã resolve: com.acme:inventory-service:1.4.2:stubs
Server runtime:    http://127.0.0.1:12716
~~~

Port discovery trả lời câu hỏi server nào đang chạy. Artifact resolution trả lời câu hỏi nội dung stub thuộc version nào. Phải kiểm soát **cả hai**, không chỉ một.

| Kiểm tra | Mục tiêu |
| --- | --- |
| groupId + artifactId | Đúng provider sở hữu API |
| version + classifier | Đúng gói contract/stub |
| Stub Runner startup | Server được tạo thành công |
| StubFinder lookup | URL runtime đúng với artifact identity |
| HTTP request/response | Mapping thực sự hỗ trợ interaction |
| Consumer behavior assertion | Code consumer đọc và xử lý kết quả đúng |

Không dùng cổng đang chạy như một dấu hiệu rằng stub version phù hợp. Hai versions khác nhau có thể chứa response giống nhau cho một request, và một test đơn lẻ chưa chắc phát hiện contract đã lỗi thời.

## 18. Kiểm tra URL không đồng nghĩa mapping đúng

Một server có thể đang lắng nghe ở cổng động nhưng không có mapping cho request mà client gửi. Ví dụ:

~~~text
Stub URL: http://127.0.0.1:12716
Mapping:  GET /api/stocks/SKU-123
Client:   GET /api/stock/SKU-123
~~~

Port discovery thành công, nhưng client nhận HTTP 404 vì đường dẫn khác nhau. Nguyên nhân là **request không khớp contract**, không phải cổng sai.

Tương tự, các khác biệt có thể làm mapping không match:

- HTTP method GET thay vì POST;
- URI path có hoặc không có prefix /api;
- Query parameter thiếu hoặc khác tên;
- Header Accept, Content-Type hoặc Authorization không khớp quy tắc;
- Body JSON không có field/matcher yêu cầu;
- Trailing slash, URL encoding hoặc chữ hoa/chữ thường không thống nhất;
- Stub artifact có contract của version khác.

### Phân tầng chẩn đoán

~~~text
StubFinder có tìm thấy URL?
  |
  +-- Không --> Kiểm tra artifact coordinates, mode, version, repository.
  |
  +-- Có --> HTTP client có kết nối TCP tới URL đó?
                 |
                 +-- Không --> Kiểm tra host, port, lifecycle, client config.
                 |
                 +-- Có --> Request có khớp WireMock mapping?
                                |
                                +-- Không --> Kiểm tra method/path/header/body.
                                |
                                +-- Có --> Consumer assertion đúng semantics?
                                               |
                                               +-- Không --> Sửa client/parser/logic.
                                               +-- Có --> Test đạt.
~~~

Thứ tự trên ngăn việc lãng phí thời gian đổi port khi request bị lỗi do path hoặc JSON matcher.

## 19. Không nối base URL bằng chuỗi thiếu kiểm soát

Giả sử StubFinder trả:

~~~text
http://127.0.0.1:12716
~~~

Và service endpoint là:

~~~text
/api/stocks/SKU-123
~~~

Nếu code ghép URL tùy tiện:

~~~java
String endpoint =
    stubUrl.toExternalForm() + "api/stocks/SKU-123";
~~~

kết quả có thể thành địa chỉ không hợp lệ vì thiếu dấu slash:

~~~text
http://127.0.0.1:12716api/stocks/SKU-123
~~~

Ưu tiên để client giải quyết đường dẫn:

~~~java
RestClient client = RestClient.create(
    stubUrl.toExternalForm()
);

StockResponse body = client.get()
    .uri("/api/stocks/{sku}", "SKU-123")
    .retrieve()
    .body(StockResponse.class);
~~~

Nếu provider thật dùng context path, cần mô hình đúng base URL và resource path. Ví dụ Stub Runner trả host/port nhưng application production base path là /inventory, việc mất prefix có thể khiến test không giống production. Quy định rõ phần nào thuộc base URL và phần nào thuộc endpoint, tránh nối lặp /api hoặc /inventory.

### URI template thay vì chèn chuỗi trực tiếp

Với sku có dấu cách hoặc ký tự đặc biệt, dùng URI template để client xử lý encoding theo cấu hình. Không nối raw user-supplied value vào đường dẫn rồi tin rằng stub mapping vẫn nhận đúng.

## 20. Tạo test thất bại rõ ràng nếu không tìm thấy stub

Một anti-pattern:

~~~java
URL stubUrl = stubFinder.findStubUrl("com.acme", "inventory-service");
String url = stubUrl == null
    ? "http://localhost:8080"
    : stubUrl.toExternalForm();
~~~

Đoạn này rất nguy hiểm. Nếu runner không tìm thấy stub, test có thể gọi service thật hoặc một process ngẫu nhiên đang chiếm cổng 8080. Trên CI, nó tạo kết quả không tái tạo được và che lỗi dependency.

Nên fail-fast:

~~~java
private static URL requireStubUrl(
        StubFinder finder,
        String groupId,
        String artifactId) {

    URL url = finder.findStubUrl(groupId, artifactId);
    if (url == null) {
        throw new IllegalStateException(
            "Stub not running: " + groupId + ":" + artifactId
        );
    }
    return url;
}
~~~

Sau đó:

~~~java
URL inventoryUrl = requireStubUrl(
    stubFinder,
    "com.acme",
    "inventory-service"
);
~~~

Nếu StubFinder implementation/version ném exception thay vì trả null, để exception đó hiển thị kèm identity cũng là fail-fast. Không bắt mọi exception rồi chuyển thành URL mặc định.

## 21. Phân biệt ứng dụng consumer, provider và stub server

Trong bài test checkout:

~~~text
Consumer dưới test:  checkout-service
Provider thật:      inventory-service
Provider stub:      inventory-service mappings chạy trên WireMock
Runner:             Stub Runner khởi động và tìm server
~~~

Consumer service có thể chạy Spring Boot trên port do test cấp hoặc không khởi chạy HTTP server nếu chỉ kiểm thử client bean. Provider thật không cần chạy.

### Sai lầm với server.port

Trong @SpringBootTest(webEnvironment = RANDOM_PORT), Spring Boot khởi chạy **ứng dụng consumer** tại một random port. Cổng này có thể lấy bằng @LocalServerPort nhưng **không phải cổng của provider stub**.

~~~text
checkout-service test app port:  49652
inventory-service stub port:    12716
~~~

Đọc @LocalServerPort rồi cấu hình outbound inventory client bằng giá trị đó sẽ khiến consumer gửi request về chính mình, không tới stub.

### Quy tắc

| Giá trị | Cấp bởi | Dùng cho |
| --- | --- | --- |
| @LocalServerPort | Spring Boot embedded server của test app | Gửi request vào ứng dụng đang được kiểm thử |
| StubFinder URL | Spring Cloud Contract Stub Runner | Gửi request đến provider stub |
| Production inventory.base-url | Configuration/service discovery của môi trường thật | Gọi provider thật |

Những địa chỉ này không thể dùng thay thế nhau.

## 22. Thời điểm đọc stub port trong test lifecycle

Spring Boot test lifecycle đơn giản:

~~~text
Load test metadata
     |
     v
Build Spring TestContext
     |
     v
Start/configure Stub Runner and its managed stubs
     |
     v
Inject StubFinder/port vào test instance
     |
     v
Run @BeforeEach / @Test
     |
     v
Dispose/reuse context theo test framework
~~~

Đường thời gian minh họa **thứ tự mà test nên dựa vào**, không phải mô tả chính xác từng internal callback của tất cả phiên bản Stub Runner. Việc URL đã khả dụng ở thời điểm nào phụ thuộc integration mode.

Với @AutoConfigureStubRunner, lấy URL trong @Test hoặc @BeforeEach sau khi test instance được inject là chiến lược trực tiếp, dễ hiểu. Tránh:

~~~java
static final int INVENTORY_STUB_PORT = 8090;
~~~

và tránh:

~~~java
static final String INVENTORY_BASE_URL =
    System.getenv("INVENTORY_BASE_URL");
~~~

nếu mục tiêu của test là dùng server tự tạo bởi Stub Runner. Giá trị môi trường có thể dùng để **chọn nguồn artifact**, nhưng endpoint của stub động phải đến từ runner runtime.

### Tách test discovery và test client

Nếu cần tái sử dụng:

~~~java
@BeforeEach
void setUp() {
    URL stubUrl = requireStubUrl(
        stubFinder, "com.acme", "inventory-service"
    );
    inventoryClient = new InventoryHttpClient(
        stubUrl.toExternalForm()
    );
}
~~~

Với test chạy song song trong cùng class, không nên ghi một mutable field inventoryClient dùng chung nếu JUnit test instance lifecycle là PER_CLASS hoặc code có state không thread-safe. Có thể tạo client cục bộ trong mỗi test hoặc dùng immutable bean/factory phù hợp.

## 23. Tổ chức test khi ứng dụng dùng nhiều downstream clients

Giả sử checkout có logic:

~~~text
CheckoutService.placeOrder()
    |
    +--> InventoryClient.reserve()
    |
    +--> PricingClient.calculate()
    |
    +--> PaymentClient.authorize()
~~~

Khi chỉ muốn kiểm tra boundary inventory, có thể kiểm thử InventoryClient trực tiếp với inventory stub. Khi muốn kiểm tra orchestration của checkout, cần quyết định các downstream khác được xử lý như thế nào:

- Chạy nhiều stubs độc lập qua Stub Runner;
- Fake/mock những dependency không liên quan trong unit test;
- Dùng integration environment cho luồng xuyên service thật.

Không đặt tất cả clients trỏ tới cùng một stub URL chỉ vì muốn giảm cấu hình. Một server có thể tình cờ có mapping của nhiều dịch vụ trong một test, nhưng điều đó làm sai ownership và khiến test bỏ sót lỗi routing.

### Một cấu hình minh họa

~~~text
inventory.base-url = <URL từ StubFinder inventory>
pricing.base-url   = <URL từ StubFinder pricing>
payment.base-url   = <URL từ StubFinder payment>
~~~

Mỗi client cần một base URL tách biệt; nếu application dùng cùng RestClient.Builder, tạo client instances có baseUrl riêng và không ghi đè builder chung một cách không kiểm soát.

## 24. Tương tác stub và dữ liệu trạng thái

Stub Runner thường khởi chạy mappings WireMock được đóng gói từ Spring Cloud Contract. Ví dụ mapping:

~~~text
GET /api/stocks/SKU-123
    -> 200 {"sku":"SKU-123","available":7}
~~~

Nó **không mặc nhiên chạy business logic thật**, truy vấn database provider hoặc duy trì tồn kho giữa các request. Vì thế, một call POST reserve không tự làm GET stock giảm từ 7 xuống 5, trừ khi mappings/stateful behavior được xây dựng có chủ đích.

Nếu bạn cần kiểm thử consistency của dữ liệu/transactions giữa nhiều thao tác, integration test với implementation thật hoặc một stub có state machine rõ ràng có thể thích hợp hơn. Contract stub chủ yếu bảo vệ interaction shape/status/headers/body mà consumer cần.

### Ví dụ kỳ vọng sai

~~~text
1. GET stock -> available 7
2. POST reserve quantity 2 -> 201
3. GET stock -> kỳ vọng available 5
~~~

Nếu stub artifact chỉ có mappings tĩnh, bước 3 vẫn có thể trả 7. Đây không phải lỗi discovery port; đó là giới hạn behavior của stub. Không sửa client URL để cố làm test pass. Hãy xác định test mục tiêu là HTTP contract hay luồng business stateful.

## 25. Tính ổn định khi chạy song song và context caching

Stub Runner giúp giảm xung đột cổng, nhưng nhiều test vẫn có thể chia sẻ một Spring TestContext hoặc WireMock server nếu framework tái sử dụng context. Hãy phân biệt:

- **Port allocation:** mỗi server được chọn cổng để lắng nghe.
- **Stub mapping isolation:** mapping của các tests có bị reset/ghi đè không.
- **Scenario state:** WireMock stateful scenarios có ảnh hưởng test khác không.
- **Application bean state:** client mutable config có bị thay đổi giữa các tests không.
- **Artifact cache:** test đang dùng đúng version stub mong muốn không.

Nếu test thêm mapping ở runtime, dùng kỹ thuật reset phù hợp sau test hoặc tạo test context riêng. Không dùng cổng động như một lý do bỏ qua vấn đề shared state.

### Đừng đặt System.setProperty giữa các test

~~~java
System.setProperty(
    "inventory.base-url",
    inventoryUrl.toExternalForm()
);
~~~

Việc sửa system property toàn cục trong một test có thể gây race với test khác chạy cùng JVM và có thể quá muộn đối với bean đã khởi tạo. Ưu tiên truyền URL qua constructor/configuration scoped đúng test hoặc cơ chế của Spring TestContext phù hợp.

## 26. CI đa job: giữ version và endpoint tách biệt

Trong CI:

~~~text
Job A:
  checkout consumer version: build-A
  inventory stub artifact:  1.4.2
  runner port:              12716

Job B:
  checkout consumer version: build-B
  inventory stub artifact:  1.4.2
  runner port:              12804
~~~

Đây là trạng thái hoàn toàn hợp lệ. Hai jobs có thể kiểm thử cùng một contract artifact, nhưng mỗi job có port riêng. Không publish port runtime vào metadata lâu dài của hợp đồng, không dùng port này như version, cũng không hard-code nó vào source control.

### Ví dụ quy trình consumer CI

1. Chọn JDK, Maven/Gradle và Spring Cloud Contract versions phù hợp.
2. Resolve stub artifact của provider theo version đã chọn.
3. Khởi chạy consumer test suite với @AutoConfigureStubRunner.
4. Lấy URL runtime cho từng provider stub bằng StubFinder.
5. Cấp URL cho HTTP client thực và chạy assertions.
6. Thu test reports; kết thúc runner theo lifecycle của test framework.
7. Bảo đảm build fail nếu thiếu artifact hoặc có request mismatch.

### Không nhầm version pin với dynamic port

**Stub version nên xác định và có thể truy vết; stub port nên được phát hiện động.** Cố định version không đòi cố định port. Ngược lại, đặt port 8090 không khiến dependency resolution chọn đúng version.

## 27. Chạy provider stubs từ REMOTE repository

Khi provider và consumer thuộc repo khác nhau, CI có thể dùng REMOTE mode để tải stub artifact đã publish:

~~~java
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

Ngoài ids và mode, cần cấu hình repository root, authentication và repository resolver phù hợp với môi trường và phiên bản plugin. **Không ghi token/password vào source code test hoặc log**.

Phân biệt:

~~~text
Remote repository:
  https://artifacts.example.test/repository/contracts
  (dùng để tải stub JAR)

Runtime Stub Runner server:
  http://127.0.0.1:12716
  (HTTP endpoint để client test gọi)
~~~

Consumer client không gọi remote Maven repository như API provider. Repository URL là nơi lấy artifact; runtime URL là nơi mock HTTP provider.

Nếu CI không thể tải stub artifact, lỗi xảy ra ở resolution/startup trước khi HTTP request. Đừng tìm cách sửa endpoint path khi root cause là credentials hoặc version không tồn tại.

## 28. Stub Runner và Pact mock server có giống nhau không?

Cả Spring Cloud Contract Stub Runner và Pact consumer mock server đều cho phép kiểm thử consumer với HTTP endpoint giả, nhưng cách tạo/đối chiếu hợp đồng khác nhau:

| Đặc điểm | Spring Cloud Contract Stub Runner | Pact consumer mock server |
| --- | --- | --- |
| Nguồn interaction | Stub mappings sinh từ SCC contracts | Pact interactions định nghĩa trong consumer test |
| Cách chạy | Runner khởi chạy stub artifact của provider | Pact framework khởi chạy mock server cho interaction test |
| Runtime endpoint | Lấy URL qua StubFinder/runner API | Lấy URL/port qua Pact mock server API/extension |
| Artifact version | Provider stub artifact version | Consumer version khi publish pact |
| Bằng chứng provider thực | SCC-generated provider tests | Pact provider verification |
| Broker/deployment gate | Không mặc định là Pact Broker | Có thể dùng Pact Broker + can-i-deploy |

Đừng dùng @StubRunnerPort để tìm port của Pact mock server. Đừng dùng API Pact MockServer để truy vấn stub artifact do Stub Runner tạo. Hai loại server có thể cùng dựa trên ý tưởng dynamic port nhưng lifecycle và discovery API khác nhau.

Trong cả hai trường hợp, **client phải dùng endpoint mà framework thực sự cung cấp**, không cố định localhost:8080.

## 29. Địa chỉ stub khi chạy qua Docker và CI containers

Trong JVM test chạy trực tiếp trên CI runner, stub server thường nằm cùng môi trường với test và URL mà StubFinder trả về có thể kết nối ngay. Nhưng khi test code chạy trong một container còn Stub Runner chạy ở container hoặc host khác, ý nghĩa của localhost thay đổi:

~~~text
Container A: checkout integration test
   localhost -> container A

Container B: Stub Runner / WireMock
   localhost -> container B
~~~

Nếu lấy URL http://127.0.0.1:12716 từ container B rồi đưa nguyên URL đó cho client trong container A, client có thể gọi nhầm chính container A.

Cách xử lý:

1. Chạy test JVM và Stub Runner trong **cùng container/network namespace** để URL loopback có cùng nghĩa.
2. Chạy stub như service/container có hostname trên cùng Docker network và cung cấp cho client địa chỉ có thể truy cập.
3. Dùng cơ chế port publishing/forwarding thích hợp khi Stub Runner và consumer test ở hai môi trường, sau đó cấp đúng URL runtime cho client.

**Cổng động bên trong container không đồng nghĩa cổng được publish trên host.** Nếu test ở ngoài container, cần host và published port hợp lệ, không chỉ container-internal port.

Tình huống này thường không phát sinh khi @AutoConfigureStubRunner khởi động stub cùng JVM test; nhưng đặc biệt quan trọng nếu CI chia runner và test thành hai container.

## 30. Xác minh client thực sự gọi stub thay vì provider thật

Một test dùng URL đúng nên có bằng chứng ở nhiều lớp:

- StubFinder lookup trả đúng provider artifact identity.
- HTTP request đi qua adapter/client production.
- Response khớp một interaction đã phát hành trong stub artifact.
- Không tồn tại fallback âm thầm sang production host.

~~~java
@Test
void checkoutReadsInventoryStub() {
    URL url = stubFinder.findStubUrl(
        "com.acme", "inventory-service"
    );
    assertNotNull(url, "Missing inventory stub URL");

    InventoryHttpClient client =
        new InventoryHttpClient(url.toExternalForm());

    StockResponse result = client.getStock("SKU-123");

    assertNotNull(result);
    assertEquals("SKU-123", result.sku());
    assertEquals(7, result.available());
}
~~~

Fixture SKU-123/available=7 không phải bằng chứng tuyệt đối rằng không có server khác trả cùng payload. Bằng chứng mạnh hơn đến từ việc client được cấu hình trực tiếp bằng URL của StubFinder, cùng test environment cô lập mạng thật.

Nếu artifact thiếu, test phải fail ở resolution/discovery, không tự tìm endpoint khác. Nếu request không match, test phải thể hiện lỗi HTTP thay vì tạo DTO giả trả sẵn. Test chỉ dùng new StockResponse(...) không bảo vệ được HTTP client, JSON decoder hay URL wiring.

## 31. Nhiều interaction trên cùng một URL runtime

Một provider stub artifact có thể chứa nhiều HTTP mappings:

~~~text
GET /api/stocks/SKU-123      -> 200 {"sku":"SKU-123","available":7}
GET /api/stocks/SKU-MISSING  -> 404 {"code":"STOCK_NOT_FOUND"}
POST /api/reservations       -> 201 hoặc 409 theo request
~~~

**Không cần một port riêng cho từng interaction** của cùng một provider. Các request được phân biệt bằng method, path, headers và body. Ví dụ:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);

InventoryHttpClient client =
    new InventoryHttpClient(url.toExternalForm());

StockResponse existing = client.getStock("SKU-123");
assertEquals(7, existing.available());

assertThrows(
    HttpClientErrorException.NotFound.class,
    () -> client.getStock("SKU-MISSING")
);
~~~

Exception cụ thể phụ thuộc InventoryHttpClient: nếu ứng dụng chuyển HTTP 404 thành domain exception, assertion phải kiểm tra loại domain exception đó. Không thay error handling production để phù hợp ví dụ test.

Nếu stub mapping tĩnh, gọi POST reserve không tự thay đổi kết quả GET stock. Các trường hợp cần stateful business behavior phải được kiểm thử đúng tầng, không đòi Stub Runner mô phỏng mọi trạng thái của provider.

## 32. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy artifact | Sai groupId/artifactId/version/classifier | Xác nhận tọa độ artifact và nơi publish. |
| LOCAL mode báo thiếu stub | Local Maven repository chưa có stub JAR | Provider install/publish hoặc chuyển REMOTE đúng cách. |
| REMOTE mode tải thất bại | Repository root, token hoặc kết nối sai | Kiểm tra resolution và secret environment. |
| StubFinder trả null/không resolve | Lookup artifactId khác runner ids | Đối chiếu groupId + artifactId. |
| Connection refused | Client còn dùng port hard-code hoặc server chưa sẵn sàng | Xem URL an toàn từ StubFinder và test lifecycle. |
| Gọi tới checkout app thay vì inventory stub | Nhầm @LocalServerPort với stub port | Dùng StubFinder/@StubRunnerPort. |
| HTTP 404 dù server mở | Request không khớp mapping, hoặc version sai | Kiểm tra method, path, query, headers, body. |
| Kết quả sai service | Dùng chung base URL giữa inventory/pricing | Tách client/config theo provider identity. |
| Feign vẫn gọi port cũ | Property được thay sau khi bean khởi tạo | Cấu hình trước context hoặc tạo client sau discovery. |
| WebClient request đi nhầm host | Builder dùng chung bị mutate | Tạo builder/client riêng cho từng downstream. |
| CI lúc xanh lúc đỏ | Cổng cố định xung đột hoặc shared state | Dùng dynamic port, isolate state và pin version. |
| Docker container không gọi được localhost | Stub chạy ở namespace khác | Dùng hostname và port mà client có thể truy cập. |
| Test xanh khi artifact thiếu | Fallback sang localhost hoặc provider thật | Xóa fallback, fail-fast. |
| Test xanh nhưng provider deploy lỗi | Stub cũ hoặc provider chưa verify contract | Kiểm tra provider tests và artifact versions. |

### Quy trình debug tối thiểu

1. Ghi lại artifact coordinates mà test yêu cầu.
2. Xác định StubsMode và nguồn artifact.
3. Kiểm tra Stub Runner đã tạo server cho identity đó.
4. Đọc URL chính xác bằng StubFinder.
5. Xác nhận client nhận chính URL đó, không một property khác.
6. Xác nhận request path, method, headers và body.
7. Kiểm tra stub mapping/response với provider contract.
8. Kiểm tra consumer assertion và error handling.
9. Nếu chạy trên CI/container, kiểm tra network namespace, port mapping.
10. Pin artifact version và thử lại trong môi trường sạch khi cần.

Không log toàn bộ environment hoặc system properties. Chỉ in groupId/artifactId, version, mode và URL không chứa credentials.

## 33. Vì sao không tự chọn một cổng ngẫu nhiên trong test?

Đây là hai bài toán khác nhau:

- **Port allocation**: hệ thống chọn một cổng còn trống cho server.
- **Port discovery**: client tìm lại đúng server đó.

Nếu test tự gọi Random().nextInt(...) rồi coi số đó là port, có race condition: cổng đang trống lúc kiểm tra nhưng có thể bị tiến trình khác chiếm trước khi server bind. Với nhiều HTTP servers, hỗ trợ port=0 có thể giúp hệ điều hành cấp cổng; nhưng client vẫn phải lấy cổng **thực tế sau khi bind**.

Stub Runner giải quyết lifecycle và cung cấp discovery API. Thay vì tự chọn số cổng, hãy lấy URL của server đã khởi động. Không đọc server.port từ application.properties của checkout rồi giả định đó là port Stub Runner.

## 34. Bài tập: hai provider với hai cổng động

Checkout-service cần:

~~~text
inventory-service: GET /api/stocks/SKU-123 -> available=7
pricing-service:   GET /api/prices/SKU-123 -> amount=125000
~~~

Stub artifacts đã có trong local Maven repository:

~~~text
com.acme:inventory-service:1.4.2:stubs
com.acme:pricing-service:2.1.0:stubs
~~~

### Nhiệm vụ A — khởi động cả hai stubs

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.acme:inventory-service:1.4.2:stubs",
        "com.acme:pricing-service:2.1.0:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

Giả sử runtime cho hai URL:

~~~text
inventory -> http://127.0.0.1:13027
pricing   -> http://127.0.0.1:13091
~~~

### Nhiệm vụ B — lấy đúng URL

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");
URL pricingUrl =
    stubFinder.findStubUrl("com.acme", "pricing-service");

assertNotNull(inventoryUrl);
assertNotNull(pricingUrl);
~~~

### Nhiệm vụ C — tìm lỗi trong code

~~~java
InventoryHttpClient inventory =
    new InventoryHttpClient(pricingUrl.toExternalForm());

PricingHttpClient pricing =
    new PricingHttpClient(inventoryUrl.toExternalForm());
~~~

**Lỗi:** URL bị đảo; cả hai cổng đều có thể mở nhưng request đi tới provider stub sai. Kết quả thường là 404 do không có mapping, nhưng không nên dựa duy nhất vào status code để phát hiện nhầm identity.

### Nhiệm vụ D — sửa

~~~java
InventoryHttpClient inventory =
    new InventoryHttpClient(inventoryUrl.toExternalForm());

PricingHttpClient pricing =
    new PricingHttpClient(pricingUrl.toExternalForm());
~~~

### Nhiệm vụ E — xử lý version

Hôm sau local Maven repository có inventory stub 1.5.0, nhưng pipeline cần kiểm thử với 1.4.2. Vì sao khai báo version cụ thể vẫn chọn 1.4.2 dù runtime port khác nhau? Nếu đã dùng wildcard +, dependency resolution có thể lấy bản khác; test không còn cùng input artifact hôm trước.

### Nhiệm vụ F — xử lý Docker

JUnit chạy trong container checkout-test, Stub Runner chạy trong container runner. Vì sao URL 127.0.0.1:13027 từ runner không dùng nguyên được trong checkout-test? Hãy đề xuất cách dùng cùng network hostname, published port hoặc colocate test với runner.

### Câu hỏi tự kiểm tra

1. ArtifactId và runtime port có cùng vai trò không?
2. StubFinder dùng để tìm provider thật hay provider stub?
3. @LocalServerPort của checkout có phải @StubRunnerPort của inventory không?
4. Vì sao không fallback sang localhost:8080 khi lookup thất bại?
5. Chuyển Stub Runner từ LOCAL sang REMOTE có đổi URL client thành remote repository URL không?
6. Với Feign bean đã tạo, đặt System.setProperty sau đó có bảo đảm cập nhật endpoint không?
7. Vì sao pin stub version không mâu thuẫn với việc dùng dynamic port?
8. Có thể dùng một StubFinder URL cho cả inventory và pricing không?

**Đáp án:** (1) Không; một bên là danh tính artifact, một bên là địa chỉ server. (2) Provider stub. (3) Không. (4) Có nguy cơ gọi nhầm service thật/process khác. (5) Không, REMOTE mô tả nguồn tải artifact. (6) Không. (7) Version bảo đảm contract input, port phục vụ runtime networking. (8) Không trong mô hình stub riêng theo provider; mỗi client lấy URL của đúng artifact.

## 35. Checklist trước khi merge consumer contract test

- [ ] Stub ID đúng groupId, artifactId, version và classifier.
- [ ] StubsMode CLASSPATH/LOCAL/REMOTE phù hợp với môi trường.
- [ ] CI tìm được stub artifact version đã khai báo.
- [ ] Không phụ thuộc wildcard version ngoài chủ ý.
- [ ] Stub Runner khởi động theo test lifecycle hợp lệ.
- [ ] Không hard-code cổng của provider stub.
- [ ] Dùng StubFinder hoặc cơ chế port injection của framework.
- [ ] Lookup đủ provider identity khi có nhiều stub.
- [ ] Client nhận đúng URL runtime, không phải repository URL.
- [ ] Không dùng @LocalServerPort của consumer làm stub port.
- [ ] Không fallback sang provider thật nếu lookup lỗi.
- [ ] RestClient/WebClient/RestTemplate giữ cấu hình cần thiết và thay base URL đúng chỗ.
- [ ] Với Feign, URL có sẵn tại thời điểm tạo bean/client.
- [ ] Không dùng @DynamicPropertySource để truy cập bean của context chưa khởi tạo.
- [ ] Với Docker, stub URL có thể truy cập từ network namespace của client.
- [ ] Nhiều provider không dùng chung một base URL mutable.
- [ ] Method/path/query/headers/body khớp stub mappings.
- [ ] Test kiểm tra thành công và lỗi mà consumer phụ thuộc.
- [ ] Test gọi HTTP client thật, không chỉ dựng DTO bằng tay.
- [ ] Không giả định stub tĩnh duy trì nghiệp vụ stateful.
- [ ] Fixtures/mappings không rò rỉ state giữa test song song.
- [ ] Không log token hoặc credentials.
- [ ] Provider đã xác minh contract và publish artifact đúng version.
- [ ] CI reports cho biết consumer version và stub artifact version.
- [ ] Test tái tạo được dù runtime port thay đổi.

## 36. Tổng kết

**Cổng của Stub Runner là giá trị runtime, còn artifact identity/version là danh tính và nội dung hợp đồng.** Kết nối client đúng stub cần cả hai: khởi chạy artifact mong muốn và lấy URL thực tế của artifact đó sau khi Stub Runner sẵn sàng.

~~~text
SCC provider contracts
     |
     v
Provider-generated tests + versioned stub JAR
     |
     v
Consumer @AutoConfigureStubRunner(ids, stubsMode)
     |
     v
Runner starts HTTP stub on available port
     |
     v
StubFinder.findStubUrl(groupId, artifactId)
     |
     v
Production HTTP client with dynamic base URL
     |
     v
Consumer behavior assertions
~~~

Ba nguyên tắc cần ghi nhớ:

1. **Không đoán port.** Lấy URL hoặc port thực tế bằng API Stub Runner, không dùng số cố định trong source.
2. **Không nhầm danh tính.** Mỗi provider stub được xác định bằng artifact coordinates; mỗi HTTP client dùng base URL đúng provider.
3. **Không bỏ qua lifecycle.** URL động phải được đưa vào client khi client có thể nhận nó; property đặt muộn không tự sửa Feign/Spring bean đã khởi tạo.

Khi kết hợp artifact version có thể truy vết, port discovery chính xác và HTTP client có thể cấu hình, nhóm Java/Spring có thể chạy contract tests song song trên local/CI, không gọi nhầm provider thật và phát hiện lỗi tích hợp trước khi triển khai.
