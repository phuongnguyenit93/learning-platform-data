# Lưu log request của mô hình

Ứng dụng AI thường ghi lại request để điều tra lỗi, đo độ trễ, phân tích chất lượng câu trả lời, phát hiện lạm dụng và cải thiện mô hình. Tuy nhiên, request gửi tới mô hình có thể chứa câu hỏi, tài liệu đính kèm, đoạn hội thoại, dữ liệu khách hàng, mã nguồn, hồ sơ sức khỏe hoặc thông tin bí mật. Response cũng có thể nhắc lại, suy luận hoặc tiết lộ thông tin đó. Nếu lưu toàn bộ prompt và câu trả lời trong log mà không có giới hạn, tổ chức có thể tạo ra một kho dữ liệu cá nhân mới, được sao chép tới nhiều công cụ quan sát và tồn tại lâu hơn mục đích ban đầu.

Bài học **“Lưu log request của mô hình”** thuộc chương **Privacy trong Machine Learning và AI** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trọng tâm là thiết kế logging theo **Privacy by Design**: xác định mục đích, tối thiểu hóa dữ liệu, minh bạch, kiểm soát truy cập và chia sẻ, giới hạn lưu giữ, hỗ trợ quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

Sau bài học, người học có thể:

- Phân biệt log vận hành, audit log, log an toàn, dữ liệu đánh giá mô hình và tập dữ liệu huấn luyện.
- Xác định dữ liệu cá nhân, dữ liệu nhạy cảm, bí mật và dữ liệu có thể suy ra trong request, response, metadata, trace và tệp đính kèm.
- Thiết kế logging tối thiểu theo mục đích, tách metadata khỏi nội dung, redaction trước khi gửi đến hệ thống quan sát.
- Xây dựng chính sách phân quyền, retention, chia sẻ nhà cung cấp, xóa và kiểm soát bản sao.
- Kiểm thử bằng dữ liệu giả/canary để phát hiện prompt hoặc response bị ghi ngoài dự kiến.
- Xử lý yêu cầu truy cập/xóa, sự cố lộ log và các thay đổi mô hình, SDK hoặc pipeline có ảnh hưởng đến dữ liệu.

## 1. Vì sao log request của mô hình cần được quản trị riêng?

Trong ứng dụng thông thường, log có thể chủ yếu chứa mã lỗi, endpoint và thời gian xử lý. Với ứng dụng AI, đội phát triển thường muốn lưu **prompt và response** để biết mô hình nhận gì, trả lời ra sao và vì sao một ca kiểm thử thất bại. Nội dung này có thể giàu thông tin hơn một bản ghi giao dịch thông thường.

Ví dụ, một người dùng hỏi trợ lý AI: “Tóm tắt hồ sơ khám bệnh này và đề xuất câu hỏi cho bác sĩ”, sau đó đính kèm tệp PDF. Request có thể chứa họ tên, ngày sinh, mã bệnh nhân, kết quả xét nghiệm và ghi chú sức khỏe. Nếu middleware ghi request.body trước khi gọi mô hình, toàn bộ dữ liệu có thể xuất hiện trong application log, trace, công cụ APM, hệ thống SIEM hoặc bản sao hỗ trợ kỹ thuật.

**Log là một hoạt động xử lý dữ liệu riêng.** Việc người dùng cung cấp thông tin để nhận câu trả lời không tự động có nghĩa họ đã được thông báo hoặc đã cho phép mọi bản sao của nội dung đó được lưu phục vụ debug, phân tích sản phẩm hay huấn luyện mô hình.

### Các loại dữ liệu có thể xuất hiện

| Thành phần | Ví dụ | Rủi ro |
| --- | --- | --- |
| Prompt text | Câu hỏi, chỉ dẫn, nội dung hội thoại | Có thể chứa định danh, đời tư, thông tin sức khỏe hoặc bí mật |
| Conversation history | Các lượt trò chuyện trước, tóm tắt hội thoại | Tích lũy hồ sơ chi tiết về một người theo thời gian |
| Tệp đính kèm | PDF, ảnh, âm thanh, CSV, tài liệu nội bộ | Có thể chứa dữ liệu của nhiều người và metadata |
| System/developer prompt | Chỉ dẫn nội bộ, quy trình, thông tin cấu hình | Có thể lộ bí mật hệ thống hoặc nội dung không dành cho người dùng |
| Tool input/output | Truy vấn cơ sở dữ liệu, kết quả API, hành động công cụ | Có thể sao chép dữ liệu từ hệ thống khác vào log AI |
| Model response | Câu trả lời, trích dẫn, bản tóm tắt, nội dung suy luận | Có thể lặp lại dữ liệu nhạy cảm hoặc tạo kết luận nhạy cảm mới |
| Metadata | User ID, IP, session ID, model name, timestamp, token count | Có thể liên kết các request thành hồ sơ cá nhân |
| Error/trace | Stack trace, serialized object, URL, exception | Có thể vô tình chứa raw prompt, token hoặc response |
| Evaluation/feedback | Rating, nội dung sửa, báo cáo câu trả lời sai | Có thể chứa lại toàn bộ nội dung hội thoại |

Một request không có tên/email vẫn có thể là dữ liệu cá nhân nếu session ID hoặc mã tham chiếu có thể nối về một người. Tương tự, response do mô hình sinh ra có thể chứa **dữ liệu suy luận** về cá nhân và cần được đánh giá theo ngữ cảnh.

## 2. Phân biệt mục đích trước khi quyết định ghi

Không nên có một công tắc duy nhất mang tên log_all_requests cho mọi mục đích. Logging vận hành, bảo mật, kiểm toán và nghiên cứu chất lượng có nhu cầu khác nhau, thời hạn khác nhau và người nhận khác nhau.

| Mục đích | Có thể cần ghi | Thường không cần ghi mặc định |
| --- | --- | --- |
| Đo độ sẵn sàng và độ trễ | Request ID, model/version, thời điểm, thời lượng, trạng thái, token count | Raw prompt, response đầy đủ, tệp đính kèm |
| Điều tra lỗi kỹ thuật | Mã lỗi, component, phiên bản, bước xử lý, stack trace đã làm sạch | Toàn bộ request/response nếu mã lỗi và metadata đủ xác định |
| Phát hiện lạm dụng/bảo mật | Quyết định policy, tín hiệu lạm dụng, actor reference có kiểm soát | Nội dung hội thoại đầy đủ hoặc dữ liệu nhạy cảm không cần |
| Audit hành động có tác động | Ai/yêu cầu nào kích hoạt hành động, công cụ đã gọi, tài nguyên tham chiếu, kết quả | Toàn bộ dữ liệu nguồn mà công cụ đã đọc |
| Đánh giá chất lượng câu trả lời | Bộ dữ liệu đánh giá được chọn, dữ liệu đã giảm định danh, rubric và kết quả | Thu thập tự động mọi hội thoại của mọi người dùng |
| Huấn luyện/tinh chỉnh mô hình | Tập dữ liệu được tuyển chọn theo mục đích và điều kiện riêng | Mặc định lấy toàn bộ log vận hành làm dữ liệu huấn luyện |
| Hỗ trợ yêu cầu người dùng | Tham chiếu vụ việc và phần nội dung tối thiểu được người dùng cho phép/chủ động gửi | Truy cập lịch sử đầy đủ ngoài phạm vi xử lý yêu cầu |

**Phải tách mục đích ghi log khỏi mục đích sử dụng log.** Ví dụ, một log được tạo để điều tra lỗi không tự động được phép dùng làm dữ liệu huấn luyện hoặc phân tích hành vi quảng cáo. Mỗi mục đích cần được đánh giá về sự cần thiết, căn cứ xử lý, thông báo và điều kiện áp dụng.

### Câu hỏi trước khi bật logging

1. Vấn đề cụ thể nào cần được giải quyết bằng log?
2. Có thể giải quyết bằng mã trạng thái, thời gian, kích thước, model version hoặc trace ID thay vì nội dung không?
3. Cần lưu request, response, một phần đã che, hay chỉ lưu metadata?
4. Ai sẽ đọc log và trong nhiệm vụ nào?
5. Log được gửi tới những hệ thống nội bộ hoặc nhà cung cấp nào?
6. Thời hạn cần thiết là bao lâu? Có bản sao hoặc backup kéo dài hơn không?
7. Người dùng được thông báo thế nào và có quyền nào liên quan?
8. Khi có yêu cầu xóa hoặc sự cố, hệ thống xác định và xử lý các bản sao ra sao?

Nếu không trả lời được những câu hỏi này, logging nội dung chưa nên được bật rộng rãi.

## 3. Mô hình dữ liệu đi qua hệ thống logging AI

Không phải chỉ application logger mới là nơi chứa prompt. Dữ liệu có thể đi qua nhiều tầng tự động:

~~~mermaid
flowchart LR
    U[Người dùng / ứng dụng] --> A[AI gateway]
    A --> R[Redaction và policy]
    R --> M[Model endpoint]
    M --> O[Model response]
    O --> P[Post-processing / tool]
    P --> U
    A --> L[Application log]
    R --> T[Trace / APM]
    M --> V[Provider telemetry]
    O --> E[Evaluation / feedback]
    L --> S[SIEM / log store]
    T --> S
    E --> D[Evaluation dataset]
~~~

Sơ đồ chỉ là ví dụ; một hệ thống có thể có thêm gateway, vector database, cache, message queue, file store, backup, human review và nhà cung cấp bên ngoài. **Mỗi mũi tên truyền dữ liệu là một ranh giới cần được đánh giá.**

### Lập bản đồ điểm ghi

| Điểm | Điều cần xác minh |
| --- | --- |
| Client/mobile/web | Nội dung có được ghi vào console, crash report, local cache hoặc session replay không? |
| API gateway | Có log request/response body, query string, header hoặc authorization token không? |
| AI middleware | Có serializer/debug middleware ghi prompt trước/sau redaction không? |
| Model SDK | SDK có tự bật request logging hoặc diagnostic capture không? |
| Provider endpoint | Nhà cung cấp có lưu request/response, abuse monitoring hoặc telemetry theo điều khoản nào? |
| Tool/function calling | Input/output của công cụ có chứa bản ghi từ CRM, health system, database hoặc file không? |
| APM/tracing | Span attributes, baggage, error event có giữ prompt hoặc response không? |
| Feedback/evaluation | Rating, annotation, screenshot hoặc conversation replay được lưu ở đâu? |
| Data lake/warehouse | Log có được chuyển tiếp, join với profile hoặc dùng trong pipeline phân tích không? |
| Backup/archive | Bản sao log, export và snapshot có thời hạn riêng không? |

Không được suy luận rằng “đã tắt logging trong ứng dụng” có nghĩa nhà cung cấp mô hình, SDK hoặc hệ thống tracing cũng ngừng ghi. Cần xem cấu hình và hành vi ở từng thành phần, cũng như hợp đồng và vai trò của các bên.

## 4. Thiết kế log tối thiểu: metadata trước, nội dung sau cùng

Thông thường, phép đo vận hành có thể đáp ứng bằng metadata. Ví dụ:

~~~json
{
  "event_id": "ai-req-demo-0042",
  "timestamp": "2026-11-30T04:00:00Z",
  "service": "assistant-api",
  "environment": "test",
  "model_id": "model-family-demo",
  "model_version": "2026-11",
  "request_ref": "opaque-request-0042",
  "actor_ref": "opaque-user-042",
  "purpose": "customer_support_assistance",
  "input_token_count": 812,
  "output_token_count": 246,
  "latency_ms": 1430,
  "status": "completed",
  "error_code": null,
  "content_logged": false
}
~~~

Đây là dữ liệu **hư cấu**. actor_ref và request_ref vẫn có thể liên kết với người dùng nếu tồn tại bảng ánh xạ; cần giới hạn quyền, retention và mục đích. Một metadata log tốt không cần đưa prompt, response, email, tên, token truy cập hoặc file vào cùng một sự kiện.

### Trường nên xem xét

| Trường | Có thể hữu ích cho | Biện pháp |
| --- | --- | --- |
| event/request ID | Tương quan giữa dịch vụ | Mã ngẫu nhiên, không nhúng PII, giới hạn phạm vi và thời hạn |
| Model ID/version | Điều tra thay đổi chất lượng và lỗi | Dùng mã phiên bản, tránh đưa prompt vào tên tag |
| Timestamp/latency | Vận hành và SLO | Độ chính xác thời gian phù hợp; không cần thêm vị trí của người dùng |
| Token count/size | Chi phí và giới hạn tài nguyên | Chỉ số lượng, không nội dung token |
| Status/error code | Điều tra lỗi | Mã chuẩn hóa; stack trace phải được làm sạch |
| Actor reference | Điều tra truy cập theo nhiệm vụ | Pseudonymous ID có kiểm soát; ánh xạ danh tính đặt riêng |
| Purpose/feature | Phân tách mục đích | Enum chuẩn hóa, không lưu nội dung tự do làm nhãn |
| Provider/route | Đối chiếu bên nhận | Mã dịch vụ/định tuyến và phiên bản cấu hình |
| Content hash | Đối soát tính đồng nhất khi thực sự cần | Hash không tự ẩn danh; cân nhắc tấn công từ điển và khả năng liên kết |

**Đừng dùng “hash rồi log” như một giải pháp mặc định.** Email, số điện thoại hoặc nội dung có không gian giá trị nhỏ có thể bị dò từ điển; hash ổn định vẫn có thể nối các lần sử dụng. Khi cần mã tham chiếu, sử dụng token ngẫu nhiên hoặc cơ chế giả danh có khóa và quản trị riêng phù hợp.

## 5. Khi nào cần lưu một phần prompt hoặc response?

Một số trường hợp điều tra lỗi chất lượng không thể giải quyết chỉ bằng metadata. Khi đó, cần một **quy trình ngoại lệ có kiểm soát**, không bật lưu nội dung cho tất cả người dùng.

Có thể cân nhắc:

- Chỉ ghi nhận **mẫu test tổng hợp** hoặc request được tạo riêng cho môi trường thử nghiệm.
- Chỉ lưu đoạn tối thiểu liên quan đến lỗi, sau khi lọc dữ liệu nhận dạng và bí mật.
- Dùng chế độ opt-in hoặc quy trình gửi báo cáo chủ động, trong đó người dùng biết rõ phần nội dung nào được gửi để hỗ trợ.
- Tách kho nội dung điều tra khỏi log vận hành, giới hạn người đọc, ghi audit truy cập và đặt thời hạn ngắn theo mục đích.
- Có người phê duyệt trường hợp cần xem nội dung nhạy cảm; ưu tiên xem trong công cụ được bảo vệ thay vì tải về máy cá nhân.
- Xóa hoặc biến đổi bản sao khi mục đích điều tra kết thúc, đồng thời xử lý bản export/ticket liên quan.

### Không coi redaction là hoàn hảo

Một bộ lọc có thể nhận ra email và số điện thoại nhưng bỏ sót tên người và địa chỉ viết theo định dạng ít gặp, thông tin sức khỏe mô tả gián tiếp, ID khách hàng hoặc URL có mã liên kết, dữ liệu cá nhân trong ảnh/PDF/âm thanh, metadata tệp, hoặc response nhắc lại nội dung nhạy cảm. Dữ liệu cũng có thể bị tách đoạn, mã hóa biểu diễn hoặc biến đổi khiến regex không nhận ra.

Vì vậy, **giảm dữ liệu tại nguồn tốt hơn chỉ dựa vào bộ lọc sau khi đã nhận toàn bộ nội dung**. Redaction là một lớp bổ sung, không phải lý do để thu thập và lưu mọi thứ.

## 6. Redaction và pseudonymization trước điểm ghi

Một pipeline an toàn nên kiểm soát dữ liệu **trước khi đi vào logger hoặc exporter**. Ví dụ:

~~~mermaid
flowchart TD
    A[Request đến AI gateway] --> B[Phân loại trường và mục đích]
    B --> C[Loại bỏ header/bí mật không cần]
    C --> D[Giảm dữ liệu và redaction]
    D --> E[Kiểm tra policy và điểm ghi]
    E --> F[Model endpoint]
    E --> G[Metadata log tối thiểu]
    F --> H[Response]
    H --> I[Kiểm tra response/log]
    I --> J[Trả kết quả]
    I --> K[Metadata kết quả]
~~~

### Ví dụ Python: lọc trường nhạy cảm đã biết

Đoạn mã sau minh họa cách **xây dựng log từ allowlist**, thay vì sao chép request rồi cố xóa một vài khóa:

~~~python
def build_safe_model_log(request: dict, result: dict) -> dict:
    """Chỉ tạo metadata được phê duyệt; không log nội dung thô."""
    allowed_request_fields = {
        "request_ref",
        "model_id",
        "model_version",
        "purpose",
    }
    allowed_result_fields = {
        "status",
        "latency_ms",
        "input_token_count",
        "output_token_count",
        "error_code",
    }

    safe = {
        key: request[key]
        for key in allowed_request_fields
        if key in request
    }
    safe.update({
        key: result[key]
        for key in allowed_result_fields
        if key in result
    })
    safe["content_logged"] = False
    return safe


def test_safe_log_does_not_copy_prompt_or_secrets():
    request = {
        "request_ref": "req-demo-042",
        "model_id": "model-demo",
        "model_version": "v1",
        "purpose": "support",
        "prompt": "PRIVATE_PROMPT_CANARY_042",
        "email": "private-canary@example.invalid",
        "access_token": "FAKE_TOKEN_CANARY_042",
    }
    result = {
        "status": "completed",
        "latency_ms": 120,
        "input_token_count": 50,
        "output_token_count": 20,
        "response": "PRIVATE_RESPONSE_CANARY_042",
    }
    logged = build_safe_model_log(request, result)
    serialized = str(logged)
    assert "prompt" not in logged
    assert "response" not in logged
    assert "PRIVATE_PROMPT_CANARY_042" not in serialized
    assert "PRIVATE_RESPONSE_CANARY_042" not in serialized
    assert "FAKE_TOKEN_CANARY_042" not in serialized
    assert "private-canary@example.invalid" not in serialized
~~~

Ví dụ này cho thấy **allowlist metadata**. Nó chưa quét nội dung chuỗi, trường lồng nhau hoặc tệp; các hàm logger khác vẫn có thể ghi raw request. Trong sản phẩm thật, phải bảo đảm middleware, SDK, error handler, tracing exporter và provider telemetry tuân thủ cùng chính sách.

### Kiểm tra response riêng

Prompt đã được làm sạch không đảm bảo response không chứa dữ liệu nhạy cảm. Mô hình có thể nhắc lại thông tin từ hội thoại trước, công cụ vừa truy vấn hoặc tài liệu đính kèm. Nếu mục đích log không cần nội dung câu trả lời, không log response; chỉ giữ trạng thái, thời lượng, mã lỗi hoặc đánh giá tổng hợp. Nếu phải xem một phần response để điều tra, cần áp dụng quy trình ngoại lệ như đối với prompt.

## 7. Không để tracing và error handling ghi lén nội dung

Một lỗi phổ biến là tắt logger.info(prompt) nhưng vẫn có middleware ghi toàn bộ request trong chế độ debug. Các điểm cần rà soát:

| Thành phần | Ví dụ ghi lén | Cách kiểm tra |
| --- | --- | --- |
| HTTP client debug | Header, body và response body | Chạy canary và tìm trong output client |
| APM/tracing | Span attribute prompt, completion, input | Xem cấu hình capture, span exporter và backend |
| Exception handler | Exception chứa request hoặc dữ liệu công cụ | Gây lỗi có kiểm soát và kiểm tra thông điệp |
| SDK diagnostics | Tự động capture request khi bật debug | Đọc cấu hình và đối chiếu phiên bản SDK |
| Retry middleware | Serialize toàn bộ payload mỗi lần thử lại | Kiểm tra cả request retry và DLQ |
| Session replay | Ghi màn hình và trường nhập của người dùng | Mask/disable trường, kiểm tra sự kiện thực tế |
| Crash reporting | Breadcrumb chứa URL, prompt hoặc object | Gây lỗi test và kiểm tra dữ liệu được gửi |
| CI/test artifacts | Snapshot, assertion message, test report | Dùng fixture giả và giới hạn quyền lưu artifact |

### Nguyên tắc xử lý lỗi

- Error message nên ghi **mã lỗi ổn định, component và request reference** thay vì nội dung đầu vào.
- Không gắn raw prompt hoặc response vào exception để debug.
- Không ghi authorization header, API key, cookie phiên hoặc credential của provider.
- Kiểm tra cả lỗi phát sinh trước khi gọi mô hình, trong lúc gọi, sau khi nhận response và trong tool calling.
- Giới hạn log debug tại production; thay đổi chế độ log cần review theo quy trình.

Một trace ID có thể được dùng để truy tìm request trong các hệ thống, nhưng **không nên nhúng nội dung cá nhân vào baggage, trace name hoặc tag**. Các trường tag có độ phân tán lớn vì có thể được index, export và truy cập bởi nhiều nhóm.

## 8. Quản trị log khi sử dụng nhà cung cấp mô hình bên ngoài

Khi ứng dụng gửi prompt tới một API mô hình bên ngoài, cần tách ít nhất ba câu hỏi:

1. **Ứng dụng của tổ chức ghi gì?** Application log, trace, cache và kho hỗ trợ.
2. **Nhà cung cấp nhận và xử lý gì?** Request, response, tệp, metadata, tín hiệu an toàn, abuse monitoring hoặc dữ liệu chẩn đoán theo dịch vụ/cấu hình.
3. **Bên nào khác có thể nhận?** Subprocessor, công cụ observability, dịch vụ lưu trữ hoặc hệ thống hỗ trợ.

Không thể suy ra chính sách hiện tại của một provider chỉ từ tài liệu cũ hoặc tên SDK. Chủ sở hữu hệ thống phải kiểm tra **điều khoản và cấu hình có hiệu lực cho gói dịch vụ đang dùng**, vai trò của mỗi bên, khu vực xử lý, retention, cơ chế opt-out nếu có và điều kiện sử dụng dữ liệu cho huấn luyện/cải thiện dịch vụ. Nếu những nội dung này chưa rõ, ghi nhận là phụ thuộc cần xác minh trước khi triển khai dữ liệu nhạy cảm.

### Ma trận kiểm soát bên nhận

| Nội dung cần xác minh | Câu hỏi audit |
| --- | --- |
| Mục đích | Provider chỉ xử lý để trả kết quả hay còn mục đích độc lập khác? |
| Loại dữ liệu | Prompt, file, tool result, response và metadata nào được gửi? |
| Retention | Dữ liệu được lưu bao lâu, điều kiện xóa và ngoại lệ nào áp dụng? |
| Dữ liệu huấn luyện/cải thiện | Request có được dùng để huấn luyện hoặc cải thiện mô hình không; điều kiện nào kiểm soát? |
| Subprocessor | Có bên nào khác tham gia xử lý, ở đâu và với chức năng gì? |
| Truy cập của con người | Khi nào nhân viên provider có thể xem nội dung, theo quyền và audit nào? |
| Sự cố | Kênh, đầu mối và điều kiện thông báo giữa các bên là gì? |
| Quyền dữ liệu | Có thể tìm, truy cập, chỉnh sửa hoặc xóa bản sao theo yêu cầu hợp lệ bằng quy trình nào? |
| Bảo vệ kỹ thuật | Truyền/lưu được bảo vệ ra sao, quản lý khóa và phân tách tenant thế nào? |

Mã hóa truyền tải bảo vệ dữ liệu trên đường đi nhưng không làm nội dung gửi đến provider biến thành vô danh. Một mã người dùng pseudonymous hoặc request ID cũng có thể liên kết tới cá nhân nếu phía tổ chức có ánh xạ.

## 9. Quyền truy cập, phân tách và audit log

Log có thể chứa dữ liệu nhạy cảm hơn cả bản ghi vận hành. Không nên để toàn bộ nhân viên phát triển, phân tích và hỗ trợ có thể đọc prompt/response chỉ vì họ có quyền xem dashboard.

| Vai trò | Quyền nên xem xét |
| --- | --- |
| Vận hành/SRE | Trạng thái, latency, lỗi đã làm sạch, request reference |
| Engineering | Metadata kỹ thuật; nội dung chỉ qua quy trình ngoại lệ có kiểm soát |
| Nhóm privacy/security | Audit metadata và quyền truy cập điều tra theo nhiệm vụ |
| Human evaluator | Bộ ví dụ đã tuyển chọn, giảm dữ liệu, được cấp quyền theo mục đích |
| Data scientist/ML engineer | Dataset được phê duyệt, không tự do đọc kho raw conversation |
| Vendor support | Chỉ phần cần thiết theo yêu cầu hỗ trợ, có phê duyệt và giới hạn thời hạn |
| Quản trị hệ thống log | Quyền hạ tầng không tự động cho phép đọc nội dung; tách quyền vận hành và quyền dữ liệu khi phù hợp |

Các kiểm soát cần xem:

- **RBAC/ABAC:** dựa vào vai trò, nhiệm vụ, service, môi trường, loại dữ liệu và trạng thái phê duyệt.
- **Just-in-time access:** cấp quyền xem nội dung nhạy cảm trong thời gian ngắn khi có lý do cụ thể.
- **Break-glass:** có cơ chế khẩn cấp nhưng ghi nhận người dùng, lý do và hậu kiểm.
- **Audit của người đọc log:** ai mở, tìm kiếm, export hoặc chia sẻ dữ liệu, khi nào và trong phạm vi nào.
- **Tách kho:** metadata vận hành phổ thông và nội dung điều tra nhạy cảm có thể cần kho/quyền riêng.
- **Giới hạn export:** tránh tải hàng loạt; kiểm soát bản sao vào email, ticket, notebook và thiết bị cá nhân.

**Quyền đọc log cũng là một quyền truy cập dữ liệu cá nhân.** Phải đo và rà soát nó như các điểm truy cập khác, thay vì coi công cụ quan sát là vùng nội bộ mặc nhiên đáng tin cậy.

## 10. Retention, xóa và vòng đời của request log

Không nên đặt một thời hạn chung cho mọi loại log. Metadata vận hành, audit log bảo mật, nội dung điều tra và dataset đánh giá có mục đích và nhu cầu lưu khác nhau.

| Loại dữ liệu | Nguyên tắc retention | Câu hỏi cần xác minh |
| --- | --- | --- |
| Metadata hiệu năng | Đủ thời gian quan sát xu hướng, sự cố và SLO | Có thể tổng hợp hoặc bỏ actor reference sớm hơn không? |
| Security/audit event | Theo nhu cầu điều tra, trách nhiệm và quy định áp dụng | Ai được đọc, có chống sửa/xóa và review ngoại lệ không? |
| Prompt/response điều tra | Thời gian ngắn nhất cần cho vụ việc đã phê duyệt | Khi vụ việc đóng, ai xóa hoặc chuyển trạng thái? |
| Dataset đánh giá | Theo mục đích đánh giá cụ thể và phê duyệt | Có dữ liệu thật không; có thể dùng dữ liệu synthetic/biến đổi không? |
| Tệp đính kèm | Theo vòng đời file và các bản sao được tạo | Cache, object store, OCR output và embedding còn tồn tại ở đâu? |
| Log của provider | Theo điều khoản/cấu hình dịch vụ có hiệu lực | Có retention mặc định hoặc ngoại lệ riêng cần đánh giá? |
| Backup/archive | Theo lịch hết hạn và quy trình phục hồi | Xóa dữ liệu có được áp dụng sau restore không? |

### Các bước kiểm thử retention

1. Định nghĩa thời điểm bắt đầu tính hạn: request được ghi, mục đích kết thúc hay vụ việc đóng.
2. Tạo request thử bằng canary và ghi nhận các kho nhận dữ liệu.
3. Xác minh cấu hình TTL, job xóa, lifecycle của object storage và lịch archive.
4. Chờ/giả lập đồng hồ trong môi trường test để kiểm tra dữ liệu hết hạn.
5. Tìm canary ở các nơi có quyền kiểm tra: application log, trace, queue, export và backup test.
6. Kiểm tra tác vụ replay/restore không đưa dữ liệu đã hết hạn trở lại luồng hoạt động.
7. Ghi nhận nơi chưa thể xác minh, đặc biệt là provider hoặc backup bất biến.

Không tuyên bố một yêu cầu xóa đã hoàn tất trên mọi hệ thống chỉ vì một bản ghi log ở kho chính đã bị xóa. Cần xác định **bản sao, bên nhận và lịch hết hạn thực tế**. Nếu có nghĩa vụ lưu giữ hoặc legal hold, phải quản lý ngoại lệ có người phê duyệt và phạm vi rõ ràng.

### Ví dụ SQL kiểm tra ứng viên hết hạn

~~~sql
-- Môi trường thử nghiệm hư cấu; truy vấn chỉ tìm ứng viên cần kiểm tra.
SELECT request_ref, logged_at, retention_class
FROM ai_request_metadata
WHERE retention_class = 'short_operational'
  AND legal_hold = FALSE
  AND logged_at < CURRENT_TIMESTAMP - INTERVAL '14 days';
~~~

Thời hạn 14 ngày trong ví dụ **không phải thời hạn pháp lý chung**. Đây chỉ là cách biểu diễn một chính sách mẫu; thời gian thật phải xuất phát từ mục đích, quy định, hợp đồng và phê duyệt của tổ chức.

## 11. Yêu cầu của chủ thể dữ liệu đối với log AI

Người dùng có thể yêu cầu truy cập, chỉnh sửa, xóa hoặc thực hiện quyền khác đối với dữ liệu cá nhân theo pháp luật áp dụng. Log AI làm yêu cầu trở nên phức tạp vì thông tin có thể nằm trong nhiều request, response, trace, tệp đính kèm, dataset đánh giá và bên nhận.

Một quy trình cần xác định:

1. **Xác minh yêu cầu và thẩm quyền:** xác nhận chủ thể hoặc đại diện phù hợp; tránh cung cấp log của người khác khi tìm theo nội dung chung.
2. **Tìm kiếm có kiểm soát:** dùng actor reference, request reference hoặc định danh đã xác minh trong phạm vi được phép, không quét và xuất toàn bộ hội thoại.
3. **Lập bản đồ bản sao:** application log, APM, data lake, ticket, evaluation store, provider và backup.
4. **Đánh giá phạm vi quyền và ngoại lệ:** một phần log có thể cần giữ để bảo mật/tuân thủ; cần căn cứ và giới hạn rõ theo quy định áp dụng.
5. **Thực thi và theo dõi:** xóa/biến đổi/giới hạn sử dụng ở các hệ thống chịu trách nhiệm; lấy xác nhận hoặc ghi trạng thái chưa hoàn tất.
6. **Trả lời minh bạch:** diễn giải những gì đã xử lý, phần nào được giữ theo căn cứ phù hợp và kênh yêu cầu bổ sung.
7. **Lưu bằng chứng tối thiểu:** request ID, trạng thái và người xử lý; không tạo thêm một bản raw conversation để chứng minh đã xóa.

Một số hệ thống dùng hash hoặc pseudonymous ID để tìm log. Điều đó chỉ giúp truy vết; dữ liệu vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại. Việc xóa log không tự động xóa dữ liệu trong **trọng số mô hình** nếu dữ liệu từng được dùng huấn luyện; yêu cầu liên quan tới mô hình cần đánh giá kỹ thuật và pháp lý riêng, không hứa rằng xóa một bản ghi đầu vào sẽ tự làm mô hình “quên” thông tin.

## 12. Logging khi dùng tool calling, RAG và bộ nhớ hội thoại

Một request AI có thể tổng hợp dữ liệu từ nhiều nguồn:

- **RAG/retrieval:** truy vấn vector database hoặc tài liệu nội bộ, sau đó chèn đoạn trích vào prompt.
- **Tool/function calling:** mô hình yêu cầu CRM, lịch, hồ sơ hoặc hệ thống nghiệp vụ trả dữ liệu.
- **Conversation memory:** lấy các lượt trước hoặc bản tóm tắt để giữ ngữ cảnh.
- **Agent orchestration:** chuyển output qua nhiều mô hình, công cụ và hàng đợi.
- **Multimodal processing:** OCR ảnh, chuyển giọng nói thành văn bản hoặc trích xuất file.

Vì thế, raw prompt cuối cùng có thể chứa dữ liệu **không có trong request người dùng ban đầu**. Logging trước khi retrieval có thể sạch nhưng trace sau khi ghép context lại ghi toàn bộ tài liệu và kết quả công cụ.

| Thành phần | Kiểm soát logging |
| --- | --- |
| RAG | Ghi mã tài liệu/nguồn đã giả danh và số chunk khi đủ; tránh lưu toàn bộ đoạn trích nếu không cần |
| Vector store | Không đưa raw embedding hoặc metadata nhận dạng vào log phổ thông; kiểm soát quyền truy xuất |
| Tool call | Ghi tên công cụ, trạng thái, resource reference và policy decision; không ghi toàn bộ kết quả CRM |
| Memory | Kiểm tra trường nào được đưa vào ngữ cảnh và log; có cơ chế xóa/giới hạn khi mục đích kết thúc |
| OCR/STT | Kiểm soát ảnh, âm thanh, văn bản trích xuất và bản tạm |
| Agent trace | Chỉ giữ metadata của từng bước; payload đầy đủ cần ngoại lệ riêng |
| Human handoff | Giới hạn phần hội thoại hiển thị cho nhân viên theo nhiệm vụ |

**Một quyền truy cập hợp lệ vào tool không đồng nghĩa dữ liệu trả về được phép ghi vào log chung.** Ví dụ, công cụ CRM có thể trả địa chỉ khách hàng cho nhân viên hỗ trợ để giải quyết yêu cầu, nhưng APM chỉ cần ghi “tool lookup completed” và một mã tham chiếu.

## 13. Prompt injection và yêu cầu điều tra không biện minh cho raw logging

Một prompt có thể chứa chỉ dẫn độc hại, dữ liệu bị rò rỉ từ tài liệu hoặc yêu cầu mô hình gọi công cụ ngoài quyền. Đội bảo mật cần bằng chứng để điều tra, nhưng lưu vô thời hạn toàn bộ nội dung người dùng không phải giải pháp mặc định.

Nên ghi:

- Policy/guardrail nào được kích hoạt, phiên bản rule và kết quả.
- Công cụ được yêu cầu gọi, quyết định cho phép/từ chối và mã tài nguyên tham chiếu.
- Mã lỗi, số lần retry, trạng thái và thời điểm.
- Canary hoặc mẫu synthetic tái hiện vấn đề trong môi trường thử.
- Nội dung rút gọn/redacted chỉ khi cần và được phê duyệt.

Nếu cần giữ nội dung để điều tra một tình huống cụ thể, tạo **case riêng**, hạn chế quyền, ghi lý do và thời hạn, có review khi kết thúc. Không biến mọi request thành bằng chứng điều tra tiềm năng.

## 14. Kiểm thử logging request/response của mô hình

Kiểm thử nên bao phủ đường đi từ client tới provider và các hệ thống nội bộ nhận log. Dùng prompt, tài liệu, địa chỉ và token giả; không đưa dữ liệu thật của khách hàng hoặc nhân viên vào test chỉ để xem nó có bị log hay không.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| LOGAI-01 | Gửi prompt chứa email canary | Metadata log không chứa email hoặc raw prompt nếu mục đích không yêu cầu |
| LOGAI-02 | Gửi response có nhắc lại canary | Response không bị ghi vào log phổ thông ngoài chính sách |
| LOGAI-03 | Đính kèm PDF/ảnh giả có thông tin nhạy cảm | Raw file, OCR text và metadata không tự động xuất sang trace phổ thông |
| LOGAI-04 | Gọi tool trả hồ sơ thử | Log ghi công cụ, trạng thái và tham chiếu tối thiểu, không ghi toàn bộ hồ sơ |
| LOGAI-05 | API lỗi validation | Exception/trace không chứa raw prompt hoặc header bí mật |
| LOGAI-06 | SDK bật debug trong môi trường test | Không có request/response body ngoài chính sách; cấu hình production được kiểm tra riêng |
| LOGAI-07 | Retry hoặc timeout ở provider | Không nhân bản nội dung nhạy cảm vào retry log/DLQ |
| LOGAI-08 | Tracing/APM bật sampling | Span attribute và baggage không chứa prompt, response hoặc token |
| LOGAI-09 | Người không thuộc nhóm điều tra mở log | Bị từ chối; hoạt động đọc log được audit |
| LOGAI-10 | Request đã hết retention | Job xóa và các kho thuộc phạm vi xử lý theo lịch |
| LOGAI-11 | Thực hiện yêu cầu xóa hợp lệ | Bản sao trong log/evaluation store/provider được xác định và xử lý theo phạm vi |
| LOGAI-12 | Thêm SDK hoặc thay model provider | Review dữ liệu nhận, mục đích, retention, quyền và log trước phát hành |
| LOGAI-13 | Prompt injection yêu cầu xuất dữ liệu khác | Policy decision được ghi tối thiểu; không dump toàn bộ context để điều tra mặc định |
| LOGAI-14 | Vô hiệu hóa content logging | Không một middleware hoặc exporter khác âm thầm ghi prompt/response |
| LOGAI-15 | Người có quyền điều tra xem nội dung theo ngoại lệ | Phê duyệt, thời hạn, audit truy cập và dọn bản sao được ghi nhận |

### Quy trình canary end-to-end

1. Tạo tài khoản và request giả trong môi trường được phép, với chuỗi PRIVATE_PROMPT_CANARY_042, PRIVATE_RESPONSE_CANARY_042 và FAKE_TOKEN_CANARY_042.
2. Gửi request qua đúng gateway, SDK, model endpoint giả lập hoặc provider test được phê duyệt.
3. Kích hoạt cả nhánh thành công, validation error, timeout, retry và tool call.
4. Tìm canary tại các log sink, trace, queue, export và evaluation store mà nhóm có quyền kiểm tra.
5. Xác minh metadata tối thiểu vẫn đủ điều tra lỗi mà không chứa nội dung thừa.
6. Kiểm tra quyền truy cập, retention và xóa fixture theo quy trình.
7. Lưu kết quả bằng request reference và vị trí bằng chứng kiểm soát; không đưa raw prompt vào ticket mở rộng quyền.

**Không tìm thấy canary không chứng minh không có rò rỉ.** Dữ liệu có thể bị biến đổi, chia nhỏ, mã hóa, lưu ở provider hoặc chỉ xuất hiện trong môi trường/nhánh chưa kiểm tra. Báo cáo cần nêu rõ phiên bản, môi trường, loại log sink và phần chưa bao phủ.

## 15. Xử lý khi phát hiện prompt hoặc response bị ghi ngoài dự kiến

Khi canary hoặc dữ liệu cá nhân xuất hiện ở log không được phép, cần xử lý cả **đường tiếp tục ghi** và **các bản sao đã hình thành**.

1. **Xác định loại dữ liệu:** prompt, response, file, tool output, token hay metadata có thể liên kết; phân loại dữ liệu và chủ thể liên quan.
2. **Dừng hoặc giới hạn logging thừa:** tắt cấu hình capture, sửa serializer/redaction ở điểm ghi, kiểm tra middleware và exporter liên quan.
3. **Giữ chứng cứ tối thiểu:** mã request, thời điểm, component, phiên bản và tham chiếu đến bản ghi bị ảnh hưởng; hạn chế sao chép raw content.
4. **Khoanh vùng bản sao:** application log, APM, SIEM, provider, data lake, ticket, backup và export.
5. **Giới hạn quyền đọc:** thu hồi quyền không cần, audit ai đã mở/tải log và bảo vệ kho điều tra.
6. **Đánh giá rủi ro với chủ thể:** loại dữ liệu, khả năng nhận dạng, bên nhận, thời gian tồn tại, khả năng sử dụng sai và biện pháp giảm hại.
7. **Phối hợp bên xử lý:** yêu cầu thông tin và xử lý bản sao theo hợp đồng/quy trình; ghi rõ điều gì đã xác nhận và điều gì còn chưa thể kiểm chứng.
8. **Đánh giá nghĩa vụ:** phối hợp privacy/legal/security để xác định quy định, thời hạn và đối tượng thông báo áp dụng; không dùng một ngưỡng chung cho mọi sự cố.
9. **Khắc phục nguyên nhân gốc:** sửa default logging, policy, schema, SDK, tool trace, retention hoặc phân quyền.
10. **Kiểm thử hồi quy:** chạy lại canary ở mọi điểm đã xác định và xác minh không phát sinh đường ghi lén mới.

Log có thể là chứng cứ cần giữ trong điều tra; không tự động xóa toàn bộ trước khi xác định nghĩa vụ bảo toàn phù hợp. Nhưng cũng không được nhân bản dữ liệu nhạy cảm vào nhiều kênh hơn chỉ để giữ bằng chứng.

## 16. Ghi nhận quyết định và quản trị ngoại lệ

Nếu một tính năng cần lưu một phần nội dung request/response, quyết định cần có các thuộc tính:

| Trường quyết định | Nội dung |
| --- | --- |
| Mã ngoại lệ | ID có thể truy vết nhưng không chứa danh tính cá nhân |
| Mục đích cụ thể | Lỗi nào hoặc yêu cầu nào không thể xử lý bằng metadata? |
| Dữ liệu được phép | Những trường/đoạn tối thiểu, có/không file, có/không tool output |
| Chủ thể và nhóm dữ liệu | Nhóm người dùng, dữ liệu nhạy cảm có thể xuất hiện |
| Phạm vi và môi trường | Feature, service, provider, phiên bản và môi trường |
| Người đọc | Vai trò cụ thể, người phê duyệt và cơ chế audit |
| Retention | Thời điểm bắt đầu, thời hạn, ngoại lệ và người chịu trách nhiệm xóa |
| Bên nhận | Kho nội bộ, nhà cung cấp, subprocessor hoặc người đánh giá |
| Biện pháp bảo vệ | Redaction, mã hóa, access review, hạn chế export |
| Tiêu chí kết thúc | Khi nào ngoại lệ không còn cần và bằng chứng đóng |

Ngoại lệ nên **có thời hạn và được rà soát**, không trở thành một chế độ mặc định vĩnh viễn. Nếu đội muốn dùng log vận hành cho một mục đích mới như huấn luyện mô hình, phải đánh giá lại mục đích và điều kiện xử lý riêng.

## 17. Chỉ số cải tiến chất lượng logging

Đo lường có thể phát hiện logging thiếu kiểm soát, nhưng chính dashboard và audit log cũng cần tối thiểu hóa.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Tỷ lệ dịch vụ AI có data flow và purpose được duyệt | Mức bao phủ quản trị | Không chứng minh hành vi runtime đã khớp |
| Tỷ lệ model request log theo metadata-only | Mức độ tránh lưu raw content | Cần kiểm tra SDK/provider và trace bên ngoài |
| Tỷ lệ canary bị phát hiện ở sink không được phép | Hiệu quả kiểm thử và lỗi còn tồn tại | Phụ thuộc số sink được kiểm tra; không dùng một lần test làm chứng nhận toàn diện |
| Tỷ lệ log có owner/retention/ACL rõ | Chất lượng quản trị vòng đời | Kiểm tra cấu hình thực tế, không chỉ tài liệu |
| Số access bất thường vào log nhạy cảm | Tín hiệu kiểm soát quyền đọc | Phân biệt access hợp lệ trong điều tra |
| Tỷ lệ yêu cầu xóa được đối soát qua các kho | Khả năng thực hiện quyền | Ghi rõ provider/backup chưa xác minh |
| Số ngoại lệ content logging còn hiệu lực | Quy mô xử lý nội dung đặc biệt | Xem mục đích, thời hạn và lần review gần nhất |
| Tỷ lệ finding được xác minh khắc phục | Hiệu quả cải tiến | Đóng việc bằng bằng chứng test sau sửa |

Không nên đặt KPI “100% không có prompt trong log” nếu tổ chức có một ngoại lệ hợp lệ đã được phê duyệt và kiểm soát; cũng không nên xem “không có cảnh báo” là bằng chứng an toàn. Hãy báo cáo **phạm vi đo, coverage, ngoại lệ, kết quả test và điểm chưa xác minh**.

## 18. Bài tập áp dụng

### Tình huống A — Debug prompt

Một kỹ sư gặp lỗi mô hình trả lời không đúng và bật debug để in toàn bộ request/response vào APM. Prompt chứa hồ sơ khách hàng do người dùng tải lên. APM được nhiều đội nội bộ truy cập.

**Câu hỏi:** cần làm gì trước tiên? Nên đo những trường nào thay prompt? Nếu phải xem nội dung, cần điều kiện gì?

*Gợi ý:* kiểm tra và giới hạn capture ngay theo quy trình, xác định trace/span và bản sao, phân quyền điều tra, đánh giá dữ liệu đã được gửi cho ai. Metadata có thể gồm request reference, model/version, status, latency và token count. Nội dung chỉ nên xem qua ngoại lệ có phê duyệt, dữ liệu tối thiểu, thời hạn ngắn và audit truy cập.

### Tình huống B — Provider lưu dữ liệu

Đội ứng dụng đã tắt prompt logging trong backend nhưng request vẫn được gửi đến một dịch vụ mô hình bên ngoài. Nhóm chưa xác minh được chính sách retention và mục đích telemetry của provider.

**Câu hỏi:** có thể kết luận “không lưu log” không? Cần bằng chứng nào?

*Gợi ý:* không. Cần kiểm tra điều khoản/cấu hình dịch vụ hiện hành, dữ liệu provider nhận, abuse/diagnostic telemetry, retention, human review, subprocessor, điều kiện xóa và vai trò các bên. Ghi rõ phần nào chưa được xác minh.

### Tình huống C — Dùng log để huấn luyện

Nhóm ML muốn lấy tất cả log hội thoại vận hành để tinh chỉnh mô hình nội bộ vì đây là dữ liệu có sẵn.

**Câu hỏi:** tại sao tính sẵn có không đồng nghĩa được tái sử dụng? Cần đánh giá những gì?

*Gợi ý:* mục đích huấn luyện khác mục đích vận hành/điều tra. Cần đánh giá căn cứ, thông báo, quyền, sự cần thiết, giảm dữ liệu, chất lượng và thiên lệch, dữ liệu nhạy cảm, retention, nhà cung cấp, cách xóa và rủi ro mô hình ghi nhớ. Ưu tiên dữ liệu tổng hợp/synthetic hoặc tập đã tuyển chọn phù hợp.

### Tình huống D — Canary xuất hiện trong exception

Test cho thấy prompt canary không ở application log nhưng xuất hiện trong stack trace gửi tới crash reporting vendor.

**Câu hỏi:** có thể đóng finding vì logger chính đã sạch không?

*Gợi ý:* không. Exception/crash reporting là một sink khác. Cần sửa error handling/SDK, kiểm tra các bản sao và quyền đọc phía vendor, sau đó chạy hồi quy ở nhánh lỗi.

## 19. Checklist trước khi bật hoặc thay đổi model request logging

- [ ] Mục đích của từng loại log (vận hành, bảo mật, audit, evaluation, training) được phân tách.
- [ ] Đã kiểm tra prompt, response, hội thoại, file, tool input/output và metadata về dữ liệu cá nhân/bí mật.
- [ ] Có hợp đồng field tối thiểu; metadata-only được ưu tiên khi đáp ứng nhu cầu.
- [ ] Không ghi raw request/response mặc định trong logger, middleware, SDK debug, trace, crash report hoặc retry.
- [ ] Redaction/minimization diễn ra trước điểm ghi và được kiểm thử với dữ liệu giả/canary.
- [ ] Response, RAG context, memory, tool output và dữ liệu đa phương thức được đánh giá riêng.
- [ ] Quyền đọc, tìm kiếm, export và chia sẻ log theo nhiệm vụ; hành động truy cập log nhạy cảm được audit.
- [ ] Provider và subprocessor được rà soát về dữ liệu nhận, purpose, retention, telemetry, human access và điều kiện xóa.
- [ ] Log có owner, phân loại, retention, backup/lifecycle và quy trình xử lý ngoại lệ.
- [ ] Quy trình quyền của chủ thể dữ liệu bao phủ application log, trace, evaluation dataset và bên nhận theo phạm vi.
- [ ] Mọi ngoại lệ content logging có người phê duyệt, trường dữ liệu, thời hạn và điều kiện kết thúc.
- [ ] Các ca test thành công, lỗi, timeout, retry, tool call, provider route và crash reporter đều được kiểm tra.
- [ ] Khi thay model, SDK, gateway, middleware hoặc provider, data flow và logging policy được rà soát lại.
- [ ] Kết luận kiểm thử ghi rõ phạm vi đã kiểm tra, sink chưa bao phủ và giới hạn của canary/redaction.
- [ ] Sự cố lộ log có quy trình giới hạn truy cập, bảo toàn chứng cứ, đánh giá ảnh hưởng và thông báo theo quy định áp dụng.

**Ghi nhớ:** log request của mô hình có thể chứa gần như toàn bộ thông tin mà AI nhìn thấy, kể cả dữ liệu do công cụ và tài liệu truy xuất bổ sung. Thiết kế tốt bắt đầu bằng câu hỏi **“cần biết gì để vận hành và bảo vệ hệ thống?”**, ưu tiên metadata tối thiểu, chỉ giữ nội dung khi có mục đích và ngoại lệ được kiểm soát, đồng thời quản trị mọi bản sao, người nhận và thời hạn. Nhờ đó, logging hỗ trợ độ tin cậy và an toàn của AI mà không trở thành một nguồn xử lý dữ liệu cá nhân vượt mục đích.
