# Cài Ubuntu Desktop và Ubuntu Server với sơ đồ phân vùng đã thiết kế

## 1. Mục tiêu và phạm vi

Bài thực hành tổng hợp này thuộc nội dung quản trị Linux, sử dụng Ubuntu làm môi trường học tập. Kết quả cần đạt không chỉ là màn hình đăng nhập: người học phải chứng minh hệ điều hành được cài trên đúng đĩa ảo, đúng chế độ khởi động và đúng các hệ thống tệp đã thiết kế.

Sau bài học, bạn có thể:

- Chuyển yêu cầu sử dụng máy trạm và máy chủ thành bảng phân vùng có dung lượng, kiểu hệ thống tệp và điểm gắn rõ ràng.
- Cài Ubuntu Desktop bằng giao diện đồ họa và Ubuntu Server bằng trình cài Subiquity.
- Đối chiếu thiết kế với cấu hình đang hoạt động và cấu hình được lưu cho lần khởi động tiếp theo.
- Phân biệt lỗi khởi động, thiếu điểm gắn, sai đơn vị dung lượng và lỗi mạng không liên quan đến phân vùng.

**Phạm vi phiên bản:** Ubuntu **24.04 LTS, nhánh 24.04.x, kiến trúc amd64**, firmware UEFI, bảng phân vùng GPT, các phân vùng ext4 thông thường. Ghi lại tên ISO và phiên bản trình cài thực tế. Nhãn nút và cách biểu diễn dung lượng có thể khác giữa các point release hoặc sau khi cập nhật trình cài. Không lấy màn hình của bản Ubuntu khác làm tiêu chuẩn duy nhất.

Bài không bao gồm dual boot, nâng cấp hệ điều hành, LVM, RAID, ZFS, mã hóa đĩa, ngủ đông hoặc giữ lại dữ liệu cũ. Đây là các quyết định thiết kế riêng, không phải tùy chọn nên bật thử giữa một bài cài đặt. Danh sách ảnh cài của nhánh đã chọn nằm tại [Ubuntu 24.04 releases](https://releases.ubuntu.com/24.04/).

> **Giới hạn an toàn bắt buộc:** chỉ thực hành trên hai máy ảo mới, có thể bỏ đi, dùng các đĩa ảo trống. Không áp dụng trên máy thật, máy đang dùng, máy chủ sản xuất hoặc đĩa có dữ liệu. Không gắn đĩa vật lý, raw disk, USB, phân vùng của máy chủ hay thiết bị lưu trữ dùng chung vào VM. Các thao tác cài đặt trong bài là hướng dẫn cho môi trường lab; bài viết không phải bằng chứng rằng một máy đã được cài thành công.

## 2. Tình huống thực hành

Bạn chuẩn bị một cặp máy Linux cho nhóm học tập:

- **Máy trạm `lab-desktop`:** người dùng làm việc trong môi trường đồ họa. Dữ liệu cá nhân cần nằm trên hệ thống tệp `/home` riêng.
- **Máy chủ `lab-server`:** quản trị qua console trong bài này. Tách `/var` để quan sát dung lượng thay đổi của log, bộ nhớ đệm và dữ liệu hệ thống; tách `/srv` cho dữ liệu dịch vụ dự kiến.

Đây là **một bài lab gồm hai VM độc lập**, không phải cài hai hệ điều hành lên cùng đĩa.

### 2.1. Tài nguyên được cấp

Các con số dưới đây là cấu hình đề xuất cho bài, không phải tuyên bố cấu hình tối thiểu của Ubuntu.

| Thuộc tính | VM Desktop | VM Server |
|---|---|---|
| Tên máy | `lab-desktop` | `lab-server` |
| CPU | 2 vCPU | 2 vCPU |
| RAM | 4 GiB | 4 GiB |
| Đĩa cài đặt | Một đĩa ảo mới 64 GiB | Một đĩa ảo mới 80 GiB |
| Firmware | UEFI | UEFI |
| ISO | Desktop 24.04.x amd64 | Live Server 24.04.x amd64 |
| Mạng | NAT, DHCP | NAT, DHCP |
| Quản trị | Desktop và terminal | Console của phần mềm ảo hóa |
| Dữ liệu có sẵn | Không có | Không có |

Nếu máy chủ ảo hóa thiếu RAM, chạy lần lượt hai VM. Không giảm dung lượng đĩa mà vẫn dùng nguyên sơ đồ bên dưới. Đĩa cấp phát động chỉ tiết kiệm dung lượng chiếm trên máy chủ lúc đầu; vẫn phải có dung lượng vật lý dự phòng để quá trình cài không hết chỗ.

Trước khi bật VM, xác nhận:

1. Danh sách lưu trữ chỉ có **một đĩa ảo ghi được** và một ổ quang gắn ISO.
2. Không có disk passthrough, thư mục dữ liệu thật được ánh xạ để dùng làm đích cài, hoặc thiết bị USB được chuyển tiếp.
3. Không dùng bridged network và không cấu hình chuyển tiếp cổng cho bài này.
4. Có thể truy cập console nếu hệ điều hành chưa có mạng.
5. Có snapshot/checkpoint của VM trống nếu nền tảng hỗ trợ. Nếu không, lưu lại cấu hình để có thể tạo VM trống mới.

## 3. Thiết kế trước khi mở trình cài

### 3.1. Bốn khái niệm cần nối đúng

- **Đĩa:** thiết bị lưu trữ mà VM nhìn thấy, ví dụ `/dev/vda`, `/dev/sda` hoặc `/dev/nvme0n1`.
- **Phân vùng:** vùng trên đĩa được mô tả trong GPT. Tên có thể là `/dev/vda2` hoặc `/dev/nvme0n1p2`.
- **Hệ thống tệp:** cấu trúc quản lý dữ liệu, trong bài dùng ext4 cho Linux và FAT32 cho ESP.
- **Điểm gắn:** vị trí hệ thống tệp xuất hiện trong cây thư mục, chẳng hạn `/`, `/home` hoặc `/srv`.

Tạo một thư mục tên `/home` không đồng nghĩa đã có phân vùng `/home` riêng. Nếu không có mount riêng, dữ liệu dưới thư mục ấy vẫn dùng dung lượng của hệ thống tệp gốc.

UEFI sử dụng **EFI System Partition (ESP)** để khởi động. ESP có loại phân vùng chuyên biệt; chỉ định dạng FAT32 mà thiếu vai trò ESP chưa đủ. Trong Ubuntu, ESP cần được gắn tại `/boot/efi`. Subiquity có thể tự tạo ESP khi chọn đĩa khởi động. Xem [tài liệu storage chính thức của Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html#uefi-mode).

Trong sơ đồ không mã hóa này, `/boot` nằm trong `/`; **`/boot` và `/boot/efi` không phải một điểm gắn**. Không tạo thêm phân vùng BIOS boot để sửa một VM đáng lẽ phải chạy UEFI.

### 3.2. Quy ước dung lượng

Thiết kế dùng GiB:

- `1 GiB = 1 073 741 824 byte = 1024 MiB`.
- `1 GB = 1 000 000 000 byte`.
- Đĩa 64 GiB có thể được giao diện khác hiển thị khoảng 68,7 GB. Đây không phải tự nhiên có thêm dung lượng.

| Mức thiết kế | Nếu ô nhập dùng MiB | Nếu ô nhập dùng MB thập phân, làm tròn lên |
|---|---:|---:|
| 32 GiB | 32768 MiB | 34360 MB |
| 24 GiB | 24576 MiB | 25770 MB |
| 16 GiB | 16384 MiB | 17180 MB |

Chỉ dùng cột đúng với đơn vị được giao diện công bố. Không mặc định mọi chữ “M” đều là MiB. Nếu cách nhập chưa rõ, dừng trước bước xác nhận ghi và kiểm tra trợ giúp của trình cài.

Gọi:

- `D`: dung lượng đĩa ảo.
- `E`: dung lượng ESP thực tế.
- `A`: phần chênh do bảng phân vùng, căn chỉnh và các khe hở nhỏ.
- `R`: phần còn lại dành cho phân vùng dữ liệu cuối.

Bài cho phép ESP do trình cài sinh trong khoảng **538 MiB đến 2 GiB**, với 1 GiB là giá trị minh họa. Cận dưới theo tài liệu Subiquity; cận trên là giới hạn thiết kế của riêng bài này. Ghi `E` thực tế, không cố tạo ESP thứ hai chỉ vì ESP đầu không tròn 1 GiB. Nếu ESP nằm ngoài khoảng đã cho, dừng để cập nhật thiết kế thay vì tự thu nhỏ phân vùng khởi động.

### 3.3. Bảng phân vùng Desktop

| Vai trò | Điểm gắn | Kiểu | Dung lượng thiết kế | Xử lý trong VM trống |
|---|---|---|---:|---|
| Khởi động UEFI | `/boot/efi` | ESP, FAT32 | `E` | Tạo hoặc giữ ESP vừa được trình cài tạo |
| Hệ điều hành và ứng dụng | `/` | ext4 | 32 GiB | Tạo mới, định dạng |
| Dữ liệu cá nhân | `/home` | ext4 | Toàn bộ phần còn lại `R` | Tạo mới, định dạng |

`R_desktop = 64 GiB - E - 32 GiB - A`.

Với `E = 1 GiB`, `/home` sẽ gần 31 GiB, nhỏ hơn một chút vì `A`. Không nhập cứng 31 GiB nếu phần trống thực tế nhỏ hơn.

### 3.4. Bảng phân vùng Server

| Vai trò | Điểm gắn | Kiểu | Dung lượng thiết kế | Xử lý trong VM trống |
|---|---|---|---:|---|
| Khởi động UEFI | `/boot/efi` | ESP, FAT32 | `E` | Tạo hoặc giữ ESP vừa được trình cài tạo |
| Hệ điều hành | `/` | ext4 | 24 GiB | Tạo mới, định dạng |
| Dữ liệu thay đổi của hệ thống | `/var` | ext4 | 16 GiB | Tạo mới, định dạng |
| Dữ liệu dịch vụ | `/srv` | ext4 | Toàn bộ phần còn lại `R` | Tạo mới, định dạng |

`R_server = 80 GiB - E - 24 GiB - 16 GiB - A`.

Với `E = 1 GiB`, `/srv` sẽ gần 39 GiB.

Hai VM dùng cùng nguyên tắc khởi động nhưng ưu tiên dữ liệu khác nhau. Tách `/var` giúp giới hạn vùng log có thể chiếm, nhưng khi chính `/var` đầy, dịch vụ vẫn có thể lỗi. Tách `/home` không thay thế sao lưu và không tự bảo toàn dữ liệu khi chọn nhầm định dạng trong lần cài khác.

### 3.5. Các quyết định đã cố định

- Không dùng tùy chọn tự động chiếm toàn đĩa rồi coi sơ đồ mặc định là kết quả của thiết kế thủ công.
- Không bật LVM, RAID hoặc mã hóa trong bài này.
- Không tạo phân vùng swap riêng. Nếu trình cài tạo swap file, ghi lại đường dẫn và dung lượng thực tế; file ấy chiếm chỗ trong hệ thống tệp chứa nó.
- Bài không yêu cầu một kích thước swap cố định, không kiểm thử thiếu RAM và không nghiệm thu ngủ đông. Nếu không có swap hoạt động, ghi rõ kết quả ấy, không tự thêm swap giữa bài.

## 4. Chuẩn bị ISO và kiểm tra môi trường

### 4.1. Kiểm tra ảnh cài

Lấy ảnh từ nhánh [Ubuntu 24.04 chính thức](https://releases.ubuntu.com/24.04/) cùng `SHA256SUMS` và `SHA256SUMS.gpg` tương ứng. Không dùng ảnh WSL hoặc ảnh cloud để thay cho ISO cài tương tác.

Có hai việc khác nhau:

1. Xác thực chữ ký của danh sách checksum bằng khóa ký ảnh Ubuntu đã được kiểm tra fingerprint từ nguồn tin cậy.
2. Đối chiếu SHA-256 của đúng tệp ISO với danh sách đã xác thực.

Checksum khớp một danh sách chưa xác thực không tự chứng minh nguồn gốc. Làm theo [hướng dẫn xác minh bản tải của Canonical](https://ubuntu.com/tutorials/how-to-verify-ubuntu); lưu trạng thái xác minh, không ghi “đã kiểm tra” nếu chỉ tải tệp thành công.

Gắn ISO làm ổ quang ảo. **Không cần ghi USB hoặc tạo USB boot** cho bài VM này.

### 4.2. Điểm dừng trước phân vùng

Sau khi boot ISO, xác nhận firmware UEFI trong cấu hình VM. Nếu mở terminal hoặc shell đọc thông tin, dùng:

```bash
if [ -d /sys/firmware/efi ]; then
    printf 'Firmware: UEFI\n'
else
    printf 'STOP: không ở chế độ UEFI\n'
fi

lsblk -d -o NAME,PATH,SIZE,MODEL,SERIAL,TYPE
lsblk -o NAME,SIZE,TYPE,PTTYPE,FSTYPE,MOUNTPOINTS
```

Đây là lệnh quan sát, không tạo bảng phân vùng hoặc định dạng đĩa. Đối chiếu đĩa loại `disk` với dung lượng và định danh trong cấu hình VM. Model/serial có thể trống; khi đó dùng thông tin controller, đường dẫn thiết bị, kích thước và cấu hình VM để đối chiếu.

Ổ quang thường có loại `rom`; môi trường live có thể có thiết bị `loop`. “Một đĩa ghi được” không có nghĩa toàn bộ đầu ra chỉ được có một dòng.

Nếu thấy phân vùng hoặc hệ thống tệp có sẵn trên đĩa đích, **dừng bài**. Không xóa chúng để làm cho kết quả giống hình minh họa. Xác minh lại VM hoặc tạo một VM trống mới. Không suy luận đĩa an toàn chỉ từ tên `sda`.

Lệnh `lsblk` cho phép chọn rõ các cột và xuất kích thước theo byte; đây là cách tránh lệ thuộc định dạng đầu ra mặc định. Tham khảo [manpage lsblk của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/lsblk.8.html).

## 5. Cài Ubuntu Desktop

### 5.1. Đi qua các màn hình không liên quan đến đĩa

Boot ISO Desktop trong `lab-desktop`. Chọn ngôn ngữ, bàn phím và mạng NAT/DHCP; dùng cài tương tác. Chọn bộ ứng dụng mặc định để giữ phạm vi gọn. Với VM này, không cần thử cài driver phần cứng riêng hoặc thêm ứng dụng ngoài yêu cầu.

Tại phần thiết lập đĩa, chọn **Manual installation/Manual partitioning**, không chọn **Erase disk and install Ubuntu**. Trước khi bắt đầu cài phải đọc bản tóm tắt cấu hình. Các nhãn này được mô tả trong [hướng dẫn Ubuntu Desktop 24.04 của Canonical](https://ubuntu.com/desktop/docs/en/24.04/tutorial/install-ubuntu-desktop/).

### 5.2. Ánh xạ thiết kế vào giao diện

Dùng bảng Desktop ở mục 3 làm phiếu thi công:

1. Chọn đúng đĩa ảo 64 GiB đã đối chiếu, dùng GPT.
2. Kiểm tra ESP. Nếu trình cài đã tạo ESP trên đĩa này, sử dụng ESP đó. Nếu chưa có, dùng chức năng tạo phân vùng EFI System Partition của giao diện; xác nhận FAT32 và `/boot/efi`.
3. Từ vùng trống, tạo phân vùng ext4 cho `/`, dung lượng tương đương 32 GiB theo đơn vị giao diện.
4. Tạo phân vùng ext4 cho `/home` bằng phần trống còn lại.
5. Đối chiếu lại: ba vai trò, đúng điểm gắn, không có LVM hoặc phân vùng dữ liệu lạ.
6. Nếu có mục chọn đĩa bootloader, chọn chính đĩa ảo của VM, không chọn ổ quang. Không tự thay đổi firmware để làm mất cảnh báo ESP.

Nếu giao diện không có cách thiết lập ESP như dự kiến, không chuyển sang terminal chạy công cụ chia đĩa. Kiểm tra lại ISO, chế độ UEFI và tài liệu của đúng bản trình cài trước khi tiếp tục.

### 5.3. Cổng xác nhận trước khi ghi

Chỉ tiếp tục khi trả lời **có** cho toàn bộ các câu hỏi sau:

- Đúng `lab-desktop`, đúng một đĩa ảo trống, không có thiết bị thật?
- Dung lượng đĩa khớp với cấu hình 64 GiB sau khi đổi đơn vị?
- GPT, ESP đúng vai trò và đúng điểm gắn `/boot/efi`?
- Có ext4 `/` khoảng 32 GiB và ext4 `/home` riêng?
- Các hành động định dạng chỉ tác động đến đĩa ảo trống đã cấp?
- Đã lưu ảnh màn hình hoặc bản chép bảng tóm tắt trước khi cài?

Hoàn tất tài khoản có quyền quản trị, đặt hostname `lab-desktop`, dùng mật khẩu riêng cho lab và yêu cầu mật khẩu khi đăng nhập. Không ghi mật khẩu vào báo cáo. Chọn múi giờ phù hợp, chẳng hạn `Asia/Ho_Chi_Minh` cho tình huống này.

Nút xác nhận cuối là ranh giới chuyển từ kế hoạch sang ghi đĩa ảo. Nếu thông tin chưa khớp, quay lại trước ranh giới đó. Sau khi cài xong, tháo ISO theo yêu cầu và boot từ đĩa ảo.

## 6. Cài Ubuntu Server

### 6.1. Thiết lập ban đầu

Boot ISO Live Server trong VM `lab-server`. Chọn bàn phím và cài Ubuntu Server tiêu chuẩn. Dùng DHCP trên mạng NAT, để trống proxy nếu lab không có proxy; kiểm tra mirror có thể truy cập.

Ghi nhận nếu cập nhật trình cài vì phiên bản đang sử dụng có thể thay đổi. Tài khoản đầu tiên có quyền `sudo`. Bỏ qua cài OpenSSH và các featured snaps để bài chỉ tập trung vào cài đặt lưu trữ; quản trị bằng console. Thứ tự màn hình có thể thay đổi; xem [walk-through chính thức của Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/screen-by-screen.html).

### 6.2. Thi công bảng phân vùng Server

Ở phần storage, dùng **Custom storage layout**. Subiquity hỗ trợ thêm GPT partition và để trống ô Size để dùng phần còn lại. Việc chọn boot device trong chế độ UEFI có thể tạo ESP tự động. Nguồn mô tả chức năng: [Configuring storage](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

Áp dụng vào đĩa ảo 80 GiB đã đối chiếu:

| Thứ tự kiểm tra | Hành động theo thiết kế lab | Kết quả cần thấy |
|---|---|---|
| 1 | Chọn đĩa ảo làm boot device | ESP trên đúng đĩa, `/boot/efi` |
| 2 | Thêm phân vùng Linux thứ nhất | ext4, `/`, 24 GiB |
| 3 | Thêm phân vùng Linux thứ hai | ext4, `/var`, 16 GiB |
| 4 | Dùng vùng trống còn lại | ext4, `/srv`, dung lượng `R_server` |

Đừng chọn “Create volume group” trong bài này. Việc trình cài có hỗ trợ LVM không làm cho một cấu hình LVM trở thành tương đương với sơ đồ phân vùng ext4 trực tiếp đã giao.

Trước khi chấp nhận cảnh báo ghi:

- Đọc cả phần tóm tắt hệ thống tệp lẫn danh sách thiết bị.
- Có đúng bốn vai trò trong bảng Server.
- `/var` và `/srv` là các hệ thống tệp riêng, không chỉ là tên thư mục.
- Không có phân vùng boot trên một thiết bị khác.
- Dung lượng cố định khớp sau đổi đơn vị; ESP và phần còn lại đúng quy tắc thiết kế.
- Đã lưu bằng chứng trước bước xác nhận.

**Chú ý khác biệt quan trọng:** Subiquity có thể bắt đầu cài trong nền ngay sau khi bạn xác nhận storage. Đừng chờ đến màn hình tài khoản mới thực hiện kiểm tra an toàn. Cơ chế này được nêu trong [mô tả màn hình Storage của Canonical](https://canonical-subiquity.readthedocs-hosted.com/en/latest/tutorial/screen-by-screen.html#storage).

Hoàn thành hostname `lab-server` và tài khoản quản trị riêng cho lab. Chờ quá trình cài hoàn tất, đọc lỗi nếu có, tháo ISO rồi khởi động vào hệ điều hành từ đĩa ảo.

## 7. Nghiệm thu bằng dữ liệu, không chỉ bằng màn hình đăng nhập

Tất cả lệnh bên dưới chạy **trong VM vừa cài**, không chạy trên máy chủ ảo hóa. Chúng chỉ đọc cấu hình và trạng thái; không cần dùng lệnh chia đĩa, tạo hệ thống tệp hoặc sửa `fstab`.

### 7.1. Danh tính, phiên bản và boot

Trên mỗi VM:

```bash
cat /etc/os-release
hostnamectl
uname -r

if [ -d /sys/firmware/efi ]; then
    printf 'UEFI: PASS\n'
else
    printf 'UEFI: FAIL\n'
fi

lsblk -b -o NAME,SIZE,TYPE,PTTYPE,PARTTYPE,FSTYPE,UUID,MOUNTPOINTS
```

Kiểm tra:

- `VERSION_ID` là `24.04`; ghi `PRETTY_NAME` đầy đủ, không ép kernel phải giống một số phiên bản mẫu.
- Hostname khớp với vai trò VM.
- Chạy trong UEFI.
- Đĩa có GPT; ESP có loại phù hợp và FSTYPE được Linux báo là `vfat`.
- Các phân vùng dữ liệu là ext4 trực tiếp, không phải LV dưới một volume group.

Với GPT, mã loại ESP thường được biểu diễn là `c12a7328-f81f-11d2-ba4b-00a0c93ec93b`. Đối chiếu cùng vai trò boot và điểm gắn; không chấp nhận “có FAT32” như bằng chứng duy nhất.

### 7.2. Kiểm tra đúng điểm gắn

Chung cho cả hai VM:

```bash
findmnt --mountpoint / -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint /boot/efi -o TARGET,SOURCE,FSTYPE,OPTIONS
```

Riêng Desktop:

```bash
findmnt --mountpoint /home -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT / /home /boot/efi
```

Riêng Server:

```bash
findmnt --mountpoint /var -o TARGET,SOURCE,FSTYPE,OPTIONS
findmnt --mountpoint /srv -o TARGET,SOURCE,FSTYPE,OPTIONS
df -hT / /var /srv /boot/efi
```

Mỗi điểm gắn bắt buộc phải có dòng tương ứng và trỏ đến phân vùng dự kiến. Nếu truy vấn `--mountpoint /srv` không tìm thấy dòng nào, không coi đó là PASS chỉ vì `ls /srv` vẫn hoạt động.

`findmnt --target /srv` trả về hệ thống tệp chứa đường dẫn, có thể là `/`. Nó hữu ích để tìm nơi dữ liệu đang nằm nhưng không đủ chứng minh `/srv` là mount riêng. Tra ngay trong VM bằng `man findmnt` khi cần phân biệt hai chế độ.

Không dùng riêng cột `Avail` của `df` để so dung lượng thiết kế. `df` mô tả hệ thống tệp sau định dạng; metadata, dung lượng dành riêng và dữ liệu đã cài khiến số đó khác kích thước phân vùng. Dùng kích thước byte từ `lsblk` cho phép so sánh phân vùng.

### 7.3. Kiểm tra cấu hình cho lần boot sau

```bash
cat /etc/fstab
sudo blkid
sudo findmnt --verify --verbose
swapon --show
cat /proc/swaps
```

Đối chiếu từng UUID trong `fstab` với kết quả thiết bị thực tế. Không chép UUID từ ví dụ hoặc từ VM còn lại. Một mount đang hoạt động chưa chứng minh cấu hình cho lần boot sau đã đúng.

`findmnt --verify` kiểm tra cấu hình, không tự gắn các hệ thống tệp; vẫn phải đọc cảnh báo và kiểm tra sau khởi động lại. Với swap, `swapon --show` chỉ liệt kê các vùng swap đang hoạt động, không phải yêu cầu bật swap mới. Tham khảo [tài liệu swapon của dự án util-linux](https://github.com/util-linux/util-linux/blob/v2.39.3/sys-utils/swapon.8.adoc).

Sau khi lưu kết quả, khởi động lại VM bằng menu hệ điều hành hoặc console quản trị thích hợp. Giữ nguyên firmware UEFI và để ISO đã tháo. Lặp lại kiểm tra mount. Không nghiệm thu một máy chỉ khởi động được khi vẫn giữ ISO.

### 7.4. Phần mạng chỉ dùng để phân loại lỗi

```bash
ip -brief address
ip route
resolvectl status
```

Ghi lại interface, địa chỉ DHCP và default route. Không yêu cầu IP cố định vì tình huống đã chọn DHCP. Nếu không có mạng nhưng các mount và boot đúng, báo riêng lỗi mạng; không cài lại hoặc chia lại đĩa để “sửa Internet”. Bài chưa yêu cầu chỉnh Netplan, cập nhật APT hay cài Snap.

## 8. Ví dụ đối chiếu có lời giải

Các bảng dưới là **dữ liệu minh họa để luyện đọc**, không phải kết quả đã chạy trên máy của người học. Giả sử cả hai ESP đều có kích thước 1 GiB và phần chênh căn chỉnh `A` là 2 MiB.

### 8.1. Tính dung lượng còn lại

**Desktop:**

```text
D = 64 GiB = 65536 MiB
E = 1024 MiB
/ = 32768 MiB
A = 2 MiB

/home = 65536 - 1024 - 32768 - 2
      = 31742 MiB
      ≈ 30,998 GiB
```

**Server:**

```text
D = 80 GiB = 81920 MiB
E = 1024 MiB
/ = 24576 MiB
/var = 16384 MiB
A = 2 MiB

/srv = 81920 - 1024 - 24576 - 16384 - 2
     = 39934 MiB
     ≈ 38,998 GiB
```

Không cộng phần `/home` của Desktop vào phần `/srv` của Server; đó là hai đĩa độc lập. Nếu `E` thực tế khác 1 GiB, thay lại `E` trước khi đánh giá phần còn lại.

### 8.2. Đọc cây phân vùng

Ví dụ rút gọn:

```text
lab-desktop
vda       64G   disk
├─vda1     1G   part  vfat  /boot/efi
├─vda2    32G   part  ext4  /
└─vda3   ~31G   part  ext4  /home

lab-server
vda       80G   disk
├─vda1     1G   part  vfat  /boot/efi
├─vda2    24G   part  ext4  /
├─vda3    16G   part  ext4  /var
└─vda4   ~39G   part  ext4  /srv
```

Tên `vda` và số thứ tự phân vùng chỉ minh họa. Trên VM dùng SATA hoặc NVMe, tên sẽ khác. Dấu `~` trong ví dụ là ký hiệu giải thích, không phải đầu ra nguyên văn của `lsblk`.

Giả sử trên Server, lệnh kiểm tra mount cho kết quả:

```text
TARGET SOURCE    FSTYPE
/      /dev/vda2 ext4
/var   /dev/vda3 ext4
/srv   /dev/vda4 ext4
```

Kết quả này chứng minh ba điểm gắn đang hoạt động trên ba phân vùng khác nhau, nhưng chưa đủ kết luận toàn bài PASS. Còn phải đối chiếu kích thước, ESP, GPT, `fstab` và khả năng khởi động lại.

Ngược lại, nếu `df -hT /srv` trả về nguồn `/dev/vda2` và truy vấn mount chính xác không thấy `/srv`, thì thư mục `/srv` đang dùng root filesystem. Sơ đồ Server **không đạt**, dù bạn có thể tạo hoặc nhìn thấy thư mục ấy.

## 9. Chẩn đoán lỗi theo bằng chứng

| Hiện tượng | Kiểm tra đầu tiên | Cách xử lý trong phạm vi lab |
|---|---|---|
| Không thấy đĩa trống dự kiến | Cấu hình đĩa/controller của đúng VM | Dừng, sửa cấu hình VM; không chọn đại đĩa khác |
| Đĩa có dữ liệu hoặc nhiều đĩa ghi được | Danh sách lưu trữ VM và `lsblk` | Không xác nhận ghi; trở về VM trống đúng yêu cầu |
| Trình cài đòi BIOS boot partition | Firmware và `/sys/firmware/efi` | Boot lại ISO bằng UEFI, không pha trộn sơ đồ BIOS |
| Không đủ chỗ cho phân vùng cuối | Đơn vị nhập, `E`, phân vùng đã tạo | Tính lại `R`; dùng phần trống còn lại thay vì ép số tròn |
| Có thư mục `/home` nhưng không có mount | `findmnt --mountpoint /home` | Ghi FAIL; đối chiếu lựa chọn mount trong thiết kế |
| Reboot lại vào trình cài | ISO và thứ tự boot | Tháo ISO; giữ boot từ đĩa ảo đúng VM |
| Firmware báo không có thiết bị boot | UEFI, boot device, ESP | Thu thập bằng chứng; không chạy lệnh sửa GRUB mù |
| Vào emergency mode sau reboot | Thông báo console, UUID và `fstab` nếu đọc được | Ghi lỗi cụ thể; dùng bản lab trống để làm lại sau khi sửa kế hoạch |
| Kích thước `df` nhỏ hơn số đã cấp | Kích thước phân vùng từ `lsblk -b` | Phân biệt dung lượng đĩa, phân vùng, filesystem và chỗ còn trống |
| Cài bị ngắt vì máy chủ hết chỗ | Dung lượng vật lý còn lại của nền tảng VM | Dừng, giải quyết tài nguyên; không ghi nhận cài thành công |
| Không tải được mirror | DHCP, route, DNS trong VM | Tách lỗi mạng khỏi lỗi storage |

Nếu phát hiện sai trước xác nhận ghi, quay lại sửa kế hoạch trong giao diện. Nếu đã xác nhận ghi hoặc cài dở, không giả định nút Back sẽ khôi phục được đĩa.

Với bài chỉ dùng VM bỏ đi, cách quay lui ưu tiên là tắt VM và phục hồi checkpoint trống hoặc tạo lại **đúng VM và đĩa ảo lab**. Trước khi xóa hoặc thay đĩa, kiểm tra lại đường dẫn và định danh trong phần mềm ảo hóa. Không xóa file đĩa của VM khác, không thử “dọn” đĩa vật lý của máy chủ và không dùng lệnh ghi đĩa từ bài hướng dẫn khác.

## 10. Tiêu chí hoàn thành và báo cáo

### 10.1. Bảng nghiệm thu

| Tiêu chí | Desktop | Server |
|---|---|---|
| Chỉ tác động VM trống được cấp | Bắt buộc | Bắt buộc |
| Ubuntu 24.04.x amd64, hostname đúng | `lab-desktop` | `lab-server` |
| Firmware UEFI và GPT | Bắt buộc | Bắt buộc |
| ESP trong khoảng thiết kế, mount `/boot/efi` | Bắt buộc | Bắt buộc |
| Root ext4 trực tiếp | 32 GiB | 24 GiB |
| Mount dữ liệu riêng | `/home` | `/var` 16 GiB và `/srv` |
| Phân vùng cuối dùng phần còn lại | `64 - E - 32 - A` | `80 - E - 24 - 16 - A` |
| UUID/cấu hình mount đối chiếu được | Bắt buộc | Bắt buộc |
| Boot từ đĩa, mount đúng sau reboot | Bắt buộc | Bắt buộc |
| Swap thực tế được ghi nhận | Có file hoặc không có, nêu rõ | Có file hoặc không có, nêu rõ |

Cho phép sai số **±1%** ở các dung lượng cố định do làm tròn đầu vào; không dùng sai số này để bỏ qua việc nhập nhầm GB thành GiB. ESP và phân vùng cuối kiểm tra theo quy tắc riêng, không theo một số tròn giả định. Không chấm dung lượng filesystem còn trống thay cho kích thước phân vùng.

Một VM chỉ PASS khi đủ các tiêu chí bắt buộc. Một VM PASS không làm cho VM còn lại tự động PASS.

### 10.2. Mẫu ghi kết quả

```text
VM:
Tên ISO:
SHA-256/chữ ký: đã xác minh / chưa xác minh, bằng chứng:
Phiên bản Ubuntu:
Phiên bản trình cài, có cập nhật hay không:
Firmware:
Đĩa đích, dung lượng byte, model/serial nếu có:
Kiểu bảng phân vùng:
ESP: thiết bị, kích thước, loại, filesystem, điểm gắn:
Các phân vùng Linux: thiết bị, byte/GiB, filesystem, điểm gắn:
Swap đang hoạt động:
Đối chiếu UUID và cấu hình mount:
Kết quả boot khi tháo ISO:
Kết quả mount sau reboot:
Trạng thái mạng, nếu có lỗi:
Sai lệch so với thiết kế và giải thích:
Kết luận: PASS / FAIL / CHƯA KIỂM TRA
```

Nộp kèm bảng thiết kế, bằng chứng tóm tắt **trước khi ghi**, kết quả quan sát sau cài và sau reboot. Không nộp mật khẩu, private key hoặc ảnh chứa thông tin đăng nhập.

Nếu chưa được phép chạy VM, có thể làm phần thiết kế và phân tích dữ liệu minh họa. Khi đó ghi **“chưa thực hiện cài đặt”**, không đánh dấu PASS cho các bước chưa chạy.

## 11. Câu hỏi tự kiểm tra

1. Vì sao chọn Manual/Custom thay vì dùng toàn bộ đĩa tự động trong tình huống này?
2. Vì sao `/home` xuất hiện trong cây thư mục nhưng có thể vẫn chưa đạt yêu cầu?
3. Nếu ESP Server là 768 MiB thay vì 1 GiB, các phân vùng cố định có phải đổi không?
4. `df` cho biết ít chỗ trống hơn kích thước phân vùng có luôn là lỗi cài đặt không?
5. Vì sao cần tháo ISO và kiểm tra sau reboot?
6. Tách `/var` có làm cho máy chủ miễn nhiễm với lỗi hết dung lượng không?

**Gợi ý đối chiếu:**

1. Bài yêu cầu thực hiện sơ đồ riêng đã thiết kế, không chỉ nhận sơ đồ mặc định.
2. Cần chứng minh có hệ thống tệp gắn riêng tại đúng điểm; sự tồn tại của thư mục chưa đủ.
3. Giữ `/` 24 GiB và `/var` 16 GiB; dùng `E = 768 MiB` để tính lại phần `/srv`, cùng phần chênh `A`.
4. Không. Phải phân biệt kích thước phân vùng, phần dành cho filesystem và dữ liệu đã sử dụng.
5. Để chứng minh hệ thống khởi động độc lập từ đĩa và cấu hình mount tồn tại qua lần boot mới.
6. Không. Nó tạo ranh giới dung lượng; chính `/var` vẫn cần giám sát và có thể đầy.

Điểm cốt lõi của bài là giữ được chuỗi bằng chứng: **yêu cầu → bảng thiết kế → tóm tắt trước khi ghi → trạng thái sau cài → trạng thái sau reboot**. Chuỗi ấy hữu ích hơn việc nhớ vị trí của một nút trong một phiên bản trình cài.

