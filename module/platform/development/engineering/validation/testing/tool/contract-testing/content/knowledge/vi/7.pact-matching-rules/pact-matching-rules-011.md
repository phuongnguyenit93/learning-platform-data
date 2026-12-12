# Quy tắc khớp metadata của thông điệp

Trong contract testing cho hệ thống hướng sự kiện, một thông điệp không chỉ gồm **body (payload)**. Consumer có thể cần thêm **metadata** để biết thông điệp thuộc sự kiện nào, giải mã theo định dạng gì, áp dụng phiên bản schema nào, liên kết với giao dịch nào hoặc quyết định xử lý ra sao. Nếu payload JSON vẫn đúng nhưng metadata `eventType` bị đổi từ `PaymentCaptured` sang `PaymentCancelled`, consumer có thể phân luồng sai. Ngược lại, nếu hợp đồng khóa cứng một `correlationId` ngẫu nhiên, provider verification có thể thất bại liên tục dù thông điệp vẫn tương thích.

**Pact message matching** cho phép mô tả một kỳ vọng trên thông điệp; với các phiên bản Pact hỗ trợ, có thể áp dụng **matching rules vào metadata** thay vì chỉ so sánh giá trị mẫu. Bài này thuộc chương **Quy tắc khớp Pact** của mô-đun kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là nhận diện metadata nào thật sự thuộc giao diện consumer, phân biệt **example** với **matcher**, thiết kế các quy tắc đủ chặt và liên kết chúng với provider verification/CI/CD.

> **Nguyên tắc xuyên suốt:** Metadata là một phần của giao diện thông điệp **khi consumer thực sự phụ thuộc vào nó**. Pact có thể kiểm tra các kỳ vọng được đặc tả, nhưng không tự hiểu mọi chi tiết của Kafka, RabbitMQ hay một middleware bất kỳ nếu không có adapter, plugin và kiểm thử tích hợp phù hợp.

## 1. Tình huống xuyên suốt: sự kiện thanh toán thành công

Giả sử `payment-service` phát một sự kiện sau khi thanh toán hoàn tất. `notification-service` nhận sự kiện để gửi email biên nhận.

Thông điệp được mô tả ở mức logic:

```json
{
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "schemaVersion": "1",
    "correlationId": "corr-7f92a6",
    "tenantId": "TEN-42"
  },
  "contents": {
    "paymentId": "PAY-42",
    "orderId": "ORD-42",
    "amount": 125000,
    "currency": "VND"
  }
}
```

Khối trên là **biểu diễn giải thích** của một message envelope, không phải khẳng định mọi broker hay Pact file đều lưu đúng cấu trúc JSON này. Trong một hệ Kafka thật, `metadata` có thể được ánh xạ đến Kafka headers, một phần property của record hoặc envelope do ứng dụng tự định nghĩa. `contents` là body được ứng dụng giải mã. Chi tiết ánh xạ phải do adapter và giao thức của hai bên thống nhất.

Trong ví dụ, consumer cần:

- `contentType` để biết body đang dùng JSON.
- `eventType` để nhận đúng sự kiện thanh toán thành công.
- `schemaVersion` để chọn đúng quy tắc deserialize.
- `correlationId` để liên kết log và chuỗi xử lý; giá trị thay đổi mỗi thông điệp.
- `tenantId` để phân vùng ngữ cảnh người dùng; có thể cần định dạng đúng hoặc quan hệ với dữ liệu nghiệp vụ.

Kỳ vọng nào phải **exact**, kỳ vọng nào nên **type/regex**, và trường nào không nhất thiết thuộc contract là những quyết định thiết kế quan trọng hơn việc chép nguyên một message mẫu.

## 2. Metadata khác body ở điểm nào?

Body chứa **dữ liệu nghiệp vụ của sự kiện**: mã thanh toán, mã đơn hàng, số tiền, loại tiền. Metadata thường chứa **thông tin giúp vận chuyển, giải mã, phân loại hoặc truy vết**: content type, event name, schema version, correlation ID và các thuộc tính kèm thông điệp.

Tuy vậy, ranh giới không tuyệt đối. Một hệ thống có thể đặt `eventType` trong body; hệ thống khác đặt trong Kafka header hoặc CloudEvents envelope. Contract test phải mô tả **giao diện thực tế mà consumer quan sát**, không ép một quy ước kỹ thuật duy nhất cho mọi hệ.

| Thuộc tính | Có thể nằm ở | Câu hỏi của consumer |
|---|---|---|
| `paymentId` | JSON body | Tôi xử lý đúng thanh toán nào? |
| `contentType` | Pact metadata, header transport hoặc cấu hình serializer | Tôi giải mã body bằng phương thức gì? |
| `eventType` | Metadata, header hoặc trường body | Đây có phải sự kiện mà handler của tôi xử lý không? |
| `schemaVersion` | Metadata hoặc body | Tôi dùng phiên bản schema nào? |
| `correlationId` | Header/metadata | Tôi liên kết thông điệp với trace nào? |
| Kafka partition/offset | Record metadata của broker | Tôi đọc từ phân vùng và vị trí nào? |
| RabbitMQ routing key | Thuộc tính routing của broker | Thông điệp được đưa tới queue nào? |

**Kafka partition/offset và RabbitMQ routing key không mặc nhiên trở thành metadata trong Pact message.** Nếu consumer phụ thuộc những thuộc tính đó, cần xem công cụ/plugin đã ánh xạ chúng ra sao và có thể cần test ở tầng broker.

## 3. Hai mặt của một khai báo: ví dụ và matching rule

Metadata trong hợp đồng có thể có một **giá trị ví dụ**, chẳng hạn:

```json
{
  "eventType": "PaymentCaptured",
  "correlationId": "corr-7f92a6"
}
```

Nếu không có matcher linh hoạt ở vị trí tương ứng, việc so khớp thường dựa vào giá trị cụ thể hoặc quy tắc mặc định của phiên bản Pact và loại interaction. Điều này có thể hợp lý với `eventType`, nhưng không hợp lý với `correlationId` nếu ID được tạo lại cho mỗi sự kiện.

Ta muốn diễn đạt:

| Trường | Example | Kỳ vọng thực |
|---|---|---|
| `eventType` | `PaymentCaptured` | **Exact:** chỉ sự kiện này |
| `contentType` | `application/json` | **Exact** hoặc media type rule được chấp thuận |
| `schemaVersion` | `1` | **Exact** nếu consumer chỉ hiểu phiên bản 1 |
| `correlationId` | `corr-7f92a6` | **Regex:** định dạng `^corr-[a-z0-9-]+$` |
| `tenantId` | `TEN-42` | **Regex** hoặc exact theo yêu cầu nghiệp vụ |

Khi matcher regex được áp dụng, provider có thể xuất bản `corr-98e4bf` thay cho `corr-7f92a6` mà vẫn tương thích, nếu định dạng thỏa quy tắc. Việc mock server cung cấp một ID mẫu **không có nghĩa provider thật phải tái sử dụng ID đó**.

Tương tự, nếu consumer quyết định schema version phải bằng 1, đổi matcher từ exact thành “bất kỳ chuỗi nào” có thể che giấu một breaking change dù metadata mẫu trong Pact file vẫn ghi `"1"`.

## 4. Những loại matcher thường phù hợp với metadata

Các lựa chọn quen thuộc của Pact gồm **exact/equality**, **type** và **regex**. Khả năng áp dụng đến từng vị trí metadata cụ thể phụ thuộc Pact specification, Pact JVM DSL và plugin được dùng.

| Loại | Ví dụ kỳ vọng | Thường thích hợp | Nguy cơ nếu dùng sai |
|---|---|---|---|
| Exact | `eventType = PaymentCaptured` | Event name/enum cố định | Khóa cứng giá trị vốn phải động |
| Exact | `schemaVersion = 1` | Consumer chỉ hiểu một version | Bỏ qua phiên bản mới mà consumer chưa hỗ trợ |
| Type/string | `correlationId` là chuỗi | Consumer chỉ cần nhận chuỗi bất kỳ | Chấp nhận chuỗi rỗng hoặc sai định dạng |
| Regex | `^corr-[a-z0-9-]+$` | ID có quy tắc cú pháp | Regex quá rộng hoặc quá hẹp |
| Regex | `^TEN-[0-9]+$` | Tenant ID theo quy ước | Không bảo đảm ID có quyền hợp lệ |
| Number/boolean type | Giá trị metadata có kiểu số/boolean | Khi giao thức thực giữ kiểu đó | Broker có thể truyền header dưới dạng byte/chuỗi |
| Format/time | Dấu thời gian ISO-8601 | Consumer cần parse timestamp | Không tự bảo đảm thứ tự, độ mới hay clock skew |

Chú ý rằng **metadata ở broker không nhất thiết có kiểu JSON**. Kafka header thường là `byte[]`, AMQP properties có hệ kiểu riêng, Spring MessageHeaders có thể chứa `MimeType`, `String` hoặc đối tượng khác. Một matcher kiểu số trong Pact chỉ có ý nghĩa nếu adapter thực sự chuyển thuộc tính đó thành kiểu số tương ứng khi tạo message để verifier so khớp.

### Một matcher không đảm bảo mọi tính chất nghiệp vụ

Regex cho `tenantId` kiểm tra **hình thức**, không kiểm tra người gửi có quyền xử lý tenant đó. Regex cho `correlationId` không chứng minh trace được propagate đúng qua toàn bộ hệ thống. Exact `schemaVersion = 1` không tự kiểm chứng payload tuân thủ schema 1. Mỗi vấn đề cần thêm test phù hợp.

## 5. Khai báo message metadata trong Pact JVM

Pact JVM có DSL để mô tả **asynchronous message pact**; cách khai báo metadata cơ bản thường dùng `MessagePactBuilder` và `withMetadata(...)`. Mẫu dưới đây minh họa một interaction; cần bổ sung import, dependency và cách chạy message consumer test theo đúng Pact JVM version của dự án.

```java
@Pact(consumer = "notification-service", provider = "payment-service")
MessagePact paymentCaptured(MessagePactBuilder builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringMatcher("paymentId", "^PAY-[0-9]+$", "PAY-42")
        .stringValue("orderId", "ORD-42")
        .integerType("amount", 125000L)
        .stringValue("currency", "VND");

    Map<String, String> metadata = Map.of(
        "contentType", "application/json",
        "eventType", "PaymentCaptured",
        "schemaVersion", "1",
        "correlationId", "corr-7f92a6"
    );

    return builder
        .given("payment PAY-42 has been captured")
        .expectsToReceive("a payment was captured")
        .withMetadata(metadata)
        .withContent(body)
        .toPact();
}
```

Trong mẫu này:

1. `given(...)` mô tả trạng thái cần chuẩn bị khi provider verification phát sinh thông điệp.
2. `expectsToReceive(...)` định danh interaction thông điệp.
3. `withContent(body)` mô tả **body mẫu và matcher cho body**.
4. `withMetadata(metadata)` đưa **giá trị metadata ví dụ** vào message contract.
5. `toPact()` xây dựng hợp đồng message cho consumer.

**Lưu ý then chốt:** `withMetadata(Map.of(...))` chỉ chứng minh ta đã **khai báo các giá trị metadata**; không nên khẳng định từ đoạn mã này rằng `correlationId` đã được gắn một regex matcher. Muốn so metadata bằng quy tắc động, cần dùng **API matching rule cho metadata hoặc plugin/DSL tương ứng** mà phiên bản Pact đang chạy hỗ trợ, rồi kiểm tra Pact file được sinh.

Tương tự, không nên dùng helper JSON body như `stringMatcher("correlationId", ...)` rồi mặc định nó kiểm tra **metadata**. Nếu helper được gọi trên `PactDslJsonBody`, đường dẫn thuộc **body**, không phải headers/properties của message.

### Phiên bản và chế độ message pact

Ví dụ sử dụng phong cách `MessagePactBuilder` phổ biến trong Pact JVM cho asynchronous messages. Các API Pact V4 hoặc plugin có thể dùng kiểu interaction/builder khác và biểu diễn metadata/matching rules khác. Không nên trộn class từ các thế hệ API mà không kiểm tra dependency và Pact spec đang chọn. Khi cần test metadata matcher, hãy ưu tiên mẫu tương thích với Pact JVM version thực tế và xem output pact JSON.

## 6. Matcher metadata nằm ở vị trí nào trong Pact file?

Pact file thường lưu **metadata values** và **matching rules** ở các phần khác nhau. Dưới đây là một bản phác thảo **đã lược bỏ metadata cấp file và những trường bắt buộc khác**, chỉ giải thích ý tưởng; **không phải Pact file hoàn chỉnh hoặc cấu hình DSL có thể chạy trực tiếp**:

```json
{
  "description": "a payment was captured",
  "metadata": {
    "contentType": "application/json",
    "eventType": "PaymentCaptured",
    "schemaVersion": "1",
    "correlationId": "corr-7f92a6"
  },
  "matchingRules": {
    "metadata": {
      "$.correlationId": {
        "combine": "AND",
        "matchers": [
          {
            "match": "regex",
            "regex": "^corr-[a-z0-9-]+$"
          }
        ]
      }
    }
  }
}
```

Ý tưởng:

- `metadata.correlationId` là **example**.
- `matchingRules.metadata` thuộc **nhóm quy tắc metadata**, không phải `matchingRules.body`.
- `$.correlationId` biểu diễn đường dẫn của thuộc tính cần so, theo cách thể hiện thường gặp trong Pact specification hỗ trợ loại matching rule này.
- Regex quy định **tập giá trị tương thích**, nên `corr-98e4bf` có thể pass dù khác example.
- `eventType` và `schemaVersion` có thể được yêu cầu exact, tùy matcher mặc định và cơ chế so khớp của bản Pact đang dùng.

Cấu trúc chính xác của `matchingRules`, đường dẫn, tên field và matcher phụ thuộc **Pact specification version và implementation**. Đừng chép phác thảo này thành artifact để publish. Trong dự án thực, hãy sinh Pact bằng DSL/plugin đã được hỗ trợ rồi kiểm tra JSON đầu ra, bao gồm việc quy tắc xuất hiện đúng **category metadata**.

### Quy trình kiểm chứng matcher metadata

Trước khi coi một matcher là hoạt động, cần kiểm tra:

1. Mã DSL/metadata rule có biên dịch với đúng dependency Pact JVM không?
2. Pact được sinh có **metadata mẫu** đúng tên và giá trị không?
3. Pact được sinh có **matching rule trên metadata** tương ứng hay chỉ có body rule?
4. Provider verification với correlation ID mới **đúng định dạng** có pass không?
5. Provider verification với correlation ID **sai định dạng** có fail không?
6. Nếu xóa `eventType` hoặc đổi `schemaVersion`, verification có fail theo ý định không?

Những thử nghiệm dương/âm đó mới chứng minh hợp đồng bảo vệ đúng giao diện; việc nhìn thấy một method có tên “matcher” trong code chưa đủ.

## 7. Exact matching cho metadata nhận diện sự kiện

`eventType` thường xác định consumer handler sẽ được gọi. Với consumer chỉ xử lý `PaymentCaptured`, kỳ vọng tốt là:

```text
metadata.eventType == "PaymentCaptured"
```

Khi provider đổi thành `PaymentAuthorized` hoặc `PaymentCancelled`, đây không đơn thuần là một tên string khác: consumer có thể xử lý sai luồng nghiệp vụ hoặc bỏ qua sự kiện.

Các trường có thể cần exact matching:

- **Event type:** `PaymentCaptured`, `InvoiceIssued`.
- **Schema version:** `1` nếu consumer chỉ hiểu schema 1.
- **Content type:** `application/json` nếu consumer chỉ hỗ trợ JSON với quy ước đó.
- **Một enum business/routing cố định:** `operation=CAPTURE` nếu nó thực sự là một phần giao diện.
- **Một giá trị bảo vệ fixture:** `tenantId=TEN-42` nếu interaction kiểm thử phải gắn đúng tenant đã được chuẩn bị.

Không nên áp exact matching theo thói quen cho `messageId`, `correlationId` hoặc timestamp được sinh mỗi lần publish. Những giá trị này thường nên được kiểm tra theo định dạng, kiểu hoặc chỉ sự hiện diện, tùy nhu cầu consumer.

### Đổi tên key khác đổi giá trị

Nếu producer vẫn gửi `PaymentCaptured` nhưng đổi metadata key từ `eventType` sang `type`, consumer đọc `eventType` có thể không còn hoạt động. Hợp đồng cần bảo vệ **sự hiện diện của key** đúng vị trí, không chỉ regex của giá trị sau khi đã tìm thấy.

Thay đổi hoa/thường ở tên key cũng cần được xét theo broker và adapter. Không thể mặc định Kafka headers, HTTP headers và Java Map có chung quy tắc case-insensitivity.

## 8. Regex matching cho metadata động

Giả sử mỗi sự kiện được gắn một correlation ID:

```text
corr-7f92a6
corr-0a9b-42
corr-15fdcc
```

Consumer muốn một mã bắt đầu bằng `corr-` và gồm chữ số/chữ thường/dấu nối. Biểu thức minh họa:

```regex
^corr-[a-z0-9-]+$
```

Trong Java string literal, có thể dùng trực tiếp chuỗi này vì không có dấu `\` cần escape:

```java
String regex = "^corr-[a-z0-9-]+$";
String example = "corr-7f92a6";
```

Nếu muốn chính xác UUID, có thể chọn pattern chặt hơn hoặc validator UUID thay vì một regex quá rộng. Nhưng không nên đòi UUID khi giao thức thật dùng một opaque ID khác.

### Bảng so khớp

| Metadata thực | Với exact `corr-7f92a6` | Với regex `^corr-[a-z0-9-]+$` |
|---|---:|---:|
| `corr-7f92a6` | Pass | Pass |
| `corr-98e4bf` | Fail | Pass |
| `corr-0a9b-42` | Fail | Pass |
| `REQ-98e4bf` | Fail | Fail |
| `corr-` | Fail | Fail |
| `null` | Fail | Fail |
| Không có key | Fail nếu key là bắt buộc | Fail nếu key là bắt buộc |

Một regex đúng định dạng **không** chứng minh mã là duy nhất, được gắn với cùng request hoặc tồn tại trong hệ thống tracing. Các thuộc tính đó nằm ở tầng nghiệp vụ/tích hợp.

### Cảnh giác với regex quá rộng

- `.*` có thể chấp nhận cả chuỗi rỗng.
- `.+` chỉ bảo đảm có ít nhất một ký tự, không kiểm tra định dạng.
- `corr-.*` có thể chấp nhận `corr-###` nếu không có ràng buộc ký tự.
- Regex có anchors `^` và `$` giúp diễn tả ý định rõ, dù cơ chế full-match/search cụ thể phải được kiểm chứng trong runtime đang dùng.

Với metadata động, **type matcher** chỉ nên dùng khi consumer thực sự không đòi một định dạng. Nếu code parse correlation ID theo pattern, matcher phải bảo vệ pattern.

## 9. Content type: metadata dùng để hiểu body

Một metadata key thường gặp trong Pact message là `contentType`, ví dụ `application/json`. Nó có thể đóng vai trò chỉ dẫn cách body được xử lý hoặc diễn giải bởi công cụ/consumer, tùy phiên bản.

Cần phân biệt:

1. **Pact message metadata `contentType`:** một thuộc tính trong hợp đồng message.
2. **Header của broker:** Kafka header, RabbitMQ property hoặc Spring header có tên do adapter/quy ước quyết định.
3. **HTTP Content-Type:** header của request/response HTTP; không tự tồn tại trong một thông điệp không dùng HTTP.
4. **CloudEvents `datacontenttype`:** thuộc tính của CloudEvents envelope; việc ánh xạ với metadata Pact là lựa chọn adapter.

Hai key `contentType` và `content-type` không được xem là tương đương nếu không có quy tắc ánh xạ được kiểm thử. Trong Pact file, tên key phải phù hợp với công cụ dùng; trong Kafka header, tên key phải phù hợp với giao thức ứng dụng.

Ví dụ, nếu consumer chỉ có JSON deserializer, đổi content type sang `application/avro` có thể làm consumer không giải mã được. Một matcher `stringType` ở content type sẽ quá rộng; exact `application/json` thường thích hợp hơn cho interaction này.

### Charset và media type parameter

`application/json` và `application/json; charset=UTF-8` có thể được thư viện xử lý theo cùng ý nghĩa hoặc khác nhau tùy consumer. Cần quyết định thỏa thuận ở mức:

- Chuỗi exact (khi consumer đòi chính xác).
- Media type tương thích theo parser (khi consumer chấp nhận parameters hợp lệ).
- Một tập media type được chấp nhận (nếu hỗ trợ nhiều định dạng).

Không nên dùng regex `application/.*` để “giải quyết” khác biệt nếu client thực tế chỉ giải mã JSON.

## 10. Schema version là hợp đồng tương thích, không chỉ là số

Giả sử metadata `schemaVersion = "1"`. Có hai thiết kế:

**Thiết kế 1: consumer chỉ hỗ trợ schema 1.** Hợp đồng nên yêu cầu exact phiên bản 1. Provider nâng lên schema 2 trước khi consumer cập nhật có thể là breaking change, dù body JSON trông vẫn có vài trường giống nhau.

**Thiết kế 2: consumer hỗ trợ schema 1 và 2.** Có thể có hai interaction/test tương ứng hoặc quy tắc chấp nhận có chủ đích. Không nên đổi thành matcher “mọi chuỗi” rồi coi như hỗ trợ vô hạn phiên bản.

Trong phiên bản schema, một giá trị `1` được lưu thành **chuỗi** khác kiểu số `1`. Broker transport có thể chỉ có byte/chuỗi; điều quan trọng là consumer và producer thống nhất representation.

| Metadata | Consumer A chỉ hiểu v1 | Consumer B hiểu v1/v2 |
|---|---|---|
| `"schemaVersion": "1"` | Hợp lệ | Hợp lệ |
| `"schemaVersion": "2"` | Có thể breaking | Hợp lệ nếu body v2 được xử lý |
| `"schemaVersion": "3"` | Breaking/chưa hỗ trợ | Chưa được chứng minh |
| Không có key | Có thể breaking | Phụ thuộc fallback đã thỏa thuận |

Một matcher linh hoạt trên version **không** thay thế việc kiểm thử body tương ứng từng schema. Consumer có thể đọc metadata `2` đúng nhưng vẫn deserialize payload sai.

## 11. Thời gian, tracing và các trường metadata biến thiên

Các trường thường gặp:

- `messageId`: định danh một lần phát hành.
- `correlationId`: nối chuỗi tương tác hoặc workflow.
- `traceparent`: mang ngữ cảnh distributed trace theo chuẩn sử dụng.
- `occurredAt` hoặc `eventTime`: thời điểm sự kiện.
- `producerVersion`: phiên bản producer, nếu consumer dùng để phân nhánh.
- `tenantId`: ngữ cảnh tenant.

Không nên khóa exact timestamp như `2026-12-12T10:00:00Z` nếu mục tiêu là chấp nhận các thời điểm hợp lệ. Thay vào đó, chọn rule về format/time thích hợp nếu DSL hỗ trợ, hoặc bổ sung test parse thời gian.

Tuy nhiên, “đúng định dạng timestamp” chưa bảo đảm timestamp nằm trong khoảng hợp lý, tăng dần hay không bị clock skew. Tương tự, matcher cho `traceparent` không chứng minh ngữ cảnh trace đã được truyền tới mọi service.

### Lưu ý về bảo mật và dữ liệu nhạy cảm

Không đưa access token thật, email thực của khách hàng hay secret vào giá trị metadata mẫu được ghi trong Pact file/Broker. Pact file có thể được publish và truy cập bởi nhiều pipeline/đội. Nếu một thông điệp có header xác thực, có thể kiểm tra định dạng hoặc một **token giả phục vụ kiểm thử**, không dùng credential production.

Ngoài ra, metadata được dùng cho routing/authorization có thể cần test an ninh riêng; một matcher cú pháp không chứng minh hệ thống áp dụng đúng quyền truy cập.

## 12. Phân biệt message metadata với Kafka headers

Trong Kafka, một record có các yếu tố như:

```text
topic      = payments.captured
key        = PAY-42
value      = JSON body
headers    = {
  eventType: bytes("PaymentCaptured"),
  schemaVersion: bytes("1"),
  correlationId: bytes("corr-7f92a6")
}
partition  = 3
offset     = 871
timestamp  = ...
```

Đây là ví dụ diễn giải, không phải cấu trúc Pact JSON. Những yếu tố trên có vai trò khác nhau:

| Thành phần Kafka | Có tự thành Pact message metadata không? | Cách bảo vệ |
|---|---|---|
| Header `eventType` | **Không tự động** | Adapter ánh xạ và contract matcher nếu được hỗ trợ |
| Header `correlationId` | **Không tự động** | Kiểm tra header-to-metadata mapping và matcher regex |
| Record `key` | Không mặc định | Test producer record/key và logic partition khi consumer phụ thuộc |
| `topic` | Không mặc định | Kiểm tra cấu hình publisher/subscriber, integration test broker |
| `partition`/`offset` | Không mặc định | Test broker/integration khi có yêu cầu; thường không khóa vào Pact |
| Record `value` | Thường là body sau bước chuyển đổi thích hợp | Body matching rules |

Kafka header values ở mức API client là mảng byte; nếu application code gửi chuỗi, adapter phải encode/decode đúng charset và giữ đúng tên key. Pact metadata có thể chứa chuỗi `"PaymentCaptured"` nhưng chỉ có ý nghĩa với Kafka thực tế khi test xác minh việc chuyển đổi đó.

**Lỗi phổ biến:** Pact message verification pass vì provider method trả đúng `Map<String,String>`, nhưng code `KafkaTemplate` lại dùng header tên `event_type`. Hợp đồng trên message được tạo ra đã đúng, song đường vận chuyển thật khác. Cần thêm một test tích hợp cho producer adapter hoặc test mapping header.

## 13. RabbitMQ/AMQP và Spring Messaging

Với RabbitMQ, các khái niệm có thể gồm:

- Exchange và routing key.
- AMQP properties như `contentType`, `messageId`, `correlationId`.
- Headers table chứa thuộc tính tùy chỉnh.
- Body là byte payload.

Trong Spring Messaging, `Message<T>` có `getPayload()` và `getHeaders()`. Đó là một abstraction hữu ích nhưng không đồng nghĩa mọi header được lưu nguyên trạng qua RabbitMQ/Kafka.

Bảng so sánh:

| Khái niệm logic | Spring Message | Kafka | RabbitMQ |
|---|---|---|---|
| Body | `getPayload()` | Record value | AMQP body |
| Loại nội dung | Header hoặc cấu hình converter | Header ứng dụng hoặc serializer convention | Content type property |
| Correlation ID | Message header/adapter | Header byte | Correlation ID property hoặc header |
| Event type | Header hoặc body | Header hoặc body | Header hoặc body |
| Routing destination | Channel/binding config | Topic | Exchange/routing key |

Với bất kỳ broker nào, **đầu vào contract test phải phản ánh message mà consumer thật sự nhận**, không chỉ một đối tượng do provider test tạo thủ công mà thiếu layer mapping. Khi metadata là yếu tố sống còn, nên kiểm tra cả contract và serialization/transport integration.

## 14. Thiết kế adapter kiểm thử để không làm sai ý nghĩa metadata

Một cách tổ chức dễ bảo trì là để ứng dụng có **envelope logic** riêng cho event:

```java
public record EventEnvelope(
    byte[] payload,
    Map<String, String> metadata
) {}
```

Adapter producer có thể xây envelope logic từ sự kiện nghiệp vụ, rồi ghi sang Kafka/RabbitMQ. Adapter consumer giải mã headers/properties của broker về cùng một mô hình mà handler hiểu.

Điểm thuận lợi:

1. Test message contract có thể kiểm tra **payload và metadata logic**.
2. Test adapter xác minh mapping từ `metadata["correlationId"]` đến header thực ở broker.
3. Handler consumer có thể được test với envelope giả lập để kiểm tra dispatch/deserialize.
4. Các vấn đề routing, partition, delivery và retry được kiểm tra tại lớp tích hợp riêng.

Nhưng cần tránh tạo một adapter test khác production chỉ để Pact pass. **Provider message verification nên sử dụng cùng hàm/đường tạo message mà production publisher thực sự dùng** ở mức hợp lý; consumer test nên chạy logic giải mã và xử lý của consumer.

### Ví dụ kiểm tra logic consumer bằng JUnit

Giả sử consumer có một hàm `handle(EventEnvelope)`; với dữ liệu mẫu:

```java
@Test
void handlesCapturedPaymentUsingMetadata() {
    byte[] payload = """
        {"paymentId":"PAY-42","orderId":"ORD-42",
         "amount":125000,"currency":"VND"}
        """.getBytes(StandardCharsets.UTF_8);

    EventEnvelope message = new EventEnvelope(
        payload,
        Map.of(
            "contentType", "application/json",
            "eventType", "PaymentCaptured",
            "schemaVersion", "1",
            "correlationId", "corr-7f92a6"
        )
    );

    notificationHandler.handle(message);

    assertThat(notificationRepository.sentReceiptFor("PAY-42"))
        .isTrue();
}
```

`notificationHandler` và `notificationRepository` là API minh họa do dự án tự viết. Test này thể hiện consumer dùng metadata để xử lý message, **nhưng chưa phải consumer Pact test hoàn chỉnh** và không kiểm chứng provider. Muốn tạo contract Pact, cần dùng message consumer testing API của phiên bản Pact JVM đang dùng và bảo đảm tương tác sinh ra chứa metadata expectation/matchers đúng ý định.

## 15. Provider verification phải tạo cả payload và metadata

Với asynchronous message Pact, provider verification thường yêu cầu provider sinh ra **thông điệp tương ứng với mô tả**, sau đó verifier so cả nội dung và metadata được cung cấp. Trong Pact JVM, việc này có thể được thực hiện qua provider method, plugin hoặc endpoint/message target tùy phiên bản.

Một cấu trúc trả về về mặt ý nghĩa là:

```text
Provider state:
  "payment PAY-42 has been captured"

Provider-generated message:
  contents:
    paymentId = "PAY-42"
    orderId = "ORD-42"
    amount = 125000
    currency = "VND"

  metadata:
    contentType = "application/json"
    eventType = "PaymentCaptured"
    schemaVersion = "1"
    correlationId = "corr-a13f99"
```

Nếu hợp đồng yêu cầu `eventType` và `schemaVersion` exact, hai giá trị đó phải giữ nguyên. Nếu matcher regex `correlationId` thực sự được khai báo và áp dụng, `corr-a13f99` có thể pass dù khác example `corr-7f92a6`.

### Cần phân biệt ba việc

- **Sinh được object sự kiện:** code nghiệp vụ provider tạo payload đúng.
- **Biểu diễn message contract:** provider verification đọc body và metadata ở dạng mà Pact verifier hỗ trợ.
- **Đưa message lên broker thật:** Kafka/RabbitMQ adapter encode, đặt key, header, topic/exchange và publish.

Provider verification theo phương pháp message pact không mặc nhiên chứng minh việc publish lên broker đã xảy ra. Nếu một contract chỉ xác minh một provider method tạo `MessageAndMetadata` (hoặc kiểu tương đương của phiên bản Pact), vẫn cần test adapter khi yêu cầu về header thực, routing hay serialization chưa được bao phủ.

## 16. Bài test âm tính: làm sao biết matcher không quá rộng?

Chỉ chạy một message hợp lệ không đủ chứng minh metadata rule bảo vệ giao diện. Hãy lập một ma trận kỳ vọng:

| Provider message | Kết quả kỳ vọng | Lý do |
|---|---|---|
| `eventType=PaymentCaptured`, `schemaVersion=1`, correlation ID hợp lệ | **Pass** | Đúng thông điệp consumer hỗ trợ |
| Correlation ID mới nhưng vẫn đúng regex | **Pass** | Metadata động không bị khóa theo example |
| `eventType=PaymentCancelled` | **Fail** | Consumer đang kiểm tra sự kiện captured |
| `schemaVersion=2` | **Fail** nếu consumer chỉ hỗ trợ v1 | Phá vỡ quy ước deserialize |
| Thiếu `contentType` | **Fail** nếu là bắt buộc | Consumer không biết cách giải mã |
| `correlationId=???` | **Fail** nếu regex yêu cầu dạng `corr-...` | Sai định dạng |
| Thiếu `correlationId` | Tùy contract | Có thể optional nếu consumer không cần |
| Body JSON hợp lệ nhưng headers Kafka bị encode sai | **Fail** ở integration test adapter | Pact message matcher có thể không thấy lỗi này |

Các kỳ vọng được ghi trong bảng là **mục tiêu thiết kế test**, không phải khẳng định mọi Pact DSL/phiên bản đều tự tạo lỗi đúng như vậy. Khi triển khai, cần xác minh quy tắc đã thực sự xuất hiện trong Pact file và được verifier sử dụng.

Nếu test với correlation ID mới vẫn fail, có thể matching rule chưa được áp dụng đúng category metadata và verifier đang so exact example. Nếu một event type sai vẫn pass, hãy xem tên key, đường dẫn matcher và khả năng matcher bị nới quá mức.

## 17. Key thiếu, giá trị rỗng, null và giá trị thêm

Các tình huống thường gặp:

```json
{"eventType":"PaymentCaptured"}
```

```json
{"eventType":""}
```

```json
{"eventType":null}
```

```json
{}
```

Không nên coi các trường hợp này như nhau:

- Có key với chuỗi đúng: đáp ứng exact example nếu các điều kiện khác cũng hợp lệ.
- Có key nhưng chuỗi rỗng: vẫn là string, nhưng có thể không hợp lệ về nghiệp vụ.
- Key có giá trị `null`: không phải chuỗi và có thể không thể biểu diễn như một broker header bình thường.
- Thiếu key: consumer có thể không định tuyến được thông điệp.

Matcher type cho string không tự làm rõ ràng buộc “bắt buộc có nội dung”. Optional/null metadata cần được xác nhận theo cơ chế của Pact version và mô hình transport. Đừng tùy tiện bỏ key khỏi Pact rồi mặc định `null` và missing luôn tương thích.

### Metadata bổ sung

Provider có thể thêm `producerBuild` hoặc `traceFlags`. Nếu consumer bỏ qua key lạ, thay đổi thường không phá vỡ tích hợp. Nhưng nếu message adapter từ chối header không nhận diện hoặc consumer dùng schema đóng cho metadata, kết quả có thể khác. Hãy kiểm thử hành vi thật của consumer thay vì dựa vào giả định “thêm metadata luôn an toàn”.

## 18. So sánh metadata theo kiểu hay theo định dạng?

Cùng một thuộc tính `correlationId`, có ba mức:

1. **Exact**: chỉ `corr-7f92a6` được chấp nhận.
2. **Type**: chuỗi bất kỳ được chấp nhận.
3. **Regex/format**: chuỗi khớp mẫu định danh được chấp nhận.

Nếu consumer chỉ đưa correlation ID vào log không parse, type matcher có thể đủ. Nếu trace collector hoặc parser yêu cầu một pattern, cần định dạng mạnh hơn. Nếu test dùng một fixture bắt buộc phải khớp đúng correlation ID từ request và response, exact hoặc một cơ chế kiểm tra quan hệ có thể phù hợp.

Với `timestamp`, có thể cần kiểm tra parse ISO-8601 thay vì exact; với `retryCount`, có thể cần số nguyên không âm; với `contentType`, có thể cần media type exact hoặc tương thích.

**Cấu trúc dữ liệu metadata phải được thống nhất trước.** Nếu broker trả `retryCount` là bytes của chuỗi `"2"` nhưng Pact matcher kỳ vọng JSON integer 2, verifier chỉ có thể so đúng khi adapter ánh xạ về cùng kiểu theo contract. Nếu adapter ngầm chuyển đổi không nhất quán, CI có thể báo lỗi giả hoặc bỏ lọt lỗi thực.

## 19. Vấn đề case sensitivity, encoding và dữ liệu nhị phân

**Tên key:** Một số thư viện HTTP xử lý header names không phân biệt chữ hoa/thường; Java `Map` và Kafka header keys lại có thể phân biệt. Không nên tự suy rằng `EventType`, `eventType` và `eventtype` là một trong mọi kênh vận chuyển.

**Giá trị:** `PaymentCaptured` thường là enum phân biệt chữ hoa/thường; `paymentcaptured` không tự tương đương nếu consumer dispatch theo exact string.

**Encoding:** Kafka header value là byte. Nếu hai bên thống nhất UTF-8, test phải bảo vệ adapter chuyển `corr-...` thành và từ bytes đúng charset. Một message contract ở mức Java String có thể không phát hiện lỗi chọn charset khi ghi broker.

**Binary metadata:** Một số AMQP/Kafka properties có kiểu byte hoặc số, không biểu diễn trực tiếp như chuỗi JSON. Khi dùng Pact, cần kiểm tra khả năng biểu diễn dạng metadata và matcher tương ứng, hoặc dùng integration test riêng cho byte/serialization.

**Duplicate headers:** Kafka có thể chứa nhiều header cùng key tùy API, trong khi `Map<String,String>` không thể đại diện nhiều giá trị. Nếu consumer phụ thuộc vào duplicate hoặc thứ tự header, đừng dùng Map đơn giản rồi cho rằng contract bảo vệ được những thông tin đã bị mất.

## 20. CloudEvents và metadata Pact không giống nhau

CloudEvents định nghĩa một tập thuộc tính chuẩn như `id`, `source`, `type`, `specversion` và `datacontenttype`. Một producer có thể phát CloudEvents qua Kafka hoặc HTTP.

Ví dụ CloudEvents dạng JSON minh họa:

```json
{
  "specversion": "1.0",
  "id": "evt-42",
  "source": "/payments",
  "type": "com.example.payment.captured",
  "datacontenttype": "application/json",
  "data": {
    "paymentId": "PAY-42",
    "amount": 125000
  }
}
```

Những trường này có thể nằm trong **body envelope** (structured mode) hoặc được chuyển thành transport headers (binary mode). Vì vậy, **đường dẫn matcher** tùy format:

- Nếu `type` nằm trong body CloudEvents, body matcher kiểm tra `$.type`.
- Nếu adapter ánh xạ `type` vào metadata của Pact, matcher metadata phải kiểm tra đúng key được ánh xạ.
- Nếu consumer nhận CloudEvents qua Kafka headers, integration test phải xác minh việc ánh xạ thực.

Một khái niệm nghiệp vụ có thể nằm ở nhiều chỗ. **Không thể đặt matcher vào `matchingRules.metadata` chỉ vì tên trường “nghe như metadata”**, nếu vị trí thực tế consumer đọc là body.

## 21. Nhiều consumer có thể cần metadata khác nhau

Giả sử `payment-service` phục vụ hai consumer:

- `notification-service` cần `eventType` và `schemaVersion` để chọn handler và deserialize.
- `analytics-service` cần `eventType` và `occurredAt` để ghi nhận thời điểm sự kiện.
- `fraud-service` cần `tenantId` và `correlationId` để liên kết giao dịch và rule kiểm tra.

Cùng một sự kiện có thể cần **các hợp đồng consumer-driven khác nhau**. Provider verification nên chạy với những hợp đồng liên quan đến consumer versions đang hoạt động, thay vì lấy một consumer làm đại diện cho tất cả.

Nếu provider bỏ `occurredAt`, verification với `notification-service` có thể vẫn pass vì consumer đó không yêu cầu trường này. Nhưng `analytics-service` có thể bị ảnh hưởng. Do đó, publish Pact theo consumer version và xác minh đúng tập hợp consumer liên quan là điều quan trọng.

Đừng cố biến một Pact message thành “một sơ đồ toàn bộ headers của mọi consumer” nếu mục tiêu là bảo vệ **nhu cầu quan sát thực tế của từng consumer**. Có thể có một schema sự kiện chung ngoài Pact, nhưng hợp đồng consumer-driven vẫn cần nói rõ từng consumer dựa vào trường nào.

## 22. Xử lý thay đổi metadata: tương thích và breaking change

Các tình huống thường gặp:

| Thay đổi của provider | Nguy cơ đối với consumer | Cách xử lý |
|---|---|---|
| `eventType` đổi từ `PaymentCaptured` thành `CapturedPayment` | Breaking với consumer dispatch theo tên cũ | Phối hợp version/migration, duy trì tên cũ khi cần |
| `schemaVersion` từ `1` lên `2` | Có thể breaking | Consumer nâng hỗ trợ trước hoặc có chiến lược hỗ trợ song song |
| `correlationId` đổi giá trị nhưng vẫn đúng định dạng | Thường tương thích | Dùng regex/type matcher hợp lý |
| `correlationId` đổi định dạng mà parser phụ thuộc pattern | Có thể breaking | Đàm phán format và cập nhật contract |
| Thêm metadata không được consumer dùng | Thường tương thích | Kiểm tra parser/adapter có chấp nhận extra key không |
| Bỏ metadata bắt buộc | Breaking | Provider phải giữ hoặc consumer chuyển sang hành vi mới có chủ đích |
| Đổi key `contentType` thành `content-type` | Có thể breaking | Thống nhất mapping hoặc version hóa adapter |
| Đổi media type JSON sang Avro | Breaking với consumer chỉ hỗ trợ JSON | Nâng serializer/deserializer và contract có kế hoạch |
| Chuyển `schemaVersion` từ chuỗi sang số | Có thể breaking về kiểu | Kiểm tra contract cùng transport encoding |

**Không đánh giá chỉ bằng việc payload JSON có đổi hay không.** Một thay đổi chỉ ở metadata vẫn có thể phá hỏng giao tiếp dù message body không thay đổi một byte.

### Chiến lược chuyển đổi an toàn

Nếu muốn đổi `eventType` từ `PaymentCaptured` sang `PaymentSettled`:

1. Tìm các consumer versions đang phụ thuộc tên cũ.
2. Thống nhất cách chuyển đổi: ví dụ consumer hỗ trợ cả hai event types trong giai đoạn tương thích.
3. Consumer cập nhật test và Pact tương ứng, publish version mới.
4. Provider kiểm chứng các contract liên quan và không bỏ tên cũ khi vẫn còn consumer cần.
5. Theo dõi môi trường triển khai, sử dụng kết quả verification và quyết định deprecate theo phiên bản thật sự đang chạy.

Sửa matcher từ exact thành regex `.*` để test pass **không phải chiến lược tương thích** nếu consumer chưa hỗ trợ tên mới.

## 23. Pact Broker, phiên bản và CI/CD cho message contracts

Một luồng thông dụng:

```mermaid
flowchart TD
    A["Consumer message test"] --> B["Sinh Pact có body + metadata expectations"]
    B --> C["Publish Pact với consumer version"]
    C --> D["Pact Broker"]
    E["Provider build + state setup"] --> F["Message provider verification"]
    D --> F
    F --> G["Publish verification với provider version"]
    G --> D
    D --> H["Kiểm tra khả năng deploy"]
    H --> I{"Có bằng chứng tương thích?"}
    I -->|Có| J["Tiếp tục phát hành"]
    I -->|Không hoặc thiếu| K["Điều tra và xác minh lại"]
```

**Consumer test** mô phỏng thông điệp để kiểm tra handler/deserializer thực của consumer và sinh kỳ vọng. **Provider verification** yêu cầu provider tạo thông điệp theo state rồi so với Pact, bao gồm metadata matchers được hỗ trợ. **Pact Broker** quản lý artifact và kết quả gắn với phiên bản; nó không tự phát Kafka record và không tự thực hiện kiểm tra broker headers.

Trong CI cần bảo đảm:

- Consumer test tạo Pact có **metadata và matching rules** như kỳ vọng.
- Provider verification thực sự chạy, không chỉ có bước kết nối Broker.
- Kết quả provider được publish với **phiên bản provider** đúng.
- `can-i-deploy` hoặc cổng triển khai tương ứng xem xét những consumer/provider versions sẽ cùng tồn tại trong môi trường.
- Adapter Kafka/RabbitMQ có kiểm thử riêng nếu tên header, encode/decode, routing hoặc partition thuộc yêu cầu của hệ thống.

Không nên xem một provider verification pass của build cũ là bằng chứng cho một build mới chưa được chạy.

## 24. Phối hợp với Spring Cloud Contract

Spring Cloud Contract cũng có thể dùng để đặc tả và xác minh các hợp đồng message trong hệ Spring, sinh test và dùng stub theo phiên bản/cấu hình phù hợp. Tuy nhiên, DSL của SCC **không giống Pact JVM**: metadata/header expectations, matcher và cấu hình messaging cần dùng cú pháp riêng của SCC.

Cách so sánh theo trách nhiệm:

| Nhu cầu | Pact message | Spring Cloud Contract |
|---|---|---|
| Consumer mô tả message cần nhận | Message Pact, body và metadata expectations | Contract DSL theo quy trình đã thống nhất |
| Cần matcher cho một metadata động | Metadata matching rule nếu Pact spec/JVM hỗ trợ | Matcher phù hợp trong SCC DSL/version |
| Provider sinh message thật để verify | Pact message provider verification | Generated provider test hoặc cơ chế kiểm thử message của SCC |
| Consumer dùng message mẫu | Message consumer test và mock message theo API Pact | Stub/kiểm thử message theo cơ chế SCC |
| Quản lý tương thích | Pact Broker + verification version | Version contract/stub, test provider và CI theo chính sách dự án |

Đừng giả định metadata `contentType` trong Pact tương đương tự động với Spring Cloud Stream header `contentType` trong mọi binding và converter. Nếu cần, hãy viết test adapter để chứng minh sự ánh xạ đó.

## 25. Bài tập: chọn matcher metadata phù hợp

`notification-service` nhận sự kiện có message body:

```json
{
  "paymentId": "PAY-101",
  "amount": 350000,
  "currency": "VND"
}
```

Metadata:

```json
{
  "contentType": "application/json",
  "eventType": "PaymentCaptured",
  "schemaVersion": "1",
  "correlationId": "corr-22ac19",
  "tenantId": "TEN-18",
  "occurredAt": "2026-12-12T10:00:00Z"
}
```

Giả định:

- Consumer **chỉ** xử lý `PaymentCaptured`, schema v1, JSON.
- Consumer ghi log correlation ID theo quy tắc `corr-...`.
- Consumer dùng `tenantId` để truy vấn cấu hình tenant; ID có dạng `TEN-<số>`.
- Consumer parse `occurredAt` thành thời gian, nhưng không yêu cầu đúng một timestamp cụ thể.
- Consumer không dùng tên build hoặc instance producer.

**Phân loại đề xuất:**

| Metadata | Quy tắc phù hợp | Vì sao |
|---|---|---|
| `contentType` | Exact `application/json` | Consumer chỉ giải mã JSON |
| `eventType` | Exact `PaymentCaptured` | Định tuyến handler |
| `schemaVersion` | Exact `"1"` | Chỉ hiểu schema v1 |
| `correlationId` | Regex `^corr-[a-z0-9-]+$` | Động nhưng cần định dạng |
| `tenantId` | Regex `^TEN-[0-9]+$` | Có quy tắc ID; vẫn cần kiểm tra quyền riêng |
| `occurredAt` | Time-format matcher hoặc test parser | Giá trị thay đổi; yêu cầu parse được |
| `producerInstance` | Không bắt buộc đưa vào contract nếu consumer không dùng | Tránh ràng buộc thừa |

### Kiểm thử các trường hợp thay đổi

1. Provider trả `corr-73a420` thay vì `corr-22ac19`. **Nên pass**, nếu matcher regex đã được áp dụng đúng và các trường khác hợp lệ.
2. Provider trả `eventType = PaymentFailed`. **Nên fail**, vì consumer chỉ xử lý captured.
3. Provider trả `schemaVersion = "2"`. **Nên fail** trong kịch bản consumer chỉ hiểu v1.
4. Provider bỏ `tenantId`. **Nên fail** nếu consumer cần nó để xử lý đúng tenant.
5. Producer bổ sung `producerInstance = "node-5"`. **Thường tương thích** nếu consumer bỏ qua metadata lạ.
6. Kafka producer dùng header `tenant_id` thay vì `tenantId`. **Adapter integration test phải phát hiện** nếu consumer yêu cầu key cũ, dù Pact message metadata được tạo trong một provider method có thể vẫn đúng.

### Câu hỏi tự kiểm tra

- **Tại sao `withMetadata(Map.of(...))` chưa đủ chứng minh có regex matcher?** Vì nó có thể chỉ ghi giá trị ví dụ; phải kiểm tra matching rule thực sự trong category metadata.
- **Vì sao không đặt `correlationId` matcher vào `PactDslJsonBody` nếu consumer đọc header?** Vì đó là body matcher, sai vị trí cần kiểm tra.
- **Tại sao `schemaVersion` kiểu string khác kiểu number?** Vì consumer/broker adapter có thể xử lý kiểu dữ liệu khác nhau; cần thống nhất representation.
- **Broker có tự hiểu Kafka partition/offset không?** Không; Pact Broker lưu hợp đồng và verification, không thay thế test broker.
- **Nếu provider verification pass nhưng Kafka adapter encode header sai thì sao?** Cần test adapter/integration để phát hiện phần ngoài phạm vi verifier.
- **Có thể nới exact `eventType` thành regex `.*` để giữ CI xanh không?** Không nên, nếu nó làm mất yêu cầu định tuyến thật của consumer.

## 26. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Khắc phục |
|---|---|---|
| Provider đổi `correlationId` hợp lệ nhưng verify fail | Metadata đang bị so exact example | Thêm metadata matcher đúng category và xác minh lại |
| Event type sai nhưng verification pass | Dùng type matcher thay vì exact | Khóa tên event nếu consumer cần |
| Metadata regex có trong code nhưng không xuất hiện trong Pact JSON | DSL/plugin/version không hỗ trợ hoặc đặt sai nơi | Kiểm tra Pact file và API đang sử dụng |
| Thay đổi Kafka header không bị Pact phát hiện | Contract kiểm tra envelope logic, không kiểm tra transport | Test mapping adapter/broker |
| Dùng `contentType` trong Pact nhưng consumer đợi `content-type` | Quy ước tên key không thống nhất | Chuẩn hóa ánh xạ và test |
| Header trông như chuỗi nhưng deserialize lỗi | Charset hoặc kiểu byte không phù hợp | Test serialize/deserialize thực |
| Trường thiếu vẫn được chấp nhận | Matcher không bảo vệ presence hoặc interaction thiếu key | Thêm kỳ vọng và negative test |
| Timestamp mới làm test fail | Khóa exact timestamp | Dùng format matcher hoặc dữ liệu/clock kiểm soát |
| `schemaVersion` chuyển 1 → 2 không báo lỗi | Matcher version quá rộng | Ràng buộc đúng các version consumer hỗ trợ |
| Test consumer pass nhưng provider khác schema | Chưa có provider verification tương ứng | Verify và publish đúng provider version |
| Provider verify pass nhưng message không tới consumer | Topic/routing/binding chưa test | Thêm broker integration test và vận hành |
| Test lúc pass lúc fail | Fixture/state hoặc dynamic value không được kiểm soát | Cô lập provider state, ổn định generator/adapter |

## 27. Checklist khi review Pact message metadata

- [ ] Liệt kê các metadata key mà consumer **thực sự đọc và phụ thuộc**.
- [ ] Phân biệt metadata của Pact với body, broker headers, Kafka key/offset/partition và RabbitMQ routing properties.
- [ ] Chọn exact matcher cho event name, schema version và content type khi đó là cam kết cố định.
- [ ] Chọn regex/type/format matcher cho ID hoặc timestamp động theo nhu cầu thực, không khóa cứng giá trị ví dụ.
- [ ] Kiểm tra tên key, chữ hoa/thường, kiểu dữ liệu, charset, nullability và sự hiện diện.
- [ ] Đảm bảo example hợp lệ với matcher; không đưa token hoặc dữ liệu nhạy cảm thật vào Pact.
- [ ] Kiểm tra Pact JSON có **matchingRules.metadata** hoặc cấu trúc tương ứng theo spec/version, không chỉ có giá trị mẫu.
- [ ] Chạy positive/negative verification để chứng minh matcher thật sự chấp nhận và từ chối đúng.
- [ ] Kiểm tra consumer handler/deserializer xử lý message theo metadata đúng như sản phẩm.
- [ ] Provider state tạo dữ liệu xác định, tách biệt, lặp lại được.
- [ ] Kiểm tra adapter Kafka/RabbitMQ/Spring Mapping nếu có những thuộc tính transport mà Pact message verifier không bao phủ.
- [ ] Publish Pact theo consumer version, verification theo provider version và kiểm tra tổ hợp version trước khi deploy.
- [ ] Review thay đổi matcher như một thay đổi hợp đồng có thể mở rộng hoặc thu hẹp tập giá trị được chấp nhận.

**Kết luận:** **Giá trị metadata ví dụ** cho Pact một thông điệp cụ thể để mô phỏng và kiểm tra mã consumer, còn **matcher metadata** xác định những giá trị mà provider được phép phát hành. Quy tắc đúng phải bảo vệ các thông tin định tuyến, định dạng và phiên bản mà consumer thật sự cần, nhưng cho phép những ID hoặc timestamp hợp lệ thay đổi. Đồng thời, Pact message metadata không tự bao phủ mọi header và tính chất của broker: cần phối hợp message contract, provider verification, test adapter và bằng chứng phiên bản trong Pact Broker/CI/CD để bảo vệ toàn bộ ranh giới tích hợp.
