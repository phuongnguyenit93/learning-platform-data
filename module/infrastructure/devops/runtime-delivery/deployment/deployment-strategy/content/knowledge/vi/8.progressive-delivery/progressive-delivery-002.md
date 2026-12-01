# Thiết kế chuỗi giai đoạn thử nghiệm, mở rộng và xác nhận hoàn tất

> **Chương:** Phát hành tăng dần  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Progressive Delivery là cách đưa bản phát hành đến production qua một chuỗi giai đoạn có kiểm soát. Ở mỗi giai đoạn, nhóm phát hành giới hạn phạm vi người dùng hoặc lượng traffic tiếp xúc với phiên bản mới, quan sát tín hiệu kỹ thuật và nghiệp vụ, rồi quyết định **tiếp tục, giữ lại để quan sát, dừng hoặc rollback**.

Một chuỗi tốt không chỉ liệt kê các mức traffic như 1%, 5%, 25%, 50% và 100%. Nó phải xác định mục tiêu của từng bước, điều kiện được phép chuyển sang bước kế tiếp, thời gian quan sát, số lượng mẫu tối thiểu, người có quyền quyết định và hành động khi tín hiệu bất thường. Nếu không có các điều kiện này, việc tăng traffic theo từng nấc chỉ là thay đổi tỷ lệ, chưa phải phát hành tăng dần có kiểm soát.

Sau bài học, người học có thể:

- Thiết kế các giai đoạn từ kiểm tra trước release đến xác nhận hoàn tất.
- Xác định tỷ lệ traffic hoặc cohort, thời gian giữ và tiêu chí promotion cho từng bước.
- Thiết lập baseline, guardrail và metric kỹ thuật/nghiệp vụ theo phiên bản.
- Phân biệt kết quả đạt, không đạt và chưa đủ dữ liệu để kết luận.
- Tự động hóa phân tích, phê duyệt thủ công, dừng rollout và rollback.
- Áp dụng chuỗi giai đoạn trên Kubernetes hoặc cloud và diễn tập trong staging.

## 1. Nguyên tắc thiết kế chuỗi giai đoạn

### 1.1. Mỗi giai đoạn phải trả lời một câu hỏi

Một bước phát hành chỉ có ích khi nó giảm được một loại bất định. Ví dụ:

| Giai đoạn | Câu hỏi cần trả lời |
|---|---|
| Kiểm tra trước release | Artifact, cấu hình, dữ liệu và hạ tầng đã sẵn sàng chưa? |
| Nội bộ / smoke test | Phiên bản mới khởi động, kết nối dependency và thực hiện luồng cơ bản được không? |
| Traffic rất nhỏ | Phiên bản mới có lỗi nghiêm trọng khi nhận request thật không? |
| Mở rộng có kiểm soát | Lỗi, latency và kết quả nghiệp vụ có ổn định khi tăng tải không? |
| Toàn bộ traffic | Phiên bản mới có thể đảm nhiệm toàn bộ tải production không? |
| Bake time / xác nhận | Có vấn đề xuất hiện muộn, theo chu kỳ hoặc ở nhóm người dùng đặc thù không? |
| Kết thúc release | Có thể đóng rollback window, gỡ tài nguyên cũ và ghi nhận kết quả chưa? |

Không phải dịch vụ nào cũng cần tất cả giai đoạn hoặc cùng một số bước. Một dịch vụ nội bộ ít rủi ro có thể dùng ít bước hơn; hệ thống thanh toán, định danh hoặc dữ liệu quan trọng có thể cần cohort nội bộ, traffic nhỏ, nhiều bước quan sát và phê duyệt thủ công.

### 1.2. Phân biệt triển khai artifact và chuyển traffic

Progressive Delivery thường gồm hai luồng liên quan nhưng khác nhau:

- **Triển khai phiên bản:** tạo Pod/instance, cấu hình, health check và capacity cho phiên bản mới.
- **Phân phối traffic:** quyết định request hoặc người dùng nào được phục vụ bởi phiên bản mới.

Rolling Update có thể thay Pod dần mà không bảo đảm tỷ lệ request chính xác đến phiên bản mới. Canary có weighted routing mới kiểm soát được tỷ lệ request hoặc cohort theo thiết kế. Blue-Green cơ bản thường chuẩn bị môi trường mới rồi chuyển tuyến; muốn tăng traffic theo từng tỷ lệ cần thêm traffic splitting. Vì vậy, release plan phải ghi rõ cơ chế routing thực tế, không suy ra tỷ lệ traffic từ số Pod.

### 1.3. Tách điều kiện bắt buộc khỏi mục tiêu tối ưu

Trước khi thiết kế chuỗi, xác định các ràng buộc không thể vi phạm:

- Downtime tối đa và số endpoint phục vụ tối thiểu.
- Capacity dự phòng, quota và giới hạn của dependency.
- Mức traffic tối đa được phép tiếp xúc ở từng giai đoạn.
- Tương thích giữa phiên bản cũ/mới với schema, API, event và dữ liệu.
- RTO/RPO, thời gian rollback và điều kiện an toàn dữ liệu.
- Quyền phê duyệt và yêu cầu kiểm soát thay đổi.

Sau đó mới tối ưu tốc độ phát hành, chi phí, thời gian quan sát và mức độ tự động hóa. Không tăng traffic chỉ vì đã hết thời gian chờ nếu metric chưa đủ mẫu hoặc còn cảnh báo chưa được giải thích.

## 2. Chuẩn bị trước giai đoạn đầu tiên

### 2.1. Xác định release unit và phạm vi thay đổi

Ghi rõ artifact nào được phát hành và những thành phần nào thay đổi cùng lúc:

- Image digest, build ID, source commit và phiên bản chart/manifest.
- ConfigMap, feature flag, secret reference/version và policy.
- API contract, database schema, event/message, cache key.
- Migration, background job, queue consumer và side effect bên ngoài.
- Phạm vi người dùng, region, tenant hoặc nhóm request được đưa vào rollout.

Nếu cùng lúc thay image, schema, gateway policy và feature flag, khi có lỗi sẽ khó xác định nguyên nhân. Khi có thể, chia thay đổi thành các release unit độc lập hoặc ghi rõ thứ tự và quan hệ phụ thuộc.

### 2.2. Kiểm tra khả năng rollback trước khi bắt đầu

Trước khi cho traffic production vào bản mới, xác minh:

1. Artifact cũ còn tồn tại và có thể triển khai lại.
2. Cấu hình, secret reference, quyền truy cập và hạ tầng của bản cũ vẫn dùng được.
3. Schema và dữ liệu mới vẫn tương thích với phiên bản cũ trong rollback window.
4. Request, transaction hoặc message do bản mới xử lý có thể đối soát hoặc xử lý bù.
5. Có thao tác đưa traffic về stable và người chịu trách nhiệm thực hiện.
6. Đã đo thời gian rollback trong staging hoặc lần diễn tập gần nhất.

Rollback ứng dụng không tự hoàn tác dữ liệu đã commit, webhook đã gửi, email đã phát hoặc giao dịch bên thứ ba. Với các thay đổi đó, cần idempotency, outbox/inbox, đối soát hoặc quy trình bù trừ.

### 2.3. Lập baseline

Baseline là mức hoạt động của phiên bản ổn định trong điều kiện tải và nhóm người dùng có thể so sánh. Lấy baseline trong một khoảng đủ đại diện, bao gồm giờ cao điểm hoặc chu kỳ nghiệp vụ quan trọng nếu cần.

| Nhóm tín hiệu | Ví dụ metric |
|---|---|
| Độ tin cậy | Tỷ lệ request thành công, 5xx, timeout, retry và lỗi theo endpoint |
| Hiệu năng | p50/p95/p99 latency, throughput, queue lag và thời gian xử lý job |
| Tài nguyên | CPU, memory, throttling, restart, saturation và số kết nối |
| Dependency | Database connection/lock, cache hit rate, upstream latency và broker health |
| Nghiệp vụ | Tỷ lệ checkout thành công, thanh toán được xác nhận, đơn hàng trùng hoặc giao dịch bị từ chối |
| Người dùng | Tỷ lệ hoàn tất luồng, abandon rate, crash hoặc ticket hỗ trợ |

Tách metric theo `version`, `release`, `environment`, region và cohort khi có thể. Nếu chỉ nhìn metric toàn hệ thống, lỗi của canary nhỏ có thể bị che bởi lưu lượng lớn của stable.

## 3. Thiết kế chuỗi giai đoạn chuẩn

Chuỗi dưới đây là mẫu tham khảo cho một API production có khả năng weighted routing. Tỷ lệ và thời gian chỉ là ví dụ; phải điều chỉnh theo lưu lượng, mức rủi ro, SLO, loại người dùng và khả năng quan sát.

```mermaid
flowchart TD
    A[Preflight: artifact, config, data, capacity] --> B[Deploy candidate, health checks]
    B --> C[Internal smoke test]
    C --> D[1% traffic: detect severe faults]
    D --> E{Metrics pass and sample sufficient?}
    E -->|Yes| F[5% traffic: observe real requests]
    E -->|No| X[Hold, investigate or abort]
    F --> G{Metrics pass?}
    G -->|Yes| H[20-25% traffic]
    G -->|No| X
    H --> I{Metrics pass?}
    I -->|Yes| J[50% traffic]
    I -->|No| X
    J --> K{Metrics pass?}
    K -->|Yes| L[100% traffic]
    K -->|No| X
    L --> M[Bake time and business validation]
    M --> N{Release accepted?}
    N -->|Yes| O[Close rollback window and clean up]
    N -->|No| X
    X --> P[Return traffic to stable, reconcile data]
```

### 3.1. Bảng giai đoạn và cổng quyết định

| Giai đoạn | Phạm vi mẫu | Mục tiêu | Điều kiện promotion ví dụ |
|---|---:|---|---|
| Preflight | Chưa có traffic production | Xác minh artifact, cấu hình, dữ liệu, capacity và rollback | Tất cả kiểm tra bắt buộc đạt; không còn drift hoặc lỗi chưa giải thích |
| Deploy candidate | 0% hoặc route nội bộ | Khởi động phiên bản mới và kiểm tra readiness | Candidate Ready/Available, dependency hoạt động, smoke test đạt |
| Internal cohort | Nhân viên/test tenant | Kiểm tra luồng thực tế trong phạm vi giới hạn | Không có lỗi nghiêm trọng; metric và log đủ để truy vết |
| Canary 1% | 1% request hoặc cohort nhỏ | Bắt lỗi nghiêm trọng với mức phơi nhiễm thấp | Không có guardrail bị vi phạm; đủ số request và thời gian quan sát |
| Canary 5% | 5% | Xác nhận hành vi trên tải lớn hơn | Error rate, latency và metric nghiệp vụ trong ngưỡng |
| Mở rộng 20–25% | 20–25% | Kiểm tra hiệu năng và dependency ở tải đáng kể | Capacity còn headroom; không có xu hướng lỗi tăng |
| Mở rộng 50% | 50% | Xác nhận ổn định khi candidate chịu một phần lớn tải | Các guardrail đạt qua cửa sổ quan sát đại diện |
| Full rollout | 100% | Chuyển toàn bộ traffic production | Stable/candidate routing đúng; không có lỗi vượt ngưỡng |
| Bake time | 100% trong thời gian xác định | Phát hiện lỗi muộn và kiểm tra nghiệp vụ | Qua chu kỳ nghiệp vụ cần thiết, dữ liệu đối soát đạt |
| Close release | 100%, rollback window kết thúc | Kết thúc phát hành và dọn tài nguyên | Có phê duyệt hoàn tất; stable cũ có thể được gỡ theo kế hoạch |

Ở từng giai đoạn, release controller có thể tự động chạy analysis. Các bước quan trọng như 50% hoặc 100% có thể yêu cầu phê duyệt thủ công tùy mức rủi ro. Ghi rõ ai có quyền promotion và ai có quyền abort.

### 3.2. Chọn tỷ lệ và thời gian giữ

Không có tỷ lệ canary chung cho mọi hệ thống. Một cách ước lượng là bắt đầu từ mức traffic nhỏ đủ tạo mẫu quan sát trong thời gian hợp lý, nhưng không vượt quá mức rủi ro chấp nhận được.

Ví dụ, 1% của 100 request/phút chỉ tạo khoảng 1 request/phút cho candidate. Sau 5 phút, 5 request không đủ để kết luận tỷ lệ lỗi thấp. Với dịch vụ ít traffic, có thể cần cohort nội bộ, synthetic test, thời gian quan sát dài hơn hoặc một tập kiểm thử nghiệp vụ bổ sung.

Thời gian giữ nên dựa trên:

- Số request hoặc số giao dịch tối thiểu cần quan sát.
- Độ trễ xuất hiện của lỗi và thời gian hoàn tất một luồng nghiệp vụ.
- Chu kỳ traffic (giờ cao điểm, batch, cuối ngày, đồng bộ định kỳ).
- Thời gian warm cache, scale-up và ổn định connection pool.
- Thời gian cần để metric và alert phản ánh thay đổi.

Chỉ tăng tỷ lệ khi đồng thời đạt điều kiện thời gian và điều kiện mẫu. Nếu đủ thời gian nhưng chưa đủ mẫu, giữ giai đoạn hoặc dùng kiểm thử bổ sung; nếu đủ mẫu quá nhanh nhưng chưa trải qua chu kỳ nghiệp vụ quan trọng, tiếp tục quan sát.

## 4. Xây dựng release gate và guardrail

### 4.1. Phân loại kết quả

Mỗi metric/gate cần có ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **Pass** | Đủ mẫu và tất cả điều kiện nằm trong ngưỡng | Cho phép promotion nếu các gate khác cũng pass |
| **Fail** | Có bằng chứng vi phạm ngưỡng hoặc lỗi nghiêm trọng | Dừng rollout; abort hoặc rollback theo mức độ |
| **Inconclusive** | Thiếu mẫu, metric mất dữ liệu hoặc nguồn quan sát không đáng tin | Giữ nguyên tỷ lệ; khôi phục telemetry hoặc thu thập thêm dữ liệu |

Không coi “không có cảnh báo” là Pass nếu dashboard không nhận được dữ liệu. Mất telemetry trong lúc phát hành là một điều kiện cần giữ hoặc dừng, vì nhóm không còn đủ bằng chứng để tiếp tục tăng mức phơi nhiễm.

### 4.2. Ví dụ guardrail

Ngưỡng cần lấy từ SLO, baseline và yêu cầu nghiệp vụ. Bảng sau minh họa cách viết điều kiện, không phải giá trị mặc định:

| Guardrail | Ví dụ điều kiện | Phản ứng khi vi phạm |
|---|---|---|
| Tỷ lệ 5xx | Không vượt baseline quá mức cho phép trong cửa sổ 5 phút | Dừng promotion; nếu lỗi nghiêm trọng hoặc kéo dài thì rollback |
| p95 latency | Không vượt SLO và không tăng đáng kể so với stable cùng thời điểm | Giữ tỷ lệ, kiểm tra dependency và tài nguyên |
| Tỷ lệ giao dịch thành công | Không giảm vượt ngưỡng đã thống nhất | Abort/rollback và đối soát giao dịch |
| Crash/restart | Không có restart loop hoặc tăng restart bất thường | Dừng ngay và kiểm tra startup/liveness/config |
| Dependency saturation | DB connections, queue lag, CPU hoặc upstream còn dưới ngưỡng bảo vệ | Không tăng traffic; giảm tải hoặc rollback nếu nguy cơ lan rộng |
| Error budget | Mức tiêu thụ error budget nằm trong chính sách release | Dừng promotion khi tốc độ tiêu thụ vượt giới hạn |

### 4.3. So sánh candidate với stable

Khi có thể, so sánh hai phiên bản trong cùng khoảng thời gian và cùng điều kiện tải. Một metric toàn hệ thống có thể che khuất lỗi candidate vì stable vẫn nhận phần lớn request.

Nên phân tích:

- Tỷ lệ lỗi trên tổng request của từng phiên bản, không chỉ số lỗi tuyệt đối.
- Latency theo endpoint và loại request; tách request nặng khỏi request nhẹ.
- Metric nghiệp vụ theo tenant/cohort và loại giao dịch.
- Tài nguyên trên mỗi request hoặc mỗi job để tránh nhầm tăng tải với giảm hiệu năng.
- Dependency dùng chung, vì candidate có thể gây tác động lên stable dù metric ứng dụng của stable vẫn bình thường.

Tránh so sánh hai nhóm không tương đương. Ví dụ, nếu candidate chỉ nhận người dùng nội bộ còn stable nhận toàn bộ khách hàng, tỷ lệ lỗi có thể khác do tính chất request chứ không phải do phiên bản. Cần phân nhóm hoặc dùng thử nghiệm có kiểm soát để giảm thiên lệch.

### 4.4. Cỡ mẫu và độ tin cậy

Một tỷ lệ lỗi thấp trong vài request không chứng minh hệ thống an toàn. Hãy đặt số mẫu tối thiểu, thời gian quan sát và cách xử lý khi không đủ dữ liệu. Với sự kiện hiếm như giao dịch thất bại hoặc lỗi theo tenant, cần quan sát đủ số giao dịch liên quan hoặc bổ sung kiểm thử có mục tiêu.

Ví dụ: candidate nhận 20 request và không có lỗi. Kết quả này chưa đủ để kết luận error rate bằng 0; một lỗi mới có thể chỉ xuất hiện ở endpoint ít dùng hoặc khi tải cao. Gate cần tính đến volume, phân phối request và mức độ nghiêm trọng của lỗi có thể xảy ra.

## 5. Tự động hóa promotion, hold và abort

### 5.1. Quy tắc promotion

Mỗi bước nên định nghĩa rõ:

```text
PROMOTE khi:
  - health check đạt
  - metric kỹ thuật đạt ngưỡng
  - metric nghiệp vụ đạt ngưỡng
  - số mẫu tối thiểu đã đủ
  - đã qua thời gian quan sát tối thiểu
  - không có cảnh báo nghiêm trọng hoặc drift mới
  - dependency còn capacity

HOLD khi:
  - chưa đủ mẫu hoặc metric đang inconclusive
  - telemetry bị gián đoạn
  - có cảnh báo cần điều tra nhưng chưa xác nhận tác động

ABORT/ROLLBACK khi:
  - lỗi nghiêm trọng hoặc guardrail fail
  - dữ liệu hoặc side effect có nguy cơ mất an toàn
  - candidate không thể phục hồi trong thời gian cho phép
```

Tách hành động `hold` và `abort`. Hold giữ nguyên tỷ lệ để nhóm điều tra; abort dừng rollout và đưa traffic về stable theo runbook. Một số lỗi cần rollback ngay, một số lỗi có thể chỉ yêu cầu giữ nguyên và thu thập thêm dữ liệu.

### 5.2. Phê duyệt thủ công và tự động

Tự động hóa phù hợp với metric định lượng, có nguồn dữ liệu tin cậy và ngưỡng rõ. Phê duyệt thủ công hữu ích khi cần đánh giá kết quả nghiệp vụ, thay đổi rủi ro cao, migration hoặc sự kiện mà metric chưa phản ánh đầy đủ.

| Cổng | Tự động hóa phù hợp | Có thể cần phê duyệt thủ công |
|---|---|---|
| Artifact/config | Chữ ký, digest, policy check, manifest diff | Ngoại lệ policy hoặc thay đổi quyền truy cập |
| Health | Readiness, startup, restart, endpoint probe | Đánh giá lỗi chức năng phức tạp |
| Traffic nhỏ | Error rate, latency, crash | Nhận xét của nhóm thử nghiệm nội bộ |
| 25–50% | SLO, dependency, metric nghiệp vụ | Thay đổi schema hoặc tác động sản phẩm đáng kể |
| 100% | Health và guardrail tiếp tục giám sát | Go/no-go cho release quan trọng |
| Kết thúc rollback window | Metric ổn định, checklist hoàn tất | Chấp nhận release và cho phép gỡ stable cũ |

Không để một người vừa thay đổi ngưỡng guardrail vừa phê duyệt vượt qua gate mà không có ghi nhận. Mọi override cần người chịu trách nhiệm, lý do, thời hạn và bằng chứng.

## 6. Triển khai chuỗi giai đoạn trên Kubernetes

### 6.1. Các thành phần cần có

Kubernetes Deployment hỗ trợ Rolling Update, readiness probe và rollout status. Để phân phối traffic theo trọng số và phân tích từng bước, thường cần thêm một hoặc nhiều thành phần:

- Ingress controller, gateway hoặc service mesh có weighted routing.
- Progressive delivery controller như Argo Rollouts hoặc Flagger.
- Metrics backend như Prometheus và dashboard/alerting.
- Analysis rule gắn với version/candidate và stable.
- Pipeline hoặc người vận hành có quyền promotion/abort.

Kubernetes Service selector thông thường chọn endpoint theo nhãn; nó không cung cấp tỷ lệ request chính xác như 95/5. Nếu chỉ dùng Deployment Rolling Update, hãy hiểu rằng số Pod mới không đồng nghĩa tỷ lệ request vào phiên bản mới.

### 6.2. Ví dụ Argo Rollouts Canary

Ví dụ dưới đây minh họa chuỗi 1% → 5% → 20% → 50% → 100%, với thời gian pause và bước phân tích metric. Nó giả định cluster đã cài Argo Rollouts, đã cấu hình Istio traffic routing, có stable/canary Service và metric được gắn nhãn `track`.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
  namespace: prod
spec:
  replicas: 10
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
  strategy:
    canary:
      stableService: catalog-stable
      canaryService: catalog-canary
      trafficRouting:
        istio:
          virtualService:
            name: catalog-vs
            routes:
              - primary
      stableMetadata:
        labels:
          track: stable
      canaryMetadata:
        labels:
          track: canary
      maxSurge: 25%
      maxUnavailable: 0
      steps:
        - setWeight: 1
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 5
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 20
        - pause:
            duration: 15m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 50
        - pause:
            duration: 20m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 100
        - pause:
            duration: 30m
        - analysis:
            templates:
              - templateName: catalog-canary-check
```

Đây là ví dụ minh họa cấu trúc. Cần tạo `catalog-stable`, `catalog-canary`, VirtualService và AnalysisTemplate phù hợp với cluster. Với bước 100%, hãy xác định có cần bake time và phê duyệt thủ công trước khi kết thúc rollout hay không. `maxSurge`/`maxUnavailable` kiểm soát Pod; traffic weight do traffic router thực hiện.

### 6.3. Ví dụ AnalysisTemplate

Mẫu sau minh họa cách đánh giá tỷ lệ 5xx bằng Prometheus:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: catalog-canary-check
  namespace: prod
spec:
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: result[0] <= 0.01
      failureLimit: 1
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{service="catalog-api",track="canary",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="catalog-api",track="canary"}[5m]))
```

Ngưỡng 1% chỉ là ví dụ. Metric thực tế cần khớp tên label và cách instrument của ứng dụng. Khi candidate chưa nhận đủ traffic, truy vấn có thể không có mẫu hoặc trả kết quả không xác định; cần xử lý trạng thái inconclusive/insufficient sample rõ ràng, không diễn giải thiếu dữ liệu thành tỷ lệ lỗi bằng 0. Nên bổ sung metric p95 latency, số request tối thiểu và metric nghiệp vụ phù hợp.

### 6.4. Lệnh quan sát và thao tác

Với Argo Rollouts:

```bash
kubectl -n prod argo rollouts get rollout catalog-api --watch
kubectl -n prod get analysisruns.argoproj.io
kubectl -n prod argo rollouts promote catalog-api
kubectl -n prod argo rollouts abort catalog-api
kubectl -n prod argo rollouts undo catalog-api
```

Các lệnh yêu cầu cài Argo Rollouts kubectl plugin và có quyền phù hợp. Trước khi chạy `promote`, xác minh tất cả gate và phê duyệt theo release plan. `abort` dừng tiến trình canary; sau đó vẫn phải xác nhận stable nhận traffic, dữ liệu được đối soát và các side effect được xử lý.

## 7. Ánh xạ chuỗi giai đoạn sang cloud

Cloud có thể cung cấp progressive deployment qua deployment controller, load balancer weighted target, traffic splitting, feature flag hoặc release orchestration.

| Giai đoạn | Cơ chế thường gặp | Bằng chứng cần xác minh |
|---|---|---|
| Preflight | CI/CD policy, artifact registry, IaC plan | Digest, provenance, config diff và quyền truy cập |
| Candidate deploy | Nhóm instance/container mới hoặc environment riêng | Health check, capacity và dependency connectivity |
| Internal cohort | Header/cookie/tenant routing hoặc feature flag | Đúng nhóm người dùng, không lộ traffic ngoài cohort |
| Canary | Weighted target group, gateway hoặc service mesh | Tỷ lệ request thực tế, metric theo version và khả năng đưa weight về 0 |
| Mở rộng | Tăng weight theo release controller | Guardrail đạt ở mỗi mức và capacity đủ |
| Full rollout | Chuyển listener/route về candidate | Target healthy, connection draining và error/latency ổn định |
| Bake/close | Giữ phiên bản cũ hoặc rollback target trong thời hạn | Metric nghiệp vụ, data compatibility và quyết định kết thúc |

Tên dịch vụ, ngữ nghĩa weight và thời gian propagation khác nhau theo nhà cung cấp. Xác nhận liệu weight áp dụng theo request, connection hay target; kiểm tra sticky session, connection reuse, DNS cache, deregistration delay và cách rollback thực tế.

## 8. Ví dụ hoàn chỉnh: API checkout

Một API checkout chuẩn bị phát hành v2. Nhóm chọn Canary vì gateway hỗ trợ weighted routing, metric tách theo version và schema đã được mở rộng để v1/v2 cùng đọc được.

### 8.1. Ràng buộc và baseline

- Không chấp nhận downtime theo kế hoạch.
- Bước production đầu tiên tối đa 1% request.
- Không vượt giới hạn connection của database.
- Theo dõi 5xx, p95 latency và tỷ lệ checkout thành công.
- Giao dịch phải có idempotency key; event phát ra qua outbox.
- Giữ v1 có thể khởi chạy trong 24 giờ sau cutover, nếu dữ liệu vẫn tương thích.

Baseline được lấy từ stable trong khoảng thời gian đại diện. Nhóm đặt ngưỡng promotion theo SLO và biến động bình thường của metric, đồng thời quy định số request checkout tối thiểu cần quan sát. Nếu traffic quá thấp, giai đoạn không thể tự động pass chỉ dựa trên thời gian.

### 8.2. Chuỗi release mẫu

| Bước | Traffic v2 | Thời gian tối thiểu | Gate |
|---|---:|---:|---|
| Smoke test nội bộ | 0% production | 10 phút | Health, luồng checkout test, DB và outbox hoạt động |
| Canary 1 | 1% | 10 phút và đủ mẫu | Không có 5xx nghiêm trọng; checkout success không giảm vượt ngưỡng |
| Canary 2 | 5% | 10 phút và đủ mẫu | p95, 5xx, DB connection và outbox lag đạt |
| Mở rộng 1 | 20% | 15 phút và đủ mẫu | Không có xu hướng xấu; capacity còn headroom |
| Mở rộng 2 | 50% | 20 phút và đủ mẫu | Metric kỹ thuật và nghiệp vụ ổn định; phê duyệt release lead |
| Full | 100% | Theo dõi liên tục | Tất cả traffic mới vào v2; không có lỗi vượt guardrail |
| Bake | 100% | Qua chu kỳ nghiệp vụ đại diện | Đối soát đơn hàng/thanh toán và metric ổn định |
| Close | 100% | Sau rollback window 24 giờ | Cho phép gỡ v1 khi dữ liệu và vận hành đáp ứng điều kiện |

Nếu 5xx vượt ngưỡng ở bước 5%, nhóm dừng tăng traffic. Nếu lỗi nghiêm trọng ảnh hưởng thanh toán, đưa weight v2 về 0 theo runbook, xác nhận v1 nhận traffic, sau đó đối soát giao dịch đã vào v2. Nếu metric chỉ thiếu mẫu, giữ ở 5% hoặc quay về cohort test để thu thập thêm dữ liệu; không tự động promotion.

### 8.3. Quyết định sau mỗi bước

Release lead ghi lại:

- Weight cấu hình và tỷ lệ request thực đo.
- Thời gian bắt đầu/kết thúc và số request/giao dịch quan sát.
- Metric stable/candidate, baseline và ngưỡng.
- Cảnh báo, sự cố, thay đổi capacity và dependency.
- Trạng thái Pass/Fail/Inconclusive và bằng chứng.
- Người phê duyệt promotion hoặc người quyết định abort.
- Hành động rollback và kết quả đối soát nếu đã dừng.

## 9. Các lỗi thường gặp khi thiết kế progressive delivery

| Lỗi thiết kế | Hậu quả | Cách sửa |
|---|---|---|
| Tăng weight theo lịch cố định | Candidate được mở rộng dù metric xấu hoặc chưa đủ mẫu | Promotion phải phụ thuộc gate và số mẫu |
| Chỉ đo 5xx toàn hệ thống | Lỗi candidate bị stable che khuất | Tách metric theo version, endpoint và cohort |
| Coi thiếu metric là thành công | Tăng traffic khi không có bằng chứng | Dùng trạng thái inconclusive và hold |
| Chọn canary quá nhỏ so với traffic | Quan sát lâu nhưng không đủ mẫu | Tính volume, mở cohort nội bộ hoặc bổ sung synthetic test |
| Chỉ theo dõi CPU/memory | Bỏ sót lỗi nghiệp vụ, dữ liệu hoặc dependency | Thêm metric business và dependency |
| Không có rollback window | Gỡ stable trước khi phát hiện lỗi muộn | Xác định thời hạn giữ và điều kiện kết thúc |
| Rollback chỉ đổi image | Dữ liệu hoặc side effect không tương thích | Kiểm tra schema, idempotency, đối soát và bù trừ |
| Dùng số Pod làm tỷ lệ traffic | Phân phối thực tế khác dự kiến | Dùng weighted routing và đo traffic thực tế |
| Không giới hạn quyền promotion | Người không đúng vai trò có thể mở rộng release | RBAC, approval gate và audit log |
| Không có capacity khi tăng weight | Candidate hoặc dependency quá tải | Tính capacity trước, theo dõi saturation từng bước |

## 10. Bài thực hành: thiết kế và diễn tập chuỗi phát hành

Thực hành trên staging hoặc cloud sandbox. Dùng dữ liệu giả lập; không tạo giao dịch thật hoặc phát side effect đến khách hàng.

1. **Chọn dịch vụ và thay đổi.** Mô tả API hoặc worker, phiên bản stable/candidate, dependency, schema/event và phạm vi release.
2. **Đặt ràng buộc.** Chốt downtime, capacity, mức phơi nhiễm ban đầu, RTO/RPO và rollback window.
3. **Lấy baseline.** Thu thập metric kỹ thuật, nghiệp vụ và dependency theo version; xác định số mẫu tối thiểu.
4. **Thiết kế chuỗi.** Chọn internal cohort, tỷ lệ traffic, thời gian giữ và gate cho từng bước đến 100%.
5. **Cấu hình routing.** Dùng Argo Rollouts với traffic router hoặc công cụ cloud; xác minh tỷ lệ request thực tế khác với replica count như thế nào.
6. **Cấu hình analysis.** Tạo metric, success/failure condition và trạng thái inconclusive; kiểm tra hành vi khi không có dữ liệu.
7. **Chạy release bình thường.** Promotion từng bước khi gate đạt; ghi lại metric, số mẫu, thời gian và người phê duyệt.
8. **Diễn tập hold.** Làm mất một metric hoặc giảm traffic để tạo tình huống thiếu mẫu; xác nhận rollout giữ nguyên weight.
9. **Diễn tập abort.** Tạo lỗi có kiểm soát ở candidate; xác nhận rollout dừng, traffic về stable và dữ liệu được đối soát.
10. **Xác nhận hoàn tất.** Chạy bake time, kiểm tra metric nghiệp vụ và quyết định thời điểm kết thúc rollback window.

Bảng kết quả:

| Nội dung | Kết quả ghi nhận |
|---|---|
| Stable/candidate artifact | … |
| Routing mechanism | … |
| Các bước weight/cohort | … |
| Thời gian quan sát từng bước | … |
| Số mẫu tối thiểu và số mẫu thực tế | … |
| Guardrail kỹ thuật | … |
| Guardrail nghiệp vụ | … |
| Dependency/capacity guardrail | … |
| Số lần Pass / Fail / Inconclusive | … |
| Tỷ lệ request thực tế theo version | … |
| Thời gian phát hiện và abort | … |
| Thời gian rollback và phục hồi | … |
| Dữ liệu/side effect cần đối soát | … |
| Bake time và điều kiện đóng release | … |

**Tiêu chí hoàn thành:** người học thiết kế được chuỗi có mục tiêu, weight/cohort, thời gian và gate cho từng giai đoạn; giải thích được cách xử lý Pass/Fail/Inconclusive; chứng minh routing và metric phân biệt stable/candidate; thực hiện được hold và abort; đồng thời xác nhận được điều kiện hoàn tất và kết thúc rollback window.

## 11. Checklist trước khi bắt đầu progressive delivery

- [ ] Artifact, config, secret reference và dependency đã được xác minh.
- [ ] Stable/candidate tương thích với dữ liệu trong suốt rollback window.
- [ ] Có baseline theo version, endpoint và nhóm người dùng phù hợp.
- [ ] Chuỗi giai đoạn có mục tiêu, tỷ lệ/cohort và thời gian giữ rõ ràng.
- [ ] Có số mẫu tối thiểu và quy tắc cho traffic thấp.
- [ ] Có guardrail kỹ thuật, nghiệp vụ và dependency.
- [ ] Phân biệt rõ Pass, Fail và Inconclusive.
- [ ] Routing hỗ trợ kiểu traffic split đã chọn và tỷ lệ thực tế được quan sát.
- [ ] Promotion, hold, abort và rollback có người/quyền chịu trách nhiệm.
- [ ] Đã diễn tập lỗi metric, thiếu mẫu và lỗi candidate.
- [ ] Có kế hoạch đối soát dữ liệu và side effect sau rollback.
- [ ] Có bake time, rollback window và điều kiện gỡ stable cũ.
- [ ] Kết quả từng giai đoạn được lưu vào release record.

**Nguyên tắc hoàn tất:** chỉ tăng phạm vi khi giai đoạn hiện tại có đủ bằng chứng; chỉ xác nhận release khi phiên bản mới đã phục vụ ổn định qua các luồng nghiệp vụ cần thiết; và chỉ đóng rollback window khi dữ liệu, metric cùng các phụ thuộc đã được xác nhận an toàn.
