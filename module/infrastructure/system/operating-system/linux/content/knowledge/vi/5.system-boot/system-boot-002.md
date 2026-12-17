# Phân biệt UEFI, BIOS, bảng phân vùng GPT và MBR

“Máy đang dùng UEFI hay BIOS?” và “đĩa dùng GPT hay MBR?” là hai câu hỏi khác nhau. Câu thứ nhất nói về cách firmware khởi động hệ thống; câu thứ hai nói về cách đĩa ghi bố cục phân vùng. Chúng thường xuất hiện thành các cặp quen thuộc nhưng không phải hai tên gọi cho cùng một thuộc tính.

Bài học thuộc chương Khởi động hệ thống của module OPERATING_SYSTEM_LINUX, lấy Ubuntu làm môi trường quan sát. Nội dung giúp nhận diện chế độ boot và cấu trúc đĩa trước khi cài, sửa đường khởi động hoặc chuẩn bị dual boot. Các lệnh thực hành chỉ đọc thông tin, không chuyển đổi bảng phân vùng hay cài lại bootloader.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt firmware, bootloader, bảng phân vùng và hệ thống tệp.
- Giải thích luồng khởi động khái quát của BIOS legacy và UEFI.
- So sánh đặc điểm MBR và GPT cùng các giới hạn cần hiểu đúng.
- Phân biệt EFI System Partition, BIOS Boot Partition và `/boot`.
- Xác định chế độ của phiên Ubuntu đang chạy và bảng phân vùng của từng đĩa bằng chứng cứ riêng.

## 1. Bốn lớp cần tách khi chẩn đoán

| Lớp | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Firmware/nền tảng khởi động | BIOS legacy, UEFI | Phần mềm đầu tiên của máy tìm và chạy thành phần tiếp theo như thế nào? |
| Bootloader | GRUB, thành phần khởi động Windows | Thành phần nào nạp hệ điều hành hoặc chuyển điều khiển tiếp? |
| Bảng phân vùng | MBR, GPT | Đĩa được chia thành những vùng nào? |
| Hệ thống tệp | FAT32, ext4, NTFS | Tệp bên trong một vùng được tổ chức ra sao? |

GPT không phải hệ thống tệp. Một đĩa GPT có thể chứa phân vùng FAT32, ext4, NTFS và nhiều kiểu vùng khác. Tương tự, FAT32 không tự chứng minh một phân vùng là EFI System Partition: còn cần kiểu phân vùng và vai trò trong bố cục khởi động.

Cũng không nhận diện chế độ boot từ giao diện firmware đẹp hay có chuột. Người dùng thường vẫn gọi màn hình thiết lập UEFI là “BIOS”; tên gọi giao tiếp đó không phải bằng chứng về chế độ hệ điều hành đã dùng để khởi động.

## 2. BIOS legacy: bắt đầu từ mã khởi động trên đĩa

Trong mô hình BIOS PC truyền thống, firmware khởi tạo phần cứng cần thiết, chọn thiết bị theo thứ tự boot và chuyển điều khiển tới mã khởi động đầu tiên trên thiết bị đó. Với đĩa có MBR, vùng đầu đĩa truyền thống chứa cả mã boot nhỏ và các bản ghi phân vùng.

Mã ban đầu quá nhỏ để chứa mọi chức năng của một bootloader hiện đại. GRUB có thể dùng các phần tiếp theo để nhận diện lưu trữ, đọc cấu hình và nạp nhân.

```text
BIOS legacy
    → mã khởi động đầu đĩa
    → các thành phần tiếp theo của bootloader
    → kernel + dữ liệu khởi động cần thiết
    → hệ điều hành
```

Đây là sơ đồ đơn giản cho đường khởi động từ đĩa, không mô tả mọi hình thức boot như PXE qua mạng. Nó cũng không có nghĩa mọi bootloader bắt buộc dùng đúng một cách đặt các giai đoạn.

Một firmware UEFI có thể cung cấp Compatibility Support Module (CSM) hoặc tùy chọn legacy. Nếu người dùng chọn đường legacy, hệ điều hành có thể khởi động theo cách BIOS dù phần cứng có khả năng UEFI. Khả năng hỗ trợ và chế độ thực sự đang dùng phải được ghi riêng.

### BIOS không buộc đĩa phải là MBR

GRUB và Linux có thể boot theo BIOS từ một đĩa GPT khi được bố trí phù hợp. Với tổ hợp này, GRUB thường dùng một BIOS Boot Partition để chứa phần cần thiết cho đường boot BIOS. Đây là ví dụ quan trọng để tránh đồng nhất “GPT = UEFI”. [Phần BIOS installation trong tài liệu GRUB](https://www.gnu.org/software/grub/manual/grub/grub.pdf).

## 3. UEFI: chạy tệp chương trình khởi động

UEFI cung cấp môi trường và giao diện chuẩn để firmware tìm, nạp ứng dụng EFI. Trên một cài Ubuntu UEFI thông thường, firmware có thể chọn một mục boot trỏ tới tệp EFI trên EFI System Partition; chuỗi tiếp theo đưa hệ thống tới GRUB và nhân Linux.

```text
UEFI firmware
    → mục boot/đường dẫn chương trình EFI
    → shim/GRUB theo cấu hình Ubuntu
    → kernel + dữ liệu khởi động cần thiết
    → hệ điều hành
```

Một mục firmware thường có tên hiển thị như `ubuntu` hoặc `Windows Boot Manager`. Tên mục là nhãn để lựa chọn; nội dung thực còn có đường dẫn thiết bị và tệp thực thi. Không coi chỉ một nhãn còn tồn tại là bằng chứng tệp đích vẫn có trên đĩa.

Ubuntu dùng GRUB cho nhiều cấu hình và hỗ trợ các đường khởi động legacy lẫn UEFI. Cài đặt hiện đại thường kết hợp UEFI và GPT, nhưng vẫn cần quan sát máy thực tế. [Giới thiệu GRUB2 của Ubuntu](https://ubuntu.com/os/docs/latest/explanation/system-management/boot-process/about-grub2/).

### Biến boot nằm ở đâu?

UEFI có các biến như `BootOrder`, các mục `Boot####`, mục hiện tại và tùy chọn cho lần boot kế tiếp. Chúng thường được giữ trong vùng lưu không mất khi tắt máy của firmware, không chỉ trong một tệp cấu hình GRUB trên đĩa.

Do đó, một bản sao tệp EFI có thể chưa tái tạo đầy đủ mọi mục boot của firmware; ngược lại, mục boot còn đó không cứu được tệp EFI đã mất. Khi sửa lỗi cần kiểm tra cả hai phía. [Hướng dẫn efibootmgr(8)](https://manpages.debian.org/bookworm/efibootmgr/efibootmgr.8.en.html).

### UEFI không đồng nghĩa Secure Boot đang bật

Secure Boot là cơ chế xác minh tin cậy trong môi trường UEFI. Một máy có thể đang boot UEFI nhưng Secure Boot tắt, hoặc Secure Boot không được cấu hình như bạn nghĩ.

Secure Boot cũng không tự mã hóa dữ liệu trên đĩa. Nó và mã hóa đĩa phục vụ những mục tiêu khác nhau. Trên Ubuntu, quá trình xác minh có liên quan tới các thành phần boot và mô-đun nhân theo chính sách hệ thống. [Tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

## 4. MBR: bố cục lâu đời và các giới hạn có điều kiện

MBR — Master Boot Record — thường chỉ vùng đầu đĩa truyền thống gồm thông tin khởi động và bảng phân vùng MBR. Trong mô hình MBR cổ điển, bảng chính có bốn mục phân vùng. Một mục có thể làm extended partition để chứa chuỗi logical partition thay vì chỉ dùng tối đa bốn vùng dữ liệu.

### Giới hạn dung lượng phải nói cùng kích thước sector logic

Các trường địa chỉ truyền thống dùng 32 bit cho số sector. Với sector logic 512 byte, giới hạn địa chỉ tương ứng khoảng 2 TiB:

```text
2^32 × 512 byte = 2^41 byte = 2 TiB
```

Đó là lý do thường nghe “MBR bị giới hạn khoảng 2 TB”. Nhưng diễn đạt kỹ thuật cần gắn với sector logic và khả năng của phần mềm/firmware. Không biến con số này thành quy luật tuyệt đối cho mọi kiểu thiết bị có sector khác nhau.

### Nhận diện trong công cụ Linux

`fdisk` thường gọi kiểu bảng MBR là `dos`; đây không có nghĩa đĩa đang chạy hệ điều hành DOS. Không nhầm tên disklabel với hệ điều hành hoặc hệ thống tệp.

Các công cụ hiện đại như `fdisk` hỗ trợ cả MBR và GPT. Không nên chọn công cụ chỉ từ lời khuyên cũ rằng `fdisk` chỉ biết MBR. [Hướng dẫn fdisk(8)](https://man7.org/linux/man-pages/man8/fdisk.8.html).

## 5. GPT: định danh, bản dự phòng và kiểm tra cấu trúc

GPT — GUID Partition Table — sử dụng các bản ghi phân vùng với định danh GUID. Nó có cấu trúc bảng/header chính và dự phòng, cùng trường kiểm tra CRC để phát hiện hỏng cấu trúc tương ứng.

Đầu đĩa GPT thường có **protective MBR**, giúp các công cụ cũ chỉ hiểu MBR nhận biết vùng đĩa đã được sử dụng thay vì coi là trống. Protective MBR không biến GPT thành một đĩa MBR thông thường. [Định dạng GPT trong đặc tả UEFI](https://uefi.org/specs/UEFI/2.11/05_GUID_Partition_Table_Format.html).

```text
Đầu đĩa                                                   Cuối đĩa
[Protective MBR][GPT chính][các phân vùng dữ liệu][GPT dự phòng]
```

Sơ đồ bỏ bớt chi tiết vị trí sector; mục đích là thấy thông tin dự phòng không nằm trong một tệp người dùng thông thường.

### Không có quy tắc chung “GPT luôn đúng 128 phân vùng”

Số mục khả dụng liên quan tới cách bảng được tạo và giới hạn của hệ điều hành/công cụ. 128 là con số phổ biến trong bố cục Windows, không nên áp dụng thành giới hạn duy nhất của mọi triển khai GPT.

GPT giải quyết nhiều giới hạn của MBR và phù hợp lưu trữ lớn hiện đại. Tuy nhiên, header dự phòng và CRC không phải bản sao lưu tệp của bạn. Chúng không phục hồi được tài liệu bị xóa, dữ liệu phân vùng bị format hoặc toàn bộ thiết bị bị hỏng. [Windows and GPT FAQ](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-and-gpt-faq).

## 6. Ma trận kết hợp firmware và bảng phân vùng

| Chế độ boot | Bảng phân vùng | Cách hiểu cho Ubuntu/PC |
| --- | --- | --- |
| BIOS legacy | MBR | Tổ hợp truyền thống; bootloader cần được cài đúng đường BIOS |
| BIOS legacy | GPT | Có thể dùng với GRUB/Linux; thường cần BIOS Boot Partition đúng vai trò |
| UEFI | GPT | Tổ hợp phổ biến cho cài Ubuntu hiện đại, thường có ESP |
| UEFI | MBR | Đặc tả UEFI có hỗ trợ tình huống phù hợp, nhưng firmware, trình cài và hệ điều hành có thể áp dụng giới hạn riêng |

Ma trận trình bày khả năng khái niệm, không phải khuyến nghị cố tạo mọi tổ hợp. Ví dụ, triển khai Windows theo UEFI có yêu cầu dùng GPT cho đĩa chứa Windows, dù khả năng của đặc tả UEFI rộng hơn một quy trình cài hệ điều hành cụ thể. [Windows and GPT FAQ](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/windows-and-gpt-faq), [quy tắc bố cục Windows UEFI/GPT](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-uefigpt-based-hard-drive-partitions).

Với cài mới trên máy hỗ trợ tốt UEFI và không có ràng buộc legacy, UEFI/GPT thường là phương án tự nhiên. Với hệ đang hoạt động cần giữ, quyết định phải dựa trên khảo sát và kế hoạch chuyển đổi, không chỉ vì muốn ghép một cặp được xem là mới hơn.

## 7. ESP, BIOS Boot Partition và `/boot` khác nhau

| Thành phần | Mục đích | Cách nhận diện thường gặp |
| --- | --- | --- |
| EFI System Partition — ESP | Chứa các tệp EFI phục vụ đường boot UEFI | Có kiểu ESP; thường dùng FAT và trên Ubuntu cài đặt có thể gắn tại `/boot/efi` |
| BIOS Boot Partition | Không gian cho thành phần GRUB trong bố cục BIOS/GPT | Kiểu BIOS boot hoặc cờ `bios_grub`; không phải phân vùng chứa tệp người dùng |
| `/boot` | Thư mục Linux chứa các thành phần như kernel, initramfs và cấu hình boot tùy hệ | Có thể là thư mục trên `/` hoặc một hệ thống tệp riêng |

ESP không phải BIOS Boot Partition. `/boot/efi` cũng không phải từ đồng nghĩa với toàn bộ `/boot`.

Không format một ESP chỉ để “sửa GRUB” khi chưa biết những bootloader nào đang dùng nó. Trong dual boot, các hệ có thể chia sẻ một ESP; xóa nội dung của hệ khác có thể phá đường khởi động của hệ đó.

BIOS Boot Partition cũng không phải một phân vùng ext4 nhỏ để gắn vào `/boot`. GRUB dùng nó theo cách đặc biệt trong đường BIOS/GPT. [Giải thích BIOS Boot Partition của GRUB](https://www.gnu.org/software/grub/manual/grub/grub.pdf).

Tên thư mục `/boot/efi` tồn tại đơn thuần chưa chứng minh ESP đang được gắn ở đó. Một thư mục rỗng có thể vẫn tồn tại khi không có hệ thống tệp nào được mount lên nó.

## 8. Thực hành nhận diện trên Ubuntu mà không sửa đĩa

### Bước 1: xác định phiên đang chạy

```bash
if [ -d /sys/firmware/efi ]; then
    printf 'Phien nay duoc khoi dong qua UEFI\n'
else
    printf 'Khong thay giao dien EFI trong phien nay\n'
fi
```

Trên Ubuntu cài trực tiếp hoặc VM có quyền truy cập thông tin nền tảng bình thường, sự có mặt của giao diện này là chứng cứ hữu ích về UEFI. Nếu không thấy, xem ngữ cảnh: phiên có thể boot legacy hoặc là container/môi trường không cung cấp thông tin đó. Không suy rằng máy vật lý không hỗ trợ UEFI chỉ từ kết quả âm tính trong container.

Nếu đang chạy Ubuntu live từ USB, kết quả chỉ nói về **phiên live hiện tại**, không khẳng định hệ điều hành trên đĩa đã được cài theo cùng chế độ.

### Bước 2: kiểm tra từng đĩa và bảng phân vùng

```bash
lsblk -d -o NAME,MODEL,SERIAL,SIZE,PTTYPE
lsblk -o NAME,SIZE,TYPE,FSTYPE,PARTTYPE,PARTLABEL,MOUNTPOINTS
```

`PTTYPE` thường cho biết `gpt` hoặc `dos` khi nhận diện được. Thiếu dữ liệu không có nghĩa đĩa trống: có thể cần quyền, thông tin thiết bị hoặc cách khảo sát khác. Chọn cột được phiên bản `lsblk` hỗ trợ theo `lsblk --help`. [Hướng dẫn lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Đọc thêm bảng phân vùng ở chế độ liệt kê:

```bash
sudo fdisk -l
```

Giữ đúng `-l`; đây là thao tác liệt kê rồi thoát. Chưa dùng chương trình ở chế độ thay đổi hoặc chấp nhận sửa một cảnh báo cấu trúc đĩa.

Đối chiếu model, serial, dung lượng và các phân vùng để tránh nhầm USB cài đặt với đĩa hệ thống. Một máy có thể đồng thời có đĩa GPT và đĩa MBR; không gán kiểu bảng của đĩa đầu tiên cho toàn máy.

### Bước 3: tìm ESP có đang gắn không

```bash
findmnt --mountpoint /boot/efi
findmnt --mountpoint /boot
```

Nếu không có kết quả ở `/boot/efi`, kiểm tra bố cục đã nhận diện trước khi kết luận thiếu ESP. Trong phiên live, ESP của đĩa cài đặt có thể chưa được gắn. Trong một hệ đã cài, cũng cần xem cấu hình mount và lỗi liên quan.

Không mount, format hoặc tạo một ESP mới chỉ để làm lệnh quan sát xuất ra đúng một dòng.

### Bước 4: xem các mục boot UEFI nếu có công cụ

Trên phiên UEFI có quyền truy cập EFI variables và đã cài `efibootmgr`:

```bash
sudo efibootmgr -v
```

Trong cách gọi chỉ có `-v`, lệnh xem thông tin chi tiết; bài không dùng các tùy chọn tạo, xóa hoặc đổi thứ tự boot.

Đọc:

- `BootCurrent`: mục đã dùng để khởi động phiên hiện tại khi thông tin có sẵn.
- `BootOrder`: thứ tự các mục boot firmware.
- Các mục `Boot####`: nhãn và đường dẫn thiết bị/tệp.

Nếu công cụ báo EFI variables không được hỗ trợ, quay lại kiểm tra chế độ boot và khả năng truy cập của môi trường. Không dùng việc cài lại `efibootmgr` để thay cho chẩn đoán phiên đang chạy legacy.

### Bước 5: ghi trạng thái Secure Boot riêng

Nếu có `mokutil`:

```bash
mokutil --sb-state
```

Ghi nguyên trạng thái hoặc lỗi. UEFI, GPT và Secure Boot là ba ô khác nhau trong hồ sơ; không lấy một ô để điền suy đoán vào hai ô còn lại.

### Bảng hồ sơ kết quả

| Câu hỏi | Chứng cứ | Kết quả từ máy |
| --- | --- | --- |
| Phiên Ubuntu boot theo cách nào? | `/sys/firmware/efi`, ngữ cảnh phiên | Ghi thực tế |
| Đĩa hệ thống là thiết bị nào? | Model/serial, dung lượng, cây phân vùng | Ghi thực tế |
| Đĩa đó dùng bảng nào? | `PTTYPE`, `fdisk -l` | GPT/MBR hoặc chưa xác định |
| ESP hoặc BIOS Boot Partition nằm đâu? | Kiểu phân vùng và bố cục | Ghi thực tế |
| ESP có gắn ở đâu? | `findmnt` | Điểm mount hoặc chưa gắn |
| Mục boot liên quan là gì? | `efibootmgr -v` khi phù hợp | Ghi mục và đường dẫn |
| Secure Boot ra sao? | `mokutil --sb-state` | Ghi riêng |

## 9. Những sai lệch thường gặp và cách suy luận

### USB có hai lựa chọn boot

Một firmware có thể hiển thị cùng USB theo đường UEFI và legacy. Chọn khác đường có thể làm phiên live vào một chế độ khác hệ đang giữ. Trước khi cài hoặc phục hồi, xác minh chế độ của chính phiên vừa khởi động.

Nếu Windows đang boot UEFI còn USB live vào legacy, không cần lập tức chuyển đĩa từ GPT sang MBR. Trước tiên đánh giá khởi động lại USB theo chế độ phù hợp và đọc lại bố cục.

### Đổi firmware nhưng hệ không boot

Chuyển legacy sang UEFI không tự tạo ESP và tệp EFI; chuyển UEFI sang legacy không tự cài đường boot BIOS. Thay chế độ firmware và chuyển bảng phân vùng là các bước khác nhau, có thể kéo theo yêu cầu bootloader, mã hóa và tương thích hệ điều hành.

Bài này không thực hiện chuyển đổi. Muốn chuyển thật cần backup, đường phục hồi và hướng dẫn cho đúng hệ, thiết bị, bố cục đang dùng.

### Có GPT dự phòng nên tưởng dữ liệu không thể mất

Bản GPT dự phòng giúp bảo vệ thông tin cấu trúc theo thiết kế, không lưu lại nội dung mọi phân vùng. Khi công cụ báo GPT chính/dự phòng không khớp, giữ chứng cứ và kiểm tra đĩa; không tự chấp nhận mọi đề xuất “fix” trên dữ liệu cần giữ.

### Không thấy GRUB menu

Không thấy menu chưa đủ để kết luận UEFI/BIOS sai hoặc đĩa mất bootloader. Menu có thể bị ẩn theo cấu hình, firmware có thể đi thẳng vào một mục khác, hoặc lỗi xuất hiện ở giai đoạn khác. Đối chiếu đường boot trước khi sửa bảng phân vùng.

## 10. Tự luyện và tự đối chiếu

### Đề bài

Xét các tình huống độc lập:

1. `fdisk -l` báo `Disklabel type: gpt`, nhưng phiên Ubuntu không có `/sys/firmware/efi`.
2. Một phân vùng FAT32 có thư mục EFI, nhưng người học chỉ nhìn `ls /boot/efi` để khẳng định đó là ESP đang mount.
3. Windows đang dùng UEFI/GPT; USB Ubuntu được chọn ở mục legacy. Người học muốn xóa bảng GPT để trình cài hết cảnh báo.
4. Máy có UEFI, `mokutil` báo SecureBoot disabled. Một người coi hai kết quả mâu thuẫn.

Nêu một cách giải thích hợp lý cho mỗi ca và thông tin cần kiểm tra thêm.

### Gợi ý tự đối chiếu

1. BIOS/GPT là một tổ hợp có thể dùng với GRUB/Linux, hoặc môi trường quan sát chưa cung cấp thông tin EFI. Cần xác định ngữ cảnh chạy và bố cục boot, không suy GPT bắt buộc UEFI.
2. Tên thư mục và nội dung nhìn thấy chưa chứng minh trạng thái mount; dùng `findmnt` cùng kiểu phân vùng và nguồn thiết bị.
3. Trước hết cần boot USB theo chế độ phù hợp và giữ nguyên dữ liệu. Xóa GPT là thay đổi bố cục, không phải cách sửa việc chọn sai chế độ phiên live.
4. Không mâu thuẫn: UEFI là nền tảng boot, Secure Boot là cơ chế có thể được bật hoặc tắt theo cấu hình.

Hồ sơ đạt yêu cầu khi mỗi kết luận được gắn với một lớp đúng: firmware, bootloader, bảng phân vùng, hệ thống tệp và trạng thái Secure Boot. Cách tách lớp này giúp sửa đúng giai đoạn khi Ubuntu không khởi động, thay vì thay đổi đĩa chỉ vì một tên gọi bị hiểu nhầm.