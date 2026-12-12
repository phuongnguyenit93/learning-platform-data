# Lựa chọn chiến lược cho API nội bộ, API công khai và API bên thứ ba

Không phải mọi API đều có cùng mô hình sở hữu, cùng khả năng phối hợp hay cùng mức độ kiểm soát thay đổi. Vì vậy, một chiến lược kiểm thử hợp đồng phù hợp với hai microservice do cùng tổ chức phát triển có thể không phù hợp với API công khai phục vụ hàng nghìn khách hàng hoặc API do nhà cung cấp bên ngoài vận hành.

Trong module này, kiểm thử hợp đồng (contract testing) tập trung vào việc tự động hóa thỏa thuận tại ranh giới giao tiếp bằng Java/Spring, đặc biệt với Pact, Pact Broker và Spring Cloud Contract. Khi chọn cách áp dụng, cần xác định rõ ai sở hữu provider, ai sở hữu consumer, có thể chạy kiểm thử trên ứng dụng của bên nào, và ai có quyền thay đổi hợp đồng.

Ba loại API trong bài được hiểu như sau:

- **API nội bộ:** consumer và provider thuộc cùng tổ chức, thường có thể phối hợp trực tiếp về mã nguồn, lịch phát hành và pipeline.
- **API công khai:** tổ chức của bạn sở hữu provider và cung cấp API cho khách hàng, đối tác hoặc nhà phát triển bên ngoài. Bạn kiểm soát việc phát hành API, nhưng thường không kiểm soát mã consumer.
- **API bên thứ ba:** tổ chức khác sở hữu provider; ứng dụng của bạn là consumer và phụ thuộc vào API hoặc dịch vụ của họ.

API công khai và API bên thứ ba dễ bị nhầm lẫn vì cả hai đều có một bên ngoài tổ chức tham gia. Điểm phân biệt quyết định chiến lược là quyền sở hữu provider: với API công khai, bạn vận hành provider; với API bên thứ ba, bạn tiêu thụ provider do người khác vận hành.

## 1. Các yếu tố quyết định chiến lược

Trước khi chọn công cụ, hãy trả lời các câu hỏi về quyền kiểm soát và rủi ro:

| Yếu tố | Câu hỏi cần trả lời | Tác động đến chiến lược |
|---|---|---|
| Quyền sở hữu provider | Nhóm của bạn có thể sửa và triển khai provider không? | Nếu có, có thể chạy provider verification trên ứng dụng thật. Nếu không, cần tập trung vào kiểm thử phía consumer và kiểm soát phụ thuộc. |
| Khả năng nhận diện consumer | Bạn biết và liên hệ được các consumer nào? | Danh sách consumer rõ ràng hỗ trợ consumer-driven contract; API công khai có thể có consumer ẩn danh hoặc chưa đăng ký. |
| Quyền phối hợp | Hai bên có thể cùng sửa contract, kiểm thử và lịch phát hành không? | Phối hợp chặt cho phép dùng Pact Broker và cổng triển khai; phối hợp hạn chế cần hợp đồng công bố ổn định và chính sách tương thích rõ ràng. |
| Tần suất thay đổi | API thay đổi thường xuyên hay theo phiên bản dài hạn? | Thay đổi nhanh cần phản hồi tự động trong CI; API ổn định lâu dài vẫn cần kiểm tra tương thích khi phát hành. |
| Mức độ quan trọng | Lỗi tích hợp gây ảnh hưởng đến giao dịch, dữ liệu hay trải nghiệm nào? | Luồng quan trọng cần nhiều tương tác đại diện, dữ liệu kiểm thử cô lập và cổng phát hành chặt hơn. |
| Khả năng kiểm thử | Có môi trường kiểm thử, sandbox, stub hoặc dữ liệu trạng thái xác định không? | Điều kiện kiểm thử quyết định có thể xác minh provider trực tiếp hay phải dùng fixture và kiểm tra ở adapter. |
| Khả năng quan sát | Có log, metric, trace và thông báo thay đổi từ provider không? | Quan sát tốt giúp phát hiện drift giữa hợp đồng và hành vi thực tế sau khi triển khai. |

Một nguyên tắc hữu ích là đầu tư mức độ kiểm thử tương ứng với rủi ro và quyền kiểm soát. Không cần đưa toàn bộ hệ thống vào Pact chỉ vì một dịch vụ có HTTP API. Ngược lại, một tích hợp thanh toán hoặc định danh bên thứ ba có thể cần kiểm tra rất kỹ dù bạn không kiểm soát provider.

## 2. API nội bộ: kiểm thử hợp đồng giữa các nhóm có thể phối hợp

Với API nội bộ, cả consumer và provider thường nằm trong cùng tổ chức. Các nhóm có thể trao đổi trực tiếp, truy cập repository, chia sẻ quy ước phiên bản và tích hợp kết quả kiểm thử vào CI/CD. Đây là môi trường thuận lợi để áp dụng consumer-driven contract testing hoặc provider-driven contract testing.

### 2.1. Khi nào nên dùng Pact?

Pact phù hợp khi nhiều consumer độc lập phụ thuộc vào một provider và mỗi consumer chỉ sử dụng một phần API. Consumer mô tả những tương tác thực sự cần; provider xác minh các hợp đồng đã công bố. Cách này đặc biệt hữu ích khi:

- Consumer và provider có nhóm sở hữu hoặc lịch triển khai riêng.
- Một provider phục vụ nhiều consumer có nhu cầu khác nhau.
- Thay đổi ở provider có thể làm hỏng consumer mà nhóm provider không biết hết.
- Tổ chức muốn kiểm tra khả năng triển khai của từng phiên bản dựa trên trạng thái tương thích đã xác minh.

Ví dụ, Order Service gọi Inventory Service để giữ hàng, còn Shipping Service gọi Inventory Service để kiểm tra khả năng phân bổ kho. Order Service cần mã đặt chỗ và trạng thái giữ hàng; Shipping Service chỉ cần số lượng có thể phân bổ. Mỗi consumer có thể công bố một Pact chứa đúng tương tác mà nó sử dụng. Inventory Service xác minh cả hai hợp đồng trên ứng dụng Spring của mình.

Luồng triển khai phù hợp là:

1. Consumer CI chạy Pact test qua HTTP client hoặc adapter thật, sau đó publish contract lên Pact Broker với phiên bản consumer có thể truy vết.
2. Provider CI lấy các contract áp dụng, thiết lập provider state cô lập và xác minh trên ứng dụng Inventory Service của build hiện tại.
3. Provider publish kết quả verification lên Broker cùng phiên bản provider.
4. Trước khi triển khai, pipeline dùng `can-i-deploy` để kiểm tra tổ hợp phiên bản dự định phát hành với môi trường đích.

Broker cung cấp thông tin về contract, phiên bản và kết quả verification. CI vẫn chịu trách nhiệm chạy test, build ứng dụng, xuất bản kết quả và chặn triển khai khi chính sách tương thích không đạt.

### 2.2. Khi nào nên dùng Spring Cloud Contract?

Spring Cloud Contract (SCC) phù hợp với tổ chức Spring-centric muốn provider quản lý hợp đồng trong repository và sinh cả kiểm thử provider lẫn stub cho consumer. Cách này hữu ích khi:

- Provider là nguồn sở hữu rõ ràng của API và contract.
- Nhiều consumer cần stub nhất quán để kiểm thử mà không khởi động provider thật.
- Nhóm muốn đặt contract cạnh mã nguồn provider, review cùng pull request và phát hành stub artifact theo phiên bản.
- Quy trình build Maven/Gradle và kho artifact hiện tại đã hỗ trợ chia sẻ stub.

Ví dụ, Pricing Service khai báo contract cho `GET /api/prices/{sku}`. Spring Cloud Contract Verifier sinh kiểm thử chạy trên ứng dụng Pricing Service; build đồng thời tạo stub artifact. Order Service lấy stub đúng phiên bản bằng Stub Runner để kiểm tra cách client đọc giá và xử lý lỗi.

Với SCC, nhóm cần thống nhất cách đánh số phiên bản stub và chính sách tương thích. Consumer phải dùng đúng phiên bản artifact tương ứng với provider mà họ muốn tích hợp. Nếu provider thay đổi contract, các consumer cần cập nhật stub và kiểm tra lại client trước khi phát hành.

### 2.3. Chọn giữa Pact, SCC và kiểm thử tích hợp

| Điều kiện của API nội bộ | Chiến lược phù hợp |
|---|---|
| Nhiều consumer độc lập, provider cần biết chính xác ai còn tương thích | Ưu tiên Pact consumer-driven và Pact Broker |
| Provider sở hữu contract, nhiều consumer cần stub dùng chung, hệ sinh thái Spring thống nhất | Ưu tiên Spring Cloud Contract |
| Một nhóm sở hữu cả hai phía, triển khai cùng nhịp và chỉ có ít tương tác | Có thể dùng contract test nhẹ hoặc integration test với provider thật; chỉ thêm Broker/stub artifact khi đem lại giá trị rõ ràng |
| Có nhiều loại consumer hoặc giao thức khác nhau | Chọn công cụ theo từng ranh giới; giữ một nguồn sự thật cho mỗi hợp đồng |

Không nên duy trì Pact và SCC song song cho cùng một tương tác chỉ để có thêm một lớp kiểm thử. Hai nguồn contract độc lập có thể lệch nhau và tạo cảm giác an toàn giả. Nếu có lý do cần cả hai, hãy xác định công cụ nào là nguồn hợp đồng chuẩn và cách đồng bộ phần còn lại.

## 3. API công khai: provider phải bảo vệ cam kết với consumer bên ngoài

Khi tổ chức của bạn cung cấp API công khai, bạn kiểm soát server, quy trình phát hành và tài liệu API. Tuy nhiên, bạn thường không biết đầy đủ những ứng dụng đang sử dụng API, cũng không thể yêu cầu mọi khách hàng công bố Pact hoặc tham gia pipeline của mình. Do đó, chiến lược cần đặt trọng tâm vào hợp đồng do provider công bố, tính tương thích ngược và chính sách thay đổi minh bạch.

### 3.1. Dùng schema công khai làm hợp đồng nền tảng

Với HTTP API, OpenAPI là định dạng phổ biến để mô tả endpoint, phương thức, tham số, header, schema request/response, mã trạng thái và cơ chế bảo mật. Với API hướng sự kiện, AsyncAPI có thể mô tả channel, message và payload. Các đặc tả này giúp khách hàng hiểu cách tích hợp và cho phép pipeline kiểm tra tính hợp lệ của API.

Tuy nhiên, schema hợp lệ chưa chứng minh hành vi thực tế đáp ứng nhu cầu consumer. Ví dụ, OpenAPI có thể mô tả `GET /v1/accounts/{id}` trả về trường `status`, nhưng không tự chứng minh rằng tài khoản bị khóa luôn trả về trạng thái nghiệp vụ chính xác hoặc lỗi xác thực được trả về theo cam kết. Vì vậy, nên kết hợp:

- Kiểm tra đặc tả OpenAPI/AsyncAPI và phát hiện thay đổi schema.
- Kiểm thử contract trên request/response thực tế của ứng dụng Spring.
- Kiểm thử các quy tắc hành vi quan trọng như mã trạng thái, phân quyền, phân trang và xử lý lỗi.
- Kiểm thử tương thích của SDK hoặc client mẫu mà tổ chức phát hành.

Ví dụ, API công khai của Account Service có thể có contract cho endpoint đọc tài khoản:

```yaml
paths:
  /v1/accounts/{accountId}:
    get:
      operationId: getAccount
      parameters:
        - name: accountId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Account found
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [ACTIVE, SUSPENDED]
        "404":
          description: Account not found
```

Đặc tả này là hợp đồng công bố cho consumer. Trong CI, nhóm có thể kiểm tra file OpenAPI, sinh client kiểm thử hoặc dùng công cụ kiểm tra response thực tế so với schema. Những tương tác quan trọng vẫn nên được kiểm thử trên ứng dụng Spring đang chạy để phát hiện sai khác giữa tài liệu và triển khai.

### 3.2. Dùng Spring Cloud Contract để kiểm soát hành vi provider

Với API công khai, provider thường là bên có khả năng quản lý contract và triển khai. Spring Cloud Contract có thể sinh kiểm thử từ contract do provider sở hữu. Ví dụ một contract Groovy cho API lấy tài khoản:

```groovy
Contract.make {
    description "Return an active account"

    request {
        method GET()
        urlPath("/v1/accounts/acc-100")
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            id: "acc-100",
            status: "ACTIVE"
        )
    }
}
```

Verifier sinh kiểm thử để xác nhận ứng dụng Spring trả về response như contract mô tả. Với các trường động, nên dùng matcher theo kiểu dữ liệu hoặc định dạng; không cố định timestamp, token hay ID được sinh ở runtime nếu consumer không cần một giá trị cụ thể.

Contract test provider nên bao phủ cả trường hợp thành công và những lỗi có ý nghĩa đối với consumer, chẳng hạn tài nguyên không tồn tại, request không hợp lệ hoặc thiếu quyền truy cập. Cần thiết lập dữ liệu kiểm thử xác định và tránh dùng dữ liệu khách hàng thật.

### 3.3. Áp dụng Pact có chọn lọc cho đối tác đã biết

Một số API công khai có nhóm đối tác chiến lược hoặc khách hàng lớn có thể phối hợp contract testing. Khi hai bên đồng ý chia sẻ Pact và kết quả verification, có thể dùng Pact Broker hoặc một quy trình trao đổi contract tương đương để kiểm tra các tương tác quan trọng.

Tuy nhiên, không nên giả định mọi consumer công khai đều có thể publish Pact. Khách hàng ẩn danh, ứng dụng cũ hoặc đối tác không tham gia chương trình tích hợp sẽ không xuất hiện trong Broker. Vì vậy, Pact bổ sung bằng chứng cho những consumer đã biết; nó không thay thế trách nhiệm duy trì API công khai tương thích.

### 3.4. Quản lý phiên bản và deprecation

API công khai thường cần chính sách thay đổi rõ ràng vì consumer có lịch phát hành độc lập. Nên xác định:

- Thay đổi nào được xem là tương thích, chẳng hạn thêm endpoint mới hoặc thêm trường response tùy chọn nếu client chấp nhận trường lạ.
- Thay đổi nào có thể phá vỡ tích hợp, chẳng hạn xóa trường bắt buộc, đổi kiểu dữ liệu, đổi ý nghĩa enum hoặc thay đổi xác thực.
- Cách phát hành phiên bản mới, thời gian duy trì phiên bản cũ và ngày ngừng hỗ trợ.
- Cách thông báo deprecation, cung cấp hướng dẫn migration và theo dõi mức độ sử dụng phiên bản cũ.

Thêm trường response không phải lúc nào cũng an toàn: một số client deserialize nghiêm ngặt và từ chối thuộc tính không biết. Đổi tên trường hoặc thay đổi ý nghĩa trường có thể phá vỡ consumer ngay cả khi schema vẫn hợp lệ về mặt cú pháp. Cần xem xét cách client thực tế xử lý dữ liệu, kiểm thử SDK và phản hồi từ đối tác.

Trước khi loại bỏ một endpoint hoặc trường, nên có khoảng thời gian chuyển tiếp đủ dài, tài liệu migration và số liệu sử dụng cho biết consumer nào còn gọi phiên bản cũ. Nếu có consumer tham gia Pact, dùng kết quả Broker để bổ sung bằng chứng về những tổ hợp phiên bản đã được xác minh.

## 4. API bên thứ ba: kiểm soát phần tích hợp mà bạn sở hữu

Với API bên thứ ba, ứng dụng của bạn là consumer và nhà cung cấp bên ngoài là provider. Bạn thường không thể sửa mã server, chạy provider verification trong pipeline của vendor hoặc yêu cầu họ publish kết quả lên Pact Broker của bạn. Nhà cung cấp có thể có tài liệu OpenAPI, sandbox, bộ SDK, fixture hoặc môi trường kiểm thử riêng, nhưng mức độ hỗ trợ khác nhau.

Chiến lược phù hợp là kiểm tra chặt chẽ adapter/client do bạn sở hữu, kiểm soát kỳ vọng dựa trên tài liệu và dữ liệu kiểm thử đáng tin cậy, đồng thời chuẩn bị phát hiện thay đổi từ nhà cung cấp.

### 4.1. Đặt adapter làm ranh giới tích hợp

Không nên để mọi thành phần nghiệp vụ gọi trực tiếp SDK hoặc HTTP API của vendor. Hãy cô lập tích hợp trong một adapter/gateway của ứng dụng. Adapter chịu trách nhiệm:

- Tạo request đúng phương thức, URL, header và payload theo tài liệu vendor.
- Chuyển đổi response của vendor thành mô hình nội bộ ổn định.
- Chuẩn hóa timeout, retry, rate limit và lỗi có thể phục hồi.
- Quản lý xác thực, che dữ liệu nhạy cảm và ghi log có kiểm soát.
- Cách ly thay đổi của vendor khỏi logic nghiệp vụ còn lại.

Ví dụ, Payment Service dùng `AcquirerClient` để gọi cổng thanh toán. Các lớp nghiệp vụ chỉ biết `PaymentGateway` và kết quả nội bộ `PaymentResult`. Khi vendor đổi tên trường hoặc cấu trúc lỗi, nhóm có thể sửa adapter và kiểm thử tại một ranh giới tập trung.

### 4.2. Kiểm thử consumer-side contract cho request và response

Với API bên thứ ba, có thể dùng Pact mock server hoặc HTTP stub như WireMock/MockWebServer để kiểm tra cách client của bạn tương tác với một provider giả lập. Các test nên xác minh:

- Request đi đúng endpoint, phương thức, query, header và body.
- Token hoặc thông tin xác thực được truyền theo cách vendor yêu cầu mà không bị ghi vào log.
- Adapter đọc đúng response thành công và xử lý đúng các mã lỗi đã biết.
- Timeout, rate limit, response lỗi hoặc payload không hợp lệ được chuyển thành kết quả nội bộ có kiểm soát.
- Retry chỉ áp dụng cho thao tác và lỗi phù hợp; không tự động gửi lại thao tác có thể tạo giao dịch trùng lặp nếu chưa có idempotency key hoặc cơ chế bảo vệ.

Ví dụ dưới đây minh họa test adapter bằng MockWebServer. Test kiểm tra request mà ứng dụng của bạn gửi và cách adapter xử lý response mẫu:

```java
class AcquirerClientTest {

    private MockWebServer server;
    private AcquirerClient client;

    @BeforeEach
    void setUp() throws IOException {
        server = new MockWebServer();
        server.start();
        client = new AcquirerClient(server.url("/").toString(), "test-token");
    }

    @AfterEach
    void tearDown() throws IOException {
        server.shutdown();
    }

    @Test
    void sends_authorized_payment_request_and_maps_response() throws Exception {
        server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {
                  "transaction_ref": "tx-9001",
                  "state": "approved"
                }
                """));

        PaymentResult result = client.charge("order-42", 12500);

        RecordedRequest request = server.takeRequest();
        assertEquals("POST", request.getMethod());
        assertEquals("/v2/charges", request.getPath());
        assertEquals("Bearer test-token", request.getHeader("Authorization"));
        assertEquals("tx-9001", result.reference());
        assertEquals(PaymentStatus.APPROVED, result.status());
    }
}
```

Đây là consumer-side test cho adapter của bạn. Nó chứng minh client tạo request và xử lý response mẫu đúng như kỳ vọng đã mã hóa trong test. Nó **không** chứng minh server thật của vendor đang đáp ứng hợp đồng. Chỉ vendor hoặc môi trường kiểm thử do vendor kiểm soát mới có thể cung cấp bằng chứng provider verification tương ứng.

Nếu vendor công bố OpenAPI, có thể kiểm tra request/response fixture theo schema đó. Nếu có sandbox, chạy thêm một số smoke test an toàn với tài khoản kiểm thử và dữ liệu không có tác động tài chính hoặc nghiệp vụ thật. Không nên gọi endpoint production có side effect chỉ để xác minh contract trong mỗi lần build.

### 4.3. Quản lý fixture và dữ liệu ghi nhận

Khi tài liệu vendor không đầy đủ, nhóm có thể ghi nhận response từ sandbox hoặc từ các phiên kiểm thử được kiểm soát, sau đó lưu fixture đã loại bỏ thông tin nhạy cảm. Fixture nên có tên theo tình huống, ví dụ:

- `charge-approved.json`: giao dịch được chấp nhận.
- `charge-declined.json`: giao dịch bị từ chối theo quy tắc nghiệp vụ.
- `rate-limited.json`: vendor trả về giới hạn tốc độ.
- `invalid-request.json`: vendor từ chối payload không hợp lệ.

Không đưa access token, số thẻ, thông tin cá nhân, địa chỉ hoặc dữ liệu khách hàng thật vào repository. Hãy thay thế bằng giá trị giả, kiểm tra lịch sử fixture trước khi commit và giới hạn quyền truy cập vào log kiểm thử.

Fixture phải phản ánh tài liệu hoặc hành vi vendor đã quan sát được và cần ghi lại nguồn, ngày ghi nhận, phiên bản API cùng tình huống tương ứng. Một fixture cũ không tự trở thành hợp đồng chính thức; nếu vendor thay đổi mà fixture không được cập nhật, test có thể tiếp tục xanh trong khi tích hợp thực tế đã hỏng.

### 4.4. Phát hiện drift và thay đổi từ vendor

Vì bạn không kiểm soát provider, cần bổ sung cơ chế nhận biết thay đổi:

- Theo dõi changelog, thông báo deprecation, phiên bản SDK và đặc tả API của vendor.
- Chạy smoke test định kỳ trên sandbox khi vendor cung cấp môi trường này.
- Theo dõi tỷ lệ lỗi, timeout, response code lạ và lỗi parse payload ở production.
- Lưu log có correlation ID và tên operation, đồng thời che token và dữ liệu nhạy cảm.
- Có cơ chế tắt tích hợp, chuyển sang xử lý dự phòng hoặc đưa giao dịch vào hàng chờ khi vendor gặp sự cố.

Contract test phía consumer giảm lỗi do client của bạn tạo request sai hoặc xử lý response sai. Smoke test, giám sát và thông báo của vendor giúp phát hiện drift ở hệ thống bên ngoài. Hai nhóm bằng chứng này bổ sung cho nhau.

## 5. Ma trận lựa chọn chiến lược

Bảng sau tóm tắt cách bắt đầu theo quyền sở hữu và khả năng phối hợp:

| Loại API | Ai sở hữu provider? | Hợp đồng nền tảng | Kiểm thử nên ưu tiên | Cách chia sẻ/phối hợp |
|---|---|---|---|---|
| Nội bộ | Tổ chức của bạn | Pact contract hoặc contract SCC | Consumer test và provider verification trên ứng dụng thật | Pact Broker với version/branch/environment; hoặc stub artifact qua kho Maven |
| Công khai | Tổ chức của bạn | OpenAPI/AsyncAPI được công bố và quản lý phiên bản | Provider contract test, schema/conformance test, kiểm thử SDK và tương thích ngược | Tài liệu và changelog công khai; Pact với đối tác đã biết nếu hai bên đồng ý |
| Bên thứ ba | Nhà cung cấp bên ngoài | Đặc tả, tài liệu hoặc cam kết API của vendor | Consumer-side test cho adapter, fixture/schema validation, sandbox smoke test và monitoring | Theo dõi changelog/vendor portal; quản lý fixture và phiên bản phụ thuộc nội bộ |

Có thể dùng cây quyết định ngắn sau để chọn hướng triển khai:

```mermaid
flowchart TD
    A[Phân loại API và xác định quyền sở hữu provider] --> B{Bạn có kiểm soát provider?}
    B -->|Có| C{Consumer có nhiều nhóm độc lập?}
    C -->|Có| D[Pact consumer-driven và Broker]
    C -->|Không hoặc provider sở hữu contract| E[Spring Cloud Contract hoặc contract test tích hợp]
    D --> F[Provider verification và cổng tương thích CI/CD]
    E --> F
    B -->|Không| G[API bên thứ ba]
    G --> H[Adapter + consumer-side contract test]
    H --> I{Có sandbox hoặc schema chính thức?}
    I -->|Có| J[Schema validation và smoke test an toàn]
    I -->|Không| K[Fixture có nguồn gốc và kiểm soát drift]
    J --> L[Monitoring và quy trình ứng phó thay đổi]
    K --> L
```

Một hệ thống có thể chứa cả ba loại API. Ví dụ, Order Service tiêu thụ API nội bộ của Inventory Service, công bố API công khai cho đối tác và gọi cổng thanh toán bên thứ ba. Hãy chọn chiến lược riêng cho từng ranh giới; không cần ép toàn bộ hệ thống vào một công cụ hoặc một quy trình phát hành.

## 6. Tổ chức dữ liệu và môi trường kiểm thử

Chiến lược hợp đồng chỉ đáng tin cậy khi trạng thái dữ liệu và môi trường kiểm thử được kiểm soát. Điều này đặc biệt quan trọng với các tương tác có trạng thái như tồn kho, tài khoản, đơn hàng và thanh toán.

Với API nội bộ và API công khai do bạn sở hữu:

- Dùng provider state hoặc fixture để tạo dữ liệu trước mỗi interaction.
- Dùng database/schema riêng cho test hoặc transaction rollback khi phù hợp.
- Đặt ID dành riêng cho test, làm cho state handler có thể chạy lặp lại và dọn dữ liệu sau test.
- Không phụ thuộc vào thứ tự chạy test hoặc dữ liệu do một pipeline khác tạo.
- Dùng cấu hình môi trường kiểm thử tách biệt với production; không đưa secret thật vào contract artifact.

Với API bên thứ ba:

- Dùng sandbox và credential riêng do vendor cấp nếu có.
- Tách test không có side effect khỏi smoke test có gọi dịch vụ ngoài.
- Không chạy lại thao tác tạo giao dịch nếu không có cơ chế idempotency an toàn.
- Che thông tin xác thực và dữ liệu nhạy cảm trong fixture, log, trace và báo cáo CI.
- Kiểm soát rate limit để pipeline không làm gián đoạn sandbox hoặc tài khoản kiểm thử.

Không nên dùng chung một bộ dữ liệu mutable cho nhiều test song song. Nếu hai interaction cùng cập nhật một tài khoản hoặc SKU, kết quả có thể phụ thuộc vào thứ tự chạy. Hãy tạo dữ liệu riêng theo test hoặc reset trạng thái về một fixture xác định.

## 7. Kết nối chiến lược với CI/CD

Pipeline nên phản ánh mức độ kiểm soát của từng loại API.

### API nội bộ

Ở consumer pipeline, chạy contract test, publish Pact hoặc lấy stub SCC đúng phiên bản và gắn artifact với commit/build. Ở provider pipeline, chạy provider verification hoặc test do SCC sinh trên ứng dụng đang build. Trước triển khai, kiểm tra các tổ hợp phiên bản được hỗ trợ. Khi triển khai thành công, ghi nhận phiên bản vào môi trường tương ứng để đánh giá lần sau dựa trên trạng thái thực tế.

### API công khai

Ở provider pipeline, kiểm tra đặc tả OpenAPI/AsyncAPI, phát hiện thay đổi không tương thích, chạy contract/conformance test trên ứng dụng Spring và kiểm thử các SDK hoặc client mẫu. Pull request thay đổi API cần nêu tác động đến consumer, kế hoạch versioning và thời gian deprecation nếu có. Với đối tác đã tham gia Pact, chạy thêm verification cho các hợp đồng được chia sẻ.

### API bên thứ ba

Ở mọi build, chạy unit test và consumer-side adapter test với mock server/fixture để xác minh request và response mapping. Chỉ chạy sandbox smoke test ở pipeline hoặc lịch riêng có credential phù hợp, giới hạn tần suất và tránh side effect. Theo dõi vendor changelog và metric production để phát hiện thay đổi ngoài phạm vi test tự động.

Không nên coi một consumer-side test xanh là bằng chứng toàn bộ tích hợp bên thứ ba đang hoạt động. Test đó chỉ chứng minh adapter phù hợp với kỳ vọng đã mô tả. Cần thêm sandbox, giám sát và quy trình xử lý sự cố để đánh giá provider thật.

## 8. Những sai lầm khi chọn chiến lược

**Dùng Pact cho mọi API mà không xét quyền sở hữu.** Pact có thể mô tả kỳ vọng consumer, nhưng nếu provider bên thứ ba không tham gia xác minh, việc publish contract không khiến vendor tự động kiểm thử server của họ. Hãy dùng Pact mock server để kiểm tra client của bạn và diễn đạt đúng giới hạn của bằng chứng.

**Cho rằng OpenAPI thay thế toàn bộ contract test.** Schema mô tả cấu trúc và một phần giao thức. Nó không tự kiểm tra mọi quy tắc nghiệp vụ, quyền truy cập, trạng thái dữ liệu hoặc hành vi lỗi. Cần chạy test trên ứng dụng thật.

**Để API công khai phụ thuộc hoàn toàn vào consumer-driven contract.** Bạn có thể không biết tất cả consumer hoặc không nhận được Pact từ họ. Provider phải duy trì schema, chính sách tương thích và bộ kiểm thử độc lập.

**Để nhiều dịch vụ nội bộ chia sẻ contract không có chủ sở hữu.** Mỗi contract cần người chịu trách nhiệm review và cập nhật. Nếu không, thay đổi sẽ làm test thất bại nhưng không rõ nhóm nào quyết định sửa.

**Kiểm thử API bên thứ ba bằng fixture không có nguồn gốc.** Response giả định có thể không giống vendor thật. Fixture nên dựa trên tài liệu chính thức hoặc dữ liệu sandbox đã làm sạch, kèm phiên bản và ngày ghi nhận.

**Gọi API production trong mọi lần build.** Việc này có thể tạo giao dịch thật, tiêu tốn quota, lộ dữ liệu hoặc khiến pipeline phụ thuộc vào tình trạng mạng. Hãy dùng mock/stub cho kiểm thử thường xuyên và giới hạn smoke test ở môi trường an toàn.

**Không có chính sách khi hợp đồng thay đổi.** Test thất bại chỉ là tín hiệu. Nhóm cần xác định ai đánh giá thay đổi, khi nào cập nhật consumer, cách deprecate và điều kiện cho phép phát hành.

## 9. Quy trình ra quyết định và triển khai

Khi nhận một yêu cầu tích hợp mới hoặc đánh giá lại API hiện tại, có thể thực hiện theo trình tự:

1. **Vẽ ranh giới giao tiếp.** Ghi rõ service gọi, service nhận, giao thức, operation và dữ liệu đi qua.
2. **Xác nhận quyền sở hữu.** Xác định nhóm nào sở hữu provider, ai có thể thay đổi server và ai có quyền quyết định phiên bản.
3. **Đánh giá consumer.** Liệt kê các consumer đã biết, mức độ quan trọng và khả năng tham gia kiểm thử. Với API công khai, ghi nhận rằng có thể tồn tại consumer chưa biết.
4. **Chọn nguồn hợp đồng.** Dùng Pact khi cần ghi nhận kỳ vọng riêng của consumer; dùng SCC khi provider quản lý contract và phát hành stub; dùng OpenAPI/AsyncAPI làm đặc tả công khai; với API bên thứ ba, dựa vào tài liệu vendor cùng contract test ở adapter.
5. **Xác định bằng chứng có thể thu thập.** Quyết định test nào chạy trên client, test nào chạy trên provider, có sandbox hay không, và phần nào chỉ có thể giám sát sau triển khai.
6. **Cô lập trạng thái.** Chuẩn bị provider state, fixture, database và credential phù hợp với loại API.
7. **Gắn vào pipeline.** Chạy test ở thời điểm phù hợp, gắn contract/stub/verification với phiên bản và thiết lập cổng phát hành tương ứng với rủi ro.
8. **Quy định xử lý thay đổi.** Nêu người sở hữu contract, cách review breaking change, thời gian chuyển đổi và cách phát hiện drift.

Ví dụ, khi Order Service bắt đầu tích hợp với một nhà cung cấp thanh toán mới, nhóm có thể tạo `PaymentGateway` interface và `AcquirerClient` adapter; dùng MockWebServer kiểm tra request/response; xác thực fixture theo tài liệu vendor; chạy sandbox smoke test cho giao dịch thử nghiệm; đồng thời theo dõi tỷ lệ lỗi và thay đổi API sau triển khai. Nếu sau này Payment Service gọi một Fraud Service nội bộ do nhóm khác sở hữu, ranh giới đó có thể dùng Pact để hai nhóm xác minh độc lập trước khi triển khai.

## 10. Checklist lựa chọn

Trước khi chốt chiến lược cho một API, hãy xác nhận:

- [ ] Đã phân biệt API nội bộ, API công khai do mình cung cấp và API bên thứ ba do tổ chức khác cung cấp.
- [ ] Đã xác định consumer, provider và chủ sở hữu của từng bên.
- [ ] Đã biết có thể chạy provider verification hay chỉ có thể kiểm thử phía consumer.
- [ ] Đã chọn nguồn hợp đồng phù hợp: Pact, Spring Cloud Contract, OpenAPI/AsyncAPI hoặc tài liệu vendor.
- [ ] Đã xác định tương tác và trường dữ liệu mà consumer thực sự phụ thuộc.
- [ ] Đã chuẩn bị dữ liệu cô lập, provider state, fixture hoặc sandbox phù hợp.
- [ ] Đã gắn contract, stub và kết quả xác minh với phiên bản có thể truy vết.
- [ ] Đã định nghĩa cách phát hiện breaking change, deprecation và drift.
- [ ] Đã bảo vệ credential, dữ liệu khách hàng và tránh side effect không an toàn trong CI.
- [ ] Đã nêu rõ giới hạn của bằng chứng kiểm thử và cơ chế giám sát sau triển khai.

Chiến lược tốt bắt đầu từ quyền sở hữu và khả năng phối hợp giữa hai phía. Với API nội bộ, có thể xác minh cả consumer lẫn provider và dùng Broker hoặc stub artifact để điều phối phát hành. Với API công khai, provider cần công bố schema, kiểm soát tương thích và hỗ trợ consumer nâng cấp. Với API bên thứ ba, nhóm tập trung kiểm soát adapter, kiểm thử request/response theo bằng chứng sẵn có và phát hiện thay đổi từ vendor. Kết hợp đúng các lớp kiểm thử này giúp giảm lỗi tích hợp mà vẫn phản ánh trung thực điều tổ chức có thể kiểm soát.
