# Chuẩn bị phản ứng khi khóa ký, token hoặc tài khoản phát hành bị lộ

Khóa OpenPGP, user token của Central Portal và tài khoản quản lý namespace bảo vệ những phần khác nhau của quy trình phát hành thư viện. Khi một trong các thông tin này bị lộ, kẻ tấn công có thể ký artifact giả, upload deployment trái phép hoặc chiếm quyền quản lý namespace. Nếu nhiều thông tin cùng bị lộ, họ có thể tạo một bản phát hành trông hợp lệ cả về chữ ký lẫn nguồn phát hành.

Phản ứng cần bắt đầu ngay khi có dấu hiệu đáng tin cậy về việc lộ credential. Không chờ xác nhận đã có hành vi lạm dụng mới thu hồi quyền. Đồng thời, phải giữ bằng chứng, xác định khoảng thời gian và tọa độ có thể bị ảnh hưởng, khôi phục đường phát hành sạch và thông báo cho consumer khi có nguy cơ artifact bị giả mạo.

Bài học thuộc chương **An toàn chuỗi cung ứng** trong module quản lý artifact Maven Central. Module hướng dẫn quy trình sử dụng và xuất bản thư viện JVM: định danh GAV, xác minh namespace, chuẩn bị POM, ký artifact và kiểm chứng bản phát hành bằng Maven, Gradle cùng CI/CD.

Sau bài học, bạn có thể:

- Phân biệt tác động khi lộ khóa ký, Central Portal token hoặc tài khoản phát hành.
- Kích hoạt incident response, cô lập pipeline và bảo toàn bằng chứng.
- Thu hồi khóa OpenPGP hoặc signing subkey đúng cách.
- Thu hồi và thay thế Portal token, xử lý tài khoản hoặc thành viên bị chiếm quyền.
- Kiểm tra deployment, GAV, chữ ký, digest và workflow có thể bị ảnh hưởng.
- Xử lý artifact đã công khai theo chính sách bất biến của Maven Central.
- Khôi phục phát hành an toàn và thông báo cho consumer.

## 1. Hiểu ba loại thông tin cần bảo vệ

Các thông tin này không thay thế cho nhau:

| Thành phần | Vai trò | Nếu bị lộ, kẻ tấn công có thể |
|---|---|---|
Khóa bí mật OpenPGP dùng ký | Tạo chữ ký cho POM, JAR và artifact phát hành | Tạo chữ ký có vẻ đến từ chủ khóa, ký nội dung độc hại hoặc giả mạo bản build |
Central Portal user token | Xác thực request upload/publish | Upload deployment vào namespace mà tài khoản có quyền, tùy quyền được cấp |
Tài khoản Central Portal | Đăng nhập và quản lý organization, namespace, thành viên, token | Tạo/thu hồi token, thay đổi thành viên/quyền hoặc thao tác phát hành theo vai trò |
CI/CD secret store | Cấp credential cho workflow | Lộ token/khóa cho job không đáng tin hoặc người có quyền sửa workflow |
Runner và build agent | Thực thi build, ký và upload | Đọc secret trong môi trường chạy, thay artifact trước ký hoặc lấy credential từ tiến trình |

### Tác động theo tình huống

| Sự cố | Rủi ro chính | Việc cần ưu tiên |
|---|---|---|
Chỉ lộ Portal token | Upload/publish trái phép bằng quyền của token | Thu hồi token, dừng job publish, kiểm tra deployment và audit trail |
Chỉ lộ khóa ký | Ký artifact giả, làm giảm độ tin cậy của chữ ký | Thu hồi khóa/subkey, thay khóa và xác định chữ ký trong khoảng phơi nhiễm |
Lộ tài khoản Portal | Tạo token mới, thay đổi quyền, chiếm namespace hoặc publish | Khóa quyền truy cập, khôi phục identity, kiểm tra thành viên và audit log |
Lộ runner hoặc workflow | Có thể đọc token/khóa và sửa artifact trước khi ký | Cô lập runner, vô hiệu hóa workflow, rà soát code và rotate mọi secret runner từng truy cập |
Lộ đồng thời token và khóa | Có thể vừa publish vừa tạo chữ ký tương ứng | Xử lý như sự cố chuỗi cung ứng nghiêm trọng, dừng phát hành và điều tra toàn bộ GAV |

Một token bị lộ không tự động chứng minh khóa ký cũng bị lộ. Ngược lại, khóa ký bị lộ không tự cấp quyền upload. Tuy nhiên, nếu cả hai từng có mặt trong cùng runner hoặc workflow bị xâm nhập, phải đánh giá cả hai như đã bị ảnh hưởng cho đến khi chứng minh được phạm vi hẹp hơn.

## 2. Khi nào phải kích hoạt incident response?

Không cần đợi có artifact độc hại xuất hiện. Kích hoạt quy trình khi có một trong các tín hiệu:

- Secret scanning phát hiện Portal token hoặc private key trong repository, pull request, log hay package.
- Token, khóa ký hoặc file settings bị gửi nhầm vào issue, chat, ticket hoặc email.
- Runner không rõ nguồn gốc, build agent bị xâm nhập hoặc workflow chạy code không tin cậy khi có secret.
- Có đăng nhập, token creation, thay đổi quyền, thành viên hoặc namespace bất thường.
- Có deployment lạ, GAV không nằm trong kế hoạch release, tag không rõ nguồn gốc hoặc chữ ký dùng fingerprint không được phê duyệt.
- Consumer báo artifact có hash, chữ ký hoặc nội dung khác với bản phát hành đã công bố.
- Nhân viên có quyền phát hành rời tổ chức nhưng token, quyền namespace hoặc khóa chưa được thu hồi.

Nếu bí mật xuất hiện trong log công khai, coi credential đã bị lộ ngay cả khi log đã được xóa. Xóa bản hiển thị không làm token hoặc private key mất hiệu lực.

## 3. Kích hoạt và phân loại sự cố

Người phát hiện cần báo ngay cho incident commander hoặc đầu mối security, release engineering và owner của namespace. Chỉ định một người điều phối để giữ timeline và quyết định trạng thái phát hành.

### Mức độ ưu tiên tham khảo

| Mức | Điều kiện | Hành động |
|---|---|---|
SEV-1 — nghiêm trọng | Tài khoản/namespace bị chiếm quyền; token và khóa ký cùng lộ; có artifact trái phép đã publish | Dừng mọi release, cô lập pipeline, thu hồi credential, báo security/legal/comms và liên hệ Central Support |
SEV-2 — cao | Private signing key hoặc Portal token bị lộ có bằng chứng; chưa thấy artifact trái phép | Dừng publish liên quan, thu hồi ngay credential, kiểm tra deployment và audit log |
SEV-3 — có khả năng | Secret xuất hiện ở vị trí hạn chế nhưng chưa xác định ai truy cập; runner hoặc workflow có dấu hiệu bất thường | Cô lập nguồn phơi nhiễm, rotate theo nguyên tắc thận trọng và điều tra |
SEV-4 — phòng ngừa | Phát hiện credential cũ không còn dùng, thành viên nghỉ việc hoặc quy trình lưu khóa không an toàn | Thu hồi theo change plan, kiểm tra quyền và cải thiện kiểm soát |

Mức độ có thể tăng khi phát hiện thêm dấu hiệu. Không hạ mức chỉ vì chưa tìm thấy deployment đáng ngờ; log có thể thiếu hoặc thời gian lưu không đủ.

## 4. Hành động tức thời: cô lập nhưng giữ bằng chứng

Trong những phút đầu, mục tiêu là ngăn credential tiếp tục bị sử dụng và giữ đủ dữ liệu để xác định phạm vi.

1. **Mở incident record.** Ghi người báo, thời điểm phát hiện UTC, loại credential, nơi phát hiện và người điều phối.
2. **Dừng phát hành tự động.** Tạm khóa workflow release, schedule, webhook hoặc job publish có thể truy cập credential.
3. **Cô lập runner đáng ngờ.** Ngừng nhận job mới; giữ snapshot/log theo quy trình điều tra trước khi xóa hoặc tái tạo runner.
4. **Bảo toàn bằng chứng.** Export audit log, workflow run, deployment ID, log upload, commit/tag, artifact digest và ảnh chụp các trạng thái liên quan.
5. **Thu hồi credential bị lộ.** Thực hiện ngay sau khi đã ghi nhận tối thiểu thông tin cần thiết; không để việc điều tra kéo dài thời gian token còn hiệu lực.
6. **Thông báo người có trách nhiệm.** Báo security lead, namespace owner, release manager và các nhóm có thể cần phối hợp thông tin tới consumer.

Nếu có hoạt động độc hại đang diễn ra, containment được ưu tiên. Việc bảo toàn bằng chứng cần diễn ra song song khi có thể; không trì hoãn thu hồi token chỉ để thu thập thêm log.

### Không làm mất dấu vết

- Không xóa workflow run, deployment lỗi hoặc log trước khi export bằng chứng.
- Không force-push hoặc rewrite Git history trước khi ghi nhận commit, actor và thời gian.
- Không xóa keyring, runner disk hoặc secret store version đang cần điều tra trước khi lưu bản phục vụ forensic.
- Không đăng private key, token hoặc passphrase vào ticket hỗ trợ để chứng minh danh tính.
- Không drop deployment `FAILED` nếu đang cần Sonatype điều tra; các file deployment có thể hữu ích cho điều tra.

## 5. Phản ứng khi Central Portal token bị lộ

Central Portal yêu cầu user token để publish qua Portal API. Token được tạo từ trang User Tokens của Central Portal; thông tin credential chỉ hiển thị khi tạo và không thể xem lại sau khi đóng hộp thoại. Token phải được quản lý như một secret có quyền phát hành.

### Thu hồi và thay thế

1. Tạm dừng mọi job publish dùng token bị ảnh hưởng.
2. Xác định token thuộc tài khoản nào, tên hiển thị, thời điểm tạo/hết hạn và nơi đã được cài đặt.
3. Mở trang User Tokens của Central Portal và dùng thao tác delete/revoke nếu giao diện hiện tại cung cấp. Nếu không thấy thao tác tự phục vụ, không chắc token đã mất hiệu lực hoặc nghi ngờ tài khoản bị chiếm quyền, liên hệ Central Support để yêu cầu thu hồi và chờ xác nhận. Trong lúc chờ, giữ pipeline publish ở trạng thái dừng.
4. Tạo token mới trong Central Portal sau khi tài khoản và namespace đã được bảo vệ.
5. Cập nhật secret store, Maven `settings.xml`, Gradle properties, CI environment và các hệ thống release liên quan.
6. Kiểm tra không còn bản token cũ trong repository, log, cache, runner, artifact hoặc máy cá nhân.
7. Chạy một publish test có kiểm soát sau khi xác minh quyền và workflow sạch.

**Xóa token khỏi GitHub Secrets hoặc secret manager không tự thu hồi token ở Central Portal.** Phải vô hiệu hóa credential phía nhà cung cấp, sau đó mới thay giá trị trong các nơi sử dụng.

### Nếu tài khoản Portal cũng bị chiếm

- Khôi phục mật khẩu qua trang đăng nhập Central Portal hoặc identity provider đã dùng để đăng nhập.
- Bảo vệ email, Google/GitHub/SSO account liên kết; đổi mật khẩu và bật MFA theo khả năng của nhà cung cấp identity.
- Thu hồi session, app password hoặc token đăng nhập theo khả năng của identity provider.
- Kiểm tra thành viên organization, lời mời đang chờ, vai trò Admin/Member và quyền namespace.
- Kiểm tra token mới được tạo, namespace mới được claim, thay đổi quyền và hoạt động publish không được nhận diện.
- Nếu tài khoản Admin bị chiếm, phối hợp Central Support; tài liệu Organization Management nêu Admin không thể tự suspend hoặc thay đổi quyền của Admin khác.

Nếu tài khoản bị nghi ngờ là một Member, Organization Admin có thể tạm suspend thành viên trong Portal. Người bị suspend mất quyền truy cập organization và không thể publish vào namespace thuộc organization đó. Nếu cần loại bỏ vĩnh viễn, Admin có thể remove member sau khi đã ghi nhận lý do và bằng chứng.

### Không gửi credential cho support

Central Support không bao giờ yêu cầu username/password, publishing token, PGP private key hoặc thông tin bí mật để xác minh. Sonatype nêu rõ nếu publisher gửi những thông tin đó cho Support, họ sẽ xem credential là đã bị compromise; password sẽ được reset và publisher token bị thu hồi. Khi mở ticket tại central-support@sonatype.com, chỉ gửi deployment ID, GAV, thời gian, log đã redacted và mô tả sự cố.

## 6. Phản ứng khi khóa ký OpenPGP bị lộ

Private key có thể được dùng để tạo chữ ký giả trông như được tạo bởi chủ khóa. Khi nghi ngờ key đã bị sao chép, coi key đó không còn đáng tin cho việc ký release mới, kể cả khi chưa có bằng chứng ai đã sử dụng.

### Xác định chính xác key material bị lộ

Ghi lại:

- Fingerprint của primary key và key ID.
- Có private primary key, signing subkey hay cả keyring bị lộ.
- Khóa nằm ở CI secret, file keyring, GnuPG home, hardware token, HSM hay máy developer.
- Ai và workflow nào có quyền đọc key.
- Khoảng thời gian key có thể bị truy cập.
- Các GAV, signature `.asc` và deployment được ký trong khoảng thời gian đó.

Nếu chỉ signing subkey bị lộ và primary key vẫn được bảo vệ, có thể thu hồi riêng subkey bằng primary key. Nếu primary private key bị lộ, mất kiểm soát hoặc không thể tin cậy, thu hồi toàn bộ OpenPGP certificate và chuyển sang key mới.

### Dùng revocation certificate

GnuPG tạo revocation certificate để chủ khóa có thể thông báo public key không còn được sử dụng. Nên tạo và lưu certificate từ lúc tạo khóa, tách khỏi nơi lưu private key. Khi xảy ra compromise:

1. Lấy revocation certificate từ kho lưu trữ ngoại tuyến đã được bảo vệ.
2. Kiểm tra fingerprint certificate khớp đúng key cần thu hồi.
3. Import revocation certificate vào keyring quản lý.
4. Export/cập nhật public key đã có thông tin revoked.
5. Phân phối bản public key đã revoked qua keyserver và các kênh chính thức của dự án.
6. Cập nhật tài liệu bảo mật để consumer biết fingerprint cũ không còn được dùng cho release mới.

Ví dụ thao tác tổng quát:

```sh
gpg --import revoke.asc
gpg --fingerprint OLD_KEY_ID
gpg --keyserver keyserver.ubuntu.com --send-keys OLD_KEY_ID
gpg --armor --export OLD_KEY_ID > old-public-key-revoked.asc
```

`revoke.asc` phải là revocation certificate hợp lệ của đúng khóa. Không gửi hoặc upload private key. Sau khi import, kiểm tra output và fingerprint trước khi phân phối public key đã revoked.

### Thu hồi riêng signing subkey

Nếu primary key còn an toàn nhưng signing subkey bị lộ, mở key trong GnuPG và chọn đúng subkey theo danh sách:

```text
gpg --edit-key PRIMARY_KEY_ID
gpg> list
gpg> key N
gpg> revkey
gpg> save
```

`N` là chỉ số subkey thực tế trong output của `list`; không sao chép một số mẫu cố định. Xác nhận fingerprint/key ID đang chọn là signing subkey bị lộ, không phải encryption subkey hoặc primary key. GnuPG cho phép revoke subkey bằng lệnh `revkey`; không dùng `delkey` để xóa dấu vết của subkey đã được phân phối.

Sau đó export và phân phối public key có thông tin revocation:

```sh
gpg --armor --export PRIMARY_KEY_ID > public-key-updated.asc
gpg --keyserver keyserver.ubuntu.com --send-keys PRIMARY_KEY_ID
```

Nếu primary private key cũng bị lộ, thu hồi toàn bộ key thay vì chỉ revoke signing subkey.

### Nếu không còn revocation certificate

- Nếu vẫn kiểm soát primary private key, tạo revocation certificate theo hướng dẫn GnuPG và lưu lại an toàn.
- Nếu primary key bị mất hoặc không thể dùng để tạo revocation, liên hệ người quản trị keyserver và các kênh phân phối public key theo quy trình của họ; không giả định có thể xóa public key khỏi mọi keyserver.
- Công bố fingerprint cũ và trạng thái compromise trên website/repository chính thức, release notes và security advisory của dự án.
- Tạo key mới, xác minh fingerprint qua một kênh độc lập và cập nhật thông tin xác thực cho consumer.

### Tạo và triển khai khóa thay thế

1. Tạo key mới trên máy ký sạch hoặc thiết bị bảo vệ khóa.
2. Lưu private key và passphrase trong HSM, hardware token hoặc secret/signing service được kiểm soát.
3. Tạo public key, ghi fingerprint và xác minh fingerprint qua kênh độc lập.
4. Phân phối public key tới keyserver mà Central hỗ trợ và trên kênh chính thức của dự án.
5. Cập nhật cấu hình Maven/Gradle/CI để ký bằng key mới.
6. Thực hiện build thử, ký một file kiểm tra và xác minh chữ ký từ một máy sạch.
7. Xác nhận toolchain và quy trình ký đáp ứng yêu cầu GPG hiện hành của Maven Central trước release đầu tiên bằng key mới.

Sonatype có tài liệu riêng về GPG và các yêu cầu xác minh chữ ký. Tài liệu này có lưu ý về khả năng tương thích của signing subkey với một số verifier Maven/Nexus; vì vậy, khi thay đổi cấu trúc key hoặc chuyển sang subkey, phải kiểm tra chính xác chữ ký do toolchain phát hành tạo ra và xác nhận nó được chấp nhận theo yêu cầu Central hiện hành.

## 7. Điều tra deployment và artifact có thể bị ảnh hưởng

Sau khi chặn credential, lập danh sách toàn bộ hoạt động phát hành trong khoảng thời gian phơi nhiễm. Không chỉ tìm artifact đã công khai; deployment chưa publish cũng có thể chứa nội dung độc hại.

### Kiểm tra Central Portal

- Lấy danh sách deployment, deployment ID, tên, PURL/GAV và thời điểm upload.
- So sánh trạng thái `PENDING`, `VALIDATING`, `VALIDATED`, `PUBLISHING`, `PUBLISHED`, `FAILED`.
- Xác định deployment do workflow/run nào tạo và token/tài khoản nào có thể đã thực hiện.
- Kiểm tra deployment không có trong lịch release hoặc do actor lạ tạo.
- Với deployment `VALIDATED` hoặc `FAILED` không được phép phát hành, bảo toàn thông tin trước; sau đó cân nhắc drop theo quy trình Portal.
- Với deployment `PUBLISHING` hoặc `PUBLISHED`, liên hệ Central Support ngay nếu nghi có nội dung trái phép; không giả định có thể tự hủy.

Nếu cần Sonatype hỗ trợ một deployment `FAILED`, không drop trước khi lưu bằng chứng vì file deployment có thể hữu ích cho điều tra.

### Kiểm tra artifact và chữ ký

Với từng GAV đáng ngờ, lưu:

- POM, JAR, sources/Javadoc JAR và các file `.asc`.
- SHA-256 của từng file tải từ Central.
- Fingerprint public key dùng để xác minh chữ ký.
- PURL, repository URL, version và thời điểm xuất hiện.
- Hash của artifact trong build output nội bộ và manifest release.

So sánh với artifact được build từ commit/tag tin cậy trên runner sạch. Chữ ký hợp lệ chỉ cho biết file được ký bằng private key tương ứng; nếu chính key bị lộ, chữ ký không đủ chứng minh artifact được phát hành bởi nhóm hợp pháp.

### Kiểm tra CI/CD và tài khoản

Rà soát:

- Workflow run lạ, tag/branch bất thường, pull request từ fork có chạy job dùng secret không.
- Thay đổi workflow, GitLab CI, Jenkinsfile, reusable workflow, action/plugin và script publish.
- Runner lạ, runner persistence, tiến trình nền, file thay đổi ngoài workspace và network egress.
- Secret được cấu hình ở repository, environment, organization/group và secret manager.
- Audit log: token creation, permission change, member invitation/removal, namespace access, role change và hoạt động publish.
- Credential còn lưu trong Maven `settings.xml`, Gradle user home, build cache, artifact, log, container image và máy developer.

GitHub khuyến nghị rà soát audit log, workflow run, code thay đổi và mọi credential mà run đáng ngờ có thể truy cập. Nếu secret đã xuất hiện trong log, phải rotate dù hệ thống có che một phần giá trị; redaction không bảo đảm mọi dạng biến đổi đều được che.

## 8. Đánh giá artifact đã công khai

Maven Central không cho phép chỉnh sửa hoặc xóa component sau khi đã công khai. Chính sách bất biến bảo đảm consumer có thể tải cùng nội dung cho cùng release version. Vì vậy, incident response phải chuyển sang đánh giá ảnh hưởng và phát hành version khắc phục.

### Xác định khoảng thời gian tin cậy

Lập timeline:

| Mốc | Ý nghĩa |
|---|---|
`T_last_known_good` | Lần cuối xác nhận khóa, token, tài khoản và runner chưa bị ảnh hưởng |
`T_first_exposure` | Thời điểm credential có thể đã bị lộ |
`T_first_suspicious_use` | Hành động lạ đầu tiên quan sát được |
`T_revoke` | Thời điểm token/key/account access đã bị vô hiệu hóa |
`T_clean_rebuild` | Lần build sạch đầu tiên bằng credential mới |

Nếu không biết chính xác thời điểm lộ, dùng khoảng thời gian rộng hơn và đánh dấu release trong khoảng đó là cần điều tra. Không tự gắn nhãn an toàn chỉ vì signature timestamp sớm hơn thời điểm phát hiện.

### Phân loại release

| Nhóm | Cách xử lý |
|---|---|
Build có commit, digest, runner và signature đều được chứng minh đáng tin trước `T_first_exposure` | Có thể giữ trong danh sách không bị ảnh hưởng, kèm bằng chứng |
Build trong khoảng credential có thể bị lộ | Đánh giá thủ công; so artifact với build tái lập và manifest tin cậy |
Deployment do actor lạ tạo hoặc digest không khớp | Coi là phát hành đáng ngờ; liên hệ Central Support và công bố advisory nếu đã public |
Release đã ký bằng key bị compromise trong khoảng phơi nhiễm | Cảnh báo consumer rằng chữ ký không đủ chứng minh nguồn gốc; cung cấp fingerprint mới và hướng dẫn nâng cấp |
Release không xác định được nguồn gốc | Coi là chưa xác minh; không tiếp tục quảng bá như bản phát hành đáng tin |

Việc public key bị revoke không xóa file `.asc` khỏi Central và cũng không thay thế thông báo tới consumer. Consumer cần cập nhật public key/revocation information và đánh giá các release theo khoảng thời gian ảnh hưởng.

## 9. Thông báo và hỗ trợ consumer

Nếu có khả năng artifact đã bị phát hành trái phép hoặc chữ ký không còn đáng tin, nhóm cần thông báo nhanh, rõ phạm vi và hướng dẫn hành động.

Thông báo bảo mật nên có:

- Tên thư viện, GAV/version và PURL bị ảnh hưởng.
- Khoảng thời gian có thể bị ảnh hưởng và mức độ chắc chắn.
- Fingerprint khóa ký cũ đã bị revoke hoặc không còn được tin cậy.
- Fingerprint khóa thay thế và nơi lấy public key chính thức.
- Version an toàn được khuyến nghị nâng cấp.
- Hướng dẫn kiểm tra dependency tree, cache và artifact đã tải.
- Biện pháp tạm thời nếu chưa có bản vá.
- Link advisory, kênh liên hệ và thời điểm cập nhật tiếp theo.

Không khẳng định toàn bộ artifact trong khoảng thời gian đều độc hại nếu chưa có bằng chứng. Hãy phân biệt rõ `confirmed affected`, `potentially affected` và `verified unaffected`.

### Consumer cần làm gì?

- Xác định các dự án đang dùng GAV/version trong advisory.
- Xóa hoặc cách ly artifact đáng ngờ khỏi cache/build image theo chính sách nội bộ.
- Nâng cấp sang version mới đã được phát hành và xác minh.
- Kiểm tra chữ ký với fingerprint mới qua kênh độc lập.
- Build lại ứng dụng và triển khai theo quy trình thay thế artifact.
- Lưu log và hash nếu cần điều tra pháp chứng.

Với dependency transitively resolved, dùng Maven `dependency:tree` hoặc Gradle `dependencies`/`dependencyInsight` để xác định module kéo artifact bị ảnh hưởng vào ứng dụng.

## 10. Khôi phục đường phát hành sạch

Chỉ mở lại publish khi đã xử lý nguyên nhân và có bằng chứng hệ thống sạch.

1. **Làm sạch nguồn.** Revert hoặc loại bỏ thay đổi workflow/script trái phép; review branch protection, tag protection và quyền merge.
2. **Thay credential.** Cập nhật token mới, key mới và quyền namespace tối thiểu.
3. **Làm sạch runner.** Hủy runner bị nghi xâm nhập theo quy trình forensic; tạo runner mới từ image đã kiểm chứng.
4. **Build lại từ nguồn tin cậy.** Dùng commit/tag được review, dependency đã khóa version/checksum và toolchain được pin.
5. **Ký trên môi trường sạch.** Dùng signer được kiểm soát; xác minh fingerprint và chữ ký.
6. **Kiểm tra bundle.** So GAV, POM, artifact digest, chữ ký, checksum và deployment contents.
7. **Publish có phê duyệt.** Bật manual approval cho lần phát hành đầu sau incident.
8. **Hậu kiểm.** Tải artifact từ Central, so digest, xác minh chữ ký và thử consumer build sạch.
9. **Theo dõi tăng cường.** Theo dõi token usage, audit log, deployment mới và thay đổi namespace trong giai đoạn sau khôi phục.

### Không tái sử dụng credential cũ

Không đưa private key cũ trở lại CI chỉ vì build mới thành công. Không tái sử dụng token đã bị lộ dù đã xóa khỏi log. Không bật lại runner cũ khi chưa có kết luận điều tra. Tất cả credential trong phạm vi có thể bị truy cập phải được thay mới hoặc chứng minh không bị ảnh hưởng.

## 11. Phòng ngừa tái diễn

### Bảo vệ khóa ký

- Giữ primary private key trong HSM, hardware token hoặc kho ngoại tuyến có kiểm soát.
- Chỉ đưa vật liệu ký tối thiểu vào signing service; tránh lưu private key lâu dài trong repository secret nếu có lựa chọn an toàn hơn.
- Tách quyền build khỏi quyền ký; build/test thông thường không cần private signing key.
- Bảo vệ passphrase và revocation certificate riêng biệt.
- Lập lịch kiểm tra expiration, fingerprint, quyền truy cập và quy trình thay khóa.
- Diễn tập revoke/rotate trước khi sự cố xảy ra.

### Bảo vệ Central Portal

- Dùng user token dành riêng cho publisher/service account; không chia sẻ token cá nhân qua chat.
- Đặt expiration phù hợp, đặt tên token theo workload và lưu inventory token.
- Tạo token mới khi có thay đổi nhân sự hoặc nghi ngờ exposure; xóa token không còn dùng.
- Dùng organization member role và namespace permissions ở mức tối thiểu.
- Có ít nhất hai Admin được quản lý an toàn để tránh phụ thuộc một tài khoản; bảo vệ tài khoản Admin bằng MFA và identity provider.
- Rà soát Organization Audit Logs và thành viên định kỳ.

### Bảo vệ CI/CD

- Chỉ cấp secret cho protected branch/tag và environment đã được phê duyệt.
- Không cấp Portal token hoặc signing key cho pull request từ fork.
- Tách job build/test khỏi job publish; chỉ job publish nhận credential.
- Pin action/plugin theo version hoặc commit đã kiểm tra; review thay đổi workflow.
- Dùng ephemeral runner hoặc runner được tái tạo sau mỗi job có secret nhạy cảm.
- Giới hạn network egress của signing/publishing job khi có thể.
- Mask secret bổ sung nhưng không coi masking là biện pháp bảo vệ chính.
- Bật audit log, secret scanning và retention đủ dài cho điều tra.

### Chuẩn bị trước sự cố

- Lưu sơ đồ credential: token nào nằm ở đâu, ai sở hữu, namespace nào được cấp.
- Lưu fingerprint key hiện tại, public key, revocation certificate và hướng dẫn rotation.
- Duy trì danh sách GAV, deployment ID, release owner và repository.
- Chuẩn bị contact tree: security, release engineering, namespace admin, Central Support và communications.
- Tạo mẫu advisory và checklist incident response.
- Diễn tập tình huống token lộ, key lộ và account takeover ít nhất theo chu kỳ tổ chức.

## 12. Ví dụ tình huống

### Tình huống A: Portal token xuất hiện trong log CI

Một workflow debug in toàn bộ environment ra log. Secret masking không che được token sau khi script chuyển token sang định dạng khác.

**Phản ứng:**

1. Dừng workflow và vô hiệu hóa token tại Central Portal.
2. Lưu run ID, log, commit và thời điểm token có thể bị đọc.
3. Kiểm tra deployment và audit trail trong khoảng thời gian phơi nhiễm.
4. Xóa log/artefact chứa secret theo chính sách sau khi đã giữ bằng chứng cần thiết.
5. Tạo token mới, cập nhật secret store và chạy publish test có phê duyệt.
6. Sửa script debug để không in environment và thêm kiểm tra secret scanning.

### Tình huống B: Signing key bị lấy từ runner

Runner tự host bị xâm nhập và attacker lấy được file private key cùng passphrase.

**Phản ứng:**

1. Cô lập runner và tắt các job có thể dùng key.
2. Thu hồi signing key bằng revocation certificate; nếu chỉ subkey bị lộ và primary key còn an toàn, revoke đúng subkey.
3. Phân phối public key đã revoked và công bố fingerprint cũ.
4. Kiểm tra mọi artifact được ký trong khoảng thời gian runner có thể bị truy cập.
5. Tạo key mới trên signer sạch, cập nhật build configuration và kiểm tra chữ ký.
6. Phát hành version mới nếu có release bị nghi ngờ; thông báo consumer.

### Tình huống C: Tài khoản Admin Central Portal bị chiếm

Có đăng nhập bất thường, token mới được tạo và một Member lạ được mời vào organization.

**Phản ứng:**

1. Bảo vệ tài khoản identity provider và yêu cầu khôi phục quyền truy cập.
2. Nhờ Admin đáng tin cậy rà soát audit log, token, invitation, role và namespace permission.
3. Suspend hoặc remove thành viên đáng ngờ; thu hồi invitation chưa được chấp nhận.
4. Liên hệ Central Support nếu tài khoản Admin bị chiếm hoặc không thể thu hồi quyền.
5. Kiểm tra deployment trong toàn bộ namespace của organization.
6. Tạo token mới sau khi khôi phục quyền và bật lại pipeline theo phê duyệt.

## 13. Checklist ứng phó sự cố

### Trong 15 phút đầu

- [ ] Mở incident record và chỉ định incident commander.
- [ ] Xác định credential nghi bị lộ: key, token, account, runner hay nhiều loại.
- [ ] Dừng workflow/job có thể tiếp tục publish.
- [ ] Cô lập runner hoặc máy có dấu hiệu xâm nhập.
- [ ] Lưu thời gian, log, run ID, deployment ID, commit/tag và artifact digest.
- [ ] Thu hồi credential bị lộ; không chờ điều tra hoàn tất.
- [ ] Thông báo security lead và namespace owner.

### Trong giai đoạn điều tra

- [ ] Xác định `T_last_known_good`, `T_first_exposure`, `T_revoke`.
- [ ] Kiểm tra token creation, account login, member/role/namespace changes.
- [ ] Kiểm tra deployment `PENDING` đến `PUBLISHED` trong khoảng ảnh hưởng.
- [ ] Lập danh sách GAV/PURL và signature fingerprint.
- [ ] So sánh artifact với build output và manifest tin cậy.
- [ ] Bảo toàn deployment/log cần cho Central Support.
- [ ] Phân loại release confirmed/potentially affected/unaffected.

### Trước khi mở lại publish

- [ ] Token cũ đã bị vô hiệu hóa và token mới đã được cấp.
- [ ] Khóa cũ/subkey đã được revoke và public revocation được phân phối.
- [ ] Fingerprint key mới đã được xác minh độc lập.
- [ ] Tài khoản, organization member và namespace permission đã được rà soát.
- [ ] Workflow/runner đã được làm sạch hoặc tái tạo.
- [ ] Build sạch, ký và kiểm tra bundle thành công.
- [ ] Có phê duyệt cho lần publish đầu sau incident.
- [ ] Consumer đã nhận advisory nếu có artifact bị ảnh hưởng.

## 14. Bài tập tự kiểm tra

**Bài 1.** Token Central Portal bị in trong log nhưng chưa thấy deployment lạ. Có cần thu hồi không?

**Đáp án:** Có. Coi token đã bị lộ, dừng job, thu hồi token ở phía Central Portal, thay token trong secret store và kiểm tra deployment/audit log. Việc xóa log không làm token mất hiệu lực.

**Bài 2.** Signing subkey bị lộ nhưng primary key được giữ ngoại tuyến. Có thể chỉ xóa subkey khỏi keyring không?

**Đáp án:** Không nên chỉ xóa. Nếu public subkey đã được phân phối, cần revoke subkey để thông tin thu hồi được truyền tới consumer; sau đó phân phối public key đã cập nhật. Xác minh đúng subkey trước khi chạy `revkey`.

**Bài 3.** Central Portal token bị lộ nhưng khóa ký chưa bị lộ. Artifact đã ký trước đó có tự động bị coi là giả không?

**Đáp án:** Không tự động. Token và khóa ký có vai trò khác nhau. Cần kiểm tra deployment được tạo bằng token; nếu có artifact lạ, so chữ ký, digest và nguồn build để xác định phạm vi.

**Bài 4.** Một artifact đã publish có chữ ký từ khóa sau đó bị revoke. Có thể xóa artifact hoặc thay file `.asc` trên Central không?

**Đáp án:** Không. Component đã công khai là bất biến. Nhóm cần thông báo rủi ro chữ ký, công bố fingerprint mới, phát hành version an toàn và hướng dẫn consumer nâng cấp.

**Bài 5.** Admin Portal bị chiếm nhưng một Member vẫn đăng nhập được. Member đó có thể tự suspend Admin bị chiếm không?

**Đáp án:** Không theo mô hình Organization Management hiện hành. Chỉ Admin có quyền quản lý thành viên; Admin không thể suspend hoặc thay đổi quyền của Admin khác. Cần phối hợp Admin khác và Central Support để khôi phục quyền.

## 15. Quy trình vận hành đề xuất

1. **Phát hiện và phân loại.** Xác định key, token, account hoặc runner nào có thể bị lộ; mở incident record.
2. **Cô lập.** Dừng pipeline publish, khóa runner đáng ngờ và hạn chế nguồn kích hoạt release.
3. **Bảo toàn bằng chứng.** Lưu audit log, workflow run, deployment ID, GAV/PURL, digest và timeline.
4. **Thu hồi.** Revoke OpenPGP key/subkey; vô hiệu hóa Portal token; khôi phục tài khoản và quyền namespace.
5. **Điều tra.** Xác định khoảng phơi nhiễm, actor, deployment và artifact có thể bị ảnh hưởng.
6. **Đánh giá consumer impact.** So artifact với build đáng tin, phân loại release và chuẩn bị advisory.
7. **Khôi phục.** Tạo token/key mới, làm sạch runner, build và ký lại trên môi trường tin cậy.
8. **Phát hành khắc phục.** Dùng version mới, kiểm tra chữ ký/checksum và hậu kiểm Central.
9. **Thông báo.** Công bố GAV bị ảnh hưởng, fingerprint cũ/mới và hướng dẫn nâng cấp.
10. **Harden và diễn tập.** Cải thiện quyền, secret handling, audit, revocation backup và quy trình ứng phó.

## Tài liệu tham khảo

- [Sonatype — Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/)
- [Sonatype — Support and Credential Security](https://central.sonatype.org/pages/support/)
- [Sonatype — Organization Management, Members and Audit Logs](https://central.sonatype.org/publish/publish-portal-organizations/)
- [Sonatype — Working with PGP Signatures](https://central.sonatype.org/publish/requirements/gpg/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [GnuPG — OpenPGP Key Management](https://gnupg.org/documentation/manuals/gnupg/OpenPGP-Key-Management.html)
- [GnuPG — GPG Manual and Revocation](https://www.gnupg.org/documentation/manuals/gnupg24/gpg.1.html)
- [GitHub — Responding to a Security Incident](https://docs.github.com/en/code-security/tutorials/secure-your-organization/respond-to-a-security-incident)
- [GitHub — Common Security Incident Investigation Areas](https://docs.github.com/en/code-security/reference/security-incident-response/investigation-areas)

Khi khóa ký, token hoặc tài khoản phát hành bị lộ, cần đồng thời **thu hồi quyền có thể bị lạm dụng, giữ bằng chứng, xác định GAV bị ảnh hưởng và khôi phục bằng credential mới trên môi trường sạch**. Với artifact đã công khai, thông báo và phát hành version khắc phục là cách xử lý; không thể thay nội dung cũ trên Maven Central.
