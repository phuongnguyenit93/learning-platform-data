# Xác thực truy cập và phân quyền công bố, đọc, quản trị

Pact Broker thường nằm ở giữa nhiều nhóm phát triển: consumer công bố Pact, provider tải các Pact cần hỗ trợ và gửi kết quả verification, CI/CD truy vấn khả năng triển khai, còn nhóm nền tảng quản lý máy chủ và quy tắc truy cập. Vì vậy, **một lỗi phân quyền ở Broker không chỉ làm lộ nội dung hợp đồng**; nó còn có thể cho phép một tác nhân ghi dữ liệu xác minh hoặc triển khai sai, khiến hệ thống đưa ra quyết định phát hành dựa trên bằng chứng không đáng tin cậy.

Ví dụ `order-service` dùng Pact để bảo vệ giao tiếp với `catalog-service`. Nếu token chỉ dành cho bước **đọc hợp đồng** lại có thể **công bố kết quả provider verification**, một job không được phép có khả năng ghi nhận sai rằng bản catalog mới đã được xác minh. Nếu tài khoản publish Pact được quyền sửa cấu hình quản trị hoặc webhook, ranh giới bảo mật giữa nhóm ứng dụng và nền tảng cũng bị phá vỡ.

Bài học tập trung vào **xác thực truy cập và phân quyền công bố, đọc, quản trị** trong Pact Broker, gắn với thực hành Java/Spring dùng Pact JVM, Pact Broker và CI/CD. Những ví dụ về quyền bên dưới là **mô hình thiết kế chính sách**; tên role, phạm vi token và việc hỗ trợ phân quyền chi tiết thực tế phụ thuộc vào **sản phẩm, phiên bản và kiểu triển khai** (Broker tự quản lý, dịch vụ lưu trữ có quản lý hoặc cơ chế gateway/proxy). Không nên coi bảng vai trò minh họa là danh sách role có sẵn của mọi Pact Broker.

## 1. Pact Broker là nguồn bằng chứng tương thích, không chỉ là kho file

Một quy trình contract testing thường diễn ra như sau:

1. `order-service` (consumer) chạy Pact consumer test và tạo Pact cho provider `catalog-service`.
2. Consumer CI công bố Pact dưới một **consumer version** cụ thể.
3. `catalog-service` (provider) truy xuất các Pact phù hợp và xác minh implementation thực.
4. Provider CI công bố **verification result** dưới một **provider version** cụ thể.
5. Release CI hỏi Broker liệu một phiên bản ứng dụng có thể triển khai vào môi trường đích hay không.
6. Sau deploy thành công, pipeline ghi nhận **deployment record** cho phiên bản thực sự đang chạy.

```mermaid
flowchart LR
    CC["Consumer CI"] -->|"Publish Pact"| PB[("Pact Broker")]
    PC["Provider CI"] -->|"Read Pact"| PB
    PC -->|"Publish verification"| PB
    RC["Release CI"] -->|"can-i-deploy"| PB
    RC -->|"Record deployment"| PB
    OP["Platform admin"] -->|"Quản trị cấu hình / quyền"| PB
```

Điểm mấu chốt: **mỗi mũi tên là một hành động có mức quyền khác nhau**. Không có lý do để một token của consumer CI tự động được phép quản trị Broker hoặc ghi nhận việc triển khai ở production.

Để đưa ra quyết định tương thích, Broker cần dữ liệu thật, chính xác và đúng nguồn. Do đó, bảo mật Broker vừa là bảo vệ thông tin, vừa là bảo vệ **tính toàn vẹn của bằng chứng**.

## 2. Ba khái niệm phải tách biệt: xác thực, phân quyền và kiểm toán

### 2.1. Authentication — xác thực danh tính

Xác thực (*authentication, AuthN*) trả lời: **“Yêu cầu này đến từ ai hoặc từ workload nào?”**

Ví dụ:

- Một developer mở giao diện web của Broker bằng tài khoản được công ty cho phép.
- Job `order-service-consumer-ci` sử dụng credential dành riêng để publish Pact.
- Job `catalog-service-provider-ci` sử dụng credential khác để đọc Pact và gửi verification result.
- Pipeline release dùng một danh tính khác để truy vấn khả năng triển khai và ghi nhận deployment.

Danh tính có thể được nhận diện qua HTTP Basic, bearer token, SSO/gateway hoặc phương thức khác tùy cách triển khai. **Có credential hợp lệ không đồng nghĩa tự động có mọi quyền.**

### 2.2. Authorization — phân quyền thao tác

Phân quyền (*authorization, AuthZ*) trả lời: **“Danh tính này được làm gì, với tài nguyên nào và trong bối cảnh nào?”**

Ví dụ:

- Consumer CI được phép công bố Pact của `order-service` nhưng không được công bố verification thay mặt `catalog-service`.
- Provider CI được phép đọc Pact cần xác minh và ghi kết quả của `catalog-service` nhưng không được quản trị token hoặc webhook.
- Developer chỉ cần tra cứu ma trận tương thích thì không cần quyền ghi.
- Platform admin được thay đổi chính sách truy cập, nhưng thao tác quản trị quan trọng nên có audit và cơ chế phê duyệt.

**Không nên coi việc biết URL của một endpoint là bằng chứng quyền truy cập.** Phải có kiểm soát phía server, gateway hoặc identity provider, tùy kiến trúc đã chọn.

### 2.3. Auditing — truy vết hành động

Kiểm toán (*auditing*) trả lời: **“Ai đã làm gì, khi nào, từ đâu, trên tài nguyên/phiên bản nào và kết quả ra sao?”**

Với Broker, những hành động đáng truy vết gồm:

- Publish Pact và cập nhật liên kết consumer version.
- Gửi kết quả provider verification.
- Ghi nhận deployment hoặc release.
- Thay đổi credential, phân quyền hoặc cấu hình webhook.
- Xóa/sửa tài nguyên quản trị nếu hệ thống cho phép.

Khả năng audit tích hợp khác nhau giữa các kiểu triển khai. **Không được mặc định mọi Pact Broker đều có sẵn audit log chi tiết, bất biến và lưu vĩnh viễn.** Có thể cần bổ sung log từ reverse proxy, identity provider, CI, hệ thống giám sát và lưu trữ theo chính sách tổ chức.

## 3. Phân loại quyền theo hành động thay vì đặt một role “toàn năng”

Để thiết kế chính sách, hãy bắt đầu từ **hành động cần được cấp**:

| Nhóm hành động | Ví dụ | Tác dụng bảo mật |
|---|---|---|
| **Đọc hợp đồng** | Xem/tải Pact, tra cứu phiên bản, xem verification results | Bảo vệ tính bí mật của dữ liệu hợp đồng |
| **Công bố Pact** | Publish Pact mới và consumer version/branch | Bảo vệ nguồn gốc nhu cầu của consumer |
| **Công bố verification** | Ghi PASS/FAIL cho một provider version và Pact | Bảo vệ tính toàn vẹn bằng chứng provider |
| **Quản lý phát hành** | `can-i-deploy`, ghi nhận deployment/release | Bảo vệ dữ liệu về tổ hợp phiên bản đang chạy |
| **Quản trị** | Cấu hình danh tính, credential, quyền, webhook, thiết lập Broker | Ngăn thao tác mở rộng quyền hoặc thay đổi hạ tầng ngoài ý muốn |

Điểm cần phân biệt: `can-i-deploy` thường là một **thao tác tra cứu/đánh giá** dựa trên các bằng chứng đã tồn tại; `record-deployment` hoặc thao tác ghi nhận release là **thao tác ghi**, tác động tới các lần đánh giá sau. Không nên gộp chúng thành một quyền đọc chỉ vì cùng được dùng trong pipeline phát hành.

### Một ma trận quyền tham chiếu

| Danh tính công việc | Đọc Pact/kết quả | Publish Pact | Publish verification | Ghi deployment | Quản trị |
|---|---|---|---|---|---|
| Developer chỉ cần tra cứu | Có | Không | Không | Không | Không |
| `order-consumer-ci` | Cần thiết theo job | Có, cho order | Không | Không | Không |
| `catalog-provider-ci` | Có, cho Pact cần verify | Không | Có, cho catalog | Không | Không |
| Release gate chỉ đánh giá | Có | Không | Không | Không | Không |
| Deployment recorder | Đọc tối thiểu cần thiết | Không | Không | Có, cho app/environment được giao | Không |
| Platform administrator | Theo nhiệm vụ | Theo nhu cầu | Theo nhu cầu | Theo nhu cầu | Có, qua kênh quản trị |

**Bảng trên biểu diễn quyền mong muốn, không khẳng định Broker nào cũng có thể thực thi mức chi tiết “chỉ được ghi Pact của order-service” bằng cấu hình native.** Nếu deployment Broker chỉ hỗ trợ quyền thô hơn, cần kiểm soát bù trừ qua gateway, tách instance, danh tính CI, chính sách workflow hoặc một cơ chế có kiểm chứng khác. Không được ghi trong tài liệu vận hành rằng một giới hạn đã được thực thi khi nó mới chỉ là mục tiêu thiết kế.

### Quy tắc quyền tối thiểu

**Least privilege** nghĩa là một workload chỉ được cấp các thao tác nó thật sự cần, trong thời gian và phạm vi hẹp nhất mà hệ thống hỗ trợ.

Ví dụ consumer CI phải publish Pact:

- Cần kết nối Broker và quyền publish phù hợp.
- Không cần quyền xóa các Pact khác hoặc sửa webhook.
- Không cần credential cấp quản trị.
- Không cần dùng chung secret với provider hoặc pipeline production.

Quyền quá rộng không giúp kiểm thử chính xác hơn; nó chỉ làm tăng hậu quả khi một pipeline hoặc secret bị xâm phạm.

## 4. Mức quyền có thể khác nhau giữa Pact Broker tự quản lý và dịch vụ có quản lý

Trước khi thiết kế hệ thống phân quyền, cần xác định **Broker đang chạy ở đâu** và **ai là nguồn sự thật về danh tính/role**.

### 4.1. Broker tự quản lý

Với self-hosted Pact Broker, một hệ thống có thể sử dụng cơ chế xác thực được hỗ trợ bởi phiên bản triển khai hoặc đặt Broker sau reverse proxy/API gateway. Phân quyền có thể được thực thi một phần tại Broker và một phần tại lớp phía trước, tùy sản phẩm/version/cấu hình.

Những điểm cần kiểm tra trong thiết kế:

- Broker có hỗ trợ Basic auth, bearer token hoặc phương án khác trong phiên bản cụ thể không?
- Nếu proxy xác thực phía trước, đường kết nối giữa proxy và Broker có bị chặn truy cập trực tiếp không?
- Proxy có thực thi **authorization**, hay chỉ kiểm tra token hợp lệ?
- Các endpoint đọc/ghi/quản trị có được bảo vệ đồng nhất không?
- API và giao diện web có đi qua cùng điểm kiểm soát không?
- Health check dùng cho monitoring có cần chính sách riêng không?
- Có cơ chế thu log ai đã publish result và ai đã sửa cấu hình không?

**Không nên tự suy rằng “Broker self-hosted” luôn có RBAC chi tiết theo pacticipant.** Khi thiếu cơ chế native đủ mạnh, phải công khai hạn chế đó trong risk assessment.

### 4.2. Dịch vụ Broker có quản lý

Với dịch vụ có quản lý, nhà cung cấp có thể cung cấp các loại account/token, tổ chức/nhóm, quyền truy cập dự án hoặc chính sách quản trị khác nhau. Quyền của token và tên role **không nhất thiết giống self-hosted Broker**.

Vì vậy, trước khi dùng các tên như `viewer`, `publisher` hoặc `admin` trong hướng dẫn vận hành, cần xác minh đó là **role thực tế của dịch vụ đang dùng**, không phải nhãn nội bộ của đội. Nếu dịch vụ hỗ trợ token cho CI hoặc token chỉ đọc, hãy cấp đúng loại token; nếu không, phải thiết kế phương án thay thế trong giới hạn được hỗ trợ.

### 4.3. Không coi proxy là đủ nếu có đường vòng

Một cấu hình nguy hiểm:

```mermaid
flowchart LR
    CI["CI client"] --> GW["Gateway có auth"]
    GW --> B[("Pact Broker")]
    X["Client nội bộ"] -.->|"Truy cập trực tiếp"| B
```

Nếu Broker lắng nghe trực tiếp trên một địa chỉ mà các client có thể truy cập ngoài gateway, họ có thể bỏ qua chính sách ở gateway. Khi dựa vào lớp proxy cho AuthN/AuthZ, cần bảo đảm **network path tới backend bị giới hạn** và không có endpoint quản trị nào lộ trực tiếp.

## 5. Cơ chế xác thực: HTTP Basic, bearer token và danh tính người dùng

### 5.1. HTTP Basic authentication

Trong HTTP Basic, client gửi thông tin account/password dưới dạng header `Authorization` sau khi mã hóa theo cú pháp của HTTP Basic. Basic **không mã hóa bí mật về mặt nội dung**; vì thế phải sử dụng TLS/HTTPS và bảo vệ toàn bộ đường truyền.

Tùy Broker triển khai, CI có thể nhận username/password từ secret store. Ví dụ tên biến **mang tính minh họa**:

```text
PACT_BROKER_BASE_URL=https://broker.example.internal
PACT_BROKER_USERNAME=<CI username>
PACT_BROKER_PASSWORD=<CI password from secret store>
```

Không đưa password vào Git repository, file Pact hoặc output log. Nếu thiết lập Basic authentication phía reverse proxy, cần bảo đảm Broker API/CLI thực sự sử dụng thông tin đó theo cách được cấu hình.

### 5.2. Bearer token

Với cơ chế token được deployment hỗ trợ, client gửi header có dạng:

```http
Authorization: Bearer <access-token>
```

Token là **bí mật tương đương quyền được cấp cho người giữ token**. Ai có token hợp lệ có thể thực hiện những hành động mà server cho phép token đó. Vì vậy:

- Chỉ cấp token cho job cần dùng.
- Phân tách token consumer publish, provider verification và quản trị.
- Giữ token ở secret manager/CI credential store.
- Có chính sách hết hạn, xoay vòng và thu hồi token.
- Không đưa token vào URL/query string hoặc log.
- Bảo vệ token khi truyền bằng HTTPS.

Không phải mọi bản triển khai Pact Broker đều có cùng cách phát hành hoặc xác minh bearer token. **Token do một hệ thống cấp không tự động được Broker khác chấp nhận.** Cần đối chiếu phương thức xác thực thực tế.

### 5.3. Truy cập của người dùng và service account nên tách

Một developer cần xem Pact qua browser có thể dùng đăng nhập người dùng/SSO. Một CI runner nên dùng **service identity** được quản lý riêng.

Lợi ích:

- Thu hồi quyền nhân viên rời nhóm không làm hỏng CI.
- Token CI có phạm vi, vòng đời và audit riêng.
- Mỗi job có thể được nhận diện đúng khi ghi Pact hoặc verification.
- Không phải đưa mật khẩu cá nhân của developer vào automation.

Không đặt một token admin dài hạn dùng chung cho toàn bộ người và pipeline chỉ để “cấu hình cho đơn giản”.

## 6. Quyền đọc: ít rủi ro ghi nhưng không phải luôn vô hại

Đọc Pact thường cần cho:

- Provider CI tải hợp đồng để xác minh.
- Release CI truy vấn matrix và kết quả `can-i-deploy`.
- Developer xem lịch sử các phiên bản và mismatch.
- Công cụ báo cáo chất lượng tích hợp.

Nội dung Pact thường là **ví dụ request/response hoặc message metadata**, có thể vô tình chứa thông tin nhạy cảm nếu test author đưa dữ liệu thật vào fixture:

```json
{
  "customerId": "C-08",
  "email": "sample.user@example.test",
  "paymentToken": "dummy-value-not-real"
}
```

Ngay cả khi các giá trị trên chỉ là dữ liệu giả, Pact có thể tiết lộ cấu trúc API, tên endpoint, header auth hoặc trường dữ liệu nội bộ. Vì vậy:

1. Dùng dữ liệu giả, không dùng PII thật hoặc secret trong Pact examples.
2. Giới hạn quyền đọc theo nhu cầu và khả năng của Broker.
3. Không mở public một Broker chứa hợp đồng nội bộ nếu không có yêu cầu rõ ràng.
4. Cân nhắc phân loại thông tin Pact tương tự tài liệu API nội bộ.
5. Khi debug, tránh đăng nguyên Pact có thể chứa dữ liệu nhạy cảm lên hệ thống công khai.

**Quyền chỉ đọc** phải được kiểm chứng bằng **một thao tác ghi bị từ chối**, không chỉ bằng việc đọc thành công. Nếu một token vốn được coi là “read-only” vẫn publish được Pact trong môi trường thử nghiệm, cấu hình quyền không đáp ứng chính sách.

### Đọc có nhất thiết là “GET” không?

Một API có thể có những endpoint truy vấn dùng HTTP method khác hoặc các thao tác làm phát sinh side effect. Không nên định nghĩa quyền đọc **chỉ bằng việc cho phép toàn bộ GET và cấm toàn bộ POST** nếu chưa xem API thực tế. Quyền phải dựa trên **tính chất thao tác và route được hỗ trợ**, và cần kiểm tra những trường hợp “đọc” nhưng có kích hoạt xử lý/báo cáo đáng chú ý.

## 7. Quyền công bố Pact: ai được đưa “nhu cầu mới” vào Broker?

Trong mô hình consumer-driven contract testing, **consumer test** mô tả những dữ liệu mà consumer thật sự cần. Consumer CI publish Pact dưới tên và version của consumer, ví dụ `order-service@o-102`.

```mermaid
sequenceDiagram
    participant CI as order-service consumer CI
    participant AUTH as AuthN / AuthZ
    participant B as Pact Broker
    CI->>AUTH: Credential của consumer CI
    AUTH-->>CI: Xác nhận quyền publish tương ứng
    CI->>B: Publish Pact + consumer version/branch
    B-->>CI: Kết quả công bố
```

Ví dụ về tên biến môi trường cho Pact Broker CLI:

```text
PACT_BROKER_BASE_URL=https://broker.example.internal
PACT_BROKER_TOKEN=<secret provided by CI>
```

Một lệnh minh họa trong pipeline:

```bash
pact-broker publish ./build/pacts \
  --consumer-app-version o-102 \
  --branch main
```

Lệnh giả định Pact Broker CLI đã được cấu hình URL và credential qua biến môi trường hoặc cơ chế được phiên bản CLI hỗ trợ. `./build/pacts` phải chứa Pact được consumer tests tạo từ build ứng với `o-102`. Không nhúng token vào command line hay file nguồn.

### Vì sao quyền publish cần được bảo vệ?

Một kẻ không được ủy quyền có khả năng publish Pact có thể:

- Đưa một contract giả vào danh nghĩa consumer.
- Thêm yêu cầu sai khiến provider verification liên tục lỗi và chặn CI.
- Publish phiên bản không đúng provenance, gây hiểu nhầm về nhu cầu của consumer đang deploy.
- Làm “nhiễu” lịch sử Pact bằng các phiên bản hoặc branch không đáng tin.

Bởi vậy consumer CI nên có:

- Danh tính riêng cho đúng nguồn Pact nó quản lý.
- Quy trình build/test chứng minh Pact được sinh từ mã consumer đang kiểm tra.
- Version bất biến liên kết với commit/build artifact.
- Quyền publish giới hạn theo những khả năng thực tế của Broker.
- Kiểm soát nhánh/repository được phép sử dụng secret publish.

Khi cơ chế Broker không hỗ trợ ràng buộc quyền publish ở mức pacticipant, **không được ghi rằng token đã bị giới hạn theo app chỉ vì token được đặt tên là `order-ci-token`**. Cần bổ sung kiểm soát ở CI, gateway hoặc kiến trúc triển khai thích hợp.

## 8. Quyền công bố verification: một quyền ghi đặc biệt nhạy cảm

Provider verification result là bằng chứng rằng một provider version đã hoặc chưa đáp ứng một Pact. Ví dụ:

```text
Consumer:        order-service@o-102
Pact provider:   catalog-service
Provider build:  catalog-service@c-202
Verification:    PASS
```

Nếu token không đáng tin có thể ghi kết quả `PASS` giả hoặc gắn result vào provider version khác, release pipeline có thể đưa ra quyết định triển khai dựa trên dữ liệu sai. Vì vậy **publish verification result không phải quyền “read + chút write vô hại”**.

### Luồng đúng ở provider CI

1. `catalog-service` lấy Pact cần hỗ trợ từ Broker.
2. JUnit Jupiter + Pact JVM chạy verification trên provider implementation thật.
3. CI gắn `pact.provider.version` là version của build vừa kiểm tra.
4. Verifier publish result vào Broker nếu được cấp phép và cấu hình đúng.
5. Pipeline xác nhận kết quả công bố thành công, không chỉ thấy JUnit xanh.

Ví dụ Gradle Groovy DSL:

```groovy
tasks.named('test', Test) {
    useJUnitPlatform()

    def brokerUrl = System.getenv('PACT_BROKER_BASE_URL')
    def brokerToken = System.getenv('PACT_BROKER_TOKEN')
    def providerVersion = System.getenv('PROVIDER_VERSION')
    def ciRun = System.getenv('CI') == 'true'

    if (brokerUrl) {
        systemProperty 'pactbroker.url', brokerUrl
    }
    if (brokerToken) {
        systemProperty 'pactbroker.auth.token', brokerToken
    }
    if (providerVersion) {
        systemProperty 'pact.provider.version', providerVersion
    }

    // Chỉ công bố khi có đầy đủ metadata cho CI.
    def publish = ciRun && brokerUrl && brokerToken && providerVersion
    systemProperty 'pact.verifier.publishResults', publish.toString()
}
```

Đây là ví dụ cho các thuộc tính thường dùng của Pact JVM provider. Tên property và cách xử lý credentials phụ thuộc phiên bản Pact JVM/Broker; ứng dụng dùng Basic auth hoặc cơ chế khác phải truyền thuộc tính phù hợp. Trong CI thật, **nên fail sớm** khi thiếu credential hoặc version bắt buộc, không chỉ tắt publish mà tiếp tục báo toàn bộ job thành công.

### Provider test cần dùng đúng code và phiên bản

Trong Java/Spring, provider verification thường có:

```java
@Provider("catalog-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class CatalogProviderPactTest {

    @LocalServerPort int port;

    @BeforeEach
    void setupTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đoạn mã là khung minh họa; phải có import, dependencies JUnit Jupiter/Pact JVM, setup provider states và kết nối Broker phù hợp mới chạy được. **`@Provider("catalog-service")` chỉ tên pacticipant, không phải định danh phiên bản provider.** Quyền publish result được quản lý riêng ở Broker và credential của job; việc code Java có annotation này không cấp quyền bảo mật.

### Vì sao không dùng token của consumer CI cho provider CI?

Vì chúng tạo hai loại bằng chứng khác nhau: **nhu cầu của consumer** và **khả năng đáp ứng của provider**. Tách danh tính giúp khoanh vùng sự cố. Nếu consumer CI bị xâm phạm, nó không nên có đường dễ dàng để giả mạo thêm verification result của provider.

## 9. Quyền đọc matrix và quyền ghi deployment là hai chuyện khác nhau

Một pipeline release thường thực hiện hai bước:

- **Tra cứu tương thích** trước khi deploy: `can-i-deploy`.
- **Ghi nhận thực tế đã triển khai** sau khi deploy thành công: `record-deployment`.

Ví dụ:

```bash
pact-broker can-i-deploy \
  --pacticipant catalog-service \
  --version c-202 \
  --to-environment production
```

Sau khi artifact đúng version đã triển khai thành công:

```bash
pact-broker record-deployment \
  --pacticipant catalog-service \
  --version c-202 \
  --environment production
```

Các lệnh mang tính minh họa, giả định Pact Broker CLI/Broker version hỗ trợ workflow environment và CI đã cung cấp URL/auth. Tên version phải khớp dữ liệu đã publish và artifact thực được triển khai.

**Tại sao record-deployment nhạy cảm?** Nếu một tác nhân ghi sai rằng `catalog@c-202` đã chạy ở production, trong khi thực tế còn `catalog@c-201`, những truy vấn `can-i-deploy` tiếp theo có thể đánh giá dựa trên **một môi trường giả**. Vì thế quyền ghi deployment cần gắn với danh tính pipeline thực sự có trách nhiệm triển khai.

Mô hình tách quyền hợp lý:

- Job kiểm tra trước deploy: quyền đọc/đánh giá.
- Job xác nhận deploy thành công: quyền ghi deployment cho ứng dụng/môi trường được giao.
- Job quản trị môi trường: không tự động nhận quyền publish Pact hoặc verification nếu không cần.

Dù Broker không hỗ trợ scope chi tiết theo môi trường, nên giới hạn người/job được dùng credential ghi deployment và bổ sung bảo vệ từ CI hoặc gateway.

## 10. Quyền quản trị: thay đổi “luật chơi” chứ không chỉ dữ liệu

Trong vận hành Pact Broker, nhóm nền tảng có thể cần quản lý:

- Cấu hình xác thực và tài khoản/token.
- Chính sách quyền truy cập.
- Webhook, trigger, tích hợp CI/CD.
- Thiết lập reverse proxy, TLS, network, log và backup.
- Cấu hình hệ thống, nâng cấp phiên bản, retention/cleanup hoặc thao tác quản lý dữ liệu được hỗ trợ.

Những hành động này có tác động rộng hơn một lần publish Pact. Nếu một token consumer CI có quyền quản trị webhook, kẻ nắm token có thể tìm cách làm thay đổi luồng thông báo, truy cập các hệ thống khác hoặc cản trở verification.

### Quản trị webhook cần chú ý

Webhook có thể kích hoạt provider CI sau khi Pact được công bố. Khi thêm/sửa một webhook, admin cần đánh giá:

- URL đích có được phép không? Có nguy cơ gọi vào hệ thống nội bộ không nên truy cập không?
- Có dùng secret hoặc token trong webhook không? Cách lưu và xoay vòng thế nào?
- Webhook có thể bị gửi lặp không? Pipeline xử lý idempotency ra sao?
- Ai được quyền thêm/sửa/xóa webhook?
- Log webhook có làm lộ headers hoặc payload nhạy cảm không?
- Có audit và cách rollback cấu hình khi thao tác nhầm không?

**Không nên cho phép quyền quản trị rộng chỉ để giải quyết nhu cầu rất nhỏ như đọc ma trận tương thích.**

### Break-glass và cấp quyền tạm thời

Đôi khi cần truy cập khẩn cấp để khôi phục Broker hoặc sửa cấu hình gây lỗi. Nên có quy trình **break-glass**: danh tính đặc quyền riêng, phạm vi truy cập có kiểm soát, phê duyệt/ghi nhận theo chính sách tổ chức và thu hồi sau xử lý. Không biến token admin thành credential CI dùng hằng ngày.

## 11. Cấu hình secret an toàn trong CI/CD

### 11.1. Tách identity theo pipeline

Một tổ chức có thể dùng các credential độc lập:

```text
order-consumer-publisher
catalog-provider-verifier
catalog-prod-deployment-recorder
broker-platform-admin
```

Đây là **tên danh tính thiết kế**, không khẳng định chúng là role hay token type có sẵn của Pact Broker. Thực thi quyền phụ thuộc kiến trúc thực tế.

Phương án vận hành nên bảo đảm:

1. Mỗi secret gắn với một chủ sở hữu và mục đích rõ ràng.
2. Secret không lưu trong repository, file Pact hoặc Docker image.
3. Secret được cấp chỉ cho job đáng tin cậy.
4. Secret không được tiêm vào pipeline chạy mã không được tin cậy (ví dụ pull request từ nguồn chưa kiểm duyệt) nếu job có thể đọc nó.
5. Log, artifact, report, exception và URL không chứa secret.
6. Có người/nhóm chịu trách nhiệm xoay vòng, vô hiệu hóa và ứng phó khi lộ secret.

### 11.2. Tránh đặt token ngay trong lệnh

Cách dễ làm lộ token:

```bash
# Không nên làm:
pact-broker publish ./build/pacts --broker-token REAL_SECRET_HERE
```

Token trên command line có thể xuất hiện ở log pipeline, lịch sử shell hoặc thông tin process tùy hệ thống. Dùng secret store và cơ chế môi trường/config được CLI hỗ trợ, không bật chế độ debug in token. Ví dụ **chỉ mô tả đầu vào**:

```text
CI secret:   PACT_BROKER_TOKEN
CI variable: PACT_BROKER_BASE_URL
CI variable: PROVIDER_VERSION
```

Nếu phiên bản CLI không hỗ trợ đúng các tên biến nêu trên, hãy cấu hình theo tài liệu của CLI đang dùng và bảo đảm cơ chế truyền credential không phơi bày trong logs.

### 11.3. Chú ý pull request và mã không tin cậy

Một rủi ro thường bị bỏ qua: job publish Pact được kích hoạt bởi pull request, sau đó chạy script từ branch do người ngoài kiểm soát. Nếu secret Broker được cấp cho job, code độc hại trong branch có thể tìm cách đọc token và gửi ra ngoài.

Biện pháp:

- Phân tách job test không có secret và job publish chỉ chạy trong ngữ cảnh đã được tin cậy.
- Cấp credential sau khi mã/branch đạt điều kiện kiểm duyệt theo chính sách CI.
- Giới hạn quyền CI token trong phạm vi cần thiết.
- Không sử dụng token admin để publish từ những pipeline chạy code thay đổi tùy ý.
- Nếu nền tảng hỗ trợ danh tính workload ngắn hạn hoặc secret được phát theo job, ưu tiên cơ chế có thể thu hồi và truy vết.

Nguyên tắc: **nguồn code của job có thể ảnh hưởng trực tiếp đến mức độ an toàn của secret được cấp cho job đó**.

## 12. HTTPS/TLS, network và lớp gateway

Một policy role tốt sẽ vô ích nếu credential bị lộ trên đường truyền hoặc backend được truy cập qua đường không có xác thực.

### Mô hình kết nối khuyến nghị

```mermaid
flowchart LR
    DEV["Developer / CI"] -->|"HTTPS"| GW["Gateway / Ingress"]
    GW -->|"Kênh backend được bảo vệ"| BR[("Pact Broker")]
    BR --> DB[("Broker database")]
    AT["Audit / monitoring"] -.-> GW
    AT -.-> BR
```

Các điểm cần kiểm tra:

- Client đến Broker qua **HTTPS**; xác minh chứng chỉ TLS, không tắt kiểm tra TLS như giải pháp thường trực.
- Broker không thể bị gọi trực tiếp qua interface bỏ qua gateway nếu gateway chịu trách nhiệm AuthN/AuthZ.
- Credential được cấp qua secret manager, không hard-code.
- Broker database và backup có quyền truy cập độc lập, không public.
- Mọi endpoint cần thiết, kể cả API quản trị và giao diện, chịu chính sách nhất quán.
- Monitoring/health check có cấu hình riêng, không mở lỗ hổng cấp quyền quản trị.
- Log truy cập phải đủ để điều tra nhưng không được lưu Authorization header ở dạng rõ.

**TLS bảo vệ đường truyền, không thay thế authorization.** Một client có kết nối HTTPS hợp lệ vẫn có thể bị từ chối quyền publish.

## 13. Phân biệt 401, 403, 404 và lỗi hệ thống

Khi tích hợp Pact Broker, không nên xử lý mọi lỗi như “token sai”.

| HTTP status / biểu hiện | Cách hiểu thường gặp | Hướng điều tra |
|---|---|---|
| `401 Unauthorized` | Chưa xác thực, credential thiếu/hết hiệu lực/không được chấp nhận | Kiểm tra auth mode, credential nguồn, token hết hạn |
| `403 Forbidden` | Danh tính đã được nhận diện nhưng không có quyền thực hiện thao tác | Kiểm tra authorization/role/scope, không tự nâng lên admin |
| `404 Not Found` | Tài nguyên hoặc route không tồn tại; một số hệ thống có thể che giấu tài nguyên không được phép | Kiểm tra URL/endpoint/version/quyền mà không suy diễn chắc chắn |
| `429 Too Many Requests` | Bị giới hạn lưu lượng nếu tầng dịch vụ/gateway có quota | Giảm tần suất, retry có backoff theo chính sách |
| `5xx`/timeout | Lỗi Broker, database, gateway, mạng hoặc hạ tầng | Kiểm tra availability/telemetry; không đổi quyền bừa |
| TLS/certificate error | Chứng chỉ, hostname hoặc trust chain không hợp lệ | Sửa TLS/trust store, không bỏ qua xác minh |

Đây là cách phân loại theo HTTP thông thường; **một proxy/identity layer có thể trả mã khác tùy cấu hình**. Nếu Broker trả `401` khi ghi verification nhưng `can-i-deploy` hoạt động, có thể token không được truyền tới *test JVM* hoặc quyền token khác nhau giữa hai job.

### Quy trình debug không làm lộ secret

1. Xác định request nào thất bại: đọc Pact, publish Pact, publish verification hay record deployment.
2. Kiểm tra URL, TLS và phiên bản CLI/Pact JVM của client.
3. Xác nhận đúng credential được tiêm vào đúng job và JVM; **không in giá trị bí mật**.
4. Kiểm tra danh tính và quyền được cấu hình ở Broker/gateway.
5. Thử bằng credential test với quyền hẹp trong môi trường kiểm thử.
6. Đối chiếu log access/audit theo request ID hoặc thời điểm nếu có.
7. Sau khi sửa, chạy lại thao tác và xác nhận Broker đã ghi dữ liệu đúng version.

Không nên giải quyết `403` bằng cách cấp ngay token admin cho mọi pipeline. Nếu một endpoint thực sự cần quyền cao hơn, hãy xác định lý do và cấp **quyền hẹp nhất có thể**.

## 14. Khi phân quyền không đủ chi tiết: cách xử lý thực tế

Không phải mọi triển khai đều hỗ trợ native authorization theo từng Pacticipant, môi trường hoặc loại thao tác. Có thể gặp trường hợp một credential cho phép nhiều hành động hơn job thật sự cần.

Các hướng xử lý cần cân nhắc theo khả năng hạ tầng:

| Giải pháp | Lợi ích | Giới hạn/cẩn trọng |
|---|---|---|
| Dùng role/scope native nếu sản phẩm hỗ trợ | Chính sách được thực thi tại dịch vụ | Phụ thuộc edition/version |
| Đặt gateway có authorization theo hành động | Bổ sung điểm kiểm soát trước Broker | Phải bao phủ route/method, chặn bypass; quy tắc dễ sai nếu API đổi |
| Tách Broker/tenant theo mức tin cậy | Cách ly các nhóm có yêu cầu khác nhau | Tăng vận hành, có thể phân mảnh ma trận tương thích |
| Tách pipeline identities và bảo vệ CI | Khoanh vùng secret và provenance của job | Không tạo ra giới hạn API nếu backend vẫn cho token toàn quyền |
| Thêm audit/phê duyệt cho thao tác nhạy cảm | Dễ phát hiện và kiểm soát thay đổi | Không thay thế kiểm soát ngăn chặn |
| Chỉ cấp secret trong job publish được tin cậy | Giảm rủi ro từ PR/branch không tin cậy | Cần quy tắc CI và bảo vệ workflow đúng |

**Phân biệt “hạn chế bằng quy trình” với “hạn chế được server thực thi”.** Ví dụ chỉ cấp token cho một job chuyên biệt giúp giảm rủi ro, nhưng nếu token bị lộ mà vẫn có quyền quản trị ở Broker, hậu quả có thể rất lớn. Quyền tối thiểu phải được kiểm chứng ở lớp thực thi, không chỉ dựa vào tên job.

## 15. Thử nghiệm phân quyền bằng ma trận positive và negative

Cấu hình an ninh chỉ đáng tin khi được kiểm tra. Trong môi trường thử nghiệm hoặc tenant test, nhóm có thể thực hiện các test dựa trên **danh tính chuyên dụng**, không dùng credential production thật.

Một ma trận mong đợi:

| Danh tính | Thao tác | Kết quả mong đợi |
|---|---|---|
| Viewer | Đọc Pact đã được phép | Cho phép |
| Viewer | Publish Pact mới | Từ chối |
| Viewer | Ghi deployment | Từ chối |
| Consumer publisher | Publish Pact của consumer được giao | Cho phép |
| Consumer publisher | Publish verification result của provider khác | Từ chối nếu policy yêu cầu |
| Provider verifier | Tải Pact phục vụ verification | Cho phép |
| Provider verifier | Publish result của provider được giao | Cho phép |
| Provider verifier | Sửa webhook/token quản trị | Từ chối |
| Deployment recorder | Record deployment theo chính sách | Cho phép |
| Deployment recorder | Quản trị credential | Từ chối |
| Broker admin | Quản lý cấu hình hợp lệ | Cho phép theo kênh quản trị |

Quan trọng: những dòng “từ chối” có điều kiện phạm vi app/môi trường chỉ có ý nghĩa khi backend/gateway hỗ trợ thực thi. Nếu hệ thống không hỗ trợ, kết quả kiểm tra có thể phát hiện **khoảng trống thiết kế**, cần ghi nhận và xử lý thay vì tự diễn giải là đạt.

### Bốn tiêu chí kiểm tra tối thiểu

1. **Positive test:** credential được phép thực hiện hành động cần dùng.
2. **Negative test:** credential chỉ đọc không thể thực hiện hành động ghi.
3. **Cross-boundary test:** credential của một ứng dụng không được ghi dữ liệu của ứng dụng khác nếu policy đòi hỏi phân tách.
4. **Revocation test:** sau khi credential bị thu hồi, request cũ không còn quyền; lưu ý cache/token TTL và thời điểm hiệu lực.

Không nên chạy thử thao tác quản trị nguy hiểm như xóa dữ liệu hoặc thay webhook production để “xem có bị chặn không”. Dùng môi trường và tài nguyên kiểm thử an toàn hoặc cơ chế đánh giá quyền không gây side effect.

## 16. Bảo vệ tính toàn vẹn của bằng chứng phát hành

Một chính sách truy cập đúng phải làm rõ **mỗi loại bằng chứng có nguồn đáng tin nào**.

```mermaid
flowchart TD
    A["Consumer build + Pact tests"]
    B["Publish Pact bằng consumer CI identity"]
    C[("Pact Broker")]
    D["Provider build + Pact verification"]
    E["Publish result bằng provider CI identity"]
    F["Release gate: can-i-deploy"]
    G["Deploy artifact đã kiểm tra"]
    H["Record deployment bằng release identity"]

    A --> B --> C
    D --> E --> C
    C --> F --> G --> H --> C
```

Các nguy cơ cần ngăn:

**Giả mạo nhu cầu:** kẻ không được phép publish Pact mới dưới consumer version bất kỳ. Biện pháp là giới hạn quyền publish, bảo vệ nguồn CI và liên kết Pact với build hợp lệ.

**Giả mạo kết quả provider:** một job không chạy verification thật nhưng vẫn công bố PASS. Biện pháp là tách credential, bảo vệ job verification, gắn result với build version và theo dõi provenance.

**Giả mạo môi trường:** pipeline ghi nhận bản catalog mới đã deploy khi production vẫn chạy bản cũ. Biện pháp là chỉ cho job deployment thành công ghi record và đối chiếu với hệ thống triển khai thực.

**Thay đổi cơ chế kiểm soát:** người có quyền quản trị sửa role hoặc webhook để bỏ qua pipeline. Biện pháp là quản trị phân tách, audit, phê duyệt và bảo vệ secret đặc quyền.

**Lộ tài liệu tích hợp:** quyền đọc quá rộng hoặc Pact chứa dữ liệu thật làm lộ API/PII. Biện pháp là dùng fixture giả và phân loại thông tin, giới hạn đọc.

Pact Broker có thể đưa ra câu trả lời `can-i-deploy` rất hợp lý theo dữ liệu đang lưu, nhưng nó **không tự chứng minh danh tính được gắn với commit/build thật nếu pipeline gửi metadata sai**. Kiến trúc bảo mật phải bao gồm cả Broker và CI/CD.

## 17. Câu chuyện thực tế: hai team, ba pipeline, một Broker

Giả sử hệ thống có:

- `order-service`: consumer HTTP API catalog.
- `catalog-service`: provider HTTP API.
- Pact Broker ở `https://broker.example.internal`.
- Staging và production, với CI/CD độc lập.

### Bước 1 — order consumer CI công bố Pact

`order-service@o-102` yêu cầu field `priceMinor`. Consumer test xanh và xuất Pact.

Consumer CI dùng credential **publish Pact**, không dùng admin token. Pact được gắn version `o-102` và branch phù hợp. Broker lưu nhu cầu của consumer đó.

### Bước 2 — catalog provider CI truy xuất và verify

Provider CI có credential **đọc Pact** và **publish verification result**. Nó tải Pact `o-102`, chạy Pact JVM provider verification trên `catalog-service@c-202` và nhận PASS.

Provider CI công bố result dưới version `c-202`. Job này không có lý do gì cần sửa webhook, tạo tài khoản hay ghi nhận production deployment.

### Bước 3 — release CI hỏi can-i-deploy

Release CI của catalog dùng quyền **đọc/đánh giá tương thích** để hỏi Broker liệu `c-202` có phù hợp với các consumer versions đang chạy ở production không.

Nếu dữ liệu cho kết quả đủ điều kiện, pipeline triển khai artifact `c-202`. Nếu thiếu result hoặc FAIL, pipeline dừng để xử lý.

### Bước 4 — ghi deployment sau khi thành công

Sau khi deployment hoàn tất và hệ thống xác nhận version thực đã chạy, một job có quyền **ghi deployment** gửi record cho Broker. Không nên dùng credential này ở job PR của developer.

### Bước 5 — quản trị riêng

Nhóm platform quản lý cấu hình, token, TLS và webhook. Nếu cần xoay token provider CI, platform cấp credential mới, cập nhật secret store, xác minh job hoạt động rồi thu hồi credential cũ; không sửa Pact để giải quyết lỗi auth.

### Ma trận trách nhiệm

| Luồng | Danh tính | Quyền chính | Bằng chứng tạo ra |
|---|---|---|---|
| Order consumer CI | Consumer publisher | Publish Pact | Pact + consumer version |
| Catalog provider CI | Provider verifier | Read Pact, publish verification | Result + provider version |
| Release gate | Read/evaluate identity | Tra cứu compatibility | Quyết định gate theo dữ liệu Broker |
| Deployment confirmation | Deployment recorder | Ghi deployment | Version đã triển khai |
| Platform operations | Administrator | Quản trị auth/config | Cấu hình, audit, credential lifecycle |

Đây là mục tiêu phân tách trách nhiệm, không phải danh sách quyền mặc định có sẵn trên mọi sản phẩm Broker.

## 18. Thay đổi quyền mà không làm hỏng CI/CD

Một tình huống vận hành thường gặp là xoay token sau khi có cảnh báo lộ secret.

Quy trình đề xuất:

1. Xác định token thuộc workload nào, được phép làm gì và đang dùng ở job nào.
2. Đánh giá phạm vi ảnh hưởng nếu token bị lộ: đọc Pact, publish Pact, verification, deployment hay quản trị.
3. Tạo credential thay thế với quyền tối thiểu, theo khả năng sản phẩm.
4. Cập nhật CI secret store **không commit secret vào repository**.
5. Chạy các bước xác minh được phép ở môi trường phù hợp; xác nhận đọc/publish hoạt động đúng.
6. Thu hồi token cũ và kiểm tra các yêu cầu dùng token đó bị từ chối.
7. Rà log/audit và các lần publish bất thường trong thời gian token có nguy cơ lộ.
8. Nếu metadata/result có dấu hiệu bị giả mạo, đối chiếu lại với build artifact và chạy verification tin cậy trước release.

Nếu đã có bằng chứng credential bị lộ, không nhất thiết giữ token cũ hoạt động chỉ để “khỏi ngắt pipeline”; cần phối hợp ứng phó sự cố theo chính sách an ninh. Quan trọng là biết **quyền của token đã lộ** để xác định dữ liệu Broker có cần đánh giá lại hay không.

## 19. Các lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Developer xem Broker được, CI publish `401` | CI không nhận credential hoặc auth mode không đúng | Kiểm tra secret injection, URL, cấu hình client |
| CI đọc Pact được nhưng publish `403` | Có quyền đọc nhưng không có quyền ghi | Xem policy/scope của danh tính CI |
| Provider verification PASS nhưng Broker không có result | Chưa bật publishing, token không có quyền, thiếu version | Kiểm tra verifier config và quyền publish result |
| `can-i-deploy` xem được nhưng record deployment bị từ chối | Read-only identity không có quyền ghi | Dùng workload được cấp quyền record deployment |
| Token consumer CI có thể sửa webhook | Quyền quá rộng hoặc thiếu gateway enforcement | Thu hẹp quyền; bổ sung kiểm soát tương ứng |
| Broker self-hosted bỏ qua gateway | Backend công khai hoặc đường nội bộ không bị chặn | Giới hạn network path và bảo vệ backend |
| CI log in bearer token | In biến môi trường/curl debug, đặt token trên command line | Đổi secret, tắt logging nhạy cảm, dùng secret store |
| Kết quả verification nằm dưới version sai | Metadata CI thiếu hoặc dùng `latest` | Gắn version bất biến với build và artifact |
| Token đã thu hồi vẫn dùng được trong thời gian ngắn | Cache/auth layer hoặc token có thời hạn hiệu lực | Kiểm tra phương thức thu hồi thực tế và biện pháp ứng phó |
| Viewer xem được tài liệu nội bộ không liên quan | Quyền đọc quá rộng hoặc không phân vùng tenant | Xem scope thực sự hỗ trợ; cân nhắc tách tenant/instance |
| HTTP 404 khi đọc Pact | Sai URL/version/selector, hoặc tài nguyên không lộ cho identity | Kiểm tra route, metadata và policy; không đoán nguyên nhân duy nhất |
| Webhook thất bại sau đổi token | Secret tích hợp chưa cập nhật hoặc quyền bị thu hồi | Kiểm tra danh tính của webhook/CI và lịch sử thay đổi |

Đừng vội “fix” mọi lỗi `401`/`403` bằng một token quản trị. Điều này có thể giúp pipeline xanh nhanh nhưng phá hủy ranh giới quyền truy cập mà hệ thống cần bảo vệ.

## 20. Những điểm khác với Spring Cloud Contract

Pact Broker gắn quyền truy cập với **quy trình chia sẻ Pact và verification results**. Spring Cloud Contract thường dùng contract DSL được duy trì bởi provider, sinh tests/stubs và có thể publish stub artifacts qua artifact repository.

| Tiêu chí | Pact + Pact Broker | Spring Cloud Contract điển hình |
|---|---|---|
| Bên thường công bố nhu cầu | Consumer publish Pact | Provider quản lý contract DSL |
| Nơi lưu hợp đồng | Pact Broker | Repository/artifact storage theo dự án |
| Provider verification | Pact JVM đọc Pact và gửi result | Generated provider tests |
| Chia sẻ với consumer | Pact mock/message consumer test | Stub artifacts/Stub Runner |
| Phân quyền cần chú ý | Đọc Pact, publish Pact, publish verification, deployment, admin | Quyền Git/repository, build/artifact publish, đọc stubs |
| Cổng tương thích | `can-i-deploy` trên dữ liệu Broker | Chính sách CI dựa trên tests/stub versions |

Không thể tự suy rằng đã giới hạn quyền Git/artifact repository thì Pact Broker cũng an toàn, hoặc ngược lại. Khi dùng cả hai công cụ, phải xây chính sách credentials và audit cho từng hệ thống chứa bằng chứng tương ứng.

## 21. Checklist thiết kế và vận hành

Trước khi cho phép Pact Broker phục vụ pipeline phát hành, hãy kiểm tra:

- [ ] Đã xác định Broker deployment thực tế hỗ trợ cơ chế AuthN và AuthZ nào.
- [ ] Đã phân biệt rõ xác thực, phân quyền và auditing.
- [ ] Danh tính người dùng tách khỏi service identity của CI.
- [ ] Không dùng chung credential quản trị cho consumer/provider/release jobs.
- [ ] Quyền đọc Pact đủ để làm việc nhưng không mặc nhiên cho phép ghi.
- [ ] Quyền publish Pact chỉ cấp cho job consumer đáng tin cậy.
- [ ] Quyền publish verification chỉ cấp cho job provider có kiểm thử thật.
- [ ] Quyền record deployment chỉ cấp cho pipeline chịu trách nhiệm triển khai.
- [ ] Quyền quản trị webhook, token và policy tách khỏi job ứng dụng thông thường.
- [ ] Nếu sản phẩm không hỗ trợ scope chi tiết, đã ghi nhận giới hạn và có kiểm soát bù trừ.
- [ ] Broker chỉ truy cập qua kênh được bảo vệ; không có đường vòng bypass gateway.
- [ ] HTTPS/TLS được kiểm tra đúng, không vô hiệu hóa xác thực chứng chỉ.
- [ ] CI secrets được quản lý an toàn, không xuất hiện trong Pact, code hoặc log.
- [ ] Job chạy code không tin cậy không được tiếp cận secret publish/admin.
- [ ] Có kịch bản thử quyền đọc thành công và quyền ghi bị từ chối với danh tính read-only.
- [ ] Có cơ chế thu hồi/rotation và trách nhiệm xử lý khi credential bị lộ.
- [ ] Pact và verification results có mapping đúng consumer/provider version bất biến.
- [ ] `can-i-deploy` dựa trên deployment records đúng môi trường, không chỉ vào JUnit xanh.
- [ ] Có log/audit phù hợp để truy nguồn hành động publish, deploy và quản trị.
- [ ] Chỉ khai báo một quyền là “đã được enforce” sau khi kiểm tra thực tế ở server/gateway.

## 22. Bài tập tình huống

### Tình huống A — Read-only token vẫn publish được Pact

Nhóm tạo token tên `readonly-order`. Developer thử tải Pact thành công rồi kết luận token chỉ có quyền đọc. Sau đó một script bất ngờ publish Pact mới bằng cùng token.

**Câu hỏi:** Sai lầm là gì?

**Phân tích:** Tên token không tạo ra chính sách. Chưa có negative test chứng minh publish bị từ chối. Cần kiểm tra AuthZ được thực thi thực tế trong Broker/gateway; nếu không thể giới hạn scope, phải xử lý như quyền rộng và bổ sung kiểm soát/thiết kế khác.

### Tình huống B — Consumer và provider CI dùng chung admin token

Một admin token được lưu dưới secret `PACT_BROKER_TOKEN` của cả hai repository. Người có quyền sửa workflow một repository có thể khiến job truy cập token.

**Câu hỏi:** Rủi ro chính và biện pháp?

**Phân tích:** Không có phân tách trách nhiệm; lộ một token có thể dẫn đến sửa Pact, giả mạo result hoặc thay cấu hình. Cần dùng service identities riêng với quyền tối thiểu, bảo vệ trusted CI workflows và xoay token quản trị đang bị dùng sai mục đích.

### Tình huống C — 401 khi chạy Pact JUnit 5

Provider test truy cập Pact Broker được qua CLI, nhưng JUnit provider verification nhận `401` khi tải Pact. Hai thao tác chạy trong cùng pipeline.

**Câu hỏi:** Có thể kết luận Broker đang lỗi không?

**Phân tích:** Chưa. CLI và Gradle test JVM có thể dùng hai đường truyền credential khác nhau. Kiểm tra URL, auth mode, việc chuyển system properties (ví dụ `pactbroker.auth.token`) vào JVM, và danh tính thực mà mỗi client sử dụng, không in token ra log.

### Tình huống D — Có verification PASS nhưng production vẫn lỗi

Release pipeline ghi `catalog@c-202` đã deploy production trước khi hệ thống thực tế triển khai xong; production vẫn chạy `c-201`. Consumer mới được cho phép deploy và gặp lỗi.

**Câu hỏi:** Đây là lỗi của contract hay quyền ghi deployment?

**Phân tích:** Vấn đề là bằng chứng môi trường sai. Quyền ghi deployment cần gắn với pipeline chỉ công bố sau khi xác minh deploy thành công; release gate chỉ đáng tin khi metadata version/environment đúng. Pact matching không tự kiểm tra server production đang chạy build nào.

### Tình huống E — Proxy có auth, backend vẫn mở

Nhóm đặt Broker sau gateway có SSO, nhưng một URL backend nội bộ vẫn truy cập trực tiếp được mà không có auth. Developer đã có network access nội bộ.

**Câu hỏi:** Gateway đã bảo vệ Broker chưa?

**Phân tích:** Chưa đủ. Có đường bypass. Cần giới hạn truy cập backend, bảo vệ route/port, xác minh API và UI qua đúng entry point và kiểm tra negative access từ đường không được phép.

### Tình huống F — 403 được “sửa” bằng admin token

Provider verification job chỉ cần publish verification results. Nó nhận `403`, nên team thay secret bằng token admin.

**Câu hỏi:** Vì sao giải pháp này nguy hiểm?

**Phân tích:** Quyền được nâng quá mức; nếu workflow bị xâm phạm, token admin có thể tác động vượt xa việc công bố result. Cần xác định permission thực sự thiếu và cấp loại credential phù hợp, hoặc kiểm soát bù trừ nếu Broker không hỗ trợ scope hẹp hơn.

### Tình huống G — Token bị lộ nhưng tất cả test vẫn xanh

Credential provider CI có quyền publish result bị in ra build log công khai. Sau đó Broker vẫn báo Pact verification PASS.

**Câu hỏi:** Có nên tiếp tục tin kết quả?

**Phân tích:** Cần xử lý lộ credential và đánh giá provenance của các kết quả xuất bản trong khoảng rủi ro. Test màu xanh không chứng minh lịch sử Broker không bị ghi giả. Thu hồi/rotation, rà log/audit và chạy lại verification trong môi trường tin cậy khi cần trước khi tiếp tục release.

## Kết luận

**Xác thực** cho biết ai hoặc workload nào đang truy cập Pact Broker. **Phân quyền** giới hạn họ được đọc Pact, công bố hợp đồng, công bố kết quả xác minh, ghi nhận triển khai hay quản trị hệ thống. **Kiểm toán** cung cấp dấu vết để xác định dữ liệu và chính sách đã bị thay đổi bởi ai, khi nào.

Trong thực hành Java/Spring với Pact JVM, cần đặc biệt tách danh tính của **consumer publisher**, **provider verifier**, **release/deployment pipeline** và **platform administrator**. Dùng credential bất biến về mục đích, quản lý secrets trong CI, bảo vệ kết nối HTTPS và không giả định rằng mọi bản triển khai Pact Broker đều có cùng RBAC hoặc token scopes.

Khi các quyền này được thực thi và kiểm chứng đúng, Pact Broker mới có thể đóng vai trò **nguồn bằng chứng tương thích đáng tin cậy** cho Pact content, provider verification và dữ liệu triển khai. Một pipeline xanh chỉ có giá trị phát hành khi cả **nội dung hợp đồng**, **nguồn gốc kết quả** và **quyền của bên ghi bằng chứng** đều đáng tin.

