# Cài máy in, máy quét và kiểm tra dịch vụ in

## 1. Mục tiêu và môi trường thực hành

Bài học thuộc phần **Máy trạm Ubuntu** của module `OPERATING_SYSTEM_LINUX`. Sau bài này, bạn có thể thêm máy in USB hoặc máy in mạng, quét một trang tài liệu, kiểm tra hàng đợi và xác định lỗi nằm ở thiết bị, dịch vụ hay ứng dụng.

Môi trường tham chiếu là **Ubuntu Desktop 24.04 LTS, GNOME và CUPS 2.4 từ APT**. Máy trạm cần có quyền `sudo` để cài gói và thay đổi cấu hình. Lệnh in, xem hàng đợi và quét thông thường chạy bằng tài khoản người dùng.

Trên Ubuntu 22.04, các bản mới hơn hoặc Xubuntu/Kubuntu, tên nút và vị trí mục cài đặt có thể khác. Kiểm tra phiên bản tại máy thay vì mặc định mọi hướng dẫn trên Internet đều áp dụng:

```bash
cat /etc/os-release
apt-cache policy cups cups-client sane-utils sane-airscan ipp-usb simple-scan
```

Các ví dụ phía dưới là hướng dẫn để người học thực hiện trên thiết bị được phép quản trị, không phải kết quả đã chạy trên một máy cụ thể. Nếu chỉ có máy ảo, cần chuyển tiếp USB hoặc kết nối được tới thiết bị trong LAN; cài đủ gói không tạo ra phần cứng quét giả.

## 2. Phân biệt đường đi của tác vụ in và quét

```text
In:   Ứng dụng → CUPS → hàng đợi → giao tiếp USB/IPP → máy in
Quét: Ứng dụng quét → SANE + backend phù hợp → máy quét
```

CUPS quản lý tác vụ và hàng đợi in; một máy in vật lý có thể xuất hiện dưới nhiều hàng đợi. SANE là giao diện truy cập máy quét, còn backend là phần hiểu cách làm việc với thiết bị. Hai chức năng trên máy đa năng dùng các đường xử lý khác nhau. Vì vậy, in được chưa chứng minh quét được. Xem [kiến trúc dịch vụ CUPS của Ubuntu](https://ubuntu.com/server/docs/how-to/networking/cups-print-server/) và [SANE trong Ubuntu](https://manpages.ubuntu.com/manpages/noble/man7/sane.7.html).

| Thành phần | Dùng để làm gì? | Không thể suy ra chỉ từ thành phần này |
|---|---|---|
| Cáp USB, mạng LAN | Kết nối máy trạm với thiết bị | Thiết bị đã có backend phù hợp |
| Hàng đợi CUPS | Nhận và theo dõi việc in | Giấy chắc chắn đã ra khỏi máy |
| Document Scanner | Giao diện quét và lưu tài liệu | Mọi máy quét đều được hỗ trợ |
| Backend SANE | Giao tiếp với chức năng quét | Chức năng in cũng đã được cài |

Ưu tiên cách **driverless** khi thiết bị hỗ trợ: máy cung cấp khả năng in qua IPP; quét mạng thường dùng eSCL/AirScan hoặc WSD. `sane-airscan` hỗ trợ hai giao thức quét này. Driverless vẫn cần phần mềm hệ thống, chỉ không cần bộ driver riêng cho từng mẫu máy. Tham khảo [sane-airscan của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/sane-airscan.5.html).

## 3. Chuẩn bị trước khi cài

Ghi lại bốn thông tin: mẫu thiết bị, cách kết nối, phiên bản Ubuntu và chức năng cần dùng. Với máy mạng, lấy địa chỉ từ màn hình hoặc trang cấu hình của máy; không đoán địa chỉ của thiết bị khác.

- Bật nguồn, kiểm tra giấy, mực và thông báo lỗi trên máy.
- Với USB, dùng cáp truyền dữ liệu; thử cổng trực tiếp trước khi đi qua hub.
- Với mạng, cho máy trạm và thiết bị vào LAN được phép sử dụng. Mạng khách hoặc tính năng cô lập Wi-Fi có thể ngăn hai máy liên lạc.
- Chuẩn bị một trang thử không có dữ liệu cá nhân. Mỗi lần thử in chỉ gửi một bản để tránh tạo hàng loạt tác vụ khi máy đang mất kết nối.

### 3.1. Cài thành phần từ kho Ubuntu

Nếu hệ thống chưa có công cụ tương ứng:

```bash
sudo apt update
sudo apt install cups cups-client sane-utils simple-scan
```

`cups` cung cấp dịch vụ in; `cups-client` có các lệnh như `lp`, `lpstat`; `sane-utils` cung cấp công cụ chẩn đoán quét; `simple-scan` là gói ứng dụng Document Scanner. Đọc danh sách thay đổi APT trước khi đồng ý, không thêm `-y` trong buổi thực hành đầu tiên. Đối chiếu [gói sane-utils](https://packages.ubuntu.com/noble/sane-utils), [gói simple-scan](https://packages.ubuntu.com/noble/simple-scan) và [hướng dẫn cài CUPS](https://ubuntu.com/server/docs/how-to/networking/cups-print-server/).

Nếu máy hỗ trợ quét eSCL/WSD nhưng chưa có backend:

```bash
sudo apt install sane-airscan
```

Với thiết bị USB **hỗ trợ IPP-over-USB**, có thể cần:

```bash
sudo apt install ipp-usb
```

`ipp-usb` chuyển giao tiếp HTTP/IPP qua USB để các công cụ có thể dùng cơ chế kiểu mạng. Nó không biến một máy USB đời cũ bất kỳ thành máy tương thích IPP. Không cài thêm một bản Snap của cùng daemon lên trên bản APT. Xem [tài liệu upstream của ipp-usb](https://github.com/OpenPrinting/ipp-usb/blob/master/README.md).

Chỉ tìm driver riêng khi đã xác nhận phương án chuẩn không hỗ trợ mẫu máy. Ưu tiên gói trong kho Ubuntu hoặc tài liệu chính hãng đúng model, kiến trúc CPU và bản Ubuntu; không chạy tập lệnh từ bài đăng không rõ nguồn bằng `sudo`.

## 4. Thêm máy in bằng giao diện

### 4.1. Máy in USB

1. Bật máy và nối cáp USB.
2. Tìm **Printers/Máy in** trong Settings hoặc từ ô tìm kiếm ứng dụng.
3. Chờ hệ thống nhận thiết bị. Nếu chưa có hàng đợi, chọn **Add Printer**; một số bản yêu cầu **Unlock** và xác thực quản trị.
4. Chọn đúng thiết bị, kiểm tra tên và vị trí rồi thêm.
5. In đúng một **Test Page** và quan sát tờ giấy thực tế.

Nếu đã có hàng đợi hoạt động, không thêm bản thứ hai chỉ vì máy xuất hiện thêm trong danh sách phát hiện. Quy trình nút bấm theo [hướng dẫn máy in của GNOME](https://help.gnome.org/gnome-help/printing-setup.html).

### 4.2. Máy in qua LAN hoặc Wi-Fi

Trong cửa sổ thêm máy in, tìm thiết bị được phát hiện hoặc nhập địa chỉ đã xác minh. Nếu có lựa chọn IPP/driverless phù hợp, ưu tiên lựa chọn đó. Cơ chế tìm tự động có thể không đi qua router, VLAN hoặc VPN; không tìm thấy tên tự động chưa đủ kết luận máy in bị hỏng.

Địa chỉ URI gồm giao thức, máy đích và đường dẫn dịch vụ. Ví dụ:

```text
ipp://192.168.50.40/ipp/print
```

Đây là **địa chỉ giả định cho phòng thực hành**, không phải đường dẫn đúng cho mọi model. Lấy URI thật từ thiết bị hoặc quản trị viên. Nếu có `ipps://`, đó là IPP qua TLS; dùng cấu hình chứng chỉ phù hợp, không tắt kiểm tra bảo mật chỉ để thử in.

Trên CUPS 2.x, có thể xem giao tiếp được phát hiện bằng:

```bash
lpinfo -v
```

Một dòng giao thức như `network ipp` chưa phải URI hoàn chỉnh của máy in. `lpinfo` và cách dùng driver truyền thống đã được upstream đánh dấu sẽ thay đổi trong tương lai, nên kiểm tra `man lpinfo` trên máy đang dùng. Xem [tài liệu lpinfo](https://www.cups.org/doc/man-lpinfo.html).

### 4.3. Khi cần thêm hàng đợi bằng dòng lệnh

Chỉ dùng ví dụ này khi đã xác nhận thiết bị hỗ trợ IPP Everywhere, URI đúng và chưa có hàng đợi `Lab_MFP`. Lệnh tạo cấu hình tại máy trạm, không chia sẻ máy in ra LAN:

```bash
sudo lpadmin -p Lab_MFP -E \
  -v 'ipp://192.168.50.40/ipp/print' \
  -m everywhere \
  -o printer-is-shared=false
```

`-p` đặt tên hàng đợi; `-v` chọn URI; `-m everywhere` truy vấn khả năng IPP. Trong vị trí sau `-p`, `-E` bật hàng đợi và nhận tác vụ, **không** đổi URI `ipp://` thành kết nối mã hóa. Không áp dụng `-m everywhere` cho URI USB truyền thống hoặc máy không hỗ trợ IPP. Chi tiết tại [lpadmin](https://www.cups.org/doc/man-lpadmin.html).

## 5. Kiểm tra dịch vụ, hàng đợi và bản in

### 5.1. Dịch vụ CUPS có hoạt động không?

```bash
systemctl status cups.service cups.socket --no-pager
lpstat -r
```

`systemctl` cho biết trạng thái unit; `lpstat -r` kiểm tra scheduler mà công cụ CUPS đang dùng. Khi dịch vụ được kích hoạt qua socket, cần đọc cả service và socket thay vì chỉ nhìn nhãn enabled. `active` và `enabled` cũng khác nhau: một bên là trạng thái hiện tại, bên kia liên quan cơ chế kích hoạt khi khởi động.

Nếu dịch vụ đã cài nhưng đang dừng và máy trạm này cần in, có thể khởi động:

```bash
sudo systemctl start cups.service
```

Sau đó kiểm tra lại. Không dùng restart liên tục để thay cho đọc lỗi. Xem [systemctl của systemd](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

### 5.2. Phân biệt các trạng thái hàng đợi

```bash
lpstat -p -a -v -d
lpstat -o
```

| Tùy chọn | Ý nghĩa |
|---|---|
| `-p` | Máy in/hàng đợi có được bật để xử lý không |
| `-a` | Hàng đợi có chấp nhận tác vụ mới không |
| `-v` | Hàng đợi đang trỏ tới thiết bị hoặc URI nào |
| `-d` | Đích mặc định của người dùng |
| `-o` | Tác vụ chưa hoàn tất |
| `-r` | Scheduler CUPS có chạy không |

Hàng đợi có thể nhận tác vụ nhưng đang dừng xử lý, hoặc được bật nhưng từ chối tác vụ mới. Danh sách tác vụ trống không chứng minh máy in mất kết nối. Chi tiết tại [lpstat](https://www.cups.org/doc/man-lpstat.html).

### 5.3. Chọn mặc định và kiểm tra tùy chọn

```bash
lpoptions -d Lab_MFP
lpoptions -p Lab_MFP -l
```

Chạy không có `sudo` để đặt mặc định cho tài khoản đang dùng. Tùy chọn khổ giấy, hai mặt và màu phụ thuộc thiết bị. Không sao chép tên tùy chọn từ một model khác. Xem [lpoptions và phạm vi mặc định người dùng](https://www.cups.org/doc/man-lpoptions.html).

### 5.4. Gửi một bản thử và theo dõi ID

Tạo trước một PDF A4 chỉ có một trang, chứa dòng “Linux print test”, lưu tại `~/print-test.pdf` rồi mở kiểm tra. Khi tên hàng đợi và lựa chọn A4 đã được xác nhận:

```bash
lp -d Lab_MFP -n 1 -o media=A4 -o sides=one-sided "$HOME/print-test.pdf"
```

Kết quả minh họa, số thực tế sẽ khác:

```text
request id is Lab_MFP-17 (1 file(s))
```

ID cho biết hệ thống đã nhận yêu cầu, chưa xác nhận tờ giấy ra đúng. Kiểm tra cả hàng đợi, màn hình máy và bản in: đúng thiết bị, đủ nội dung, đúng khổ giấy. Cú pháp gửi file theo [lp](https://www.cups.org/doc/man-lp.html); các tùy chọn phụ thuộc khả năng máy theo [CUPS Printing Options](https://www.cups.org/doc/options.html).

Nếu chọn sai tài liệu, chỉ hủy ID của chính lần thử:

```bash
cancel Lab_MFP-17
```

Thay `17` bằng ID thực tế. Tránh `cancel -a`, vì có thể ảnh hưởng toàn bộ hàng đợi. Hủy tác vụ cũng không thu hồi tờ đã in. Xem [cancel](https://www.cups.org/doc/man-cancel.html).

## 6. Cài và kiểm tra máy quét

### 6.1. Quét bằng Document Scanner

1. Đóng các ứng dụng quét khác; đặt một trang thử trên kính hoặc khay nạp đúng chiều.
2. Mở **Document Scanner**, chọn đúng máy nếu có nhiều thiết bị.
3. Chọn dạng tài liệu Text hoặc Image, rồi quét một trang.
4. Kiểm tra hướng, vùng cắt và độ rõ trước khi quét cả tập.

Các bước cơ bản theo [Scanning a Page của GNOME](https://help.gnome.org/simple-scan/scanning.html). Máy in đa năng được nhận trong Printers không tự động có nghĩa ứng dụng này đã nhận được chức năng quét.

Trong bài thực hành, có thể bắt đầu ở 300 dpi cho một trang chữ rồi điều chỉnh theo yêu cầu. Đây là mức thử đề xuất, không phải mặc định cố định của mọi phiên bản. Độ phân giải cao làm tăng lượng dữ liệu và thời gian xử lý; đừng tăng tối đa trước khi kiểm tra kết quả. Vị trí đặt độ phân giải xem tại [hướng dẫn độ phân giải Document Scanner](https://help.gnome.org/simple-scan/dpi.html).

Lưu thành PDF nếu cần một tài liệu nhiều trang; PNG phù hợp khi cần ảnh không mất dữ liệu do nén. Đặt tên rõ ràng, mở lại file vừa lưu và đếm trang. Tài liệu đã quét không tự trở thành văn bản có thể tìm kiếm; OCR là bước xử lý riêng. Xem [định dạng lưu của Document Scanner](https://help.gnome.org/simple-scan/save.html).

### 6.2. Kiểm tra bằng SANE trước khi sửa giao diện

```bash
scanimage -L
```

Nếu có thiết bị, sao chép nguyên ID từ kết quả để xem các lựa chọn của nó:

```bash
scanimage --device-name 'ID_THIET_BI_TU_KET_QUA_TREN' --help
```

Chuỗi trong dấu nháy là chỗ cần thay, không phải ID sử dụng được. Dấu nháy giúp giữ nguyên ID có dấu cách hoặc ký tự đặc biệt. `--help` cho biết tên chế độ, nguồn giấy và độ phân giải mà backend chấp nhận; chúng không giống nhau giữa các máy. Xem [scanimage trên Ubuntu 22.04](https://manpages.ubuntu.com/manpages/jammy/man1/scanimage.1.html) và đối chiếu `man scanimage` của bản cài thực tế.

Nếu `scanimage -L` thấy máy nhưng ứng dụng không thấy, đóng rồi mở lại ứng dụng và kiểm tra thiết bị đang được chọn. Chẩn đoán hai đường riêng để tránh cài lại toàn bộ dịch vụ in cho một lỗi giao diện quét.

### 6.3. Nếu máy quét mạng không xuất hiện

Với backend AirScan:

```bash
airscan-discover
```

Công cụ giúp tìm thiết bị và URL eSCL/WSD. Kiểm tra máy cùng phân đoạn LAN, dịch vụ quét được bật ở thiết bị và chính sách mạng cho phép khám phá. Không dùng URL in `/ipp/print` làm URL quét. Khi đi qua router, có thể cần cấu hình thủ công đúng URL theo tài liệu backend, không đoán cổng hoặc đường dẫn. Tham khảo [cấu hình sane-airscan](https://manpages.ubuntu.com/manpages/noble/man5/sane-airscan.5.html).

Với máy quét USB truyền thống, `sane-find-scanner` hỗ trợ phát hiện phần cứng USB/SCSI, còn `scanimage -L` kiểm tra thiết bị mà SANE có thể sử dụng. Nhận được phần cứng chưa chứng minh backend hỗ trợ đầy đủ. Xem [vai trò công cụ phát hiện trong SANE](https://manpages.ubuntu.com/manpages/noble/man7/sane.7.html).

Nếu hệ thống đang dùng IPP-over-USB, một backend USB truyền thống có thể không truy cập thiết bị theo cùng cách. Xác định backend và cơ chế đang dùng trước khi thay gói; không mặc định gỡ `ipp-usb` vì hướng dẫn dành cho một model khác. Các máy hỗ trợ driverless có thể cần giữ `ipp-usb` cùng `sane-airscan`.

## 7. Chẩn đoán có thứ tự, sửa đúng phạm vi

### 7.1. Bảng định hướng

Đây là thứ tự suy luận đề xuất, không phải kết luận tự động từ một triệu chứng.

| Triệu chứng | Kiểm tra kế tiếp | Tránh làm ngay |
|---|---|---|
| Không thấy máy in USB | Nguồn, cáp, cổng, thông báo hệ thống | Tải driver ngẫu nhiên |
| Có tên máy nhưng không in | URI, trạng thái hàng đợi, lỗi trên máy | Gửi lại nhiều bản |
| CUPS chạy, hàng đợi dừng | Nguyên nhân dừng và tác vụ đang chờ | Khởi động lại cả máy trạm |
| Máy mạng biến mất sau đổi mạng | Địa chỉ hiện tại, LAN, VPN, cô lập Wi-Fi | Sửa Netplan khi chưa xác định lỗi |
| In được nhưng không quét được | Backend SANE, giao thức quét | Cài lại CUPS |
| Quét được bằng CLI nhưng không bằng GUI | Máy được chọn, ứng dụng khác đang dùng | Đổi quyền toàn bộ thiết bị USB |
| In sai khổ hoặc bị cắt | PDF gốc, khổ giấy và tùy chọn của tác vụ | Xóa hàng đợi đang hoạt động |

### 7.2. Đọc log trước khi thay đổi

```bash
sudo journalctl -u cups.service -b --since '15 minutes ago' --no-pager
```

`-u` lọc unit, `-b` giới hạn lần khởi động hiện tại và `--since` giới hạn thời gian. Chạy lại một lần thử có kiểm soát, ghi thời điểm và ID rồi đối chiếu. Journal có thể chủ yếu ghi việc khởi động/dừng; không mặc định nó chứa mọi lỗi của CUPS. Xem [journalctl của systemd](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

CUPS còn có thể ghi lỗi tại:

```bash
sudo tail -n 80 /var/log/cups/error_log
```

Vị trí và mức ghi log phụ thuộc cấu hình. File không tồn tại hoặc ít dòng chưa đủ kết luận dịch vụ không lỗi. Hướng dẫn Ubuntu mô tả log này trong [phần chẩn đoán CUPS](https://ubuntu.com/server/docs/how-to/networking/cups-print-server/).

Khi cần nhiều chi tiết hơn, ghi nhận trạng thái debug ban đầu:

```bash
cupsctl | grep '^_debug_logging='
sudo cupsctl --debug-logging
```

Thử lại đúng một tác vụ rồi đọc log. Nếu trước đó debug tắt, trả lại bằng:

```bash
sudo cupsctl --no-debug-logging
```

Không tắt cấu hình debug đã được quản trị viên bật cho mục đích khác. Log có thể lộ tên tài liệu, tài khoản và địa chỉ nội bộ; lọc dữ liệu nhạy cảm trước khi chia sẻ. Các cờ trên được mô tả tại [cupsctl](https://www.cups.org/doc/man-cupsctl.html).

### 7.3. Khôi phục hàng đợi sau khi xử lý nguyên nhân

Trước tiên kiểm tra tác vụ đang chờ. Việc bật lại có thể làm các tài liệu cũ bắt đầu in ngay:

```bash
lpstat -o Lab_MFP
sudo cupsenable Lab_MFP
```

`cupsenable` cho phép hàng đợi tiếp tục xử lý. Chỉ làm sau khi đã giải quyết lỗi như hết giấy hoặc URI sai. Xem [cupsenable](https://www.cups.org/doc/man-cupsenable.html).

Nếu hàng đợi từ chối tác vụ mới và bạn đã xác nhận cần nhận lại:

```bash
sudo cupsaccept Lab_MFP
```

Đây là trạng thái khác với dừng xử lý. Không bỏ qua một quyết định tạm ngừng nhận việc của quản trị viên. Xem [cupsaccept](https://www.cups.org/doc/man-cupsaccept.html).

Không dùng `chmod 777` cho thiết bị, không chạy ứng dụng quét bằng root để sử dụng hằng ngày và không tắt toàn bộ tường lửa. Các cách này che lấp nguyên nhân hoặc mở rộng quyền ngoài nhu cầu bài học.

## 8. Bài thực hành tổng hợp: một máy đa năng trong phòng lab

### Đề bài

Bạn được phép quản trị một Ubuntu Desktop 24.04 LTS và một máy đa năng trên LAN riêng. Thiết bị đã được xác nhận hỗ trợ IPP Everywhere và eSCL. Quản trị viên cung cấp URI in `ipp://192.168.50.40/ipp/print`; không có hàng đợi `Lab_MFP` từ trước. Không có tác vụ của người khác và không yêu cầu chia sẻ máy in qua máy trạm.

Hãy hoàn thành:

1. Ghi phiên bản Ubuntu, kiểm tra gói và dịch vụ đang có.
2. Thêm một hàng đợi tên `Lab_MFP`, giữ chế độ không chia sẻ.
3. Ghi kết quả trạng thái scheduler, URI, nhận tác vụ và bật xử lý.
4. In một PDF A4 một trang, một bản; ghi ID và kiểm tra giấy thực tế.
5. Quét một trang thử không nhạy cảm bằng Document Scanner, lưu thành PDF rồi mở lại.
6. Giải thích hướng điều tra nếu in thành công nhưng `scanimage -L` không thấy thiết bị.

Không cần sửa Netplan, mở quản trị từ xa hoặc cài máy chủ `saned` cho bài này. Địa chỉ IP trong đề chỉ dùng cho mô hình lab; trên mạng thật phải thay bằng dữ kiện được cấp.

### Tự đối chiếu

- Hàng đợi được thêm đúng một lần và trỏ đúng URI; không trùng một hàng đợi đã có.
- Scheduler đáp ứng; hàng đợi vừa bật xử lý vừa nhận việc. Chỉ ghi “CUPS active” là chưa đủ bằng chứng.
- Có ID của lần thử và một tờ giấy đúng nội dung; không suy ra thành công chỉ từ thông báo nhận yêu cầu.
- File quét mở được, đủ trang và đọc rõ; không lưu dữ liệu cá nhân trong thư mục chia sẻ.
- Nếu quét lỗi, kiểm tra `sane-airscan`, khám phá eSCL và chính sách LAN. Thành công của IPP không xác nhận dịch vụ eSCL đã bật hoặc được phép truy cập.
- Nếu không có thiết bị thật, ghi rõ phần nào chỉ kiểm tra cấu hình; không tự ghi kết quả in hoặc quét là đạt.

### Dọn cấu hình do bài lab tạo

Giữ lại cấu hình nếu đây là máy bạn cần dùng. Chỉ xóa khi đã xác nhận hàng đợi là của bài lab, không còn tác vụ cần giữ và không phải máy dùng chung:

```bash
lpstat -o Lab_MFP
sudo lpadmin -x Lab_MFP
```

Lệnh xóa hàng đợi cũng có thể xóa/hủy tác vụ của hàng đợi đó, nên không dùng như một phép thử sửa lỗi. Nếu đã đổi máy mặc định, chọn lại máy trước đó. Không gỡ chung các gói hệ thống chỉ để dọn một hàng đợi. Hành vi xóa được mô tả trong [lpadmin](https://www.cups.org/doc/man-lpadmin.html).

## 9. Ghi nhớ về phiên bản và phạm vi bảo mật

- Các lệnh quản lý hàng đợi ở đây nhắm tới CUPS 2.x. Upstream đã đánh dấu mô hình driver/PPD truyền thống là hướng sẽ bị loại bỏ; điều đó không có nghĩa mọi bản Ubuntu hiện có đều đã bỏ PPD. Ưu tiên tài liệu theo phiên bản và `man` cục bộ trước khi áp dụng cho bản CUPS khác.
- GNOME, KDE và Xfce có giao diện thêm máy in khác nhau. Xác minh bằng chức năng và hàng đợi, không chỉ bằng vị trí nút trên ảnh chụp cũ.
- Máy trạm in tới một máy mạng không cần trở thành máy chủ in cho toàn LAN. Không bật chia sẻ, quản trị từ xa hay mở cổng vào Internet để khắc phục lỗi phát hiện thiết bị.
- Sau nâng cấp LTS, kiểm tra lại URI, bản in một trang và một lần quét. Đừng cài chồng bộ driver cũ khi chưa biết thành phần nào đã thay đổi.

**Nguyên tắc chính:** kiểm tra kết nối, xác minh dịch vụ, đọc trạng thái hàng đợi, thử một tác vụ và kiểm chứng kết quả vật lý. Với máy quét, kiểm tra riêng đường SANE; sửa từng lớp thay vì cài lại toàn bộ hệ thống.

