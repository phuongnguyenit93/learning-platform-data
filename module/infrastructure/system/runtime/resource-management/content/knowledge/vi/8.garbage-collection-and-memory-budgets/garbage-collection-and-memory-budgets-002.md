# Lựa chọn collector theo JDK, tải và mục tiêu vận hành

Garbage collector (GC) ảnh hưởng trực tiếp tới độ trễ, thông lượng, CPU và bộ nhớ mà một ứng dụng Java cần. Một collector có thể giữ pause ngắn nhưng sử dụng thêm CPU để làm việc concurrent; collector khác có thể đạt throughput cao nhưng dừng application thread lâu hơn ở các chu kỳ thu hồi. Vì vậy, không có collector tốt nhất cho mọi ứng dụng. Cần chọn dựa trên phiên bản JDK và bản phân phối đang chạy, đặc điểm workload, mục tiêu latency/throughput và ngân sách CPU/memory của JVM hoặc container.

Việc chọn collector là một quyết định vận hành có thể kiểm chứng. Trước tiên hãy đo allocation rate, live set, kích thước heap, thời gian sống của object, CPU quota, memory limit và latency p95/p99. Sau đó chọn một collector phù hợp làm baseline, chạy cùng workload trên các lựa chọn khả dụng và so sánh kết quả. Tên collector hoặc một thông số pause riêng lẻ không thể thay thế phép đo trong môi trường triển khai thực tế.

## 1. GC tác động tới runtime như thế nào?

Java heap chứa phần lớn object do ứng dụng tạo ra. Khi object không còn reachable từ GC roots, GC có thể thu hồi vùng nhớ của chúng. Tùy thuật toán, collector có thể đánh dấu object sống, sao chép/di chuyển object, compact vùng nhớ hoặc thực hiện một phần công việc đồng thời với application thread.

Hai khái niệm quan trọng khi chọn GC:

- **Stop-the-world (STW):** một số pha GC tạm dừng application thread. Trong thời gian pause, request đang chạy có thể bị gián đoạn; pause dài hoặc thường xuyên ảnh hưởng latency.
- **Concurrent GC:** collector thực hiện một phần công việc trong khi application thread vẫn chạy. Cách này có thể giảm thời gian pause nhưng GC thread cạnh tranh CPU và băng thông bộ nhớ với ứng dụng.

Một collector có thể kết hợp cả hai. “Concurrent” không có nghĩa là không có pause; “low pause” cũng không có nghĩa là không tiêu thụ CPU. Khi đánh giá, cần xem ít nhất:

- Pause duration và tần suất pause.
- Tổng CPU time hoặc CPU share của GC.
- Throughput và CPU time trên mỗi request/job.
- Allocation rate, live set và heap occupancy sau GC.
- RSS/container memory, direct memory và native headroom.
- Tỷ lệ timeout, latency p95/p99 và hành vi khi tải tăng.

## 2. Những yếu tố phải xác định trước khi chọn

### 2.1. Phiên bản JDK và bản phân phối

Collector khả dụng phụ thuộc JDK, nhà cung cấp (vendor), hệ điều hành, kiến trúc và cách JVM được build. Không nên lấy một lệnh JVM trên máy phát triển rồi mặc định rằng mọi production image đều hỗ trợ cùng collector.

Trước khi thử nghiệm, ghi lại:

- Phiên bản runtime đầy đủ, ví dụ output của `java -version`.
- Nhà cung cấp và loại build JDK.
- Hệ điều hành, kiến trúc CPU và cách chạy (bare metal, VM, container).
- Các tùy chọn JVM hiện tại, đặc biệt `-Xms`, `-Xmx` và cờ GC.
- Collector thực sự được JVM khởi tạo sau khi áp dụng ergonomics và cấu hình.

Trong các bản HotSpot phổ biến, G1 là collector mặc định cho cấu hình server từ JDK 9. Tuy nhiên, mặc định thực tế còn phụ thuộc ergonomics, cấu hình, phiên bản và bản phân phối. Không nên suy ra collector đang dùng chỉ từ việc ứng dụng không truyền cờ GC.

Serial, Parallel và G1 có mặt trong các bản HotSpot phổ biến. ZGC đã trở thành tính năng production từ JDK 15; Generational ZGC được bổ sung từ JDK 21 và cách chọn/chế độ mặc định thay đổi theo các bản JDK tiếp theo. Shenandoah có trong một số bản build/vendor nhưng không được cung cấp đồng nhất ở mọi JDK. Luôn xác nhận tài liệu của đúng runtime đang triển khai.

### 2.2. Đặc điểm workload

Đo workload đại diện trước khi chọn:

| Đặc điểm | Câu hỏi cần trả lời |
|---|---|
| Allocation rate | Ứng dụng tạo bao nhiêu MiB object mỗi giây? Có burst không? |
| Live set | Sau các chu kỳ GC phù hợp, còn bao nhiêu object được giữ? |
| Object lifetime | Phần lớn object chết nhanh hay tồn tại lâu? |
| Object size | Có nhiều array/object lớn hoặc allocation đặc biệt không? |
| Heap size | Heap thực tế và `-Xmx` dự kiến là bao nhiêu? |
| Concurrency | Có bao nhiêu request, worker hoặc consumer đang hoạt động đồng thời? |
| Workload pattern | Tải tương đối ổn định, burst, batch, streaming hay có giờ cao điểm? |
| Latency | Mục tiêu p95/p99 và pause tối đa chấp nhận được là gì? |
| Throughput | Số request/job mỗi giây cần đạt là bao nhiêu? |

### 2.3. Giới hạn CPU và bộ nhớ

Collector concurrent có thể cần thêm CPU để đánh dấu, di chuyển hoặc compact object trong khi ứng dụng vẫn chạy. Nếu container chỉ có ít vCPU hoặc thường xuyên bị throttling, phần CPU dành cho GC có thể cạnh tranh trực tiếp với request. Ngược lại, collector ưu tiên throughput có thể dùng nhiều GC worker trong pha STW và tạo ra các đợt CPU burst.

Memory limit cũng quan trọng. Một số collector cần thêm vùng nhớ hoặc metadata để thực hiện công việc concurrent; lượng native memory và headroom thay đổi theo collector, heap, JDK và workload. Nếu `-Xmx` đã chiếm gần hết memory limit, process có thể bị OOM kill dù heap chưa đầy.

## 3. So sánh các collector thường gặp

| Collector | Định hướng chính | Đặc điểm pause | Điểm cần cân nhắc |
|---|---|---|---|
| Serial GC | Đơn giản, workload nhỏ hoặc ít CPU | GC thực hiện chủ yếu trên một thread; pause có thể dài khi heap/tập dữ liệu tăng | Overhead nền thấp, nhưng khó đáp ứng heap lớn hoặc latency chặt |
| Parallel GC | Throughput | Các pha thu hồi chính STW nhưng dùng nhiều GC worker song song | Có thể đạt throughput cao; pause và biến động latency có thể lớn |
| G1 GC | Cân bằng throughput và pause trên heap vừa/lớn | Kết hợp concurrent marking với các pha evacuation STW | Có pause; mục tiêu pause là soft goal và cần tuning theo workload |
| ZGC | Latency thấp, heap lớn hoặc yêu cầu pause rất ngắn | Phần lớn công việc chính diễn ra concurrent; pause thường rất ngắn | Có thể cần thêm CPU và memory headroom; phải kiểm tra build/JDK |
| Shenandoah | Latency thấp với concurrent compaction | Phần lớn công việc thu hồi/compact diễn ra concurrent, vẫn có một số pause | Availability và hỗ trợ phụ thuộc bản build/vendor; cần benchmark |

Các mô tả trên là định hướng, không phải cam kết hiệu năng. Kết quả phụ thuộc JDK, collector mode, heap, live set, allocation pattern, CPU quota và cấu hình cụ thể.

### 3.1. Serial GC

Serial GC thực hiện công việc GC chủ yếu bằng một thread. Cách này giảm overhead do quản lý nhiều GC worker và có thể phù hợp với ứng dụng nhỏ, heap nhỏ, tiến trình chạy trên một CPU hoặc chương trình ngắn hạn.

Ưu điểm thường gặp:

- Cấu trúc đơn giản, footprint và hoạt động nền thấp.
- Có thể hợp lý cho command-line tool hoặc service rất nhỏ với heap hạn chế.
- Dễ dùng làm baseline cho môi trường ít tài nguyên.

Hạn chế:

- GC không tận dụng nhiều core để xử lý song song.
- Khi heap hoặc live set lớn, pause có thể kéo dài.
- Thường không phù hợp với service có throughput cao hoặc yêu cầu latency chặt.

Ví dụ chọn collector:

```bash
java -XX:+UseSerialGC -Xms128m -Xmx512m -jar small-tool.jar
```

Các giá trị heap chỉ minh họa cú pháp. Cần đo ứng dụng thực tế và xác nhận memory limit trước khi sử dụng.

### 3.2. Parallel GC

Parallel GC (còn gọi throughput collector) dùng nhiều GC worker để thực hiện các pha thu hồi chính. Nó thường phù hợp với workload ưu tiên tổng công việc hoàn tất trong một đơn vị thời gian, chẳng hạn batch, xử lý nền hoặc service có pause tolerance rộng hơn.

Ưu điểm:

- Tận dụng nhiều core trong các pha GC song song.
- Có thể đạt throughput tốt khi CPU còn đủ năng lực.
- Là lựa chọn đáng benchmark cho batch hoặc workload xử lý nhiều dữ liệu.

Hạn chế:

- Các pha GC chính STW, nên request có thể bị dừng trong lúc thu hồi.
- Pause có thể tăng khi heap/live set lớn hoặc allocation burst.
- Nếu CPU quota thấp, GC worker và application thread có thể tranh chấp năng lực CPU.

Ví dụ:

```bash
java -XX:+UseParallelGC -Xms2g -Xmx2g -jar batch-worker.jar
```

Không chọn Parallel chỉ vì muốn “dùng hết CPU”. Hãy xác nhận throughput cải thiện và pause vẫn nằm trong giới hạn chấp nhận được.

### 3.3. G1 GC

G1 (Garbage-First) chia heap thành các region và ưu tiên thu hồi những vùng có thể giải phóng nhiều bộ nhớ với chi phí phù hợp. G1 kết hợp các pha concurrent marking với các pha evacuation STW. Nó được thiết kế để cân bằng throughput và pause, đặc biệt trên heap vừa và lớn.

Ưu điểm:

- Có thể thu hồi theo từng nhóm region thay vì phải compact toàn heap trong mỗi chu kỳ.
- Hỗ trợ mục tiêu pause để JVM điều chỉnh lượng công việc trong một số chu kỳ.
- Là baseline phổ biến cho nhiều ứng dụng server HotSpot.

Hạn chế và điểm cần theo dõi:

- Pause vẫn xảy ra; `MaxGCPauseMillis` là mục tiêu mềm, không phải SLA hoặc giới hạn cứng.
- Nếu đặt mục tiêu pause quá thấp, G1 có thể phải thực hiện nhiều chu kỳ/thu hồi nhỏ hơn, ảnh hưởng throughput hoặc làm thay đổi occupancy.
- Object rất lớn có thể được xử lý theo cơ chế humongous region; allocation lớn liên tục có thể gây áp lực lên khả năng bố trí vùng nhớ.
- Cần xem evacuation failure, humongous allocation, mixed GC và xu hướng old-generation occupancy trong log khi có dấu hiệu bất thường.

Ví dụ:

```bash
java -XX:+UseG1GC -Xms2g -Xmx2g -XX:MaxGCPauseMillis=200 -jar service.jar
```

`200` ms chỉ là giá trị minh họa cho pause target, không phải cam kết mọi pause sẽ ngắn hơn 200 ms. Chọn mục tiêu dựa trên SLO và kết quả load test.

### 3.4. ZGC

ZGC là collector hướng tới latency thấp, thực hiện phần lớn công việc quan trọng như marking và relocation đồng thời với application thread. Các pha STW được giữ rất ngắn trong thiết kế của collector. ZGC thường đáng thử khi ứng dụng có heap lớn hoặc yêu cầu p99 latency nhạy với pause GC.

Ưu điểm:

- Pause thường rất ngắn so với collector STW truyền thống.
- Có thể xử lý heap lớn trong khi giữ thời gian dừng thấp.
- Generational ZGC tận dụng khác biệt vòng đời object để xử lý object trẻ và object lâu sống hiệu quả hơn trong các workload phù hợp.

Điểm cần cân nhắc:

- Concurrent work dùng CPU trong khi ứng dụng vẫn chạy; CPU quota thấp có thể làm giảm năng lực dành cho nghiệp vụ.
- Cần headroom bộ nhớ phù hợp cho hoạt động collector và native/runtime.
- Hiệu quả phụ thuộc allocation rate, live set, kích thước heap, JDK và chế độ ZGC đang dùng.
- Generational và non-generational mode có lịch sử hỗ trợ khác nhau theo JDK; không sao chép cờ từ hướng dẫn của phiên bản khác.

Ví dụ chọn ZGC trên runtime hỗ trợ:

```bash
java -XX:+UseZGC -Xms4g -Xmx4g -jar latency-sensitive-service.jar
```

Trước khi triển khai, xác nhận JDK hỗ trợ mode mong muốn và đo CPU, RSS, pause, throughput cùng p99. Pause ngắn hơn không đảm bảo tổng chi phí vận hành thấp hơn.

### 3.5. Shenandoah

Shenandoah là collector low-pause sử dụng các kỹ thuật concurrent để đánh dấu và compact heap trong khi application thread tiếp tục chạy. Nó có thể phù hợp với workload nhạy latency và heap lớn, nếu bản JDK/vendor đang triển khai hỗ trợ.

Ưu điểm:

- Hướng tới giảm pause bằng cách chuyển nhiều công việc thu hồi/compact sang pha concurrent.
- Có thể phù hợp với service có mục tiêu latency chặt và workload đủ lớn để hưởng lợi từ concurrent collection.

Điểm cần cân nhắc:

- Concurrent work tiêu thụ CPU và có thể làm tăng cạnh tranh với ứng dụng.
- Cần đo memory headroom và hành vi khi allocation rate cao.
- Không phải mọi bản phân phối JDK đều bật hoặc đóng gói Shenandoah.
- Khả năng tương thích, cờ cấu hình và đặc điểm phiên bản phải được kiểm tra theo vendor/JDK cụ thể.

Nếu runtime hỗ trợ, có thể thử:

```bash
java -XX:+UseShenandoahGC -Xms4g -Xmx4g -jar latency-sensitive-service.jar
```

Nếu JVM báo không nhận diện hoặc không hỗ trợ cờ, không cố ép cấu hình trên build đó. Hãy dùng bản phân phối có hỗ trợ đã được phê duyệt hoặc benchmark một collector khác có sẵn.

### 3.6. Epsilon GC và các lựa chọn đặc biệt

Epsilon là collector không thu hồi bộ nhớ. Nó có thể hữu ích cho benchmark, kiểm thử hành vi allocation hoặc tiến trình rất ngắn có ngân sách heap được tính trước. Khi heap cạn, ứng dụng sẽ không có GC để lấy lại vùng nhớ và có thể kết thúc bằng `OutOfMemoryError`.

Epsilon không phải lựa chọn thông thường cho service chạy lâu dài. Chỉ dùng trong môi trường kiểm soát với mục tiêu rõ ràng, giới hạn heap và thời gian chạy xác định.

CMS là ví dụ về collector cũ đã bị loại khỏi các bản JDK mới (CMS bị loại bỏ từ JDK 14). Không nên sao chép cấu hình CMS từ tài liệu hoặc ứng dụng cũ sang runtime hiện đại.

## 4. Chọn collector theo mục tiêu vận hành

Có thể bắt đầu bằng ma trận định hướng sau, sau đó kiểm chứng bằng benchmark:

| Mục tiêu/workload | Collector nên đưa vào thử nghiệm | Điều kiện cần xác nhận |
|---|---|---|
| CLI nhỏ, heap nhỏ, ít core | Serial | Thời gian chạy ngắn, pause không ảnh hưởng trải nghiệm |
| Batch ưu tiên throughput, pause chấp nhận được | Parallel | CPU đủ core; tổng thời gian batch tốt hơn và pause không phá deadline |
| Service server cân bằng latency và throughput | G1 | Pause p95/p99, GC CPU và heap occupancy đáp ứng SLO |
| Service latency-sensitive, heap lớn | ZGC hoặc Shenandoah nếu được hỗ trợ | CPU headroom, native memory, p99 và throughput vẫn đạt |
| Workload allocation cao, nhiều object ngắn hạn | G1/Parallel làm baseline; thử collector concurrent khi mục tiêu latency yêu cầu | Allocation rate, young collection, GC CPU và pause |
| Workload live set lớn | Benchmark G1/ZGC/Shenandoah tùy JDK và mục tiêu | Heap headroom, thời gian marking/relocation, RSS và CPU |

Ma trận không phải luật chọn tự động. Ví dụ, một batch có deadline latency chặt vẫn có thể cần collector low-pause; một service nhỏ chạy trên một vCPU có thể không đủ CPU để hưởng lợi từ collector concurrent. Hãy chọn theo SLO thực tế, không theo tên loại ứng dụng.

### 4.1. Nếu ưu tiên throughput

Đo tổng số request/job hoàn tất trong một khoảng thời gian, CPU time trên mỗi đơn vị công việc và thời gian pause. Parallel có thể là lựa chọn tốt khi CPU còn dư và pause chấp nhận được. G1 cũng có thể đạt throughput phù hợp nếu workload cân bằng. Không nên chỉ nhìn CPU utilization cao là tốt; cần xác nhận throughput thực sự tăng và error/latency không vượt ngưỡng.

### 4.2. Nếu ưu tiên latency p99

Đo phân bố pause và tương quan giữa GC event với request latency. G1 có thể đáp ứng nhiều ứng dụng server thông thường nếu heap và allocation được kiểm soát. Nếu pause GC là nguyên nhân chính khiến p99 vượt SLO, benchmark ZGC hoặc Shenandoah trên JDK/build hỗ trợ. Đồng thời xác nhận phần chờ I/O, lock hoặc CPU throttling không phải nguyên nhân lớn hơn.

### 4.3. Nếu CPU quota hạn chế

Collector concurrent có thể làm ứng dụng thiếu CPU cho request. Với quota nhỏ, cần benchmark tổng CPU seconds/request và p99, không chỉ pause. Một collector tạo pause ngắn hơn nhưng chiếm thêm CPU có thể làm throughput giảm. Theo dõi CPU throttling và số thread runnable khi so sánh.

### 4.4. Nếu memory limit chặt

Tính tổng heap, native memory và headroom trước khi chọn. Collector cần thêm native structures hoặc vùng trống để thực hiện concurrent work có thể không phù hợp nếu container gần chạm memory limit. Theo dõi RSS/container working set, direct buffer, metaspace, code cache và thread stack cùng heap.

## 5. Ngân sách bộ nhớ phải tính cả collector

Không đặt `-Xmx` bằng toàn bộ memory limit của container. Process Java còn dùng bộ nhớ cho:

- Metaspace và class metadata.
- Code cache và JIT compiler.
- Thread stack.
- Direct/off-heap buffer.
- Native memory của JVM và thư viện JNI.
- Cấu trúc nội bộ, metadata và vùng làm việc của collector.
- Agent, profiler, TLS/compression và các thư viện native khác.
- Khoảng dự phòng cho biến động tải và sai số đo.

Có thể dùng mô hình lập ngân sách:

\[
M_{limit} \geq M_{heap} + M_{native} + M_{headroom}
\]

Trong đó `M_native` bao gồm các nhóm native nêu trên, kể cả phần liên quan tới GC; `M_headroom` là phần dự phòng. Đây là mô hình hoạch định, không phải phép cộng trực tiếp mọi metric vì một số số liệu committed/reserved có thể chồng lấp hoặc không resident. Khi xác nhận trong container, dùng RSS/working set và metric memory của nền tảng.

Hai collector có cùng `-Xmx` vẫn có thể có RSS và CPU khác nhau. Vì vậy, benchmark phải ghi cả heap occupancy lẫn memory của toàn process/container.

## 6. Quy trình chọn và kiểm chứng collector

### Bước 1: Ghi baseline của runtime hiện tại

Thu thập:

- `java -version`, vendor, OS/architecture và cấu hình JVM.
- Collector đang hoạt động, `-Xms`, `-Xmx` và các cờ GC liên quan.
- CPU quota/limit, memory limit và số instance.
- Throughput, p50/p95/p99, timeout/error rate.
- Allocation rate, heap after GC, live set ước lượng và GC pause.
- GC CPU, process CPU, throttling và RSS/container memory.

### Bước 2: Xác định bottleneck có liên quan tới GC

Đối chiếu thời điểm GC với latency spike. Nếu p99 cao nhưng không trùng GC pause, điều tra thêm I/O, lock, queue, scheduler và dependency. Nếu GC CPU cao nhưng pause ngắn, concurrent work có thể đang cạnh tranh CPU. Nếu post-GC occupancy tăng dần, kiểm tra retention/live set trước khi chỉ đổi collector.

### Bước 3: Chọn các collector khả dụng

Chỉ đưa vào thử nghiệm collector được hỗ trợ trên đúng JDK/vendor. Dùng một collector baseline và một lựa chọn thay thế có lý do rõ ràng. Tránh thay đồng thời JDK, heap size, GC flags và ứng dụng vì sẽ khó biết yếu tố nào tạo ra kết quả.

### Bước 4: Chạy cùng workload

Giữ tương đương:

- Build ứng dụng và dữ liệu đầu vào.
- Throughput mục tiêu, concurrency và thời gian warm-up.
- CPU/memory limit và số instance.
- `-Xms`/`-Xmx` nếu mục tiêu là so sánh collector thuần túy.
- Thời lượng đo đủ dài để bao gồm nhiều chu kỳ GC và các giai đoạn tải đại diện.

Sau khi so sánh collector với cùng heap, có thể thực hiện vòng tuning riêng cho collector được chọn. Tách hai giai đoạn giúp phân biệt lợi ích của thuật toán với lợi ích do thay đổi heap hoặc tham số.

### Bước 5: Đọc GC log và metric

Với HotSpot JDK 9 trở lên, có thể bật unified GC logging:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

Với JDK 8, tùy chọn GC logging khác; dùng cú pháp tương ứng với runtime đó. Khi đọc log, xem loại chu kỳ, pause duration, heap trước/sau, thời gian các pha, concurrent cycle và dấu hiệu allocation stall hoặc failure nếu collector ghi nhận.

Kết hợp log với metric:

| Metric | Mục đích |
|---|---|
| GC pause p50/p95/p99/max | Đánh giá tác động dừng application thread |
| GC frequency | Biết collector chạy thường xuyên đến mức nào |
| GC CPU time/share | Đánh giá CPU dành cho GC |
| Allocation rate | Xác định áp lực tạo object |
| Heap after GC/live set | Đánh giá dữ liệu còn được giữ |
| RSS/container memory | Kiểm tra native overhead và headroom |
| CPU throttling | Xác định quota có làm chậm application/GC không |
| Throughput và p95/p99 request | Đánh giá mục tiêu dịch vụ |

### Bước 6: Chọn theo SLO và tổng chi phí

Chọn collector đáp ứng latency/throughput mục tiêu trong giới hạn CPU/memory. Nếu hai lựa chọn cùng đạt SLO, cân nhắc CPU seconds/request, RSS, độ ổn định, độ phức tạp vận hành và khả năng hỗ trợ của JDK/vendor. Một collector có pause thấp hơn nhưng dùng nhiều CPU hoặc native memory hơn có thể làm tổng chi phí cao hơn.

### Bước 7: Triển khai có kiểm soát và theo dõi

Triển khai thử trên một phần tải hoặc môi trường canary. Theo dõi GC log, CPU, RSS, p99, timeout và OOM. Có tiêu chí rollback rõ ràng nếu SLO suy giảm hoặc memory headroom không đủ. Sau khi đổi JDK hoặc base image, xác nhận lại collector thực tế và benchmark vì default/ergonomics có thể thay đổi.

## 7. Ví dụ lựa chọn theo ba tình huống

### Tình huống A: API server ưu tiên latency p99

Service chạy trên container nhiều vCPU, heap vài GiB, tải ổn định nhưng p99 tăng theo các pause G1. Trace xác nhận phần lớn request chậm trùng thời điểm GC pause. Nhóm vận hành giữ G1 làm baseline, sau đó benchmark ZGC hoặc Shenandoah nếu runtime hỗ trợ.

So sánh không chỉ pause mà còn CPU share của GC, throughput, RSS và memory headroom. Nếu collector concurrent giảm pause nhưng CPU throttling tăng, cần kiểm tra quota hoặc tổng CPU cost trước khi chọn. Nếu latency chủ yếu do database, đổi collector sẽ không xử lý được nguyên nhân chính.

### Tình huống B: Batch xử lý dữ liệu lớn

Batch chạy theo lịch, có deadline tổng vài chục phút và có thể chấp nhận pause dài hơn API tương tác. Mục tiêu là hoàn tất nhiều record nhất trong giới hạn CPU và memory. Parallel GC là ứng viên nên thử cùng G1; đo tổng thời gian batch, throughput, GC CPU và pause.

Nếu Parallel đạt throughput tốt hơn mà deadline vẫn an toàn, nó có thể phù hợp. Nếu pause làm kéo dài batch hoặc ảnh hưởng tác vụ khác trên node, G1 hoặc collector khác có thể cho kết quả tốt hơn.

### Tình huống C: Tiến trình nhỏ chạy trên một core

Một CLI xử lý file nhỏ, heap dưới vài trăm MiB và chỉ chạy trong thời gian ngắn. Serial GC có thể giảm overhead không cần thiết. Tuy nhiên, nếu file lớn hoặc live set tăng, cần đo thời gian hoàn tất và memory trước khi áp dụng.

Ba tình huống cho thấy cùng một workload không thể chọn GC chỉ từ tên “API”, “batch” hoặc “CLI”. CPU, memory, dữ liệu và SLO mới quyết định lựa chọn phù hợp.

## 8. Các sai lầm khi lựa chọn và tuning

- **Chọn collector theo một bảng xếp hạng chung.** Kết quả phụ thuộc JDK, heap, CPU, allocation và workload.
- **Cho rằng concurrent GC không có pause.** ZGC và Shenandoah vẫn có một số pha STW; cần đọc pause distribution thực tế.
- **Chỉ so sánh pause time.** Bỏ qua GC CPU, throughput, RSS và native headroom có thể dẫn tới lựa chọn không phù hợp.
- **Đặt pause target như SLA cứng.** Mục tiêu pause của G1 là soft goal; JVM không bảo đảm mọi pause nằm dưới giá trị đó.
- **Dùng cùng cấu hình trên mọi JDK/vendor.** Availability, default và cờ cấu hình có thể khác theo build/phiên bản.
- **Đặt `-Xmx` sát memory limit.** Native memory và hoạt động collector có thể khiến process vượt giới hạn container.
- **Tăng GC worker theo cảm tính.** Quá nhiều worker có thể làm CPU contention và throttling tăng.
- **Đổi nhiều tham số cùng lúc.** Khó xác định collector hay tham số nào tạo ra thay đổi.
- **Đổi collector để xử lý memory leak.** Collector không thu hồi object còn reachable; phải xử lý retention trước.
- **Benchmark khi tải không tương đương.** Khác throughput, warm-up hoặc dữ liệu làm kết quả mất ý nghĩa.
- **Bỏ qua collector sau khi nâng JDK.** Default và ergonomics có thể thay đổi; cần xác nhận lại sau upgrade.

## 9. Checklist trước khi chốt collector

- [ ] Đã ghi phiên bản JDK, vendor, OS/architecture và collector thực tế.
- [ ] Đã xác nhận collector được hỗ trợ trên production build.
- [ ] Đã đo allocation rate, live set, heap size và object lifetime.
- [ ] Đã xác định mục tiêu throughput, latency p95/p99 và pause tolerance.
- [ ] Đã biết CPU quota, throttling, memory limit và native headroom.
- [ ] Đã phân biệt GC pause với CPU time/concurrent work của GC.
- [ ] Đã so sánh ít nhất baseline với lựa chọn thay thế có lý do.
- [ ] Đã chạy cùng workload, dữ liệu, concurrency, warm-up và giới hạn tài nguyên.
- [ ] Đã xem GC log, heap after GC, GC CPU, RSS và service latency.
- [ ] Đã kiểm tra OOM, allocation stall, failure và hành vi khi burst.
- [ ] Đã có tiêu chí canary/rollback và theo dõi sau khi triển khai.

Lựa chọn collector là cân bằng giữa pause, throughput, CPU và bộ nhớ trong một runtime cụ thể. Hãy bắt đầu từ JDK/vendor đang chạy và workload đo được, xác định mục tiêu dịch vụ cùng giới hạn container, sau đó benchmark các collector khả dụng với điều kiện tương đương. Chỉ chốt khi GC pause, GC CPU, throughput, latency và RSS cùng nằm trong ngân sách; khi nâng JDK hoặc thay đổi tải, cần xác nhận lại lựa chọn bằng số liệu mới.
