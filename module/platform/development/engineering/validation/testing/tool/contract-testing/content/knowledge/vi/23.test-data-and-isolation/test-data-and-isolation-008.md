# Giữ dữ liệu cá nhân và thông tin xác thực ngoài artifact hợp đồng

Pact và Spring Cloud Contract (SCC) giúp các đội Java/Spring mô tả tương tác consumer cần, xác minh provider và tạo stub để kiểm thử. Contract thường chứa request/response mẫu, header, message payload, matcher và metadata. Những giá trị đó có thể được lưu trong Pact JSON, stub mapping, JAR, báo cáo CI hoặc Pact Broker.

Vì vậy, **artifact hợp đồng phải chứa đủ dữ liệu để mô tả tương tác, nhưng không được trở thành nơi lưu dữ liệu cá nhân thật hoặc thông tin xác thực có giá trị sử dụng**. Một email khách hàng, số điện thoại, địa chỉ, access token, cookie phiên hoặc API key vô tình được ghi vào Pact có thể lan sang repository, artifact repository, Broker, cache CI và máy của nhiều consumer.

Bài học tập trung vào cách giữ dữ liệu cá nhân (PII) và credentials bên ngoài contract artifacts trong quy trình contract testing Java/Spring. Trọng tâm gồm synthetic data, data minimization, matcher, test identity, secret management, log/artifact hygiene, quyền truy cập và xử lý khi phát hiện rò rỉ. Nguyên tắc áp dụng cho Pact, Pact Broker, Spring Cloud Contract, Stub Runner và các pipeline CI/CD liên quan.

## 1. Contract artifact có thể lưu những gì?

Một Pact file thường mô tả consumer, provider, interactions và ví dụ request/response hoặc message. Stub mappings của Spring Cloud Contract cũng có thể chứa URL, headers, body mẫu và response. Ví dụ:

```json
{
  "request": {
    "method": "POST",
    "path": "/api/reservations",
    "headers": {
      "Content-Type": "application/json"
    },
    "body": {
      "customerEmail": "customer.one@example.test",
      "reservationId": "res-test-801"
    }
  },
  "response": {
    "status": 201,
    "body": {
      "reservationId": "res-test-801",
      "status": "RESERVED"
    }
  }
}
```

Các giá trị trên là dữ liệu tổng hợp. Nếu developer thay chúng bằng request copy từ production, artifact có thể chứa dữ liệu của một người thật hoặc thông tin nội bộ nhạy cảm.

Những nơi dễ vô tình lưu dữ liệu:

- Pact JSON được ghi ra thư mục build.
- Groovy/YAML contract source và fixture.
- Stub mapping hoặc stub JAR do SCC sinh.
- Test report, assertion failure và HTTP wire log.
- CI artifacts, cache, workspace và build scan.
- Pact Broker hoặc Maven repository.
- Snapshot, trace, screenshot và file debug.
- Exception message có chứa request/response body.
- Consumer/provider test code, commit history và pull request.

**Contract artifact là dữ liệu được lưu trữ và phân phối**, không phải vùng nhớ tạm chỉ tồn tại trong test. Hãy thiết kế ví dụ sao cho nếu Pact JSON được chia sẻ với consumer team hoặc lưu nhiều năm, nội dung vẫn an toàn.

## 2. Phân biệt dữ liệu cá nhân, dữ liệu nhạy cảm và credentials

PII là dữ liệu có thể nhận diện một người trực tiếp hoặc khi kết hợp với thông tin khác. Tùy quy định và bối cảnh, các trường sau có thể là dữ liệu cá nhân:

- Họ tên, email, số điện thoại.
- Địa chỉ nhà, vị trí, ngày sinh.
- Số tài khoản, mã khách hàng, mã định danh.
- Nội dung ghi chú hoặc message do người dùng nhập.
- IP address, device identifier và dữ liệu hành vi.
- Ảnh, tài liệu hoặc nội dung hỗ trợ có thông tin nhận diện.

Dữ liệu nhạy cảm có thể bao gồm thông tin sức khỏe, tài chính, sinh trắc học, thông tin xác thực, dữ liệu nội bộ hoặc dữ liệu thuộc nhóm được bảo vệ theo chính sách/pháp luật áp dụng. Phân loại chính xác phụ thuộc bối cảnh và quy định của tổ chức.

**Credentials** là thông tin có thể cấp quyền truy cập hoặc chứng minh danh tính:

- Password và password hash có thể bị lạm dụng.
- API key, access token, refresh token.
- OAuth client secret, private key, signing key.
- Session cookie, CSRF token, authorization code.
- Database password, broker credential, cloud access key.
- Certificate hoặc secret dùng để ký/xác thực message.

Không phải mọi identifier đều là secret, nhưng identifier có thể trở thành PII khi nối với hệ thống khác. UUID ngẫu nhiên trong contract fixture thường an toàn hơn customer ID production; tuy vậy, nếu UUID đó được sao chép từ một record thật, nó vẫn có thể cho phép truy vết dữ liệu cá nhân.

| Nhóm dữ liệu | Ví dụ | Cách xử lý trong contract |
|---|---|---|
| Cấu trúc giao thức | HTTP method, path, tên field | Có thể mô tả nếu không tiết lộ thông tin nội bộ cần bảo vệ |
| Dữ liệu tổng hợp | `customer@example.test`, `res-test-801` | Dùng trong phạm vi tối thiểu cần thiết |
| Dữ liệu cá nhân thật | Email/địa chỉ khách hàng | Không đưa vào artifact |
| Credentials thật | Bearer token, API key, cookie | Không đưa vào artifact |
| Secret test có thể dùng lại | Test password/token cố định | Tránh; dùng identity/credential ngắn hạn ở runtime |
| Metadata nội bộ nhạy cảm | Hostname private, tenant ID, account number | Đánh giá cần thiết; thay bằng giá trị giả nếu không ảnh hưởng contract |

Một nguyên tắc thực tế: **nếu consumer không cần giá trị thật để hiểu tương tác, đừng lưu giá trị thật**.

## 3. Không dùng bản sao production làm contract fixture

Cách nhanh nhưng nguy hiểm là lấy request/response thành công từ production logs rồi dán vào Pact hoặc SCC contract. Dữ liệu đó có thể chứa tên, email, số điện thoại, access token, account number hoặc nội dung do người dùng nhập.

Ngay cả khi che tên nhưng giữ email, số điện thoại hoặc account identifier, dữ liệu vẫn có thể nhận diện cá nhân. Xóa một số ký tự cũng không bảo đảm an toàn: ngày giao dịch, mã bưu chính, tuổi và một loại dịch vụ hiếm khi kết hợp lại có thể nhận diện người.

Vì vậy, **masking đơn giản không tự động biến production data thành synthetic data**.

Không copy production payload vào:

- Contract source hoặc test fixture.
- Issue/PR comment, chat, email hoặc wiki.
- CI variables được in ra log.
- Test snapshot và failure attachment.
- Stub artifact hoặc Pact Broker.

Nếu cần hiểu shape của production payload, dùng schema/documentation đã làm sạch hoặc một mẫu mới được tạo theo cấu trúc tương đương.

## 4. Dùng synthetic data có chủ đích

Synthetic data là dữ liệu được tạo cho kiểm thử, không đại diện cho record cá nhân thật. Nó nên có hình dạng và giá trị hợp lệ đủ để consumer/provider thực hiện tương tác.

Ví dụ fixture an toàn:

```json
{
  "customer": {
    "customerId": "cust-test-801",
    "displayName": "Test Customer One",
    "email": "customer.one@example.test"
  },
  "reservation": {
    "reservationId": "res-test-801",
    "sku": "SKU-TEST-801",
    "quantity": 2
  }
}
```

Domain `example.test` dành cho ví dụ/test và không nên trỏ tới mailbox khách hàng thật. Với số điện thoại, địa chỉ, ngày sinh và định danh khác, dùng bộ giá trị test do tổ chức phê duyệt hoặc generator tạo ra; đừng tự chọn một số có thể thuộc về người thật.

Synthetic data cần đáp ứng:

- **Không bắt nguồn từ record thật.** Không chỉ thay tên trong bản sao production.
- **Đủ hợp lệ theo domain.** Ví dụ email đúng format, currency code hợp lệ, quantity trong range.
- **Không chứa secret có thể dùng.** Token mẫu chỉ có ý nghĩa minh họa và không được chấp nhận ở môi trường nào.
- **Có tính lặp lại.** Fixture ổn định giúp test dễ debug và Pact diff ít nhiễu.
- **Không gây tác động bên ngoài.** Email/phone giả không được gửi tới người thật; test adapter nên chặn outbound delivery.
- **Có thể phân biệt với production.** Dùng prefix/namespace như `test-` hoặc reserved domain.

### 4.1. Tạo fixture có thể lặp lại

Ví dụ Java:

```java
final class ContractFixtures {

    static ReservationRequest reservationRequest() {
        return new ReservationRequest(
            "cust-test-801",
            "customer.one@example.test",
            "SKU-TEST-801",
            2
        );
    }

    private ContractFixtures() {}
}
```

Đây là fixture minh họa. Các giá trị được tạo riêng cho contract test, không đọc database production hoặc log. Có thể dùng factory/builder để mỗi test có namespace riêng khi cần chạy song song.

Không tạo fixture bằng cách gọi API production rồi thay một vài field. Không để generator truy vấn customer table thật để tìm một record “đại diện”.

### 4.2. Dữ liệu tổng hợp vẫn cần kiểm soát

Synthetic data không có nghĩa mọi giá trị đều vô hại. Fixture có thể vô tình dùng số điện thoại thật, email thật hoặc một secret test có quyền truy cập môi trường dùng chung. Duy trì một bộ reserved test values và kiểm tra fixture mới theo policy.

## 5. Data minimization: chỉ giữ field consumer thực sự cần

Contract test mô tả tương tác cần thiết cho consumer. Không nên đưa toàn bộ object domain vào artifact chỉ vì DTO có nhiều field.

Giả sử consumer chỉ cần biết reservation ID và status:

```json
{
  "reservationId": "res-test-801",
  "status": "RESERVED"
}
```

Không cần thêm tên khách hàng, địa chỉ, ngày sinh, ghi chú, email, access token hoặc dữ liệu thanh toán nếu consumer không sử dụng chúng.

Data minimization có ba lợi ích:

1. Giảm nguy cơ lộ PII/secret trong artifact và log.
2. Contract tập trung vào cam kết thực sự của consumer, ít coupling với implementation.
3. Giảm thay đổi không cần thiết khi provider thêm field nội bộ.

Không bỏ field có ý nghĩa nghiệp vụ chỉ để làm contract nhỏ hơn. Hãy giữ đúng những field, header và semantics mà consumer phụ thuộc, nhưng không mở rộng payload sang dữ liệu không liên quan.

### 5.1. Không biến contract thành snapshot của cả response

Nếu API trả về 40 field nhưng consumer chỉ đọc 3 field, contract nên mô tả tương tác cần thiết và dùng matching rules thích hợp. Snapshot toàn bộ response có thể vô tình lưu PII, đồng thời làm test fail khi provider thêm metadata không liên quan.

Cách thiết kế matcher cần phản ánh đúng mức cam kết: exact match cho giá trị mà consumer cần cố định, type/regex matcher cho phần chỉ cần đúng định dạng hoặc kiểu.

## 6. Dùng matcher thay cho giá trị production

Pact hỗ trợ matching rules để mô tả kiểu/định dạng/range thay vì yêu cầu một giá trị cụ thể giống production. Ví dụ consumer chỉ cần email có định dạng phù hợp, không cần email thật:

```java
@Pact(consumer = "OrderService", provider = "CustomerService")
RequestResponsePact customerLookup(PactDslWithProvider builder) {
    return builder
        .given("a test customer exists")
        .uponReceiving("a request for a customer profile")
        .path("/api/customers/cust-test-801")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("customerId", "cust-test-801")
            .stringMatcher(
                "email",
                "[a-z0-9._%+-]+@example\\.test",
                "customer.one@example.test"
            ))
        .toPact();
}
```

Ví dụ dùng Pact JVM DSL theo phong cách minh họa; imports, annotation và API cụ thể cần phù hợp phiên bản Pact JVM. Giá trị example vẫn được ghi vào Pact file, nhưng nó là email tổng hợp ở domain test. Matcher không phải lý do để dùng một email production.

Với ngày giờ, UUID hoặc mã định dạng, dùng matcher nếu consumer chỉ cần cấu trúc hợp lệ. Nếu consumer cần một giá trị cụ thể để kiểm tra logic, chọn giá trị synthetic cố định.

### 6.1. Matcher không xóa dữ liệu nhạy cảm đã ghi

Nếu request example có `Authorization: Bearer real-token`, thêm regex matcher sau đó không bảo đảm token đã biến mất khỏi file, lịch sử Git hoặc Broker. **Matcher chỉ thay đổi quy tắc so khớp; nó không phải công cụ redaction.**

Hãy ngăn giá trị thật đi vào contract ngay từ đầu. Nếu đã bị lưu, cần xử lý artifact/history theo quy trình incident và rotate credential.

## 7. Giữ credentials ngoài contract source và Pact artifact

Một contract có thể cần mô tả rằng request có header Authorization. Nó không cần chứa access token thật.

Ví dụ minh họa với token placeholder vô hiệu:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact getStock(PactDslWithProvider builder) {
    return builder
        .given("SKU-TEST-801 is available")
        .uponReceiving("a stock lookup with authorization")
        .path("/api/stock/SKU-TEST-801")
        .method("GET")
        .headers(Map.of(
            "Authorization", "Bearer contract-test-token"
        ))
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-TEST-801")
            .integerType("availableQuantity", 5))
        .toPact();
}
```

`contract-test-token` là giá trị giả để minh họa header shape, không phải credential có thể đăng nhập. Pact artifact có thể lưu giá trị này; điều đó chỉ chấp nhận được khi nó không có quyền truy cập và không trùng với token thật ở bất kỳ môi trường nào.

Nếu contract cần kiểm tra header chỉ có scheme/token shape, dùng matcher phù hợp với giá trị example giả. Không dùng production JWT rồi kỳ vọng regex che được phần token.

### 7.1. Tách contract assertion khỏi security test

Contract có thể cần xác nhận consumer gửi Authorization header. Nhưng các thuộc tính sau thường cần security/integration tests riêng:

- Token được issuer tin cậy ký.
- Chữ ký, audience, issuer và expiry được xác minh.
- Scope/role được kiểm tra.
- Người dùng chỉ truy cập tài nguyên được phép.
- Token hết hạn hoặc bị thu hồi bị từ chối.
- Cookie/session được bảo vệ theo chính sách.

Một token giả trong Pact không chứng minh security policy hoạt động. Ngược lại, không nên đưa secret thật vào Pact chỉ để chứng minh authentication.

## 8. Dùng test identity và test auth riêng

Provider verification có thể chạy với một identity dành riêng cho contract tests. Có một số cách:

- Test security configuration chỉ được bật trong profile test.
- Local test identity provider hoặc mock authorization server.
- Token giả có chữ ký từ key tạm thời do test tạo.
- Test principal được inject qua adapter test có kiểm soát.
- Credential ngắn hạn được cấp trong CI runtime nếu cần kiểm thử integration thật.

Không được làm production security yếu đi để contract tests chạy. Ví dụ không thêm bypass chung như `permitAll()` vào cấu hình được đóng gói cho production.

Ví dụ Spring Security profile test:

```java
@TestConfiguration
@Profile("contract-test")
class ContractTestSecurityConfiguration {

    @Bean
    SecurityFilterChain contractTestSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(jwt -> {}))
            .build();
    }
}
```

Đây chỉ là khung minh họa; cấu hình decoder/JWK và test identity cần được thiết lập trong môi trường test. Nếu dùng JWT, có thể tạo keypair tạm thời cho job, phát token có claim tổng hợp và cấu hình provider test tin cậy public key tương ứng. Private key không được ghi vào Pact, stub hoặc test report.

### 8.1. Credential runtime không được trở thành build artifact

Một secret có thể cần thiết để CI truy cập Broker hoặc repository riêng. Hãy cấp nó vào process test qua secret manager/environment injection và giới hạn phạm vi job. Không ghi secret vào:

- Pact JSON.
- Stub mapping/JAR.
- Test resource hoặc source code.
- Maven/Gradle build file.
- Docker image layer.
- Test report hoặc command output.
- Build cache có thể chia sẻ rộng.
- Application log hoặc exception.

Không dump toàn bộ environment variables khi debug. Các biến như `PACT_BROKER_TOKEN`, `AWS_SECRET_ACCESS_KEY`, `DB_PASSWORD` có thể bị lộ trong một log tưởng như vô hại.

## 9. Cấu hình secret cho Pact Broker trong CI

Consumer/provider CI có thể cần token để publish Pact, fetch contract hoặc publish verification results. Ví dụ:

```text
PACT_BROKER_BASE_URL = https://pact-broker.example.test
PACT_BROKER_TOKEN    = injected by CI secret manager
```

Tên biến phụ thuộc toolchain. Giá trị token thực được lưu trong secret store của CI hoặc vault, không trong repository.

Một pipeline nên:

1. Lấy credential ở runtime từ secret manager.
2. Chỉ cấp cho job cần truy cập Broker.
3. Dùng quyền tối thiểu: consumer publish Pact cho ứng dụng của mình; provider đọc Pact và publish verification result; quản trị metadata dùng identity riêng.
4. Mask/redact secret trong log.
5. Không truyền secret qua command line nếu process list/logging có thể lộ.
6. Không lưu token trong artifact hoặc cache.
7. Thu hồi/rotate credential khi job hoặc nhân sự không còn cần.
8. Tách credential production khỏi test job chạy code từ pull request không tin cậy.

Nếu dùng fork PR, không cấp secrets có quyền publish hoặc deploy cho code bên ngoài trust boundary. Có thể chạy consumer tests không cần secret trước, rồi chỉ publish từ trusted branch/runner.

### 9.1. Credential và quyền Broker

Không phải mọi job cần token admin. Tách các quyền:

| Job/identity | Quyền tối thiểu theo mục đích |
|---|---|
| Consumer CI | Publish Pact cho consumer pacticipant được quản lý |
| Provider verification CI | Đọc Pact cần verify và publish provider result |
| Deployment CI | `can-i-deploy`, record deployment theo quyền được cấp |
| Pacticipant administrator | Tạo/cập nhật metadata pacticipant |
| Developer local | Quyền đọc/ghi theo vai trò, ưu tiên credential cá nhân |

Tên role cụ thể tùy cách triển khai Pact Broker. Nguyên tắc là một consumer build không nên có quyền xóa Pact hoặc đổi main branch của mọi ứng dụng.

## 10. Dữ liệu test không nên lấy từ production để “giống thật”

Một số nhóm cho rằng contract chỉ đáng tin khi dùng customer record thật. Điều này không đúng. Contract cần thể hiện **shape, matching behavior và semantics** của tương tác, không cần danh tính thật.

Nếu cần bao phủ trường hợp hiếm:

- Tạo synthetic fixture có cùng kiểu, độ dài, range và quan hệ dữ liệu.
- Tạo trường hợp boundary như chuỗi Unicode, ký tự escape, null/absent, số lớn/nhỏ.
- Dùng factory để tạo dữ liệu có quan hệ nhất quán.
- Dùng property-based tests cho miền giá trị rộng.
- Dùng schema/metadata đã được làm sạch để xây fixture.
- Nếu bắt buộc dùng dữ liệu dẫn xuất từ production theo quy trình được phê duyệt, phải đánh giá re-identification, giảm dữ liệu, kiểm soát truy cập và thời hạn lưu; không tự ý copy vào contract artifact.

**Masking không giống synthetic generation.** Thay tên bằng “Customer 1” nhưng giữ ngày sinh, địa chỉ và mã giao dịch có thể vẫn nhận diện được người. Với contract artifact, lựa chọn mặc định là synthetic data được tạo mới.

## 11. Dữ liệu tổng hợp cho message contracts

Event payload thường có nhiều field hơn HTTP request và có thể chứa thông tin cá nhân:

```json
{
  "eventType": "CustomerAddressChanged",
  "eventVersion": 1,
  "eventId": "evt-test-801",
  "customerId": "cust-test-801",
  "address": {
    "line1": "10 Test Street",
    "city": "Test City",
    "postalCode": "00000"
  },
  "changedAt": "2026-12-12T10:30:00Z"
}
```

Ví dụ sử dụng địa chỉ giả, không phải địa chỉ của khách hàng. Nếu consumer chỉ cần biết một address change đã xảy ra, có thể không cần lưu đầy đủ địa chỉ trong Pact message; chỉ giữ field tối thiểu mà handler dùng.

Nếu cần kiểm thử địa chỉ Unicode, ký tự đặc biệt hoặc độ dài tối đa, tạo chuỗi synthetic có đặc tính tương đương. Không copy địa chỉ thật để kiểm tra encoding.

### 11.1. Tránh dữ liệu nhạy cảm trong event metadata

Ngoài body, cần kiểm tra:

- Kafka headers hoặc AMQP headers.
- Correlation ID, trace ID và baggage.
- Tenant ID, customer ID.
- Partition key và routing key.
- Message key.
- Schema registry subject metadata.
- Error/dead-letter headers.

Một trace/baggage field có thể chứa email hoặc account ID dù JSON body đã được làm sạch. Contract artifacts và logs cần được kiểm tra cả header/envelope.

## 12. Dữ liệu cá nhân trong URL và header

PII có thể xuất hiện ngoài body:

```http
GET /api/customers/customer.one@example.test
Authorization: Bearer contract-test-token
X-Customer-Name: Test Customer
Cookie: SESSION=invalid-test-session
```

Không đưa email hoặc account number thật vào path/query nếu có thể dùng synthetic identifier. URL thường xuất hiện trong access logs, proxy logs, trace và metric labels.

Một số header cần chú ý:

| Header | Nguy cơ | Cách xử lý |
|---|---|---|
| `Authorization` | Bearer/API token | Token giả vô hiệu hoặc matcher; secret runtime riêng |
| `Cookie` / `Set-Cookie` | Session ID, CSRF token | Placeholder vô hiệu, không dùng session thật |
| `X-API-Key` | API key | Không ghi key thật; kiểm tra presence/format riêng |
| `X-User-Email` | PII | Email tổng hợp hoặc bỏ nếu consumer không cần |
| `X-Tenant-Id` | Có thể nhận diện tenant | Dùng test tenant namespace |
| `traceparent` / baggage | Có thể chứa context nhạy cảm | ID giả, không nhúng PII vào baggage |
| `Location` | URL có ID nhạy cảm | Dùng resource identifier tổng hợp |

Không phải header nào cũng cần đưa vào contract. Giữ đúng những header consumer thực sự phụ thuộc.

## 13. Không lưu secret trong response example hoặc stub mapping

Credentials không chỉ nằm trong request. Một endpoint có thể trả token, reset link, one-time password hoặc session cookie. Nếu consumer thực sự cần kiểm tra response có token, hãy dùng **giá trị giả** trong contract artifact và kiểm thử semantics/cryptography ở test riêng.

Ví dụ response mẫu vô hiệu:

```json
{
  "accessToken": "contract-test-access-token",
  "tokenType": "Bearer",
  "expiresIn": 60
}
```

Đây không phải token thật; nó không được chấp nhận bởi hệ thống nào. Contract chỉ cần chứng minh response có field và shape cần thiết. Nếu consumer cần kiểm tra JWT claims/signature, tạo token ephemeral trong security integration test thay vì lưu private key hoặc production token vào Pact.

Stub mapping cũng có thể chứa header response, cookie hoặc body. Trước khi publish stub JAR, kiểm tra các trường đó như kiểm tra Pact JSON.

## 14. Cô lập dữ liệu và credential giữa các môi trường

Không dùng chung một bộ credential hoặc tenant giữa local, CI, staging và production.

| Môi trường | Dữ liệu | Credential |
|---|---|---|
| Local contract test | Synthetic fixture, database/container riêng | Test identity cục bộ vô hiệu |
| CI pull request | Synthetic fixture và ephemeral namespace | Không cấp secret production; hạn chế token theo trust |
| CI trusted branch | Synthetic fixture | Token ngắn hạn với quyền publish/fetch cần thiết |
| Staging integration | Dữ liệu tổng hợp hoặc dữ liệu được phê duyệt đã giảm thiểu | Secret staging riêng |
| Production | Dữ liệu thật theo nghiệp vụ | Credential production được quản lý riêng; không dùng trong contract test |

Tách namespace theo build/job giúp tránh test chạy song song ghi đè dữ liệu. Ví dụ thêm suffix run ID vào customerId/reservationId tổng hợp, nhưng không dùng run ID chứa username hoặc thông tin cá nhân.

Nếu cần kiểm tra dữ liệu trong môi trường staging, hãy ưu tiên dữ liệu synthetic và test account đã được phê duyệt. Không coi staging là nơi có thể tự do dùng dữ liệu production.

## 15. Spring Cloud Contract: giữ dữ liệu mẫu sạch

SCC Groovy/YAML contract có thể lưu request/response body và header values. Ví dụ Groovy:

```groovy
Contract.make {
    description "Read a synthetic customer profile"

    request {
        method GET()
        url("/api/customers/cust-test-801")
        headers {
            header(
                "Authorization",
                "Bearer contract-test-token"
            )
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "cust-test-801",
            email: "customer.one@example.test",
            displayName: "Test Customer One"
        )
    }
}
```

Tất cả dữ liệu đều là placeholder tổng hợp. Contract không chứa token thật. Tùy mục tiêu, matcher có thể kiểm tra định dạng header hoặc body thay vì exact value. Stub mapping sinh ra cũng phải giữ các giá trị giả đó.

### 15.1. Kiểm tra artifact sau generation

Một lỗi phổ biến là source contract đã sạch nhưng fixture/helper hoặc generated stub lại lấy giá trị từ environment. Không cho generator chèn secret vào body/header khi đóng gói.

Pipeline nên kiểm tra:

- Source contract.
- Generated test source nếu có fixture embedded.
- Stub mapping/JAR contents.
- Pact JSON.
- Test reports.
- Log output.
- Build artifact metadata.

Đây là bước kiểm soát rò rỉ, không phải Content QA học thuật. Không cần lưu dữ liệu cá nhân để kiểm tra contract.

## 16. Log và test report cũng là artifact

Ngay cả khi Pact JSON sạch, test failure có thể in request/response body. Một test environment có thể vô tình kết nối nhầm staging/production hoặc fixture được tạo từ dữ liệu thật. Log failure lúc đó trở thành bản sao PII.

Thực hành tốt:

- Không log toàn bộ body theo mặc định.
- Redact trường nhạy cảm trong HTTP client/server logging.
- Không dump request headers đầy đủ.
- Không in environment variables.
- Giới hạn quyền đọc test reports và build artifacts.
- Đặt retention phù hợp với nhu cầu debug.
- Không đính kèm response thật vào issue/PR.
- Khi debug, in tên field, kiểu, matcher path và correlation ID tổng hợp thay vì giá trị nhạy cảm.

Ví dụ redaction ở tầng logging:

```java
String safeAuthorization(String value) {
    return value == null ? "<absent>" : "<redacted>";
}
```

Đây là ví dụ nhỏ; giải pháp thật nên dùng logging filter/interceptor có cấu hình tập trung. Không tự viết redaction chỉ cho một controller rồi bỏ sót gateway, HTTP client hoặc message listener logs.

## 17. Pact Broker và artifact repository cần được bảo vệ

Pact Broker thường lưu contract content và metadata. Dù artifact không chứa secret/PII, nó vẫn có thể tiết lộ:

- Tên service nội bộ.
- Endpoint/path không công khai.
- Tên field/domain model.
- Workflow và dependency giữa ứng dụng.
- Release/version cadence.
- Các tính năng hoặc trạng thái nghiệp vụ.

Vì vậy:

- Giới hạn read/write theo pacticipant và vai trò.
- Bảo vệ Broker bằng authentication và TLS.
- Dùng credential CI có scope phù hợp.
- Giới hạn ai có thể publish/overwrite/xóa dữ liệu theo chính sách.
- Thiết lập retention và backup.
- Không mở Broker hoặc stub repository ra public nếu không có chủ đích.
- Kiểm tra artifact repository permissions cho stub JAR.
- Ghi audit cho thay đổi quyền và credential.
- Tránh đưa thông tin môi trường nhạy cảm vào pacticipant names hoặc descriptions.

**Dữ liệu sạch không loại bỏ nhu cầu bảo vệ artifact.** Contract có thể không chứa PII nhưng vẫn là thông tin kiến trúc nội bộ.

## 18. Git history, cache và artifact immutability

Nếu một secret đã được commit trong Pact file, sửa file ở commit mới không xóa bản cũ. Giá trị có thể còn trong Git history, branch, tag, fork, CI artifact hoặc cache.

Tương tự, xóa một file khỏi thư mục build không có nghĩa stub JAR đã publish bị thu hồi. Artifact repository có thể lưu version bất biến lâu dài.

Do đó:

1. Ngăn dữ liệu nhạy cảm xuất hiện từ đầu.
2. Scan source/artifacts trước khi publish theo policy.
3. Dùng artifact version bất biến, không overwrite cùng version bằng nội dung khác.
4. Hạn chế download quyền truy cập và retention.
5. Nếu phát hiện rò rỉ, xử lý như security/privacy incident: rotate/revoke secret, đánh giá phạm vi bản sao, gỡ/thu hồi artifact theo quy trình và xử lý Git history khi cần.

Không coi việc force-push xóa commit là đủ nếu token đã được sử dụng hoặc artifact đã phân phối. **Credential phải được rotate/revoke** vì bản sao có thể đã tồn tại ngoài repository.

## 19. Kiểm tra rò rỉ trước khi publish

Có thể bổ sung secret scanning và PII checks vào CI trước bước publish Pact/stubs. Các kiểm tra này là lớp phòng vệ bổ sung, không thay thế thiết kế fixture sạch.

Policy khái quát:

```text
Before publish:
  - reject known credential patterns
  - reject private key blocks
  - reject real host/token formats where policy applies
  - inspect Pact JSON and generated stub files
  - check test fixture domains/identifiers
  - prevent report/log upload if sensitive values detected
  - require explicit approval for any exception
```

Công cụ scan có thể tạo false positive với token giả hoặc UUID. Dùng allowlist hẹp, giải thích rõ test fixture và không tắt scanner toàn repository chỉ vì một ví dụ hợp lệ.

Không dựa duy nhất vào regex: PII có thể là tên/địa chỉ tự do và không có pattern nhận diện chắc chắn. Quy trình review và synthetic data vẫn là lớp quan trọng nhất.

### 19.1. Phạm vi scan phải gồm generated outputs

Chỉ scan thư mục contract source là chưa đủ. Cần xem các file thực sự sắp được upload/publish, gồm Pact JSON, stub JAR, test report và metadata. Plugin hoặc fixture generator có thể chèn dữ liệu sau bước source scan.

## 20. Quy trình xử lý khi phát hiện PII hoặc secret trong artifact

Nếu phát hiện email khách hàng hoặc token thật trong Pact/stub artifact:

1. **Dừng phát hành tiếp theo.** Không tiếp tục publish artifact hoặc phân phối cho consumer.
2. **Xác định loại dữ liệu và phạm vi.** PII hay credential, file nào, version nào, repository/Broker/artifact store nào đã nhận.
3. **Nếu là credential, revoke/rotate ngay.** Không chờ hoàn tất điều tra Git history.
4. **Hạn chế quyền truy cập artifact.** Cô lập hoặc thu hồi version theo khả năng và quy trình tổ chức.
5. **Xác định bản sao.** Git commits, forks, CI logs, caches, Pact Broker, Maven repository, local downloads, backups.
6. **Thông báo đúng owner/security/privacy team** theo incident policy; không gửi lại giá trị nhạy cảm qua chat/email.
7. **Gỡ hoặc thay thế artifact** bằng version sạch theo quy trình; không overwrite version immutable nếu policy yêu cầu tạo version mới.
8. **Xử lý lịch sử/caches** theo quyết định của incident owner.
9. **Đánh giá nghĩa vụ thông báo** theo quy định và chính sách áp dụng.
10. **Sửa nguồn tạo dữ liệu** và thêm guard để không lặp lại.

Không chép secret vào incident ticket để minh họa. Ghi loại credential, nơi phát hiện, timestamp, artifact version và trạng thái revoke; lưu bằng chứng nhạy cảm trong hệ thống incident được kiểm soát.

### 20.1. Không chỉ xóa artifact rồi kết thúc

Nếu token đã bị lộ, xóa Pact file không làm token hết hiệu lực. Nếu PII đã được tải xuống, gỡ bản trên Broker không đảm bảo mọi bản sao biến mất. Phải đánh giá phạm vi, rotation/revocation và các bản sao theo incident process.

## 21. Ví dụ pipeline an toàn ở mức khái niệm

Một consumer CI có thể thực hiện:

```mermaid
flowchart TD
    A[Checkout source] --> B[Load synthetic fixtures]
    B --> C[Run Pact consumer tests]
    C --> D[Generate Pact JSON]
    D --> E[Scan contract artifact and test outputs]
    E --> F{Clean?}
    F -->|No| G[Block publish and report safely]
    F -->|Yes| H[Obtain scoped Broker token]
    H --> I[Publish Pact]
    I --> J[Discard runtime secret and retain safe metadata]
```

Provider CI tương tự:

```text
1. Resolve Pact contracts from Broker using scoped read access.
2. Start provider with isolated test data and test-only identity.
3. Run provider verification against actual implementation.
4. Publish verification result with immutable provider version.
5. Scan generated reports/artifacts before retention or distribution.
6. Never embed Broker token or test private key into the artifact.
```

Token chỉ được cấp ở bước cần thiết. Không để token trong test fixture hoặc Pact JSON. Nếu pipeline chạy từ untrusted fork, không cấp quyền publish hoặc quyền production.

## 22. Ví dụ một contract sạch và một contract không an toàn

| Trường | Không an toàn | An toàn hơn |
|---|---|---|
| Customer email | Email khách hàng thật | `customer.one@example.test` |
| Customer ID | ID truy xuất record production | `cust-test-801` |
| Authorization | Bearer token thật | `Bearer contract-test-token` vô hiệu |
| Session cookie | Cookie production/staging | `SESSION=invalid-test-session` |
| API key | Key đang có quyền | Placeholder vô hiệu; secret runtime riêng nếu cần |
| Address | Địa chỉ khách hàng | Địa chỉ tổng hợp được phê duyệt |
| Message payload | Copy từ production topic | Payload mới tạo theo schema |
| Error log | Dump toàn bộ body/header | Redacted fields và synthetic correlation ID |
| Build metadata | Env dump có token | Commit SHA, artifact digest và test result |

Một contract an toàn không nhất thiết bỏ hết header/body. Nó giữ đủ cấu trúc và giá trị ví dụ để consumer/provider kiểm thử, đồng thời mọi giá trị nhận diện và credential đều được tổng hợp hoặc loại bỏ.

## 23. Checklist trước khi lưu hoặc publish artifact hợp đồng

- [ ] Contract source chỉ chứa dữ liệu tổng hợp được tạo cho test.
- [ ] Không copy request/response hoặc message trực tiếp từ production.
- [ ] Không có tên, email, phone, địa chỉ hoặc identifier của người thật.
- [ ] Không có token, password, API key, cookie, private key hoặc certificate thật.
- [ ] Matcher không bị dùng như cách che một example nhạy cảm đã lưu.
- [ ] Field không cần cho consumer đã được loại bỏ theo data minimization.
- [ ] URL, query, path và headers không chứa PII không cần thiết.
- [ ] Event headers, routing key, trace/baggage và metadata đã được xem xét.
- [ ] Test identity được tạo riêng và không có quyền production.
- [ ] Nếu cần JWT, key/token test được tạo hoặc cấp riêng ở runtime và không vào artifact.
- [ ] Pact Broker token lấy từ secret store, scope tối thiểu và không xuất hiện trong logs.
- [ ] Pull request từ nguồn không tin cậy không nhận secret có quyền publish/deploy.
- [ ] Provider state và test data được cô lập, reset được và chạy song song an toàn.
- [ ] Test email/phone không gửi tới người thật; outbound side effects được chặn hoặc giả lập.
- [ ] Test reports, wire logs, snapshots và exception messages được redaction.
- [ ] Generated Pact JSON và stub mappings được scan trước publish.
- [ ] Stub JAR, CI artifacts, cache và Broker có quyền truy cập/retention phù hợp.
- [ ] Artifact version bất biến và có provenance.
- [ ] Có quy trình revoke/rotate nếu credential lộ.
- [ ] Có incident process cho PII/secret đã phân phối.
- [ ] Không đưa giá trị nhạy cảm vào ticket/chat khi báo cáo sự cố.

## 24. Bài thực hành: thay dữ liệu production bằng fixture tổng hợp

Một developer tạo Pact cho Order Service bằng cách copy request từ log, trong đó có email khách hàng và header Authorization. Trước khi publish, nhóm phát hiện file Pact chứa các giá trị đó.

**Bước 1 — Dừng publish.** Không đẩy Pact lên Broker hoặc commit file nhạy cảm.

**Bước 2 — Thay dữ liệu.** Tạo customer ID `cust-test-801`, email `customer.one@example.test` và reservation ID `res-test-801`. Dùng token placeholder vô hiệu nếu contract cần mô tả header.

**Bước 3 — Giảm field.** Chỉ giữ field consumer thực sự sử dụng; bỏ tên/địa chỉ/ghi chú không cần thiết.

**Bước 4 — Dùng matcher.** Với email/UUID/timestamp chỉ cần đúng format, dùng matcher với example tổng hợp. Với giá trị mà consumer logic phụ thuộc, chọn giá trị synthetic cố định.

**Bước 5 — Tách authentication.** Contract kiểm tra header shape; security integration test dùng test identity/key tạm thời để xác minh token, scope và authorization.

**Bước 6 — Kiểm tra generated artifact.** Xem Pact JSON, stub mapping, report và log; không chỉ xem source test.

**Bước 7 — Publish bằng token CI có scope.** Token được inject lúc chạy và không được lưu trong artifact.

Nếu file ban đầu đã được commit/publish, xử lý theo incident process và rotate/revoke credential. Chỉ sửa fixture không làm mất bản sao đã phát hành.

## 25. Nguyên tắc vận hành cho Java/Spring contract testing

- Pact consumer tests nên tạo Pact từ fixture synthetic, không đọc customer database thật.
- Pact provider verification nên chạy với test profile và provider states cô lập.
- Spring Cloud Contract DSL chỉ lưu dữ liệu giả; generated stub mappings cần được kiểm tra tương tự.
- Stub Runner dùng stub artifact sạch, có version bất biến.
- Pact Broker và artifact repository được bảo vệ bằng identity/permission phù hợp.
- CI secret được cấp ngắn hạn ở runtime và chỉ cho trusted jobs.
- Authentication/authorization behavior được kiểm thử bằng security tests riêng, không bằng cách nhúng credential thật vào contract.
- Test logs chỉ in thông tin cần thiết và redacted.
- Production data nếu phải dùng cho mục đích kiểm thử đặc biệt phải theo quy trình được phê duyệt, có giảm thiểu và kiểm soát riêng; không đưa vào contract artifact mặc định.

**Kết luận:** giữ PII và credentials ngoài artifact hợp đồng bắt đầu từ cách tạo dữ liệu, không phải chỉ ở bước scan trước publish. Hãy dùng synthetic fixtures, giữ đúng field consumer cần, dùng matcher với example giả, tách test identity khỏi secret runtime và bảo vệ Pact JSON, stub JAR, Broker, logs cùng CI artifacts. Nếu dữ liệu thật đã lọt vào artifact, xử lý như sự cố: dừng phân phối, rotate credential, xác định bản sao và thu hồi theo quy trình. Khi đó contract vẫn đủ cụ thể để kiểm thử tương tác Java/Spring mà không lưu thông tin có thể nhận diện người dùng hoặc cấp quyền truy cập hệ thống.
