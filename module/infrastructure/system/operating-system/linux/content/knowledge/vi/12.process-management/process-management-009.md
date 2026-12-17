# Giới thiệu cgroups và giới hạn tài nguyên qua systemd

Một dịch vụ có thể tạo nhiều tiến trình và luồng. Nếu chỉ quan sát hoặc điều chỉnh từng PID, bạn dễ bỏ sót các tiến trình con mới sinh. cgroups giúp Linux tổ chức tác vụ thành nhóm và áp dụng chính sách tài nguyên theo một cây phân cấp. systemd dùng cơ chế đó để quản lý tài nguyên cho unit.

Bài học thuộc phần **Tiến trình**, sử dụng Ubuntu và lấy cgroup v2 làm hướng thực hành chính. Trước khi chạy, bạn sẽ kiểm tra hệ thống thực tế thay vì giả định mọi bản Ubuntu, container hoặc user manager đều có cùng controller và quyền áp dụng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa cgroup, controller, service, scope và slice.
- Phân biệt giới hạn CPU cứng theo thời gian với trọng số chia sẻ CPU.
- Đọc đúng MemoryHigh, MemoryMax và TasksMax.
- Kiểm tra cấu hình unit cùng dữ liệu cgroup thực tế.
- Tạo một transient unit thử, quan sát và dọn đúng phạm vi.
- Phân biệt thay đổi runtime với cấu hình lưu lâu dài.
- Nhận biết khi một giới hạn ở cha hoặc quyền delegation làm kết quả khác dự kiến.

## 1. cgroups quản lý tài nguyên theo nhóm

### 1.1. Vì sao không chỉ dựa vào PID?

Giả sử một dịch vụ có một tiến trình chính và ba worker. Worker có thể kết thúc rồi được tạo lại với PID khác. Yêu cầu “toàn dịch vụ không dùng quá một ngân sách CPU” không nên được diễn đạt bằng việc liên tục tìm từng PID để sửa.

cgroup gắn chính sách với một nhóm tác vụ. Các tiến trình mới thông thường nhận cgroup của cha khi được tạo, trừ khi có cơ chế được phép chuyển chúng sang nhóm khác.

Một đơn vị công việc có thể gồm nhiều PID nhưng vẫn được đo và giới hạn chung. Giới hạn ở nhóm không có nghĩa mỗi PID được nhận riêng toàn bộ con số đó.

### 1.2. Cây phân cấp quan trọng hơn một con số độc lập

Ví dụ giản lược:

~~~text
Cgroup gốc
├── system.slice
│   ├── web.service
│   └── batch.service
└── user.slice
    └── cây unit của người dùng
        └── tác vụ thử của bài
~~~

Đây là sơ đồ khái niệm; tên và các tầng thực tế có thể khác.

Một giới hạn ở nhánh cha có thể ràng buộc cả những nhóm con. Nhóm con không tự vượt được giới hạn cha bằng cách đặt một con số lớn hơn ở chính nó. Mô hình phân cấp được mô tả trong [tài liệu cgroup v2 của kernel](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Ví dụ, hai nhóm con cùng đặt MemoryMax=512M không biến một nhánh cha bị giới hạn 512M thành ngân sách 1G. Cần xét cả giới hạn cha và mức tiêu thụ của các nhánh cùng chia sẻ.

### 1.3. Controller là phần điều khiển một loại tài nguyên

| Controller/nhóm chức năng | Điều thường quản lý |
|---|---|
| cpu | Chia sẻ CPU và ngân sách thời gian CPU |
| memory | Theo dõi và giới hạn bộ nhớ theo cơ chế cgroup |
| pids | Giới hạn số task được tạo |
| io | Điều khiển/đo I/O khối trong điều kiện hỗ trợ |
| cpuset | Xác định tập CPU hoặc nút bộ nhớ được phép sử dụng |

Có controller ở hệ thống không có nghĩa mọi user unit được phép dùng nó. Controller còn phụ thuộc việc bật trong cây, delegation và những chính sách của môi trường.

cgroups không tự tạo đầy đủ một container hoặc mọi lớp cách ly. Trong bài, chúng được dùng để tổ chức và kiểm soát tài nguyên của tác vụ.

## 2. systemd biểu diễn nhóm công việc bằng unit

### 2.1. Service, scope và slice

| Loại unit | Vai trò khái quát |
|---|---|
| .service | Chương trình được service manager khởi tạo và quản lý theo cấu hình |
| .scope | Nhóm tiến trình do cơ chế bên ngoài khởi tạo rồi được systemd quản lý trong scope |
| .slice | Nhánh tổ chức các unit để áp dụng chính sách theo cây |

systemd.resource-control mô tả các thuộc tính tài nguyên dùng cho những loại unit liên quan. Xem [tài liệu systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

Một giới hạn có thể nằm ngay trên service hoặc trên slice cha. Khi điều tra ngân sách thực tế, không chỉ xem mỗi service ở cuối cây.

### 2.2. System manager và user manager khác nhau

| Cách gọi | Phạm vi quản lý |
|---|---|
| systemctl ... | System manager, thường quản lý dịch vụ hệ thống |
| systemctl --user ... | User manager của người dùng hiện tại |
| systemd-run ... | Tạo tác vụ transient theo manager được chọn |
| systemd-run --user ... | Tạo tác vụ transient trong user manager |

Cùng một chuỗi tên unit trong hai manager không được mặc định là cùng đối tượng. Trong lab, dùng nhất quán --user.

Không dùng sudo systemctl --user như một cách thay thế tự động: nó có thể chọn ngữ cảnh người dùng/bus khác với điều bạn cần.

### 2.3. Transient không có nghĩa không cần dọn

Transient unit được tạo qua manager cho một công việc mà không cần viết một unit lâu dài trước. Nó vẫn có trạng thái, log, cgroup và vòng đời cần quản lý.

systemd-run mặc định tạo transient service. Khi dùng --scope, cách khởi tạo và kế thừa môi trường khác. Xem [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

Bài sử dụng transient service để cấu hình rõ giới hạn và kiểm tra bằng systemctl. Không cần chuyển một dịch vụ đang hoạt động của máy vào phạm vi thử.

## 3. Kiểm tra cgroup v2 và khả năng áp dụng

### 3.1. Kiểm tra mount và phiên bản

~~~bash
systemctl --version
stat -fc '%T' /sys/fs/cgroup
findmnt -t cgroup,cgroup2
cat /proc/self/cgroup
~~~

Trên cấu hình v2 thống nhất, bạn thường thấy cgroup2fs cho mount chính và một dòng dạng 0::... trong /proc/self/cgroup.

Nếu đầu ra cho thấy mô hình v1, hỗn hợp hoặc môi trường bị giới hạn, không áp dụng nguyên các đường dẫn tệp v2 của bài. Ghi lại môi trường và dùng tài liệu đúng phiên bản.

Không chuyển chế độ cgroup hoặc remount chỉ để làm lab. Đó là thay đổi hệ thống ngoài phạm vi bài giới thiệu.

### 3.2. Controller có sẵn và controller được cấp xuống

Trong một góc nhìn v2 phù hợp:

~~~bash
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control
~~~

Hai tệp không có cùng ý nghĩa: một tệp cho biết các controller khả dụng ở tầng đó, tệp kia phản ánh controller được bật cho các nhóm con.

Cần xét đúng tầng cha của tác vụ, không chỉ gốc mount. Một user manager có thể không được cấp tất cả controller mà host hỗ trợ.

Bài không ghi trực tiếp vào các tệp này. Để systemd quản lý cây mà nó sở hữu giúp tránh xung đột với service manager.

### 3.3. Kiểm tra user manager

~~~bash
systemctl --user show --property=Version
systemctl --user list-units --type=service --no-pager
~~~

Lệnh đầu lấy thông tin phiên bản từ manager đang kết nối. Việc gọi được user manager chưa xác nhận mọi controller đều được cấp cho các unit của nó.

Nếu không có user bus hoặc user manager, ghi rõ giới hạn. Điều đó không tự chứng minh kernel không hỗ trợ cgroups.

Nếu tài khoản không được áp dụng cpu, memory hoặc pids cho user unit, phần lab đầy đủ có thể không thực hiện được. Có thể hoàn thành phần đọc và tình huống thay vì tự mở delegation, đổi slice hoặc chuyển sang quyền root trên máy đang dùng.

## 4. CPUQuota và CPUWeight trả lời hai câu hỏi khác nhau

### 4.1. CPUQuota là ngân sách thời gian CPU

CPUQuota=20% nghĩa là ngân sách tối đa tương đương 20% thời gian của **một CPU**, cho toàn unit theo cơ chế quota. Nó không phải 20% tổng sức mạnh của mọi CPU trên máy.

Các ví dụ:

| Giá trị | Ngân sách tương đương |
|---|---|
| 20% | 0,2 CPU |
| 50% | 0,5 CPU |
| 100% | 1 CPU |
| 200% | 2 CPU |

Đây là tổng cho các tác vụ của unit, không phải mỗi worker được nhận riêng con số đó.

Quota được thực hiện theo chu kỳ ngân sách. Trên v2, cpu.max chứa quota và period; CPUQuotaPeriodSec liên quan độ dài chu kỳ. Một mẫu đo rất ngắn có thể thể hiện burst trong chu kỳ, nên không diễn giải mọi số CPU tức thời như một mức phẳng tuyệt đối ở từng mili giây.

CPUQuota không ghim tác vụ vào một lõi cố định. Tập CPU được phép chạy là một khía cạnh khác, liên quan cấu hình cpuset/AllowedCPUs và các giới hạn cha.

### 4.2. Đọc cpu.max bằng tỷ lệ

Ví dụ giả định:

~~~text
20000 100000
~~~

Hai số theo đơn vị micro giây trong giao diện này. Tỷ lệ 20000/100000 = 0,2 tương ứng ngân sách 20% một CPU.

Không mặc định period luôn bằng 100000 trên mọi cấu hình. Đọc giá trị thực tế và dùng tỷ lệ. Giá trị max ở phần quota biểu diễn không đặt hạn mức ở tầng đó; cha vẫn có thể giới hạn.

### 4.3. CPUWeight là trọng số chia sẻ khi cạnh tranh

CPUWeight=200 không có nghĩa 200% CPU và không tự tạo trần hai CPU. Nó thể hiện trọng số tương đối với những nhóm cùng cấp theo cơ chế phân phối CPU.

Ví dụ lý tưởng: hai nhóm cùng cha, đều có đủ việc để chạy, không có ràng buộc khác, trọng số 100 và 200. Khi tranh cùng ngân sách, mục tiêu chia sẻ tương đối là khoảng 1:2.

Nếu nhóm còn lại không cần CPU, một nhóm có thể dùng phần rảnh theo điều kiện hệ thống. Trọng số không tự đặt một giới hạn cứng như quota.

### 4.4. Chọn theo ý định

| Ý định | Thuộc tính cần cân nhắc |
|---|---|
| Toàn dịch vụ không dùng quá một ngân sách CPU | CPUQuota |
| Ưu tiên tương đối giữa các nhóm cùng cạnh tranh | CPUWeight |
| Chỉ chạy trên một tập CPU được chỉ định | Cấu hình tập CPU được phép |
| Theo dõi CPU tổng của unit | CPUAccounting và số đo liên quan |

Cần xét cả cây cha. Một unit có CPUQuota=200% vẫn có thể chỉ nhận ít hơn vì giới hạn slice cha, tập CPU thực tế hoặc cạnh tranh.

## 5. Bộ nhớ: ngưỡng kiểm soát và giới hạn cuối

### 5.1. MemoryHigh không phải một trần cứng

MemoryHigh đặt ngưỡng để cơ chế memory controller tăng reclaim và làm chậm tác vụ khi vượt ngưỡng. Bộ nhớ vẫn có thể cao hơn trong những điều kiện nhất định.

Vì vậy, quan sát MemoryCurrent cao hơn MemoryHigh chưa đủ kết luận cấu hình bị bỏ qua. Cần xem tiến trình có chịu reclaim/throttling và các sự kiện liên quan hay không.

MemoryHigh cũng không có nghĩa cứ vượt là OOM killer phải giết một tiến trình.

### 5.2. MemoryMax đặt giới hạn bộ nhớ của nhóm

MemoryMax là giới hạn cuối theo cơ chế memory controller. Nếu không thể giữ mức sử dụng trong giới hạn bằng các bước xử lý phù hợp, có thể xảy ra OOM trong nhóm và tiến trình bị chấm dứt.

Không diễn đạt là “đến đúng byte đó thì toàn bộ service luôn bị giết ngay”. Kết quả còn liên quan reclaim, kiểu cấp phát, chính sách OOM và cách service manager quản lý các tiến trình còn lại.

Một thiết kế thường dùng ngưỡng MemoryHigh thấp hơn MemoryMax để có vùng kiểm soát trước giới hạn cuối. Con số phải dựa trên đo đạc ứng dụng; các giá trị lab không phải khuyến nghị cho dịch vụ thật.

### 5.3. Kích thước và phạm vi đo

Trong các thuộc tính kích thước systemd dùng ở đây, hậu tố M/G theo cơ số 1024. Ví dụ:

| Cấu hình | Số byte |
|---|---:|
| 128M | 134217728 |
| 256M | 268435456 |

MemoryCurrent là bộ nhớ được tính cho cgroup theo cơ chế controller, không đơn giản là RSS của MainPID. Nó có thể liên quan nhiều tiến trình, cache và các loại bộ nhớ được tính khác.

Một lần đọc top của tiến trình chính không thay thế thống kê toàn unit.

### 5.4. Swap cần được xét riêng

MemoryMax không tự có nghĩa swap bị vô hiệu hóa. MemorySwapMax là một giới hạn riêng trong môi trường hỗ trợ.

Không áp dụng một mẫu tắt swap cho mọi ứng dụng chỉ vì vừa đặt giới hạn bộ nhớ. Trước hết cần biết host có swap không, controller hỗ trợ gì và ứng dụng phản ứng thế nào khi bị reclaim hoặc thiếu bộ nhớ.

Bài chỉ đọc cấu hình và bộ đếm bộ nhớ. Không cố vượt MemoryMax để tạo OOM.

## 6. TasksMax và các giới hạn khác

### 6.1. Task không chỉ là số chương trình nhìn thấy

TasksMax giới hạn số task được tạo trong unit theo pids controller. Trên Linux, các luồng cũng được tính.

Ví dụ, một ứng dụng có vài PID nhưng nhiều luồng có thể chạm giới hạn trước khi danh sách tiến trình đạt con số TasksMax.

Khi chạm giới hạn tạo mới, việc fork hoặc tạo luồng có thể thất bại. Điều đó khác với cơ chế quota CPU làm chậm tác vụ đang có, và không có nghĩa mọi tiến trình cũ bị giết.

Không đặt TasksMax quá nhỏ dựa trên việc chỉ thấy một MainPID. Cần đo cả luồng, worker và hành vi khởi tạo.

### 6.2. I/O khối có phạm vi riêng

IOWeight và các thuộc tính giới hạn I/O liên quan controller io, thiết bị và cơ chế hỗ trợ. Chúng không tự giới hạn mọi lưu lượng mạng của ứng dụng.

Trước khi đặt giới hạn I/O theo thiết bị, cần xác nhận đúng thiết bị hoặc tầng lưu trữ, khả năng controller và cách ứng dụng truy cập dữ liệu. Bài không dùng một tên như /dev/sda để áp nguyên trên mọi máy.

### 6.3. Không đồng nhất cgroups với nice hoặc ulimit

| Cơ chế | Điểm cần phân biệt |
|---|---|
| nice | Tác động ưu tiên lập lịch trong ngữ cảnh của nó; không tự tạo trần CPU cho cả cây dịch vụ |
| ulimit/giới hạn tiến trình | Có các phạm vi và loại giới hạn riêng, không phải một ngân sách cgroup chung |
| Thuộc tính cgroup của unit | Áp dụng theo nhóm và cây controller liên quan |

Một giới hạn ở unit còn có thể cùng tồn tại với giới hạn tiến trình, giới hạn ở slice cha hoặc chính sách container. Khi tác vụ bị chặn, cần xác định lớp thực sự có hiệu lực.

## 7. Đọc cấu hình, dữ liệu sống và sự kiện

### 7.1. Không chỉ nhìn một dòng cấu hình

Với một unit thử đã được tạo trong user manager:

~~~bash
systemctl --user show "$demo_unit" \
  -p ControlGroup -p MainPID -p ActiveState -p SubState \
  -p CPUAccounting -p CPUUsageNSec \
  -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec \
  -p MemoryAccounting -p MemoryCurrent -p MemoryHigh -p MemoryMax \
  -p TasksAccounting -p TasksCurrent -p TasksMax
~~~

demo_unit phải là tên unit thật ở đúng manager. Tên thuộc tính hoặc mức dữ liệu có thể khác theo phiên bản; kiểm tra công cụ đang dùng khi một trường không có.

CPUUsageNSec là thời gian CPU tích lũy theo cơ chế accounting, không phải số giây đồng hồ treo tường. Ví dụ 3000000000 ns tương ứng 3 giây CPU.

CPUQuotaPerSecUSec biểu diễn ngân sách CPU theo giây ở lớp thuộc tính của systemd; không nhầm nó với period trong cpu.max.

### 7.2. Đọc tệp v2 ở đúng cgroup của unit

Lấy đường dẫn manager báo:

~~~bash
cg_path=$(systemctl --user show "$demo_unit" -p ControlGroup --value)
printf 'ControlGroup: %s\n' "$cg_path"
~~~

Chỉ đọc theo mẫu dưới khi:

- Đã xác nhận mount v2 ở /sys/fs/cgroup trong cùng góc nhìn.
- cg_path không rỗng, không phải cgroup gốc.
- Đường dẫn tương ứng tồn tại và thuộc unit thử.
- Cgroup vẫn còn trong vòng đời hiện tại.

Khi các điều kiện đúng:

~~~bash
cat "/sys/fs/cgroup$cg_path/cpu.max"
cat "/sys/fs/cgroup$cg_path/cpu.stat"

cat "/sys/fs/cgroup$cg_path/memory.current"
cat "/sys/fs/cgroup$cg_path/memory.high"
cat "/sys/fs/cgroup$cg_path/memory.max"
cat "/sys/fs/cgroup$cg_path/memory.events"

cat "/sys/fs/cgroup$cg_path/pids.current"
cat "/sys/fs/cgroup$cg_path/pids.max"
~~~

Không ghi trực tiếp vào các tệp trong cây systemd đang quản lý. Cấu hình thay đổi trong bài đi qua manager.

Nếu unit đã kết thúc và cgroup được thu hồi, lỗi không còn đường dẫn có thể là thay đổi vòng đời. Nó không tự chứng minh controller chưa từng áp dụng.

### 7.3. Bộ đếm cần được đọc theo thời gian

Các tệp như cpu.stat và memory.events chứa bộ đếm. So sánh hai thời điểm giúp biết sự kiện có tăng trong khoảng quan sát hay không.

Ví dụ:

| Dữ kiện | Cách hiểu phù hợp |
|---|---|
| nr_throttled tăng | Có chu kỳ gặp throttling CPU theo cơ chế quota |
| memory.events: high tăng | Có sự kiện reclaim/throttling do ngưỡng high |
| memory.events: max tăng | Có lần bộ nhớ tiến tới/vượt biên max theo cơ chế sự kiện; chưa tự đồng nghĩa một tiến trình đã bị giết |
| oom_kill tăng | Có thành viên bị OOM killer chấm dứt; cần đối chiếu nguyên nhân và phạm vi |
| TasksCurrent tăng | Số task được tính đang tăng; không phải số lần tạo tích lũy |

memory.events có tính phân cấp theo giao diện; cần xem dữ liệu local khi phân tích sự kiện ở chính tầng đó. Định nghĩa và phạm vi bộ đếm được nêu trong [giao diện cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).

Một oom_kill không tự chứng minh nguyên nhân duy nhất là MemoryMax của chính unit. Đối chiếu nhật ký, giới hạn cha và áp lực toàn host.

### 7.4. Có throttling không tự là lỗi

Nếu tác vụ CPU luôn có việc nhưng được đặt CPUQuota=20%, việc có throttling là kết quả phù hợp với mục tiêu giới hạn.

Câu hỏi vận hành là ngân sách đó có đáp ứng yêu cầu độ trễ và khối lượng công việc không. Một unit chậm hơn sau khi bị quota có thể đang hoạt động đúng cấu hình, trong khi cấu hình chưa phù hợp mục tiêu.

Ngược lại, không có sự kiện chạm bộ nhớ trong một tác vụ nhỏ không chứng minh MemoryMax không có hiệu lực; tác vụ có thể chưa tiến gần giới hạn.

## 8. Runtime và cấu hình lưu lâu dài

### 8.1. set-property cho thay đổi được hỗ trợ lúc chạy

systemctl set-property cho phép đổi các thuộc tính được hỗ trợ, bao gồm nhiều giới hạn tài nguyên. --runtime giữ thay đổi trong phạm vi tạm của boot thay vì lưu cho các lần boot sau. Xem [systemctl, set-property](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Điều cần nhớ:

- Runtime không có nghĩa tự trở về giá trị cũ sau vài giây.
- Khởi động lại cùng unit không phải cách mặc định để hoàn tác một thiết lập runtime còn tồn tại.
- Transient unit có vòng đời ngắn hơn boot và có thể được thu hồi.
- Không có --runtime, nhiều thay đổi có thể được lưu lâu dài; phải hiểu ý định trước khi dùng.

Giảm MemoryMax của một unit đang dùng nhiều bộ nhớ có thể gây reclaim hoặc OOM ngay theo điều kiện thực tế. Lab chỉ đổi quota CPU của chính unit thử.

### 8.2. Cấu hình unit hoặc drop-in

Một đoạn minh họa:

~~~ini
[Service]
CPUAccounting=yes
CPUQuota=50%
MemoryAccounting=yes
MemoryHigh=512M
MemoryMax=768M
TasksAccounting=yes
TasksMax=128
~~~

Đây là mẫu để đọc ý nghĩa, không phải giới hạn mặc định cho mọi ứng dụng.

Trong công việc thật, chọn đúng system/user manager và đúng drop-in của unit đã xác định. Ghi lại cấu hình trước, mục tiêu, kết quả đo và cách hoàn tác.

daemon-reload nạp lại định nghĩa unit, không tự có nghĩa dịch vụ đã được khởi động lại. Việc thay đổi nào áp dụng lúc chạy hoặc cần vòng đời mới phụ thuộc thuộc tính và cách cấu hình.

Không dùng một lệnh revert rộng để hoàn tác duy nhất một thuộc tính nếu unit còn những thay đổi khác cần giữ. Hoàn tác phải nhắm đúng phần đã thay và được kiểm tra lại.

## 9. Lab: transient service với ngân sách nhỏ

### 9.1. Điều kiện và thiết kế thử

Lab cần:

1. Ubuntu dùng cgroup v2 trong góc nhìn hiện tại.
2. User manager hoạt động.
3. Các controller cpu, memory và pids được áp dụng cho unit thử.
4. Quyền tạo transient user service.
5. Không có chính sách môi trường cấm tác vụ CPU ngắn hạn.

Nếu thiếu điều kiện, ghi giới hạn và làm tình huống ở cuối. Không mở thêm delegation hoặc đổi chính sách của máy dùng chung chỉ để hoàn thành lab.

Tác vụ thử dùng vòng lặp Bash tự kết thúc sau khoảng 40 giây đồng hồ, với quota ban đầu 20% một CPU. Không cấp phát bộ nhớ lớn hoặc tạo nhiều tiến trình.

### 9.2. Tạo thư mục và script

~~~bash
if lab_dir=$(mktemp -d /tmp/cgroup-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi thành công và đường dẫn đúng dưới /tmp/cgroup-lab.

~~~bash
unit_tag=$(basename -- "$lab_dir")
demo_unit="$unit_tag.service"

cat > "$lab_dir/cpu-demo.sh" <<'EOF'
#!/usr/bin/env bash
printf 'START pid=%s\n' "$$"
deadline=$((SECONDS + 40))
while (( SECONDS < deadline )); do
    :
done
printf 'DONE\n'
EOF
~~~

Script dùng biến thời gian của Bash để có thời hạn, không yêu cầu stress tool. Nó được gọi bằng /bin/bash nên không cần cấp x cho tệp.

Chọn một tên unit mới từ thư mục ngẫu nhiên. Nếu manager báo tên đã tồn tại, không thay đổi unit đó; kiểm tra và dùng tên mới cho lab.

### 9.3. Khởi tạo unit với thuộc tính rõ ràng

~~~bash
systemd-run --user \
  --unit="$demo_unit" \
  --remain-after-exit \
  --property=Type=exec \
  --property=StandardOutput=journal \
  --property=StandardError=journal \
  --property=WorkingDirectory="$lab_dir" \
  --property=CPUAccounting=yes \
  --property=CPUQuota=20% \
  --property=MemoryAccounting=yes \
  --property=MemoryHigh=128M \
  --property=MemoryMax=256M \
  --property=TasksAccounting=yes \
  --property=TasksMax=32 \
  /bin/bash "$lab_dir/cpu-demo.sh"
~~~

Type=exec giúp xác nhận bước thực thi lệnh đã khởi tạo phù hợp hơn việc chỉ xác nhận fork. --remain-after-exit giữ unit để xem thông tin sau khi chương trình kết thúc, cho tới khi bạn dừng unit.

Lệnh không dùng --wait cùng --remain-after-exit. Hai lựa chọn có mục đích vòng đời khác nhau trong công cụ.

Nếu khởi tạo lỗi, đọc nguyên thông báo và không chạy tiếp như thể giới hạn đã áp dụng. Đặc biệt, lỗi user bus hoặc controller cần được báo đúng phạm vi.

### 9.4. Kiểm tra ngay khi tác vụ còn chạy

~~~bash
systemctl --user status "$demo_unit" --no-pager

systemctl --user show "$demo_unit" \
  -p ActiveState -p SubState -p MainPID -p ControlGroup \
  -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec \
  -p CPUUsageNSec -p MemoryCurrent -p MemoryHigh -p MemoryMax \
  -p TasksCurrent -p TasksMax
~~~

Trong thời gian script còn chạy, dự kiến MainPID là tiến trình Bash của bài. Các giới hạn cấu hình cần tương ứng:

| Thuộc tính | Mục tiêu lab |
|---|---|
| CPUQuota | 20% một CPU cho cả unit |
| MemoryHigh | 128M |
| MemoryMax | 256M |
| TasksMax | 32 |

Nếu script đã kết thúc trước khi xem, chuyển tới phần kết quả. Không coi MainPID=0 sau khi hoàn tất là lỗi khởi tạo mà chưa xem trạng thái và log.

### 9.5. Xác nhận giao diện kernel ở đúng nhóm

~~~bash
cg_path=$(systemctl --user show "$demo_unit" -p ControlGroup --value)

if [ -n "$cg_path" ] && [ "$cg_path" != "/" ] &&
   [ -d "/sys/fs/cgroup$cg_path" ]; then
    cat "/sys/fs/cgroup$cg_path/cpu.max"
    cat "/sys/fs/cgroup$cg_path/cpu.stat"
    cat "/sys/fs/cgroup$cg_path/memory.high"
    cat "/sys/fs/cgroup$cg_path/memory.max"
    cat "/sys/fs/cgroup$cg_path/memory.events"
    cat "/sys/fs/cgroup$cg_path/pids.current"
    cat "/sys/fs/cgroup$cg_path/pids.max"
else
    printf 'Cgroup khong con hoac khong o goc nhin da gia dinh; ghi lai trang thai.\n'
fi
~~~

Dự kiến khi các controller thực sự áp dụng:

- Tỷ lệ quota/period trong cpu.max bằng 0,2.
- memory.high là 134217728.
- memory.max là 268435456.
- pids.max là 32.

Giá trị period cụ thể có thể theo cấu hình manager/kernel. Không yêu cầu một chuỗi cpu.max cố định nếu tỷ lệ và cấu hình đã được xác định khác.

Nếu một tệp controller cần thiết không có hoặc giá trị không khớp, ghi sai lệch và dừng unit thử bằng lệnh ở phần dọn. Không coi việc thuộc tính systemd được chấp nhận là bằng chứng đầy đủ rằng controller đã giới hạn như mong muốn.

Không mở controller bằng cách ghi trực tiếp vào cgroup.subtree_control trong lab này.

### 9.6. Quan sát CPU và đổi quota runtime có kiểm soát

Đọc cpu.stat ở hai mốc khi script còn chạy để xem usage và nr_throttled thay đổi. Tác vụ luôn có việc nên throttling là một kết quả có thể mong đợi dưới quota.

Trên chính unit thử, có thể đổi quota tạm:

~~~bash
systemctl --user set-property --runtime "$demo_unit" CPUQuota=10%

systemctl --user show "$demo_unit" -p CPUQuotaPerSecUSec
~~~

Nếu cgroup còn tồn tại:

~~~bash
cat "/sys/fs/cgroup$cg_path/cpu.max"
~~~

Dự kiến tỷ lệ quota/period chuyển về 0,1. Sau khi ghi nhận, trả cấu hình quota của unit thử về điểm bắt đầu:

~~~bash
systemctl --user set-property --runtime "$demo_unit" CPUQuota=20%
systemctl --user show "$demo_unit" -p CPUQuotaPerSecUSec
~~~

Nếu chương trình đã kết thúc trước khi đổi, thao tác chỉ còn minh họa việc thay thuộc tính của unit đang được giữ lại; nó không chứng minh tác dụng CPU lên một chương trình đã thoát.

Không khởi động lại một dịch vụ khác để tạo mẫu so sánh. Nếu cần lặp lab vì bỏ lỡ thời điểm, tạo tác vụ thử mới trong đúng phạm vi được phép.

### 9.7. Đọc kết quả sau khi script hoàn tất

Sau khoảng chạy của script, xem:

~~~bash
systemctl --user show "$demo_unit" \
  -p ActiveState -p SubState -p MainPID \
  -p Result -p ExecMainStatus -p CPUUsageNSec

journalctl --user -u "$demo_unit" --since '-5min' \
  -o short-iso --no-pager
~~~

Trong điều kiện bình thường, script kết thúc với ExecMainStatus=0, Result=success và log có DONE.

Do dùng --remain-after-exit, unit có thể ở active (exited) dù không còn tiến trình chính chạy. Đó là lựa chọn giữ unit để kiểm tra, không phải tác vụ CPU vẫn đang tiếp tục.

CPUUsageNSec là CPU tích lũy. Không đòi nó bằng đúng một tỷ lệ cố định của 40 giây, vì thời điểm đổi quota, lịch thực thi, giới hạn cha và môi trường có thể khác. Hãy giải thích số đo theo cấu hình thực tế.

Bộ nhớ của script nhỏ có thể không chạm MemoryHigh hoặc MemoryMax. Bài xác nhận cấu hình và bộ đếm hiện có, không chủ động kiểm thử OOM.

Nếu không đọc được user journal hoặc dữ liệu đã không được giữ, nêu giới hạn và sử dụng những bằng chứng trạng thái đã có. Không tự coi “không có log” là “chương trình chưa chạy”.

### 9.8. Ghi kết quả và dọn unit

Lập bảng:

| Dữ kiện | Trước/sau hoặc giá trị quan sát |
|---|---|
| Manager và tên unit | Điền đúng phạm vi |
| ControlGroup | Đường dẫn thực đã xác nhận |
| Quota ban đầu | Cấu hình systemd và tỷ lệ cpu.max |
| Quota runtime | Giá trị đã đổi, thời điểm, đã trả lại chưa |
| CPU accounting | Hai mốc và phần tăng |
| MemoryHigh/MemoryMax | Giá trị byte và controller tương ứng |
| TasksMax/TasksCurrent | Phân biệt giới hạn với mức hiện tại |
| Kết quả script | Result, mã kết thúc, log nếu có |
| Giới hạn kiểm chứng | Controller, quyền hoặc thời điểm chưa có dữ liệu |

Dừng đúng unit của bài, kể cả khi nó đang active (exited):

~~~bash
systemctl --user stop "$demo_unit"
~~~

Nếu unit ở failed và cần giải phóng trạng thái lỗi của chính nó sau khi đã ghi dữ kiện:

~~~bash
if systemctl --user is-failed --quiet "$demo_unit"; then
    systemctl --user reset-failed "$demo_unit"
fi
~~~

Transient unit không còn được giữ có thể được manager thu hồi. Không tự xóa thư mục cgroup hoặc chỉnh tệp nội bộ của systemd để dọn.

Chỉ sau khi unit đã dừng, kiểm tra thư mục lab:

~~~bash
printf 'Thu muc sap don: %s\n' "$lab_dir"
ls -la -- "$lab_dir"

rm -- "$lab_dir/cpu-demo.sh"
rmdir -- "$lab_dir"
~~~

Không cần enable unit, daemon-reload hoặc xóa unit của ứng dụng khác. Nếu có nội dung khác trong thư mục, kiểm tra thay vì dùng xóa đệ quy.

## 10. Cách đặt giới hạn cho một công việc thực

### 10.1. Đo trước khi chọn số

Thu tối thiểu:

- Số worker/luồng và tải đỉnh.
- CPU tích lũy, độ trễ hoặc thời gian hoàn tất.
- Bộ nhớ theo thời gian, kể cả lúc khởi động và xử lý đỉnh.
- Mức task, hành vi tạo thêm và lỗi khi thiếu tài nguyên.
- Giới hạn của slice cha, container hoặc máy ảo.
- Cách ứng dụng phục hồi khi một worker bị lỗi hoặc thiếu tài nguyên.

Một tác vụ batch và một dịch vụ tương tác có thể cần ngân sách khác nhau, dù chạy cùng chương trình.

### 10.2. Thay đổi từng mục có mục tiêu và có đường quay lại

Mỗi thay đổi cần gắn với câu hỏi cụ thể, chẳng hạn giảm CPU cạnh tranh với dịch vụ khác mà vẫn đáp ứng thời gian hoàn tất.

Ghi cấu hình trước, phạm vi manager/unit, thời điểm thay, số đo sau và tiêu chí đạt. Khi hoàn tác, trả đúng thuộc tính đã đổi; không xóa toàn bộ drop-in hoặc các thiết lập của người khác.

Không dùng việc giảm mạnh MemoryMax trên một dịch vụ quan trọng như một cách “xem ứng dụng cần bao nhiêu RAM”. OOM là một sự kiện có thể mất công việc, không phải công cụ đo bộ nhớ duy nhất.

### 10.3. Phân biệt lỗi ứng dụng với tác dụng của giới hạn

| Hiện tượng | Điều cần đối chiếu |
|---|---|
| Công việc CPU chậm hơn | Quota, throttling, giới hạn cha và mục tiêu độ trễ |
| Tạo worker/luồng thất bại | TasksCurrent/Max, pids events và các giới hạn khác |
| Tiến trình bị chấm dứt trong áp lực bộ nhớ | memory.events, log kernel/unit, giới hạn cha và host |
| Cấu hình có nhưng raw file thiếu | Controller, delegation, phiên bản và vòng đời cgroup |
| Thông tin sau khi hoàn tất giảm hoặc không còn | Khác biệt dữ liệu sống với thống kê còn được manager giữ |
| Unit đúng tên nhưng không tìm thấy | Đúng system/user manager và trạng thái thu hồi chưa |

Không tự tăng mọi giới hạn khi thấy một lỗi. Xác định lớp chặn và mục tiêu quản trị rồi mới chọn thay đổi.

## 11. Bài tập tình huống

Các dữ kiện dưới đây là giả định. Không áp dụng các con số lên dịch vụ thật mà chưa đo.

### Ca A — Phần trăm CPU

Một máy có 8 CPU logic được phép sử dụng trong giả định của đề. Một unit chứa bốn worker, đặt CPUQuota=50%. Không có giới hạn cha hoặc giới hạn tập CPU chặt hơn.

1. Ngân sách tương đương bao nhiêu CPU cho toàn unit?
2. Nếu quy đổi theo tổng công suất 8 CPU, ngân sách đó tương đương bao nhiêu phần trăm trong phép tính lý tưởng?
3. Mỗi worker có được riêng 50% một CPU không?
4. Unit có mặc định bị ghim vào CPU số 0 không?
5. Nếu unit chỉ cần rất ít CPU, có bắt buộc sử dụng đủ quota không?

### Ca B — Trọng số

Hai cgroup cùng cha dùng bộ lập lịch thông thường, đều luôn có đủ việc, không có quota hoặc ràng buộc khác. Trọng số A là 100, B là 300. Cùng một ngân sách CPU đang được chia trong giả định của đề.

1. Tỷ lệ chia sẻ mục tiêu là bao nhiêu?
2. Có thể gọi CPUWeight=300 là trần ba CPU không?
3. Nếu B không có việc, A có bị khóa ở tỷ lệ cũ chỉ vì trọng số không?

### Ca C — Ngưỡng bộ nhớ

Một unit có:

~~~text
MemoryHigh=128M
MemoryMax=256M
MemoryCurrent quan sát: 160M
memory.events: high tăng trong khoảng quan sát
memory.events: oom_kill không tăng
~~~

1. MemoryCurrent cao hơn 128M có tự chứng minh cấu hình sai không?
2. Dữ kiện high tăng phù hợp với cơ chế nào?
3. Có đủ để khẳng định một tiến trình đã bị OOM kill trong khoảng đó không?
4. MemoryMax có tự có nghĩa swap bị tắt không?

### Ca D — Giới hạn ở cha và số task

Hai câu dưới độc lập:

**D1:** Slice cha có MemoryMax=512M. Hai unit con A và B mỗi unit đặt MemoryMax=384M. Hiện A dùng 200M, B dùng 200M theo mô hình đơn giản của đề, không có phần tiêu thụ khác trong nhánh. A muốn tăng thêm 150M.

**D2:** Một unit có TasksMax=32, TasksCurrent=30. Ứng dụng muốn tạo thêm 8 luồng; giả định những task hiện tại không thoát trong lúc xét và không có ràng buộc chặt hơn.

Yêu cầu:

1. Ở D1, A còn dưới giới hạn riêng 384M sau khi tăng; điều đó có bảo đảm toàn bộ cấp phát được đáp ứng không?
2. Tổng dự kiến của nhánh sau khi tăng là bao nhiêu so với giới hạn cha?
3. Ở D2, có đủ ngân sách task cho cả 8 luồng không?
4. Vì sao đếm vài PID trong ps chưa đủ để chọn TasksMax?

### Ca E — Thay đổi runtime

Một người dùng đặt CPUQuota bằng set-property --runtime trên một unit của mình, rồi khởi động lại chính unit đó trong cùng boot. Người đó cho rằng giới hạn phải tự mất vì “runtime nghĩa là một lần chạy”.

1. Cách hiểu đó có chính xác không?
2. Với transient unit được thu hồi, vòng đời có thể khác thế nào?
3. Để hoàn tác một thuộc tính mà vẫn giữ các thiết lập khác, cần làm gì?

## 12. Hướng dẫn tự đối chiếu

Hãy trả lời trước khi đọc phần này.

### 12.1. Ca A

1. Toàn unit có ngân sách tương đương 0,5 CPU.
2. 0,5 / 8 × 100 = 6,25% tổng công suất lý tưởng đã giả định.
3. Không. Bốn worker cùng chia ngân sách unit, không được nhân bốn mức quota.
4. Không. Quota thời gian không tự xác định CPU cụ thể được chạy.
5. Không. Quota là trần theo cơ chế, không phải mức tiêu thụ bắt buộc hoặc cam kết đặt sẵn tài nguyên.

Con số quy đổi tổng công suất giúp hiểu ý nghĩa, không thay thế cách chuẩn hóa %CPU của từng công cụ đo.

### 12.2. Ca B

1. Tỷ lệ mục tiêu A:B là 1:3, tức khoảng 25% và 75% ngân sách đang chia trong mô hình lý tưởng.
2. Không. Weight là trọng số, không phải hạn mức theo số CPU.
3. Không. Nếu không có ràng buộc khác, phần tài nguyên rảnh có thể được dùng; trọng số không tự tạo một trần cố định như quota.

### 12.3. Ca C

1. Không. MemoryHigh không phải trần cứng tuyệt đối.
2. Phù hợp với các sự kiện reclaim/throttling khi vượt high.
3. Không. Đề không có phần tăng oom_kill hoặc bằng chứng chấm dứt tương ứng. Cần log và dữ kiện phù hợp nếu muốn kết luận về OOM.
4. Không. Swap cần xem giới hạn và cấu hình riêng.

### 12.4. Ca D

**D1:** Không bảo đảm. A dự kiến 350M, vẫn dưới 384M riêng, nhưng tổng nhánh là 350M + 200M = 550M, vượt giới hạn cha 512M. Cần xét cơ chế reclaim và giới hạn phân cấp, không cộng các giới hạn con thành tài nguyên mới.

**D2:** Không đủ cho cả 8. Theo giả định tĩnh chỉ còn chỗ cho 2 task trước mức 32. Luồng cũng là task, nên số PID ứng dụng ít không chứng minh ngân sách đủ.

### 12.5. Ca E

1. Không chính xác. Thiết lập runtime không tự đồng nghĩa chỉ dùng cho một lần chạy của unit; cần xét phạm vi tạm của boot và trạng thái còn giữ.
2. Một transient unit có thể được manager thu hồi trước khi boot kết thúc, nên thời gian tồn tại của cấu hình còn gắn với vòng đời unit đó.
3. Ghi lại giá trị trước, trả đúng thuộc tính đã đổi theo cách được hỗ trợ, rồi đọc lại cấu hình và dữ liệu thực tế. Không dùng một thao tác xóa toàn bộ thiết lập nếu còn phần cần giữ.

## 13. Mẫu báo cáo giới hạn tài nguyên

~~~text
Máy, phiên bản systemd, góc nhìn host/container:
Chế độ cgroup và controller có sẵn:
Manager được dùng: system hay user:
Tên unit và ControlGroup:
Nhánh cha cùng các giới hạn liên quan:
Mục tiêu tài nguyên:
Cấu hình CPU/Memory/Tasks:
Tệp controller xác nhận:
Số đo ở các mốc:
Phần tăng các bộ đếm sự kiện:
Trạng thái, mã kết thúc và log:
Thay đổi runtime/persistent đã thực hiện:
Giá trị đã hoàn tác hoặc trạng thái dọn:
Điều đã kiểm chứng:
Giới hạn chưa thể kiểm chứng:
~~~

Báo cáo cần phân biệt giá trị mong muốn, giá trị controller thực sự có và tác động quan sát được. Ba lớp đó giúp đánh giá giới hạn đang bảo vệ tài nguyên, đang làm chậm công việc theo thiết kế hay chưa được áp dụng trong môi trường hiện tại.
