# Chuẩn bị USB live, bộ công cụ cứu hộ và thông tin khôi phục

## Mục tiêu và phạm vi

Một bộ cứu hộ tốt phải dùng được khi máy không khởi động, mạng không hoạt động và người quản trị đang chịu áp lực. Chỉ có một USB mang nhãn “Ubuntu” là chưa đủ: cần biết nó chứa ảnh nào, đã kiểm chứng ra sao, hỗ trợ thiết bị nào và dữ liệu khôi phục nằm ở đâu.

Sau bài học, bạn có thể:

- Phân biệt môi trường live, trình cài đặt và bản sao lưu.
- Lập quy trình chuẩn bị USB có bước xác nhận đúng thiết bị và kiểm thử khởi động.
- Chọn bộ công cụ theo cấu trúc lưu trữ thực tế, không mặc định mọi ISO đều có sẵn.
- Chuẩn bị hồ sơ khôi phục đủ dùng mà không để lộ khóa và mật khẩu.
- Diễn tập một phiên Ubuntu live trong máy ảo cô lập, không gắn hay sửa volume thật.

Bài thuộc chương **Cứu hộ hệ thống**, lấy Ubuntu làm môi trường chính. Mục tiêu ở đây là **sẵn sàng và nhận diện**, không phải sửa GRUB, chạy sửa filesystem, mở khóa dữ liệu hoặc nâng cấp LTS.

> Chỉ cứu hộ máy và dữ liệu thuộc quyền quản trị của bạn hoặc đã được chủ sở hữu cho phép rõ ràng. Quyền khởi động bằng USB không tự động đồng nghĩa với quyền đọc tệp cá nhân, sao chép dữ liệu hay thay đổi mật khẩu.

## 1. Xác định bốn thành phần của bộ cứu hộ

| Thành phần | Vai trò | Điều không thể thay thế |
|---|---|---|
| Môi trường khởi động live đã kiểm chứng | Cung cấp hệ điều hành độc lập với bản cài đang lỗi | Không tự khôi phục tệp đã mất |
| Bộ công cụ và tài liệu ngoại tuyến | Hỗ trợ nhận diện phần cứng, lưu trữ và phân tích | Không thay cho hiểu biết về cấu trúc volume |
| Bản sao lưu dữ liệu và cấu hình | Là nguồn phục hồi đã có trước sự cố | USB cài đặt không phải bản sao lưu |
| Hồ sơ, quyền truy cập và đầu mối hỗ trợ | Giúp xác định đúng máy, đúng bản sao và đúng người phê duyệt | Không thay cho khóa giải mã hợp lệ |

**Live session** chạy một môi trường riêng thay vì khởi động hệ điều hành đã cài trên ổ trong. **Recovery mode** của bản cài vẫn phụ thuộc các thành phần trên chính máy đó. Một ISO cài Ubuntu Server cũng không nên được mặc định là môi trường Desktop live có cùng giao diện và công cụ.

“Vào được desktop” chỉ là một tiêu chí. Bộ cứu hộ còn phải nhận bàn phím, hiển thị được màn hình, có driver cần thiết và có đường tiếp cận bản sao lưu. Với máy chủ, cần chuẩn bị cả đường console vật lý hoặc console quản trị được cấp quyền; không nên phụ thuộc duy nhất vào SSH của hệ điều hành đang lỗi.

## 2. Chọn và xác thực ảnh Ubuntu

### 2.1. Chọn theo máy cần hỗ trợ

Lập một phiếu lựa chọn trước khi tải:

- Kiến trúc CPU và loại máy; không suy ra kiến trúc chỉ từ tên thương hiệu.
- Phiên bản Ubuntu LTS được tổ chức chấp nhận và còn phù hợp chính sách hỗ trợ.
- Kiểu firmware đang dùng: UEFI hay Legacy BIOS, trạng thái Secure Boot.
- Loại bộ điều khiển lưu trữ, card mạng, nhu cầu đọc LUKS, LVM hoặc RAID.
- Yêu cầu RAM của ảnh đã chọn và dung lượng USB lớn hơn kích thước ảnh.

Không chọn ISO chỉ vì có cùng tên bản phân phối. Một kernel không nhận bộ điều khiển lưu trữ sẽ không giúp tiếp cận dữ liệu, dù ISO đó khởi động tốt trên một máy khác. Ghi rõ giới hạn tương thích thay vì tuyên bố một USB dùng cho mọi máy.

Secure Boot kiểm soát độ tin cậy của mã trong quá trình khởi động. Không coi việc tắt nó là bước chuẩn bị mặc định; trước hết kiểm tra ảnh, firmware và chính sách của máy. Tham khảo [tài liệu Secure Boot của Ubuntu](https://documentation.ubuntu.com/security/security-features/platform-protections/secure-boot/).

### 2.2. Kiểm tra nguồn gốc và tính toàn vẹn

Tải ISO cùng `SHA256SUMS` và `SHA256SUMS.gpg` đúng bản phát hành từ nguồn Ubuntu. Có hai kiểm tra khác nhau:

1. Xác thực khóa ký bằng chuỗi tin cậy hoặc fingerprint đầy đủ từ nguồn đáng tin.
2. Xác minh chữ ký của `SHA256SUMS`, rồi đối chiếu SHA-256 của đúng tệp ISO.

Checksum khớp nhưng bảng checksum chưa được xác thực chỉ chứng minh hai dữ liệu khớp nhau, chưa chứng minh chúng đến từ Ubuntu. Chữ ký hợp lệ cũng chưa kiểm tra nội dung ISO nếu chưa đối chiếu hash. Làm theo [quy trình xác minh ảnh của Ubuntu](https://documentation.ubuntu.com/security/software-integrity/image-verification/); không sao chép khóa hoặc fingerprint không rõ nguồn.

Giữ tên ISO chính xác, nguồn tải, kết quả hai bước kiểm tra và ngày kiểm tra trong hồ sơ. Nếu thất bại, dừng; không dùng bản tải đó làm bộ cứu hộ.

## 3. Chuẩn bị USB: quy trình có điểm chặn

> Ghi ảnh sẽ xóa dữ liệu trên thiết bị đích. Bài thực hành bên dưới **không ghi USB thật**. Mục này là quy trình chuẩn bị cho một lần triển khai riêng, chỉ trên USB dự phòng đã được cho phép xóa.

Trên Ubuntu có thể dùng **Startup Disk Creator**: chọn ISO ở `Source disc image`, chọn USB ở `Disk to use`, kiểm tra lại rồi mới xác nhận `Make Startup Disk`. Chép tệp ISO vào USB thông thường không tương đương ghi ảnh khởi động. Xem [hướng dẫn tạo USB của Ubuntu](https://ubuntu.com/desktop/docs/en/latest/how-to/create-a-bootable-usb-stick/).

Áp dụng các điểm chặn sau cho quy trình của bạn:

1. **Trước khi chọn đích:** xác nhận USB không chứa bản sao dữ liệu duy nhất; tháo thiết bị lưu trữ không liên quan khi có thể.
2. **Trước khi ghi:** đối chiếu nhãn vật lý, model, dung lượng và serial nếu thiết bị cung cấp. Không tin riêng tên như `/dev/sdb`, vì tên có thể khác ở lần khởi động sau.
3. **Trước khi xác nhận xóa:** nếu không phân biệt được USB với ổ hệ thống hoặc ổ sao lưu, hủy thao tác.
4. **Sau khi hoàn tất:** ghi nhãn phiên bản ảnh và ngày chuẩn bị; không suy ra thành công chỉ vì thanh tiến trình kết thúc.
5. **Kiểm thử riêng:** dùng máy thử được cấp quyền, ưu tiên cô lập ổ chứa dữ liệu. Xác nhận boot đúng chế độ và vào được phiên live, không đi vào cài đặt.

Giữ USB khởi động và vật mang bản sao lưu là hai tài sản riêng. Nếu dùng USB live không có persistence, không dựa vào các thay đổi trong phiên để lưu công cụ, ghi chú hoặc mật khẩu qua lần tắt máy. Nếu dùng persistence, coi đó là một vùng lưu trữ có thể chứa dữ liệu nhạy cảm, cần quản lý riêng.

Tài liệu Ubuntu hướng dẫn chọn **Try Ubuntu** để dùng thử thay vì cài đặt; kết nối mạng không bắt buộc cho phiên dùng thử. Giao diện và thứ tự màn hình có thể thay đổi theo bản phát hành. Đối chiếu [hướng dẫn Try Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/tutorial/try-ubuntu-desktop/) của ảnh đang dùng.

## 4. Lập bộ công cụ theo nhiệm vụ

Không gom thật nhiều lệnh rồi thử lần lượt lên ổ lỗi. Mỗi công cụ cần có mục đích, phạm vi và điều kiện được sử dụng.

| Nhóm | Công cụ cần cân nhắc | Chuẩn bị trước sự cố | Giới hạn trong bài này |
|---|---|---|---|
| Nhận diện môi trường | `uname`, `/etc/os-release` | Biết đang ở hệ live hay bản cài | Chỉ đọc môi trường live |
| Nhận diện thiết bị và mount | `lsblk`, `findmnt` | Biết cách đọc cột và đối chiếu sơ đồ lưu trữ | Không mount, unmount hoặc kích hoạt volume |
| Nhật ký | `journalctl`, `dmesg` | Phân biệt log của phiên live với log bản cài | Không mặc định log live phản ánh lần boot lỗi |
| Sức khỏe thiết bị | `smartctl`, công cụ NVMe phù hợp | Xác định hỗ trợ qua bộ điều khiển hoặc cầu USB | Không chạy self-test hay quét kéo dài trên ổ nghi hỏng |
| Mã hóa và volume | `cryptsetup`, công cụ LVM, `mdadm` | Xác nhận phiên bản, tài liệu và cấu trúc thực tế | Không mở khóa, assemble, activate hoặc ghi metadata |
| Filesystem | `e2fsck`, công cụ XFS/Btrfs tương ứng | Có tài liệu đúng filesystem và phiên bản | Không sửa filesystem ở bước chuẩn bị |
| Sao chép phục hồi | GNU ddrescue và tài liệu của nó | Có kế hoạch nguồn, đích độc lập, dung lượng và nhật ký tiến trình | Không sao chép block device trong bài này |
| Kiểm chứng ảnh và tệp | GnuPG, `sha256sum` | Có khóa đáng tin, checksum và tài liệu ngoại tuyến | Không coi hash là bản sao lưu |

Đây là danh mục cần đánh giá, **không phải cam kết các gói đã có trong ISO**. Trước khi chốt bộ cứu hộ, kiểm kê công cụ trên đúng ảnh, thử đọc hướng dẫn trợ giúp và ghi những thành phần còn thiếu. Một gói có trên máy đang chạy Ubuntu không có nghĩa sẽ có trong phiên live.

Nếu cần gói bổ sung, xây dựng và thử kế hoạch cung cấp gói cùng phụ thuộc trong môi trường thử trước. Không chờ đến lúc mất mạng mới tìm gói rời. Không thêm kho APT lạ hoặc chạy script tải về chỉ vì nó được quảng cáo là “sửa tự động”. APT và Snap là các cơ chế phân phối gói, không phải bảo đảm rằng một công cụ sẽ dùng được ngoại tuyến trong mọi ảnh cứu hộ.

Giữ bản ngoại tuyến của tài liệu về boot, filesystem, mã hóa và công cụ thật sự cần dùng. Ghi rõ tài liệu áp dụng cho phiên bản nào. Những thao tác như `netplan apply`, sửa GRUB hoặc nâng cấp LTS thuộc kế hoạch thay đổi riêng, không phải kiểm tra độ sẵn sàng của USB.

## 5. Chuẩn bị thông tin khôi phục khi máy còn khỏe

### 5.1. Hồ sơ kỹ thuật không chứa bí mật

Thu thập trong đợt kiểm kê được cho phép, trước sự cố; không chạy một bộ lệnh thu thập hàng loạt trên máy của người khác.

| Nhóm thông tin | Cần ghi | Giá trị khi có sự cố |
|---|---|---|
| Tài sản và quyền hạn | Mã máy, vai trò, chủ dữ liệu, đầu mối phê duyệt | Tránh cứu nhầm máy hoặc vượt phạm vi |
| Nền tảng | Bản Ubuntu, kiến trúc, kernel, firmware, trạng thái Secure Boot | Chọn đúng ảnh và đường khởi động |
| Nhận diện ổ | Model, serial, dung lượng; UUID/PARTUUID liên quan | Đối chiếu thiết bị, không phụ thuộc tên tạm thời |
| Sơ đồ lưu trữ | Phân vùng, filesystem, mountpoint, lớp LUKS/LVM/RAID nếu có | Biết cần công cụ gì và thứ tự các lớp |
| Khởi động | Vị trí EFI System Partition, `/boot`, root, hệ điều hành cùng máy nếu có | Phân biệt lỗi boot với mất dữ liệu |
| Cấu hình quan trọng | Bản sao cấu hình mount, mã hóa, Netplan và dịch vụ theo phạm vi | Có mốc đối chiếu, không cấu hình lại bằng trí nhớ |
| Bản sao lưu | Vị trí, thời điểm, phạm vi, công cụ đọc, kết quả thử phục hồi | Biết có thể khôi phục gì và mất tối đa phần dữ liệu nào |
| Vận hành | RTO, RPO, thứ tự ưu tiên dịch vụ, nơi ghi biên bản | Quyết định khi nào sửa, phục hồi hoặc chuyển người chuyên trách |

**RTO** là mục tiêu thời gian khôi phục dịch vụ; **RPO** là mức mất dữ liệu theo thời gian có thể chấp nhận. Hai mục tiêu này cần được chủ dịch vụ thống nhất, không tự đặt trong lúc cứu hộ.

Lưu trữ nhiều lớp không có một thứ tự cố định áp dụng cho mọi máy. Hồ sơ phải phản ánh đúng máy đang quản lý, kể cả thứ tự RAID, mã hóa và LVM. Chỉ ghi “ổ Linux có LUKS” không đủ để biết lớp nào chứa lớp nào.

UUID cũng không phải bằng chứng duy nhất về danh tính thiết bị: bản clone có thể mang cùng định danh. Kết hợp hồ sơ tài sản, serial, dung lượng và cấu trúc; không ra quyết định xóa hoặc ghi chỉ từ một trường.

### 5.2. Tách bí mật khỏi hồ sơ thường

Mật khẩu giải mã, recovery key, khóa truy cập kho sao lưu và mã khôi phục tài khoản phải ở nơi lưu bí mật được phê duyệt. Hồ sơ chỉ ghi **cách người được phép lấy chúng**, không ghi giá trị. Đảm bảo đường lấy khóa không phụ thuộc duy nhất vào chính máy đang hỏng.

Nếu tổ chức có bản sao header LUKS, quản lý nó như dữ liệu nhạy cảm. Tài liệu cryptsetup cảnh báo bản sao header cùng passphrase hợp lệ tại thời điểm sao lưu có thể cho phép giải mã dù passphrase đó về sau đã bị thay đổi hoặc loại bỏ. Header backup không thay thế bản sao nội dung dữ liệu. Xem [cảnh báo của cryptsetup về LUKS header backup](https://gitlab.com/cryptsetup/cryptsetup/-/blob/a9b4478daf65e4d16b2a7830f4f6fcec9b3ed525/man/cryptsetup-luksHeaderBackup.8.adoc).

Cấu hình mạng, log và ảnh chụp màn hình cũng có thể chứa địa chỉ nội bộ, tên người dùng hoặc thông tin xác thực. Chỉ thu thập phần cần thiết, bảo vệ bản gốc và che dữ liệu nhạy cảm trước khi gửi hỗ trợ. Không lưu khóa giải mã ngay cạnh dữ liệu được mã hóa trên USB cứu hộ dùng chung.

Kiểm tra bản sao lưu bằng một lần phục hồi thử vào đích cô lập. Việc thấy tên tệp trong danh sách hoặc nhận báo cáo “backup thành công” chưa chứng minh ứng dụng có thể đọc dữ liệu đã khôi phục.

## 6. Giữ nguyên trạng trước khi chẩn đoán

Một phiên live không phải cơ chế chống ghi. Người dùng, trình quản lý tệp hoặc dịch vụ tự động vẫn có thể truy cập thiết bị đã gắn. Không bấm vào ổ trong trình quản lý tệp, không chọn tùy chọn “repair”, không tự kích hoạt RAID/LVM và không bật swap trên thiết bị đang cần bảo toàn.

Ngay cả “mount chỉ đọc” cũng không phải bảo đảm chung: ext4 có thể ghi khi replay journal dù dùng `ro`. Tài liệu kernel mô tả `ro,noload` và cảnh báo việc bỏ qua journal có thể để lại trạng thái không nhất quán. Đây là lý do phải có quy trình riêng theo filesystem, không phải lời mời mount thử ổ thật. Tham khảo [tài liệu ext4 của Linux kernel](https://www.kernel.org/doc/html/latest/admin-guide/ext4.html).

Áp dụng nguyên tắc dừng trong các tình huống sau:

- Không chắc thiết bị nào là nguồn, thiết bị nào là đích.
- Không có quyền truy cập dữ liệu hoặc thiếu khóa giải mã hợp lệ.
- Có I/O error, mất kết nối ổ, tiếng động bất thường hoặc nghi hỏng phần cứng.
- Muốn bảo toàn chứng cứ nhưng chưa có quy trình chuyên trách và phương tiện chống ghi phù hợp.
- Sắp phải sửa metadata, thay đổi firmware, ghi bootloader hoặc phục hồi đè mà chưa có kế hoạch và phê duyệt.

Khi nghi thiết bị hỏng vật lý, không dùng quét lặp lại hay sửa filesystem như bước thử đầu tiên. Chuyển sang đánh giá bảo toàn dữ liệu bởi người có chuyên môn; tránh biến một bài tập chuẩn bị thành thử nghiệm trên bản dữ liệu duy nhất.

Giữ mạng ngắt trong diễn tập. Khi cứu hộ thật cần mạng, chỉ nối mạng được cho phép và chỉ truy cập đúng dịch vụ cần thiết. Đặc biệt không tự động đồng bộ nội dung ổ đang cứu lên tài khoản đám mây cá nhân.

## 7. Ví dụ duy nhất: kiểm tra độ sẵn sàng bằng VM không có ổ dữ liệu

### 7.1. Đề bài và ranh giới

Bạn cần diễn tập quy trình vào Ubuntu live và kiểm kê tối thiểu trước khi chuẩn bị USB dùng trong vận hành. Bài này không tạo lỗi, không khôi phục tệp và không đo khả năng đọc ổ thật.

Chuẩn bị một VM dùng một lần:

- ISO Ubuntu Desktop LTS đúng kiến trúc CPU ảo, đã được xác minh như mục 2.
- 2 vCPU, 8 GiB RAM làm cấu hình diễn tập; đây không phải tuyên bố yêu cầu tối thiểu cho mọi bản Ubuntu.
- Firmware UEFI trong cấu hình VM.
- **Không tạo hoặc gắn đĩa cứng ảo**, không raw-disk passthrough, không USB passthrough.
- Ngắt card mạng; tắt shared folder, clipboard và kéo thả giữa host với guest.
- Chỉ gắn ISO làm đĩa quang ảo. Không gắn volume của host, bản sao lưu hoặc dữ liệu thật.

Nếu phần mềm ảo hóa yêu cầu một đĩa cứng mới tiếp tục được, không thêm đĩa thật để vượt qua. Chọn cấu hình hỗ trợ boot ISO không có hard disk hoặc dừng bài tập.

### 7.2. Thực hiện trong guest

1. Kiểm tra cấu hình phần cứng ảo trước khi bật VM.
2. Boot từ ISO, chọn **Try Ubuntu**, bỏ qua kết nối mạng. Không chọn cài đặt.
3. Mở Terminal **bên trong VM**. Chạy các lệnh chỉ đọc sau:

```bash
cat /etc/os-release
uname -r

if [ -d /sys/firmware/efi ]; then
    printf 'Phien nay khoi dong bang UEFI\n'
else
    printf 'Chua xac nhan UEFI: dung va kiem tra cau hinh VM\n'
fi

lsblk --output NAME,TYPE,SIZE,RO,RM,MOUNTPOINTS
findmnt --target / --output TARGET,SOURCE,FSTYPE,OPTIONS

command -v lsblk findmnt sha256sum gpg
```

`lsblk` liệt kê thiết bị block; chỉ rõ cột giúp tránh phụ thuộc đầu ra mặc định. `MOUNTPOINTS` biểu diễn các điểm gắn liên quan. Xem [manual lsblk của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/lsblk.8.html). `findmnt --target /` tìm filesystem chứa đường dẫn `/` của **phiên đang chạy**, không phải root của hệ điều hành nào khác; xem [manual upstream findmnt](https://kernel.googlesource.com/pub/scm/utils/util-linux/util-linux/+/refs/heads/master/misc-utils/findmnt.8.adoc).

Không có `sudo`, không có lệnh ghi và không có đường dẫn đích `/dev/...` trong ví dụ. Nếu thiếu công cụ, ghi nhận thiếu; không nối mạng hoặc cài thêm trong bài diễn tập này. Nếu gặp cột không được hỗ trợ, xem `lsblk --help` và ghi giới hạn của phiên bản thay vì tự thay bằng lệnh sửa thiết bị.

### 7.3. Tự đối chiếu

Kết quả cụ thể phụ thuộc ISO và phần mềm ảo hóa, nên không chép một bảng thiết bị mẫu làm đáp án cố định. Kiểm tra theo các dấu hiệu:

| Quan sát | Cách diễn giải |
|---|---|
| `/etc/os-release` và kernel đúng môi trường dự kiến | Đang nhận diện phiên live, không chứng minh bản cài trên máy khác khỏe |
| Có thư mục `/sys/firmware/efi` | Phiên này boot theo UEFI; không đủ kết luận Secure Boot đang bật |
| Có thể có thiết bị `rom` và các thiết bị `loop` | Phù hợp một môi trường dùng ISO và ảnh filesystem |
| Xuất hiện thiết bị `TYPE=disk` ngoài dự kiến | Dừng, tắt VM, kiểm tra cấu hình; không mount hoặc thử sửa |
| Root có thể là `overlay` và có tùy chọn `rw` | Không mâu thuẫn với bài tập: môi trường live cần vùng ghi tạm; đó không phải quyền ghi vào ổ thật |
| `RO=0` hoặc `RM=1` trên một thiết bị | Không chứng minh thiết bị an toàn để xóa, không chứng minh đang bảo toàn nguyên trạng |
| `command -v` không in đường dẫn cho một tên | Công cụ chưa sẵn sàng theo PATH hiện tại; chưa đủ điều kiện cam kết dùng nó khi ngoại tuyến |

Ghi vào phiếu diễn tập: tên ISO, ngày thử, firmware, kết quả vào desktop, thiết bị nhìn thấy, công cụ thiếu và kết luận đạt/chưa đạt. Không ghi mật khẩu hoặc recovery key.

Tắt VM, không cài đặt và không lưu trạng thái để tái sử dụng làm môi trường đáng tin. Giữ ISO đã kiểm chứng cùng phiếu kết quả; bỏ cấu hình VM dùng một lần theo quy trình của phòng lab. Việc boot thành công trong VM **không chứng minh USB vật lý đã ghi tốt** hoặc phần cứng máy đích tương thích. Hai việc đó cần lần kiểm thử riêng được cấp quyền.

## 8. Checklist sẵn sàng trước một ca cứu hộ

- [ ] Xác nhận đúng máy, người phê duyệt và phạm vi dữ liệu được tiếp cận.
- [ ] ISO có nguồn rõ ràng, chữ ký và checksum đã được kiểm chứng.
- [ ] Biết kiến trúc, kiểu boot, yêu cầu driver và giới hạn của môi trường cứu hộ.
- [ ] Nếu đã tạo USB: có nhãn và biên bản kiểm thử, không chỉ có thông báo ghi thành công.
- [ ] Công cụ cần thiết và tài liệu tương ứng có thể dùng khi không có Internet.
- [ ] Sơ đồ lưu trữ, định danh thiết bị và cấu hình quan trọng có bản được bảo vệ ngoài máy lỗi.
- [ ] Người được phép có thể lấy khóa phục hồi mà không phụ thuộc máy đang hỏng.
- [ ] Bản sao lưu có phạm vi, thời điểm và kết quả phục hồi thử rõ ràng.
- [ ] Có nơi lưu biên bản an toàn, đích phục hồi riêng và điều kiện dừng đã thống nhất.

**Điểm cần nhớ:** chuẩn bị cứu hộ là giảm số quyết định phải đoán trong lúc sự cố. ISO đáng tin, công cụ đúng việc, hồ sơ đủ dùng và ranh giới không ghi quan trọng hơn việc nhớ nhiều lệnh sửa lỗi.

