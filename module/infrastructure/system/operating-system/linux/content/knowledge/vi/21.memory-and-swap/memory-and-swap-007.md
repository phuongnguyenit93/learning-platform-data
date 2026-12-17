# Chẩn đoán OOM killer, rò rỉ bộ nhớ và áp lực bộ nhớ

## 1. Bắt đầu từ hiện tượng, giữ lại chứng cứ

Một tiến trình biến mất, một service tự khởi động lại và một máy chậm do bộ nhớ có thể liên quan, nhưng không phải cùng một sự cố. Linux còn có nhiều phạm vi tài nguyên: toàn host, cgroup của service/container và các giới hạn của riêng tiến trình.

Cách chẩn đoán cần trả lời lần lượt:

~~~text
Điều gì đã xảy ra, lúc nào, với đối tượng nào?
  → Tiến trình tự báo lỗi, bị signal hay bị một bộ quản lý dừng?
    → Có bằng chứng OOM/pressure ở phạm vi nào?
      → Thành phần bộ nhớ nào tăng theo thời gian?
        → Tăng có phù hợp lượng công việc không?
          → Biện pháp giảm tác động và cách xác minh nguyên nhân
~~~

Không bắt đầu bằng việc xóa cache, tắt swap hoặc chỉnh ưu tiên OOM. Các thay đổi đó có thể làm biến mất trạng thái cần quan sát hoặc tăng áp lực.

Sau bài này, bạn có thể:

- Phân biệt kernel OOM, cgroup OOM, systemd-oomd và lỗi cấp phát ENOMEM.
- Đọc log để xác định tác nhân gọi OOM, nạn nhân và phạm vi bị giới hạn.
- Kết hợp MemAvailable, paging, PSI, số liệu tiến trình và cgroup.
- Phân biệt RSS, PSS, VIRT, cache, bộ nhớ giữ lại và nghi ngờ rò rỉ.
- Thu thập chuỗi số liệu có danh tính tiến trình, thời gian và đơn vị.
- Thực hành quan sát một tiến trình nhỏ có giới hạn, không ép hệ thống OOM.
- Đề xuất giảm tác động và sửa nguyên nhân dựa trên chứng cứ.

Môi trường thực hành là VM Ubuntu riêng. Các mục đọc log có thể dùng dữ liệu đã có; không yêu cầu tạo một sự cố OOM để có log. Lab chỉ cấp phát hữu hạn 16 MiB dữ liệu thử bên cạnh bộ nhớ của interpreter, rồi tự kết thúc.

## 2. Bốn nhóm hiện tượng dễ bị nhầm

| Nhóm | Cơ chế chính | Chứng cứ cần tìm |
|---|---|---|
| Kernel OOM theo tài nguyên toàn hệ thống hoặc phạm vi cấp phát | Kernel không giải quyết được một tình huống thiếu bộ nhớ theo điều kiện cấp phát, chọn nạn nhân phù hợp | Kernel log, phạm vi/constraint, victim và số liệu tài nguyên |
| Memory cgroup OOM | Một cgroup hoặc tổ tiên đạt ràng buộc bộ nhớ mà reclaim không đáp ứng | Kernel log có ngữ cảnh memcg, giới hạn và thay đổi events đúng cgroup |
| Userspace OOM manager | Một chương trình như systemd-oomd chủ động kết thúc workload theo chính sách | Journal của manager, cgroup được chọn và số liệu chính sách/pressure |
| Lỗi cấp phát trong ứng dụng | malloc/mmap/runtime báo không cấp phát được; ứng dụng có thể tự thoát | Log ứng dụng, errno/exception, process limits, commit và mapping |

Ngoài ra, SIGKILL có thể đến từ quản trị viên, timeout, supervisor, container runtime hoặc chính sách khác. Một chương trình crash do lỗi truy cập bộ nhớ cũng không đồng nghĩa bị OOM killer.

### 2.1. “Killed”, 137 và signal 9 chưa nói ai đã giết

Một shell có thể biểu diễn kết thúc do SIGKILL bằng 128+9=137. Một hệ thống quản lý có thể báo `status=9/KILL` hoặc mã tương đương. Các thông tin này cho biết kiểu kết thúc theo cơ chế báo cáo, chưa xác định nguyên nhân.

Không suy luận:

~~~text
exit 137 → chắc chắn kernel OOM → chắc chắn chương trình bị leak
~~~

Ba mệnh đề cần ba nhóm chứng cứ khác nhau. Một wrapper cũng có thể trả 137 theo logic riêng, vì vậy cần đọc ngữ nghĩa của môi trường báo cáo.

Nếu một container runtime có trạng thái OOMKilled, đối chiếu event của runtime với thời điểm, container ID và bằng chứng cgroup/host. Không thay thế toàn bộ chẩn đoán bằng một cột trạng thái.

### 2.2. OOM không bắt buộc đi kèm SwapFree bằng 0

Bộ nhớ có thể không dùng được cho một yêu cầu vì giới hạn cgroup, NUMA/cpuset/memory policy hoặc điều kiện cấp phát cụ thể. Số RAM/swap trống toàn host không đại diện cho mọi giới hạn đó.

Ngược lại, không phải mọi lần cấp phát thất bại đều kích hoạt OOM killer. Một số đường cấp phát có thể trả lỗi mà không chọn giết tiến trình. Đừng đợi thấy log “Killed process” mới xem xét ENOMEM.

Trên một hệ thống phức tạp, cần biết allocation order, vùng/nút được phép và ràng buộc liên quan trước khi kết luận “kernel giết sai dù còn RAM”. Bài tập trung vào chẩn đoán host/cgroup thường gặp, không đưa công thức chọn nạn nhân cho mọi kernel.

### 2.3. Leak là giả thuyết về vòng đời dữ liệu

Rò rỉ bộ nhớ xảy ra khi tài nguyên không được giải phóng theo vòng đời dự kiến. Trong ngôn ngữ quản lý bộ nhớ, đối tượng vẫn được tham chiếu ngoài chủ đích cũng có thể làm dữ liệu tồn tại vô hạn.

RSS tăng là một triệu chứng, không tự xác định leak. Nó còn có thể là:

- Cache hợp lệ đang warm up tới giới hạn.
- Số request đồng thời hoặc hàng đợi tăng.
- Dataset lớn hơn trước.
- Allocator giữ vùng đã giải phóng để tái sử dụng.
- Thread/process mới, mapping hoặc thư viện native.
- Copy-on-write sau fork.
- Một pha batch có đỉnh tạm thời.

Cần so sánh cùng workload và xem dữ liệu còn được giữ bởi đối tượng/stack nào. Việc restart làm RAM giảm chứng minh tiến trình đã trả tài nguyên khi kết thúc, không tự chỉ ra lỗi ở dòng code nào.

## 3. Xử lý ban đầu khi dịch vụ đang bị ảnh hưởng

### 3.1. Đặt mục tiêu phục hồi và điều tra song song

Nếu dịch vụ đang lỗi, ưu tiên biện pháp có kiểm soát theo quyền và quy trình vận hành: giảm lượng công việc, giảm concurrency, tạm hoãn batch hoặc chuyển tải sang instance đủ tài nguyên.

Thu thập gói chứng cứ ngắn trước restart nếu điều kiện cho phép. Không chạy profiler nặng, heap dump rất lớn hoặc quét toàn host liên tục khi máy đang sát ngưỡng.

Một gói tối thiểu gồm:

| Nhóm | Nội dung |
|---|---|
| Danh tính | Host/VM, boot, unit/container, PID và thời điểm bắt đầu |
| Thời gian | Mốc sự cố kèm timezone, khoảng trước/sau |
| Ảnh hưởng | Request lỗi, latency, worker chết, restart bao nhiêu lần |
| Tài nguyên | Host memory/swap/PSI, số liệu workload đúng phạm vi |
| Bằng chứng kết thúc | Kernel log, manager log, app log, exit/signal |
| Cấu hình | Memory/cgroup/process limit và thay đổi gần đây |
| Biện pháp | Đã giảm tải, restart hoặc chỉnh gì, kết quả nào |

Nếu phải phục hồi trước khi lấy đủ, ghi rõ phần mất chứng cứ. Không trì hoãn cứu dịch vụ chỉ để hoàn thành bảng, nhưng cũng không báo nguyên nhân đã xác nhận khi chưa có dữ liệu.

### 3.2. Ghi thời gian, boot và ảnh tổng thể

~~~bash
date -Is
uptime
uname -r
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
vmstat 1 6
~~~

Ghi timezone và đồng bộ thời gian khi đối chiếu với monitoring bên ngoài. Một ảnh free sau khi nạn nhân đã bị giết có thể rất thoáng vì kernel vừa thu hồi tài nguyên; không dùng nó để phủ nhận sự thiếu bộ nhớ vài giây trước.

Nếu journal có sẵn:

~~~bash
journalctl --list-boots --no-pager
~~~

Khi điều tra một lần boot trước, chọn đúng boot. Log cũ có thể không tồn tại nếu journal chỉ lưu tạm, đã rotate hoặc không được chuyển tới hệ thống tập trung. “Không tìm thấy log” cần được ghi là giới hạn dữ liệu, không tự tương đương “không có OOM”.

### 3.3. Đọc kernel log trong cửa sổ vừa đủ

Ví dụ đọc 30 phút gần đây trong boot hiện tại:

~~~bash
sudo journalctl -k -b --since '-30 minutes' -o short-iso --no-pager
~~~

Đọc bản đầy đủ của cửa sổ này trước khi chỉ giữ những dòng khớp từ khóa. Có thể tìm sơ bộ:

~~~bash
sudo journalctl -k -b --since '-30 minutes' -o short-iso --no-pager |
  grep -Ei 'out of memory|oom-kill|killed process|memory cgroup'
~~~

Pipeline lọc chỉ giúp định vị; nó có thể bỏ các dòng bảng tác vụ, thông tin NUMA/cpuset và ngữ cảnh quan trọng. Không coi grep không khớp là bằng chứng phủ định mọi loại kill.

Nếu sự cố ở boot trước và log còn:

~~~bash
sudo journalctl -k -b -1 -o short-iso --no-pager
~~~

`dmesg` cũng có thể hữu ích cho kernel ring buffer hiện tại, nhưng có hạn về quyền, dung lượng và cách biểu diễn thời gian. Không đổi chính sách đọc log toàn hệ thống chỉ để làm bài; dùng quyền được cấp hoặc nguồn log vận hành.

### 3.4. Đọc trạng thái và log đúng service

Đặt tên unit đã biết, không dùng tên ví dụ trên một service bất kỳ:

~~~bash
diag_unit='ten-unit-da-xac-minh.service'
systemctl status "$diag_unit" --no-pager -l
systemctl show "$diag_unit" \
  -p MainPID -p ControlGroup -p Result \
  -p ExecMainCode -p ExecMainStatus -p NRestarts
sudo journalctl -u "$diag_unit" -b --since '-30 minutes' \
  -o short-iso --no-pager
~~~

`MainPID` hiện tại có thể là tiến trình mới sau restart; PID trong log OOM thuộc tiến trình đã chết. `Result` có thể phản ánh lần chạy gần nhất và thay đổi sau các thao tác sau đó. Gắn các trường vào cùng timeline thay vì ghép tùy ý.

Nếu systemd/version không có một property, ghi thiếu trường và dùng log/cgroup tương ứng. Không coi một giá trị trống là số 0, không tự nâng cấp systemd chỉ để có đúng output trong bài.

## 4. Đọc một bản ghi OOM mà không kết tội nhầm

### 4.1. Tác nhân đang xin cấp phát khác nạn nhân

Kernel log có thể có thông tin dạng “X invoked oom-killer”, rồi ở phần sau ghi “Killed process Y”. X là ngữ cảnh dẫn tới đường OOM, Y là tiến trình được chọn làm nạn nhân. Không bắt buộc X và Y trùng nhau.

Y cũng không tự là chương trình gây ra toàn bộ áp lực. Nó có thể là tiến trình lớn trong phạm vi được xét, hoặc chịu ưu tiên chọn nạn nhân khác. Một workload khác có thể tạo burst làm hệ thống đi tới tình trạng hiện tại.

Tìm các dữ kiện:

- Thời điểm và boot.
- Constraint/phạm vi, cgroup/memcg hoặc policy nếu được in.
- PID, tên tiến trình bị chọn.
- Các thành phần bộ nhớ được log ghi tại thời điểm đó.
- Các process khác và workload đồng thời.
- Sự kiện restart/suy giảm ứng dụng ngay sau đó.

Tên tiến trình có thể bị rút gọn và không phải định danh duy nhất. PID có thể được dùng lại. Đối chiếu unit/container, start time và phiên bản triển khai khi có dữ liệu.

### 4.2. Ví dụ memcg: đọc ý nghĩa, không học thuộc chuỗi

Đoạn sau là minh họa đã rút gọn; không phải log chuẩn của mọi kernel:

~~~text
14:03:10 ... oom-kill:constraint=CONSTRAINT_MEMCG,...,
               oom_memcg=/system.slice/report.service,...
14:03:10 ... Memory cgroup out of memory: Killed process 4812 (report-worker) ...
14:03:11 ... report.service: A process of this unit has been killed by the OOM killer.
~~~

Điều có thể kết luận khi log thật xác nhận cùng sự kiện:

- Có một đường kernel OOM gắn với phạm vi cgroup được nêu.
- Tiến trình 4812 là nạn nhân trong sự kiện đó.
- Cần đọc giới hạn của report.service và các cgroup tổ tiên.
- Cần đối chiếu workload/số liệu trước 14:03:10.

Chưa thể kết luận:

- Host đã hết mọi RAM và swap.
- Worker 4812 chắc chắn leak.
- Tăng RAM host sẽ tự nâng giới hạn của service.
- Chỉ số memory hiện tại sau restart chính là đỉnh trước kill.

### 4.3. OOM score là heuristic, không phải tỷ lệ xác suất

Có thể đọc, không thay đổi:

~~~bash
cat "/proc/$diag_pid/oom_score"
cat "/proc/$diag_pid/oom_score_adj"
~~~

Chỉ dùng khi `diag_pid` đã được xác minh như phần 6. `oom_score_adj` ảnh hưởng lựa chọn nạn nhân, có khoảng -1000 đến 1000; -1000 là mức bảo vệ đặc biệt khỏi lựa chọn OOM của kernel theo cơ chế này. Điểm không phải phần trăm RAM, không phải xác suất bị giết, cũng không dự báo chắc nạn nhân ở mọi phạm vi. Xem [proc_pid_oom_score_adj(5)](https://man7.org/linux/man-pages/man5/proc_pid_oom_score_adj.5.html).

Không đặt mọi service quan trọng thành -1000 để “sửa OOM”. Cách đó không tạo thêm tài nguyên, có thể dồn hậu quả sang workload khác và không tương đương bảo vệ trước userspace killer, administrator hay sự cố máy.

Lab không ghi vào các trường này.

## 5. Đọc bộ nhớ toàn hệ thống theo ý nghĩa từng trường

### 5.1. Ít MemFree chưa đồng nghĩa thiếu bộ nhớ

Linux sử dụng RAM cho nhiều loại cache và cấu trúc quản lý. Một phần có thể thu hồi tùy điều kiện, nhưng không phải mọi byte “cache” đều được trả tức thì với chi phí bằng 0.

~~~bash
free -h
awk '/^(MemTotal|MemFree|MemAvailable|Buffers|Cached|Shmem|Slab|SReclaimable|SUnreclaim|SwapTotal|SwapFree|SwapCached|CommitLimit|Committed_AS):/' /proc/meminfo
~~~

Các điểm cần giữ:

| Trường/nhóm | Cách đọc phục vụ chẩn đoán |
|---|---|
| MemAvailable | Ước lượng dư địa cho công việc mới; không phải một phần RAM đã đặt riêng |
| MemFree | Trang RAM hiện chưa sử dụng, chỉ là một phần bức tranh |
| Cached/Buffers | Các dạng cache/buffer, cần xét reclaim và hoạt động I/O |
| Shmem | Liên quan bộ nhớ chia sẻ/tmpfs, không coi toàn bộ là cache tệp đĩa dễ bỏ |
| Slab | Bộ nhớ cho các cấu trúc kernel; cần phân biệt phần reclaimable và unreclaimable |
| SwapTotal/SwapFree | Dung lượng swap toàn hệ thống, chưa phản ánh hạn mức của từng workload |
| SwapCached | Có thể chồng lấp giữa trang ở RAM và một bản còn trong swap |
| CommitLimit/Committed_AS | Commit kế toán theo chính sách, khác số byte đang resident |

Không cộng các trường như các phần hoàn toàn độc lập. Tên trường và khả năng xuất hiện phụ thuộc kernel/config. Tham khảo [proc_meminfo(5)](https://man7.org/linux/man-pages/man5/proc_meminfo.5.html).

Một MemAvailable thấp cần được kết hợp xu hướng và tác động. Một MemAvailable cao sau kill không phủ nhận áp lực trước kill. Cũng không dùng một tỷ lệ “RAM used 90%” làm kết luận chung khi chưa biết dashboard tính used thế nào.

### 5.2. Swap Used là lượng tồn, si/so là dòng hoạt động

~~~bash
vmstat 1 10
~~~

Trong cách dùng này, dòng đầu có các thống kê tốc độ trung bình từ boot; các dòng sau theo khoảng một giây. Các số process/memory vẫn là ảnh tức thời. Chú ý si/so, runnable/blocked và I/O cùng xu hướng. Xem [vmstat(8)](https://man7.org/linux/man-pages/man8/vmstat.8.html).

Swap Used cao có thể giữ trang lạnh từ trước. Swap Used thấp không loại trừ áp lực reclaim ở thời điểm khác hoặc trong cgroup. Paging liên tục với latency tăng là tín hiệu khác hẳn một số tồn tĩnh.

`wa` cao một mình không chỉ ra mọi I/O đều do swap; cần đối chiếu storage, workload đọc/ghi và paging. Major page fault cũng có thể liên quan tệp, không chỉ swap.

Không chạy swapoff để làm sạch cột Used trong lúc chẩn đoán. Nó có thể tạo thêm nhu cầu RAM/I/O ngay khi hệ thống đang yếu.

### 5.3. PSI đo thời gian bị cản trở, không đo tỷ lệ RAM

Nếu kernel cung cấp:

~~~bash
cat /proc/pressure/memory
cat /proc/pressure/io
~~~

Một output minh họa:

~~~text
some avg10=12.50 avg60=5.20 avg300=1.10 total=123456789
full avg10=2.10 avg60=0.80 avg300=0.20 total=23456789
~~~

`some` phản ánh thời gian có tác vụ bị stall vì tài nguyên; `full` phản ánh khoảng mọi tác vụ không idle trong phạm vi đều bị stall đồng thời. avg10/60/300 là xu hướng theo cửa sổ thời gian, total là bộ đếm thời gian tích lũy theo microsecond. Không đọc 12.50 thành “12.5% RAM đang dùng”. Xem [Pressure Stall Information](https://docs.kernel.org/accounting/psi.html).

Không có một ngưỡng PSI đúng cho mọi SLA. So sánh với mức bình thường của workload, latency và thời gian kéo dài. Một burst ngắn có thể bị làm mờ trong avg60/300; dữ liệu giám sát có khoảng lấy mẫu và retention phù hợp sẽ hữu ích hơn một ảnh sau sự cố.

Nếu PSI không khả dụng, ghi giới hạn quan sát. Không coi tệp thiếu là pressure bằng 0.

### 5.4. Các bộ đếm reclaim/fault cần lấy chênh lệch

Đọc thêm khi có nhu cầu:

~~~bash
awk '/^(pgscan|pgsteal|allocstall|pgmajfault|pswpin|pswpout)/' /proc/vmstat
~~~

Đây phần lớn là counter tích lũy, không tự là tốc độ hiện tại. Phải có hai mẫu cùng boot và khoảng thời gian biết trước để đọc delta. Tên chi tiết có thể khác theo kernel.

Ví dụ một counter tăng 1000 trong 10 giây khác tăng 1000 trong 10 giờ. Không so sánh raw total của hai máy boot khác thời điểm để nói máy nào đang chịu áp lực hơn.

Dùng reclaim/fault counters để củng cố bức tranh, không để thay metric dịch vụ. Mục tiêu là biết workload có bị ảnh hưởng vì thiếu tài nguyên ở đúng thời điểm không.

## 6. Đi từ host xuống tiến trình mà không đếm nhầm

### 6.1. Liệt kê ứng viên và giữ danh tính

~~~bash
ps -eo pid,ppid,lstart,rss,vsz,comm --sort=-rss | head -n 16
~~~

Lệnh lấy nhóm đầu theo RSS, không chứng minh người đứng đầu là thủ phạm. `comm` ít chi tiết hơn toàn command line; khi cần argv, phải cân nhắc secret có thể nằm trong tham số và không đưa chúng vào báo cáo công khai.

Với một PID đã biết:

~~~bash
diag_pid=12345
ps -p "$diag_pid" -o pid,ppid,lstart,etime,rss,vsz,comm
cat "/proc/$diag_pid/cgroup"
~~~

12345 chỉ là chỗ điền PID thật, không phải số cố định của bài. Kiểm tra PID thuộc đúng unit/container và thời điểm bắt đầu. Đừng tiếp tục đọc/điều khiển một PID cũ sau khi service restart mà không xác minh lại.

Tổng các dòng RSS có thể đếm nhiều lần các trang dùng chung. Nếu lấy output theo thread rồi cộng memory mỗi dòng, còn có thể đếm lại cùng address space. Không cộng mọi con số top/ps để ép bằng MemTotal.

### 6.2. VIRT, RSS, PSS và private memory

| Khái niệm | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| VSZ/VIRT | Không gian địa chỉ ảo theo công cụ | Không bằng RAM vật lý đã dùng; không tự chứng minh leak |
| RSS/RES | Trang hiện resident trong RAM của tiến trình | Có thể gồm trang shared, không phải toàn bộ chi phí riêng |
| PSS | Phân bổ tỷ lệ trang shared cho các tiến trình chia sẻ | Không bằng toàn bộ bộ nhớ host/cgroup |
| Private Clean/Dirty | Phần mapping hiện được coi private theo thống kê | Không tự chỉ ra ownership của đối tượng ở ngôn ngữ |
| VmSwap | Swap thống kê cho anonymous private theo giao diện status | Không đại diện mọi shmem/swap của service và mọi tiến trình con |
| VmHWM | Mốc RSS cao nhất được ghi trong vòng đời tiến trình | Không phải RSS hiện tại, không bắt buộc giảm sau giải phóng |

Ví dụ ba worker cùng map một thư viện readonly, mỗi RSS có thể tính trang thư viện đó. PSS chia phần trang dùng chung nên phù hợp hơn khi muốn ước lượng phân bổ resident giữa tiến trình. Cgroup accounting lại có quy tắc charge riêng; đừng yêu cầu tổng PSS khớp memory.current.

RSS/VSZ thường được ps biểu diễn theo KiB; kiểm tra header/tài liệu công cụ trước khi quy đổi. `kB` trong các giao diện proc bộ nhớ thông thường tương ứng đơn vị 1024 byte, không lấy số đó để so với dashboard “MB” mà không xem định nghĩa.

### 6.3. Đọc status và smaps_rollup có mục tiêu

~~~bash
awk '/^(Name|Pid|PPid|Threads|VmSize|VmRSS|VmHWM|RssAnon|RssFile|RssShmem|VmSwap):/' "/proc/$diag_pid/status"
~~~

Status thuận tiện cho sàng lọc, nhưng một số trường RSS được cập nhật theo cơ chế có độ xấp xỉ. VmSwap không gồm mọi thành phần shmem. Xem [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Nếu có quyền và kernel hỗ trợ:

~~~bash
awk '/^(Rss|Pss|Pss_Anon|Pss_File|Pss_Shmem|Private_Clean|Private_Dirty|Shared_Clean|Shared_Dirty|Anonymous|Swap|SwapPss):/' "/proc/$diag_pid/smaps_rollup"
~~~

Nếu cần biết mapping nào tăng, đọc `smaps` hoặc dùng `pmap -x` cho đúng PID. Smaps cho biết thống kê mapping, không tự có call stack cấp phát của ứng dụng. PSS và các trường liên quan được mô tả trong [proc_pid_smaps(5)](https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html).

Không đọc toàn bộ smaps của mọi tiến trình mỗi 100 ms. Việc thu thập chi tiết có chi phí, dữ liệu thay đổi trong lúc đọc, và quyền có thể bị giới hạn. Chọn một vài ứng viên, khoảng lấy mẫu đủ dùng và ghi lỗi quyền/tiến trình đã kết thúc.

### 6.4. Một service có thể gồm nhiều tiến trình và bộ nhớ ngoài heap

Chỉ nhìn MainPID có thể bỏ sót worker, helper và tiến trình con. Cần xem cgroup/process tree của service, đồng thời phân biệt heap ngôn ngữ với:

- Native allocation và buffer ngoài heap quản lý.
- Mapped file, shared memory, tmpfs.
- Thread stack, page tables và các cấu trúc kernel.
- Socket buffers và cache được charge vào workload.
- Tiến trình con thực hiện một pha xử lý riêng.

Nếu Java heap hoặc một metric runtime không tăng mà RSS/cgroup tăng, chưa thể kết luận “kernel đo sai”. Hãy xem thành phần ngoài heap và số tiến trình/thread.

Nếu ứng dụng báo đã giải phóng object nhưng RSS chưa giảm tương ứng, có thể allocator đang giữ vùng để tái sử dụng hoặc còn dữ liệu ở lớp khác. Cần thêm chứng cứ trước khi gọi đó là một leak không thể tái sử dụng.

## 7. Kiểm tra cgroup của service/container

### 7.1. Giới hạn host và workload là hai phạm vi

Host còn 6 GiB MemAvailable nhưng một service bị giới hạn 512 MiB vẫn có thể gặp cgroup OOM. Tăng RAM host không tự sửa hạn mức service; ngược lại, tăng hạn mức service không tạo thêm RAM host.

Trong cgroup v2, các giao diện quan trọng gồm memory.current, memory.high, memory.max, memory.swap.current/max và các bộ đếm memory.events. High liên quan throttling/reclaim, còn max là ràng buộc cứng với cơ chế OOM trong điều kiện tương ứng. Các giới hạn tổ tiên vẫn có tác dụng. Xem [Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Đây là phần đọc trạng thái, không có lệnh ghi trực tiếp vào cgroupfs. Không thay giới hạn của một workload thật chỉ để kiểm tra giả thuyết.

### 7.2. Từ systemd unit tới cgroup thật

Với unit đã xác minh:

~~~bash
systemctl show "$diag_unit" \
  -p ControlGroup -p MemoryAccounting -p MemoryCurrent \
  -p MemoryHigh -p MemoryMax -p MemorySwapMax \
  -p OOMPolicy -p OOMScoreAdjust \
  -p ManagedOOMMemoryPressure -p ManagedOOMSwap
findmnt -t cgroup2 -o TARGET,SOURCE,FSTYPE,OPTIONS
~~~

Một property có thể không được hỗ trợ ở phiên bản đang dùng; ghi rõ thiếu. Trên hệ thống cgroup v1/hybrid, không áp dụng đường dẫn/tên file của v2 như thể tương đương.

Trên VM dùng v2 với mount thật tại `/sys/fs/cgroup`, lấy path:

~~~bash
diag_cg_rel=$(systemctl show "$diag_unit" -p ControlGroup --value)
printf 'ControlGroup=%s\n' "$diag_cg_rel"
~~~

Chỉ tiếp tục nếu path là cgroup hiện tại của đúng unit, không rỗng và mount đã được xác minh. Sau đó đặt:

~~~bash
diag_cg="/sys/fs/cgroup$diag_cg_rel"
printf 'cgroup path=%s\n' "$diag_cg"
~~~

Nếu unit đã dừng, path có thể rỗng hoặc cgroup đã bị dọn. Không đọc nhầm root cgroup khi biến rỗng. Trong container có namespace/mount khác, path nhìn từ bên trong có thể không phải path cần dùng từ host; đối chiếu cùng góc nhìn.

Systemd biểu diễn MemoryHigh/Max và các property liên quan dựa trên cơ chế resource control; cấu hình tổ tiên cũng ảnh hưởng giới hạn thực. Xem [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

### 7.3. Đọc usage, cấu trúc và events cùng thời điểm

Với `diag_cg` đã xác minh và file tồn tại:

~~~bash
date -Is
cat "$diag_cg/memory.current"
cat "$diag_cg/memory.high"
cat "$diag_cg/memory.max"
cat "$diag_cg/memory.swap.current"
cat "$diag_cg/memory.swap.max"
cat "$diag_cg/memory.events"
cat "$diag_cg/memory.events.local"
cat "$diag_cg/memory.pressure"
awk '/^(anon|file|shmem|kernel|kernel_stack|pagetables|sock|slab|slab_reclaimable|slab_unreclaimable) /' "$diag_cg/memory.stat"
~~~

Ghi mỗi nhóm với timestamp và danh tính cgroup. Có file/property phụ thuộc phiên bản hoặc loại cgroup; lỗi “không có file” cần được hiểu trước, không thay bằng một số 0.

Các giá trị usage/limit dạng số ở đây là byte; `max` là không đặt hạn mức ở file đó, không có nghĩa được miễn giới hạn tổ tiên hoặc host. Memory.stat có thành phần chồng lấp như shmem trong file, và các chi tiết trong tổng kernel. Không cộng mọi dòng.

Memory.current sau restart có thể thấp. Một lần đọc events cũng chưa biết sự kiện thuộc khoảng nào. Lưu hai mẫu của cùng cgroup có vòng đời liên tục để lấy delta; nếu cgroup bị xóa/tạo lại, chuỗi bộ đếm không còn cùng đối tượng.

### 7.4. Đọc events bằng câu hỏi, không bằng một cờ duy nhất

| Trường | Câu hỏi chẩn đoán |
|---|---|
| high | Có thêm lần workload bị throttled/direct reclaim do ngưỡng high không? |
| max | Có thêm lần chạm ràng buộc max không? Chưa tự đồng nghĩa có kill |
| oom | Có sự kiện OOM theo định nghĩa controller trong khoảng đó không? |
| oom_kill | Có tiến trình thuộc cgroup bị kernel OOM giết không? Cần log để biết global hay memcg |
| oom_group_kill nếu có | Có sự kiện group kill theo cơ chế hỗ trợ không? |

Events có tính phân cấp trong cấu hình thông thường; đọc events.local để phân biệt sự kiện cục bộ khi giao diện hỗ trợ và kiểm tra cgroup con/tổ tiên cần thiết. Một delta oom_kill không một mình xác định memory.max ở chính lá này là nguyên nhân. Không xem generic userspace SIGKILL như sự kiện bắt buộc tăng counter kernel OOM.

Ví dụ học tập:

~~~text
Cùng cgroup, không bị tạo lại, trong 60 giây:
high:      20 → 75
max:        0 → 0
oom:        0 → 0
oom_kill:   0 → 0
~~~

Đây là tín hiệu cần xem throttling/reclaim và tác động latency, không phải bằng chứng kernel đã giết tiến trình. Nếu cùng lúc PSI của cgroup tăng và service chậm, cần xem ngưỡng/tải ngay cả khi host khá thoáng.

## 8. Userspace OOM manager và lỗi ENOMEM

### 8.1. Xác minh systemd-oomd thay vì mặc định có hoặc không

Không phải mọi bản cài Ubuntu đều có cùng trạng thái/cấu hình. Chỉ đọc:

~~~bash
systemctl status systemd-oomd.service --no-pager -l
sudo journalctl -u systemd-oomd.service -b --since '-30 minutes' \
  -o short-iso --no-pager
~~~

Nếu công cụ `oomctl` đã có, dùng nó để xem thông tin giám sát theo khả năng của phiên bản. Không cài/bật thêm daemon chỉ để làm bài.

Systemd-oomd dùng cgroup v2 và PSI theo chính sách, có thể chọn một cgroup và gửi SIGKILL cho các tiến trình trong đó trước khi kernel đi tới OOM. Vì vậy có thể không có dòng kernel “Out of memory” tương ứng. Xem [systemd-oomd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd-oomd.service.html).

Cần đọc đúng cgroup được chọn và các cấu hình ManagedOOM của hierarchy. Nếu một scope chứa nhiều ứng dụng, phạm vi bị kết thúc có thể rộng hơn một PID đang đứng đầu top.

Không tắt daemon ngay khi thấy một ứng dụng bị dừng. Xác định tại sao chính sách được kích hoạt, tổ chức cgroup, tải và ảnh hưởng trước khi thay đổi có kiểm soát.

### 8.2. OOMPolicy không phải cơ chế tạo thêm bộ nhớ

`OOMPolicy` quy định phản ứng của systemd đối với sự kiện OOM của tiến trình trong unit theo phiên bản/cấu hình. Nó khác MemoryMax, khác OOMScoreAdjust và khác chính sách chủ động của oomd.

Ví dụ một worker bị OOM rồi systemd xử lý phần còn lại của service có thể tạo thêm log stop/kill. Không coi mọi signal sau đó như các lần kernel chọn nạn nhân độc lập. Xem [OOMPolicy trong systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Restart policy có thể giúp phục hồi nhưng cũng có thể tạo vòng lặp restart, mất batch hoặc dồn tải. Cần xem số lần restart, khoảng lặp và nguồn công việc.

### 8.3. ENOMEM hoặc MemoryError có thể xảy ra mà không có kill

Malloc/mmap có thể thất bại do giới hạn address space/data, số mapping hoặc tài nguyên. Ứng dụng có thể nhận lỗi, ghi log và tự thoát. ENOMEM không tự chứng minh một kernel OOM kill. Xem [malloc(3), phần Errors](https://man7.org/linux/man-pages/man3/malloc.3.html).

Đọc các dữ kiện phù hợp:

~~~bash
cat "/proc/$diag_pid/limits"
cat /proc/sys/vm/overcommit_memory
cat /proc/sys/vm/overcommit_ratio
cat /proc/sys/vm/overcommit_kbytes
cat /proc/sys/vm/max_map_count
awk '/^(CommitLimit|Committed_AS):/' /proc/meminfo
~~~

Không đổi các tham số ở bước chẩn đoán. Giới hạn address space có đơn vị/ngữ nghĩa khác RSS; một VIRT lớn có thể chạm giới hạn dù resident nhỏ.

Overcommit có nhiều chế độ, và commit kế toán khác mức RAM thực đã chạm. Một lần cấp phát address space được chấp nhận không cam kết mọi lần chạm trang sau đó đều thuận lợi. Xem [Overcommit Accounting](https://docs.kernel.org/mm/overcommit-accounting.html).

Mode 2 không phải lời bảo đảm tránh mọi cgroup OOM, NUMA constraint hoặc mọi lỗi cấp phát của hệ thống. Đổi overcommit trên máy thật tác động nhiều workload và cần kế hoạch riêng.

## 9. Kiểm tra giả thuyết rò rỉ bằng chuỗi dữ liệu

### 9.1. Định nghĩa điểm so sánh trước khi đo

Một chuỗi số liệu hữu ích cần giữ được:

- Cùng phiên bản/build và cấu hình ứng dụng.
- Cùng PID/start time hoặc tách rõ từng lần restart.
- Cùng phạm vi metric: tiến trình, nhóm worker hay cgroup.
- Cùng đơn vị và công cụ.
- Lượng công việc, concurrency, queue và dữ liệu đầu vào.
- Pha warm-up, pha tải và khoảng nghỉ sau tải.

Không ghép RSS của worker cũ với MemoryCurrent của service sau restart thành một đường “leak”. Không so một instance vừa warm-up với instance chạy nhiều ngày rồi kết luận chỉ từ chênh lệch.

Một lịch lấy mẫu nên vừa bắt được biến động quan trọng vừa không tạo thêm gánh nặng. Metric nhẹ có thể thu thường xuyên; smaps/profiler chỉ bật có mục tiêu khi cần sâu hơn.

### 9.2. Nhìn cả đỉnh và mức nền sau một chu kỳ

Giả sử cùng một worker xử lý các lô giống nhau. Đo sau warm-up, khi mỗi lô kết thúc, queue đã về 0 và có cùng một khoảng nghỉ:

| Mốc | Số request hoàn tất tích lũy | PSS sau khoảng nghỉ |
|---|---:|---:|
| 10 phút | 10000 | 300 MiB |
| 20 phút | 20000 | 420 MiB |
| 30 phút | 30000 | 540 MiB |
| 40 phút | 40000 | 660 MiB |

Dữ liệu minh họa cho thấy mức nền tăng 120 MiB mỗi 10 phút, tương ứng 12 MiB/phút trong cửa sổ đó. Đây là nghi ngờ cần điều tra, nhất là khi object đáng lẽ hết vòng đời sau request.

Chưa thể gọi là leak đã xác nhận chỉ từ bảng. Cần loại trừ cache hợp lệ theo dữ liệu tích lũy, thay đổi dataset, background job và các thành phần khác. Nếu profiler cho thấy các record của request đã xong vẫn bị một collection không có eviction giữ lại, ta có thêm liên kết tới sai vòng đời dữ liệu.

Không dùng slope này để hứa chính xác phút nào sẽ OOM. Reclaim, allocator, giới hạn, dữ liệu đầu vào và tốc độ công việc có thể đổi; nó chỉ là một ước lượng thô phục vụ ưu tiên điều tra/capacity.

### 9.3. Các dạng đường bộ nhớ và cách đặt câu hỏi

| Dạng quan sát | Giả thuyết đáng kiểm tra | Dữ liệu tiếp theo |
|---|---|---|
| Tăng lúc warm-up rồi plateau | Cache hoặc pool có giới hạn | Giới hạn cache, số key, kiểm tra qua đủ chu kỳ |
| Răng cưa, đáy ổn định | Cấp phát tạm và GC/tái sử dụng | Thời điểm GC, latency, đỉnh có vượt budget không |
| Đáy tăng sau nhiều lô giống nhau | Retention/leak hoặc cache chưa chặn | Object count, owner/reference path, snapshot theo lô |
| RSS tăng, heap runtime ổn | Native/off-heap/mapping/thread | Smaps, native profiler, thread/process count |
| Cgroup tăng, các process RSS ít đổi | File/shmem/kernel/tiến trình con | Memory.stat và cấu trúc workload |
| VIRT tăng mạnh, RSS gần ổn | Reserve address space/mapping | Mapping count, limits, mục tiêu reserve |
| Tăng theo queue và giảm khi queue rút | Backlog hoặc concurrency | Throughput đầu vào/ra, backpressure, kích thước item |

Plateau trong vài phút chưa chứng minh sẽ không tăng ở workload khác. Răng cưa cũng không tự là GC tốt; đỉnh vẫn có thể gây lỗi hoặc latency. Đánh giá theo budget và mục tiêu dịch vụ, không theo hình dạng đơn lẻ.

### 9.4. “Không trả về OS” khác “không tái sử dụng được”

Sau khi ứng dụng giải phóng object, allocator có thể giữ arena/pool để tái sử dụng. Fragmentation cũng có thể làm việc trả page về OS kém hiệu quả. Ngôn ngữ/runtime, kích thước object và thư viện native ảnh hưởng hành vi.

Vì vậy cần hỏi hai câu riêng:

1. Object/buffer còn được coi đang sống hay đã được trả cho allocator?
2. Các vùng allocator giữ có được tái sử dụng ổn định ở các chu kỳ tiếp theo không?

Nếu nhiều lô tiếp theo chạy với RSS giữ ổn định, việc RSS chưa về mức ban đầu không một mình chứng minh leak. Nếu live object count và footprint sau khoảng nghỉ cùng tăng không giới hạn, giả thuyết retention defect mạnh hơn.

Không cố gọi GC liên tục trên production chỉ để tạo một đường RSS đẹp. GC có chi phí và không xử lý được mọi reference vẫn sống, native allocation hoặc fragmentation.

### 9.5. Cache hợp lệ vẫn có thể là vấn đề thiết kế tài nguyên

Một cache giữ đúng logic nhưng không có giới hạn có thể làm hết budget. Khi đó cần thiết kế eviction/TTL/size limit và đo hit rate cùng chi phí, thay vì tranh luận tên gọi “leak” rồi bỏ qua tác động.

Một queue tăng vì tốc độ vào lớn hơn tốc độ ra có thể giữ hàng triệu object hoàn toàn còn cần dùng. Giảm retention vô ý không giải quyết việc không có backpressure. Cần giới hạn queue, kiểm soát concurrency và chính sách từ chối/giảm tải.

Báo cáo nên mô tả quan sát cụ thể: “collection X giữ record của request đã hoàn tất” hoặc “queue tăng theo tốc độ nhập cao hơn xử lý”, thay vì chỉ viết “RAM cao”.

## 10. Chọn công cụ sâu theo câu hỏi

### 10.1. Bắt đầu ở phạm vi nhỏ, có thể tái hiện

Ưu tiên tái hiện bằng workload giới hạn trong môi trường thử có cùng phiên bản/cấu hình cần thiết. Ghi baseline, lượng request, điểm chụp snapshot và điều kiện kết thúc.

Heap dump, core dump và snapshot có thể lớn, chứa dữ liệu nhạy cảm và gây pause/I/O. Cần đủ storage, quyền phù hợp và cách lưu/xóa theo quy trình môi trường. Không chụp dump hàng GiB lên filesystem đang gần đầy để tìm một lỗi thiếu RAM.

Khi không thể tái hiện, chọn telemetry/profiler được runtime hỗ trợ, bắt đầu với chi phí thấp và phạm vi ngắn. Không mặc định attach debugger có thể dừng một service đang phục vụ người dùng.

### 10.2. Runtime có quản lý bộ nhớ

Kết hợp các lớp sau:

| Lớp | Câu hỏi |
|---|---|
| Heap/live object metric | Bao nhiêu dữ liệu còn sống sau các chu kỳ tương đương? |
| Allocation rate | Có cấp phát quá nhiều dữ liệu tạm không? |
| GC/pause metric | Bộ thu gom chạy thế nào và ảnh hưởng latency ra sao? |
| Object/heap snapshot | Loại object nào tăng, ai giữ tham chiếu? |
| Native/off-heap metric | Phần ngoài heap quản lý có tăng không? |
| OS/cgroup | Tổng footprint và giới hạn thực của workload là gì? |

Một giới hạn heap không bằng giới hạn cả process/cgroup. Cần chừa phần thread stacks, native buffers, runtime và các tiến trình liên quan theo số liệu thực. Không đặt heap bằng đúng memory.max rồi giả định phần còn lại bằng 0.

Với Python, tracemalloc có thể so sánh các snapshot của allocation được nó theo dõi; cần bật từ thời điểm phù hợp và không coi số đó bao phủ mọi cấp phát native. Tham khảo [tracemalloc](https://docs.python.org/3/library/tracemalloc.html).

Bài không yêu cầu bật profiler vào một service bất kỳ. Lab dưới đây chỉ giúp thực hành số liệu OS, không thay phần phân tích object của ứng dụng thật.

### 10.3. Chương trình native

Với C/C++, công cụ phát hiện leak/lỗi bộ nhớ và heap profiler trả lời các câu hỏi khác nhau:

- Leak detector giúp tìm vùng cấp phát không được giải phóng hoặc không còn đường truy cập theo mô hình của công cụ.
- Heap profiler giúp biết phần nào giữ dung lượng và tăng qua các điểm.
- Stack/symbol/build phù hợp giúp liên hệ allocation tới mã nguồn.

Memcheck có phân loại leak; “still reachable” không tự có nghĩa là mất con trỏ, nhưng một vùng vẫn reachable có thể bị giữ sai chủ đích ở cấp ứng dụng. Đọc [Valgrind Memcheck](https://valgrind.org/docs/manual/mc-manual.html) theo loại kết quả thật.

Massif theo dõi heap và các vị trí cấp phát, hữu ích để xem tăng trưởng/đỉnh, nhưng không tự quyết định mọi vùng còn giữ là lỗi nghiệp vụ. Xem [Valgrind Massif](https://valgrind.org/docs/manual/ms-manual.html).

Các công cụ có overhead và có thể đổi timing. Thực hiện trên bản tái hiện phù hợp, không lấy tốc độ chạy dưới instrumentation làm benchmark production.

### 10.4. Nếu bộ nhớ tăng ở kernel/shmem

Nếu process heap/RSS không giải thích được, quay về breakdown của host/cgroup. Xem thành phần file/shmem/slab/page tables/socket, số process/thread và hoạt động filesystem/network tương ứng.

Với tmpfs, dung lượng tệp có liên quan tài nguyên bộ nhớ, không phải một phân vùng đĩa thông thường. Kiểm tra mount và đối tượng thực trước khi xóa. Một tệp đã unlink nhưng còn mở cũng có thể giữ tài nguyên cho tới khi các tham chiếu được đóng.

Có thể cần công cụ như slabtop/lsof đã có sẵn và quyền phù hợp. Không tự cài một bộ công cụ lớn hoặc xóa tệp/shmem của ứng dụng khác chỉ vì không thấy nó trong RSS.

Nếu nghi kernel leak sau khi đã thu hẹp, cần dữ liệu phiên bản, workload tái hiện và sự tăng của cache cụ thể. Không gọi mọi SUnreclaim tăng là “kernel leak đã xác nhận”.

## 11. Lab hữu hạn: quan sát tăng, giữ và thả tham chiếu

### 11.1. Mục tiêu và điều kiện

Mục tiêu là nối phase của chương trình với RSS/PSS/VmHWM/VmSwap. Chương trình tự giữ tối đa bốn buffer, mỗi buffer 4 MiB, rồi thả tham chiếu và kết thúc.

Điều kiện:

- VM Ubuntu riêng, không có công việc quan trọng hoặc dữ liệu nhạy cảm.
- Python 3 đã có sẵn; Bash, ps và procfs hoạt động.
- MemAvailable ổn định ít nhất 1 GiB, pressure thấp, không có paging liên tục.
- Không nằm trong cgroup đang sát giới hạn; có ít nhất 128 MiB dư địa phù hợp cho bài nhỏ và overhead quan sát.
- Không thay RAM/swap/cgroup/OOM score hoặc cấu hình hệ thống để ép bài chạy.
- Không có lần chạy lab cũ còn hoạt động; chỉ chạy một instance.
- Có thể dùng hai terminal của cùng VM, hoặc chạy vòng quan sát ngay trong terminal khởi tạo.

Ngưỡng trên là điều kiện chọn riêng cho lab nhỏ, không phải tiêu chuẩn an toàn chung. Nếu không đạt, bỏ lab và phân tích bảng dữ liệu ở phần 9. Không tăng số buffer để làm áp lực rõ hơn.

Kiểm tra:

~~~bash
command -v python3
date -Is
free -h
swapon --show=NAME,TYPE,SIZE,USED,PRIO --bytes
vmstat 1 6
cat /proc/self/cgroup
~~~

Đọc memory/io PSI nếu có; kiểm tra giới hạn cgroup hiện tại và tổ tiên theo môi trường. Không chỉ nhìn cgroup của một terminal rồi bỏ qua giới hạn cao hơn.

### 11.2. Hiểu chương trình trước khi chạy

Chương trình có bốn phase:

| Phase | Hành vi | Thời gian nghỉ chủ đích |
|---|---|---:|
| Baseline | Import, in PID, chưa tạo buffer thử | 6 giây |
| Grow | Tạo 4 lần, mỗi lần 4 MiB; ghi vào từng page | 4 giây sau mỗi lần |
| Hold | Giữ bốn buffer, không thêm dữ liệu thử | 8 giây |
| Release | Clear list, yêu cầu GC, không tạo lại buffer | 8 giây |

Tổng nghỉ chủ đích khoảng 38 giây, cộng thời gian chạy/scheduling. Interpreter và công cụ quan sát còn dùng thêm bộ nhớ ngoài 16 MiB thử.

Việc ghi một byte trên mỗi page nhằm làm các trang của buffer được chạm, thay vì chỉ quan sát reserve address space. Không cấp phát trong vòng lặp vô hạn. Không có việc fork hàng loạt, không có stress tool và không có đích tạo OOM.

### 11.3. Khởi chạy một tiến trình con hữu hạn

Chạy trong Bash của VM đã đạt điều kiện:

~~~bash
python3 -u - <<'PY' &
import datetime
import gc
import os
import time

def phase(message):
    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    print(f"{stamp} pid={os.getpid()} {message}", flush=True)

blocks = []
page_size = os.sysconf("SC_PAGE_SIZE")
block_bytes = 4 * 1024 * 1024

phase("BASELINE retained_test_MiB=0")
time.sleep(6)

for index in range(4):
    block = bytearray(block_bytes)
    for offset in range(0, block_bytes, page_size):
        block[offset] = 1
    blocks.append(block)
    del block
    phase(f"GROW retained_test_MiB={(index + 1) * 4}")
    time.sleep(4)

phase("HOLD retained_test_MiB=16")
time.sleep(8)

blocks.clear()
gc.collect()
phase("RELEASE retained_test_MiB=0")
time.sleep(8)

phase("DONE")
PY
diag_pid=$!
printf 'lab child PID=%s\n' "$diag_pid"
diag_start=$(ps -p "$diag_pid" -o lstart=)
ps -p "$diag_pid" -o pid,ppid,lstart,rss,vsz,comm
~~~

Cú pháp background giúp Bash tiếp tục chạy lệnh quan sát trong khi tiến trình Python còn hoạt động. `diag_pid` là PID của tiến trình con vừa tạo, không phải PID chọn từ top.

Nếu Python không tồn tại, chương trình lỗi hoặc thông báo thiếu bộ nhớ, dừng lab, ghi nhận lỗi và đọc trạng thái; không sửa số lượng/limit để thử gây OOM. Không gán diag_pid sang một ứng dụng khác để tiếp tục bài.

### 11.4. Lấy một chuỗi mẫu ngắn

Ngay sau khối trên, trong cùng Bash:

~~~bash
for diag_sample in {1..16}; do
    diag_start_now=$(ps -p "$diag_pid" -o lstart=)
    if [ -z "$diag_start_now" ] || [ "$diag_start_now" != "$diag_start" ]; then
        printf 'Child ended or identity changed; stop sampling.\n'
        break
    fi

    date -Is
    ps -p "$diag_pid" -o pid,lstart,rss,vsz,comm
    if [ -r "/proc/$diag_pid/status" ]; then
        awk '/^(VmSize|VmRSS|VmHWM|RssAnon|RssFile|RssShmem|VmSwap):/' "/proc/$diag_pid/status"
    fi
    if [ -r "/proc/$diag_pid/smaps_rollup" ]; then
        awk '/^(Rss|Pss|Private_Clean|Private_Dirty|Anonymous|Swap):/' "/proc/$diag_pid/smaps_rollup"
    fi
    sleep 3
done

wait "$diag_pid"
diag_wait_rc=$?
printf 'lab child exit=%s\n' "$diag_wait_rc"
~~~

Chỉ đọc hai tệp của đúng tiến trình con; không nâng lên sudo để quét toàn host nếu thiếu quyền. Tiến trình có thể kết thúc giữa phép kiểm tra và đọc, tạo lỗi procfs bình thường của race; ghi nhận thời điểm và dừng khi đã hết đối tượng. Không biến lỗi đọc thành số 0 để nối đường số liệu.

Nếu đã dùng terminal thứ hai, truyền đúng PID/start time từ terminal gốc; lệnh `wait` phải chạy ở Bash gốc vì nó sở hữu tiến trình con. Không gọi wait cho một PID của service rồi hiểu kết quả như exit status của service đó.

Vòng quan sát hữu hạn và chương trình cũng hữu hạn. Nếu ngắt vòng quan sát, không tự khởi chạy thêm bản mới; chờ chương trình hiện tại kết thúc và kiểm tra lại.

### 11.5. Điều cần ghi vào kết quả

Ghi bảng nhỏ theo dữ liệu thật, không yêu cầu chính xác một con số RSS cố định:

| Thời điểm/phase | PID/start time | RSS | PSS nếu đọc được | VmHWM | VmSwap |
|---|---|---:|---:|---:|---:|
| Baseline | ... | ... | ... | ... | ... |
| Grow/4 MiB | ... | ... | ... | ... | ... |
| Grow/16 MiB hoặc Hold | ... | ... | ... | ... | ... |
| Release | ... | ... | ... | ... | ... |
| Kết thúc | Exit code | Không còn tiến trình lab | | | |

Kỳ vọng định tính:

- Khi chạm/giữ buffer, footprint có thể tăng theo các pha.
- Hold không chủ động thêm buffer thử, nhưng số OS có thể biến động nhỏ.
- Clear list bỏ tham chiếu của chương trình tới bốn buffer; không hứa RSS/PSS giảm đúng 16 MiB ở đúng một mẫu.
- VmHWM giữ dấu đỉnh, không giảm giống RSS.
- VmSwap có thể luôn bằng 0 trên VM đủ RAM; đây là kết quả bình thường.
- Sau tiến trình kết thúc, không còn đọc được proc entry của nó; không ghi “RSS=0 của cùng process” nếu process đã không tồn tại.

`gc.collect()` không cam kết trả mọi vùng allocator về OS. Code đã bỏ biến block tạm sau mỗi lần append để không vô tình giữ riêng buffer cuối sau clear; điều đó giúp hiểu vòng đời dữ liệu thử, không tạo cam kết về mọi thành phần bộ nhớ interpreter.

### 11.6. Đây chưa phải bài kiểm chứng leak hoặc OOM

Code cố ý giữ buffer trong thời gian hữu hạn rồi clear. Nó minh họa retention hợp lệ và việc quan sát theo phase. Không có object mất kiểm soát được tạo vô hạn, không có lần OOM mong đợi.

Lab không xác định:

- Một service thật có leak hay không.
- Tiến trình nào sẽ bị kernel chọn khi OOM.
- Ngưỡng của systemd-oomd.
- Hành vi latency khi host/cgroup chịu áp lực cao.
- Tính đầy đủ của profiler/runtime.

Không cần dọn swapfile hoặc sửa hệ thống sau lab vì lab không tạo chúng. Xác nhận chương trình đã kết thúc, không để nhiều bản chạy trùng và giữ bản ghi quan sát nếu cần. Nếu phát hiện trạng thái tài nguyên khác thường, dừng tạo workload và điều tra hiện trạng thay vì tiếp tục tăng allocation.

## 12. Giảm tác động mà không che nguyên nhân

### 12.1. Chọn biện pháp theo phạm vi đã xác định

| Tình huống | Biện pháp có thể cân nhắc | Cần xác minh sau đó |
|---|---|---|
| Burst concurrency/queue | Giảm concurrency, backpressure, giới hạn queue | Throughput, latency, backlog và mức nền bộ nhớ |
| Cgroup limit quá thấp so workload đã đo | Điều chỉnh budget theo quyền và capacity host | Cgroup/ancestor, host pressure và workload khác |
| Leak/retention đã thu hẹp | Sửa vòng đời dữ liệu, eviction hoặc ownership | So sánh nhiều chu kỳ tương đương trước/sau |
| Native/off-heap vượt dự kiến | Điều chỉnh phần đó hoặc tổng budget phù hợp | Không chỉ nhìn heap runtime |
| Global pressure do nhiều workload | Lập lại phân bổ, giảm/chuyển batch, tăng tài nguyên phù hợp | Tác động dịch vụ và đỉnh đồng thời |
| Oomd chọn scope quá rộng | Xem tổ chức unit/cgroup và chính sách | Phạm vi kill, khả năng phục hồi, pressure thật |
| Lỗi process limit/commit | Sửa cấu hình/ngữ nghĩa cấp phát khi có chứng cứ | Giới hạn mới, failure handling và capacity |

Không chỉnh mọi giới hạn lên “unlimited” để tránh một sự cố cục bộ rồi đẩy host vào thiếu bộ nhớ toàn cục. Tăng swap có thể tăng dư địa ở một số trường hợp, nhưng không sửa được mọi cgroup limit, leak hoặc yêu cầu latency.

### 12.2. Restart có thể phục hồi nhưng cần quản lý hậu quả

Nếu được phép restart service để phục hồi, xem tính idempotent của job, request đang chạy, trạng thái hàng đợi và tốc độ restart. Một service leak có thể khởi động lại tốt nhưng lặp lại sau vài giờ.

Lưu thời điểm restart, phiên bản, PID cũ/mới và metric trước/sau. Đừng nối các điểm của hai vòng đời vào một slope duy nhất.

Restart định kỳ có thể là biện pháp tạm được quản lý, nhưng báo cáo cần nêu rõ chưa giải quyết root cause và điều kiện bỏ biện pháp sau khi sửa. Không coi việc RSS trở về thấp là bằng chứng bản sửa đã thành công nếu chưa chạy đủ chu kỳ.

### 12.3. Các thao tác tránh trong chẩn đoán ban đầu

- Drop caches để làm used giảm rồi kết luận đã sửa leak.
- Swapoff -a để ép swap về 0 trong lúc áp lực.
- Kill ngẫu nhiên tiến trình lớn nhất hoặc đổi oom_score_adj hàng loạt.
- Tắt OOM manager mà chưa có cách kiểm soát áp lực thay thế.
- Tăng limit của service mà bỏ qua budget host/tổ tiên.
- Bật profiler/dump chi phí cao trên toàn bộ instance cùng lúc.
- Ép OOM thật trên máy dùng chung chỉ để xem chuỗi log.

Không phải vì các công cụ đó không bao giờ có vai trò; vấn đề là chúng không trả lời được câu hỏi chẩn đoán nếu dùng trước khi biết phạm vi và mục tiêu.

## 13. Ca phân tích: nối dữ liệu theo timeline

Các ca sau độc lập, là dữ liệu học tập đã giản lược. Không cộng dồn RAM hoặc workload giữa các ca và không chạy lệnh kill để tái hiện chúng.

### Ca A — RAM sau sự cố rất thoáng

Dữ kiện:

~~~text
09:41:00  Monitoring: MemAvailable giảm, paging và memory PSI tăng.
09:42:15  Kernel log: importer invoked oom-killer.
09:42:15  Kernel log: ngữ cảnh global OOM, nạn nhân report-worker PID 6201.
09:42:16  report.service bắt đầu khởi động lại.
09:42:25  free: MemAvailable khoảng 4 GiB.
~~~

Đọc kết quả:

- Có chứng cứ kernel OOM toàn cục theo log được cung cấp.
- Report-worker là nạn nhân; importer là ngữ cảnh dẫn tới đường OOM.
- Số liệu sau kill có thể đã phục hồi vì tài nguyên được trả.
- Chưa xác định importer hay report-worker leak.

Bước tiếp theo là xem footprint và workload trước 09:42:15 của các dịch vụ liên quan, ràng buộc chọn nạn nhân, thay đổi gần đây và dữ liệu lịch sử. Không phủ nhận OOM vì free ở 09:42:25 còn nhiều RAM.

### Ca B — Host đủ RAM nhưng worker bị OOM

Dữ kiện cùng boot và cùng sự kiện:

~~~text
Host MemAvailable trước sự cố: khoảng 6 GiB.
Service memory.max: 536870912 byte.
Kernel log có CONSTRAINT_MEMCG và path của service.
memory.events oom_kill tăng 1 trong cửa sổ sự cố.
Service tự restart; memory.current sau đó khoảng 90 MiB.
~~~

Giới hạn 536870912 byte là 512 MiB. Có bằng chứng cgroup OOM, không cần host cạn mọi tài nguyên. Giá trị 90 MiB sau restart chưa phải đỉnh của vòng đời trước.

Cần biết workload đỉnh, config heap/native/process tree và giới hạn tổ tiên. Có thể cần giảm footprint hoặc điều chỉnh budget theo capacity, nhưng không tự nâng lên 6 GiB chỉ vì host còn 6 GiB ở một thời điểm.

### Ca C — Journal oomd có kill, kernel không ghi OOM

Dữ kiện:

~~~text
User scope bị SIGKILL.
Journal systemd-oomd ghi cgroup được chọn và memory pressure liên quan.
Không có dòng kernel Out of memory trong cửa sổ còn đầy đủ log.
Nhiều ứng dụng ở cùng scope bị kết thúc gần nhau.
~~~

Đây phù hợp một hành động userspace OOM manager theo dữ liệu đã cho. Cần xem scope/hierarchy được giám sát và phạm vi bị chọn. Không thêm một lần kernel OOM giả định chỉ vì SIGKILL xuất hiện.

Điều tra tổ chức các ứng dụng vào unit/cgroup, workload tạo pressure và chính sách. Không mặc định tắt oomd sẽ làm máy khỏe hơn; khi bỏ cơ chế can thiệp, pressure vẫn còn.

### Ca D — Cấp phát lỗi nhưng không có nạn nhân kernel

Dữ kiện:

~~~text
Ứng dụng báo lỗi cấp phát và tự thoát với mã 1.
Không thấy SIGKILL hoặc bằng chứng OOM kill trong dữ liệu còn giữ.
Process có giới hạn address space hữu hạn.
Host MemAvailable còn khá lớn.
~~~

Cần kiểm tra giới hạn, mapping, commit và request cấp phát cụ thể. Dữ liệu chưa chỉ ra kernel đã giết tiến trình. Cũng chưa đủ để khẳng định duy nhất RLIMIT_AS là nguyên nhân nếu chưa đối chiếu mức dùng/request với giới hạn.

Không tăng swap hoặc chỉnh oom_score_adj để sửa một lỗi address space một cách mù quáng.

## 14. Bài tập tự thực hành và phân tích

Làm phần đề trước khi đọc hướng dẫn ở phần 15. Các câu độc lập và không yêu cầu gây thiếu bộ nhớ trên máy thật.

### Bài 1 — Phân loại bằng chứng

Bạn chỉ biết một job báo exit 137. Chưa có kernel log, manager log hoặc cgroup events.

1. Điều gì đã biết và điều gì chưa biết?
2. Nêu ba nguồn chứng cứ cần bổ sung.
3. Có thể kết luận leak không?

### Bài 2 — Tác nhân và nạn nhân

Kernel log thật của cùng sự kiện ghi tiến trình A invoked oom-killer, sau đó Killed process B.

Giải thích vai trò A/B. Vì sao chưa thể gắn nhãn “B là thủ phạm leak” hoặc “A luôn là thủ phạm”?

### Bài 3 — Phạm vi OOM

Ca độc lập: trước sự cố host còn khoảng 5 GiB MemAvailable; service có memory.max bằng 512 MiB. Log kernel nêu memcg của service và có nạn nhân ở đó.

1. Host còn RAM có mâu thuẫn với sự kiện không?
2. Thêm 4 GiB RAM host có tự nâng memory.max không?
3. Cần xem những giới hạn/phần footprint nào trước khi sửa?

### Bài 4 — Delta events

Cùng một cgroup v2 không bị xóa/tạo lại, hai mẫu cách 60 giây:

~~~text
                trước    sau
high               20     75
max                 0      0
oom                 0      0
oom_kill            0      0
~~~

Cùng lúc latency tăng và memory PSI của cgroup tăng.

Nêu kết luận được hỗ trợ, điều chưa được chứng minh và hành động quan sát tiếp theo. Tính delta high.

### Bài 5 — Counter oom_kill không đủ chọn phạm vi

Một cgroup có oom_kill tăng 1 nhưng bạn chưa xem kernel log hoặc giới hạn tổ tiên.

Có thể kết luận chắc cgroup lá đã chạm memory.max của chính nó không? Nêu các thông tin còn cần.

### Bài 6 — RSS và trang shared

Giả sử đúng ba worker cùng dùng một vùng readonly resident 60 MiB. Mỗi worker còn có 100 MiB private resident. Bỏ qua mọi thành phần khác trong bài tính.

1. RSS mỗi worker là bao nhiêu?
2. Tổng RSS ba dòng là bao nhiêu?
3. Resident vật lý duy nhất của các vùng được nêu là bao nhiêu?
4. PSS mỗi worker và tổng PSS là bao nhiêu?
5. Vì sao bài tính này vẫn không chứng minh tổng PSS toàn service sẽ bằng memory.current trong hệ thống thật?

### Bài 7 — VIRT lớn và RSS nhỏ

Một tiến trình có VIRT 20 GiB, RSS 300 MiB, workload ổn định. Bạn chưa có xu hướng hoặc mapping.

Có đủ chứng cứ leak 20 GiB RAM không? Cần xem gì nếu ứng dụng sau đó báo ENOMEM dù host còn RAM?

### Bài 8 — Phân tích chuỗi mức nền

Sau warm-up, cùng worker xử lý các lô giống nhau; queue về 0 và nghỉ cùng thời lượng:

~~~text
10 phút: 300 MiB PSS
20 phút: 420 MiB PSS
30 phút: 540 MiB PSS
40 phút: 660 MiB PSS
~~~

1. Mức tăng mỗi chu kỳ và tốc độ trung bình là bao nhiêu?
2. Đây đã là bằng chứng leak ở một dòng code cụ thể chưa?
3. Nêu hai giả thuyết khác và hai dữ kiện để thu hẹp.
4. Có thể hứa phút OOM chính xác chỉ từ slope này không?

### Bài 9 — Heap ổn nhưng cgroup tăng

Heap metric của runtime gần ổn định. Memory.current của service tăng; memory.stat cho thấy phần file/shmem hoặc kernel tăng, và service còn có worker con.

Bạn có nên kết luận OS đo sai không? Liệt kê phạm vi cần xem thêm và lỗi cộng số liệu cần tránh.

### Bài 10 — Thả tham chiếu nhưng RSS không về baseline

Trong lab, phase RELEASE đã chạy; RSS giảm ít hơn 16 MiB, còn VmHWM không giảm.

1. Có bắt buộc chương trình lab leak không?
2. VmHWM có nên giảm không?
3. Đâu là ý nghĩa thực của clear list và gc.collect trong ví dụ?
4. Tại sao không ép chạy GC liên tục để “sửa” kết quả?

### Bài 11 — Pha tăng bị bỏ lỡ

Bạn bắt đầu lấy mẫu sau khi chương trình lab đã tới Hold. Chỉ có ba mẫu PSS gần bằng nhau, sau đó tiến trình kết thúc.

Có thể báo đã quan sát đầy đủ cả bốn pha không? Cần ghi giới hạn thế nào và thực hiện lại ra sao nếu cần, không chạy chồng nhiều bản?

### Bài 12 — Oomd và signal

Journal systemd-oomd xác nhận chọn cgroup X vì pressure. Các tiến trình trong X chết do SIGKILL; không có dòng kernel Out of memory tương ứng trong dữ liệu đầy đủ.

1. Tác nhân kill được hỗ trợ bởi chứng cứ nào?
2. OOMScoreAdjust=-1000 có phải cách bảo đảm chống kill này không?
3. Cần xem gì trước khi thay chính sách oomd?

### Bài 13 — Mất chứng cứ sau restart

Service tự restart. Bạn lấy MainPID mới, memory.current mới và memory.events của một cgroup vừa được tạo lại, rồi so với PID/counter trước sự cố như cùng chuỗi.

Nêu vấn đề về danh tính/vòng đời. Cần báo cáo và lấy dữ liệu gì để tránh vẽ một xu hướng sai?

### Bài 14 — MemFree, Swap Used và PSI

Ca độc lập: MemFree thấp, MemAvailable còn dư; Swap Used giữ khá cao từ trước; si/so hiện thấp, memory PSI thấp, latency đạt yêu cầu.

Có bắt buộc drop caches hoặc swapoff để sửa một sự cố đang diễn ra không? Vì sao chưa thể kết luận máy đang thrashing?

### Bài 15 — Biện pháp nào trả lời được câu hỏi?

Với một service nghi retention tăng sau mỗi lô, hãy đánh giá:

- Restart để phục hồi tạm.
- So sánh snapshot/live object sau các lô giống nhau.
- Đặt mọi process oom_score_adj=-1000.
- Giới hạn cache/queue sau khi xác định nó giữ dữ liệu không phù hợp.
- Chỉnh MemoryMax vô hạn trên host gần cạn RAM.
- Thu thập log/kernel/cgroup với timeline trước khi restart nếu có thể.

Phân biệt biện pháp phục hồi, chứng cứ chẩn đoán và hành động không giải quyết được tài nguyên.

### Bài 16 — Viết kết luận có mức độ chắc chắn

Dữ liệu được cung cấp:

~~~text
14:03:10: kernel log xác nhận memcg OOM ở service report.
Nạn nhân là report-worker PID 4812.
memory.max của service: 512 MiB.
Sau restart memory.current: 80 MiB.
Chưa có metric theo chu kỳ hoặc heap snapshot trước sự cố.
~~~

Viết kết luận 4–6 câu gồm điều đã xác nhận, giả thuyết chưa xác nhận, biện pháp tạm có thể cân nhắc và dữ kiện cần bổ sung. Không viết “đã chứng minh leak” hoặc hứa tăng limit sẽ sửa mọi lỗi.

## 15. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Exit 137 thường phù hợp cách báo kết thúc SIGKILL của shell, nhưng cần kiểm tra ngữ nghĩa của wrapper/runtime. Chưa biết ai gửi signal và vì sao.

Bổ sung kernel log đúng boot/cửa sổ, log supervisor/oomd/runtime, trạng thái unit/container và cgroup metrics/events cùng timeline. Log ứng dụng và tác vụ quản trị cũng có thể cần.

Chưa thể kết luận leak. Thậm chí OOM còn chưa được xác nhận chỉ bằng mã này.

### Đáp án 2

A là ngữ cảnh đang đi vào đường OOM theo bản ghi; B là nạn nhân được kernel chọn. OOM selection phụ thuộc phạm vi, mức dùng và điều chỉnh/chính sách liên quan.

B có thể bị chọn trong khi áp lực do tổng nhiều workload hoặc burst khác tạo ra. A có thể chỉ là bên cần thêm một phần nhỏ ở thời điểm tài nguyên đã căng. Cần lịch sử footprint/workload và dữ liệu ownership để xác định leak.

### Đáp án 3

Không mâu thuẫn: tài nguyên được service phép dùng có thể thấp hơn tài nguyên còn trên host. Thêm RAM host không tự thay file memory.max hoặc limit ở tổ tiên.

Cần xem cgroup hierarchy, MemoryHigh/Max/SwapMax, budget host, footprint các worker/native/heap/cache và lượng công việc. Nếu cần điều chỉnh, chọn mức có cơ sở và xác minh ảnh hưởng đến workload khác, không tự dùng hết RAM còn thấy.

### Đáp án 4

Delta high là 75−20=55. Dữ liệu hỗ trợ rằng có thêm các lần throttling/direct reclaim liên quan ngưỡng high trong cgroup; cùng với PSI/latency, đây là dấu hiệu đáng xem xét.

Không có bằng chứng OOM kill từ bảng này. Không gọi max=0 hoặc oom_kill=0 là chứng minh không có mọi loại userspace kill; phạm vi nguồn dữ liệu cần rõ.

Đọc memory.high, usage trend, workload, cgroup tổ tiên, các metric dịch vụ và log cùng thời điểm. Đánh giá ngưỡng có quá chặt hay footprint/tải tăng, thay vì chỉ tăng limit ngay.

### Đáp án 5

Không đủ. Counter của tiến trình thuộc nhóm bị kernel OOM giết chưa tự chỉ ra nguyên nhân là max của cgroup lá. Có thể cần phân biệt global OOM, OOM ở tổ tiên và sự kiện dưới hierarchy.

Đọc events.local khi phù hợp, kernel constraint/path, giới hạn/current của lá và tổ tiên, các cgroup con, timestamp và việc nhóm có bị tạo lại không. Không dùng một counter total để gán toàn bộ nguyên nhân.

### Đáp án 6

1. RSS mỗi worker: 100+60=160 MiB.
2. Tổng RSS: 3×160=480 MiB.
3. Resident duy nhất trong mô hình: 3×100+60=360 MiB.
4. Mỗi worker được chia 60/3=20 MiB shared vào PSS, nên PSS mỗi worker 120 MiB; tổng 360 MiB.
5. Hệ thống thật còn file cache không map, kernel memory, shared accounting và nhiều đối tượng khác. Cgroup charge và PSS là hai cách kế toán khác nhau, lại được đọc không hoàn toàn đồng thời.

Không mở rộng phép tính giản lược này thành cách ép mọi số host/process/cgroup bằng nhau.

### Đáp án 7

Chưa đủ. VIRT là không gian địa chỉ, có thể gồm mapping/reservation chưa resident; 20 GiB VIRT không phải 20 GiB RAM đã dùng.

Nếu ENOMEM, xem log yêu cầu cấp phát, process limits như address space/data, mapping count, commit policy/CommitLimit/Committed_AS và các giới hạn workload. Cần xét cả khả năng runtime tự áp giới hạn. Không tăng RAM/swap hoặc oom_score_adj chỉ từ VIRT.

### Đáp án 8

Tăng 120 MiB mỗi 10 phút, trung bình 12 MiB/phút trong cửa sổ quan sát.

Đây là nghi ngờ tăng mức nền lặp lại, chưa chỉ ra dòng code. Hai giả thuyết khác có thể là cache theo key tích lũy hoặc background/dataset tăng. Dữ liệu thu hẹp có thể là live object/snapshot reference path và số item/cache/queue theo từng lô; cũng cần loại trừ restart/build khác.

Không hứa thời điểm OOM chính xác. Slope, reclaim, budget và workload có thể thay đổi. Nếu dùng dự báo thô để chuẩn bị tài nguyên, ghi rõ giả định và biên.

### Đáp án 9

Không nên kết luận OS sai. Heap metric của runtime không bao phủ mọi phần resident/charged của service.

Xem native/off-heap, mapping, shared memory/tmpfs, kernel/page tables/socket buffers, số worker/thread và nguồn file cache. Dùng đúng cgroup cùng đời, đúng unit và từng process khi cần.

Không cộng shmem thêm vào file như hai phần độc lập nếu một phần đã nằm trong tổng; không cộng chi tiết kernel thêm vào kernel tổng. Không cộng RSS của shared pages nhiều lần để giải thích current.

### Đáp án 10

Không bắt buộc là leak. Clear list bỏ các tham chiếu của list tới buffer; chương trình không còn giữ biến block cuối. Yêu cầu GC không ép allocator trả ngay mọi vùng về OS và không kiểm soát mọi thành phần interpreter.

VmHWM là mốc cao trong vòng đời, nên không kỳ vọng giảm như RSS. Muốn hiểu hành vi tái sử dụng cần quan sát thêm các chu kỳ có thiết kế, nhưng lab này không tăng tải để thử khả năng chịu đựng.

GC liên tục có overhead, không xử lý được reference vẫn sống hoặc mọi native allocation. Không đổi code chỉ để có một đường RSS giảm đúng số byte mong muốn.

### Đáp án 11

Không báo đã thấy đủ pha. Ghi rằng lấy mẫu bắt đầu ở Hold, chỉ quan sát plateau/kết thúc và đã bỏ lỡ tăng trưởng.

Nếu cần làm lại, xác nhận tiến trình con cũ đã kết thúc và wait/ghi exit status ở shell sở hữu, kiểm tra lại điều kiện bộ nhớ rồi chạy một bản mới. Khởi động quan sát ngay sau khi lấy PID. Không chạy thêm ba bản cùng lúc để “dễ bắt được”.

### Đáp án 12

Log oomd gắn đúng thời điểm/path là bằng chứng cho userspace manager. SIGKILL hỗ trợ kiểu kết thúc, không phải bằng chứng tự thân cho kernel OOM.

OOMScoreAdjust tác động heuristic kernel, không phải lời bảo đảm chống mọi userspace signal hoặc mọi chính sách. Không dùng -1000 như cách bảo vệ tuyệt đối.

Xem cgroup/hierarchy được giám sát, phạm vi ứng dụng trong scope, PSI và workload trước kill, cấu hình/chính sách của phiên bản đang cài, cùng yêu cầu phục hồi. Cân nhắc tổ chức unit/budget phù hợp thay vì mặc định bỏ cơ chế bảo vệ.

### Đáp án 13

PID mới là vòng đời mới; cgroup mới cũng có chuỗi counter mới. Không trừ counter của hai đối tượng khác nhau và không ghép chúng thành một đường tăng/giảm duy nhất.

Ghi boot, PID/start time, unit/container identity, restart time, version và thời điểm tạo lại cgroup nếu biết. Dùng log/monitoring lịch sử để phục hồi tình trạng trước kill; metric hiện tại mô tả vòng đời sau restart.

Nếu thiếu, ghi rõ không có peak hoặc counter delta liên tục của vòng đời trước.

### Đáp án 14

Không bắt buộc thực hiện thay đổi “làm sạch”. Dữ kiện mô tả chưa hỗ trợ một sự cố pressure hiện tại: MemAvailable còn, paging/PSI thấp và latency đạt yêu cầu.

MemFree thấp có thể liên quan sử dụng RAM làm cache; Swap Used có thể là các trang lạnh. Thrashing cần tác động và hoạt động reclaim/paging phù hợp theo thời gian. Drop caches có thể gây I/O lại, swapoff có thể gây áp lực, cả hai không tự sửa leak.

Nếu có triệu chứng vào thời điểm khác, lấy số liệu đúng thời điểm đó thay vì phủ nhận hoặc xác nhận chỉ từ ảnh hiện tại.

### Đáp án 15

Restart có thể là phục hồi tạm nếu đã xem ảnh hưởng, trạng thái job và quyền thực hiện; nó không tự chỉ ra root cause.

Snapshot/live object sau lô tương đương và log/kernel/cgroup có timeline là chứng cứ chẩn đoán. Sửa cache/queue phù hợp khi đã xác định vòng đời/chính sách giữ dữ liệu có vấn đề, rồi cần kiểm chứng lại workload/latency.

Đổi mọi OOM score hoặc bỏ MemoryMax không tạo tài nguyên và có thể dồn lỗi sang workload/host. Chúng không thay việc phân bổ budget và sửa retention/backpressure.

### Đáp án 16

Một cách viết có mức độ chắc chắn phù hợp:

~~~text
Kernel log xác nhận memcg OOM của service report lúc 14:03:10,
với report-worker PID 4812 là nạn nhân; service có limit 512 MiB.
Memory.current 80 MiB được đo sau restart nên chưa phản ánh peak trước sự cố.
Hiện chưa có đủ dữ liệu để kết luận leak hoặc chỉ ra vòng đời object sai.
Có thể cân nhắc giảm concurrency/tải để ổn định dịch vụ theo quy trình,
đồng thời đo footprint theo lô, breakdown cgroup và giới hạn tổ tiên.
Nếu cần tăng budget, phải đối chiếu workload đỉnh và capacity host,
sau đó xác minh lại cả latency lẫn bộ nhớ qua các chu kỳ tương đương.
~~~

Không biến “chưa có dữ liệu leak” thành “chắc chắn không leak”. Báo cáo cần nêu phần đã biết và kế hoạch để giải quyết phần chưa biết.

## 16. Mẫu báo cáo sự cố và tiêu chí kết thúc điều tra

### 16.1. Mẫu gọn có thể đối chiếu

~~~text
Hiện tượng:
  Tác động người dùng/job, thời điểm và timezone.

Đối tượng:
  Host/VM, boot, unit/container, PID/start time, build.

Bằng chứng kết thúc:
  Kernel / oomd / supervisor / ứng dụng.
  Signal hoặc exit status, path cgroup, victim nếu có.

Phạm vi tài nguyên:
  Host memory/swap/PSI tại thời điểm liên quan.
  Cgroup current/high/max/swap, tổ tiên và event delta cùng vòng đời.
  Process RSS/PSS/mapping và thành phần runtime nếu có.

Xu hướng:
  Workload, concurrency, queue, warm-up, đỉnh và mức nền sau lô.

Kết luận đã xác nhận:
  Mỗi kết luận gắn với chứng cứ cụ thể.

Giả thuyết chưa xác nhận:
  Leak/retention/cache/native/limit/backlog và dữ liệu còn thiếu.

Biện pháp tạm:
  Đã làm gì, vì sao, ảnh hưởng và kết quả.

Thay đổi sửa nguyên nhân:
  Phần code/cấu hình/tài nguyên được sửa và lý do.

Kiểm chứng:
  Cùng workload và budget nào, bao nhiêu chu kỳ.
  Memory/pressure/latency/restart sau sửa.
  Giới hạn kiểm thử và công việc còn lại.
~~~

Chỉ ghi số liệu đã đo hoặc dữ kiện được cung cấp. Với snapshot sau restart, gọi đúng là sau restart. Với log không giữ được, ghi thiếu chứng cứ thay vì dựng lại một dòng OOM.

### 16.2. Khi nào đủ cơ sở báo đã xử lý?

Không chỉ kiểm tra “service đang active” hoặc “RSS hiện thấp”. Tùy phạm vi, cần có:

- Tác nhân/phạm vi của lần kết thúc đã được xác định, hoặc giới hạn điều tra được ghi rõ.
- Biện pháp sửa gắn với nguyên nhân có chứng cứ.
- Workload đại diện qua đủ warm-up và các chu kỳ quan trọng.
- Footprint/queue/cache phù hợp budget, pressure và latency đạt yêu cầu.
- Không xuất hiện vòng lặp OOM/restart trong cửa sổ kiểm chứng phù hợp.
- Các thay đổi giới hạn/chính sách được quản lý và không đẩy lỗi sang workload khác.
- Dữ liệu giám sát đủ để phát hiện tái diễn và phần chưa xác minh được bàn giao.

Một điều tra tốt đi từ sự kiện tới phạm vi, từ phạm vi tới thành phần bộ nhớ, rồi từ xu hướng tới vòng đời dữ liệu. Nó không gán nguyên nhân chỉ từ một số RAM cao, một mã exit hay tên nạn nhân trong log.
