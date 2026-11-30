# Quản lý khóa dùng trong CI và kế hoạch thay khóa

## 1. Vì sao quản lý khóa là một phần của quy trình phát hành?

Khi publisher ký artifact để phát hành lên Maven Central, chữ ký chỉ có ý nghĩa nếu private key được kiểm soát xuyên suốt vòng đời build. Nếu khóa bị lộ, người khác có thể tạo chữ ký mới mang danh tính khóa đó. Nếu khóa bị mất hoặc hết hạn mà không có kế hoạch thay thế, nhóm có thể không ký được release tiếp theo. Nếu pipeline ký nhầm bằng khóa cũ hoặc không xác minh fingerprint, consumer có thể nhận artifact khó xác thực nguồn gốc.

Một quy trình phát hành thư viện JVM cần quản lý ít nhất hai loại credential độc lập:

- **Publishing token:** xác thực publisher với Central Publisher Portal để gửi bundle.
- **Private signing key:** ký POM, JAR và các tệp phát hành theo yêu cầu, để consumer có thể kiểm tra chữ ký.

Bài này tập trung vào **private signing key** trong môi trường CI/CD: nơi lưu, cách cấp cho job ký, cách giới hạn quyền truy cập, cách theo dõi hạn khóa, và cách chuyển sang khóa mới khi cần. Publishing token vẫn phải được quản lý riêng; thay khóa ký không tự động thay token upload.

Sau bài học, người học có thể thiết kế luồng ký cho pipeline, phân biệt hết hạn với lộ khóa, lập kế hoạch chuyển khóa có giai đoạn chồng lấp, xử lý tình huống compromise và kiểm tra tính liên tục của chữ ký sau khi phát hành.

## 2. Mô hình khóa và thông tin cần quản lý

### 2.1. Private key, public key và fingerprint

OpenPGP sử dụng cặp khóa:

- **Private key:** phần bí mật dùng tạo chữ ký. Chỉ publisher hoặc signing service được ủy quyền mới được sử dụng.
- **Public key:** phần có thể phân phối cho consumer để xác minh chữ ký.
- **Fingerprint:** định danh mật mã của khóa công khai. Đây là thông tin cần đối chiếu khi xác nhận một khóa thực sự thuộc publisher mong muốn.
- **Key ID:** dạng định danh ngắn hơn, tiện cho một số lệnh và công cụ, nhưng không nên dùng thay fingerprint đầy đủ trong quy trình xác minh danh tính.
- **Passphrase:** bảo vệ private key khi lưu trữ hoặc khi công cụ mở khóa để ký; passphrase không thay thế private key.

Một chữ ký hợp lệ chỉ cho biết chữ ký phù hợp với public key đã dùng kiểm tra. Consumer vẫn cần xác nhận fingerprint của public key qua một kênh đáng tin cậy, độc lập với nơi tải artifact.

### 2.2. Hồ sơ vòng đời khóa

Mỗi khóa dùng cho phát hành nên có hồ sơ quản lý:

| Trường | Nội dung cần ghi |
| --- | --- |
| Fingerprint đầy đủ | Định danh khóa được phép ký release |
| Chủ sở hữu | Cá nhân, nhóm hoặc tổ chức chịu trách nhiệm |
| Mục đích | Ký artifact Maven Central, môi trường hoặc sản phẩm nào |
| Ngày tạo | Thời điểm khóa bắt đầu được quản lý |
| Ngày hết hạn | Thời điểm cần gia hạn hoặc thay thế |
| Nơi lưu private key | Secret manager, KMS/HSM tương thích hoặc môi trường ký riêng |
| Người/quy trình được phép dùng | Nhóm release và job CI được cấp quyền |
| Public key distribution | Keyserver hoặc kênh chính thức công bố fingerprint |
| Trạng thái | Active, retiring, expired, revoked hoặc compromised |
| Release đã ký | GAV, phiên bản, commit/build ID và fingerprint dùng ký |

Hồ sơ này giúp nhóm truy vết release nào được ký bởi khóa nào, ai chịu trách nhiệm khóa, khóa còn được phép dùng hay không và cần thông báo gì khi thay đổi.

### 2.3. Khóa chính và signing subkey

OpenPGP có thể tổ chức một khóa chính cùng các subkey với mục đích riêng. Một số tổ chức giữ khóa chính ở môi trường offline để quản lý danh tính và dùng subkey chuyên cho việc ký trong CI. Cách này có thể giảm mức độ tiếp xúc của khóa chính, nhưng chỉ nên áp dụng khi công cụ ký và yêu cầu phát hành của hệ thống đích hỗ trợ đúng cấu trúc đó.

Trước khi đưa subkey vào pipeline, phải kiểm tra fingerprint/khóa thực sự tạo chữ ký, khả năng consumer xác minh, cách công bố public key và yêu cầu hiện hành của Maven Central. Không giả định mọi plugin, GPG agent hoặc validator đều xử lý subkey giống nhau. Nếu chưa có quy trình thử nghiệm đầy đủ, dùng mô hình khóa đã được tổ chức xác nhận tương thích.

## 3. Thiết kế nơi lưu và cấp private key cho CI

### 3.1. Ưu tiên kho bí mật có kiểm soát

Private key và passphrase không được lưu trong source repository, POM, Gradle build file, Docker image công khai, log hoặc cache dùng chung. Nơi lưu phù hợp có thể là:

- Secret manager của nền tảng CI/CD, với quyền truy cập theo environment hoặc protected release workflow.
- Vault/KMS hoặc dịch vụ quản lý khóa mà công cụ ký có thể tích hợp.
- Signing service riêng, nơi pipeline gửi artifact cần ký và nhận lại chữ ký mà không trực tiếp tải private key.
- Hệ thống HSM hoặc thiết bị phần cứng tương thích nếu chính sách tổ chức yêu cầu private key không xuất khỏi thiết bị.

Chọn cách lưu phải dựa trên khả năng tích hợp OpenPGP, quy trình backup/khôi phục, audit log và khả năng giới hạn quyền. Không phải KMS/HSM nào cũng hỗ trợ trực tiếp định dạng hoặc thuật toán OpenPGP mà plugin Maven/Gradle đang sử dụng; cần xác minh bằng thử nghiệm thực tế.

### 3.2. Chỉ cấp khóa cho job phát hành đáng tin cậy

Không cấp private key cho mọi build. Một thiết kế phổ biến:

1. Pull request từ fork hoặc nhánh chưa tin cậy chỉ được chạy build/test, không được nhận signing secret.
2. Job phát hành chỉ chạy từ tag hoặc nhánh release được bảo vệ.
3. Quyền truy cập secret gắn với environment release và người được phép phê duyệt.
4. Job ký chạy trên runner cô lập, có thời gian tồn tại ngắn và không dùng lại workspace của job không tin cậy.
5. Chỉ bước ký nhận private key; các bước compile/test thông thường không cần biết khóa.
6. Log không được in nội dung secret, private key, passphrase hoặc biến môi trường nhạy cảm.

Nếu nền tảng CI hỗ trợ OIDC để lấy secret ngắn hạn từ secret manager, có thể dùng cơ chế đó thay cho credential lưu dài hạn trong cấu hình pipeline. Quyền OIDC phải giới hạn theo repository, workflow, branch/tag và environment; không cấp một identity rộng cho mọi pipeline.

### 3.3. Dùng GPG home tạm thời trên runner

Nếu plugin cần GnuPG cục bộ, một cách thực hiện là tạo thư mục GPG riêng cho job, import private key từ secret store vào đó, ký, rồi xóa thư mục khi kết thúc. Ví dụ khái niệm trên shell POSIX:

```bash
export GNUPGHOME="$(mktemp -d)"
chmod 700 "$GNUPGHOME"
trap 'rm -rf "$GNUPGHOME"; rm -f "$SIGNING_KEY_FILE"' EXIT

# Import key từ file tạm được inject bởi secret manager
gpg --batch --import "$SIGNING_KEY_FILE"

# Kiểm tra fingerprint và khả năng sử dụng khóa trước khi ký
gpg --list-secret-keys --keyid-format long

# Plugin/build ký các artifact trong bước release

# Trap cleanup sẽ xóa GPG home và file private key khi job kết thúc,
# kể cả khi bước build hoặc ký trả về lỗi.
```

Đây là minh họa cho runner Linux/macOS. Trên Windows cần dùng cơ chế tạo thư mục tạm, ACL và xóa tệp phù hợp với runner. Lệnh cleanup nên được đặt trong khối luôn chạy khi job kết thúc, kể cả khi build hoặc ký thất bại.

Không lưu private key trong workspace có thể được upload làm artifact CI, cache hoặc snapshot debug. Nếu runner bị tái sử dụng, cần đảm bảo keyring và tệp tạm đã được xóa trước khi runner nhận job tiếp theo.

### 3.4. Bảo vệ passphrase và GPG agent

Passphrase phải được cấp từ secret manager, không ghi trực tiếp vào lệnh shell hoặc tham số dòng lệnh có thể xuất hiện trong process list. Ưu tiên cơ chế pinentry/agent hoặc passphrase input được plugin và môi trường runner hỗ trợ. Nếu cần dùng file tạm, giới hạn quyền đọc, thời gian tồn tại và xóa trong cleanup.

GPG agent có thể giữ trạng thái mở khóa trong thời gian nhất định. Với runner dùng chung, hãy kiểm tra thời gian cache, socket và home directory để tránh job sau sử dụng lại trạng thái của job trước. Với runner tạm thời, kết thúc agent và xóa GPG home sau khi ký.

Không bật debug logging của plugin hoặc GPG trong pipeline release nếu log có thể ghi ra thông tin nhạy cảm. Khi cần điều tra, hãy dùng log đã lọc và kiểm tra cấu hình che secret trước khi chia sẻ.

## 4. Phân tách quyền và kiểm soát thay đổi

### 4.1. Nguyên tắc quyền tối thiểu

Quyền ký nên được cấp cho ít người và ít job nhất có thể:

- Người phát triển thông thường có quyền build/test nhưng không có quyền đọc private key.
- Người duy trì release có thể khởi tạo release workflow theo chính sách.
- Job ký có thể sử dụng khóa nhưng không nhất thiết được quyền quản trị hoặc thay đổi secret.
- Admin khóa quản lý vòng đời, backup và thu hồi nhưng không cần trực tiếp thực hiện mọi lần phát hành.
- Consumer chỉ nhận public key; không có quyền truy cập signing secret.

Tách vai trò giúp giảm nguy cơ một token bị lộ hoặc một pipeline bị chiếm quyền có thể vừa thay đổi mã nguồn, vừa đọc khóa, vừa phát hành artifact mà không có kiểm soát thứ hai.

### 4.2. Phê duyệt và audit

Đối với release quan trọng, nên có kiểm soát:

1. Tag release được tạo từ commit đã review.
2. CI xác minh tag/commit và trạng thái test.
3. Người có thẩm quyền phê duyệt environment phát hành.
4. Job ký ghi nhận fingerprint khóa, GAV, commit SHA và build ID.
5. Job upload sử dụng publishing token riêng và ghi nhận deployment ID/trạng thái Portal.
6. Log audit không chứa private key, passphrase hoặc token thô.

Audit record nên cho phép truy vết **ai phê duyệt, workflow nào chạy, artifact nào được ký, khóa nào đã dùng và deployment nào được gửi**. Fingerprint là dữ liệu định danh có thể ghi log; private key không bao giờ được ghi log.

### 4.3. Không ký lại artifact sau khi đã thay đổi

Chữ ký detached được tính trên nội dung tệp. Nếu publisher chỉnh sửa POM, JAR, Sources JAR hoặc Javadoc JAR sau khi ký, chữ ký cũ không còn khớp với nội dung mới.

Vì vậy, trình tự phải là:

1. Build artifact cuối cùng.
2. Kiểm tra nội dung, metadata và checksum.
3. Ký chính xác những tệp sẽ được upload.
4. Xác minh chữ ký cục bộ.
5. Tạo bundle và upload mà không sửa nội dung các tệp đã ký.

Nếu có thay đổi sau ký, phải tạo lại chữ ký cho tệp đã thay đổi và kiểm tra lại toàn bộ bundle. Không tái sử dụng chữ ký từ build trước.

## 5. Theo dõi hạn khóa và chuẩn bị thay khóa

### 5.1. Lập lịch kiểm tra trước ngày hết hạn

Không chờ tới ngày phát hành mới kiểm tra khóa. Nhóm nên tự động nhắc trước các mốc, ví dụ 90 ngày, 60 ngày và 30 ngày trước hạn. Đây là lịch minh họa; thời gian thực tế phụ thuộc chính sách tổ chức và quy trình phê duyệt.

Mỗi lần kiểm tra cần xác nhận:

- Khóa chưa hết hạn và có đúng mục đích signing.
- Private key còn truy cập được trong signing environment.
- Passphrase hoặc cơ chế mở khóa hoạt động.
- Public key và fingerprint được công bố có thể lấy lại.
- Pipeline tạo được chữ ký hợp lệ trên một artifact thử nghiệm.
- Có kế hoạch thay khóa và người chịu trách nhiệm nếu thời hạn sắp tới.

Có thể xem thông tin khóa bằng:

```bash
gpg --list-keys --keyid-format long
gpg --list-secret-keys --keyid-format long
gpg --fingerprint YOUR_KEY_ID
```

Không chỉ nhìn tên UID hoặc key ID ngắn. Ghi lại fingerprint đầy đủ, thời hạn, trạng thái và khả năng ký. Cần phân biệt hết hạn của khóa với hết hạn của token Portal; hai lịch theo dõi độc lập.

### 5.2. Kế hoạch rollover thông thường

Khi khóa sắp hết hạn hoặc tổ chức chủ động luân chuyển khóa, nên thực hiện chuyển đổi có giai đoạn chồng lấp:

1. **Chuẩn bị:** tạo khóa mới trong môi trường được phê duyệt; kiểm tra thuật toán, key usage, thời hạn và khả năng ký với plugin.
2. **Công bố public key:** phân phối public key mới lên keyserver/kênh chính thức và công bố fingerprint qua website hoặc release documentation.
3. **Kiểm chứng:** chạy thử ký một artifact mẫu, xác minh bằng public key mới trong môi trường consumer độc lập.
4. **Cập nhật CI:** đưa private key mới vào secret manager, cập nhật key ID/fingerprint cấu hình và thử pipeline trên release candidate.
5. **Chuyển phát hành:** bắt đầu ký release mới bằng khóa mới; ghi nhận rõ phiên bản đầu tiên dùng fingerprint mới.
6. **Giữ khả năng xác minh lịch sử:** tiếp tục phân phối public key cũ để consumer kiểm tra release đã ký trước đây, trừ khi khóa cũ bị compromise và cần đánh dấu thu hồi.
7. **Ngừng sử dụng:** loại private key cũ khỏi job ký sau khi hoàn tất giai đoạn chuyển đổi và xác nhận không còn pipeline nào phụ thuộc.

Trong thời gian chồng lấp, không ký cùng một release bằng hai khóa chỉ để “cho chắc” trừ khi chính sách phát hành yêu cầu và công cụ hỗ trợ rõ ràng. Điều quan trọng là consumer biết fingerprint nào ký phiên bản nào.

### 5.3. Gia hạn khóa hay tạo khóa mới?

| Lựa chọn | Khi phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Gia hạn khóa hiện tại | Khóa vẫn được kiểm soát tốt, không có dấu hiệu compromise, danh tính và quy trình vẫn phù hợp | Cập nhật expiration, kiểm tra keyserver/public key và xác minh consumer vẫn nhận được thông tin mới |
| Tạo khóa mới | Thay đổi người sở hữu, chính sách thuật toán, môi trường ký, hoặc muốn tách lại quyền | Cần công bố fingerprint mới, cập nhật CI và giữ public key cũ cho chữ ký lịch sử |
| Thay signing subkey | Kiến trúc OpenPGP và công cụ cho phép tách khóa ký khỏi khóa chính | Phải xác minh subkey được công bố và được Central Portal/plugin/consumer chấp nhận |

Gia hạn expiration không sửa được khóa đã bị lộ. Nếu nghi ngờ compromise, phải coi đó là sự cố bảo mật và thực hiện quy trình thu hồi/thay thế, không đơn thuần gia hạn.

## 6. Xử lý khóa bị lộ, mất hoặc bị thu hồi

### 6.1. Khi private key bị nghi ngờ lộ

Nếu phát hiện private key có thể đã bị truy cập trái phép:

1. Dừng job ký và khóa quyền truy cập secret ngay lập tức.
2. Ngăn pipeline tự động phát hành bằng fingerprint đang bị nghi ngờ.
3. Xác định thời điểm sớm nhất khóa có thể đã bị lộ, các runner/job/repository có thể đã truy cập và các release liên quan.
4. Tạo khóa mới theo quy trình được phê duyệt.
5. Tạo và phân phối chứng thư thu hồi (revocation certificate) cho khóa cũ theo quy trình OpenPGP.
6. Công bố fingerprint mới, trạng thái khóa cũ và khoảng thời gian ảnh hưởng qua kênh chính thức.
7. Điều tra artifact đã ký trong khoảng bị ảnh hưởng; phối hợp với consumer và quy trình hỗ trợ để đưa ra khuyến nghị rõ ràng.

Không chỉ xóa secret khỏi CI rồi coi sự cố đã kết thúc. Nếu người khác đã sao chép private key, việc xóa bản của publisher không thu hồi được bản sao bên ngoài.

### 6.2. Thu hồi khác với hết hạn

- **Hết hạn (expired):** khóa đã vượt quá thời hạn được cấu hình. Việc hết hạn được xác định từ thông tin thời hạn của khóa.
- **Thu hồi (revoked):** chủ sở hữu hoặc người có thẩm quyền phát hành revocation để thông báo khóa không còn được tin cậy theo lý do đã nêu.
- **Compromised:** private key có thể đã bị người không được phép kiểm soát; đây là lý do nghiêm trọng để dừng sử dụng và thu hồi.
- **Mất khóa (lost):** publisher không còn truy cập private key. Nếu không có backup có thể khôi phục an toàn, cần tạo khóa mới; không thể tái tạo private key từ public key.

Hết hạn không nhất thiết có cùng ý nghĩa với compromise. Một chữ ký được tạo trước thời điểm khóa hết hạn có thể vẫn được kiểm tra về mặt mật mã nếu public key còn sẵn, nhưng chính sách tin cậy và công cụ xác minh có thể hiển thị cảnh báo hết hạn. Consumer cần đánh giá thời điểm ký, trạng thái khóa và nguồn công bố fingerprint.

Nếu khóa bị compromise, chữ ký cũ không tự động cho biết được tạo trước hay sau thời điểm kẻ tấn công có quyền sử dụng khóa. Dấu thời gian trong chữ ký không tự chứng minh thời điểm đó đáng tin cậy nếu không có cơ chế timestamp độc lập. Nhóm phải công bố rõ phạm vi release cần xem xét lại thay vì khẳng định mọi chữ ký lịch sử đều an toàn.

### 6.3. Tạo và lưu revocation certificate

Với GnuPG, có thể tạo revocation certificate cho khóa theo quy trình phù hợp:

```bash
gpg --output revoke.asc --gen-revoke YOUR_KEY_ID
```

Revocation certificate cần được lưu ở nơi an toàn, tách khỏi runner CI và có kiểm soát truy cập. Nó không phải private signing key, nhưng người có nó có thể phát hành thông báo thu hồi khóa. Không đưa revocation certificate lên repository công khai trước khi thực sự cần thu hồi.

Khi quyết định thu hồi, import/chuyển phát revocation theo quy trình GnuPG và phân phối cập nhật public key:

```bash
gpg --import revoke.asc
gpg --armor --export YOUR_KEY_ID > revoked-public-key.asc
```

Các lệnh là ví dụ khái niệm; cần xác nhận đúng key ID, keyring và trạng thái trước khi thực hiện trên khóa phát hành thật. Thu hồi là hành động ảnh hưởng lâu dài đến niềm tin của consumer, không chạy thử với khóa production.

### 6.4. Khôi phục sau sự cố

Sau khi khóa mới được thiết lập:

- Kiểm tra tất cả workflow, runner, secret store, máy developer và bản backup từng có private key cũ.
- Thu hồi hoặc xóa credential cũ theo chính sách, kiểm tra cache và log để không còn bản sao ngoài dự kiến.
- Cập nhật public key/fingerprint mới ở các kênh chính thức và trong tài liệu phát hành.
- Tạo release mới với GAV/version mới nếu cần sửa hoặc thay thế artifact đã công bố. Không giả định có thể ghi đè artifact bất biến trên Maven Central.
- Công bố release nào được ký bằng khóa nào và khuyến nghị consumer cần làm gì.

## 7. Kiểm chứng tính liên tục của chữ ký

### 7.1. Xác minh artifact trước và sau rollover

Trước khi chuyển khóa, chuẩn bị một bộ kiểm tra:

1. Chọn một artifact đã phát hành bằng khóa cũ và public key cũ.
2. Xác minh chữ ký cũ trong môi trường sạch.
3. Ký một artifact thử nghiệm bằng khóa mới.
4. Xác minh chữ ký mới bằng public key mới.
5. Kiểm tra fingerprint mà GPG báo khớp với fingerprint đã công bố.
6. Xác minh pipeline ghi nhận đúng fingerprint và không vô tình dùng lại khóa cũ.

Ví dụ xác minh:

```bash
gpg --verify report-core-1.3.2.jar.asc report-core-1.3.2.jar
gpg --verify report-core-1.4.0.jar.asc report-core-1.4.0.jar
```

Lệnh thứ nhất và thứ hai chỉ thành công khi public key tương ứng có sẵn trong keyring và chữ ký khớp với đúng tệp. Nếu artifact đã thay đổi sau ký, chữ ký sẽ không còn hợp lệ.

### 7.2. Ghi nhận release provenance

Mỗi release nên có một bản ghi provenance tối thiểu:

| Trường | Ví dụ |
| --- | --- |
| GAV | `com.example:report-core:1.4.0` |
| Source commit | Commit SHA của mã nguồn đã build |
| CI run | Workflow ID/build number |
| Build tool/JDK | Maven/Gradle và JDK sử dụng |
| Artifact checksum | SHA-256 của từng tệp phát hành |
| Signing fingerprint | Fingerprint khóa đã ký |
| Portal deployment | Deployment ID/trạng thái publish |
| Thời điểm | Timestamp từ hệ thống CI/Portal |

Checksum giúp đối chiếu nội dung tệp; chữ ký giúp kiểm tra tệp có chữ ký tương ứng với khóa; provenance giúp truy vết quá trình tạo artifact. Không cơ chế nào trong ba cơ chế thay thế hoàn toàn hai cơ chế còn lại.

## 8. Ví dụ kế hoạch rollover theo thời gian

Giả sử khóa ký hiện tại `K1` hết hạn sau 90 ngày. Nhóm muốn dùng khóa `K2` cho các release mới:

| Thời điểm | Hành động | Kết quả cần có |
| --- | --- | --- |
| T-90 ngày | Kiểm tra hạn K1, tạo K2 trong môi trường được phê duyệt | K2 có fingerprint, expiration và chủ sở hữu rõ ràng |
| T-75 ngày | Công bố public key K2 và fingerprint | Consumer có thể lấy và xác minh K2 |
| T-60 ngày | Thử ký artifact mẫu bằng K2 trên CI | Chữ ký hợp lệ, job chỉ dùng K2 khi được cấu hình |
| T-45 ngày | Chuyển release candidate sang K2, kiểm tra consumer độc lập | Artifact thử nghiệm được xác minh bằng public key K2 |
| T-30 ngày | Dùng K2 cho release mới, ghi rõ fingerprint trong provenance | Release mới có thể truy vết khóa |
| T-0 | Ngừng cấp K1 cho pipeline ký mới nếu không còn phụ thuộc | K1 chỉ còn được giữ public key để xác minh lịch sử |

Mốc thời gian chỉ là ví dụ. Nếu K1 bị compromise, không chờ đến T-0; phải dừng sử dụng và xử lý sự cố ngay.

## 9. Checklist quản lý khóa trong CI/CD

Trước khi bật job ký release:

- [ ] Private key nằm trong secret manager, KMS/HSM hoặc signing service được phê duyệt.
- [ ] Passphrase được quản lý riêng và không xuất hiện trong lệnh/log.
- [ ] Chỉ protected release workflow/environment được truy cập signing secret.
- [ ] Pull request từ fork hoặc nhánh không tin cậy không nhận private key.
- [ ] Runner ký cô lập, GPG home tạm và cleanup được thực thi kể cả khi job thất bại.
- [ ] Fingerprint đầy đủ của khóa được xác nhận trước khi ký.
- [ ] Public key và fingerprint đã được công bố qua kênh chính thức.
- [ ] Ngày hết hạn, người phụ trách và kế hoạch rollover được ghi nhận.
- [ ] Revocation certificate được lưu riêng, có kiểm soát.
- [ ] Pipeline ghi lại GAV, commit, build ID, checksum và fingerprint.
- [ ] Artifact không bị sửa sau khi ký.
- [ ] Consumer test xác minh được chữ ký bằng public key đã công bố.

## 10. Bài thực hành và câu hỏi tự đánh giá

### Bài 1 — thiết kế vùng ký trong CI

Một dự án dùng Maven, Central Publisher Portal và GPG. Hãy vẽ pipeline gồm build/test, đóng gói, ký, xác minh chữ ký và upload. Đánh dấu job nào cần publishing token, job nào cần private key/passphrase, và job nào không được phép nhận bất kỳ signing secret nào.

### Bài 2 — lập kế hoạch thay khóa

Khóa `K1` sẽ hết hạn sau 45 ngày. Nhóm dự kiến phát hành hai phiên bản trong tháng tới. Hãy lập lịch tạo K2, công bố public key, thử ký trên CI, chuyển release sang K2, lưu public key K1 cho artifact lịch sử và gỡ K1 khỏi pipeline. Nêu bằng chứng cần lưu tại mỗi bước.

### Bài 3 — xử lý compromise

Một runner dùng chung bị xâm nhập và nhóm không chắc private key đã bị đọc hay chưa. Hãy xác định hành động đầu tiên, cách ngăn release tiếp tục dùng K1, thông tin cần thu thập, cách tạo/thu hồi khóa và cách thông báo cho consumer về các release có thể bị ảnh hưởng.

### Câu hỏi tự đánh giá

1. Vì sao private signing key và publishing token cần được lưu, cấp quyền và luân chuyển độc lập?
2. Vì sao không nên cấp private key cho job build từ pull request không tin cậy?
3. GPG home tạm thời giúp giảm rủi ro nào trên runner?
4. Fingerprint đầy đủ khác key ID ngắn ở mục đích kiểm tra ra sao?
5. Gia hạn khóa khác với tạo khóa mới và thu hồi khóa như thế nào?
6. Vì sao một chữ ký hợp lệ không tự chứng minh public key thuộc đúng publisher?
7. Khi private key bị compromise, vì sao không thể chỉ xóa secret trong CI rồi tiếp tục dùng khóa?
8. Vì sao cần giữ public key cũ để xác minh release lịch sử trong trường hợp khóa cũ không bị compromise?

Quản lý khóa tốt giúp mỗi release có thể truy vết được, consumer có thể xác minh chữ ký và nhóm phát hành có thể thay khóa mà không làm đứt gãy khả năng kiểm chứng. Đây là một phần của trách nhiệm phân phối thư viện JVM có nguồn gốc rõ ràng qua Maven Central.
