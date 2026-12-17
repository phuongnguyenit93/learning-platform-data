# Systemd targets và chuyển đổi giữa chế độ đồ họa, dòng lệnh và cứu hộ

Một máy Ubuntu có thể chạy đầy đủ dịch vụ mà không mở màn hình đăng nhập đồ họa. Nó cũng có thể khởi động vào môi trường bảo trì để xử lý sự cố. Trong hệ dùng systemd, các **target** giúp tổ chức những tập unit và mốc đồng bộ cần thiết cho các trạng thái đó.

Bài học thuộc chương Khởi động hệ thống. Mục tiêu là đọc target đang được cấu hình và target đang active, phân biệt thay đổi ngay với thay đổi lần boot sau, rồi thực hành có kiểm soát trên Ubuntu VM. Các thao tác isolate hoặc cứu hộ có thể dừng phiên và dịch vụ, nên phần thay đổi chỉ thực hiện trên VM lab đã có console và mốc khôi phục; không dùng máy đang phục vụ công việc để thử.

## 1. Target là một loại unit, không phải một chương trình desktop

Systemd quản lý nhiều loại unit như service, socket, mount, timer và target. Một target chủ yếu **nhóm các unit và cung cấp mốc đồng bộ**, thay vì có một tiến trình ứng dụng riêng phải chạy liên tục.

Ví dụ:

- `multi-user.target` tổ chức trạng thái nhiều người dùng không đồ họa của hệ thống.
- `graphical.target` bổ sung mục tiêu đăng nhập đồ họa và kéo theo `multi-user.target`.
- `rescue.target` phục vụ một môi trường bảo trì cơ bản.
- `emergency.target` cung cấp môi trường tối giản hơn để chẩn đoán trong điều kiện hệ thống chưa lên đầy đủ.

Một target active không đồng nghĩa mọi thành phần được nó kéo vào đều thực hiện công việc thành công. Phụ thuộc yếu có thể thất bại mà target vẫn active; cần đọc trạng thái service và hành vi ứng dụng riêng. [Tài liệu systemd.target](https://www.freedesktop.org/software/systemd/man/latest/systemd.target.html) mô tả mục đích nhóm và đồng bộ này.

### Nhiều target có thể active cùng lúc

Không có quy tắc rằng máy chỉ ở đúng một target như một công tắc duy nhất. Một Desktop hoạt động thường có nhiều target active, gồm `basic.target`, `multi-user.target`, `graphical.target` và các target liên quan khác.

Vì thế, câu hỏi “target hiện tại là gì?” cần được làm rõ:

1. Target mặc định cấu hình cho boot là gì?
2. Những target nào hiện active?
3. Service và phiên đồ họa đang thực sự ở trạng thái nào?

Ba câu hỏi có thể cho kết quả khác nhau sau một thao tác thay đổi runtime hoặc một lần boot có tham số riêng.

## 2. Quan hệ giữa target và service

### 2.1. Yêu cầu và thứ tự là hai loại quan hệ

| Khái niệm | Vai trò | Điều không tự tạo ra |
| --- | --- | --- |
| `Wants=` | Kéo unit khác vào theo quan hệ yêu cầu tương đối mềm | Không tự bảo đảm mọi chức năng của unit kia đã sẵn sàng |
| `Requires=` | Quan hệ yêu cầu chặt hơn với unit khác, theo quy tắc systemd | Không phải một kiểm thử nghiệp vụ end-to-end |
| `After=` / `Before=` | Ràng buộc thứ tự các job liên quan | Không tự kéo unit còn lại vào để khởi động |
| `WantedBy=` trong `[Install]` | Mô tả nơi liên kết khi enable unit theo phương thức đó | Không được đọc như yêu cầu runtime trực tiếp của service |

Ví dụ `After=network.target` không tự bật dịch vụ mạng và không chứng minh Internet hoặc DNS đã dùng được. Nó là quan hệ thứ tự với một mốc; ứng dụng cần mạng phải thiết kế điều kiện đúng cho công việc của mình.

Không nên đọc một target như danh sách lệnh shell chạy từ trên xuống dưới. Systemd giải quyết đồ thị phụ thuộc và có thể khởi chạy công việc độc lập song song. [Tài liệu systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit) giải thích các quan hệ này.

### 2.2. Enable và start cũng khác nhau

Một service có `WantedBy=multi-user.target` trong `[Install]` có thể được enable để tạo liên kết giúp target kéo service đó vào. Việc enable không nhất thiết khởi động service ngay; `start` lại khởi động ở runtime và không tự tạo chính sách khởi động lâu dài.

Tương tự, một service inactive không nhất thiết đã bị disable; nó có thể bị dừng trong runtime hoặc đang chờ socket/timer. Không suy khả năng khởi động của một service chỉ từ một cột trạng thái.

## 3. Bốn target cần phân biệt

| Target | Mục đích | Đồ họa | Mạng/dịch vụ | Filesystem và truy cập |
| --- | --- | --- | --- | --- |
| `multi-user.target` | Hệ nhiều người dùng không khởi động desktop theo tập phụ thuộc thông thường | Không kéo desktop như graphical | Có thể có mạng và SSH nếu các unit được cấu hình đúng | Môi trường hoạt động thông thường theo cấu hình |
| `graphical.target` | Hệ nhiều người dùng với đường đăng nhập đồ họa | Kéo thành phần display manager nếu đã được cài và cấu hình | Bao gồm nền multi-user | Không tạo desktop package nếu chưa có |
| `rescue.target` | Bảo trì kiểu single-user, có nền khởi tạo cơ bản | Không | Không được giả định có mạng/SSH | Cố gắng có filesystem theo quá trình cơ bản; vẫn có thể gặp lỗi mount |
| `emergency.target` | Shell/môi trường bảo trì tối giản hơn | Không | Không kéo đầy đủ các dịch vụ bình thường | Không tự bảo đảm các filesystem đã mount hoặc root read-write |

Theo [systemd.special](https://www.freedesktop.org/software/systemd/man/256/systemd.special.html), rescue và emergency có mục tiêu khác nhau. Trạng thái mount của root khi vào emergency phụ thuộc cách máy đi tới đó; không phải lúc nào cũng chỉ đọc và target này không tự đổi mọi mount về cùng một trạng thái.

### Desktop package và graphical.target

Đặt default thành `graphical.target` trên Ubuntu Server không tự cài GNOME, display manager hoặc driver đồ họa. Target có thể đạt được trong một cấu hình nhưng không hiện desktop vì các thành phần cần thiết chưa có hoặc thất bại.

Ngược lại, chuyển một Desktop sang multi-user không gỡ các gói đồ họa. Nó thay tập unit được kích hoạt theo thao tác/chính sách, còn phần mềm vẫn trên đĩa.

### Rescue không phải “CLI thông thường”

Muốn làm việc dòng lệnh mà vẫn giữ dịch vụ của Server, thường cần multi-user chứ không phải rescue. Rescue có thể dừng những dịch vụ đang dùng, bao gồm đường SSH. Nó phục vụ bảo trì có mục tiêu, không phải cách tiết kiệm một chút RAM trong buổi học hàng ngày.

## 4. Default target, trạng thái runtime và override một lần

### 4.1. Default target cho boot

Với system manager, `default.target` thường là alias dẫn tới một target như graphical hoặc multi-user. Xem bằng:

```bash
systemctl get-default
```

Kết quả nói **cấu hình mặc định**, không khẳng định máy hiện đang ở đúng tập trạng thái đó. Ví dụ đã đổi default sang multi-user trong khi GUI hiện tại vẫn đang chạy là điều có thể xảy ra.

### 4.2. Các target active

```bash
systemctl list-units --type=target --state=active --no-pager
```

Lệnh cho một tập target đang active, không phải một số runlevel duy nhất. Để xem cả unit target đã được nạp nhưng không active:

```bash
systemctl list-units --type=target --all --no-pager
```

`list-unit-files --type=target` là góc nhìn khác về các unit file mà công cụ biết. Không trộn danh sách file với trạng thái runtime.

### 4.3. Override target cho một lần boot

Kernel command line có thể chứa:

```text
systemd.unit=multi-user.target
```

Nếu được truyền đúng cho systemd của hệ đích, nó yêu cầu target của lần boot đó thay vì default bình thường. Sau boot có thể kiểm tra:

```bash
cat /proc/cmdline
systemctl get-default
systemctl list-units --type=target --state=active --no-pager
```

Default có thể vẫn là graphical trong khi lần boot đang chạy multi-user vì override. Không sửa `default.target` chỉ để làm hai đầu ra trông giống nhau nếu đó là hành vi một lần có chủ đích.

`rd.systemd.unit=` phục vụ systemd trong initrd theo những môi trường có dùng nó, không phải tên viết dài tương đương cho mọi lần boot hệ đích. Cần phân biệt chặng initramfs/initrd với root filesystem thật.

## 5. Những lệnh thay đổi có phạm vi khác nhau

| Lệnh | Tác động chính | Có thay default lâu dài không? |
| --- | --- | --- |
| `systemctl start TEN.target` | Khởi động target và các unit được kéo vào | Không |
| `systemctl isolate TEN.target` | Khởi động target/phụ thuộc và dừng các unit ngoài tập giữ lại theo quy tắc | Không tự đổi default |
| `systemctl set-default TEN.target` | Chọn target mặc định của các lần boot thông thường tiếp theo | Có |
| `systemctl default` | Chuyển runtime tới default target theo cơ chế isolate | Không tự đổi giá trị default |
| `systemctl rescue` | Yêu cầu chuyển runtime vào rescue | Không tự đặt rescue thành default |
| `systemctl emergency` | Yêu cầu chuyển runtime vào emergency | Không tự đặt emergency thành default |

Lệnh có `systemctl` ở bảng được hiểu là system manager, **không có `--user`**. User manager có mục tiêu và unit riêng; không dùng nó để đổi chế độ boot của cả máy.

### Vì sao start không thay isolate?

Nếu graphical đã active rồi chạy `start multi-user.target`, multi-user có thể đã active nên không có gì đáng kể đổi. Lệnh đó không có nghĩa dừng desktop.

`isolate` có tác động dừng các unit không thuộc tập cần giữ; một số unit có `IgnoreOnIsolate=yes` được xử lý khác. Unit đích phải cho phép isolate theo `AllowIsolate=`. [Tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/256/systemctl.html) mô tả điều kiện và khả năng dừng ngay cả phiên đang dùng.

Không mặc định mạng, SSH, container hoặc tác vụ nền của người dùng sẽ sống qua mọi thao tác isolate. Tập unit và những cơ chế activation thật quyết định kết quả.

## 6. Quan hệ với runlevel cũ

Systemd cung cấp một số alias để tương thích với cách gọi runlevel lịch sử. Cách đối chiếu thường gặp:

| Tên cũ | Target tương ứng thường dùng |
| --- | --- |
| Runlevel 0 | `poweroff.target` |
| Runlevel 1 | `rescue.target` |
| Runlevel 2, 3, 4 | `multi-user.target` trong ánh xạ tương thích phổ biến |
| Runlevel 5 | `graphical.target` |
| Runlevel 6 | `reboot.target` |

Không coi các con số đó là mô hình đầy đủ của systemd. Runlevel 3 và 5 có thể giúp đọc tài liệu cũ, nhưng một hệ có nhiều target active, dependency và socket/timer cần được quan sát bằng unit thật.

Không thử chuyển runlevel 0 hoặc 6 để “xem target”: đó là tắt hoặc reboot máy. Dùng `systemctl poweroff`/`reboot` có chủ đích khi thực sự cần thao tác đó, không isolate các target shutdown như một bài đổi giao diện.

## 7. Kiểm tra môi trường trước khi thực hành chuyển chế độ

### 7.1. Xác định systemd có là PID 1 không

```bash
ps -p 1 -o pid,comm,args
systemctl --version
systemctl is-system-running
```

Nếu môi trường là container hoặc WSL với cấu hình khác, systemd có thể không là system manager. Đừng dùng kết quả không kết nối bus để kết luận Ubuntu trên máy vật lý hỏng; trước hết xác định loại môi trường.

`is-system-running` có thể báo `running`, `degraded` hoặc `maintenance` tùy trạng thái. `degraded` nghĩa có unit failed trong phạm vi quản lý, không chứng minh toàn bộ máy ngừng hoạt động.

### 7.2. Đọc các unit thật của máy

```bash
systemctl cat multi-user.target
systemctl cat graphical.target
systemctl cat rescue.target
systemctl cat emergency.target
```

Các path package có thể khác như `/usr/lib/systemd/system` hoặc đường tương thích khác; dùng `systemctl cat` giúp đọc unit và drop-in mà systemd quản lý thay vì sửa một path đoán trước.

Xem một số thuộc tính:

```bash
systemctl show graphical.target \
  -p Requires -p Wants -p After -p AllowIsolate
systemctl list-dependencies graphical.target --no-pager
```

Đồ thị được hiển thị là công cụ định hướng; nó không thay kiểm thử hoạt động và không nên được coi là danh sách đầy đủ mọi phụ thuộc đảo từ những unit chưa được nạp.

### 7.3. Kiểm tra display manager nếu có

```bash
systemctl status display-manager.service --no-pager
systemctl --failed --no-pager
```

Ubuntu Server không cài GUI có thể không có alias display-manager. Đó không phải lý do phải cài desktop để làm mọi phần của bài.

Nếu Desktop không lên, cần đọc service/phiên và log trước. Chỉ lặp `set-default graphical.target` không sửa một display manager đang failed.

## 8. Lab A — Chuyển Desktop sang dòng lệnh ở runtime rồi quay lại

### Điều kiện

- VM Ubuntu Desktop lab, có display manager đã hoạt động.
- Có console VM, biết cách vào một TTY text và đăng nhập tài khoản có sudo.
- Đã lưu và đóng công việc trong phiên đồ họa; biết rằng phiên đó có thể bị kết thúc.
- Không có tác vụ cài gói, nâng cấp, sao lưu hoặc workload cần tiếp tục chạy.

Trên nhiều Desktop, có thể vào TTY bằng tổ hợp Ctrl+Alt+F3 hoặc dùng chức năng gửi phím của hypervisor. TTY nào phục vụ đồ họa khác nhau theo cấu hình; không giả định F1/F2 luôn có cùng vai trò. Phải thử đăng nhập console text được trước bước chuyển.

### Bước 1 — Ghi trạng thái ban đầu

```bash
systemctl get-default
systemctl is-active graphical.target multi-user.target
systemctl status display-manager.service --no-pager
```

Ghi default ban đầu vào sổ lab, không chỉ giữ trong biến shell có thể mất khi phiên bị dừng. Trên Desktop, graphical và multi-user cùng active là điều bình thường.

### Bước 2 — Từ console text, chuyển tới multi-user

```bash
sudo systemctl isolate multi-user.target
```

Không chạy lệnh này từ một terminal trong desktop rồi ngạc nhiên khi cửa sổ biến mất. Đừng dựa vào SSH là đường phục hồi duy nhất vì isolate có thể ảnh hưởng các unit liên quan.

Sau chuyển, đăng nhập lại console nếu cần và kiểm tra:

```bash
systemctl is-active multi-user.target
systemctl is-active graphical.target
systemctl status display-manager.service --no-pager
systemctl get-default
```

Mục tiêu thường thấy là multi-user active, graphical/display manager không còn active theo cấu hình thông thường. Giá trị default vẫn phải được giải thích theo giá trị ban đầu; lệnh isolate không đổi nó.

Đừng coi mọi service còn chạy là lỗi, vì có quan hệ phụ thuộc và ngoại lệ isolate. Nếu trạng thái khác dự kiến, đọc unit/drop-in và các job/log trước khi cưỡng bức dừng thêm.

### Bước 3 — Quay lại môi trường đồ họa

Từ console text:

```bash
sudo systemctl isolate graphical.target
```

Kiểm tra màn hình đăng nhập và vào một phiên mới. Việc quay lại target không phục hồi cửa sổ hoặc dữ liệu chưa lưu của phiên đã bị kết thúc.

Nếu GUI không xuất hiện, console vẫn là đường điều tra:

```bash
systemctl status display-manager.service --no-pager
journalctl -b -u display-manager.service --no-pager -n 80
```

Giữ phạm vi chẩn đoán vào unit lỗi; không cài lại toàn bộ desktop hoặc đổi kernel chỉ vì một lần chuyển target không như mong muốn.

## 9. Lab B — Đặt mặc định boot dòng lệnh và khôi phục

Phần này có thể làm trên Desktop lab có console. Với Server đã mặc định multi-user, chỉ cần đọc trạng thái; không cần cài GUI hoặc tạo thay đổi không có mục tiêu.

### Bước 1 — Ghi target mặc định cũ

```bash
systemctl get-default
```

Lưu tên đầy đủ, ví dụ `graphical.target`, vào ghi chép ngoài phiên sắp reboot. Nếu default đã là một target tùy chỉnh, phải hiểu vai trò của nó trước khi thay bằng target thông thường.

### Bước 2 — Đổi default cho các lần boot tiếp theo

```bash
sudo systemctl set-default multi-user.target
systemctl get-default
```

GUI hiện tại có thể vẫn chạy. Đây là kết quả đúng nếu chưa có thao tác runtime làm dừng nó. Không chạy `isolate` chỉ để làm màn hình thay ngay nếu mục tiêu chỉ là thử lần boot sau.

Sau khi lưu công việc và chuẩn bị console, reboot VM lab có chủ đích:

```bash
sudo reboot
```

Đăng nhập ở console text, rồi kiểm tra default, active targets và display manager. Một máy không có GUI lúc boot chưa chứng minh target đúng; có thể có lỗi khác nên cần bằng chứng các unit liên quan.

### Bước 3 — Khôi phục đúng default ban đầu

Nếu đã ghi default cũ là graphical:

```bash
sudo systemctl set-default graphical.target
systemctl get-default
```

Muốn chuyển ngay về GUI mà không reboot, dùng isolate graphical theo điều kiện Lab A. Muốn kiểm tra chính sách boot, thực hiện một lần reboot có kế hoạch và xác minh lại.

Nếu default cũ là target khác, dùng đúng tên cũ đã ghi. Không gọi `systemctl default` rồi kỳ vọng quay về graphical trong khi default hiện vẫn là multi-user; lệnh đó đi tới cấu hình default đang có, không nhớ ý định trước đây của người học.

Không đặt `rescue.target` hoặc `emergency.target` làm default lâu dài chỉ để thử một lần cứu hộ. Dùng override một lần ở phần tiếp theo giúp không thay chính sách boot thông thường.

## 10. Lab C — Chọn target cho một lần boot qua GRUB

Điều kiện: VM lab có GRUB, console và một mục Ubuntu đang boot tốt. Lưu công việc trước khi reboot.

1. Mở menu GRUB bằng cách phù hợp cấu hình máy.
2. Chọn mục Ubuntu cần thử và nhấn `e` nếu quyền GRUB cho phép.
3. Tìm dòng bắt đầu bằng lệnh nạp kernel Linux, thường là `linux` ở cấu hình Ubuntu tương ứng.
4. Giữ các tham số root và phần khác, thêm vào cuối dòng:

```text
systemd.unit=multi-user.target
```

5. Nếu đã có một `systemd.unit=` khác trên dòng đó, thay có chủ đích thay vì giữ nhiều giá trị mâu thuẫn.
6. Boot bằng phím hướng dẫn trên màn hình, thường Ctrl+X hoặc F10.

Sau đăng nhập, kiểm tra `/proc/cmdline`, `get-default` và các target active. Mục tiêu là hiểu lần boot bị override trong khi default trên đĩa không đổi.

Sửa ở menu GRUB thường chỉ ảnh hưởng lần boot đó. Lần boot tiếp theo không có tham số tạm sẽ theo default và cấu hình bình thường, trừ khi hệ còn một thay đổi bền vững khác. Không sửa `/etc/default/grub` để tạo một override cứu hộ lâu dài cho bài này.

## 11. Cứu hộ: chọn đúng mức và chuẩn bị đường truy cập

### 11.1. Khi nào dùng rescue, khi nào dùng emergency?

**Rescue** phù hợp khi cần môi trường bảo trì với mức khởi tạo cơ bản và ít dịch vụ hơn vận hành bình thường. Nó vẫn có thể bị ảnh hưởng bởi một mount được yêu cầu nhưng không thành công.

**Emergency** tối giản hơn, có thể hữu ích khi hệ chưa dựng được nền đủ cho rescue. Người quản trị phải tự xác định filesystem nào có mặt, root có writable không và log nào đọc được. Không mặc định Internet, DNS, SSH hay `/home` đã sẵn sàng.

Cả hai đều khác shell `(initramfs)` trước khi chuyển sang hệ gốc thật. Nếu đang trong initramfs shell mà systemd hệ đích chưa chạy, những lệnh `systemctl` của bài có thể không sử dụng được.

### 11.2. Lối vào một lần

Trên VM đã được chuẩn bị cho bài cứu hộ, có thể dùng cùng cách sửa dòng kernel trong GRUB để thêm một trong hai giá trị:

```text
systemd.unit=rescue.target
```

hoặc:

```text
systemd.unit=emergency.target
```

Chọn đúng một ca, không thêm cả hai. Cũng có lệnh runtime `systemctl rescue` và `systemctl emergency`, nhưng chúng chuyển ngay và có thể làm mất mạng/phiên; chỉ dùng từ console của môi trường có mục tiêu bảo trì rõ.

Không tạo lỗi fstab hoặc phá unit đang hoạt động chỉ để buộc máy rơi vào emergency. Việc quan sát target một lần đủ để học mô hình mà không cần làm hỏng khả năng boot.

### 11.3. Xác thực ở shell bảo trì tùy cấu hình

Một số đường rescue/emergency dùng `sulogin` và yêu cầu mật khẩu root. Ubuntu thông thường khuyến khích sudo và tài khoản root có thể bị khóa, nên không được hứa rằng mật khẩu người dùng sudo sẽ mở shell đó. Hành vi còn phụ thuộc unit, công cụ và cấu hình recovery của bản cài.

Nếu thấy thông báo root bị khóa hoặc không mở được console, ghi lại và dùng phương án phục hồi đã chuẩn bị, chẳng hạn boot bình thường trở lại hoặc media phục hồi phù hợp. Không tự bật mật khẩu root hoặc bỏ xác thực chỉ để một bài quan sát có được shell. [Ubuntu manpage sulogin](https://manpages.ubuntu.com/manpages/noble/man8/sulogin.8.html) giải thích vai trò chương trình đăng nhập single-user.

Recovery mode do menu Ubuntu cung cấp có thể chuẩn bị quy trình và công cụ riêng; không coi mọi entry recovery là bản sao chính xác của `systemd.unit=rescue.target` thuần túy.

### 11.4. Quan sát khi đã vào được môi trường được cho phép

Chỉ dùng các lệnh phù hợp có sẵn:

```bash
systemctl is-system-running
systemctl list-units --type=target --state=active --no-pager
findmnt --target /
lsblk -f
journalctl -b -p err --no-pager
```

Các lệnh đọc trạng thái giúp xác định mình đang ở đâu. Root read-only không phải lý do tự remount read-write; chỉ làm khi có công việc sửa cụ thể, hiểu đối tượng và có phương án bảo vệ dữ liệu.

Không chạy công cụ sửa filesystem trên vùng đang mount chỉ vì đang ở emergency. Trạng thái cứu hộ không tự làm mọi thao tác storage trở nên an toàn.

### 11.5. Rời môi trường cứu hộ

Nếu default bình thường đã được xác minh và nguyên nhân cần sửa đã xử lý theo quy trình tương ứng, có thể yêu cầu quay về default:

```bash
systemctl default
```

Trong shell root, không cần sudo; trong môi trường tài khoản thường còn dùng được thì cần quyền phù hợp. Lệnh này có thể tiếp tục gặp lỗi nếu dependency cốt lõi chưa được giải quyết.

Với ca chỉ dùng tham số tạm để quan sát, một lần reboot có chủ đích về mục GRUB không có override cũng có thể trở lại boot bình thường. Trước khi rời shell, bảo đảm không có thao tác ghi hoặc sửa chữa đang chạy. Không coi “thoát shell” là thao tác chắc chắn quay lại desktop trên mọi phiên bản; đọc hướng dẫn của môi trường hiện tại.

## 12. Chẩn đoán khi kết quả chuyển target khác mong muốn

| Hiện tượng | Điều cần phân biệt | Kiểm tra |
| --- | --- | --- |
| `get-default` là graphical nhưng không có GUI | Cấu hình boot khác trạng thái và package thật | Active targets, display manager và `/proc/cmdline` |
| `start multi-user.target` không dừng GUI | Start chỉ thêm/giữ các unit cần khởi động | Dùng đúng khái niệm isolate trong lab có console |
| Đổi default rồi màn hình chưa đổi | Set-default không chuyển runtime ngay | Giữ giải thích này hoặc boot thử theo kế hoạch |
| Isolate xong SSH mất | Unit/session không thuộc tập giữ lại | Console, dependency và log |
| Graphical target active nhưng display manager failed | Target active chưa là kiểm thử GUI | Unit failed, journal và cấu hình đồ họa |
| Không isolate được một target | Unit không cho phép hoặc bị mask/không tồn tại | `systemctl cat`, `show`, trạng thái mask |
| Vào rescue nhưng không có mạng | Không có cam kết mạng trong môi trường đó | Trạng thái unit/network theo nhu cầu phục hồi |
| Emergency có root read-write | Có thể đúng do đường chuyển vào | `findmnt`, thời điểm và cách vào target |
| Mật khẩu sudo không mở sulogin | Loại tài khoản/xác thực khác nhau | Cấu hình recovery và đường phục hồi chính thức |

Nếu chỉ một service lỗi, thường cần chẩn đoán service đó trước khi đổi target của cả hệ. Isolate là một công cụ thay tập vận hành, không phải nút sửa lỗi chung.

Không mask target hoặc sửa unit do gói cung cấp để ép một trạng thái tạm. Khi cần tùy chỉnh bền vững, phải thiết kế drop-in hoặc unit riêng cùng cách quay lại; bài này chỉ quan sát cấu trúc có sẵn và thay default thông qua công cụ hỗ trợ.

## 13. Bài thực hành và tiêu chí đối chiếu

### Đề bài

Trên Ubuntu VM lab, thực hiện phần quan sát cho mọi môi trường phù hợp. Nếu có Desktop, thực hiện một lần graphical → multi-user → graphical bằng console. Nếu chỉ có Server, ghi vì sao nhánh GUI không áp dụng.

Sau đó chọn một cách thử boot có mục tiêu:

- Đổi default sang multi-user rồi khôi phục đúng default ban đầu; hoặc
- Dùng `systemd.unit=multi-user.target` tạm ở GRUB để quan sát override một lần.

Nhánh rescue/emergency chỉ thực hiện khi lab đã có đường truy cập được chuẩn bị và hiểu chính sách xác thực; nếu không, đọc unit cùng mô tả và ghi phần chưa thực hành. Không tắt bảo vệ hoặc bật root chỉ để hoàn thành ô kiểm tra.

### Mẫu kết quả

| Mốc | Default được cấu hình | Targets active quan trọng | Display manager | Bằng chứng |
| --- | --- | --- | --- | --- |
| Trước thử | Tự điền | Tự điền | Tự điền/N/A | Thời điểm, đầu ra |
| Sau isolate hoặc boot override | Tự điền | Tự điền | Tự điền/N/A | Lệnh hoặc tham số đã dùng |
| Sau khôi phục | Tự điền | Tự điền | Tự điền/N/A | Kết quả truy cập và chức năng |

### Tiêu chí đạt

- Giải thích được vì sao nhiều target cùng active.
- Không nhầm default với tập target active hoặc desktop thật.
- Phân biệt `start`, `isolate`, `set-default` và tham số boot một lần.
- Có console và lưu công việc trước thao tác dừng phiên.
- Khôi phục đúng trạng thái ban đầu sau ca lab.
- Với rescue/emergency, mô tả đúng giới hạn mạng, mount và xác thực thay vì suy từ tên target.

## 14. Tự kiểm tra kiến thức

1. **Graphical và multi-user cùng active có mâu thuẫn không?** Không; graphical kéo theo nền multi-user trong cấu hình thông thường.
2. **`set-default multi-user.target` có dừng GUI ngay không?** Không; nó thay lựa chọn boot mặc định, không tự isolate runtime.
3. **`start multi-user.target` có tương đương tắt desktop không?** Không; start không thực hiện toàn bộ hành vi dừng unit ngoài tập như isolate.
4. **Server đặt default graphical có tự được cài GNOME không?** Không; package và display manager cần tồn tại, hoạt động đúng.
5. **Emergency luôn mount root read-only và không bao giờ writable phải không?** Không; trạng thái phụ thuộc đường đi tới target.
6. **Có thể trông chờ SSH để rời rescue trong mọi trường hợp không?** Không; mạng/SSH có thể bị dừng hoặc chưa được khởi tạo.
7. **Mật khẩu người dùng sudo có luôn là mật khẩu sulogin không?** Không; cần hiểu chính sách tài khoản và môi trường cứu hộ của bản cài.
8. **Muốn thử một lần vào multi-user có bắt buộc sửa default lâu dài không?** Không; có thể dùng override `systemd.unit=` tạm đúng chặng boot.

Khi hiểu target là một đồ thị tổ chức unit và tách rõ runtime với chính sách boot, người quản trị có thể chọn môi trường làm việc hoặc cứu hộ đúng mục tiêu. Đây là nền để chẩn đoán dịch vụ, lỗi đồ họa và sự cố khởi động Ubuntu mà vẫn giữ được đường quay lại trạng thái hoạt động.