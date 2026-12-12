# Chẩn đoán stub thiếu, không khớp hoặc chưa được xác minh

Trong consumer contract test, Spring Cloud Contract Stub Runner có nhiệm vụ tìm stub artifact, khởi chạy HTTP stub server và cung cấp endpoint cho client của consumer. Khi test lỗi, ba biểu hiện thường bị gộp thành “stub không hoạt động”:

1. **Stub thiếu:** artifact không được tìm thấy, không tải được hoặc không có server tương ứng được khởi chạy.
2. **Stub không khớp:** server đã chạy nhưng request của consumer không match mapping nào, hoặc match nhầm mapping và trả response khác mong đợi.
3. **Stub chưa được xác minh:** artifact tồn tại và consumer test có thể chạy xanh, nhưng không có bằng chứng provider implementation đã được kiểm tra với contract tương ứng.

Ba tình huống có nguyên nhân và cách xử lý khác nhau. Nếu Stub Runner không resolve được artifact thì cần điều tra tọa độ, version và repository. Nếu HTTP request không match thì cần so sánh method, path, query, headers và body. Nếu artifact chưa được xác minh thì cần kiểm tra provider verification và quy trình publication; việc sửa URL hay thêm WireMock mapping không thể tạo ra bằng chứng còn thiếu.

Bài thuộc chương **Stub Runner** của module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là chẩn đoán theo từng lớp từ dependency resolution đến HTTP matching và verification provenance, sử dụng log/report có chọn lọc, kiểm tra artifact coordinates, phân biệt lỗi test setup với incompatibility và thiết lập quy trình khôi phục có thể tái lập. Cú pháp annotation/property có thể thay đổi theo SCC version; các ví dụ cần được đối chiếu với release train và dependency đang ghim trong dự án.

## 1. Phân loại lỗi trước khi sửa

Bắt đầu bằng câu hỏi: **Stub Runner đã tìm được artifact, khởi chạy server và nhận request chưa?**

| Nhóm lỗi | Dấu hiệu thường gặp | Bằng chứng cần lấy |
|---|---|---|
| Stub thiếu / resolve thất bại | Không tìm thấy artifact, download error, repository 401/404, không có port | Dependency coordinates, resolver log, repository URL, resolved version |
| Stub server không khởi chạy | Artifact đã resolve nhưng startup/port error | Stub Runner startup log, port allocation, WireMock startup error |
| Request không khớp | Server đã chạy nhưng trả 404 hoặc unmatched request | Request thực tế, mapping, mismatch report |
| Match sai mapping | Có response nhưng status/body không như mong đợi | Tất cả mappings cạnh tranh, priority, request matchers |
| Stub stale | Consumer dùng response cũ dù provider contract đã đổi | Artifact version, resolved cache, contract commit/digest |
| Chưa được xác minh | Stub JAR tồn tại, consumer test xanh nhưng không thấy provider verification report | CI run, generated test count, test reports, publication gate |
| Sai target | Test gọi nhầm provider thật hoặc port khác | Base URL, Stub Runner port, HTTP client configuration |

Không bắt đầu bằng việc viết thêm mapping. Trước tiên cần biết request đang thất bại ở **artifact resolution**, **server startup**, **HTTP matching** hay **bằng chứng verification**.

### 1.1. Một trình tự điều tra ngắn

```text
Consumer test fails
  |
  +--> Did Stub Runner resolve the requested artifact?
  |       |
  |       +-- No -> coordinates / version / repository / auth / cache
  |       |
  |       +-- Yes
  |            |
  |            +--> Did the stub server start and expose a port?
  |                    |
  |                    +-- No -> startup / port / mapping parse / dependency
  |                    |
  |                    +-- Yes
  |                         |
  |                         +--> Did the consumer request reach that port?
  |                                |
  |                                +-- No -> base URL / client config / proxy
  |                                |
  |                                +-- Yes -> request matching / wrong mapping
  |
  +--> Separately: is this artifact backed by provider verification evidence?
```

Bước cuối cùng là một kiểm tra độc lập. Consumer test có thể chạy với stub dù provider verification chưa từng chạy.

## 2. Lỗi stub không được tìm thấy: kiểm tra artifact coordinates

Stub Runner không tìm stub bằng tên hiển thị của service. Nó resolve artifact theo tọa độ, thường gồm:

- Group ID.
- Artifact ID.
- Version.
- Classifier, thường là `stubs`.
- Extension/package type.
- Stub repository mode và repository configuration.

Ví dụ tọa độ minh họa:

```text
com.example.platform:orders-api:1.4.2:stubs
```

Nếu producer publish `orders-api` version `1.4.2` nhưng consumer yêu cầu `orders-api` version `1.4.1`, Stub Runner không tự suy luận rằng có thể dùng version mới hơn. Cũng không nên giả định classifier mặc định giống nhau ở mọi build.

### 2.1. Đối chiếu publisher và consumer

| Thành phần | Producer publication | Consumer Stub Runner |
|---|---|---|
| Group ID | Namespace đã publish | Phải trùng |
| Artifact ID | Tên artifact stub | Phải trùng |
| Version | Version được publish | Version được resolve |
| Classifier | Ví dụ `stubs` | Phải khớp convention |
| Repository | Nơi artifact được upload | Nơi Stub Runner tìm kiếm |
| Credentials | Quyền publish | Quyền đọc/download |
| Package | Stub JAR thực tế | Extension/resolver mong đợi |

Đọc lại tọa độ từ build output hoặc CI publication log. Đừng suy luận artifact ID từ tên service hoặc đổi version tùy tiện chỉ để tìm được một JAR nào đó.

### 2.2. Ví dụ khai báo consumer

Một cấu hình annotation thường gặp:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {
    // Consumer test sử dụng Stub Runner.
}
```

Đây là ví dụ theo convention phổ biến của SCC; cú pháp tọa độ, annotation và package cần khớp version dự án. Port `0` thường biểu thị dynamic port trong cấu hình Stub Runner tương ứng. Nếu version đang dùng có DSL/property khác, lấy tài liệu của chính version đó làm chuẩn.

Các lỗi thường gặp:

- Group hoặc artifact ID sai một ký tự.
- Version consumer yêu cầu chưa được publish.
- Classifier không khớp artifact thực tế.
- Producer publish application JAR nhưng consumer tìm stub JAR.
- Consumer đang dùng version cũ trong property hoặc test annotation.
- Repository URL không được cấu hình trong test runtime.
- Repository credentials có trong Gradle nhưng không được chuyển tới Stub Runner resolver.

## 3. Chọn đúng Stub Runner mode và repository

SCC Stub Runner có thể tìm artifacts từ những nguồn khác nhau, thường gồm local repository, remote repository hoặc classpath. Tên mode và property chính xác phụ thuộc version.

| Nguồn | Khi phù hợp | Lỗi thường gặp |
|---|---|---|
| Local repository | Developer đã cài stub artifact vào local Maven repository | JAR chưa được install, local cache là version cũ |
| Remote repository | CI/consumer repository tải artifact từ repository manager | URL/auth/network/metadata lỗi |
| Classpath | Stub resources đã được đóng gói trong test classpath | Resources thiếu hoặc package path sai |

Không giả định local mode sẽ tự tìm JAR trong thư mục build của producer. Artifact cần được publish/install theo layout mà resolver mong đợi. Cũng không giả định remote mode dùng cùng credentials với Gradle dependency resolution; một số cấu hình có resolver/client riêng.

### 3.1. Kiểm tra repository access

Khi log báo 401/403:
- 401 thường chỉ ra credentials thiếu, sai hoặc hết hạn.
- 403 thường chỉ ra identity đã xác thực nhưng không có quyền đọc artifact.
- Không chuyển repository sang anonymous access để làm test xanh.
- Không đưa password/token vào source, command history hoặc CI logs.

Khi báo 404:
- Kiểm tra group/artifact/version/classifier.
- Kiểm tra repository path và repository metadata.
- Xác nhận artifact đã publish thành công.
- Phân biệt artifact không tồn tại với repository endpoint sai.

Khi timeout/TLS/DNS:
- Kiểm tra network runner, proxy, certificate trust và DNS.
- Retry có giới hạn cho lỗi tạm thời.
- Không đổi sang version khác mà không ghi nhận vì có thể che lỗi publication.

### 3.2. Kiểm tra resolved dependency/artifact

Trong quá trình debug, cần ghi rõ artifact Stub Runner đã resolve, không chỉ cấu hình mà developer nghĩ đang dùng. Với Gradle, có thể xem dependency resolution hoặc repository logs theo cơ chế dự án; với Maven, kiểm tra effective dependency/repository configuration. Đây là thao tác của người học trong project, không phải kết quả được suy ra chỉ từ annotation.

## 4. Phân biệt artifact không tồn tại với stub server không khởi chạy

Artifact có thể resolve thành công nhưng server không sẵn sàng.

Các nguyên nhân phổ biến:

- Stub JAR không có mapping files đúng layout.
- Mapping JSON không parse được.
- Port cố định đã được process khác chiếm.
- Stub Runner không khởi tạo đúng số server/ID.
- Thiếu dependency tương thích giữa Stub Runner và WireMock integration.
- Test context bị đóng trước khi consumer test chạy.
- Server startup exception bị che bởi một lỗi context khác.

### 4.1. Đọc log theo mốc

Tìm những sự kiện theo thứ tự:

1. Stub artifact coordinates được yêu cầu.
2. Artifact được resolve/download.
3. Mapping files được tìm thấy và load.
4. Stub server được tạo.
5. Port được bind.
6. Stub Runner công bố port theo producer ID.
7. Consumer test bắt đầu.

Nếu log dừng ở bước 2, đừng debug HTTP request matching. Nếu mapping load thất bại ở bước 3, đừng sửa client base URL. Nếu server đã bind port nhưng client không kết nối được, kiểm tra target URL và lifecycle.

### 4.2. Port cố định và dynamic port

Dùng dynamic port giúp tránh xung đột giữa các test process và CI workers. Consumer nên lấy port từ Stub Runner API/annotation tương ứng thay vì hardcode `8080` hoặc `8090`.

Ví dụ:

```java
@StubRunnerPort("orders-api")
int ordersStubPort;

@Test
void usesTheResolvedStub() {
    String baseUrl = "http://localhost:" + ordersStubPort;
    // Tạo client thật với baseUrl này và gửi request.
}
```

Producer ID truyền cho `@StubRunnerPort` phải khớp ID/coordinate mapping mà Stub Runner nhận diện theo version. Nếu port chưa được inject, hãy kiểm tra test lifecycle và annotation scanning.

## 5. Request đã tới server nhưng không match mapping

Đây là lỗi khác với “stub không tìm thấy”. Stub server có thể chạy bình thường, nhưng request không khớp mapping. WireMock-compatible server thường trả 404 cho request không có stub mapping tương ứng, kèm diagnostic về closest unmatched request nếu logging/extension hỗ trợ.

Ví dụ mapping kỳ vọng:

```http
GET /api/orders/ord-100
Accept: application/json
```

Consumer thực tế gửi:

```http
GET /orders/ord-100
Accept: application/json
```

Server đã nhận request nhưng path thiếu prefix `/api`. Tải lại JAR không giải quyết vấn đề nếu mapping vẫn đúng và request vẫn sai.

### 5.1. So sánh request từng thành phần

| Thành phần | Contract/stub | Request thực tế | Điều cần kiểm tra |
|---|---|---|---|
| Method | GET | POST | Client method annotation/builder |
| Path | /api/orders/ord-100 | /orders/ord-100 | Base path/context path |
| Query | status=CONFIRMED | status=confirmed | Case/value semantics |
| Header | Accept: application/json | Accept thiếu | Client interceptor |
| Content-Type | application/json | application/json;charset=UTF-8 | Matcher/media type |
| Body | orderId=ord-100 | orderId bị thiếu | Serializer/DTO mapping |

Đừng chỉ so sánh raw URL. Query parameter có thể được biểu diễn khác nhau về thứ tự; parameter lặp, missing và empty lại có thể mang semantics khác.

### 5.2. Kiểm tra base URL và path composition

Một client có thể khai báo base URL đã chứa prefix `/api` rồi method path lại thêm `/api/orders`, tạo ra `/api/api/orders`. Một client khác có thể loại prefix trong reverse proxy nhưng stub mapping không mô tả boundary đó.

Ghi lại URI cuối cùng mà HTTP client gửi. Nếu consumer test dùng production client bean, thay base URL sang Stub Runner port và giữ nguyên path construction/interceptors.

### 5.3. Trailing slash và encoding

`/orders/ord-100` và `/orders/ord-100/` không phải lúc nào cũng được matcher xem là giống nhau. Path variable có ký tự đặc biệt cũng cần encode thống nhất. Kiểm tra:
- Slash cuối.
- `%2F` so với `%252F`.
- Space và dấu `+`.
- Unicode.
- Query value có `&` hoặc `=`.
- Client encode tự động hay code nối chuỗi.

Không nới matcher thành regex quá rộng để chấp nhận mọi đường dẫn. Mapping phải thể hiện API boundary được công bố.

## 6. Query parameters: missing, empty, duplicate và default

Stub không match có thể do query serialization khác nhau:

```text
?status=CONFIRMED
?status=confirmed
?status=
(no status parameter)
?tag=java&tag=spring
?tag=java,spring
```

Các trường hợp trên không nhất thiết tương đương. Spring controller có thể bind query lặp vào list, còn comma-separated cần conversion riêng. Parameter rỗng cũng khác parameter vắng mặt; default value phía provider không có nghĩa consumer đã gửi cùng request.

Khi mismatch:
1. Xem query names và values trong request thực.
2. Kiểm tra parameter có lặp hay không.
3. Kiểm tra empty/missing/null.
4. Kiểm tra default value được thêm bởi client hay chỉ áp dụng phía server.
5. Chỉ nới matching rule khi API thực sự cho phép các biến thể đó.

## 7. Headers và body: mapping đúng nhưng vẫn trả 404

Một số stub mappings có thể yêu cầu header/body matcher. Request sai ở bất kỳ điều kiện nào cũng có thể không match.

Headers thường gây lỗi:
- `Accept`.
- `Content-Type`.
- `Authorization`.
- `X-Tenant-Id`.
- `API-Version`.
- `Accept-Language`.
- `Idempotency-Key`.

Body matching có thể phụ thuộc:
- Field bắt buộc/thiếu.
- Kiểu string/number/boolean.
- JSON path.
- Exact value hoặc regex/type matcher.
- Array order.
- Null so với field vắng mặt.

Ví dụ request body contract:

```json
{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

Consumer gửi:

```json
{
  "customerId": "cust-123",
  "amountMinor": "12500"
}
```

JSON number và JSON string khác kiểu. Nếu contract yêu cầu number, việc provider code có thể parse string ở một endpoint khác không làm stub tự chấp nhận nó.

### 7.1. Authorization không nên bị bỏ qua tùy tiện

Nếu production client thêm token qua interceptor nhưng consumer test tạo client khác, request tới stub có thể thiếu header. Ngược lại, stub mapping có thể không yêu cầu auth trong khi provider thật cần auth. Hãy quyết định auth có thuộc contract interaction cần bảo vệ không; không lưu token thật trong contract/stub artifacts.

### 7.2. Tenant header và isolation

Nếu provider route dữ liệu theo tenant, mapping/test phải thể hiện tenant context consumer cần gửi. Bỏ `X-Tenant-Id` khỏi test có thể che lỗi gửi sai tenant. Dùng tenant IDs giả và provider state cô lập; không dùng dữ liệu khách hàng thật.

## 8. Khi mapping có nhiều điều kiện hoặc match nhầm

Một request có thể match nhiều mappings nếu matchers quá rộng hoặc hai mappings chồng lấn. Khi đó server trả response của mapping được chọn theo quy tắc priority/order của WireMock-compatible implementation và cấu hình generator.

Ví dụ hai mappings:

```text
Mapping A: GET /api/orders/ord-100
Mapping B: GET /api/orders/.*
```

Nếu mapping B rộng và priority cao hơn theo cấu hình, nó có thể trả response mặc định trước khi mapping A cụ thể được chọn. Kết quả là consumer nhận status/body không mong đợi dù request có vẻ hợp contract.

Điều tra:
- Liệt kê tất cả mappings cho cùng method/path.
- So sánh exact/regex/path-template matchers.
- Kiểm tra priority/order nếu mapping engine hỗ trợ.
- Tìm mapping catch-all.
- Kiểm tra request headers/body khiến mapping cụ thể bị loại.
- Xác nhận artifact version chỉ chứa mappings dự kiến.

Ưu tiên exact path và matcher hẹp cho behavior quan trọng. Dùng catch-all có chủ đích cho fallback/error handling, không để nó che interaction cụ thể.

## 9. Phân biệt sai response với không match

Khi test báo status/body khác mong đợi, cần xác định:
- Request không match và nhận default 404?
- Request match một mapping khác?
- Request match đúng mapping nhưng response fixture sai?
- Consumer client gọi provider thật thay vì stub?
- Response được biến đổi bởi client decoder/interceptor?

Ví dụ:
- HTTP 404 từ stub thường gợi ý unmatched request, nhưng cũng có thể là response 404 được khai báo có chủ đích.
- HTTP 200 với body cũ có thể do artifact stale hoặc match nhầm mapping.
- HTTP 500 có thể do stub server startup/runtime error hoặc response mapping mô tả 500.
- Connection refused thường là port/server lifecycle, không phải request matcher.

Hãy đọc **request journal/near-miss report** hoặc diagnostic mà mock server cung cấp. Đừng suy luận nguyên nhân chỉ từ status code.

## 10. Stub stale hoặc version không như dự kiến

Một consumer có thể tải được stub nhưng đó là version cũ:

- Annotation pin `1.4.1` trong khi producer đã publish `1.4.2`.
- Version property được override bởi profile khác.
- Local repository chứa JAR cũ cùng version.
- Remote repository không cho phép redeploy nhưng pipeline nghĩ đã cập nhật.
- Dynamic/latest selector resolve khác nhau giữa local và CI.
- Gradle/Maven cache giữ artifact đã resolve trước đó.
- Test chạy với classifier khác.

### 10.1. Ghi resolved coordinates vào test log

Mỗi consumer test quan trọng nên có khả năng xác định:
- Producer artifact coordinates.
- Resolved version.
- Classifier.
- Repository/mode.
- Stub Runner server port.
- CI build/commit của consumer.
- Contract artifact digest hoặc metadata nếu quy trình lưu.

Không chỉ ghi “orders stub started”. Ghi identity cụ thể để tái hiện.

### 10.2. Không overwrite cùng version

Nếu producer đã publish stub `1.4.2` rồi sau đó muốn thay mapping, phát hành version mới. Cùng tọa độ immutable nhưng nội dung khác làm consumer test không tái lập, cache gây hành vi khác nhau và verification evidence không còn khớp artifact.

Nếu repository cho phép redeploy snapshot, hãy hiểu rõ semantics snapshot metadata. Với release artifact dùng làm evidence, ưu tiên immutable version/digest.

## 11. Stub tồn tại nhưng chưa được xác minh

Đây là lỗi nguy hiểm nhất vì consumer test có thể xanh. Cần phân biệt:

| Trạng thái | Ý nghĩa |
|---|---|
| Contract source tồn tại | Có mô tả interaction |
| Stub mappings được sinh | Có thể mô phỏng request/response |
| Stub JAR được publish | Consumer có thể tải artifact |
| Consumer test PASS | Client hoạt động với stub đã dùng |
| Provider verification PASS | Provider build đã được test với contract interactions |
| Verified publication gate PASS | CI bảo đảm artifact stub tương ứng được publish sau verification thành công |

Chỉ ba dòng đầu không chứng minh provider tương thích. Consumer test PASS cũng không thay thế provider verification.

### 11.1. Các nguyên nhân chưa có evidence

- Generated provider tests không được sinh.
- Contract DSL directory sai.
- JUnit engine không discover tests.
- Test task bị skip hoặc filter hết generated classes.
- CI dùng `continue-on-error` và vẫn publish.
- Provider verification fail nhưng artifact publication không bị chặn.
- Stub được tạo từ commit khác với commit chạy provider tests.
- Artifact cùng version bị overwrite.
- Test report không được lưu hoặc không gắn với provider build.
- Contract selection bỏ sót interaction/consumer đang deployed.
- Test có 0 interactions nhưng job vẫn báo success.

### 11.2. Cách kiểm tra verification evidence

Lấy bằng chứng từ pipeline producer:
1. Commit/contract revision được verify.
2. Provider application build/version.
3. Generated test source và số test được discover.
4. JUnit XML/Gradle test report.
5. Test result không bị skipped.
6. Provider test outcome PASS.
7. Stub artifact coordinates/digest được publish.
8. CI gate chứng minh publication phụ thuộc test PASS.

Không chỉ dựa vào tên JAR hoặc README ghi “verified”. Nếu không có evidence, phân loại artifact là **generated stub, verification chưa được xác nhận**.

## 12. Stub Runner và Pact: không nhầm artifact/evidence

Module có cả Pact và SCC. Cần phân biệt:

| Khía cạnh | SCC Stub Runner | Pact |
|---|---|---|
| Stub source | SCC DSL tạo WireMock-compatible mappings | Pact interactions do consumer test tạo |
| Consumer runtime | Stub Runner khởi chạy stub từ artifact | Pact mock server phục vụ interaction |
| Provider verification | Generated tests từ SCC DSL | Pact provider verifier replay Pact |
| Artifact exchange | Stub JAR trong Maven/Ivy repository hoặc classpath | Pact Broker lưu Pact và verification records |
| Evidence | Provider test reports + publication gate | Verification result gắn participant/version trên Broker |
| Deployment gate | Theo release policy của tổ chức | Broker có thể hỗ trợ `can-i-deploy` với records phù hợp |

Một Pact consumer test PASS chỉ chứng minh client khớp Pact mock server. Provider verification mới chứng minh provider đáp ứng Pact đã chọn. Tương tự, SCC stub JAR được sinh không mặc nhiên có provider evidence.

Không upload SCC stub JAR rồi gọi nó là Pact. Không dùng một generated stub artifact để suy ra Broker có verification record. Hai luồng có thể bổ sung nhau nhưng cần phân biệt nguồn và bằng chứng.

## 13. Quy trình chẩn đoán theo thứ tự

Dùng quy trình này để tránh thay đổi nhiều lớp cùng lúc.

### Bước 1 — xác định test target

Ghi:
- Test class/method.
- Consumer participant.
- Provider/stub ID.
- Base URL/port.
- Stub Runner mode.
- Artifact version dự kiến.

### Bước 2 — xác nhận artifact resolution

- Stub Runner có log coordinates không?
- Repository có trả artifact không?
- Classifier/version có đúng không?
- Artifact có chứa mapping files?
- Có lỗi auth, TLS, DNS hoặc metadata?

### Bước 3 — xác nhận server startup

- Server có bind port?
- Port có được inject vào test?
- Test context có giữ server sống trong thời gian request?
- Có mapping parse/startup exception?

### Bước 4 — xác nhận request tới đúng server

- Consumer client base URL có dùng port của Stub Runner?
- Không gọi provider thật/staging?
- Có proxy hoặc environment variable override?
- URI cuối cùng là gì?

### Bước 5 — đối chiếu request mapping

So sánh method, path, query, headers, body và matching rules. Lấy request journal/near misses nếu có.

### Bước 6 — kiểm tra response mapping

Xác nhận request match mapping nào, mapping đó trả status/header/body nào, và có mapping cạnh tranh hay không.

### Bước 7 — kiểm tra version và provenance

Ghi resolved coordinates/digest; xác nhận provider verification chạy trên cùng contract revision và stub artifact được publish sau PASS.

### Bước 8 — tái hiện một lần với scope nhỏ

Chạy một consumer test/interaction bị lỗi sau khi đã ghi lại resolved version và request. Không thay contract, matcher, dependency version và base URL đồng thời.

## 14. Ví dụ Java/Spring: consumer gọi sai port

Một test có Stub Runner annotation:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.platform:orders-api:1.4.2:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class CheckoutOrderClientTest {

    @StubRunnerPort("orders-api")
    int ordersPort;

    @Autowired
    CheckoutOrderClient client;

    @Test
    void loadsOrder() {
        // Client cần được cấu hình base URL tới stub server.
        OrderDto order = client.find("ord-100");
        assertEquals("CONFIRMED", order.status());
    }
}
```

Giả sử `CheckoutOrderClient` vẫn có base URL `http://orders-api:8080` từ application test properties. Stub Runner lại mở port dynamic 49152. Test không gọi stub; nó có thể:
- Connection refused nếu hostname không tồn tại.
- Gọi service khác nếu hostname resolve.
- Pass nhầm nếu staging trả cùng data.

Sửa là inject port vào client test configuration hoặc override base URL đúng cách. Không hardcode port ngẫu nhiên vào source và không để fallback sang production/staging.

### 14.1. Cấu hình base URL cho test

Một cách khái niệm là dùng property override hoặc test bean:

```java
@TestConfiguration
class StubTargetConfiguration {

    @Bean
    @Primary
    OrdersApiProperties ordersApiProperties(int port) {
        return new OrdersApiProperties("http://localhost:" + port);
    }
}
```

Đây là skeleton phụ thuộc cấu trúc properties của project; cách inject port có thể cần lifecycle-aware configuration vì port được tạo khi Stub Runner khởi động. Dùng API/property support của SCC version để wiring đúng thứ tự. Mục tiêu là consumer client sử dụng đúng dynamic port, không phải sao chép ví dụ nguyên văn vào mọi ứng dụng.

## 15. Ví dụ mismatch: path và header

Contract stub mong:

```http
GET /api/orders/ord-100
Accept: application/json
X-Tenant-Id: tenant-10
```

Request thực tế:

```http
GET /orders/ord-100
Accept: application/json
```

Hai điểm lệch:
1. Path thiếu prefix `/api`.
2. Header `X-Tenant-Id` bị thiếu.

Quy trình:
- Xem client base URL và method path để tìm prefix bị bỏ.
- Xem tenant interceptor có được cấu hình trong consumer test context không.
- Xác nhận contract có thực sự yêu cầu tenant header.
- Dùng cùng client bean production với base URL thay bằng Stub Runner port.
- Chạy lại interaction và xem request journal.

Không sửa stub thành path `/orders/...` và bỏ tenant matcher nếu API consumer phải gọi endpoint có tenant scope.

## 16. Ví dụ artifact stale: test chạy với stub version cũ

Tình huống:
- Consumer pin `orders-api:1.4.1:stubs`.
- Provider đã thêm field `currency` trong contract 1.4.2.
- Consumer test vẫn nhận response không có `currency`.
- Team nghĩ Stub Runner không tải artifact mới.

Trước hết kiểm tra consumer thực sự yêu cầu version nào. Nếu test pin 1.4.1 thì nó đang làm đúng cấu hình. Quyết định cần đưa ra:
- Consumer có cần contract mới không?
- Provider 1.4.2 có được verify và publish chưa?
- Có cần cập nhật consumer dependency version?
- Có consumer production versions nào còn phụ thuộc contract cũ?

Không đổi version trong lúc debug mà không lưu resolved coordinates. Nếu cần test cả hai versions, tạo test scenarios rõ ràng và pin từng artifact.

## 17. Khi generated stub được publish dù provider verification chưa đạt

Một pipeline sai có thể có cấu trúc:

```text
generateContractTests
verifierStubsJar
publish
test (optional / allowed to fail)
```

Nếu publication chạy trước test hoặc test failure không chặn job, stub artifact vẫn có thể được tải. Consumer test xanh chỉ phản ánh stub mappings, không phải provider behavior.

Một release flow an toàn hơn về mặt policy:

```text
Resolve contract source revision
  -> Generate provider tests
  -> Compile and discover generated tests
  -> Run provider verification
  -> Confirm required tests PASS and are not skipped
  -> Generate/package stubs from the same contract revision
  -> Publish immutable artifact
  -> Record artifact coordinates and verification run
```

Task names/order thực tế phụ thuộc Gradle plugin version và project build. Cần cấu hình dependency/gate rõ, không dựa vào thứ tự task ngẫu nhiên. Nếu provider tests fail, giữ artifact candidate ở trạng thái chưa verified và chặn publication theo policy.

### 17.1. 0 tests phải là failure của evidence gate

Một CI job có thể trả exit code 0 khi không có tests được discover. Nếu contract count kỳ vọng lớn hơn 0, hãy kiểm tra generated test count hoặc report summary và fail gate khi không có interaction nào chạy ngoài trường hợp được phê duyệt.

### 17.2. Contract source và stub artifact phải cùng revision

Nếu CI verify commit A nhưng sau đó generation/package dùng working tree commit B, kết quả verification không áp dụng cho artifact B. Dùng clean checkout, immutable commit reference và artifact digest để liên kết.

## 18. Log cần có để chẩn đoán nhanh

Một bộ log có cấu trúc nên chứa:

| Trường | Ví dụ | Vì sao cần |
|---|---|---|
| Consumer test | `CheckoutOrderClientTest.loadsOrder` | Định vị test |
| Provider ID | `orders-api` | Định vị stub server |
| Coordinates | `com.example.platform:orders-api:1.4.2:stubs` | Truy vết artifact |
| Repository mode | `REMOTE` | Biết nguồn resolution |
| Resolved version/digest | `1.4.2 / sha256:…` | Phát hiện stale/overwrite |
| Stub port | `49152` | Kiểm tra target |
| Request method/path | `GET /api/orders/ord-100` | So khớp mapping |
| Query/header summary | Các giá trị đã redact | Phát hiện mismatch |
| Matched mapping ID | `orders-get-by-id` | Biết response source |
| Provider verification run | CI run/commit/provider version | Kiểm tra evidence |
| Publication status | `PUBLISHED_AFTER_PASS` | Truy vết gate |

Không log token, password, cookie nhạy cảm, PII hoặc raw body có dữ liệu khách hàng. Dùng correlation ID và redaction. Diagnostic tốt phải đủ để so sánh request mà không biến log thành nơi lưu secret.

## 19. Ma trận lỗi và hành động khắc phục

| Triệu chứng | Nhóm lỗi | Hành động đầu tiên |
|---|---|---|
| Artifact not found | Stub thiếu | Kiểm tra coordinates/version/classifier/repository |
| 401 khi tải stub | Repository auth | Kiểm tra secret/identity/read permission |
| 403 khi tải stub | Repository authorization | Sửa quyền đọc đúng artifact |
| Timeout/DNS/TLS | Repository/network | Kiểm tra runner/proxy/certificate |
| Mapping file parse error | Stub package lỗi | Kiểm tra JAR contents/generator/version |
| Port already in use | Startup | Dùng dynamic port và isolate test context |
| Connection refused | Server/target | Xác nhận startup và port injection |
| HTTP 404 unmatched | Request mismatch | Xem request journal/near misses |
| HTTP 200 body sai | Wrong mapping/stale artifact | Kiểm tra mapping priority và version |
| Test gọi staging | Wrong target | Override base URL và chặn fallback |
| Stub version cũ | Version/cache | Xem resolved coordinates, immutable version |
| Consumer PASS, provider drift | Chưa có provider evidence | Kiểm tra provider verification gate |
| Stub published after provider FAIL | CI gate sai | Chặn publication và sửa task dependency |
| Provider test count 0 | Test discovery/contract selection | Kiểm tra generated source/reports |
| Provider verification report thiếu | Evidence retention/gate | Lưu report, gắn commit/build/artifact |
| Match mọi request | Matcher quá rộng | Siết path/query/header/body matcher |
| Match mapping khác | Mapping overlap/priority | Xem tất cả mappings và request conditions |

## 20. Chẩn đoán theo HTTP status và lỗi kết nối

Status chỉ là dấu hiệu, không tự nói nguyên nhân:

| Kết quả | Diễn giải có thể | Phân biệt |
|---|---|---|
| DNS error | Host không resolve | Request chưa tới stub |
| Connection refused | Không có server nghe port | Startup/port/target |
| Timeout | Server/network chậm hoặc request treo | Xem stub health và request journal |
| 404 | Unmatched request hoặc mapping cố ý trả 404 | Đọc near-miss và mapping ID |
| 405 | Path match nhưng method không được hỗ trợ hoặc mapping response 405 | So method và response source |
| 401/403 | Mapping có auth condition hoặc response cố ý; cũng có thể gọi provider thật | Xác nhận target và mapping |
| 415 | Content-Type không match/response được khai báo | So Content-Type/body |
| 406 | Accept negotiation/mapping condition | So Accept |
| 500 | Stub runtime/mapping hoặc response có chủ đích | Xem server log và matched mapping |

Nếu test dùng Stub Runner nhưng HTTP target là provider thật, status code có thể phản ánh provider. Vì vậy trước khi điều tra mapping, xác nhận host/port của request.

## 21. Những lỗi dễ che khuất nguyên nhân

Tránh các thao tác sau trong quá trình debug:

- Đổi sang `latest` khi không biết version hiện tại.
- Thêm fallback URL sang staging khi stub không khởi động.
- Bỏ toàn bộ header/body matchers để mọi request đều pass.
- Thêm mapping catch-all trả 200.
- Cho phép test fail nhưng vẫn publish artifact verified.
- Dùng artifact local chưa rõ commit.
- Xóa cache/repository state trước khi ghi lại resolved coordinates.
- Chạy lại nhiều test song song với shared fixed port.
- Sửa consumer DTO để chấp nhận payload sai mà không xác nhận API semantics.
- Gọi stub generated là verified chỉ vì có JAR.
- Tắt security filter hoặc tenant matcher để chữa 401/403 mà không hiểu behavior cần bảo vệ.

Một thay đổi debug tốt phải chỉ ra giả thuyết, một bằng chứng trước sửa và kết quả sau sửa. Nếu đổi nhiều biến cùng lúc, khó biết nguyên nhân nào thực sự được giải quyết.

## 22. Quy trình khôi phục sau khi sửa

Sau khi tìm được nguyên nhân, khôi phục theo nhóm:

### Nếu stub thiếu
1. Sửa tọa độ/version/repository/auth.
2. Xác nhận artifact đúng được resolve.
3. Ghi resolved coordinates/digest.
4. Chạy lại consumer test với đúng artifact.

### Nếu stub server không chạy
1. Sửa mapping package/dependency/port setup.
2. Xác nhận startup log và port.
3. Xác nhận lifecycle tồn tại suốt test.
4. Chạy lại một test nhỏ.

### Nếu request không match
1. Lấy request thực tế.
2. So method/path/query/header/body.
3. Sửa client hoặc contract theo API semantics.
4. Tái sinh stub từ contract nguồn nếu contract thay đổi.
5. Chạy lại consumer test.

### Nếu stub chưa được xác minh
1. Xác định contract source revision và provider build.
2. Sinh và discover generated provider tests.
3. Chạy đúng test mode/base class/fixture.
4. Xác nhận required tests PASS, không skip/0 tests.
5. Package stub từ cùng revision.
6. Publish immutable artifact mới sau gate.
7. Cập nhật consumer version có kiểm soát.

Không dùng consumer test PASS để thay bước provider verification.

## 23. Bài tập: xác định đúng lớp lỗi

### Tình huống A — không tìm thấy stub

Log cho thấy consumer yêu cầu `orders-api:1.4.2:stubs`, repository trả 404. Provider đã publish `1.4.1`.

**Kết luận:** stub thiếu theo tọa độ được yêu cầu. Xác nhận version đúng cần dùng; publish version 1.4.2 nếu đã sẵn sàng hoặc cập nhật consumer có chủ đích. Không tự động fallback sang 1.4.1 mà không ghi nhận.

### Tình huống B — server chạy nhưng trả 404

Stub Runner log đã bind port. Request journal ghi `GET /orders/ord-100`, mapping yêu cầu `GET /api/orders/ord-100`.

**Kết luận:** request không khớp path. Kiểm tra base URL/path composition của client.

### Tình huống C — trả response sai dù path đúng

Hai mapping cùng match `GET /api/orders/ord-100`; mapping catch-all trả body mặc định được chọn.

**Kết luận:** mapping overlap/priority. Siết điều kiện hoặc sửa priority, không thêm mapping thứ ba rộng hơn.

### Tình huống D — test xanh nhưng provider implementation đã xóa field

Consumer dùng stub JAR được sinh từ contract cũ. Provider mới không còn `orderId`; không có provider verification report cho build mới.

**Kết luận:** artifact stale và thiếu evidence. Tạo contract/provider verification mới, gate publication và nâng stub version.

### Tình huống E — generated provider tests có 0 tests

Gradle build xanh, nhưng test report không có generated contract interactions.

**Kết luận:** chưa có verification. Điều tra DSL directory, generation, source set, test discovery và filters. Chặn nhãn verified.

### Tình huống F — stub chỉ chạy trên máy developer

Developer đã cài stub vào local repository; CI remote repository không có artifact.

**Kết luận:** môi trường local che thiếu publication. Publish artifact vào repository dùng chung hoặc cấu hình classpath artifact có chủ đích; không phụ thuộc local cache.

### Tình huống G — request thiếu tenant header

Mapping yêu cầu `X-Tenant-Id` nhưng test client không chạy interceptor.

**Kết luận:** test client configuration không giống production client. Wiring lại bean/interceptor và giữ contract tenant requirement nếu nó là behavior thực.

### Tình huống H — Stub Runner đã khởi chạy nhưng consumer gọi provider thật

Client lấy base URL từ environment variable `ORDERS_API_URL`, override test property không có hiệu lực.

**Kết luận:** wrong target. Log host/port, sửa property injection và thêm assertion để test không thể âm thầm dùng URL thật.

## 24. Checklist trước khi kết luận đã sửa xong

- [ ] Đã xác định lỗi thuộc resolution, startup, request matching, version hay verification provenance.
- [ ] Artifact coordinates gồm group/artifact/version/classifier đúng.
- [ ] Repository mode và URL đúng cho local/CI.
- [ ] Credentials có quyền đọc artifact, không lộ secret.
- [ ] Resolved artifact version/digest đã được ghi nhận.
- [ ] Stub JAR có mappings và mappings parse thành công.
- [ ] Stub server thực sự bind port và lifecycle ổn định.
- [ ] Consumer client dùng port do Stub Runner cung cấp.
- [ ] Test không fallback sang provider staging/production.
- [ ] Request method/path/query/header/body đã được so sánh với mapping.
- [ ] Missing/empty/duplicate query semantics được giữ đúng.
- [ ] Content-Type/Accept/auth/tenant conditions được kiểm tra có chủ đích.
- [ ] Không có mapping overlap/catch-all che mapping cụ thể.
- [ ] Response status/body đến từ mapping dự kiến.
- [ ] Contract/stub version không stale hoặc bị overwrite.
- [ ] Generated provider tests được sinh và discover.
- [ ] Số interactions chạy phù hợp kỳ vọng, không phải 0 ngoài chủ đích.
- [ ] Provider verification PASS trên provider build và contract revision tương ứng.
- [ ] Stub artifact được package từ cùng contract revision đã verify.
- [ ] CI chặn publication khi verification fail/skip/thiếu evidence.
- [ ] Artifact version/digest immutable và truy vết được.
- [ ] Consumer test dùng client thật và assertions đúng behavior.
- [ ] Pact Broker evidence không bị nhầm với SCC stub artifact.
- [ ] Log/report đủ chẩn đoán nhưng đã redact credentials/PII.

## Kết luận

Khi Stub Runner báo thiếu stub, request không match hoặc artifact chưa được xác minh, hãy xử lý theo ba lớp riêng. **Stub thiếu** là vấn đề coordinates, version, repository, credentials hoặc package. **Stub không khớp** là vấn đề request target và matching rules: method, path, query, header, body, encoding hoặc mapping overlap. **Stub chưa được xác minh** là vấn đề provenance: generated provider tests không chạy/không PASS, artifact không cùng revision hoặc CI vẫn publish khi thiếu evidence.

Với Java/Spring, chuỗi tin cậy cần nối contract DSL, generated provider verification, immutable stub artifact và consumer test dùng đúng Stub Runner port/version. Stub Runner giúp consumer test độc lập provider runtime, nhưng không tự xác minh provider. Hãy lưu resolved coordinates, request diagnostics và provider test reports; chỉ gọi artifact là verified khi có bằng chứng provider tương ứng và publication gate đã thực thi. Cách phân loại này giúp sửa đúng lớp lỗi, tránh nới matcher hoặc fallback sang service thật, đồng thời giữ consumer tests nhanh và tái lập.

