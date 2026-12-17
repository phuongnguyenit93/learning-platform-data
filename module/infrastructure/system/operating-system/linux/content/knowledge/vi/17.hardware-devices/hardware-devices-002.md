# Liệt kê thiết bị PCI, USB và block bằng lspci, lsusb, lsblk

Khi Ubuntu không dùng được một thiết bị, câu hỏi đầu tiên thường là: “Hệ điều hành đã nhìn thấy nó chưa?” Muốn trả lời, cần chọn đúng lớp quan sát. Một bộ điều khiển USB có thể xuất hiện trong danh sách PCI, ổ lưu trữ gắn qua USB có thể xuất hiện trong danh sách USB, còn phân vùng của ổ đó xuất hiện trong danh sách block. Ba kết quả cùng liên quan một đường kết nối nhưng không mô tả cùng một đối tượng.

Bài học này hướng dẫn dùng `lspci`, `lsusb` và `lsblk` để kiểm kê và chẩn đoán ban đầu trên máy trạm hoặc máy chủ Ubuntu. Mục tiêu là đọc đúng định danh, nhận biết quan hệ giữa các lớp và ghi lại bằng chứng đủ rõ để chọn bước kiểm tra tiếp theo.

## Mục tiêu và điều kiện

Sau bài học, bạn cần:

- Chọn đúng công cụ cho thiết bị PCI, USB hoặc block.
- Đọc địa chỉ PCI, mã hãng/thiết bị, driver đang gắn và các module được liệt kê.
- Đọc số bus, số device, mã USB và cây kết nối USB.
- Phân biệt thiết bị block, phân vùng, lớp ánh xạ, hệ thống tệp và điểm gắn.
- Đối chiếu nhiều đầu ra mà không nhầm số dòng với số phần cứng vật lý.
- Thu thập thông tin bằng thao tác chỉ đọc, phù hợp cho báo cáo hỗ trợ kỹ thuật.

Các lệnh trong bài dùng để quan sát. Bài không yêu cầu phân vùng, định dạng, gắn hệ thống tệp, ghi lên ổ đĩa, tháo driver hoặc reset thiết bị. Tên như `/dev/sdb`, địa chỉ PCI và mã USB trong ví dụ phải được thay bằng đối tượng thực tế đã quan sát trên máy của bạn; chúng không xác định sẵn một thiết bị có thể thao tác.

Các đầu ra minh họa được rút gọn. Khi dùng tên `Example` hoặc mã giả định, đó là dữ liệu học tập, không phải ảnh chụp của một mẫu máy hoặc danh sách phần cứng bắt buộc của Ubuntu.

## 1. Ba công cụ, ba góc nhìn

| Công cụ | Góc nhìn chính | Ví dụ đối tượng | Không nên dùng để kết luận |
|---|---|---|---|
| `lspci` | Bus PCI và các function PCI/PCIe | Bộ điều khiển USB, GPU, NIC, bộ điều khiển lưu trữ | Mỗi dòng là một card rời hoặc một ổ đĩa |
| `lsusb` | Bus và thiết bị USB | Hub, webcam, bàn phím, bridge lưu trữ USB | Mọi thiết bị USB đều phải có node block |
| `lsblk` | Thiết bị block và quan hệ phụ thuộc | Ổ/namespace, phân vùng, logical volume, loop | Mỗi dòng là một ổ vật lý riêng |

Ba công cụ bổ sung nhau. Một USB Ethernet adapter có thể được thấy qua `lsusb` mà không xuất hiện trong `lsblk`, vì chức năng của nó là mạng. Một ổ SATA có thể hiện trong `lsblk`, còn `lspci` hiện bộ điều khiển SATA phục vụ nó. Một máy ảo có thể hiện thiết bị do hypervisor cung cấp, không phải toàn bộ phần cứng của host.

Hãy hình dung hai đường đi phổ biến:

```text
Đường USB storage:
  Bộ điều khiển PCI USB       -> lspci
    Root hub / hub / USB bridge -> lsusb
      Thiết bị block và phân vùng -> lsblk

Đường NVMe gắn qua PCIe:
  Function bộ điều khiển NVMe -> lspci
    Namespace block          -> lsblk
      Phân vùng / lớp ánh xạ -> lsblk
```

Sơ đồ diễn tả các lớp quan sát, không khẳng định quan hệ luôn là một-một. Một bộ điều khiển có thể phục vụ nhiều thiết bị; một thiết bị có thể cung cấp nhiều chức năng hoặc nhiều đối tượng block.

Câu hỏi nên được viết cụ thể: “Có thấy function USB controller không?”, “USB bridge đã được liệt kê chưa?” hoặc “Đã có block node cho vùng lưu trữ chưa?”. Câu “máy đã nhận ổ” quá rộng, dễ khiến hai người đang nói về hai lớp khác nhau mà không nhận ra.

## 2. Chuẩn bị công cụ và ghi nhận môi trường

Trên Ubuntu, `lspci` thuộc bộ PCI Utilities, thường được đóng gói dưới tên `pciutils`; `lsusb` thuộc `usbutils`; `lsblk` thuộc `util-linux`. Một bản Ubuntu tối giản hoặc container có thể không cài đủ chúng.

Kiểm tra từng lệnh:

```bash
command -v lspci
command -v lsusb
command -v lsblk
```

Nếu một lệnh không được tìm thấy, phân biệt “thiếu công cụ” với “không có thiết bị”. Đầu ra của shell báo không tìm thấy lệnh không cung cấp bằng chứng nào về phần cứng.

Khi được phép cài thêm công cụ trên máy thực hành, có thể cài các gói còn thiếu theo quy trình APT của máy. Ví dụ cho hai công cụ PCI và USB:

```bash
sudo apt install pciutils usbutils
```

Đây là thao tác thay đổi gói, không thuộc phần kiểm kê chỉ đọc. Không cần cài lại nếu công cụ đã có, và không cần thực hiện bước này để phân tích các đầu ra mẫu trong bài.

Ghi phiên bản để người khác diễn giải đúng tùy chọn:

```bash
uname -r
lspci --version
lsusb --version
lsblk --version
```

Bắt đầu liệt kê bằng tài khoản hiện tại. Các lệnh cơ bản thường cung cấp nhiều thông tin mà không cần `sudo`. Nếu một phần chi tiết bị giới hạn quyền, ghi đúng thông báo và phạm vi thiếu thay vì tự coi thiết bị không tồn tại.

Ghi thêm bối cảnh máy vật lý, máy ảo, container hoặc môi trường khác. Một container có thể thấy một phần cây sysfs nhưng không có đầy đủ node `/dev`; máy ảo chỉ thấy những thiết bị được cung cấp cho guest. Kết quả quan sát trong đó phải được gắn với chính môi trường đó.

## 3. Liệt kê PCI bằng lspci

Bắt đầu bằng:

```bash
lspci
```

Để giữ cả tên dễ đọc và mã định danh, đồng thời luôn hiển thị domain:

```bash
lspci -Dnn
```

Các lựa chọn cơ bản:

| Lựa chọn | Mục đích |
|---|---|
| `-D` | Luôn in domain PCI |
| `-nn` | In tên cùng mã vendor/device |
| `-n` | Ưu tiên mã số thay cho tên tra cứu |
| `-k` | Hiển thị driver và thông tin module liên quan |
| `-s địa_chỉ` | Chọn function theo địa chỉ PCI |
| `-t` | Xem cây bus/bridge PCI |

Cú pháp và các chế độ này được mô tả trong [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html).

### Đọc một dòng PCI

Ví dụ giả định:

```text
0000:03:00.0 Ethernet controller [0200]: Example Vendor Example NIC [aaaa:1001] (rev 01)
```

Tách các phần:

| Phần | Cách đọc |
|---|---|
| `0000:03:00.0` | Địa chỉ function PCI trong hệ thống hiện tại |
| `Ethernet controller` | Lớp chức năng được trình bày bằng tên |
| `[0200]` | Mã lớp hiển thị trong ví dụ |
| `Example Vendor Example NIC` | Tên được công cụ trình bày |
| `[aaaa:1001]` | Vendor ID và Device ID, không phải serial |
| `rev 01` | Revision được thiết bị báo |

Nếu tên không đầy đủ nhưng vẫn có mã số, giữ lại mã. Việc thiếu tên tra cứu không đồng nghĩa phần cứng chưa được kernel phát hiện. Ngược lại, có tên đầy đủ cũng chưa chứng minh chức năng mạng, đồ họa hoặc lưu trữ đã hoạt động đúng.

Mã `vendor:device` xác định loại thiết bị trong không gian PCI, không phân biệt duy nhất hai chiếc cùng loại. Muốn theo dõi một đối tượng cụ thể trong một lần khảo sát, kết hợp địa chỉ, môi trường, thời điểm và các dữ kiện cần thiết khác.

### Địa chỉ domain:bus:device.function

Với `0000:03:00.0`:

```text
0000 : 03 : 00 . 0
domain bus device function
```

Các trường địa chỉ PCI dùng hệ thập lục phân. `device` trong địa chỉ là một trường định tuyến PCI, không có nghĩa “chiếc phần cứng thứ 0 trong thùng máy”. Địa chỉ cũng không phải nhãn cổng mà người vận hành nhìn thấy trên vỏ.

Kernel mô tả các function theo địa chỉ như vậy trong cây thiết bị PCI. Có thể đối chiếu nguyên tắc này trong [tài liệu sysfs cho PCI](https://docs.kernel.org/PCI/sysfs-pci.html).

Khi trao đổi với người khác, dùng địa chỉ đầy đủ giúp giảm nhầm lẫn trên máy có nhiều domain. Không dùng địa chỉ của ví dụ làm lệnh lọc rồi kết luận máy thiếu NIC nếu nó không cho kết quả.

Địa chỉ có ích trong ảnh chụp hiện tại nhưng có thể thay đổi theo bố cục, firmware, cấu hình ảo hóa hoặc các thay đổi thiết bị. Nó không thay serial hay mã tài sản khi quản lý vòng đời phần cứng.

### Một thiết bị vật lý có thể có nhiều function

Ví dụ một card có các function:

```text
0000:04:00.0 ...
0000:04:00.1 ...
```

Không cộng hai dòng thành hai card nếu chưa kiểm tra cấu trúc. Ngoài function thông thường, SR-IOV còn có thể làm một thiết bị vật lý cung cấp các Virtual Function với địa chỉ riêng. [Tài liệu kernel về SR-IOV](https://docs.kernel.org/PCI/pci-iov-howto.html).

Ở chiều ngược lại, một controller lưu trữ có thể phục vụ nhiều ổ. Do đó, số dòng PCI không phải số ổ và cũng không tự suy ra số cổng mạng vật lý. Nếu mục tiêu là kiểm kê tài sản, cần một lớp đối chiếu với phần cứng hoặc dữ liệu quản lý phù hợp.

## 4. Đọc driver PCI mà không nhầm với module ứng viên

Lệnh thường dùng cho chẩn đoán ban đầu:

```bash
lspci -Dnnk
```

Sau khi lấy địa chỉ thực tế, thu hẹp một function, ví dụ:

```bash
lspci -Dnnk -s 0000:00:14.0
```

Đầu ra minh họa của một USB controller:

```text
0000:00:14.0 USB controller [0c03]: Example Vendor USB Controller [aaaa:2001]
        Kernel driver in use: xhci_hcd
        Kernel modules: xhci_pci
```

Hai dòng cuối cần đọc riêng:

- `Kernel driver in use` cho biết driver đang gắn với function được liệt kê.
- `Kernel modules` liệt kê thông tin module có khả năng xử lý thiết bị theo dữ liệu mà công cụ tra được; nó không khẳng định mọi module đó đều đang được nạp hoặc đang dùng cho function này.

Driver và module là hai khái niệm liên quan nhưng tên không bắt buộc giống nhau. Ví dụ `xhci_hcd` và `xhci_pci` không phải vì khác tên mà tạo thành bằng chứng lỗi. Ý nghĩa `-k` được nêu trong [lspci(8)](https://man7.org/linux/man-pages/man8/lspci.8.html).

### Những giới hạn của kết quả

Có `Kernel driver in use` nghĩa là đã có bằng chứng về gắn driver ở lớp đó. Nó chưa chứng minh:

- Thiết bị ngoại vi phía sau controller đã xuất hiện.
- Firmware hoặc các phần khởi tạo liên quan đều hoàn tất.
- Ứng dụng đang dùng đúng đối tượng.
- Thiết bị không có lỗi khi chạy công việc.

Nếu không thấy dòng driver, không lập tức kết luận “phải tải driver từ Internet”. Cần biết function là gì, kết quả có bị giới hạn quyền hay không, môi trường có dùng passthrough không và thiết bị có đang được dành cho một cơ chế khác không.

Một function được gắn với driver phục vụ ảo hóa có thể đang được quản lý đúng theo kiến trúc máy. Đừng đổi binding chỉ để đầu ra trông giống ví dụ của bài.

### Dùng cây PCI để tìm quan hệ

```bash
lspci -t
```

Cây giúp nhận ra các bridge và bus downstream. Nó có ích khi hai function nằm sau cùng một nhánh hoặc khi cần mô tả vị trí logic. Tuy nhiên, cây không tự tạo bản đồ chính xác từ địa chỉ tới nhãn khe/cổng trên chassis; cần dữ liệu nền tảng để làm bước đó.

Không cần tăng mọi mức chi tiết để hoàn thành kiểm kê. Đặc biệt, các chế độ dump toàn bộ PCI configuration space như `-xxx` hoặc `-xxxx` không thuộc bài thực hành này; tài liệu công cụ có lưu ý về việc đọc các vùng mà một số thiết bị xử lý không tốt. [Lưu ý về configuration space của lspci](https://man7.org/linux/man-pages/man8/lspci.8.html).

Nếu nhóm hỗ trợ chuyên sâu cần dữ liệu bổ sung, thu theo hướng dẫn cụ thể cho thiết bị và môi trường. Một bản kiểm kê thông thường không cần dump thanh ghi hoặc đổi phương thức truy cập phần cứng.

## 5. Liệt kê USB bằng lsusb

Chạy:

```bash
lsusb
```

Ví dụ giả định:

```text
Bus 002 Device 004: ID abcd:1200 Example USB Storage Bridge
```

Dòng này mô tả một thiết bị đang được liệt kê trên bus USB:

| Trường | Ý nghĩa |
|---|---|
| `Bus 002` | Số bus USB trong ảnh chụp hiện tại |
| `Device 004` | Địa chỉ thiết bị trên bus đó |
| `ID abcd:1200` | Vendor ID và Product ID của USB |
| Phần tên | Tên do công cụ trình bày, không phải định danh duy nhất của một chiếc |

Để chọn đúng bus/device đang quan sát:

```bash
lsusb -s 002:004
```

Để chọn theo mã USB:

```bash
lsusb -d abcd:1200
```

`-s` của `lsusb` dùng số bus/device hệ thập phân; `-d` dùng vendor/product hệ thập lục phân. Đây là quy tắc của công cụ USB, không phải cách đọc địa chỉ PCI. [lsusb(8)](https://man7.org/linux/man-pages/man8/lsusb.8.html).

Nếu có hai thiết bị cùng loại, lọc bằng `vendor:product` có thể trả về cả hai. Không lấy dòng đầu làm thiết bị mục tiêu mà chưa đối chiếu thêm.

### Số Device không phải số cổng

`Device 004` không có nghĩa thiết bị được cắm ở cổng vật lý thứ tư. Đó là địa chỉ thiết bị trong lần liệt kê hiện tại. Sau khi tháo/cắm lại, reset hoặc thay đổi quá trình khởi tạo, không nên giả định cặp bus/device giữ nguyên.

Các trường `busnum` và `devnum` được kernel phân biệt rõ là số bus và địa chỉ trên bus. [Giao diện sysfs USB của kernel](https://docs.kernel.org/admin-guide/abi-stable.html#sys-bus-usb-devices-busnum).

Tên cổng ngoài vỏ máy cũng không được suy trực tiếp từ `Device`. Muốn hiểu nhánh kết nối, xem cây USB và đối chiếu đường thiết bị. Muốn định vị ổ cắm cụ thể trên chassis, cần quan sát hoặc tài liệu phần cứng phù hợp.

### Mã PCI và mã USB không cùng không gian định danh

Hai chuỗi đều có dạng `hhhh:hhhh` không có nghĩa chúng chỉ cùng một đối tượng. Trong `lspci`, đó thường là vendor/device PCI; trong `lsusb` là vendor/product USB.

Khi ghi báo cáo, nêu tên công cụ bên cạnh mã. Một phiếu chỉ ghi “ID abcd:1200” thiếu bối cảnh, nhất là khi đang đối chiếu controller và thiết bị ngoại vi phía sau nó.

Thiết bị lưu trữ gắn qua bridge USB còn có thể báo tên hoặc ID của bridge, khác hãng/mẫu ổ bên trong. Đừng diễn giải tên USB bridge thành bằng chứng chắc chắn về model hoặc tình trạng của toàn bộ bộ lưu trữ.

## 6. Xem cây USB bằng lsusb -t

```bash
lsusb -t
```

Ví dụ giả định, rút gọn:

```text
/:  Bus 002.Port 001: Dev 1, Class=root_hub, Driver=xhci_hcd/4p, 5000M
    |__ Port 2: Dev 4, If 0, Class=Mass Storage, Driver=uas, 5000M
```

Đọc từng lớp:

- Dòng `root_hub` là gốc nhánh USB mà hệ thống trình bày.
- `Port 2` cho biết nhánh downstream trong cây này.
- `Dev 4` liên hệ với số device trên bus `002` ở ảnh chụp tương ứng.
- `If 0` là interface của thiết bị USB.
- `Driver=uas` cho biết driver gắn với interface trong ví dụ.
- `5000M` mô tả tốc độ liên kết được trình bày, không phải kết quả đo sao chép tệp.

USB có cấu trúc cây gồm host, hub và thiết bị ngoại vi. Một thiết bị có thể có nhiều interface, và driver USB thường gắn ở mức interface. Vì vậy nhiều dòng interface cùng `Dev` không có nghĩa nhiều thiết bị vật lý. [Mô hình USB phía host trong tài liệu kernel](https://docs.kernel.org/driver-api/usb/usb.html).

### Đừng đếm root hub thành các controller PCI độc lập

Một controller xHCI có thể phục vụ các nhánh USB được trình bày thành nhiều root hub/bus. Vì thế không lấy số dòng `root_hub` của `lsusb` hoặc `lsusb -t` làm số chip controller PCI.

Cũng không cộng mọi dòng của cây để ra số thiết bị người dùng đã cắm. Hub, interface và thiết bị bên trong máy đều có thể xuất hiện. Webcam, Bluetooth hoặc đầu đọc thẻ tích hợp có thể dùng USB dù người dùng không cắm vật gì vào cổng ngoài.

Nếu mục tiêu là “kiểm tra USB vừa cắm”, phải có ảnh chụp trước/sau hoặc định danh mục tiêu phù hợp. Danh sách dài hơn dự đoán chưa phải dấu hiệu bất thường.

### Tốc độ liên kết không phải thông lượng công việc

Kernel có thuộc tính tốc độ kết nối USB theo Mbit/giây. Các giá trị như `480M` và `5000M` trong cây giúp nhận biết đường kết nối đang được trình bày ở mức tốc độ nào. [Thuộc tính speed của USB](https://docs.kernel.org/admin-guide/abi-stable.html#sys-bus-usb-devices-speed).

Từ đó, không suy ra rằng:

- `5000M` tương đương ứng dụng sẽ đọc được `5000 MB/s`.
- Thiết bị ở nhánh `480M` chắc chắn hỏng.
- Đổi cáp chắc chắn giải quyết mọi trường hợp tốc độ thấp.
- Hình dạng đầu cắm USB-C tự xác nhận phiên bản giao thức và tốc độ của toàn đường đi.

Thông lượng còn phụ thuộc công việc, giao thức, thiết bị lưu trữ, hub và tài nguyên dùng chung. Nếu kỳ vọng một kết nối nhanh hơn nhưng cây báo mức thấp hơn, đây là bằng chứng để kiểm tra khả năng thiết bị, cổng, hub và cáp; nó chưa xác định duy nhất nguyên nhân.

Bài kiểm kê không cần chạy benchmark. Ghi kết quả liên kết và điều kiện kết nối đủ rõ để một phép đo riêng sau đó có thể được thiết kế đúng.

### Chi tiết USB chỉ khi cần

Sau khi chọn đúng thiết bị, có thể xem chi tiết:

```bash
lsusb -v -s 002:004
```

Chế độ chi tiết hiển thị descriptor và có thể báo thiếu quyền đọc một phần thông tin. Không cần chạy chi tiết cho mọi thiết bị nếu câu hỏi chỉ là thiết bị có xuất hiện hay không. Cú pháp và phạm vi descriptor được mô tả trong [lsusb(8)](https://man7.org/linux/man-pages/man8/lsusb.8.html).

Nếu đầu ra có serial, chuỗi mô tả riêng hoặc dữ liệu định danh máy, chỉ chia sẻ phần cần cho mục tiêu hỗ trợ. Đừng đưa cả bản dump dài vào báo cáo mà không chỉ ra dòng liên quan.

## 7. Liệt kê block bằng lsblk

Chạy:

```bash
lsblk
```

`lsblk` thu thập thông tin từ sysfs và cơ sở dữ liệu udev. Đầu ra mặc định có thể thay đổi theo phiên bản, nên khi hướng dẫn hoặc lưu báo cáo cần ổn định, chọn cột rõ ràng. [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Một điểm bắt đầu ít cột:

```bash
lsblk -o NAME,TYPE,SIZE
```

Thêm vận chuyển và điểm gắn khi các cột được hỗ trợ:

```bash
lsblk -o NAME,TYPE,SIZE,TRAN,RM,RO,MOUNTPOINTS
```

Nếu báo không biết tên cột, xem:

```bash
lsblk --help
```

Dùng danh sách cột mà phiên bản hiện tại cung cấp. Nếu chỉ có `MOUNTPOINT`, có thể dùng cột đó nhưng cần ghi giới hạn nó chỉ biểu diễn một điểm gắn, thay vì xem nó tương đương hoàn toàn với `MOUNTPOINTS`. Không cần nâng cấp hệ điều hành chỉ để có đầu ra giống bài.

### Các cột thường dùng

| Cột | Cách sử dụng trong kiểm kê |
|---|---|
| `NAME` | Tên node/đối tượng block; thường kèm cây |
| `KNAME` | Tên kernel nếu cần đối chiếu |
| `TYPE` | Loại đối tượng, như `disk`, `part`, `lvm`, `crypt`, `loop` |
| `SIZE` | Dung lượng đối tượng, không phải dung lượng trống |
| `MAJ:MIN` | Cặp số major/minor của node, không phải serial |
| `TRAN` | Thông tin transport được báo khi có |
| `RM` | Cờ removable được hệ thống báo |
| `RO` | Cờ chỉ đọc của thiết bị block |
| `FSTYPE` | Loại nội dung/hệ thống tệp nhận diện được, nếu có |
| `MOUNTPOINTS` | Các điểm gắn liên quan quan sát được |
| `MODEL` | Chuỗi model khi lớp thiết bị cung cấp |

Không cần dùng mọi cột cùng lúc. Một bảng quá rộng dễ bị cắt trong terminal và khiến người đọc bỏ sót cột quan trọng. Có thể lấy hai góc nhìn với nhóm cột nhỏ rồi đối chiếu cùng tên node và thời điểm.

Ví dụ:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,TRAN
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS
```

Những đầu ra này vẫn là ảnh chụp hiện tại. Nếu thiết bị bị tháo giữa hai lệnh, cần ghi việc đó, không ghép hai ảnh như cùng một trạng thái nguyên tử.

## 8. Đọc cây block từ ngoài vào trong

Ví dụ giả định:

```text
NAME             TYPE   SIZE MOUNTPOINTS
sda              disk 238.5G
├─sda1           part   512M /boot/efi
└─sda2           part   238G
  └─vgdemo-root  lvm     80G /
sdb              disk  57.3G
└─sdb1           part  57.3G /media/learner/LAB
loop0            loop   64M /snap/example/1
```

Đọc theo quan hệ:

- `sda` là thiết bị block loại `disk` trong ví dụ.
- `sda1` và `sda2` là các phân vùng trên `sda`.
- `vgdemo-root` là một lớp logical volume, được trình bày dưới nhánh nền tương ứng.
- `sdb` và `sdb1` là một thiết bị và phân vùng của nó.
- `loop0` là loop device, trong ví dụ dùng cho một ảnh được gắn dưới `/snap`.

Không cộng `238.5G + 512M + 238G + 80G` để tính tổng lưu trữ. Các hàng này biểu diễn các lớp chồng lên cùng tài nguyên. Với LVM, RAID hoặc multipath, quan hệ còn có thể nhiều-nhiều và một đối tượng có thể được lặp trong cây. [Quan hệ thiết bị trong lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Mục tiêu của cây là biểu diễn phụ thuộc, không phải hóa đơn cộng dồn dung lượng. Nếu cần tổng dung lượng cho một báo cáo, phải xác định rõ đang tính dung lượng vật lý, dung lượng được trình bày cho hệ điều hành, dung lượng logic hay dung lượng hệ thống tệp.

### Dung lượng SIZE và phần trống là hai câu hỏi

`SIZE` của `sdb1` bằng `57.3G` không cho biết phân vùng còn trống bao nhiêu. Một hệ thống tệp có thể đã chứa dữ liệu, có phần dành riêng hoặc chưa được gắn.

Đơn vị hiển thị dễ đọc của `lsblk` dùng lũy thừa 1024; muốn đối chiếu bằng byte có thể dùng:

```bash
lsblk -b -o NAME,TYPE,SIZE
```

Không lấy khác biệt giữa dung lượng quảng bá và số `G` hiển thị để kết luận thiếu ổ hoặc hỏng dữ liệu mà chưa kiểm tra đơn vị và cấp đối tượng đang so sánh.

### MOUNTPOINTS không phải giấy phép thao tác

Nếu cột điểm gắn trống, chỉ có thể nói không thấy điểm gắn tương ứng trong góc nhìn hiện tại. Không được suy ra “ổ trống”, “không có dữ liệu” hoặc “có thể định dạng”.

Một đối tượng có thể là lớp nền cho mã hóa/LVM, dùng trực tiếp bởi phần mềm, hoặc có điểm gắn trong một mount namespace khác. Nếu là swap, đầu ra cũng có thể biểu diễn vai trò khác với một đường dẫn thư mục thông thường.

`RO=0` tương tự chỉ phản ánh cờ ở lớp block được báo; nó không xác nhận thiết bị thuộc quyền bạn, không chứa dữ liệu quan trọng hoặc mọi tầng đều cho phép ghi. Bài này chỉ thu thập thông tin để nhận diện.

### Các tên thường gặp không xác nhận duy nhất loại phần cứng

| Dạng tên | Cách hiểu ban đầu |
|---|---|
| `sda`, `sdb` | Node dùng kiểu đặt tên SCSI; có thể thuộc nhiều đường kết nối |
| `sda1` | Phân vùng trên node `sda` |
| `nvme0n1` | Đối tượng block namespace NVMe |
| `nvme0n1p1` | Phân vùng trên namespace đó |
| `vda` | Thường gặp với thiết bị block virtio trong máy ảo |
| `mmcblk0`, `mmcblk0p1` | Node và phân vùng ở lớp MMC |
| `dm-0` hoặc tên ánh xạ | Lớp device mapper, cần đọc `TYPE` và quan hệ |
| `loop0` | Loop device, không phải một ổ vật lý mới |
| `sr0` | Thường gặp với thiết bị quang ở lớp block |

Đây là gợi ý đọc cấu trúc, không phải thuật toán phát hiện chắc chắn phần cứng. Danh sách node và số thiết bị Linux được mô tả trong [tài liệu allocated devices của kernel](https://docs.kernel.org/admin-guide/devices.html).

Tên `/dev/sdb` có thể đổi sau khi bố cục hoặc thứ tự phát hiện thay đổi. Đừng dùng ý nghĩa “ổ USB của hôm qua” gắn cố định vào chữ `b`. Ngay trước một thao tác thuộc bài khác, vẫn phải xác minh lại mục tiêu bằng nhiều thuộc tính phù hợp.

### disk không đồng nghĩa một ổ vật lý trong chassis

Thiết bị RAID phần cứng có thể trình bày một volume logic dưới dạng `disk`. Máy ảo có thể trình bày ổ ảo. NVMe có khái niệm namespace và có thể có nhiều đường tới cùng namespace.

Tài liệu kernel về NVMe multipath nêu việc các đường có cùng định danh namespace có thể được hợp nhất thành một thiết bị block. Điều này tiếp tục cho thấy không nên lấy số block node làm số ổ vật lý. [Linux NVMe multipath](https://docs.kernel.org/admin-guide/nvme-multipath.html).

Nếu nhiệm vụ chỉ yêu cầu “liệt kê thiết bị block hệ điều hành đang thấy”, hãy báo đúng phạm vi đó. Nếu nhiệm vụ yêu cầu “đếm ổ vật lý”, cần thêm thông tin từ nền tảng lưu trữ hoặc quản lý phần cứng.

## 9. Chọn cột và lọc mà không làm mất bối cảnh

Trong kiểm kê thủ công, nên quan sát toàn cảnh một lần rồi mới thu hẹp đối tượng. Nếu lọc ngay bằng tên hãng hoặc một chữ quen thuộc, có thể bỏ qua một thiết bị mà cơ sở dữ liệu tên chưa nhận ra.

### Với PCI

```bash
lspci -Dnn
```

Sau khi xác định đúng địa chỉ:

```bash
lspci -Dnnk -s 0000:03:00.0
```

Lọc địa chỉ giúp giữ bản ghi đầy đủ của một function. Một phép lọc văn bản đơn giản chỉ giữ dòng có chữ “Ethernet” có thể làm mất các dòng driver phía dưới. Trong báo cáo, ưu tiên nhóm thông tin của đúng đối tượng.

Đừng đặt các địa chỉ chưa quan sát được vào một vòng lặp rồi coi những lần lọc rỗng là danh sách phần cứng bị thiếu. Địa chỉ phụ thuộc máy hiện tại.

### Với USB

```bash
lsusb
lsusb -t
```

Sau đó chọn theo bus/device hoặc vendor/product như đã học. Lưu rằng một bộ lọc theo loại thiết bị có thể khớp nhiều chiếc. Với ảnh chụp trước/sau, ghi thời điểm; số device có thể được cấp lại giữa các lần.

Nếu muốn tìm thiết bị cắm ngoài, không bỏ các hub trước khi hiểu cây. Hub có thể là mắt xích cần biết khi đánh giá đường kết nối.

### Với block

Để xem đường dẫn node đầy đủ:

```bash
lsblk -p -o NAME,TYPE,SIZE,TRAN,MOUNTPOINTS
```

`-p` giúp hiện dạng `/dev/...`. Nó chỉ thay cách hiển thị đường dẫn, không biến tên đó thành định danh bền vững.

Để tập trung vào một node đã xác minh, ví dụ:

```bash
lsblk -o NAME,TYPE,SIZE,TRAN,FSTYPE,MOUNTPOINTS /dev/sdb
```

Có thể xem ít quan hệ hơn với:

```bash
lsblk -d -o NAME,TYPE,SIZE,MODEL,TRAN
```

`-d` ẩn quan hệ phụ thuộc trong đầu ra; nó không phải bộ lọc “chỉ ổ vật lý”. Không dùng bảng rút gọn đó làm căn cứ duy nhất trước khi tác động lên storage, vì các lớp đang sử dụng thiết bị có thể không còn được trình bày.

Nếu máy có nhiều loop device do các ảnh ứng dụng, vẫn ghi nhận chúng đúng loại. Có thể giảm nhiễu trong một góc nhìn có chủ đích, nhưng báo cáo phải nêu bộ lọc đã dùng. Một danh sách đã lọc không được gắn nhãn “toàn bộ thiết bị” mà không nêu giới hạn.

### Không tự động hóa bằng cách cắt các cột mặc định

Tên model có khoảng trắng, điểm gắn có thể dài, cây có ký tự vẽ và một ô có thể có nhiều dòng. Vì thế tách dòng mặc định bằng “cột thứ ba/thứ tư” là cách dễ sai.

Nếu cần định dạng cho chương trình, dùng chế độ được công cụ hỗ trợ:

```bash
lspci -Dnn -vmm
lsblk --json --output NAME,TYPE,SIZE,TRAN,MOUNTPOINTS
```

Với `lspci`, dùng định dạng machine-readable thay cho giả định bố cục văn bản thông thường. Với `lsblk`, chỉ định cột rõ ràng; khi có `NAME`, JSON có thể giữ quan hệ con thay vì một danh sách phẳng. [Đầu ra machine-readable của lspci](https://man7.org/linux/man-pages/man8/lspci.8.html), [đầu ra JSON của lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Nếu chỉ kiểm kê một lần bằng mắt, không bắt buộc dùng JSON. Nếu viết bộ thu thập dùng chung, phải kiểm tra phiên bản, kiểu dữ liệu, trường vắng và các quan hệ lặp. `SIZE` dạng dễ đọc cũng không phải con số byte thích hợp để cộng; khi cần byte, yêu cầu rõ tùy chọn tương ứng.

Không coi `lsusb` trên mọi Ubuntu đều có một chế độ JSON giống nhau. Dùng giao diện mà bản cài đặt thực sự hỗ trợ; trong bài này, danh sách và cây USB là các đầu ra để quan sát, đối chiếu và lưu ngữ cảnh.

## 10. Nối bằng chứng: từ một block node tới USB controller

Giả sử mục tiêu là nhận diện một bộ lưu trữ USB đã có sẵn trên máy. Tên node trong ví dụ là `sdb`, nhưng bạn phải chọn node từ đầu ra thực tế.

### Bước 1: tìm ứng viên ở lớp block

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,TRAN
```

Ví dụ rút gọn:

```text
NAME   TYPE  SIZE MODEL          TRAN
sda    disk  240G Internal_Disk  sata
├─sda1 part
└─sda2 part
sdb    disk  128G USB_LAB_Disk   usb
└─sdb1 part  128G
```

Các thuộc tính `TRAN=usb`, dung lượng và model cho biết ứng viên hợp lý. Chúng chưa tự phân biệt hai bộ lưu trữ giống nhau đang cùng kết nối. Không chọn bằng một thuộc tính đơn lẻ khi có nhiều kết quả tương tự.

`RM=0` nếu xuất hiện không phủ định transport USB. Cờ removable và loại đường kết nối không phải cùng một khái niệm; nhiều bộ lưu trữ gắn ngoài không báo removable theo cách người dùng kỳ vọng.

### Bước 2: lấy đường thiết bị để đối chiếu

Một lệnh bổ sung chỉ truy vấn, khi udev có dữ liệu tương ứng:

```bash
udevadm info --query=path --name=/dev/sdb
```

Ví dụ đường giả định:

```text
/devices/pci0000:00/0000:00:14.0/usb2/2-2/2-2:1.0/host6/target6:0:0/6:0:0:0/block/sdb
```

`udevadm info` truy vấn dữ liệu thiết bị; `--query=path` yêu cầu đường trong cây thiết bị. Đây là trợ giúp để nối các kết quả chính của bài. [udevadm info](https://www.freedesktop.org/software/systemd/man/latest/udevadm.html#udevadm%20info%20%5Boptions%E2%80%A6%5D%20%5Bdevpath%7Csyspath%7Cid%7Cunit%E2%80%A6%5D).

Ở ảnh chụp giả định này có thể nhận ra tổ tiên PCI `0000:00:14.0` và nhánh USB `usb2/2-2`. Các đoạn `host6`, `target6:0:0` thuộc các lớp trung gian, không phải số cổng USB ngoài vỏ.

Có thể xem đích liên kết sysfs của node đã chọn để quan sát thủ công:

```bash
readlink -f /sys/class/block/sdb
```

Đừng viết quy tắc “luôn bỏ đúng N cấp thư mục sẽ ra controller”. Cây kernel có thể thêm tầng; phải xác định đối tượng theo subsystem và thuộc tính của nó. Tài liệu kernel nhấn mạnh không phụ thuộc vị trí cố định của tổ tiên trong đường thiết bị. [Quy tắc truy cập sysfs](https://docs.kernel.org/admin-guide/sysfs-rules.html).

Đường trong ví dụ phục vụ phân tích quan hệ tại thời điểm đó. Nó không phải định danh có thể chép nguyên sang mọi máy hoặc giữ nguyên qua mọi thay đổi cấu hình.

### Bước 3: đối chiếu lớp USB

```bash
lsusb
lsusb -t
```

Trên cây tương ứng, tìm bus `002` và nhánh port `2` theo đường đã quan sát. Không nhầm `2-2` với `Device 002`: phần sau dấu gạch nối mô tả nhánh port trong đường sysfs, còn `Dev` là địa chỉ thiết bị do bus quản lý.

Nếu có hub trung gian, đường có thể chứa nhiều thành phần port và cây sẽ có thêm tầng. Dùng dữ liệu thực tế thay vì ép nó vào một cấu trúc chỉ có một hub.

Nếu chưa nối chắc hai kết quả, ghi “ứng viên”, không nâng thành khẳng định. Có thể cần thêm thuộc tính hoặc ảnh chụp đồng thời, đặc biệt khi nhiều bridge giống nhau đang hoạt động.

### Bước 4: đối chiếu controller PCI

Với địa chỉ lấy từ đường thiết bị giả định:

```bash
lspci -Dnnk -s 0000:00:14.0
```

Đối chiếu đây là controller phù hợp và ghi driver đang dùng. Lệnh không cho biết riêng ổ USB còn tốt hay dữ liệu của nó có thể đọc được; nó hoàn thiện mắt xích controller của chuỗi bằng chứng.

### Bước 5: ghi kết luận có phạm vi

Một kết luận đủ rõ:

```text
Trong ảnh chụp lúc T, node /dev/sdb có TRAN=usb.
Đường thiết bị được truy vấn đặt node này dưới nhánh USB 2-2,
với tổ tiên PCI 0000:00:14.0.
Cây USB hiển thị interface storage trên nhánh tương ứng.
Controller PCI có driver được ghi trong bản chụp kèm theo.
Chưa kiểm tra tính toàn vẹn dữ liệu hoặc hiệu năng của bộ lưu trữ.
```

Kết luận này có giá trị hơn “đã nhận ổ USB” vì cho biết chính xác mắt xích nào được kiểm tra và câu hỏi nào còn mở.

## 11. Nhận diện không đồng nghĩa hoạt động đầy đủ

Một thiết bị có thể đi qua nhiều mốc:

```text
Được liệt kê trên bus
  -> Có driver phù hợp gắn với chức năng
    -> Có đối tượng ở phân hệ tương ứng
      -> Có cấu hình để ứng dụng dùng
        -> Thực hiện công việc thành công
```

Không phải mọi loại thiết bị đều đi qua lớp block. Với webcam, mạng hoặc âm thanh, đối tượng phân hệ sẽ khác. Sơ đồ giúp chia câu hỏi chẩn đoán, không đưa ra yêu cầu rằng `lsblk` phải thấy mọi phần cứng.

Ví dụ:

| Quan sát | Được phép nói | Còn cần kiểm tra |
|---|---|---|
| USB bridge có trong `lsusb` | Có bằng chứng liệt kê ở lớp USB | Interface, driver và block node nếu chức năng là storage |
| `sdb` có trong `lsblk` | Có đối tượng block được hệ thống trình bày | Nội dung, lớp phụ thuộc, lỗi I/O nếu có |
| `sdb1` có điểm gắn | Có mối liên hệ điểm gắn trong góc nhìn hiện tại | Quyền ứng dụng và thao tác truy cập thực tế |
| NIC có trong `lspci` | Có function PCI tương ứng | Driver, interface mạng và cấu hình mạng |
| Có driver ở controller USB | Controller có binding được báo | Thiết bị downstream và chức năng của chúng |

Khi đang xử lý sự cố, hãy tìm mốc cuối cùng có bằng chứng thành công. Sau đó chọn công cụ cho lớp kế tiếp. Cách này giúp hạn chế việc cài driver, đổi cáp hoặc định dạng ổ theo cảm giác.

### Khi nào cần xem nhật ký?

Nếu thiết bị cần có nhưng bị thiếu, xuất hiện rồi biến mất hoặc được liệt kê mà phân hệ không tạo đối tượng, nhật ký kernel theo khoảng thời gian liên quan có thể cung cấp thêm bằng chứng:

```bash
journalctl -k -b --no-pager
```

Đây là bước bổ sung để đọc lỗi và dòng thời gian, không thay thế ba danh sách chính. Nếu nhật ký bị giới hạn quyền, ghi hạn chế đó. Chọn khoảng thời gian gần sự kiện thay vì mặc định gửi toàn bộ log máy.

Không dùng một từ khóa trong log làm kết luận duy nhất. Một dòng lỗi cũ có thể thuộc thiết bị hoặc lần kết nối khác; đối chiếu địa chỉ, nhánh và thời điểm với ảnh chụp hiện tại.

### Thời điểm udev chưa hoàn tất

Ngay sau khi thêm thiết bị, các nguồn thông tin có thể chưa đồng bộ. `lsblk` có thể được gọi khi udev chưa có đủ dữ liệu. Tài liệu khuyến nghị đồng bộ với udev trong tình huống đó. [Lưu ý về thiết bị mới của lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Trong môi trường có udev và khi cần chờ hàng đợi hiện tại, có thể dùng lệnh chờ có giới hạn:

```bash
udevadm settle --timeout=10
```

Sau đó đọc lại các lệnh đích. `settle` chờ sự kiện udev đang được xử lý; nó không tự sửa phần cứng, không bảo đảm một thiết bị mong muốn chắc chắn sẽ xuất hiện, và không thay bằng chứng về driver hoặc lỗi I/O.

Không dùng cách quét lại bus, phát lại sự kiện hoặc reset thiết bị như một phần mặc định của kiểm kê. Các hành động ấy có thể thay đổi trạng thái đang chẩn đoán và nằm ngoài mục tiêu đọc thông tin của bài.

## 12. Những giới hạn thường gặp trên máy ảo và container

Kết quả “không có thiết bị” chỉ có ý nghĩa khi phạm vi quan sát phù hợp với yêu cầu.

| Môi trường | Cách diễn giải |
|---|---|
| Máy vật lý | Thấy các đối tượng được firmware/kernel cung cấp và quyền hiện tại cho quan sát |
| Máy ảo | Thấy thiết bị mô phỏng, paravirtual hoặc được gán cho guest |
| Container | Tầm nhìn sysfs, node thiết bị và mount có thể bị giới hạn hoặc không đồng nhất |
| Phiên trên máy khác | Đầu ra thuộc máy đang thực thi lệnh, không phải máy có cổng đang nhìn bằng mắt |

Nếu người dùng cắm USB ở laptop nhưng chạy `lsusb` qua SSH trên máy chủ khác, đầu ra không mô tả chiếc laptop đó. Ghi đúng nơi lệnh thực thi là một bước đơn giản nhưng thiết yếu.

Một guest không thấy USB của host có thể chỉ vì thiết bị chưa được gán vào guest. Không kết luận kernel guest hỏng từ việc thiếu thiết bị đó.

Trong container, có thể có thông tin block từ host nhưng không có quyền mở node, hoặc chỉ thấy tập node được nền tảng cung cấp. Đầu ra `MOUNTPOINTS` cũng gắn với tầm nhìn mount của quá trình quan sát. Không dùng kết quả bên trong container để khẳng định toàn bộ tình trạng gắn ổ của host.

Bước phù hợp là thu thập thêm ở tầng quản lý được phép, ghi lại quan hệ host/guest/container và xác định nơi ứng dụng thực sự chạy. Không thêm đặc quyền cho môi trường chỉ để buộc danh sách giống máy vật lý.

## 13. Chẩn đoán ban đầu theo lớp còn thiếu

| Tình huống | Điều cần xác nhận | Hướng kiểm tra tiếp theo |
|---|---|---|
| Không chạy được `lspci`/`lsusb` | Công cụ có được cài không | Kiểm tra gói và môi trường, chưa kết luận phần cứng |
| PCI có mã số nhưng tên lạ | Định danh số có hiện không | Giữ mã và địa chỉ; xem dữ liệu tên, không coi tên lạ là mất driver |
| Controller USB có trong PCI nhưng không thấy ngoại vi | Đúng máy, cây USB và phạm vi guest chưa | Đối chiếu đường kết nối, nguồn và nhật ký sự kiện |
| USB storage có trong `lsusb` nhưng không có block node | Đúng chức năng storage, interface, thời điểm | Xem cây driver và nhật ký; không định dạng để “làm nó hiện” |
| Webcam có trong `lsusb` nhưng không có `lsblk` | Chức năng có phải block storage không | Việc không có block có thể hoàn toàn bình thường |
| Có block node nhưng không có phân vùng | Nội dung có thể nằm trực tiếp trên toàn node hoặc kiểu dùng khác không | Nhận diện nội dung và mục tiêu, không tự tạo bảng phân vùng |
| Có phân vùng, điểm gắn trống | Đúng namespace, lớp trên và vai trò hiện tại | Không suy ra ổ rỗng hoặc có thể xóa |
| USB storage có `RM=0` | `TRAN` và đường thiết bị | Không đồng nhất removable với USB |
| Có nhiều loop device | `TYPE` và điểm gắn | Ghi là loop, không đếm thành ổ vật lý |
| Số dòng block tăng mạnh | Có thêm lớp ánh xạ hoặc nhiều đường không | Đọc cây phụ thuộc trước khi đếm |
| Thiết bị xuất hiện rồi biến mất | Thời điểm, nguồn/cáp/hub, log liên quan | Thu dòng thời gian; chưa quy ngay lỗi cho một linh kiện |

Trong mỗi tình huống, hãy viết “đã biết” và “chưa biết” trước khi chọn hành động. Ví dụ:

```text
Đã biết: USB bridge được liệt kê; interface storage có trong cây.
Chưa biết: kernel đã tạo block node chưa; có lỗi I/O nào không.
Bước tiếp: đọc lsblk và nhật ký đúng thời điểm.
```

Cách viết này làm rõ vì sao bước tiếp theo cần thiết. Nó cũng ngăn một thao tác thay đổi vượt quá bằng chứng đang có.

### Cơ sở dữ liệu tên và driver là hai lớp khác nhau

Tên hiển thị của công cụ có thể thay đổi khi dữ liệu nhận diện được cập nhật. Một tên rõ hơn sau cập nhật dữ liệu không chứng minh kernel vừa có driver mới. Tương tự, tên còn chung chung không chứng minh driver không thể hoạt động.

Trong báo cáo tương thích phần cứng, giữ mã số, revision nếu cần, kernel và driver đang dùng. Không chỉ chép tên marketing. Việc cập nhật cơ sở dữ liệu tên hoặc tra mạng là bước riêng, không bắt buộc cho bài kiểm kê này.

### FSTYPE trống cần được đọc thận trọng

Một ô `FSTYPE` trống có thể xuất hiện vì đối tượng đang xem là lớp nền, nội dung chưa nhận diện được hoặc nguồn thông tin chưa đủ. Nó không phải kết quả kiểm chứng rằng toàn bộ vùng đĩa chứa số không.

Ngược lại, một chuỗi loại nội dung như `LVM2_member` hoặc `crypto_LUKS` không phải một điểm gắn ứng dụng có thể dùng trực tiếp. Cần đọc lớp phụ thuộc tiếp theo theo kiến trúc storage của máy.

Chỉ quan sát nhận diện không cho phép sửa các lớp này. Nếu mục tiêu thực tế là phục hồi dữ liệu hoặc sửa lỗi lưu trữ, dừng ở bằng chứng thu thập được và chuyển sang quy trình phù hợp.

## 14. Thực hành chỉ đọc: lập bản kiểm kê nhỏ

Bài thực hành không bắt buộc gắn hay tháo thiết bị. Dùng phần cứng hiện có; nếu đang trong môi trường tối giản, có thể phân tích dữ liệu mẫu ở phần sau.

### Bước 1: ghi bối cảnh

Ghi máy/môi trường, thời điểm, kernel và phiên bản công cụ. Nêu rõ nếu bạn đang SSH tới một máy khác.

```bash
uname -r
lspci --version
lsusb --version
lsblk --version
```

Nếu thiếu công cụ hoặc quyền, giữ thông báo làm một hạn chế của bản kiểm kê. Không ghi “không có USB” khi thực tế `lsusb` chưa chạy được.

### Bước 2: quan sát toàn cảnh

```bash
lspci -Dnnk
lsusb
lsusb -t
lsblk -o NAME,TYPE,SIZE,TRAN,MOUNTPOINTS
```

Nếu một cột không được hỗ trợ, chọn cột tương ứng trong trợ giúp và ghi thay đổi. Không cần thêm đặc quyền để làm mọi ô đều có giá trị.

Từ mỗi công cụ, chọn một đối tượng có thật để giải thích:

- PCI: địa chỉ đầy đủ, lớp, vendor/device ID và driver nếu được hiển thị.
- USB: bus/device, vendor/product ID, nhánh và interface nếu có.
- Block: node, loại, dung lượng, lớp con/phụ thuộc và điểm gắn quan sát được.

Ba đối tượng không cần là cùng một phần cứng nếu môi trường không có đường kết nối phù hợp. Hãy nói rõ giới hạn đó.

### Bước 3: thu hẹp mà giữ nguyên bằng chứng

Với PCI, lấy địa chỉ từ danh sách rồi dùng `-s`. Với USB, lấy cặp bus/device hiện tại rồi dùng bộ lọc. Với block, chọn node từ danh sách rồi yêu cầu nhóm cột cần thiết.

Không chép cố định các tên trong bài để thực hiện bước này. Một kết quả rỗng do dùng địa chỉ ví dụ không nói lên phần cứng của máy bạn.

Ghi câu lệnh chính xác đã dùng. Nếu dùng bộ lọc, bản báo cáo phải nêu bộ lọc để người tiếp nhận biết vì sao các thiết bị khác không xuất hiện.

### Bước 4: thử nối một chuỗi nếu có điều kiện

Nếu có một USB storage đã được phép quan sát:

1. Chọn ứng viên block bằng transport, model và dung lượng.
2. Truy vấn đường bằng `udevadm info --query=path`.
3. Đối chiếu nhánh với `lsusb -t`.
4. Đối chiếu tổ tiên PCI với `lspci -Dnnk -s`.
5. Ghi phần đã khớp và phần còn chưa xác định.

Nếu có hai thiết bị giống nhau hoặc thiếu thông tin đường, không chọn ngẫu nhiên một chiếc. Ghi “chưa phân biệt được hai ứng viên” là kết quả đúng.

Nếu muốn so sánh trước/sau với một thiết bị thử, chỉ dùng thiết bị và cổng đã được phép trong buổi thực hành. Không tháo ổ đang phục vụ công việc, không rút hub đang mang thiết bị quan trọng. Có thể hoàn thành đầy đủ bài bằng ảnh chụp hiện có mà không tạo sự kiện tháo/cắm.

### Bước 5: viết kết luận tối thiểu

Mẫu ghi chép:

```text
Môi trường và thời điểm:
Phiên bản kernel/công cụ:

PCI mục tiêu:
  Địa chỉ:
  Lớp và mã số:
  Driver đang dùng:
  Giới hạn quyền hoặc trường thiếu:

USB mục tiêu:
  Bus/device:
  Vendor/product:
  Nhánh và interface:
  Driver/tốc độ được hiển thị:

Block mục tiêu:
  Node, TYPE, SIZE, TRAN:
  Quan hệ phụ thuộc:
  FSTYPE/điểm gắn quan sát được:

Quan hệ đã đối chiếu:
Điều chưa chứng minh:
Bước kiểm tra tiếp nếu cần:
```

Không cần đưa serial, UUID hoặc toàn bộ log nếu câu hỏi chỉ là các lớp có xuất hiện không. Nếu cần dữ liệu định danh riêng để phân biệt các thiết bị giống nhau, thu ở phạm vi phù hợp và chỉ chia sẻ cho mục tiêu đó.

Bản kiểm kê đạt yêu cầu phải cho phép người khác tái hiện cách bạn chọn đối tượng, phân biệt dữ kiện với suy luận và hiểu vì sao bạn chưa khẳng định phần chưa kiểm tra.

## 15. Tình huống tự đối chiếu: một USB storage đã có block node chưa?

Các dữ kiện sau thuộc một ca học tập độc lập. Tên và mã thiết bị được giả định. Hai ảnh chụp được thu trong cùng máy Ubuntu vật lý, cùng phạm vi quan sát; chỉ có một thiết bị USB storage mục tiêu ở nhánh được nêu. Không có giới hạn quyền hay lỗi cột trong các lệnh đã cho.

Ảnh chụp PCI, trước và sau khi thêm thiết bị thử, đều có:

```text
0000:00:14.0 USB controller [0c03]: Example USB Controller [aaaa:2001]
        Kernel driver in use: xhci_hcd
        Kernel modules: xhci_pci
0000:01:00.0 Non-Volatile memory controller [0108]: Example NVMe Controller [aaaa:3001]
        Kernel driver in use: nvme
```

Sau khi thiết bị được thêm và các sự kiện hiện tại hoàn tất, `lsusb` có dòng mới:

```text
Bus 002 Device 004: ID abcd:1200 Example USB Storage Bridge
```

Cây USB tương ứng có:

```text
/:  Bus 002.Port 001: Dev 1, Class=root_hub, Driver=xhci_hcd/4p, 5000M
    |__ Port 2: Dev 4, If 0, Class=Mass Storage, Driver=uas, 5000M
```

Ảnh `lsblk` sau sự kiện, chọn các cột như dưới đây, là:

```text
NAME        TYPE   SIZE TRAN FSTYPE MOUNTPOINTS
nvme0n1     disk   512G nvme
├─nvme0n1p1 part   512M      vfat   /boot/efi
└─nvme0n1p2 part 511.5G      ext4   /
sdb         disk    64G usb
└─sdb1      part    64G      exfat
loop0       loop    64M      squashfs /snap/example/1
```

Trong ảnh trước, toàn bộ nhánh `sdb` chưa có. Các hàng khác trong ảnh được giữ nguyên theo dữ kiện của đề.

Truy vấn đường cho `/dev/sdb` sau sự kiện trả:

```text
/devices/pci0000:00/0000:00:14.0/usb2/2-2/2-2:1.0/host6/target6:0:0/6:0:0:0/block/sdb
```

### Câu hỏi

1. Vì sao thêm USB storage không bắt buộc tạo một dòng PCI mới?
2. Chuỗi bằng chứng nào nối `sdb` với nhánh USB và controller PCI?
3. `Device 004` có nghĩa đang cắm ở cổng vật lý số 4 không?
4. Có thể nói đã có block node và phân vùng cho thiết bị mục tiêu không?
5. Cột điểm gắn của `sdb1` trống có cho phép nói ổ không có dữ liệu không?
6. `5000M` có chứng minh tốc độ sao chép tệp của thiết bị là `5000 MB/s` không?
7. Có thể cộng `64G` của `sdb` với `64G` của `sdb1` thành `128G` không?
8. `loop0` có làm tăng số ổ vật lý thêm một không?
9. Các đầu ra có đủ để xác nhận dữ liệu đọc đúng và không có lỗi I/O không?
10. Nếu khởi động lại và node đổi từ `sdb` sang tên khác, cần làm gì trước khi tiếp tục dùng mục tiêu?

### Tự đối chiếu

1. USB storage là đối tượng downstream của controller đã có. PCI liệt kê function controller; thiết bị USB mới không cần trở thành function PCI riêng.
2. `TRAN=usb` gợi ý đường kết nối; đường thiết bị đặt `sdb` dưới `usb2/2-2` và PCI `0000:00:14.0`; cây USB có storage ở bus `002`, port `2`, `Dev 4`. Dữ kiện một mục tiêu duy nhất và ảnh chụp cùng phạm vi làm phép nối rõ ràng.
3. Không. `004` là địa chỉ thiết bị trên bus, trong khi cây ghi nhánh `Port 2`. Nhãn cổng trên chassis vẫn cần đối chiếu thực tế.
4. Có. Nhánh block mới có `sdb` và `sdb1`, với thuộc tính và đường thiết bị khớp dữ kiện mục tiêu.
5. Không. Đề còn cho biết nội dung được nhận diện là `exfat`; không có điểm gắn được trình bày không chứng minh không có tệp hoặc dữ liệu.
6. Không. Đây là thông tin liên kết; đơn vị bit khác byte và còn nhiều giới hạn của đường truyền/công việc.
7. Không. Hai hàng là thiết bị và phân vùng chồng trên cùng vùng lưu trữ, không phải hai dung lượng độc lập.
8. Không. Đề cho biết đó là loop gắn ảnh dưới `/snap`, không phải một ổ vật lý mới.
9. Không. Các kết quả xác nhận nhận diện và cấu trúc đã nêu; chưa có phép kiểm tra dữ liệu hoặc bằng chứng đầy đủ về I/O.
10. Nhận diện lại bằng các thuộc tính và quan hệ phù hợp, xác minh trên ảnh chụp mới. Không giữ giả định chữ `b` luôn thuộc thiết bị cũ.

Điểm quan trọng của ca là một kết luận có thể đủ chắc ở lớp nhận diện mà vẫn còn giới hạn ở lớp hoạt động. Không cần phủ nhận bằng chứng đã có, cũng không mở rộng nó thành khẳng định về điều chưa đo.

## 16. Hai câu hỏi ngắn để kiểm tra khả năng phân biệt lớp

### Đề A: thấy USB nhưng không thấy block

Một USB Ethernet adapter có mặt trong `lsusb`. `lsusb -t` thể hiện interface liên quan mạng với driver được gắn. `lsblk` không có nhánh mới. Người dùng cho rằng cần tạo phân vùng để “máy nhận USB”.

Hãy xác định giả định sai và bước tiếp theo phù hợp với chức năng của thiết bị.

### Đề B: nhiều dòng PCI và block

Một máy có một card cung cấp nhiều function PCI. Storage phía sau được trình bày qua nhiều lớp block. Người quản trị cộng số dòng `lspci` với số dòng `lsblk` để báo tổng số phần cứng.

Hãy giải thích vì sao kết quả không có ý nghĩa kiểm kê tài sản.

### Tự đối chiếu

Với A, USB là loại kết nối, không phải đồng nghĩa thiết bị lưu trữ. Adapter mạng không phải mục tiêu để tạo phân vùng. Bước tiếp theo là xem đối tượng và cấu hình mạng trong phân hệ tương ứng, dựa trên yêu cầu sử dụng.

Với B, hai danh sách dùng các đơn vị quan sát khác nhau; cùng một phần cứng còn có thể tạo nhiều function hoặc nhiều lớp block. Muốn đếm tài sản vật lý phải xác định đơn vị cần đếm và đối chiếu quan hệ với nền tảng/phần cứng, không cộng các dòng không đồng nhất.

## 17. Bảng nhớ nhanh khi vận hành

| Câu hỏi | Lệnh/góc nhìn khởi đầu |
|---|---|
| Những function PCI nào đang được liệt kê? | `lspci -Dnn` |
| Function này có driver nào? | `lspci -Dnnk -s địa_chỉ_thực` |
| Thiết bị USB mục tiêu có xuất hiện không? | `lsusb` rồi lọc đối tượng thực |
| USB nằm ở nhánh nào, interface dùng gì? | `lsusb -t` |
| Có đối tượng block và các lớp nào? | `lsblk -o NAME,TYPE,SIZE` |
| Transport và model được báo là gì? | `lsblk -o NAME,TYPE,SIZE,MODEL,TRAN` |
| Có nội dung/điểm gắn nào được trình bày? | `lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS` |
| Block này có đường tổ tiên nào? | `udevadm info --query=path --name=node_thực` |
| Có sự kiện/lỗi cùng thời điểm không? | Nhật ký kernel trong đúng khoảng thời gian |

Các chuỗi `địa_chỉ_thực` và `node_thực` trong bảng là chỗ điền dữ liệu đã quan sát, không phải đối số để dán nguyên vào shell.

Trước khi bàn giao bản kiểm kê, kiểm tra bốn điểm: đúng máy và thời điểm; đúng lớp và định danh; nêu bộ lọc cùng giới hạn quyền; tách nhận diện khỏi chức năng thực tế. Khi bốn điểm này rõ, ba công cụ giúp tạo một chuỗi bằng chứng dễ hiểu và hữu ích cho bước chẩn đoán tiếp theo.

Có thể tra cú pháp theo bản đang cài bằng:

```bash
man lspci
man lsusb
man lsblk
```
