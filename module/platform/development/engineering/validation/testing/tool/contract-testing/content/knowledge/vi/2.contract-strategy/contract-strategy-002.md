# Hợp đồng do provider dẫn dắt (provider-driven contract)

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích ai thiết kế, công bố, duy trì và kiểm chứng hợp đồng trong chiến lược **provider-driven contract**.
- Phân biệt hợp đồng do provider dẫn dắt với **consumer-driven contract** và với việc chỉ kiểm thử API bằng các bài integration test.
- Xây dựng luồng kiểm thử hợp đồng cho dịch vụ Java/Spring bằng **Spring Cloud Contract**, từ đặc tả tương tác đến kiểm chứng provider và cung cấp stub cho consumer.
- Đánh giá thay đổi tương thích/ngắt tương thích, quản lý phiên bản và đặt điều kiện chặn phát hành trong CI/CD; biết Pact/Pact Broker có thể bổ sung điều gì.

## 1. Provider-driven contract là gì?

Trong một hệ thống nhiều dịch vụ, **provider** là dịch vụ cung cấp API; **consumer** là ứng dụng hoặc dịch vụ gọi API đó. *Hợp đồng* là tập cam kết quan sát được tại ranh giới tích hợp: đường dẫn, phương thức HTTP, request/response, header, mã trạng thái, kiểu dữ liệu, trường bắt buộc, lỗi và các quy tắc ý nghĩa mà hai bên dựa vào.

Với **provider-driven contract**, nhóm sở hữu provider chủ động định nghĩa và quản lý hợp đồng, công bố nó cho các consumer, rồi kiểm chứng rằng phiên bản provider được xây dựng vẫn tuân thủ cam kết đã công bố. Consumer dựa trên đặc tả và stub của provider để lập trình và kiểm thử sớm; họ phản hồi nhu cầu, nhưng **provider chịu trách nhiệm chính về nguồn hợp đồng và việc phát hành thay đổi**.

Ví dụ: dịch vụ Shipping API phục vụ ứng dụng Checkout và trang Tracking. Nhóm Shipping quyết định endpoint tra cứu vận đơn trả về mã vận đơn, trạng thái và số ngày dự kiến. Nhóm này phát hành hợp đồng phiên bản 1.4.0; Checkout và Tracking kiểm thử client bằng stub sinh từ cùng hợp đồng. Khi Shipping định đổi một trường, họ phải kiểm tra consumer hiện có trước khi công bố bản mới.

Hai điều thường gây nhầm lẫn:

1. **Provider-driven nói về quyền sở hữu thiết kế và quy trình thay đổi hợp đồng.** Nó không có nghĩa provider được tùy ý phá vỡ các consumer đang hoạt động.
2. **Kiểm chứng hợp đồng ở phía provider không tự động biến chiến lược thành provider-driven.** Trong Pact, consumer thường tạo Pact và provider chạy bài xác minh; đó vẫn là luồng consumer-driven nếu yêu cầu hợp đồng xuất phát từ consumer.

### So sánh hai chiến lược

| Khía cạnh | Provider-driven | Consumer-driven |
| --- | --- | --- |
| Bên đề xuất tương tác gốc | Provider công bố giao diện và các cam kết | Consumer mô tả tương tác thực sự cần dùng |
| Nguồn hợp đồng chủ đạo | Đặc tả/DSL do provider quản lý | Pact/contract do từng consumer tạo |
| Ai kiểm chứng provider? | Provider chạy test từ hợp đồng mình công bố | Provider xác minh các Pact do consumer công bố |
| Consumer kiểm thử sớm bằng gì? | Stub/example được phát hành từ hợp đồng provider | Mock server/stub được tạo từ tương tác consumer |
| Rủi ro nổi bật | Hợp đồng có thể hợp lệ nhưng không đủ hoặc không phù hợp nhu cầu consumer | Nhiều consumer tạo yêu cầu khác nhau, khó phối hợp nếu thiếu quản trị |
| Phù hợp khi | Provider cần API chuẩn, ổn định, được nhiều bên sử dụng theo đặc tả chung | Các consumer có nhu cầu cụ thể, cần chứng minh provider không làm hỏng hành vi họ đang dùng |

Hai cách tiếp cận có thể **bổ sung** cho nhau: provider duy trì đặc tả chung bằng Spring Cloud Contract, còn các consumer quan trọng công bố Pact để ghi nhận những kỳ vọng thực tế mà họ đang phụ thuộc.

## 2. Chốt một hợp đồng đủ cụ thể trước khi viết test

Xét Shipping API chạy bằng Spring Boot. Consumer cần lấy trạng thái giao hàng qua:

~~~http
GET /api/v1/shipments/shp-100 HTTP/1.1
Accept: application/json
~~~

Với vận đơn tồn tại, provider cam kết:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "shp-100",
  "status": "IN_TRANSIT",
  "etaDays": 2
}
~~~

Với vận đơn không tồn tại:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SHIPMENT_NOT_FOUND",
  "message": "Shipment not found"
}
~~~

Để hợp đồng thực sự hữu ích, nhóm provider cần thống nhất thêm các quy tắc sau:

- **Định danh:** id là chuỗi bắt đầu bằng “shp-” và một dãy chữ số; không sử dụng định dạng này làm giả định ngầm ở phía consumer nếu chưa được cam kết.
- **Trạng thái:** status là một trong CREATED, IN_TRANSIT, DELIVERED của phiên bản hiện tại. Việc bổ sung giá trị mới cần đánh giá consumer có xử lý được trạng thái lạ không.
- **Ước tính:** etaDays là số nguyên không âm; ví dụ này quy định trường luôn có mặt. Một hợp đồng khác có thể chọn nullable hoặc optional, nhưng phải ghi rõ.
- **Lỗi:** HTTP 404 và code có ý nghĩa khác nhau: mã HTTP mô tả lớp lỗi, còn code cho phép consumer phân nhánh xử lý ổn định.
- **Điều kiện vận hành:** nếu API yêu cầu xác thực, Content-Type, correlation ID hoặc điều kiện đặc thù khác thì các quy tắc đó cũng cần có trong đặc tả và test tương ứng.

Một ví dụ response chỉ thể hiện một trường hợp cụ thể. Nó **không tự chứng minh** mọi đầu vào hợp lệ, mọi lỗi hay mọi ý nghĩa nghiệp vụ. Vì vậy hợp đồng cần tập tương tác đủ đại diện cùng quy tắc schema/semantic rõ ràng.

### Những tạo phẩm nên quản lý

| Tạo phẩm | Vai trò | Đối tượng dùng |
| --- | --- | --- |
| OpenAPI hoặc đặc tả API chuẩn của nhóm | Mô tả endpoint, schema, mã lỗi, yêu cầu xác thực và chính sách tương thích | Người thiết kế, người viết client, công cụ kiểm tra schema |
| Hợp đồng thực thi Spring Cloud Contract | Mô tả tương tác cụ thể để sinh test kiểm chứng provider và stub | Pipeline provider và consumer |
| Stub được gắn phiên bản | Trả về phản hồi mẫu để client kiểm thử mà không gọi provider thật | Pipeline consumer |
| Changelog và chính sách phiên bản | Giúp người dùng API biết điều gì đổi, cần di chuyển ra sao | Mọi nhóm tích hợp |

Nhóm cần xác định đâu là **nguồn sự thật** của hợp đồng, và kiểm tra tính nhất quán nếu duy trì đồng thời OpenAPI và Spring Cloud Contract DSL. Hai tài liệu được chỉnh thủ công mà không đối chiếu sẽ dễ bị lệch: tài liệu nói một kiểu, stub trả một kiểu, production triển khai kiểu khác.

## 3. Chu trình provider-driven từ thiết kế đến tiêu thụ

~~~mermaid
flowchart TD
    A["Provider đề xuất hoặc sửa hợp đồng"] --> B["Consumer review yêu cầu và khả năng tương thích"]
    B --> C["Commit đặc tả và contract DSL trong repo provider"]
    C --> D["Sinh test và kiểm chứng bản build provider"]
    D --> E{"Test hợp đồng đạt?"}
    E -- "Không" --> F["Sửa implementation, fixture hoặc hợp đồng"]
    F --> D
    E -- "Có" --> G["Đóng gói và công bố stub có phiên bản"]
    G --> H["Consumer chạy test client với stub đúng phiên bản"]
    H --> I["Kiểm tra tương thích và điều kiện phát hành"]
    I --> J["Triển khai; ghi nhận phiên bản đang chạy"]
~~~

Luồng thực tế nên có một vòng phản hồi ngay từ **bước review**. Provider có quyền duy trì giao diện, nhưng phải biết các client đang dùng trường nào, có yêu cầu thời gian di trú không, và có client nào không chịu được trường hoặc enum mới. Nếu không, pipeline provider có thể xanh trong khi Checkout vẫn lỗi tại runtime.

### Trách nhiệm và tiêu chí hoàn tất

1. **Thiết kế:** provider mô tả endpoint, mã lỗi, quy tắc nullable, các biến thể request/response và đưa ra ví dụ. Consumer xác nhận các tình huống tích hợp của mình.
2. **Hiện thực:** provider triển khai controller, validation, xử lý lỗi và logic ứng dụng theo hợp đồng.
3. **Kiểm chứng:** bài test sinh từ hợp đồng chạy trên provider vừa build, có dữ liệu kiểm thử được kiểm soát và không phụ thuộc service bên ngoài không ổn định.
4. **Phát hành:** stub và tài liệu đi kèm cùng một phiên bản xác định; consumer dùng phiên bản đã chọn, không âm thầm kéo “latest”.
5. **Trước deploy:** kiểm tra các consumer quan trọng có tương thích với bản ứng viên; nếu sử dụng Pact Broker thì kiểm tra kết quả xác minh và trạng thái triển khai đúng môi trường.

## 4. Thực hành với Spring Cloud Contract ở phía provider

**Spring Cloud Contract** cho phép khai báo các tương tác HTTP bằng DSL (Groovy/YAML tùy cấu hình), tạo bài test cho provider và tạo stub, thường dưới dạng WireMock mapping, từ các khai báo đó. Ví dụ dưới đây dùng Groovy DSL để thể hiện đúng trách nhiệm của provider. Tên package, model và cách cấu hình plugin phải được điều chỉnh theo phiên bản Spring Cloud Contract của dự án.

### 4.1. Hợp đồng cho trường hợp thành công

Ví dụ một file contract trong nguồn kiểm thử của dịch vụ Shipping:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Lay thong tin van don dang van chuyen'

    request {
        method GET()
        url '/api/v1/shipments/shp-100'
        headers {
            header 'Accept', 'application/json'
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: 'shp-100',
            status: 'IN_TRANSIT',
            etaDays: 2
        )
        bodyMatchers {
            jsonPath('$.id', byRegex('shp-[0-9]+'))
            jsonPath('$.status', byRegex('(CREATED|IN_TRANSIT|DELIVERED)'))
            jsonPath('$.etaDays', byType())
        }
    }
}
~~~

Ý nghĩa:

- **request** xác định đúng phương thức, URL và header cần thiết. Với stub mẫu này, URL khớp vận đơn cụ thể shp-100.
- **response** cung cấp một response xác định để sinh stub. Consumer dùng stub sẽ nhận dữ liệu ví dụ nhất quán.
- **bodyMatchers** cho phép test provider kiểm tra kiểu hoặc khuôn dạng thay vì bắt buộc so sánh toàn bộ giá trị động. Regex cần đủ chặt để phát hiện lỗi; dùng mẫu khớp mọi chuỗi sẽ làm yếu hợp đồng.
- **etaDays là số không âm** là một quy tắc nghiệp vụ bổ sung; chỉ kiểm tra byType() chưa khẳng định giá trị không âm. Cần schema validation hoặc test nghiệp vụ riêng cho quy tắc này.

Điểm quan trọng là contract test phải thực sự gọi đường xử lý provider được build. Nếu cấu hình test chỉ trả JSON dựng sẵn ngay trong mock controller thì bài kiểm tra không chứng minh implementation thật đáp ứng hợp đồng.

### 4.2. Hợp đồng cho trường hợp không tìm thấy

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Tra ve loi khi van don khong ton tai'

    request {
        method GET()
        url '/api/v1/shipments/missing'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'SHIPMENT_NOT_FOUND',
            message: 'Shipment not found'
        )
    }
}
~~~

Hợp đồng thứ hai bảo vệ một hành vi dễ bị bỏ quên: không được âm thầm đổi từ 404 sang 200 với body rỗng, hoặc từ mã lỗi có cấu trúc sang chuỗi bất kỳ. Checkout có thể cần code ổn định để hiện thông báo thích hợp.

### 4.3. Sinh và chạy test provider

Một cấu hình tích hợp Spring Cloud Contract điển hình thực hiện các việc: khai báo plugin và dependency verifier, trỏ tới thư mục contract, thiết lập **base class** cho test sinh ra, chọn cơ chế chạy HTTP (ví dụ MockMvc), sinh test rồi cho chúng chạy trong build. Ví dụ ý tưởng base class nếu dự án dùng Spring Boot, JUnit 5 và MockMvc:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    ShipmentRepository shipments;

    @BeforeEach
    void prepareFixture() {
        shipments.deleteAll();
        shipments.save(
            new Shipment("shp-100", "IN_TRANSIT", 2)
        );
    }
}
~~~

Đây là **mã minh họa**: Shipment, ShipmentRepository và cấu hình sinh test là thành phần của ứng dụng, không phải lớp có sẵn của Spring Cloud Contract. Khi áp dụng, ánh xạ base class và chế độ test đúng với phiên bản plugin đang sử dụng; bảo đảm dữ liệu “missing” không tồn tại trong fixture.

Sau khi sinh test, hãy kiểm tra ba điều: request đi qua routing/validation thực của provider; dữ liệu test được nạp trước khi chạy; và test thất bại nếu controller đổi tên trường **etaDays**, trả sai HTTP status hoặc bỏ mã lỗi. Những bài test controller tự viết vẫn cần thiết cho các nhánh nghiệp vụ mà hợp đồng mẫu chưa bao phủ.

### 4.4. Phát hành và dùng stub ở consumer

Khi build provider đạt test, Spring Cloud Contract có thể tạo một **stubs artifact** chứa mapping tương tác. Ví dụ nhóm Shipping phát hành artifact Maven/Gradle với tọa độ minh họa:

~~~text
com.example:shipping-api:1.4.0:stubs
~~~

Consumer có thể cấu hình Stub Runner lấy artifact này từ kho đã chọn và chạy stub server. Ví dụ trong một bài integration test của Checkout:

~~~java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:shipping-api:1.4.0:stubs:8089",
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class ShippingClientContractTest {

    @Test
    void canReadProviderResponse() {
        RestTemplate http = new RestTemplate();

        ResponseEntity<ShipmentDto> response = http.getForEntity(
            "http://localhost:8089/api/v1/shipments/shp-100",
            ShipmentDto.class
        );

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals("IN_TRANSIT", response.getBody().status());
    }
}
~~~

Đoạn code giả định ShipmentDto là record/class của consumer và artifact 1.4.0 đã có trong Maven local repository. Muốn dùng kho artifact từ xa, cần cấu hình repository, quyền truy cập và stubsMode tương ứng. Ở hệ thống thực, nên inject URL của stub vào ShippingClient đang dùng trong production để kiểm tra **chính client đó** (serialization, error mapping, timeout handling), thay vì để bài test có một đường gọi HTTP riêng hoàn toàn.

Stub giúp consumer phát triển độc lập và bắt lỗi parse JSON hoặc xử lý status. Tuy nhiên **stub chạy thành công không chứng minh production provider còn đúng hợp đồng**; bằng chứng này đến từ provider verification trên đúng bản build, cùng quy trình liên kết phiên bản stub với phiên bản provider.

## 5. Khả năng tương thích: thay đổi nào an toàn?

Mỗi thay đổi cần xem từ góc nhìn **các consumer đang chạy**, không chỉ từ góc nhìn provider. “Thêm trường” thường ít rủi ro hơn “đổi tên trường”, nhưng client cấu hình deserialization strict vẫn có thể bị ảnh hưởng bởi trường mới.

| Thay đổi provider | Đánh giá mặc định | Cần kiểm tra |
| --- | --- | --- |
| Thêm endpoint mới, không đổi endpoint cũ | Thường tương thích | Routing, quyền truy cập và route collision |
| Thêm trường response không bắt buộc | Thường tương thích nếu client bỏ qua trường lạ | Strict JSON parsing, code generation, snapshot test |
| Thêm trường request tùy chọn có default | Thường tương thích | Default có giữ nguyên hành vi khi consumer cũ không gửi trường? |
| Thêm giá trị enum status, ví dụ RETURNED | Có thể **phá vỡ** | Consumer có switch exhaustive hay từ chối giá trị chưa biết? |
| Đổi etaDays thành estimatedDays, bỏ trường cũ | **Phá vỡ** | Consumer cũ đọc etaDays sẽ nhận thiếu dữ liệu |
| Đổi etaDays từ number sang string | **Phá vỡ** | Deserializer và phép tính của consumer |
| Đổi 404 thành 200 cho trường hợp không tồn tại | **Phá vỡ về hành vi** | Error handling, retry, cache và logic UI |
| Loại bỏ một endpoint hoặc yêu cầu thêm header bắt buộc | **Phá vỡ** | Client cũ có gửi header mới hoặc còn gọi endpoint? |
| Sửa ví dụ stub mà không sửa hành vi thực | Không kết luận được | Stub, contract test và implementation có còn phản ánh cùng cam kết? |

**Phân biệt tương thích cú pháp và tương thích ngữ nghĩa:** giữ JSON schema không đổi nhưng chuyển ý nghĩa etaDays từ “ngày còn lại” sang “ngày kể từ lúc tạo đơn” vẫn có thể phá vỡ logic consumer. Hợp đồng cần phần mô tả ngữ nghĩa và test phù hợp, không chỉ matcher theo kiểu dữ liệu.

### Quy trình xử lý thay đổi phá vỡ hợp đồng

Giả sử Shipping muốn đổi **etaDays** thành **estimatedDays**:

1. **Khảo sát:** tìm các consumer và phiên bản đang dùng; xác định ai còn đọc etaDays. Thống nhất thời gian di trú.
2. **Mở rộng trước:** trong một phiên bản chuyển tiếp, provider có thể trả **cả hai** trường với cùng ý nghĩa; cập nhật hợp đồng, test và stub, đồng thời giữ hành vi cũ.
3. **Chuyển consumer:** Checkout và Tracking cập nhật code, chạy test trên stub mới; xác minh hoạt động với provider dự kiến triển khai.
4. **Theo dõi:** ghi nhận các phiên bản consumer đã phát hành và còn dùng field cũ, không giả định “merge code” đồng nghĩa “đã deploy”.
5. **Loại bỏ có kiểm soát:** chỉ xóa etaDays ở một bước phát hành có chính sách breaking change rõ ràng (thường là major version hoặc API version mới) sau khi các client phụ thuộc đã di trú.

Nếu không thể bảo đảm các consumer cập nhật đồng thời, duy trì endpoint phiên bản cũ trong một thời gian thường an toàn hơn yêu cầu triển khai đồng loạt.

## 6. Quản lý phiên bản hợp đồng và stub

Hợp đồng là một phần của interface được phát hành. Cần gắn **artifact stub, commit nguồn, build provider và phiên bản API** theo một quan hệ có thể truy vết:

| Thành phần | Ví dụ | Mục đích |
| --- | --- | --- |
| Phiên bản artifact | shipping-api:1.4.0:stubs | Consumer chạy đúng tương tác đã công bố |
| Commit/CI build của provider | Commit tạo bản 1.4.0 | Tìm lại nguồn hợp đồng và kết quả provider verification |
| Phiên bản API trên HTTP | /api/v1/shipments | Duy trì các client cần giao diện v1 |
| Nhật ký thay đổi | “Thêm trackingUrl tùy chọn” | Giải thích tác động đối với consumer |
| Phiên bản triển khai thực tế | Shipping 1.4.0 ở staging | Biết một kết quả test tương ứng môi trường nào |

Không đồng nhất các con số: **phiên bản artifact** dùng để phân phối và truy vết build, còn **/api/v1** là chiến lược versioning của giao diện. Một API v1 có thể trải qua nhiều lần phát hành artifact tương thích.

Tránh dùng phiên bản động như “latest” trong các bài test làm cổng phát hành: hôm nay test thành công nhưng ngày mai kéo stub khác sẽ khó tái lập lỗi. Chỉ đánh giá candidate/version mới qua quy trình nâng cấp có chủ đích.

## 7. Đưa provider-driven contract vào CI/CD

Một pipeline tối thiểu cần bảo vệ **hai hướng**: provider có còn đáp ứng hợp đồng đã phát hành, và consumer có còn dùng được hợp đồng ứng viên.

~~~mermaid
flowchart LR
    P["PR provider"] --> V["Kiểm tra đặc tả + sinh contract tests"]
    V --> T["Chạy test provider"]
    T --> S["Xuất bản stub ứng viên"]
    S --> C["Consumer chạy test với stub ứng viên"]
    C --> G{"Đủ bằng chứng tương thích?"}
    G -- "Không" --> X["Chặn và phản hồi"]
    G -- "Có" --> D["Cho phép phát hành provider"]
~~~

Một cách tổ chức các cổng kiểm soát:

| Giai đoạn | Điều kiện PASS cần có | FAIL có nghĩa gì? |
| --- | --- | --- |
| Kiểm tra nguồn hợp đồng | DSL hợp lệ, OpenAPI/DSL nhất quán, thay đổi được review | Hợp đồng thiếu hoặc mâu thuẫn |
| Verify provider | Generated tests chạy qua bản build hiện tại và fixture cô lập | Implementation không khớp hợp đồng |
| Sinh/publish stub ứng viên | Artifact có version rõ ràng và gắn với build đã verify | Consumer có thể đang dùng stub cũ/sai |
| Test consumer | Client thật trong bài test xử lý được response/error từ stub ứng viên | Thay đổi provider có thể làm vỡ consumer |
| Kiểm tra trước triển khai | Các consumer bị ảnh hưởng đã xác nhận, kế hoạch di trú hoàn chỉnh | Chưa đủ cơ sở triển khai an toàn |

Pipeline trên là **luồng khái niệm**, không phải một file CI YAML có thể chạy nguyên xi. Trong tổ chức có nhiều repo, việc phát hành stub ứng viên và kích hoạt test consumer có thể diễn ra ở các job liên kết hoặc qua registry. Phải lưu kết quả và gắn nó với đúng phiên bản; một test xanh của phiên bản cũ không chứng minh phiên bản đang chuẩn bị deploy an toàn.

### Khi kết hợp Pact Broker

Pact là công cụ phổ biến của **consumer-driven contract testing**. Consumer chạy test để tạo Pact, publish Pact kèm phiên bản/branch vào **Pact Broker**; provider xác minh các Pact liên quan và công bố kết quả xác minh. Một cổng như **can-i-deploy** dùng ma trận kết quả giữa phiên bản consumer và provider cùng thông tin môi trường để hỗ trợ quyết định triển khai.

Provider-driven và Pact có thể tồn tại cạnh nhau:

- **Spring Cloud Contract** bảo vệ giao diện chuẩn do Shipping công bố và tạo stub chính thức cho các client.
- **Pact/Pact Broker** ghi nhận tương tác cụ thể mà Checkout hoặc Tracking thực sự phụ thuộc; provider xác minh chúng để nhận biết sớm thay đổi gây hỏng một consumer hiện có.
- Cổng phát hành chỉ đáng tin khi Pact, kết quả xác minh và trạng thái triển khai được công bố đúng **phiên bản và môi trường**. Không có dữ liệu đối chiếu thì không được suy diễn “không có test đỏ” nghĩa là tương thích.

Không nên gọi một hợp đồng Spring Cloud Contract do provider viết là “Pact của consumer”, và cũng không nên coi việc bật Pact Broker là đã tự động có chiến lược quản trị hợp đồng.

## 8. Cô lập dữ liệu và tránh những kết quả test đánh lừa

Contract test của provider cần dữ liệu **xác định, lặp lại và không nhiễm lẫn** với test khác:

- Tạo fixture shp-100 trước bài test; đảm bảo “missing” thực sự không tồn tại. Dọn dữ liệu bằng transaction rollback, database riêng/container hoặc cơ chế reset được kiểm soát.
- Không phụ thuộc bản ghi production, đồng hồ hiện tại, random ID, số lượng dữ liệu còn sót hay thứ tự thực thi test. Nếu bắt buộc có giá trị động, sử dụng matcher có giới hạn phù hợp.
- Nếu provider gọi dịch vụ ngoài, cô lập dependency ngoài nhưng vẫn để HTTP routing, serialization, validation và logic xử lý provider cần kiểm chứng hoạt động. Ghi rõ phạm vi nào bị stub.
- Không đưa token thật, dữ liệu cá nhân hoặc địa chỉ môi trường production vào contract và fixture. Dữ liệu mẫu phải vô hại, có thể chia sẻ trong artifact.
- Chạy độc lập các test thành công và lỗi. Nếu test A tạo trạng thái khiến test B thay đổi phản hồi thì kết quả không ổn định, khó xác định lỗi giao diện thật.

Một vấn đề điển hình: generated provider test khớp response mong đợi vì controller bị mock ở tầng HTTP, trong khi application thật serialize trường thành **estimated_days**. Test xanh đó vô nghĩa đối với ranh giới tích hợp. Hãy kiểm tra xem test sinh ra đang gọi đúng điểm vào ứng dụng và Jackson/configuration thực tế.

### Độ bao phủ cần đánh giá

Không chỉ tạo contract cho đường đi thành công. Với Shipping API, nên cân nhắc thêm: ID không đúng định dạng (400), không được phép (401/403 nếu có xác thực), vận đơn không tồn tại (404), trạng thái ở các giai đoạn, header Content-Type, và trường optional/nullable. Test hợp đồng không thay thế test tính toán ETA, phân quyền theo tenant, khả năng chịu tải hay resilience khi dependency chập chờn.

Ngược lại, không cần biến contract DSL thành toàn bộ bộ test nghiệp vụ. Mỗi contract nên diễn tả một cam kết quan sát được mà consumer có lý do phụ thuộc; bài unit/integration test riêng kiểm chứng thuật toán và quy tắc nội bộ.

## 9. Những lỗi triển khai thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Provider xanh, Checkout lỗi parse JSON | Không kiểm thử client trên stub mới; consumer strict với field/enum | Chạy consumer test trên đúng stub ứng viên, kiểm tra parser |
| Stub trả đúng nhưng production trả khác | Stub phát hành từ build không được verify hoặc artifact lệch phiên bản | Chỉ publish stub từ build có provider verification PASS và truy vết artifact |
| Contract test liên tục thất bại không ổn định | Fixture dùng chung hoặc phụ thuộc giờ hệ thống/dữ liệu ngoài | Cô lập database, seed/reset dữ liệu, kiểm soát nguồn thời gian |
| Bổ sung trạng thái hợp lệ nhưng client crash | Consumer dùng switch exhaustive, không có fallback | Thỏa thuận chiến lược unknown enum và kiểm thử trước khi mở rộng |
| Một thay đổi nhỏ yêu cầu triển khai đồng thời nhiều dịch vụ | Provider xóa field cũ quá sớm | Dùng mở rộng–di trú–thu hẹp và hỗ trợ song song |
| Pact Broker chưa báo test lỗi nhưng deploy vẫn hỏng | Pact/verification hoặc thông tin environment/version thiếu | Publish chính xác phiên bản, chạy verify và kiểm tra cổng trước deploy |
| Hợp đồng chỉ chứa ví dụ 200 | Không bảo vệ lỗi, semantics và các biến thể dữ liệu | Thêm contract có mục tiêu, kết hợp test schema và nghiệp vụ |

## 10. Tình huống áp dụng: thay đổi trạng thái giao hàng

Shipping muốn thêm **RETURNED** vào tập giá trị status để thể hiện kiện hàng đã trả lại. Từ góc nhìn provider, JSON vẫn có trường status kiểu string nên một test chỉ kiểm tra **byType()** sẽ không phát hiện rủi ro. Nhưng Checkout đang dùng switch chỉ có ba giá trị và ném exception khi gặp giá trị thứ tư.

Phương án thực hiện an toàn:

1. Provider cập nhật tài liệu hợp đồng, mô tả ý nghĩa RETURNED và phát hành stub **ứng viên** có response này.
2. Checkout bổ sung nhánh RETURNED hoặc xử lý giá trị chưa biết; chạy test client với stub ứng viên, xác minh UI/error mapping.
3. Shipping bổ sung contract/test cho trạng thái RETURNED và xác minh implementation thật có thể trả đúng trạng thái đó trên fixture rõ ràng.
4. Hai nhóm kiểm tra phiên bản Checkout đã triển khai ở môi trường mục tiêu; chỉ sau khi các client quan trọng xử lý được RETURNED mới cho phép dữ liệu production xuất hiện trạng thái mới.

Tình huống này cho thấy **provider-driven không đồng nghĩa với provider-only**. Provider sở hữu hợp đồng, nhưng khả năng tương thích phải được quyết định trên bằng chứng từ các consumer thực tế.

## 11. Bài tập thực hành

Áp dụng vào một Spring Boot Shipping API nhỏ:

1. Khởi tạo hai endpoint: tra cứu shp-100 trả 200 và tra cứu “missing” trả 404. Định nghĩa rõ trường nào bắt buộc, kiểu và ý nghĩa của mỗi trường.
2. Viết hai hợp đồng Spring Cloud Contract tương ứng. Cấu hình sinh test provider, fixture cố định và xác nhận các test chạy qua API thật của ứng dụng.
3. Cố ý đổi response key **etaDays** thành **estimatedDays** mà không cập nhật hợp đồng. Quan sát generated test provider báo lỗi, sau đó phục hồi.
4. Sinh stubs artifact gắn phiên bản; cho một consumer Java/Spring gọi stub bằng client thực. Kiểm tra cả response thành công và mã lỗi.
5. Thêm trạng thái **RETURNED**, giả lập consumer không biết giá trị này. Viết test chứng minh lỗi, sửa consumer và thỏa thuận cách triển khai theo giai đoạn.
6. Ghi lại quyết định phát hành: phiên bản hợp đồng, artifact stub, commit đã verify, các consumer được kiểm chứng và điều kiện gỡ bỏ trường cũ.

**Tiêu chí đạt:** việc sửa một cam kết đã công bố làm test thích hợp thất bại; stub consumer và test provider lấy từ cùng bản hợp đồng; kết quả có thể chạy lặp lại trên dữ liệu cô lập; và quyết định phát hành có thể truy vết tới đúng phiên bản.

## Tổng kết

Provider-driven contract đặt trách nhiệm thiết kế, phát hành và duy trì giao diện tại **provider**. Spring Cloud Contract giúp biến một phần các cam kết đó thành test kiểm chứng provider và stub có phiên bản cho consumer. Hiệu quả thực tế đến từ bốn kỷ luật đi cùng: **đặc tả rõ nghĩa**, **test qua implementation thật với dữ liệu cô lập**, **kiểm tra consumer trước thay đổi**, và **cổng CI/CD gắn đúng phiên bản triển khai**. Khi các consumer có kỳ vọng riêng cần được bảo vệ độc lập, Pact và Pact Broker là lớp bổ sung hữu ích cho chiến lược này.
