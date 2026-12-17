# Đọc bảng phân vùng GPT, MBR và thông tin sector

Một dòng `Start = 2048` chưa cho biết phân vùng bắt đầu ở byte nào nếu chưa biết đơn vị của cột và kích thước sector tương ứng. Một đĩa hiện `Disklabel type: gpt` cũng không chứng minh hệ thống đang khởi động ở chế độ UEFI, còn tên loại `Linux filesystem` chưa cho biết bên trong chắc chắn là ext4.

Đọc bảng phân vùng là nối được các con số với đúng lớp lưu trữ. Bài học này dùng Ubuntu để quan sát cấu trúc GPT, MBR, địa chỉ sector và quan hệ giữa đĩa với phân vùng. Trọng tâm là giải thích chính xác một bố cục hiện có, không tạo hoặc sửa bố cục.

## Mục tiêu và phạm vi

Sau bài học, bạn cần:

- Nhận biết bảng GPT hoặc MBR qua đầu ra công cụ.
- Phân biệt đĩa, phân vùng, hệ thống tệp và các lớp ánh xạ.
- Đọc `Start`, `End`, `Sectors` và chuyển sang byte với đúng đơn vị.
- Phân biệt logical sector, physical sector và đơn vị sector cố định của một số giao diện Linux.
- Giải thích protective MBR, metadata đầu/cuối GPT và extended/logical partition của MBR.
- Phân biệt loại phân vùng, định danh phân vùng và UUID của hệ thống tệp.
- Nhận ra cảnh báo cần điều tra, giữ nguyên dữ liệu trong quá trình quan sát.

Phần thực hành chỉ đọc. Không cần một đĩa trống; có thể dùng đầu ra mẫu để tính toán. Các tên `/dev/sdb`, `/dev/vdb` hoặc địa chỉ trong ví dụ không xác định sẵn một đĩa có thể thay đổi trên máy của bạn.

Bài không yêu cầu ghi bảng, định dạng, chuyển đổi GPT/MBR, sửa CRC, di chuyển backup GPT, quét lại bảng trong kernel hoặc khởi động lại máy. Nếu công cụ gợi ý sửa, dừng ở việc ghi nhận; một bước sửa cần kế hoạch riêng.

## 1. Xác định lớp đang đọc

Một đường lưu trữ có thể được trình bày như:

```text
Thiết bị block được hệ điều hành cung cấp
  -> Bảng phân vùng
    -> Phân vùng
      -> Hệ thống tệp hoặc lớp mã hóa/LVM/RAID
        -> Đối tượng được gắn và ứng dụng sử dụng
```

Không phải mọi cấu hình đều có đủ các bước. Một hệ thống tệp có thể được tạo trực tiếp trên toàn thiết bị block. Một volume RAID hoặc đĩa ảo có thể là đối tượng mà hệ điều hành gọi là “disk”, dù không tương ứng một ổ vật lý duy nhất.

| Khái niệm | Nó mô tả gì? | Ví dụ |
|---|---|---|
| Thiết bị block toàn phần | Không gian địa chỉ của đối tượng đang xét | `/dev/sdb`, `/dev/nvme0n1` |
| Bảng phân vùng | Metadata mô tả các vùng phân chia | GPT, MBR/DOS |
| Phân vùng | Một vùng theo bảng, với vị trí và kích thước | `/dev/sdb1`, `/dev/nvme0n1p1` |
| Nội dung phân vùng | Dữ liệu hoặc cấu trúc bên trong | ext4, FAT, LUKS, LVM member |
| Điểm gắn | Nơi một hệ thống tệp được đưa vào cây thư mục | `/`, `/boot/efi`, `/data` |

Một bảng phân vùng đúng không xác nhận hệ thống tệp bên trong khỏe. Một hệ thống tệp được nhận diện không xác nhận toàn bộ bảng phân vùng hợp lệ. Phải giữ hai câu hỏi riêng trong ghi chép.

Tương tự, đọc bảng của `/dev/sdb1` thay vì `/dev/sdb` là đọc một đối tượng khác. Nếu mục tiêu là bảng chia toàn đĩa, chọn node toàn đĩa đã nhận diện; không lấy phân vùng đầu tiên chỉ vì nó đang được gắn.

## 2. Thu ảnh chụp ban đầu trên Ubuntu

Bắt đầu bằng công cụ xem cây:

```bash
lsblk -o NAME,TYPE,SIZE,MODEL,TRAN,MOUNTPOINTS
```

Có thể thêm thông tin sector:

```bash
lsblk -o NAME,TYPE,SIZE,LOG-SEC,PHY-SEC
```

Nếu cột không có ở bản cài đặt, xem `lsblk --help` rồi chọn các cột hỗ trợ. Khi cần đầu ra ổn định cho ghi chép, chỉ định cột thay vì phụ thuộc hoàn toàn bố cục mặc định. `lsblk` dùng dữ liệu sysfs/udev và trình bày quan hệ block, không phải chỉ một bản đọc nguyên bảng trên đĩa. [lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Ghi máy, thời điểm, môi trường và phiên bản công cụ:

```bash
uname -r
fdisk --version
sfdisk --version
lsblk --version
```

Bộ công cụ phân vùng trên Ubuntu thường thuộc util-linux, nhưng mức cài đặt và tùy chọn có thể khác giữa các bản. Thiếu một lệnh là thiếu công cụ, chưa phải bằng chứng thiếu bảng.

### Chọn đúng đĩa

Trước khi đọc sâu, xác nhận bằng nhiều dữ kiện phù hợp: tên node hiện tại, dung lượng, model, transport và các lớp con. Nếu có nhiều đĩa giống nhau, cần định danh bổ sung hoặc dữ liệu nền tảng để phân biệt.

Tên `/dev/sdb` không phải định danh bền qua mọi lần khởi động hoặc thay đổi kết nối. Trong máy ảo, `vdb` là tên của đối tượng guest đang thấy, không mô tả trực tiếp model ổ vật lý của host.

Việc cột điểm gắn trống không có nghĩa đĩa không được dùng. Nó có thể là lớp nền cho LVM, RAID, mã hóa, swap hoặc phần mềm truy cập trực tiếp; góc nhìn mount cũng có thể khác theo namespace. Ở bài này, chỉ nhận diện và đọc.

## 3. Dùng chế độ liệt kê rõ ràng

Sau khi chọn đúng đĩa thực tế, ví dụ minh họa:

```bash
sudo fdisk -l /dev/sdb
```

`-l` yêu cầu liệt kê rồi thoát. Không bỏ `-l` để mở phiên chỉnh sửa chỉ vì muốn xem cùng thông tin. `fdisk` là công cụ có cả chức năng thay đổi, nên giữ nguyên dạng lệnh đọc đã chọn. [Chế độ liệt kê fdisk](https://man7.org/linux/man-pages/man8/fdisk.8.html).

Quyền `sudo` ở đây dùng khi cần đọc node block. Nếu tài khoản hiện tại đã đủ quyền, có thể không cần. Nếu chưa được cấp quyền đọc, ghi giới hạn thay vì suy “không có bảng”.

Một nhóm lệnh đọc bổ sung:

```bash
sudo sfdisk --dump /dev/sdb
sudo sfdisk --json /dev/sdb
```

`--dump` xuất mô tả bảng có thể dùng làm đầu vào ở một quy trình khác; `--json` xuất dạng JSON. Chúng không phải lệnh khôi phục. Đừng bỏ các cờ này rồi đưa văn bản vào `sfdisk`: chế độ mặc định của nó có thể tạo/sửa bảng theo đầu vào. [sfdisk(8)](https://man7.org/linux/man-pages/man8/sfdisk.8.html).

Bài chỉ in đầu ra. Nếu lưu bản mô tả vào một tệp báo cáo trong công việc thật, đó vẫn chỉ là bản mô tả metadata đã thu, không phải bản sao mọi nội dung dữ liệu của đĩa.

### Cẩn thận với công cụ có khả năng “sửa khi xem”

GNU Parted cũng có thể trình bày theo sector và hiển thị vùng chưa chia. Ví dụ cho đĩa đã nhận diện:

```bash
sudo parted /dev/sdb unit s print free
```

`unit s` chọn đơn vị sector cho phiên lệnh, `print free` là yêu cầu in bố cục và khoảng chưa chia. Nếu xuất hiện câu hỏi sửa bất thường metadata, không chọn Fix trong bài đọc này; ghi nguyên thông báo và kết thúc việc xem nếu cần.

Không thêm `--fix`, không dẫn `yes` vào công cụ và không coi `--script` là một cờ “không ghi”. Một lệnh tạo/sửa trong script mode vẫn có thể thay đổi đĩa; `--fix` còn cho phép tự sửa những tình huống được hỗ trợ. [Hướng dẫn GNU Parted](https://www.gnu.org/software/parted/manual/parted.pdf).

Chỉ cần các chế độ liệt kê của fdisk/sfdisk là đủ cho phần cốt lõi. Parted là góc nhìn bổ sung, không phải bước bắt buộc nếu môi trường không có hoặc công cụ đưa ra bất thường.

## 4. Sector là đơn vị nào?

### Logical sector

Logical sector là đơn vị khối địa chỉ mà thiết bị trình bày cho hệ điều hành ở lớp đang xét. Bảng phân vùng dùng các địa chỉ khối logic trong không gian của đĩa đó.

Một đĩa có thể báo logical sector `512` byte hoặc `4096` byte. Không mặc định mọi số sector đều nhân `512` chỉ vì nhiều ví dụ trước đây dùng như vậy.

### Physical sector

Physical sector mô tả kích thước khối vật lý được lớp thiết bị báo. Thiết bị có thể trình bày logical `512` byte trong khi physical là `4096` byte. Trong môi trường ảo hóa, controller hoặc bridge, thông tin báo lên còn thuộc đường cung cấp hiện tại. [Thông tin block trong ABI kernel](https://docs.kernel.org/admin-guide/abi-stable.html?highlight=read_ahead_kb).

Các tên thường gặp:

| Cách gọi | Logical được trình bày | Physical thường được trình bày |
|---|---:|---:|
| 512n | 512 byte | 512 byte |
| 512e | 512 byte | 4096 byte |
| 4Kn | 4096 byte | 4096 byte |

Dùng các tên này để diễn giải thông tin đã đo, không đoán từ dung lượng ổ, nhãn SSD hoặc giao tiếp USB/NVMe. Logical sector và kích thước page/erase block bên trong flash không phải cùng một khái niệm.

### Các lớp “block size” khác

Kích thước block của hệ thống tệp có thể là `4096` byte ngay trên đĩa có logical sector `512` byte. Một giá trị block size do giao diện khác báo cũng có thể là đơn vị nội bộ của kernel. Không lấy chúng thay cho logical sector của bảng phân vùng.

Trước khi tính, viết rõ:

```text
Nguồn của Start/End:
Đơn vị trong nguồn đó:
Số byte của một đơn vị:
Phạm vi địa chỉ là đĩa nào:
```

Đây là bước đơn giản nhất để tránh sai hệ số `8` khi đối chiếu đĩa 4Kn hoặc các giao diện Linux dùng đơn vị `512` cố định.

## 5. Đọc phần đầu của fdisk -l

Ví dụ giả định:

```text
Disk /dev/vdb: 20 GiB, 21474836480 bytes, 41943040 sectors
Units: sectors of 1 * 512 = 512 bytes
Sector size (logical/physical): 512 bytes / 4096 bytes
I/O size (minimum/optimal): 4096 bytes / 4096 bytes
Disklabel type: gpt
```

Các dòng cần tách:

- `21474836480 bytes` là dung lượng đối tượng được báo.
- `41943040 sectors` đi cùng đơn vị `512` byte trong đầu ra này.
- Logical là `512`, dù physical là `4096`.
- `Disklabel type: gpt` xác định kiểu bảng công cụ nhận diện.
- Thông tin I/O hỗ trợ đánh giá topology/alignment; nó không thay đơn vị LBA của bảng.

Phép đối chiếu:

```text
41 943 040 × 512 = 21 474 836 480 byte
21 474 836 480 / 2^30 = 20 GiB
```

Với `N` logical sector đánh số từ `0`, LBA cuối của toàn đĩa là `N - 1`. Trong ví dụ:

```text
LBA toàn đĩa: 0 ... 41 943 039
```

Không nhầm `N` với LBA cuối. Địa chỉ và số lượng là hai kiểu số khác nhau.

`GiB` dùng lũy thừa `1024`; `GB` thập phân dùng lũy thừa `1000`. Khi đối chiếu một số quảng bá với đầu ra công cụ, chuyển về byte trước khi kết luận thiếu dung lượng.

Bố cục trình bày có thể thay đổi theo công cụ/phiên bản. Trong báo cáo cần giữ cả dòng `Units` và `Sector size`, không chỉ cắt riêng các hàng phân vùng rồi gửi đi.

## 6. Đọc Start, End và Sectors

Với đầu ra dùng logical sector của chính đĩa, gọi:

- `S` là sector bắt đầu.
- `E` là sector kết thúc, tính bao gồm sector đó.
- `N` là số sector của phân vùng.
- `L` là số byte trong một logical sector của nguồn đang đọc.

Công thức:

```text
N = E - S + 1
E = S + N - 1

Kích thước phân vùng theo byte = N × L
Byte bắt đầu trên đĩa = S × L
Byte kết thúc bao gồm = (E + 1) × L - 1
```

Phần `+1` xuất hiện vì `Start` và `End` đều nằm trong vùng. Một phân vùng bắt đầu và kết thúc ở cùng một sector vẫn dài một sector, không phải dài không.

Dùng một ví dụ nhỏ để thấy quy tắc: `Start=100`, `End=109` bao gồm `100, 101, ..., 109`, có `10` sector. Công thức `109-100` chỉ cho khoảng cách giữa hai địa chỉ, chưa phải số phần tử.

### Ví dụ 512 MiB trên đĩa logical 512 byte

```text
Start   = 2 048
End     = 1 050 623
Sectors = 1 048 576
L       = 512 byte
```

Tính lại:

```text
1 050 623 - 2 048 + 1 = 1 048 576 sector
1 048 576 × 512 = 536 870 912 byte
536 870 912 / 1 048 576 = 512 MiB

Byte bắt đầu = 2 048 × 512 = 1 048 576
```

Phân vùng bắt đầu ở offset `1 MiB` trong đĩa. Không lấy `2 048` làm byte offset.

Nếu dùng physical sector `4096` để nhân cùng các LBA này, kết quả sẽ lớn hơn `8` lần. Đó là lỗi đơn vị, không phải đĩa bị tăng dung lượng.

### Khoảng liền kề và khoảng trống

Với hai vùng độc lập đã sắp theo vị trí, vùng sau bắt đầu tại `S2` và vùng trước kết thúc tại `E1`:

```text
S2 = E1 + 1 : hai vùng liền kề
S2 > E1 + 1 : có khoảng giữa chúng
S2 <= E1    : có giao nhau theo các con số
```

Nếu có khoảng giữa:

```text
Số sector trong khoảng = S2 - E1 - 1
```

Đây là phép so sánh cho các vùng cùng không gian địa chỉ và cùng đơn vị. Không áp máy móc để gọi extended container và logical partition bên trong là chồng lấn lỗi; quan hệ MBR này sẽ được giải thích riêng.

Không so cột `End` đã làm tròn theo GB với một cột `Start` nguyên sector rồi tính khoảng hở. Đổi cả hai về cùng đơn vị chính xác trước.

## 7. GPT mô tả những gì?

GPT dùng header, mảng entry và bản dự phòng. Bố cục có protective MBR ở đầu; header chính ở LBA `1`, header dự phòng ở LBA cuối. Header chỉ ra giới hạn usable và vị trí mảng entry. Các cấu trúc có CRC32 để phát hiện sai khác metadata. [Đặc tả bố cục GPT của UEFI](https://uefi.org/specs/UEFI/2.10/05_GUID_Partition_Table_Format.html).

Một sơ đồ đọc:

```text
Đầu đĩa
  [Protective MBR]
  [GPT header chính]
  [Mảng entry chính]
  [Vùng usable: các phân vùng và khoảng chưa chia]
  [Mảng entry dự phòng]
  [GPT header dự phòng]
Cuối đĩa
```

Sơ đồ giúp nhớ rằng không phải mọi byte ngoài các phân vùng đều “chưa dùng” theo cùng ý nghĩa. Một phần nằm trong metadata hoặc vùng dành riêng của bố cục.

### Entry chứa loại, định danh và vị trí

Khi đọc một phân vùng GPT, phân biệt:

| Thuộc tính | Ý nghĩa thực tế |
|---|---|
| Type GUID | Nhóm mục đích/loại phân vùng |
| Unique partition GUID | Định danh riêng của entry phân vùng |
| Start/End LBA | Vùng địa chỉ của phân vùng |
| Tên phân vùng | Nhãn mô tả được lưu ở bảng |
| Attributes | Các cờ có ý nghĩa theo loại/nền tảng |

Không lấy Type GUID làm định danh duy nhất của một chiếc phân vùng: nhiều phân vùng cùng loại dùng cùng Type GUID. Cũng không coi tên phân vùng là bằng chứng nội dung đang dùng đúng như tên.

Ví dụ hai phân vùng đều có loại `Linux filesystem` vẫn có GUID riêng khác nhau. Một tên `data` có thể còn được giữ sau khi nội dung thay đổi. Khi đối chiếu, giữ từng trường theo đúng vai trò.

### Số entry khả dụng khác số phân vùng đang có

Các công cụ thường tạo một mảng có chỗ cho `128` entry, nhưng `128` không phải giới hạn cố định của mọi GPT. Header có thông tin số entry và kích thước mỗi entry; công cụ và môi trường còn có giới hạn riêng.

Nếu bảng có chỗ cho `128` entry và chỉ hai entry được dùng, không có nghĩa đĩa chứa `128` phân vùng hoặc phần còn lại phải được chia tiếp. Đó là sức chứa metadata, khác với các vùng đã được cấp.

Không tự mở rộng mảng entry để “tối ưu” một bảng đang đọc. Việc thay đổi cấu trúc bảng là công việc khác với giải thích nó.

## 8. Đọc một bảng GPT hoàn chỉnh trong ví dụ

Giả sử đĩa thử nghiệm được báo:

```text
Disk /dev/vdb: 20 GiB, 21474836480 bytes, 41943040 sectors
Units: sectors of 1 * 512 = 512 bytes
Sector size (logical/physical): 512 bytes / 4096 bytes
Disklabel type: gpt

Device       Start      End  Sectors  Size Type
/dev/vdb1     2048  1050623  1048576  512M EFI System
/dev/vdb2  1050624 22022143 20971520   10G Linux filesystem
```

Đề cho thêm rằng bảng hiệu lực có `FirstUsableLBA=34` và `LastUsableLBA=41943006`. Đây là dữ kiện của ví dụ, không phải hằng số áp cho mọi đĩa.

### Phân vùng đầu

```text
1 050 623 - 2 048 + 1 = 1 048 576
1 048 576 × 512 = 512 MiB
```

Loại `EFI System` mô tả loại phân vùng trong bảng. Chưa có dữ liệu `FSTYPE` hoặc nội dung trong đầu ra này, nên chưa kết luận đã có hệ thống tệp/bootloader phù hợp.

### Phân vùng thứ hai

```text
22 022 143 - 1 050 624 + 1 = 20 971 520
20 971 520 × 512 = 10 737 418 240 byte = 10 GiB
```

Nó bắt đầu ngay sau phân vùng một: `1 050 624 = 1 050 623 + 1`. Không có sector hở giữa hai vùng này theo dữ kiện.

### Khoảng usable chưa chia

Trước phân vùng một có đoạn `34 ... 2047`:

```text
2 047 - 34 + 1 = 2 014 sector
```

Sau phân vùng hai có đoạn `22022144 ... 41943006`:

```text
41 943 006 - 22 022 144 + 1 = 19 920 863 sector
```

Đây là các khoảng trong giới hạn usable chưa được entry nào cấp theo ví dụ. Các vùng `0 ... 33` và `41943007 ... 41943039` nằm ngoài usable của bảng đã cho, nên không cộng chúng thành không gian có thể cấp phân vùng ngay.

Không suy rằng mọi khoảng usable chưa chia chứa số không hoặc có thể ghi mà không ảnh hưởng dữ liệu cũ. Bảng hiện tại mô tả vùng được cấp, không kiểm tra mọi nội dung còn sót.

### Không mặc định first usable luôn là 34

Với mảng entry `128 × 128 byte` và logical sector `512 byte`, mảng dài `16384 byte`, tương ứng `32` sector. Điều đó giải thích bố cục đầu `34` trong ví dụ.

Với cùng số byte mảng nhưng logical sector `4096 byte`, mảng chỉ cần `4` logical sector. Giới hạn usable và đầu phân vùng vẫn phải đọc từ bảng/công cụ, không thay bằng một con số chép từ ví dụ `512`.

Phép tính này giải thích số liệu đã cho. Nó không yêu cầu người học tự đặt vị trí header hoặc viết trực tiếp metadata GPT.

### Protective MBR không phải một phân vùng dữ liệu phụ

Một công cụ chỉ hiểu MBR có thể thấy entry loại `0xEE` trên đĩa GPT. Đây là cấu trúc bảo vệ để công cụ cũ không xem đĩa là trống. Nó không phải một hệ thống tệp mới nằm cạnh các phân vùng GPT. [Protective MBR trong đặc tả UEFI](https://uefi.org/sites/default/files/resources/UEFI_Spec_2_10_Aug29.pdf#page=197).

Không cộng vùng bảo vệ ấy vào tổng dung lượng phân vùng GPT. Nếu thấy đồng thời thông tin MBR/GPT bất thường, cần xác định đó là protective MBR bình thường hay metadata xung đột; không tự chọn bảng theo số phân vùng trông quen hơn.

## 9. Đọc MBR/DOS: primary, extended và logical

Công cụ có thể ghi:

```text
Disklabel type: dos
```

Trong ngữ cảnh này, `dos` là tên kiểu bảng MBR, không chứng minh máy đang chạy hệ điều hành DOS.

MBR có bốn ô mô tả primary ở đầu. Một ô có thể dùng làm extended container để chứa các logical partition qua chuỗi mô tả mở rộng. Trên Linux, các ô primary dùng số `1–4`; logical thường bắt đầu từ `5`. [Kiểu bảng DOS/MBR trong fdisk](https://man7.org/linux/man-pages/man8/fdisk.8.html).

Ví dụ giả định trên đĩa `16 GiB`, logical sector `512` byte:

```text
Disklabel type: dos

Device     Boot   Start      End  Sectors Id Type
/dev/vdc1  *       2048  1050623  1048576 83 Linux
/dev/vdc2      1050624 33552383 32501760  f W95 Ext'd (LBA)
/dev/vdc5      1052672 11538431 10485760 83 Linux
/dev/vdc6     11540480 22026239 10485760 83 Linux
```

Tên và bố cục chỉ phục vụ phân tích, không phải đề xuất chia ổ.

### Đọc từng vai trò

- `vdc1` dùng một entry primary và có cờ legacy boot trong ví dụ.
- `vdc2` là container extended.
- `vdc5`, `vdc6` là các logical partition nằm trong container đó.
- Không có `vdc3`/`vdc4` trong đầu ra không tự chứng minh thiếu phân vùng; các ô tương ứng có thể không dùng.

Số `5` không có nghĩa đây là vùng dữ liệu thứ năm theo thứ tự vị trí. Số phân vùng gắn với cấu trúc entry/chuỗi, không thay cột `Start`.

### Quan hệ chứa không phải lỗi chồng lấn

`vdc2` có phạm vi bao trùm `vdc5` và `vdc6` theo thiết kế extended. Không cộng `32501760` sector của container với các sector logical rồi báo tổng dung lượng đã cấp độc lập.

Sơ đồ:

```text
Toàn đĩa
  primary vdc1
  extended vdc2
    metadata mở rộng và khoảng đệm
    logical vdc5
    metadata/khoảng đệm
    logical vdc6
    phần còn lại của container
```

Cần phân biệt việc hai vùng dữ liệu cùng cấp thực sự giao nhau với việc logical nằm trong container. Phần mềm kiểm tra bảng hiểu cấu trúc đó; một script chỉ so mọi cặp interval mà không biết loại có thể báo sai.

Đầu ra thông thường không nhất thiết in từng sector mô tả mở rộng. Nếu đang điều tra hư hỏng chuỗi, phải dùng quy trình chuyên sâu, không suy mọi khoảng trong container đều là vùng dữ liệu tự do.

### Đọc Id và Boot

`Id 83` hoặc tên `Linux` là loại trong bảng MBR, không chứng minh hệ thống tệp bên trong là ext4. Một vùng có thể đã đổi nội dung nhưng mã loại chưa được cập nhật.

Dấu `*` ở cột `Boot` là cờ legacy boot được trình bày. Nó không chứng minh kernel hiện tại được nạp từ phân vùng đó, không xác nhận có bootloader hợp lệ và không thay được kiểm tra chế độ boot của phiên đang chạy.

Khi giải thích một ảnh chụp, chỉ kết luận điều bảng đã nêu: entry, loại, cờ và vị trí. Câu hỏi về nội dung hoặc đường khởi động cần bằng chứng khác.

## 10. Giới hạn MBR và cách so sánh với GPT

Các trường LBA/độ dài truyền thống của MBR dùng số `32` bit. Với đơn vị logical sector `512` byte, thang dung lượng `2^32 × 512` là `2 TiB`. Đây là nguồn của giới hạn khoảng `2 TiB` thường được nhắc tới với MBR trong cấu hình này.

Nếu đơn vị là `4096` byte, cùng số khối tương ứng `16 TiB` về phép nhân. Điều đó không biến MBR thành lựa chọn tương thích chung cho đĩa lớn: firmware, công cụ, hệ điều hành và đường kết nối còn phải xử lý được bố cục đó. Không dùng con số `16 TiB` để bỏ qua yêu cầu hỗ trợ cụ thể.

GPT dùng LBA rộng hơn và không dùng cấu trúc extended/logical của MBR. Khi so sánh thực tế, tập trung vào các khác biệt giúp đọc:

| Điểm đọc | MBR/DOS | GPT |
|---|---|---|
| Vùng mô tả phân vùng | Entry primary và có thể có chuỗi mở rộng | Mảng entry do header mô tả |
| Số entry | Bốn ô primary; extended có thể chứa logical | Đọc sức chứa mảng, không mặc định luôn 128 |
| Loại | Mã kiểu MBR | Type GUID |
| Định danh | Cơ chế theo kiểu bảng/công cụ | Disk GUID và GUID riêng của phân vùng |
| Bản dự phòng metadata | Không có cặp chính/dự phòng chuẩn giống GPT | Có cấu trúc chính/dự phòng |
| Đọc vị trí | LBA và độ dài; công cụ có thể in End | Start/End LBA |
| Cờ/tên | Cờ legacy và loại theo bảng | Attributes và tên riêng |

Một bảng còn hoạt động không cần chuyển đổi chỉ để hoàn thành bài. Đọc đúng cấu trúc hiện tại là mục tiêu trước khi xem xét thiết kế bố cục mới.

### GPT không đồng nghĩa phiên hiện tại boot UEFI

GPT là kiểu bảng; UEFI là cơ chế firmware/khởi động. GRUB và GNU/Linux có thể dùng GPT trong cấu hình BIOS được hỗ trợ, với BIOS Boot Partition cho mục đích tương ứng. [GPT với BIOS trong tài liệu GRUB](https://www.gnu.org/software/grub/manual/grub/grub.pdf#page=24).

Vì vậy:

- `Disklabel type: gpt` không chứng minh Ubuntu hiện boot UEFI.
- `EFI System` không chứng minh phân vùng đó đã được dùng trong lần boot này.
- `BIOS boot` không phải tên khác của EFI System Partition.
- Đường gắn `/boot/efi` là dữ kiện về mount, không thay tất cả dữ kiện về đường firmware đã chọn.

Nếu nhiệm vụ yêu cầu xác định boot mode, dùng thông tin của phiên đang chạy và nền tảng trong đúng phạm vi. Bài đọc bảng không cần cài lại bootloader hoặc đổi cờ để làm các trường “khớp” theo một quy tắc rút gọn.

## 11. Đối chiếu sector bằng blockdev

`blockdev` có cả lệnh hỏi và lệnh thay đổi. Trong bài, chỉ dùng các lệnh `--get...` được nêu, không dùng `--set...`, `--flushbufs` hoặc `--rereadpt`.

Với đĩa đã xác minh:

```bash
sudo blockdev --getsize64 /dev/sdb
sudo blockdev --getss /dev/sdb
sudo blockdev --getpbsz /dev/sdb
sudo blockdev --getsz /dev/sdb
```

| Cờ | Dữ kiện trả về |
|---|---|
| `--getsize64` | Dung lượng theo byte |
| `--getss` | Logical sector theo byte |
| `--getpbsz` | Physical sector theo byte |
| `--getsz` | Dung lượng theo đơn vị cố định 512 byte |

Điểm cuối rất quan trọng: `--getsz` không đổi đơn vị thành logical sector `4096` trên 4Kn. `--getbsz` lại không phải cách thay thế để xác định topology. [blockdev(8)](https://man7.org/linux/man-pages/man8/blockdev.8.html).

### Cùng dung lượng, số “sector” khác nhau có thể đều đúng

Giả sử một đĩa có:

```text
Dung lượng:           21 474 836 480 byte
Logical sector:       4 096 byte
Physical sector:      4 096 byte
```

Số logical sector:

```text
21 474 836 480 / 4 096 = 5 242 880
```

Số đơn vị `512` byte do `--getsz`:

```text
21 474 836 480 / 512 = 41 943 040
```

Hai số khác nhau `8` lần nhưng cùng mô tả `20 GiB`. Không chọn số “lớn hơn” làm đúng hơn và không gọi số nhỏ hơn là dung lượng đã mất.

Khi báo cáo, ghi nhãn:

```text
5 242 880 logical sector × 4 096 byte
41 943 040 đơn vị 512 byte
```

Không viết chung “đĩa có 41 943 040 sector” mà bỏ nguồn và đơn vị.

### Ví dụ một phân vùng 512 MiB trên 4Kn

Với bảng/công cụ xác nhận đơn vị logical `4096` byte:

```text
Start = 256
End   = 131 327
```

Tính:

```text
N = 131 327 - 256 + 1 = 131 072 logical sector
Dung lượng = 131 072 × 4 096 = 536 870 912 byte = 512 MiB
Offset đầu = 256 × 4 096 = 1 048 576 byte = 1 MiB
```

Đây là cùng offset và dung lượng byte với ví dụ `Start=2048` trên logical `512`, dù số LBA khác nhau. Không chép nguyên Start/End từ hai môi trường mà bỏ qua sector size.

## 12. Một số giao diện Linux dùng đơn vị 512 byte cố định

Khi dùng `partx --show` để xem bảng, các cột sector của nó dùng đơn vị `512` byte theo tài liệu công cụ, trong khi cột `SIZE` có cách trình bày riêng. Ví dụ chỉ đọc:

```bash
sudo partx --show --output NR,START,END,SECTORS,SIZE /dev/sdb
```

`partx` còn có các chế độ thêm/xóa/cập nhật thông tin phân vùng của kernel; chúng thay trạng thái kernel dù không ghi bảng lên đĩa. Trong bài chỉ dùng `--show`. [partx(8)](https://man7.org/linux/man-pages/man8/partx.8.html).

Với phân vùng `512 MiB` trên 4Kn ở phần trước, có thể đối chiếu các đơn vị:

| Đại lượng | Theo logical 4096 byte | Theo đơn vị 512 byte |
|---|---:|---:|
| Offset bắt đầu | 256 | 2048 |
| Độ dài | 131072 | 1048576 |
| End bao gồm | 131327 | 1050623 |

Phép chuyển End không phải chỉ lấy `131327 × 8`. Mỗi logical sector chứa `8` đơn vị nhỏ; đơn vị cuối bao gồm là:

```text
(131 327 + 1) × 8 - 1 = 1 050 623
```

Đổi địa chỉ đầu và độ dài trước, rồi tính End theo đúng quy tắc là cách ít nhầm hơn.

### Không lấy tên trường làm bằng chứng đơn vị

Một số thuộc tính block trong sysfs cũng dùng đơn vị `512` byte cho vị trí/kích thước theo ABI. Khi đọc trực tiếp, tra mô tả chính thuộc tính đó; không lấy logical sector của đĩa nhân vào mọi trường có tên `size` hoặc `start`. [ABI sysfs-block](https://github.com/torvalds/linux/blob/master/Documentation/ABI/stable/sysfs-block).

Không cần đọc raw sysfs để hoàn thành bài. Các lệnh được nêu giúp giữ nguồn và đơn vị rõ hơn cho người mới.

Đầu ra `sfdisk --dump` hoặc JSON cũng cần giữ trường đơn vị/sector size được cung cấp. Các phiên bản có thể khác cách xuất trường; nếu thiếu thông tin, bổ sung từ nguồn đã xác minh thay vì đoán.

### Ảnh đĩa và bridge cần thêm ngữ cảnh

Một tệp ảnh raw không tự mang đủ thông tin cho mọi công cụ suy ra sector size của thiết bị gốc. Nếu công cụ mặc định `512` nhưng ảnh được tạo từ bố cục logical `4096`, cách diễn giải có thể sai.

Tương tự, một bridge/controller có thể làm cách trình bày logical sector thay đổi so với đường kết nối trước đó. Nếu cùng dữ liệu mà bảng bỗng không được nhận diện sau chuyển vỏ hoặc đường truy cập, thu sector size và lịch sử kết nối trước khi kết luận metadata đã mất.

Không dùng cờ cưỡng ép sector size trên block device thật chỉ để công cụ hiện một bảng “đẹp”. Đó là thay đổi giả định đọc cần chuyên môn và bằng chứng riêng, không phải cách sửa bảng.

## 13. Alignment: đọc ranh giới byte, không chỉ nhìn số đẹp

Alignment mô tả việc ranh giới phân vùng phù hợp với các khối/topology bên dưới. Trong trường hợp đơn giản, giả sử offset căn chỉnh của thiết bị là `0`:

```text
Offset đầu theo byte = Start × logical-sector-size
```

Nếu cần xét ranh giới physical `4096` byte:

```text
Offset đầu chia hết cho 4096 -> phù hợp ranh giới này trong giả định đã cho
```

Ví dụ logical `512`, physical `4096`, offset `0`:

```text
Start 2048:
2048 × 512 = 1 048 576
1 048 576 chia hết cho 4096

Start 63:
63 × 512 = 32 256
32 256 không chia hết cho 4096
```

Không suy `Start=63` luôn là dữ liệu hỏng. Nó có thể thuộc bố cục cũ. Quan sát cảnh báo và nhu cầu vận hành trước khi thiết kế một thay đổi di chuyển dữ liệu.

### 1 MiB khác 2048 sector

Ranh giới `1 MiB` là `1048576` byte:

```text
Logical 512 byte:  1 MiB / 512  = 2048 LBA
Logical 4096 byte: 1 MiB / 4096 = 256 LBA
```

Vì vậy “căn theo 2048 sector” không phải cách diễn đạt độc lập với sector size. Đĩa 4Kn bắt đầu ở LBA `2048` là offset `8 MiB`, không phải `1 MiB`.

Thông tin minimum/optimal I/O và alignment offset có thể yêu cầu phân tích thêm, đặc biệt với RAID/lớp ánh xạ. Công cụ hiện đại dùng topology để chọn bố cục; phép chia hết đơn giản không thay được mọi ràng buộc của toàn storage stack.

### End là địa chỉ bao gồm

Nếu muốn xét ranh giới sau vùng, dùng `(End + 1) × L`. End chia dư một cách quen thuộc có thể hoàn toàn phù hợp vì nó là sector cuối nằm trong vùng, không phải sector đầu của vùng kế tiếp.

Ví dụ logical `512`:

```text
End = 1 050 623
Ranh giới sau vùng = 1 050 624 × 512
```

Đừng yêu cầu chính End luôn chia hết cho `2048`. Điều đó nhầm địa chỉ cuối bao gồm với ranh giới loại trừ.

### Xem align-check nếu công cụ có sẵn

GNU Parted có chế độ kiểm tra alignment của đầu phân vùng. Ví dụ sau chỉ phù hợp với đĩa và số phân vùng đã nhận diện:

```bash
sudo parted /dev/sdb align-check minimal 1
sudo parted /dev/sdb align-check optimal 1
```

Đọc kết quả theo topology mà công cụ có; thiếu dữ liệu topology giới hạn ý nghĩa kết luận. Không chấp nhận đề nghị sửa metadata nếu xuất hiện trong quá trình xem. [align-check trong GNU Parted](https://www.gnu.org/s/parted/manual/parted.pdf#page=8).

Không di chuyển đầu một phân vùng đang có dữ liệu để làm mất cảnh báo trong bài đọc này. Alignment là một phát hiện cần đánh giá, không phải giấy phép thay đổi vị trí dữ liệu.

## 14. Phân biệt loại phân vùng, PARTUUID và UUID hệ thống tệp

Một cách xem các nhóm trường, nếu phiên bản hỗ trợ:

```bash
lsblk -o NAME,TYPE,PTTYPE,PARTTYPE,PARTUUID,PARTLABEL
lsblk -o NAME,TYPE,FSTYPE,UUID,LABEL,MOUNTPOINTS
```

Chia thành hai nhóm giúp đọc trên terminal hẹp. Nếu tên cột không được hỗ trợ, xem trợ giúp và ghi giới hạn của bản cài đặt.

| Trường | Thuộc lớp nào? | Cách diễn giải |
|---|---|---|
| `PTTYPE` | Bảng | Kiểu bảng được nguồn nhận diện |
| `PARTTYPE` | Entry phân vùng | Mã loại/Type GUID theo bảng |
| `PARTUUID` | Định danh phân vùng | Định danh được trình bày theo kiểu bảng |
| `PARTLABEL` | Tên trong bảng, khi hỗ trợ | Tên phân vùng GPT, không phải label hệ thống tệp |
| `FSTYPE` | Nội dung | Kiểu nội dung nhận diện được |
| `UUID` | Nội dung/hệ thống tệp tương ứng | Định danh của lớp đó |
| `LABEL` | Nội dung/hệ thống tệp tương ứng | Nhãn của lớp đó |
| `MOUNTPOINTS` | Trạng thái sử dụng | Điểm gắn quan sát được trong phạm vi hiện tại |

`PARTUUID` trên GPT gắn với GUID riêng của entry phân vùng; trên MBR, Linux có cách biểu diễn định danh phù hợp kiểu bảng đó, không biến MBR thành GPT chỉ vì có cột `PARTUUID`.

Ví dụ cách ghi bằng các ký hiệu:

```text
Bảng:       GPT, Disk GUID = D
Phân vùng:  Type GUID = T, Unique GUID/PARTUUID = P, PARTLABEL = data
Nội dung:   ext4, UUID = F, LABEL = archive
Điểm gắn:   /srv/archive
```

`D`, `T`, `P` và `F` là ký hiệu khác vai trò, không phải giá trị để gõ vào lệnh. Đổi nhãn của hệ thống tệp không tự đổi tên GPT; tạo lại hệ thống tệp có thể thay UUID của nội dung mà không nhất thiết thay GUID phân vùng.

### Không suy nội dung từ loại hoặc tên

Một phân vùng có Type `Linux filesystem` có thể chứa ext4, một kiểu nội dung khác hoặc dữ liệu không được công cụ hiện tại nhận diện. Một phân vùng có tên `backup` không tự là bản sao lưu đúng hoặc còn cập nhật.

Nếu cần đối chiếu nội dung trên một node đã xác minh, `blkid` là công cụ bổ sung:

```bash
sudo blkid -p /dev/sdb1
```

`-p` dùng chế độ probe thấp, khác việc lấy thông tin có thể được cache ở một số cách gọi. Nó giúp nhận diện metadata nội dung/bảng theo khả năng công cụ, không kiểm tra toàn bộ tính toàn vẹn hệ thống tệp. [blkid(8)](https://man7.org/linux/man-pages/man8/blkid.8.html).

Không có `FSTYPE` hoặc kết quả probe chưa rõ không cho phép ghi đè. Phân vùng có thể là lớp nền, dữ liệu ứng dụng trực tiếp hoặc chứa nội dung không nằm trong tập nhận diện được.

Không đưa nhãn hoặc đầu ra thiết bị vào `eval` hay coi chúng là lệnh shell. Đó là dữ liệu đọc từ đối tượng đang khảo sát.

### Sau clone, định danh có thể trùng

Một bản clone có thể giữ nguyên định danh trên đĩa và nội dung. Nếu nối cả bản gốc lẫn bản sao vào cùng môi trường, một số phép tra theo UUID/PARTUUID có thể không phân biệt mục tiêu theo cách người dùng dự kiến.

Trong bài đọc, ghi nhận các giá trị và bối cảnh. Không tự sinh lại GUID hay UUID để “làm sạch”: các tham chiếu boot, mount hoặc ứng dụng có thể phụ thuộc chúng.

Định danh giúp quản lý ổn định hơn tên `/dev/sdX` khi được dùng đúng, nhưng không thay bước kiểm tra rằng bạn đang nhìn đúng bản/đúng đường thiết bị.

## 15. Ba loại “dung lượng trống” cần tách riêng

| Cách nói | Phạm vi thật sự |
|---|---|
| Chưa được chia phân vùng | Khoảng trong bố cục chưa thuộc entry phân vùng tương ứng |
| Chưa cấp trong lớp quản lý volume | Dung lượng bên trong LVM/RAID/thin hoặc cơ chế khác |
| Còn trống trong hệ thống tệp | Khả năng chứa thêm dữ liệu theo quản lý của hệ thống tệp |

Ví dụ một phân vùng `100 GiB` chứa một volume group. Trong đó còn `20 GiB` chưa cấp logical volume. Một logical volume `60 GiB` lại có hệ thống tệp còn `10 GiB` khả dụng. Ba số không nằm cùng cấp.

Bảng phân vùng chỉ cho biết phạm vi `100 GiB` đã được phân chia. Nó không suy ra ngay còn `30 GiB` có thể dùng chung bằng cách cộng `20+10`; còn phải xác định mục tiêu, lớp và chính sách.

Tương tự, sau khi tăng dung lượng đĩa ảo, `fdisk -l` có thể thấy đĩa lớn hơn nhưng phân vùng vẫn giữ End cũ. Điều đó chưa chứng minh hệ thống tệp đã được mở rộng hoặc ứng dụng đã có thêm chỗ.

### Khoảng chưa chia không có nghĩa chưa từng ghi

Một entry bị xóa có thể làm vùng hiện tại trở thành chưa chia dù byte dữ liệu cũ vẫn còn. Một vùng usable chưa cấp theo GPT không tự xác nhận đủ điều kiện tái sử dụng trong mọi tình huống.

Trong điều tra dữ liệu, thông tin bảng là một lớp bằng chứng. Không dùng nó thay lịch sử sử dụng hoặc bản sao dữ liệu.

Bài chỉ đọc không chạy discard, xóa signature hoặc ghi số không vào các khoảng này. Các thao tác đó thay dữ liệu và không cần thiết để tính kích thước.

### Không cộng chồng các lớp

Nếu `lsblk` có:

```text
disk
  partition
    crypt
      lvm
```

thì cùng một không gian nền có thể được trình bày ở nhiều tầng. Cộng các `SIZE` không cho tổng dung lượng độc lập.

Nếu bảng MBR có extended container, áp dụng cùng tư duy quan hệ chứa. Nếu multipath tạo nhiều đường tới cùng tài nguyên, lại cần xác định quan hệ đường–đối tượng. Trước khi cộng, trả lời “mỗi hàng có phải một vùng độc lập của cùng cấp đang tính không?”.

## 16. Bảng trên đĩa và trạng thái kernel có thể khác thời điểm

`fdisk -l` hoặc `sfdisk --dump` phân tích metadata của đối tượng được đọc. `lsblk` phản ánh đối tượng block và thông tin kernel/udev hiện có. Nếu một thay đổi trước đó chưa được kernel tiếp nhận hoặc nguồn dữ liệu chưa cập nhật, hai góc nhìn có thể không trùng hoàn toàn.

Trong bài, bạn không thực hiện thay đổi. Nếu thấy khác biệt, kiểm tra:

1. Có đang đọc cùng đĩa/node và cùng phạm vi không?
2. Hai đầu ra có cùng thời điểm tương ứng không?
3. Đơn vị và sector size đã được giữ đầy đủ chưa?
4. Có hoạt động thay đổi bảng/volume từ thành phần khác không?
5. Có cảnh báo, lỗi đọc hoặc một lớp ánh xạ làm cách nhìn khác nhau không?

Không gọi ngay lệnh reread hoặc update để “đồng bộ ảnh”. Các lệnh như `blockdev --rereadpt` hoặc `partx --update` thay trạng thái kernel và có thể liên quan đối tượng đang dùng. Chúng không thuộc việc xem trong bài này.

Một ảnh chụp thu giữa lúc có thay đổi không phải bản mô tả nguyên tử của toàn storage stack. Ghi hạn chế và phối hợp để có một mốc quan sát ổn định.

### Kiểm tra cấu trúc không đồng nghĩa kiểm tra dữ liệu

Một chế độ verify bảng, nếu dùng theo tài liệu cục bộ, tập trung vào tính nhất quán cấu trúc mà công cụ hỗ trợ. Thành công không chứng minh:

- Tất cả sector dữ liệu đọc được.
- Hệ thống tệp không có lỗi.
- Nội dung ứng dụng nhất quán.
- Không có lỗi phần cứng.
- Máy chắc chắn khởi động được.

Không chạy sửa hệ thống tệp chỉ vì có một cảnh báo bảng; cũng không bỏ qua cảnh báo bảng chỉ vì một thư mục đang đọc được. Hai lớp có tiêu chí riêng.

## 17. Đọc cảnh báo GPT và MBR theo bằng chứng

| Thông báo/tình huống | Điều cần hiểu ban đầu | Hướng quan sát |
|---|---|---|
| Backup GPT không ở cuối đĩa hiện tại | Có thể liên quan thay đổi dung lượng/clone hoặc metadata khác | Ghi dung lượng mới/cũ nếu biết và thông báo đầy đủ |
| CRC header/mảng entry không khớp | Công cụ phát hiện vấn đề metadata tương ứng | Thu đầu ra, xác định nguồn đọc và trạng thái các bản |
| Primary hỏng nhưng backup đọc được | Có thêm nguồn metadata để điều tra | Không coi một bản đọc được là xác nhận mọi dữ liệu |
| Entry vượt dung lượng/usable | Có bất nhất phạm vi hoặc giả định đọc | Kiểm tra sector size, dung lượng và lịch sử thiết bị |
| Có signature MBR/GPT xung đột | Có thể có cấu trúc cũ hoặc kiểu đặc biệt | Không tự chọn Fix hoặc xóa signature |
| Phân vùng không theo thứ tự số trên đĩa | Số entry không nhất thiết theo vị trí | Sắp theo Start để hiểu, chưa cần ghi lại |
| Không nhận diện bảng | Sai đối tượng, ảnh/sector giả định, kiểu dùng trực tiếp hoặc hư hỏng | Nhận diện lớp trước khi kết luận đĩa trống |
| Cảnh báo alignment | Ranh giới không phù hợp topology đang báo | Ghi điều kiện; không di chuyển dữ liệu ngay |

### Sau mở rộng hoặc clone sang đĩa lớn hơn

Giả sử GPT của đĩa cũ được sao sang đối tượng lớn hơn. Vị trí backup metadata trong bản sao có thể còn phản ánh kích thước cũ. Công cụ có thể đề nghị chuyển nó ra cuối đối tượng mới.

Điều đó là một giả thuyết phù hợp với lịch sử clone/resize đã biết, không phải cách giải thích duy nhất cho mọi thông báo. Thu dung lượng, sector size, các entry và cảnh báo trước khi thiết kế bước sửa.

Chuyển backup GPT là ghi metadata. Dù công cụ gọi là “fix”, nó không thuộc bài chỉ đọc. Cần nhận diện đúng đĩa, hiểu lớp đang sử dụng, có phương án phục hồi và xác minh sau thay đổi trong quy trình riêng.

### CRC không thay bản sao dữ liệu

CRC giúp phát hiện sai khác trong cấu trúc được bao phủ. Nó không bảo vệ toàn bộ nội dung tệp của người dùng và không phải chữ ký xác thực nguồn gốc.

Tương tự, backup GPT là bản dự phòng metadata trong cùng không gian lưu trữ, không phải một bản sao lưu độc lập của dữ liệu. Cả đĩa hỏng hoặc ghi sai vùng có thể vượt quá những gì bản dự phòng đó cứu được.

Khi người khác nói “có backup rồi”, phải hỏi rõ đang nói backup GPT, bản dump bảng hay bản sao nội dung dữ liệu. Mỗi thứ phục vụ phạm vi khôi phục khác nhau.

### Không tự phục hồi từ bản có vẻ hợp lý

Một metadata cũ còn sót ở cuối đĩa có thể không mô tả bố cục hiện tại. Nếu bảng chính và bản dự phòng hoặc MBR/GPT không nhất quán, không lựa chọn chỉ bằng việc “bản này có đúng số phân vùng tôi nhớ”.

Ghi nhận trạng thái và lịch sử được biết. Phục hồi cần xác minh phạm vi dữ liệu cùng các nguồn bằng chứng khác, không chỉ ghi một bảng đẹp trở lại.

## 18. Báo cáo một bố cục đủ để người khác tính lại

Một bản ghi tối thiểu:

```text
Máy, môi trường và thời điểm:
Đối tượng đọc, lý do xác định đúng mục tiêu:
Công cụ và phiên bản:
Dung lượng byte:
Logical/physical sector:
Đơn vị từng nguồn đầu ra:
Kiểu bảng:
Định danh bảng/đĩa nếu được cung cấp:
First/Last usable của GPT nếu có:
Các phân vùng: số entry, loại, Start, End, độ dài:
Quan hệ extended/logical hoặc lớp ánh xạ:
Nội dung/điểm gắn quan sát được, ghi riêng:
Cảnh báo nguyên văn:
Phép tính đã đối chiếu:
Giới hạn và bước kiểm tra tiếp:
```

Không chỉ gửi ảnh có cột `Size` đã làm tròn. Nếu nhiệm vụ yêu cầu kiểm tra vị trí, người nhận cần Start/End nguyên, kích thước đơn vị và phạm vi thiết bị.

Với đầu ra JSON hoặc dump, giữ các trường mô tả nguồn thay vì chỉ lấy mảng phân vùng. Một tệp JSON bỏ mất sector size có thể trở nên mơ hồ khi được phân tích ở máy khác.

Báo rõ bản ghi là chỉ đọc, thời điểm thu và phần chưa xác minh. “Bảng có hai entry hợp lệ theo quan sát” là kết luận khác với “ổ trống và có thể chia lại”.

## 19. Thực hành chỉ đọc trên Ubuntu

Bạn có thể quan sát một đĩa được phép đọc trên máy hiện tại hoặc dùng các ca số liệu ở phần sau. Không cần cấp thêm một đĩa trống, tạo ảnh, phân vùng hay mount để hoàn thành bài.

### Bước 1: ghi phạm vi và chọn đối tượng

Thu phiên bản công cụ cùng cây block. Chọn một đối tượng toàn đĩa có đủ thông tin để nhận diện. Nếu có nhiều ứng viên không phân biệt được, ghi hạn chế và chưa chọn ngẫu nhiên.

Đánh dấu rõ bạn đang ở máy vật lý, máy ảo hay container. Nếu node hoặc quyền đọc bị giới hạn, dừng ở ảnh mẫu hoặc phần thông tin đọc được; không mở rộng đặc quyền của môi trường chỉ để làm đầy bảng.

### Bước 2: đọc phần đầu và các entry

Dùng chế độ liệt kê đã nêu:

```bash
sudo fdisk -l /dev/sdb
```

Thay `/dev/sdb` bằng đĩa đã xác minh. Ghi cả dung lượng, `Units`, logical/physical sector, kiểu bảng và các hàng phân vùng.

Nếu không có bảng được nhận diện, ghi nguyên kết quả. Đừng tạo GPT/MBR mới để “làm bài tiếp”. Hãy xét xem đối tượng có dùng trực tiếp cho một lớp khác hoặc có vấn đề cần điều tra không.

### Bước 3: tính lại một entry

Chọn một phân vùng có Start/End rõ:

```text
S:
E:
N theo phép tính E - S + 1:
N công cụ báo:
Byte = N × kích thước đơn vị đã xác minh:
Offset đầu:
```

Nếu dùng MBR extended, chọn một vùng dữ liệu hoặc ghi rõ đây là container; đừng cộng mọi entry vào cùng tổng.

Nếu các số không khớp, kiểm tra đơn vị, dấu làm tròn và đầu ra có bị cắt trước khi kết luận bảng hỏng.

### Bước 4: đối chiếu byte và sector size

Khi đủ quyền đọc:

```bash
sudo blockdev --getsize64 /dev/sdb
sudo blockdev --getss /dev/sdb
sudo blockdev --getpbsz /dev/sdb
sudo blockdev --getsz /dev/sdb
```

Ghi nhãn đúng cho mỗi kết quả. Đối chiếu:

```text
getsize64 / getss -> số logical sector theo thông tin thiết bị
getsz × 512      -> dung lượng byte để đối chiếu với getsize64
```

Dòng thứ hai ở đây chỉ quan hệ toán học của `--getsz` đã nêu, không phải lệnh `--getsize` cũ. Trong ghi chép, dùng đầy đủ tên cờ để tránh nhầm.

Không dùng `--set...` hoặc reread. Các lệnh hỏi là đủ cho phần này.

### Bước 5: xem một góc nhìn metadata khác

Nếu có `sfdisk`, in dump hoặc JSON của đúng đĩa. Đối chiếu kiểu bảng, các entry và trường đơn vị.

Nếu dùng `partx --show` bổ sung, ghi rõ các cột sector `512` byte và chuyển về byte trước khi so với một nguồn dùng logical `4096`.

Không đưa đầu ra dump trở lại công cụ. Phân tích một bản mô tả không cần “thử restore” để xác minh.

### Bước 6: viết giới hạn kết luận

Trả lời ngắn:

- Tôi đã xác định đối tượng bằng những thuộc tính nào?
- Bảng được nhận diện là gì?
- Những đơn vị sector nào đã xuất hiện?
- Một phân vùng có vị trí và kích thước byte bao nhiêu?
- Có quan hệ chứa hoặc lớp ánh xạ nào cần tránh cộng trùng?
- Có cảnh báo hay dữ kiện mâu thuẫn nào chưa giải quyết?
- Điều gì còn chưa biết về nội dung, dữ liệu và boot?

Một báo cáo đạt yêu cầu có thể kết thúc bằng “chưa đủ dữ kiện để đánh giá tính toàn vẹn dữ liệu”. Bài không cần biến một lần đọc bảng thành cam kết phục hồi hoặc sẵn sàng thay đổi.

## 20. Tình huống tự đối chiếu: bố cục GPT nhỏ

Đây là ca giả định độc lập. Đĩa thử có:

```text
Dung lượng byte:        67 108 864
Logical sector:        512 byte
Physical sector:       4096 byte
Tổng logical sector:   131 072
Kiểu bảng:             GPT
First usable LBA:      34
Last usable LBA:       131 038
```

Các entry đang dùng:

| Phân vùng | Start | End | Sectors |
|---|---:|---:|---:|
| P1 | 2048 | 34815 | 32768 |
| P2 | 34816 | 100351 | 65536 |

Đề xác nhận không có entry nào khác và hai vùng không thuộc quan hệ container. Các mốc usable là dữ kiện cho bài, không yêu cầu tự dò raw metadata.

### Câu hỏi

1. Dung lượng đĩa là bao nhiêu MiB?
2. LBA cuối toàn đĩa là bao nhiêu? Nó có bằng Last usable LBA không?
3. Tính kích thước P1 và P2 theo byte/MiB.
4. P1 bắt đầu tại offset bao nhiêu byte?
5. Có khoảng hở giữa P1 và P2 không?
6. Có bao nhiêu sector usable chưa chia trước P1 và sau P2?
7. Vì sao không tính toàn bộ phần ngoài P1/P2 là vùng có thể cấp ngay?
8. Với giả định alignment offset bằng `0`, đầu P1 có phù hợp ranh giới physical `4096` không?
9. Các dữ kiện có cho biết hệ thống tệp của P1/P2 hoặc số byte dữ liệu người dùng đang dùng không?
10. Việc GPT có cấu trúc dự phòng có thay được bản sao dữ liệu người dùng không?

### Tự đối chiếu

1. `67108864 / 1048576 = 64 MiB`.
2. LBA cuối là `131072 - 1 = 131071`. Last usable là `131038` theo đề, khác vì phần cuối còn có metadata/vùng dành cho bố cục.
3. P1: `34815 - 2048 + 1 = 32768` sector, nhân `512` được `16777216 byte = 16 MiB`. P2: `100351 - 34816 + 1 = 65536` sector, tương ứng `33554432 byte = 32 MiB`.
4. `2048 × 512 = 1048576 byte = 1 MiB`.
5. Không: `34816 = 34815 + 1`.
6. Trước P1: `2047 - 34 + 1 = 2014` sector. Sau P2: `131038 - 100352 + 1 = 30687` sector.
7. Ngoài hai vùng còn có phần ngoài usable; bảng chỉ cho phép xét khoảng usable chưa được entry cấp theo dữ kiện. Nội dung cũ của khoảng chưa chia cũng chưa được kiểm tra.
8. Có trong giả định: `1048576` chia hết cho `4096`. Điều này không tự đánh giá hết mọi lớp topology khác.
9. Không. Đề cho bố cục phân vùng, không cho nội dung hoặc thống kê hệ thống tệp.
10. Không. Đó là dự phòng metadata trong cùng đĩa, khác bản sao dữ liệu độc lập.

Có thể kiểm đếm toàn không gian theo đơn vị sector của đề:

```text
Ngoài usable đầu:       34
Usable trước P1:      2014
P1:                  32768
P2:                  65536
Usable sau P2:       30687
Ngoài usable cuối:      33
Tổng:               131072
```

Phép cộng này kiểm tra cách phân loại số liệu của bài toán. Nó không phải yêu cầu đọc/ghi từng sector hoặc chứng minh mỗi vùng chứa loại nội dung nào.

## 21. Tình huống tự đối chiếu: hai đầu ra lệch hệ số 8

Ca này độc lập với GPT nhỏ phía trên. Một đĩa có dung lượng `20 GiB`, logical/physical đều `4096` byte. Công cụ A ghi rõ dùng logical sector của đĩa và mô tả một phân vùng:

```text
Start = 256
End = 131327
Sectors = 131072
```

Công cụ B ghi rõ dùng đơn vị sector cố định `512` byte và mô tả cùng vùng:

```text
Start = 2048
End = 1050623
Sectors = 1048576
```

`blockdev --getsize64` cho toàn đĩa là `21474836480`, còn `blockdev --getsz` cho toàn đĩa là `41943040`.

### Câu hỏi

1. Hai công cụ có nhất thiết mâu thuẫn về vị trí phân vùng không?
2. Tính offset đầu và dung lượng vùng từ mỗi đầu ra.
3. Vì sao không đổi End bằng phép nhân trực tiếp `131327 × 8`?
4. Tổng logical sector của đĩa là bao nhiêu?
5. Tại sao `getsz` không trả cùng số đó?
6. Có nên đổi sector size bằng một cờ override để ép hai bảng hiện số giống nhau không?

### Tự đối chiếu

Hai nguồn nhất quán theo dữ kiện. A:

```text
Offset đầu = 256 × 4096 = 1 048 576 byte
Dung lượng = 131072 × 4096 = 536 870 912 byte
```

B:

```text
Offset đầu = 2048 × 512 = 1 048 576 byte
Dung lượng = 1048576 × 512 = 536 870 912 byte
```

Đổi End phải giữ ý nghĩa bao gồm:

```text
(131327 + 1) × 8 - 1 = 1050623
```

Tổng logical sector của đĩa là:

```text
21474836480 / 4096 = 5242880
```

`getsz` dùng đơn vị `512` byte nên trả `41943040`. Không cần ép sector size hoặc sửa bảng; vấn đề được giải quyết bằng đọc đúng nguồn và đơn vị. Một bản báo cáo chỉ giữ các số mà bỏ dòng đơn vị đã tạo ra sự mơ hồ không cần thiết.

## 22. Tình huống tự đối chiếu: extended container

Một đĩa MBR độc lập có các vùng sau, cùng đơn vị logical sector `512` byte:

```text
Primary P1:     Start 2048,     End 1050623
Extended P2:    Start 1050624,  End 33552383
Logical P5:     Start 1052672,  End 11538431
Logical P6:     Start 11540480, End 22026239
```

Đề xác nhận P5/P6 nằm trong P2 theo cấu trúc extended hợp lệ đang được đọc. Không có dữ liệu về hệ thống tệp hoặc mức sử dụng.

### Câu hỏi

1. Có thể cộng kích thước P2, P5 và P6 như ba vùng dữ liệu độc lập không?
2. P2 chứa P5/P6 có tự là lỗi chồng lấn không?
3. Vì sao có số `5`, `6` khi các ô `3`, `4` không được dùng trong mô tả?
4. Tính kích thước mỗi logical partition theo GiB.
5. Có được coi mọi khoảng hở trong extended là vùng không có metadata/dữ liệu không?

### Tự đối chiếu

Không cộng container với các vùng bên trong. Quan hệ chứa ở đây là dữ kiện hợp lệ, khác giao nhau bất thường của hai vùng dữ liệu cùng cấp. Số `1–4` thuộc các ô primary, còn logical được đánh số từ `5` trong mô hình Linux đã nêu.

Mỗi logical có:

```text
P5: 11538431 - 1052672 + 1 = 10485760 sector
P6: 22026239 - 11540480 + 1 = 10485760 sector
10485760 × 512 = 5368709120 byte = 5 GiB
```

Không suy mọi khoảng hở là chưa dùng; chuỗi metadata mở rộng và lịch sử dữ liệu cần được xem theo cấu trúc thật. Bảng tóm tắt chưa đủ để gắn nhãn an toàn cho từng sector ngoài vùng logical.

## 23. Bảng nhớ nhanh trước khi bàn giao

| Nhận định cần kiểm tra | Cách đối chiếu |
|---|---|
| “Có N sector” | Nguồn nào, mỗi đơn vị bao nhiêu byte? |
| “End trừ Start là độ dài” | Dùng `End - Start + 1` với đầu/cuối bao gồm |
| “Physical là 4096 nên nhân mọi LBA với 4096” | Xem logical và đơn vị cột đang đọc |
| “Start 2048 luôn là 1 MiB” | Chỉ đúng khi đơn vị là 512 byte |
| “GPT luôn có 128 phân vùng” | Phân biệt sức chứa entry với số entry dùng |
| “Có GPT nên đang boot UEFI” | Tách kiểu bảng với đường boot của phiên hiện tại |
| “Loại Linux nghĩa là ext4” | Đối chiếu nội dung bằng nguồn phù hợp |
| “PARTUUID và UUID là một” | Xác định lớp phân vùng và lớp nội dung |
| “Extended chồng logical là lỗi” | Đọc quan hệ container trước khi xét giao nhau |
| “Khoảng chưa chia là chưa có dữ liệu” | Bảng hiện tại không kiểm tra lịch sử byte dữ liệu |
| “Backup GPT là backup mọi thứ” | Phân biệt metadata dự phòng với bản sao dữ liệu |
| “Fix chỉ là xem lại” | Fix là thay đổi cần quy trình riêng |

Một bài đọc bảng hoàn chỉnh nêu được đúng đối tượng, kiểu bảng, đơn vị, phạm vi và quan hệ giữa các lớp. Khi có bất thường, giữ nguyên đầu ra cùng giả định đã kiểm tra để bước chẩn đoán tiếp theo có cơ sở, thay vì ghi một cấu trúc mới lên đĩa chỉ để loại bỏ cảnh báo.
