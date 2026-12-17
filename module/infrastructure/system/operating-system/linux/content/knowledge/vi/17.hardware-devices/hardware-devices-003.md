# Phân biệt driver kernel, firmware và gói driver bổ sung

Khi Wi-Fi, âm thanh hoặc card đồ họa không hoạt động, câu “máy thiếu driver” thường gộp nhiều vấn đề khác nhau. Thiết bị có thể chưa được nhận trên bus, driver có thể chưa gắn với thiết bị, firmware có thể chưa nạp được hoặc phần mềm phía người dùng chưa cấu hình đúng.

Bài học này tách các lớp đó để bạn chọn đúng bằng chứng trên Ubuntu. Phần thực hành chỉ đọc thông tin: không cài gói, không gỡ module, không flash firmware và không sửa cấu hình phần cứng.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt mã driver chạy trong kernel với firmware hoặc dữ liệu mà driver yêu cầu.
- Hiểu “gói driver” là đơn vị phân phối, có thể chứa nhiều loại thành phần.
- Phân biệt driver in-tree, module ngoài cây và cơ chế DKMS.
- Đọc trạng thái thiết bị, driver đang dùng, metadata module và log firmware.
- Truy ngược một tệp trên đĩa tới gói quản lý khi cơ sở dữ liệu gói có thông tin.
- Giải thích vì sao thiết bị được liệt kê, module đã nạp hoặc gói đã cài chưa đủ chứng minh chức năng hoạt động.
- Xác định bước điều tra tiếp theo mà chưa thay đổi hệ thống.

Trọng tâm là driver thiết bị trong kernel Linux và cách Ubuntu phân phối các thành phần liên quan. Một số thiết bị dùng thư viện hoặc driver phía người dùng; chúng cũng được đề cập để tránh đồng nhất mọi phần mềm hỗ trợ thiết bị với module kernel.

## 2. Bốn lớp nên gọi đúng tên

~~~text
Phần cứng được hệ thống nhận diện
                │
                ▼
Driver ở phía hệ điều hành tiếp nhận thiết bị
                │ có thể yêu cầu
                ▼
Firmware hoặc dữ liệu dành cho thiết bị
                │
                ▼
Giao diện hệ điều hành và phần mềm người dùng
                │
                ▼
Chức năng mà người dùng cần
~~~

Gói phần mềm là cách đưa một hoặc nhiều thành phần trong sơ đồ lên máy. Nó không phải một lớp mã thực thi duy nhất.

| Khái niệm | Vai trò | Ví dụ dạng thành phần |
|---|---|---|
| Driver kernel | Giao tiếp, quản lý thiết bị và nối nó với các hệ con của Linux | Mã built-in hoặc module `.ko` |
| Firmware được driver nạp | Chương trình/dữ liệu mà thiết bị hoặc driver cần để khởi tạo, vận hành | Tệp nhị phân, dữ liệu hiệu chỉnh |
| Gói driver bổ sung | Đơn vị phân phối và quản lý phụ thuộc | Gói module, mã nguồn DKMS, thư viện, công cụ, firmware |
| Phần mềm người dùng | Cung cấp API, dịch vụ hoặc công cụ sử dụng thiết bị | Thư viện đồ họa, dịch vụ âm thanh, trình quản lý mạng |

Không phải mọi thiết bị đều cần tải một tệp firmware ngoài từ filesystem. Không phải mọi driver đều là module riêng. Cũng không phải mọi sự cố thiết bị đều do thiếu một gói bổ sung.

Ví dụ: hệ thống có driver mạng phù hợp nhưng cáp chưa kết nối. Cài thêm một “driver mạng” không thay thế việc kiểm tra liên kết. Ngược lại, module driver có thể đã nạp nhưng khởi tạo thiết bị thất bại vì thiếu đúng firmware.

## 3. Driver kernel: mã ở phía hệ điều hành

Driver kernel chạy trong ngữ cảnh kernel và sử dụng các giao diện của kernel để làm việc với phần cứng hoặc thiết bị ảo. Nó có thể:

- nhận diện một thiết bị phù hợp;
- cấp phát và quản lý tài nguyên;
- giao tiếp với thiết bị;
- yêu cầu firmware nếu cần;
- cung cấp thiết bị hoặc giao diện cho các lớp khác;
- xử lý sự kiện, lỗi, tiết kiệm điện và vòng đời thiết bị.

Không tìm PID của một module để `kill`. Module không phải một tiến trình người dùng và không được quản lý như một ứng dụng desktop.

### 3.1. Built-in và loadable module

| Dạng | Cách đưa vào hệ thống | Cách quan sát |
|---|---|---|
| Built-in | Được biên dịch vào ảnh kernel | Không xuất hiện như một module loadable trong `lsmod` |
| Loadable module | Tệp riêng được kernel nạp khi cần | Có thể thấy trong `lsmod` sau khi nạp |

Tệp module thường có đuôi `.ko`, hoặc được nén như `.ko.xz`, `.ko.zst`. Tên module không nhất thiết trùng tên thương mại của thiết bị hoặc tên gói APT.

Một driver có thể quản lý nhiều mẫu thiết bị. Một mẫu thiết bị cũng có thể có nhiều thành phần hoặc giao diện cần các driver khác nhau.

### 3.2. Có driver, đã nạp và đã gắn là ba việc

| Trạng thái | Câu hỏi |
|---|---|
| Driver có sẵn | Kernel/cây module có mã hỗ trợ phù hợp không? |
| Module đã nạp | Mã module loadable đã có trong kernel chưa? |
| Driver đã gắn với thiết bị | Thiết bị cụ thể đang được driver nào tiếp nhận? |
| Thiết bị hoạt động | Chức năng đích đã được kiểm thử chưa? |

Một module có trong `lsmod` có thể đang dùng cho thiết bị khác hoặc chưa tiếp nhận thiết bị nào. Không thấy tên trong `lsmod` có thể vì driver built-in hoặc module chưa nạp; chưa thể kết luận thiếu hỗ trợ.

Cũng không coi “có alias phù hợp” là bảo đảm mọi bước khởi tạo thành công. Alias giúp chọn ứng viên; còn có kiểm tra thiết bị, tài nguyên, firmware và nhiều điều kiện khác.

### 3.3. In-tree và out-of-tree

| Loại | Ý nghĩa | Điều cần quản lý |
|---|---|---|
| In-tree | Mã được xây cùng cây nguồn kernel tương ứng | Được phân phối theo kernel và cấu hình của bản dựng |
| Out-of-tree | Mã module được duy trì/xây bên ngoài cây kernel đó | Tương thích với kernel, quy trình build, chữ ký và cập nhật |

“In-tree” không tự có nghĩa luôn được bật ở mọi bản kernel. “Out-of-tree” cũng không tự có nghĩa driver độc quyền. Nguồn mã, giấy phép, nơi duy trì và cách đóng gói là những thuộc tính cần phân biệt.

Khi kernel đổi, module ngoài cây có thể phải xây lại và có thể cần thay mã để tương thích. Không sao chép một tệp `.ko` từ kernel khác rồi ép nạp chỉ vì tên driver giống nhau.

## 4. Firmware: có nhiều cách tồn tại và cập nhật

Trong ngữ cảnh driver Linux, firmware thường là mã hoặc dữ liệu mà driver yêu cầu để thiết bị hoạt động. Nó có thể được nạp vào vi điều khiển của thiết bị, phục vụ hiệu chỉnh hoặc cung cấp dữ liệu khác.

Linux có API để driver yêu cầu các tệp này; nội dung yêu cầu không chỉ giới hạn ở một “chương trình nhị phân”. Xem [giới thiệu Firmware API](https://docs.kernel.org/6.14/driver-api/firmware/introduction.html).

### 4.1. Driver và firmware làm việc ở hai phía

Ví dụ minh họa:

~~~text
Driver trong Linux
    │ yêu cầu tệp và giao tiếp với thiết bị
    ▼
Firmware được cung cấp cho thiết bị
    │ điều khiển xử lý bên trong thiết bị
    ▼
Thiết bị sẵn sàng cung cấp chức năng
~~~

Driver không biến thành firmware chỉ vì cả hai đều là tệp nhị phân. Thay tệp firmware không tự bổ sung một driver mà kernel chưa hỗ trợ.

Ngược lại, nâng kernel có thể đưa vào driver mới nhưng vẫn cần firmware phù hợp. Hai thành phần có thể có quan hệ phiên bản; “mới nhất” ở một phía không luôn là lựa chọn đúng cho phía còn lại.

### 4.2. Ba trường hợp thường cùng bị gọi là “cập nhật firmware”

| Trường hợp | Ví dụ khái niệm | Cần phân biệt |
|---|---|---|
| Tệp firmware trên filesystem được driver đọc | Blob trong cây `/lib/firmware` | Cập nhật gói chứa tệp không nhất thiết flash bộ nhớ bền vững của thiết bị |
| Firmware đã lưu trong bộ nhớ thiết bị | Chương trình nội bộ SSD hoặc thiết bị ngoại vi | Việc cập nhật có thể ghi vào bộ nhớ thiết bị |
| Firmware nền tảng UEFI/BIOS | Phần mềm khởi tạo máy và cung cấp dịch vụ nền tảng | Không phải một module Linux |

CPU microcode cũng thường được thảo luận trong nhóm firmware, nhưng có cách cung cấp và nạp riêng. Không lấy cách xử lý firmware Wi-Fi áp dụng nguyên xi cho microcode hoặc UEFI.

Một số thiết bị có nhiều cơ chế cùng tồn tại. Không suy ra từ tên gọi rằng mọi firmware đều chỉ nằm tạm trong RAM hoặc mọi lần cập nhật đều ghi flash.

### 4.3. linux-firmware khác công cụ cập nhật firmware thiết bị

Trên Ubuntu, `linux-firmware` là một tên gói thường gặp khi cung cấp nhiều tệp firmware cho driver. Danh sách tệp và cách chia gói có thể thay đổi theo bản Ubuntu; hãy tra gói thật trên máy.

`fwupd` và các giao diện như Firmware Updater phục vụ quy trình cập nhật firmware cho những thiết bị được hỗ trợ. Chúng không thay thế việc kernel cần một tệp firmware cụ thể khi khởi tạo driver.

Có thể đọc thiết bị mà fwupd nhận biết bằng `fwupdmgr get-devices` nếu công cụ đã có và bạn được phép sử dụng. Kết quả không phải danh sách đầy đủ mọi thiết bị hoặc mọi firmware blob mà kernel có thể dùng. Phân biệt các thao tác đọc và triển khai trong [tài liệu fwupdmgr](https://fwupd.github.io/libfwupdplugin/fwupdmgr.html).

Bài này không chạy cập nhật fwupd. Khi có nhu cầu flash thật, cần quy trình theo thiết bị, nguồn điện, trạng thái cập nhật và khả năng khôi phục phù hợp.

### 4.4. Firmware bắt buộc và firmware tùy chọn

Driver có thể yêu cầu nhiều phiên bản hoặc nhiều tệp theo thứ tự, trong đó một số lựa chọn chỉ là thử hoặc tùy chọn. Vì thế, một dòng báo không tìm thấy firmware chưa đủ chứng minh thiết bị hoàn toàn không hoạt động.

Cần đọc tiếp: có tải được lựa chọn khác không, có lỗi khởi tạo cuối cùng không và chức năng đích ra sao. API firmware có các kiểu yêu cầu và cách xử lý lỗi khác nhau; phần quyết định lỗi nào có thể bỏ qua thuộc về driver. Xem [request_firmware API](https://docs.kernel.org/6.13/driver-api/firmware/request_firmware.html).

Không xóa những tệp “không thấy dùng hôm nay” để làm sạch hệ thống. Chúng có thể phục vụ thiết bị khác, chế độ khác hoặc lần khởi động sau.

## 5. Gói driver bổ sung là cách phân phối

Một gói có chữ “driver” trong tên có thể là:

- gói chứa module đã biên dịch;
- gói mã nguồn và hướng dẫn DKMS;
- metapackage kéo các thành phần cần thiết;
- thư viện/công cụ phía người dùng;
- gói chứa firmware;
- tổ hợp một số loại trên.

Do đó, câu “đã cài gói driver” cần tiếp bằng câu “gói đó đưa thành phần nào lên máy và thành phần nào đang được sử dụng?”.

### 5.1. “Bổ sung” không đồng nghĩa “ngoài kernel”

Ubuntu có thể chia bộ module của một kernel thành nhiều gói. Một gói mang tên kiểu `linux-modules-extra-RELEASE` có thể chứa các module từ cây kernel nhưng không nằm trong phần gói cơ bản.

Không phải mọi flavour/phiên bản đều có đúng gói đó. Không cài nó theo phản xạ khi bất kỳ thiết bị nào lỗi; hãy tra module và gói cụ thể.

Tương tự, một driver cài qua giao diện Additional Drivers có thể gồm module cùng nhiều thư viện người dùng. “Bổ sung” là cách mô tả lựa chọn phân phối, không phải một thuộc tính kỹ thuật đủ để kết luận driver chạy ở đâu.

### 5.2. Driver mở, driver độc quyền và firmware

Các thuộc tính này cần đọc riêng:

| Thuộc tính | Câu hỏi |
|---|---|
| Nguồn mã driver | Có mã nguồn và được duy trì ở đâu? |
| Giấy phép driver | Điều kiện sử dụng/phân phối mã driver là gì? |
| Giấy phép firmware | Tệp firmware có điều kiện riêng nào? |
| Cách đóng gói | Gói đã biên dịch, DKMS hay trình cài khác? |
| Hỗ trợ | Bản Ubuntu, kernel và thiết bị nào được hỗ trợ? |

Một driver có mã nguồn mở vẫn có thể cần firmware có giấy phép riêng. Một gói do Ubuntu phân phối không tự nói mọi thành phần trong đó có cùng giấy phép.

Không cần giải quyết vấn đề bằng nhãn “mở” hoặc “đóng” trước khi biết lớp nào đang lỗi. Nhãn đó không thay thế thông tin về thiết bị, kernel, firmware và kết quả khởi tạo.

## 6. DKMS giải quyết việc xây module, không thay mọi lớp khác

DKMS là cơ chế giúp quản lý việc xây module ngoài cây cho các kernel. Nó không phải một driver riêng cho mọi thiết bị và không cung cấp firmware còn thiếu chỉ vì được cài.

Một chuỗi cần tách:

~~~text
Có gói mã nguồn driver
    → xây được module cho kernel đích
    → cài module đúng nơi
    → đáp ứng chính sách chữ ký/quyền
    → module được nạp
    → driver tiếp nhận thiết bị
    → firmware/khởi tạo hoàn tất
    → chức năng hoạt động
~~~

Có thể đọc trạng thái nếu DKMS hiện diện:

~~~bash
dkms status
~~~

Trạng thái cho một kernel khác không chứng minh có module cho kernel đang chạy. Một lỗi biên dịch không được sửa bằng cách chép firmware; một lỗi firmware không được giải thích chỉ bằng dòng DKMS “installed”.

Các phiên bản DKMS có thể phối hợp bước ký và cấu hình khóa. Khóa được dùng, đường dẫn và việc tin cậy vẫn phải theo môi trường thực tế. Nguồn tham khảo: [DKMS](https://github.com/dkms-project/dkms/blob/main/README.md).

Không suy ra mọi driver độc quyền đều dùng DKMS. Một số trường hợp có module được biên dịch sẵn và phân phối theo kernel. Cũng không suy ra mọi module DKMS đều là độc quyền.

## 7. Lập bản đồ bằng chứng trước khi thay đổi

| Câu hỏi | Nguồn bắt đầu | Giới hạn |
|---|---|---|
| Thiết bị PCI có được nhận không? | `lspci -Dnn` | Không chứng minh khởi tạo/chức năng |
| Driver PCI nào đang quản lý? | `lspci -Dnnk`, liên kết driver trong sysfs | Cần phân biệt driver đang dùng với module ứng viên |
| USB nào có mặt? | `lsusb` | Chưa biết mọi chức năng đã được driver xử lý |
| Cây USB và driver theo interface ra sao? | `lsusb -t` | Cần nối đúng thiết bị/interface |
| Module nào đang nạp? | `lsmod` | Không thấy built-in, không phải bảng gắn mọi thiết bị |
| Metadata module là gì? | `modinfo` | Đọc dữ liệu tệp/cây tra cứu, không chứng minh runtime |
| Driver đã yêu cầu/nạp firmware gì? | Log kernel theo thiết bị và thời điểm | Log có thể thiếu hoặc chỉ ghi một phần |
| Tệp thuộc gói nào? | `dpkg-query -S`, `dpkg-query -L` | Không bao phủ mọi tệp tạo động hoặc cài ngoài hệ gói |
| Chức năng có đạt không? | Kiểm thử theo thiết bị | Không thay bằng một lệnh liệt kê chung |

Các lệnh quan sát thông thường thường không cần root. Nếu nguồn bị giới hạn quyền, ghi rõ điều đó. Không thêm các tùy chọn đọc sâu thanh ghi hoặc thao tác phần cứng để làm bài cơ bản.

## 8. Đọc lspci: thiết bị, driver đang dùng và ứng viên

~~~bash
lspci -Dnnk
~~~

- `-D` giữ phần domain trong địa chỉ.
- `-nn` hiển thị tên cùng mã số.
- `-k` hiển thị thông tin driver kernel và module có thể xử lý thiết bị.

Mã vendor/device giúp nhận diện khi tên thương mại không đủ chính xác. Hai thiết bị có tên gần giống nhau có thể dùng phần cứng khác nhau.

Ví dụ dựng để giải thích, không phải thiết bị thật cần tìm:

~~~text
0000:03:00.0 Network controller: Example Wireless Device [VVVV:DDDD]
        Kernel driver in use: labwifi
        Kernel modules: labwifi, labwifi_alt
~~~

Các tên `labwifi`, `labwifi_alt` và mã `VVVV:DDDD` chỉ là ký hiệu minh họa.

| Dòng | Cách đọc |
|---|---|
| `Kernel driver in use` | Driver hiện đang quản lý chức năng PCI đang xét |
| `Kernel modules` | Các module được báo là có khả năng xử lý; chưa chứng minh đang nạp hoặc đang dùng |

Thấy hai module ứng viên không có nghĩa cả hai cùng điều khiển thiết bị. Không chọn ứng viên khác rồi blacklist driver hiện tại trong phần khảo sát.

Tài liệu [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html) mô tả các trường này. Bài học chỉ dùng mức đọc thông thường; không cần dump toàn bộ PCI configuration space.

### 8.1. Chọn đúng địa chỉ

Sau khi đọc danh sách thật, có thể lọc một địa chỉ:

~~~bash
lspci -Dnnk -s 0000:03:00.0
~~~

`0000:03:00.0` ở đây là ví dụ. Thay bằng địa chỉ thực đã thấy; nếu không có thiết bị đó, đầu ra rỗng không nói rằng hệ thống thiếu driver chung.

Địa chỉ giúp nối thông tin giữa lspci, sysfs và log. Nó không phải mã sản phẩm và có thể thay đổi theo bố trí hệ thống; khi lập báo cáo cần giữ thêm mã thiết bị.

### 8.2. Quan sát binding bằng sysfs

Sau khi đặt đúng địa chỉ:

~~~bash
pci_address='0000:03:00.0'
pci_device_path="/sys/bus/pci/devices/$pci_address"

if [ -L "$pci_device_path/driver" ]; then
    readlink -f "$pci_device_path/driver"
else
    printf 'Không thấy liên kết driver cho địa chỉ đã chọn\n'
fi
~~~

Không chạy nguyên địa chỉ mẫu mà không xác định thiết bị. Điều kiện `-L` kiểm tra liên kết trước khi giải đường dẫn.

Liên kết driver, khi có, giúp xác định driver đang gắn. Đừng ghi vào các mục `bind`, `unbind` hoặc thuộc tính thiết bị. Chúng có thể thay đổi quan hệ sử dụng và ảnh hưởng mạng, lưu trữ hoặc giao diện đang dùng.

Nếu không có liên kết, chưa đủ để kết luận driver không tồn tại trên đĩa. Có thể thiết bị chưa được tiếp nhận, đã lỗi khởi tạo hoặc đang ở trạng thái khác cần đọc thêm log.

## 9. Thiết bị USB: một thiết bị có thể có nhiều interface

~~~bash
lsusb
lsusb -t
~~~

`lsusb` nhận diện thiết bị USB; `-t` trình bày cấu trúc cây. Tham khảo [lsusb(8)](https://man7.org/linux/man-pages/man8/lsusb.8.html).

Ví dụ minh họa:

~~~text
USB device
├── interface âm thanh
│   └── driver âm thanh
└── interface điều khiển
    └── driver phù hợp chức năng điều khiển
~~~

Một thiết bị composite có thể có các interface với driver khác nhau. Dòng `Driver=...` trong cây cần được gắn với đúng interface, không gán một tên cho toàn thiết bị mà không xét cấu trúc.

Việc USB hiện trong danh sách chỉ cho biết thiết bị đã được nhận diện ở mức tương ứng. Một interface chưa có driver không nhất thiết làm mọi chức năng khác của thiết bị thất bại.

Trong VM, chỉ những thiết bị được trình bày cho guest mới hiện theo ngữ cảnh guest. Wi-Fi thật của máy chủ có thể được thay bằng card mạng ảo trong VM. Cài driver Wi-Fi của máy chủ vào guest không làm nó thấy thiết bị chưa được chuyển cho guest.

Không rút ổ lưu trữ, reset USB hoặc thay passthrough để tạo tình huống bài học. Dùng thiết bị và trạng thái hiện có, hoặc giải bài tập bằng dữ liệu giả định.

## 10. modinfo: dữ liệu module trên đĩa

Với module đã xác định, mẫu truy vấn là:

~~~text
modinfo TEN_MODULE
modinfo -n TEN_MODULE
modinfo -F firmware TEN_MODULE
modinfo -F depends TEN_MODULE
modinfo -F vermagic TEN_MODULE
modinfo -F signer TEN_MODULE
~~~

`TEN_MODULE` là chỗ giữ chỗ, không chạy nguyên. `modinfo` có thể đọc tên module hoặc tệp; mặc định theo cây module của kernel đang chạy, còn `-k` cho phép tra kernel khác. Xem [modinfo(8)](https://manpages.debian.org/bookworm/kmod/modinfo.8.en.html).

| Trường | Điều hỗ trợ | Điều chưa chứng minh |
|---|---|---|
| `filename` | Vị trí module công cụ tìm được | Tệp này đang là mã thực thi trong kernel |
| `firmware` | Tên/mẫu firmware được khai báo trong metadata | Mọi tệp đều cần cho thiết bị này hoặc đã được nạp |
| `depends` | Phụ thuộc được công bố | Toàn bộ cấu hình nạp hoặc tình trạng thiết bị |
| `vermagic` | Thông tin tương thích của bản dựng | Kernel chắc chắn sẽ chấp nhận tệp |
| `signer` | Thông tin bên ký | Chữ ký chắc chắn hợp lệ và được tin cậy |

### 10.1. Trường firmware không phải nhật ký runtime

Một module có thể phục vụ nhiều biến thể phần cứng, mỗi biến thể dùng firmware khác. Danh sách metadata có thể có nhiều tệp không cần cho thiết bị đang khảo sát. Một số yêu cầu còn phụ thuộc phiên bản, cách đặt tên động hoặc đường xử lý của driver.

Do đó:

- metadata có tên tệp không chứng minh tệp đã được đọc;
- metadata rỗng không chứng minh không có bất kỳ firmware/dữ liệu nào;
- có tệp trên đĩa không chứng minh driver đã chọn và chấp nhận nó;
- thiếu một tên trong danh sách không tự là nguyên nhân sự cố.

Cần log theo đúng thiết bị, tài liệu driver và trạng thái khởi tạo để nối các lớp.

### 10.2. Dữ liệu module trên đĩa và mã đang nạp có thể khác thời điểm

Nếu vừa cập nhật gói, tệp trên đĩa có thể đã mới trong khi module cũ vẫn đang nạp. Không dùng metadata hiện tại để khẳng định mọi thuộc tính của mã đã nạp từ đầu phiên boot.

Không gỡ module đang dùng để buộc hai trạng thái giống nhau trong bài này. Ghi rõ thời điểm cập nhật và giới hạn; việc nạp lại hoặc reboot cần kế hoạch riêng.

## 11. Đọc log firmware theo toàn bộ chuỗi khởi tạo

Đọc log kernel của lần boot hiện tại:

~~~bash
journalctl -k -b --no-pager
~~~

Có thể lọc để tìm điểm bắt đầu:

~~~bash
journalctl -k -b --no-pager | grep -i firmware
~~~

Bộ lọc không thay thế ngữ cảnh. Sau khi thấy dòng liên quan, đọc cả những dòng trước/sau theo địa chỉ thiết bị, tên driver và mốc thời gian.

Nếu cần và có quyền:

~~~bash
sudo dmesg
~~~

Chọn nguồn có sẵn. Nếu bị hạn chế quyền, ghi giới hạn; không kết luận kernel không có lỗi.

### 11.1. Hai đoạn log có ý nghĩa khác nhau

Ví dụ giả định A:

~~~text
labwifi 0000:03:00.0: firmware request example/new.bin failed: -2
labwifi 0000:03:00.0: loaded firmware example/compatible.bin
labwifi 0000:03:00.0: device initialized
~~~

Ví dụ giả định B:

~~~text
labwifi 0000:03:00.0: firmware request example/required.bin failed: -2
labwifi 0000:03:00.0: device initialization failed
~~~

Các chuỗi trên chỉ minh họa tư duy, không phải mẫu log bắt buộc của driver thật.

Ở A, driver đã có bước tiếp theo thành công; chưa có bằng chứng dòng đầu làm mất chức năng. Ở B, thiếu tệp có liên quan trực tiếp hơn tới lỗi khởi tạo. Vẫn cần kiểm tra tên thật, gói, đường tìm và trạng thái chức năng.

Mã `-2` thường tương ứng tình huống không tìm thấy đối tượng/tệp trong ngữ cảnh này. Nó không giải thích vì sao: tệp chưa được cung cấp, đường không phù hợp, dữ liệu initramfs cũ hoặc nhánh phiên bản khác đều cần được xét theo bằng chứng.

### 11.2. Có tệp nhưng vẫn lỗi

Nếu tệp tồn tại, driver có thể vẫn từ chối do định dạng, phiên bản, tính toàn vẹn, dữ liệu thiết bị hoặc lỗi giao tiếp. Đừng đổi tên một blob gần giống thành tên đang yêu cầu để vượt bước tìm tệp.

Không sửa quyền toàn bộ cây firmware sang quyền rộng. Lỗi đọc hoặc xác minh cần được phân tích ở đúng đối tượng, đúng giai đoạn.

## 12. Truy từ tệp tới gói trên Ubuntu

Hai câu hỏi khác nhau:

1. Tệp nào đang được tra cứu hoặc đã được yêu cầu?
2. Gói nào quản lý tệp đó trên hệ thống?

Đừng bắt đầu từ một tên gói quen thuộc rồi suy ngược rằng nó chắc chắn là thành phần thiết bị cần.

### 12.1. Tệp module thuộc gói nào?

Sau khi đã xác định tên module thật, dùng mẫu:

~~~text
modinfo -n TEN_MODULE
dpkg-query -S DUONG_DAN_MODULE
~~~

Thay `DUONG_DAN_MODULE` bằng đường dẫn thật mà công cụ báo. Đừng truyền chữ chỗ giữ chỗ cho lệnh rồi coi lỗi là thiếu driver.

Nếu tệp là một kết quả được DKMS hoặc trình cài tạo ra, cơ sở dữ liệu dpkg có thể không ghi chính tệp nhị phân sinh động đó như một tệp gói. Cần đọc thêm quy trình tạo và gói mã nguồn liên quan.

Nếu đường đi qua liên kết giữa `/lib` và `/usr/lib`, tên đường dẫn mà công cụ trả về có thể khác cách dpkg ghi. Kiểm tra đường gốc, đích liên kết và danh sách tệp gói trước khi kết luận “không thuộc gói nào”.

Một kết quả không khớp của `dpkg-query -S` chỉ nói truy vấn không tìm được dữ liệu sở hữu theo mẫu đó. Nó không tự chứng minh tệp độc hại, cài thủ công hoặc không cần thiết.

### 12.2. Kiểm tra gói thật

Với tên gói đã xác định:

~~~text
dpkg-query -s TEN_GOI
dpkg-query -L TEN_GOI
apt-cache policy TEN_GOI
apt-cache show TEN_GOI
~~~

| Lệnh | Mục đích |
|---|---|
| `dpkg-query -s` | Đọc trạng thái và metadata đã cài của gói |
| `dpkg-query -L` | Đọc danh sách tệp gói quản lý |
| `apt-cache policy` | Đọc phiên bản đã cài, ứng viên và nguồn theo cache |
| `apt-cache show` | Đọc metadata mô tả gói trong cache APT |

`dpkg-query` đọc cơ sở dữ liệu gói; một số tệp tạo bởi script hoặc cơ chế khác không được liệt kê như tệp trực tiếp của gói. Xem [dpkg-query(1)](https://manpages.debian.org/bookworm/dpkg/dpkg-query.1.en.html).

Cache APT có thể cũ. Kết quả ứng viên không phải bằng chứng phiên bản đó đang chạy trong kernel. Xem [apt-cache(8)](https://manpages.debian.org/bookworm/apt/apt-cache.8.en.html).

Không cần chạy cài/nâng cấp chỉ để hoàn thành bài phân loại. Nếu phát hiện gói chưa cấu hình xong hoặc phiên bản không phù hợp, ghi nhận để lập công việc sửa riêng.

### 12.3. Kiểm tra gói firmware thường gặp

Ví dụ đọc trên máy có gói này:

~~~bash
dpkg-query -s linux-firmware
apt-cache policy linux-firmware
~~~

Đọc danh sách tệp khi cần:

~~~bash
dpkg-query -L linux-firmware | less
~~~

Nếu một bản Ubuntu chia firmware vào gói khác, dùng tên thực tế đã xác định. Gói có mặt không bảo đảm chứa tệp firmware mới mà driver đang yêu cầu. Cần đối chiếu đúng tên, đúng đường dẫn và phiên bản.

Nếu gói không tồn tại trên môi trường hiện tại, ghi kết quả. Đừng tải một gói của bản Ubuntu khác về cài trực tiếp để làm ví dụ cho kết quả như sách.

## 13. Đường tìm firmware và giai đoạn khởi động

Vị trí quen thuộc là `/lib/firmware`, có thể đi qua bố trí thư mục hợp nhất tới `/usr/lib/firmware`. Kernel còn có các vị trí ưu tiên hoặc phụ thuộc release; một số đường đi khác phụ thuộc API và cấu hình.

Không nên xem một phép `ls` ở duy nhất một thư mục là toàn bộ quyết định tìm firmware. Tài liệu [Firmware search paths](https://docs.kernel.org/driver-api/firmware/fw_search_path.html) mô tả đường tìm filesystem; [Firmware lookup order](https://docs.kernel.org/driver-api/firmware/lookup-order.html) cho thấy các cơ chế khác như dữ liệu built-in hoặc cache có thể tham gia.

### 13.1. Đọc đúng tệp được yêu cầu

Sau khi log xác định một tên tương đối, ví dụ giả định `example/required.bin`, bắt đầu kiểm tra đường tương ứng và chủ sở hữu gói. Không tìm mọi tệp có chữ “wifi” rồi sao chép cái gần giống.

Mẫu, không chạy nguyên tên giả định:

~~~text
ls -l /lib/firmware/TEN_TUONG_DOI_DA_XAC_DINH
dpkg-query -S /lib/firmware/TEN_TUONG_DOI_DA_XAC_DINH
~~~

Có thể gặp symlink hoặc tệp nén tùy cách phân phối và hỗ trợ của kernel. Không tự đổi tên hoặc giải nén/ghi đè trước khi hiểu cơ chế của bản đang dùng. Ghi đường thực tế và cách gói cung cấp.

### 13.2. Có trên filesystem sau boot chưa chứng minh có ở giai đoạn sớm

Một driver cần hoạt động trước khi mount filesystem gốc có thể lấy dữ liệu qua initramfs. Nếu firmware chỉ hiện diện trong filesystem sau boot, chưa đủ để xác nhận nó có trong ảnh initramfs phù hợp.

Đây là giả thuyết chỉ cần xét khi giai đoạn lỗi và quy trình driver liên quan. Không chạy cập nhật initramfs theo phản xạ với mọi dòng firmware warning. Trước hết cần biết kernel nào, ảnh initramfs nào và thiết bị cần ở giai đoạn nào.

### 13.3. Cập nhật gói chưa chắc thay firmware đang được dùng

Driver có thể đã nạp firmware từ trước. Thay tệp trên đĩa không bảo đảm thiết bị đang dùng ngay bản mới. Cách áp dụng thay đổi có thể cần khởi động lại, nạp lại hoặc quy trình riêng theo thiết bị.

Không gỡ driver mạng hoặc lưu trữ trong phiên đang dùng để làm phép thử tùy tiện. Ghi rõ “đĩa đã có phiên bản mới, runtime chưa kiểm chứng” và lập kế hoạch bảo trì nếu thật sự cần.

## 14. Additional Drivers và lựa chọn gói bổ sung

Trên Ubuntu, giao diện Additional Drivers và công cụ `ubuntu-drivers` hỗ trợ chọn các gói trong những nhóm phần cứng/quy trình mà công cụ biết. Không phải mọi driver đã có trong kernel đều xuất hiện thành một lựa chọn riêng.

Nếu công cụ đã có, có thể đọc danh sách theo hướng dẫn của bản Ubuntu, chẳng hạn:

~~~bash
ubuntu-drivers list
~~~

Nếu cần quyền hoặc thiếu công cụ, ghi nhận. Bài này không chuyển sang lệnh cài.

Không có mục bổ sung có thể chỉ nghĩa không có lựa chọn được công cụ đưa ra trong ngữ cảnh hiện tại. Nó không chứng minh máy không dùng driver, cũng không chứng minh thiết bị được hỗ trợ đầy đủ.

Với đồ họa, “bộ driver” có thể cần cả module kernel và thư viện phía người dùng tương thích. Cài riêng một thư viện không tạo module; có module mà thư viện không phù hợp cũng có thể gây lỗi ứng dụng.

Ubuntu khuyến nghị quản lý driver NVIDIA bằng các gói và công cụ Ubuntu phù hợp, thay vì trộn với trình cài bên ngoài. Xem [Install NVIDIA drivers — Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/how-to/graphics/install-nvidia-drivers/). Ví dụ này minh họa cách chọn nguồn phân phối, không phải khuyến nghị cài driver NVIDIA trên mọi máy.

### 14.1. Trước khi đổi gói, phải biết đang đổi gì

Một kế hoạch cài/sửa trong công việc sau cần ghi:

~~~text
Thiết bị và mã nhận diện:
Kernel/flavour đang chạy:
Driver hiện đang gắn:
Module/gói hiện có:
Firmware liên quan:
Gói định đổi và nguồn:
Thư viện hoặc dịch vụ phụ thuộc:
Chữ ký/Secure Boot nếu liên quan:
Cách kiểm chứng sau:
Cách khôi phục:
~~~

Một trình cài có thể thay thế gói hoặc xung đột với bộ đang dùng. Không ghép một script cài ngoài, gói DKMS tự build và thư viện từ bản Ubuntu khác mà không có quy trình tích hợp rõ.

## 15. Secure Boot và lỗi firmware là hai nhóm cần phân loại

Secure Boot và chính sách ký module có thể khiến kernel từ chối một module ngoài cây dù tệp module đã có. Đó là bước chấp nhận mã driver trước hoặc trong quá trình nạp.

Thiếu firmware hoặc firmware không phù hợp là nhóm lỗi khác. Một module đã được chấp nhận vẫn có thể thất bại khi yêu cầu firmware cho thiết bị.

| Bằng chứng | Nhóm cần xem xét |
|---|---|
| Kernel từ chối module vì khóa/chữ ký | Nguồn ký, tương thích và chính sách module |
| Driver ghi không tìm được tệp firmware bắt buộc | Tên tệp, gói cung cấp, đường tìm và giai đoạn |
| Tệp firmware được đọc nhưng thiết bị từ chối/khởi tạo lỗi | Phiên bản, dữ liệu, giao tiếp và tài liệu thiết bị |
| Thiết bị khởi tạo, interface có nhưng ứng dụng lỗi | Cấu hình, thư viện/dịch vụ hoặc chức năng phía trên |

Không lấy việc module có chữ ký để khẳng định toàn bộ firmware thiết bị đã được cùng cơ chế đó xác minh. Từng thiết bị và đường nạp có thể có quy tắc xác minh riêng.

Tài liệu [Ubuntu Secure Boot](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/) giải thích mô hình chấp nhận module của Ubuntu. Không tắt Secure Boot để chữa một lỗi chưa phân loại và không nhập MOK chỉ vì log có từ “firmware”.

## 16. Thực hành — lập bản đồ một thiết bị mà không thay đổi

### 16.1. Mục tiêu và điều kiện

Chọn **một** thiết bị PCI đang có trên máy Ubuntu hoặc VM. Nếu môi trường không có PCI phù hợp, dùng nhánh USB hoặc dữ liệu tình huống ở phần 18.

Không cần thiết bị đang hỏng. Quan sát một thiết bị đang hoạt động cũng giúp tách lớp. Không tạo sự cố bằng cách xóa firmware, blacklist driver hay unbind thiết bị.

Nếu dùng VM, mục tiêu là thiết bị mà guest nhìn thấy; không suy ra phần cứng thật của host. Nếu dùng container, có thể thiếu bus/sysfs/cây module hoặc quyền đọc log; ghi rõ giới hạn đó.

### 16.2. Bước 1 — ghi ngữ cảnh

~~~bash
date -Is
uname -r
uname -m
lspci -Dnnk
~~~

Chọn địa chỉ thực và mã vendor/device. Ghi loại máy và chức năng bạn muốn quan sát.

### 16.3. Bước 2 — xác định binding

Đọc riêng địa chỉ đã chọn bằng `lspci -s` như phần 8. Đọc liên kết driver trong sysfs bằng khối có kiểm tra `-L` ở cùng phần.

Ghi thành hai dòng riêng:

~~~text
Driver đang gắn:
Module được nêu là ứng viên:
~~~

Nếu không có dòng “in use”, ghi không thấy bằng chứng binding từ đầu ra này; không tự điền tên từ danh sách ứng viên.

### 16.4. Bước 3 — nối driver với module khi có dữ liệu

Một driver có thể có liên kết từ thư mục driver tới module cung cấp nó. Với đúng `pci_device_path` đã đặt:

~~~bash
if [ -L "$pci_device_path/driver/module" ]; then
    readlink -f "$pci_device_path/driver/module"
else
    printf 'Không thấy liên kết module; cần xét built-in hoặc giới hạn dữ liệu\n'
fi
~~~

Không thấy liên kết không tự là một lỗi. Ghi kết quả và đối chiếu loại driver. Nếu biết tên module thực từ dữ liệu này hoặc nguồn đáng tin khác, đặt `module_name` theo tên đó rồi truy vấn:

~~~text
modinfo -n TEN_MODULE_DA_XAC_DINH
modinfo -F firmware TEN_MODULE_DA_XAC_DINH
modinfo -F depends TEN_MODULE_DA_XAC_DINH
~~~

Dùng đúng tên đã xác định thay cho chỗ giữ chỗ. Nếu driver built-in hoặc không tra được metadata, ghi giới hạn và tiếp tục những phần còn dữ liệu. Không cần biến mọi driver thành module loadable để làm bài.

### 16.5. Bước 4 — đọc log liên quan

Đọc log kernel, tìm theo tên driver hoặc địa chỉ thiết bị đã chọn. Giữ ngữ cảnh thời gian.

Ghi một trong các kết quả:

- có bằng chứng yêu cầu/tải firmware cụ thể;
- có lỗi firmware và kết quả cuối của khởi tạo;
- không thấy thông tin firmware liên quan trong log đọc được;
- không có quyền/dữ liệu để kiểm tra.

“Không thấy thông tin” không đồng nghĩa “không dùng firmware”.

### 16.6. Bước 5 — nối tệp với gói

Nếu `modinfo` cho một đường dẫn tệp module, tra gói bằng `dpkg-query -S`. Nếu xác định được tệp firmware thực, tra gói tương tự.

Đọc trạng thái và mô tả gói; phân loại nó là module biên dịch, mã DKMS, firmware, thư viện hoặc metapackage. Có thể cần nhiều loại cùng lúc.

Nếu không tìm được chủ sở hữu, ghi rõ truy vấn và bước kiểm tra liên kết/đường dẫn đã làm. Không tự gán một tên gói chỉ vì nó thường được dùng cho loại thiết bị đó.

### 16.7. Bước 6 — bổ sung nếu thiết bị là mạng

Nếu công cụ `ethtool` đã có, dùng tên interface thật:

~~~text
ethtool -i TEN_INTERFACE
~~~

`-i` đọc thông tin driver liên quan tới interface. Tùy driver, có thể có tên driver, version, bus-info và firmware-version; trường có thể rỗng hoặc không được hỗ trợ. Xem [ethtool(8)](https://manpages.debian.org/bookworm/ethtool/ethtool.8.en.html).

Không dùng firmware-version để tự suy ra tên gói hoặc đường blob. Đây là thông tin driver/thiết bị báo; cần nối thêm bằng chứng.

Không dùng các tùy chọn đổi cấu hình, reset, flash hoặc self-test ngoại tuyến trong bài đọc. Chỉ đọc đúng thông tin đã chọn.

### 16.8. Nhánh USB thay thế

Dùng `lsusb` và `lsusb -t` để ghi mã vendor/product, vị trí hiện tại và interface/driver liên quan. Nếu thiết bị có nhiều interface, chọn chức năng đang quan tâm và ghi rõ interface đó.

Sau đó tra module/log/gói khi có dữ liệu. Không áp một đường sysfs PCI cho USB. Nếu chưa nối chắc tên module, ghi chưa xác định thay vì lấy tên “Driver” của một interface khác.

### 16.9. Tiêu chí hoàn thành

Phiếu đạt khi bạn chỉ rõ:

1. Thiết bị nào và hệ thống nào đang được quan sát.
2. Bằng chứng nhận diện và binding.
3. Driver/module/gói có liên hệ nào đã được xác nhận.
4. Firmware đã có bằng chứng gì, còn gì chưa biết.
5. Chức năng nào đã hoặc chưa kiểm tra.
6. Không có thay đổi cấu hình trong bài.

Không yêu cầu tìm được mọi lớp cho mọi thiết bị. Việc dừng ở “chưa đủ bằng chứng” đúng chỗ là một kết quả cần thiết của chẩn đoán.

## 17. Một quy trình chẩn đoán theo lớp

Khi thiết bị có sự cố, đi từ bằng chứng đầu tiên còn thiếu:

~~~text
Thiết bị có hiện diện trong môi trường này không?
    ├─ Chưa thấy → kiểm tra bus, kết nối, VM/passthrough, nguồn và ngữ cảnh
    └─ Có
        │
        ▼
Đã có driver tiếp nhận chưa?
    ├─ Chưa → xem hỗ trợ, module/config, lỗi probe và chính sách
    └─ Rồi
        │
        ▼
Khởi tạo và firmware cần thiết đã hoàn tất chưa?
    ├─ Chưa → đọc yêu cầu cụ thể, gói, đường tìm, phiên bản và log
    └─ Rồi
        │
        ▼
Giao diện hệ điều hành và phần mềm phía trên có đúng không?
    ├─ Chưa → xem dịch vụ, thư viện và cấu hình của chức năng
    └─ Có → kiểm thử mục tiêu và các điều kiện vận hành
~~~

Đây là cách tổ chức điều tra, không phải một script tự sửa. Những lớp có thể tương tác; log thực tế quyết định quay lại bước nào.

### 17.1. Bảng chọn bước tiếp theo

| Quan sát | Kết luận vừa đủ | Bước đọc tiếp |
|---|---|---|
| Không thấy thiết bị của host trong guest | Guest chưa có bằng chứng được cung cấp thiết bị đó | Cấu hình trình bày thiết bị của nền tảng VM |
| Có thiết bị PCI, chỉ thấy module ứng viên | Đã có nhận diện và dữ liệu ứng viên | Binding và log probe |
| Module nạp nhưng không có binding | Mã có trong kernel, chưa thấy tiếp nhận thiết bị đích | Mã thiết bị, alias và lỗi khởi tạo |
| Driver gắn, firmware bắt buộc lỗi và khởi tạo thất bại | Có bằng chứng vấn đề ở chuỗi firmware/khởi tạo | Tên tệp, gói, phiên bản và giai đoạn |
| Một firmware thử lỗi, tệp khác tải thành công | Chưa đủ cơ sở quy mọi lỗi cho dòng đầu | Kết quả cuối và kiểm thử chức năng |
| Driver/firmware ổn, ứng dụng không dùng được | Cần xem lớp phía người dùng hoặc cấu hình | Thư viện, dịch vụ, quyền, cấu hình theo chức năng |
| Sau cập nhật kernel, DKMS chưa xây cho bản mới | Thiếu sản phẩm cho kernel mới là giả thuyết có dữ liệu | Log xây của đúng kernel và gói |
| Module bị từ chối chữ ký | Có vấn đề chấp nhận mã module | Nguồn module, khóa và chính sách phù hợp |

Không đưa ra lệnh cài gói chỉ từ một hàng trong bảng. Để sửa, cần thêm kế hoạch gói nào, vì sao, từ nguồn nào và kiểm chứng thế nào.

### 17.2. Những hành động dễ làm mất bằng chứng

- Đổi kernel, firmware và gói driver cùng lúc mà không ghi trạng thái trước.
- Gỡ/nạp lại driver đang phục vụ phiên mạng.
- Xóa hoặc đổi tên blob để tái tạo lỗi.
- Chạy trình cài bên ngoài lên bộ gói đang do APT quản lý.
- Flash firmware thiết bị khi chưa biết lỗi nằm ở lớp nào.
- Tắt chính sách chữ ký vì đã thấy từ “driver”.
- Dùng đầu ra của máy khác có tên thương mại giống nhau làm định danh thiết bị mình.

Nếu cuối cùng cần thay đổi, giữ bản ghi trước, chọn một mục tiêu có căn cứ và kiểm tra sau theo cùng tiêu chí. Các thao tác sửa thuộc công việc tiếp theo, không nằm trong thực hành chỉ đọc này.

## 18. Bài tập tình huống

Các ca độc lập. Các tên `labwifi`, `labgpu` và đường `example/...` là giả định, không dùng để nạp hoặc cài trên máy.

### Bài 1 — phân loại thành phần

Phân loại mỗi thành phần vào nhóm phù hợp nhất và nêu một giới hạn của cách phân loại:

1. Tệp `labwifi.ko.zst`.
2. Tệp `example/radio.bin` được driver yêu cầu.
3. Một metapackage kéo module kernel và thư viện đồ họa.
4. Dịch vụ người dùng quản lý kết nối.
5. Chương trình UEFI/BIOS đã lưu trong firmware nền tảng.

Có thành phần nào chỉ từ đuôi tệp đã kết luận được chắc chắn nguồn và tính an toàn không?

### Bài 2 — hai dòng của lspci

Đầu ra giả định:

~~~text
Kernel driver in use: labwifi
Kernel modules: labwifi, labwifi_alt
~~~

1. Driver nào đang tiếp nhận thiết bị?
2. Có thể nói `labwifi_alt` đang nạp không?
3. Có cần chuyển sang ứng viên còn lại chỉ vì thấy hai tên không?

### Bài 3 — lsmod trống nhưng thiết bị hoạt động

Một thiết bị hoạt động. Bạn không thấy tên driver mong đợi trong `lsmod`. Có bằng chứng driver tương ứng được tích hợp built-in.

1. Có phải máy thiếu driver không?
2. Có cần cài một driver ngoài cây để thấy một dòng module không?
3. Nguồn quan sát nào phù hợp hơn khi cần biết driver đang gắn?

### Bài 4 — firmware thiếu rồi có fallback

Đoạn log giả định:

~~~text
request example/new.bin failed: -2
loaded example/compatible.bin
device initialized
~~~

1. Có thể kết luận thiết bị hỏng vì thiếu firmware ngay từ dòng đầu không?
2. Cần kiểm tra gì tiếp?
3. Có nên đổi tên một blob bất kỳ thành `new.bin` không?

### Bài 5 — driver chưa có, chỉ cài firmware

Một kernel chưa hỗ trợ mã thiết bị mới. Người dùng đã cài một gói chứa blob mà thiết bị đó thường cần, nhưng không có binding driver.

1. Vì sao firmware không tự tạo driver?
2. Những bằng chứng nào cần đọc trước khi chọn cách xử lý?
3. Có thể coi việc gói firmware đã cài là chức năng đã được hỗ trợ không?

### Bài 6 — DKMS của kernel cũ

`uname -r` cho biết kernel B. DKMS chỉ có bản module đã cài cho kernel A. Tệp firmware đúng vẫn có trên đĩa.

1. Vấn đề nào cần điều tra trước?
2. Cài lại firmware có sửa được lỗi build còn thiếu không?
3. Cần kiểm tra vai trò của chữ ký ở giai đoạn nào?

### Bài 7 — gói đã cài, thiết bị chưa tốt

Một metapackage driver đã cài. Có module nhưng ứng dụng đồ họa báo thư viện không phù hợp.

1. Vì sao “gói driver đã cài” chưa đủ để kết luận cả bộ ổn?
2. Nêu các lớp phải nối lại.
3. Có căn cứ flash UEFI để sửa lỗi này chưa?

### Bài 8 — nhầm linux-firmware với cập nhật UEFI

Một người cập nhật gói firmware trên Ubuntu rồi cho rằng BIOS của máy đã được flash. Người khác chạy truy vấn fwupd không thấy thiết bị Wi-Fi và cho rằng kernel chắc chắn thiếu blob.

Hãy sửa cả hai kết luận, phân biệt phạm vi của tệp firmware trên filesystem và công cụ cập nhật firmware thiết bị.

### Bài 9 — không truy được gói sở hữu

`modinfo -n` trả đường dưới `/usr/lib/modules`. `dpkg-query -S` với đường đó không có kết quả. Máy có DKMS và bố trí thư mục hợp nhất.

1. Nêu ít nhất hai điều cần kiểm tra trước khi kết luận cài ngoài hệ gói.
2. Không tìm được chủ sở hữu có chứng minh tệp độc hại không?
3. Dữ liệu nào nên ghi trong phiếu?

### Bài 10 — danh sách firmware dài

`modinfo -F firmware` in ra nhiều tên blob. Người dùng muốn tải tất cả rồi chép vào một thư mục vì thiết bị đang có một lỗi.

1. Vì sao danh sách dài không đồng nghĩa mọi blob đều cần cho thiết bị này?
2. Nguồn nào giúp xác định yêu cầu thực tế?
3. Vì sao tải từ các liên kết bất kỳ không phải bước điều tra phù hợp?

### Bài 11 — USB composite

Một thiết bị USB có interface âm thanh và interface điều khiển. Cây USB cho thấy driver ở interface âm thanh, nhưng phần điều khiển chưa có driver.

1. Có thể nói toàn thiết bị hoàn toàn không có driver không?
2. Cần ghi chức năng/interface thế nào?
3. Có nên lấy tên driver của interface âm thanh để giải thích sự cố điều khiển không?

### Bài 12 — Wi-Fi thật và mạng ảo

Máy chủ có card Wi-Fi. Guest Ubuntu chỉ thấy card Ethernet ảo và vẫn truy cập mạng qua host. Người học muốn cài driver Wi-Fi của host vào guest để kiểm tra.

1. Guest đang quan sát thiết bị nào?
2. Có thể suy ra Wi-Fi thật của host được guest điều khiển không?
3. Bài thực hành nên chọn đối tượng nào?

### Bài 13 — chữ ký module và lỗi blob

Ca A: kernel từ chối module vì khóa ký. Ca B: module được nạp, driver ghi thiếu tệp firmware bắt buộc và probe thất bại.

1. Hai ca nằm ở những bước nào?
2. Thêm MOK có tự tạo firmware còn thiếu không?
3. Chép blob có tự làm module ở ca A được tin cậy không?

### Bài 14 — thiết bị có, ứng dụng chưa dùng được

Thiết bị hiện trên bus, driver gắn, log cho biết khởi tạo hoàn tất. Một ứng dụng không dùng được thiết bị.

1. Có thể kết luận driver chắc chắn không liên quan nữa không?
2. Những lớp nào cần xem tiếp?
3. Viết một kết luận có giới hạn, không gán ngay nguyên nhân.

## 19. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

`.ko.zst` gợi ý module kernel nén; blob được driver yêu cầu thuộc firmware/dữ liệu liên quan; metapackage là đơn vị quản lý phụ thuộc; dịch vụ kết nối chạy ở phía người dùng; UEFI/BIOS thuộc firmware nền tảng.

Phải kiểm tra nội dung, nguồn và cách hệ thống dùng. Đuôi tệp không tự chứng minh chức năng thật, tính toàn vẹn hoặc độ tin cậy.

### Bài 2

`labwifi` là driver đang tiếp nhận thiết bị theo đầu ra này. Danh sách `Kernel modules` là ứng viên, không phải danh sách module chắc chắn đang nạp.

Chưa có căn cứ chuyển driver. Nếu chức năng lỗi, đọc log, trạng thái và tài liệu trước khi cân nhắc thay.

### Bài 3

Built-in giải thích vì sao không có mục loadable trong `lsmod`. Không cần cài ngoài cây để tạo một dòng danh sách.

Xem binding của thiết bị bằng lspci/sysfs hoặc công cụ phù hợp loại bus, rồi kiểm tra chức năng. Đừng dùng một lệnh không liệt kê built-in làm tiêu chuẩn “có driver”.

### Bài 4

Chưa thể kết luận từ dòng đầu vì driver đã tải lựa chọn khác và khởi tạo theo log. Cần kiểm tra kết quả chức năng, cảnh báo còn lại và tài liệu của driver.

Không đổi tên blob tùy ý. Tên được tìm thấy chưa bảo đảm định dạng hoặc giao diện firmware phù hợp.

### Bài 5

Firmware không chứa phần driver kernel bị thiếu. Nó chỉ có thể đáp ứng một yêu cầu khi đã có đường driver/cơ chế phù hợp để dùng.

Cần mã thiết bị, kernel/flavour, hỗ trợ driver, binding và log. Gói đã cài không chứng minh có đủ mã hỗ trợ hoặc thiết bị vận hành được.

### Bài 6

Trước hết kiểm tra việc xây/cài module cho B và log đúng kernel. Firmware còn trên đĩa không thay thế sản phẩm module đang thiếu.

Sau khi có module thích hợp, cần xét kernel có chấp nhận nó theo chính sách chữ ký hay không. Không bỏ qua bước đó, nhưng cũng không coi nó là nguyên nhân biên dịch khi chưa có bằng chứng.

### Bài 7

Metapackage thể hiện quan hệ phụ thuộc, còn chức năng cần module, phiên bản kernel, thư viện và cấu hình tương thích.

Nối lại các thành phần thực tế đang dùng, nguồn gói và thời điểm cập nhật. Chưa có cơ sở thay firmware nền tảng từ một lỗi thư viện.

### Bài 8

Cập nhật gói chứa blob trên filesystem không tự chứng minh UEFI đã được flash. Hai quy trình có đối tượng và cơ chế khác nhau.

fwupd chỉ quản lý những thiết bị/đường cập nhật được hỗ trợ. Thiết bị không có trong truy vấn đó không nói rằng tệp mà driver Linux cần đang thiếu. Cần log yêu cầu và thông tin gói firmware.

### Bài 9

Kiểm tra tên đường qua symlink `/lib`–`/usr/lib`, đường mà dpkg ghi và việc tệp có được DKMS tạo động không. Xem gói nguồn/quy trình tạo liên quan.

Không có kết quả sở hữu không phải kết luận độc hại. Ghi đường module, kernel, truy vấn, lỗi và những giả thuyết còn cần kiểm tra.

### Bài 10

Module có thể hỗ trợ nhiều biến thể hoặc chế độ. Metadata không phải danh sách tệp đã tải cho đúng thiết bị trong phiên hiện tại.

Đọc log có ngữ cảnh, mã thiết bị và tài liệu driver. Dùng nguồn phân phối/nhà cung cấp phù hợp khi lập kế hoạch sửa; tải hàng loạt không xác định được tệp cần và có thể đưa vào dữ liệu không rõ nguồn.

### Bài 11

Thiết bị có ít nhất một interface được tiếp nhận. Cần ghi cụ thể chức năng nào đang hoạt động và interface nào chưa có binding.

Tên driver âm thanh không tự giải thích sự cố điều khiển. Đọc đúng interface và log liên quan.

### Bài 12

Guest đang dùng card mạng ảo được nền tảng cung cấp. Kết nối qua host không đồng nghĩa guest trực tiếp điều khiển radio Wi-Fi thật.

Bài có thể khảo sát card ảo trong guest hoặc dùng dữ liệu của host trong một công việc có quyền truy cập phù hợp. Không cài driver host vào guest theo tên máy vật lý.

### Bài 13

Ca A thuộc việc chấp nhận mã module; ca B đã qua bước đó và lỗi ở chuỗi yêu cầu firmware/khởi tạo.

MOK không tạo blob. Blob cũng không bổ sung chữ ký tin cậy cho một module bị từ chối. Cần xử lý đúng bước theo bằng chứng, không hạ chính sách để thử.

### Bài 14

Chưa thể khẳng định driver không liên quan vì thiết bị có thể khởi tạo rồi lỗi ở chức năng cụ thể. Tuy nhiên, đã có bằng chứng các bước nhận diện, binding và khởi tạo ban đầu.

Xem quyền truy cập, thư viện, dịch vụ, cấu hình và log lúc thao tác chức năng. Kết luận phù hợp: “Thiết bị đã được nhận và driver đã gắn; log ban đầu cho thấy khởi tạo hoàn tất. Chức năng ứng dụng chưa đạt, nguyên nhân chưa xác định.”

## 20. Mẫu phiếu khảo sát

~~~text
Ngữ cảnh:
- Máy vật lý / VM / container:
- Thời điểm và kernel:
- Kiến trúc:
- Quyền/nguồn dữ liệu bị giới hạn:

Thiết bị:
- Bus và địa chỉ/vị trí:
- Vendor/device hoặc vendor/product ID:
- Chức năng đang khảo sát:
- Trong VM: thiết bị guest thực sự nhìn thấy:

Driver:
- Driver đang gắn và nguồn bằng chứng:
- Module ứng viên:
- Module loadable / built-in / chưa xác định:
- Tệp module hoặc kết quả modinfo:
- Kernel mà metadata được tra cứu:
- Gói/quy trình tạo module:

Firmware:
- Tên/mẫu từ metadata:
- Yêu cầu thực tế trong log:
- Dòng lỗi, fallback và kết quả cuối:
- Tệp thực/đường liên kết đã kiểm tra:
- Gói/quy trình cung cấp:
- Thông tin runtime đọc được:
- Những điều chưa có bằng chứng:

Lớp người dùng:
- Thư viện/dịch vụ/công cụ liên quan:
- Chức năng đã kiểm tra:
- Kết quả và giới hạn:

Kết luận:
- Đã xác nhận:
- Giả thuyết:
- Chưa kiểm tra:
- Bước đọc tiếp:
- Thay đổi hệ thống đã thực hiện: không
~~~

Một ví dụ kết luận chỉ đọc:

> Đã xác nhận thiết bị PCI với mã được ghi trong phiếu và driver đang gắn. Metadata module cho kernel hiện tại đã đọc được; chưa có bằng chứng log xác định tệp firmware thực dùng. Gói module được truy ra, còn nguồn firmware cần điều tra thêm. Không cài/gỡ hoặc cập nhật thành phần nào.

Một kết luận khác:

> Module ngoài cây chưa có bản xây cho kernel đang chạy. Chưa có bằng chứng rằng firmware là nguyên nhân chính. Bước tiếp theo là đọc log xây và quy trình gói của đúng kernel; chưa thay đổi hệ thống.

Không cần ép phiếu có câu trả lời ở mọi ô. Một ô “chưa xác định” kèm lý do cụ thể hữu ích hơn một tên gói được điền theo phỏng đoán.

## 21. Tự kiểm tra trước khi kết thúc

- Tôi phân biệt được driver chạy trong kernel, firmware và đơn vị phân phối là gói.
- Tôi không dùng sự hiện diện của thiết bị trên bus làm bằng chứng chức năng hoàn chỉnh.
- Tôi không nhầm driver đang dùng với danh sách module ứng viên.
- Tôi biết built-in không xuất hiện như module loadable trong `lsmod`.
- Tôi hiểu `modinfo -F firmware` là metadata, không phải log nạp.
- Tôi đọc fallback và kết quả cuối trước khi kết luận từ một dòng lỗi firmware.
- Tôi phân biệt cập nhật blob trên đĩa với flash firmware thiết bị hoặc UEFI.
- Tôi biết gói đã cài, module đã xây và module được kernel chấp nhận là các mốc riêng.
- Tôi ghi các giới hạn về VM, container, quyền đọc và dữ liệu gói.
- Tôi có bước điều tra tiếp theo dựa trên bằng chứng mà chưa cần cài thử ngẫu nhiên.

Các lệnh nên đọc thêm theo phiên bản cài trên máy là `man lspci`, `man lsusb`, `man modinfo`, `man dpkg-query`, `man apt-cache` và, khi dùng thiết bị mạng, `man ethtool`. Tên công cụ không thay thế câu hỏi cần trả lời; hãy chọn nguồn dữ liệu đúng cho từng lớp của thiết bị.
