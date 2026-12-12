# Quyền tác giả và vị trí lưu hợp đồng là hai quyết định khác nhau

## Mục tiêu bài học

Trong chiến lược **contract testing**, hai câu hỏi thường bị gộp thành một: **ai viết và quyết định nội dung hợp đồng?** và **hợp đồng được lưu ở đâu?** Sau bài này, bạn có thể:

- Phân biệt **quyền tác giả**, **quyền phê duyệt**, **quyền quản lý nơi lưu trữ** và **trách nhiệm xác minh hợp đồng**.
- Thiết kế các phương án tổ chức hợp đồng trong repository của consumer, repository của provider, repository hợp đồng riêng hoặc Pact Broker mà không nhầm nơi lưu với nguồn yêu cầu.
- Giải thích vai trò của **Pact/Pact Broker** và **Spring Cloud Contract** trong Java/Spring, kể cả khi hợp đồng được tạo và phân phối ở những nơi khác nhau.
- Đặt quy tắc về phiên bản, provenance (nguồn gốc), CI/CD, quyền truy cập và xử lý thay đổi phá vỡ tích hợp.
- Chọn mô hình phù hợp với số lượng consumer, quyền sở hữu API và cách các nhóm triển khai độc lập.

## 1. Đặt đúng bốn câu hỏi trước khi chọn công cụ

Giả sử có hai dịch vụ Spring Boot:

- **Checkout** là *consumer*: cần gọi HTTP API để lấy giá sản phẩm trước khi chốt đơn.
- **Pricing** là *provider*: cung cấp API lấy giá và chịu trách nhiệm trả về dữ liệu chính xác.

Hai nhóm đồng ý một tương tác:

~~~http
GET /api/v1/prices/sku-42 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "sku-42",
  "priceMinor": 199000,
  "currency": "VND"
}
~~~

Từ một tương tác này, phải tách bốn quyết định:

| Câu hỏi | Quyết định cần ghi rõ | Ví dụ |
| --- | --- | --- |
| **Ai là tác giả?** | Bên nào đưa ra yêu cầu cụ thể và viết/sửa nội dung hợp đồng? | Checkout viết kỳ vọng mình cần từ Pricing |
| **Ai có quyền duyệt?** | Ai xác nhận contract hợp lệ, tránh đòi hỏi không được hỗ trợ hoặc thay đổi phá vỡ? | Checkout duyệt kỳ vọng; Pricing review khả năng đáp ứng |
| **Hợp đồng lưu ở đâu?** | Nơi giữ bản nguồn và nơi công bố bản dùng cho kiểm thử là gì? | Source trong repo Checkout; bản Pact phát hành lên Broker |
| **Ai xác minh và khi nào?** | Build nào chạy tương tác against implementation thật? | CI của Pricing xác minh Pact trên bản provider ứng viên |

**Quyền tác giả** ở đây là *trách nhiệm kỹ thuật xác lập các cam kết cần kiểm thử*, không phải vấn đề bản quyền pháp lý. **Vị trí lưu** là cách đặt, quản lý, tìm kiếm và phân phối hiện vật hợp đồng. Người có quyền merge vào repository cũng không nhất thiết là tác giả của yêu cầu: một nhóm có thể mở pull request, nhóm khác có quyền chấp thuận.

Điểm cần nhớ: *đổi từ repo consumer sang repo provider không tự làm hợp đồng từ consumer-driven thành provider-driven*. Tương tự, publish Pact lên một máy chủ trung tâm không biến Pact Broker thành người thiết kế tương tác.

## 2. Hai trục độc lập: tác giả và nơi lưu

### 2.1. Trục A — Ai quyết định nội dung?

**Consumer-authored / consumer-driven contract**

Consumer mô tả **những tương tác mình thực sự cần dùng**: request nào được gửi, response nào client biết xử lý, error nào client phụ thuộc. Provider xác minh mình đáp ứng được các kỳ vọng đó. Cách này phù hợp khi nhiều consumer sử dụng các phần khác nhau của một API và việc thay đổi provider có thể tác động khác nhau đến từng consumer.

Ví dụ: Checkout chỉ cần `sku`, `priceMinor`, `currency`. Dashboard nội bộ có thể cần thêm `priceListId`. Hai Pact tách biệt phản ánh hai nhu cầu cụ thể. Không bắt consumer phải biết toàn bộ schema hoặc mọi endpoint của Pricing.

**Provider-authored / provider-driven contract**

Provider định nghĩa **giao diện công bố**, các quy tắc yêu cầu/đáp ứng và chủ động phát hành tài liệu hoặc stub. Consumer triển khai theo cam kết này và phản hồi khi gặp khoảng trống. Mô hình phù hợp với API nền tảng, API công khai hoặc API được quản lý tập trung.

Ví dụ: Pricing cam kết schema giá với tiền tệ ISO và các mã lỗi tiêu chuẩn; nhóm Pricing là tác giả của Spring Cloud Contract DSL, dùng các contract đó để kiểm chứng provider và phát hành stub.

**Cùng soạn / shared authorship**

Nhóm consumer có thể đề xuất tương tác qua PR vào repo chung, provider rà soát khả năng thực thi, và một nhóm kiến trúc duyệt chính sách tương thích. Điều quan trọng không phải nhãn “sở hữu chung”, mà là **ai được quyết định cuối cùng đối với từng thay đổi và ai phải chịu trách nhiệm khi hợp đồng không còn phản ánh nhu cầu**.

### 2.2. Trục B — Nguồn hợp đồng ở đâu và được phân phối như thế nào?

Những nơi thường gặp:

1. **Repo consumer:** contract được duy trì cạnh client code/test. Khi client thay đổi kỳ vọng, cùng PR sửa test và hợp đồng.
2. **Repo provider:** contract được duy trì cạnh endpoint/controller. Provider dễ chạy verification trong cùng build.
3. **Repo hợp đồng riêng:** hợp đồng là một dự án có version, quyền review và pipeline riêng. Thích hợp khi nhiều repo cùng chia sẻ bộ quy tắc chuẩn.
4. **Registry/Broker hoặc artifact repository:** nơi công bố bản hợp đồng đã tạo hoặc stub đã đóng gói để các hệ thống khác truy cập theo phiên bản. Ví dụ **Pact Broker** giữ Pact và kết quả xác minh; Maven artifact repository chứa **Spring Cloud Contract stubs**.

Đừng đánh đồng **nơi lưu nguồn có thể chỉnh sửa** với **nơi nhận bản phát hành**. Với Pact, test Java ở consumer thường là nguồn tạo Pact; file Pact JSON được xuất ra là hiện vật; Broker lưu bản phát hành cùng metadata. Với Spring Cloud Contract, DSL có thể nằm trong repo provider hoặc repo riêng, còn stub ZIP/JAR có thể được công bố tới Maven repository.

### 2.3. Ma trận phối hợp

| Tác giả → Nơi lưu nguồn | Repo consumer | Repo provider | Repo hợp đồng riêng |
| --- | --- | --- | --- |
| **Consumer là tác giả** | Tự nhiên với Pact: test và kỳ vọng đi cùng client | Consumer mở PR đóng góp hợp đồng; provider duyệt và xác minh | Consumer gửi PR đến kho chung, theo chính sách review |
| **Provider là tác giả** | Có thể cung cấp bản đặc tả do provider tạo cho consumer dùng; cần tránh bản sao bị lệch | Tự nhiên với Spring Cloud Contract và tài liệu API trong repo provider | Provider duy trì DSL/OpenAPI chung, nhiều repo cùng dùng |
| **Đồng tác giả** | Consumer lưu nguồn, provider review PR hoặc bản publish | Provider lưu nguồn, consumer review thay đổi API | Quy trình review chéo qua cùng một repo |

**Không có ô nào tự động “đúng” hoặc “sai”.** Mỗi ô đòi hỏi cách đồng bộ, cấp quyền và xác minh thích hợp. Bản thân Pact Broker hoặc kho artifact là lớp **phân phối/lưu trữ theo phiên bản**, có thể được thêm vào hầu hết các ô.

~~~mermaid
flowchart TB
    C["Ai viết nội dung và nêu kỳ vọng?"]
    S["Nguồn hợp đồng versioned lưu ở đâu?"]
    V["Ai xác minh bản provider nào?"]
    P["Bản hợp đồng / stub được công bố ở đâu?"]
    C --> V
    S --> V
    V --> P
    P --> U["Consumer và cổng CI/CD chọn đúng phiên bản"]
~~~

Sơ đồ thể hiện các **quyết định liên quan** nhưng không đồng nhất: người viết, vị trí nguồn, người xác minh và nơi phân phối đều cần được chỉ định rõ.

## 3. Ví dụ A: Consumer viết Pact, nhưng bản phát hành nằm ở Pact Broker

### 3.1. Phân công trách nhiệm

Checkout viết một consumer test cho đúng tương tác mà mình cần. Khi test pass với mock server, Pact được tạo và Checkout CI publish Pact cùng **phiên bản Checkout** lên Broker. Pricing CI lấy các Pact liên quan để xác minh implementation thực tế. Broker lưu contract và kết quả xác minh, nhưng **không tự suy ra hợp đồng từ mã nguồn và cũng không tự kiểm tra provider**.

| Thao tác | Bên thực hiện |
| --- | --- |
| Quyết định Checkout cần trường nào | Checkout |
| Viết và sửa Pact consumer test | Checkout |
| Publish Pact kèm consumer version/branch | CI Checkout |
| Lưu bản Pact và lịch sử verification | Pact Broker |
| Tạo fixture và xác minh tương tác trên Pricing | Pricing |
| Publish provider verification result với provider version | CI Pricing |
| Đánh giá có thể deploy trong môi trường đích không | Pipeline triển khai dùng dữ liệu version/deployment tương ứng |

### 3.2. Consumer test Pact trong Java

Ví dụ rút gọn (JUnit 5 và Pact JVM, các import/dependency cần chọn theo phiên bản thư viện của dự án):

~~~java
@ExtendWith(PactConsumerTestExt.class)
class PricingContractTest {

    @Pact(consumer = "checkout", provider = "pricing")
    RequestResponsePact checkoutNeedsPrice(
            PactDslWithProvider builder) {
        return builder
            .given("SKU sku-42 has a VND price")
            .uponReceiving("checkout requests the item price")
            .path("/api/v1/prices/sku-42")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body("""
                {"sku":"sku-42",
                 "priceMinor":199000,
                 "currency":"VND"}
                """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "checkoutNeedsPrice")
    void checkoutCanReadPrice(MockServer mockServer) {
        // Minh họa giao tiếp qua mock server của Pact.
        var http = new RestTemplate();
        var price = http.getForObject(
            mockServer.getUrl() + "/api/v1/prices/sku-42",
            PriceDto.class
        );
        assertNotNull(price);
        assertEquals(199000, price.priceMinor());
        assertEquals("VND", price.currency());
    }
}
~~~

Ở đây `PriceDto` là model của Checkout. Trong dự án thực, nên dùng **PricingClient mà Checkout sử dụng thật** (trỏ base URL sang mock server) để kiểm tra serialization, mapping lỗi và cách client xử lý phản hồi. Ví dụ trên cố ý giữ ngắn nhằm nhấn mạnh đường đi của Pact.

Consumer test chứng minh: khi provider trả response đúng kỳ vọng, Checkout có thể xử lý response đó. Nó **chưa chứng minh** bản Pricing đang chạy đúng: muốn có kết luận đó phải xác minh hợp đồng với provider build thực.

### 3.3. Provider xác minh Pact đã công bố

Một khung kiểm chứng với Spring Boot và Pact JUnit 5:

~~~java
@Provider("pricing")
@PactBroker
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class PricingProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void target(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }

    @State("SKU sku-42 has a VND price")
    void preparePrice() {
        // Chuẩn bị fixture sku-42, giá 199000 VND trong
        // datastore dành riêng cho test.
    }
}
~~~

Đây là **khung minh họa**: cần cấu hình kết nối Broker, credentials, cấu hình chọn Pact để verify, thư viện Pact Spring/HTTP tương thích, dependency injection và fixture thực tế. `@State` mô tả điều kiện để endpoint trả đúng tương tác; không được chỉ mock ra response mong muốn ở tầng HTTP rồi coi đó là đã xác minh triển khai.

CI nên công bố kết quả verification gắn với **provider version/branch**, đồng thời ghi nhận phiên bản ứng dụng đang triển khai tại từng môi trường. Khi dùng Pact Broker, `can-i-deploy` có thể trả lời câu hỏi “phiên bản ứng viên có tương thích với những phiên bản liên quan đang ở môi trường đích không?” dựa trên ma trận xác minh và thông tin triển khai được công bố.

~~~mermaid
sequenceDiagram
    participant C as Checkout CI
    participant B as Pact Broker
    participant P as Pricing CI
    C->>C: Chạy consumer Pact test
    C->>B: Publish Pact + Checkout version/branch
    P->>B: Chọn và lấy Pact cần xác minh
    P->>P: Chạy test với Pricing build và fixture
    P->>B: Publish verification + Pricing version
    C->>B: Kiểm tra điều kiện deploy phù hợp môi trường
    B-->>C: Trạng thái có/không đủ bằng chứng tương thích
~~~

**Kết luận của ví dụ A:** Checkout vẫn là tác giả yêu cầu dù JSON Pact được lưu trên Broker; Pricing xác minh dù không phải tác giả của tương tác. Chuyển JSON Pact sang thư mục trong repo Pricing không thay đổi nguồn gốc kỳ vọng nếu Checkout vẫn là bên viết và yêu cầu nó.

## 4. Ví dụ B: Provider viết Spring Cloud Contract, nhưng source nằm ở repo chung

Giả sử Pricing được tổ chức như một API nền tảng. Nhóm Pricing quy định một giao diện chuẩn được nhiều client dùng chung. Hợp đồng DSL không nhất thiết nằm cùng project Spring Boot: tổ chức có thể duy trì repository `pricing-api-contracts` với quyền review của Pricing, rồi cho Pricing build lấy bản hợp đồng tương ứng.

### 4.1. Hợp đồng DSL do Pricing viết

Ví dụ Groovy DSL của Spring Cloud Contract:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Pricing API returns a VND price"

    request {
        method GET()
        url "/api/v1/prices/sku-42"
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "sku-42",
            priceMinor: 199000,
            currency: "VND"
        )
        bodyMatchers {
            jsonPath('$.sku', byRegex('sku-[0-9]+'))
            jsonPath('$.priceMinor', byType())
            jsonPath('$.currency', byRegex('VND'))
        }
    }
}
~~~

Từ DSL, Spring Cloud Contract có thể sinh **provider verification tests** và **stub** (tùy plugin/cấu hình). Với bài này, `priceMinor` là số nguyên đơn vị tiền nhỏ nhất theo thỏa thuận API; matcher `byType()` chỉ kiểm tra kiểu, nên quy tắc **không âm**, giới hạn tiền tệ hay quy đổi giá phải có thêm test/schema/validation phù hợp.

Khi contract nằm ở repo riêng, pipeline phải chỉ rõ **commit hoặc tag hợp đồng** mà build Pricing lấy vào. Có thể dùng cơ chế hỗ trợ external contracts của phiên bản Spring Cloud Contract đang dùng hoặc một bước checkout/pin dependency có kiểm soát. Đừng để build âm thầm kéo `main` mới nhất: cùng một commit provider nhưng hai lần build có thể dùng hai tập contract khác nhau.

### 4.2. Source và stub không nhất thiết cùng chỗ

~~~text
pricing-api-contracts (repo chung, do Pricing duyệt PR)
  contracts/pricing/get-price.groovy
                |
                | pin commit/tag
                v
pricing-service (repo provider, Spring Boot)
  CI: sinh tests -> verify implementation -> đóng gói stub
                |
                v
Maven/Gradle artifact repository
  com.example:pricing-service:2.3.0:stubs
                |
                v
checkout-service (repo consumer)
  CI: tải stub 2.3.0 -> test PricingClient
~~~

Trong trường hợp này, **Pricing là tác giả** dù hợp đồng nguồn nằm ở một repo chung; **kho artifact chỉ lưu stub phát hành** dù consumer lấy stub từ đó. Không nên gọi Maven repository là “chủ sở hữu yêu cầu hợp đồng”.

### 4.3. Cửa kiểm tra cần có

Nếu hợp đồng là nguồn chuẩn ở repo riêng:

1. Pull request sửa hợp đồng phải có review về **ý nghĩa API** và tác động tới consumer, không chỉ lint định dạng.
2. Pipeline provider phải dùng **bản hợp đồng xác định**, tạo test, và xác minh endpoint thực với fixture cô lập.
3. Stub artifact phải gắn được với **contract revision** và **provider build** đã vượt qua verification.
4. Pipeline consumer phải dùng **stub candidate/version đã chọn** và gọi client triển khai thực tế. Stub test xanh nhưng provider chưa verify hoặc bị lệch version là kết quả thiếu bằng chứng.
5. Muốn xóa trường đang dùng, cần kế hoạch di trú giữa các consumer, không chỉ sửa Groovy DSL rồi publish artifact mới.

**Kết luận của ví dụ B:** đưa nguồn DSL sang một repo chuyên biệt thay đổi tổ chức lưu trữ và review, nhưng không tự thay đổi trách nhiệm thiết kế của Pricing.

## 5. Phân biệt “nguồn sự thật”, bản sao và artifact phát hành

Một hệ thống có thể đồng thời xuất hiện `OpenAPI.yaml`, file `*.groovy` của Spring Cloud Contract, Pact JSON, stub WireMock và test được sinh ra. Nếu không chỉ định vai trò, nhóm sẽ có nhiều “hợp đồng chính thức” mâu thuẫn.

| Hiện vật | Nó là gì? | Có nên chỉnh tay trực tiếp? |
| --- | --- | --- |
| Consumer test viết bằng Java/Pact DSL | Nguồn kỳ vọng consumer, có thể sinh Pact | **Có**, qua PR/test của consumer |
| Pact JSON được sinh | Bản mô tả interaction tại một phiên bản consumer | **Thông thường không**; sửa test nguồn rồi sinh/publish lại |
| Entry trên Pact Broker | Bản Pact đã publish và metadata verification/branch/version | Quản trị qua quy trình publish và API, không chỉnh nội dung thủ công như file nguồn |
| Spring Cloud Contract Groovy/YAML DSL | Nguồn hợp đồng thực thi theo mô hình provider quản lý | **Có**, tại repo được chỉ định làm nguồn |
| OpenAPI | Mô tả API/schema tổng thể; có thể là nguồn chuẩn hoặc được sinh | Tùy quy ước; cần một hướng đồng bộ rõ ràng |
| Stubs artifact | Dữ liệu giả lập và mapping được đóng gói từ hợp đồng | **Không**; sinh lại từ contract đã review |
| Generated provider tests | Bài test được tạo từ hợp đồng để kiểm tra build provider | **Không**; sửa nguồn hoặc cấu hình generator |

**Nguồn sự thật** là nơi quyết định một thay đổi phải bắt đầu, được review và version hóa. Có thể có nhiều loại nguồn phục vụ các mục tiêu khác nhau (OpenAPI cho giao diện tổng thể, Pact cho kỳ vọng riêng của consumer), nhưng không được để hai bản cùng khẳng định một cam kết trái ngược mà không có quy tắc ưu tiên và kiểm tra nhất quán.

Ví dụ nguy hiểm: Pricing sửa OpenAPI ghi `priceMinor` là string, trong khi Spring Cloud Contract DSL còn là number, Pact của Checkout vẫn mong number, và stub được đóng từ DSL cũ. Tài liệu, stub và implementation có thể lệch nhau. Cần pipeline so sánh schema/contract hoặc ít nhất có bước review đối chiếu những cam kết trùng nhau.

## 6. Chiến lược version và truy vết thay đổi

Lưu hợp đồng đúng chỗ vẫn không đủ nếu không biết **bản nào ứng với build và consumer nào**.

### 6.1. Khi dùng Pact Broker

Mỗi lần publish cần danh tính consumer/provider nhất quán và **consumer version** không mơ hồ, thường gắn với commit hoặc build identifier; branch/tag được công bố theo cách hệ thống Pact sử dụng. Provider verification result phải gắn với đúng **provider version**. Thông tin phiên bản đang deploy hoặc release ở từng môi trường cần được cập nhật để kiểm tra compatibility không dùng dữ liệu cũ.

Ví dụ một chuỗi sự kiện:

~~~text
Checkout commit C102 (branch feature/price-view)
  -> publish Pact Checkout C102 -> Pricing

Pricing commit P208
  -> verify Pact của Checkout C102: PASS
  -> publish kết quả: Pricing P208 + Checkout C102

Triển khai:
  -> chọn đúng phiên bản Pricing P208 để đánh giá deploy
  -> so với các consumer đang được ghi nhận ở môi trường mục tiêu
~~~

Một kiểm tra PASS của Pricing P207 với Checkout C100 **không tự chứng minh** cặp P208/C102 tương thích. Nếu Broker thiếu verification hoặc dữ liệu deployment, cần coi đó là **thiếu bằng chứng**, không suy ra PASS.

### 6.2. Khi dùng Spring Cloud Contract và stub repository

Ghi nhận rõ chuỗi:

~~~text
contract-repo commit K17
    -> pricing-service build P208
    -> provider contract tests: PASS
    -> stubs artifact pricing-service:2.3.0:stubs
    -> checkout consumer tests: PASS với 2.3.0
~~~

Nên lưu contract revision và build provenance trong metadata build/release, để truy ngược từ lỗi tích hợp đến source đã dùng. `/api/v1` trong URL là phiên bản giao diện; `2.3.0` của artifact là phiên bản phát hành phần mềm; **hai giá trị này có thể thay đổi độc lập**.

Không để consumer dùng `latest` hoặc bản snapshot thay đổi không kiểm soát cho cổng phát hành, bởi test không còn tái lập được khi artifact thay đổi.

## 7. Quyền review và quản trị giữa các nhóm

Phân tách tác giả với nơi lưu có hệ quả về **quy trình phê duyệt**:

| Hoàn cảnh | Người đề xuất/sửa nội dung | Người cần review | Cổng hợp lý |
| --- | --- | --- | --- |
| Checkout thêm kỳ vọng Pact | Checkout | Checkout owner; Pricing cùng trao đổi nếu thay đổi hành vi mới | Consumer test PASS, provider verify trên bản ứng viên |
| Pricing sửa đặc tả hợp đồng chuẩn | Pricing | Pricing owner và consumer chịu tác động | Provider verification + consumer compatibility check |
| Consumer gửi PR vào repo contract do provider quản lý | Checkout | Pricing owner, Checkout owner | Merge khi kỳ vọng được đồng thuận và có implementation/test tương ứng |
| Hợp đồng ở repo chung, đổi field bắt buộc | Nhóm đề xuất | Các nhóm phụ thuộc và người chịu trách nhiệm API | Phân tích breaking change và kế hoạch di trú |

Một số nguyên tắc:

- **CODEOWNERS/branch protection** giúp thực thi quyền review cho repository, nhưng **không thay thế** định nghĩa ai là tác giả yêu cầu và ai phải ký chấp thuận về tính tương thích.
- Khi consumer đề xuất contract mới mà provider chưa hiện thực, trạng thái verification có thể thất bại có chủ đích. Cần phân biệt **change đang thương lượng** với **contract đã phát hành và phải duy trì**.
- Khi một repo contract chung cần nhiều nhóm cùng xem, chọn người có trách nhiệm cuối cùng cho từng API/interaction. Tránh “ai cũng duyệt được” dẫn đến không ai chịu trách nhiệm.
- Người sửa nội dung phải ghi rõ **thay đổi hành vi gì**, **consumer nào ảnh hưởng** và **version nào bắt đầu có hiệu lực**.

Một quyết định kiến trúc nhỏ (ADR) thường đủ để tránh mơ hồ:

~~~yaml
# Ví dụ quyết định quản trị, KHÔNG phải cấu hình Pact/SCC.
interface: pricing-api
contract_author: pricing-team
source_repository: pricing-api-contracts
source_path: contracts/pricing/
required_reviewers:
  - pricing-team
  - affected-consumer-owners
provider_verification: pricing-service-ci
distribution: maven-stubs-artifact
version_reference: contract-tag-and-provider-build
breaking_change_process: expand-migrate-remove
~~~

Ví dụ này mô tả mô hình **provider-authored**. Với Pact của Checkout, trường `contract_author` sẽ là `checkout-team`, nguồn là consumer tests, còn distribution là Pact Broker. Không cần đưa ADR vào công cụ kiểm thử như một tập cấu hình runtime.

## 8. Thiết kế CI/CD theo trách nhiệm, không theo thư mục

Vấn đề cần giải quyết là **ai phát tín hiệu khi hợp đồng đổi, ai xác minh implementation nào và ai được quyết định deploy**.

### 8.1. Mô hình consumer-authored + Pact Broker

~~~mermaid
flowchart TD
    A["Checkout PR: đổi client / Pact test"] --> B["Consumer Pact test"]
    B --> C["Publish Pact kèm consumer version"]
    C --> D["Pricing CI nhận contract cần verify"]
    D --> E["Verify trên build Pricing + fixture"]
    E --> F["Publish verification result"]
    F --> G{"Có đủ dữ liệu tương thích với môi trường đích?"}
    G -- "Không" --> H["Chặn deploy, bổ sung verification hoặc di trú"]
    G -- "Có" --> I["Cho phép triển khai phiên bản ứng viên"]
~~~

Không nên chỉ yêu cầu Checkout CI “gọi API Pricing đang chạy ở staging” để kiểm chứng hợp đồng: test như vậy phụ thuộc môi trường và có thể test nhầm version. Pact mock server giúp Checkout tạo kỳ vọng độc lập; Pricing verification đảm bảo kỳ vọng đó đáp ứng bởi **bản build cụ thể**.

### 8.2. Mô hình provider-authored + repo contract chung

~~~mermaid
flowchart TD
    A["PR ở repo contract chung"] --> B["Review thay đổi API"]
    B --> C["Pin contract revision"]
    C --> D["Build Pricing + generated contract tests"]
    D --> E{"Provider verification đạt?"}
    E -- "Không" --> F["Sửa code hoặc đề xuất hợp đồng"]
    E -- "Có" --> G["Publish stubs ứng viên có version"]
    G --> H["Chạy test Checkout/PricingClient với stub"]
    H --> I{"Consumer tương thích?"}
    I -- "Không" --> J["Điều chỉnh hoặc lên kế hoạch di trú"]
    I -- "Có" --> K["Cho phép phát hành, ghi provenance"]
~~~

Khi hợp đồng nằm ngoài repo provider, job cần biết **revision nào** để dựng chính xác build. Khi nó nằm trong repo provider, vẫn cần bảo đảm stub lấy từ build đã đạt verification và test consumer dùng đúng version.

### 8.3. Những cổng tối thiểu cần có

| Cổng | Câu hỏi chứng minh | Bằng chứng mong đợi |
| --- | --- | --- |
| Contract source review | Nội dung mới có người chịu trách nhiệm và đồng thuận không? | PR/review, thay đổi semantics, tác động consumer |
| Producer/provider verification | Bản code provider ứng viên có tuân thủ cam kết không? | Test result với provider revision, dữ liệu cô lập |
| Consumer compatibility | Client hiện tại có xử lý stub/response ứng viên không? | Consumer test result với đúng candidate |
| Provenance | Test và artifact có đi cùng revision không? | Commit, contract tag/version, artifact version |
| Deployment gate | Những phiên bản liên quan trong môi trường đích đã được đối chiếu chưa? | Ma trận Pact Broker hoặc dữ liệu kiểm tra liên repository |

## 9. Thay đổi phá vỡ hợp đồng: ai có quyền chặn?

Pricing dự định đổi `priceMinor` thành `amount`. Nếu chỉ sửa controller và contract chuẩn do Pricing sở hữu, consumer Checkout cũ sẽ không đọc được giá. Nếu chỉ sửa Pact của Checkout, Pricing chưa hỗ trợ request/response mới thì provider verification sẽ thất bại.

Một quy trình an toàn bất kể hợp đồng lưu ở đâu:

1. **Tìm phụ thuộc thực tế:** Checkout dùng `priceMinor`, Reporting có thể cũng phụ thuộc. Xác định các version consumer đang chạy.
2. **Mở rộng hợp đồng tạm thời:** Pricing trả cả `priceMinor` và `amount` hoặc cung cấp API version mới. Điều kiện và thời hạn tồn tại song song phải được ghi rõ.
3. **Cập nhật phía consumer:** Checkout đổi client theo phiên bản mới và chạy contract/stub tests; nếu dùng Pact, publish kỳ vọng mới và Pricing verify.
4. **Kiểm tra triển khai:** thông tin test PASS phải ứng với **consumer/provider version thực** trên môi trường mục tiêu.
5. **Thu hẹp sau di trú:** chỉ bỏ `priceMinor` khi consumer cũ đã ngừng phụ thuộc; đánh dấu rõ breaking change/major API version theo chính sách.

Tác giả **không có quyền mặc nhiên ép deploy một thay đổi phá vỡ**. Quyền chặn nên nằm tại cổng có đủ bằng chứng tương thích và chủ trách nhiệm vận hành, bất kể repo nằm dưới quyền quản trị của nhóm nào.

## 10. Dữ liệu test, môi trường và bảo mật khi chuyển nơi lưu

Hợp đồng có thể chứa path, request body, response example, provider state và các metadata liên quan. Chuyển từ repo riêng tư sang Broker hoặc kho artifact chia sẻ có thể vô tình làm lộ dữ liệu.

- Dùng **fixture giả** như `sku-42` và giá thử nghiệm; không đưa token thật, thông tin khách hàng hay endpoint production bí mật vào Pact/DSL.
- Provider state `SKU sku-42 has a VND price` phải tạo dữ liệu tách biệt để mỗi lần verification có kết quả giống nhau; reset dữ liệu sau test hoặc dùng transaction/test database.
- Cấp **quyền publish/verify/read** theo vai trò: consumer CI publish kỳ vọng của consumer, provider CI publish verification của provider, nhóm sử dụng chỉ đọc artifact phù hợp. Dùng secret store của CI cho credential.
- Khi nhóm khác lấy stub từ registry, chỉ cho truy cập **artifact đã định danh phiên bản**. Không nên dùng một URL stub đang bị ghi đè cho mọi môi trường.
- Không truyền logic nội bộ hoặc dữ liệu runtime không thuộc giao diện vào contract chỉ để làm test “dễ xanh”. Contract phải bảo vệ ranh giới tích hợp thực tế.

Đặc biệt, **cấu hình mock ở provider** có thể làm test vượt qua dù controller/serializer production sai. Provider verification cần đi qua đường xử lý thật ở mức phù hợp (HTTP, routing, serialization, validation) và chỉ cô lập các dependency ngoài phạm vi.

## 11. Các dấu hiệu đang nhầm tác giả với nơi lưu

| Nhận định sai hoặc dấu hiệu | Vấn đề | Cách diễn đạt/hành động đúng |
| --- | --- | --- |
| “Pact ở Broker nên Broker sở hữu hợp đồng” | Registry không sinh kỳ vọng nghiệp vụ | Xác định consumer/test nào tạo Pact và version nào đã publish |
| “Contract trong repo provider nên mặc định provider-driven” | Consumer có thể chính là người đề xuất và bảo trì tương tác | Xem quy trình PR, quyền quyết định và ai định nghĩa kỳ vọng |
| “Tất cả ở repo chung thì mọi nhóm đồng tác giả” | Quyền merge không đồng nghĩa trách nhiệm về nội dung | Chỉ định owner, reviewers và bước xử lý bất đồng |
| “Đổi chỗ file contract là đủ để đổi chiến lược” | Ownership, verification và CI trigger chưa thay đổi | Thiết kế lại trách nhiệm, luồng publish và deploy gate |
| “Có stub mới thì provider chắc chắn đúng” | Stub có thể khác build provider thực tế | Gắn stub với build đã vượt qua provider verification |
| “Consumer test xanh nên có thể deploy Pricing” | Consumer đang nói chuyện với mock, không phải bản provider ứng viên | Chạy provider verification và kiểm tra version tương ứng |
| “Một bản Pact PASS là tất cả consumer PASS” | Mỗi consumer/phiên bản có kỳ vọng khác nhau | Xác minh những cặp version liên quan và trạng thái môi trường |
| “Contract ở repo riêng nên kéo nhánh main lúc nào cũng được” | Build không tái lập nếu nguồn contract đổi | Pin commit/tag/version và lưu provenance |

## 12. Bài tập áp dụng

Hãy xem xét hệ thống có **Checkout** gọi **Pricing**, còn **Admin** cũng gọi Pricing để lấy giá và điều kiện chiết khấu. Nhóm Pricing dùng Spring Boot; Checkout dùng Java/Spring; Admin triển khai độc lập.

### Phần A — Phân tích lựa chọn

Đề xuất hai phương án:

1. **Consumer-authored:** Checkout viết Pact cho `GET /api/v1/prices/sku-42`; Admin viết Pact khác cho tương tác mình dùng; các Pact được publish lên Broker; Pricing xác minh.
2. **Provider-authored:** Pricing viết Spring Cloud Contract trong repo hợp đồng chung; hai consumer tải stub đúng version từ artifact repository.

Với mỗi phương án, ghi rõ **tác giả**, **người duyệt**, **source repo**, **nơi phân phối**, **bên verify**, **version identity** và **deploy gate**. Không được trả lời chỉ bằng tên một thư mục.

### Phần B — Thử thay đổi

Pricing muốn đổi `priceMinor` thành `amount`. Tạo một test chứng minh Checkout cũ lỗi khi không còn `priceMinor`; xác định test này xuất hiện ở đâu trong từng phương án. Thiết kế cách hỗ trợ hai field trong giai đoạn di trú, sau đó mô tả bằng chứng cần có để xóa field cũ.

### Phần C — Khóa nguồn gốc

Giả sử provider build `P208` dùng contract commit `K17` và tạo stub `2.3.0`. Hãy chỉ ra consumer test đang dùng stub nào, thông tin nào phải lưu để tái lập kết quả và vì sao việc chuyển DSL sang repo `pricing-service` **không làm thay đổi tác giả** nếu Pricing vẫn là nhóm quyết định nội dung.

**Tiêu chí hoàn thành:** hai phương án mô tả được đầy đủ bốn quyết định (tác giả, phê duyệt, lưu/phân phối, verification), chọn được version chính xác cho từng cổng và giải thích được cách chặn thay đổi phá vỡ tích hợp.

## Tổng kết

Trong kiểm thử hợp đồng, **ai viết nội dung** và **hợp đồng nằm ở đâu** là hai trục cần quyết định độc lập. Consumer có thể viết Pact ở repo của mình nhưng publish lên Pact Broker để provider xác minh; provider có thể viết Spring Cloud Contract DSL trong repo dùng chung rồi phân phối stub qua Maven repository. Chọn nơi lưu ảnh hưởng cách review, cấp quyền, truy vết và kích hoạt CI; chọn tác giả ảnh hưởng nguồn kỳ vọng và trách nhiệm duy trì giao diện. Một quy trình tốt ghi rõ cả hai, xác minh bằng bản build thực, dùng dữ liệu cô lập và đối chiếu đúng phiên bản trước khi triển khai.
