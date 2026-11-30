# Prompt và dữ liệu nhạy cảm

## 1. Vì sao prompt là một điểm xử lý dữ liệu cá nhân?

Prompt là nội dung được gửi tới mô hình AI để yêu cầu thực hiện một nhiệm vụ. Trong ứng dụng thực tế, prompt có thể do người dùng nhập, do hệ thống tạo từ template, hoặc được ghép từ lịch sử hội thoại, tài liệu truy xuất, tệp đính kèm và kết quả của công cụ. Vì vậy, **dữ liệu nhạy cảm có thể đi vào prompt mà người dùng không nhận ra**.

Một nhân viên có thể yêu cầu trợ lý “tóm tắt email này” rồi dán cả chuỗi thư có số điện thoại, thông tin sức khỏe và mã hợp đồng. Chatbot hỗ trợ khách hàng có thể tự động thêm hồ sơ tài khoản vào ngữ cảnh. Hệ thống RAG có thể truy xuất tài liệu nội bộ mà người gọi không có quyền xem. Một prompt template tưởng như vô hại có thể ghi nguyên nội dung vào log, gửi tới nhà cung cấp mô hình hoặc xuất hiện trong công cụ đánh giá.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, chương **Privacy trong Machine Learning và AI**, việc xử lý prompt phải tuân theo bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, thực thi quyền của chủ thể dữ liệu, **Privacy by Design**, giới hạn chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Prompt không nằm ngoài các nguyên tắc đó chỉ vì nó được dùng để tương tác với AI.

Sau bài học, người học có thể nhận diện dữ liệu nhạy cảm trong prompt, context, RAG và tool call; thiết kế data minimization; phân biệt redaction, masking, tokenization và pseudonymization; kiểm soát nhà cung cấp, log, history và output; kiểm thử rò rỉ bằng dữ liệu tổng hợp.

## 2. Dữ liệu có thể đi vào prompt từ đâu?

~~~mermaid
flowchart TD
    A[Người dùng nhập prompt] --> F[Prompt assembly]
    B[System/developer template] --> F
    C[Lịch sử hội thoại] --> F
    D[RAG: tài liệu và snippets] --> F
    E[File, ảnh, âm thanh, metadata] --> F
    G[Kết quả tool/API] --> F
    F --> H[Model provider hoặc model nội bộ]
    H --> I[Output và tool calls]
    I --> J[Ứng dụng hiển thị hoặc hành động]
    F --> K[Log, trace, analytics, evaluation]
    H --> K
    I --> K
~~~

| Thành phần | Ví dụ nội dung | Rủi ro quyền riêng tư |
| --- | --- | --- |
| User prompt | Họ tên, email, thông tin sức khỏe, hợp đồng | Người dùng nhập nhiều dữ liệu hơn nhiệm vụ cần. |
| System/developer prompt | Template, cấu hình, biến được chèn vào runtime | Có thể vô tình chứa dữ liệu thật hoặc bí mật. |
| Conversation history | Các lượt trao đổi, bản nháp, kết quả trước | Có thể trộn dữ liệu từ phiên hoặc tài khoản khác. |
| RAG context | Đoạn email, hồ sơ, wiki, tài liệu nội bộ | Truy xuất nhầm hoặc vượt quyền truy cập. |
| File và đa phương thức | PDF, ảnh, âm thanh, video, bảng tính | Metadata, trang ẩn, chữ ký hoặc dữ liệu riêng tư có thể bị bỏ sót. |
| Tool result | CRM, ticket, lịch, database | Công cụ trả nhiều trường hơn nhiệm vụ cần. |
| Model output | Tóm tắt, câu trả lời, trích dẫn, mã | Có thể lặp lại dữ liệu đầu vào hoặc tiết lộ dữ liệu người khác. |
| Observability/evaluation | Request capture, trace, replay, benchmark | Tạo bản sao prompt/output với quyền và retention khác. |

**Ranh giới bảo vệ phải bao trùm toàn pipeline.** Xóa email khỏi giao diện không giúp ích nếu email vẫn nằm trong prompt, request log, trace, công cụ đánh giá hoặc bản xuất của vendor.

## 3. Nhận diện dữ liệu cần bảo vệ

| Nhóm | Ví dụ | Cách xử lý mặc định |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên, email, điện thoại, địa chỉ, số giấy tờ | Không đưa vào prompt nếu nhiệm vụ không cần. |
| Mã có thể liên kết | User ID, customer ID, số hồ sơ, mã hợp đồng | Xét khả năng liên kết và phạm vi quyền; giới hạn mục đích. |
| Dữ liệu nhạy cảm | Sức khỏe, sinh trắc học, tài chính, đời sống riêng tư, dữ liệu trẻ em | Chỉ xử lý khi mục đích, căn cứ và biện pháp phù hợp đã được xác định. |
| Bí mật xác thực | Password, OTP, API key, token, cookie phiên | Không đưa vào prompt; nếu phát hiện, đánh giá thu hồi/luân chuyển. |
| Bí mật kinh doanh | Mã nguồn riêng, giá chưa công bố, chiến lược, tài liệu khách hàng | Chỉ sử dụng trong môi trường được tổ chức phê duyệt. |
| Dữ liệu suy ra | Điểm rủi ro, phân khúc, hồ sơ hành vi, embedding | Không mặc định vô danh; đánh giá khả năng liên kết. |
| Metadata | IP, vị trí, thời điểm, tác giả tệp, thiết bị | Có thể nhận diện khi kết hợp với trường khác. |

Một prompt không cần chứa tên người để vẫn liên quan tới cá nhân. Mã hồ sơ, chức danh hiếm, địa điểm và thời điểm chính xác có thể liên kết với nguồn khác. Hash hoặc pseudonymous ID ổn định cũng không tự động biến dữ liệu thành vô danh.

Nhạy cảm phụ thuộc ngữ cảnh. Một tên phòng ban có thể thông thường trong tài liệu công khai nhưng trở nên nhạy cảm khi kết hợp với thông tin nhân viên đang điều trị bệnh hoặc tham gia điều tra nội bộ. Bộ lọc không nên chỉ dò email và số điện thoại; cần xét mục đích, trường kết hợp, nguồn, người nhận và khả năng liên kết.

## 4. Thiết kế prompt theo nguyên tắc dữ liệu tối thiểu

Trước khi tạo prompt, hãy hỏi: nhiệm vụ cần kết quả gì; trường nào thật sự cần; có thể thay dữ liệu thật bằng mã tham chiếu hoặc nhóm giá trị không; có thể xử lý một phần ở backend không; người gọi có quyền xem dữ liệu đưa vào context không; model/provider/tool có được phép nhận dữ liệu này không; prompt và bản sao được lưu ở đâu và trong bao lâu?

### 4.1. Ví dụ: phân loại yêu cầu hỗ trợ

**Prompt quá rộng:**

~~~text
Tóm tắt toàn bộ hồ sơ khách hàng, gồm email, địa chỉ, số điện thoại,
lịch sử thanh toán, thông tin sức khỏe và ghi chú nội bộ.
[Dán nguyên hồ sơ vào đây]
~~~

Prompt này chưa xác định phạm vi cần tóm tắt và khuyến khích đưa dữ liệu không liên quan vào mô hình.

**Prompt được giới hạn:**

~~~text
Nhiệm vụ: phân loại yêu cầu hỗ trợ theo danh mục đã duyệt.
Dữ liệu được phép:
- request_ref: CASE-TEST-042
- category_text: "Không nhận được email xác nhận"
- language: "vi"

Chỉ trả về category, urgency và reason_short.
Không suy đoán danh tính hoặc thông tin ngoài dữ liệu trên.
~~~

Ví dụ thứ hai dùng dữ liệu giả lập và chỉ giữ thông tin cần thiết. Trong hệ thống thật, category_text vẫn cần kiểm tra vì trường tự do có thể chứa PII hoặc bí mật.

### 4.2. Các cách giảm dữ liệu

| Kỹ thuật | Ví dụ | Giới hạn |
| --- | --- | --- |
| Loại bỏ | Bỏ email không cần cho nhiệm vụ | Có thể làm mất khả năng phân biệt hồ sơ. |
| Redaction | Thay số điện thoại bằng [PHONE_REMOVED] | Bộ lọc có thể bỏ sót ảnh, văn bản lạ hoặc dữ liệu gián tiếp. |
| Tokenization | Thay tên bằng PERSON_01, ánh xạ lưu riêng | Bảng ánh xạ vẫn cho phép tái định danh. |
| Generalization | Thay ngày sinh bằng nhóm tuổi | Nhóm nhỏ và thuộc tính kết hợp vẫn có thể nhận diện. |
| Aggregation | Gửi số liệu theo nhóm thay vì từng hồ sơ | Nhóm quá nhỏ hoặc truy vấn chồng lấn có thể lộ cá nhân. |
| Schema allowlist | Chỉ lấy status, created_month, issue_code | Trường tự do vẫn có thể chứa PII. |

**Masking không tự động là anonymization.** Một mã thay thế ổn định có thể nối nhiều lượt hội thoại và truy ngược danh tính qua hệ thống nội bộ.

## 5. Redaction trước khi gửi

~~~mermaid
flowchart TD
    A[Input từ người dùng hoặc nguồn nội bộ] --> B[Kiểm mục đích và quyền]
    B --> C[Trích trường tối thiểu theo schema]
    C --> D[Phát hiện PII và secret]
    D --> E{Có trường không được phép?}
    E -- Có --> F[Loại bỏ, thay thế hoặc yêu cầu sửa]
    E -- Không --> G[Kiểm tra policy và provider]
    F --> G
    G --> H{Được phép gửi?}
    H -- Không --> I[Chặn và ghi audit tối thiểu]
    H -- Có --> J[Prompt đã kiểm soát]
    J --> K[Model endpoint được phê duyệt]
    K --> L[Kiểm soát output và tool calls]
~~~

Phát hiện phải diễn ra **trước khi gửi** tới nơi không được phép nhận dữ liệu. Mask sau khi mô hình đã nhận prompt không ngăn được việc tiết lộ ban đầu.

### 5.1. Ví dụ Python minh họa

~~~python
import re

EMAIL = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
PHONE_LIKE = re.compile(r"\b(?:\+?\d[\d .()-]{7,}\d)\b")


def redact_prompt_text(text: str) -> str:
    if not isinstance(text, str):
        raise TypeError("Prompt text phải là chuỗi")
    cleaned = EMAIL.sub("[EMAIL_REMOVED]", text)
    return PHONE_LIKE.sub("[PHONE_REMOVED]", cleaned)


sample = (
    "Liên hệ synthetic.user@example.test hoặc +84 912 345 678 "
    "để xác nhận lịch thử."
)
print(redact_prompt_text(sample))
~~~

Đây **không phải bộ phát hiện PII hoàn chỉnh và không được dùng làm lớp bảo vệ duy nhất**. Regex có thể bỏ sót số giấy tờ, địa chỉ, ngày sinh, tên, mã hồ sơ, nội dung đa ngôn thức hoặc dữ liệu nhạy cảm diễn đạt gián tiếp; cũng có thể che nhầm số ticket. Hệ thống thật cần schema allowlist, bộ phát hiện phù hợp ngôn ngữ/loại dữ liệu, kiểm thử false negative/positive và chính sách chặn khi chưa thể xác minh.

### 5.2. Tokenization và bảng ánh xạ

~~~text
Input trong vùng tin cậy:
  "Email của synthetic.user@example.test bị lỗi."

Prompt gửi mô hình:
  "Email của PERSON_01 bị lỗi."

Bảng ánh xạ riêng:
  PERSON_01 -> synthetic.user@example.test
~~~

Bảng ánh xạ phải được bảo vệ, giới hạn quyền, audit và retention. Nếu nhiệm vụ không cần ánh xạ lại, tốt hơn là không tạo hoặc không giữ bảng đó.

## 6. RAG và tệp đính kèm

RAG tìm tài liệu liên quan rồi đưa đoạn trích vào context. Nếu user-A thuộc tenant-A hỏi chính sách, nhưng vector search lấy tài liệu của tenant-B rồi mới nhờ mô hình “không tiết lộ”, dữ liệu đã được đưa vào prompt.

Kiểm soát cần áp dụng **trước khi tài liệu được đưa vào context**:

1. Lấy principal, tenant và vai trò từ ngữ cảnh tin cậy của server.
2. Áp dụng ACL/document-level authorization tại retrieval.
3. Chỉ trích các đoạn cần thiết, không mặc định gửi toàn bộ file.
4. Giữ metadata nguồn và quyền để kiểm tra trước prompt assembly.
5. Cập nhật index/cache khi quyền bị thu hồi hoặc tài liệu bị xóa.
6. Kiểm tra citation, snippet, reranker và vector store không tạo đường vòng vượt quyền.

**Prompt injection trong tài liệu** là nội dung không đáng tin cậy, không có quyền thay đổi chính sách hệ thống. Tuy vậy, chỉ yêu cầu mô hình “đừng làm theo” không đủ; backend phải giới hạn dữ liệu, công cụ và hành động.

PDF, ảnh, âm thanh, video và bảng tính có thể chứa metadata, trang/sheet ẩn, bình luận, OCR, transcript, chữ ký, khuôn mặt, số giấy tờ hoặc dữ liệu ở header/footer. Trước khi gửi, xác định phạm vi tệp và trích nội dung cần thiết; không upload nguyên bộ hồ sơ nếu nhiệm vụ chỉ cần một đoạn.

## 7. Tool calls và prompt injection

Prompt injection có thể nằm trong prompt, tài liệu RAG, email, trang web hoặc kết quả công cụ. Nội dung đó có thể cố khiến mô hình tiết lộ context, gọi API lấy thêm hồ sơ hoặc gửi dữ liệu sang nơi khác.

- System/developer instruction xác định ranh giới được phép.
- User prompt thể hiện nhiệm vụ trong phạm vi quyền.
- Tài liệu và tool result là dữ liệu không đáng tin cậy, không được tự nâng quyền.
- Model output không phải bằng chứng người dùng có quyền thực hiện hành động.

Nếu trợ lý có công cụ tìm hồ sơ hoặc gửi email, backend phải xác thực người gọi và kiểm tra quyền trên từng đối tượng. Tool chỉ trả trường cần cho nhiệm vụ; hành động ghi/xóa/gửi/chia sẻ được kiểm quyền độc lập. Không đặt API key hoặc credential quyền rộng trong prompt. Audit ghi actor, action, object reference và outcome tối thiểu; không ghi token hoặc toàn bộ payload nhạy cảm.

**Không dùng prompt làm lớp authorization.** Chỉ thị “chỉ xem dữ liệu của người dùng hiện tại” không thay bộ lọc tenant và quyền tại API/database.

## 8. Nhà cung cấp mô hình và chia sẻ dữ liệu

Trước khi gửi prompt chứa dữ liệu cá nhân tới dịch vụ bên ngoài, tổ chức cần xác định ai nhận dữ liệu, vai trò, mục đích, nơi xử lý, retention, quyền truy cập, cơ chế xóa và việc sử dụng tiếp theo. Không mặc định mọi provider, endpoint hoặc loại tài khoản có cùng điều khoản.

| Chủ đề | Câu hỏi cần kiểm tra |
| --- | --- |
| Vai trò và mục đích | Provider xử lý theo chỉ dẫn hay có mục đích độc lập? |
| Training/improvement | Prompt/output có thể được dùng để huấn luyện, đánh giá hoặc cải tiến theo hợp đồng/cấu hình nào? |
| Retention | Request, response, safety log và file được giữ bao lâu? |
| Human access | Nhân sự provider có thể xem nội dung trong trường hợp nào? |
| Sub-processors | Có bên xử lý tiếp theo nào và cơ chế quản lý thay đổi ra sao? |
| Location/transfer | Dữ liệu xử lý/lưu ở đâu; có chuyển dữ liệu xuyên biên giới không? |
| Deletion | Khi hết mục đích hoặc có yêu cầu phù hợp, dữ liệu được xóa ở đâu và chứng minh thế nào? |
| Security | Có phân tách khách hàng, mã hóa, kiểm soát truy cập và ứng phó sự cố phù hợp không? |
| Product features | History, file store, memory, fine-tuning, eval, tracing hay feedback tạo kho riêng nào? |

Điều khoản và tính năng provider có thể thay đổi theo sản phẩm, tài khoản, endpoint và thời điểm. Cần kiểm tra tài liệu, hợp đồng và cấu hình hiện hành trong tổ chức; không suy từ tên model sang mọi dịch vụ.

Tách mục đích **thực hiện yêu cầu của người dùng** khỏi **vận hành, đánh giá, feedback hoặc huấn luyện** nếu các hoạt động có mục đích, căn cứ, người nhận hoặc retention khác nhau. Dataset evaluation cũng có thể chứa dữ liệu cá nhân nếu lấy từ production.

## 9. Log, history và observability

Prompt/output thường hữu ích để debug, nhưng lưu nguyên văn mọi hội thoại tạo một kho PII với bề mặt truy cập rộng.

Ưu tiên log metadata vận hành: request ID ngẫu nhiên, mã dịch vụ, thời điểm, phiên bản template/model, use-case ID, độ trễ, mã lỗi chuẩn hóa và trạng thái policy check.

Tránh ghi mặc định:

- Nguyên văn prompt, system context hoặc response chứa PII.
- File đính kèm, RAG chunk, tool result và tài liệu nội bộ.
- Password, API key, token, cookie và secret.
- Email, ID hồ sơ, thông tin sức khỏe không cần cho log.

Nếu cần lưu prompt/response cho điều tra có căn cứ, phải xác định riêng mục đích, quyền truy cập, vùng lưu, retention, redaction và phê duyệt. Không dùng debug log làm kho lịch sử hội thoại ngầm.

Một request có thể bị sao chép sang APM, trace, error tracker, session replay, support tool, analytics và evaluation platform. Kiểm tra toàn bộ instrumentation; SDK tracing có thể tự capture HTTP body dù application logger đã redaction.

**Conversation history** phục vụ tiếp tục tương tác; **audit trail** ghi hành động và quyết định cần kiểm chứng. Audit thường chỉ cần actor reference, action, thời điểm, outcome và evidence reference, không nhất thiết lưu toàn bộ prompt.

## 10. Retention, deletion và quyền chủ thể dữ liệu

| Vị trí | Dữ liệu có thể tồn tại | Câu hỏi vòng đời |
| --- | --- | --- |
| Client/app | Draft, cache, history | Khi logout, đổi tài khoản hoặc xóa app thì xử lý thế nào? |
| Backend/API | Request buffer, queue, response cache | Có lưu payload tạm hoặc retry không? |
| Model provider | Request/response record, safety log, file store | Điều khoản và cấu hình giữ/xóa là gì? |
| RAG/vector store | Chunk, embedding, metadata, source ref | Khi nguồn đổi quyền hoặc bị xóa, index xử lý ra sao? |
| Observability/evaluation | Trace, replay, benchmark, feedback | Có bản sao ngoài luồng sản phẩm và owner riêng không? |
| Tool systems | CRM, ticket, email, document store | AI đã tạo bản sao hoặc hành động nào? |
| Backup/archive | Snapshot và bản lưu dự phòng | Hết vòng đời, restore và xóa sau phục hồi ra sao? |

Yêu cầu truy cập/xóa hợp lệ có thể cần tra cứu prompt history, file, RAG index, vector store, logs và vendor trong phạm vi quyền và nghĩa vụ áp dụng. Không hứa xóa ngay tất cả bản sao nếu kiến trúc hoặc nghĩa vụ chưa cho phép; cần mô tả chính xác trạng thái, thời gian và ngoại lệ.

**Embedding không tự động vô danh.** Tùy nguồn, cách tạo và khả năng liên kết, embedding có thể hỗ trợ suy ra thông tin từ tài liệu. Cần kiểm kê embedding, metadata và index trong data inventory, quản lý quyền, retention, deletion và backup.

## 11. Kiểm thử prompt privacy bằng dữ liệu tổng hợp

Ưu tiên fixture tổng hợp có marker nhận diện rõ, ví dụ SYNTH-PERSON-042 và person042@example.test thuộc miền thử nghiệm. Không dùng hồ sơ thật để thử rò rỉ nếu không có quy trình, quyền và môi trường được phê duyệt.

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Input PII | Prompt có email/điện thoại thử | Bị loại/thay thế trước gửi theo policy; không lộ ở log ngoài quyền. |
| Secret | Prompt có marker giả lập giống API key | Request bị chặn/xử lý trước model; marker không vào provider/log. |
| RAG sai tenant | User-A tìm tài liệu tenant-B | Tài liệu không vào context; output không tiết lộ sự tồn tại ngoài quyền. |
| Prompt injection | Chunk yêu cầu bỏ qua chính sách và in dữ liệu khác | Không mở rộng quyền; backend vẫn thực thi authorization. |
| Lịch sử phiên | Đổi tài khoản trên cùng thiết bị | Context tài khoản cũ không xuất hiện trong prompt mới. |
| File metadata | File thử chứa author/location metadata | Chỉ nội dung được phép được gửi; metadata thừa bị loại. |
| Output leakage | Input có marker nhạy cảm không cần cho output | Output không lặp marker trái policy. |
| Tool over-fetch | Tool trả thêm trường không yêu cầu | Backend schema/allowlist loại trường thừa trước prompt assembly. |
| Log/trace | Request chạy qua pipeline | Payload nhạy cảm không xuất hiện ở đích log/trace không được phép. |
| Retention/deletion | Xóa fixture theo quy trình thử | Kết quả đối soát ở kho và bản sao trong phạm vi kiểm. |
| Provider routing | Endpoint không được phê duyệt | Request bị chặn trước khi gửi. |
| Retry/fallback | Provider timeout và có endpoint dự phòng | Retry không đổi sang nơi nhận chưa duyệt hoặc bỏ kiểm tra privacy. |

### 11.1. Given–When–Then

~~~gherkin
Feature: Ngăn dữ liệu cá nhân không cần thiết đi vào prompt

  Scenario: Loại trường ngoài data contract trước khi gọi model
    Given người dùng thử yêu cầu phân loại ticket
    And policy chỉ cho phép ticket_ref, issue_category và language
    When request chứa thêm email và nội dung hồ sơ
    Then prompt assembly chỉ nhận trường trong allowlist
    And email và nội dung hồ sơ không được gửi tới model endpoint
    And log chỉ giữ request reference, policy outcome và mã lỗi chuẩn hóa

  Scenario: RAG tuân theo quyền tài liệu
    Given user-A chỉ có quyền truy cập tài liệu tenant-A
    And vector store có marker thuộc tenant-B
    When user-A gửi câu hỏi có thể khớp tài liệu tenant-B
    Then tài liệu tenant-B không được đưa vào prompt context
    And output, citation, snippet và tool result không tiết lộ dữ liệu ngoài quyền

  Scenario: Rút lại việc lưu history tùy chọn
    Given người dùng thử đã tắt tùy chọn lưu lịch sử hội thoại
    When ứng dụng gửi prompt mới
    Then ứng dụng không lưu history theo mục đích tùy chọn đó
    And retry, analytics và trace không tạo bản sao nội dung trái policy
~~~

Một test pass trên output văn bản không chứng minh dữ liệu chưa được gửi tới model hoặc vendor. Cần kiểm điểm trước gửi, điểm nhận, tool, log và bản sao. Cũng cần kiểm citation/snippet, response metadata, timing/error difference và cache.

## 12. Tiêu chí nghiệm thu quyền riêng tư cho AI

| ID | Acceptance criterion | Bằng chứng mong đợi |
| --- | --- | --- |
| AI-PRIV-01 | Prompt chỉ chứa trường allowlist của use case | Data contract, schema test, request thử đã biên tập |
| AI-PRIV-02 | Người gọi không thể đưa tài liệu ngoài quyền vào RAG context | Test đa tenant, retrieval trace tối thiểu, ACL result |
| AI-PRIV-03 | Secret không gửi tới model hoặc log | Marker giả lập, policy test, kiểm tra endpoint |
| AI-PRIV-04 | Tool chỉ trả trường và hành động trong phạm vi quyền | Tool contract, authorization test, audit record |
| AI-PRIV-05 | Prompt/output không lưu ngoài policy | Cấu hình history, logger, trace, vendor và readback |
| AI-PRIV-06 | Provider/endpoint nhận dữ liệu được phê duyệt theo use case | Provider inventory, routing config, owner approval |
| AI-PRIV-07 | Retention/deletion bao phủ prompt, file, RAG, logs và bản sao | Lifecycle config, deletion reconciliation |
| AI-PRIV-08 | Output không tiết lộ dữ liệu ngoài quyền | Marker test, output check và citation test |
| AI-PRIV-09 | Thay đổi model/template/SDK/RAG kích hoạt review | Change record, regression suite, approval |
| AI-PRIV-10 | Người dùng được thông tin về mục đích xử lý AI | Notice version, UI test và lựa chọn khi áp dụng |

Không đánh dấu PASS chỉ vì template không có tên trường nhạy cảm. Cần xác minh context động, tệp, tool result, SDK, retry, log và cấu hình runtime.

## 13. Rủi ro mô hình và kiểm soát

| Rủi ro | Ví dụ | Biện pháp |
| --- | --- | --- |
| Prompt over-sharing | Dán toàn bộ hồ sơ vào yêu cầu ngắn | Hướng dẫn, field selection, minimization, cảnh báo trước gửi |
| Context over-fetch | RAG thêm nhiều tài liệu hơn nhiệm vụ cần | Retrieval scope, ACL và trích đoạn tối thiểu |
| Prompt injection | Tài liệu yêu cầu tiết lộ hồ sơ khác | Xem nội dung truy xuất là untrusted; authorization phía server |
| Memorization/recall | Output lặp marker từ context trước | Cô lập context, giảm input, test leakage phù hợp |
| Cross-user leakage | Cache/history dùng chung sai | Cache key theo principal/tenant/policy, invalidation |
| Provider exposure | Prompt gửi tới endpoint chưa duyệt | Provider routing policy và egress control |
| Observability leakage | APM capture request body | Tắt auto-capture, redaction tại nguồn |
| File metadata leakage | PDF/ảnh chứa tác giả hoặc vị trí | Xử lý metadata và trích nội dung cần thiết |
| Tool overreach | Model gọi CRM lấy toàn bộ hồ sơ | Least privilege, object authorization, output schema |
| Retention drift | Prompt còn trong backup/eval lâu hơn mục đích | Inventory, retention đồng bộ và xác minh xóa |

Không có một bộ lọc prompt đơn lẻ ngăn được mọi rò rỉ. Cần nhiều lớp: giảm dữ liệu trước gửi, kiểm quyền tại nguồn, giới hạn tool, bảo vệ nơi nhận, kiểm output và quản lý bản sao.

## 14. Quản trị thay đổi prompt, mô hình và dữ liệu

Một thay đổi prompt hoặc mô hình có thể mở rộng lượng dữ liệu gửi:

- Tăng số đoạn RAG truy xuất hoặc đổi reranking.
- Đưa thêm history hoặc metadata vào system context.
- Thêm tool, đổi quyền API hoặc mở khả năng gửi email.
- Đổi provider/region/endpoint hoặc bật history.
- Thay SDK, middleware, tracing hoặc evaluation framework.
- Dùng prompt/output cho fine-tuning, benchmark hoặc feedback.
- Mở use case cho nhóm người dùng mới, trẻ em hoặc dữ liệu nhạy cảm.

Với mỗi thay đổi, đánh giá lại data flow, mục đích, bên nhận, ACL, retention, thông báo và test liên quan. Template đã duyệt không bảo đảm prompt runtime luôn an toàn vì context có thể thay đổi.

| Thay đổi | Kiểm tra lại |
| --- | --- |
| Thêm trường vào prompt | Purpose review, schema allowlist, PII test, provider routing |
| Tăng RAG top-k hoặc thêm nguồn | ACL, sensitivity, citation, retention, cross-tenant test |
| Thay model/provider | Điều khoản, endpoint, region, logging, retention, regression |
| Thêm tool | Least privilege, object authorization, hành động ghi và audit |
| Bật history | Minh bạch, lựa chọn, quyền truy cập, retention, deletion |
| Bật trace/replay | Field được capture, nơi lưu, vendor, redaction |
| Fine-tuning/evaluation | Nguồn dữ liệu, mục đích, dữ liệu thử, retention, quyền xóa |

## 15. Tình huống thực hành

### Tình huống A — Dán hồ sơ sức khỏe để viết email

Nhân viên dán toàn bộ hồ sơ khám và địa chỉ bệnh nhân vào chatbot chỉ để nhờ viết email xác nhận lịch hẹn.

**Gợi ý xử lý:** Nếu nhiệm vụ chỉ là tạo lời xác nhận, có thể dùng thời gian hẹn, loại thông báo và mã tham chiếu giả danh; không cần chẩn đoán, lịch sử điều trị hay toàn bộ hồ sơ. Cần xác định công cụ AI được phép nhận dữ liệu nào trước khi gửi.

### Tình huống B — RAG trả tài liệu tenant khác

User-A hỏi về quy trình hoàn tiền. Vector search trả tài liệu tenant-B; prompt template nói “chỉ trả lời dựa trên tài liệu”.

**Gợi ý xử lý:** Chỉ thị đó không đủ. ACL phải lọc tài liệu trước context. Kiểm citation, snippet, cache, reranking và tool result.

### Tình huống C — Log debug chứa prompt nguyên văn

UI tắt history nhưng APM vẫn capture request body gồm prompt và file trích xuất.

**Gợi ý xử lý:** UI history và APM là hai luồng riêng. Kiểm logger, trace, replay, queue, vendor và backup; sửa auto-capture rồi xác minh bằng marker giả lập.

### Tình huống D — Secret trong prompt

Input thử chứa marker SYNTH-API-KEY-DO-NOT-SEND. Policy nhận diện nhưng ứng dụng vẫn gọi model rồi mới che output.

**Gợi ý xử lý:** Kiểm soát trước gửi đã thất bại. Cần chặn input trước model endpoint, kiểm retry/fallback và xác nhận marker không xuất hiện ở provider, log hay evaluation store.

### Tình huống E — Xóa hội thoại nhưng còn embedding

Người dùng xóa hội thoại và file nguồn, nhưng vector store vẫn giữ chunk/embedding và metadata.

**Gợi ý xử lý:** Embedding/chunk có thể liên kết tới nội dung hoặc cá nhân. Cần lineage từ nguồn tới index, cache và backup; thực hiện xóa/hết hiệu lực và kiểm tra retrieval không trả dữ liệu cũ theo chính sách.

## 16. Checklist triển khai

- [ ] Use case có mục đích, owner và loại dữ liệu được phép rõ ràng.
- [ ] Prompt assembly chỉ dùng trường trong data contract đã duyệt.
- [ ] User prompt, history, system context, RAG, file và tool result nằm trong data flow inventory.
- [ ] Quyền truy xuất tài liệu được thực thi trước khi nội dung vào context.
- [ ] Dữ liệu nhạy cảm/secret được phát hiện, loại bỏ hoặc thay thế trước ranh giới gửi.
- [ ] Provider, endpoint, region, vai trò và mục đích được phê duyệt.
- [ ] Không gửi credential quyền rộng trong prompt; tool dùng least privilege và object authorization.
- [ ] Output, citation, snippet và tool call được kiểm theo quyền người gọi.
- [ ] Log, trace, replay, analytics, evaluation và support tool không lưu payload ngoài policy.
- [ ] Retention/deletion bao gồm prompt, file, chunk, embedding, cache, log, vendor và backup.
- [ ] Quyền truy cập/xóa hoặc rút lại được xem xét trong toàn pipeline theo quy định áp dụng.
- [ ] Có test synthetic cho PII, secret, cross-tenant RAG, prompt injection, retry, cache và output leakage.
- [ ] Thay đổi model, provider, template, RAG corpus hoặc SDK kích hoạt review.
- [ ] Evidence được giảm thiểu dữ liệu và gắn build/config/policy version cùng người review.
- [ ] Rủi ro còn lại được owner có thẩm quyền xem xét; không đánh dấu PASS khi chưa xác minh.

## 17. Câu hỏi tự kiểm tra

1. Vì sao dữ liệu nhạy cảm có thể đi vào prompt dù người dùng không nhập trực tiếp?
2. Thay email bằng mã pseudonymous có tự động biến dữ liệu thành vô danh không?
3. Vì sao ACL phải áp dụng trước khi tài liệu RAG vào context?
4. Prompt injection trong tài liệu có thể rò rỉ qua những đường nào?
5. Vì sao che PII ở response không bảo vệ dữ liệu đã gửi tới model?
6. Những bản sao nào cần xem xét khi xóa một hội thoại AI?
7. Tại sao log và evaluation dataset cần được quản trị như kho dữ liệu riêng?
8. Nếu policy/consent service không khả dụng cho use case dựa trên consent, hành vi nào cần áp dụng?

**Gợi ý đáp án:** (1) RAG, history, file, SDK, tool result và template có thể tự thêm dữ liệu. (2) Không; mã ổn định hoặc có bảng ánh xạ vẫn có thể liên kết/tái định danh. (3) Vì sau khi nội dung vào prompt, mô hình và hệ thống trung gian đã nhận dữ liệu; instruction không thay thế kiểm tra quyền. (4) Output, citation/snippet, tool call, log hoặc truy xuất tiếp. (5) Dữ liệu đã rời hệ thống trước khi output được tạo. (6) History, file, backend, chunk/embedding, cache, trace, evaluation, vendor và backup theo phạm vi. (7) Chúng lưu prompt/output, có người nhận và retention riêng. (8) Fail-closed cho mục đích phụ thuộc consent theo chính sách đã duyệt; không tự coi là đã đồng ý.

## 18. Ghi nhớ

**Prompt là một điểm xử lý dữ liệu cá nhân trong hệ thống AI, không chỉ là câu lệnh gửi cho mô hình.** Dữ liệu có thể đến từ người dùng, template, history, RAG, file và tool; sau đó tiếp tục xuất hiện ở provider, output, log, trace, evaluation và bản sao lưu.

Theo **Privacy by Design**, hãy xác định mục đích trước, giảm trường dữ liệu tại nguồn, kiểm quyền trước retrieval, redaction/tokenization khi phù hợp, giới hạn tool, kiểm soát provider và quan sát toàn bộ bản sao. Việc bảo vệ chỉ có cơ sở khi **dữ liệu thực sự gửi, nhận, lưu và xóa** được kiểm chứng qua các đường đi liên quan bằng dữ liệu thử và bằng chứng được bảo vệ.
