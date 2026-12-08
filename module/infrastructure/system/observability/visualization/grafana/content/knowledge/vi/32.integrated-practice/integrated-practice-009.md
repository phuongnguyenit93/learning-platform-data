# Phân tích profile bằng Flame graph khi cần bằng chứng về CPU

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt metrics CPU với profiling data và giải thích khi nào cần Flame graph để tìm nguyên nhân tiêu thụ CPU.
- Mô tả luồng từ tín hiệu CPU trong Prometheus/Grafana tới profile được thu thập bởi Pyroscope, pprof hoặc profiler tương thích.
- Chọn đúng service, pod, container, profile type và time range để tránh phân tích nhầm workload.
- Đọc Flame graph: stack frames, chiều rộng theo sample weight, self cost và cumulative cost.
- Phân biệt CPU time với wall-clock latency, blocked time, I/O wait và memory allocation.
- Tìm hot path, function tốn CPU và call path dẫn tới function đó.
- Dùng profile comparison/diff để so sánh trước và sau thay đổi với điều kiện tương đương.
- Kết hợp metrics, logs, traces và profiles để xây dựng bằng chứng nguyên nhân.
- Kiểm tra sampling, symbolization, profile coverage, label scope và chất lượng dữ liệu trước khi kết luận.
- Thực hiện quy trình điều tra CPU tăng cao từ phát hiện, thu hẹp phạm vi, đọc profile, thử sửa đến xác minh sau deploy.
- Ghi nhận giới hạn, rủi ro và bằng chứng kiểm thử có thể tái lập.

## 1. Khi nào cần Flame graph?

Metrics cho biết **CPU đang tăng ở đâu và khi nào**. Flame graph giúp trả lời **những hàm nào đang tiêu thụ CPU và chúng được gọi qua đường nào**.

Ví dụ dashboard cho thấy CPU của service checkout tăng từ 0,4 core lên 2,8 cores sau một lần deploy. Metric xác nhận mức tiêu thụ tăng, nhưng không chỉ ra phần code nào gây ra thay đổi. Flame graph của CPU profile có thể cho thấy phần lớn samples nằm trong một nhánh xử lý JSON, nén payload hoặc tính toán lặp lại.

Flame graph hữu ích khi:

- CPU usage tăng bất thường và cần tìm hot path trong ứng dụng.
- Latency tăng đồng thời với CPU usage, nghi ngờ xử lý đồng bộ tốn CPU.
- Một phiên bản mới có CPU/request cao hơn phiên bản trước.
- Một pod/instance tiêu thụ CPU khác biệt so với các replicas còn lại.
- Cần xác minh tối ưu code có thực sự giảm CPU sau deploy.

Flame graph CPU ít hữu ích nếu vấn đề chủ yếu là chờ database, network, lock hoặc queue. Khi CPU thấp nhưng request chậm, cần xem trace, off-CPU/block/mutex profile hoặc metrics của dependency.

## 2. Metrics và profiles trả lời hai câu hỏi khác nhau

| Tín hiệu | Trả lời | Ví dụ |
| --- | --- | --- |
| CPU metric | Mức sử dụng CPU theo thời gian | Service dùng 2,8 CPU cores |
| CPU profile | CPU samples được phân bổ vào call stacks nào | Hàm serialize chiếm phần lớn samples |
| Trace | Một request mất thời gian ở spans nào | 700 ms chờ database |
| Logs | Sự kiện nào xảy ra | Deploy mới, retry tăng, lỗi timeout |
| Memory profile | Memory được cấp phát/giữ ở đâu | Hàm tạo nhiều objects |

Một metric CPU cao không tự chứng minh ứng dụng có hot function cụ thể. Một Flame graph rộng ở một function cũng không tự cho biết toàn service đang dùng bao nhiêu cores. Cần ghép các tín hiệu đúng phạm vi.

### 2.1. CPU cores và CPU percentage

CPU usage thường được biểu diễn theo số cores đang sử dụng. Ví dụ 2,0 CPU cores nghĩa là workload đang tiêu thụ xấp xỉ hai lõi CPU trong khoảng đo. CPU percentage có thể được tính theo quota/limit hoặc capacity khác nhau; phải ghi rõ denominator.

### 2.2. Profile samples không phải CPU percent trực tiếp

Flame graph thường biểu diễn tỷ trọng sample weight trong tập profile được chọn. Nếu một frame chiếm 40% samples, điều đó nói về phân bổ CPU samples trong profile scope; không có nghĩa toàn máy đang dùng 40% CPU.

## 3. Quy trình điều tra tổng thể

~~~mermaid
flowchart TD
    A["Grafana CPU dashboard: spike hoặc regression"] --> B["Chọn service / environment / pod"]
    B --> C["Đối chiếu deploy, traffic và time range"]
    C --> D["Mở Pyroscope / profile data source"]
    D --> E["Chọn CPU profile type"]
    E --> F["Đọc Flame graph và tìm hot path"]
    F --> G["Đối chiếu logs / traces / code version"]
    G --> H["Đề xuất và thử thay đổi"]
    H --> I["Deploy vào môi trường kiểm soát"]
    I --> J["So metrics và profiles trước / sau"]
    J --> K{"CPU/request và latency cải thiện?"}
    K -->|Có| L["Ghi bằng chứng và theo dõi"]
    K -->|Không| M["Mở rộng giả thuyết / rollback khi cần"]
~~~

Điều tra cần bắt đầu từ câu hỏi cụ thể: CPU tăng ở service nào, pod nào, trong khoảng nào, với lưu lượng bao nhiêu và phiên bản nào? Nếu chưa xác định được scope, profile có thể trộn nhiều workload và làm loãng tín hiệu.

## 4. Flame graph được tạo ra như thế nào?

Profiler thu thập các mẫu về stack đang thực thi hoặc trạng thái được profiler hỗ trợ. Với CPU sampling profiler, hệ thống lấy mẫu call stack tại các thời điểm hoặc chu kỳ lấy mẫu. Nhiều stack samples được tổng hợp thành profile; Flame graph biểu diễn trọng số của các stack frames.

Một pipeline phổ biến:

1. Ứng dụng hoặc agent thu thập profile.
2. Profile được gắn labels như service, environment, version, instance.
3. Profile được gửi tới Pyroscope hoặc backend profiling tương thích.
4. Grafana kết nối profile data source.
5. Người vận hành chọn profile type, labels và time range.
6. Grafana hiển thị Flame graph hoặc dạng visualization khác.

### 4.1. Các cách thu thập profile

- **In-process instrumentation/SDK:** ứng dụng chủ động tạo và gửi profile.
- **Runtime profiler:** runtime hoặc thư viện cung cấp profile endpoint/format.
- **pprof:** định dạng và công cụ profiling phổ biến trong Go, cùng các hệ sinh thái hỗ trợ tương thích.
- **eBPF/system profiling:** thu thập stack samples ở mức hệ điều hành hoặc process mà không cần sửa mọi dòng code; cần quyền/kernel/runtime tương thích.
- **Agent/collector:** nhận profile từ workloads và chuyển tới backend.

Pyroscope là một backend continuous profiling thường được dùng cùng Grafana. Chi tiết agent, SDK, eBPF support và profile formats phụ thuộc ngôn ngữ, runtime, kernel và phiên bản.

### 4.2. Không phải mọi profile đều là CPU profile

Backend profiling có thể lưu nhiều profile types như CPU, allocation, in-use memory, goroutines, mutex hoặc block. Chọn sai profile type sẽ trả lời sai câu hỏi.

## 5. CPU profile đo điều gì?

CPU profile sampling ghi nhận các call stacks khi thread/process đang tiêu thụ CPU theo phương pháp profiler. Trọng số mẫu thường liên quan tới thời gian CPU được lấy mẫu, nhưng cách diễn giải chính xác phụ thuộc profiler và profile type.

CPU profile phù hợp để tìm:

- Vòng lặp tính toán tốn CPU.
- Serialization/deserialization.
- Regex compilation hoặc parsing lặp lại.
- Compression, encryption hoặc hashing.
- Garbage collection CPU work.
- Một hàm được gọi quá nhiều lần.
- Framework/runtime overhead có tỷ trọng lớn.

### 5.1. CPU profile không phải wall-clock profile

Một request có thể mất 2 giây nhưng chỉ dùng 30 ms CPU và chờ 1,97 giây ở database. CPU Flame graph chỉ ra nơi CPU samples được tiêu thụ; nó không nhất thiết giải thích thời gian chờ.

### 5.2. CPU profile không phải allocation profile

Một hàm có thể cấp phát nhiều objects nhưng không chiếm nhiều CPU; ngược lại, một hàm tính toán có thể dùng CPU cao nhưng ít allocations. Nếu nghi memory churn, chọn allocation profile; nếu nghi memory retained, chọn in-use/heap profile phù hợp.

## 6. Xác định scope trước khi mở profile

Ghi lại ít nhất:

| Thuộc tính | Ví dụ |
| --- | --- |
| Service | checkout-api |
| Environment | production |
| Namespace | commerce |
| Pod/instance | checkout-api-7d9f |
| Container | application |
| Version | release-2026.12.08 |
| Region/cluster | ap-southeast |
| Time range | 10:05–10:15 |
| Profile type | CPU |
| Workload | traffic bình thường hoặc load test |

Tên label thật phụ thuộc instrumentation. Các ví dụ trong bài chỉ minh họa cách tổ chức scope.

### 6.1. Đừng trộn service versions

Nếu profile query chọn đồng thời hai versions, function names có thể tương tự nhưng code paths khác. Gắn version/build labels và lọc theo đúng release đang điều tra.

### 6.2. Đừng trộn replicas nếu cần tìm outlier

Aggregate profile của toàn service có thể giúp tìm hot path chung. Nhưng nếu chỉ một pod bị CPU cao, cần lọc riêng pod đó rồi so với pod bình thường.

### 6.3. Labels cần có ích và ổn định

Service, environment, version, namespace và region thường hữu ích. Tránh đưa request ID, user ID hoặc raw URL có cardinality rất cao vào profile labels nếu không có lý do và kiểm soát rõ.

## 7. Đối chiếu CPU metrics trước khi xem Flame graph

Với metric container CPU từ cAdvisor, một query minh họa:

~~~promql
sum by (namespace, pod, container) (
  rate(
    container_cpu_usage_seconds_total{
      namespace="commerce",
      container!="",
      image!=""
    }[5m]
  )
)
~~~

Kết quả thường biểu diễn CPU cores đang dùng theo container. Metric name và labels cần xác minh theo pipeline Prometheus thực tế.

### 7.1. CPU theo service

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{
    environment="production",
    service="checkout-api"
  }[5m])
)
~~~

Ví dụ này giả định ứng dụng export process CPU counter và label service. Một deployment có thể dùng metric/labels khác.

### 7.2. So CPU với traffic

~~~promql
sum by (service) (
  rate(process_cpu_seconds_total{service="checkout-api"}[5m])
)
/
sum by (service) (
  rate(http_requests_total{service="checkout-api"}[5m])
)
~~~

Kết quả gần đúng CPU-seconds trên mỗi request nếu hai counters có cùng service scope và time window. Khi traffic bằng 0, phép chia có thể không có giá trị hợp lệ. Không gọi đây là CPU percentage.

### 7.3. CPU throttling và limit

CPU usage cần được xem cùng quota/limit và throttling metrics nếu container chạy trong cgroups/Kubernetes. Một container có thể bị throttled dù tổng node CPU chưa cao. Flame graph không thay thế kiểm tra throttling.

## 8. Chọn profile type đúng trong Grafana

Trong Grafana Pyroscope data source hoặc giao diện profile tương thích, chọn:

1. Data source đúng environment/cluster.
2. Profile type là CPU.
3. Selector labels phù hợp service/version/pod.
4. Time range khớp cửa sổ metric spike.
5. Query/selection trả đúng profile data.

Profile type có thể có tên kỹ thuật dài gồm sample type, unit và aggregation type. Ví dụ profile CPU trong một số hệ thống pprof có thể được biểu diễn với sample type CPU/nanoseconds. Không hardcode một profile type string cho mọi runtime; chọn từ profile types thực sự được backend công bố.

### 8.1. Selector minh họa

~~~text
{service_name="checkout-api", environment="production"}
~~~

Selector này chỉ minh họa cách lọc profile theo labels. Tên label và query syntax phụ thuộc Pyroscope/plugin/version.

### 8.2. Chọn đúng thời gian

Nếu metric spike từ 10:05 đến 10:15, lấy profile trong cùng khoảng và thêm một khoảng baseline trước đó. Profile lệch thời gian có thể cho thấy code path khác hoàn toàn.

### 8.3. Kiểm tra profile có đủ samples

Một profile quá ngắn hoặc workload quá ít có thể tạo ít samples. Flame graph khi đó dễ bị chi phối bởi nhiễu. Kiểm tra profile duration, sample count/weight và ingestion gaps nếu UI cung cấp.

## 9. Cách đọc cấu trúc Flame graph

Flame graph biểu diễn các stack traces được tổng hợp:

- Mỗi hình chữ nhật đại diện một function/frame.
- Chiều rộng thường tỷ lệ với trọng số samples đi qua frame hoặc stack tương ứng.
- Trục dọc biểu diễn độ sâu call stack.
- Các frames xếp chồng thể hiện quan hệ caller/callee trong stack.
- Những nhánh rộng thường đáng xem trước vì chiếm tỷ trọng samples lớn.

### 9.1. Chiều ngang không phải timeline

Flame graph truyền thống không phải biểu đồ thời gian. Vị trí từ trái sang phải không có nghĩa function xảy ra trước/sau. Nó là cách sắp xếp các stack paths để trình bày.

### 9.2. Chiều dọc là call depth

Một frame ở thấp hơn thường là caller/ancestor; frames phía trên là callees sâu hơn. Hãy đọc từ root/caller tới leaf/function sâu nhất theo cách visualization đang hiển thị.

### 9.3. Chiều rộng không phải số lần gọi tuyệt đối trong mọi trường hợp

Width phản ánh sample weight được tổng hợp. Nó có thể liên quan tới thời gian CPU ước lượng, nhưng không thể suy ra trực tiếp số lần gọi hàm nếu mỗi lần gọi có thời gian khác nhau.

### 9.4. Màu sắc

Màu có thể được dùng để phân biệt frames hoặc biểu diễn diff tùy visualization. Trong Flame graph thông thường, không mặc định màu đỏ có nghĩa nóng hơn hoặc nguy hiểm hơn. Đọc legend/tooltip và chế độ hiện tại.

## 10. Self cost và cumulative cost

Đây là hai khái niệm quan trọng khi tìm hot path.

- **Self cost/self time:** trọng số CPU gắn trực tiếp với function/frame, không tính phần work ở descendants.
- **Cumulative/inclusive cost:** trọng số của function cùng các descendants trong call path.

Một hàm cha có cumulative cost lớn vì gọi nhiều hàm con. Nó không nhất thiết tự thực hiện phần lớn CPU work.

### 10.1. Ví dụ

| Function | Self CPU | Cumulative CPU |
| --- | ---: | ---: |
| handleCheckout | 2% | 65% |
| renderInvoice | 8% | 40% |
| encodeJSON | 22% | 25% |
| regexpCompile | 15% | 15% |

handleCheckout có cumulative 65% vì bao gồm descendants, nhưng self cost chỉ 2%. Nếu tối ưu chỉ dựa vào cumulative width của root, có thể sửa nhầm nơi.

### 10.2. Tìm function tự tiêu thụ CPU

Tìm các frames có self cost cao, sau đó xem ancestors để hiểu vì sao function được gọi. Một function self cost cao trong nhánh chỉ xuất hiện khi một feature chạy có thể gợi ý tối ưu theo feature.

### 10.3. Không cộng cumulative costs của parent và child

Parent cumulative đã bao gồm descendants. Cộng cả parent và child sẽ đếm trùng CPU weight.

## 11. Tìm hot path theo từng bước

1. Chọn CPU profile đúng service và time range.
2. Xem overview và các nhánh rộng nhất.
3. Xác định function có self cost cao.
4. Zoom vào nhánh đó để thấy call path.
5. Đọc caller/ancestor để hiểu điểm bắt đầu.
6. Kiểm tra function có thuộc app code, framework hay runtime.
7. Xem source file/line nếu symbolization cung cấp.
8. Đối chiếu version/build đang chạy.
9. So profile với baseline hoặc replicas bình thường.
10. Đưa ra giả thuyết có thể kiểm thử, không kết luận chỉ từ một frame.

### 11.1. Ưu tiên tỷ trọng và tổng CPU

Một function chiếm 50% của profile khi service chỉ dùng 0,1 core có thể ít tác động hơn function chiếm 15% khi service dùng 30 cores. Kết hợp tỷ trọng trong profile với tổng CPU cores/CPU per request.

### 11.2. Xem nhiều replicas

Nếu một function rộng trên mọi replicas, có thể là hot path chung. Nếu chỉ một pod, kiểm tra traffic imbalance, noisy neighbor, configuration hoặc dữ liệu đầu vào khác biệt.

## 12. Ví dụ Flame graph: CPU tăng sau deploy

Giả định dashboard cho thấy:

- Checkout CPU tăng từ 0,5 lên 2,5 cores.
- Request rate tăng nhẹ, không đủ giải thích mức tăng CPU.
- p95 latency tăng.
- Spike bắt đầu ngay sau version v2.8.1.

Profile CPU của version mới cho thấy nhánh validatePayload rộng hơn nhiều; self cost của regexp.Compile tăng rõ. Source review phát hiện regex được compile lại trong mỗi request.

### 12.1. Giả thuyết

Regex compilation lặp lại tạo CPU work không cần thiết. Chuyển compile ra khỏi request path có thể giảm CPU/request.

### 12.2. Thay đổi minh họa bằng Go

~~~go
func validCode(value string) bool {
    re := regexp.MustCompile("^[A-Z]{3}-[0-9]{6}$")
    return re.MatchString(value)
}
~~~

Sau:

~~~go
var codePattern = regexp.MustCompile("^[A-Z]{3}-[0-9]{6}$")

func validCode(value string) bool {
    return codePattern.MatchString(value)
}
~~~

Đây là ví dụ minh họa. Chỉ dùng khi regex là constant và concurrency behavior phù hợp. Thực tế cần benchmark correctness, allocations và CPU trong workload tương đương.

### 12.3. Xác minh

- CPU cores và CPU/request giảm?
- p95 latency có cải thiện?
- Profile mới giảm self cost của regex compilation?
- Error rate và behavior validation giữ nguyên?
- Không có thay đổi bất lợi ở memory/initialization?

Không kết luận thành công chỉ vì Flame graph mới có màu hoặc hình dạng khác.

## 13. So sánh profiles trước và sau

Profile comparison/diff giúp nhận diện frames tăng/giảm giữa hai khoảng hoặc hai tập dữ liệu, tùy tính năng backend/Grafana.

### 13.1. Điều kiện so sánh công bằng

- Cùng service và loại profile.
- Cùng workload class và traffic pattern gần tương đương.
- Cùng duration hoặc normalization rõ ràng.
- Cùng environment/region và phạm vi replicas.
- Biết rõ version trước/sau.
- Không trộn profile thiếu samples hoặc khoảng deploy chuyển tiếp.

### 13.2. So CPU per request

Nếu traffic sau deploy cao gấp đôi, tổng CPU có thể tăng dù CPU/request giảm. Kết hợp metrics CPU và request rate để chuẩn hóa, thay vì chỉ so tỷ trọng Flame graph.

### 13.3. Đọc diff

Một số giao diện diff dùng màu/giá trị để biểu diễn tăng hoặc giảm relative weight. Kiểm tra legend và cách tính của profile comparison đang dùng. Không giả định màu đỏ/xanh có cùng ý nghĩa ở mọi UI.

### 13.4. Kiểm tra cả regression và trade-off

CPU có thể giảm nhưng allocations hoặc memory retained tăng. Nếu thay đổi tối ưu CPU, kiểm tra thêm memory, GC, latency và error rate.

## 14. CPU profile và các loại profile khác

| Profile type | Câu hỏi | Dùng khi |
| --- | --- | --- |
| CPU | CPU samples nằm ở call stacks nào? | CPU usage cao |
| Alloc objects/bytes | Hàm nào tạo nhiều allocations? | Allocation churn |
| In-use/heap | Memory nào còn được giữ? | Memory growth/leak suspicion |
| Goroutines/threads | Công việc đồng thời đang ở đâu? | Goroutine/thread growth |
| Mutex | Thời gian chờ lock nằm ở đâu? | Lock contention |
| Block/off-CPU | Thread/goroutine bị block ở đâu? | CPU thấp nhưng latency cao |

Tên profile types thay đổi theo runtime và profiler. Một profile type không tồn tại ở mọi ngôn ngữ.

### 14.1. Chọn theo triệu chứng

- CPU cao: bắt đầu với CPU profile.
- Memory tăng: xem allocation và in-use/heap.
- Goroutine tăng: xem goroutine profile.
- Lock contention: mutex/block profile.
- Request chậm nhưng CPU thấp: trace và block/off-CPU profile.

### 14.2. Không dùng CPU Flame graph để giải thích mọi latency

Nếu request chờ database 900 ms và chỉ chạy CPU 20 ms, CPU profile có thể cho thấy các hàm xử lý nhỏ nhưng không giải thích 900 ms chờ. Dùng trace để thấy span database và metrics dependency.

## 15. Symbolization: tên hàm có đáng tin không?

Flame graph chỉ hữu ích khi stack frames được diễn giải đủ tốt. Symbolization biến addresses/stack records thành function names và có thể cả file/line.

### 15.1. Điều kiện symbolization

- Binary/build tương ứng với profile.
- Debug symbols hoặc symbol tables phù hợp.
- Build ID/version được lưu và đối chiếu đúng.
- Runtime/language profiler hỗ trợ stack format.
- Inlining và compiler optimization được hiểu đúng.

### 15.2. Function bị inline

Compiler có thể inline function, khiến stack không hiển thị như source code ban đầu. Tên hàm/line mapping có thể thay đổi theo build flags.

### 15.3. Binary bị strip

Nếu symbols bị loại bỏ và không có symbol artifacts tương ứng, Flame graph có thể hiển thị addresses hoặc tên không đầy đủ. Lưu build artifacts theo quy trình bảo mật.

### 15.4. Không đọc source theo version sai

Một function name giống nhau có thể có implementation khác giữa releases. Đối chiếu build/version của profile với source commit chính xác.

## 16. Sampling, độ tin cậy và giới hạn

Profiling sampling là phương pháp thống kê. Profile hữu ích để ước lượng phân bổ CPU, nhưng không phải bản ghi từng instruction hoặc mọi lời gọi hàm.

### 16.1. Profile quá ngắn

Ít samples có thể khiến một function tình cờ xuất hiện rộng. Tăng thời gian thu thập hoặc lặp lại trên workload tương đương để kiểm tra tính ổn định.

### 16.2. Profile quá dài

Khoảng dài có thể trộn nhiều workload, traffic pattern, deploy versions và incident phases. Hot path ở thời điểm spike có thể bị làm loãng.

### 16.3. Sampling bias

Sampling interval, profiler implementation, runtime, CPU scheduling và cách tổng hợp có thể ảnh hưởng profile. Dùng profile như bằng chứng thống kê kết hợp metrics/benchmark.

### 16.4. Kiểm tra coverage

Xác minh pod/container thực sự được profiling, thời gian profile được ingest, có gaps không và profile labels có khớp metric labels. Một profile thiếu một replica không đại diện toàn service.

## 17. Liên kết Flame graph với metrics

Metrics giúp tìm thời điểm và phạm vi profile cần mở.

### 17.1. CPU cores

CPU cores cho biết tổng mức tiêu thụ. Profile chỉ ra phân bổ samples trong process/profile scope.

### 17.2. CPU throttling

Nếu container CPU throttling tăng, kiểm tra CPU limits, quota và node contention. Flame graph có thể cho biết app đang dùng CPU khi được schedule, nhưng không trực tiếp biểu diễn thời gian bị throttled.

### 17.3. CPU per request

CPU/request tăng có thể chỉ ra code regression ngay cả khi tổng CPU chưa tăng do traffic giảm. Kết hợp request rate và CPU counter trong cùng time window.

### 17.4. Correlate bằng time range

Chọn profile window trùng với metrics spike. Nếu profile UI dùng range khác timezone hoặc time precision, xác minh timestamp trước khi so.

## 18. Liên kết với logs

Logs cung cấp bối cảnh sự kiện:

- Deploy/version change.
- Feature flag được bật.
- Retry hoặc validation failure tăng.
- Batch job bắt đầu.
- Payload size thay đổi.
- Một dependency có lỗi.

### 18.1. Dùng logs để xác định mốc

Tìm log deploy hoặc event bắt đầu CPU spike. Sau đó lọc profile theo version/time range tương ứng.

### 18.2. Logs không chứng minh hot function

Log có thể nói endpoint được gọi nhiều hoặc retry tăng, nhưng không cho biết function nào tiêu thụ CPU. Flame graph và benchmark cần bổ sung bằng chứng.

### 18.3. Không đưa payload nhạy cảm vào profile labels

Dùng labels ổn định như service/version/namespace. Không gắn raw request body, access token hoặc user identifiers vào profile metadata.

## 19. Liên kết với traces

Trace giúp tìm request/span có latency cao và xác định code path/dependency context. Profile giúp biết CPU được dùng ở đâu trong process.

### 19.1. Trace time không phải CPU time

Span 1 giây có thể gồm 800 ms chờ database và 200 ms xử lý CPU. CPU profile có thể chỉ ghi nhận phần CPU work. Đừng so trực tiếp hai đại lượng như thể cùng đơn vị.

### 19.2. Chọn service và version chung

Dùng service, environment, version và time range tương thích giữa trace và profile. Trace ID có thể hỗ trợ điều hướng nếu integration được cấu hình, nhưng profile thường là dữ liệu tổng hợp theo một khoảng và labels.

### 19.3. Từ slow span tới profile

Nếu nhiều slow spans cùng thuộc checkout-api và xảy ra trong khoảng CPU tăng, lọc profile của service/pod tương ứng. Nếu chỉ một request có latency cao nhưng CPU thấp, tập trung vào dependency spans.

### 19.4. Correlation không tự chứng minh causal

CPU spike và slow traces cùng thời điểm có thể có chung nguyên nhân hoặc chỉ trùng nhau. Cần xem hot path, request volume, deployment và thử nghiệm xác nhận.

## 20. Một ca điều tra tích hợp

**Bối cảnh giả định:** sau deploy v2.8.1, checkout API tăng CPU và p95 latency.

| Tín hiệu | Trước deploy | Sau deploy |
| --- | ---: | ---: |
| CPU cores | 0,6 | 2,4 |
| Request rate | 450 req/s | 480 req/s |
| p95 latency | 180 ms | 420 ms |
| 5xx rate | 0,2% | 0,3% |

CPU tăng nhiều hơn traffic. Profile comparison cho thấy self CPU ở regex compilation và JSON normalization tăng. Logs cho thấy version mới bật một validation path. Traces cho thấy span validation tăng CPU-side duration nhưng database spans gần như không đổi.

### 20.1. Giả thuyết

Validation path mới compile regex và chuẩn hóa payload lặp lại cho mỗi request.

### 20.2. Bằng chứng cần có

- Metrics xác nhận CPU/request tăng trong cùng traffic scope.
- Profile CPU cho thấy self cost ở function liên quan tăng.
- Source version xác nhận function path được gọi nhiều hơn.
- Logs/deploy event xác định thời điểm thay đổi.
- Traces cho thấy thời gian ở app validation tăng, dependency wait không tăng tương ứng.

### 20.3. Thử nghiệm

Tối ưu regex/payload normalization trong branch test; chạy load test cùng request mix và so CPU/request, p95, allocations và errors.

### 20.4. Kết luận có giới hạn

Nếu profile mới giảm hot path và metrics cải thiện trong workload tương đương, bằng chứng ủng hộ giả thuyết. Vẫn theo dõi production sau deploy và xem các profile types khác nếu memory/GC thay đổi.

## 21. Khi Flame graph không cho câu trả lời

| Triệu chứng | Có thể cần xem |
| --- | --- |
| CPU thấp, latency cao | Distributed traces, block/off-CPU, dependency metrics |
| CPU cao nhưng profile rỗng | Profiler coverage, permissions, ingestion, profile type |
| Flame graph toàn runtime/kernel | eBPF/runtime symbols, profiler scope, build symbols |
| Function names không rõ | Symbolization, build ID, debug symbols |
| Chỉ một pod chậm | Pod-specific profile, traffic imbalance, node contention |
| Profile thay đổi lớn giữa lần đo | Sampling noise, workload không ổn định, range quá ngắn |
| CPU tăng nhưng CPU/request ổn định | Traffic increase hoặc concurrency |
| CPU/request tăng nhưng total CPU ổn định | Traffic giảm hoặc load mix thay đổi |
| Memory tăng, CPU profile bình thường | Allocation/in-use heap profiles |
| Lock wait cao, CPU thấp | Mutex/block profiles |

## 22. Hiệu năng và overhead của profiler

Profiler có thể tiêu thụ CPU, memory, network và storage. Continuous profiling được thiết kế để thu thập thường xuyên, nhưng overhead thực tế phụ thuộc runtime, sample rate, profile types, agent và workload.

### 22.1. Đo overhead

- So metrics CPU/memory khi profiler bật và tắt trong lab.
- Kiểm tra agent/collector resource usage.
- Xác minh sampling frequency và profile upload interval.
- Kiểm tra ingestion lag và dropped profiles.
- Không bật đồng thời nhiều profilers chồng lấn mà không đánh giá.

### 22.2. Chọn profile types cần thiết

Không thu thập tất cả profile types ở mức dày nhất nếu chưa có mục tiêu. CPU profiling liên tục có thể phù hợp; heap/mutex/block profiling có thể cần cấu hình riêng tùy runtime.

### 22.3. Giới hạn cardinality và retention

Profile labels cardinality cao làm tăng chi phí lưu trữ/index/query. Đặt retention theo yêu cầu điều tra và policy dữ liệu.

## 23. Bảo mật và dữ liệu nhạy cảm trong profiles

Profile thường chứa function names, package paths, module names, runtime symbols và labels. Một số integrations/custom labels có thể đưa metadata ứng dụng vào profile.

### 23.1. Không ghi secrets vào labels

Tránh token, passwords, raw URLs chứa query nhạy cảm, email, user IDs hoặc request payload.

### 23.2. Quyền truy cập profile data

Profile có thể tiết lộ kiến trúc và đường đi code. Cấp quyền theo service/team/environment, kiểm tra data source/backend authorization và audit theo năng lực deployment.

### 23.3. Symbol artifacts

Binary/debug symbols có thể chứa thông tin nội bộ. Lưu trữ và phân phối theo policy; không công khai profile/debug endpoints trên mạng không tin cậy.

### 23.4. pprof endpoint

Nếu ứng dụng expose pprof/debug endpoints, giới hạn network access và authentication theo thiết kế. Không public endpoint profiling chỉ để Grafana hoặc người dùng bất kỳ có thể truy cập.

## 24. Quy trình thao tác trong Grafana

1. Mở dashboard service và xác nhận CPU spike.
2. Chọn environment, service, namespace và pod.
3. Ghi version, request rate, CPU cores, throttling và time range.
4. Mở profile data source/Explore theo integration.
5. Chọn CPU profile type đúng runtime.
6. Chọn labels và time range trùng incident.
7. Xác minh profile samples/coverage.
8. Mở Flame graph.
9. Xem nhánh rộng, self cost và cumulative cost.
10. Zoom vào hot path, ghi function/stack/version.
11. Mở logs để xác định deploy/config/event.
12. Mở traces để phân biệt CPU work và dependency wait.
13. So profile với baseline hoặc pod bình thường.
14. Viết giả thuyết và cách thử nghiệm.
15. Sau thay đổi, so CPU/request, latency, errors và profile.
16. Ghi kết luận, bằng chứng và phần chưa xác minh.

## 25. Thực hành profile cục bộ với Go pprof

Go có package net/http/pprof và công cụ go tool pprof. Ví dụ trong lab có thể lấy CPU profile qua endpoint local được bảo vệ:

~~~bash
go tool pprof -http=127.0.0.1:8081 \
  'http://127.0.0.1:6060/debug/pprof/profile?seconds=30'
~~~

Đây là ví dụ chạy trong môi trường lab/local. Endpoint và port phụ thuộc ứng dụng; chỉ chạy khi đã cấu hình pprof và quyền truy cập phù hợp. Không mở endpoint debug công khai.

### 25.1. Xem top functions

~~~bash
go tool pprof -top cpu.prof
~~~

Output top có thể giúp nhận diện self/cumulative CPU trước khi mở đồ họa.

### 25.2. Đọc bằng UI

~~~bash
go tool pprof -http=127.0.0.1:8081 cpu.prof
~~~

Giao diện pprof có thể cung cấp graph/flame-like views tùy phiên bản/công cụ. Đây là phương pháp lab độc lập; pipeline production có thể gửi profiles tới Pyroscope để truy vấn trực tiếp trong Grafana.

## 26. Bài thực hành tổng hợp

**Mục tiêu:** từ một CPU spike giả lập, xác định hot path bằng profile, đưa ra giả thuyết và chứng minh thay đổi làm giảm CPU mà không phá hành vi.

**Điều kiện:** Grafana lab có dashboard metrics; Pyroscope hoặc profile data source tương thích; ứng dụng test có CPU profile (ví dụ Go pprof hoặc SDK/agent phù hợp); dữ liệu logs/traces giả lập nếu có. Không dùng production load hoặc debug endpoint không được cấp quyền.

### Phần A — Tạo tín hiệu phát hiện

1. Chuẩn bị metric CPU theo service/pod và request rate.
2. Tạo dashboard hiển thị CPU cores, CPU/request và p95 latency.
3. Ghi time range baseline khi workload bình thường.
4. Chạy workload test có kiểm soát để tạo CPU spike.
5. Xác nhận metric tăng và ghi chính xác pod/version.

### Phần B — Thu thập và đọc profile

6. Xác minh profiler đang hoạt động và profile được ingest.
7. Chọn đúng CPU profile type.
8. Lọc theo service, environment, version và pod.
9. Chọn time range trùng spike.
10. Kiểm tra sample count/coverage.
11. Mở Flame graph và xác định nhánh rộng.
12. So self cost với cumulative cost.
13. Ghi lại hot function, caller path và build version.

### Phần C — Tương quan signals

14. Mở logs và xác định deploy/config event.
15. Mở traces để xem app processing và dependency wait.
16. Xác minh CPU spike không chỉ do request rate tăng.
17. Kiểm tra throttling/CPU limit và replicas khác.
18. Viết giả thuyết nguyên nhân có thể kiểm chứng.

### Phần D — Tối ưu và so sánh

19. Thực hiện một thay đổi nhỏ trong ứng dụng test.
20. Chạy cùng workload/request mix trước và sau.
21. So CPU cores, CPU/request, p95, errors và allocations.
22. So profile trước/sau với cùng profile type và scope.
23. Xác minh hot path giảm và không có function mới trở thành bottleneck.
24. Ghi các trade-offs hoặc giới hạn còn lại.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng | Kết quả |
| --- | --- | --- |
| CPU signal | CPU cores và request rate cùng time range | PASS / FAIL / NOT TESTED |
| Scope | Service/pod/version xác định | PASS / FAIL / NOT TESTED |
| Profile ingestion | Profile data có trong khoảng điều tra | PASS / FAIL / NOT TESTED |
| Profile type | CPU profile được chọn đúng | PASS / FAIL / NOT TESTED |
| Coverage | Không thiếu pod/profile ngoài dự kiến | PASS / FAIL / NOT TESTED |
| Flame graph | Đọc đúng width/stack/self/cumulative | PASS / FAIL / NOT TESTED |
| Hot path | Function và caller path có bằng chứng | PASS / FAIL / NOT TESTED |
| Logs/traces | Deploy và dependency context được đối chiếu | PASS / FAIL / NOT TESTED |
| Hypothesis | Có thể kiểm chứng bằng thử nghiệm | PASS / FAIL / NOT TESTED |
| Before/after | Workload/time range tương đương | PASS / FAIL / NOT TESTED |
| Correctness | Errors/behavior không regression | PASS / FAIL / NOT TESTED |
| Overhead/security | Profiler scope và access được kiểm tra | PASS / FAIL / NOT TESTED |

## 27. Câu hỏi tự đánh giá

### Câu 1

CPU metric tăng từ 0,5 lên 2,5 cores. Flame graph cho biết điều gì mà metric không cho biết?

**Gợi ý:** Phân bổ CPU samples theo call stacks và function hot paths.

### Câu 2

Một frame rộng 40% có nghĩa toàn máy dùng 40% CPU không?

**Gợi ý:** Không. Nó phản ánh tỷ trọng samples/weight trong profile scope.

### Câu 3

Tại sao cumulative cost cao chưa đủ để kết luận function đó tự tiêu thụ CPU nhiều?

**Gợi ý:** Cumulative bao gồm descendants; cần xem self cost.

### Câu 4

Flame graph CPU có giải thích được request chờ database 900 ms không?

**Gợi ý:** Không đầy đủ; CPU profile ghi nhận on-CPU work, trace chỉ ra dependency wait.

### Câu 5

Vì sao không nên so profile trước/sau với traffic và thời lượng khác nhau?

**Gợi ý:** Khác workload/sample population có thể làm tỷ trọng thay đổi, không chứng minh tối ưu.

### Câu 6

Tại sao một profile có ít samples dễ dẫn tới kết luận sai?

**Gợi ý:** Sampling noise và workload ngắn có thể làm một function nổi bật tình cờ.

### Câu 7

Nếu function names hiển thị thành addresses, cần kiểm tra gì?

**Gợi ý:** Symbolization, binary/build ID và debug symbols.

### Câu 8

CPU profile khác allocation profile như thế nào?

**Gợi ý:** CPU profile cho biết nơi CPU samples được tiêu thụ; allocation profile cho biết nơi tạo allocations.

### Câu 9

Nếu chỉ một pod có CPU cao, nên mở profile nào trước?

**Gợi ý:** Profile lọc đúng pod/version, rồi so với replica bình thường.

### Câu 10

Sau tối ưu, Flame graph đẹp hơn nhưng CPU/request không giảm. Có thể kết luận thành công không?

**Gợi ý:** Chưa. Cần metrics/benchmark và kiểm tra profile scope, traffic, sample weight.

## 28. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng Flame graph thay CPU metrics | Không biết tổng CPU impact | Kết hợp CPU cores và CPU/request |
| Chọn nhầm profile type | Trả lời sai câu hỏi | Chọn CPU/heap/mutex theo triệu chứng |
| Trộn nhiều versions | Hot paths bị trộn | Lọc build/version |
| Aggregate mọi pods khi một pod là outlier | Loãng tín hiệu | Lọc pod rồi so replicas |
| Coi width là số lần gọi | Hiểu sai trọng số | Đọc sample weight và tooltip |
| Coi trục ngang là thời gian | Đọc sai thứ tự | Nhớ Flame graph không phải timeline |
| Chỉ nhìn cumulative cost | Tối ưu nhầm caller | Kiểm tra self cost |
| Cộng parent và child cumulative | Đếm CPU hai lần | Hiểu inclusive cost |
| Coi màu đỏ luôn là nóng | Hiểu sai visualization | Đọc legend/diff mode |
| Dùng CPU profile để tìm I/O wait | Không thấy nguyên nhân latency | Dùng traces/block/off-CPU |
| Profile quá ngắn | Sampling noise | Tăng duration/lặp lại |
| Profile quá dài | Trộn workload/deploy phases | Thu hẹp time range |
| Symbolization sai version | Đọc nhầm source | Đối chiếu build ID/artifacts |
| Profile thiếu replicas | Kết luận không đại diện | Kiểm tra coverage |
| So trước/sau khác traffic | Diff không công bằng | Cùng workload hoặc chuẩn hóa CPU/request |
| Bỏ qua CPU throttling | Bỏ sót quota contention | Xem cgroup/Kubernetes metrics |
| Expose pprof public | Lộ thông tin/attack surface | Bảo vệ endpoint và network |
| Labels chứa request/user IDs | Cardinality và privacy risk | Dùng labels ổn định |
| Không đo profiler overhead | Tạo tải phụ | Benchmark profiler trong lab |
| Kết luận chỉ từ một frame | Thiếu causal evidence | Kết hợp metrics/logs/traces và thử nghiệm |

## 29. Checklist trước khi kết luận điều tra

- [ ] CPU metric tăng được xác nhận và có đơn vị/denominator rõ.
- [ ] Service, environment, pod, container và version đã xác định.
- [ ] Request rate/traffic mix được đối chiếu.
- [ ] CPU throttling/limits được kiểm tra khi phù hợp.
- [ ] Profile type là CPU.
- [ ] Profile time range khớp incident window.
- [ ] Profile ingestion và coverage được xác minh.
- [ ] Sample count/weight đủ để diễn giải.
- [ ] Flame graph được đọc đúng width và stack depth.
- [ ] Self cost và cumulative cost được phân biệt.
- [ ] Hot function và caller path được ghi lại.
- [ ] Source/build ID/symbolization đúng version.
- [ ] Logs xác định deploy/config/event liên quan.
- [ ] Traces phân biệt app CPU work và dependency wait.
- [ ] Profile comparison dùng scope/workload tương đương.
- [ ] CPU/request và latency được đo trước/sau.
- [ ] Correctness, errors và memory trade-offs được kiểm tra.
- [ ] Profiler overhead và data access được xem xét.
- [ ] Không đưa secrets/PII vào labels hoặc profile metadata.
- [ ] Kết luận có bằng chứng và giới hạn rõ ràng.

## 30. Tài liệu tham khảo

- [Grafana Pyroscope documentation](https://grafana.com/docs/pyroscope/latest/) — continuous profiling, data sources và profile analysis.
- [Grafana Pyroscope: View and analyze profile data](https://grafana.com/docs/pyroscope/latest/view-and-analyze-profile-data/) — xem và điều tra profile.
- [Grafana: Pyroscope data source](https://grafana.com/docs/grafana/latest/datasources/grafana-pyroscope-data-source/) — kết nối profile data trong Grafana.
- [Grafana Pyroscope: Profile types](https://grafana.com/docs/pyroscope/latest/configure-server/about-profile-types/) — các loại profile và sample types.
- [Go diagnostics](https://go.dev/doc/diagnostics) — profiling và chẩn đoán ứng dụng Go.
- [Go net/http/pprof](https://pkg.go.dev/net/http/pprof) — endpoint pprof trong Go.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, aggregation và hàm truy vấn metrics.
- [OpenTelemetry: Profiling](https://opentelemetry.io/docs/specs/semconv/profiles/) — semantic conventions liên quan profiling khi triển khai hỗ trợ.

Tên menu, profile types, selector labels, diff behavior và khả năng tích hợp có thể thay đổi theo Grafana/Pyroscope version, runtime và profiler. Các query, metrics và function names trong bài là ví dụ minh họa; xác minh schema và phiên bản thực tế trước khi áp dụng production.

## 31. Ghi nhớ

**Metrics cho biết CPU tăng ở đâu và khi nào; CPU Flame graph cho biết samples được tiêu thụ trong call stacks nào.** Hãy bắt đầu từ CPU cores, CPU/request, traffic và time range; sau đó lọc đúng service, pod, version và CPU profile type. Đọc chiều rộng theo sample weight, phân biệt self cost với cumulative cost, rồi theo hot path tới function có thể kiểm chứng.

Flame graph không phải timeline, không trực tiếp biểu diễn CPU percentage và không giải thích mọi loại latency. Khi request chờ dependency, dùng traces; khi memory tăng, chọn allocation/in-use profiles; khi lock/block xảy ra, dùng profile type phù hợp. So sánh trước/sau cần cùng workload, scope và thời lượng, đồng thời kiểm tra CPU/request, latency, errors và overhead.

Một kết luận tốt phải nối được **metric spike → profile hot path → logs/traces và code version → giả thuyết → thử nghiệm → metrics/profile sau thay đổi**. Ghi rõ sample coverage, symbolization, điều kiện so sánh và giới hạn. Flame graph là bằng chứng mạnh về phân bổ CPU khi profile được thu thập đúng, nhưng nguyên nhân chỉ được xác nhận sau khi giả thuyết vượt qua thử nghiệm có kiểm soát.
