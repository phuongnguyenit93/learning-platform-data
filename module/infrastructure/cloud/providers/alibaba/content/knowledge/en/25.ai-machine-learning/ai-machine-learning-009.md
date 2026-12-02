# Quản lý phiên bản mô hình và quan sát lỗi ứng dụng AI

> **Chương:** AI và machine learning  
> **Phạm vi:** Vận hành ứng dụng AI trên Alibaba Cloud, từ mô hình huấn luyện và triển khai qua Platform for AI (PAI), Object Storage Service (OSS), Elastic Algorithm Service (EAS) đến ứng dụng gọi mô hình qua Alibaba Cloud Model Studio. Tích hợp quan sát với Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS) và các công cụ theo dõi tài nguyên/cảnh báo thích hợp. Ví dụ dùng tên và ngưỡng minh họa, cần hiệu chỉnh theo hạ tầng, region, phiên bản sản phẩm và SLO thực tế.

Một ứng dụng AI có thể trả HTTP `200` nhưng vẫn cung cấp câu trả lời sai, suy luận trên dữ liệu cũ hoặc tạo nội dung không đúng định dạng. Ngược lại, cùng một mã ứng dụng có thể cho kết quả khác khi phiên bản mô hình, prompt, dữ liệu truy xuất hay cấu hình suy luận thay đổi. Bởi vậy, **quản lý phiên bản** và **quan sát lỗi** phải bao phủ toàn bộ chuỗi tạo kết quả, chứ không chỉ phiên bản mã nguồn hoặc tình trạng container.

## 1. Mục tiêu và bối cảnh

Sau bài học, người học có thể:

1. Phân biệt phiên bản *model artifact*, phiên bản *dịch vụ inference*, phiên bản *prompt*, *dữ liệu/embedding/index* và phiên bản *release ứng dụng*.
2. Xây dựng bản kê phát hành bất biến để truy lại vì sao một yêu cầu nhận được một câu trả lời cụ thể.
3. Sử dụng PAI Model Management và EAS cho luồng đăng ký, triển khai, giám sát, chuyển lưu lượng và quay lại bản trước; nhận diện điểm khác biệt khi gọi mô hình qua Model Studio.
4. Thiết kế metrics, logs, traces và đánh giá chất lượng để phát hiện lỗi vận hành lẫn lỗi ngữ nghĩa của mô hình.
5. Viết runbook xử lý lỗi, điều kiện canary/rollback, cùng chính sách an toàn dữ liệu và kiểm soát chi phí quan sát.

**Tình huống thực tế:** Một cửa hàng trực tuyến triển khai trợ lý hỗ trợ khách hàng. Dịch vụ nhận câu hỏi, tìm tài liệu chính sách từ kho tri thức, gọi mô hình sinh câu trả lời rồi kiểm tra schema trước khi trả về. Đội ngũ thử mô hình mới vì chất lượng tiếng Việt tốt hơn. Sau triển khai, API vẫn trả `200` nhưng số câu trả lời thiếu nguồn tăng lên, thời gian đến token đầu tiên kéo dài và chi phí mỗi lượt hỏi tăng. Khi có khiếu nại, đội vận hành cần trả lời được: yêu cầu đó chạy **model/prompt/index/version nào**, lỗi xảy ra ở bước nào, và có thể đưa phần nào về phiên bản an toàn.

### 1.1. Sơ đồ đường đi của một lượt suy luận

~~~mermaid
flowchart LR
    U["Người dùng"] --> A["Ứng dụng API / BFF"]
    A --> R["Truy xuất dữ liệu (RAG)"]
    R --> V["Kho tài liệu / vector index"]
    A --> P["Prompt template + policy"]
    P --> G["Inference gateway"]
    R --> G
    G --> M["Model Studio API hoặc PAI-EAS"]
    M --> O["Validator / post-processing"]
    O --> A
    A --> U
    A -. "Log/metrics/trace" .-> T["SLS / ARMS / monitoring"]
    G -. "Request ID, latency, tokens" .-> T
    M -. "Service / provider metrics" .-> T
~~~

Sơ đồ mang tính khái niệm: ở triển khai thực tế, các bước retrieval, prompt và validation thường nằm cùng service; tín hiệu quan sát cần nối bằng cùng `trace_id`.

## 2. Khái niệm về phiên bản: không nhầm các lớp

| Thành phần | Ví dụ định danh | Cần lưu để làm gì? |
| --- | --- | --- |
| Mã ứng dụng | Git commit, image digest ACR | Xác định code, thư viện, logic route, serialization và timeout |
| Model artifact | `support-model:7`, checksum của file trong OSS | Xác định trọng số, tokenizer và cấu hình đã huấn luyện |
| Model registry version | Bản đăng ký trong PAI Model Management | Liên hệ artifact với metadata, kết quả evaluation và quyền triển khai |
| EAS service version | Revision cấu hình dịch vụ EAS | Xác định image, artifact, tài nguyên, replicas, runtime và routing tại thời điểm deploy |
| Model Studio model ID | ID mô hình yêu cầu tới provider | Xác định đối tượng được gọi; cần xem ID có cố định snapshot hay là alias có thể cập nhật |
| Prompt version | `support-prompt-v12` | Xác định system/developer instructions, template và tham số |
| Retrieval/data version | `kb-corpus-2026-11-27`, `index-v9` | Xác định tài liệu nguồn, chunking, embedding model và chỉ mục |
| Decoding/runtime config | Temperature, top-p, max tokens, tools, safety policy | Giải thích sự khác biệt của câu trả lời dù dùng cùng model |
| Release/bundle version | `support-ai-r20261129-03` | Liên kết mọi thành phần để canary, truy vết và rollback có kiểm soát |

**Phân biệt quan trọng:** Đăng ký `support-model:7` không đồng nghĩa dịch vụ inference đang phục vụ phiên bản đó. Một EAS service version có thể dùng artifact và image khác; một bản release ứng dụng có thể đồng thời gọi nhiều mô hình. Mặt khác, tên model API do Model Studio cung cấp không mặc nhiên chứng minh trọng số ở backend cố định mãi: nếu nhà cung cấp dùng alias, phải nắm được chính sách cập nhật của model ID và ghi lại thông tin phiên bản hiệu lực khi được cung cấp.

### 2.1. Bản kê phát hành (release manifest)

Duy trì một manifest trong kho cấu hình có quản lý thay đổi; đối tượng này **không phải schema cấu hình của EAS**, mà là hợp đồng nội bộ của ứng dụng.

~~~yaml
release_id: support-ai-r20261129-03
environment: production

application:
  git_commit: "a1b2c3d4"
  image: "registry.cn-hangzhou.aliyuncs.com/example/support-api@sha256:<digest>"

inference:
  route: "pai-eas"
  service: "support-infer"
  service_version: "v18"
  model:
    registry_name: "support-model"
    registry_version: "7"
    artifact_uri: "oss://example-ai-artifacts/models/support/v7/"
    artifact_sha256: "<verified-model-checksum>"
  decoding:
    temperature: 0.2
    max_output_tokens: 512

prompt:
  id: "support-prompt"
  version: "12"
  checksum: "<sha256-of-template>"

retrieval:
  corpus_snapshot: "kb-corpus-2026-11-27"
  index_version: "index-v9"
  embedding_model: "embedding-model-2026-11"
  chunking_config_version: "3"

evaluation:
  dataset: "support-golden-v6"
  report_id: "eval-20261129-03"
  approved_by: "release-review"
~~~

Những giá trị trong dấu `<...>` là vị trí cần điền dữ liệu thật từ pipeline, không phải giá trị đưa thẳng lên production. Đối với luồng **Model Studio API**, thay nhánh `inference.route` bằng `model-studio` và ghi ít nhất `model_id` đã gửi, region/workspace, cấu hình gọi, provider request ID và version/snapshot thực nếu API cung cấp. Không gán phiên bản nội bộ giả định cho provider model khi nhà cung cấp không công bố.

Quy tắc thực hành:

- **Bất biến hóa artifact:** Đặt model, tokenizer, script tiền xử lý ở đường dẫn phân biệt theo version; ghi checksum và giới hạn quyền ghi đè ở OSS. Không dùng một đối tượng có thể thay nội dung làm bằng chứng duy nhất cho release cũ.
- **Pin dependency:** Ưu tiên image digest của ACR, khóa dependency runtime và lưu version file cấu hình. Giữ các bản đủ lâu để khôi phục theo quy định retention.
- **Liên kết evaluation:** Một model chỉ được gắn trạng thái `approved` khi có báo cáo offline trên bộ dữ liệu giữ riêng, các kiểm thử bảo mật và hiệu năng phù hợp.
- **Không nhầm version với nhãn trạng thái:** `candidate`, `staging`, `production` là trạng thái/tuyến phân phối có thể đổi; version của artifact phải bất biến.
- **Cân bằng tái lập:** Với dịch vụ sinh văn bản, cùng seed và tham số chưa chắc đảm bảo output giống hệt trên mọi runtime/GPU/provider. Mục tiêu là truy vết cấu hình và kiểm định kết quả, không hứa tái lập tuyệt đối từng token.

### 2.2. Quản lý artifact, dữ liệu và truy nguyên (lineage)

Ví dụ pipeline huấn luyện:

~~~mermaid
flowchart LR
    D["Dataset snapshot + schema"] --> F["Feature/preprocess version"]
    F --> T["Training job + code + seed"]
    T --> O["Artifact trên OSS + checksum"]
    O --> E["Evaluation report"]
    E --> R["PAI Model Management"]
    R --> S["EAS version / Model serving"]
    S --> M["Production telemetry"]
    M --> B["Báo cáo drift / feedback"]
    B --> D
~~~

Để truy nguyên chất lượng, giữ cả định danh bản dữ liệu huấn luyện, logic tiền xử lý, hyperparameter, image/runtime, thư viện quan trọng, đánh giá validation/test và nguồn dữ liệu dùng inference. Với bài toán RAG, một mô hình ngôn ngữ không đổi vẫn có thể tạo câu trả lời khác khi tài liệu hoặc index thay đổi; index phải có version riêng và quy trình quay lại tương ứng.

## 3. Đăng ký và triển khai mô hình trên Alibaba Cloud

### 3.1. Luồng dùng PAI Model Management và EAS

PAI **Model Management** hỗ trợ đăng ký mô hình đã huấn luyện, thêm phiên bản cho mô hình hiện có và triển khai bản đã đăng ký tới **Elastic Algorithm Service (EAS)**. Theo quy trình tài liệu chính thức, sau khi hoàn tất huấn luyện và đưa model files lên OSS, người vận hành vào workspace của PAI, chọn **AI Computing Asset Management → Models**, đăng ký model hoặc thêm version mới, rồi dùng EAS làm dịch vụ inference trực tuyến.

Quy trình triển khai hợp lý:

1. **Xuất artifact** từ pipeline huấn luyện; kiểm tra checksum và truy cập OSS bằng quyền tối thiểu.
2. **Đăng ký model version** trong Model Management; gắn tag về dataset, evaluation, người phê duyệt và runtime tương thích theo quy trình nội bộ.
3. **Tạo một EAS deployment candidate** dùng image và artifact xác định; hạn chế cập nhật trực tiếp bản đang phục vụ nhiều traffic nếu thay đổi có rủi ro.
4. **Kiểm tra chất lượng và hiệu năng**: đầu ra đúng schema, mẫu tiếng Việt, P95 latency, throughput, memory/GPU, cold start và tải cao.
5. **Quảng bá** candidate bằng tuyến traffic có kiểm soát; giám sát theo version, tiếp tục tăng lưu lượng khi đạt các cổng chất lượng.
6. **Lưu lịch sử EAS service** và manifest toàn bộ release để rollback được cả model lẫn thành phần liên quan.

EAS cung cấp service version và lịch sử triển khai. Trong giao diện EAS, người vận hành có thể xem lịch sử version và thao tác rollback về version dịch vụ tương ứng; cần nhớ version này **không tự khôi phục** nội dung OSS đã bị ghi đè hoặc cơ sở dữ liệu bên ngoài. Các lần **update tại chỗ** có thể gây gián đoạn dịch vụ, nên kiểm thử và chọn cơ chế chuyển traffic phù hợp với yêu cầu thời gian hoạt động.

### 3.2. Canary qua EAS service group

EAS hỗ trợ **service group** để đặt nhiều dịch vụ inference phía sau một điểm truy cập chung và điều phối lưu lượng. Trong tùy chọn *Custom Allocation*, có thể đặt trọng số traffic cho từng dịch vụ. Ví dụ minh họa:

| Dịch vụ | Artifact | Trọng số | Tỷ trọng kỳ vọng |
| --- | --- | ---: | ---: |
| `support-stable` | `support-model:6` | 95 | 95% |
| `support-candidate` | `support-model:7` | 5 | 5% |

Trọng số thể hiện tỷ lệ phân phối mục tiêu của service group, không bảo đảm chính xác 5% trong một cửa sổ rất ngắn hoặc mỗi phân khúc người dùng. Khi giám sát có đủ dữ liệu, tăng candidate theo các bước `5% → 20% → 50% → 100%`; sau mỗi bước đánh giá lỗi, độ trễ, chi phí và chất lượng riêng cho từng version.

Nếu candidate thất bại, **đưa trọng số candidate về 0 hoặc vô hiệu hóa phân phối** và bảo đảm dịch vụ stable còn đủ tài nguyên. Nếu stable cũng dùng chung dependency bị lỗi, chỉ đổi trọng số sẽ không sửa được sự cố gốc. Luôn test thực tế tuyến traffic, session behavior và persistence của request nếu ứng dụng yêu cầu trải nghiệm nhất quán.

### 3.3. Trường hợp gọi Model Studio API

Ứng dụng gọi Model Studio thường **không sở hữu model weights hay EAS service revision**. Vì vậy cần versioning ở lớp của mình:

- Quản lý `model_id`, region/workspace, các tham số suy luận và thời điểm đổi model trong release manifest.
- Quản lý phiên bản prompt, tools/function schemas, guardrails và RAG index riêng.
- Đặt cấu hình route model phía sau một inference gateway để dễ canary, fallback và quay lại model ID đã kiểm chứng.
- Lưu `provider_request_id`, HTTP status/error code, token usage và timing khi API trả về; không trông chờ HTTP 200 là bằng chứng chất lượng.
- Kiểm tra năng lực monitoring/logging của model cụ thể theo console và region; không suy ra tất cả loại model hoặc mode suy luận đều có bộ chỉ số giống nhau.

**Ví dụ:** Ứng dụng chuyển từ `model-A` sang `model-B` trong Model Studio và đồng thời đổi `prompt-v11` sang `prompt-v12`. Nếu chất lượng giảm, việc chỉ quay về `model-A` có thể không khôi phục kết quả khi prompt vẫn là `v12`; release manifest phải cho phép hoàn nguyên bundle đúng.

## 4. Các lớp quan sát cần kết hợp

Khác với API CRUD truyền thống, ứng dụng AI cần quan sát **độ tin cậy vận hành**, **hiệu năng/công suất**, **chất lượng đầu ra** và **an toàn/chi phí**.

| Lớp | Tín hiệu trọng tâm | Câu hỏi vận hành |
| --- | --- | --- |
| API/gateway | QPS, mã HTTP, tỷ lệ 4xx/5xx, timeout, retry, circuit breaker | Người dùng có gọi được API hay không? |
| Model serving | Request latency, time to first token (TTFT), token throughput, hàng đợi, replica, CPU/GPU/VRAM | Model có đủ nhanh và đủ tài nguyên không? |
| Retrieval/RAG | Retrieval success, hit rate, số chunk, thời gian vector search, phiên bản index, tỷ lệ thiếu tài liệu | Câu trả lời có dựa đúng tri thức được truy xuất không? |
| Parser/agent/tools | JSON/schema validation rate, tool-call error rate, vòng lặp agent, số bước, deadline | Output có dùng được bởi nghiệp vụ không? |
| Chất lượng | Correctness trên golden set, groundedness, citation coverage, hallucination proxy, phân khúc ngôn ngữ | Câu trả lời có đúng và có căn cứ không? |
| An toàn | Tỷ lệ vi phạm policy, prompt injection được chặn, lộ dữ liệu, hành động ngoài quyền | Hệ thống có vận hành an toàn không? |
| Chi phí | Input/output tokens, chi phí ước tính/request, tổng chi phí/ngày, hiệu quả cache, GPU-hour | Release mới có vượt ngân sách không? |

**Tách lỗi hạ tầng và lỗi ngữ nghĩa.** Một phản hồi `200` có thể thất bại ở khâu parse JSON hoặc trả lời không có căn cứ. Một câu trả lời có vẻ hợp lệ có thể là sai sự thật. Các lỗi này chỉ có thể nhận diện bằng validation, bộ đánh giá và phản hồi người dùng, không thể suy luận từ số lượng HTTP 5xx.

### 4.1. Định nghĩa chỉ số đáng tin

Ví dụ SLI cần ghi rõ **tử số/mẫu số** và loại trừ các loại yêu cầu phù hợp:

- `availability = successful_user_requests / eligible_user_requests`. "Successful" nên tính yêu cầu được ứng dụng trả lời đúng hợp đồng; phân biệt lỗi người dùng (ví dụ sai input) với lỗi dịch vụ.
- `model_error_rate = failed_model_calls / attempted_model_calls`, phân nhóm timeout, provider 5xx, throttling, exception và kết quả bị hủy có chủ ý.
- `invalid_output_rate = schema_invalid_outputs / completed_model_outputs`. Đặc biệt hữu ích khi đầu ra đi qua parser tự động.
- `citation_missing_rate = answers_without_required_citations / answers_requiring_citations`. Chỉ dùng nếu nghiệp vụ quy định câu trả lời phải có nguồn.
- `cost_per_success = estimated_inference_cost / successful_business_requests`. Cần tính cả retry, fallback và prompt dài để tránh đánh giá thấp chi phí.

**Mẫu số nhỏ gây nhiễu:** Một canary 5% trong 3 phút có thể chỉ nhận vài request. Đừng tự động rollback dựa vào một tỷ lệ lỗi tăng mạnh nếu không xem số lượng mẫu tuyệt đối, baseline và mức nghiêm trọng của lỗi. Với sự cố nghiêm trọng như lộ dữ liệu hoặc tool thực hiện hành động sai, dừng ngay mà không chờ đủ mẫu thống kê.

### 4.2. Golden set, đánh giá online và drift

Thiết lập **golden dataset** gồm câu hỏi đại diện (đơn giản, khó, tiếng Việt, chính sách ngoại lệ, input xấu), đầu ra hoặc tiêu chí mong đợi và phiên bản dữ liệu. Trước khi phát hành chạy đánh giá offline, theo dõi precision/recall hoặc metric chuyên biệt phù hợp task. Sau khi phát hành:

1. Chạy synthetic probes theo chu kỳ để đo khả năng gọi và output đúng schema.
2. Lấy mẫu những yêu cầu được phép xử lý theo chính sách dữ liệu, đánh giá chất lượng bằng rule/human review hoặc một evaluator có kiểm chứng.
3. So sánh theo `release_id`, model version, ngôn ngữ, vùng, loại câu hỏi và nhóm người dùng **đã được tổng hợp**.
4. Theo dõi thay đổi phân phối input, tỷ lệ không tìm thấy tài liệu, concept drift, độ dài prompt/context và tỷ lệ fallback.
5. Nếu chưa có nhãn chất lượng tức thời, ghi rõ rằng chất lượng online là chỉ báo gần đúng; có thể cần human review và dữ liệu trễ để kết luận.

**Không dùng mô hình làm giám khảo duy nhất** rồi coi điểm số đó là chân lý. Cần kiểm tra evaluator bằng mẫu do con người đánh giá, có version evaluator và báo cáo độ bất đồng.

## 5. Log và trace: biết từng yêu cầu đã dùng phiên bản nào

### 5.1. Hợp đồng log sự kiện đã được lọc dữ liệu

Định dạng sự kiện minh họa cho lớp ứng dụng (JSON Lines):

~~~json
{
  "timestamp": "2026-11-29T06:05:12Z",
  "event": "ai_inference_completed",
  "severity": "INFO",
  "trace_id": "6a37d15a7a0e49748c3a78211aa9a2d9",
  "request_id": "req-b9d2",
  "provider_request_id": "provider-req-example",
  "release_id": "support-ai-r20261129-03",
  "route": "pai-eas",
  "model_name": "support-model",
  "model_version": "7",
  "service_version": "v18",
  "prompt_version": "12",
  "retrieval_index_version": "index-v9",
  "outcome": "schema_invalid",
  "error_class": "INVALID_MODEL_OUTPUT",
  "http_status": 200,
  "latency_ms": 1430,
  "ttft_ms": 310,
  "input_tokens": 720,
  "output_tokens": 154,
  "retry_count": 0,
  "estimated_cost_usd": 0.0021
}
~~~

Các giá trị, đặc biệt thời gian, số token và chi phí, là dữ liệu giả lập. Sự kiện minh họa **HTTP 200 nhưng kết quả xử lý nghiệp vụ thất bại**. Trường `trace_id` cho phép nối từ request của người dùng qua retrieval, model call, parser và response. Nếu provider có request ID, lưu cả ID phía provider để tra cứu log hoặc tạo ticket hỗ trợ.

**Nguyên tắc ghi log:**

- Log **định danh và kết quả** theo schema chung; không mặc định ghi prompt, response, tài liệu nguồn, PII, API key hoặc token bí mật.
- Nếu cần lưu input/output để đánh giá, phải có cơ sở quyền truy cập, kiểm tra dữ liệu nhạy cảm, mã hóa, retention, chính sách xóa và cơ chế bật/tắt phù hợp.
- Không đưa mã khách hàng hay text prompt vào metric labels (gây cardinality cao và rò rỉ dữ liệu); dùng `trace_id`/`request_id` trong log/trace với kiểm soát truy cập, không dùng làm metric tag.
- Đảm bảo đồng hồ các dịch vụ được đồng bộ, timestamps dùng UTC hoặc ghi timezone rõ ràng; hỗ trợ nối trace xuyên region nếu kiến trúc yêu cầu.

### 5.2. Span cho chuỗi inference

Ví dụ cây trace theo các span có tên nhất quán:

~~~text
POST /v1/assistant/answer                 1,920 ms
├── validate_request                     12 ms
├── retrieve_documents                  145 ms
│   └── vector_search                   132 ms
├── build_prompt                         8 ms
├── invoke_model                      1,510 ms
│   └── provider_http_call            1,484 ms
└── validate_output                     41 ms  (schema_invalid)
~~~

Các span nên gắn các attribute ít nhạy cảm như `release_id`, `model_route`, `model_version`, `prompt_version`, `retrieval_index_version`, `provider_status_code` và `error_class`. Truy vết riêng cho retrieval và call provider giúp phát hiện lúc nào p95 tăng do vector index, network, queue hoặc model.

Ví dụ pseudocode Java/Micrometer để tính latency trong lớp gateway:

~~~java
// Pseudocode: adapt gateway, context and exception mapping to the real project.
// Record metrics with bounded tag values; request IDs belong in logs/traces.
long started = System.nanoTime();
String outcome = "success";
try {
    ModelResponse response = gateway.generate(request);
    if (!response.schemaValid()) {
        outcome = "invalid_output";
    }
    return response;
} catch (RateLimitedException ex) {
    outcome = "rate_limited";
    throw ex;
} catch (Exception ex) {
    outcome = "provider_or_application_error";
    throw ex;
} finally {
    Timer.builder("ai.inference.duration")
        .tag("model_family", "support-model")
        .tag("outcome", outcome)
        .register(meterRegistry)
        .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);

    // Structured logger context should contain trace_id, release_id,
    // model_version and provider_request_id, but no prompt text.
    log.info("ai inference completed, outcome={}", outcome);
}
~~~

Đây là pseudocode để minh họa vị trí đặt phép đo trong ứng dụng Java/Spring Boot, không phải class có thể chạy độc lập. Trong code thật cần thêm metric cho số request, token và thời gian đến token đầu tiên; chỉ lấy TTFT khi API streaming/engine có thể cung cấp chính xác. Định nghĩa `latency_ms` phải nhất quán giữa thời gian model thuần, toàn bộ inference gateway và end-to-end HTTP.

### 5.3. Taxonomy lỗi và cách phản ứng

| Tình huống | Tín hiệu thường thấy | Hành động gợi ý |
| --- | --- | --- |
| Input không hợp lệ | HTTP 400 hoặc validation error ở API | Trả lỗi rõ ràng; sửa client/data contract; không retry cùng input |
| Sai key hoặc thiếu quyền RAM | HTTP 401/403 hoặc permission denied | Kiểm tra secret, phạm vi key, workspace/role; không retry liên tục |
| Giới hạn lưu lượng/quota | HTTP 429 hoặc error throttling | Backoff có jitter, giới hạn retry và concurrency; xem quota/chi phí |
| Backend/provider lỗi | HTTP 5xx hoặc connection reset | Retry giới hạn nếu an toàn, circuit breaker/fallback; giám sát sự cố diện rộng |
| Quá thời gian | Timeout ở network, queue hoặc model | Kiểm tra deadline và TTFT; không tự tăng timeout vô hạn |
| Out of memory/GPU quá tải | Replica restart, VRAM cao, model load error | Giảm concurrency, scale hoặc điều chỉnh cấu hình model |
| Output sai schema | HTTP 200 nhưng parser/validator lỗi | Kiểm tra prompt, model version, schema và post-processor; fallback theo hợp đồng |
| Câu trả lời thiếu nguồn hoặc sai | Metric chất lượng xấu, feedback, golden test fail | Kiểm tra corpus/index, prompt/model và đánh giá mẫu; chặn rollout |
| Prompt injection/tool misuse | Sự kiện policy violation, hành động bị từ chối | Cô lập input, kiểm tra phân quyền tools; dừng canary nếu nghiêm trọng |

**Chiến lược retry:** Dùng exponential backoff kèm jitter cho lỗi có tính tạm thời như 429/5xx/connection reset, tôn trọng `Retry-After` nếu được hỗ trợ; đặt số lần tối đa và tổng deadline. Không retry vô hạn hoặc đẩy toàn bộ lỗi vào hàng đợi lặp. Với tác vụ có side effect (đặt hàng, gửi email, ghi dữ liệu), chỉ retry sau khi có idempotency key hoặc cơ chế bảo đảm không thực hiện trùng.

## 6. Công cụ quan sát cụ thể trên Alibaba Cloud

### 6.1. EAS: metrics, logs và service version

Trong PAI-EAS, trang chi tiết inference service có phần monitoring với các chỉ số như QPS, response code, response time, CPU/memory, tài nguyên GPU (khi dùng GPU) và số instance theo trạng thái. Một số dashboard LLM hỗ trợ **TTFT, token throughput, request waiting/running, end-to-end latency** khi dùng engine và cấu hình được hỗ trợ như vLLM/SGLang. Không suy ra mọi service đều có metric token hay TTFT; kiểm tra dashboard của engine đang chạy.

EAS có log để điều tra từng instance và có thể tích hợp **SLS** để thu thập dài hạn, phân tích liên dịch vụ, thiết lập alert. **ARMS** có thể hỗ trợ tracing để chẩn đoán bottleneck, tùy image/cấu hình instrument. Với ứng dụng Java gọi EAS qua API, nên instrument thêm chính ứng dụng chứ không chỉ dựa vào log máy chủ mô hình.

Checklist khi theo dõi EAS:

- Chọn đúng region, workspace, service, version và khoảng thời gian.
- Đối chiếu QPS, 5xx, latency p95/p99, memory/GPU và replicas; xem instance cụ thể khi có một instance lỗi.
- Theo dõi sự kiện deploy/scale/restart và log container khi có model-load failure.
- Tách metric canary/stable theo service; nếu dashboard tổng hợp không có version dimension, ứng dụng phải phát metric theo route/version với tags có cardinality giới hạn.
- Thiết lập cảnh báo về lỗi, độ trễ, resource saturation và trạng thái service; kiểm tra kênh nhận cảnh báo và quyền truy cập.

### 6.2. Model Studio: model monitoring, audit log và inference log

Theo tài liệu Model Studio cập nhật năm 2026:

- **Model monitoring** cung cấp thống kê model calls, failures, duration, TTFT và các chỉ số sử dụng theo phạm vi model/workspace phù hợp. Khả năng giám sát và alert có thể khác nhau theo model/loại inference.
- **Audit logs** được Model Studio ghi mặc định trên nền tảng: chứa thông tin cuộc gọi như request ID, thời điểm, model, token usage, latency, status và error code, **không chứa prompt/response**.
- **Inference logs** ghi thêm nội dung prompt/response và các bước trung gian, cần **bật chủ động** và cấu hình chuyển log đến SLS Logstore của người dùng; có chi phí lưu trữ. Theo tài liệu ngày 27/10/2026, tính năng này mới hỗ trợ vùng **China (Beijing)** và **Singapore**; phải kiểm tra lại hỗ trợ thực tế theo region/model khi triển khai.
- **Data delivery** cho phép đưa thông số monitoring đến Prometheus thuộc CloudMonitor và logs đến SLS theo chính sách sản phẩm. Không dùng dữ liệu monitoring để suy ra chi phí thanh toán chính thức; đối chiếu trang Expenses and Costs/billing.

Trong sự cố, bắt đầu bằng `trace_id` từ ứng dụng và `provider_request_id` nếu có; tra audit log theo thời gian, model ID hoặc request ID; so với version manifest và SLS application logs. Không bật inference log chỉ để gỡ một lỗi đơn lẻ nếu việc lưu nội dung nhạy cảm chưa được kiểm soát.

### 6.3. Phân chia trách nhiệm quan sát

| Nơi phát sinh | Trách nhiệm | Công cụ gợi ý |
| --- | --- | --- |
| Ứng dụng Java/web | Tỷ lệ thành công nghiệp vụ, validation, retry, user-facing latency, release version, trace | Micrometer/OpenTelemetry, ARMS, structured logs tới SLS |
| PAI-EAS | Tài nguyên model serving, tải instance, response time, status, deploy version | EAS Monitor/Logs, SLS, ARMS (theo cấu hình) |
| Model Studio | Model call metadata, request ID, tokens, TTFT/status và monitoring theo hỗ trợ | Model Monitoring/Audit Logs; inference logs nếu bật và đủ điều kiện |
| Dữ liệu | Phiên bản corpus/index, retrieval latency, tính toàn vẹn nguồn | OSS/DB/vector store logs, dataset registry do đội dự án duy trì |
| Cloud/chi phí | CPU/GPU, network, quota, token consumption, chi phí | CloudMonitor, PAI/Model Studio billing, ngân sách và báo cáo chi phí |

## 7. Cảnh báo và canary: điều kiện tiến, dừng, quay lại

Một lượt deploy nên có **baseline**, **giới hạn rủi ro**, **thời gian quan sát** và **tiêu chí khôi phục**. Ngưỡng dưới đây chỉ minh họa, không thay thế SLO thực tế.

| Cổng quyết định | Dữ liệu cần theo dõi | Hành động |
| --- | --- | --- |
| PAI/EAS candidate vừa chạy | Health, readiness, log tải model, resource headroom | Không cấp traffic nếu chưa sẵn sàng |
| Canary 5% traffic | 5xx/429, p95/TTFT, schema errors, cost per success | Giữ hoặc dừng nếu vượt ngân sách lỗi |
| Canary tăng 20–50% | So sánh stable/candidate với cùng nhóm request, golden probes, quality review | Chỉ tăng khi có đủ mẫu và kết quả ổn định |
| Regression chất lượng | Tỷ lệ không có nguồn, sai định dạng, feedback nghiêm trọng | Đóng băng rollout; quay lại bundle phù hợp |
| Sự kiện an toàn | Lộ PII, tool vượt quyền, nội dung vi phạm nghiêm trọng | Tắt route lỗi ngay và kích hoạt quy trình ứng phó |
| Sự cố dùng chung | Cả stable và candidate cùng 5xx do network/quota phụ thuộc | Ưu tiên khắc phục nguyên nhân chung; đổi model có thể không hiệu quả |

Một tiêu chí minh họa cho dịch vụ giao tiếp với khách hàng: 5xx vượt 2% trong 5 phút và có ít nhất 100 request, p95 tăng trên 50% so với baseline, hoặc `invalid_output_rate` vượt 1% trên số mẫu đủ lớn. Những ngưỡng này phải hiệu chỉnh bằng dữ liệu lịch sử và mức độ nghiêm trọng. Với quality metric cần nhãn trễ, không nên dựa độc nhất vào ngưỡng tự động.

### 7.1. Runbook ứng phó từng bước

**Tình huống:** `support-model:7` đang nhận 20% traffic thì câu trả lời không có trích dẫn tăng, request latency vượt SLO.

1. **Khoanh vùng:** Ghi thời điểm, release ID, model/service/prompt/index version, region, số người dùng ảnh hưởng và triệu chứng cụ thể. Đối chiếu bằng request ID/trace ID; xác nhận hiện tượng nằm ở candidate hay cả stable.
2. **Bảo toàn bằng chứng:** Chụp dashboard trong thời gian xảy ra lỗi, lưu reference đến log/trace, export manifest và kết quả synthetic/golden test. Tránh sao chép prompt/response nhạy cảm vào ticket công khai.
3. **Dừng tăng traffic:** Khóa automation quảng bá, tạm dừng thay đổi prompt/index. Nếu là EAS service group, giảm candidate về 0 và đảm bảo stable xử lý đủ công suất. Nếu gọi Model Studio, đổi gateway route về model ID đã được chấp thuận.
4. **Rollback đúng lớp:** Nếu lỗi bắt nguồn từ prompt `v12`, quay về prompt `v11`; nếu index mới hỏng, phục hồi index alias/snapshot; nếu model artifact hoặc runtime lỗi, dùng EAS service version ổn định hoặc triển khai lại artifact bất biến. Trường hợp thay đổi đồng thời nhiều lớp, phục hồi toàn bộ release bundle đã kiểm thử.
5. **Kiểm chứng:** Test qua cùng tuyến truy cập của người dùng; kiểm tra HTTP, schema, citations, p95/TTFT, tokens, 5xx, quota và tỷ lệ lỗi nghiệp vụ. Quan sát đủ thời gian và mẫu trước khi đóng sự cố.
6. **Phân tích nguyên nhân:** Kiểm tra version mismatch, dữ liệu index, prompt, inference limits, resource saturation, lỗi provider và cơ chế retry. Ghi action item và thêm test hồi quy để ngăn tái diễn.

Nếu EAS đang quản lý nhiều phiên bản, có thể xem **Version Information** và thao tác **Rollback to this version** theo bản được xác minh. Nếu dùng GitOps/pipeline, cũng phải phục hồi bản khai báo ở nguồn quản lý để lần đồng bộ sau không đẩy lại bản lỗi. **Không xóa artifact cũ trước khi chắc chắn đã hết cửa sổ rollback.**

### 7.2. Khi rollback chưa đủ

- Mô hình đã ghi trạng thái sai vào DB hoặc một tool tạo tác vụ thật: phải kiểm tra và bù trừ thay đổi đó; rollback model không tự đảo ngược hành động.
- Corpus bị sửa/xóa và index cũ không còn: cần khôi phục snapshot và xây lại index có version rõ ràng.
- Provider thay đổi alias hoặc mô hình không còn khả dụng: phải có phương án fallback đã kiểm thử; không giả định tên model cũ luôn gọi được.
- Quota, khóa truy cập hoặc lỗi mạng tác động mọi version: xử lý nguyên nhân gốc và dùng cơ chế dự phòng phù hợp, không vòng lặp rollback.
- Lỗi chỉ hiện trên một nhóm người dùng hoặc ngôn ngữ: cảnh báo và bảng điều khiển phải phân tách được nhóm dữ liệu phù hợp, vẫn tuân thủ bảo vệ riêng tư.

## 8. Thiết kế bảo mật và kiểm soát chi phí

Việc thu thập toàn bộ prompt/response sẽ tạo ra một kho dữ liệu nhạy cảm mới. Thiết kế observability đồng thời với cơ chế bảo mật:

- **Quyền tối thiểu:** Dùng RAM roles/credentials tương ứng cho OSS, EAS, SLS, Model Studio; lưu API key trong secret manager/cơ chế quản lý bí mật, không nhúng vào config hoặc log.
- **Dữ liệu cần thiết:** Ưu tiên log metadata, token usage, timing, lỗi và version. Chỉ bật full inference logs khi có mục đích rõ, được phép lưu và có quyền truy cập, retention và quy trình xóa.
- **Masking và redaction:** Loại bỏ PII, authorization headers, API keys, tài liệu mật trước khi ghi log/trace. Kiểm tra cả exception message, tool arguments, stack trace và payload fallback.
- **Chi phí:** Dự toán chi phí EAS GPU/replicas, token API, canary traffic kép, SLS ingestion/retention, metric cardinality và tracing sampling. Theo dõi cost per successful answer thay vì chỉ cost per call.
- **Quản lý vòng đời:** Đặt retention cho logs và artifact theo cửa sổ điều tra/rollback, bucket/object versioning phù hợp; kiểm tra quyền xóa để tránh rollback phụ thuộc bản đã bị dọn.
- **Độ tin cậy:** Giữ đường thu thập telemetry không chặn hoạt động của ứng dụng nếu SLS/collector chậm; batch/sampling có giới hạn, bounded queues và giám sát lượng log bị rơi.

Một quyết định hay gặp: ghi toàn bộ output để tìm hallucination nhưng làm tăng rủi ro dữ liệu và chi phí. Cách phù hợp hơn là ghi **kết quả đánh giá tổng hợp**, dùng synthetic/golden set để debug công khai và lưu mẫu production đã được phép, đã ẩn danh với thời gian giữ ngắn.

## 9. Bài thực hành: theo dõi hai bản AI và diễn tập rollback

**Đề bài:** Xây dựng dịch vụ FAQ demo có hai phiên bản mô hình hoặc hai cấu hình model API, hai prompt versions, và bộ dữ liệu kiểm thử tiếng Việt. Triển khai theo một trong hai lối:

- **PAI-EAS:** Đăng ký model version mới, deploy candidate thành EAS service, dùng service group phân phối tỷ trọng traffic và chuyển lại stable khi có lỗi.
- **Model Studio:** Dùng ứng dụng/gateway sở hữu `model_id` và `prompt_version`; tạo flag route candidate 5%, ghi telemetry ứng dụng; chuyển về stable bằng cấu hình route.

Dù chọn lối nào, giữ các artifact và log của bài thực hành trong workspace/region phù hợp và tắt tài nguyên trả phí sau khi kết thúc.

### 9.1. Các bước thực hiện

1. Tạo release manifest cho bản stable, gồm ứng dụng, model, prompt, data/index version và kết quả golden evaluation.
2. Chuẩn bị 30–50 câu hỏi vàng và các trường hợp xấu: input trống, yêu cầu vượt phạm vi, không có tài liệu, ngôn ngữ tiếng Việt, JSON lỗi định dạng.
3. Đặt synthetic request; kiểm tra response code, schema, citation requirement và thời gian end-to-end.
4. Triển khai candidate; canary 5% rồi tăng lưu lượng khi đủ dữ liệu. Lưu `release_id`, `trace_id`, provider request ID, token usage, latency và error class.
5. Chủ động gây lỗi bằng một prompt version làm output sai schema hoặc mô phỏng timeout của provider. Xác minh dashboard phát hiện lỗi ngay cả khi HTTP còn 200.
6. Kích hoạt cơ chế giảm traffic/rollback; kiểm tra không còn request đi qua candidate và kết quả golden set trở lại mức chấp nhận.
7. Viết báo cáo sự cố ngắn với timeline, phiên bản tác động, metric trước/sau và bằng chứng trace/log đã được lọc dữ liệu.

### 9.2. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng mong đợi |
| --- | --- |
| Truy vết phiên bản | Từ một request ID tra được release, model, prompt, index và service version tương ứng |
| Phát hiện lỗi ngữ nghĩa | Có metric hoặc synthetic test phát hiện output invalid/thiếu nguồn dù HTTP 200 |
| Quan sát hiệu năng | Có p95 latency, trạng thái lỗi, token/cost theo route/version; TTFT nếu runtime có hỗ trợ |
| Phát hành an toàn | Có stable/candidate, ít nhất một lần tăng traffic có quan sát và khả năng quay lại |
| Rollback thành công | Sau rollback, tuyến request mới dùng bản ổn định, bài kiểm thử chất lượng và SLO được kiểm chứng |
| An toàn dữ liệu | Log mặc định không chứa key, prompt/response nhạy cảm hay PII; quyền truy cập và retention được xác định |
| Ghi nhận sự cố | Có timeline, chỉ số chứng minh, nguyên nhân giả định và hành động phòng ngừa |

## 10. Lỗi thiết kế phổ biến cần tránh

1. **Chỉ lưu tên model:** Bỏ qua phiên bản prompt và index khiến không thể tái dựng release đã phát sinh lỗi.
2. **Gắn nhãn `latest`:** Artifact có thể bị ghi đè mà không ai biết, khiến rollback thiếu cơ sở xác nhận checksum.
3. **Dùng uptime thay chất lượng:** EAS khỏe nhưng JSON schema sai, RAG thiếu trích dẫn hoặc tool chạy sai vẫn là lỗi ứng dụng.
4. **Ghi log toàn bộ dữ liệu nhạy cảm:** Biến công cụ quan sát thành nguồn lộ dữ liệu và tăng chi phí lưu trữ.
5. **Tổng hợp metric hai model vào một biểu đồ:** Regression của candidate bị che bởi lưu lượng stable; phải có phân đoạn theo route/version ở mức nhãn cardinality thấp.
6. **Retry đồng loạt khi 429:** Tạo thêm tải và chi phí, kéo dài outage; cần quota-aware rate limiting, jitter và deadline.
7. **Rollback chỉ một thành phần:** Model được đưa về bản cũ nhưng prompt/index/config tiếp tục ở bản mới không tương thích.
8. **Không kiểm tra lệnh rollback:** Tài liệu chỉ có nút "Rollback" nhưng không còn artifact hay công suất dự phòng; cần diễn tập định kỳ.
9. **Nhầm log kiểm toán với log suy luận:** Audit mặc định thường không chứa full prompt/response; bật inference logs đòi hỏi cân nhắc region, chi phí và quyền truy cập.
10. **Tuyên bố kết quả luôn lặp lại:** Đầu ra mô hình phi tất định hoặc backend provider cập nhật có thể khác; cần đánh giá theo tiêu chí kết quả và báo cáo mức độ tin cậy.

## 11. Tài liệu chính thức để đối chiếu

- [Alibaba Cloud PAI – Register and manage models](https://www.alibabacloud.com/help/en/pai/register-and-manage-models): đăng ký model và quản lý các version trong Model Management.
- [Alibaba Cloud PAI – Deploy a model as an online service](https://www.alibabacloud.com/help/en/pai/model-deployment): khái niệm EAS, triển khai model và giám sát tài nguyên.
- [Alibaba Cloud PAI – Manage service groups](https://www.alibabacloud.com/help/en/pai/manage-service-groups): phân bổ traffic theo replica hoặc trọng số phục vụ canary.
- [Alibaba Cloud PAI – Configure scheduled model deployment](https://www.alibabacloud.com/help/en/pai/configure-scheduled-model-deployment): xem lịch sử service version và thao tác rollback bản cụ thể.
- [Alibaba Cloud PAI – Service monitoring overview](https://www.alibabacloud.com/help/en/pai/service-monitoring): QPS, response time, tài nguyên, metric LLM và giới hạn dashboard.
- [Alibaba Cloud PAI – Logging, monitoring, and alerting](https://www.alibabacloud.com/help/en/pai/service-monitoring-and-alerting/): log EAS, SLS, ARMS và cảnh báo.
- [Alibaba Cloud Model Studio – Model monitoring](https://www.alibabacloud.com/help/en/model-studio/model-telemetry/): audit/inference logs, monitoring/alert, data delivery và phạm vi hỗ trợ.
- [Alibaba Cloud Model Studio – Error codes](https://www.alibabacloud.com/help/en/model-studio/error-code-start): nhận diện lỗi và dùng request ID để điều tra.
