# Phân biệt phát hành tăng dần với A/B testing và mở rộng quy mô thông thường

## 1. Ba hoạt động có thể cùng dùng traffic production nhưng giải quyết ba bài toán khác nhau

**Progressive Delivery (phát hành tăng dần)**, **A/B testing** và **scaling (mở rộng quy mô)** thường xuất hiện cùng lúc trong một hệ thống cloud-native. Cả ba có thể điều chỉnh số người dùng, request hoặc Pod tham gia, nhưng mục tiêu và cách ra quyết định khác nhau:

- **Progressive Delivery** giảm rủi ro khi đưa một phiên bản hoặc tính năng mới vào production. Hệ thống mở rộng phạm vi tiếp cận theo từng bước, quan sát health/telemetry và chỉ tiếp tục khi các guardrail đạt.
- **A/B testing** đo tác động của các biến thể sản phẩm hoặc trải nghiệm bằng một thử nghiệm có thiết kế. Người dùng được phân vào nhóm so sánh theo quy tắc đã định, sau đó phân tích xem biến thể nào tạo ra kết quả tốt hơn theo giả thuyết.
- **Scaling thông thường** điều chỉnh năng lực xử lý để đáp ứng tải. Hệ thống thêm/bớt replica hoặc tăng/giảm tài nguyên theo nhu cầu, thường giữ nguyên phiên bản và hành vi sản phẩm.

Có thể nhớ bằng ba câu hỏi:

| Hoạt động | Câu hỏi cần trả lời |
| --- | --- |
| Progressive Delivery | Phiên bản mới có an toàn để mở rộng tới nhiều traffic hơn không? |
| A/B testing | Biến thể A hay B tạo ra kết quả sản phẩm tốt hơn theo giả thuyết? |
| Scaling | Hệ thống cần bao nhiêu năng lực để phục vụ tải hiện tại và dự kiến? |

Ba hoạt động có thể kết hợp, nhưng không nên dùng kết quả của hoạt động này để kết luận thay cho hoạt động khác. Canary không tự động là một A/B test; thêm Pod không có nghĩa là phát hành đã an toàn; A/B test thắng về conversion cũng không chứng minh hệ thống mới đáp ứng SLO khi tải cao.

## 2. Progressive Delivery: kiểm soát rủi ro của một lần phát hành

### 2.1. Mục tiêu và cách hoạt động

Progressive Delivery là cách đưa thay đổi vào production theo từng phạm vi có kiểm soát. Phạm vi có thể tăng theo tỷ lệ request, nhóm người dùng, tenant, region, cluster hoặc loại thiết bị. Mỗi bước có health gate và quyết định rõ ràng:

1. Chuẩn bị artifact, cấu hình, schema và dependency.
2. Đưa phiên bản mới tới một phạm vi nhỏ hoặc môi trường song song.
3. Đo lỗi, latency, saturation, dữ liệu và chỉ báo nghiệp vụ.
4. Tiếp tục tăng phạm vi khi guardrail đạt.
5. Giữ nguyên, tạm dừng, hủy rollout hoặc rollback khi có tín hiệu xấu.
6. Hoàn tất phát hành và tiếp tục quan sát sau khi chuyển 100%.

Các kỹ thuật có thể được dùng gồm:

- **Canary:** chuyển một phần traffic hoặc một nhóm người dùng sang phiên bản mới.
- **Blue-Green:** dựng môi trường mới, kiểm tra rồi chuyển traffic giữa hai môi trường.
- **Rolling Update:** thay Pod theo từng đợt với giới hạn surge/unavailable.
- **Feature flag/ring rollout:** triển khai code trước, sau đó bật tính năng theo cohort hoặc nhóm đối tượng.
- **Automated analysis:** dùng metrics/log/trace và business guardrail để tự động hoặc bán tự động quyết định promotion/abort.

Progressive Delivery tập trung vào **độ an toàn và khả năng kiểm soát blast radius**. Câu hỏi chính không phải tính năng mới có làm người dùng thích hơn hay không, mà là bản phát hành có hoạt động đúng, ổn định và đủ điều kiện mở rộng hay không.

### 2.2. Guardrail của một lần phát hành

Các tín hiệu thường dùng:

| Nhóm | Ví dụ guardrail |
| --- | --- |
| Health | Pod Ready, startup thành công, không restart bất thường |
| Reliability | HTTP 5xx, timeout, exception, retry và tỷ lệ request thất bại |
| Performance | p95/p99 latency, throughput và thời gian xử lý |
| Saturation | CPU/memory, throttling, connection pool, queue lag |
| Data integrity | Bản ghi trùng, trạng thái không hợp lệ, lỗi migration |
| Business safety | Payment failure, order failure, refund bất thường hoặc giao dịch bị tính sai |

Guardrail cần được định nghĩa trước khi mở traffic. Một lỗi nghiêm trọng như thanh toán trùng hoặc mất dữ liệu có thể yêu cầu dừng ngay dù tỷ lệ lỗi tổng chưa vượt ngưỡng thống kê.

### 2.3. Ví dụ rollout tăng dần

Giả sử dịch vụ orders phát hành v2.4:

~~~text
Stable v2.3: 100% traffic
       |
Canary v2.4: 1%  → xác minh route và health
       |
Canary v2.4: 5%  → so sánh lỗi, latency, DB và queue
       |
Canary v2.4: 20% → kiểm tra thêm tải và nghiệp vụ
       |
Canary v2.4: 50% → đánh giá ở mức traffic đáng kể
       |
Canary v2.4: 100% → hoàn tất chuyển đổi
~~~

Các tỷ lệ chỉ là ví dụ. Thời gian giữ mỗi bước phụ thuộc lưu lượng, số mẫu, mức độ rủi ro và chu kỳ nghiệp vụ. Nếu chưa đủ dữ liệu, giữ nguyên tỷ lệ hoặc kéo dài thời gian quan sát; không tăng chỉ vì đã hết giờ.

## 3. A/B testing: đo tác động của một giả thuyết sản phẩm

### 3.1. Mục tiêu khác với kiểm tra an toàn phát hành

A/B testing là một thử nghiệm có kiểm soát để so sánh hai hoặc nhiều biến thể. Trước khi chạy, nhóm sản phẩm/analytics cần xác định:

- **Giả thuyết:** thay đổi nào được kỳ vọng cải thiện điều gì?
- **Biến thể:** A là control, B là treatment; khác biệt cần được mô tả rõ.
- **Đơn vị phân nhóm:** user, account, tenant, session hoặc đối tượng phù hợp.
- **Chỉ số chính:** conversion, retention, revenue per user, task completion hoặc KPI khác.
- **Guardrail:** latency, error rate, refund, complaint, unsubscribe hoặc chỉ số bảo vệ.
- **Cỡ mẫu và thời gian:** đủ để phát hiện mức tác động có ý nghĩa thực tế.
- **Quy tắc phân tích:** thời điểm kết thúc, cách xử lý missing data và phương pháp thống kê.

A/B test tập trung vào **hiệu quả của thay đổi**. Ví dụ: nút “Thanh toán” màu xanh có làm tăng tỷ lệ hoàn tất checkout so với nút màu xám không? Hai biến thể có thể chạy trên cùng một phiên bản backend và chỉ khác giao diện/feature flag.

### 3.2. Phân nhóm và giữ cohort ổn định

Người dùng cần được phân nhóm theo quy tắc đã xác định, thường dùng random assignment hoặc hash ổn định trên ID phù hợp. Một user đã vào nhóm B nên tiếp tục nhìn thấy biến thể B trong suốt thử nghiệm, tránh nhảy qua lại giữa A và B.

Ví dụ pseudocode:

~~~text
bucket = stable_hash(experiment_id, account_id) mod 100
if bucket < 50:
    assign variant A
else:
    assign variant B
~~~

Đây chỉ là minh họa logic phân nhóm. Trong thực tế cần xử lý account/tenant dùng chung, người dùng chưa đăng nhập, consent, cross-device, bot, nhân viên nội bộ và quyền riêng tư. Không dùng dữ liệu nhạy cảm làm khóa phân nhóm nếu không có cơ sở và kiểm soát phù hợp.

### 3.3. Chỉ số và suy luận thống kê

A/B test cần so sánh kết quả trên đơn vị phân nhóm phù hợp. Ví dụ conversion rate:

[
ConversionRate = \frac{UsersWithDesiredOutcome}{EligibleExposedUsers}
\]

Nếu đơn vị phân nhóm là account, mẫu số và kết quả cũng nên được tính theo account. Không chia số giao dịch cho số session rồi gọi đó là tỷ lệ chuyển đổi người dùng.

Kết quả cần xem:

- Chênh lệch tuyệt đối và tương đối giữa A và B.
- Khoảng tin cậy hoặc mức bất định của ước lượng.
- Cỡ mẫu, power và minimum detectable effect (MDE).
- Thời gian thử nghiệm đủ bao phủ chu kỳ ngày/tuần hoặc mùa vụ liên quan.
- Sample Ratio Mismatch (SRM): tỷ lệ phân nhóm quan sát có lệch đáng kể so với tỷ lệ thiết kế không?
- Guardrail có suy giảm dù chỉ số chính tăng không?

Không dừng thử nghiệm sớm chỉ vì dashboard tạm thời cho thấy B thắng. Việc xem dữ liệu liên tục rồi chọn thời điểm có kết quả đẹp làm tăng nguy cơ false positive nếu không dùng phương pháp sequential testing phù hợp.

### 3.4. A/B testing không thay thế kiểm thử an toàn

Một biến thể có thể tăng conversion nhưng đồng thời gây lỗi thanh toán, tăng latency hoặc ghi dữ liệu sai. Do đó A/B test cũng cần guardrail kỹ thuật và nghiệp vụ. Nếu guardrail nghiêm trọng thất bại, dừng treatment theo quy tắc đã định, dù chỉ số chính đang tích cực.

## 4. Scaling: điều chỉnh năng lực xử lý theo tải

### 4.1. Mục tiêu của scaling

Scaling điều chỉnh năng lực hệ thống để đáp ứng tải, bảo đảm hiệu năng và tối ưu chi phí:

- **Horizontal scaling:** tăng hoặc giảm số replica/instance.
- **Vertical scaling:** tăng hoặc giảm CPU/memory của một instance/Pod.
- **Autoscaling:** tự động điều chỉnh theo CPU, memory, request rate, queue depth hoặc metric tùy chỉnh.
- **Cluster/node scaling:** thêm hoặc bỏ node để có chỗ chạy workload.

Scaling thường không thay đổi phiên bản ứng dụng hay phân nhóm người dùng. Ví dụ orders v2.3 vẫn chạy, nhưng HPA tăng từ 4 lên 12 Pod khi CPU vượt ngưỡng hoặc traffic tăng.

### 4.2. Kubernetes HPA minh họa

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 4
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

HPA trong ví dụ điều chỉnh số replica Deployment orders để CPU utilization trung bình hướng tới 70%, trong giới hạn 4–20 replica. Cần khai báo resource requests phù hợp; CPU utilization của HPA được tính dựa trên requests. Nếu dùng metric request rate hoặc queue depth, cần cấu hình custom/external metrics adapter và xác minh metric có sẵn.

Node autoscaler có thể bổ sung node khi Pod không schedule được, nhưng cần thời gian và quota cloud. HPA tăng replica không bảo đảm lập tức có node để chạy chúng.

### 4.3. Scaling không phải là rollout

Nếu tăng replicas từ 4 lên 12 nhưng tất cả Pod dùng cùng image/config revision, đây là scaling. Nếu thay image v2.3 sang v2.4 và tăng traffic cho v2.4 theo từng bước, đó là phát hành. Hai hoạt động có thể diễn ra đồng thời, nhưng phải theo dõi riêng:

- Scaling hỏi có đủ capacity cho tải không?
- Progressive Delivery hỏi phiên bản mới có an toàn để nhận thêm traffic không?

Một hệ thống có thể scale tốt nhưng phiên bản mới vẫn lỗi nghiệp vụ. Ngược lại, phiên bản mới có thể đúng về chức năng nhưng không đủ capacity khi traffic tăng.

## 5. Bảng so sánh ba khái niệm

| Tiêu chí | Progressive Delivery | A/B testing | Scaling thông thường |
| --- | --- | --- | --- |
| Mục tiêu | Giảm rủi ro khi phát hành | Đo tác động nhân quả của biến thể | Đáp ứng nhu cầu năng lực |
| Đối tượng thay đổi | Phiên bản, feature hoặc phạm vi release | Trải nghiệm/biến thể được thử nghiệm | Số instance/Pod hoặc tài nguyên |
| Cách phân phối | Theo traffic, cohort, ring, region hoặc môi trường | Phân nhóm theo assignment ổn định | Scheduler/autoscaler cấp thêm hoặc bớt capacity |
| Tiêu chí chính | Health, SLO, data integrity, release guardrail | KPI chính, guardrail, sample size và thống kê | CPU/memory, throughput, queue, latency và chi phí |
| Thời gian | Theo giai đoạn rollout và cửa sổ quan sát | Đủ thời gian/cỡ mẫu cho thử nghiệm | Theo biến động tải và policy autoscaling |
| Quyết định | Promote, pause, abort, rollback | Chọn biến thể, tiếp tục hoặc kết thúc experiment | Scale out/in hoặc giữ nguyên |
| Thất bại điển hình | Phiên bản mới gây regression | Kết luận sai do phân nhóm hoặc phân tích sai | Thiếu capacity, scale chậm hoặc scale quá mức |
| Ví dụ | Canary 5% rồi tăng lên 25% | 50% user thấy CTA A, 50% thấy CTA B | HPA tăng orders từ 4 lên 12 Pod |

## 6. Quan hệ giữa Progressive Delivery và A/B testing

Hai hoạt động có thể dùng chung cơ chế định tuyến hoặc feature flag nhưng cần tách mục tiêu:

**Progressive Delivery dùng Canary để kiểm tra độ an toàn của code mới.** Nhóm nhỏ nhận phiên bản mới, nhóm vận hành so sánh error rate, latency, saturation và chỉ báo nghiệp vụ. Nếu ổn định, tăng phạm vi; nếu lỗi, dừng hoặc rollback.

**A/B testing dùng assignment để so sánh hiệu quả sản phẩm.** Hai nhóm người dùng được giữ trong biến thể A/B theo thiết kế, đo KPI và guardrail trong suốt experiment. Khi experiment kết thúc, nhóm sản phẩm phân tích kết quả và quyết định biến thể nào nên được chọn.

Một Canary có thể được random theo user, nhưng điều đó không tự biến nó thành A/B test. Nếu chỉ quan sát lỗi và latency để quyết định có tiếp tục phát hành hay không, đó vẫn là progressive delivery. Một A/B test có thể chạy trên cùng một phiên bản ứng dụng bằng feature flag; không cần deploy hai image khác nhau.

### 6.1. Ví dụ hai tình huống

**Tình huống A – kiểm tra phiên bản backend mới**

- Stable orders v2.3 nhận 95% request.
- Canary orders v2.4 nhận 5%.
- Mục tiêu: phát hiện lỗi serialization, 5xx, latency tăng và payment failure.
- Nếu guardrail đạt, tăng Canary lên 20%, 50%, rồi 100%.
- Nếu v2.4 gây lỗi, đưa traffic về v2.3.

Đây là Progressive Delivery.

**Tình huống B – thử hai cách trình bày checkout**

- Cùng backend đã được triển khai ổn định.
- Nhóm A thấy nút checkout hiện tại; nhóm B thấy bố cục mới.
- User/account được phân nhóm ổn định 50/50.
- KPI chính: checkout completion; guardrail: payment failure, latency và refund.
- Sau khi đủ mẫu và phân tích thống kê, quyết định có áp dụng thiết kế mới không.

Đây là A/B testing.

### 6.2. Khi kết hợp cả hai

Có thể triển khai backend v2 bằng Canary để xác nhận an toàn trước. Sau khi backend ổn định, dùng feature flag để chạy A/B test giữa hai trải nghiệm UI. Khi đó:

1. Canary đo độ an toàn của bản phát hành backend.
2. Feature flag kiểm soát biến thể sản phẩm.
3. Experiment assignment giữ cohort A/B ổn định.
4. Autoscaler điều chỉnh capacity theo tải tổng và tải từng nhóm.
5. Các dashboard cần phân biệt release track và experiment variant để không gộp nhầm dữ liệu.

Nếu cùng lúc thay backend, UI, giá, thuật toán ranking và cấu hình hạ tầng, rất khó biết thay đổi nào gây ra kết quả. Hạn chế số biến thay đổi trong một experiment hoặc thiết kế phân tích phù hợp.

## 7. Quan hệ giữa Progressive Delivery và Scaling

### 7.1. Scaling hỗ trợ rollout nhưng không quyết định chất lượng release

Khi Canary tăng từ 5% lên 50%, nhóm Canary cần thêm replica hoặc capacity để nhận tải. Autoscaling có thể hỗ trợ, nhưng hệ thống cần thời gian scale out, pull image, warm cache và mở connection. Nếu tăng weight nhanh hơn tốc độ bổ sung capacity, Canary có thể quá tải dù code không có lỗi.

Ngược lại, khi rollout bị pause, HPA vẫn có thể scale Stable hoặc Canary theo metric của chúng. Điều này không có nghĩa release được promote.

### 7.2. Tránh để autoscaling che giấu regression

Giả sử Canary xử lý mỗi request tốn CPU gấp đôi Stable. HPA tự tăng số Pod Canary, giữ latency trong SLO. Nếu chỉ nhìn latency, đội vận hành có thể không nhận ra chi phí tài nguyên đã tăng đáng kể.

Vì vậy, so sánh thêm:

- CPU-seconds trên mỗi request thành công.
- Memory per Pod và tổng memory theo track.
- Số replica cần thiết cho cùng RPS.
- Queue lag và connection pool.
- Chi phí ước tính trên mỗi giao dịch hoặc mỗi 1.000 request.

Autoscaling có thể bảo vệ SLO trong ngắn hạn nhưng không xóa đi regression về hiệu suất hoặc chi phí.

### 7.3. HPA và controller rollout cần phối hợp

Khi dùng Argo Rollouts hoặc controller progressive delivery, cần xác định rõ ai quản lý replica count. HPA có thể scale target Rollout, nhưng policy scale và cách controller phân bổ replica giữa stable/canary phải được cấu hình, kiểm thử theo phiên bản công cụ đang dùng. Tránh tạo nhiều HPA cùng điều khiển một scale target hoặc để autoscaler và pipeline liên tục ghi đè quyết định của nhau.

Với hai Deployment độc lập cho Blue và Green, có thể cần policy autoscaling riêng cho từng nhóm. Đặt min/max phù hợp để Green có đủ replica trước cutover và Blue còn khả năng nhận lại traffic nếu rollback.

## 8. Công cụ và ví dụ triển khai

### 8.1. Công cụ Progressive Delivery

- **Argo Rollouts:** cung cấp tài nguyên Rollout, bước setWeight/pause, analysis và tích hợp traffic router.
- **Flagger:** tự động hóa progressive delivery và đánh giá metric với các provider/ingress/service mesh được hỗ trợ.
- **Gateway API/Ingress/service mesh/cloud load balancer:** điều khiển traffic tới stable/canary hoặc blue/green.
- **Feature flag platform:** bật/tắt tính năng theo user, tenant, cohort hoặc điều kiện.

Kubernetes Service selector thông thường không chia tỷ trọng request chính xác 95/5. Nếu cần weighted routing, dùng traffic router hỗ trợ như Gateway API implementation, ingress controller, service mesh hoặc cloud load balancer phù hợp.

Ví dụ trích đoạn Argo Rollouts:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders
  namespace: prod
spec:
  replicas: 6
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.com/orders:v2.4.0
          ports:
            - containerPort: 8080
  strategy:
    canary:
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - setWeight: 20
        - pause:
            duration: 10m
        - setWeight: 50
        - pause:
            duration: 15m
        - setWeight: 100
~~~

Đây là ví dụ rút gọn để minh họa chuỗi bước. Trong triển khai thực tế cần khai báo Service stable/canary và trafficRouting phù hợp nếu muốn điều khiển tỷ trọng request chính xác; nếu không có traffic router, setWeight có thể được biểu diễn bằng tỷ lệ Pod và không bảo đảm chính xác tỷ lệ request. Cần bổ sung analysis/health gate, resource requests, probes, image digest và cấu hình bảo mật trước khi dùng.

### 8.2. Công cụ A/B testing

A/B testing thường cần:

- Feature flag hoặc experimentation platform để assignment.
- Stable bucketing để user không đổi nhóm giữa experiment.
- Event tracking có exposure event và outcome event.
- Analytics/warehouse để tính KPI, cohort, sample size và kiểm định.
- Guardrail dashboard để dừng treatment khi gây hại.

Không nên tự tạo random assignment độc lập ở mỗi request nếu hành trình người dùng kéo dài nhiều request. Người dùng có thể thấy cả A và B, làm nhiễu kết quả và gây trải nghiệm không nhất quán.

### 8.3. Công cụ Scaling

- Kubernetes HPA cho CPU/memory hoặc custom metrics.
- KEDA cho event-driven scaling theo queue/stream hoặc nguồn metric được hỗ trợ.
- Cluster Autoscaler hoặc node autoscaling của cloud để bổ sung node.
- Vertical Pod Autoscaler (VPA) để đề xuất hoặc điều chỉnh requests theo cấu hình.
- Cloud autoscaling group/service autoscaler để thay đổi instance hoặc task count.

Mỗi bộ điều khiển cần có giới hạn min/max, cooldown/stabilization, quota và cảnh báo chi phí. Scaling quá nhanh có thể gây connection storm hoặc làm dependency quá tải; scale-in quá nhanh có thể ngắt request đang chạy nếu drain không đúng.

## 9. Chọn đúng cách cho từng mục tiêu

| Nhu cầu | Cách tiếp cận phù hợp | Điều cần đo |
| --- | --- | --- |
| Phát hành backend mới, muốn giới hạn blast radius | Progressive Delivery/Canary | Error, latency, data integrity, dependency và business safety |
| Thay toàn bộ môi trường sau khi kiểm tra môi trường mới | Progressive Delivery/Blue-Green | Green health/capacity, cutover, session và rollback |
| Thử giao diện hoặc thuật toán để tăng conversion | A/B testing | KPI chính, guardrail, cohort, sample size và thống kê |
| Tăng năng lực khi traffic giờ cao điểm | Horizontal/vertical autoscaling | RPS, CPU/memory, queue, latency, cost và quota |
| Triển khai code nhưng chưa mở tính năng | Deploy dark + feature flag | Health bản phát hành, flag state và quyền truy cập |
| Canary tăng tải khiến Pod thiếu CPU | Progressive Delivery kết hợp Scaling | Health theo track và capacity/chi phí theo track |

Nếu mục tiêu là phát hiện regression của release, hãy dùng health gate và release metrics. Nếu mục tiêu là chọn trải nghiệm sản phẩm tốt hơn, thiết kế experiment. Nếu mục tiêu là xử lý tải tăng, điều chỉnh capacity. Khi cần cả ba, thiết kế riêng từng quyết định và ghi rõ thứ tự.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| Canary 5% đồng nghĩa A/B test 5/95 | Canary thường kiểm tra an toàn release, không nhất thiết có giả thuyết hay thiết kế thống kê | Canary là cơ chế progressive exposure; chỉ là A/B test khi có experiment design phù hợp |
| HPA tăng Pod nghĩa là rollout thành công | HPA chỉ thay đổi capacity; code có thể vẫn lỗi | Đánh giá health/version riêng với scaling |
| A/B test B thắng nghĩa là code B an toàn | KPI có thể tăng trong khi error, latency hoặc data integrity xấu | Cần release guardrail và kiểm thử kỹ thuật |
| Không thấy lỗi ở 1% thì có thể tăng ngay | Sample size có thể quá nhỏ hoặc chưa gặp hành trình hiếm | Kiểm tra traffic mix, số mẫu, chu kỳ và mức rủi ro |
| Tăng replicas sẽ giảm mọi latency | Dependency, lock, queue hoặc database có thể là bottleneck | Xác định bottleneck trước khi scale |
| Hai nhóm A/B có thể đổi variant mỗi request | Cohort bị nhiễm chéo và trải nghiệm không nhất quán | Assignment ổn định theo đơn vị thử nghiệm |
| Autoscaling có thể thay thế capacity planning | Quota, node startup, IP và dependency vẫn có giới hạn | Đặt headroom và đo thời gian scale thực tế |
| Có thể kết luận từ dashboard tổng | Tỷ trọng nhỏ có thể bị che trong metric tổng | Phân đoạn theo release track và experiment variant |

## 11. Bài thực hành: phân biệt và kết hợp ba hoạt động

**Bối cảnh:** nhóm orders muốn phát hành backend v2.4, thử giao diện checkout mới và chuẩn bị tải cao điểm. Hạ tầng có Kubernetes, Gateway API hoặc ingress hỗ trợ weighted routing, feature flag, Prometheus/Grafana và HPA.

### Phần A – Phân loại mục tiêu

1. Viết mục tiêu phát hành backend v2.4 và chọn Canary/Blue-Green phù hợp.
2. Viết giả thuyết sản phẩm cho giao diện checkout mới, chọn KPI chính và guardrail.
3. Xác định metric tải nào cần kích hoạt HPA và min/max replicas.
4. Chỉ ra quyết định nào thuộc release controller, experiment platform và autoscaler.

### Phần B – Thực hiện Progressive Delivery

1. Deploy v2.4 với artifact digest đã xác nhận.
2. Mở 5% traffic vào Canary.
3. Quan sát error rate, p95/p99, CPU/request, DB connection và payment failure.
4. Tăng lên 20% nếu guardrail đạt; dừng hoặc rollback trong lab nếu xuất hiện lỗi.
5. Ghi lại thời điểm, release ID, traffic weight và lý do quyết định.

### Phần C – Thiết kế A/B test

1. Dùng feature flag để phân nhóm account ổn định vào A/B.
2. Xác định KPI checkout completion, mẫu số và MDE.
3. Tính sample size/time window theo lưu lượng dự kiến.
4. Kiểm tra SRM, exposure event và outcome event.
5. Phân tích kết quả cùng guardrail kỹ thuật/nghiệp vụ; không kết luận chỉ từ một snapshot dashboard.

### Phần D – Thực hiện Scaling

1. Tạo HPA cho orders với min/max và CPU target phù hợp.
2. Tạo tải thử trong môi trường lab và quan sát số replica.
3. Kiểm tra thời gian Pod Ready, node autoscaling, queue và database connection.
4. So sánh chi phí/1.000 request giữa trước và sau scale.
5. Xác minh autoscaling không ghi đè hoặc làm sai bước promotion của rollout.

**Tiêu chí hoàn thành:** người học giải thích được ba mục tiêu khác nhau; triển khai được release theo guardrail; thiết kế được A/B experiment có cohort và thống kê; cấu hình được scaling theo tải; và chứng minh ba cơ chế không thay thế lẫn nhau.

## 12. Checklist lựa chọn và vận hành

### Progressive Delivery

- [ ] Có release ID, artifact digest và config revision.
- [ ] Có phạm vi ban đầu, bước tăng traffic và health gate.
- [ ] Metrics tách stable/canary, đủ mẫu và có business guardrail.
- [ ] Có điều kiện pause/abort/rollback và người chịu trách nhiệm.

### A/B testing

- [ ] Có giả thuyết, control/treatment và đơn vị phân nhóm.
- [ ] Assignment ổn định, có exposure event và outcome event.
- [ ] KPI chính, guardrail, sample size, MDE và thời gian thử nghiệm đã xác định.
- [ ] Có kiểm tra SRM, bias, missing data và quy tắc phân tích.

### Scaling

- [ ] Metric kích hoạt scaling phản ánh bottleneck thực tế.
- [ ] Requests/limits, min/max, cooldown và quota được cấu hình.
- [ ] Node capacity, IP, storage và dependency đủ cho scale-out.
- [ ] Scale-in có drain và không làm gián đoạn request/job.
- [ ] Theo dõi chi phí và hiệu suất trên mỗi đơn vị công việc.

**Ghi nhớ:** Progressive Delivery bảo đảm một thay đổi được mở rộng an toàn; A/B testing tìm hiểu biến thể nào tạo kết quả tốt hơn; scaling cung cấp năng lực phù hợp với tải. Chúng có thể phối hợp trong cùng một hệ thống, nhưng mỗi hoạt động cần mục tiêu, dữ liệu đo và điều kiện quyết định riêng.
