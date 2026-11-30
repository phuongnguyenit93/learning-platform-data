# Phân biệt chữ ký xác định người ký với checksum phát hiện tệp thay đổi

Khi tải một thư viện JVM từ Maven Central, làm sao biết file JAR nhận được còn nguyên vẹn? Và làm sao biết ai đã phát hành file đó? Hai câu hỏi này liên quan nhưng không giống nhau. **Checksum** (giá trị băm dùng để kiểm tra tệp) giúp phát hiện dữ liệu khác với giá trị đối chiếu. **Chữ ký số** dùng khóa riêng để ký dữ liệu và khóa công khai để xác minh rằng nội dung được ký bởi người giữ khóa riêng tương ứng.

Một checksum đúng không tự chứng minh ai tạo artifact. Một chữ ký hợp lệ cũng chưa tự chứng minh danh tính đời thực của người ký nếu chưa xác minh fingerprint của khóa công khai. Muốn đánh giá nguồn gốc thư viện, người tiêu thụ cần kết hợp kiểm tra toàn vẹn, xác minh chữ ký và xác nhận khóa công khai thuộc về publisher mà họ tin cậy.

Bài học thuộc chương **Ký và toàn vẹn** của dịch vụ quản lý vòng đời thư viện JVM. Nội dung đi từ nguyên lý hash và chữ ký OpenPGP đến thao tác ký, xác minh, quản lý khóa, tích hợp Maven/CI và kiểm tra bundle phát hành lên Maven Central.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích checksum là gì và vì sao nó phát hiện được tệp bị thay đổi.
2. Nêu giới hạn của checksum khi giá trị đối chiếu được tải từ cùng một nguồn có thể bị sửa.
3. Giải thích chữ ký số ràng buộc nội dung với khóa riêng và được kiểm tra bằng khóa công khai.
4. Phân biệt kết quả `Good signature` với việc đã xác minh danh tính của người ký.
5. Tạo và quản lý khóa OpenPGP, fingerprint, public key, private key và passphrase.
6. Ký file theo dạng detached signature và xác minh bằng GnuPG.
7. Chuẩn bị checksum và chữ ký cho POM, JAR, sources JAR và Javadoc JAR.
8. Tích hợp ký artifact vào Maven/CI/CD và xử lý các lỗi toàn vẹn thường gặp.

## 2. Hai câu hỏi bảo mật khác nhau

Giả sử publisher phát hành `telemetry-core-1.4.0.jar`. Consumer tải file và nhận thêm:

- `telemetry-core-1.4.0.jar.sha256`: digest SHA-256 của JAR.
- `telemetry-core-1.4.0.jar.asc`: chữ ký OpenPGP tách rời.
- Public key của publisher: khóa công khai dùng để kiểm tra chữ ký.

Mỗi thành phần trả lời một câu hỏi khác nhau:

| Cơ chế | Câu hỏi chính | Điều kiện để tin cậy |
| --- | --- | --- |
| Checksum/hash | Byte của file có khớp với digest đối chiếu không? | Digest đối chiếu phải lấy từ nguồn đáng tin |
| Chữ ký số | Nội dung có được ký bằng private key tương ứng với public key này không? | Chữ ký hợp lệ và public key/fingerprint được xác thực độc lập |
| Namespace/GAV | Artifact được phát hành dưới tên và phạm vi nào? | Namespace được xác minh và publisher có quyền |
| CI/release provenance | Artifact được build từ mã nguồn và quy trình nào? | Liên kết đáng tin giữa source, commit, pipeline, build và artifact |

```mermaid
flowchart TD
    A["Tải JAR và metadata"] --> B["Tính lại SHA-256"]
    B --> C{"Digest khớp?"}
    C -->|"Không"| X["Dừng: file khác giá trị đối chiếu"]
    C -->|"Có"| D["Xác minh chữ ký .asc"]
    D --> E{"Chữ ký hợp lệ?"}
    E -->|"Không"| Y["Dừng: chữ ký sai/không xác minh được"]
    E -->|"Có"| F["Đối chiếu fingerprint public key"]
    F --> G{"Fingerprint thuộc publisher tin cậy?"}
    G -->|"Không"| Z["Chưa xác minh được danh tính"]
    G -->|"Có"| H["Có bằng chứng về toàn vẹn và khóa ký"]
```

**Một cách nhớ:** checksum kiểm tra *nội dung có khác không*; chữ ký kiểm tra *nội dung có được ký bằng khóa nào*. Muốn kết luận khóa thuộc về một cá nhân hoặc tổ chức cụ thể, cần bước xác minh danh tính khóa.

## 3. Checksum: phát hiện dữ liệu khác với giá trị băm

### 3.1. Hash tạo ra digest

Hàm băm mật mã nhận dữ liệu có độ dài bất kỳ và tạo ra một chuỗi có độ dài cố định, gọi là *hash* hoặc *message digest*. Cùng dữ liệu và cùng thuật toán luôn cho cùng digest; thay đổi một byte thường làm digest thay đổi rất mạnh.

Ví dụ:

```text
Input A: telemetry-core-1.4.0.jar
SHA-256: <digest-A>

Input B: telemetry-core-1.4.0.jar sau khi bị thay đổi một byte
SHA-256: <digest-B>

Digest A và digest B sẽ khác nhau với xác suất áp đảo.
```

Digest là kết quả tính toán, không phải mã hóa nội dung. Không thể khôi phục JAR từ SHA-256 của nó. Mục tiêu là tạo một dấu vân tay ngắn để so sánh.

### 3.2. Tự tính và so sánh checksum

Trên Linux/macOS:

```bash
sha256sum telemetry-core-1.4.0.jar
sha512sum telemetry-core-1.4.0.jar
```

Trên Windows PowerShell:

```powershell
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA256
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA512
```

Kết quả có thể được so sánh với file checksum đi kèm hoặc giá trị được publisher công bố qua một kênh tin cậy. Nếu khác nhau, không tiếp tục dùng artifact cho đến khi xác định nguyên nhân.

### 3.3. Checksum không tự xác thực nguồn gốc

Giả sử máy chủ phân phối bị xâm nhập. Kẻ tấn công thay JAR và thay luôn file `.sha256` bằng digest của JAR giả. Consumer tải cả hai từ cùng máy chủ sẽ tính ra digest trùng, nhưng vẫn nhận artifact giả.

Do đó:

- Checksum giúp phát hiện lỗi truyền tải, lỗi lưu trữ hoặc sự khác biệt so với giá trị đối chiếu.
- Checksum lấy từ cùng một nguồn không đáng tin không chống được việc thay đồng thời cả file và digest.
- Checksum không chứng minh publisher nào đã tạo file.
- Để xác thực nguồn gốc, cần chữ ký số và public key đã được xác minh.

### 3.4. MD5, SHA-1 và SHA-2 trong quy trình Maven Central

Tài liệu yêu cầu phát hành hiện hành của Sonatype nêu:

| Định dạng checksum | Yêu cầu theo tài liệu Central | Cách sử dụng |
| --- | --- | --- |
| `.md5` | Bắt buộc | Metadata tương thích theo yêu cầu repository; không dùng làm bảo đảm an ninh |
| `.sha1` | Bắt buộc | Metadata tương thích theo yêu cầu repository; không dùng làm bảo đảm an ninh hiện đại |
| `.sha256` | Được hỗ trợ, không bắt buộc theo danh sách hiện hành | Nên dùng để kiểm tra toàn vẹn mạnh hơn |
| `.sha512` | Được hỗ trợ, không bắt buộc theo danh sách hiện hành | Có thể dùng khi chính sách yêu cầu digest mạnh hơn |

Yêu cầu định dạng của repository không đồng nghĩa mọi thuật toán đều có mức an toàn như nhau. NIST khuyến nghị chuyển khỏi SHA-1 sang SHA-2 hoặc SHA-3; SHA-1 có điểm yếu collision, nghĩa là có thể tạo hai nội dung khác nhau có cùng digest trong một số kịch bản tấn công. Vì vậy hãy coi MD5/SHA-1 là định dạng tương thích theo yêu cầu hiện tại của Central, còn chính sách bảo mật nên ưu tiên SHA-256/SHA-512 và chữ ký số.

Nguồn: [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/) và [NIST — Retires SHA-1 Cryptographic Algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm).

## 4. Chữ ký số: ràng buộc nội dung với khóa ký

### 4.1. Cặp khóa OpenPGP

OpenPGP sử dụng một cặp khóa có quan hệ mật mã:

- **Private key (khóa riêng):** được giữ bí mật, dùng để tạo chữ ký.
- **Public key (khóa công khai):** được chia sẻ cho người nhận để xác minh chữ ký.
- **Fingerprint:** dấu vân tay định danh khóa công khai, thường là chuỗi hex dài; dùng để so sánh chính xác khóa đang kiểm tra với khóa đã được xác nhận.
- **User ID (UID):** tên/email gắn với khóa để con người nhận diện; UID là thông tin tự khai báo, không tự chứng minh danh tính.
- **Passphrase:** bảo vệ khóa riêng khi lưu trữ; không phải public key hay Portal token.

Khi ký, phần mềm dùng private key để tạo chữ ký gắn với nội dung. Người nhận dùng public key tương ứng để kiểm tra. Nếu dữ liệu bị sửa sau khi ký, xác minh chữ ký sẽ thất bại.

```mermaid
flowchart LR
    A["Artifact gốc"] --> B["Private key ký"]
    B --> C["Detached signature .asc"]
    A --> D["Artifact được phân phối"]
    C --> E["Consumer"]
    D --> E
    F["Public key"] --> E
    E --> G["Kiểm tra chữ ký"]
    G --> H["Kết quả: nội dung khớp chữ ký của khóa"]
```

### 4.2. Chữ ký hợp lệ chưa đồng nghĩa danh tính đã được xác nhận

Kết quả `Good signature` có nghĩa dữ liệu khớp chữ ký được tạo bởi private key tương ứng với public key đã dùng. Nó **không tự chứng minh** rằng UID trong khóa thuộc về tổ chức có tên trong README hoặc rằng người sở hữu khóa được tổ chức ủy quyền phát hành.

Ví dụ:

1. Consumer nhập một public key từ keyserver.
2. GnuPG xác minh file và báo `Good signature from "Acme Release <release@example.com>"`.
3. Điều này chứng minh file khớp chữ ký của khóa vừa nhập.
4. Nếu chưa đối chiếu fingerprint với kênh chính thức của Acme, consumer chưa có đủ cơ sở để kết luận khóa đó thực sự do Acme kiểm soát.

Keyserver giúp phân phối/tra cứu public key; nó không phải cơ quan xác minh danh tính. Cần xác nhận fingerprint qua một kênh độc lập đáng tin, ví dụ trang phát hành chính thức, tài liệu bảo mật của tổ chức, kênh quản lý khóa đã xác thực hoặc trao đổi trực tiếp với người phụ trách.

### 4.3. Chữ ký không chứng minh artifact an toàn tuyệt đối

Một chữ ký hợp lệ không khẳng định:

- Mã nguồn không có lỗ hổng.
- Artifact không chứa mã độc.
- Build không bị can thiệp trước khi ký.
- Người ký đã review mọi thay đổi.
- Dependency bên trong không có rủi ro license hoặc bảo mật.

Chữ ký chứng minh mối liên hệ mật mã giữa dữ liệu và khóa ký. Đánh giá an toàn còn cần source review, kiểm thử, dependency scanning, provenance, quyền truy cập pipeline và quy trình phê duyệt.

## 5. Tạo và quản lý khóa ký

Sonatype hướng dẫn sử dụng GnuPG (GPG), một triển khai của OpenPGP, để tạo khóa, ký và xác minh artifact.

### 5.1. Kiểm tra GnuPG

```bash
gpg --version
```

Cài GnuPG từ nguồn phân phối chính thức của hệ điều hành hoặc trang [GnuPG](https://gnupg.org/). Kiểm tra phiên bản và chính sách thuật toán của tổ chức trước khi tạo khóa.

### 5.2. Tạo khóa

Có thể dùng trình hướng dẫn đầy đủ:

```bash
gpg --full-generate-key
```

Chọn thuật toán, kích thước khóa, thời hạn, tên và email theo chính sách bảo mật hiện hành. Dùng passphrase mạnh để bảo vệ private key. Không sao chép ví dụ khóa hoặc UID từ tài liệu vào môi trường thật.

Sau khi tạo, liệt kê khóa bí mật:

```bash
gpg --list-secret-keys --keyid-format long
```

Liệt kê fingerprint của khóa công khai:

```bash
gpg --fingerprint <KEY_ID>
```

Fingerprint là giá trị cần ghi nhận trong hồ sơ publisher. Tránh chỉ dùng short key ID vì nó ngắn hơn và dễ nhầm lẫn; khi đối chiếu danh tính nên so sánh full fingerprint.

### 5.3. Bảo vệ private key

- Chỉ lưu private key trên máy phát hành được kiểm soát hoặc secret manager phù hợp.
- Không commit file private key, passphrase hoặc bản sao keyring vào Git.
- Bật passphrase, giới hạn quyền truy cập filesystem và mã hóa bản backup.
- Phân quyền CI secret cho đúng pipeline/tag phát hành; không cấp secret cho job chạy mã không tin cậy từ pull request.
- Có quy trình sao lưu, gia hạn, thu hồi và thay khóa.
- Không gửi private key cho người tiêu thụ; chỉ phân phối public key.

Mất private key có thể làm mất khả năng ký bằng danh tính cũ. Private key bị lộ có thể cho phép người khác ký artifact giả mạo dưới khóa đó. Khi nghi bị lộ, cần thu hồi khóa theo quy trình OpenPGP, thông báo fingerprint mới và cập nhật quy trình xác minh cho consumer.

### 5.4. Phân phối public key

Xuất public key:

```bash
gpg --armor --export <KEY_ID> > publisher-public.asc
```

Có thể đưa public key lên keyserver được Sonatype hỗ trợ để người dùng tra cứu. Đồng thời công bố full fingerprint ở kênh chính thức của dự án. Consumer cần nhập public key và xác minh fingerprint độc lập.

Ví dụ tra cứu/nhập public key từ keyserver (thay bằng keyserver và key ID phù hợp với tài liệu hiện hành):

```bash
gpg --keyserver <KEYSERVER> --recv-keys <KEY_ID>
gpg --fingerprint <KEY_ID>
```

Không coi kết quả nhập key thành công là đã tin cậy danh tính. Hãy so sánh fingerprint với giá trị đã nhận từ nguồn chính thức.

### 5.5. Lưu ý về signing subkey khi phát hành lên Central

Một OpenPGP certificate có thể chứa primary key và các subkey. Một số cấu hình GnuPG tự chọn subkey có quyền ký thay cho primary key. Tài liệu Sonatype hiện hành cảnh báo rằng Maven và Nexus chỉ xác minh chữ ký artifact dựa trên **primary key**; nếu ký bằng signing subkey, consumer hoặc quy trình xác minh có thể không nhận diện được chữ ký theo yêu cầu của Central.

Trước khi phát hành, kiểm tra kết quả `gpg --list-secret-keys` và dòng `using ... key` khi ký/xác minh để biết khóa nào thực sự được sử dụng. Nếu key có signing subkey, làm theo hướng dẫn Sonatype về cách dùng primary key hoặc thu hồi signing subkey. Không xóa hoặc sửa khóa đang được sử dụng trong production một cách vội vàng: phải đánh giá tác động đến chữ ký cũ, public key đã phân phối và kế hoạch chuyển khóa. [Sonatype — Delete a Sub Key](https://central.sonatype.org/publish/requirements/gpg/#delete-a-sub-key)

## 6. Ký file và xác minh chữ ký detached

### 6.1. Tạo chữ ký tách rời

Với một JAR đã build xong:

```bash
gpg --armor --detach-sign telemetry-core-1.4.0.jar
```

GnuPG tạo file `telemetry-core-1.4.0.jar.asc`. Đây là chữ ký tách rời: file JAR giữ nguyên, chữ ký nằm ở file riêng.

Đối với POM và các artifact khác, tạo chữ ký tương ứng:

```bash
gpg --armor --detach-sign telemetry-core-1.4.0.pom
gpg --armor --detach-sign telemetry-core-1.4.0-sources.jar
gpg --armor --detach-sign telemetry-core-1.4.0-javadoc.jar
```

Phải ký **sau khi nội dung file đã hoàn tất**. Nếu chỉnh sửa POM, thay JAR, nén lại sources hoặc sửa một byte sau khi ký, chữ ký cũ không còn xác minh được.

### 6.2. Xác minh chữ ký

Trên máy consumer đã có public key phù hợp:

```bash
gpg --verify telemetry-core-1.4.0.jar.asc telemetry-core-1.4.0.jar
```

Với detached signature, truyền cả file chữ ký và file dữ liệu. GnuPG xác minh chữ ký trên đúng nội dung được chỉ định. Đừng chỉ chạy `gpg --verify file.asc` rồi suy ra rằng mọi file liên quan đã được kiểm tra; luôn chỉ rõ file artifact tương ứng.

Kết quả cần đánh giá:

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| `Good signature` | Nội dung khớp chữ ký của khóa được dùng | Tiếp tục đối chiếu full fingerprint và trust |
| `BAD signature` | Nội dung không khớp chữ ký | Dừng sử dụng file, tải lại và điều tra |
| `No public key` | Máy chưa có public key phù hợp | Lấy public key từ nguồn phù hợp, kiểm tra fingerprint rồi xác minh lại |
| Khóa hết hạn/đã thu hồi | Trạng thái khóa cần đánh giá thêm | Kiểm tra thời điểm, chính sách và thông báo của publisher; không bỏ qua cảnh báo |
| Không tìm thấy file dữ liệu | Gọi sai đường dẫn hoặc thiếu artifact | Chỉ định đúng file .asc và file gốc |

GnuPG có thể báo chữ ký hợp lệ nhưng UID chưa được xác nhận theo trust model của máy. Phân biệt trạng thái mật mã của chữ ký với trạng thái tin cậy của danh tính.

## 7. Kiểm tra checksum độc lập với chữ ký

Sau khi tải JAR và file digest:

1. Tính SHA-256 của JAR.
2. So sánh với nội dung file `.sha256` hoặc giá trị publisher công bố.
3. Nếu không trùng, dừng và tải lại từ nguồn chính thức.
4. Nếu trùng, tiếp tục xác minh chữ ký bằng public key.
5. Xác minh fingerprint của public key bằng kênh tin cậy.

Ví dụ trên Linux:

```bash
sha256sum telemetry-core-1.4.0.jar
cat telemetry-core-1.4.0.jar.sha256
```

Ví dụ trên Windows:

```powershell
Get-FileHash .\telemetry-core-1.4.0.jar -Algorithm SHA256
Get-Content .\telemetry-core-1.4.0.jar.sha256
```

Định dạng nội dung checksum file có thể thay đổi theo công cụ tạo file; hãy đọc giá trị digest theo định dạng của công cụ. Không so sánh nhầm tên file, ký tự xuống dòng hoặc digest của một classifier khác.

### 7.1. Tại sao vẫn cần cả hai?

| Trường hợp | Checksum | Chữ ký |
| --- | --- | --- |
| File bị hỏng trong truyền tải | Có thể phát hiện nếu có digest đáng tin | Có thể phát hiện vì chữ ký không còn hợp lệ |
| JAR bị thay và digest cùng nguồn cũng bị thay | Không phát hiện được nếu chỉ tin nguồn checksum đó | Chữ ký của publisher vẫn không hợp lệ với JAR giả |
| JAR bị thay nhưng chữ ký cũ giữ nguyên | Không đủ nếu digest cũng bị thay | Phát hiện chữ ký không khớp |
| JAR đúng nhưng public key chưa xác thực | Digest có thể trùng | Chữ ký hợp lệ về mật mã nhưng danh tính signer chưa được xác nhận |
| Muốn biết file có đúng với artifact đã phát hành trước đó không | So sánh digest từ nguồn tin cậy | Xác minh chữ ký và khóa publisher |

## 8. Những file cần checksum và chữ ký khi phát hành Maven Central

Theo tài liệu yêu cầu phát hành hiện hành của Sonatype:

- Mọi file được deploy cần checksum hợp lệ; tài liệu liệt kê `.md5` và `.sha1` là bắt buộc, `.sha256` và `.sha512` được hỗ trợ.
- Mọi file được deploy cần chữ ký GPG/PGP với file `.asc` tương ứng.
- File `.asc` không cần checksum.
- File checksum không cần chữ ký `.asc`.
- Với project packaging khác `pom`, Central yêu cầu Javadoc JAR và sources JAR tương ứng với artifact JAR chính.

Ví dụ bundle của một thư viện JAR thông thường:

```text
telemetry-core-1.4.0.pom
telemetry-core-1.4.0.jar
telemetry-core-1.4.0-sources.jar
telemetry-core-1.4.0-javadoc.jar

telemetry-core-1.4.0.pom.asc
telemetry-core-1.4.0.jar.asc
telemetry-core-1.4.0-sources.jar.asc
telemetry-core-1.4.0-javadoc.jar.asc

telemetry-core-1.4.0.pom.md5
telemetry-core-1.4.0.pom.sha1
telemetry-core-1.4.0.jar.md5
telemetry-core-1.4.0.jar.sha1
telemetry-core-1.4.0-sources.jar.md5
telemetry-core-1.4.0-sources.jar.sha1
telemetry-core-1.4.0-javadoc.jar.md5
telemetry-core-1.4.0-javadoc.jar.sha1

# Có thể thêm các digest mạnh hơn:
telemetry-core-1.4.0.pom.sha256
telemetry-core-1.4.0.pom.sha512
telemetry-core-1.4.0.jar.sha256
telemetry-core-1.4.0.jar.sha512
...
```

Đây là sơ đồ tên file minh họa, không phải nội dung bundle có thể upload nguyên xi. Với packaging `pom`, yêu cầu sources/Javadoc JAR được miễn; POM và file được deploy vẫn cần đáp ứng yêu cầu checksum/chữ ký. Khi có artifact đính kèm khác, áp dụng quy tắc cho từng file thực tế được deploy.

Nguồn: [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 9. Tích hợp ký vào Maven và CI/CD

### 9.1. Maven GPG Plugin

Có thể bind goal ký artifact vào lifecycle để mỗi lần chạy release, các file đã được attach được ký tự động. Ví dụ cấu hình rút gọn:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-gpg-plugin</artifactId>
      <version>3.2.8</version>
      <configuration>
        <bestPractices>true</bestPractices>
      </configuration>
      <executions>
        <execution>
          <id>sign-artifacts</id>
          <phase>verify</phase>
          <goals>
            <goal>sign</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Ví dụ dùng Maven GPG Plugin 3.2.8, phiên bản ổn định được tài liệu Apache Maven công bố tại thời điểm biên soạn. Khi triển khai, vẫn cần ghim phiên bản đã kiểm tra và xem tài liệu plugin tương ứng. Cấu hình khóa và GPG executable trong môi trường build; dùng gpg-agent hoặc biến môi trường dành cho passphrase theo hướng dẫn plugin. Bật `bestPractices` để plugin kiểm tra cách xử lý secret. Không đưa private key hoặc passphrase trực tiếp vào POM.

### 9.2. Central Publishing Maven Plugin không thay thế bước ký

Central Publishing Maven Plugin có thể gom bundle và tạo các checksum được hỗ trợ theo cấu hình, nhưng **không tự tạo toàn bộ prerequisites** như sources/Javadoc và chữ ký GPG. Pipeline vẫn phải chuẩn bị các file đó trước khi upload.

Quy trình khái niệm:

```mermaid
flowchart TD
    A["Checkout release tag"] --> B["Build và test"]
    B --> C["Tạo JAR, POM, sources, Javadoc"]
    C --> D["Ký từng artifact và POM"]
    D --> E["Tạo checksum"]
    E --> F["Kiểm tra bundle"]
    F --> G["Upload Central Publisher Portal"]
    G --> H["Validation"]
    H --> I["Publish"]
    I --> J["Tải lại và verify độc lập"]
```

### 9.3. Kiểm soát bí mật trong pipeline

- Secret store chứa private key hoặc cách truy cập signing service và passphrase.
- Chỉ job phát hành từ tag/branch được kiểm soát mới được đọc signing secret.
- Không log private key, passphrase, token hoặc nội dung secret.
- Ghi lại commit SHA, tag, GAV, phiên bản JDK/Maven/plugin, fingerprint khóa và deployment ID.
- Sau khi ký, không chỉnh sửa artifact trước khi upload.
- Có bước kiểm tra chữ ký và checksum ngay trong pipeline trước khi tạo deployment.

Nếu dùng dịch vụ ký từ xa hoặc HSM, private key có thể không xuất hiện trên runner; pipeline gửi yêu cầu ký qua dịch vụ có xác thực. Đây là lựa chọn giảm việc lưu private key trong CI, nhưng cần quản lý quyền gọi dịch vụ và audit log.

## 10. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Checksum không trùng | File bị lỗi, tải sai artifact/version hoặc digest cũ | Tải lại cả artifact và checksum từ đúng GAV; xác nhận nguồn |
| Checksum trùng nhưng artifact giả | Digest lấy từ cùng nguồn đã bị thay | Xác minh chữ ký và fingerprint qua kênh độc lập |
| `BAD signature` | File bị thay sau khi ký, ký nhầm file hoặc signature không tương ứng | Kiểm tra chính xác cặp .asc và file dữ liệu; ký lại từ artifact cuối |
| `No public key` | Consumer chưa nhập public key | Lấy public key và fingerprint từ nguồn publisher tin cậy |
| `Good signature` nhưng UID không đáng tin | Chưa xác nhận quan hệ giữa fingerprint và publisher | Đối chiếu fingerprint qua kênh chính thức |
| CI không tạo .asc | GPG chưa cài, plugin không chạy đúng phase, secret/keyring chưa sẵn sàng | Kiểm tra log goal sign, GPG home và quyền secret |
| GPG hỏi passphrase và job treo | Cấu hình pinentry/agent không phù hợp môi trường non-interactive | Cấu hình agent hoặc loopback theo hướng dẫn GPG/plugin, nạp secret an toàn |
| Khóa hết hạn | Thời hạn key đã qua | Gia hạn hoặc chuyển khóa theo kế hoạch, phân phối public key/fingerprint cập nhật |
| Khóa riêng bị lộ | Credential signing bị xâm phạm | Thu hồi khóa, đánh giá artifact đã ký, công bố fingerprint mới và quy trình khắc phục |
| Portal validation thiếu chữ ký | Có file deploy nhưng thiếu .asc tương ứng | Kiểm tra từng file trong bundle và tạo signature cho mọi file cần ký |
| Checksum .asc hoặc ký checksum bị yêu cầu sai | Nhầm phạm vi file | Theo tài liệu Central, .asc không cần checksum và checksum file không cần .asc |

## 11. Bài thực hành: xác minh một bản phát hành

**Bối cảnh:** Publisher Acme phát hành:

```text
com.acme.platform:telemetry-core:1.4.0
```

Consumer tải được JAR, file `.sha256` và `.asc`. Tổ chức công bố fingerprint khóa ký trên trang bảo mật chính thức. Một bản copy JAR khác được gửi qua kênh chat.

**Yêu cầu thực hiện:**

1. Tính SHA-256 của JAR tải từ Central và so sánh với file checksum.
2. Tính SHA-256 của bản copy nhận qua chat; xác định hai file có cùng nội dung hay không.
3. Nhập public key từ nguồn phân phối phù hợp và xác minh full fingerprint với trang bảo mật của Acme.
4. Chạy `gpg --verify` với cặp file .asc và JAR chính xác.
5. Thử xác minh chữ ký của bản copy khác; ghi lại kết quả.
6. Kiểm tra POM, sources JAR, Javadoc JAR cũng có signature và checksum tương ứng trong bundle.
7. Viết kết luận riêng cho ba câu hỏi: nội dung có khớp checksum không, chữ ký có hợp lệ không, danh tính khóa có được xác minh không.

**Bảng ghi kết quả:**

| Kiểm tra | Bằng chứng | Kết luận |
| --- | --- | --- |
| Checksum | SHA-256 tự tính và digest được công bố | Match / Mismatch |
| Chữ ký | Kết quả `gpg --verify` | Good / Bad / Không đủ public key |
| Fingerprint | Full fingerprint từ public key và kênh chính thức | Match / Chưa xác minh |
| Nguồn gốc | Release tag, publisher, deployment và commit | Có/Chưa đủ bằng chứng |

**Câu hỏi thảo luận:** Nếu checksum trùng nhưng chữ ký không hợp lệ, có nên sử dụng artifact không? Không. Kết quả checksum chỉ cho biết file khớp digest đối chiếu; khi chữ ký không hợp lệ, chưa có bằng chứng rằng file khớp với nội dung được ký bởi khóa publisher. Dừng sử dụng và điều tra nguồn phân phối.

## 12. Checklist trước khi publish

- [ ] Artifact đã hoàn tất build và không bị sửa sau khi ký.
- [ ] Có cặp khóa OpenPGP phù hợp; private key được bảo vệ bằng passphrase.
- [ ] Full fingerprint được lưu và công bố qua kênh chính thức.
- [ ] Public key được phân phối để consumer có thể lấy và xác minh.
- [ ] POM và mọi artifact được deploy có chữ ký .asc tương ứng.
- [ ] Các file được deploy có checksum theo yêu cầu hiện hành của Central.
- [ ] Có SHA-256 hoặc SHA-512 để hỗ trợ kiểm tra toàn vẹn mạnh hơn.
- [ ] Đã kiểm tra chữ ký bằng public key và xác nhận fingerprint độc lập.
- [ ] CI không để lộ private key, passphrase hoặc token.
- [ ] Có quy trình gia hạn, thu hồi và thay khóa.
- [ ] Consumer độc lập có thể tải artifact và kiểm tra checksum/chữ ký.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): danh sách file checksum, chữ ký GPG/PGP và metadata bắt buộc cho Central.
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/): tạo khóa, ký file, phân phối public key, xác minh và quản lý key hết hạn.
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/): vai trò của Central Publishing Maven Plugin, checksum và các prerequisites phải chuẩn bị riêng.
- [GnuPG — Operational GPG Commands](https://gnupg.org/documentation/manuals/gnupg/Operational-GPG-Commands.html): ý nghĩa `--detach-sign`, `--verify` và cách xác minh detached signature.
- [NIST — Retires SHA-1 Cryptographic Algorithm](https://www.nist.gov/news-events/news/2022/12/nist-retires-sha-1-cryptographic-algorithm): lý do chuyển từ SHA-1 sang SHA-2/SHA-3.
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/): artifact đã công bố không được sửa/xóa; cần phát hành version mới khi sửa lỗi.
- [Apache Maven — Maven GPG Plugin](https://maven.apache.org/plugins/maven-gpg-plugin/): goal `gpg:sign`, phase `verify` và cấu hình bảo vệ passphrase.

Các ví dụ GAV, tên file và fingerprint trong bài là minh họa. Khi làm việc thật, dùng artifact, fingerprint và key server phù hợp với publisher; đối chiếu tài liệu Sonatype và phiên bản GnuPG/plugin đang được tổ chức hỗ trợ.
