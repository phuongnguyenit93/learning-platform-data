# Quản lý pin, suspend, hibernate và sự cố sau khi đánh thức

## 1. Mục tiêu và phạm vi

Trên máy trạm Ubuntu, quản lý điện năng không chỉ là kéo dài thời lượng pin. Người quản trị còn phải bảo đảm máy đánh thức được, phiên làm việc không bị mất và các thiết bị hoạt động trở lại.

Sau bài này, bạn có thể:

- Chọn chế độ điện năng và chính sách tự ngủ phù hợp.
- Phân biệt tắt màn hình, khóa phiên, suspend và hibernate.
- Kiểm tra điều kiện ngủ đông mà chưa sửa phân vùng hay bộ nạp khởi động.
- Thu thập bằng chứng để phân biệt lỗi ngủ, lỗi đánh thức và lỗi riêng của thiết bị.

Môi trường tham chiếu là **Ubuntu Desktop 24.04 LTS, GNOME và systemd**. Tên mục trong Settings, lựa chọn phần cứng và phiên bản công cụ có thể khác trên các bản LTS khác. Với máy chủ hoặc máy trạm đang cung cấp dịch vụ, không thử ngủ hệ thống ngoài cửa sổ bảo trì: SSH, máy ảo, tác vụ nền và dịch vụ mạng có thể bị gián đoạn.

> Các lệnh dưới đây là hướng dẫn cho người học, không phải kết quả đã chạy trên máy của bạn. Chỉ thử suspend tại máy đang ngồi trực tiếp, sau khi lưu công việc. Không dùng SSH làm đường điều khiển duy nhất.

## 2. Hiểu đúng các trạng thái

| Trạng thái | Phiên làm việc | Giới hạn chính |
|---|---|---|
| Tắt màn hình | Ứng dụng tiếp tục chạy | Không có nghĩa máy đã ngủ |
| Khóa màn hình | Phiên vẫn tồn tại | Bảo vệ truy cập, không tự chứng minh đã suspend |
| Suspend | Giữ phiên trong RAM | Vẫn cần điện; mất nguồn có thể mất phần chưa lưu |
| Hibernate | Ghi ảnh trạng thái ra thiết bị lưu trữ | Cần đường lưu và khôi phục ảnh hợp lệ |
| Hybrid sleep | Kết hợp ảnh trên đĩa với suspend | Cần cả khả năng suspend lẫn hibernate |
| Suspend-then-hibernate | Suspend trước, hibernate sau theo chính sách | Không phải tên khác của suspend thông thường |

systemd phân biệt bốn chế độ ngủ ở cuối bảng. Hỗ trợ một chế độ không bảo đảm mọi chế độ còn lại hoạt động. Xem [systemd-sleep.conf trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/systemd-sleep.conf.5.html).

Suspend phù hợp với lần nghỉ ngắn nếu đã kiểm chứng trên chính máy đó. Khi di chuyển lâu mà chưa xác minh hibernate, **lưu dữ liệu và tắt máy** là lựa chọn dễ dự đoán hơn. Ubuntu khuyên lưu công việc trước suspend vì việc khôi phục có thể thất bại. Xem [What happens when I suspend my computer?](https://help.ubuntu.com/stable/ubuntu-help/power-suspend.html.en).

## 3. Quản lý pin khi máy đang hoạt động

### 3.1. Chọn Power Mode theo công việc

Mở **Settings → Power**, tìm **Power Mode**:

- **Balanced**: lựa chọn khởi đầu cho công việc hằng ngày.
- **Power Saver**: giảm tiêu thụ điện, chấp nhận giảm hiệu năng.
- **Performance**: ưu tiên hiệu năng; chỉ hiện hoặc khả dụng khi phần cứng và điều kiện vận hành cho phép.

Không thấy Performance chưa đủ để kết luận thiếu driver. Xem [Choose a power profile](https://help.ubuntu.com/stable/ubuntu-help/power-profile.html.tr).

Với máy có Power Profiles Daemon, đọc danh sách và chế độ hiện tại:

```bash
powerprofilesctl list
powerprofilesctl get
```

Muốn đổi, ghi lại tên cũ và chỉ chọn tên có trong danh sách:

```bash
powerprofilesctl set power-saver
powerprofilesctl get
```

Hoàn tác bằng `powerprofilesctl set` với tên đã ghi lại, không mặc định cấu hình cũ luôn là `balanced`. Nếu lệnh không tồn tại, dùng Settings trước; không cài thêm bộ tối ưu chỉ để chạy đủ lệnh trong bài. Xem [powerprofilesctl](https://manpages.ubuntu.com/manpages/noble/man1/powerprofilesctl.1.html).

### 3.2. Ưu tiên thay đổi dễ kiểm chứng

Giảm độ sáng, rút ngoại vi không dùng và đóng tác vụ nặng không cần thiết trước khi tìm tham số kernel. Trong Power, đặt thời gian tắt màn hình và **Automatic Suspend** riêng cho lúc dùng pin và lúc cắm điện. Xem [Use less power and improve battery life](https://help.ubuntu.com/stable/ubuntu-help/power-batterylife.html.en) và [Set up automatic suspend](https://help.ubuntu.com/stable/ubuntu-help/power-autosuspend.html.en).

Không đổi đồng thời chế độ điện năng, driver, firmware và thời gian ngủ. Ghi một thay đổi, kiểm tra tác động, rồi mới đi tiếp. Nếu nhiều công cụ cùng quản lý điện năng, xác định công cụ đang có trước khi thêm công cụ khác.

## 4. Đọc thông tin pin mà không nhầm ý nghĩa

UPower cung cấp dữ liệu về nguồn điện và pin:

```bash
upower --enumerate
upower --dump
```

Máy có thể liệt kê cả pin chuột, bàn phím hoặc UPS. Chọn đúng pin máy tính. Muốn xem riêng, dùng `upower --show-info` với đường dẫn đối tượng thực tế do enumerate trả về; không giả định mọi máy đều có tên BAT0. Xem [UPower command line tool](https://manpages.ubuntu.com/manpages/resolute/man1/upower.1.html).

| Thông tin | Cách hiểu |
|---|---|
| Trạng thái sạc/xả | Máy đang dùng pin hay nhận điện từ bộ sạc |
| Phần trăm còn lại | Mức pin hiện tại, không phải sức khỏe lâu dài |
| Dung lượng khi đầy so với thiết kế | Khả năng tích trữ hiện tại so với ban đầu |
| Thời gian còn lại ước tính | Dự báo thay đổi theo tải, không phải cam kết |

Pin giảm khả năng tích trữ theo tuổi sử dụng; phần trăm còn lại không thay thế đánh giá đó. Xem [Get the most out of your laptop battery](https://help.ubuntu.com/stable/ubuntu-help/power-batteryoptimal.html.en).

Đừng kết luận pin hỏng chỉ vì dự báo thời gian đổi mạnh khi họp video hoặc biên dịch. Dự báo phụ thuộc tải và đặc tính xả. Khi so sánh, giữ gần giống độ sáng, công việc, ngoại vi và nguồn điện. Xem [The estimated battery life is wrong](https://help.ubuntu.com/stable/ubuntu-help/power-batteryestimate.html.en).

Nếu cần đánh giá hao pin khi ngủ, ghi mốc thời gian và phần trăm trước/sau trong cùng điều kiện. Dùng **điểm phần trăm trên giờ**, không nhầm với phần trăm tương đối. Một lần đo ngắn có thể chịu sai số làm tròn; không dùng một mẫu để kết luận phần cứng hỏng. Trước hết phải có bằng chứng máy thực sự vào ngủ, không chỉ tắt màn hình.

## 5. Suspend: yêu cầu ngủ khác với ngủ thành công

Dùng menu nguồn GNOME để chọn Suspend. Khi cần tái hiện có kiểm soát từ terminal:

```bash
systemctl suspend
```

**Lệnh có tác động thật:** máy sẽ được yêu cầu ngủ. Không chạy khi cập nhật hệ thống, ghi dữ liệu quan trọng hoặc có người khác phụ thuộc vào máy.

systemctl có thể trả về sau khi yêu cầu được đưa vào hàng đợi, trước khi chu kỳ ngủ và đánh thức hoàn tất. Mã thoát thành công không chứng minh máy đã ngủ hay thiết bị đã phục hồi. Xem [systemctl: suspend](https://manpages.ubuntu.com/manpages/noble/man1/systemctl.1.html).

Nếu không chịu ngủ, đọc các yêu cầu ngăn hoặc trì hoãn ngủ:

```bash
systemd-inhibit --list
```

Đọc chủ thể giữ khóa, thao tác bị ảnh hưởng và lý do. Có khóa chưa chắc là lỗi: thao tác ghi dữ liệu có thể cần trì hoãn ngủ hợp lệ. Không ép ngủ hoặc bỏ qua khóa trước khi hiểu nguyên nhân. Xem [systemd-inhibit](https://manpages.ubuntu.com/manpages/jammy/man1/systemd-inhibit.1.html).

Hành vi gập nắp phải được kiểm tra trên chính máy đó. Không tắt chức năng ngủ khi đóng nắp rồi bỏ máy còn chạy vào ba lô. Ubuntu cảnh báo nguy cơ quá nhiệt trong không gian kín. Xem [Why does my computer turn off when I close the lid?](https://help.ubuntu.com/stable/ubuntu-help/power-closelid.html.en).

## 6. Hibernate: kiểm tra điều kiện trước khi bật

### 6.1. Không có công thức cấu hình chung

Hibernate cần cả đường **ghi ảnh** và đường **khôi phục ảnh khi khởi động**. Trước khi thử, phải biết:

1. Kernel, firmware và thiết bị có hỗ trợ không.
2. Vùng swap phù hợp có đủ tài nguyên cho ảnh của tải làm việc dự kiến không.
3. Quá trình khởi động xác định đúng nơi chứa ảnh như thế nào.
4. Mã hóa và cơ chế bảo vệ hệ thống có cho phép cách lưu ảnh đó không.

Có swap không đồng nghĩa hibernate sẵn sàng. Không lấy lời khuyên “swap bằng RAM” làm chứng nhận thành công. Có thể xem swap và bộ nhớ bằng lệnh chỉ đọc:

```bash
swapon --show
free -h
```

Ảnh hibernate chứa dữ liệu của phiên, nên phải được coi là dữ liệu nhạy cảm khi thiết kế lưu trữ.

### 6.2. Hỏi logind mà chưa cho máy ngủ đông

Lời gọi sau chỉ hỏi khả năng thực hiện trên môi trường systemd tham chiếu:

```bash
busctl call org.freedesktop.login1 /org/freedesktop/login1 \
  org.freedesktop.login1.Manager CanHibernate
```

| Chuỗi trả về | Ý nghĩa |
|---|---|
| `yes` | Thao tác được hỗ trợ và người gọi được phép |
| `challenge` | Cần xác thực/cấp quyền |
| `no` | Người gọi không được phép |
| `na` | Thao tác không khả dụng |

Đây không phải phép thử khôi phục thành công. Nếu kết quả khác dự kiến, ghi nguyên văn thay vì suy diễn đó luôn là thiếu swap. Xem [org.freedesktop.login1: CanHibernate](https://manpages.ubuntu.com/manpages/noble/man5/org.freedesktop.login1.5.html).

### 6.3. Rào cản không nên xử lý bằng sao chép lệnh

Resume có thể dựa vào `resume=` hoặc thông tin EFI. Swapfile còn có vấn đề vị trí/offset; không sao chép UUID hay offset từ máy khác. Xem [systemd-hibernate-resume-generator](https://manpages.ubuntu.com/manpages/noble/man8/systemd-hibernate-resume-generator.8.html).

Secure Boot và kernel lockdown có thể hạn chế hibernate. Tài liệu Ubuntu nêu hạn chế với ảnh ngủ đông không được mã hóa; điều này không có nghĩa cứ mã hóa đĩa là mọi cấu hình hibernate tự hoạt động. Không tắt Secure Boot như bước thử mặc định. Xem [kernel_lockdown](https://manpages.ubuntu.com/manpages/noble/man7/kernel_lockdown.7.html).

Sau khi điều kiện của **chính máy đó** được cấu hình và rà soát, yêu cầu ngủ đông là `systemctl hibernate`. Đây không phải bước bắt buộc của bài thực hành dưới đây. Máy khởi động lại nhưng không khôi phục phiên chưa được coi là hibernate thành công. Hybrid sleep và suspend-then-hibernate không phải cách lách việc hibernate chưa hoạt động.

## 7. Chẩn đoán theo giai đoạn

Ghi thời điểm, nguồn điện, thao tác gây ngủ, ngoại vi đang cắm và triệu chứng sau đánh thức. Sau đó phân loại:

| Triệu chứng | Bằng chứng ưu tiên | Hành động ít rủi ro trước |
|---|---|---|
| Không vào ngủ | Thông báo lệnh, inhibitor, nhật ký | Hoàn thành tác vụ giữ khóa; kiểm tra chính sách |
| Ngủ rồi thức ngay | Mốc vào/ra ngủ và ngoại vi | Thử lại một lần không có ngoại vi không thiết yếu |
| Đen màn hình | Phản hồi bàn phím, màn hình ngoài | Kiểm tra màn hình; nhấn nút nguồn một lần, không giữ |
| Trở lại desktop nhưng mất Wi-Fi/USB | Trạng thái thiết bị và log quanh resume | Thu log trước; kết nối lại riêng thiết bị nếu an toàn |
| Hao pin khi tưởng đang ngủ | Mức pin, thời gian, dấu vết chu kỳ ngủ | Xác minh có ngủ thật trước khi chỉnh cấu hình |

Lỗi thiết bị sau resume có thể liên quan driver. Đen màn hình chưa đủ chứng minh toàn máy treo. Tắt cưỡng bức chỉ là phương án cuối và có thể mất dữ liệu chưa lưu. Với thiết bị USB lưu trữ, không rút cáp khi có thể đang ghi. Xem [Why does my computer not turn back on after I suspended it?](https://help.ubuntu.com/stable/ubuntu-help/power-suspendfail.html.en).

Đọc nhật ký gần thời điểm lỗi:

```bash
sudo journalctl -b -k --since "15 minutes ago" --no-pager
sudo journalctl -b -u systemd-suspend.service --since "15 minutes ago" --no-pager
```

`-b` chọn boot hiện tại, `-k` chọn thông điệp kernel, `-u` chọn unit, `--since` giới hạn thời gian. Nếu đã buộc khởi động lại:

```bash
sudo journalctl --list-boots
sudo journalctl -b -1 -k --no-pager
```

Boot `-1` là lần trước trong dữ liệu còn lưu. Không có log cũ không chứng minh không có lỗi. Đọc cả ngữ cảnh, không chỉ các dòng có chữ “error”. Xem [journalctl](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html).

## 8. Ví dụ xuyên suốt: desktop trở lại nhưng Wi-Fi không kết nối

### 8.1. Đề bài và giới hạn

Một laptop Ubuntu 24.04 LTS dùng Wi-Fi bình thường trước suspend. Sau đánh thức, người dùng đăng nhập được nhưng Wi-Fi không kết nối. Cần phân biệt lỗi toàn bộ chu kỳ ngủ với sự cố riêng của nhánh mạng.

Thực hành tại bàn, máy thông thoáng, dùng nguồn điện ổn định và lưu hết tài liệu. Tạm dừng họp, truyền tệp và công việc cần mạng. Không đổi driver, không sửa Netplan, không khởi động lại NetworkManager và không thử hibernate trong ca này.

### 8.2. Thu trạng thái trước ngủ

Trong một terminal Bash, chạy từng lệnh:

```bash
uname -r
powerprofilesctl get
nmcli device status
systemd-inhibit --list
start=$(date '+%Y-%m-%d %H:%M:%S')
printf 'Bat dau quan sat: %s\n' "$start"
```

Nếu không có `powerprofilesctl`, ghi chế độ trong Settings. Ghi tên interface Wi-Fi thực tế và trạng thái của nó. Không đưa mật khẩu Wi-Fi vào ghi chép.

`nmcli device status` báo trạng thái các thiết bị; “connected” không tự bảo đảm mọi dịch vụ Internet truy cập được. Xem [nmcli](https://manpages.ubuntu.com/manpages/noble/man1/nmcli.1.html).

Nếu inhibitor cho biết có tác vụ không nên ngắt, dừng phép thử và hoàn thành tác vụ đó trước.

### 8.3. Thử một chu kỳ có kiểm soát

Chạy riêng:

```bash
systemctl suspend
```

Đợi máy ngủ rồi đánh thức bằng thao tác phần cứng thông thường. Không nối tiếp lệnh đo “sau ngủ” ngay sau lệnh suspend: yêu cầu được xử lý bất đồng bộ.

**Chỉ sau khi trở lại desktop**, dùng đúng terminal còn giữ biến `start`:

```bash
date '+%Y-%m-%d %H:%M:%S'
nmcli device status
sudo journalctl -b -u systemd-suspend.service --since "$start" --no-pager
sudo journalctl -b -k --since "$start" --no-pager
sudo journalctl -b -u NetworkManager.service --since "$start" --no-pager
```

Nếu đóng terminal hoặc khởi động lại, biến không còn. Khi đó nhập mốc thời gian đã ghi hoặc dùng cửa sổ thời gian phù hợp; không dùng biến rỗng rồi tưởng đã lọc đúng ca thử.

### 8.4. Tự đối chiếu với kết quả giả định

Giả sử thu được các quan sát sau. Đây **không phải log đo từ thiết bị thật**:

- Trước ngủ: interface Wi-Fi ở trạng thái `connected`.
- Sau đánh thức: desktop, bàn phím và terminal phản hồi bình thường.
- Nhật ký có dấu mốc vào và ra suspend.
- Wi-Fi ở trạng thái `disconnected`, chưa có bằng chứng lỗi firmware.

**Kết luận được phép:** máy đã trở lại phiên tương tác; trọng tâm tiếp theo là kết nối mạng sau resume. Cặp dấu mốc suspend chưa xác nhận mọi thiết bị đã phục hồi.

**Chưa được kết luận:** card Wi-Fi hỏng, driver chắc chắn lỗi, DNS hỏng hoặc phải cài lại Ubuntu. Trạng thái disconnected cũng cần kiểm tra điểm truy cập và việc kết nối lại.

Tiếp theo, dùng menu Wi-Fi chọn lại mạng đã lưu, rồi kiểm tra trạng thái và truy cập dịch vụ quen thuộc. Nếu phục hồi, ghi đây là **biện pháp khôi phục tạm thời**, chưa phải sửa nguyên nhân. Nếu thất bại, lưu log trước khi khởi động lại bình thường.

Ca thử đạt mục tiêu khi có chuỗi trước/sau và phân loại dựa trên bằng chứng, dù chưa tìm ra bản sửa cuối cùng. Sau một thay đổi được chọn dựa trên log, lặp lại cùng phép thử; không đổi nhiều thành phần cùng lúc.

## 9. Checklist vận hành

- [ ] Đã lưu tài liệu và biết cách phục hồi nếu máy không đánh thức.
- [ ] Đã phân biệt khóa màn hình, tắt màn hình và ngủ hệ thống.
- [ ] Đã thử đúng điều kiện cần dùng: nguồn điện, nắp máy và ngoại vi.
- [ ] Đã kiểm tra đăng nhập, mạng, âm thanh và thiết bị cần thiết sau resume.
- [ ] Với hibernate, đã kiểm chứng khôi phục phiên, không chỉ thấy máy tắt.
- [ ] Có mốc thời gian và phiên bản kernel khi ghi nhận lỗi.
- [ ] Đã rà log trước khi chia sẻ, che tên người dùng, SSID và thông tin riêng không cần thiết.

Không coi “không có nút Hibernate” là lý do sửa quyền tùy tiện. Không ghi trực tiếp vào `/sys/power/state`, gỡ module đang dùng hay tạo script resume hàng loạt để thử vận may. Ubuntu hướng dẫn yêu cầu ngủ qua `systemctl`, thay vì chạy trực tiếp các dịch vụ ngủ nội bộ. Xem [systemd-suspend.service](https://manpages.ubuntu.com/manpages/noble/man8/systemd-suspend.service.8.html).

**Nguyên tắc cốt lõi:** quan sát trước, đổi từng thứ, xác minh sau. Quản lý pin tốt không được đánh đổi bằng cơ chế ngủ chưa kiểm chứng hoặc nguy cơ mất dữ liệu.
