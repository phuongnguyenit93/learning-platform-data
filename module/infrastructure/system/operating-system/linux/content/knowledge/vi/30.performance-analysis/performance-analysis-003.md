# Đo tải CPU và tiến trình bằng top, pidstat, mpstat

Khi một máy Ubuntu phản hồi chậm, câu hỏi đầu tiên không phải là “tiến trình nào đứng đầu bảng?”, mà là “tài nguyên CPU có thực sự giới hạn công việc đang chạy không?”. Một tiến trình dùng gần hết một CPU vẫn có thể chạy trên máy còn nhiều CPU rỗi.

Bài học thuộc phần **Hiệu năng**, dùng ba góc nhìn bổ sung nhau: `top` để quan sát, `mpstat` để phân bố tải theo CPU và `pidstat` để theo dõi tiến trình, luồng theo thời gian. Các lệnh đo bên dưới là thao tác đọc; không cần đổi cấu hình nhân hay khởi động lại dịch vụ.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt load average, tỷ lệ thời gian CPU và mức dùng CPU của một tiến trình.
- Thu thập mẫu có khoảng đo rõ ràng thay vì kết luận từ một ảnh chụp.
- Tìm tiến trình và luồng đang dùng CPU, phát hiện tải lệch giữa các CPU.
- Viết kết luận có bằng chứng, nêu điều chưa biết và chọn bước kiểm tra tiếp theo.

## 1. Chuẩn bị trên Ubuntu

### Công cụ và quyền truy cập

`top` thuộc bộ procps; `pidstat` và `mpstat` thuộc sysstat. Kiểm tra trước:

```bash
command -v top pidstat mpstat
top -V
pidstat -V
mpstat -V
```

Nếu thiếu, cài trên máy thực hành hoặc trong cửa sổ thay đổi được phép:

```bash
sudo apt update
sudo apt install procps sysstat
```

`apt update` cập nhật chỉ mục gói; `apt install` thay đổi phần mềm trên máy. Không cần bật thu thập lịch sử của sysstat chỉ để chạy hai lệnh đo trực tiếp này. Cách quản lý gói bằng APT được mô tả trong [tài liệu Ubuntu Server](https://ubuntu.com/server/docs/how-to/software/package-management/).

Bắt đầu đo bằng tài khoản thường. Chỉ dùng quyền cao hơn khi thật sự cần và được phép; cấu hình bảo vệ `/proc` hoặc namespace có thể hạn chế những tiến trình nhìn thấy. Không tự nới quyền chỉ để hoàn thành bài tập.

### Ghi nhận bối cảnh

```bash
date -Is
uname -r
lscpu
uptime
```

Ghi lại:

- Máy vật lý, máy ảo hay container; số CPU logic online.
- Khoảng thời gian xảy ra chậm, loại công việc và mức đáp ứng mong đợi.
- PID cần theo dõi, phiên bản công cụ, khoảng lấy mẫu và thời lượng quan sát.
- Có giới hạn CPU của dịch vụ hoặc container hay không.

CPU logic là đơn vị được bộ lập lịch phân công công việc. Hai CPU logic nhờ SMT không đồng nghĩa hai lõi vật lý độc lập với năng lực gấp đôi. Vì vậy, phép chia tỷ lệ thời gian CPU không phải phép đo trực tiếp số phép tính thực hiện được.

## 2. Hiểu ba đại lượng trước khi đọc số

### Load average không phải phần trăm CPU

Ba số load average ứng với các thang thời gian 1, 5 và 15 phút. Trên Linux, chúng phản ánh các tác vụ runnable và tác vụ chờ không ngắt được, thường liên quan I/O. Load chưa được chia cho số CPU. Đây là định nghĩa trong [manual uptime của procps-ng](https://gitlab.com/procps-ng/procps/-/raw/master/man/uptime.1).

Do đó:

- Không đọc `load average: 4.00` thành “CPU dùng 4%”.
- So sánh load với số CPU chỉ là dấu hiệu định hướng khi tải chủ yếu cần CPU và phạm vi CPU đã rõ.
- Load cao có thể tồn tại cùng CPU rỗi. Cần kiểm tra trạng thái tác vụ và I/O trước khi gọi đó là thiếu CPU.
- Các số 1/5/15 phút được làm trơn, không phải số tác vụ đang chờ đúng tại thời điểm màn hình đổi.

### CPU utilization có mẫu số

Mức dùng CPU dựa trên thời gian được hạch toán trong khoảng lấy mẫu:

```text
Mức dùng theo một CPU (%) = Δ thời gian CPU / Δ thời gian thực × 100
```

Nếu một luồng chạy gần liên tục, nó dùng gần một CPU logic. Một tiến trình nhiều luồng có thể dùng nhiều CPU cùng lúc.

Cần ghi rõ hai quy ước khi so sánh:

| Quy ước | Một CPU dùng hết được biểu diễn thế nào? |
|---|---|
| Thang một CPU | Gần 100%; tiến trình nhiều luồng có thể vượt 100% |
| Chuẩn hóa toàn máy N CPU | Gần 100/N%; toàn bộ N CPU tương ứng 100% |

Đây là quy đổi thời gian, không phải đánh giá chương trình có hiệu quả hay không. CPU bận để hoàn thành công việc hữu ích và CPU bận vì vòng lặp lỗi có thể cho tỷ lệ tương tự.

### Khoảng đo phải tương thích

Một phép so sánh tốt cần cùng:

1. Khoảng thời gian, chẳng hạn các cửa sổ 5 giây trùng nhau.
2. Phạm vi, chẳng hạn cả máy hay một PID.
3. Quy ước chuẩn hóa phần trăm.
4. Loại thực thể, chẳng hạn tiến trình hay từng luồng.

Không lấy load 15 phút đối chiếu như thể đó là cùng phép đo với `%CPU` của một cửa sổ 1 giây. Cũng không đòi tổng các hàng tiến trình khớp tuyệt đối hàng CPU toàn máy: phạm vi nhìn thấy, làm tròn, ngắt và thời điểm đọc có thể khác.

## 3. Dùng top để tìm điểm cần theo dõi

```bash
LC_ALL=C top -d 1
```

Đợi vài lần refresh rồi quan sát. Các phím hữu ích:

| Phím | Mục đích |
|---|---|
| `P` | Sắp theo `%CPU` |
| `1` | Chuyển giữa tổng hợp và từng CPU |
| `H` | Chuyển giữa tiến trình và luồng |
| `I` | Đổi thang Irix/Solaris |
| `h` | Xem trợ giúp |
| `q` | Thoát |

Ở thang Irix, một CPU tương ứng 100%; Solaris chia mức dùng tác vụ cho số CPU. `TIME+` là thời gian CPU tích lũy, không phải thời gian thực đã trôi qua. Cột `S` cho trạng thái như `R`, `S`, `D`, `Z`; zombie không phải tác vụ đang tính toán. Đối chiếu [manual top chính thức](https://gitlab.com/procps-ng/procps/-/raw/master/man/top.1).

Khi đã có PID, thay `4242` bằng PID thực:

```bash
top -p 4242 -d 1
top -H -p 4242 -d 1
```

Giữ kết quả để đọc lại:

```bash
umask 077
LC_ALL=C top -b -d 1 -n 6 -o '+%CPU' > top-cpu.txt
```

`-b` xuất dạng batch; `-n 6` là sáu khung hình, không phải sáu giây đo độc lập. Giữa sáu khung có năm lần chờ khoảng một giây. Ưu tiên các khung sau khi đã có lần refresh, thay vì kết luận từ khung khởi tạo.

Không bấm `k` hoặc `r` trong buổi chẩn đoán chỉ đọc: đó là các thao tác can thiệp tiến trình. Việc một PID đứng đầu bảng chưa đủ để kết thúc nó.

## 4. Dùng mpstat để kiểm tra từng CPU

```bash
LC_ALL=C mpstat -P ALL 5 6
```

Lệnh lấy sáu báo cáo, mỗi khoảng năm giây. `all` là trung bình các CPU; các hàng 0, 1… là từng CPU online. Không truyền interval sẽ báo từ lúc khởi động, không phản ánh riêng sự cố hiện tại.

| Trường | Thời gian được hạch toán |
|---|---|
| `%usr`, `%nice` | Chạy user, tách công việc có nice |
| `%sys` | Chạy kernel, không gồm ngắt |
| `%irq`, `%soft` | Xử lý ngắt cứng, ngắt mềm |
| `%guest`, `%gnice` | Chạy CPU ảo của guest |
| `%steal` | vCPU chờ hypervisor phục vụ CPU ảo khác |
| `%iowait` | CPU rỗi khi còn yêu cầu I/O đĩa chưa hoàn tất |
| `%idle` | CPU rỗi, không có yêu cầu I/O đĩa chờ |

Cú pháp và cách hạch toán các trường được mô tả trong [manual mpstat của sysstat](https://raw.githubusercontent.com/sysstat/sysstat/master/man/mpstat.1).

Đọc hàng trung bình trước, rồi tìm CPU lệch hẳn phần còn lại. Một giá trị trung bình thấp có thể che giấu một CPU gần hết khả năng phục vụ.

**Không dùng `%iowait` làm phần trăm bận của ổ đĩa.** Tài liệu nhân nêu các giới hạn khi hạch toán iowait trên hệ đa CPU, thậm chí bộ đếm có thể giảm trong một số tình huống. Đây là tín hiệu để kiểm tra thêm, không phải chẩn đoán độc lập. Xem [thống kê CPU trong /proc/stat](https://docs.kernel.org/filesystems/proc.html#miscellaneous-kernel-statistics-in-proc-stat).

Tránh gọi toàn bộ `100 - %idle` là “thời gian CPU tính toán”: phần đó còn có thể chứa iowait và steal. Muốn biết CPU đang thực thi gì, hãy đọc từng thành phần.

## 5. Dùng pidstat để gắn tải với tiến trình và luồng

Tìm các tiến trình có hoạt động CPU, sau đó khoanh PID:

```bash
LC_ALL=C pidstat -u 5 6
LC_ALL=C pidstat -u -p 4242 5 6
LC_ALL=C pidstat -u -t -p 4242 5 6
```

- `-u`: báo CPU; `-p`: chọn PID; `-t`: thêm các luồng.
- `%usr`, `%system`, `%guest`: thời gian thực thi theo loại; `%CPU`: tổng mức dùng.
- `%wait`: thời gian tác vụ chờ được chạy, không phải iowait.
- `CPU`: số CPU được báo cho tác vụ, không phải phần trăm.
- Với `-t`, phân biệt `TGID` và `TID`; không cộng hàng tổng tiến trình với các hàng luồng của chính nó.
- `-I` chia mức dùng CPU cho tổng số CPU. Không truyền interval cho kết quả từ lúc khởi động.

Các tùy chọn và trường này theo [manual pidstat của sysstat](https://raw.githubusercontent.com/sysstat/sysstat/master/man/pidstat.1).

Đối chiếu một PID trong nhiều mẫu. Nếu nó biến mất, kiểm tra tiến trình đã thoát hay được khởi động lại, không mặc định CPU đã giảm. PID có thể được tái sử dụng, nên ghi cả tên công việc và thời điểm đo.

Một cột `CPU` không chứng minh tác vụ bị ghim cố định vào CPU đó. Tương tự, `%wait` thấp không chứng minh ứng dụng không chờ khóa, mạng hoặc dữ liệu; đó là các loại chờ khác với chờ được cấp CPU. Khi trường thiếu hoặc không có dữ liệu hữu ích, cần đối chiếu khả năng hạch toán của nhân và công cụ thay vì xem đó là bằng chứng “không có chờ”.

## 6. Ví dụ xuyên suốt: máy còn rỗi nhưng tác vụ xử lý chậm

### 6.1. Đề bài và dữ kiện

Một máy ảo Ubuntu có **4 vCPU online**, đều được phép sử dụng, không có quota CPU cho công việc. Tác vụ `report-worker` tạo báo cáo chậm hơn mong đợi. PID là `4242`; người vận hành muốn biết có nên tăng số vCPU ngay hay không.

Đây là **dữ liệu minh họa được dựng cho bài học**, không phải kết quả chạy trên máy của bạn. Trong 30 giây tải ổn định:

- `top` dùng thang Irix, không bật chế độ cộng thời gian tiến trình con.
- Thu `mpstat -P ALL 5 6` và `pidstat -u -t -p 4242 5 6` ở các terminal riêng, cùng thời gian.
- Các hàng trung bình dưới đây đại diện cho cùng khoảng đo. Mọi trường CPU không nêu trong bảng đều bằng 0.

Quan sát từ `top`, chỉ trích phần liên quan:

```text
load average: 1.02, 0.98, 0.91
%Cpu(s): 25.0 us, 1.0 sy, 0.0 ni, 74.0 id, 0.0 wa, 0.0 hi, 0.0 si, 0.0 st

PID    S  %CPU  COMMAND
4242   S  97.0  report-worker
```

Bản rút gọn từ `mpstat`:

| CPU | %usr | %sys | %iowait | %steal | %idle |
|---|---:|---:|---:|---:|---:|
| all | 25.00 | 1.00 | 0.00 | 0.00 | 74.00 |
| 0 | 97.00 | 1.00 | 0.00 | 0.00 | 2.00 |
| 1 | 1.00 | 1.00 | 0.00 | 0.00 | 98.00 |
| 2 | 1.00 | 1.00 | 0.00 | 0.00 | 98.00 |
| 3 | 1.00 | 1.00 | 0.00 | 0.00 | 98.00 |

Bản rút gọn từ `pidstat` cho PID 4242:

| Phạm vi | TGID | TID | %usr | %system | %wait | %CPU |
|---|---:|---:|---:|---:|---:|---:|
| Tổng tiến trình | 4242 | — | 96.00 | 1.00 | 0.00 | 97.00 |
| Luồng chính | — | 4242 | 0.00 | 0.00 | 0.00 | 0.00 |
| Luồng xử lý | — | 4247 | 96.00 | 1.00 | 0.00 | 97.00 |

Trước khi đọc lời giải, hãy trả lời:

1. Máy đã hết tổng năng lực CPU chưa?
2. Vì sao `97%` của tiến trình không mâu thuẫn với `74%` idle toàn máy?
3. Nên điều tra ở cấp tiến trình, luồng hay ổ đĩa trước?
4. Dữ liệu đủ để kết luận tăng vCPU sẽ giải quyết vấn đề chưa?

### 6.2. Tự đối chiếu từng bước

**Bước 1: Kiểm tra tính nhất quán của trung bình.**

```text
%usr all = (97 + 1 + 1 + 1) / 4 = 25
%sys all = (1 + 1 + 1 + 1) / 4 = 1
%idle all = (2 + 98 + 98 + 98) / 4 = 74
```

Trong bộ dữ liệu này, không có iowait, steal hay thời gian guest, nên mức thực thi toàn máy là `25 + 1 = 26%`. Không cần giả định tất cả những gì ngoài idle đều là tính toán trong mọi trường hợp khác.

**Bước 2: Đưa mức dùng tiến trình về cùng mẫu số.**

```text
CPU tương đương của PID 4242 = 97 / 100 = 0,97 CPU
Tỷ lệ trên toàn máy = 97 / 4 = 24,25%
CPU time trong 30 giây = 0,97 × 30 = 29,1 CPU-giây
```

Máy có `4 × 30 = 120 CPU-giây` trong khoảng này. Phần của tiến trình là `29,1 / 120 × 100 = 24,25%`. Tổng mức thực thi toàn máy là 26%, còn các công việc khác chiếm khoảng `26 - 24,25 = 1,75` điểm phần trăm. Các số không mâu thuẫn.

**Bước 3: Xác định nơi công việc tập trung.**

Một luồng, TID 4247, dùng gần trọn một CPU; ba CPU còn lại gần như rỗi. Đây là bằng chứng để **ưu tiên điều tra luồng nóng**, chưa phải bằng chứng máy thiếu tổng số vCPU.

Hàng tổng tiến trình là 97%, không được cộng thêm 97% của luồng rồi báo thành 194%. Trạng thái `S` ở ảnh chụp của luồng dẫn đầu nhóm cũng không phủ định CPU đã được một luồng khác dùng trong cả khoảng đo.

**Bước 4: Chọn việc làm tiếp theo.**

Kiểm tra thiết kế xử lý tuần tự, giới hạn số worker và dùng profiler phù hợp trong môi trường được phép để xác định đoạn mã chiếm CPU. So sánh thời gian tạo báo cáo với lượng dữ liệu đầu vào. Chưa đổi số worker trên production chỉ vì một mẫu.

Nếu công việc thực sự chỉ có một nhánh tính toán tuần tự, thêm các CPU rỗi chưa chắc làm nhánh đó nhanh hơn. Cần chứng minh khả năng chia việc hoặc có nhiều công việc độc lập trước khi quyết định tăng vCPU.

**Mẫu kết luận vận hành:**

> Trong khoảng đo 30 giây, máy 4 vCPU còn 74% idle trung bình. PID 4242 dùng khoảng 0,97 CPU, tập trung ở TID 4247; CPU 0 gần bận hoàn toàn, ba CPU khác còn rỗi. Dữ liệu gợi ý điểm giới hạn ở một luồng xử lý, chưa ủng hộ tăng tổng số vCPU. Bước tiếp theo là kiểm tra cấu hình worker và profile luồng nóng, đồng thời đo thời gian tạo báo cáo với cùng đầu vào.

## 7. Chọn hướng kiểm tra từ các tín hiệu

Bảng dưới là **hướng suy luận**, không phải quy tắc chẩn đoán chỉ bằng một ngưỡng.

| Quan sát lặp lại khi người dùng bị chậm | Hướng kiểm tra tiếp |
|---|---|
| Hầu hết CPU đều ít idle, nhiều tác vụ runnable | Xác minh cạnh tranh CPU, tiến trình/luồng tiêu thụ và khối lượng công việc |
| Trung bình thấp nhưng một CPU bận rõ rệt | Luồng nóng, affinity, phân phối worker hoặc xử lý ngắt lệch |
| `%sys` hoặc thời gian ngắt tăng | Tách công việc user/kernel, kiểm tra hoạt động hệ thống tương ứng |
| Load cao, xuất hiện nhiều tác vụ `D` | Kiểm tra đường I/O hoặc tài nguyên đang chờ; chưa quy hết cho CPU |
| `%steal` tăng trong máy ảo | Đối chiếu dữ liệu hypervisor và máy chủ vật lý |
| Ứng dụng chậm dù tổng CPU rỗi | Kiểm tra quota, tập CPU được phép, khóa, I/O và phụ thuộc bên ngoài |

### Giới hạn CPU làm thay đổi cách hiểu

Một dịch vụ có thể bị giới hạn dù cả host còn rỗi. Trong cgroup v2, `cpu.max` giới hạn ngân sách thời gian CPU; `cpu.stat` có các bộ đếm throttling khi bộ điều khiển tương ứng hoạt động. Kiểm tra đúng cgroup của dịch vụ và giới hạn ở các cấp cha, không mặc định tệp ở gốc đại diện cho mọi tiến trình. Xem [tài liệu CPU controller của Linux](https://docs.kernel.org/admin-guide/cgroup-v2.html#cpu).

Để bắt đầu xác định phạm vi của một PID:

```bash
cat /proc/4242/cgroup
grep '^Cpus_allowed_list:' /proc/4242/status
```

Lệnh thứ hai cho tập CPU được phép của tác vụ được đọc; khi ứng dụng đặt affinity riêng cho từng luồng, cần kiểm tra từng luồng liên quan. Đây là thông tin hạch toán/giới hạn, không tự thay đổi giới hạn.

Một tỷ lệ phần trăm theo số CPU host không tự trở thành tỷ lệ sử dụng quota của container. Vì vậy, hãy ghi mẫu số trong kết luận.

## 8. Thực hành thu thập một bộ bằng chứng

Trên Ubuntu thực hành có công việc bình thường đang chạy, không cần tự tạo tải nặng:

1. Ghi bối cảnh ở mục 1 và thời điểm công việc chậm.
2. Dùng `top` tìm PID đáng chú ý, quan sát ít nhất vài lần refresh.
3. Ở hai terminal, thu `mpstat -P ALL 5 6` và `pidstat -u -p PID 5 6` đồng thời.
4. Nếu một PID chiếm ưu thế, đo lại với `pidstat -u -t -p PID 5 6`.
5. Viết kết luận bốn dòng: khoảng đo, phạm vi CPU, bằng chứng nổi bật, bước kiểm tra tiếp.
6. Nếu có thay đổi được phê duyệt sau đó, đo lại với cùng đầu vào và cùng khoảng lấy mẫu. So sánh cả thời gian hoàn thành công việc, không chỉ phần trăm CPU.

Có thể lưu kết quả bằng chuyển hướng `>` vào các tệp riêng với `umask 077`. Không dùng cùng tên tệp cho hai lệnh đồng thời. Nhật ký có thể chứa tên tài khoản, tiến trình hoặc đối số; kiểm tra và che thông tin riêng trước khi chia sẻ.

### Checklist trước khi kết luận

- [ ] Đã biết bao nhiêu CPU logic thực sự khả dụng cho công việc?
- [ ] Đã phân biệt load average với CPU utilization?
- [ ] Đã ghi thang phần trăm và khoảng đo?
- [ ] Đã xem từng CPU, không chỉ hàng trung bình?
- [ ] Đã tách hàng tổng tiến trình khỏi từng luồng?
- [ ] Đã kiểm tra quota/affinity nếu host rỗi nhưng dịch vụ chậm?
- [ ] Kết luận có gắn với triệu chứng, đầu vào và thời gian thực hiện?
- [ ] Bước tiếp theo là kiểm chứng giả thuyết, không can thiệp theo cảm tính?

## Tài liệu tra cứu tại máy

```bash
man top
man mpstat
man pidstat
man uptime
```

Các liên kết trong bài trỏ tới tài liệu dự án gốc và Ubuntu. Manual cài trên máy cần được ưu tiên khi kiểm tra tùy chọn của phiên bản đang dùng, vì bản Ubuntu LTS có thể không cùng phiên bản với nhánh upstream hiện hành.

