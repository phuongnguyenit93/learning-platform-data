# Điều chỉnh cảnh báo, kiểm soát nhiễu và bảo vệ dữ liệu nhật ký

> **Chương:** Giám sát runtime  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Bảo mật container bao trùm image, quét lỗ hổng, SBOM, registry, secrets, Linux privileges, Pod/Kubernetes policy và hành vi lúc chạy. Tuy nhiên, hệ thống giám sát có thể thất bại theo hai cách đối lập: **cảnh báo quá nhiều nhưng không hành động được**, hoặc **lọc quá mạnh khiến dấu hiệu tấn công thật biến mất**. Điều chỉnh cảnh báo phải đồng thời giữ khả năng phát hiện sự cố, giảm tải người trực và bảo vệ dữ liệu nhạy cảm trong bản ghi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **signal**, **noise**, false positive, false negative, detection coverage, precision, recall, alert fatigue và tác động tới thời gian phát hiện/phản ứng.
2. Phân biệt event, log record, detection finding, alert, incident và biết khi nào nên cảnh báo tức thời, tạo ticket hay chỉ lưu bằng chứng.
3. Thiết kế pipeline alert cho application, container/CRI, kubelet/runtime, Linux host/LSM, Kubernetes Events và API audit với các **field và nguồn tin cậy** phù hợp.
4. Điều chỉnh threshold, window, group key, deduplication, correlation, allowlist/exceptions, severity và routing mà không tạo lỗ hổng che giấu hành vi nguy hiểm.
5. Viết detection scenarios cho privileged Pod, hostPath, Secret API access, thay đổi RBAC/PSA, `pods/exec`, runtime process/egress bất thường, crash loops và collector health.
6. Hiểu cách **data minimization**, redaction/tokenization, RBAC, encryption, retention, access audit và separation of duties bảo vệ log/alert metadata.
7. Thực hành unit tests với dữ liệu JSONL tổng hợp; mô phỏng duplicate/noise/denied API access; kiểm trực tiếp log container và admission deny trên `kind` sandbox nếu có công cụ.
8. Dùng kết quả đo và checklist để rollout detection theo pha, xác minh false positive/coverage gaps, cải thiện runbook và vận hành sự cố.

**Phạm vi an toàn:** Bài có lab offline không cần cluster, cùng lab Docker/`kind` trên môi trường riêng. Không thử truy cập Kubernetes Secrets thực, không chạy privileged container, không mount host socket/hostPath, không đưa credential/PII vào log và không sửa audit policy hay các security tools trên production. Những bản ghi “đáng ngờ” trong lab được **tạo giả lập** để kiểm bộ lọc, không mạo nhận là tấn công đã xảy ra.

## 1. Mục tiêu đúng không phải “không còn cảnh báo”

Một pipeline alert hữu ích phải trả lời ba câu hỏi:

- **Có rủi ro nào xảy ra?** Tín hiệu nào phản ánh hành vi bất thường trong threat model?
- **Mức độ chắc chắn và hậu quả?** Sự kiện này đáng wake on-call, tạo ticket, hay chỉ enrich timeline?
- **Ai làm gì trong thời gian nào?** Alert có owner, evidence, runbook, escalation và cách xác định kết quả hay chưa?

Ví dụ, một scanner hợp lệ gửi 10.000 HTTP 404/phút có thể làm dashboard đỏ nhưng không nhất thiết là security incident. Ngược lại, chỉ **một** thao tác `patch clusterrolebindings` mở quyền quản trị bởi principal không được phê duyệt có thể cần điều tra ngay.

### 1.1. Phân biệt các đơn vị xử lý

| Khái niệm | Định nghĩa thực hành | Ví dụ |
| --- | --- | --- |
| **Raw event** | Một hành vi/quan sát riêng từ nguồn | API audit `get secrets` → 403 |
| **Log record** | Dòng/bản ghi được thu nhận từ app/CRI/node/audit | JSON `event=login_failed` |
| **Finding** | Sự kiện hay nhóm sự kiện match điều kiện detection | 6 lần 403 từ cùng KSA trong 5 phút |
| **Alert** | Finding được đưa vào hệ thống xử lý/notification | “Suspicious secret API enumeration” |
| **Incident** | Vụ việc được triage xác định cần response | Credential bị lạm dụng, cô lập Pod/rotate token |
| **Noise** | Sự kiện/alert thiếu thông tin mới hoặc không cần xử lý theo mục tiêu | Mỗi retry của cùng một lỗi upstream thành một pager |
| **Coverage gap** | Nguồn/điều kiện mà hệ thống chưa quan sát hoặc không giám sát | API audit tắt, log agent mất tín hiệu |

Không phải mọi ERROR log đều là alert; không phải mọi alert đều là incident; và **không có alert không có nghĩa an toàn** nếu collection/detection đang lỗi.

### 1.2. Điều chỉnh cảnh báo là một vòng học có kiểm soát

~~~mermaid
flowchart LR
    T["Threat model + risk scenarios"] --> D["Detection logic + evidence contract"]
    D --> P["Pipeline + routing"]
    P --> A["Alert / queue / incident"]
    A --> R["Analyst disposition + feedback"]
    R --> M["Metrics: precision, misses, delay"]
    M --> C["Tune threshold, dedup, enrich, coverage"]
    C --> V["Regression tests + peer review"]
    V --> D
~~~

Mọi sửa đổi threshold, exemption, grouping hoặc parser có thể làm đổi **tỷ lệ báo sai** và **rủi ro bỏ sót**. Do đó cần version control, bộ kiểm thử positive/negative, chủ sở hữu phê duyệt và đường rollback.

## 2. Phân loại nguồn runtime và giới hạn bằng chứng

### 2.1. Sáu nguồn không thể thay thế nhau

| Nguồn | Sự kiện phù hợp để cảnh báo | Những gì nguồn **không** bảo đảm |
| --- | --- | --- |
| Application logs/traces | Auth failures, business transactions, HTTP 5xx, unexpected commands | Không ghi đủ thao tác kernel hoặc API actor |
| Container stdout/stderr, CRI logs | App stack trace, log của đúng container, repeated startup failures | Không tự là runtime daemon log hay API audit |
| Kubelet/containerd/CRI-O | FailedCreatePodSandBox, image pull, restart, CRI/runtime errors | Không hiểu user identity ở business layer |
| Host/kernel/LSM/eBPF/auditd | OOM, denied syscall/file access, unexpected process, network/socket behaviors | Mất visibility trong guest/microVM có thể xảy ra |
| Kubernetes Events/Pod status | BackOff, FailedScheduling, Pulling, Eviction, conditions/restarts | Events có TTL/aggregation, không phải audit trail bền |
| Kubernetes API audit | Principal, verb, resource, stage, response code, đổi quyền/namespace policy | Không lưu toàn bộ nội dung `kubectl exec` hoặc container output |

**Lựa chọn nguồn theo câu hỏi:** Để biết *ai cấp cluster-admin*, ưu tiên API audit và GitOps/IAM. Để biết *process nào thử mở socket host*, ưu tiên runtime/host sensor và PodSpec; audit chỉ giúp truy người tạo Pod nếu có record. Để biết *app có gửi API 503*, ưu tiên app metrics/logs/traces.

### 2.2. Không được suy từ sự vắng mặt

- Không thấy `kubectl logs` có thể do Pod chưa start, log rotation, node không khả dụng hoặc RBAC, không có nghĩa ứng dụng không phát log.
- Không thấy Kubernetes Events có thể do TTL, aggregation, thiếu quyền hoặc exporter chưa bật.
- Không thấy `secrets` audit records có thể vì API audit policy không thu loại request đó, backend lỗi hoặc query thiếu stage/time window.
- Sensor host báo healthy không có nghĩa nó quan sát được guest processes của một microVM sandbox.
- Không có finding sau khi thêm allowlist rộng có thể là **mất detection coverage**, không phải rủi ro giảm.

### 2.3. Schema tối thiểu cho một event đã chuẩn hóa

~~~json
{
  "event_time": "2026-12-14T04:10:00Z",
  "ingest_time": "2026-12-14T04:10:02Z",
  "source_type": "kubernetes_api_audit",
  "cluster_id": "training-cluster",
  "namespace": "security-sandbox",
  "pod_uid": null,
  "principal": "system:serviceaccount:security-sandbox:reader",
  "action": "list",
  "resource": "secrets",
  "result": "denied",
  "status_code": 403,
  "audit_id": "demo-audit-004",
  "detection_key": "k8s-secret-enumeration",
  "rule_version": "1.2.0",
  "provenance": "synthetic-training"
}
~~~

Đây là dữ liệu **giả lập**, không phải Kubernetes audit schema nguyên gốc. Một pipeline cần giữ bản ghi thô an toàn (khi được phép) và map schema chuẩn với **trường provenance** cho từng nguồn. Không tin các giá trị `cluster_id` hoặc `principal` do app tự in giống hệt metadata được API server xác thực.

### 2.4. Khóa định danh đáng tin và khóa dễ gây nhiễu

| Nhu cầu | Khóa ưu tiên | Không nên dùng một mình |
| --- | --- | --- |
| Nhận diện Pod lifecycle | Cluster ID + namespace + Pod UID | Pod name, Pod IP |
| Nhận diện container restart | Pod UID + container ID/name + restart attempt | Container name đơn lẻ |
| Nhận diện API operation | API audit `auditID` + stage/verb/objectRef | Tên Pod hoặc userAgent |
| Gom request retry | Request/trace ID **có kiểm provenance** + error code | URL đầy đủ chứa query token |
| Gom detector theo actor | Authenticated principal + cluster + namespace + action | `sourceIPs` có NAT/proxy |
| Chống replay/duplicate | Event UUID/producer sequence + collector offset nếu có | Timestamp làm unique ID |

Audit `user.username` có thể là ServiceAccount bị lộ token, không xác định chắc người điều khiển. `sourceIPs` có thể là proxy; `userAgent` có thể giả. App request_id/trace_id cũng có thể là input bị attacker kiểm soát; dùng nó cho correlation, không làm bằng chứng xác thực.

## 3. Detection engineering: từ giả thuyết tới alert hành động được

### 3.1. Quy trình viết một detection

1. **Mô tả đối thủ và hành vi:** ai có thể làm gì với những quyền nào? Ví dụ SA bị chiếm cố liệt kê nhiều Secrets.
2. **Chọn nguồn chính:** API audit `verb`, `objectRef.resource`, `responseStatus.code`, `user.username`; đánh giá audit policy có thu được không.
3. **Đặt tín hiệu cơ bản:** một request deny là evidence, nhưng chưa đủ kết luận malicious.
4. **Định nghĩa điều kiện nhóm:** cùng cluster/namespace/principal trong khoảng thời gian có ý nghĩa; tránh group trên request ID ngẫu nhiên.
5. **Định nghĩa severity và route:** trên một nhóm hợp lệ, khi nào cảnh báo SRE, Security hoặc chỉ mở ticket?
6. **Nêu exclusions cụ thể:** ai là owner, thời gian hết hạn, các trạng thái kiểm thử/chuyển đổi; không thêm wildcard miễn kiểm không có review.
7. **Viết bằng chứng/next action:** alert phải có link nguồn/query, thời gian UTC, principal/Pod UID khi có, detector version và runbook.
8. **Kiểm positive/negative:** synthetic events có case đúng, case bình thường, case event trùng, chậm, data source lỗi và test không leak credential.
9. **Rollout theo pha:** shadow/observe → review analyst feedback → route/ticket → pager khi đạt quality gate.
10. **Đo và điều chỉnh định kỳ:** alert volume, verified FP/TP, missed incidents, data completeness, latency và owner acknowledgement.

### 3.2. Hợp đồng của một alert

| Field | Mục đích |
| --- | --- |
| Rule ID + semantic version | Biết detector nào tạo alert, hỗ trợ rollback |
| Title và hành vi cụ thể | Không dùng tiêu đề chung “Security issue” |
| Entity/identity | Cluster, namespace, workload, actor/SA, node và Pod UID nếu có |
| First/last seen UTC | Cho phép điều tra cửa sổ đúng |
| Event count/unique count | Phân biệt 1 event replay 100 lần và 100 actions độc lập |
| Evidence link/query | Người trực xem được nguồn có retention phù hợp |
| Confidence/severity | Phản ánh chắc chắn và business impact, không chỉ số event |
| Routing/owner | Đúng on-call/team, không page toàn công ty |
| Runbook | 3–5 bước triage đầu; escalation khi có bằng chứng nào |
| Privacy classification | Ai được xem alert và những field nào bị redacted |
| Suppression reason/expiry | Minh bạch vì sao một rule không page ở hoàn cảnh cụ thể |

### 3.3. Không cho detector thay thế authorization

Admission policy (ví dụ PSA Restricted) nên **chặn trước** khi Pod đặc quyền được tạo. Detection/alert giúp thấy attempt, exception misuse hoặc drift; nó **không** là cổng authorizer cuối cùng. Tương tự, cảnh báo truy cập Secret không thay RBAC, ServiceAccount audience/TTL, workload IAM, NetworkPolicy và logging redaction.

## 4. Định nghĩa chính xác “nhiễu”, false positive và coverage

### 4.1. Bốn ô kết quả cần ground truth

| Thực tế / detection | Detector phát alert | Detector không phát alert |
| --- | --- | --- |
| Hành vi đúng mục tiêu/rủi ro có thật | True Positive (**TP**) | False Negative (**FN**) |
| Hành vi hợp lệ/ngoài mục tiêu | False Positive (**FP**) | True Negative (**TN**) |

Việc phân loại TP/FP/FN/TN cần analyst disposition hoặc test có ground truth. **Chưa triage** không đồng nghĩa FP; **không có alert** không đồng nghĩa TN. Với incident chưa được phát hiện, FN thường khó đo đầy đủ.

### 4.2. Precision, recall và tỷ lệ cảnh báo hữu ích

\[
\mathrm{Precision}=\frac{TP}{TP+FP},
\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Ví dụ **dữ liệu giả lập**: trong 60 alerts đã được analyst xác nhận, có 15 TP và 45 FP. Precision bằng `15/60 = 25%`. Nếu cùng thời gian có tổng cộng 20 sự cố đúng mục tiêu được xác định bằng nguồn độc lập, trong đó 15 được rule phát hiện, thì **recall ước tính** là `15/20 = 75%`. Nếu không có cách xác nhận 5 sự cố bị bỏ sót, **không** được báo recall 75% như số đo thực.

Một thay đổi detector giảm alerts từ 60 xuống 10 **chưa đủ** chứng minh tốt hơn. Có thể nó giảm 45 FP nhưng cũng che mất 12 TP. So chất lượng phải dùng cùng ground truth set hoặc test corpus có nhãn và theo dõi incidents bị bỏ sót sau rollout.

### 4.3. Những chỉ số vận hành nên theo dõi

| Chỉ số | Ý nghĩa | Cách đọc thận trọng |
| --- | --- | --- |
| Alerts/ngày/rule/owner | Khối lượng người trực nhận | Cần phân tách unique finding và duplicate |
| Alert-to-incident conversion | Tỷ lệ alert thành incident được xác minh | Thấp không luôn bằng FP nếu rule là cảnh báo sớm |
| Precision (đã gán nhãn) | Tỷ lệ alert xác nhận đúng | Ghi sample size và sampling bias |
| Missed detections | Incidents chỉ tìm được qua hunting/IR | FN cần ground truth độc lập |
| MTTD/MTTA/MTTR | Detect/ack/resolve delay | Cần định nghĩa mốc và chỉ dùng cases hợp lệ |
| Ingestion delay p95/p99 | Log đến SIEM chậm bao nhiêu | Source vs collector clock skew có thể sai lệch |
| Dropped/parse-error counts | Khoảng mù của pipeline | Không có record không chứng minh không có hành vi |
| Suppression hit count | Bao nhiêu events/alerts bị suppress | Theo dõi để phát hiện rule mất visibility |
| Unowned alerts | Không có người triage | Đây là governance gap, không chỉ tuning |

### 4.4. Base rate và độ tin cậy

Trong hệ thống có hàng triệu event bình thường, một detector “đúng 99%” theo cách diễn giải chung chung vẫn có thể sinh rất nhiều false alerts. Không quảng bá accuracy không định nghĩa ground truth/cửa sổ/dataset. Khi điều chỉnh, ưu tiên **tín hiệu có context, rarity theo actor, consequence** và **runbook actionable**, không chỉ tăng ngưỡng đến khi dashboard yên.

## 5. Các núm điều chỉnh alert và tác dụng phụ

### 5.1. Threshold (ngưỡng)

Ví dụ “>= 5 lần `403 get/list secrets` trong 5 phút theo cùng actor+namespace” giúp giảm noise do một lần RBAC configuration sai. Nhưng attacker chỉ cần **một lần GET thành công** để lấy Secret nhạy cảm. Do đó không nên đặt mọi loại sự kiện sau ngưỡng tần suất:

- **High impact single event:** cluster-admin grant bất thường, PSA downgrade hoặc Secret access thành công đến tài sản rất nhạy cảm → có thể cảnh báo ngay sau enrichment.
- **Repetitive behavior:** repeated denied API calls, failed login bursts, probe/CrashLoop → threshold/window có ý nghĩa.
- **Baseline-dependent:** HTTP 5xx, syscall frequency và egress traffic → so với SLO/workload profile, không dùng cùng ngưỡng trên mọi service.

### 5.2. Time window và late arrivals

- **Sliding window:** event liên tục được nhóm theo cửa sổ trượt, phản ứng nhanh nhưng có nguy cơ phát nhiều alert trùng.
- **Tumbling window:** các khung thời gian không chồng nhau, dễ tổng hợp nhưng event ở ranh giới hai khung có thể chia nhỏ.
- **Session window:** nhóm events theo khoảng gián đoạn, có ích với activity bursts nhưng cần quản lý state.
- **Event time vs ingest time:** collector lag và node clock skew khiến một event đến muộn; cần xử lý watermark/late data tùy engine.

Với detector bảo mật không được im lặng chỉ vì logs đến trễ. Theo dõi ingestion lag và định nghĩa cách replay/backfill, dedup và attribution.

### 5.3. Grouping key và deduplication

Group phù hợp dựa trên **câu hỏi triage**:

| Tín hiệu | Nên group theo | Tránh group theo |
| --- | --- | --- |
| Repeated API Secret denies | Cluster + authenticated principal + namespace + verb/resource | AuditID riêng cho mỗi request |
| Repeated container crashes | Cluster + Pod UID + container name + reason | Pod name qua nhiều đời Pod |
| HTTP 5xx outage | Service/version + route pattern + error_code | Raw URL với query/cookie |
| Same admission deny loop | Controller UID/owner + policy ID + reason | Tên generated Pod ngẫu nhiên |
| Runtime host denial | Node + workload/Pod UID + rule ID + path class đã redacted | Full sensitive path hoặc raw command line |

Dedup không được xóa evidence gốc: **giữ count, first/last seen, representative samples có quyền phù hợp, unique actor/target count**. Một incident có thể gom 5.000 events thành một ticket, nhưng hunter vẫn cần biết nó liên quan 1 hay 500 principals.

### 5.4. Severity và routing

Severity phải xét:

1. **Impact** nếu true: credential read, cluster permission, host escape, service outage, tenant data.
2. **Likelihood/quality** của evidence: single noisy anomaly hay correlated multi-source.
3. **Context**: trust tier, production/staging, sensitive namespace, business criticality.
4. **Time sensitivity**: cần cô lập ngay, hay review trong giờ làm việc.
5. **Operational action**: có một owner thực sự có thể hành động không?

Không mặc định “severity = WARN/ERROR từ app log”; một `WARN` về RBAC downgrade có thể nghiêm trọng hơn 100 `ERROR` do request timeout.

### 5.5. Dynamic baseline, allowlist và maintenance windows

Dynamic baselines giúp thích ứng với traffic theo giờ/ngày, nhưng kẻ tấn công có thể “đào tạo” baseline bằng hoạt động kéo dài. Dùng hard guardrails cho high-impact operations, đặt bounds và kiểm anomalies theo tenant/actor.

Allowlist/exception chỉ nên có **principal, resource, namespace, hành động, thời gian, ticket và người phê duyệt** cụ thể. Không dùng “mọi ServiceAccount trong `kube-system`” hoặc “mọi hoạt động từ internal IP là tốt” làm wildcard suppress, vì attacker có thể lạm dụng tài khoản/nền tảng hợp lệ.

## 6. Kỹ thuật chống nhiễu nhưng vẫn giữ dấu vết

### 6.1. Dedup, aggregation, correlation và suppression là bốn thao tác khác nhau

| Kỹ thuật | Mục tiêu | Điều phải được giữ | Rủi ro |
| --- | --- | --- | --- |
| **Dedup** | Gộp các bản lặp của cùng record/finding | Event ID/offset, count, first/last seen | Coi 100 actions khác nhau là 1 event |
| **Aggregation** | Tóm tắt nhiều events cùng loại | Count, unique actors/targets, distribution | Mất những bất thường chỉ xảy ra một lần |
| **Correlation** | Nối evidence đa nguồn có quan hệ | IDs/provenance/clock uncertainty | Nối nhầm những events chỉ trùng thời điểm |
| **Suppression** | Không gửi notification theo điều kiện được duyệt | Reason, scope, owner, TTL, hit count | Che giấu hành vi thực sự nguy hiểm |
| **Routing** | Đưa alert tới đúng nhóm/queue | Severity, priority, owner, link evidence | Pager storm do gửi mọi alert cho mọi đội |
| **Rate limit thông báo** | Hạn số lần page khi bùng nổ | Original findings, count, escalation path | Bỏ qua finding nghiêm trọng phát sinh sau |

**Mẫu tốt:** Khi một controller liên tục tạo Pod không đạt PSA, giữ toàn bộ denied API responses theo retention policy, nhưng page một lần cho team owner với số lần, vùng ảnh hưởng, policy ID và first/last seen. Nếu cùng lúc có request `clusterrolebindings` trái phép, không để suppression “mọi cảnh báo cùng namespace” che request đó.

### 6.2. Hệ thống “noise budget” cho người trực

Không có một con số alert/day tối ưu cho mọi đội. Cần ước tính:

~~~text
daily_alert_burden_minutes
  = sum(for each alert class:
          alerts_per_day * average_triage_minutes_per_alert)

effective_pages_per_shift
  = unique_page_notifications after dedup/grouping

unresolved_high_risk_alerts
  = high-severity alerts without owner/disposition within target window
~~~

Ví dụ giả lập: 120 alerts/ngày, mỗi alert cần 4 phút xác minh, tạo khoảng **480 phút triage/ngày**. Nếu 100 là duplicates của 10 failures đã biết, gộp theo root cause có thể giảm tải. Nhưng nếu 10 findings còn lại là 10 principals khác nhau thử đọc Secret, gộp hết vào một alert không có unique actor count sẽ che mất phạm vi tấn công.

### 6.3. Có nên tắt rule gây nhiều false positive?

Trước khi disable một rule:

1. Kiểm điều kiện match có bug/parser lỗi, hoặc môi trường vừa đổi phiên bản runtime/Kubernetes không.
2. Đọc ít nhất một mẫu alert đã gắn nhãn TP/FP và lý do xác nhận.
3. Kiểm expected operation (backup, maintenance, image scan, deployment) có **identity/version/window** phê duyệt không.
4. Thử enrich, phân luồng thành ticket, điều chỉnh group key hoặc window trước khi thêm allowlist.
5. Viết regression test cho attack behavior gốc để rule không mất toàn bộ coverage.
6. Nếu vẫn cần disable, ghi **owner, lý do, thời gian hết hạn, alternative detection** và kiểm lại khi release kết thúc.

Không dùng phản ứng “pager mệt → tắt tất cả runtime detections” hoặc tạo wildcard miễn lọc cho service account chung.

### 6.4. Tuning ở đúng tầng

- **App logger:** tránh in heartbeat mỗi giây ở severity ERROR; structured logs, sampling cho trace/debug, giữ đầy đủ security-relevant events theo chính sách.
- **CRI/log collector:** xử lý multiline/partial logs, duplicate retries, ingestion lag, field normalization; tránh lọc mất toàn bộ stderr.
- **Rule engine:** threshold, window, context, allowlist, dedup, score.
- **Alert manager:** grouping, silences có TTL, escalation, notification frequency, inhibit rules hợp lý.
- **On-call/runbook:** owner rõ, actionability và post-incident feedback.

Giảm log volume tại app có thể tiết kiệm đáng kể chi phí, nhưng **không bỏ audit events bắt buộc** hoặc evidence needed for incident response mà không có risk/compliance review.

## 7. Các tình huống giám sát và mức cảnh báo theo tác động

### 7.1. Ma trận threat detection

| Tín hiệu | Nguồn phù hợp | Rule/logic gợi ý | Điều cần xem trước khi nâng severity |
| --- | --- | --- | --- |
| Privileged/hostPath Pod bị PSA deny | API admission response/audit + GitOps | Group theo actor/controller/policy trong 5 phút | Deployment lỗi cấu hình hay cố vượt policy? |
| Privileged Pod **được tạo thành công** | Live PodSpec + audit + admission inventory | Single high-risk event ngoài exception | Namespace policy có bị hạ, SA nào deploy? |
| Secret get/list/watch bị từ chối nhiều lần | API audit metadata | Count theo principal/namespace/resource | RBAC rollout lỗi hay token misuse? |
| Secret read thành công bất thường | API audit metadata + secret ownership | Baseline theo actor/target/classification | Operator được cấp quyền hợp lệ hay hoạt động lạ? |
| ClusterRoleBinding/PSA policy thay đổi | API audit + GitOps diff | High-impact single change outside approved window | Ai approve, principal/role nào chịu ảnh hưởng? |
| `pods/exec` vào production | API audit request + identity | Unexpected principal/time/namespace | Break-glass ticket; không suy có transcript |
| Container spawn shell ngoài baseline | Runtime/eBPF/LSM detector | Process tree + image + workload context | Init script, SRE debug hay untrusted code? |
| Kết nối đến endpoint bất thường | Network flow + egress policy + runtime metadata | New destination/sensitive port/large transfer | Service dependency thay đổi, NAT/DNS |
| Runtime container creation fail tăng | Kubelet/CRI/Events | Count by node/runtimeClass reason | Image pull/CNI/handler, pool rollout |
| OOM/restart spike | Pod metrics/status, kernel/kubelet | Rate threshold theo service/version | Planned load test, memory regression, node pressure |
| Log agent tắt hoặc loss rate tăng | Collector health metrics + heartbeat | Missing telemetry across nodes | Maintenance có ticket, agent config drift |
| Audit policy/alert rule bị tắt | API audit/GitOps + rule version control | High-confidence change alert | Approved break-glass với expiration? |

**Không khẳng định high confidence từ một nguồn yếu.** Ví dụ “shell process in container” ở job CI là hành vi thường thấy, nhưng ở image web server tối giản có thể bất thường; cần allowlist theo workload class và image provenance, không cấm/ngưng giám sát hoàn toàn.

### 7.2. Tại sao Secret access cần hai tầng detection?

**Tầng 1 — denied enumeration:** Nhiều `403` có thể là probing hoặc app misconfiguration. Group và threshold để tránh pager storm.

**Tầng 2 — successful access out-of-profile:** Chỉ **một** `get secrets` thành công của principal chưa từng đọc secret thuộc service nhạy cảm có thể đáng điều tra. Phải có danh mục resource owners và policy RBAC, không phụ thuộc tần suất cao.

Không dùng audit `RequestResponse` để xem Secret values trong SIEM; bản ghi `Metadata` thường đủ cho nhiều câu hỏi về user/verb/objectRef/status. Cần bảo vệ credential trong requestURI, audit annotations và log enrichment.

### 7.3. Admission deny và runtime event phải được phân biệt

Một Pod bị PSA từ chối ở admission có thể **chưa bao giờ** được scheduler/kubelet thấy; thiếu runtime logs cho Pod đó là bình thường. Một Pod được API tạo thành công nhưng không start vì image pull thì có Events/CRI logs, không phải evidence PSA deny.

Với detection “attempt tạo privileged Pod”, kết hợp **API audit hoặc policy webhook metrics** đúng nguồn. Không dùng `kubectl get pods` làm nguồn duy nhất vì object bị reject sẽ không tồn tại.

### 7.4. Dấu hiệu đánh mất security baseline

Một thay đổi `pod-security.kubernetes.io/enforce=privileged` hoặc ngoại lệ admission rộng có thể giảm số lượng denied Pod xuống 0 trong khi **rủi ro tăng**. Vì vậy alert tuning phải giám sát **coverage configuration drift**:

- Namespace labels, exclusions, webhook/VAP/Kyverno/Gatekeeper status.
- RBAC ai được sửa security policies/namespace.
- Agent DaemonSet deployment, node coverage, namespaces bị exclude.
- Log source collectors và audit policy có còn ghi dữ liệu không.
- RuntimeClass/Node provisioning thay đổi trên node pools nhạy cảm.

**Một biểu đồ “violations về 0” phải được đối chiếu với “policy/sensor healthy”** trước khi coi là thành công.

## 8. Pipeline: chất lượng dữ liệu quan trọng không kém detection logic

### 8.1. Các bước thu thập đến cảnh báo

~~~mermaid
flowchart LR
    A["App/CRI logs"] --> C["Collector"]
    H["Host/LSM sensor"] --> C
    K["K8s Events/metadata"] --> C
    U["K8s API audit backend"] --> C
    C --> N["Normalize + provenance + redact"]
    N --> Q["Durable queue / buffer"]
    Q --> D["Detection rules"]
    D --> G["Group / dedup / suppress with TTL"]
    G --> R["Owner routing + runbook"]
    R --> O["Analyst disposition / incident"]
    C --> M["Health: lag/drops/coverage"]
    Q --> M
    D --> M
~~~

Sơ đồ chỉ mô tả mô hình triển khai. Không phải mọi môi trường có đủ dữ liệu host/LSM hay quyền truy cập API audit. Managed control planes có audit sink riêng; Kubernetes Events chỉ là objects có TTL. Collector phải làm enrichment theo metadata đáng tin.

### 8.2. Kiểm chất lượng trước khi tạo alert

| Check | Cách kiểm | Hành động khi không đạt |
| --- | --- | --- |
| Schema validity | JSON parse, required fields, types | Quarantine parse errors; đo rate, không bỏ im lặng |
| Source provenance | Source cluster/collector/trust tier được xác minh | Hạn sử dụng untrusted fields để định danh actor |
| Time correctness | UTC event vs ingest time, clock offset | Annotate lag/uncertainty, giữ original |
| Duplicate delivery | Unique record ID/offset/deterministic fingerprint | Dedup hợp lý, giữ originals/evidence |
| Gap/heartbeat | Mỗi Node/sensor/control plane có telemetry? | Coverage alarm, không tự báo no threats |
| Volume/rotation | CRI F/P records, collector restarts, log rotation | Checkpoint/replay, capture dropped counts |
| Sensitive fields | Scanner/redactor, schema allowlist | Quarantine hoặc redact, rotate nếu credential đã lộ |
| Entity mapping | Pod UID, container ID, namespace, workload owner | Flag unknown/ambiguous; không quy kết sai |
| Policy drift | Rule version/config/suppressions and TTL | Review và rollback nếu mất coverage |

### 8.3. Khác biệt event time và ingest time

Giả sử một API audit xảy ra lúc `10:00:00Z` nhưng webhook queue gửi lúc `10:03:00Z`. Một rule 5 phút theo **ingest time** có thể nhóm sai các hành vi cách xa nhau ở nguồn. Một rule theo **event time** cần xử lý late arrivals/backfill và có thể tạo alert muộn. Ghi rõ window semantics, không giấu ingestion delay.

Trong incident response, giữ cả **source time, collection time, backend ingest time** khi có; đảm bảo clock synchronization và giải thích uncertainty khi correlation với host kernel/Pod logs.

### 8.4. At-least-once, replays và rate limits

Collector/SIEM thường có retries, buffering hoặc at-least-once delivery, nên một event có thể đến nhiều lần. Nếu đếm trực tiếp mọi bản sao, alert `>=5 attempts` có thể fire do **một attempt được gửi năm lần**. Chọn event identity từ source khi có (như audit ID+stage) và giữ raw count/dedup count riêng.

Rate limits cho notifications phải khác rate limits của **telemetry capture**. “Không page nữa” không nên có nghĩa “dừng thu log”; collector mất dữ liệu là reliability/security incident cần báo riêng.

## 9. Dữ liệu nhật ký là một tài sản nhạy cảm

### 9.1. Phân loại trước khi lưu và chia sẻ

| Dữ liệu | Ví dụ | Rủi ro | Thiết kế phù hợp |
| --- | --- | --- | --- |
| Credentials/secrets | Bearer JWT, API key, private key, DB password | Bị tái sử dụng, chiếm hệ downstream | Không log raw, mask tại nguồn, incident rotation |
| Personal data | Email, IP định danh, số giấy tờ, địa chỉ | Privacy/compliance, liên kết danh tính | Minimize, pseudonymize, access controls |
| Business data | Order IDs, payment references, transaction payload | Lộ dữ liệu khách hàng/bí mật nghiệp vụ | Chỉ lưu IDs dạng an toàn, loại request body |
| Infrastructure details | Node IP, internal paths, Secret name, cluster ID | Hỗ trợ recon/lateral movement | Hạn truy cập theo role, giảm thông tin dư |
| Runtime evidence | Command line, environment, process args | Có thể chứa token, passwords, source code | Redact/sanitize trước index và alerts |
| API audit bodies | `Request`/`RequestResponse` payloads | Có thể chứa Secret values, SA tokens, PII | Dùng `Metadata` cho nguồn nhạy cảm |
| Alert metadata | Principal, namespace, error snippets, evidence links | Alert notification có thể tiết lộ thông tin | Redact notification, viewer ACL theo source |

### 9.2. Những điểm lộ ngoài log body

Không chỉ field `message` có nguy cơ:

- `requestURI` và HTTP URL query có thể chứa token nếu ứng dụng thiết kế sai.
- User-supplied labels, annotations, `userAgent` hoặc image tags có thể nhúng dữ liệu riêng.
- Stack traces, process command line và environment dump có thể chứa credentials.
- Log export qua email, chat webhook hoặc incident ticket có thể có ACL yếu hơn SIEM.
- Screenshot, debug bundle, archive/backup hoặc CSV download có thể nhân bản dữ liệu nhạy cảm.
- SIEM search query/report cache và alert enrichment có thể tồn tại lâu hơn retention của raw log.

**Mặc định:** Không gửi raw event chứa token/PII vào Slack/email/pager. Notification chỉ gồm summary, severity, generic resource ID và **link có kiểm soát truy cập** đến evidence.

### 9.3. Data minimization và allowlist schema

Đặt schema “được phép lưu” thay vì cố blacklist tất cả bí mật có thể xuất hiện:

~~~json
{
  "timestamp": "2026-12-14T04:11:00Z",
  "level": "WARN",
  "service": "checkout-api",
  "event": "upstream_timeout",
  "route": "/api/orders/{id}",
  "http_status": 504,
  "duration_ms": 1200,
  "request_id": "req-training-08"
}
~~~

Không lưu `Authorization`, `Cookie`, request/response body, raw query strings hay full SQL có user input trừ khi được đánh giá và bảo vệ theo chính sách riêng.

### 9.4. Masking, tokenization, hashing không phải một

- **Redaction:** xóa hoặc thay field bí mật bằng `[REDACTED]`; an toàn hơn khi không cần giữ giá trị.
- **Masking:** ẩn một phần giá trị; nếu để lộ quá nhiều ký tự vẫn có thể vi phạm.
- **Pseudonymization/tokenization:** thay định danh bằng surrogate để correlation; cần bảo vệ mapping và quyền truy cập.
- **Plain hash:** dễ bị brute-force với email/ID có tập giá trị nhỏ, không được coi là ẩn danh tuyệt đối.
- **Keyed HMAC:** có thể giúp correlate IDs mà không lộ trực tiếp raw value; vẫn là dữ liệu có thể liên kết, phải quản lý key/rotation, policy và privacy impact.

Đừng giả định regex đơn giản sẽ bắt mọi Secret; dùng **schema allowlist + sanitizer + credential scanning + unit tests**, đánh giá cả log pipeline/alert outputs. Với payload rất nhạy cảm, tốt nhất **không thu thập ngay từ đầu**.

## 10. Kiểm soát truy cập, lưu giữ và vòng đời log

### 10.1. Tách quyền theo trách nhiệm

| Vai trò | Nên được phép | Không nên có mặc định |
| --- | --- | --- |
| Application developer | Xem logs service/namespace mình được phép, đã redacted | Đọc mọi audit records, host journals, raw Secrets |
| SRE/on-call | Triage service/node health, dashboards, collector status | Tự thay audit policy hoặc tắt security rules vô thời hạn |
| Security analyst/IR | Xem API audit, runtime alerts, incident evidence trong scope | Đọc tùy ý PII/credential body nếu không có nhu cầu |
| Logging platform operator | Quản collector/sink, rotation/recovery/metrics | Mặc định truy cập decrypted customer payloads không được duyệt |
| Compliance/legal | Retention/export theo hồ sơ và quyền được duyệt | Tải toàn bộ raw logs để chia sẻ email công khai |

Kubernetes `get pods/log` cho phép đọc output Pod, vốn **có thể chứa secrets nếu app log sai**. Quyền `create pods/exec` có rủi ro khác: mở session vào container, không thay thế bằng `pods/log`. Giới hạn RBAC và audit các thao tác này; tránh cấp người dùng quyền đọc Secrets thẳng chỉ để debug logs.

### 10.2. Bảo vệ toàn chuỗi

1. **Trước khi phát:** app logger tránh raw HTTP bodies, cookies, Authorization, env dump; structured logging theo schema.
2. **Trên node:** CRI rotation/quota, collector không privileged tràn lan, mount RO khi được hỗ trợ, tránh đọc host path không cần thiết.
3. **Trong vận chuyển:** TLS và identity riêng, hạn egress/collector credentials, key rotation.
4. **Tại ingestion:** parse/schema validation, redaction/drop theo policy, kiểm tampering/log injection; metadata có provenance.
5. **Khi index/lưu:** encryption at rest, namespace/tenant ACL, audit ai query/export/modify, tamper-evident archive khi có yêu cầu.
6. **Trong alert:** không copy payload nhạy cảm vào pager, chat hoặc ticket; link tới viewer được cấp quyền.
7. **Khi hết hạn:** xóa log, index, snapshots/exports/cache theo retention policy; lưu legal hold đúng quy trình.
8. **Khi lộ dữ liệu:** xử lý như một sự cố credential/privacy, không chỉ đổi regex.

### 10.3. Retention là quyết định an ninh, chi phí và pháp lý

Không có một giá trị “giữ 90 ngày” đúng với mọi hệ thống. Retention cần phù hợp sensitivity, threat detection horizon, thời gian điều tra, pháp luật/hợp đồng và khả năng khôi phục evidence.

Mô hình minh họa, **không phải quy định áp dụng mặc định**:

| Tầng | Mục đích | Quyết định cần có |
| --- | --- | --- |
| Node CRI/daemon | Chẩn đoán gần real time và collector tail | Rotation files/size, ephemeral storage, offset/restart |
| Hot searchable SIEM | Triage/hunting nhanh | Retention days, ACL, latency, index cost |
| Cold encrypted archive | Forensics/compliance/historical trends | Retention, tamper evidence, restoration/access review |
| Incident evidence vault | Case-specific legal hold | Chain of custody, owner, restricted access, deletion approval |

**Số liệu ví dụ:** Nếu app tạo 20 GiB log/ngày, runtime/host 5 GiB/ngày và audit 3 GiB/ngày thì tổng raw là 28 GiB/ngày. Với 14 ngày hot retention, dung lượng raw không nén lý thuyết là `28 × 14 = 392 GiB`. Đây **không phải dự báo chi phí lưu trữ**: index, compression, replicas, metadata, object copies, hot/cold tier, overhead và query volume còn tác động. Cần đo số thực thay vì dùng một tỷ lệ nén tưởng tượng.

### 10.4. Làm sao biết dữ liệu đã thực sự được xóa?

Xóa khỏi giao diện tìm kiếm không chứng minh bản sao trên archive, backup, query export hoặc alert ticket đã biến mất. Thiết kế retention/deletion cần map các sink và có kiểm tra hiệu lực xóa. Với legal hold, deletion phải tuân thủ hồ sơ hợp lệ; không tự xóa bằng chứng đang được điều tra.

### 10.5. Nếu credential đã lọt vào log

1. Xác định credential type, phạm vi, thời gian xuất hiện và những nơi bản ghi đã được copy.
2. **Rotate/revoke** credential, session hoặc quyền cloud/Kubernetes liên quan; đánh giá có lạm dụng hay không.
3. Giới hạn người có quyền xem bản ghi và các exports/alerts đã phát tán.
4. Redact/purge theo quy trình privacy/security, giữ metadata forensics không chứa raw credential.
5. Sửa app/schema/source log và thêm unit tests, CI scanning và kiểm alert notification.

Không kết luận “đã sửa” chỉ vì xóa một line khỏi SIEM; token có thể đã được sao chép khi còn hiệu lực.

## 11. Cảnh báo phải có runbook, disposition và quyền sửa đổi

### 11.1. Phân loại phản hồi của analyst

| Disposition | Ý nghĩa | Việc tiếp theo |
| --- | --- | --- |
| True positive — incident | Hành vi thuộc mục tiêu và cần response | Tạo/ghép case, triage scope, containment |
| True positive — expected | Hành vi có thật nhưng được phê duyệt | Xem routing, narrow exception/maintenance schedule |
| False positive | Rule match nhưng không đúng hành vi mục tiêu | Sửa parser/context, thêm negative test |
| Benign but suspicious | Có anomaly, chưa đủ xác định incident | Enrich, watch, review baseline với owner |
| Needs more evidence | Thiếu logs/ground truth | Ghi coverage gap, thu thêm nguồn đúng quyền |
| Duplicate of incident | Event mới thuộc case đã mở | Group/append counts, không page liên tục |
| Data quality failure | Schema/time/identity/collector sai | Incident/ticket cho logging platform, sửa ingestion |

“Closed” không phải một nhãn chất lượng: phải có lý do và bằng chứng. Một alert bị auto-close sau 24 giờ **không được tính là false positive**.

### 11.2. Runbook tối thiểu cho Secret API deny burst

> **Kích hoạt:** Một principal thực hiện nhiều `get/list/watch secrets` bị trả `403` trong thời gian đã định và không thuộc ngoại lệ có hạn.

1. Xác minh alert từ **Kubernetes API audit** được backend ghi, đúng stage/responseStatus, không phải duplicate ingest.
2. Kiểm cluster/namespace/principal, first/last seen, unique auditIDs, affected Secret resource names nếu có.
3. Xác định principal là human/KSA/impersonated identity; kiểm Pod UID và token audience/lifecycle khi có quyền.
4. So sánh GitOps, maintenance/change window và ứng dụng bị RBAC sai sau deploy.
5. Tìm các request thành công tiếp theo hoặc bất thường sang IAM/cloud/network; không cho rằng toàn bộ token vô hại vì các request 403.
6. Nếu nghi credential compromise, escalate Security, giảm quyền/rotate token/cô lập workload **theo runbook phê duyệt**.
7. Ghi disposition TP/FP/unknown, bằng chứng, FP cause và cải tiến rule.

Không đưa Secret values, JWT, raw Authorization header hoặc bản chụp terminal có token vào alert/ticket.

### 11.3. Không mọi alert đều phải đánh thức người trực

Một mô hình phân luồng gợi ý:

- **Pager tức thời:** host-level privilege compromise có bằng chứng, thay đổi quyền cluster quan trọng ngoài policy, confirmed active credential misuse, sensor coverage mất trên vùng critical.
- **Ticket/queue có SLO:** repeated denied API attempts chưa có successful access, một workload app restart thường xuyên, disk pressure có khả năng phục hồi.
- **Dashboard/trend:** HTTP 404 baseline, single harmless LSM denial có owner, warnings từ canary deployment đã được phê duyệt.

Các ví dụ trên không phải bảng severity cố định. Tổ chức phải căn theo impact, asset classification, môi trường và business hours/on-call capacity.

### 11.4. Phân tách quyền quản detector và quyền tắt detector

Actor có quyền sửa rule/threshold/suppression có thể che hoạt động độc hại. Cần:

- Policy-as-code trong Git, code review độc lập cho các rule critical;
- Version và changelog, regression suite trước merge;
- Hạn quyền tạo global silences, theo dõi actor/action trên alert manager;
- Exceptions có owner/ticket/TTL, tự hết hạn khi phù hợp;
- Giám sát việc disabled rule, đổi parser/collector config, lost audit coverage;
- Quy trình break-glass và rollback có audit.

Đối với nhiều tổ chức, một security rule “bị disable không báo ai” là sự cố coverage ngang với sensor mất dữ liệu.

## 12. Rollout detection từ shadow tới production

### 12.1. Pha triển khai khuyến nghị

| Pha | Hành động | Exit criterion |
| --- | --- | --- |
| Threat review | Xác định đối thủ/tài sản/câu hỏi cần phát hiện | Detection hypothesis + log source contract |
| Data readiness | Kiểm API audit/CRI/host/collector fields, rights, time, retention | Có reliable sample, health SLO và known gaps |
| Unit tests | Synthetic TP/FP/duplicates/late data/privacy | All expected cases pass |
| Shadow mode | Rule tính findings nhưng chưa page | Analyst phân loại mẫu và so ground truth |
| Canary routing | Route một namespace/cluster/owner đầu tiên | Alert actionable, noise budget chấp nhận |
| Active production | Pager/ticket theo severity/runbook | On-call owner và escalation rõ, loss alerts |
| Continuous tuning | Feedback, regression, drift and coverage monitoring | Không giảm recall/cấu hình bảo vệ ngoài phê duyệt |

### 12.2. Điều kiện GO/NO-GO

**GO** khi: Có data source đáng tin và thực sự hoạt động, positive/negative tests PASS, identity mapping đủ cho response, không leak secrets, owner/runbook/route rõ, false alert burden chấp nhận, có cách rollback.

**NO-GO** khi: Rule dựa trên nguồn đang mất log; audit policy không cho phép thấy action; parser lỗi; exceptions quá rộng; data redaction không đạt; alert không có owner; hoặc positive security test bị suppress.

### 12.3. Định nghĩa test matrix trước khi thay threshold

| Test | Sự kiện đầu vào | Kỳ vọng |
| --- | --- | --- |
| TP1 | 4 deny Secret API độc lập từ cùng SA trong 5 phút | 1 grouped alert, count 4 |
| N1 | 1 deny Secret API từ SA bình thường | Không pager burst; raw record vẫn giữ |
| N2 | 2 bản copy có cùng auditID/stage | Đếm 1 request, không nhân đôi |
| N3 | 4 HTTP heartbeat INFO bình thường | Không match security rule |
| TP2 | ClusterRoleBinding cấp quyền ngoài change window | Bật high-impact single-event alert |
| N4 | API/collector không có dữ liệu | Coverage alert, không báo zero threats |
| N5 | Token giả lập trong raw log | Sanitized output không còn token |
| N6 | Suppression TTL hết hạn | Detector lại route theo policy |
| TP3 | Các deny bị chia qua nhiều namespaces | Phân nhóm đúng theo namespace/actor |

Không coi test “rule không fire” là PASS khi parser không chạy hoặc datasource trống. Unit tests cần xác minh **nội dung nguyên nhân**, output schema, count, grouping và dữ liệu nhạy cảm không rò rỉ.

### 12.4. Canary và rollback

Nếu một bản rule mới tạo pager storm, có thể tạm đổi route thành ticket hoặc áp **short-lived scoped silence** theo incident process, giữ raw events và detector evaluation metrics. Rollback rule version khi regression tests chứng minh cấu hình trước an toàn hơn. **Không** tắt toàn bộ cluster audit hoặc runtime agent để xử lý noise.

### 12.5. Mẫu thay đổi rule

~~~text
Rule: K8S_SECRET_DENIED_BURST
Change ticket: DET-TRAINING-009
Owner: Security Detection Engineering
Source: Kubernetes API audit Metadata, ResponseComplete
Match: verb in get/list/watch, resource secrets, code 403
Window: 5 minutes by event_time
Group by: cluster_id, principal, namespace
Threshold: >= 3 distinct audit IDs
Prior behavior: >= 1 deny → page
New routing: >= 3 deny → ticket or page per environment/trust tier
High-impact fallback: success on sensitive Secret or RBAC escalation is separate rule
Exceptions: explicit service account + namespace + expiry only
Positive tests: TP1, TP2, TP3
Negative tests: N1-N6
Privacy: Metadata only; no requestObject/responseObject in alerts
Rollback: restore reviewed previous rule version, preserve source logs
Review date: explicit change window and owner approval
~~~

Thông số là **mẫu học tập**, chưa phải rule production; actual thresholds/routing cần được hiệu chỉnh bằng ground truth, incident likelihood và SLO của hệ thống thực.

## 13. Lab A — unit test cảnh báo Secret API bằng audit JSONL giả lập

**Mục tiêu:** Thử một rule “ít nhất ba request GET/LIST/WATCH Secrets bị deny trong 5 phút từ cùng principal+namespace”, xử lý duplicate audit records, tách một actor khác và phát hiện một thay đổi RBAC ảnh hưởng lớn. Lab **không gọi Kubernetes API** và không dùng token thật.

**Điều kiện:** Bash, `jq` hỗ trợ `fromdateiso8601`, quyền ghi vào thư mục `/tmp` của máy lab Linux/WSL. Dữ liệu có dấu `training` và tên domain `example.invalid`; các giá trị đều giả lập.

### Bước 1. Tạo thư mục riêng

~~~bash
set -euo pipefail
command -v jq
LAB_DIR="$(mktemp -d /tmp/runtime-alert-lab.XXXXXX)"
cd "$LAB_DIR"
printf 'Lab directory: %s\n' "$LAB_DIR"
~~~

Không đặt file tổng hợp vào thư mục audit production hoặc repo có chứa Secrets. Không gửi records giả lập vào SIEM thật và không dùng chúng làm bằng chứng một hành vi đã xảy ra.

### Bước 2. Tạo file sự kiện tổng hợp

~~~bash
cat > audit.jsonl <<'JSONL'
{"source":"k8s_audit","cluster":"training","auditID":"den-1","stage":"ResponseComplete","event_time":"2026-12-14T04:00:00Z","user":"system:serviceaccount:demo:untrusted","verb":"list","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-2","stage":"ResponseComplete","event_time":"2026-12-14T04:00:45Z","user":"system:serviceaccount:demo:untrusted","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-2","stage":"ResponseComplete","event_time":"2026-12-14T04:00:45Z","user":"system:serviceaccount:demo:untrusted","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-3","stage":"ResponseComplete","event_time":"2026-12-14T04:01:30Z","user":"system:serviceaccount:demo:untrusted","verb":"list","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"den-4","stage":"ResponseComplete","event_time":"2026-12-14T04:02:10Z","user":"system:serviceaccount:demo:untrusted","verb":"watch","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"other-1","stage":"ResponseComplete","event_time":"2026-12-14T04:02:15Z","user":"operator@example.invalid","verb":"get","namespace":"demo","resource":"secrets","status_code":403}
{"source":"k8s_audit","cluster":"training","auditID":"ok-1","stage":"ResponseComplete","event_time":"2026-12-14T04:03:00Z","user":"system:serviceaccount:demo:approved","verb":"get","namespace":"demo","resource":"secrets","status_code":200}
{"source":"k8s_audit","cluster":"training","auditID":"rbac-1","stage":"ResponseComplete","event_time":"2026-12-14T04:03:30Z","user":"operator@example.invalid","verb":"patch","namespace":"","resource":"clusterrolebindings","status_code":200}
{"source":"app_log","cluster":"training","event_time":"2026-12-14T04:03:45Z","user":"anonymous","event":"heartbeat","level":"INFO"}
JSONL

jq -e . audit.jsonl >/dev/null
echo "PASS: synthetic JSONL parses"
~~~

Chú ý: Schema ở đây được **normalize cho mục đích học**, không phải JSON gốc của Kubernetes API audit. Bản ghi gốc dùng các trường `user.username`, `objectRef`, `responseStatus` và timestamps theo audit API; mapping được tạo ở ingestion phải có kiểm provenance.

### Bước 3. Nhìn thấy bản trùng do ingestion retry

~~~bash
jq -sc '{
  raw_den2_copies: (map(select(.auditID == "den-2")) | length),
  unique_den2: (map(select(.auditID == "den-2")) |
                unique_by([.auditID, .stage]) | length)
}' audit.jsonl
~~~

**Kỳ vọng:** `raw_den2_copies: 2` và `unique_den2: 1`. Một API audit record được gửi lại không được tính là hai lần thử nếu có cùng `auditID` và `stage`. Trên production, phải cân nhắc các stages khác nhau của **cùng** request và sự ổn định của khóa dedup giữa audit backends.

### Bước 4. Tính một grouped alert theo event time

~~~bash
ALERTS="$(
  jq -sc '
    map(select(
      .source == "k8s_audit"
      and .stage == "ResponseComplete"
      and .resource == "secrets"
      and (.verb == "get" or .verb == "list" or .verb == "watch")
      and .status_code == 403
    ))
    | unique_by([.auditID, .stage])
    | map(. + {epoch: (.event_time | fromdateiso8601)})
    | group_by([.cluster, .namespace, .user])
    | map(
        sort_by(.epoch)
        | select((length >= 3) and
                 ((.[-1].epoch - .[0].epoch) <= 300))
        | {
            rule: "K8S_SECRET_DENIED_BURST",
            cluster: .[0].cluster,
            namespace: .[0].namespace,
            principal: .[0].user,
            distinct_attempts: length,
            first_seen: .[0].event_time,
            last_seen: .[-1].event_time
          }
      )
    | .[]
  ' audit.jsonl
)"

printf '%s\n' "$ALERTS" | jq .
~~~

**Kỳ vọng:** Đúng **một** grouped alert cho `system:serviceaccount:demo:untrusted`, `distinct_attempts: 4`, first_seen 04:00:00 và last_seen 04:02:10. Actor `operator@example.invalid` chỉ có một lần deny nên không match rule **burst**, nhưng record vẫn được lưu làm evidence. `approved` 200 không match deny burst, không có nghĩa mọi successful Secret access đều an toàn.

**Giới hạn có chủ ý:** Script tính trên một tập dữ liệu nhỏ đã biết **nằm trong 5 phút**. Nó không cài sliding-window aggregator tổng quát: khi có dữ liệu dài hơn, một nhóm có 10 events kéo qua 10 phút vẫn có thể chứa một cụm 3 events trong 5 phút mà logic first/last ở đây bỏ sót. Production cần engine windows theo event_time, xử lý late arrivals, state expiry và data loss.

### Bước 5. Positive/negative assertions

~~~bash
test "$(printf '%s\n' "$ALERTS" | jq -sc 'length')" -eq 1

printf '%s\n' "$ALERTS" | jq -e '
  select(
    .rule == "K8S_SECRET_DENIED_BURST"
    and .principal == "system:serviceaccount:demo:untrusted"
    and .distinct_attempts == 4
  )
' >/dev/null

if printf '%s\n' "$ALERTS" | grep -Fq "operator@example.invalid"; then
  echo "FAIL: single benign actor produced a burst alert" >&2
  exit 1
fi

echo "PASS: 4 distinct denies grouped once; benign single deny excluded"
~~~

Ở đây **negative** nghĩa detector không phát **burst alert** khi không đạt điều kiện, chứ không phải hoạt động của operator đã được chứng minh vô hại. Những trường hợp bất thường có thể vẫn cần detector khác.

### Bước 6. Một high-impact action cần rule khác

~~~bash
jq -c '
  select(
    .source == "k8s_audit"
    and .resource == "clusterrolebindings"
    and (.verb == "patch" or .verb == "update")
    and .status_code >= 200 and .status_code < 300
  )
  | {
      review_type: "RBAC_CHANGE_REQUIRES_APPROVAL_CHECK",
      principal: .user,
      auditID: .auditID,
      event_time: .event_time
    }
' audit.jsonl
~~~

**Kỳ vọng:** Một record `rbac-1` để **review change approval**; `200` nghĩa request patch thành công về API, **chưa chứng minh** patch làm tăng quyền. Xem diff, role subjects, GitOps change/ticket và production scope trước khi quy kết. Không để threshold 3 denied Secret requests che thao tác RBAC này.

### Bước 7. Dọn file đúng phạm vi

~~~bash
# Chỉ xóa đúng file lab, khi LAB_DIR đã được mktemp tạo.
printf 'Lab scratch: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/audit.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

Không dùng `rm -rf /tmp`, không xóa log stores thật. Nếu các biến shell không còn tồn tại, tự xác minh tên/path scratch trước khi dọn.

**PASS lab A** khi JSONL parse, duplicate không làm count thành 5, có đúng một alert với 4 unique attempts, single benign deny không phát burst, và high-impact RBAC action vẫn được đưa ra review độc lập. Nếu `jq` lỗi parse, không báo “no alerts = PASS”.

## 14. Lab B — bảo vệ dữ liệu log bằng schema allowlist

**Mục tiêu:** Kiểm thử dữ liệu nhạy cảm giả lập và xử lý bản ghi trùng lặp mà không truy cập hệ thống thật.

**Điều kiện:** Bash, `jq`, quyền tạo thư mục scratch local. Chuỗi `DEMO_INVALID_NOT_A_SECRET` và email `example.invalid` đều là dữ liệu giả, tuyệt đối không thay bằng credentials thật.

### Bước 1. Tạo ba bản ghi giả

~~~bash
set -euo pipefail
LAB_DIR="$(mktemp -d /tmp/runtime-privacy-lab.XXXXXX)"
cd "$LAB_DIR"

cat > raw-app.jsonl <<'JSONL'
{"event_id":"evt-001","timestamp":"2026-12-14T05:00:00Z","service":"checkout-api","level":"WARN","event":"authentication_failed","request_id":"req-demo-1","error_code":"AUTH_DENIED","authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
{"event_id":"evt-001","timestamp":"2026-12-14T05:00:00Z","service":"checkout-api","level":"WARN","event":"authentication_failed","request_id":"req-demo-1","error_code":"AUTH_DENIED","authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
{"event_id":"evt-002","timestamp":"2026-12-14T05:00:30Z","service":"checkout-api","level":"INFO","event":"request_completed","request_id":"req-demo-2","error_code":null,"authorization":"Bearer DEMO_INVALID_NOT_A_SECRET","customer_email":"user@example.invalid","raw_body":"fake request payload"}
JSONL

jq -e . raw-app.jsonl >/dev/null
echo "PASS: synthetic JSONL parses"
~~~

### Bước 2. Chọn trường được phép, không sao chép payload thừa

~~~bash
jq -sc '
  unique_by(.event_id)
  | .[]
  | {timestamp, service, level, event, request_id, error_code}
' raw-app.jsonl > safe-app.jsonl

cat safe-app.jsonl
~~~

**Kỳ vọng:** Có hai records; `authorization`, `customer_email` và `raw_body` không được đưa vào file sau xử lý. `unique_by(.event_id)` chỉ là minh họa khi ID thật sự ổn định và có provenance; nếu app/attacker tự chọn ID, bộ lọc phải có thêm nguồn tin cậy.

### Bước 3. Positive và negative tests

~~~bash
test "$(wc -l < safe-app.jsonl | tr -d ' ')" -eq 2
test "$(jq -sc 'map(select(.event == "authentication_failed")) | length' \
  safe-app.jsonl)" -eq 1

if grep -Eiq 'DEMO_INVALID_NOT_A_SECRET|user@example\.invalid|authorization|raw_body|customer_email' \
  safe-app.jsonl; then
  echo "FAIL: output contains a sensitive test field" >&2
  exit 1
fi

if ! grep -Fq 'DEMO_INVALID_NOT_A_SECRET' raw-app.jsonl; then
  echo "FAIL: negative test setup contains no synthetic secret" >&2
  exit 1
fi
echo "PASS: safe output retains useful events without fake credentials"
~~~

**Kỳ vọng:** File raw chứa token giả để test có ý nghĩa, output an toàn vẫn chứa một auth failure và một request completed, không chứa token/email/body. Để dùng production cần thêm **JSON schema validation cho tất cả records**, field length, type constraints và tests cho untrusted values còn nằm trong `request_id`/`event`.

### Bước 4. Thảo luận giới hạn privacy

Sanitize ở collector chỉ bảo vệ **sink sau collector**, không tự làm dữ liệu trong `stdout`, CRI log files, buffers, debug exports hoặc backups biến mất. Ứng dụng nên **không phát secrets ngay từ đầu**. Nếu log injection chứa newline/control characters, structured logging phải escape dữ liệu và collector phải phân biệt metadata từ kubelet/API với fields do app tự khai.

### Bước 5. Cleanup

~~~bash
printf 'Scratch directory: %s\n' "$LAB_DIR"
rm -f "$LAB_DIR/raw-app.jsonl" "$LAB_DIR/safe-app.jsonl"
cd /tmp
rmdir "$LAB_DIR"
~~~

**PASS lab B:** Hai records sau dedup, không còn test token/email/raw body, schema còn đủ cho triage. Không lấy dữ liệu thật để tăng “độ chân thực” của bài test.

## 15. Lab C — Docker: gom heartbeat noise mà vẫn giữ cảnh báo giả lập

**Mục tiêu:** Nhận thấy 20 heartbeat INFO có thể lớn hơn 4 log WARN nhưng không nên page nhiều hơn. Tạo một container non-root không có mạng và không có host mounts, xuất các dòng JSON vô hại, sau đó lọc, thống kê và gom thành một finding.

**Điều kiện:** Docker Engine/CLI trên máy sandbox được phê duyệt, Bash, `jq`, quyền tải `busybox:1.36`. Production cần pin digest đã xác minh; tag ở đây chỉ phục vụ lab. **Kiểm Docker context trước** vì Docker CLI có thể trỏ tới daemon ở máy khác.

### Bước 1. Xác nhận context

~~~bash
docker context show
docker version
command -v jq

# CHỈ TIẾP TỤC nếu daemon thuộc máy/sandbox mà bạn sở hữu.
docker pull busybox:1.36
LAB_CONTAINER="runtime-noise-training-$(date +%s)"
SCRATCH="$(mktemp -d /tmp/docker-noise-lab.XXXXXX)"
~~~

Không dùng Docker daemon production, không thay logging driver của daemon, không mount container runtime socket và không bật privileged.

### Bước 2. Tạo process ghi log được kiểm soát

~~~bash
docker create \
  --name "$LAB_CONTAINER" \
  --network none \
  --read-only \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  busybox:1.36 sh -ec '
    i=0
    while [ "$i" -lt 20 ]; do
      printf "{\"level\":\"INFO\",\"event\":\"heartbeat\",\"seq\":%s}\n" "$i"
      i=$((i + 1))
    done

    j=1
    while [ "$j" -le 4 ]; do
      printf "{\"level\":\"WARN\",\"event\":\"synthetic_denied\",\"seq\":%s}\n" "$j"
      j=$((j + 1))
    done
  '

docker start -a "$LAB_CONTAINER"
test "$(docker inspect "$LAB_CONTAINER" --format '{{.State.ExitCode}}')" = "0"
docker logs "$LAB_CONTAINER" > "$SCRATCH/app.jsonl"
~~~

**Kỳ vọng:** Một container exited với exit code 0; log có 20 INFO heartbeats và 4 WARN **được app tự tạo**. Dòng `synthetic_denied` **không phải** Kubernetes RBAC/PSA deny hoặc host security alert; đó là chuỗi thử parser.

### Bước 3. Đếm volume và nhận diện signal

~~~bash
jq -e . "$SCRATCH/app.jsonl" >/dev/null

jq -sc '
  group_by(.event)
  | map({event: .[0].event, records: length})
' "$SCRATCH/app.jsonl"

test "$(jq -sc 'map(select(.event == "heartbeat")) | length' \
  "$SCRATCH/app.jsonl")" -eq 20
test "$(jq -sc 'map(select(.event == "synthetic_denied")) | length' \
  "$SCRATCH/app.jsonl")" -eq 4
~~~

**Kỳ vọng:** Đúng 24 records, trong đó 20 heartbeat và 4 denied giả lập. Nếu app/driver ghi thiếu logs do rotation hoặc không cho `docker logs` đọc stream, **không** kết luận bộ lọc đã loại bỏ noise: đó là vấn đề delivery cần kiểm.

### Bước 4. Gom bốn event thành một finding

~~~bash
FINDING="$(
  jq -sc '
    map(select(.event == "synthetic_denied"))
    | if length >= 3 then
        {
          rule: "TRAINING_SYNTHETIC_DENY_BURST",
          count: length,
          severity: "TEST_ONLY",
          source: "application_stdout"
        }
      else
        empty
      end
  ' "$SCRATCH/app.jsonl"
)"

printf '%s\n' "$FINDING" | jq .
printf '%s\n' "$FINDING" | jq -e '
  select(
    .rule == "TRAINING_SYNTHETIC_DENY_BURST"
    and .count == 4
    and .source == "application_stdout"
  )
' >/dev/null

echo "PASS: 4 synthetic WARN events -> 1 grouped finding"
~~~

**Ý nghĩa:** 20 heartbeats không tạo page, 4 events giả lập gom thành một finding, nhưng **raw event count vẫn được giữ**. Trong production, một detector về **API Secret access** phải lấy dữ liệu từ **API audit thật**, không được tin chỉ vì app tự in `synthetic_denied` hay `"status_code":403`.

### Bước 5. Quan sát vòng đời (tùy chọn)

~~~bash
docker inspect "$LAB_CONTAINER" \
  --format 'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}}'
~~~

Docker lifecycle/events và app stdout là hai nguồn khác nhau. `docker inspect` nói trạng thái/exit code chứ không xác thực thông điệp app. `docker logs` phụ thuộc logging driver và retention; không mặc định nó là SIEM lịch sử.

### Bước 6. Dọn đúng tài nguyên tạo bởi lab

~~~bash
docker rm "$LAB_CONTAINER"
rm -f "$SCRATCH/app.jsonl"
rmdir "$SCRATCH"
~~~

Không dùng `docker system prune`, không xóa các containers/images khác và không đổi Docker daemon configuration.

**PASS lab C:** Container hardened chạy không cần network/host mounts; stdout đọc lại được, counts 20/4, rule trả một finding `TEST_ONLY`. Đừng đưa finding đó vào kênh incident production.

## 16. Lab D — kind: so sánh admission deny, Pod Events và log có thực

**Mục tiêu:** Đảm bảo Pod có baseline bảo mật được nhận, manifest `privileged` và `hostPath` bị PSA Restricted **từ chối khi server-side dry-run**, và phân biệt bằng chứng client nhận được với dữ liệu audit backend thực sự. Không tạo Pod đặc quyền.

**Điều kiện:** `kind`, Docker/container engine được kind hỗ trợ, `kubectl`, Bash/WSL/Linux, quyền tạo cluster local. Không dùng Kubernetes context production, không mở/tắt audit policy control plane hay cấu hình webhook trên cluster thật.

### Bước 1. Tạo cluster sandbox riêng

~~~bash
set -euo pipefail
LAB_CLUSTER="alert-tuning-lesson"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: kind cluster already exists; choose another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

**Quy tắc:** `kind create cluster` có thể đổi kubeconfig current context. Giữ `--context "$CTX"` trên **tất cả** lệnh Kubernetes sau bước này. Nếu node không Ready hoặc API server thiếu kết nối, dừng/điều tra trước khi đánh giá deny tests.

### Bước 2. Bật Pod Security Admission Restricted ở namespace lab

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: alert-tuning-sandbox
  labels:
    owner: alert-tuning-lesson
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace alert-tuning-sandbox --show-labels
~~~

Đây là thay đổi **chỉ trong cluster kind riêng**. Trên production, việc sửa `pod-security.kubernetes.io/enforce` cần RBAC, change approval và kiểm tác động triển khai.

### Bước 3. Positive test: Pod ít quyền hợp lệ

~~~bash
cat > allowed.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: safe-logger
  namespace: alert-tuning-sandbox
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: logger
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          echo '{"source":"app","event":"started","level":"INFO"}'
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply --dry-run=server -f allowed.yaml
kubectl --context "$CTX" apply -f allowed.yaml
kubectl --context "$CTX" -n alert-tuning-sandbox wait \
  --for=condition=Ready pod/safe-logger --timeout=180s
kubectl --context "$CTX" -n alert-tuning-sandbox logs \
  safe-logger -c logger --tail=20
~~~

**Kỳ vọng:** Server dry-run chấp nhận, Pod Ready và app log `started` xuất hiện nếu image pull và runtime thành công. Không có log do image pull failure **không** chứng minh PSA chặn; dùng Pod Events/CRI diagnostics để tách nguyên nhân.

### Bước 4. Negative test: privileged Pod, chỉ server-side dry-run

~~~bash
cat > forbidden-privileged.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: alert-tuning-sandbox
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
YAML

if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f forbidden-privileged.yaml 2>&1)"; then
  echo "FAIL: server accepted forbidden privileged configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'PodSecurity.*privileged'; then
    echo "PASS: admission denied privileged Pod for expected reason"
  else
    echo "FAIL: rejection did not show expected PSA violation" >&2
    exit 1
  fi
fi
~~~

**Đúng điều kiện PASS:** API server đã nhận request và trả **PodSecurity privileged violation**. Lỗi RBAC, context, network, YAML parse hoặc apiserver không hỗ trợ dry-run **không được tính** là security deny PASS. Không chạy `kubectl apply -f forbidden-privileged.yaml` thường.

### Bước 5. Negative test: hostPath dù mount read-only

~~~bash
cat > forbidden-hostpath.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-hostpath
  namespace: alert-tuning-sandbox
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: hostlogs
          mountPath: /hostlogs
          readOnly: true
  volumes:
    - name: hostlogs
      hostPath:
        path: /var/log
        type: Directory
YAML

# CẤM apply thực; chỉ server-side dry-run:
if output="$(kubectl --context "$CTX" apply --dry-run=server \
  -f forbidden-hostpath.yaml 2>&1)"; then
  echo "FAIL: server accepted hostPath configuration" >&2
  exit 1
else
  printf '%s\n' "$output"
  if printf '%s\n' "$output" | grep -Eqi 'PodSecurity.*hostPath'; then
    echo "PASS: PSA rejected hostPath even when mount readOnly=true"
  else
    echo "FAIL: missing expected hostPath policy reason" >&2
    exit 1
  fi
fi
~~~

**Ý nghĩa:** PSS Baseline/Restricted hạn hostPath; `readOnly: true` không phải ngoại lệ. Log collector thật có thể cần host logs qua giải pháp platform đã duyệt, nhưng app thường không được phép gắn hostPath.

### Bước 6. Đối chiếu các nguồn bằng chứng

~~~bash
kubectl --context "$CTX" -n alert-tuning-sandbox get pods -o wide
kubectl --context "$CTX" -n alert-tuning-sandbox get events \
  --sort-by=.lastTimestamp
kubectl --context "$CTX" -n alert-tuning-sandbox describe pod safe-logger
~~~

**Điều được chứng minh:**

- App output của `safe-logger` hiển thị trong `kubectl logs`.
- Pod Events có thể mô tả scheduling/pulling/start của Pod hợp lệ (nếu còn TTL).
- Bằng chứng **admission denied** của hai manifest nguy hiểm nằm ở **API response của dry-run**.
- Hai Pod bị từ chối **không tồn tại** để kubelet tạo process; thiếu app logs/Events của chúng là bình thường.

**Điều chưa được chứng minh:** Cluster kind này đã bật/persisted Kubernetes API audit logs hoặc một SIEM alert thật đã fire. PSA `audit` namespace label **không tự tạo** một backend audit có retention. Muốn test end-to-end, platform phải cung cấp audit backend/sink đã bật, collector health và quyền xem kết quả — nằm ngoài lab.

### Bước 7. Dọn cluster đúng tên

~~~bash
kind delete cluster --name alert-tuning-lesson
~~~

Không dùng `kubectl delete pods --all -A`, không xóa audit policy của cluster khác, không dùng `docker system prune`.

**PASS lab D:** Positive Pod được nhận, hai negative dry-runs bị từ chối **đúng lý do**, có sự phân biệt bằng chứng app/Events/admission response, và không khẳng định sai rằng đã thử SIEM end-to-end.

## 17. Lab E — kiểm toán độ phủ monitoring chỉ đọc trên Kubernetes được cấp quyền

**Mục tiêu:** Tạo bảng “nhìn thấy gì / chưa biết gì” trong namespace được giao, kiểm quyền đọc Pods/logs/Events, trạng thái Pod, restart và xác minh **người trực có nguồn evidence thật**. Không thay audit policy, không chạy DaemonSet agent hoặc đọc Secrets.

**Điều kiện:** Kubernetes context đã được platform owner phê duyệt, `kubectl` và `jq`. Nếu chỉ có quyền namespace-level, không dùng `-A` hoặc xin cluster-admin chỉ để kiểm.

### Bước 1. Xác nhận context và RBAC

~~~bash
kubectl config current-context
NS="APPROVED_NAMESPACE"

kubectl auth can-i list pods -n "$NS"
kubectl auth can-i get pods/log -n "$NS"
kubectl auth can-i list events -n "$NS"
kubectl auth can-i create pods/exec -n "$NS"
kubectl auth can-i get secrets -n "$NS"
~~~

`no` cho `get secrets` hoặc `pods/exec` có thể là **điều mong muốn theo least privilege**. Nếu lệnh list/get trả `no`, ghi lại giới hạn và **không** tự nâng quyền.

### Bước 2. Quan sát Pod/Events trong phạm vi được phép

~~~bash
kubectl get pods -n "$NS" -o wide
kubectl get events -n "$NS" --sort-by=.lastTimestamp

# Chỉ chọn một Pod thuộc namespace được phê duyệt:
POD="APPROVED_POD_NAME"
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    namespace: .metadata.namespace,
    name: .metadata.name,
    uid: .metadata.uid,
    node: .spec.nodeName,
    phase: .status.phase,
    containerStatuses: [
      .status.containerStatuses[]? |
      {name, containerID, restartCount, state, lastState}
    ]
  }'
~~~

`Pod UID` giúp phân biệt đời Pod khi recreate; `restartCount`/`lastState` giúp tìm crash, nhưng chúng không ghi lại business reason của mọi request và không thay host kernel logs.

### Bước 3. Xem logs mà không xuất token

~~~bash
CONTAINER="APPROVED_CONTAINER"
kubectl logs -n "$NS" "$POD" -c "$CONTAINER" \
  --since=10m --tail=50 --timestamps
~~~

Chỉ chạy khi đã có `get pods/log` và bạn biết logs không chứa dữ liệu cần xử lý đặc biệt. Nếu thấy token/PII trong output, **không copy vào chat/ticket công khai**; áp incident privacy/credential procedure.

### Bước 4. Đánh giá API audit qua kênh được quản trị

Kubernetes audit thường nằm ở **control-plane backend/SIEM/cloud logging** mà namespace user không có quyền đọc trực tiếp. Không có lệnh `kubectl get auditlogs` chung cho mọi cluster. Nhờ platform/Security cung cấp evidence:

1. API audit có được bật cho cluster, resource/stages nào được policy ghi?
2. Audit backend có records mới nhất và ingestion lag hiện tại bao nhiêu?
3. Có metadata record của một API request đã biết và được phép kiểm không?
4. Các trường principal, verb, objectRef, status/`auditID` có trong log đã redacted không?
5. Có alert cho loss/lag/disable audit sink hoặc policy drift không?

Nếu thiếu quyền hoặc audit chưa bật, đánh dấu **NOT VERIFIED / COVERAGE GAP**, không tự tạo record giả hoặc kết luận nguồn không có hành vi bất thường.

### Bước 5. Bảng bằng chứng

| Nguồn | Được phép xem? | Thấy record trong window? | Coverage gap/next action |
| --- | --- | --- | --- |
| App/container stdout | yes/no | yes/no/not tested | Pod UID, container, retention |
| Kubernetes Events | yes/no | yes/no/not tested | TTL, reason, watch/export |
| Pod status/restarts | yes/no | yes/no/not tested | Node, lastState, owner |
| Runtime/kubelet logs | Theo platform | yes/no/not tested | Node-agent access, retention |
| Host/kernel/LSM | Theo platform | yes/no/not tested | Sensor coverage/guest visibility |
| API audit | Theo Security/platform | yes/no/not tested | Policy levels/stages, sink health |
| SIEM detection alerts | Theo on-call role | yes/no/not tested | Rule version/owner/suppression |

**PASS lab E:** Có bảng nguồn và giới hạn quan sát; không chỉnh cluster; không đọc Secret; hiểu rõ một nguồn không thấy records khác với nguồn **chưa được phép hoặc chưa được cấu hình**.

## 18. Ba tình huống incident: tuning đúng là giữ khả năng phản ứng

### 18.1. Tình huống A — sau deploy có hàng nghìn cảnh báo Secret denied

**Dữ kiện giả lập:**

~~~text
04:00  GitOps deploy service release 2.1
04:01  API audit: SA billing-reader get/list secrets -> 403 (repeated)
04:01  Alert manager: 120 pages in first 2 minutes
04:02  Application logs: cannot load optional Secret for feature flag
04:03  Dashboard: HTTP 200 rate normal, no user-visible outage
04:04  On-call creates incident ticket and checks RBAC change history
~~~

**Cách triage:**

1. Xác nhận bản ghi từ API audit chứ không phải chuỗi giả do app log; kiểm unique auditIDs, resource, principal, `responseStatus`.
2. Kiểm service owner, image digest, deployment version, Secret reference và RBAC/service account; xem có cấu hình sai sau release không.
3. Kiểm số Secret targets bị thử, số principals, có request **2xx** thành công hoặc dấu hiệu bất thường ngoài ứng dụng không.
4. Giảm 120 pages thành **một incident/grouped finding** với count, first/last, unique targets; tránh 120 cuộc gọi cho cùng nguyên nhân.
5. Sửa thiếu quyền theo nguyên tắc tối thiểu **nếu workload thật sự cần Secret**; không cấp quyền `list secrets` toàn namespace chỉ để dừng 403.
6. Sau remediation, chạy regression tests để chứng minh rule vẫn phát hiện SA khác bị lạm dụng, và kiểm exception đã hết hạn.

**Không làm:** Suppress mọi Secret API denial trong namespace hoặc dùng `RequestResponse` để lưu token. **Kết luận còn mở:** Việc deployment sai quyền có thể gây noise, nhưng phải rà successful access/other actors trước khi tuyên bố không có sự cố an ninh.

### 18.2. Tình huống B — dashboard bỗng “sạch” sau khi nâng cấp collector

**Dữ kiện giả lập:**

~~~text
08:00  Node agent rollout v3 begins
08:02  Security findings drop from 50/hour to 0/hour
08:04  SIEM parser errors increase; queue flush lag 12 minutes
08:06  Kubernetes Events still show running Pods and new rollouts
08:10  No API audit records indexed for 8 minutes on one cluster
~~~

**Nguy cơ:** Một người nhìn dashboard có thể kết luận hệ thống đỡ rủi ro, nhưng sự thật là một số sources đang mất. Cần:

- Kiểm heartbeat của mỗi source cluster/node, collector queue size/drops, parse failure rate, sink auth/network/certificate.
- Kiểm pipeline version và schema changes, thử query một record được biết là đã xảy ra bằng kênh hợp lệ.
- Bật **coverage alert**, đánh dấu timeframe `unknown` và cân nhắc tạm giảm rủi ro bằng enforcement/admission chính sách hiện hữu.
- Rollback collector/parser theo change process và kiểm ingestion/backfill nếu backend hỗ trợ.
- Không giả lập dữ liệu lịch sử để “lấp” khoảng thiếu rồi báo coverage PASS.

**Kết luận đúng:** Dữ liệu telemetry bị thiếu. Cho tới khi kiểm nguồn và đối chiếu, **không biết** hành vi nào xảy ra trong vùng blind spot.

### 18.3. Tình huống C — log có token, alert gửi qua chat

**Dữ kiện giả lập:** Ứng dụng ghi `Authorization: Bearer ...` vào exception log; một SIEM rule sao chép nguyên log body vào channel công khai và ticket.

**Hành động:**

1. Xem credential có thể đã lộ cho những người có quyền xem channel/ticket/sink, không chỉ người sở hữu ứng dụng.
2. Thu hồi/rotate credential và downstream sessions theo owner/IAM, xác định thời gian token còn hiệu lực.
3. Giới hạn quyền xem logs/notifications, điều tra exports/archives, redaction/purge theo quy trình.
4. Sửa app logger để không phát header, thay rule output bằng **allowlisted metadata**, thêm CI/unit test phát hiện sample token giả.
5. Kiểm các source logs/buffers khác và chứng minh sau fix không có credential raw mới.

**Không làm:** Chỉ xóa tin nhắn trên chat rồi coi Secret đã an toàn; không đưa token thật vào regression test.

### 18.4. Tình huống D — Pod privileged xuất hiện đúng lúc giảm số PSA denies

**Dữ kiện giả lập:** Một namespace bị đổi `enforce=restricted` sang `enforce=privileged`, số denied Pods giảm mạnh, một Pod mới được tạo với hostPath.

**Mối liên hệ cần chứng minh:**

- API audit và GitOps diff cho actor/time/approval của thay đổi namespace.
- Live PodSpec chứng minh Pod privileged/hostPath và Node placement.
- Host/runtime evidence và identity/CSI/Secrets để xác định blast radius.
- Admission policy drift và nguồn phát hiện privileged Pod đã hoạt động hay chưa.

**Response:** Theo runbook Security/SRE, xem xét isolate workload/node và thu hồi quyền, khôi phục namespace enforcement, patch controller template và điều tra activity trong cửa sổ bị nới policy. Không chỉ tăng threshold của PSA deny detector để giảm noise.

## 19. Bảo đảm chất lượng alert trong vận hành hàng ngày

### 19.1. Mỗi alert cần ba liên kết

1. **Đến nguồn:** Raw/sanitized evidence có provenance, timestamps, query/filters và độ trễ ingestion.
2. **Đến chủ sở hữu:** App/platform/Security team, runbook và escalation contact, time-to-ack target.
3. **Đến quyết định:** Disposition (TP/FP/unknown/duplicate), remediation/exception ticket và rule change khi cần.

Một alert không có source evidence link hoặc owner nên được xử lý như **detection engineering debt**, không tăng severity chỉ để ai đó chú ý.

### 19.2. Mẫu alert payload đã hạn dữ liệu

~~~json
{
  "rule_id": "K8S_SECRET_DENIED_BURST",
  "rule_version": "1.2.0",
  "severity": "MEDIUM",
  "confidence": "requires-triage",
  "cluster_id": "training",
  "namespace": "demo",
  "principal": "system:serviceaccount:demo:untrusted",
  "distinct_attempts": 4,
  "first_seen": "2026-12-14T04:00:00Z",
  "last_seen": "2026-12-14T04:02:10Z",
  "source_type": "kubernetes_api_audit",
  "runbook_id": "IR-K8S-SECRET-DENY",
  "details": "Open restricted SIEM case viewer; no credentials embedded.",
  "evidence_classification": "internal-restricted",
  "synthetic": true
}
~~~

Đây là payload minh họa, không phải dữ liệu thực. Không thêm `requestObject`/`responseObject`, token, email khách hàng, full headers hay command line chứa secrets. Trong hệ thống thật, evidence URI có thể được truyền riêng qua hệ thống permissioned; không tạo URL chứa bearer token làm link.

### 19.3. Đánh giá alert quality theo ca

| Tín hiệu | Câu hỏi người trực cần trả lời |
| --- | --- |
| Số alert cùng rule tăng đột biến | Real campaign, deploy regression, duplicate ingestion hay parser bug? |
| Số alert tụt gần 0 | Security tốt hơn hay sensor/route/source đang mất? |
| Một principal xuất hiện ở nhiều namespaces | Role change, copied token, expected controller hay correlation sai? |
| Một namespace có 100 denies | 100 unique API requests hay một request replay 100 lần? |
| Cùng error code nhưng Pod UID khác | Rollout sinh Pod mới, cùng regression hay nhiều sự cố? |
| Pager storm lúc maintenance | Có approved window/owner/expiry hay rule bị wildcard suppress? |
| Alert tới nhóm không liên quan | Entity ownership mapping, escalation policy hoặc source metadata sai? |
| Feedback gần như toàn “unknown” | Thiếu data source/runbook hay detector chưa đủ specific? |

### 19.4. Xử lý rule regression

Khi sửa rule làm giảm TP, tăng FP hoặc lộ field nhạy cảm:

1. Rollback phiên bản rule đã được peer review theo change process.
2. Bảo toàn event stream cần thiết theo retention; không xóa evidence để dashboard trở về số cũ.
3. Bổ sung input lỗi vào bộ synthetic/golden tests với dữ liệu đã sanitize.
4. Kiểm mọi cluster/namespace/tenant dùng cùng rule; một thay đổi shared policy có thể có phạm vi rộng.
5. Cập nhật owner, runbook, false-negative hypothesis và monitoring của chính detection pipeline.

## 20. Checklist nghiệm thu cảnh báo và bảo vệ dữ liệu log

| Nhóm | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| Threat model | Rule mô tả actor, action, risk và tài sản | Detection spec được duyệt |
| Data source | Audit/CRI/host/LSM/Events đúng cho câu hỏi | Schema/provenance inventory |
| Audit coverage | Policy/backend thật sự có resource, stage và retention | Verified control-plane evidence |
| Identity | Principal/Pod UID/container ID được map đúng | Enriched samples + source agreement |
| Time | UTC event/ingest timestamps, clock skew/late arrivals | Pipeline timing tests |
| Schema | Required fields/types được validate, parse errors được cảnh báo | Unit tests + error-rate dashboard |
| Dedup | Same auditID/stage không nhân đôi requests | Replay regression test |
| Aggregation | Counts, unique actors/targets và first/last seen giữ lại | Grouping test |
| Threshold | Phù hợp risk, không che high-impact single event | Positive/negative test matrix |
| Windows | Sliding/tumbling semantics, late data/edge handling rõ | Boundary test, replay |
| Baseline | Có owner/context, chống drift và baseline poisoning | Versioned config/review |
| Exceptions | Scope hẹp, phê duyệt, TTL và hit count | Suppression inventory |
| Severity | Theo impact/confidence/time sensitivity | Routing table, cases |
| Runbook | Đủ câu hỏi/evidence/next actions | Tabletop/on-call drill |
| Precision | Phân loại TP/FP dựa trên mẫu thật | Analyst feedback sample count |
| Missed incidents | Có hunting/IR path để phát hiện FN | Postmortems và regression cases |
| Health alerts | Có collector/sink lag, dropped, parser errors, gaps | Synthetic heartbeat/health alarms |
| Sensitive values | Không có raw token/password/body/PII trái policy | Redaction/secret scanning tests |
| SIEM access | Log reader không mặc định get Secrets/cluster-admin | RBAC/ABAC reviews |
| Notifications | Không copy log bodies chứa credential ra chat/email | Alert template review |
| Storage | Encryption, retention, deletion, archive/legal hold | Policies + access/deletion audit |
| Provenance | Audit change log và evidence collection provenance | Case metadata + source refs |
| Policy controls | Rule disable/silence/change có audit và approval | GitOps/alert-manager access review |
| Runtime enforcement | Admission/RBAC/network/security contexts vẫn enforce | Policy negative tests |
| Response | Có isolate/rotate/restore/escalation theo playbook | Incident drill/report |

**Tiêu chí đạt bài:** Người học giải thích được vì sao không thể tối ưu chỉ theo số lượng alerts; viết ít nhất một detector có positive/negative tests, phân biệt duplicate với unique action, bảo đảm dữ liệu nhật ký sau xử lý không còn token giả, và trình bày được giới hạn coverage của các nguồn runtime/API audit.

## 21. Câu hỏi tự đánh giá và bài tập tình huống

### 21.1. Câu hỏi kiến thức

**Câu 1.** Vì sao giảm từ 500 alerts/ngày xuống 10 alerts/ngày chưa chắc đã là cải tiến?

**Câu 2.** Phân biệt **event**, **finding**, **alert** và **incident** bằng một ví dụ ServiceAccount bị deny khi truy cập Secret.

**Câu 3.** `Precision` và `recall` tính thế nào? Tại sao không tự báo recall nếu chưa biết missed incidents?

**Câu 4.** Một request Kubernetes API bị ingest năm lần vì collector retry. Có thể coi đó là năm lần `get secrets` không?

**Câu 5.** Group key thích hợp cho repeated Secret API denies từ một principal là gì?

**Câu 6.** Vì sao nhóm theo `auditID` có thể làm một alert cho mỗi request thay vì gom một burst?

**Câu 7.** Khi chọn window 5 phút, event time khác ingest time thế nào?

**Câu 8.** Khi một Pod `CrashLoopBackOff`, có thể dùng application logs thay API audit không?

**Câu 9.** Vì sao một `pods/exec` API audit record không phải transcript lệnh shell bên trong?

**Câu 10.** Một Kubernetes Event `BackOff` có chứng minh actor nào vừa đổi RoleBinding không?

**Câu 11.** Những sự kiện nào cần detector có thể kích hoạt bởi **một lần thay đổi** thay vì đếm hàng chục lần?

**Câu 12.** Tại sao `readOnlyRootFilesystem: true` và PSA không thay cho log redaction?

**Câu 13.** Một service owner muốn tắt Secret deny detector cho toàn namespace vì 20.000 alerts. Cách xử lý ít rủi ro hơn?

**Câu 14.** Khi dashboard security về 0 sau upgrade collector, cần kiểm gì trước khi kết luận không có tấn công?

**Câu 15.** Vì sao `RequestResponse` trong Kubernetes audit có thể nguy hiểm với Secret objects?

**Câu 16.** Cấp `get pods/log` có thể làm lộ Secrets gián tiếp không?

**Câu 17.** Plain hash của email có đủ làm dữ liệu ẩn danh tuyệt đối không?

**Câu 18.** Nên xử lý thế nào khi một JWT thật đã xuất hiện trong log và notification?

**Câu 19.** Một rule chỉ kiểm `stderr contains ERROR` có đủ để phát hiện Kubernetes RBAC escalation không?

**Câu 20.** Vì sao chỉ bật `pod-security.kubernetes.io/audit=restricted` không chứng minh audit backend đã hoạt động?

**Câu 21.** Docker stdout log có bằng chứng giống Kubernetes API audit không?

**Câu 22.** Khi container bị exit 137, có thể khẳng định chắc là OOM kill không?

**Câu 23.** Vì sao một notification có evidence link được cấp quyền thường tốt hơn copy raw logs vào chat?

**Câu 24.** Một suppression có `expires_at` sẽ giúp điều gì và vẫn cần kiểm gì?

**Câu 25.** Với app logs và host LSM logs cùng lúc, khóa identity nào giúp xác định có phải cùng một Pod?

**Câu 26.** Vì sao một alert detector tốt phải có **data source health alert** song song?

### 21.2. Đáp án gợi ý

1. Có thể nó đã suppress true positives hoặc mất nguồn log. Phải so TP/FP, missed detections, coverage và on-call burden.
2. API request `get secrets` → 403 là event; 4 denies cùng SA trong 5 phút tạo finding; routed finding thành alert; analyst xác minh token compromise thì mở incident.
3. `Precision=TP/(TP+FP)`, `Recall=TP/(TP+FN)`. FN khó biết nếu không có ground truth độc lập.
4. **Không.** Dedup theo `auditID` + stage hoặc source identity phù hợp, giữ raw ingestion count riêng.
5. Cluster + authenticated principal + namespace + action/resource, và khi cần thêm target class.
6. `auditID` thường khác nhau cho mỗi API request; group theo nó tạo một nhóm cho một request.
7. Event time là lúc API/action xảy ra; ingest time là lúc collector/SIEM nhận. Late events có thể rơi vào window sai nếu không xử lý.
8. App logs giúp tìm nguyên nhân process; Pod Events/CRI/kubelet/cgroup metrics hỗ trợ, API audit tìm API actors/changes nếu có; không nguồn nào hoàn toàn thay nguồn khác.
9. Audit ghi request mở subresource, không tự capture mọi lệnh interactive đã gõ trong session.
10. Không. Kubernetes Event mô tả trạng thái vận hành; thay RoleBinding cần API audit/RBAC/GitOps evidence.
11. RBAC privilege grant, PSA downgrade, creation privileged Pod ngoài exception, thay audit policies hoặc vô hiệu sensor trên vùng critical.
12. Hai control bảo vệ execution/admission; app vẫn có thể vô tình in token/PII vào stdout rồi collector phân phối.
13. Phân biệt duplicate và unique attempts, khoanh đúng SA/namespace/action/maintenance, gộp notifications, sửa RBAC/app, giữ rule cho actor khác và TTL exceptions.
14. Check collector heartbeat, queues/drops, parser, sink auth, audit policy, test record, query permissions và ingestion delay.
15. Có thể lưu raw request/response object bodies gồm giá trị Secret/token, tạo kho credentials trong SIEM/archives.
16. Có. App có thể log nhầm token; reader của `pods/log` đọc output đó dù không có `get secrets`.
17. Không. Email/ID có entropy thấp có thể bị dictionary attack; keyed HMAC/tokenization cũng cần policy và bảo vệ mapping/keys.
18. Xử lý như credential exposure, rotate/revoke, kiểm access/copies/archives/exports, hạn viewing, sửa source/sink/alert template và thêm tests.
19. Không. API actor/RoleBinding changes nằm ở API audit/GitOps, không được chứng minh bằng app stderr.
20. PSA audit mode gắn annotations/violation thông qua admission behavior; cần audit policy/backend/sink hoạt động và có quyền xem thì mới có records.
21. Không. Docker stdout là thông điệp process tự in, API audit là metadata do API server ghi về requests theo audit policy.
22. Không. 137 thường liên quan SIGKILL nhưng phải kiểm `OOMKilled`/lastState, cgroup/node/kubelet evidence.
23. Giảm rò credential/PII, bảo tồn access controls và cho phép SIEM audit người đọc.
24. Ngăn exception tồn tại vô hạn; vẫn cần approval, scope hẹp, hit count, owner, expiry review và regression tests.
25. Pod UID + container ID/cgroup metadata từ collector/kubelet, cluster/node provenance và thời gian. Chỉ Pod name/IP là yếu.
26. Nếu source mất, detector im lặng mặc dù rủi ro còn; health alert giúp nhìn thấy vùng blind spot.

### 21.3. Bài tập tình huống không có đáp án tuyệt đối

Một nhóm vận hành nộp báo cáo như sau:

~~~text
Context: cluster payment-prod, namespace billing
03:00:00  GitOps rollout updated deployment image
03:00:10  Kubelet: Pod billing-api-... Ready
03:01:00  App logs: auth header accidentally printed in exception
03:02:00  Security alert: 75 denied Secret API requests
03:02:01  SIEM pipeline: one audit record replayed 50 times
03:03:00  Alert manager: broad silence on all namespace=billing
03:04:00  API audit: another principal patched a clusterrolebinding -> 200
03:05:00  Collector health: one Node has 7-minute lag
03:06:00  Dashboard: zero active security alerts
~~~

Hãy trả lời bằng một incident note:

1. Có bao nhiêu **unique API requests** đã thật sự bị deny? Thông tin nào còn thiếu để tính chính xác?
2. Broad silence có rủi ro che sự kiện nào tại 03:04?
3. API response 200 của RBAC patch chứng minh điều gì, còn cần xem gì để biết có tăng quyền?
4. Ở 03:06 có thể tuyên bố tình hình an toàn không?
5. Nguồn nào là app privacy incident và hành động nào phải tiến hành ngoài tuning?
6. Nêu 3 thay đổi rule/pipeline giúp giảm noise mà **không** mất high-impact coverage.
7. Ghi rõ observed/inferred/unknown và đề xuất owner của từng việc.

**Đáp án định hướng:** 75 alerts chưa phải 75 API actions; cần `auditID`/stage và provenance để dedup, không thể suy unique count chỉ từ “một record replay 50 lần” nếu chưa biết phần còn lại có bị trùng không. Broad silence có thể che clusterrolebinding change; phải xem audit diff/approval, không quy kết ngay malicious từ HTTP 200. Dashboard trống khi có silence và source lag là **coverage uncertainty**, không an toàn. App làm lộ auth header cần credential rotation/privacy handling, không chỉ sửa detector. Có thể group theo actor+namespace, dedup auditID+stage, scope silence hẹp có expiry, tách high-impact RBAC rule và alert collector lag. App owner, SRE/log platform và Security/IAM phải có tasks riêng.

## 22. Tài liệu tham khảo và cách mở rộng thực hành

### Kubernetes audit, Events và container logging

- [Kubernetes — Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/): CRI stdout/stderr, node-level logging, kubelet log access/rotation và log collection.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit levels, stages, policy, log/webhook backend, request data sensitivity.
- [Kubernetes — Audit Configuration API](https://kubernetes.io/docs/reference/config-api/apiserver-audit.v1/): schema của `audit.k8s.io/v1` Policy/Event và các trường.
- [Kubernetes — Event API](https://kubernetes.io/docs/reference/kubernetes-api/cluster-resources/event-v1/): event metadata, reason, reporting source và đặc tính API.
- [Kubernetes — Debug Running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): Pod logs, status, Events và phân tầng chẩn đoán.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): container states, restart policy và Pod conditions.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): quyền `pods/log`, `pods/exec`, Secrets và API resources.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit và namespace policy labels.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): bảo vệ containers và hạn hostPath/privileged.
- [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/): tránh lộ credentials qua logs hoặc mounted resources.
- [kubectl logs — Reference](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): timestamps, previous, tail, since và container selection.

### Docker, observability và detection engineering

- [Docker — Container Logging](https://docs.docker.com/engine/logging/): Docker stdout/stderr, logging drivers, dual logging và rotation.
- [Docker — Container logs CLI](https://docs.docker.com/reference/cli/docker/container/logs/): truy vấn bản ghi container theo log driver.
- [Docker — System events CLI](https://docs.docker.com/reference/cli/docker/system/events/): lifecycle events, khác container output.
- [Docker — Daemon Logs](https://docs.docker.com/engine/daemon/logs/): log của Docker Engine service.
- [OpenTelemetry — Logs Data Model](https://opentelemetry.io/docs/specs/otel/logs/data-model/): event/observed timestamps, attributes, severity, trace linkage.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): đặt tên metadata ổn định cho service/runtime/logs.
- [Prometheus — Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/): grouping, routing, deduplication, silences và inhibition.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rule configuration, `for` và labels/annotations.
- [Falco — Runtime Security](https://falco.org/docs/): mô hình phát hiện hành vi runtime và lưu ý nguồn sensor.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): log security events, logging threats, sanitization và dữ liệu không nên log.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): vòng đời và phản ứng khi credential bị lộ.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): logging management và operational process.
- [jq — Manual](https://jqlang.org/manual/): parse JSONL, filtering, grouping và date conversion trong lab.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): cluster local để thử PSA mà không tác động production.

### Khi triển khai trên một nền tảng cụ thể

Trước khi áp dụng rule hoặc lệnh trong bài lên môi trường thực:

1. Kiểm Kubernetes/CRI/Docker/log collector/SIEM versions và trường dữ liệu hiện có. API audit config và sink của managed clusters có thể do cloud provider quản lý.
2. Xác minh **nguồn**: ai sinh event, fields đã được normalize thế nào, retention/rotation và ingestion loss có đo không.
3. Kiểm data protection law, contractual retention, incident response policy và phân quyền SIEM của tổ chức. Không tự chọn một thời hạn lưu dữ liệu toàn cục chỉ từ bài học.
4. Viết golden tests từ các sự cố đã sanitize và synthetic negatives; không đưa token/PII thật vào repository.
5. Giữ detection policy và security enforcement tách vai: admission/RBAC chặn hành vi, alert phát hiện/làm rõ/ứng phó, log protection bảo vệ chính dữ liệu quan sát.

---

**Điểm cốt lõi:** Điều chỉnh cảnh báo không phải “tắt bớt tiếng ồn bằng mọi giá”. Một hệ thống giám sát runtime tốt cần **nguồn dữ liệu đáng tin**, rule dựa trên threat model, dedup và grouping đúng identity, thresholds/window phù hợp risk, exceptions có owner và TTL, coverage-health alerts, cùng positive/negative regression tests. Đồng thời, **log và notification là dữ liệu nhạy cảm**: chỉ ghi trường thực cần, không lưu Secret/token/PII thừa, giới hạn RBAC, mã hóa và kiểm retention/exports. Kết quả tối ưu là **ít thông báo không cần thiết hơn mà vẫn nhận ra hành vi nguy hiểm và bảo toàn bằng chứng phục vụ response**, không phải dashboard luôn hiển thị số 0.










