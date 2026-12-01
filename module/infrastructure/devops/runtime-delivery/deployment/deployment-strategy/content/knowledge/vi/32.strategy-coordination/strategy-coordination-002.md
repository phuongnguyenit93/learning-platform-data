# Kết hợp Rolling Update với cờ tính năng để tách rủi ro hạ tầng và hành vi

## 1. Vì sao cần tách triển khai hạ tầng khỏi việc bật hành vi mới?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một bản phát hành ứng dụng thường chứa hai loại thay đổi:

- **Thay đổi hạ tầng/runtime:** image, binary, dependency, cấu hình process, resource request/limit, probe, network hoặc cách ứng dụng khởi động.
- **Thay đổi hành vi sản phẩm:** thuật toán mới, luồng checkout, API behavior, UI, rule nghiệp vụ hoặc cách ghi/đọc dữ liệu.

Nếu triển khai code mới đồng thời bật ngay toàn bộ hành vi mới, khi có lỗi sẽ khó xác định nguyên nhân thuộc runtime, cấu hình, dependency hay logic sản phẩm. Rolling Update có thể thay Pod thành công nhưng feature mới vẫn gây lỗi nghiệp vụ. Ngược lại, feature flag có thể tắt hành vi mới nhưng không thể sửa một image bị lỗi khởi động hoặc một dependency bị thiếu.

Kết hợp Rolling Update với feature flags giúp tách hai quyết định:

1. **Deploy:** đưa artifact mới lên cluster theo từng batch, kiểm tra Pod startup, readiness, resource và hạ tầng.
2. **Expose:** quyết định ai được dùng hành vi mới, ở thời điểm nào và với tỷ lệ bao nhiêu.

Có thể triển khai code mới lên toàn bộ Pod trong khi feature mới vẫn tắt. Sau khi hạ tầng ổn định, bật hành vi cho nội bộ, sau đó mở dần theo cohort hoặc phần trăm traffic. Nếu hành vi mới lỗi nhưng runtime vẫn ổn, tắt flag để quay về behavior cũ mà không cần rollback image. Nếu image hoặc runtime lỗi, dùng Kubernetes rollback để khôi phục revision trước.

Hai cơ chế bổ sung cho nhau nhưng không thay thế nhau. Rolling Update điều phối phiên bản Pod. Feature flag điều khiển code path hoặc exposure ở runtime. Flag không thể cứu một Pod không khởi động; rollback Deployment không tự hoàn tác dữ liệu hoặc side effect đã phát sinh.

Sau bài học, người học có thể:

1. Phân biệt deployment rollout và feature exposure.
2. Giải thích cách Rolling Update thay Pod trong khi nhiều version cùng tồn tại.
3. Thiết kế feature flag để bật/tắt behavior độc lập với image.
4. Dùng flag targeting theo environment, tenant, user hoặc cohort.
5. Bảo đảm code cũ và mới tương thích trong thời gian mixed-version.
6. Thiết kế state machine từ deploy-disabled tới full rollout và cleanup.
7. Đặt health gate, business gate và điều kiện rollback riêng.
8. Quan sát runtime health cùng behavior metrics.
9. Dùng kill switch đúng phạm vi và có audit.
10. Quản lý vòng đời flag, tránh flag cũ tích tụ thành technical debt.

## 2. Hai trục thay đổi độc lập

### 2.1. Deployment version

Deployment version mô tả artifact/runtime đang chạy:

- Container image digest.
- Application build ID.
- Runtime/library version.
- Kubernetes Deployment revision.
- ConfigMap/Secret reference.
- Resource và probe configuration.

Kubernetes Deployment controller dùng ReplicaSet để thay dần Pod cũ bằng Pod mới. Trong giai đoạn chuyển tiếp, cả hai revision có thể cùng tồn tại.

### 2.2. Feature state

Feature flag mô tả hành vi nào được bật:

- Off: mọi request dùng behavior hiện tại.
- Internal: chỉ user/service nội bộ được phép dùng behavior mới.
- Cohort: một nhóm tester hoặc tenant được chọn.
- Percentage: một tỷ lệ ổn định được gán vào behavior mới.
- Full: tất cả request đủ điều kiện dùng behavior mới.
- Archived: flag đã được gỡ khỏi code và hệ thống quản lý.

Một flag có thể có nhiều trạng thái hoặc rule targeting phức tạp hơn. Điều quan trọng là policy được định nghĩa rõ, có owner và có thể audit.

### 2.3. Ma trận deployment và feature exposure

| Deployment | Feature flag | Kết quả |
|---|---|---|
| V1 | Off | Phiên bản cũ, behavior cũ |
| V2 | Off | Code mới đã deploy nhưng behavior mới chưa bật |
| V2 | Internal | Chỉ nội bộ dùng behavior mới |
| V2 | Cohort/Canary | Một nhóm được chọn dùng behavior mới |
| V2 | Full | Behavior mới mở cho toàn bộ đối tượng đủ điều kiện |
| V1 | On | Có thể lỗi nếu V1 không chứa code/contract của flag |

Trạng thái cuối cùng ở dòng V1 + On là một lý do phải quản lý compatibility. Nếu rollback image về V1 trong khi flag vẫn bật, flag evaluation có thể không có code path tương ứng hoặc V1 có thể không hiểu schema mới.

### 2.4. Mô hình hai trục

~~~mermaid
flowchart TD
    A["Build immutable V2 artifact"] --> B["Deploy V2 with new behavior OFF"]
    B --> C["Rolling Update replaces V1 Pods"]
    C --> D{"All V2 Pods healthy?"}
    D -->|No| E["Pause / rollback Deployment"]
    D -->|Yes| F["Verify V2 with old behavior"]
    F --> G["Enable internal cohort"]
    G --> H{"Business and reliability gates pass?"}
    H -->|No| I["Disable flag / investigate"]
    H -->|Yes| J["Increase exposure gradually"]
    J --> K{"Full exposure and stability gates pass?"}
    K -->|No| I
    K -->|Yes| L["Promote behavior"]
    L --> M["Remove temporary flag after cleanup release"]
~~~

Tách hai trục cho phép đội ngũ biết mình đang kiểm tra điều gì. Đầu tiên xác minh V2 có thể chạy ổn định với behavior cũ; sau đó mới kiểm tra behavior mới dưới traffic được kiểm soát.

## 3. Rolling Update hoạt động như thế nào?

### 3.1. Deployment và ReplicaSet

Khi image hoặc Pod template thay đổi, Kubernetes tạo ReplicaSet mới và điều chỉnh số replica giữa ReplicaSet cũ và mới theo RollingUpdate strategy.

Các trường quan trọng:

- replicas: số Pod mong muốn.
- maxSurge: số Pod có thể vượt desired replicas trong quá trình rollout.
- maxUnavailable: số Pod Available tối đa có thể thiếu so với desired replicas.
- minReadySeconds: thời gian Pod phải Ready liên tục trước khi Deployment tính Available.
- progressDeadlineSeconds: thời gian tối đa không có tiến triển trước khi Deployment báo rollout stalled.

Readiness quyết định Pod có đủ điều kiện nhận traffic qua Service hay không. minReadySeconds ảnh hưởng Available accounting của Deployment; nó không giữ Pod ngoài Service sau khi Pod Ready.

### 3.2. Rolling Update không phải Canary behavior

Rolling Update thay Pod theo batch. Khi Pod mới Ready, nó có thể nhận traffic thông qua Service. Nếu không có routing policy riêng, traffic có thể được phân phối tới cả Pod cũ và mới theo cách của Service/data plane.

Canary behavior là giới hạn exposure tới một nhóm request hoặc user. Không nên giả định maxSurge 1 có nghĩa candidate chỉ nhận 1% traffic. Số Pod và tỷ lệ request là hai đại lượng khác nhau.

### 3.3. Vì sao feature flag hữu ích trong giai đoạn mixed-version?

Trong khi Rolling Update diễn ra, request có thể được xử lý bởi Pod V1 hoặc V2. Nếu feature flag được đánh giá nhất quán và code hai version tương thích, team có thể:

- Deploy V2 nhưng giữ behavior mới Off.
- Để V1 và V2 cùng xử lý behavior cũ.
- Chờ mọi Pod chuyển sang V2.
- Sau đó mới bật behavior mới theo cohort.

Điều này giảm nguy cơ request cùng một workflow đi vào hai code path khác nhau trong giai đoạn rollout.

Tuy nhiên, nếu V1 không biết flag hoặc V1 và V2 xử lý flag khác nhau, mixed-version vẫn có thể gây kết quả không nhất quán. Cần có compatibility plan trước khi bật flag.

## 4. Feature flag là gì và nên dùng loại nào?

### 4.1. Release toggle

Release toggle ẩn behavior chưa sẵn sàng. Nó giúp deploy code trước và bật sau khi kiểm tra.

Ví dụ:

- Checkout V2 được deploy nhưng chưa bật.
- API mới có handler mới nhưng route vẫn dùng behavior cũ.
- Pricing engine mới được nạp nhưng chưa áp dụng vào giao dịch thật.

Release toggle thường có vòng đời ngắn và cần được gỡ sau khi rollout hoàn tất.

### 4.2. Experiment toggle

Experiment toggle phân chia cohort để so sánh behavior hoặc kết quả sản phẩm. Cần assignment ổn định, metric rõ và tránh contamination giữa các nhóm.

Không dùng experiment assignment làm quyền truy cập. User thuộc experiment vẫn phải qua authorization cho resource.

### 4.3. Operational toggle / kill switch

Operational toggle cho phép tắt một behavior khi có sự cố:

- Tắt tính năng tạo thumbnail mới nếu worker quá tải.
- Tắt recommendation engine nếu dependency lỗi.
- Tắt một payment route khi provider gặp incident.
- Tắt background processing có thể làm tăng queue lag.

Kill switch cần được thiết kế trước, có default an toàn và được kiểm thử. Không phải feature nào cũng có thể tắt mà không ảnh hưởng tính toàn vẹn dữ liệu.

### 4.4. Permission toggle không thay authorization

Không dùng feature flag thay cho access control. Nếu user không được phép đọc order của tenant khác, tắt/mở flag không giải quyết quyền đó. Authorization cần được kiểm tra riêng ở application/data layer.

### 4.5. Chọn loại flag phù hợp

| Loại flag | Mục đích | Vòng đời |
|---|---|---|
| Release toggle | Deploy code trước khi bật behavior | Ngắn, phải cleanup |
| Experiment toggle | So sánh cohort và outcome | Theo experiment |
| Operational toggle | Tắt behavior khi vận hành có sự cố | Có thể dài hơn, cần owner |
| Permission toggle | Điều khiển quyền truy cập | Không nên dùng làm cơ chế authorization chính |

## 5. Thiết kế state machine cho release kết hợp

Một release có thể dùng các trạng thái:

1. PREPARED: artifact, flag và policy đã được chuẩn bị.
2. DEPLOYING_DISABLED: Rolling Update đưa V2 lên nhưng behavior mới Off.
3. INFRA_VERIFIED: Pod V2 Ready/Available, smoke test và runtime gate đạt.
4. INTERNAL_ENABLED: behavior mới chỉ mở cho nội bộ.
5. CANARY: mở cho một cohort/tỷ lệ nhỏ.
6. RAMPING: tăng exposure qua từng checkpoint.
7. FULL_EXPOSURE: behavior mới mở cho toàn bộ đối tượng đủ điều kiện.
8. STABILIZING: theo dõi stability window và business cycle.
9. ACCEPTED: release được chấp nhận.
10. CLEANUP: gỡ flag và code path cũ trong release sau.

Các trạng thái thất bại có thể là PAUSED, ABORTED hoặc ROLLED_BACK. Mỗi transition cần có owner, metric, timeout và điều kiện rõ ràng.

### 5.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> PREPARED
    PREPARED --> DEPLOYING_DISABLED
    DEPLOYING_DISABLED --> INFRA_VERIFIED: rollout and smoke pass
    DEPLOYING_DISABLED --> PAUSED: pod or infra failure
    PAUSED --> DEPLOYING_DISABLED: retry after fix
    PAUSED --> ROLLED_BACK: deployment rollback
    INFRA_VERIFIED --> INTERNAL_ENABLED
    INTERNAL_ENABLED --> CANARY
    CANARY --> RAMPING: gates pass
    CANARY --> PAUSED: behavior regression
    RAMPING --> RAMPING: next step passes
    RAMPING --> PAUSED: guardrail fails
    RAMPING --> FULL_EXPOSURE: all steps pass
    FULL_EXPOSURE --> STABILIZING
    STABILIZING --> ACCEPTED: business and reliability pass
    STABILIZING --> PAUSED: regression
    PAUSED --> ROLLED_BACK: disable flag or restore image
    ACCEPTED --> CLEANUP
    CLEANUP --> [*]
~~~

### 5.2. Transition không được gộp

Không tự động chuyển từ DEPLOYING_DISABLED sang FULL_EXPOSURE chỉ vì Kubernetes Deployment Available. Hạ tầng khỏe là điều kiện cần nhưng chưa chứng minh behavior mới đúng.

Tương tự, business metric tốt ở 1% traffic không tự động cho phép scale down Pod cũ nếu Rolling Update chưa hoàn tất hoặc mixed-version compatibility chưa được chứng minh.

## 6. Thứ tự triển khai an toàn

### 6.1. Chuẩn bị trước release

- Xác định behavior mới và behavior fallback.
- Xác định flag owner, key, default và expiration.
- Xác định metric hạ tầng và business.
- Xác định version cũ/mới có thể cùng chạy hay không.
- Kiểm tra database schema và event contract.
- Kiểm tra config/secret compatibility.
- Chuẩn bị kill switch và rollback runbook.
- Xác định nhóm nội bộ/cohort và cách assignment.
- Xác định thời gian giữ flag và thời gian giữ ReplicaSet cũ.

### 6.2. Deploy V2 với behavior Off

1. Build artifact bất biến.
2. Verify image digest, scan và provenance.
3. Deploy bằng Rolling Update.
4. Giữ flag Off.
5. Quan sát startup, readiness, restart, resource và Deployment Available.
6. Chạy smoke test trên behavior cũ.
7. Xác minh mọi Pod đã dùng V2 trước khi bật flag nếu policy yêu cầu.

Trong giai đoạn này, request vẫn chạy trên behavior cũ dù binary mới đã có code mới. Đây là cách kiểm tra runtime, dependency và cấu hình trước khi đưa logic mới vào production path.

### 6.3. Bật nội bộ trước

Bật flag cho nhóm nội bộ đã xác minh:

- QA.
- Internal tenant.
- Synthetic account.
- Service test runner.

Không dùng header client tự khai làm bằng chứng nội bộ. Cohort assignment cần dựa trên identity đã xác minh và policy phía server.

### 6.4. Mở Canary và tăng dần

Ví dụ progression:

| Bước | Cohort/traffic candidate | Điều kiện |
|---|---:|---|
| Internal | Nhóm nội bộ | Smoke và functional test đạt |
| Canary 1 | 1% | Error/latency không vượt hard gate |
| Canary 2 | 5% | Đủ sample và dependency ổn định |
| Canary 3 | 10% | Business outcome đạt |
| Canary 4 | 25% | Không có regression theo segment |
| Canary 5 | 50% | Capacity và downstream còn headroom |
| Full | 100% | Tất cả gate và owner approval đạt |

Tỷ lệ là ví dụ. Với service ít traffic, 1% có thể không đủ sample; với service critical, có thể cần cohort theo tenant hoặc region thay vì tỷ lệ ngẫu nhiên.

### 6.5. Đóng release

Sau full exposure:

- Chờ stability window.
- Kiểm tra business cycle.
- Xác nhận không còn mixed-version Pod nếu cần.
- Đánh giá rollback window.
- Giữ old image/revision và flag state phù hợp.
- Chỉ cleanup flag sau khi behavior mới đã ổn định và code cũ không còn cần thiết.

## 7. Kubernetes Deployment mẫu

Ví dụ Deployment cho orders-api. Feature flag được cấu hình mặc định Off và được đọc từ một flag service hoặc cấu hình runtime an toàn. Ví dụ minh họa không bao gồm credential thật.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
  labels:
    app: orders-api
spec:
  replicas: 6
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        release-track: stable
    spec:
      serviceAccountName: orders-api
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: FEATURE_CHECKOUT_V2_DEFAULT
              value: "false"
            - name: RELEASE_ID
              value: "orders-2026-11"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Các giá trị cần điều chỉnh theo workload. Biến default chỉ là fallback an toàn cho code khi flag service chưa trả policy; nó không nên là nơi duy nhất để quản lý cohort hoặc quyền.

### 7.1. Ví dụ flag evaluation

~~~python
def checkout(request):
    principal = authenticate(request)
    authorize_checkout(principal, request.tenant_id)

    enabled = feature_flags.evaluate(
        key="checkout-v2",
        subject=principal.subject,
        tenant=principal.tenant_id,
        environment="production",
        default=False,
    )

    if enabled:
        return checkout_v2(request)

    return checkout_v1(request)
~~~

Pseudocode cho thấy authentication và authorization chạy độc lập với flag. Flag chọn behavior sau khi caller đã được phép sử dụng checkout.

### 7.2. Flag service lỗi thì sao?

Cần quy định default theo từng flag:

- Release flag: thường fallback Off để giữ behavior đã biết.
- Experiment flag: có thể fallback vào control behavior.
- Operational kill switch: cần thiết kế để có thể tắt behavior khi flag service lỗi hoặc khi nhận lệnh khẩn cấp.
- Permission-sensitive behavior: không dựa vào flag; authorization phải fail closed theo policy.

Không phải mọi flag đều có cùng default. Ghi rõ fail mode, cache TTL và cách xử lý khi flag service timeout.

## 8. Compatibility khi Pod cũ và mới cùng tồn tại

### 8.1. API contract

Trong Rolling Update, V1 và V2 có thể nhận request đồng thời. Nếu V2 thay đổi response hoặc event theo cách V1 consumer không hiểu, mixed-version có thể gây lỗi.

Cần:

- Giữ backward compatibility cho API trong rollout window.
- Thêm field mới theo cách consumer cũ bỏ qua được.
- Không đổi semantics của field hiện có một cách âm thầm.
- Version hóa event contract khi cần.
- Kiểm tra mobile/client cũ nếu chúng tồn tại lâu hơn server release.

### 8.2. Database schema

Dùng expand-contract:

1. Thêm schema mới tương thích với V1.
2. Deploy V2 có thể đọc/ghi schema cũ và mới.
3. Backfill dữ liệu.
4. Verify và chuyển read path.
5. Giữ schema cũ trong rollback window.
6. Contract trong release riêng.

Không bật flag để code V2 ghi schema mà V1 không đọc được khi V1 vẫn còn Pod hoặc cần rollback.

### 8.3. Dual-write và consistency

Nếu feature mới cần ghi cả trường cũ và mới, dual-write cần có transaction hoặc consistency mechanism rõ. Theo dõi mismatch. Backfill không được ghi đè update mới phát sinh trong lúc rollout.

### 8.4. Cache và session

- Version hóa cache key nếu format thay đổi.
- Giữ session tương thích giữa V1/V2.
- Không để request cùng workflow chuyển qua hai version gây mất state.
- Xác định cache invalidation khi flag thay đổi.
- Không dùng local in-memory state làm source of truth cho flag hoặc business state.

### 8.5. Event và background worker

Producer V2 có thể phát event mới trong khi consumer V1 vẫn chạy. Đảm bảo consumer cũ có thể bỏ qua field mới hoặc giữ schema cũ trong giai đoạn chuyển tiếp. Với event không tương thích, triển khai consumer hỗ trợ trước producer hoặc dùng versioned topic/adapter.

## 9. Flag targeting và assignment ổn định

### 9.1. Target theo subject hoặc tenant

Flag có thể target theo:

- User ID/subject đã xác minh.
- Tenant ID đã xác minh.
- Internal group.
- Region.
- Environment.
- Request attribute đã được server xác minh.
- Release cohort.

Không dùng giá trị client tự gửi nếu nó có thể được sửa để vào cohort.

### 9.2. Sticky assignment

Một user nên giữ cùng behavior trong một workflow. Có thể dùng deterministic hashing theo release ID và subject:

~~~text
bucket = hash(release_id + subject_id) mod 100
candidate = bucket < rollout_percentage
~~~

Cần bảo vệ subject ID, kiểm soát thay đổi salt/algorithm và bảo đảm assignment ổn định trong cửa sổ thử nghiệm. Nếu assignment theo tenant, toàn tenant có thể cùng behavior để tránh inconsistency giữa user trong cùng business workflow.

### 9.3. Segment analysis

Theo dõi kết quả theo route, tenant tier, region, client version và loại transaction. Không chỉ nhìn metric tổng. Một feature có thể chỉ lỗi với tenant có dữ liệu lớn hoặc một payment provider cụ thể.

### 9.4. Flag cache

Flag SDK thường cache policy để tránh gọi remote service trên mọi request. Cần xác định:

- TTL.
- Refresh interval.
- Behavior khi refresh lỗi.
- Thời gian hội tụ giữa các Pod.
- Cách force refresh/kill switch.
- Metric stale policy.
- Cách version hóa config.

Nếu mỗi Pod cache flag khác nhau trong thời gian dài, user có thể thấy behavior không nhất quán. Dùng TTL và propagation strategy phù hợp với mức rủi ro.

## 10. Tách health gate khỏi business gate

### 10.1. Infrastructure gate

Trước khi bật behavior mới, kiểm tra:

- Pod startup và readiness.
- Deployment updated/ready/available replicas.
- Restart count.
- CPU/memory và throttling.
- Network connectivity.
- Dependency health.
- Error rate của behavior cũ trên V2.
- Log/trace và security policy.

### 10.2. Behavior gate

Sau khi bật flag, kiểm tra:

- Business success rate.
- Conversion/completion.
- Duplicate transaction.
- Data consistency.
- p95/p99 latency của code path mới.
- Error theo route/tenant.
- Downstream call volume.
- Feature-specific metric.

### 10.3. Không dùng một tín hiệu cho cả hai

Pod Ready chỉ chứng minh readiness contract của Pod đạt, không chứng minh checkout V2 đúng. Business metric tốt không chứng minh image an toàn hoặc không có memory leak.

Duy trì hai dashboard hoặc hai nhóm metric nhưng liên kết cùng release ID và flag state để có thể điều tra nguyên nhân.

## 11. Quan sát và điều kiện tự động

### 11.1. Metric theo deployment revision

Theo dõi:

- Desired, updated, ready và available replicas.
- Pod Pending/CrashLoopBackOff.
- Startup/readiness/liveness failure.
- Restart count.
- Image digest và revision.
- Rollout duration.
- Resource saturation.

### 11.2. Metric theo flag variant

Theo dõi:

- Request count theo variant.
- Error rate.
- p95/p99 latency.
- Business success/failure.
- Cohort sample count.
- Flag evaluation error.
- Stale configuration.
- Downstream usage.
- Data mismatch hoặc duplicate.

### 11.3. Release gate

Một gate có thể yêu cầu:

- Infrastructure health đạt.
- Minimum sample đạt.
- Error và latency dưới threshold.
- Business outcome không regression.
- Không có critical security/data issue.
- Stable/candidate compatibility còn nguyên.
- Rollback path đã được xác minh.

Nếu metric thiếu hoặc stale, gate nên WAIT/PAUSE thay vì tự xem là PASS.

### 11.4. Correlation

Log và trace nên có:

- Release ID.
- Image digest hoặc deployment revision.
- Feature flag key.
- Variant.
- Environment.
- Route/region.
- Cohort label có kiểm soát.

Không đưa user ID thô hoặc token vào metric label. Có thể dùng pseudonymous subject reference trong trace/audit với quyền truy cập giới hạn.

## 12. Kill switch và rollback hai lớp

### 12.1. Khi chỉ behavior mới lỗi

Nếu V2 runtime khỏe nhưng feature mới làm business metric xấu:

1. Dừng tăng exposure.
2. Tắt flag hoặc đưa candidate cohort về control.
3. Xác nhận flag propagation trên các Pod.
4. Kiểm tra request mới đã dùng behavior cũ.
5. Theo dõi metric phục hồi.
6. Giữ V2 chạy với behavior cũ để điều tra.
7. Không cần rollback Deployment nếu runtime vẫn ổn.

Đây là rollback behavior. Nó thường nhanh hơn thay Pod, nhưng chỉ hiệu quả nếu behavior cũ còn tồn tại và dữ liệu vẫn tương thích.

### 12.2. Khi runtime hoặc image lỗi

Nếu Pod V2 crash, thiếu dependency, resource leak hoặc không Ready:

1. Pause rollout.
2. Dùng Deployment rollback về revision trước.
3. Xác minh ReplicaSet cũ và Pod Ready.
4. Giữ feature flag ở trạng thái an toàn.
5. Kiểm tra config/schema tương thích.
6. Xác nhận Service route đã ổn định.

Không chờ flag tắt để chữa lỗi startup hoặc image.

### 12.3. Khi cả hai cùng lỗi

Có thể cần:

- Tắt feature flag.
- Rollback Deployment.
- Route về stable backend.
- Giới hạn traffic.
- Dừng worker hoặc queue consumer.
- Chạy forward-fix hoặc data repair.

Thứ tự phụ thuộc dependency và data compatibility. Không thực hiện rollback image nếu code cũ không đọc được dữ liệu mới đã ghi.

### 12.4. Kill switch phải được kiểm thử

Trước release, diễn tập:

- Ai có quyền tắt?
- Flag thay đổi mất bao lâu để tới mọi Pod?
- Pod không liên lạc được flag service xử lý thế nào?
- Cache cũ tồn tại bao lâu?
- Background job có đọc cùng flag không?
- Có side effect đang chạy dở không?
- Có cần dừng consumer hoặc scheduler?
- Có metric chứng minh behavior đã tắt không?

Nút tắt chưa được thử không phải một recovery mechanism đã được xác minh.

## 13. Tình huống phối hợp và quyết định

| Tình huống | Hành động với Deployment | Hành động với flag |
|---|---|---|
| Pod V2 không Ready | Pause/rollback Rolling Update | Giữ Off |
| Pod V2 khỏe, smoke test pass | Tiếp tục rollout hoặc giữ V2 | Off hoặc Internal |
| Feature V2 lỗi business | Giữ image V2 nếu runtime khỏe | Tắt flag |
| Feature V2 tốt ở internal | Không cần thay image nếu đã ổn | Mở Canary |
| Canary lỗi latency | Giữ Pod nếu không có infra issue | Giảm/tắt exposure |
| Memory leak ở V2 | Rollback Deployment | Tắt flag trước hoặc đồng thời |
| Schema mới không tương thích V1 | Dừng rollout/promotion theo plan | Giữ behavior không ghi schema mới |
| Flag service unavailable | Pod vẫn chạy theo fail mode đã định | Fallback an toàn |
| Cần sửa runtime dependency | Build artifact mới và Rolling Update | Giữ flag Off |
| Full rollout ổn định | Giữ revision theo retention | Full exposure rồi cleanup |

## 14. Feature flag governance và technical debt

### 14.1. Mỗi flag cần metadata

- Key/name.
- Purpose và loại flag.
- Owner.
- Created date.
- Expiration/removal target.
- Default value theo environment.
- Targeting rule.
- Release ID liên quan.
- Kill switch behavior.
- Metric/alert liên quan.
- Dependency hoặc code path bị ảnh hưởng.

### 14.2. Flag lifecycle

Một release flag nên có vòng đời:

1. Created.
2. Used in code with safe default.
3. Enabled for internal.
4. Canary/ramp.
5. Fully enabled.
6. Cleanup code path cũ.
7. Deleted from flag service.

Không để flag đã full exposure tồn tại vô thời hạn. Nhiều flag cũ làm tăng số tổ hợp behavior cần test và gây nhầm lẫn khi incident.

### 14.3. Ownership và approval

Chỉ owner hoặc role được phép mới thay đổi flag production. Các thay đổi quan trọng cần audit:

- Ai thay đổi.
- Flag nào.
- Giá trị trước/sau.
- Environment.
- Targeting rule.
- Lý do và release.
- Thời điểm.
- Approval hoặc incident reference.

### 14.4. Không dùng flag để che một deployment không hoàn chỉnh

Nếu code mới thiếu dependency hoặc schema, giữ flag Off không làm cho image an toàn. V2 vẫn chạy startup path, module initialization, background scheduler hoặc migration hook. Các phần này phải được kiểm tra ngay cả khi behavior mới tắt.

## 15. Bài thực hành: Rolling Update với checkout-v2 flag

### Mục tiêu

Triển khai orders-api V2 bằng Rolling Update nhưng giữ checkout-v2 Off. Sau khi toàn bộ Pod V2 healthy, bật feature cho nhóm nội bộ, Canary theo tỷ lệ tăng dần và thực hành hai kiểu rollback: behavior rollback bằng flag và infrastructure rollback bằng Deployment revision.

### Chuẩn bị

- Kubernetes cluster thử nghiệm.
- orders-api V1 và V2 với image digest riêng.
- Deployment 4 replica.
- Service và Ingress.
- Feature flag service hoặc mock có audit.
- Dashboard deployment và business metrics.
- Synthetic checkout test.
- Database schema tương thích V1/V2.
- Quyền rollback Deployment và quyền sửa flag được tách riêng.

### Kịch bản A — Deploy code nhưng behavior Off

1. Xác nhận V1 đang phục vụ và metric baseline ổn.
2. Build/publish V2 với checkout-v2 default Off.
3. Cập nhật Deployment image digest.
4. Dùng Rolling Update với maxSurge và maxUnavailable phù hợp.
5. Quan sát Pod mới, readiness, restart và available replicas.
6. Chạy smoke test behavior cũ trên V2.
7. Xác nhận checkout-v2 vẫn Off ở tất cả cohort.
8. Ghi nhận thời gian rollout và resource peak.

Câu hỏi: Điều gì đã được kiểm tra khi V2 chạy với flag Off? Những rủi ro behavior nào chưa được kiểm tra?

### Kịch bản B — Internal và Canary

1. Bật flag cho QA/internal cohort.
2. Chạy synthetic checkout và kiểm tra business outcome.
3. Mở candidate cho 1% traffic hoặc cohort nhỏ.
4. Đợi minimum sample và observation window.
5. Kiểm tra error, latency, payment success và duplicate order.
6. Tăng lên 5%, 10%, 25% theo gate.
7. Giữ stable behavior làm control trong thời gian cần thiết.
8. Chỉ mở 100% khi đủ bằng chứng.

### Kịch bản C — Behavior rollback

1. Mô phỏng checkout-v2 tạo business error.
2. Dừng bước tăng exposure.
3. Tắt checkout-v2.
4. Xác nhận mọi Pod dùng behavior V1.
5. Đo thời gian flag propagation.
6. Theo dõi business metric phục hồi.
7. Giữ Deployment V2 chạy để điều tra.

### Kịch bản D — Infrastructure rollback

1. Mô phỏng V2 có memory leak hoặc readiness failure.
2. Giữ feature flag Off.
3. Pause rollout.
4. Rollback Deployment về revision V1.
5. Xác nhận Pod V1 Ready và Service ổn định.
6. Kiểm tra schema/config compatibility.
7. Ghi thời gian rollback và nguyên nhân.

### Kịch bản E — Cleanup

1. Khi V2 được chấp nhận, full enable flag.
2. Chờ stability window và business cycle.
3. Xác nhận không còn code path cũ cần rollback.
4. Gỡ flag trong release tiếp theo.
5. Xóa targeting rule cũ.
6. Cập nhật tài liệu và audit record.
7. Giữ image/revision theo retention policy.

### Bảng ghi kết quả

| Giai đoạn | Deployment version | Flag state | Candidate exposure | Pod Available | Error/business metric | Quyết định |
|---|---|---|---:|---:|---|---|
| Baseline | V1 | Off | 0% |  |  |  |
| Deploy disabled | V1/V2 | Off | 0% |  |  |  |
| Infra verified | V2 | Off | 0% |  |  |  |
| Internal | V2 | Internal | Internal |  |  |  |
| Canary 1 | V2 | 1% | 1% |  |  |  |
| Canary 2 | V2 | 5% | 5% |  |  |  |
| Ramp | V2 | 25% | 25% |  |  |  |
| Full | V2 | Full | 100% |  |  |  |
| Behavior rollback | V2 | Off | 0% |  |  |  |
| Infra rollback | V1 | Off | 0% |  |  |  |

### Câu hỏi phân tích

- Vì sao deploy V2 với flag Off vẫn có thể phát sinh lỗi runtime?
- Khi nào nên dùng flag rollback và khi nào phải rollback Deployment?
- Vì sao maxSurge không đồng nghĩa Canary percentage?
- Nếu V1 và V2 cùng chạy, flag evaluation phải ổn định như thế nào?
- Nếu V2 đã ghi schema mới, V1 có thể rollback an toàn không?
- Nếu flag service mất kết nối, behavior mặc định là gì?
- Làm thế nào chứng minh kill switch đã tới mọi Pod?
- Vì sao flag không thay thế authorization?
- Khi nào được cleanup release flag?
- Những metric nào thuộc infrastructure gate và metric nào thuộc business gate?

### Tiêu chí hoàn thành

- Deploy V2 bằng Rolling Update khi behavior mới vẫn Off.
- Xác minh Pod readiness và smoke test độc lập với flag.
- Bật flag cho internal/cohort theo policy.
- Tăng exposure theo sample và guardrail.
- Quan sát deployment metrics và behavior metrics riêng.
- Thực hiện thành công behavior rollback bằng flag.
- Thực hiện infrastructure rollback bằng Deployment.
- Chứng minh data/API compatibility trong mixed-version.
- Có flag owner, expiration và cleanup plan.
- Có release evidence và audit cho thay đổi flag.

## 16. Checklist trước khi kết hợp Rolling Update và feature flags

- [ ] Artifact V2 được build một lần và định danh bằng digest.
- [ ] Behavior mới có safe default Off.
- [ ] Flag có owner, purpose, type và expiration.
- [ ] Flag targeting dựa trên identity/tenant đã xác minh.
- [ ] Feature flag không thay thế authorization.
- [ ] V1/V2 tương thích trong thời gian mixed-version.
- [ ] Database schema dùng expand-contract nếu cần.
- [ ] Event, cache và session tương thích.
- [ ] Background worker và scheduler cũng tuân theo flag policy.
- [ ] Flag service timeout/cache/fail mode đã được xác định.
- [ ] RollingUpdate maxSurge/maxUnavailable phù hợp capacity.
- [ ] Startup/readiness/liveness phản ánh health đúng.
- [ ] V2 với flag Off đã qua smoke test.
- [ ] Infrastructure gate và business gate tách biệt.
- [ ] Cohort assignment ổn định.
- [ ] Minimum sample và observation window được đặt.
- [ ] Có metric theo deployment revision và flag variant.
- [ ] Kill switch được diễn tập và đo propagation.
- [ ] Có behavior rollback và infrastructure rollback runbook.
- [ ] Data compatibility được kiểm tra trước rollback.
- [ ] Old ReplicaSet/image được giữ theo retention.
- [ ] Flag cleanup được lên lịch và có owner.
- [ ] Thay đổi flag production có audit.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể triển khai V2 lên cluster bằng Rolling Update trong khi behavior mới vẫn Off, chứng minh hạ tầng V2 hoạt động với behavior cũ, sau đó mở feature theo cohort và guardrail. Người học phải phân biệt được lúc nào chỉ cần tắt flag và lúc nào phải rollback image/Deployment.

**Sai lầm cần tránh:** bật flag trước khi Pod mới ổn định; coi Pod Ready là bằng chứng behavior mới đúng; coi maxSurge là traffic percentage; dùng flag để thay authorization; cho V1 đọc schema mới không tương thích; để các Pod cache flag khác nhau quá lâu; và giữ flag release cũ vô thời hạn.

Kết quả cuối cùng là một quy trình phát hành tách bạch hai rủi ro: Rolling Update kiểm soát việc thay đổi runtime và Pod, còn feature flag kiểm soát thời điểm và phạm vi behavior mới được sử dụng. Nhờ đó, team có thể xác minh hạ tầng trước, mở hành vi theo bằng chứng, tắt behavior nhanh khi cần và rollback image khi runtime thực sự có vấn đề.

