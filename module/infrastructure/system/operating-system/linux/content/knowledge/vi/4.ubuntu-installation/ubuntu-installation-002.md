# Kiểm tra checksum và nguồn gốc ảnh ISO trước khi cài đặt

Một tệp có tên giống Ubuntu ISO chưa chắc là ảnh muốn cài. Tệp có thể bị tải thiếu, khác bản phát hành, bị thay đổi hoặc đi kèm một checksum không đáng tin. Trước khi gắn ISO vào VM hay ghi USB, cần kiểm tra hai việc: **nội dung có khớp ảnh được công bố và thông tin công bố đó có được xác thực đúng nguồn hay chưa**.

Bài học thuộc chương Cài đặt Ubuntu. Người học sẽ kiểm tra SHA-256 của ISO, xác minh chữ ký của danh sách checksum bằng khóa Ubuntu đã đối chiếu fingerprint, và ghi kết quả đủ để dùng lại trong môi trường máy trạm hoặc máy chủ. Thực hành chỉ đọc ISO và tạo dữ liệu xác minh trong một thư mục riêng; không ghi USB hoặc sửa phân vùng trong bài này.

## 1. Toàn vẹn và xác thực nguồn là hai câu hỏi khác nhau

### 1.1. Checksum trả lời câu hỏi nào?

SHA-256 tính một giá trị 256 bit từ toàn bộ nội dung tệp, thường biểu diễn bằng **64 ký tự hexadecimal**. Nếu chỉ một phần nội dung đổi, giá trị tính được thông thường cũng đổi.

So sánh với một giá trị tham chiếu đáng tin giúp kiểm tra tệp tải về có đúng nội dung được tham chiếu hay không. Tuy nhiên, một checksum do chính người đã đưa tệp không đáng tin cung cấp có thể chỉ xác nhận rằng hai tệp do họ đưa ra phù hợp với nhau.

Tính hash không sửa ISO và không giải mã hoặc chạy nội dung của nó. Hash cũng không cho biết ảnh phù hợp phần cứng, còn được hỗ trợ hay không chứa lỗi phần mềm.

### 1.2. Chữ ký số bổ sung điều gì?

Ubuntu công bố một danh sách checksum cùng chữ ký detached của danh sách đó. GnuPG kiểm tra xem chữ ký có phù hợp dữ liệu và public key được dùng hay không.

Điểm quan trọng là **phải xác minh public key thuộc đúng nhà phát hành**. Một chữ ký hợp lệ dưới một khóa không xác định chưa chứng minh đó là ảnh Ubuntu chính thức. Tên và địa chỉ email trong UID của khóa không đủ, vì người khác cũng có thể tạo UID giống tên đó.

### Chuỗi kiểm tra

```mermaid
flowchart LR
    T[Nguồn tin cậy để đối chiếu fingerprint] --> K[Public key Ubuntu đã xác minh]
    K --> S[Kiểm tra chữ ký SHA256SUMS.gpg]
    M[Tệp SHA256SUMS nguyên vẹn] --> S
    S --> A[Danh sách checksum đã xác thực]
    I[ISO tải về] --> H[Tính SHA-256]
    H --> C[So đúng dòng của ISO]
    A --> C
    C --> R[Kết luận nội dung ISO khớp công bố đã xác thực]
```

Thứ tự ý nghĩa là xác thực khóa, xác minh danh sách rồi đối chiếu ISO. Có thể tính hash sớm để tiết kiệm thời gian, nhưng chưa được kết luận đầy đủ cho đến khi chuỗi trên hoàn tất.

## 2. Nhận diện đúng artifact trước khi tải

Ghi rõ những thông tin sau:

| Thông tin | Ví dụ cách mô tả |
| --- | --- |
| Dòng hệ điều hành | Ubuntu Desktop hoặc Ubuntu Server |
| Phiên bản | Bản phát hành cùng point release nếu có |
| Kiến trúc | `amd64`, `arm64` hoặc kiến trúc được hỗ trợ khác |
| Loại artifact | ISO cài đặt, khác với cloud image hoặc root filesystem |
| Nguồn tải | URL trang chính thức và URL tệp đã chọn |
| Mục đích | Cài VM, thử live hoặc chuẩn bị USB theo bài tiếp theo |

Không đổi tên một ISO Server thành tên Desktop để làm cho nó khớp bảng hướng dẫn. Tên tệp hỗ trợ nhận diện, nhưng nội dung và checksum mới cho biết chính xác artifact đang kiểm tra.

Một checksum khớp của ảnh amd64 không làm ảnh đó phù hợp host ARM64. Một chữ ký đúng của ảnh đã cũ không làm nó trở thành bản còn được bảo trì. Sau khi xác minh tệp, vẫn cần đánh giá kiến trúc, vòng đời và yêu cầu cài đặt.

## 3. Bộ tệp cần có

Trong thư mục phát hành tương ứng, thường cần ba tệp:

| Tệp | Vai trò |
| --- | --- |
| `ubuntu-...iso` | Nội dung ảnh muốn cài |
| `SHA256SUMS` | Danh sách tên artifact và SHA-256 được công bố |
| `SHA256SUMS.gpg` | Chữ ký detached của chính tệp `SHA256SUMS` |

Giữ `SHA256SUMS` và `.gpg` thuộc **cùng một lần công bố**. Nếu lấy một tệp từ thư mục của point release khác, chữ ký hoặc dòng ISO có thể không phù hợp.

Ubuntu có thể cập nhật artifact hoặc danh sách ở những URL nhất định theo quá trình phát hành. Vì vậy, tên thư mục cấp cao không đủ chứng minh hai lần tải cách xa nhau vẫn cho cùng bộ dữ liệu. Khi cần kiểm tra một ISO cũ, tìm manifest đã ký của đúng artifact đó thay vì sửa manifest mới.

[Tài liệu xác minh tải Ubuntu](https://ubuntu.com/tutorials/how-to-verify-ubuntu) giải thích bộ checksum và chữ ký. Với cloud image hoặc sản phẩm khác, phải xem khóa và manifest dành cho loại ảnh tương ứng; không mặc định khóa ISO trong bài áp dụng cho mọi artifact mang tên Ubuntu.

### Tránh lỗi do cách lưu tệp

- Bật hiển thị phần mở rộng ở trình quản lý tệp nếu cần, tránh nhầm `SHA256SUMS` với `SHA256SUMS.txt`.
- Tải dữ liệu gốc, không copy nội dung trang HTML vào một tệp giả checksum.
- Không mở rồi lưu lại manifest bằng trình soạn thảo có thể đổi encoding hoặc xuống dòng trước khi kiểm tra chữ ký.
- Không lấy tệp đang tải dở, ví dụ có hậu tố tạm của trình duyệt, làm ISO hoàn chỉnh.
- Giữ ISO, manifest và chữ ký cùng thư mục để giảm lỗi đường dẫn.

## 4. Tải từ nguồn phát hành và ghi lại nguồn

Bắt đầu từ [trang tải Ubuntu Desktop](https://ubuntu.com/download/desktop) hoặc [trang Ubuntu Server](https://ubuntu.com/download/server), rồi đi tới đúng thư mục ảnh phát hành. Có thể sử dụng mirror được dự án giới thiệu; việc chuyển mirror không thay thế bước xác minh chữ ký.

Ví dụ thư mục phát hành Ubuntu 24.04 nằm dưới [releases.ubuntu.com/24.04](https://releases.ubuntu.com/24.04/). Tên point release và tên tệp trong thư mục có thể thay đổi, nên không dùng một tên ISO minh họa cố định như tên mới nhất.

### Ví dụ lấy manifest bằng curl trên Linux

Trong thư mục lab riêng, với phiên bản 24.04 làm ví dụ:

```bash
ubuntuReleaseUrl='https://releases.ubuntu.com/24.04'
curl --fail --location --output SHA256SUMS "$ubuntuReleaseUrl/SHA256SUMS"
curl --fail --location --output SHA256SUMS.gpg "$ubuntuReleaseUrl/SHA256SUMS.gpg"
```

Đây là thao tác ghi hai tệp trong thư mục hiện tại, vì vậy dùng thư mục riêng và không ghi đè một bộ bằng chứng cũ đang cần giữ. `--fail` giúp phát hiện nhiều lỗi HTTP thay vì âm thầm lưu trang lỗi như manifest; vẫn cần kiểm tra đầu ra và trạng thái lệnh.

ISO có thể tải bằng trình duyệt hoặc công cụ phù hợp từ cùng trang đã chọn. Không phải dùng một giao thức tải duy nhất để xác minh được tệp: điều quyết định là đối chiếu đúng nội dung với manifest đã được xác thực.

### Ví dụ lấy manifest bằng PowerShell

```powershell
$ubuntuReleaseUrl = 'https://releases.ubuntu.com/24.04'
Invoke-WebRequest -Uri "$ubuntuReleaseUrl/SHA256SUMS" -OutFile '.\SHA256SUMS'
Invoke-WebRequest -Uri "$ubuntuReleaseUrl/SHA256SUMS.gpg" -OutFile '.\SHA256SUMS.gpg'
```

Không tải lại manifest vào cùng tên sau khi đã xác minh rồi tiếp tục dùng kết quả cũ. Nếu tệp tham chiếu thay đổi, phải xác minh chữ ký của chính tệp mới.

HTTPS là một lớp bảo vệ khi truyền dữ liệu và xác nhận máy chủ theo hệ chứng chỉ của máy; nó không khiến việc kiểm tra chữ ký artifact trở nên thừa. Các lớp này giải quyết các phần khác nhau của chuỗi tin cậy.

## 5. Xác minh khóa dùng để kiểm tra ảnh ISO

### 5.1. Public key tải từ keyserver chưa tự có danh tính đáng tin

Keyserver giúp phân phối public key; nó không tự xác nhận rằng một UID tên “Ubuntu” thuộc nhà phát hành. Phải đối chiếu **full fingerprint** của khóa với nguồn đã tin cậy, chẳng hạn tài liệu bảo mật Ubuntu được truy cập qua kênh phù hợp hoặc keyring của một hệ Ubuntu đáng tin sẵn có.

Không dùng riêng short key ID, tên email hoặc vài ký tự cuối làm căn cứ. Nếu ký bằng subkey, cần kiểm tra quan hệ với primary key được nhà phát hành công bố, không nhầm fingerprint subkey với primary fingerprint.

Tại thời điểm biên soạn, tài liệu Ubuntu liệt kê khóa ISO năm 2012 với fingerprint:

```text
8439 38DF 228D 22F7 B374 2BC0 D94A A3F0 EFE2 1092
```

Đây là fingerprint public key, **không phải checksum ISO**. Người học phải đối chiếu lại khóa áp dụng cho bộ ảnh đang kiểm tra trong [tài liệu Ubuntu image integrity verification](https://documentation.ubuntu.com/security/software-integrity/image-verification/). Nếu dự án chuyển khóa hoặc ảnh thuộc sản phẩm khác, không ép dùng giá trị này để bỏ qua thông báo thiếu khóa.

### 5.2. Dùng kho khóa riêng cho buổi kiểm tra

Để không trộn với bộ khóa cá nhân, có thể tạo thư mục GnuPG riêng trong thư mục lab. Không cần `sudo` cho các thao tác xác minh dưới tài khoản thường.

Trên Bash của Linux:

```bash
mkdir -p ./gpg-iso-check
chmod 700 ./gpg-iso-check
```

Sau khi đã đối chiếu fingerprint qua nguồn tin cậy, nhập đúng khóa minh họa:

```bash
gpg --homedir ./gpg-iso-check \
  --keyserver hkps://keyserver.ubuntu.com \
  --recv-keys 843938DF228D22F7B3742BC0D94AA3F0EFE21092
```

Đọc lại fingerprint:

```bash
gpg --homedir ./gpg-iso-check --with-fingerprint \
  --list-keys 843938DF228D22F7B3742BC0D94AA3F0EFE21092
```

So toàn bộ chuỗi, không chỉ nhìn tên UID. Thư mục này chỉ cần public key để xác minh; không cần tạo khóa bí mật hoặc ký lại ảnh ISO.

Nếu keyserver không truy cập được, có thể dùng keyring chính thức theo tài liệu Ubuntu hoặc nguồn public key đã được cung cấp qua một đường tin cậy khác. Dù cách lấy khác, yêu cầu xác minh fingerprint vẫn tồn tại. Không nhập một khóa chỉ vì nó được một trang tải lạ đưa kèm theo ISO.

### 5.3. Trên Windows

PowerShell tính hash được trực tiếp, nhưng không tự thay GnuPG để kiểm tra chữ ký OpenPGP. Cần `gpg` từ bộ công cụ GnuPG đã được cài qua nguồn tin cậy, hoặc dùng một môi trường Linux/WSL đã chuẩn bị. Không cần cài một Ubuntu guest bằng chính ISO chưa xác minh để rồi dùng guest đó xác minh ảnh ban đầu.

Kiểm tra:

```powershell
gpg --version
New-Item -ItemType Directory -Path '.\gpg-iso-check' -Force
```

Đảm bảo thư mục là nơi riêng cho bài học và không có các khóa không liên quan cần được xem như đã xác minh. Sau khi đối chiếu khóa áp dụng, lệnh tương ứng là:

```powershell
gpg --homedir '.\gpg-iso-check' --keyserver 'hkps://keyserver.ubuntu.com' --recv-keys '843938DF228D22F7B3742BC0D94AA3F0EFE21092'
gpg --homedir '.\gpg-iso-check' --with-fingerprint --list-keys '843938DF228D22F7B3742BC0D94AA3F0EFE21092'
```

Ghi lại fingerprint thật đã kiểm tra. Không đánh dấu khóa là “ultimate trust” chỉ để loại bỏ cảnh báo giao diện; việc đổi mức tin cậy không thay thế xác minh danh tính.

## 6. Xác minh chữ ký của danh sách checksum

### Trên Linux

```bash
gpg --homedir ./gpg-iso-check --verify SHA256SUMS.gpg SHA256SUMS
printf 'Exit code: %s\n' "$?"
```

`$?` cần được đọc ngay sau lệnh GPG; chạy một lệnh khác trước có thể làm mất trạng thái cần xem. Hai đối số sau `--verify` nêu rõ **chữ ký trước, dữ liệu được ký sau**.

### Trên Windows PowerShell

```powershell
gpg --homedir '.\gpg-iso-check' --verify '.\SHA256SUMS.gpg' '.\SHA256SUMS'
$gpgVerifyExit = $LASTEXITCODE
if ($gpgVerifyExit -ne 0) {
    throw "Khong xac minh duoc chu ky manifest. Ma loi: $gpgVerifyExit"
}
```

Đọc thông báo để xác nhận khóa ký đúng fingerprint đã đối chiếu. Mã thoát thành công không thay việc chọn đúng khóa tin cậy; một kho khóa chứa nhiều khóa không liên quan đòi hỏi kiểm soát rõ khóa nào được chấp nhận.

### Diễn giải kết quả

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Chữ ký hợp lệ, đúng khóa đã xác minh | Manifest phù hợp chữ ký của khóa được chấp nhận | Tiếp tục kiểm tra ISO |
| `No public key` | Chưa có khóa để kiểm tra chữ ký đó | Xác định khóa đúng qua tài liệu chính thức; chưa kết luận đạt |
| `BAD signature` | Chữ ký không phù hợp dữ liệu với khóa được dùng | Dừng, kiểm tra bộ tệp và tải lại nguồn đúng |
| Chữ ký hợp lệ nhưng fingerprint chưa xác minh | Có quan hệ mật mã giữa khóa và manifest, chưa xác thực danh tính nhà phát hành | Chưa kết luận nguồn gốc đạt |
| Cảnh báo khóa hết hạn, bị thu hồi hoặc thuật toán/chính sách không được chấp nhận | Cần đối chiếu tình trạng khóa và chính sách hiện hành | Không tắt kiểm tra để ép kết quả thành công |

GnuPG có thể báo chữ ký tốt nhưng cảnh báo khóa chưa được chứng nhận bởi chữ ký tin cậy trong cơ sở dữ liệu của người dùng. Điều này khác `BAD signature`: chương trình chưa thiết lập niềm tin về danh tính bằng mô hình trust nội bộ. Nếu bài đang dùng đối chiếu fingerprint thủ công, cần ghi rõ căn cứ đó. [GnuPG về kiểm tra toàn vẹn](https://gnupg.org/download/integrity_check.html) minh họa loại cảnh báo này.

Không chỉ tìm chữ “Good” trong đầu ra rồi bỏ các dòng khác. Nếu có nhiều chữ ký hoặc thông báo chưa được giải thích, đọc toàn bộ kết quả và tài liệu bộ ảnh; kết quả kiểm tra phải chứng minh chữ ký được chấp nhận thuộc đúng khóa và đúng manifest.

## 7. Tính và so SHA-256 trên Linux

### 7.1. Xác định đúng tên tệp

Liệt kê ISO trong thư mục hiện tại:

```bash
ls -lh -- *.iso
```

Đọc tên chính xác từ kết quả và manifest. Không giả định tệp có hậu tố `(1)` do tải trùng có tên giống manifest; cũng không coi một tệp có tên gần giống là cùng artifact.

Cách đơn giản để tính hash một ISO:

```bash
sha256sum -- ./TEN_TEP_ISO_THAT.iso
```

`TEN_TEP_ISO_THAT.iso` là chỗ cần thay, không phải một tên tệp được cung cấp sẵn. So đủ 64 ký tự với đúng dòng tên tệp trong **manifest đã xác minh**. Chữ hoa/thường trong biểu diễn hex không làm thay đổi giá trị, nhưng khác bất kỳ chữ số hex nào là không khớp.

### 7.2. Dùng manifest để kiểm tra tự động

Nếu ISO giữ đúng tên như manifest và nằm cùng thư mục:

```bash
sha256sum --check --ignore-missing ./SHA256SUMS
printf 'Exit code: %s\n' "$?"
```

Trên GNU coreutils, `--ignore-missing` bỏ qua những ảnh khác trong manifest mà người học không tải. Phải thấy **đúng tên ISO cần dùng** có kết quả `OK`, đồng thời không có lỗi chưa giải thích. Một dòng `OK` của ảnh khác không xác minh ảnh đang định cài.

Không coi không có đầu ra là PASS. Nếu thiếu ISO hoặc không có tên khớp, cần sửa vị trí hoặc lựa chọn artifact. Tùy phiên bản công cụ, thiếu tệp và định dạng sai còn có thông báo riêng; đọc mã thoát và nội dung thay vì chỉ lọc các dòng thành công.

Không dùng pipeline chỉ giữ `grep OK` rồi xem đó là toàn bộ kết quả. Nó có thể che lỗi và làm mã thoát cuối phản ánh `grep` thay vì phép kiểm tra hash. [GNU Coreutils](https://www.gnu.org/software/coreutils/manual/coreutils.html) là nguồn tra ý nghĩa các tùy chọn checksum.

### 7.3. Khi ISO đã bị đổi tên

Không sửa trực tiếp `SHA256SUMS` đã ký để thay tên. Thay đổi nội dung manifest làm nó không còn là dữ liệu đã được chữ ký xác minh.

Có thể tính hash riêng rồi so với dòng artifact gốc sau khi chắc chắn biết tệp đổi tên thuộc artifact nào, hoặc đưa một bản sao có tên đúng vào thư mục kiểm tra riêng. Ghi tên gốc và tên local để kết quả có thể đối chiếu lại.

## 8. Tính và so SHA-256 bằng Windows PowerShell

### 8.1. Tính hash trực tiếp

```powershell
Get-FileHash -LiteralPath '.\TEN_TEP_ISO_THAT.iso' -Algorithm SHA256
```

Thay đường dẫn bằng ISO thật. Dùng `-LiteralPath` tránh diễn giải ký tự như dấu ngoặc vuông thành wildcard. `Get-FileHash` chỉ tính giá trị; nó không tự mở manifest hoặc xác minh chữ ký. Xem [tài liệu Get-FileHash của Microsoft](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash).

### 8.2. So đúng dòng manifest bằng tên tệp

Đoạn sau giả định `SHA256SUMS` đã được GPG xác minh, tệp ISO giữ đúng tên manifest và người dùng đã thay tên mẫu:

```powershell
$isoName = 'TEN_TEP_ISO_THAT.iso'
$manifestRows = @(
    Get-Content -LiteralPath '.\SHA256SUMS' | ForEach-Object {
        $rowMatch = [regex]::Match($_, '^([0-9A-Fa-f]{64})\s+\*?(.+)$')
        if ($rowMatch.Success -and $rowMatch.Groups[2].Value -ceq $isoName) {
            [pscustomobject]@{
                Hash = $rowMatch.Groups[1].Value
                Name = $rowMatch.Groups[2].Value
            }
        }
    }
)

if ($manifestRows.Count -ne 1) {
    throw 'Can dung mot dong manifest khop chinh xac ten ISO.'
}

$actualIsoHash = (Get-FileHash -LiteralPath (Join-Path '.' $isoName) -Algorithm SHA256).Hash
if ($actualIsoHash -ine $manifestRows[0].Hash) {
    throw 'SHA256 KHONG KHOP. Chua duoc dung ISO de cai dat.'
}

[pscustomobject]@{
    File = $isoName
    SHA256 = $actualIsoHash
    HashCheck = 'PASS'
}
```

So tên bằng `-ceq` để yêu cầu đúng tên theo manifest; so hash bằng `-ine` để bỏ khác biệt hoa/thường của biểu diễn hex. Điều kiện “đúng một dòng” tránh kết luận khi không tìm thấy hoặc thấy dữ liệu bất thường.

Đầu ra `HashCheck = PASS` của đoạn này chỉ phản ánh phép so hash. Kết luận nguồn gốc vẫn cần kết quả GPG và căn cứ tin cậy khóa ở các phần trước. Không chạy khối này rồi bỏ qua phần xác minh chữ ký.

Nếu manifest thật dùng một định dạng khác mẫu, dừng để đối chiếu thay vì sửa biểu thức cho qua dữ liệu chưa hiểu. Các tệp checksum bị đổi encoding hoặc chứa HTML cũng cần được thay bằng bản tải đúng; không tự “làm sạch” manifest đã ký rồi coi chữ ký cũ còn áp dụng.

## 9. Các tình huống không khớp và cách điều tra

### 9.1. Hash ISO không khớp

Kiểm tra lần lượt:

1. Đúng phiên bản, loại ảnh, kiến trúc và tên artifact chưa?
2. ISO đã tải xong và kích thước có hợp lý so với công bố không?
3. Manifest có đúng lần phát hành của ISO không?
4. Tệp có bị thay sau lần tải, sao chép hoặc xử lý trước đó không?
5. Có lỗi đọc dữ liệu, ổ lưu trữ hoặc công cụ báo lỗi không?

Kích thước giống không chứng minh nội dung đúng. Nếu chưa xác định được nguyên nhân, giữ tệp nghi vấn riêng nếu cần điều tra và tải lại đúng artifact qua nguồn phù hợp. Không dùng ISO không khớp để “cài thử xem có lỗi không”.

### 9.2. Chữ ký manifest không khớp

Có thể tải nhầm cặp `.gpg` và manifest, tải phải trang lỗi hoặc manifest đã bị chỉnh sửa. Tải lại đúng cặp theo thư mục phát hành và kiểm tra fingerprint. Không tự tạo chữ ký mới cho manifest để làm cho phép kiểm tra thành công; chữ ký do người học tạo không chứng minh nhà phát hành đã ký.

### 9.3. Không có dòng ISO trong manifest

Có thể sai point release, sai loại ảnh, tên tệp local bị đổi hoặc đang dùng manifest của một nhóm artifact khác. Một kết quả `OK` cho ISO Desktop không thể thay cho việc kiểm tra ISO Server.

Với daily/beta hoặc ảnh phát triển, artifact có thể thay đổi thường xuyên và cần quy trình tương ứng. Môi trường học cài đặt thông thường nên dùng bản phát hành phù hợp đã được xác định, tránh trộn manifest ngày này với ISO ngày khác.

### 9.4. Không lấy được public key

Lỗi mạng hoặc proxy tới keyserver khác với chữ ký giả. Chưa lấy được khóa thì chưa thể hoàn tất xác minh nguồn; cần đổi đường lấy khóa theo hướng dẫn chính thức và tiếp tục kiểm tra fingerprint.

Không dùng `--trust-model always` hoặc đánh dấu mọi khóa là tin cậy để biến một vấn đề đường truyền/khóa thành thông báo xanh. Các tùy chọn đó không đưa bằng chứng danh tính còn thiếu vào quy trình.

### 9.5. ISO khớp nhưng ghi USB vẫn lỗi

Phép kiểm tra này xác minh **tệp ISO** tại thời điểm đọc. Nó không tự xác minh dữ liệu đã được ghi đúng lên USB, firmware sẽ boot được hay bộ nhớ/ổ đĩa đích không lỗi.

Sau bước ghi media, cần dùng khả năng kiểm tra của công cụ hoặc quy trình cài đặt tương ứng. Khi chẩn đoán, phân biệt tệp nguồn, thao tác ghi, media vật lý và quá trình boot; không quay lại đổ lỗi cho tải xuống nếu tệp nguồn đã được xác minh và còn nguyên.

## 10. Ghi kết quả để có thể dùng lại

Giữ một ghi chép không chứa dữ liệu bí mật:

```text
Ngày kiểm tra:
Trang phát hành và URL artifact:
Tên ISO gốc:
Tên tệp và đường dẫn local:
Loại ảnh / phiên bản / kiến trúc:
Nguồn SHA256SUMS và SHA256SUMS.gpg:
Nguồn dùng xác minh fingerprint:
Primary fingerprint đã chấp nhận:
Kết quả chữ ký và mã thoát:
SHA256 được công bố:
SHA256 tính từ tệp local:
Kết luận toàn vẹn:
Kết luận nguồn gốc:
Các giới hạn hoặc cảnh báo còn lại:
```

Giữ manifest gốc cùng chữ ký và thông tin public key cần thiết giúp kiểm tra lại khi offline. Một kết quả hash được ghi hôm trước không bảo đảm tệp chưa đổi hôm nay; nếu ISO bị sao chép qua thiết bị khác hoặc có nghi vấn, tính lại trước khi dùng.

Nếu dùng một thư viện ISO chung cho nhiều VM, chỉ cần xác minh artifact một cách có kiểm soát rồi bảo vệ quá trình lưu trữ và phân phối nội bộ. Không cần mỗi VM tạo một phép kiểm tra không có căn cứ về nguồn khóa; điều cần là giữ được chuỗi bằng chứng từ artifact đã xác minh tới bản thực dùng.

## 11. Bài thực hành

### Đề bài

Chọn một ISO Ubuntu Desktop hoặc Server phù hợp môi trường học tập. Không cần ghi USB hoặc cài hệ điều hành.

1. Ghi đúng tên ảnh, phiên bản, kiến trúc và URL nguồn.
2. Tải `SHA256SUMS` cùng `SHA256SUMS.gpg` của đúng bộ phát hành.
3. Dùng nguồn tin cậy để xác định public key áp dụng, đối chiếu full fingerprint.
4. Kiểm tra chữ ký detached của manifest và giữ nguyên dữ liệu đã ký.
5. Tính SHA-256 của ISO và so với đúng dòng tên artifact.
6. Hoàn thành phiếu kết quả, phân biệt kết luận toàn vẹn và nguồn gốc.

Không tạo checksum giả trong bài để điền kết quả. SHA-256 phải được tính từ tệp thật; giá trị tham chiếu phải đến từ manifest đã xác minh.

### Tiêu chí tự đối chiếu

| Mục | Đạt khi |
| --- | --- |
| Đúng artifact | Loại ảnh, phiên bản và kiến trúc khớp mục tiêu |
| Bộ metadata | Manifest và chữ ký thuộc cùng bộ phát hành |
| Danh tính khóa | Full fingerprint được đối chiếu từ nguồn được nêu rõ |
| Chữ ký | Hợp lệ dưới khóa được chấp nhận, không còn lỗi/cảnh báo chưa giải thích |
| Hash | Giá trị tệp local khớp đúng dòng ISO, không chỉ trúng một dòng bất kỳ |
| Báo cáo | Có dữ kiện đủ để người khác đối chiếu lại |
| Kết luận | Chỉ cho phép dùng tệp khi cả nguồn và nội dung đã đạt yêu cầu |

Nếu chưa lấy được khóa hoặc không có manifest đúng ảnh, kết quả phải là chưa hoàn tất, kèm phần còn thiếu. Không đánh dấu PASS dựa vào việc ISO boot được trong VM.

## 12. Tự kiểm tra kiến thức

1. **Tệp ISO và checksum từ cùng một trang lạ khớp nhau có chứng minh đó là Ubuntu chính thức không?** Không; cần nguồn tham chiếu hoặc chữ ký với danh tính khóa được xác minh.
2. **`SHA256SUMS.gpg` trong quy trình này ký ISO trực tiếp hay ký manifest?** Nó là chữ ký của manifest; sau đó hash liên kết ISO với manifest.
3. **Full fingerprint của khóa ISO có phải SHA-256 của tệp ISO không?** Không; chúng định danh hai đối tượng khác nhau và thường có chiều dài biểu diễn khác nhau.
4. **Có thể sửa tên tệp trong manifest sau khi GPG đã xác minh không?** Không thể coi tệp đã sửa là dữ liệu còn được chữ ký cũ bảo vệ; hãy xử lý tên local mà giữ manifest gốc.
5. **GPG báo chữ ký tốt dưới khóa có UID Ubuntu nhưng fingerprint chưa đối chiếu có đủ không?** Chưa đủ để xác minh danh tính nhà phát hành.
6. **Hash khớp có chứng minh ảnh tương thích CPU và vẫn trong vòng đời hỗ trợ không?** Không; đây là những kiểm tra lựa chọn/cài đặt riêng.
7. **Dòng `OK` của một ảnh khác trong cùng manifest có xác minh ISO đang dùng không?** Không; phải thấy chính artifact cần dùng được kiểm tra thành công.

Khi chuỗi kiểm tra hoàn tất, người học biết chính xác tệp nào đã được xác minh và căn cứ nguồn gốc của nó. Đó là điểm xuất phát cần thiết trước khi tạo media cài đặt, dựng Ubuntu trên máy trạm hoặc chuẩn bị máy chủ lab.