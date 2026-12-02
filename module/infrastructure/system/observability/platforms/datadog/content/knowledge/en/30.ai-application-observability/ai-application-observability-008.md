# Điều kiện SDK, site và giới hạn tích hợp theo ứng dụng

Một ứng dụng có Datadog APM chưa chắc đã thu được model calls dưới dạng AI spans. Một provider client được hỗ trợ trong Python chưa chắc có cùng coverage ở Node.js hoặc Java. Một tính năng có trong tài liệu cũng cần được đối chiếu với site, quyền và phiên bản đang triển khai.

Để tích hợp quan sát AI đáng tin cậy, cần kiểm tra cả chuỗi: runtime chạy được SDK, library/method được instrument, dữ liệu đi tới đúng Datadog site/account, người dùng có quyền xem và tính năng cần dùng thực sự có bằng chứng trên ứng dụng đó.

Tài liệu Datadog hiện gọi khả năng này là Agent Observability, với định danh SDK/đường tài liệu như `llmobs`. Bài học tập trung vào điều kiện và giới hạn triển khai; các số phiên bản nêu để minh họa cách đối chiếu, không phải khuyến nghị giữ mãi một release cũ.

## 1. Kiểm tra nhiều lớp hỗ trợ

```mermaid
flowchart LR
    R[Runtime và nền tảng] --> S[SDK/tracer branch]
    S --> F[Framework/provider và methods]
    F --> C[Tính năng AI cần dùng]
    C --> T[Transport và Datadog site]
    T --> A[Account, quyền và dữ liệu hiển thị]
```

Các lớp này có thể đạt khác nhau:

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| Dependency cài được | Package resolve trong môi trường đó | Mọi integration đã hoạt động |
| Có HTTP spans APM | Một phần tracing hạ tầng chạy | Đã có semantic LLM/retrieval/tool spans |
| Có một LLM span manual | Đường gửi và kiểu span đó hoạt động trong lượt thử | Framework auto tracing, prompt tracking và streaming đều đủ |
| Có dữ liệu ở một site | Luồng gửi tới site đó có bằng chứng | Site khác hoặc mọi tính năng đều được bật |
| Admin xem được trace | Dữ liệu tồn tại với quyền đó | Team ứng dụng đã có quyền cần thiết |
| Một model call có usage | Call đó có usage được thu | Toàn bộ calls/providers đều có đủ token/cost |

Mỗi kết luận cần đi cùng phạm vi ứng dụng, SDK, site và một ví dụ thực thi. Không ghi “đã hỗ trợ AI Observability” như trạng thái duy nhất nếu thực tế mới kiểm chứng một phần.

## 2. Lập inventory cho ứng dụng trước khi chọn cách tích hợp

Một bản inventory ngắn:

```text
Ứng dụng/owner và chức năng AI:
Language/runtime/OS/architecture:
SDK/tracer package, major/minor và cách khởi tạo:
Framework/provider clients và versions thực tế:
Modules/startup: Python import, Node CJS/ESM, Java agent hoặc đường khác:
API/methods được app gọi, sync/async/streaming:
Các wrappers/gateways/tool/retrieval adapters riêng:
Datadog site/account và quyền mục tiêu:
Agent/agentless/OTel/API transport:
ml_app, service, env và release identity:
Các tính năng bắt buộc và policy payload:
```

Giữ package version thực được resolve trong môi trường triển khai, không chỉ range trong manifest. Cùng một repository có thể có API server, background worker và serverless function với runtimes/startup khác nhau; mỗi thành phần cần được đánh giá đúng context.

Phân biệt mục tiêu:

- Chỉ thu latency/error và model calls.
- Quan sát toàn workflow, tools, retrieval và context qua services.
- Liên kết prompt/version hoặc agent attribution.
- Theo dõi usage/cost, streaming timing hoặc evaluations.
- Quản lý dữ liệu, sampling và phân quyền theo ứng dụng.

Mỗi mục tiêu có thể có yêu cầu phiên bản riêng. Không lấy minimum của một mục tiêu làm minimum cho tất cả.

## 3. Đối chiếu SDK với runtime và vòng đời hỗ trợ

Datadog có SDKs cho Python, Node.js, Java và Go; Go hiện được mô tả experimental và manual instrumentation only. Coverage giữa các ngôn ngữ khác nhau. [Agent Observability SDKs](https://docs.datadoghq.com/llm_observability/instrument/sdk/).

| Stack | Điều kiện cần kiểm tra |
|---|---|
| Python | Python runtime, nhánh `ddtrace`, OS/architecture và startup/import order |
| Node.js | Node runtime, nhánh `dd-trace`, CJS/ESM/bundler và loader/init |
| Java | JVM, `dd-trace-java`/Java agent và integrations tương ứng |
| Go | Go toolchain, `dd-trace-go/v2`, API experimental và phạm vi manual |

### Minimum tính năng và runtime hiện hành khác nhau

Ví dụ bảng compatibility Python hiện nêu nhánh `ddtrace >=4,<5` cho CPython 3.9+ và minimum Datadog Agent 7.63.0 cho nhánh đó. Một trang tính năng có thể nhắc mốc tracer cũ hơn; cần kiểm tra cả compatibility branch khi chọn phiên bản triển khai. [Python tracer compatibility](https://docs.datadoghq.com/tracing/trace_collection/compatibility/python/).

Không diễn giải một dòng “Python 3.7+” ở ví dụ hoặc hướng dẫn cũ thành “bản SDK mới nhất luôn cài được trên Python 3.7”. Xác minh requirements của package/release và support matrix đúng nhánh.

Với Go, tài liệu SDK phân biệt toolchain theo các nhánh module: các mốc hỗ trợ không thể suy từ việc ngôn ngữ Go nói chung có thể biên dịch ứng dụng. Với Java cũng cần phân biệt Java agent dùng cho instrumentation với thư viện API được code import. Chọn đúng artifacts và versions theo tài liệu nền tảng.

### Duy trì một nhánh được hỗ trợ

Một minimum version chỉ cho biết từ đâu capability xuất hiện, không có nghĩa đó là bản phù hợp để pin cho hệ thống mới. Đánh giá branch được hỗ trợ, dependency compatibility và thay đổi instrumentation khi nâng cấp.

Ghi phiên bản của app và SDK trong hồ sơ vận hành. Nếu sau deploy mất một loại span, thông tin này giúp phân biệt thay đổi code/framework với thay đổi tracer mà không phải suy từ ngày deployment.

## 4. Framework support phải đọc tới methods và kiểu chạy

Automatic instrumentation có bảng phiên bản library và tracer riêng cho từng ngôn ngữ. Ví dụ hiện hành:

| Trường hợp | Mốc minh họa trong integration matrix |
|---|---|
| Python LangGraph | Library từ `0.2.23`, tracer từ `3.10.1` |
| Node.js LangChain CJS | Library từ `0.1.0`, tracer từ `5.32.0` |
| Node.js LangChain ESM | Library từ `0.1.0`, tracer từ `5.38.0` |

Đây là ví dụ đọc ma trận, không phải toàn bộ requirements của một ứng dụng. Đối chiếu bảng mới nhất của đúng integration và nhánh tracer. [Automatic instrumentation matrix](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/#supported-frameworks-and-libraries).

### Tên framework chưa đủ

Đọc danh sách methods được traced: inference, chat, stream, tools, graph nodes, vector-store operations có thể khác coverage. Một request đi qua wrapper tùy biến hoặc một method mới chưa nằm trong integration có thể không tạo span mong đợi.

Ví dụ app dùng LangChain ở một số bước nhưng gọi HTTP trực tiếp tới model gateway ở bước khác. Có thể thấy chain spans nhưng thiếu semantic model span của đường HTTP custom. Việc gateway tương thích một payload không tự chứng minh tracer đã hỗ trợ mọi behavior streaming/tool-calling của đường đó.

Lập bảng theo operation thực tế:

```text
Operation → library/method → auto/manual/OTel → fields cần có → bằng chứng lab
```

Phân biệt operation không có trong app với operation app đã thực hiện nhưng chưa có instrumentation. Nếu không có retrieval trong luồng thì không cần thêm một retrieval span giả để làm dashboard đầy đủ.

### Init đúng thời điểm

Python cần setup theo hướng dẫn trước những imports cần instrument. Node CJS và ESM có đường khởi tạo/loader khác nhau; một snippet `require()` không tự bao phủ ứng dụng ESM hoặc bundle đã được đóng gói khác. Java agent cần được gắn từ startup theo hướng dẫn JVM. [Language setup](https://docs.datadoghq.com/llm_observability/instrument/auto_instrumentation/).

Nếu ứng dụng có framework/server runtime chuyên biệt, dùng hướng dẫn dành cho runtime đó. Không chỉ thấy chữ JavaScript rồi áp backend Node SDK vào mọi browser hoặc edge runtime.

## 5. Kiểm tra minimum của chính tính năng cần dùng

Hai ứng dụng cùng gửi được LLM spans vẫn có thể khác nhau về prompt tracking, agent attribution, sampling hoặc payload support.

| Capability | Ví dụ điều kiện phiên bản theo tài liệu hiện hành |
|---|---|
| Structured Prompt Tracking | Python `ddtrace` từ 3.16.0; Node.js `dd-trace` từ 5.83.0 |
| Agent attribution | Python từ 4.13.0; Node.js từ 5.121.0 hoặc 6.10.0; Java từ 1.66.0 |
| Trace sampling của Agent Observability | Python từ 4.12.0; Node.js từ 5.110.0; Java từ 1.66.0; Go SDK hiện chưa hỗ trợ capability này |

Các mốc là ví dụ về feature gating. Runtime, framework, site và branch support vẫn cần đạt riêng. [Prompt Tracking requirements](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/), [Agent attribution requirements](https://docs.datadoghq.com/llm_observability/instrument/agent_tracking/), [Trace sampling requirements](https://docs.datadoghq.com/llm_observability/instrument/sdk/#trace-sampling).

Không chỉ ghi “sampling đã bật” nếu đang dùng một SDK không hỗ trợ option đó. Không gắn một tag tên agent rồi suy ra toàn bộ Agent Tracking đã có attribution/manifest/version tương ứng. Kiểm chứng dữ liệu và semantics của capability cụ thể.

### Một capability có thể có nhiều phần

Ví dụ Agent Tracking gồm attribution, agent version và manifest, với mức tự động/thủ công tùy stack/framework. Prompt Tracking cũng cần một LLM span thật, prompt metadata và scope liên kết đúng; chỉ lấy được template chưa phải đã có trace.

Tương tự, token metrics có thể tự xuất hiện ở một provider được hỗ trợ nhưng cần manual annotation ở provider custom. Không thấy cost có thể do identity/usage/pricing coverage, không nhất thiết do toàn bộ SDK hỏng.

Nên ghi mỗi tính năng ở một trong các trạng thái: đã kiểm chứng, được hỗ trợ nhưng chưa kiểm chứng, cần manual bổ sung, chưa hỗ trợ hoặc chưa xác định. Giữ bằng chứng và ngày/phiên bản đối chiếu thay vì một dấu tick chung cho app.

## 6. Chọn đúng Datadog site và account

Site là nơi dữ liệu Datadog được gửi và truy cập. Nó khác `env=prod`, region của model provider hoặc vùng chạy ứng dụng.

Một số ánh xạ minh họa:

| Site | URL giao diện minh họa | Site parameter |
|---|---|---|
| US1 | `https://app.datadoghq.com` | `datadoghq.com` |
| EU1 | `https://app.datadoghq.eu` | `datadoghq.eu` |
| AP1 | `https://ap1.datadoghq.com` | `ap1.datadoghq.com` |

Dùng site parameter theo SDK, không chép nguyên URL giao diện vào `DD_SITE`. Tài liệu Datadog có site selector vì functionality có thể khác theo site. [Datadog sites](https://docs.datadoghq.com/getting_started/site/).

### Availability cần được kiểm tra theo tính năng

Trước triển khai, chọn đúng site trong tài liệu của capability: tracing, evaluations, prompt management hoặc một tính năng preview có thể có điều kiện riêng. Sau đó đối chiếu quyền và trạng thái sản phẩm trong organization thực tế.

Danh sách sites ở đầu một API reference hoặc một endpoint URL không đủ để khẳng định mọi khả năng Agent Observability đều sẵn có cho tài khoản đó. Một trang có banner không hỗ trợ cho site được chọn cần được xem đúng context; không tự đổi SDK destination sang site khác để bỏ qua điều kiện tài khoản.

Nếu tính năng cần dùng chưa có ở site/account mục tiêu, ghi rõ giới hạn và chọn phạm vi có thể thực hiện. Không trình bày dashboard thiếu dữ liệu như lỗi instrumentation khi capability hoặc quyền chưa đạt.

### Xác nhận cùng organization ở cả đường gửi và đường xem

Ghi account/site mục tiêu, khóa/runtime secret theo đường triển khai và quyền của nhóm sẽ dùng dữ liệu. Nếu có nhiều organizations, một lần gửi thành công vào nơi khác không giúp người vận hành tìm được trace trong organization đang mở.

Giữ site là lựa chọn có chủ đích. Không thử tuần tự nhiều destinations với cùng payload nhạy cảm để xem nơi nào nhận; trước tiên xác định đúng account và endpoint từ cấu hình được quản lý.

## 7. Chọn đường gửi: qua Agent hoặc agentless

```mermaid
flowchart LR
    A[Ứng dụng với SDK] -->|Đường qua Agent| G[Datadog Agent phù hợp]
    G --> D[Datadog site/account]
    A -->|Agentless của capability| D
    O[OTel hoặc HTTP API theo hướng dẫn] --> D
```

Qua Agent cần kiểm tra SDK–Agent compatibility, địa chỉ kết nối, network/container topology và cấu hình Agent. Agentless cần enable đúng chế độ, credentials và egress tới site. Hai đường có requirements khác nhau; việc host đã có một Agent process không tự bảo đảm app container kết nối được nó.

SDK reference dùng `DD_LLMOBS_AGENTLESS_ENABLED` cho đường không qua Agent và yêu cầu API key cho trường hợp đó. Đối chiếu hướng dẫn của đúng ngôn ngữ, không dùng một option có tên tương tự trong thư viện khác. [SDK transport configuration](https://docs.datadoghq.com/llm_observability/instrument/sdk/#setup).

Một bản cấu hình agentless lab có thể được mô tả bằng các giá trị sau:

```text
DD_SITE=datadoghq.eu
DD_LLMOBS_ENABLED=1
DD_LLMOBS_ML_APP=assistant-lab
DD_LLMOBS_AGENTLESS_ENABLED=1
DD_API_KEY=<secret được runtime cấp>
DD_ENV=lab
DD_SERVICE=assistant-api
DD_VERSION=lab-1
```

Đây là bản kê giá trị minh họa, không phải lệnh đã chạy hoặc file cần chép nguyên vào mọi shell. Site EU1 chỉ là ví dụ; đổi theo account được chọn. Secret phải được cấp qua cơ chế của môi trường và không lưu literal trong repository.

### Phân biệt các credentials

| Credential | Phục vụ việc gì? |
|---|---|
| Datadog API key theo đường gửi | Xác thực telemetry/Agent với Datadog theo cơ chế triển khai |
| Model-provider credentials | Cho app hoặc thành phần được phép gọi model provider |
| Datadog application key khi API/tính năng yêu cầu | Quyền thao tác API tương ứng, không thay cho mọi loại key khác |

Không lấy model API key điền vào Datadog exporter. Không đưa Datadog API key backend vào browser/mobile client để bật Agent Observability. Client-side RUM có mô hình SDK và credentials khác với instrumentation backend.

### Transport của AI spans chưa phải toàn bộ APM

Chọn agentless cho Agent Observability không tự chứng minh mọi APM/logs/metrics khác đang được gửi theo cùng đường. Nếu mục tiêu là nối AI traces với backend APM, kiểm tra cả hai loại dữ liệu và context/correlation tương ứng.

Tương tự, connect provider account trong một giao diện phục vụ evaluations/Playground khác với instrument lời gọi model mà backend đang thực hiện. Ghi rõ bạn đang cấp điều kiện cho tracing, inference hay evaluation, tránh cấu hình thêm một integration không liên quan chỉ vì chưa thấy spans.

## 8. Lựa chọn khi integration tự động chưa bao phủ

| Cách tích hợp | Phù hợp khi | Giới hạn cần tự chịu trách nhiệm |
|---|---|---|
| Native auto instrumentation | Client/framework/method nằm trong coverage | Startup/version và behavior thực tế phải đúng |
| Manual SDK | Có custom orchestration, tool, retrieval hoặc provider | Ranh giới span, I/O, errors, usage và context |
| OpenTelemetry | App/framework đã phát spans theo conventions được hỗ trợ | Semantic mapping, exporter, attributes và context |
| HTTP API | Runtime/ngôn ngữ cần tự submit spans | Schema, timestamp/IDs/relationships, batching và lỗi gửi |

OpenTelemetry cần GenAI/OpenInference conventions hoặc mapping tương ứng, không chỉ span tên `model_call`. HTTP API cũng cần dữ liệu có cấu trúc hợp lệ; có response từ intake chưa đủ làm bằng chứng mọi span đã hiển thị đúng như dự kiến. [OpenTelemetry instrumentation](https://docs.datadoghq.com/llm_observability/instrument/otel_instrumentation/), [Agent Observability HTTP API](https://docs.datadoghq.com/llm_observability/instrument/api/).

Đừng instrument cùng một inference hai lần ở hai tầng rồi cộng tokens/cost như hai calls. Nhưng một workflow span, LLM span và HTTP span có thể là ba lớp quan sát hợp lệ của một hành trình; phân biệt semantic duplication với quan sát nhiều lớp.

### Kiểm tra runtime lifecycle

Serverless/job ngắn có thể kết thúc trước khi telemetry hoàn tất export nếu lifecycle không được xử lý phù hợp. Dùng cơ chế flush/shutdown của đúng SDK/runtime khi cần; không thêm sleep tùy ý rồi coi là bảo đảm gửi đủ.

Streaming cần đóng span sau lifecycle response/stream phù hợp, kể cả error/cancel. Async workers cần context được truyền và kích hoạt trước khi tạo spans con. Một integration thu sync calls chưa chứng minh đã bao phủ tất cả async/streaming/custom adapters của ứng dụng.

Với proxy hoặc network egress hạn chế, kiểm tra đường SDK–Agent hoặc SDK–Datadog thực sự được dùng. Lỗi DNS/TLS/auth của exporter là một nhánh điều tra riêng với lỗi inference của model provider.

## 9. Thiết kế identity và phạm vi theo ứng dụng

`ml_app`, service, environment và version phục vụ các lớp phân loại khác nhau:

| Identity | Phạm vi điển hình |
|---|---|
| `ml_app` | Ứng dụng AI hoặc nhóm chức năng AI được quản lý có chủ đích |
| `service` | Dịch vụ thực thi trong hệ thống |
| `env` | Môi trường như lab, staging, production |
| `version` | Bản phát hành ứng dụng theo convention dịch vụ |
| Prompt/agent version | Revision của thành phần AI tương ứng |
| Session/request context | Lượt hoặc phiên cần correlation |

Tên application nên ổn định, theo naming rules SDK và dễ nhận diện owner. Ví dụ `policy-assistant` tốt hơn tên chứa timestamp/request ID. Không đưa toàn bộ user input hoặc một giá trị tenant thay đổi vô hạn vào application name chỉ để lọc dữ liệu.

### Nhiều ứng dụng trong cùng service

Một backend có thể phục vụ trợ lý chính sách và trợ lý vận hành. SDK có khả năng chỉ định application theo phạm vi/span phù hợp; cần đối chiếu cách override và kế thừa của ngôn ngữ đang dùng. Giữ identity nhất quán cho cây thực thi và kiểm chứng các nhánh async. [Multiple applications and naming](https://docs.datadoghq.com/llm_observability/instrument/sdk/#tracing-multiple-applications).

Không đổi biến môi trường toàn process theo từng request. Hai requests đồng thời có thể nhận sai application/site/config. Dùng cơ chế context được SDK hỗ trợ hoặc tách runtime/exporter architecture theo yêu cầu thực tế.

Nếu hai ứng dụng cần gửi tới hai Datadog sites/accounts khác nhau, đó là một yêu cầu kiến trúc transport/credentials, không chỉ thêm hai giá trị `ml_app`. Thiết kế rõ đường gửi được SDK hỗ trợ và policy dữ liệu; không suy rằng đổi tag sẽ chuyển destination.

### Tags không tự tạo phân quyền

Đổi `ml_app` giúp tổ chức dữ liệu, nhưng không tự bảo đảm team A không đọc dữ liệu team B. Kiểm tra Data Access Control của Agent Observability và quyền trên các telemetry khác có thể chứa cùng payload.

Một người không thấy application có thể do quyền hoặc restriction, không nhất thiết do exporter không gửi dữ liệu. Nếu AI data còn đi vào APM, access controls của APM cũng cần được xem theo đường thu đó. [Agent Observability access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

## 10. Các giới hạn cần ghi ở cấp ứng dụng

### Payload, model metadata và usage

Một integration thu được text calls không tự chứng minh đã thu đủ images/audio, tool definitions, structured outputs hoặc mọi streaming path. Kiểm tra chính methods và dạng payload app dùng, sau đó đối chiếu fields trên span.

Usage có thể chỉ được provider trả khi response hoàn tất. Custom adapter hoặc stream bị hủy có thể không có đầy đủ token counts; giữ missing data đúng nghĩa. Estimated cost còn phụ thuộc model/provider identity và coverage pricing, nên thiếu cost chưa đủ kết luận SDK hỏng.

Không tự tạo token counts hoặc model name giả để làm UI hiện biểu đồ. Với mocks, gắn rõ môi trường/data lab và không dùng chúng làm bằng chứng chi phí thực.

### Sampling, spans và metrics không có cùng phạm vi

Phân biệt APM sampling, Agent Observability trace sampling và cách tạo platform metrics. Theo SDK reference hiện hành, Agent Observability trace sampling có cơ chế riêng và không làm giảm các operational/token/cost metrics được mô tả ở phần đó. Điều này vẫn chỉ áp dụng traffic đã được instrument, không tự bao phủ calls chưa thu. [Agent Observability trace sampling](https://docs.datadoghq.com/llm_observability/instrument/sdk/#trace-sampling).

Một số liệu metrics đầy đủ không đồng nghĩa mọi raw trace được giữ. Ngược lại, nhìn thấy một nhóm traces không đủ để lấy span count làm tổng calls của toàn ứng dụng. Ghi policy và coverage thực tế khi tạo báo cáo.

Custom tags có trên spans không tự là dimensions của mọi metric. Khi muốn breakdown theo prompt/agent/customer tier, kiểm tra metric schema và cơ chế tag được hỗ trợ, đồng thời kiểm soát cardinality. [Agent Observability metrics](https://docs.datadoghq.com/llm_observability/investigate/metrics/).

### I/O policy là điều kiện triển khai

Automatic integrations có thể thu prompts, completions và metadata. Trước production, xác định payload nào được phép ghi, dữ liệu nào phải che hoặc chỉ giữ định danh. Kiểm tra cả errors, tool results và retrieved documents, không chỉ model output.

Span processors có thể sửa/lọc dữ liệu trước khi gửi theo SDK. Tính năng redaction và dữ liệu được phép xem cần được kiểm chứng trên chính app, gồm cả auto/manual paths. [Data governance](https://docs.datadoghq.com/llm_observability/data_governance/).

Đừng coi một tag `sensitive=false` hoặc việc không ghi API key trong code là đã bảo vệ mọi payload. Giới hạn dữ liệu nên được thiết kế theo operation và được thử bằng sentinel lab không chứa secret thật.

## 11. Đọc các tình huống tương thích

Các tình huống sau là giả định để thực hành đối chiếu requirements, không phải kết quả chạy thực tế.

| Ứng dụng giả định | Yêu cầu | Nhận định ban đầu |
|---|---|---|
| Python 3.7 với tracer cũ đang có vài LLM spans | Muốn Agent attribution mới | Không thể kết luận chỉ nâng một feature flag; cần kiểm tra runtime–branch–feature cùng lúc |
| Node ESM, LangChain, tracer 5.32 | Muốn dùng auto instrumentation như ví dụ CJS | Mốc CJS không đủ cho ESM; đối chiếu ESM setup và nhánh/version phù hợp |
| Go dùng manual SDK | Muốn providers tự tạo spans như Python | Go SDK hiện manual only; chọn instrumentation phù hợp, không mong cùng behavior tự động |
| Java có SDK 1.51 | Muốn Agent attribution | Minimum cho SDK cơ bản không đủ cho capability yêu cầu từ 1.66 |

Bước tiếp theo không phải chép một số version từ bảng rồi nâng ngay production. Cần xem runtime/framework dependencies, test startup/instrumentation trong lab và giữ phương án rollback cấu hình theo quy trình ứng dụng.

### Tách “không hỗ trợ” với “chưa kiểm chứng”

- Không có language tab hoặc capability trong SDK: cần xác định giới hạn thực của SDK.
- Có hỗ trợ nhưng app dùng method khác: có thể cần manual instrumentation.
- Có hỗ trợ và code đúng nhưng không gửi được: kiểm tra transport/site/auth/network.
- Dữ liệu đã gửi nhưng team không thấy: kiểm tra account, identity, quyền và filters.
- Trace có nhưng thiếu trường: kiểm tra payload/response, version và coverage của integration.

Một triệu chứng giống nhau có thể xuất hiện ở nhiều lớp. Ghi điều đã biết và bước kiểm chứng tiếp theo để tránh nâng SDK hoặc thay site theo thử–sai.

## 12. Quy trình kiểm chứng trên một ứng dụng lab

Dùng dữ liệu giả, account lab và một model/tool adapter có phạm vi rõ. Những bước dưới đây là kế hoạch áp dụng cho môi trường được bố trí; không ngầm xác nhận đã thay đổi hay chạy app nào.

### A. Lập ma trận điều kiện

Chọn một app và ghi runtime, SDK/tracer, framework/provider versions, startup mode, site/account, transport và capabilities bắt buộc. Đối chiếu từng capability với nguồn chính thức và ghi những điều chưa biết.

Mẫu record có thể là:

```text
Application: assistant-lab
Runtime/OS/architecture: <giá trị thực>
Tracer/SDK: <package và version resolve>
Framework/provider/methods: <đường gọi thực tế>
Startup: <CJS/ESM/import/java-agent hoặc cách khác>
Datadog site/account: <đích đã xác định>
Transport/credentials owner: <đường gửi và owner>
Capabilities: <supported / manual needed / not verified / unsupported>
Payload policy: <phạm vi được phép thu>
```

Đây là mẫu hồ sơ, không phải config được Datadog đọc. Không chép secret values vào record.

### B. Kiểm tra đường gửi tối thiểu

Tạo một operation manual lab hoặc dùng đường auto đã hỗ trợ để sinh một trace có identity rõ. Nếu app chưa có provider client phù hợp, mock giúp kiểm tra transport/shape nhưng không chứng minh coverage provider thật.

Tìm dữ liệu trong đúng site/account/application/time range. Kiểm tra root/span kind, environment/service/version, outcome và payload theo policy. Lưu result/trace evidence, không chỉ console báo “initialized”.

Nếu chưa thấy dữ liệu, đi theo thứ tự: SDK enable/init, operation thực được instrument, export errors/network, site/account, sampling/retention và quyền/filter. Không đổi tất cả cùng lúc.

### C. Kiểm chứng đường gọi thực của ứng dụng

Với từng method quan trọng, thực hiện một lượt có kiểm soát và ghi:

```text
Có span tương ứng không?
Tên/kind và parent relationship đúng không?
Input/output được ghi trong phạm vi cho phép không?
Model/provider và usage đúng nguồn không?
Error/cancel/stream completion được phản ánh ra sao?
Có duplicate semantic inference không?
```

Mỗi kết luận gắn với method/version và test case. Một sync call pass không đủ đánh dấu async/streaming path đã được kiểm chứng.

### D. Thử một capability nâng cao

Chọn prompt tracking hoặc agent attribution nếu app/SDK/site hỗ trợ. Xác nhận các field/relationships thực sự xuất hiện trên spans đúng, thay vì chỉ xem environment variable đã được đặt.

Nếu chưa đạt requirements, ghi capability đó là giới hạn hiện tại và chọn phương án manual hoặc nâng cấp có kế hoạch. Không tạo dữ liệu metadata giả để mô phỏng một capability chưa có.

### E. Kiểm tra ranh giới ứng dụng và quyền

Nếu có nhiều `ml_app`, dùng hai lượt lab với identity riêng và xem dữ liệu có bị gắn nhầm không, đặc biệt khi chạy đồng thời hoặc qua background workers. Kiểm tra người dùng/team mục tiêu có quyền cần thiết.

Tạo sentinel giả để kiểm tra policy I/O, bao gồm error path và spans tự động. Nếu raw payload xuất hiện ngoài phạm vi dự kiến, điều chỉnh trước khi mở rộng traffic.

### F. Hoàn tất hồ sơ bằng chứng

```text
Capability đã kiểm chứng:
Trace/span hoặc result tham chiếu:
Runtime/SDK/framework/site của lần thử:
Cách init và transport thực dùng:
Model/tool/retrieval methods đã thử:
Quyền người xem đã xác nhận:
Fields/metrics có và phần dữ liệu thiếu:
Payload policy và kết quả sentinel:
Capabilities chưa hỗ trợ hoặc chưa thử:
Owner và bước xử lý tiếp:
```

## 13. Duy trì compatibility sau thay đổi

Xem lại ma trận khi nâng SDK/runtime, đổi provider API, thêm framework, chuyển CJS sang ESM, thay bundler/serverless platform hoặc đổi transport/site. Cũng xem lại khi mở rộng một capability như prompt tracking, sampling hay multimodal I/O.

Giữ baseline lab và ghi version trước/sau để biết thay đổi nào làm mất spans hoặc thay đổi shape/usage. Chỉ mở rộng production sau khi các đường quan trọng của app có bằng chứng phù hợp; các điểm chưa kiểm chứng vẫn phải được ghi rõ.

Bài thực hành đạt mục tiêu khi người học xác định được tổ hợp runtime–SDK–integration–site hợp lệ cho ứng dụng, biết giới hạn của từng capability và có bằng chứng cho phạm vi đã triển khai. Cách làm này giúp dữ liệu AI observability nối được với APM, logs và metrics mà không đặt kỳ vọng vượt quá coverage thực tế.