# Dừng mở rộng, cô lập phiên bản mới và rút lưu lượng khi vượt ngưỡng

> **Chương: Triển khai Canary.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này tập trung vào phản ứng khi bản Canary có dấu hiệu gây lỗi: **dừng tăng traffic, cô lập phiên bản mới, đưa lưu lượng về bản ổn định và xác minh dịch vụ đã phục hồi**.

## 1. Vì sao cần quy tắc dừng Canary từ trước?

Canary đưa phiên bản mới tới một phần traffic trước khi mở rộng cho toàn bộ người dùng. Mục tiêu là giới hạn phạm vi ảnh hưởng trong khi thu thập bằng chứng từ môi trường thật. Nhưng lợi ích đó chỉ có khi đội phát hành nhận biết tín hiệu xấu và hành động đủ sớm.

Một rollout thường đi theo các nấc:

```text
Stable 100% / Canary 0%
       |
       v
Canary 5%  -> quan sát guardrails
       |
       v
Canary 10% -> quan sát guardrails
       |
       v
Canary 25% -> quan sát guardrails
       |
       v
Canary 50% -> quan sát guardrails
       |
       v
Canary 100% -> hoàn tất phát hành
```

Ở mỗi nấc, hệ thống phải có quyết định rõ:

- **Continue:** dữ liệu đủ tin cậy, các chỉ số trong ngưỡng, có thể tăng tỷ lệ.
- **Pause:** dừng tăng tỷ lệ để chờ đủ mẫu, xác minh metric hoặc điều tra tín hiệu chưa rõ.
- **Abort:** bản mới vi phạm ngưỡng nghiêm trọng hoặc có bằng chứng gây hại; rút traffic khỏi Canary và phục hồi Stable.

Nếu chỉ đặt lịch tự tăng traffic theo thời gian, hệ thống có thể mở rộng bản lỗi trước khi con người kịp phát hiện. Release gate phải kiểm tra metric và trạng thái dữ liệu trước từng bước tăng.

## 2. Phân biệt Pause, Abort và Rollback

Ba thao tác này có mục đích khác nhau:

| Thao tác | Hành vi | Khi dùng |
| --- | --- | --- |
| **Pause** | Giữ nguyên tỷ lệ hiện tại, không tăng thêm traffic; Canary có thể vẫn đang nhận một phần request | Metric chưa đủ mẫu, có tín hiệu bất thường nhẹ hoặc cần người trực xác minh |
| **Abort** | Dừng rollout và đưa traffic về Stable theo cơ chế điều phối | Guardrail thất bại, lỗi nghiêm trọng hoặc không thể tiếp tục kiểm chứng an toàn |
| **Rollback** | Khôi phục phiên bản/cấu hình trước đó và các thành phần liên quan nếu cần | Phiên bản mới đã được triển khai hoặc đã ảnh hưởng trạng thái hệ thống; cần phục hồi tổ hợp phát hành |

Pause không đồng nghĩa cô lập Canary. Nếu đang ở mức 25%, pause thường vẫn để 25% traffic đi vào bản mới. Khi phát hiện dữ liệu sai, rò rỉ thông tin, giao dịch trùng hoặc lỗi bảo mật, phải abort/cô lập ngay theo quy trình sự cố; không chờ thêm một cửa sổ quan sát chỉ để có đủ mẫu.

Abort traffic cũng không nhất thiết dừng toàn bộ Pod Canary. Giữ Pod ở trạng thái không nhận traffic có thể cần thiết để thu log, heap dump hoặc điều tra. Tuy nhiên, phải cô lập side effect như consumer, scheduler và tác vụ nền; chỉ đổi traffic weight về 0 chưa đủ nếu Canary vẫn tự xử lý công việc.

## 3. Xác định guardrail và ngưỡng dừng

Guardrail là chỉ số bảo vệ dịch vụ và người dùng. Trước khi phát hành, nhóm phải định nghĩa:

1. **Chỉ số nào quan trọng:** lỗi HTTP, lỗi nghiệp vụ, latency, saturation, dữ liệu, queue hoặc bảo mật.
2. **So sánh với đâu:** baseline của Stable, SLO tuyệt đối hay cả hai.
3. **Cửa sổ đo:** 1 phút, 5 phút, 15 phút hoặc theo đặc tính lưu lượng.
4. **Số mẫu tối thiểu:** đủ request/giao dịch để kết luận có ý nghĩa.
5. **Ngưỡng cảnh báo và ngưỡng abort:** mức nào cần pause, mức nào cần rút traffic ngay.
6. **Hành động tự động hay thủ công:** ai được quyền abort và hệ thống nào thực thi.

### 3.1. Nhóm chỉ số cần theo dõi

| Nhóm | Chỉ số gợi ý | Tín hiệu cần chú ý |
| --- | --- | --- |
| Độ tin cậy | HTTP 5xx, timeout, connection reset, retry rate | Canary lỗi cao hơn Stable hoặc vượt SLO |
| Nghiệp vụ | Tỷ lệ thanh toán thành công, tạo đơn, đăng nhập, hoàn tất giao dịch | HTTP 200 nhưng thao tác nghiệp vụ thất bại |
| Hiệu năng | p50/p95/p99 latency, queue wait, thời gian xử lý | Tail latency tăng dù tỷ lệ lỗi chưa tăng |
| Tài nguyên | CPU, memory, throttling, GC pause, connection pool | Canary gây saturation hoặc ảnh hưởng cả Stable |
| Phụ thuộc | Database error/lock, cache miss, downstream latency, rate limit | Phiên bản mới làm quá tải dependency dùng chung |
| Dữ liệu | Schema error, record invariant, duplicate, event lag | Ghi sai dữ liệu hoặc phát event không tương thích |
| Nền | Queue lag, retry, dead-letter, scheduler overlap | Side effect vẫn xảy ra dù HTTP traffic đã rút |
| Bảo mật | Quyền truy cập bất thường, secret exposure, policy violation | Có nguy cơ lộ dữ liệu hoặc vượt quyền |

Không dùng một chỉ số tổng hợp toàn dịch vụ để đánh giá Canary. Ví dụ 5% traffic Canary lỗi 100%, còn 95% Stable vẫn tốt, thì error rate tổng có thể chỉ tăng nhẹ. Metric phải phân tách theo phiên bản, cohort, region và loại giao dịch.

### 3.2. Kết hợp ngưỡng tuyệt đối và so sánh baseline

Ngưỡng tuyệt đối bảo vệ SLO; baseline giúp phát hiện suy giảm so với phiên bản đang phục vụ.

Ví dụ minh họa cho API:

| Chỉ số | Điều kiện cảnh báo/pause | Điều kiện abort minh họa |
| --- | --- | --- |
| HTTP 5xx | Canary cao hơn Stable ít nhất 0,3 điểm phần trăm trong 5 phút | Canary > 2% và cao hơn Stable ít nhất 1 điểm phần trăm trong 2 cửa sổ liên tiếp |
| p95 latency | Canary > 1,25 lần Stable trong 5 phút | Canary vượt giới hạn SLO tuyệt đối hoặc > 1,5 lần Stable kéo dài |
| Tỷ lệ thanh toán thành công | Giảm so với cohort Stable sau khi chuẩn hóa theo phương thức thanh toán | Giảm vượt ngưỡng nghiệp vụ đã phê duyệt hoặc có giao dịch ghi nhận sai |
| CPU throttling | Tăng liên tục khi traffic tăng | Pod Canary không đáp ứng tải và gây ảnh hưởng dependency/Stable |
| Data integrity | Bất kỳ sai lệch nào cần xác minh | Phát hiện mất dữ liệu, duplicate charge hoặc vi phạm invariant nghiêm trọng |

Các con số trong bảng chỉ là ví dụ xây dựng release policy, không phải ngưỡng chuẩn cho mọi hệ thống. Nhóm phải hiệu chỉnh theo baseline, SLO, lưu lượng, độ nhạy của nghiệp vụ và mức tổn thất có thể chấp nhận.

### 3.3. Đảm bảo đủ mẫu trước khi kết luận

Một Canary chỉ nhận 10 request không lỗi chưa chứng minh nó an toàn. Với tỷ lệ lỗi thấp, cần nhiều mẫu hơn để phát hiện chênh lệch nhỏ. Khi lưu lượng thấp:

- Kéo dài cửa sổ quan sát nếu rủi ro cho phép.
- Dùng synthetic test để kiểm tra luồng quan trọng.
- Phân tầng theo endpoint, region, client và loại giao dịch.
- Kết hợp metric sản xuất với contract/integration test.
- Giữ rollout ở trạng thái pause nếu chưa đủ bằng chứng.

Không tăng traffic chỉ vì hết thời gian pause. Điều kiện tiếp tục phải gồm cả số mẫu tối thiểu và guardrail đạt. Nếu metric không có dữ liệu, query lỗi hoặc telemetry mất, kết quả là **inconclusive**, không được coi là pass.

### 3.4. So sánh cohort công bằng

Stable và Canary nên được so sánh trên các nhóm request tương đương:

- Dùng cùng khoảng thời gian, region và loại thiết bị.
- Giữ cách phân nhóm người dùng ổn định để một người không đổi phiên bản liên tục.
- Tách endpoint hoặc luồng nghiệp vụ có đặc tính khác nhau.
- Loại trừ lỗi đầu vào mà cả hai phiên bản đều không chịu trách nhiệm, theo quy tắc đã thống nhất.
- Kiểm tra tỷ lệ traffic thực tế thay vì chỉ tin vào cấu hình weight.

Nếu Canary chỉ nhận request đơn giản còn Stable xử lý thanh toán phức tạp, so sánh error rate thô có thể gây kết luận sai. Routing cần giữ cohort đại diện cho tải thật.

## 4. Đặt điều kiện dừng trước mỗi bước tăng traffic

Một release policy nên mô tả rõ điều kiện để chuyển từ bước này sang bước tiếp theo:

| Giai đoạn | Điều kiện tiếp tục | Điều kiện pause | Điều kiện abort |
| --- | --- | --- | --- |
| 0% → 5% | Health check, smoke test và metric nền đạt | Telemetry thiếu hoặc traffic chưa đủ | Startup lỗi, schema error nghiêm trọng |
| 5% → 10% | Đủ mẫu, guardrail trong ngưỡng, không có lỗi nghiệp vụ | Chênh lệch nhỏ cần xác minh | Lỗi vượt ngưỡng hoặc dữ liệu sai |
| 10% → 25% | Error rate/latency ổn định qua các cửa sổ | Tăng saturation hoặc metric không chắc chắn | Dependency bị quá tải hoặc SLO bị đe dọa |
| 25% → 50% | Metric theo endpoint/region đạt, capacity đủ | Một cohort có dấu hiệu xấu | Lỗi lan rộng, giao dịch trùng hoặc mất dữ liệu |
| 50% → 100% | Tất cả guardrail và tiêu chí nghiệp vụ đạt | Cần thêm thời gian quan sát | Có sự cố nghiêm trọng, bảo mật hoặc tương thích dữ liệu |

Điều kiện abort nghiêm trọng có thể áp dụng ở mọi tỷ lệ, không cần đợi hết cửa sổ đo. Ví dụ: phát hiện ghi sai số dư, lộ dữ liệu, cấp quyền vượt phạm vi hoặc phát sinh giao dịch thanh toán trùng.

### 4.1. Cửa sổ quan sát và hysteresis

Nếu abort ngay khi một mẫu đơn lẻ vượt ngưỡng, rollout có thể bị dừng bởi nhiễu ngẫu nhiên. Nếu chờ quá lâu, lỗi thật có thể ảnh hưởng thêm người dùng.

Một policy thực tế thường kết hợp:

- Ngưỡng mềm: yêu cầu hai hoặc ba cửa sổ liên tiếp không đạt trước khi abort.
- Ngưỡng cứng: abort ngay khi có lỗi nghiêm trọng.
- Minimum sample: không ra quyết định từ lượng request quá nhỏ.
- Cooldown: sau khi thay đổi weight, chờ routing ổn định trước khi đo cửa sổ tiếp theo.
- Hysteresis: ngưỡng phục hồi có thể chặt hơn hoặc khác ngưỡng cảnh báo để tránh dao động qua lại.

Ví dụ: sau khi chuyển Canary từ 5% lên 10%, chờ 2 phút cho routing ổn định, sau đó đo hai cửa sổ 5 phút. Nếu cả hai đều vượt error threshold thì abort. Nhưng nếu có một giao dịch ghi sai dữ liệu nghiêm trọng, abort ngay, không chờ cửa sổ thứ hai.

## 5. Quy trình pause khi có tín hiệu bất thường

Pause phù hợp khi chưa có bằng chứng đủ mạnh để abort nhưng không nên tiếp tục mở rộng.

1. Đóng băng mọi bước tăng traffic tự động.
2. Giữ nguyên tỷ lệ hiện tại hoặc giảm về mức an toàn theo policy.
3. Xác nhận metric được gắn đúng version/cohort và query không bị thiếu dữ liệu.
4. So sánh Stable và Canary theo cùng endpoint, region, client và thời gian.
5. Kiểm tra log, trace, deployment event, resource saturation và dependency.
6. Kiểm tra lỗi dữ liệu, queue, side effect và migration.
7. Ghi quyết định tiếp tục, giữ pause hay abort cùng bằng chứng.

Nếu Canary vẫn đang nhận 10% traffic trong lúc pause, người trực phải hiểu rằng 10% người dùng tiếp tục có thể bị ảnh hưởng. Khi điều tra có khả năng gây hại, giảm weight hoặc abort theo ngưỡng thay vì để nguyên chỉ vì rollout đã pause.

## 6. Cô lập phiên bản Canary và rút traffic

Khi guardrail vượt ngưỡng, quy trình cô lập cần xử lý cả traffic đồng bộ lẫn công việc nền.

### 6.1. Rút traffic HTTP/API

Thực hiện theo thứ tự phù hợp với hệ thống:

1. Ngừng tăng weight và khóa bước promotion tiếp theo.
2. Đặt weight Canary về 0 hoặc route toàn bộ request mới về Stable.
3. Xác minh route config đã được controller áp dụng và endpoint/target health phản ánh trạng thái mới.
4. Drain connection đang tồn tại ở Canary; xử lý HTTP keep-alive, HTTP/2/gRPC và WebSocket theo chính sách.
5. Theo dõi request mới có còn tới Canary hay không, kể cả do cache route hoặc session affinity.
6. Chỉ scale down hoặc xóa Canary sau khi đã giữ đủ bằng chứng phục vụ điều tra và không còn kết nối/công việc cần hoàn tất.

Nếu lỗi nghiêm trọng và cần ngừng xử lý ngay, có thể force close hoặc scale down theo incident procedure; phải chấp nhận rằng request đang chạy có thể thất bại và cần cơ chế retry/idempotency.

### 6.2. Cô lập worker, scheduler và queue consumer

Weight bằng 0 chỉ điều khiển traffic đi qua router. Canary vẫn có thể:

- Poll queue và xử lý message.
- Chạy cron/scheduler.
- Gửi email, webhook hoặc gọi payment provider.
- Thực hiện migration hoặc background backfill.
- Phát event tới hệ thống downstream.

Vì vậy cần tách quyền nhận traffic khỏi quyền thực hiện side effect. Khi abort:

1. Tắt consumer hoặc pause subscription của Canary.
2. Dừng scheduler/cron hoặc chuyển lease về Stable.
3. Đợi tác vụ đang chạy hoàn tất hoặc checkpoint.
4. Chỉ ack message sau khi kết quả được ghi bền vững.
5. Kiểm tra queue lag, redelivery, dead-letter và duplicate.
6. Reconcile side effect đã gửi ra ngoài trước khi bật lại Stable worker.

Dùng fencing token hoặc lease có thời hạn cho job độc quyền; không dựa vào một cờ trong bộ nhớ của Pod. Nếu Blue/Stable và Canary cùng giữ quyền xử lý một job, có thể phát sinh duplicate ngay cả khi HTTP traffic đã rút hết.

### 6.3. Giữ Canary để điều tra nhưng không cho phục vụ

Sau khi rút traffic, có thể giữ ReplicaSet/Pod Canary trong thời gian ngắn để:

- Thu log, trace, metric, core dump hoặc heap dump theo chính sách bảo mật.
- So sánh config và artifact digest.
- Kiểm tra thread, connection pool, memory leak hoặc query bất thường.
- Tái hiện lỗi trên môi trường cô lập.

Khi giữ Pod, cần bảo đảm chúng không còn nhận request, không có quyền ghi dữ liệu ngoài ý muốn và không chạy background worker. Giới hạn thời gian lưu và quyền truy cập theo quy trình sự cố.

## 7. Quy trình abort và xác minh phục hồi

### Bước 1 — Kích hoạt abort

Ghi nhận:

- Release ID, phiên bản Stable và Canary.
- Tỷ lệ traffic tại thời điểm phát hiện.
- Guardrail vi phạm, cửa sổ đo và số mẫu.
- Người/hệ thống quyết định abort và timestamp.
- Phạm vi user, endpoint, region và giao dịch bị ảnh hưởng.

### Bước 2 — Chuyển routing về Stable

Đưa weight Canary về 0, xác minh routing controller đã cập nhật. Nếu dùng nhiều gateway hoặc region, xác minh tất cả nơi phục vụ. Kiểm tra cả request mới và kết nối đã tồn tại.

### Bước 3 — Cô lập side effect

Tắt queue consumer, scheduler, cron, migration runner hoặc quyền ghi của Canary nếu phù hợp. Đảm bảo thao tác này không dừng nhầm worker Stable đang chịu trách nhiệm.

### Bước 4 — Drain và bảo toàn bằng chứng

Cho request hợp lệ hoàn tất trong deadline, ghi lại số request bị force close và giữ log/trace. Không xóa Canary ngay khi chưa thu thập bằng chứng cần thiết, trừ khi phải dừng khẩn cấp để ngăn tác hại tiếp diễn.

### Bước 5 — Kiểm tra Stable

- Stable đủ replica Ready và đủ capacity nhận 100% traffic.
- Error rate và latency trở về baseline/SLO.
- Giao dịch nghiệp vụ trọng yếu thành công.
- Database không có record sai invariant hoặc migration không tương thích.
- Queue, cache, session và external side effect không còn trạng thái bất thường.

### Bước 6 — Đóng sự cố

Ghi lại thời gian phát hiện, thời gian rút traffic, thời gian phục hồi, số request/giao dịch ảnh hưởng, dữ liệu cần sửa, nguyên nhân gốc và hành động ngăn tái diễn. Chỉ mở lại rollout sau khi có release candidate đã sửa và được phê duyệt.

## 8. Ví dụ policy Canary

Giả sử `orders-api` có Stable v2.4 và Canary v2.5. Nhóm vận hành chọn các bước 5%, 10%, 25%, 50%, 100%. Các ngưỡng dưới đây chỉ để minh họa cách viết policy:

```yaml
canaryPolicy:
  service: orders-api
  stableVersion: "2.4"
  canaryVersion: "2.5"
  trafficSteps:
    - 5
    - 10
    - 25
    - 50
    - 100
  observation:
    settleSeconds: 120
    windowSeconds: 300
    consecutiveWindows: 2
    minimumRequests: 1000
  guardrails:
    http5xx:
      absoluteMaximum: 0.02
      maxIncreaseOverStable: 0.01
      action: abort
    p95Latency:
      maxMultiplierOverStable: 1.5
      absoluteMaximumMs: 500
      action: pause-or-abort
    businessSuccess:
      minimumRate: 0.995
      action: abort
    dataIntegrity:
      anyInvariantViolation: abort-immediately
  onAbort:
    canaryTrafficWeight: 0
    disableCanaryConsumers: true
    disableCanarySchedulers: true
    drainConnections: true
    preserveCanaryForInvestigation: true
```

Đây là schema policy minh họa do nhóm tự định nghĩa, không phải Kubernetes API hoặc định dạng chuẩn của Argo Rollouts. Cần ánh xạ từng trường sang hệ thống progressive delivery, monitoring và routing đang dùng. `minimumRequests` áp dụng theo từng cohort/metric phù hợp; không cộng tất cả endpoint khác nhau thành một mẫu duy nhất.

### 8.1. Ví dụ luồng quyết định

```mermaid
flowchart TD
    A[Canary đang nhận traffic] --> B[Thu metric theo version và cohort]
    B --> C{Có lỗi nghiêm trọng?}
    C -->|Có| F[Abort ngay]
    C -->|Không| D{Đủ mẫu và telemetry hợp lệ?}
    D -->|Không| E[Pause, chờ hoặc bổ sung kiểm thử]
    E --> B
    D -->|Có| G{Guardrail đạt?}
    G -->|Không| H[Pause hoặc Abort theo ngưỡng]
    H -->|Pause| B
    H -->|Abort| F
    G -->|Có| I{Đã đạt 100%?}
    I -->|Không| J[Tăng weight một bước]
    J --> B
    I -->|Có| K[Hoàn tất release và tiếp tục quan sát]
    F --> L[Canary weight = 0]
    L --> M[Cô lập worker và side effect]
    M --> N[Drain, xác minh Stable và dữ liệu]
    N --> O[Đóng sự cố / sửa release]
```

## 9. Thực hiện trên Kubernetes và Argo Rollouts

Kubernetes Deployment thuần hỗ trợ RollingUpdate, nhưng không cung cấp sẵn cơ chế weighted traffic theo phần trăm request cho Canary. Muốn điều khiển tỷ lệ chính xác, thường cần Ingress controller, service mesh, gateway hoặc progressive delivery controller như Argo Rollouts.

### 9.1. Trích đoạn Rollout với các bước Canary

Ví dụ dưới đây minh họa các bước tăng traffic và dừng để phân tích. Cần có stable/canary Service và cấu hình traffic routing tương ứng; tên ingress, plugin và AnalysisTemplate phải khớp với môi trường thật.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.5.0
          ports:
            - name: http
              containerPort: 8080
  strategy:
    canary:
      stableService: orders-api-stable
      canaryService: orders-api-canary
      trafficRouting:
        nginx:
          stableIngress: orders-api
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 10
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 25
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 50
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 100
```

Đây là ví dụ phụ thuộc Argo Rollouts và traffic routing NGINX; nó không phải manifest Deployment chuẩn. `AnalysisTemplate` phải được định nghĩa riêng với query Prometheus hoặc provider đang sử dụng, success/failure condition, số lần đo và cách xử lý khi metric không có dữ liệu. Cần kiểm thử plugin routing và hành vi abort trên staging trước production.

### 9.2. Quan sát và abort

Với Argo Rollouts kubectl plugin, có thể theo dõi:

```bash
kubectl argo rollouts get rollout orders-api -n production --watch
kubectl argo rollouts abort orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
kubectl get services orders-api-stable orders-api-canary -n production
```

Lệnh abort yêu cầu plugin Argo Rollouts được cài đặt và quyền RBAC phù hợp. Sau khi chạy, vẫn phải xác minh trạng thái Rollout, Service selector/traffic weight, EndpointSlice và metric từ client. Không giả định một lệnh CLI đã rút hết traffic ở mọi tầng nếu còn gateway, CDN hoặc connection cũ.

Nếu dùng routing tự quản, thao tác tương đương là cập nhật route để Stable nhận 100%, Canary nhận 0%, đợi cấu hình lan truyền, sau đó drain connection và tắt worker Canary. Lưu lại config revision trước khi thay đổi để có thể kiểm toán.

### 9.3. Cô lập worker trong Kubernetes

Có thể tách worker khỏi API bằng Deployment riêng và cấu hình quyền/flag rõ ràng. Ví dụ, Canary worker chỉ được kích hoạt khi release gate cho phép:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker-canary
  namespace: production
spec:
  replicas: 0
  selector:
    matchLabels:
      app: orders-worker
      track: canary
  template:
    metadata:
      labels:
        app: orders-worker
        track: canary
    spec:
      containers:
        - name: worker
          image: registry.example.com/team/orders-worker:2.5.0
          env:
            - name: CONSUMER_ENABLED
              value: "false"
```

Đặt replicas bằng 0 là một cách minh họa để giữ worker Canary không chạy. Với worker đang hoạt động, cần drain message và xác nhận không còn tác vụ in-flight trước khi scale về 0. Biến môi trường chỉ có tác dụng nếu ứng dụng thực sự kiểm tra nó; nên kết hợp quyền queue, subscription riêng, lease/fencing và idempotency để bảo vệ khỏi cấu hình sai.

## 10. Những lỗi thường gặp khi dừng Canary

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ pause rollout khi cần cô lập khẩn cấp | Canary vẫn nhận phần traffic hiện tại | Abort và xác minh weight bằng 0 |
| Chỉ đặt traffic weight về 0 | Worker/scheduler vẫn gây side effect | Cô lập consumer, cron và quyền ghi |
| Dựa vào error rate tổng | Lỗi Canary bị Stable che khuất | Metric theo version/cohort |
| Abort vì một mẫu nhỏ | False positive và rollback không cần thiết | Minimum sample, cửa sổ và ngưỡng cứng riêng |
| Bỏ qua telemetry missing | Không có dữ liệu nhưng vẫn promotion | Inconclusive phải pause |
| Rút traffic nhưng không drain | Request/stream đang mở bị reset | Graceful drain theo giao thức |
| Scale down ngay | Mất log và bằng chứng điều tra | Giữ Canary cô lập trong thời hạn kiểm soát |
| Stable thiếu capacity | Sau abort, Stable quá tải khi nhận 100% | Kiểm tra capacity và autoscaling trước rollout |
| Không kiểm tra dữ liệu | Stable đọc sai record Canary đã ghi | Contract test, data invariant, forward-fix plan |
| Retry không idempotent | Giao dịch bị thực hiện hai lần | Idempotency key và reconcile |

## 11. Bài thực hành: abort Canary khi vượt ngưỡng

### Bối cảnh

`orders-api` đang chuyển từ v2.4 (Stable) sang v2.5 (Canary). Traffic đã tăng tới 25%. Trong cửa sổ 5 phút gần nhất, nhóm quan sát:

| Chỉ số | Stable | Canary | Ngưỡng policy |
| --- | ---: | ---: | --- |
| Request | 20.000 | 5.000 | Canary tối thiểu 1.000 request |
| HTTP 5xx | 0,2% | 2,4% | Tối đa 2%, chênh Stable tối đa 1 điểm % |
| p95 latency | 180 ms | 410 ms | Tối đa 1,5 lần Stable và 500 ms |
| Tỷ lệ tạo đơn thành công | 99,7% | 98,9% | Tối thiểu 99,5% |
| Queue lag | 2 giây | 35 giây | Không tăng kéo dài |
| Data integrity | Không lỗi | Có 3 record sai trạng thái | Không chấp nhận sai invariant |

### Nhiệm vụ

1. Quyết định Continue, Pause hay Abort; nêu rõ bằng chứng.
2. Viết trình tự rút traffic về Stable và xác minh routing.
3. Xác định cách cô lập worker Canary và xử lý message đang chạy.
4. Quyết định có giữ Pod Canary để điều tra không.
5. Kiểm tra Stable có đủ capacity và tương thích dữ liệu hiện tại không.
6. Đặt điều kiện mở lại thao tác ghi và đóng sự cố.

### Gợi ý lời giải

**Abort ngay** vì HTTP 5xx và business success vượt ngưỡng, đồng thời đã có record sai invariant. Không cần chờ thêm cửa sổ thứ hai khi đã phát hiện lỗi dữ liệu. Đóng băng promotion, đặt traffic Canary về 0, xác minh gateway/Ingress/EndpointSlice và drain connection. Tắt consumer/scheduler Canary, đợi hoặc checkpoint message in-flight, không ack message chưa commit. Giữ Pod cô lập để thu log/trace nếu an toàn.

Trước khi mở lại toàn bộ ghi trên Stable, kiểm tra Blue/Stable có đọc được các record đã bị Green thay đổi không. Reconcile ba record sai trạng thái bằng quy trình dữ liệu được phê duyệt; kiểm tra queue redelivery/duplicate và external side effect. Stable phải có đủ capacity cho 100% traffic. Chỉ kết thúc sự cố khi metric phục hồi, giao dịch kiểm thử đạt và data invariant được xác nhận.

## 12. Checklist release gate và abort

### Trước khi tăng traffic

- [ ] Metric được tách theo Stable/Canary, endpoint và cohort.
- [ ] Baseline, SLO, ngưỡng pause/abort và minimum sample đã thống nhất.
- [ ] Query/telemetry có dữ liệu; trạng thái thiếu dữ liệu được xem là inconclusive.
- [ ] Đã chờ routing ổn định sau lần đổi weight trước.
- [ ] Stable đủ capacity để nhận traffic nếu abort.
- [ ] Có người trực và quyền abort rõ ràng.
- [ ] Worker, scheduler và side effect có cơ chế cô lập độc lập với HTTP routing.
- [ ] Data compatibility và rollback plan đã được kiểm chứng.

### Khi abort

- [ ] Dừng mọi bước promotion.
- [ ] Đặt Canary weight về 0 và xác minh trên từng gateway/region.
- [ ] Drain request/connection hiện tại.
- [ ] Tắt Canary consumer, scheduler và job độc quyền.
- [ ] Giữ log, trace, metric và release metadata.
- [ ] Kiểm tra Stable Ready, capacity và dependency.
- [ ] Reconcile dữ liệu, queue, duplicate và side effect.
- [ ] Xác nhận error rate, latency và business SLI phục hồi.
- [ ] Ghi thời gian, phạm vi ảnh hưởng, nguyên nhân và quyết định tiếp theo.

## Ghi nhớ

Canary chỉ giới hạn rủi ro khi release gate có khả năng **dừng mở rộng và rút phiên bản mới đủ nhanh**. Hãy phân biệt pause để điều tra với abort để cô lập; đặt ngưỡng theo metric riêng của Canary và Stable; yêu cầu đủ mẫu nhưng abort ngay khi có lỗi nghiêm trọng.

Khi rút traffic, xử lý cả request/connection đang mở lẫn worker, queue, scheduler và side effect. Xác minh Stable có đủ capacity và đọc được dữ liệu Canary đã ghi trước khi mở lại toàn bộ chức năng. Một lần abort chỉ được xem là hoàn tất khi routing đã về Stable, dữ liệu và nghiệp vụ an toàn, metric phục hồi và bằng chứng sự cố được lưu lại.
