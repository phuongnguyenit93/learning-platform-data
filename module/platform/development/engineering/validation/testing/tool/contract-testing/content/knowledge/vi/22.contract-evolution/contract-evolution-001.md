# Tương thích ngược và tương thích xuôi theo từng chiều giao tiếp

Khi một API hoặc message schema thay đổi, câu hỏi “thay đổi này có backward compatible không?” thường chưa đủ rõ. Một hệ thống có ít nhất hai vai trò: **bên ghi/gửi dữ liệu (writer)** và **bên đọc/nhận dữ liệu (reader)**. Một thay đổi có thể an toàn theo chiều writer mới → reader cũ nhưng không an toàn theo chiều writer cũ → reader mới. Nó cũng có thể an toàn cho HTTP response nhưng phá HTTP request, hoặc tương thích với một consumer nhưng không tương thích với consumer khác.

Ví dụ, `pricing-service` thêm field `discountAmount` vào response. Consumer cũ có thể bỏ qua field mới và tiếp tục hoạt động. Nhưng một consumer mới được viết để bắt buộc đọc field này có thể không hoạt động với provider cũ chưa trả nó. Cùng một thay đổi có thể **tương thích xuôi với consumer cũ** nhưng **không tương thích ngược với consumer mới**.

Bài thuộc chương **Tiến hóa hợp đồng** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`. Ngữ cảnh là kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract; mục tiêu là đánh giá thay đổi theo đúng chiều giao tiếp, thiết kế consumer/provider tests, quản lý version và triển khai an toàn qua CI/CD.

**Quy tắc đầu tiên:** luôn nói rõ “ai là writer, ai là reader, phiên bản nào viết, phiên bản nào đọc”. Sau đó mới gắn nhãn backward/forward. Không dùng hai thuật ngữ này như nhãn tuyệt đối cho một field hoặc một API mà không chỉ ra chiều dữ liệu.

## 1. Định nghĩa theo writer và reader

Trong tiến hóa schema, một quy ước thường dùng là:

- **Backward compatible (tương thích ngược):** reader mới có thể đọc dữ liệu được writer cũ tạo ra. Nói cách khác, phiên bản reader mới vẫn hiểu định dạng cũ.
- **Forward compatible (tương thích xuôi):** reader cũ có thể đọc dữ liệu do writer mới tạo ra. Phiên bản reader cũ chịu được định dạng mới.
- **Full compatible (tương thích hai chiều):** cả hai điều kiện trên đều đúng.
- **Breaking/incompatible:** có ít nhất một chiều cần hỗ trợ nhưng không đáp ứng.
- **Unknown/not verified:** chưa có đủ bằng chứng để kết luận; đây không phải PASS và cũng chưa phải mismatch đã xác minh.

```mermaid
flowchart TD
    W1[Writer phiên bản cũ] --> D1[Dữ liệu định dạng cũ]
    D1 --> R2[Reader phiên bản mới]
    W2[Writer phiên bản mới] --> D2[Dữ liệu định dạng mới]
    D2 --> R1[Reader phiên bản cũ]
    D1 --> R1[Reader phiên bản cũ]
    D2 --> R2[Reader phiên bản mới]
    R2 --> B[Backward: reader mới đọc dữ liệu cũ]
    R1 --> F[Forward: reader cũ đọc dữ liệu mới]
```

Quy ước này đặc biệt phổ biến khi nói về schema evolution của event/message. Tuy nhiên, trong API design, một số nhóm gọi “backward compatible API change” theo góc nhìn provider hoặc consumer mà không nêu rõ reader/writer. Để tránh nhập nhằng, bài này dùng **định nghĩa writer/reader** và luôn nêu cụ thể cặp phiên bản.

### 1.1. Ma trận hai chiều

| Writer | Reader | Câu hỏi | Nếu đọc được |
|---|---|---|---|
| Cũ | Mới | Reader mới có hiểu payload cũ không? | Backward compatible |
| Mới | Cũ | Reader cũ có hiểu payload mới không? | Forward compatible |
| Cũ | Cũ | Baseline hiện tại có hoạt động không? | Baseline |
| Mới | Mới | Các phiên bản mới có làm việc với nhau không? | Current-version compatibility |

Chỉ kiểm tra cặp mới/mới không chứng minh được khả năng rollout. Trong triển khai rolling hoặc blue-green, các phiên bản cũ và mới có thể chạy đồng thời; cần kiểm tra những cặp chéo có thể xuất hiện trong thực tế.

## 2. Tại sao phải phân tích từng chiều giao tiếp?

Một ứng dụng Spring có thể vừa gửi request HTTP, vừa nhận response HTTP, vừa phát message Kafka và vừa nhận message RabbitMQ. Các vai trò writer/reader khác nhau ở từng đường:

| Đường giao tiếp | Writer | Reader |
|---|---|---|
| HTTP request | Consumer/client | Provider/server |
| HTTP response | Provider/server | Consumer/client |
| Event do service phát | Producer | Subscriber/consumer |
| Command gửi qua queue | Sender | Handler nhận command |
| Message response/reply | Service phát reply | Client nhận reply |
| Database event/outbox | Service ghi event | Relay/broker/consumer |

Ví dụ `checkout-service` là consumer của `pricing-service` ở HTTP request, nhưng lại là provider của một API mà `mobile-app` gọi. Cùng một service có thể ở cả hai vai trò trong những interaction khác nhau.

**Không kết luận “pricing-service tương thích ngược” nếu chưa xác định nó đang ghi hay đọc dữ liệu nào.** Một provider thay đổi cách đọc request khác với việc thay đổi cách ghi response.

## 3. HTTP request: consumer ghi, provider đọc

Với HTTP request:

- Consumer tạo request (writer).
- Provider parse và xử lý request (reader).

Giả sử request cũ:

```http
POST /v1/quotes
Content-Type: application/json

{
  "sku": "SKU-42",
  "quantity": 2
}
```

Phiên bản consumer mới bổ sung field tùy chọn:

```json
{
  "sku": "SKU-42",
  "quantity": 2,
  "channel": "WEB"
}
```

Đánh giá hai chiều:

- **Provider mới đọc request cũ:** nếu `channel` không bắt buộc và provider có default hợp lệ, provider mới có thể tiếp tục xử lý payload cũ. Đây là backward compatibility theo hướng reader/provider mới ← writer/consumer cũ.
- **Provider cũ đọc request mới:** nếu provider cũ bỏ qua field chưa biết, request mới có thể hoạt động. Nếu provider cũ dùng schema strict và từ chối unknown field, chiều forward compatibility bị phá.

### 3.1. Thêm field request có luôn an toàn?

Không. Cần kiểm tra:

1. Provider cũ có từ chối field lạ không?
2. Field mới có thật sự optional không?
3. Provider mới xử lý khi field vắng mặt thế nào?
4. Giá trị mặc định có giữ nguyên semantics cũ không?
5. Có validation, signature hoặc canonicalization phụ thuộc toàn bộ body không?
6. Có gateway/WAF/schema validator đứng trước provider không?

Nếu `channel` mới làm thay đổi giá, nhưng provider cũ bỏ qua nó, request có thể được nhận nhưng nghiệp vụ lại sai. “Không lỗi parse” chưa đủ chứng minh tương thích nghiệp vụ.

### 3.2. Thêm field bắt buộc vào request

Nếu provider mới yêu cầu `channel` phải có, consumer cũ vẫn gửi body không có field đó. Provider mới không đọc được request cũ, do đó thay đổi **không backward compatible** với consumer cũ.

Cách rollout an toàn thường là:

1. Provider triển khai trước, chấp nhận cả request cũ và request mới.
2. Consumer bắt đầu gửi field mới.
3. Quan sát các consumer versions đã chuyển đổi.
4. Chỉ sau khi không còn consumer cũ cần hỗ trợ mới cân nhắc bắt buộc field ở version/API tiếp theo.

Không phát hành provider mới yêu cầu field mà consumer cũ chưa thể gửi.

## 4. HTTP response: provider ghi, consumer đọc

Với HTTP response:

- Provider tạo response (writer).
- Consumer parse và sử dụng response (reader).

Response cũ:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND"
}
```

Provider mới bổ sung field:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

Hai chiều:

- **Consumer mới đọc response cũ:** nếu consumer mới coi `expiresAt` là optional hoặc có default, nó vẫn đọc được payload cũ. Đây là backward compatibility theo hướng reader/consumer mới ← writer/provider cũ.
- **Consumer cũ đọc response mới:** nếu consumer cũ bỏ qua unknown field, nó có thể tiếp tục hoạt động. Đây là forward compatibility theo hướng reader/consumer cũ ← writer/provider mới.

### 4.1. Thêm field response thường có thể tương thích xuôi

Nhiều JSON consumers bỏ qua field không biết, nên thêm field response thường ít rủi ro với consumer cũ. Nhưng không được mặc định:

- Một số deserializer bật chế độ fail khi có unknown properties.
- Consumer có thể dùng JSON schema strict.
- Generated client có validation hoặc custom mapper.
- Response được ký/canonicalize và checksum phụ thuộc nội dung.
- Field mới có thể xung đột với tên field đã dùng ở một phiên bản khác.

Phải test bằng **consumer parser/config thực tế**. Ví dụ Jackson có thể được cấu hình khác nhau giữa application và test; đừng dựa vào default của một mapper tự tạo trong unit test.

### 4.2. Consumer mới bắt buộc field mới

Nếu consumer mới gọi `response.expiresAt()` và không xử lý null/absent, provider cũ vẫn trả response cũ sẽ không đáp ứng. Đây là thiếu backward compatibility theo chiều provider cũ → consumer mới.

Có thể dùng:

- Optional field và fallback hợp lý.
- Default rõ ràng, có cùng semantics.
- Provider triển khai trước để trả field mới.
- API version mới nếu không thể có default an toàn.

Không biến field thành optional một cách hình thức nếu nghiệp vụ không thể hoạt động khi thiếu nó.

## 5. Đọc ma trận request và response riêng biệt

Một HTTP interaction có cả request lẫn response. Một thay đổi có thể tương thích ở chiều request nhưng phá chiều response.

| Thay đổi | Request consumer → provider | Response provider → consumer | Rủi ro chính |
|---|---|---|---|
| Thêm optional request field | Provider mới phải chấp nhận body cũ; provider cũ có thể phải bỏ qua field mới | Không liên quan trực tiếp | Strict request validation |
| Thêm optional response field | Không liên quan trực tiếp | Consumer cũ phải chịu unknown field; consumer mới phải chịu response cũ thiếu field | Strict deserialization / null |
| Xóa request field | Provider mới có thể ngừng đọc field cũ; consumer cũ còn gửi | Không liên quan | Consumer cũ và provider mới |
| Xóa response field | Không liên quan | Consumer cũ có thể vẫn cần field | Runtime null/missing |
| Đổi type | Cần cả reader cũ và mới hiểu kiểu mới/cũ | Cần consumer parser hiểu cả hai | Thường breaking |
| Đổi path/method | Provider cũ và mới có route tương ứng | Response chưa được gửi nếu route fail | Routing/404/405 |
| Đổi status code | Request có thể vẫn được nhận | Consumer có thể chỉ xử lý status cũ | Error handling |

Một API có thể được gọi là “backward compatible” theo một chiều response nhưng không tương thích với request cũ. Do đó khi review contract change, tách từng chiều thay vì gắn một nhãn cho cả endpoint.

## 6. Message/event: schema compatibility phụ thuộc ai ghi và ai đọc

Trong event-driven architecture:

- Producer phát event (writer).
- Consumer subscription nhận và deserialize event (reader).

Giả sử event cũ:

```json
{
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "ORD-42",
  "total": 250000
}
```

Producer mới thêm field `currency`:

```json
{
  "eventType": "order.created",
  "schemaVersion": 2,
  "orderId": "ORD-42",
  "total": 250000,
  "currency": "VND"
}
```

Theo quy ước writer/reader:

- **Backward:** consumer mới đọc được event cũ, khi `currency` vắng mặt có default/fallback hợp lệ.
- **Forward:** consumer cũ đọc được event mới, tức bỏ qua field `currency` chưa biết.
- **Full:** cả hai chiều đều chạy.

Một điểm quan trọng: Schema Registry có thể dùng các thuật ngữ backward/forward/full theo khả năng **schema mới đọc dữ liệu được ghi bằng schema cũ** và ngược lại. Cần đọc đúng compatibility mode và format (Avro, Protobuf, JSON Schema), vì các quy tắc cụ thể không giống hệt nhau ở mọi định dạng.

### 6.1. Thêm field trong event

Field mới có thể cần:

- Giá trị mặc định trong schema reader mới.
- Quy tắc consumer cũ bỏ qua unknown field.
- Nullable/optional semantics được định nghĩa.
- Cập nhật event schema version nếu policy yêu cầu.
- Test cả payload cũ và payload mới qua serializer/deserializer production.

Nếu field mới là bắt buộc để hiểu event, consumer cũ bỏ qua nó có thể xử lý sai nghiệp vụ dù deserialize thành công. **Parse được không đồng nghĩa hiểu đúng.**

### 6.2. Event consumer có thể chạy nhiều version đồng thời

Kafka consumer group rolling deployment có thể có instances cũ và mới cùng tồn tại trong một giai đoạn; RabbitMQ cũng có thể có nhiều consumer instances khác version. Producer không nên phát schema mới mà reader cũ không thể xử lý nếu chúng còn nhận message.

Đây là lý do cần kiểm tra **new producer → old consumer** (forward) trong rollout, không chỉ test consumer mới với event mới.

## 7. Các kiểu thay đổi schema và mức rủi ro

| Thay đổi | Backward (reader mới đọc writer cũ) | Forward (reader cũ đọc writer mới) | Ghi chú |
|---|---|---|---|
| Thêm field optional có default | Thường có thể | Thường có thể nếu reader cũ bỏ qua unknown | Phải test parser/config |
| Thêm field required | Reader mới có thể fail với payload cũ thiếu field | Reader cũ có thể bỏ qua field mới | Thường không full |
| Xóa field optional | Reader mới có thể chấp nhận field cũ bị bỏ | Reader cũ có thể cần field từ writer mới | Phụ thuộc consumer |
| Xóa field bắt buộc | Reader mới có thể không cần field cũ | Reader cũ có thể fail vì thiếu field | Rủi ro cao |
| Đổi tên field | Có thể hỗ trợ alias/default | Reader cũ thường không hiểu tên mới | Thường breaking nếu không dual-write |
| Đổi type string ↔ number | Có thể cần coercion | Parser cũ có thể fail | Không dựa vào coercion ngầm |
| Thêm enum value | Reader mới thường hiểu value cũ | Reader cũ có thể reject enum mới | Một lỗi phổ biến |
| Đổi enum value/remove value | Reader mới có thể hỗ trợ alias | Reader cũ có thể fail | Cần migration |
| Đổi đơn vị/ý nghĩa field | Type vẫn đúng nhưng semantics sai | Type vẫn đúng nhưng semantics sai | Breaking ở tầng nghiệp vụ |
| Thay format timestamp/timezone | Parser mới có thể hỗ trợ nhiều format | Parser cũ có thể không parse được | Test timezone và precision |

Bảng là định hướng, không phải quy tắc tự động của mọi schema registry. Một thay đổi được xem là tương thích chỉ khi **reader thực tế và semantics consumer cần** chấp nhận nó.

## 8. Optional, nullable và default không giống nhau

Ba khái niệm này thường bị trộn lẫn:

- **Absent/optional:** field có thể không xuất hiện trong payload.
- **Nullable:** field xuất hiện với giá trị JSON `null` hoặc schema cho phép null.
- **Default:** reader/schema áp dụng một giá trị khi dữ liệu thiếu theo quy tắc đã định.

Ví dụ:

```json
{"quoteId":"Q-100"}
```

khác với:

```json
{"quoteId":"Q-100","expiresAt":null}
```

và khác với:

```json
{"quoteId":"Q-100","expiresAt":"2026-12-12T04:00:00Z"}
```

Nếu consumer mới dùng `expiresAt` để tính thời gian còn lại, cần quyết định:

- Field absent nghĩa là quote không hết hạn hay provider cũ chưa biết field?
- Null nghĩa là không có expiry hay dữ liệu chưa được tính?
- Default được áp dụng ở consumer hay schema decoder?
- Giá trị thời gian phải có offset UTC hay cho phép local time?

Một default sai có thể làm dữ liệu parse thành công nhưng nghiệp vụ sai. Ví dụ gán `expiresAt` mặc định là “một giờ sau hiện tại” có thể biến một quote không hết hạn thành quote tự hết hạn.

### 8.1. Java DTO minh họa

```java
public record QuoteResponse(
    String quoteId,
    BigDecimal amount,
    String currency,
    Instant expiresAt
) {}
```

Nếu provider cũ không gửi `expiresAt`, Jackson có thể tạo giá trị null cho record tùy cấu hình/constructor handling. Consumer phải xử lý null/absent theo semantics đã thống nhất; đừng giả định Java type non-null tự đảm bảo wire field luôn có mặt.

Nếu cần phân biệt absent với explicit null, một DTO đơn giản có thể chưa đủ; phải dùng custom deserializer/JSON tree hoặc wrapper thể hiện presence. Đây là lựa chọn domain-specific.

## 9. Enum và giá trị mới: thay đổi nhỏ nhưng có thể phá consumer

Provider thêm trạng thái:

```json
{"status":"PENDING"}
```

Trong khi consumer cũ chỉ có:

```java
enum QuoteStatus {
    CREATED,
    ACCEPTED,
    EXPIRED
}
```

Nếu consumer dùng `Enum.valueOf` hoặc Jackson strict enum handling, giá trị `PENDING` có thể ném exception. Về cấu trúc JSON, field vẫn là string; nhưng reader cũ không hiểu value mới.

Các cách xử lý:

- Consumer dùng unknown/default enum value khi nghiệp vụ cho phép.
- Thêm enum value và triển khai consumer trước khi provider phát value mới.
- Provider chỉ phát value mới khi biết consumer tương ứng đã hỗ trợ.
- Tách API/event version nếu semantics thay đổi lớn.
- Contract tests phải bao gồm unknown enum behavior nếu consumer cần xử lý nó.

**Không nên** ép mọi unknown enum về `CREATED` hoặc một trạng thái mặc định sai chỉ để parse thành công. Fallback phải an toàn về nghiệp vụ.

## 10. Đổi tên field và chiến lược dual-read/dual-write

Đổi `orderId` thành `id` có vẻ đơn giản trong code:

```json
{"orderId":"ORD-42"}
```

sang:

```json
{"id":"ORD-42"}
```

Nhưng consumer cũ đọc `orderId` có thể fail. Một cách tiến hóa có kiểm soát:

**Giai đoạn 1 — provider dual-write:** trả cả hai field.

```json
{
  "orderId":"ORD-42",
  "id":"ORD-42"
}
```

**Giai đoạn 2 — consumer dual-read:** consumer mới ưu tiên `id` nhưng vẫn đọc `orderId`.

**Giai đoạn 3 — theo dõi adoption:** xác nhận các consumer đã chuyển sang `id`.

**Giai đoạn 4 — bỏ field cũ:** chỉ khi không còn consumer được hỗ trợ cần `orderId`, và contract/deployment evidence chứng minh điều đó.

Với event stream, dual-write có thể làm payload tăng và cần định nghĩa field nào là canonical. Nếu hai field có giá trị mâu thuẫn, consumer không biết tin field nào. Cần provider bảo đảm chúng luôn đồng nhất trong giai đoạn chuyển tiếp và test invariant này.

## 11. Đổi endpoint, header và status code cũng là schema evolution

Tương thích không chỉ nằm trong JSON body.

### 11.1. Đổi HTTP path

Consumer cũ gọi `/v1/quotes`, provider mới chỉ còn `/v2/quotes`. Provider mới không còn route cũ, nên không backward compatible với consumer cũ.

Chiến lược:

1. Thêm route `/v2/quotes` nhưng giữ `/v1/quotes`.
2. Consumer mới chuyển sang V2.
3. Verify consumer versions đang dùng V1/V2.
4. Thu thập usage/deployment evidence.
5. Deprecate rồi mới xóa V1.

### 11.2. Thêm request header

Consumer mới gửi `X-Market: VN`. Provider mới có thể chấp nhận cả request cũ thiếu header bằng default; provider cũ có thể bỏ qua header mới. Nếu header quyết định pricing/tax, bỏ qua nó có thể tạo kết quả sai dù request không lỗi.

### 11.3. Status code và error body

Consumer có thể xử lý `404` nhưng không xử lý `410`; đổi status có thể phá luồng error handling. Tương tự, đổi `code=SKU_NOT_FOUND` thành `ITEM_MISSING` có thể phá switch statement ở consumer dù response vẫn là JSON.

Contract nên mô tả error codes/status mà consumer thật sự phụ thuộc. Thêm error code mới cũng cần xem consumer có xử lý unknown codes an toàn hay không.

## 12. Đánh giá compatibility theo từng chiều trong rolling deployment

Giả sử provider `pricing-service` và consumer `checkout-service` đều triển khai nhiều replicas.

Trong rollout, có thể đồng thời có:

- Provider P1 cũ và P2 mới.
- Consumer C1 cũ và C2 mới.

Nếu load balancer hoặc service discovery cho phép mọi replica giao tiếp với nhau, các cặp sau có thể xuất hiện:

| Consumer | Provider | Có thể xảy ra trong rollout? |
|---|---|---|
| C1 | P1 | Có, baseline |
| C1 | P2 | Có, consumer cũ gọi provider mới |
| C2 | P1 | Có, consumer mới gọi provider cũ |
| C2 | P2 | Có, phiên bản mới đồng bộ |

Muốn rollout an toàn không chỉ cần C2/P2 pass. Cần biết **C1/P2 và C2/P1** có được hỗ trợ hay không, hoặc thiết kế rollout tránh các cặp đó.

```mermaid
flowchart TD
    C1[Consumer C1 cũ] --> P1[Provider P1 cũ]
    C1 --> P2[Provider P2 mới]
    C2[Consumer C2 mới] --> P1
    C2 --> P2
    P1 --> X[Compatibility matrix]
    P2 --> X
```

### 12.1. Expand-contract deployment

Một trình tự phổ biến:

1. **Expand provider:** provider mới chấp nhận request cũ và mới, trả response cũ cùng field mới nếu cần.
2. Deploy provider P2.
3. **Expand consumer:** consumer C2 có thể đọc response cũ và mới; bắt đầu dùng field mới nếu có.
4. Deploy consumer C2.
5. Xác nhận không còn C1/consumer cũ cần behavior cũ.
6. **Contract:** bỏ route/field/logic cũ ở provider release tiếp theo.

Đây là chiến lược an toàn khi có thể duy trì tương thích tạm thời. Không phải mọi thay đổi đều cho phép dual support; khi đó cần version endpoint/topic riêng và rollout có điều phối.

## 13. Pact: kiểm tra các interaction theo nhu cầu consumer

Pact consumer-driven contract tập trung vào **interaction mà consumer thực sự dùng**, không phải toàn bộ schema provider. Consumer test sinh pact; provider verifier lấy pact và kiểm tra response thực.

Ví dụ Pact consumer interaction cho quote:

```java
@Pact(consumer = "checkout-service")
RequestResponsePact createQuote(PactDslWithProvider p) {
    return p
        .given("SKU-42 is available")
        .uponReceiving("checkout requests a quote")
        .path("/v1/quotes")
        .method("POST")
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .integerType("quantity", 2))
        .willRespondWith()
        .status(201)
        .body(new PactDslJsonBody()
            .stringType("quoteId", "Q-100")
            .numberType("amount", 250000)
            .stringValue("currency", "VND"))
        .toPact();
}
```

Đây là mẫu DSL minh họa; matcher overload, imports và Pact specification phải phù hợp Pact JVM version. `integerType` kiểm tra kiểu số, không tự khóa chính xác giá trị. Nếu consumer phụ thuộc `currency=VND` thì exact matcher là hợp lý; nếu nó xử lý nhiều currency thì matcher rộng hơn có thể phù hợp.

### 13.1. Pact phát hiện được gì?

- Provider mới bỏ field consumer cần: provider verification fail.
- Provider đổi type: matcher/type check fail.
- Provider đổi status/path/header: interaction mismatch.
- Consumer mới thêm interaction: provider cần chứng minh đáp ứng interaction đó.

### 13.2. Pact không tự kiểm tra mọi chiều schema

Nếu consumer cũ có thể đọc response mới nhưng pact cũ không có interaction đại diện cho field bổ sung, provider verification có thể không phát hiện consumer cũ bị strict deserializer. Cần **consumer parser compatibility tests** hoặc chạy consumer cũ với payload mới được tạo từ provider mới.

Tương tự, provider mới đọc request cũ có thể cần test trực tiếp với payload cũ, nhất là khi contract mới chỉ mô tả request từ consumer mới.

## 14. Spring Cloud Contract và generated provider tests

Spring Cloud Contract có thể mô tả request/response và sinh provider tests cùng stubs. Ví dụ Groovy DSL:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "Checkout creates a quote"

    request {
        method POST()
        url "/v1/quotes"
        headers {
            contentType(applicationJson())
        }
        body(
            sku: "SKU-42",
            quantity: 2
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            quoteId: "Q-100",
            amount: 250000,
            currency: "VND"
        )
    }
}
```

Contract source có thể nằm ở producer repo; generated provider test thực thi request và xác nhận response. Stub Runner cho consumer test dùng stub được sinh từ cùng contract.

Để kiểm tra backward/forward compatibility, ngoài contract current/current cần chuẩn bị **fixtures hoặc contracts đại diện phiên bản cũ**. SCC generated test từ một contract mới không tự kiểm tra mọi payload cũ/mới theo cả hai chiều nếu không định nghĩa các trường hợp đó.

### 14.1. Consumer contract không thay schema evolution test

Nếu `checkout-service` mới đọc thêm `expiresAt`, một contract mới có thể xác minh provider trả field đó. Nhưng muốn biết checkout mới còn đọc được response cũ không, cần chạy decoder/consumer với payload cũ. Muốn biết checkout cũ đọc được response mới không, cần chạy consumer version cũ hoặc decoder cũ với payload mới.

Đây là các kiểm tra khác nhau, có thể dùng fixture compatibility suite hoặc versioned contract artifacts.

## 15. Test ma trận version bằng payload fixtures

Một bộ fixture hữu ích lưu payload theo schema/version:

```text
src/test/resources/compatibility/
  quote-response-v1.json
  quote-response-v2.json
  quote-request-v1.json
  quote-request-v2.json
```

Consumer mới có thể chạy parser trên payload response v1 để chứng minh backward compatibility. Consumer cũ hoặc parser version cũ có thể chạy payload response v2 để chứng minh forward compatibility.

Ví dụ consumer parser:

```java
class QuoteResponseCompatibilityTest {

    private final ObjectMapper mapper =
        applicationObjectMapper();

    @Test
    void newReaderAcceptsOldResponse() throws Exception {
        QuoteResponseV2 value = mapper.readValue(
            fixture("quote-response-v1.json"),
            QuoteResponseV2.class
        );

        assertEquals("Q-100", value.quoteId());
        assertNull(value.expiresAt());
    }
}
```

`applicationObjectMapper()` và `fixture(...)` là helper của dự án, không phải API framework. Test chỉ đúng nếu mapper/configuration giống consumer production. Nếu null không có nghĩa “không hết hạn”, assertion cần theo domain rule khác.

### 15.1. Test forward với reader cũ

Một cách là giữ DTO/parser của consumer version cũ trong compatibility test module hoặc dùng artifact consumer cũ làm decoder. Test reader cũ với payload do provider mới tạo. Không cần deploy toàn bộ consumer cũ vào môi trường production để kiểm tra, nhưng phải dùng đúng parser/behavior cũ.

### 15.2. Đừng giữ fixture không truy vết

Mỗi fixture cần metadata về:

- Schema/API version đã sinh.
- Producer application version hoặc commit tạo payload.
- Consumer/parser version dùng để đọc.
- Mục tiêu compatibility (backward/forward).
- Các field/semantics quan trọng.

Không chỉnh fixture cũ theo schema mới rồi mất bằng chứng về payload cũ.

## 16. Schema Registry: backward, forward, full và transitive

Trong Kafka ecosystem, schema registry thường hỗ trợ các compatibility modes như:

- **BACKWARD:** schema mới có thể đọc dữ liệu được ghi bằng schema trước đó.
- **FORWARD:** schema trước đó có thể đọc dữ liệu được ghi theo schema mới.
- **FULL:** cả backward và forward.
- **Transitive variants:** so sánh với nhiều/all schema versions trước đó thay vì chỉ phiên bản liền kề, tùy registry và cấu hình.

Đây là mô hình phổ biến nhưng **quy tắc chi tiết phụ thuộc định dạng Avro, Protobuf, JSON Schema và implementation registry**. Ví dụ field default/optional và enum evolution có quy tắc khác nhau giữa các schema formats.

### 16.1. Non-transitive và transitive

Giả sử schema:

- V1: có `orderId` và `total`.
- V2: thêm optional `currency`.
- V3: bỏ `orderId`.

V3 có thể tương thích với V2 theo một phép kiểm tra nhất định nhưng không đọc được payload V1 nếu V1 vẫn còn tồn tại trong topic retention. Chế độ transitive giúp phát hiện việc phá compatibility với schema cũ xa hơn, không chỉ schema liền trước.

Tuy vậy, registry chỉ đánh giá **schema compatibility theo quy tắc đã cấu hình**; nó không chứng minh consumer business logic hiểu đúng đơn vị tiền hoặc quy tắc order state.

## 17. Expand-contract cho database và event/API đồng thời

Một thay đổi có thể đi qua database, provider API và message event. Ví dụ đổi tên `customerId` thành `buyerId`:

1. Database thêm cột mới hoặc mapping mới, vẫn giữ cột cũ.
2. Provider đọc cả hai hoặc đồng bộ hai cột trong giai đoạn chuyển tiếp.
3. Provider response tạm thời trả cả `customerId` và `buyerId`.
4. Consumer mới chuyển sang `buyerId` nhưng vẫn fallback `customerId`.
5. Xác nhận các consumer cũ không còn chạy.
6. Ngừng phát field cũ và sau đó mới drop database column cũ.

Không thực hiện rename trực tiếp rồi triển khai tất cả service cùng lúc nếu hệ thống không hỗ trợ coordinated downtime.

### 17.1. Database migration là một chiều khác

Backward/forward compatibility của API schema không tự bảo đảm database migration an toàn. Một ứng dụng cũ có thể không chạy với schema DB mới nếu migration drop cột nó cần. Cần test:

- App cũ với DB schema mới.
- App mới với DB schema cũ nếu rollout có thể xảy ra.
- Migration expand trước, contract sau.
- Rollback application sau khi schema đã migrate.

Đây là compatibility giữa **application version và persistence schema**, cần được xét riêng.

## 18. Những tình huống dễ gắn nhãn sai

### 18.1. Thêm field response nhưng consumer cũ strict

Provider mới thêm `expiresAt`. Team kết luận “chỉ thêm field nên backward compatible”. Consumer cũ bật strict unknown property và fail parse. Đây là **không tương thích xuôi** theo hướng old reader ← new writer.

Cách xử lý: test consumer cũ với response mới; nếu không thể nới parser, giữ response version cũ hoặc tạo endpoint/version mới.

### 18.2. Consumer mới yêu cầu field nhưng provider cũ chưa trả

Consumer C2 dùng `expiresAt` bắt buộc, provider P1 chỉ trả payload cũ. Đây là **không tương thích ngược** theo hướng new reader ← old writer.

Cách xử lý: provider expand trước hoặc consumer hỗ trợ fallback khi field thiếu.

### 18.3. Thêm enum value

Provider phát `status=PAUSED`; consumer cũ chỉ biết ACTIVE/CLOSED và ném exception. JSON vẫn parse ở tầng string nhưng domain mapping fail. Đây là forward incompatibility.

### 18.4. Đổi type nhưng Jackson coercion che mismatch

Provider đổi `amount` từ number sang string. Một mapper có thể coercion thành BigDecimal, mapper khác strict. Không dựa vào behavior ngầm; giữ contract type rõ và test mapper production.

### 18.5. Contract pass nhưng business meaning đổi

`amount` vẫn là number nhưng chuyển từ đồng sang xu. Pact matcher number vẫn pass; consumer hiển thị sai 100 lần. Đây là semantic breaking change mà structural contract chưa mô tả đủ. Cần quy định unit/currency và tests nghiệp vụ.

### 18.6. Chỉ test current/current

Consumer C2 và provider P2 pass, nhưng C1/P2 fail trong rolling deployment. Cần test cặp chéo hoặc rollout sequence bảo đảm C1 đã ngừng trước khi P2 bỏ behavior cũ.

### 18.7. Không có bằng chứng không có nghĩa là compatible

Chưa chạy C1/P2 không thể kết luận C1/P2 pass. Trong deployment gate, trạng thái này là **unknown/insufficient evidence**; cần test hoặc chứng minh cặp đó không thể cùng tồn tại trong rollout.

## 19. Quy trình review contract change theo chiều

Khi có pull request thay đổi contract, reviewer nên đi qua các câu hỏi:

1. Writer nào tạo payload mới?
2. Reader nào đang chạy có thể nhận payload đó?
3. Reader mới có đọc được payload cũ không?
4. Reader cũ có đọc được payload mới không?
5. Thay đổi nằm ở request, response, message header hay body?
6. Field thêm có optional/default rõ không?
7. Field xóa/đổi tên có consumer nào còn dùng?
8. Enum/type/format/units có thay đổi semantics không?
9. Có version cũ và mới cùng chạy trong rolling deployment không?
10. Có test cho cặp chéo cần hỗ trợ không?
11. Pact/SCC contracts nào cần cập nhật?
12. Có kế hoạch expand-contract và thời điểm bỏ behavior cũ không?

Một bảng quyết định có thể gắn vào PR:

| Chiều | Cặp phiên bản | Evidence | Kết luận |
|---|---|---|---|
| Backward | New reader ← old writer | Fixture/API contract test | PASS/FAIL/UNKNOWN |
| Forward | Old reader ← new writer | Old consumer/parser test | PASS/FAIL/UNKNOWN |
| Current | New reader ← new writer | Current contract verification | PASS/FAIL/UNKNOWN |
| Rollout | C1/P2 và C2/P1 | Version matrix / rollout design | PASS/FAIL/NOT APPLICABLE |

Nếu cặp không thể xuất hiện do rollout có kiểm soát, phải ghi rõ cơ chế bảo đảm điều đó (ví dụ provider deploy trước và consumer traffic chưa bật). Không bỏ cặp chỉ vì “hy vọng deploy nhanh”.

## 20. Bài tập: tiến hóa Quote API qua ba phiên bản

Phiên bản API V1:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "status": "CREATED"
}
```

V2 thêm:

```json
{
  "quoteId": "Q-100",
  "amount": 250000,
  "currency": "VND",
  "status": "CREATED",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

V3 thay `status` thành `state`, bỏ `currency` và chuyển `amount` sang minor units:

```json
{
  "quoteId": "Q-100",
  "amountMinor": 25000000,
  "state": "PENDING",
  "expiresAt": "2026-12-12T04:00:00Z"
}
```

Có ba consumer:

- C1 chỉ đọc `quoteId` và `status`, strict unknown fields.
- C2 đọc `quoteId`, `amount`, `currency` và hỗ trợ unknown fields.
- C3 đọc `expiresAt` bắt buộc và dùng `state`.

### 20.1. Câu hỏi

1. Provider V2 có forward compatible với C1 không?
2. Consumer C2 phiên bản mới có backward compatible với response V1 nếu `expiresAt` được thêm nhưng optional không?
3. C3 có thể dùng provider V1 không?
4. Provider V3 có tương thích với C2 không?
5. Nếu C2 đổi mapper để bỏ qua unknown fields, điều đó giải quyết việc thiếu `currency` ở V3 không?
6. Đổi `amount` sang minor units có thể giữ JSON number mà vẫn breaking vì sao?
7. Có nên triển khai V3 ngay khi C3 đã pass V3 không, nếu C1/C2 vẫn đang chạy?
8. Cần rollout theo trình tự nào để V3 có thể thay V2?
9. Pact interaction của C2 nên khóa những field nào?
10. Cần fixture/versioned parser test nào để chứng minh cả hai chiều?

### 20.2. Hướng giải

| Cặp | Phân loại theo writer/reader | Lý do |
|---|---|---|
| V2 writer → C1 reader | Forward **không tương thích** nếu C1 strict unknown fields | `expiresAt` mới khiến parse fail |
| V1 writer → C2 reader mới | Backward có thể tương thích nếu expiresAt optional và default semantics rõ | C2 vẫn đọc payload cũ |
| V1 writer → C3 reader | Không backward compatible | C3 yêu cầu `expiresAt`/`state` |
| V3 writer → C2 reader | Không tương thích | Thiếu currency, đổi tên status và amount semantics |
| V3 writer → C1 reader | Có thể fail do unknown/removed fields và enum | Cần test parser thực |
| V3 writer → C3 reader | Current-version compatibility cần provider verification | Phải kiểm tra type, units, timestamp và state |

Nới unknown-field handling cho C2 không tự giải quyết field `currency` đã bị xóa. Đổi amount sang minor units là thay đổi semantics dù type vẫn là number. V3 cần migration có giai đoạn: provider có thể tạm trả cả field cũ/mới; consumer nâng cấp parser; theo dõi versions; chỉ bỏ field cũ sau khi các consumer cũ không còn cần.

## 21. Checklist trước khi gọi một contract change là backward/forward compatible

- [ ] Đã xác định writer và reader ở đúng chiều giao tiếp.
- [ ] Đã chỉ rõ version writer và reader đang xét.
- [ ] Backward được hiểu là reader mới đọc dữ liệu writer cũ theo quy ước của bài.
- [ ] Forward được hiểu là reader cũ đọc dữ liệu writer mới theo quy ước của bài.
- [ ] Request và response được phân tích riêng.
- [ ] Message producer và subscriber được phân tích riêng.
- [ ] Đã kiểm tra field optional, required, absent, null và default.
- [ ] Đã kiểm tra unknown fields với deserializer/config production.
- [ ] Đã kiểm tra enum values, type, format, timezone và units.
- [ ] Đã kiểm tra semantics, không chỉ JSON structure.
- [ ] Đã xem các consumer/provider versions cùng tồn tại trong rolling deployment.
- [ ] Có tests cho backward, forward và current-version pairs cần hỗ trợ.
- [ ] Pact consumer tests mô tả dependency thực; provider verification chạy implementation thật trong phạm vi phù hợp.
- [ ] SCC generated provider tests và Stub Runner artifacts dùng cùng contract source/version rõ ràng.
- [ ] Schema Registry compatibility mode được cấu hình theo format và yêu cầu thực tế.
- [ ] Có fixture payload cũ/mới để test parser và decoder.
- [ ] Có expand-contract plan cho field/route/schema cần chuyển đổi.
- [ ] Không xóa field/route cũ trước khi hết consumer versions cần hỗ trợ.
- [ ] Verification PASS được phân biệt với FAIL và UNKNOWN.
- [ ] Không dùng một consumer PASS để suy ra mọi consumer đều tương thích.
- [ ] Có deployment/version evidence cho các cặp thực sự có thể cùng chạy.
- [ ] Nếu cặp version không thể xuất hiện, rollout controls được ghi rõ.
- [ ] Có plan rollback và migration compatibility cho database khi liên quan.

**Tương thích ngược và tương thích xuôi không phải nhãn chung cho một API.** Chúng mô tả hai chiều khác nhau giữa writer và reader: reader mới có đọc được dữ liệu cũ không, và reader cũ có đọc được dữ liệu mới không. HTTP request, HTTP response và event message có writer/reader khác nhau, nên phải phân tích riêng từng đường. Khi kết hợp Pact/Spring Cloud Contract với versioned fixtures, compatibility matrix và chiến lược expand-contract, nhóm có thể phát hành thay đổi từng bước mà vẫn giữ những consumer cũ và mới hoạt động đúng trong giai đoạn chuyển tiếp.
