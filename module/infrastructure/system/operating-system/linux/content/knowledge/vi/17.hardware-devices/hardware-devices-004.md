# Chẩn đoán thiết bị không nhận diện hoặc thiếu firmware

Một máy Ubuntu không hiện Wi-Fi, không thấy ổ USB hoặc không xuất âm thanh có thể gặp các lỗi rất khác nhau. Có trường hợp thiết bị chưa được liệt kê trên bus; có trường hợp kernel đã thấy thiết bị nhưng chưa có driver phù hợp; có trường hợp driver chạy rồi nhưng không nạp được firmware; cũng có trường hợp mọi lớp phần cứng đã hoạt động và vấn đề nằm ở cấu hình sử dụng.

Chẩn đoán đúng bắt đầu bằng việc tìm tầng đầu tiên chưa có bằng chứng thành công. Bài học này xây dựng quy trình đó cho máy trạm và máy chủ Linux, dùng Ubuntu làm môi trường thực hành. Trọng tâm là nhận diện nguyên nhân và chọn hướng khắc phục có cơ sở, thay vì cài thêm nhiều gói hoặc thay đổi hệ thống theo một dòng lỗi riêng lẻ.

## Mục tiêu và phạm vi

Sau bài học, bạn cần có khả năng:

- Phân biệt lỗi liệt kê thiết bị, thiếu driver, nạp firmware thất bại và lỗi chức năng ở lớp trên.
- Thu thập định danh thiết bị, kernel đang chạy và nhật ký đúng thời điểm.
- Đọc một yêu cầu firmware theo tên tệp và kết quả cuối của cả chuỗi khởi tạo.
- Đối chiếu tệp firmware với đường tìm kiếm, gói cung cấp và phiên bản Ubuntu.
- Nhận ra các nhánh khác như sai kernel/module, Secure Boot, initramfs hoặc thiết bị chưa được cấp cho máy ảo.
- Chuẩn bị kế hoạch sửa, kiểm tra sau sửa và hoàn tác phù hợp với phạm vi ảnh hưởng.

Phần thực hành bắt buộc chỉ đọc thông tin. Các ví dụ cài gói được đánh dấu là thao tác thay đổi và chỉ dùng sau khi đã chọn đúng nhánh xử lý. Bài không yêu cầu flash firmware thiết bị, đổi cấu hình UEFI, tháo driver đang dùng hoặc khởi động lại máy.

Các tên `labwifi`, đường `labwifi/chip-a-2.bin` và mã định danh có nhãn giả định trong tình huống là dữ liệu học tập. Chúng không phải driver hay tệp phải có trên máy Ubuntu của bạn.

## 1. Thay câu “máy không nhận” bằng một triệu chứng kiểm chứng được

Trước khi chạy lệnh, mô tả bối cảnh:

| Câu hỏi | Dữ kiện cần ghi |
|---|---|
| Thiết bị gì? | Chức năng, hãng/mẫu nếu biết, loại kết nối |
| Thiết bị ở đâu? | Máy vật lý, host, máy ảo, container, kết nối từ xa |
| Điều gì không xảy ra? | Không có dòng trên bus, không có interface/node, không dùng được chức năng |
| Khi nào bắt đầu? | Cài mới, đổi kernel, cập nhật gói, resume, tháo/cắm hoặc không rõ |
| Trước đó có hoạt động không? | Kernel/bản hệ điều hành và điều kiện đã biết |
| Có ảnh hưởng gì? | Mất mạng quản trị, storage đang dùng, chỉ một ngoại vi thử nghiệm |

Ví dụ rõ hơn “Wi-Fi không nhận”:

```text
Trên laptop vật lý, sau lần khởi động bằng kernel mới,
adapter vẫn xuất hiện trong danh sách PCI nhưng không có interface Wi-Fi.
Kernel cũ đã được ghi nhận hoạt động trước đợt cập nhật.
Chưa xác định có lỗi firmware hay lỗi nạp module.
```

Mô tả này chưa đoán nguyên nhân nhưng đã thu hẹp câu hỏi. Nó gợi ý kiểm tra binding và log của adapter trên kernel hiện tại, thay vì bắt đầu từ mật khẩu mạng hoặc thay cáp nguồn.

Nếu chỉ ứng dụng không thấy thiết bị, hỏi thêm ứng dụng đang chạy trực tiếp, trong container hay môi trường đóng gói có giới hạn truy cập. Kernel host đã nhận thiết bị không có nghĩa mọi ứng dụng đều được cấp quyền sử dụng nó.

## 2. Mô hình chẩn đoán theo tầng

Một đường khởi tạo thường có thể được tách như sau:

```text
Kết nối, nguồn, trạng thái nền tảng
  -> Thiết bị được liệt kê trên bus thích hợp
    -> Driver được chọn và thực hiện probe
      -> Driver nhận tài nguyên/firmware cần thiết
        -> Phân hệ tạo interface hoặc node
          -> Dịch vụ và ứng dụng sử dụng chức năng
```

Đây là mô hình đặt câu hỏi, không phải cam kết rằng mọi thiết bị có cùng trình tự. Một số thiết bị không cần tệp firmware từ hệ điều hành; một số dùng driver tích hợp trong kernel; các quan hệ nguồn, firmware nền tảng và bus có thể phức tạp hơn.

| Mốc | Bằng chứng phù hợp | Điều bằng chứng chưa chứng minh |
|---|---|---|
| Liệt kê trên bus | `lspci`, `lsusb` hoặc công cụ của bus thực tế | Driver đã khởi tạo thành công |
| Driver/binding | Thông tin driver, log probe, đường thiết bị | Firmware và mọi tài nguyên đã sẵn sàng |
| Firmware | Tên được yêu cầu, lỗi/kết quả nạp và log tiếp theo | Chức năng ứng dụng đã hoạt động |
| Đối tượng phân hệ | Interface mạng, block node, thiết bị âm thanh/video tương ứng | Cấu hình và quyền ứng dụng đúng |
| Công việc thực tế | Phép thử chức năng phù hợp | Hoạt động ổn định ở mọi vòng đời khác |

Tìm mốc sớm nhất chưa có bằng chứng. Nếu đã thấy thiết bị và driver trong log, không quay lại tuyên bố “máy hoàn toàn không phát hiện phần cứng”. Nếu thiết bị chưa xuất hiện trên bus đúng phạm vi, chưa có cơ sở nhảy ngay tới cài một gói firmware cho ngoại vi đó.

Cũng không khẳng định mọi trường hợp thiếu liệt kê đều là hỏng vật lý: controller, trạng thái nguồn, firmware nền tảng hoặc cấu hình cấp thiết bị có thể ảnh hưởng. Quy trình theo tầng giúp xác định bước cần kiểm tra, không thay thế tài liệu của nền tảng.

## 3. Driver, firmware tệp và firmware được flash là những thứ khác nhau

| Thành phần | Vai trò trong chẩn đoán |
|---|---|
| Driver kernel | Mã chạy trong kernel để quản lý thiết bị/chức năng |
| Module kernel | Một cách đóng gói driver hoặc chức năng có thể nạp; không phải mọi driver đều là module rời |
| Firmware do driver yêu cầu | Dữ liệu/mã mà driver lấy để đưa thiết bị vào trạng thái cần thiết |
| Firmware lưu trong thiết bị hoặc UEFI | Phần mềm nền tảng/thiết bị có quy trình cập nhật riêng |
| Cấu hình ứng dụng | Thiết lập để phần mềm sử dụng đối tượng hệ thống đã tạo |

Firmware loader của Linux cho phép driver yêu cầu một ảnh theo tên, nhận dữ liệu rồi xử lý cho thiết bị. Cơ chế đó không tự đồng nghĩa ghi vĩnh viễn một bản cập nhật vào flash của thiết bị. [API request_firmware của kernel](https://docs.kernel.org/driver-api/firmware/request_firmware.html).

Vì vậy:

- Cài một gói firmware không thay thế việc có driver hỗ trợ đúng ID thiết bị.
- Cài thêm driver không bảo đảm tệp firmware mà driver yêu cầu đã có.
- Thấy chữ “firmware” trong log không tự dẫn tới phải cập nhật BIOS/UEFI.
- Cập nhật firmware thiết bị bằng công cụ quản lý flash là một thay đổi khác với khôi phục một tệp trong gói Ubuntu.

Các CPU microcode, firmware âm thanh, đồ họa, Wi-Fi và nền tảng còn có thể được đóng gói theo cách khác nhau. Không coi một gói có tên quen thuộc là lời giải cho mọi loại firmware.

Để chọn hướng sửa, cần một chuỗi cụ thể: thiết bị nào, driver nào, yêu cầu nào, lỗi gì, tại giai đoạn nào.

## 4. Thu hồ sơ nền trước khi thay đổi

Một nhóm lệnh đọc cơ bản trên Ubuntu:

```bash
cat /etc/os-release
uname -r
uname -m
```

Ghi phiên bản Ubuntu, kernel đang chạy và kiến trúc. Kernel mới đã được cài trên đĩa chưa chắc là kernel đang chạy. Khi điều tra sau cập nhật, phân biệt ít nhất ba thứ: kernel của phiên hiện tại, bộ module tương ứng và gói firmware đang có.

Không đổi nhiều thành phần trước khi lưu bằng chứng. Nếu cập nhật kernel, driver và firmware cùng một lượt rồi lỗi biến mất, có thể khôi phục chức năng nhưng khó biết nguyên nhân và khó xây dựng phương án hoàn tác.

### Quan sát bus phù hợp

Với thiết bị PCI/PCIe:

```bash
lspci -Dnnk
```

Với thiết bị USB:

```bash
lsusb
lsusb -t
```

Với chức năng lưu trữ block:

```bash
lsblk -o NAME,TYPE,SIZE,TRAN,MOUNTPOINTS
```

Nếu cột không được hỗ trợ, xem `lsblk --help` và chọn cột của bản cài đặt. Bắt đầu bằng tài khoản hiện tại, ghi các phần bị giới hạn quyền.

Các công cụ quan sát những lớp khác nhau. Một USB Ethernet adapter không cần xuất hiện trong `lsblk`. Một ổ USB có thể được liệt kê dưới bridge USB, trong khi `lspci` chỉ hiện controller USB phía trên.

Thiết bị platform, I²C, SPI hoặc các bus khác cũng không bắt buộc hiện trong `lspci` hay `lsusb`. Phải chọn góc nhìn theo kiến trúc thiết bị, không coi hai danh sách này là toàn bộ mọi phần cứng Linux.

### Giữ định danh số

Với PCI, giữ địa chỉ đầy đủ và `vendor:device`; với USB, giữ bus/device hiện tại và `vendor:product`. Tên mô tả có thể phụ thuộc dữ liệu nhận diện. Tên chưa rõ không đồng nghĩa thiếu driver hoặc thiếu firmware.

Khi đã có địa chỉ PCI thực tế, thu hẹp bản ghi, ví dụ:

```bash
lspci -Dnnk -s 0000:03:00.0
```

Địa chỉ trên chỉ là minh họa. Dùng địa chỉ đã thấy trên máy hiện tại. Đọc `Kernel driver in use` riêng với `Kernel modules`: dòng sau không khẳng định mọi module được liệt kê đều đang gắn thiết bị.

Nếu function đang dùng driver dành cho passthrough hoặc một vai trò đặc biệt, xác minh thiết kế máy trước khi cố chuyển sang driver khác. “Không giống máy cá nhân” không phải bằng chứng binding sai.

## 5. Đọc nhật ký theo thiết bị và theo lần khởi động

Trên Ubuntu dùng systemd, bắt đầu bằng:

```bash
journalctl -k -b --no-pager
```

Để nhìn thứ tự sự kiện trong cùng lần boot bằng thời gian đơn điệu:

```bash
journalctl -k -b -o short-monotonic --no-pager
```

Khi cần so sánh các lần boot, trước tiên xem những lần còn nhật ký:

```bash
journalctl --list-boots
```

Nếu dữ liệu được giữ và có quyền đọc, xem lần trước:

```bash
journalctl -k -b -1 --no-pager
```

Không có log của lần trước không chứng minh lần đó không có lỗi; dữ liệu có thể không được lưu. Tương tự, log bị hạn chế quyền cần được ghi là giới hạn quan sát.

`dmesg` cũng có thể cung cấp thông tin kernel hiện còn trong bộ đệm:

```bash
dmesg
```

Bộ đệm có thể bị ghi đè và quyền đọc có thể bị hạn chế. Đừng coi nó là lịch sử đầy đủ của mọi lần khởi động.

### Tìm dòng liên quan rồi đọc ngữ cảnh

Một phép lọc có ích để định vị:

```bash
journalctl -k -b --no-pager | grep -i firmware
```

Kết quả lọc không phải toàn bộ câu chuyện. Sau khi tìm được dòng, đọc các sự kiện trước/sau thuộc cùng thiết bị. Giữ địa chỉ PCI, đường USB hoặc tên driver để tránh trộn lỗi của một thiết bị khác.

Không chỉ lấy các dòng cảnh báo/lỗi. Một dòng nạp thành công hoặc tạo interface ở sau có thể thay đổi cách diễn giải một cảnh báo ban đầu.

Một bản ghi hữu ích gồm:

```text
Lần boot và thời điểm:
Địa chỉ/đường thiết bị:
Driver ghi log:
Tên firmware được yêu cầu:
Lỗi lần yêu cầu đầu:
Các lần thử tiếp theo:
Kết quả cuối của probe/khởi tạo:
Đối tượng phân hệ xuất hiện hay chưa:
```

Khi cùng máy có Wi-Fi, Bluetooth, GPU và âm thanh, một dòng thiếu firmware của GPU không tự giải thích việc Wi-Fi không hoạt động. Mỗi giả thuyết phải gắn với đúng thiết bị và chuỗi khởi tạo của nó.

## 6. Đọc lỗi firmware theo toàn bộ chuỗi yêu cầu

Ví dụ nhật ký giả định:

```text
[    4.100] labwifi 0000:03:00.0: Direct firmware load for labwifi/chip-a-3.bin failed with error -2
[    4.104] labwifi 0000:03:00.0: loaded firmware labwifi/chip-a-2.bin
[    4.220] labwifi 0000:03:00.0: interface wlp3s0 registered
```

Nếu chỉ giữ dòng đầu, có thể đi đến kết luận sai rằng thiết bị không hoạt động vì thiếu firmware. Trong dữ liệu giả định này, driver đã thử một tên khác, nạp được và tạo interface.

Đối chiếu với chuỗi khác:

```text
[    4.100] labwifi 0000:03:00.0: Direct firmware load for labwifi/chip-a-2.bin failed with error -2
[    4.105] labwifi 0000:03:00.0: no supported firmware image found
[    4.110] labwifi 0000:03:00.0: probe aborted
```

Chuỗi thứ hai hỗ trợ giả thuyết thiếu ảnh cần thiết mạnh hơn vì kết quả cuối là dừng probe. Vẫn cần xác minh đúng tên, vị trí và nguồn gói trước khi sửa.

Driver có thể dùng yêu cầu firmware tùy chọn, cách lấy trực tiếp hoặc cơ chế dự phòng. Tài liệu API kernel mô tả nhiều loại yêu cầu và cách xử lý khác nhau; không phải mọi thất bại tìm một tên đều có cùng mức độ ảnh hưởng. [Các biến thể request_firmware](https://docs.kernel.org/driver-api/firmware/request_firmware.html).

### Mã lỗi cho biết hướng điều tra, không đủ để kết luận mọi nguyên nhân

Trong thông báo Linux kiểu trên, `-2` thường là `-ENOENT`: không tìm thấy đối tượng được yêu cầu ở bước đó. [Định nghĩa ENOENT trong Linux](https://github.com/torvalds/linux/blob/master/include/uapi/asm-generic/errno-base.h). Cần xem đó là kết quả của yêu cầu cụ thể, tại thời điểm và môi trường cụ thể. Không diễn giải nó thành “chắc chắn trên toàn máy không có bất kỳ tệp firmware nào”.

Các lỗi timeout, kiểm tra định dạng thất bại hoặc không giao tiếp được với thiết bị thuộc nhánh khác. Nếu log cho thấy tệp đã được đọc rồi thiết bị không khởi động được, việc chép thêm cùng một tệp không tự giải quyết vấn đề.

Nên ghi nguyên mã và thông báo, không chỉ ghi “firmware lỗi”. Nếu phải tra ý nghĩa mã lỗi, đối chiếu tài liệu kernel/driver và kiến trúc liên quan. Không ánh xạ tất cả các số âm thành thiếu tệp.

### Tên firmware là dữ kiện chính xác

Nếu driver yêu cầu:

```text
labwifi/chip-a-2.bin
```

thì thư mục con, chữ hoa/thường, hậu tố và phiên bản trong tên đều có ý nghĩa. Một tệp tên gần giống không tự đáp ứng được yêu cầu.

Đừng đổi tên `chip-a-1.bin` thành `chip-a-2.bin` hoặc tạo symlink để làm biến mất dòng “not found”. Tên có thể biểu diễn định dạng hoặc giao diện mà driver mong đợi. Cần ảnh tương thích thực sự, không chỉ đường dẫn tồn tại.

Một gói có rất nhiều firmware cũng chưa chứng minh chứa đúng ảnh cho revision hoặc biến thể bo mạch của thiết bị. Khi tài liệu driver nêu cần cả tệp cấu hình bo mạch, calibration hoặc nhiều ảnh, kiểm tra đủ tập yêu cầu liên quan.

## 7. Kiểm tra driver và module trước khi kết luận thiếu firmware

### Thiết bị được liệt kê nhưng driver có đang gắn không?

Với PCI, xem bản ghi có `Kernel driver in use`. Với USB, xem interface và driver trong `lsusb -t`. Đọc log probe để biết driver đã đi tới đâu.

`lsmod` có thể giúp quan sát module đang nạp:

```bash
lsmod
```

Nhưng một driver tích hợp trong kernel không cần xuất hiện như module rời. Ngược lại, thấy module trong `lsmod` không chứng minh nó đang gắn đúng thiết bị hoặc probe đã thành công.

Không lấy một tên hãng từ danh sách rồi đoán tên module. Dựa vào định danh phần cứng, dữ liệu tương thích và thông tin driver mà hệ thống cung cấp.

### modinfo mô tả đối tượng trên đĩa

Sau khi xác định đúng module, có thể xem metadata. Ví dụ dưới đây chỉ phù hợp nếu driver đã xác định trên máy là `iwlwifi`:

```bash
modinfo iwlwifi
modinfo -F filename iwlwifi
modinfo -F firmware iwlwifi
modinfo -F vermagic iwlwifi
```

`modinfo` đọc metadata của module và mặc định tìm theo bộ module tương ứng; có thể chỉ định kernel khác bằng `-k`. [modinfo(8)](https://man7.org/linux/man-pages/man8/modinfo.8.html).

Các giới hạn cần giữ:

- Danh sách `firmware` là thông tin khai báo trong module; nó có thể gồm nhiều biến thể cho nhiều thiết bị.
- Metadata không bảo đảm liệt kê mọi tên được driver tạo động khi chạy.
- Tệp module trên đĩa có thể đã được cập nhật sau khi một phiên bản khác được nạp vào kernel.
- Có metadata không đồng nghĩa thiết bị đã được hỗ trợ đầy đủ và khởi tạo thành công.

Tên firmware trong log của đúng thiết bị, kết hợp tài liệu driver, là căn cứ trực tiếp hơn việc yêu cầu cài mọi tệp hiện trong `modinfo`.

Nếu `modinfo` báo không tìm thấy module, kiểm tra tên, kernel đang chạy và gói module của chính kernel đó. Không chuyển ngay sang cài firmware, vì bạn chưa xác nhận driver cần thiết đã có.

### Cấu hình nạp module có thể làm thay đổi đường đi

Có thể xem cấu hình hiệu lực mà kmod biết:

```bash
modprobe -c
```

Khi đã có đúng tên module, chế độ mô phỏng một lời gọi cụ thể, ví dụ:

```bash
modprobe -n -v iwlwifi
```

`-n` không thực hiện chèn/gỡ module hoặc chạy lệnh install/remove; nó giúp quan sát đường xử lý của lời gọi đó. Đây không phải kiểm chứng rằng module thực sự sẽ nạp và phần cứng sẽ hoạt động. [modprobe(8)](https://man7.org/linux/man-pages/man8/modprobe.8.html).

Cần phân biệt đường nạp tường minh với tự động theo alias: chính sách blacklist có thể tác động khác nhau theo cách gọi. Không dùng một lần mô phỏng làm bằng chứng rằng mọi chính sách đều không cản đường tự động.

Khi cần, đọc dòng lệnh kernel hiện tại:

```bash
cat /proc/cmdline
```

Tìm cấu hình liên quan theo giả thuyết đã có. Không xóa blacklist, tùy chọn hoặc tham số boot của máy chỉ vì chúng có vẻ bất thường; có thể đó là chính sách dành thiết bị cho một mục đích khác.

Không dùng tùy chọn cưỡng ép bỏ kiểm tra phiên bản để vượt qua lỗi module không tương thích. Nếu kernel và module lệch nhau, khắc phục đúng bộ gói hoặc quá trình build của kernel đó.

## 8. Kiểm tra firmware ở đúng đường tìm kiếm

Đối với việc tìm trên hệ thống tệp, kernel mô tả các đường theo thứ tự:

```text
Đường tùy biến firmware_class.path, nếu được cấu hình
/lib/firmware/updates/<phiên-bản-kernel>/
/lib/firmware/updates/
/lib/firmware/<phiên-bản-kernel>/
/lib/firmware/
```

`<phiên-bản-kernel>` tương ứng kernel liên quan. Một tệp trong nhánh ưu tiên cao có thể ảnh hưởng tới việc chọn ảnh. [Đường tìm firmware của kernel](https://docs.kernel.org/driver-api/firmware/fw_search_path.html).

Trên máy dùng bố cục merged-/usr, `/lib/firmware` có thể dẫn tới nơi dưới `/usr/lib`. Hai cách viết đường dẫn không nhất thiết là hai kho độc lập. Kiểm tra liên kết thay vì chép cùng một tệp vào nhiều nơi theo phỏng đoán.

Có thể đọc đường tùy biến nếu thuộc tính tồn tại:

```bash
cat /sys/module/firmware_class/parameters/path
```

Không có thuộc tính hoặc không được đọc cần được ghi lại theo cấu hình kernel. Bài này không yêu cầu thay giá trị đường tìm kiếm.

### Kiểm tra chính tên đã yêu cầu

Với tên giả định của bài, một cách xem đích dự kiến ở đường nền là:

```bash
ls -l /lib/firmware/labwifi/chip-a-2.bin
```

Không chạy ví dụ này rồi kết luận máy bạn hỏng vì thiếu tệp giả định. Trong ca thật, thay bằng chính tên trong log và kiểm tra các đường tìm có liên quan.

`ls` thành công chỉ chứng minh đường đó hiện tồn tại hoặc có liên kết được hiển thị; còn phải kiểm tra đích liên kết, khả năng đọc ở giai đoạn yêu cầu và tính tương thích nội dung. Một symlink đứt không cung cấp firmware cho driver.

Đừng chỉ tìm theo phần đuôi cuối cùng của tên trong toàn bộ đĩa rồi dùng bất kỳ bản nào thấy được. Một bản trong thư mục tải xuống, root của container hoặc cây kernel khác không tự nằm trong đường mà driver đang sử dụng.

### Firmware nén và các tên tệp trên đĩa

Một số kernel/bản đóng gói hỗ trợ firmware nén, ví dụ dạng `.xz` hoặc `.zst`, khi có cấu hình loader tương ứng. Vì vậy không thấy bản không nén `foo.bin` chưa đủ để kết luận không có firmware được hỗ trợ. Cần đối chiếu kernel và gói đang dùng. [Cấu hình firmware loader của Linux](https://github.com/torvalds/linux/blob/master/drivers/base/firmware_loader/Kconfig).

Không tự giải nén hoặc đổi tên mọi tệp để “sửa đường dẫn”. Cách đóng gói và cấu hình kernel phải đi cùng nhau. Nếu kernel cũ không hỗ trợ một dạng mà gói mới đưa vào, đó là vấn đề phối hợp phiên bản cần xử lý ở nguồn gói phù hợp.

### Có tệp sau khi boot không chứng minh đã có lúc cần

Nếu driver chạy ở giai đoạn sớm trước khi root filesystem thật sẵn sàng, kho firmware mà nó nhìn thấy có thể nằm trong initramfs hoặc được cung cấp theo cơ chế khác. Một tệp vừa được cài sau boot không thay đổi lịch sử yêu cầu lúc khởi động.

Tương tự, ứng dụng trong container không phải nơi thích hợp để kết luận rằng host firmware loader đã nhìn thấy tệp. Firmware được yêu cầu bởi kernel/driver ở phạm vi vận hành của chúng; cài một gói chỉ bên trong container thường không sửa kho firmware của host.

Khi điều tra, luôn viết thêm câu hỏi thời điểm: “Tệp này đã sẵn sàng ở nơi driver tìm lúc nào?” thay vì chỉ “bây giờ có tệp hay không?”.

## 9. Từ tên firmware đến gói cung cấp trên Ubuntu

Ưu tiên xác định gói cung cấp đúng tệp trong kho phù hợp với bản Ubuntu của máy. Đừng bắt đầu bằng tải một tệp bất kỳ cùng tên từ một diễn đàn hoặc chép từ máy dùng bản phân phối khác.

Một chuỗi đối chiếu nên gồm:

```text
Tên driver và ID thiết bị
  -> Tên ảnh cần thiết theo log/tài liệu
    -> Gói chứa ảnh trên đúng bản Ubuntu
      -> Phiên bản đã cài và ứng viên từ kho
        -> Tệp thực tế và thời điểm nó sẵn sàng
```

### Xem gói đã cài

Có thể khảo sát các gói liên quan:

```bash
dpkg-query -W -f='${binary:Package}\t${Version}\t${db:Status-Status}\n' 'linux-firmware*'
```

Mẫu được đặt trong dấu nháy đơn để shell không tự mở rộng. Đọc trạng thái thực tế, không chỉ thấy tên gói rồi kết luận đã cài hoàn chỉnh.

Để xem một gói cụ thể đã biết:

```bash
dpkg-query -s linux-firmware
dpkg-query -L linux-firmware
```

`dpkg-query` tra cơ sở dữ liệu gói; danh sách tệp và trạng thái là bằng chứng về quản lý gói, không tự chứng minh mọi tệp hiện còn nguyên vẹn hoặc driver đã đọc được. [dpkg-query(1)](https://man7.org/linux/man-pages/man1/dpkg-query.1.html).

### Không mặc định linux-firmware luôn chứa trực tiếp mọi ảnh

Ubuntu có các cách đóng gói khác nhau theo phiên bản và cập nhật. `linux-firmware` có thể là gói chứa ảnh hoặc metapackage kéo theo các gói firmware chi tiết; cũng có firmware do gói riêng cung cấp. Vì vậy cần tra đúng tệp và các dependency thực tế. [Danh sách gói linux-firmware theo bản Ubuntu](https://packages.ubuntu.com/search?keywords=linux-firmware&lang=en).

Điều này có hai hệ quả:

- `dpkg-query -L linux-firmware` ít tệp không tự chứng minh firmware của máy bị mất.
- Cài lại riêng metapackage không tự buộc cài lại toàn bộ tệp trong mọi gói dependency đã được đánh dấu cài.

Nếu nghi mất một tệp, tìm gói sở hữu tệp đó rồi mới cân nhắc khôi phục. Không cài lại một tên chung và báo “đã sửa firmware” khi chưa đọc kết quả.

### Tra quyền sở hữu tệp đã biết

Với tên giả định, có thể dùng mẫu truy vấn gói:

```bash
dpkg-query -S '*/firmware/labwifi/chip-a-2.bin*'
```

Đây là mẫu tìm trong cơ sở dữ liệu, không phải quét nội dung đĩa. Phải kiểm tra đường trả về có đúng tên ảnh, dạng nén hoặc liên kết cần thiết; ký tự `*` có thể làm khớp nhiều đường.

Nếu đã biết đường thực tế, tra chính đường đó. Trên bố cục có liên kết `/lib` với `/usr/lib`, đường được ghi trong gói có thể khác cách bạn gõ; xem danh sách tệp của gói để đối chiếu.

Không có kết quả từ `dpkg-query -S` nghĩa là cơ sở dữ liệu đang tra chưa xác định gói sở hữu theo mẫu ấy. Nó không chứng minh tệp không tồn tại ngoài quản lý gói hoặc không có gói trong kho có thể cung cấp.

### Tìm trong kho khi gói chưa cài

Khi `apt-file` và dữ liệu Contents đã được chuẩn bị trên máy, có thể tìm:

```bash
apt-file search 'labwifi/chip-a-2.bin'
```

Thay tên bằng yêu cầu thật. Đọc cả tên gói lẫn đường, so sánh suite/bản phát hành và kiến trúc phù hợp. `apt-file` tìm trong chỉ mục nội dung gói, kể cả gói chưa cài; nó không thay kiểm tra tệp trên máy. [apt-file(1)](https://manpages.debian.org/bookworm/apt-file/apt-file.1.en.html).

Nếu chưa có công cụ hoặc chỉ mục, có thể dùng danh sách nội dung gói trên trang kho chính thức cho đúng bản Ubuntu. Cài `apt-file` hoặc cập nhật chỉ mục là thao tác chuẩn bị riêng, không phải bước bắt buộc của bài chỉ đọc.

Một kết quả tìm từ bản Ubuntu khác chưa đủ để cài gói đó lên máy hiện tại. Không trộn kho phát hành khác chỉ để lấy một tệp mới hơn; cần đánh giá đường hỗ trợ tương thích cho kernel và firmware trên bản đang dùng.

### Xem ứng viên và nguồn trước khi cài

Với gói đã xác định, xem:

```bash
apt-cache policy linux-firmware
apt-cache depends linux-firmware
```

Hai lệnh trên minh họa cách xem một tên phổ biến. Trong ca thật, tiếp tục tra chính gói chi tiết cung cấp tệp.

Cần biết phiên bản đang cài, ứng viên, nguồn và trạng thái chỉ mục. Dữ liệu cache cũ có thể không phản ánh cập nhật mới; đồng bộ chỉ mục là một thao tác có ghi riêng, phải phân biệt với việc xem.

Không khẳng định “phiên bản cao nhất” luôn tốt nhất cho mọi kernel hoặc bo mạch. Ưu tiên phiên bản được hỗ trợ trong kênh phù hợp của Ubuntu hoặc hướng dẫn thiết bị đã được xác minh.

## 10. Chọn hướng khắc phục theo bằng chứng

| Bằng chứng chính | Hướng phù hợp để đánh giá |
|---|---|
| Thiếu công cụ liệt kê | Bổ sung công cụ nếu được phép; chưa sửa driver |
| Thiết bị không xuất hiện ở bus đúng phạm vi | Kết nối, nguồn, nền tảng, controller, cấp thiết bị cho guest |
| Driver chưa hỗ trợ ID/revision | Kernel hoặc driver được hỗ trợ cho thiết bị |
| Module cần thiết không có cho kernel đang chạy | Bộ gói module của đúng kernel/flavor |
| Module không nạp vì chữ ký/ABI | Quy trình ký hoặc build/đóng gói đúng kernel |
| Log kết thúc vì không có ảnh firmware cần thiết | Gói cung cấp đúng ảnh, đường và thời điểm |
| Tệp có nhưng định dạng/phiên bản bị từ chối | Tính tương thích driver–firmware–biến thể phần cứng |
| Firmware nạp thành công, interface đã tạo | Cấu hình phân hệ, quyền và công việc thực tế |
| Chỉ lỗi ở giai đoạn khởi động sớm | Nội dung/môi trường initramfs và trình tự khởi tạo |
| Chỉ lỗi sau resume | Dòng thời gian nguồn, reset/resume và yêu cầu nạp lại |

Bảng định hướng bước tiếp, không quy định một lệnh sửa chung. Trong mỗi nhánh, thu đủ bằng chứng để biết thay đổi nào có thể giúp giải quyết triệu chứng.

### Khôi phục hoặc cập nhật gói firmware đã xác định

Nếu đã xác minh đúng gói và cần thay đổi, trước hết xem một kế hoạch APT mô phỏng. Ví dụ chỉ trong tình huống `linux-firmware` chính là gói cần xử lý:

```bash
apt-get -s install --reinstall linux-firmware
```

`-s` mô phỏng giao dịch gói, không thử khởi tạo thiết bị. Xem danh sách gói sẽ cài/cập nhật/gỡ, nguồn và dependency; nếu chạy với quyền hạn chế, lưu ý mô phỏng có thể thiếu một số cấu hình mà tài khoản không được đọc. [Chế độ mô phỏng apt-get](https://manpages.debian.org/bookworm/apt/apt-get.8.en.html).

Sau khi đã đánh giá phạm vi và có kế hoạch, lệnh thay đổi ví dụ là:

```bash
sudo apt install --reinstall linux-firmware
```

Chỉ dùng tên này nếu nó thực sự chứa hoặc dẫn tới phần cần sửa theo dữ kiện máy. Nếu tệp thuộc một gói chi tiết, cài/khôi phục đúng gói đó theo kế hoạch; cài lại metapackage chung có thể không phục hồi tệp bị mất trong dependency.

Cài lại một gói cũng có thể chọn phiên bản ứng viên khác phiên bản hiện có. Không coi đó mặc định là khôi phục từng byte của trạng thái cũ. Ghi phiên bản trước và sau cùng kết quả giao dịch.

### Nếu đang mất kết nối mạng

Một lỗi Wi-Fi có thể làm máy không tải được chính gói cần sửa. Khi đó cần một kênh truy cập khác được phép hoặc bộ gói lấy từ nguồn tin cậy, đúng bản phát hành/kiến trúc, kèm dependency cần thiết.

Không tải một file `.bin` ngẫu nhiên qua điện thoại rồi chép vào hệ thống vì “máy kia cũng Wi-Fi hãng đó”. Mục tiêu là khôi phục một nguồn gói có thể xác minh và quản lý, không chỉ làm tên đường dẫn tồn tại.

Trên máy chủ từ xa, không tháo driver của đường mạng quản trị để thử nạp lại nếu không có kênh phục hồi phù hợp. Kế hoạch phải tính cả việc mất truy cập trong lúc driver hoặc thiết bị được khởi tạo lại.

### Kernel mới, HWE hoặc driver bổ sung

Thiết bị mới có thể cần một dòng kernel hoặc driver mới hơn bản đang chạy. Một lỗi thiếu hỗ trợ ID không được giải quyết chỉ bằng thêm firmware. Tuy nhiên, việc chọn kernel/HWE/OEM phải theo bản Ubuntu và nền tảng được hỗ trợ, không phải cứ lấy kernel mới nhất từ một nguồn bất kỳ.

Nếu lỗi xuất hiện sau nâng kernel, so sánh kernel đã biết hoạt động là một thử nghiệm có ích trong đợt bảo trì có kiểm soát. Ghi rõ kernel, firmware và điều kiện của cả hai lần; kết quả khác nhau hỗ trợ giả thuyết tương thích hoặc hồi quy nhưng chưa chỉ ra duy nhất dòng mã gây lỗi.

Không gỡ kernel đang chạy hoặc xóa lựa chọn khởi động còn hoạt động để “dọn sạch”. Giữ đường quay lại đã được kiểm chứng trong khi điều tra.

Đối với các thiết bị có driver bên thứ ba, dùng quy trình Ubuntu dành cho loại thiết bị và chính sách máy. Công cụ Additional Drivers hoặc `ubuntu-drivers` phục vụ các trường hợp được hỗ trợ; đầu ra trống của chúng không chứng minh toàn bộ phần cứng thiếu driver. Ví dụ, tài liệu Ubuntu hướng dẫn `ubuntu-drivers` trong quy trình NVIDIA, không phải một bộ sửa mọi thiết bị USB/PCI. [Cài driver NVIDIA trên Ubuntu](https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/).

## 11. Secure Boot: đừng nhầm từ chối module với thiếu firmware

Một module bên thứ ba có thể đã được cài trên đĩa nhưng kernel không chấp nhận nạp do chính sách chữ ký. Nếu driver chưa chạy được, cài thêm ảnh firmware chưa xử lý được điểm chặn đó.

Khi có bằng chứng liên quan và công cụ đã có, xem trạng thái:

```bash
mokutil --sb-state
```

Nếu module được quản lý bằng DKMS, có thể quan sát:

```bash
dkms status
```

Không có `mokutil` hoặc `dkms` không tự chứng minh hệ thống hỏng. Cũng không phải mọi driver bên thứ ba đều được đóng gói qua cùng một cơ chế.

Các dữ kiện cần nối:

- Trạng thái Secure Boot của môi trường đang xét.
- Lỗi kernel thực tế khi cố nạp module.
- Kernel và module có khớp ABI không.
- Module đã được build/cài/ký cho đúng kernel chưa.
- Khóa ký có thuộc tập được kernel tin cậy không.

Có chữ ký hoặc có chuỗi signer trong metadata chưa đủ chứng minh kernel đang tin khóa đó. Có trạng thái DKMS “đã cài” cũng chưa chứng minh module đã nạp hoặc gắn đúng thiết bị.

Ubuntu mô tả quy trình ký module bên thứ ba và đăng ký Machine Owner Key trong tài liệu Secure Boot. Khi áp dụng, hoàn tất đúng quy trình tin cậy của máy thay vì mặc định tắt Secure Boot. [UEFI Secure Boot trên Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### Phải đọc kết quả cuối của lỗi chữ ký

Một thông báo về xác minh chữ ký không luôn có nghĩa module đã bị từ chối: cách xử lý còn phụ thuộc chính sách cưỡng chế của kernel. Cần xem lỗi nạp thực tế và binding sau đó. Kernel phân biệt chế độ cho phép với đánh dấu taint và chế độ chỉ chấp nhận module có chữ ký tin cậy. [Cơ chế chữ ký module Linux](https://docs.kernel.org/admin-guide/module-signing.html).

Do đó, không chỉ tìm chữ `verification` rồi kết luận nguyên nhân. Ghi nguyên chuỗi lỗi và kiểm tra bước tiếp theo có xảy ra không, giống cách đọc các lần yêu cầu firmware.

Không dùng tùy chọn cưỡng ép bỏ kiểm tra ABI hoặc tự chấp nhận một khóa không rõ nguồn để vượt chặn. Hướng sửa phải giữ được tính tương thích và nguồn tin cậy của driver theo chính sách máy.

## 12. Initramfs và thời điểm firmware sẵn sàng

Initramfs là môi trường khởi động sớm. Nếu driver cần firmware trong giai đoạn này, việc tệp tồn tại trên root filesystem thật sau khi boot chưa đủ để xác nhận lần khởi tạo đầu có thể đọc nó.

Một tình huống cần xem xét:

```text
Boot sớm: driver được khởi tạo, không lấy được ảnh cần thiết.
Sau đó: root filesystem thật được dùng, tệp firmware hiện có.
Khởi tạo lại trong môi trường sau boot có kết quả khác.
```

Dữ kiện này gợi ý kiểm tra thời điểm và nội dung ảnh khởi động; nó không tự chứng minh chỉ cần dựng lại initramfs là xong. Có thể còn lỗi phiên bản, đường ưu tiên hoặc nguồn khác.

Ubuntu có thể dùng Dracut hoặc initramfs-tools tùy phiên bản và cách cài/nâng cấp. Các bản mới đã chuyển cơ chế mặc định, trong khi initramfs-tools vẫn được hỗ trợ. Không áp một lệnh của công cụ này lên mọi máy Ubuntu. [Ghi chú Ubuntu về Dracut](https://github.com/ubuntu/ubuntu-release-notes/blob/main/docs/26.04/summary-for-lts-users.md).

Quy trình đúng là xác định công cụ đang quản lý ảnh, kernel mục tiêu và đường ảnh thực tế, rồi dùng công cụ liệt kê nội dung tương ứng để đối chiếu. Ví dụ, khi công cụ phù hợp có sẵn, `lsinitrd` hoặc `lsinitramfs` được dùng để xem nội dung ảnh theo hệ thống đó; tra trợ giúp tại máy trước khi gọi.

Chỉ dựng lại khi đã có lý do và đúng quy trình. Đây là thay đổi ảnh khởi động, cần kiểm tra kết quả, dung lượng và đường phục hồi; không phải bước xem thông tin. Bài thực hành này không thực hiện dựng lại ảnh hoặc reboot.

## 13. Khi thiết bị chưa được liệt kê hoặc đã khởi tạo nhưng vẫn không dùng được

### Không có ở bus mong đợi

Trước hết xác nhận đúng máy và góc nhìn. Thiết bị gắn ở host chưa được cấp cho guest sẽ không bắt buộc xuất hiện trong máy ảo. Một container chỉ có tầm nhìn hoặc node được nền tảng cung cấp.

Với USB, xem thiết bị mục tiêu, hub và controller theo cây. Nếu thiết bị cấp nguồn nhưng không truyền dữ liệu, chỉ nhìn đèn chưa đủ chứng minh kết nối dữ liệu đã hoạt động. Cổng, cáp, hub, nguồn và trạng thái thiết bị đều là các giả thuyết cần kiểm tra theo điều kiện thực tế.

Với PCI hoặc thiết bị tích hợp, xem trạng thái nền tảng theo tài liệu máy: chức năng có bị vô hiệu hóa không, có được dành cho môi trường khác không, thay đổi nào vừa diễn ra. Không đổi nhiều mục UEFI để tìm may rủi; ghi giá trị trước và lý do nếu một thay đổi thực sự cần được thử.

Một phép thử thay thế có thể có giá trị nếu thực hiện có kiểm soát: cùng thiết bị với đường kết nối đã biết hoạt động, hoặc một thiết bị thử đã biết hoạt động trên cùng đường. Mỗi lần chỉ thay một yếu tố và ghi kết quả. Không tháo storage hoặc hub đang mang dịch vụ chỉ để tạo ảnh trước/sau cho bài học.

Nếu ngoại vi không xuất hiện, cần kiểm tra cả mắt xích controller. Tuy nhiên không suy “controller cũng không thấy nên chắc thiếu firmware của ngoại vi”. Mỗi mắt xích phải có giả thuyết và bằng chứng riêng.

### Đã có interface mạng nhưng không kết nối

Nếu driver đã nạp firmware và tạo interface, chuyển sang trạng thái radio, liên kết và cấu hình mạng. Với thiết bị không dây, một lệnh quan sát thường dùng khi có sẵn là:

```bash
rfkill
```

`rfkill` có thể cho biết trạng thái chặn phần mềm/phần cứng. Mở chặn phần mềm không tự giải quyết hard block. Đây là nhánh khác với việc không tìm thấy tệp firmware. [rfkill(8)](https://manpages.debian.org/bookworm/rfkill/rfkill.8.en.html).

Có thể xem interface hiện tại:

```bash
ip link show
```

Không dùng việc “đã có tên interface” để kết luận DHCP, định tuyến, DNS hoặc xác thực đã đúng. Ở chiều ngược lại, lỗi mật khẩu Wi-Fi hoặc DNS không phải bằng chứng cần đổi firmware.

Khi cần kiểm tra Netplan hoặc công cụ quản lý mạng của máy, tiếp tục theo phân hệ đó. Không chạy áp dụng lại cấu hình mạng chỉ vì đang chẩn đoán phần cứng.

### Đã có block node nhưng ứng dụng không thấy dữ liệu

Một block node có thể chưa có điểm gắn, có lớp mã hóa/LVM phía trên, hoặc đang được một môi trường khác sử dụng. `MOUNTPOINTS` trống không chứng minh ổ rỗng và không cho phép định dạng.

Nếu có lỗi I/O, thu log, định danh và tình trạng phù hợp trước khi thử thao tác ghi. Việc firmware nạp thành công không bảo đảm thiết bị lưu trữ khỏe, nhưng cũng không cho phép quy mọi lỗi đọc dữ liệu thành thiếu firmware.

### Thiết bị có ở host nhưng thiếu trong ứng dụng

Kiểm tra đường thiết bị, quyền và chính sách môi trường chạy ứng dụng. Một ứng dụng bị giới hạn truy cập trong container hoặc cơ chế đóng gói có thể không thấy tài nguyên dù host đã khởi tạo đầy đủ.

Không cài driver bên trong một container để sửa driver của host nếu kiến trúc không sử dụng cơ chế đó. Xác định thành phần nào quản lý kernel và thiết bị trước khi chọn nơi thay đổi.

## 14. Đừng biến thiếu tệp firmware thành một lần flash thiết bị

Công cụ `fwupd` và LVFS phục vụ cập nhật firmware thiết bị được hỗ trợ qua các giao thức tương ứng. Đây là một loại công việc khác với cài tệp mà driver kernel yêu cầu từ hệ thống tệp. [LVFS và fwupd](https://fwupd.org/).

Nếu log nói thiếu `labwifi/chip-a-2.bin`, chưa có cơ sở chạy cập nhật mọi firmware nền tảng. Ngược lại, nếu nhà sản xuất hoặc thông tin sửa lỗi xác nhận lỗi nằm ở firmware lưu trong thiết bị, một lần cài lại gói blob có thể không giải quyết được.

Chỉ chọn flash/cập nhật nền tảng khi có căn cứ riêng: đúng model, bản cập nhật phù hợp, nguồn tin cậy, yêu cầu nguồn điện và kế hoạch theo hướng dẫn của thiết bị. Một số thay đổi có thể không hỗ trợ hạ cấp; không coi chúng là phép thử tương đương thay một tệp có bản sao.

Trong bài này, việc phân loại đúng đã là mục tiêu hoàn thành. Không cần mở công cụ cập nhật hoặc chấp nhận một bản cập nhật chỉ để điều tra một cảnh báo nạp tệp.

## 15. Kiểm tra sau sửa: từ gói đến công việc

Đặt tiêu chí trước khi thay đổi. Ví dụ:

```text
Gói đúng được cài/cập nhật thành công.
Ảnh cần thiết có tại nguồn đúng cho giai đoạn khởi tạo.
Driver hoàn tất khởi tạo và tạo đối tượng phân hệ.
Chức năng mục tiêu được thử trong phạm vi được phép.
Các vòng đời liên quan đã kiểm tra hoặc còn được ghi là chưa kiểm tra.
```

### Xác nhận giao dịch gói

Đọc kết quả APT/dpkg, phiên bản và các trigger liên quan. Không bỏ qua một giao dịch kết thúc lỗi rồi ghi “firmware đã được cài”.

Nếu có thay đổi kernel/module hoặc ảnh khởi động đi kèm, ghi chúng vào hồ sơ. Một lần cài gói firmware có thể kích hoạt các bước quản lý hệ thống; cần biết thao tác thực tế đã kết thúc đến đâu.

Dùng cơ sở dữ liệu gói để xác nhận trạng thái, rồi kiểm tra đúng đường liên quan. Việc giao dịch thành công là bằng chứng về cài đặt, chưa thay thế bằng chứng driver đã dùng phiên bản mới.

### Xác định cách thiết bị sẽ khởi tạo lại

Cài tệp firmware không bảo đảm thiết bị đang chạy tự nạp ảnh đó ngay. Driver hoặc thiết bị có thể chỉ yêu cầu firmware tại những mốc nhất định.

Chọn cơ chế được driver/nền tảng hỗ trợ: một chu kỳ kết nối của thiết bị thử, một lần khởi động trong bảo trì hoặc quy trình riêng. Không mặc định `modprobe -r` rồi nạp lại là an toàn với mọi thiết bị; module có thể phục vụ nhiều đối tượng và một số thành phần không cho tháo khi đang dùng.

Trên máy đang dùng chính thiết bị đó cho mạng quản trị, màn hình hoặc root storage, lập phương án truy cập/phục hồi trước sự kiện khởi tạo lại. Bài chỉ đọc không thực hiện các sự kiện này.

### Đọc log mới theo mốc đã chọn

Nhật ký cũ vẫn còn dòng lỗi sau khi đã sửa; chúng không tự biến mất. Đối chiếu log của lần khởi tạo mới hoặc lần boot mới và giữ thời gian rõ ràng.

Không dùng tiêu chí “grep không còn thấy chữ failed trong toàn bộ log” vì có thể còn lỗi lịch sử hoặc lỗi dự phòng không làm thất bại thiết bị. Cũng không dùng tiêu chí “không thấy log firmware nên chắc đã nạp”: driver có thể không in một dòng thành công theo cách bạn kỳ vọng.

Bằng chứng cần nối là kết quả khởi tạo, đối tượng được tạo và chức năng thực tế. Nếu driver in phiên bản firmware đang dùng, ghi lại; nếu không có cách xác nhận trực tiếp, nêu giới hạn đó thay vì đoán từ phiên bản gói trên đĩa.

### Kiểm tra chức năng theo mục tiêu

| Loại thiết bị | Ví dụ tiêu chí phù hợp, trong phạm vi được phép |
|---|---|
| Wi-Fi | Có interface, trạng thái radio phù hợp, kết nối được mạng thử và truyền dữ liệu theo bài thử |
| Ethernet | Có interface, liên kết và cấu hình mạng đúng, không chỉ ping một địa chỉ bất kỳ |
| USB storage | Nhận diện đúng node/lớp, truy cập đọc một tập dữ liệu thử được phép |
| Âm thanh | Thiết bị phân hệ đúng, chọn đúng đường âm thanh và phát/thu mẫu phù hợp |
| Đồ họa | Driver và môi trường đồ họa dùng được, chức năng cần thiết được xác nhận |
| Camera | Có đối tượng video phù hợp, ứng dụng được phép mở và nhận hình thử |

Không cần chạy stress test toàn máy để xác nhận một sửa lỗi nhận diện. Chọn phép thử có giới hạn đủ kiểm chứng mục tiêu và không tác động dữ liệu sản xuất.

### Kiểm tra các vòng đời có liên quan

Một thiết bị hoạt động sau boot chưa chứng minh hoạt động sau suspend/resume. Một lần reboot cũng chưa đại diện mọi tình huống nguồn lạnh hoặc tháo/cắm. Tùy triệu chứng ban đầu, chọn đúng vòng đời cần tái hiện.

Một số thiết bị có cơ chế giữ/cache firmware liên quan khởi động hoặc resume, nên phải đối chiếu hành vi của driver. [Lưu ý firmware cache và resume trong API kernel](https://docs.kernel.org/driver-api/firmware/request_firmware.html#special-optimizations-on-reboot).

Không yêu cầu mọi máy phải thử hết mọi vòng đời trong một lần sửa. Ghi rõ những gì đã thử và phần còn chưa kiểm tra. Nếu lỗi ban đầu chỉ xuất hiện sau resume, kiểm tra riêng một lần boot thành công chưa đủ đóng ca.

## 16. Hoàn tác và giới hạn của việc trả lại phiên bản

Trước thay đổi, ghi:

- Kernel đang chạy và các lựa chọn đã biết hoạt động.
- Gói driver/module/firmware liên quan cùng phiên bản.
- Nội dung cục bộ hoặc tệp override đã có.
- Cơ chế initramfs và ảnh khởi động liên quan nếu thay đổi chạm tới đó.
- Cách truy cập máy nếu thiết bị quản trị không hoạt động.
- Tiêu chí dừng và cách khôi phục chức năng trước đó.

Hạ gói về phiên bản cũ chỉ thay nội dung trên đĩa theo giao dịch tương ứng. Nó không buộc firmware đang chạy trong thiết bị đổi ngay hoặc khôi phục tự động mọi trạng thái do driver đã tạo. Có thể cần đúng sự kiện khởi tạo lại theo quy trình đã chuẩn bị.

Nếu đã sửa kho hoặc cấu hình ưu tiên, trả lại nguồn chính sách tương ứng; không chỉ đổi một tệp rồi để công cụ quản lý tiếp tục ghi đè. Nếu có thay đổi initramfs, trạng thái ảnh và kernel mục tiêu cũng cần được xử lý đúng.

Đừng dùng lệnh “purge mọi gói driver” như một cách quay về mặc định chung. Các gói có thể dùng cho nhiều thiết bị, có dependency hoặc giữ đường khởi động/mạng cần thiết. Phương án hoàn tác phải gắn với chính thay đổi đã làm.

Nếu một bản cập nhật thiết bị đã được flash, khả năng quay lại phụ thuộc hướng dẫn thiết bị; không giả định cài gói cũ sẽ hoàn tác firmware đã lưu trong flash.

## 17. Quy trình rút gọn dùng trong một ca thật

| Bước | Câu hỏi cần trả lời | Sản phẩm của bước |
|---|---|---|
| 1 | Thiết bị, máy và triệu chứng cụ thể là gì? | Mô tả kiểm chứng được |
| 2 | Thiết bị có ở bus/phạm vi mong đợi không? | Định danh và ảnh chụp lớp nhận diện |
| 3 | Driver đã được chọn và probe đến đâu? | Binding, kernel/module và log |
| 4 | Có yêu cầu firmware thất bại cuối cùng không? | Tên chính xác, lỗi và các lần thử tiếp |
| 5 | Ảnh cần thiết ở đâu, gói nào cung cấp? | Nguồn, phiên bản và thời điểm sẵn sàng |
| 6 | Có nhánh chữ ký, ABI, initramfs hay cấu hình khác không? | Giả thuyết được ưu tiên và giả thuyết chưa đủ dữ kiện |
| 7 | Thay đổi nhỏ nào xử lý đúng nhánh? | Kế hoạch cụ thể và hoàn tác |
| 8 | Sau khởi tạo lại, chức năng và vòng đời nào đã được xác nhận? | Bằng chứng sau sửa cùng giới hạn |

Nếu thiếu dữ kiện ở một bước, có thể tiếp tục thu thập độc lập nhưng không điền bằng phỏng đoán. Ví dụ chưa biết gói cung cấp thì có thể giữ tên ảnh và tìm trong kho; không tự chọn gói chỉ vì tên có cùng hãng.

Một báo cáo “chưa đủ dữ kiện để thay đổi” vẫn hữu ích nếu nêu chính xác dữ liệu còn thiếu. Nó giúp người tiếp nhận thu đúng bằng chứng thay vì lặp lại một loạt lệnh không có mục tiêu.

## 18. Thực hành chỉ đọc: dựng hồ sơ chẩn đoán

Bạn có thể dùng một thiết bị hiện có trên máy được phép quan sát. Không cần cố tạo lỗi bằng cách xóa firmware, blacklist driver hoặc tháo thiết bị đang dùng. Nếu máy đang hoạt động bình thường, mục tiêu là chứng minh các tầng quan sát được và lập hồ sơ nền.

### Bước 1: mô tả và nhận diện

Ghi triệu chứng thực tế hoặc ghi rõ “thiết bị đang hoạt động, khảo sát nền”. Thu phiên bản Ubuntu, kernel và bối cảnh host/guest/container.

Chọn công cụ bus phù hợp. Ghi ID số và địa chỉ/đường hiện tại. Không bắt buộc tìm thấy thiết bị trong cả `lspci` và `lsusb`; giải thích vì sao công cụ đã chọn phù hợp với kết nối.

### Bước 2: xác định driver và đối tượng phân hệ

Đọc driver/binding nếu được cung cấp, cùng đối tượng mà chức năng cần tạo. Với mạng, có thể quan sát interface; với storage, xem cây block; với âm thanh hoặc camera, dùng công cụ phân hệ có sẵn theo mục đích.

Nếu chưa biết driver, giữ đó là câu hỏi chưa giải quyết. Không dùng `modinfo` cho một tên đoán rồi kết luận cả loại thiết bị chưa được hỗ trợ.

### Bước 3: đọc log đúng phạm vi

Xem log kernel của lần boot hiện tại, tìm thông tin của đúng thiết bị và driver. Nếu có dòng firmware, ghi nguyên tên ảnh, mã lỗi và những dòng tiếp theo giải thích kết quả.

Nếu không có dòng yêu cầu firmware liên quan, ghi “chưa quan sát được yêu cầu trong log có sẵn”. Không suy ra thiết bị chắc chắn không dùng firmware hoặc firmware chắc chắn lỗi.

Không xóa log hoặc chạy lại các sự kiện để tạo một đầu ra “sạch”. Bài này giữ nguyên trạng thái hệ thống.

### Bước 4: tra metadata và gói nếu có tên thực

Nếu đã xác định module, xem metadata phù hợp bằng `modinfo`. Nếu log có tên firmware thật, đối chiếu đường và gói; nếu không có, không tra tệp giả định của bài như thể đó là yêu cầu của máy.

Ghi bốn lớp riêng:

```text
Đã quan sát trong log:
Metadata module cho biết:
Tệp hiện tại cho biết:
Cơ sở dữ liệu gói cho biết:
```

Sự khác biệt giữa các lớp là điều cần giải thích, không phải lỗi phải sửa ngay.

### Bước 5: đề xuất bước tiếp, không thực hiện ghi

Điền một bản ghi:

```text
Máy/môi trường, phiên bản Ubuntu:
Kernel đang chạy:
Thiết bị, kết nối và ID:
Triệu chứng, thời điểm bắt đầu:
Mốc liệt kê trên bus:
Driver và kết quả probe:
Firmware được yêu cầu, nếu có:
Kết quả cuối của chuỗi nạp:
Nguồn/tệp/gói đã đối chiếu:
Giả thuyết được bằng chứng hỗ trợ:
Những điều chưa biết:
Bước kiểm tra tiếp theo:
Thay đổi có thể cần, nếu đủ cơ sở:
Cách xác nhận sau sửa và hoàn tác:
```

Nếu không có lỗi, kết luận có thể là “các tầng đã khảo sát đang phù hợp; không đề xuất thay đổi”. Hoàn thành bài không buộc phải tìm một lý do cài lại firmware.

### Tiêu chí hoàn thành

| Thành phần | Yêu cầu |
|---|---|
| Phạm vi | Xác định đúng môi trường và thời điểm |
| Nhận diện | Có ID/đường đủ để gắn log với thiết bị |
| Tầng hỏng | Nêu tầng chưa có bằng chứng, hoặc các tầng đang hoạt động |
| Log | Đọc cả chuỗi, không chỉ một dòng có chữ firmware |
| Nguồn | Phân biệt tên ảnh, tệp hiện tại, gói và dữ liệu module |
| Hành động | Chọn bước tiếp theo có lý do, giữ phạm vi chỉ đọc |
| Giới hạn | Nêu quyền, log hoặc thông tin còn thiếu |

## 19. Tình huống tự đối chiếu: cảnh báo dự phòng hay thiếu ảnh bắt buộc?

Các ca sau độc lập. Không cộng dồn sự kiện giữa các ca. Mọi tên driver, firmware và gói mang nhãn `lab` là dữ liệu giả định để học, không phải gói cần cài trên Ubuntu.

### Ca A: một lần tìm thất bại nhưng khởi tạo tiếp tục

Máy Ubuntu vật lý có adapter PCI tại `0000:03:00.0`. Driver giả định `labwifi` được biết là hỗ trợ ID thiết bị. Trong cùng lần boot, log theo đúng thiết bị cho biết:

```text
[ 4.100] labwifi 0000:03:00.0: Direct firmware load for labwifi/chip-a-3.bin failed with error -2
[ 4.104] labwifi 0000:03:00.0: loaded firmware labwifi/chip-a-2.bin, version 2.7
[ 4.220] labwifi 0000:03:00.0: interface wlp3s0 registered
```

Tài liệu giả định đi kèm driver xác nhận ảnh phiên bản 2 là phương án được hỗ trợ cho thiết bị này. `ip link show` có `wlp3s0`. Chưa có dữ liệu về kết nối mạng hoặc trạng thái radio.

Câu hỏi:

1. Có đủ bằng chứng kết luận adapter không hoạt động vì thiếu `chip-a-3.bin` không?
2. Những tầng nào đã có bằng chứng thành công?
3. Nếu người dùng vẫn không kết nối mạng, bước điều tra tiếp thuộc nhóm nào?
4. Có nên đổi tên ảnh `chip-a-2.bin` thành `chip-a-3.bin` để hết cảnh báo không?

### Ca B: dừng vì không có ảnh được hỗ trợ

Một máy khác có adapter cùng loại ở `0000:03:00.0`. Trong ca này, log đầy đủ của lần probe được cung cấp là:

```text
[ 4.100] labwifi 0000:03:00.0: Direct firmware load for labwifi/chip-a-2.bin failed with error -2
[ 4.105] labwifi 0000:03:00.0: no supported firmware image found
[ 4.110] labwifi 0000:03:00.0: probe aborted
```

Tài liệu driver giả định xác nhận `chip-a-2.bin` là ảnh cần thiết cho revision này. Kiểm tra các đường tìm liên quan trong môi trường root đã hoàn tất; không có bản thường, bản nén hỗ trợ hoặc symlink hợp lệ cho ảnh. Ca này không dùng driver ở initramfs.

Chỉ mục kho đúng bản Ubuntu được cung cấp trong đề xác định gói giả định `lab-firmware-wifi` chứa đúng tệp. Gói đó chưa được cài. `linux-firmware` ở máy này là metapackage và thông tin dependency đã được thu riêng; đề không cho phép suy rằng cài lại metapackage sẽ tự khôi phục tệp của một gói con.

Câu hỏi:

1. Những dữ kiện nào hỗ trợ nhánh thiếu ảnh firmware cần thiết?
2. Vì sao chỉ nhìn `modinfo -F firmware` chưa đủ thay các dữ kiện đó?
3. Nên đánh giá giao dịch cho gói nào?
4. Sau cài gói, điều gì còn phải xác nhận trước khi báo đã sửa xong?

### Ca C: module bị chặn trước khi yêu cầu firmware

Ở một máy thứ ba, adapter được liệt kê trên PCI. Driver bên thứ ba cần thiết đã được xác định qua tài liệu thiết bị. Log và kết quả thao tác trước đó, do nhóm vận hành cung cấp, xác nhận kernel từ chối nạp module vì khóa ký không thuộc tập tin cậy trong chính sách cưỡng chế đang áp dụng. Không có lần probe thành công của driver đó và không có bằng chứng yêu cầu firmware của thiết bị.

Câu hỏi:

1. Vì sao cài thêm firmware chưa phải hướng sửa điểm chặn hiện tại?
2. Cần xử lý những dữ kiện nào về kernel, module và chữ ký?
3. Có bắt buộc tắt Secure Boot không?

### Tự đối chiếu

Với A, chuỗi đã cho có phương án được hỗ trợ nạp thành công và interface được tạo. Chưa có cơ sở coi thiếu phiên bản 3 là nguyên nhân khiến chức năng không dùng được. Các tầng có bằng chứng là liệt kê thiết bị theo dữ kiện, driver khởi tạo với firmware phù hợp và tạo interface. Bước tiếp là trạng thái radio/liên kết/cấu hình mạng và phép thử chức năng. Đổi tên ảnh là không phù hợp vì không tạo ra nội dung tương thích mới.

Với B, kết quả cuối là không có ảnh được hỗ trợ và probe dừng; tên cần thiết được xác nhận theo revision, các đường/biến thể liên quan đã được kiểm tra, và nguồn gói đúng bản đã được xác định. Metadata một module có thể bao phủ nhiều thiết bị hoặc không liệt kê hết tên động nên không thay bằng chứng runtime và tài liệu revision. Cần đánh giá giao dịch của `lab-firmware-wifi` theo dữ kiện đề, không đoán từ tên gói chung. Sau cài vẫn phải kiểm tra giao dịch, tệp, lần khởi tạo mới, đối tượng phân hệ và chức năng.

Với C, driver chưa được phép chạy nên chưa đến bước chứng minh thiếu ảnh cần thiết. Hướng xử lý là đúng phiên bản/build của module cho kernel hiện tại và quy trình ký, tin cậy khóa phù hợp chính sách. Không có yêu cầu tất yếu phải tắt Secure Boot; cần hoàn tất đường hỗ trợ driver của hệ thống.

## 20. Tự kiểm tra trước khi kết luận

| Nhận định vội | Câu hỏi cần thay thế |
|---|---|
| “Không có Wi-Fi là thiếu firmware” | Adapter đã xuất hiện, driver đã probe tới đâu? |
| “Có một dòng failed nên phải cài ảnh mới nhất” | Sau dòng đó driver thử gì và kết thúc thế nào? |
| “Gói linux-firmware đã cài nên mọi ảnh đều có” | Tệp nào, gói nào sở hữu trên bản Ubuntu này? |
| “Có tệp trên đĩa nên lúc boot chắc đã đọc được” | Đường và môi trường tại thời điểm yêu cầu là gì? |
| “Module có trong lsmod nên thiết bị chạy” | Module có gắn và khởi tạo đúng thiết bị không? |
| “Có chữ signature nên module chắc bị chặn” | Chính sách và kết quả nạp thực tế là gì? |
| “Chép ảnh từ máy khác là xong” | Nguồn, định dạng, revision và khả năng quản lý có phù hợp không? |
| “Cài gói xong là đã dùng firmware mới” | Thiết bị đã khởi tạo lại theo cách hỗ trợ và có bằng chứng nào? |
| “Hoạt động sau boot là hết lỗi resume” | Đã tái hiện đúng vòng đời gây lỗi chưa? |

Một kết luận chẩn đoán tốt nêu được thiết bị nào, tầng nào thất bại, bằng chứng nào hỗ trợ nguyên nhân và bước nào sẽ kiểm chứng cách sửa. Khi ghi đủ các phần đó, việc xử lý thiếu firmware trở thành một thay đổi có thể giải thích và đối chiếu, thay vì một chuỗi thử lệnh khó tái hiện.
