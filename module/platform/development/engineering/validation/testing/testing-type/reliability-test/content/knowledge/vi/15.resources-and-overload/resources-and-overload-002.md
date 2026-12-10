# Thiếu RAM, swap và giới hạn bộ nhớ container

Một dịch vụ có thể chạy ổn định khi tải thấp nhưng suy giảm sau khi số request đồng thời tăng, cache được làm nóng hoặc một batch xử lý dữ liệu lớn bắt đầu. Bộ nhớ tiến trình tăng dần, hệ điều hành phải thu hồi page cache, swap bắt đầu hoạt động, thời gian garbage collection kéo dài hoặc container bị kết thúc bởi cơ chế OOM. Trong một số trường hợp, process vẫn còn sống nhưng gần như không xử lý được request vì liên tục chờ cấp phát hoặc đọc trang nhớ từ đĩa.

Kiểm thử độ tin cậy cần xác định hệ thống phản ứng thế nào khi RAM bị giới hạn, swap có hoặc không có, và container chạm giới hạn bộ nhớ. Cần phân biệt bộ nhớ ứng dụng thực sự giữ, bộ nhớ được hệ điều hành dùng làm cache, bộ nhớ tính vào cgroup/container và bộ nhớ còn khả dụng trên node. Chỉ nhìn một biểu đồ memory usage có thể dẫn đến kết luận sai.

Bài học này tập trung vào thiếu RAM, swap và giới hạn bộ nhớ container; hướng dẫn cách đo, tạo áp lực có kiểm soát, nhận diện OOM hoặc swap thrashing, xác minh hành vi phục hồi và liên hệ kết quả với SLI/SLO của dịch vụ.

## 1. Vì sao thiếu RAM làm giảm độ tin cậy?

RAM giữ mã chương trình, heap, stack, buffer, cache, dữ liệu đang xử lý và các cấu trúc của runtime. Khi bộ nhớ còn đủ, truy cập dữ liệu thường nhanh. Khi áp lực tăng, hệ điều hành phải thu hồi cache, di chuyển trang nhớ sang swap, trì hoãn cấp phát hoặc kết thúc một tiến trình để bảo vệ hệ thống.

Một chuỗi suy giảm thường gặp:

1. Lưu lượng hoặc kích thước dữ liệu tăng làm số đối tượng và buffer tăng.
2. Heap, native memory, cache hoặc page cache chiếm thêm RAM.
3. Bộ nhớ còn trống giảm; hệ điều hành thu hồi cache và bắt đầu swap nếu được bật.
4. Page fault, major fault và I/O tăng; thời gian xử lý request kéo dài.
5. Request giữ worker và connection lâu hơn, làm số request in-flight tăng.
6. Retry và queue làm tăng thêm bộ nhớ cần dùng.
7. Cgroup hoặc node chạm giới hạn; OOM killer có thể kết thúc container hoặc process.
8. Restart làm cache lạnh, workload dồn sang instance còn lại và có thể tạo cascade failure.

Thiếu RAM không nhất thiết biểu hiện bằng process bị kill ngay. Một dịch vụ có thể vẫn trả response nhưng p99 latency tăng mạnh, throughput giảm, queue không drain hoặc health check bị timeout. Kiểm thử cần đo cả tính sẵn sàng lẫn khả năng duy trì hiệu năng.

## 2. Phân biệt các loại bộ nhớ và số đo

### 2.1. Virtual memory, resident memory và RSS

Mỗi process có không gian địa chỉ ảo (virtual address space). Không phải mọi vùng địa chỉ ảo đều đang chiếm RAM vật lý. Một vùng có thể chưa được chạm tới, được map từ file hoặc được chia sẻ với process khác.

- **Virtual size (VSZ/VIRT):** tổng không gian địa chỉ ảo mà process đã map hoặc dành chỗ. Chỉ số này không đồng nghĩa với RAM đang dùng.
- **Resident Set Size (RSS):** số trang đang nằm trong RAM và được map vào process. RSS có thể tính cả trang dùng chung.
- **Proportional Set Size (PSS):** chia phần trang dùng chung cho các process đang chia sẻ trang đó; hữu ích hơn RSS khi phân bổ chi phí bộ nhớ giữa nhiều process.
- **Private memory:** trang chỉ thuộc riêng process, không chia sẻ.
- **Anonymous memory:** bộ nhớ không gắn trực tiếp với file, thường gồm heap, stack và allocation runtime.
- **File-backed memory:** trang được map từ file hoặc page cache; một phần có thể được thu hồi và đọc lại từ file.

Khi so sánh process, container và node, phải biết metric được tính theo phạm vi nào. Tổng RSS của nhiều process có thể đếm lặp trang dùng chung. Bộ nhớ cgroup có thể bao gồm cả page cache và kernel memory tùy phiên bản, cấu hình và cách đo.

### 2.2. Heap không phải toàn bộ bộ nhớ process

Runtime có thể báo heap usage, nhưng process còn dùng native memory, thread stack, direct buffer, JIT code, allocator arena, thư viện native và memory mapping.

Ví dụ:

- Java heap có thể ổn định nhưng RSS tăng do direct buffer hoặc native library.
- Node.js heap có thể thấp nhưng Buffer/external memory tăng.
- Python object heap có thể không tăng tương ứng với RSS vì allocator giữ arena để tái sử dụng.
- Một ứng dụng dùng nhiều thread có thể tăng stack memory dù heap không đổi.

Do đó, khi heap metric ổn định nhưng container memory tăng, cần kiểm tra native/external memory, số thread, mmap, file-backed cache và kernel memory.

### 2.3. Working set và page cache

Hệ điều hành dùng RAM chưa được ứng dụng chiếm để cache file và dữ liệu. Page cache có thể làm chỉ số memory usage trông cao dù hệ thống vẫn còn khả năng thu hồi bộ nhớ.

Một số dashboard hiển thị working set bằng cách trừ phần cache được coi là có thể thu hồi khỏi tổng usage. Đây là một phép tính phụ thuộc môi trường, không phải định nghĩa thống nhất cho mọi runtime hoặc container platform.

Khi đánh giá container, hãy ghi cả:

- Memory current/usage theo cgroup.
- Anonymous memory.
- File-backed memory và page cache.
- RSS hoặc PSS của process chính.
- Memory limit và phần còn lại đến limit.
- Memory pressure và OOM events.

Không kết luận OOM sắp xảy ra chỉ vì page cache cao; cũng không bỏ qua page cache nếu workload đọc file liên tục và cache không thể thu hồi đủ nhanh.

## 3. Giới hạn bộ nhớ của container

### 3.1. Container dùng chung kernel nhưng có accounting và giới hạn riêng

Container không phải một máy ảo có RAM vật lý riêng. Các process trong container dùng kernel và RAM của node, trong khi cgroup có thể theo dõi và giới hạn tài nguyên của nhóm process.

Trong Linux cgroup v2, một số file thường dùng để quan sát gồm:

| File | Ý nghĩa khái quát |
|---|---|
| memory.current | Bộ nhớ hiện đang được tính cho cgroup |
| memory.max | Giới hạn cứng bộ nhớ của cgroup |
| memory.high | Ngưỡng áp lực cao; vượt ngưỡng có thể làm process bị throttling/reclaim |
| memory.peak | Mức cao nhất được ghi nhận nếu kernel hỗ trợ |
| memory.events | Bộ đếm các sự kiện như high, max, oom và oom_kill |
| memory.stat | Phân rã các loại bộ nhớ như anon, file và kernel |
| memory.swap.current | Swap hiện được dùng bởi cgroup nếu được hỗ trợ |
| memory.swap.max | Giới hạn swap của cgroup nếu được hỗ trợ |
| memory.pressure | Pressure Stall Information cho bộ nhớ nếu được bật |

Tên file và chi tiết accounting có thể khác với cgroup v1 hoặc phiên bản kernel. Container runtime và nền tảng điều phối cũng có thể trình bày lại các số đo. Hãy xác minh phiên bản và nguồn metric thực tế trước khi viết truy vấn giám sát.

### 3.2. Soft pressure và hard limit

memory.high trong cgroup v2 có thể dùng làm ngưỡng áp lực: khi vượt ngưỡng, kernel cố gắng reclaim và có thể làm process chậm lại. memory.max là giới hạn cứng; nếu không thể thu hồi đủ bộ nhớ để đáp ứng cấp phát, cgroup có thể gặp OOM.

Một container có thể suy giảm đáng kể trước khi chạm memory.max. Nếu chỉ cảnh báo ở mức 95–100% limit, thời gian phản ứng có thể không đủ. Nên đo latency, reclaim, PSI và tốc độ tăng bộ nhớ để phát hiện sớm.

### 3.3. Giới hạn container không giống giới hạn node

Có hai phạm vi cần phân biệt:

- **Container/cgroup limit:** giới hạn bộ nhớ nhóm process được phép dùng.
- **Node capacity:** RAM vật lý và swap mà toàn node có thể sử dụng.

Container có thể bị OOM dù node còn RAM, vì container đã chạm giới hạn cgroup. Ngược lại, một container chưa chạm giới hạn riêng vẫn có thể bị ảnh hưởng khi node chịu memory pressure hoặc node-level OOM.

Khi chạy nhiều container, tổng các memory requests/limits và mức sử dụng thực tế cần được xem cùng nhau. Một workload có thể hoạt động riêng lẻ nhưng bị ảnh hưởng khi node chạy thêm sidecar, agent, log collector hoặc workload khác.

### 3.4. Requests và limits trong nền tảng điều phối

Một số nền tảng như Kubernetes phân biệt memory request và memory limit:

- Request thường được dùng trong quyết định scheduling và phân bổ năng lực dự kiến.
- Limit đặt giới hạn sử dụng cho container; vượt giới hạn có thể dẫn đến OOM kill.
- Pod có nhiều container; tổng nhu cầu và cách đặt limit của từng container ảnh hưởng đến hành vi chung.
- Sidecar và agent cũng tiêu thụ bộ nhớ, dù ứng dụng chính không thay đổi.

Pod được schedule thành công không chứng minh workload có đủ bộ nhớ khi chạy đỉnh. Request quá thấp có thể làm node overcommit; limit quá thấp có thể gây OOM trong burst; limit quá cao có thể khiến một workload chiếm phần lớn RAM node và làm các workload khác suy giảm.

## 4. Swap: cơ chế, lợi ích và rủi ro

### 4.1. Swap hoạt động như thế nào?

Swap là vùng lưu trữ được hệ điều hành dùng để giữ một số trang nhớ ít được truy cập khi RAM chịu áp lực. Khi process cần trang đã bị swap out, kernel phải đọc trang đó trở lại RAM. Truy cập storage chậm hơn RAM rất nhiều, nên swap có thể làm latency tăng đáng kể.

Swap có thể giúp:

- Tạo thêm vùng đệm khi bộ nhớ tăng đột biến.
- Giảm nguy cơ OOM tức thời trong một số tình huống.
- Giữ các trang ít được dùng khỏi chiếm RAM.

Nhưng swap không phải RAM mở rộng với cùng hiệu năng. Nếu working set hoạt động thường xuyên lớn hơn RAM khả dụng, hệ thống có thể liên tục swap in/swap out, tạo **thrashing**: CPU và I/O bị tiêu tốn để di chuyển trang nhớ thay vì xử lý công việc.

### 4.2. Khi nào swap giúp, khi nào gây hại?

Swap có thể hữu ích khi các trang ít hoạt động được chuyển ra ngoài và workload vẫn có đủ RAM cho working set nóng. Swap có thể gây hại khi:

- Working set thường xuyên được truy cập bị swap out.
- Request latency có deadline ngắn.
- I/O storage đang cạnh tranh với database hoặc log.
- Swap in/out tăng liên tục.
- Một số container cùng dùng swap và gây ảnh hưởng lẫn nhau.
- Kernel reclaim làm process bị đình trệ trong thời gian dài.

Không nên đánh giá swap chỉ bằng dung lượng swap đã dùng. Một lượng swap ổn định có thể không gây vấn đề nếu ít hoạt động. Cần quan sát tốc độ swap in/out, major page faults, PSI, I/O wait và latency ứng dụng.

### 4.3. Swap trong môi trường container

Khả năng dùng swap phụ thuộc kernel, cgroup version, container runtime và cấu hình node. Một số môi trường giới hạn swap ở cấp cgroup; một số môi trường có thể cho container dùng swap trong phạm vi nhất định; một số nền tảng tắt hoặc không cho phép swap cho workload.

Trước khi kiểm thử, xác định:

- Node có swap hay không và chính sách sử dụng.
- Cgroup v1 hay v2.
- Container có giới hạn swap riêng hay không.
- Runtime có tính swap vào memory limit theo cách nào.
- Nền tảng điều phối có cho phép workload swap hay không.
- Metric nào phản ánh swap current và swap I/O.

Không suy luận hành vi container từ cấu hình swap của máy phát triển. Phải đo trong đúng môi trường và runtime được dùng.

## 5. Nhận diện memory pressure và OOM

### 5.1. Dấu hiệu sớm

Các dấu hiệu có thể xuất hiện trước OOM:

- Memory current tăng nhanh hoặc giữ ở mức cao.
- memory.events tăng ở các bộ đếm high/max.
- PSI memory cho thấy process phải chờ reclaim.
- Major page faults và swap I/O tăng.
- GC frequency hoặc pause time tăng.
- Allocation latency tăng hoặc allocation thất bại.
- p95/p99 latency tăng, throughput giảm.
- Queue depth và in-flight request tăng.
- Số thread hoặc direct buffer tăng bất thường.

Một số chỉ số cần đọc theo xu hướng, không chỉ giá trị tức thời. Ví dụ, memory.current ở 90% limit có thể ổn định nếu workload đã đạt plateau; ngược lại, 70% nhưng tăng nhanh có thể sớm chạm limit.

### 5.2. OOM killer và container restart

Khi không thể đáp ứng nhu cầu cấp phát, kernel có thể chọn process để kết thúc. Với cgroup, OOM có thể xảy ra trong phạm vi nhóm process; tùy cấu hình và runtime, một hoặc nhiều process có thể bị kill, container có thể restart hoặc Pod bị thay thế.

Sau OOM, cần phân biệt:

- Process chính bị kill.
- Sidecar hoặc worker bị kill.
- Container restart nhưng Pod vẫn giữ danh tính.
- Pod bị thay thế và được schedule sang node khác.
- Node-level OOM ảnh hưởng nhiều workload.
- Process tự thoát do allocation failure mà không có OOM kill.

Không chỉ xem trạng thái OOMKilled ở giao diện điều phối. Hãy đối chiếu kernel log, cgroup memory events, container exit code, restart count, thời điểm và metric trước sự cố.

### 5.3. PSI — Pressure Stall Information

PSI cung cấp thông tin về thời gian task bị đình trệ do thiếu tài nguyên. Với memory, PSI giúp thấy process bị chờ vì reclaim hoặc thiếu bộ nhớ, ngay cả khi chưa xảy ra OOM.

Các số đo PSI thường bao gồm:

- **some:** ít nhất một task trong nhóm bị stall trong khoảng thời gian.
- **full:** mọi task không-idle trong nhóm bị stall cùng lúc trong khoảng thời gian, tùy tài nguyên và cách kernel định nghĩa.
- Các cửa sổ avg10, avg60, avg300 và tổng thời gian stall.

PSI hữu ích để phát hiện áp lực trước khi container chạm hard limit. Tuy nhiên, cần hiểu phạm vi cgroup/node và kiểm tra cách metric được xuất ra dashboard.

## 6. Phân biệt memory leak, cache growth và workload burst

Memory tăng không tự động có nghĩa là memory leak.

| Dấu hiệu | Khả năng | Cách kiểm tra |
|---|---|---|
| Heap tăng lúc warm-up rồi ổn định | Cache hoặc runtime khởi tạo | Theo dõi plateau và live set sau GC |
| Live set sau GC tăng qua nhiều chu kỳ | Object còn được tham chiếu hoặc leak | Heap profile/snapshot và allocation trace |
| RSS tăng nhưng heap ổn định | Native memory, direct buffer, thread stack hoặc mmap | PSS, native allocation, thread count và memory map |
| Memory tăng theo số request đồng thời rồi giảm | Buffer/in-flight workload | So sánh concurrency với memory current |
| File cache tăng rồi được reclaim | Page cache | Phân rã anon/file và reclaim activity |
| Memory tăng sau mỗi batch | Dữ liệu batch hoặc object không giải phóng | So sánh trước/sau batch, heap profile và job size |
| Memory tăng khi số thread tăng | Stack hoặc cấu trúc theo thread | Thread count, stack size và native memory |
| Memory tăng đều dù tải ổn định | Leak hoặc cache không giới hạn | Xu hướng dài hạn, live set và cache eviction |

Để kết luận leak, cần quan sát qua nhiều chu kỳ GC hoặc nhiều chu kỳ workload tương đương. So sánh cùng tải, cùng kích thước dữ liệu và cùng cấu hình. Heap dump hoặc profiler có thể tạo thêm memory pressure; chỉ dùng khi môi trường và dung lượng cho phép, đồng thời ghi nhận overhead của công cụ.

## 7. Thiết kế kiểm thử thiếu RAM và giới hạn container

### 7.1. Chuẩn bị baseline và tiêu chí

Ghi lại:

- Memory limit và request của container.
- Memory current/peak, RSS/PSS và phân rã anon/file.
- Heap, live set, native/external memory.
- Swap current, swap in/out và major faults.
- PSI memory và cgroup events.
- CPU, thread count, connection pool và file descriptors để nhận diện yếu tố gây nhiễu.
- p50/p95/p99 latency, throughput, error rate và queue depth.
- Số lần restart, OOM kill và thời gian phục hồi.

Đặt tiêu chí trước khi thử: memory headroom tối thiểu, latency tối đa, tỷ lệ lỗi, ngưỡng PSI, giới hạn swap activity, hành vi khi chạm limit và điều kiện dừng. Không đợi đến khi container bị kill mới coi là phát hiện thành công.

### 7.2. Tăng tải và bộ nhớ có kiểm soát

Tạo workload đại diện, tăng dần concurrency, payload size hoặc số bản ghi được giữ trong bộ nhớ. Giữ mỗi mức đủ lâu để quan sát xu hướng. Đo tốc độ tăng memory và thời điểm latency bắt đầu suy giảm.

Có thể thử riêng:

- Tăng request đồng thời để tăng số buffer và object đang sống.
- Tăng kích thước payload hoặc response.
- Tăng cache cardinality hoặc dữ liệu cache.
- Chạy batch lớn trong lúc API chịu tải.
- Tăng số worker hoặc thread.
- Làm chậm dependency để request giữ buffer/connection lâu hơn.

Mỗi lượt chỉ thay đổi một yếu tố chính. Sau khi hiểu từng yếu tố, mới chạy workload kết hợp để đánh giá tương tác.

### 7.3. Kiểm tra gần container memory limit

Tăng memory pressure trong container thử nghiệm đến gần memory.high hoặc memory.max theo cấu hình môi trường. Quan sát:

- Reclaim và PSI có tăng trước OOM không?
- Ứng dụng có giảm admission hoặc từ chối request mới không?
- GC có làm latency vượt SLO không?
- Worker và connection có được giải phóng không?
- Container có bị OOM kill không?
- Nếu bị kill, restart có diễn ra đúng chính sách và dữ liệu có an toàn không?

Kết quả mong đợi không nhất thiết là không bao giờ OOM. Nếu hard limit bị đặt quá thấp hoặc workload không thể giảm, OOM có thể là hành vi bảo vệ cuối cùng. Điều quan trọng là ứng dụng phát hiện áp lực sớm, giới hạn tác động, giữ dữ liệu bền vững và phục hồi trong mục tiêu.

### 7.4. Kiểm tra swap

Nếu môi trường cho phép swap:

1. Ghi baseline swap current và swap I/O.
2. Tăng working set có kiểm soát.
3. Quan sát thời điểm swap bắt đầu và mức swap in/out.
4. Đo p95/p99, throughput, I/O wait và PSI.
5. Giảm tải hoặc giải phóng memory pressure.
6. Kiểm tra swap activity có giảm và latency có trở lại không.

Nếu swap bị tắt, vẫn cần kiểm tra hành vi khi RAM gần giới hạn: reclaim page cache, allocation failure, OOM và recovery. Ghi rõ môi trường không có swap; không giả lập swap bằng cách thay đổi node dùng chung khi chưa có phạm vi an toàn.

### 7.5. Kiểm tra node-level pressure

Một container có thể hoạt động bình thường khi chạy riêng nhưng suy giảm khi node có nhiều workload. Dùng môi trường test có nhiều container đại diện để kiểm tra:

- Một workload tăng memory có ảnh hưởng đến container khác không?
- Scheduler có đặt quá nhiều workload lên cùng node không?
- Node memory pressure có khiến Pod bị evict hoặc process bị kill không?
- Sidecar, agent và log collector có được tính vào capacity không?
- Khi một Pod restart, tải dồn sang Pod còn lại có gây OOM tiếp không?

Đừng chỉ kiểm tra từng container riêng lẻ nếu production chạy nhiều workload chung node.

## 8. Quy trình thực hành

**Bước 1 — Ghi cấu hình.** Lưu memory request/limit, swap policy, cgroup version, runtime, số replica và cấu hình heap/native memory.

**Bước 2 — Chạy baseline.** Dùng tải đại diện và ghi memory, PSI, swap, latency, throughput, queue và restart.

**Bước 3 — Tạo áp lực theo từng biến.** Tăng concurrency, payload, cache, batch hoặc số worker theo các lượt riêng.

**Bước 4 — Theo dõi ngưỡng.** Ghi thời điểm memory high, reclaim, swap, PSI và latency bắt đầu thay đổi.

**Bước 5 — Xác minh phản ứng.** Kiểm tra admission control, load shedding, timeout, GC, OOM behavior và health check.

**Bước 6 — Quan sát phục hồi.** Giảm tải, giải phóng working set hoặc khởi động lại theo runbook; theo dõi memory plateau, swap activity, queue drain và SLI.

**Bước 7 — Đối soát dữ liệu.** Xác minh request ghi, transaction, checkpoint, message và job không bị mất hoặc xử lý trùng sau restart.

**Bước 8 — Kết luận.** So sánh kết quả với headroom, SLO và mục tiêu phục hồi; ghi rõ giới hạn môi trường và fault đã tạo.

## 9. Ví dụ: API xử lý ảnh trong container

Một API nhận ảnh, resize và lưu object. Container có memory limit 1 GiB. Baseline ở 20 request đồng thời:

- Memory current khoảng 520 MiB.
- RSS process khoảng 460 MiB.
- Heap runtime khoảng 260 MiB.
- p99 latency 350 ms.
- Không có swap activity đáng kể.

Khi tăng concurrency lên 60 và kích thước ảnh lớn hơn, mỗi request giữ buffer giải mã và ảnh trung gian. Memory current tăng lên 900 MiB, PSI memory bắt đầu tăng và p99 lên 1,8 giây. Nếu hệ thống vẫn nhận thêm request, memory có thể chạm limit và container bị OOM kill.

Kịch bản kiểm thử:

1. Gửi ảnh theo nhóm kích thước nhỏ, vừa và lớn.
2. Tăng concurrency từng bước, ghi memory peak và p99.
3. Xác định ngưỡng mà admission control bắt đầu giới hạn request.
4. Kiểm tra request bị từ chối có phản hồi rõ và không tạo object lưu dở.
5. Tạo một lượt test gần limit để quan sát cgroup events và OOM behavior.
6. Sau restart, xác minh upload đã commit không bị mất hoặc tạo object trùng.
7. Giảm concurrency và quan sát memory trở lại plateau.

Nếu container bị kill ở 1 GiB nhưng node còn 8 GiB RAM, đó có thể là cgroup OOM chứ không phải node hết RAM. Cần đối chiếu memory.events, container termination reason và node metrics trước khi kết luận.

Nếu heap giữ ở 260 MiB nhưng RSS tăng lên 900 MiB, cần kiểm tra native image buffer, decoder allocation, direct memory và số worker. Chỉ tăng heap limit có thể làm tình hình tệ hơn vì phần memory ngoài heap vẫn cần chỗ.

## 10. Phân biệt memory pressure với CPU, file descriptor và process limits

Các giới hạn tài nguyên thường tương tác:

- CPU throttling làm request xử lý lâu hơn, khiến buffer và object tồn tại lâu hơn, từ đó tăng memory.
- File descriptor cạn có thể làm kết nối hoặc file không mở được dù RAM còn đủ.
- Process/thread limit có thể ngăn tạo worker mới; thread stack cũng tiêu thụ memory.
- Connection pool cạn có thể tạo queue và làm request giữ bộ nhớ lâu hơn.
- Disk I/O chậm có thể làm swap hoặc page fault kéo dài.

Khi thấy latency tăng cùng memory pressure, không mặc định memory là nguyên nhân duy nhất. Ghi CPU throttling, FD usage, thread count, connection pool và I/O để phân biệt. Thử riêng từng giới hạn khi cần tìm nguyên nhân.

## 11. Các sai lầm thường gặp

- **Dùng VSZ làm RAM usage:** không gian địa chỉ ảo không tương đương bộ nhớ vật lý.
- **Chỉ nhìn heap:** bỏ qua native memory, direct buffer, stack và page cache.
- **Coi page cache là leak:** page cache có thể được reclaim theo nhu cầu.
- **Chỉ nhìn phần trăm memory limit:** không thấy tốc độ tăng, PSI và thời gian headroom còn lại.
- **Coi swap used là swap thrashing:** cần xem swap in/out, major faults và I/O wait.
- **Bỏ qua cgroup:** node còn RAM nhưng container vẫn có thể OOM ở hard limit.
- **Chỉ thử container đơn lẻ:** bỏ qua cạnh tranh RAM trên node.
- **Tăng heap để xử lý mọi OOM:** có thể làm tổng memory vượt limit nhanh hơn.
- **Restart để xóa triệu chứng:** không giải quyết leak hoặc cache không giới hạn.
- **Không đối soát sau OOM:** request đang xử lý có thể đã commit hoặc phát tác dụng phụ trước khi process bị kill.
- **Không giữ headroom:** health check và tác vụ phục hồi cũng có thể bị thiếu RAM.
- **Không tính sidecar và agent:** tổng memory của Pod hoặc node bị đánh giá thấp.

## 12. Chỉ số và bằng chứng cần thu thập

| Nhóm | Chỉ số/bằng chứng |
|---|---|
| Container | memory current, peak, limit, request và headroom |
| Process | RSS, PSS, VSZ, thread count, private/anonymous memory |
| Runtime | Heap, live set sau GC, allocation rate, native/external memory |
| Kernel/cgroup | memory.stat, memory.events, memory.high/max và OOM counters |
| Pressure | PSI some/full, reclaim, major/minor page faults |
| Swap | swap current/max, swap in/out rate, I/O wait |
| Node | Available RAM, node pressure, eviction, competing workload |
| Ứng dụng | p95/p99, throughput, error rate, timeout, in-flight và queue |
| Vòng đời | Restart count, exit code, OOMKilled, thời gian khởi động và readiness |
| Dữ liệu | Request ID, transaction ID, object key, checkpoint và đối soát sau restart |

Gắn timestamp, container/Pod ID, node ID, phiên bản và test run ID để liên kết metric với sự kiện. Không đưa ID có cardinality rất cao vào nhãn metric; dùng log/trace hoặc kho sự kiện phù hợp.

## 13. Điều kiện dừng và phục hồi môi trường thử nghiệm

Trước khi tạo memory pressure:

- Chỉ dùng container/node test có giới hạn và phạm vi rõ.
- Ghi lại cách dừng workload và khôi phục cấu hình.
- Đặt ngưỡng dừng trước khi node hoặc môi trường dùng chung bị ảnh hưởng.
- Giữ kênh quản trị và telemetry có đủ tài nguyên.
- Dùng dữ liệu thử có thể xóa hoặc đối soát.

Dừng thử nếu:

- Node bắt đầu ảnh hưởng workload ngoài phạm vi.
- PSI, OOM hoặc restart vượt giới hạn dừng.
- Telemetry hoặc kênh quản trị không còn đáng tin cậy.
- Queue, retry hoặc latency tăng không kiểm soát.
- Dữ liệu thử xuất hiện sai lệch ngoài dự kiến.

Sau khi dừng, giảm tải, gỡ workload tạo áp lực, xác nhận memory current và swap activity giảm, kiểm tra container readiness, queue drain và dữ liệu. Không giả định container restart đồng nghĩa mọi tài nguyên đã trở lại trạng thái ban đầu.

## 14. Checklist cho báo cáo kiểm thử

| Nhóm | Câu hỏi xác minh |
|---|---|
| Phạm vi | Container, node, runtime, cgroup version và workload đã được ghi rõ chưa? |
| Cấu hình | Memory request/limit, swap policy, heap và native memory có được lưu không? |
| Baseline | Memory current/peak, RSS/PSS, PSI, swap, latency và throughput đã được đo chưa? |
| Áp lực | Tạo áp lực bằng concurrency, payload, cache, batch hay workload cạnh tranh? |
| Ngưỡng | Có xác định memory headroom và điều kiện dừng trước OOM không? |
| OOM | Phân biệt cgroup OOM, node OOM, process exit và allocation failure chưa? |
| Swap | Có đo swap in/out, major faults và I/O wait thay vì chỉ swap used không? |
| Runtime | Heap có phản ánh toàn bộ process memory không; native/external memory đã kiểm tra chưa? |
| Ứng dụng | Admission, load shedding, timeout và SLI có hoạt động đúng không? |
| Phục hồi | Memory plateau, restart, readiness, queue và SLI đã trở lại ổn định chưa? |
| Dữ liệu | Request đang xử lý, transaction, object và message có được đối soát không? |
| Giới hạn | Sidecar, node contention, CPU, FD và process limits có ảnh hưởng kết quả không? |

## 15. Mẫu kết luận

**Mục tiêu:** [hành vi cần xác minh khi thiếu RAM, dùng swap hoặc chạm container limit].

**Môi trường:** [node, container, runtime, cgroup version, memory request/limit và swap policy].

**Baseline:** [memory current/peak, RSS/PSS, heap/native, PSI, swap, p95/p99 và throughput].

**Tác động tạo ra:** [workload, concurrency, payload, cache/batch và thời lượng].

**Phản ứng:** [reclaim, swap, admission, load shedding, GC, OOM, restart và readiness].

**Dữ liệu:** [request/transaction đang xử lý, object/message và kết quả đối soát].

**Phục hồi:** [thời điểm pressure giảm, memory plateau, queue drain và SLI trở lại].

**Giới hạn và kết luận:** [điều đã chứng minh, giả định, khác biệt môi trường và bước tiếp theo].

## 16. Ghi nhớ

Thiếu RAM có thể làm hệ thống chậm trước khi OOM xảy ra. Swap có thể tạo thêm khoảng đệm nhưng cũng gây thrashing nếu working set nóng không còn đủ chỗ trong RAM. Container có giới hạn cgroup riêng nên có thể bị OOM ngay cả khi node vẫn còn bộ nhớ.

Một bài kiểm thử đáng tin cậy phải phân biệt heap, RSS/PSS, anonymous memory, page cache, swap và cgroup accounting; theo dõi PSI, OOM events, latency và throughput; tạo áp lực có kiểm soát; rồi xác minh dữ liệu và SLI sau phục hồi. Cần kiểm tra cả container riêng lẻ lẫn node có nhiều workload, đồng thời tính đến native memory, sidecar và các giới hạn CPU/process có thể gây nhiễu. Chỉ khi biết chính xác giới hạn nào bị chạm, tác động nào xuất hiện và dịch vụ phục hồi ra sao, kết quả mới đủ cơ sở để đánh giá độ tin cậy dưới áp lực bộ nhớ.
