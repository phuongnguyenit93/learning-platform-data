# Lưu quyết định chuyển lưu lượng và kết quả phân tích cùng lần phát hành

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, các chiến lược Recreate, Rolling Update, Blue-Green và Canary đều tạo ra những quyết định vận hành quan trọng: khi nào bắt đầu chuyển traffic, chuyển bao nhiêu, dựa trên tín hiệu nào để tiếp tục, khi nào phải giữ nguyên hoặc rollback. Nếu chỉ lưu trạng thái cuối như “deployment thành công”, nhóm sẽ không biết phiên bản nào đã nhận traffic tại từng thời điểm, dữ liệu phân tích nào được dùng, ai đã phê duyệt và vì sao quyết định được đưa ra.

Vì vậy, mỗi lần phát hành cần có một **release record** liên kết artifact, commit, cấu hình, timeline chuyển traffic, kết quả phân tích và quyết định của con người hoặc automation. Bản ghi phải cho phép người khác tái dựng diễn biến: phiên bản nào chạy ở đâu, traffic được chia như thế nào, metric trong cửa sổ nào đã được đọc, quality gate đạt hay không, dữ liệu có đủ mới/đủ mẫu không và hành động tiếp theo là gì.

Bài học này trình bày cách thiết kế release record có thể truy vết và kiểm toán, lưu quyết định theo từng checkpoint, tích hợp CI/CD với GitOps, liên kết telemetry với artifact và rollout, ghi nhận phê duyệt/ngoại lệ, bảo toàn lịch sử khi rollback hoặc roll-forward và xây dựng ví dụ thực hành cho Canary.

## 1. Vì sao phải lưu quyết định cùng lần phát hành?

Một release không phải chỉ là một lần chạy pipeline. Nó là chuỗi thay đổi có thời gian và trạng thái:

1. Artifact được build từ một commit và bộ dependency cụ thể.
2. Manifest/config được cập nhật và GitOps controller áp dụng vào cluster.
3. Workload mới khởi động, health check và readiness được xác minh.
4. Traffic được chuyển theo một hoặc nhiều bước.
5. Metrics, logs, traces và chỉ số nghiệp vụ được phân tích trong các cửa sổ xác định.
6. Hệ thống quyết định tiếp tục, giữ nguyên, dừng, rollback hoặc roll-forward.
7. Release được hoàn tất hoặc incident được mở để xử lý.

Nếu chỉ giữ trạng thái Git cuối cùng, ta có thể biết desired state hiện tại nhưng không biết các bước traffic shift đã diễn ra trước đó. Nếu chỉ giữ dashboard, ta có thể thấy metric nhưng không biết dashboard đang so sánh artifact digest nào hoặc traffic weight lúc đó là bao nhiêu.

Release record kết nối các nguồn này thành một lịch sử có thể truy vấn. Nó phục vụ:

- **Debugging:** xác định lỗi bắt đầu sau thay đổi nào và tại checkpoint traffic nào.
- **Audit:** biết ai phê duyệt, ai/automation nào thực hiện và bằng chứng nào được dùng.
- **Reproducibility:** tái tạo cấu hình, rule và cửa sổ phân tích đã tạo ra quyết định.
- **Incident response:** xác định chính xác artifact, region, cohort và traffic cần giữ hoặc rollback.
- **Learning:** so sánh quyết định dự kiến với kết quả thực tế để cải thiện guardrail và quy trình phát hành.

## 2. Định danh duy nhất cho một lần phát hành

Mỗi lần phát hành cần một `release_id` duy nhất, không chỉ dùng version hiển thị như `v2.4.1`. Một version có thể được build nhiều lần với dependency, config hoặc artifact khác nhau; vì vậy cần liên kết các định danh bất biến.

Các trường cốt lõi:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `release_id` | ID duy nhất cho lần phát hành | `rel-checkout-20261130-0042` |
| `service` | Service được phát hành | `checkout-api` |
| `source_commit` | Commit nguồn đã build | Git SHA đầy đủ |
| `artifact_digest` | Digest bất biến của image/package | `sha256:...` |
| `version` | Version hiển thị cho người vận hành | `2.4.1` |
| `build_id` | ID pipeline build | `build-78123` |
| `config_revision` | Commit hoặc revision của manifest/config | Git SHA hoặc tag bất biến |
| `environment` | Môi trường | `production` |
| `cluster` / `region` | Nơi triển khai | `prod-region-a` |
| `rollout_id` | ID của controller/rollout cụ thể | `rollout-5518` |
| `started_at` / `completed_at` | Thời điểm bắt đầu/kết thúc | RFC 3339 UTC |
| `initiated_by` | Người hoặc automation khởi tạo | User/service identity |

Không dùng image tag có thể bị ghi đè làm bằng chứng duy nhất. Record nên giữ digest thực tế được Pod chạy, commit cấu hình được GitOps controller reconcile và trạng thái observed tại cluster.

### 2.1. Phân biệt release, rollout và decision

- **Release:** đơn vị phát hành logic, gắn artifact và mục tiêu thay đổi.
- **Rollout:** một lần triển khai release vào environment/cluster/region/cohort cụ thể.
- **Decision:** một quyết định tại checkpoint cụ thể, ví dụ Promote 5% → 20%, Hold hoặc Abort.

Một release có thể có nhiều rollout ở nhiều region; mỗi rollout có nhiều decision. Không gộp chúng thành một trường `status` duy nhất vì như vậy sẽ mất lịch sử từng bước.

## 3. Lưu timeline chuyển traffic

Traffic shift phải được ghi thành các sự kiện theo thời gian. Mỗi sự kiện cần nêu trạng thái trước và sau, phạm vi áp dụng, nguồn thay đổi và kết quả xác minh.

Ví dụ timeline Canary:

| Thời điểm UTC | Stable | Canary | Phạm vi | Hành động |
|---|---:|---:|---|---|
| 09:00 | 100% | 0% | Region A | Baseline trước phát hành |
| 09:10 | 95% | 5% | Region A | Bắt đầu canary |
| 09:25 | 80% | 20% | Region A | Promote sau khi gate đạt |
| 09:45 | 50% | 50% | Region A | Mở rộng checkpoint tiếp theo |
| 10:05 | 0% | 100% | Region A | Hoàn tất chuyển traffic |

Đây là ví dụ minh họa; traffic share thực tế có thể không chia đều chính xác do thuật toán load balancing, sticky session, retry hoặc routing theo cohort. Record cần phân biệt **desired weight** (giá trị được cấu hình) với **observed traffic share** (tỷ lệ request thực tế đo được).

Mỗi traffic event nên lưu:

- `decision_id`, `release_id`, `rollout_id`.
- Timestamp yêu cầu thay đổi và timestamp controller xác nhận áp dụng.
- `from_weight`, `to_weight`, stable/canary version và artifact digest.
- Environment, cluster, region, route, tenant/cohort nếu có.
- Desired weight và observed request count/share trong cửa sổ đo.
- Actor thực hiện: pipeline, rollout controller hoặc người vận hành.
- Git commit/config revision liên quan đến thay đổi routing.
- Kết quả health/readiness và trạng thái reconcile.

Với Rolling Update, traffic không nhất thiết có weight rõ ràng. Khi đó lưu replica desired/available, số Pod theo revision, `maxSurge`, `maxUnavailable`, thời điểm Pod Ready và số request theo version. Với Recreate, ghi thời điểm ngừng phiên bản cũ, thời gian không có endpoint sẵn sàng và thời điểm phiên bản mới bắt đầu nhận traffic. Với Blue-Green, lưu trạng thái route trước/sau và môi trường active tại mỗi checkpoint.

### 3.1. Không nhầm cấu hình weight với traffic thực tế

Ví dụ cấu hình canary 10% không có nghĩa đúng 10% request đã đến canary. Sticky session, connection pooling, retry, số lượng connection và traffic thấp có thể làm phân phối quan sát khác mong muốn.

Nên ghi cả hai:

- `desired_weight_percent`: giá trị controller được yêu cầu.
- `observed_request_count` và `observed_share_percent`: số request/tỷ lệ thực tế trong cửa sổ đo.

Nếu chênh lệch lớn, quyết định tiếp theo phải xem xét routing propagation, session affinity, retry hoặc traffic mix trước khi tăng weight.

## 4. Lưu kết quả phân tích có thể tái dựng

Một kết quả như “error rate thấp hơn baseline” chưa đủ để làm evidence. Cần lưu cách tính, dữ liệu đầu vào và giới hạn của phép phân tích.

Các trường cần có:

| Trường | Nội dung |
|---|---|
| `analysis_id` | ID duy nhất của lần phân tích |
| `analysis_version` | Phiên bản query, rule hoặc analysis code |
| `metric_definition` | Định nghĩa numerator, denominator, aggregation và unit |
| `baseline` | Nhóm stable/control, version và phạm vi |
| `candidate` | Nhóm canary/treatment, version và phạm vi |
| `window_start` / `window_end` | Cửa sổ event-time được phân tích |
| `queried_at` | Thời điểm query chạy |
| `freshness` | Ingestion lag, watermark hoặc data completeness |
| `sample_count` | Số mẫu của từng nhóm và từng metric |
| `result` | Point estimate, percentile, delta hoặc confidence interval |
| `quality_status` | PASS, FAIL, INSUFFICIENT_DATA hoặc PROVISIONAL |
| `source_refs` | Dashboard/query/run ID hoặc snapshot tham chiếu |

### 4.1. Lưu cả định nghĩa metric

Hai dashboard cùng hiển thị `error_rate` vẫn có thể tính khác nhau. Một dashboard tính 5xx trên tổng request; dashboard khác tính mọi response ngoài 2xx/3xx; một dashboard loại health check, dashboard khác không. Record cần tham chiếu metric definition hoặc query version để kết quả có thể được hiểu lại.

Đối với latency, ghi rõ đơn vị, route grouping, percentile/histogram source và cách gộp. Không lấy trung bình p99 của từng Pod để tạo p99 toàn service; với histogram có thể merge bucket rồi tính percentile trên phân phối tổng hợp.

### 4.2. Lưu freshness và sample adequacy

Nếu telemetry đến chậm, thiếu label hoặc sample quá nhỏ, kết quả phải ghi trạng thái tương ứng. Không biến `INSUFFICIENT_DATA` thành `PASS` chỉ vì pipeline cần quyết định.

Ví dụ record phân tích:

- Canary: 350 request, 7 lỗi.
- Stable: 8.000 request, 32 lỗi.
- Canary error rate: 2%; stable error rate: 0,4%.
- Canary ingestion lag p95: 4 phút; stable: 20 giây.
- 12% record canary thiếu `service.version`.
- Quality status: `PROVISIONAL` hoặc `INSUFFICIENT_DATA` theo policy.

Quyết định phù hợp có thể là Hold ở mức traffic hiện tại, điều tra collector và chờ dữ liệu hoàn chỉnh. Record cần lưu cả số liệu lẫn lý do chưa đủ độ tin cậy.

## 5. Lưu decision record tại từng checkpoint

Mỗi lần Promote, Hold, Pause, Abort, Rollback hoặc Roll-forward phải có decision record riêng. Một record nên trả lời:

1. **What:** quyết định gì đã được đưa ra?
2. **When:** quyết định có hiệu lực lúc nào và dựa trên cửa sổ dữ liệu nào?
3. **Who:** người hoặc automation nào đề xuất, phê duyệt và thực thi?
4. **Why:** lý do và rule/threshold nào dẫn đến quyết định?
5. **Evidence:** analysis ID, dashboard, trace, test report hoặc incident nào hỗ trợ?
6. **Scope:** service, artifact, environment, region, cohort và traffic weight nào bị ảnh hưởng?
7. **Next action:** checkpoint tiếp theo, owner và điều kiện tiếp tục/dừng là gì?

Chuẩn hóa tập giá trị quyết định để pipeline và dashboard không phải suy diễn từ câu mô tả tự do:

| Giá trị | Ý nghĩa |
|---|---|
| `PROMOTE` | Cho phép chuyển sang traffic step tiếp theo |
| `HOLD` | Giữ nguyên traffic hiện tại và chờ thêm dữ liệu/đánh giá |
| `PAUSE` | Tạm dừng rollout hoặc controller để điều tra |
| `ABORT` | Hủy rollout hiện tại và bắt đầu quy trình phục hồi |
| `ROLLBACK` | Chuyển về release/artifact trước khi đã xác minh tương thích |
| `ROLL_FORWARD` | Phát hành sửa lỗi hoặc thay đổi tiến về phía trước |
| `COMPLETE` | Hoàn tất rollout sau khi các điều kiện cuối cùng đạt |

Mỗi decision record phải có `actor`, `reason`, `evidence_refs`, `scope`, `occurred_at` và `recorded_at`; các quyết định cần phê duyệt phải thêm `approval_ref` và vai trò approver. Nếu automation quyết định, lưu policy/rule version và input đã đánh giá để có thể tái dựng kết quả.

Ví dụ:

| Decision | Lý do | Điều kiện tiếp theo |
|---|---|---|
| Promote 0% → 5% | Startup/readiness đạt; smoke test pass | Quan sát error rate, latency và data freshness 10 phút |
| Hold tại 5% | Canary telemetry đến chậm, sample chưa đủ | Chờ collector bắt kịp; không tăng traffic |
| Promote 5% → 20% | Freshness và sample đạt; guardrail ổn định | Kiểm tra theo region và route |
| Abort | Payment error vượt hard threshold | Chuyển traffic theo runbook, mở incident và đối soát giao dịch |

### 5.1. Decision tự động và decision có người phê duyệt

Nếu pipeline tự động promote theo policy, record vẫn phải ghi tên policy/rule version, input và output. Nếu người vận hành override hoặc phê duyệt ngoại lệ, lưu danh tính, vai trò, lý do, thời hạn và phạm vi được phép.

Không chỉ lưu “approved=true”. Cần lưu actor, timestamp, approval reference và nội dung quyết định. Nếu approver khác requester, ghi rõ separation of duties theo policy.

### 5.2. Lưu kết quả gate gốc và exception riêng

Nếu gate Fail hoặc Insufficient Data nhưng có exception, giữ nguyên kết quả gốc. Exception là một quyết định riêng gắn với release/rollout và có TTL, scope, evidence, approver cùng compensating controls. Không ghi đè kết quả Fail thành Pass vì sẽ làm mất sự thật của lần phân tích.

## 6. Release record trong GitOps

GitOps dùng Git làm nguồn khai báo desired state. Tuy nhiên, Git commit không tự mô tả đầy đủ trạng thái runtime đã quan sát hoặc quyết định traffic được thực hiện ngoài repository.

Nên liên kết ba lớp:

- **Desired state:** commit/manifest/config revision yêu cầu cluster chạy phiên bản và routing nào.
- **Observed state:** trạng thái workload, Pod revision, image digest, health, endpoint và traffic thực tế.
- **Decision history:** lý do và bằng chứng cho từng bước chuyển, hold, abort hoặc rollback.

Một Git commit có thể yêu cầu Canary 10%, nhưng controller chưa reconcile hoặc load balancer chưa áp dụng. Release record cần lưu cả commit desired và timestamp observed để phân biệt yêu cầu với kết quả thực tế.

### 6.1. GitOps commit và release record không thay thế nhau

Git lưu thay đổi khai báo có review; release record lưu diễn biến và quyết định của một lần phát hành. Không nên commit mọi metric snapshot hoặc log vào repository vì làm phình Git và trộn dữ liệu runtime với cấu hình.

Thay vào đó, commit manifest/config và ghi tham chiếu từ release record đến commit. Telemetry và analysis snapshot lưu ở hệ thống quan sát hoặc artifact store phù hợp; record lưu URI/ID, checksum và metadata cần để truy xuất.

### 6.2. Tránh drift và thay đổi ngoài GitOps

Nếu operator chỉnh traffic trực tiếp ở dashboard load balancer nhưng không cập nhật Git, GitOps controller có thể reconcile ngược lại. Release record cần ghi rõ:

- Ai/automation nào thay đổi.
- Thay đổi đi qua Git commit hay thao tác runtime.
- Controller nào áp dụng và observed state là gì.
- Có drift hay không và cách đồng bộ lại desired state.

Các thay đổi khẩn cấp ngoài Git cần được ghi nhận và đưa về trạng thái khai báo được review sau khi incident ổn định.

## 7. Mô hình dữ liệu release record

Có thể lưu một release manifest cùng các event append-only. Manifest mô tả định danh và phạm vi; event log ghi các sự kiện theo thời gian. Tách hai loại giúp không phải sửa lại lịch sử khi trạng thái release thay đổi.

### 7.1. Release manifest minh họa

```yaml
apiVersion: delivery.example.io/v1
kind: ReleaseRecord
metadata:
  releaseId: rel-checkout-20261130-0042
  service: checkout-api
  environment: production
spec:
  source:
    repository: platform/checkout-api
    commit: 8f31c2a9d4e5f678901234567890123456789abc
    buildId: build-78123
  artifact:
    image: registry.example.com/checkout-api
    digest: sha256:0123456789abcdef0123456789abcdef
    version: 2.4.1
  configuration:
    gitRevision: 4a8d1f0c
    manifestPath: deploy/production/checkout-api
  rollout:
    strategy: CANARY
    regions:
      - region-a
    trafficPlan:
      - 5
      - 20
      - 50
      - 100
  analysisPolicy:
    version: checkout-canary-v3
    minimumRequestsPerGroup: 1000
    maxErrorRateDeltaPercent: 0.5
    maxP95LatencyRegressionPercent: 10
status:
  phase: ANALYZING
  currentStep: 5
  desiredTrafficPercent: 5
  observedTrafficPercent: 4.7
```

Đây là cấu trúc minh họa; tên API và schema phải được điều chỉnh theo hệ thống. Không đưa password, token, private key hoặc secret value vào release record. Chỉ lưu secret reference/version ID nếu cần truy vết.

### 7.2. Decision event minh họa

```json
{
  "event_id": "evt-20261130-0091",
  "event_type": "TRAFFIC_PROMOTION_DECIDED",
  "release_id": "rel-checkout-20261130-0042",
  "rollout_id": "rollout-region-a-5518",
  "decision_id": "dec-003",
  "occurred_at": "2026-11-30T09:25:00Z",
  "recorded_at": "2026-11-30T09:25:02Z",
  "actor": {
    "type": "automation",
    "id": "delivery-controller"
  },
  "scope": {
    "environment": "production",
    "region": "region-a",
    "stable_digest": "sha256:stable...",
    "candidate_digest": "sha256:candidate..."
  },
  "traffic": {
    "from_percent": 5,
    "to_percent": 20,
    "observed_percent_before": 4.7
  },
  "analysis": {
    "analysis_id": "analysis-20261130-102",
    "policy_version": "checkout-canary-v3",
    "window_start": "2026-11-30T09:10:00Z",
    "window_end": "2026-11-30T09:25:00Z",
    "quality_status": "PASS",
    "sample_count_candidate": 4200,
    "sample_count_stable": 79600,
    "evidence_ref": "observability://analysis/analysis-20261130-102"
  },
  "decision": {
    "result": "PROMOTE",
    "reason": "All required guardrails passed with sufficient fresh data",
    "next_checkpoint": "50_percent"
  }
}
```

Ví dụ cho thấy thời điểm event xảy ra (`occurred_at`) khác thời điểm record được ghi (`recorded_at`). Phân biệt hai mốc giúp phát hiện pipeline ghi event muộn hoặc event đến sai thứ tự.

### 7.3. Append-only event history

Không sửa event Promote cũ thành Abort khi quyết định thay đổi. Ghi event mới tham chiếu event trước, ví dụ `ROLLBACK_REQUESTED`, `TRAFFIC_SHIFTED_TO_ZERO`, `ROLLBACK_VERIFIED`. Nếu event trước ghi sai, tạo correction event với lý do và actor; giữ bản gốc để audit.

## 8. Tích hợp CI/CD và GitOps

Một pipeline có thể tạo release record ở các giai đoạn sau:

1. **Build:** ghi commit, build ID, dependency lock, artifact digest và provenance.
2. **Pre-deploy checks:** ghi test, security scan, schema compatibility và approval.
3. **GitOps change:** ghi config commit, manifest revision và pull request/change reference.
4. **Reconcile:** ghi controller, cluster, observed image digest, Pod revision và health.
5. **Traffic step:** ghi desired weight, observed share và timestamp.
6. **Analysis:** ghi query/rule version, event-time window, freshness, labels, sample count và kết quả.
7. **Decision:** ghi Promote/Hold/Pause/Abort cùng actor, reason, evidence và next checkpoint.
8. **Completion:** ghi trạng thái cuối, thời điểm, artifact active và mọi action còn mở.

### 8.1. Ví dụ luồng pipeline

```mermaid
flowchart TD
    A[Build artifact] --> B[Create release record]
    B --> C[Run tests and security gates]
    C --> D[Commit desired state to Git]
    D --> E[GitOps reconcile]
    E --> F[Verify observed state and health]
    F --> G[Apply traffic checkpoint]
    G --> H[Collect metrics/logs/traces]
    H --> I[Run versioned analysis]
    I --> J{Decision}
    J -->|Promote| K[Record decision and next traffic step]
    K --> G
    J -->|Hold| L[Record reason and wait/re-analyze]
    J -->|Abort| M[Record abort and execute rollback/runbook]
    M --> N[Verify and close release]
    L --> H
```

### 8.2. Idempotency và retry của pipeline

Pipeline job có thể retry sau timeout hoặc worker restart. Nếu mỗi retry tạo release record mới, lịch sử sẽ bị phân mảnh. Dùng idempotency key dựa trên release ID, rollout ID và step ID; event có ID duy nhất để chống ghi trùng.

Một lần phân tích chạy lại có thể tạo analysis run mới nếu query/window/input thay đổi. Không ghi đè kết quả cũ; liên kết analysis mới với decision mới hoặc correction event. Nếu chỉ retry cùng input, có thể trả lại cùng run/result theo semantics của hệ thống.

## 9. Lưu lịch sử cho từng chiến lược triển khai

### 9.1. Recreate

Với Recreate, lưu:

- Thời điểm dừng workload cũ và số replica/endpoint còn phục vụ.
- Khoảng thời gian không có endpoint Ready.
- Artifact/config của phiên bản mới và thời điểm startup/readiness đạt.
- Health check, smoke test và error/latency sau khi mở traffic.
- Quyết định tiếp tục hay phục hồi phiên bản cũ.

Đặc biệt ghi downtime quan sát được thay vì chỉ ghi downtime dự kiến. Nếu request bị gián đoạn, liên kết incident/request metric và trạng thái xử lý lại.

### 9.2. Rolling Update

Lưu từng batch hoặc revision:

- Desired/available replicas, số Pod cũ/mới và image digest thực tế.
- `maxSurge`, `maxUnavailable`, readiness transition và Pod termination.
- Request share theo version, không chỉ replica count.
- Mixed-version compatibility, lỗi session/message/schema nếu có.
- Checkpoint Go/Hold/Abort của từng batch.

Một Pod mới Ready không đồng nghĩa toàn bộ batch đã an toàn; cần kiểm tra đủ request và metric trên phiên bản mới.

### 9.3. Blue-Green

Lưu Blue/Green environment ID, artifact/config revision, route trước/sau, thời điểm cutover và traffic observed. Nếu chuyển route về Blue, tạo decision/traffic event mới; không xóa sự kiện Green từng active.

Ghi nhận cả trạng thái database/schema và session compatibility. Blue có thể vẫn chạy nhưng không còn đọc được dữ liệu Green đã ghi; release record cần liên kết kết quả kiểm tra này trước khi tuyên bố rollback khả thi.

### 9.4. Canary

Lưu từng weight step, analysis window, sample count, freshness, label completeness, guardrail, approval và kết quả quyết định. Phân tích theo region/route/cohort khi traffic mix khác nhau.

Nếu sample chưa đủ, ghi `INSUFFICIENT_DATA` và quyết định Hold; không tự động coi thiếu dữ liệu là Pass. Nếu hard guardrail bị vi phạm, record Abort cùng lý do và hành động giảm traffic.

## 10. Lưu rollback và roll-forward như một phần lịch sử release

Rollback là một thay đổi mới trong lịch sử, không phải xóa release thất bại. Cần ghi:

- Release gây sự cố và artifact digest liên quan.
- Lý do rollback và bằng chứng tương ứng.
- Phiên bản đích, config revision và traffic route được khôi phục.
- Thời điểm yêu cầu, thời điểm áp dụng và observed state.
- Kiểm tra schema, message, session/token, key và side effect trước khi quay lui.
- Kết quả xác minh sau rollback: health, error rate, latency, dữ liệu và nghiệp vụ.

Nếu rollback không an toàn và nhóm chọn roll-forward, lưu decision `ROLL_FORWARD` cùng lý do, trạng thái dữ liệu hiện tại, containment, hotfix/migration/compensation và các checkpoint của bản sửa. Liên kết release mới với release gặp sự cố bằng `supersedes_release_id` hoặc `remediates_release_id`.

Không ghi đè `release.status = FAILED` thành `SUCCESS` chỉ vì một hotfix sau đó đã sửa được lỗi. Release hotfix là một release khác; incident có thể được đóng sau khi cả hai lịch sử được liên kết.

## 11. Tính toàn vẹn, bảo mật và lưu giữ dữ liệu

Release record có thể chứa thông tin nhạy cảm về topology, artifact, người phê duyệt và sự cố. Cần kiểm soát:

- **Authentication:** chỉ actor/service identity hợp lệ mới được tạo event.
- **Authorization:** requester, approver, release controller và auditor có quyền khác nhau.
- **Integrity:** event có chữ ký, checksum hoặc storage policy chống sửa tùy yêu cầu audit.
- **Append-only:** event đã ghi không bị xóa/sửa âm thầm; correction tạo event mới.
- **Confidentiality:** không lưu secret value, token, private key hoặc dữ liệu cá nhân không cần thiết.
- **Retention:** giữ record đủ lâu cho audit, incident review và yêu cầu pháp lý; áp dụng retention cho evidence store tương ứng.
- **Availability:** lưu record ở nơi còn truy cập được khi pipeline hoặc cluster gặp sự cố.
- **Clock discipline:** đồng bộ thời gian và lưu UTC để sắp xếp event giữa region.

Nếu evidence nằm ở dashboard có retention ngắn, export snapshot hoặc lưu query/run reference cùng checksum để bảo đảm có thể xem lại. Không nên phụ thuộc vào một URL dashboard có thể bị xóa sau vài ngày.

## 12. Dashboard và truy vấn release history

Một dashboard release nên cho phép lọc theo service, release ID, artifact digest, environment, region và rollout strategy. Các panel hữu ích:

| Panel | Nội dung |
|---|---|
| Release overview | Version, commit, digest, config revision, owner và trạng thái |
| Timeline | Build, deploy, readiness, traffic shift, analysis, decision và rollback |
| Desired vs observed | GitOps desired state so với Pod/route/traffic thực tế |
| Traffic by version | Request count/share theo stable/canary và region |
| Analysis evidence | Error rate, latency, saturation, business metric, sample count và freshness |
| Gate/decision history | Rule version, PASS/FAIL/INSUFFICIENT_DATA, actor, reason và approval |
| Data quality | Missing labels, ingestion lag, late events và dropped telemetry |
| Recovery | Rollback/roll-forward target, thời gian phục hồi và kết quả xác minh |

Mọi panel cần hiển thị time window và timezone. Khi người dùng chọn một decision event, có thể mở đúng query, artifact, commit và evidence đã dùng cho quyết định đó.

## 13. Ví dụ thực hành: ghi nhận Canary release từ 5% đến 100%

Giả sử `checkout-api:v2.4.1` được phát hành tại Region A. Stable là `v2.4.0`; canary là `v2.4.1`. Analysis policy yêu cầu ít nhất 1.000 request mỗi nhóm, p95 latency regression không quá 10%, error rate delta không quá 0,5 điểm phần trăm và telemetry freshness dưới 2 phút.

**Bước 1 — Tạo release record.** Ghi release ID, commit SHA, image digest, build ID, GitOps config revision, policy version và rollout ID. Xác minh image digest thực tế khớp artifact đã build.

**Bước 2 — Ghi baseline.** Trước khi chuyển traffic, lưu stable request count, error rate, latency histogram, saturation và business metrics theo Region A/route. Ghi event-time window, query version và freshness.

**Bước 3 — Chuyển 5%.** GitOps commit yêu cầu 5%; controller reconcile và xác nhận route. Record lưu cả desired weight 5% và observed share 4,7%, cùng timestamp và config revision.

**Bước 4 — Phân tích.** Sau 15 phút, analysis ghi canary 4.200 request, stable 79.600 request; error rate, p95/p99, sample size, ingestion lag và missing label. Evidence link gắn với `analysis_id`.

**Bước 5 — Quyết định Promote.** Policy version `checkout-canary-v3` đánh giá guardrail đạt. Automation tạo decision event Promote 5% → 20%, lưu rule inputs, actor và next checkpoint. Nếu người vận hành phê duyệt thủ công, lưu approver và approval reference.

**Bước 6 — Lặp lại checkpoint.** Ở 20% và 50%, mỗi cửa sổ có analysis ID riêng; không ghi đè kết quả trước. Nếu một cửa sổ thiếu dữ liệu, ghi Hold và giữ weight hiện tại.

**Bước 7 — Hoàn tất.** Khi 100% traffic chuyển sang v2.4.1 và health/guardrail ổn định, ghi event Completed, observed traffic share, thời điểm hoàn tất và artifact active.

**Bước 8 — Nếu có lỗi sau đó.** Tạo incident và decision Abort/Rollback hoặc Roll-forward. Giữ nguyên các Promote event trước đó, ghi traffic shift mới và liên kết incident/release để người điều tra dựng lại toàn bộ timeline.

## 14. Checklist thiết kế release record

### Định danh và artifact

- [ ] Có release ID, rollout ID và decision ID riêng.
- [ ] Lưu commit SHA, build ID, artifact digest và version.
- [ ] Lưu GitOps config/manifest revision và observed image digest.
- [ ] Phân biệt release với rollout theo region/environment.

### Traffic và phân tích

- [ ] Lưu từng traffic shift với from/to, desired weight và observed share.
- [ ] Ghi region, route, cohort, stable/candidate digest và timestamp.
- [ ] Lưu analysis ID, metric/query/rule version và time window.
- [ ] Lưu numerator, denominator, sample count, freshness và label completeness.
- [ ] Phân biệt PASS, FAIL, PROVISIONAL và INSUFFICIENT_DATA.
- [ ] Evidence có thể truy cập và được giữ theo retention policy.

### Decision và audit

- [ ] Mỗi Promote/Hold/Pause/Abort/Rollback/Roll-forward có record riêng.
- [ ] Ghi actor, reason, evidence, scope, approval và next checkpoint.
- [ ] Giữ nguyên gate result gốc khi có exception.
- [ ] Event history append-only; correction tạo event mới.
- [ ] Retry pipeline không tạo record trùng ngoài ý muốn.
- [ ] Không lưu secret value hoặc dữ liệu cá nhân không cần thiết.

### GitOps và recovery

- [ ] Phân biệt desired state, observed state và decision history.
- [ ] Ghi nhận drift hoặc thao tác khẩn cấp ngoài Git.
- [ ] Rollback/roll-forward được ghi như thay đổi mới, không xóa lịch sử release cũ.
- [ ] Có liên kết incident, migration, artifact và release sửa lỗi.
- [ ] Dashboard dựng lại được timeline và mở đúng evidence đã dùng.

Lưu quyết định chuyển traffic và kết quả phân tích cùng lần phát hành giúp release có lịch sử đầy đủ từ artifact đến trạng thái runtime và quyết định vận hành. Hãy định danh từng release/rollout/decision, ghi desired lẫn observed traffic, lưu analysis cùng metric definition, time window, freshness và sample count, rồi giữ mọi hành động trong event history có thể kiểm toán. Khi đó nhóm có thể giải thích vì sao một bản phát hành được promote, hold hoặc rollback và tái dựng chính xác bằng chứng đã dẫn đến quyết định đó.
