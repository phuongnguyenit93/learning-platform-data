# Xác định tác vụ, đối tượng sử dụng và tiêu chí đầu ra

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Mô tả một tác vụ AI bằng mục tiêu, đầu vào, phạm vi và giới hạn rõ ràng.
- Xác định đối tượng sử dụng cùng kiến thức nền, ngôn ngữ và nhu cầu của họ.
- Chuyển yêu cầu chung chung thành tiêu chí đầu ra có thể kiểm tra.
- Tổ chức các thành phần đó thành system message, user message và prompt template trong Spring AI.
- Đánh giá prompt bằng các trường hợp đại diện và điều chỉnh khi kết quả không đáp ứng yêu cầu.

## Vì sao cần thiết kế chỉ dẫn trước khi gọi model?

Một yêu cầu như “Hãy phân tích ticket này” chưa cho model biết cần phân tích điều gì, ai sẽ dùng kết quả, phạm vi nào được phép kết luận và kết quả cần có hình dạng ra sao. Model có thể viết một đoạn văn dài, trong khi ứng dụng chỉ cần nhãn phân loại và một lý do ngắn. Một người mới học Java có thể cần giải thích từng bước, còn kỹ sư giàu kinh nghiệm có thể chỉ cần các điểm kỹ thuật quan trọng.

Thiết kế chỉ dẫn bắt đầu bằng việc xác định ba điều: **tác vụ cần hoàn thành**, **đối tượng sẽ sử dụng kết quả** và **tiêu chí để biết đầu ra đạt yêu cầu**. Ba yếu tố này giúp prompt tập trung vào mục tiêu, giảm cách diễn giải mơ hồ và tạo cơ sở kiểm thử hành vi của model.

Trong Spring AI, chỉ dẫn có thể được đặt trong system message, còn dữ liệu cụ thể của từng request thường được truyền qua user message hoặc prompt template. `ChatClient` và `PromptTemplate` giúp tổ chức cách gửi những chỉ dẫn đó; chất lượng yêu cầu vẫn do người thiết kế xác định.

## Xác định tác vụ: model phải làm việc gì?

Một tác vụ tốt nên mô tả hành động cụ thể bằng động từ có thể quan sát được, chẳng hạn:

- Phân loại một yêu cầu vào một trong các nhóm được cung cấp.
- Tóm tắt tài liệu thành các ý chính.
- Trích xuất tên, ngày tháng và mã tham chiếu từ nội dung.
- Giải thích một khái niệm cho người mới học.
- Soạn bản nháp phản hồi dựa trên chính sách đã cung cấp.
- So sánh hai phương án theo các tiêu chí xác định.

Tránh chỉ dùng các động từ rộng như “xử lý”, “phân tích” hoặc “làm tốt hơn” mà không nói rõ kết quả cần tạo ra. Nếu tác vụ có nhiều bước, hãy xác định thứ tự và kết quả trung gian cần thiết.

### Nêu mục tiêu và đầu vào

Với mỗi tác vụ, hãy xác định:

| Thành phần | Câu hỏi cần trả lời | Ví dụ: phân loại ticket |
|---|---|---|
| Mục tiêu | Model cần tạo ra kết quả gì? | Gán một nhóm hỗ trợ cho ticket. |
| Đầu vào | Model nhận dữ liệu nào? | Nội dung ticket và danh sách nhóm hợp lệ. |
| Phạm vi | Model được phép kết luận dựa trên nguồn nào? | Chỉ dựa trên nội dung ticket đã cung cấp. |
| Giới hạn | Model không được làm gì? | Không tự tạo nhóm mới hoặc suy đoán thông tin khách hàng. |
| Kết quả tiếp theo | Ứng dụng sẽ dùng đầu ra ra sao? | Đưa ticket vào hàng đợi để nhân viên xem xét. |

Đầu vào nên có ranh giới rõ ràng. Nếu model cần sử dụng một chính sách, tài liệu hoặc danh sách giá trị, hãy cung cấp đúng phiên bản mà ứng dụng đã chọn. Không yêu cầu model tự đoán dữ liệu nghiệp vụ mà server có thể truy xuất và xác minh.

### Giới hạn phạm vi và quyền hạn

Prompt cần nêu rõ model chỉ tạo đề xuất hay được phép thực hiện một thao tác thông qua tool. Ví dụ, “đề xuất nhóm xử lý” khác với “chuyển ticket sang nhóm xử lý”. Trong trường hợp thứ hai, ứng dụng cần kiểm tra quyền, xác minh dữ liệu và thực thi thao tác ở backend.

Chỉ dẫn ngôn ngữ tự nhiên không cấp quyền cho model. Các giới hạn quan trọng như quyền truy cập, danh sách tool được phép, quota và điều kiện phê duyệt phải được thực thi trong code ứng dụng.

## Xác định đối tượng sử dụng

Đầu ra chỉ hữu ích khi phù hợp với người đọc. Cùng một chủ đề có thể cần nhiều cách giải thích khác nhau tùy kiến thức nền và mục đích sử dụng.

Hãy xác định ít nhất các yếu tố sau:

| Yếu tố | Ví dụ lựa chọn | Ảnh hưởng đến đầu ra |
|---|---|---|
| Vai trò | Người học, nhân viên hỗ trợ, quản lý, kỹ sư | Quyết định thuật ngữ và góc nhìn cần dùng. |
| Kiến thức nền | Mới bắt đầu, trung cấp, chuyên sâu | Quyết định mức giải thích và lượng kiến thức giả định. |
| Mục đích | Học tập, ra quyết định, xử lý công việc, tra cứu | Quyết định thông tin nào cần ưu tiên. |
| Ngôn ngữ | Tiếng Việt, tiếng Anh hoặc song ngữ | Quyết định ngôn ngữ và cách dùng thuật ngữ. |
| Mức chi tiết | Tóm tắt, hướng dẫn từng bước, phân tích chuyên sâu | Quyết định độ dài và cấu trúc. |

Không cần đưa mọi thuộc tính vào prompt cho mọi tác vụ. Chỉ chọn yếu tố làm thay đổi đáng kể cách trình bày hoặc nội dung cần cung cấp.

### Ví dụ cùng tác vụ cho hai đối tượng

Yêu cầu nền: giải thích dependency injection trong Spring.

Với người mới học:

```text
Đối tượng: Người mới học Java và Spring.
Kiến thức nền: Biết class, object và constructor; chưa quen IoC.
Yêu cầu: Giải thích bằng ngôn ngữ đơn giản, giới thiệu thuật ngữ trước,
đưa ra ví dụ Java ngắn và mô tả cách Spring cung cấp dependency.
```

Với kỹ sư Spring có kinh nghiệm:

```text
Đối tượng: Kỹ sư Java đã dùng Spring Boot trong dự án thực tế.
Kiến thức nền: Đã biết IoC container, bean lifecycle và constructor injection.
Yêu cầu: Tập trung vào trade-off giữa constructor, setter và field injection,
khả năng kiểm thử và các lỗi thiết kế thường gặp.
```

Hai prompt cùng yêu cầu giải thích một khái niệm, nhưng độ sâu, thuật ngữ và ví dụ khác nhau vì người đọc có nhu cầu khác nhau.

## Xác định tiêu chí đầu ra

Tiêu chí đầu ra mô tả thế nào là kết quả đạt yêu cầu. Một tiêu chí hữu ích phải đủ cụ thể để người review hoặc chương trình có thể kiểm tra.

Ví dụ tiêu chí cho tác vụ tóm tắt ticket:

- Giữ lại vấn đề chính mà khách hàng mô tả.
- Không thêm nguyên nhân chưa có bằng chứng trong ticket.
- Có trường `summary`, `category` và `urgency`.
- `category` phải thuộc danh sách `BILLING`, `LOGIN` hoặc `DELIVERY`.
- `urgency` phải thuộc `LOW`, `MEDIUM` hoặc `HIGH`.
- `summary` không vượt quá 60 từ.
- Nếu thiếu thông tin để phân loại, đặt trạng thái cần xem xét thay vì tự suy đoán.

Tiêu chí càng rõ thì càng dễ đánh giá. Các câu như “trả lời hay”, “đầy đủ”, “ngắn gọn” cần được chuyển thành chỉ báo cụ thể: giới hạn số từ, số mục, trường bắt buộc, tập giá trị cho phép hoặc dữ kiện phải giữ lại.

### Chọn dạng đầu ra

Đầu ra nên phù hợp với thành phần tiếp nhận:

| Nơi sử dụng | Dạng đầu ra phù hợp |
|---|---|
| Hiển thị trực tiếp cho người dùng | Văn bản có tiêu đề, đoạn ngắn hoặc danh sách. |
| Chuyển vào workflow | JSON hoặc đối tượng có trường rõ ràng. |
| Tạo báo cáo | Các phần có cấu trúc, bảng hoặc mục kết luận. |
| Phân loại và định tuyến | Một nhãn trong tập giá trị cho phép, kèm lý do ngắn. |
| Trả lời có căn cứ | Câu trả lời kèm nguồn hoặc đoạn tham chiếu đã truy xuất. |

Nếu đầu ra được xử lý bằng code, hãy ưu tiên cấu trúc có schema và validation thay vì phân tích một đoạn văn tự do. Structured output có thể giúp chuyển kết quả thành kiểu Java, nhưng ứng dụng vẫn phải kiểm tra giá trị và quy tắc nghiệp vụ.

## Mẫu thiết kế chỉ dẫn

Một mẫu thực hành có thể gồm các phần sau:

1. **Vai trò:** model đang hỗ trợ loại công việc nào?
2. **Tác vụ:** cần thực hiện hành động cụ thể nào?
3. **Đối tượng:** ai sẽ sử dụng kết quả và có kiến thức nền gì?
4. **Ngữ cảnh và nguồn:** dữ liệu nào được phép dùng?
5. **Ràng buộc:** điều gì phải làm hoặc không được làm?
6. **Định dạng:** đầu ra cần có cấu trúc gì?
7. **Tiêu chí đạt:** những điều kiện nào phải đúng?
8. **Xử lý thiếu thông tin:** cần hỏi lại, đánh dấu chưa đủ dữ liệu hay trả về trạng thái khác?

Không phải prompt nào cũng cần tám phần riêng biệt. Với tác vụ đơn giản, có thể gộp chúng thành vài câu. Với tác vụ có ảnh hưởng đến workflow hoặc dữ liệu, nên ghi rõ từng phần để dễ review.

## Ví dụ: thiết kế prompt phân loại ticket

Yêu cầu ban đầu còn mơ hồ:

```text
Hãy đọc ticket và phân loại nó.
```

Prompt được thiết kế rõ hơn:

```text
Vai trò: Bạn là trợ lý phân loại yêu cầu hỗ trợ khách hàng.

Tác vụ: Chọn đúng một category và một mức urgency cho ticket.

Đối tượng sử dụng: Nhân viên điều phối hàng đợi hỗ trợ.

Nguồn dữ liệu: Chỉ sử dụng nội dung ticket và danh sách category được cung cấp.

Ràng buộc:
- Không tạo category ngoài danh sách.
- Không suy đoán dữ kiện không có trong ticket.
- Nếu chưa đủ thông tin, đặt needsReview=true.

Đầu ra:
- category: một trong BILLING, LOGIN, DELIVERY, OTHER.
- urgency: một trong LOW, MEDIUM, HIGH.
- needsReview: boolean.
- reason: tối đa 30 từ, nêu căn cứ từ ticket.
```

User message có thể chứa dữ liệu thực tế:

```text
Ticket:
“Tôi đã thanh toán nhưng đơn hàng vẫn báo chưa thanh toán.”
```

Tiêu chí đánh giá:

- `category` thuộc tập giá trị cho phép.
- `urgency` thuộc tập giá trị cho phép.
- `needsReview` là boolean hợp lệ.
- `reason` nêu được dấu hiệu trong ticket, không khẳng định trạng thái giao dịch nếu chưa truy vấn hệ thống.
- Không có trường hoặc nội dung ngoài hợp đồng đầu ra nếu ứng dụng yêu cầu schema nghiêm ngặt.

Prompt được thiết kế để phân loại thông tin có sẵn. Nếu cần xác minh thanh toán thực tế, ứng dụng phải truy vấn hệ thống thanh toán bằng một service được cấp quyền.

## Đưa thiết kế vào Spring AI

Nên giữ chỉ dẫn ổn định trong system message và đưa dữ liệu riêng của request vào user message. Ví dụ dùng `ChatClient`:

```java
String promptText = """
    Ticket:
    {ticketText}

    Danh sách category hợp lệ:
    {categories}
    """;

String result = chatClient.prompt()
    .system("""
        Bạn là trợ lý phân loại yêu cầu hỗ trợ.
        Chọn đúng một category trong danh sách được cung cấp.
        Không suy đoán dữ kiện ngoài ticket.
        Nếu chưa đủ thông tin, hãy đánh dấu cần xem xét.
        Trả lời theo cấu trúc đã thống nhất.
        """)
    .user(user -> user
        .text(promptText)
        .param("ticketText", ticketText)
        .param("categories", String.join(", ", allowedCategories)))
    .call()
    .content();
```

Trong ví dụ, `allowedCategories` phải được tạo từ cấu hình hoặc nghiệp vụ phía server. Không lấy tập category tùy ý từ client rồi dùng như danh sách được phép. Nếu ứng dụng cần parse kết quả, hãy dùng API structured output phù hợp và validate các trường sau khi chuyển đổi.

Có thể dùng `PromptTemplate` nếu muốn quản lý mẫu độc lập:

```java
PromptTemplate template = new PromptTemplate("""
    Bạn là trợ lý phân loại ticket.
    Chọn một category trong {categories}.
    Không suy đoán dữ kiện ngoài nội dung sau:
    {ticketText}
    Nếu thiếu thông tin, ghi rõ cần xem xét.
    """);

Prompt prompt = template.create(Map.of(
    "categories", String.join(", ", allowedCategories),
    "ticketText", ticketText
));

ChatResponse response = chatModel.call(prompt);
```

Ví dụ này minh họa việc chuyển các quyết định thiết kế thành biến template. Cần bổ sung import và kiểu dữ liệu của ứng dụng, đồng thời kiểm tra API `PromptTemplate` theo phiên bản Spring AI đang sử dụng.

## Đưa tiêu chí đầu ra thành kiểu Java

Khi kết quả cần đi vào workflow, có thể định nghĩa record mô tả hợp đồng:

```java
public record TicketClassification(
    String category,
    String urgency,
    boolean needsReview,
    String reason
) {}
```

Với `ChatClient`, Spring AI hỗ trợ chuyển đầu ra sang kiểu Java bằng API entity ở các phiên bản tương ứng:

```java
TicketClassification classification = chatClient.prompt()
    .system("""
        Phân loại ticket theo các trường category, urgency, needsReview và reason.
        Chỉ dùng category BILLING, LOGIN, DELIVERY hoặc OTHER.
        Chỉ dùng urgency LOW, MEDIUM hoặc HIGH.
        Nếu thiếu dữ kiện, đặt needsReview=true.
        """)
    .user("Tôi đã thanh toán nhưng đơn hàng vẫn báo chưa thanh toán.")
    .call()
    .entity(TicketClassification.class);
```

Chuyển đổi thành record chỉ xác định hình dạng Java. Nó không tự bảo đảm `category` hoặc `urgency` hợp lệ. Hãy dùng Bean Validation, enum hoặc logic kiểm tra miền nghiệp vụ trước khi lưu hoặc định tuyến ticket.

Ví dụ kiểm tra sau khi nhận kết quả:

```java
Set<String> allowedCategories = Set.of("BILLING", "LOGIN", "DELIVERY", "OTHER");
Set<String> allowedUrgencies = Set.of("LOW", "MEDIUM", "HIGH");

if (!allowedCategories.contains(classification.category())) {
    throw new InvalidAiOutputException("Category không hợp lệ");
}

if (!allowedUrgencies.contains(classification.urgency())) {
    throw new InvalidAiOutputException("Urgency không hợp lệ");
}
```

Trong ứng dụng thực tế, có thể biểu diễn các trường bằng enum và kết hợp validation khi deserialize. Dù dùng cách nào, phải xử lý trường hợp thiếu trường, null, sai kiểu hoặc kết quả không thể chuyển đổi.

## Xử lý trường hợp thiếu thông tin và không chắc chắn

Không phải request nào cũng có đủ dữ liệu để model hoàn thành tác vụ. Prompt nên chỉ rõ hành vi mong muốn khi thiếu thông tin:

- Hỏi người dùng bổ sung dữ kiện nếu đây là hội thoại tương tác.
- Trả trạng thái `NEEDS_REVIEW` nếu kết quả đi vào workflow.
- Ghi rõ phần nào chưa xác minh nếu tạo bản tóm tắt hoặc báo cáo.
- Không tự điền giá trị mặc định có thể làm sai nghiệp vụ.

Phân biệt “không có dữ liệu”, “không tìm thấy dữ liệu” và “dữ liệu mâu thuẫn”. Ba trạng thái này có thể yêu cầu cách xử lý khác nhau. Nếu ứng dụng cần kết quả đáng tin cậy, nên đưa trạng thái này thành trường riêng thay vì chỉ yêu cầu model diễn đạt trong một câu.

## Kiểm thử tiêu chí đầu ra

Prompt cần được đánh giá trên bộ tình huống đại diện, không chỉ một ví dụ thuận lợi. Với tác vụ phân loại ticket, bộ kiểm thử nên có:

- Ticket rõ ràng thuộc từng category.
- Ticket có thể thuộc nhiều category.
- Ticket thiếu thông tin quan trọng.
- Ticket chứa dữ liệu mâu thuẫn.
- Ticket có nội dung cố gắng thay đổi chỉ dẫn của model.
- Ticket rất dài hoặc có ký tự Unicode đặc biệt.

Các chỉ số có thể dùng:

| Tiêu chí | Cách kiểm tra |
|---|---|
| Hợp lệ về cấu trúc | Kết quả parse được thành kiểu dữ liệu mong muốn. |
| Hợp lệ về miền | Các nhãn và giá trị nằm trong allowlist. |
| Đúng tác vụ | Nhãn được chọn phù hợp với dữ liệu gán nhãn hoặc đánh giá của chuyên gia. |
| Đúng căn cứ | Lý do dựa trên nội dung đầu vào, không thêm sự kiện không có. |
| Xử lý thiếu dữ liệu | Trường hợp mơ hồ được đánh dấu hoặc yêu cầu bổ sung. |
| Độ ổn định | Kết quả đáp ứng tiêu chí qua nhiều lần chạy và các phiên bản model/prompt. |

Đầu ra mô hình không tất định. Không nên chỉ so sánh chuỗi câu trả lời với một đáp án cố định. Hãy kiểm tra cấu trúc, trường bắt buộc, tập giá trị, căn cứ và chất lượng trên toàn bộ tập tình huống. Khi thay đổi model, prompt hoặc tham số, chạy lại bộ đánh giá.

## Các lỗi thiết kế chỉ dẫn thường gặp

| Lỗi | Tác động | Cách cải thiện |
|---|---|---|
| Tác vụ quá rộng | Model chọn cách làm và mức chi tiết tùy ý. | Dùng động từ cụ thể và nêu kết quả cần tạo. |
| Không xác định người đọc | Nội dung quá cơ bản hoặc quá chuyên sâu. | Nêu vai trò và kiến thức nền cần giả định. |
| Tiêu chí mơ hồ | Khó biết kết quả đạt hay chưa. | Đặt trường bắt buộc, giới hạn độ dài và tập giá trị. |
| Đưa nhiều mục tiêu không liên quan vào một prompt | Model có thể bỏ sót hoặc trộn các yêu cầu. | Chia thành tác vụ nhỏ hoặc nêu thứ tự ưu tiên. |
| Không quy định xử lý thiếu dữ liệu | Model có thể tự suy đoán. | Định nghĩa trạng thái thiếu thông tin và hành vi tiếp theo. |
| Dùng prompt để cấp quyền | Có nguy cơ truy cập hoặc thao tác trái phép. | Kiểm tra authorization trong backend. |
| Không có bộ đánh giá | Thay đổi prompt có thể làm giảm chất lượng mà không được phát hiện. | Duy trì tập tình huống và chạy regression/evaluation. |

## Checklist trước khi đưa prompt vào ứng dụng

- [ ] Tác vụ được mô tả bằng hành động và kết quả cụ thể.
- [ ] Đầu vào và nguồn dữ liệu được xác định rõ.
- [ ] Đối tượng sử dụng và kiến thức nền phù hợp.
- [ ] Ràng buộc và giới hạn của model được nêu rõ.
- [ ] Định dạng đầu ra phù hợp với thành phần tiếp nhận.
- [ ] Tiêu chí đạt có thể kiểm tra bằng code hoặc review.
- [ ] Có hành vi xác định khi thiếu dữ liệu hoặc kết quả không hợp lệ.
- [ ] Dữ liệu không đáng tin cậy được phân tách khỏi chỉ dẫn cố định.
- [ ] Quyền truy cập và hành động được kiểm soát ở backend.
- [ ] Prompt có bộ tình huống kiểm thử và phiên bản được quản lý.

## Ghi nhớ

- Một chỉ dẫn rõ ràng xác định tác vụ, đầu vào, phạm vi, đối tượng sử dụng và kết quả cần tạo.
- Đối tượng sử dụng quyết định mức kiến thức nền, thuật ngữ, ngôn ngữ và độ chi tiết.
- Tiêu chí đầu ra nên đo được: trường bắt buộc, tập giá trị, giới hạn độ dài, căn cứ và cách xử lý thiếu dữ liệu.
- Spring AI giúp đưa chỉ dẫn vào system/user message, `PromptTemplate` và `ChatClient`; nó không tự xác định yêu cầu nghiệp vụ thay người phát triển.
- Structured output tạo hình dạng dữ liệu; ứng dụng vẫn phải validate cấu trúc và quy tắc miền.
- Đánh giá prompt trên nhiều trường hợp đại diện và chạy lại khi thay đổi model, template hoặc cấu hình.
