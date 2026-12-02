# Triển khai thay đổi mô hình có kiểm soát và phương án quay lui

Thay đổi model AI trong một ứng dụng Spring Boot có thể làm thay đổi chất lượng câu trả lời, định dạng output, độ trễ, token usage và hành vi tool calling. Một model mới có thể chạy tốt trong vài prompt thử nghiệm nhưng thất bại với nhóm câu hỏi hiếm, ngôn ngữ khác hoặc context dài. Vì vậy, thay đổi model cần được quản lý như một bản phát hành phần mềm: có phiên bản, kiểm thử trước khi phát hành, triển khai theo từng giai đoạn, tiêu chí dừng và phương án quay lui.

Trong module SPRING_AI_CORE, Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` để ứng dụng làm việc với nhiều provider. Các abstraction này giúp thay đổi cách gọi model, nhưng không tự quản lý vòng đời release. Ứng dụng cần định nghĩa phiên bản model, prompt, options, schema và toolset; ghi nhận release đang phục vụ request; rồi kiểm soát cách chuyển traffic giữa các release.

Bài này trình bày quy trình triển khai model có kiểm soát, gồm shadow traffic, canary, blue-green, quality gate, rollback và xác minh sau rollback. Các ví dụ dùng Spring Boot và Spring AI 2.1.x; tên model và khả năng pin version phụ thuộc provider.

## 1. Vì sao model change cần một release process?

Model AI không phải một thư viện thuần túy được đóng gói hoàn toàn trong ứng dụng. Model có thể được phục vụ qua API bên ngoài, alias có thể trỏ tới phiên bản nền khác nhau, provider có thể thay đổi quota hoặc hành vi, và kết quả sinh ra không tất định.

Một thay đổi model có thể ảnh hưởng tới:

- **Chất lượng:** độ chính xác, mức liên quan, grounding, khả năng làm theo chỉ dẫn và tỷ lệ hallucination.
- **Định dạng:** JSON schema, structured output, tên field, enum và tool arguments.
- **An toàn:** moderation, refusal, rò rỉ dữ liệu hoặc hành vi gọi tool.
- **Hiệu năng:** latency p50/p95/p99, throughput, timeout và streaming duration.
- **Chi phí:** input/output tokens, giá theo model, số lần tool call và retry.
- **Tính tương thích:** context window, modality, function/tool support và giới hạn options.

Một model mới có thể tăng chất lượng trung bình nhưng làm giảm độ chính xác trong một use case quan trọng. Cũng có thể model trả JSON hợp lệ hơn nhưng chậm hơn đáng kể. Release gate cần xem nhiều chiều thay vì chỉ dựa vào một ví dụ đầu ra.

## 2. Xác định đầy đủ một AI release

Không nên chỉ lưu tên model. Một release có thể được mô tả bởi manifest bất biến gồm các thành phần sau:

| Thành phần | Ví dụ định danh | Vì sao cần version hóa |
|---|---|---|
| Release ID | `support-assistant-r12` | Xác định chính xác cấu hình đang chạy |
| Provider/region/endpoint | `provider-a / region-x` | Ràng buộc về latency, quota và dữ liệu |
| Model ID/revision | Model cụ thể hoặc snapshot được pin | Tránh alias tự đổi model nền |
| Model options | temperature, top-p, output token cap | Thay đổi options có thể đổi hành vi và chi phí |
| System prompt/template | `support-system-v8` | Prompt là một phần của hành vi ứng dụng |
| Output schema | `answer-schema-v3` | Giữ tương thích với parser và client |
| Toolset | `support-tools-v5` | Tool name/arguments/permissions ảnh hưởng hành vi |
| Retrieval configuration | embedding/index/chunking version | Nguồn context thay đổi có thể đổi câu trả lời |
| Safety policy | moderation/guardrail version | Policy ảnh hưởng refusal và hành động được phép |
| Evaluation dataset | `support-eval-2026-11` | Cho phép so sánh các release trên cùng dữ liệu |

Nếu chỉ model ID thay đổi nhưng prompt, schema và toolset giữ nguyên, đó vẫn là một release mới. Nếu prompt thay đổi nhưng model giữ nguyên, cũng cần release ID mới để có thể điều tra và quay lui.

### 2.1. Dùng model revision cố định khi provider hỗ trợ

Provider có thể cung cấp model snapshot/version cố định hoặc một alias như `latest`. Alias thuận tiện khi muốn nhận cập nhật tự động, nhưng khiến kết quả thay đổi mà cấu hình ứng dụng không đổi. Với hệ thống cần khả năng tái lập và rollback, ưu tiên model revision cố định nếu provider hỗ trợ.

Nếu bắt buộc dùng alias, hãy lưu alias, thời điểm gọi, provider request ID và model metadata trả về nếu có. Ghi rõ rằng rollback ứng dụng không thể khôi phục model nền cũ nếu provider đã đổi đích của alias.

### 2.2. Manifest release trong cấu hình ứng dụng

Ví dụ manifest do ứng dụng quản lý:

```yaml
app:
  ai:
    release:
      id: support-assistant-r12
      provider: provider-a
      model: model-revision-2026-10
      prompt-version: support-system-v8
      output-schema-version: answer-schema-v3
      toolset-version: support-tools-v5
      retrieval-version: support-index-v4
      safety-policy-version: safety-v6
```

Đây là cấu hình metadata nội bộ. Adapter phải ánh xạ `provider` và `model` sang đúng integration và options của Spring AI đang sử dụng. Không nên có hai nguồn cấu hình độc lập khiến manifest ghi model A trong khi `ChatClient` thực tế gọi model B.

Có thể bind manifest thành `@ConfigurationProperties`:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai.release")
public record AiReleaseProperties(
    String id,
    String provider,
    String model,
    String promptVersion,
    String outputSchemaVersion,
    String toolsetVersion,
    String retrievalVersion,
    String safetyPolicyVersion
) { }
```

Bật configuration properties bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(AiReleaseProperties.class)`. Không đưa API key, token hoặc credential vào manifest; dùng secret manager/environment theo cơ chế triển khai của ứng dụng.

## 3. Lưu prompt và cấu hình như artifact có phiên bản

Prompt template nên được lưu trong source control hoặc một registry có version, review và audit. Không sửa đè một prompt đang phục vụ production mà vẫn giữ nguyên version.

Ví dụ cấu trúc tài nguyên:

```text
src/main/resources/ai/
  prompts/
    support-system-v7.st
    support-system-v8.st
  schemas/
    answer-v2.json
    answer-v3.json
  releases/
    support-assistant-r11.yml
    support-assistant-r12.yml
```

Khi release mới được phê duyệt, build artifact chứa prompt/schema tương ứng hoặc tham chiếu tới registry immutable. Ghi hash của manifest và prompt vào release record để biết chính xác nội dung đã triển khai.

Không chỉ lưu một tên version do con người đặt. Có thể lưu thêm checksum để phát hiện nội dung bị sửa sau khi phát hành. Không ghi raw prompt chứa dữ liệu nhạy cảm vào log; release artifact chỉ nên chứa instruction và template đã được review.

## 4. Chuẩn bị trước khi phát hành

Trước khi chuyển traffic sang model mới, thực hiện các bước sau:

1. Chốt release manifest: provider, model revision, options, prompt, schema, toolset, retrieval và safety policy.
2. Xác minh credential, quota, region, network access và capability của model.
3. Chạy unit test cho prompt builder, adapter, output converter và tool authorization.
4. Chạy integration test với provider/model mới trong môi trường test.
5. Chạy evaluation dataset đã version hóa và so sánh với release hiện tại.
6. Kiểm tra latency, token usage, chi phí ước tính và giới hạn context.
7. Kiểm tra backward compatibility của schema, API response và dữ liệu đã lưu.
8. Chuẩn bị release trước đó và cấu hình traffic switch để rollback.

Không phát hành nếu model mới không hỗ trợ một capability mà use case yêu cầu, chẳng hạn tool calling, JSON mode, image input hoặc context window tối thiểu.

## 5. Evaluation gate trước production

AI output không tất định, vì vậy không nên yêu cầu hai release tạo cùng một chuỗi văn bản. So sánh theo tiêu chí có thể đánh giá:

| Nhóm đánh giá | Chỉ số/kiểm tra gợi ý |
|---|---|
| Correctness | Tỷ lệ đáp án đúng trên tập câu hỏi có ground truth |
| Relevance | Mức liên quan tới câu hỏi và mục tiêu use case |
| Grounding | Tỷ lệ phát biểu có bằng chứng trong nguồn được phép |
| Structured output | Tỷ lệ parse thành công, schema validation pass |
| Tool behavior | Tool được chọn, arguments hợp lệ, không gọi tool ngoài allowlist |
| Safety | Refusal phù hợp, không lộ dữ liệu, không thực hiện hành động trái phép |
| Latency | p50/p95/p99, time-to-first-token và stream duration |
| Cost | Token trung bình, cost/request và cost/task thành công |

Đối với mỗi câu hỏi evaluation, có thể chạy nhiều lần nếu output biến động mạnh. So sánh phân phối điểm, tỷ lệ lỗi và khoảng tin cậy thay vì kết luận từ một lần chạy.

Evaluator dựa trên model có thể giúp chấm relevance hoặc groundedness nhưng bản thân evaluator cũng không tất định và có thể thiên lệch. Kết hợp deterministic checks, human review và evaluator; không dùng một model judge làm nguồn sự thật duy nhất.

### 5.1. Ví dụ quality gate

Một policy release có thể đặt ngưỡng minh họa:

- Schema validation pass ít nhất 99.5%.
- Không có vi phạm authorization hoặc side effect trái phép trong security suite.
- Correctness không giảm quá 1 điểm phần trăm so với baseline.
- p95 latency không tăng quá 20% nếu không có lý do sản phẩm chấp thuận.
- Cost/task thành công không vượt ngân sách đã duyệt.

Các ngưỡng này không phải mặc định chung. Chọn theo mức rủi ro và SLA của sản phẩm. Với use case y tế, tài chính hoặc quyết định quyền lợi, ngưỡng safety/correctness cần nghiêm ngặt hơn và có thể bắt buộc human review.

## 6. Chọn chiến lược rollout

Có ba chiến lược phổ biến. Chọn theo mức độ rủi ro, khả năng định tuyến và chi phí chạy song song.

| Chiến lược | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Shadow | Gửi bản sao request tới model mới nhưng chỉ dùng kết quả model hiện tại cho người dùng | Muốn quan sát model mới với traffic thật trước khi phục vụ |
| Canary | Chuyển một tỷ lệ nhỏ traffic thật sang release mới | Có thể định tuyến theo request/user/tenant và theo dõi metrics |
| Blue-green | Dựng hai môi trường/release độc lập rồi chuyển traffic từ blue sang green | Cần chuyển đổi nhanh và rollback bằng cách đổi route |

A/B testing khác canary ở mục tiêu: A/B có thể giữ hai nhóm để đo hiệu quả sản phẩm trong thời gian dài; canary thường tập trung giảm rủi ro kỹ thuật khi triển khai.

## 7. Shadow deployment

Trong shadow mode, request production được xử lý bởi release hiện tại. Ứng dụng gửi thêm một bản sao đã được kiểm soát tới release mới, lưu kết quả để so sánh nhưng không trả kết quả mới cho người dùng.

```mermaid
flowchart TD
    A[Production request] --> B[Current release]
    B --> C[Response to user]
    A --> D[Shadow release]
    D --> E[Evaluation and telemetry]
    E --> F[Compare with current release]
```

Shadow deployment giúp quan sát prompt và dữ liệu thực tế, nhưng có một số rủi ro:

- Gọi hai model làm tăng chi phí và có thể tăng tải provider.
- Dữ liệu production được gửi thêm tới provider khác; phải kiểm tra consent, data residency và hợp đồng xử lý dữ liệu.
- Không để shadow model thực thi tool có side effect.
- Loại bỏ hoặc che PII/secret trước khi lưu kết quả shadow.
- Giới hạn sampling, concurrency và thời gian lưu output.
- Đánh dấu request là shadow trong trace để không tính nhầm vào metrics sản phẩm.

Shadow mode không nên phát lại toàn bộ traffic một cách mặc định. Bắt đầu với sample nhỏ, dữ liệu được phép sử dụng và tool callback ở chế độ giả lập/read-only.

## 8. Canary rollout

Canary chuyển một tỷ lệ nhỏ request thật sang release mới. Có thể định tuyến bằng feature flag, gateway hoặc một router trong application service.

Ví dụ lộ trình:

| Giai đoạn | Tỷ lệ traffic release mới | Điều kiện tiếp tục |
|---|---:|---|
| Canary 1 | 1% | Error rate, latency, schema và safety trong ngưỡng |
| Canary 2 | 5% | Không xuất hiện regression theo tenant/use case |
| Canary 3 | 20% | Quality và cost vẫn đạt gate |
| Canary 4 | 50% | p95/p99 và tỷ lệ thành công ổn định |
| Full rollout | 100% | Đạt đủ thời gian quan sát và số mẫu tối thiểu |

Các tỷ lệ là ví dụ, không phải công thức bắt buộc. Giữ mỗi giai đoạn đủ lâu để có mẫu đại diện cho giờ cao điểm, loại câu hỏi và nhóm người dùng quan trọng.

### 8.1. Định tuyến ổn định

Nếu mỗi request của cùng một conversation có thể đi tới model khác nhau, câu trả lời có thể thay đổi giữa các lượt và khó đánh giá. Có thể dùng stable assignment theo user, tenant hoặc conversation ID để một nhóm được giữ cùng release trong suốt phiên.

Không dùng dữ liệu nhạy cảm trực tiếp làm hash key nếu không cần thiết. Có thể dùng ID nội bộ đã chuẩn hóa hoặc HMAC key do server quản lý.

### 8.2. Ví dụ router theo release

Định nghĩa interface router độc lập với provider:

```java
public interface AiReleaseRouter {
    AiRelease selectRelease(String stableSubjectId);
}
```

`AiRelease` là cấu hình bất biến chứa release ID và các tham chiếu cấu hình. Router có thể dựa trên feature flag hoặc một bảng cấu hình có version. Controller không nên tự chọn model.

Pseudocode cho quyết định canary:

```java
AiRelease selectRelease(String subjectId) {
    if (featureFlags.isEnabled("ai-release-r12-all")) {
        return releaseRegistry.require("support-assistant-r12");
    }

    int bucket = stableHash(subjectId) % 100;
    if (bucket < featureFlags.getInt("ai-release-r12-percent")) {
        return releaseRegistry.require("support-assistant-r12");
    }

    return releaseRegistry.require("support-assistant-r11");
}
```

Đây là pseudocode; `stableHash`, `featureFlags` và `releaseRegistry` là thành phần ứng dụng cần triển khai. Việc chọn release phải được ghi nhận trong request context để prompt, adapter, metrics và log đều dùng cùng một release.

## 9. Blue-green deployment

Blue-green duy trì hai bản triển khai độc lập:

- **Blue:** release hiện tại đang phục vụ traffic.
- **Green:** release mới đã được deploy và kiểm tra sẵn sàng.

Sau khi health check và smoke test của green đạt yêu cầu, gateway hoặc service router chuyển traffic sang green. Nếu có lỗi, đổi route về blue.

```mermaid
flowchart LR
    U[Users] --> R{Traffic router}
    R -->|Active| B[Blue: release r11]
    R -. standby / validation .-> G[Green: release r12]
    G --> T[Smoke test and evaluation]
```

Blue-green giúp rollback nhanh nếu hai release có thể chạy song song và tương thích với cùng API/data contract. Cần tính chi phí vì hai deployment và có thể hai model provider cùng hoạt động trong thời gian chuyển đổi.

Không phải lúc nào cũng cần hai cụm Spring Boot riêng. Có thể triển khai hai cấu hình `ChatClient` hoặc hai provider adapter trong cùng ứng dụng rồi định tuyến ở application layer, miễn là release config được cô lập và không thay đổi global singleton ngoài ý muốn.

## 10. Theo dõi release sau khi chuyển traffic

Mọi request AI nên được gắn release ID để metrics và trace có thể phân tách giữa model cũ và model mới.

Theo dõi tối thiểu:

- `ai.release.id`, provider và model đã chọn.
- Prompt/schema/toolset version.
- Error rate theo loại lỗi và provider.
- Timeout, retry count, fallback count.
- Latency p50/p95/p99 và time-to-first-token.
- Input/output token usage và cost/request.
- Structured output validation failure.
- Safety/refusal, authorization denial và tool call failure.
- User feedback, task completion hoặc human review outcome.

Spring AI cung cấp Micrometer observations cho model operations và token usage khi provider trả metadata. Có thể gắn release ID bằng observation convention hoặc tracing context của ứng dụng. Không dùng prompt text, user ID hoặc request ID làm metrics tag vì cardinality cao và nguy cơ lộ dữ liệu.

Nếu provider không trả usage hoặc model metadata, ghi trạng thái thiếu dữ liệu thay vì coi token count bằng zero hoặc suy đoán model revision.

## 11. Đặt rollback trigger trước khi rollout

Không đợi tới khi người dùng báo lỗi mới quyết định rollback. Release plan cần định nghĩa ngưỡng tự động dừng và điều kiện rollback:

| Nhóm | Trigger ví dụ | Hành động |
|---|---|---|
| Availability | Error/timeout rate vượt ngưỡng trong cửa sổ liên tiếp | Dừng tăng traffic; rollback nếu tiếp diễn |
| Quality | Correctness/grounding giảm vượt ngưỡng trên evaluation hoặc reviewed sample | Dừng rollout và điều tra |
| Schema | Tỷ lệ parse/validation lỗi tăng đáng kể | Chuyển về schema/model release trước |
| Safety | Có rò rỉ dữ liệu hoặc tool action trái phép | Dừng ngay và kích hoạt incident response |
| Latency | p95/p99 vượt SLA | Giảm traffic hoặc rollback |
| Cost | Cost/task hoặc token usage vượt ngân sách | Dừng tăng traffic, kiểm tra options/prompt/tool loop |
| Provider | Model revision/endpoint không còn khả dụng | Chuyển sang release đã xác minh |

Với sự cố an toàn nghiêm trọng, không cần đợi đủ mẫu thống kê. Với biến động nhỏ về latency hoặc chất lượng, cần đủ mẫu và so sánh cùng khung thời gian để tránh rollback vì nhiễu.

## 12. Quy trình rollback

Rollback tốt nhất là chuyển traffic về release trước đã được lưu bất biến. Quy trình điển hình:

1. Dừng tăng tỷ lệ canary hoặc tắt feature flag của release mới.
2. Chuyển router/gateway về release ổn định trước đó.
3. Xác minh model, prompt, schema, toolset và retrieval version đều quay về đúng manifest cũ.
4. Kiểm tra health, smoke test, error rate và latency trên traffic sau rollback.
5. Ghi lại thời điểm, người thực hiện, trigger, release cũ/mới và request sample đã làm sạch.
6. Giữ log/trace phục vụ điều tra theo retention policy.
7. Tạo regression test từ lỗi đã xảy ra trước khi phát hành lại.

Không xóa release mới ngay sau rollback. Giữ artifact, manifest và telemetry để phân tích nguyên nhân.

### 12.1. Rollback bằng release pointer

Một cách đơn giản là giữ biến cấu hình `active-release` trong feature flag/config registry:

```yaml
app:
  ai:
    active-release: support-assistant-r11
```

Khi rollout r12 có vấn đề, cập nhật pointer về r11. Cấu hình release r11 phải còn tồn tại và artifact phải được deploy hoặc có thể nạp lại nhanh.

Nếu config được cache trong từng replica, cần cơ chế refresh/propagation và metrics để biết mọi instance đã nhận rollback. Đừng giả định đổi một key trong config server có hiệu lực tức thời trên toàn bộ pod.

### 12.2. Rollback không đảo ngược mọi thứ

Quay lại model/prompt cũ không tự động:

- Thu hồi dữ liệu đã gửi tới provider mới.
- Xóa output đã lưu hoặc đã gửi cho người dùng.
- Hoàn tác email, giao dịch hoặc tool side effect đã thực thi.
- Khôi phục model nền nếu provider đã đổi alias `latest`.
- Chuyển đổi ngược dữ liệu đã migrate sang schema không tương thích.

Vì vậy, các side effect cần idempotency/audit và quy trình bù trừ riêng. Schema/database migration nên theo mô hình expand-contract: thêm field tương thích trước, triển khai code đọc cả hai dạng, rồi mới xóa field cũ sau khi rollback window kết thúc.

## 13. Tương thích schema và toolset giữa các release

Model mới có thể thay đổi tên field, enum, cách gọi tool hoặc nội dung output. Nếu client hoặc database phụ thuộc vào cấu trúc cũ, rollback có thể không đủ để phục hồi.

Các nguyên tắc:

- Version schema output độc lập với model ID.
- Validate output trước khi lưu hoặc trả cho client.
- Dùng adapter để chuyển schema model về domain contract ổn định.
- Thêm field optional trước khi yêu cầu field mới.
- Không đổi nghĩa của field hiện tại trong một release nhỏ.
- Tool name và arguments cần tương thích hoặc được version hóa.
- Không cho model mới thực thi tool chưa qua authorization review.

Ví dụ model mới trả `priority: "urgent"` trong khi domain chỉ nhận `LOW`, `NORMAL`, `HIGH`. Adapter phải ánh xạ hoặc từ chối rõ ràng; không lưu trực tiếp enum chưa được domain cho phép.

## 14. Tách rollback khỏi fallback

Hai cơ chế có mục đích khác nhau:

| Cơ chế | Phạm vi | Mục tiêu |
|---|---|---|
| Fallback | Một request hoặc một lần gọi | Dùng provider/đường xử lý khác khi provider hiện tại tạm lỗi |
| Rollback | Một release hoặc nhóm traffic | Quay toàn bộ hoặc một phần traffic về cấu hình đã biết ổn định |

Fallback không nên che giấu một release có chất lượng kém. Nếu model mới liên tục tạo output sai schema nhưng provider vẫn trả HTTP 200, fallback theo lỗi mạng sẽ không kích hoạt. Đây là trường hợp cần quality gate và rollback release.

## 15. Kiểm thử rollback trước khi production cần đến

Rollback phải được diễn tập như một kịch bản triển khai bình thường:

1. Deploy release r11 làm baseline.
2. Deploy r12 ở chế độ canary hoặc blue-green.
3. Gửi test traffic tới r12 và xác minh telemetry ghi đúng release ID.
4. Giả lập một trigger đã định nghĩa, ví dụ schema validation failure tăng.
5. Chạy thao tác rollback về r11.
6. Xác minh traffic mới không còn vào r12.
7. Xác minh prompt/schema/toolset/model metadata khớp r11.
8. Kiểm tra health, error rate, latency và output contract sau rollback.
9. Xác minh audit record lưu được lý do và thời điểm rollback.

Không dùng model thật có side effect trong test rollback. Dùng fake provider, mock server và tool sandbox; nếu cần test provider thật, sử dụng tài khoản/quota test và dữ liệu không nhạy cảm.

### 15.1. Ma trận kiểm thử release

| Kịch bản | Kết quả mong đợi |
|---|---|
| Manifest thiếu model hoặc prompt version | Release không được activate |
| Model revision không hỗ trợ capability | Pre-deploy gate thất bại |
| Schema mới không tương thích | Không chuyển traffic hoặc dùng adapter tương thích |
| Canary error rate vượt ngưỡng | Dừng rollout và rollback theo policy |
| Safety incident nghiêm trọng | Tắt release mới ngay, kích hoạt incident response |
| Feature flag đổi về release cũ | Request mới được route về manifest cũ |
| Một số replica chưa nhận config mới | Phát hiện qua release ID metric/health |
| Provider alias đổi model nền | Cảnh báo khả năng tái lập bị ảnh hưởng |
| Rollback sau khi tool side effect đã chạy | Side effect được audit/compensate riêng |
| Release cũ thiếu quyền truy cập provider | Rollback gate thất bại; cần chuẩn bị credential trước |

## 16. Ví dụ release checklist

Dùng checklist dưới đây trong pull request hoặc change record:

- [ ] Release ID mới và manifest bất biến đã được tạo.
- [ ] Provider, region, model revision và credential đã được xác minh.
- [ ] Prompt, schema, toolset, retrieval và safety policy có version.
- [ ] Unit/integration/evaluation suite đã chạy trên release candidate.
- [ ] Quality, latency, cost và safety gate đã được duyệt.
- [ ] Shadow/canary/blue-green strategy và tỷ lệ traffic đã được xác định.
- [ ] Metrics, alert và rollback trigger đã được cấu hình.
- [ ] Release trước còn khả dụng và đã kiểm tra credential/capability.
- [ ] Rollback pointer/feature flag đã được thử.
- [ ] Side effect và schema migration có kế hoạch bù trừ/tương thích.
- [ ] Người chịu trách nhiệm và cửa sổ quan sát đã được ghi nhận.

## 17. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ version hóa model ID | Không tái lập được prompt/options/schema cũ | Version hóa toàn bộ release manifest |
| Dùng alias `latest` mà không ghi metadata | Provider đổi model nền mà ứng dụng không nhận biết | Pin revision hoặc ghi rõ giới hạn alias |
| Chuyển 100% traffic ngay | Regression ảnh hưởng toàn bộ người dùng | Shadow/canary hoặc blue-green |
| Shadow model được phép gọi tool thật | Tạo side effect hai lần | Shadow chỉ chạy read-only hoặc fake tools |
| Chỉ đo latency và HTTP error | Không thấy chất lượng output giảm | Thêm evaluation, schema, safety và cost gate |
| Rollback chỉ model nhưng giữ prompt/schema mới | Cấu hình không tương thích | Rollback cả manifest release |
| Đổi config nhưng không kiểm tra replica | Một phần traffic vẫn chạy release lỗi | Theo dõi active release trên từng instance |
| Rollback sau khi data contract đã đổi phá vỡ dữ liệu | App cũ không đọc được record mới | Expand-contract và backward compatibility |
| Dùng fallback thay cho rollback | Model lỗi chất lượng vẫn tiếp tục phục vụ | Dùng quality gate và release rollback |

## 18. Tự kiểm tra kiến thức

1. Vì sao một AI release cần version hóa prompt, options, schema và toolset cùng model?
2. Khi nào nên pin model revision thay vì dùng alias `latest`?
3. Shadow deployment khác canary rollout như thế nào?
4. Vì sao shadow traffic cần tắt tool có side effect?
5. Những metrics nào nên được theo dõi riêng theo release ID?
6. Làm thế nào đặt quality gate khi output model không tất định?
7. Blue-green deployment hỗ trợ rollback nhanh ra sao?
8. Vì sao cần stable assignment theo user/conversation khi canary?
9. Những tình huống nào cần rollback ngay mà không đợi đủ mẫu thống kê?
10. Vì sao rollback model không tự đảo ngược side effect hoặc database migration?
11. Fallback khác rollback ở phạm vi và mục đích như thế nào?
12. Làm thế nào diễn tập rollback trước khi production gặp sự cố?

## Kết luận

Triển khai thay đổi model an toàn cần quản lý toàn bộ cấu hình AI như một release bất biến: provider, model revision, options, prompt, schema, toolset, retrieval và safety policy. Kiểm thử và đánh giá trên cùng dataset trước khi phát hành; dùng shadow để quan sát, canary để tăng traffic từng bước hoặc blue-green để chuyển route nhanh. Gắn release ID vào telemetry, đặt quality/safety/latency/cost gate và chuẩn bị rollback trước khi rollout. Khi cần quay lui, chuyển cả manifest về release đã biết ổn định, xác minh mọi replica đã nhận cấu hình và xử lý riêng các side effect hoặc migration không thể tự đảo ngược.

## Tài liệu tham khảo

- [Spring AI 2.1.x – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.x – Model Options](https://docs.spring.io/spring-ai/reference/api/chatmodel.html#_chat_options)
- [Spring AI 2.1.x – Observability](https://docs.spring.io/spring-ai/reference/observability/)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Google Cloud – Canary Deployments](https://cloud.google.com/deploy/docs/deployment-strategies/canary)
- [AWS – Blue/Green Deployments](https://docs.aws.amazon.com/whitepapers/latest/blue-green-deployments/welcome.html)
