# Chọn tỷ lệ ban đầu, thời gian quan sát và điều kiện tăng phạm vi

> **Chương:** Triển khai Canary  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** lựa chọn tỷ trọng traffic Canary ban đầu, quy mô mẫu và cửa sổ quan sát; thiết kế điều kiện tăng phạm vi, giữ nguyên, dừng hoặc rollback dựa trên sức khỏe ứng dụng, SLO và chỉ số nghiệp vụ trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chọn tỷ lệ Canary khởi đầu theo mức độ rủi ro, lưu lượng, khả năng cô lập và năng lực xử lý của nhóm thử nghiệm.
2. Phân biệt tỷ lệ request, tỷ lệ người dùng và tỷ lệ tài nguyên dành cho Canary.
3. Tính số mẫu tối thiểu và thời gian quan sát cần thiết để phát hiện thay đổi về error rate hoặc latency.
4. Thiết kế các cổng promotion dựa trên metric kỹ thuật, nghiệp vụ, độ tin cậy dữ liệu và điều kiện an toàn.
5. Xác định khi nào nên tăng traffic, giữ nguyên để thu thập thêm dữ liệu, dừng rollout hoặc rollback.
6. Áp dụng quy trình progressive delivery với Kubernetes Gateway/Ingress/service mesh hoặc cloud load balancer.

## 2. Canary là một chuỗi quyết định có kiểm soát

**Canary deployment** đưa một phần nhỏ lưu lượng hoặc một nhóm người dùng tới phiên bản mới trong khi phiên bản ổn định vẫn phục vụ phần còn lại. Đội vận hành quan sát tác động của phiên bản mới dưới tải thật, sau đó quyết định có mở rộng phạm vi hay không.

Một chu trình điển hình:

```text
Chuẩn bị Stable và Canary
          |
          v
Kiểm tra health + smoke test
          |
          v
Đặt tỷ lệ ban đầu (ví dụ 5%)
          |
          v
Quan sát đủ mẫu và đủ thời gian
          |
          v
Đánh giá các promotion gates
      /       |        \
   PASS     INCONCLUSIVE  FAIL
    |           |          |
    v           v          v
 Tăng tỷ lệ   Giữ tỷ lệ   Dừng / rollback
    |        hoặc thu mẫu      |
    v                         v
 Quan sát tiếp             Điều tra / khắc phục
    |
    v
 100% traffic
    |
    v
Xác nhận ổn định và kết thúc
```

Tỷ lệ ban đầu và thời gian quan sát không nên chọn theo thói quen hoặc một con số cố định cho mọi dịch vụ. Chúng phải phản ánh:

- Mức độ nghiêm trọng nếu phiên bản mới lỗi.
- Số request và số người dùng thực sự có thể đưa vào thử nghiệm.
- Khả năng phân biệt metric giữa Stable và Canary.
- Mức tải Canary có thể chịu an toàn.
- Tốc độ xuất hiện của lỗi và chu kỳ nghiệp vụ.
- Khả năng quay về Stable và tính tương thích dữ liệu.

Canary không phải là “gửi 5% rồi chờ vài phút”. Đây là một quy trình ra quyết định có điều kiện, dữ liệu và người chịu trách nhiệm.

## 3. Chọn tỷ lệ Canary ban đầu

### 3.1. Tỷ lệ traffic không phải tỷ lệ Pod

Nếu Gateway gửi 5% request đến Canary, điều đó không có nghĩa chỉ cần 5% số Pod so với Stable.

Số Pod cần dựa trên QPS, độ nặng request, throughput an toàn, concurrency, latency và mức dự phòng. Ví dụ Stable có 20 Pod, mỗi Pod xử lý an toàn 100 request/giây; peak traffic là 2.000 request/giây. Canary weight 5% tương ứng khoảng 100 request/giây. Một Pod có thể đủ theo phép tính cơ sở, nhưng production thường cần nhiều hơn để chịu lỗi instance, phân tán zone, burst và request không đồng đều.

Cũng cần bảo đảm Stable còn đủ capacity nếu rollback khiến nó nhận lại 100% traffic. Nếu Stable chỉ đủ 95% tải, Canary không có đường thoát an toàn khi phải đưa traffic về.

### 3.2. Tỷ lệ request, user và cohort khác nhau

- **Request-based weight:** router phân chia request theo tỷ trọng. Một user có thể gửi request đến cả Stable và Canary.
- **User/cohort-based assignment:** một nhóm tài khoản hoặc người dùng được gán ổn định vào Canary; phù hợp khi cần trải nghiệm nhất quán qua nhiều request.
- **Session-based routing:** giữ request của cùng phiên vào một backend, tránh mất trạng thái nhưng có thể làm tỷ lệ thực tế lệch so với weight.
- **Header/cookie/region routing:** chỉ định nhóm thử nghiệm theo điều kiện cụ thể; cần bảo vệ header và tránh người dùng tự giả mạo cohort.

Nếu thử nghiệm ảnh hưởng đến dữ liệu hoặc hành vi xuyên suốt một phiên, gán theo user/tenant thường dễ phân tích hơn phân chia request ngẫu nhiên. Nếu mục tiêu chỉ là đánh giá khả năng chịu tải backend, request-based routing có thể phù hợp.

### 3.3. Các yếu tố quyết định tỷ lệ khởi đầu

| Yếu tố | Nên bắt đầu nhỏ khi | Có thể cân nhắc tỷ lệ cao hơn khi |
|---|---|---|
| Mức độ ảnh hưởng | Có thể sai tiền, mất dữ liệu, ảnh hưởng bảo mật hoặc giao dịch | Thay đổi giao diện/logic ít rủi ro, dễ tắt và không có side effect |
| Mức độ cô lập | Dùng chung DB, cache, queue hoặc dependency nhạy cảm | Có isolation tốt, dữ liệu thử nghiệm và side effect được giới hạn |
| Lưu lượng | Traffic lớn, đủ mẫu ngay ở tỷ lệ thấp | Traffic nhỏ khiến tỷ lệ thấp không tạo đủ mẫu |
| Độ tin cậy metric | Chưa phân biệt được version/cohort hoặc telemetry thiếu | Có dashboard, baseline và alert theo version |
| Capacity | Canary mới chỉ có ít replica hoặc downstream gần giới hạn | Canary đã load test và có capacity dự phòng |
| Khả năng rollback | Stable chưa được xác nhận chịu toàn tải hoặc schema chưa tương thích | Stable đủ tải, rollback đã diễn tập và dữ liệu tương thích |

### 3.4. Mốc tỷ lệ minh họa

Một lịch tăng tỷ lệ thường gặp có thể là:

```text
1% -> 5% -> 10% -> 25% -> 50% -> 100%
```

Một số hệ thống dùng 5% → 25% → 50% → 100%. Hệ thống có rủi ro cao có thể bắt đầu 1% hoặc thấp hơn; hệ thống có traffic thấp đôi khi cần tỷ lệ lớn hơn để thu đủ mẫu. Đây là các ví dụ, không phải chuẩn bắt buộc.

Tỷ lệ đầu tiên cần đủ nhỏ để giới hạn phạm vi nếu lỗi xảy ra, nhưng đủ lớn để tạo dữ liệu có ý nghĩa trong cửa sổ quan sát. Nếu 1% tương đương 2 request mỗi giờ thì không thể kết luận ổn định sau 5 phút. Nếu 1% tương đương hàng nghìn request/giây thì 1% có thể đã là tải đáng kể.

### 3.5. Tính tải dự kiến của Canary

Công thức đơn giản:

```text
QPS_canary = QPS_total × traffic_weight

Pods_canary = ceil(QPS_canary / safe_QPS_per_pod)
```

Trong đó `safe_QPS_per_pod` là throughput đã đo dưới giới hạn latency/error chấp nhận được, không phải throughput tối đa trước khi hệ thống quá tải.

Ví dụ:

- Peak traffic: 4.000 request/giây.
- Tỷ lệ ban đầu: 2%.
- Throughput an toàn mỗi Pod Canary: 80 request/giây.

```text
QPS_canary = 4.000 × 0,02 = 80 request/giây
Pods_canary = ceil(80 / 80) = 1 Pod (lý thuyết)
```

Một Pod duy nhất là điểm lỗi đơn. Nếu yêu cầu chịu lỗi một Pod và phân tán trên nhiều zone, có thể cần ít nhất hai hoặc ba Pod tùy kiến trúc. Phải đo lại tải thực, vì một số request có chi phí CPU/DB khác nhau và traffic có thể dồn vào một instance do sticky session.

## 4. Chọn thời gian quan sát

Thời gian quan sát là khoảng thời gian thu thập dữ liệu sau khi đặt tỷ lệ traffic, trước khi quyết định tăng hoặc giảm phạm vi. Cần đủ dài để:

- Có số lượng request/mẫu đủ tin cậy.
- Bao phủ độ trễ phát sinh từ dependency và job bất đồng bộ.
- Quan sát được chu kỳ nghiệp vụ quan trọng.
- Phát hiện lỗi chậm như memory leak, retry storm, queue backlog hoặc cache miss.
- Tránh nhầm biến động tự nhiên theo giờ/ngày với tác động của phiên bản mới.

### 4.1. Không dùng một khoảng thời gian cho mọi loại tín hiệu

| Tín hiệu | Thời gian quan sát gợi ý | Lý do |
|---|---|---|
| Startup/readiness/restart | Ngay sau deploy và trong vài phút đầu | Phát hiện lỗi khởi động hoặc crash loop |
| HTTP 5xx/timeout | Sau khi có đủ request, thường vài phút với traffic lớn | Tỷ lệ lỗi cần mẫu đủ lớn |
| Latency p95/p99 | Cần đủ request và phân bố tải đại diện | Percentile thiếu ổn định khi mẫu ít |
| DB/queue/dependency | Theo độ trễ xử lý và chu kỳ retry | Lỗi có thể xuất hiện sau request ban đầu |
| Memory leak/saturation | Vài chục phút hoặc lâu hơn tùy workload | Cần thời gian để xu hướng bộc lộ |
| Conversion/thanh toán/đơn hàng | Theo số giao dịch và chu kỳ nghiệp vụ | Có thể ít mẫu hơn HTTP request |
| Batch/cron/nightly job | Bao phủ ít nhất một chu kỳ có ý nghĩa | Canary cần được kiểm chứng ở loại tải này |

Các khoảng thời gian trên chỉ mang tính định hướng. Nếu workload có chu kỳ hàng giờ hoặc hàng ngày, cửa sổ 5 phút không thể chứng minh các job đó hoạt động đúng.

### 4.2. Số mẫu quan trọng hơn đồng hồ đơn thuần

Một tỷ lệ lỗi quan sát được trên 10 request không có độ tin cậy như tỷ lệ lỗi trên 100.000 request. Với tỷ lệ traffic thấp, có thể phải chờ lâu hơn để đạt số mẫu tối thiểu.

Ước lượng số request Canary:

```text
N_canary = QPS_total × traffic_weight × observation_seconds
```

Ví dụ peak traffic là 500 request/giây, Canary weight 2%, cửa sổ 10 phút:

```text
N_canary = 500 × 0,02 × 600
         = 6.000 request
```

Nếu chỉ có 5 request/giây toàn hệ thống, cùng tỷ lệ 2% trong 10 phút chỉ tạo:

```text
N_canary = 5 × 0,02 × 600 = 60 request
```

60 request có thể quá ít để kết luận tỷ lệ lỗi thấp hoặc percentile latency đáng tin. Cần tăng thời gian, tăng tỷ lệ, dùng synthetic traffic có kiểm soát hoặc bổ sung kiểm thử riêng.

### 4.3. Xác định cỡ mẫu cho tỷ lệ lỗi

Nếu không quan sát thấy lỗi trong `n` request độc lập, quy tắc gần đúng “rule of three” cho biết cận trên 95% của tỷ lệ lỗi xấp xỉ:

```text
Upper 95% bound ≈ 3 / n
```

Ví dụ không có lỗi trong 300 request vẫn chỉ cho cận trên gần 1%; không chứng minh tỷ lệ lỗi bằng 0. Để cận trên gần 0,1%, cần khoảng 3.000 request không lỗi theo giả định độc lập. Traffic thực tế có thể tương quan theo user, session, tenant hoặc thời gian, nên phép tính này chỉ là trực giác thống kê, không thay thế thiết kế kiểm định.

Khi đánh giá một thay đổi nhỏ về error rate, cần so sánh Canary với Stable trong cùng thời gian và điều kiện tải. Tránh kết luận từ số lượng mẫu quá nhỏ hoặc từ hai nhóm có traffic mix khác nhau.

### 4.4. Cửa sổ quan sát phải bao phủ tải đại diện

Nếu rollout diễn ra lúc 2 giờ sáng, traffic ít và chủ yếu là tác vụ đọc, không thể suy ra phiên bản mới an toàn khi peak traffic ban ngày có nhiều giao dịch ghi. Cân nhắc:

- Thời gian cao điểm và thấp điểm.
- Loại request đọc/ghi, tenant/khu vực, thiết bị và client version.
- Retry, timeout và queue processing.
- Tác vụ định kỳ hoặc batch.
- Các sự kiện nghiệp vụ có tần suất thấp nhưng hậu quả lớn.

Với thay đổi có rủi ro cao, có thể giữ Canary qua một chu kỳ cao điểm hoặc một batch job đại diện trước khi mở rộng.

## 5. Thiết kế điều kiện tăng phạm vi (promotion gates)

Một **promotion gate** là tập điều kiện phải đạt trước khi tăng tỷ lệ traffic hoặc mở rộng cohort. Gate cần rõ ràng, đo được, có người chịu trách nhiệm và định nghĩa hành động khi dữ liệu không đủ.

### 5.1. Gate về sức khỏe triển khai

Điều kiện cơ bản:

- Pod Canary Ready và Available theo thời gian yêu cầu.
- Không có restart bất thường, OOM hoặc CrashLoop.
- Service/Gateway/Ingress đã route đúng tới backend Canary.
- Smoke test qua đường đi thật thành công.
- Không có lỗi cấu hình, secret, permission hoặc dependency nghiêm trọng.

### 5.2. Gate về SLO và metric kỹ thuật

| Metric | Ví dụ điều kiện promotion | Điều kiện dừng |
|---|---|---|
| Error rate | Canary không xấu hơn Stable quá ngưỡng cho phép | 5xx/timeout vượt ngưỡng tuyệt đối hoặc chênh lệch lớn |
| Latency p95/p99 | Không vi phạm SLO và không có regression đáng kể | p95/p99 vượt ngưỡng trong cửa sổ đủ mẫu |
| Saturation | CPU/memory/connection pool còn headroom | OOM, throttling hoặc pool gần cạn |
| Restart | Không tăng bất thường so với Stable | Crash loop hoặc restart liên tục |
| Dependency | Error/timeout downstream trong giới hạn | Retry storm, circuit breaker mở liên tục |
| Queue | Backlog/consumer lag ổn định | Backlog tăng liên tục hoặc message bị poison |

Không nên chỉ dùng một metric tổng hợp. Ví dụ HTTP 200 vẫn có thể chứa kết quả tính tiền sai; latency bình thường vẫn có thể đi cùng dữ liệu bị ghi trùng.

### 5.3. Gate về nghiệp vụ

Đặt các invariant cụ thể theo dịch vụ:

- Tỷ lệ thanh toán thành công không giảm ngoài biên cho phép.
- Không phát sinh đơn hàng trùng hoặc mất đơn.
- Giá trị tính tiền/chiết khấu đúng theo quy tắc.
- Tỷ lệ hoàn tất giao dịch không suy giảm đáng kể.
- Không xuất hiện vi phạm quyền truy cập hoặc lộ dữ liệu.

Đối với chỉ số hiếm nhưng nghiêm trọng như sai số tiền, không dùng tỷ lệ phần trăm trung bình để bỏ qua một trường hợp đã xác nhận. Một lỗi nghiêm trọng có thể là điều kiện dừng ngay.

### 5.4. Gate về dữ liệu và tương thích

Trước khi tăng tỷ lệ, xác nhận:

- v1/v2 cùng đọc và ghi schema hiện tại an toàn.
- Message/event mới vẫn được consumer cũ xử lý hoặc đã có versioned contract.
- Không có migration phá hủy dữ liệu trong cửa sổ rollback.
- Cache serialization, idempotency key và session tương thích.
- Có thể chuyển traffic về Stable mà không làm hỏng dữ liệu.

Canary giới hạn traffic tới phiên bản mới, nhưng không tự cô lập tác động lên DB hoặc queue dùng chung. Nếu phát hiện side effect không tương thích, phải dừng ngay và đánh giá dữ liệu đã bị ảnh hưởng.

## 6. Ba kết quả của một cửa sổ quan sát

Không phải cửa sổ nào cũng dẫn tới tăng traffic hoặc rollback. Cần phân biệt ba trạng thái:

```text
PASS
  Tất cả gate đạt, đủ mẫu và tải đại diện.
  -> Có thể tăng tỷ lệ theo bước đã định.

INCONCLUSIVE
  Không đủ mẫu, metric thiếu, traffic không đại diện,
  hoặc tín hiệu chưa ổn định.
  -> Giữ tỷ lệ, kéo dài cửa sổ hoặc bổ sung test.

FAIL
  Vi phạm gate, lỗi nghiệp vụ nghiêm trọng,
  hoặc có dấu hiệu tác động dữ liệu.
  -> Dừng promotion, giảm Canary về 0 / rollback,
     điều tra và xác minh phục hồi.
```

**INCONCLUSIVE không phải PASS.** Nếu traffic quá thấp, dashboard không phân biệt version hoặc telemetry bị mất, không tăng tỷ lệ chỉ vì chưa thấy lỗi.

## 7. Lập lịch tăng tỷ lệ theo rủi ro

Một lịch mẫu:

| Bước | Canary weight | Mục đích | Điều kiện đi tiếp |
|---|---:|---|---|
| 0 | 0% | Deploy và smoke test backend mới | Pod Ready, dependency và config đúng |
| 1 | 1% | Tiếp xúc traffic thật ở phạm vi nhỏ | Đủ mẫu, không vi phạm gate nghiêm trọng |
| 2 | 5% | Xác nhận dưới tải lớn hơn | Error/latency/business metric trong ngưỡng |
| 3 | 10% | Mở rộng thêm nhóm request | Không có regression và Stable vẫn đủ capacity |
| 4 | 25% | Kiểm tra hành vi ở tải đáng kể | Đủ chu kỳ nghiệp vụ đại diện |
| 5 | 50% | Xác minh khi hai phiên bản cùng chịu tải lớn | Không có bất thường về saturation hoặc dependency |
| 6 | 100% | Hoàn tất chuyển traffic | Final validation và theo dõi sau phát hành |

Đây chỉ là ví dụ. Không nhất thiết phải dùng đủ mọi mức; có thể bỏ một số bước nếu rủi ro thấp và metric đủ nhanh, hoặc thêm các mức nhỏ nếu thay đổi nhạy cảm.

### 7.1. Tăng theo tải, không chỉ theo phần trăm

Khi traffic thay đổi theo giờ, cùng một weight có thể tạo QPS rất khác nhau. 5% của 100 QPS chỉ là 5 QPS, nhưng 5% của 20.000 QPS là 1.000 QPS.

Vì vậy, có thể đặt cả hai giới hạn:

- Weight tối đa theo router.
- QPS/concurrency tối đa mà Canary được phép nhận.

Nếu cần, dùng rate limit hoặc capacity autoscaling để tránh một bước promotion bất ngờ đưa Canary vượt khả năng chịu tải.

### 7.2. Không tăng nếu Stable không đủ capacity rollback

Trước mỗi lần promotion, kiểm tra Stable có thể nhận lại phần traffic tăng thêm nếu Canary phải dừng. Ở mức 50/50, rollback về Stable có nghĩa Stable phải chịu 100% tải. Nếu Stable chỉ đủ phục vụ 60%, phương án rollback sẽ làm hệ thống quá tải.

Cần giữ capacity Stable, autoscale policy và downstream headroom phù hợp trong suốt cửa sổ Canary.

## 8. Khi nào tăng, giữ, dừng hoặc rollback?

| Quyết định | Điều kiện | Hành động |
|---|---|---|
| **Tăng tỷ lệ** | Tất cả gate PASS, đủ mẫu, traffic đại diện, Stable đủ capacity | Tăng một bước đã định và bắt đầu cửa sổ mới |
| **Giữ nguyên** | Chưa đủ mẫu, một metric dao động, chưa qua chu kỳ nghiệp vụ | Giữ weight, kéo dài quan sát, bổ sung synthetic test |
| **Dừng promotion** | Có regression cần điều tra nhưng chưa cần chuyển traffic ngay | Pause rollout, thu thập log/trace/metric |
| **Rollback traffic** | Canary vi phạm ngưỡng, Stable vẫn khỏe và dữ liệu tương thích | Đưa weight về 0, xác minh request mới về Stable |
| **Incident response** | Lỗi dữ liệu, bảo mật hoặc side effect lan sang tài nguyên chung | Dừng thay đổi, khoanh vùng, xử lý dữ liệu/dependency và điều phối sự cố |

Từ “rollback” cần nói rõ rollback ở lớp nào:

- **Traffic rollback:** đưa request mới khỏi Canary về Stable.
- **Application rollback:** đưa workload Canary về image trước.
- **Feature rollback:** tắt feature flag.
- **Data recovery:** sửa/restore/compensate dữ liệu đã bị tác động.

Đổi weight về 0 không xóa request đã xử lý, không thu hồi message đã phát và không tự khôi phục dữ liệu. Với lỗi ghi dữ liệu, cần runbook riêng.

## 9. Ví dụ cấu hình Canary trên Kubernetes

### 9.1. Gateway API với trọng số 95/5

Giả sử đã có Gateway controller hỗ trợ Gateway API, Gateway `shop-gateway` và hai Service `checkout-stable`/`checkout-canary`. Mỗi Service chọn Pod tương ứng đã Ready.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: shop-gateway
  hostnames:
    - checkout.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

Trọng số là tương đối; 95/5 biểu thị phân phối dự kiến. Gateway controller có thể phân phối khác ở mẫu nhỏ, có sticky session hoặc kết nối dài. Cần kiểm tra trạng thái route và đo request thực tế theo backend.

Có thể theo dõi cấu hình và endpoint:

```bash
kubectl get httproute checkout-route -o yaml
kubectl get endpointslices -l kubernetes.io/service-name=checkout-canary
```

Sau khi gate PASS, cập nhật trọng số theo bước. Khi gate FAIL, chuyển Canary về 0 và xác minh route đã có hiệu lực.

### 9.2. ingress-nginx Canary annotation

Với ingress-nginx, một Ingress riêng có thể khai báo backend Canary và weight:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "5"
spec:
  ingressClassName: nginx
  rules:
    - host: checkout.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-canary
                port:
                  number: 80
```

Annotation này phụ thuộc ingress-nginx; không phải annotation chuẩn dùng cho mọi Ingress controller. Nếu dùng Gateway API, service mesh hoặc cloud load balancer, cấu hình traffic split sẽ khác.

### 9.3. Dùng Argo Rollouts để đặt các bước và phân tích

Argo Rollouts là controller progressive delivery có thể khai báo các bước setWeight, pause và AnalysisTemplate. Ví dụ rút gọn:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
spec:
  replicas: 10
  strategy:
    canary:
      canaryService: checkout-canary
      stableService: checkout-stable
      steps:
        - setWeight: 1
        - pause:
            duration: 5m
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 10
        - pause:
            duration: 10m
        - setWeight: 25
        - pause:
            duration: 15m
```

Đây là ví dụ về các bước và thời gian pause, chưa phải cấu hình production hoàn chỉnh. Cần bổ sung traffic routing phù hợp, AnalysisTemplate/metric provider, ngưỡng success/failure, health checks và quy tắc abort. Pause theo thời gian chỉ chờ; nó không chứng minh metric đạt nếu không có analysis được cấu hình.

## 10. Chọn cửa sổ quan sát theo loại dịch vụ

| Loại workload | Cách chọn cửa sổ | Metric cần ưu tiên |
|---|---|---|
| API có lưu lượng lớn, stateless | Đủ request và ít nhất một số khoảng peak đại diện | 5xx, timeout, p95/p99, CPU/memory |
| API giao dịch/checkout | Đủ số giao dịch thực và chu kỳ xử lý hoàn tất | Payment success, order integrity, duplicate, error rate |
| Worker bất đồng bộ | Đủ thời gian để queue nhận và xử lý backlog đại diện | Consumer lag, retry, DLQ, processing latency |
| Batch/nightly job | Bao phủ một chu kỳ chạy hoặc chạy replay có kiểm soát | Job success, duration, data reconciliation |
| Dịch vụ traffic thấp | Tăng thời gian hoặc dùng synthetic traffic | Số mẫu, error theo loại request, contract/business test |
| Dịch vụ có memory leak | Quan sát đủ lâu để xu hướng sử dụng bộ nhớ thể hiện | Memory trend, restart, GC, saturation |
| Dịch vụ theo mùa/peak | Quan sát hoặc kiểm thử ở tải đại diện | Throughput, queue, downstream, latency |

Không bắt buộc chờ toàn bộ một ngày nếu có thể tạo tải thử đại diện trong staging hoặc synthetic traffic an toàn. Nhưng không dùng synthetic traffic để thay thế những tác động chỉ xuất hiện ở dữ liệu thật, quyền truy cập thật hoặc side effect thật.

## 11. Ví dụ ra quyết định với số liệu

Giả sử API checkout có Stable và Canary. Baseline trong cùng khung thời gian:

- Stable: 100.000 request trong 10 phút.
- Error rate Stable: 0,20%.
- p95 Stable: 180 ms.
- SLO p95: 250 ms.
- Canary weight ban đầu: 5%.

Sau 10 phút:

- Canary có 5.000 request.
- Error rate Canary: 0,24%.
- p95 Canary: 190 ms.
- Không có lỗi nghiệp vụ nghiêm trọng.
- CPU/memory còn headroom, DB connection ổn định.

Có thể cân nhắc promotion nếu ngưỡng đã định trước cho phép chênh lệch error rate và latency này, số mẫu đủ, traffic mix tương đương và các gate khác PASS. Không nên kết luận chỉ dựa trên việc p95 thấp hơn SLO; cần so sánh regression với Stable.

Một cửa sổ khác:

- Canary có 800 request.
- Không thấy 5xx.
- Chỉ số nghiệp vụ chưa có giao dịch hoàn tất.
- Dashboard thiếu metric theo tenant.

Kết quả là **INCONCLUSIVE**, không phải PASS. Giữ tỷ lệ hoặc bổ sung test, chờ đủ giao dịch và sửa telemetry.

Một trường hợp nghiêm trọng:

- Canary chỉ nhận 1% request.
- Phát hiện một giao dịch tính sai số tiền do bug dữ liệu.

Dừng promotion ngay và kích hoạt incident response. Không chờ đủ 5.000 request vì một lỗi sai tiền đã xác nhận có thể là điều kiện dừng tuyệt đối.

### Ví dụ phân biệt signal và decision

| Tín hiệu | Diễn giải | Quyết định |
|---|---|---|
| Error rate tăng nhẹ nhưng mẫu ít | Chưa đủ dữ liệu | Giữ tỷ lệ và thu thêm mẫu |
| p95 tăng nhưng traffic mix khác nhau | So sánh chưa công bằng | Phân tầng theo endpoint/tenant |
| Không có 5xx nhưng payment success giảm | Lỗi nghiệp vụ | Dừng promotion, điều tra |
| Pod Ready nhưng CPU throttling cao | Sức khỏe runtime không ổn định | Giữ/dừng, tăng capacity hoặc sửa resource |
| Canary ổn định nhưng Stable không đủ sức gánh toàn tải | Rollback chưa an toàn | Không tăng tiếp cho tới khi có phương án capacity |

## 12. Bài thực hành: thiết kế kế hoạch Canary cho checkout-api

**Bối cảnh:** `checkout-api` xử lý 1.500 request/giây ở giờ cao điểm. Stable đang chạy 15 Pod. Load test cho thấy mỗi Pod xử lý an toàn 120 request/giây. v2 thay đổi logic khuyến mãi và một truy vấn database. Đội muốn bắt đầu Canary trong giờ thấp điểm, sau đó mở rộng trước peak tiếp theo.

### Nhiệm vụ

1. Đề xuất tỷ lệ khởi đầu (1%, 2% hoặc 5%) và giải thích theo mức độ rủi ro, tải và khả năng cô lập.
2. Tính QPS dự kiến của Canary ở mỗi tỷ lệ.
3. Tính số Pod Canary tối thiểu theo 120 QPS/Pod; đề xuất số replica thực tế có xét zone và lỗi một Pod.
4. Xác định Stable có đủ capacity nhận lại 100% traffic khi rollback không.
5. Chọn metric kỹ thuật và nghiệp vụ; đặt ngưỡng promotion/abort.
6. Tính số request Canary trong cửa sổ 5, 10 và 20 phút ở từng tỷ lệ.
7. Chọn cửa sổ đủ mẫu và bao phủ thời gian hoàn tất giao dịch khuyến mãi.
8. Xác định trường hợp INCONCLUSIVE và cách xử lý khi metric thiếu.
9. Thiết kế lịch tăng tỷ lệ và tiêu chí chuyển 100%.
10. Diễn tập traffic rollback, feature rollback và kiểm tra dữ liệu đã ghi.

### Bảng tính gợi ý

Với tổng tải 1.500 QPS:

| Canary weight | QPS dự kiến | Pod tối thiểu theo 120 QPS/Pod |
|---:|---:|---:|
| 1% | 15 | 1 |
| 2% | 30 | 1 |
| 5% | 75 | 1 |
| 10% | 150 | 2 |
| 25% | 375 | 4 |
| 50% | 750 | 7 |

Đây là số Pod lý thuyết làm tròn lên, chưa có dự phòng. Nếu cần chịu lỗi một Pod, có thể phải tăng ít nhất một replica; nếu phân tán qua zone, capacity và topology spread còn ảnh hưởng số Pod.

Stable 15 Pod × 120 QPS/Pod = 1.800 QPS theo throughput an toàn giả định, tức có khoảng 20% headroom ở tải 1.500 QPS. Tuy nhiên cần xác minh bằng load test và tính thêm DB/downstream. Nếu stable thực tế không chịu được peak, phải tăng capacity trước khi mở rộng Canary.

### Số mẫu dự kiến

Ở 1.500 QPS và giả định traffic ổn định:

| Weight | 5 phút | 10 phút | 20 phút |
|---:|---:|---:|---:|
| 1% | 4.500 | 9.000 | 18.000 |
| 2% | 9.000 | 18.000 | 36.000 |
| 5% | 22.500 | 45.000 | 90.000 |

Các phép tính này là số request kỳ vọng, không bảo đảm số mẫu độc lập hoặc đại diện. Nếu traffic thực thấp hơn giờ cao điểm, session affinity hoặc request bị retry, cần dùng số liệu đo thực tế.

### Mẫu quyết định sau mỗi cửa sổ

| Cửa sổ | Weight | Mẫu thực tế | Error rate | p95/p99 | Business metric | Kết luận |
|---|---:|---:|---:|---:|---|---|
| 1 | 1% | | | | | PASS / INCONCLUSIVE / FAIL |
| 2 | 2% | | | | | PASS / INCONCLUSIVE / FAIL |
| 3 | 5% | | | | | PASS / INCONCLUSIVE / FAIL |
| 4 | 10% | | | | | PASS / INCONCLUSIVE / FAIL |
| 5 | 25% | | | | | PASS / INCONCLUSIVE / FAIL |
| 6 | 50% | | | | | PASS / INCONCLUSIVE / FAIL |
| 7 | 100% | | | | | PASS / INCONCLUSIVE / FAIL |

### Câu hỏi tự kiểm tra

1. **Vì sao tỷ lệ 1% có thể quá lớn với dịch vụ traffic rất cao?**  
   *Vì 1% của peak QPS lớn vẫn có thể tạo tải đáng kể cho Canary và dependency.*

2. **Vì sao 10 phút không luôn là thời gian quan sát đủ?**  
   *Vì có thể thiếu mẫu, chưa bao phủ chu kỳ nghiệp vụ hoặc lỗi chậm như memory leak/queue backlog.*

3. **Không có lỗi trong 100 request có chứng minh an toàn không?**  
   *Không. Mẫu nhỏ có cận trên tỷ lệ lỗi còn cao; cần đánh giá độ tin cậy và tính đại diện.*

4. **Khi metric chưa đủ dữ liệu thì nên tăng tỷ lệ hay giữ nguyên?**  
   *Giữ nguyên hoặc bổ sung kiểm thử. INCONCLUSIVE không phải PASS.*

5. **Canary 5% có bảo đảm chỉ 5% người dùng bị ảnh hưởng?**  
   *Không nếu weight phân chia request; user có thể chạm cả hai phiên bản, và side effect dữ liệu chung có thể lan rộng.*

6. **Khi nào phải dừng ngay dù chưa hết cửa sổ quan sát?**  
   *Khi phát hiện lỗi nghiêm trọng về dữ liệu, bảo mật, giao dịch hoặc điều kiện abort đã định trước.*

## 13. Checklist promotion gate

**Trước khi mở Canary**

- [ ] Đã chọn request-based hay cohort-based routing.
- [ ] Đã tính QPS và số Pod Canary theo throughput an toàn.
- [ ] Stable đủ capacity để nhận lại 100% traffic.
- [ ] Health check, smoke test và dependency đều đạt.
- [ ] Metric phân biệt Stable/Canary và có baseline cùng khung thời gian.
- [ ] API/schema/event tương thích; rollback dữ liệu đã được xem xét.
- [ ] Đã định nghĩa tỷ lệ, cửa sổ quan sát, số mẫu và owner quyết định.

**Trước mỗi lần tăng tỷ lệ**

- [ ] Pod Canary Ready/Available và không restart bất thường.
- [ ] Đủ số request/giao dịch và tải đại diện.
- [ ] Error rate, latency, saturation trong ngưỡng.
- [ ] Metric nghiệp vụ không vi phạm invariant.
- [ ] Queue, database và downstream ổn định.
- [ ] Stable vẫn có thể gánh traffic khi rollback.
- [ ] Kết quả cửa sổ là PASS, không phải INCONCLUSIVE.

**Khi dừng hoặc rollback**

- [ ] Dừng promotion và lưu log/trace/metric.
- [ ] Đưa traffic về Stable nếu dữ liệu cho phép.
- [ ] Kiểm tra request mới đã rời Canary.
- [ ] Đánh giá side effect, event và dữ liệu đã ghi.
- [ ] Tắt feature flag nếu lỗi chỉ nằm ở hành vi được flag kiểm soát.
- [ ] Chỉ rollback image khi phiên bản cũ tương thích.
- [ ] Theo dõi metric và đối soát nghiệp vụ sau phục hồi.

**Kết luận:** tỷ lệ Canary ban đầu phải đủ nhỏ để giới hạn rủi ro nhưng đủ lớn để tạo mẫu có ý nghĩa; thời gian quan sát phải bao phủ cả số mẫu lẫn chu kỳ nghiệp vụ; điều kiện tăng phạm vi phải kết hợp health, SLO, capacity, dữ liệu và chỉ số nghiệp vụ. Khi dữ liệu chưa đủ, giữ tỷ lệ và tiếp tục kiểm tra. Khi có lỗi nghiêm trọng, dừng promotion ngay. Chỉ mở rộng tới 100% khi các gate đạt và Stable vẫn có phương án rollback an toàn.

