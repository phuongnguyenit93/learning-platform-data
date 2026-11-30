# Tracing lời gọi model, tool, retrieval và chuỗi xử lý

Một câu trả lời AI chậm có thể đến từ model, vector search, API công cụ, hàng đợi hoặc một vòng retry mà người dùng không nhìn thấy. Nếu chỉ ghi tổng thời gian HTTP request, đội vận hành khó biết phải tối ưu thành phần nào. Nếu chỉ trace model call, những phần còn lại của hành trình vẫn nằm ngoài bằng chứng.

Tracing ứng dụng AI cần biểu diễn các bước thực thi có quan hệ với nhau: yêu cầu đầu vào, orchestration, retrieval, lời gọi model, quyết định dùng tool, lần chạy tool và câu trả lời cuối. Mỗi span cần có ranh giới, loại thao tác và dữ liệu đủ để giải thích điều đã xảy ra.

Tài liệu Datadog hiện dùng tên Agent Observability cho khả năng quan sát các ứng dụng LLM; các SDK và đường tài liệu vẫn có định danh như `llmobs`. Một trace có thể đại diện inference riêng, workflow cố định hoặc hoạt động agent. [Agent Observability overview](https://docs.datadoghq.com/llm_observability/).

## 1. Bắt đầu từ một lượt xử lý có đầu và cuối rõ ràng

Ví dụ ứng dụng hỗ trợ vận hành nhận câu hỏi lab: “Dịch vụ demo có đang bảo trì không?”. Luồng có thể:

1. Chuẩn hóa input đã được phép xử lý.
2. Tìm tài liệu chính sách trong kho tri thức.
3. Gọi model với câu hỏi và context.
4. Nhận yêu cầu dùng tool kiểm tra trạng thái dịch vụ demo.
5. Thực thi tool với quyền và tham số đã kiểm tra.
6. Gọi model lần nữa để tổng hợp câu trả lời.
7. Trả kết quả về ứng dụng gọi.

Trace cho lượt này phải giúp trả lời: bước nào lâu, có bước nào lỗi, model nào được gọi mấy lần và retrieval/tool output nào liên quan tới kết quả. Đây là các thao tác quan sát được của hệ thống, không phải bản ghi mọi suy nghĩ nội bộ của model.

```text
answer_request                       workflow
├── normalize_question              task
├── search_knowledge                retrieval
├── request_tool_plan               llm
├── read_service_status             tool
└── compose_answer                  llm
```

Cây trên là thiết kế minh họa. Trong ứng dụng agent chọn bước động, root có thể là agent span và có các vòng hoặc workflow con khác. Tên span phải phản ánh thao tác ổn định, không ghép toàn bộ câu hỏi hoặc user ID vào tên.

### Phân biệt lượt xử lý, session và request ID

| Định danh | Vai trò |
|---|---|
| Trace/span context | Nối các thao tác có quan hệ thực thi |
| Business request ID | Tra cứu cùng một yêu cầu qua ứng dụng, logs hoặc hệ thống nghiệp vụ |
| Session ID | Nhóm nhiều lượt trong một phiên hội thoại nếu cần |
| Application/service/version | Xác định ứng dụng, dịch vụ và bản phát hành tạo dữ liệu |

Một session có thể chứa nhiều traces của nhiều lượt. Hai spans có cùng request ID do bạn gắn không tự trở thành cha–con. Không tự tạo trace IDs bằng cách sao chép user/session ID; dùng cơ chế context của tracing SDK.

## 2. Chọn span kind theo thao tác thực sự

Datadog cung cấp các kinds để mô tả workflow, agent, model và những bước hỗ trợ. [Span kinds](https://docs.datadoghq.com/llm_observability/quickstart/terms/).

| Kind | Dùng cho | Thông tin nên quan sát |
|---|---|---|
| `workflow` | Một chuỗi bước được orchestration theo cấu trúc xác định | Input/output tổng thể và kết quả luồng |
| `agent` | Chuỗi thao tác do model/agent quyết định động | Các quyết định, vòng thực thi và bước con quan sát được |
| `llm` | Một lần gọi inference | Model/provider, messages được phép ghi, usage, latency, error |
| `retrieval` | Lấy dữ liệu từ nguồn tri thức | Query phù hợp, documents/ranking và nguồn dữ liệu |
| `embedding` | Tạo vector biểu diễn | Model embedding và thông tin về input/output cần thiết |
| `tool` | Thực thi chương trình hoặc gọi dịch vụ/công cụ | Tool name, arguments đã kiểm soát, outcome |
| `task` | Bước xử lý cục bộ hỗ trợ luồng | Chuẩn hóa, định dạng hoặc kiểm tra dữ liệu |

Không tạo một `llm` span cho mọi hàm chỉ vì chúng nằm trong ứng dụng AI. Vector search và model generation là hai hoạt động khác nhau. Một bước format câu trả lời cục bộ cũng không nên được tính như một inference.

### Model yêu cầu tool và tool thực thi là hai sự kiện

Lần model trả về `tool_call` cho biết nó yêu cầu dùng một công cụ. Tool span cần bao quanh phần code thực sự thực thi yêu cầu đó. Có thể model đề xuất tool nhưng dispatcher từ chối, bị hủy hoặc chưa chạy; thiếu tool span trong trường hợp này không luôn là lỗi instrumentation.

Ví dụ:

```text
LLM output: yêu cầu read_service_status cho service demo
Dispatcher: kiểm tra tool name và quyền/tham số
Tool execution: gọi status API trong phạm vi cho phép
LLM input tiếp theo: nhận tool result để tổng hợp
```

Giữ tool-call identifier nếu ứng dụng/provider cung cấp và chính sách cho phép, để đối chiếu yêu cầu với kết quả. Định danh đó hỗ trợ correlation; parent context vẫn là cơ chế biểu diễn cây thực thi.

### Retrieval không chỉ là một HTTP call

Ở lớp APM, vector database có thể là một request HTTP/database. Ở lớp AI, cần biết nó là retrieval nào, trả context gì theo chính sách và context đó được dùng ở lượt model nào.

Nên phân biệt query embedding, search, rerank và prompt assembly khi các bước này tồn tại và đủ quan trọng. Không gộp tất cả vào tên `LLM request`, vì điều đó làm mất khả năng giải thích bottleneck trước inference.

## 3. Xác định ranh giới và hợp đồng dữ liệu của từng span

Trước khi thêm decorators hoặc wrappers, viết một bản đồ ngắn:

| Operation | Bắt đầu | Kết thúc | Outcome |
|---|---|---|---|
| Root workflow | Nhận input hợp lệ của lượt | Trả kết quả hoặc kết thúc lỗi/hủy | Success, failure hoặc trạng thái app đã định nghĩa |
| Retrieval | Trước truy vấn nguồn tri thức | Có kết quả hoặc lỗi truy xuất | Tập context được phép quan sát |
| LLM inference | Trước gửi request model | Hoàn tất response/stream hoặc lỗi/hủy | Model output và usage thực có |
| Tool execution | Sau khi yêu cầu được chấp thuận để thực thi | Tool trả kết quả hoặc thất bại | Kết quả và lỗi đã phân loại |
| Local task | Trước xử lý cục bộ | Có output hoặc exception | Chuyển đổi/kiểm tra tương ứng |

Ghi các trường hữu ích theo phạm vi:

```text
Ứng dụng: ml_app, service, env, version
Luồng: operation ổn định, loại hành trình, prompt/index/tool version nếu có
Model: tên model/provider thực tế, tham số được phép ghi, usage hiện có
Retrieval: index/version, top-k, số kết quả, document IDs đã được phép
Tool: tên, attempt, trạng thái, lớp lỗi và thời gian
Correlation: trace context và request/session IDs được quản lý phù hợp
```

Đây là gợi ý thiết kế metadata, không phải mọi key đều là field tự động hay tag có sẵn trong Datadog metrics. Tên keys tùy biến cần được quy ước và kiểm tra trên dữ liệu đã gửi.

### Tránh sao chép payload không cần thiết

Raw prompts, documents và tool arguments có thể chứa dữ liệu nhạy cảm. Quyết định ghi gì trước khi bật auto instrumentation; metadata và document IDs đôi khi đã đủ cho câu hỏi điều tra.

Datadog hỗ trợ span processors để sửa, che hoặc loại bỏ dữ liệu trước khi gửi. Cần kiểm chứng policy ở cả spans manual lẫn tự động và ở cả error messages/tool results. [Agent Observability data governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Việc che dữ liệu trong telemetry không tự thay đổi payload ứng dụng đã gửi tới model/tool. Đó là các luồng dữ liệu khác nhau và phải được quản lý theo thiết kế của ứng dụng.

## 4. Kết hợp tự động và thủ công có chủ đích

Automatic instrumentation giúp thu các providers/frameworks được hỗ trợ; thao tác custom dùng SDK, hoặc đường OpenTelemetry/HTTP API phù hợp. Phạm vi hỗ trợ phụ thuộc ngôn ngữ, library và phiên bản. [Instrumentation approaches](https://docs.datadoghq.com/llm_observability/instrument/).

Một kế hoạch triển khai thường là:

1. Xác định phiên bản SDK, framework, provider client và đường export.
2. Khởi tạo instrumentation sớm theo hướng dẫn ngôn ngữ, trước các imports cần patch.
3. Kiểm tra các inference/framework operations đã được tự động trace.
4. Thêm root workflow/agent và những retrieval/tool/task custom còn thiếu.
5. Ghi thử dữ liệu lab để kiểm tra cây spans và payload policy.

Không thêm một manual `llm` wrapper quanh cùng provider call đã được thu tự động rồi cộng cả hai như hai inference. Ngược lại, workflow chứa một LLM span và HTTP span bên dưới có thể là ba lớp quan sát hợp lệ của cùng hành trình; không phải mọi span lồng nhau đều trùng dữ liệu.

Kiểm tra integration list của đúng stack thay vì suy từ việc thư viện “tương tự” một framework được hỗ trợ. [Automatic instrumentation coverage](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

## 5. Ví dụ manual tracing cho luồng lab

Ví dụ Python dưới đây minh họa cách đặt spans bằng SDK Datadog. Các fragments cần được ghép vào ứng dụng lab có dependency/version tương thích; chúng không triển khai một provider client, vector database hay status service hoàn chỉnh.

### Khởi tạo một đường instrumentation

Một lựa chọn cho lab là manual instrumentation gửi agentless từ backend. API key được cấp qua cơ chế secrets của môi trường, không ghi literal vào code:

```python
import os
from ddtrace.llmobs import LLMObs

LLMObs.enable(
    ml_app="ops-assistant-lab",
    site=os.environ["DD_SITE"],
    api_key=os.environ["DD_API_KEY"],
    agentless_enabled=True,
    integrations_enabled=False,
)
```

Đường này cố ý tắt integrations tự động để dễ thấy các spans manual của ví dụ. Không kết hợp cách enable trong code với `ddtrace-run` mà không theo hướng dẫn setup. Trong ứng dụng đang có auto instrumentation, giữ cấu hình phù hợp và chỉ bổ sung thao tác thiếu. [SDK setup and manual spans](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

Đồng thời cấu hình environment/service/version theo quy ước backend, ví dụ `env=lab`, `service=ops-assistant-api`, `version=lab-1`. Chúng là context vận hành, còn `ml_app` nhóm ứng dụng AI; ghi cả hai khi tìm trace. Site, API key, Agent/agentless và khả năng gửi dữ liệu phải phù hợp đường triển khai thực tế.

### Hợp đồng các adapters trong ứng dụng lab

Đoạn orchestration tiếp theo giả định có đối tượng `adapters` do ứng dụng cung cấp:

| Adapter | Contract của ví dụ |
|---|---|
| `search(question)` | Trả documents lab đã được phép ghi, mỗi document có `id`, `name`, `text`, `score` |
| `generate(messages, phase=...)` | Trả `text`, `usage` nếu có và `requested_tool` ở bước plan |
| `read_demo_status(arguments)` | Chỉ đọc trạng thái service demo được cho phép, trả chuỗi kết quả an toàn |

`requested_tool` là cấu trúc nội bộ của adapter lab, không phải field chuẩn chung của mọi model API. Provider-specific response cần được adapter chuyển thành contract này. Dữ liệu trong `messages`, documents và tool result của lab đều phải là dữ liệu giả/được chấp thuận để ghi.

```python
from ddtrace.llmobs import LLMObs
from ddtrace.llmobs.decorators import workflow, retrieval, tool, llm

@retrieval(name="search_knowledge")
def fetch_context(question):
    documents = adapters.search(question)
    LLMObs.annotate(
        input_data=question,
        output_data=documents,
        metadata={"knowledge_index": "ops-lab-v1"},
    )
    return documents

@tool(name="read_service_status")
def read_status(arguments):
    result = adapters.read_demo_status(arguments)
    LLMObs.annotate(input_data=arguments, output_data=result)
    return result

@llm(
    name="invoke_model",
    model_name="lab-model-v1",
    model_provider="custom",
)
def infer(messages, phase):
    response = adapters.generate(messages, phase=phase)
    usage = response.get("usage", {})
    token_metrics = {
        key: usage[key]
        for key in ("input_tokens", "output_tokens", "total_tokens")
        if key in usage
    }
    LLMObs.annotate(
        input_data=messages,
        output_data=[{
            "role": "assistant",
            "content": response.get("text", ""),
        }],
        metadata={"phase": phase},
        metrics=token_metrics,
    )
    return response

@workflow(name="answer_request")
def answer_request(question):
    LLMObs.annotate(tags={"journey": "service-status-lab"})
    documents = fetch_context(question)
    context = "\n".join(doc["text"] for doc in documents)
    messages = [{
        "role": "user",
        "content": f"Lab question: {question}\nLab context: {context}",
    }]
    plan = infer(messages, phase="plan")
    requested = plan.get("requested_tool")
    if requested:
        if requested["name"] != "read_demo_status":
            raise ValueError("Tool is outside the lab allowlist")
        result = read_status(requested["arguments"])
        messages.append({"role": "assistant", "content": plan["text"]})
        messages.append({"role": "tool", "content": result})
    final = infer(messages, phase="answer")
    return final["text"]
```

`lab-model-v1` và `custom` chỉ định danh model adapter của ví dụ. Với provider thật, ghi tên model/provider thực tế; không giữ nhãn lab để rồi đọc sai breakdown hoặc estimated cost. Token counts phải lấy từ response/adapter có căn cứ. Không bịa usage khi provider không trả dữ liệu đó.

Trong fragment, model plan được adapter chuyển thành yêu cầu tool rồi dispatcher mới thực thi. Ứng dụng phải kiểm tra cả arguments và quyền bên trong adapter trước khi gọi dịch vụ; tên tool nằm trong allowlist chưa đủ để chấp nhận mọi target/tham số.

Ví dụ chỉ annotate output text để trình bày ranh giới calls. Nếu cần xem structured tool calls/results trong LLM messages, ánh xạ dữ liệu theo định dạng SDK/provider tương ứng và giữ tool-call IDs khi phù hợp. Định dạng documents dành cho retrieval cũng khác output messages dành cho `llm`. [Span I/O formats](https://docs.datadoghq.com/llm_observability/instrument/api/#api-standards).

### Cây mong đợi

Với lượt có yêu cầu tool, root chứa retrieval, inference plan, tool và inference answer. Nếu adapter không yêu cầu tool, không nên tạo một tool span giả chỉ để cây luôn đủ các nút.

Các decorators tạo quan hệ lồng nhau khi thao tác con chạy trong active context của cha. Việc gọi một helper ngoài phạm vi workflow, hoặc kết thúc root trước công việc nền, có thể làm cây khác thiết kế. Dùng một lượt lab để kiểm tra parent IDs và thời gian thay vì chỉ kiểm tra “đã có nhiều spans”.

## 6. Giữ context qua async và nhiều dịch vụ

Một workflow thường đi qua HTTP API, queue hoặc worker khác. Trace sẽ bị đứt nếu context không được truyền và kích hoạt đúng ở nơi nhận.

Mô hình cần giữ:

```text
Dịch vụ A có active span
  → inject context vào carrier của request/message
  → transport truyền carrier tới B
  → B extract/activate context trước khi tạo span con
  → B thực thi và đóng spans theo lifecycle của nó
```

Các integrations được hỗ trợ có thể làm một phần việc này tự động. Với đường custom, dùng API propagation của đúng SDK/ngôn ngữ; không sao chép trace ID vào một field rồi cho rằng đã có đủ context.

Ví dụ Python SDK có các helpers cho headers. Phía nhận phải kích hoạt context trước khi bắt đầu span cần nối. Các SDK khác có thể dùng cơ chế propagation APM chung; không áp tên API Python sang mọi ngôn ngữ. [Distributed tracing in Agent Observability](https://docs.datadoghq.com/llm_observability/instrument/sdk/#distributed-tracing).

Chỉ truyền headers/context trong phạm vi tin cậy và theo policy hệ thống. Không tự gửi toàn bộ headers, auth tokens hoặc baggage tới mọi tool bên thứ ba. Carrier tracing và payload nghiệp vụ có vai trò khác nhau.

### Async không đồng nghĩa tự mất context, cũng không tự bảo đảm đúng context

Đối chiếu hỗ trợ của runtime/framework cho coroutine, threads, executors, callbacks và queue workers. Hai vấn đề hay gặp là:

- Công việc con tạo span sau khi root đã kết thúc hoặc không còn active context phù hợp.
- Task của request này kế thừa nhầm context của request khác do quản lý lifecycle sai.

Khi chạy song song hai retrievals, mỗi operation cần span riêng dưới cùng phạm vi orchestration đúng. Nếu công việc độc lập được xử lý sau response, ghi rõ lifecycle và dùng quan hệ context/link mà SDK hỗ trợ phù hợp, thay vì kéo dài giả tạo một request cha cho tới khi mọi việc toàn hệ thống kết thúc.

Session ID giúp tìm các lượt trong hội thoại nhưng không sửa được context propagation. Kiểm tra bằng parent-child relationships của một lượt được chọn, không chỉ bằng việc search ra cùng session.

## 7. Đo latency của model, tool và toàn luồng

| Đại lượng | Cách đọc |
|---|---|
| Root duration | Thời gian trong ranh giới orchestration đã định nghĩa |
| LLM duration | Thời gian của inference trong ranh giới client/SDK đang đo |
| Retrieval duration | Thời gian truy xuất context ở bước đó |
| Tool duration | Thời gian thực thi công cụ, gồm đường gọi của operation |
| TTFT khi có dữ liệu | Thời gian tới output đầu tiên theo điểm đo của instrumentation |
| Queue hoặc app overhead | Phần thời gian cần instrumentation tương ứng để giải thích |

Không cộng duration của parent và tất cả children để ra end-to-end latency. Với parallel calls, cộng duration các nhánh cũng có thể lớn hơn thời gian người dùng chờ. Đọc waterfall, các khoảng chồng lấp và đường quyết định khi nào kết quả sẵn sàng.

Ví dụ hai retrievals chạy song song mỗi cái 400 ms, sau đó model chạy 900 ms. Chỉ cộng hai retrievals thành 800 ms rồi thêm model sẽ sai với đường đi song song lý tưởng. Cần xem cả overhead, thời điểm bắt đầu và bước đợi nhánh chậm nhất.

### Streaming phải giữ đúng điểm kết thúc

Một API trả iterator/stream object chưa có nghĩa model đã phát xong response. Nếu span kết thúc ngay khi tạo iterator, duration và errors có thể bỏ lỡ phần streaming thực tế.

Xác định first output, stream completion, cancellation và usage được trả ở cuối. Nếu stream bị ngắt, đừng ghi full success hoặc tự suy ra output tokens chỉ từ vài chunks nhận được. Giữ trạng thái app và những trường thực sự biết.

Datadog có metrics TTFT và generation timing khi spans chứa timing hợp lệ; đơn vị và điểm đo cần được đọc theo instrumentation đang dùng. Thiếu timing không tương đương 0, và TTFT ở gateway/client không tự bằng thời gian tới token hiển thị trên màn hình người dùng. [Agent Observability timing metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

## 8. Giữ bằng chứng từng attempt, fallback và lỗi

Một workflow có thể thành công sau khi model hoặc tool đã thất bại ở attempt đầu. Root success và child failure cùng tồn tại là dữ liệu hợp lý nếu phản ánh đúng lifecycle.

Ví dụ:

```text
answer_request                         thành công với fallback
├── search_knowledge                   thành công
├── invoke_model attempt 1             provider timeout
├── invoke_model attempt 2             thành công
├── read_service_status                tool không truy cập được
└── compose_answer                     trả câu trả lời giới hạn theo policy
```

Nếu ứng dụng có explicit retries, trace nên cho biết từng lần gọi thực xảy ra và outcome của nó. Ghi attempt/retry reason theo convention khi cần. Không tạo thêm một inference “ảo” chỉ để biểu diễn tổng retries rồi cộng cả span tổng vào token/cost như một call nữa.

Lỗi trả bằng HTTP 200 hoặc một object có trường lỗi nghiệp vụ vẫn cần được ứng dụng diễn giải đúng. Nếu adapter bắt mọi exception và trả chuỗi “không có thông tin”, span có thể trông thành công dù tool đã gặp sự cố. Giữ lớp lỗi thật và trạng thái fallback của workflow, theo cách ghi error của SDK đang dùng.

Ngược lại, root không nhất thiết phải là error chỉ vì một tool không bắt buộc fail rồi ứng dụng trả kết quả hợp lệ theo contract. Điều quan trọng là người xem biết bước nào fail, fallback nào được dùng và giới hạn của kết quả cuối.

### Cancellation và giới hạn vòng lặp

Agent có thể gọi lại cùng tool hoặc model nhiều lần. Trace cần giúp đếm vòng, nhận ra timeout budget và điểm dừng. Dùng tên operation ổn định, thêm metadata hữu hạn về bước/vòng nếu cần, không sinh một tên span mới từ toàn bộ output mỗi lần.

Nếu người dùng hủy request, phân biệt cancellation với lỗi provider. Nếu ngân sách thời gian hoặc số vòng bị vượt, ghi outcome đó theo contract app. Không để một response bị cắt được mô tả như đã hoàn tất mọi bước.

Error messages và stack traces cũng phải được xử lý theo policy dữ liệu. Đừng ghi nguyên request headers, connection strings hoặc tool arguments chứa secrets chỉ vì chúng nằm trong exception.

## 9. Token usage và chi phí phải gắn đúng inference

Với mỗi model call, giữ tên model/provider thực tế và usage mà provider hoặc adapter biết chắc. Các trường thường gặp là `input_tokens`, `output_tokens`, `total_tokens`; một số providers còn có cache/reasoning usage với cách tính riêng.

Không gán 0 cho trường thiếu chỉ để dashboard không có ô trống. “Không có usage” và “usage bằng 0” là hai kết luận khác nhau. Cũng không cộng cache/reasoning counters vào tổng nếu chưa biết chúng đã được tính trong nhóm nào của provider.

Một câu hỏi có hai lần gọi model phải có usage cho cả hai nếu được cung cấp. Context retrieval được đưa vào nhiều prompts có thể làm input tokens tăng qua từng call; điều đó không phải tự động là instrumentation trùng.

Để tổng hợp một lượt xử lý:

```text
Token/cost của lượt = tổng các inference thực sự thuộc lượt,
                     trong phần usage/cost quan sát được
```

Giữ các điều kiện của phép tính:

- Không cộng lại cùng một call ở cả framework wrapper và provider wrapper.
- Không cộng token metrics của parent đã chứa tổng con như thể là call mới.
- Không bỏ qua attempts thất bại khi chúng có usage/cost thực được cung cấp.
- Không khẳng định đã có đầy đủ chi phí nếu một phần calls không trả usage hoặc không có pricing phù hợp.

SDK phân biệt số liệu numeric annotate trên span với platform metrics được tạo từ các keys được nhận diện. Estimated cost cần model/provider và dữ liệu phù hợp; custom model có thể cần cost annotation riêng. Đối chiếu hướng dẫn cost của stack đang dùng, không coi estimated trace cost là hóa đơn provider. [Token and cost annotations](https://docs.datadoghq.com/llm_observability/instrument/sdk/#cost-monitoring).

Tags tùy biến trên spans không tự trở thành dimensions của mọi Agent Observability metric. Kiểm tra supported tags của metric và cấu hình custom tags cho token/cost khi cần, đồng thời tránh request ID hoặc raw query tạo cardinality lớn. [Agent Observability metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

## 10. Retrieval đúng kỹ thuật chưa chứng minh câu trả lời đúng

Một retrieval span có duration thấp và không error chỉ chứng minh operation đã chạy theo những gì instrumentation thấy. Context có thể sai chủ đề, index lỗi thời hoặc không có quyền phù hợp; model vẫn có thể tạo câu trả lời nghe hợp lý nhưng không dựa trên tài liệu.

Khi điều tra chất lượng RAG, theo mạch:

```text
Question/query
  → embedding/search/rerank nếu có
  → documents được chọn và phiên bản nguồn
  → context được đưa vào prompt
  → model output và citations nếu app có
  → evaluation/feedback phù hợp
```

Document score là tín hiệu theo thuật toán/index, không mặc định là xác suất câu trả lời đúng. Không so trực tiếp một score từ hệ thống này với score của hệ thống khác khi định nghĩa khác nhau.

Nếu ghi documents, giữ định danh và cấu trúc output theo retrieval schema. Nếu policy chỉ cho phép metadata, dùng IDs/version/count và nguồn tham chiếu có kiểm soát; ghi giới hạn rằng người điều tra không xem được toàn văn context từ trace.

Quality evaluations là lớp bổ sung bên cạnh operational tracing. Datadog có thể gắn evaluation results với spans; lỗi kỹ thuật, độ trễ và đánh giá chất lượng là các loại bằng chứng khác nhau. [Managed evaluations](https://docs.datadoghq.com/llm_observability/investigate/evaluations/managed_evaluations/).

Để so sánh prompt/index/model versions, giữ phiên bản rõ và một tập yêu cầu đánh giá phù hợp. Thay prompt rồi thấy một trace nhanh hơn chưa đủ kết luận phiên bản mới tốt hơn về chất lượng hoặc chi phí trên toàn bộ traffic.

## 11. Kiểm tra trace sau khi instrument

Chọn một lượt lab đã biết trình tự. Đối chiếu cây thực tế với các bước app đã thực hiện:

| Điều cần kiểm tra | Dấu hiệu cần điều tra |
|---|---|
| Có một root đúng lifecycle của lượt | Nhiều roots rời cho cùng chuỗi đồng bộ, hoặc root kết thúc quá sớm |
| Có inference thực sự được gọi | Thiếu provider call hoặc đếm đôi cùng operation |
| Có retrieval/tool tùy đường đi | Bước app đã chạy nhưng không có span, hoặc span giả cho bước chưa chạy |
| Context đúng giữa dịch vụ/tasks | Spans mồ côi, gắn nhầm parent hoặc khác request |
| Thời gian hợp lý | Child vượt ngoài ranh giới do lifecycle/context sai, hoặc streaming kết thúc sớm |
| I/O và metadata phù hợp | Raw secrets, payload quá lớn, documents/messages bị map sai |
| Outcome chính xác | Tool fail nhưng mọi spans đều success, hoặc fallback hợp lệ bị diễn giải sai |
| Usage có nguồn | Tokens tự điền, thiếu usage bị đổi thành 0 hoặc cost bị cộng lặp |

Khi trace không có hoặc không đủ, kiểm tra `ml_app`, site, SDK enable, supported integration, exporter/transport và sampling policy. Có APM HTTP spans không tự bảo đảm đã có semantic spans cho model/retrieval/tool trong Agent Observability.

Nếu dùng OpenTelemetry, cần mapping/semantic conventions được Datadog hỗ trợ cho đường ingest đó. Một span APM chung chỉ đặt tên chứa chữ `llm` không tự đủ dữ liệu AI có cấu trúc. [OpenTelemetry instrumentation](https://docs.datadoghq.com/llm_observability/instrument/otel_instrumentation/).

### Một trình tự điều tra latency hoặc failure

1. Lọc đúng application, environment, version và khoảng thời gian.
2. Mở root của lượt bị ảnh hưởng, xác nhận input/context được phép xem.
3. Xem waterfall để tìm nhánh quyết định thời gian hoàn tất.
4. Đọc retrieval/tool/model span liên quan, kể cả attempts và fallback.
5. Nối tới APM/logs/metrics của dependency khi đã có instrumentation/correlation phù hợp.
6. So với lượt có điều kiện tương đương trước khi kết luận nguyên nhân.

Một tool span chậm có thể do API ngoài chậm, queue hoặc adapter local; cần xem các spans/timings hỗ trợ. Một model call chậm có thể liên quan input dài, output dài, provider latency hoặc retries. Trace chỉ đáng tin khi ranh giới đo và dữ liệu usage được hiểu đúng.

## 12. Thực hành trên một workflow lab

Bố trí một ứng dụng nhỏ theo hợp đồng adapters của ví dụ, dùng tài liệu và trạng thái service giả. Có thể dùng model adapter giả cho phép kiểm tra cây spans mà chưa gọi provider thật; các latency/usage giả chỉ được gắn nhãn lab, không dùng như số liệu vận hành hoặc pricing thật.

### A. Baseline một lượt có retrieval và tool

Khởi tạo instrumentation theo phiên bản SDK đã chọn, chọn đường auto/manual rõ ràng và policy I/O trước khi gửi dữ liệu. Tạo một lượt mà plan yêu cầu `read_demo_status`, adapter chỉ đọc đúng service demo và synthesis trả câu trả lời cuối.

Trong Datadog, tìm trace theo `ml_app`, environment và khoảng thời gian. Ghi root và các spans con quan sát được, số inference, tool name và version của dữ liệu lab. Đối chiếu thứ tự, parent relationships và outcome với log điều khiển đã loại dữ liệu nhạy cảm.

Cây phải phản ánh những gì xảy ra, không phải hình được tạo thêm cho giống sơ đồ. Nếu có task chuẩn hóa hoặc embedding thật trong lab, bổ sung loại span tương ứng; nếu chưa có, không giả lập rằng ứng dụng production luôn có bước đó.

### B. Làm chậm riêng một bước

Nếu adapter lab hỗ trợ chế độ phản hồi chậm có kiểm soát, áp dụng cho retrieval rồi cho tool trong các lượt riêng. Xem duration/critical path thay đổi ở đâu và root tăng thế nào. Không tạo tải lên một dịch vụ bên ngoài chỉ để làm bài thực hành.

Nếu thử nhánh song song, kiểm tra các spans chồng lấp hợp lý và parent context không đổi sang request khác. Lưu khác biệt giữa tổng durations con và thời gian thực của luồng.

### C. Tạo lỗi rồi fallback theo contract

Cho tool lab trả lỗi có kiểm soát. Kiểm tra span lỗi, attempt nếu có và outcome của root khi app dùng fallback. Tiếp theo, thử trường hợp lỗi không được phục hồi để so sánh kết thúc workflow.

Giữ message lỗi an toàn và không để handler xóa bằng chứng. Nếu mọi spans vẫn success khi tool thực sự fail, sửa cách ghi trạng thái trước khi dùng dashboard để đánh giá reliability.

### D. Kiểm tra privacy và dữ liệu thiếu

Dùng một chuỗi sentinel giả trong input/tool result của lab để xác nhận policy telemetry đã loại hoặc che đúng nơi cần. Kiểm tra cả spans tự động, manual và error paths. Không dùng secret thật làm sentinel thử nghiệm.

Tạo một response mock không có token usage và xác nhận không bị biến thành 0/tổng bịa. Nếu lab có streaming, kiểm tra completion/cancellation và điểm đo first output theo instrumentation được dùng.

### E. Ghi kết quả và giới hạn

```text
Application / service / environment / version:
SDK, framework và đường export:
Auto/manual operations:
Trace/root của lượt baseline:
Model calls, retrieval và tool thực tế:
Parent context qua async/dịch vụ nếu đã kiểm chứng:
Error/retry/fallback đã quan sát:
Nguồn usage/cost và phần còn thiếu:
I/O policy và kết quả sentinel lab:
Sampling policy:
Khoảng trống instrumentation và bước tiếp theo:
```

Nếu một tình huống chưa được chạy hoặc chưa có hạ tầng hỗ trợ, ghi là chưa kiểm chứng. Các bước này là kế hoạch thực hành; không lấy bản code mẫu làm bằng chứng đã có telemetry trong tài khoản Datadog.

## 13. Mở rộng có kiểm soát

Sau baseline, mở rộng sang thêm provider/framework, parallel branches hoặc worker phân tán từng phần. Giữ tên operations ổn định, phiên bản prompt/index/tool rõ và quan sát số spans trên mỗi lượt để nhận ra vòng gọi hoặc instrumentation tăng bất thường.

Chọn sampling và mức I/O theo nhu cầu điều tra, độ nhạy dữ liệu và chi phí thu thập. Không bật toàn bộ payload cho mọi request chỉ để tránh thiết kế metadata. Đồng thời, ghi rõ sampling để người đọc không suy từ số spans nhìn thấy thành toàn bộ số calls của hệ thống.

Bài thực hành đạt mục tiêu khi người học dựng được trace có nghĩa cho một lượt AI, giải thích từng model/retrieval/tool operation và lần theo được bottleneck hoặc failure mà không đếm lặp usage. Từ cây thực thi đúng và dữ liệu được kiểm soát, metrics, logs, APM và evaluations mới bổ sung được các góc nhìn hữu ích cho vận hành ứng dụng AI.