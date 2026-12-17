# Từ PID đến cgroup v2 của dịch vụ systemd và các giới hạn tài nguyên được kế thừa

Một worker đang chậm có thể có CPUQuota rất rộng ở unit của nó nhưng vẫn bị giới hạn bởi slice cha. Một cgroup có `memory.max=max` cũng chưa có nghĩa toàn bộ đường đi lên gốc đều không giới hạn. Ngược lại, giới hạn file descriptor của tiến trình không nằm trong một tệp cgroup tên “nofile”.

Bài thuộc chương Tiến trình của module OPERATING_SYSTEM_LINUX. Bạn sẽ lần từ một PID thật đến unit systemd, cây cgroup v2 và những giới hạn có thể đang chi phối nó, đồng thời phân biệt giới hạn theo cây với giới hạn RLIMIT được tiến trình kế thừa.

## 1. Mục tiêu và môi trường

Sau bài này, bạn cần:

- Nhận diện đúng lần đời của PID trước khi gắn nó với một dịch vụ.
- Đọc `/proc/PID/cgroup` và thuộc tính ControlGroup của unit.
- Dùng systemd-cgls để xem thành viên của unit và các cgroup con.
- Đọc giới hạn ở cgroup của dịch vụ và những tầng cha liên quan.
- Phân biệt CPUWeight với CPUQuota, MemoryHigh với MemoryMax và TasksMax với LimitNPROC.
- Phân biệt RLIMIT theo tiến trình với ngân sách cgroup dùng chung cho một cây.
- Kết nối cấu hình, trạng thái thực thi và bộ đếm sự kiện mà không gây OOM hoặc cạn task để thử.

Baseline thực hành là **máy ảo Ubuntu có systemd làm system manager và cgroup v2**, được quan sát từ môi trường host của máy ảo. Không mặc định mọi container hoặc bản cài Linux có cùng mount/namespace.

Phần lab tạo một transient service riêng chỉ chạy Bash và hai sleep, cùng một slice riêng. Các giới hạn nằm trong phạm vi lab; không thay thuộc tính system.slice, user.slice hoặc một dịch vụ thật. Những lệnh trong bài là hướng dẫn, không phải báo cáo đã thực thi trên máy của bạn.

## 2. Bốn đối tượng cần giữ riêng

| Đối tượng | Nhận diện | Câu hỏi nó trả lời |
| --- | --- | --- |
| Tiến trình | PID, user, lstart | Chương trình nào đang tồn tại trong lần đời này? |
| Unit systemd | Tên .service/.scope/.slice | Manager tổ chức và quản lý công việc dưới đơn vị nào? |
| Cgroup | Đường trong hierarchy | Những task nào cùng bị quản lý tài nguyên ở nhánh nào? |
| Resource limit của tiến trình | /proc/PID/limits | Soft/hard limit của chính PID hiện tại là gì? |

UID, PPID, PGID, unit và cgroup không đồng nghĩa. Hai tiến trình cùng user có thể thuộc hai dịch vụ với giới hạn khác nhau. Một dịch vụ có thể có nhiều PID; một cgroup cha có thể bao gồm nhiều unit con.

Cây cha–con của tiến trình và cây cgroup cũng khác nhau. Cây tiến trình trả lời quan hệ tạo/nhận nuôi; cây cgroup trả lời tổ chức và phạm vi tài nguyên. Không dùng pstree thay thế hoàn toàn cgroup tree.

### 2.1. Hai nghĩa “kế thừa” trong bài

```text
Cgroup:
  slice cha đặt một trần dùng chung
          |
  service con vẫn chịu trần cha, dù giá trị cục bộ rộng hơn

RLIMIT:
  manager/launcher đặt soft:hard cho tiến trình
          |
  fork/exec truyền các giá trị sang tiến trình con
```

Ở trường hợp cgroup, giá trị trong file của con không bắt buộc bị viết lại thành giá trị của cha; ràng buộc cha vẫn được thực thi theo hierarchy. Ở trường hợp RLIMIT, giá trị là trạng thái của tiến trình được truyền qua vòng đời khởi tạo.

Đây là phân biệt quan trọng nhất để tránh sửa nhầm lớp.

## 3. Xác nhận đúng môi trường cgroup v2

Trên máy lab:

```bash
ps -p 1 -o pid,comm,args
findmnt -t cgroup2
stat -f -c '%T' /sys/fs/cgroup
cat /proc/self/cgroup
```

Trên baseline, /sys/fs/cgroup là cgroup2fs và bản ghi v2 trong proc có dạng:

```text
0::/duong/cgroup
```

Số 0 cùng trường controller rỗng là dạng bản ghi unified v2. Hệ thống dùng v1/hybrid có thể có thêm hoặc khác cấu trúc; bài không hướng dẫn chuyển chế độ cgroup hay sửa tham số boot. [Tài liệu kernel cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html)

### 3.1. Namespace quyết định đường bạn nhìn thấy

Bên trong cgroup namespace, đường /proc/PID/cgroup có thể được trình bày tương đối với gốc namespace. Một đường `/` trong container chưa chứng minh tiến trình ở gốc cgroup của host.

Không ghép mù quáng mọi đường nhận được vào /sys/fs/cgroup của một môi trường khác. Khi proc, mount và systemd manager không cùng góc nhìn, cần xác định mapping namespace/mount trước.

Lab tránh vấn đề đó bằng cách chạy và quan sát từ host máy ảo có một mount cgroup v2 chuẩn. Với công việc thật, ghi rõ đang ở host, container hay user manager.

## 4. Từ PID đến unit và ControlGroup

### 4.1. Bắt đầu bằng danh tính và thời điểm bắt đầu

Với PID đã được xác nhận:

```bash
ps -p "$demo_pid" -o pid,ppid,user,lstart,stat,comm,args
cat /proc/"$demo_pid"/cgroup
```

Biến demo_pid là PID thật bạn đang điều tra, không phải số ví dụ. Nếu PID đã kết thúc, không tiếp tục đọc hoặc thay cấu hình bằng một số đã được tái sử dụng.

Một PID chỉ là một thành viên có thể thay đổi qua restart. Giữ cả tên unit và thông tin lần chạy để nối số đo qua thời gian.

### 4.2. Hỏi systemd về PID

Trong góc nhìn system manager:

```bash
systemctl status "$demo_pid" --no-pager
```

Systemctl có thể hiển thị unit chứa PID. Sau khi biết tên unit thật:

```bash
systemctl show ten-unit.service -p Id -p ActiveState -p SubState -p MainPID -p ControlGroup -p Slice -p InvocationID
```

Tên unit là chỗ giữ chỗ, cần thay bằng kết quả đã xác định. MainPID là tiến trình chính mà manager theo dõi, không phải danh sách mọi worker. MainPID 0 hoặc unit đã inactive không phải bằng chứng có một daemon PID 0 đang chạy.

InvocationID giúp gắn dữ liệu với một lần chạy unit khi thuộc tính có sẵn. Các thuộc tính và khả năng hiển thị có thể khác phiên bản; đối chiếu manual cục bộ. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

### 4.3. System manager và user manager là hai phạm vi

Một PID thuộc ứng dụng do user manager quản lý có thể được system manager gắn với user@UID.service hoặc phạm vi lớn hơn. Để hỏi đúng user unit, cần truy vấn `systemctl --user` trong ngữ cảnh của user manager tương ứng.

Không dùng sudo rồi mặc định `systemctl --user` sẽ kết nối tới manager của người dùng cần xem; nó có thể đổi chủ thể và môi trường kết nối. Ghi rõ manager đang được hỏi thay vì coi một kết quả unit khác tên là lỗi.

### 4.4. So ControlGroup với membership của PID

Ví dụ giả lập:

```text
Unit: example-worker.service
ControlGroup=/system.slice/example-worker.service

/proc/PID/cgroup:
0::/system.slice/example-worker.service
```

Đây là trường hợp đơn giản cùng đường. Với unit được delegation hoặc có cgroup con, PID có thể nằm ở một đường con hợp lệ dưới ControlGroup của unit. Khác chuỗi hoàn toàn và nằm trong subtree đúng là hai tình huống khác nhau.

Không suy ra unit bằng cách cắt tùy tiện một phần tên đường; systemd có escaping và nhiều loại unit. Hỏi manager, rồi dùng membership kernel để đối chiếu.

## 5. Nhìn tất cả thành viên, không chỉ MainPID

```bash
systemd-cgls --unit ten-unit.service --no-pager
```

Công cụ hiển thị đệ quy thành viên và các nhóm con của unit. Với user unit, dùng chế độ tương ứng và đúng ngữ cảnh manager. [systemd-cgls](https://www.freedesktop.org/software/systemd/man/latest/systemd-cgls.html)

Ở mức kernel:

```bash
cat /sys/fs/cgroup/duong-da-xac-nhan/cgroup.procs
```

Đường trên là chỗ giữ chỗ. Với cgroup domain thông thường trong lab, cgroup.procs liệt kê các PID **trực tiếp** ở cgroup đó, không tự cộng toàn bộ cây con.

Một slice có cgroup.procs rỗng vẫn có thể có dịch vụ con với nhiều tiến trình và mức sử dụng tài nguyên lớn. Xem systemd-cgls hoặc các chỉ số theo subtree, không gọi cgroup cha “không dùng gì” chỉ từ file membership trực tiếp.

Pids controller lại tính task/thread theo phạm vi của nó. Số dòng cgroup.procs vì vậy không bắt buộc bằng pids.current hoặc TasksCurrent.

### 5.1. Thành viên mới được sinh ra ở đâu?

Một tiến trình con mới thường sinh trong cgroup mà parent đang thuộc tại thời điểm fork. Chuyển một PID sang cgroup khác không tự chuyển mọi hậu duệ đã tồn tại của PID đó.

Lab không tự ghi PID vào cgroup.procs. Trong cây do systemd quản lý, thay đổi tổ chức trực tiếp có thể làm lệch trạng thái mà manager đang quản lý. Nếu có delegation, vẫn phải làm trong ranh giới được giao và tuân theo quy tắc hierarchy.

Linux còn hỗ trợ threaded cgroups trong một số phạm vi nâng cao. Bài dùng domain cgroup thông thường để giữ rõ phép so sánh; không áp mọi giả định về membership trực tiếp cho mọi threaded subtree.

## 6. Đọc giới hạn ở unit và các file controller

Có ba nhóm dữ kiện:

1. **Cấu hình dự định:** thuộc tính mà manager giữ cho unit.
2. **Giá trị kernel hiện tại:** interface files của đúng cgroup.
3. **Sử dụng/sự kiện:** counters hoặc current values theo thời gian.

Cả ba bổ sung cho nhau. Một cấu hình có mặt không chứng minh workload đã chạm trần; một counter bằng 0 không chứng minh không có giới hạn.

### 6.1. Bảng ánh xạ thường dùng trên cgroup v2

| Thuộc tính systemd | Interface kernel | Cách đọc chính |
| --- | --- | --- |
| CPUWeight | cpu.weight | Trọng số tương đối giữa các nhóm cạnh tranh phù hợp |
| CPUQuota, CPUQuotaPeriodSec | cpu.max | Ngân sách CPU trên một chu kỳ |
| MemoryHigh | memory.high | Ngưỡng gây reclaim/throttling, không giống hard max |
| MemoryMax | memory.max | Trần bộ nhớ được kiểm soát theo cgroup |
| TasksMax | pids.max | Trần task của cgroup/subtree |
| MemoryCurrent | memory.current | Bộ nhớ đang được tính cho nhóm |
| TasksCurrent | pids.current | Task đang được tính cho nhóm |

Khi dùng systemctl show, tên thuộc tính báo cáo có thể khác tên option cấu hình. Với quota, thường xem CPUQuotaPerSecUSec và CPUQuotaPeriodUSec thay vì mong có một trường in nguyên chuỗi CPUQuota=50%.

Systemd tự bật controller cần thiết khi cấu hình tài nguyên phù hợp và có khả năng sử dụng. Một unit có thể chịu tác động của controller/cha dù không có dòng cấu hình riêng ở chính unit đó. [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)

### 6.2. CPUQuota không phải phần trăm toàn bộ máy

Ví dụ:

```text
cpu.max:
50000 100000
```

Hai giá trị là quota và period theo microsecond: tối đa 50.000 microsecond CPU trong mỗi chu kỳ 100.000 microsecond, tương đương một nửa năng lực của **một CPU** theo ngân sách đó.

CPUQuota=100% tương ứng năng lực tối đa khoảng một CPU, không phải mặc định toàn bộ CPU của máy nhiều lõi. Giá trị lớn hơn 100% có thể cấp ngân sách cho nhiều CPU. CPUQuota không ghim tác vụ vào một CPU cụ thể; affinity/cpuset là cơ chế khác.

Tệp có dạng `max 100000` biểu thị không có quota cục bộ ở tầng đó, không xóa quota của ancestor.

### 6.3. CPUWeight là tỷ lệ, không phải một trần

Hai nhóm sibling có weight 100 và 200 có thể được phân chia tương đối theo trọng số khi cùng cạnh tranh và các điều kiện phù hợp. Không có cạnh tranh, nhóm vẫn có thể dùng CPU còn rảnh; weight 100 không nghĩa tối đa 100% hoặc một CPU.

Trọng số được xét theo tầng. Một service weight cao trong một slice có ít phần tài nguyên không tự vượt khỏi phần mà slice được phân phối. Không so trực tiếp mọi weight ở mọi độ sâu như chúng là sibling.

### 6.4. MemoryMax, MemoryHigh và bộ nhớ đang dùng

MemoryMax ánh xạ memory.max; nếu không thể duy trì dưới trần, có thể xảy ra OOM trong phạm vi liên quan. MemoryHigh là ngưỡng gây áp lực reclaim/throttling, không phải cùng cơ chế với hard max.

MemoryCurrent/memory.current là bộ nhớ được tính cho cgroup, có thể gồm nhiều loại như anonymous, file cache và phần kernel accounting. Nó không đơn giản là cộng RSS của các PID đang nhìn thấy.

Swap có điều khiển riêng như memory.swap.max/MemorySwapMax. Đừng đọc một memory.max rồi tự coi đó là cấu hình đầy đủ cho cả RAM và swap.

### 6.5. TasksMax đếm task, không chỉ số process trong ps

Pids controller tính các task theo cách bao gồm thread. Một ứng dụng chỉ có vài PID tiến trình nhưng hàng trăm thread vẫn có thể chạm TasksMax.

Chạm pids limit thường ngăn tạo task mới; không có nghĩa mọi task đang sống bị giết để đưa số xuống bằng trần. Cũng cần phân biệt lỗi tạo task do RLIMIT_NPROC, bộ nhớ hoặc giới hạn khác.

## 7. Tầng cha vẫn ràng buộc dù giá trị con rộng hơn

Xét dữ kiện giả lập:

```text
lab.slice
  memory.max = 134217728        (128 MiB)
  cpu.max    = 50000 100000     (50% của một CPU)
  pids.max   = 32
      |
      +-- worker.service
            memory.max = 268435456   (256 MiB)
            cpu.max    = 100000 100000
            pids.max   = 64
```

Service không được tự dùng 256 MiB, một CPU và 64 task bất chấp cha. Trần cha áp dụng cho subtree; nếu có sibling, chúng cùng chia phần giới hạn đó.

Cách diễn giải cần đủ hai ý:

- Giới hạn ở cha là một ràng buộc bổ sung, không nhất thiết được chép đè lên file con.
- Giá trị “128 MiB ở cha” là trần dùng chung, không phải cam kết dành riêng đủ 128 MiB cho một service.

Với CPU, cần đọc quota/period và quan hệ nhóm, không lấy riêng số quota ở hai file có period khác nhau để so. Với memory/pids, giới hạn hiệu lực còn chịu các tầng cao hơn và mức dùng của sibling.

Systemd một số phiên bản cung cấp EffectiveMemoryMax, EffectiveTasksMax hoặc thuộc tính tương tự để hỗ trợ; nếu không có, vẫn phải lần lên các slice/ancestor và đọc interface thực tế. Không dựa vào một property tùy phiên bản để bỏ qua hierarchy.

### 7.1. Cách lần lên cây

Từ ControlGroup đã xác nhận, xác định từng parent theo thành phần đường dẫn. Ở mỗi tầng liên quan, hỏi:

- Có trần cục bộ không?
- Có subtree khác cùng chia trần không?
- Bộ đếm hiện tại/sự kiện ở tầng đó đang nói gì?
- Đang ở cùng mount/namespace với dữ kiện PID không?

Trên cây do systemd quản lý, đọc thuộc tính slice và kernel files; không chỉ mở file unit của service rồi gọi đó là toàn bộ giới hạn.

### 7.2. Controller có sẵn khác controller đã bật cho con

Các interface quan trọng:

```text
cgroup.controllers
cgroup.subtree_control
```

Cgroup.controllers mô tả controller sẵn có cho ngữ cảnh đó. Cgroup.subtree_control mô tả các controller được bật để kiểm soát phân phối tới con.

Không coi một tên có trong controllers là bằng chứng mọi giới hạn đã được thiết lập. Nếu file controller vắng, xem khả năng hỗ trợ, việc bật từ cha, delegation và phạm vi namespace; không tự ghi dấu + vào cây hệ thống do manager quản lý.

## 8. RLIMIT được kế thừa là lớp khác với cgroup hierarchy

Ví dụ cấu hình khi systemd khởi chạy service:

```ini
[Service]
LimitNOFILE=64:128
```

Nó đặt soft/hard nofile cho tiến trình được thực thi. Các con thường kế thừa qua fork/exec. Đọc bằng:

```bash
cat /proc/"$demo_pid"/limits
prlimit --pid "$demo_pid" --nofile
```

Không có một `nofile.max` tương đương trong bảng controller cgroup v2 ở bài này. Một slice không truyền LimitNOFILE cho con theo cùng cách nó áp MemoryMax cho subtree. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

### 8.1. Bảng so sánh hai lớp

| Câu hỏi | RLIMIT của tiến trình | Cgroup resource control |
| --- | --- | --- |
| Nơi quan sát chính | /proc/PID/limits, prlimit | Interface trong cgroup và ancestor |
| Cách truyền cơ bản | Fork/exec kế thừa giá trị | Thành viên ở nhánh chịu quy tắc hierarchy |
| Phạm vi thường gặp | Một tiến trình, với ngoại lệ tính theo UID ở một số resource | Cgroup/subtree và các nhóm dùng chung trần cha |
| Worker mới | Nhận limits từ ngữ cảnh khởi tạo | Sinh trong cgroup của parent tại thời điểm tạo |
| Thay cha | Không tự sửa mọi PID đã sống | Thay controller cha có thể tác động workload đang ở subtree |
| Khởi động lại service | PID mới nhận limits khởi tạo | Workload mới vào nhánh được manager tổ chức |

Các resource limit của một process được chia sẻ giữa các thread của nó; không nhầm với tính theo-thread của nice trên Linux.

### 8.2. TasksMax khác LimitNPROC

TasksMax gắn với pids controller của cgroup. LimitNPROC/RLIMIT_NPROC lại liên quan tổng task của real UID theo ngữ nghĩa Linux và có ngoại lệ về đặc quyền/root.

Hai service cùng UID có thể ảnh hưởng một giới hạn theo UID, trong khi mỗi service có cgroup/pids.max riêng. Ngược lại, một slice cha có thể gom nhiều service khác UID vào cùng ngân sách task.

Khi fork/thread creation lỗi, phải kiểm tra cả lớp liên quan, không gán mọi EAGAIN cho TasksMax.

### 8.3. Reload cấu hình không đồng nghĩa mọi PID nhận RLIMIT mới

Daemon-reload làm manager đọc lại unit files. Nó không tự viết soft/hard mới vào mọi process đang tồn tại.

Một số resource control cgroup được thay động qua systemctl set-property khi được hỗ trợ. RLIMIT đặt lúc khởi chạy cần được kiểm chứng trên lần chạy mới hoặc một thao tác riêng có chủ đích trên PID. Không coi hai loại thay đổi có cùng vòng đời và cách hoàn tác.

## 9. Bộ đếm sử dụng và sự kiện: đọc cùng ngữ cảnh

Các file hữu ích trên cgroup đã xác nhận:

| File | Dữ kiện thường cần |
| --- | --- |
| cpu.stat | CPU usage tích lũy và các bộ đếm quota/throttling nếu có |
| memory.current | Bộ nhớ đang được tính cho nhóm |
| memory.events | Sự kiện liên quan high/max/OOM theo phạm vi được tài liệu quy định |
| pids.current | Task hiện tại trong phạm vi nhóm |
| pids.events | Sự kiện chạm giới hạn pids |
| cgroup.events | Chẳng hạn populated cho nhóm hoặc subtree |

Đọc bộ đếm tích lũy ở hai thời điểm rồi xét chênh lệch. Một con số oom_kill khác 0 có thể phản ánh sự kiện trước thời điểm bạn đang quan sát; cần nối với log, lần chạy và workload.

Nếu chỉ xem cpu.stat ở service mà không thấy throttling, chưa loại trừ quota ở slice cha. Bộ đếm ở cha cũng có thể gộp tác động nhiều con, nên không tự quy mọi sự kiện của cha cho một worker duy nhất.

Trong lab, workload chỉ ngủ. Counters có thể gần 0 và không chạm trần; đó là kết quả hợp lý. Mục tiêu là xác định ràng buộc, không cố tạo OOM hoặc cạn task để “chứng minh giới hạn”.

## 10. Lab: service tạm, slice cha và RLIMIT kế thừa

### 10.1. Dữ kiện và phạm vi

Lab tạo đúng hai tên riêng:

| Đối tượng | Tên/thiết lập |
| --- | --- |
| Slice | `labcgv2.slice` |
| Service tạm | `labcgv2-demo.service` |
| Tài khoản chạy workload | UID/GID của người quản trị thường đang thao tác |
| Workload | Bash chờ hai sleep, không có vòng lặp tạo tải |
| Thời hạn service | RuntimeMaxSec 300 giây |
| Giới hạn cục bộ service | CPUQuota 100%, MemoryMax 256M, TasksMax 64 |
| RLIMIT của service | LimitNOFILE 64:128 |
| Giới hạn đặt ở slice cha | CPUQuota 50%, MemoryMax 128M, TasksMax 32 |
| Chu kỳ quota | 100ms cho cả service và slice |

Các số là dữ kiện học tập. Không dùng chúng như cấu hình production chung cho mọi ứng dụng.

Vì service tự dừng sau tối đa khoảng năm phút, đọc phần giải thích rồi thực hiện các bước quan sát tương đối liền nhau. Nếu unit đã kết thúc và cgroup đã được thu gom, ghi nhận vòng đời ấy; không dùng PID cũ hoặc chuyển sang unit khác để tiếp tục.

### 10.2. Preflight trên máy ảo

Chạy từ terminal Bash của tài khoản thường có quyền sudo quản trị lab:

```bash
id
ps -p 1 -o pid,comm
findmnt -t cgroup2
stat -f -c '%T' /sys/fs/cgroup

command -v systemd-run
command -v systemd-cgls
command -v prlimit

systemctl list-units --all --no-pager 'labcgv2*'
systemctl list-unit-files --no-pager 'labcgv2*'
systemctl cat labcgv2-demo.service labcgv2.slice
```

Chỉ tiếp tục khi:

- Đây là máy ảo lab, system manager là systemd và mount v2 đúng baseline.
- UID hiện tại khác 0 và bạn có quyền tạo transient unit qua sudo.
- Chưa có workload/unit/config riêng dùng các tên lab từ trước.
- Các công cụ và controller cần thiết được hỗ trợ.

Không có tệp unit có thể được báo “No files found” trong bước cat; điều đó khác với phát hiện unit/config đã có. Slice có thể là loại unit được manager tạo mặc định theo tên; cần phân biệt cấu trúc mặc định ấy với cấu hình/workload tồn tại trước lab.

Nếu tên đã được sử dụng, dừng. Không stop, revert hoặc ghi đè một unit chưa xác định quyền sở hữu chỉ để làm bài.

### 10.3. Tạo service riêng trong slice riêng

Lưu UID/GID hiện tại:

```bash
demo_uid=$(id -u)
demo_gid=$(id -g)
```

Tạo transient service:

```bash
sudo systemd-run --unit=labcgv2-demo.service --slice=labcgv2.slice --collect \
  --uid="$demo_uid" --gid="$demo_gid" \
  --property=Type=exec --property=RuntimeMaxSec=300s \
  --property=CPUAccounting=yes --property=MemoryAccounting=yes --property=TasksAccounting=yes \
  --property=CPUQuota=100% --property=CPUQuotaPeriodSec=100ms \
  --property=MemoryMax=256M --property=TasksMax=64 \
  --property=LimitNOFILE=64:128 \
  /bin/bash -c 'sleep 600 & sleep 601 & wait'
```

System manager khởi chạy công việc dưới UID/GID đã chỉ định; không cần đặt mật khẩu root hay tạo một user mới. Service tạm được manager quản lý, không phải chỉ là một job nền có PPID terminal. [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html)

Xác nhận lệnh tạo thành công trước khi tiếp tục:

```bash
systemctl status labcgv2-demo.service --no-pager
systemctl show labcgv2-demo.service -p MainPID -p ControlGroup -p Slice -p MemoryCurrent -p TasksCurrent
```

Mong đợi service đang chạy, ControlGroup dưới labcgv2.slice, bộ nhớ nhỏ vì chỉ có Bash/sleep. Nếu startup lỗi hoặc bộ nhớ hiện tại không nằm an toàn dưới 128 MiB, không đặt trần cha theo bước tiếp; đọc nguyên nhân và thu dọn đúng unit lab.

Cấu hình này không bật restart vô hạn. RuntimeMaxSec giúp tránh để workload lab tồn tại lâu nếu bạn quên kết thúc.

### 10.4. Đặt giới hạn runtime ở slice cha

Chỉ khi slice là của lab vừa tạo và workload hiện nhỏ hơn các ngưỡng đã nêu:

```bash
sudo systemctl set-property --runtime labcgv2.slice CPUQuota=50% CPUQuotaPeriodSec=100ms MemoryMax=128M TasksMax=32
```

Đây là thay đổi runtime cho chính slice lab. Không sửa slice chung của máy. Những controller này có thể được áp dụng cho workload đang ở subtree; do đó, không đem các con số nhỏ này thử trên một slice có công việc thật.

Đọc lại manager:

```bash
systemctl show labcgv2.slice -p ControlGroup -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec -p MemoryMax -p TasksMax
systemctl show labcgv2-demo.service -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec -p MemoryMax -p TasksMax -p LimitNOFILE -p LimitNOFILESoft
```

Mong đợi các giá trị cục bộ của service vẫn phản ánh 100%, 256M, 64; không bắt buộc bị manager viết lại thành cặp số của cha.

### 10.5. Lấy PID và cgroup từ chính unit

```bash
demo_unit='labcgv2-demo.service'
demo_pid=$(systemctl show "$demo_unit" -p MainPID --value)
demo_cg=$(systemctl show "$demo_unit" -p ControlGroup --value)

printf 'unit=%s pid=%s cgroup=%s\n' "$demo_unit" "$demo_pid" "$demo_cg"
```

Chỉ tiếp tục khi PID là số dương của workload còn chạy và đường cgroup đúng dưới slice lab. Nếu MainPID bằng 0, ControlGroup rỗng hoặc unit đã dừng, không ghép tiếp đường đọc theo giá trị cũ.

Đối chiếu hai nguồn:

```bash
ps -p "$demo_pid" -o pid,ppid,user,lstart,stat,comm,args
cat /proc/"$demo_pid"/cgroup
systemctl status "$demo_pid" --no-pager
systemd-cgls --unit "$demo_unit" --no-pager
```

Trong lab không delegation này, membership dự kiến trùng đường ControlGroup của service. Cây cgroup có Bash và hai sleep khi chúng đã khởi tạo; một ảnh quá sớm có thể cần đọc lại để thấy đầy đủ.

Không cần PPID của Bash service bằng PID terminal đã gọi systemd-run. Công việc được system manager khởi chạy và quản lý, đây chính là điểm khác với chỉ gõ một lệnh nền bằng dấu &.

### 10.6. Đọc interface kernel của service và slice

Sau khi đã xác nhận đường đúng trong cùng namespace/mount:

```bash
demo_cgdir="/sys/fs/cgroup$demo_cg"
demo_slicedir='/sys/fs/cgroup/labcgv2.slice'
```

Trên baseline, demo_cg phải chỉ đúng cgroup của labcgv2-demo.service. Nếu đường không phù hợp, dừng; không lấy một đường có thành phần ../ từ namespace khác rồi ghép mù vào mount host.

Đọc hai tầng:

```bash
for demo_dir in "$demo_cgdir" "$demo_slicedir"; do
    printf 'cgroup=%s\n' "$demo_dir"

    printf 'cpu.max='
    cat "$demo_dir/cpu.max"

    printf 'memory.max='
    cat "$demo_dir/memory.max"

    printf 'pids.max='
    cat "$demo_dir/pids.max"
done
```

Với hệ thống chấp nhận đúng thiết lập, kỳ vọng khái quát:

| Tầng | cpu.max | memory.max | pids.max |
| --- | --- | ---: | ---: |
| Service | `100000 100000` | 268435456 | 64 |
| Slice cha | `50000 100000` | 134217728 | 32 |

Giá trị byte tương ứng 256/128 MiB. Nếu khác, giữ kết quả thực tế và kiểm tra lời báo của manager, khả năng controller và phiên bản; không sửa file kernel trực tiếp để “làm giống bảng”.

Điều được chứng minh là **service có giá trị cục bộ rộng hơn nhưng vẫn ở trong trần cha**. Nó không được riêng 128 MiB hoặc 32 task nếu cha còn chia cho workload khác. Còn phải xét những tầng cao hơn nếu môi trường có ràng buộc bổ sung.

### 10.7. Slice không có PID trực tiếp vẫn có task bên dưới

```bash
printf 'direct_slice_members:\n'
cat "$demo_slicedir/cgroup.procs"

printf 'slice_pids_current='
cat "$demo_slicedir/pids.current"

printf 'slice_events:\n'
cat "$demo_slicedir/cgroup.events"

systemd-cgls "$demo_slicedir" --no-pager
```

Mong đợi slice có thể không có PID trực tiếp, nhưng subtree có service đang sống và pids.current/populated phản ánh điều đó. Không coi file membership rỗng là bằng chứng slice không có tác dụng.

Ở service không có cgroup con của lab, cgroup.procs thường cho các PID Bash/sleep trực tiếp. Đây không phải quy tắc để đếm thread của mọi ứng dụng.

### 10.8. Kiểm tra RLIMIT ở parent và một worker con

Đọc giới hạn của MainPID:

```bash
prlimit --pid "$demo_pid" --nofile
grep 'Max open files' /proc/"$demo_pid"/limits
ps --ppid "$demo_pid" -o pid,ppid,user,lstart,comm,args
```

Mong đợi soft 64, hard 128 do LimitNOFILE được đặt khi service khởi chạy.

Chọn một child thực sự đã xác nhận là sleep. Có thể lấy một PID con trực tiếp rồi **đọc lại danh tính trước**:

```bash
demo_child_pid=$(ps --ppid "$demo_pid" -o pid= | awk 'NR==1 {print $1}')
printf 'child_pid=%s\n' "$demo_child_pid"
ps -p "$demo_child_pid" -o pid,ppid,user,lstart,comm,args
```

Nếu giá trị trống hoặc child không còn là sleep của lab, không dùng số ấy tiếp. Nếu đúng:

```bash
cat /proc/"$demo_child_pid"/cgroup
grep 'Max open files' /proc/"$demo_child_pid"/limits
```

Mong đợi child ở cùng cgroup service và có nofile 64/128. Hai bằng chứng có ý nghĩa khác nhau:

- Membership nối child với cgroup/subtree đang bị giới hạn tài nguyên.
- Bản ghi nofile chứng minh soft/hard được truyền qua khởi tạo tiến trình.

Nofile không trở thành 32 hoặc 64 vì pids.max của slice/service. Những con số trùng hoặc gần nhau không tạo ra quan hệ giữa hai loại tài nguyên.

### 10.9. Đọc counters mà không gây cạn tài nguyên

```bash
cat "$demo_cgdir/cpu.stat"
cat "$demo_cgdir/memory.current"
cat "$demo_cgdir/memory.events"
cat "$demo_cgdir/pids.current"
cat "$demo_cgdir/pids.events"
```

Đọc tương ứng ở cha nếu đang điều tra giới hạn cha:

```bash
cat "$demo_slicedir/cpu.stat"
cat "$demo_slicedir/memory.events"
cat "$demo_slicedir/pids.events"
```

Lab chủ yếu ngủ nên không yêu cầu nr_throttled, oom_kill hoặc sự kiện max phải tăng. Giới hạn vẫn có thể được cấu hình đúng dù workload chưa chạm nó.

Không bổ sung vòng lặp fork hoặc cấp phát vượt trần để cố tăng counter. Bài học cần mapping và giải thích hierarchy; thử khả năng chịu tải là một công việc riêng có thiết kế và phạm vi phù hợp.

### 10.10. Thu dọn đúng service và slice của lab

Đối chiếu lại tên, trạng thái và cấu hình:

```bash
systemctl status labcgv2-demo.service labcgv2.slice --no-pager
systemctl cat labcgv2.slice
```

Chỉ thực hiện với hai tên đã xác nhận không có workload/config từ trước bài:

```bash
sudo systemctl stop labcgv2-demo.service
sudo systemctl revert labcgv2.slice
sudo systemctl stop labcgv2.slice
```

Stop service để manager kết thúc các thành viên của nó. Revert xóa cấu hình sửa riêng của slice; lệnh này có phạm vi rộng đối với drop-in của unit được chỉ định, vì vậy **chỉ dùng ở đây do slice mới hoàn toàn của lab**. Không áp dụng cách dọn này cho system.slice hoặc một slice đã có cấu hình người khác. [systemctl revert](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

Transient service có collect có thể đã được thu gom sau khi dừng hoặc hết thời hạn. Nếu báo unit không còn loaded, kiểm tra vòng đời và không thay tên unit khác vào để “chạy thành công”.

Kiểm tra lại:

```bash
systemctl list-units --all --no-pager 'labcgv2*'
systemctl cat labcgv2.slice
```

Mục tiêu là không còn workload lab đang chạy và không còn thiết lập CPU/memory/pids runtime riêng do bài đặt. Slice cấu trúc mặc định có thể vẫn được manager nhận diện trong một thời điểm; điều đó khác với còn dữ liệu chạy.

Không rm đệ quy trong /sys/fs/cgroup. Đây là filesystem điều khiển của kernel, không phải một cây thư mục tệp thông thường cần dọn bằng cách xóa mạnh.

## 11. Bốn trường hợp kế thừa cần giải thích được

### 11.1. Con có max, cha có trần

Service có memory.max=max nhưng slice cha có 1 GiB. Service vẫn chịu trần cha dùng chung. “Max ở lá” chỉ nói không có trần riêng tại lá.

Nếu một sibling đã dùng phần đáng kể, service không có cam kết luôn còn nguyên 1 GiB cho mình. Cần xem current values, ràng buộc cao hơn và sự cạnh tranh trong subtree.

### 11.2. Cha bị đổi quota, con giữ nguyên file cục bộ

Một quản trị viên thay quota của slice từ 100% xuống 50%, file cpu.max của service vẫn thể hiện quota riêng 200%.

Đây không tự là lỗi đồng bộ. Con vẫn chịu ngân sách cha; quota riêng rộng không vô hiệu hóa cha. Thay đổi controller cha có thể áp dụng lên công việc hiện tại mà không cần manager chép cùng số vào từng file con.

### 11.3. PID đổi RLIMIT không làm cgroup đổi theo

Một tiến trình tự hạ soft nofile từ 128 xuống 64. ControlGroup và memory.max không đổi.

Đó là hai lớp riêng. Con mới của tiến trình có thể kế thừa nofile mới; các worker đã có không tự bị cập nhật chỉ vì parent đổi. Giới hạn memory/pids của cgroup tiếp tục áp dụng theo membership.

### 11.4. Chuyển parent không tự chuyển mọi con cũ

Nếu một PID được chuyển nhóm bởi cơ chế được phép, những hậu duệ đã tồn tại không tự di chuyển chỉ vì quan hệ PPID. Workload mới sinh theo cgroup tại thời điểm tạo.

Vì thế, khi thấy cây tiến trình và cgroup tree khác nhau, phải kiểm tra membership thật. Không “sửa” bằng cách tự chuyển PID trong cây systemd khi chưa xác định cơ chế quản lý và phạm vi delegation.

## 12. Quy trình chẩn đoán từ PID đến giới hạn hiệu lực

Một chuỗi điều tra có thể giữ thứ tự:

1. **Định danh PID:** user, lstart, lệnh và triệu chứng tại thời điểm cụ thể.
2. **Định danh manager/unit:** system hay user manager, tên unit, MainPID, InvocationID khi có.
3. **Đọc membership:** /proc/PID/cgroup và ControlGroup của unit/subtree.
4. **Đọc tập thành viên:** cgls, worker và thread; không chỉ MainPID.
5. **Đọc controller ở lá:** giá trị cục bộ và current/events.
6. **Lần lên ancestor:** slice, các trần chung, sibling và khả năng controller.
7. **Đọc RLIMIT thật:** nếu lỗi liên quan FD, task theo UID hoặc resource per-process.
8. **Nối với số đo/log:** counters theo thời gian, journal của đúng unit và lần chạy.
9. **Chọn thay đổi đúng lớp:** controller, khởi chạy/RLIMIT, ứng dụng hoặc tài nguyên khác.

Với unit đã xác nhận, có thể đọc log theo cửa sổ thời gian:

```bash
journalctl -u "$demo_unit" --since '-10 min' --no-pager
```

Nếu không có quyền đọc, ghi phần thiếu hoặc dùng quyền quản trị đúng phạm vi; không lấy một log trống làm bằng chứng chắc chắn chưa có sự kiện.

### 12.1. Những dấu hiệu thường bị đọc sai

| Quan sát | Chưa được kết luận ngay |
| --- | --- |
| Service MemoryMax=infinity | Mọi ancestor đều không có trần |
| cgroup.procs của slice rỗng | Slice không có workload hoặc không ảnh hưởng tài nguyên |
| MainPID không dùng CPU | Mọi worker của unit đều không dùng CPU |
| cpu.stat của lá không tăng throttling | Không có quota ở cha |
| pids.current nhỏ nhưng fork lỗi | Không có RLIMIT_NPROC hoặc giới hạn task ở lớp khác |
| User cùng tên với phiên terminal | Daemon có cùng RLIMIT với terminal |
| memory.current khác tổng RSS | Công cụ bị sai; hai đại lượng có cách accounting khác |
| Controller file vắng | Mọi tổ tiên đều không áp kiểm soát tài nguyên |
| CPUQuota=100% | Được dùng 100% của mọi CPU trên máy |
| Giá trị ở con lớn hơn cha | Con sẽ vượt trần cha hoặc file con phải bị chép lại |
| Daemon-reload thành công | Mọi PID đang sống đã có RLIMIT khởi tạo mới |

## 13. Mẫu báo cáo ngắn nhưng đủ bằng chứng

```text
Máy và ngữ cảnh quan sát: host/container, namespace/mount
Thời điểm:
PID, user, lstart:
Manager và unit:
MainPID/InvocationID nếu có:
Membership từ proc:
ControlGroup của unit:
Các PID/worker liên quan:
Cgroup lá: cpu.max, memory.max/high, pids.max, current/events cần thiết
Ancestor: từng trần liên quan và sibling dùng chung
RLIMIT liên quan của PID:
Khoảng đo và thay đổi counters:
Triệu chứng/lỗi cùng thời điểm:
Kết luận được dữ kiện hỗ trợ:
Điều chưa biết và lớp thay đổi dự định:
```

Không cần dump toàn bộ /proc hoặc mọi unit của máy. Chọn dữ kiện theo giả thuyết, giữ đơn vị và thời điểm. Đối số lệnh/log có thể chứa thông tin nhạy cảm; loại phần không cần thiết trước khi chia sẻ.

Một kết luận có ích có thể là: “Worker thuộc unit A, lá không có memory max riêng nhưng slice B có trần chung; chưa có bằng chứng OOM trong cửa sổ này.” Nó chính xác hơn việc gọi hệ thống “không giới hạn” hoặc khẳng định một counter cũ là nguyên nhân sự cố hiện tại.

## 14. Bài tập tự kiểm tra

Các câu độc lập, không yêu cầu gây áp lực tài nguyên trên máy thật. Hãy tự giải trước gợi ý.

### Bài 1 — Max ở lá

Service có memory.max=max. Slice cha có memory.max 1 GiB và một service sibling cũng ở dưới slice ấy.

Service đầu có được coi là không giới hạn bộ nhớ không? Có được hứa nó luôn có riêng 1 GiB không?

### Bài 2 — Quota theo một CPU

Service có cpu.max `200000 100000`, slice cha có `50000 100000`. Bỏ qua giới hạn cao hơn, nhưng cha có thể có sibling.

Ngân sách CPU của service có thể vượt trần cha không? CPUQuota=50% của cha có nghĩa một nửa toàn bộ máy tám CPU không?

### Bài 3 — Membership trực tiếp và subtree

Slice có cgroup.procs rỗng, cgroup.events populated=1, pids.current=8. Cgls cho thấy các service con còn task.

Có mâu thuẫn không? File nào/công cụ nào giúp giải thích tám task nằm ở đâu?

### Bài 4 — Limits khác cgroup

Parent service có RLIMIT_NOFILE 64/128; hai sleep con cũng có 64/128. Slice có pids.max=32 và memory.max=128 MiB.

Nofile của mỗi con có bị biến thành 32 do pids.max không? Hai cặp 64/128 được truyền theo cơ chế nào?

### Bài 5 — MainPID và worker

MainPID của một dịch vụ ở trạng thái chờ. Worker con nằm trong một cgroup con thuộc cùng unit và dùng CPU cao.

Vì sao chỉ xem /proc/MainPID/limits hoặc CPU của MainPID chưa mô tả đầy đủ dịch vụ? Cần thêm những quan sát nào?

### Bài 6 — Controller file không có

Một service không có file cpu.max ở vị trí bạn đang đọc, nhưng một ancestor được xác nhận có quota hữu hạn.

Có thể kết luận service không bị giới hạn CPU không? Nêu những điều cần kiểm tra trước khi sửa controller.

### Bài 7 — Counter cũ

Memory.events có oom_kill khác 0, nhưng chưa biết nó tăng khi nào và PID hiện tại thuộc một lần chạy mới.

Có đủ bằng chứng nói OOM vừa gây lỗi hiện tại không? Cần nối dữ liệu ra sao?

### Bài 8 — Chỉ reload cấu hình

Bạn sửa LimitNOFILE trong cấu hình unit rồi daemon-reload. PID cũ vẫn có soft/hard cũ.

Điều này có thể hợp lệ không? Nó khác việc thay CPUQuota runtime ở slice như thế nào?

## 15. Gợi ý đối chiếu

**Bài 1.** Không. Max chỉ là không có trần riêng tại lá; giới hạn cha áp dụng cho subtree. Một GiB là trần dùng chung chứ không phải phần đặt riêng cho service đầu, và còn có thể có giới hạn cao hơn.

**Bài 2.** Service không vượt ràng buộc ngân sách cha theo hierarchy. Trong các chu kỳ đã nêu, cha có ngân sách tương đương nửa một CPU cho cả subtree; không phải 50% tổng năng lực của tám CPU. Cách dùng trong từng thời điểm ngắn và sự chia sẻ sibling vẫn cần xét.

**Bài 3.** Không mâu thuẫn. File procs của slice không tự liệt kê mọi hậu duệ; populated và pids.current phản ánh phạm vi rộng hơn theo định nghĩa. Dùng systemd-cgls hoặc xem các cgroup con, không chỉ đếm dòng ở cha.

**Bài 4.** Không. Pids là số task, không phải FD. LimitNOFILE được manager đặt cho process service và được kế thừa qua khởi tạo con; nó tách khỏi cặp memory/pids của cgroup.

**Bài 5.** MainPID chỉ là một thành viên. Cần cgroup tree/subtree, PID/TID worker, số đo tài nguyên theo đúng khoảng và RLIMIT của worker nếu liên quan. CPU/RLIMIT của parent không tự là phép tổng hợp toàn unit.

**Bài 6.** Chưa thể. Xác nhận đúng mount/namespace/path, khả năng controller và việc bật từ cha/delegation, rồi đọc ancestor. Không tự ghi bật controller trong cây manager quản lý để chữa một kết luận chưa đủ dữ kiện.

**Bài 7.** Chưa đủ. Lấy các mẫu cùng cửa sổ, xem delta, log unit/kernel liên quan và danh tính lần chạy/cgroup. Một số tích lũy không có thời điểm chưa xác định nguyên nhân hiện tại.

**Bài 8.** Có thể hợp lệ: reload không tự sửa RLIMIT của PID đang sống. CPUQuota runtime là controller có thể tác động workload hiện tại theo cgroup khi được hỗ trợ; hai thay đổi có cơ chế và vòng đời khác nhau.

## 16. Tiêu chí hoàn thành

Bạn đạt mục tiêu khi ghi lại được:

- Một PID/lstart thật, unit tương ứng và ControlGroup đã đối chiếu với /proc.
- MainPID cùng worker trong cây cgroup, không chỉ cây PPID.
- Giới hạn cục bộ của service và ít nhất một tầng cha, kèm cách đọc đơn vị.
- Một giải thích đúng cho việc con rộng hơn nhưng vẫn chịu trần cha.
- RLIMIT_NOFILE ở parent/child được phân biệt với MemoryMax/TasksMax của nhóm.
- Current/events được diễn giải trong đúng phạm vi, không tạo sự cố tài nguyên để chứng minh.
- Nếu làm lab, service đã dừng/được thu gom và thiết lập runtime riêng của slice lab đã được gỡ.

Tra cứu theo máy bằng `man systemctl`, `man systemd-cgls`, `man systemd.resource-control`, `man systemd.exec` và tài liệu kernel cgroup v2. Khi điều tra một giới hạn, lần từ đúng lần đời PID tới đúng nhánh rồi lên các tầng cha, đồng thời kiểm tra riêng trạng thái limits của tiến trình.
