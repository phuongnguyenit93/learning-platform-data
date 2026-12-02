# Điều chỉnh cấp phát dựa trên số liệu thay vì chỉ dựa trên ước lượng

## 1. Vì sao phải đo trước khi điều chỉnh tài nguyên?

Khai báo CPU, memory và ephemeral storage là một quyết định vận hành có ảnh hưởng trực tiếp đến scheduling, độ trễ, khả năng chịu tải và chi phí hạ tầng. Nếu request quá cao, scheduler có thể không tìm được node phù hợp dù mức sử dụng thực tế của workload thường thấp. Nếu request quá thấp, cluster có thể xếp quá nhiều Pod lên cùng node và tạo ra cạnh tranh khi tải tăng. Limit quá chặt có thể gây CPU throttling, OOM kill hoặc eviction; limit quá rộng có thể làm giảm khả năng bảo vệ tài nguyên chung.

Ước lượng ban đầu là cần thiết khi chưa có dữ liệu, nhưng cấu hình nên được hiệu chỉnh bằng quan sát thực tế. Một API có thể tiêu thụ rất ít CPU khi nhàn rỗi nhưng tăng mạnh khi xử lý request phức tạp. Một worker có thể dùng memory ổn định trong phần lớn thời gian nhưng tăng đột biến khi xử lý batch lớn. Một container có thể có CPU trung bình thấp nhưng thường xuyên bị throttling trong các khoảng ngắn.

Vì vậy, điều chỉnh tài nguyên là một chu trình lặp: xác định mục tiêu dịch vụ, đo tải đại diện, phân tích phân phối mức sử dụng và dấu hiệu giới hạn, đề xuất cấu hình, triển khai có kiểm soát rồi đo lại. Mục tiêu là tìm mức tài nguyên đáp ứng chất lượng dịch vụ và khả năng phục hồi, đồng thời sử dụng năng lực cluster hợp lý.

## 2. Bắt đầu từ yêu cầu dịch vụ và đặc điểm workload

Trước khi nhìn vào dashboard, cần xác định workload cần đáp ứng điều gì. Nếu không có mục tiêu, một con số CPU hay memory riêng lẻ khó cho biết cấu hình đang tốt hay xấu.

Một số câu hỏi cần trả lời:

1. Workload phục vụ request tương tác, xử lý hàng đợi, chạy batch hay thực hiện tác vụ định kỳ?
2. Thông lượng dự kiến là bao nhiêu request mỗi giây, message mỗi phút hoặc bản ghi mỗi batch?
3. Độ trễ mục tiêu là bao nhiêu? Có SLO hoặc ngưỡng lỗi nào cần giữ không?
4. Tải thay đổi theo giờ, ngày, mùa vụ hay sự kiện? Có đợt tăng tải ngắn và đột ngột không?
5. Khi tải tăng, ứng dụng mở rộng theo replica, tăng concurrency hay xử lý từng tác vụ lớn hơn?
6. Dữ liệu tạm, cache, log và file trung gian tăng theo thông lượng hay theo thời gian chạy?
7. Workload có thể giảm tốc hoặc xếp hàng khi thiếu tài nguyên không, hay phải phản hồi ngay?

Ví dụ, API nhận request tương tác thường quan tâm latency p95/p99 và tỷ lệ lỗi. Worker xử lý hàng đợi có thể ưu tiên throughput, thời gian chờ message và độ dài queue. Job batch cần hoàn thành trong một cửa sổ thời gian, đồng thời tránh sử dụng hết tài nguyên node của các dịch vụ khác. Cùng một mức CPU usage có thể có ý nghĩa rất khác trong các loại workload này.

## 3. Thu thập số liệu đúng cách

### 3.1. Các lớp quan sát cần có

Không nên chỉ dựa vào một lệnh `kubectl top` hoặc một ảnh chụp tại thời điểm truy vấn. Cần kết hợp trạng thái Kubernetes, metric runtime/node và chỉ số chất lượng ứng dụng.

| Nguồn dữ liệu | Thông tin chính | Câu hỏi có thể trả lời |
| --- | --- | --- |
| Kubernetes API | Requests, limits, replica, Pod phase, container status, restart count, events | Workload được khai báo ra sao? Có Pending, OOMKilled hoặc Evicted không? |
| Metrics Server / `kubectl top` | CPU và memory usage gần thời điểm hiện tại | Pod hoặc node đang dùng bao nhiêu tài nguyên ngay lúc này? |
| Prometheus hoặc nền tảng metrics tương đương | Chuỗi thời gian, phân vị, lịch sử, throttling, node pressure và metric tùy chỉnh | Mức sử dụng thay đổi thế nào theo tải và theo thời gian? |
| Log và Kubernetes Events | Lý do restart, OOM, eviction, lỗi probe, lỗi scheduling | Điều gì xảy ra vào thời điểm mức dùng thay đổi? |
| APM / tracing / metric nghiệp vụ | Latency, throughput, lỗi, queue depth, thời gian xử lý | Cấu hình tài nguyên ảnh hưởng thế nào tới chất lượng dịch vụ? |

Metrics Server hữu ích cho quan sát nhanh và cung cấp metric cơ bản cho một số cơ chế autoscaling. Nó không thay thế hệ thống lưu lịch sử dài hạn. Để đánh giá xu hướng và mức đỉnh, cần một hệ thống thu thập, lưu trữ và truy vấn chuỗi thời gian.

### 3.2. Đo trong khoảng thời gian đại diện

Một lần đo ngắn có thể bỏ lỡ đợt tải cao, batch ban đêm hoặc chu kỳ bảo trì. Cửa sổ quan sát nên bao phủ ít nhất một chu kỳ hoạt động có ý nghĩa của workload. Với dịch vụ có mùa vụ hoặc chiến dịch, cần đo thêm ở các giai đoạn đó hoặc chạy thử tải tái hiện được đặc điểm tương ứng.

Trong quá trình thu thập, ghi lại các mốc triển khai, thay đổi cấu hình, số replica, sự kiện tăng tải và sự cố. Khi so sánh trước/sau, cần biết phiên bản ứng dụng và điều kiện thử nghiệm có tương đương hay không. Nếu vừa đổi image, vừa thay request, vừa thay HPA, rất khó xác định yếu tố nào tạo ra kết quả.

### 3.3. Đảm bảo số liệu có ngữ cảnh

Metric cần được gắn với namespace, workload, Pod, container, node và phiên bản ứng dụng. Nên phân biệt container ứng dụng với sidecar, vì cộng chung có thể che khuất thành phần tiêu thụ tài nguyên. Cũng cần phân biệt số liệu của một Pod với tổng mức dùng của cả Deployment.

Khi phân tích một replica, hãy xem nó có nhận tải tương đương các replica khác không. Một Pod có thể dùng CPU cao vì nhận nhiều request hơn, xử lý shard nóng hoặc chạy batch nền. Nếu chỉ lấy giá trị cao nhất rồi tăng request cho toàn bộ replica, cluster có thể bị cấp phát dư thừa.

## 4. Đọc phân phối mức sử dụng thay vì chỉ nhìn trung bình

Giá trị trung bình giúp hiểu mức tiêu thụ tổng quát, nhưng có thể che mất burst và thời gian quá tải. Nên xem nhiều thống kê:

- **p50 (median):** mức điển hình; một nửa mẫu thấp hơn và một nửa cao hơn.
- **p90/p95:** mức mà phần lớn thời gian quan sát không vượt qua; hữu ích để nhận biết tải cao thường gặp.
- **p99:** phản ánh phần đuôi cao hơn, nhưng nhạy với số lượng mẫu và nhiễu.
- **Maximum:** mức cao nhất đã ghi nhận; hữu ích để tìm burst nhưng có thể bị ảnh hưởng bởi một sự kiện bất thường.
- **Rate và xu hướng:** mức sử dụng đang ổn định, tăng dần hay thay đổi theo chu kỳ.

Không có một percentile duy nhất phù hợp cho mọi request. Request CPU có thể được chọn gần mức tiêu thụ ổn định hoặc phân vị phù hợp với mục tiêu scheduling và khả năng burst. Memory request thường cần tính đến working set ở tải đại diện và mức đỉnh hợp lý vì memory không co giãn theo thời gian như CPU. Memory limit cần xem xét các tình huống tăng đột biến và hành vi OOM. Với ephemeral storage, cần quan sát tốc độ tăng dung lượng, thời gian giữ log/cache và kích thước batch.

Ví dụ, một API có CPU p50 là 80m, p95 là 220m và p99 là 350m. Nếu request đặt ở 100m, scheduler có thể đánh giá thấp nhu cầu khi tải cao. Nếu đặt request 1 CPU cho mỗi replica chỉ vì maximum từng đạt 900m trong một lần chạy kiểm thử bất thường, cluster có thể bị giữ chỗ quá nhiều. Cần đối chiếu phân vị với latency, throughput, throttling, số replica và tính chất của đợt tăng tải trước khi chọn giá trị.

## 5. Điều chỉnh CPU dựa trên số liệu

### 5.1. CPU usage và CPU request

CPU usage thường được biểu diễn dưới dạng số core đang tiêu thụ hoặc millicore. Một chuỗi thời gian CPU có thể được tính từ tốc độ tăng của bộ đếm thời gian CPU tích lũy. Cần tổng hợp theo từng container và theo workload để hiểu thành phần nào tạo tải.

Nếu CPU usage thường xuyên cao hơn request, request có thể đang thấp so với nhu cầu và có thể ảnh hưởng đến scheduling, trọng số khi tranh chấp cũng như cách HPA tính mức sử dụng tương đối. Nếu usage thường xuyên thấp hơn nhiều so với request, có thể đang cấp phát dư, nhưng cần kiểm tra các đợt tải cao và yêu cầu headroom trước khi giảm.

### 5.2. Phân biệt CPU usage với throttling

CPU usage thấp không nhất thiết có nghĩa ứng dụng không cần CPU. Khi container chạm CPU quota, kernel throttling tiến trình. Ứng dụng có thể bị chậm trong khi usage trung bình vẫn không quá cao. Vì vậy, nên xem thêm:

- Số chu kỳ CPU bị throttled và tổng số chu kỳ bị giới hạn.
- Tỷ lệ thời gian throttling theo từng container.
- Latency p95/p99, throughput và số request đang chờ.
- CPU usage của node và các workload cạnh tranh.

Nếu throttling tăng đồng thời latency xấu đi, cần đánh giá CPU limit. Nếu node còn nhiều CPU nhưng container bị throttling liên tục, limit có thể quá thấp so với burst hợp lệ. Nếu node luôn bão hòa, tăng limit đơn thuần có thể làm workload khác thiếu CPU; khi đó cần xem lại capacity, request, replica hoặc tối ưu ứng dụng.

### 5.3. Khi nào tăng hoặc giảm CPU?

| Quan sát | Hướng điều tra/điều chỉnh |
| --- | --- |
| Usage thường xuyên vượt request, node còn capacity | Cân nhắc tăng request để phản ánh nhu cầu và cải thiện quyết định scheduling |
| Usage thấp lâu dài, không có burst hoặc SLO bị ảnh hưởng | Cân nhắc giảm request từng bước, theo dõi lại sau thay đổi |
| Throttling cao và latency tăng, node còn capacity | Cân nhắc tăng CPU limit hoặc điều chỉnh workload để giảm thời gian CPU cần thiết |
| Throttling thấp nhưng node CPU bão hòa | Kiểm tra tổng request, số replica, tải nền và capacity node; tăng limit có thể không giải quyết được cạnh tranh toàn node |
| CPU cao chỉ ở một vài Pod | Kiểm tra phân phối traffic, shard, tác vụ nền và độ cân bằng tải trước khi tăng request cho toàn bộ replica |

Không nên tự động đặt request bằng maximum CPU usage. Một burst ngắn có thể được hấp thụ bởi cơ chế chia sẻ CPU khi node có headroom; request cần phản ánh nhu cầu lập lịch và mục tiêu hiệu năng của workload.

## 6. Điều chỉnh memory dựa trên working set và dấu hiệu OOM

Memory thường khó điều chỉnh hơn CPU vì ứng dụng không thể luôn giảm nhanh mức sử dụng khi bị giới hạn. Cần phân biệt memory usage tổng, working set, cache và mức sử dụng được tính trong cgroup memory limit.

`container_memory_working_set_bytes` thường được dùng như một chỉ báo working set trong hệ sinh thái Prometheus/cAdvisor. Nó hữu ích để quan sát phần bộ nhớ được xem là đang hoạt động, nhưng không phải lúc nào cũng bằng chính xác lượng memory mà cgroup tính vào giới hạn. Vì thế, khi điều tra OOM, cần đối chiếu metric với trạng thái container, kernel/cgroup metrics, log và sự kiện.

### 6.1. Đọc memory theo thời gian

Nên quan sát:

- Working set p50/p95/p99 và maximum theo từng container.
- Tốc độ tăng memory theo thời gian, đặc biệt với workload chạy lâu.
- Memory sau mỗi lần xử lý batch hoặc sau khi hoàn tất request lớn.
- `restartCount`, `lastState.terminated.reason` và event `OOMKilled`.
- Memory node, trạng thái `MemoryPressure` và các Pod bị evict.

Nếu memory tăng đều và không giảm sau khi workload hoàn thành, có thể có cache tăng, buffer không được giải phóng hoặc memory leak. Nếu memory tăng theo số request đồng thời rồi giảm, có thể là đặc tính tải bình thường. Nếu chỉ một Pod tăng cao, hãy kiểm tra phân phối request hoặc dữ liệu đầu vào của Pod đó.

### 6.2. Chọn memory request và limit

Memory request nên phản ánh lượng bộ nhớ mà Pod cần được tính đến khi scheduler đặt lên node, thường dựa trên working set trong điều kiện tải đại diện cộng headroom phù hợp. Memory limit cần đủ cho đỉnh hợp lệ, bao gồm heap, native memory, thread stack, direct buffer, cache và overhead runtime. Không nên lấy mức trung bình làm limit nếu workload có burst rõ rệt.

Nếu đặt limit quá gần p99 nhưng tải thực tế có thể vượt phạm vi đo, container có nguy cơ OOM. Nếu đặt limit quá cao, nhiều Pod có thể cùng tăng memory và làm node thiếu RAM. Cần đánh giá cả hành vi ứng dụng và khả năng dự phòng của node.

### 6.3. Phân biệt OOM kill với eviction

`OOMKilled` ở trạng thái container thường cho biết container bị kết thúc do cơ chế OOM, thường liên quan đến memory limit của container. `Evicted` là trạng thái Pod bị kubelet loại khỏi node, chẳng hạn khi node gặp `MemoryPressure` hoặc một ngưỡng tài nguyên bị vi phạm. Hai trường hợp có nguyên nhân và cách xử lý khác nhau:

| Dấu hiệu | Ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| Container `OOMKilled` | Tiến trình trong container bị OOM kill | Memory limit, cgroup usage, working set, heap/native memory và peak load |
| Pod `Evicted` do `MemoryPressure` | Kubelet giải phóng tài nguyên để bảo vệ node | Node allocatable, tổng memory request, mức sử dụng so với request, QoS và các Pod cạnh tranh |

Tăng limit cho một container có thể giúp tránh OOM cục bộ nhưng đồng thời làm tăng nguy cơ node pressure nếu capacity không đủ. Trước khi tăng, cần xác định nguyên nhân là request/limit thiếu, memory leak, batch quá lớn hay node thiếu tài nguyên.

## 7. Đo và kiểm soát ephemeral storage

Ephemeral storage tăng theo log, writable layer, file tạm và volume `emptyDir` dùng đĩa. Cần quan sát dung lượng hiện tại cùng tốc độ tăng, không chỉ một giá trị tổng.

Với mỗi workload, hãy xác định:

1. Ứng dụng ghi file tạm ở đường dẫn nào và có xóa sau khi xử lý không?
2. Log được ghi ra stdout/stderr hay file? Có rotation và retention không?
3. `emptyDir` được dùng làm cache, scratch space hay dữ liệu trung gian? Dung lượng tối đa dự kiến là bao nhiêu?
4. Sidecar có giữ file lâu hơn vòng đời xử lý không?
5. Có tác vụ upload, export hoặc batch tạo file lớn trong thời gian ngắn không?

Nếu mức dùng ephemeral storage tăng dần, cần tìm file hoặc volume đang tăng thay vì chỉ nâng limit. Nâng limit có thể trì hoãn eviction nhưng không xử lý nguyên nhân như log không được rotate hoặc file tạm bị rò rỉ. Khi node gần hết dung lượng, kubelet có thể đặt condition `DiskPressure` và evict Pod theo ngưỡng và chính sách.

Request và limit nên phản ánh dung lượng tạm của một Pod ở điều kiện vận hành đại diện. Với workload batch, có thể cần tính theo kích thước dữ liệu đầu vào và số tác vụ đồng thời. Với dịch vụ chạy lâu, cần tính retention log và cache theo thời gian.

## 8. Chuyển số liệu thành đề xuất cấu hình

Sau khi thu thập và phân tích, cần biến kết quả thành thay đổi cụ thể cho từng container. Không nên chỉnh đồng loạt tất cả workload theo một tỷ lệ cố định.

Ví dụ một API có ba replica và kết quả quan sát trong chu kỳ tải đại diện:

| Chỉ số mỗi container | Quan sát | Cấu hình hiện tại |
| --- | ---: | ---: |
| CPU p50 / p95 / p99 | 90m / 240m / 360m | Request 100m, limit 500m |
| CPU throttling | Tăng rõ trong giờ cao điểm | Limit 500m |
| Memory working set p95 / peak | 380Mi / 470Mi | Request 256Mi, limit 512Mi |
| Ephemeral storage p95 / peak | 420Mi / 700Mi | Request 256Mi, limit 1Gi |
| Chất lượng dịch vụ | Latency p99 tăng trong giờ cao điểm | SLO cần giữ ổn định |

Từ dữ liệu này, có thể đề xuất tăng CPU request để phản ánh nhu cầu thường gặp; xem xét tăng CPU limit nếu throttling có tương quan với latency và node còn capacity; tăng memory request để phù hợp working set; giữ memory limit có headroom đủ cho peak đã quan sát và kiểm thử thêm trước khi giảm hoặc tăng. Ephemeral storage request hiện thấp hơn đáng kể so với mức dùng p95; cần điều chỉnh request và kiểm tra rotation/cleanup trước khi chỉ tăng limit.

Đây là ví dụ minh họa cách suy luận, không phải một bộ giá trị mặc định. Quyết định cuối cùng cần dựa trên số lượng mẫu, tải tương lai, độ tin cậy của metric, năng lực node và mục tiêu SLO.

Một manifest sau điều chỉnh có thể như sau:

```yaml
resources:
  requests:
    cpu: 250m
    memory: 400Mi
    ephemeral-storage: 512Mi
  limits:
    cpu: "750m"
    memory: 640Mi
    ephemeral-storage: 1Gi
```

Các con số trên chỉ là kết quả giả định để minh họa cách ghi cấu hình sau khi đã đo và thử nghiệm. Trong thực tế, limit CPU có thể được để cao hơn request để hấp thụ burst nếu node có capacity; một số tổ chức chọn không đặt CPU limit cho một số workload nhạy latency, nhưng cần quản lý capacity và fairness ở cấp cluster. Memory limit thường cần được thiết kế cẩn trọng để tránh OOM và node pressure.

## 9. Tự động hóa khuyến nghị và điều chỉnh bằng VPA

Vertical Pod Autoscaler (VPA) là một dự án/extension có thể cài đặt thêm cho Kubernetes, giúp phân tích mức sử dụng theo thời gian và đề xuất CPU/memory requests cho Pod. Tùy cấu hình `resourcePolicy`, VPA cũng có thể điều khiển limits; vì vậy cần xác định rõ VPA đang quản lý requests hay cả requests và limits. VPA thường gồm các thành phần như recommender, updater và admission controller; cách triển khai cụ thể phụ thuộc phiên bản và cấu hình.

Recommender sử dụng dữ liệu lịch sử để đưa ra khoảng hoặc giá trị khuyến nghị. Các trường thường được xem gồm:

- `target`: mức khuyến nghị trung tâm.
- `lowerBound`: mức thấp hơn được xem là phù hợp theo mô hình recommender.
- `upperBound`: mức cao hơn được xem là phù hợp theo mô hình recommender.
- `uncappedTarget`: mục tiêu trước khi áp dụng một số giới hạn cấu hình.

Các khuyến nghị này chủ yếu mô tả mức request mục tiêu; chúng không tự động có nghĩa limit sẽ bằng `target`. `resourcePolicy.containerPolicies` có thể giới hạn tài nguyên được VPA điều khiển và chọn `controlledValues` như `RequestsOnly` hoặc `RequestsAndLimits` tùy phiên bản VPA. Các khuyến nghị là đầu vào để người vận hành đánh giá; chúng không hiểu đầy đủ mọi SLO, tác động nghiệp vụ, tải mùa vụ hay giới hạn của hạ tầng nếu các yếu tố đó không được đưa vào thiết kế.

### 9.1. Các chế độ cập nhật phổ biến

VPA có trường `updateMode` để quyết định cách áp dụng khuyến nghị. Các chế độ và khả năng hỗ trợ phụ thuộc phiên bản VPA:

| Chế độ | Hành vi khái quát |
| --- | --- |
| `Off` | Chỉ cung cấp khuyến nghị; không tự cập nhật request của Pod |
| `Initial` | Áp dụng khuyến nghị khi Pod được tạo mới; không chủ động cập nhật Pod đang chạy |
| `Recreate` | Có thể xóa Pod để tạo lại với request mới khi cần cập nhật |
| `InPlaceOrRecreate` | Ưu tiên cập nhật tài nguyên tại chỗ nếu cluster và loại tài nguyên hỗ trợ; nếu không, có thể phải tạo lại Pod |

Khả năng cập nhật CPU/memory tại chỗ còn phụ thuộc phiên bản Kubernetes, feature gate, runtime và trạng thái workload. Không nên giả định mọi cluster đều hỗ trợ `InPlaceOrRecreate`. Khi VPA cần recreate Pod, Deployment hoặc controller tương ứng sẽ tạo Pod thay thế; cần bảo đảm đủ replica, readiness, PodDisruptionBudget và capacity để quá trình không làm gián đoạn dịch vụ.

### 9.2. Ví dụ VPA chỉ đưa ra khuyến nghị

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: orders-api
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  updatePolicy:
    updateMode: "Off"
```

Chế độ `Off` phù hợp để bắt đầu đánh giá khuyến nghị mà chưa thay đổi Pod. Cần cài đặt VPA và CRD tương ứng trước khi áp dụng tài nguyên này. Sau khi quan sát khuyến nghị qua một chu kỳ đủ đại diện, đội vận hành có thể điều chỉnh manifest hoặc cân nhắc chế độ cập nhật khác.

### 9.3. VPA và HPA cần phối hợp

Horizontal Pod Autoscaler (HPA) điều chỉnh số replica dựa trên metric như CPU utilization, memory hoặc metric tùy chỉnh. CPU utilization của HPA thường được tính tương đối so với CPU request. Nếu request thay đổi, cùng một mức CPU usage có thể tạo ra tỷ lệ utilization khác và làm thay đổi hành vi scale.

VPA thay đổi requests/limits của Pod; HPA thay đổi số Pod. Nếu cả hai cùng điều chỉnh CPU request và HPA cũng scale dựa trên CPU utilization, chúng có thể tác động lẫn nhau. Một cấu hình phổ biến là dùng HPA cho số replica dựa trên CPU hoặc metric nghiệp vụ, còn VPA chỉ khuyến nghị (`Off`) hoặc quản lý một chiều tài nguyên đã được phân định rõ. Cần xem tài liệu và hướng dẫn tương thích của phiên bản VPA/HPA đang triển khai.

Nếu HPA dùng CPU utilization nhưng container không có CPU request, Kubernetes không thể tính tỷ lệ utilization tương ứng cho container đó. Với Pod nhiều container, có thể cân nhắc `ContainerResource` metric để theo dõi một container cụ thể nếu phiên bản cluster hỗ trợ.

## 10. Từ Pod đến node: kiểm tra năng lực cluster

Điều chỉnh request của một Pod ảnh hưởng tới quyết định scheduling và tổng năng lực có thể phân bổ trên node. Khi request giảm, scheduler có thể đặt thêm Pod lên node; khi request tăng, Pod mới có thể ở trạng thái Pending nếu không node nào còn đủ allocatable resource.

Node có `capacity` và `allocatable`. Scheduler lập lịch dựa trên allocatable trừ phần request đã được tính cho các Pod đang được đặt trên node, cùng các ràng buộc khác. Cần xem cả workload nền, DaemonSet, Pod system và headroom dành cho sự cố hoặc rollout.

Nếu nhiều Pod cùng tăng memory hoặc CPU vào một thời điểm, node có thể thiếu tài nguyên dù tổng request có vẻ phù hợp. Khi đó, cần kiểm tra mức sử dụng thực tế, requests, limits, QoS, số Pod, phân bố tải và node pressure. Tăng request để phản ánh nhu cầu có thể làm giảm mật độ Pod; đó là tín hiệu hữu ích cho việc bổ sung node hoặc thay đổi chiến lược scale.

Cluster Autoscaler có thể bổ sung hoặc loại node dựa trên khả năng lập lịch của Pod và chính sách cấu hình, nếu được tích hợp với nền tảng hạ tầng. Nó không thay thế việc đặt requests hợp lý: request quá thấp có thể che giấu nhu cầu thực, còn request quá cao có thể khiến cluster mở rộng node nhiều hơn cần thiết.

## 11. Quy trình điều chỉnh có kiểm soát

Một quy trình thực tế có thể được triển khai theo các bước sau:

1. **Chọn workload và mục tiêu:** xác định SLO, thông lượng, loại tải và ranh giới container cần điều chỉnh.
2. **Thu thập baseline:** ghi CPU, memory, ephemeral storage, throttling, restart, eviction, latency và throughput trong chu kỳ đại diện.
3. **Phân tích phân phối:** so sánh p50/p95/p99/maximum; phân biệt replica bình thường với replica nhận tải lệch; tìm mối liên hệ giữa usage và chất lượng dịch vụ.
4. **Xác định nguyên nhân:** thiếu request, limit quá chặt, memory leak, file tạm không được dọn, node bão hòa hay code chưa tối ưu.
5. **Đề xuất thay đổi nhỏ:** chỉ thay các trường có bằng chứng hỗ trợ; ghi lại giả thuyết và kết quả mong đợi.
6. **Triển khai thử:** áp dụng cho một môi trường thử nghiệm, một nhóm nhỏ hoặc một canary nếu kiến trúc cho phép.
7. **Theo dõi sau thay đổi:** so sánh cùng loại metric và cùng điều kiện tải; kiểm tra SLO, Pending, throttling, OOM và DiskPressure.
8. **Mở rộng hoặc rollback:** chỉ mở rộng khi kết quả đạt mục tiêu; hoàn nguyên nếu chất lượng dịch vụ xấu đi hoặc phát sinh rủi ro capacity.
9. **Ghi lại quyết định:** lưu lý do thay đổi, dữ liệu trước/sau, ngày đánh giá tiếp theo và người chịu trách nhiệm.

```mermaid
flowchart TD
    A[Đặt mục tiêu SLO và đặc điểm tải] --> B[Thu thập metrics trong chu kỳ đại diện]
    B --> C[Phân tích phân vị và dấu hiệu giới hạn]
    C --> D{Có bằng chứng cấu hình chưa phù hợp?}
    D -- Chưa --> E[Giữ cấu hình và tiếp tục quan sát]
    D -- Có --> F[Đề xuất thay đổi nhỏ và giả thuyết]
    F --> G[Triển khai thử / canary]
    G --> H[Đo lại usage và chất lượng dịch vụ]
    H --> I{Đạt SLO và an toàn capacity?}
    I -- Có --> J[Mở rộng thay đổi và ghi nhận]
    I -- Không --> K[Rollback hoặc điều chỉnh lại]
    K --> B
    J --> B
    E --> B
```

## 12. Ví dụ thực hành với `kubectl` và Prometheus

### 12.1. Xem cấu hình và mức sử dụng hiện tại

```bash
# Xem request/limit trong Deployment
kubectl get deployment orders-api -o yaml

# Xem mức dùng CPU/memory theo từng container (cần Metrics Server)
kubectl top pods -l app=orders-api --containers

# Xem tài nguyên node
kubectl top nodes

# Xem trạng thái và sự kiện của Pod
kubectl describe pod <pod-name>

# Xem các container đã restart và lý do kết thúc
kubectl get pod <pod-name> -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" last="}{.lastState.terminated.reason}{"\n"}{end}'
```

### 12.2. Một số truy vấn PromQL minh họa

Các truy vấn dưới đây giả định Prometheus thu thập metric theo tên và label phổ biến của kubelet/cAdvisor. Tên metric và label có thể khác theo phiên bản, cấu hình scrape hoặc nền tảng giám sát; cần kiểm tra dữ liệu thực tế trước khi dùng.

CPU usage theo container, tính theo core:

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_usage_seconds_total{container!="", image!=""}[5m])
)
```

Memory working set theo container:

```promql
container_memory_working_set_bytes{container!="", image!=""}
```

Tỷ lệ chu kỳ CPU bị throttled (nếu metric cAdvisor tương ứng được thu thập):

```promql
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_throttled_periods_total{container!="", image!=""}[5m])
)
/
sum by (namespace, pod, container) (
  rate(container_cpu_cfs_periods_total{container!="", image!=""}[5m])
)
```

Các truy vấn này giúp xem xu hướng, nhưng chưa tự đưa ra request/limit phù hợp. Cần đối chiếu cùng latency, throughput, trạng thái container, số replica và node capacity. Với ephemeral storage, cần thu thập các metric filesystem/container/volume tương ứng và xác minh cách kubelet đo lường trên node.

## 13. Những sai lầm khi tối ưu dựa trên metric

- **Chỉ nhìn trung bình:** bỏ lỡ burst và tải đỉnh; hãy xem phân vị, maximum và chu kỳ tải.
- **Lấy maximum làm request cho mọi Pod:** có thể cấp phát dư lớn do một sự kiện bất thường; cần phân tích tính đại diện của mẫu.
- **Nhìn CPU usage mà bỏ qua throttling:** có thể kết luận workload không thiếu CPU trong khi latency đã tăng do quota.
- **Nhìn working set như toàn bộ memory cgroup:** có thể đánh giá thấp memory được tính vào limit; hãy đối chiếu metric OOM/cgroup.
- **Tăng limit mà không tìm nguyên nhân:** memory leak hoặc log không được rotate vẫn tiếp tục tăng và có thể gây sự cố sau đó.
- **Giảm request chỉ vì usage hiện tại thấp:** có thể bỏ qua mùa vụ, batch hoặc headroom cần cho rollout và failover.
- **Chỉnh nhiều biến cùng lúc:** khó xác định thay đổi nào gây cải thiện hoặc hồi quy; nên thay đổi từng nhóm có giả thuyết rõ.
- **Bỏ qua sidecar và init container:** tổng nhu cầu Pod có thể bị tính thiếu nếu chỉ đo container ứng dụng chính.
- **Tin tuyệt đối vào khuyến nghị tự động:** VPA và công cụ phân tích không thay thế SLO, kiểm thử tải, đánh giá capacity và hiểu biết nghiệp vụ.
- **Không đo lại sau triển khai:** thay đổi có thể khiến HPA scale khác, Pod khó scheduling hơn hoặc tạo node pressure.

## 14. Câu hỏi tự kiểm tra

1. Vì sao CPU trung bình thấp chưa đủ để kết luận CPU request hoặc limit đang quá cao?
2. p95 và p99 giúp bổ sung thông tin gì so với giá trị trung bình?
3. Khi CPU throttling tăng cùng latency, cần kiểm tra thêm những yếu tố nào trước khi tăng limit?
4. `container_memory_working_set_bytes` có luôn bằng memory được tính vào cgroup limit không? Vì sao?
5. Phân biệt `OOMKilled` ở container với Pod bị `Evicted` do `MemoryPressure`.
6. Vì sao cần quan sát tốc độ tăng ephemeral storage cùng dung lượng hiện tại?
7. VPA `Off` khác `Recreate` ở cách áp dụng khuyến nghị như thế nào?
8. Vì sao VPA và HPA có thể tác động lẫn nhau nếu cùng điều chỉnh CPU request và scale theo CPU utilization?
9. Những bước nào cần có trước khi áp dụng thay đổi request/limit cho toàn bộ replica?

Điều chỉnh tài nguyên có cơ sở là một quá trình đo, giải thích và kiểm chứng. Metrics cho biết workload đã sử dụng tài nguyên ra sao; metric ứng dụng cho biết mức sử dụng đó có đáp ứng mục tiêu dịch vụ hay không; trạng thái Kubernetes cho biết cluster đã lập lịch và duy trì workload như thế nào. Khi kết hợp ba góc nhìn này và triển khai thay đổi từng bước, đội vận hành có thể cải thiện hiệu năng và mật độ sử dụng cluster mà vẫn kiểm soát được rủi ro.
