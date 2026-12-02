# Phân biệt giám sát LLM workflow với giám sát hạ tầng AI

Một trợ lý AI có thể trả lời sai trong khi CPU, bộ nhớ, mạng và GPU đều hoạt động bình thường. Một hệ thống khác có thể tạo câu trả lời tốt nhưng người dùng phải chờ quá lâu vì hàng đợi suy luận bị nghẽn. Hai tình huống cần những lớp dữ liệu khác nhau để giải thích.

Giám sát LLM workflow tập trung vào công việc ứng dụng thực hiện: lấy ngữ cảnh, gọi mô hình, chọn tool, xử lý kết quả và tạo câu trả lời. Giám sát hạ tầng AI tập trung vào tài nguyên và nền tảng phục vụ các công việc đó: host, container, GPU, mạng, lưu trữ, scheduler và model server.

Trong Datadog, các lớp này bổ sung nhau qua trace, metric, log và ngữ cảnh triển khai. Bài học xây dựng cách phân biệt phạm vi, chọn tín hiệu và điều tra một ứng dụng AI mà không suy diễn chất lượng câu trả lời từ sức khỏe phần cứng.

Các ứng dụng, số liệu và ngưỡng trong bài là ví dụ học tập. Chúng không phải ngưỡng mặc định, bảng giá hay cam kết chất lượng của một nhà cung cấp mô hình.

## 1. Làm rõ thuật ngữ trước khi chọn màn hình giám sát

Tài liệu hiện hành của Datadog tại đường dẫn `llm_observability` dùng tên **Agent Observability** cho khả năng quan sát ứng dụng LLM và AI agent. Bài học dùng “giám sát LLM workflow” để nhấn mạnh đối tượng cần quan sát, bao gồm cả luồng cố định lẫn luồng agent động. [Agent Observability overview](https://docs.datadoghq.com/llm_observability/).

Cần phân biệt các nghĩa của “agent”:

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| AI agent | Thành phần dùng mô hình để quyết định các hành động hoặc bước xử lý |
| Datadog Agent | Tiến trình thu thập telemetry của môi trường được giám sát |
| Agent Observability | Khả năng quan sát và đánh giá ứng dụng LLM/AI agent trong Datadog |

Một ứng dụng chỉ gọi mô hình một lần vẫn có thể cần quan sát LLM. Ngược lại, cài Datadog Agent trên máy chạy ứng dụng không tự chứng minh đã có đủ trace ngữ nghĩa cho retrieval, tool call hoặc kết quả của workflow.

Cũng cần phân biệt bốn đơn vị:

- **Request**: một lần tương tác mà ứng dụng nhận.
- **Workflow**: công việc ứng dụng thực hiện để xử lý tương tác đó.
- **LLM call**: một lần gọi mô hình trong workflow.
- **Tài nguyên hạ tầng**: nơi một phần công việc được thực thi.

Một request có thể tạo nhiều LLM calls và nhiều tool calls. Một GPU có thể phục vụ nhiều request; một request cũng có thể đi qua nhiều service và tài nguyên. Vì vậy, đếm một loại đơn vị rồi đặt tên theo loại khác sẽ làm sai các tỷ lệ và chi phí.

## 2. Hai lớp quan sát trả lời những câu hỏi khác nhau

| Khía cạnh | Giám sát LLM workflow | Giám sát hạ tầng AI |
| --- | --- | --- |
| Đối tượng chính | Tương tác, workflow, bước xử lý, lời gọi mô hình | Host, Pod, GPU, mạng, storage, model server |
| Câu hỏi trung tâm | Ứng dụng đã làm gì và có hoàn thành đúng việc không? | Nền tảng có khỏe và đủ năng lực phục vụ không? |
| Đơn vị quan sát | Trace, span, evaluation, feedback | Metric tài nguyên, log hệ thống, sự kiện, trạng thái workload |
| Ví dụ độ trễ | Retrieval, tool, LLM call, toàn workflow | Queue, scheduler, model serving, network, I/O |
| Ví dụ lỗi | Tool chọn sai, thiếu ngữ cảnh, câu trả lời không đạt tiêu chí | OOM, restart, GPU lỗi, throttling, disk/network pressure |
| Ví dụ chi phí | Token, số lời gọi, retry, chi phí theo tác vụ | GPU/CPU giờ, tài nguyên nhàn rỗi, capacity đã cấp |
| Ngữ cảnh cần giữ | Prompt/model/data version, loại tác vụ, kết quả | Cluster, node, Pod, device, deployment, team |
| Quyết định thường gặp | Sửa prompt, retrieval, tool contract, orchestration | Điều chỉnh capacity, scheduling, giới hạn tài nguyên, phần cứng |

Ranh giới này không tuyệt đối theo tên metric. TTFT có thể được đo ở client LLM, gateway hoặc model server. Mỗi phép đo có mốc bắt đầu và phạm vi riêng. Cần biết **đang đo ở đâu**, thay vì chỉ thấy cùng tên rồi mặc định các giá trị tương đương.

Một quy tắc thực hành:

```text
Muốn biết bước nào của ứng dụng gây vấn đề:
    xem cấu trúc workflow và kết quả của bước.

Muốn biết vì sao môi trường phục vụ bị nghẽn hoặc lỗi:
    xem service, model server và tài nguyên liên quan.

Muốn biết người dùng có nhận kết quả hữu ích:
    cần tiêu chí kết quả hoặc đánh giá phù hợp.
```

Độ sâu điều tra thường đi qua cả ba câu hỏi, nhưng không nên nhảy tới kết luận của câu hỏi thứ ba chỉ từ dữ liệu của câu hỏi thứ hai.

## 3. Chọn phạm vi theo kiến trúc triển khai

### 3.1. Ứng dụng gọi API mô hình bên ngoài

```mermaid
flowchart LR
    U["Người dùng"]
    API["API trợ lý"]
    R["Retrieval và kho tài liệu"]
    T["Tool nghiệp vụ"]
    P["API nhà cung cấp mô hình"]

    U --> API
    API --> R
    API --> T
    API --> P
```

Đội vận hành kiểm soát API trợ lý, kho dữ liệu và tool. GPU của nhà cung cấp không nằm trong phạm vi telemetry nội bộ của đội.

Những dữ liệu có thể thu thập:

| Phần hệ thống | Ví dụ tín hiệu |
| --- | --- |
| API trợ lý | Request latency, lỗi, CPU/RAM, workflow trace |
| Retrieval | Duration, dữ liệu trả về, timeout, phiên bản index |
| Tool | Tên thao tác, tham số được phép ghi, trạng thái, duration |
| API mô hình | Lỗi giao tiếp, rate limit, latency, usage được trả về |
| Kết quả ứng dụng | Câu trả lời đạt tiêu chí, feedback, tác vụ hoàn tất |

Nếu provider trả chậm trong khi CPU của ứng dụng thấp, tăng số Pod chưa chắc cải thiện được latency. Nếu provider trả rate limit, tạo thêm request đồng thời có thể làm tình trạng xấu hơn.

Không có GPU metric của provider không đồng nghĩa GPU đang sử dụng bằng không. Trên dashboard, đó có thể là **ngoài phạm vi quan sát**, cần được thể hiện khác với một giá trị đo được.

### 3.2. Tự vận hành model server

```mermaid
flowchart LR
    U["Người dùng"]
    API["API và workflow"]
    R["Retrieval / tool"]
    S["Model server"]
    Q["Queue và scheduler"]
    G["GPU / host / storage"]

    U --> API
    API --> R
    API --> S
    S --> Q
    Q --> G
```

Khi tự vận hành model serving, có thêm dữ liệu về hàng đợi, batching, process, GPU, memory và nền tảng container. Có thể điều tra sâu hơn tới tài nguyên phục vụ lời gọi mô hình.

Tuy vậy, thấy GPU khỏe vẫn chưa biết retrieval có đưa đúng tài liệu hay output có đúng hợp đồng. Thấy model server không lỗi vẫn chưa biết agent có lặp tool vô ích.

### 3.3. Kiến trúc hỗn hợp

Một ứng dụng có thể dùng mô hình bên ngoài cho sinh câu trả lời, embedding nội bộ, vector database do bên thứ ba cung cấp và một số tool tự vận hành.

Lập bản đồ quyền quan sát cho từng thành phần:

```text
Thành phần nào:
  - đội trực tiếp vận hành và đo được tài nguyên;
  - chỉ đo được giao diện dịch vụ;
  - có telemetry từ cloud/provider integration;
  - chưa có dữ liệu đầy đủ?
```

Bản đồ này giúp chọn nguồn telemetry và owner xử lý. Không dùng một sơ đồ “toàn bộ AI chạy trên GPU của chúng ta” khi kiến trúc thực tế không như vậy.

## 4. Dùng ba lớp: kết quả, workflow và nền tảng

Để điều tra hiệu quả, có thể sắp xếp thành ba lớp:

| Lớp | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| Kết quả sử dụng | Người dùng nhận được kết quả đúng mục tiêu không? | Tác vụ hoàn tất, evaluation, phản hồi |
| Workflow ứng dụng | Những bước nào đã tạo ra kết quả? | Retrieval, LLM, tool, retry, fallback |
| Nền tảng thực thi | Các bước đó chạy trong điều kiện nào? | APM, queue, model server, Pod, GPU |

Một câu trả lời “không biết” có thể là đúng khi hệ thống không có đủ tài liệu. Một câu trả lời dài, trôi chảy có thể sai nếu bịa chính sách. Vì vậy, outcome phải được định nghĩa theo hợp đồng của ứng dụng.

Ví dụ với trợ lý tra cứu chính sách:

```text
Đạt:
  trả lời đúng chính sách hiện hành và chỉ ra nguồn phù hợp;
  hoặc thông báo thiếu dữ liệu khi không có căn cứ trả lời.

Không đạt:
  khẳng định một chính sách không tồn tại;
  dùng tài liệu đã hết hiệu lực mà không thể hiện điều đó.
```

Ở đây, “có văn bản đầu ra” chưa đủ làm điều kiện thành công. HTTP `200` cũng chỉ mô tả một kết quả giao thức của API ứng dụng.

## 5. Trace LLM workflow chứa những gì?

Datadog phân loại span cho LLM, workflow, agent, tool, task, embedding và retrieval. Workflow cố định nhóm các thao tác theo luồng xác định; agent thể hiện luồng quyết định động. Trace tổ chức các span theo quan hệ xử lý. [Agent Observability terms and concepts](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

Một bản đồ học tập:

| Span kind | Điều cần thấy trong ví dụ |
| --- | --- |
| Workflow | Toàn bộ công việc trả lời câu hỏi chính sách |
| Agent | Vòng điều phối động nếu mô hình quyết định bước tiếp |
| LLM | Mỗi lời gọi mô hình, usage và lỗi nếu có |
| Embedding | Bước biến đổi truy vấn thành biểu diễn tìm kiếm |
| Retrieval | Lấy tài liệu/ngữ cảnh từ nguồn bên ngoài |
| Tool | Thao tác được ứng dụng/agent thực thi qua tool |
| Task | Xử lý nội bộ như chuẩn hóa, kiểm tra hoặc định dạng |

Không cần gán mọi hàm nhỏ thành span. Chọn các bước giúp giải thích thời gian, dữ liệu, quyết định và lỗi. Một trace quá chi tiết nhưng không có tên hoặc ngữ nghĩa rõ có thể khó dùng hơn một trace nhỏ được tổ chức đúng.

Trace ghi lại những thao tác được instrumentation quan sát. Nó không tự cung cấp toàn bộ suy nghĩ nội bộ của mô hình hoặc giải thích chắc chắn vì sao mô hình sinh từng từ.

### 5.1. Ví dụ một workflow bốn giây

Giả sử trợ lý `policy-assistant` xử lý một câu hỏi bằng retrieval, hai LLM calls và một tool:

```text
answer_policy_question                      4000 ms  [workflow]
├── prepare_input                             50 ms  [task]
├── retrieve_policy                          250 ms  [retrieval]
├── choose_next_action                      1500 ms  [llm]
├── check_policy_status                      400 ms  [tool]
├── compose_answer                          1500 ms  [llm]
└── format_answer                            100 ms  [task]

Phần thời gian còn lại trong root:            200 ms
```

Các bước ở ví dụ này được coi là tuần tự để đọc phép tính. Thực tế có thể có song song hoặc span lồng nhau.

Dữ liệu workflow giúp trả lời:

- Bước nào chiếm phần lớn thời gian?
- Có bao nhiêu LLM calls cho một tác vụ?
- Tool nào được dùng, có retry hay không?
- Tài liệu nào được retrieval đưa vào?
- Phiên bản prompt/model/index nào tham gia?
- Kết quả cuối có đạt tiêu chí đã định không?

Metric GPU không tự cung cấp các quan hệ đó. Ngược lại, trace này chưa nói GPU có bị thermal throttling hoặc node có memory pressure.

### 5.2. Tránh cộng thời gian span cha và con

Root workflow là bốn giây và đã chứa thời gian các bước con. Không cộng bốn giây của root với mọi duration con rồi gọi đó là latency người dùng.

Nếu hai retrieval calls chạy song song, tổng thời gian của chúng cũng không bằng phần tăng thêm trên đường hoàn tất. Cần xem timeline và đường thực thi thực tế.

Tương tự, không cộng p95 của từng bước để tạo p95 toàn workflow. Những phân vị đó có thể đến từ các request khác nhau.

## 6. Chọn tín hiệu cho LLM workflow

### 6.1. Hiệu năng của công việc

Theo dõi:

| Tín hiệu | Điều cần hiểu |
| --- | --- |
| Duration toàn workflow | Thời gian để hoàn tất công việc trong phạm vi root đã chọn |
| Duration LLM call | Thời gian của một lần gọi mô hình nhìn từ nơi đo |
| Retrieval/tool duration | Phần đóng góp của các bước ngữ cảnh và hành động |
| TTFT | Thời gian tới đầu ra đầu tiên theo điểm đo |
| Thời gian hoàn tất streaming | Khi toàn bộ câu trả lời hoàn tất |
| Retry/backoff | Phần thời gian và công việc phát sinh sau lỗi |
| Số vòng agent/tool calls | Dấu hiệu vòng lặp, chi phí và độ phức tạp |

TTFT của một LLM call nội bộ không nhất thiết là thời gian người dùng thấy ký tự đầu tiên. Ứng dụng có thể chạy retrieval trước, dùng một lời gọi lập kế hoạch, đợi tool rồi mới stream câu trả lời ra giao diện.

Ví dụ:

```text
Người dùng gửi yêu cầu
  -> retrieval 300 ms
  -> LLM chọn tool 700 ms
  -> tool 400 ms
  -> LLM soạn trả lời, TTFT của call này 350 ms
  -> giao diện nhận dữ liệu sau đó
```

Không dùng riêng `350 ms` để nói người dùng đã thấy phản hồi trong `350 ms`.

### 6.2. Lỗi thao tác và lỗi toàn công việc

Một LLM call có thể lỗi rồi fallback thành công. Một tool có thể trả `200` nhưng dữ liệu rỗng làm tác vụ không hoàn tất. Vì vậy, cần tách:

```text
Tỷ lệ lỗi từng call
Tỷ lệ lỗi từng tool
Tỷ lệ workflow không hoàn tất
Tỷ lệ kết quả không đạt tiêu chí
```

Không lấy số span lỗi chia số HTTP requests mà không xác định quan hệ. Một request có thể sinh nhiều spans và nhiều attempts.

Ví dụ, 100 workflow với hai LLM calls mỗi workflow tạo khoảng 200 calls trước retry. Nếu 10 calls cần retry nhưng tất cả workflow hoàn tất, lỗi call và lỗi tác vụ là hai số liệu khác nhau, đều có ích.

Một số kết quả nên có nhãn nghiệp vụ rõ, chẳng hạn:

```text
answered_with_source
insufficient_evidence
tool_unavailable
workflow_timeout
output_contract_failed
```

Đây là nhãn do ứng dụng thiết kế, không phải danh sách trạng thái mặc định của Datadog. Định nghĩa ý nghĩa trước khi dùng để tính tỷ lệ thành công.

### 6.3. Token và mức sử dụng

Theo dõi input/output tokens theo lời gọi và tổng hợp theo công việc. Khi có dữ liệu phù hợp, phân biệt cached input, reasoning hoặc loại token theo provider/instrumentation.

Không suy số token chỉ từ số ký tự nếu nhà cung cấp đã trả usage chính xác. Khi usage thiếu, biểu diễn là chưa biết hoặc không có dữ liệu, thay vì tự gán bằng không.

Các số liệu token tăng có thể đến từ:

- Nhiều tài liệu đưa vào ngữ cảnh hơn.
- Lịch sử hội thoại dài hơn.
- Prompt/tool schema lớn hơn.
- Nhiều vòng agent hoặc retry.
- Câu trả lời dài hơn.
- Chuyển model hoặc quy tắc tính usage khác.

Không kết luận “lưu lượng tăng” chỉ vì tổng tokens tăng. Hãy tách số workflow khỏi token trên mỗi workflow và số calls trên mỗi workflow.

## 7. Chất lượng đầu ra cần tiêu chí đánh giá riêng

Datadog hỗ trợ managed evaluators, LLM-as-a-judge, code evaluators, feedback và đánh giá từ hệ thống bên ngoài. Mỗi cách cung cấp một loại bằng chứng về kết quả ứng dụng. [Evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/).

Với trợ lý chính sách, có thể thiết kế:

| Tiêu chí | Cách đánh giá gợi ý |
| --- | --- |
| Output có đúng cấu trúc bắt buộc? | Code kiểm tra schema |
| Mã chính sách có tồn tại? | So sánh nguồn dữ liệu được phép |
| Câu trả lời có dựa vào tài liệu được lấy? | Đánh giá grounding theo rubric |
| Người dùng có hoàn thành việc? | Sự kiện nghiệp vụ hoặc feedback |
| Thiếu nguồn thì có xử lý phù hợp? | Bộ tình huống và đánh giá theo hợp đồng |
| Có dùng tool đúng phạm vi? | Kiểm tra thao tác, tham số và kết quả quan sát được |

Một điểm judge cao là kết quả của evaluator theo rubric, model và dữ liệu cụ thể. Nó không phải chứng minh tuyệt đối mọi chi tiết đều đúng.

Giữ version của evaluator và bộ dữ liệu tham chiếu khi so sánh. Nếu đồng thời đổi model trả lời và model đánh giá, mức điểm thay đổi có thể khó giải thích.

### 7.1. Phân biệt chất lượng retrieval với chất lượng sinh câu trả lời

RAG có ít nhất hai câu hỏi:

1. Có lấy đúng tài liệu liên quan và còn hiệu lực không?
2. Có dùng tài liệu đó để tạo câu trả lời đúng không?

Model có thể trung thành với một tài liệu đã cũ. Khi đó, một phép đánh giá chỉ hỏi “câu trả lời có bám ngữ cảnh không” có thể đạt, nhưng mục tiêu chính sách hiện hành vẫn không đạt.

Ngược lại, retrieval có thể đưa đúng nguồn nhưng prompt hoặc orchestration làm câu trả lời bỏ qua một điều kiện quan trọng.

Vì vậy, lưu ngữ cảnh về index version, nguồn và quy tắc chọn tài liệu có thể hữu ích hơn việc chỉ lưu câu trả lời cuối.

### 7.2. Theo dõi mẫu số và độ bao phủ

Giả sử ứng dụng nhận 2.000 workflow, nhưng chỉ 100 workflow trong một nhóm được đánh giá. Nếu 10 trường hợp không đạt, tỷ lệ là 10% **trên tập được đánh giá**.

Không tự suy rằng 10% toàn bộ lưu lượng đều sai. Tập đánh giá có thể được chọn theo loại câu hỏi, lỗi, ngôn ngữ hoặc mục tiêu lấy mẫu.

Cần ghi:

```text
Số workflow thực tế
Số workflow có telemetry đủ dùng
Số workflow đủ điều kiện đánh giá
Số workflow thực sự được đánh giá
Số đạt/không đạt/chưa có kết quả
```

Phản hồi người dùng cũng có thiên lệch: người để lại đánh giá có thể khác với người không phản hồi. Không coi “không có phản hồi xấu” là bằng chứng mọi người hài lòng.

## 8. Hạ tầng AI cần những tín hiệu nào?

### 8.1. Không chỉ có GPU

Ngay cả khi tự host mô hình, workflow vẫn phụ thuộc những thành phần khác:

| Thành phần | Ví dụ vấn đề |
| --- | --- |
| CPU | Tokenization, preprocessing hoặc serialization nghẽn |
| Host/container memory | OOM, restart, memory pressure |
| GPU memory | Không đủ chỗ cho workload/cấu hình đang phục vụ |
| GPU compute và bandwidth | Năng lực thực thi hoặc truyền dữ liệu bị giới hạn |
| Model server | Queue, batching, request concurrency, lỗi phục vụ |
| Network | Timeout, DNS, kết nối giữa service và model server |
| Storage | Tải model, đọc dữ liệu, checkpoint hoặc I/O |
| Kubernetes/scheduler | Pod Pending, evicted, thiếu tài nguyên phù hợp |
| Vector database | Truy vấn chậm, kết quả thiếu, index chưa cập nhật |
| Tool service | Dependency lỗi hoặc quá tải |

Nếu GPU utilization thấp, có thể GPU đang chờ dữ liệu, CPU hoặc request. Không tự kết luận phải giảm số GPU mà chưa xem throughput, queue và mục tiêu phục vụ.

Nếu GPU memory cao, có thể bộ nhớ đang giữ trọng số hoặc cache phục vụ workload. Cần hiểu model server và xu hướng cấp phát trước khi gọi đó là leak.

### 8.2. GPU Monitoring trong Datadog

Datadog GPU Monitoring quan sát fleet và workload GPU, gồm sức khỏe, tài nguyên và hiệu quả sử dụng. Đây là nguồn giúp nối workload với host, Pod hoặc device khi môi trường được thu thập tương ứng. [GPU Monitoring](https://docs.datadoghq.com/gpu_monitoring/).

Một số loại bằng chứng có thể xem:

- Mức sử dụng và bão hòa GPU.
- GPU memory.
- Power, temperature, clock.
- PCIe/NVLink throughput nếu có dữ liệu.
- Lỗi thiết bị/driver như XID hoặc ECC theo nguồn hỗ trợ.
- Workload, process hoặc Pod liên quan.

Các metric có cách đo và đơn vị cụ thể; không phải mọi phần trăm đều có cùng ý nghĩa. Ví dụ tỷ lệ thời gian hoạt động, occupancy và tỷ lệ memory đã dùng là những phép đo khác nhau. [GPU Monitoring Explorer](https://docs.datadoghq.com/gpu_monitoring/explorer/).

Không đặt một monitor “GPU > 80% là lỗi” cho mọi workload. Một hệ thống được khai thác tốt có thể dùng GPU cao mà vẫn đạt latency; một hệ thống có GPU thấp vẫn có thể phục vụ tệ vì hàng đợi ở bước khác.

### 8.3. Training và inference có mục tiêu vận hành khác

Trong training, các câu hỏi thường liên quan throughput, thời gian bước, dữ liệu đầu vào, giao tiếp giữa thiết bị, checkpoint và khả năng hoàn tất job.

Trong inference, các câu hỏi thường liên quan hàng đợi, TTFT, tốc độ sinh, request concurrency, latency và khả năng giữ chất lượng phục vụ khi tải tăng.

Training loss hoặc validation score là tín hiệu về quá trình học/mô hình, không phải metric sức khỏe phần cứng. Một model có validation tốt vẫn có thể được đặt trong một RAG workflow dùng index sai.

Bài học tập trung ứng dụng LLM đang phục vụ request. Telemetry training có thể cung cấp ngữ cảnh model lifecycle, nhưng không thay thế quan sát hành vi production.

## 9. Kết nối LLM workflow với APM và tài nguyên

APM quan sát request và các dependency của hệ thống ứng dụng. LLM workflow bổ sung ngữ nghĩa cho lời gọi mô hình và các bước AI. Datadog hỗ trợ liên kết giữa Agent Observability spans và APM spans theo cách instrumentation tương ứng. [Correlating Agent Observability and APM](https://docs.datadoghq.com/llm_observability/instrument/agent_observability_and_apm/).

Một đường điều tra:

```text
Kết quả người dùng không đạt
  -> root workflow bị ảnh hưởng
  -> bước retrieval/tool/LLM liên quan
  -> APM request hoặc dependency tương ứng
  -> service / deployment / Pod / host / GPU nếu thuộc phạm vi quản lý
```

Tương quan không có nghĩa mọi dữ liệu được tự động nối chỉ vì cùng nằm trong Datadog. Cần context propagation, định danh và tag phù hợp với nguồn thu thập.

### 9.1. Giữ định danh ở đúng cấp

Ví dụ bản đồ nhận diện:

```text
ml_app:       policy-assistant
service:      assistant-api
env:          staging
version:      app-2026.11.29-01
team:         customer-platform

Metadata ứng dụng:
  prompt_version: policy-answer-v7
  retrieval_index_version: policy-index-42
  workflow_version: answer-policy-v3
  evaluation_version: policy-rubric-v2
```

Các trường metadata là ví dụ do ứng dụng thiết kế. Không mặc định chúng là tên field dành riêng hoặc tag metric tự có trong Datadog.

`ml_app` có thể biểu thị một ứng dụng AI logic đi qua nhiều service. `service` giúp xác định thành phần kỹ thuật. Không cần ép quan hệ một-một giữa hai khái niệm.

Trace ID, request ID hoặc session ID giúp đi tới lần thực thi cụ thể. Đặt định danh có số lượng giá trị lớn trong ngữ cảnh trace/log phù hợp; tránh tự biến mọi request ID hoặc nguyên prompt thành tag metric.

### 9.2. Cùng thời điểm chưa đủ chứng minh nguyên nhân

Một đợt GPU utilization tăng và một đợt câu trả lời sai cùng xuất hiện có thể do cùng một thay đổi traffic. Chưa đủ để kết luận GPU gây sai nội dung.

Để củng cố giả thuyết, cần xem:

- Các request bị ảnh hưởng có đi qua workload đó không?
- Có thay đổi model, prompt, index hoặc deployment cùng lúc không?
- Lỗi xuất hiện ở bước nào?
- Những request không bị ảnh hưởng khác ở đâu?
- Khi điều kiện nghi ngờ thay đổi, triệu chứng có thay đổi tương ứng không?

Không cần đợi mọi bằng chứng tuyệt đối mới hành động vận hành, nhưng phải phân biệt quan sát, giả thuyết và kết luận.

## 10. Đọc metric Datadog theo đúng loại và đơn vị

Các metric `ml_obs.*` có thể dùng cho dashboard và monitor. Ví dụ:

| Metric | Phạm vi cần hiểu |
| --- | --- |
| `ml_obs.span` | Số spans theo loại/ngữ cảnh, không mặc định là số request người dùng |
| `ml_obs.span.error` | Lỗi ở span, cần biết cấp workflow hay call |
| `ml_obs.span.duration` | Duration theo span, đơn vị giây |
| `ml_obs.span.time_to_first_token` | Timing streaming khi có dữ liệu phù hợp |
| `ml_obs.span.llm.input.tokens` | Input token theo LLM span |
| `ml_obs.span.llm.output.tokens` | Output token theo LLM span |

Tag trên span không mặc định đều có trong metric sinh ra; kiểm tra danh sách tag được hỗ trợ. [Agent Observability Metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

Nếu đếm mọi span của trace ví dụ ở trên, sẽ có root cùng nhiều bước con. Dùng tổng đó làm mẫu số “lỗi trên mỗi cuộc hội thoại” sẽ không đúng.

Khi cần số tác vụ, chọn đúng root hoặc phát một tín hiệu nghiệp vụ có định nghĩa rõ. Khi cần số LLM calls, chọn đúng loại LLM và xem các attempts/retry có được biểu diễn như thế nào.

### Metric dài hạn và bằng chứng từng request

Metric tổng hợp giúp theo dõi xu hướng. Trace giúp giải thích một trường hợp cụ thể. Hai loại có retention và cách truy vấn khác nhau.

Một biểu đồ latency trong lịch sử vẫn có thể tồn tại khi trace chi tiết của khoảng đó không còn được giữ. Việc kéo dài retention sau khi dữ liệu đã hết hạn không tạo lại payload cũ.

Theo dõi cả chất lượng telemetry:

```text
Có request nhưng thiếu root span?
Có LLM span nhưng thiếu model/usage?
Có evaluation nhưng chưa ghép đúng request?
Có metric nhưng không còn trace chi tiết cần điều tra?
```

Không biến phần thiếu dữ liệu thành kết luận hệ thống không có vấn đề.

## 11. Phân biệt ba nhóm chi phí

### 11.1. Chi phí mô hình theo sử dụng

Đây là chi phí liên quan token hoặc đơn vị tính của provider. Một workflow nhiều calls, retry hoặc ngữ cảnh dài có thể đắt hơn dù CPU ứng dụng không đổi.

Datadog ước tính chi phí từ usage và thông tin giá/model được hỗ trợ; giá trị ước tính cần được đối chiếu với phạm vi dữ liệu và cách tính thực tế. [LLM cost monitoring](https://docs.datadoghq.com/llm_observability/investigate/cost/).

Một mô hình tính học tập cho lời gọi dùng token:

```text
Chi phí call
    ≈ input_tokens × đơn giá input
      + output_tokens × đơn giá output

Chi phí workflow
    ≈ tổng chi phí các calls và thao tác liên quan đã được ghi nhận
```

Mô hình đơn giản cần điều chỉnh khi có cached tokens, reasoning, modality, gói hợp đồng hoặc loại tính phí khác. Không xem số token tổng như thể mọi token đều có cùng đơn giá.

### 11.2. Chi phí tài nguyên tự vận hành

GPU/host đã được cấp có thể tiếp tục tạo chi phí trong lúc không có request. Chi phí đó cần xem theo thời gian cấp phát và phạm vi hạ tầng.

Muốn phân bổ cho tác vụ, cần một phương pháp rõ:

```text
Chi phí hạ tầng trong kỳ
  / khối lượng công việc được định nghĩa
```

Mẫu số có thể là số workflow, số tác vụ hoàn tất hoặc số token xử lý, tùy mục tiêu. Không trộn chúng rồi so sánh như cùng một đơn vị.

Nếu chỉ chia cho request thành công mà bỏ chi phí của thất bại, kết quả có thể che mất một nguồn lãng phí quan trọng. Ngược lại, dùng tổng request mà không nhìn chất lượng có thể khiến một hệ thống tạo nhiều output vô ích trông rẻ.

### 11.3. Chi phí quan sát

Trace, log, metric, evaluation và retention cũng có lượng dữ liệu, xử lý và cách tính sử dụng riêng. Một workflow tạo nhiều LLM calls còn có thể tạo nhiều LLM spans cần thu thập.

Không cộng chi phí model, chi phí GPU và chi phí observability mà không kiểm tra có trùng phạm vi hay không. Ví dụ dùng provider API và tự host embedding tạo hai nhóm tài nguyên khác nhau.

Cũng không xem estimated cost của model là toàn bộ hóa đơn ứng dụng. Retrieval, tool, storage, network và nền tảng vận hành vẫn có thể đóng góp chi phí đáng kể.

### 11.4. Kiểm tra đơn vị trước khi tính

Tài liệu Datadog quy định estimated cost metrics ở cấp metric dùng nanodollars. Vì vậy cần kiểm tra đơn vị thay vì hiển thị trực tiếp một số thô thành USD. [Cost metrics and units](https://docs.datadoghq.com/llm_observability/investigate/cost/#metrics).

Ví dụ chuyển đổi toán học:

```text
1 USD = 1.000.000.000 nanodollars

12.000.000 nanodollars = 0,012 USD
```

Đây là chuyển đổi đơn vị, không phải giá của một model. Khi so sánh cost giữa các nguồn, xác nhận cả đơn vị, thời gian, currency và phạm vi dữ liệu.

## 12. Bốn tình huống cho thấy vì sao cần cả hai lớp

### Tình huống A: Hạ tầng bình thường, câu trả lời dùng chính sách cũ

Quan sát:

```text
HTTP error rate:       bình thường
Workflow latency:     bình thường
GPU/CPU/RAM:          không có dấu hiệu bất thường
Evaluation nghiệp vụ: tỷ lệ không đạt tăng
```

Trace cho thấy retrieval lấy tài liệu từ index cũ sau một thay đổi nguồn chính sách. Model trả lời khá trung thành với ngữ cảnh được cấp, nhưng ngữ cảnh không còn đúng.

Hướng xử lý tập trung vào nguồn dữ liệu, quy trình cập nhật index và tiêu chí retrieval. Thêm GPU không giải quyết việc dùng sai phiên bản tài liệu.

### Tình huống B: Latency tăng do rate limit và backoff của provider

Quan sát:

```text
CPU ứng dụng:         thấp
Workflow p95:         tăng
LLM attempts:         tăng
Provider errors:      có rate limit
Thời gian backoff:    chiếm phần đáng kể
```

Với kiến trúc API bên ngoài, không có bằng chứng GPU của đội đang thiếu năng lực. Cần xem quota, mức đồng thời, retry, fallback và nguồn traffic.

Tăng số Pod có thể làm số lời gọi tăng thêm nếu không kiểm soát concurrency. Root workflow và các attempts giúp nhìn thấy cơ chế tạo độ trễ; metric host đơn lẻ không giải thích đủ.

### Tình huống C: Queue model server tăng cùng áp lực tài nguyên

Quan sát:

```text
Self-hosted model server:
  queue chờ tăng
  TTFT tăng
  GPU activity cao
  memory gần giới hạn cấu hình
  throughput không tăng tương ứng tải vào
```

Cần nối LLM calls chậm tới đúng model deployment và tài nguyên. Xem batch, cấu hình phục vụ, request concurrency, độ dài input/output và tình trạng thiết bị.

Có thể cần thêm năng lực hoặc thay cấu hình serving, nhưng chưa thể chọn biện pháp chỉ từ “GPU cao”. Input dài hơn hoặc một deployment mới cũng có thể thay đổi cách dùng tài nguyên.

### Tình huống D: Agent lặp tool, mọi HTTP call đều thành công

Quan sát:

```text
HTTP 200:             phần lớn
Số tool calls/task:   tăng từ khoảng 2 lên khoảng 10
LLM token/task:       tăng
Chi phí/task:         tăng
Tác vụ hoàn tất:      giảm
```

Trace cho thấy agent lặp lại cùng một tool với tham số không giúp tiến triển. Hạ tầng có thể phục vụ các calls đúng, nhưng orchestration không đạt mục tiêu.

Cần xem tool schema, dữ liệu trả về, điều kiện dừng, giới hạn vòng lặp và cách xử lý kết quả. Một dashboard chỉ đếm request thành công có thể bỏ qua vấn đề.

Các số liệu trên là dấu hiệu điều tra. Chúng không tự đưa ra root cause chắc chắn; cần kiểm tra bằng chứng của trường hợp cụ thể.

## 13. Thiết kế dashboard theo câu hỏi

Thay vì đặt mọi metric AI lên một màn hình, có thể chia thành các vùng có quan hệ.

### Vùng 1: Kết quả và chất lượng

```text
Số tác vụ theo outcome
Tỷ lệ hoàn tất theo định nghĩa nghiệp vụ
Evaluation theo rubric và version
Độ bao phủ đánh giá
Feedback theo cohort có ý nghĩa
```

Vùng này trả lời hệ thống có tạo ra giá trị mong muốn hay không.

### Vùng 2: Workflow

```text
Duration root và các bước chính
Số LLM/tool calls trên mỗi tác vụ
Retry/fallback
Input/output tokens
Estimated cost trên mỗi tác vụ
Model, prompt và workflow version liên quan
```

Vùng này giải thích ứng dụng tạo kết quả bằng cách nào.

### Vùng 3: Service và model serving

```text
APM request/dependency latency
Rate limit và timeout
Queue, request concurrency, serving throughput
Pod restart và tài nguyên
```

Vùng này giúp nối ngữ nghĩa workflow với nền tảng thực thi.

### Vùng 4: Tài nguyên AI

```text
GPU/host/device liên quan
Utilization, memory và các dấu hiệu sức khỏe
Capacity đã cấp và phần nhàn rỗi
Sự kiện hạ tầng gần thời điểm ảnh hưởng
```

Chỉ hiển thị vùng tài nguyên thuộc phạm vi có dữ liệu. Với provider API bên ngoài, có thể thay bằng thông tin dependency và quota nhìn từ client.

Giữ bộ lọc chung như môi trường, ứng dụng, service và khoảng thời gian. Version prompt hoặc index có thể cần đi vào trace/evaluation tùy nguồn; không mặc định mọi bộ lọc đều có trên mọi metric.

## 14. Cảnh báo theo triệu chứng và owner

| Loại cảnh báo | Ví dụ điều kiện có thể xem xét | Owner điều tra ban đầu |
| --- | --- | --- |
| Tác vụ không hoàn tất | Outcome xấu tăng theo hợp đồng | Đội ứng dụng AI |
| Chất lượng suy giảm | Rubric không đạt tăng với đủ mẫu | Đội ứng dụng/data/evaluation |
| Workflow chậm | Root latency hoặc timeout tăng | Đội ứng dụng, mở trace để phân loại |
| Provider dependency | Rate limit, lỗi giao tiếp, backoff | Đội ứng dụng/platform liên quan |
| Serving thiếu năng lực | Queue/TTFT tăng cùng tín hiệu phục vụ | Đội model serving |
| Hạ tầng lỗi | OOM, restart, thiết bị/driver lỗi | Đội nền tảng/hạ tầng |
| Thiếu telemetry | Coverage hoặc dữ liệu mới bị gián đoạn | Đội observability |

Bảng là gợi ý tổ chức trách nhiệm, không phải ngưỡng monitor mặc định.

Với evaluation, cần đủ số mẫu và độ trễ đánh giá phù hợp. Một kết quả judge đến chậm không nên được đọc như tín hiệu tức thời giống một metric CPU.

Thông báo nên nêu phạm vi và bằng chứng:

```text
policy-assistant có tỷ lệ tác vụ không đạt rubric tăng
trong nhóm câu hỏi chính sách, prompt v7, index 42.

Mở các workflow mẫu và so sánh nguồn retrieval.
Kiểm tra thay đổi index/prompt/deployment gần nhất.
```

Tránh thông báo “GPU làm AI trả lời sai” khi mới có hai đường biểu đồ cùng tăng.

Không tự động sửa prompt hoặc giảm ngữ cảnh chỉ vì cost tăng. Thay đổi tối ưu cần được đánh giá cả chất lượng và hiệu năng theo mục tiêu sử dụng.

## 15. Thu thập đủ dữ liệu mà vẫn giữ phạm vi hợp lý

### 15.1. Instrumentation cần ngữ nghĩa workflow

Auto instrumentation có thể thu được các lời gọi provider/framework được hỗ trợ. Với logic ứng dụng riêng, cần xác định root, các bước có ý nghĩa và metadata cần giữ theo SDK/phương thức tích hợp thực tế.

Một kế hoạch không phụ thuộc framework:

```text
Entry point của một tác vụ
  -> tạo/giữ context workflow
  -> ghi bước retrieval, LLM và tool quan trọng
  -> giữ tương quan qua các service nếu có
  -> ghi outcome theo hợp đồng
  -> liên kết evaluation/feedback đúng lần thực thi
```

Không chỉ instrument client mô hình rồi gọi đó là toàn bộ workflow nếu phần retrieval, tool và xử lý kết quả vẫn bị thiếu.

Cũng tránh ghi cùng một LLM call hai lần qua nhiều lớp instrumentation mà không hiểu cách tích hợp. Span trùng có thể làm đếm sai usage hoặc làm trace khó đọc.

### 15.2. Input/output có giá trị chẩn đoán nhưng cần được chọn

Nội dung prompt, tài liệu retrieval và câu trả lời có thể giúp giải thích lỗi chất lượng. Tuy nhiên, không phải mọi màn hình tài nguyên cần quyền xem toàn bộ nội dung đó.

Datadog hỗ trợ kiểm soát truy cập theo ứng dụng và xử lý/redact dữ liệu bằng span processors trước khi gửi, cùng các cơ chế quản trị dữ liệu liên quan. [Data Governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Thiết kế dữ liệu có thể gồm:

| Dữ liệu | Cách sử dụng có chủ đích |
| --- | --- |
| Duration, token, outcome | Phân tích vận hành và xu hướng |
| Model/prompt/index version | So sánh thay đổi |
| Document ID/version | Điều tra nguồn mà không luôn cần toàn văn |
| Prompt/output đã xử lý phù hợp | Giải thích lỗi và đánh giá khi được phép |
| Request/session ID | Tương quan một trường hợp |
| Credential/tool secret | Không đưa vào nội dung telemetry |

Redaction có thể làm một số phép đánh giá mất ngữ cảnh cần thiết. Cần thiết kế evaluator và nguồn bằng chứng phù hợp với dữ liệu thực sự được giữ, thay vì mặc định chất lượng vẫn đánh giá giống hệt trước khi xử lý dữ liệu.

### 15.3. Chọn mẫu phải giữ ý nghĩa thống kê

Nếu chỉ giữ lỗi hoặc request chậm để điều tra, tập trace nhìn thấy không còn đại diện cho mọi request. Điều đó có thể đúng mục tiêu chẩn đoán nhưng không đủ để tự tính tỷ lệ toàn hệ thống từ danh sách trace được giữ.

Tách mục tiêu:

```text
Metric vận hành: theo dõi xu hướng với định nghĩa và phạm vi rõ.
Trace điều tra: giữ đủ ngữ cảnh của các trường hợp cần xem.
Evaluation: có tập đủ điều kiện, chọn mẫu và rubric rõ.
```

Đồng thời kiểm tra các đường mã có thực sự được instrument. Cấu hình lấy mẫu tốt không tạo ra dữ liệu cho một đường xử lý chưa được thu thập.

## 16. Bài tập phân loại và điều tra

### Bước 1: Vẽ một ứng dụng AI cụ thể

Dùng trợ lý chính sách trong bài hoặc một ứng dụng học tập tương đương. Vẽ request qua retrieval, mô hình, tool và nơi phục vụ mô hình.

Đánh dấu phần tự vận hành, phần của provider và phần chưa có telemetry.

### Bước 2: Chọn một hợp đồng kết quả

Ví dụ:

```text
Câu trả lời phải đúng chính sách hiện hành,
có nguồn phù hợp, hoặc thông báo thiếu căn cứ khi cần.
```

Viết điều kiện thành công mà không chỉ dùng “HTTP 200” hoặc “có text”.

### Bước 3: Lập bản đồ telemetry

Chuẩn bị bảng:

| Câu hỏi | Nguồn dữ liệu cần có |
| --- | --- |
| Dùng tài liệu nào? | Retrieval span và metadata nguồn |
| Gọi mô hình bao nhiêu lần? | LLM spans/attempts |
| Chậm ở đâu? | Workflow timeline và APM |
| Tại sao serving nghẽn? | Queue/model server và tài nguyên |
| Câu trả lời có đạt? | Evaluation/feedback theo hợp đồng |
| Chi phí tăng do đâu? | Token/call/task, tài nguyên và usage quan sát |

Sản phẩm cần có: mỗi câu hỏi nối tới dữ liệu phù hợp, đồng thời ghi điều chưa thể biết.

### Bước 4: Phân tích ba đối chứng

Chuẩn bị dữ liệu giả định:

1. Đúng latency, hạ tầng bình thường, retrieval dùng bản cũ.
2. Đúng nội dung, workflow chậm vì provider retry.
3. Self-hosted serving có queue tăng và Pod/GPU gặp áp lực.

Với mỗi trường hợp, trả lời:

```text
Quan sát đã có là gì?
Giả thuyết ban đầu là gì?
Cần thêm bằng chứng ở lớp nào?
Ai là owner có thể xử lý?
Điều gì chưa thể kết luận?
```

Không sửa tất cả bằng cùng một hành động “scale GPU” hoặc “đổi prompt”.

### Bước 5: Thiết kế một dashboard tối thiểu

Chọn một tín hiệu cho kết quả, một nhóm cho workflow và một nhóm cho nền tảng thuộc phạm vi có dữ liệu. Đặt tên và đơn vị rõ.

Kiểm tra một request có hai LLM calls để bảo đảm số request, số spans và số calls không bị hiểu là cùng một đại lượng.

### Bước 6: Viết một thông báo điều tra

Viết thông báo ngắn có ứng dụng, môi trường, cohort, thay đổi quan sát được và link loại bằng chứng cần mở. Giữ rõ mức độ chắc chắn của kết luận.

### Câu hỏi tự kiểm tra

- Vì sao GPU utilization bình thường không chứng minh câu trả lời đúng?
- Một workflow có thể chứa bao nhiêu LLM calls và tool calls?
- Agent Observability và Datadog Agent khác vai trò như thế nào?
- Khi dùng provider API, phần GPU nào nằm ngoài phạm vi quan sát trực tiếp?
- Vì sao HTTP 200 chưa đủ làm điều kiện tác vụ thành công?
- Tại sao không cộng duration root với duration mọi span con?
- TTFT của một call nội bộ khác thời gian người dùng thấy đầu ra ra sao?
- Chất lượng retrieval và chất lượng sinh câu trả lời cần được phân biệt thế nào?
- Vì sao tỷ lệ lỗi trên tập được đánh giá chưa chắc là tỷ lệ lỗi toàn bộ traffic?
- Chi phí model, chi phí tài nguyên và chi phí observability khác phạm vi ở đâu?
- Những định danh nào giúp nối workflow với APM và deployment?
- Khi cost tăng nhưng hạ tầng ổn định, cần xem những thay đổi nào trong workflow?
- Một correlation cùng thời điểm còn thiếu gì để trở thành kết luận nguyên nhân?
- Khi thiếu trace hoặc usage, nên biểu diễn phần chưa biết như thế nào?

Cách phân biệt hữu ích là bắt đầu từ câu hỏi cần trả lời, chọn đúng đơn vị quan sát rồi nối bằng chứng qua các lớp. LLM workflow giải thích công việc ứng dụng đã thực hiện; hạ tầng giải thích điều kiện phục vụ công việc; evaluation và kết quả nghiệp vụ cho biết công việc đó có đáp ứng mục tiêu sử dụng hay không.
