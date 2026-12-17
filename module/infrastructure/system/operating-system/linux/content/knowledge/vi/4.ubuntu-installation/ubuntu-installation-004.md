# Khảo sát ổ đĩa, sao lưu dữ liệu và chuẩn bị phương án dual boot

Cài Ubuntu cùng Windows là thay đổi cả bố cục lưu trữ và đường khởi động của máy. Trước khi chọn một phân vùng trong trình cài, cần biết chính xác đĩa nào chứa hệ điều hành hiện có, dữ liệu nào phải giữ và sẽ phục hồi bằng cách nào nếu không khởi động được.

Bài học thuộc chương Cài đặt Ubuntu của module OPERATING_SYSTEM_LINUX. Mục tiêu là tạo hồ sơ khảo sát, bản sao lưu đã kiểm tra và một phương án dual boot có thể đối chiếu trước khi cài. Các lệnh khảo sát trong bài chỉ đọc thông tin; việc thực hiện phân vùng nằm ở bước cài đặt sau khi phương án đã rõ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt đĩa vật lý, phân vùng, hệ thống tệp, volume và vùng chưa phân bổ.
- Đối chiếu cùng một đĩa giữa Windows và môi trường Ubuntu live.
- Xác định chế độ khởi động, bảng phân vùng và các phân vùng cần giữ.
- Chuẩn bị sao lưu dữ liệu, phương tiện phục hồi và khóa mã hóa cần thiết.
- Lập phương án Ubuntu–Windows trên cùng đĩa hoặc hai đĩa với các điều kiện dừng rõ ràng.

## 1. Dual boot khác với máy ảo

Dual boot cài hai hệ điều hành để lựa chọn hệ sẽ khởi động trên phần cứng thật. Các hệ thường không chạy đồng thời như hai VM. Chúng có thể dùng các phân vùng riêng nhưng vẫn phụ thuộc một số thành phần chung, chẳng hạn firmware, mục khởi động hoặc EFI System Partition.

```text
Firmware của máy
    ├── đường khởi động Windows
    └── đường khởi động Ubuntu

Ổ lưu trữ
    ├── phần dành cho hệ điều hành đang có
    └── phần dự kiến dành cho Ubuntu
```

Snapshot của một VM khác không bảo vệ các phân vùng trên máy thật. Nếu mới học thao tác phân vùng, trước tiên dựng một VM có dữ liệu giả để luyện đọc bố cục và nhận diện đích.

Dual boot cũng không phải cách sao lưu: hai hệ điều hành trên cùng một SSD vẫn có thể cùng bị ảnh hưởng khi SSD hỏng hoặc bị chọn nhầm trong một thao tác xóa.

## 2. Đọc đúng các lớp lưu trữ

| Khái niệm | Cách hiểu |
| --- | --- |
| Đĩa vật lý | Thiết bị như một SSD NVMe hoặc HDD cụ thể |
| Bảng phân vùng | Thông tin chia đĩa, thường là GPT hoặc MBR |
| Phân vùng | Một vùng địa chỉ trên đĩa, có kiểu và mục đích riêng |
| Hệ thống tệp | Cách tổ chức dữ liệu trong một vùng, ví dụ NTFS, FAT32, ext4 |
| Volume | Góc nhìn vùng lưu trữ được hệ điều hành quản lý; không phải lúc nào cũng một–một với đĩa vật lý |
| Unallocated | Vùng trên đĩa chưa thuộc phân vùng nào |
| Free space trong volume | Phần chưa dùng bên trong hệ thống tệp của volume hiện có |

### Dung lượng trống của C: chưa phải vùng cài Ubuntu

Nếu C: còn trống 200 GiB, số đó vẫn thuộc phân vùng Windows. Nó chưa trở thành 200 GiB unallocated để tạo phân vùng Ubuntu. Muốn dành một phần cho hệ mới cần một thao tác thay đổi bố cục phù hợp, thường là thu nhỏ volume Windows sau khi sao lưu và xử lý các điều kiện liên quan.

Ngược lại, unallocated không xuất hiện như một ổ có ký tự trong File Explorer. Muốn thấy bố cục thật, dùng công cụ quản lý đĩa.

### Dung lượng hiển thị có thể khác vì đơn vị

Thiết bị quảng cáo bằng GB/TB thập phân, còn một số công cụ hiển thị theo đơn vị nhị phân hoặc làm tròn. Không nhận diện đĩa chỉ bằng một con số gần đúng. Kết hợp model, serial/định danh, dung lượng và bố cục phân vùng.

Tên Linux như `/dev/sda` hoặc `/dev/nvme0n1` cũng không phải cam kết thứ tự vĩnh viễn. Gắn thêm USB hoặc thay môi trường khởi động có thể làm cách đánh số khác đi.

## 3. Khảo sát từ Windows trước khi khởi động USB

### Ghi chế độ khởi động và các trạng thái nền

Mở System Information bằng `msinfo32`, ghi BIOS Mode và trạng thái Secure Boot được hiển thị. Ghi thêm model máy và các thay đổi firmware dự kiến, nếu có.

Không suy BIOS Mode chỉ từ việc đĩa dùng GPT; chế độ mà hệ điều hành đã khởi động và cấu trúc đĩa là hai thông tin cần kiểm tra riêng.

### Xem sơ đồ bằng Disk Management

Mở Disk Management và ghi bố cục theo từng Disk Number. Với mỗi đĩa, đánh dấu:

- Phân vùng hệ điều hành và các volume dữ liệu.
- EFI System Partition nếu có.
- Phân vùng Recovery/OEM hoặc vùng đặc biệt khác.
- Vùng unallocated hiện có.
- Đĩa USB cài đặt và ổ dùng sao lưu, nếu đang gắn.

Đừng xóa một phân vùng chỉ vì nó nhỏ, không có ký tự ổ đĩa hoặc File Explorer không mở được. Các phân vùng khởi động và phục hồi thường không dùng như ổ dữ liệu thông thường.

### Truy vấn đọc thông tin bằng PowerShell

Trong PowerShell Windows, có thể dùng:

```powershell
Get-Disk | Select-Object Number,FriendlyName,SerialNumber,Size,PartitionStyle,IsBoot,IsSystem
Get-Partition | Select-Object DiskNumber,PartitionNumber,DriveLetter,Type,Size,Offset
Get-Volume | Select-Object DriveLetter,FileSystemLabel,FileSystem,Size,SizeRemaining,HealthStatus
```

Ba lệnh mô tả các lớp khác nhau: đĩa, phân vùng và volume. Đối chiếu với giao diện Disk Management; một số kiểu lưu trữ phức tạp không được biểu diễn đầy đủ như một đĩa cơ bản. [Get-Disk](https://learn.microsoft.com/en-us/powershell/module/storage/get-disk), [Get-Partition](https://learn.microsoft.com/en-us/powershell/module/storage/get-partition), [Get-Volume](https://learn.microsoft.com/en-us/powershell/module/storage/get-volume).

Nếu bị từ chối quyền, chạy lại truy vấn với quyền được phép hoặc dùng giao diện quản lý để thu thập dữ liệu. Không đổi quyền trên ổ hay chạy lệnh tạo/xóa chỉ để làm một lệnh khảo sát có kết quả.

### Lập bảng kiểm kê

| Định danh khảo sát | Model/serial đối chiếu | Bảng phân vùng | Nội dung | Quyết định sơ bộ |
| --- | --- | --- | --- | --- |
| Disk 0 | Ghi từ máy | GPT/MBR thực tế | Windows, EFI, Recovery, dữ liệu | Giữ những vùng nào? |
| Disk 1 | Ghi từ máy nếu có | Ghi thực tế | Đĩa dự kiến cho Ubuntu hoặc dữ liệu | Có được phép sử dụng toàn bộ không? |
| USB cài | Ghi rõ | Theo USB | Ảnh cài Ubuntu | Không nhầm với đĩa cài đích |
| Ổ backup | Ghi rõ | Theo ổ | Bản sao dữ liệu | Tách khỏi thao tác phân vùng |

Ký tự C:, D: là định danh volume trong Windows, không chuyển trực tiếp thành `/dev/sda1`, `/dev/sda2`. Phải đối chiếu qua dữ kiện thiết bị và bố cục.

## 4. Sao lưu theo thứ cần phục hồi

Trước khi thay đổi đĩa, chia nội dung cần giữ thành các nhóm:

| Nhóm | Ví dụ | Kiểm tra sau khi sao lưu |
| --- | --- | --- |
| Tài liệu cá nhân/công việc | Mã nguồn, tài liệu, ảnh, bài học | Mở được một mẫu đại diện từ bản sao |
| Dữ liệu ứng dụng | Cơ sở dữ liệu cục bộ, dự án VM, thư điện tử | Có cách xuất/đóng ứng dụng phù hợp và thử đọc lại |
| Cấu hình cần dựng lại | Danh sách ứng dụng, profile cần thiết, thiết lập công cụ | Có hướng dẫn hoặc dữ liệu để tái tạo |
| Danh tính và bí mật | Khóa riêng, chứng chỉ, khóa phục hồi mã hóa | Lưu an toàn, truy cập được khi hệ hiện tại không khởi động |
| Hệ điều hành/khởi động | Ảnh hệ thống hoặc phương tiện phục hồi phù hợp | Hiểu cách khởi động công cụ và phạm vi nó phục hồi |

Một thư mục đồng bộ đám mây chưa chắc là một bản backup độc lập: thao tác xóa có thể được đồng bộ và một số tệp có thể chỉ là placeholder. Xác nhận dữ liệu thật đã có ở nơi lưu và biết cách lấy lại phiên bản cần thiết.

### Bản sao trên cùng đĩa không đủ cho mục tiêu này

Sao chép từ C: sang D: chỉ giúp tách thư mục, nhưng nếu C: và D: cùng nằm trên đĩa sẽ sửa thì không bảo vệ trước lỗi cả đĩa hoặc thao tác chọn nhầm toàn đĩa. Lưu ít nhất một bản độc lập ở nơi không bị thao tác phân vùng sắp tới tác động.

Với dữ liệu quan trọng, dùng thêm một bản ở nơi khác phù hợp và giữ lịch sử cần thiết. Sau khi xác minh backup, tách ổ backup khỏi quá trình cài khi không cần dùng để giảm nhầm thiết bị đích.

### Kiểm tra phục hồi bằng một mẫu nhỏ

Không cần ghi đè dữ liệu gốc để kiểm thử. Chọn một số tệp đại diện, phục hồi sang thư mục thử hoặc máy khác và mở bằng ứng dụng phù hợp. Đối với cơ sở dữ liệu hoặc ảnh VM, thử bằng quy trình của ứng dụng thay vì chỉ nhìn thấy tên tệp.

Ghi ngày backup, phạm vi, nơi lưu, cách truy cập và kết quả phục hồi mẫu. “Đã copy xong” chưa đủ để khẳng định có thể phục hồi toàn bộ môi trường.

### Chuẩn bị phương tiện phục hồi Windows riêng

USB cài Ubuntu phục vụ khởi động Ubuntu; nó không thay phương tiện phục hồi Windows. Windows Recovery Drive cũng không tự chứa toàn bộ tệp cá nhân, nên vẫn cần backup dữ liệu riêng. Quá trình tạo recovery media có thể xóa USB được chọn; chuẩn bị USB đúng mục đích. [Tài liệu Recovery Drive của Microsoft](https://support.microsoft.com/en-us/windows/experience/backup-recovery/recovery-drive).

## 5. Kiểm tra mã hóa và trạng thái Windows

### BitLocker hoặc Device Encryption

Kiểm tra trong phần quản lý mã hóa của Windows, hoặc dùng truy vấn:

```powershell
manage-bde -status
```

Lệnh hiển thị trạng thái chuyển đổi, tỷ lệ mã hóa, bảo vệ và khóa của các volume được quản lý. Đọc từng volume liên quan; không chỉ nhìn một dòng Protection Status rồi suy rằng dữ liệu đã giải mã. [manage-bde -status](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/manage-bde-status).

**Suspend protection** và **turn off/decrypt** là hai việc khác nhau. Tạm ngừng cơ chế bảo vệ không có nghĩa nội dung đĩa đã trở thành dữ liệu không mã hóa để trình cài Ubuntu có thể an toàn thu nhỏ hoặc nhận diện.

Nếu trình cài báo BitLocker ngăn việc cài alongside, làm theo quy trình chính thức của đúng bản cài. Có thể cần giải mã Windows theo hướng dẫn hoặc đánh giá cài Ubuntu lên một đĩa riêng phù hợp; không bỏ qua cảnh báo bằng cách chọn xóa Windows khi mục tiêu vẫn là dual boot. [BitLocker trong quá trình cài Ubuntu](https://ubuntu.com/desktop/docs/en/latest/reference/bitlocker-during-ubuntu-installation/).

### Giữ khóa phục hồi trước thay đổi khởi động

Xác nhận bạn có khóa phục hồi đúng volume, biết nơi lấy khóa khi máy không vào Windows và có thể đối chiếu key ID. Thay đổi liên quan khởi động hoặc phần cứng có thể làm Windows yêu cầu khóa. Không chỉ lưu bản duy nhất của khóa bên trong chính ổ mã hóa cần mở. [Cách tìm BitLocker recovery key](https://support.microsoft.com/en-us/windows/security/encryption/find-your-bitlocker-recovery-key).

Nếu là máy của tổ chức, quy trình mã hóa và khóa có thể do bộ phận quản trị kiểm soát. Chưa có quyền hoặc khóa cần thiết là một điều kiện chưa sẵn sàng để tiếp tục thay đổi đĩa.

### Trạng thái ngủ đông và Fast Startup

Fast Startup của Windows sử dụng dữ liệu ngủ đông cho lần khởi động sau; nó khác với một chu trình tắt hoàn toàn thông thường. [Giải thích trạng thái nguồn Windows](https://learn.microsoft.com/en-us/windows/win32/power/system-power-states).

Trước khi thay đổi bố cục hoặc truy cập ghi từ Linux vào volume Windows, bảo đảm Windows không đang ngủ đông và đã thực hiện trạng thái tắt phù hợp. Đối với môi trường dual boot có truy cập volume dùng chung, đánh giá việc tắt Fast Startup theo hướng dẫn và chính sách áp dụng. Không cưỡng ép gắn ghi một volume bị báo đang hibernated chỉ để tiếp tục bài.

## 6. UEFI, GPT và các phân vùng khởi động

Trên một máy Windows dùng UEFI/GPT thông thường, EFI System Partition (ESP) chứa thành phần khởi động. Bố cục còn có thể có MSR, Windows và Recovery. Không đánh dấu tất cả phân vùng FAT32 hoặc không có ký tự ổ đĩa là vùng trống. [Bố cục đĩa Windows UEFI/GPT](https://learn.microsoft.com/en-us/windows-hardware/manufacture/desktop/configure-uefigpt-based-hard-drive-partitions).

Khi chuẩn bị dual boot, ưu tiên dùng cùng chế độ khởi động với hệ đang giữ. Nếu Windows đang dùng UEFI, khởi động USB Ubuntu ở UEFI và kiểm tra điều đó trong môi trường live. Không đổi Legacy/CSM, chuyển GPT/MBR hoặc tạo bảng phân vùng mới như một mẹo chung để “hiện ổ”.

ESP hiện có có thể được trình cài sử dụng trong phương án phù hợp, nhưng **không được format ESP đang phục vụ Windows** chỉ vì muốn cài thêm Ubuntu. Với hai đĩa, phải xác định vị trí các thành phần khởi động thay vì giả định mọi thứ của Ubuntu chắc chắn sẽ nằm trên đĩa thứ hai.

Ubuntu hỗ trợ Secure Boot theo cơ chế ký thành phần khởi động và nhân; không cần mặc định tắt Secure Boot để cài. Driver hoặc mô-đun bổ sung có thể cần quy trình ký/đăng ký khóa riêng. [Tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

Ghi thiết lập hiện có trước mọi thay đổi firmware. Trong bài chuẩn bị, chưa thay chế độ khởi động hoặc bộ điều khiển lưu trữ khi chưa có phương án cụ thể cho máy.

## 7. Intel RST, RAID và trường hợp không thấy đúng đĩa

Nếu Ubuntu live hoặc trình cài không nhìn thấy SSD như Windows đang thấy, đừng lập tức kết luận đĩa trống. Cấu hình Intel RST, RAID, firmware hoặc driver có thể thay đổi cách thiết bị được trình bày.

Chuyển bộ điều khiển từ RST sang AHCI có thể làm Windows không khởi động nếu chưa chuẩn bị đúng; phá cấu hình RAID còn có thể làm dữ liệu không truy cập được. Tra quy trình của Ubuntu và nhà sản xuất cho thiết bị cụ thể trước khi thay đổi. [Intel RST trong quá trình cài Ubuntu](https://ubuntu.com/desktop/docs/en/24.04/reference/intel-rst-during-ubuntu-installation/).

Những cấu hình như Dynamic Disk, Storage Spaces, RAID, phân vùng mã hóa hoặc nhiều hệ điều hành sẵn có cần phương án riêng. Không áp dụng máy móc hướng dẫn cho một đĩa cơ bản NTFS vào các trường hợp đó.

## 8. Khảo sát lại bằng Ubuntu live

Khởi động USB đã xác minh và chọn môi trường Try Ubuntu nếu có. Chưa bắt đầu ghi thay đổi cài đặt. Kiểm tra chế độ boot của phiên live:

```bash
if [ -d /sys/firmware/efi ]; then
    printf 'Live session: UEFI\n'
else
    printf 'Live session: Legacy/BIOS\n'
fi
```

Kết quả nói về phiên live hiện tại, không tự chứng minh Windows đã được cài theo cùng chế độ. So sánh với hồ sơ Windows đã ghi.

### Liệt kê đĩa và hệ thống tệp

```bash
lsblk -d -o NAME,MODEL,SERIAL,SIZE,TRAN,TYPE
lsblk -o NAME,SIZE,TYPE,FSTYPE,LABEL,UUID,MOUNTPOINTS
```

Lệnh đầu hỗ trợ nhận diện thiết bị; lệnh sau mô tả cây đĩa, phân vùng và các thông tin hệ thống tệp quan sát được. Nếu cột không được phiên bản công cụ hỗ trợ, xem `lsblk --help` rồi chọn cột có sẵn. Dữ liệu bị thiếu không có nghĩa đĩa không chứa dữ liệu. [Hướng dẫn lsblk(8)](https://man7.org/linux/man-pages/man8/lsblk.8.html).

Xem bảng phân vùng ở chế độ liệt kê:

```bash
sudo fdisk -l
```

Giữ tùy chọn `-l`: đây là truy vấn liệt kê, khác với mở chương trình tương tác để thay bảng phân vùng. [Hướng dẫn fdisk(8)](https://man7.org/linux/man-pages/man8/fdisk.8.html).

Có thể dùng công cụ Disks để xem sơ đồ trực quan. Trong giai đoạn khảo sát, không chọn các chức năng tạo bảng phân vùng, format, delete hoặc sửa hệ thống tệp.

### Đối chiếu qua hai hệ điều hành

| Dữ kiện | Windows | Ubuntu live |
| --- | --- | --- |
| Đĩa dự kiến giữ | Disk Number và model/serial | Tên thiết bị và model/serial |
| Dung lượng | Giá trị và đơn vị hiển thị | Giá trị và đơn vị hiển thị |
| Bảng phân vùng | GPT hoặc MBR | Kết quả liệt kê |
| Windows/data | Ký tự ổ, nhãn, kích thước | Phân vùng, nhãn, hệ thống tệp, kích thước |
| EFI/Recovery | Kiểu và vị trí | Kiểu/vị trí tương ứng khi nhận diện được |
| Vùng dành Ubuntu | Unallocated dự kiến | Cùng khoảng chưa phân bổ trên đúng đĩa |

Nếu không giải thích được một khác biệt quan trọng, giữ nguyên đĩa và bổ sung khảo sát. Nhầm một ổ USB cùng dung lượng với SSD đích là lý do phải dùng nhiều dữ kiện nhận diện.

## 9. Chuẩn bị hai phương án dual boot phổ biến

### Phương án A: dùng một đĩa

Giữ các phân vùng Windows cần thiết và dành một vùng chưa phân bổ đủ cho Ubuntu. Nếu cần thu nhỏ NTFS, ưu tiên làm từ Windows bằng công cụ của Windows sau khi backup, kiểm tra mã hóa và trạng thái volume.

Disk Management có chức năng Shrink Volume cho các volume phù hợp. Những tệp không thể di chuyển có thể giới hạn lượng thu nhỏ dù File Explorer còn báo nhiều dung lượng trống. Không xóa phân vùng Recovery hoặc cưỡng ép thay đổi bằng công cụ khác chỉ để đạt đúng một con số đã đặt trước. [Hướng dẫn thu nhỏ volume của Microsoft](https://learn.microsoft.com/en-us/windows-server/storage/disk-management/shrink-a-basic-volume).

Sau bước chuẩn bị dung lượng, cần thấy **unallocated** đúng vị trí. Không bắt buộc tạo một volume NTFS mới mang tên “Ubuntu” để đánh dấu vùng đó; một phân vùng đã format vẫn là phân vùng có thể chứa dữ liệu, không còn là vùng chưa phân bổ.

### Phương án B: dùng một đĩa riêng cho Ubuntu

Đĩa riêng có thể giảm nhu cầu thu nhỏ Windows và giúp chia dung lượng rõ hơn. Tuy nhiên, vẫn cần kiểm tra đĩa đó có dữ liệu không, backup nếu cần và xác định vị trí ESP/bootloader trong phương án cài.

Chọn “Erase disk” trên đĩa riêng chỉ phù hợp khi đã xác minh toàn bộ nội dung của chính đĩa đó được phép bỏ. Không chọn chỉ theo thứ tự hiển thị hoặc giả định đĩa thứ hai luôn là `/dev/sdb`.

### Dành dung lượng theo khối lượng công việc

Tính cả hệ điều hành, ứng dụng, cập nhật, log, dữ liệu người dùng và công cụ lab như container/VM. Một con số tối thiểu để cài không phải dự toán đủ dùng cho nhiều tháng thực hành.

Ví dụ học tập: nếu đề xuất dành 100 GiB cho Ubuntu, phải giải thích dung lượng cho hệ thống và dữ liệu, Windows sau thu nhỏ còn chỗ tăng trưởng ra sao, và backup lưu ở đâu. 100 GiB là ví dụ thiết kế, không phải yêu cầu chung của Ubuntu.

## 10. Hồ sơ phải đọc trước khi chấp nhận cài

Viết một phương án ngắn có thể đối chiếu với màn hình trình cài:

```text
Mục tiêu: giữ Windows và cài thêm Ubuntu
Đĩa/phân vùng giữ: ghi model, định danh và từng vùng liên quan
Vùng dành Ubuntu: ghi đĩa, vị trí và dung lượng đã khảo sát
Chế độ boot: ghi UEFI hoặc chế độ thực tế đã thống nhất
ESP/khởi động: ghi vùng sử dụng và các vùng không được format
Backup: ghi nơi lưu, thời điểm, kết quả thử phục hồi
Mã hóa: ghi trạng thái và nơi truy cập khóa phục hồi
Phục hồi: ghi phương tiện và cách vào boot menu/Windows recovery
Điều kiện dừng: bất kỳ đích hoặc thao tác nào khác phương án
```

Tài liệu cài Ubuntu phân biệt cài alongside với xóa đĩa, và cảnh báo chọn đúng ổ trên máy nhiều đĩa. Dùng màn hình tổng hợp thao tác để đối chiếu từng vùng sẽ tạo, thay đổi hoặc format trước khi chấp nhận ghi. [Hướng dẫn cài Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/install-ubuntu-desktop/).

Các điều kiện cần giải quyết trước khi tiếp tục:

- Chưa có backup hoặc chưa mở/khôi phục được dữ liệu mẫu.
- Chưa lấy được khóa mã hóa cần thiết.
- Trình cài không thấy đĩa hoặc hệ điều hành như hồ sơ.
- Có yêu cầu xóa, format hoặc đổi bảng phân vùng ngoài phương án.
- Chưa xác định được EFI, Recovery hoặc một vùng dữ liệu đang có.
- Đĩa/volume có lỗi chưa giải thích được hoặc nguồn điện không bảo đảm cho thao tác dài.

Dừng tại đây là giữ trạng thái để bổ sung dữ kiện; không chọn xóa toàn bộ như một cách vượt qua cảnh báo khi mục tiêu vẫn là giữ hệ hiện có.

## 11. Tự luyện và tự đối chiếu

### Đề bài

Xét máy giả định sau, các con số chỉ để luyện đọc kế hoạch:

- Một SSD GPT có EFI, Windows C:, Recovery và volume dữ liệu D:.
- C: còn trống 180 GiB; chưa có vùng unallocated.
- C: đang mã hóa và chưa xác minh nơi lấy recovery key.
- Người học muốn dành 80 GiB cho Ubuntu.
- Bản “backup” hiện tại chỉ là một thư mục nằm trong D: trên cùng SSD.

Hãy nêu những việc còn thiếu trước khi vào bước cài. Có thể coi 180 GiB trống là vùng Ubuntu sẵn có chưa? Vì sao không nên xóa Recovery để có thêm chỗ?

### Gợi ý tự đối chiếu

Chưa có vùng unallocated nên 180 GiB trống của C: vẫn thuộc Windows. Cần backup độc lập đã kiểm tra, khóa phục hồi mã hóa, khảo sát chế độ boot và phương án thu nhỏ phù hợp. Sau khi chuẩn bị dung lượng, phải xác minh Windows vẫn hoạt động và sơ đồ mới khớp dự kiến trước khi cài Ubuntu.

D: trên cùng SSD không bảo vệ trước mất cả SSD hoặc xóa nhầm đĩa. Recovery là thành phần có vai trò cần xác định; xóa nó chỉ vì nhỏ hoặc ít được nhìn thấy có thể làm mất một đường phục hồi. Không có dữ kiện nào trong đề cho phép coi vùng đó là dữ liệu bỏ được.

Sản phẩm cuối của bài chuẩn bị là một sơ đồ đĩa đã đối chiếu, backup có chứng cứ phục hồi và phương án cài rõ đích. Chỉ khi các điều kiện đó đầy đủ mới chuyển sang thao tác ghi thay đổi trên trình cài Ubuntu.