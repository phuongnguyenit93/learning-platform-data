# Mã hóa dữ liệu khi lưu trữ và khi truyền qua mạng

> **Phạm vi:** Bảo vệ dữ liệu trên máy trạm và máy chủ Linux, lấy Ubuntu làm môi trường thực hành. Bài học dùng các lệnh quan sát, một phòng thí nghiệm mã hóa tệp giả lập và cách kiểm tra kết nối. Không định dạng phân vùng, không chuyển đổi ổ đĩa đang sử dụng và không sửa cấu hình dịch vụ thật.

## 1. Mục tiêu và cách nhìn đúng về mã hóa

Sau bài học, bạn có thể:

- Chọn lớp bảo vệ phù hợp cho ổ đĩa, tệp sao lưu và kết nối mạng.
- Giải thích LUKS, khóa mở ổ, chứng chỉ TLS và khóa máy chủ SSH bảo vệ những gì.
- Nhận diện vùng dữ liệu chưa được bảo vệ thay vì chỉ kiểm tra một nhãn “đã mã hóa”.
- Thực hành mã hóa rồi khôi phục một tệp giả lập, kiểm tra HTTPS và xử lý cảnh báo mà không tắt xác thực.

Giả sử một máy Ubuntu lưu báo cáo và gửi chúng tới máy chủ sao lưu. Có ít nhất ba câu hỏi khác nhau:

1. Nếu tháo ổ đĩa khỏi máy, người khác có đọc được báo cáo không?
2. Nếu quan sát đường truyền, người khác có đọc hoặc sửa được nội dung đang gửi không?
3. Nếu tài khoản đang đăng nhập bị chiếm quyền, dữ liệu đã mở có còn được bảo vệ không?

Không có một nút bật mã hóa nào trả lời “an toàn” cho cả ba câu hỏi.

| Trạng thái dữ liệu | Ví dụ | Lớp bảo vệ liên quan | Giới hạn cần nhớ |
|---|---|---|---|
| Khi lưu trữ, *at rest* | SSD, tệp sao lưu, ổ USB | LUKS; mã hóa tệp hoặc bản sao lưu | Dữ liệu đang mở vẫn có thể được đọc qua quyền truy cập hợp lệ |
| Khi truyền, *in transit* | Trình duyệt gọi API; truyền tệp giữa hai máy | HTTPS/TLS; SSH/SFTP | Phải xác thực đúng đầu bên kia; từng chặng cần được xem xét |
| Khi sử dụng, *in use* | Ứng dụng xử lý bản rõ trong RAM | Quyền tối thiểu, cô lập tiến trình, bảo vệ đầu cuối | Mã hóa đĩa hoặc mạng không tự ngăn tiến trình đã có quyền đọc |

**Mã hóa không thay thế sao lưu, phân quyền hay cập nhật bảo mật.** Nó chỉ có ý nghĩa khi dữ liệu, khóa và điểm giải mã đều được quản lý đúng.

### 1.1. Những khái niệm dễ nhầm

- **Mã hóa:** cần khóa để biến bản mã trở lại bản rõ.
- **Mã hóa biểu diễn**, chẳng hạn Base64: đổi cách biểu diễn, không tạo bí mật.
- **Hàm băm:** tạo giá trị đối chiếu; không dùng để giải mã dữ liệu. Một giá trị băm đi cùng tệp từ nguồn không đáng tin không chứng minh được người phát hành.
- **Chữ ký số:** giúp kiểm tra nguồn ký và sự thay đổi, khi khóa công khai của người ký đã được xác thực. Chữ ký không tự che nội dung.
- **Nén:** giảm kích thước; không phải biện pháp giữ bí mật.

Không tự thiết kế thuật toán, không chọn công cụ chỉ vì tên tệp có đuôi `.enc`, và không coi “dùng AES” là toàn bộ thiết kế an toàn.

## 2. Chọn lớp mã hóa theo nơi dữ liệu đi qua

| Nhu cầu | Lựa chọn điển hình | Câu hỏi cần kiểm tra |
|---|---|---|
| Laptop có nguy cơ thất lạc | Mã hóa ổ dữ liệu bằng LUKS khi cài Ubuntu | `/home`, swap và các ổ phụ có cùng được bảo vệ không? |
| Bản sao lưu mang ra khỏi máy | Công cụ sao lưu có mã hóa hoặc mã hóa tệp trước khi lưu | Ai giữ khóa? Khôi phục trên một máy khác được không? |
| Truy cập website/API | HTTPS có kiểm tra chứng chỉ | Tên máy có khớp? Chứng chỉ còn hạn? CA có đáng tin? |
| Truyền tệp giữa các máy Linux | SFTP qua SSH | Khóa máy chủ đã được xác minh chưa? |
| Ứng dụng qua reverse proxy | TLS cho các chặng mạng cần bảo vệ | TLS kết thúc ở đâu? Chặng proxy tới backend dùng gì? |

Một thiết kế thường cần nhiều lớp: ổ đĩa mã hóa, tệp sao lưu mã hóa riêng và kết nối truyền tệp đã xác thực. Các lớp này giải quyết các tình huống mất dữ liệu khác nhau.

## 3. Mã hóa lưu trữ với LUKS trên Ubuntu

### 3.1. LUKS, dm-crypt và hệ thống tệp

Ubuntu hỗ trợ mã hóa lưu trữ với **LUKS** (*Linux Unified Key Setup*) và **dm-crypt**. LUKS quản lý định dạng và thông tin mở khóa; dm-crypt cung cấp lớp mã hóa thiết bị khối. Hệ thống tệp làm việc phía trên lớp đó. Xem [tài liệu FDE của Ubuntu](https://documentation.ubuntu.com/security/security-features/storage/encryption-full-disk/).

Một bố cục có thể có:

```text
Ứng dụng
   │ bản rõ theo quyền truy cập
Hệ thống tệp ext4
   │
Logical volume / LVM (nếu dùng)
   │
Thiết bị đã mở qua dm-crypt
   │
Phân vùng LUKS trên ổ đĩa
```

Đây là ví dụ, không phải thứ tự bắt buộc của mọi hệ thống. LVM đơn thuần không tạo ra mã hóa. Khi vùng LUKS chưa mở, hệ thống chưa có thiết bị bản rõ tương ứng để gắn hệ thống tệp.

Trong LUKS, dữ liệu được bảo vệ bằng **khóa volume**. Các *keyslot* cung cấp những đường mở khóa khác nhau, chẳng hạn bằng passphrase. Thay passphrase thường thay cách bảo vệ khóa volume, không đồng nghĩa mã hóa lại toàn bộ dữ liệu bằng một khóa volume mới. Vì vậy, cần phân biệt thay thông tin mở khóa với xử lý sự cố lộ khóa dữ liệu. Tham khảo [FAQ của dự án cryptsetup](https://gitlab.com/cryptsetup/cryptsetup/-/blob/main/FAQ.md).

### 3.2. Giới hạn của mã hóa toàn đĩa

Tên gọi *full disk encryption* không đủ để kết luận từng phân vùng đều được mã hóa. Tùy bố cục khởi động, ESP hoặc `/boot` có thể nằm ngoài vùng bảo vệ. Ổ gắn thêm và đích sao lưu cũng cần kiểm tra riêng.

Mã hóa lưu trữ chủ yếu giúp khi người khác tiếp cận thiết bị nhưng không có cách mở khóa. Sau khi mở ổ, ứng dụng có quyền đọc vẫn nhận được bản rõ. Khóa màn hình không đóng vùng LUKS; máy đang ngủ cũng không nên được coi tương đương máy đã tắt và khóa đã không còn trong phiên làm việc.

Không mặc định mọi cấu hình dm-crypt đều xác thực toàn vẹn dữ liệu. Các chế độ mã hóa khối thông dụng không tự cung cấp bảo đảm phát hiện mọi sửa đổi. Secure Boot bảo vệ chuỗi khởi động theo cơ chế riêng, không thay thế mã hóa dữ liệu. Đây là các ranh giới cần xét trong [kiến trúc kernel, phần cứng và lưu trữ của Ubuntu](https://ubuntu.com/os/docs/latest/reference/security-architecture/kernel-hardware-boundary/).

### 3.3. Lựa chọn khi cài mới

Cách học an toàn là dùng máy ảo mới với một ổ ảo trống. Không dùng chức năng cài đặt xóa đĩa trên máy đang có dữ liệu.

Quy trình chuẩn bị cho một lần cài mới:

1. Kiểm tra bản sao lưu độc lập và khả năng khôi phục trước khi thao tác.
2. Xác nhận đúng ổ đích bằng dung lượng và định danh, không chỉ bằng vị trí hiển thị.
3. Chọn tùy chọn mã hóa trong trình cài đặt phù hợp với phiên bản Ubuntu.
4. Lưu passphrase hoặc thông tin khôi phục ở nơi tách biệt với máy.
5. Sau cài đặt, kiểm tra bố cục thực tế và thử khởi động lại trong môi trường có console.

Trên Ubuntu Server dùng Subiquity, bố cục có hướng dẫn có thể kết hợp LVM với LUKS; chế độ dùng passphrase yêu cầu mở khóa khi khởi động. Tùy chọn dùng toàn bộ ổ sẽ thay thế dữ liệu trên ổ đó. Đối chiếu [hướng dẫn cấu hình lưu trữ của trình cài đặt](https://canonical-subiquity.readthedocs-hosted.com/en/latest/howto/configure-storage.html).

Tên tùy chọn trên Desktop, khả năng dùng TPM và yêu cầu phần cứng thay đổi theo bản phát hành. Không áp dụng một ảnh chụp màn hình cho mọi bản LTS. Với máy chủ từ xa, phải có phương án mở khóa và cứu hộ khi khởi động trước khi triển khai. Không bật mã hóa chỉ để rồi không thể truy cập máy sau lần bảo trì tiếp theo.

### 3.4. Quan sát một hệ thống đang chạy, chỉ đọc

Các lệnh sau không định dạng hay thay đổi phân vùng:

```bash
findmnt --target / --output SOURCE,FSTYPE,TARGET
lsblk --output NAME,TYPE,FSTYPE,SIZE,MOUNTPOINTS
swapon --show
```

Đọc kết quả theo đường đi của dữ liệu:

- `findmnt` xác định hệ thống tệp phục vụ đường dẫn `/`.
- Trong cây `lsblk`, tìm quan hệ từ hệ thống tệp tới thiết bị cha. `crypto_LUKS` cho biết định dạng LUKS; một dòng `TYPE=crypt` thể hiện thiết bị ánh xạ mã hóa đang mở.
- Các logical volume có thể nằm dưới thiết bị `crypt`. Chỉ thấy `ext4` tại `/` chưa có nghĩa ổ không được mã hóa.
- Đối chiếu vị trí của `/home`, các điểm gắn dữ liệu và swap. `swapon --show` chỉ liệt kê swap đang hoạt động, không tự kết luận mức bảo vệ.

Nếu `lsblk` không hỗ trợ cột `MOUNTPOINTS`, đọc `man lsblk` của phiên bản đang dùng và chọn cột được hỗ trợ. Với container hoặc máy ảo, kết quả bên trong không thể chứng minh lớp mã hóa ở máy chủ bên ngoài. Cách hiểu cột và quan hệ thiết bị được mô tả trong [lsblk](https://man7.org/linux/man-pages/man8/lsblk.8.html) và [findmnt](https://man7.org/linux/man-pages/man8/findmnt.8.html).

Nếu đã thấy một mapping tên `cryptroot`, có thể xem trạng thái của chính nó:

```bash
# Chỉ dùng cryptroot nếu đó là tên mapping thật trên máy.
sudo cryptsetup status cryptroot
```

Thay tên ví dụ bằng tên đã quan sát; không đoán đường dẫn ổ đĩa. Lệnh `status` đọc trạng thái **mapping**, không phải lệnh kiểm tra toàn bộ máy có mã hóa hay chưa. Xem [cryptsetup-status](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-status.8.html). Nếu thiếu công cụ, ghi nhận hạn chế quan sát; đừng cài hay thay đổi hệ thống sản xuất chỉ để hoàn thành bài tập.

**Bài này không đưa lệnh `luksFormat`, tạo hệ thống tệp hay sửa `/etc/crypttab`.** Những thao tác đó cần quy trình thay đổi, sao lưu và cứu hộ riêng. Không chạy lệnh “khởi tạo lại header” để chữa lỗi mở ổ.

## 4. Quản lý khóa và khả năng khôi phục

Chất lượng vận hành quan trọng không kém thuật toán:

- Dùng passphrase riêng, dài và khó đoán; ưu tiên giá trị tạo ngẫu nhiên hoặc nhiều từ ngẫu nhiên. Không tái dùng mật khẩu đăng nhập.
- Không đặt passphrase trong dòng lệnh, lịch sử shell, Git, ảnh chụp màn hình hoặc cùng thư mục với bản mã.
- Phân biệt người cần đọc dữ liệu với người quản trị khóa. Giảm số người và tiến trình giữ quyền giải mã.
- Có người chịu trách nhiệm cập nhật hồ sơ khi thay người vận hành hoặc thay phương thức mở khóa.
- Thử khôi phục theo chu kỳ bằng dữ liệu kiểm thử, không chỉ kiểm tra sự tồn tại của tệp sao lưu.

| Thành phần | Dùng để làm gì? | Không thay thế được gì? |
|---|---|---|
| Bản sao lưu dữ liệu | Khôi phục tệp hoặc hệ thống khi dữ liệu mất/hỏng | Không tự bảo đảm còn khóa để giải mã |
| Thông tin mở khóa/khôi phục | Cho người được phép mở vùng mã hóa | Không thay thế nội dung bị mất |
| Bản sao header LUKS | Hỗ trợ khôi phục metadata và keyslot trong tình huống phù hợp | Không phải bản sao toàn bộ dữ liệu |
| Hồ sơ vận hành | Ghi vùng bảo vệ, người giữ khóa, cách cứu hộ và lần thử gần nhất | Không nên chứa khóa bí mật dưới dạng bản rõ |

Header LUKS là tài sản nhạy cảm. Bản sao header cùng passphrase hợp lệ tại lúc sao lưu có thể mở dữ liệu của volume đó dù passphrase sau này đã bị thay hoặc gỡ, nếu khóa volume tương ứng vẫn còn được dùng. Quản lý cả các bản header cũ khi đánh giá thu hồi quyền. Tài liệu [cryptsetup-luksHeaderBackup](https://manpages.ubuntu.com/manpages/noble/man8/cryptsetup-luksHeaderBackup.8.html) nêu rõ rủi ro này.

Không phục hồi header lên ổ đang vận hành chỉ để “thử backup”. Thử trên bản sao trong môi trường cách ly với người có trách nhiệm phê duyệt. Nếu mất mọi đường mở khóa hợp lệ, không nên hứa rằng quản trị viên hoặc nhà cung cấp sẽ giải mã được dữ liệu.

## 5. Thực hành: mã hóa một tệp giả lập bằng GnuPG

### 5.1. Điều kiện và ranh giới

Thực hành bằng tài khoản thường trong terminal Ubuntu có `gpg` và giao diện nhập passphrase *pinentry*. Không cần `sudo`. Dữ liệu chỉ là chuỗi giả lập, không dùng hồ sơ thật.

Đoạn lệnh chạy trong shell con, tạo thư mục riêng bằng `mktemp`, đặt quyền mặc định chặt bằng `umask 077` và dùng vùng cấu hình GnuPG riêng. Nó không ghi đè tệp người dùng đang có.

```bash
(
  set -eu
  umask 077
  LAB_DIR=$(mktemp -d "${TMPDIR:-/tmp}/linux-crypto-lab.XXXXXXXX")
  GNUPGHOME="$LAB_DIR/gnupg"
  export GNUPGHOME
  mkdir -m 700 "$GNUPGHOME"
  GPG_TTY=$(tty)
  export GPG_TTY

  printf "%s\n" "Du lieu gia lap: bao cao thuc hanh Linux." > "$LAB_DIR/note.txt"

  gpg --symmetric --cipher-algo AES256 \
      --output "$LAB_DIR/note.txt.gpg" "$LAB_DIR/note.txt"

  gpg --output "$LAB_DIR/restored.txt" \
      --decrypt "$LAB_DIR/note.txt.gpg"

  cmp -- "$LAB_DIR/note.txt" "$LAB_DIR/restored.txt"
  printf "Khop du lieu. Thu muc lab: %s\n" "$LAB_DIR"
)
```

Nhập passphrase thử nghiệm ở hộp thoại, không bổ sung nó vào lệnh. `--symmetric` dùng passphrase cho mã hóa đối xứng; `--output` chỉ định tệp đầu ra; `--decrypt` giải mã. GnuPG có thể lưu passphrase trong bộ nhớ đệm, nên việc lần giải mã không hỏi lại không chứng minh rằng tệp không được mã hóa. Xem [các lệnh GPG chính thức](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html).

### 5.2. Tự kiểm tra kết quả

Khi toàn bộ đoạn lệnh thành công:

- `note.txt` là bản rõ ban đầu.
- `note.txt.gpg` là tệp mã hóa.
- `restored.txt` là bản rõ vừa khôi phục.
- `cmp` trả về thành công khi hai bản rõ giống từng byte; dòng cuối cho biết thư mục cần quan sát.

Nếu có lỗi, `set -e` ngăn các bước tiếp theo trong shell con. Nếu terminal báo lỗi pinentry hoặc không có TTY, dừng lại và kiểm tra môi trường nhập liệu bằng tài liệu của bản GnuPG đang cài. Không khắc phục bằng cách chép passphrase vào script.

**Hai bản rõ vẫn còn trên đĩa.** Mã hóa một tệp không tự mã hóa những bản sao cũ, tệp tạm, swap hoặc bản sao lưu của nó. Sau khi học xong, có thể xóa đúng thư mục lab đã in ra; không dùng lệnh xóa hàng loạt theo ký tự đại diện. Xóa tệp thông thường cũng không phải cam kết xóa an toàn trên SSD, snapshot hay hệ thống sao lưu.

Đây là mô hình học cho một tệp, không phải thiết kế sao lưu tự động. Trong sản xuất, dùng công cụ có quản lý khóa, phát hiện lỗi, lưu phiên bản và kiểm thử phục hồi phù hợp.

## 6. Mã hóa khi truyền: TLS phải đi cùng xác thực

TLS bảo vệ nội dung trao đổi trên kết nối trước việc nghe lén và sửa đổi trong phạm vi thiết kế giao thức. Một kết nối thường xác thực máy chủ bằng chứng chỉ; xác thực khách bằng chứng chỉ là lựa chọn riêng, không tự có trong mọi website. Xem [đặc tả TLS 1.3](https://datatracker.ietf.org/doc/html/rfc8446).

Các thư viện chính trên Ubuntu đã loại các phiên bản TLS cũ khỏi cấu hình mặc định theo chính sách của từng bản phát hành. Khi triển khai, ưu tiên TLS 1.3 và chỉ giữ TLS 1.2 với cấu hình được hỗ trợ khi cần tương thích; không hạ chính sách toàn hệ thống để chữa một ứng dụng cũ. Đối chiếu [chính sách TLS của Ubuntu](https://documentation.ubuntu.com/security/security-features/cryptography/legacy-tls/).

### 6.1. Bốn điều cần kiểm tra

1. **Đúng tên:** tên truy cập phải phù hợp với danh tính trong chứng chỉ.
2. **Đúng chuỗi tin cậy:** chứng chỉ được xác minh tới CA mà máy khách tin cậy.
3. **Đúng thời gian:** chứng chỉ phải có hiệu lực; đồng hồ máy khách cần đúng.
4. **Đúng điểm kết thúc:** xác định thiết bị nào giữ khóa riêng và giải mã lưu lượng.

Chứng chỉ công khai không phải khóa riêng. Khóa riêng máy chủ cần giới hạn quyền truy cập, tránh Git và tránh xuất hiện trong log. Chứng chỉ nội bộ chỉ có ích khi CA gốc được phân phối qua một kênh đã xác minh; không tải rồi tin một CA chỉ vì kết nối đang báo lỗi.

```text
Máy khách == TLS, kiểm tra proxy ==> Reverse proxy
                                      │
                                      │ kết nối riêng tới backend
                                      ▼
                                  Ứng dụng
```

Trong sơ đồ này, ổ khóa HTTPS ở máy khách chỉ chứng minh kết nối tới điểm kết thúc TLS mà nó đã xác thực. Muốn bảo vệ chặng proxy tới ứng dụng qua mạng, phải cấu hình và kiểm tra chặng đó riêng. TLS không tự mã hóa tệp log, cơ sở dữ liệu hoặc backup mà ứng dụng ghi ra.

### 6.2. Kiểm tra HTTPS bằng curl

Lệnh dưới gửi yêu cầu lấy header tới một website công khai, không tải lên dữ liệu hay gửi thông tin đăng nhập:

```bash
curl --proto "=https" --head \
     --connect-timeout 10 --max-time 20 https://ubuntu.com
```

`curl` kiểm tra chứng chỉ và tên máy chủ theo cấu hình tin cậy đang dùng. Không thêm `-k` hoặc `--insecure`: chúng bỏ kiểm tra danh tính. Với CA nội bộ đã xác minh, có thể dùng `--cacert /duong-dan/ca-noi-bo.pem` cho kết nối cần nó, thay vì tắt kiểm tra. Xem [hướng dẫn kiểm tra chứng chỉ của curl](https://curl.se/docs/sslcerts.html).

Cách đọc kết quả:

- Nhận `200`, `301` hoặc một mã HTTP khác nghĩa là đã có phản hồi ở tầng HTTP sau kết nối TLS thành công trong cấu hình hiện tại. Mã HTTP không phải điểm đánh giá độ mạnh mã hóa.
- Lệnh này không đi theo chuyển hướng. Không suy ra đích chuyển hướng cũng đã được kiểm tra.
- Lỗi xác minh chứng chỉ cần được xử lý, không bỏ qua để “chạy cho được”.
- Kiểm tra này không phải một cuộc kiểm toán máy chủ, cũng không bảo đảm mọi endpoint của dịch vụ đều cấu hình giống nhau.

### 6.3. Quan sát handshake bằng OpenSSL

Nếu cần xem thêm giao thức và kết quả xác minh trên Ubuntu:

```bash
timeout 20s openssl s_client \
  -connect ubuntu.com:443 \
  -servername ubuntu.com \
  -verify_hostname ubuntu.com \
  -verify_return_error \
  -CApath /etc/ssl/certs \
  -brief </dev/null
```

- `-servername` gửi tên SNI để máy chủ chọn đúng dịch vụ/chứng chỉ.
- `-verify_hostname` yêu cầu kiểm tra tên; SNI không thay thế việc này.
- `-verify_return_error` dừng khi xác minh lỗi. Công cụ `s_client` phục vụ chẩn đoán và có thể tiếp tục sau lỗi xác minh nếu không bật lựa chọn này.
- `-CApath` chỉ thư mục CA của hệ thống Ubuntu; `-brief` rút gọn phần trình bày.

Tìm kết quả xác minh thành công và phiên bản giao thức thực tế. Lỗi đóng kết nối sau khi kết thúc đầu vào hoặc hết thời gian cần phân biệt với lỗi xác minh. Chỉ thấy một chứng chỉ được in ra chưa đủ để kết luận đã tin cậy máy chủ. Các lựa chọn này được định nghĩa trong [tài liệu openssl-s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/).

`s_client` kết nối trực tiếp trong ví dụ này; nó không tự kế thừa cách dùng proxy HTTP của `curl`. Môi trường doanh nghiệp có proxy kiểm tra TLS cũng có thể thay đổi điểm tin cậy. Khi hai công cụ cho kết quả khác nhau, ghi nhận đường kết nối, CA và lỗi cụ thể trước khi kết luận.

## 7. SSH và SFTP: xác minh khóa máy chủ trước khi truyền tệp

SFTP truyền tệp qua kết nối SSH được mã hóa, khác với FTP thuần và cũng khác FTPS. Mã hóa đường truyền không quyết định quyền đọc tệp ở hai đầu. Xem [tài liệu SFTP của OpenSSH](https://man.openbsd.org/sftp).

Phân biệt hai nhóm khóa:

| Nhóm khóa | Chứng minh điều gì? | Điều cần bảo vệ/xác minh |
|---|---|---|
| Host key của máy chủ | Máy khách đang nói chuyện với đúng máy chủ | Xác minh fingerprint qua kênh độc lập, đáng tin |
| Khóa đăng nhập của người dùng | Người dùng có quyền xác thực vào tài khoản | Giữ kín private key, bảo vệ bằng passphrase khi phù hợp và thu hồi quyền khi cần |

Trước kết nối đầu tiên, quản trị viên có thể lấy fingerprint từ console tin cậy của máy chủ:

```bash
# Chạy trên máy chủ thuộc quyền quản lý; chỉ đọc khóa công khai.
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Chỉ dùng đường dẫn trên nếu máy chủ có loại host key này. Người học nhận fingerprint qua kênh quản trị đã xác minh rồi đối chiếu **đúng loại khóa và toàn bộ fingerprint** ở máy khách. Tùy chọn `-l -f` chỉ hiển thị fingerprint của tệp khóa công khai, theo [ssh-keygen](https://man.openbsd.org/ssh-keygen).

Trong lab đã được cấp tài khoản và máy chủ, thay tên minh họa bằng tên thật:

```bash
sftp -o StrictHostKeyChecking=ask labuser@server.example
```

Chỉ chấp nhận host key mới nếu fingerprint khớp nguồn tin cậy. Nếu không có nguồn đối chiếu, dừng lại. Không coi việc bấm `yes` là một bước xác minh.

Sau khi host key đã được xác minh và lưu, dùng chế độ nghiêm ngặt cho các lần kết nối tiếp theo:

```bash
sftp -o StrictHostKeyChecking=yes labuser@server.example
```

Trong phiên thực hành chỉ cần `pwd`, `ls`, rồi `bye` để quan sát mà không sửa tệp từ xa. Không có máy chủ lab thì bỏ qua phần kết nối, không thử tên miền ví dụ.

`StrictHostKeyChecking=yes` từ chối host key chưa biết hoặc bị thay đổi thay vì tự chấp nhận. Nếu có cảnh báo thay host key, kiểm tra kế hoạch cài lại máy hoặc xoay khóa qua kênh quản trị. Không xóa mục `known_hosts` hay tắt kiểm tra chỉ để hết cảnh báo. Hành vi từng chế độ được mô tả trong [ssh_config](https://man.openbsd.org/ssh_config).

Với tác vụ tự động, cần cấp sẵn host key hoặc cơ chế tin cậy do quản trị viên quản lý, cùng quyền tài khoản tối thiểu. Không đưa passphrase vào script và không bật chuyển tiếp agent nếu tác vụ không cần.

## 8. Chẩn đoán theo lớp, không làm yếu bảo vệ

| Hiện tượng | Kiểm tra ban đầu | Không nên làm |
|---|---|---|
| Không mở được vùng mã hóa sau khởi động | Bàn phím, đúng passphrase, đúng volume, phương án khôi phục đã có | Định dạng lại hoặc tự phục hồi header lên ổ gốc |
| HTTPS báo chứng chỉ hết hạn/chưa có hiệu lực | Thời gian hệ thống và thời hạn chứng chỉ | Lùi đồng hồ hoặc bỏ xác minh |
| HTTPS báo CA không được tin cậy | CA đang dùng, chuỗi intermediate phía máy chủ, chính sách proxy | Tin ngay chứng chỉ/CA vừa lấy từ nguồn lỗi |
| HTTPS báo tên không khớp | Tên trong URL, chứng chỉ cho dịch vụ và SNI | Truy cập bằng IP rồi tắt kiểm tra tên |
| Không phân giải được tên hoặc TCP timeout | DNS, tuyến mạng, proxy, firewall theo phạm vi được phép | Kết luận đó là lỗi thuật toán mã hóa |
| SSH cảnh báo host key thay đổi | Fingerprint chuẩn và lịch sử thay đổi hợp lệ | Tự động xóa dấu vết tin cậy trước khi xác minh |
| Đã mã hóa ổ nhưng backup đọc được trực tiếp | Đường xuất bản rõ và cấu hình đích sao lưu | Coi mã hóa ổ nguồn là mã hóa mọi bản sao |

Thu thập đúng lượng thông tin cần thiết. Không đăng khóa riêng, recovery key, passphrase hoặc log có token lên nơi hỗ trợ công khai. Nếu cần chia sẻ kết quả chẩn đoán, che dữ liệu nhạy cảm và ghi rõ đó là quan sát ở máy khách, máy chủ hay lớp hạ tầng.

## 9. Bài tập tình huống và tự đối chiếu

### 9.1. Đề bài

Một nhóm dùng laptop Ubuntu để xử lý báo cáo. Laptop có vùng root LUKS, `/home` nằm trong vùng đó. Mỗi tối, ứng dụng xuất báo cáo bản rõ ra một ổ USB chưa mã hóa. Báo cáo được gửi bằng HTTPS tới reverse proxy; proxy gọi backend qua HTTP trên mạng giữa hai máy chủ. Một script SFTP khác sử dụng tùy chọn tắt kiểm tra host key. Chưa có lần thử phục hồi nào được ghi nhận.

Trả lời:

1. Chỉ ra ba khoảng trống về bí mật dữ liệu hoặc xác thực đầu bên kia.
2. Vì sao LUKS trên laptop không tự bảo vệ tất cả các bản báo cáo?
3. Chọn một cải thiện cho lưu trữ, một cho đường truyền và một cho khả năng khôi phục.
4. Nêu bằng chứng tối thiểu để xác nhận các cải thiện, không chỉ liệt kê tên công cụ.

### 9.2. Gợi ý tự đối chiếu

- **Khoảng trống:** bản rõ trên USB; chặng HTTP qua mạng từ proxy tới backend; kết nối SFTP không xác minh host key. Chưa thử khôi phục còn tạo rủi ro không lấy lại được dữ liệu khi cần.
- **Giới hạn LUKS:** báo cáo được ứng dụng đọc ra ở dạng rõ rồi ghi sang thiết bị khác. Phạm vi mã hóa của ổ nguồn không đi theo nội dung tệp.
- **Cải thiện:** mã hóa đích sao lưu hoặc bản sao bằng khóa quản lý riêng; bảo vệ và xác thực chặng proxy tới backend; cấp host key tin cậy cho script; thử khôi phục bằng một tài khoản và môi trường phù hợp.
- **Bằng chứng:** sơ đồ đường đi dữ liệu; kết quả quan sát vùng lưu trữ; kết quả xác minh TLS của đúng chặng; cơ chế từ chối host key sai; bản ghi khôi phục một tệp giả lập khớp bản gốc và người chịu trách nhiệm giữ khóa.

Không cộng các lớp bảo vệ thành một nhãn “an toàn tuyệt đối”. Kết luận phải gắn với tình huống cụ thể, chẳng hạn “bản sao trên USB được giữ bí mật khi USB thất lạc và khóa không bị lộ”.

## 10. Checklist vận hành

- [ ] Biết dữ liệu nằm ở đâu, bản sao nào tồn tại và nơi nào xuất hiện bản rõ.
- [ ] Xác minh vùng LUKS thực tế, bao gồm dữ liệu phụ và swap theo thiết kế.
- [ ] Không nhầm passphrase mở ổ, mật khẩu đăng nhập và khóa dữ liệu.
- [ ] Có thông tin khôi phục và backup độc lập, được bảo vệ và đã thử.
- [ ] Kiểm tra TLS theo tên máy, CA và hiệu lực; không có ngoại lệ bỏ xác minh.
- [ ] Biết điểm kết thúc TLS và cơ chế bảo vệ từng chặng mạng tiếp theo.
- [ ] SSH/SFTP xác minh host key; private key và tài khoản có quyền tối thiểu.
- [ ] Có người phụ trách vòng đời khóa, chứng chỉ và lần kiểm tra kế tiếp.

**Kết luận:** Bảo vệ đúng dữ liệu nghĩa là chọn đúng lớp mã hóa, xác thực đúng đầu bên kia và giữ được khả năng phục hồi. Trên Ubuntu, hãy kiểm chứng từng đường đi của dữ liệu thay vì chỉ xác nhận rằng một công cụ mã hóa đã được bật.
