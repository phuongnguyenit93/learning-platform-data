# Đọc cpu.stat và cpu.max để nhận ra dịch vụ bị giới hạn CPU dù máy còn nhàn

Một dịch vụ có thể xử lý chậm trong khi biểu đồ toàn máy chỉ dùng một phần nhỏ CPU. Không thể từ đó kết luận CPU không liên quan. Linux có thể giới hạn thời gian CPU của nhóm tiến trình chứa dịch vụ; khi hết ngân sách, nhóm phải chờ dù những CPU khác chưa bận.

Bài học tập trung vào cgroup v2 trên Ubuntu, dùng `cpu.max` để đọc cấu hình bandwidth và `cpu.stat` để xem mức sử dụng cùng dấu hiệu throttling. Mục tiêu là xây dựng kết luận từ đúng cgroup, đúng đơn vị và đúng khoảng thời gian.

Các tên dịch vụ, đường dẫn và số liệu trong tình huống là giả định. Các bước chẩn đoán cơ bản chỉ đọc. Nhánh tạo tải cuối bài là tùy chọn trên môi trường thực hành của bạn, với unit riêng và thời gian chạy hữu hạn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao CPU nhàn toàn máy không loại trừ giới hạn CPU của dịch vụ.
- Đọc quota và period trong `cpu.max`.
- Quy đổi quota thành lượng CPU logic tương đương.
- Phân biệt CPU time với thời gian trôi thực tế.
- Tính delta của các bộ đếm `cpu.stat`.
- Đọc tỷ lệ kỳ bị throttle mà không nhầm thành tỷ lệ thời gian hoặc request thất bại.
- Kiểm tra quota ở các cgroup cha.
- Phân biệt quota với CPU weight, cpuset, affinity và những nút thắt khác.
- Ghi lại bằng chứng đủ để đề xuất một thay đổi có thể kiểm chứng.

## 1. CPU nhàn trên host khác CPU mà dịch vụ được phép dùng

Giả sử máy có 8 CPU logic. Một dịch vụ được cấp bandwidth tương đương 0,5 CPU logic và luôn có việc để làm.

Trong một khoảng đủ dài, nó có thể dùng xấp xỉ:

```text
0,5 CPU-second trong mỗi 1 giây trôi thực tế
```

Nếu ngoài dịch vụ này không có tải đáng kể, phần sử dụng quy đổi trên tổng công suất thời gian của 8 CPU logic chỉ là:

```text
0,5 / 8 × 100% = 6,25%
```

Máy trông rất nhàn, trong khi dịch vụ đã tiêu thụ gần hết ngân sách được cấp.

Điểm cần giữ rõ:

| Góc nhìn | Câu hỏi |
|---|---|
| Toàn host | Tất cả CPU đang bận đến mức nào? |
| Từng CPU hoặc tập CPU được phép | Có CPU cụ thể bị bận trong khi CPU khác nhàn không? |
| Cgroup dịch vụ | Nhóm được cấp bao nhiêu bandwidth và đã dùng đến đâu? |
| Ứng dụng | Có công việc runnable, tiến độ và độ trễ như thế nào? |

Một kết luận đúng cần nối những góc nhìn này trong cùng khoảng thời gian.

### Throttling theo quota là hành vi chính sách

Ở đây, **CPU throttling** là việc nhóm tiến trình bị hạn chế chạy do cơ chế CPU bandwidth của cgroup.

Nó khác giảm tần số do nhiệt độ hoặc điện năng của phần cứng. Cùng từ “throttle” có thể được dùng ở nhiều tầng, nhưng `nr_throttled` trong bài không phải bộ đếm nhiệt độ CPU.

Khi một dịch vụ dùng hết quota, máy không tự bỏ giới hạn chỉ vì còn tài nguyên rảnh. Giới hạn là một phần của chính sách phân bổ.

## 2. Cgroup v2 và phạm vi đang đo

Cgroup tổ chức tiến trình thành một cây. Các controller phân phối và giới hạn tài nguyên theo cây đó.

Một mô hình giả định:

```text
/sys/fs/cgroup
      |
      +--- app.slice
              |
              +--- report-worker.service
              |          |
              |          +--- nhóm worker con
              |
              +--- index-worker.service
```

Dịch vụ có thể gồm nhiều tiến trình hoặc nhiều luồng cùng dùng ngân sách của nhóm. Không đọc quota của cả dịch vụ rồi hiểu thành quota riêng cho từng PID.

Giới hạn ở cgroup cha còn tác động đến các nhánh bên dưới. Một cgroup con không thể dùng cấu hình của nó để vượt qua giới hạn từ phía trên. [cgroups(7)](https://man7.org/linux/man-pages/man7/cgroups.7.html)

### Bài hướng đến dịch vụ chạy với cơ chế lập lịch thông thường

Các ví dụ quota trong bài hướng tới những tác vụ thuộc fair-class scheduler. Không suy nguyên xi sang tác vụ realtime hoặc scheduler tùy biến: phạm vi điều khiển và thống kê có thể khác.

Đặc biệt, các trường thời gian sử dụng và các trường thống kê bandwidth không nhất thiết có cùng phạm vi scheduler. Khi số liệu mâu thuẫn với mô hình thông thường, cần xác nhận chính sách lập lịch bên cạnh quota.

### Xác nhận cgroup v2 trước khi đọc

Một lệnh quan sát mount:

```bash
findmnt -t cgroup2 -o TARGET,FSTYPE,FSROOT
```

Trên một host Ubuntu dùng unified hierarchy theo bố cục thông dụng, mount cgroup v2 nằm tại `/sys/fs/cgroup`. Nhưng phải xem kết quả thực tế, nhất là khi ở trong container hoặc môi trường có mount riêng.

Không dùng cú pháp cgroup v1 để giải thích tệp v2:

| Cgroup v2 trong bài | Không đồng nhất với cách đọc cgroup v1 |
|---|---|
| `cpu.max` chứa quota và period | V1 dùng các tệp quota/period riêng |
| `usage_usec` | Không tự đổi tên từ mọi bộ đếm CPU v1 |
| `throttled_usec` | Đơn vị khác trường `throttled_time` tính nanosecond ở giao diện v1 |

Nhầm microsecond với nanosecond tạo sai số một nghìn lần.

## 3. Tìm đúng cgroup của dịch vụ

Với một system service giả định:

```bash
systemctl show report-worker.service \
  -p ActiveState -p SubState -p MainPID -p ControlGroup -p InvocationID
```

Cần ghi nhận:

| Thuộc tính | Mục đích |
|---|---|
| `ActiveState` và `SubState` | Biết trạng thái unit lúc quan sát |
| `MainPID` | Đối chiếu tiến trình chính hiện tại |
| `ControlGroup` | Đường dẫn cgroup mà manager báo cáo |
| `InvocationID` | Phân biệt các lần thực thi của dịch vụ khi có hỗ trợ |

PID và thời điểm bắt đầu cũng là bằng chứng hữu ích:

```bash
ps -p "$target_pid" -o pid,ppid,user,lstart,stat,comm
cat "/proc/$target_pid/cgroup"
```

`target_pid` phải là PID dương thực tế đã xác minh. Không dùng PID 0 hoặc số trong ví dụ làm giá trị mặc định.

Ở unified hierarchy, một dòng có thể có dạng:

```text
0::/app.slice/report-worker.service
```

Đây là dữ liệu minh họa. Với cấu trúc mount host thông dụng, đường dẫn cgroup tương ứng có thể là:

```text
/sys/fs/cgroup/app.slice/report-worker.service
```

Nếu tiến trình chính nằm trong nhóm con, cgroup của unit và cgroup của một PID không nhất thiết là cùng mức. Hãy chọn mức phù hợp với câu hỏi: cả dịch vụ hay một nhóm worker cụ thể.

### Ghép đường dẫn có điều kiện

Trong shell trên host có bố cục đã xác nhận:

```bash
unit='report-worker.service'
cg_rel=$(systemctl show "$unit" -p ControlGroup --value)
cg_dir="/sys/fs/cgroup$cg_rel"
```

Trước khi dùng `cg_dir`:

- `cg_rel` phải không rỗng.
- Nó phải là đường dẫn đúng unit đang quan sát.
- Nó không được bị hiểu nhầm thành `/` khi bạn định xem một dịch vụ con.
- Mount và góc nhìn namespace phải phù hợp cách ghép.
- Các tệp cần đọc phải thực sự tồn tại và đọc được.

Một phép kiểm tra đọc đơn giản:

```bash
if [ -n "$cg_rel" ] && [ "$cg_rel" != "/" ] &&
   [ -r "$cg_dir/cpu.max" ] && [ -r "$cg_dir/cpu.stat" ]; then
    printf 'Cgroup dang xem: %s\n' "$cg_dir"
else
    printf 'Can xac minh lai duong dan, trang thai unit va controller\n' >&2
fi
```

Nếu kiểm tra không đạt, dừng các bước đọc dựa vào biến đó và xác định nguyên nhân. Một `ControlGroup` rỗng không phải lời mời chuyển sang đo toàn host.

### Cgroup namespace giới hạn góc nhìn

Trong container, đường dẫn dưới `/proc/PID/cgroup` có thể được trình bày tương đối với cgroup namespace. Một số ancestor có thể không nhìn thấy từ bên trong.

Vì vậy, không ghép cơ học đường dẫn từ một góc nhìn vào mount của góc nhìn khác. Nếu cần điều tra giới hạn phía host hoặc orchestrator, lấy dữ kiện từ nơi quản lý có thể thấy các mức đó.

## 4. Đọc cpu.max như một ngân sách thời gian

Tệp `cpu.max` có dạng:

```text
QUOTA PERIOD
```

Đơn vị của hai giá trị số là microsecond, ký hiệu µs.

Ví dụ:

```text
50000 100000
```

Nghĩa là nhóm được cấp ngân sách 50.000 µs CPU trong chu kỳ 100.000 µs, tức 50 ms CPU trong mỗi chu kỳ 100 ms theo cơ chế bandwidth.

Tỷ lệ quy đổi:

```text
CPU tương đương = QUOTA / PERIOD
                = 50000 / 100000
                = 0,5
```

Đây là lượng CPU time tương đương 0,5 CPU logic. Nó không có nghĩa nhóm chỉ được chạy trên “nửa một core” theo nghĩa một phần phần cứng cố định.

Cú pháp và phạm vi của giao diện được mô tả trong [CPU Interface Files của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu-interface-files).

### Một số ví dụ

| cpu.max | Tỷ lệ bandwidth | Cách đọc |
|---|---:|---|
| `25000 100000` | 0,25 CPU | 25 ms CPU mỗi chu kỳ 100 ms |
| `50000 100000` | 0,5 CPU | 50 ms CPU mỗi chu kỳ 100 ms |
| `100000 100000` | 1 CPU | 100 ms CPU mỗi chu kỳ 100 ms |
| `200000 100000` | 2 CPU | 200 ms CPU tổng cộng mỗi chu kỳ 100 ms |
| `10000 20000` | 0,5 CPU | Cùng tỷ lệ 0,5 nhưng chu kỳ 20 ms |
| `max 100000` | Không đặt quota ở mức này | Vẫn phải kiểm tra ancestor và những ràng buộc khác |

Quota có thể lớn hơn period vì CPU time được cộng qua nhiều CPU chạy song song. Hai luồng chạy trên hai CPU trong 100 ms tạo khoảng 200 ms CPU time.

### max không có nghĩa chắc chắn không bị giới hạn ở đâu cả

Nếu cgroup con có:

```text
max 100000
```

nhưng cgroup cha có:

```text
100000 100000
```

thì toàn nhánh dưới cha vẫn phải chia ngân sách tương đương 1 CPU. Con không có quota riêng ở mức đó, nhưng vẫn có thể bị ảnh hưởng khi cha hết ngân sách.

Ngoài quota, cpuset, affinity, số CPU online, cạnh tranh và đặc điểm ứng dụng còn giới hạn khả năng sử dụng thực tế.

### Quota không phải phần tài nguyên được bảo đảm

Tỷ lệ 2 CPU không bảo đảm dịch vụ luôn nhận được 2 CPU:

- Chương trình có thể chỉ có một luồng runnable.
- Nó có thể đang chờ I/O hoặc khóa.
- Tập CPU được phép có thể nhỏ hơn.
- Những workload khác có thể cạnh tranh.
- Ancestor có thể có ngân sách chung chặt hơn.

`cpu.max` là trần bandwidth theo cơ chế tương ứng, không phải một cam kết cấp phát hay một đo lường nhu cầu.

## 5. CPU time cộng dồn khác thời gian trôi thực tế

Giả sử hai luồng cùng chạy trong 0,5 giây trên hai CPU:

```text
Thời gian trôi: khoảng 0,5 giây
CPU time cộng: khoảng 1 giây
```

Đó là lý do `usage_usec` có thể tăng hơn 1.000.000 trong mỗi giây quan sát nếu nhóm dùng nhiều CPU.

Công thức cần dùng:

```text
CPU tương đương đã sử dụng trung bình
    = delta_usage_usec / (delta_wall_seconds × 1.000.000)
```

Ví dụ một cgroup dùng 20.000.000 µs trong 10 giây:

```text
20.000.000 / (10 × 1.000.000) = 2 CPU
```

Nếu biểu diễn theo quy ước 100% là một CPU logic, đó là 200%. Nếu biểu diễn trên tổng 8 CPU logic thì là 25%.

Cả hai cách biểu diễn có thể mô tả cùng dữ liệu. Khi so với `top` hoặc một dashboard, phải biết công cụ đang chuẩn hóa phần trăm theo cách nào.

### Không đổi “CPU tương đương” thành hiệu năng phần cứng cố định

Thời gian lập lịch trên một CPU logic không trực tiếp bằng số phép tính cố định. SMT, tần số, kiến trúc, cache và workload ảnh hưởng lượng công việc thực hiện trong thời gian đó.

Trong bài, đơn vị CPU tương đương phục vụ tính ngân sách thời gian. Nó không khẳng định một workload trên máy này có thông lượng giống máy khác.

## 6. Đọc các trường trong cpu.stat

Ví dụ giả định:

```text
usage_usec 12000000
user_usec 10000000
system_usec 2000000
nr_periods 240
nr_throttled 100
throttled_usec 8000000
nr_bursts 0
burst_usec 0
```

Đây là những bộ đếm tích lũy trong vòng đời đối tượng được thống kê, không phải giá trị tức thời theo giây.

| Trường | Ý nghĩa sử dụng trong chẩn đoán |
|---|---|
| `usage_usec` | CPU time tổng đã dùng, theo microsecond |
| `user_usec` | Phần thời gian user mode |
| `system_usec` | Phần thời gian kernel mode |
| `nr_periods` | Số kỳ thực thi cơ chế bandwidth được ghi nhận |
| `nr_throttled` | Số lần/kỳ bị giới hạn bởi cơ chế bandwidth được ghi nhận |
| `throttled_usec` | Thời gian throttling tích lũy theo cách hạch toán của bộ lập lịch |
| `nr_bursts`, `burst_usec` | Thống kê burst khi giao diện/kernel có hỗ trợ |

Không giả định mọi phiên bản kernel hiển thị cùng toàn bộ trường. Đọc theo tên trường, không viết bộ phân tích chỉ dựa vào vị trí dòng.

### Phạm vi các trường không hoàn toàn giống nhau

Theo tài liệu kernel, các trường thời gian sử dụng cơ bản tính cả tiến trình trong cgroup và các cgroup hậu duệ.

Những thống kê bandwidth của `cpu.stat` phản ánh giới hạn riêng tại cgroup đó; chúng không tự cộng mọi lần throttling kế thừa từ ancestor. Do đó, số `nr_throttled` ở leaf không tăng không đủ loại trừ việc cha đang giới hạn nhánh.

Một số kernel có `cpu.stat.local` với thông tin throttling bổ sung của runqueue cục bộ, có thể bao gồm ảnh hưởng kế thừa. Nếu có dùng, phải đối chiếu tài liệu đúng kernel; tệp này không thay cho việc xác định quota ở ancestor.

### Giá trị lớn từ lâu không chứng minh sự cố đang diễn ra

Một bộ đếm `nr_throttled` bằng 80.000 có thể tích lũy từ nhiều ngày trước. Trong 10 giây vừa xảy ra sự cố, nó có thể không tăng.

Ngược lại, số tuyệt đối nhỏ nhưng tăng đều trong một dịch vụ vừa khởi động có thể rất đáng chú ý.

Cần lấy ít nhất hai mẫu và tính delta trong khoảng trùng với hiện tượng cần chẩn đoán.

## 7. Lấy hai mẫu trong cùng một khoảng quan sát

Sau khi xác minh đúng `cg_dir`, có thể lấy mẫu chỉ đọc:

```bash
printf 'T0 uptime_seconds='
awk '{print $1}' /proc/uptime
cat "$cg_dir/cpu.max"
cat "$cg_dir/cpu.stat"

sleep 10

printf 'T1 uptime_seconds='
awk '{print $1}' /proc/uptime
cat "$cg_dir/cpu.max"
cat "$cg_dir/cpu.stat"
```

Trường đầu của `/proc/uptime` giúp ghi thời gian từ boot để đối chiếu khoảng lấy mẫu. Không mặc định `sleep 10` làm hai lần đọc cách nhau đúng tuyệt đối 10 giây; có thêm chi phí lệnh và trì hoãn lập lịch.

Trong chẩn đoán cần chính xác hơn, dùng bộ thu thập có timestamp phù hợp và lưu cả thời điểm các mẫu. Các tệp cũng không được đọc trong một giao dịch nguyên tử, nên luôn có một độ lệch nhỏ giữa cấu hình, thống kê và timestamp.

### Ghi lại danh tính và cấu hình trước/sau

Lấy lại thông tin unit:

```bash
systemctl show "$unit" -p ControlGroup -p MainPID -p InvocationID
```

So với dữ kiện ban đầu. Kiểm tra:

- Có restart hoặc thay lần thực thi không?
- Cgroup có bị xóa rồi tạo lại cùng tên không?
- Quota hoặc period có đổi trong khoảng đo không?
- Tiến trình có bị chuyển sang cgroup khác không?
- Mẫu có thuộc đúng cùng phạm vi không?

Một đường dẫn giống nhau không chứng minh vẫn là cùng đối tượng cgroup. Nếu có thay đổi vòng đời, tách khoảng quan sát thay vì tính delta như thể liên tục.

### Bộ đếm giảm hoặc thiếu cần được xử lý như dữ liệu không hợp lệ

Công thức delta:

```text
delta_X = X_T1 - X_T0
```

Nếu kết quả âm, có thể do reset, cgroup được tạo lại hoặc nhầm phạm vi. Không biến số âm thành 0 để tiếp tục tính như không có gì xảy ra.

Nếu trường không có, không coi nó bằng 0. “Không được cung cấp” khác “có trường và giá trị không tăng”.

Nếu `delta_nr_periods = 0`, không tính phép chia tỷ lệ throttling. Cũng không kết luận không có CPU controller chỉ từ dữ kiện đó: bộ đếm kỳ không nhất thiết tăng như một đồng hồ chạy liên tục khi nhóm không có hoạt động phù hợp.

## 8. Ví dụ hoàn chỉnh: máy nhàn nhưng dịch vụ chạm quota

Dữ kiện giả định:

- Host có 8 CPU logic.
- Dịch vụ có nhiều worker thuộc fair-class và có công việc cần xử lý.
- Đang xem đúng cgroup dịch vụ, cùng lần chạy.
- Khoảng giữa hai mẫu là đúng 10 giây trong bài tập.
- `cpu.max` giữ nguyên `50000 100000`.
- Không có cấu hình burst được bật cho tình huống.
- Các thông tin tiến độ và độ trễ được lấy trong cùng khoảng.

Hai mẫu:

| Trường | T0 | T1 | Delta |
|---|---:|---:|---:|
| `usage_usec` | 12.000.000 | 17.000.000 | 5.000.000 |
| `user_usec` | 10.000.000 | 14.000.000 | 4.000.000 |
| `system_usec` | 2.000.000 | 3.000.000 | 1.000.000 |
| `nr_periods` | 240 | 340 | 100 |
| `nr_throttled` | 100 | 195 | 95 |
| `throttled_usec` | 8.000.000 | 20.000.000 | 12.000.000 |

### Bước 1: đổi quota thành CPU tương đương

```text
C_quota = 50000 / 100000 = 0,5 CPU
```

### Bước 2: tính CPU đã dùng trung bình

```text
C_used = 5.000.000 / (10 × 1.000.000)
       = 0,5 CPU
```

Dịch vụ dùng khoảng 0,5 CPU trung bình trong cửa sổ đo.

### Bước 3: so với ngân sách ở mức đang xem

```text
Mức dùng tương đối với quota
    = C_used / C_quota
    = 0,5 / 0,5
    = 1, tức khoảng 100%
```

Phép so này có ý nghĩa khi quota không đổi và phạm vi thống kê phù hợp giả định. Nó không có nghĩa toàn máy dùng 100% CPU.

Trong các khoảng rất ngắn, cách căn chu kỳ, sai lệch lấy mẫu và các chi tiết hạch toán hoặc burst có thể làm tỷ lệ dao động. Không dùng một mẫu cực ngắn để bác bỏ toàn bộ mô hình nếu hơi vượt 100%.

### Bước 4: tính tỷ lệ kỳ bị throttle

```text
R_period = delta_nr_throttled / delta_nr_periods
         = 95 / 100
         = 95%
```

Đây là tỷ lệ dựa trên số kỳ/lần enforcement được thống kê. Nó cho thấy throttling xuất hiện thường xuyên trong các kỳ được ghi nhận của cửa sổ này.

Nó không có nghĩa:

- 95% request thất bại.
- 95% thời gian thực dịch vụ không chạy.
- 95% công suất host đã dùng.
- Tăng quota 95% sẽ chắc chắn hết chậm.

Tỷ lệ kỳ giúp nhận biết tần suất gặp giới hạn. Mức ảnh hưởng đến ứng dụng còn phụ thuộc thời điểm, độ dài các lần chờ, song song và cấu trúc request.

### Bước 5: diễn giải throttled_usec đúng mức

Delta là 12.000.000 µs, tương đương 12 giây thời gian throttling được hạch toán.

Vì hạch toán có thể cộng đóng góp từ nhiều runqueue trên các CPU, giá trị này có thể lớn hơn 10 giây trôi thực tế. Nó không phải một đồng hồ end-to-end duy nhất của dịch vụ và không có nghĩa một request đã chờ đúng 12 giây.

Không lấy:

```text
12 giây / 10 giây = 120%
```

rồi đặt nhãn “phần trăm request bị throttle” hoặc “phần trăm thời gian dịch vụ ngừng”. Phép chia đó thiếu diễn giải phù hợp với cách thống kê.

### Bước 6: đối chiếu với toàn host

Dịch vụ dùng 0,5 CPU trên máy 8 CPU logic:

```text
0,5 / 8 × 100% = 6,25% tổng thời gian CPU của host
```

Ngay cả khi những workload khác ít hoạt động, máy vẫn có thể nhàn nhiều. Điều này tương thích với việc nhóm dịch vụ liên tục chạm quota.

### Kết luận được dữ liệu hỗ trợ

Trong cửa sổ 10 giây, nhóm dùng xấp xỉ trần bandwidth 0,5 CPU ở mức đang xem và có throttling thường xuyên. Nếu độ trễ hoặc hàng đợi cũng tăng cùng thời điểm, quota là một ứng viên nguyên nhân có bằng chứng đáng kể.

Chưa đủ để khẳng định đó là nguyên nhân duy nhất hoặc tính chính xác bao nhiêu quota cần tăng. Cần nối thêm với nhu cầu công việc, ancestor và những ràng buộc khác.

## 9. Vì sao nhiều worker có thể hết quota rất sớm?

Quota là ngân sách chung của nhóm, không phải một bộ đếm riêng cho mỗi worker.

Giả sử lý tưởng:

- `cpu.max = 50000 100000`.
- Có 4 worker runnable.
- Có đủ 4 CPU cho chúng chạy đồng thời.
- Bỏ qua chi phí và các chi tiết lập lịch để minh họa.

Nếu cả bốn cùng chạy:

```text
4 CPU × 12,5 ms = 50 ms CPU time
```

Nhóm có thể tiêu thụ gần hết ngân sách trong khoảng 12,5 ms trôi thực tế. Sau đó nó có thể phải chờ ngân sách được bổ sung cho chu kỳ tiếp theo.

Sơ đồ giản lược:

```text
Một chu kỳ 100 ms
|-- khoảng chạy song song --|----------- chờ quota -----------|
0                        12,5                              100
```

Đây là mô hình giải thích, không phải lịch chạy chính xác mà mọi kernel phải tạo ra. Phân phối runtime theo CPU, độ trễ timer, mức runnable và các ràng buộc khác làm hành vi thật khác đi.

Cơ chế bandwidth và hiện tượng hết ngân sách trong một chu kỳ được mô tả trong [CFS Bandwidth Control](https://docs.kernel.org/scheduler/sched-bwc.html).

### Thêm worker không tự thêm bandwidth

Nếu giữ cùng quota:

- Nhiều worker hơn có thể tiêu thụ ngân sách sớm hơn.
- Độ trễ do đợi chu kỳ có thể rõ hơn ở tải dồn.
- Thông lượng không tự tăng tương ứng số worker.
- Chi phí chuyển ngữ cảnh và cạnh tranh cache hoặc khóa có thể tăng.

Giảm song song có thể làm cách tiêu thụ ngân sách đều hơn trong một số workload, nhưng không tự tăng tổng CPU time được cấp.

### Cùng tỷ lệ, khác period

Hai cấu hình:

```text
50000 100000
10000 20000
```

đều tương đương 0,5 CPU về tỷ lệ. Nhưng chúng chia ngân sách theo chu kỳ khác nhau, nên hành vi trễ ở tải bùng có thể khác.

Không thay period chỉ từ một tỷ lệ throttling cao. Đó là thay đổi chính sách cần xem đặc điểm workload, chi phí lập lịch và kết quả đo trước/sau.

## 10. Kiểm tra ancestor: leaf max vẫn có thể bị chặn

Xét cây giả định:

```text
app.slice
  cpu.max = 100000 100000
      |
      +--- report-worker.service
      |      cpu.max = max 100000
      |
      +--- index-worker.service
             cpu.max = max 100000
```

Cả hai dịch vụ không có quota riêng ở leaf. Nhưng tổng nhánh dưới `app.slice` chịu ngân sách tương đương 1 CPU.

Khi nhánh cha hết ngân sách, tiến trình con có thể phải chờ dù leaf còn không đặt giới hạn riêng.

Nếu chỉ đọc:

```text
report-worker.service/cpu.max
    max 100000
```

rồi kết luận “không có giới hạn CPU”, bạn bỏ sót phần quan trọng của cây.

### Cần lấy mẫu ở từng mức có thể giới hạn

Trong bố cục host của ví dụ, có thể đọc:

```bash
cat /sys/fs/cgroup/app.slice/cpu.max
cat /sys/fs/cgroup/app.slice/cpu.stat
```

Sau khoảng quan sát, đọc lại cùng mức để tính delta. Làm tương tự với ancestor khác nhìn thấy trong cây, cho đến ranh giới phù hợp của môi trường.

Không mặc định đường dẫn `app.slice` trong bài tồn tại trên máy của bạn; lấy đúng đường dẫn ancestor từ cấu trúc thực tế.

### Số liệu leaf và parent có phạm vi khác nhau

- CPU usage ở parent có thể bao gồm nhiều dịch vụ con.
- Quota ở parent là ngân sách chung cho cả nhánh.
- Thống kê bandwidth tại parent hỗ trợ phát hiện giới hạn chính parent gây ra.
- Thống kê bandwidth riêng ở leaf không tự chứa mọi lần throttle do parent.
- Tăng quota ở leaf chưa chắc có tác dụng nếu parent vẫn là nút thắt.

Khi parent bị giới hạn, cũng cần xem những sibling nào đang tiêu thụ ngân sách chung. Không quy mọi mức dùng ở parent cho riêng dịch vụ đang báo chậm.

### Không cộng CPU usage của cha và con như các workload độc lập

Nếu số usage của parent đã bao gồm con, cộng thêm usage của con vào tổng parent sẽ đếm lặp.

Hãy giữ cấu trúc cây khi phân tích:

```text
Parent: ngân sách và mức dùng toàn nhánh
    |
    +--- Child A: phần dùng của A
    +--- Child B: phần dùng của B
```

Việc tách nhóm giúp tìm nơi tiêu thụ, không tạo thêm CPU time so với tổng đã hạch toán ở phía trên.

## 11. Quota khác weight, cpuset và giới hạn của ứng dụng

| Cơ chế hoặc tình trạng | Câu hỏi chính | Khác quota ở điểm nào? |
|---|---|---|
| `cpu.max` | Trần CPU time trong chu kỳ là bao nhiêu? | Có thể chặn nhóm khi hết ngân sách |
| `cpu.weight` | Chia CPU giữa các sibling cạnh tranh theo tỷ lệ nào? | Là trọng số tương đối, không tự là một trần cố định |
| Cpuset | Nhóm được phép chạy trên những CPU nào? | Giới hạn tập CPU, không phải quota time theo chu kỳ |
| Affinity | Một tiến trình hoặc luồng được chạy ở đâu? | Có thể thu hẹp thêm tập CPU thực tế |
| Ít luồng runnable | Ứng dụng có đủ song song không? | Có quota lớn vẫn chưa chắc dùng được |
| Chờ I/O hoặc khóa | Công việc có đang cần CPU để tiếp tục không? | Độ trễ có thể đến từ chờ tài nguyên khác |
| Giới hạn ở host/hypervisor | Máy ảo có thực sự nhận được CPU không? | Có thể không thấy toàn bộ nguyên nhân từ guest |

### cpu.weight không phải một tỷ lệ phần trăm CPU cố định

Một weight lớn hơn giúp thay đổi tương quan phân phối khi các nhóm liên quan cùng cạnh tranh. Nó không có nghĩa “weight 200 tương đương quota 200%”.

Nếu không có quota cứng và không có workload cạnh tranh trong phạm vi liên quan, một nhóm không bị chặn ở một phần CPU cố định chỉ vì có weight nhỏ.

Ngược lại, tăng weight không làm nhóm vượt một quota vẫn còn hiệu lực.

### Host nhàn nhưng tập CPU được phép có thể bận

Nếu dịch vụ chỉ được chạy trên một CPU đang bận, những CPU khác rảnh chưa chắc giúp nó.

Có thể đọc tập cpuset hiệu lực khi giao diện hiện diện:

```bash
cat "$cg_dir/cpuset.cpus.effective"
```

Với một PID đã xác minh, trường sau hỗ trợ xem affinity của đối tượng được quan sát:

```bash
awk '/^Cpus_allowed_list:/ {print}' "/proc/$target_pid/status"
```

Trong chương trình nhiều luồng, affinity có thể khác giữa các luồng. Không coi một trường của main thread là bằng chứng đã xem toàn bộ mọi worker.

Nếu quota không bị chạm trong khoảng đo nhưng độ trễ còn cao, phải tiếp tục xem cạnh tranh trên CPU được phép, tính song song và các nút thắt khác.

### PSI CPU có thể bổ sung, không thay phép xác định nguyên nhân

Nếu có:

```bash
cat "$cg_dir/cpu.pressure"
```

Thông tin pressure giúp đặt câu hỏi về thời gian các công việc chờ CPU trong phạm vi tương ứng. Nó không tự chỉ ra “chờ vì quota” hay “chờ vì workload khác”.

Kết hợp pressure với quota, delta throttling, tập CPU và trạng thái ứng dụng thay vì dùng một chỉ số đơn độc.

## 12. Nối cấu hình systemd với cpu.max

Với systemd trên unified hierarchy, `CPUQuota=` biểu diễn phần trăm so với thời gian của **một CPU**. Nó không lấy tổng CPU host làm 100%.

Ví dụ ý nghĩa cấu hình:

| Cấu hình | Bandwidth tương đương |
|---|---:|
| `CPUQuota=50%` | 0,5 CPU |
| `CPUQuota=100%` | 1 CPU |
| `CPUQuota=200%` | 2 CPU |

`CPUQuotaPeriodSec=` điều khiển period, còn `CPUWeight=` điều khiển trọng số tương đối. Những cài đặt này có vai trò khác nhau. [systemd.resource-control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)

Có thể xem cấu hình và thuộc tính liên quan:

```bash
systemctl cat "$unit"
systemctl show "$unit" \
  -p CPUQuotaPerSecUSec -p CPUQuotaPeriodUSec \
  -p CPUWeight -p AllowedCPUs -p EffectiveCPUs
```

Thuộc tính hiển thị và mức hỗ trợ có thể phụ thuộc phiên bản. Đọc `cpu.max` của cgroup đang hoạt động giúp đối chiếu cấu hình với giá trị kernel thấy tại mức đó.

Cần xem cả slice cha, drop-in và cấu hình quản lý ở tầng trên. Một dòng trong tệp chính không phải lúc nào cũng là toàn bộ cấu hình có hiệu lực.

### Đổi ở nguồn quản lý phù hợp

Khi systemd hoặc một orchestrator quản lý cgroup, không ghi đè trực tiếp `cpu.max` để sửa nhanh mà bỏ qua nguồn cấu hình. Giá trị có thể bị manager đặt lại và lần thay đổi không được ghi nhận đúng trong cấu hình vận hành.

Trước khi đề xuất thay đổi:

1. Xác định quota đang có là chủ đích hay sai cấu hình.
2. Xem ngân sách chung và ảnh hưởng đến sibling.
3. Đối chiếu nhu cầu CPU với độ trễ hoặc thông lượng.
4. Chọn thay đổi ở tầng thực sự gây giới hạn.
5. Đo lại cùng các loại bằng chứng sau thay đổi.

Nếu quota phải được giữ nguyên vì chính sách, có thể cần điều chỉnh mức song song, phân phối công việc hoặc nhu cầu tài nguyên của ứng dụng. Các phương án có những đánh đổi riêng về thông lượng và độ trễ.

## 13. Thực hành đọc trên một dịch vụ được phép quan sát

Bạn không cần tạo tải để luyện quy trình lấy mẫu. Có thể chọn một dịch vụ thực tế mà mình có quyền đọc thông tin, rồi ghi lại kết quả đúng như quan sát.

Trình tự:

1. Xác nhận cgroup v2 và mount.
2. Lấy `ControlGroup`, trạng thái và định danh lần chạy.
3. Xác minh đường dẫn cgroup.
4. Đọc `cpu.max` và các trường `cpu.stat` có mặt.
5. Lấy mẫu thứ hai sau một khoảng đủ dài.
6. Đối chiếu vòng đời, quota và phạm vi vẫn liên tục.
7. Tính CPU tương đương và các delta.
8. Lặp ở ancestor có thể giới hạn.
9. Nối với tải ứng dụng trong cùng khoảng.

Một bảng ghi tay đủ dùng cho bài:

| Mục | Giá trị cần điền |
|---|---|
| Unit và lần chạy | Tên unit, InvocationID hoặc thông tin đối chiếu khác |
| Cgroup đang xem | Đường dẫn đầy đủ, góc nhìn host/container |
| Khoảng đo | T0, T1, thời gian thực giữa hai mẫu |
| Cấu hình | Quota, period, thay đổi nếu có |
| CPU dùng | Delta usage và CPU tương đương |
| Throttling | Delta periods, throttled, throttled time |
| Ancestor | Mức nào có giới hạn và delta tương ứng |
| Ứng dụng | Hàng đợi, thông lượng, độ trễ hoặc trạng thái chờ |
| Kết luận | Điều dữ kiện hỗ trợ và điều còn chưa biết |

Nếu không có trường throttle hoặc không có tải, ghi nhận điều đó. Không cần làm dịch vụ sản xuất bận lên để tạo ra một kết quả “đẹp” cho bài.

## 14. Nhánh tùy chọn: user unit có quota để quan sát

Chỉ dùng nhánh này trên Ubuntu thực hành của bạn khi user manager hỗ trợ controller CPU và môi trường cho phép chạy thử tải nhỏ. Nếu không có các điều kiện đó, các tình huống số liệu phía sau vẫn đủ để luyện cách đọc.

Bài dùng:

- Một transient user service tên `cpu-quota-lab.service`.
- Bandwidth yêu cầu 50% của một CPU.
- Period yêu cầu 100 ms.
- Một vòng lặp Bash tự kết thúc sau khoảng 20 giây thời gian trôi.
- `RuntimeMaxSec=30s` để manager có thêm deadline vòng đời.
- Không tạo tệp dữ liệu, không đổi quota của dịch vụ sẵn có.

### Chọn tên chưa được dùng

Có thể xem trước:

```bash
systemctl --user show cpu-quota-lab.service -p LoadState -p ActiveState
```

Nếu tên đang thuộc một unit có sẵn hoặc một bài thử khác, chọn tên riêng chưa dùng và thay nhất quán trong toàn bộ khối lệnh. Không dừng một unit sẵn có chỉ vì trùng tên thực hành.

Lệnh `systemd-run` phía dưới phải tạo thành công unit mới thì nhánh đọc và dừng unit mới được thực hiện.

### Chạy và lấy hai mẫu trong một khối

Ở host có mount cgroup v2 thông dụng đã xác nhận:

```bash
if systemd-run --user --unit=cpu-quota-lab \
    --collect --service-type=exec \
    --property=CPUQuota=50% \
    --property=CPUQuotaPeriodSec=100ms \
    --property=RuntimeMaxSec=30s \
    /bin/bash -c 'limit=$((SECONDS + 20)); while (( SECONDS < limit )); do :; done'
then
    lab_rel=$(systemctl --user show cpu-quota-lab.service \
        -p ControlGroup --value)
    lab_dir="/sys/fs/cgroup$lab_rel"

    if [ -n "$lab_rel" ] && [ "$lab_rel" != "/" ] &&
       [ -r "$lab_dir/cpu.max" ] && [ -r "$lab_dir/cpu.stat" ]; then
        printf 'T0 uptime_seconds='
        awk '{print $1}' /proc/uptime
        cat "$lab_dir/cpu.max"
        cat "$lab_dir/cpu.stat"

        sleep 8

        printf 'T1 uptime_seconds='
        awk '{print $1}' /proc/uptime
        cat "$lab_dir/cpu.max"
        cat "$lab_dir/cpu.stat"
    else
        printf 'Khong du dieu kien doc cgroup cua bai thuc hanh\n' >&2
    fi

    systemctl --user stop cpu-quota-lab.service
else
    printf 'Khong tao duoc unit; dung nhanh thuc hanh nay\n' >&2
fi
```

Trong chuỗi `-c` của Bash, `SECONDS` là biến thời gian của shell; `limit` xác định lúc vòng lặp sẽ kết thúc. Nó không ghi vào filesystem.

`--user` tạo unit qua user manager. `--collect` cho phép manager thu hồi unit sau khi kết thúc, kể cả một số trạng thái thất bại. Cách tạo transient unit được mô tả trong [systemd-run](https://www.freedesktop.org/software/systemd/man/latest/systemd-run.html).

### Đọc kết quả thay vì yêu cầu số khớp tuyệt đối

Với điều kiện thuận lợi, bạn có thể thấy:

```text
cpu.max:
50000 100000

Trong khoảng đo khoảng 8 giây:
delta_usage_usec gần 4.000.000
delta_nr_throttled tăng
```

Đó là kỳ vọng minh họa, không phải tiêu chuẩn bắt buộc từng chữ số:

- Ancestor của user service có thể giới hạn thêm.
- CPU được phép có thể cạnh tranh.
- Khoảng đo thực tế không chính xác tuyệt đối 8 giây.
- Unit có thể hoàn tất hoặc bị dừng trước khi bạn đọc.
- Delegation hoặc controller có thể chưa hỗ trợ theo cách bài giả định.

Nếu tệp biến mất do unit đã được thu hồi, không ghép mẫu đó với một lần tạo mới rồi tính delta. Chọn một lần thực hành mới có định danh rõ ràng khi cần đo lại.

Nếu tạo unit hoặc đặt thuộc tính không được hỗ trợ, không chuyển sang sửa các cgroup hệ thống để ép bài chạy. Xác định điều kiện môi trường hoặc dùng dữ liệu tự chứa của bài.

### Kiểm tra đã kết thúc đúng phạm vi

Sau khối lệnh, có thể xem trạng thái unit đã tạo:

```bash
systemctl --user status cpu-quota-lab.service --no-pager
```

Vì có thu hồi unit, kết quả không còn tìm thấy unit sau khi nó kết thúc có thể phù hợp. Nếu nó vẫn còn chạy, kiểm tra đúng tên unit của bài và dừng unit đó bằng user manager.

Không dùng thao tác gửi tín hiệu hàng loạt theo tên `bash` để kết thúc bài. Tên chương trình chung không nhận diện riêng tác vụ thử.

## 15. Tình huống tự giải

Các tình huống dưới đây độc lập với nhau. Mọi khoảng đo đều đã kiểm tra cùng cgroup, cùng lần chạy và cấu hình không đổi, trừ tình huống D.

### A. Quota nhỏ trên host nhiều CPU

Dữ kiện:

```text
Host: 8 CPU logic
Khoảng đo: 20 giây
cpu.max: 25000 100000
delta_usage_usec: 4.800.000
delta_nr_periods: 200
delta_nr_throttled: 180
Ứng dụng: hàng đợi tăng trong khoảng này
Không có burst trong tình huống
```

**Đề bài**

1. Quota tương đương bao nhiêu CPU?
2. Dịch vụ đã dùng bao nhiêu CPU trung bình?
3. Mức dùng so với quota là bao nhiêu?
4. Nếu chỉ xét phần dùng của dịch vụ, nó chiếm bao nhiêu tổng thời gian CPU của host?
5. Tỷ lệ kỳ bị throttle là bao nhiêu?
6. Có thể nói “90% thời gian thực dịch vụ không chạy” không?
7. Dữ kiện hỗ trợ nhận định gì và còn cần gì trước khi đổi cấu hình?

**Tự đối chiếu**

1. `25000 / 100000 = 0,25 CPU`.
2. `4.800.000 / (20 × 1.000.000) = 0,24 CPU`.
3. `0,24 / 0,25 = 96%` ngân sách bandwidth theo phép so trong cửa sổ này.
4. `0,24 / 8 × 100% = 3%` tổng thời gian CPU host.
5. `180 / 200 = 90%` các kỳ được ghi nhận.
6. Không. Đây là tỷ lệ theo số kỳ, không phải đo trực tiếp phần thời gian thực ngừng chạy.
7. Dịch vụ đang dùng gần quota và gặp throttling thường xuyên cùng lúc hàng đợi tăng. Cần xem ancestor, nhu cầu workload, độ trễ và ảnh hưởng phân bổ trước khi quyết định thay đổi.

### B. Leaf không đặt quota nhưng parent hết ngân sách

Dữ kiện:

```text
app.slice:
    cpu.max = 80000 100000

app.slice/service-a.service:
    cpu.max = max 100000

app.slice/service-b.service:
    cpu.max = max 100000

Trong cùng 10 giây:
    usage tăng tại parent: 8.000.000 µs
    usage tăng tại A:      6.000.000 µs
    usage tăng tại B:      2.000.000 µs
    parent: delta_nr_periods = 100
    parent: delta_nr_throttled = 100
    A: delta_nr_throttled riêng tại leaf = 0
```

Giả sử A và B là toàn bộ phần dùng có ý nghĩa của parent trong bài, không có thay đổi cấu hình và các tác vụ đang dùng cơ chế lập lịch phù hợp.

**Đề bài**

1. Tổng ngân sách parent tương đương bao nhiêu CPU?
2. Parent đã dùng trung bình bao nhiêu CPU?
3. Có thể từ `max` ở A và delta throttle leaf bằng 0 mà loại trừ giới hạn CPU đối với A không?
4. Vì sao không cộng 8.000.000, 6.000.000 và 2.000.000 thành tổng dùng 16.000.000 µs?
5. Chỉ đổi leaf A từ `max` sang một quota lớn có giải phóng trần parent không?
6. Nếu A chậm, vì sao cần xem B?

**Tự đối chiếu**

1. `80000 / 100000 = 0,8 CPU`.
2. `8.000.000 / (10 × 1.000.000) = 0,8 CPU`.
3. Không. Parent đang có giới hạn chung và thống kê riêng tại A không chứa toàn bộ throttling kế thừa.
4. Usage ở parent đã bao gồm các phần dùng của nhánh con. Cộng lại sẽ đếm lặp.
5. Không. Cấu hình con không vượt được ngân sách cha.
6. B đang dùng chung ngân sách. Phân phối và nhu cầu của sibling ảnh hưởng phần bandwidth thực tế A có thể nhận.

### C. Chậm nhưng chưa có bằng chứng chạm quota

Dữ kiện:

```text
cpu.max: 200000 100000
Khoảng đo: 10 giây
delta_usage_usec: 2.000.000
delta_nr_periods: 80
delta_nr_throttled: 0
Các ancestor đã kiểm tra: không đặt quota hữu hạn liên quan
Ứng dụng: log cho thấy đang đợi phản hồi từ backend
```

**Đề bài**

1. Quota tương đương bao nhiêu CPU?
2. Mức dùng trung bình là bao nhiêu?
3. Có đủ lý do tăng quota chỉ vì request chậm không?
4. Nên kiểm tra hướng nào tiếp theo?
5. Có thể từ dữ kiện này kết luận CPU chắc chắn không liên quan ở mọi tầng không?

**Tự đối chiếu**

1. 2 CPU.
2. `2.000.000 / (10 × 1.000.000) = 0,2 CPU`.
3. Chưa. Cửa sổ này không cho thấy nhóm đang chạm quota.
4. Kiểm tra thời gian chờ backend, kết nối, lỗi hoặc giới hạn của backend và trạng thái chờ của ứng dụng. Vẫn xem affinity/cpuset hoặc những yếu tố CPU khác khi có dấu hiệu liên quan.
5. Không. Chỉ có thể nói chưa có bằng chứng throttling theo quota trong phạm vi và khoảng đã kiểm tra. Không suy rộng sang mọi nguyên nhân CPU hoặc mọi thời điểm.

### D. Dịch vụ restart giữa hai mẫu

Dữ kiện:

```text
T0:
    InvocationID = lan-A
    usage_usec = 100.000.000
    nr_throttled = 5.000

T1:
    InvocationID = lan-B
    usage_usec = 2.000.000
    nr_throttled = 20

Đường dẫn cgroup hiển thị cùng tên dịch vụ.
```

`lan-A` và `lan-B` là nhãn minh họa hai định danh khác nhau.

**Đề bài**

1. Có nên báo delta usage bằng -98.000.000 µs không?
2. Có thể sửa số âm thành 0 rồi kết luận không dùng CPU không?
3. Cần làm gì để đo tiếp?

**Tự đối chiếu**

1. Không dùng chênh lệch này để mô tả mức dùng liên tục của một đối tượng. Hai mẫu thuộc hai lần thực thi khác nhau.
2. Không. Việc ép về 0 che giấu mất tính liên tục của dữ liệu.
3. Ghi nhận sự kiện restart, lấy một mốc ban đầu mới của lần chạy B và quan sát tiếp trong một cửa sổ không trộn vòng đời.

## 16. Những lỗi diễn giải thường gặp

| Lỗi | Cách sửa |
|---|---|
| Host còn idle nên không phải quota | Đọc ngân sách và thống kê ở cgroup dịch vụ |
| `50000 100000` là 50% của cả máy | Quy đổi 0,5 CPU, rồi mới so với số CPU host nếu cần |
| Mỗi worker có quota riêng bằng giá trị unit | Xem đây là ngân sách chung của nhóm được cấu hình |
| `max` ở leaf là không có giới hạn mọi cấp | Kiểm tra ancestor nhìn thấy và tầng quản lý bên ngoài |
| Dùng số tích lũy để mô tả 10 giây hiện tại | Lấy hai mẫu và tính delta |
| Chia `nr_throttled` cho `nr_periods` thành phần trăm request lỗi | Giữ đúng ý nghĩa theo kỳ enforcement |
| Chia `throttled_usec` cho wall time rồi coi là thời gian dịch vụ dừng tuyệt đối | Xem cách hạch toán có đóng góp song song và phạm vi của trường |
| Không có trường nghĩa là 0 | Ghi nhận thiếu dữ liệu hoặc thiếu hỗ trợ |
| Delta âm thì lấy trị tuyệt đối | Kiểm tra reset, thay cgroup hoặc nhầm phạm vi |
| Tăng weight để vượt quota | Phân biệt trọng số tương đối với trần bandwidth |
| Cộng usage parent và child | Giữ cấu trúc cây để tránh đếm lặp |
| Thêm worker chắc chắn tăng thông lượng | Kiểm tra bandwidth chung và cách tiêu thụ trong chu kỳ |
| Tăng quota leaf trong khi parent chạm trần | Xử lý đúng tầng gây giới hạn và ngân sách chung |
| Ghi trực tiếp cgroupfs của dịch vụ do manager quản lý | Đề xuất thay đổi từ nguồn cấu hình phù hợp và kiểm chứng sau đó |

### Một kết luận vận hành có thể kiểm chứng

Ví dụ ghi nhận cho tình huống đã tính:

```text
Phạm vi: cgroup của report-worker.service, cùng lần chạy.
Khoảng quan sát: 10 giây.
Cấu hình: cpu.max = 50000 100000, không đổi trong cửa sổ.
CPU dùng: delta_usage_usec = 5.000.000, tương đương 0,5 CPU.
Bandwidth: tương đương 0,5 CPU ở mức dịch vụ.
Throttling: tăng 95 trên 100 kỳ được ghi nhận.
Host: còn nhiều idle trong cùng khoảng.
Ứng dụng: cần đối chiếu hàng đợi và độ trễ cùng thời điểm.
Nhận định: quota tại mức này đang có hiệu lực với tải quan sát;
           chưa đủ dữ kiện chọn mức tăng hoặc loại trừ nguyên nhân khác.
Bước tiếp theo: kiểm tra ancestor và tác động lên workload,
                rồi đánh giá một thay đổi có đo trước/sau.
```

Mẫu ghi này phân biệt dữ kiện đo, phép tính và điều chưa được chứng minh. Nó giúp tránh chuyển từ “thấy throttle” sang một thay đổi tài nguyên thiếu căn cứ.

## 17. Tự kiểm tra kiến thức

1. Vì sao một dịch vụ có thể chạm trần CPU khi host chỉ dùng vài phần trăm?
2. Quota và period trong `cpu.max` có đơn vị gì?
3. `200000 100000` khác “200% của cả máy” như thế nào?
4. Công thức đổi delta usage thành CPU tương đương là gì?
5. Tỷ lệ kỳ throttling cho biết gì và không cho biết gì?
6. Vì sao throttled time có thể lớn hơn thời gian trôi của một cửa sổ?
7. Tại sao phải xem cgroup cha dù leaf ghi `max`?
8. Vì sao không cộng usage của parent và child?
9. Những thay đổi vòng đời nào làm một phép tính delta mất ý nghĩa?
10. Trước khi tăng quota, cần đối chiếu những bằng chứng nào của ứng dụng?

Kỹ năng cốt lõi là nối **ngân sách được cấu hình, mức sử dụng trong một cửa sổ, dấu hiệu throttling tại đúng mức và hành vi ứng dụng**. Khi bốn phần này phù hợp nhau, bạn có thể giải thích trường hợp dịch vụ bị giới hạn CPU dù toàn máy vẫn còn nhàn.
