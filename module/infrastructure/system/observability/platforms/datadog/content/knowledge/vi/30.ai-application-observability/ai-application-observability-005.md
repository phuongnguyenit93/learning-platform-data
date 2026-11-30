# Liên kết prompt, phiên bản và kết quả thực thi

Sau một thay đổi prompt, ứng dụng AI có thể trả lời dài hơn, tốn thêm tokens hoặc giảm chất lượng ở một nhóm câu hỏi. Nếu trace chỉ có tên model và output, đội vận hành khó biết kết quả đó được tạo bởi template nào, bản nào và với context gì.

Liên kết cần xây dựng là: một lời gọi model cụ thể dùng một prompt template và phiên bản xác định, được điền bằng biến của lượt đó, chạy cùng một cấu hình model/ứng dụng, rồi sinh output và các số liệu liên quan. Prompt Tracking của Datadog hỗ trợ gắn thông tin prompt với LLM spans để điều tra và so sánh. [Prompt Tracking](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/).

Bài này dùng trợ lý trả lời câu hỏi chính sách lab làm ví dụ. Template và dữ liệu đều giả định; các fragments chỉ minh họa instrumentation, không ngầm tạo prompt hoặc thay đổi traffic trong một tài khoản Datadog.

## 1. Tách các định danh trước khi thêm tags

| Thành phần | Vai trò | Ví dụ minh họa |
|---|---|---|
| Application identity | Nhóm ứng dụng AI đang quan sát | `ml_app=policy-assistant-lab` |
| Prompt ID | Tên logic ổn định cho một nhiệm vụ prompt | `policy-answer` |
| Prompt version | Phân biệt nội dung template/revision trong quy trình | `2.1.0` |
| Variables | Giá trị được điền cho một lần gọi | Câu hỏi và context của lượt lab |
| Application release | Bản code/config ứng dụng | `version=release-42` |
| Model/config | Model thực tế và tham số inference | Model name, temperature, output limit |
| Execution identity | Lượt và span đã thực hiện lời gọi | Trace ID, span ID, request correlation |
| Evaluation identity | Cách kết quả được đánh giá | Dataset/rubric/evaluator version khi có |

Application release và prompt version có thể thay độc lập. Một release có thể dùng hai prompt versions khi rollout; cùng một prompt version có thể được chạy bởi nhiều releases.

Không dùng một tag `version` chung rồi để người đọc đoán đó là code hay prompt. Giữ `version` vận hành theo quy ước dịch vụ, còn prompt metadata dùng cấu trúc riêng và định danh rõ.

### Prompt ID là nhiệm vụ, không phải câu hỏi của người dùng

`policy-answer` có thể phục vụ nhiều câu hỏi. Nếu lấy toàn bộ câu hỏi làm prompt ID hoặc tên span, danh sách sẽ phình ra, khó gộp dữ liệu và có thể chứa thông tin nhạy cảm.

Nếu workflow có prompt lập kế hoạch và prompt tổng hợp, đặt ID khác nhau khi chúng có nhiệm vụ khác nhau. Giữ phạm vi ID nhất quán trong application; không đổi ID chỉ vì có thêm một người dùng hoặc một request mới.

### Deployment label không đủ mô tả bản thực thi

Tên như `production`, `latest` hoặc một nhãn rollout là lựa chọn phục vụ phiên bản, có thể đổi theo thời gian. Hồ sơ của một model call cần phiên bản/content thực được chọn, không chỉ nhãn người vận hành yêu cầu.

Ví dụ request A và B cùng nhãn production nhưng ở hai thời điểm khác nhau có thể dùng hai revisions. Một lần fallback cục bộ cũng không nên bị gắn metadata như thể dùng thành công bản từ registry.

## 2. Template, variables và input cuối cùng là các lớp khác nhau

Template minh họa:

```text
Dựa trên tài liệu lab dưới đây, trả lời ngắn bằng tiếng Việt.
Nếu tài liệu không đủ, nêu rõ phần chưa biết.
Câu hỏi: {{question}}
Tài liệu: {{context}}
```

Variables của một lượt:

```json
{
  "question": "Dịch vụ demo bảo trì vào thời gian nào?",
  "context": "Tài liệu lab: lịch bảo trì demo là tối thứ Bảy."
}
```

Input model nhận là kết quả render, có thể được bổ sung messages hệ thống, conversation history, tool schemas hoặc định dạng riêng của client. Các lớp đó phải được hiểu khi tái hiện một run.

```mermaid
flowchart LR
    P[Prompt ID và template revision] --> R[Render theo renderer của ứng dụng]
    V[Variables của lượt] --> R
    H[History, context và tool definitions nếu có] --> M[Payload model thực tế]
    R --> M
    C[Model và runtime config] --> L[LLM span]
    M --> L
    L --> O[Output, usage, latency và error]
    O --> E[Evaluation hoặc feedback nếu có]
```

Thay câu hỏi hoặc retrieval context không nhất thiết là thay template. Nếu version được tạo từ toàn bộ prompt đã điền, mỗi request có thể trở thành một “version” riêng và mất khả năng so sánh template.

Ngược lại, cùng template và variables nhưng history/tool schemas khác nhau có thể làm model nhận payload khác. Vì vậy, prompt version là một phần của hồ sơ thực thi, chưa đủ để giải thích mọi khác biệt output.

### Giữ một nguồn sự thật cho formatting và tracking

Bộ variables dùng để ghi metadata phải đúng với bộ đã dùng render. Đừng render với context mới rồi annotate context cũ; metadata trông đầy đủ nhưng không thể giải thích output.

Nếu nội dung đi qua bước trim, thêm instructions hoặc chuyển đổi thành chat messages, ghi rõ biến đổi cần thiết. Thao tác instrumentation nên quan sát data flow hiện có, không tùy tiện đổi prompt để dễ gắn metadata.

## 3. Version theo nội dung và version do ứng dụng đặt

Datadog hỗ trợ version tự sinh từ template/chat-template khi không cung cấp version tường minh; khi có version label, hệ thống dùng label được cung cấp. [Prompt version tracking](https://docs.datadoghq.com/llm_observability/instrument/sdk/#version-tracking).

| Cách quản lý | Hữu ích khi | Trách nhiệm cần giữ |
|---|---|---|
| Version theo nội dung template | Muốn nhận ra thay đổi nội dung mà không gán nhãn thủ công | Gửi template ổn định, tách biến động khỏi template |
| Version label do ứng dụng đặt | Đã có release process cho prompts | Không tái dùng cùng label cho nội dung khác trong cùng phạm vi |
| Revision từ prompt registry | Ứng dụng đã lấy prompts qua registry | Ghi bản resolve thực tế và trạng thái fallback/rollout phù hợp |

Không tự giả định thuật toán/hash do bạn viết giống version tự sinh của Datadog. Nếu thêm content digest nội bộ để kiểm tra consistency, đặt tên và định nghĩa riêng; nó hỗ trợ điều tra, không thay thế field version của sản phẩm.

### Giữ label và nội dung nhất quán

Trong quy trình ứng dụng, nên coi một ID–version đã phát hành là một revision có nội dung được lưu lại. Khi template đổi ý nghĩa hoặc cấu trúc, tạo revision mới theo quy ước. Nếu dùng lại label cũ cho nội dung mới, chart theo version có thể trộn hai hành vi mà người điều tra không biết.

Các thay đổi nhỏ về whitespace có thể tạo khác biệt nội dung tùy cách quản lý version. Quyết định normalization cần có định nghĩa, không chuẩn hóa tùy lúc rồi mong lịch sử so sánh luôn nhất quán.

Những thứ nên ghi riêng để tránh nhập nhằng:

```text
prompt_id và prompt_revision
application_release
model_name/provider/config revision
retrieval_index/document snapshot nếu có
orchestration/tool schema revision
renderer/config revision nếu ảnh hưởng payload
```

Đây là gợi ý hồ sơ của hệ thống. Không phải mọi trường đều là built-in facet hoặc metric dimension của Datadog.

## 4. Gắn prompt vào đúng LLM span

Một workflow có thể gọi model ba lần: chọn kế hoạch, kiểm tra tool result và viết câu trả lời. Root có một tag prompt version sẽ không đủ nếu mỗi call dùng template khác nhau.

Gắn structured prompt metadata tại phạm vi lời gọi inference tương ứng:

```text
workflow: answer_question
├── llm: plan          prompt=policy-plan@1.3.0
├── tool: read_policy
└── llm: answer        prompt=policy-answer@2.1.0
```

Prompt ID/version của span `answer` phải đi cùng output/usage/latency của chính inference đó. Có thể bổ sung metadata tóm tắt ở root cho tra cứu, nhưng root không thay cho việc gắn từng call.

`annotation_context` liên kết metadata với LLM spans được tạo bên trong phạm vi; nó không tự tạo một LLM span. Vì vậy, cần auto instrumentation của client được hỗ trợ hoặc manual LLM instrumentation phù hợp. [Tracking prompt usage](https://docs.datadoghq.com/llm_observability/configure/prompt_management/#track-prompt-usage).

Đặt scope gần call để tránh prompt A bị áp vào call B. Với nhiều inference trong vòng hội thoại, kiểm tra từng lần provider call, không chỉ lần đầu. Với async/parallel branches, xác nhận context của từng task và parent relationships trên dữ liệu lab.

## 5. Ví dụ tracking một prompt cục bộ

Ví dụ Python minh họa một template có hai biến. SDK Agent Observability phải được khởi tạo trước đó, đúng site/application và đường export. Các snippets không thực hiện setup credentials hoặc triển khai model client.

`model_adapter` là adapter của ứng dụng lab: nhận messages và config, trả `text` cùng `usage` nếu có. Nó không phải một API model chuẩn do Datadog cung cấp. Dữ liệu truyền vào chỉ là dữ liệu lab được phép ghi.

### Render và metadata cùng xuất phát từ template

```python
import re
from ddtrace.llmobs import LLMObs
from ddtrace.llmobs.decorators import llm

PROMPT_ID = "policy-answer"
PROMPT_VERSION = "2.1.0"
TEMPLATE = (
    "Dựa trên tài liệu lab dưới đây, trả lời ngắn bằng tiếng Việt.\n"
    "Nếu tài liệu không đủ, nêu rõ phần chưa biết.\n"
    "Câu hỏi: {{question}}\n"
    "Tài liệu: {{context}}"
)
PLACEHOLDER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")

def render_lab(template, values):
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], template)

@llm(
    name="policy_model_call",
    model_name="lab-model-v1",
    model_provider="custom",
)
def invoke_lab_model(messages):
    response = model_adapter.generate(
        messages,
        temperature=0,
        max_output_tokens=128,
    )
    usage = response.get("usage", {})
    LLMObs.annotate(
        input_data=messages,
        output_data=[{"role": "assistant", "content": response["text"]}],
        metadata={"temperature": 0, "max_output_tokens": 128},
        metrics={
            key: usage[key]
            for key in ("input_tokens", "output_tokens", "total_tokens")
            if key in usage
        },
    )
    return response

def answer_lab_question(question, context):
    values = {"question": question, "context": context}
    rendered = render_lab(TEMPLATE, values)
    prompt_metadata = {
        "id": PROMPT_ID,
        "version": PROMPT_VERSION,
        "template": TEMPLATE,
        "variables": dict(values),
    }
    with LLMObs.annotation_context(
        prompt=prompt_metadata,
        tags={"prompt_source": "local", "journey": "policy-lab"},
    ):
        return invoke_lab_model([{"role": "user", "content": rendered}])
```

Renderer trong fragment chỉ hỗ trợ cú pháp placeholder đơn giản của lab và thay thế một lần trên template. Ứng dụng thật nên giữ renderer/templating library đã có; instrumentation không phải lý do tự thay engine render. Nếu thiếu biến, cần xử lý lỗi theo contract ứng dụng, không tự chèn chuỗi rỗng rồi giấu vấn đề.

Decorator tạo LLM span; annotation context gắn prompt metadata cho span được tạo khi gọi `invoke_lab_model`. Nếu provider đã được instrument tự động, không dùng thêm decorator cho cùng inference; đặt annotation scope quanh call tự động phù hợp. [SDK prompt annotations](https://docs.datadoghq.com/llm_observability/instrument/sdk/#prompt-tracking).

`prompt_source` và `journey` là tags tùy biến của ví dụ. Model `lab-model-v1` là placeholder cho adapter lab. Khi dùng provider thật, ghi identity/config thật và chỉ lấy usage có căn cứ; không giữ model name giả để phân tích production.

### Vì sao không ghi prompt metadata sau khi call đã kết thúc?

Khi annotation xảy ra ngoài active span hoặc trong context khác, dữ liệu có thể không gắn tới inference mong muốn. Đặt metadata ở scope ngay trước call và kiểm tra trên span thực tế.

Không để một global mutable dictionary chứa variables của tất cả requests. Hai requests chạy đồng thời có thể làm metadata của câu hỏi này ghi vào output của câu hỏi khác. Tạo bộ variables và metadata theo từng lượt, giữ lifecycle tương ứng với call.

### Đối chiếu ba lớp trong một run

```text
Template: còn placeholders question/context
Variables: đúng giá trị của lượt lab
LLM input: đúng kết quả render và các messages thực tế được gửi
```

Nếu template metadata dùng bản mới nhưng rendered input lấy từ cache bản cũ, trace có thể gắn sai version dù model vẫn trả lời bình thường. Đây là lý do cần kiểm chứng data flow, không chỉ xem field version có xuất hiện.

## 6. Prompt Management là một nguồn prompt, không phải điều kiện bắt buộc

Prompt Tracking có thể dùng cho prompts nằm trong code/config hiện có. Prompt Management bổ sung registry để tạo, chọn và lấy các versions; hai khả năng có nhiệm vụ khác nhau. Chỉ thêm tracking không yêu cầu ứng dụng phải chuyển nguồn prompt sang registry. [Prompt retrieval and tracking](https://docs.datadoghq.com/llm_observability/configure/prompt_management/).

Nếu ứng dụng đã dùng managed prompts, cần ghi đúng revision resolve theo environment, targeting hoặc lựa chọn exact version. Không chỉ ghi tham số mà caller yêu cầu rồi suy ra đó chắc chắn là revision đã thực thi.

Các câu hỏi vận hành cần trả lời:

| Câu hỏi | Lý do |
|---|---|
| Caller chọn environment/label hay exact revision? | Hai cơ chế có thể phục vụ phiên bản khác nhau |
| Revision thực đã resolve là gì? | Đối chiếu với output của từng inference |
| Có cache hoặc local fallback không? | Bản dùng có thể khác lựa chọn mong muốn |
| Configuration model có được lấy cùng prompt không? | Template đúng nhưng inference config có thể khác |
| Có transformation sau format không? | Metadata tự động có thể cần annotation rõ ràng |

### Transformation có thể làm mất liên kết tự động

Ở đường Python được hỗ trợ, managed prompt đã format có thể được liên kết tự động khi được truyền trực tiếp tới client đã instrument. Nếu copy, nối thêm chuỗi, rebuild messages hoặc thêm conversation/tool messages, dùng scope annotation phù hợp và cùng bộ variables đã format. Với Node.js, theo cách annotation tương ứng của SDK. [Track managed prompt usage](https://docs.datadoghq.com/llm_observability/configure/prompt_management/#track-prompt-usage).

Đặc biệt trong hội thoại nhiều lượt, lần provider call sau vẫn cần liên kết đúng prompt. Việc call đầu đã có metadata không chứng minh call sau khi thêm tool result cũng được gắn chính xác.

### Ghi fallback đúng nghĩa

Nếu ứng dụng dùng template cục bộ do registry không khả dụng, hồ sơ cần cho biết source/fallback và revision của nội dung thực. Không gán revision registry được yêu cầu cho output của fallback khác nội dung.

Quy ước metadata có thể là `prompt_source=local_fallback`, cùng fallback revision nội bộ. Đây là convention của ứng dụng; phải kiểm tra trường SDK thực tế đang cung cấp và kết hợp metadata phù hợp, không giả định mọi SDK tự có cùng tags.

Cũng không coi lấy prompt thành công là đã tạo trace. Retrieval có thể hoạt động riêng, nhưng liên kết với LLM spans cần Agent Observability và instrumentation tương ứng được bật.

## 7. Liên kết kết quả ở đúng cấp độ

Một LLM span nên cho phép xem prompt revision cùng:

- Input/messages và variables trong phạm vi được phép quan sát.
- Output hoặc loại kết thúc: hoàn tất, lỗi, hủy, stream chưa đầy đủ.
- Model/provider và config thực được dùng.
- Usage/timing/error được instrumentation thu có căn cứ.
- Evaluation hoặc feedback có correlation đúng khi đã cấu hình.

Không thay error kỹ thuật bằng một score chất lượng, hoặc coi call không exception là câu trả lời đúng. Một response có thể nhanh, ít tokens nhưng bỏ sót thông tin bắt buộc; một response chậm có thể do retrieval/tool chứ không do template generation.

### Một lượt có retries hoặc fallback model

Nếu attempt đầu fail và attempt sau pass, prompt metadata cần theo đúng mỗi call. Nếu retry giữ nguyên template/variables, cùng revision có nhiều inference là hợp lý. Nếu fallback model dùng template hay config khác, ghi sự khác biệt thay vì gộp mọi attempt vào nhãn ban đầu.

Tổng usage/cost của workflow phải xem các calls thực tế và phần dữ liệu có sẵn. Không chỉ lấy usage của output cuối; cũng không cộng trùng các spans cùng đại diện một inference.

### Evaluation cũng có phiên bản riêng

Một thay đổi evaluator/rubric có thể làm pass rate đổi dù prompt không đổi. Khi so sánh chất lượng theo prompt version, giữ thông tin evaluator, dataset/slice và cách tính score.

Datadog giữ phiên bản cho custom evaluators và gắn evaluator version với kết quả tương ứng. Prompt version và evaluator version không phải cùng một trường. [Evaluator versions](https://docs.datadoghq.com/llm_observability/investigate/evaluations/llm_as_a_judge_evaluations/evaluator_versions/).

Feedback người dùng cần được gắn với lượt/câu trả lời cụ thể, không chỉ session chung. Một hội thoại có thể đã dùng nhiều prompts và revisions trước khi người dùng phản hồi.

## 8. Tái hiện một run không đồng nghĩa output chắc chắn giống hệt

Muốn tái hiện có ích, lưu hoặc có cách truy xuất theo quyền:

```text
Prompt template/revision và variables
Messages/history/tool definitions cần thiết
Model/config và provider revision khi có thông tin
Retrieval sources/document versions hoặc snapshot phù hợp
Code/orchestration/tool versions
Input/output/outcome và evaluation context
```

Model có thể không hoàn toàn deterministic; provider/model serving cũng có thể thay đổi. Temperature bằng 0 không phải bảo đảm mọi lần chạy cho cùng bytes output. Tracing giúp xác định điều kiện và tái hiện thí nghiệm, không tạo một cam kết tính xác định mà runtime không cung cấp.

Nếu chỉ giữ document IDs nhưng nguồn đã đổi hoặc không còn truy xuất được, khả năng tái hiện context bị giới hạn. Nếu policy đã che raw variables, ghi rằng cần một môi trường có quyền truy xuất dữ liệu nguồn hoặc một bản lab thay thế; không mô tả replay là đầy đủ khi dữ kiện bị thiếu.

Datadog có Playground để thử prompt/input và chạy thí nghiệm với dataset/evaluators. Chọn dữ liệu được phép dùng và xác nhận config trước khi thực hiện, vì đó là một lần inference mới với điều kiện riêng. [Agent Observability Playground](https://docs.datadoghq.com/llm_observability/improve/playground/).

## 9. Điều tra một kết quả bằng Prompt Tracking

Trong giao diện Agent Observability, dùng Prompts và Trace Explorer để tìm prompt/revision rồi mở các LLM spans liên quan. View theo prompt giúp đi từ thay đổi template tới những calls đã sử dụng revision đó. [Use Prompt Tracking](https://docs.datadoghq.com/llm_observability/instrument/prompt_tracking/#use-prompt-tracking-in-agent-observability).

Một trình tự điều tra cụ thể:

1. Xác định application, environment, khoảng thời gian và kết quả cần xem.
2. Mở LLM span đã sinh output đó; kiểm tra ID/version của prompt.
3. Đối chiếu template, variables, input thực và source/fallback nếu có.
4. Xem model/config, usage, latency và outcome của call.
5. Mở workflow/retrieval/tool spans liên quan nếu cần giải thích context hoặc độ trễ.
6. Đối chiếu evaluation/feedback và một run có điều kiện tương đương.

Nếu workflow có hai prompts, bắt đầu từ span đã sinh phần kết quả đang điều tra. Một tag ở root nói `policy-plan@1.3.0` không được dùng thay cho prompt `policy-answer@2.1.0` của câu trả lời cuối.

### Chọn đơn vị phân tích

| Đơn vị | Ví dụ chỉ số | Giới hạn cần ghi |
|---|---|---|
| LLM call | Tokens, latency, error của inference | Một request có thể có nhiều calls |
| Workflow/request | Thời gian trả lời, số attempts, kết quả cuối | Bao gồm retrieval/tool và phần orchestration |
| Session | Nhiều lượt hội thoại | Có thể dùng nhiều prompt versions |
| Dataset record/experiment run | Quality score hoặc format compliance | Phụ thuộc dataset và evaluator/config |

Tăng số model calls không tự đồng nghĩa tăng số người dùng hoặc số request. Nếu một revision làm agent gọi thêm tool/model vòng nữa, cần xem cả chỉ số từng call lẫn tổng chi phí/thời gian mỗi request.

## 10. So sánh versions với cùng bối cảnh

Một biểu đồ theo prompt version hữu ích để phát hiện khác biệt, nhưng chưa đủ để quy nguyên nhân cho prompt. Cần kiểm tra ít nhất:

```text
Loại câu hỏi và phân bố độ khó
Độ dài input/context/history
Model/provider và cấu hình inference
Application/tool/retrieval versions
Thời gian, regions và tình trạng dependency
Sampling và phần dữ liệu được giữ
Dataset/evaluator version và phạm vi được chấm
```

### Ví dụ: trung bình chung có thể dẫn sai kết luận

Giả sử số liệu lab như sau:

| Prompt | Câu hỏi đơn giản | Latency mỗi nhóm | Câu hỏi phức tạp | Latency mỗi nhóm |
|---|---:|---:|---:|---:|
| v1 | 80 | 1,0 giây | 20 | 4,0 giây |
| v2 | 20 | 0,9 giây | 80 | 3,6 giây |

Trung bình v1 là `(80 × 1,0 + 20 × 4,0) / 100 = 1,6` giây. Trung bình v2 là `(20 × 0,9 + 80 × 3,6) / 100 = 3,06` giây.

Nhìn tổng thể, v2 chậm hơn; nhìn từng nhóm, v2 nhanh hơn trong cả hai nhóm. Dữ liệu giả định này minh họa vì sao cần xem traffic mix trước khi kết luận prompt gây regression.

Tương tự với chất lượng: một revision được chấm trên các câu hỏi dễ không thể so công bằng với revision gặp nhiều câu thiếu context. Tách slices hoặc dùng cùng tập lab phù hợp, rồi ghi rõ số mẫu và giới hạn.

### Đánh giá nhiều chiều

Có thể giữ bảng so sánh:

| Nhóm kết quả | Điều cần xem |
|---|---|
| Operational | Lỗi, latency distribution, attempts/fallbacks |
| Resource/cost | Input/output usage, chi phí quan sát được mỗi call/request |
| Quality | Đúng nội dung, bám context, format và tiêu chí nghiệp vụ |
| Data coverage | Mẫu được giữ/chấm, dữ liệu thiếu hoặc spans không đủ metadata |

Thiếu evaluation không phải pass. Thiếu token usage không phải 0. Nếu chỉ một phần traffic được chấm hoặc pricing chưa đủ, nêu rõ phần đó thay vì trình bày toàn bộ revision như đã có kết luận hoàn chỉnh.

Với prompt experimentation hoặc rollout, phân biệt assignment, revision thực được dùng và outcome được nối về. Datadog có các khả năng thí nghiệm/rollout, nhưng dữ liệu outcome thưa hoặc không match có thể giới hạn kết luận; rollout xong không tự chứng minh candidate tốt hơn. [Prompt Experimentation](https://docs.datadoghq.com/llm_observability/improve/online_experiments/prompt_experimentation/).

## 11. Những lỗi liên kết thường gặp

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Mỗi request thành một prompt/version khác | Có dùng rendered input hoặc user text làm template/ID không? |
| Prompt xuất hiện nhưng không có output/call liên quan | Có LLM span thật trong annotation scope không? |
| Metadata của prompt A nằm ở inference B | Scope quá rộng, global mutable state hoặc async context sai |
| Cùng version chứa nội dung khác | Label bị tái dùng, cache cũ hoặc source/config khác |
| Template/version đúng nhưng variables không đúng | Bộ values dùng format khác bộ dùng annotate |
| Registry revision mong muốn không khớp run | Environment/targeting/exact version/cache/fallback thực tế |
| Call đầu có prompt, call sau trong hội thoại không có | Messages bị rebuild/extend và annotation chưa bao phủ call sau |
| Replay cho output khác | Model/config/context/history khác hoặc runtime không deterministic |
| Chart prompt tốt nhưng request chậm | Nhiều calls, retrieval/tool hoặc orchestration ngoài inference |
| Query/metric không có custom field như dự kiến | Phân biệt metadata span, facets và dimensions được metric hỗ trợ |

Khi sửa, giữ link run cũ, test/application version và một ví dụ expected/actual đã loại dữ liệu nhạy cảm. Chỉ thêm hoặc điều chỉnh metadata cần thiết; không đổi prompt nghiệp vụ đồng thời nếu mục tiêu là xác minh liên kết.

Một sửa lỗi instrumentation đạt khi đúng inference có đúng prompt revision và values, các calls khác không bị gắn nhầm, và policy I/O vẫn đúng. Chỉ thấy một field `version` có giá trị chưa đủ.

## 12. Quản lý dữ liệu của prompt tracking

Template cũng có thể chứa nội dung nội bộ; variables, retrieved documents và history còn có thể chứa thông tin người dùng. Quyết định lưu gì, che gì và ai được xem trước khi mở rộng thu thập.

Datadog hỗ trợ span processors để chỉnh hoặc lọc dữ liệu trước khi gửi và có cơ chế kiểm soát truy cập theo phạm vi phù hợp. Kiểm tra tính khả dụng và cấu hình thực tế của ứng dụng. [Data governance](https://docs.datadoghq.com/llm_observability/data_governance/), [Access control](https://docs.datadoghq.com/llm_observability/data_governance/access_control/).

Giữ các nguyên tắc thực hành:

- Dùng dữ liệu giả cho examples, Playground và dataset lab.
- Không đưa secrets vào prompt ID, version label, tên span hoặc tags.
- Nếu redact variables, ghi giới hạn khả năng tái hiện và cách tham chiếu dữ liệu nguồn theo quyền.
- Kiểm tra cả auto/manual spans, error paths và prompt metadata, không chỉ output text.
- Tránh request/session IDs có cardinality lớn trong dimensions metric khi không cần.

Content hash hoặc một nhãn đã mã hóa không tự bảo đảm mọi dữ liệu gốc trong span được che. Phải đọc policy ở từng vị trí có thể chứa payload và kiểm chứng bằng sentinel lab, không dùng secret thật để thử.

## 13. Thực hành liên kết hai phiên bản prompt

Bài thực hành dùng template cục bộ, adapter lab và dữ liệu giả. Không cần đưa prompt lên registry để đạt mục tiêu tracking.

### A. Chuẩn bị ba loại dữ liệu

| Loại record lab | Câu hỏi/context | Điều muốn kiểm chứng |
|---|---|---|
| Có đáp án rõ | Context có lịch bảo trì demo | Câu trả lời bám thông tin đã cho |
| Thiếu thông tin | Hỏi chi phí nhưng context không có giá | Không tự bịa một giá trị |
| Context mâu thuẫn | Hai tài liệu lab nói lịch khác nhau | Nêu bất nhất hoặc xử lý theo contract đã định nghĩa |

Đặt ID cho records và ghi snapshot/version của dữ liệu. Các tiêu chí trên là rubric lab, không phải built-in evaluators mặc định của Datadog.

### B. Ghi một version với nhiều bộ variables

Dùng `policy-answer@2.1.0` cho nhiều records. Kiểm tra các model calls vẫn thuộc cùng prompt ID/version nhưng variables/input khác nhau theo từng record.

Lưu trace/span IDs của các calls và đối chiếu output, model/config, usage có sẵn. Nếu mỗi record tạo version mới, kiểm tra cách tách template và variables.

### C. Tạo revision mới của template

Ví dụ revision mới yêu cầu liệt kê nguồn lab được dùng và nêu rõ khi context mâu thuẫn. Gán version mới theo quy trình, giữ ID logic nếu vẫn là nhiệm vụ trả lời chính sách.

Chạy cùng records, model/config và evaluator/rubric thích hợp để có đối chiếu ban đầu. Với model thật, ghi tính biến thiên và ngân sách thử; có thể dùng adapter giả để kiểm tra metadata trước, nhưng output/usage giả không chứng minh chất lượng provider thật.

Trong giao diện, tìm hai revisions, xem diff và mở calls của từng bản. Xác nhận metadata mới phản ánh đúng template đã render, không chỉ là đổi label trên cùng payload cũ.

### D. Kiểm tra scope với hai prompt trong một workflow

Bổ sung một call plan và một call answer nếu lab hỗ trợ. Gán metadata riêng cho từng loại call và kiểm tra chúng không bị trộn khi chạy tuần tự hoặc song song.

Nếu app có hội thoại nhiều lượt, kiểm tra một provider call sau khi history/tool messages đã được thêm. Ghi phạm vi annotation và dữ kiện của lần call đó.

### E. Kiểm tra source/fallback nếu đã có registry

Nếu ứng dụng lab vốn dùng Prompt Management, quan sát bản resolve thực tế và đường fallback được bố trí để thử. Không ghi đã kiểm chứng registry chỉ vì local tracking hoạt động.

Đối chiếu template, values và revision trong span của cả hai đường. Ghi lại source/fallback bằng trường SDK hỗ trợ hoặc convention của app; tránh tạo một metadata revision không đúng với nội dung thực thi.

### F. Bàn giao bằng chứng

```text
Application/service/environment/release:
Prompt ID, revision và nguồn template:
Renderer và model/config:
Records/context snapshot của lần thử:
Trace/span IDs cho từng inference:
Variables và input đã đối chiếu:
Output/usage/error/evaluation liên quan:
Prompt/evaluator/dataset versions khi so sánh:
Registry/cache/fallback nếu đã kiểm chứng:
Policy dữ liệu và giới hạn replay:
Vấn đề liên kết còn lại và owner:
```

Bài thực hành đạt mục tiêu khi người học đi được từ một output cụ thể về đúng template/revision, biết variables và config nào đã tham gia, và so sánh các revisions trong phạm vi có bằng chứng. Liên kết đó giúp giải thích thay đổi hành vi AI bằng dữ liệu thực thi, đồng thời giữ rõ những gì trace chưa đủ để kết luận.