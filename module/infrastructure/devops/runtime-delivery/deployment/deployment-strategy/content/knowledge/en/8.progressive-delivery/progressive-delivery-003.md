# Phân biệt tăng theo thời gian, tỷ lệ lưu lượng và nhóm đối tượng

> **Chương:** Phát hành tăng dần  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba chiều điều khiển của progressive delivery: **tăng theo thời gian**, **tăng tỷ lệ lưu lượng** và **mở rộng theo nhóm đối tượng**.
2. Nhận biết mỗi chiều trả lời một câu hỏi khác nhau: khi nào chuyển bước, bao nhiêu traffic đi vào bản mới, và ai được dùng bản mới.
3. Thiết kế lịch phát hành có checkpoint, điều kiện tiếp tục, thời gian giữ và quyền pause.
4. Phân biệt traffic weight ở gateway với tỷ lệ Pod hoặc replica trong Kubernetes.
5. Chọn cohort theo user, tenant, region, client hoặc workload khi cần giới hạn phạm vi ảnh hưởng.
6. Kết hợp ba chiều thành một policy phát hành tăng dần có thể quan sát, kiểm soát và rollback.
7. Đọc ví dụ progressive rollout trên Kubernetes/Argo Rollouts và xác định các giới hạn của từng cách cấu hình.

## 1. Progressive delivery là gì?

**Progressive delivery** là cách phát hành một thay đổi theo các bước có kiểm soát, tăng dần mức tiếp xúc của phiên bản mới với người dùng hoặc workload. Ở mỗi bước, nhóm vận hành quan sát sức khỏe và kết quả nghiệp vụ, rồi quyết định tiếp tục, giữ nguyên, giảm mức tiếp xúc hoặc rollback.

Thay vì chuyển toàn bộ traffic sang phiên bản mới tại một thời điểm, nhóm có thể:

- Bắt đầu với một nhóm nội bộ hoặc một số tenant được chọn.
- Cho một tỷ lệ nhỏ traffic production đi vào candidate.
- Giữ tỷ lệ đó trong một khoảng thời gian hoặc cho đến khi đủ mẫu.
- Mở rộng dần tỷ lệ hoặc phạm vi người dùng khi guardrail đạt.
- Dừng và đưa traffic về stable khi phát hiện lỗi.

Progressive delivery không phải một chiến lược đơn lẻ thay thế tất cả các cách triển khai. Nó là **cách điều phối quá trình phát hành** và có thể sử dụng Canary, Blue-Green, traffic splitting, feature flag, rollout controller hoặc pipeline approval gate.

Ba chiều cần phân biệt:

1. **Thời gian (time):** khi nào bước tiếp theo được phép xảy ra?
2. **Tỷ lệ lưu lượng (traffic percentage/weight):** bao nhiêu request hoặc workload được đưa đến phiên bản mới?
3. **Nhóm đối tượng (audience/cohort):** user, tenant, region hoặc loại workload nào được phép dùng phiên bản mới?

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Release candidate] --> B[Chọn nhóm đối tượng]
    B --> C[Đặt tỷ lệ traffic ban đầu]
    C --> D[Giữ trong cửa sổ quan sát]
    D --> E[Đánh giá health và business metrics]
    E --> F{Đạt guardrail?}
    F -->|Có| G[Mở rộng tỷ lệ hoặc cohort]
    G --> D
    F -->|Chưa rõ| H[Giữ nguyên / thu thập thêm dữ liệu]
    H --> E
    F -->|Không| I[Pause / đưa traffic về stable]
    I --> J[Điều tra và rollback hoặc forward fix]
```

Ba chiều này có thể phối hợp, nhưng không thể thay thế lẫn nhau. Chờ 15 phút không tự bảo đảm traffic đã được phân phối đúng; đặt traffic weight 10% không bảo đảm cohort có tính đại diện; chọn một nhóm tenant không xác định khi nào được mở rộng.

## 2. Chiều thứ nhất: tăng theo thời gian

### 2.1. Khái niệm

Tăng theo thời gian (time-based progression) xác định **thời điểm hoặc khoảng chờ** giữa các bước phát hành. Ví dụ:

- Bắt đầu với candidate ở mức nội bộ.
- Sau 10 phút, chuyển sang bước quan sát tiếp theo.
- Giữ thêm 20 phút để thu thập metrics.
- Sau 30 phút ổn định, cho phép mở rộng.

Một lịch thời gian có thể là lịch cố định, hoặc chỉ là thời gian chờ tối thiểu trước khi đánh giá điều kiện. Cần phân biệt:

- **Time-driven:** hết thời gian là tự động chuyển bước.
- **Time-gated:** hết thời gian chỉ làm cho bước kế tiếp đủ điều kiện được xem xét; vẫn cần guardrail hoặc phê duyệt.
- **Metric-gated:** thời gian chỉ là cửa sổ quan sát; việc chuyển bước phụ thuộc kết quả metrics.
- **Manual approval:** chỉ chuyển khi người có trách nhiệm phê duyệt.

Đối với dịch vụ quan trọng, nên dùng thời gian như **cửa sổ quan sát tối thiểu**, sau đó kết hợp guardrail và quyết định promotion. Một timer hết hạn không chứng minh phiên bản mới tốt.

### 2.2. Khi nào tăng theo thời gian hữu ích?

- Cần chờ startup, cache warm-up hoặc autoscaling ổn định.
- Lỗi chỉ xuất hiện sau khi đủ tải hoặc sau một chu kỳ nghiệp vụ.
- Job nền cần thời gian xử lý một lượng thông điệp đủ lớn.
- Cần quan sát traffic giờ cao điểm hoặc chu kỳ batch.
- Nhóm vận hành cần khoảng thời gian để đánh giá dashboard và phối hợp.
- Có change window hoặc giới hạn thời gian triển khai đã được lên lịch.

Thời gian quan sát nên dựa trên **chu kỳ phát hiện lỗi**, không chỉ dựa vào cảm giác. Ví dụ, một API có hàng nghìn request mỗi phút có thể thu đủ mẫu trong vài phút; một tác vụ đối soát chạy mỗi đêm có thể cần một chu kỳ batch hoàn chỉnh.

### 2.3. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn |
|---|---|
| Dễ lập lịch và phối hợp người trực | Timer có thể hết trong khi metrics chưa đủ |
| Tạo khoảng chờ cho startup, warm-up và quan sát | Không bảo đảm candidate đang nhận traffic đại diện |
| Dễ dự báo tổng thời gian rollout | Lỗi hiếm hoặc theo giờ cao điểm có thể chưa xuất hiện |
| Có thể áp dụng cho API, worker và batch | Lịch cứng có thể tiếp tục dù guardrail đã xấu |
| Hữu ích với approval gate | Chờ lâu không thay thế kiểm tra dữ liệu và nghiệp vụ |

### 2.4. Ví dụ lịch thời gian

| Giai đoạn | Cửa sổ tối thiểu | Điều kiện đánh giá |
|---|---:|---|
| Smoke nội bộ | 5 phút | Startup, readiness, kết nối dependency |
| Canary ban đầu | 15 phút | Error rate, latency, saturation và business metrics |
| Mở rộng | 30 phút | Đủ mẫu, không có regression theo endpoint/tenant |
| Gần toàn tải | 30–60 phút hoặc theo chu kỳ nghiệp vụ | Capacity, dependency, dữ liệu và kết quả nghiệp vụ |
| Sau promotion | Theo SLO/runbook | Theo dõi hậu phát hành và tác dụng phụ trễ |

Đây là lịch minh họa. Không áp dụng các thời lượng cố định cho mọi dịch vụ. Nếu traffic ít hoặc lỗi cần một chu kỳ dài mới xuất hiện, thời gian phải được điều chỉnh.

## 3. Chiều thứ hai: tăng tỷ lệ lưu lượng

### 3.1. Khái niệm

Tăng tỷ lệ lưu lượng (traffic-based progression) xác định **bao nhiêu traffic thực tế được định tuyến đến phiên bản mới** ở mỗi bước.

Ví dụ một kế hoạch:

- 1% traffic đến candidate.
- 5% traffic đến candidate.
- 10% traffic đến candidate.
- 25%, 50%, rồi 100% khi các guardrail đạt.

Stable tiếp tục nhận phần traffic còn lại trong giai đoạn chuyển tiếp. Tỷ lệ này thường được thực hiện tại ingress, gateway, load balancer, service mesh hoặc progressive delivery controller.

### 3.2. Traffic weight khác số lượng Pod

Giả sử Deployment có 10 Pod stable và 2 Pod canary. Không thể kết luận candidate nhận đúng 2/12 = 16,7% request trong mọi trường hợp.

Tỷ lệ traffic thực tế còn phụ thuộc:

- Router có hỗ trợ weighted routing hay không.
- Cách cân bằng kết nối và request.
- Keep-alive, HTTP/2, WebSocket hoặc gRPC connection dài.
- Tải và năng lực xử lý của từng Pod.
- Sticky session, tenant skew và phân bố request.
- Retry, timeout và cách client gửi lại request.

**Replica ratio là số lượng instance; traffic weight là tỷ lệ request/workload được điều hướng.** Chỉ khi cơ chế routing cụ thể đảm bảo phân phối theo cách tương ứng mới có thể dùng số Pod để xấp xỉ tỷ lệ.

### 3.3. Tăng traffic theo bước

| Bước | Traffic candidate | Traffic stable | Mục tiêu |
|---|---:|---:|---|
| 1 | 1% | 99% | Phát hiện lỗi nghiêm trọng với blast radius nhỏ |
| 2 | 5% | 95% | Thu thập thêm request và loại hành vi |
| 3 | 10% | 90% | Kiểm tra thêm tải và dependency |
| 4 | 25% | 75% | Quan sát candidate dưới tải đáng kể |
| 5 | 50% | 50% | Kiểm tra cân bằng tải và coexistence |
| 6 | 100% | 0% | Promotion hoàn tất, tiếp tục theo dõi |

Tỷ lệ cần gắn với **lượng traffic thực tế**. Với một hệ thống có 100.000 request/giây, 1% tương đương 1.000 request/giây; mức này có thể không còn nhỏ đối với database hoặc downstream service. Với một hệ thống chỉ có 10 request/giờ, 1% có thể không đủ mẫu để quan sát.

### 3.4. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn |
|---|---|
| Điều chỉnh được mức phơi nhiễm của candidate | Cần router hoặc traffic manager hỗ trợ |
| Có thể tăng dần tải lên phiên bản mới | Weight cấu hình có thể khác tỷ lệ thực tế |
| Dễ giới hạn blast radius | Không tự đảm bảo cohort đại diện |
| Có thể đo stable và canary song song | Shared dependency vẫn có thể bị candidate gây quá tải |
| Phù hợp với Canary và progressive rollout | Kết nối dài và sticky session làm tỷ lệ lệch |

### 3.5. Cần xác nhận mẫu số

Khi báo cáo “candidate nhận 5%”, phải nói rõ 5% của đại lượng nào:

- Số request HTTP.
- Số session hoặc user.
- Số tenant.
- Số message.
- Số job.
- Số byte hoặc thời gian CPU.
- Số giao dịch nghiệp vụ.

5% user không có nghĩa là 5% request; 5% Pod không có nghĩa là 5% message. Một tenant lớn có thể tạo phần lớn traffic dù chỉ chiếm một phần rất nhỏ số tenant.

## 4. Chiều thứ ba: mở rộng theo nhóm đối tượng

### 4.1. Khái niệm

Tăng theo nhóm đối tượng (audience-based progression) xác định **ai hoặc workload nào được dùng candidate**. Phạm vi có thể mở rộng từ một nhóm nhỏ đã chọn đến các cohort rộng hơn.

Ví dụ:

1. Nhóm nhân viên nội bộ hoặc synthetic test.
2. Một nhóm tenant pilot đã đồng ý thử nghiệm.
3. Một cohort user được chọn từ nhiều region/client.
4. Các tenant thuộc phân khúc nhỏ và vừa.
5. Toàn bộ khách hàng.

Nhóm đối tượng có thể được xác định bằng user ID, tenant ID, account tier, region, client type, partition hoặc loại workload. Quy tắc phải ổn định và có thể quan sát.

### 4.2. Mở rộng audience khác tăng traffic weight

Hai khái niệm thường bị nhầm:

- **Audience expansion:** số lượng hoặc loại đối tượng đủ điều kiện được dùng candidate tăng lên.
- **Traffic ramp:** tỷ lệ request trong tập đối tượng đủ điều kiện được chuyển đến candidate tăng lên.

Ví dụ, candidate chỉ được bật cho 100 tenant pilot. Router có thể đưa 100% traffic của 100 tenant đó vào candidate, trong khi 0% tenant khác sử dụng phiên bản mới. Khi mở rộng lên 1.000 tenant, audience đã tăng dù tỷ lệ traffic trong từng tenant không thay đổi.

Ngược lại, có thể giữ nguyên cohort 100 tenant nhưng tăng tỷ lệ request của họ từ 10% lên 50%. Khi đó traffic ramp tăng, audience không đổi.

### 4.3. Các kiểu audience phổ biến

| Đối tượng | Ví dụ | Điều cần lưu ý |
|---|---|---|
| Nhân viên nội bộ | Staff account, dogfood group | Phù hợp smoke test; hành vi không đại diện toàn bộ khách hàng |
| User cohort | 1% user được hash ổn định | Giữ trải nghiệm nhất quán qua session |
| Tenant cohort | Tenant pilot hoặc tenant theo tier | Chú ý tenant lớn và phân bố tải lệch |
| Region | Một vùng cloud/địa lý | Vùng có thể khác về tải, network và dữ liệu |
| Client type | Web, mobile, partner API | Kiểm tra version client và contract |
| Workload cohort | Một queue, partition hoặc nhóm worker | Giữ ordering, ownership và khả năng replay |
| Internal/synthetic traffic | Test account, synthetic transaction | Cần cô lập tác dụng phụ và không tính nhầm vào mẫu production |

### 4.4. Ưu điểm và giới hạn

| Ưu điểm | Giới hạn |
|---|---|
| Giới hạn tác động theo đối tượng cụ thể | Cần identity và quy tắc cohort đáng tin cậy |
| Hữu ích cho tenant pilot hoặc region rollout | Nhóm chọn có thể bị selection bias |
| Có thể giữ trải nghiệm nhất quán | Cần xử lý user/tenant chuyển nhóm và session đang tồn tại |
| Có thể kiểm thử client hoặc workload đặc thù | Không tự điều khiển tải candidate |
| Phù hợp với feature flag | Cần quản trị flag, allowlist và quyền thay đổi |

### 4.5. Quy tắc chọn nhóm có ý nghĩa

Một cohort nên được đánh giá theo:

- Tính đại diện về endpoint, client, region, tải và hành vi.
- Mức rủi ro nếu candidate lỗi.
- Số user/tenant/job đủ để quan sát.
- Tác động lên shared database, cache, queue và dependency.
- Khả năng đưa cohort về stable nhanh chóng.
- Cách giữ cohort ổn định qua restart, deploy router hoặc thay đổi cấu hình.

Không nên chọn cohort chỉ vì dễ truy cập. Nhóm nhân viên nội bộ là điểm bắt đầu tốt cho smoke test, nhưng thường cần thêm cohort production đại diện trước khi promote rộng.

## 5. So sánh trực tiếp ba chiều điều khiển

| Tiêu chí | Tăng theo thời gian | Tăng tỷ lệ lưu lượng | Mở rộng nhóm đối tượng |
|---|---|---|---|
| Câu hỏi trả lời | Khi nào chuyển bước? | Bao nhiêu traffic đến candidate? | Ai được dùng candidate? |
| Đơn vị điều khiển | Phút, giờ, chu kỳ nghiệp vụ, checkpoint | Request, message, job, byte hoặc traffic weight | User, session, tenant, region, client, partition |
| Công cụ thường gặp | Pipeline schedule, pause/duration, approval gate | Ingress/gateway, service mesh, load balancer, rollout controller | Feature flag, allowlist, cohort assignment, routing rule |
| Tác động chính | Nhịp và thời gian quan sát | Mức tải và blast radius theo traffic | Phạm vi người dùng/workload |
| Rủi ro thường gặp | Tự động tiến bước khi chưa đủ bằng chứng | Tỷ lệ thực tế khác tỷ lệ cấu hình | Cohort lệch, không đại diện hoặc quá tải |
| Khi hữu ích | Lỗi trễ, startup, batch, phối hợp change window | Kiểm soát tải candidate | Giới hạn theo khách hàng hoặc loại workload |
| Không tự đảm bảo | Health hoặc traffic đúng | Audience đại diện | Tỷ lệ traffic hoặc đủ mẫu |

Ba chiều độc lập về mặt khái niệm:

- Có thể tăng theo thời gian mà không đổi traffic weight.
- Có thể tăng traffic weight trong cùng một cohort.
- Có thể mở rộng cohort mà vẫn giữ traffic weight thấp.
- Có thể kết hợp cả ba trong một policy.

## 6. Kết hợp ba chiều thành một progressive delivery policy

### 6.1. Mẫu kết hợp

Một policy có thể được diễn tả như sau:

1. **Audience:** chỉ nhóm nội bộ và 10 tenant pilot đủ điều kiện.
2. **Traffic:** 10% request của nhóm đó đến candidate.
3. **Time:** giữ ít nhất 15 phút và đến khi đủ 5.000 request.
4. **Gate:** error rate, p95 latency, business metric và dependency phải đạt guardrail.
5. **Expansion:** tăng traffic lên 50% trong cùng cohort.
6. **Expansion tiếp:** mở cohort lên 100 tenant, giữ traffic 10% rồi tăng dần.
7. **Promotion:** toàn bộ audience và traffic chuyển sang candidate sau khi tất cả checkpoint đạt.

Ví dụ này cho thấy audience, traffic và time được thay đổi riêng biệt để nhóm vận hành biết chính xác điều gì thay đổi ở mỗi bước.

### 6.2. Bảng rollout kết hợp minh họa

| Giai đoạn | Audience | Candidate traffic trong audience | Cửa sổ tối thiểu | Điều kiện qua bước |
|---|---|---:|---:|---|
| Smoke | Nội bộ | 100% | 5 phút | Startup, route, dependency |
| Pilot | 10 tenant đại diện | 10% | 15 phút + đủ mẫu | Error/latency/business đạt |
| Pilot mở rộng | 10 tenant | 50% | 20 phút + đủ mẫu | Metrics ổn định ở tải cao hơn |
| Cohort mở rộng | 100 tenant phân tầng | 10% | 15 phút + đủ mẫu | Không có regression theo tầng |
| Ramp | 100 tenant | 25% → 50% | Theo checkpoint | Capacity và business metrics đạt |
| Broad rollout | Tất cả tenant | 10% → 50% → 100% | Theo SLO | Tất cả guardrail đạt |

Đây chỉ là một ví dụ minh họa. Với hệ thống nhạy cảm, có thể giữ audience nhỏ lâu hơn; với dịch vụ ít traffic, phải tăng thời gian hoặc dùng synthetic traffic để có đủ tín hiệu.

### 6.3. Chỉ thay một chiều mỗi lần khi cần xác định nguyên nhân

Nếu cùng lúc mở audience từ 10 lên 1.000 tenant, traffic từ 10% lên 50% và bỏ qua cửa sổ quan sát, khi metrics xấu sẽ khó biết yếu tố nào gây ra vấn đề.

Một nguyên tắc hữu ích:

- Giữ audience cố định, tăng traffic để kiểm tra năng lực xử lý.
- Giữ traffic weight cố định, mở audience để kiểm tra đa dạng hành vi.
- Giữ cả hai cố định, kéo dài thời gian để quan sát lỗi trễ hoặc chu kỳ nghiệp vụ.

Không phải lúc nào cũng phải chỉ đổi một chiều. Nhưng khi đang tìm nguyên nhân hoặc rủi ro cao, thay đổi có kiểm soát giúp diễn giải kết quả rõ hơn.

## 7. Điều kiện promotion, pause và rollback

### 7.1. Promotion gate

Mỗi bước nên có điều kiện rõ ràng:

- Candidate đã nhận đúng audience và traffic weight.
- Lượng request/user/job đủ để đánh giá.
- Error rate và timeout không vượt guardrail.
- Latency p95/p99 không regression quá mức.
- CPU/memory, connection pool và dependency còn headroom.
- Business metrics và tính đúng đắn dữ liệu đạt yêu cầu.
- Không có tác dụng phụ trùng hoặc mất message.
- Dashboard, alert và người trực sẵn sàng.

**Thời gian chờ là điều kiện tối thiểu, không phải bằng chứng duy nhất để promote.**

### 7.2. Pause hoặc hold

Giữ nguyên bước hiện tại khi:

- Metrics chưa đủ mẫu.
- Chưa quan sát hết chu kỳ nghiệp vụ.
- Một tầng/cohort có dấu hiệu bất thường nhưng phạm vi chưa rõ.
- Shared dependency tăng tải.
- Có thay đổi ngoài kế hoạch ở config hoặc routing.
- Chưa thống nhất được ý nghĩa của một tín hiệu.

Hold có thể tiếp tục phục vụ candidate ở tỷ lệ hiện tại hoặc tạm ngừng cấp traffic mới tùy runbook. Cần phân biệt **giữ tỷ lệ** với **đưa traffic candidate về 0**.

### 7.3. Rollback hoặc giảm exposure

Khi vượt guardrail nghiêm trọng:

1. Dừng tăng tỷ lệ hoặc mở thêm audience.
2. Đưa traffic candidate về stable hoặc tắt feature flag theo cơ chế đã thiết kế.
3. Xác nhận stable đủ capacity và route đã thực sự đổi.
4. Kiểm tra request/session/job đang xử lý dở.
5. Đối soát dữ liệu và tác dụng phụ candidate đã tạo.
6. Quyết định rollback image/config, forward fix hoặc phục hồi dữ liệu.

Rollback route không hoàn tác database migration, message đã phát, email đã gửi hay giao dịch đã hoàn tất.

## 8. Ví dụ cấu hình và điều phối trên Kubernetes

### 8.1. Argo Rollouts: traffic weight kết hợp time pause

Ví dụ Rollout với các bước traffic:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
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
            - containerPort: 8080
  strategy:
    canary:
      canaryService: catalog-canary
      stableService: catalog-stable
      trafficRouting:
        istio:
          virtualService:
            name: catalog-api
            routes:
              - primary
      steps:
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 10
        - pause: {}
        - setWeight: 25
        - pause:
            duration: 20m
        - setWeight: 50
        - pause: {}
```

Ví dụ thể hiện traffic weight và thời gian pause trong cùng một policy. Cần cấu hình đầy đủ Service stable/canary, VirtualService, selector, controller và phiên bản CRD tương thích với cluster thực tế. Pause không có duration có thể chờ thao tác promotion thủ công; pause có duration sẽ chờ hết khoảng thời gian đã đặt.

Cấu hình này **không tự tạo audience cohort theo user/tenant**. Muốn kiểm soát audience, cần thêm routing rule, feature flag hoặc cơ chế assignment ở gateway.

### 8.2. Feature flag: mở audience mà giữ nguyên traffic trong cohort

Một hệ thống feature flag có thể quản lý nhóm được bật tính năng mới:

```text
if user.is_internal:
    candidate_enabled = true
elif user.tenant_id in pilot_tenant_allowlist:
    candidate_enabled = true
else:
    candidate_enabled = false

if candidate_enabled:
    evaluate_candidate_path()
else:
    evaluate_stable_path()
```

Đây là logic minh họa. Trong hệ thống thật, cần xác thực danh tính, quản lý allowlist, audit thay đổi và đảm bảo flag có giá trị nhất quán giữa các service. Feature flag chọn code path; nó không nhất thiết tạo một Deployment hoặc Pod riêng.

### 8.3. Kiểm tra trạng thái rollout

```bash
kubectl argo rollouts get rollout catalog-api -n production
kubectl argo rollouts get rollout catalog-api -n production --watch
kubectl get pods -n production -l app=catalog-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

Tên lệnh và khả năng hiển thị phụ thuộc phiên bản Argo Rollouts CLI. Cần xác nhận plugin/CLI và RBAC đã được cài đặt trước khi dùng.

### 8.4. Tăng tỷ lệ không đồng nghĩa tăng số replica

Nếu controller chỉ tăng số canary Pod mà không tích hợp traffic router, tỷ lệ request có thể chỉ được xấp xỉ qua load balancing. Đối với weighted routing chính xác hơn, cấu hình gateway/service mesh hoặc controller integration và đo traffic thực tế theo version.

## 9. Ba tình huống chọn chiều điều khiển

### Tình huống A — API có traffic lớn, lỗi xuất hiện nhanh

**Bối cảnh:** API catalog nhận hàng chục nghìn request mỗi phút; candidate thay đổi truy vấn đọc; metrics theo version đầy đủ.

**Cách chọn:**

- Bắt đầu với audience rộng nhưng traffic weight nhỏ, ví dụ 1%.
- Giữ ít nhất một cửa sổ đủ để quan sát request theo endpoint và client.
- Tăng 5%, 10%, 25%, 50% nếu guardrail đạt.
- Không cần giới hạn cohort quá hẹp nếu traffic routing và metric phân biệt version đáng tin cậy.

**Trọng tâm:** traffic percentage kiểm soát mức tải; time đảm bảo có đủ cửa sổ quan sát.

### Tình huống B — SaaS có tenant lớn và nhỏ, hành vi khác nhau

**Bối cảnh:** API billing phục vụ nhiều tenant; một số tenant có hàng triệu record và khối lượng giao dịch lớn. Candidate thay đổi logic tính hóa đơn.

**Cách chọn:**

- Mở đầu với tenant pilot được chọn theo phân tầng quy mô và loại nghiệp vụ.
- Giữ cohort ổn định theo tenant ID.
- Giới hạn traffic của candidate trong cohort ban đầu.
- Chờ ít nhất một chu kỳ tính hóa đơn hoặc dùng dataset đối soát đã chuẩn bị.
- Mở rộng cohort theo tier khi kết quả và đối soát đạt.

**Trọng tâm:** audience quyết định ai được thử; time phải theo chu kỳ nghiệp vụ; traffic weight không được xem là đại diện cho tỷ lệ tenant.

### Tình huống C — Worker xử lý batch ban đêm

**Bối cảnh:** worker xử lý dữ liệu lớn, mỗi job chạy hàng chục phút; lỗi chỉ xuất hiện với một số định dạng file.

**Cách chọn:**

- Chọn một cohort file/dataset đại diện có masking và kiểm tra định dạng biên.
- Chạy candidate ở tỷ lệ job nhỏ hoặc queue/partition cô lập.
- Dùng thời gian quan sát theo chu kỳ job, số lượng file và kết quả đầu ra.
- Mở rộng số job khi không có lỗi dữ liệu, duplicate side effect hoặc backlog bất thường.

**Trọng tâm:** số job và loại dữ liệu quan trọng hơn phần trăm Pod; time phải đủ để job hoàn tất và đối soát.

## 10. Các sai lầm thường gặp

1. **Chỉ đặt lịch tăng theo thời gian.** Hết 10 phút không chứng minh candidate đạt guardrail; cần metrics và đủ mẫu.
2. **Nhầm traffic weight với replica ratio.** 2 Pod trên 12 Pod không luôn tương đương 16,7% request.
3. **Nhầm audience với traffic.** 10% user không có nghĩa 10% request; tenant lớn có thể tạo tải áp đảo.
4. **Mở đồng thời cả ba chiều mà không có checkpoint.** Khi lỗi xuất hiện khó biết thay đổi nào gây ra.
5. **Dùng nhóm nội bộ làm bằng chứng cuối.** Internal traffic thường không đại diện đầy đủ hành vi production.
6. **Chỉ theo dõi metric tổng.** Một endpoint hoặc cohort có thể lỗi nặng trong khi tổng thể vẫn ổn.
7. **Không giữ cohort ổn định.** User/session có thể nhảy giữa stable và candidate làm nhiễu trải nghiệm và kết quả.
8. **Không đo tỷ lệ traffic thực tế.** Router weight có thể khác phân phối request do connection reuse và skew.
9. **Promotion chỉ dựa trên readiness.** Pod Ready không chứng minh dữ liệu và nghiệp vụ đúng.
10. **Rollback chỉ đổi route.** Cần xem xét schema, message, giao dịch và side effect candidate đã tạo.

## 11. Mẫu policy progressive delivery

Có thể dùng mẫu sau trong release plan:

```text
Release ID:
Service:
Candidate image digest:
Config revision:
Schema / migration version:
Stable version:
Candidate version:

Audience:
Assignment unit:
Cohort rule / salt version:
Excluded groups:
Traffic measurement unit:

Step 0:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Step 1:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Step 2:
  Audience:
  Candidate traffic:
  Minimum observation window:
  Minimum sample:
  Guardrails:
  Promotion owner:

Pause conditions:
Rollback conditions:
Forward-fix conditions:
Stable capacity for rollback:
Data / side-effect reconciliation:
On-call owner:
Final promotion approval:
Release record:
```

Policy phải ghi rõ đơn vị của tỷ lệ (request, user, tenant, message hoặc job), cách đo thực tế, điều kiện đủ mẫu và người có quyền promotion. Nếu thiếu một trong các thông tin đó, con số phần trăm có thể bị diễn giải sai.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Tăng theo thời gian trả lời câu hỏi gì, và vì sao hết thời gian không đủ để promotion?

*Gợi ý trả lời:* Nó trả lời khi nào bước tiếp theo được xem xét. Hết thời gian không chứng minh đủ mẫu, health tốt hoặc chu kỳ nghiệp vụ đã hoàn tất; cần guardrail và bằng chứng.

**Câu 2.** Candidate có 2 Pod trên tổng 12 Pod. Có thể kết luận nó nhận 16,7% request không?

*Gợi ý trả lời:* Không. Số Pod không đồng nghĩa traffic weight; cần biết cơ chế router, kết nối dài, sticky session, năng lực Pod và đo request thực tế theo version.

**Câu 3.** Có 100 tenant pilot, 100% request của họ đi vào candidate. Đây có phải rollout 100% production không?

*Gợi ý trả lời:* Không. Candidate chỉ phục vụ 100% traffic của cohort pilot; các tenant còn lại vẫn có thể ở stable.

**Câu 4.** Khi muốn kiểm tra khả năng chịu tải, nên thay đổi chiều nào trước?

*Gợi ý trả lời:* Giữ audience ổn định và tăng traffic weight để kiểm tra tải. Đồng thời theo dõi dependency và business metrics.

**Câu 5.** Khi muốn kiểm tra một phân khúc tenant lớn, nên thay đổi chiều nào?

*Gợi ý trả lời:* Mở rộng audience có chủ đích bằng cách thêm tenant lớn đã được chọn/đối soát; giữ traffic weight và cửa sổ quan sát đủ kiểm soát để phân biệt tác động.

**Câu 6.** Có thể dùng feature flag để thực hiện audience rollout mà không tạo hai Deployment không?

*Gợi ý trả lời:* Có. Feature flag có thể chọn code path theo user/tenant. Tuy nhiên, cần kiểm soát shared state, tương thích dữ liệu, quyền thay đổi flag và quan sát theo cohort.

**Câu 7.** Nếu candidate ổn ở 10% traffic nhưng lỗi khi mở 50%, cần kiểm tra gì?

*Gợi ý trả lời:* Capacity, connection pool, dependency saturation, cache/database contention, phân bố request mới, tenant skew và giới hạn downstream. Lỗi có thể chỉ xuất hiện khi tải vượt ngưỡng.

## Kết luận

Phát hành tăng dần có ba chiều điều khiển riêng: **thời gian quyết định khi nào đánh giá bước kế tiếp; tỷ lệ lưu lượng quyết định bao nhiêu request/workload đi vào candidate; nhóm đối tượng quyết định ai được tiếp xúc với phiên bản mới**.

Thiết kế tốt phải ghi rõ đơn vị đo, cohort, tỷ lệ thực tế, cửa sổ quan sát, guardrail và người phê duyệt. Có thể phối hợp cả ba chiều để giới hạn blast radius và thu thập bằng chứng theo từng giai đoạn. Chỉ mở rộng khi đủ mẫu, health và nghiệp vụ đạt yêu cầu; khi có bất thường, giữ hoặc giảm exposure, đưa traffic về stable và đối soát dữ liệu theo runbook.

