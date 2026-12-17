# Đồng bộ thời gian bằng systemd-timesyncd hoặc chrony

Một đồng hồ hiển thị “đúng giờ” chưa chứng minh máy đang đồng bộ với nguồn đáng tin. Ngược lại, một máy lệch vài giờ có thể chỉ đang hiển thị sai múi giờ, trong khi thời điểm UTC vẫn chính xác.

Quản trị thời gian trên Ubuntu cần phân biệt **thời gian hệ thống, cách hiển thị theo múi giờ, đồng hồ phần cứng và dịch vụ đồng bộ**. Sau đó mới chọn systemd-timesyncd hoặc chrony, cấu hình nguồn phù hợp và đọc bằng chứng từ chính dịch vụ đang điều chỉnh đồng hồ.

Bài học hướng tới đồng bộ **máy khách**. Không yêu cầu mở máy thành NTP server cho mạng khác, không ép đổi thời gian trên hệ thống đang phục vụ và không cố tạo sai lệch lớn để thử nghiệm.

## Mục tiêu và điều kiện

Sau bài học, bạn có thể:

- Phân biệt timezone với sai lệch của đồng hồ.
- Nhận diện dịch vụ đang giữ thời gian thay vì đoán theo bản Ubuntu.
- Cấu hình nguồn timesyncd bằng drop-in hoặc nguồn chrony theo cơ chế file thực tế.
- Hiểu khác biệt giữa dịch vụ đang chạy, có nguồn và đã đồng bộ.
- Đọc timedatectl, timesync-status, chronyc tracking và sources.
- Phân biệt step, slew, offset, reach và stratum ở mức quản trị.
- Chẩn đoán thiếu DNS/route, nguồn không được chọn, NTS hoặc trạng thái mất đồng bộ.
- Kiểm tra tính bền vững sau reboot và ghi giới hạn của kết luận.

Phần đầu chỉ đọc. Phần cấu hình dành cho VM/máy lab được phép thay đổi dịch vụ thời gian, có nguồn NTP được cấp và có cách khôi phục. Những ví dụ `ntp1.lab.example`, `ntp2.lab.example` và địa chỉ documentation không phải server có sẵn để dùng trên Internet.

## 1. Bốn lớp thời gian cần tách

| Lớp | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| System clock | Thời gian hệ điều hành dùng trong hoạt động bình thường | Thời điểm của máy lệch bao nhiêu so với nguồn? |
| Time zone | Quy tắc biểu diễn thời gian địa phương | UTC đúng nhưng cách hiển thị có phù hợp không? |
| RTC/hardware clock | Đồng hồ phần cứng hoặc đồng hồ ảo liên quan boot | Máy lấy mốc ban đầu từ đâu? |
| Dịch vụ đồng bộ | Đo và điều chỉnh system clock theo nguồn | Ai đang điều chỉnh và nguồn có được chấp nhận không? |

Một lệnh thay timezone không phải phép đồng bộ NTP. Một lần đặt giờ thủ công cũng không tạo dịch vụ duy trì độ chính xác về sau.

### Xem local time và UTC cạnh nhau

```bash
date --iso-8601=seconds
date -u --iso-8601=seconds
timedatectl status
```

Nếu local time và UTC khác theo đúng offset timezone, điều đó là bình thường. Không “chữa” chênh lệch này bằng cách đặt system clock lùi thêm cùng số giờ.

Ví dụ máy được cấu hình Asia/Ho_Chi_Minh có thể hiển thị local time khác UTC bảy giờ trong cùng thời điểm. Chỉ chọn timezone đó khi nó là yêu cầu của máy, không suy ra timezone của server từ ngôn ngữ người vận hành.

### RTC không thay thế nguồn đồng bộ

RTC giúp có một thời điểm ban đầu, nhưng có thể trôi hoặc bị đặt khác chính sách. Với VM, hypervisor và công cụ guest còn có thể tham gia cung cấp/điều chỉnh mốc thời gian.

Một dòng RTC trông đúng không chứng minh client NTP đang hoạt động. Ngược lại, không có RTC vật lý không có nghĩa không thể đồng bộ qua mạng.

Bài không yêu cầu chạy `hwclock --systohc`, đổi chế độ RTC hoặc đặt giờ tay. Những thao tác đó cần mục tiêu riêng và có thể tác động trạng thái boot sau.

### Hiển thị đúng chưa phải đo độ chính xác

So màn hình với điện thoại bằng mắt chỉ giúp phát hiện sai lệch lớn. Nó không đủ để xác nhận sai số mili giây, độ ổn định hoặc chất lượng nguồn.

Yêu cầu thực tế phải có tiêu chí phù hợp: máy trạm thông thường, máy phục vụ log phân tán và hệ thống đo thời gian chính xác cao không có cùng ngưỡng nghiệm thu.

## 2. Chọn dịch vụ dựa trên máy đang có

### Mặc định Ubuntu phụ thuộc phiên bản và lịch sử cài đặt

Tài liệu Ubuntu ghi nhận chrony thay systemd-timesyncd làm mặc định từ Ubuntu 25.10. Máy nâng cấp từ bản trước có thể vẫn giữ dịch vụ cũ, và image tùy chỉnh có thể dùng kiến trúc khác. [Giải thích đồng bộ thời gian của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/networking/about-time-synchronization/).

Do đó không dùng một câu “Ubuntu luôn có timesyncd” hoặc “Ubuntu luôn chạy chrony” làm điểm bắt đầu.

### So sánh ở mức sử dụng

| Nhu cầu | systemd-timesyncd | chrony |
|---|---|---|
| Client thời gian đơn giản | Có, với phạm vi SNTP của dịch vụ | Có |
| Công cụ quan sát chi tiết nhiều nguồn | Mức cơ bản phù hợp vai trò | Tracking, sources và thống kê phong phú |
| Vai trò NTP server cho máy khác | Không phải mục tiêu của dịch vụ | Có thể cấu hình riêng |
| NTS client | Không coi là tính năng tương đương chrony | Có hỗ trợ khi bản build/cấu hình phù hợp |
| Cấu hình trong bài | Drop-in [Time] | Nguồn server/pool theo file được nạp |

Timesyncd là dịch vụ tối giản triển khai SNTP; các trường hợp cần đầy đủ khả năng NTP cần được đánh giá riêng. [Tài liệu systemd-timesyncd](https://www.freedesktop.org/software/systemd/man/latest/systemd-timesyncd.service.html).

Không thay một dịch vụ đang đáp ứng yêu cầu chỉ để công cụ giống ví dụ. Có thể hoàn thành nhánh quan sát bằng dịch vụ hiện hữu.

### Một cơ chế điều chỉnh đồng hồ chính

Không để hai daemon độc lập cùng điều chỉnh system clock ngoài ý định. Ngoài timesyncd/chrony, cần lưu ý ntpd/ntpsec hoặc cơ chế đồng bộ của nền tảng ảo hóa.

“Có hai gói được cài” khác “hai tiến trình cùng điều chỉnh”. Kiểm tra trạng thái và kiến trúc trước khi dừng bất kỳ dịch vụ nào.

Trên VM/container, một tiến trình có thể không có quyền điều chỉnh hoặc được chạy ở chế độ chỉ quan sát. Cần biết vai trò thật thay vì chỉ thấy tên process.

### chronyd và chronyc khác nhau

`chronyd` là daemon làm công việc đồng bộ. `chronyc` là client để quan sát hoặc gửi lệnh quản trị cho daemon.

Có binary chronyc không chứng minh chronyd đang chạy. Chronyc trả một lỗi kết nối cục bộ không tự chứng minh NTP server upstream không phản hồi.

## 3. Chụp trạng thái trước thay đổi

```bash
hostname
date --iso-8601=seconds
date -u --iso-8601=seconds
timedatectl status
systemctl --no-pager --full status systemd-timesyncd.service
systemctl --no-pager --full status chrony.service
```

Tên unit chrony.service là cách thường gặp trên Ubuntu; hệ thống khác có thể đặt tên khác. Nếu một unit không tồn tại, ghi nhận thay vì tạo hoặc enable nó để làm danh sách đầy đủ.

### Ghi phiên bản và trạng thái khởi động

```bash
dpkg-query -W systemd-timesyncd chrony
systemctl is-enabled systemd-timesyncd.service
systemctl is-enabled chrony.service
```

Một package chưa cài hoặc một unit inactive có thể khiến lệnh trả mã khác 0. Đó là dữ kiện để chọn nhánh, không phải lý do bỏ qua output.

Active nói trạng thái đang chạy; enabled nói cơ chế kích hoạt theo cấu hình. Cả hai đều chưa chứng minh đã nhận nguồn thời gian hợp lệ.

### Phân biệt ba trạng thái dễ bị trộn

| Mốc | Bằng chứng phù hợp |
|---|---|
| Dịch vụ đã khởi động | Trạng thái unit/process |
| Có nguồn được khai báo và liên lạc | Công cụ nguồn/log của daemon |
| Đồng hồ đã được đồng bộ theo tiêu chí | Trạng thái sync và thông số tracking/offset/freshness |

Một daemon có thể active nhưng chưa có nguồn khả dụng. Một nguồn liên lạc được cũng chưa chắc được chọn hoặc đủ chất lượng.

### Đọc timedatectl đúng vai trò

Dòng `NTP service: active` không đồng nghĩa `System clock synchronized: yes`, và synchronized yes cũng chưa phải chứng nhận đáp ứng một SLA cụ thể.

`timedatectl` là công cụ xem/đổi thiết lập thời gian, không phải daemon tự gửi NTP. Lệnh `set-ntp true` có thể enable/start dịch vụ đồng bộ đã được hệ thống nhận biết; không bảo đảm luôn chọn timesyncd. [Tài liệu timedatectl](https://www.freedesktop.org/software/systemd/man/latest/timedatectl.html).

Trong bước chụp ban đầu, không gọi set-ntp chỉ để làm dòng trạng thái chuyển màu.


## 4. Chọn nguồn và hiểu đường mạng

### Nguồn phải phù hợp chính sách

Một môi trường có thể dùng:

| Môi trường | Nguồn thường được quản lý theo yêu cầu |
|---|---|
| Doanh nghiệp | NTP/NTS nội bộ, nguồn được nhóm hạ tầng cấp |
| Cloud | Nguồn do nền tảng khuyến nghị hoặc được tổ chức cấu hình |
| Lab kín | Server thời gian lab hoặc một nguồn được chuẩn bị riêng |
| Máy cá nhân | Mặc định của bản phân phối hoặc nguồn được chủ máy chọn |

Không thay mọi nguồn bằng một server công cộng chỉ vì nó phản hồi một lần. Nguồn phải có quyền truy cập, đặc tính và độ tin cậy phù hợp.

Nếu chọn nhiều hostname cùng trỏ một địa chỉ hoặc cùng phụ thuộc một nguồn phía sau, bạn chưa chắc có nhiều nguồn độc lập.

### DNS và route là điều kiện khác với đồng bộ

Với một hostname nguồn đã được cấp:

```bash
getent ahosts ntp1.lab.example
```

Nếu tên không có địa chỉ, điều tra resolver trước. Nếu đã có IP, kiểm tra route phù hợp bằng địa chỉ thực của nguồn.

Không dùng ping thành công làm bằng chứng NTP hoạt động. NTP client thông thường cần trao đổi UDP tới dịch vụ thời gian, còn ICMP là giao thức khác.

Không dùng một công cụ DNS như dig để “hỏi giờ NTP”. DNS chỉ tìm địa chỉ/tên liên quan, không cung cấp phép đo thời gian của NTP client.

### Firewall và port theo chức năng

| Luồng | Vai trò |
|---|---|
| UDP tới port NTP của nguồn, thường 123 | Trao đổi thời gian NTP |
| TCP NTS-KE, thường 4460 khi dùng NTS | Thiết lập khóa bảo vệ cho NTS |
| Giao tiếp chronyc tới daemon cục bộ | Quan sát/quản trị chronyd, khác NTP upstream |

Không mặc định mọi client phải mở UDP 123 inbound cho toàn Internet. Chính sách cần cho phép luồng client và phản hồi phù hợp; vai trò server là cấu hình riêng.

Nếu NTS được dùng, chỉ cho phép UDP NTP có thể chưa đủ vì còn bước key exchange. Đọc cấu hình và endpoint thực, không mở port rộng theo một danh sách chung.

### NTS bảo vệ dữ liệu thời gian nhưng có phụ thuộc TLS

Chrony có thể dùng `nts` với nguồn hỗ trợ, bao gồm bước NTS-KE dựa trên TLS. Tên/chứng chỉ, trust store, đường tới NTS-KE và mốc thời gian ban đầu đều có thể liên quan.

Ubuntu mới có cấu hình NTS và cơ chế bootstrap được tài liệu mô tả; không sao chép hoặc xóa các file đi kèm trước khi hiểu chúng. [Hướng dẫn chrony và NTS trên Ubuntu](https://ubuntu.com/os/docs/latest/how-to/networking/time/chrony-client/).

Không thêm tùy chọn bỏ kiểm tra chứng chỉ như cách chữa mặc định khi thời gian sai. Cần một cơ chế bootstrap/nguồn được tổ chức chấp nhận thay vì vô hiệu hóa xác thực để có trạng thái synchronized.

## 5. Nhánh A: cấu hình systemd-timesyncd

Nhánh này dành cho máy lab **đã chọn timesyncd** làm client chính. Nếu chrony hiện đang phục vụ đúng yêu cầu, không cần thực hiện nhánh này.

### Đọc cấu hình và nguồn đang có

```bash
systemctl --no-pager --full status systemd-timesyncd.service
timedatectl timesync-status
timedatectl show-timesync --all
journalctl -b -u systemd-timesyncd.service --no-pager -n 120
```

`timesync-status` và `show-timesync` là các lệnh dành riêng cho timesyncd. Trên một máy dùng chrony, lỗi từ chúng không tự có nghĩa hệ thống không đồng bộ.

Ở phiên bản systemd hỗ trợ, có thể xem các file cấu hình theo cơ chế công cụ:

```bash
systemd-analyze cat-config systemd/timesyncd.conf
```

Lệnh cat-config hỗ trợ xem main file cùng drop-in theo cơ chế cấu hình tương ứng. [Tài liệu systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html). Nếu không hỗ trợ, đọc main file và các drop-in thực tế theo tài liệu cục bộ. Không chỉ mở main file rồi bỏ qua override.

### Tạo drop-in có chủ đích

Trong VM lab đã được phép đổi nguồn:

```bash
sudo install -d -m 755 /etc/systemd/timesyncd.conf.d
sudoedit /etc/systemd/timesyncd.conf.d/60-lab-time.conf
```

Nếu tên file đã tồn tại hoặc được công cụ quản lý khác sở hữu, đọc/giữ bản sao trước khi sửa; không ghi đè một cấu hình không thuộc ca lab.

Nội dung minh họa:

```ini
[Time]
NTP=
NTP=ntp1.lab.example ntp2.lab.example
FallbackNTP=
```

Chỉ dùng khi hai hostname đã là nguồn thời gian thật của lab. Đây không phải server công cộng mặc định.

### Ý nghĩa của reset danh sách

`NTP=` rỗng xóa các gán danh sách trước đó ở lớp cấu hình tương ứng, rồi dòng sau thêm hai nguồn lab. `FallbackNTP=` rỗng thể hiện ca này không dùng danh sách fallback được gán trước.

Tuy nhiên, timesyncd còn có thể nhận nguồn theo interface từ networkd/DHCP. Drop-in này không phải một lời hứa đã loại mọi nguồn động khỏi hệ thống.

Nếu yêu cầu “chỉ dùng nguồn nội bộ”, cần đối chiếu cả per-link/DHCP và xử lý ở nguồn quản lý thích hợp. Không thêm một file local rồi mặc định mọi đường cung cấp server khác biến mất.

### Fallback không chỉ là server kế tiếp sau timeout

FallbackNTP được dùng theo điều kiện khi không có thông tin nguồn khác thích hợp được biết trong cơ chế tài liệu mô tả. Nó không đơn giản là lời hứa “server chính không trả lời thì luôn chuyển ngay sang fallback”.

Các nguồn global/per-link và quy tắc kết hợp cần được đọc theo cấu hình thực tế. [Tài liệu timesyncd.conf](https://www.freedesktop.org/software/systemd/man/latest/timesyncd.conf.html).

Đừng dựa vào tên FallbackNTP để thiết kế một cơ chế dự phòng mà chưa kiểm tra runtime.

### Khởi động hoặc nạp cấu hình trong phạm vi lab

Trước khi dùng lệnh sau, xác nhận không còn cơ chế khác cùng điều chỉnh clock và việc timesyncd step khi sai lệch lớn là chấp nhận được trong lab.

Nếu dịch vụ đã chạy và chỉ sửa cấu hình:

```bash
sudo systemctl restart systemd-timesyncd.service
```

Nếu máy lab đã chọn dịch vụ này nhưng nó chưa được kích hoạt theo boot:

```bash
sudo systemctl enable --now systemd-timesyncd.service
```

Không chạy cả hai như một chuỗi bắt buộc. Chọn theo trạng thái. Không unmask một dịch vụ bị chặn bởi chính sách mà chưa xác định lý do.

Việc cài/chuyển package có thể giải quyết xung đột dịch vụ và tự thay đổi trạng thái; đó là thay đổi riêng, không nằm trong các lệnh đọc đầu bài.

### Xác minh sau thay đổi

```bash
systemctl --no-pager --full status systemd-timesyncd.service
timedatectl status
timedatectl timesync-status
timedatectl show-timesync --all
journalctl -b -u systemd-timesyncd.service --no-pager -n 120
```

Kiểm tra server thực tế, thời điểm nhận mẫu và trạng thái đồng bộ. Không yêu cầu kết quả chuyển sang yes ngay ở mili giây sau restart; dịch vụ cần phân giải tên, liên lạc và đo.

Nếu không đồng bộ, giữ log rồi theo nhánh chẩn đoán. Restart liên tục làm reset tiến trình quan sát mà không sửa DNS hoặc đường mạng.

## 6. Đọc bằng chứng timesyncd

### Dịch vụ đang chạy và server đã được chọn

Output có thể cho biết server name/address cùng thông số như offset, delay, jitter hoặc poll interval tùy phiên bản.

Ghi server thực tế để biết nó đến từ cấu hình bạn dự kiến hay từ một nguồn per-link khác. Chỉ đọc hai hostname trong drop-in chưa đủ chứng minh runtime dùng chúng.

### Offset nhỏ không phải bảo đảm vĩnh viễn

Một offset quan sát được phản ánh trạng thái phép đo/điều chỉnh tại thời điểm. Độ chính xác còn liên quan chất lượng nguồn và đường truyền.

Một lần đồng bộ thành công rồi mất mạng lâu cần được đánh giá khác việc đang có mẫu mới ổn định. Ghi cả freshness của dữ liệu.

### Boot có mốc gần đúng khác đồng bộ chính xác

Timesyncd có cơ chế lưu mốc thời gian để giúp clock không quay về quá xa sau reboot, nhất là máy không có RTC tốt. Cơ chế đó không thay cho việc đã nhận nguồn chính xác trong boot hiện tại.

Tài liệu cũng phân biệt việc đặt mốc sớm với chờ tới đồng bộ thực sự. Không coi một target boot đã đạt là bằng chứng dịch vụ phụ thuộc thời gian đã có độ chính xác mong muốn. [Luồng boot của timesyncd](https://www.freedesktop.org/software/systemd/man/latest/systemd-timesyncd.service.html).

Nếu ứng dụng cần thời gian đã đồng bộ trước khi chạy, phải thiết kế readiness/dependency đúng với môi trường; không chỉ thêm một sleep cố định.


## 7. Nhánh B: quan sát chrony trước khi cấu hình

Nhánh này dành cho máy lab đã chọn chrony/chronyd làm daemon chính.

### Chụp trạng thái chrony

```bash
systemctl --no-pager --full status chrony.service
chronyc -N tracking
chronyc -N sources -v
chronyc -N sourcestats -v
journalctl -b -u chrony.service --no-pager -n 160
```

`-N` hiển thị tên/IP nguồn nguyên bản được cấu hình, thay vì tên có thể nhận từ reverse DNS. Nếu phiên bản không có tùy chọn này, dùng `-n` để giữ địa chỉ số và đối chiếu với cấu hình.

Chronyc có thể kết nối Unix socket cục bộ hoặc loopback. Lỗi không liên lạc được daemon trước hết hướng tới daemon/socket/quyền, không tự chứng minh NTP server upstream không phản hồi.

Không bật quyền command từ xa chỉ để đọc trạng thái local. Trong bài, chỉ cần giao tiếp cục bộ với daemon của máy đang kiểm tra.

### Đọc tracking theo câu hỏi quản trị

Một output minh họa được rút gọn:

```text
Reference ID    : C0000235 (ntp1.lab.example)
Stratum         : 3
Ref time (UTC)  : Tue Dec 15 08:30:00 2026
System time     : 0.000120000 seconds slow of NTP time
Last offset     : -0.000080000 seconds
RMS offset      : 0.000350000 seconds
Frequency       : 2.400 ppm slow
Root delay      : 0.004000000 seconds
Root dispersion : 0.001000000 seconds
Update interval : 64.0 seconds
Leap status     : Normal
```

Đây là dữ kiện tự tạo để đọc, không phải kết quả trên máy bạn.

| Trường | Câu hỏi cần đặt |
|---|---|
| Reference ID | Máy đang theo reference nào? Có đúng nguồn dự kiến không? |
| Stratum | Máy ở tầng logic nào so với nguồn tham chiếu? |
| Ref time | Thông tin reference còn mới theo yêu cầu không? |
| System time | Còn bao nhiêu correction và hướng lệch theo báo cáo? |
| Last offset/RMS offset | Mẫu gần nhất và ước lượng lịch sử nói gì? |
| Frequency | Daemon đang ước lượng/bù tốc độ trôi của đồng hồ ra sao? |
| Root delay/dispersion | Đường tham chiếu có độ trễ/độ không chắc chắn nào? |
| Leap status | Trạng thái đồng bộ và leap có phù hợp không? |

Không dùng stratum thấp một mình làm bằng chứng độ chính xác. Không dùng một offset đẹp ngay sau điều chỉnh để khẳng định máy đã ổn định dài hạn.

Các thông số tracking được mô tả trong tài liệu chronyc; đây là góc nhìn của daemon theo các nguồn và mô hình đo của nó. [Tài liệu tracking của chrony](https://chrony-project.org/doc/latest/chronyc.html#tracking).

### Không cộng nhầm các giá trị offset

`System time` và `Last offset` không phải hai khoản sai số độc lập để cộng máy móc. Chúng mô tả những góc nhìn khác nhau của trạng thái correction/ước lượng.

Trong output tự tạo, `0.000120000` giây tương đương `0.120` mili giây. Khi đổi đơn vị, ghi rõ giây, ms, us hoặc ns; một lỗi nghìn lần có thể làm báo cáo hoàn toàn sai.

Ngưỡng chấp nhận phải do yêu cầu của hệ thống quyết định. Bài không đặt một con số mili giây làm chuẩn chung cho mọi workload.

### Đọc sources theo trạng thái chọn nguồn

```bash
chronyc -N sources -v
```

Output minh họa:

```text
MS Name/IP address         Stratum Poll Reach LastRx Last sample
===============================================================================
^* ntp1.lab.example             2   6   377    11   -120us[-140us] +/- 3ms
^+ ntp2.lab.example             2   6   377    23   +350us[+330us] +/- 4ms
^? ntp3.lab.example             0   6     0     -       +0ns[+0ns] +/- 0ns
```

Cặp ký tự đầu chứa loại nguồn và trạng thái lựa chọn. Dấu `^` biểu thị server, còn `*` biểu thị nguồn tốt nhất đang được chọn. `+` là nguồn được kết hợp, `-` là nguồn có thể chọn nhưng hiện không dùng.

Những dấu `?`, `x` hoặc `~` cần được điều tra theo nguyên nhân không đủ điều kiện, không phù hợp các nguồn khác hoặc biến động. Không gắn một nguyên nhân duy nhất cho mọi dấu hỏi.

`Poll` là số mũ cơ số 2 của khoảng giây; `6` tương ứng khoảng `64` giây. `Reach` được in dạng bát phân; `377` thể hiện phản hồi hợp lệ trong tám poll gần nhất theo thanh ghi. Reach tốt chưa chứng minh nguồn được chọn hoặc mọi mẫu đủ chất lượng để điều chỉnh. [Tài liệu sources của chrony](https://chrony-project.org/doc/latest/chronyc.html#sources).

### Mới khởi động khác mất đồng bộ lâu

Ngay sau start, source có thể chưa có đủ mẫu. Một ảnh chụp `?` ở thời điểm ấy khác việc vẫn `?` sau một khoảng quan sát có ý nghĩa cùng lỗi liên lạc trong log.

Ghi thời điểm daemon start và tuổi mẫu. Không restart liên tục mỗi khi chưa thấy `*`; bạn có thể làm mất lịch sử đo cần thiết để nguồn được đánh giá.

Ngược lại, đừng chờ vô hạn nếu log đã chỉ rõ hostname không phân giải, NTS thất bại hoặc không có đường ra.

### Sourcestats bổ sung điều gì?

```bash
chronyc -N sourcestats -v
```

Lệnh cung cấp lịch sử mẫu và ước lượng cho từng nguồn. Nó hữu ích khi bạn cần giải thích vì sao một nguồn vừa liên lạc được chưa có độ ổn định như nguồn khác.

Không dùng một cột duy nhất để xếp hạng server. Đối chiếu cùng tracking, sources, tình trạng mạng và yêu cầu dịch vụ.

## 8. Cấu hình nguồn chrony có chủ đích

### Xác nhận file nào được nạp

Ubuntu thường dùng `/etc/chrony/chrony.conf` cùng các directive include/confdir/sourcedir do package cấu hình. Chỉ tạo một file ở sources.d chưa đủ nếu daemon không được chỉ dẫn đọc thư mục đó.

Đọc unit để biết daemon dùng config/options nào:

```bash
systemctl cat chrony.service
```

Nếu file cấu hình thật là đường dẫn Ubuntu thông thường, một phép kiểm tra cú pháp/in cấu hình là:

```bash
sudo chronyd -p -f /etc/chrony/chrony.conf
```

`-p` in cấu hình rồi thoát, có thể hỗ trợ đọc cả phần include; nó không chạy một daemon chỉnh giờ thứ hai. Xác nhận tùy chọn ở phiên bản cục bộ trước khi dùng. [Tài liệu chronyd](https://chrony-project.org/doc/latest/chronyd.html).

Nếu unit dùng file khác, thay đúng đường dẫn đó. Không khởi động `chronyd` trần trong terminal để kiểm tra trong khi daemon chính đang chạy.

### Ca nguồn lab

Ca giả định có hai nguồn NTP nội bộ thật:

```text
ntp1.lab.example
ntp2.lab.example
```

Cả hai đã được nhóm lab xác nhận, DNS và luồng UDP NTP phù hợp. Ca không mặc định hai nguồn có NTS.

Nếu cấu hình hiện tại đã nạp `/etc/chrony/sources.d` bằng `sourcedir` phù hợp, có thể tạo một file nguồn local riêng:

```bash
sudoedit /etc/chrony/sources.d/60-lab.sources
```

Nội dung:

```text
server ntp1.lab.example iburst
server ntp2.lab.example iburst
```

Nếu thư mục hoặc directive chưa có, lựa chọn nơi quản lý nguồn cần được chuẩn bị theo cấu hình thật. Đừng tạo cây file rồi mặc định daemon tự tìm mọi file trong đó.

### Server khác pool

`server` mô tả một nguồn server theo hostname/IP. `pool` phù hợp một tên được dùng để lấy nhiều nguồn theo cơ chế pool.

Không đổi server thành pool chỉ vì muốn “nhiều hơn”, hoặc liệt kê nhiều alias cùng một IP rồi coi đã có dự phòng độc lập.

`iburst` hỗ trợ thu thập mẫu ban đầu nhanh hơn theo cơ chế chrony; nó không là lệnh step và không bảo đảm một SLA độ chính xác. [Tham chiếu nguồn server/pool của chrony](https://chrony-project.org/doc/latest/chrony.conf.html).

### Không vô tình giữ nguồn ngoài ý định

Thêm hai dòng local không xóa những nguồn cũ trong main config, file sources khác hoặc nguồn động.

Nếu lab cần chỉ dùng nội bộ, lập danh sách tất cả nguồn được khai báo và nguồn runtime. Giữ bản sao và xử lý từng nguồn theo quyền sở hữu, không xóa toàn bộ cấu hình vendor để có một danh sách ngắn.

Một mạng khác có thể chủ đích kết hợp nguồn nội bộ và nguồn ngoài. Điều quan trọng là source set có đúng thiết kế, không phải càng ít càng tốt.

### Nguồn từ DHCP

Package Ubuntu có thể nạp nguồn NTP được DHCP cung cấp qua file/thư mục runtime theo cấu hình. Đừng coi mọi source runtime không có trong file bạn vừa sửa là daemon tự chọn sai.

Đối chiếu directive nguồn động và hệ thống tạo file. Nếu chính sách cần loại nguồn DHCP, thay đúng nguồn quản lý với đầy đủ ảnh hưởng thay vì xóa file runtime vốn sẽ được tạo lại. [Hướng dẫn nguồn chrony trên Ubuntu](https://ubuntu.com/os/docs/latest/how-to/networking/time/chrony-client/).

### Nạp lại sources hay restart?

Khi phiên bản hỗ trợ và thay đổi thuộc các file được nạp qua sourcedir:

```bash
sudo chronyc reload sources
```

Lệnh này không phải một cơ chế nạp lại mọi directive trong chrony.conf. Thay đổi các thiết lập khác có thể cần restart theo hướng dẫn bản cài.

Trước restart, đọc chính sách step ban đầu hiện có, vì khởi động lại daemon có thể làm một điều kiện “các update đầu” trở nên liên quan lại. Restart không nên là thao tác quan sát không tác động.

Sau thay đổi phù hợp:

```bash
chronyc -N tracking
chronyc -N sources -v
journalctl -b -u chrony.service --no-pager -n 160
```

Kiểm tra cả source thực sự được chọn và sự mới của mẫu. Không chỉ nhìn thông báo reload thành công.

### NTS là một ca nguồn riêng

Một source có tùy chọn:

```text
server ntp-nts.lab.example iburst nts
```

chỉ phù hợp nếu nguồn thực sự hỗ trợ NTS, chứng chỉ/trust đúng và các luồng mạng cần thiết được chuẩn bị.

Không thêm `nts` vào một server NTP thuần rồi coi thiếu đồng bộ là lỗi daemon. Cũng không gỡ `nts` để làm kết quả xanh khi chính sách yêu cầu xác thực.

Nếu cần chứng minh NTS, đọc báo cáo authdata của source theo phiên bản:

```bash
sudo chronyc -N authdata
```

Có nguồn được chọn và có dữ liệu xác thực là hai điều cần đối chiếu cùng nhau. Xác thực NTS không tự làm một nguồn thời gian có sai số bằng không.


## 9. Step, slew và việc điều chỉnh đồng hồ

### Slew: điều chỉnh dần

Daemon có thể làm đồng hồ chạy nhanh/chậm hơn để tiến về thời gian tham chiếu. Cách này khác việc nhảy ngay tới một timestamp mới.

Slew có thể mất thời gian nếu sai lệch lớn. “Chưa đạt tiêu chí ngay sau start” không tự có nghĩa cần ép step; trước hết phải có nguồn hợp lệ và đọc correction đang được thực hiện.

### Step: nhảy thời gian hệ thống

Step thay system clock một khoảng ngay lập tức. Nó có ích trong một số tình huống ban đầu nhưng có thể ảnh hưởng phần mềm dựa vào timestamp, lịch tác vụ hoặc hạn token.

Ví dụ một directive chrony để **đọc ý nghĩa**, không phải yêu cầu thêm vào mọi máy:

```text
makestep 1.0 3
```

Theo cơ chế directive, nó cho phép step khi correction vượt một giây trong phạm vi ba update đầu kể từ lúc daemon khởi động. `3` không phải ba giây, ba nguồn hay ba lần boot.

Chỉ thị này khác lệnh quản trị `chronyc makestep` dùng trên daemon đang chạy. Lệnh không tham số có thể biến correction đang slew thành một bước nhảy. Không dùng nó như một phép query.

Trước khi cho phép step, phải biết tác động tới workload và thời điểm thực hiện. Restart daemon cũng cần xét chính sách “update đầu” trong cấu hình; đó không phải thao tác quan sát trung tính.

### Đừng cố tạo sai lệch lớn để thực hành

Không cần chỉnh đồng hồ lùi nhiều phút, ngày hoặc năm để thấy daemon hoạt động. Việc đó có thể làm log khó đối chiếu, TLS lỗi hoặc các tác vụ chạy sai thời điểm.

Bài lab dùng trạng thái hiện có và dữ kiện tự tạo để giải thích. Nếu một chương trình thực sự cần kiểm thử clock jump, cần môi trường riêng và phạm vi thử khác.

### Timezone không phải một phép step theo nguồn NTP

Nếu UTC đúng nhưng local time sai, cần xem timezone. Nếu source cho thấy system clock sai so với reference, đó mới là nhánh đồng bộ.

Không cộng trừ offset timezone vào system clock để làm màn hình giống giờ địa phương. Một thay đổi như vậy có thể khiến UTC và mọi timestamp của dịch vụ sai.

### Slew/step không thay nguồn đúng

Nguồn sai vẫn có thể làm daemon điều chỉnh đồng hồ theo một thời gian sai. Do đó nghiệm thu phải xác nhận source identity/chính sách cùng trạng thái clock.

Một daemon hoạt động đúng thuật toán không tự chứng minh tổ chức đã chọn nguồn đáng tin. Nhiều nguồn còn cùng phụ thuộc một hạ tầng có thể cùng sai theo một hướng.

## 10. Đặt tiêu chí nghiệm thu có thể đo

Một kết luận tốt cần nhiều hơn “NTP active”.

| Tiêu chí | Bằng chứng |
|---|---|
| Đúng một cơ chế chính điều chỉnh clock | Unit/process/options và kiến trúc VM |
| Đúng bộ nguồn được phép | Cấu hình được nạp và source runtime |
| Có liên lạc gần đây | Tuổi mẫu, reach/log phù hợp |
| Có nguồn được chấp nhận | Source được chọn, trạng thái sync |
| Correction và độ không chắc chắn phù hợp | Tracking/status theo tiêu chí workload |
| Hoạt động sau boot | Chụp trước mọi thao tác thủ công |
| Ứng dụng đạt yêu cầu | Phép kiểm tra dịch vụ cụ thể |

Không yêu cầu offset tuyệt đối bằng không. Đo trên mạng luôn có giới hạn và thông số ước lượng phải được diễn giải theo công cụ.

### Ví dụ tiêu chí của một lab

Một lab có thể đặt yêu cầu minh họa:

- Daemon chính tự chạy sau boot.
- Source được chọn nằm trong danh sách lab cho phép.
- Có mẫu mới theo chu kỳ và không có lỗi liên lạc lặp.
- Chrony báo trạng thái đồng bộ phù hợp, correction còn lại nhỏ hơn ngưỡng của lab.
- Kết quả được chụp ở ít nhất hai thời điểm quan sát.

Ngưỡng số cụ thể phải được lab cung cấp. Đừng lấy một con số trên bài viết Internet làm cam kết cho cơ sở dữ liệu, hệ thống tài chính hoặc đo lường chính xác cao.

### Chờ chrony có giới hạn

Nếu mục tiêu cần một phép chờ ngắn có timeout:

```bash
chronyc waitsync 10 0.01 0 2
```

Trong cú pháp của chronyc, ví dụ cho tối đa mười lần kiểm tra, correction tối đa `0.01` giây, không đặt ngưỡng skew ở tham số thứ ba và khoảng hai giây giữa các lần. Nó kiểm tra trạng thái, không thêm source hoặc ép step.

Xác nhận trợ giúp phiên bản trước khi dùng. Một lần waitsync hết giới hạn không chỉ ra nguyên nhân; đọc tracking, sources và log để phân loại.

Không dùng waitsync không giới hạn trong health check mà không có kế hoạch timeout. Cũng không nhầm correction threshold của lệnh với một chứng nhận độ chính xác tuyệt đối so với UTC.

### Readiness của ứng dụng khác trạng thái unit

network-online không chứng minh NTP đã đồng bộ. Một unit daemon active cũng không chứng minh clock đã đạt tiêu chí.

Luồng cần phân biệt:

```text
link/route sẵn
  -> phân giải tên nguồn nếu cần
  -> trao đổi NTP/NTS
  -> có mẫu được chấp nhận
  -> source được chọn
  -> clock đạt tiêu chí
  -> ứng dụng có thể bắt đầu theo yêu cầu
```

Nếu dịch vụ phải chờ thời gian chính xác, dùng cơ chế readiness/dependency phù hợp với daemon và image. Không chỉ chèn sleep cố định rồi coi mọi lần boot đều được bảo đảm.

Các cơ chế time-set/time-sync của systemd cần được đọc theo nguồn đồng bộ đang dùng. Đừng enable một unit chờ timesyncd trên máy chrony chỉ để có cùng tên target trong ví dụ.

## 11. Chẩn đoán theo lớp

### Không nói được với daemon cục bộ

Nếu chronyc không kết nối daemon:

```bash
systemctl --no-pager --full status chrony.service
systemctl cat chrony.service
journalctl -b -u chrony.service --no-pager -n 160
```

Kiểm tra unit có chạy, options có đúng, socket/quyền có phù hợp không. Lỗi cục bộ này khác source upstream timeout.

Không mở command port ra mạng để chữa quyền truy cập local. Không chạy thêm chronyd trần để “có daemon” mà bỏ qua unit/package đang quản lý.

### Dịch vụ failed

Đọc log trước khi sửa. Các nhóm nguyên nhân có thể là:

| Nhóm | Dữ kiện cần tìm |
|---|---|
| Cú pháp/directive không hỗ trợ | File, dòng, version và thông báo parser |
| File/path/quyền | Đường dẫn cấu hình, state hoặc credential |
| Quyền chỉnh clock | Container/capability/options và chủ sở hữu clock |
| Xung đột daemon | Process/service khác và lỗi tài nguyên cụ thể |
| Unit/drop-in tùy chỉnh | ExecStart, sandbox và đường dẫn thực |
| Khởi động bị chặn | Mask/policy hoặc điều kiện unit |

Không chữa mọi lỗi bằng enable --now. Một unit đã failed vì cấu hình sai vẫn có thể failed lại sau enable.

### Không phân giải được hostname nguồn

```bash
getent ahosts ntp1.lab.example
```

Thay bằng nguồn thật. Nếu lookup không có địa chỉ, điều tra NSS/DNS/VPN theo môi trường.

Nếu lookup có địa chỉ, tiếp tục kiểm tra source daemon và đường mạng. Không coi lookup thành công là bằng chứng NTP/NTS trao đổi được.

### Có địa chỉ nhưng không có mẫu

Đối chiếu đúng IP được daemon dùng với route, chính sách UDP/NTS và log. Một hostname có nhiều địa chỉ có thể làm source thực tế khác địa chỉ bạn vừa ping.

Với chrony, source `?`/reach thấp hoặc log cụ thể là manh mối; với timesyncd, đọc server name/address và thông báo timeout.

Không dùng một lệnh UDP “connect” chung chung làm bằng chứng đã nhận NTP response hợp lệ. Công cụ daemon biết mẫu nào được chấp nhận, nên ưu tiên bằng chứng đó.

### Có reply nhưng source không được chọn

Reach có phản hồi không bảo đảm source được chấp nhận. Chrony còn đánh giá tình trạng đồng bộ của server, tính nhất quán và chất lượng đo.

Không ép một source bị `x` hoặc `~` thành nguồn đáng tin chỉ vì nó nằm gần máy. Kiểm tra sự khác biệt giữa các nguồn và chính sách; chỉ thay trust/prefer khi có yêu cầu được xác nhận.

### NTS-KE hoặc chứng chỉ thất bại

Tách bước phân giải, kết nối NTS-KE, trust/chứng chỉ và trao đổi NTP sau đó. UDP 123 hoạt động không thay cho bước key exchange.

Nếu clock quá sai làm kiểm tra TLS khó khăn, dùng cơ chế bootstrap được thiết kế cho môi trường. Không tự đặt `nocerttimecheck` hoặc tắt xác thực để bỏ qua triệu chứng.

### Có đồng bộ nhưng ứng dụng vẫn lỗi

Xem điều ứng dụng thật sự báo:

- Nó hiển thị timezone riêng hay timestamp UTC?
- Nó đang dùng token/chứng chỉ còn hợp lệ không?
- Lỗi có xảy ra trước khi clock đồng bộ trong boot không?
- Đó là lỗi tên, realm, certificate chain hoặc quyền truy cập không?
- Container/VM có đọc cùng clock và chính sách không?

Đồng bộ thời gian đúng có thể giải quyết một điều kiện, nhưng không sửa mọi lỗi TLS/Kerberos bằng chính nó.

### Snapshot, suspend và clock nền tảng

VM resume hoặc restore snapshot có thể tạo thay đổi clock/state. Ghi sự kiện đó và xem daemon tái thu mẫu ra sao.

Kiểm tra vai trò của công cụ guest/hypervisor theo hướng dẫn nền tảng. Không tắt toàn bộ tích hợp VM chỉ vì thấy process liên quan tới thời gian; có thể nó chỉ đặt mốc ở một số sự kiện, không điều chỉnh liên tục.

## 12. Tính bền vững và hoàn nguyên

### Nguồn phải tồn tại đúng sau boot

Drop-in dưới `/etc` hoặc file chrony được quản lý là nguồn cấu hình; file runtime do DHCP hoặc dịch vụ tạo có vòng đời khác.

Trước reboot lab, ghi:

| Dữ kiện | Mục đích |
|---|---|
| File nguồn và chủ sở hữu | Biết nơi sửa/khôi phục |
| Main config và các include/drop-in | Tránh bỏ sót nguồn |
| Unit và enablement | Hiểu cách khởi động |
| Source runtime | Biết daemon thực sự đang dùng gì |
| Tracking/status và thời điểm | Mốc đối chiếu |
| Chính sách step | Hiểu tác động của start/restart |

Không chỉ giữ ảnh màn hình đồng hồ. Nó không cho biết nguồn nào đã tạo trạng thái.

### Kiểm tra sau reboot trước mọi lệnh sửa

Trong VM lab được phép reboot và có console:

```bash
date -u --iso-8601=seconds
timedatectl status
systemctl --no-pager --full status chrony.service
```

Sau đó dùng tracking/sources nếu nhánh chrony, hoặc timesync-status/show-timesync nếu nhánh timesyncd. Đọc log của boot hiện tại.

Không start daemon hoặc up mạng thủ công trước khi chụp. Nếu phải làm vậy mới đồng bộ, độ bền tự khởi động chưa đạt.

Không đòi máy vừa boot đã có mọi chỉ số ổn định ngay; phân biệt thời gian thu mẫu hợp lý với lỗi không bao giờ chọn được source.

### Khôi phục có phạm vi

Nếu một nguồn lab không phù hợp, hoàn nguyên đúng file/directive đã thay và áp dụng theo cơ chế tương ứng. Không phục hồi toàn bộ thư mục cấu hình bằng một bản sao cũ khi người khác đã có thay đổi hợp lệ.

Nếu đã chuyển daemon/package, hoàn nguyên còn phải xét unit, nguồn, state và chính sách clock. Xóa một file local không tự trả kiến trúc dịch vụ về trước.

Ghi kết quả sau hoàn nguyên bằng cùng công cụ. Không coi thông báo editor lưu thành công là nghiệm thu đồng bộ.


## 13. Thực hành từ quan sát tới cấu hình

### Chặng 1: Chỉ đọc trên máy hiện hữu

Không cần quyền thay đổi để thực hiện phần lớn chặng này:

1. Ghi hostname, local time, UTC và timezone.
2. Xác định package/unit thời gian đang có.
3. Phân biệt daemon chính với công cụ client.
4. Đọc cấu hình nguồn ở đúng phạm vi.
5. Lấy trạng thái nguồn và đồng bộ bằng công cụ phù hợp.
6. Ghi tuổi mẫu, source thực tế và điểm chưa xác nhận.
7. Không đổi daemon nếu trạng thái đã đáp ứng yêu cầu.

Nếu máy dùng chrony, việc timesync-status không có dữ liệu là một kết quả có thể giải thích. Nếu máy dùng timesyncd, việc không có chronyc không ngăn bạn hoàn thành báo cáo của nhánh đó.

### Chặng 2: Một thay đổi nguồn trong VM lab

Chọn **một** trong hai nhánh cấu hình của bài, theo daemon đã chọn. Không thực hiện đồng thời để xem daemon nào thắng.

Trước sửa, ghi nguồn/chủ sở hữu và giữ bản sao đúng file được giao cho lab. Nếu có hệ thống quản lý cấu hình, thay đổi phải ở nguồn mà hệ thống ấy quản lý.

Sau sửa:

- Xác nhận file đã được nạp theo cơ chế đúng.
- Chỉ reload sources hoặc restart theo loại thay đổi.
- Đọc log của đúng lần thay đổi.
- Xác nhận source mới có xuất hiện và được đánh giá.
- Xác nhận không còn source ngoài ý định nếu ca yêu cầu chỉ dùng nội bộ.
- Theo dõi tới khi đạt tiêu chí của lab hoặc có lỗi đủ rõ để chẩn đoán.

Một lệnh reload thành công không thay việc source đã được dùng. Một file cấu hình nhìn đúng không thay việc daemon thật sự đọc nó.

### Chặng 3: Nếu lab chưa có package cần dùng

Không cài cả hai package như một bước bắt buộc. Trước tiên xem package đã có, repository của release và kế hoạch chuyển dịch vụ.

Có thể xem kế hoạch APT theo nhánh đã chọn:

```bash
apt -s install chrony
```

Hoặc ở một lab chọn timesyncd:

```bash
apt -s install systemd-timesyncd
```

Đây là hai phương án thay thế. Đọc package sẽ được thêm/gỡ và trạng thái hiện tại trước khi thực hiện cài thật theo quy trình của môi trường.

Cài một time daemon có thể tự khởi động dịch vụ và điều chỉnh đồng hồ. Vì vậy cài đặt không phải một hành động thuần tải binary. Không thực hiện giữa lúc đang chụp bằng chứng ban đầu của một sự cố.

Không dùng autoremove hoặc sửa apt-mark hàng loạt chỉ để chuyển daemon trong bài. Mục tiêu là một thay đổi dễ kiểm tra, không thay trạng thái package không liên quan.

### Chặng 4: Kiểm tra độ bền

Nếu lab cho phép reboot, chốt nguồn và trạng thái trước đó, reboot có console rồi quan sát trước khi can thiệp.

Báo cáo cần trả lời:

| Câu hỏi | Kết quả thực |
|---|---|
| Đúng daemon tự chạy không? | |
| Timezone/UTC có còn đúng ý định không? | |
| Bộ nguồn có còn như thiết kế không? | |
| Source được chọn có thuộc danh sách cho phép không? | |
| Mẫu mới có xuất hiện không? | |
| Clock đạt tiêu chí vào thời điểm nào? | |
| Có phải start/reload/step thủ công không? | |
| Ứng dụng cần thời gian đã được kiểm tra chưa? | |

Nếu không được phép reboot, đánh dấu phần này chưa kiểm tra. Không viết “bền vững sau reboot” chỉ từ trạng thái enabled.

## 14. Bài tập tình huống

Các ca dưới đây độc lập. Không cộng dồn dữ kiện và không thực thi các thao tác sửa lên máy thật chỉ vì đã biết lời giải.

### Ca A: Local time lệch bảy giờ

Máy hiển thị UTC đúng theo nguồn quản trị đã xác nhận. Timezone hiện là UTC, trong khi yêu cầu hiển thị của máy là Asia/Ho_Chi_Minh. Người vận hành định đặt system clock tiến bảy giờ.

**Yêu cầu:** Lỗi thuộc lớp nào? Vì sao không nên đặt system clock theo cách đó?

### Ca B: Active nhưng chưa synchronized

Dữ kiện:

```text
systemd-timesyncd: active
timedatectl: NTP service active
System clock synchronized: no
Log: timeout chờ phản hồi nguồn
```

**Yêu cầu:** Đã đủ kết luận thời gian được đồng bộ chưa? Nhánh nào nên kiểm tra trước step?

### Ca C: Chọn sai công cụ kiểm tra

Máy dùng chrony.service và chronyc cho thấy source được chọn, mẫu mới, trạng thái phù hợp. Timedatectl timesync-status không truy cập được giao diện timesyncd.

**Yêu cầu:** Điều này có tự chứng minh chrony lỗi không? Cần dùng những báo cáo nào?

### Ca D: Reach tốt nhưng source không được chọn

Một nguồn chrony có Reach 377 nhưng bị đánh dấu `x`, các nguồn khác đồng ý với nhau và source tốt nhất có dấu `*`.

**Yêu cầu:** Reach 377 có đủ để ép nguồn x thành nguồn tin cậy không? Hai loại bằng chứng đang mô tả điều gì?

### Ca E: Poll 6 và LastRx 12

Output sources cho Poll `6`, Reach `377` và LastRx `12` giây.

**Yêu cầu:** Poll 6 có nghĩa sáu giây không? Reach là một số đếm thập phân 377 lần trả lời không? Nêu cách đọc đúng.

### Ca F: Thêm file sources nhưng daemon không thấy

Một người tạo `/etc/chrony/sources.d/60-lab.sources`. Cấu hình thực tế không có directive nạp thư mục đó; runtime không xuất hiện nguồn mới.

**Yêu cầu:** File tồn tại có chứng minh cấu hình đã nạp không? Cần kiểm tra và chuẩn bị thay đổi ở đâu?

### Ca G: NTS chỉ được phép UDP 123

Nguồn được cấu hình dùng NTS. DNS hoạt động, đường tới UDP NTP được phép, nhưng bước kết nối NTS-KE bị chính sách mạng chặn.

**Yêu cầu:** Có thể kết luận NTP thuần hoạt động thì NTS chắc chắn hoạt động không? Có nên bỏ xác thực như bước sửa mặc định không?

### Ca H: Nguồn DHCP ngoài danh sách tĩnh

Một source runtime không có trong file local vừa sửa. Cấu hình package có nạp nguồn DHCP và mạng cung cấp NTP option tương ứng.

**Yêu cầu:** Source đó có tự chứng minh daemon bỏ qua cấu hình không? Nếu chính sách chỉ cho nội bộ, cần xử lý ở lớp nào?

### Ca I: Makestep 1.0 3

Người học giải thích directive:

```text
makestep 1.0 3
```

là “đợi ba giây rồi nhảy giờ nếu lệch hơn một giây”.

**Yêu cầu:** Sửa cách đọc. Vì sao restart daemon cần xem xét directive này?

### Ca J: Hai package đã cài

Máy có package timesyncd và chrony trong lịch sử quản lý. Chỉ một daemon chính đang điều chỉnh clock; chưa có bằng chứng process kia chạy cùng vai trò.

**Yêu cầu:** Có được kết luận hai daemon đang tranh clock chỉ từ danh sách package không? Bằng chứng nào cần thêm?

### Ca K: Tên nguồn không phân giải

Getent không trả địa chỉ cho hostname NTP nội bộ ngoài VPN; khi VPN kết nối đúng chính sách, tên có địa chỉ. Daemon chưa có source usable trong trạng thái ngoài VPN.

**Yêu cầu:** Step clock có chữa nguyên nhân này không? Cần gắn điều kiện mạng nào vào báo cáo?

### Ca L: Sau reboot phải start bằng tay

Trong phiên trước, daemon đã đồng bộ. Sau reboot, nó không hoạt động theo kiến trúc mong muốn. Khi người vận hành start thủ công, nguồn và clock đạt tiêu chí.

**Yêu cầu:** Đã nghiệm thu tính bền vững chưa? Cần tách khởi động dịch vụ khỏi đồng bộ thế nào?

## 15. Tự đối chiếu lời giải

### Lời giải A

Đây là yêu cầu timezone/cách hiển thị khi UTC đã đúng. Đặt system clock tiến bảy giờ sẽ làm thời điểm UTC sai.

Cần thay timezone theo quyền và chính sách của máy, không thêm offset vào đồng hồ như một phép đồng bộ NTP.

### Lời giải B

Chưa. Dịch vụ active mới là mốc daemon chạy; synchronized no cùng timeout cho thấy chưa có bằng chứng đồng bộ theo nguồn.

Kiểm tra DNS nếu dùng hostname, server thực tế, route, UDP NTP và chính sách liên quan. Step không tạo được phản hồi từ nguồn đang unreachable.

### Lời giải C

Không. Timesync-status là công cụ của timesyncd, không thay tracking của chrony.

Đọc chronyc tracking, sources và log chrony cùng tiêu chí freshness/correction. Có thể giữ timedatectl làm góc nhìn tổng quan nhưng không dùng lỗi của giao diện daemon khác làm kết luận chrony hỏng.

### Lời giải D

Không. Reach nói về việc nhận phản hồi qua các poll; dấu chọn nguồn nói về khả năng sử dụng và tính nhất quán theo thuật toán.

Một nguồn trả lời đều vẫn có thể đưa thời gian không phù hợp. Điều tra sự khác biệt và source policy thay vì ép trust để có thêm dấu sao.

### Lời giải E

Poll 6 biểu diễn khoảng `2^6 = 64` giây theo cột của chrony. Reach được in bát phân; 377 thể hiện thanh ghi tám poll gần nhất đều có phản hồi hợp lệ theo cơ chế đó.

LastRx 12 giây nói tuổi mẫu tốt gần nhất. Ba trường không phải ba cách biểu diễn cùng một timer.

### Lời giải F

Chưa. Daemon phải được chỉ dẫn đọc file/thư mục bằng cơ chế cấu hình thực tế.

Xem unit/options, main config, include/confdir/sourcedir và kiểm tra cú pháp/cấu hình được nạp. Chỉ sau khi chuẩn bị nguồn nạp đúng mới chọn reload/restart phù hợp.

### Lời giải G

Không. NTS có thêm bước key establishment/TLS, nên luồng UDP NTP chưa đủ.

Xử lý đường NTS-KE, endpoint, trust/chứng chỉ và mốc ban đầu theo thiết kế. Không gỡ xác thực nếu chính sách yêu cầu nó; dùng cơ chế bootstrap được chấp nhận khi cần.

### Lời giải H

Không. Source có thể được đưa từ DHCP theo cấu hình package, không phải một lựa chọn tự phát không có nguồn.

Nếu chỉ dùng nội bộ là yêu cầu, kiểm tra chính sách DHCP và directive nạp nguồn động cùng tất cả nguồn tĩnh. Sửa ở nguồn quản lý và xác minh runtime, không xóa một file /run rồi kỳ vọng nó không trở lại.

### Lời giải I

Threshold là một giây; giới hạn là ba update đầu từ lúc daemon khởi động theo cơ chế directive. Nó không là thời gian chờ ba giây.

Restart có thể đưa daemon vào giai đoạn các update đầu và làm chính sách step liên quan lại. Do đó restart cần được xem như thao tác có khả năng ảnh hưởng clock, không chỉ đọc lại file.

### Lời giải J

Không. Package cài đặt khác trạng thái process/daemon và khác quyền điều chỉnh clock.

Cần đọc unit, process/options và cơ chế clock của nền tảng. Chỉ kết luận xung đột khi có bằng chứng các cơ chế cùng điều chỉnh ngoài ý định.

### Lời giải K

Step không sửa được resolver hoặc đường tới nguồn nội bộ.

Ghi trạng thái VPN, namespace DNS, route và source thực tế của từng phép kiểm tra. Việc tên có địa chỉ khi VPN lên mới xác nhận điều kiện phân giải; vẫn cần mẫu NTP/NTS được daemon chấp nhận.

### Lời giải L

Chưa đạt độ bền tự hoạt động sau boot. Bằng chứng cho thấy daemon có thể đồng bộ khi chạy thủ công, nhưng cơ chế kích hoạt boot còn cần điều tra.

Đọc enablement/dependency, unit policy và log boot rồi sửa đúng nguyên nhân. Sau đó kiểm tra lại trước mọi start thủ công.

## 16. Mẫu biên bản đồng bộ thời gian

```text
Host/VM/container:
Release và phiên bản công cụ:
Thời điểm / boot:
Vai trò chính của máy:

Trạng thái clock:
- Local time:
- UTC:
- Timezone:
- RTC policy nếu liên quan:
- Sự kiện snapshot/resume nếu có:

Kiến trúc:
- Daemon chính:
- Unit active/enablement:
- Cơ chế guest/hypervisor liên quan:
- Các package/process khác đã đối chiếu:

Nguồn:
- Nguồn được phép:
- File/main config/include/drop-in:
- Nguồn động DHCP/per-link:
- NTP hay NTS:
- Điều kiện DNS/route/port/trust:

Bằng chứng runtime:
- Công cụ đã dùng:
- Source/server thực tế:
- Source được chọn:
- Tuổi mẫu/reach theo công cụ:
- Tracking/status/correction:
- Delay/dispersion hoặc giới hạn quan sát:
- Log lỗi/cảnh báo:

Thay đổi lab:
- File/directive đã đổi:
- Chính sách step đã xem:
- Reload/restart đã dùng:
- Kết quả sau thay đổi:

Nghiệm thu:
- Tiêu chí và ngưỡng của môi trường:
- Kết quả theo từng tiêu chí:
- Kết quả sau reboot, nếu được phép:
- Ứng dụng đã kiểm tra:
- Điều chưa xác nhận:
- Cách hoàn nguyên:
```

Đồng bộ thời gian được xác nhận khi đúng daemon sử dụng đúng nguồn, có dữ liệu còn mới và clock đạt tiêu chí của môi trường. Một service active, một màn hình hiển thị đúng hoặc một lần sửa giờ tay chỉ là từng phần của chuỗi bằng chứng đó.
