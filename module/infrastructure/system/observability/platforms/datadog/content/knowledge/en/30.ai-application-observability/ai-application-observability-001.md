# Agent Observability cho ứng dụng LLM và tác nhân AI

Một ứng dụng AI có thể trả HTTP 200 trong khi câu trả lời sai tài liệu, gọi công cụ không cần thiết hoặc dùng nhiều token hơn dự kiến. Một agent cũng có thể hoàn tất lời gọi model nhưng lặp lại cùng thao tác, không đạt mục tiêu của người dùng. Theo dõi ứng dụng này cần nhìn cả đường xử lý, chi phí và chất lượng kết quả.

Bài học thuộc chương **Quan sát ứng dụng AI**, giới thiệu Datadog Agent Observability cho ứng dụng LLM, workflow có mô hình và tác nhân AI. Nội dung nối các khái niệm trace/span với metrics, logs, APM, đánh giá chất lượng và quản lý dữ liệu thu thập. Các ứng dụng, model, tình huống và số liệu trong bài là ví dụ tự dựng. Bài viết không gọi model, không chạy SDK, không gửi prompt hoặc telemetry tới dịch vụ bên ngoài.

## 1. Agent Observability là gì trong Datadog

Tài liệu hiện hành dùng tên **Agent Observability** cho khả năng theo dõi, điều tra và đánh giá ứng dụng LLM cùng agent workflows. Nhiều đường dẫn tài liệu và tên API/SDK vẫn chứa `llm_observability` hoặc `LLMObs`. Xem [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/).

“Agent” trong tên sản phẩm không đồng nghĩa với **Datadog Agent**, thành phần thu thập telemetry được triển khai trên hạ tầng. Một bên nói về quan sát ứng dụng AI; bên kia là một thành phần trong kiến trúc thu nhận dữ liệu.

Ứng dụng AI được quan sát có thể là chatbot, trợ lý tìm kiếm tài liệu, workflow RAG hoặc agent quyết định gọi công cụ. Mức dữ liệu thấy được phụ thuộc instrumentation, framework, SDK và đường gửi dữ liệu đã cấu hình.

Trace không phải cửa sổ nhìn đầy đủ vào mọi hoạt động bên trong model. Nó ghi các thao tác và dữ liệu mà integration hoặc ứng dụng cung cấp, chẳng hạn model call, tool call, input/output được phép thu và kết quả xử lý. Không coi một cây span là bản ghi toàn bộ suy nghĩ nội bộ của LLM.

## 2. Những câu hỏi APM truyền thống chưa đủ để trả lời

APM, logs và metrics hạ tầng vẫn hữu ích: request có lỗi không, database chậm ở đâu, tài nguyên có cạn không. Agent Observability thêm ngữ cảnh của các thao tác AI để nối vận hành với kết quả.

| Câu hỏi vận hành | Câu hỏi bổ sung cho ứng dụng AI |
| --- | --- |
| Request mất bao lâu? | Bao nhiêu thời gian cho retrieval, model, tool và vòng lặp? |
| Server có trả lỗi không? | Trả được câu nhưng có đáp ứng yêu cầu và dựa đúng nguồn không? |
| Có bao nhiêu request? | Một yêu cầu người dùng tạo bao nhiêu model/tool calls? |
| Tài nguyên dùng bao nhiêu? | Token và chi phí ước tính thay đổi theo model/workflow nào? |
| Deploy có hồi quy không? | Prompt, model, dữ liệu retrieval hoặc tool schema nào đổi? |
| Có lỗi truy cập không? | Agent có gọi đúng công cụ trong phạm vi quyền được cấp không? |

Ví dụ, HTTP 200 và độ trễ thấp chưa chứng minh trợ lý trích đúng chính sách. Ngược lại, câu trả lời đúng nhưng mất nhiều vòng gọi model vẫn có thể không đạt ngân sách thời gian hoặc chi phí.

Tổ chức phép đo theo mục tiêu sản phẩm: người dùng muốn nhận kết quả gì, ứng dụng được phép làm gì và đội vận hành cần bằng chứng nào khi không đạt.

## 3. Mô hình một agent tra cứu tài liệu

Ví dụ lab là `lab-docs-assistant`, chỉ trả lời trên một tập tài liệu giả, không gửi email, sửa hệ thống hay thao tác tài khoản thật.

```mermaid
flowchart LR
    U[Yêu cầu từ người dùng lab] --> A[Agent điều phối]
    A --> L1[LLM chọn hướng xử lý]
    L1 --> R[Retrieval tài liệu giả]
    R --> L2[LLM tạo câu trả lời có nguồn]
    L2 --> V[Kiểm tra kết quả theo hợp đồng]
    V --> O[Trả kết quả]
    L1 -. khi cần .-> T[Tool chỉ đọc trong lab]
    T -. kết quả .-> L2
```

Một request có thể đi qua ít hoặc nhiều bước. Nếu câu hỏi đã đủ dữ liệu, agent có thể không gọi tool. Nếu cần thêm thông tin, nó có thể gọi retrieval hoặc một API đọc được phép.

Khi điều tra, cần hiểu đường đi thực của request đó: tool nào được chọn, đầu vào được kiểm soát ra sao, có retry hay fallback không và cuối cùng trả gì. Không áp một sơ đồ cố định lên mọi trace của agent có hành vi động.

Sơ đồ là kiến trúc minh họa, không phải tuyên bố mọi framework sẽ tự sinh đủ spans tương ứng. Các bước riêng của ứng dụng có thể cần manual instrumentation.

## 4. Trace và các span kinds

Datadog dùng span để biểu diễn một đơn vị công việc và trace để nhóm các thao tác xử lý một request. Các span kinds gồm LLM, Workflow, Agent, Tool, Task, Embedding và Retrieval. Xem [Agent Observability Terms and Concepts](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

| Span kind | Cách dùng trong ví dụ tự dựng |
| --- | --- |
| Agent | Lượt agent điều phối yêu cầu tra cứu |
| Workflow | Chuỗi RAG đã định trước nằm trong lượt xử lý |
| LLM | Một lần gọi model để chọn hành động hoặc tạo câu trả lời |
| Retrieval | Lấy các tài liệu liên quan từ kho kiến thức |
| Embedding | Tạo vector cho thao tác cần embedding |
| Tool | Lời gọi công cụ do agent chọn theo contract |
| Task | Một bước xử lý nội bộ như chuẩn hóa dữ liệu |

Chọn kind theo ngữ nghĩa, không chỉ theo tên hàm. Một thao tác database nội bộ hoặc bước tiền xử lý không tự trở thành LLM call. Không gắn nhãn mọi span là LLM để làm chúng xuất hiện cùng nhóm metric.

Một cấu trúc trace minh họa:

```text
agent: answer_document_question
  llm: choose_action
  workflow: retrieve_and_answer
    retrieval: fetch_lab_documents
    task: prepare_context
    llm: compose_answer
  task: validate_output_shape
```

Root cần phù hợp loại thao tác và khả năng SDK; tài liệu phân biệt kinds có thể làm root với kinds dùng làm bước con. Giữ parent-child theo thực thi thực tế, tránh tạo span tách rời khiến một workflow trông như nhiều request không liên quan.

## 5. Request, trace và session là các phạm vi khác nhau

Một cuộc hội thoại có thể gồm nhiều request và nhiều trace. Session giúp nhóm các tương tác khi ứng dụng có định danh phiên phù hợp; nó không thay thế trace ID của từng lần xử lý.

Ví dụ người dùng lab hỏi ba lượt: tìm tài liệu, yêu cầu giải thích rồi hỏi lại một ngoại lệ. Mỗi lượt có đường model/tool khác nhau, nhưng đánh giá sự nhất quán có thể cần bối cảnh cả phiên.

Định nghĩa ranh giới trước khi instrument:

```text
Một trace: Một lượt xử lý yêu cầu theo thiết kế ứng dụng
Một span: Một thao tác có tên và ranh giới thời gian rõ
Một session: Nhóm nhiều tương tác theo phiên đã được ứng dụng xác định
Một business task: Mục tiêu có thể trải qua một hoặc nhiều lượt
```

Khi chạy bất đồng bộ hoặc gọi dịch vụ khác, giữ context theo cơ chế SDK/instrumentation được hỗ trợ. Không truyền một trace ID cố định cho mọi người dùng hoặc mọi phiên.

Dùng định danh phiên đã giảm nhạy cảm, có vòng đời rõ. Không dùng email hoặc raw user prompt làm session ID, tên span hay tag metric chỉ để dễ tìm dữ liệu.

## 6. Ba chiều cần quan sát cùng nhau

| Chiều | Ví dụ tín hiệu | Điều không thể suy ra chỉ từ nó |
| --- | --- | --- |
| Vận hành | Latency, exception, timeout, tool failure | Câu trả lời đúng mục tiêu người dùng |
| Chất lượng | Đúng dữ liệu, dựa nguồn, hoàn thành nhiệm vụ | Hệ thống luôn nhanh và tiết kiệm |
| Chi phí và sử dụng | Token, model calls, tool calls, estimated cost | Chi phí thấp nghĩa là chất lượng đủ tốt |

An toàn dữ liệu và quyền thực thi cắt ngang cả ba chiều. Cần biết có nội dung nhạy cảm hoặc hành vi ngoài phạm vi không, nhưng quan sát/đánh giá không thay thế xác thực và giới hạn quyền trong ứng dụng.

Ví dụ, một tool trả lỗi nhưng agent fallback thành công là trạng thái khác với agent tuyên bố đã làm việc mà tool chưa thực hiện. Một evaluator chấm output tốt cũng chưa chứng minh một thay đổi ở hệ thống ngoài đã xảy ra.

Giữ tiêu chí đạt cụ thể: câu trả lời có nguồn hợp lệ, tool chỉ đọc đúng phạm vi, số vòng lặp có giới hạn và độ trễ trong ngân sách lab. Sau đó chọn telemetry để kiểm chứng từng tiêu chí.

## 7. Chọn đường instrumentation phù hợp

Datadog có automatic instrumentation cho thư viện/framework được hỗ trợ, SDK để bổ sung spans, OpenTelemetry theo conventions được hỗ trợ và HTTP API cho tích hợp tùy chỉnh. Xem [Agent Observability Instrumentation](https://docs.datadoghq.com/llm_observability/instrument/).

Không cần áp mọi đường cùng lúc. Nếu ứng dụng đã có một SDK hoặc pipeline phù hợp, xác định độ phủ hiện tại trước khi bổ sung một lớp khác có thể tạo dữ liệu trùng.

Ví dụ cấu hình định hướng cho lab gửi trực tiếp, chỉ là nội dung minh họa để nạp vào process phía server qua workflow cấu hình/secret hiện có:

```text
DD_LLMOBS_ENABLED=true
DD_LLMOBS_AGENTLESS_ENABLED=true
DD_LLMOBS_ML_APP=lab-docs-assistant
DD_SITE=<DATADOG_SITE_CUA_TO_CHUC>
DD_API_KEY=<NAP_TU_CO_CHE_SECRET_PHIA_SERVER>
```

Tài liệu nêu agentless gửi trực tiếp và đường qua Datadog Agent là hai cấu hình khác nhau. Các biến trên chưa tự cài/khởi tạo SDK và không chứng minh dữ liệu đã gửi thành công. Chọn đúng ngôn ngữ, startup và phiên bản theo hướng dẫn.

API key gửi telemetry là secret phía server, khác với credential gọi model và không được đưa vào frontend. Chọn site của tổ chức và kiểm tra hỗ trợ của sản phẩm tại site đó; không suy site từ vị trí địa lý người dùng.

## 8. Automatic instrumentation không bao phủ mọi logic riêng

Automatic instrumentation theo dõi những calls/frameworks được integration hỗ trợ; thao tác khác có thể cần manual spans. Xem [Automatic Instrumentation](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

Đối chiếu một request lab với kiến trúc ứng dụng:

| Thao tác dự kiến | Dữ liệu cần xác nhận trong trace |
| --- | --- |
| Root agent/workflow | Có ranh giới request và tên có ý nghĩa |
| Model invocation | Có model/provider và các số liệu thực được cung cấp |
| Retrieval tùy chỉnh | Có bước truy xuất với phạm vi dữ liệu được phép thu |
| Tool nội bộ | Có lời gọi, trạng thái và kết quả cần thiết |
| Retry/fallback | Thấy lần thử và quan hệ thực thi hợp lý |
| Bước validate kết quả | Có bằng chứng theo hợp đồng ứng dụng nếu đã instrument |

Không mặc định SDK tự biết version của kho tri thức, chính sách prompt hay tiêu chí thành công. Đó có thể là metadata và phép đánh giá phải được ứng dụng bổ sung.

Cũng tránh tạo một LLM span thủ công cho cùng model call đã được auto-instrument nếu không có mục đích rõ. Dữ liệu trùng có thể làm một request trông nhiều lần gọi hơn thực tế và làm sai cách đọc tokens, latency hoặc usage.

SDK và ngôn ngữ có độ phủ khác nhau; kiểm tra đúng phần tài liệu cho phiên bản đang dùng. Không sao chép một tính năng từ tab Python sang mọi runtime rồi cho rằng hành vi giống nhau.

## 9. Gắn định danh đủ để so sánh các lần thay đổi

Một tập metadata thiết kế cho lab có thể là:

```text
ml_app: lab-docs-assistant
service: docs-assistant-api
env: lab
version: app-v2
prompt_version: prompt-v3
knowledge_version: docs-snapshot-v5
workflow_variant: retrieve_then_answer
model_provider/model_name: Giá trị thực của lời gọi model
```

Các trường ngoài cấu hình chuẩn là nhãn thiết kế của ví dụ, không phải tất cả đều được tạo tự động. Giữ version ứng dụng, prompt, model và retrieval độc lập để biết yếu tố nào đã đổi.

Tên span nên ổn định như `retrieve_documents` hoặc `compose_answer`. Không đặt tên span bằng toàn bộ câu hỏi, nội dung tài liệu, session ID hoặc một chuỗi duy nhất cho từng request.

Không giả định mọi span tag đều có thể dùng làm tag trên mọi metric. Danh sách tags của metric được quy định riêng, với các khả năng bổ sung cho một số nhóm dữ liệu; xem [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

Khi so rollout, chọn cohort theo những dimension thực sự có sẵn. Nếu trace giữ prompt version nhưng metric không hỗ trợ dimension đó theo cách hiện tại, chọn truy vấn hoặc thiết kế thu thập phù hợp thay vì viết một metric query trông đúng nhưng không có dữ liệu.

## 10. Metrics vận hành cần đúng mẫu số

Một số metrics được Datadog cung cấp gồm:

| Metric | Ý nghĩa chính |
| --- | --- |
| `ml_obs.span` | Số spans theo kind và dimensions được hỗ trợ |
| `ml_obs.span.error` | Số lỗi trên spans |
| `ml_obs.span.duration` | Phân phối duration, đơn vị giây |
| `ml_obs.span.time_to_first_token` | Thời gian tới output đầu của streaming LLM span khi có dữ liệu hợp lệ |

Đối chiếu tên, type, đơn vị và tags trong [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/), vì số liệu ở từng span và metric tổng hợp là hai lớp dữ liệu khác nhau.

Định nghĩa tỷ lệ trước khi tạo dashboard. Ví dụ công thức logic tự dựng:

```text
Tỷ lệ lỗi của LLM calls
  = số LLM spans có lỗi trong cohort
    / số LLM spans trong cùng cohort

Tỷ lệ request không đạt mục tiêu
  = số request được đánh giá là không đạt
    / số request đã được đánh giá theo cùng tiêu chí
```

Hai tỷ lệ không tương đương. Một request có nhiều model calls; một call fail có thể được retry; một request có tất cả calls thành công vẫn có output sai.

Giữ `không có dữ liệu`, `chưa được đánh giá` và `0 lỗi` khác nhau. Trên cohort nhỏ, hiển thị số mẫu cùng tỷ lệ. Khi tính percentile, dùng phân phối phù hợp, không lấy trung bình các p95 của nhiều nhóm để gọi là p95 toàn ứng dụng.

## 11. Latency: tổng lượt xử lý, model call và streaming

Người dùng chờ câu trả lời cuối hoặc phần output hữu ích đầu tiên, còn một span chỉ đo thao tác trong ranh giới của nó. Xác định từng khoảng:

- Thời gian toàn request theo ứng dụng.
- Thời gian retrieval và từng tool call.
- Thời gian từng model invocation.
- Thời gian tới output đầu và quá trình streaming khi được đo.
- Thời gian đợi retry, backoff hoặc xử lý sau model.

TTFT ở một LLM span không tự bằng thời gian người dùng nhìn thấy chữ đầu tiên trên UI. Trước model có thể còn auth, retrieval hoặc queue; sau điểm đo có thể còn buffering và truyền dữ liệu tới frontend.

Streaming metric cần timing hợp lệ từ integration. Nếu không có mẫu, không điền 0 rồi kết luận model phản hồi ngay. Nếu provider/runtime không cung cấp usage hoặc timing cuối trong một stream bị hủy, ghi giới hạn quan sát thay vì chế tạo giá trị đầy đủ.

Khi xem waterfall, đọc đường thực thi và các nhánh song song. Hai retrieval cùng kéo dài 300 ms có thể chạy đồng thời; cộng mọi span duration sẽ làm một request trông chậm hơn thực tế.

Nếu tổng request lâu nhưng model span ngắn, kiểm tra phần ngoài model. Không nâng cấp model chỉ vì nó là thành phần AI nổi bật trong dashboard.

## 12. Token và estimated cost cần dữ liệu đúng

Datadog tính estimated cost dựa trên token counts cùng giá công khai của provider được hỗ trợ, hoặc giá trị cost do người dùng cung cấp theo cách hỗ trợ. Xem [Agent Observability Cost](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Với một request agent, tổng chi phí model có thể gồm nhiều calls: chọn hành động, xử lý tool output, tạo câu trả lời và retry. Một câu hỏi ngắn không bảo đảm tổng input nhỏ nếu lịch sử hội thoại và tài liệu retrieval được gửi lại nhiều lần.

Quan sát ít nhất model/provider thực, số calls, input/output tokens và mức độ đầy đủ của usage. Không coi token thiếu là 0. Không suy token chính xác từ số ký tự nếu provider đã có định nghĩa usage riêng.

Các nhóm cache và reasoning cần theo schema thực. Chẳng hạn reasoning tokens có thể là thành phần của output, không phải khoản luôn cộng thêm vào total một lần nữa. Chi phí ước tính cũng có thể khác hóa đơn do hợp đồng giá, dữ liệu thiếu hoặc thành phần chưa được mô hình chi phí bao phủ.

Có hai loại chi phí cần giữ riêng:

```text
Chi phí chạy ứng dụng AI
  -> model/provider, tool, retrieval và hạ tầng theo thực tế

Chi phí quan sát trên Datadog
  -> sản phẩm, dữ liệu thu nhận/lưu và chính sách gói liên quan
```

Tài liệu hiện hành nêu Agent Observability được tính theo LLM spans ingested; một workflow có thể sinh nhiều LLM spans. Xem [Agent Observability Overview](https://docs.datadoghq.com/llm_observability/). Bài học không đưa giá cụ thể hoặc coi estimated model cost là tổng hóa đơn quan sát.

## 13. Evaluations đo tiêu chí, không tạo một chân lý chung

Datadog hỗ trợ managed evaluators, code evaluators, LLM-as-a-judge, feedback và external evaluations theo khả năng hiện có. Xem [Evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/).

Chọn tiêu chí theo mục đích, ví dụ:

| Tiêu chí tự dựng | Cách kiểm tra phù hợp |
| --- | --- |
| Output đúng schema | Kiểm tra cấu trúc có đáp án xác định |
| Citation trỏ tài liệu lab hợp lệ | Đối chiếu ID nguồn được phép |
| Câu trả lời dựa đúng nội dung retrieval | Rubric đánh giá có nguồn tham chiếu |
| Tool nhận đối số trong phạm vi | Kiểm tra contract và bằng chứng lời gọi |
| Request đạt mục tiêu người dùng | Đánh giá theo kết quả cần thiết của nhiệm vụ |

Code check thích hợp cho điều kiện xác định; LLM judge hữu ích cho tiêu chí ngữ nghĩa nhưng vẫn có sai số và phụ thuộc rubric, model, dữ liệu được xem. Một score cao không tự chứng minh mọi yêu cầu đã hoàn thành.

Ghi version evaluator, tập được chọn đánh giá và phạm vi span/trace/session. Một evaluator chỉ xem câu trả lời cuối có thể thiếu bằng chứng tool đã thực hiện hành động; một evaluator xem cả trace vẫn chỉ biết dữ liệu trace được cung cấp.

Feedback người dùng là tín hiệu bổ sung, có thể thiên lệch theo ai chọn phản hồi. Giữ feedback, lỗi kỹ thuật và kết quả đánh giá tự động là các bằng chứng riêng khi phân tích.

## 14. Offline experiments và quan sát production phục vụ hai thời điểm

Offline experiments chạy workflow trên dataset và dùng evaluators để so sánh cấu hình. Quan sát production theo dõi tương tác thực trong phạm vi đã instrument và thu thập. Xem [Agent Observability Offline Experiments](https://docs.datadoghq.com/llm_observability/guide/offline_experiments/).

“Offline” trong tên thí nghiệm không có nghĩa mọi model/tool call đều diễn ra cục bộ hoặc không phát sinh chi phí. Nếu task gọi dịch vụ ngoài, nó vẫn cần quyền, dữ liệu phù hợp và ngân sách tương ứng.

Một bộ dữ liệu lab có thể gồm câu hỏi có nguồn rõ, câu thiếu dữ kiện, câu không có đáp án trong kho và trường hợp tool trả lỗi. Dùng cùng tập có version để so prompt hoặc workflow, đồng thời ghi cấu hình model và evaluator.

Production giúp phát hiện chủ đề hoặc đường đi không có trong bộ lab. Không dùng kết quả offline tốt để bỏ theo dõi production; cũng không đem raw production conversations vào dataset dùng chung mà chưa xử lý quyền và dữ liệu nhạy cảm.

Khi thay một yếu tố, đo cả chất lượng, latency và cost. Một prompt giảm tokens nhưng làm citation sai là tradeoff cần biết, không phải cải tiến chỉ vì một biểu đồ giảm.

## 15. Tình huống: trả lời nhanh nhưng không dựa đúng nguồn

Giả sử trợ lý lab nhận câu hỏi về một quy tắc có trong tài liệu giả. HTTP trả 200, trace không có exception và model span hoàn tất nhanh. Tuy nhiên, câu trả lời khẳng định một điều không xuất hiện trong nguồn.

Tìm đúng trace của lượt hỏi, rồi kiểm tra theo thứ tự:

1. Retrieval có được thực thi không, hay agent đi thẳng tới generation?
2. Các tài liệu được chọn có chứa nội dung cần thiết không?
3. Context thực được đưa vào model có tương ứng với retrieval không?
4. Câu trả lời có citation và diễn đạt dựa vào context đã cung cấp không?
5. Evaluator đang đánh giá với nguồn nào và có version/rubric phù hợp không?

Một retrieval span “thành công” có thể chỉ nói thao tác query hoàn tất. Nó không tự chứng minh tài liệu có liên quan hoặc generation đã sử dụng đúng tài liệu.

Nếu dữ liệu bị redacted nên không còn nội dung cần đánh giá, ghi giới hạn thay vì kết luận model chắc chắn đã bỏ qua context. Dùng bộ lab có dữ liệu giả đủ quan sát để kiểm chứng cơ chế.

Thay đổi đề xuất cần theo bằng chứng: sửa retrieval filter, context assembly, prompt hoặc cách xử lý thiếu nguồn. Chọn một thay đổi, chạy lại bộ câu hỏi cùng version và so cả chất lượng lẫn latency/cost trước khi quyết định áp dụng rộng.

## 16. Tình huống: agent lặp tool và chi phí tăng

Một trace lab tự dựng có đường đi:

```text
agent: find_document_answer
  llm: choose_action
  tool: search_docs
  llm: interpret_search
  tool: search_docs
  llm: interpret_search
  tool: search_docs
  llm: compose_answer
```

Không có exception, nhưng tool được gọi lại nhiều lần và model liên tục nhận context tăng. Cần phân biệt retry có chủ đích với agent lặp do không hiểu tool output hoặc điều kiện dừng.

Kiểm tra tool arguments, response shape được phép quan sát, kết quả có rỗng không, xử lý lỗi có nhất quán không và agent có biết khi nào đủ dữ liệu để trả lời không. Với nhiều agents, xem handoff hoặc orchestration có quay lại cùng nhiệm vụ thiếu tiến triển không.

Giới hạn vòng lặp, timeout hoặc quyền tool phải được thực thi trong ứng dụng theo thiết kế. Một dashboard thấy số calls tăng không tự dừng các tool calls đã được cấp quyền.

Khi tối ưu, đo mục tiêu hoàn thành thay vì chỉ cắt số calls. Chặn agent sau một bước có thể giảm tokens nhưng khiến mọi câu khó thất bại. Ngân sách là một phần contract, cần đi cùng tiêu chí chất lượng và cách trả lời khi chưa đủ thông tin.

Theo dõi số vòng, số model/tool calls và kết quả nhiệm vụ trong cùng cohort. Trace một lần giải thích đường đi, còn phân phối nhiều lần giúp biết vấn đề có lặp lại rộng hay chỉ một trường hợp riêng.

## 17. Nối Agent Observability với APM, logs và hạ tầng

Agent Observability tập trung các thao tác AI; APM bổ sung bối cảnh HTTP, database và dịch vụ bao quanh. Datadog mô tả điều hướng giữa các spans khi đã cấu hình hai đường dữ liệu phù hợp trong [Correlating Agent Observability and APM](https://docs.datadoghq.com/llm_observability/instrument/agent_observability_and_apm/).

Với mẫu agentless ở phần đầu, không mặc định đã có tương ứng APM đầy đủ. Nếu mục tiêu cần APM correlation, chọn kiến trúc được hỗ trợ, instrumentation của service và đường thu nhận APM qua Datadog Agent theo hướng dẫn; kiểm chứng bằng request lab cụ thể.

Ví dụ một tool gọi API danh mục chậm. Từ span tool hoặc request có liên kết, kiểm tra APM để xem API chờ database, downstream hay tài nguyên nào. Khi có log theo context, đọc log tương ứng; khi chưa có correlation, ghi rõ cách đối chiếu và giới hạn.

Không yêu cầu mọi tín hiệu có cùng tên. `ml_app` nhóm ứng dụng AI, `service` mô tả service, còn model/provider mô tả lời gọi model. Các chiều này có thể liên quan nhưng không thay thế nhau.

Nếu dùng model tự host, metrics GPU/CPU/memory có thể cần để kiểm tra giả thuyết hạ tầng. Nếu model là dịch vụ bên ngoài, trace phía ứng dụng không tự cung cấp toàn bộ nội bộ hạ tầng của provider.

Giữ ID và context theo SDK/propagation hỗ trợ. Không nối các sự kiện chỉ vì thời gian gần nhau rồi coi đó là một trace end-to-end đã được chứng minh.

## 18. Sampling, độ phủ và retention có ý nghĩa riêng

Không thấy một request trong explorer có thể do chưa instrument, gửi thất bại, bị lọc hoặc không còn trong tập trace được giữ lại. Những nguyên nhân này khác nhau và cần bằng chứng riêng.

Tài liệu SDK hiện hành mô tả `DD_LLMOBS_SAMPLE_RATE` cho trace sampling; việc bỏ trace không được chọn diễn ra sau ingestion, nên operational metrics vẫn dựa trên traffic đã instrument theo cơ chế đó. Sampling cũng khác APM sampling. Xem [SDK Reference, Trace Sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Do đó, giảm tỷ lệ trace giữ lại không tự chứng minh đã giảm cùng tỷ lệ dữ liệu tính phí ingestion. Đối chiếu semantics của sampling, pricing và usage đang áp dụng trước khi xem một tham số là cách giảm toàn bộ chi phí.

Metrics aggregate, raw traces và evaluation results có phạm vi dữ liệu cũng như retention khác nhau. Đối chiếu [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/) khi lên kế hoạch điều tra lịch sử; một biểu đồ còn dữ liệu không có nghĩa mọi raw span tương ứng vẫn mở được.

Khi báo cáo chất lượng, ghi số tương tác được đánh giá và cách chọn mẫu. Nếu evaluator chỉ chạy trên một nhóm request, tỷ lệ pass của nhóm đó không tự đại diện toàn bộ người dùng.

Khi xác minh telemetry, dùng những request lab biết rõ đường đi, rồi so cấu trúc thực với kỳ vọng. Không tuyên bố độ phủ đầy đủ chỉ vì một trace đầu tiên đã xuất hiện.

## 19. Prompt, output và tool data cần quản lý từ nguồn

Input/output có thể chứa dữ liệu cá nhân, tài liệu nội bộ, secret hoặc đối số tool nhạy cảm. Quyết định trường nào cần quan sát trước khi gửi dữ liệu, thay vì thu mọi thứ rồi trông cậy một lớp che hiển thị.

Datadog hỗ trợ kiểm soát truy cập theo dữ liệu ứng dụng và span processors để sửa/redact hoặc ngăn span được emit theo khả năng SDK. Xem [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Một chính sách lab có thể là:

```text
Được thu: Tên bước, thời gian, trạng thái, model/provider, usage thực
Được thu có điều kiện: Prompt/output và tài liệu giả để điều tra cơ chế
Không thu: API keys, mật khẩu, cookie, tài liệu hoặc định danh khách hàng thật
Được gắn metadata: Version ứng dụng/prompt/knowledge và nhãn lab ổn định
Quyền: Người được giao quan sát ứng dụng lab và dữ liệu tương ứng
```

Đây là chính sách minh họa, không phải mặc định Datadog. Kiểm tra cách redaction hoạt động với cấu trúc dữ liệu và loại span của SDK đang dùng, gồm cả lỗi, nested fields và tool responses.

Phát hiện prompt injection hoặc chấm một lời gọi tool không phù hợp là tín hiệu quan sát/đánh giá. Việc chặn trước khi một hành động được thực hiện cần control trong đường thực thi và quyền tool phù hợp; không coi một nhãn đánh giá là bằng chứng hành động đã bị ngăn.

Giảm dữ liệu cũng làm giảm một phần khả năng điều tra hoặc đánh giá ngữ nghĩa. Ghi tradeoff rõ và dùng dữ liệu giả đủ bối cảnh trong lab để học cách đọc trace mà không cần nội dung production nhạy cảm.

## 20. Dashboard và cảnh báo theo cohort có hành động

Một dashboard mở đầu nên trả lời bốn câu hỏi:

| Nhóm quan sát | Nội dung thiết kế |
| --- | --- |
| Traffic và độ phủ | Số request/calls theo định nghĩa, số mẫu và dữ liệu thiếu |
| Vận hành | Latency phân phối, lỗi model/tool, timeout và đường retry |
| Sử dụng | Tokens, calls mỗi request, estimated cost và độ đầy đủ usage |
| Chất lượng | Kết quả tiêu chí, số tương tác được đánh giá và version evaluator |

Chọn cohort theo `ml_app`, env, service, version và model/provider khi dimension đó được loại metric/truy vấn hỗ trợ. Đừng trộn một model chuyên trả câu dài với một model phân loại ngắn rồi kết luận tỷ lệ tokens toàn hệ thống đã hồi quy.

Các tỷ lệ phải có mẫu số cùng phạm vi; request success khác LLM call success. Nếu muốn đếm root requests, chọn dữ liệu và điều kiện nhận diện root theo instrumentation, không dùng tổng mọi spans làm số người dùng được phục vụ.

Cảnh báo cần owner và hướng kiểm tra: model error rate tăng, tool lỗi lặp lại, chi phí mỗi lượt tăng hoặc chất lượng trên cohort quan trọng giảm. Đặt điều kiện số mẫu/độ mới phù hợp để tránh xem một evaluator chưa chạy là chất lượng bằng 0.

Theo dõi version và thời điểm thay đổi prompt, retrieval hoặc SDK bên cạnh deploy ứng dụng. Khi một biểu đồ đổi, câu hỏi đầu tiên là cohort và phép đo có còn so sánh được không.

Không tự động sửa prompt, đổi model hoặc mở rộng quyền tool chỉ vì một cảnh báo. Chuẩn bị giả thuyết, thí nghiệm có kiểm soát và bằng chứng cần thiết cho thay đổi được owner cho phép.

## 21. Thực hành lab không cần dữ liệu người dùng thật

Các bước sau là hướng dẫn cho học viên, chưa phải kết quả đã chạy. Dùng ứng dụng lab, tài liệu giả, quyền quan sát phù hợp và ngân sách đã được xác định trước khi gọi dịch vụ thật.

1. **Chọn một hành trình nhỏ.** Ví dụ trả lời câu hỏi trên ba tài liệu giả bằng retrieval và generation, với tool chỉ đọc nếu cần. Ghi tiêu chí đạt và dữ liệu được phép thu.
2. **Vẽ spans mong đợi.** Xác định root, model, retrieval, tool và các bước nội bộ. Chọn một đường instrumentation phù hợp với ngôn ngữ/framework hiện có.
3. **Chuẩn bị cấu hình.** Xác định ml_app, service, env, version, site và cơ chế secret phía server. Chưa có key/đường gửi đúng thì không ghi đã thu telemetry thành công.
4. **Dùng ít request nhận diện được.** Nếu dùng mock, gắn nhãn rõ và không trình bày latency/token giả như số liệu model thật. Nếu gọi model, tuân theo phạm vi dữ liệu và ngân sách lab.
5. **Đọc một trace đầy đủ.** Đối chiếu thứ tự, parent-child, tên bước, kết quả và dữ liệu còn thiếu. Kiểm tra không có double instrumentation cùng model call.
6. **Tạo hai tình huống có kiểm soát.** Một nguồn không có thông tin để trả lời và một tool lab trả lỗi hoặc rỗng. Xem khác biệt giữa lỗi kỹ thuật, fallback và chất lượng kết quả.
7. **Đặt một tiêu chí đánh giá rõ.** Chẳng hạn output có citation thuộc tập tài liệu giả; ghi scope, version và số mẫu được đánh giá. Nếu dùng LLM judge, ghi giới hạn và đối chiếu một phần bằng người đọc.
8. **So sánh một thay đổi.** Giữ bộ dữ liệu/cấu hình còn lại tương đương, đo chất lượng cùng latency/cost. Không tối ưu một chỉ số bằng cách che lỗi hoặc bỏ mất bước cần thiết.
9. **Kết thúc thí nghiệm.** Thu hồi cấu hình gửi dữ liệu, key hoặc lịch thử theo thỏa thuận lab; giữ ghi chép và artifacts đã giảm dữ liệu nhạy cảm.

Bằng chứng hoàn thành là giải thích được đường xử lý của một request và chỉ ra tín hiệu nào hỗ trợ từng kết luận. Một dashboard có số hoặc một evaluation pass riêng lẻ chưa chứng minh toàn ứng dụng đáng tin trong mọi tình huống.

## 22. Mẫu bàn giao quan sát ứng dụng AI

```text
Ứng dụng và mục tiêu:
  ml_app, service, env, version:
  Hành trình và tiêu chí hoàn thành:
  Model/provider, prompt và knowledge version:

Instrumentation:
  SDK/framework/runtime và đường gửi dữ liệu:
  Root/span kinds, auto/manual và độ phủ đã kiểm tra:
  Context qua async/service và liên kết APM nếu có:

Tín hiệu:
  Latency, lỗi, retry và tool calls:
  Tokens/cost, đơn vị và dữ liệu thiếu:
  Metrics/cohort/mẫu số đang dùng:

Đánh giá:
  Tiêu chí, scope và evaluator version:
  Dataset hoặc nhóm production đã được đánh giá:
  Kết quả, số mẫu, giới hạn và feedback liên quan:

Dữ liệu và vận hành:
  Input/output được phép thu, redaction và quyền xem:
  Sampling/retention, usage và owner:
  Trace/request cụ thể cùng log/metrics bổ sung:
  Giả thuyết, thử nghiệm tiếp và điều kiện thu hồi:

Tình trạng thực hành:
  Phần đã chạy thật, mock và phần mới thiết kế:
```

Quan sát ứng dụng AI bắt đầu từ một hợp đồng có thể kiểm chứng: hệ thống cần đạt mục tiêu nào, bằng đường gọi nào và trong ngân sách nào. Agent Observability cung cấp bối cảnh AI để đọc cùng APM, logs và metrics, còn chất lượng cần tiêu chí đánh giá phù hợp. Giữ độ phủ, vòng đời dữ liệu và giới hạn kết luận rõ sẽ giúp đội vận hành cải tiến ứng dụng dựa trên bằng chứng.
