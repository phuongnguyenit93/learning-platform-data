# Cấu hình âm thanh, Bluetooth, webcam và thiết bị ngoại vi

## Mục tiêu và môi trường

Bài học thuộc chương **Máy trạm Ubuntu** của module **OPERATING_SYSTEM_LINUX**. Sau bài này, bạn có thể chọn đúng loa và micro, ghép nối Bluetooth, kiểm tra webcam, cấu hình ngoại vi thông dụng và khoanh vùng lỗi mà không vội cài lại driver.

Môi trường tham chiếu là **Ubuntu Desktop 24.04 LTS (Noble Numbat), phiên GNOME mặc định, đăng nhập trực tiếp tại máy**. Ubuntu Server không có sẵn các bảng Settings này. Trên bản Ubuntu khác hoặc môi trường desktop khác, tên mục và dịch vụ có thể thay đổi. Tài liệu giao diện Ubuntu Desktop Guide dùng nhánh `stable`; với thành phần hệ thống, bài dùng tài liệu nhánh 24.04 và manpage `noble`.

Các lệnh chẩn đoán bên dưới chỉ đọc thông tin. Chạy trong Terminal của người đang đăng nhập desktop, không chạy toàn bộ phiên làm việc bằng `root`. Công cụ tùy chọn chưa được cài không phải bằng chứng thiết bị hỏng.

## 1. Xác định lỗi nằm ở lớp nào

Một thiết bị “đã cắm vào” chưa chắc đã sẵn sàng cho ứng dụng. Có thể dùng mô hình sau để đặt câu hỏi:

| Lớp | Điều cần xác nhận |
|---|---|
| Kết nối vật lý | Thiết bị có điện, đủ pin, cáp truyền dữ liệu tốt, đúng cổng, không bị nút tắt vật lý chặn |
| Nhân Linux và firmware | Máy nhận phần cứng và có thành phần hỗ trợ đúng model |
| Dịch vụ | Dịch vụ âm thanh hoặc Bluetooth hoạt động trong đúng phạm vi người dùng/hệ thống |
| Cấu hình | Đã chọn đúng thiết bị, cổng và chế độ hoạt động |
| Quyền và ứng dụng | Ứng dụng được phép truy cập và không giữ lựa chọn cũ |

Đây là mô hình chẩn đoán, không phải mọi ngoại vi đều đi qua cùng một dịch vụ. Chẳng hạn bàn phím USB không cần PipeWire.

Trước khi thay đổi, ghi lại phiên bản Ubuntu, kernel, model thiết bị và hiện tượng cụ thể. Với USB, hai lệnh sau giúp xem thiết bị và cây kết nối:

```bash
lsusb
lsusb -t
```

Trong kết quả `lsusb`, mã dạng `vvvv:pppp` là mã hãng và sản phẩm. Dùng mã này để nhận diện chính xác, không chỉ dựa vào tên thương mại. Thiết bị có tên trong danh sách mới chứng minh bước nhận diện USB, chưa chứng minh micro thu được tiếng hay webcam có hình. Xem [manpage lsusb của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/lsusb.8.html).

Thử cổng trực tiếp trên máy trước khi kết luận lỗi driver. Nếu lỗi chỉ xuất hiện qua hub hoặc dock, cần kiểm tra riêng cáp, nguồn cấp và đường kết nối đó.

## 2. Cấu hình âm thanh: tách đầu ra và đầu vào

### 2.1. Hiểu đúng các thành phần

Ở cấu hình Desktop tham chiếu, PipeWire đảm nhiệm máy chủ âm thanh; WirePlumber quản lý chính sách và phiên thiết bị. `pipewire-pulse` cung cấp khả năng tương thích cho ứng dụng dùng giao thức PulseAudio. Vì vậy, tên “PulseAudio” xuất hiện trong một công cụ không đủ để kết luận máy đang chạy máy chủ PulseAudio truyền thống. Xem [pipewire-pulse trong Noble](https://manpages.ubuntu.com/manpages/noble/man1/pipewire-pulse.1.html) và [gói WirePlumber của Noble](https://packages.ubuntu.com/noble/wireplumber).

Phân biệt ba khái niệm:

- **Output / đầu ra:** nơi phát tiếng, như loa laptop, tai nghe USB hoặc màn hình HDMI.
- **Input / đầu vào:** nơi thu tiếng, như micro laptop, micro tai nghe hoặc micro webcam.
- **Profile / chế độ thiết bị:** tập chức năng đang được sử dụng, đặc biệt quan trọng với tai nghe Bluetooth.

Một thiết bị có thể cung cấp cả input và output, nhưng hai lựa chọn này vẫn cần kiểm tra riêng.

### 2.2. Chọn loa hoặc tai nghe

Mở **Settings → Sound**, hoặc tìm “Sound” từ Activities. Trong **Output**, chọn thiết bị muốn nghe và dùng **Test** nếu có. Bắt đầu với âm lượng thấp, kiểm tra cả nút âm lượng trên thiết bị.

Khi cắm màn hình HDMI, âm thanh có thể được đưa tới màn hình thay vì loa laptop. Tai nghe USB cũng là một thiết bị âm thanh riêng. Nếu âm thanh thử của hệ thống đúng nhưng một ứng dụng vẫn im lặng, kiểm tra mute, âm lượng và lựa chọn loa ngay trong ứng dụng. Hướng dẫn giao diện: [Use different speakers or headphones](https://help.ubuntu.com/stable/ubuntu-help/sound-usespeakers.html.en).

### 2.3. Chọn micro

Trong **Input**, chọn micro cần dùng, nói ở mức bình thường và quan sát thanh mức tín hiệu. Nếu thanh không phản ứng, kiểm tra mute vật lý trước khi tăng âm lượng. Không đẩy mức thu lên tối đa ngay vì có thể làm tiếng méo hoặc tăng tiếng ồn.

Webcam có micro riêng không có nghĩa đó là micro bạn muốn dùng. Với máy có nhiều nguồn thu, chọn theo tên thiết bị rồi xác nhận bằng tín hiệu thực tế. Hướng dẫn: [Use a different microphone](https://help.ubuntu.com/stable/ubuntu-help/sound-usemic.html.tr).

Ứng dụng họp có thể giữ lựa chọn micro/loa riêng, khác mặc định của hệ thống. Do đó, thanh Input hoạt động chỉ xác nhận hệ thống thu được tiếng, chưa xác nhận ứng dụng đang lấy đúng nguồn.

### 2.4. Kiểm tra dịch vụ mà chưa khởi động lại

```bash
systemctl --user --no-pager status pipewire.service pipewire-pulse.service wireplumber.service
```

`--user` truy vấn dịch vụ của người đang đăng nhập. Không thêm `sudo`: làm vậy có thể truy vấn sai phiên. Trạng thái `failed`, unit không tồn tại và không kết nối được user bus là những tình huống khác nhau, cần đọc thông báo thay vì dùng chung một cách sửa.

Nếu đang họp hoặc ghi âm, không restart dịch vụ để “thử vận may” vì có thể ngắt luồng đang chạy. Ý nghĩa phạm vi dịch vụ được mô tả trong [systemctl của Noble](https://manpages.ubuntu.com/manpages/noble/man1/systemctl.1.html).

## 3. Bluetooth: ghép nối chưa phải là hoàn tất cấu hình

### 3.1. Ghép nối an toàn bằng giao diện

1. Kiểm tra pin, bật thiết bị và đưa thiết bị vào chế độ ghép nối theo hướng dẫn của hãng.
2. Mở **Settings → Bluetooth**, bật Bluetooth trên máy.
3. Chọn đúng thiết bị trong danh sách; kiểm tra mã xác nhận nếu thiết bị yêu cầu.
4. Chỉ xác nhận khi mã khớp và bạn chủ động ghép nối thiết bị đó.
5. Khi trạng thái là **Connected**, kiểm tra chức năng thực tế: nhập phím, di chuyển chuột hoặc chọn tai nghe trong Sound.

Không chấp nhận yêu cầu ghép nối bất ngờ từ thiết bị lạ. Với bàn phím, đọc kỹ hướng dẫn nhập mã trên màn hình. Xem [hướng dẫn ghép nối của Ubuntu](https://help.ubuntu.com/stable/ubuntu-help/bluetooth-connect-device.html.en).

**Pairing** lưu quan hệ ghép nối; **Connected** mô tả kết nối hiện tại. Thiết bị đã từng ghép nối vẫn có thể đang tắt, hết pin hoặc nối với máy khác.

### 3.2. Chọn đúng profile âm thanh

Với tai nghe Bluetooth truyền thống:

| Nhu cầu | Chế độ thường gặp | Điều cần kiểm tra |
|---|---|---|
| Nghe nhạc | A2DP / High Fidelity Playback | Đúng đầu ra, không giả định micro tai nghe hoạt động trong chế độ này |
| Đàm thoại bằng micro tai nghe | HSP/HFP / Headset hoặc Handsfree | Cả input và output, chất lượng nghe có thể khác A2DP |
| Bàn phím hoặc chuột | HID hoặc HOGP tùy thiết bị | Phím, nút và con trỏ, không tìm cấu hình âm thanh |

Danh sách chế độ phụ thuộc tai nghe, bộ điều khiển và phần mềm, không phải máy nào cũng hiện các lựa chọn giống nhau. Bộ kiểm thử chứng nhận Ubuntu 24.04 kiểm tra A2DP riêng với HSP/HFP, nên cần xác nhận chức năng phát và thu riêng. Tham khảo [phạm vi chứng nhận Desktop 24.04](https://certification.canonical.com/docs/programmes/desktop/Desktop_Coverage_Guide_24.04/).

### 3.3. Khi không thấy Bluetooth

```bash
rfkill --output ID,TYPE,SOFT,HARD
systemctl --no-pager status bluetooth.service
```

- `SOFT` bị chặn: kiểm tra chế độ máy bay và công tắc Bluetooth trong phần mềm.
- `HARD` bị chặn: kiểm tra nút phần cứng hoặc thiết lập firmware của máy; bỏ chặn phần mềm không giải quyết được chặn vật lý.
- Không có bộ điều khiển: xem lại nhận diện phần cứng và firmware, đừng tiếp tục xóa rồi ghép nối tai nghe.

Ý nghĩa chặn mềm/cứng: [rfkill của Noble](https://manpages.ubuntu.com/manpages/noble/man8/rfkill.8.html).

BlueZ là thành phần Bluetooth ở không gian người dùng; driver nhân và firmware vẫn cần hoạt động trước đó. Nếu nhật ký báo không tải được firmware, ghi đúng mã thiết bị và tên firmware để đối chiếu nguồn Ubuntu hoặc tài liệu hãng. Không chép firmware ngẫu nhiên hay chạy script sửa lỗi không rõ nguồn. Xem [Hardware stack 24.04](https://ubuntu.com/desktop/docs/en/24.04/explanation/hardware-stack/) và [Bluetooth troubleshooting 24.04](https://ubuntu.com/desktop/docs/en/24.04/how-to/troubleshoot/bluetooth/).

## 4. Webcam: nhận diện, quyền và hình ảnh là ba bước khác nhau

### 4.1. Kiểm tra trước ở mức người dùng

Kiểm tra nắp che camera, phím tắt camera và kết nối USB. Sau đó chọn đúng camera trong ứng dụng đang dùng, mở phần xem trước thay vì tham gia một cuộc gọi thật. Đóng các ứng dụng khác có thể đang sử dụng camera.

Nếu hình tối hoặc giật, kiểm tra ánh sáng và thử mức phân giải thấp hơn trong ứng dụng. Không coi hình đen là bằng chứng chắc chắn thiếu driver.

Với công cụ `v4l2-ctl` đã được cài từ gói `v4l-utils`, có thể liệt kê thiết bị Video4Linux:

```bash
v4l2-ctl --list-devices
```

Danh sách có thể chứa nhiều node cho một thiết bị. Không mặc định `/dev/video0` luôn là webcam cần dùng, cũng không suy ra số camera từ số node. Lệnh này liệt kê thiết bị, không tự kiểm tra hình ảnh. Tham khảo [v4l2-ctl của Noble](https://manpages.ubuntu.com/manpages/noble/man1/v4l2-ctl.1.html).

Không phải camera tích hợp nào cũng nối qua USB. Với camera MIPI, thiếu tên trong `lsusb` không đủ để kết luận camera hỏng; cần đối chiếu đúng model máy, kernel và hỗ trợ OEM. Nhánh 24.04 có ghi chú riêng về camera trong [release notes chính thức](https://documentation.ubuntu.com/release-notes/24.04/).

### 4.2. Kiểm tra quyền ứng dụng và trình duyệt

Quyền của website và quyền của ứng dụng đóng gói là hai lớp độc lập.

- Trong Firefox, mở bảng quyền của trang hoặc phần **Permissions** trong Settings để kiểm tra Camera và Microphone. Chỉ cấp cho trang bạn tin cậy, rồi chọn đúng nguồn trong trang họp.
- Nếu chỉ một website lỗi, kiểm tra quyền của website đó trước khi thay đổi cấu hình toàn máy.

Mozilla mô tả cách xem và đặt lại từng quyền tại [Camera and microphone permissions](https://support.mozilla.org/en-US/kb/how-manage-your-camera-and-microphone-permissions).

Với bản Firefox dạng Snap đã cài, có thể xem kết nối quyền bằng:

```bash
snap connections firefox
```

Tìm các dòng liên quan `camera` và `audio-record`. Cột **Slot** là `-` biểu thị plug chưa kết nối. Lệnh chỉ xem, không cấp quyền. Không giả định mọi ứng dụng Snap có cùng plug hoặc mọi quyền đều được tự nối. Chỉ bật quyền còn thiếu cho đúng ứng dụng có nhu cầu, qua cơ chế quản lý quyền phù hợp. Xem [Snap: Connect interfaces](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/).

Không dùng cách mở rộng quyền truy cập cho mọi người vào `/dev/video*`, không tắt cơ chế cô lập ứng dụng và không chạy trình duyệt bằng root để tránh một lỗi quyền.

## 5. Thiết bị ngoại vi thông dụng

| Thiết bị | Nơi cấu hình hoặc cách xác nhận | Lưu ý |
|---|---|---|
| Chuột, touchpad | Settings → Mouse & Touchpad; kiểm tra tốc độ, cuộn và nút | Thiết bị cắm USB qua đầu thu riêng không nhất thiết là Bluetooth |
| Bàn phím | Settings → Keyboard; kiểm tra bố cục trong trình soạn thảo | Gõ sai ký tự có thể do layout, không phải hỏng bàn phím |
| Màn hình ngoài | Settings → Displays; kiểm tra màn hình, độ phân giải và bố trí | Hình ảnh và âm thanh HDMI cần kiểm tra riêng |
| Máy in USB | Settings → Printers; chọn đúng máy, xem hàng đợi | Không tự cài driver hãng khi chưa xác nhận model và nguồn |
| USB lưu trữ | Files; xác nhận đúng tên ổ và khả năng mở tệp | Tháo an toàn trước khi rút, không format để thử nhận diện |
| Webcam, âm thanh qua dock | Kiểm tra từng chức năng riêng | Một dây dock hoạt động không chứng minh tất cả chức năng của dock hoạt động |

Ubuntu tập hợp hướng dẫn theo từng nhóm ở [Hardware & drivers](https://help.ubuntu.com/stable/ubuntu-help/hardware.html.en).

Với máy in, thao tác thêm thiết bị có thể yêu cầu quyền quản trị. Chỉ chọn đúng máy mà bạn được phép sử dụng; trang in thử tiêu thụ giấy và mực, vì vậy chỉ in khi cần xác minh. Xem [Set up a local printer](https://help.ubuntu.com/stable/ubuntu-help/printing-setup.html.en).

Với ổ ngoài, đóng tệp đang dùng, chọn biểu tượng tháo/eject trong Files và chờ hệ thống cho phép trước khi rút. Nếu báo thiết bị đang bận, xử lý ứng dụng đang dùng ổ thay vì rút ngay. Xem [Safely remove an external drive](https://help.ubuntu.com/stable/ubuntu-help/files-removedrive.html.en).

## 6. Một ví dụ thực hành: chọn đúng tai nghe USB

### Đề bài

Máy Ubuntu Desktop 24.04 có loa và micro tích hợp. Bạn có một tai nghe USB kèm micro thuộc quyền sử dụng của mình. Hãy cấu hình để tiếng thử phát ở tai nghe và hệ thống nhận tín hiệu từ micro tai nghe.

Chỉ thay đổi lựa chọn input/output của phiên desktop. Không cài gói, không ghi âm, không mở cuộc gọi và không thay cấu hình dịch vụ. Ghi lại thiết bị cùng mức âm lượng ban đầu để hoàn nguyên.

### Thực hiện

1. Cắm tai nghe trực tiếp vào máy. Nếu cần kiểm tra nhận diện, dùng `lsusb` và đối chiếu tên hoặc mã thiết bị.
2. Mở **Settings → Sound**. Chọn tai nghe USB trong **Output**; đặt âm lượng thấp rồi dùng **Test**.
3. Chọn micro của tai nghe trong **Input**. Mở mute vật lý nếu có, nói một câu bình thường và quan sát thanh tín hiệu.
4. Bật mute vật lý trên tai nghe nếu thiết bị có chức năng này; xác nhận tín hiệu giảm hoặc dừng, rồi trở lại trạng thái mong muốn.

### Tự đối chiếu

| Kiểm tra | Kết quả đạt |
|---|---|
| Đầu ra | Nghe tiếng thử ở tai nghe, không phải loa laptop |
| Đầu vào | Thanh tín hiệu của micro đã chọn phản ứng với lời nói |
| An toàn | Âm lượng dễ chịu, không cần quyền root hay thay đổi driver |

Nếu chỉ đạt một trong hai mục đầu, chưa hoàn tất. Kiểm tra lại lựa chọn còn lại và mute, không cài lại hệ thống âm thanh.

**Hoàn nguyên:** chọn lại input/output và mức âm lượng đã ghi. Việc này có thể giữ nguyên tai nghe đang cắm; rút thiết bị không thay thế cho việc kiểm tra lại cấu hình mong muốn.

## 7. Khoanh vùng lỗi và thu thập bằng chứng

Ưu tiên thay đổi một yếu tố mỗi lần để biết điều gì có tác dụng.

| Hiện tượng | Bước tiếp theo |
|---|---|
| USB không được nhận diện | Kiểm tra nguồn, cáp truyền dữ liệu, cổng trực tiếp; so sánh trên máy khác nếu có quyền |
| Hệ thống thử tiếng được, một ứng dụng không được | Kiểm tra mute, đầu ra riêng và quyền của ứng dụng |
| Input có tín hiệu, cuộc họp không nhận tiếng | Kiểm tra nguồn thu và quyền trong ứng dụng/trang họp |
| Bluetooth Connected nhưng không nghe | Kiểm tra Output và profile, không chỉ trạng thái kết nối |
| Bluetooth chập chờn sau suspend | Ghi thời điểm và kiểm tra nhật ký; thử riêng kết nối lại thiết bị |
| Camera xem trước được ở một ứng dụng nhưng lỗi ở ứng dụng khác | Kiểm tra quyền, nguồn camera và ứng dụng đang chiếm thiết bị |
| Chỉ lỗi khi qua dock | Thử cổng trực tiếp, rồi kiểm tra từng thành phần đường kết nối |

Để đọc nhật ký gần lúc tái hiện lỗi:

```bash
journalctl --user -b -u pipewire.service -u wireplumber.service --since "10 minutes ago" --no-pager
journalctl -b -u bluetooth.service --since "10 minutes ago" --no-pager
```

`-b` giới hạn lần khởi động hiện tại. Hai lệnh khác phạm vi: dịch vụ người dùng và dịch vụ hệ thống. Nếu không có bản ghi, kiểm tra quyền đọc và việc lưu journal; kết quả trống chưa chứng minh không có lỗi. Chỉ dùng quyền quản trị để đọc nhật ký hệ thống khi thực sự cần và được phép. Xem [journalctl của Noble](https://manpages.ubuntu.com/manpages/noble/man1/journalctl.1.html).

Khi chuyển cho bộ phận hỗ trợ, gửi phiên bản Ubuntu/kernel, model hoặc mã phần cứng, thời điểm lỗi, đường kết nối và bước tái hiện tối thiểu. Chỉ trích phần log liên quan; che tên người dùng, địa chỉ thiết bị và thông tin riêng trước khi đăng công khai.

Không áp dụng hàng loạt mẹo như xóa cấu hình âm thanh, tháo module nhân, gỡ các gói desktop hoặc tắt bảo vệ để chữa mọi lỗi. Nếu cần cập nhật kernel/firmware, dùng quy trình cập nhật được hỗ trợ cho đúng phiên bản và lên lịch ngoài giờ sử dụng. Sau khi sửa, kiểm tra lại chức năng mục tiêu, quyền truy cập và khả năng hoạt động sau kết nối lại.

## Kết luận

Cấu hình ngoại vi tốt bắt đầu từ ba việc: nhận diện đúng thiết bị, chọn đúng chức năng và xác nhận bằng hành vi thực tế. Giữ riêng kiểm tra input/output, pairing/kết nối và nhận diện camera/quyền ứng dụng. Khi gặp lỗi, đi từ vật lý tới phần mềm, chỉ thay đổi phần có bằng chứng và luôn biết cách quay về cấu hình ban đầu.
