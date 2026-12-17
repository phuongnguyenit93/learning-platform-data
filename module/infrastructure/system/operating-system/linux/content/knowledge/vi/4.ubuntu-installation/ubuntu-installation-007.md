# Thiết lập mã hóa đĩa, LVM và mật khẩu khôi phục khi cài đặt

Mã hóa đĩa giúp bảo vệ dữ liệu lưu trên thiết bị khi người khác không có phương tiện mở khóa. LVM giúp tổ chức các vùng lưu trữ linh hoạt hơn. Hai chức năng thường được trình cài Ubuntu kết hợp trong một lựa chọn, nhưng chúng giải quyết những vấn đề khác nhau và không thay thế bản sao lưu.

Bài học thuộc chương Cài đặt Ubuntu của module OPERATING_SYSTEM_LINUX. Phần thực hành chính dùng một đĩa ảo mới được phép xóa để cài Ubuntu với LVM và mã hóa bằng passphrase. Bài cũng phân biệt nhánh mã hóa hỗ trợ TPM và cách quản lý khóa khôi phục để bạn không nhầm các loại mật khẩu trong quá trình cài.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa LUKS, thiết bị đã mở khóa, LVM và hệ thống tệp.
- Chọn đúng LVM có hoặc không có mã hóa trong trình cài.
- Phân biệt mật khẩu đăng nhập, passphrase mở đĩa và khóa khôi phục.
- Lưu thông tin phục hồi ở nơi truy cập được khi máy không khởi động.
- Xác minh cấu trúc lưu trữ và thử khả năng mở khóa sau cài đặt.

## 1. Mã hóa đĩa bảo vệ trường hợp nào?

Khi máy tắt và đĩa chưa được mở khóa, mã hóa khối giúp bảo vệ dữ liệu thuộc vùng mã hóa trước việc đọc trực tiếp ổ đĩa hoặc khởi động một hệ khác để truy cập. Đây là mục tiêu quan trọng khi laptop bị mất hoặc ổ lưu trữ bị tháo ra. [Giải thích full disk encryption của Ubuntu](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/).

Sau khi mở khóa, hệ điều hành và các chương trình có quyền phù hợp có thể đọc dữ liệu. Mã hóa không tự ngăn mã độc đang chạy trong phiên đăng nhập, một tài khoản quản trị bị chiếm quyền hoặc người dùng xóa nhầm tệp.

Cũng không phải mọi byte trên đĩa đều nhất thiết được mã hóa trong mọi cấu hình mang tên full disk encryption. Thành phần phục vụ khởi động có thể nằm ngoài vùng mã hóa tùy thiết kế. Phải đọc cấu trúc thực tế để biết dữ liệu nào thuộc phạm vi bảo vệ.

Một bản sao dữ liệu được xuất từ hệ đang mở khóa sang USB có thể là bản rõ. Việc ổ hệ thống đã mã hóa không tự bảo vệ mọi bản backup, tệp đồng bộ hoặc dữ liệu gửi qua mạng.

## 2. LVM là lớp quản lý dung lượng, không phải mật mã

LVM dùng các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| PV — Physical Volume | Thiết bị được LVM dùng làm nguồn dung lượng |
| VG — Volume Group | Nhóm tập hợp dung lượng từ một hoặc nhiều PV |
| LV — Logical Volume | Thiết bị khối logic được cấp từ VG |
| Hệ thống tệp | Được tạo trên LV để lưu tệp, ví dụ ext4 |

LVM tạo các thiết bị khối logic để quản lý lưu trữ; các khái niệm PV, VG và LV không tự hàm ý dữ liệu đã mã hóa. [Tài liệu lvm(8)](https://man7.org/linux/man-pages/man8/lvm.8.html).

Một LV có thể được mở rộng khi các lớp bên dưới và VG còn dung lượng phù hợp. Điều này vẫn đòi hỏi thao tác đúng với hệ thống tệp; LVM không tự biến mọi phép thu nhỏ hay thay đổi kích thước thành an toàn.

Trong bài cài đặt, chưa cần tạo nhiều LV bằng tay. Trước tiên học cách đọc bố cục được trình cài tạo và phân biệt dung lượng còn trống trong VG với dung lượng còn trống bên trong hệ thống tệp.

## 3. LUKS và LVM có thể được xếp lớp như thế nào?

Một cấu trúc thường gặp khi chọn mã hóa LVM bằng passphrase:

```text
Đĩa vật lý hoặc đĩa ảo
├── vùng phục vụ khởi động theo chế độ của máy
└── phân vùng LUKS: dữ liệu trên đĩa được mã hóa
    └── thiết bị /dev/mapper/... sau khi mở khóa
        └── PV của LVM
            └── VG
                └── LV
                    └── hệ thống tệp và điểm gắn kết /
```

Đây là sơ đồ khái niệm cho nhánh thực hành, không phải tên thiết bị hoặc số phân vùng bắt buộc. Có những thiết kế khác, chẳng hạn mã hóa một LV riêng hoặc dùng một cơ chế khác như ZFS; không tự áp dụng sơ đồ trên cho mọi lựa chọn trong trình cài.

Về cơ chế LUKS, khóa volume dùng để mã hóa dữ liệu được bảo vệ qua thông tin khóa; passphrase giúp mở được khóa cần thiết chứ không đơn giản được chép thành khóa mã hóa toàn đĩa. Điều đó cho phép có nhiều thông tin mở khóa được quản lý qua các keyslot. [Cơ chế mã hóa Ubuntu](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/).

Hệ quả vận hành: thay mật khẩu tài khoản Linux không đồng nghĩa đổi passphrase LUKS; thêm hoặc bỏ một thông tin mở khóa cũng không tự tương đương việc mã hóa lại mọi dữ liệu.

## 4. Phân biệt các thông tin xác thực

| Thông tin | Được dùng lúc nào? | Có thay thế loại khác không? |
| --- | --- | --- |
| Mật khẩu tài khoản Ubuntu | Đăng nhập và xác thực các thao tác theo quyền tài khoản | Không tự mở được vùng LUKS nếu chưa đăng ký làm thông tin mở khóa |
| Passphrase mở đĩa | Mở vùng mã hóa ở giai đoạn khởi động hoặc phục hồi | Không tự là mật khẩu đăng nhập |
| Recovery passphrase/key | Đường mở khóa dự phòng đã được tạo và đăng ký với cơ chế mã hóa | Phải đúng hệ thống và cơ chế liên quan |
| PIN/passphrase cho TPM/FDE | Điều kiện bổ sung cho việc mở đĩa theo cấu hình TPM | Khác mật khẩu tài khoản và recovery key |
| Recovery key BitLocker | Phục hồi volume Windows được BitLocker bảo vệ | Không phải khóa khôi phục Ubuntu |

Ghi một câu bí mật vào giấy rồi gọi nó là “mật khẩu khôi phục” không làm nó có khả năng mở đĩa. Thông tin dự phòng chỉ có hiệu lực khi được hệ thống đăng ký hoặc tạo đúng quy trình và đã được xác minh.

### Chọn và lưu passphrase

Dùng một passphrase mạnh, riêng cho mục đích mở đĩa và có thể nhập chính xác ở màn hình trước đăng nhập. Xem bố cục bàn phím mà trình cài và màn hình mở khóa sử dụng; ký tự đặc biệt có thể nằm ở vị trí khác giữa các layout.

Không dùng một passphrase mẫu trong tài liệu cho đĩa thật. Không đặt bí mật trong lệnh shell, tên tệp, mô tả snapshot hoặc ảnh chụp nộp bài. Khi công cụ hỏi tương tác và không hiện ký tự, đó thường là hành vi nhập bí mật bình thường.

Lưu bản phục hồi trong kho mật khẩu truy cập được từ thiết bị khác hoặc phương tiện ngoại tuyến an toàn. Bản duy nhất nằm trên chính đĩa đang khóa tạo ra vòng phụ thuộc: cần khóa để đọc nơi lưu khóa.

## 5. Chọn nhánh cài đặt

Trình cài khác nhau giữa Ubuntu Desktop, Server và các bản phát hành. Tên tùy chọn cũng có thể đổi. Đọc mô tả chức năng và phiên bản ISO, không chỉ tìm một nhãn giống ảnh chụp cũ.

| Nhánh | Cách nhận diện | Phù hợp cho bài này |
| --- | --- | --- |
| LVM không mã hóa | Có quản lý volume logic nhưng không bật mã hóa | Dùng để phân biệt, không đáp ứng mục tiêu bảo vệ bằng mật mã |
| LVM mã hóa bằng passphrase | Bật LVM và mã hóa, thiết lập passphrase mở đĩa | Nhánh thực hành chính |
| Hardware-backed encryption/TPM | Có yêu cầu phần cứng và quy trình phục hồi riêng | Nhánh đối chiếu, chỉ chọn khi đúng môi trường |
| Lựa chọn khác như ZFS | Có thiết kế lưu trữ và mã hóa riêng | Không suy ra là LVM chỉ vì cũng có mã hóa |

Ubuntu Desktop mô tả “Encrypt with a passphrase” là nhánh kết hợp LVM và mã hóa; đồng thời có LVM không mã hóa và các phương án khác. [Các tính năng thiết lập đĩa của Ubuntu Desktop](https://ubuntu.com/desktop/docs/en/latest/reference/advanced-disk-setup-features/).

Trên Ubuntu Server dùng Subiquity, guided storage cho phép chọn LVM và mã hóa LUKS cùng passphrase khởi động. [Tài liệu cấu hình lưu trữ Subiquity](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

### Không dùng tùy chọn xóa đĩa cho mục tiêu giữ hệ hiện có

Bài thực hành dưới đây chủ động dùng một đĩa ảo mới được phép xóa. Nếu đang cài dual boot hoặc cần giữ dữ liệu thật, dừng trước tùy chọn dùng toàn đĩa và lập bố cục phù hợp. Tùy chọn mã hóa tự động không cho phép bỏ qua ý nghĩa của “Erase disk” hoặc “Use an entire disk”.

## 6. Quy trình cài LVM mã hóa bằng passphrase trên đĩa lab

### Chuẩn bị

Dùng một VM riêng với một đĩa ảo mới, không gắn đĩa thật của host. Ghi model/dung lượng và tên VM. Chuẩn bị nơi giữ passphrase bên ngoài guest; snapshot cũng có thể chứa trạng thái nhạy cảm nên quản lý quyền truy cập các tệp VM.

Nếu dùng đĩa có dữ liệu, phải có backup độc lập đã kiểm tra và quyền sử dụng toàn bộ đích trước khi áp dụng quy trình này.

### Bước 1: chọn đúng đĩa và cấu trúc

Khởi động ISO Ubuntu đã xác minh. Đi tới phần lưu trữ:

- Desktop: chọn cấu hình toàn đĩa chỉ trên đĩa lab đã được phép xóa, rồi chọn mã hóa bằng passphrase kết hợp LVM theo chức năng trình cài cung cấp.
- Server: ở guided storage, chọn đúng đĩa, bật LVM và lựa chọn mã hóa LUKS nếu có.

Tên nhãn có thể khác nhưng phần tổng hợp phải thể hiện đúng mục tiêu: **LVM có mã hóa**, không phải chỉ LVM.

### Bước 2: nhập passphrase và xử lý thông tin phục hồi

Nhập passphrase vào trường được yêu cầu, nhập lại để xác nhận và giữ bản lưu an toàn. Nếu trình cài có chức năng recovery key/passphrase riêng cho nhánh đang dùng, thực hiện theo hướng dẫn đó và lưu thông tin đúng lúc được hiển thị.

Không mặc định nhánh LUKS truyền thống luôn tự sinh một recovery key riêng. Nếu nó chỉ hỏi một passphrase, tại thời điểm này bạn mới có thông tin mở khóa đó. Phần bổ sung sau cài trong bài giải thích cách tạo một passphrase dự phòng cho LUKS tự quản khi cần.

Mật khẩu tài khoản được tạo ở màn hình người dùng là bước khác. Dùng hai trường có cùng giá trị không khiến hệ thống tự liên kết hai loại thông tin xác thực.

### Bước 3: đọc màn hình tổng hợp trước khi ghi

Xác minh:

| Điều kiện | Câu hỏi cần trả lời |
| --- | --- |
| Đúng đích | Dung lượng và thiết bị có khớp đĩa lab không? |
| Đúng phạm vi xóa | Chỉ vùng đã cho phép có bị xóa/format không? |
| Đúng cơ chế | Có LUKS/mã hóa và LVM theo nhánh đã chọn không? |
| Thành phần khởi động | Các phân vùng cần cho UEFI/boot có hợp lý không? |
| Bí mật phục hồi | Có thể lấy thông tin mở khóa khi guest chưa khởi động không? |

Chỉ chấp nhận ghi khi kế hoạch hiển thị khớp mục tiêu. Nếu trình cài không có lựa chọn mong muốn, xác minh bản ISO và giới hạn của chế độ cài thay vì chọn một mục có tên gần giống.

### Bước 4: hoàn tất và khởi động từ đĩa đã cài

Sau cài, tháo ISO theo yêu cầu và khởi động lại. Trong nhánh passphrase thông thường, nhập bí mật mở đĩa trước khi đăng nhập Ubuntu. Ghi nhận rằng bước mở khóa và bước đăng nhập đều hoạt động.

Không để bí mật xuất hiện trong ảnh chụp kết quả. Hồ sơ chỉ cần ghi kiểu mở khóa và kết quả xác minh, không cần nội dung passphrase.

## 7. Xác minh cấu trúc sau cài

Trong Ubuntu đã đăng nhập:

```bash
lsblk -o NAME,SIZE,TYPE,FSTYPE,MOUNTPOINTS
findmnt -no SOURCE,FSTYPE,TARGET /
sudo pvs
sudo vgs
sudo lvs -o lv_name,vg_name,lv_size,lv_path
```

Các lệnh LVM trên hiển thị PV, VG và LV, không tạo hoặc thay kích thước volume. [pvs(8)](https://man7.org/linux/man-pages/man8/pvs.8.html), [vgs(8)](https://man7.org/linux/man-pages/man8/vgs.8.html), [lvs(8)](https://man7.org/linux/man-pages/man8/lvs.8.html).

Trong nhánh thực hành, tìm dấu vết lớp `crypto_LUKS`, thiết bị mở khóa kiểu `crypt`, lớp LVM và hệ thống tệp gắn tại `/`. Tên thực tế phụ thuộc trình cài. Không coi `/dev/mapper/...` là bằng chứng duy nhất về mã hóa: LVM không mã hóa cũng có thể dùng device mapper.

Ghi kết quả bằng một sơ đồ theo máy của bạn:

```text
Phân vùng được mã hóa: ...
Mapping sau mở khóa: ...
PV: ...
VG: ...
LV gắn tại /: ...
Hệ thống tệp: ...
Vùng phục vụ khởi động ngoài lớp này: ...
```

Nếu không thấy LUKS nhưng thấy LVM, chưa được kết luận bài mã hóa đã đạt. Nếu đã chủ động dùng TPM/FDE hoặc ZFS, quay về sơ đồ và công cụ tương ứng với nhánh đó, không ép nó phải có bố cục của bài LVM truyền thống.

## 8. Passphrase khôi phục cho LUKS tự quản

### Phạm vi của phần này

Chỉ áp dụng cho VM lab đã cài theo nhánh **LUKS truyền thống tự quản bằng passphrase**. Không dùng để can thiệp keyslot của hệ TPM/FDE do Ubuntu quản lý hoặc hệ của tổ chức có chính sách khóa riêng.

Mục tiêu là đăng ký thêm một passphrase dự phòng rồi kiểm tra nó. Thao tác không phải giải mã lại toàn đĩa; cũng không phải sao lưu dữ liệu.

### Chọn đúng thiết bị LUKS

Từ cây `lsblk`, xác định chính xác thiết bị mang lớp `crypto_LUKS`. Đó không mặc nhiên là LV gắn tại `/` và không phải thiết bị mapper đã mở khóa bên trong.

Nhập đường dẫn đã đối chiếu; biến chỉ chứa đường dẫn, không chứa bí mật:

```bash
read -r -p 'Duong dan thiet bi LUKS da xac minh: ' luks_device
sudo cryptsetup isLuks "$luks_device"
```

Nếu lệnh cuối báo không phải LUKS hoặc thiết bị không đúng hồ sơ, dừng. Lệnh nhận diện không thay thế việc xác minh đúng đĩa: trên máy có nhiều vùng LUKS, tất cả đều có thể hợp lệ nhưng không phải cùng một đích.

Có thể đọc metadata khi cần:

```bash
sudo cryptsetup luksDump "$luks_device"
```

Không thêm tùy chọn xuất volume key. Metadata và số keyslot cần được xử lý trong hồ sơ phù hợp; không cần công bố các định danh riêng của máy trong bài nộp. [cryptsetup-luksDump(8)](https://man7.org/linux/man-pages/man8/cryptsetup-luksDump.8.html).

### Đăng ký passphrase dự phòng

Sau khi đã xác minh đúng đích và còn thông tin mở khóa hiện hành:

```bash
sudo cryptsetup luksAddKey "$luks_device"
```

Công cụ yêu cầu một thông tin mở khóa đang hợp lệ, sau đó hỏi passphrase mới và xác nhận. Nhập một bí mật dự phòng mới, đã có kế hoạch lưu an toàn. Lệnh này thêm đường mở khóa; không tự xóa passphrase đang dùng. [cryptsetup-luksAddKey(8)](https://man7.org/linux/man-pages/man8/cryptsetup-luksAddKey.8.html).

Nếu báo hết keyslot, từ chối passphrase hoặc lỗi thiết bị, dừng và ghi lỗi. Không xóa keyslot khác để cố làm bài hoàn tất. Bài này không yêu cầu thao tác `luksRemoveKey`, `luksKillSlot` hoặc format vùng mã hóa.

### Thử passphrase dự phòng mà không kích hoạt mapping mới

```bash
sudo cryptsetup open --type luks --test-passphrase "$luks_device"
printf 'Ma thoat: %s\n' "$?"
```

Khi công cụ hỏi, nhập passphrase dự phòng, không nhập passphrase thường dùng thay cho nó. `--test-passphrase` chỉ kiểm tra bí mật và không kích hoạt thiết bị; mapping name không bắt buộc trong chế độ này. Mã thoát 0 cho biết phép kiểm tra thành công. [cryptsetup-open(8)](https://man7.org/linux/man-pages/man8/cryptsetup-open.8.html).

Kết quả thành công chứng minh bí mật vừa nhập mở được lớp LUKS đó tại thời điểm thử. Nó chưa chứng minh dữ liệu ứng dụng có backup hoặc mọi thành phần khởi động đều khỏe. Giữ cả thông tin chính và dự phòng theo kế hoạch, rồi thử một lần khởi động lại bình thường của VM.

## 9. Nhánh TPM/FDE và recovery key của Ubuntu Desktop

Mã hóa có hỗ trợ TPM có thể tự mở khóa trong điều kiện nền tảng phù hợp hoặc yêu cầu thêm PIN/passphrase. Điều kiện liên quan tới firmware, TPM, Secure Boot và chuỗi tin cậy; có một thiết bị TPM trong danh sách phần cứng chưa đủ để khẳng định mọi chế độ đều dùng được. [Yêu cầu TPM/FDE của Ubuntu](https://ubuntu.com/desktop/docs/en/latest/reference/hardware-backed-disk-encryption-requirements/).

Trong quy trình Ubuntu Desktop được tài liệu hiện hành mô tả, cài hardware-backed encryption là một nhánh toàn đĩa và trình cài cung cấp recovery key sau khi cài. Lưu key vào nơi an toàn ngoài ổ vừa cài và kiểm tra truy cập được. [Cài mã hóa với TPM](https://ubuntu.com/desktop/docs/en/latest/how-to/encrypt-your-disk-with-tpm/).

Khóa này cần được phân biệt với mật khẩu tài khoản và PIN mở đĩa. Những thay đổi firmware, boot hoặc phần cứng có thể làm cơ chế tự mở khóa không còn đáp ứng điều kiện; vì vậy, không chờ đến khi máy hỏi mới tìm nơi lưu khóa.

Việc thay recovery key phải theo công cụ của nhánh TPM/FDE. Tài liệu Ubuntu mô tả thao tác thay khóa và nêu rằng khóa trước ngừng hoạt động khi thay. Cập nhật bản lưu phục hồi sau thao tác, không giữ một bản cũ rồi coi nó còn hiệu lực. [Quản lý hardware-backed encryption](https://ubuntu.com/desktop/docs/en/latest/how-to/configure-hardware-backed-disk-encryption/).

Nếu cần phục hồi từ môi trường khác, dùng đúng quy trình hỗ trợ cơ chế đó; tài liệu Ubuntu có hướng dẫn bằng công cụ dành riêng và yêu cầu recovery key cùng đĩa còn đọc được. Không mặc định quy trình LUKS tự quản ở phần trên tương đương mọi hệ TPM/FDE. [Phục hồi dữ liệu mã hóa có hỗ trợ phần cứng](https://ubuntu.com/desktop/docs/en/latest/how-to/recover-data-from-hardware-backed-disk-encryption/).

## 10. Header, dữ liệu và khóa là các phần phục hồi khác nhau

Một passphrase hợp lệ không sửa được đĩa hỏng. Bản backup dữ liệu không tự thay thế khóa cần để mở bản backup mã hóa. Cần thiết kế việc lưu dữ liệu và thông tin mở khóa cùng nhau nhưng không tạo một điểm phụ thuộc duy nhất.

Với LUKS tự quản, có quy trình sao lưu header/keyslot bằng cryptsetup. Bản header này là dữ liệu nhạy cảm: cùng với một passphrase có hiệu lực tại thời điểm backup, nó có thể cho phép mở dữ liệu ngay cả sau khi passphrase đó đã bị đổi hoặc gỡ khỏi header hiện tại. [cryptsetup-luksHeaderBackup(8)](https://man7.org/linux/man-pages/man8/cryptsetup-luksHeaderBackup.8.html).

Vì thế, không tạo và chia sẻ header backup như một log chẩn đoán thông thường. Khi có nhu cầu vận hành, lập quy trình lưu bảo vệ, cập nhật và phục hồi trên đúng bản sao thử; không thử ghi đè header của hệ đang dùng để chứng minh mình có backup.

Đối với VM, người giữ các tệp snapshot và trạng thái bộ nhớ có thể tiếp cận nhiều dữ liệu hơn chỉ một ảnh đĩa đã tắt. Mã hóa guest không thay thế quản lý quyền truy cập thư mục VM, bản clone và backup trên host.

## 11. Tự luyện và tự đối chiếu

### Đề bài

Xét bốn tình huống độc lập:

1. Sau cài, máy có VG và LV nhưng không thấy lớp LUKS trong bố cục; người học kết luận đã mã hóa vì có LVM.
2. Người dùng đổi mật khẩu tài khoản rồi bỏ bản ghi passphrase mở đĩa cũ.
3. Người học lưu recovery key duy nhất trong thư mục nhà trên chính đĩa mã hóa.
4. VM LUKS có passphrase dự phòng vừa được thêm nhưng người học chưa từng thử nó; nhóm định bỏ passphrase chính.

Giải thích vấn đề của từng ca. Sau đó lập hồ sơ cho VM thực hành gồm sơ đồ lưu trữ, loại bí mật đã tạo, nơi lưu được mô tả ở mức phù hợp và kết quả thử mở khóa.

### Gợi ý tự đối chiếu

1. LVM quản lý volume, không tự mã hóa. Cần xác minh đúng nhánh cài và lớp bảo vệ thực tế.
2. Hai mật khẩu thuộc hai cơ chế khác nhau; đổi mật khẩu đăng nhập không tự đổi passphrase LUKS.
3. Khi đĩa không mở được, bản key đó cũng không đọc được. Cần một bản lưu an toàn và truy cập được từ bên ngoài máy.
4. Chưa đủ chứng cứ để bỏ đường mở khóa đã biết. Phải lưu đúng và thử thông tin dự phòng; bài này không yêu cầu xóa bất kỳ keyslot đang hoạt động nào.

Hồ sơ đạt yêu cầu không chứa bí mật thật. Nó thể hiện được vùng nào được mã hóa, LVM nằm ở lớp nào, cách mở khóa chính/dự phòng thuộc cơ chế gì, và bạn đã thực hiện phép kiểm tra nào. Hoàn tất bước này trước khi đưa dữ liệu cần bảo vệ vào hệ Ubuntu vừa cài.