# Khái niệm controller và khác biệt nền tảng giữa cgroups v1 với v2

## Bối cảnh và mục tiêu

Linux container dùng chung kernel với máy chủ. Namespaces tạo góc nhìn cô lập về process, network, mount, IPC, hostname và user; còn **control groups (cgroups)** tổ chức tiến trình thành các nhóm để kernel theo dõi và điều khiển việc sử dụng tài nguyên. Nhờ cgroups, hệ thống có thể giới hạn bộ nhớ, phân chia thời gian CPU, kiểm soát số lượng process và quản lý I/O cho từng workload.

Trong cgroups, **controller** là thành phần của kernel cung cấp chính sách hoặc cơ chế theo dõi, giới hạn, phân bổ một loại tài nguyên hay một nhóm hành vi. Ví dụ, memory controller quản lý mức sử dụng bộ nhớ; CPU controller điều khiển mức phân bổ CPU; pids controller giới hạn số lượng process/task mà một nhóm có thể tạo.

Linux đã có hai thế hệ giao diện cgroups chính: v1 và v2. Cgroups v1 cho phép nhiều hierarchy riêng, mỗi hierarchy có thể gắn với một tập controller. Cgroups v2 chuyển sang một hierarchy thống nhất với mô hình phân cấp và quy tắc quản lý controller nhất quán hơn. Hiểu khác biệt này giúp người học đọc đúng file dưới /sys/fs/cgroup, hiểu cách container engine áp dụng giới hạn tài nguyên và xử lý sự cố trên các máy Linux khác nhau.

Bài học thuộc chương **Cơ chế cô lập bằng Linux namespaces và cgroups** của module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Module giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối, chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai.

Sau bài học, người học có thể:

- Giải thích cgroup, hierarchy, cgroup node và controller.
- Phân biệt việc tổ chức tiến trình với việc controller thực thi chính sách tài nguyên.
- Mô tả các controller thường gặp như cpu, memory, io, pids và cpuset.
- So sánh kiến trúc nhiều hierarchy của cgroups v1 với unified hierarchy của v2.
- Nhận diện các interface và file điều khiển thường gặp ở mỗi phiên bản.
- Kiểm tra hệ thống đang dùng cgroups v1, v2 hay hybrid.
- Giải thích cách container engine, systemd và Kubernetes sử dụng cgroups để quản lý workload.

## Cgroup, hierarchy và controller

### Cgroup là gì?

**Control group**, thường viết tắt là cgroup, là một nhóm tiến trình được kernel tổ chức dưới một cây phân cấp. Mỗi cgroup có thể nhận chính sách quản lý tài nguyên và có các cgroup con kế thừa hoặc chịu sự chi phối của giới hạn ở cấp cha.

Cgroup không phải một container hoàn chỉnh. Nó không tự tạo filesystem riêng, network namespace hay hostname riêng. Cgroup tập trung vào việc tổ chức và kiểm soát việc sử dụng tài nguyên của các tiến trình. Một container thường kết hợp cgroups với namespaces, filesystem riêng, cấu hình mạng và các cơ chế bảo mật khác.

Ví dụ, một máy chủ có thể tổ chức workload thành cây:

    /
    ├── system.slice
    │   ├── ssh.service
    │   └── container-runtime.service
    ├── user.slice
    │   ├── user-1000.slice
    │   │   ├── session-1.scope
    │   │   └── app.slice
    │   └── user-1001.slice
    └── machine.slice
        ├── container-a.scope
        └── container-b.scope

Đây là cách minh họa phổ biến khi systemd quản lý cgroups. Tên và vị trí thực tế phụ thuộc cấu hình systemd, engine và cách workload được khởi chạy. Mỗi node trong cây là một cgroup; tiến trình được gắn vào một node và chịu chính sách tại node đó cùng các giới hạn áp dụng từ tổ tiên.

### Controller là gì?

**Controller** là phần chức năng của kernel gắn với cgroup để theo dõi hoặc điều khiển một loại tài nguyên. Controller cung cấp các file interface trong cgroup filesystem. Người quản trị hoặc phần mềm quản lý ghi cấu hình vào những file này và đọc số liệu từ chúng.

Có thể hiểu mối quan hệ như sau:

- **Cgroup core** cung cấp cấu trúc nhóm, hierarchy, quan hệ cha-con và cơ chế gắn tiến trình.
- **Controller** thực thi chính sách cho một loại tài nguyên hoặc hành vi, chẳng hạn CPU, memory, I/O hay số process.
- **Cgroup filesystem** hiển thị các file để phần mềm cấu hình và quan sát.
- **Container engine hoặc system manager** tạo cgroup, gắn tiến trình vào nhóm và thiết lập giá trị controller theo yêu cầu của workload.

Controller không phải một container, cũng không phải một tiến trình daemon độc lập. Nó là chức năng kernel được cung cấp thông qua cgroup subsystem.

### Các controller thường gặp

| Controller | Tài nguyên hoặc hành vi | Ví dụ khả năng quản lý |
|---|---|---|
| cpu | Thời gian CPU và phân bổ CPU tương đối | Đặt quota, period hoặc weight |
| cpuset | CPU và NUMA node được phép sử dụng | Giới hạn workload vào một tập CPU |
| memory | Bộ nhớ | Theo dõi mức dùng, đặt ngưỡng và giới hạn bộ nhớ |
| io | I/O của block device | Giới hạn hoặc phân bổ băng thông và IOPS theo thiết bị |
| pids | Số lượng process/task | Đặt giới hạn số process trong nhóm |
| hugetlb | Huge pages | Giới hạn mức dùng huge pages theo kích thước |
| rdma | Tài nguyên RDMA | Theo dõi hoặc giới hạn tài nguyên RDMA được hỗ trợ |
| devices (v1) | Quyền truy cập thiết bị | Cho phép hoặc từ chối loại thiết bị theo quy tắc |
| freezer (v1) | Trạng thái đóng băng task | Đóng băng hoặc tiếp tục nhóm task |

Tên controller, file interface và mức hỗ trợ tùy phiên bản kernel. Cgroups v2 không giữ nguyên mọi controller và mọi file của v1. Ví dụ, controller devices riêng biệt của v1 không xuất hiện như một controller file thông thường trong v2; các hệ thống hiện đại có thể dùng cơ chế BPF gắn với cgroup để kiểm soát truy cập thiết bị.

### Controller và giới hạn tài nguyên ở cấp cha-con

Cgroups tổ chức thành cây nên chính sách tài nguyên có tính phân cấp. Một cgroup con chịu giới hạn của chính nó và của các tổ tiên. Nếu nhóm cha chỉ được dùng một phần CPU hoặc bộ nhớ, tổng mức dùng của các nhóm con không thể vượt quá giới hạn áp dụng ở cấp cha.

Ví dụ:

    workload.slice
    CPU quota: tổng cộng tối đa 2 CPU
    |
    +-- api.service
    |   CPU quota: tối đa 1.5 CPU
    |
    +-- worker.service
        CPU quota: tối đa 1 CPU

Hai cgroup con có thể có tổng quota khai báo lớn hơn giới hạn cha, nhưng khi chạy đồng thời, mức tiêu thụ thực tế vẫn chịu giới hạn của cgroup cha. Cách phân chia và cơ chế kế thừa cụ thể tùy controller.

Cần phân biệt hai khái niệm:

- **Limit/quota** đặt trần sử dụng tài nguyên. Ví dụ memory.max giới hạn bộ nhớ tối đa của cgroup trong v2.
- **Weight/share** xác định tỷ lệ ưu tiên tương đối khi nhiều nhóm cạnh tranh tài nguyên. Weight không phải mức CPU tối thiểu được bảo đảm và cũng không phải quota cứng.

## Các controller quan trọng trong thực hành

### CPU controller

CPU controller giúp kiểm soát lượng thời gian CPU mà nhóm có thể sử dụng hoặc trọng số tương đối khi cạnh tranh CPU.

Trong cgroups v2, file cpu.max có hai giá trị: quota và period, tính bằng microsecond. Ví dụ:

    50000 100000

Cấu hình này cho phép nhóm sử dụng tối đa 50.000 microsecond trong mỗi chu kỳ 100.000 microsecond, tương đương quota 0,5 CPU theo cách tính tổng thời gian CPU. Giá trị max thay cho quota biểu thị không đặt quota cứng.

File cpu.weight điều khiển mức ưu tiên tương đối của nhóm trong các tình huống tranh chấp CPU. Khi các nhóm có weight khác nhau cùng cạnh tranh CPU, scheduler phân phối thời gian theo trọng số; nếu không có tranh chấp thì weight không tự tạo giới hạn cứng.

Ở cgroups v1, CPU controller thường dùng các file như cpu.cfs_quota_us, cpu.cfs_period_us và cpu.shares. Tên và ý nghĩa có nét tương ứng nhưng không nên sao chép giá trị hoặc script giữa v1 và v2 mà không chuyển đổi.

### Memory controller

Memory controller theo dõi và giới hạn bộ nhớ mà các task trong cgroup sử dụng. Tùy phiên bản, phạm vi accounting có thể bao gồm anonymous memory, page cache và các loại bộ nhớ kernel được hỗ trợ.

Trong cgroups v2, các file thường gặp gồm:

- memory.current: mức bộ nhớ hiện tại được tính cho cgroup.
- memory.max: giới hạn tối đa; max có nghĩa không đặt giới hạn cứng tại file này.
- memory.high: ngưỡng áp lực, khi vượt qua kernel có thể tăng reclaim và làm tiến trình chậm lại.
- memory.events: bộ đếm sự kiện như high, max, oom và oom_kill.
- memory.swap.max: giới hạn swap được tính cho cgroup nếu hệ thống hỗ trợ.

memory.high và memory.max có vai trò khác nhau. memory.high là ngưỡng điều tiết, thường khiến tiến trình chịu áp lực reclaim; memory.max là giới hạn cứng hơn và khi không thể thu hồi đủ bộ nhớ, hệ thống có thể kích hoạt cơ chế OOM trong phạm vi liên quan.

Trong cgroups v1, các file phổ biến có tên như memory.limit_in_bytes, memory.usage_in_bytes và memory.failcnt. Không nên giả định những file này tồn tại trên máy đang dùng cgroups v2.

### I/O controller

I/O controller quản lý hoạt động đọc/ghi đối với thiết bị block. Trong v2, controller có tên io và thường cung cấp các file như io.stat, io.max và io.weight.

- io.stat cung cấp số liệu I/O theo thiết bị.
- io.max cho phép đặt giới hạn theo thiết bị, chẳng hạn giới hạn bytes per second hoặc IOPS.
- io.weight điều chỉnh tỷ trọng tương đối khi các nhóm cạnh tranh tài nguyên I/O, tùy thiết bị và scheduler.

Trong v1, controller tương ứng thường được gọi là blkio và có các file như blkio.throttle.read_bps_device, blkio.throttle.write_bps_device hoặc blkio.weight.

Khả năng áp dụng giới hạn I/O phụ thuộc loại thiết bị, filesystem, kernel và tầng lưu trữ bên dưới. Một container dùng overlay filesystem hoặc volume qua network filesystem có thể có đường đi I/O phức tạp hơn một block device trực tiếp.

### PIDs controller

PIDs controller giới hạn số lượng process/task mà một cgroup có thể tạo hoặc chứa. Nó giúp ngăn workload tạo quá nhiều tiến trình và làm cạn tài nguyên hệ thống.

Trong v2, file pids.max đặt giới hạn và pids.current cho biết số hiện tại. Giá trị max không giới hạn nếu controller hỗ trợ và file được đặt như vậy. Khi đạt giới hạn, thao tác tạo task mới có thể thất bại với lỗi tương ứng.

Trong v1, controller pids cũng cung cấp các file pids.max và pids.current. Đây là một trong những interface khá tương đồng giữa hai phiên bản.

### Cpuset controller

Cpuset controller giới hạn CPU và NUMA memory node mà task được phép chạy hoặc cấp phát. Nó hữu ích trong các hệ thống cần kiểm soát locality, hiệu năng hoặc phân vùng CPU.

Trong v2, các file thường gặp gồm cpuset.cpus, cpuset.cpus.effective, cpuset.mems và cpuset.mems.effective. Các file effective cho biết tập tài nguyên thực tế được áp dụng sau khi xét giới hạn từ tổ tiên và cấu hình hệ thống.

Cpuset cần cấu hình cẩn thận: nếu không có CPU hoặc memory node hợp lệ trong tập được phép, task có thể không chạy hoặc cấp phát bộ nhớ như mong muốn. Trên hệ thống có NUMA, việc chọn CPU và memory node không phù hợp có thể làm tăng độ trễ truy cập bộ nhớ.

## Cgroups v1: nhiều hierarchy theo controller

Cgroups v1 là thiết kế ban đầu của Linux control groups. Đặc trưng nền tảng của v1 là **nhiều hierarchy riêng biệt**, và mỗi hierarchy có thể gắn với một hoặc nhiều controller.

Ví dụ, hệ thống có thể mount controller CPU ở /sys/fs/cgroup/cpu, memory ở /sys/fs/cgroup/memory và pids ở /sys/fs/cgroup/pids. Một tiến trình có thể thuộc một cgroup trong hierarchy CPU và một cgroup khác trong hierarchy memory.

Sơ đồ minh họa:

    /sys/fs/cgroup/
    |
    +-- cpu/
    |   +-- service-a/
    |   +-- service-b/
    |
    +-- memory/
    |   +-- service-a/
    |   +-- service-b/
    |
    +-- pids/
        +-- service-a/
        +-- service-b/

Cách bố trí thực tế phụ thuộc các controller được mount và cách hệ thống quản lý chúng. Các controller có thể được ghép chung vào một hierarchy, nhưng không thể gắn cùng một controller vào nhiều hierarchy khác nhau tại cùng thời điểm. Điều này khiến việc phối hợp các controller và quản lý cây nhóm phức tạp hơn.

### Đặc điểm của v1

- Mỗi controller hoặc nhóm controller có thể có hierarchy riêng.
- Một tiến trình có thể thuộc các cgroup khác nhau ở các hierarchy khác nhau.
- Nhiều controller có bộ file và quy tắc riêng, nên công cụ quản lý phải xử lý nhiều đường dẫn.
- Cách đặt tên và ý nghĩa một số file có thể khác nhau giữa controller.
- Hỗ trợ cgroup namespaces và controller thay đổi theo phiên bản kernel.
- Một số controller có tính năng riêng của v1 không được chuyển nguyên trạng sang v2.

Cgroups v1 đã được sử dụng rộng rãi trong nhiều năm và vẫn có thể gặp trên hệ thống cũ hoặc hệ thống được cấu hình tương thích. Người vận hành cần nhận biết v1 để đọc đúng đường dẫn và không áp dụng lệnh dành cho v2.

### Xem thông tin v1

File /proc/cgroups liệt kê các controller kernel biết đến, số hierarchy và số cgroup liên quan. Cột enabled cho biết controller có được bật hay không; thông tin này không tự nó cho biết mọi controller đã được mount ở đâu.

File /proc/self/cgroup cho biết tiến trình hiện tại thuộc cgroup nào theo từng hierarchy:

    cat /proc/cgroups
    cat /proc/self/cgroup
    mount | grep cgroup

Một dòng /proc/self/cgroup có dạng:

    5:memory:/system.slice/example.service

Trong ví dụ, số hierarchy là 5, controller là memory và đường dẫn cgroup của tiến trình là /system.slice/example.service. Dạng hiển thị thực tế phụ thuộc phiên bản và cấu hình.

## Cgroups v2: unified hierarchy

Cgroups v2 được thiết kế để giải quyết nhiều bất nhất của v1 bằng cách dùng **một hierarchy thống nhất**. Các controller được tổ chức trong cùng cây cgroup và được bật/tắt cho các nhánh con thông qua interface thống nhất.

Trên hệ thống dùng v2, cgroup filesystem thường được mount tại /sys/fs/cgroup với filesystem type cgroup2.

Sơ đồ minh họa:

    /sys/fs/cgroup/                 (unified hierarchy)
    |
    +-- system.slice/
    |   +-- api.service/
    |   +-- worker.service/
    |
    +-- user.slice/
    |   +-- user-1000.slice/
    |
    +-- machine.slice/
        +-- container-a.scope/
        +-- container-b.scope/

Các controller có thể được bật cho một nhánh con trong hierarchy thống nhất. Một tiến trình có một vị trí cgroup thống nhất trong cây này, thay vì có vị trí khác nhau trong nhiều hierarchy controller như v1.

### Đặc điểm nền tảng của v2

- Dùng một unified hierarchy cho các controller được hỗ trợ.
- Controller được bật cho cgroup con thông qua file cgroup.subtree_control của cgroup cha.
- Các controller chỉ xuất hiện ở một nhánh khi được hỗ trợ và đã được bật từ cấp cha phù hợp.
- Interface được chuẩn hóa hơn, với các tên file như cpu.max, memory.max và io.max.
- Có quy tắc phân cấp rõ ràng hơn, gồm quy tắc no-internal-process đối với domain controller.
- Một số chức năng v1 được thay bằng cơ chế khác hoặc không có interface tương đương trực tiếp.

### Controller availability và subtree control

Trong v2, file cgroup.controllers liệt kê các controller có sẵn để cgroup hiện tại bật cho các cgroup con. File cgroup.subtree_control thể hiện các controller đã được bật cho subtree bên dưới.

Ví dụ, tại một cgroup cha được phép quản lý:

    cat cgroup.controllers
    cat cgroup.subtree_control

Nếu controller memory có trong cgroup.controllers, người quản lý có thể bật cho các cgroup con bằng thao tác ghi +memory vào cgroup.subtree_control, nếu quyền và điều kiện hierarchy cho phép.

Việc bật controller tại cha làm cho interface controller tương ứng có thể xuất hiện ở các cgroup con. Cần hiểu chiều tác động: controller được bật trong subtree_control của cgroup cha để quản lý các cgroup con, chứ không phải cứ ghi vào file tại một cgroup bất kỳ là controller tự xuất hiện cho mọi nơi.

Không nên thử bật controller trực tiếp ở root của host hoặc thay đổi hierarchy do systemd/container runtime quản lý trên máy dùng chung. Hãy sử dụng subtree được systemd delegate hoặc một VM lab riêng.

### Quy tắc no-internal-process

Một khác biệt quan trọng của cgroups v2 là quy tắc **no-internal-process** đối với domain controllers. Khi một cgroup trung gian bật domain controllers để phân phối tài nguyên cho các cgroup con, cgroup đó không được đồng thời chứa tiến trình trực tiếp. Các tiến trình cần được đặt trong các cgroup lá phù hợp.

Ví dụ:

    workload.slice/          (cgroup cha, phân phối controller)
    |
    +-- api/                 (cgroup con chứa tiến trình API)
    |
    +-- worker/              (cgroup con chứa tiến trình worker)

Cách tổ chức này làm rõ việc phân bổ tài nguyên từ cha xuống các nhóm con và tránh tình trạng tiến trình nằm trực tiếp ở cgroup cha cạnh tranh với các cgroup con theo cách khó kiểm soát.

Quy tắc này có ngoại lệ và biến thể đối với root cgroup, threaded subtree và một số controller. Khi thiết kế hệ thống thực tế, cần tuân theo tài liệu kernel về domain cgroup, threaded cgroup và các điều kiện bật controller.

## So sánh nền tảng giữa cgroups v1 và v2

| Tiêu chí | Cgroups v1 | Cgroups v2 |
|---|---|---|
| Cấu trúc hierarchy | Nhiều hierarchy riêng theo controller hoặc nhóm controller | Một unified hierarchy |
| Vị trí tiến trình | Có thể ở các cgroup khác nhau trên từng hierarchy | Một vị trí trong cây thống nhất |
| Bật controller | Gắn controller vào hierarchy qua mount/configuration | Bật controller cho nhánh con qua cgroup.subtree_control |
| Giao diện file | Nhiều tên file và quy ước riêng theo controller | Giao diện thống nhất hơn, ví dụ cpu.max, memory.max, io.max |
| Phân cấp | Hành vi và quy tắc có thể khác nhau giữa controller | Mô hình phân cấp nhất quán hơn |
| Tiến trình ở cgroup cha | Không có quy tắc no-internal-process chung như v2 | Domain cgroup trung gian bật controller cho con phải tuân theo no-internal-process |
| CPU | cpu.cfs_quota_us, cpu.cfs_period_us, cpu.shares | cpu.max, cpu.weight |
| Memory | memory.limit_in_bytes, memory.usage_in_bytes | memory.max, memory.current, memory.high |
| I/O | blkio controller và các file blkio.* | io controller với io.max, io.weight, io.stat |
| Devices | Có devices controller riêng | Không có controller devices riêng dạng v1; có thể dùng cgroup BPF |
| Thống kê và sự kiện | Tên file, cách accounting phụ thuộc controller | Interface sự kiện và thống kê nhất quán hơn ở nhiều controller |
| Tương thích | Gặp trên hệ thống cũ và cấu hình legacy | Phổ biến trên các bản phân phối Linux hiện đại |

V2 không đơn giản chỉ đổi tên file của v1. Nó thay đổi mô hình hierarchy, cách bật controller, quy tắc phân cấp và một số semantics. Công cụ quản lý cần nhận biết phiên bản trước khi ghi cấu hình.

### Tại sao v2 được thiết kế?

Nhiều hierarchy độc lập của v1 làm phức tạp việc quản lý một workload như một đơn vị. Ví dụ, một container có thể nằm ở cgroup A trong hierarchy CPU nhưng ở cgroup B trong hierarchy memory. Khi muốn tạo, di chuyển hoặc xóa workload, phần mềm quản lý phải đồng bộ nhiều cây khác nhau.

V2 thống nhất vị trí của workload và cách controller được phân phối xuống nhánh con. Điều này giúp system manager và container runtime quản lý tài nguyên theo một cấu trúc chung, giảm bất nhất giữa controller và hỗ trợ các semantics nhất quán hơn.

V2 cũng tạo nền tảng cho các interface mới như memory.high, memory.events và io.max. Những interface này hỗ trợ kiểm soát áp lực tài nguyên và quan sát hành vi workload rõ ràng hơn.

### V1 và v2 có thể cùng tồn tại không?

Có. Một số hệ thống dùng chế độ hybrid, trong đó một phần controller vẫn được gắn ở hierarchy v1 còn các controller khác dùng unified hierarchy v2. Các hệ thống hiện đại thường ưu tiên unified v2, nhưng cấu hình thực tế phụ thuộc kernel, bản phân phối, tham số boot và phần mềm quản lý.

Không nên kết luận phiên bản cgroups chỉ dựa trên việc thấy một thư mục tên cpu hoặc memory. Hãy kiểm tra filesystem type, mount information và các file controller.

## Nhận diện phiên bản cgroups trên Linux

### Kiểm tra filesystem type

Lệnh sau cho biết filesystem đang được mount tại /sys/fs/cgroup:

    stat -fc %T /sys/fs/cgroup

Kết quả thường gặp:

- cgroup2fs: hierarchy unified cgroups v2 được mount tại đường dẫn đó.
- tmpfs: có thể là mount gốc của bố cục cgroups v1 hoặc hybrid; cần kiểm tra các mount con.

Có thể dùng thêm:

    findmnt -t cgroup,cgroup2
    mount | grep cgroup

Nếu thấy nhiều mount với filesystem type cgroup và các controller như cpu, memory, blkio, đó thường là bố cục v1. Nếu thấy một mount cgroup2 tại /sys/fs/cgroup, đó là unified hierarchy v2.

### Kiểm tra controller và vị trí tiến trình

Trên v2:

    cat /sys/fs/cgroup/cgroup.controllers
    cat /sys/fs/cgroup/cgroup.subtree_control
    cat /proc/self/cgroup

Trên v1:

    cat /proc/cgroups
    cat /proc/self/cgroup
    findmnt -t cgroup

Một tiến trình trong cgroups v2 thường có dòng /proc/self/cgroup dạng:

    0::/user.slice/user-1000.slice/session-2.scope

Tiền tố 0:: biểu thị unified hierarchy. Với v1, tiến trình thường có nhiều dòng, mỗi dòng tương ứng một hierarchy hoặc nhóm controller.

Các lệnh đọc này chỉ quan sát trạng thái. Để thay đổi giới hạn, cần quyền ghi vào cgroup tương ứng và phải hiểu controller đang được quản lý bởi systemd, runtime hay một công cụ khác.

## Ví dụ interface cgroups v2

Ví dụ dưới đây minh họa các file thường gặp trong một cgroup con đã được controller bật từ cha:

    /sys/fs/cgroup/lab/
    ├── cgroup.procs
    ├── cgroup.controllers
    ├── cgroup.subtree_control
    ├── cpu.max
    ├── cpu.weight
    ├── memory.current
    ├── memory.high
    ├── memory.max
    ├── memory.events
    ├── pids.current
    └── pids.max

Không phải mọi file đều xuất hiện ở mọi node. File controller chỉ có khi controller được hỗ trợ và đã được bật đúng cách trong hierarchy. Một số file chỉ xuất hiện ở cgroup cha để điều khiển subtree, số khác dùng để cấu hình hoặc đọc số liệu tại cgroup hiện tại.

### CPU quota

Giả sử cgroup được phép dùng tối đa 0,5 CPU:

    # Trong cgroup lab đã được delegate và có quyền ghi
    echo "50000 100000" > cpu.max

Đọc lại:

    cat cpu.max

Giá trị đầu là quota, giá trị thứ hai là period, đều tính bằng microsecond. Nếu muốn bỏ quota cứng:

    echo "max 100000" > cpu.max

Đây chỉ là ví dụ về interface. Trên máy thật, không ghi vào cgroup hệ thống tùy tiện; hãy tạo hoặc yêu cầu một subtree riêng được delegate.

### Memory limit

Đặt ngưỡng memory.max là 512 MiB:

    echo $((512 * 1024 * 1024)) > memory.max

Đọc mức sử dụng và sự kiện:

    cat memory.current
    cat memory.events

Đặt memory.high ở mức thấp hơn memory.max có thể giúp hệ thống tạo áp lực reclaim trước khi chạm giới hạn cứng:

    echo $((384 * 1024 * 1024)) > memory.high

Nếu workload vượt memory.max và kernel không thể thu hồi đủ bộ nhớ, OOM handling có thể xảy ra. Tác động cụ thể phụ thuộc memory.oom.group, cấu hình cgroup và các điều kiện hệ thống.

### PIDs limit

Giới hạn nhóm ở tối đa 100 process/task:

    echo 100 > pids.max

Quan sát số lượng hiện tại:

    cat pids.current

Khi nhóm đạt giới hạn, việc tạo thêm process có thể thất bại. PIDs controller hữu ích để giảm nguy cơ một workload tạo quá nhiều process và làm ảnh hưởng các workload khác.

## Cgroups trong container engine và Kubernetes

### Container engine

Docker Engine, Podman và các runtime khác dùng cgroups để áp dụng giới hạn tài nguyên của container. Ví dụ với Docker:

    docker run -d \
      --name web \
      --cpus=0.5 \
      --memory=512m \
      --pids-limit=100 \
      nginx:alpine

Các tùy chọn này biểu diễn chính sách ở mức container. Docker Engine và runtime chuyển chúng thành cấu hình cgroup phù hợp với phiên bản cgroups và controller mà host hỗ trợ.

Với Podman, các tùy chọn tương tự có thể được khai báo khi chạy container:

    podman run -d \
      --name web \
      --cpus=0.5 \
      --memory=512m \
      --pids-limit=100 \
      docker.io/library/nginx:alpine

Lệnh engine trừu tượng hóa nhiều file cgroup. Đường dẫn cgroup thực tế phụ thuộc cgroup manager, systemd, chế độ rootful/rootless và phiên bản engine. Khi cần chẩn đoán, hãy dùng lệnh inspect/info của engine và đối chiếu với /proc/self/cgroup hoặc cgroup filesystem.

### Systemd

Trên nhiều bản phân phối Linux, systemd quản lý cgroups bằng cách tổ chức service, scope và slice. Ví dụ, một service có thể được đặt giới hạn CPU hoặc memory trong unit file. Systemd chuyển cấu hình đó thành các file cgroup phù hợp.

Một số khái niệm:

- **Slice:** nhóm các service hoặc scope theo cấu trúc phân cấp, ví dụ system.slice, user.slice, machine.slice.
- **Service:** đơn vị quản lý một dịch vụ nền.
- **Scope:** nhóm tiến trình được systemd theo dõi nhưng thường được tạo từ bên ngoài systemd, ví dụ một phiên đăng nhập hoặc container.
- **Delegate:** cho phép một dịch vụ quản lý một subtree cgroup được giao, thường cần thiết để container runtime tạo cgroup con của riêng nó.

Trên hệ thống dùng systemd, không nên tự ý ghi file vào các cgroup đang được systemd quản lý. Hãy cấu hình qua unit properties hoặc cơ chế delegation phù hợp để tránh xung đột với system manager.

### Kubernetes

Kubernetes dùng cgroups để áp dụng giới hạn tài nguyên cho pod và container. Kubelet cùng container runtime phối hợp tạo cgroup theo cấu hình node và workload.

Ví dụ:

- CPU request thể hiện lượng CPU mà scheduler dùng để đặt pod; trên node, request cũng có thể ảnh hưởng trọng số chia CPU.
- CPU limit thường được thực thi bằng quota/throttling theo cấu hình cgroup.
- Memory request chủ yếu phục vụ quyết định scheduling; memory limit được áp dụng bằng memory controller.
- PIDs limit hoặc cấu hình tương tự có thể giới hạn số process tùy cấu hình node và runtime.

Không nên đồng nhất Kubernetes resource request với hard limit của kernel. Request và limit có vai trò khác nhau trong scheduler và runtime. Cgroup là cơ chế kernel thực thi hoặc accounting các giới hạn, còn Kubernetes API mô tả mong muốn tài nguyên ở mức workload.

## Cgroup namespaces khác với cgroups

Cgroup namespace và cgroup controller là hai khái niệm liên quan nhưng không đồng nghĩa.

- **Cgroups** tổ chức tiến trình và áp dụng chính sách tài nguyên.
- **Cgroup namespace** cô lập góc nhìn của tiến trình về đường dẫn cgroup mà nó thuộc về.

Cgroup namespace giúp tiến trình bên trong container nhìn thấy một root path riêng cho hierarchy cgroup, thay vì nhất thiết nhìn thấy toàn bộ đường dẫn cgroup của host. Nó không tự tạo giới hạn CPU hay memory. Giới hạn vẫn do controller và cấu hình cgroup thực thi.

Tương tự, PID namespace cô lập góc nhìn process ID nhưng không giới hạn số lượng process. Muốn giới hạn số process, cần PIDs controller. Network namespace cô lập network stack nhưng không tự giới hạn băng thông; muốn quản lý tài nguyên mạng cần các cơ chế khác như traffic control hoặc BPF tùy mục tiêu.

## Chuyển từ v1 sang v2

Việc chuyển đổi từ v1 sang v2 cần chuẩn bị vì interface và semantics không giống nhau. Một số hệ thống hỗ trợ bật v2 qua cấu hình kernel hoặc cấu hình của bản phân phối; một số hệ thống tự chọn unified hierarchy mặc định.

Trước khi chuyển đổi:

1. Kiểm kê kernel, bản phân phối và các controller đang dùng.
2. Xác định container engine, systemd, kubelet và runtime có hỗ trợ cgroups v2 hay không.
3. Kiểm tra ứng dụng hoặc script có đọc trực tiếp file v1 như memory.limit_in_bytes hay cpu.cfs_quota_us không.
4. Xác định các chính sách cần chuyển đổi: CPU quota/weight, memory limit/high, I/O và PIDs.
5. Thử nghiệm trên VM hoặc node riêng, quan sát hiệu năng và log.
6. Có kế hoạch rollback nếu runtime hoặc workload không tương thích.

Không nên đổi hierarchy trên node Kubernetes đang phục vụ workload chỉ bằng một thay đổi boot parameter mà không có kế hoạch bảo trì. Runtime, kubelet và system manager cần thống nhất chế độ cgroups; cấu hình không đồng bộ có thể khiến container không khởi chạy hoặc giới hạn tài nguyên không được áp dụng như mong muốn.

### Ánh xạ interface thường gặp

| Mục đích | Cgroups v1 | Cgroups v2 |
|---|---|---|
| CPU quota | cpu.cfs_quota_us và cpu.cfs_period_us | cpu.max |
| CPU share/weight | cpu.shares | cpu.weight |
| Memory usage | memory.usage_in_bytes | memory.current |
| Memory hard limit | memory.limit_in_bytes | memory.max |
| Memory pressure threshold | Không có interface tương đương trực tiếp với memory.high | memory.high |
| I/O throttling | blkio.throttle.* | io.max |
| I/O weight | blkio.weight | io.weight |
| Process count | pids.current, pids.max | pids.current, pids.max |
| Controller availability | /proc/cgroups và mount hierarchy | cgroup.controllers |
| Enable controller for children | Phụ thuộc hierarchy và mount | cgroup.subtree_control |

Bảng là ánh xạ khái niệm thường gặp, không phải bảng chuyển đổi giá trị một-một. Cần kiểm tra tài liệu kernel và runtime đang sử dụng trước khi chuyển script hoặc chính sách.

## Các lỗi thường gặp khi làm việc với controller

### Không tìm thấy file controller

Nguyên nhân có thể là controller không được kernel bật, chưa được mount, chưa được bật cho subtree hoặc hệ thống đang dùng phiên bản cgroups khác với dự kiến.

Hãy kiểm tra filesystem type, mount và file cgroup.controllers. Trong v2, controller phải có sẵn ở cha và được bật đúng chiều để xuất hiện trong subtree.

### Không ghi được giá trị

Có thể tiến trình không có quyền ghi, cgroup được systemd quản lý, controller chưa được bật hoặc giá trị không hợp lệ. Đọc file cgroup.procs, cgroup.controllers, cgroup.subtree_control và thông tin quyền trước khi thay đổi.

### Bật controller thất bại vì tiến trình nằm ở cgroup cha

Đây có thể là vi phạm no-internal-process trong v2. Nếu cgroup trung gian muốn bật domain controller cho con, cần di chuyển tiến trình sang cgroup lá thích hợp trước khi bật controller, theo quy tắc và quyền của hierarchy.

### Giới hạn CPU không giống số CPU được cấp phát

CPU quota giới hạn tổng thời gian CPU trong một chu kỳ; cpu.weight chỉ điều chỉnh tỷ trọng khi cạnh tranh. Cpuset giới hạn CPU mà task có thể chạy trên đó. Ba cơ chế này có mục đích khác nhau, vì vậy cần xác định đang quan sát quota, weight hay CPU affinity.

### Container bị OOM dù host vẫn còn bộ nhớ

Memory controller có thể áp dụng giới hạn riêng cho cgroup. Một container có thể chạm memory.max và bị xử lý OOM trong phạm vi cgroup dù máy chủ tổng thể vẫn còn bộ nhớ khả dụng. Hãy xem memory.events, log kernel và cấu hình memory của container.

### Script v1 chạy lỗi trên máy v2

Các file như memory.limit_in_bytes hoặc cpu.cfs_quota_us không tồn tại theo cùng tên trong v2. Script cần phát hiện phiên bản cgroups và dùng interface tương ứng, thay vì giả định một đường dẫn cố định.

## Ghi nhớ

Cgroup là nhóm tiến trình trong một cây phân cấp; controller là chức năng kernel theo dõi hoặc điều khiển tài nguyên và hành vi của nhóm đó. CPU, memory, io, pids và cpuset là các controller quan trọng khi vận hành container. Giới hạn tại cgroup cha có thể chi phối các cgroup con, còn quota và weight biểu diễn hai kiểu chính sách khác nhau.

Cgroups v1 dùng nhiều hierarchy có thể tách theo controller, khiến một tiến trình có vị trí khác nhau trên nhiều cây. Cgroups v2 thống nhất các controller trong một unified hierarchy, bật controller cho nhánh con qua cgroup.subtree_control và áp dụng các quy tắc phân cấp rõ ràng hơn như no-internal-process đối với domain controller. Khi chẩn đoán hoặc chuyển đổi hệ thống, hãy nhận diện phiên bản trước, kiểm tra controller đang có và dùng đúng interface thay vì giả định v1 và v2 chỉ khác tên file.
