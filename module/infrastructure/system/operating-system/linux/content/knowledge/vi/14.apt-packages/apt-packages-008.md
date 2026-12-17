# Quản lý khóa ký bằng keyring và Signed-By

Khi thêm một repository APT, bạn đang cho hệ thống một nguồn có thể cung cấp phần mềm chạy với quyền cao trong quá trình cài đặt. Tải được một public key chưa đủ: cần xác minh key đại diện cho ai, nguồn nào được dùng key đó và cách duy trì niềm tin khi key thay đổi.

Keyring lưu dữ liệu public key mà APT có thể dùng. Signed-By liên kết một nguồn với tập key được chấp nhận cho việc xác thực metadata của nguồn ấy. Hai phần phải được quản lý cùng nhau.

Bài học dùng Ubuntu. Các domain example.invalid, tên vendor và fingerprint nhãn trong tình huống là dữ liệu minh họa. Những mẫu thêm repository không phải nguồn để cài thật. Phần thực hành đọc keyring có sẵn và soạn một source bị tắt; không nhập key bên ngoài vào trust của máy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích chuỗi xác thực từ archive metadata tới package.
- Phân biệt public key, private key, keyring, fingerprint và chữ ký.
- Chọn nơi lưu keyring theo chủ thể quản lý.
- Đọc Signed-By trong .sources và .list.
- Xem full fingerprint cùng những key/subkey trong một tệp.
- Phân biệt định dạng ASCII armor, OpenPGP binary và keybox.
- Chuẩn bị key đã xác minh trước khi đặt vào đường dẫn APT.
- Chẩn đoán lỗi chữ ký, keyring và source trùng mà không bỏ kiểm tra.
- Lập kế hoạch chuyển key, thu hồi trust và kiểm chứng sau thay đổi.

## 1. APT xác thực điều gì?

Một archive APT thông thường công bố metadata phát hành có chữ ký. Metadata đó dẫn đến những checksum của chỉ mục, rồi chỉ mục dẫn đến checksum của package.

```text
Public key được chấp nhận
          |
          v
Xác thực InRelease hoặc Release + Release.gpg
          |
          v
Đối chiếu checksum các chỉ mục Packages/Sources
          |
          v
Đối chiếu nội dung package/source được tải
```

APT thực hiện chuỗi này trong hoạt động quản lý nguồn/package. Nó không chỉ kiểm tra một tệp key riêng rồi coi mọi dữ liệu đến từ Internet là tin cậy.

### InRelease khác Release.gpg

| Thành phần | Vai trò |
|---|---|
| InRelease | Metadata Release được ký theo dạng tích hợp phù hợp |
| Release | Metadata phát hành |
| Release.gpg | Chữ ký tách rời đi cùng Release trong mô hình tương ứng |
| Packages | Metadata binary package, gồm version/dependency và checksum liên quan |
| Tệp .deb | Nội dung package được tải để cài |

Một endpoint không có metadata đúng cấu trúc không được sửa bằng việc thêm nhiều key. Phải có đối tượng và chữ ký đúng để xác thực.

### Không phải mọi .deb đều được kiểm tra bằng một chữ ký riêng

Archive authentication thường dựa trên chuỗi metadata và checksum. Đừng diễn giải nó thành “APT vừa xác minh chữ ký của nhà phát triển nằm trong từng tệp .deb”.

Một tệp .deb tải riêng ngoài luồng repository cần được đánh giá theo nguồn và cách xác thực tương ứng. Đặt một key vào keyring APT không tự xác thực mọi file tải thủ công.

Cơ chế archive được mô tả trong [Ubuntu archive integrity verification](https://documentation.ubuntu.com/security/software-integrity/archive-verification/).

## 2. Public key, private key và fingerprint

### Ai giữ phần nào?

| Khái niệm | Ai dùng và để làm gì? |
|---|---|
| Private signing key | Chủ archive hoặc hệ thống ký dùng để tạo chữ ký |
| Public key | Máy client dùng để kiểm tra chữ ký tương ứng |
| Keyring APT | Tệp chứa public key mà cấu hình APT tham chiếu |
| Fingerprint | Định danh được tính từ dữ liệu key theo chuẩn tương ứng |
| Chữ ký | Dữ liệu chứng minh nội dung đã được ký bằng key tương ứng, khi kiểm tra thành công |

Máy cài package không cần private signing key của vendor. Nếu một hướng dẫn yêu cầu bạn lấy private key để tin archive, đó là sai vai trò.

Public key không cần được giấu như mật khẩu. Điều cần bảo vệ là **tính toàn vẹn và nguồn gốc**, cùng quyền ai có thể thay nó.

### Tên và email không đủ xác nhận danh tính

Một user ID trong OpenPGP có thể chứa tên tổ chức và email nhìn hợp lý. Người khác cũng có thể tạo key có chuỗi tên giống vậy.

Không chọn key chỉ dựa trên:

```text
Vendor Archive Signing Key <packages@vendor.example>
```

Cần full fingerprint từ một kênh tin cậy và thông tin repository mà key đó được phép ký.

### Key ID rút gọn không thay full fingerprint

Thông báo lỗi có thể in một key ID hoặc phần đuôi của định danh. Nó là manh mối để điều tra, không đủ làm căn cứ nhập bất kỳ key khớp chuỗi ngắn nào.

Đối chiếu full fingerprint theo hướng dẫn nhà cung cấp. Không giả định mọi loại OpenPGP key đều phải có cùng độ dài fingerprint vĩnh viễn; dùng định danh đầy đủ mà công cụ và chuẩn key đang dùng cung cấp.

### Checksum tệp key khác fingerprint key

Một tệp có thể chứa nhiều key, metadata hoặc cách biểu diễn armor khác nhau. Checksum của toàn bộ tệp và fingerprint của một key là hai loại dữ liệu khác nhau.

- Sha256sum giúp đối chiếu đúng nội dung file khi có checksum tin cậy.
- Fingerprint giúp đối chiếu key được dùng.
- Kiểm tra chữ ký archive dùng public key để xác thực metadata.

Đổi ASCII armor sang OpenPGP binary có thể đổi checksum file trong khi vẫn giữ cùng key và fingerprint.

## 3. Niềm tin bắt đầu từ đâu?

Một trình tự đầy đủ cần trả lời:

```text
Repository này có đúng nguồn muốn dùng không?
              |
Key được công bố bởi ai và qua kênh nào?
              |
Fingerprint có khớp thông tin tin cậy không?
              |
Nguồn APT có bị giới hạn vào key đó không?
              |
Metadata hiện tại có vượt qua xác thực không?
```

Chỉ bước “gpg đọc được file” chưa hoàn thành các câu hỏi này.

### Tải từ cùng chỗ chưa phải mọi mức xác minh

Một kết nối HTTPS đến site chính thức có thể là một phần của việc bootstrap trust. Nhưng nếu bạn cần đối chiếu key độc lập hơn, fingerprint cần đến từ kênh đã được tin cậy phù hợp: tài liệu chính thức đã xác nhận, hệ thống quản lý nội bộ hoặc thông báo chuyển key có chuỗi xác thực.

Tải file và đọc một checksum từ cùng một trang chưa tự bổ sung một nguồn tin độc lập nếu chính trang đó bị thay nội dung.

Bài không áp một quy trình tổ chức cụ thể lên mọi máy. Điều bắt buộc về mặt lập luận là biết bạn đang tin kênh nào, thay vì coi download thành công là xác minh danh tính.

### Trust archive không đồng nghĩa đánh giá mã nguồn

Một chữ ký hợp lệ cho biết metadata khớp với key được chấp nhận. Nó không bảo đảm:

- Phần mềm không có lỗi.
- Maintainer scripts không có tác động lớn.
- Package phù hợp release của bạn.
- Vendor chỉ phát hành một tên package nhất định.
- Key ký chưa từng bị lộ mà bạn chưa có thông tin.

Bảo đảm xác thực và quyết định tin nhà cung cấp là hai phần liên quan nhưng không đồng nhất.

### Signed-By không phải package pinning

Giới hạn repository vào key vendor không tự giới hạn vendor chỉ được cung cấp một package.

Nếu repository có version của những package trùng tên với hệ thống và policy chọn chúng, một giao dịch có thể thay các package đó.

Sau khi thêm trust và source, vẫn phải đọc apt-cache policy cùng mô phỏng solver. Kiểm soát candidate/phạm vi package là một vấn đề khác với key xác thực metadata.

## 4. Vì sao dùng keyring riêng theo nguồn?

Trong mô hình trust chung, một nguồn không có giới hạn phù hợp có thể được xác thực bằng những key trong tập trust toàn cục theo quy tắc APT.

Nếu bạn thêm một key vendor vào trust chung chỉ để sửa một nguồn, niềm tin đó có thể có phạm vi rộng hơn mục tiêu ban đầu.

Với Signed-By:

```text
vendor.sources
     |
     +--- Signed-By: vendor-archive.asc
                           |
                           +--- tập key được chọn cho nguồn vendor
```

Nguồn khác cần được xem theo cấu hình riêng của nó, không mặc định nhận key này chỉ vì file nằm trên đĩa.

### Một file dưới keyrings không tự tham gia trust

Chỉ chép:

```text
/etc/apt/keyrings/vendor-archive.asc
```

không tự làm mọi repository dùng nó. Source phải tham chiếu đúng, hoặc có một cơ chế cấu hình khác thực sự dùng key đó.

Đây là khác biệt quan trọng với việc thêm một key vào những vùng trust global được APT mặc định đọc.

### Không dùng apt-key như mẫu thêm kho mới

Những hướng dẫn cũ thường dùng apt-key hoặc đưa key vendor vào trust chung. Trên Ubuntu hiện đại, hướng phù hợp là gắn keyring riêng với nguồn bằng Signed-By hoặc key nhúng theo phiên bản hỗ trợ.

Việc apt-key có hay không trên một máy không nên trở thành mục tiêu phải cài lại chỉ để chạy một tutorial cũ. Chuyển hướng dẫn sang mô hình trust có phạm vi.

Không xóa hàng loạt global keys chỉ vì thấy chúng thuộc cách bố trí cũ. Một số nguồn đang phụ thuộc chúng; cần kiểm kê và chuyển từng phạm vi.

## 5. Nơi lưu và định dạng keyring

| Nơi | Chủ thể quản lý thường gặp |
|---|---|
| /usr/share/keyrings | Package quản lý keyring |
| /etc/apt/keyrings | Quản trị viên quản lý key cục bộ |
| Signed-By nhúng trong .sources | Public key nằm cùng cấu hình nguồn theo tính năng hỗ trợ |
| trusted.gpg / trusted.gpg.d | Vùng trust global/di sản cần hiểu khi kiểm kê |

Không sửa trực tiếp keyring do package quản lý nếu có thể xử lý bằng đúng package hoặc quy trình nhà cung cấp. File bạn thay có thể bị package cập nhật ghi đè về sau.

### ASCII-armored public key

Dữ liệu thường có phần đầu:

```text
-----BEGIN PGP PUBLIC KEY BLOCK-----
```

Với bố trí file của APT hỗ trợ, dùng đuôi .asc cho public key ASCII-armored.

### OpenPGP binary keyring

Dữ liệu public key không armored có thể được lưu dưới .gpg theo định dạng được APT hỗ trợ.

Không dùng đuôi để đoán chắc nội dung. Một endpoint lỗi có thể trả HTML dưới tên .gpg hoặc .asc.

### GnuPG keybox không phải cùng định dạng

GnuPG hiện đại có cơ sở dữ liệu keybox phục vụ quản lý key. Đổi tên một file .kbx thành .gpg không chuyển nội dung thành exported OpenPGP public keyring.

Khi cần xuất key từ một kho GnuPG đã kiểm soát, dùng cơ chế export đúng định dạng, không sao chép dữ liệu nội bộ rồi đổi đuôi.

Tài liệu [apt-secure(8)](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html) phân biệt vị trí keyring, .asc/.gpg, key nhúng và định dạng export.

## 6. Signed-By trong hai định dạng nguồn

### Deb822

Mẫu giả định, đang bị tắt:

```deb822
Enabled: no
Types: deb
URIs: https://packages.example.invalid/ubuntu
Suites: lab
Components: main
Signed-By: /etc/apt/keyrings/vendor-archive.asc
```

Đường dẫn Signed-By là đường dẫn tuyệt đối. URI và suite phải được thay bằng giá trị thật phù hợp nếu triển khai; cấu hình mẫu không tải được.

### Một dòng .list

Cùng cách tham chiếu, nhưng cú pháp khác:

```text
deb [signed-by=/etc/apt/keyrings/vendor-archive.asc] https://packages.example.invalid/ubuntu lab main
```

Đó là dòng nguồn, không phải lệnh shell. Nếu chỉ lưu làm mẫu, comment dòng và giữ ngoài vùng APT đọc.

### Nhiều key trong cùng keyring

Nếu source tham chiếu một keyring mà không chọn fingerprint cụ thể, những key được giao diện chọn trong keyring đó tạo phạm vi xác thực tương ứng.

Một file tên vendor.asc không tự có nghĩa chỉ chứa đúng một key. Xem toàn bộ nội dung key listing.

Khi cần chọn key trong một tập, Signed-By có thể dùng đường dẫn keyring và fingerprint theo cú pháp hỗ trợ. Một ví dụ khái niệm:

```text
Signed-By: /etc/apt/keyrings/vendor.gpg FULL_FINGERPRINT
```

FULL_FINGERPRINT là placeholder, không phải một giá trị cấu hình hợp lệ để dùng nguyên văn.

Không cần thêm fingerprint filter nếu keyring đã có đúng tập key mong muốn và quy trình quản lý không cần nó. Nhưng nếu đã có filter, việc cập nhật file mà quên filter có thể làm key mới không được chấp nhận.

### Primary key và signing subkey

Một archive có thể ký bằng subkey. Fingerprint primary và fingerprint subkey có thể khác.

Theo giao diện Signed-By, chọn fingerprint có những quy tắc liên quan chữ ký của subkey thuộc key đó; dấu chấm than có thể làm phạm vi hẹp hơn. Đừng thêm hậu tố này như một ký tự trang trí vì nó có thể loại signing subkey mà archive đang dùng.

Đọc đúng tài liệu trước khi thiết kế bộ lọc key/subkey nâng cao. Quy tắc được mô tả trong [sources.list(5) — Signed-By](https://manpages.debian.org/trixie/apt/sources.list.5.en.html).

## 7. Kiểm tra public key trước khi triển khai

Một quy trình có chủ đích tách ba bước:

```text
Lấy bản public key về vùng chuẩn bị
                |
Đọc nội dung, đối chiếu danh tính và phạm vi
                |
Chỉ sau đó đặt vào keyring được nguồn APT tham chiếu
```

Không dùng một pipeline tải dữ liệu thẳng vào trust của hệ thống rồi coi việc lệnh trả 0 là đã xác minh.

### Tải về một tệp chuẩn bị riêng

Khi thực hiện cho nhà cung cấp thật, chọn URL từ tài liệu chính thức đã xác nhận và lưu vào một vùng làm việc riêng. Một mẫu về cách tách bước:

```bash
curl --fail --show-error --location \
  --output "$stage_dir/vendor-key.download" \
  "$verified_key_url"
```

Trong mẫu:

- Stage_dir phải là thư mục riêng đã tạo và xác nhận.
- Verified_key_url phải là URL public key thật đã đối chiếu.
- Không có giá trị mặc định từ domain giả của bài.
- Nếu tải lỗi, dừng; không tiếp tục với tệp rỗng hoặc dữ liệu cũ cùng tên.

Lệnh curl không tự xác nhận key bên trong đúng archive. Nó chỉ là bước lấy nội dung qua kênh đã chọn.

Nếu không có công cụ tải đó, dùng công cụ được môi trường hỗ trợ. Điều cần giữ là bước staging và xác minh, không phải bắt buộc một chương trình tải cụ thể.

### Xem key mà không nhập vào keyring cá nhân

Khi có GnuPG:

```bash
gpg --show-keys --with-fingerprint \
  --with-subkey-fingerprint "$stage_dir/vendor-key.download"
```

Đọc:

- Có bao nhiêu primary key?
- Full fingerprint của mỗi key là gì?
- Có subkey nào, dùng cho mục đích nào?
- Tên/email có phù hợp thông tin nhà cung cấp không?
- Thời hạn và dấu hiệu revoked/expired được công cụ báo thế nào?
- File có thật là public key hay không?

Lựa chọn show-keys đọc thông tin từ tệp, không phải yêu cầu thêm key đó vào trust APT.

GnuPG vẫn có thể dùng cấu hình hoặc tạo dữ liệu phụ trong home của nó. Khi cần một phép quan sát tách khỏi keyring cá nhân, dùng một homedir tạm riêng và --no-options như phần thực hành phía sau.

### Đối chiếu full fingerprint

Một bảng xác minh ngắn:

| Dữ kiện | Nguồn cần ghi |
|---|---|
| URI/suite archive | Tài liệu cấu hình repository chính thức |
| Fingerprint mong đợi | Kênh được tin cậy để bootstrap hoặc thông báo chuyển key |
| Fingerprint trong file | Kết quả công cụ đọc đúng file vừa lấy |
| Thời hạn và phạm vi dùng | Thông tin key cùng chính sách nhà cung cấp |
| Những key đi kèm | Có đúng tập key chuyển tiếp được công bố không? |

So đúng primary/subkey theo vai trò. Không chỉ kiểm tra bốn hoặc tám ký tự cuối rồi bỏ qua phần còn lại.

Một fingerprint trùng nhưng tệp có thêm key không mong muốn vẫn cần được xem xét nếu source sẽ chấp nhận tất cả key trong file.

### Kết quả GnuPG unknown không đồng nghĩa chữ ký archive sẽ sai

Danh sách key có thể in trạng thái niềm tin kiểu unknown cho user ID vì kho GnuPG cá nhân chưa có một chuỗi chứng thực tương ứng.

APT dựa vào trust anchor được cấu hình cho nguồn theo cơ chế của nó. Việc đánh dấu ownertrust trong keyring cá nhân không phải bước bắt buộc để APT sử dụng Signed-By.

Đừng đặt ultimate trust cho một key vendor trong keyring cá nhân chỉ để làm một chữ unknown biến mất. Hãy xác minh fingerprint rồi cấu hình đúng phạm vi APT.

### Định dạng máy đọc khi cần

GnuPG hỗ trợ đầu ra --with-colons cho tự động hóa. Không phân tích một dòng human-readable cố định theo cột terminal.

Khi dùng đầu ra cấu trúc, cần biết bản ghi nào là primary key, subkey và fingerprint tương ứng. Một tệp có thể có nhiều dòng fpr; lấy dòng cuối hoặc dòng đầu mà không hiểu cấu trúc có thể chọn sai.

Các lựa chọn fingerprint và đầu ra máy đọc có trong [GnuPG — Input and Output](https://www.gnupg.org/documentation/manuals/gnupg/GPG-Input-and-Output.html).

## 8. Chuẩn bị đúng định dạng, không đổi đuôi bằng phỏng đoán

### Giữ ASCII armor nếu APT tại máy hỗ trợ

Nếu file đã là public key ASCII-armored đúng, đã được xác minh và phiên bản APT hỗ trợ cách dùng đó, có thể lưu nó với đuôi .asc theo quy ước được yêu cầu.

Không cần dearmor chỉ vì mọi tutorial cũ dùng .gpg. Chọn một định dạng được hỗ trợ và quản lý nhất quán.

### Dearmor đổi cách biểu diễn, không xác minh danh tính

Với một public key ASCII-armored đã xác minh trong vùng chuẩn bị:

```bash
gpg --dearmor \
  --output "$stage_dir/vendor-archive.gpg" \
  "$stage_dir/vendor-archive.asc"
```

Lệnh chuyển dữ liệu armor sang dạng không armor phù hợp đầu vào. Sau đó đọc lại file đầu ra và đối chiếu key/fingerprint.

Dearmor thành công chưa có nghĩa:

- Key thuộc đúng vendor.
- Key còn được chấp nhận cho metadata hiện tại.
- Nó chỉ chứa một key.
- Signed-By của source đã trỏ tới file mới.
- APT đã xác thực thành công nguồn.

Nếu file tải thực chất là HTML, dearmor không phải công cụ sửa nội dung đó thành key hợp lệ.

### Export từ một kho GnuPG đã kiểm soát

Khi key đã có trong một kho GnuPG được quản lý cho mục đích này, cơ chế export public key tạo tệp theo định dạng phù hợp hơn sao chép cơ sở dữ liệu nội bộ.

Mẫu ý nghĩa:

```bash
gpg --export-options export-minimal \
  --output "$stage_dir/vendor-archive.gpg" \
  --export "$verified_fingerprint"
```

Fingerprint phải là giá trị đã xác minh và thuộc đúng kho GnuPG đang được dùng. Không chạy mẫu với một selector tên người mơ hồ rồi giả định chỉ có một key được xuất.

Để xuất ASCII armor, dùng lựa chọn --armor và đuôi .asc phù hợp. Sau mọi phép chuyển/export, đọc lại toàn bộ tập key trong kết quả.

Đây là thao tác với **public key**. Không dùng --export-secret-keys cho cấu hình máy client APT.

### Kích thước và định dạng cần được đối chiếu

Một tệp rỗng, một trang báo lỗi hoặc một keybox có thể tồn tại với tên hoàn toàn hợp lý. Kiểm tra:

```bash
ls -l "$stage_dir/vendor-archive.gpg"
gpg --show-keys --with-fingerprint \
  --with-subkey-fingerprint "$stage_dir/vendor-archive.gpg"
```

Những lệnh này không thay thế việc đối chiếu provenance. Chúng kiểm tra file đầu ra có chứa dữ liệu key mong đợi về mặt cấu trúc và định danh.

## 9. Đặt keyring vào vị trí được quản lý

Phần này mô tả triển khai thật sau khi public key đã được xác minh và mục tiêu thay đổi đã rõ. Bài thực hành không yêu cầu thêm key ngoài vào hệ thống.

### Xác định tệp mới hay thay tệp cũ

Trước khi ghi:

1. Xem source nào sẽ tham chiếu keyring.
2. Kiểm tra đường dẫn đích đã tồn tại chưa.
3. Xác định file đó do package hay quản trị viên quản lý.
4. Nếu thay file, lưu bản sao cùng fingerprint/tập key hiện tại.
5. Chọn phương án đặt bản mới mà không làm hỏng nguồn đang hoạt động giữa chừng.

Tên riêng như vendor-archive.asc giúp nhận diện trách nhiệm, nhưng nội dung vẫn phải được kiểm tra.

### Ví dụ đặt một public key cục bộ đã xác minh

Với một tệp .asc trong vùng staging, tên đích mới đã kiểm tra không trùng:

```bash
sudo install -d -o root -g root -m 0755 /etc/apt/keyrings

sudo install -o root -g root -m 0644 \
  "$stage_dir/vendor-archive.asc" \
  /etc/apt/keyrings/vendor-archive.asc
```

Không thực hiện dòng thứ hai nếu đường dẫn đích đang thuộc một keyring khác hoặc chưa có kế hoạch thay thế. Install có thể ghi đè tệp đích.

Mode 0644 trong ví dụ cho phép đọc public key và hạn chế quyền ghi vào chủ sở hữu. Thư mục phải cho các chủ thể liên quan đi qua. Đây không phải lý do cấp 0777 cho keyring hoặc thư mục.

Nếu quản lý bằng package/configuration management, dùng quy trình của công cụ đó để tránh hai nguồn cùng sửa file.

### Xác nhận quyền đọc ở toàn đường dẫn

```bash
namei -l /etc/apt/keyrings/vendor-archive.asc
ls -l /etc/apt/keyrings/vendor-archive.asc
```

Trong môi trường APT có user _apt và nhiệm vụ cho phép kiểm tra dưới user đó:

```bash
sudo -u _apt test -r /etc/apt/keyrings/vendor-archive.asc
```

Một phép test quyền đọc là một phần xác minh, không chứng nhận toàn bộ update sẽ thành công. Nội dung key, source mapping và metadata vẫn cần được kiểm tra.

Không đặt keyring cần cho hệ thống dưới một home cá nhân chỉ root của home đó có thể đi qua. Root nhìn thấy file không có nghĩa cơ chế tải/verify của APT cũng đọc được theo quy tắc cần thiết.

### Cập nhật source mà không mở rộng trust chung

Deb822 cho một nguồn thật đã đối chiếu phải tham chiếu đúng tệp:

```deb822
Signed-By: /etc/apt/keyrings/vendor-archive.asc
```

Nếu một entry khác của cùng URI/suite dùng đường dẫn khác, xem xét sự nhất quán. Những option như Signed-By không thể được tùy tiện đặt khác nhau trên các mảnh cùng nguồn rồi kỳ vọng APT tự chọn cái đúng.

Đọc cả .list và .sources để phát hiện bản cũ còn active. Chép key mới không tự sửa những source đang trỏ key cũ.

## 10. Key nhúng trong deb822

Những phiên bản APT hỗ trợ có thể nhận public key ASCII-armored nhúng trong Signed-By. Khi đó source và trust anchor được đóng gói trong cùng cấu hình.

Cấu trúc có ý nghĩa:

```text
Signed-By:
 <dòng đầu public key có thụt vào>
 .
 <những dòng public key còn lại có thụt vào>
```

Đây là sơ đồ định dạng, không phải một public key hợp lệ để triển khai.

### Quy tắc cần giữ

- Dòng key là continuation của trường Signed-By.
- Những dòng đó phải có khoảng trắng thụt vào.
- Dòng trống trong armor được biểu diễn bằng dòng continuation chứa dấu chấm theo quy tắc tài liệu.
- Không chèn một dòng trống thật làm stanza kết thúc giữa key block.
- Không dán dấu ba chấm thay dữ liệu rồi kỳ vọng parser xác thực.
- Kiểm tra phiên bản APT hỗ trợ trước khi dùng.

Nếu dùng file keyring riêng, dễ xem và cập nhật key file độc lập. Nếu nhúng, dễ giữ trust anchor đi cùng source file. Chọn theo công cụ và quy trình quản lý; cả hai vẫn phải có bước xác minh danh tính key.

### Bảo vệ cấu hình chứa key

Public key nhúng không làm source file thành bí mật. Nhưng ai sửa source/key vẫn có thể đổi phạm vi trust, URI hoặc suite.

Do đó, ownership và quyền ghi source file cần được quản lý chặt giống các cấu hình nguồn khác. Không cho user ứng dụng sửa source chỉ vì dữ liệu public key vốn công khai.

## 11. Xác nhận sau khi thêm hoặc đổi key

Sau khi đã hoàn tất đúng source và keyring:

```bash
sudo apt update
```

Đọc kết quả của đúng URI/suite. Nếu phiên bản hỗ trợ và cần coi mọi lỗi transient là thất bại:

```bash
sudo apt-get --error-on=any update
```

Không chạy update lặp để mong key sai tự trở thành đúng. Phải đọc lỗi cụ thể.

### Ba mức kiểm chứng

| Mức | Bằng chứng |
|---|---|
| File/key | Đọc được đúng tệp, format hợp lệ, tập fingerprint đúng |
| Source authentication | Metadata hiện tại của URI/suite qua xác thực với cấu hình mong muốn |
| Package plan | Policy/candidate và giao dịch mô phỏng phù hợp mục tiêu |

Với một package thật trong nguồn:

```bash
apt-cache policy ten-goi-thuc-te
apt-get --simulate install ten-goi-thuc-te
```

Tên trong lệnh mô tả phải được thay bằng package thật đã xác định. Không cài một package ngẫu nhiên để kiểm tra trust.

### Search có kết quả chưa chứng minh update mới đã thành công

Khi nguồn lỗi, APT có thể còn metadata cũ hoặc dữ liệu từ nguồn khác. Một kết quả apt search không xác nhận key mới đã được dùng thành công.

Cần đọc thông báo update cùng đúng source, rồi xem policy/metadata liên quan. Nếu chỉ có bằng chứng file key đúng mà chưa có metadata hiện tại qua xác thực, ghi rõ giới hạn đó.

### Xác thực thành công chưa phải install thành công

Mô phỏng không chạy maintainer scripts và không kiểm tra chức năng ứng dụng. Một source được xác thực vẫn có thể cung cấp package không phù hợp release hoặc kiến trúc.

Tách quyết định trust khỏi quyết định cài/nâng, và luôn đọc kế hoạch những package bị tác động.

## 12. Chuyển key và quản lý thời hạn

Public key của archive có vòng đời. Nhà cung cấp có thể gia hạn dữ liệu chứng thực, thêm signing subkey, đổi primary key hoặc thu hồi một key.

Không phải mọi lỗi expired đều được sửa bằng cách nhập một primary key hoàn toàn mới; cũng không phải mọi chuyển key đều giữ nguyên fingerprint.

### Phân biệt những loại thay đổi

| Thay đổi | Điều cần kiểm tra |
|---|---|
| Cập nhật thông tin thời hạn của cùng key | Fingerprint có thể giữ nguyên, nhưng file public key cần metadata mới hợp lệ |
| Thêm/đổi signing subkey | Quan hệ với primary key, thời hạn, capability và Signed-By filter |
| Đổi primary key | Fingerprint mới cần được xác minh theo chuỗi/chính sách phù hợp |
| Key bị thu hồi | Nguyên nhân, phạm vi ảnh hưởng và hướng dẫn nhà cung cấp |
| Thuật toán không còn được policy chấp nhận | Phiên bản APT/backend verify và kế hoạch chuyển thuật toán |

Không tự sửa ngày hết hạn của public key vendor tại máy client để qua lỗi. Chỉ chủ thể có thẩm quyền mới có thể cung cấp chứng thực/gia hạn hợp lệ tương ứng.

### Chuyển tiếp có thể cần hai key tạm thời

Một kế hoạch giả định:

```text
Giai đoạn 1:
    Client biết key cũ A.
    Nhà cung cấp công bố key mới B qua kênh được xác minh.

Giai đoạn 2:
    Client cập nhật tập key chấp nhận theo kế hoạch A + B.
    Nhà cung cấp chuyển cách ký metadata.

Giai đoạn 3:
    Xác nhận metadata hiện tại được chấp nhận bằng cấu hình mới.
    Gỡ A theo mốc và chính sách đã thống nhất.
```

Đó là mô hình chuyển tiếp, không phải lệnh giữ mọi key cũ vô thời hạn.

Nếu Signed-By chấp nhận nhiều key, điều đó thường mở tập signer được chấp nhận; không tự có nghĩa repository bắt buộc phải có chữ ký đồng thời của tất cả key.

### Key mới đã nằm trong file nhưng filter vẫn chỉ chọn key cũ

Khi Signed-By dùng cả keyring và fingerprint selector, phải xem cả hai.

Ví dụ logic:

```text
File vendor.gpg có A và B
Signed-By filter chỉ chọn A
Metadata chuyển sang B
```

Thêm B vào file chưa đủ nếu cấu hình vẫn loại B. Nhưng cũng không xóa selector cho qua mà chưa biết phạm vi mới chấp nhận những key nào.

### Đoạn chuyển tiếp phải có bằng chứng kết thúc

Ghi:

- Fingerprint cũ và mới.
- Kênh thông báo đã xác minh.
- Thời điểm đổi source/keyring.
- Những máy hoặc nguồn còn dùng key cũ.
- Kết quả update ở nguồn mới.
- Tiêu chí gỡ key cũ.
- Cách xử lý package đã tải/cài nếu chuyển key do sự cố an toàn.

Một cuộc chuyển key do lịch bảo trì thông thường khác một cuộc ứng phó key bị lộ. Không giả định chỉ thay file keyring là đã đánh giá xong mọi package có thể bị ảnh hưởng.

### Đồng hồ của máy cũng ảnh hưởng kiểm tra

Thời hạn key, chữ ký và metadata đều có thể liên quan thời gian. Khi log nói dữ liệu chưa có hiệu lực hoặc đã hết hạn, kiểm tra thời gian hệ thống:

```bash
date -Is
timedatectl status
```

Không đổi đồng hồ lùi lại để làm dữ liệu cũ hợp lệ. Xác nhận đồng hồ đúng rồi giải quyết nguồn/key/metadata theo nguyên nhân thật.

## 13. Chuyển từ global trust sang Signed-By

Đây là thay đổi phạm vi trust, cần làm từng nguồn.

Một quy trình:

1. Kiểm kê source đang active và nguồn nào chưa có Signed-By rõ ràng.
2. Xác định key hiện đang xác thực từng nguồn.
3. Đối chiếu danh tính key với thông tin được tin cậy.
4. Chuẩn bị một keyring riêng có đúng tập key cần cho nguồn.
5. Đặt Signed-By trong mọi entry tương ứng của nguồn đó.
6. Update và xác nhận dữ liệu mới qua xác thực.
7. Chỉ gỡ bản global dư khi đã biết không còn nguồn cần nó.
8. Kiểm tra lại các nguồn liên quan sau khi thu hẹp.

### Không xóa global key trước rồi mới tìm nguồn phụ thuộc

Nếu nhiều repository đang dùng fallback global trust, gỡ một key có thể làm nguồn khác mất khả năng cập nhật.

Cần hiểu cả tham chiếu tường minh và fallback. Một key chưa xuất hiện trong dòng Signed-By không có nghĩa nó không được dùng.

Không dựa riêng vào tên file như vendor-old.gpg để quyết định không còn cần. Tên file không có semantics thu hồi trust.

### Keyring package có vòng đời riêng

Ubuntu archive keys hoặc một keyring package của vendor có thể được cập nhật bằng package quản lý. Nếu bạn tự thay file của package, lần nâng sau có thể tạo khác biệt hoặc ghi lại nội dung theo package.

Xác định ownership khi cần:

```bash
dpkg-query -S /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Không xem một keyring hệ thống có nhiều key là “rác” cần rút còn một key theo tutorial. Nó có thể phục vụ những vai trò hoặc chuyển tiếp được package thiết kế.

### Không cần làm mới trust GnuPG cá nhân để chuyển APT trust

Ownertrust, web of trust và keyring người dùng của GnuPG không phải cùng cơ sở dữ liệu với các keyring mà source APT đang tham chiếu.

Nhập hoặc xóa trong ~/.gnupg có thể không thay gì ở Signed-By của APT. Ngược lại, thay file APT có thể không cập nhật keyring cá nhân.

Luôn chỉ rõ công cụ đang đọc kho key nào, không dùng một chữ “đã import” mà bỏ qua đích.

## 14. Chẩn đoán lỗi xác thực theo dữ kiện

Thông báo cụ thể có thể khác theo phiên bản APT và backend xác minh. Những chuỗi như NO_PUBKEY hoặc EXPKEYSIG là manh mối thường gặp, không phải mọi lỗi đều dùng cùng định dạng.

| Nhóm lỗi | Câu hỏi đầu tiên |
|---|---|
| Thiếu public key được chấp nhận | Nguồn ký bằng key nào, Signed-By chọn tập nào? |
| Key hết hạn hoặc thông tin key cũ | Có bản public key cập nhật hợp lệ hoặc thông báo chuyển key không? |
| Key bị thu hồi | Có hướng dẫn ứng phó và phạm vi ảnh hưởng nào? |
| Chữ ký không hợp lệ | Metadata đúng nội dung chưa, có proxy/mirror bất nhất hay sai file không? |
| Không đọc được keyring | Đường dẫn, quyền thư mục/file và format có đúng không? |
| Không có Release/InRelease đúng | URI/suite/cấu trúc kho có đúng không? |
| Thuật toán/signature không được chấp nhận | Chính sách hiện tại và kế hoạch cập nhật nguồn là gì? |
| Signed-By conflicting values | Có những entry active trùng nguồn nhưng khác option không? |
| Metadata hết Valid-Until | Mirror/nguồn có dữ liệu mới chưa, đồng hồ có đúng không? |

### Thiếu key không tự cho phép tìm theo một key ID trên keyserver

Một keyserver phân phối key không tự chứng nhận repository đã trao quyền cho key đó. Nếu dùng dữ liệu từ đó theo quy trình nhà cung cấp, vẫn phải đối chiếu full fingerprint và thông tin gốc.

Không copy một lệnh nhận key theo số lỗi rồi thêm vào global trust như một phản xạ chung.

### Lỗi chữ ký khác lỗi TLS

- TLS có thể lỗi trước khi lấy được metadata.
- OpenPGP signature có thể không hợp lệ dù TLS thành công.
- Proxy hoặc trang đăng nhập có thể trả dữ liệu không phải InRelease.
- Nguồn hoặc suite sai có thể trả trang 404 thay metadata.

Xác định lớp nào đang lỗi. Đừng thay key để sửa DNS hoặc tắt chữ ký để sửa chứng chỉ TLS.

### Metadata hết hạn không phải luôn public key hết hạn

Valid-Until là điều kiện độ mới của metadata theo repository. Thời hạn public key là một yếu tố khác.

Cần xem thông báo đang nói đối tượng nào. Một key mới không làm metadata Release cũ tự trở thành mới. Một metadata mới cũng không tự khôi phục key đã bị thu hồi.

Cơ chế này giúp chống giữ mãi dữ liệu cũ và phát hiện mirror không được cập nhật; đừng tắt toàn cục chỉ để hết một lỗi chưa rõ.

### Source trùng gây lỗi Signed-By

Kiểm kê cả:

```text
/etc/apt/sources.list
/etc/apt/sources.list.d/*.list
/etc/apt/sources.list.d/*.sources
```

Một nguồn có thể đã được thêm bằng công cụ trước đó, rồi thêm lại theo hướng dẫn khác. Tệp mới không tự thay entry cũ.

Giải quyết bằng một cấu hình nhất quán đã được xác minh. Không chọn keyring theo file nào có tên đứng trước hoặc chứa nhiều key hơn.

### Đọc phạm vi update thất bại

Một nguồn lỗi không đồng nghĩa mọi nguồn đã lỗi; một nguồn thành công cũng không chứng minh toàn bộ update đã hoàn chỉnh.

Ghi URI/suite, thông báo và tình trạng dữ liệu cũ. Dừng kế hoạch cài liên quan nguồn chưa được xác thực thay vì tiếp tục với assumption “có cache là đủ”.

## 15. Thu hồi hoặc gỡ một key không còn cần

Trước khi gỡ file keyring:

1. Tìm source nào đang tham chiếu nó.
2. Xác định file do package hay quản trị viên quản lý.
3. Quyết định source cần tắt, gỡ hoặc đổi sang key khác.
4. Kiểm tra nguồn còn lại không bị ảnh hưởng.
5. Gỡ đúng file/tham chiếu theo quy trình đã chọn.
6. Update và đọc lại kết quả.

### Không xóa file trước khi xử lý tham chiếu

Nếu source vẫn active và Signed-By trỏ file đã mất, nguồn có thể không xác thực được.

Nếu mục tiêu là bỏ repository, vô hiệu hóa đúng source trước hoặc cùng kế hoạch quản lý, rồi mới gỡ keyring không còn được dùng. Nếu mục tiêu là chuyển key, hoàn tất tham chiếu key mới theo quy trình chuyển tiếp.

Không xóa toàn bộ /etc/apt/keyrings hoặc trusted.gpg.d để xử lý một vendor.

### Gỡ trust không gỡ package

Package cũ, dịch vụ, config và dữ liệu có thể còn nguyên. Chúng cũng có thể không còn một nguồn cập nhật phù hợp.

Nếu nguồn bị loại vì key bị lộ, cần đánh giá riêng những version đã tải/cài trong thời gian ảnh hưởng. Nếu nguồn bị loại vì không còn nhu cầu, xem kế hoạch removal hoặc chuyển nguồn theo dependency và yêu cầu ứng dụng.

Khôi phục một bản keyring cũ không tự rollback package đã được nâng.

## 16. Thực hành không thay trust của hệ thống

Bài chỉ:

- Đọc keyring Ubuntu có sẵn.
- Sao chép public keyring vào thư mục tạm.
- Xem key/fingerprint bằng GnuPG với home tạm riêng.
- Soạn một source disabled nằm ngoài cấu hình APT.
- Dọn đúng vùng bài.

Không tạo private key, không tải key vendor, không nhập vào global trust và không chạy update đối với mẫu.

### Bước A: xác nhận điều kiện

```bash
command -v gpg
test -r /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Nếu công cụ hoặc file không có trong image đang dùng, dừng nhánh thực hành và dùng các tình huống tự chứa phía sau. Không lấy một key ngẫu nhiên trên mạng để thay điều kiện bài.

Xác nhận đường dẫn keyring hệ thống và ownership package khi có dữ liệu:

```bash
ls -l /usr/share/keyrings/ubuntu-archive-keyring.gpg
dpkg-query -S /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Một đường dẫn package đúng chưa tự chứng minh bạn đã kiểm tra mọi key bên trong. Đó là bước quan sát tiếp theo.

### Bước B: tạo vùng tạm và bản sao

Trong cùng Bash:

```bash
lab_dir=$(mktemp -d /tmp/apt-keyring-lab.XXXXXX)
```

Nếu mktemp lỗi hoặc lab_dir rỗng, dừng trước mọi phép ghi.

Chuẩn bị:

```bash
lab_gnupg="$lab_dir/gnupg"
mkdir -m 700 -- "$lab_gnupg"

cp -- /usr/share/keyrings/ubuntu-archive-keyring.gpg \
  "$lab_dir/ubuntu-copy.gpg"

printf 'Vung bai: %s\nGnuPG home tam: %s\n' \
  "$lab_dir" "$lab_gnupg"
```

Homedir tạm này không phải ~/.gnupg. Không trỏ lab_gnupg vào keyring cá nhân.

### Bước C: đọc keyring từ file

```bash
gpg --no-options --homedir "$lab_gnupg" --batch \
  --show-keys --with-fingerprint --with-subkey-fingerprint \
  "$lab_dir/ubuntu-copy.gpg"
```

Ghi lại:

- Số primary key quan sát được.
- Full fingerprint của từng primary key cần phân biệt.
- Những signing subkey nếu có.
- Thông tin thời hạn và user ID.
- Tên file đang được đọc.

Không coi mọi key trong keyring đều là cùng một vai trò chỉ vì tên file có chữ archive.

Bài không đưa một fingerprint Ubuntu cố định để bạn chép như đáp án vĩnh viễn. Khi xác minh thật, dùng thông tin chính thức phù hợp thời điểm và vai trò key. Trong bài, mục tiêu là đọc đúng file và hiểu các định danh.

### Bước D: so sánh nội dung bản sao

```bash
sha256sum /usr/share/keyrings/ubuntu-archive-keyring.gpg \
  "$lab_dir/ubuntu-copy.gpg"
```

Ngay sau phép copy và khi file nguồn không đổi, hai checksum phải khớp. Điều này xác nhận hai file có cùng nội dung ở lần đọc, không tạo thêm một chuỗi trust độc lập cho nội dung ấy.

Nếu chúng khác, xác định file nào đã thay đổi hoặc phép copy có vấn đề trước khi tiếp tục suy luận.

### Bước E: xem định dạng có cấu trúc

```bash
gpg --no-options --homedir "$lab_gnupg" --batch \
  --with-colons --show-keys --with-fingerprint \
  --with-subkey-fingerprint "$lab_dir/ubuntu-copy.gpg"
```

Nhận biết các bản ghi pub, sub và fpr theo định dạng công cụ. Không cần viết parser cho bài; chỉ cần giải thích vì sao có thể có nhiều dòng fingerprint.

Nếu sau này tự động hóa, đọc đặc tả --with-colons và phân biệt record theo ngữ cảnh, không giả định fpr luôn là dòng duy nhất.

### Bước F: soạn một source bị tắt

```bash
cat > "$lab_dir/lab.sources" <<EOF
Enabled: no
Types: deb
URIs: https://packages.example.invalid/ubuntu
Suites: lab
Components: main
Signed-By: $lab_dir/ubuntu-copy.gpg
EOF
```

Đây là **bản mẫu cấu trúc**, không phải một repository thật và không phải quyết định tin domain giả bằng Ubuntu key. Nó còn nằm ngoài /etc/apt và bị disabled.

Đọc lại:

```bash
sed -n '1,100p' "$lab_dir/lab.sources"
```

Giải thích:

1. Signed-By trỏ file nào?
2. File chứa bao nhiêu key theo phần đã xem?
3. Nếu không có fingerprint selector, vì sao phải biết toàn bộ tập key trong file?
4. Enabled:no và vị trí thư mục tạm giúp phân biệt bản nháp với nguồn active như thế nào?
5. Vì sao chưa thể nói domain giả đã được xác thực?

Không chép mẫu vào sources.list.d và không bật nó. Bài không có repository thật để kiểm tra metadata.

### Bước G: dọn vùng bài đã xác nhận

Kiểm tra các đường dẫn vẫn là vùng mktemp vừa tạo:

```bash
printf 'Se don vung bai: %s\n' "$lab_dir"
ls -la -- "$lab_dir"
```

GnuPG có thể đã tạo file phụ trong home tạm. Sau khi xác nhận đó chỉ là home tạm của bài, dùng kiểm tra đường dẫn trước khi dọn phần đó:

```bash
case "$lab_dir" in
    /tmp/apt-keyring-lab.??????)
        if [ "$lab_gnupg" = "$lab_dir/gnupg" ]; then
            rm -r -- "$lab_gnupg"
        else
            printf 'Duong dan GnuPG home khong dung bai\n' >&2
        fi
        ;;
    *)
        printf 'Can doi chieu lai thu muc bai; chua don GnuPG home\n' >&2
        ;;
esac
```

Chỉ sau khi bước kiểm tra/dọn đạt yêu cầu, gỡ hai tệp bạn đã tạo:

```bash
rm -- "$lab_dir/ubuntu-copy.gpg" "$lab_dir/lab.sources"
rmdir -- "$lab_dir"
unset lab_dir lab_gnupg
```

Không đổi biến sang home thật hoặc dùng đường dẫn ~/.gnupg trong cleanup. Nếu thư mục còn nội dung ngoài dự kiến, xem rõ trước khi xử lý.

## 17. Tình huống tự giải

Các tình huống dưới đây độc lập. Các nhãn A/B/K mô tả key có full fingerprint riêng, không phải ký tự fingerprint thật.

### A. File tải thành công nhưng fingerprint khác

Dữ kiện:

- Tài liệu đã được xác minh công bố fingerprint A.
- File vừa tải có tên đúng và đọc được bằng GnuPG.
- Primary key trong file có fingerprint B.
- User ID trong file có cùng tên vendor.
- Chưa thêm file vào APT.

**Đề bài**

1. Tên vendor giống có đủ không?
2. Dearmor file rồi cài có giải quyết sai lệch không?
3. Bước tiếp theo nên làm gì?
4. Có cần mở rộng global trust để xem update có chạy không?

**Tự đối chiếu**

1. Không.
2. Không. Chuyển format không đổi danh tính key B thành A.
3. Dừng triển khai, xác minh URL, file nhận được và thông báo chính thức về thay key nếu có; giải thích được sai lệch trước khi dùng.
4. Không.

### B. Key đúng nằm trong file nhưng Signed-By trỏ file khác

Dữ kiện:

```text
/etc/apt/keyrings/vendor-new.asc chứa key B đã xác minh.
Source vẫn có:
    Signed-By: /etc/apt/keyrings/vendor-old.asc
Metadata hiện được ký bằng B.
```

**Đề bài**

1. Chép vendor-new.asc vào thư mục keyrings có tự làm source dùng nó không?
2. Cần đối chiếu và sửa những gì?
3. Nếu còn entry trùng trỏ old.asc, có thể chỉ sửa một entry là đủ không?

**Tự đối chiếu**

1. Không.
2. Đối chiếu source thực tế và kế hoạch chuyển key, cập nhật tham chiếu nhất quán, kiểm tra file/quyền và update.
3. Chưa chắc. Entry trùng có thể tạo mâu thuẫn; phải kiểm kê toàn bộ phạm vi cùng nguồn.

### C. Nhiều key trong một keyring

Dữ kiện:

- Signed-By trỏ vendor.gpg.
- File có primary key A và K.
- Chỉ A đã được quy trình xác minh cho archive này.
- Không có fingerprint selector.
- K không được ghi nhận là key chuyển tiếp hợp lệ.

**Đề bài**

1. Tên vendor.gpg có đủ giới hạn thành A không?
2. Cần quyết định gì về tập key?
3. Thêm một fingerprint selector có tự chứng minh file đầu vào đáng tin không?
4. Vì sao không chọn “file nhiều key hơn thì dễ update hơn”?

**Tự đối chiếu**

1. Không.
2. Chuẩn bị đúng tập key hoặc selector theo yêu cầu đã xác minh; làm rõ vì sao K có mặt trước khi triển khai.
3. Không. Selector giới hạn lựa chọn theo cấu hình nhưng không thay bước xác minh danh tính và nguồn của A.
4. Mỗi key được chấp nhận mở rộng tập signer có thể xác thực nguồn; đó là quyết định trust, không chỉ tiện lợi.

### D. Public key gia hạn nhưng cùng fingerprint

Dữ kiện:

- Vendor công bố bản public key cập nhật qua kênh đã xác minh.
- Primary fingerprint vẫn là A.
- Bản file cũ tại máy thiếu metadata gia hạn mới.
- Thời gian hệ thống đã xác nhận đúng.
- Source vẫn cần key A theo kế hoạch.

**Đề bài**

1. Có bắt buộc tìm một primary fingerprint mới không?
2. Chỉ so fingerprint giống nhau đã đủ bỏ qua kiểm tra provenance chưa?
3. Sau khi cập nhật file đúng, cần kiểm chứng gì?
4. Có nên tự sửa thời hạn public key ở client?

**Tự đối chiếu**

1. Không theo dữ kiện; cập nhật chứng thực/thời hạn có thể giữ primary key.
2. Không. Cần biết nội dung cập nhật được cung cấp hợp lệ và đúng phạm vi.
3. Tập key/thông tin cập nhật, quyền đọc, source mapping và metadata hiện tại qua xác thực.
4. Không.

### E. Lỗi chữ ký và cache cũ

Dữ kiện:

- Update của vendor source lỗi xác thực.
- Những nguồn khác update thành công.
- Apt search vẫn thấy package vendor từ cache cũ.
- Chưa có bằng chứng metadata vendor mới đã được chấp nhận.

**Đề bài**

1. Search có kết quả có chứng minh key mới dùng được không?
2. Có thể kết luận toàn bộ update thành công không?
3. Cần ghi nhận phạm vi dữ liệu nào?
4. Có nên dùng Trusted:yes để tiếp tục nhanh?

**Tự đối chiếu**

1. Không.
2. Không.
3. Nguồn nào thành công, nguồn nào lỗi và metadata vendor đang được dùng có thể cũ đến đâu.
4. Không như cách che lỗi; phải giải quyết đúng chữ ký/key/source theo nguyên nhân.

### F. Key riêng nhưng package thay nhiều thành phần

Dữ kiện:

- Vendor source có Signed-By đúng key đã xác minh.
- Metadata qua xác thực.
- Mô phỏng cài một ứng dụng đề xuất nâng nhiều package trùng tên với Ubuntu archive.
- Các thay đổi vượt yêu cầu ban đầu.

**Đề bài**

1. Signed-By có ngăn vendor cung cấp những package đó không?
2. Xác thực thành công có nghĩa chấp nhận mọi kế hoạch solver không?
3. Cần xem những dữ kiện nào trước khi cài?
4. Pinning có cùng vai trò với keyring không?

**Tự đối chiếu**

1. Không. Signed-By giới hạn signer của nguồn, không tự là allowlist tên package.
2. Không.
3. Policy, version/source của từng package bị tác động, dependency, compatibility và mục tiêu triển khai.
4. Không. Pinning liên quan chọn version/policy, keyring liên quan xác thực nguồn.

## 18. Hồ sơ quản lý key có thể đối chiếu

Một bản ghi ngắn:

```text
Repository và phạm vi URI/suite:
Chủ thể quản lý:
Nguồn công bố public key:
Kênh đối chiếu fingerprint:
Primary/subkey fingerprint liên quan:
Định dạng và tập key trong file:
Đường dẫn keyring hoặc source nhúng:
Source entries tham chiếu:
Ownership, quyền đọc và quyền ghi:
Thời hạn và kế hoạch chuyển key:
Bản sao trước thay đổi:
Kết quả update của đúng nguồn:
Policy/mô phỏng package liên quan:
Key global cũ còn được nguồn nào dùng:
Điều kiện gỡ key cũ:
Điểm chưa xác minh:
```

Không ghi private key hoặc secret dùng để ký archive vào hồ sơ client. Một máy tải package không cần giữ dữ liệu đó.

## 19. Những lỗi cần tránh

| Nhầm lẫn | Cách tiếp cận phù hợp |
|---|---|
| Download key thành công là đã xác minh vendor | Đối chiếu full fingerprint từ kênh tin cậy |
| Tên/email trên key đủ xác nhận | Xem định danh và provenance |
| Key ID ngắn trong lỗi đủ để import | Dùng nó làm manh mối, xác minh full key |
| Dearmor làm key đáng tin | Nó chỉ chuyển biểu diễn |
| Đổi .kbx thành .gpg là keyring hợp lệ | Export public key đúng định dạng |
| Chép vào /etc/apt/keyrings là trust tự bật | Kiểm tra source Signed-By thực tế |
| File chỉ root đọc được luôn phù hợp | Xem quyền của cơ chế APT và đường dẫn cha |
| Public key công khai nên ai cũng được sửa | Bảo vệ tính toàn vẹn và quyền ghi |
| GPG ownertrust cá nhân là APT trust | Phân biệt các kho và cấu hình đọc |
| Signed-By là allowlist package | Kiểm tra policy/solver riêng |
| Thêm mọi key cũ mới để hết lỗi | Giữ tập signer có phạm vi và vòng đời được xác minh |
| Xóa global key trước khi tìm nguồn dùng | Kiểm kê và chuyển từng nguồn |
| Tắt chữ ký sửa được lỗi key | Sửa đúng nguyên nhân, giữ xác thực |
| Gỡ key là gỡ phần mềm đã cài | Quản lý package và dữ liệu bằng kế hoạch riêng |

## 20. Tự kiểm tra kiến thức

1. APT dùng chữ ký và checksum qua những lớp metadata nào?
2. Vì sao client cần public key mà không cần private signing key?
3. Full fingerprint khác checksum của một file key ra sao?
4. Keyring riêng và Signed-By cùng giới hạn trust như thế nào?
5. Nếu một file có nhiều key, điều gì cần được kiểm tra thêm?
6. Vì sao GnuPG unknown không tự có nghĩa APT không thể xác thực archive?
7. Gia hạn cùng key khác đổi primary key ở điểm nào?
8. Metadata Valid-Until khác thời hạn key ra sao?
9. Sau khi đổi keyring, những mức bằng chứng nào cần được xác nhận?
10. Vì sao gỡ trust không hoàn tác những package đã cài?

Kỹ năng cốt lõi là nối **danh tính key đã xác minh, định dạng public key, phạm vi Signed-By và kết quả xác thực của đúng nguồn**. Khi những phần này rõ ràng, việc quản lý key trở thành một thay đổi có thể kiểm chứng thay vì một mẹo để làm thông báo lỗi biến mất.
