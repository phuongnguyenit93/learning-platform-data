# Che dữ liệu trong prompt, input và output

Prompt, phản hồi model và kết quả công cụ có thể mang thông tin cá nhân, tài liệu nội bộ hoặc credential. Khi bật quan sát ứng dụng AI, những dữ liệu này có thể đi qua nhiều nhánh: request gửi model, span telemetry, logs, đánh giá chất lượng và dataset phục vụ thí nghiệm. Che ở một màn hình không chứng minh đã kiểm soát mọi bản sao.

Bài học thuộc chương **Quan sát ứng dụng AI**, hướng dẫn thiết kế việc giảm thu thập và redaction cho Datadog Agent Observability. Nội dung phân biệt xử lý trước khi emit span, Sensitive Data Scanner, quyền truy cập, dữ liệu multimodal và ranh giới với payload gửi model. Mọi dữ liệu, marker, code và tình huống đều tự dựng cho lab. Bài viết không đọc secret thật, không chạy SDK/model và không thay đổi chính sách dữ liệu bên ngoài.

## 1. Xác định dữ liệu cần bảo vệ và nơi nó đi tới

Bắt đầu bằng câu hỏi cụ thể: không muốn nội dung rời process, không muốn lưu raw content vào telemetry, hay chỉ muốn một nhóm người được xem? Ba mục tiêu cần các control khác nhau.

| Dữ liệu | Vị trí có thể chứa bản sao |
| --- | --- |
| Câu hỏi người dùng | Request body, prompt messages, root span, logs |
| Tài liệu retrieval | Context gửi model, retrieval span, tool output |
| Kết quả model | Response stream, LLM span, log, feedback |
| Tool arguments/results | Tool span, API call, lỗi, trace của service khác |
| Secret | Headers, query string, exception message, metadata |
| Ảnh/audio/tệp | Message parts, transcript, nội dung inline hoặc tham chiếu |

Các vị trí trên là inventory để kiểm tra, không khẳng định mọi integration tự thu tất cả chúng. Quyền và schema thực tế tùy SDK, framework, đường gửi dữ liệu và cấu hình.

Đặt owner cho dữ liệu và mục đích quan sát. Nếu chỉ cần latency, lỗi và tokens của một cohort, không mặc định phải lưu toàn bộ hội thoại để đạt mục tiêu đó.

## 2. Tách payload ứng dụng khỏi payload quan sát

```mermaid
flowchart LR
    U[Input ứng dụng] --> APP[Xử lý nghiệp vụ]
    APP --> MP[Payload gửi model hoặc tool]
    APP --> TC[Bản dữ liệu dành cho telemetry]
    TC --> PRE[Giảm dữ liệu hoặc redact trước emit]
    PRE --> DD[Agent Observability]
    DD --> ACL[Quyền truy cập và dữ liệu được lưu]
    MP --> RES[Model hoặc tool xử lý]
    RES --> APP
```

Sơ đồ tách hai đường dữ liệu. Redact một span không tự chứng minh request gửi provider đã được redact. Ngược lại, gửi model một nội dung đã giảm nhạy cảm không bảo đảm ứng dụng không log input gốc ở bước trước.

Nếu mục tiêu là bảo vệ nội dung trước khi gửi model, cần control trong đường request đó và sử dụng chính dữ liệu đã được xử lý. Nếu mục tiêu là không gửi raw content tới Datadog, cần kiểm soát bản telemetry trước ranh giới tương ứng.

Không sửa dữ liệu nghiệp vụ của ứng dụng một cách ngoài chủ đích chỉ vì đang thêm observability. Giữ bản dữ liệu phục vụ quan sát và ranh giới xử lý rõ, đặc biệt khi ứng dụng dùng lại các object input/output giữa nhiều bước.

## 3. Bốn lớp control giải quyết bốn việc

| Lớp | Mục tiêu | Giới hạn cần giữ rõ |
| --- | --- | --- |
| Không thu hoặc chỉ cho phép metadata | Giảm dữ liệu ngay từ thiết kế | Chưa xử lý các nhánh log/error khác |
| Redact/filter trước emit | Sửa hoặc bỏ payload telemetry trước khi gửi | Chỉ bao phủ span/field/đường đã được cấu hình |
| Scanner trên dữ liệu được chọn | Phát hiện và áp hành động theo rules | Không tự nhận ra mọi bí mật/ngữ cảnh |
| Access control và retention | Giới hạn ai xem, lưu trong bao lâu | Không thay thế việc giảm nội dung đã thu |

Datadog có span processors ở ứng dụng để sửa input/output hoặc ngăn emit, cùng Sensitive Data Scanner và Data Access Control cho Agent Observability. Xem [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Chọn lớp theo yêu cầu. Nếu raw content không được rời môi trường, cần chứng minh control trước ranh giới đó; không dùng ảnh UI đã che làm bằng chứng nội dung chưa từng được gửi.

Khi kết hợp nhiều lớp, ghi vai trò và thứ tự. Hai control cùng tồn tại không có nghĩa mọi field tự đi qua cả hai, nhất là khi có pipeline khác cho logs, APM hoặc HTTP API.

## 4. Phân loại trước khi viết regex

Một policy tự dựng cho lab:

```text
Luôn loại khỏi telemetry:
  API key, password, authorization/cookie và secret của công cụ

Mặc định không thu raw content:
  User prompt, tài liệu riêng, tool args/results có thể chứa dữ liệu người thật

Có thể giữ theo mục đích:
  Model/provider, duration, trạng thái lỗi đã giảm nhạy cảm, usage thực
  Version ứng dụng/prompt/knowledge và nhãn policy ổn định

Được dùng trong lab:
  Nội dung giả đủ để kiểm tra cơ chế và đánh giá tradeoff
```

Đây là policy minh họa, không phải mặc định Datadog hoặc một quy định pháp lý. Mỗi tổ chức cần xác định dữ liệu và mức thu phù hợp với ứng dụng thực của mình.

Ưu tiên field allowlist khi schema rõ. Nếu biết `access_token` luôn là secret, không cần chờ regex đoán hình thức của giá trị. Với văn bản tự do, detection theo pattern có thể bổ sung nhưng không thay thế việc biết nguồn dữ liệu.

Một email, mã đơn hàng hoặc ID nội bộ có thể nhạy cảm theo ngữ cảnh. Đừng chỉ bảo vệ những chuỗi trông như mật khẩu rồi xem phần còn lại là dữ liệu công khai.

## 5. Chọn hành động theo điều còn cần để điều tra

| Hành động thiết kế | Ví dụ đầu ra giả | Tradeoff |
| --- | --- | --- |
| Bỏ hẳn nội dung | Không ghi field hoặc không emit span theo policy | Mất một phần khả năng điều tra |
| Redact toàn bộ giá trị | `[REDACTED]` | Giữ vị trí nhưng mất ngữ nghĩa chi tiết |
| Redact một phần | Chỉ giữ phần được policy cho phép | Phần còn lại vẫn có thể nhận diện |
| Thay ID bằng định danh giả | `subject_lab_01` | Cần quản lý cách nối và phạm vi |
| Chỉ giữ cấu trúc/số đếm | Role, số tool calls hoặc kích thước | Không kiểm tra được đầy đủ nội dung câu trả lời |

“Che” trong bài là khái niệm chung. Tên thao tác **Mask** ở một sản phẩm cụ thể có semantics khác redaction; không dùng hai từ như thể đều khôi phục được dữ liệu hoặc đều được hỗ trợ ở mọi nguồn.

Plain hash không tự làm dữ liệu ẩn danh tuyệt đối. Giá trị ít khả năng, ID theo tập nhỏ hoặc một định danh ổn định có thể còn bị suy đoán hoặc liên kết. Nếu cần pseudonymous ID có kiểm soát, thiết kế cơ chế phía ứng dụng được owner chấp thuận, không mặc định mọi hash scanner tương đương một cơ chế bảo vệ định danh đã được thiết kế riêng.

Đối với credential, ưu tiên loại bỏ thay vì giữ một phần hoặc dùng hash làm nhãn debug. Không cần phần đầu/cuối API key để theo dõi version credential nếu đã có metadata quản lý phù hợp.

## 6. Span processor sửa bản dữ liệu telemetry trước khi emit

SDK Agent Observability cho phép processor nhận span, sửa input/output rồi trả lại span, hoặc trả `None`/`null` để không emit span. Có thể dùng tags để chọn điều kiện. Xem [SDK Reference: Span Processing](https://docs.datadoghq.com/llm_observability/instrument/sdk/#span-processing).

Các quyết định cần có trước khi triển khai:

1. Processor áp cho app/process và span kinds nào.
2. Schema input/output của từng kind và SDK version.
3. Khi gặp field hoặc kiểu dữ liệu chưa biết, giữ, sửa hay bỏ gì.
4. Metadata, tags, tên span, lỗi và media được kiểm soát ở đâu.
5. Khi processor không chạy hoặc có lỗi, đường emit thực tế có hành vi nào.

Không mặc định một processor cho LLM text messages sẽ xử lý đúng retrieval documents, tool JSON và audio/image parts. Bỏ qua schema lạ có thể làm mất lớp bảo vệ ở đúng lúc integration được nâng cấp.

Không hứa SDK tự mặc định “fail closed” khi processor ném exception nếu chưa kiểm chứng hành vi phiên bản đang dùng. Policy của ứng dụng cần được thể hiện và kiểm tra trong lab.

## 7. Ví dụ processor lab chỉ chấp nhận text messages đơn giản

Code Python sau minh họa policy hẹp cho lab có SDK tương thích đã được khởi tạo. Nó chỉ cho emit spans gắn tag policy đúng và có input/output dạng list các message chỉ gồm `role`, `content` là text. Trường hợp khác bị bỏ span trong ví dụ, không được ngầm giữ raw content.

```python
from ddtrace.llmobs import LLMObs


def redact_lab_text_span(span):
    if span.get_tag("lab_capture_policy") != "redact_text":
        return None

    allowed_roles = {"user", "assistant", "system", "tool"}
    for messages in (span.input, span.output):
        if not isinstance(messages, list):
            return None
        for message in messages:
            if not isinstance(message, dict):
                return None
            if set(message) != {"role", "content"}:
                return None
            if not isinstance(message["role"], str):
                return None
            if message["role"] not in allowed_roles:
                return None
            if not isinstance(message["content"], str):
                return None
            message["content"] = "[REDACTED]"
    return span


# Chỉ đăng ký trong process lab có policy đã được chuẩn bị.
LLMObs.register_processor(redact_lab_text_span)
```

Các spans lab được chọn cần mang `lab_capture_policy=redact_text` theo cách annotate được SDK hỗ trợ. Code không thực hiện lời gọi model và chưa được chạy trong bài này.

Đây không phải bộ lọc production hoàn chỉnh: nó không scrub error, tags, metadata hoặc các đường log/APM khác; những dữ liệu đó phải đã đáp ứng policy lab riêng. Nó cũng bỏ toàn bộ spans không được chọn hoặc có schema ngoài phạm vi, nên có thể làm mất cấu trúc trace. Không copy vào process đang phục vụ thật rồi kỳ vọng độ phủ quan sát không đổi.

Mục tiêu ví dụ là thấy rõ lựa chọn dữ liệu được phép, thay nội dung và bỏ trường hợp không hỗ trợ. Trước khi dùng thực, đối chiếu kiểu span với SDK, kiểm chứng dữ liệu thực emit và thiết kế riêng cho những kind cần giữ.

## 8. Đi hết cây trace, không chỉ LLM span cuối

Một user input có thể xuất hiện ở root workflow, LLM input, retrieval query và tool arguments. Output có thể được ghi ở cả LLM span và root response. Che bản cuối không loại các bản còn lại.

Lập bảng cho đường dữ liệu cụ thể:

| Span hoặc nguồn | Field cần kiểm tra | Mục tiêu |
| --- | --- | --- |
| Agent/workflow root | Input/output và metadata | Không giữ hội thoại gốc ngoài phạm vi |
| LLM | Messages, prompt variables, completion | Áp policy cho cả input lẫn output |
| Retrieval | Query và nội dung/tên tài liệu | Không thu nguồn riêng ngoài mục đích |
| Tool | Arguments, results, nested JSON | Kiểm soát dữ liệu từ công cụ và caller |
| Error | Message, traceback và response provider | Tránh lặp lại input hoặc credential |
| Logs/APM | Payload và thuộc tính tương ứng | Không để nhánh khác giữ raw content |

Không cần giữ nguyên toàn bộ nội dung ở mỗi node để hiểu thời gian. Có thể giữ tên thao tác, status, duration, model/provider, usage thực và một nhãn policy ổn định.

Nếu dùng nhiều đường SDK, OpenTelemetry hoặc HTTP API, kiểm tra control trên từng đường. Processor đăng ký trong một SDK không tự áp cho payload do code khác gửi trực tiếp hoặc cho log của service downstream.

Một thay đổi instrumentation có thể bổ sung span hoặc field mới. Xem nó như thay đổi độ phủ dữ liệu: cập nhật inventory và kiểm chứng lại policy trước khi mở rộng traffic.

## 9. Sensitive Data Scanner của Agent Observability

Agent Observability có cấu hình scanning được quản lý riêng trong Sensitive Data Scanner, với rules có thể chỉnh theo nguồn này. Các hành động được hỗ trợ gồm **Redact**, **Partially Redact** và **Hash**; **Mask** không hỗ trợ cho Agent Observability theo bảng sản phẩm hiện hành. Xem [Sensitive Data Scanner](https://docs.datadoghq.com/security/sensitive_data_scanner/).

Điều đó có nghĩa không thiết kế quy trình “unmask prompt gốc” dựa vào khả năng Mask của logs/APM/RUM rồi áp sang Agent Observability. Kiểm tra đúng action và đúng nguồn dữ liệu của rule đang cấu hình.

Một quy trình thiết kế trong lab:

1. Chọn dữ liệu Agent Observability của app lab và xác định rule cần kiểm tra.
2. Dùng library rule phù hợp hoặc custom pattern cho marker giả theo mục tiêu.
3. Chọn hành động và replacement text được policy cho phép.
4. Kiểm chứng trường hợp match, không match, nhiều lần xuất hiện và schema khác nhau.
5. Đối chiếu kết quả thực trước khi mở rộng phạm vi.

Library rule không tự hiểu mọi ID nội bộ hoặc mọi cách diễn đạt dữ liệu riêng. Custom regex quá rộng cũng có thể che nhầm nội dung quan trọng hoặc làm phép đánh giá mất dữ kiện.

Nếu yêu cầu dữ liệu không được rời process/hạ tầng, cần xác nhận điểm thực thi control và dữ liệu trước ranh giới. Việc thấy scanner đã thay nội dung trong kết quả không đủ để chứng minh raw payload chưa từng đi qua đường truyền trước đó.

## 10. Phát hiện khác với hành động thay dữ liệu

Một finding nói hệ thống nhận diện dấu hiệu theo rule. Hành động redact/hash nói dữ liệu được xử lý theo cấu hình. Một nhãn sensitive trên evaluator không tự chứng minh field đã được sửa ở mọi nơi.

Khi kiểm tra cấu hình, ghi cả hai:

```text
Rule: Nhận diện marker hoặc loại dữ liệu nào?
Scope: App/span/field nào thực sự đi qua rule?
Action: Chỉ phát hiện, thay toàn bộ, thay một phần hay hash?
Result: Dữ liệu đầu ra thực còn gì?
Exceptions: Trường nào không thuộc phạm vi hoặc chưa hỗ trợ?
```

Không đưa nguyên giá trị match vào thông báo để chứng minh scanner phát hiện được nó. Có thể ghi loại finding, tên rule, policy version và link kết quả theo quyền phù hợp mà không copy nội dung nhạy cảm.

Với kiểm tra phát hiện dùng sampling hoặc một tập spans được chọn, không suy rằng mọi input của mọi request đã được bảo vệ. Độ phủ detection và độ phủ transformation phải được đánh giá theo control thực đang dùng.

Các thay đổi rule cần xét tác dụng lên dữ liệu mới và dữ liệu đã lưu. Không hứa cấu hình mới sẽ xử lý hồi tố mọi bản sao cũ nếu sản phẩm/workflow chưa xác nhận điều đó.

## 11. Nếu dùng AI Gateway, capture mode có phạm vi riêng

AI Gateway có **Metadata only** và **Full capture** cho nội dung ghi vào Agent Observability. Metadata only không ghi prompt/response text; các capture items tùy chọn thêm cấu trúc hoặc số đếm. Full capture bổ sung nội dung theo khả năng hỗ trợ. Xem [Security and Data Capture in AI Gateway](https://docs.datadoghq.com/ai_gateway/security/).

Đây là control của AI Gateway, không phải biến môi trường chung làm mọi SDK Agent Observability ngừng thu nội dung. Tính năng và quyền cần được đối chiếu với trạng thái hỗ trợ/site hiện có; không cần đưa thêm Gateway chỉ để áp một policy SDK đang giải quyết được yêu cầu.

Metadata only cũng không đồng nghĩa mọi field còn lại vô hại. Tài liệu nêu tags, email caller và lỗi provider vẫn có thể được ghi theo đường này. Không đưa raw prompt/secret vào custom tags rồi kỳ vọng tên mode sẽ loại chúng.

Giữ defaults và overrides được quản lý rõ. Một override Full capture cho app thử nghiệm có thể làm phạm vi nội dung thay đổi dù phần code ứng dụng không đổi. Người có quyền sửa capture policy và người xem dữ liệu cần nằm trong thiết kế quyền đã xác định.

Control capture quyết định điều gì được ghi. Nó không tự quyết định ai được đọc nội dung đã ghi; quyền truy cập dữ liệu là lớp riêng.

## 12. Che telemetry không tự che nội dung gửi model

Nếu mục tiêu là không gửi dữ liệu nhạy cảm cho provider hoặc tool, cần biến đổi request ở đường nghiệp vụ và dùng kết quả biến đổi cho lời gọi tiếp theo. Không suy từ trace đã redact rằng request model ban đầu cũng đã được sửa.

Datadog AI Guard phân biệt automatic integrations báo findings với đường SDK/API trực tiếp trả nội dung đã redact để ứng dụng sử dụng. Xem [AI Guard: Redact Sensitive Data](https://docs.datadoghq.com/security/ai_guard/sensitive_data_redaction/). Đây là cơ chế có điều kiện hỗ trợ riêng, không phải tác dụng mặc định của span processor.

Ví dụ tư duy:

```text
Mục tiêu A: Không lưu raw prompt trong telemetry
  -> Kiểm soát bản span/export và mọi nhánh quan sát liên quan

Mục tiêu B: Không gửi raw prompt cho model
  -> Kiểm soát payload gọi model và trạng thái hội thoại dùng ở lượt sau
```

Nếu chỉ xử lý lượt mới nhưng ứng dụng giữ input gốc trong lịch sử rồi gửi lại ở lượt tiếp theo, mục tiêu B chưa được đáp ứng. Nếu chỉ sửa model payload nhưng debug log còn bản gốc, mục tiêu A cũng có thể chưa đạt.

Bài học không triển khai guardrail runtime hoặc sửa logic ứng dụng. Nó chỉ yêu cầu mô tả đúng ranh giới khi thiết kế chính sách che dữ liệu và bằng chứng cần kiểm tra.

## 13. Tool data, retrieval và prompt templates có thể mang nội dung ngoài dự kiến

Tool output thường là JSON hoặc văn bản từ hệ thống khác. Một tool chỉ đọc vẫn có thể trả thông tin cá nhân hoặc secret bị đưa nhầm vào response. Retrieval có thể kéo cả đoạn tài liệu không cần cho câu hỏi.

Ưu tiên chọn trường và lượng dữ liệu cần đưa vào telemetry. Nếu chỉ cần biết tool trả bao nhiêu kết quả và status gì, đừng lưu toàn bộ object theo thói quen debug.

Với prompt templates, phân biệt template tĩnh và variables runtime. Lưu prompt version giúp so thay đổi, nhưng không thay thế policy cho các values điền vào template. Tên template cũng không nên chứa dữ liệu người dùng.

Một policy theo field có thể là:

```text
Tool result:
  Giữ status và count của tập kết quả giả
  Không giữ access_token, cookie, raw customer object

Retrieval:
  Giữ knowledge version và số tài liệu được chọn
  Chỉ thu excerpt khi nguồn và mục đích đã được phép

Prompt:
  Giữ template/version metadata cần thiết
  Variables runtime được giảm dữ liệu theo policy riêng
```

Không gán ý nghĩa “an toàn” cho content chỉ vì nó do tool hoặc tài liệu nội bộ trả về. Chọn theo dữ liệu và quyền, không theo việc nó xuất hiện trước hay sau lời gọi model.

## 14. Multimodal và dữ liệu cấu trúc cần policy khác text phẳng

Agent Observability có hỗ trợ images/audio trên messages theo SDK/integration. Xem [Multimodal Support](https://docs.datadoghq.com/llm_observability/instrument/multimodal/). Một processor chỉ thay chuỗi `content` không tự xử lý media, content blocks hoặc transcript ở field khác.

Base64 là encoding, không phải encryption hoặc redaction. Tệp ảnh chụp màn hình có thể chứa thông tin riêng; audio có thể chứa lời nói và định danh; URL media có thể có query hoặc credential ngắn hạn.

Không mặc định regex cho text sẽ nhận diện nội dung bên trong ảnh/audio. Xác định loại media, các bản transcript, message parts, tham chiếu URL và payload inline nào được thu ở đường hiện có.

Với dữ liệu cấu trúc, xét nested fields và các giá trị được serialize thành chuỗi JSON. Một rule chỉ nhìn `email` ở cấp đầu không bảo vệ trường tương tự nằm trong object con hoặc một tool error string.

Khi chưa có bộ xử lý phù hợp cho một loại payload, chọn không thu hoặc bỏ span theo policy đã thống nhất thay vì giữ nguyên để tiện xem sau. Ghi rõ tác động mất dữ liệu để đội điều tra hiểu giới hạn.

## 15. Thiết kế rules và kiểm tra các trường hợp biên

Một rule có ích phải có phạm vi, hành động và cách chứng minh kết quả. “Che email” còn thiếu thông tin nếu chưa biết rule nhìn vào messages hay cả metadata, xử lý input/output nào và áp dụng trên đường thu nào.

Dùng mẫu thiết kế sau cho từng loại dữ liệu:

| Câu hỏi | Ví dụ policy cho lab |
|---|---|
| Vì sao cần kiểm soát? | Nội dung hỗ trợ khách hàng có thể chứa định danh |
| Field nào được phép thu? | Chỉ text messages có schema đã xác định |
| Phạm vi nào? | Ứng dụng lab, cả input và output của các kind được hỗ trợ |
| Hành động nào? | Thay toàn bộ message bằng marker cố định |
| Không nhận diện được schema thì sao? | Không emit span theo policy lab |
| Ai chịu trách nhiệm? | Người sở hữu đường instrumentation và người duyệt policy dữ liệu |
| Kiểm chứng ở đâu? | Payload sau processor, span đã thu và các nhánh logs độc lập |

Thay toàn bộ message giảm khả năng lộ dữ liệu qua phần text đó nhưng cũng giảm giá trị điều tra. Redaction từng đoạn có thể giữ ngữ cảnh tốt hơn; đổi lại, nó phụ thuộc vào chất lượng nhận diện và vị trí xuất hiện dữ liệu. Lựa chọn phải xuất phát từ mục đích sử dụng đã được chấp nhận.

Với rule dựa trên pattern, dùng nhiều dạng fixture: viết hoa/thường, dấu cách, ký tự Unicode, xuống dòng, JSON được escape và nội dung nằm trong error string. Một pattern khớp chuỗi mẫu không chứng minh đã bao phủ mọi cách biểu diễn.

Nếu rule xóa quá rộng, thông tin kỹ thuật có thể biến mất; nếu quá hẹp, dữ liệu có thể còn sót. Không sửa bằng cách thêm hàng loạt ngoại lệ chưa có mục đích rõ. Ghi lại trường hợp được chấp nhận và trường hợp chưa hỗ trợ để tránh biến một rule ngắn thành cam kết “lọc mọi dữ liệu nhạy cảm”.

Với partial redaction, xem lại phần còn hiển thị có cần thiết cho công việc hay không. Giữ vài ký tự để so sánh không tự làm một giá trị mất khả năng định danh khi ghép cùng thời gian, tên dịch vụ hoặc thông tin khác.

## 16. Kiểm chứng bằng marker giả ở cả hai phía của ranh giới

Dùng dữ liệu tự dựng, có marker riêng cho từng vị trí. Không đưa credential hoặc dữ liệu người dùng thật vào hệ thống chỉ để thử khả năng che.

Ví dụ bộ fixture:

```text
Input user message:    LAB_PRIVATE_INPUT_007
Output assistant:     LAB_PRIVATE_OUTPUT_007
Tool result:          LAB_PRIVATE_TOOL_007
Retrieval excerpt:    LAB_PRIVATE_DOCUMENT_007
Error string:         LAB_PRIVATE_ERROR_007
Metadata value:       LAB_PRIVATE_METADATA_007
Fake email:           person-lab@example.invalid
```

Các marker này không tự khớp mọi thư viện detector có sẵn. Nếu kiểm tra một scanner cụ thể, cấu hình rule lab nhận diện marker hoặc dùng mẫu giả phù hợp với loại detector theo hướng dẫn của nhà cung cấp. Không coi “scanner không phát hiện marker tùy ý” là bằng chứng hệ thống hoạt động sai hoặc dữ liệu đã an toàn.

Chọn kết quả kỳ vọng trước khi thử:

| Tình huống | Kết quả kỳ vọng theo policy ví dụ |
|---|---|
| Text input thuộc phạm vi processor | Nội dung bị thay bằng marker redaction |
| Text output thuộc phạm vi processor | Nội dung bị thay bằng marker redaction |
| Message có content blocks chưa hỗ trợ | Span không emit theo policy lab |
| Marker nằm trong tool span ở process khác | Được kiểm tra bằng control của đường đó |
| Marker nằm trong metadata chưa có bộ lọc | Fixture phải bị chặn hoặc bỏ field trước khi emit |
| Log độc lập chứa marker | Được xử lý bởi policy logs riêng |
| Nội dung là mã lỗi kỹ thuật được phép | Vẫn giữ đủ thông tin cần cho điều tra |

Kiểm tra ít nhất ba điểm khi môi trường lab cho phép:

1. **Trước control:** fixture có đúng marker và đi đúng đường cần thử.
2. **Sau control, trước đường ra tương ứng:** dữ liệu được thay hoặc bị loại theo thiết kế.
3. **Sau khi thu:** các field thực thấy trong Datadog phù hợp với kết quả kỳ vọng, kể cả root, child, metadata và error.

Nếu chỉ kiểm tra giao diện, kết luận phù hợp là “không thấy marker ở những field đã kiểm tra”. Muốn khẳng định nội dung không rời ứng dụng, cần bằng chứng ở ranh giới trước khi gửi. Với cả hai loại kiểm tra, dùng dữ liệu giả để bản ghi kiểm chứng không trở thành nguồn lộ mới.

Một bản xem span rỗng chưa chứng minh nguyên nhân là redaction: có thể sai filter, sai môi trường, span không được thu hoặc chưa tới hệ thống. Dùng thông tin kỹ thuật được phép như mã chạy lab, thời điểm và policy version để phân biệt những trường hợp này.

## 17. Giữ tín hiệu vận hành và ghi rõ phần phân tích bị mất

Che nội dung làm thay đổi các câu hỏi có thể trả lời từ telemetry. Nếu mọi input/output đều bị thay, người điều tra khó tái hiện câu trả lời sai hoặc đánh giá mức độ bám sát tài liệu từ nội dung đã lưu.

Thiết kế phần metadata được phép để vẫn quan sát được hoạt động, chẳng hạn tên dịch vụ, môi trường, phiên bản triển khai, loại thao tác, trạng thái và số đo độ trễ. Chỉ giữ model/provider hoặc thông tin token/cost khi đường thu hiện có hỗ trợ và policy cho phép; không tự suy ra những số đo thiếu từ nội dung đã bị bỏ.

Không gắn prompt, tool arguments hoặc định danh người dùng vào tags để bù cho messages đã che. Cách đó chuyển nội dung sang một field khác và có thể tăng số giá trị tag cần quản lý. Cần xem xét cả ý nghĩa dữ liệu lẫn mục đích tổng hợp khi thiết kế tags.

Ví dụ phân công câu hỏi:

| Câu hỏi vận hành | Dữ liệu tối thiểu có thể hữu ích |
|---|---|
| Bản triển khai mới có tăng độ trễ không? | Phiên bản, thời gian, duration, số lượt quan sát |
| Tool nào thường lỗi? | Tên tool theo danh mục, trạng thái, nhóm lỗi được chuẩn hóa |
| Một policy mới có làm mất nhiều span không? | Policy version, số trường hợp xử lý/bỏ được đếm theo danh mục |
| Câu trả lời có tiết lộ nội dung riêng không? | Cần phương pháp đánh giá và bộ dữ liệu được phép riêng |

Các số đếm về hoạt động của bộ lọc cũng cần giảm dữ liệu: ghi “schema không hỗ trợ” hoặc “field bị bỏ”, tránh ghi lại giá trị gốc để giải thích vì sao nó bị che.

Redaction telemetry không làm số token mà model thực tế đã xử lý giảm theo. Muốn giảm lượng dữ liệu gửi model hoặc mức sử dụng, phải thay đổi payload/luồng ứng dụng phù hợp rồi đo lại. Không dùng việc input trông ngắn hơn trên màn hình làm bằng chứng chi phí model đã giảm.

## 18. Quyền truy cập, retention và các bản sao phục vụ đánh giá

Policy nội dung và quyền truy cập bổ sung cho nhau. Với dữ liệu được phép giữ, vẫn xác định nhóm nào được đọc, qua giao diện hay API nào và trong bao lâu. Datadog mô tả giới hạn theo ML application và project trong [Data Access Control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

Chọn và kiểm tra đúng ứng dụng/project khi cấu hình; không xem một tên được gõ trong tài liệu là bằng chứng restriction đã có hiệu lực. Kiểm chứng bằng danh tính lab có vai trò tương ứng, bao gồm đường API hoặc export nếu chúng thuộc quy trình sử dụng.

Khi scope có experiment chạy từ SDK, đọc phần giới hạn hiện hành của cơ chế project restriction và xác định control áp dụng cho các span đó. Không suy rộng quyền của một màn hình project sang mọi đường thu và mọi đối tượng dữ liệu.

Trace được xem để điều tra có thể được chuyển sang annotation, dataset hoặc experiment qua thao tác riêng. Trước khi đưa ví dụ vào các đối tượng này, xác định dữ liệu đã được giảm tới mức nào và liệu việc lưu cho mục đích mới có được phép. Cấu hình che mới không tự chứng minh những bản sao trước đó đã được xử lý.

Retention cũng khác nhau giữa các loại đối tượng. Tra cứu [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/) cho loại dữ liệu đang dùng và chính sách của tổ chức. Không dùng thời gian lưu trace để suy ra thời gian tồn tại của dataset, annotation hoặc tài liệu đã export.

Bản chụp màn hình, file tải về, nội dung đưa vào ticket và bản ghi thí nghiệm nằm trong phạm vi quản lý riêng của quy trình tạo chúng. Khi lập danh mục dữ liệu, ghi cả các bước chia sẻ này thay vì dừng ở cấu hình thu ban đầu.

## 19. Khi phát hiện dữ liệu đã được emit

Đặt mục tiêu thực tế: hạn chế phát sinh thêm, xác định phạm vi bản sao và chuyển việc xử lý cho đúng người có quyền. Không mở rộng quyền đọc hoặc sao chép toàn bộ payload để “tìm cho đủ”.

Một quy trình nội bộ có thể gồm:

1. Ghi nhận môi trường, đường instrumentation, thời điểm và field liên quan bằng thông tin tối thiểu.
2. Liên hệ người sở hữu để hạn chế hoặc dừng phần capture gây vấn đề theo quy trình vận hành.
3. Xác định dữ liệu nằm trong telemetry nào, có được chuyển sang dataset, export hoặc nơi chia sẻ khác không.
4. Nếu là credential thật, chuyển người sở hữu credential xử lý việc thu hồi/thay thế theo quy trình của hệ thống đó.
5. Xử lý các bản đã lưu theo quyền và chức năng thực có; không giả định đổi rule hiện tại sẽ xóa lịch sử.
6. Kiểm chứng đường thu đã sửa bằng fixture giả rồi mới ghi nhận kết quả khắc phục.

Đây là khung phối hợp, không phải lệnh thực thi xóa dữ liệu hoặc thay credential. Quyết định và thao tác cụ thể cần đúng vai trò phụ trách, công cụ và quy trình đang áp dụng.

Trong báo cáo, ưu tiên thời gian, loại field, phạm vi và mã tham chiếu được phép. Tránh dán nguyên prompt, output hoặc giá trị nhạy cảm vào ticket để mô tả sự cố. Nếu cần chứng minh một rule thất bại, dựng lại mẫu giả tương đương khi có thể.

## 20. Thay đổi policy phải đi kèm kiểm chứng đường thu

Một ứng dụng có thể thêm tool, đổi SDK, đổi provider hoặc bật loại nội dung mới. Những thay đổi này có thể làm schema khác bộ fixture trước đó. Gắn version cho policy và mô tả rõ những đường đã được kiểm chứng.

Với processor, xem hành vi thực khi callback gặp dữ liệu lạ hoặc phát sinh lỗi. Không tự đặt giả định rằng một exception luôn làm toàn bộ pipeline dừng gửi an toàn. Ví dụ ở mục 7 chỉ chủ động trả `None` cho các dạng không được hỗ trợ; nó không phải mô tả chung về xử lý mọi lỗi SDK.

Triển khai thử ở phạm vi nhỏ đã được cho phép, dùng dữ liệu giả và quan sát cả tác động mất dữ liệu. Nếu cần khôi phục sau một thay đổi lỗi, phương án dự phòng nên được quyết định trước: giảm capture, bỏ phần không hỗ trợ hoặc dùng một policy đã được chấp nhận. Không mặc định bật lại full capture chỉ để phục hồi màn hình điều tra.

Đếm các nhóm kết quả như “đã che”, “đã bỏ vì schema” và “lỗi bộ xử lý” khi có cách đo phù hợp. Các số đếm giúp thấy khoảng trống vận hành; chúng không thay thế việc kiểm tra payload và không chứng minh mọi loại dữ liệu đều được nhận diện.

Đối với scanner phía dịch vụ, theo dõi phạm vi rule đang bật, quyền chỉnh sửa và các thay đổi cấu hình. Một giai đoạn không có finding có thể do không có dữ liệu phù hợp hoặc do thiếu độ bao phủ; cần diễn giải cùng thông tin thu thập thực tế.

## 21. Bài thực hành với dữ liệu tự dựng

Bài thực hành dưới đây là thiết kế để người học áp dụng trong lab đã được cấp phép. Nội dung này không ghi nhận SDK, scanner hoặc model đã được chạy trong quá trình soạn bài.

**Bước 1 — Vẽ đường dữ liệu.** Chọn một ứng dụng lab có một lời gọi model và một tool trả object giả. Tách rõ payload gửi model, span, log và dữ liệu có thể chuyển sang đánh giá. Đánh dấu process và cơ chế thu của mỗi nhánh.

**Bước 2 — Lập policy.** Chọn text messages nào được thay toàn bộ, metadata nào được phép và loại payload nào phải bỏ. Viết kết quả kỳ vọng cho cả input, output, tool, error và nested fields.

**Bước 3 — Chuẩn bị fixtures.** Dùng các marker giả riêng biệt ở mục 16 và thêm một mẫu kỹ thuật được phép giữ. Nếu chọn thử scanner, bảo đảm rule lab được thiết kế để khớp marker đó.

**Bước 4 — Chọn control đúng đường.** Chỉ dùng span processor, scanner hoặc capture mode phù hợp với cách tích hợp hiện có. Nếu không dùng AI Gateway, không thêm nó chỉ để có một tùy chọn che nội dung. Nếu không có quyền cấu hình scanner, ghi rõ phần đó chưa được kiểm chứng.

**Bước 5 — Quan sát kết quả.** Theo dõi một lần chạy lab bằng thông tin kỹ thuật được phép. Kiểm tra trước/sau control tại ranh giới cần chứng minh và những field thực thu trong Datadog. Không đưa dữ liệu thật vào phép thử.

**Bước 6 — Ghi giới hạn.** Nêu rõ các span kind, process, media, logs hoặc đường API chưa được thử. Với control thay đổi payload ứng dụng, kiểm tra riêng nội dung thực chuyển cho model; không dùng kết quả trên màn hình telemetry thay cho bước này.

Một kết quả đủ cụ thể có dạng: “Trong lần chạy lab X, processor Y thay input/output text của các span thuộc policy Z; marker tool trong process khác được xử lý bởi control T. Media chưa được thu trong bài thử.” Tránh kết luận bao trùm “hệ thống không còn dữ liệu nhạy cảm” từ một phép thử có phạm vi nhỏ.

## 22. Mẫu bàn giao policy và bằng chứng

```text
Ứng dụng/môi trường:
Người sở hữu đường thu:
Mục đích quan sát cần giữ:
Policy version:

Đường thu và vị trí control:
Span kind/schema đã hỗ trợ:
Input/output/metadata/error được phép:
Hành động với payload không hỗ trợ:
Phạm vi scanner hoặc capture mode nếu có:

Bộ fixture giả và kết quả kỳ vọng:
Điểm kiểm chứng trước khi gửi:
Điểm kiểm chứng sau khi thu:
Kết quả thực hiện, chưa thực hiện và giới hạn:

Phạm vi quyền truy cập:
Retention theo loại đối tượng:
Dataset/export/bản sao cần quản lý:
Người xử lý khi phát hiện dữ liệu ngoài policy:
```

Bảo vệ dữ liệu trong ứng dụng AI cần một quyết định rõ cho từng nhánh dữ liệu: nội dung nào được gửi để ứng dụng hoạt động, nội dung nào được phép quan sát và nội dung nào được phép giữ lại để đánh giá. Chọn control theo vị trí cần bảo vệ, kiểm chứng bằng dữ liệu giả tại đúng ranh giới và ghi rõ các đường chưa bao phủ. Nhờ đó, nhóm vận hành vẫn giữ được tín hiệu cần thiết mà không biến việc bật quan sát thành mặc định lưu mọi prompt và output.
