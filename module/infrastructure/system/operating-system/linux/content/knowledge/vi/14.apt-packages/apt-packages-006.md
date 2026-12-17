# Quản lý sources.list và nguồn phần mềm định dạng deb822

Nguồn phần mềm quyết định APT lấy metadata và package từ đâu. Một URI đúng nhưng suite sai có thể làm APT không tìm thấy kho; một cấu hình thêm trùng có thể tạo cảnh báo; một keyring tồn tại nhưng không đọc được có thể làm xác thực thất bại.

Trên Ubuntu, bạn có thể gặp cả định dạng một dòng trong tệp .list và định dạng deb822 trong tệp .sources. Cần hiểu nội dung thay vì chỉ tìm một tệp sources.list cố định rồi thêm mọi dòng vào đó.

Bài học dùng Ubuntu. Những cấu hình có noble là ví dụ dành cho Ubuntu 24.04 LTS để giải thích định dạng, không phải yêu cầu đổi suite của máy đang dùng. Các domain example.invalid là nguồn giả định không hoạt động. Phần thực hành soạn mẫu trong thư mục tạm, không tự thêm kho vào APT của hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định các vị trí nguồn APT đang dùng theo cấu hình thông dụng.
- Đọc URI, suite, component, type và architecture riêng biệt.
- Chuyển một dòng .list sang stanza deb822 tương đương.
- Bật/tắt đúng một nguồn mà không nhầm với gỡ package.
- Dùng Signed-By để giới hạn key xác thực cho nguồn.
- Tránh thêm trùng hoặc gộp các nguồn có phạm vi khác nhau.
- Phân biệt đổi nguồn, cập nhật chỉ mục và nâng cấp package.
- Xác nhận nguồn có hiệu lực bằng kết quả update, policy và mô phỏng.
- Chuẩn bị bản sao và phục hồi cấu hình đúng phạm vi.

## 1. Sources, chỉ mục và package là ba lớp

```text
Cấu hình nguồn
      |
      | apt update
      v
Metadata/chỉ mục cục bộ
      |
      | policy + solver + yêu cầu giao dịch
      v
Package được tải và cài/nâng cấp khi có thao tác tương ứng
```

Sửa một nguồn không tự nâng package đang cài. Update không tự đồng nghĩa upgrade. Tắt một nguồn không tự gỡ những package trước đó đã cài từ nguồn ấy.

### Mỗi nguồn mô tả một phạm vi kho

Các phần chính:

| Thành phần | Câu hỏi |
|---|---|
| Type | Lấy metadata binary package hay source package? |
| URI | Gốc kho nằm ở đâu? |
| Suite | Nhánh/phân phối/pocket nào trong cấu trúc kho? |
| Component | Những nhóm package nào trong suite? |
| Architectures | Tải metadata cho những kiến trúc nào? |
| Signed-By | Những key nào được dùng xác thực nguồn này? |
| Enabled | Stanza deb822 có tham gia cấu hình hay không? |

Đây là dữ liệu cho APT, không phải shell script. Tên suite hoặc biến trong một ví dụ không tự được shell thay khi APT đọc tệp.

### Kho không chỉ là một thư mục chứa .deb

Một archive APT thông thường có metadata phát hành, chữ ký và những chỉ mục package. APT dùng chúng để biết package/version, dependency và cách kiểm tra nội dung tải về.

Một URL tải một tệp .deb không tự là URI của một repository. Đừng lấy đường dẫn tải binary từ trình duyệt rồi đặt vào URIs như thể mọi site đều có cấu trúc APT.

## 2. Những vị trí cần kiểm tra trên Ubuntu

Cấu hình thông dụng gồm:

```text
/etc/apt/sources.list
/etc/apt/sources.list.d/*.list
/etc/apt/sources.list.d/*.sources
```

APT có thể được cấu hình đường dẫn khác. Nếu môi trường có thay đổi Dir::Etc hoặc được công cụ quản lý riêng, phải đọc đúng cấu hình có hiệu lực; đừng mặc định mọi máy đều giống cài đặt chuẩn.

### Ubuntu mới có thể dùng ubuntu.sources

Ubuntu 24.04 LTS đã chuyển cấu hình nguồn mặc định sang deb822 tại:

```text
/etc/apt/sources.list.d/ubuntu.sources
```

Máy nâng cấp, image tùy biến hoặc hệ thống được quản lý có thể vẫn có bố cục khác. Tệp sources.list ngắn hoặc không chứa các dòng archive không tự là lỗi nếu nguồn nằm trong .sources. Thay đổi mặc định này được ghi trong [Ubuntu 24.04 LTS release notes](https://documentation.ubuntu.com/release-notes/24.04/).

### Kiểm kê trước khi thêm

Các lệnh đọc:

```bash
ls -l /etc/apt/sources.list /etc/apt/sources.list.d
```

Nếu sources.list không tồn tại, ls có thể báo phần đó không có; tiếp tục kiểm tra những tệp thật trong sources.list.d, không tự tạo một sources.list mới chỉ để hết thông báo.

Sau khi chọn một tệp cụ thể có trên máy:

```bash
sed -n '1,220p' /etc/apt/sources.list.d/ubuntu.sources
```

Đọc những tệp .list và .sources liên quan, không chỉ tệp có tên quen thuộc. Đừng công bố nguyên nội dung nếu cấu hình dùng URL nội bộ hoặc thông tin xác thực.

Để xem đường dẫn APT được cấu hình, có thể hỏi:

```bash
apt-config dump
```

Tìm các mục Dir::Etc và các giá trị liên quan khi chẩn đoán. Không cần gửi toàn bộ dump cho người khác; cấu hình có thể chứa thông tin nội bộ.

### Đuôi tệp phải đúng định dạng

| Định dạng | Nơi/đuôi thông dụng |
|---|---|
| Một dòng truyền thống | sources.list hoặc tệp .list |
| Deb822 | Tệp .sources |

Đừng ghi một stanza deb822 vào tệp .list, hoặc đổi tên một tệp .list thành .sources mà giữ nguyên các dòng deb cũ.

Các tên tệp dưới sources.list.d cần tuân thủ quy tắc ký tự của APT. Một tệp có tên tùy ý hoặc đuôi không được nhận có thể bị bỏ qua.

Giữ bản sao ngoài vùng nguồn đang được APT đọc để việc kiểm kê rõ ràng, không phụ thuộc vào cách những đuôi backup bị bỏ qua.

## 3. Đọc một dòng sources.list

Ví dụ minh họa cho Ubuntu 24.04 LTS:

```text
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble main restricted
```

Tách theo vai trò:

| Đoạn | Ý nghĩa |
|---|---|
| deb | Metadata cho binary package |
| [signed-by=...] | Các tùy chọn trong ngoặc vuông |
| http://archive.ubuntu.com/ubuntu | URI gốc archive |
| noble | Suite trong ví dụ |
| main restricted | Hai component được chọn |

Đó là một dòng cấu hình, không phải một lệnh để gõ trực tiếp vào Bash.

### deb và deb-src

- Deb cho biết cần chỉ mục binary package.
- Deb-src cho biết cần chỉ mục source package.

Bật deb-src không tự tải toàn bộ source code hoặc build phần mềm. Nó cung cấp metadata cho những thao tác source/build phù hợp.

Không cần bật source package chỉ để cài một công cụ binary thông thường.

### Một dòng chỉ có một suite

Nếu muốn cùng URI cho noble và noble-updates trong định dạng này, dùng các dòng riêng:

```text
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble main restricted
deb [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] http://archive.ubuntu.com/ubuntu noble-updates main restricted
```

Không nối hai suite vào vị trí mà những token tiếp theo được hiểu là component.

### Dấu phẩy trong tùy chọn nhiều giá trị

Ví dụ cấu trúc:

```text
deb [arch=amd64,arm64 signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu noble main
```

Đây là nguồn giả định; không thêm nó vào hệ thống.

Trong lựa chọn arch của định dạng một dòng, nhiều giá trị dùng dấu phẩy. Components ở cuối vẫn được ngăn bằng khoảng trắng.

### Vô hiệu hóa một dòng

Đặt dấu # đầu dòng:

```text
# deb [signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu noble main
```

Comment một dòng không xóa package đã cài và không thay policy của những nguồn khác.

## 4. Đọc một stanza deb822

Ví dụ tương đương hai suite cùng phạm vi trong phần trước:

```deb822
Types: deb
URIs: http://archive.ubuntu.com/ubuntu
Suites: noble noble-updates
Components: main restricted
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Một stanza là một nhóm trường. Dòng trống phân cách hai stanza độc lập.

### Các trường chính

| Trường deb822 | Tương ứng/cách đọc |
|---|---|
| Types | deb, deb-src hoặc cả hai nếu cùng phạm vi |
| URIs | Một hoặc nhiều URI gốc |
| Suites | Một hoặc nhiều suite |
| Components | Các component được chọn |
| Architectures | Các kiến trúc cần metadata nếu giới hạn riêng |
| Signed-By | Keyring/key dùng cho xác thực |
| Enabled | no để tắt stanza; yes hoặc không đặt theo mặc định phù hợp để dùng |

Viết đúng tên trường. Một nhãn do bạn tự đặt không tự trở thành trường nguồn mà APT hiểu.

### Nhiều giá trị dùng khoảng trắng

Trong deb822:

```deb822
Architectures: amd64 arm64
Suites: noble noble-updates
Components: main restricted
```

Không dùng danh sách kiểu:

```text
Architectures: amd64,arm64
```

rồi kỳ vọng dấu phẩy được xử lý giống option arch của .list.

### Không phải YAML

Những trường nhìn có dấu hai chấm nhưng đây không phải YAML:

- Không thêm dấu gạch đầu dòng cho mỗi URI.
- Không tạo danh sách bằng dấu ngoặc vuông theo thói quen YAML.
- Không đặt giá trị trong dấu nháy chỉ vì đó là URL.
- Giữ cú pháp deb822 theo nguồn APT.

Với các trường thông thường trong bài, viết giá trị trực tiếp. Những trường nhiều dòng đặc biệt như key nhúng có quy tắc continuation riêng.

### Comment và Enabled

Comment dùng dòng bắt đầu bằng #. Đừng chèn ghi chú cuối một giá trị rồi giả định nó luôn bị bỏ qua như trong một dòng .list.

Để tắt toàn stanza rõ ràng:

```deb822
Enabled: no
Types: deb
URIs: https://packages.example.invalid/ubuntu
Suites: noble
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

Thứ tự các trường thông thường không phải một chuỗi lệnh thực thi. Enabled:no áp dụng cho stanza tương ứng, không chỉ cho dòng ngay sau nó.

Cú pháp hai định dạng và quy tắc nhiều giá trị được mô tả trong [sources.list(5)](https://manpages.debian.org/trixie/apt/sources.list.5.en.html).

## 5. URI, suite và component không thay thế nhau

### URI: gốc archive

Ví dụ:

```text
http://archive.ubuntu.com/ubuntu
```

Trong cấu trúc kho thông thường, APT dùng URI cùng suite để đi đến metadata trong cây archive. Đừng tự thêm một đoạn dists vào URI nếu hướng dẫn repository yêu cầu URI gốc.

Repository dạng flat có quy tắc khác. Khi suite là một đường dẫn chính xác kết thúc bằng slash, không dùng Components theo cùng cách archive phân cấp.

Không sửa một 404 bằng cách thêm/xóa những đoạn URL theo phỏng đoán; đối chiếu cấu trúc và hướng dẫn của nhà cung cấp.

### Suite: release và pocket

Trong ví dụ Ubuntu 24.04:

| Suite | Vai trò ban đầu cần hiểu |
|---|---|
| noble | Pocket phát hành gốc |
| noble-updates | Nhánh cập nhật thông thường |
| noble-security | Nhánh cập nhật bảo mật |
| noble-backports | Nhánh backports theo chính sách liên quan |
| noble-proposed | Khu vực phục vụ quá trình kiểm thử cập nhật |

Bảng không phải danh sách cần bật toàn bộ. Đặc biệt, không thêm proposed như một nguồn nâng cấp thông thường chỉ vì tên có vẻ mới hơn.

Nếu máy đang ở một release khác, không thay suite thành noble chỉ để khớp bài. Đổi suite là đổi tập package mà APT thấy, không phải một cách được bảo đảm để nâng cấp hoặc hạ cấp hệ điều hành.

### Component: phân nhóm trong suite

Ubuntu có những component như main, restricted, universe và multiverse.

Component là cách phân chia package trong archive; nó không phải tên mirror hoặc tên release. Mức hỗ trợ và điều kiện package còn phụ thuộc release/chính sách/dịch vụ liên quan, không thể chứng nhận từ một từ component duy nhất.

Đối chiếu thuật ngữ trong [Ubuntu package archive](https://ubuntu.com/project/docs/staging/package-archive/).

### Architecture: dữ liệu cho kiến trúc nào?

Đọc kiến trúc máy:

```bash
dpkg --print-architecture
dpkg --print-foreign-architectures
```

Đặt Architectures trong một nguồn giới hạn chỉ mục cần lấy cho nguồn đó. Nó không tự thêm foreign architecture vào dpkg và không biến binary cho arm64 thành binary chạy native trên amd64.

Không áp một mirror ví dụ cho mọi kiến trúc Ubuntu mà chưa xác nhận archive đó thực sự phục vụ kiến trúc đang dùng. Cấu hình image hoặc nền tảng có thể dùng URI khác, chẳng hạn archive dành cho ports.

## 6. Gộp stanza: hiểu các tổ hợp được tạo ra

Một stanza có nhiều URI và nhiều suite có thể yêu cầu những kết hợp giữa các giá trị này. Nó không ghép URI thứ nhất với suite thứ nhất theo vị trí như hai danh sách “zip”.

Ví dụ giả định:

```deb822
Types: deb
URIs: https://mirror-a.example.invalid/ubuntu https://mirror-b.example.invalid/ubuntu
Suites: lab lab-updates
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

Phạm vi URI–suite gồm:

```text
mirror-a + lab
mirror-a + lab-updates
mirror-b + lab
mirror-b + lab-updates
```

Nếu mỗi mirror chỉ có đúng một suite riêng, stanza trên không biểu diễn đúng ý định. Cần tách những nhóm có phạm vi khác nhau.

### Tách archive chính và security khi URI khác nhau

Ví dụ học tập cho Ubuntu 24.04, không phải cấu hình thay thế cho mọi máy:

```deb822
Types: deb
URIs: http://archive.ubuntu.com/ubuntu
Suites: noble noble-updates
Components: main universe
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg

Types: deb
URIs: http://security.ubuntu.com/ubuntu
Suites: noble-security
Components: main universe
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Tách stanza giúp giữ mapping rõ ràng. Ví dụ security pocket cùng trường Signed-By được Ubuntu trình bày trong [Security updates](https://documentation.ubuntu.com/security/security-updates/).

Không cần thêm nhiều URI để được “dự phòng tốt hơn” nếu chưa hiểu cách APT chọn nguồn, trạng thái mirror và phạm vi kho. Việc đó có thể tạo thêm tải và nhiều nguồn cần kiểm tra.

### Chỉ gộp khi các tùy chọn chung thật sự giống nhau

Xem:

- Cùng loại binary/source?
- Cùng tập component?
- Cùng giới hạn architecture?
- Cùng key xác thực và các tùy chọn kiểm tra?
- Cùng trạng thái enabled?
- Mỗi URI có phục vụ mọi suite được liệt kê không?

Một stanza ngắn hơn không tự tốt hơn nếu nó làm mất khả năng biểu diễn những khác biệt này.

## 7. Signed-By: nguồn này được xác thực bằng key nào?

Ví dụ:

```deb822
Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Trường này giới hạn những key/keyring phù hợp để xác thực metadata của nguồn theo quy tắc APT. Nó không phải chỉ định nơi tải package.

### Chuỗi kiểm tra khái quát

```text
Key được tin cho nguồn
        |
Xác thực metadata Release/InRelease
        |
Metadata chứa checksum của chỉ mục
        |
Chỉ mục chứa checksum của package
        |
APT kiểm tra nội dung tải theo chuỗi tương ứng
```

APT archive authentication không có nghĩa từng package đều đã được một hệ thống riêng đánh giá là không có lỗi hoặc mã độc. Bạn vẫn đang tin người quản lý archive và chuỗi phát hành đó.

### Keyring do package và keyring quản trị

Một cách phân vai thông dụng:

| Vị trí | Mục đích |
|---|---|
| `/usr/share/keyrings` | Keyring được các package quản lý |
| `/etc/apt/keyrings` | Keyring cục bộ do quản trị viên quản lý |

Tệp public key ASCII-armored thường dùng .asc; dữ liệu keyring dạng không armored dùng .gpg theo định dạng được APT hỗ trợ.

Đổi đuôi một tệp HTML hoặc một keybox không phù hợp thành .gpg không tự biến nó thành keyring hợp lệ.

Các nguồn Ubuntu mặc định thường đã có package keyring thích hợp. Không tải một key mới từ site bất kỳ để “sửa” archive key mặc định trước khi biết nguyên nhân.

### APT cần đọc được keyring

Keyring là public key, nhưng quyền đường dẫn vẫn ảnh hưởng việc đọc. User tải của APT như _apt phải có khả năng truy cập theo quy trình tương ứng.

Kiểm tra đường dẫn đã cấu hình:

```bash
ls -l /usr/share/keyrings/ubuntu-archive-keyring.gpg
namei -l /usr/share/keyrings/ubuntu-archive-keyring.gpg
```

Một file tồn tại nhưng nằm dưới thư mục không đi qua được vẫn có thể không dùng được.

Với key cục bộ mới được chuẩn bị từ nguồn đã xác minh, mode đọc công khai cho public key là cách bố trí thường gặp. Nó không có nghĩa phải cấp quyền ghi keyring cho mọi người.

### Đối chiếu danh tính key

Khi có GnuPG và một public key file cần xem:

```bash
gpg --show-keys --with-fingerprint /etc/apt/keyrings/lab-archive.asc
```

Đây là lệnh đọc tệp minh họa. Đường dẫn phải thật sự có và chứa key được chuẩn bị cho nguồn đang xét.

Fingerprint cần được đối chiếu với kênh chính thức đáng tin cậy của nhà cung cấp. Chỉ có một chuỗi fingerprint dài không tự chứng minh key đúng.

Không chọn một key dựa trên việc “import vào thì hết lỗi”. Key có thể cấp niềm tin cho package mà máy sẽ cài.

### HTTPS không thay chữ ký archive

HTTPS bảo vệ một phần đường truyền và xác thực máy chủ theo PKI; chữ ký archive là một tầng khác.

Một kho qua HTTPS vẫn có thể sai suite, sai key hoặc phát metadata không được APT chấp nhận. Không bỏ Signed-By hoặc xác thực archive chỉ vì URI bắt đầu bằng https.

### Không mở rộng trust để che lỗi

Những cách như Trusted:yes, tắt kiểm tra chữ ký hoặc thêm key vào trust chung để mọi nguồn chấp nhận không phải bước sửa mặc định.

Khi lỗi xác thực:

1. Đọc đúng URI/suite bị lỗi.
2. Xác định key được nguồn dùng hiện nay.
3. Xem Signed-By đang trỏ đến đâu.
4. Kiểm tra format và quyền đọc keyring.
5. Đối chiếu thay đổi key theo hướng dẫn nhà cung cấp.
6. Giữ chuỗi xác thực trong cấu hình mới.

Cơ chế và bố trí keyring được mô tả trong [apt-secure(8)](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html).

## 8. Chuyển từ .list sang .sources mà giữ nguyên ý nghĩa

Giả định có hai dòng đang active:

```text
deb [arch=amd64 signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu lab main extras
deb-src [arch=amd64 signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu lab main extras
```

Domain và suite là dữ liệu giả định.

Một stanza tương đương về các trường đang minh họa:

```deb822
Types: deb deb-src
URIs: https://packages.example.invalid/ubuntu
Suites: lab
Components: main extras
Architectures: amd64
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

### Bảng ánh xạ

| Một dòng | Deb822 |
|---|---|
| deb / deb-src | Types |
| URI sau option | URIs |
| Suite sau URI | Suites |
| Các component cuối dòng | Components |
| arch= | Architectures |
| signed-by= | Signed-By |
| Dòng comment vô hiệu hóa | Enabled:no cho stanza tương ứng |

Đây không phải mọi tùy chọn có thể có của APT. Khi có option khác, phải ánh xạ theo tài liệu, không bỏ đi vì mẫu bài chưa đề cập.

### Giữ nguyên cả những khác biệt và ý định tắt

Nếu một dòng deb-src cũ đang comment, đừng gộp nó vào Types:deb deb-src đang active rồi gọi đó là chuyển đổi “không đổi hành vi”.

Nếu các dòng có component hoặc architecture khác nhau, một stanza chung có thể mở rộng phạm vi. Khi không biểu diễn tương đương được, dùng stanza riêng.

Mục tiêu chuyển định dạng là:

```text
Cùng tập nguồn / cùng giới hạn / cùng trust / cùng trạng thái dùng
                nhưng
Cách biểu diễn rõ ràng bằng deb822
```

Chỉ sau khi đã hiểu mới quyết định những thay đổi chính sách khác, như bật thêm component hoặc source indexes.

### Không để cả bản cũ và bản mới cùng active ngoài ý định

APT đọc cả các tệp được nhận trong những vị trí cấu hình. Tạo .sources mới không tự thay thế dòng cùng repository ở sources.list hoặc .list cũ.

Trong một lần chuyển đổi:

1. Lưu bản sao và kiểm kê phạm vi cũ.
2. Soạn cấu hình mới nhưng giữ chưa active nếu cần.
3. So sánh các nguồn logic trước/sau.
4. Trong thời điểm quản trị phù hợp, vô hiệu hóa đúng phần cũ và bật đúng phần mới.
5. Update và kiểm tra kết quả.
6. Giữ khả năng phục hồi đúng phần đã thay.

Đừng xóa toàn bộ sources.list chỉ vì một phần nội dung được chuyển. Nó có thể còn nguồn khác chưa thuộc phạm vi thay đổi.

## 9. Phát hiện nguồn trùng và tùy chọn mâu thuẫn

Hai entry có thể khác tên tệp hoặc khác định dạng nhưng vẫn yêu cầu cùng một target chỉ mục.

Ví dụ:

```text
legacy.list:
    deb ... https://repo.example.invalid/ubuntu lab main

new.sources:
    Types: deb
    URIs: https://repo.example.invalid/ubuntu
    Suites: lab
    Components: main
```

Nếu cả hai active và cùng lựa chọn liên quan, APT có thể cảnh báo target được cấu hình nhiều lần.

### So sánh theo nội dung logic

Đừng chỉ tìm các dòng giống từng ký tự. Cần đối chiếu:

- Type.
- URI.
- Suite.
- Component.
- Architecture và những target được yêu cầu.
- Những tùy chọn xác thực/kiểm tra tương ứng.
- Enabled/comment.

Một stanza có nhiều suite/component có thể chỉ trùng một phần với một entry khác.

### Signed-By xung đột

Nếu cùng phạm vi nguồn được khai báo bằng các Signed-By không tương thích, APT có thể từ chối đọc nguồn với lỗi conflicting values.

Không sửa bằng cách xóa hết Signed-By để parser hết than phiền. Xác định entry nào thuộc nguồn được quản lý, key nào đúng và giữ một cấu hình nhất quán.

### Đổi tên tệp không đổi package priority theo ý bạn

Đặt tên 00-vendor.sources không tự biến mọi package từ nguồn đó thành candidate.

Thứ tự nguồn có thể liên quan lựa chọn instance khi cùng một version có ở nhiều nơi. Nhưng chọn version còn có priority/pinning và những quy tắc riêng.

Nếu cần kiểm soát phiên bản, xem apt-cache policy và cơ chế preferences. Không coi thứ tự tệp là một cách pin package.

### Bản sao nằm đâu?

Một cấu hình backup không nên vô tình trở thành nguồn active.

Giữ bản sao trong một thư mục backup rõ ràng ngoài sources.list.d giúp phân biệt:

```text
Cấu hình đang dùng
Bản nháp
Bản sao để phục hồi
```

Ba loại này có vòng đời khác nhau; đừng đặt tất cả dưới những tên .list/.sources được APT đọc.

## 10. Bật và tắt nguồn có những hệ quả gì?

### Tắt một stanza

Deb822:

```deb822
Enabled: no
Types: deb
URIs: https://packages.example.invalid/ubuntu
Suites: lab
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

Với định dạng một dòng, comment đúng dòng tương ứng.

Sau đó, khi cập nhật dữ liệu phù hợp, APT dùng tập nguồn mới. Đừng suy mọi cache đang giữ hoặc mọi đầu ra query lập tức thay như một giao dịch nguyên tử ngay lúc bạn lưu tệp.

### Package đã cài vẫn có thể còn

Tắt nguồn không:

- Gỡ package.
- Hoàn tác các version đã nâng.
- Xóa cấu hình ứng dụng.
- Bảo đảm package đó còn nhận cập nhật qua một nguồn khác.

Nếu đang bỏ kho bên thứ ba, cần xem những package nào hiện chỉ có version từ kho đó và kế hoạch duy trì tiếp theo.

Một source file bị xóa không phải rollback toàn bộ package transaction.

### Bật lại không tự cài phiên bản từ kho

Bật nguồn làm nó có thể tham gia metadata/policy sau update. Install/upgrade vẫn là bước khác.

Tuy vậy, nguồn mới có thể thay đổi candidate cho nhiều package nếu tên/version/policy chồng lên nguồn cũ. Vì vậy phải xem policy và mô phỏng trước một giao dịch lớn.

### Nguồn do công cụ quản lý

Một số tệp được tạo bởi installer, cloud-init, Ubuntu Pro client, phần mềm cấu hình hoặc package của nhà cung cấp.

Nếu header nói tệp được quản lý, xác định nguồn cấu hình chính. Sửa trực tiếp có thể bị ghi đè ở lần chạy quản lý tiếp theo.

Không xóa các nguồn được quản lý chỉ để giảm số tệp trước khi hiểu vòng đời và mục đích.

## 11. Quy trình thay đổi một tệp nguồn thật

Phần này mô tả thao tác quản trị khi bạn đã có mục tiêu rõ và được phép thay đổi. Bài thực hành sau đó không yêu cầu thực hiện trên nguồn thật.

### Bước 1: xác định môi trường và phạm vi

```bash
cat /etc/os-release
dpkg --print-architecture
apt --version
```

Xem suite phù hợp nguồn đang cấu hình. Trên hệ dẫn xuất, tên riêng của hệ điều hành và Ubuntu base có thể khác; đối chiếu tài liệu của hệ đó.

Không đặt chuỗi `$VERSION_CODENAME` thô vào Suites rồi kỳ vọng APT đọc như shell. Nếu dùng công cụ sinh tệp, phải biết giá trị được thay ở lúc nào.

### Bước 2: ghi lại hiện trạng

Với một package liên quan:

```bash
apt-cache policy apt
```

Thay package nếu mục tiêu là một ứng dụng khác. Ghi candidate và những nguồn/version có ý nghĩa trước thay đổi.

Kiểm kê đúng các tệp sẽ sửa và những entry có thể chồng lặp.

### Bước 3: sao lưu đúng tệp

Ví dụ này giả định ubuntu.sources là một tệp thường có sẵn tại đường dẫn thông dụng:

```bash
source_file='/etc/apt/sources.list.d/ubuntu.sources'
```

Chỉ tiếp tục sau khi đã xác nhận source_file đúng tệp thật, nội dung và ownership được hiểu.

Tạo vùng backup và sao chép:

```bash
backup_dir=$(sudo mktemp -d /var/backups/apt-sources.XXXXXX)
sudo cp -a -- "$source_file" "$backup_dir/ubuntu.sources"
printf 'Ban sao: %s\n' "$backup_dir/ubuntu.sources"
```

Nếu mktemp hoặc cp lỗi, dừng trước khi chỉnh. Với tệp có tên khác, chọn tên backup phù hợp, không dùng lệnh ví dụ sai phạm vi.

Khi sửa nhiều tệp để chuyển định dạng, backup và ghi rõ từng tệp cùng trạng thái enabled cũ; một bản sao đơn không bao phủ toàn bộ thay đổi.

### Bước 4: sửa bằng phạm vi nhỏ

```bash
sudoedit "$source_file"
```

Chỉ thay những trường phục vụ mục tiêu:

- Đổi mirror thì giữ suite/component/trust nếu không có lý do đổi.
- Bật component thì xác nhận component tồn tại trong các suite đó.
- Chuyển định dạng thì giữ tập nguồn logic.
- Tắt vendor source thì giữ lại thông tin cần phục hồi.

Không thực hiện một phép thay chuỗi codename toàn thư mục để giả lập nâng cấp release.

### Bước 5: đọc lại rồi update

Đọc lại nội dung đúng tệp trước khi tải:

```bash
sudo sed -n '1,220p' "$source_file"
```

Sau đó:

```bash
sudo apt update
```

Đọc toàn bộ lỗi/cảnh báo. Trong tự động hóa cần coi cả lỗi transient là thất bại, những bản apt-get hỗ trợ có tùy chọn:

```bash
sudo apt-get --error-on=any update
```

Kiểm tra manual của phiên bản tại máy nếu tùy chọn không được nhận. Đừng chỉ dựa vào việc terminal in một dòng cuối có vẻ bình thường.

### Bước 6: kiểm chứng phạm vi mới

```bash
apt-cache policy
apt-cache policy apt
apt-get --simulate install apt
```

Thay package cụ thể theo mục tiêu thay đổi. Ba câu hỏi:

1. Metadata đúng nguồn/suite mong đợi đã dùng được chưa?
2. Candidate có đổi theo ý định không?
3. Giao dịch dự kiến có những nâng/gỡ ngoài phạm vi không?

Update thành công không tự chứng minh bản package mới sẽ phù hợp ứng dụng.

### Bước 7: phục hồi đúng cấu hình nếu cần

Nếu mục tiêu không đạt và cần trở lại tệp đã lưu, trong đúng ví dụ một tệp:

```bash
sudo cp -a -- "$backup_dir/ubuntu.sources" "$source_file"
sudo apt update
```

Đọc lại kết quả và policy.

Nếu đã tạo thêm .sources mới trong quá trình migration, khôi phục tệp cũ mà để bản mới vẫn active chưa phải phục hồi hoàn chỉnh. Phải đưa từng nguồn trong phạm vi thay đổi về đúng trạng thái.

Nếu đã thực hiện install/upgrade, rollback source không tự downgrade hay gỡ những package đã đổi; đó là một kế hoạch riêng cần phân tích dependency và dữ liệu.

## 12. Chẩn đoán lỗi theo lớp

| Thông báo hoặc hiện tượng | Cần kiểm tra trước |
|---|---|
| Tệp bị bỏ qua | Đuôi .list/.sources, tên tệp và đường dẫn APT đang đọc |
| Malformed entry hoặc stanza lỗi | Đúng định dạng, tên trường, dấu phân cách và dòng trống chưa? |
| Target configured multiple times | Những entry nào cùng yêu cầu một phần chỉ mục? |
| Conflicting values for Signed-By | Có cùng nguồn được khai báo bằng các trust option khác nhau không? |
| 404 hoặc không có Release file | URI gốc, suite và cấu trúc archive có đúng không? |
| Không xác thực được chữ ký | Key đúng chưa, Signed-By trỏ đúng file và quyền đọc chưa? |
| Lỗi TLS/chứng chỉ | Đồng hồ, CA, proxy và endpoint có đúng không? |
| Timeout/DNS | Đường mạng, phân giải tên và proxy có vấn đề gì? |
| Hash sum mismatch | Mirror đang đồng bộ, proxy/cache hoặc nội dung tải có bất nhất không? |
| Update một phần thất bại nhưng search vẫn có kết quả | Đang đọc cache cũ của nguồn nào? |
| Update thành công nhưng không có package | Type, component, architecture và package cụ thể có được nguồn đó cung cấp không? |

### Không có Release file không chỉ có một nguyên nhân

Có thể sai suite hoặc URI; cũng có thể kho đã thay cấu trúc hoặc bản phát hành đã được chuyển khỏi mirror thông thường.

Xác nhận release, vòng đời và hướng dẫn archive hiện tại. Không tự đổi sang suite của một bản Ubuntu khác để lấy một Release file bất kỳ.

Một kho không phục vụ suite mà bạn chọn không được sửa bằng cách tắt yêu cầu xác thực metadata.

### Lỗi keyring cần đọc đúng nguồn

Cùng máy có nhiều repository, mỗi repository có thể có key riêng. Lỗi ở vendor A không tự là lỗi ubuntu-archive-keyring.

Truy ngược:

```text
URI + suite bị lỗi
        |
Entry và tệp cấu hình tương ứng
        |
Signed-By được dùng
        |
Key/fingerprint/format/quyền truy cập
        |
Thông tin phát hành và luân chuyển key của nhà cung cấp
```

Đừng import mọi key tìm thấy trên mạng vào trust chung. Phải biết key đại diện cho archive nào.

### Update lỗi một nguồn không làm mọi dữ liệu biến mất

APT có thể còn dữ liệu cũ hoặc dữ liệu của những nguồn tải thành công. Vì thế:

```text
Có kết quả apt search
        không đủ chứng minh
mọi nguồn vừa update thành công
```

Khi điều tra, ghi cả kết quả tải và độ mới của cache. Không chỉ xem candidate rồi coi nguồn đang khỏe.

### Xử lý khóa package manager là một vấn đề riêng

Nếu update không lấy được lock, xác định tác vụ APT/dpkg khác đang chạy. Không xóa lock file như một bước sửa sources.

Lock hiện diện và đang được một tiến trình giữ là cơ chế điều phối, không phải bằng chứng cấu hình URI sai.

Bài tập trung nguồn; chỉ tiếp tục cập nhật khi các tác vụ package manager được điều phối phù hợp.

## 13. Thực hành chuyển định dạng trong thư mục tạm

Mục tiêu là đọc và chuyển tương đương các trường mà không kích hoạt một kho bên ngoài.

Bài dùng nguồn giả:

```text
https://packages.example.invalid/ubuntu
```

Domain này không phải kho hoạt động. Không chép những tệp thực hành vào /etc/apt và không chạy update để thử tải từ chúng.

### Bước A: tạo vùng riêng

Trong Bash:

```bash
lab_dir=$(mktemp -d /tmp/apt-sources-lab.XXXXXX)
```

Nếu mktemp lỗi hoặc lab_dir rỗng, dừng trước khi ghi.

Xem đúng đường dẫn mới:

```bash
printf 'Thu muc thuc hanh: %s\n' "$lab_dir"
```

### Bước B: tạo mẫu .list đang bị tắt

```bash
cat > "$lab_dir/original.list" <<'EOF'
# deb [arch=amd64 signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu lab main extras
# deb [arch=amd64 signed-by=/etc/apt/keyrings/lab-archive.asc] https://packages.example.invalid/ubuntu lab-updates main extras
EOF
```

Cả hai dòng được comment. Ngoài việc nằm ngoài đường dẫn APT thông thường, chúng còn biểu diễn trạng thái disabled của ví dụ.

Đọc lại:

```bash
sed -n '1,80p' "$lab_dir/original.list"
```

Điền các giá trị vào bảng:

| Trường cần chuyển | Giá trị từ mẫu |
|---|---|
| Type | deb |
| URI | Domain giả đã cho |
| Suites | lab và lab-updates |
| Components | main và extras |
| Architecture | amd64 |
| Keyring | Đường dẫn lab-archive.asc |
| Enabled | Không |

Không cần tạo keyring giả hoặc thêm một foreign architecture để đọc cấu trúc.

### Bước C: viết deb822 tương đương

```bash
cat > "$lab_dir/converted.sources" <<'EOF'
Enabled: no
Types: deb
URIs: https://packages.example.invalid/ubuntu
Suites: lab lab-updates
Components: main extras
Architectures: amd64
Signed-By: /etc/apt/keyrings/lab-archive.asc
EOF
```

Hai dòng cũ có mọi tùy chọn còn lại giống nhau, nên có thể dùng một stanza với hai suite.

Kiểm tra bằng mắt:

```bash
sed -n '1,100p' "$lab_dir/converted.sources"
```

Cần giải thích được:

1. Vì sao có hai Suites nhưng một URI?
2. Vì sao Components dùng khoảng trắng?
3. Vì sao không dùng arch= trong stanza?
4. Vì sao Enabled:no giữ ý định của hai dòng comment?
5. Vì sao Signed-By phải được giữ khi chuyển định dạng?
6. Vì sao tệp không có hiệu lực với APT chỉ vì đuôi là .sources?

Câu cuối: vị trí tệp cũng quan trọng. APT không tự quét mọi thư mục tạm trên hệ thống để lấy .sources.

Bài này kiểm tra cách đọc và ánh xạ trường, không tuyên bố đã kiểm tra được endpoint, chữ ký hoặc khả năng tải. Một bản cấu hình trên giấy đúng vẫn phải qua quy trình update/policy trên nguồn thật được xác minh khi triển khai.

### Bước D: thử nhận ra một phép gộp sai

Xét mẫu riêng:

```deb822
Enabled: no
Types: deb
URIs: https://archive-a.example.invalid/repo https://security-b.example.invalid/repo
Suites: lab lab-security
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

Giả định archive-a chỉ có lab, security-b chỉ có lab-security.

**Đề bài:** vì sao stanza này không tương đương hai cặp riêng? Hãy viết hai stanza, giữ disabled.

**Tự đối chiếu:**

```deb822
Enabled: no
Types: deb
URIs: https://archive-a.example.invalid/repo
Suites: lab
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc

Enabled: no
Types: deb
URIs: https://security-b.example.invalid/repo
Suites: lab-security
Components: main
Signed-By: /etc/apt/keyrings/lab-archive.asc
```

Mỗi stanza chỉ yêu cầu cặp URI–suite đúng giả định. Dòng trống giữ hai nhóm riêng.

### Bước E: dọn đúng tệp bài

Sau khi đối chiếu đường dẫn:

```bash
rm -- "$lab_dir/original.list" "$lab_dir/converted.sources"
rmdir -- "$lab_dir"
unset lab_dir
```

Không có nguồn thật hoặc keyring hệ thống nào được tạo trong bài. Không chạy autoremove/clean như phần cleanup của một bài soạn tệp nguồn.

Nếu bạn tự tạo thêm tệp trong thư mục, xem rõ chúng trước khi dọn; không mở rộng thành xóa một cây đường dẫn chưa xác minh.

## 14. Tình huống tự giải

Các tình huống dưới đây độc lập. Không dùng domain giả làm nguồn APT thật.

### A. Hai định dạng cùng khai báo một nguồn

Dữ kiện:

```text
legacy.list đang active:
deb [signed-by=/etc/apt/keyrings/vendor.asc] https://repo.example.invalid/ubuntu lab main

vendor.sources đang active:
Types: deb
URIs: https://repo.example.invalid/ubuntu
Suites: lab
Components: main
Signed-By: /etc/apt/keyrings/vendor.asc
```

Hai entry có cùng những lựa chọn khác trong tình huống.

**Đề bài**

1. Tạo .sources có tự thay thế .list không?
2. Vì sao có thể có cảnh báo target cấu hình nhiều lần?
3. Cần làm gì trong một migration có chủ đích?
4. Có nên xóa toàn bộ sources.list.d để hết trùng không?

**Tự đối chiếu**

1. Không.
2. Cả hai cùng yêu cầu cùng chỉ mục logic.
3. Xác định bản quản lý chính, giữ backup, vô hiệu hóa đúng phần cũ và chỉ để cấu hình mới có hiệu lực theo mục tiêu, rồi update/đối chiếu.
4. Không. Những nguồn không thuộc migration phải được kiểm kê và quản lý theo phạm vi riêng.

### B. Chuyển định dạng làm mất ý định tắt source code

Dữ kiện:

```text
deb ... URI lab main
# deb-src ... URI lab main
```

Trong tình huống, cả hai cùng key và option khác; dòng deb-src đang bị tắt.

Người vận hành chuyển thành:

```deb822
Types: deb deb-src
URIs: https://repo.example.invalid/ubuntu
Suites: lab
Components: main
Signed-By: /etc/apt/keyrings/vendor.asc
```

**Đề bài**

1. Có giữ nguyên hành vi không?
2. Phạm vi nào đã được bật thêm?
3. Nếu muốn chỉ chuyển biểu diễn, cần giữ những Types nào active?
4. Deb-src tự build và cài phần mềm không?

**Tự đối chiếu**

1. Không.
2. Metadata source package được bật thêm so với nguồn binary active cũ.
3. Types:deb cho phần đang active; nếu muốn lưu mô tả source bị tắt, dùng một stanza riêng disabled theo thiết kế.
4. Không. Nó cung cấp chỉ mục cho những thao tác source/build về sau.

### C. Signed-By khác nhau cho cùng nguồn

Dữ kiện:

- Hai tệp active cùng khai báo URI và suite tương ứng.
- Một tệp dùng vendor-old.asc.
- Tệp kia dùng vendor-current.asc.
- APT báo conflicting values for Signed-By.
- Chưa xác định key nào được nhà cung cấp hiện dùng.

**Đề bài**

1. Xóa trường Signed-By ở cả hai có phải bước chẩn đoán đủ không?
2. Cần xác minh những gì?
3. Nếu vendor đã đổi key, cần sửa ở đâu?
4. Import thêm tất cả key vào trust chung có giải quyết đúng việc khai báo trùng không?

**Tự đối chiếu**

1. Không. Nó bỏ đi giới hạn trust mà chưa xác định cấu hình đúng.
2. Entry quản lý chính, key/fingerprint hiện tại từ nguồn đáng tin, format/quyền của keyring và phạm vi repository.
3. Cập nhật nguồn/keyring theo quy trình của nhà cung cấp và giữ cấu hình nhất quán cho nguồn đó.
4. Không. Vẫn phải xử lý entry mâu thuẫn và không nên mở trust rộng hơn chỉ để che lỗi.

### D. Suite của ví dụ không khớp máy

Dữ kiện:

- Máy đang chạy một Ubuntu release có codename khác noble.
- Người học chép mẫu noble vào nguồn hệ thống.
- Update tải được metadata của noble.
- Chưa cài hoặc nâng package.

**Đề bài**

1. Update tải được có chứng minh cấu hình phù hợp máy không?
2. Đây có phải quy trình nâng/hạ release được kiểm chứng không?
3. Cần phục hồi và xác minh thế nào?
4. Nếu chưa có giao dịch package, việc sửa nguồn có cùng mức hậu quả với khi đã nâng nhiều package không?

**Tự đối chiếu**

1. Không. Endpoint tồn tại không xác nhận tính tương thích release.
2. Không.
3. Đưa đúng những entry đã đổi về suite phù hợp/bản sao đã kiểm chứng, update lại, rồi xem policy và kế hoạch trước thay đổi tiếp.
4. Không. Nếu chưa cài/nâng, thường chưa có thay đổi package từ nguồn sai; vẫn cần xác nhận thực tế. Khi đã có giao dịch, rollback source không tự hoàn tác package.

### E. Keyring có nhưng APT không dùng được

Dữ kiện:

- Signed-By trỏ đúng tệp public key về tên.
- Tệp nằm trong một thư mục chỉ một tài khoản cá nhân đi qua được.
- Manager tải APT không truy cập được đường dẫn theo yêu cầu.
- Update không xác thực được nguồn.

**Đề bài**

1. Chỉ ls thấy file có đủ không?
2. Cần xem những quyền nào?
3. Public key cần được bảo vệ điều gì?
4. Có cần cho mọi người quyền ghi key để APT dùng được không?

**Tự đối chiếu**

1. Không.
2. Quyền đi qua các thư mục cha và đọc keyring của chủ thể cần truy cập, cùng format/nội dung key.
3. Tính toàn vẹn và nguồn gốc; đây là key công khai, không phải secret key dùng để ký archive.
4. Không. Khả năng đọc không đòi quyền sửa.

### F. Nguồn tắt nhưng ứng dụng vẫn chạy

Dữ kiện:

- Package lab-app đã được cài.
- Vendor source bị đặt Enabled:no.
- Chưa thực hiện remove/purge hay thay package.
- Binary và service vẫn đang ở máy.

**Đề bài**

1. Đây có mâu thuẫn với việc nguồn đã tắt không?
2. Những cập nhật tương lai có được bảo đảm còn đến từ vendor không?
3. Nếu cần gỡ ứng dụng, phải xem thêm gì?
4. Khôi phục nguồn có tự downgrade package không?

**Tự đối chiếu**

1. Không. Tắt nguồn khác gỡ package.
2. Không từ nguồn đã tắt; cần xem những nguồn còn lại và policy.
3. Metadata, dependency, dữ liệu ứng dụng và kế hoạch removal phù hợp; source file không làm thay bước đó.
4. Không. Chọn version và thực hiện giao dịch là một cơ chế riêng.

## 15. Những lỗi diễn giải thường gặp

| Lỗi | Cách tiếp cận phù hợp |
|---|---|
| Chỉ kiểm tra sources.list | Kiểm kê cả .list và .sources trong đường dẫn có hiệu lực |
| Đổi đuôi .list thành .sources là đã chuyển | Chuyển cú pháp thành các trường deb822 |
| Dùng dấu phẩy cho mọi danh sách deb822 | Dùng khoảng trắng theo field nhiều giá trị |
| Gộp URI và suite theo vị trí | Xem toàn bộ các tổ hợp nguồn được tạo |
| Copy codename từ bài vào máy khác | Giữ đúng release/base theo môi trường thật |
| Tạo .sources mới tự ghi đè nguồn cũ | APT có thể đọc cả hai; xử lý trùng có chủ đích |
| Keyring tồn tại nghĩa APT đọc được | Xem nội dung, format và quyền toàn đường dẫn |
| HTTPS thay cho archive authentication | Giữ hai tầng kiểm tra riêng |
| Signed-By chứng minh mọi package an toàn | Nó xác định trust xác thực, không đánh giá mọi hành vi package |
| Tắt nguồn là gỡ phần mềm | Xem package state và giao dịch riêng |
| Sửa source rồi search có kết quả nghĩa update mới hoàn chỉnh | Kiểm tra lỗi tải, độ mới metadata và policy |
| Đổi mirror kèm đổi suite không cần ghi nhận | Tách mục tiêu mirror khỏi thay tập package |
| Tệp tên 00-... tự có priority cao nhất | Dùng policy/preferences để hiểu chọn version |
| Bỏ lỗi chữ ký để sửa 404 hoặc thiếu suite | Xác định đúng tầng endpoint, metadata và trust |
| Phục hồi source tự hoàn tác upgrade | Package và dữ liệu đã đổi cần kế hoạch riêng |

## 16. Phiếu quản lý một thay đổi nguồn

Ghi đủ để một người khác hiểu và phục hồi được phạm vi:

```text
Host/release/architecture:
APT version và đường dẫn cấu hình có hiệu lực:
Nguồn do ai/công cụ nào quản lý:
Tệp và stanza/dòng được sửa:
Mục tiêu thay đổi:
URI, suite, component, type trước/sau:
Architecture và Signed-By trước/sau:
Trạng thái enabled trước/sau:
Bản sao đã lưu:
Những entry trùng đã đối chiếu:
Kết quả update và lỗi/cảnh báo:
Candidate/policy của package liên quan:
Kế hoạch mô phỏng sau thay đổi:
Đã có giao dịch package thật hay chưa:
Điều kiện và cách phục hồi:
```

Không cần biến một bài soạn tệp tạm thành thủ tục quản trị dài. Phiếu phục vụ thay đổi nguồn thật có thể tác động đến lần cài/nâng tiếp theo.

## 17. Tự kiểm tra kiến thức

1. Sources, cache chỉ mục và package đã cài có quan hệ như thế nào?
2. Vì sao sources.list trống không tự là lỗi trên Ubuntu mới?
3. Một dòng .list và một stanza .sources khác nhau ở cấu trúc gì?
4. URI, suite và component trả lời ba câu hỏi nào?
5. Nhiều URI và nhiều suite có được ghép một-một theo vị trí không?
6. Vì sao phải giữ Signed-By khi chuyển định dạng?
7. Enabled:no khác remove package ra sao?
8. Tạo cấu hình mới nhưng không tắt bản cũ gây vấn đề gì?
9. Update thành công chưa chứng minh điều gì về ứng dụng?
10. Nếu đã nâng package, khôi phục source file còn thiếu bước nào để đánh giá rollback?

Bạn nắm được bài khi có thể chỉ rõ **APT sẽ hỏi những nguồn nào, cho tập package nào, dưới phạm vi xác thực nào và bằng chứng nào xác nhận cấu hình đã có hiệu lực đúng ý định**.
