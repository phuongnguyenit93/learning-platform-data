# Phân biệt khóa công khai, khóa riêng và cụm mật khẩu bảo vệ

Khi phát hành thư viện JVM lên Maven Central, các artifact như JAR chính, sources JAR, Javadoc JAR và POM thường được ký bằng chữ ký số OpenPGP. Người dùng có thể dùng **khóa công khai** để kiểm tra chữ ký, còn **khóa riêng** được giữ bởi người hoặc hệ thống phát hành để tạo chữ ký. Khóa riêng thường được bảo vệ khi lưu trữ bằng một **cụm mật khẩu (passphrase)**.

Ba khái niệm này có liên quan nhưng không thể thay thế cho nhau. Khóa công khai có thể phân phối cho người xác minh; khóa riêng phải được bảo vệ nghiêm ngặt; passphrase giúp bảo vệ vật liệu khóa riêng khi lưu trữ hoặc sử dụng. Nếu nhầm passphrase với mật khẩu tài khoản, đưa khóa riêng vào repository hoặc không xác minh fingerprint của khóa công khai, nhóm có thể làm lộ quyền ký hoặc tin nhầm chữ ký.

Bài học thuộc phần **Ký và toàn vẹn** của quy trình xuất bản thư viện JVM. Sau bài học, bạn có thể:

- Giải thích cách một cặp khóa OpenPGP hỗ trợ ký và xác minh artifact.
- Phân biệt dữ liệu công khai, dữ liệu bí mật và passphrase bảo vệ khóa riêng.
- Kiểm tra fingerprint, thời hạn, trạng thái và danh tính gắn với public key.
- Tạo chữ ký tách rời, xác minh chữ ký và hiểu giới hạn của kết quả xác minh.
- Bảo vệ khóa ký trong máy phát triển và CI/CD trước khi phát hành Maven Central.

## 1. Ba thành phần và vai trò của chúng

| Thành phần | Có thể chia sẻ? | Dùng để làm gì? | Nếu bị lộ hoặc mất |
|---|---|---|---|
Khóa công khai (public key) | Có; cần phân phối để người khác xác minh | Kiểm tra chữ ký được tạo bởi khóa riêng tương ứng | Bản thân việc lộ public key không làm lộ quyền ký; cần bảo đảm người dùng lấy đúng khóa |
Khóa riêng (private/secret key) | Không; chỉ chủ thể được ủy quyền giữ | Tạo chữ ký số cho artifact hoặc thông điệp | Bị lộ có thể cho phép kẻ khác ký giả dưới danh tính của khóa |
Passphrase | Không; giữ bí mật như một bí mật xác thực | Mở khóa hoặc giải mã vật liệu khóa riêng được bảo vệ | Bị lộ cùng file khóa riêng có thể làm tăng nguy cơ bị sử dụng trái phép |

OpenPGP thường dùng một **cặp khóa bất đối xứng**. Khóa riêng và khóa công khai có quan hệ toán học với nhau, nhưng từ public key không thể thực tế suy ra private key bằng cách tính toán thông thường nếu thuật toán và độ dài khóa còn an toàn.

Khi ký:

1. Công cụ ký tính toán dữ liệu cần thiết từ artifact, thường qua hàm băm mật mã.
2. Khóa riêng tạo chữ ký gắn với nội dung đó.
3. Chữ ký được lưu cùng artifact hoặc trong tệp chữ ký riêng.

Khi xác minh:

1. Người nhận có artifact và chữ ký tương ứng.
2. Công cụ xác minh dùng public key để kiểm tra chữ ký.
3. Nếu nội dung artifact bị thay đổi hoặc chữ ký không tương ứng với khóa, xác minh sẽ thất bại.

```text
Người phát hành                         Người tiêu thụ
----------------                         -------------
Artifact.jar
    |
    v
Tạo chữ ký bằng private key
    |
    +------> Artifact.jar.asc ---------> Chữ ký + Artifact.jar
                                             |
Public key được công bố --------------------+
                                             v
                                      Xác minh chữ ký
                                             |
                                      PASS / FAIL
```

Chữ ký OpenPGP **không mã hóa artifact**. Người dùng vẫn tải được JAR và nội dung JAR vẫn có thể đọc được. Chữ ký cho phép kiểm tra tính toàn vẹn và việc dữ liệu được ký bằng private key tương ứng với public key đã dùng để xác minh.

## 2. Khóa công khai: phân phối để người khác xác minh

Public key chứa phần dữ liệu cần thiết để xác minh chữ ký và thường đi kèm thông tin định danh như user ID, email, thời hạn, trạng thái và các subkey. Người phát hành có thể công bố public key hoặc fingerprint qua kênh phù hợp để consumer tìm và kiểm tra chữ ký.

Public key không phải bí mật. Tuy nhiên, **lấy đúng public key là điều kiện quan trọng**. Nếu người dùng tải một public key giả do kẻ tấn công thay thế, chữ ký có thể được xác minh theo khóa của kẻ tấn công và tạo cảm giác an toàn sai.

### Fingerprint dùng để nhận diện khóa

Fingerprint là giá trị nhận diện được tính từ public key theo chuẩn OpenPGP. Người dùng nên đối chiếu fingerprint đầy đủ từ một kênh tin cậy khác, chẳng hạn tài liệu chính thức của tổ chức, trang phát hành được kiểm soát hoặc kênh đã xác thực.

Một quy trình kiểm tra cơ bản:

```sh
gpg --show-keys --with-fingerprint maintainer-public.asc
gpg --list-keys --fingerprint
```

Lệnh đầu hiển thị thông tin và fingerprint trong file public key; lệnh sau hiển thị khóa công khai đã import trong keyring. Hãy so sánh fingerprint đầy đủ với giá trị được tổ chức công bố qua kênh tin cậy. Không chỉ dựa vào tên hiển thị hoặc email trong user ID vì các trường đó có thể được tạo bởi người tạo khóa và không tự chứng minh danh tính.

### Phân phối và lưu trữ public key

Public key có thể được cung cấp qua:

- Trang phát hành hoặc tài liệu chính thức của dự án.
- Hệ thống key server hoặc dịch vụ công bố khóa được tổ chức sử dụng.
- Kho lưu trữ nội bộ có kiểm soát.
- Cơ chế công bố public key mà cổng phát hành yêu cầu.

Một số key server đồng bộ khóa với nhau; việc một khóa xuất hiện trên key server không đồng nghĩa danh tính của chủ khóa đã được xác minh. Người dùng vẫn cần kiểm tra fingerprint và độ tin cậy của nguồn.

Khi phát hành artifact công khai, hãy công bố fingerprint, thông tin nhận diện khóa và hướng dẫn xác minh trong tài liệu của dự án. Không gửi passphrase hoặc private key cùng public key.

## 3. Khóa riêng: chỉ dùng để tạo chữ ký

Private key là vật liệu bí mật cho phép tạo chữ ký. Người nắm giữ private key có thể tạo chữ ký mà public key tương ứng xác minh được. Vì vậy, quyền truy cập private key tương đương quyền ký thay mặt cho danh tính khóa đó.

Trong OpenPGP, một key pair có thể có:

- **Primary key:** khóa chính đại diện cho danh tính OpenPGP và quản lý các chứng nhận/subkey.
- **Signing subkey:** subkey được dùng để ký.
- **Encryption subkey:** subkey dùng cho mục đích mã hóa.
- **Authentication subkey:** subkey hỗ trợ xác thực trong các hệ thống tương thích.

Không phải mọi khóa đều có cùng khả năng. Khi chọn khóa để ký artifact, cần xác nhận khóa hoặc subkey được phép ký và chưa hết hạn hoặc bị thu hồi.

Kiểm tra khóa riêng hiện có:

```sh
gpg --list-secret-keys --keyid-format long
gpg --list-secret-keys --with-subkey-fingerprint
```

Các lệnh này liệt kê khóa bí mật có trong keyring của người dùng hiện tại. Thông tin có thể cho biết khóa nào có sẵn, user ID, fingerprint, subkey và trạng thái. Không chia sẻ toàn bộ file export secret key hoặc nội dung thư mục keyring khi nhờ người khác hỗ trợ.

### Bảo vệ khóa riêng

- Chỉ lưu private key trên thiết bị hoặc dịch vụ ký được phê duyệt.
- Mã hóa bản sao lưu và giới hạn người có quyền khôi phục.
- Không commit private key vào Git, kể cả repository private.
- Không gửi private key qua email, chat hoặc ticket.
- Không ghi passphrase vào script, log, POM hoặc command line có thể bị lưu lịch sử.
- Rà soát thiết bị, tài khoản và quyền truy cập có thể dùng khóa.
- Có kế hoạch thu hồi khóa và chuyển sang khóa mới nếu nghi ngờ bị lộ.

Nếu cần backup, lưu bản mã hóa ở nơi được kiểm soát, tách quyền truy cập khỏi passphrase và ghi lại người chịu trách nhiệm khôi phục. Một bản backup không thể khôi phục hoặc không có ai biết cách dùng sẽ không giúp ích khi máy phát hành bị mất.

## 4. Passphrase bảo vệ khóa riêng như thế nào?

Passphrase là chuỗi bí mật dùng để bảo vệ dữ liệu khóa riêng. Trong cấu hình OpenPGP phổ biến, phần private key được mã hóa khi lưu; khi người dùng cần ký, GnuPG yêu cầu passphrase để giải mã hoặc mở khóa vật liệu cần thiết.

Passphrase:

- Không phải public key.
- Không phải private key.
- Không phải mật khẩu đăng nhập Maven Central.
- Không phải publishing token hoặc mật khẩu repository.
- Không được gửi cho người tiêu thụ artifact để họ xác minh chữ ký.

Có thể hình dung:

```text
Private key (bí mật)
       |
       v
Được bảo vệ khi lưu bằng cơ chế mã hóa
       ^
       |
Passphrase (bí mật do chủ khóa kiểm soát)
       |
       v
Mở khóa để công cụ ký sử dụng private key
```

Passphrase mạnh giúp chống lại việc sử dụng file secret key đã bị đánh cắp. Tuy nhiên, nó **không thay thế kiểm soát quyền truy cập**. Nếu máy đã bị chiếm quyền và khóa đang được mở trong agent hoặc tiến trình ký, kẻ tấn công có thể lợi dụng phiên đã mở mà không cần biết passphrase.

### Chọn và quản lý passphrase

- Dùng passphrase dài, khó đoán và không tái sử dụng mật khẩu của tài khoản khác.
- Lưu trong password manager được tổ chức phê duyệt nếu chính sách cho phép.
- Không ghi vào file cấu hình công khai, biến môi trường không được bảo vệ hoặc lệnh shell lưu vào history.
- Chỉ cung cấp passphrase khi thao tác ký cần mở khóa, qua prompt hoặc secret mechanism phù hợp.
- Khi nghi ngờ passphrase bị lộ, đánh giá xem private key có bị truy cập hay đã được mở trong thời gian đó; cân nhắc thay khóa nếu không thể bảo đảm an toàn.

GnuPG có thể dùng agent để cache trạng thái mở khóa trong một khoảng thời gian. Cơ chế này giúp giảm số lần nhập passphrase nhưng cũng làm tăng tầm quan trọng của việc bảo vệ phiên đăng nhập, máy làm việc và agent. Cần đặt chính sách cache phù hợp với mức độ nhạy cảm của khóa.

## 5. Tạo khóa và xem thông tin khóa bằng GnuPG

Ví dụ sau mô tả thao tác cơ bản trên một máy phát triển. Hãy tuân thủ chính sách khóa và thuật toán của tổ chức; không dùng dữ liệu cá nhân hoặc email giả làm danh tính phát hành thực tế.

### Tạo key pair

```sh
gpg --full-generate-key
```

GnuPG sẽ hỏi loại khóa, độ dài hoặc thuật toán, thời hạn và user ID. Chọn cấu hình được tổ chức phê duyệt và đặt passphrase mạnh khi được yêu cầu. Một khóa dùng cho phát hành công khai cần có thời hạn và quy trình gia hạn/thu hồi rõ ràng.

### Xem fingerprint và danh sách subkey

```sh
gpg --list-secret-keys --keyid-format long --with-subkey-fingerprint
gpg --fingerprint
```

Ghi nhận fingerprint đầy đủ của khóa phát hành vào hồ sơ nội bộ và công bố theo kênh tin cậy. Khi chọn subkey để ký, xác nhận nó có capability ký và còn hiệu lực.

### Xuất public key

```sh
gpg --armor --export FULL_FINGERPRINT > maintainer-public.asc
```

Thay `FULL_FINGERPRINT` bằng fingerprint của khóa cần công bố. Tệp `maintainer-public.asc` là bản public key dạng ASCII armor. Có thể kiểm tra lại:

```sh
gpg --show-keys --with-fingerprint maintainer-public.asc
```

Không dùng lệnh `--export-secret-keys` để tạo file chia sẻ công khai. Secret key export chỉ dành cho backup hoặc chuyển khóa theo quy trình bảo mật đã được phê duyệt.

## 6. Ký artifact và xác minh chữ ký

Trong quy trình Maven Central, artifact có thể được ký bằng chữ ký OpenPGP dạng **detached signature**. Chữ ký được lưu trong file riêng, thường có đuôi `.asc`:

```text
date-utils-1.2.0.jar
date-utils-1.2.0.jar.asc
date-utils-1.2.0-sources.jar
date-utils-1.2.0-sources.jar.asc
date-utils-1.2.0-javadoc.jar
date-utils-1.2.0-javadoc.jar.asc
date-utils-1.2.0.pom
date-utils-1.2.0.pom.asc
```

Tùy quy trình phát hành, các artifact cần ký và tệp metadata đi kèm được xác định bởi công cụ publish/portal. Không nên giả định chỉ JAR chính cần chữ ký nếu quy trình yêu cầu ký toàn bộ thành phần phát hành.

### Tạo chữ ký tách rời

Ví dụ ký JAR chính:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0.jar
```

GnuPG sẽ tạo `date-utils-1.2.0.jar.asc`. Tùy cấu hình, công cụ có thể yêu cầu passphrase để mở khóa private key. Dùng fingerprint cụ thể giúp tránh chọn nhầm khóa khi keyring có nhiều khóa.

Có thể ký POM và các artifact khác tương tự:

```sh
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0.pom
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0-sources.jar
gpg --armor --detach-sign --local-user FULL_FINGERPRINT date-utils-1.2.0-javadoc.jar
```

Các lệnh trên minh họa thao tác ký từng file. Trong release pipeline, Maven/Gradle signing plugin hoặc công cụ publish có thể tự gọi GnuPG và quản lý danh sách artifact; hãy kiểm tra cấu hình plugin để biết chính xác tệp nào được ký.

### Xác minh chữ ký

Người nhận cần có cả artifact và file chữ ký:

```sh
gpg --verify date-utils-1.2.0.jar.asc date-utils-1.2.0.jar
```

GnuPG kiểm tra chữ ký có khớp với nội dung artifact và public key tương ứng hay không. Có thể kiểm tra một số chữ ký khác bằng cùng mẫu lệnh.

Một kết quả xác minh thành công cho biết chữ ký phù hợp với dữ liệu và khóa công khai được dùng để kiểm tra. Nó **không tự chứng minh**:

- Danh tính ngoài đời hoặc tổ chức của người giữ private key đã được xác thực.
- Khóa đó thuộc đúng namespace Maven Central.
- Source code không có lỗ hổng hoặc artifact không độc hại.
- Phiên bản được ký là phiên bản mới nhất hoặc được khuyến nghị.

Vì vậy, trước khi tin chữ ký, hãy kiểm tra fingerprint public key từ kênh đáng tin cậy, trạng thái hết hạn/thu hồi và chính sách tin cậy của tổ chức.

## 7. Chữ ký, checksum và namespace proof không giống nhau

| Cơ chế | Phát hiện/chứng minh điều gì? | Không chứng minh điều gì? |
|---|---|---|
Checksum (ví dụ SHA-256) | Dữ liệu có khớp với digest được cung cấp hay không | Ai tạo digest nếu digest không được xác thực |
OpenPGP signature | Dữ liệu khớp chữ ký được tạo bằng private key tương ứng | Quyền sở hữu namespace hoặc tính an toàn tuyệt đối của mã |
Namespace verification | Chủ thể có quyền kiểm soát namespace theo quy trình portal | Artifact cụ thể đã được ký đúng |
Publishing credential | Tài khoản/tiến trình có thể thực hiện thao tác publish theo quyền được cấp | Nội dung artifact không bị thay đổi sau khi phát hành |

Checksum hữu ích để phát hiện hỏng dữ liệu khi truyền tải. Tuy nhiên, nếu attacker có thể thay cả artifact lẫn checksum không được xác thực, checksum đơn thuần không bảo vệ được nguồn gốc. Chữ ký số cung cấp xác thực mật mã dựa trên public key, nhưng danh tính và độ tin cậy của public key vẫn phải được kiểm tra riêng.

## 8. Quản lý khóa trong CI/CD

Máy CI thường cần ký artifact tự động. Đây là tình huống nhạy cảm vì runner có thể được tạo lại, log được lưu và nhiều pipeline có thể chạy đồng thời.

Một thiết kế an toàn cần:

- Lưu private key hoặc khả năng truy cập dịch vụ ký trong secret store/vault được tổ chức quản lý.
- Chỉ cấp secret cho job release được bảo vệ, không cấp cho mọi pull request từ fork hoặc mã chưa được tin cậy.
- Hạn chế quyền chạy pipeline, quyền sửa workflow và quyền đọc secret.
- Không bật chế độ debug có thể in secret, passphrase hoặc nội dung key ra log.
- Dùng credential ngắn hạn hoặc signing service/HSM nếu hệ thống hỗ trợ.
- Giới hạn cache agent và xóa workspace/credential tạm sau khi job hoàn tất theo chính sách.
- Có cơ chế thu hồi khóa, thay token và điều tra khi runner bị xâm nhập.

Nếu cần nhập private key vào GnuPG keyring trong runner, hãy làm theo quy trình CI được phê duyệt và bảo đảm dữ liệu chỉ tồn tại trong môi trường được bảo vệ. Không viết passphrase trực tiếp vào lệnh như một chuỗi tham số vì process list, shell history hoặc log có thể làm lộ bí mật.

### Phân biệt các secret của pipeline

| Secret | Dùng cho | Không dùng thay |
|---|---|---|
Passphrase của private key | Mở khóa key material để ký | Publishing token hoặc mật khẩu portal |
Private key | Tạo chữ ký | Public key để xác minh |
Publishing token | Xác thực job với dịch vụ publish | Chữ ký OpenPGP |
Public key | Cho consumer xác minh chữ ký | Credential đăng nhập |

Quản lý riêng từng secret giúp nhóm thu hồi đúng thành phần khi có sự cố. Ví dụ, nếu publishing token bị lộ nhưng private key vẫn an toàn, cần thu hồi token và kiểm tra lịch sử publish; nếu private key bị lộ, cần xử lý thu hồi/đổi khóa và đánh giá các artifact đã ký.

## 9. Hết hạn, mất hoặc lộ khóa

Khóa OpenPGP có thể có thời hạn. Chủ khóa cần theo dõi ngày hết hạn và gia hạn theo quy trình được hỗ trợ trước khi phát hành. Một chữ ký cũ có thể vẫn xác minh được về mặt toán học sau khi khóa hết hạn, nhưng chính sách tin cậy của consumer có thể đánh giá khác tùy thời điểm ký, thời điểm hết hạn và trạng thái thu hồi.

### Nếu quên passphrase

- Không có cách hợp lệ để suy ra passphrase từ public key.
- Nếu private key đang được mở trong agent hoặc có backup có thể truy cập theo quy trình, làm theo chính sách khôi phục đã phê duyệt.
- Nếu không thể mở khóa và không có phương án khôi phục, tạo khóa phát hành mới, công bố public key/fingerprint mới và cập nhật quy trình release.
- Không xóa khóa cũ khỏi hồ sơ nếu nó đã được dùng ký các bản phát hành trước; consumer có thể cần public key cũ để xác minh chữ ký lịch sử.

### Nếu private key hoặc passphrase bị lộ

1. Dừng pipeline/job có khả năng sử dụng khóa bị ảnh hưởng.
2. Đánh giá phạm vi lộ: chỉ passphrase, file private key, runner đã mở khóa hay toàn bộ thiết bị.
3. Thu hồi quyền truy cập và thu hồi khóa theo quy trình OpenPGP/portal phù hợp.
4. Tạo key pair mới trong môi trường an toàn, công bố fingerprint và public key mới qua kênh tin cậy.
5. Cập nhật CI/CD, người phát hành và tài liệu xác minh.
6. Đánh giá artifact đã ký trong khoảng thời gian nghi ngờ; thông báo cho bên liên quan theo chính sách sự cố.

Không âm thầm thay public key trên trang tài liệu mà không giải thích. Consumer cần biết khóa cũ đã bị thu hồi hoặc thay thế từ thời điểm nào để đánh giá chữ ký của bản phát hành trước đó.

### Thu hồi và công bố trạng thái khóa

OpenPGP hỗ trợ chứng thư thu hồi (revocation certificate) để đánh dấu khóa không còn được tin cậy. Nên tạo và lưu chứng thư thu hồi từ lúc tạo khóa, ở nơi bảo mật riêng. Khi cần thu hồi, công bố thông tin qua các kênh mà consumer có thể kiểm tra và cập nhật hồ sơ phát hành.

Thu hồi khóa không xóa các chữ ký đã tạo và không tự sửa artifact đã phát hành. Nó cung cấp thông tin rằng khóa không còn nên được tin cậy theo trạng thái thu hồi. Cách đánh giá chữ ký lịch sử phụ thuộc thời điểm, bằng chứng thời gian và chính sách của consumer.

## 10. Checklist trước khi ký và phát hành

| Hạng mục | Câu hỏi cần xác nhận |
|---|---|
Khóa được chọn | Fingerprint đầy đủ đúng với khóa phát hành đã được tổ chức phê duyệt? |
Capability | Khóa hoặc subkey có quyền ký và còn hiệu lực? |
Passphrase | Được bảo vệ, không nằm trong source code, log hoặc command history? |
Private key | Chỉ maintainer/job release có quyền truy cập? Backup được mã hóa và có quy trình khôi phục? |
Public key | Được công bố qua kênh tin cậy và consumer có thể đối chiếu fingerprint? |
Artifact | Đúng version/GAV, đúng nội dung, không bị thay đổi sau khi ký? |
Chữ ký | Các file chữ ký tương ứng với đúng artifact và xác minh thành công? |
Namespace | Namespace đã được xác minh độc lập với việc ký? |
CI/CD | Secret chỉ cấp cho job release được bảo vệ; log không chứa dữ liệu nhạy cảm? |
Khôi phục | Có phương án gia hạn, thu hồi, thay khóa và xử lý sự cố? |

Một luồng release mẫu:

```text
Build artifact
     |
     v
Kiểm tra nội dung và metadata
     |
     v
Chọn private key hợp lệ
     |
     v
Mở khóa bằng passphrase theo cơ chế bảo vệ
     |
     v
Ký artifact và POM
     |
     v
Xác minh chữ ký bằng public key
     |
     v
Upload theo quy trình Maven Central
     |
     v
Consumer tải artifact + signature + public key
```

## 11. Bài tập tự kiểm tra

**Bài 1.** Một nhóm muốn consumer xác minh chữ ký của `library-1.0.0.jar`. Nhóm cần cung cấp khóa nào?

**Đáp án:** Public key tương ứng với private key đã ký artifact. Consumer không cần và không được nhận private key hoặc passphrase.

**Bài 2.** Một file private key đã được mã hóa bằng passphrase bị sao chép khỏi máy phát hành. Điều đó có nghĩa kẻ tấn công chắc chắn ký được artifact ngay không?

**Đáp án:** Không thể kết luận chắc chắn nếu chưa biết passphrase và trạng thái khóa. Tuy nhiên, file private key bị lộ là sự cố nghiêm trọng; cần đánh giá nguy cơ, bảo vệ passphrase, kiểm tra khóa có đang mở trong agent hay không và cân nhắc thu hồi/đổi khóa.

**Bài 3.** GnuPG báo chữ ký hợp lệ. Điều này có chứng minh domain trong `groupId` thuộc tổ chức phát hành không?

**Đáp án:** Không. Chữ ký chỉ kiểm tra quan hệ giữa dữ liệu, chữ ký và public key. Quyền sở hữu namespace cần được xác minh bằng quy trình riêng.

**Bài 4.** Vì sao không nên công bố chỉ key ID ngắn mà không có fingerprint?

**Đáp án:** Key ID ngắn có thể không đủ để nhận diện duy nhất khóa. Fingerprint đầy đủ giúp đối chiếu chính xác public key qua kênh tin cậy.

**Bài 5.** Nếu passphrase bị lộ nhưng private key chưa bị đánh cắp thì có thể bỏ qua sự cố không?

**Đáp án:** Không. Phải xác định passphrase có thể mở khóa nào, có backup hoặc agent nào đang sử dụng private key, thu hồi bí mật bị lộ và đánh giá khả năng khóa đã bị truy cập. Mức xử lý phụ thuộc phạm vi ảnh hưởng thực tế.

## 12. Nguyên tắc cần duy trì

Hãy xem **public key là thông tin để xác minh**, **private key là quyền tạo chữ ký**, còn **passphrase là bí mật bảo vệ việc sử dụng private key**. Công bố fingerprint qua kênh đáng tin cậy, giữ khóa riêng trong môi trường kiểm soát, quản lý passphrase bằng secret mechanism phù hợp và chuẩn bị phương án thu hồi/đổi khóa. Khi ký artifact Maven Central, luôn kiểm tra chữ ký trên đúng file đã phát hành và quản lý riêng namespace verification, publishing credential, checksum và chữ ký số.
