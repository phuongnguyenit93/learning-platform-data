# Đánh giá chi phí và hiệu năng khi chọn kích thước workload hoặc nút

Chọn kích thước workload và node là một quyết định cân bằng giữa chi phí, hiệu năng và khả năng chịu lỗi. Workload quá nhỏ có thể thiếu CPU, memory hoặc I/O khi tải tăng. Workload quá lớn làm scheduler khó xếp Pod, giảm mật độ sử dụng node và khiến tổ chức trả tiền cho tài nguyên không được dùng. Node quá nhỏ làm tăng số lượng máy và phần tài nguyên dành cho hệ thống; node quá lớn có thể tạo điểm tập trung, tăng phạm vi ảnh hưởng khi node lỗi và gây lãng phí nếu workload không tận dụng được cấu hình đó.

Vì vậy, sizing không chỉ là chọn CPU và RAM theo mức trung bình. Cần hiểu đặc tính tải, mục tiêu độ trễ, mức tăng trưởng, giới hạn tài nguyên, cách scheduler đóng gói Pod và mô hình giá của hạ tầng. Một cấu hình tốt giúp workload đáp ứng SLO với chi phí hợp lý trong cả điều kiện bình thường lẫn cao điểm.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học tìm hiểu scheduling, quản lý tài nguyên, autoscaling và vòng đời workload trên cluster Kubernetes. Bài này kết nối các khái niệm đó để đánh giá chi phí và hiệu năng khi chọn kích thước cho Pod, Deployment và node pool.

## 1. Hai cấp độ sizing: workload và node

Sizing diễn ra ở hai cấp độ có liên quan:

- **Workload sizing:** xác định số replica, CPU/memory requests và limits, ephemeral storage, tài nguyên mở rộng, probe và mức song song mà ứng dụng cần.
- **Node sizing:** chọn loại máy hoặc cấu hình node phù hợp với tổng workload, gồm số CPU, memory, loại CPU, network, storage, GPU và các giới hạn nền tảng.

Workload sizing trả lời câu hỏi một replica cần bao nhiêu tài nguyên và hệ thống cần bao nhiêu replica ở từng mức tải. Node sizing trả lời câu hỏi cần loại node nào và bao nhiêu node để chạy workload đó cùng các thành phần hệ thống.

Hai quyết định này tạo thành vòng lặp:

1. Đo tải và xác định nhu cầu của ứng dụng.
2. Đặt requests/limits và số replica phù hợp.
3. Chọn node pool có allocatable và đặc tính phần cứng phù hợp.
4. Quan sát scheduling, mức sử dụng và SLO.
5. Điều chỉnh workload hoặc node để cải thiện chi phí và hiệu năng.

Không nên sizing workload độc lập với node. Một request hợp lý trên node lớn có thể gây phân mảnh trên node nhỏ. Ngược lại, node có nhiều CPU nhưng memory thấp có thể không phù hợp với workload memory-intensive.

## 2. Xác định mục tiêu trước khi chọn kích thước

Trước khi thay đổi tài nguyên, cần xác định workload phải đạt điều gì. Các mục tiêu thường gặp:

| Mục tiêu | Chỉ số cần theo dõi | Ý nghĩa |
|---|---|---|
| Đáp ứng người dùng | p50, p95, p99 latency, error rate | Đánh giá trải nghiệm và độ ổn định |
| Xử lý đủ tải | Requests/second, jobs/minute, throughput | Đo năng lực xử lý thực tế |
| Giữ ổn định | Restart, OOMKilled, throttling, eviction | Phát hiện thiếu tài nguyên hoặc giới hạn quá chặt |
| Dùng tài nguyên hiệu quả | CPU/memory usage so với requests và allocatable | Nhận diện cấp phát dư hoặc thiếu |
| Kiểm soát chi phí | Cost per hour, cost per request/job, cost per replica | So sánh hiệu quả giữa các phương án |
| Chịu được sự cố | SLO khi mất node/zone, thời gian phục hồi | Đánh giá headroom và dự phòng |

SLO phải được xác định trước khi tối ưu chi phí. Nếu giảm chi phí làm p99 latency vượt ngưỡng hoặc tăng error rate, đó không phải là một cấu hình tốt dù mức sử dụng CPU trung bình đẹp hơn.

Một mục tiêu thực tế có thể là: phục vụ 2.000 request/giây, p95 dưới 150 ms, error rate dưới 0,1%, duy trì dịch vụ khi mất một node và tối ưu chi phí theo mỗi triệu request. Những con số này chỉ là ví dụ; mỗi hệ thống cần đặt mục tiêu theo nghiệp vụ.

## 3. Đo đặc tính tải của workload

Không phải ứng dụng nào cũng tăng tài nguyên theo cùng một cách. Trước khi sizing, cần xác định ứng dụng bị giới hạn bởi loại tài nguyên nào.

### CPU-bound

Workload CPU-bound cần nhiều thời gian xử lý của CPU. Ví dụ: mã hóa, nén, xử lý ảnh, tính toán dữ liệu hoặc thực thi thuật toán. Khi CPU thiếu, throughput có thể giảm và latency tăng. CPU throttling cũng có thể làm p95/p99 xấu đi.

### Memory-bound

Workload memory-bound giữ working set lớn, cache lớn hoặc xử lý dữ liệu trong RAM. Ví dụ: bộ nhớ đệm, phân tích dữ liệu, JVM có heap lớn hoặc cơ sở dữ liệu. Thiếu memory có thể dẫn đến garbage collection nhiều, paging ở cấp hệ thống, OOMKilled hoặc eviction.

### I/O-bound

Workload I/O-bound chờ đọc/ghi storage hoặc giao tiếp mạng. Tăng CPU có thể không cải thiện nhiều nếu thời gian chủ yếu nằm ở I/O. Cần xem latency storage, IOPS, throughput, network RTT và mức nghẽn ở dịch vụ phụ thuộc.

### Workload hỗn hợp và bursty

Nhiều ứng dụng có tải thay đổi theo giờ, batch window hoặc sự kiện. Mức trung bình có thể che khuất các đỉnh ngắn. Cần đo phân vị, thời gian kéo dài của burst và tốc độ tăng tải để xác định headroom và cách scale.

Các câu hỏi nên trả lời:

- Mức CPU và memory ở tải bình thường, giờ cao điểm và đỉnh bất thường là bao nhiêu?
- Tải tăng theo số request, kích thước dữ liệu hay số kết nối đồng thời?
- Một replica xử lý được bao nhiêu request/giây trước khi latency vượt SLO?
- Ứng dụng có thể scale ngang không, hay có trạng thái dùng chung giới hạn số replica?
- Thời gian khởi động replica mới là bao lâu?
- Ứng dụng có giữ cache hoặc session cục bộ khiến scale-in làm mất hiệu quả không?
- Khi node mất, workload cần bao lâu để được lập lịch và sẵn sàng ở node khác?

## 4. Chọn requests và limits dựa trên dữ liệu

Requests và limits ảnh hưởng trực tiếp đến scheduler và runtime. Khi sizing:

- CPU request nên phản ánh nhu cầu CPU hợp lý để lập lịch và chia sẻ tài nguyên khi tranh chấp.
- Memory request nên phản ánh mức working set cần thiết để giảm rủi ro node pressure và eviction.
- CPU limit đặt trần CPU và có thể gây throttling khi container dùng hết quota.
- Memory limit đặt ngưỡng; vượt ngưỡng có thể dẫn đến OOM kill.

Ví dụ một container API:

~~~yaml
resources:
  requests:
    cpu: 500m
    memory: 768Mi
  limits:
    cpu: "2"
    memory: 1536Mi
~~~

Scheduler tính 500m CPU và 768Mi memory khi đánh giá khả năng đặt Pod. Khi chạy, container có thể sử dụng CPU cao hơn request nếu node còn tài nguyên, tối đa theo limit. Memory cũng có thể tăng cao hơn request nhưng nếu chạm limit, container có thể bị OOMKilled.

Không nên đặt request bằng mức CPU trung bình đơn thuần. Nếu request thấp hơn đáng kể so với nhu cầu trong giờ cao điểm, scheduler có thể xếp quá nhiều Pod lên node và tạo tranh chấp. Nếu request quá cao, node bị coi là hết khả năng cấp phát dù tài nguyên thực tế còn nhàn rỗi.

### Đặt headroom cho biến động

Headroom là phần năng lực dự phòng để hấp thụ tải tăng, dao động và sự cố. Có thể thiết kế headroom bằng cách:

- Đặt request đủ cao để workload có năng lực cơ bản trong điều kiện tranh chấp.
- Đặt limit theo mức đỉnh hợp lệ và rủi ro chấp nhận được.
- Duy trì node/replica dự phòng theo yêu cầu SLO.
- Scale trước khi tải vượt năng lực hiện có nếu có lịch hoặc tín hiệu dự báo.

Headroom không đồng nghĩa với việc để toàn cluster nhàn rỗi ở mức lớn. Cần đo độ biến động và thời gian cần để tạo thêm replica/node. Workload tăng tải rất nhanh có thể cần dự phòng nhiều hơn workload tăng tải từ từ.

### Đừng bỏ qua init container và Pod overhead

Tài nguyên hiệu lực của Pod còn phụ thuộc init container, native sidecar và Pod overhead nếu RuntimeClass khai báo. Một init container cần nhiều memory trong thời gian khởi tạo có thể làm tăng yêu cầu scheduling của Pod. Khi tính tổng năng lực, hãy sử dụng cấu hình Pod thực tế thay vì chỉ cộng requests của container ứng dụng chính.

## 5. Chi phí của việc cấp phát dư hoặc thiếu

### Cấp phát dư (overprovisioning)

Nếu requests cao hơn nhu cầu thực tế trong phần lớn thời gian:

- Scheduler có thể từ chối đặt thêm Pod dù node còn CPU/memory thực tế.
- Cluster cần nhiều node hơn để đáp ứng tổng requests.
- Tỷ lệ allocatable được sử dụng thấp, làm tăng chi phí trên mỗi đơn vị công việc.
- HPA dùng utilization theo requests có thể nhìn thấy tỷ lệ thấp hơn dù ứng dụng đang xử lý tải đáng kể.

Ví dụ, một container có request 2 CPU nhưng thường chỉ dùng 300m. Scheduler vẫn tính 2 CPU cho Pod. Nếu có 20 replica, tổng requests là 40 CPU dù mức sử dụng thường xuyên chỉ khoảng 6 CPU. Khoảng chênh lệch này có thể khiến đội vận hành phải duy trì nhiều node hơn.

### Cấp phát thiếu (underprovisioning)

Nếu requests thấp hơn nhu cầu:

- Scheduler có thể xếp quá nhiều workload lên cùng node.
- CPU contention làm tăng latency và giảm throughput.
- Memory pressure có thể gây eviction.
- Pod chạm memory limit có thể bị OOMKilled.
- Workload cần nhiều thời gian hơn để xử lý hoặc phục hồi.

Nếu limits quá thấp, CPU throttling và OOM kill có thể làm hiệu năng giảm dù node còn tài nguyên. Nếu limits quá cao hoặc không đặt, container có thể chiếm nhiều tài nguyên hơn dự kiến và ảnh hưởng workload khác khi node bị tranh chấp.

### Chi phí không chỉ là giá node

Khi so sánh cấu hình, cần tính cả:

- Chi phí node/VM hoặc năng lực compute được cấp.
- Storage, network egress, load balancer và dịch vụ phụ trợ.
- Phần tài nguyên dành cho hệ thống, DaemonSet và agent quan sát.
- Dự phòng để chịu lỗi node hoặc zone.
- Chi phí vận hành khi có quá nhiều node nhỏ hoặc quá ít node lớn.
- Chi phí do latency, retry, timeout và lỗi nghiệp vụ.

Một phương án rẻ hơn theo giá mỗi node có thể đắt hơn theo tổng chi phí nếu cần nhiều node, tạo nhiều overhead hoặc làm tăng số request thất bại.

## 6. Chọn kích thước node: nhỏ, vừa hay lớn?

Không có một loại node tối ưu cho mọi workload. Cần so sánh mật độ đóng gói, overhead, độ linh hoạt và phạm vi ảnh hưởng khi node lỗi.

| Đặc điểm | Node nhỏ | Node vừa | Node lớn |
|---|---|---|---|
| Mật độ Pod trên mỗi node | Thấp hơn | Trung bình | Cao hơn |
| Overhead hệ thống theo tổng cluster | Có thể tăng do nhiều node | Cân bằng | Có thể giảm số node cần quản lý |
| Phân bổ workload | Linh hoạt theo nhóm nhỏ | Cân bằng giữa mật độ và phân tán | Dễ gom workload lớn |
| Phân mảnh tài nguyên | Có thể khó đặt Pod lớn | Tùy tỷ lệ CPU/RAM | Có thể giảm một số dạng phân mảnh |
| Phạm vi ảnh hưởng khi node lỗi | Thường ít Pod hơn bị ảnh hưởng | Trung bình | Có thể nhiều Pod bị ảnh hưởng hơn |
| Scale node pool | Tăng/giảm theo bước nhỏ | Bước trung bình | Thay đổi năng lực theo bước lớn |
| Workload phù hợp | Dịch vụ nhỏ, workload cần cô lập theo nhóm | API và worker phổ thông | Memory/CPU lớn, batch hoặc workload cần tài nguyên tập trung |

### Node nhỏ

Node nhỏ có thể giúp scale node pool theo bước nhỏ và giới hạn số workload bị ảnh hưởng khi một node lỗi. Tuy nhiên, nhiều node làm tăng phần tài nguyên dành cho kubelet, hệ điều hành, DaemonSet, agent mạng và giám sát. Các thành phần này có chi phí cố định theo node, nên cluster có quá nhiều node nhỏ có thể sử dụng allocatable kém hiệu quả.

Node nhỏ cũng dễ gặp tình trạng một Pod có request lớn hơn phần tài nguyên còn lại trên từng node, dù tổng tài nguyên toàn cluster vẫn đủ. Đây là phân mảnh tài nguyên.

### Node lớn

Node lớn giảm số lượng node cần quản lý và có thể đóng gói workload lớn tốt hơn. Nó phù hợp với ứng dụng cần nhiều memory hoặc CPU trên cùng một node. Nhưng node lớn có thể tạo phạm vi ảnh hưởng lớn khi bị lỗi, nâng cấp hoặc drain. Nếu workload không thể tận dụng tài nguyên tập trung, phần capacity dư vẫn bị trả phí.

Một node lớn cũng không tự động cải thiện hiệu năng. Nếu ứng dụng bị giới hạn bởi storage hoặc dịch vụ phụ thuộc, tăng CPU/RAM có thể không làm throughput tăng tương ứng.

### Node vừa

Node vừa thường là điểm bắt đầu hợp lý để thử nghiệm vì cân bằng giữa overhead, mật độ và phạm vi ảnh hưởng. Tuy nhiên, lựa chọn cuối cùng phải dựa trên profile workload và khả năng cung cấp của hạ tầng.

## 7. Bin packing và phân mảnh tài nguyên

Kubernetes scheduler đặt Pod dựa trên requests và các ràng buộc placement. Cluster Autoscaler có thể thêm node khi Pod Pending có thể được schedule trên node mới phù hợp. Cách chọn kích thước node ảnh hưởng đến khả năng đóng gói (bin packing).

Ví dụ, một node có 8 CPU allocatable và 32Gi memory. Giả sử workload A cần 3 CPU/4Gi, workload B cần 2 CPU/12Gi và workload C cần 2 CPU/12Gi. Tổng requests là 7 CPU/28Gi, về số học có thể vừa một node. Nhưng nếu Pod có affinity, anti-affinity, topology hoặc volume constraints không tương thích, scheduler vẫn có thể không đặt được tất cả trên cùng node.

Phân mảnh xảy ra khi tài nguyên còn trống nhưng không đủ theo hình dạng yêu cầu của Pod. Ví dụ, nhiều node còn 1 CPU trống nhưng một Pod cần 2 CPU; tổng CPU trống của cluster có thể lớn hơn 2 nhưng không node nào riêng lẻ đáp ứng.

Các cách giảm phân mảnh:

- Chọn node có tỷ lệ CPU/RAM phù hợp với workload.
- Tránh requests quá cao so với nhu cầu.
- Giảm các hard constraints không thực sự bắt buộc.
- Dùng node pool chuyên biệt cho workload có profile khác biệt.
- Dùng autoscaler với nhóm node đủ kích thước để nhận Pod lớn.
- Xem xét topology spread và anti-affinity cùng với khả năng đóng gói.

Không nên tối ưu bin packing đến mức không còn headroom. Một node sử dụng gần 100% requests có thể hiệu quả về chi phí trên giấy nhưng khó tiếp nhận burst, rollout hoặc Pod thay thế khi node khác lỗi.

## 8. Scale up và scale out

Có hai hướng mở rộng chính:

- **Scale up (vertical):** tăng CPU/memory của Pod hoặc chọn node lớn hơn.
- **Scale out (horizontal):** tăng số replica hoặc số node.

| Tiêu chí | Scale up | Scale out |
|---|---|---|
| Cách tăng năng lực | Tăng tài nguyên cho một đơn vị chạy | Tăng số đơn vị chạy song song |
| Phù hợp | Workload khó chia nhỏ, cần memory lớn, xử lý đơn luồng | Dịch vụ stateless, worker song song, tải phân tán |
| Giới hạn | Kích thước node/Pod tối đa, chi phí tăng theo cấp | Khả năng chia tải, trạng thái dùng chung, giới hạn kết nối |
| Ảnh hưởng khi cập nhật | Có thể cần tạo lại Pod hoặc thay node | Có thể thêm replica dần nếu ứng dụng hỗ trợ |
| Khả năng chịu lỗi | Một đơn vị lớn có thể tạo điểm tập trung | Nhiều replica có thể phân tán lỗi tốt hơn |

Scale out thường hiệu quả với workload stateless có thể chia request. Tuy nhiên, thêm replica không giúp nếu tất cả replica cùng chờ một cơ sở dữ liệu bị nghẽn hoặc bị giới hạn connection pool. Scale up có thể phù hợp khi một tiến trình cần nhiều memory hoặc không thể chia công việc, nhưng vẫn cần kiểm tra giới hạn tối đa của loại node và khả năng phục hồi.

### HPA và Cluster Autoscaler phối hợp

HPA điều chỉnh số Pod theo metrics. Cluster Autoscaler điều chỉnh số node khi Pod không thể schedule do thiếu tài nguyên và có node group phù hợp để mở rộng.

Một chuỗi scale out có thể diễn ra:

1. Request rate tăng làm CPU utilization hoặc metric ứng dụng tăng.
2. HPA tăng số replica.
3. Scheduler tìm node có đủ allocatable và đáp ứng placement.
4. Nếu không có node phù hợp, Pod Pending.
5. Cluster Autoscaler có thể tăng node pool phù hợp.
6. Pod được schedule, khởi chạy và vượt readiness.

Chuỗi này có độ trễ. Nếu workload tăng tải nhanh hơn thời gian tạo node và khởi động Pod, cần giữ headroom hoặc scale theo lịch/dự báo. Autoscaling không thay thế năng lực dự phòng.

### VPA và thay đổi kích thước Pod

Vertical Pod Autoscaler có thể đưa ra khuyến nghị hoặc cập nhật requests/limits dựa trên dữ liệu sử dụng. Một số chế độ cần tạo lại Pod để áp dụng kích thước mới. VPA cần phối hợp với HPA; nếu cả hai cùng điều chỉnh dựa trên CPU/memory, cần thiết kế metric và phạm vi điều khiển để tránh xung đột.

## 9. Tính chi phí trên đơn vị công việc

Chi phí tuyệt đối của node không đủ để so sánh hai phương án. Nên đo chi phí theo lượng công việc hoàn thành.

Một số chỉ số:

\[
\text{Cost per request} =
\frac{\text{Tổng chi phí trong kỳ}}{\text{Số request thành công trong kỳ}}
\]

\[
\text{Cost per job} =
\frac{\text{Tổng chi phí compute và phụ trợ}}{\text{Số job hoàn thành}}
\]

\[
\text{Resource utilization} =
\frac{\text{Mức sử dụng thực tế}}{\text{Năng lực allocatable}}
\]

Ví dụ minh họa:

| Phương án | Chi phí mỗi giờ | Request thành công mỗi giờ | Chi phí mỗi 1 triệu request |
|---|---:|---:|---:|
| A: nhiều node nhỏ | 12 đơn vị | 1.000.000 | 12 đơn vị |
| B: ít node lớn | 10 đơn vị | 800.000 | 12,5 đơn vị |
| C: node vừa, autoscale | 9 đơn vị | 1.000.000 | 9 đơn vị |

Trong ví dụ, phương án C có chi phí trên mỗi request thấp hơn, với điều kiện các phương án đều đáp ứng SLO và có khả năng chịu lỗi tương đương. Nếu phương án C có p99 latency cao hoặc không chịu được mất node, so sánh chi phí chưa đầy đủ.

Khi tính cost per request, nên tính request thành công thay vì tổng request nhận vào. Nếu hệ thống trả lỗi hoặc timeout nhiều, chi phí trên mỗi request hoàn thành sẽ tăng. Với batch, nên tính job hoàn thành đúng hạn hoặc đơn vị dữ liệu xử lý.

### Phân bổ chi phí node cho workload

Trong cluster dùng chung, có thể phân bổ chi phí node theo requests, mức sử dụng thực tế hoặc mô hình kết hợp:

- **Theo requests:** dễ dự báo và gắn trách nhiệm với capacity được giữ chỗ, nhưng có thể không phản ánh tài nguyên thực dùng.
- **Theo usage:** phản ánh mức tiêu thụ thực tế, nhưng có thể khuyến khích khai báo requests thấp và tạo rủi ro tranh chấp.
- **Kết hợp:** phân bổ phần chi phí capacity theo requests và phần biến đổi theo usage, đồng thời tính chi phí hệ thống/overhead riêng.

Đây là mô hình chargeback/showback nội bộ, không nhất thiết bằng hóa đơn thực tế của nhà cung cấp. Cần thống nhất cách tính để các nhóm so sánh công bằng.

## 10. Dự phòng, khả năng chịu lỗi và chi phí

Cluster không nên được sizing chỉ cho trạng thái mọi node đều khỏe. Cần xác định kịch bản lỗi:

- Mất một node trong node pool.
- Mất một zone nếu cluster chạy đa zone.
- Drain node để nâng cấp.
- Một replica bị restart hoặc rollout.
- Tải tăng đột ngột trong lúc autoscaler đang tạo node.

Headroom cần đủ để scheduler đặt Pod thay thế hoặc replica mới theo mục tiêu SLO. Nếu cluster chỉ vừa đủ requests khi tất cả node khỏe, mất một node có thể khiến Pod Pending cho đến khi node mới được cấp.

Có thể dùng PodDisruptionBudget để giới hạn số Pod khả dụng bị gián đoạn đồng thời trong các thao tác voluntary disruption. PDB không bảo vệ khỏi mọi sự cố đột ngột, không tạo thêm capacity và không đảm bảo node replacement luôn schedule được.

Khi tính chi phí dự phòng, cần cân nhắc giá của capacity nhàn rỗi với chi phí downtime hoặc suy giảm dịch vụ. Với dịch vụ quan trọng, phần dự phòng là một phần của thiết kế SLO.

## 11. Quy trình right-sizing có thể lặp lại

Một quy trình thực tế để chọn kích thước workload và node:

1. **Định nghĩa SLO và tải mục tiêu.** Xác định throughput, p95/p99 latency, error rate, thời gian phục hồi và kịch bản lỗi cần chịu được.
2. **Đo profile workload.** Thu thập CPU, memory working set, I/O, network, request rate và thời gian khởi động ở tải đại diện.
3. **Tìm điểm bão hòa.** Tăng tải có kiểm soát để xác định khi nào latency, error rate hoặc throughput bắt đầu xấu đi.
4. **Đề xuất requests/limits.** Chọn request đủ cho hiệu năng cơ bản và limit phù hợp với rủi ro CPU throttling/OOM.
5. **Tính tổng replica.** Nhân requests với replica mục tiêu, cộng overhead và xem xét init container, sidecar.
6. **Chọn node pool.** So sánh tỷ lệ CPU/RAM, allocatable, network, storage, GPU, giá và số node cần thiết.
7. **Kiểm tra scheduling.** Mô phỏng hoặc triển khai thử để xem bin packing, phân mảnh, affinity, topology và volume constraints.
8. **Thử autoscaling và lỗi.** Kiểm tra tốc độ scale, khả năng chịu mất node/zone, rollout và drain.
9. **So sánh cost per successful work.** Chỉ so sánh phương án cùng đáp ứng SLO và điều kiện chịu lỗi.
10. **Triển khai theo giai đoạn.** Thay đổi một nhóm workload hoặc node pool trước, theo dõi và rollback nếu các chỉ số xấu đi.
11. **Đánh giá lại định kỳ.** Tải, phiên bản ứng dụng và giá hạ tầng thay đổi; sizing cần được cập nhật theo dữ liệu mới.

## 12. Chẩn đoán dấu hiệu sizing chưa phù hợp

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Pod Pending với Insufficient cpu/memory | Requests quá lớn so với allocatable còn lại hoặc node pool không phù hợp | Events, requests, allocatable, node pool và phân mảnh |
| CPU throttling tăng, p99 latency xấu | CPU limit thấp hoặc CPU contention | cgroup throttling metrics, CPU request/limit, node contention |
| OOMKilled lặp lại | Memory limit thấp, leak hoặc working set tăng | Container status, memory usage, heap/profile và log |
| Node usage thấp nhưng không schedule được Pod | Requests đã chiếm capacity hoặc hard constraints phân mảnh node | Requested resources, node labels, taints, affinity và volume |
| HPA tăng replica nhưng Pod Pending | Node pool không đủ capacity hoặc autoscaler không có node phù hợp | HPA events, FailedScheduling, autoscaler events và node group |
| Nhiều node có utilization thấp | Requests quá cao, phân bố lệch hoặc node pool quá nhỏ | Usage/request ratio, Pod placement, bin packing và overhead |
| Chi phí tăng nhưng throughput không tăng | Thêm tài nguyên không giải quyết bottleneck | Storage/network/dependency latency, profiling và cost per successful request |
| Rollout bị chậm khi scale | Thiếu headroom, requests lớn hoặc placement quá chặt | maxSurge, PDB, scheduling events, node capacity và startup time |

Các lệnh hữu ích:

~~~bash
kubectl top nodes
kubectl top pods -A
kubectl describe node <node-name>
kubectl describe pod <pod-name>
kubectl get hpa -A
kubectl describe hpa <hpa-name>
kubectl get events --sort-by=.metadata.creationTimestamp
~~~

kubectl top cho biết mức sử dụng mà Metrics Server cung cấp. Để đánh giá đầy đủ, cần ghép với requests, limits, throttling metrics, memory working set, node pressure và SLO. Không thể kết luận node thừa capacity chỉ từ một lần đọc CPU usage thấp.

## 13. Những nhầm lẫn thường gặp

**“Node có nhiều CPU hơn thì ứng dụng luôn nhanh hơn.”** Hiệu năng còn phụ thuộc memory, storage, network, lock contention và dịch vụ phụ thuộc. Tăng CPU không giải quyết mọi bottleneck.

**“CPU usage thấp nghĩa là có thể giảm requests ngay.”** Cần xem phân vị, burst, mức tranh chấp và yêu cầu khi mất node. Mức trung bình thấp có thể che giấu đỉnh ngắn nhưng quan trọng.

**“Requests càng thấp thì cluster càng tiết kiệm.”** Requests thấp có thể tăng mật độ Pod nhưng cũng làm scheduler overpack node và tăng contention, eviction hoặc latency.

**“Node lớn luôn rẻ hơn nhiều node nhỏ.”** Node lớn có thể giảm overhead nhưng tạo phạm vi ảnh hưởng lớn và lãng phí nếu không tận dụng được. Cần so sánh tổng chi phí trên công việc hoàn thành.

**“Autoscaler có thể thay thế headroom.”** Autoscaler có độ trễ và phụ thuộc node group. Tải tăng nhanh hoặc node provisioning chậm vẫn cần capacity dự phòng.

**“Tối ưu utilization đến gần 100% là tốt nhất.”** Cluster cần capacity cho burst, rollout, drain và mất node. Utilization tối đa liên tục có thể làm giảm độ tin cậy và hiệu năng.

## 14. Tự kiểm tra

1. Một API có CPU usage trung bình 300m nhưng p99 latency tăng mạnh trong giờ cao điểm. Bạn cần thu thập thêm dữ liệu nào trước khi thay request hoặc limit?
2. Hai phương án node có cùng tổng CPU nhưng một phương án dùng nhiều node nhỏ, phương án kia dùng ít node lớn. Những yếu tố nào cần so sánh ngoài giá node?
3. Vì sao tổng CPU còn trống của cluster không đảm bảo một Pod cần 4 CPU có thể được schedule?
4. Một workload có request 2 CPU nhưng thường dùng 400m. Điều này ảnh hưởng thế nào đến bin packing, HPA utilization và cost allocation?
5. Khi nào scale up phù hợp hơn scale out? Nêu một ví dụ workload.
6. Vì sao autoscaling không thay thế hoàn toàn headroom khi tải tăng nhanh?
7. Hãy đề xuất cách so sánh hai cấu hình bằng cost per successful request mà vẫn bảo đảm SLO và khả năng chịu lỗi.

Khi đánh giá sizing theo tải, requests, limits, allocatable, bin packing, autoscaling và chi phí trên đơn vị công việc, người học có thể chọn cấu hình workload và node phù hợp với mục tiêu hiệu năng. Quyết định tốt không chỉ giảm tài nguyên dư mà còn duy trì headroom, khả năng phục hồi và chất lượng dịch vụ trong điều kiện thực tế.
