# Giới hạn bộ nhớ dịch vụ bằng systemd và xác nhận hành vi khi vượt ngưỡng

Giới hạn bộ nhớ giúp một dịch vụ không chiếm tài nguyên ngoài ngân sách đã định. Nhưng “đã ghi MemoryMax” và “đã xác nhận dịch vụ bị giới hạn đúng” là hai việc khác nhau. Cần kiểm tra cấu hình mà systemd hiểu, giá trị kernel đang áp dụng, phạm vi cgroup và hành vi của dịch vụ khi chạm ngưỡng.

Bài này dùng Ubuntu với systemd và cgroup v2 làm môi trường thực hành. Bạn sẽ phân biệt ngưỡng gây áp lực `MemoryHigh=` với giới hạn `MemoryMax=`, kiểm tra swap riêng, tạo dịch vụ thử nghiệm có thời gian chạy hữu hạn và thu bằng chứng từ cgroup cùng journal.

Mục tiêu là xác nhận được chuỗi:

```text
Chính sách dự kiến
        |
        v
Thuộc tính unit đã được systemd nạp
        |
        v
Giá trị trong cgroup của đúng dịch vụ
        |
        v
Sự kiện khi tải vượt ngưỡng
        |
        v
Trạng thái dịch vụ và bản ghi nguyên nhân
```

Các số minh họa không phải mức khuyến nghị cho dịch vụ sản xuất. Không dùng SSH, cơ sở dữ liệu hoặc ứng dụng thật làm đối tượng gây OOM trong bài.

## 1. Chọn đúng phạm vi: một PID hay cả dịch vụ?

Một dịch vụ có thể có tiến trình chính, nhiều worker, tiến trình con và dữ liệu cache liên quan. Giới hạn cgroup tác động lên một nhóm, không chỉ PID mà bạn thấy trong cột `MainPID`.

Ví dụ:

```text
example-api.service
├── tiến trình chính
├── worker 1
├── worker 2
└── tiến trình con do worker tạo
```

Nếu mọi thành phần ở trong cgroup dịch vụ, chúng cùng chia sẻ ngân sách của cgroup đó. Không được đọc `MemoryMax=512M` thành “mỗi worker có 512 MiB”.

Số liệu cgroup cũng không đồng nhất với tổng RSS:

- Các trang chia sẻ có cách hạch toán riêng; cộng RSS có thể đếm lặp.
- Dữ liệu được cgroup hạch toán có thể gồm những thành phần khác ngoài RSS của ứng dụng.
- Swap có giao diện hạch toán và giới hạn riêng.
- Giới hạn ở cgroup cha có thể ràng buộc nhiều dịch vụ con cùng lúc.

Vì vậy cần xác định unit, cgroup, vòng đời dịch vụ và cấp cha trước khi diễn giải một con số.

## 2. Các thiết lập cần phân biệt

| Thiết lập | Vai trò trong bài | Điều không nên suy ra |
| --- | --- | --- |
| `MemoryAccounting=yes` | Bật hạch toán bộ nhớ cho unit | Bật hạch toán không tự đặt ngân sách |
| `MemoryHigh=` | Ngưỡng làm tăng thu hồi và gây chậm khi vượt | Không phải điểm bắt buộc giết tiến trình |
| `MemoryMax=` | Giới hạn bộ nhớ; có thể dẫn tới OOM khi không thu hồi đủ | Không phải dung lượng RAM được cấp phát sẵn |
| `MemorySwapMax=` | Giới hạn phần swap của cgroup | Không thay cho MemoryMax |
| `OOMPolicy=` | Cách systemd xử lý unit khi có OOM kill | Không biến mọi lỗi thoát thành OOM |
| `Restart=` | Có khởi động lại dịch vụ theo kết quả hay không | Restart không sửa nguyên nhân thiếu ngân sách |

Systemd ánh xạ các thiết lập bộ nhớ sang memory controller của cgroup. `MemoryHigh` nên được hiểu như cơ chế kiểm soát chính, còn `MemoryMax` là ranh giới cuối khi cần giới hạn cứng. [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html#MemoryHigh=bytes).

### 2.1. MemoryHigh: vượt được, nhưng có chi phí

Khi tải vượt `MemoryHigh`, kernel có thể tăng thu hồi và làm tác vụ chậm lại. Giá trị sử dụng vẫn có thể nằm trên ngưỡng; đây không phải mâu thuẫn.

Ví dụ đặt:

```ini
MemoryHigh=256M
MemoryMax=384M
```

Một mẫu sử dụng khoảng 280 MiB không tự chứng minh `MemoryHigh` bị bỏ qua. Cần xem sự kiện `high`, thời gian chờ và hiệu năng trong cùng cửa sổ.

Không kết luận “không có OOM nên giới hạn không hoạt động”. Ở ngưỡng high, điều cần xác nhận trước hết là cơ chế thu hồi/làm chậm, không phải một lần kết thúc tiến trình.

### 2.2. MemoryMax: ranh giới cần xem cùng kết quả thu hồi

Khi việc cấp phát đẩy cgroup tới giới hạn và không thu hồi đủ, có thể xảy ra OOM trong cgroup. Một lần sát giới hạn có thể được xử lý bằng thu hồi mà chưa cần giết tiến trình.

Vì vậy bộ đếm `max` tăng chưa đủ để nói có OOM kill. Cần đối chiếu thêm các sự kiện OOM và trạng thái/journal.

Không đặt giới hạn sát đúng một ảnh chụp bình thường. Giai đoạn khởi động, làm nóng, xử lý lô, thêm worker và các đợt tăng tải có thể có đỉnh khác nhau.

### 2.3. MemorySwapMax không cộng gộp vào cùng một cột

Ví dụ:

```ini
MemoryMax=384M
MemorySwapMax=128M
```

Hai dòng kiểm soát hai đại lượng riêng. Không diễn giải thành một thiết lập duy nhất “mọi bộ nhớ của dịch vụ được bảo đảm là 512 MiB”, và cũng không coi 128 MiB là RAM được bảo vệ.

Trong phòng thực hành bên dưới, `MemorySwapMax=0` giúp loại bỏ khả năng dịch vụ thử đẩy anonymous memory ra swap để kéo dài việc quan sát. Thiết lập chỉ áp dụng cho cgroup được đặt; không tắt swap toàn máy.

### 2.4. Đơn vị

Với các thiết lập systemd dùng ở đây, hậu tố `M` theo cơ số 1.024. Ví dụ:

```text
64M  = 64 × 1024 × 1024 = 67108864 byte
96M  = 100663296 byte
192M = 201326592 byte
512M = 536870912 byte
```

Các tệp `memory.high`, `memory.max`, `memory.current` của cgroup dùng byte; `max` là một giá trị đặc biệt, không phải số byte. Không nhầm chữ `max` này với tên một trường bộ đếm trong `memory.events`.

## 3. Giới hạn cha và bộ nhớ đang hạch toán

Cgroup có cấu trúc cây. Dịch vụ có thể bị ràng buộc bởi chính nó hoặc một cấp cha; cgroup con không thể bỏ qua giới hạn nghiêm hơn ở bên trên. [Kernel: cấu trúc cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#introduction).

Ví dụ:

```text
apps.slice                    MemoryMax=1G
├── api.service               MemoryMax=768M
└── batch.service             MemoryMax=768M
```

Hai dịch vụ không có quyền đồng thời dùng 768 MiB mỗi bên nếu tổng bị giới hạn ở slice 1 GiB. Cần tính ngân sách của nhóm và giai đoạn chạy đồng thời, không chỉ đọc cột của từng dịch vụ.

Nếu phiên bản systemd cung cấp `EffectiveMemoryMax`, thuộc tính đó là một góc nhìn hữu ích về giới hạn hữu hiệu. Trên phiên bản không có thuộc tính này, vẫn cần xem cấu hình và các cấp cgroup cha; không gán giá trị thiếu thành `infinity`.

Các trường trong `memory.stat` giúp giải thích thành phần, nhưng có phần chồng lấp. Không cộng mọi dòng của tệp rồi gọi đó là “tổng RAM thật”. `memory.current` mới là đại lượng tổng theo phạm vi giao diện đó; RSS/PSS trả lời các câu hỏi khác.

## 4. OOMPolicy và Restart quyết định phần nào của hành vi?

Ba lựa chọn thường gặp:

| OOMPolicy | Cách hiểu khi một tiến trình trong unit bị OOM kill |
| --- | --- |
| `continue` | Ghi sự kiện; phần còn lại có thể tiếp tục |
| `stop` | Systemd đưa unit qua quá trình dừng |
| `kill` | Xử lý nhóm; trên cgroup v2 dùng `memory.oom.group=1` để nhóm bị kết thúc cùng nhau |

Với `stop` hoặc `kill`, unit có thể đi tới kết quả lỗi `oom-kill`; sau đó chính sách `Restart=` mới được xét. Cần đặt hai cơ chế này rõ ràng khi thực hành. [systemd.service: OOMPolicy](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#OOMPolicy=).

Bài thử dùng:

```ini
OOMPolicy=kill
Restart=no
```

để tránh một worker chết nhưng phần còn lại tiếp tục tạo kết quả khó đọc, đồng thời tránh vòng lặp khởi động lại trong lúc thu bằng chứng.

Trong dịch vụ thật, chọn `Restart=on-failure` có thể phù hợp, nhưng phải đi cùng kế hoạch xử lý ngân sách và giới hạn tần suất khởi động. Lặp đi lặp lại cùng yêu cầu cấp phát dưới cùng giới hạn thường chỉ lặp lại sự cố.

### 4.1. Không đồng nhất mọi SIGKILL với OOM

Một tiến trình có thể nhận SIGKILL vì quản trị viên, timeout khi dừng, công cụ quản lý hoặc các lý do khác. Mã thoát 137 trong cách biểu diễn của một shell không đủ để định danh nguyên nhân.

Cần đối chiếu:

- Thời gian và unit chính xác.
- `Result`, `ExecMainCode`, `ExecMainStatus`.
- Sự kiện cgroup phù hợp.
- Journal của unit và, khi cần, kernel hoặc systemd-oomd.

### 4.2. Systemd-oomd là một nguồn kết thúc khác

Systemd-oomd chạy ở userspace, dùng cgroup v2 và PSI để hành động trước khi kernel phải OOM. Vì vậy dịch vụ có thể bị kết thúc do chính sách áp lực mà chưa chứng minh đã chạm `MemoryMax`. [systemd-oomd](https://www.freedesktop.org/software/systemd/man/latest/systemd-oomd.service.html).

Không tắt cơ chế này trên máy thật để làm bài. Nếu nó tham gia vào phép thử, ghi nhận và phân loại kết quả đúng. Chính sách ở cấp cha vẫn có thể ảnh hưởng hậu duệ.

## 5. Đọc cấu hình và giá trị áp dụng của một dịch vụ

Với một dịch vụ đang được phép quan sát, thay tên minh họa dưới đây bằng đúng unit:

```bash
systemctl cat example-api.service
systemctl show example-api.service     -p Id -p FragmentPath -p DropInPaths -p Slice -p ControlGroup     -p MemoryAccounting -p MemoryCurrent     -p MemoryHigh -p MemoryMax -p MemorySwapMax     -p OOMPolicy -p Restart
```

`systemctl cat` cho biết các nguồn văn bản; `systemctl show` cho thuộc tính mà manager báo cáo. Cần thêm tệp cgroup để xác nhận phía kernel trong vòng đời đang chạy.

Lấy đường dẫn của chính unit, không đoán theo PID:

```bash
unit_cgroup=$(systemctl show example-api.service -p ControlGroup --value)
printf 'ControlGroup=%s\n' "$unit_cgroup"
```

Trên host có cgroup v2 gắn tại `/sys/fs/cgroup`, chỉ tiếp tục khi chuỗi không rỗng và đúng phạm vi:

```bash
if [[ "$unit_cgroup" == /* && "$unit_cgroup" != "/" ]]; then
    unit_cgroup_dir="/sys/fs/cgroup$unit_cgroup"
    for memory_file in memory.current memory.high memory.max memory.swap.max memory.events; do
        if [ -r "$unit_cgroup_dir/$memory_file" ]; then
            printf '\n%s\n' "$memory_file"
            cat "$unit_cgroup_dir/$memory_file"
        else
            printf 'Không đọc được %s\n' "$memory_file"
        fi
    done
else
    printf '%s\n' 'Chưa có đường dẫn cgroup dịch vụ hợp lệ để đọc.'
fi
```

Nếu unit đã dừng, cgroup có thể không còn. “Không có tệp” không phải giá trị 0. Nếu đang bên trong container với cách gắn cgroup khác, cần xác định mount và namespace; đừng ghép đường dẫn của host một cách máy móc.

Không ghi trực tiếp vào các tệp cgroup của một unit do systemd quản lý để thay cho cấu hình systemd trong bài. Điều đó tạo thêm một nguồn trạng thái khó kiểm soát.

## 6. Chuẩn bị phòng thực hành có giới hạn

Phần tiếp theo cố ý làm dịch vụ thử vượt ngưỡng. Dùng máy ảo Ubuntu riêng có thể khôi phục, systemd là PID 1, cgroup v2 và memory controller hoạt động. Không chạy bài tạo tải trong container bị hạn chế hoặc trên máy đang phục vụ người dùng.

### 6.1. Kiểm tra môi trường

```bash
date -Is
uname -r
systemctl --version
ps -p 1 -o comm=
stat -fc %T /sys/fs/cgroup
findmnt -no FSTYPE,OPTIONS /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers
LC_ALL=C free -m
```

Điều kiện của bài thử:

- PID 1 là systemd và manager hệ thống hoạt động.
- `/sys/fs/cgroup` là `cgroup2fs`; danh sách controller có `memory`.
- Máy có tài nguyên nhàn rỗi; bài đặt điều kiện thực hành còn ít nhất khoảng 1 GiB khả dụng và không có áp lực bộ nhớ rõ rệt.
- Các giới hạn ở cấp cha không nhỏ hơn ngân sách thử cần dùng.
- Có quyền quản trị máy ảo và đọc journal.

Mốc 1 GiB là điều kiện lựa chọn phòng thực hành, không phải tiêu chuẩn sức khỏe cho mọi máy. Nếu không đáp ứng, làm phần đọc số liệu giả định thay vì bỏ giới hạn hoặc tăng tải.

### 6.2. Công cụ tạo tải

Bài dùng một VM worker của `stress-ng`, số byte tuyệt đối và thời gian ngắn:

```bash
command -v stress-ng
stress-ng --version
```

Nếu máy ảo chưa có gói và bạn muốn làm phần tạo tải:

```bash
sudo apt update
sudo apt install stress-ng
```

Các lệnh cài gói thay đổi máy ảo. Không cần cài trên host chỉ để đọc bài.

Mốc tham khảo tùy chọn là stress-ng 0.17.06: `--vm 1` tạo một worker, `--vm-bytes` đặt dung lượng, `--vm-keep` giữ mapping để tiếp tục ghi, và `--oomable` tránh cơ chế tự tạo lại worker sau OOM. [Tài liệu stress-ng 0.17.06](https://raw.githubusercontent.com/ColinIanKing/stress-ng/V0.17.06/stress-ng.1).

Các lệnh dùng đường dẫn `/usr/bin/stress-ng`; nếu kết quả `command -v` khác, kiểm tra nguồn cài và sửa đúng đường dẫn trước. Không thay bằng tải dùng phần trăm toàn RAM hoặc số worker bằng số CPU.

### 6.3. Bốn tên dành riêng cho bài thử

```text
memorylab.slice
memorylab-anchor.service
memorylab-high.service
memorylab-max.service
```

Kiểm tra chúng chưa được dùng:

```bash
systemctl list-units --all 'memorylab*'
systemctl list-unit-files 'memorylab*'
```

Nếu gặp unit đã có từ công việc khác, dừng và chọn một bộ tên mới nhất quán; không dừng hay ghi đè nó. Nếu là lần thử cũ của chính bạn, giữ bằng chứng trước rồi làm bước dọn riêng ở cuối bài.

### 6.4. Tại sao có dịch vụ anchor?

Một cgroup dịch vụ có thể biến mất sau khi dịch vụ kết thúc, đặc biệt lúc OOM xảy ra nhanh. Bài tạo một tiến trình ngủ nhỏ trong cùng slice để giữ slice tồn tại đủ lâu, giúp đọc sự kiện tổng hợp của các dịch vụ thử con.

Anchor không tạo áp lực bộ nhớ. Nó chỉ sống tối đa vài phút, có giới hạn riêng và được dừng khi kết thúc bài. Không dùng bộ đếm của `system.slice` chung vì dịch vụ khác có thể làm nhiễu.

## 7. Tạo slice thử và xác nhận lớp giới hạn ngoài

### 7.1. Khởi động anchor nhỏ

Trên máy ảo đáp ứng điều kiện, chạy:

```bash
sudo systemd-run     --unit=memorylab-anchor.service     --slice=memorylab.slice     --property=Type=exec     --property=DynamicUser=yes     --property=MemoryAccounting=yes     --property=MemoryMax=16M     --property=MemorySwapMax=0     --property=TasksMax=8     --property=RuntimeMaxSec=250s     --property=TimeoutStopSec=3s     --property=Restart=no     /usr/bin/sleep 240
```

`systemd-run` tạo transient service và trả về sau khi bắt đầu theo kiểu đã chọn. `Type=exec` giúp phát hiện trường hợp không thực thi được binary trước khi gọi đó là khởi động thành công. [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

`DynamicUser=yes` cho tiến trình thử chạy dưới danh tính được cấp động, thay vì chạy tải stress-ng với quyền root. Đây là thuộc tính môi trường thực thi, độc lập với ngân sách bộ nhớ. [systemd.exec: DynamicUser](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#DynamicUser=).

Nếu lệnh báo lỗi, chưa chạy tải. Kiểm tra đường dẫn binary, phiên bản, quyền và journal của anchor trước.

### 7.2. Giới hạn cả nhánh thử

```bash
sudo systemctl set-property --runtime memorylab.slice     MemoryAccounting=yes     MemoryHigh=infinity     MemoryMax=512M     MemorySwapMax=0     TasksMax=64     CPUQuota=50%
```

`--runtime` giữ thay đổi trong phạm vi runtime, không tạo chính sách lâu dài qua khởi động. `set-property` áp dụng các thuộc tính được hỗ trợ lên unit; đây là thao tác thay đổi trạng thái, không phải chỉ đọc. [systemctl: set-property](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#set-property%20UNIT%20PROPERTY=VALUE%E2%80%A6).

Nhánh thử có trần ngoài 512 MiB, còn từng dịch vụ con có trần thấp hơn. Chỉ chạy một tải stress-ng tại một thời điểm. Không đặt tải vào slice trước khi đọc lại lớp giới hạn này.

### 7.3. Đọc lại kernel

```bash
systemctl show memorylab.slice     -p ActiveState -p ControlGroup     -p MemoryHigh -p MemoryMax -p MemorySwapMax

lab_slice_cgroup=$(systemctl show memorylab.slice -p ControlGroup --value)
printf 'Slice cgroup: %s\n' "$lab_slice_cgroup"
```

Xác nhận đường dẫn đúng slice riêng rồi gán:

```bash
if [[ "$lab_slice_cgroup" == "/memorylab.slice" ]]; then
    lab_slice_dir="/sys/fs/cgroup$lab_slice_cgroup"
    printf 'Slice directory: %s\n' "$lab_slice_dir"
else
    printf '%s\n' 'Đường dẫn khác dự kiến; xác định lại môi trường trước khi tạo tải.'
fi
```

Với tên slice không có dấu gạch ngang và system manager trong host VM của bài, đường dẫn dự kiến là `/memorylab.slice`. Nếu dùng bộ tên khác, cần đối chiếu lại chứ không chép điều kiện cũ.

Đọc:

```bash
cat "$lab_slice_dir/memory.high"
cat "$lab_slice_dir/memory.max"
cat "$lab_slice_dir/memory.swap.max"
cat "$lab_slice_dir/memory.events"
```

Kỳ vọng ba tệp đầu:

```text
memory.high     max
memory.max      536870912
memory.swap.max 0
```

Đây là kỳ vọng để đối chiếu, không phải đầu ra được bảo đảm trên mọi môi trường. Nếu tệp thiếu, lỗi quyền hoặc giá trị khác, dừng phần tạo tải và xử lý nguyên nhân. Không bỏ các thiết lập để làm lệnh chạy được.

### 7.4. Giữ mốc thời gian và sự kiện nền

```bash
lab_started_at=$(date -Is)
lab_events_initial=$(cat "$lab_slice_dir/memory.events")
printf 'Lab start: %s\n' "$lab_started_at"
printf '%s\n' "$lab_events_initial"
```

Trong cgroup v2 thông thường, `memory.events` tổng hợp sự kiện từ hậu duệ; `memory.events.local` tách sự kiện tại đúng cấp. Nếu mount có tùy chọn `memory_localevents`, cách tổng hợp khác; không dùng phép so sánh slice dưới đây như thể nó vẫn giữ mặc định. [Kernel: memory.events](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files).

Trong trường hợp đó, đọc trực tiếp cgroup dịch vụ khi nó còn sống và dùng journal để bổ sung; không thay đổi tùy chọn mount chỉ để làm bài.

Anchor tự hết hạn sau khoảng bốn phút. Trước mỗi pha tạo tải, kiểm tra:

```bash
systemctl is-active memorylab-anchor.service
```

Nếu đã hết hạn, không dùng các biến đường dẫn và mốc cũ để nối chuỗi. Dọn lần thử, khởi tạo lại nhánh và lấy mốc mới.

## 8. Pha A: vượt MemoryHigh nhưng còn dưới MemoryMax

### 8.1. Mục đích và ngân sách

Pha này đặt:

```text
MemoryHigh   64 MiB
MemoryMax   192 MiB
Swap tối đa   0
Vùng VM yêu cầu 128 MiB
Một worker, thời gian yêu cầu 15 giây
```

Vùng VM lớn hơn high nhưng nhỏ hơn max. Dung lượng dịch vụ thực tế còn gồm tiến trình, mapping và chi phí khác, nên không kỳ vọng `memory.current` đúng bằng 128 MiB.

Tải được chặn ở CPU và số tác vụ; không cần tăng tải để ép máy chủ thiếu RAM toàn hệ thống.

### 8.2. Chạy transient service có giới hạn ngay từ đầu

Lưu mốc sự kiện slice ngay trước pha:

```bash
high_events_before=$(cat "$lab_slice_dir/memory.events")
high_started_at=$(date -Is)
```

Chạy:

```bash
sudo systemd-run     --unit=memorylab-high.service     --slice=memorylab.slice     --property=Type=exec     --property=DynamicUser=yes     --property=MemoryAccounting=yes     --property=MemoryHigh=64M     --property=MemoryMax=192M     --property=MemorySwapMax=0     --property=OOMPolicy=kill     --property=Restart=no     --property=CPUQuota=25%     --property=TasksMax=16     --property=RuntimeMaxSec=30s     --property=TimeoutStopSec=3s     /usr/bin/stress-ng         --vm 1 --vm-bytes 128M --vm-keep         --vm-madvise normal --vm-method write64         --oomable --timeout 15s
```

Chỉ chạy đúng một lần trong pha này. Các giới hạn được truyền khi tạo unit, trước khi binary bắt đầu. `RuntimeMaxSec` là lớp chặn thời gian ngoài timeout của công cụ.

Không dùng `--collect` trong bài để chủ động thu dọn unit ngay lúc vừa cần xem kết quả lỗi. Tuy vậy, transient unit đã hoàn thành bình thường vẫn có thể được manager thu hồi; journal là bằng chứng cần giữ.

### 8.3. Xác nhận đường dẫn và giá trị khi dịch vụ còn chạy

Ngay sau khi khởi động:

```bash
systemctl show memorylab-high.service     -p ActiveState -p SubState -p MainPID -p ControlGroup     -p MemoryCurrent -p MemoryHigh -p MemoryMax -p MemorySwapMax     -p OOMPolicy -p Restart

high_cgroup=$(systemctl show memorylab-high.service -p ControlGroup --value)
printf 'High cgroup: %s\n' "$high_cgroup"
```

Chỉ gán đường dẫn nếu đúng:

```bash
if [[ "$high_cgroup" == "/memorylab.slice/memorylab-high.service" ]]; then
    high_cgroup_dir="/sys/fs/cgroup$high_cgroup"
    cat "$high_cgroup_dir/memory.high"
    cat "$high_cgroup_dir/memory.max"
    cat "$high_cgroup_dir/memory.swap.max"
else
    printf '%s\n' 'Dịch vụ không còn hoặc đường dẫn khác dự kiến; dùng journal để kiểm tra.'
fi
```

Giá trị mong đợi:

```text
memory.high     67108864
memory.max      201326592
memory.swap.max 0
```

Nếu thao tác thủ công chậm làm dịch vụ đã kết thúc, không coi tệp bị mất là giá trị 0 hoặc bằng chứng giới hạn không được đặt. Có thể chuẩn bị hai terminal và lặp một lượt mới sau khi đã dọn lượt cũ, giữ nguyên ngân sách.

### 8.4. Lấy một chuỗi quan sát hữu hạn

Nếu đã có đường dẫn hợp lệ và dịch vụ vẫn chạy:

```bash
for sample_no in 1 2 3 4 5; do
    date -Is
    if [ -r "$high_cgroup_dir/memory.current" ]; then
        cat "$high_cgroup_dir/memory.current"
        cat "$high_cgroup_dir/memory.events"
        if [ -r "$high_cgroup_dir/memory.pressure" ]; then
            cat "$high_cgroup_dir/memory.pressure"
        fi
    else
        printf '%s\n' 'Cgroup dịch vụ không còn đọc được trong mẫu này.'
        break
    fi
    if [ "$sample_no" -lt 5 ]; then
        sleep 1
    fi
done
```

Chuỗi chỉ kéo dài vài giây. Không quét vô hạn hoặc tăng vùng VM khi chưa hiểu kết quả.

Sau khi tải kết thúc hoặc khi bạn đã dừng nó, đọc slice vẫn được anchor giữ:

```bash
printf '%s\n' 'Trước pha high:'
printf '%s\n' "$high_events_before"
printf '%s\n' 'Sau pha high:'
cat "$lab_slice_dir/memory.events"
```

### 8.5. Dấu hiệu nào xác nhận high hoạt động?

Ví dụ dữ liệu giả định trước/sau ở slice:

```text
Trước: high 0,  max 0, oom 0, oom_kill 0
Sau:   high 42, max 0, oom 0, oom_kill 0
```

Kèm một mẫu dịch vụ có `memory.current` trên 64 MiB và cấu hình kernel đúng, mức tăng `high` hỗ trợ nhận định cơ chế high đã tác động.

42 không phải số byte, số giây hay số lần khởi động lại. Không yêu cầu phải quan sát đúng 42 trên máy của bạn.

Nếu không có OOM, đó là kết quả phù hợp với mục tiêu pha high. Nếu có OOM hoặc kết thúc bất thường, cần kiểm tra max của dịch vụ/cha, OOM toàn máy, systemd-oomd và lỗi ứng dụng; không gán mọi kết quả cho high.

Nếu chỉ có cấu hình mà chưa thấy mức tăng high, ghi “chưa quan sát được vượt ngưỡng trong lượt này”. Đừng đánh dấu hành vi đã được xác nhận.

## 9. Pha B: vượt MemoryMax trong cgroup dịch vụ

Chỉ bắt đầu khi pha A đã dừng, anchor còn hoạt động và môi trường vẫn không có áp lực toàn hệ thống. Không chạy đồng thời hai stressor.

### 9.1. Lưu mốc mới

```bash
systemctl is-active memorylab-anchor.service
systemctl is-active memorylab-high.service
LC_ALL=C free -m
max_events_before=$(cat "$lab_slice_dir/memory.events")
max_started_at=$(date -Is)
```

Nếu `memorylab-high.service` còn active, dừng đúng unit thử trước:

```bash
sudo systemctl stop memorylab-high.service
```

Không dùng lệnh dừng cả slice khi còn cần anchor giữ dữ liệu.

### 9.2. Tạo yêu cầu lớn hơn giới hạn dịch vụ

Pha này bỏ ngưỡng high riêng để tập trung vào max của dịch vụ:

```bash
sudo systemd-run     --unit=memorylab-max.service     --slice=memorylab.slice     --property=Type=exec     --property=DynamicUser=yes     --property=MemoryAccounting=yes     --property=MemoryHigh=infinity     --property=MemoryMax=96M     --property=MemorySwapMax=0     --property=OOMPolicy=kill     --property=Restart=no     --property=CPUQuota=25%     --property=TasksMax=16     --property=RuntimeMaxSec=30s     --property=TimeoutStopSec=3s     /usr/bin/stress-ng         --vm 1 --vm-bytes 192M --vm-keep         --vm-madvise normal --vm-method write64         --oomable --timeout 15s
```

Đây là yêu cầu vùng VM 192 MiB trong dịch vụ có trần bộ nhớ 96 MiB và không được dùng swap. Mục tiêu là kích hoạt giới hạn riêng, trong khi slice vẫn có trần ngoài 512 MiB.

Không hạ `MemoryMax` của anchor hoặc SSH để tạo OOM. Không chạy stress-ng ngoài unit nếu lệnh tạo unit báo lỗi.

### 9.3. Đọc trạng thái và journal ngay sau đó

```bash
systemctl show memorylab-max.service     -p ActiveState -p SubState -p Result     -p MainPID -p ExecMainCode -p ExecMainStatus     -p MemoryHigh -p MemoryMax -p MemorySwapMax     -p OOMPolicy -p Restart -p ControlGroup

systemctl status memorylab-max.service --no-pager --full

sudo journalctl -u memorylab-max.service     --since "$max_started_at" --no-pager -o short-iso
```

Lệnh `status` trả mã khác 0 khi unit thất bại là điều có thể xảy ra đúng mục đích của pha thử. Giữ nội dung thay vì diễn giải mã đó thành lỗi công cụ quan sát.

Nếu có quyền đọc kernel journal:

```bash
sudo journalctl -k --since "$max_started_at" --no-pager -o short-iso
```

Tìm ngữ cảnh OOM gắn với đúng nhánh thử, thời điểm và cgroup. Đừng lấy một dòng OOM cũ của dịch vụ khác để giải thích lượt này.

### 9.4. Đọc sự kiện còn lại ở slice

```bash
printf '%s\n' 'Trước pha max:'
printf '%s\n' "$max_events_before"
printf '%s\n' 'Sau pha max:'
cat "$lab_slice_dir/memory.events"

if [ -r "$lab_slice_dir/memory.events.local" ]; then
    printf '%s\n' 'Sự kiện local của slice:'
    cat "$lab_slice_dir/memory.events.local"
fi
```

Trong cấu hình tổng hợp mặc định, sự kiện ở dịch vụ con có thể được giữ tại slice dù cgroup con đã mất. So chênh lệch so với mốc ngay trước pha B; đừng cộng cả số đã tích lũy ở pha A.

### 9.5. Bộ bằng chứng mong đợi

Một kết quả giả định:

```text
MemoryMax=100663296
MemorySwapMax=0
OOMPolicy=kill
Restart=no
Result=oom-kill
ActiveState=failed
```

Kèm mức tăng của sự kiện phù hợp trong nhánh thử và journal xác nhận OOM ở cgroup dịch vụ, có thể kết luận giới hạn đã dẫn tới OOM trong phạm vi đó.

`oom_kill` có thể tăng hơn 1 khi chính sách nhóm kết thúc nhiều tiến trình. Không yêu cầu chính xác một nạn nhân, và không suy rằng mức tăng bằng số lần vượt MemoryMax.

Nếu kết quả là `timeout`, `exit-code` hoặc không có bằng chứng OOM, phân loại đúng như vậy. Các khả năng gồm lỗi tùy chọn, tải chưa chạm đủ trang, hết thời gian, hạn chế khác hoặc hành vi phiên bản. Không tăng tải không giới hạn để ép một kết quả mong muốn.

## 10. Đọc bộ đếm như sự kiện, không như dung lượng

| Trường trong memory.events | Cách dùng trong bài |
| --- | --- |
| `high` | Mức tăng hỗ trợ nhận diện tác động khi vượt ngưỡng high |
| `max` | Có lần cấp phát gặp ranh giới max; chưa đồng nghĩa giết tiến trình |
| `oom` | Cgroup đã đi vào tình trạng OOM theo ngữ nghĩa giao diện |
| `oom_kill` | Số tiến trình thuộc phạm vi bị OOM killer kết thúc |
| `oom_group_kill` nếu có | Bổ sung thông tin OOM theo nhóm trên kernel hỗ trợ |

Với một bộ đếm còn trong cùng vòng đời cgroup:

```text
mức tăng = giá trị sau - giá trị trước
```

Ví dụ `high` từ 42 lên 65 là mức tăng 23 sự kiện. Không gọi đó là 23 MiB hay 23% thời gian chờ.

Một cgroup được tạo lại có vòng đời số liệu khác. Không trừ số trước của lượt cũ với số sau của lượt mới. `memory.events` ở slice tổng hợp và ở dịch vụ con còn có phần trùng; không cộng chúng thành tổng nạn nhân duy nhất.

PSI trong `memory.pressure` lại đo thời gian đình trệ, không cùng đơn vị với bộ đếm sự kiện. Giữ hai loại bằng chứng thành những dòng riêng.

## 11. Đọc kết quả bằng nhiều nguồn bằng chứng

Một mức xác nhận hợp lý gồm ba lớp:

| Lớp | Cần thấy gì? | Chưa đủ nếu chỉ có lớp này |
| --- | --- | --- |
| Cấu hình | Unit và tệp cgroup có đúng high/max/swap | Chưa biết tải đã chạm ngưỡng |
| Sự kiện | Chênh lệch bộ đếm đúng vòng đời và phạm vi | Chưa tự định danh mọi nguyên nhân kết thúc |
| Hành vi | Trạng thái, Result, journal và tác động | Một SIGKILL đơn lẻ chưa chứng minh MemoryMax gây ra |

Ví dụ với pha high:

> Đúng cgroup có high 64 MiB, max 192 MiB, swap 0. Trong cửa sổ tạo tải, high tăng, có mẫu sử dụng vượt high, chưa có bằng chứng OOM. Kết quả hỗ trợ cơ chế high đang tác động.

Ví dụ với pha max:

> Unit được tạo với max 96 MiB, swap 0, OOMPolicy=kill và không tự restart. Bộ đếm nhánh thử tăng sự kiện liên quan OOM, journal gắn OOM với cgroup thử và Result là oom-kill. Kết quả hỗ trợ kết luận giới hạn riêng đã dẫn tới OOM trong cgroup.

Không thêm “máy chủ hết RAM” nếu host vẫn còn tài nguyên. OOM trong cgroup và OOM toàn hệ thống là hai phạm vi khác nhau.

### 11.1. Phân loại các kết quả không giống kỳ vọng

| Kết quả quan sát | Nhận định cần giữ |
| --- | --- |
| Thuộc tính ghi đúng nhưng cgroup không có controller mong đợi | Chưa xác nhận giới hạn kernel; dừng tải để kiểm tra môi trường |
| Không đọc được cgroup sau khi unit thất bại nhanh | Dữ liệu trực tiếp đã mất; dùng sự kiện slice và journal nếu hợp lệ |
| `high` tăng, dịch vụ vẫn chạy | Phù hợp với ngưỡng high; cần đo hiệu năng nếu đánh giá ngân sách |
| `max` tăng, không OOM kill | Có thể đã thu hồi đủ; chưa có bằng chứng giết tiến trình |
| `Result=timeout` | Unit bị giới hạn thời gian; không ghi thành OOM |
| `Result=exit-code` và log báo tùy chọn stress-ng sai | Lỗi công cụ hoặc dòng lệnh, chưa thử được ngưỡng dự kiến |
| Có log systemd-oomd | Phân loại hành động userspace theo chính sách, xem thêm cấp cha |
| `oom_kill` tăng nhưng thiếu ngữ cảnh khác | Chưa đủ để khẳng định giới hạn của đúng unit là nguyên nhân duy nhất |

Không reset-failed, restart hoặc dọn cgroup trước khi lấy bằng chứng bạn cần. Những thao tác quản trị hợp lệ cũng có thể làm thay đổi vòng đời và khó tái dựng sự cố.

### 11.2. Không dùng biểu đồ RAM toàn host để thay kiểm tra dịch vụ

Một máy có 16 GiB RAM, còn 8 GiB khả dụng vẫn có thể có một dịch vụ chạm `MemoryMax=96M`. Giới hạn chủ đích ngăn dịch vụ vượt ngân sách riêng.

Ngược lại, dịch vụ chưa chạm max riêng vẫn có thể chịu giới hạn cha hoặc áp lực toàn máy. Phân tích cần ghi rõ cấp nào đã được kiểm tra.

## 12. Chọn ngân sách cho một dịch vụ thực tế

Phòng thực hành chứng minh cơ chế; nó không tìm mức ngân sách cho ứng dụng thật. Trước khi đặt giới hạn, cần đo những pha đại diện:

- Khởi động và làm nóng.
- Tải thông thường và cao điểm.
- Tăng worker, xử lý lô hoặc tái lập cache.
- Tác vụ bảo trì của ứng dụng.
- Thời gian có nhiều dịch vụ cùng hoạt động.

Ghi `MemoryCurrent` hoặc `memory.current` theo đúng vòng đời, thành phần trong `memory.stat`, số worker và kết quả người dùng. Nếu có `MemoryPeak`/`memory.peak` trên phiên bản hỗ trợ, dùng nó như thông tin đỉnh của phạm vi tương ứng; không giả định mọi máy đều có và không xóa đỉnh chỉ để làm số nhỏ hơn.

### 12.1. High là lựa chọn hiệu năng, max là lựa chọn rủi ro

Một cách lập chính sách:

1. Chọn high nơi cần bắt đầu kiểm soát để giữ cân bằng tài nguyên.
2. Đo xem tác động thu hồi/làm chậm có còn đạt mục tiêu dịch vụ.
3. Chọn max với khoảng dự phòng cho đỉnh hợp lệ và yêu cầu bảo vệ hệ thống.
4. Đánh giá swap được phép dùng theo độ trễ và chiến lược tài nguyên.
5. Chọn chính sách xử lý OOM và restart có thể phục hồi đúng dữ liệu.

Không đặt high bằng một tỷ lệ RAM phổ quát chỉ vì số đó dễ nhớ. Không đặt max bằng đúng RSS một PID của lúc nhàn rỗi.

### 12.2. Giới hạn không thay cho cấu hình ứng dụng

Ứng dụng có heap, cache hoặc pool worker riêng nên được cấu hình phù hợp bên trong ngân sách cgroup. Ví dụ một giới hạn heap không bao quát mọi native allocation, stack, mapping và các worker khác.

Đặt heap sát MemoryMax có thể khiến ứng dụng gặp giới hạn dù bản thân heap chưa vượt mức đã đặt. Cần dành chỗ cho các thành phần ngoài vùng ứng dụng kiểm soát trực tiếp.

Nếu dịch vụ có dữ liệu chưa ghi hoặc yêu cầu phục hồi phức tạp, OOM kill có hậu quả cần được hiểu trước. Không dùng phép thử gây OOM trên dữ liệu thật để chọn ngân sách lần đầu.

## 13. Áp dụng runtime cho một dịch vụ đang quản trị

Đoạn sau dùng `example-api.service` làm tên thay thế, không phải một dịch vụ có sẵn trên mọi Ubuntu. Chỉ dùng với unit đã xác định, có kế hoạch thay đổi và số liệu nền; không chép sang SSH hoặc dịch vụ thiết yếu.

### 13.1. Ghi trạng thái gốc

```bash
systemctl cat example-api.service
systemctl show example-api.service     -p MemoryHigh -p MemoryMax -p MemorySwapMax     -p OOMPolicy -p Restart -p Slice -p ControlGroup
```

Giữ cả nguồn cấu hình và giá trị đã nạp. Nếu có giới hạn cha, ghi các cấp liên quan.

### 13.2. Thay các thuộc tính tài nguyên hỗ trợ ở runtime

Ví dụ các số đã được chọn qua đo tải:

```bash
sudo systemctl set-property --runtime example-api.service     MemoryHigh=768M     MemoryMax=1G     MemorySwapMax=256M
```

Đọc lại `systemctl show` và các tệp cgroup. Không cần coi một lệnh thành công là xác nhận hành vi khi vượt ngưỡng; kiểm tra tải đại diện theo kế hoạch riêng.

Giảm `MemoryMax` dưới mức đang hạch toán có thể gây thu hồi hoặc OOM ngay. Vì vậy một thay đổi runtime không mặc nhiên “êm” chỉ vì chưa restart tiến trình. Đặc biệt, hoàn tác về một giới hạn cũ thấp hơn cũng có thể tác động; cần đưa tải về điều kiện phù hợp trước.

`--runtime` không phải TTL tự hết sau vài phút. Nó tồn tại trong runtime theo cơ chế manager và cấu hình, nên vẫn cần hoàn tác chủ động khi kết thúc thử nghiệm.

### 13.3. Đừng chồng nhiều nguồn thay đổi

Nếu dùng `set-property` rồi lại thêm drop-in thủ công với giá trị khác, có thể có nguồn ưu tiên cao hơn che giá trị bạn vừa sửa. Trước khi chuyển từ thử runtime sang lâu dài, kiểm tra `DropInPaths`, `systemctl cat`, thuộc tính manager và tệp cgroup.

Không tiếp tục thêm những tệp tên ngày càng “cao” khi chưa hiểu nguồn đang thắng.

## 14. Lưu cấu hình bằng drop-in có thể rà soát

Một drop-in cho dịch vụ thật có dạng:

```ini
[Service]
MemoryAccounting=yes
MemoryHigh=768M
MemoryMax=1G
MemorySwapMax=256M
```

Đây là ví dụ định dạng. OOMPolicy và Restart phải được quyết định theo mô hình phục hồi của dịch vụ; không tự thay chính sách khởi động chỉ để thêm ngân sách bộ nhớ.

### 14.1. Xem nơi sửa và giữ bản gốc

Dùng công cụ chỉnh sửa của systemd cho đúng unit:

```bash
sudo systemctl edit example-api.service
```

Trước khi thay, đọc nội dung hiện có. Nếu drop-in đã có các thiết lập khác, giữ lại chúng; không thay cả tệp bằng bốn dòng minh họa.

Khi cần một tệp riêng do quy trình quản trị chọn, tên và nguồn phải được ghi trong biên bản. Không sửa trực tiếp unit do gói cung cấp dưới `/usr/lib` hay `/lib` chỉ để đặt ngân sách cục bộ.

### 14.2. Nạp và xác nhận

```bash
sudo systemctl daemon-reload
systemctl cat example-api.service
systemctl show example-api.service     -p DropInPaths -p MemoryHigh -p MemoryMax -p MemorySwapMax
```

`daemon-reload` nạp lại định nghĩa unit, không khởi động lại tiến trình ứng dụng. Các giới hạn tài nguyên có thể tác động tới unit đang chạy; không dùng việc “chưa restart” để đảm bảo chưa có ảnh hưởng.

Để kiểm tra phía kernel, đọc đúng `ControlGroup` đang có. Nếu kế hoạch triển khai cần restart có kiểm soát để bắt đầu vòng đời mới hoặc xác nhận từ khởi động, thực hiện trong kế hoạch của dịch vụ và lấy lại mốc số liệu sau đó.

Không gây OOM dịch vụ sản xuất để làm kiểm tra sau triển khai. Có thể xác nhận cấu hình và hành vi với bản sao thử nghiệm đại diện, còn theo dõi vận hành bằng các chỉ số được phép thu thập.

## 15. Hoàn tác và dọn phòng thực hành

### 15.1. Thu bằng chứng trước

Ghi lại:

- Các giá trị giới hạn đã đọc từ manager và cgroup.
- Mốc trước/sau của từng pha.
- Trạng thái cuối và journal gắn với thời gian.
- Tình trạng host và các khác biệt môi trường.
- Dữ liệu không lấy được, thay vì điền 0.

Sau đó mới dọn.

### 15.2. Dừng đúng các unit thử

Vì đầu bài đã xác nhận đây là các tên mới dành riêng cho lần thử:

```bash
sudo systemctl stop memorylab-high.service memorylab-max.service
sudo systemctl stop memorylab-anchor.service
sudo systemctl stop memorylab.slice
```

Một transient unit hoàn thành có thể đã không còn được tìm thấy. Ghi nhận điều đó; không dùng wildcard để dừng mọi unit có chữ `memory`.

Sau khi lưu bằng chứng, có thể xóa trạng thái failed của đúng unit thử còn được giữ:

```bash
sudo systemctl reset-failed memorylab-high.service memorylab-max.service
```

Lệnh này không chữa nguyên nhân OOM; nó thay trạng thái quản lý và các bộ đếm liên quan tới việc khởi động lại theo cơ chế systemd. Không dùng trước khi bạn cần ghi lại trạng thái lỗi.

### 15.3. Bỏ thay đổi runtime của slice thử mới

Trong bài, slice được tạo mới và chỉ nhận các thuộc tính thử ở phần 7. Với đúng phạm vi đó:

```bash
sudo systemctl revert memorylab.slice
```

Có thể gặp thông báo không còn định nghĩa/override để phục hồi nếu manager đã dọn trạng thái tương ứng. Kiểm tra lại thay vì tạo thêm tệp rỗng.

`revert` có phạm vi rộng hơn việc bỏ một thuộc tính; trên unit thật có override khác, không dùng nó làm nút hoàn tác mặc định. Chỉ dùng bước này cho slice mới đã được xác nhận thuộc bài thử.

Kiểm tra:

```bash
systemctl list-units --all 'memorylab*'
systemctl cat memorylab.slice
```

Transient service tự được manager thu hồi khi không còn cần giữ; không có unit lâu dài trong `/etc` do các lệnh `systemd-run` ở bài tạo. Journal có thể vẫn còn và không cần xóa.

### 15.4. Hoàn tác dịch vụ thực tế cần giữ thay đổi khác

Nếu đã dùng runtime trên một unit thật, khôi phục đúng các giá trị gốc và nguồn cấu hình theo biên bản. Không tự đặt `infinity` cho cả ba trường nếu mức gốc không phải như vậy.

Nếu đã sửa drop-in, khôi phục đúng các dòng hoặc tệp gốc, giữ các override không thuộc lần thay đổi. Nạp lại định nghĩa, đọc thuộc tính manager, đọc cgroup và kiểm tra trạng thái ứng dụng.

Đừng xóa cả thư mục `example-api.service.d` chỉ để bỏ vài dòng bộ nhớ. Trong một thư mục có thể có nhiều chính sách độc lập.

## 16. Các tình huống để tự diễn giải

Mỗi tình huống độc lập, không cộng số liệu giữa chúng.

### Tình huống 1 — High tác động nhưng không có OOM

```text
MemoryHigh: 256 MiB
MemoryMax:  384 MiB
MemoryCurrent quan sát: 280–300 MiB
memory.events: high tăng 120; max/oom/oom_kill không tăng
Ứng dụng vẫn chạy; p95 tăng từ 180 lên 260 ms
```

Nhận định: có bằng chứng ngưỡng high gây áp lực trong cửa sổ; giá trị sử dụng trên high không tự chứng minh cấu hình sai. Cần đánh giá p95 có còn đạt mục tiêu và xem lại ngân sách, tải hoặc cấu hình ứng dụng.

Không nên “đợi OOM mới biết giới hạn hoạt động”. Mục tiêu của high thường là tác động trước ranh giới cuối.

### Tình huống 2 — OOM trong dịch vụ, host vẫn còn RAM

```text
MemoryMax: 96 MiB
MemorySwapMax: 0
Host còn khoảng 2 GiB khả dụng
Result: oom-kill
Journal: OOM gắn với đúng cgroup dịch vụ
Bộ đếm nhánh thử: oom và oom_kill tăng
```

Nhận định: bằng chứng phù hợp với giới hạn riêng của dịch vụ gây OOM. Dung lượng khả dụng của host không phủ định được sự kiện trong phạm vi cgroup.

Cần xem lại nhu cầu và ngân sách, không chỉ kết luận host cần thêm RAM.

### Tình huống 3 — Bị kết thúc nhưng chưa chứng minh OOM

```text
RuntimeMaxSec: 30s
Result: timeout
Journal: hết thời gian chạy, bắt đầu dừng unit
Không có mức tăng OOM phù hợp trong cửa sổ
```

Nhận định: lớp giới hạn thời gian đã kết thúc lượt thử. Không điền `MemoryMax verified by OOM` cho trường hợp này.

Nếu cần thử lại, trước hết kiểm tra tùy chọn tải, việc chạm trang, CPU quota, thời điểm quan sát và lớp giới hạn khác. Giữ nguyên nguyên tắc ngân sách hữu hạn.

### Tình huống 4 — Giới hạn cha mới là điểm nghẽn

```text
apps.slice: MemoryMax=1 GiB
api.service: MemoryMax=768 MiB
batch.service: MemoryMax=768 MiB
Hai dịch vụ chạy đồng thời, nhánh chịu áp lực tại slice
```

Nhận định: tổng các cấu hình con không tạo ra tài nguyên độc lập. Cần đo sử dụng và sự kiện ở các cấp liên quan để xác định áp lực; không tăng mỗi giới hạn con rồi kỳ vọng vượt qua trần cha.

## 17. Mẫu báo cáo xác nhận

```text
Môi trường:
- Ubuntu / kernel / systemd:
- Cgroup v2 và memory controller:
- Host, VM hoặc container:
- Tài nguyên và giới hạn cấp cha:

Đối tượng:
- Tên unit:
- Thời điểm bắt đầu / vòng đời:
- Slice và ControlGroup:

Chính sách dự kiến:
- MemoryHigh:
- MemoryMax:
- MemorySwapMax:
- OOMPolicy:
- Restart:
- Thời gian chạy tối đa:

Giá trị đã xác nhận:
- Thuộc tính từ systemctl show:
- memory.high / memory.max / memory.swap.max:
- Các cấp cha đã kiểm tra:

Tải thử:
- Công cụ và phiên bản:
- Số worker / số byte / thời gian:
- Thời điểm bắt đầu và kết thúc:

Bằng chứng:
- Mốc trước/sau của memory.events:
- Số liệu current/pressure nếu có:
- Result, ExecMainCode, ExecMainStatus:
- Journal của unit / kernel / oomd có liên quan:
- Điều chưa đọc được:

Kết luận:
- Đã xác nhận cấu hình:
- Đã quan sát vượt high hay chưa:
- Đã xác nhận OOM trong cgroup hay chưa:
- Phạm vi và giới hạn của kết luận:

Kết thúc:
- Unit thử đã dừng:
- Thay đổi runtime đã rút:
- Thay đổi lâu dài nếu có:
- Dữ liệu bằng chứng được giữ:
```

Không thay các mục chưa quan sát bằng dấu PASS chỉ vì lệnh tạo unit đã thành công. Một báo cáo có thể xác nhận cấu hình nhưng chưa xác nhận đủ hành vi; nêu đúng trạng thái đó là kết quả có ích.

## 18. Câu hỏi tự kiểm tra

1. Tại sao MemoryMax của một dịch vụ không phải ngân sách riêng cho mỗi worker?
2. Sử dụng vượt MemoryHigh có nhất thiết cho thấy cấu hình bị bỏ qua không?
3. `MemoryMax=96M` tương ứng bao nhiêu byte?
4. MemorySwapMax=0 có tắt swap toàn host không?
5. Vì sao tăng bộ đếm `max` chưa đủ để nói đã có tiến trình bị giết?
6. Trong mô tả bài, OOMPolicy=kill khác với Restart=no ở điểm nào?
7. Vì sao mã thoát kiểu 137 không tự xác nhận MemoryMax là nguyên nhân?
8. Cần dùng những nguồn nào để đối chiếu “đã cấu hình” với “đã áp dụng”?
9. Anchor và slice riêng giải quyết vấn đề quan sát nào?
10. Nếu mount dùng `memory_localevents`, cần thay cách hiểu nào của bộ đếm slice?
11. Một lượt có Result=timeout có thể được ghi thành lượt OOM thành công không?
12. Vì sao không cộng memory.events của slice với của dịch vụ con thành số nạn nhân duy nhất?
13. Host còn nhiều MemAvailable có loại trừ OOM trong cgroup không?
14. Giảm MemoryMax của unit đang chạy có thể gây tác động gì?
15. Set-property không có --runtime khác thế nào với có --runtime?
16. Vì sao không dùng systemctl revert mặc định cho mọi lần hoàn tác dịch vụ thật?
17. Sau daemon-reload, vì sao vẫn phải đọc lại manager và cgroup?
18. Cần giữ những dữ liệu nào trước khi restart hoặc reset-failed?

## 19. Gợi ý tự đối chiếu

1. Cgroup nhóm các tiến trình của dịch vụ và hậu duệ; chúng chia sẻ ngân sách.
2. Không. High là ngưỡng gây thu hồi/làm chậm, có thể bị vượt; xem sự kiện và tác động.
3. `96 × 1024 × 1024 = 100663296 byte`.
4. Không. Nó giới hạn swap của cgroup được áp dụng, với các ràng buộc phân cấp liên quan.
5. Kernel có thể thu hồi đủ sau khi gặp ranh giới max; cần bằng chứng OOM kill riêng.
6. OOMPolicy mô tả cách xử lý unit khi OOM kill xảy ra; Restart mô tả việc có khởi động lại sau kết quả tương ứng.
7. SIGKILL có nhiều nguồn; cần Result, sự kiện và journal cùng phạm vi/thời gian.
8. Văn bản unit/drop-in, thuộc tính manager và giá trị trong cgroup của vòng đời đang chạy.
9. Dịch vụ có thể chết và cgroup con biến mất quá nhanh; slice được giữ giúp đọc sự kiện tổng hợp trong môi trường mặc định.
10. Không mặc định coi memory.events ở slice đã tổng hợp toàn bộ hậu duệ; bổ sung dữ liệu trực tiếp và journal.
11. Không. Đó là kết quả giới hạn thời gian; chỉ ghi OOM khi có bằng chứng phù hợp.
12. Có phần sự kiện được tổng hợp lặp ở cấp cha, và các bộ đếm còn có đơn vị/ngữ nghĩa riêng.
13. Không. Giới hạn riêng có thể bị chạm trước tài nguyên toàn host.
14. Có thể gây thu hồi, làm chậm hoặc OOM nếu không hạ được mức sử dụng phù hợp.
15. Theo cơ chế được hỗ trợ, mặc định set-property còn lưu cho các lần khởi động sau; --runtime chỉ giữ trong runtime. Cả hai vẫn là thao tác thay đổi trạng thái.
16. Nó có thể rút nhiều override ngoài thay đổi bộ nhớ đang xét; cần khôi phục đúng phần đã sửa.
17. Nạp lại định nghĩa chưa thay cho bằng chứng đúng giá trị hữu hiệu ở cấp kernel và phạm vi đang chạy.
18. Thời gian/vòng đời, đường dẫn, giới hạn, bộ đếm trước/sau, trạng thái kết quả và journal liên quan.

## 20. Tiêu chí hoàn thành và tài liệu tra cứu

Bạn hoàn thành bài khi có thể:

- Phân biệt phạm vi dịch vụ với một PID và hiểu giới hạn phân cấp.
- Giải thích khác biệt giữa high, max, swap max, OOMPolicy và Restart.
- Đọc thuộc tính systemd và tệp kernel của đúng cgroup.
- Tạo tải thử hữu hạn trong unit đã được giới hạn ngay từ đầu.
- Xác nhận hành vi high và OOM bằng chứng, đồng thời nhận ra lượt chưa đạt mục đích.
- Phân biệt OOM trong cgroup, OOM toàn máy, systemd-oomd và timeout.
- Thu bằng chứng trước khi thay vòng đời, rồi dọn đúng unit thử.
- Áp dụng và hoàn tác ngân sách thực tế mà giữ các cấu hình khác.

Tra cứu theo phiên bản của máy:

- [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html): ánh xạ các thiết lập tài nguyên.
- [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): kiểu dịch vụ, OOMPolicy, Restart và thời gian chạy.
- [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html): transient service và các tùy chọn tạo unit.
- [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html): đọc thuộc tính, set-property, nạp định nghĩa và hoàn tác.
- [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): môi trường thực thi và DynamicUser.
- [Kernel: cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): hạch toán, phân cấp và sự kiện bộ nhớ.
- [systemd-oomd](https://www.freedesktop.org/software/systemd/man/latest/systemd-oomd.service.html): hành động OOM từ userspace.
- [stress-ng 0.17.06](https://raw.githubusercontent.com/ColinIanKing/stress-ng/V0.17.06/stress-ng.1): tùy chọn tạo tải hữu hạn của ví dụ.

Các trang systemd “latest” có thể mô tả tính năng mới hơn phiên bản trên Ubuntu của bạn. Dùng `man systemd.resource-control`, `man systemd.service` và `man systemd-run` tại máy để xác minh tùy chọn; thiếu hỗ trợ là lý do dừng phép thử tương ứng, không phải lý do bỏ lớp giới hạn.
