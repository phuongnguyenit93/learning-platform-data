# Giới hạn tính năng theo Pact Specification và thư viện đang sử dụng

Trong contract testing với **Pact**, viết được một matcher trong mã Java chưa đủ để khẳng định toàn bộ chuỗi kiểm thử hiểu và thực thi đúng matcher đó. Consumer có thể dùng Pact JVM để sinh một tệp pact hợp lệ theo một phiên bản **Pact Specification**, nhưng một provider verifier cũ, một plugin chưa được cài hoặc một bước chuyển đổi định dạng có thể không hỗ trợ đầy đủ những quy tắc trong tệp ấy.

Đây là vấn đề đặc biệt quan trọng với các hệ thống **Java/Spring** có nhiều nhóm phát triển và triển khai độc lập. Một bên nâng phiên bản Pact JVM để dùng matcher mới; bên kia vẫn chạy thư viện verification cũ. Consumer test có thể xanh, pact được công bố lên Pact Broker thành công, nhưng verification có thể không đọc được hợp đồng, hiểu sai quy tắc hoặc chỉ kiểm tra một phần yêu cầu tích hợp.

Bài này giải thích cách xác định **ranh giới tính năng thực tế** giữa Pact Specification, phiên bản thư viện, DSL, bộ máy so khớp, plugin và hạ tầng CI/CD; cách chọn matcher tương thích; và cách ghi nhận bằng chứng trước khi nâng cấp. Những ví dụ bên dưới minh họa tư duy thiết kế, không phải bảng cam kết tính năng cho mọi phiên bản Pact JVM.

## 1. Có nhiều loại “phiên bản Pact” khác nhau

Trong một dự án có thể đồng thời xuất hiện những khái niệm sau:

| Khái niệm | Ý nghĩa | Ví dụ về rủi ro |
|---|---|---|
| **Pact Specification version** | Quy ước về định dạng pact và ý nghĩa những tương tác, matching rules, generators hoặc phần mở rộng | Pact mới biểu diễn loại interaction mà verifier cũ chưa hiểu |
| **Pact JVM library version** | Phiên bản thư viện consumer/provider mà dự án Java đang dùng | Consumer DSL có phương thức mới, provider verifier chưa có khả năng tương ứng |
| **Pact file/artifact** | Tệp hợp đồng được sinh từ consumer test, lưu các interaction và metadata | Một pact cũ bị tái sử dụng sau khi consumer đã đổi cách gọi API |
| **Consumer application version** | Phiên bản mã consumer tạo ra pact và sẽ được triển khai | Pact có nội dung đúng nhưng gắn nhầm build hoặc commit |
| **Provider application version** | Phiên bản mã provider được đưa vào verification | Kết quả verification của build A bị gắn nhầm build B |
| **Pact Broker version/capability** | Khả năng lưu pact, quản lý phiên bản, selectors, verification và thông tin triển khai | CI dùng một tính năng Broker chưa hỗ trợ |
| **Plugin version** | Phiên bản phần mở rộng hỗ trợ nội dung hoặc transport không có sẵn trong lõi | Consumer dùng plugin tạo hợp đồng, provider không cài plugin tương ứng |
| **Runtime Java/Spring và build plugin** | Môi trường chạy test, Spring Boot, JUnit, Gradle/Maven và thư viện liên quan | Bộ dependency không tương thích dù Pact Specification phù hợp |

Không được đồng nhất các phiên bản này. Ví dụ, **Pact JVM 4.x** (nếu một dự án sử dụng dòng phiên bản thư viện đó) không có nghĩa mặc định là mọi pact được sinh ra theo **Pact Specification V4**; ký hiệu phiên bản thư viện và ký hiệu phiên bản specification thuộc hai hệ độc lập. Phiên bản ứng dụng consumer cũng không phải phiên bản Pact Specification.

Một câu như “chúng tôi đã nâng Pact lên V4” quá mơ hồ. Cần nói rõ đã nâng **specification của artifact**, **thư viện Java**, **plugin**, hay **Broker**.

## 2. Nhìn tính năng qua toàn bộ chuỗi, không chỉ một API trong DSL

```mermaid
flowchart LR
  C["Mã consumer + Pact JVM DSL"] --> P["Pact artifact<br/>specification + matching rules"]
  P --> B["Pact Broker / kho artifact"]
  B --> V["Provider verifier<br/>parser + matching engine"]
  V --> R["Provider Java/Spring thật"]
  V --> K["Kết quả verification theo phiên bản"]
  K --> B
```

Một tính năng cần được kiểm tra ở **ít nhất các lớp liên quan**:

1. **DSL hoặc API của consumer:** có cách khai báo matcher/generator/interaction không?
2. **Bộ sinh pact:** có ghi đúng quy tắc đó vào artifact theo specification mong muốn không?
3. **Định dạng Pact Specification:** cấu trúc và ngữ nghĩa được biểu diễn ra sao trong tệp?
4. **Bộ đọc pact của provider verifier:** có parse được phiên bản specification và cấu trúc mới không?
5. **Matching engine:** có thực sự áp dụng đúng ngữ nghĩa của matcher khi so sánh response provider không?
6. **Plugin/transport nếu có:** các thành phần mở rộng cần thiết đã hiện diện ở cả hai phía chưa?
7. **Pipeline:** pact và verification result có được công bố với đúng phiên bản ứng dụng không?

**Tính năng khả dụng thực tế là phần giao của các khả năng cần thiết trên đường đi.** Một tính năng có trong tài liệu của DSL không bảo đảm verifier của dự án khác hiểu được. Ngược lại, specification có định nghĩa một cơ chế không có nghĩa mọi thư viện và ngôn ngữ đã cung cấp API tiện dụng cho cơ chế ấy.

Ví dụ: consumer tạo pact chứa matching rule cho một danh sách. Pact Broker thường có thể lưu pact như artifact, nhưng **Broker lưu được tệp không phải là bằng chứng provider đã áp dụng đúng matching rule**. Bằng chứng đó đến từ provider verification tương thích với rule đang dùng.

## 3. Các thế hệ Pact Specification và cách đọc đúng giới hạn

Pact có nhiều thế hệ specification (thường gặp các tên V1, V2, V3 và V4). Theo thời gian, định dạng và khả năng mô tả interaction, matching rules, generators và message được phát triển. Tuy nhiên, **danh sách matcher chính xác của từng phiên bản phải được đối chiếu với tài liệu và khả năng của thư viện đang khóa trong dự án**.

Một cách nhận diện ở mức khái niệm:

| Họ specification | Cách suy nghĩ khi tích hợp | Điều cần xác minh trước khi dùng tính năng mới |
|---|---|---|
| V1/V2 và các artifact cũ | Chủ yếu là các interaction HTTP với những cơ chế matching của thế hệ trước | Parser/verifier đang dùng hiểu định dạng và đường dẫn matcher nào? |
| V3 | Có thể biểu diễn các quy tắc matching và generation phong phú hơn, cùng những khả năng interaction được mở rộng | DSL có sinh đúng matching rules/generators, verifier có thực thi tương ứng không? |
| V4 | Tổ chức interaction theo mô hình mở rộng hơn, hỗ trợ các trường hợp tương tác và cơ chế mở rộng mới | Thư viện consumer/provider có hỗ trợ đúng tương tác, transport và plugin đang chọn không? |

Bảng trên dùng để định hướng; nó **không phải ma trận hỗ trợ chính thức**. Không nên suy ra rằng mọi matcher trong tài liệu Pact hiện tại đều hoạt động trên mọi runtime có thể đọc pact V4, hoặc mọi thư viện có số phiên bản chứa chữ “4” đều dùng cùng specification.

Điều thường gây nhầm lẫn là **version hỗ trợ đọc** và **version được dùng để sinh** có thể khác nhau. Một consumer library có thể mặc định xuất pact theo một spec nhất định, trong khi provider library hỗ trợ đọc nhiều spec; cũng có thể cấu hình hoặc feature riêng để chọn spec. Phải kiểm tra những cài đặt có hiệu lực của chính build đang dùng.

### 3.1. Metadata phiên bản trong pact artifact

Một tệp pact có phần metadata giúp nhận diện specification; ví dụ về cấu trúc được trình bày rút gọn:

```json
{
  "consumer": {"name": "checkout-service"},
  "provider": {"name": "order-service"},
  "interactions": [],
  "metadata": {
    "pactSpecification": {
      "version": "3.0.0"
    }
  }
}
```

Ví dụ minh họa cho cách xác định **specification được ghi nhận trong artifact**. Không nên tự chèn hoặc sửa metadata này để ép version. Một tệp chỉ thay nhãn phiên bản nhưng vẫn chứa cấu trúc/matching rules không tương thích sẽ không trở thành pact hợp lệ của phiên bản khác.

Khi cần điều tra một lỗi, hãy kiểm tra artifact **do consumer test sinh thật**, không chỉ nhìn version trong `build.gradle` hay `pom.xml`. Nếu thư viện có generator hoặc cách chọn spec khác nhau theo cấu hình, metadata trong tệp đã publish mới là một phần bằng chứng cần quan sát.

### 3.2. Không chỉ “đọc được JSON” là đủ

Có ba kết quả khác nhau khi provider verifier gặp pact mới:

- **Không parse được:** lỗi kiểu phiên bản specification không hỗ trợ, trường mới hoặc cấu trúc interaction chưa biết.
- **Parse được nhưng matcher không hoạt động như kỳ vọng:** nguy hiểm vì có thể tạo false positive hoặc false negative. Tùy thư viện, một quy tắc không nhận diện có thể dẫn tới lỗi, cơ chế fallback hoặc cách xử lý khác.
- **Parse và áp dụng đúng:** verifier kiểm tra response theo ngữ nghĩa của matcher và đưa ra lỗi hữu ích khi provider vi phạm.

Chỉ “verification job chạy xong” chưa đủ để chứng minh tình huống thứ ba. Một test âm tính có chủ đích trong môi trường kiểm thử phù hợp sẽ giúp xác nhận matcher nhạy với một sai lệch mà nó phải bắt được.

## 4. Ví dụ: một matcher cơ bản nhưng vẫn cần kiểm tra hai phía

Giả sử `checkout-service` cần đọc đơn hàng:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Response đại diện:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

Consumer dùng Pact JVM DSL (mã rút gọn):

```java
PactDslJsonBody response = new PactDslJsonBody()
    .stringType("orderId", "ORD-42")
    .stringValue("status", "PAID")
    .integerType("totalCents", 125000L);

return builder
    .given("order ORD-42 is paid")
    .uponReceiving("checkout retrieves a paid order")
    .path("/v1/orders/ORD-42")
    .method("GET")
    .willRespondWith()
    .status(200)
    .body(response)
    .toPact();
```

Đây là ví dụ về **ý định** của người thiết kế hợp đồng:

- `orderId` phải là chuỗi nhưng provider có thể trả một ID hợp lệ khác giá trị ví dụ, nếu không có ràng buộc bổ sung.
- `status` phải là `PAID` trong provider state của interaction này.
- `totalCents` phải là số nguyên; `"125000"` dưới dạng chuỗi không đáp ứng ý định đó.

Ở consumer test, mock server dùng pact để đối chiếu request và trả response ví dụ cho **mã HTTP client thật**. Ở provider verification, matching engine phải kiểm tra response provider theo **rule đã ghi trong pact**.

Điều cần kiểm tra về compatibility không chỉ là code `stringType` biên dịch:

| Bước | Câu hỏi |
|---|---|
| Biên dịch DSL | Phiên bản Pact JVM consumer có các phương thức đã dùng không? |
| Sinh pact | Rule `type` cho `orderId` và `integer` cho `totalCents` có được biểu diễn trong artifact không? |
| Provider parse | Phiên bản provider verifier hiểu specification và các rule đó không? |
| Provider match | Trả `"orderId": 100` có làm verifier thất bại theo kỳ vọng không? |
| Test client | Client thật có giải tuần tự đúng response mẫu không? |

Nếu muốn dùng matcher nâng cao cho timestamp, enum hoặc collection, chuỗi câu hỏi tương tự vẫn áp dụng, nhưng có thể có thêm yêu cầu về bộ sinh giá trị và version specification.

## 5. Các nhóm tính năng cần đặc biệt kiểm tra compatibility

### 5.1. Exact value và type matcher

Đây là các kiểu so khớp nền tảng nhất, nhưng vẫn cần phân biệt:

- **Exact:** một giá trị cụ thể được yêu cầu, chẳng hạn `status = "PAID"`.
- **Type:** một kiểu dữ liệu được yêu cầu, chẳng hạn `orderId` là chuỗi.
- **Số:** phân biệt integer, decimal và number phù hợp với hợp đồng; kiểu số Java không ánh xạ một-một với kiểu số trong JSON.
- **Optional/null:** một field có thể vắng mặt hoặc là `null` không đồng nghĩa với một matcher type thông thường.
- **Matcher placement:** matcher phải gắn đúng đường dẫn của field trong body, request hay response.

Ngay cả với matcher cơ bản, phải xác định phần nào là **giá trị ví dụ để mock server sử dụng** và phần nào là **luật để provider verifier áp dụng**. Nếu verifier bỏ qua matcher type và quay về so sánh giá trị ví dụ, một provider trả ID khác có thể bị báo sai dù consumer vẫn tương thích.

### 5.2. Regex, date/time và format matcher

Một API có thể yêu cầu `orderId` theo pattern, hoặc `createdAt` có định dạng thời gian. Matcher chỉ kiểm tra `string` có thể quá lỏng; so sánh timestamp cố định lại quá chặt.

Ví dụ về ý định (cú pháp cụ thể phụ thuộc DSL/version):

```text
orderId    : chuỗi theo mẫu "ORD-[0-9]+"
createdAt  : thời gian ISO-8601 mà consumer parse được
status     : giá trị chính xác "PAID" cho interaction này
```

Các điểm cần xác minh là DSL hỗ trợ pattern/format mong muốn, artifact lưu rule như thế nào, và provider verifier dùng cùng ngữ nghĩa matching. Với regex, sự khác nhau giữa regex engine hoặc cách escape có thể làm một biểu thức hoạt động khác kỳ vọng. Với date/time, cần phân biệt kiểm tra chuỗi theo định dạng và sinh dữ liệu thời gian hợp lệ cho consumer test.

Không nên kết luận “regex nào trong Java cũng có thể copy sang Pact” mà chưa xem engine và cú pháp được implementation sử dụng.

### 5.3. Collection, matcher lặp và số lượng phần tử

Với:

```json
{
  "items": [
    {"sku": "BOOK-01", "quantity": 2}
  ]
}
```

Consumer có thể chỉ cần mỗi phần tử đều có `sku` là chuỗi và `quantity` là số nguyên, nhưng không muốn khóa số lượng hoặc thứ tự của mảng. Các DSL Pact có những cơ chế cho collection, chẳng hạn matcher theo kiểu phần tử và ràng buộc số lượng; tuy nhiên khả năng biểu đạt **tối thiểu/tối đa/số lượng chính xác**, xử lý mảng rỗng hoặc matching ở cấp collection phải được xác minh cho thư viện và specification đã chọn.

Một ví dụ dùng matcher `eachLike` trong DSL không đồng nghĩa mọi trường hợp `min`/`max` hay mảng lồng nhau đều được verifier thực thi giống nhau. Khi dùng các kiểu matching nâng cao, hãy kiểm tra:

1. Đường dẫn JSON của rule trỏ đến danh sách hay phần tử?
2. Rule có áp dụng cho **từng phần tử** không?
3. Dữ liệu mẫu có cần ít nhất một phần tử để tạo ví dụ không?
4. Consumer chấp nhận danh sách rỗng hay yêu cầu tối thiểu một phần tử?
5. Provider verifier có hiểu ràng buộc số lượng, thứ tự và các matcher con không?

Một type matcher ở phần tử đầu tiên của mảng không tự chứng minh mọi phần tử khác tuân thủ schema, trừ khi rule và matching engine có ngữ nghĩa áp dụng lặp như mong muốn.

### 5.4. Matching rules và generators là hai việc khác nhau

**Matcher** nói cách chấp nhận hoặc từ chối dữ liệu thực tế. **Generator** nói cách tạo một giá trị thích hợp khi thực hiện một số giai đoạn kiểm thử.

Ví dụ, hợp đồng có thể dùng type matcher cho ID nhưng generator cung cấp ID động ở một phía. Không nên hiểu rằng generator tự động đặt ra một assertion về định dạng hoặc sự nhất quán của ID. Ngược lại, giá trị ví dụ trong pact không nhất thiết là giá trị mà provider buộc phải trả khi matcher cho phép biến thiên.

Các điểm cần xem xét:

- DSL có khả năng khai báo generator được dùng không?
- Pact artifact có ghi generator tương ứng với specification đã chọn không?
- Mock server, consumer runtime và provider verifier có xử lý generator ở **đúng giai đoạn** mong muốn không?
- Có sự khác nhau giữa giá trị dùng để kích hoạt provider state, giá trị request được sinh và expectation của response không?
- Nếu generator không có, test còn đúng theo giá trị ví dụ hay thất bại rõ ràng?

Đặc biệt, nếu dùng generated IDs để điền vào request phụ thuộc trạng thái dữ liệu, cần thiết kế provider state và việc truyền tham số phù hợp; generator không thay thế cơ chế cô lập dữ liệu kiểm thử.

### 5.5. Provider state có tham số

Provider state mô tả điều kiện cho interaction, ví dụ `"order exists"`. Một số dạng pact/runtime còn cho phép tham số state để test dùng dữ liệu động. Nhưng không nên giả định một state handler cũ nhận được tham số chỉ vì consumer DSL đã hỗ trợ khai báo.

Với Java/Spring, handler có thể chuẩn bị fixture trong database test hoặc mock dependency; sự hỗ trợ annotation/callback/parameter phụ thuộc provider integration được dùng. State handler cần được kiểm tra riêng về khả năng chuẩn bị và dọn dẹp dữ liệu, không chỉ kiểm tra rằng pact có chứa tên state.

### 5.6. Message và những loại interaction ngoài HTTP

Một dự án có thể muốn xác minh message bất đồng bộ, request/response message hoặc transport như gRPC. Không nên suy luận rằng “Pact hỗ trợ message” đồng nghĩa **mọi plugin và mọi verifier** trong dự án đã sẵn sàng cho những loại interaction này.

Các khả năng cần phân biệt:

- Hợp đồng HTTP truyền thống.
- Hợp đồng message producer/consumer.
- Interaction đồng bộ hay bất đồng bộ theo mô hình pact áp dụng.
- Nội dung không phải JSON: Protobuf hoặc định dạng nhị phân khác.
- Plugin định nghĩa content matcher, generator hoặc transport riêng.

Từng nhóm có thể đòi phiên bản specification, plugin, thư viện consumer/provider và runtime phù hợp. Nên xác định loại interaction cụ thể trước khi chọn tính năng hoặc nâng cấp thư viện.

### 5.7. Plugin: có tên plugin không có nghĩa runtime đã cài

Một số trường hợp mở rộng được hỗ trợ thông qua **Pact plugins**. Khi contract phụ thuộc vào plugin, cần biết:

- Plugin nào và phiên bản nào được pact tham chiếu?
- Plugin đã được cài và runtime có quyền truy cập ở môi trường CI chưa?
- Consumer đã sinh đúng metadata và nội dung dành cho plugin chưa?
- Provider verifier có khả năng khởi động và giao tiếp với plugin không?
- Plugin có hỗ trợ chính dạng message/content/transport đang kiểm tra không?

Việc nâng spec hoặc nâng thư viện Pact JVM **không tự động cài plugin** cho tất cả máy phát triển và runner CI. Không nên lặng lẽ chuyển một matcher plugin thành so sánh chuỗi đơn giản chỉ để có kết quả xanh, vì như vậy có thể mất khả năng phát hiện breaking change.

## 6. Cách xác định tính năng được hỗ trợ trong dự án Java/Spring

Để quyết định có dùng một matcher nâng cao hay không, nhóm cần một **ma trận khả năng theo hệ thống đang triển khai**. Mỗi dòng là một tính năng thực sự cần; mỗi cột là một lớp cần hỗ trợ.

Ví dụ ma trận giả định, **không biểu thị kết quả tương thích có thật của một phiên bản cụ thể**:

| Nhu cầu | Consumer DSL | Pact artifact/spec | Provider verifier | Plugin | Kết luận |
|---|---|---|---|---|---|
| `status` phải bằng `PAID` | Chưa xác minh | Chưa xác minh | Chưa xác minh | Không | Chỉ dùng sau khi ba cột chính được kiểm tra |
| `orderId` match type string | Chưa xác minh | Chưa xác minh | Chưa xác minh | Không | Kiểm tra cả test âm tính |
| Mỗi phần tử mảng có schema | Chưa xác minh | Chưa xác minh | Chưa xác minh | Tùy cách triển khai | Xác minh matcher lặp |
| Timestamp được sinh động | Chưa xác minh | Chưa xác minh | Chưa xác minh | Tùy tính năng | Xác minh generator và giai đoạn áp dụng |
| Giao thức nhị phân dùng plugin | Chưa xác minh | Chưa xác minh | Chưa xác minh | Có thể cần | Khóa cả phiên bản plugin |
| Message interaction mới | Chưa xác minh | Chưa xác minh | Chưa xác minh | Có thể cần | Kiểm tra model interaction và transport |

Cách sử dụng: ghi **version thật của từng dependency**, xem khả năng đọc/sinh pact của các phiên bản đó, rồi xác nhận bằng một interaction đại diện trong môi trường thử. Không nên điền “Có” chỉ vì tài liệu của *phiên bản mới nhất* có ví dụ tương tự.

### 6.1. Những thông tin tối thiểu cần ghi trong quyết định kỹ thuật

Một ghi chú tương thích có thể có cấu trúc:

```text
Consumer service/build   : checkout-service / <consumer-commit>
Provider service/build   : order-service / <provider-commit>

Consumer Pact library    : <pinned-version>
Provider Pact library    : <pinned-version>
Pact artifact metadata   : <specification-version-from-generated-pact>
Java runtime             : <runtime-version>
Spring/Gradle/Maven      : <relevant-versions>
Pact Broker              : <broker-version-or-hosted-capability>
Plugin(s), nếu có        : <name-and-version>

Feature under evaluation : array element type matcher
Consumer test            : pass/fail + artifact được sinh
Provider verification    : pass/fail khi response hợp lệ
Negative verification    : fail/pass khi response sai kiểu
Decision                 : supported / unsupported / requires upgrade
```

Các placeholder cho thấy **cần ghi loại dữ liệu nào**, không phải yêu cầu thay thế bằng phiên bản giả định hoặc dữ liệu bịa đặt.

### 6.2. Cấu hình dependency phải tách vai trò

Trong Gradle, consumer Pact test và provider verification có dependency khác nhau. Một cấu trúc mang tính minh họa:

```kotlin
dependencies {
    // Ở module consumer:
    testImplementation("au.com.dius.pact.consumer:junit5:<consumer-version>")

    // Ở module provider riêng:
    // testImplementation("au.com.dius.pact.provider:junit5:<provider-version>")
}
```

Đây là **sơ đồ khai báo dependency**, các placeholder không phải giá trị Gradle chạy được. Không nhất thiết hai phía phải dùng cùng một phiên bản thư viện, nhưng chúng phải tương thích với **specification và tính năng thực tế được dùng**. Với dự án nhiều module, nên quản lý version bằng cơ chế chuẩn của build để tránh bị kéo thêm phiên bản transitive không chủ ý.

Ngoài version thư viện Pact, phải xem phiên bản JUnit, Spring Boot, runtime Java và build plugin theo tài liệu của bộ công cụ đang khóa. Một lỗi `ClassNotFoundException` hoặc xung đột dependency không chứng minh matching rule sai; đó là lỗi thiết lập runtime/build.

## 7. Thử khả năng hỗ trợ bằng một interaction có kiểm soát

Một cách thực tế để xác nhận một rule hoạt động đúng là dùng một tương tác nhỏ, có cả **trường hợp khớp** và **trường hợp cố ý vi phạm**. Đây là phương pháp thiết kế kiểm chứng, không yêu cầu chạy test trong lúc soạn tài liệu.

Giả sử cần bảo vệ response:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

Matcher dự kiến: `orderId` type string, `status` exact PAID, `totalCents` integer. Có thể xây dựng các tình huống:

| Tình huống provider | Kết quả mong muốn | Lý do |
|---|---|---|
| `orderId = "ORD-99"`, `status = PAID`, `totalCents = 200000` | Pass | Giá trị động đổi nhưng đúng kiểu; status vẫn đúng |
| `orderId = 99` | Fail | Type matcher cho chuỗi phải bắt sai kiểu |
| `status = PENDING` | Fail | Exact matcher phải bắt sai giá trị |
| `totalCents = "125000"` | Fail | Chuỗi thay cho số nguyên |
| Bỏ `totalCents` | Fail | Trường bắt buộc bị thiếu |
| Thêm field consumer không đọc | Thường pass ở response | Provider có thể mở rộng response tương thích |

Tại consumer test, nên gọi **client thật** vào Pact mock server, tránh tạo HTTP request thủ công chỉ để khiến pact được sinh. Tại provider verification, cần dùng một instance provider kiểm thử đã chuẩn bị state cô lập.

Nếu một thay đổi cố ý sai kiểu mà verifier vẫn pass, phải điều tra matcher có được sinh và áp dụng thật không. Nếu provider hợp lệ với ID khác vẫn fail, có thể rule type không được hiểu hoặc matcher đang được gắn sai path. Đây là bằng chứng hữu ích hơn câu “chúng tôi đã nâng dependency thành công”.

## 8. Không nhầm Pact Specification với Spring Cloud Contract

Trong Java/Spring, **Spring Cloud Contract (SCC)** cũng có thể mô tả contract, sinh kiểm thử phía provider và sinh stub. Tuy nhiên, DSL và artifact của SCC thuộc hệ cơ chế riêng. Không nên mặc định:

- SCC Groovy/YAML DSL là một Pact JSON hợp lệ.
- Matcher của SCC có đúng ngữ nghĩa với một Pact matcher chỉ vì cùng tên `regex` hoặc `type`.
- Stub JAR sinh bởi SCC có thể được Pact provider verifier hiểu trực tiếp.
- Nâng Pact Specification sẽ tự thay đổi khả năng sinh stub của SCC.

Ví dụ SCC Groovy có cách khai báo body và matcher riêng theo hướng request/response; Pact JVM có DSL, Pact artifact và matching engine riêng. Nếu một tổ chức dùng cả hai, nên định rõ **nguồn hợp đồng của từng tích hợp**, phiên bản công cụ và lớp chuyển đổi (nếu thực sự có). Bất kỳ bước chuyển đổi nào cũng phải được kiểm tra để bảo đảm giữ được ý nghĩa matcher và generator.

Một luồng SCC thường là: contract DSL được quản lý có phiên bản → generated provider tests trên code provider → versioned stub artifact → consumer test chạy HTTP client thật với stub. Một luồng Pact thường là: consumer Pact test → Pact JSON → Pact Broker → provider verification và publication của kết quả. **Khác cách quản lý artifact không làm mất nguyên tắc cần kiểm thử cả hai phía.**

## 9. Pact Broker giải quyết vấn đề phiên bản nào?

Pact Broker giúp quản lý **phiên bản ứng dụng**, hợp đồng được consumer công bố, kết quả provider verification và thông tin triển khai khi pipeline cập nhật. Nó có thể hỗ trợ quyết định như `can-i-deploy` dựa trên những bằng chứng đã ghi nhận.

Nhưng Broker không phải phép bảo đảm rằng:

- Một matching rule mới nhất đã được cả consumer và provider runtime thực thi đúng.
- Mọi Pact Specification đều được thư viện Java đang dùng hỗ trợ.
- Plugin cần thiết đã được cài trên runner CI.
- Mỗi interaction trong pact được viết đủ chặt cho nhu cầu thật của consumer.
- Dữ liệu provider state hoặc cấu hình production giống môi trường verification.

Ví dụ: consumer build mới publish pact dùng matcher collection nâng cao, còn provider verifier cũ không hỗ trợ. Broker có thể lưu pact, nhưng **không có kết quả verification thành công hợp lệ** cho cặp phiên bản đó thì không nên coi là bằng chứng sẵn sàng triển khai.

Tương tự, nếu một verifier cũ xử lý sai matcher mà CI vẫn công bố “thành công”, dữ liệu Broker sẽ phản ánh một phép kiểm tra thiếu giá trị. Vì thế, kiểm tra compatibility của công cụ nên là điều kiện thiết kế trước khi đưa matcher mới vào những hợp đồng quan trọng.

### 9.1. Phân biệt ba câu hỏi về tương thích

1. **Artifact compatibility:** verifier có đọc được pact đúng spec/định dạng không?
2. **Semantic compatibility:** verifier có thực thi đúng các matcher/generator/interaction trong pact không?
3. **Application compatibility:** với khả năng công cụ đã được xác minh, phiên bản provider có đáp ứng kỳ vọng của các phiên bản consumer liên quan không?

`can-i-deploy` chủ yếu hỗ trợ câu hỏi thứ ba **dựa trên kết quả kiểm thử được công bố**. Nếu hai câu đầu chưa được bảo đảm, việc dựa hoàn toàn vào kết luận thứ ba có thể tạo cảm giác an toàn giả.

## 10. Nâng cấp Pact library hoặc specification mà vẫn giữ được bằng chứng

Một nâng cấp có thể tác động đến matcher, cách sinh pact, cách mock server dựng response, cách provider verifier so sánh body hoặc cách công bố kết quả. Khi một nhóm muốn dùng tính năng mới, nên tổ chức theo các bước:

1. **Xác định tính năng mong muốn.** Ví dụ “mảng các phần tử phải khớp schema và có tối thiểu một phần tử”, không chỉ “cần Pact V4”.
2. **Chốt trạng thái hiện tại.** Ghi version Pact JVM consumer/provider, specification thật của artifact, plugin nếu có, version runtime và kết quả verification hiện tại.
3. **Đọc khả năng hỗ trợ phù hợp với phiên bản.** Kiểm tra tài liệu và release notes của chính bản thư viện sẽ dùng cho cả consumer lẫn provider, cùng yêu cầu nền Java/Spring.
4. **Chuẩn bị interaction đại diện.** Mô tả một rule mới, kiểm tra artifact sinh ra và xác minh provider trong một môi trường kiểm soát.
5. **Kiểm tra kết quả âm tính.** Chủ động tạo response không đáp ứng rule trong môi trường test để xác nhận verifier thực sự bắt lỗi.
6. **Cập nhật các môi trường CI.** Đảm bảo runner, artifact repository, plugin và cấu hình Pact Broker phù hợp; tránh nâng máy local nhưng bỏ quên verifier trên CI.
7. **Công bố đúng phiên bản.** Publish pact và verification result cho đúng build; kiểm tra khả năng triển khai khi có dữ liệu đầy đủ.
8. **Theo dõi tác động đến các nhánh/consumer cũ.** Provider có thể phải tiếp tục verify những pact của consumer đang triển khai, kể cả khi chúng dùng specification cũ.

Không nên nâng version specification chỉ để giảm một thông báo lỗi bằng cách nới matcher, hoặc hạ version bằng cách xóa matching rules mà consumer đang cần. Nếu tính năng mới chưa tương thích ở provider, cần chọn một matcher tương đương đang được hỗ trợ, giữ phiên bản cũ, hoặc lên kế hoạch nâng verifier trước khi dùng feature mới.

### 10.1. Tính tương thích ngược không chỉ nằm ở spec

Một thư viện mới có thể đọc nhiều phiên bản pact cũ, nhưng điều đó không đủ chứng minh **mọi tác động trong runtime** được giữ nguyên. Ví dụ, thay đổi về cách match header, query, null hoặc đường dẫn JSON có thể khiến một contract cũ cho kết quả khác khi runtime đổi phiên bản. Việc cập nhật package hoặc plugin Java cũng có thể làm lỗi cấu hình JUnit/Spring trước khi vào verification.

Vì vậy, khi nâng một thành phần của chuỗi, cần quan sát cả **sự tương thích của artifact** và **kết quả matching của các interaction quan trọng**, thay vì chỉ kiểm tra build có biên dịch được hay không.

## 11. Xử lý lỗi khi một matcher hoạt động khác dự kiến

| Dấu hiệu | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Consumer test không biên dịch vì thiếu phương thức DSL | API không có ở phiên bản thư viện đang dùng | Kiểm tra version dependency và tài liệu đúng phiên bản |
| Pact được sinh nhưng thiếu matching rule | DSL/configuration sinh pact khác ý định | Đọc pact artifact, xem matching rules và spec metadata |
| Provider verifier báo không hỗ trợ pact version | Parser/verifier chưa hỗ trợ specification | Xác định spec thực tế và version verifier |
| Provider verifier không hiểu một interaction | Hình thức message/transport/plugin không được hỗ trợ | Kiểm tra loại interaction, plugin, version và runtime |
| Response sai kiểu nhưng verification vẫn xanh | Matcher không được áp dụng, gắn sai path hoặc quá lỏng | Đối chiếu rule trong artifact và test âm tính |
| Response đúng kiểu nhưng verification fail vì khác giá trị ví dụ | So sánh exact ngoài ý định hoặc matcher bị bỏ qua | Kiểm tra rule, path, fallback và version |
| Chạy local pass, CI fail | Version hoặc plugin/configuration môi trường khác nhau | Khóa dependency và so sánh runtime/runner |
| Broker có pact nhưng không thấy bằng chứng tương thích | Verification chưa chạy/công bố hoặc sai version/selector | Kiểm tra consumer/provider version và kết quả verification |
| SCC stub chạy nhưng Pact verification fail | Hai hệ contract không dùng cùng artifact/ngữ nghĩa | Xác định nguồn hợp đồng và kiểm tra riêng từng luồng |

Một lỗi nên được phân loại rõ: **lỗi dependency/build**, **lỗi parser/spec**, **lỗi matcher/generator**, **lỗi provider state**, **lỗi logic provider** hoặc **lỗi quản lý phiên bản/CI**. Đổi matcher chỉ hợp lý khi yêu cầu consumer thực sự thay đổi; không nên dùng việc nới rule để che một lỗi khả năng của công cụ.

## 12. Kịch bản áp dụng: thêm matcher cho danh sách sản phẩm

Nhóm `catalog-service` muốn trả danh sách sản phẩm động cho `web-shop`:

```json
{
  "items": [
    {"sku": "BOOK-01", "priceCents": 125000}
  ]
}
```

Consumer cần:

- `items` là danh sách có thể có nhiều phần tử.
- Mỗi phần tử có `sku` kiểu chuỗi và `priceCents` kiểu số nguyên.
- Mảng rỗng được phép khi không có sản phẩm.
- Không cần SKU hoặc giá cố định cho tất cả sản phẩm.

Một matcher áp dụng theo từng phần tử là hướng thiết kế phù hợp, **nhưng phải kiểm tra** thư viện Pact JVM đang dùng có thể biểu diễn yêu cầu mảng rỗng và kiểu mỗi phần tử như mong muốn, pact artifact lưu rule đúng chỗ và verifier thực sự thực thi quy tắc đó.

Nếu người viết vô tình dùng một matcher yêu cầu tối thiểu một phần tử, trạng thái “không có sản phẩm” có thể bị báo sai. Nếu provider verifier không thực thi rule cho mọi phần tử, một response như sau có thể lọt qua:

```json
{
  "items": [
    {"sku": "BOOK-01", "priceCents": 125000},
    {"sku": "BOOK-02", "priceCents": "99000"}
  ]
}
```

Ở đây, phần tử thứ hai có `priceCents` dạng chuỗi. Test âm tính này giúp xác định rule collection và matching engine có bắt lỗi cần thiết hay không. Đừng chỉ chạy một response mẫu có một phần tử hợp lệ rồi kết luận toàn bộ collection matcher đã hoạt động.

Nếu dự án phải hỗ trợ một provider verifier cũ chưa có khả năng cần thiết, nhóm có thể tạm mô tả những interaction giản lược trong phạm vi nó hỗ trợ và bổ sung integration test riêng, hoặc nâng verifier. Phải ghi rõ giới hạn bằng chứng ở từng lựa chọn; **không được tự tuyên bố đã kiểm tra mọi phần tử nếu test chưa thực hiện điều đó**.

## 13. Checklist quyết định sử dụng tính năng mới

Trước khi dùng một matcher, generator, message type hoặc plugin mới trong contract testing Java/Spring, hãy trả lời:

- **Nhu cầu consumer:** lỗi tích hợp nào mà tính năng này phải phát hiện?
- **Định dạng:** pact thực tế sẽ dùng specification nào; metadata artifact có xác nhận đúng không?
- **Consumer JVM:** thư viện và DSL hiện tại có sinh được rule này với đúng ngữ nghĩa không?
- **Provider JVM:** verifier có đọc và thực thi rule trên provider thật không?
- **Matching:** đã xác định giá trị ví dụ khác gì với quy tắc exact/type/regex/collection chưa?
- **Generator:** nếu có, đã biết nó hoạt động ở giai đoạn nào và có bị nhầm với assertion không?
- **Plugin:** nếu cần, plugin đúng version đã được cung cấp trên cả môi trường local lẫn CI chưa?
- **Dữ liệu test:** provider state có độc lập và tái tạo được không?
- **Kiểm tra âm tính:** một response cố tình vi phạm có tạo lỗi verification như mong đợi không?
- **Artifact version:** pact, verification result và build/version dịch vụ có được gắn nhất quán trên Pact Broker không?
- **CI/CD:** pipeline có đánh giá tương thích cho các phiên bản consumer/provider liên quan trước khi triển khai không?
- **Công cụ khác:** nếu đồng thời dùng Spring Cloud Contract, đã kiểm tra khả năng của DSL/stub/verification riêng thay vì mặc định tương đương Pact chưa?

**Kết luận:** Pact Specification xác định cách biểu diễn một hợp đồng; thư viện Pact JVM và plugin quyết định những tính năng có thể khai báo và thực thi; Pact Broker lưu bằng chứng phiên bản và verification. Tính tương thích thực sự cần được chứng minh **xuyên suốt từ consumer test, pact artifact đến provider verifier**. Chọn matcher theo nhu cầu tích hợp, khóa và ghi nhận phiên bản đang dùng, đồng thời kiểm chứng cả trường hợp phải pass lẫn trường hợp phải fail trước khi dựa vào kết quả để chặn hoặc cho phép triển khai độc lập.

