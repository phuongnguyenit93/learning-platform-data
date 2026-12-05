# Chứng minh nguyên nhân gốc và ghi lại runbook xử lý

Điều tra cạn tài nguyên chỉ kết thúc khi đội vận hành giải thích được vì sao một giới hạn bị chạm, thành phần nào tạo ra áp lực đó, đường đi của tải đã biến áp lực thành lỗi người dùng như thế nào, và bằng chứng nào cho thấy biện pháp xử lý đã loại bỏ cơ chế gây sự cố. Một biểu đồ tăng CPU, heap đầy hoặc pool hết kết nối mới chỉ mô tả triệu chứng. Runbook tốt biến quá trình điều tra thành các bước có thể lặp lại, có tiêu chí dừng và có dữ liệu để người khác kiểm chứng.

Bài học này áp dụng cho CPU, heap, bộ nhớ native/off-heap, thread, file descriptor, socket, connection pool, hàng đợi và bộ đệm trong ứng dụng JVM chạy trên máy chủ hoặc container. Mục tiêu là lập luận nhân quả từ dữ liệu thực tế, chọn phép kiểm chứng an toàn, khôi phục dịch vụ có kiểm soát và lưu lại hồ sơ đủ để xử lý lần sau.

## 1. Phân biệt triệu chứng, cơ chế và nguyên nhân gốc

Trong một sự cố, các khái niệm sau thường bị dùng lẫn nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Triệu chứng | Người dùng hoặc hệ thống đang thấy điều gì? | Request timeout tăng, độ trễ p99 cao |
| Tài nguyên bị cạn | Giới hạn nào đã bị chạm? | 80/80 kết nối đang được mượn, hàng đợi chờ tăng |
| Cơ chế trực tiếp | Vì sao giới hạn đó làm hệ thống lỗi? | Request mới không lấy được kết nối trong thời hạn chờ |
| Nguyên nhân gốc | Điều kiện có thể hành động nào tạo ra cơ chế trực tiếp? | Truy vấn bị giữ bởi lock lâu khiến thời gian giữ kết nối tăng vượt năng lực pool |
| Yếu tố góp phần | Điều gì làm sự cố nặng hơn hoặc kéo dài hơn? | Retry đồng bộ làm tăng số request cùng tranh chấp kết nối |
| Khoảng trống phát hiện | Vì sao cảnh báo hoặc quy trình không phát hiện sớm? | Chỉ cảnh báo số kết nối đang dùng, không cảnh báo thời gian chờ mượn kết nối |

Nguyên nhân gốc phải mô tả được một điều kiện cụ thể mà đội có thể loại bỏ, kiểm soát hoặc phát hiện sớm. Câu “hệ thống thiếu tài nguyên” chỉ nhắc lại triệu chứng. Câu “pool hết kết nối” mô tả điểm nghẽn trực tiếp. Câu “thời gian giữ kết nối tăng do truy vấn chờ lock, trong khi retry làm tải đồng thời tăng” giải thích được cơ chế và mở ra các hành động có thể kiểm chứng.

Không nhất thiết phải tìm một lỗi duy nhất. Một sự cố có thể là kết quả của nhiều điều kiện kết hợp: dung lượng pool nhỏ hơn nhu cầu thực tế, downstream chậm, retry không giới hạn và timeout ở các tầng không đồng bộ. Hãy phân biệt nguyên nhân chính với yếu tố góp phần để không quy toàn bộ sự cố cho một thông số cấu hình.

## 2. Tiêu chuẩn bằng chứng để kết luận

Một kết luận đáng tin cậy thường có đủ năm mắt xích:

1. **Tác động được xác định:** lỗi, độ trễ hoặc suy giảm thông lượng xuất hiện trong một khoảng thời gian và phạm vi cụ thể.
2. **Ranh giới tài nguyên được xác định:** biết tài nguyên nào chạm giới hạn, giới hạn nằm ở JVM, tiến trình, container, node hay dịch vụ bên ngoài.
3. **Thành phần tạo áp lực được xác định:** có dữ liệu gắn tài nguyên với tiến trình, pool, executor, endpoint, loại tác vụ hoặc đường gọi liên quan.
4. **Cơ chế được giải thích:** có thể nối tải đầu vào, thời gian giữ tài nguyên, hàng đợi và lỗi đầu ra thành một chuỗi có thứ tự thời gian hợp lý.
5. **Giả thuyết được kiểm chứng:** một thay đổi có kiểm soát, phép tái hiện hoặc đối chiếu độc lập tạo ra kết quả mà giả thuyết dự đoán; các giả thuyết cạnh tranh quan trọng đã được xem xét.

Không phải sự cố nào cũng cho phép tái hiện hoàn chỉnh trên production. Khi không thể thực hiện thử nghiệm nhân quả trực tiếp, hãy ghi rõ mức độ tin cậy, giới hạn dữ liệu và bằng chứng còn thiếu. Không biến tương quan thành khẳng định chắc chắn.

### 2.1. Kết hợp nhiều nguồn dữ liệu

Ưu tiên ghép ít nhất hai hoặc ba loại bằng chứng độc lập:

- **Metrics:** cho biết xu hướng, mức sử dụng, giới hạn, tốc độ tăng và thời điểm bão hòa.
- **Logs:** cho biết lỗi cụ thể, timeout, từ chối tác vụ, retry, thay đổi cấu hình hoặc thông báo từ runtime.
- **Traces:** nối request với span downstream, thời gian chờ pool, truy vấn và các lần retry.
- **Ảnh chụp runtime/OS:** thread dump, heap summary, native memory summary, số file descriptor, socket, cgroup counters.
- **Lịch sử thay đổi:** release, cấu hình, feature flag, thay đổi tải, bảo trì database, autoscaling hoặc thay đổi quota.

Một nguồn dữ liệu riêng lẻ có thể gây hiểu nhầm. Ví dụ, RSS tăng không tự chứng minh heap leak; thread count tăng không chứng minh thread leak; CPU cao không chứng minh ứng dụng có vòng lặp vô hạn. Hãy tìm nguồn độc lập để xác nhận cơ chế.

### 2.2. Kiểm tra tính toàn vẹn của bằng chứng

Trước khi so sánh, xác nhận:

- Đồng hồ của metric, log, trace và máy thu thập có cùng múi giờ hoặc có thể quy đổi được.
- Mốc thời gian là thời điểm sự kiện xảy ra hay thời điểm dữ liệu được ghi/đẩy lên.
- Nhãn metric có cùng ý nghĩa giữa các phiên bản exporter và các replica.
- Đơn vị không bị trộn lẫn: byte với MiB, giây với mili giây, số lượng tuyệt đối với tỷ lệ.
- Dữ liệu có khoảng trống, sampling, reset counter hoặc thay đổi cardinality hay không.
- Snapshot được lấy từ đúng PID, container, pod và namespace đang gặp lỗi.

Counter tăng đơn điệu thường cần tính tốc độ bằng delta theo thời gian. Gauge như số thread hoặc số kết nối đang dùng cần đọc giá trị tại thời điểm tương ứng. Khi process restart, counter có thể reset; không nối hai đoạn counter qua điểm restart như một chuỗi liên tục.

## 3. Xác định phạm vi và dựng dòng thời gian

Trước khi chọn công cụ, hãy khoanh vùng sự cố:

- Dịch vụ, phiên bản, cluster, vùng, node, pod/container và PID bị ảnh hưởng.
- Endpoint hoặc loại tác vụ có lỗi; tỷ lệ lỗi và độ trễ theo từng nhóm.
- Số replica bị ảnh hưởng: một instance, một node, một vùng hay toàn hệ thống.
- Thời điểm bắt đầu, thời điểm đạt đỉnh, thời điểm bắt đầu khôi phục và thời điểm ổn định.
- Thay đổi gần thời điểm đó: phát hành, cấu hình, tải tăng, downstream chậm, quota thay đổi hoặc thao tác vận hành.

Lập một timeline duy nhất, dùng UTC hoặc ghi rõ múi giờ. Mỗi sự kiện nên có nguồn và độ chính xác thời gian.

| Thời điểm | Sự kiện | Bằng chứng | Ý nghĩa ban đầu |
|---|---|---|---|
| T0 | Độ trễ p99 bắt đầu tăng | Dashboard SLO | Tác động bắt đầu |
| T1 | Tài nguyên tiến gần giới hạn | Metric pool/cgroup/JVM | Có thể hình thành điểm nghẽn |
| T2 | Timeout hoặc lỗi từ chối tăng | Log và trace | Cơ chế bắt đầu ảnh hưởng request |
| T3 | Áp dụng biện pháp giảm tải | Change log | Điểm can thiệp |
| T4 | Hàng đợi và lỗi giảm | Metric sau can thiệp | Kiểm tra hiệu quả |

Không chỉ ghi “sự cố bắt đầu lúc 10:00”. Hãy ghi điều gì bắt đầu lúc đó, nguồn dữ liệu nào chứng minh và liệu sự kiện có xảy ra trước hay sau khi tài nguyên bão hòa. Thứ tự thời gian giúp loại bỏ các giả thuyết không thể đúng.

So sánh các replica bị ảnh hưởng với replica khỏe mạnh trong cùng thời điểm. Nếu chỉ một pod gặp vấn đề, hãy kiểm tra node, cgroup, cấu hình hoặc phân bố tải riêng của pod đó. Nếu tất cả pod cùng gặp vấn đề, hãy xem xét tải chung, downstream hoặc giới hạn ở tầng dùng chung. So sánh này không tự chứng minh nguyên nhân nhưng giúp thu hẹp phạm vi.

## 4. Xác định đúng ranh giới tài nguyên

Một ứng dụng JVM có nhiều giới hạn chồng lên nhau. Luôn xác định giới hạn thực tế trước khi kết luận.

| Tài nguyên | Ranh giới cần kiểm tra | Dấu hiệu có giá trị |
|---|---|---|
| CPU | CPU host, quota/cpuset của container, số core được cấp | CPU usage, throttling, run queue, thời gian xử lý |
| Heap | Xmx, vùng heap thực tế, giới hạn container | Used/committed/max, GC, allocation rate, live set sau GC |
| Native/off-heap | Direct buffer, metaspace, code cache, JNI, native allocator, memory limit | RSS, NMT nếu bật, direct buffer, memory.current, OOM events |
| Thread | Giới hạn PID/thread của container và khả năng tạo thread của JVM | Thread count, trạng thái thread, pids.current, lỗi tạo thread |
| File descriptor | RLIMIT_NOFILE của tiến trình và giới hạn hệ thống | FD đang mở, FD limit, EMFILE/ENFILE |
| Socket | Bảng socket, ephemeral port, conntrack và giới hạn kernel | Socket theo trạng thái, lỗi bind/connect, port exhaustion |
| Connection pool | Max pool, số kết nối active/idle, thời gian mượn và hàng chờ | Active chạm max, pending/borrow wait/timeout tăng |
| Queue/buffer | Capacity, tốc độ enqueue/dequeue, chính sách overflow | Queue depth, tuổi phần tử, rejected task, buffer occupancy |

### 4.1. Phân biệt giới hạn JVM và giới hạn container

Heap còn chỗ không có nghĩa container còn bộ nhớ. JVM còn có metaspace, code cache, thread stack, direct buffer, thư viện native và các vùng bộ nhớ khác. Container còn bộ nhớ không có nghĩa heap còn chỗ nếu Xmx đã chạm giới hạn. Hãy đối chiếu ít nhất:

- Heap used, committed và max; xu hướng sau các chu kỳ GC.
- RSS của tiến trình và tổng bộ nhớ cgroup.
- Memory limit, memory events và trạng thái OOM của container.
- Native memory theo NMT nếu JVM được khởi chạy với Native Memory Tracking.

Trên cgroup v2, các file thường gặp gồm memory.current, memory.max, memory.events, memory.stat, cpu.stat, pids.current và pids.max. Đường dẫn thực tế phụ thuộc mount và cgroup namespace. Không giả định mọi container đều mount cgroup tại cùng một vị trí.

### 4.2. Đọc mức sử dụng cùng với tốc độ và thời gian

Một gauge ở mức 95% không đủ để hiểu rủi ro. Cần biết:

- Tăng nhanh hay đã ổn định ở mức cao?
- Còn bao lâu trước khi chạm giới hạn nếu tốc độ hiện tại tiếp tục?
- Tải tăng hay thời gian giữ tài nguyên tăng?
- Số lượng tài nguyên đang dùng có tăng theo số request, số người dùng hoặc số replica không?
- Hàng đợi có tăng liên tục hay chỉ dao động ngắn?

Ví dụ, số thread tăng từ 100 lên 500 trong vài phút có ý nghĩa khác với 500 thread ổn định trong nhiều giờ. Heap đạt 90% ngay trước một chu kỳ GC lớn có ý nghĩa khác với live set sau GC liên tục tăng qua nhiều chu kỳ.

## 5. Xây dựng và kiểm tra giả thuyết

Viết giả thuyết thành một câu có thể bị bác bỏ. Một giả thuyết tốt nêu rõ điều kiện, cơ chế và kết quả dự đoán.

Ví dụ:

> Truy vấn database giữ connection lâu hơn bình thường. Với lưu lượng hiện tại, số kết nối đồng thời cần thiết vượt kích thước pool; request phải chờ mượn kết nối và hết thời hạn chờ. Nếu giảm thời gian giữ kết nối hoặc giảm tải đồng thời, pending và timeout sẽ giảm trước khi cần tăng pool.

Với mỗi giả thuyết, ghi ba nhóm:

| Thành phần | Nội dung |
|---|---|
| Bằng chứng ủng hộ | Dữ liệu đã quan sát phù hợp với dự đoán |
| Bằng chứng phản bác | Dữ liệu nào nếu xuất hiện sẽ làm giả thuyết yếu đi |
| Phép kiểm chứng | Quan sát hoặc thay đổi nhỏ nào phân biệt được giả thuyết này với giả thuyết khác |

Ví dụ giả thuyết heap leak:

- Ủng hộ: live set sau GC tăng qua nhiều chu kỳ ở cùng mức tải; histogram cho thấy một nhóm object tăng; heap dump cho thấy đường tham chiếu giữ object tồn tại.
- Phản bác: live set sau GC ổn định, nhưng allocation rate cao và GC liên tục thu hồi phần lớn object; điều này phù hợp với allocation pressure hơn leak.
- Kiểm chứng: so sánh histogram ở hai thời điểm tương đương, xem dominator/retained size và xác định collection hoặc cache giữ tham chiếu. Chỉ lấy heap dump khi đã đánh giá chi phí, dung lượng đĩa và dữ liệu nhạy cảm.

Không chọn giả thuyết chỉ vì nó quen thuộc. Hãy ghi ít nhất một giả thuyết cạnh tranh quan trọng. Ví dụ với CPU cao, so sánh CPU thực sự bận với CPU bị throttling; với RSS cao, so sánh heap retention với native allocation hoặc page cache; với thread tăng, so sánh thread leak với tải đồng thời tăng hợp lệ.

## 6. Định lượng cơ chế cạn tài nguyên

Số liệu định lượng giúp kiểm tra xem giả thuyết có đủ khả năng giải thích mức độ sự cố hay không.

### 6.1. Tải đồng thời và thời gian giữ tài nguyên

Với một luồng công việc ổn định, định luật Little cho quan hệ:

$$
L = \lambda \times W
$$

Trong đó:

- $L$: số công việc trung bình đang ở trong hệ thống hoặc đang giữ tài nguyên.
- $\lambda$: tốc độ hoàn thành/đến trung bình, đơn vị công việc mỗi giây.
- $W$: thời gian trung bình công việc nằm trong hệ thống hoặc giữ tài nguyên, tính bằng giây.

Chỉ dùng công thức khi các đại lượng có cùng phạm vi và đơn vị. Đối với connection pool, W phải là thời gian thực tế giữ connection, không phải toàn bộ thời gian request nếu request chỉ dùng connection trong một phần thời gian. Dùng trung bình cho phép tính công suất; dùng p95/p99 và phân bố để đánh giá trải nghiệm đuôi.

### 6.2. Dung lượng và headroom

Với một giới hạn có dung lượng C và nhu cầu đồng thời ước tính L:

$$
\text{Headroom} = C - L
$$

$$
\text{Utilization} = \frac{L}{C}
$$

Headroom âm nghĩa là nhu cầu vượt năng lực tại giả định đã dùng. Headroom dương nhỏ vẫn có thể không đủ khi có burst, phân bố tải lệch, thời gian giữ tài nguyên có đuôi dài hoặc một phần dung lượng dành cho tác vụ nền.

Đừng tăng giới hạn chỉ dựa trên một tỷ lệ sử dụng. Hãy kiểm tra tài nguyên phía sau. Tăng số kết nối có thể đẩy database đến giới hạn; tăng thread có thể làm stack memory và context switching tăng; tăng queue capacity có thể biến từ chối sớm thành độ trễ rất dài.

### 6.3. Tốc độ tăng và thời gian tới giới hạn

Nếu một tài nguyên tăng gần tuyến tính trong khoảng ngắn, có thể ước lượng:

$$
\text{Time to limit} \approx
\frac{\text{Limit} - \text{Current}}{\text{Growth rate}}
$$

Đây chỉ là phép ước lượng vận hành, không phải dự báo chắc chắn. Không dùng nó khi tốc độ tăng biến động mạnh, có chu kỳ GC, autoscaling hoặc thay đổi tải. Ghi rõ cửa sổ đo và giả định.

## 7. Dấu hiệu và phép kiểm chứng theo từng loại tài nguyên

Phần này dùng để chọn bằng chứng phù hợp sau khi đã xác định ranh giới. Không cần thu thập mọi loại snapshot trong mọi sự cố.

### 7.1. CPU

CPU usage cao có thể do lưu lượng tăng, thuật toán tốn CPU, vòng lặp, lock contention, GC, serialization, logging hoặc công việc nền. CPU usage thấp nhưng request chậm có thể do chờ I/O, lock hoặc pool.

Để chứng minh nguyên nhân:

- So sánh CPU theo tiến trình/container với CPU toàn node và quota được cấp.
- Kiểm tra throttling trong cgroup; CPU bị giới hạn có thể làm độ trễ tăng dù host còn nhiều CPU nhàn rỗi.
- Đối chiếu thread CPU time với thread dump hoặc profile để xác định nhóm thread tiêu thụ CPU.
- So sánh tốc độ request, CPU trên mỗi request và phân bố endpoint.
- Xem GC CPU, lock contention và công việc nền trong cùng cửa sổ thời gian.

Nếu CPU cao chỉ xuất hiện ở một replica, kiểm tra phân bố request, dữ liệu nóng, cấu hình và node của replica đó. Nếu CPU cao đồng loạt, kiểm tra thay đổi tải hoặc logic chung. Kết luận “CPU cao do tải tăng” cần chỉ ra tải tăng ở đâu và vì sao công suất xử lý không theo kịp.

### 7.2. Heap và áp lực GC

Heap đầy có thể là leak, live set lớn hợp lệ, burst allocation, cache không giới hạn hoặc cấu hình heap quá nhỏ. Dấu hiệu leak mạnh hơn khi live set sau GC tăng qua thời gian dưới tải tương đương và có đường tham chiếu giữ object.

Để phân biệt:

- Allocation rate cao nhưng live set sau GC ổn định thường gợi ý allocation pressure.
- Live set sau GC tăng liên tục và retained object tăng có thể gợi ý leak hoặc cache tăng không kiểm soát.
- Full GC thường xuyên, thời gian pause tăng và mức thu hồi thấp cho thấy GC khó thu hồi đủ dung lượng; cần xác định vì sao object còn sống.
- Một lần heap usage cao ngay trước GC không đủ chứng minh leak.

Histogram cho biết số lượng và tổng dung lượng theo lớp; heap dump và dominator tree giúp tìm đường tham chiếu. Heap dump có thể gây pause, cần nhiều dung lượng và chứa dữ liệu nhạy cảm. Chỉ thu thập khi có kế hoạch, giới hạn tác động và kiểm soát quyền truy cập.

### 7.3. Native memory và off-heap

RSS hoặc memory cgroup tăng trong khi heap ổn định là tín hiệu cần kiểm tra native/off-heap. Các nguồn có thể gồm direct buffer, thread stack, metaspace, code cache, JNI, thư viện native, allocator fragmentation hoặc page cache.

Nếu NMT đã được bật từ lúc khởi động, snapshot summary và diff theo thời gian có thể chỉ ra nhóm native memory tăng. NMT không bao phủ mọi cấp phát native của thư viện bên thứ ba và không thay thế đo lường OS. Ghi rõ NMT có được bật hay không; không giả định có thể bật hồi tố để truy lại lịch sử.

Đối chiếu:

- Heap used/committed/max và live set sau GC.
- RSS, memory.current và memory.events của cgroup.
- Thread count và kích thước stack.
- Direct buffer pool và số liệu của thư viện native nếu có.
- NMT baseline/diff nếu đã cấu hình.

Không kết luận “native leak” chỉ từ chênh lệch RSS trừ heap. Phần chênh có thể gồm nhiều vùng, allocator giữ lại trang đã giải phóng hoặc page cache.

### 7.4. Thread và executor

Thread tăng có thể do mỗi request tạo thread, executor không giới hạn, tác vụ chờ downstream, deadlock, thread leak hoặc tải đồng thời tăng hợp lệ.

Kiểm tra tổng thread, trạng thái thread, stack trace lặp lại, executor active/queued/rejected và giới hạn PID của container. Thread dump nên có timestamp và được lấy có giới hạn; nhiều dump gần nhau có thể giúp phân biệt thread đang chờ bình thường với thread bị kẹt. Thread ở trạng thái WAITING không mặc nhiên là lỗi.

Để chứng minh thread leak, cần cho thấy thread được tạo ra nhưng không kết thúc theo vòng đời dự kiến, số lượng tăng qua thời gian dưới tải tương đương và stack trace/nguồn tạo thread chỉ ra thành phần giữ chúng. Với executor, đối chiếu số worker, queue depth, task duration và rejection.

### 7.5. File descriptor và socket

File descriptor cạn có thể đến từ file không đóng, socket không đóng, log rotation, watcher hoặc pool kết nối. Socket nhiều ở TIME_WAIT không đồng nghĩa tiến trình giữ tất cả descriptor đó; cần xem socket gắn với PID và giới hạn thực tế.

Đối chiếu số FD của tiến trình với RLIMIT_NOFILE trong /proc/PID/limits. Kiểm tra socket theo trạng thái, lỗi EMFILE/ENFILE, lỗi bind/connect và phân bố kết nối theo peer. Phân biệt giới hạn của tiến trình với giới hạn kernel/node.

Để chứng minh leak, cần xác định loại descriptor tăng, chủ sở hữu hoặc đường code tạo ra, và chứng minh descriptor không được giải phóng sau khi tác vụ hoàn tất. Một snapshot đơn lẻ chỉ cho thấy số lượng tại thời điểm đó.

### 7.6. Connection pool

Pool bão hòa khi số kết nối active chạm max và request phải chờ mượn kết nối. Cần quan sát active, idle, pending, thời gian borrow, timeout, thời gian giữ connection và lỗi ở database/downstream.

Active chạm max không tự chứng minh pool quá nhỏ. Nếu connection bị giữ lâu vì query, lock hoặc transaction kéo dài, tăng pool có thể làm downstream chịu tải nặng hơn. Hãy đo thời gian giữ connection và xem trace để biết thời gian nằm ở acquire, query, lock hay phần xử lý ứng dụng.

### 7.7. Queue và buffer

Queue tăng khi tốc độ enqueue vượt tốc độ dequeue. Nếu không giới hạn, queue có thể tiêu thụ heap và làm độ trễ tăng mà không tạo lỗi ngay. Buffer có thể bị giữ bởi consumer chậm, backpressure không hoạt động hoặc producer không tôn trọng giới hạn.

Đo depth, capacity, tuổi phần tử, enqueue/dequeue rate, số lần drop/reject và kích thước phần tử. Queue depth thấp không luôn có nghĩa khỏe: một số tác vụ rất lớn có thể chiếm nhiều bộ nhớ dù số lượng phần tử nhỏ. Kiểm tra cả bytes và count nếu hệ thống hỗ trợ.

## 8. Ví dụ: chứng minh pool cạn do thời gian giữ kết nối tăng

Giả sử dịch vụ có pool tối đa 80 kết nối. Trước sự cố, lưu lượng database-bound ổn định khoảng 40 request/giây và thời gian giữ connection trung bình khoảng 0,25 giây. Số connection đồng thời ước tính:

$$
L = 40 \times 0.25 = 10
$$

Trong sự cố, trace và metric cho thấy lưu lượng tăng lên 60 request/giây, trong khi thời gian giữ connection trung bình tăng lên 2 giây do truy vấn chờ lock:

$$
L = 60 \times 2 = 120
$$

Nhu cầu ước tính 120 connection vượt pool 80. Hệ thống không thể cấp thêm connection cho request mới; pending tăng, thời gian borrow vượt timeout và request thất bại. Caller retry làm số request tranh chấp tăng thêm, kéo dài sự cố.

### 8.1. Bằng chứng cần có

| Quan sát | Kết quả giả định | Điều được chứng minh |
|---|---|---|
| Pool active/max | 80/80 trong thời gian lỗi | Pool chạm giới hạn |
| Pool pending và borrow wait | Tăng đồng thời với timeout | Request thực sự chờ pool |
| Thời gian giữ connection | Trung bình tăng từ 0,25 s lên 2 s | Năng lực phục vụ mỗi connection giảm |
| Trace/query | Span query chờ lock kéo dài | Cơ chế làm connection bị giữ |
| Retry | Số lần gọi tăng sau khi timeout bắt đầu | Yếu tố khuếch đại tải |
| Sau khi xử lý lock/query | Hold time giảm, pending rút, timeout giảm | Kết quả phù hợp với giả thuyết |

### 8.2. Phép kiểm chứng và quyết định xử lý

1. Đối chiếu thời điểm query chờ lock với thời gian giữ connection, pool pending và timeout. Các chuỗi phải cùng cửa sổ và đúng database/replica.
2. Kiểm tra giả thuyết cạnh tranh: pool leak, transaction không đóng, traffic tăng bất thường hoặc một replica nhận phần lớn tải.
3. Giảm retry hoặc giới hạn concurrency ở caller để ngăn khuếch đại. Theo dõi request rate thực tế và tác động tới các endpoint khác.
4. Xử lý nguyên nhân database đã được xác nhận, chẳng hạn lock kéo dài hoặc query plan bất thường, theo quy trình của đội database.
5. Quan sát hold time, active, pending, borrow wait, query latency và SLO. Khi hold time giảm, pending phải rút và timeout phải giảm theo dự đoán.

Tăng pool từ 80 lên 120 có thể được dùng như một biện pháp có điều kiện nếu database còn headroom và thử nghiệm chứng minh an toàn. Tuy nhiên, đây không phải bằng chứng đã loại bỏ nguyên nhân giữ connection lâu. Nếu database đang nghẽn, tăng pool có thể làm số truy vấn đồng thời tăng và khiến tình trạng nặng hơn.

Kết luận mẫu:

> Nguyên nhân gốc là truy vấn X giữ connection lâu do chờ lock Y. Ở lưu lượng khoảng 60 request/giây và thời gian giữ connection trung bình khoảng 2 giây, nhu cầu đồng thời ước tính khoảng 120, vượt pool tối đa 80. Pool active chạm max, pending và borrow timeout tăng; trace xác nhận thời gian chờ lock nằm trong khoảng giữ connection. Sau khi xử lý lock và giới hạn retry, hold time giảm, pending rút và timeout trở về mức nền. Retry là yếu tố khuếch đại; cấu hình cảnh báo thiếu borrow wait là khoảng trống phát hiện.

## 9. Thu thập snapshot có kiểm soát

Snapshot chỉ hữu ích nếu biết nó được lấy từ đâu, lúc nào và bằng lệnh nào. Trước khi chạy lệnh, xác nhận quyền truy cập, PID, namespace, dung lượng đĩa và tác động dự kiến. Dùng công cụ sẵn có trước; chỉ tăng mức chẩn đoán khi dữ liệu nhẹ không đủ phân biệt giả thuyết.

Ví dụ lệnh Linux/cgroup v2 dưới đây là mẫu. Đường dẫn, quyền và tên file cần điều chỉnh theo môi trường. Chạy trong namespace phù hợp với tiến trình đang điều tra.

~~~bash
# Thời điểm và danh tính môi trường
date -Is
hostname
cat /proc/1/cgroup

# Giới hạn và mức dùng cgroup v2 (nếu các file này được mount tại đây)
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max

# Thông tin tiến trình JVM
PID=12345
cat /proc/$PID/limits
ls /proc/$PID/fd | wc -l
ps -o pid,ppid,nlwp,etime,%cpu,%mem,rss,vsz,cmd -p "$PID"
ss -s

# Snapshot JVM có chi phí tương đối thấp hơn heap dump
jcmd "$PID" GC.heap_info
jcmd "$PID" Thread.print -l

# Chỉ dùng khi NMT đã được bật lúc JVM khởi động
jcmd "$PID" VM.native_memory summary
~~~

Lưu ý:

- PID trong container có thể khác PID trên host. Xác minh PID và namespace trước khi gọi jcmd.
- Các lệnh jcmd vẫn có thể gây tải hoặc pause; đánh giá trên runtime/version và tình trạng hiện tại.
- Thread dump chứa thông tin nội bộ, tên lớp, SQL hoặc dữ liệu nhạy cảm trong stack. Lưu ở vị trí hạn chế quyền truy cập.
- NMT summary chỉ có ích khi NMT đã bật từ lúc khởi động. Không coi lỗi lệnh là bằng chứng rằng native memory không tăng.
- Heap dump, class histogram nặng, profiler, strace hoặc packet capture có thể tạo tải, pause hoặc dữ liệu lớn. Chỉ dùng khi cần và có người chịu trách nhiệm theo dõi.
- Không thu thập lặp vô hạn. Đặt số lần, khoảng cách, dung lượng tối đa và tiêu chí dừng.

### 9.1. Đặt tên và lưu artifact

Mỗi artifact nên có tên ổn định, ví dụ:

~~~text
<incident-id>_<service>_<pod>_<utc-timestamp>_<artifact-type>.<ext>
INC-2026-0412_api-01_pod-a_2026-12-05T031500Z_thread-dump.txt
~~~

Ghi metadata kèm artifact:

- Incident ID, service, version, pod/node, PID và container ID nếu có.
- Timestamp và timezone; công cụ, phiên bản và câu lệnh đã chạy.
- Người thu thập, lý do thu thập và tác động quan sát được.
- Kích thước file, checksum nếu quy trình yêu cầu và vị trí lưu.
- Nhãn dữ liệu nhạy cảm, thời hạn lưu và danh sách người được phép truy cập.

Không đính kèm heap dump, thread dump hoặc log thô vào ticket công khai. Artifact có thể chứa token, địa chỉ nội bộ, truy vấn, dữ liệu người dùng hoặc nội dung request. Chia sẻ link có kiểm soát và chỉ trích đoạn cần thiết vào báo cáo.

## 10. Runbook xử lý sự cố cạn tài nguyên

Runbook dưới đây là khung thao tác. Ngưỡng cảnh báo, tên dashboard, lệnh và người trực phải được điền theo từng dịch vụ trước khi đưa vào sử dụng.

### Bước 0 — Kích hoạt và phân vai

Kích hoạt khi có SLO/error budget burn, timeout hoặc rejection tăng, resource limit bị chạm, OOM/restart lặp lại, hoặc cảnh báo nội bộ đã được xác nhận.

Chỉ định:

- **Incident commander:** điều phối, xác định mức độ ưu tiên và quyết định thay đổi có rủi ro.
- **Service owner:** hiểu luồng request, cấu hình và hành vi ứng dụng.
- **Runtime/Platform operator:** kiểm tra JVM, container, node và giới hạn hệ điều hành.
- **Scribe:** giữ timeline, ghi lệnh, thay đổi, kết quả và quyết định.

Nếu sự cố đang ảnh hưởng người dùng, ưu tiên bảo vệ SLO và ngăn lan rộng. Không trì hoãn biện pháp giảm thiểu cần thiết chỉ để thu thập một bộ dữ liệu hoàn hảo.

### Bước 1 — Xác định tác động và phạm vi

1. Ghi thời điểm bắt đầu, dịch vụ, phiên bản, vùng, endpoint và nhóm người dùng bị ảnh hưởng.
2. Xác định pod/node/PID bị ảnh hưởng; so sánh replica khỏe và replica lỗi.
3. Ghi tỷ lệ lỗi, p50/p95/p99, throughput và queue depth.
4. Kiểm tra release, cấu hình, quota, feature flag, traffic và thay đổi downstream gần thời điểm bắt đầu.
5. Chỉ định một người cập nhật timeline để mọi người dùng cùng mốc thời gian.

**Đầu ra:** phạm vi sự cố và mốc thời gian ban đầu.

### Bước 2 — Xác định tài nguyên đang chạm giới hạn

1. Xác định loại tài nguyên qua metric và thông báo lỗi: CPU, heap, native memory, thread/PID, FD, socket, pool hay queue.
2. Ghi giá trị hiện tại, giới hạn, tốc độ thay đổi và thời gian tới giới hạn nếu có thể ước lượng.
3. Xác nhận ranh giới: JVM, process, container/cgroup, node hay dịch vụ bên ngoài.
4. Kiểm tra counter reset, missing data, sampling và khác biệt đơn vị.
5. Tránh chạy snapshot nặng khi hệ thống đang ở sát ngưỡng OOM hoặc mất khả năng phục vụ.

**Đầu ra:** tài nguyên, giới hạn và phạm vi chịu ảnh hưởng đã được xác nhận.

### Bước 3 — Bảo toàn bằng chứng tối thiểu

1. Lưu dashboard/metric trong cửa sổ trước, trong và sau sự cố.
2. Lưu log lỗi có timestamp và trace đại diện cho request thành công/lỗi.
3. Thu thập snapshot nhẹ, có giới hạn: cgroup counters, process limits, số FD, pool/executor metrics, heap summary hoặc thread dump khi cần.
4. Ghi rõ lệnh, PID, pod, thời điểm và người thực hiện.
5. Nếu phải restart hoặc scale down ngay, lưu những dữ liệu có nguy cơ biến mất trước khi thao tác, nếu việc đó không làm chậm khôi phục an toàn.

**Đầu ra:** bộ bằng chứng ban đầu có thể truy xuất và đối chiếu.

### Bước 4 — Đưa ra giả thuyết và phép phân biệt

1. Viết giả thuyết theo cấu trúc điều kiện → cơ chế → tác động.
2. Nêu ít nhất một giả thuyết cạnh tranh.
3. Liệt kê bằng chứng ủng hộ, phản bác và dữ liệu còn thiếu.
4. Chọn phép kiểm chứng có chi phí thấp nhất nhưng phân biệt được các giả thuyết.
5. Xác định người thực hiện, thời hạn, tiêu chí thành công và điều kiện dừng.

**Đầu ra:** giả thuyết có thể kiểm chứng và kế hoạch thu thập dữ liệu tiếp theo.

### Bước 5 — Giảm thiểu có kiểm soát

Chọn hành động theo cơ chế đã có bằng chứng. Ví dụ:

| Cơ chế | Biện pháp có thể cân nhắc | Theo dõi rủi ro |
|---|---|---|
| Tải đầu vào vượt công suất | Rate limit, load shedding, giảm concurrency, tắt tác vụ không thiết yếu | Lỗi từ chối có chủ đích, công bằng giữa tenant |
| Downstream chậm làm giữ tài nguyên | Giảm retry, giới hạn in-flight, timeout/deadline phù hợp, xử lý downstream | Tải chuyển sang tầng khác, request bị bỏ |
| Queue tăng không giới hạn | Giới hạn queue, backpressure, reject có kiểm soát | Mất tác vụ, retry storm từ producer |
| Cache/buffer tăng vượt dự kiến | Giới hạn kích thước, TTL, eviction hoặc tạm dừng producer | Cache miss, tải đột biến lên nguồn dữ liệu |
| Leak đã xác nhận | Tắt đường tạo leak hoặc giảm phạm vi tác vụ gây leak; restart có kế hoạch nếu cần | Mất bằng chứng, tái phát sau restart |
| CPU bị throttling | Điều chỉnh quota hoặc phân bố tải sau khi xác nhận node và quota còn khả năng đáp ứng | Ảnh hưởng workload khác và chi phí |

Với mỗi thay đổi, ghi cấu hình trước/sau, thời điểm, phạm vi, người phê duyệt theo quy trình vận hành và phương án rollback. Chỉ thay đổi một biến chính trong mỗi phép thử khi điều kiện cho phép. Nếu cần nhiều thay đổi để bảo vệ dịch vụ, ghi rõ thay đổi nào nhằm giảm thiểu và thay đổi nào nhằm kiểm chứng.

Không tăng mọi giới hạn cùng lúc. Mỗi giới hạn phải được xem xét cùng tài nguyên phía sau và giới hạn của container/node. Không restart hàng loạt khi chưa hiểu khả năng tái kết nối, warm-up và tải dồn vào replica còn lại.

**Đầu ra:** dịch vụ được giảm áp lực với rủi ro đã được theo dõi.

### Bước 6 — Xác nhận phục hồi

Không đánh dấu phục hồi chỉ vì một metric đã giảm. Kiểm tra cả:

- SLO: error rate, latency và throughput trở về phạm vi chấp nhận được.
- Tài nguyên: mức dùng có headroom; không tiếp tục tăng; không chạm giới hạn mới.
- Hàng đợi/pool: pending, borrow wait, queue age và rejection đã rút về nền.
- Downstream: database, cache, message broker hoặc API phụ thuộc không bị đẩy vào tình trạng nghẽn mới.
- Replica: số instance khỏe, phân bố tải và khả năng chịu một replica lỗi.
- Tái phát: theo dõi đủ lâu để bao phủ chu kỳ tải hoặc tác vụ nền liên quan.

So sánh sau can thiệp với dự đoán của giả thuyết. Nếu lỗi giảm nhưng dấu hiệu cơ chế vẫn còn, có thể chỉ mới giảm triệu chứng. Nếu biện pháp có tác động dự đoán nhưng không đủ để phục hồi, cập nhật giả thuyết và tiếp tục điều tra.

**Đầu ra:** trạng thái phục hồi được xác nhận bằng nhiều chỉ số.

### Bước 7 — Đóng sự cố và chuyển sang khắc phục lâu dài

1. Ghi thời điểm dịch vụ ổn định và thời gian theo dõi sau phục hồi.
2. Chốt nguyên nhân gốc, yếu tố góp phần và giả thuyết đã bị bác bỏ.
3. Gắn artifact, dashboard, trace và change record liên quan.
4. Tạo việc khắc phục có owner, hạn hoàn thành và tiêu chí nghiệm thu.
5. Cập nhật cảnh báo, dashboard, capacity plan, timeout/retry budget, giới hạn và hướng dẫn trực nếu cần.
6. Diễn tập lại runbook trong staging hoặc game day để kiểm tra khả năng thực thi.

**Đầu ra:** hồ sơ sự cố và các hành động ngăn tái diễn có người chịu trách nhiệm.

## 11. Mẫu ghi chép nguyên nhân gốc

Điền mẫu này khi kết thúc điều tra. Nếu một mục chưa biết, ghi “chưa xác định” và nêu dữ liệu cần bổ sung.

~~~text
INCIDENT ID:
Dịch vụ / phiên bản:
Thời gian bắt đầu - kết thúc (UTC):
Phạm vi ảnh hưởng:
Tác động người dùng / SLO:

Triệu chứng:
Tài nguyên và ranh giới bị cạn:
Giới hạn thực tế:
Giá trị / tốc độ / cửa sổ đo:

Nguyên nhân gốc:
Cơ chế trực tiếp:
Yếu tố góp phần:
Khoảng trống phát hiện:

Bằng chứng ủng hộ:
Bằng chứng phản bác đã kiểm tra:
Giả thuyết cạnh tranh:
Phép kiểm chứng:
Kết quả trước / sau can thiệp:
Mức độ tin cậy và giới hạn dữ liệu:

Biện pháp giảm thiểu:
Rủi ro và rollback:
Tiêu chí xác nhận phục hồi:
Thời gian theo dõi sau phục hồi:

Artifact / dashboard / trace:
Thay đổi cấu hình hoặc release:
Hành động khắc phục:
Owner / hạn hoàn thành / tiêu chí nghiệm thu:
Ngày review runbook:
Người ghi:
~~~

### 11.1. Cách viết câu kết luận

Một câu kết luận có thể kiểm chứng thường có cấu trúc:

> Trong [điều kiện tải/cấu hình], [thành phần] tạo ra [cơ chế], làm [tài nguyên] chạm [giới hạn], dẫn đến [tác động]. Bằng chứng [nguồn và mốc thời gian] xác nhận chuỗi này; sau [can thiệp], [chỉ số dự đoán] thay đổi theo hướng [kết quả]. [Yếu tố góp phần] làm sự cố nặng hơn. Mức độ tin cậy là [mức], với giới hạn dữ liệu [mô tả].

Tránh viết “do hệ thống quá tải”, “do thiếu RAM”, “do database chậm” nếu không kèm số liệu, thành phần, cơ chế và phạm vi. Không gán lỗi cho cá nhân; tập trung vào điều kiện kỹ thuật, quyết định thiết kế, tín hiệu phát hiện và quy trình.

## 12. Những sai lầm làm kết luận thiếu tin cậy

| Sai lầm | Vì sao gây sai lệch | Cách sửa |
|---|---|---|
| Kết luận từ một biểu đồ | Không nối được tài nguyên với thành phần và tác động | Ghép metrics, logs, traces và snapshot |
| Chỉ nhìn giá trị trung bình | Che mất tail latency, burst và replica lệch tải | Xem p95/p99, histogram và từng replica |
| Nhầm host với container | Host còn tài nguyên nhưng cgroup đã bị giới hạn | Đọc quota, memory limit và counters đúng namespace |
| Coi heap usage cao là leak | Có thể chỉ là allocation pressure hoặc live set hợp lệ | So sánh sau GC và retained object |
| Coi thread WAITING là thread lỗi | Chờ là trạng thái bình thường trong nhiều executor/pool | Kiểm tra stack, thời gian, nguồn tạo và tiến triển |
| Tăng pool/queue để hết lỗi | Có thể chuyển điểm nghẽn sang downstream và tăng latency | Đo thời gian giữ tài nguyên và năng lực tầng sau |
| Restart trước khi ghi bằng chứng | Mất snapshot và làm thay đổi trạng thái | Lưu dữ liệu nhẹ trước nếu không cản trở khôi phục |
| Thay nhiều thông số cùng lúc | Không biết thay đổi nào tạo ra kết quả | Ghi change log và cô lập biến khi có thể |
| Dùng metric sau sự cố để suy ngược | Counter reset, dữ liệu bị sampling hoặc trạng thái đã đổi | Lưu time series và artifact ngay trong sự cố |
| Kết luận từ một lần thành công | Có thể là ngẫu nhiên hoặc tải đã giảm | Theo dõi đủ lâu và thử lại trong điều kiện tương đương |

## 13. Kiểm tra runbook trước khi đưa vào trực

Runbook chỉ hữu ích khi người trực có thể thực hiện được trong môi trường thật. Trước khi công bố:

- Tên dashboard, alert, service, namespace và lệnh đã được xác minh.
- Có người chịu trách nhiệm và kênh escalation cho từng tầng phụ thuộc.
- Lệnh có giới hạn tác động, timeout, số lần chạy và vị trí lưu output.
- Đã thử với quyền của người trực, không chỉ quyền administrator.
- Có hướng dẫn xác minh PID/container và phân biệt host với namespace.
- Có quy định xử lý artifact nhạy cảm, retention và quyền truy cập.
- Có tiêu chí dừng chẩn đoán khi tải hoặc độ trễ tăng thêm.
- Có tiêu chí rollback và điều kiện phục hồi rõ ràng.
- Đã diễn tập ít nhất một kịch bản bão hòa tài nguyên trong staging hoặc game day.
- Có owner và ngày review sau thay đổi lớn về runtime, framework, quota hoặc kiến trúc.

Một lần diễn tập nên kiểm tra cả tình huống thiếu dữ liệu: dashboard mất metric, jcmd không attach được, container restart trước khi thu thập snapshot hoặc downstream không cung cấp trace. Người trực cần biết cách ghi nhận giới hạn bằng chứng và tiếp tục khôi phục an toàn.

## 14. Checklist nhanh khi kết thúc điều tra

- [ ] Đã mô tả tác động và phạm vi theo thời gian.
- [ ] Đã xác định ranh giới và giới hạn tài nguyên thực tế.
- [ ] Đã ghép ít nhất hai nguồn bằng chứng độc lập.
- [ ] Đã nối tải, thời gian giữ tài nguyên, hàng đợi và lỗi thành cơ chế hợp lý.
- [ ] Đã xem xét giả thuyết cạnh tranh và ghi bằng chứng phản bác.
- [ ] Đã phân biệt nguyên nhân gốc với yếu tố góp phần.
- [ ] Đã ghi thay đổi giảm thiểu, rủi ro và kết quả trước/sau.
- [ ] Đã xác nhận phục hồi bằng SLO, tài nguyên và downstream.
- [ ] Đã lưu artifact kèm timestamp, nguồn, quyền truy cập và retention.
- [ ] Đã tạo hành động khắc phục có owner, deadline và tiêu chí nghiệm thu.
- [ ] Đã cập nhật và kiểm tra runbook bằng một lần diễn tập.

Nguyên nhân gốc được chứng minh khi bằng chứng giải thích được cả việc tài nguyên bị cạn lẫn tác động lên dịch vụ, đồng thời kết quả của phép kiểm chứng phù hợp với dự đoán. Runbook hoàn chỉnh khi người trực khác có thể dùng nó để tái dựng timeline, chọn đúng phép kiểm tra, giảm thiểu có kiểm soát và ghi lại kết quả mà không phải dựa vào trí nhớ của người đã xử lý sự cố.
