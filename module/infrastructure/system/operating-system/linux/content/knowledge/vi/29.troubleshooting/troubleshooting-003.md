# Xử lý lỗi dịch vụ không chạy, restart liên tục và phụ thuộc bị lỗi

## Mục tiêu và phạm vi

Trong chương **Chẩn đoán sự cố** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn điều tra dịch vụ do systemd quản lý trên Ubuntu. Sau bài học, bạn có thể:

- Phân biệt dịch vụ chưa được khởi động, khởi động thất bại, đang chờ và bị bỏ qua có chủ đích.
- Tìm lỗi đầu tiên phía sau vòng lặp restart hoặc thông báo giới hạn số lần khởi động.
- Lần theo một phụ thuộc lỗi thay vì sửa nhầm dịch vụ chịu ảnh hưởng.
- Sửa cấu hình tối thiểu, phục hồi có kiểm soát và kiểm tra cả trạng thái lẫn chức năng.

Chỉ thực hiện trên hệ thống bạn được phép quản trị. Lệnh đọc trạng thái được ưu tiên trước; lệnh `stop`, `start`, sửa unit hoặc phục hồi bên dưới làm thay đổi hệ thống. Với máy sản xuất, xác nhận phạm vi bảo trì và ảnh hưởng đến dịch vụ khác trước khi dùng.

Ví dụ áp dụng cho **system service**, không phải mọi tiến trình Linux. Kiểm tra môi trường:

```bash
ps -p 1 -o comm=
systemctl --version
```

Nếu PID 1 không phải systemd, chẳng hạn một số container hoặc môi trường WSL, đừng suy ra rằng ứng dụng hỏng chỉ vì `systemctl` không kết nối được. Hãy dùng trình quản lý tiến trình của môi trường đó. Với dịch vụ của người dùng, dùng `systemctl --user` trong đúng phiên người dùng và `journalctl --user -u ...`; không thay bằng `sudo systemctl` vì đó là manager khác.

Tài liệu upstream có thể mới hơn systemd trên Ubuntu đang chạy. Khi một tùy chọn không được nhận diện, đối chiếu `man systemctl`, `man systemd.service` và phiên bản tại máy, không chép nguyên một cấu hình mới hơn.

## 1. Đặt câu hỏi đúng trước khi restart

“Không chạy” có thể chỉ một trong ba lớp lỗi:

```text
Unit có được tìm thấy và nạp đúng không?
                ↓
Job khởi động có được phép thực hiện không?
                ↓
Tiến trình có khởi chạy, sống ổn định và phục vụ đúng không?
```

Một HTTP API không trả lời chưa chắc đã bị systemd đánh dấu `failed`. Ngược lại, một tác vụ chạy một lần có thể hoàn tất thành công và trở về `inactive`.

Ba khái niệm cần tách riêng:

| Khái niệm | Câu hỏi thực tế |
|---|---|
| Cấu hình khởi động tự động | Dịch vụ có được kéo vào khi boot hoặc khi một trigger hoạt động không? |
| Trạng thái hiện tại | Unit đang chạy, đã dừng hay thất bại? |
| Sức khỏe ứng dụng | Chức năng mà người dùng cần có hoạt động không? |

`enabled` không đồng nghĩa với “đang chạy”; `disabled` không ngăn một lần khởi động thủ công hoặc khởi động qua phụ thuộc. Lệnh `enable` không tự khởi chạy nếu không dùng thêm `--now`. Lệnh `reset-failed` xóa trạng thái lỗi và các bộ đếm liên quan, không sửa nguyên nhân và không tự chạy dịch vụ. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

**Quy tắc điều tra:** chụp bằng chứng, tìm sự kiện lỗi đầu tiên, rồi mới thay đổi một yếu tố. Restart liên tục thường chỉ tạo thêm nhiễu và làm mất trạng thái hữu ích.

## 2. Bộ lệnh thu thập bằng chứng ban đầu

Thay tên minh họa bằng tên unit chính xác. Không chạy một chuỗi sửa lỗi cho tất cả dịch vụ `failed`.

```bash
u=ten-dich-vu.service

systemctl status "$u" --no-pager --full
systemctl show "$u" \
  -p LoadState -p ActiveState -p SubState -p UnitFileState \
  -p Result -p MainPID -p ExecMainCode -p ExecMainStatus -p NRestarts
systemctl show "$u" -p FragmentPath -p DropInPaths
systemctl cat "$u" --no-pager
systemctl --failed --no-pager

sudo journalctl -b -u "$u" --since "-15 min" \
  --no-pager -o short-precise
```

Cách dùng kết quả:

- `status`: đọc nhanh trạng thái và vài dòng gần nhất.
- `show`: đối chiếu thuộc tính manager đang giữ.
- `cat`: xem file unit cùng các drop-in, không chỉ một file bạn nhớ là đã sửa.
- Journal: dựng chuỗi nguyên nhân theo thời gian, gồm cả thông báo của ứng dụng.

`ActiveState` là trạng thái tổng quát, `SubState` là chi tiết theo loại unit. `Result` và mã thoát là dữ kiện của lần thực thi, không phải phép kiểm tra sức khỏe ứng dụng. Nếu lỗi nằm ở `ExecStartPre=` hoặc job phụ thuộc chưa cho phép chạy, mã của main process có thể không giải thích được sự cố. [Giao diện trạng thái systemd](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html)

### Đọc trạng thái mà không suy diễn quá mức

| Dấu hiệu | Bước kiểm tra tiếp theo |
|---|---|
| `LoadState=not-found` | Kiểm tra tên, instance và gói cung cấp unit; chưa vội cài lại gói |
| `masked` | Xác minh vì sao bị khóa trước khi đề xuất bỏ khóa |
| `inactive (dead)` | Xem lịch sử start, loại tác vụ và điều kiện khởi động |
| `activating` lâu | Xem tiến trình đang chờ gì, readiness và timeout |
| `activating (auto-restart)` | Đọc lỗi ngay trước lần systemd lên lịch chạy lại |
| `failed` | Tìm lỗi thực thi đầu tiên, không dừng ở dòng tổng kết |
| `active (running)` | Kiểm tra chức năng; trạng thái này chưa chứng minh endpoint khỏe |

`Type=oneshot` hoàn tất có thể trở về `inactive`; với `RemainAfterExit=yes`, nó có thể hiện `active (exited)` dù không còn tiến trình nền. Một điều kiện `Condition...=` không đạt có thể khiến unit bị bỏ qua mà không thành `failed`. Xem cả các dòng “skipped” trong journal, thay vì coi mọi trạng thái không chạy là crash.

### Chọn log đúng lần lỗi

Lệnh journal phía trên giới hạn vào boot hiện tại và khoảng thời gian gần sự cố. Khi cần:

```bash
# Những boot còn được lưu
journalctl --list-boots

# Boot trước, nếu journal vẫn giữ dữ liệu
sudo journalctl -b -1 -u "$u" --no-pager -o short-precise

# Theo dõi lần thử có kiểm soát; Ctrl+C để dừng xem
sudo journalctl -f -u "$u"
```

Không lọc chỉ mức `err` ngay từ đầu: thông báo cấu hình hoặc sự kiện ngay trước lỗi có thể ở mức khác. Không có log cũ không chứng minh dịch vụ chưa từng lỗi; dữ liệu có thể không được giữ qua reboot, đã xoay vòng hoặc người đọc chưa đủ quyền. [Tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html)

Unit và journal có thể chứa token, chuỗi kết nối hoặc dữ liệu người dùng. Khi chuyển bằng chứng cho người khác, chỉ gửi đoạn liên quan và che bí mật; không chia sẻ toàn bộ môi trường hay core dump mặc định.

## 3. Dịch vụ không khởi chạy: phân loại theo bằng chứng

### 3.1. Lỗi trước khi chương trình thực sự chạy

Một số mã systemd thường gặp:

| Mã hiển thị | Ý nghĩa cần điều tra |
|---|---|
| `200/CHDIR` | Không chuyển được vào thư mục làm việc |
| `203/EXEC` | Không thực thi được chương trình |
| `217/USER` | Lỗi xác định hoặc thiết lập danh tính người dùng |

Với `CHDIR`, kiểm tra `WorkingDirectory=`, đường dẫn và quyền đi xuyên các thư mục cha. Với `EXEC`, kiểm tra file thực thi, quyền execute và interpreter của script. Với `USER`, kiểm tra `User=` cùng cơ chế phân giải tài khoản. Chỉ mã lỗi chưa đủ phân biệt file thiếu với bị từ chối truy cập. [Mã thoát và môi trường thực thi systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

Ví dụ lệnh chỉ đọc, thay đường dẫn và tài khoản theo unit:

```bash
systemctl show "$u" -p User -p Group -p WorkingDirectory -p ExecStart
getent passwd ten-tai-khoan
namei -l /srv/ung-dung
ls -l /duong/dan/chuong-trinh
```

Một script tồn tại vẫn có thể không chạy được nếu interpreter trong dòng shebang không tồn tại. Đừng vội sửa mọi file thành executable hoặc áp dụng `chmod -R 777`.

### 3.2. Chương trình chạy rồi thoát

Thông báo `code=exited, status=1/FAILURE` nói rằng chương trình báo lỗi, không nói nguyên nhân là quyền truy cập. Tìm thông báo riêng của ứng dụng về cú pháp cấu hình, cổng đang bận, file dữ liệu thiếu, xác thực hoặc kết nối thất bại.

Nếu ứng dụng có chế độ kiểm tra cấu hình được tài liệu hóa và không gây tác dụng phụ, dùng chế độ đó với đúng cấu hình của service trước khi khởi chạy lại. Đừng đoán tên tùy chọn hoặc chạy trực tiếp một server thứ hai trên máy sản xuất.

“Chạy được trong terminal” chưa loại trừ lỗi service. Hãy đối chiếu có mục tiêu:

- Người dùng, nhóm và thư mục làm việc.
- Đường dẫn chương trình, tham số và file cấu hình.
- Nguồn biến môi trường cần thiết, không in giá trị bí mật ra màn hình.
- Quyền với thư mục dữ liệu, file socket và mount.
- Các giới hạn hoặc cơ chế cô lập của unit.

Nếu thấy AppArmor từ chối truy cập, tìm đúng sự kiện và profile liên quan. Ubuntu có hướng dẫn chẩn đoán AppArmor; không tắt toàn bộ cơ chế bảo vệ chỉ để ứng dụng chạy. [Ubuntu Server: AppArmor](https://documentation.ubuntu.com/server/how-to/security/apparmor/)

### 3.3. Chờ mãi, bị timeout hoặc bị tín hiệu kết thúc

Đối chiếu `Type=` với cách chương trình hoạt động. Với `Type=notify`, ứng dụng phải gửi thông báo sẵn sàng; với `Type=forking`, cần kiểm tra cơ chế fork và nhận diện PID. `Type=simple` hoặc `Type=exec` không tự chứng minh ứng dụng đã sẵn sàng phục vụ. Vì vậy, tăng timeout chỉ hợp lý khi biết hoạt động khởi tạo nào thực sự cần thêm thời gian, không phải để che deadlock. [Cấu hình dịch vụ systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html)

Nếu thấy bị kill hoặc core dump, không mặc định kết luận thiếu RAM:

```bash
sudo journalctl -k -b --since "-15 min" --no-pager
```

Đối chiếu đúng thời điểm, tiến trình và thông báo kernel. Nếu máy có `coredumpctl` cùng backend systemd-coredump, có thể xem metadata bằng `coredumpctl list` rồi `coredumpctl info <PID>`. Máy Ubuntu có thể dùng cơ chế thu thập crash khác; danh sách trống không loại trừ crash. Core dump có thể chứa dữ liệu nhạy cảm. [Tài liệu coredumpctl](https://www.freedesktop.org/software/systemd/man/latest/coredumpctl.html)

## 4. Restart liên tục: tách lỗi gốc khỏi cơ chế phục hồi

Một vòng lặp thường có dạng:

```text
Khởi chạy → lỗi thực tế → Restart= cho phép thử lại
         → chờ RestartSec= → khởi chạy lại
         → chạm giới hạn số lần start → dừng thử
```

Đọc chính sách thực tế:

```bash
systemctl show "$u" \
  -p Restart -p RestartUSec -p NRestarts \
  -p StartLimitIntervalUSec -p StartLimitBurst \
  -p TimeoutStartUSec
```

Tên trong file unit có thể dùng hậu tố `Sec`, còn thuộc tính `show` dùng `USec`. Không tự áp một giá trị mặc định cho mọi bản Ubuntu.

`Restart=on-failure` cho phép thử lại khi thất bại, nhưng không biến một cấu hình sai thành đúng. `Restart=always` còn có thể khiến tiến trình thoát thành công bị chạy lại. Vì vậy phải xác định ứng dụng là daemon hay tác vụ kết thúc hữu hạn trước khi đổi chính sách. [Chính sách Restart của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html#Restart=)

`StartLimitIntervalSec=` và `StartLimitBurst=` giới hạn số lần start trong một khoảng, kể cả start thủ công. Dòng “Start request repeated too quickly” thường là **hậu quả**. Sau khi chạm giới hạn, chờ hết khoảng không đồng nghĩa systemd tự lên lịch một lần thử mới; cần một yêu cầu kích hoạt phù hợp. [Giới hạn khởi động của unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#StartLimitIntervalSec=)

### Khi vòng lặp gây tải hoặc làm ngập log

Sau khi đã lưu bằng chứng và được phép gây gián đoạn, có thể dừng đúng unit:

```bash
sudo systemctl stop "$u"
systemctl show "$u" -p TriggeredBy
```

Một lệnh stop chủ động không bị `Restart=` tự đảo ngược. Tuy nhiên socket, timer, path hoặc một yêu cầu start mới vẫn có thể kích hoạt unit. Kiểm tra trigger trước khi cho rằng nó “tự sống lại”. Nếu phải dừng trigger, đánh giá riêng ảnh hưởng của trigger đó; không tắt hàng loạt.

Không dùng những cách sau làm giải pháp mặc định:

- Tắt giới hạn start để vòng lặp tiếp diễn vô hạn.
- Tăng `RestartSec=` rồi coi như đã sửa lỗi gốc.
- Chạy lặp `reset-failed; start` trước khi tìm lỗi đầu tiên.
- Đổi `User=root`, bỏ sandbox hoặc mở toàn bộ quyền truy cập.
- Reboot trước khi ghi nhận bằng chứng.

## 5. Phụ thuộc bị lỗi: tìm unit gây lỗi ở đầu chuỗi

Ví dụ quan hệ:

```ini
[Unit]
Requires=backend.service
After=backend.service
```

Hai dòng trả lời hai câu hỏi khác nhau:

| Khai báo | Ý nghĩa chính |
|---|---|
| `After=backend.service` | Sắp thứ tự nếu cả hai cùng có job; không tự kéo backend vào |
| `Wants=backend.service` | Kéo backend vào nhưng lỗi khởi động backend không tự chặn unit này |
| `Requires=backend.service` | Phụ thuộc mạnh; kết hợp `After=` thì backend khởi động thất bại sẽ chặn unit này |
| `RequiresMountsFor=/srv/data` | Thêm phụ thuộc và thứ tự cần thiết với mount để truy cập đường dẫn |

`Requires=` không đồng nghĩa kiểm tra backend khỏe liên tục; đặc biệt, một lần condition bị bỏ qua không tương đương backend khởi động thất bại. [Quan hệ phụ thuộc systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Requires=)

Thực hiện lần lượt:

```bash
systemctl list-dependencies "$u" --all --no-pager
systemctl show "$u" -p Requires -p Wants -p After -p RequiresMountsFor
systemctl --failed --no-pager

# Khi đã xác định một phụ thuộc cần điều tra:
dep=backend.service
systemctl status "$dep" --no-pager --full
sudo journalctl -b -u "$u" -u "$dep" \
  --since "-15 min" --no-pager -o short-precise

# Ước lượng phạm vi bị ảnh hưởng trước khi dừng hoặc sửa backend
systemctl list-dependencies "$dep" --reverse --all --no-pager
```

Danh sách phụ thuộc ngược không phải kiểm kê đầy đủ mọi unit chưa được nạp trên đĩa. Với một sự cố lớn, đối chiếu thêm cấu hình triển khai và danh sách ứng dụng sử dụng backend.

Nếu journal nói “Dependency failed for ...”, tiến trình của unit chịu ảnh hưởng có thể chưa được chạy. Vì vậy đừng chờ tìm exception của chính ứng dụng đó; hãy mở journal của phụ thuộc đầu tiên thất bại. Cũng không kỳ vọng mọi lỗi job phụ thuộc đều xuất hiện như một giá trị `Result` đặc biệt trên service chưa từng chạy.

### Thứ tự khởi động không thay thế readiness

Một database đã có PID chưa chắc đã nhận truy vấn. Một API đã thực thi binary chưa chắc đã bind cổng. Ứng dụng sử dụng phụ thuộc vẫn cần cơ chế chờ sẵn sàng hoặc retry hữu hạn phù hợp, thay vì thêm một `sleep 30` tùy ý.

`After=network.target` không bảo đảm đã có IP hoặc Internet. `network-online.target` là điểm đồng bộ lúc khởi động theo định nghĩa của trình quản lý mạng, không phải phép kiểm tra liên tục đến DNS, database hay API từ xa. Chỉ thêm `Wants=network-online.target` cùng `After=` khi ứng dụng thực sự cần chờ mạng ở giai đoạn start. [systemd: Network Configuration Synchronization Points](https://systemd.io/NETWORK_ONLINE/)

## 6. Ví dụ xuyên suốt: sai một đường dẫn gây restart và lỗi dây chuyền

### 6.1. Dữ kiện bài thực hành

Đây là tình huống lab minh họa, không phải log thu từ máy của bạn. Dùng VM Ubuntu có systemd, `python3`, `curl` và tài khoản `www-data`. Cổng loopback 18080 chưa bị sử dụng.

Các điều kiện đã biết:

- `/srv/demo-health` tồn tại, chứa dữ liệu lab không nhạy cảm và cho phép `www-data` đọc, đi xuyên.
- `/srv/demo-helath` không tồn tại.
- Hai tên unit bên dưới chỉ dùng cho lab, không trùng dịch vụ có sẵn.
- Không enable chúng khi boot; chỉ start có kiểm soát.
- HTTP server của Python chỉ là công cụ lab, không phải đề xuất triển khai production.

Unit `demo-health.service` được đặt tại `/etc/systemd/system/demo-health.service`:

```ini
[Unit]
Description=Loopback HTTP service for troubleshooting lab
StartLimitIntervalSec=30s
StartLimitBurst=3

[Service]
Type=exec
User=www-data
WorkingDirectory=/srv/demo-helath
ExecStart=/usr/bin/python3 -m http.server 18080 --bind 127.0.0.1
Restart=on-failure
RestartSec=1s
```

Unit `demo-reader.service` tại `/etc/systemd/system/demo-reader.service`:

```ini
[Unit]
Description=One-shot dependency demonstration
Requires=demo-health.service
After=demo-health.service

[Service]
Type=oneshot
User=www-data
ExecStart=/usr/bin/test -r /srv/demo-health
```

Reader chỉ kiểm tra khả năng đọc đường dẫn để minh họa job phụ thuộc, **không kiểm tra HTTP readiness**. Cố ý không có `RemainAfterExit=yes`: khi thực thi thành công, reader được phép trở về `inactive`.

Sau khi người quản trị lab nạp các unit và yêu cầu start reader, journal cho thấy các dấu hiệu sau, đã lược bỏ tiền tố thời gian:

```text
demo-health.service: Changing to the requested working directory failed: No such file or directory
demo-health.service: Main process exited, code=exited, status=200/CHDIR
demo-health.service: Failed with result 'exit-code'.
Dependency failed for demo-reader.service.
...
demo-health.service: Start request repeated too quickly.
```

Câu chữ và thứ tự xen kẽ có thể khác theo phiên bản. Không dùng đoạn minh họa làm kỳ vọng khớp log từng ký tự.

**Tự phân tích trước khi đọc lời giải:**

1. Python đã chạy tới bước mở cổng chưa?
2. Có nên sửa giới hạn start trước không?
3. Reader có nhất thiết chứa lỗi trong `ExecStart=` không?
4. Cần thay đổi nhỏ nhất ở đâu?

### 6.2. Đối chiếu bằng chứng

Bắt đầu từ lỗi đầu tiên của health:

```bash
systemctl cat demo-health.service --no-pager
systemctl show demo-health.service \
  -p WorkingDirectory -p Result -p ExecMainStatus -p NRestarts

namei -l /srv/demo-helath
namei -l /srv/demo-health
sudo -u www-data test -x /srv/demo-health
echo $?
sudo -u www-data test -r /srv/demo-health
echo $?
```

Mỗi `echo $?` phải ngay sau phép kiểm tra tương ứng. Trong dữ kiện lab, đường dẫn viết sai không tồn tại; hai phép kiểm tra đường dẫn đúng trả về `0`. Đây chỉ là kiểm tra quyền filesystem thông thường, không tái tạo mọi giới hạn của systemd.

Chuỗi nguyên nhân hợp lý là:

```text
WorkingDirectory viết nhầm health thành helath
    ↓
systemd không chuyển vào thư mục được, chưa exec Python
    ↓
service thất bại với CHDIR
    ↓
on-failure gây nhiều lần thử rồi chạm start limit
    ↓
job reader có Requires + After không được chạy thành công
```

Ở đây không có bằng chứng lỗi Python, cổng bận hay thiếu RAM. Tăng timeout hoặc cấp quyền root không giải quyết việc một đường dẫn không tồn tại.

### 6.3. Sửa tối thiểu và thử lại

Ghi lại cấu hình, drop-in và log trước sửa. Nếu service vẫn đang lặp và phạm vi lab cho phép, dừng riêng `demo-health.service`. Sau đó mở drop-in:

```bash
sudo systemctl edit demo-health.service
```

Thêm đúng nội dung sau vào phần cấu hình được lưu:

```ini
[Service]
WorkingDirectory=/srv/demo-health
```

Không sửa trực tiếp file do gói cung cấp dưới `/usr/lib/systemd/system` hoặc `/lib/systemd/system`. Trong lab này file gốc do người học tạo, nhưng drop-in vẫn giúp tách thay đổi và dễ đối chiếu.

Kiểm tra định nghĩa rồi nạp lại:

```bash
sudo systemd-analyze verify \
  /etc/systemd/system/demo-health.service \
  /etc/systemd/system/demo-reader.service

sudo systemctl daemon-reload
systemctl cat demo-health.service --no-pager
systemctl show demo-health.service -p WorkingDirectory -p DropInPaths
```

`systemd-analyze verify` kiểm tra một số lỗi unit, phụ thuộc và lệnh thực thi; không khởi chạy dịch vụ và không chứng minh cấu hình ứng dụng hay kết nối runtime đã đúng. Phải đọc các cảnh báo, không chỉ tìm một dòng “thành công”. [Tài liệu systemd-analyze verify](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#systemd-analyze%20verify%20FILE%E2%80%A6)

Vì lỗi gốc đã sửa và bằng chứng đã ghi nhận, bỏ trạng thái giới hạn nếu còn rồi thử một lần:

```bash
sudo systemctl reset-failed demo-health.service demo-reader.service
sudo systemctl start demo-health.service

systemctl status demo-health.service --no-pager --full
curl --fail --silent --show-error --max-time 3 \
  --output /dev/null http://127.0.0.1:18080/

# Chỉ start reader sau khi phép kiểm tra HTTP đã thành công
sudo systemctl start demo-reader.service
systemctl show demo-reader.service \
  -p ActiveState -p SubState -p Result -p ExecMainStatus
```

Nếu curl thất bại, dừng chuỗi thử và xem journal mới; không coi lệnh start thành công là đủ. Đọc từng kết quả thay vì dán toàn bộ lệnh mà bỏ qua lỗi.

Kết quả mong đợi theo dữ kiện:

- Health ở `active/running`; HTTP loopback trả lời thành công.
- Reader hoàn tất với `Result=success`, `ExecMainStatus=0`.
- Reader có thể ở `inactive/dead`, đó là kết quả hợp lệ cho oneshot này.

### 6.4. Chứng minh vòng lặp đã hết

Không lấy riêng `NRestarts=0` ngay sau `reset-failed` làm bằng chứng. Hãy lấy mốc sau khi dịch vụ đã hoạt động rồi quan sát:

```bash
systemctl show demo-health.service -p ActiveState -p NRestarts -p MainPID
sleep 40
systemctl show demo-health.service -p ActiveState -p NRestarts -p MainPID
sudo journalctl -b -u demo-health.service \
  --since "-2 min" --no-pager -o short-precise
```

Trong cửa sổ lab, trạng thái phải vẫn khỏe và `NRestarts` không tăng; chạy lại HTTP check cũng phải thành công. Khoảng 40 giây chỉ phù hợp để phát hiện vòng lặp ngắn của ca này. Với ứng dụng thật, chọn cửa sổ theo chu kỳ tải, thời gian xử lý và tiêu chí vận hành.

Nếu cần quay lui, hoàn tác **chỉ drop-in vừa tạo hoặc dòng vừa thêm**, nạp lại định nghĩa và phục hồi phiên bản cấu hình đã ghi nhận. Không dùng thao tác xóa mọi override trên một unit có sẵn vì có thể xóa thay đổi của người quản trị khác. Trong ca này quay về đường dẫn sai sẽ tái tạo lỗi, nên dừng lab an toàn tốt hơn coi đó là bản cấu hình lành.

## 7. Phân biệt các thao tác phục hồi

| Thao tác | Khi nào cần cân nhắc |
|---|---|
| `daemon-reload` | Sau khi thay đổi định nghĩa unit/drop-in; không tự restart ứng dụng |
| `reload <unit>` | Nạp lại cấu hình ứng dụng khi dịch vụ hỗ trợ |
| `restart <unit>` | Dừng rồi chạy lại, có thể làm gián đoạn công việc |
| `reset-failed <unit>` | Sau ghi nhận bằng chứng và sửa nguyên nhân, khi cần xóa trạng thái lỗi/giới hạn |
| `enable <unit>` | Thay đổi cách kích hoạt tự động; không chữa crash runtime |

Đừng sửa một file cấu hình ứng dụng rồi chỉ chạy `daemon-reload` và chờ ứng dụng tự đọc lại. Ngược lại, sửa unit rồi chỉ reload ứng dụng không thay thế việc nạp lại định nghĩa của manager.

Trước khi tác động một backend dùng chung, xác định dịch vụ tiêu thụ, ảnh hưởng của quan hệ phụ thuộc và kế hoạch khởi động lại các thành phần chịu ảnh hưởng. Backend đã hồi phục không có nghĩa mọi job từng thất bại vì phụ thuộc sẽ tự chạy lại.

## 8. Checklist kết thúc sự cố

Chỉ đóng sự cố khi trả lời được các câu hỏi sau:

- Đã xác định đúng unit, đúng manager và đúng boot xảy ra lỗi chưa?
- Lỗi đầu tiên là gì? Dòng nào chứng minh nó, thay vì chỉ là thông báo tổng kết?
- Có thay đổi tối thiểu, bản cấu hình trước sửa và cách hoàn tác rõ ràng chưa?
- Đã kiểm tra trạng thái, chức năng thực tế và phụ thuộc liên quan chưa?
- Trong cửa sổ quan sát đủ dài, restart counter có tiếp tục tăng không?
- Với oneshot hoặc dịch vụ theo trigger, kết quả có đúng vòng đời dự kiến không?
- Có cần điều chỉnh triển khai, quyền hoặc readiness để lỗi không tái diễn không?

Mẫu ghi nhận ngắn cho ca lab:

> Nguyên nhân: WorkingDirectory viết sai làm service thất bại trước khi thực thi Python. Restart tự động dẫn đến giới hạn start; reader bị chặn bởi phụ thuộc. Đã sửa đường dẫn bằng drop-in, nạp lại unit và khởi động có kiểm soát. HTTP loopback hoạt động, reader hoàn tất thành công và bộ đếm restart không tăng trong cửa sổ quan sát.

**Tóm lại:** đi từ trạng thái đến log, từ lỗi trực tiếp đến phụ thuộc, rồi mới sửa. Một lần khởi động thành công chỉ là bước đầu; kết quả cần là dịch vụ phục vụ đúng và ổn định trong điều kiện đã kiểm chứng.
