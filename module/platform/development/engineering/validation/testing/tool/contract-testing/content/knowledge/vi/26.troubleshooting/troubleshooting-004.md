# Không tìm thấy pact file hoặc không có tương tác để xác minh

Trong Pact contract testing, provider verification cần lấy được Pact file chứa các interactions mà consumer đã công bố, chọn đúng các Pact dành cho provider đang kiểm tra, rồi thực thi từng interaction trên provider implementation. Khi quy trình báo “Pact file not found” hoặc “no interactions to verify”, hai thông báo này có thể xuất hiện ở những tầng rất khác nhau:

- **Không tìm thấy Pact file:** verifier không đọc được nguồn contract đã cấu hình, chẳng hạn local folder sai, file chưa được sinh, artifact chưa được publish hoặc Pact Broker không truy cập được.
- **Không có interaction để xác minh:** verifier có thể đã kết nối nguồn contract nhưng không chọn được Pact phù hợp với provider/version selectors, hoặc Pact được tải về không chứa interaction nào thuộc phạm vi đang chạy.
- **Có Pact nhưng test không thực thi:** test template không được JUnit discover, provider name không khớp, test bị filter/skip hoặc provider verification được cấu hình sai.
- **Consumer contract chưa được tạo/publish:** consumer test không tạo Pact file hợp lệ hoặc build không công bố Pact lên Broker, nên provider không có dữ liệu để verify.

Đừng xử lý tất cả bằng cách tạo một file JSON rỗng hoặc tắt verification. Cần lần theo nguồn Pact, danh tính consumer/provider, version/branch selection, nội dung interactions và test execution. Bài này hướng dẫn chẩn đoán các lớp đó trong Java/Spring với Pact JVM và Pact Broker, đồng thời phân biệt chúng với Spring Cloud Contract. Các annotation, property và plugin có thể thay đổi theo Pact JVM version; hãy đối chiếu với phiên bản đang ghim trong dự án.

## 1. Hiểu chính xác thông báo lỗi

Một provider verification có thể đọc Pact từ local folder hoặc Pact Broker. Sau đó nó chọn Pact tương ứng với provider name, consumer versions/branches và policy của lần verify. Nếu không có dữ liệu được chọn, kết quả thường là không có interactions hoặc không có Pact nào để verify.

| Triệu chứng | Điều đã xảy ra | Lớp cần kiểm tra đầu tiên |
|---|---|---|
| File path does not exist | Local source không có file ở path yêu cầu | `@PactFolder`, working directory, output path |
| No pact files found | Folder có thể tồn tại nhưng không có file phù hợp | File naming, extension, generation/publish |
| Failed to load pact | Có file nhưng JSON/spec không đọc được | JSON format, encoding, Pact specification |
| Could not connect to Pact Broker | Nguồn remote không truy cập được | URL, DNS, TLS, credentials |
| No pacts found for provider | Broker/local source không có Pact được chọn cho provider | Provider name, published Pact, selectors |
| No interactions to verify | Pact selection rỗng hoặc Pact không có interaction trong scope | Interaction content, filters, selectors |
| Provider test not discovered | JUnit không chạy verification template | Test engine, annotation, test task/filter |
| Verification passes with zero tests | Pipeline không thực thi interaction nào nhưng vẫn xanh | Test count, CI gate, report validation |

Cùng một dòng “no interactions” có thể là kết quả hợp lệ nếu selector không tìm Pact nào, hoặc là cấu hình sai nếu dự án kỳ vọng consumer đã publish Pact. Hãy kiểm tra số Pact và số interaction thực tế trước khi kết luận.

## 2. Phân biệt nguồn Pact local và Pact Broker

Pact JVM có thể tải contract từ nhiều nguồn. Hai cách thường gặp trong provider verification:

1. **Local Pact folder:** file JSON được cung cấp trong filesystem, thường thông qua annotation/configuration kiểu `@PactFolder`.
2. **Pact Broker:** provider verifier lấy Pact đã publish từ Broker, thường thông qua annotation/configuration kiểu `@PactBroker` hoặc plugin verifier.

Hai nguồn này có cách debug khác nhau. Khi dùng Broker, không nhất thiết phải có Pact file nằm trong repository provider. Verifier có thể tải contract trực tiếp từ Broker trong lúc chạy. Vì vậy, việc tìm một file JSON trong source tree không phải lúc nào cũng đúng hướng.

| Câu hỏi | Local folder | Pact Broker |
|---|---|---|
| Contract nằm ở đâu? | Thư mục trên filesystem | Broker server |
| Điều kiện chính | File có thật, đúng path và format | Pact đã publish, Broker truy cập được |
| Danh tính provider | Tên trong Pact phải khớp provider verifier | Provider name và selection policy phải khớp |
| Version selection | Thường dựa trên tập file được nạp | Consumer version selectors, branch/tag/deployment policy |
| Lỗi thường gặp | Sai working directory, file chưa sinh | Chưa publish, sai URL/auth, selector loại Pact |
| Bằng chứng | File được load và interactions được đọc | Broker response, selected Pact list, verification record |

### 2.1. Đừng trộn Pact Broker với message broker

Pact Broker lưu trữ Pact contracts và verification/deployment records. Kafka, RabbitMQ hay ActiveMQ vận chuyển business messages. Nếu provider verifier không tìm được Pact trên Pact Broker, việc kiểm tra Kafka topic không giải quyết vấn đề.

Tương tự, một Maven repository chứa SCC stub JAR không tự trở thành Pact Broker. Xác định chính xác tool/source mà verifier đang dùng.

## 3. Local Pact folder: kiểm tra path trước

Một provider test JUnit 5 có thể dùng cấu hình tương tự:

```java
@Provider("orders-api")
@PactFolder("pacts")
class OrdersProviderVerificationTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là ví dụ theo convention Pact JVM JUnit 5. Package imports, annotation location và cách cấu hình target phụ thuộc Pact JVM version. Ý nghĩa quan trọng là verifier được chỉ dẫn tìm Pact trong folder `pacts` theo working directory/classpath convention của runner đang dùng.

Các lỗi path thường gặp:

- Folder `pacts` nằm ở module khác với working directory của test.
- Pact files được tạo ở `build/pacts` nhưng provider test lại tìm `src/test/resources/pacts`.
- CI chạy test từ subproject nên relative path được resolve khác local.
- Folder chưa được checkout hoặc không được đưa vào test resources.
- File có extension khác hoặc tên file không theo convention của loader.
- File được generate sau khi test task đã chạy.
- Case sensitivity khác nhau giữa Windows/macOS và Linux runner.
- File tồn tại nhưng process test không có quyền đọc.

### 3.1. Kiểm tra working directory và path thực

Relative path được resolve theo quy tắc của loader và process; không nên suy đoán nó luôn tương đối với source file annotation. Trong CI, in ra working directory và cấu hình Pact root/folder mà test thực sự sử dụng. Nếu dùng absolute path, đảm bảo path đó tồn tại trên runner và không phụ thuộc máy developer.

### 3.2. Quy ước tên file

Pact JVM thường tạo file theo tên consumer-provider, ví dụ:

```text
checkout-service-orders-api.json
```

Đây là convention thường gặp, không phải cơ sở duy nhất để xác nhận identity. Hãy mở JSON và kiểm tra hai trường `consumer.name` và `provider.name`. Không đổi tên file để che việc provider name bên trong Pact sai; tên file và metadata phải nhất quán.

### 3.3. Kiểm tra Pact file có thực sự được tạo

Nếu local Pact folder rỗng:
1. Kiểm tra consumer Pact test có chạy không.
2. Kiểm tra test có gọi method được gắn Pact interaction không.
3. Xác nhận Pact consumer/provider names.
4. Kiểm tra Pact JVM output directory.
5. Kiểm tra quyền ghi của test process.
6. Kiểm tra build không xóa output trước khi provider test đọc.
7. Xác nhận consumer build tạo artifact JSON chứ không chỉ chạy unit tests khác.

Không tự tạo Pact JSON rỗng để làm verifier hết báo lỗi. Một file không có interaction không thể cung cấp bằng chứng provider compatibility.

## 4. Consumer test có tạo Pact file không?

Pact file thường được tạo từ consumer-side Pact test. Một test có thể khai báo interaction bằng `@Pact` và chạy client qua Pact mock server.

Ví dụ khái niệm:

```java
@ExtendWith(PactConsumerTestExt.class)
class CheckoutOrderClientPactTest {

    @Pact(consumer = "checkout-service", provider = "orders-api")
    RequestResponsePact getOrder(PactDslWithProvider builder) {
        return builder
            .given("order ord-100 exists")
            .uponReceiving("a request for order ord-100")
                .method("GET")
                .path("/api/orders/ord-100")
            .willRespondWith()
                .status(200)
                .body(new PactDslJsonBody()
                    .stringValue("orderId", "ord-100")
                    .stringValue("status", "CONFIRMED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "getOrder")
    void readsOrder(MockServer mockServer) {
        // Cấu hình client thật trỏ tới mockServer.
        // Gọi client và assert kết quả ứng dụng.
    }
}
```

Đây là skeleton minh họa; signature của mock server, extension và annotation phải khớp Pact JVM version. Consumer test cần thực thi interaction qua mock server để kiểm tra client. Chỉ khai báo method `@Pact` nhưng test không được discover hoặc không chạy không tạo ra bằng chứng consumer contract được thực thi như dự định.

### 4.1. Những lý do consumer build không sinh Pact

- Test class không được JUnit discover.
- Pact consumer extension không được đăng ký.
- Method chứa `@Pact` không được tham chiếu từ test.
- Test task exclude package/tag/class.
- Test bị disabled hoặc skipped.
- Build chỉ chạy unit test task khác, không chạy Pact test source set.
- Pact output directory được cấu hình sang nơi khác.
- Consumer test fail trước khi Pact được ghi.
- File được ghi vào workspace nhưng artifact publication không upload nó.

Đọc test report và log của consumer build. Đừng kết luận file chưa được sinh chỉ vì không thấy nó trong thư mục mặc định; có thể output path đã được tùy chỉnh.

## 5. Xác nhận Pact file có interactions

Một Pact file có metadata consumer/provider và danh sách interactions. Ví dụ rút gọn:

```json
{
  "consumer": {
    "name": "checkout-service"
  },
  "provider": {
    "name": "orders-api"
  },
  "interactions": [
    {
      "description": "a request for order ord-100",
      "providerStates": [
        {
          "name": "order ord-100 exists"
        }
      ],
      "request": {
        "method": "GET",
        "path": "/api/orders/ord-100"
      },
      "response": {
        "status": 200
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

Ví dụ chỉ minh họa cấu trúc; file thực có thể có matching rules, generators, headers, body, plugin metadata và các trường khác. Hãy kiểm tra:
- `consumer.name`.
- `provider.name`.
- `interactions` có tồn tại và không rỗng.
- Mỗi interaction có description và request/response hoặc message content phù hợp.
- Pact specification version mà verifier hỗ trợ.
- JSON parse được và không bị truncate.

### 5.1. Pact không có interaction không phải là Pact hữu ích

Một Pact JSON có `interactions` rỗng hoặc không có interactions phù hợp với provider verification không thể kiểm tra behavior. Không nên coi việc đọc được metadata là PASS. Cần quay lại consumer tests để xác định interaction dự kiến ở đâu.

Với message Pact, cấu trúc interaction có thể chứa message contents/metadata thay vì HTTP request/response. Hãy dùng verifier phù hợp loại Pact và đừng đọc message contract như một HTTP Pact bị thiếu request.

## 6. Provider name phải khớp với Pact

Pact selection dựa trên provider identity. Ví dụ Pact ghi:

```json
{
  "consumer": { "name": "checkout-service" },
  "provider": { "name": "orders-api" }
}
```

Provider test lại khai báo:

```java
@Provider("order-service")
class OrderProviderTest {
    // ...
}
```

Hai tên khác nhau: `orders-api` và `order-service`. Verifier có thể không chọn Pact như mong đợi hoặc báo không tìm thấy contract phù hợp.

Quy tắc:
- Dùng cùng provider name đã công bố trong Pact.
- Giữ tên ổn định qua các build.
- Không dùng display name khác nhau giữa module/repository.
- Nếu đổi tên participant, xử lý như thay đổi identity có kế hoạch, không chỉ đổi annotation.
- Xem Broker/provider configuration để xác nhận chính xác provider name được truy vấn.

Consumer name cũng quan trọng khi dùng selectors. Một Pact có thể tồn tại trên Broker nhưng bị loại vì consumer version/branch không nằm trong tập được chọn.

## 7. Pact Broker: kiểm tra publish trước khi kiểm tra provider

Khi provider verifier lấy Pact từ Broker, consumer build phải publish Pact thành công. Consumer test PASS nhưng không publish Pact thì provider không có contract mới để tải.

Các bước kiểm tra:
1. Consumer Pact test đã chạy và tạo Pact không?
2. Consumer build có bước publish Pact không?
3. Broker URL trong publisher có đúng không?
4. Credentials có quyền publish không?
5. Publish log có xác nhận consumer/provider/version không?
6. Pact Broker có lưu Pact tương ứng không?
7. Provider verifier truy vấn đúng Broker instance không?

### 7.1. Consumer version và branch metadata

Pact Broker lưu Pact gắn với consumer version, và workflow có thể gắn branch/tag. Nếu publish thiếu version hoặc branch metadata, provider selector theo branch/deployed/released có thể không chọn được Pact đó.

Version nên là định danh build/commit có thể truy vết, không phải một chuỗi tùy tiện thay đổi mỗi lần. Branch name cũng phải được chuẩn hóa giữa consumer publisher và provider selector.

### 7.2. Publish Pact từ consumer build

Một số cấu hình Pact JVM publish bằng Gradle/Maven plugin hoặc task riêng. Ví dụ minh họa về thông tin cần cấu hình:

```text
Pact Broker URL
Consumer application version
Consumer branch
Authentication / token
Pact file source directory
Publish task wired after consumer Pact tests
```

Property names và task names khác nhau theo Pact JVM plugin version. Không sao chép một cấu hình Gradle cũ vào plugin mới mà không đối chiếu tài liệu của version. Điều quan trọng là publish task phải nhận đúng file Pact được tạo và gắn đúng consumer version/branch.

### 7.3. Broker không truy cập được khác với không có Pact

Phân biệt:
- DNS/TLS/connection timeout: verifier chưa truy cập được Broker.
- 401: credentials thiếu/sai.
- 403: đã xác thực nhưng không có quyền.
- 404: URL/path hoặc resource không tồn tại; cần kiểm tra endpoint và API route.
- HTTP thành công nhưng selected Pact list rỗng: truy vấn chạy được nhưng selection không tìm Pact phù hợp.

Đừng xử lý lỗi kết nối bằng cách chuyển verifier sang local folder cũ mà không ghi nhận nguồn contract đã thay đổi. Fallback âm thầm có thể làm provider verify một Pact stale.

## 8. Consumer version selectors có thể loại Pact

Pact Broker có thể lưu nhiều Pact versions cho một provider. Provider verification thường dùng selectors để chọn các consumer versions cần xác minh. Nếu selectors quá hẹp hoặc không đồng nhất metadata, verifier có thể không tìm được Pact.

Các dạng selection policy thường gặp:
- Latest Pact của mỗi consumer.
- Pact của consumer branch đang phát triển.
- Pact của các consumer version đã deployed/released trong môi trường.
- Pact từ một branch cụ thể.
- Pact theo tag hoặc policy migration.
- Pending/WIP pacts theo cấu hình để hỗ trợ contract mới đang phát triển.

Tên selector/API cụ thể phụ thuộc Pact JVM và Broker version. Hãy xác minh selector được serialize/gửi đúng tới Broker.

### 8.1. Branch mismatch

Ví dụ:
- Consumer publish Pact trên branch `feature/new-checkout`.
- Provider verifier chỉ chọn branch `main`.
- Pact mới tồn tại trên Broker nhưng không nằm trong selection.

Cách sửa:
- Xác nhận branch mà consumer publisher đã gắn vào Pact version.
- Xác nhận branch selectors của provider.
- Nếu muốn verify feature branch, thêm selector phù hợp.
- Không mở rộng thành “lấy mọi Pact mọi branch” nếu pipeline không thể xử lý noise/duplicate versions.

### 8.2. Deployed/released selectors

Một provider release gate thường cần kiểm tra các consumer versions đang deployed hoặc released trong môi trường. Nếu consumer deployment record chưa được publish, selector dựa trên deployment có thể không tìm thấy Pact. Kiểm tra deployment metadata và môi trường được truy vấn; không thay bằng latest một cách mù quáng vì latest có thể chưa được deploy.

### 8.3. Pending và WIP pacts

Pending/WIP có thể giúp provider nhận biết Pact mới đang được phát triển và xử lý verification failures theo policy. Chúng không thay thế việc đảm bảo Pact được chọn. Nếu không có Pact nào được truy vấn, việc bật pending không thể tạo ra interaction không tồn tại.

## 9. Consumer/provider selection và provider version

Provider verifier cũng cần biết provider version đang được xác minh. Version này giúp gắn verification result với build thực tế và hỗ trợ compatibility/deployment decisions.

Kiểm tra:
- Provider version được truyền vào verifier có phải commit/build hiện tại?
- Provider branch metadata có được khai báo?
- Broker selector có yêu cầu provider branch tương ứng?
- Verification result có được publish sau khi tests chạy?
- Provider test đang dùng đúng Broker URL và provider name?

Nếu provider version thiếu hoặc sai, Pact có thể được tải nhưng evidence gắn sai identity. Đây là lỗi provenance khác với missing Pact.

### 9.1. Không dùng một version giả định

Dùng `0.0.0` hoặc version constant cho mọi provider builds khiến Broker không thể phân biệt build. Dùng build number/commit SHA hoặc version strategy của dự án. Giữ tính ổn định trong cùng một pipeline run.

## 10. Provider verification JUnit 5: xác nhận test template được chạy

Một provider test có thể dùng `@TestTemplate` và `PactVerificationInvocationContextProvider`. Nếu JUnit Platform không discover class/template, verifier không chạy dù Pact file có tồn tại.

Ví dụ cấu trúc:

```java
@Provider("orders-api")
@PactBroker
class OrdersProviderVerificationTest {

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Đây là cấu trúc khái niệm phổ biến của Pact JVM JUnit 5. Cần kiểm tra package/import và extension dependency của version đang dùng. Với local file source, annotation loader có thể là `@PactFolder`; với Broker source, dùng Broker loader/configuration phù hợp.

Các lỗi test discovery:
- Thiếu JUnit Jupiter engine.
- Test task không dùng JUnit Platform.
- Test class không được đặt trong source set được chạy.
- Class/method bị exclude bởi tag/filter.
- `@TestTemplate` hoặc extension không đúng.
- Pact provider JUnit dependency không có trên test runtime.
- Có nhiều Pact JVM module không đồng bộ version.
- Test bị disabled/assumption abort.

Kiểm tra JUnit XML và test report. Nếu không có invocation cho từng interaction, chưa có verification evidence.

## 11. Phân biệt “không có Pact” với “test không chạy”

Có ba số lượng cần theo dõi:
1. Số Pact files/contracts được load.
2. Số interactions được chọn để verify.
3. Số interaction test invocations thực sự chạy.

Ví dụ:
- 0 Pact loaded → nguồn/local path/Broker selection.
- 2 Pacts loaded, 0 interactions → file rỗng, unsupported interaction type hoặc selection/filter.
- 2 Pacts, 5 interactions, 0 invocations → JUnit/template/engine/test filtering.
- 2 Pacts, 5 interactions, 5 invocations, 1 fail → provider behavior mismatch thật hoặc provider state/target issue.

CI nên ghi các con số này riêng, không chỉ in “verification task completed”.

## 12. Pact file có nhưng provider không nhận được interaction

Một Pact có thể chứa nhiều interactions nhưng provider test chỉ verify một phần do filter/selection. Các nguyên nhân:
- Consumer version selectors chọn Pact khác với file developer đang mở.
- Provider name không trùng.
- Pact specification/interaction type không được verifier version hỗ trợ.
- Provider verification config filter interactions theo description hoặc source.
- Test task chạy một subset class/method.
- Pact file chứa HTTP interactions nhưng verifier được cấu hình cho message provider, hoặc ngược lại.
- Provider state/test setup làm interaction fail trước khi request được gửi; đây là fail, không phải zero selection.

Hãy xem log loaded Pact, selected Pact, interaction description và JUnit invocation. Tên log chính xác khác version, nhưng phải tìm được bằng chứng cho từng tầng.

### 12.1. HTTP Pact và message Pact

HTTP Pact có request/response interactions. Message Pact có message content và metadata, không cần HTTP endpoint. Nếu provider test dùng HTTP target cho message provider hoặc ngược lại, có thể không có interaction được xử lý đúng. Chọn verifier module/test harness tương ứng.

### 12.2. Plugin-based Pact interactions

Pact plugins có thể mở rộng interaction/transport formats. Verifier cần plugin phù hợp và version tương thích. Nếu Pact file dùng plugin content nhưng provider verifier không cài/resolve plugin, file có thể tải được nhưng interaction không được thực thi như dự kiến. Kiểm tra plugin metadata và verifier logs; không xóa interaction chỉ để tránh lỗi.

## 13. File bị hỏng hoặc Pact specification không tương thích

Nếu file tồn tại nhưng load fail, kiểm tra:
- JSON syntax và encoding.
- File bị truncate khi artifact upload/download.
- Merge conflict markers hoặc manual edits.
- Pact specification version.
- Interaction structure.
- Matching rules/generators.
- Plugin metadata và plugin version.
- Pact JVM verifier version.

Không tự sửa JSON bằng cách xóa field/interaction mà không biết nguồn. Ưu tiên tạo lại Pact từ consumer tests và publish artifact mới. Pact file là contract artifact; sửa tay có thể làm lệch evidence và khó truy vết.

### 13.1. Không tạo file rỗng để chữa missing Pact

Một file JSON tối thiểu có `consumer`, `provider`, `interactions: []` không thể chứng minh provider đáp ứng consumer behavior. Nó chỉ biến lỗi “not found” thành “zero interactions” hoặc một validation error khác. Cần khôi phục consumer contract generation/publish, không tạo placeholder.

## 14. Local folder và Broker cùng tồn tại: tránh đọc nhầm nguồn

Một project có thể hỗ trợ cả local Pact folder và Broker. Nếu cấu hình môi trường local dùng `@PactFolder`, còn CI dùng `@PactBroker`, kết quả có thể khác nhau:
- Developer verify Pact mới nhất trong workspace.
- CI verify Pact đã publish từ build trước.
- Local file có branch mới nhưng Broker chưa nhận.
- Broker có nhiều versions còn local folder chỉ có một file.
- Annotation/profile khác nhau giữa local và CI.

Hãy log rõ nguồn đang dùng trong mỗi run. Không dùng fallback local khi Broker unavailable mà không đánh dấu run là dùng local source. Verification evidence cần ghi chính xác contract source/version.

## 15. Consumer/provider names và version selectors: ví dụ đầy đủ

Giả sử:
- Consumer name: `checkout-service`.
- Provider name: `orders-api`.
- Consumer version: `cmt-8f32a1`.
- Consumer branch: `main`.
- Provider version: `pmt-a91d44`.

Pact Broker lưu Pact được publish từ consumer build. Provider verification cần:
1. Query provider `orders-api`.
2. Chọn Pact từ consumer `checkout-service` theo selector policy.
3. Lấy interactions trong Pact.
4. Gửi request hoặc gọi message provider tương ứng.
5. Đánh giá response/message.
6. Publish verification result gắn với provider version `pmt-a91d44`.

Nếu consumer publish với provider name `order-service` thay vì `orders-api`, query cho `orders-api` có thể không tìm thấy Pact. Nếu consumer publish branch `feature/checkout` nhưng provider chỉ chọn `main`, Pact mới có thể bị loại.

Không sửa tên participant để ép tìm thấy một file cũ. Xác định canonical identity mà hai repository thống nhất.

## 16. Kiểm tra consumer publish pipeline

Một consumer pipeline thường cần:
- Chạy consumer Pact tests.
- Tạo Pact files.
- Publish Pact lên Broker.
- Gắn consumer version.
- Gắn branch metadata nếu dùng branch selectors.
- Lưu publish result và artifact links.

Nếu test task và publish task không có dependency đúng, pipeline có thể publish trước khi file mới được tạo hoặc publish file cũ còn trong output directory.

### 16.1. Tránh publish stale files

Trước khi publish, đảm bảo output directory chỉ chứa Pact files của build dự kiến. Build sạch hoặc dùng output directory tách biệt theo module/run. Nếu workspace tái sử dụng, file cũ có thể bị upload cùng Pact mới và tạo selection không rõ.

### 16.2. Publish result phải được kiểm tra

Không chỉ nhìn thấy task publish trong pipeline. Cần kiểm tra:
- Broker nhận đúng consumer/provider pair.
- Version/branch đúng.
- Pact revision/content được lưu.
- Publish task không bị skip.
- Authentication và response thành công.

## 17. Kiểm tra provider verification pipeline

Provider build cần:
- Provider name đúng.
- Pact source đúng (folder hoặc Broker).
- Consumer selectors đúng policy.
- Provider version/branch được gắn.
- Test framework/engine discover verification tests.
- Provider target được cấu hình.
- Provider states chuẩn bị dữ liệu cần thiết.
- Interaction count được ghi nhận.
- Verification result được publish nếu workflow yêu cầu.

Một provider verification run không tìm được Pact có thể kết thúc mà không kiểm tra implementation. CI phải phân biệt “không có contract được chọn” với “tất cả selected interactions PASS”.

### 17.1. Không biến zero interaction thành PASS mặc định

Nếu dự án mong đợi ít nhất một consumer Pact cho provider, thêm guard/check dựa trên số Pact và interaction được chọn. Nếu một module thật sự không có consumer contract trong một môi trường, ghi nhận trạng thái đó rõ ràng theo policy; đừng gắn nhãn provider verified.

### 17.2. Verification result publish sau khi test chạy

Nếu provider test không chạy interaction, không publish result giả định PASS. Verification record cần gắn với Pact version/provider version thực sự đã được kiểm tra.

## 18. Log cần có để chẩn đoán nhanh

Một log hữu ích cần trả lời:

| Câu hỏi | Dữ liệu cần tìm |
|---|---|
| Nguồn Pact là gì? | Local folder/Broker/plugin |
| Đường dẫn nào được đọc? | Resolved Pact root/file paths |
| Broker nào được gọi? | Broker URL/environment |
| Provider name nào được query? | Provider participant |
| Pact nào được chọn? | Consumer/provider pair và version |
| Selector nào được áp dụng? | Branch/tag/deployed/released/latest policy |
| Bao nhiêu Pact được load? | Pact count |
| Bao nhiêu interactions được chọn? | Interaction count |
| Bao nhiêu test invocation chạy? | JUnit report/count |
| Provider target là gì? | Host/port/context or message provider |
| Result được publish chưa? | Verification publish status/provider version |

Không bật debug logging toàn bộ trong production nếu log có thể chứa payload nhạy cảm. Trong CI test, dùng log phù hợp và redact tokens/PII.

## 19. Ma trận lỗi và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Việc kiểm tra đầu tiên |
|---|---|---|
| Local folder không tồn tại | Relative path/working directory sai | In working directory và Pact folder |
| Folder rỗng | Consumer tests không sinh Pact | Consumer test report/output directory |
| File JSON không parse | File hỏng/spec không hỗ trợ | JSON/spec/plugin version |
| Broker connection timeout | Network/DNS/TLS | Broker URL và runner connectivity |
| Broker 401/403 | Credentials/permissions | Token, user role, read permission |
| Broker trả 0 Pact | Chưa publish hoặc provider name sai | Pact list/provider identity |
| Pact tồn tại nhưng selector không chọn | Branch/version/deployment selector | Consumer metadata và selector policy |
| Pact có interactions rỗng | Consumer Pact không có behavior được ghi | Consumer test definition/execution |
| Pact có HTTP interaction nhưng verifier message-only | Sai verifier type | HTTP/message provider setup |
| JUnit không có interaction invocation | Engine/template/filter | Test discovery/report |
| Provider name mismatch | Participant identity khác nhau | Pact JSON và `@Provider` |
| Consumer branch không được chọn | Branch metadata thiếu/sai | Publisher và Broker selectors |
| Local pass, CI không tìm Pact | Nguồn/working directory khác | Compare local/CI config |
| Test xanh với zero interactions | Gate quá lỏng | Interaction count guard |
| Pact file load nhưng plugin interaction fail | Plugin thiếu/version mismatch | Plugin metadata/runtime |

## 20. Runbook khắc phục theo từng tình huống

### A. Local Pact file không tìm thấy

1. Xác nhận test dùng `@PactFolder` hay một loader khác.
2. In working directory và resolved folder.
3. Xác nhận consumer build đã tạo Pact.
4. Kiểm tra file name, extension và JSON.
5. Xác nhận `consumer.name`/`provider.name`.
6. Chạy provider test với đúng folder và kiểm tra loaded Pact count.
7. Nếu CI dùng Broker, đừng thay source mà không ghi nhận.

### B. Pact Broker không có Pact

1. Xác nhận consumer Pact test đã chạy.
2. Xác nhận Pact file được tạo.
3. Xác nhận publish task đã chạy và thành công.
4. Kiểm tra Broker URL, credentials và quyền publish/read.
5. Kiểm tra consumer version/branch metadata.
6. Query đúng provider name.
7. Kiểm tra Pact pair và version trong Broker.
8. Chạy lại provider selector và xác nhận selected Pact count.

### C. Pact có nhưng không có interactions

1. Đọc `interactions` trong Pact JSON.
2. Xác định HTTP hay message Pact.
3. Xác nhận consumer test đã exercise interaction.
4. Kiểm tra Pact file có bị truncate/merge conflict không.
5. Tạo lại Pact từ consumer test, không tạo JSON rỗng.
6. Publish Pact version mới và truy vết revision.

### D. Có interactions nhưng provider test không chạy

1. Xác nhận JUnit Jupiter/runner dependency.
2. Kiểm tra `@TestTemplate` và Pact extension.
3. Kiểm tra test source set/filter/tag.
4. Đọc JUnit XML và interaction invocation count.
5. Kiểm tra provider target/base class.
6. Xác nhận test result được ghi nhận và publish đúng version.

### E. Có interaction nhưng provider verification fail

Đây không còn là “không tìm thấy Pact”. Kiểm tra:
- Request/response hoặc message payload.
- Provider state.
- Test database/fixtures.
- Matching rules.
- Security/tenant setup.
- Provider target/context path.
- Serializer/deserializer.

Không giảm selectors hoặc xóa interaction để biến failure thành zero tests.

## 21. Bài tập phân loại

### Tình huống A — local folder rỗng

Provider test dùng `@PactFolder("pacts")`. Folder có thật nhưng không có JSON.

**Kết luận:** nguồn local không có Pact file. Kiểm tra consumer build, output directory và artifact handoff; không tạo file placeholder.

### Tình huống B — file có nhưng provider name khác

Pact JSON ghi provider `orders-api`, test annotation khai `order-service`.

**Kết luận:** participant identity mismatch. Thống nhất canonical provider name và truy vấn lại.

### Tình huống C — Broker có Pact nhưng branch không được chọn

Consumer publish Pact từ branch `feature/new-flow`, provider selectors chỉ chọn branch `main`.

**Kết luận:** Pact tồn tại nhưng selection policy loại nó. Kiểm tra branch metadata và thêm selector phù hợp với mục tiêu run.

### Tình huống D — Pact có `interactions: []`

JSON đọc được, consumer/provider names đúng, nhưng không có interaction.

**Kết luận:** file không chứa behavior để verify. Điều tra consumer Pact tests/generation và publish artifact mới.

### Tình huống E — JUnit report không có test

Broker query trả về một Pact có ba interactions, nhưng JUnit report có 0 invocation.

**Kết luận:** test discovery/template/engine/filter có vấn đề. Chưa có provider verification evidence.

### Tình huống F — Broker unavailable nhưng local Pact cũ vẫn tồn tại

Developer chạy local folder và PASS; CI dùng Broker nhưng network lỗi.

**Kết luận:** hai run dùng nguồn khác nhau. Không coi local PASS là bằng chứng CI đã verify Pact version đang được chọn trên Broker.

### Tình huống G — Consumer publish không gắn branch

Provider selectors yêu cầu matching branch, Pact Broker có Pact version nhưng không có branch metadata phù hợp.

**Kết luận:** sửa consumer publish metadata hoặc selection policy theo release process; không đổi provider name để tìm Pact khác.

### Tình huống H — Message Pact bị chạy bằng HTTP verifier

Pact chứa message content/metadata, provider test lại cấu hình HTTP target và không có request interaction.

**Kết luận:** chọn đúng message provider verification harness. Không chuyển message Pact thành HTTP Pact giả tạo.

## 22. Checklist trước khi kết luận provider đã được verify

- [ ] Đã xác định nguồn Pact: local folder hay Pact Broker.
- [ ] Nếu local, folder tồn tại và có Pact files đúng path.
- [ ] Consumer build đã tạo Pact từ test được thực thi.
- [ ] Pact JSON parse được và specification được verifier hỗ trợ.
- [ ] `consumer.name` và `provider.name` đúng canonical identities.
- [ ] `interactions` không rỗng và có loại interaction phù hợp.
- [ ] Nếu dùng Broker, consumer đã publish Pact thành công.
- [ ] Broker URL, credentials và permissions đúng.
- [ ] Consumer version/branch metadata được gắn.
- [ ] Provider selectors chọn đúng consumer versions/branches.
- [ ] Provider version/branch được gắn với build đang verify.
- [ ] Provider JUnit test template được discover.
- [ ] Số Pact được load và số interactions được chọn được ghi nhận.
- [ ] Số invocation thực tế phù hợp số interactions.
- [ ] Provider target/base class/message harness đúng.
- [ ] Provider states và test data được chuẩn bị.
- [ ] Không có test bị skip/filter ngoài ý muốn.
- [ ] Zero Pact/zero interaction được phân loại rõ, không mặc định PASS.
- [ ] Verification result chỉ publish sau khi interactions chạy và đạt.
- [ ] Evidence gắn đúng Pact revision và provider build.
- [ ] Không dùng file rỗng hoặc fallback Pact cũ để che lỗi.
- [ ] Pact Broker không bị nhầm với Kafka/RabbitMQ hoặc SCC stub repository.

## Kết luận

“Không tìm thấy Pact file” thường là lỗi nguồn dữ liệu: local path, consumer generation, publication, Broker URL/credentials hoặc artifact handoff. “Không có interaction để xác minh” thường là lỗi selection/nội dung: consumer-provider identity, branch/version selectors, Pact rỗng, interaction type không phù hợp hoặc test filtering/discovery. Một provider test không chạy interaction nào không thể được xem là provider verification PASS.

Với Pact JVM và Java/Spring, hãy theo dõi ba con số: **Pact được load, interactions được chọn và test invocations thực sự chạy**. Đối chiếu local folder hoặc Pact Broker source, kiểm tra participant names, consumer version/branch, provider version, test engine và report. Chỉ ghi nhận verification khi đúng Pact revision đã được chọn, mọi interaction cần thiết thực sự chạy và kết quả được gắn với provider build tương ứng. Cách làm này giữ CI/CD minh bạch, ngăn zero-test false green và giúp nhóm phân biệt lỗi contract publication với lỗi implementation.

