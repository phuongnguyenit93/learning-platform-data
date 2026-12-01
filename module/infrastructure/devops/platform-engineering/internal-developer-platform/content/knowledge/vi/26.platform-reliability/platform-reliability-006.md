# Hiển thị trạng thái suy giảm thay vì khẳng định kết quả chưa được xác minh

Một developer bấm nút tạo database trong Internal Developer Platform (IDP). API gửi yêu cầu tới cloud provider, nhưng kết nối timeout trước khi nhận response. Portal hiện thông báo “Tạo database thất bại” và cho phép bấm Create lại. Developer thử lần nữa; provider thực ra đã tạo database ở lần đầu, nên lần thứ hai tạo thêm một resource. Một tình huống khác: provider đã báo database Ready, nhưng catalog và secret binding chưa được cập nhật. Portal hiển thị “Service sẵn sàng” dù ứng dụng chưa thể kết nối. Ở cả hai trường hợp, vấn đề nằm ở cách nền tảng mô tả điều mình biết.

Một hệ thống đáng tin cậy không phải lúc nào cũng biết trạng thái thực tế ngay lập tức. Network partition, timeout, cache cũ, event đến trễ, provider outage và workflow bất đồng bộ đều có thể làm bằng chứng chưa đầy đủ. Khi đó, UI và API cần thể hiện **điều đã xác minh, điều đang chờ, điều đang suy giảm và điều chưa biết**. Trạng thái UNKNOWN không có nghĩa tác vụ chắc chắn thất bại; nó có nghĩa hệ thống chưa đủ bằng chứng để khẳng định thành công hoặc thất bại.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Người dùng dựa vào portal, self-service API, service catalog, workflow status và deployment status để quyết định bước tiếp theo. Nếu nền tảng báo xanh sai, developer có thể tiếp tục thay đổi trên một trạng thái không tồn tại; nếu báo đỏ sai, họ có thể retry và tạo side effect trùng. Bài học này trình bày mô hình trạng thái trung thực, phân biệt trạng thái tác vụ với độ mới của dữ liệu, thiết kế API/UI cho degraded mode, xử lý unknown outcome, retry/cancel an toàn, status aggregation, observability, runbook và kiểm thử.

Các trạng thái, schema, thông điệp và ví dụ trong bài là mô hình tham khảo. Tổ chức cần định nghĩa semantics theo workflow, provider contract, security policy và kỳ vọng của developer. Không có một nhãn trạng thái duy nhất phù hợp cho mọi loại tài nguyên hoặc mọi hành trình.

## 1. Vì sao phải hiển thị trạng thái suy giảm?

Một IDP có thể gặp nhiều tình huống mà bằng chứng không hoàn chỉnh:
- API đã nhận request nhưng workflow chưa bắt đầu.
- Provider đã thực hiện side effect nhưng response bị mất.
- Resource đã Ready ở provider nhưng catalog chưa reconcile.
- Secret đã cấp nhưng workload chưa nhận.
- Dashboard query backend unavailable, dữ liệu hiển thị là snapshot cũ.
- Event đến trễ hoặc sai thứ tự.
- Control plane không truy cập được nhưng workload hiện tại vẫn chạy.
- Một dependency hoạt động một phần, chỉ một số operation/region bị ảnh hưởng.

Nếu UI chỉ có hai trạng thái xanh/đỏ, nó buộc một hệ thống phân tán phải đưa ra kết luận quá sớm. Những nhãn như “Success” và “Failed” cần bằng chứng đủ mạnh và định nghĩa rõ.

### 1.1. Hậu quả của trạng thái sai

| Hiển thị sai | Hành vi người dùng có thể xảy ra | Rủi ro |
|---|---|---|
| Báo Success khi chỉ mới nhận request | Developer deploy tiếp hoặc gửi traffic | Dùng resource chưa sẵn sàng |
| Báo Failed khi response timeout nhưng provider đã tạo resource | Developer submit lại | Duplicate resource và chi phí |
| Báo Healthy bằng cache cũ | On-call bỏ qua sự cố | Quyết định dựa trên dữ liệu stale |
| Báo Degraded nhưng không nêu phần bị ảnh hưởng | Developer dừng mọi thao tác | Gián đoạn không cần thiết |
| Báo Unknown như một lỗi terminal | Developer xóa hoặc tạo lại | Mất dấu side effect |
| Báo Green khi evaluator không có dữ liệu | Team tin rằng SLO đạt | False confidence |
| Báo Pending vô thời hạn | Người dùng chờ mà không biết hành động | Workflow bị bỏ quên |

### 1.2. Nguyên tắc cốt lõi

1. Chỉ khẳng định điều có evidence và đúng scope.
2. Phân biệt trạng thái công việc với trạng thái quan sát.
3. Hiển thị timestamp và nguồn của lần xác minh gần nhất.
4. UNKNOWN là trạng thái hợp lệ, không tự đổi thành success hoặc failure.
5. Nói rõ chức năng nào còn dùng được và chức năng nào bị hạn chế.
6. Chỉ đưa ra hành động retry/cancel khi backend biết hành động đó an toàn.
7. Khi dữ liệu stale hoặc thiếu, không dùng nó để mở rộng quyền hoặc xác nhận điều kiện bảo mật.
8. Khi có bằng chứng mới, cập nhật trạng thái có version và giữ lịch sử chuyển trạng thái.

## 2. Tách các chiều trạng thái thay vì nhồi vào một enum

Một lỗi thiết kế phổ biến là dùng một trường status để biểu diễn mọi thứ. Ví dụ READY, DEGRADED, STALE, UNKNOWN, FAILED và RUNNING bị đặt ngang hàng, dù chúng mô tả những khía cạnh khác nhau.

Nên tách ít nhất bốn chiều:

- **Operation state:** tác vụ hoặc resource đang ở bước nào?
- **Capability availability:** người dùng hiện có thể thực hiện chức năng nào?
- **Freshness:** bằng chứng được cập nhật gần đây đến đâu?
- **Confidence/verification:** kết luận đã được xác minh bằng nguồn nào và ở mức nào?

Ví dụ, một database có thể có:
- Operation state: SUCCEEDED.
- Observed resource state: READY.
- Catalog sync: PENDING.
- Freshness: FRESH.
- Overall capability: DEGRADED vì secret binding chưa hoàn tất.

Hoặc một workload có thể có:
- Last observed state: HEALTHY.
- Freshness: STALE.
- Confidence: LOW.
- Current state: UNKNOWN vì control plane đã mất kết nối.

### 2.1. Operation state

| Trạng thái | Ý nghĩa | Có phải terminal? |
|---|---|---|
| ACCEPTED | Request đã được tiếp nhận và có identity | Không |
| QUEUED | Đang chờ worker/dependency | Không |
| RUNNING | Đang thực thi | Không |
| WAITING_APPROVAL | Đang chờ quyết định có thẩm quyền | Không |
| VERIFYING | Side effect đã xảy ra, đang kiểm tra hậu điều kiện | Không |
| SUCCEEDED | Outcome cuối đã được xác minh theo contract | Có |
| FAILED | Có bằng chứng lỗi terminal và không còn tự retry | Có |
| CANCELLED | Đã hủy an toàn theo semantics của workflow | Có |
| EXPIRED | Request hết deadline/TTL theo policy | Có |
| NEEDS_ATTENTION | Một phần side effect đã xảy ra, cần người hoặc quy trình xử lý | Có hoặc trạng thái can thiệp |
| UNKNOWN | Chưa đủ bằng chứng xác định outcome hiện tại | Không nhất thiết; cần reconciliation |

UNKNOWN có thể là trạng thái quan sát tạm thời, không nhất thiết là terminal của workflow. Nếu workflow store bị mất hoặc không truy cập được, UI có thể biết request ID nhưng không thể khẳng định tác vụ đã dừng.

### 2.2. Capability availability

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| AVAILABLE | Chức năng hoạt động theo contract | Catalog read và create service bình thường |
| DEGRADED | Một phần chức năng bị hạn chế | Cloud provisioning queue, Git vẫn hoạt động |
| READ_ONLY | Đọc được nhưng không thể ghi | Catalog snapshot trong thời gian API lỗi |
| UNAVAILABLE | Không thể cung cấp capability | Identity API không thể xác thực phiên mới |
| MAINTENANCE | Tạm ngừng theo lịch hoặc quyết định vận hành | Provisioning đang trong maintenance |
| UNKNOWN | Chưa đủ telemetry để xác định | Health evaluator không cập nhật |

### 2.3. Freshness và verification

| Trạng thái | Ý nghĩa |
|---|---|
| FRESH | Dữ liệu nằm trong freshness budget |
| AGING | Dữ liệu gần ngưỡng stale |
| STALE | Dữ liệu đã vượt freshness budget |
| MISSING | Không có dữ liệu cần thiết |
| UNKNOWN | Không thể xác định freshness hoặc nguồn |

Freshness là thuộc tính của evidence. Một resource có thể thực sự đang READY nhưng status projection stale; cũng có thể resource đã lỗi nhưng snapshot cũ vẫn ghi READY. Vì thế không nên đổi operation state thành FAILED chỉ vì dữ liệu stale.

Confidence nên được diễn giải bằng bằng chứng cụ thể như authoritative source, successful verification, version match và timestamp. Tránh hiển thị một phần trăm confidence giả tạo nếu không có mô hình thống kê có thể giải thích.

## 3. Xây dựng status model cho một workflow

Một workflow provisioning có thể dùng state machine sau:

~~~mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> VALIDATING
    VALIDATING --> REJECTED: Policy/input denied
    VALIDATING --> QUEUED: Valid request
    VALIDATING --> RUNNING: Immediate execution
    QUEUED --> RUNNING: Worker claims job
    RUNNING --> VERIFYING: Provider operation completed
    RUNNING --> RETRY_WAIT: Retryable failure
    RETRY_WAIT --> RUNNING: Retry budget remains
    VERIFYING --> SUCCEEDED: Postconditions verified
    VERIFYING --> NEEDS_ATTENTION: Partial state or reconciliation failed
    RUNNING --> UNKNOWN: Outcome cannot be observed
    UNKNOWN --> VERIFYING: Reconciliation resumes
    UNKNOWN --> NEEDS_ATTENTION: Cannot resolve safely
    RUNNING --> FAILED: Terminal error
    ACCEPTED --> CANCELLED: Safe cancellation
    QUEUED --> CANCELLED: Cancel before execution
    RETRY_WAIT --> EXPIRED: Deadline passed
~~~

Tên state là ví dụ. Mỗi transition phải có:
- State hiện tại và state đích hợp lệ.
- Actor/system thực hiện.
- Event ID và workflow ID.
- Timestamp và version.
- Reason code.
- Evidence/source.
- Idempotency/attempt reference.
- Điều kiện để retry, cancel hoặc terminal.

### 3.1. Không cho phép transition tùy ý

Ví dụ:
- SUCCEEDED không được chuyển ngược về RUNNING chỉ vì event cũ đến muộn.
- CANCELLED chỉ được phát khi side effect đã dừng hoặc workflow xác minh không còn operation đang chạy.
- FAILED chỉ được phát khi outcome đã xác định và retry policy đã kết thúc.
- UNKNOWN có thể chuyển sang VERIFYING khi reconciliation bắt đầu.
- NEEDS_ATTENTION cần có owner và next action.

Dùng optimistic concurrency hoặc state version để từ chối event stale. Một event có sequence/version thấp hơn state hiện tại không được ghi đè trạng thái mới hơn.

### 3.2. Phân biệt workflow state và resource state

Workflow có thể SUCCEEDED nhưng resource sau đó bị xóa hoặc degraded. Resource có thể READY trong provider nhưng workflow vẫn VERIFYING vì secret binding hoặc catalog sync chưa hoàn tất. Hai đối tượng cần status model riêng và liên kết qua resource ID/workflow ID.

## 4. Evidence model: trạng thái phải có căn cứ

Một trạng thái có ích cần trả lời:
- Ai hoặc hệ thống nào quan sát?
- Quan sát cái gì?
- Khi nào?
- Dựa trên phiên bản nào?
- Bằng chứng còn trong freshness window không?
- Có nguồn khác mâu thuẫn không?
- Lần reconcile gần nhất thành công lúc nào?

Một evidence record có thể gồm:
- subject/resource/workflow ID.
- observed state và normalized reason.
- source/provider.
- observedAt và ingestedAt.
- source revision/ETag/version.
- verification method.
- freshness TTL.
- correlation/operation ID.
- evidence quality: verified, inferred, stale, missing.
- owner và runbook reference.

### 4.1. Timestamp cần có ngữ nghĩa rõ

Phân biệt:
- **event time:** lúc sự kiện xảy ra ở nguồn.
- **observed time:** lúc controller đọc được trạng thái.
- **ingest time:** lúc hệ thống nhận event.
- **last successful sync:** lần đồng bộ cuối hoàn tất.
- **last attempted sync:** lần thử gần nhất, có thể thất bại.

Không hiển thị “Updated just now” chỉ vì UI vừa đọc cache. Cần hiển thị thời điểm nguồn được quan sát, không chỉ thời điểm API trả response.

### 4.2. Nguồn bằng chứng và thứ tự ưu tiên

Một ví dụ:
1. Authoritative provider API/transaction result.
2. Provider operation status có ID và terminal evidence.
3. Runtime health/smoke test xác minh khả năng sử dụng.
4. Catalog projection được reconcile.
5. Event/queue state.
6. Cache hoặc dashboard snapshot.

Thứ tự thực tế phụ thuộc loại dữ liệu. Catalog là authority cho owner metadata; cloud provider là authority cho resource existence; application smoke test là evidence về khả năng sử dụng. Không có một nguồn duy nhất đúng cho mọi câu hỏi.

### 4.3. Không biến suy luận thành sự thật

Nếu worker biến mất khỏi queue, điều đó không chứng minh workflow thất bại. Nếu provider API timeout, điều đó không chứng minh resource chưa được tạo. Nếu pod không xuất hiện trong catalog, điều đó không chứng minh deployment chưa chạy. Ghi nhận điều quan sát được và đánh dấu outcome UNKNOWN cho đến khi reconcile.

## 5. Freshness budget và trạng thái stale

Mỗi loại dữ liệu có mức chấp nhận stale khác nhau. Search suggestions có thể chậm vài phút; authorization hoặc credential revocation có thể cần propagation nhanh hơn nhiều.

| Data type | Freshness requirement minh họa | Khi vượt ngưỡng |
|---|---|---|
| Service owner/catalog metadata | 1–5 phút | AGING/STALE; hạn chế thay đổi destructive |
| Workflow progress | 15–60 giây | Status có thể stale, giữ last known state |
| Provider resource state | Theo provider polling contract | UNKNOWN nếu không xác minh |
| Deployment rollout state | Theo controller sync interval | STALE/UNKNOWN |
| Policy/authorization bundle | Theo security revocation contract | Fail-safe theo action |
| Secret/certificate validity | Dựa trên expiry/rotation budget | Alert trước khi hết hạn |
| Cost analytics | Vài giờ hoặc theo batch | Hiển thị last refresh |
| Observability dashboard | Theo ingest/query SLO | STALE hoặc PARTIAL |

Đây là ngưỡng ví dụ, không phải mặc định. Freshness budget phải được xác định theo tác động của dữ liệu cũ.

### 5.1. Hiển thị tuổi dữ liệu

Thay vì chỉ hiển thị một dấu chấm xanh, có thể ghi:
- “Đã xác minh từ cloud provider lúc 10:42 UTC.”
- “Catalog chưa đồng bộ; lần đồng bộ thành công cuối lúc 10:39 UTC.”
- “Trạng thái hiện tại chưa xác minh; lần quan sát cuối cách đây 8 phút.”
- “Dashboard đang hiển thị dữ liệu đến 10:40 UTC.”

Không dùng từ “hiện tại” nếu evidence đã vượt freshness budget.

### 5.2. Stale không đồng nghĩa unavailable

Nếu catalog API down nhưng snapshot 2 phút tuổi vẫn nằm trong budget, có thể cung cấp READ_ONLY với freshness FRESH. Nếu snapshot 2 giờ tuổi trong khi owner metadata cần cập nhật nhanh, capability phải là DEGRADED/STALE. UI cần thể hiện cả availability lẫn freshness.

## 6. Xử lý unknown outcome sau timeout

Đây là trường hợp cần semantics cẩn trọng nhất.

Giả sử IDP gửi POST create database:
1. Provider nhận request.
2. Provider tạo database.
3. Response bị mất trên network.
4. IDP timeout và không biết operation đã hoàn tất chưa.

Nếu IDP trả FAILED và cho retry bằng key mới, có thể tạo database thứ hai. Nếu trả SUCCEEDED, có thể báo sai vì provider chưa chắc đã tạo xong. Trạng thái phù hợp ban đầu là UNKNOWN hoặc VERIFYING.

### 6.1. Quy trình reconcile

1. Giữ nguyên logical request ID và idempotency key.
2. Tra provider operation ID nếu đã nhận.
3. Tìm resource bằng deterministic tag/name/correlation metadata.
4. Xác minh tenant, owner, region và desired configuration.
5. Nếu resource tồn tại và hậu điều kiện đạt, cập nhật workflow.
6. Nếu provider xác nhận không có operation/resource, retry theo budget.
7. Nếu bằng chứng mâu thuẫn hoặc không đủ, chuyển NEEDS_ATTENTION.
8. Chỉ hiển thị SUCCEEDED sau khi outcome cuối được xác minh.

### 6.2. Retry và resubmit là hai hành động khác nhau

- **Retry same operation:** tiếp tục cùng logical request với cùng idempotency key.
- **Reconcile:** kiểm tra side effect đã xảy ra hay chưa.
- **Resubmit new request:** tạo một logical operation mới, có thể tạo resource mới.
- **Cancel:** yêu cầu dừng operation, không bảo đảm side effect đã dừng tức thì.

UI phải dùng từ ngữ rõ. Nút “Thử lại” không được ngầm tạo request mới nếu backend chưa xác định request cũ.

### 6.3. Ví dụ status response cho unknown outcome

~~~json
{
  "operationId": "op-2042",
  "state": "UNKNOWN",
  "outcome": "UNVERIFIED",
  "reason": "PROVIDER_RESPONSE_TIMEOUT",
  "message": "Chưa xác minh được database đã được tạo hay chưa.",
  "lastObservedAt": "2026-12-01T10:42:00Z",
  "freshness": "STALE",
  "nextAction": {
    "type": "RECONCILE",
    "label": "Đang đối soát với nhà cung cấp",
    "userCanResubmit": false
  },
  "retry": {
    "allowed": false,
    "reason": "PREVENT_DUPLICATE_RESOURCE"
  }
}
~~~

Response này là ví dụ. API cần bảo vệ operation/resource references và không lộ account IDs, secrets hoặc provider payload.

## 7. Thiết kế status API trung thực

Status API nên trả cả state lẫn evidence metadata. Không chỉ trả một chuỗi READY.

~~~json
{
  "resourceId": "db-billing-staging",
  "operation": {
    "id": "op-2042",
    "state": "SUCCEEDED",
    "completedAt": "2026-12-01T10:39:00Z"
  },
  "observedResource": {
    "state": "READY",
    "source": "cloud-provider",
    "observedAt": "2026-12-01T10:42:00Z",
    "revision": "provider-rev-81"
  },
  "integrations": {
    "catalog": {
      "state": "PENDING",
      "lastSuccessfulSyncAt": "2026-12-01T10:39:00Z"
    },
    "secretBinding": {
      "state": "READY",
      "verifiedAt": "2026-12-01T10:41:30Z"
    }
  },
  "capability": {
    "state": "DEGRADED",
    "usable": false,
    "reason": "CATALOG_RECONCILIATION_PENDING"
  },
  "freshness": "FRESH",
  "lastEvaluatedAt": "2026-12-01T10:42:05Z"
}
~~~

Trong ví dụ, provider resource READY không có nghĩa journey đã sẵn sàng. Catalog sync đang PENDING nên capability chưa usable theo contract.

### 7.1. HTTP status của status API và status của resource

Hai thứ cần tách:
- HTTP status nói request đọc status API có thành công không.
- Payload state nói trạng thái của resource/workflow.

Nếu status API đọc được và trả payload state UNKNOWN, HTTP 200 có thể hợp lý vì truy vấn đã thành công và UNKNOWN là dữ liệu có ý nghĩa. Nếu chính status service unavailable và không thể tạo response đáng tin, trả lỗi transport/5xx phù hợp. Không trả HTTP 200 với payload giả READY để tránh lỗi frontend.

### 7.2. API fields nên có

- resourceId/operationId.
- operationState.
- observedState.
- capabilityAvailability.
- freshness.
- observedAt/lastSuccessfulSyncAt.
- reasonCode và safe message.
- source/version.
- nextAction.
- retryAllowed/retryAfter.
- owner/runbook reference nếu người dùng có quyền.
- correlation ID.

Dùng enum/versioned schema, không để client tự suy diễn từ message text.

## 8. UI status patterns: nói rõ điều gì đang xảy ra

Thông điệp tốt có ba phần:
1. **Trạng thái hiện tại:** đang chờ, suy giảm hay chưa xác minh.
2. **Ảnh hưởng:** người dùng làm được gì hoặc chưa làm được gì.
3. **Bước tiếp theo:** hệ thống đang làm gì, người dùng có cần hành động không.

| Tình huống | Thông điệp phù hợp | Tránh dùng |
|---|---|---|
| Request đã nhận, chưa chạy | “Đã tiếp nhận; đang chờ worker xử lý.” | “Đang tạo thành công” |
| Provider timeout, outcome chưa rõ | “Chưa xác minh được resource đã tạo hay chưa; hệ thống đang đối soát.” | “Tạo thất bại, hãy tạo lại” |
| Resource Ready, catalog pending | “Provider đã tạo resource; catalog chưa đồng bộ nên service chưa sẵn sàng.” | “Service Ready” |
| Dashboard query stale | “Đang hiển thị dữ liệu đến 10:40 UTC.” | “Live status” |
| Provider create operation unavailable | “Tạo resource tạm thời bị gián đoạn; các chức năng catalog vẫn hoạt động.” | “IDP đang lỗi” |
| Một region degraded | “Provisioning tại region A bị hạn chế; region B vẫn hoạt động.” | “Cloud provider unavailable” |
| Evaluator không có dữ liệu | “Chưa có đủ dữ liệu để xác định trạng thái.” | “Healthy” |
| Partial workflow | “Repository đã tạo; database cần được xử lý tiếp.” | “Failed” chung chung |

### 8.1. Nêu tác động cụ thể

“Degraded” một mình không đủ. Hãy nói:
- Chức năng nào bị ảnh hưởng?
- Chức năng nào vẫn hoạt động?
- Dữ liệu nào stale?
- Request hiện tại có đang tiếp tục không?
- Developer có nên chờ, retry hay liên hệ owner?

### 8.2. Tránh ngôn ngữ đổ lỗi

Thông điệp nên mô tả hệ thống và bước tiếp theo, không quy lỗi cho developer hoặc provider nếu chưa có evidence. Ví dụ “Không thể xác minh quyền với identity service” rõ hơn “Bạn không có quyền” khi nguyên nhân thực sự chưa biết.

## 9. Status aggregation: không lấy màu trung bình

Một service có thể có nhiều capability:
- Catalog metadata: AVAILABLE.
- Repository: READY.
- Database: READY at provider.
- Secret binding: READY.
- Catalog reconciliation: PENDING.
- Deployment: NOT_STARTED.

Không thể lấy trung bình và kết luận service READY. Cần định nghĩa dependency bắt buộc cho từng outcome.

### 9.1. Capability-specific aggregation

Ví dụ:
- “Repository created” cần Git provider evidence và repo identity.
- “Database provisioned” cần provider resource state.
- “Service usable” cần resource, network, credentials, catalog mapping và smoke test.
- “Production ready” có thể còn cần policy, deployment, SLO/dashboard và owner/on-call.

Mỗi aggregate status phải có rule rõ và version.

### 9.2. Critical vs optional dependencies

Nếu recommendation service lỗi, create-service vẫn có thể usable. Nếu policy validation hoặc secret binding lỗi, service có thể chưa sẵn sàng. Đừng để optional dependency biến toàn journey thành failed; cũng đừng bỏ qua critical dependency để báo success.

### 9.3. Status hierarchy

Một ví dụ tổng hợp:
- READY: tất cả required postconditions đã verified.
- DEGRADED: core function còn dùng được nhưng một số capability hạn chế.
- BLOCKED: cần một điều kiện hoặc action trước khi tiếp tục.
- UNKNOWN: evidence không đủ để kết luận.
- UNAVAILABLE: capability không thể sử dụng.
- FAILED: operation terminal failure đã xác minh.

Freshness vẫn là chiều riêng. Một aggregate READY nhưng stale phải được trình bày là last-known READY, current state UNKNOWN/STALE.

## 10. Read-only mode và cached snapshots

Khi service catalog API tạm thời unavailable, IDP có thể cung cấp snapshot read-only nếu:
- Snapshot có source/version/timestamp.
- Freshness nằm trong budget cho phép.
- Quyền đọc được xác minh và tenant scope không bị nới.
- Không cho sửa owner, lifecycle, policy hoặc resource binding bằng dữ liệu stale.
- UI ghi rõ snapshot mode.
- Khi backend phục hồi, reconcile và hiển thị trạng thái mới.

### 10.1. Không dùng snapshot làm authority cho action nhạy cảm

Một snapshot có thể hữu ích để tìm service hoặc đọc runbook, nhưng không nên là authority để:
- Cấp quyền mới.
- Xóa resource.
- Chuyển ownership.
- Phê duyệt production change.
- Revoke/rotate credential.
- Xác nhận policy compliance.

Những action này cần source of truth và authorization path phù hợp.

### 10.2. Cache freshness states

- FRESH: trong TTL.
- AGING: gần hết TTL.
- STALE: vượt TTL.
- EXPIRED: không còn được phép dùng cho mục đích đó.
- UNKNOWN: không xác định được timestamp/source.

Không kéo dài TTL tự động chỉ vì backend unavailable. Có thể có grace policy riêng, nhưng phải có owner, action scope và audit.

## 11. Status cho degraded integrations và provider outage

Mỗi dependency nên có status theo operation, region và capability. Ví dụ cloud provider:
- Read resource: AVAILABLE.
- Create database: DEGRADED.
- Delete database: AVAILABLE.
- Rotate key: UNKNOWN.
- Region A: UNAVAILABLE.
- Region B: AVAILABLE.

### 11.1. Dependency health không tự động là journey health

Provider status page có thể báo healthy nhưng một tenant vẫn bị quota throttling. Provider API có thể reachable nhưng operation create database lỗi. Ngược lại, provider health endpoint lỗi nhưng resource đang chạy không bị ảnh hưởng.

Dùng nhiều nguồn:
- Provider health feed.
- Synthetic operation probe.
- Real request outcomes.
- Queue age and completion.
- Resource reconciliation.
- User-facing journey SLI.

### 11.2. Degraded capability matrix

Portal nên cho developer thấy:
- Có thể tạo repository không?
- Có thể provision database không?
- Có thể deploy workload hiện tại không?
- Có thể đọc catalog/dashboard không?
- Có thể rollback không?
- Request đang chờ có tiếp tục tự động không?

Một capability matrix giúp người dùng tìm đường đi phù hợp thay vì dừng mọi công việc.

## 12. Retry, cancel và next action phải an toàn

Nút hành động là một phần của reliability contract. Một thông báo đúng nhưng nút retry sai vẫn có thể tạo outage.

### 12.1. Retry decision

| Trạng thái | Retry có an toàn? | Hành động UI |
|---|---|---|
| QUEUED | Thường không cần retry | Theo dõi trạng thái |
| RUNNING | Không tạo request mới | Tiếp tục theo dõi |
| RETRY_WAIT | Hệ thống tự retry | Hiển thị lần thử tiếp theo |
| UNKNOWN | Chưa, cho đến khi reconcile | Đối soát trước |
| FAILED terminal, không side effect | Có thể | Retry same/new operation theo contract |
| NEEDS_ATTENTION | Không tự động | Hướng dẫn owner xử lý |
| SUCCEEDED | Không | Không cho submit trùng |
| CANCELLED đã xác minh | Có thể tạo request mới nếu cần | Nêu đây là operation mới |

### 12.2. Cancel không có nghĩa side effect đã dừng

Nếu provider operation đã được gửi, cancel có thể chỉ ngăn bước tiếp theo. API nên phân biệt:
- CANCEL_REQUESTED.
- CANCELLING.
- CANCELLED_VERIFIED.
- CANNOT_CANCEL.
- UNKNOWN_OUTCOME.

Không hiển thị “Đã hủy” khi chỉ mới nhận yêu cầu hủy.

### 12.3. Retry-After và safe-to-retry

API có thể trả:
- retryAllowed.
- retryAfter.
- safeToRetrySameOperation.
- idempotencyKey reference.
- reasonCode.

Không trả raw idempotency key hoặc secret nếu có rủi ro; dùng reference/token phù hợp với security model.

## 13. Partial success và NEEDS_ATTENTION

Workflow nhiều bước thường có side effect một phần. Một nhãn FAILED chung chung không cho developer biết điều gì đã hoàn tất.

Ví dụ tạo service:
- Catalog record: CREATED.
- Git repository: CREATED.
- CI pipeline: CONFIGURED.
- Database: UNKNOWN.
- Secret binding: NOT_STARTED.
- Initial deployment: BLOCKED.

Tổng thể có thể là NEEDS_ATTENTION/DEGRADED. Hiển thị từng step, evidence, owner và action tiếp theo.

### 13.1. Partial success contract

Mỗi step nên có:
- State.
- Started/completed timestamps.
- Attempt count.
- Output reference.
- Retryability.
- Compensation action.
- Owner.
- Dependency.
- Reason code.

### 13.2. Compensation và cleanup

Không tự động xóa các step đã thành công chỉ vì step sau thất bại. Cần biết resource đã được dùng chưa, có dữ liệu hay không, ai sở hữu và compensation có an toàn không. Một số workflow nên giữ partial state để developer tiếp tục; một số workflow cần rollback toàn bộ theo contract.

### 13.3. Hiển thị trạng thái tổng hợp

Một panel có thể cho thấy:
- “Service chưa sẵn sàng.”
- “Repository đã tạo.”
- “Database chưa xác minh.”
- “Secret binding đang chờ.”
- “Hệ thống đang đối soát cloud provider.”
- “Không gửi lại yêu cầu tạo mới trong lúc đối soát.”

Đây là thông tin hữu ích hơn một nhãn đỏ “Failed”.

## 14. Status propagation và event ordering

Nhiều thành phần phát status events:
- Provider adapter.
- Workflow orchestrator.
- Worker.
- Catalog controller.
- Deployment controller.
- Observability onboarding.
- Portal status projection.

Event có thể duplicate, đến trễ hoặc sai thứ tự.

### 14.1. Event envelope

~~~json
{
  "eventId": "evt-9002",
  "subjectId": "op-2042",
  "subjectType": "provisioning-operation",
  "state": "VERIFYING",
  "stateVersion": 8,
  "reasonCode": "PROVIDER_OPERATION_COMPLETED",
  "source": "cloud-adapter",
  "eventTime": "2026-12-01T10:42:00Z",
  "observedAt": "2026-12-01T10:42:02Z",
  "correlationId": "journey-2042"
}
~~~

### 14.2. Version và dedup

- Event ID duy nhất để deduplicate.
- State version tăng đơn điệu theo subject.
- Event cũ không ghi đè version mới.
- Terminal state có transition rules.
- Event source có identity và trust boundary.
- Out-of-order event được giữ làm evidence nhưng không tự cập nhật current state nếu stale.
- Projection có thể rebuild từ event/source of truth.

### 14.3. Status projection failure

Nếu event stream hoạt động nhưng projection worker lỗi, status UI có thể stale. Hãy theo dõi projection lag và last successful apply. Không giả định message đã publish nghĩa là UI đã cập nhật.

## 15. API semantics khi status service unavailable

Có thể status service itself không truy cập được. Khi đó, UI cần phân biệt:
- Không có status record.
- Có status record nhưng evidence stale.
- Status query timeout.
- Authorization bị từ chối.
- Projection service unavailable.
- Resource không tồn tại.

### 15.1. HTTP và payload

| Tình huống | HTTP/API behavior gợi ý | Payload/UI |
|---|---|---|
| Query thành công, operation đang chạy | 200 | RUNNING + observedAt |
| Query thành công, outcome chưa xác minh | 200 | UNKNOWN + reason |
| Query thành công, snapshot stale | 200 | Last-known state + STALE |
| Request được tiếp nhận để chạy async | 202 | operationId + ACCEPTED |
| Resource không tồn tại | 404 | NOT_FOUND theo scope |
| Caller không có quyền | 403 | Access denied, không tiết lộ resource |
| Status service không thể phục vụ | 503/5xx | Status unavailable, không suy đoán |
| Rate limited | 429 | Retry guidance theo contract |

Không dùng HTTP 200 để che lỗi status service. Cũng không dùng HTTP 500 chỉ vì resource đang ở trạng thái FAILED; request đọc status có thể đã thành công.

### 15.2. No data khác với zero

Nếu không có event hoặc metric:
- Có thể không có workload expected.
- Có thể producer không phát.
- Có thể pipeline mất dữ liệu.
- Có thể query/evaluator lỗi.

Không đổi absence thành healthy. API nên trả state rõ như NOT_EXPECTED, NO_DATA, UNKNOWN hoặc UNAVAILABLE theo semantics.

## 16. Accessibility và khả năng hiểu trạng thái

Status không nên chỉ phân biệt bằng màu sắc. Người dùng có thể dùng screen reader, theme tương phản thấp hoặc không nhìn màu.

Nên:
- Dùng label text như “Đang xử lý”, “Chưa xác minh”, “Dữ liệu cũ”.
- Kết hợp icon với text, không chỉ màu.
- Giữ thông điệp ngắn và nêu next action.
- Cập nhật live status không làm mất focus.
- Dùng aria-live/status announcement có tiết chế cho thay đổi quan trọng.
- Không phát thông báo mỗi lần polling nếu state không đổi.
- Hiển thị timestamp theo timezone rõ ràng.
- Không tự động đóng alert/status message quan trọng trước khi người dùng đọc.
- Có link tới chi tiết/runbook phù hợp quyền.

### 16.1. Polling và progress

- Dùng polling interval có backoff khi backend degraded.
- Dùng server-sent events/websocket nếu phù hợp nhưng vẫn cần reconnect semantics.
- Hiển thị last updated và trạng thái kết nối.
- Không nhấp nháy liên tục giữa UNKNOWN và READY do event trễ.
- Giữ last-known state kèm stale marker khi mất kết nối.
- Khi nhận state mới hơn, cập nhật theo version.

## 17. Status aggregation cho service readiness

Một service có thể được tạo từ nhiều capability. Định nghĩa readiness theo profile và workload type.

| Profile | Required checks ví dụ | Optional checks |
|---|---|---|
| HTTP API | Catalog owner, repository, CI, deployment, health probe | Recommendation, cost report |
| Async worker | Queue identity, consumer deployment, terminal job metric | UI dashboard custom |
| Batch job | Schedule, credentials, output location, freshness check | Live request endpoint |
| Preview environment | Namespace, deployment, smoke test, TTL | Production SLO |
| Production database | Resource Ready, network, secret, backup policy, owner | Search suggestion |

Một service status có thể tổng hợp:
- Provisioned.
- Configured.
- Deployable.
- Serving.
- Observable.
- Operationally ready.

Không gộp các giai đoạn này thành một chữ “Ready” nếu developer cần biết điều kiện nào còn thiếu.

### 17.1. Required checks có version

Nếu profile thay đổi, readiness rule cần version hóa. Service cũ không nên bị chuyển từ READY sang NOT_READY chỉ vì policy mới được thêm mà chưa có migration plan. Có thể có states:
- READY under profile v2.
- NEEDS_UPGRADE_TO_PROFILE_V3.
- DEGRADED due to deprecated dependency.

## 18. Observability cho status correctness

Không chỉ đo API availability; cần đo tính đúng và độ mới của trạng thái.

Các metrics có thể gồm:
- status projection lag.
- age of last successful provider observation.
- count of UNKNOWN outcomes.
- duration spent in each state.
- transitions rejected due to stale version.
- duplicate/out-of-order events.
- count of NEEDS_ATTENTION.
- reconciliation success/failure.
- stale status shown to users.
- false-success/false-failure findings from incident reviews.
- status API availability and latency.

### 18.1. SLI cho status service

Ví dụ:
- Tỷ lệ status queries trả đúng schema và scope.
- Tỷ lệ status records fresh trong freshness budget.
- p95 time từ source event tới UI projection.
- Tỷ lệ workflow terminal outcomes có evidence đầy đủ.
- Tỷ lệ unknown outcomes được reconcile trong deadline.
- Tỷ lệ retry action được xác định safe trước khi UI enable.

Một status API có uptime 99,99% nhưng stale data nhiều giờ vẫn không đáp ứng mục tiêu trải nghiệm.

### 18.2. Đo false certainty

Sau incident, phân tích:
- Có status nào báo success trước khi postcondition đạt?
- Có status nào báo failed trong khi side effect đã xảy ra?
- Có trạng thái stale nào không có marker?
- Có người dùng retry gây duplicate không?
- Có action nào được enable dựa trên snapshot cũ?
- Có alert nào báo healthy khi evaluator mất dữ liệu?

Dùng những finding này để cải thiện contract và test, không chỉ chỉnh màu dashboard.

## 19. Alerting và escalation cho UNKNOWN/DEGRADED

Không phải mọi UNKNOWN đều cần page. Phân loại theo criticality, duration và impact.

| Condition | Hành động gợi ý |
|---|---|
| UNKNOWN ngắn sau provider timeout | Tự reconcile, hiển thị thông báo và giữ retry disabled |
| UNKNOWN kéo dài quá deadline | Alert workflow owner, chuyển NEEDS_ATTENTION nếu phù hợp |
| Stale catalog projection | Alert catalog owner nếu vượt freshness budget |
| Status evaluator unavailable | Alert observability/status platform owner |
| DEGRADED provider operation ảnh hưởng nhiều tenant | Incident theo provider failure domain |
| Runtime health UNKNOWN trong production | Dùng independent probes và route tới service on-call |
| Certificate/credential state UNKNOWN gần expiry | Escalate identity/security owner |
| Partial resource state không thể cleanup | Ticket/incident theo cost/security impact |

### 19.1. Alert phải nói rõ evidence gap

Một alert tốt nêu:
- Subject/workflow/service ID.
- Last verified state và timestamp.
- Source nào không phản hồi.
- Freshness budget đã vượt bao lâu.
- Side effect nào có thể đã xảy ra.
- Retry/cancel có an toàn không.
- Owner và runbook.

## 20. Runbook xử lý status UNKNOWN sau provider timeout

1. Giữ nguyên operation ID và idempotency key.
2. Ngăn UI/API tạo request mới cho cùng logical operation.
3. Xác định provider, region, account và operation ID.
4. Query provider operation status bằng read path an toàn.
5. Tìm resource theo correlation tag/deterministic identifier.
6. Kiểm tra tenant, owner và desired configuration.
7. So sánh provider state với workflow/catalog state.
8. Nếu resource tồn tại và đủ hậu điều kiện, reconcile sang SUCCEEDED.
9. Nếu provider xác nhận không có side effect, retry theo budget.
10. Nếu evidence mâu thuẫn, chuyển NEEDS_ATTENTION và chỉ định owner.
11. Cập nhật status projection với version mới.
12. Xác minh UI không còn cho resubmit nguy hiểm.
13. Ghi audit/evidence và nguyên nhân timeout.

Không xóa UNKNOWN chỉ để đóng ticket. Phải giữ history và evidence để có thể giải thích vì sao kết luận cuối được đưa ra.

## 21. Runbook cho stale status và degraded mode

1. Xác định nguồn status và last successful observation.
2. Kiểm tra event/queue lag và projection worker.
3. Kiểm tra provider API/query path.
4. Xác định freshness budget và capability bị ảnh hưởng.
5. Chuyển status sang AGING/STALE/UNKNOWN phù hợp.
6. Tắt action phụ thuộc dữ liệu stale nếu không an toàn.
7. Giữ read-only snapshot nếu quyền và TTL cho phép.
8. Thông báo chức năng nào vẫn dùng được.
9. Khôi phục source/projection và reconcile.
10. Cập nhật status theo version và observedAt mới.
11. Xác minh user-facing message và action buttons.
12. Đóng degraded mode sau verification window.

## 22. Kiểm thử status semantics và user actions

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Accepted vs completed | API trả 202, worker chưa chạy | ACCEPTED/QUEUED, không báo Success |
| Provider timeout after create | Side effect có thể đã xảy ra | UNKNOWN, retry disabled, reconcile |
| Provider confirmed absent | Không có resource/operation | Retry same operation theo contract |
| Provider resource ready | Provider xác nhận Ready | Chưa báo journey usable nếu binding còn thiếu |
| Catalog lag | Resource Ready, projection pending | DEGRADED/partial, timestamp rõ |
| Secret binding pending | Provider Ready, secret chưa bind | Service chưa usable |
| Stale snapshot | Cache vượt TTL | STALE, read-only theo policy |
| Status API outage | Không đọc được state | Status unavailable, không hiển thị green |
| No events | Evaluator không có dữ liệu | UNKNOWN/NO DATA, không 100% |
| Out-of-order event | Version 7 tới sau version 8 | Không ghi đè state mới |
| Duplicate event | Cùng event ID gửi hai lần | Deduplicate |
| Cancel while provider running | Cancel request đến giữa operation | CANCELLING/UNKNOWN đến khi xác minh |
| Cancel confirmed | Provider xác nhận dừng | CANCELLED_VERIFIED |
| Partial workflow | Repo tạo, DB lỗi | NEEDS_ATTENTION với step states |
| Optional dependency outage | Recommendation lỗi | Core journey vẫn AVAILABLE |
| Critical dependency outage | Policy/secret binding lỗi | Capability DEGRADED/BLOCKED |
| Region-specific outage | Một region lỗi | Chỉ cohort/region đó degraded |
| Freshness boundary | Dữ liệu vừa vượt TTL | AGING/STALE theo rule |
| Recovery after outage | Provider phục hồi | Reconcile rồi cập nhật version |
| Retry button | Outcome UNKNOWN | Không cho resubmit mới |
| Safe retry | FAILED trước side effect | Nút retry có semantics rõ |
| Screen reader status | Status chuyển RUNNING sang UNKNOWN | Announcement ngắn, không spam |
| Polling disconnect | Portal mất kết nối | Last-known state + stale marker |
| Aggregate readiness | Một required check chưa xong | Không báo READY |
| Status history | State transition đổi nhiều lần | Timeline giữ actor, reason, timestamp |

### 22.1. Contract tests

- Test mọi state transition hợp lệ/không hợp lệ.
- Test schema version và enum compatibility.
- Test reason code mapping.
- Test freshness/TTL boundary.
- Test status API HTTP behavior vs payload state.
- Test safe retry/cancel rules.
- Test projection lag và event ordering.
- Test authorization scope trên stale snapshots.
- Test aggregation theo workload profile.
- Test status message có timestamp, impact và next action.

### 22.2. End-to-end fault injection

Trong staging:
- Drop provider response sau khi provider đã tạo resource.
- Delay catalog event.
- Dừng status projection consumer.
- Làm status API unavailable.
- Gửi duplicate/out-of-order events.
- Làm cache quá TTL.
- Ngắt identity provider trong lúc token còn hiệu lực.
- Làm secret binding partial.
- Dừng worker giữa hai side effects.
- Phục hồi dependency và kiểm tra reconciliation.

Không inject fault production nếu chưa có scope, approval, abort condition và blast-radius control.

## 23. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng một enum cho operation, availability và freshness | Semantics mơ hồ | Tách các chiều trạng thái |
| Timeout được hiển thị là Failed | Retry có thể tạo duplicate | UNKNOWN + reconciliation |
| API 202 được coi là Success | Developer dùng resource chưa sẵn sàng | ACCEPTED vs terminal outcome |
| Provider Ready được coi là service Ready | Secret/catalog/network có thể chưa xong | Required postconditions |
| Cache cũ hiển thị xanh | False confidence | Timestamp, TTL và stale marker |
| UNKNOWN bị coi là lỗi terminal | Xóa/submit lại sai | Reconcile trước action |
| Pending vô hạn | User không biết next step | Deadline, escalation, terminal state |
| Cancel request được coi là cancel hoàn tất | Side effect vẫn chạy | CANCELLING/CANCELLED_VERIFIED |
| HTTP 200 bị dùng để che status service outage | Client tin status payload | Tách transport và resource state |
| Không version event/state | Event cũ ghi đè mới | Monotonic version và dedup |
| Aggregate theo màu trung bình | Required dependency lỗi vẫn báo green | Capability-specific readiness |
| Fallback snapshot dùng cho authorization | Quyền stale/mở rộng tenant | Read-only scope và fail-safe |
| Không có next action | Developer tự retry thủ công | Safe action contract |
| Status chỉ dùng màu | Khó tiếp cận | Text label và timestamp |
| Polling spam | UI và backend quá tải | Backoff, event update, no-change suppression |
| No data được coi là zero error | SLO xanh giả | UNKNOWN/no-data semantics |
| Provider status page là nguồn duy nhất | Bỏ sót lỗi theo tenant/region | Synthetic và real outcome evidence |
| Không giữ history | Không giải thích được quyết định | Audit timeline và evidence |

## 24. Checklist thiết kế status trung thực

Trước khi phát hành status API hoặc UI cho một capability, hãy xác nhận:

1. **Subject:** status nói về operation, resource, service hay capability?
2. **State dimensions:** operation, availability, freshness và verification có tách riêng?
3. **Evidence:** source, observedAt, version, reason và correlation có đầy đủ?
4. **Authority:** nguồn nào quyết định resource state, journey outcome và owner metadata?
5. **Freshness:** TTL/budget theo data class và action?
6. **Unknown:** timeout/partition/missing event được biểu diễn thế nào?
7. **Partial:** mỗi workflow step có state, owner và next action?
8. **Transitions:** version, dedup, ordering và terminal rules?
9. **API:** HTTP transport status tách payload resource state?
10. **Retry:** safe-to-retry, same idempotency key và retry-after?
11. **Cancel:** request cancel khác confirmed cancellation?
12. **Aggregation:** required vs optional dependencies và readiness profile?
13. **Degraded mode:** read-only snapshot có scope, TTL và stale marker?
14. **Security:** stale data không cấp quyền hoặc bypass policy?
15. **UX:** thông điệp nêu state, impact, timestamp và next action?
16. **Accessibility:** label text, screen reader và update behavior?
17. **Observability:** projection lag, UNKNOWN duration, false certainty và freshness?
18. **Alerting:** duration/impact threshold, owner và runbook?
19. **Testing:** timeout-after-side-effect, stale cache, duplicate/out-of-order và recovery?
20. **Governance:** state contract có owner, version và migration policy?

### Bài tập thực hành: thiết kế status model cho provisioning workflow

IDP cung cấp workflow tạo service gồm:
- Tạo service catalog record.
- Tạo Git repository.
- Provision PostgreSQL.
- Bind secret.
- Deploy initial workload.
- Chạy smoke test và bật dashboard.

Trong một incident, Git repository đã tạo, cloud provider có thể đã tạo database nhưng response timeout, secret binding chưa chạy và status projection bị chậm 3 phút. Portal vẫn hiển thị “Creating…” và nút Create another vẫn hoạt động. Developer cần biết có nên gửi lại request hay không.

Hãy thiết kế:

**A — State model:** tách operation state, resource state, capability availability, freshness và verification; định nghĩa ACCEPTED, QUEUED, RUNNING, VERIFYING, UNKNOWN, NEEDS_ATTENTION, SUCCEEDED và FAILED.

**B — Evidence contract:** xác định authoritative source, event/observed/ingest timestamps, provider operation ID, state version, correlation ID và freshness budget.

**C — API contract:** thiết kế response cho provider timeout after create, catalog lag, status API outage và partial success; phân biệt HTTP transport status với payload state.

**D — UX copy:** viết thông điệp cho từng trạng thái, nêu impact, next action và việc retry/resubmit có an toàn không.

**E — Action semantics:** quy định retry same operation, reconcile, resubmit new request, cancel request và cancellation confirmed.

**F — Aggregation:** định nghĩa khi nào repository-created, database-provisioned, service-usable và production-ready; phân biệt required/optional checks.

**G — Degraded mode:** thiết kế read-only snapshot, stale marker, tenant scope và hành vi khi identity/policy/catalog unavailable.

**H — Observability:** chọn metrics cho unknown duration, projection lag, freshness, duplicate/out-of-order event, false success và reconciliation.

**I — Validation:** lập ít nhất mười lăm test cho timeout-after-side-effect, stale cache, 202, duplicate, out-of-order, cancel, partial workflow, no-data, provider outage, status API outage, safe retry, accessibility và recovery.

Đầu ra cần có state machine, status schema, API examples, UI message matrix, evidence/freshness policy, action rules, alert/runbook và test matrix. Đánh giá thành công khi developer luôn biết **điều gì đã được xác minh, điều gì chưa biết, chức năng nào đang suy giảm và hành động tiếp theo có an toàn hay không**.

**Trạng thái trung thực là một phần của reliability contract.** Khi IDP tách operation state khỏi availability và freshness, gắn mọi kết luận với evidence, biểu diễn UNKNOWN/DEGRADED rõ ràng, reconcile trước khi retry và chỉ báo READY sau khi hậu điều kiện được xác minh, developer có thể ra quyết định an toàn ngay cả khi một phần nền tảng hoặc nhà cung cấp đang gặp sự cố.

