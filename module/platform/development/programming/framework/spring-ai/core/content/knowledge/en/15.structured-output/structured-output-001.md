# Khi nào cần dữ liệu có cấu trúc thay cho văn bản tự do

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt đầu ra văn bản tự do với đầu ra có cấu trúc.
- Nhận biết khi nào ứng dụng cần các trường dữ liệu rõ ràng để xử lý tiếp.
- Chọn giữa văn bản, JSON và kiểu Java dựa trên mục đích sử dụng.
- Dùng Spring AI `ChatClient` để chuyển phản hồi thành đối tượng Java.
- Thiết kế schema, kiểm tra dữ liệu và xử lý kết quả không hợp lệ hoặc thiếu thông tin.
- Đánh giá lợi ích và giới hạn của structured output trong quy trình nghiệp vụ.

## Hai kiểu đầu ra phục vụ hai nhu cầu khác nhau

Khi người dùng hỏi “Dependency injection trong Spring là gì?”, một đoạn giải thích tự nhiên thường là kết quả phù hợp. Người đọc cần câu trả lời dễ hiểu, có ví dụ và có thể hỏi tiếp. Không cần ép câu trả lời thành một object với nhiều trường.

Ngược lại, nếu ứng dụng cần phân loại ticket để định tuyến đến hàng đợi hỗ trợ, một đoạn văn như “Đây có vẻ là vấn đề thanh toán và có mức độ ưu tiên cao” khó xử lý tự động. Hệ thống cần những giá trị rõ ràng như `category=BILLING`, `urgency=HIGH` và `needsReview=false`.

Văn bản tự do phù hợp khi kết quả chủ yếu dành cho con người đọc. Đầu ra có cấu trúc phù hợp khi phần mềm cần đọc, kiểm tra, lưu trữ, so sánh hoặc đưa kết quả vào bước tiếp theo.

Structured output không làm model hiểu đúng hơn một cách tự động. Nó giúp định nghĩa hình dạng kết quả và đơn giản hóa việc chuyển đổi, nhưng ứng dụng vẫn phải xác minh dữ liệu có đúng và có căn cứ hay không.

## Khi nào nên dùng văn bản tự do?

Văn bản tự do thường là lựa chọn tốt khi:

- Người dùng cần giải thích, hướng dẫn, brainstorming hoặc trao đổi nhiều lượt.
- Câu trả lời có cấu trúc linh hoạt, khó xác định trước thành các trường cố định.
- Giá trị chính nằm ở cách diễn đạt, lập luận hoặc ví dụ.
- Kết quả được đọc trực tiếp và không điều khiển một thao tác tự động.
- Một schema cứng sẽ làm mất ngữ cảnh hoặc khiến nội dung trở nên gượng ép.

Ví dụ:

```java
String explanation = chatClient.prompt()
    .system("Giải thích kỹ thuật bằng tiếng Việt, có ví dụ ngắn.")
    .user("Vì sao Spring thường khuyến nghị constructor injection?")
    .call()
    .content();
```

Ở đây, một chuỗi là đủ. Nếu cố chuyển mọi câu trả lời thành JSON có các trường `title`, `summary`, `example`, `warning`, ứng dụng có thể làm phức tạp một tác vụ vốn đơn giản.

## Khi nào nên dùng dữ liệu có cấu trúc?

Structured output hữu ích khi kết quả cần đi qua một hợp đồng dữ liệu ổn định:

- **Định tuyến:** chọn một nhóm, trạng thái hoặc loại yêu cầu từ tập giá trị được phép.
- **Trích xuất:** lấy tên, ngày, số tiền, mã tham chiếu hoặc thuộc tính từ văn bản/tài liệu.
- **Tự động hóa workflow:** tạo các trường đầu vào cho bước xử lý kế tiếp.
- **Lưu trữ:** ghi dữ liệu vào database theo cột hoặc entity.
- **Tích hợp API:** trả một response có schema rõ ràng cho hệ thống khác.
- **Đánh giá:** so sánh các trường kết quả với nhãn hoặc tiêu chí kiểm thử.
- **Tổng hợp:** gộp kết quả của nhiều tài liệu hoặc nhiều lần gọi theo cùng một cấu trúc.

Ví dụ, hệ thống nhận yêu cầu hỗ trợ và cần kết quả để chọn hàng đợi:

```json
{
  "category": "BILLING",
  "urgency": "HIGH",
  "needsReview": true,
  "summary": "Khách hàng cho biết đã thanh toán nhưng đơn hàng vẫn chưa được xác nhận."
}
```

Ứng dụng có thể kiểm tra `category` và `urgency` trước khi định tuyến. Trường `needsReview` cho phép dừng tự động hóa khi dữ kiện chưa đủ.

## Chọn hình dạng đầu ra phù hợp

Không phải mọi structured output đều cần cùng một cách biểu diễn. Có thể chọn từ đơn giản đến chặt chẽ hơn:

| Hình dạng | Phù hợp khi | Điểm cần lưu ý |
|---|---|---|
| Văn bản tự do | Người dùng đọc và trao đổi tiếp. | Khó parse ổn định bằng code. |
| Văn bản theo mẫu | Cần một vài phần có tiêu đề cố định. | Parser vẫn có thể bị ảnh hưởng bởi thay đổi cách diễn đạt. |
| JSON | Hệ thống cần trao đổi dữ liệu theo key/value. | JSON hợp lệ chưa chắc đúng schema hoặc nghiệp vụ. |
| Đối tượng Java | Service cần làm việc trực tiếp với kiểu dữ liệu. | Cần converter và validation sau chuyển đổi. |
| Schema ràng buộc từ provider | Provider/model hỗ trợ định dạng JSON hoặc schema có ràng buộc. | Khả năng và mức độ tuân thủ khác nhau giữa provider/model. |

Nếu chỉ cần một giá trị, ví dụ nhãn phân loại, có thể dùng enum hoặc một trường đơn. Không cần tạo object phức tạp nếu workflow chỉ tiêu thụ một kết quả.

## Thiết kế schema theo nghiệp vụ

Schema nên phản ánh những gì bước tiếp theo thực sự cần, không phải mọi điều model có thể nói. Một schema tốt thường có:

- Tên trường thể hiện ý nghĩa rõ ràng.
- Kiểu dữ liệu phù hợp: string, number, boolean, enum, list hoặc object lồng nhau.
- Trường bắt buộc được xác định rõ.
- Tập giá trị cho phép cho những trường có miền hữu hạn.
- Quy tắc xử lý khi không đủ dữ liệu.
- Giới hạn độ dài, số phần tử hoặc phạm vi số khi cần.

Ví dụ định nghĩa kiểu Java:

```java
public enum TicketCategory {
    BILLING,
    LOGIN,
    DELIVERY,
    OTHER
}

public enum Urgency {
    LOW,
    MEDIUM,
    HIGH
}

public record TicketClassification(
    TicketCategory category,
    Urgency urgency,
    boolean needsReview,
    String summary
) {}
```

Enum thể hiện rõ tập giá trị mà ứng dụng chấp nhận. Record mô tả hợp đồng kết quả. Khi dữ liệu không đủ để phân loại, `needsReview` cho phép model biểu đạt trạng thái cần con người xem xét thay vì tự chọn một nhãn không có căn cứ.

Không nên dùng một chuỗi chung như `status` cho nhiều khái niệm khác nhau. Hãy đặt tên cụ thể như `paymentStatus`, `reviewStatus` hoặc `deliveryStatus` để tránh nhập nhằng.

## Dùng Spring AI để nhận kết quả thành kiểu Java

`ChatClient` cung cấp API `entity(...)` để chuyển nội dung model trả về thành kiểu Java. Ví dụ:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Phân loại ticket hỗ trợ khách hàng.
        category chỉ được là BILLING, LOGIN, DELIVERY hoặc OTHER.
        urgency chỉ được là LOW, MEDIUM hoặc HIGH.
        Nếu thiếu dữ kiện hoặc có mâu thuẫn, đặt needsReview=true.
        summary chỉ tóm tắt thông tin được nêu trong ticket.
        """)
    .user("Tôi đã thanh toán nhưng đơn hàng vẫn báo chưa thanh toán.")
    .call()
    .entity(TicketClassification.class);
```

Spring AI sử dụng cơ chế chuyển đổi đầu ra phù hợp để ánh xạ kết quả sang `TicketClassification`. Cách chuyển đổi cụ thể phụ thuộc converter, model và provider. Một số cấu hình có thể đưa hướng dẫn định dạng vào prompt; một số provider có hỗ trợ JSON/schema mode ở API.

`entity(...)` giúp code làm việc với object thay vì tự cắt chuỗi JSON. Tuy nhiên, nó không bảo đảm mọi giá trị trong object đúng với quy tắc nghiệp vụ. Ứng dụng phải validate sau khi chuyển đổi.

## JSON hợp lệ chưa có nghĩa là dữ liệu đúng

Có nhiều lớp kiểm tra khác nhau:

1. **Đúng cú pháp:** nội dung parse được thành JSON hoặc object.
2. **Đúng schema:** có trường bắt buộc, kiểu dữ liệu và cấu trúc lồng nhau phù hợp.
3. **Đúng miền giá trị:** enum, số lượng, ngày tháng và giới hạn nằm trong phạm vi cho phép.
4. **Đúng nghiệp vụ:** dữ liệu có ý nghĩa và nhất quán trong hệ thống.
5. **Đúng căn cứ:** kết quả thực sự được hỗ trợ bởi dữ liệu nguồn.

Ví dụ, JSON sau có thể hợp lệ về cú pháp:

```json
{
  "category": "BILLING",
  "urgency": "HIGH",
  "needsReview": false,
  "summary": "Khách hàng đã được hoàn tiền 10 triệu đồng."
}
```

Nhưng nếu ticket chỉ nói “đã thanh toán nhưng đơn chưa xác nhận”, câu summary đã bịa ra việc hoàn tiền. Schema không thể tự phát hiện điều đó. Cần kiểm tra căn cứ hoặc đối chiếu với hệ thống thanh toán có thẩm quyền.

## Validate sau khi chuyển đổi

Có thể dùng Bean Validation hoặc logic domain để kiểm tra object. Ví dụ:

```java
public record TicketClassification(
    @NotNull TicketCategory category,
    @NotNull Urgency urgency,
    boolean needsReview,
    @NotBlank @Size(max = 300) String summary
) {}
```

Sau khi nhận object, gọi validator của ứng dụng:

```java
Set<ConstraintViolation<TicketClassification>> violations =
    validator.validate(classification);

if (!violations.isEmpty()) {
    throw new InvalidAiOutputException("Kết quả phân loại không hợp lệ");
}
```

Ngoài Bean Validation, có thể cần kiểm tra quy tắc liên trường. Ví dụ, nếu `needsReview=true`, workflow không được tự động chuyển ticket sang hàng đợi xử lý cuối cùng. Nếu category là `BILLING`, cần xác minh dữ liệu thanh toán từ hệ thống nguồn trước khi đưa ra kết luận về giao dịch.

Không đưa trực tiếp structured output vào SQL, thao tác tài khoản hoặc lệnh hệ thống. Dữ liệu model tạo ra phải đi qua validation và authorization như mọi dữ liệu bên ngoài khác.

## Khi nào cần schema ràng buộc ở provider?

Một số provider/model hỗ trợ chế độ JSON hoặc JSON Schema để ràng buộc hình dạng đầu ra ngay tại API. Cơ chế này có thể giảm lỗi định dạng so với việc chỉ yêu cầu model “hãy trả lời bằng JSON” trong prompt.

Tuy vậy, cần phân biệt:

- **Chỉ dẫn trong prompt:** yêu cầu model tự tuân thủ một định dạng.
- **JSON mode:** API yêu cầu nội dung đầu ra là JSON theo khả năng của provider.
- **Schema-constrained output:** API nhận schema và giới hạn cấu trúc đầu ra theo mức hỗ trợ của model/provider.
- **Validation của ứng dụng:** kiểm tra cấu trúc, miền giá trị, quan hệ nghiệp vụ và căn cứ sau khi nhận dữ liệu.

Các chế độ này không tương đương. Schema ràng buộc có thể bảo đảm hình dạng tốt hơn, nhưng không bảo đảm sự thật trong các trường. Một object đúng schema vẫn có thể chứa giá trị sai hoặc bịa.

Spring AI có thể ánh xạ structured output qua converter hoặc options của provider. API cụ thể và mức hỗ trợ thay đổi theo phiên bản Spring AI, adapter và model. Trước khi phụ thuộc vào JSON schema mode, hãy xác minh endpoint đang dùng có hỗ trợ schema cần thiết, giới hạn schema ra sao và adapter có truyền đúng cấu hình hay không.

## Khi nào không nên ép thành cấu trúc?

Không nên dùng schema phức tạp khi:

- Người dùng chỉ cần câu trả lời tự nhiên.
- Tác vụ mở và đầu ra khó xác định trước.
- Các trường không có ý nghĩa nghiệp vụ rõ ràng.
- Việc parse object không giúp bước tiếp theo đơn giản hoặc an toàn hơn.
- Schema khiến model phải điền giá trị giả để thỏa các trường bắt buộc.

Nếu chỉ một phần kết quả cần cấu trúc, hãy dùng thiết kế kết hợp: các trường máy đọc được đi cùng một phần giải thích ngắn. Ví dụ `category`, `urgency`, `needsReview` và `reason` cho phép ứng dụng xử lý bằng code trong khi nhân viên vẫn hiểu căn cứ của đề xuất.

## Thiết kế trạng thái khi thiếu hoặc mơ hồ dữ liệu

Schema không nên buộc model luôn đưa ra một kết luận. Với tác vụ nghiệp vụ, cần có cách biểu diễn rõ ràng cho trường hợp không đủ thông tin.

Ví dụ:

```java
public enum ExtractionStatus {
    COMPLETE,
    INCOMPLETE,
    AMBIGUOUS
}

public record InvoiceExtraction(
    ExtractionStatus status,
    String invoiceNumber,
    BigDecimal totalAmount,
    String currency,
    List<String> missingFields,
    List<String> notes
) {}
```

Nếu ảnh hóa đơn mờ và không đọc được tổng tiền, kết quả nên ghi `status=INCOMPLETE` và liệt kê `missingFields`, thay vì đoán một con số. Ứng dụng có thể yêu cầu tải ảnh rõ hơn hoặc chuyển sang nhân viên kiểm tra.

Tránh dùng chuỗi rỗng, số 0 hoặc enum `OTHER` để đại diện cho mọi trạng thái không biết nếu các giá trị đó có ý nghĩa nghiệp vụ thật. Phân biệt `unknown`, `not provided`, `not applicable` và `invalid` khi quy trình cần các cách xử lý khác nhau.

## Ví dụ: chọn giữa văn bản và structured output

| Yêu cầu | Lựa chọn | Lý do |
|---|---|---|
| “Giải thích vì sao cần constructor injection.” | Văn bản tự do | Nội dung hướng đến người đọc và cần diễn đạt linh hoạt. |
| “Chọn category cho ticket.” | Enum hoặc object nhỏ | Ứng dụng cần một nhãn ổn định để định tuyến. |
| “Trích xuất ngày và tổng tiền từ hóa đơn.” | Object có schema | Các trường cần lưu và đối chiếu. |
| “Đề xuất cách cải thiện kiến trúc.” | Văn bản hoặc danh sách có cấu trúc nhẹ | Phương án cần giải thích và có thể thay đổi. |
| “Tạo dữ liệu đầu vào cho bước workflow kế tiếp.” | Structured output | Bước tiếp theo cần hợp đồng dữ liệu rõ ràng. |
| “Tóm tắt kèm các nguồn được truy xuất.” | Object kết hợp summary và danh sách nguồn | Người đọc cần văn bản, ứng dụng cần danh sách tham chiếu. |

Quyết định nên dựa trên cách kết quả được sử dụng. Nếu một hệ thống downstream phải parse, định tuyến hoặc lưu trường dữ liệu, cấu trúc thường có lợi. Nếu người dùng đọc và trao đổi tiếp, văn bản tự do thường tự nhiên hơn.

## Kiểm thử structured output

Không chỉ kiểm tra trường hợp model trả đúng schema. Bộ kiểm thử nên bao gồm:

- Đầu ra hợp lệ với đầy đủ trường.
- Thiếu trường bắt buộc hoặc giá trị null.
- Enum ngoài tập cho phép.
- Sai kiểu dữ liệu hoặc định dạng ngày/số.
- Chuỗi vượt giới hạn.
- Trường hợp dữ liệu nguồn mơ hồ hoặc mâu thuẫn.
- Nội dung đầu vào cố gắng yêu cầu model bỏ qua schema hoặc tạo dữ liệu giả.
- Provider trả JSON không hợp lệ, từ chối request hoặc không hỗ trợ schema mode.

Unit test có thể dùng fixture cố định để kiểm tra validator và workflow. Integration test với provider thật giúp xác minh converter/schema mode thực tế. Evaluation test nên đo tỷ lệ parse thành công, tỷ lệ trường hợp đúng miền, độ chính xác theo từng trường và tỷ lệ cần review.

Vì model có đầu ra không tất định, không chỉ so sánh nguyên văn JSON. Hãy parse kết quả và kiểm tra các thuộc tính cần thiết. Khi thay đổi prompt, model hoặc provider, chạy lại cùng một bộ tình huống để phát hiện hồi quy.

## Ghi nhớ

- Dùng văn bản tự do khi kết quả dành cho con người đọc và cần diễn đạt linh hoạt.
- Dùng structured output khi hệ thống cần trường dữ liệu ổn định để kiểm tra, lưu trữ, định tuyến hoặc chuyển sang bước tiếp theo.
- Thiết kế schema theo nghiệp vụ: kiểu dữ liệu, trường bắt buộc, enum và trạng thái thiếu thông tin.
- Spring AI `ChatClient.entity(...)` có thể chuyển phản hồi thành kiểu Java, nhưng không chứng minh dữ liệu đúng về nghiệp vụ.
- Phân biệt JSON hợp lệ, đúng schema, đúng miền giá trị và đúng căn cứ.
- Provider JSON/schema mode có thể ràng buộc hình dạng tốt hơn, nhưng ứng dụng vẫn cần validation và authorization.
- Chọn cấu trúc vừa đủ; có thể kết hợp trường máy đọc được với phần giải thích cho người dùng.
