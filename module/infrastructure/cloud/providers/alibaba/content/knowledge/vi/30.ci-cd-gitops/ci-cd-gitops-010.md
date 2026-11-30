# Cổng kiểm tra, rollback tự động và xác nhận sau triển khai

Trong một hệ thống Spring Boot chạy trên **Alibaba Cloud Container Service for Kubernetes (ACK)**, bản phát hành có thể vượt qua kiểm thử đơn vị và hiển thị trạng thái “Deployment Available”, nhưng khách hàng vẫn gặp HTTP 500 khi đặt hàng, thanh toán bị ghi trùng hoặc tài nguyên RDS tăng kết nối bất thường. Nếu pipeline chỉ chạy `kubectl apply` rồi thông báo “Deploy success”, lỗi có thể lan ra toàn bộ người dùng trước khi đội vận hành phát hiện.

Bài học thuộc chương **CI/CD và GitOps** của module **CLOUD_PROVIDERS_ALIBABA**, trong lộ trình triển khai và vận hành hạ tầng Alibaba Cloud gồm RAM, VPC, ECS, OSS, RDS, ACK/container, serverless, tích hợp sự kiện, bảo mật, giám sát và kiểm soát chi phí. Bài tập trung vào ba câu hỏi: **cổng kiểm tra (quality/security gate) chặn thay đổi không đủ điều kiện như thế nào**, **tự động giảm tác động/rollback khi phiên bản mới xấu đi ra sao**, và **làm thế nào xác nhận triển khai thành công bằng quan sát kỹ thuật lẫn nghiệp vụ**.

Ví dụ dùng Java 17+, Spring Boot 3.x, Kubernetes Deployment/Argo Rollouts, **ACK One GitOps dựa trên Argo CD**, **Alibaba Cloud Container Registry (ACR)**, **Application Real-Time Monitoring Service (ARMS)**, **Simple Log Service (SLS)** và CloudMonitor. Các ví dụ có tên repository/namespace/endpoint giả định, chỉ dùng để học và tùy chỉnh trong sandbox. Khả năng dùng ACK One, Argo Rollouts, ASM/Ingress traffic routing, ACR scan/signing và metric provider phụ thuộc phiên bản, Region, edition, thành phần được cài và quyền của tài khoản.

> **Phân biệt quan trọng:** Kubernetes Deployment có thể phát hiện `ProgressDeadlineExceeded` nhưng **không tự thực hiện rollback**. Argo Rollouts có thể tự abort/đưa traffic về stable theo chiến lược và metric analysis. Trong GitOps, nếu thay đổi mong muốn trong Git vẫn trỏ tới bản lỗi, controller có thể đồng bộ nó trở lại. Vì vậy “rollback tự động” phải xác định rõ **ai là controller ra quyết định, cập nhật Git ra sao và dữ liệu đã thay đổi có quay lại được không**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây pipeline phân tầng: **PR checks → build/test → ACR scan → staging → approval → canary/blue–green → metric analysis → post-deploy verification**.
2. Phân biệt điều kiện “build pass”, “Pod Ready”, “Kubernetes rollout complete”, “Argo CD Synced/Healthy” và “dịch vụ đáp ứng SLO”.
3. Thiết kế cổng kiểm tra có mục tiêu, ngưỡng định lượng, owner, điều kiện stop/override và bằng chứng audit.
4. Dùng readiness/liveness/startup probes, rolling update, `kubectl rollout status` và hiểu giới hạn của Deployment rollback.
5. Cấu hình ACK One GitOps/Argo CD để quản lý desired state bằng Git commit và image digest bất biến.
6. Thiết kế canary/blue–green release với Argo Rollouts và `AnalysisTemplate` dựa trên metric quan sát được.
7. Chọn tín hiệu **5xx rate, latency p95/p99, số request, lỗi nghiệp vụ, saturation, queue lag và security events** để promote/abort; xử lý thiếu metric và low traffic an toàn.
8. Tổ chức rollback an toàn với source of truth Git; phân biệt traffic rollback, application version rollback, config rollback và **data migration rollback**.
9. Xác nhận sau triển khai bằng synthetic tests, business invariants, trace/log, dashboard, health checks và observation window.
10. Lập runbook xử lý release thất bại, quyền RAM/Kubernetes tối thiểu, chi phí, cleanup và diễn tập khôi phục.

## 2. Pipeline đáng tin cậy là một bộ máy quyết định

Một pipeline production cần trả lời liên tiếp:

- **Được phép build không?** Code review, nguồn commit, dependencies, secret scanning, license/compliance.
- **Có thể deploy không?** Unit/integration tests, image scan, contract/API compatibility, IaC/security checks, staging validation.
- **Có thể cho người dùng tiếp xúc không?** ACK capacity, readiness, runtime config, database schema, config/secret, rollback path.
- **Có thể tăng traffic không?** Metrics trên **bản mới** đủ tốt và đủ mẫu, không có sự cố ở stable.
- **Có thể kết luận thành công không?** End-to-end nghiệp vụ/SLI bình thường trong observation window, Git desired state khớp cluster, alerts sạch.
- **Nếu thất bại thì làm gì?** Pause traffic, abort canary hoặc chuyển về stable, ghi commit revert, giữ bằng chứng và kiểm tra dữ liệu.

~~~mermaid
flowchart TD
    PR["PR / Commit"] --> SOURCE["Review + code/secret/dependency checks"]
    SOURCE --> TEST["Build Java + unit/integration/contract tests"]
    TEST --> IMAGE["Push immutable image digest to ACR"]
    IMAGE --> SCAN["Scan/sign/policy checks"]
    SCAN --> STAGE["Deploy staging + smoke/E2E"]
    STAGE --> APPROVE["Approval theo rủi ro"]
    APPROVE --> GIT["Update release Git desired state"]
    GIT --> ARGO["ACK One GitOps / Argo CD sync"]
    ARGO --> CANARY["ACK rollout + readiness + traffic canary"]
    CANARY --> METRIC{"ARMS/SLS/Prometheus + SLO gate"}
    METRIC -->|"Pass, đủ mẫu"| PROMOTE["Tăng traffic / Promote"]
    METRIC -->|"Fail"| ABORT["Abort + trả traffic về Stable"]
    METRIC -->|"Unknown"| PAUSE["Pause + escalate; không tự promote"]
    PROMOTE --> POST["Synthetic + data/business verification"]
    POST -->|"Pass"| DONE["Release accepted + audit"]
    POST -->|"Fail"| ABORT
    ABORT --> REVERT["Revert desired commit in Git + re-sync"]
    REVERT --> VERIFY["Verify stable/restore + incident report"]
~~~

**Đây là kiến trúc mục tiêu, không phải hành vi có sẵn chỉ vì cài Argo CD.** Cần triển khai từng gate, tích hợp API metrics, pipeline/công cụ nhận quyết định và các quyền tạo commit/abort. Gate lỗi phải **fail closed** đối với production critical path; không được coi “không có dữ liệu đo” là success.

## 3. Khái niệm và hệ thống liên quan

| Thành phần | Chức năng | Không được hiểu nhầm |
|---|---|---|
| CI (Continuous Integration) | Build, test, scan, xuất artifact có nguồn gốc | Không quyết định production an toàn chỉ bằng test pass |
| CD (Delivery/Deployment) | Phân phối bản đã kiểm tra qua môi trường và áp release strategy | Không đồng nghĩa lúc nào cũng tự deploy production |
| GitOps | Git lưu desired state, controller reconcile cluster | Không tự quyết định chất lượng release nếu thiếu analysis |
| ACR | Lưu, kiểm tra, phân phối image | Push thành công không có nghĩa image không có CVE |
| ACK | Chạy Pods/Services/Deployment, health & resource control | `Ready` không chứng minh nghiệp vụ thành công |
| ACK One GitOps | Hosted Argo CD đa cluster theo điều kiện sản phẩm | Synced không có nghĩa request/error SLO đạt |
| Argo Rollouts | Progressive delivery canary/blue–green; abort theo analysis | Abort không rollback RDS schema hoặc payment side effect |
| ARMS/CloudMonitor | App/infra metrics, tracing, alerts | Alert notification **không tự rollback** nếu không wiring action |
| SLS | Logs/query/alert, hỗ trợ forensic và một số SLI | Không thay thế nguồn metric release đủ mẫu |
| RAM/STS/KMS | CI/workload identity, quản lý bí mật | GitOps không nên giữ Alibaba Cloud AccessKey admin |

### 3.1. Sự khác biệt giữa deployment và release

- **Deployment**: đưa image/config mới lên môi trường, Pod mới được tạo và đủ ready.
- **Release**: cho người dùng/tenant thấy chức năng mới, điều khiển traffic/feature flag và tác động kinh doanh.
- **Promotion**: chấp thuận để tăng traffic hoặc chuyển active service.
- **Rollback**: trả một hoặc nhiều thành phần về trạng thái trước; cần nói rõ rollback **artifact, traffic, config, Git hay dữ liệu**.

Bản image mới có thể đã chạy 10 phút nhưng **feature flag** chưa bật cho khách hàng; lúc đó thay đổi đã deploy nhưng chưa release. Ngược lại, bật feature flag có thể thay đổi hành vi production ngay cả khi không tạo Pod mới.

## 4. Thiết kế cổng kiểm tra nhiều tầng

| Giai đoạn | Gate | Điều kiện PASS | FAIL / thiếu bằng chứng |
|---|---|---|---|
| Pull request | Code review, SAST, formatting, secret scan | Reviewers phù hợp, không hardcoded secret hoặc lỗi nghiêm trọng | Block merge |
| Build | Unit tests, reproducible build, SBOM | Tests pass; artifact gắn commit SHA | Block publish |
| Integration | Contract/API compatibility, Testcontainers/sandbox RDS/OSS | Kiểm thử những luồng chính và lỗi dependency | Block promotion |
| Image registry | ACR scanning, admission/signature khi edition hỗ trợ | Không có vulnerability vượt policy; digest được xác minh | Block deploy |
| IaC | Terraform/ROS plan review, deny resource destroy/critical change | Không có thay đổi phá hủy ngoài kế hoạch | Owner/security approval |
| Staging | Migration dry-run, smoke/E2E, performance representative | Kịch bản nghiệp vụ và backward compatibility đạt | Block prod |
| Pre-production | IAM/namespace/capacity/quota/budget/secret/backup | Đúng account, Region, cluster, owner, rollback available | Block production sync |
| Deploy | K8s readiness, progress, no crash/image pull errors | Pods available đúng cửa sổ chờ | Pause/abort |
| Canary | Success/error/latency/volume/security metrics trên version mới | Đạt ngưỡng và đủ mẫu | Abort nếu fail, pause nếu unknown |
| After promotion | Synthetic business transaction, database consistency, alert state | SLI và nghiệp vụ đạt trong observation window | Incident + rollback/compensation |
| Release closure | Git actual/desired revision, audit, metric baselines | Release receipt hoàn chỉnh | Không đánh dấu Completed |

**Chỉ dùng một gate “smoke HTTP 200” thường bỏ sót lỗi logic**: ví dụ ứng dụng trả 200 nhưng đã ghi hai đơn hàng, mất sự kiện RocketMQ hoặc lỗi thanh toán không đồng bộ.

### 4.1. Phân biệt hard gate và soft signal

- **Hard gate**: lỗi kiểm thử bắt buộc, secret leak, image critical vulnerability vượt chuẩn, unauthorized public bucket, không có backup trước migration phá hủy.
- **Soft signal**: thay đổi latency nhỏ trong giới hạn bình thường, tỉ lệ lỗi có dao động thống kê, cảnh báo một lần không đủ mẫu.
- **Human gate**: migration schema phức tạp, thay đổi IAM/production data, chi phí vượt budget, thay đổi có thể đảo ngược kém.
- **Kill switch**: tạm dừng promotion hoặc vô hiệu feature flag khi phát sinh rủi ro tức thì.

Nên định nghĩa trước: ai có quyền override, thời hạn ngoại lệ, bằng chứng nào được chấp thuận và khi nào bắt buộc rollback. Không dùng “emergency bypass” thường xuyên để vô hiệu hóa mọi kiểm soát.

## 5. Release SLO/SLI: đo đúng điều quyết định

**SLO** là mục tiêu hành vi dịch vụ; **SLI** là phép đo. Một số tín hiệu:

| SLI | Ví dụ tính | Cảnh báo |
|---|---|---|
| HTTP 5xx fraction | `5xx requests / total requests` | Phải có đủ mẫu và so canary với stable |
| Request success rate | `successful / total` | Không đồng nghĩa HTTP 200; lỗi nghiệp vụ có thể trả 200 |
| Latency p95 | Phân vị 95% request latency trên route chính | Tránh dùng average để che tail latency |
| Checkout/Order success | `orders committed / valid order attempts` | Có thể trễ do async workflow |
| Payment duplicates | Số payment cùng idempotency key | Dù latency tốt vẫn phải rollback |
| Queue lag/DLQ | Delay và số message lỗi | Có thể cần observation window dài |
| RDS saturation | Pool pending, DB connections, CPU, slow queries | Tăng trước khi API 5xx |
| Pod health | CrashLoopBackOff, OOMKilled, restarts | Probe sai làm mọi Pod Ready dù nghiệp vụ lỗi |
| Security events | IAM/WAF/Security Center cảnh báo liên quan release | Không luôn do code, cần tương quan thời điểm |

Ví dụ SLO **minh họa**, không phải mặc định của ARMS: endpoint đặt hàng trong 5 phút có **error rate không quá 2%**, p95 dưới **500 ms** và đủ ít nhất **100 requests thuộc riêng bản canary**. Với chỉ 5 requests mà có 0 errors, không thể kết luận “0% lỗi nên an toàn cho toàn bộ người dùng”.

### 5.1. Thế nào là một gate metric đáng tin?

Gate cần:

1. **Đúng phạm vi:** version/canary label, cluster, namespace, HTTP route và loại traffic.
2. **Đúng mẫu số:** traffic thực đã qua canary, không lấy requests của stable để pha loãng lỗi.
3. **Đủ mẫu:** yêu cầu tối thiểu số requests và thời gian để tránh false green.
4. **Đúng cửa sổ:** metrics thu sau khi traffic thật được chuyển, có warm-up thích hợp.
5. **Đúng đơn vị:** latency seconds so với ms, rate fraction so với percentage.
6. **Không mất dữ liệu:** missing/NaN/empty vector/metrics backend unavailable → **inconclusive hoặc pause**, không tự success.
7. **Đủ tín hiệu:** error, latency, business outcome, saturation; không chỉ `Pod Ready`.
8. **Có baseline:** so với stable cùng thời điểm hoặc historical window khi traffic có seasonality.

### 5.2. 5xx rate và độ nhiễu

Giả sử canary nhận 200 requests, 6 lần HTTP 5xx:

\[
\mathrm{error\ rate}=\frac{6}{200}=3\%
\]

Khi ngưỡng là 2%, canary phải **FAIL** trong window đó. Nếu stable cùng lúc có 4% lỗi do RDS ngừng hoạt động chung, một rule dựa riêng absolute threshold sẽ abort dù code mới chưa chắc gây lỗi; cần đánh giá thêm **relative difference** và global incident status. Tuy nhiên không dùng lỗi chung làm lý do tự promote: nếu dependency hỏng, **pause rollout** là lựa chọn tốt hơn.

### 5.3. Error budget và burn rate

Một dịch vụ có SLO availability 99,9% cho phép error budget khoảng 0,1% tổng requests theo cách đo tương ứng. Release gate có thể dựa trên **burn rate** nhưng cần định nghĩa cửa sổ ngắn/dài để tránh noise. Với release mới không đủ volume, quy trình nên kéo dài canary, bổ sung synthetic authorized requests hoặc yêu cầu manual review; không nâng traffic chỉ để “đủ mẫu” nếu nguy cơ cao.

## 6. Kiến trúc Alibaba Cloud CI/CD và GitOps

~~~mermaid
flowchart LR
    SRC["Java source repo: code/test/Dockerfile"] --> CI["CI: Maven/Gradle, test, SCA, SBOM"]
    CI --> ACR["Alibaba Cloud ACR: immutable image digest"]
    ACR --> DEV["Staging integration/smoke"]
    DEV --> GATE["Approval + signed release metadata"]
    GATE --> GIT["GitOps manifest repo: env/prod image digest"]
    GIT --> ARGO["ACK One GitOps / Argo CD"]
    ARGO --> ACK["ACK cluster: Rollout/Deployment"]
    ACK --> ARMS["ARMS/Prometheus metrics"]
    ACK --> SLS["SLS logs"]
    ARMS --> ANALYSIS["AnalysisRun / release controller"]
    SLS --> ANALYSIS
    ANALYSIS -->|"Promote/abort"| ACK
    ANALYSIS --> REC["Release receipt + Git revert if needed"]
~~~

Trong mô hình **GitOps**:

- Source repo chứa code Spring Boot và test.
- Image registry chứa artifact **đã build một lần**; dùng digest `sha256` để pin, tránh tag `latest` thay đổi sau khi review.
- Manifest repo/branch chứa desired environment state; update image reference qua pull request có approval.
- Argo CD đọc Git và reconcile ACK; người phát triển không cần kubeconfig production nếu workflow đã phân quyền đúng.
- Argo Rollouts là **controller riêng** xử lý progressive deployment; không phải tính năng tự xuất hiện của mọi Deployment/Argo CD.
- ARMS/SLS/Prometheus cung cấp telemetry; muốn tự rollback cần tích hợp **analysis decision** với controller/pipeline được cấp quyền.
- Sau rollback, **Git state phải phản ánh version stable** để không tái triển khai bản lỗi.

### 6.1. Sản phẩm và tiền đề

ACK One GitOps sử dụng Argo CD được quản lý trên **Fleet instance**, cho phép nhiều cluster theo điều kiện sản phẩm. Tài liệu 2026 hướng dẫn kết hợp **Argo Rollouts** hoặc **Kruise Rollouts** với ACK One GitOps để phát hành canary. Cần kiểm tra controller CRDs, network/ingress/ASM traffic management và addon version theo cluster thực. Kích hoạt GitOps còn có thể tạo **SLB/ECI tài nguyên tính phí**; không coi đây là chức năng zero-cost.

## 7. Artifact phải bất biến và truy xuất được nguồn gốc

### 7.1. Tag và digest

Hạn chế dùng:

~~~text
registry.example.invalid/shop/orders:latest
~~~

Tốt hơn:

~~~text
registry.example.invalid/shop/orders@sha256:<64-hexadecimal-digest>
~~~

Ví dụ trên dùng placeholder; thay bằng digest thật từ ACR trước khi apply. Một release receipt nên ghi:

- Git commit SHA của source.
- Build job ID và dependency lock/SBOM hash.
- Image repository + digest.
- Kết quả tests và security scan, exception approvals.
- Manifest repo commit SHA.
- Cluster/namespace/Region, rollout ID và người duyệt.
- Thời điểm promotion/abort, SLI observations và data migration ID.

**Không rebuild lại cùng tag khi rollback.** Quay lại digest đã từng được kiểm thử giúp bảo đảm artifact khớp bằng chứng trước đó.

### 7.2. Gate bảo mật trong ACR

Alibaba Cloud ACR Enterprise Edition hỗ trợ tính năng image security scanning và theo edition có khả năng chặn image rủi ro hoặc signing. Tài liệu sản phẩm tháng 10/2026 ghi một số tính năng advanced như **Cosign-compatible signing và threat blocking chỉ dành cho Advanced Edition**. Quy tắc scan/sign **phải kiểm tra edition/Region thực**; ACR Personal Edition không mặc nhiên có đầy đủ scan policy.

Với production, đặt các check:

- Không có critical/high CVE vượt risk policy, ngoại lệ có owner/expiry.
- Không có private key, .env, access token bị đóng vào image layers.
- Base image JDK/JRE còn được cập nhật; SBOM và dependencies có khả năng truy vết.
- Kiểm tra image digest và signature khi admission hỗ trợ.
- Image pull credentials qua RAM/registry integration/kubelet mechanism an toàn.
- Image registry và endpoint network cho ACK có thể truy cập trong rollout; image pull failure không nên trở thành sự cố toàn bộ.

## 8. Ví dụ cổng CI cho ứng dụng Spring Boot

Giả định dự án Maven, pipeline có công cụ scanning đã được cấu hình. Shell mẫu dưới đây **không tự triển khai quét bảo mật**; các bước scan là yêu cầu dành cho hệ CI thật:

~~~bash
# Chạy trong CI runner được cô lập, không dùng production credentials.
set -eu

mvn -B -ntp clean verify

# Những gate tiếp theo phải được CI tích hợp thật:
# - SAST, dependency/secret/license scan
# - SBOM và kiểm tra provenance
# - Dockerfile/image scan và policy ACR
# - API contract/integration test với RDS/OSS sandbox
# - security/IaC/manifest validation

echo "Tests passed; release only after security gates report PASS"
~~~

Đối với integration tests dùng RDS/OSS, tài khoản sandbox và dữ liệu giả; không để các integration tests tự động xóa RDS/OSS production. Job build không nên có RAM quyền thay security group, xóa bucket hoặc apply Terraform.

### 8.1. Vì sao Gradle/Maven build pass chưa đủ?

- JPA migration có thể phá schema khi chạy trong RDS thật.
- Một dependency mới có critical vulnerability không được unit test phát hiện.
- Application profile production có sai secret/region/endpoint.
- Pod có memory limit thấp hơn máy developer gây OOM.
- Config/feature flags có thể bật nhầm chức năng chưa có backend support.
- Hệ thống event-driven có thể bị duplicate consumption hoặc backlog sau rollout.

Mỗi vấn đề cần **gate chuyên biệt**, không thể gói tất cả trong một boolean `testsPassed`.

## 9. Spring Boot health endpoints cho Kubernetes

Spring Boot Actuator hỗ trợ **liveness** và **readiness** riêng. Trong Kubernetes, có thể dùng:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
  endpoints:
    web:
      exposure:
        include: health,info

server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Trong các phiên bản hỗ trợ, `add-additional-paths: true` cho phép `/livez` và `/readyz` trên **main server port**, tránh trường hợp management port khỏe nhưng HTTP connector xử lý nghiệp vụ bị kẹt. Không công khai details health, env, metrics hay actuator endpoints nhạy cảm ra Internet.

### 9.1. Liveness, readiness, startup khác nhau

| Probe | Câu hỏi | Nếu FAIL |
|---|---|---|
| `startupProbe` | Ứng dụng đã hoàn tất khởi tạo chưa? | Kubelet thử lại trong ngưỡng, sau đó restart nếu quá thời hạn |
| `livenessProbe` | Tiến trình có bị hỏng và cần restart? | Kubelet có thể restart container |
| `readinessProbe` | Instance có sẵn sàng nhận traffic? | Pod bị rút khỏi endpoint routing cho tới khi lại Ready |

Không đưa RDS hoặc API bên ngoài vào **liveness** một cách máy móc: khi RDS lỗi chung, mọi Pod bị restart tạo cascading failures. Readiness cũng cần cân nhắc dependency có thể phục hồi, circuit breaker và tính chất optional/critical. **Health probe PASS không tự chứng minh API business success**.

### 9.2. Deployment RollingUpdate mẫu

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop-prod
  labels:
    app: order-api
spec:
  replicas: 4
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: registry.example.invalid/shop/order-api:release-candidate
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          startupProbe:
            httpGet:
              path: /livez
              port: http
            failureThreshold: 30
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
~~~

**Đây là manifest minh họa**: namespace, registry/image, service account, security context, network policy, request/limit và secret refs cần cấu hình theo môi trường. Dòng `image: ...:release-candidate` là placeholder để giảng giải; trong GitOps production nên dùng digest bất biến. Không copy manifest nguyên văn rồi kỳ vọng image tồn tại.

`maxUnavailable: 0` chỉ đảm bảo nguyên tắc rolling-update availability ở mức số replicas khi capacity/probes hoạt động, **không cam kết zero downtime**; application readiness sai, resource quota không đủ hoặc lỗi connection draining vẫn có thể gây 5xx.

## 10. Kiểm tra trạng thái native Kubernetes và giới hạn rollback

Các lệnh chẩn đoán theo quyền được cấp:

~~~bash
kubectl -n shop-prod get deployment order-api
kubectl -n shop-prod get pods -l app=order-api
kubectl -n shop-prod rollout status deployment/order-api --timeout=10m
kubectl -n shop-prod describe deployment order-api
kubectl -n shop-prod rollout history deployment/order-api
~~~

Kubernetes Deployment có `progressDeadlineSeconds` (mặc định 600s nếu không thay). Nếu không tiến triển, điều kiện `Progressing=False`, `reason=ProgressDeadlineExceeded` được ghi. **Kubernetes chỉ báo điều kiện này, không tự rollback**. Một higher-level orchestrator phải kiểm tra exit code/condition rồi quyết định action.

### 10.1. `kubectl rollout undo`

~~~bash
# Chỉ dùng khi được operator cho phép và biết đây là Deployment
# không có controller GitOps đang tự đồng bộ về bản lỗi.
kubectl -n shop-prod rollout undo deployment/order-api

kubectl -n shop-prod rollout status deployment/order-api --timeout=10m
~~~

Đây là thao tác rollback imperative cho Kubernetes Deployment, **không rollback database, secrets hoặc Terraform**. Khi Argo CD auto-sync/selfHeal đang quản lý Deployment, live change bằng `kubectl rollout undo` có thể bị reconcile trở lại desired state trong Git. Vì thế nên **revert manifest commit** (hoặc tạo commit chỉ lại image digest trước đó) và xác minh Argo CD sync/health thay vì coi `kubectl rollout undo` là giải pháp bền vững.

### 10.2. Revision history không phải backup

`revisionHistoryLimit` giữ lại ReplicaSets phục vụ rollback manifest template khi còn có thể, nhưng không đảm bảo old image còn trong registry, ConfigMap/Secret cũ còn tồn tại hoặc RDS schema rollback được. Muốn rollback thực tế cần **artifact retention + config retention + data migration policy**.

## 11. ACK One GitOps và Argo CD: Git là nguồn chân lý

GitOps mô tả trạng thái mong muốn bằng Git: một PR update image digest của `order-api` trong manifest repo production; Argo CD phát hiện drift và đưa ACK về trạng thái đó.

Ví dụ **Application** tối giản cho Argo CD/ACK One được cấu hình sẵn:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-prod
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.invalid/platform/manifests.git
    targetRevision: main
    path: apps/order-api/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-prod
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
~~~

**Giới hạn:** domain/manifest path giả định, Argo CD project `production`, repository credentials, destination cluster và namespace phải tồn tại/cấp quyền. `destination.server` trên chỉ phù hợp khi Application được sync tới cluster nội bộ tương ứng; ACK One Fleet đa cluster cần server/name theo cấu hình **registered destination cluster**. Không dùng một Application manifest mẫu để suy đoán đã chọn đúng production cluster.

### 11.1. Các cờ dễ gây tác dụng ngoài ý muốn

- `automated.enabled: true`: Argo CD chủ động đồng bộ desired state khi phù hợp.
- `selfHeal: true`: thay đổi trực tiếp ở cluster có thể bị đưa lại theo Git.
- `prune: true`: xóa những objects Argo CD quản lý không còn trong Git, cần cân nhắc kỹ với resources stateful/PVC, shared services.
- `targetRevision: main`: luôn theo nhánh, thuận lợi GitOps; để rollback phải update **commit desired** hoặc pin về commit/revision được duyệt.
- Argo CD **không thực hiện auto-sync lại cùng commit và tham số vô hạn** trong mọi điều kiện; một failed sync có semantics retry riêng. Cần xem trạng thái thực.

**Quan trọng:** tài liệu Argo CD ghi rõ **lệnh Argo CD rollback không thực hiện được khi automated sync đang bật**. Cách bền vững là **Git revert hoặc PR cập nhật image digest về stable**, sau đó để reconcile. Với incident cần giảm tác động ngay, controller rollout có thể abort traffic trước, nhưng vẫn phải xử lý desired Git state.

### 11.2. Dấu hiệu chưa thể đóng release

| Argo CD status | Ý nghĩa | Có đủ để kết luận thành công? |
|---|---|---|
| `Synced` | Live resources khớp manifests mong muốn theo controller | Chưa |
| `Healthy` | Health assessment của resource đạt điều kiện | Chưa |
| `OutOfSync` | Git/live diff, có thể chưa deploy đúng | Không |
| `Degraded` | Một hoặc nhiều resources bất thường | Không |
| `Missing` | Resource mong đợi thiếu | Không |
| `SyncFailed` | Đợt sync không thành công | Không |

Sau `Synced+Healthy` vẫn cần **release acceptance gate** đo SLI và nghiệp vụ. Khi rollback đã được quyết định, phải xác minh **Git commit trỏ stable** và cluster thực trở về stable, không chỉ nhìn event “abort succeeded”.

## 12. Canary, rolling và blue–green chọn thế nào?

| Chiến lược | Cách triển khai | Ưu điểm | Rủi ro |
|---|---|---|---|
| RollingUpdate | Lần lượt đổi Pods theo maxSurge/maxUnavailable | Đơn giản, sẵn có trong Deployment | Không điều khiển chính xác % traffic theo version |
| Canary | Cho ít traffic dùng phiên bản mới, đo rồi mở rộng | Giảm blast radius và thu thập metric | Cần đủ traffic, metric labels, controller/router |
| Blue–green | Tạo hai stack, chuyển active service sang Green | Trở về Blue nhanh nếu còn giữ stack | Tốn tài nguyên, DB schema/side effects vẫn chung |
| Feature flags | Bật theo tenant/cohort/user, không cần đổi Pods | Rollback hành vi nhanh | Cần hệ flags đáng tin, kiểm tra cross-version |
| Shadow traffic | Sao chép request để kiểm tra Green không ảnh hưởng | Phát hiện vấn đề trước promotion | Nguy cơ side effects/PII nếu shadow không read-only |

### 12.1. Tại sao “5% canary” có thể không chính xác?

Nếu Argo Rollouts dùng canary `setWeight: 5` **mà không tích hợp traffic router** (Istio/ALB/NGINX/SMI theo khả năng), controller có thể điều khiển tỷ lệ bằng **số Pod canary**, không bảo đảm chính xác 5% requests. Load distribution, sticky session và HPA gây sai lệch. Muốn 5% **real requests**, cần tích hợp router hỗ trợ weighted routing và xác minh metrics per-version.

### 12.2. Phân loại người dùng và state

Một request canary có thể ghi vào **cùng RDS/OSS/RocketMQ** với stable. Nếu code mới viết schema hoặc message không tương thích, chỉ 5% traffic vẫn có thể ảnh hưởng **100% dữ liệu chung**. Progressive delivery giảm blast radius traffic, **không tự tách dữ liệu**.

## 13. Argo Rollouts: chiến lược canary từng nấc

ACK One GitOps có tài liệu kết hợp **Argo Rollouts** để triển khai canary qua Git commits, promotion thủ công hoặc tự động dựa trên metrics. Phải cài Argo Rollouts controller/CRDs, chọn traffic routing integration và cấu hình quyền trước.

Một đoạn Rollout **mang tính mô tả cấu trúc**, không đủ để apply riêng:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: order-api
  namespace: shop-prod
spec:
  replicas: 6
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: order-api
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/shop/order-api:release-candidate
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
  strategy:
    canary:
      # Nếu chưa có trafficRouting tương thích, setWeight có thể
      # chỉ tương ứng tỷ lệ replica, không đúng tỷ lệ requests.
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: order-api-release-gate
        - setWeight: 25
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: order-api-release-gate
        - setWeight: 100
~~~

Đây là ví dụ để hiểu logic bước canary; production còn cần **Service, traffic router/plugin, labels/metric collection, resource limits, startup/liveness probes, termination handling, đủ replica capacity, DNS, GitOps ownership** và một `AnalysisTemplate` hợp lệ. Một AnalysisTemplate có thể đặt trong cùng namespace hoặc cluster-scope theo đúng reference/version.

### 13.1. Ý nghĩa các trạng thái

- **Healthy/Progressing/Paused** khác nhau với Deployment; dùng `kubectl argo rollouts get rollout` khi plugin được cài.
- **Promote** quyết định tiến tới bước tiếp; không thực hiện khi metric chưa đủ mẫu hoặc approval thiếu.
- **Abort** ngăn tiến thêm/đưa traffic trở lại stable theo chiến lược và routing integration. Cần kiểm chứng traffic thật.
- **Failed AnalysisRun** có thể khiến Rollout abort tự động theo `failureLimit`/conditions.
- **Inconclusive/metric error** phải được vận hành theo chính sách: thường pause/escalate hoặc abort bảo thủ, không coi là success.
- **Không phải mọi abort đều là hoàn tác Git**; cập nhật desired image/version stable trong Git để tránh controller tái thử bản lỗi.

### 13.2. Công cụ quan sát

~~~bash
# Chỉ khi Argo Rollouts kubectl plugin đã được cài.
kubectl argo rollouts get rollout order-api -n shop-prod
kubectl argo rollouts get rollout order-api -n shop-prod --watch

# Quan sát metrics/analysis độc lập:
kubectl -n shop-prod get analysisruns
kubectl -n shop-prod describe rollout order-api
~~~

Không dùng `kubectl rollout undo deployment/order-api` để thao tác trên **Argo Rollouts CRD**: đây là resource/logic controller khác nhau.

## 14. AnalysisTemplate: cổng đo sau khi có traffic

**AnalysisTemplate** định nghĩa một hoặc nhiều metrics, interval/count, successCondition/failureCondition/failureLimit và provider. Ví dụ bên dưới giả định Prometheus-compatible endpoint đã expose đúng các metrics Spring/mesh theo version:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: order-api-release-gate
  namespace: shop-prod
spec:
  metrics:
    - name: canary-error-fraction
      interval: 60s
      count: 3
      failureLimit: 0
      # Chỉ pass khi kết quả là một số <= 2%.
      successCondition: "len(result) == 1 && !isNaN(result[0]) && result[0] <= 0.02"
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc.cluster.local:9090
          query: |
            (
              sum(rate(http_server_requests_seconds_count{
                job="order-api-canary",status=~"5.."
              }[5m])) or vector(0)
            )
            /
            sum(rate(http_server_requests_seconds_count{
              job="order-api-canary"
            }[5m]))
    - name: canary-minimum-requests
      interval: 60s
      count: 3
      failureLimit: 0
      successCondition: "len(result) == 1 && result[0] >= 100"
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc.cluster.local:9090
          query: |
            sum(increase(http_server_requests_seconds_count{
              job="order-api-canary"
            }[5m]))
~~~

**Đây là mẫu cần điều chỉnh/kiểm thử với controller và metric backend thật, không phải chính sách production đã xác minh.** Cần chú ý:

- Prometheus/Micrometer có thể dùng metric label `job`, `status`, `uri`, `application` hoặc khác; **kiểm tra tên metric thực trên /actuator/prometheus và Prometheus UI** trước.
- Nhánh `or vector(0)` ở tử số cho phép **không có series 5xx** được hiểu là 0 lỗi khi mẫu số có request thực. Nếu mẫu số rỗng hoặc bằng 0, kết quả có thể rỗng/NaN; điều kiện `len(result) == 1 && !isNaN(...)` và gate tối thiểu 100 requests vẫn phải ngăn false green.
- Cần metrics **riêng canary**, không gộp stable. Nếu route metric không có label canary, không dùng rule này.
- Với empty vector/NaN/Inf phải xử lý **fail-closed hoặc Inconclusive**, tránh kết luận success do mẫu số 0. Cú pháp biểu thức `successCondition` phụ thuộc **expr version** của Argo Rollouts; xác minh đúng version và test một query không có dữ liệu.
- `failureLimit: 0` làm analysis thất bại khi không thỏa successCondition trong phép đo đã được phân loại là Failed. Nếu muốn **pause khi thiếu traffic**, xây controller/analysis policy riêng phân biệt `Failed` với `Inconclusive/Error`; mẫu strict trên có thể abort khi dưới 100 requests thay vì chờ — lựa chọn bảo thủ, cần review.
- Một số Prometheus không expose `http_server_requests_seconds_count` theo naming/legacy metrics như mẫu; với Spring Boot 3 + Micrometer có thể cấu hình metric phù hợp.
- `count: 3` và `interval: 60s` chỉ có ý nghĩa khi có thời gian/warm-up đủ dài; không bảo đảm ba phép đo độc lập thống kê.
- Địa chỉ Prometheus nội bộ mẫu phải đúng DNS/permissions. Không mở Prometheus public hoặc đặt API token trong Git plain text.
- Giới hạn lỗi 2% là **ví dụ**, không phải SLO bắt buộc của Alibaba Cloud.

### 14.1. Phân biệt loại kết quả analysis

| Trạng thái | Diễn giải | Hành động an toàn đề xuất |
|---|---|---|
| `Successful`, đủ mẫu | Chỉ số đáp ứng policy | Promote theo từng nấc, tiếp tục quan sát |
| `Failed` | Chỉ số vượt ngưỡng/tính năng lỗi | Abort, bảo toàn stable traffic |
| `Error` | Không truy cập metric provider hoặc query lỗi | Pause/retry hữu hạn hoặc abort bảo thủ theo policy |
| `Inconclusive` | Không đủ kết luận dù query có kết quả | Cần người/automation có policy quyết định |
| `Running` | Chưa đủ thời gian/các phép đo | Không tự nhận release hoàn thành |

Theo tài liệu Argo Rollouts, một analysis có thể `Inconclusive` khi không thỏa điều kiện thành công lẫn thất bại hoặc đo lường chưa đủ; với `failureLimit`/`consecutiveSuccessLimit` logic riêng, cần tránh gắn mọi “không xanh” thành “đỏ” mà mất khả năng điều tra. Hệ thống automation phải có **timeout tổng** để không chờ vô hạn nếu metrics source hỏng.

## 15. Blue–green: kiểm tra trước và sau chuyển traffic

**Argo Rollouts blueGreen** tạo một **preview** và một **active Service**. Khi Green sẵn sàng, có thể chạy `prePromotionAnalysis` trước khi chuyển active traffic và `postPromotionAnalysis` sau khi chuyển.

~~~yaml
# Trích đoạn Rollout strategy; cần Rollout, Services, controller đầy đủ.
strategy:
  blueGreen:
    activeService: order-api-active
    previewService: order-api-preview
    autoPromotionEnabled: false
    scaleDownDelaySeconds: 600
    prePromotionAnalysis:
      templates:
        - templateName: order-api-smoke-check
    postPromotionAnalysis:
      templates:
        - templateName: order-api-release-gate
~~~

Các điểm vận hành:

1. **Preview Green** có thể được smoke-test qua địa chỉ riêng, không ảnh hưởng khách hàng.
2. `autoPromotionEnabled: false` tạo điểm quyết định manual trước khi chuyển active.
3. `postPromotionAnalysis` thất bại có thể khiến controller abort và chuyển active Service về stable ReplicaSet (theo config).
4. `scaleDownDelaySeconds` tạo cửa sổ giữ old ReplicaSet; không phải bản backup database.
5. Nếu database migration đã xóa cột dữ liệu, việc đổi Service trở lại **không cứu dữ liệu**.
6. Phải cập nhật Git desired image về stable sau rollback khi GitOps auto-sync vẫn active.

Nếu nghiệp vụ yêu cầu zero-downtime cao, cần kiểm tra **đường kết nối đang mở, ALB/Ingress connection draining, DNS/cache, sessions và background consumers**. Blue–green chỉ chuyển target theo Service không tự xử lý business side effects.

## 16. Monitoring Alibaba Cloud: ARMS, SLS và CloudMonitor

### 16.1. ARMS application monitoring

**ARMS Application Monitoring** thu thập latency, request success, downstream dependencies và tracing của ứng dụng Java trên ACK/ECS khi agent/instrumentation đã được cấu hình. Tài liệu Alibaba Cloud 2026 cho phép tạo alert rule với **static/dynamic thresholds**, gắn notification policy và filter theo ứng dụng/metric.

Một alert P1 trong ARMS **không tự động gọi rollback controller**. Để dùng làm release gate, cần:

- Xuất hoặc truy vấn metric từ nguồn được Argo Rollouts/automation hỗ trợ (Prometheus-compatible nếu có).
- Hoặc xây một **release decision service** có API đọc ARMS/CloudMonitor alerts theo authentication/permissions.
- Xác định threshold, window, phạm vi canary/stable và valid measurement.
- Gắn quyết định với rollout ID/Git commit, không áp alert cũ cho release mới.
- Ghi audit và trao quyền điều khiển canary cho controller với phạm vi tối thiểu.

### 16.2. SLS structured logs

Java log JSON nên có `service`, `environment`, `version`, `requestId`, `traceId`, `event` và `errorCode`, không ghi raw Authorization header, database password hay dữ liệu khách hàng. SLS dùng để:

- Tìm lỗi theo `releaseVersion`/`pod`/`traceId`.
- Xem lỗi business `payment_duplicate` hoặc `order_persist_failed`.
- Xác minh event đã được gửi/nhận sau rollback.
- Lập timeline sự cố/triage chính xác.

Nếu SLS bị trễ ingestion, không để query trả zero errors trở thành false green. Gate phải kiểm tra **data freshness và ingest lag**.

### 16.3. CloudMonitor, ACK và dependency health

- ACK Pods: desired/ready, OOMKilled, RestartCount, pending/scheduling errors.
- ECS/ACK nodes: CPU/memory/disk/network/quota.
- RDS: connection count, CPU, slow query, storage, replication lag.
- OSS: 4xx/5xx requests, access denial, request latency khi có metrics.
- RocketMQ/queue: consumer lag, DLQ count và delivery failures.
- ALB: 5xx, target health, latency, per-route health khi tính năng có.
- Security Center/WAF: security event spike liên quan image/endpoint.

Cần tổng hợp **cùng time window** với release; một vài chỉ số hạ tầng trở xấu có thể là nguyên nhân chung không do code mới. Vẫn nên **pause promotion** để tránh làm nặng sự cố.

## 17. Tự động abort và rollback: một state machine có rào chắn

Một controller/pipeline có thể được thiết kế với trạng thái:

~~~text
PENDING_APPROVAL
  -> DEPLOYING
  -> WARMING_UP
  -> CANARY_OBSERVING
      -> PASS  -> PROMOTING -> VERIFYING -> ACCEPTED
      -> FAIL  -> ABORTING  -> STABLE_VERIFY -> REVERT_GIT -> INCIDENT
      -> UNKNOWN -> PAUSED_REVIEW
  -> (timeout) -> ABORTING / MANUAL_INTERVENTION
~~~

Quy tắc:

1. **Tác động sớm:** ngăn tăng traffic (pause) ngay khi SLI/telemetry bất thường.
2. **Abort theo metric** khi có bằng chứng version mới xấu, nhất là lỗi nghiệp vụ hoặc integrity.
3. **Đảm bảo một controller duy nhất** ra quyết định trên rollout; tránh pipeline Jenkins và Argo Rollouts cùng promote/undo cạnh tranh.
4. **Idempotent automation**: hai lần nhận cùng alert không được tạo hai commit revert hoặc hai rollout lặp.
5. **Dùng stable digest đã ghi nhận**, không `latest` hoặc version “gần đúng”.
6. **Không xóa tài nguyên/stateful data** chỉ để hoàn tất rollback giao diện.
7. **Xác minh hiệu lực**: stable nhận traffic, 5xx/latency hồi phục, Git desired state khớp, database/data queue còn nhất quán.
8. **Nếu rollback không giúp**, chuyển incident sang dependency/infrastructure, đừng vòng lặp rollback–redeploy.

### 17.1. Phân biệt các kiểu rollback

| Kiểu | Cái được đảo | Cái chưa đảo |
|---|---|---|
| Canary abort | Tỷ lệ/đường traffic về stable theo controller | Git, RDS schema, dữ liệu |
| `kubectl rollout undo` | ReplicaSet/template Deployment (tùy history) | GitOps desired state, DB migration |
| Git revert manifest | Desired version/config trong Git | Dữ liệu, secret đã xoay, resource ngoài Git |
| Feature flag off | Hành vi mới của code theo flag | Writes và side effects đã xảy ra |
| Blue–green switch back | Active traffic về Blue | Green writes, shared RDS/OSS changes |
| Database rollback | Phải có migration/restore/compensation chuyên biệt | Có thể mất dữ liệu mới nếu thiếu reconciliation |
| IaC rollback | Hạ tầng về configuration trước (nếu có thể) | Dữ liệu stateful có thể không phục hồi đơn giản |

### 17.2. Tránh GitOps rollback loop

Kịch bản sai:

1. Git desired image = `v2`.
2. Argo CD auto-sync triển khai `v2`.
3. Metric xấu, script chạy `kubectl rollout undo` → cluster tạm trở `v1`.
4. Argo CD `selfHeal` phát hiện OutOfSync, **đưa cluster về `v2`**.
5. Hệ thống tiếp tục lỗi.

Kịch bản đúng:

1. Argo Rollouts/controller **abort traffic** về stable ngay khi policy quyết định.
2. Release automation tạo Git revert/PR về **stable image digest** với quyền được ủy quyền, theo change policy.
3. Argo CD sync commit đã duyệt, quay về stable desired state.
4. Xác minh traffic/image digest thực, state cluster và dữ liệu.
5. Khóa promotion của v2 cho đến khi có RCA và change mới.

Với quy trình production cần human approval, **auto abort traffic vẫn có thể thực hiện trước**, còn Git revert có thể yêu cầu approval; phải thiết kế thời gian phản ứng và quyền cụ thể. Không cấp bot quyền sửa mọi branch/prod manifest chỉ để rollback một service.

## 18. Xác nhận sau triển khai: thế nào mới gọi là thành công?

Sau khi canary/blue–green promotion, một **release acceptance gate** phải chạy riêng.

### 18.1. Bốn lớp xác nhận

| Lớp | Ví dụ kiểm tra | Kết luận |
|---|---|---|
| **Deployment state** | Argo CD Synced/Healthy, Pods Ready, rollout complete | Hạ tầng đã nhận revision mong đợi |
| **Technical telemetry** | 5xx, p95/p99, CPU/memory, RDS pool pending, error logs | Dịch vụ có đang xử lý request ổn định? |
| **Business correctness** | Tạo đơn, tính tổng tiền, payment idempotency, OSS invoice upload, queue publish/consume | Chức năng thật có đúng? |
| **Operational readiness** | Alerts, dashboards, log/trace correlation, backup, owner, cost drift | Có thể vận hành và ứng phó sự cố? |

### 18.2. Synthetic tests phải an toàn

Với API đặt hàng:

1. Dùng **test tenant/account** và idempotency key riêng, không tạo giao dịch tiền thật.
2. Kiểm tra endpoint `GET /health` chỉ là tầng đầu.
3. Chạy `POST /orders` trên dữ liệu sandbox/marked test, xác minh record RDS, object OSS và event queue tương ứng.
4. Gửi cùng idempotency key lần hai, xác minh **không tạo hai payment/order**.
5. Kiểm tra quyền user/tenant, không chỉ HTTP 200.
6. Có cleanup/TTL cho dữ liệu test và tracing tag để không làm nhiễu business dashboards.
7. Không chạy destructive SQL hoặc refund thật trong synthetic probe.

Không để một synthetic test do pipeline thất bại khiến production bị rollback **trong khi chính test đang lỗi độc lập** mà không có quy trình phân biệt. Dùng cả metric thực, synthetic probe và test runner health.

### 18.3. Observation window

Ví dụ release canary có 5 phút ở 5% + 10 phút ở 25% + 30 phút full traffic. Thời gian chỉ minh họa: một số lỗi queue/backoffice chỉ xuất hiện theo giờ/ngày; acceptance window cần theo **độ trễ business process**. Release “accepted” vẫn cần **post-release monitoring**; khi phát hiện delayed corruption, có thể phải disable feature và restore/compensate thay vì đơn giản undo image.

## 19. Xử lý thay đổi database và dữ liệu khi rollback

Đây là giới hạn nghiêm trọng nhất của rollout tự động. Một Java release thay schema RDS, key/value trong Redis/Tair, OSS object format hoặc event schema có thể làm stable version không đọc được dữ liệu sau khi rollback.

### 19.1. Expand–migrate–contract

Lộ trình an toàn hơn:

1. **Expand:** thêm cột/bảng/index hoặc trường message mới theo cách backward-compatible; old code vẫn hoạt động.
2. **Migrate/backfill:** chuyển dữ liệu với checkpoint, giới hạn load RDS, có backups/PITR và test restore.
3. **Deploy:** new Java code đọc cả cũ/mới hoặc ghi hai định dạng trong giai đoạn chuyển.
4. **Validate:** đo record counts, checksums/business invariants, slow queries, queue lag.
5. **Contract:** loại bỏ cột/format cũ **sau nhiều release**, khi không còn client/stable version cần.
6. **Rollback plan:** nếu v2 lỗi, v1 vẫn đọc schema hiện tại và không mất writes mới.

Không ghép migration `DROP COLUMN` vào cùng release với canary 5% mà cho rằng abort traffic sẽ hoàn tác DDL. Mỗi bước dữ liệu cần owner/DBA approval khi rủi ro cao.

### 19.2. Event/async workflows

ACK Spring Boot consumers có thể xử lý event RocketMQ/Message Queue trong lúc canary chỉ 5% HTTP. Số replica consumer không nhất thiết chia theo HTTP route. Cần:

- Tách hoặc kiểm soát rollout của consumers.
- Schema registry/version compatibility.
- Idempotency key và exactly-once **nghiệp vụ** theo design, không dựa vào delivery “at least once”.
- DLQ/lag monitoring.
- Stop/drain consumers trước cutover/rollback nếu có side effects.
- Kiểm tra backlog sau rollback trước khi tuyên bố hệ thống ổn định.

### 19.3. RDS/OSS backup là điều kiện cho release không thể đảo

Nếu migration cần destructive change, gate trước deploy phải yêu cầu backup ID, timestamp, test restore, RPO/RTO và owner approval. Nếu đường rollback không có vì dữ liệu đã biến đổi, rollout nên **dừng ở staging**, không đặt hy vọng vào `rollout undo`.

## 20. Quyền truy cập, audit và chống tấn công chuỗi cung ứng

### 20.1. Phân quyền theo chức năng

- **CI build service:** đọc source, chạy tests, push image tới ACR namespace được phép; không có quyền apply production/modify RAM.
- **GitOps controller:** đọc manifests và reconcile đúng namespace/cluster, quyền tối thiểu; không cấp toàn account admin.
- **Release approver:** quyền approve production trong branch protection/change workflow, không cần nắm kubeconfig root.
- **Rollout controller:** quyền tạo/đổi Rollouts/AnalysisRuns/Services theo phạm vi, metric credentials được giới hạn.
- **Application workload:** quyền RAM/STS cho OSS/RDS/other APIs theo nghiệp vụ; không dùng identity của CI.
- **Security/DBA:** approve critical security/data migrations, theo vai trò.

Dùng RAM roles và short-lived credentials khi tích hợp với Alibaba Cloud; secrets trong **KMS/Secrets Manager** hoặc cơ chế được phê duyệt, không commit `kubeconfig`, AccessKey, registry password hoặc JWT vào Git. Với Kubernetes, secret access qua RBAC và namespace scope; một Argo CD Application chỉ nên được phép deploy resources theo AppProject policies.

### 20.2. Protect the pipeline itself

- Protected branches/tags, CODEOWNERS/required reviews, artifact provenance, dependency pinning.
- Image digest pin và scan policy; không deploy tag `latest`.
- Restrict webhooks từ CI vào release automation; kiểm tra chữ ký và repo origin.
- Không cho PR từ fork không tin cậy chạy với production secrets.
- Không tự động prune PVC/PV, OSS hoặc RDS cùng app deployment nếu không có data lifecycle riêng.
- GitOps manifests có review và policy-as-code; Argo CD admin actions được audit.
- Ghi release receipt, Git commit IDs, actor, decision, metrics/window, abort reason, data validation và rollback result.

### 20.3. Nguy cơ automation sai quyền

Một bot có khả năng thay GitOps manifest nhiều dịch vụ có thể làm rolling outage toàn cluster. Một webhook nhận “alert fired” không xác thực nguồn có thể bị lạm dụng để liên tục rollback. Cần authN/authZ, signature verification, rate limiting, idempotent operations, per-application policy và circuit breaker.

## 21. Rollback có thật sự tự động khi nào?

Có ít nhất bốn cấp độ:

| Mức | Ví dụ | Có tự động không? |
|---|---|---|
| **Cảnh báo** | ARMS gửi DingTalk khi 5xx cao | **Không**; chỉ thông báo |
| **Dừng tiến độ** | Pipeline không tăng từ canary 5% lên 25% | Có nếu gate đã nối với controller |
| **Abort và trả traffic về stable** | Argo Rollouts AnalysisRun Failed, controller đổi routing/selector | Có theo strategy/config |
| **Đảo desired state Git và xác nhận business** | Automation tạo revert commit + Argo CD sync + smoke/data checks | Chỉ khi đã triển khai orchestration/approval cụ thể |

Một hệ thống chỉ có Deployment + ARMS Alert Rules **không thể tự nhận là đã có rollback tự động**. Tài liệu Kubernetes ghi `ProgressDeadlineExceeded` **chỉ là status condition**; muốn rollback phải có hành động của controller/pipeline.

### 21.1. Quy tắc khi tự động hóa quyết định

1. Chỉ quyết định với **metric label, sample volume và window** hợp lệ.
2. Khi Prometheus/ARMS/SLS timeout, **không promote**; pause và báo người chịu trách nhiệm.
3. Với severe security/integrity event, ưu tiên abort, có thể disable feature flag và cách ly traffic.
4. Nếu stable cũng lỗi, không đẩy canary lên 100% chỉ vì tỉ lệ hai bên tương tự.
5. Sau abort kiểm tra **actual traffic** và ứng dụng đang chạy version nào.
6. Tạo Git rollback chỉ cho path/version được cấp quyền, không rewrite cả repo tùy tiện.
7. Nếu data migration không thể đảo, chuyển manual incident/compensation plan.
8. Ghi rõ ai đã duyệt override, threshold nào không được thỏa và vì sao.

## 22. Runbook khi phát hành thất bại

### 22.1. Bước đầu: xác định phạm vi

1. Ghi release ID, image digest, source/manifest commits, cluster/namespace, rollout ID và observation window.
2. Xác nhận phiên bản đang chiếm traffic stable/canary bằng metrics/router/ingress logs.
3. Xem ARMS p95/5xx, SLS errors, RDS, ACK Pods/ALB targets và business metrics.
4. Phân biệt lỗi **code mới**, **DB dependency chung**, **image pull/secret**, **readiness**, **mesh traffic routing**, **probe sai**, **metric backend lỗi**.
5. Nếu có dữ liệu sai/side effects, dừng hành động phá hủy và kích hoạt data integrity incident.

### 22.2. Hành động theo loại lỗi

| Triệu chứng | Hành động hợp lý | Chứng cứ xác nhận |
|---|---|---|
| ImagePullBackOff/CrashLoop | Dừng rollout, kiểm tra ACR/secret/runtime | Events, pod logs, image digest |
| Readiness thất bại | Không tăng traffic, sửa probe/config | Pod endpoints/health |
| 5xx canary tăng; stable bình thường | Abort về stable, revert desired Git | Per-version error rate và route |
| p95 canary tăng nhưng sample ít | Pause, tăng observation hoặc manual review | Số request, per-route histograms |
| ARMS/Prometheus outage | Pause; telemetry gate fail closed | Metric provider errors/data freshness |
| RDS toàn cụm lỗi | Không “rollback code” liên tục; incident dependency | Stable/canary cùng xấu, RDS metrics |
| Data corruption/payment duplicate | Stop writes/feature, bảo toàn chứng cứ, data reconciliation | DB business invariants |
| GitOps OutOfSync sau manual rollback | Revert Git, resync và verify | Commit hash/Argo CD status |
| Rollout abort nhưng traffic vẫn vào canary | Kiểm tra ingress/mesh router/sticky sessions/cache | Real traffic and request labels |
| Dựng lại stable mà image đã bị xóa | Restore artifact từ registry retention/DR | Digest và pull thành công |

### 22.3. Không tạo rollback storm

Nếu pipeline auto rollback rồi Argo CD self-heal deploy lại v2, automation chạy mãi, làm tăng outage. Thiết lập lock/lease per application, release ID, cooldown period và unique Git revert commit. Chỉ cho phép một incident automation thao tác cùng service tại một thời điểm. Khi gate tiếp tục fail sau rollback, chuyển **manual review**, không tự cập nhật Git qua lại.

## 23. Chi phí và năng lực khi progressive delivery

| Thành phần | Phát sinh | Cách kiểm soát |
|---|---|---|
| ACR Enterprise | Registry storage, network, image scanning/signing theo edition | Retention, scan only needed digests, budget |
| ACK One GitOps | Fleet/SLB/ECI resources và liên quan | Kiểm tra pricing và idle resources |
| ACK canary/blue–green | Pod replicas của stable + canary/Green cùng lúc | Peak quota, requests/limits và HPA capacity |
| ALB/Ingress/ASM | Listener, gateway, routing, sidecars | Bandwidth, latency, connections |
| ARMS/Prometheus | Metrics/traces cardinality và retention | Không gắn user ID làm metric label |
| SLS | Log ingestion/storage/query | Structured logs, retention, index phù hợp |
| RDS/OSS test | Staging replicas, backups, data copy/restore | Xóa sandbox resources theo TTL |
| Release retries | Rebuild/repull và network traffic | Retry budget, cache và rollback cooldown |

Nếu canary 10% cần gấp đôi số Pod ở giai đoạn blue–green, phải kiểm tra quota vCPU/ENI/IP và RDS connection budget. Một rollout dùng `maxSurge` có thể vướng cluster capacity khiến `ProgressDeadlineExceeded` dù ứng dụng không lỗi; cần phân biệt capacity gate với app quality gate.

## 24. Thực hành: pipeline canary an toàn cho Spring Boot trên ACK

**Bối cảnh:** dịch vụ `order-api` Java 17/Spring Boot xử lý đơn hàng, dùng RDS MySQL, OSS invoice object và RocketMQ async events. Deploy qua ACK One GitOps, image ACR, monitor ARMS và SLS. Chỉ sử dụng **sandbox có quyền**, tenant test và dữ liệu giả.

### Phần A — chuẩn bị source/artifact

1. Tạo một version stable `v1` và một version mới `v2` có feature flag; không thực hiện migration phá hủy.
2. Viết unit/integration tests, verify idempotency/order JSON contract và negative test authorization.
3. Build image, push lên ACR sandbox, ghi **digest của v1 và v2**; chạy vulnerability scan nếu edition hỗ trợ.
4. Tạo manifest repo với namespace/dev và prod-sandbox, không commit AccessKey/kubeconfig.
5. Đặt branch protection/approval giả lập, ghi release metadata và rollback image digest v1.

### Phần B — probe và rollout

1. Bật Spring Boot Actuator readiness/liveness theo phiên bản; dùng `/livez`/`/readyz` trên main port.
2. Chạy deployment stable với ≥2 replicas và requests/limits phù hợp.
3. Cài/kiểm tra Argo Rollouts controller, AnalysisTemplate/metric provider; thiết lập canary với các nấc 5%–25%–100% (hoặc replica approximation nếu chưa có traffic router).
4. Kết nối ARMS/Prometheus metric label để tách stable/canary; xác minh canary requests thực xuất hiện.
5. Tạo metric gate success fraction/latency, minimum sample volume và missing-data policy.
6. Để Argo CD sync Git commit v2 rồi theo dõi Rollout/AnalysisRuns.

### Phần C — kiểm thử fail/pass

1. Gửi **synthetic test requests được phép** tới canary, dùng idempotency key và fake order.
2. Xác minh stable/canary metrics riêng; đặt một lỗi giả lập trong v2 hoặc inject delay ở sandbox.
3. Gate phải chặn promotion hoặc abort khi lỗi vượt ngưỡng.
4. Kiểm tra traffic đã quay về stable thực sự; chỉ sau đó tạo Git revert v2→v1.
5. Xác minh Argo CD Synced+Healthy **với v1**, v2 không bị tự re-apply.
6. Tắt metric backend tạm trong sandbox, xác minh hệ thống **không auto-promote khi thiếu dữ liệu**.
7. Thực hiện positive case v2 ổn định, đủ traffic, smoke tests pass rồi promote.

### Phần D — xác nhận và dọn dẹp

1. Kiểm tra RDS row count/idempotency, OSS invoice object, queue lag/DLQ, tracing và logs.
2. Đo p95/5xx trước/sau với cùng route/time window, so canary và stable.
3. Ghi kết quả theo release ID, source/manifest SHA, image digest, decision/who approved, evidence.
4. Thử một migration schema backward-compatible, xác nhận stable còn đọc được.
5. Ước tính ACR, ACK One, ARMS/SLS, Pod overlap và backup cost.
6. Xóa **đúng** các resource sandbox khi hoàn thành, không xóa RDS/OSS production hay controller dùng chung.

**Tiêu chí đạt:** không có image production mutable; gate thất bại chặn deploy/promote; release lỗi không còn traffic vào v2; Git desired state được revert; dữ liệu không bị ghi trùng hoặc mất; đủ bằng chứng đo và có audit.

## 25. Ma trận kiểm thử chấp nhận

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| G01 | PR thiếu required review | Không merge vào nhánh release |
| G02 | Secret trong source/image | Secret scan/security gate fail |
| G03 | Critical CVE vượt policy | Image không được promote |
| G04 | Unit/integration test fail | Không publish manifest production |
| G05 | Manifest đổi OSS/RDS destructive | Owner/data gate block |
| G06 | Build image có tag latest thay vì digest pin | Gate policy từ chối hoặc yêu cầu chuẩn hóa |
| G07 | Spring readiness fail | Không đưa Pod vào Service endpoint |
| G08 | Liveness liên kết RDS, RDS timeout | Phát hiện anti-pattern restart storm |
| G09 | Deployment vượt progressDeadline | Kubernetes báo failure nhưng **không tự rollback** |
| G10 | Canary metric 5xx rate trên 2% đủ mẫu | Analysis fail → abort theo controller |
| G11 | Canary chỉ có 5 requests không lỗi | Không auto-promote vì chưa đủ mẫu |
| G12 | Missing/NaN Prometheus result | Pause/abort theo policy, không false green |
| G13 | Canary metric trộn với stable | Test thất bại/không chấp nhận query |
| G14 | Stable và canary cùng lỗi do RDS | Pause rollout, điều tra dependency |
| G15 | Failed AnalysisRun | Argo Rollouts abort theo strategy đã triển khai |
| G16 | Rollout abort nhưng Git còn v2 | Automation phải revert Git/verify không tái sync v2 |
| G17 | Argo CD auto-sync và kubectl undo | Chứng minh live state có thể bị reconcile về Git |
| G18 | Blue–green preview smoke fail | Không promote Green |
| G19 | Post-promotion 5xx cao | Abort/switch stable theo strategy; audit incident |
| G20 | Container image registry không pull được | Rollout dừng, kiểm tra ACR/IAM/network |
| G21 | RDS migration có DROP COLUMN | Data gate fail nếu stable chưa tương thích/không có plan |
| G22 | RocketMQ DLQ tăng dù HTTP 200 | Business gate fail hoặc manual investigation |
| G23 | Payment idempotency key lặp | Không tạo hai giao dịch |
| G24 | HTTP status 200 nhưng DB row sai | Business acceptance fail |
| G25 | Feature flag off sau phát hành | Hành vi mới tắt, data side effects đã phát sinh vẫn cần đối soát |
| G26 | Alert cũ thuộc release trước | Không gây abort nhầm release mới |
| G27 | Rollback automation nhận cùng event 2 lần | Idempotency tránh hai revert commits |
| G28 | Source repo PR từ fork không tin | Không được đọc production secrets |
| G29 | Rollback v1 khi image đã bị garbage-collected | Release readiness gate phát hiện thiếu artifact |
| G30 | Blue–green nhân đôi Pods vượt vCPU/ENI quota | Predeploy capacity gate fail |
| G31 | Synthetic probe gửi giao dịch thật | Policy chặn, chỉ dùng tenant/test data |
| G32 | Release pass nhưng SLS ingestion trễ | Không kết luận lỗi = 0; kiểm tra freshness |
| G33 | Git desired state khớp nhưng app business lỗi | Release status phải FAIL dù Argo CD Healthy |
| G34 | Cleanup sandbox | Chỉ dọn đúng IDs/namespace/tài nguyên test |

## 26. Checklist production-ready

- [ ] Có release owner và change ticket, môi trường/account/Region/cluster đã xác nhận.
- [ ] Code review + CI tests + security/secret/dependency scan bắt buộc.
- [ ] Image ACR theo digest; scan/sign policy theo đúng edition, artifact retention đủ rollback.
- [ ] IaC/manifest security gate ngăn resource phá hủy hoặc public exposure ngoài duyệt.
- [ ] Sử dụng RAM/STS/Kubernetes RBAC quyền tối thiểu, không có static admin credential trong Git.
- [ ] Staging có integration/E2E, contract/backward compatibility và database rehearsal.
- [ ] Spring Boot liveness/readiness/startup probes đúng chức năng, graceful shutdown/connection draining.
- [ ] ACK/Argo Rollouts controller và traffic router có hỗ trợ thật; 5% traffic được đo trên **requests** hoặc ghi rõ là replica ratio.
- [ ] Quality metrics chia theo version/route, có minimum sample volume/window và policy missing data.
- [ ] SLO gate gồm lỗi, latency, business outcome và dependent service health.
- [ ] Argo CD Git source of truth rõ ràng; không để imperative rollback bị self-heal ngược.
- [ ] Không auto-promote khi ARMS/Prometheus/SLS không có dữ liệu hoặc query lỗi.
- [ ] Đã thử abort trên sandbox và xác nhận route về stable, không chỉ tin controller status.
- [ ] Blue–green/canary đủ quota compute, ENI/IP, DB connections, cost budget.
- [ ] RDS/OSS/RocketMQ schema/format dùng backward compatibility; destructive migration có backup/approval riêng.
- [ ] Đã có release acceptance gate ngoài Pod health và GitOps sync.
- [ ] Synthetic tests không tạo side effects thật và có cleanup/audit.
- [ ] Rollback bot có scope hẹp, idempotency, lock, time window và escalation.
- [ ] Có observation window sau promotion, alert/owner/tracing logs và incident runbook.
- [ ] Có release receipt lưu commits/digests/metrics/decision/data verification và thời hạn retention.
- [ ] Dọn sandbox/resources thử nghiệm sau diễn tập, không động chạm production.

## 27. Câu hỏi tự kiểm tra

1. Vì sao CI tests pass không chứng minh version mới đáp ứng SLO ở production?
2. `kubectl rollout status` thành công đã đủ để đóng release chưa?
3. `progressDeadlineSeconds` của Deployment có tự rollback không?
4. Argo CD Synced khác Argo CD Healthy và business acceptance thế nào?
5. Vì sao image digest an toàn hơn tag `latest` cho rollback?
6. Tại sao một alert ARMS P1 không tự động rollback ứng dụng?
7. Đâu là sự khác nhau giữa canary traffic routing và tỷ lệ replica?
8. Vì sao phải đo riêng canary thay vì tổng stable + canary?
9. Khi không có metrics, pipeline nên pass, pause hay fail?
10. Minimum request count làm giảm false green thế nào?
11. Lựa chọn `failureLimit` và `count` trong AnalysisTemplate ảnh hưởng quyết định ra sao?
12. Argo CD auto-sync có thể làm gì khi operator chạy `kubectl rollout undo`?
13. Vì sao một Git revert phải đi cùng kiểm tra actual traffic sau abort?
14. Blue–green có tự đảo được database schema không?
15. Phương pháp expand–migrate–contract giải quyết loại rollback risk nào?
16. Payment duplicate có thể xảy ra dù canary chỉ nhận 5% HTTP traffic không?
17. Spring Boot readiness khác liveness ở mục đích nào?
18. Vì sao đưa RDS check vào liveness có thể tạo restart storm?
19. Tại sao kiểm tra một HTTP 200 ở `/health` không đủ để xác nhận nghiệp vụ?
20. Trong ACK, maxUnavailable = 0 có bảo đảm zero downtime không?
21. Tại sao metric backend outage phải được phân biệt với app bug?
22. Có thể phân biệt dependency-wide incident với regression của version mới bằng cách nào?
23. Release automation cần lưu những IDs/hashes nào để đảm bảo rollback đúng?
24. Khi image stable bị xóa khỏi ACR, rollback sẽ gặp vấn đề gì?
25. Những khoản chi phí mới xuất hiện khi triển khai blue–green trên ACK One?
26. Vì sao automation có quyền ghi Git phải giới hạn ở một service/environment?
27. Khi nào cần override thủ công dù canary metrics pass?
28. Sau rollback, dấu hiệu nào chứng minh hệ thống thật sự ổn định?

## 28. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức/nguồn dự án gốc, được đối chiếu theo tình trạng tính năng hiện hành. Region, edition, API/CRD versions, chi phí và tên menu có thể thay đổi; phải kiểm tra môi trường thực trước khi triển khai.

**Alibaba Cloud ACK One GitOps và progressive release:**

- [ACK One — GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview) — hosted Argo CD, Fleet, Git source of truth.
- [ACK One — Get started with GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/work-with-gitops) — setup, Region, prerequisites và billing SLB/ECI.
- [ACK One — Deploy applications using GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops) — create/update/rollback application.
- [ACK One — Argo Rollouts canary](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/using-argo-rollouts-to-implement-canary-release-based-on-ack) — canary GitOps, manual/metrics-based promotion.
- [ACK One — Kruise Rollouts canary](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/using-kruise-rollout-to-implement-canary-release-based-on-ack-one-gitops) — lựa chọn progressive delivery khác.
- [ACK One — GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview) — CI image build → ACR → promotion/rollback.

**Container registry, bảo mật và observability:**

- [Alibaba Cloud ACR — Container image security scanning](https://www.alibabacloud.com/help/en/acr/user-guide/scan-container-images) — image scanning và blocking policy.
- [Alibaba Cloud ACR — Editions and security capabilities](https://www.alibabacloud.com/help/en/acr/product-overview/what-is-container-registry) — Enterprise, Advanced edition, signing và vulnerability blocking.
- [ARMS — Alert rules](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/create-and-manage-alert-rules-in-application-monitoring-new/) — static/dynamic thresholds.
- [ARMS — Java monitoring on ACK](https://www.alibabacloud.com/help/en/arms/application-monitoring/getting-started/monitoring-java-applications-in-an-ack-cluster) — JVM/Java application metrics và cảnh báo.
- [ARMS — Notification policies](https://www.alibabacloud.com/help/en/arms/alarm-operation-center/create-and-manage-notification-policies) — alert routing, silence và escalation.
- [Alibaba Cloud SLS documentation](https://www.alibabacloud.com/help/en/sls/) — structured log collection, query, alerts và retention.
- [Alibaba Cloud CloudMonitor documentation](https://www.alibabacloud.com/help/en/cms/) — metrics infrastructure, ACK/RDS và cảnh báo.

**Kubernetes, Argo CD/Argo Rollouts, Spring Boot:**

- [Kubernetes — Deployment concepts](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — RollingUpdate, progress deadline, không tự rollback.
- [Kubernetes — Update a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/) — rollout status/history/undo.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) — auto-sync, self-heal, rollback restriction và pruning.
- [Argo Rollouts — Analysis Overview](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/) — metric success/failure/inconclusive, canary & blue–green analysis.
- [Argo Rollouts — Prometheus metric provider](https://argo-rollouts.readthedocs.io/en/stable/analysis/prometheus/) — query schema và AnalysisTemplate.
- [Argo Rollouts — BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/) — active/preview, pre/post-promotion analysis và abort.
- [Spring Boot — Actuator health/Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — readiness/liveness/additional paths và tránh cascade restarts.

**Ghi nhớ:** một quy trình CI/CD an toàn phải **chặn thay đổi kém chất lượng trước deploy**, **chỉ tăng traffic khi có dữ liệu quan sát đủ và đúng phạm vi**, **abort đúng controller khi release thất bại**, **đưa Git desired state về stable** và **xác nhận kỹ thuật lẫn nghiệp vụ sau promotion/rollback**. Không có một lệnh `kubectl rollout undo`, một cảnh báo ARMS hay một trạng thái “Healthy” nào tự chứng minh tất cả các yêu cầu đó đã được đáp ứng.
