# Cân đối tài nguyên dự phòng, chi phí và thời gian hoàn thành triển khai

> **Chương:** Tiêu chí lựa chọn  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Phạm vi:** lựa chọn Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên, chi phí và thời gian; thực hành tính capacity, chuyển lưu lượng, kiểm tra sức khỏe, quan sát và rollback trên Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Ước lượng tài nguyên cần có khi triển khai đồng thời phiên bản cũ và mới.
2. Phân biệt capacity phục vụ tải bình thường với **capacity dự phòng cho rollout**, đồng thời nhận diện CPU, memory, quota và giới hạn node.
3. Ước tính chi phí tăng thêm theo thời gian giữ tài nguyên chồng lấp.
4. Phân tích các thành phần làm kéo dài thời gian hoàn thành triển khai, bao gồm khởi tạo, health check, quan sát và quyết định chuyển traffic.
5. So sánh Recreate, Rolling Update, Blue-Green và Canary theo ràng buộc tài nguyên, ngân sách, thời hạn và mức chấp nhận downtime.
6. Lập phương án rollout có headroom, ngưỡng dừng và đường rollback đã được kiểm chứng.

## 2. Ba đại lượng cần cân đối

Một chiến lược triển khai thường được chọn dưới ba giới hạn: **tài nguyên dự phòng**, **chi phí**, và **thời gian hoàn thành**. Ba đại lượng liên hệ với nhau nhưng không thể thay thế cho nhau.

### 2.1. Tài nguyên dự phòng (headroom)

Capacity phục vụ tải bình thường là lượng CPU, memory, network và các giới hạn phụ thuộc mà hệ thống cần để đáp ứng tải dự kiến. Khi rollout, hệ thống có thể phải chạy thêm Pod, VM hoặc một môi trường thứ hai. Phần capacity phải dành thêm cho thời gian chồng lấp đó chính là **rollout headroom**.

Headroom không chỉ là số CPU còn trống. Cần xét:

- CPU và memory requests/limits của từng Pod hoặc VM.
- Số replica cần có để chịu peak traffic và mất một instance.
- Node allocatable, quota của namespace, quota cloud, giới hạn IP và storage.
- Tài nguyên dùng chung như database connection, cache, queue, NAT, load balancer và bandwidth.
- Dung lượng warm-up: cache, JVM, model, kết nối và dữ liệu được nạp khi instance mới khởi động.
- Khả năng scale node: thời gian cấp máy, tải image, gắn volume và khởi động workload.

Một cluster có CPU trung bình thấp vẫn có thể không đủ headroom nếu memory bị phân mảnh, node không đủ kích thước, quota đã chạm trần hoặc Pod mới không thể đặt vào node phù hợp.

### 2.2. Chi phí

Chi phí rollout có ít nhất bốn nhóm:

1. **Compute:** CPU, memory, VM, Pod/node capacity, GPU nếu có.
2. **Hạ tầng phụ trợ:** load balancer, network egress, storage, database, cache, queue và telemetry.
3. **Vận hành:** pipeline, hệ thống progressive delivery, người trực theo dõi và thời gian điều tra.
4. **Tác động gián đoạn:** request thất bại, đơn hàng mất, SLA/SLO bị vi phạm, công việc phải làm lại và ảnh hưởng khách hàng.

Vì vậy, phương án ít Pod nhất chưa chắc là phương án rẻ nhất. Nếu Recreate làm dịch vụ ngừng trong 8 phút vào giờ cao điểm, chi phí kinh doanh kỳ vọng có thể lớn hơn khoản compute tiết kiệm được.

### 2.3. Thời gian hoàn thành triển khai

Cần định nghĩa rõ “hoàn thành” là thời điểm nào. Một pipeline báo xanh sau khi controller tạo đủ Pod chưa chắc đã hoàn thành phát hành. Một mốc hoàn tất đáng tin cậy thường bao gồm:

- Artifact và cấu hình đã được chuẩn bị.
- Instance mới khởi động và đạt readiness.
- Traffic đã chuyển theo kế hoạch.
- Các chỉ số kỹ thuật và nghiệp vụ đạt ngưỡng trong cửa sổ quan sát.
- Quyết định mở rộng hoặc dừng đã được đưa ra.
- Tài nguyên cũ được giữ hoặc thu hồi theo chính sách rollback.

Thời gian này có thể dài hơn thời gian thực hiện lệnh deploy vì còn phụ thuộc warm-up, thời gian lấy đủ mẫu telemetry, thời gian chờ phê duyệt hoặc thời gian giữ phiên bản cũ.

## 3. Mô hình ước lượng capacity và chi phí

### 3.1. Tính capacity cơ sở

Giả sử một dịch vụ chạy `N` replica. Mỗi replica khai báo CPU request `c` và memory request `m`. Capacity cơ sở theo request là:

```text
CPU_base    = N × c
Memory_base = N × m
```

Đây là mức request được scheduler dùng để đặt Pod, không phải dự báo chính xác CPU/memory thực dùng. Khi tính headroom cần xét cả request, limit, peak usage và các workload dùng chung.

Ví dụ: dịch vụ có 10 Pod, mỗi Pod request 500m CPU và 512 MiB memory:

- CPU request cơ sở: 10 × 0,5 = 5 vCPU.
- Memory request cơ sở: 10 × 512 = 5.120 MiB, xấp xỉ 5 GiB.

Đây là capacity của riêng workload theo request. Cluster còn cần tài nguyên cho system Pod, DaemonSet, workload khác và khoảng trống để scheduler xử lý thay đổi.

### 3.2. Tính peak resource trong lúc rollout

Một mô hình ước lượng đơn giản:

```text
Peak rollout capacity
  = capacity của các instance đang cần giữ
  + capacity của instance mới chạy chồng lấp
  + overhead của hệ thống triển khai
```

Với Rolling Update, số Pod có thể tăng theo `maxSurge`. Nếu có `N` replica mong muốn và `S` Pod surge tối đa:

```text
Pod_peak ≈ N + S
```

Với `N = 10` và `maxSurge = 2`, rollout có thể cần tối đa 12 Pod. Nếu mọi Pod có cùng request như ví dụ trước, peak request ước tính là 6 vCPU và 6 GiB, cao hơn mức cơ sở khoảng 20%.

Với Blue-Green, nếu giữ nguyên cả 10 Pod Blue và tạo 10 Pod Green:

```text
Pod_peak ≈ N_blue + N_green = 2N
```

Peak request của ví dụ có thể gần 10 vCPU và 10 GiB cho hai nhóm ứng dụng, chưa tính overhead. Đây là ước lượng khi cả hai môi trường có quy mô bằng nhau; Green có thể được dựng nhỏ hơn nếu đủ sức chạy smoke test và được scale trước cutover. Tuy nhiên, phải scale lên đủ capacity trước khi nhận tải thật.

Với Canary, không thể suy ra số Pod Canary bằng cách lấy tỷ lệ traffic nhân số replica một cách máy móc. Nếu Canary nhận 5% request, số Pod cần thiết phụ thuộc peak QPS, độ nặng request, throughput an toàn của từng Pod và headroom cần thiết. Một nhóm Canary chỉ có một Pod có thể quá tải nếu traffic tập trung hoặc một số request rất tốn CPU.

### 3.3. Tính capacity Canary theo tải

Một cách tiếp cận thực tế:

```text
QPS_canary = QPS_peak × traffic_weight

Pods_canary =
  ceil(QPS_canary / safe_QPS_per_pod)
```

Trong đó `safe_QPS_per_pod` là throughput mỗi Pod đã được đo bằng load test ở mức latency và error rate chấp nhận được, không phải throughput tối đa trước khi sập.

Ví dụ minh họa:

- Peak traffic dự kiến: 2.000 request/giây.
- Canary weight: 5%.
- Throughput an toàn đo được: 100 request/giây mỗi Pod.

Khi đó Canary cần khoảng `ceil(2.000 × 5% / 100) = 1` Pod theo phép tính cơ sở. Trong sản xuất, có thể cần nhiều hơn một Pod để dự phòng lỗi instance, phân tán zone, chống đột biến tải và tránh biến một Pod thành điểm lỗi đơn. Cũng cần tính request không phân bố đều, kết nối dài và session affinity.

### 3.4. Ước tính chi phí chồng lấp

Nếu một nhóm tài nguyên bổ sung có chi phí trung bình `C_hour` mỗi giờ và được giữ thêm `T` giờ:

```text
Incremental compute cost ≈ C_hour × T
```

Đối với Blue-Green, nếu môi trường Green có cùng quy mô với Blue và được giữ trong 2 giờ sau cutover, chi phí compute của nhóm Green sẽ tương đương khoảng 2 giờ chạy một môi trường đầy đủ (theo đơn giá giả định). Nếu giữ Blue 24 giờ để rollback, thời gian giữ đó cũng phải được đưa vào dự toán.

Mô hình tổng quát hơn:

```text
Total rollout cost =
  compute overlap
  + network / storage / load balancer
  + observability and delivery tooling
  + operational effort
  + expected cost of downtime or incident
```

Không cộng hai lần tài nguyên đã nằm trong hóa đơn cơ sở. Khi so sánh các chiến lược, hãy chỉ tính **chi phí tăng thêm so với trạng thái chạy bình thường**, đồng thời ghi riêng chi phí gián đoạn kỳ vọng.

## 4. Recreate: tiết kiệm headroom, trả giá bằng khoảng gián đoạn

**Cách hoạt động:** dừng các instance cũ trước, sau đó tạo instance mới. Với Kubernetes Deployment, cấu hình `strategy.type: Recreate` yêu cầu controller dừng nhóm cũ trước khi tạo nhóm mới.

**Nhu cầu tài nguyên:** thường không cần chạy đồng thời hai nhóm đầy đủ. Đây là lợi thế khi cluster gần hết capacity hoặc ngân sách không cho phép surge. Dù vậy, vẫn cần capacity để khởi chạy nhóm mới, system overhead và các workload phụ trợ. Nếu ứng dụng phải chạy migration hoặc job chuyển đổi, các tài nguyên đó vẫn phát sinh.

**Thời gian hoàn thành:** thời gian thao tác có thể ngắn vì không phải chờ hai nhóm cùng chạy và không cần nhiều vòng tăng traffic. Nhưng thời gian người dùng bị gián đoạn bao gồm dừng cũ, scheduling, tải image, startup, warm-up và readiness. Nếu image lớn hoặc node thiếu capacity, khoảng gián đoạn kéo dài.

**Chi phí:** compute chồng lấp thấp; chi phí gián đoạn có thể cao. Nếu phải triển khai lại bản cũ khi phiên bản mới lỗi, người vận hành lại phải chờ một vòng khởi động và kiểm tra.

**Phù hợp khi:**

- Ứng dụng nội bộ hoặc batch có cửa sổ bảo trì được chấp nhận.
- Có thể dừng hoàn toàn workload trước khi thay thế.
- Tài nguyên hạn chế và downtime đã được thống nhất.
- Hai phiên bản không thể cùng tồn tại do ràng buộc singleton hoặc trạng thái.

**Không phù hợp khi:** dịch vụ public cần liên tục nhận request, hệ thống xử lý giao dịch không có cơ chế queue/buffer hoặc SLA không cho phép khoảng ngừng.

Ví dụ cấu hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 4
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.com/report-worker:v2
```

Manifest chỉ minh họa chiến lược. Cần xác minh worker đã dừng nhận job, hoàn tất hoặc checkpoint công việc đang xử lý, và không có hai tiến trình cùng chiếm một tài nguyên độc quyền.

## 5. Rolling Update: mua thêm headroom để giữ năng lực phục vụ

**Cách hoạt động:** tạo Pod mới theo từng đợt, chờ Pod mới sẵn sàng rồi mới giảm Pod cũ. Kubernetes Deployment sử dụng `maxSurge` và `maxUnavailable` để điều khiển mức chồng lấp và mức thiếu replica cho phép.

- `maxSurge` cao hơn: có thể tạo nhiều Pod mới cùng lúc, rollout nhanh hơn nhưng cần thêm CPU/memory và chỗ đặt Pod.
- `maxUnavailable` cao hơn: cho phép giảm số Pod khả dụng trong lúc cập nhật, giảm nhu cầu surge nhưng làm giảm capacity phục vụ và tăng nguy cơ quá tải.
- `maxUnavailable: 0` giúp duy trì số Pod available theo yêu cầu của controller, nhưng cần đủ tài nguyên để tạo Pod mới và readiness phải phản ánh đúng khả năng phục vụ.

Ví dụ 10 replica, `maxSurge: 2` và `maxUnavailable: 1` có thể tạo tối đa 12 Pod và cho phép số Pod available giảm tối đa 1 so với số replica mong muốn trong điều kiện rollout tương ứng. Với request 500m CPU và 512 MiB mỗi Pod, peak do surge khoảng 6 vCPU và 6 GiB; khi một Pod không available, số capacity thực phục vụ có thể thấp hơn mục tiêu.

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 1
```

**Nhu cầu tài nguyên:** thường cao hơn Recreate nhưng thấp hơn Blue-Green đầy đủ. Headroom tăng theo surge. Cần cộng thêm tài nguyên warm-up, node autoscaling và các thành phần không nằm trong replica count.

**Thời gian hoàn thành:** thay Pod theo từng đợt. Thời gian phụ thuộc số batch, thời gian scheduling, image pull, startup, readiness và `minReadySeconds`. Tăng surge có thể giảm số vòng chờ, nhưng nếu cluster không có capacity, Pod mới Pending và rollout còn chậm hơn. Tăng `maxUnavailable` có thể giảm nhu cầu tài nguyên nhưng khiến hệ thống phục vụ với ít replica hơn.

**Chi phí:** compute tăng trong thời gian rollout; thường chỉ tăng một phần so với chạy hai môi trường. Nếu cluster phải scale node để đáp ứng surge, cần tính cả thời gian node khởi tạo và chi phí node trong thời gian tồn tại. Node mới có thể tiếp tục được giữ sau rollout nếu autoscaler chưa thu hẹp.

**Phù hợp khi:**

- Dịch vụ stateless hoặc có thiết kế hỗ trợ nhiều phiên bản cùng hoạt động.
- Có headroom vừa đủ cho một phần Pod mới.
- Cần rollout thường xuyên với downtime thấp.
- Có readiness, graceful shutdown và khả năng tương thích API/DB giữa các phiên bản.

**Rủi ro:** rollout có thể bị chặn vì thiếu tài nguyên; hoặc Pod mới Ready quá sớm, nhận traffic trước khi warm-up xong. Nếu phiên bản cũ và mới ghi dữ liệu không tương thích, giảm Pod cũ không đồng nghĩa dữ liệu đã an toàn.

## 6. Blue-Green: trả chi phí cho hai môi trường để rút ngắn cutover

**Cách hoạt động:** duy trì Blue đang phục vụ và triển khai Green song song. Kiểm tra Green, warm-up và xác nhận capacity, sau đó đổi route sang Green. Giữ Blue trong thời gian quan sát để có thể chuyển ngược nếu cần.

**Nhu cầu tài nguyên:** thường cao nhất trong bốn lựa chọn khi cả hai môi trường có quy mô đầy đủ. Nếu mỗi môi trường có 10 Pod, peak gần 20 Pod cho riêng ứng dụng. Các tài nguyên dùng chung như DB, queue và cache có thể không nhân đôi nhưng có thể phải tăng connection, throughput hoặc dung lượng do hai phiên bản cùng truy cập.

**Thời gian hoàn thành:** thời gian cutover có thể ngắn vì Green đã chạy và được kiểm tra trước. Nhưng tổng thời gian từ lúc bắt đầu triển khai tới lúc hoàn tất có thể dài do cần provision Green, tải image, warm-up, smoke test và cửa sổ quan sát. Nếu node mới phải cấp từ đầu, thời gian chuẩn bị môi trường có thể là thành phần lớn nhất.

**Chi phí:** cao trong khoảng thời gian hai môi trường cùng chạy. Chi phí tăng theo quy mô Green và thời gian giữ Blue sau cutover. Muốn tiết kiệm có thể dựng Green nhỏ để kiểm tra ban đầu rồi scale lên trước khi chuyển tải; không được cutover khi Green chưa đủ capacity cho peak traffic.

**Phù hợp khi:**

- Hệ thống quan trọng cần cutover rõ ràng và có đường quay lại nhanh ở tầng routing.
- Có đủ quota/capacity để giữ hai môi trường.
- Có thể kiểm tra Green độc lập trước khi nhận traffic thật.
- Database, cache, queue và contract tương thích với cả hai phiên bản trong thời gian chồng lấp.

**Rủi ro:** chuyển 100% traffic có thể làm toàn bộ người dùng gặp lỗi nếu smoke test không phản ánh tải thật. Giữ Blue không có nghĩa rollback chắc chắn thành công nếu Green đã thay đổi schema hoặc dữ liệu dùng chung.

## 7. Canary: tăng tài nguyên vừa đủ để thử dưới tải thật

**Cách hoạt động:** giữ nhóm Stable và nhóm Canary chạy đồng thời, sau đó định tuyến một phần traffic đến Canary. Tăng trọng số theo các bước khi metric đạt tiêu chí. Có thể triển khai Canary bằng Gateway, service mesh, ingress controller hoặc cloud load balancer hỗ trợ traffic splitting.

**Nhu cầu tài nguyên:** thường thấp hơn Blue-Green vì nhóm Canary ban đầu chỉ cần capacity cho một phần tải. Tuy nhiên, không được chọn số Pod chỉ theo phần trăm traffic mà bỏ qua throughput, tải không đồng đều, yêu cầu dự phòng và số zone. Stable vẫn phải đủ capacity cho phần lớn traffic và có thể cần gánh toàn bộ traffic khi rollback.

Ví dụ: nếu Canary nhận 5% request, phải xác định QPS ở peak và số request mỗi Pod có thể xử lý trong ngưỡng SLO. Sau khi route Canary về 0%, Stable phải chịu được 100% tải mà không vượt capacity.

**Thời gian hoàn thành:** triển khai nhóm Canary có thể nhanh, nhưng tổng thời gian phát hành thường kéo dài bởi các cửa sổ quan sát ở mỗi bước 5% → 25% → 50% → 100%. Nếu lưu lượng thấp, cần thời gian lâu hơn để có đủ mẫu. Nếu lỗi nghiêm trọng, quy trình dừng sớm có thể tiết kiệm thời gian và giảm phạm vi ảnh hưởng.

**Chi phí:** compute bổ sung ban đầu thấp hơn Blue-Green, nhưng có chi phí định tuyến, metric theo phiên bản, phân nhóm người dùng và vận hành progressive delivery. Canary được giữ nhiều giờ để thu đủ mẫu vẫn phát sinh chi phí theo thời gian.

**Phù hợp khi:**

- Lỗi chỉ bộc lộ dưới traffic thật hoặc theo nhóm người dùng.
- Có metric đáng tin và có thể phân biệt Stable/Canary.
- Có thể điều khiển traffic theo trọng số hoặc cohort.
- Có khả năng giảm Canary về 0 nhanh và Stable đủ sức gánh tải.

**Rủi ro:** một tỷ lệ traffic nhỏ không đồng nghĩa với tỷ lệ tác động nhỏ nếu phiên bản mới ghi dữ liệu sai vào tài nguyên dùng chung. Canary quá nhỏ có thể thiếu tính đại diện; Canary quá lớn làm mất lợi ích giới hạn phạm vi.

## 8. So sánh bốn chiến lược theo ba ràng buộc

| Chiến lược | Headroom/capacity chồng lấp | Chi phí compute tăng thêm | Thời gian cutover | Tổng thời gian rollout |
|---|---|---|---|---|
| **Recreate** | Thấp; dừng cũ rồi mới tạo mới | Thấp trong thời gian thay thế | Có khoảng gián đoạn để khởi động bản mới | Có thể ngắn về thao tác nhưng thời gian ngừng phục vụ dài |
| **Rolling Update** | Vừa; phụ thuộc `maxSurge` và `maxUnavailable` | Thấp đến vừa, cộng node autoscaling nếu cần | Từng phần theo readiness | Phụ thuộc số batch và thời gian chờ từng batch |
| **Blue-Green** | Cao; thường gần hai nhóm đầy đủ | Cao trong thời gian giữ cả hai môi trường | Có thể rất ngắn sau khi Green sẵn sàng | Provision và kiểm thử Green có thể làm tổng thời gian dài |
| **Canary** | Thấp đến vừa; theo capacity thực của nhóm Canary | Thấp lúc đầu, tăng theo tỷ trọng và thời gian quan sát | Từng bước theo trọng số | Có thể dài do các cửa sổ quan sát và cổng quyết định |

Bảng này mô tả xu hướng. Thực tế phụ thuộc kích thước phiên bản mới, cách đặt Pod, tải thực, kiến trúc routing, thời gian provision và thời gian giữ bản cũ.

### Không đồng nhất thời gian cutover với thời gian hoàn thành

Ví dụ Blue-Green có thể chuyển route trong vài giây khi Green đã sẵn sàng, nhưng cần 20 phút để cấp node, 8 phút warm-up, 5 phút smoke test và 30 phút quan sát. Tổng quy trình dài hơn thời điểm đổi route rất nhiều.

Canary có thể chỉ cần vài phút để cập nhật trọng số, nhưng nếu mỗi bước phải quan sát 15 phút và có bốn bước, cửa sổ quan sát đã chiếm khoảng một giờ. Thời gian đó là một phần chủ đích của kiểm soát rủi ro.

## 9. Ví dụ định lượng: dịch vụ 10 Pod

Giả sử `checkout-api` có 10 Pod, mỗi Pod request 500m CPU và 512 MiB memory. Capacity request cơ sở là 5 vCPU và khoảng 5 GiB. Đội vận hành cần triển khai `v2`, muốn giữ khả năng phục vụ và có 30 phút để hoàn tất cutover.

Các con số dưới đây là ví dụ để so sánh; chưa tính system Pod, DaemonSet, node overhead, database, cache, network và phần dự phòng cho sự cố node.

| Phương án | Pod peak giả định | CPU request ứng dụng | Memory request ứng dụng | Nhận xét |
|---|---:|---:|---:|---|
| Recreate | 10 sau khi dừng nhóm cũ | 5 vCPU | ~5 GiB | Không có nhóm chạy chồng lấp; chấp nhận khoảng ngừng trong lúc thay |
| Rolling, surge 2 | 12 | 6 vCPU | ~6 GiB | Cần thêm 20% capacity ứng dụng trong giai đoạn peak |
| Blue-Green đủ 10+10 | 20 | 10 vCPU | ~10 GiB | Cần gần gấp đôi capacity ứng dụng trong thời gian giữ cả hai nhóm |
| Canary 1 Pod | 11 | 5,5 vCPU | ~5,5 GiB | Chỉ hợp lệ nếu 1 Pod đáp ứng được QPS Canary và có dự phòng thích hợp |

Canary một Pod trong bảng là phép tính sơ bộ, không phải khuyến nghị production. Nếu cần ít nhất hai replica Canary để chịu lỗi instance hoặc trải trên nhiều zone, peak sẽ là 12 Pod và capacity gần Rolling surge 2. Tuy vậy, mục đích khác nhau: Rolling thay replica theo đợt, còn Canary duy trì backend riêng để kiểm soát traffic.

### Tính thời gian với cùng một thời hạn

Giả sử thời gian provision nhóm mới là 8 phút, startup/warm-up 5 phút và health/smoke test 3 phút:

- Recreate: dừng nhóm cũ, provision/startup/health mất ít nhất 16 phút; trong phần lớn khoảng này dịch vụ có thể gián đoạn. Rollback cần thêm thời gian.
- Rolling: nếu chia 5 batch, mỗi batch trung bình 3 phút để tạo, sẵn sàng và ổn định, tổng có thể khoảng 15 phút; các batch có thể nhanh/chậm khác nhau. Nếu node thiếu capacity, thời gian tăng.
- Blue-Green: provision 8 phút + warm-up 5 phút + test 3 phút = 16 phút trước cutover; cutover ngắn, sau đó vẫn cần quan sát. Nếu Green được provision sẵn, thời gian tới cutover giảm.
- Canary: có thể tạo backend trong 16 phút, sau đó quan sát 5%, 25%, 50%, 100%. Nếu ba cửa sổ quan sát đầu mỗi cửa sổ 5 phút, thời gian tới 100% tăng thêm 15 phút.

Ví dụ cho thấy: một chiến lược có thể hoàn tất cutover trong thời gian ngắn nhưng tổng phát hành vẫn vượt 30 phút. Cần làm rõ deadline áp dụng cho **đưa bản mới vào chạy**, **chuyển 100% traffic**, hay **hoàn tất cửa sổ quan sát và thu hồi tài nguyên cũ**.

## 10. Các yếu tố thường làm dự toán thiếu chính xác

### 10.1. CPU và memory request không phản ánh peak

Nếu request thấp hơn nhiều so với mức sử dụng peak, scheduler có thể đặt quá nhiều Pod lên một node. Khi rollout, các Pod mới cùng warm-up sẽ tranh CPU/memory. Đo p95/p99 usage và kiểm tra giới hạn container thay vì dựa trên trung bình ngày.

### 10.2. Autoscaler có độ trễ

Khi surge tạo Pod Pending, Cluster Autoscaler hoặc cơ chế cấp node cloud có thể cần thời gian để thêm máy. Tải image, attach volume, khởi động daemon và đăng ký node đều làm rollout chậm. Không nên coi capacity autoscale là tức thời.

### 10.3. Resource quota và giới hạn cloud

Namespace có thể hết quota Pod/CPU/memory; cloud account có thể chạm giới hạn instance, IP, load balancer hoặc disk. Có đủ tài nguyên vật lý trong cluster nhưng không đủ quota để tạo nhóm mới vẫn khiến rollout mắc kẹt.

### 10.4. Readiness và warm-up

Readiness quá lỏng làm Pod mới nhận traffic trước khi cache hoặc kết nối sẵn sàng, dẫn tới latency cao. Readiness quá chặt có thể khiến rollout chờ vô hạn khi dependency không ổn định. Cần đo thời gian startup thực tế và đặt timeout/threshold có căn cứ.

### 10.5. Tài nguyên dùng chung

Hai phiên bản cùng chạy có thể làm tăng số DB connection, queue consumer, cache miss, log volume và trace. Nếu mỗi Pod tạo 20 connection, tăng từ 10 lên 20 Pod có thể làm connection tăng gấp đôi. DB hoặc downstream service có thể trở thành nút thắt trước khi CPU của ứng dụng đạt giới hạn.

### 10.6. Giữ phiên bản cũ quá lâu

Giữ Blue hoặc Stable giúp rollback, nhưng kéo dài chi phí compute và có thể làm phiên bản cũ tiếp tục tương tác với dữ liệu mới. Đặt thời hạn giữ, tiêu chí kết thúc rollback window và quy trình thu hồi tài nguyên.

## 11. Cách chọn chiến lược theo ràng buộc

| Ràng buộc chính | Hướng lựa chọn ban đầu | Cần xác minh |
|---|---|---|
| Không có headroom, downtime được chấp nhận | **Recreate** | Thời gian ngừng phục vụ, xử lý job đang chạy, khởi động lại bản cũ |
| Headroom nhỏ nhưng có thể dành một phần surge | **Rolling Update** với surge thấp | Capacity tối thiểu, thời gian từng batch, readiness và tương thích phiên bản |
| Có ngân sách/capacity dư, cần cutover nhanh và điểm quay lại rõ | **Blue-Green** | Green đủ peak load, chi phí giữ Blue, schema tương thích |
| Cần kiểm tra tác động dưới traffic thật và có telemetry tốt | **Canary** | Canary đủ capacity/mẫu, Stable đủ sức gánh 100%, thời gian quan sát |
| Deadline rất gấp nhưng thiếu telemetry hoặc rollback chưa kiểm chứng | **Chưa nên tăng tốc rollout** | Hoàn thiện health check, metric, capacity và runbook trước |

Một số nguyên tắc ra quyết định:

- Bắt đầu bằng **ràng buộc cứng**: downtime tối đa, ngân sách, quota, deadline và mức tải.
- Tính capacity peak trong rollout, không chỉ capacity ở trạng thái ổn định.
- Ước tính thời gian tới mốc hoàn tất thật sự, bao gồm quan sát và rollback.
- Đưa chi phí gián đoạn kỳ vọng vào so sánh; đừng chỉ so giá CPU/Pod.
- Chọn chiến lược đơn giản nhất vẫn đáp ứng các ràng buộc và khả năng phục hồi đã đặt ra.
- Nếu không đủ capacity cho Blue-Green, có thể dùng Rolling hoặc Canary; nếu Canary backend phải có nhiều replica, chi phí thực tế có thể gần Rolling.
- Không giảm headroom tới mức một Pod hoặc một node lỗi là toàn bộ rollout mất khả năng phục vụ.

## 12. Bài thực hành: lập dự toán và kiểm chứng rollout

**Tình huống:** dịch vụ `checkout-api` đang chạy 10 Pod. Mỗi Pod request 500m CPU, 512 MiB memory. Peak traffic là 2.000 request/giây. Load test cho thấy một Pod xử lý an toàn 100 request/giây ở SLO hiện tại. Nhóm phát triển muốn phát hành `v2`; ngân sách cho phép tăng tối đa 25% compute ứng dụng trong giai đoạn rollout, deadline cutover là 30 phút và downtime cho phép tối đa 1 phút.

### Nhiệm vụ

1. Tính capacity request cơ sở của 10 Pod.
2. Với Rolling Update `maxSurge: 2`, tính peak Pod/CPU/memory và tỷ lệ tăng so với cơ sở.
3. Với Blue-Green hai nhóm 10 Pod, tính peak và so với giới hạn ngân sách 25%.
4. Với Canary 5%, tính QPS Canary và số Pod tối thiểu theo throughput an toàn 100 QPS/Pod. Đề xuất số replica thực tế có xét lỗi một Pod và phân bố zone.
5. Tính số Pod Stable tối thiểu cần để chịu toàn bộ peak traffic khi Canary bị đưa về 0. Đối chiếu với 10 Pod hiện tại.
6. Ước tính tổng thời gian của từng chiến lược từ provision đến cutover và cửa sổ quan sát. Chỉ rõ mốc nào nằm trong deadline 30 phút.
7. Chọn chiến lược đáp ứng ngân sách, downtime và deadline; ghi rõ các giả định và rủi ro còn lại.

### Gợi ý giải

- Capacity cơ sở: 5 vCPU và khoảng 5 GiB memory theo request.
- Rolling surge 2: 12 Pod, 6 vCPU, khoảng 6 GiB; tăng 20%, nằm trong ngân sách compute 25% nếu không có overhead bổ sung vượt phần còn lại.
- Blue-Green 10+10: 20 Pod, 10 vCPU, khoảng 10 GiB; tăng 100%, vượt giới hạn 25%.
- Canary 5%: 100 QPS, cần ít nhất 1 Pod theo throughput lý thuyết; để chịu lỗi một Pod cần tối thiểu 2 Pod, nếu yêu cầu phân tán nhiều zone có thể cần nhiều hơn.
- Stable cần chịu 2.000 QPS khi rollback. Với 100 QPS/Pod, cần ít nhất 20 Pod nếu throughput an toàn giữ nguyên. 10 Pod hiện tại chỉ có capacity lý thuyết 1.000 QPS theo giả định, do đó đội phải tăng Stable capacity, giảm tải hoặc chứng minh bằng load test rằng giả định QPS/Pod khác thực tế. Đây là một phát hiện quan trọng: **Canary nhỏ không giúp rollback nếu Stable không đủ sức gánh toàn bộ traffic.**
- Rolling 12 Pod chỉ tăng 20%, nhưng khi v2 lỗi, số Pod Stable có thể không đủ peak nếu không giữ/khôi phục capacity cũ phù hợp. Cần lập kế hoạch capacity trong thời gian rollback.

### Mẫu bảng ghi nhận

| Tiêu chí | Recreate | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Peak Pod/CPU/memory | | | | |
| Tỷ lệ tăng compute | | | | |
| Thời gian tới Ready | | | | |
| Thời gian tới cutover | | | | |
| Cửa sổ quan sát | | | | |
| Downtime dự kiến | | | | |
| Capacity khi rollback | | | | |
| Chi phí chồng lấp | | | | |
| Điều kiện dừng | | | | |

Khi hoàn thành, giải thích tại sao phương án có compute tăng thấp nhất chưa chắc có tổng chi phí thấp nhất, và tại sao thời gian cutover nhanh không đồng nghĩa toàn bộ quá trình phát hành nhanh.

## 13. Checklist trước khi chốt phương án

- [ ] Đã đo request và usage của CPU/memory ở peak, không chỉ trung bình.
- [ ] Đã tính surge hoặc số replica của nhóm Green/Canary.
- [ ] Đã kiểm tra node allocatable, quota, IP, storage và khả năng autoscale.
- [ ] Đã tính capacity cho DB connection, cache, queue và downstream.
- [ ] Đã xác minh Stable/Blue đủ sức nhận tải khi rollback.
- [ ] Đã định nghĩa deadline là thời điểm Ready, cutover 100% hay kết thúc quan sát.
- [ ] Đã đưa thời gian startup, warm-up, health check, smoke test và observation vào dự toán.
- [ ] Đã tính chi phí giữ tài nguyên cũ và chi phí downtime kỳ vọng.
- [ ] Đã đặt ngưỡng dừng rollout theo SLO và metric nghiệp vụ.
- [ ] Đã thử rollback với schema và dữ liệu tương thích.

**Kết luận:** lựa chọn chiến lược triển khai là bài toán cân bằng giữa capacity chồng lấp, chi phí tổng thể và thời gian đến trạng thái phát hành an toàn. Recreate tiết kiệm headroom nhưng thường chấp nhận gián đoạn; Rolling dùng surge vừa phải để thay dần; Blue-Green mua capacity để có cutover nhanh và giữ đường quay lại; Canary dùng nhóm nhỏ để kiểm tra dưới tải thật nhưng cần telemetry và capacity Stable đủ mạnh. Quyết định đúng phải dựa trên tải peak, quota thực tế, thời gian quan sát, chi phí giữ tài nguyên và khả năng rollback đã được kiểm chứng.

