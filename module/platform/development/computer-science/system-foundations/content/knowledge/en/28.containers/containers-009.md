# Giới hạn bộ nhớ, OOM, tiết lưu CPU (throttling) và chẩn đoán tài nguyên

Container giúp đóng gói ứng dụng và các tiến trình phụ thuộc trong một môi trường triển khai nhất quán. Tuy nhiên, các container trên cùng host vẫn dùng chung kernel, CPU, RAM, thiết bị và nhiều tài nguyên của máy. Nếu một container cấp phát bộ nhớ quá nhiều hoặc tạo quá nhiều công việc CPU, nó có thể làm các workload khác chậm đi hoặc khiến cả host mất ổn định.

Linux dùng **control groups (cgroups)** để theo dõi và giới hạn tài nguyên của một nhóm tiến trình. Runtime như Docker hoặc container runtime trong Kubernetes cấu hình cgroups để áp dụng memory limit, CPU quota, CPU weight và các giới hạn khác. Khi một nhóm vượt giới hạn bộ nhớ và kernel không thể thu hồi đủ memory, **OOM killer** có thể kết thúc một hoặc nhiều tiến trình. Khi một nhóm dùng hết CPU quota trong chu kỳ, kernel có thể **throttle** nhóm đó cho tới chu kỳ tiếp theo.

Bài học thuộc chương **Container** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối tiến trình, bộ nhớ ảo, scheduler, cgroups và vận hành container để giải thích cách giới hạn tài nguyên hoạt động, cách nhận biết OOM hoặc CPU throttling và cách tìm nguyên nhân từ metric của container lẫn host.

Sau bài này, bạn có thể:

- Giải thích vì sao container cần giới hạn tài nguyên dù đã có namespace.
- Mô tả vai trò của cgroups và phân biệt cgroup v1 với cgroup v2 ở mức vận hành.
- Đọc các chỉ số bộ nhớ như memory.current, memory.max, memory.stat và memory.events.
- Phân biệt memory usage, RSS, page cache, memory pressure và swap.
- Giải thích quá trình reclaim và OOM trong cgroup.
- Phân biệt OOM trong một cgroup với global OOM trên host.
- Mô tả CPU quota, period, weight và cpuset.
- Giải thích CPU throttling và ảnh hưởng tới latency.
- Dùng công cụ Docker, Linux và Kubernetes để quan sát tài nguyên.
- Chẩn đoán một container chậm hoặc bị OOM theo trình tự có thể kiểm chứng.

## 1. Container chia sẻ tài nguyên host

Container thường là một nhóm tiến trình được cô lập bằng namespaces, filesystem và các cơ chế bảo mật. Namespace thay đổi góc nhìn về PID, network, mount hoặc user; nó không tự tạo ra một CPU hay một vùng RAM vật lý riêng.

### 1.1. Namespace và cgroups giải quyết hai việc khác nhau

- **Namespaces** giới hạn những tài nguyên hoặc đối tượng mà tiến trình nhìn thấy, ví dụ PID namespace, network namespace và mount namespace.
- **Cgroups** nhóm tiến trình để đo lường, phân loại, ưu tiên và giới hạn mức sử dụng tài nguyên.

Một container có thể chỉ nhìn thấy một phần CPU hoặc process tree, nhưng các tiến trình của nó vẫn cạnh tranh CPU và RAM vật lý trên host. Cgroups giúp host đặt giới hạn để một workload không tùy ý chiếm toàn bộ tài nguyên.

### 1.2. Resource limit và resource request

**Limit** là giới hạn tối đa mà một nhóm tiến trình được phép sử dụng theo cơ chế tương ứng. **Request** thường là mức tài nguyên mà bộ lập lịch hoặc hệ thống dùng để đặt workload và tính toán phân bổ.

Hai khái niệm không giống nhau:

- Memory limit thường là ranh giới cứng của cgroup; khi vượt giới hạn, kernel có thể reclaim hoặc kích hoạt OOM.
- CPU limit thường được triển khai bằng quota; nhóm tiến trình bị throttle khi dùng hết quota trong period.
- CPU request trong Kubernetes giúp scheduler chọn node và thường được ánh xạ thành trọng số CPU tương đối; nó không tự bảo đảm có riêng một core.
- Memory request giúp scheduler xét khả năng chứa workload và ảnh hưởng tới chính sách OOM; nó không phải hard cap cho lượng memory tiến trình dùng.

### 1.3. Giới hạn theo tầng

Cgroups có thể lồng nhau. Một container có thể nằm trong cgroup của pod, systemd slice hoặc một nhóm cha khác. Giới hạn thực tế chịu ảnh hưởng của các ancestor cgroup; giới hạn con rộng hơn không thể vượt qua giới hạn của nhóm cha.

Khi chẩn đoán, cần xác định cgroup thực sự chứa tiến trình và xem cả giới hạn cục bộ lẫn các giới hạn cấp trên nếu có.

## 2. Cgroups và cách kernel quản lý tài nguyên

**Control group** là một nhóm tiến trình được kernel theo dõi và quản lý chung. Cgroups cung cấp các controller cho CPU, memory, I/O, PID và một số tài nguyên khác.

### 2.1. Cgroup v1 và cgroup v2

Linux có hai thế hệ giao diện cgroups:

- **cgroup v1:** các controller có thể được mount qua những hierarchy riêng và tên file có thể khác nhau theo controller.
- **cgroup v2:** dùng một hierarchy thống nhất với giao diện và semantics được chuẩn hóa hơn; nhiều controller dùng các file như memory.max, memory.current và cpu.max.

Không nên giả định mọi host dùng cùng một phiên bản. Có thể kiểm tra bằng mount information, /proc/self/mountinfo hoặc stat -fc %T /sys/fs/cgroup trên hệ thống hỗ trợ. Cấu hình runtime và quyền truy cập có thể làm đường dẫn cgroup bên trong container khác với đường dẫn trên host.

### 2.2. Controller memory

Memory controller theo dõi lượng memory được tính cho cgroup và áp dụng các giới hạn, mức bảo vệ hoặc hành vi reclaim. Nó giúp giới hạn tổng memory được charge cho nhóm tiến trình theo quy tắc kernel.

### 2.3. Controller CPU

CPU controller điều khiển tỷ lệ CPU mà nhóm được sử dụng khi có tranh chấp, giới hạn thời gian CPU theo quota và có thể giới hạn tập CPU được phép chạy.

### 2.4. Đường dẫn cgroup của một tiến trình

Trên Linux, /proc/<pid>/cgroup cho biết tiến trình thuộc cgroup nào. Trên cgroup v2 thường có một dòng hierarchy thống nhất; trên v1 có thể có nhiều dòng cho các controller.

Đường dẫn hiển thị trong /proc cần được kết hợp với mount point trong /proc/<pid>/mountinfo hoặc /proc/self/mountinfo để xác định đúng file controller trên host.

## 3. Hiểu đúng memory usage của container

Memory usage của cgroup không nhất thiết bằng tổng RSS mà bạn cộng từ các tiến trình. Kernel có thể tính cả anonymous memory, file-backed memory, page cache và một số phần kernel memory tùy controller, phiên bản kernel và cấu hình.

### 3.1. Anonymous memory

Anonymous memory là bộ nhớ không gắn trực tiếp với file backing thông thường, ví dụ heap, stack và nhiều vùng cấp phát runtime. Khi ứng dụng tạo object, buffer hoặc cache trong heap, lượng anonymous memory có thể tăng.

Anonymous memory thường cần được giữ trong RAM hoặc có thể được swap nếu hệ thống cho phép. Khi cgroup chịu áp lực, kernel có thể reclaim một số trang hoặc đẩy trang phù hợp ra swap.

### 3.2. File-backed memory và page cache

Khi tiến trình đọc file, kernel có thể giữ nội dung file trong **page cache** để lần đọc sau nhanh hơn. Page cache có thể được tính vào memory usage của cgroup.

Điều này có nghĩa một container đọc nhiều file có thể tăng memory.current dù RSS của tiến trình không tăng tương ứng. Một phần file cache có thể reclaim khi cần, nhưng việc reclaim có thể làm lần đọc tiếp theo chậm hơn.

### 3.3. RSS và memory.current

- **RSS (Resident Set Size):** lượng trang đang resident trong RAM của một tiến trình theo cách báo cáo của hệ điều hành.
- **memory.current:** trên cgroup v2, tổng memory hiện đang được charge cho cgroup và các cgroup con theo accounting của kernel.

Hai số này khác phạm vi và cách tính. RSS không luôn cộng được chính xác thành memory.current vì shared pages, page cache và kernel memory có quy tắc accounting riêng.

### 3.4. Cache không phải memory leak

Page cache có thể tăng khi workload đọc file và được kernel thu hồi khi cần. Không nên kết luận memory leak chỉ vì memory usage cao hoặc cache tăng.

Hãy quan sát xu hướng theo thời gian, anonymous memory, file cache, reclaim, PSI và hành vi ứng dụng. Memory leak thường thể hiện qua phần memory không giảm dù workload đã ổn định hoặc dữ liệu tạm đã được giải phóng; page cache có thể biến động theo hoạt động I/O.

## 4. Memory limit trong cgroup v2

Trong cgroup v2, memory controller cung cấp các file chính để xem usage và cấu hình giới hạn. Việc đọc/ghi có thể bị giới hạn bởi quyền của container và cấu hình delegation.

### 4.1. memory.current

memory.current cho biết lượng memory hiện được charge cho cgroup và các cgroup con. Đây là số quan trọng để so sánh với memory.max và theo dõi xu hướng sử dụng.

### 4.2. memory.max

memory.max là giới hạn cứng của memory cgroup. Giá trị max biểu thị không đặt hard limit tại cấp cgroup đó; giới hạn ở ancestor vẫn có thể áp dụng.

Khi nhóm tiến gần hoặc chạm memory.max, kernel cố reclaim memory có thể thu hồi. Nếu không thể thu hồi đủ để đáp ứng cấp phát, một memory cgroup OOM có thể xảy ra.

### 4.3. memory.high

memory.high là ngưỡng áp lực mềm. Khi vượt ngưỡng, tiến trình trong cgroup có thể chịu reclaim và bị làm chậm để giảm mức sử dụng. Vượt memory.high tự nó không có nghĩa lập tức bị OOM kill.

Có thể dùng memory.high để tạo vùng cảnh báo/điều tiết trước hard limit, nhưng cần quan sát tác động tới latency.

### 4.4. memory.low và memory.min

memory.low và memory.min thể hiện mức bảo vệ memory trong quá trình reclaim ở các tình huống tương ứng. Đây là cơ chế bảo vệ tương đối hoặc mạnh hơn theo semantics kernel, không phải cách tạo thêm RAM vật lý.

Nếu tổng mức bảo vệ của các cgroup vượt lượng memory có thể đáp ứng, kernel vẫn phải xử lý áp lực theo quy tắc của hệ thống. Cấu hình sai có thể khiến memory khó thu hồi ở nhóm khác.

### 4.5. memory.swap.max

memory.swap.max giới hạn lượng swap mà cgroup được sử dụng trong cgroup v2 nếu host hỗ trợ swap accounting. Đặt giới hạn swap thấp có thể làm OOM xảy ra sớm hơn khi anonymous memory không thể reclaim theo cách khác.

Swap có thể giúp hấp thụ một phần áp lực, nhưng truy cập swap chậm hơn RAM và có thể làm latency tăng mạnh. Swap không phải phương án thay thế cho sizing memory đúng.

### 4.6. Giao diện memory trong cgroup v1

Trong cgroup v1, các file thường gặp của memory controller gồm:

- memory.limit_in_bytes: giới hạn memory của cgroup.
- memory.usage_in_bytes: memory usage được accounting tại cgroup.
- memory.failcnt: số lần usage chạm giới hạn theo accounting của controller.
- memory.memsw.limit_in_bytes: giới hạn tổng memory và swap nếu chức năng memsw accounting được bật.

Các tên file và cách accounting khác với cgroup v2. Không áp dụng tên hoặc semantics của memory.max, memory.current và memory.swap.max cho hierarchy v1.

## 5. Đọc memory.stat và memory.events

Usage tổng cho biết mức tiêu thụ; các file thống kê giúp tìm thành phần nào tạo ra áp lực.

### 5.1. memory.stat

memory.stat cung cấp các trường accounting. Một số tên thường gặp trên cgroup v2:

- anon: anonymous memory.
- file: file-backed memory, bao gồm page cache theo accounting.
- kernel: một số loại kernel memory được tính.
- kernel_stack: kernel stack.
- pagetables: page-table memory.
- sock: memory liên quan socket trong các kernel có accounting tương ứng.
- file_mapped: file memory được map vào address space.
- inactive_file và active_file: các nhóm file page theo trạng thái hoạt động.

Danh sách trường và semantics chi tiết có thể thay đổi theo kernel. Đọc tài liệu của kernel đang chạy và xem file thực tế thay vì giả định mọi máy có cùng tập metric.

### 5.2. memory.events

memory.events chứa các counter về sự kiện memory của cgroup và thường có tính phân cấp:

- low: sự kiện liên quan memory.low.
- high: số lần chạm memory.high và bị điều tiết.
- max: số lần usage bị chặn tại memory.max.
- oom: số lần cgroup đi vào điều kiện OOM.
- oom_kill: số tiến trình bị OOM killer kết thúc trong phạm vi accounting.

Trên cgroup v2 có thể có memory.events.local để xem sự kiện tại chính cgroup thay vì cộng cả nhóm con. Không phải mọi kernel đều cung cấp mọi file hoặc trường giống nhau.

### 5.3. Counter cần so sánh theo thời gian

Các trường trong memory.events thường là counter tích lũy. Một giá trị lớn có thể là sự kiện cũ. Hãy ghi giá trị ở hai thời điểm và tính delta trong cửa sổ quan sát để biết sự cố đang tiếp diễn hay không.

Ví dụ, nếu high tăng liên tục nhưng oom_kill không tăng, cgroup có thể đang bị reclaim/throttle ở memory.high mà chưa bị OOM kill. Nếu oom hoặc oom_kill tăng, cần điều tra sâu hơn.

## 6. Reclaim, swap và memory pressure

Khi memory cgroup tiến gần giới hạn, kernel có thể thu hồi một số trang để đáp ứng cấp phát mới.

### 6.1. Reclaim

Reclaim là quá trình kernel tìm các trang có thể thu hồi:

- File cache sạch có thể được bỏ vì có thể đọc lại từ storage.
- File cache bẩn cần được writeback trước khi giải phóng.
- Anonymous pages có thể cần swap nếu swap được bật và có thể sử dụng.
- Một số memory không thể reclaim dễ dàng, ví dụ pinned pages hoặc phần kernel memory tùy loại.

Reclaim tiêu tốn CPU và có thể tạo I/O. Khi áp lực lớn, thời gian cấp phát memory có thể tăng và ứng dụng trở nên chậm.

### 6.2. Swap

Swap cho phép chuyển một số anonymous page ít hoạt động từ RAM sang vùng swap. Khi tiến trình truy cập lại, page fault có thể cần đọc dữ liệu từ swap.

Swap có thể giảm nguy cơ OOM tức thời nhưng tạo độ trễ không ổn định. Nếu hệ thống liên tục swap-in/swap-out, nó có thể rơi vào tình trạng thrashing.

### 6.3. Memory pressure

Memory pressure mô tả mức độ hệ thống phải chật vật để đáp ứng yêu cầu memory. Một container có thể chưa chạm memory.max nhưng vẫn có latency cao do reclaim, page fault hoặc cạnh tranh memory trên host.

### 6.4. Pressure Stall Information (PSI)

Linux PSI cung cấp thông tin về thời gian task bị stall do thiếu tài nguyên:

- Memory PSI cho biết task bị chậm vì memory pressure.
- CPU PSI cho biết task phải chờ CPU.
- I/O PSI cho biết task bị stall do I/O.

Trên Linux có PSI, thông tin tổng thể thường có ở /proc/pressure/memory, /proc/pressure/cpu và /proc/pressure/io. Cgroup v2 có thể cung cấp memory.pressure, cpu.pressure và io.pressure theo nhóm.

Các dòng some và full biểu diễn những mức độ task bị stall khác nhau. some cho biết có ít nhất một task không idle bị stall trong khoảng đo. full cho biết tất cả task không idle trong phạm vi đo cùng bị stall tại một thời điểm. avg10, avg60, avg300 là tỷ lệ trung bình theo các cửa sổ thời gian; total là thời gian tích lũy theo đơn vị microsecond. Hãy dùng PSI cùng usage và latency để xác định áp lực có ảnh hưởng thật tới workload hay không.

## 7. OOM là gì?

**OOM (Out Of Memory)** là tình trạng kernel không thể đáp ứng một yêu cầu memory sau khi đã thử các biện pháp reclaim phù hợp. OOM killer có thể chọn một tiến trình để kết thúc nhằm giải phóng memory.

### 7.1. Cgroup OOM

Nếu một memory cgroup chạm giới hạn và không thể reclaim đủ memory, kernel có thể kích hoạt OOM trong phạm vi cgroup. Một hoặc nhiều tiến trình trong nhóm có thể bị kill theo chính sách kernel và cấu hình cgroup.

Điều này giúp giới hạn sự cố trong nhóm bị giới hạn thay vì nhất thiết làm host phải kill tiến trình ở nhóm không liên quan. Tuy nhiên, nó không bảo đảm host luôn an toàn nếu tổng memory toàn máy cũng cạn.

### 7.2. Luồng xử lý khi cgroup chạm giới hạn

```mermaid
flowchart TD
    A["Tiến trình yêu cầu cấp phát memory"] --> B["Kernel tính memory charge của cgroup"]
    B --> C{"Vượt ngưỡng hoặc hard limit?"}
    C -- "Chưa" --> D["Tiếp tục cấp phát"]
    C -- "Có" --> E["Thử reclaim memory"]
    E --> F{"Thu hồi đủ?"}
    F -- "Có" --> D
    F -- "Không" --> G["Cgroup OOM"]
    G --> H["OOM killer chọn tiến trình trong nhóm"]
    H --> I["Giải phóng memory và ghi nhận event"]
```

Sơ đồ mô tả luồng khái quát. Chi tiết reclaim, retry cấp phát và lựa chọn tiến trình phụ thuộc loại allocation, kernel và cấu hình cgroup.

### 7.3. Global OOM trên host

Global OOM xảy ra khi host thiếu memory ở phạm vi toàn hệ thống. Kernel có thể chọn tiến trình ở nhiều cgroup khác nhau dựa trên các tiêu chí như memory usage, oom_score_adj và chính sách kernel.

Một container có thể bị ảnh hưởng bởi global OOM dù memory usage của chính nó thấp hơn memory.max, vì host đang cạn tài nguyên.

### 7.4. OOM killer chọn tiến trình

OOM killer không nhất thiết chọn tiến trình vừa yêu cầu cấp phát memory. Kernel đánh giá các ứng viên theo heuristic và điều chỉnh như oom_score_adj. Tiến trình quan trọng có thể được bảo vệ tương đối bằng chính sách phù hợp, nhưng việc đặt giá trị cực đoan có thể chuyển rủi ro sang workload khác hoặc làm host khó phục hồi.

### 7.5. OOM kill và exit code

Tiến trình bị SIGKILL thường có thể được báo exit code 137 trong một số môi trường container vì 128 + số hiệu SIGKILL (9). Nhưng exit code 137 một mình không chứng minh OOM: tiến trình cũng có thể bị người quản trị hoặc hệ thống khác gửi SIGKILL.

Hãy xác nhận bằng trạng thái OOMKilled, event của orchestrator, memory.events, kernel log hoặc runtime event.

## 8. Cách chẩn đoán OOM

Khi container dừng bất ngờ hoặc bị restart, cần xác định OOM xảy ra ở cấp cgroup hay host và tiến trình nào bị kết thúc.

### 8.1. Kiểm tra runtime

Với Docker, docker inspect có thể cho biết trạng thái kết thúc và cờ OOMKilled. docker stats hiển thị memory usage hiện tại theo cách runtime trình bày.

```bash
docker inspect --format='{{.State.OOMKilled}} {{.State.ExitCode}}' <container>
docker stats <container>
```

Các lệnh trên là ví dụ; thay <container> bằng tên hoặc ID thực tế. Không dùng riêng một ảnh chụp docker stats sau khi container đã dừng để suy luận mức memory ngay trước OOM.

### 8.2. Kiểm tra cgroup v2

Trên host, tìm cgroup của PID bằng /proc/<pid>/cgroup, sau đó đọc các file controller tương ứng. Ví dụ nếu cgroup được mount tại /sys/fs/cgroup và tiến trình thuộc thư mục <path>:

```bash
cat /sys/fs/cgroup/<path>/memory.current
cat /sys/fs/cgroup/<path>/memory.max
cat /sys/fs/cgroup/<path>/memory.stat
cat /sys/fs/cgroup/<path>/memory.events
cat /sys/fs/cgroup/<path>/memory.pressure
```

<path> chỉ là placeholder. Đường dẫn thực tế phụ thuộc hierarchy, mount namespace và runtime; không được giả định mọi container nhìn thấy cùng một đường dẫn.

### 8.3. Kiểm tra log kernel

Trên host có quyền phù hợp, kernel log có thể ghi lại OOM kill và tiến trình được chọn:

```bash
dmesg -T | grep -i -E 'oom|out of memory|killed process'
journalctl -k --since '30 minutes ago'
```

Quyền đọc log có thể bị giới hạn; hệ thống production thường chuyển kernel event tới nền tảng logging hoặc monitoring riêng.

### 8.4. Phân biệt leak, spike và cache

Khi memory tăng:

1. Xem memory.current và memory.max.
2. Xem anon, file và các trường liên quan trong memory.stat.
3. Xem memory.events để biết high/max/oom có tăng không.
4. Xem PSI và page fault/reclaim nếu có.
5. So sánh với request rate, queue depth, số worker và thời điểm deploy.
6. Xác định memory tăng đều, tăng theo burst hay chỉ do cache có thể reclaim.

Memory tăng đều qua nhiều chu kỳ và không giảm sau khi tải hạ có thể gợi ý leak hoặc cache không có giới hạn. Một đợt tăng ngắn theo request burst có thể cần điều chỉnh concurrency hoặc buffer.

## 9. Giới hạn bộ nhớ trong Docker

Docker dùng cgroups của host để áp dụng memory constraints. Tùy phiên bản engine, kernel và cấu hình swap, các tùy chọn có thể có semantics hoặc khả năng hỗ trợ khác nhau.

### 9.1. --memory

--memory đặt giới hạn memory cho container, ví dụ:

```bash
docker run --memory=512m --name app-example my-image:latest
```

Đây là hard limit theo cgroup. Khi tiến trình trong container cần thêm memory mà kernel không thể reclaim đủ, cgroup OOM có thể xảy ra.

### 9.2. --memory-reservation

--memory-reservation là mức reservation/soft constraint mà Docker dùng để cấu hình hành vi memory tương ứng trên host hỗ trợ. Nó không thay thế hard limit --memory và không bảo đảm container luôn có sẵn đúng lượng RAM đó.

### 9.3. --memory-swap

Trong Docker, --memory-swap thường biểu diễn tổng memory cộng swap mà container có thể dùng, không chỉ riêng swap. Ví dụ nếu --memory=512m và --memory-swap=1g, phần chênh có thể là tối đa khoảng 512 MiB swap, nếu host và runtime hỗ trợ.

Nếu đặt --memory-swap bằng --memory, container không được dùng thêm swap theo semantics Docker phổ biến. Cần kiểm tra tài liệu engine và cấu hình host vì swap có thể bị tắt hoặc không được hỗ trợ.

### 9.4. Quan sát

```bash
docker inspect app-example
docker stats app-example
```

docker stats hữu ích để xem xu hướng, nhưng cần đọc cách engine tính cache và memory usage ở phiên bản đang chạy. Khi cần điều tra chi tiết, đối chiếu với cgroup files và metric host.

## 10. CPU quota, period và weight

CPU limit thường không phải là giới hạn xung nhịp. Cgroups giới hạn thời gian CPU mà nhóm tiến trình được chạy trong một chu kỳ hoặc đặt trọng số tương đối khi cạnh tranh.

### 10.1. CPU quota và period

Trong cgroup v2, cpu.max có hai giá trị: quota và period, tính bằng microsecond. Tỷ lệ quota/period biểu diễn lượng CPU time tối đa trung bình trong mỗi chu kỳ:

```text
cpu.max = 150000 100000

quota = 150000 microseconds
period = 100000 microseconds
CPU capacity tương đương = 1.5 CPU
```

Một cgroup có quota 150 ms trong period 100 ms có thể chạy tổng cộng 1.5 CPU-second cho mỗi giây theo cách diễn giải capacity trung bình. Nó có thể chạy đồng thời trên nhiều core cho tới khi dùng hết quota, sau đó bị throttle phần còn lại của period.

Giá trị max 100000 biểu thị không đặt quota cứng tại cấp đó, dù giới hạn CPU ở ancestor vẫn có thể áp dụng.

### 10.2. cpu.weight

cpu.weight trong cgroup v2 điều chỉnh tỷ trọng CPU tương đối giữa các cgroup anh em khi chúng cạnh tranh CPU. Nó không phải hard cap và không bảo đảm một lượng CPU cố định nếu host rảnh hoặc nếu có giới hạn khác.

Weight cao hơn giúp nhóm nhận phần CPU lớn hơn tương đối so với nhóm có weight thấp hơn trong cùng phạm vi cạnh tranh.

### 10.3. cpuset

cpuset.cpus giới hạn tập CPU mà cgroup được phép chạy. Ví dụ cgroup chỉ được chạy trên CPU 2 và 3 thì dù quota cho phép 4 CPU, nó vẫn không thể sử dụng ngoài tập đó.

Cpuset kiểm soát vị trí CPU; quota kiểm soát tổng CPU time; weight điều chỉnh tỷ lệ chia sẻ. Ba cơ chế giải quyết các mục tiêu khác nhau.

### 10.4. Giao diện cgroup v1

Trong cgroup v1, các file thường gặp gồm:

- cpu.cfs_quota_us: quota CPU.
- cpu.cfs_period_us: chu kỳ quota.
- cpu.shares: trọng số tương đối khi tranh chấp.
- cpuset.cpus: tập CPU cho phép.

Tên và giá trị mặc định có thể khác theo kernel và runtime. Đọc đúng controller và hierarchy trên host trước khi diễn giải.

## 11. CPU throttling và ảnh hưởng tới ứng dụng

**CPU throttling** xảy ra khi cgroup đã dùng hết quota CPU được cấp trong period hiện tại. Kernel tạm ngừng cho các task trong nhóm chạy cho tới khi period mới bắt đầu hoặc quota được cấp lại.

### 11.1. Vì sao bị throttle?

Ví dụ cgroup có quota tương đương 1 CPU nhưng ứng dụng có 8 worker runnable. Nhiều worker có thể chạy đồng thời trên các core khác nhau và tiêu thụ hết quota sớm trong period. Sau đó toàn nhóm phải chờ dù các CPU trên host có thể vẫn còn năng lực.

### 11.2. Throttling làm tăng tail latency

Một request có thể bắt đầu xử lý ngay sau khi quota đã cạn. Nó phải chờ tới period kế tiếp mới được chạy tiếp. Điều này tạo các khoảng chờ theo chu kỳ và có thể làm p95/p99 tăng dù CPU utilization trung bình không chạm 100% toàn host.

Nếu period dài, burst và thời điểm cạn quota có thể làm độ trễ đáng kể. Không nên chỉ nhìn average CPU để kết luận ứng dụng thiếu CPU hay không.

```mermaid
sequenceDiagram
    participant T as Worker trong cgroup
    participant K as CPU scheduler
    T->>K: Chạy và tiêu thụ quota
    K-->>T: Quota của period đã hết
    Note over T,K: Task bị throttle, phải chờ
    K->>T: Period mới, quota được cấp lại
    T->>K: Tiếp tục chạy
```

### 11.3. cpu.stat

Trong cgroup v2, cpu.stat có thể cung cấp:

- usage_usec: tổng CPU time đã dùng.
- user_usec: CPU time ở user mode.
- system_usec: CPU time ở kernel mode.
- nr_periods: số period quota đã diễn ra.
- nr_throttled: số period có throttling.
- throttled_usec: tổng thời gian bị throttle theo accounting kernel.

Trường có thể khác theo phiên bản/kernel/controller. Hãy so sánh delta giữa hai lần đọc thay vì chỉ nhìn counter tích lũy.

### 11.4. Phân biệt quota và CPU contention

Một container có thể chậm vì:

- Bị throttle do quota.
- Cạnh tranh CPU với workload khác khi weight thấp.
- Chỉ được phép chạy trên ít CPU do cpuset.
- Host bị CPU pressure hoặc có tác vụ kernel nặng.
- Ứng dụng tạo quá nhiều thread hoặc chờ lock.

Các nguyên nhân cần cách xử lý khác nhau. Tăng CPU limit không giải quyết lock contention hoặc I/O wait.

## 12. Giới hạn tài nguyên trong Kubernetes

Kubernetes dùng requests và limits để scheduler đặt Pod và runtime cấu hình cgroups cho container. Cách ánh xạ chi tiết phụ thuộc phiên bản Kubernetes, container runtime, kernel và cấu hình node.

### 12.1. Memory request và limit

- resources.requests.memory giúp scheduler tính toán khả năng đặt Pod trên node và tham gia một số quyết định OOM.
- resources.limits.memory thường được runtime áp dụng thành giới hạn memory cgroup.

Nếu container vượt memory limit, kernel có thể kích hoạt cgroup OOM. Kubernetes có thể ghi nhận container với reason OOMKilled và restart theo restart policy.

### 12.2. CPU request và limit

- resources.requests.cpu là nhu cầu CPU được scheduler dùng để đặt Pod; nó cũng thường liên quan CPU weight/shares khi cạnh tranh.
- resources.limits.cpu thường được áp dụng thành quota cứng, vì vậy container có thể bị throttled khi chạm giới hạn.

Request không phải core riêng. Muốn placement CPU cụ thể hoặc exclusive CPU cho workload phù hợp, cần cấu hình CPU Manager/Topology Manager và QoS theo yêu cầu cluster.

### 12.3. QoS class

Kubernetes phân Pod vào các lớp QoS:

- **Guaranteed:** mọi container có CPU và memory request/limit được đặt, và request bằng limit cho từng tài nguyên theo quy tắc Kubernetes.
- **Burstable:** có request hoặc limit nhưng không đáp ứng điều kiện Guaranteed.
- **BestEffort:** không khai báo request/limit CPU và memory.

QoS class ảnh hưởng tới thứ tự lựa chọn khi node chịu áp lực memory, nhưng không thay thế việc đặt limit và sizing đúng. OOM score còn phụ thuộc request, usage, node capacity và chính sách kubelet/kernel.

### 12.4. Quan sát Pod

```bash
kubectl describe pod <pod-name>
kubectl get pod <pod-name> -o wide
kubectl top pod <pod-name>
kubectl top node
```

describe giúp xem trạng thái container, restart count và event như OOMKilled. top cần Metrics Server hoặc nguồn metrics tương thích; số liệu thường là mẫu gần thời điểm truy vấn, không thay thế counter cgroup và lịch sử monitoring.

## 13. Ví dụ: container bị OOM

Giả sử một API container có memory limit 512 MiB. Khi tải tăng, memory.current dần tiến tới memory.max. Ứng dụng tạo nhiều buffer và cache trong heap; file cache cũng tăng do đọc file cấu hình và dữ liệu.

### 13.1. Dấu hiệu

- Container restart và trạng thái trước đó báo OOMKilled.
- memory.current sát memory.max trước khi container dừng.
- memory.events có max, oom hoặc oom_kill tăng.
- memory.stat cho thấy anon tăng nhanh hơn file cache.
- Request rate hoặc số request đồng thời tăng trước sự cố.

### 13.2. Phân tích

1. So sánh memory.current và memory.max theo thời gian.
2. Xác định anon hay file cache là phần tăng chính.
3. Kiểm tra heap, buffer, số request đồng thời và queue.
4. Xem log kernel/runtime để xác nhận cgroup OOM.
5. Kiểm tra memory pressure và reclaim trước khi OOM.
6. Xác định có memory leak, cache không giới hạn hay concurrency quá cao.

### 13.3. Hướng khắc phục

- Giới hạn kích thước cache và buffer.
- Giảm số request/worker đồng thời nếu memory trên mỗi request lớn.
- Sửa leak hoặc giải phóng object không còn dùng.
- Điều chỉnh memory request/limit dựa trên số đo và capacity node.
- Theo dõi memory.events, PSI và restart sau thay đổi.

Chỉ tăng limit mà không kiểm tra memory leak hoặc tổng capacity node có thể chuyển sự cố sang host hoặc workload khác.

## 14. Ví dụ: CPU throttling làm API chậm

Giả sử một API có CPU limit 1 core nhưng chạy 12 worker. Khi burst traffic tới, các worker chạy song song và nhanh chóng dùng hết quota trong mỗi period.

### 14.1. Dấu hiệu

- CPU usage trung bình của container có vẻ thấp hơn kỳ vọng.
- nr_throttled và throttled_usec tăng nhanh.
- p95/p99 latency tăng theo burst.
- Host vẫn còn CPU rảnh hoặc workload khác dùng CPU bình thường.

### 14.2. Phân tích

1. Đọc cpu.max để biết quota và period.
2. Đọc cpu.stat ở hai thời điểm để tính delta throttling.
3. Xem CPU pressure của cgroup và host.
4. Kiểm tra số worker runnable, lock contention và thời gian xử lý mỗi request.
5. So sánh latency khi tăng quota trong môi trường kiểm thử có kiểm soát.

### 14.3. Hướng khắc phục

- Điều chỉnh CPU limit nếu workload thực sự cần nhiều CPU và node còn capacity.
- Điều chỉnh worker count để tránh tạo burst runnable quá lớn.
- Giảm CPU work trên đường request nóng.
- Tối ưu lock, serialization, compression hoặc thuật toán.
- Nếu chỉ bị cạnh tranh tương đối, xem lại CPU request/weight; nếu bị quota, thay đổi weight đơn thuần sẽ không bỏ hard cap.

## 15. Quy trình chẩn đoán tài nguyên container

Khi container chậm, restart hoặc không ổn định, hãy thu thập số liệu ở cả ba phạm vi: ứng dụng, cgroup/container và host.

1. Xác định container/Pod, PID, node và thời điểm bắt đầu sự cố.
2. Kiểm tra restart count, exit reason, OOMKilled và event.
3. Xác định cgroup v1/v2 và đường dẫn cgroup của tiến trình.
4. Đọc memory.current/max/stat/events/pressure và cpu.max/stat/pressure nếu có.
5. So sánh counter theo delta và đối chiếu với latency, request rate, queue depth.
6. Kiểm tra host memory, swap, CPU utilization, PSI và I/O pressure.
7. Phân biệt OOM cgroup, global OOM, CPU throttling, CPU contention, I/O wait và lock contention.
8. Thay đổi một giới hạn hoặc một yếu tố ứng dụng trong môi trường kiểm thử.
9. Đo lại throughput, p95/p99, restart, throttling và memory pressure.
10. Đặt alert cho xu hướng và sự kiện trước khi container chạm giới hạn.

### 15.1. Bộ chỉ số nên theo dõi

| Tài nguyên | Chỉ số | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Memory | current/max, anon/file, memory.events | Có gần hard limit hoặc reclaim không? |
| Memory | PSI, swap, page fault | Task có stall vì thiếu memory không? |
| CPU | usage, quota, nr_throttled, throttled_usec | Có bị hard quota throttle không? |
| CPU | cpu.weight, CPU PSI, cpuset | Có cạnh tranh hoặc bị giới hạn placement không? |
| Ứng dụng | heap, buffer, worker, queue, latency | Thành phần nào làm usage tăng hoặc request chậm? |
| Host | available memory, swap, CPU, I/O | Host có đang thiếu capacity hoặc bị pressure không? |

### 15.2. Cách tránh kết luận sai

- Không kết luận OOM chỉ từ exit code 137; cần event hoặc log xác nhận.
- Không kết luận memory leak chỉ từ memory usage cao; kiểm tra anon, cache và xu hướng.
- Không kết luận thiếu CPU chỉ từ CPU usage; kiểm tra throttling và PSI.
- Không tăng limit vượt capacity node mà không đánh giá tổng tải.
- Không chỉ xem metric trong container; global OOM và host pressure có thể đến từ workload khác.

## 16. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Container có namespace nên có RAM riêng.” | Namespace cô lập góc nhìn; cgroups mới theo dõi và giới hạn tài nguyên, RAM vẫn thuộc host. |
| “RSS bằng memory usage của container.” | RSS là metric theo tiến trình; cgroup memory có thể tính thêm page cache và các loại memory khác. |
| “Memory limit chỉ giới hạn heap.” | Memory cgroup accounting có thể tính anon, file cache và một số kernel memory theo kernel/configuration. |
| “memory.high là hard limit.” | memory.high tạo áp lực reclaim/điều tiết; memory.max mới là hard limit trong cgroup v2. |
| “OOM luôn có nghĩa host hết RAM.” | OOM có thể xảy ra riêng trong một memory cgroup dù host vẫn còn memory. |
| “Exit code 137 chắc chắn là OOM.” | Nó thường biểu thị SIGKILL nhưng cần OOMKilled/event/log để xác nhận. |
| “Swap luôn giải quyết được OOM.” | Swap có giới hạn và latency cao; thrashing có thể làm ứng dụng chậm nghiêm trọng. |
| “CPU limit là giới hạn xung nhịp.” | CPU quota giới hạn CPU time; khi hết quota, task bị throttle tới period tiếp theo. |
| “CPU weight là hard cap.” | Weight chỉ điều chỉnh tỷ trọng tương đối khi các nhóm cạnh tranh. |
| “CPU request trong Kubernetes là core được dành riêng.” | Request chủ yếu giúp scheduler đặt Pod và cấu hình trọng số; exclusive CPU cần cơ chế khác. |
| “Tăng worker luôn tăng throughput.” | Nhiều worker có thể làm quota cạn sớm, tăng contention và tail latency. |
| “docker stats đủ để tìm mọi nguyên nhân.” | Cần đối chiếu cgroup counters, PSI, kernel log, host metrics và telemetry ứng dụng. |
| “Tăng memory/CPU limit luôn là cách sửa tốt.” | Phải xét capacity node, leak, cache, concurrency và tác động tới workload khác. |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Namespace và cgroups khác nhau thế nào?

**Trả lời:** Namespace giới hạn góc nhìn về tài nguyên/đối tượng; cgroups nhóm tiến trình để đo lường, ưu tiên và giới hạn mức sử dụng tài nguyên.

**Câu 2.** memory.current và memory.max trong cgroup v2 biểu thị gì?

**Trả lời:** memory.current là memory đang được charge cho cgroup và nhóm con; memory.max là hard limit của nhóm tại cấp đó.

**Câu 3.** Vì sao memory.current có thể lớn hơn tổng RSS của các tiến trình?

**Trả lời:** Cgroup accounting có thể bao gồm page cache, kernel memory và các khoản charge khác; RSS là metric theo tiến trình với phạm vi khác.

**Câu 4.** Phân biệt memory.high và memory.max.

**Trả lời:** memory.high tạo áp lực reclaim/điều tiết khi vượt ngưỡng; memory.max là hard limit có thể dẫn tới cgroup OOM nếu không reclaim đủ.

**Câu 5.** Cgroup OOM khác global OOM như thế nào?

**Trả lời:** Cgroup OOM phát sinh do giới hạn memory của một nhóm; global OOM xảy ra khi host thiếu memory toàn hệ thống và có thể ảnh hưởng nhiều nhóm.

**Câu 6.** Vì sao exit code 137 chưa đủ xác nhận OOM?

**Trả lời:** Nó thường tương ứng tiến trình nhận SIGKILL; cần kiểm tra OOMKilled, memory.events hoặc kernel/runtime log để biết SIGKILL có phải do OOM hay không.

**Câu 7.** cpu.max = 150000 100000 tương đương giới hạn bao nhiêu CPU?

**Trả lời:** Quota 150.000 microsecond trong period 100.000 microsecond tương đương trung bình 1,5 CPU.

**Câu 8.** CPU weight khác CPU quota thế nào?

**Trả lời:** Weight chia tỷ trọng tương đối khi có cạnh tranh; quota đặt mức CPU time tối đa trong chu kỳ và có thể gây throttling.

**Câu 9.** Những counter nào giúp phát hiện CPU throttling trong cgroup v2?

**Trả lời:** nr_throttled và throttled_usec trong cpu.stat; cần xem delta theo thời gian cùng quota và latency.

**Câu 10.** Vì sao cần theo dõi cả container và host khi chẩn đoán tài nguyên?

**Trả lời:** Container có thể bị cgroup limit hoặc global host pressure; host metrics giúp phân biệt giới hạn cục bộ với thiếu capacity toàn máy.

## Ghi nhớ

Container dùng chung kernel và tài nguyên vật lý của host. Namespaces giới hạn góc nhìn; cgroups theo dõi và điều khiển mức sử dụng. Trong cgroup v2, memory.current cho biết memory đang được charge, memory.max là hard limit, memory.high tạo áp lực reclaim và memory.events ghi lại các sự kiện giới hạn/OOM. Memory accounting có thể gồm anonymous memory, page cache và một số kernel memory, vì vậy RSS không đồng nghĩa memory usage của cgroup.

Khi reclaim không đủ, cgroup OOM có thể kết thúc tiến trình; global OOM xảy ra khi host thiếu memory ở phạm vi toàn máy. Exit code 137 chỉ gợi ý SIGKILL, cần xác nhận bằng event hoặc log. CPU quota/period giới hạn CPU time; cpu.weight chia tỷ trọng khi cạnh tranh; cpuset giới hạn CPU được phép chạy. Hết quota làm task bị throttle và có thể tăng tail latency. Hãy đọc memory và CPU counters theo delta, kết hợp PSI, host metrics và telemetry ứng dụng trước khi điều chỉnh limit. Mục tiêu là giữ workload trong capacity, bảo vệ các container khác và duy trì latency ổn định.
