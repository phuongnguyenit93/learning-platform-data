# Sao lưu, khôi phục và xoay vòng vật liệu ký theo khả năng nền tảng

> **Chương:** Ký và phân phối  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời, quyền, lưu trữ offline và tác vụ nền; cân nhắc giải pháp đa nền tảng.  
> **Mục tiêu:** Nhận diện đúng **vật liệu ký của từng kênh phân phối**, xây quy trình sao lưu/khôi phục có kiểm soát, phân biệt *renew*, *reset*, *rotate* và *revoke*, kiểm chứng tính liên tục cập nhật ứng dụng, và lập phương án sự cố phù hợp với Android, Apple và dịch vụ quản lý khóa.  
> **Giới hạn bằng chứng:** Các tình huống, số liệu, bảng kiểm và lệnh minh họa là tài liệu học tập; **chưa chạy SDK, CI, keystore, tài khoản nhà phát triển hay thiết bị thật** trong bước soạn này. Chính sách Google Play, Apple Developer và dịch vụ KMS/HSM thay đổi theo thời điểm, vì vậy bước triển khai phải xác minh điều kiện hiện hành với chủ sở hữu tài khoản và tài liệu chính thức.

**Tình huống dẫn nhập.** Nhóm phát triển ứng dụng FieldNotes có bản Android phân phối qua Google Play, một biến thể Android cấp cho đối tác bên ngoài Play và bản iOS phát qua App Store/TestFlight. Khi nhân viên phụ trách phát hành rời nhóm, mọi người tìm thấy một tệp `release.jks`, một chứng chỉ `.cer`, một `.p12`, một provisioning profile hết hạn và một mục “Play App Signing” trong Play Console. Đội muốn “đổi toàn bộ khóa ký ngay cho an toàn”, nhưng không biết **khóa nào ký bản người dùng nhận**, khóa nào chỉ xác thực bản tải lên cửa hàng, khóa nào có thể cấp lại, khóa nào không thể xuất từ HSM, và liệu đổi khóa có làm bản cập nhật bị từ chối hay không.

Sự nhầm lẫn này có hậu quả thật: một APK cài ngoài Play có thể không nâng cấp được nếu chữ ký thay đổi không đúng cơ chế; một `upload key` bị mất khác với `app signing key` bị mất; iOS distribution certificate hết hạn không đồng nghĩa mọi ứng dụng App Store đã cài ngừng hoạt động; việc lưu bản sao riêng tư trong một thư mục dùng chung có thể biến quy trình khôi phục thành đường rò bí mật. Bài này phát triển cách tiếp cận **inventory → đánh giá quyền sở hữu → chính sách sao lưu → diễn tập khôi phục → xoay vòng có điều kiện → kiểm chứng cập nhật và audit**, thay vì xử lý tất cả vật liệu ký bằng một thao tác.

## 1. Vật liệu ký là gì và vì sao phải có chiến lược vòng đời

### 1.1. Ký ứng dụng giải quyết điều gì?

**Chữ ký số** tạo mối liên hệ có thể kiểm chứng giữa hiện vật phần mềm và một danh tính/khóa được tin cậy trong hệ sinh thái phát hành. Hệ điều hành, trình cài đặt, cửa hàng hoặc dịch vụ phân phối dùng các kiểm tra phù hợp để xác định gói có đáp ứng chính sách cài đặt/cập nhật hay không. Chữ ký giúp phát hiện nội dung bị thay đổi sau khi ký, nhưng **không tự chứng minh mã nguồn an toàn, nhà phát hành không bị xâm nhập hay server API được phân quyền đúng**.

Một chuỗi khái niệm:

~~~text
Source + dependencies + build configuration
  -> artifact (APK/AAB/IPA/archive)
  -> signing operation with authorized key
  -> signed/attested artifact + certificate/metadata
  -> store processing and platform verification
  -> installation/update under platform trust rules
~~~

Trên Android và Apple, **cùng từ “signing” có thể chỉ các giai đoạn khác nhau**. Phải xác định kênh phát hành và điểm thực sự áp chữ ký trước khi nói về sao lưu hoặc rotation.

### 1.2. Các đối tượng không được đánh đồng

| Đối tượng | Có thể chia sẻ công khai? | Ý nghĩa |
| --- | --- | --- |
| Private signing key | **Không** | Dùng tạo chữ ký; cần bảo vệ và giới hạn quyền. |
| Public key / certificate | Thường có | Dùng để kiểm chữ ký hoặc thể hiện danh tính/quan hệ cấp phát. |
| Keystore container `jks`/`p12` | **Không**, nếu chứa private key | Tệp chứa key/cert, có password và rủi ro sao chép. |
| Keystore/key-entry password | **Không** | Kiểm soát truy cập vào container/entry; không phải bản sao khóa. |
| Provisioning profile iOS | Có thể chứa metadata định danh/entitlements; xử lý theo policy nội bộ | Ràng buộc App ID, nhóm thiết bị/kênh/capabilities và chứng chỉ tùy kiểu. |
| Play upload certificate | Có thể chia sẻ fingerprint theo nhu cầu | Công khai danh tính khóa upload; **không thay** private upload key. |
| Secret-manager reference / key ID | Có thể lộ metadata tùy threat model, không cấp quyền sử dụng | Định danh nơi thực hiện thao tác ký/đọc bí mật. |
| App Store Connect API key | Private `.p8` **không** công khai | Xác thực automation App Store Connect; **không phải** iOS code-signing key. |
| APNs authentication key | Private `.p8` **không** công khai | Xác thực máy chủ push; khác signing IPA. |

### 1.3. Bốn thao tác vòng đời khác nhau

1. **Backup:** có bản sao khôi phục được của vật liệu *có thể xuất*, hoặc có cấu hình phục hồi dịch vụ với khóa *không thể xuất*, theo policy.
2. **Restore:** lấy lại **cùng khóa** hoặc khả năng truy cập cùng key reference để ký với danh tính cũ; cần kiểm chữ ký mới và nhật ký audit.
3. **Renew / reissue:** gia hạn/cấp lại certificate/profile/credential đã hết hạn hoặc sắp hết hạn; tùy hệ sinh thái có thể cần key pair mới, **không tự xem là đổi danh tính ký ứng dụng**.
4. **Rotate / replace / reset / revoke:** thay private key hoặc credential, đặt lại khóa upload, nâng app signing key, vô hiệu khóa cũ — có **semantics và rủi ro khác** trên từng kênh.

Đặc biệt, “đổi password keystore” **không đồng nghĩa** đã thay khóa riêng bên trong. “Cấp certificate mới” cũng không tự chứng minh installer chấp nhận cập nhật bằng một signing key khác.

### 1.4. Danh tính phân phối và danh tính nghiệp vụ khác nhau

`applicationId`/package name Android, `Bundle ID`/App ID iOS, tài khoản cửa hàng, Team ID, certificate chain và key pair đóng vai trò khác nhau trong **khả năng cập nhật bản cài**. Đăng nhập API bằng OAuth và ký API requests không thay chữ ký của binary ứng dụng. Một thiết bị khôi phục Keychain/Keystore của người dùng không phải việc phục hồi **khóa ký bản phát hành**.

### 1.5. Hai nguyên tắc phải đi cùng nhau

- **Bảo mật:** chỉ chủ thể được phép có thể ký, private key không xuất hiện trong Git/log/tệp công khai, sự kiện ký được audit.
- **Sẵn sàng phát hành:** tổ chức không bị khóa vĩnh viễn khỏi việc phát hành bản sửa lỗi chỉ vì một máy build bị hỏng hoặc một nhân viên mất quyền truy cập.

Backup không có diễn tập restore có thể là ảo tưởng. Rotation không có thử nghiệm update continuity có thể phá kênh phát hành. Hai việc phải nằm trong **một kế hoạch kiểm soát thay đổi**.

### 1.6. Không yêu cầu cùng quy trình cho mọi khóa

Khóa `upload` do nhóm sở hữu có thể được reset qua Play theo quy trình; khóa ký APK tự phân phối có thể là mắt xích duy nhất để cập nhật trên nhiều máy; iOS certificate/provisioning có thể được quản lý qua Apple Developer/Xcode và bị ràng buộc kênh; khóa HSM không xuất được theo thiết kế. **Phân loại trước, chọn chính sách sau**.

### 1.7. Mục tiêu thực hành

Sau bài học, người học có thể:

- Vẽ bản đồ **ai ký hiện vật nào, ở giai đoạn nào, bằng khóa nào**.
- Phân biệt Android app signing key, upload key, non-Play APK key và Play Console workflow.
- Phân biệt Apple distribution/development certificates, private keys, provisioning profiles, Team ID, App Store/TestFlight signing pipeline và các API credentials.
- Lập inventory, mã hóa backup, thực hiện restore có kiểm và quản lý quyền ký theo vai trò.
- Chọn phương án rotation **có điều kiện** mà không tùy tiện phá cập nhật.
- Thiết kế CI signing không rò secrets và xác minh artifact cuối cùng.
- Ứng phó với mất khóa, nghi ngờ lộ khóa, hết hạn, chứng chỉ sai và thất bại cập nhật bằng một runbook có bằng chứng.

## 2. Inventory và phân quyền: bước đầu bắt buộc

### 2.1. Lập một bản ghi trên mỗi danh tính ký

~~~yaml
# Ví dụ schema inventory; các giá trị chỉ là nhãn giả.
materialId: SIGN-ANDROID-UPLOAD-PROD
platform: android
channel: google-play
purpose: upload-identity
ownerTeam: mobile-release
custodianRole: release-engineering
distributionAccount: "<store account alias>"
applicationIdOrBundleId: "com.example.fieldnotes"
privateMaterialLocation: "<secret-manager reference, not private bytes>"
exportability: "exportable-encrypted | provider-non-exportable"
publicFingerprint: "<verified full fingerprint>"
createdAt: "<timestamp>"
expirationOrReviewAt: "<if applicable>"
rotationEligibility: "<verified provider-specific policy>"
backupMethod: "<encrypted escrow or provider recovery>"
restoreTestEvidence: "<ticket/test date>"
revocationPolicy: "<who can request and approve>"
recoveryOwner: "<team/role, not personal email>"
status: "ACTIVE"
~~~

Không nhập private key bytes, mật khẩu hay recovery codes trực tiếp vào inventory. **Inventory là dữ liệu phân loại và kiểm soát**, không phải kho bí mật.

### 2.2. Các câu hỏi cần chứng minh cho từng asset

| Câu hỏi | Bằng chứng |
| --- | --- |
| Asset này dùng để ký **giai đoạn nào**? | Build/distribution diagram, store configuration. |
| Ai đang giữ private key? | Secret manager/HSM enrollment, custody record. |
| Khóa có xuất được không? | Provider key attributes, chính sách tạo khóa. |
| Nếu mất quyền truy cập hôm nay, có phát hotfix không? | Restore drill, alternative authorized signer. |
| Khóa có thể thay không? | Chính sách Play/Apple/channel cụ thể. |
| Khi thay, bản cài cũ cập nhật ra sao? | Controlled update test, installer/store rules. |
| Ai có quyền request/revoke key? | IAM/roles và approval records. |
| Làm sao phát hiện dùng sai? | Audit event, release provenance, alerting. |
| Nếu khóa lộ, giới hạn tác động thế nào? | Emergency revoke/reset/rotation/hotfix plan. |

### 2.3. Tách kênh môi trường

~~~text
Android:
  debug key              -> developers/tests
  Play upload key        -> authenticated upload to Play
  Play app signing key   -> Google-managed distribution identity
  non-Play release key   -> signer of directly distributed APK

Apple:
  development identity   -> debug/development provisioning
  distribution identity  -> archive/export per channel and policy
  provisioning profiles  -> App ID/entitlements/channel/device bindings
  App Store Connect API  -> CI service authentication, not binary signing
  APNs auth key          -> server push authentication, not IPA signing
~~~

Không dùng một khóa production cho bản debug tùy tiện. Không assume khóa của hai kênh Android giống nhau nếu doanh nghiệp chưa thiết kế để đảm bảo sự liên tục; **cùng package name nhưng khác signing identity có thể không cập nhật trực tiếp**.

### 2.4. RACI tối thiểu

| Vai trò | Trách nhiệm |
| --- | --- |
| Mobile release owner | Quyết định artifact, track, version và tiếp nhận rủi ro update continuity. |
| Security/Key custodian | Key creation policy, custody, backup encryption, audit, revocation. |
| CI platform owner | Secret injection, ephemeral runners, signer permissions, logs. |
| Store account administrator | Quyền truy cập Play Console/Apple Developer và request theo chính sách hiện hành. |
| QA/release tester | Kiểm restore/renew/rotation trên cohort thật, giữ chứng cứ. |
| Incident commander | Cô lập, thu hồi, liên lạc người dùng, phê duyệt khôi phục. |

Một cá nhân không nên vừa tạo/xuất private key, vừa tự phê duyệt sử dụng production, vừa xóa audit logs. **Dual control** hữu ích với khóa rủi ro cao, nhưng cần quy trình thay thế khi người phê duyệt nghỉ việc.

### 2.5. Phân loại rủi ro theo tác động

Mất upload key có thể chặn upload cho tới khi reset đúng thủ tục; mất non-Play signer có thể khiến update path hiện hữu bị gián đoạn nghiêm trọng; lộ APNs key ảnh hưởng push chứ không cho ký IPA; lộ App Store Connect API key có thể cấp quyền automation theo role chứ không tương đương lộ private distribution key. Đánh giá **khả năng sử dụng thực và quyền tài khoản** thay vì gọi mọi thứ “mất khóa release”.

### 2.6. Ngưỡng kiểm soát

Quy định tối thiểu: không có private key trong Git, chat, issue tracker hay artifact CI công khai; có owner và backup/recovery path rõ; test restore trước ngày incident; rotation/renew không bỏ qua regression cập nhật. Nếu loại key không thể export, inventory phải ghi **provider recovery mechanism/độ bền dịch vụ** thay vì backup một tệp không tồn tại.

## 3. Android: app signing key và upload key là hai danh tính khác nhau

### 3.1. Mô hình Play App Signing

Trong cấu hình **Play App Signing**, nhà phát triển thường ký AAB (hoặc upload artifact theo luồng hỗ trợ) bằng **upload key**, còn Google Play giữ/quản lý **app signing key** và dùng nó để ký APK phát tới thiết bị. Có thể biểu diễn:

~~~mermaid
flowchart LR
    SRC["Android source"] --> BUILD["Build AAB"]
    BUILD --> UP["Developer/CI signs upload artifact with upload key"]
    UP --> PLAY["Google Play verifies upload identity"]
    PLAY --> DIST["Play signs generated APKs with app signing key"]
    DIST --> DEV["Device installs/updates under platform verification"]
~~~

Kết quả: fingerprint upload certificate nhìn thấy trên artifact **gửi lên** có thể **khác** fingerprint app signing certificate trên APK **người dùng tải từ Play**. Để điều tra lỗi update, phải biết đang so sánh chứng chỉ của khâu nào.

### 3.2. App signing key

- Là danh tính ký áp cho APK phân phối tới thiết bị theo Play App Signing.
- Được Google quản lý trong chế độ này; phạm vi export/control phụ thuộc quy trình enrollment ban đầu và tùy chọn provider.
- Hỗ trợ **app signing key upgrade** theo quy trình Play khi đủ điều kiện, **không** mặc định là thay một file JKS tùy ý.
- Ảnh hưởng trực tiếp tới update continuity và các hệ thống ràng buộc certificate fingerprint (ví dụ integration SDK/API, app link/domain association, signature-based permission khi áp dụng).

Phải xác minh quy tắc hiện hành về thiết bị/API cũ, dual-key distribution nếu có và track/time của upgrade trước khi quyết định.

### 3.3. Upload key

- Xác thực artifact mà publisher tải lên Play; private key thường do developer/CI nắm giữ.
- Nếu bị mất hoặc nghi bị lộ, **upload key reset** có đường request thông qua Play Console/Support theo quyền tài khoản và quy trình hiện hành.
- Việc reset upload key **không tự thay app signing key** mà Play dùng để ký APK cuối.
- Sau reset, CI phải cập nhật secret/key reference và xác minh upload fingerprint; tránh tiếp tục dùng key cũ.

Không khuyên “xóa app khỏi Play rồi tạo app mới” chỉ vì upload key mất khi vẫn có quy trình reset hợp lệ.

### 3.4. Khóa ký APK phát hành ngoài Play

Nếu đơn vị tự tạo và phân phối APK qua MDM, website nội bộ, hệ thống đối tác hoặc store khác, **private release key thực sự dùng ký các APK đó** có thể là yếu tố then chốt để các bản cài cũ chấp nhận bản cập nhật. Nếu không tham gia cùng signing arrangement với Play, không mặc định một APK do Play ký có thể cập nhật đè APK self-signed cùng package name.

Một số cơ chế **APK signing certificate rotation/proof-of-rotation/lineage** của Android cho phép chuyển đổi có điều kiện trên những OS/API và signature scheme được hỗ trợ. **Không bảo đảm tất cả OS cũ, mọi kênh phân phối, mọi thiết bị và mọi ứng dụng cùng quy tắc**. Cần xem support matrix cụ thể và cài thử cập nhật trên thiết bị mục tiêu.

### 3.5. Debug keystore không phải release keystore

Android build tools thường tạo debug keystore cho phát triển. Nó không phải bí mật production và không nên được dùng làm danh tính phân phối ổn định. Nếu QA test một APK debug rồi ký release khác, không thể xem đó là bằng chứng upgrade continuity. Cần test **release-like artifact đúng key/identity và cùng applicationId**.

### 3.6. Các danh tính khác không thay được signing identity

Google Play account authentication, Play Developer API service account, Firebase/Google Cloud service credential và certificate fingerprint đã đăng ký với một API đều là thành phần riêng. Việc khôi phục service account/API access **không có nghĩa** đã khôi phục khả năng tạo APK ký đúng. Ngược lại, có private upload key nhưng mất Store account authorization vẫn không upload được.

### 3.7. Mẫu mapping để làm rõ

| Phát hành | Người nắm key | Binary được ký | Nếu mất private key |
| --- | --- | --- | --- |
| Play App Signing — upload | Developer/CI | Artifact upload | Yêu cầu reset upload key đúng quy trình, cập nhật CI. |
| Play App Signing — app signing | Google-managed signing service | APK Play giao thiết bị | Xem recovery/key upgrade policy của Play; không tự “reset JKS”. |
| Direct APK/self-managed | Developer/HSM/KMS signer | APK giao tới thiết bị | Restore cùng identity hoặc rotation có hỗ trợ/đã test; có thể blocked. |
| Debug | Tooling/dev environment | Debug APK | Tạo lại debug key thường được, nhưng có thể phải gỡ app debug cũ. |

### 3.8. Bản Android thuộc nhiều kênh

Nếu FieldNotes cung cấp APK cho đối tác ngoài Play và AAB cho Play, quyết định **có dùng cùng signing lineage không** phải được thực hiện trước khi phát hành: một khóa ở nhiều nơi tăng blast radius khi lộ, còn nhiều khóa khác nhau có thể chặn chuyển kênh cập nhật tại chỗ. Cần threat model, policy lưu trữ và bài test update/MDM rõ, không gom hai kênh khi chưa có bằng chứng.

## 4. Android: sao lưu, khôi phục và xác minh khóa có thể xuất

### 4.1. Khóa trong JKS/PKCS#12 không tự an toàn vì tệp có mật khẩu

Java keystore (`JKS`) và PKCS#12 (`.p12`/`.pfx`) có thể chứa private-key entries; tùy công cụ/phiên bản, format mặc định hoặc hỗ trợ thay đổi. **Mật khẩu container** bảo vệ quyền truy cập theo khả năng định dạng và implementation, nhưng tệp sao lưu trôi vào Git/cloud share hoặc mật khẩu xuất hiện trong log vẫn là rủi ro cao. Keystore cũng có thể chỉ chứa certificate — **sự tồn tại của file không chứng minh có private key**.

Trong inventory, xác minh từng entry: format, alias, certificate public fingerprint, key role, key usage và khả năng ký được artifact kiểm thử. Không đăng output chứa đường dẫn nhạy cảm, tên tài khoản hoặc secrets lên issue công khai.

### 4.2. Chu trình backup cho khóa exportable

~~~text
Authorized signing key owner
  -> generate/import in approved secure environment
  -> record public fingerprint, alias, purpose and owner
  -> protect private material with strong encryption
  -> store encrypted backup in approved independent custody
  -> put recovery credentials in separately controlled escrow
  -> require dual approval for restore
  -> periodically restore in isolated test environment
  -> compare fingerprint and sign a harmless test artifact
~~~

**Không** coi “copy `.jks` vào ổ mạng” là backup hoàn chỉnh nếu chưa biết ai có thể đọc, giải mã, sử dụng và phục hồi. Đặc biệt, chỉ có mật khẩu nhưng không còn tệp private key thì không thể dựng lại khóa.

### 4.3. Ví dụ xem thông tin công khai về keystore

~~~bash
# Minh họa, chạy trên máy được ủy quyền; prompt nhập mật khẩu an toàn.
keytool -list -v -keystore "<approved-keystore-path>" -alias "<alias>"
~~~

Lệnh chỉ minh họa cách lấy metadata/certificate fingerprint; **không chạy trong bài này**. Không đưa `-storepass myPassword` vào script/terminal history. Mỗi hệ thống quản lý khóa có cách kiểm alias/certificate khác; một `PrivateKeyEntry` không có nghĩa key đáp ứng ký production nếu quyền/algorithm/toolchain không hợp lệ.

### 4.4. Xác minh backup bằng khôi phục độc lập

Khôi phục **vào môi trường tách biệt, quyền truy cập tạm thời**, theo thứ tự:

1. Hai người có thẩm quyền duyệt yêu cầu, kiểm đúng `materialId`, checksum/nguồn backup và phiên bản backup.
2. Nạp ciphertext và recovery credentials từ **hai kênh kiểm soát**, giải mã trong môi trường hạn chế.
3. Kiểm alias/private key available, public certificate fingerprint **khớp inventory được xác thực**.
4. Ký một artifact thử **không phải gói production phát cho người dùng** bằng công cụ tương ứng.
5. Verify signature bằng công cụ Android SDK; kiểm danh tính signer ở artifact đã ký.
6. Xóa bản rõ tạm theo policy (không tuyên bố có thể secure erase mọi SSD/cloud snapshot), thu hồi session/runner và ghi audit.

Nếu fingerprint khác, đây không phải restore **cùng khóa**; dừng trước khi dùng ký bản cập nhật production.

### 4.5. Kiểm fingerprint của APK đã ký

~~~bash
# Dành cho APK, không phải chứng minh danh tính AAB cuối cùng của Play.
apksigner verify --verbose --print-certs "<release-like.apk>"
~~~

Nhìn vào signer certificate digest và verified signature schemes, so với **expected certificate của đúng kênh**. Với APK do Google Play tạo/ký, so **app signing certificate**, không lấy upload cert của developer để kết luận installer phải giống. Một APK được `apksigner verify` thành công **chưa chứng minh** có thể cập nhật đè bản cài cũ trên mọi Android OS — cần thử trên installed-base cohort.

### 4.6. Khôi phục JKS khác “tạo lại khóa mới cùng alias”

Alias là tên mục trong keystore, không phải danh tính mật mã. Hai key pairs khác nhau cùng alias vẫn có certificate fingerprint khác nhau. `keytool -genkeypair -alias release` sẽ **tạo khóa mới**, không khôi phục khóa cũ. Mật khẩu mới, tên file mới hoặc cùng thông tin certificate subject cũng không làm hai private keys thành giống nhau.

### 4.7. CI secret injection

Một build có thể nhận **reference** tới keystore đã giải mã tạm và password từ secret manager trong job được ủy quyền:

~~~kotlin
// build.gradle.kts - skeleton cho môi trường CI đã phân quyền.
val keystorePath = providers.environmentVariable("ANDROID_RELEASE_KEYSTORE")
val keystorePass = providers.environmentVariable("ANDROID_RELEASE_STORE_PASSWORD")
val keyAlias = providers.environmentVariable("ANDROID_RELEASE_KEY_ALIAS")
val keyPass = providers.environmentVariable("ANDROID_RELEASE_KEY_PASSWORD")

android {
    signingConfigs {
        create("releaseFromCi") {
            storeFile = file(keystorePath.get())
            storePassword = keystorePass.get()
            this.keyAlias = keyAlias.get()
            keyPassword = keyPass.get()
        }
    }
}
~~~

**Schematic, chưa build:** phụ thuộc Android Gradle Plugin, project `android` plugin, provider handling và release binding. Biến môi trường vẫn có nguy cơ lộ qua process dump/debug prints; ưu tiên secret-manager integration được tổ chức phê duyệt, ephemeral authorized runner, masked logs, no artifact upload của keystore/password. Không commit `gradle.properties` chứa bí mật. Build production không được tự fallback sang debug key khi secrets thiếu.

### 4.8. Không biến “backup” thành nhiều bản sao không quản lý

Giữ số lượng bản sao có chủ đích, tách vùng lỗi, ghi lifecycle và encryption keys. Mỗi lần phục hồi có ticket, reviewer, fingerprint check và expiry của temporary access. Bản sao trên laptop cá nhân/USB không theo quy trình vừa làm tăng khả năng compromise vừa khiến rotation không thu hồi hết copies.

### 4.9. Nếu khóa được tạo trong HSM/KMS không xuất được

Không thể “backup private key bằng export PKCS#12” nếu thiết bị/provider được cấu hình **non-exportable**. Kế hoạch phải dùng redundancy/replication/service recovery cho chính key reference theo khả năng provider, cùng quyền và cách kiểm continuity. **Đừng giả cung cấp encrypted backup bytes của một key mà provider không cho export**.

### 4.10. Điều kiện PASS của một restore drill

Restore đúng material ID **và** kiểm được fingerprint; signer thực sự tạo artifact kiểm chứng; chữ ký verify; người thực hiện không cần biết bí mật lâu dài ngoài vai trò được cấp; audit ghi actor/time/ticket; secrets tạm bị thu hồi; diễn tập không vô tình ký/phát artifact production. Một lần đọc file thành công **không đủ**.

## 5. Android: xoay vòng theo kịch bản, không dùng một nút “rotate all”

### 5.1. Bảng quyết định rotation

| Vật liệu | Khi nào cân nhắc thay | Đường chính | Ảnh hưởng update |
| --- | --- | --- | --- |
| Play upload key | Mất/lộ, thay custodian, chuẩn hóa CI | Reset/đăng ký upload cert mới theo Play Console current workflow | Không mặc định đổi APK signing identity. |
| Play app signing key | Nghi lộ, yêu cầu bảo mật/thuật toán, chính sách upgrade | App signing key upgrade theo điều kiện Play | **Có thể ảnh hưởng** liên tục cập nhật và các certificate pin/integration. |
| Self-managed APK key | Mất/lộ/cryptographic obsolescence | Restore key cũ nếu an toàn hoặc lineage/rotation theo Android OS support matrix | Có nguy cơ **không thể cập nhật tại chỗ** trên thiết bị/kênh cũ. |
| Debug key | Môi trường dev thay | Tạo mới nếu cần | Có thể phải gỡ app debug đã cài, dữ liệu debug không được coi production. |

### 5.2. Upload key bị mất

Điều tra trước:

- App có đang đăng ký Play App Signing và upload key riêng không?
- Ai có quyền request upload key reset ở Play Console?
- Có khả năng reset mà không cần truy cập app signing private key không?
- Release đang đứng ở track nào, có deadline hotfix không?

Nếu xác nhận đủ điều kiện, tạo key mới trong approved custody, register/upload certificate theo quy trình, chờ trạng thái áp dụng được xác nhận rồi thử upload bằng artifact kiểm thử hợp lệ. **Không** đẩy bản thật trước khi xác nhận store chấp nhận signer mới, và không báo rằng người dùng buộc cài lại chỉ vì upload key reset.

### 5.3. Upload key **nghi lộ** khác chỉ “quên mật khẩu”

Khi nghi bị lộ, ưu tiên containment và reset/revoke theo provider. Rotate CI credentials, kiểm các artifact uploads ngoài lịch, audit Play Console roles và release approvals; giữ bằng chứng pháp chứng đã scrub. Đừng khôi phục một bản sao cũ bị nghi bị lộ rồi tiếp tục dùng vô thời hạn chỉ để kịp lịch.

### 5.4. App signing key upgrade trong Play

Đây là quyết định cần:

1. Xác minh enrollment và khả năng **upgrade** của app cụ thể trong Play Console.
2. Đọc yêu cầu support/API-level và cách Play xử lý các dải thiết bị khi key được nâng.
3. Kiểm chứng app signing certificate fingerprint mới/cũ theo kênh phân phối.
4. Kiểm integration ràng buộc signature (permissions, app links, API fingerprints, SDK allowlists, external partners).
5. Thử app update trên installed baseline được đại diện (kể cả OS cũ còn hỗ trợ).
6. Chuẩn bị rollback/mitigation trong giới hạn platform; **không giả có thể đảo rotation tức thì**.

Không đồng nhất upgrade Play-managed key với reset upload key; quy trình/phạm vi kiểm tra hoàn toàn khác.

### 5.5. APK signature lineage ngoài Play

Android cung cấp các signing schemes và hỗ trợ rotated signing certificates/proof-of-rotation theo phiên bản OS và công cụ. Tuy nhiên:

- Không phải mọi Android API level đều hiểu mọi scheme/lineage.
- Capability có thể liên quan đến update verification, signature permissions hoặc shared UID theo điều kiện riêng.
- Một APK ký theo key mới mà không có lineage được chấp nhận có thể fail update với `INSTALL_FAILED_UPDATE_INCOMPATIBLE` hoặc lỗi tương đương.
- Việc chứng minh lineage trên một thiết bị mới **không đủ** cho installed base có OS cũ.

Tài liệu platform/version-specific và thử nghiệm trên đúng kênh là điều kiện bắt buộc. Không hướng dẫn thay signer bằng cách chỉ đổi `storeFile` rồi “tin Android sẽ hiểu”.

### 5.6. Lệnh tạo key mới phải gắn với approved change

Các công cụ `keytool`, `apksigner`, Gradle có thể tạo key/certificate và ký artifact, nhưng **không tự chọn khóa mới khi pipeline không tìm thấy khóa cũ**. Một missing secret phải làm release build **fail closed** và phát cảnh báo, không im lặng cấp khóa mới. Phải có ticket phê duyệt rotation, fingerprint expected và kiểm installed update path trước khi gắn key mới vào production signing stage.

### 5.7. Cấp mới key vs đổi mật khẩu

| Thay đổi | Private key bytes có đổi? | Certificate fingerprint có đổi? | Có phải rotation danh tính ký? |
| --- | --- | --- | --- |
| Copy encrypted JKS cùng key sang vault mới | Không | Không | Không. |
| Đổi mật khẩu bảo vệ JKS/key entry, giữ key | Không | Không | Không. |
| Restore cùng private key từ backup | Không | Không | Không. |
| Tạo key pair mới với cùng alias | Có | Thông thường có | Có. |
| Reset Play upload key | Có với upload identity | Upload certificate thay | Không tự đổi Play app signing identity. |
| Play app signing key upgrade | App signing key thay theo Play process | Có thể có fingerprints theo cohort/OS | Có, cần platform validation. |

### 5.8. Signature-based integrations cần cập nhật riêng

Một số SDK/API yêu cầu đăng ký SHA-1/SHA-256 certificate fingerprint; ví dụ API OAuth, app links, dịch vụ bản đồ hoặc partner allowlist. Khi phân biệt upload cert và app signing cert, đăng ký đúng fingerprint của **artifact trên thiết bị** theo hướng dẫn provider. Không copy fingerprint từ JKS upload rồi assume mọi Play device có chữ ký đó.

### 5.9. Kênh phân phối MDM/doanh nghiệp

Nếu đối tác đã cài một bản APK tự ký, cần kiểm:

~~~text
Installed package: com.example.fieldnotes
Installed certificate identity: ANDROID-ENTERPRISE-OLD
Candidate APK identity: ANDROID-ENTERPRISE-NEW
OS API and update mechanism:
Does platform accept lineage/rotation?
If not: what are data migration, managed reinstall, user notices?
~~~

Không yêu cầu uninstall app có dữ liệu offline quan trọng nếu chưa có export/backup and authorization plan. Với user bị tách khỏi Play, Play Console upload reset không giải quyết sự cố self-managed key.

### 5.10. Rollback không được mặc định khả dụng

Nếu đã phát artifact ký key mới, có thể không dùng key cũ để tạo bản update theo mọi chiều trên mọi Android versions. Phải test “old installed → new” và, nếu sản phẩm yêu cầu rollback, test đường “new installed → recovery version” **trên từng OS cohort** trước khi rollout. Một số điều kiện buộc forward-fix thay vì ký lại bằng khóa cũ.

## 6. Android: xác minh đường cài đặt và khả năng cập nhật

### 6.1. Artifact nào cần được ký?

APK trực tiếp được cài trên Android phải có APK signatures hợp lệ với thiết bị/API mục tiêu. AAB tải lên Play được ký theo yêu cầu upload, sau đó Play tạo/cấp các APK phù hợp và ký bằng app signing key. Vì vậy cần hai loại bằng chứng:

~~~text
Upload boundary:
  Artifact hash, upload certificate fingerprint, Play acceptance.

Install/update boundary:
  Generated APK signatures/app signing certificate,
  package name + versionCode, device API/OEM, update result.
~~~

Không coi `jarsigner -verify app.aab` (nếu được dùng phù hợp) là bằng chứng APK người dùng thực sự nhận sẽ nâng cấp đúng.

### 6.2. Bảng ma trận cập nhật tối thiểu

| Cài đặt ban đầu | Candidate | Kênh/OS cần test | Điều kiện thành công |
| --- | --- | --- | --- |
| Play A0 | Play A1, cùng signing identity | Play track + API thấp/cao còn hỗ trợ | Update in place, data preserved. |
| Play A0 | Play A1 sau app signing key upgrade | Các cohort Play thực sự áp key mới/cũ | Cơ chế Play/OS chấp nhận và mọi tích hợp đúng. |
| Self APK E0 | Self APK E1, cùng release key | MDM/sideload + OS cũ/mới | Update in place, revision/drafts retained. |
| Self APK E0 | Self APK E1, key mới và lineage | **Chỉ** OS/công cụ hỗ trợ, xác minh cụ thể | Installer chấp nhận; nếu không cần migration plan. |
| Play A0 | Self APK E1 khác certificate | Không assume cập nhật trực tiếp | Đánh rủi ro incompatibility; không thử với user data thật. |

### 6.3. `versionCode` khác certificate identity

Android thường yêu cầu version tăng theo update policy, nhưng **tăng `versionCode` không khắc phục signing identity mismatch**. Mặt khác signer đúng không bảo đảm quyền cài bản có version thấp hơn. Một lỗi `INSTALL_FAILED_VERSION_DOWNGRADE` khác `INSTALL_FAILED_UPDATE_INCOMPATIBLE`; cần phân loại đúng trước khi khắc phục.

### 6.4. Kiểm máy test có bản cũ thực

Các bước:

1. Cài A0 qua đúng kênh dự kiến (Play/internal testing/MDM/direct) trên thiết bị có dữ liệu giả.
2. Ghi app version, package, OS build và certificate fingerprint **thực tế**.
3. Tạo nháp `D-17`, outbox `OP-17` và credential test theo policy.
4. Thử update lên artifact A1 ký đúng phương án đang xét.
5. Kiểm installer result, giữ dữ liệu/permissions/session và nghiệp vụ offline/online.
6. Ghi bằng chứng cài đặt có scrub; không xuất private key để “debug” danh tính.

Kiểm app khởi động không thôi chưa chứng minh data upgrade và update continuity.

### 6.5. Độc lập với `applicationIdSuffix`

Một staging package `com.example.fieldnotes.dev` có thể dùng key khác mà không tác động production, hữu ích cho diễn tập. Nhưng vì package khác, staging install **không thể chứng minh** chính xác update in-place của production package; cần môi trường có quyền dùng production-like ID/signing identity và thiết bị thử được cách ly theo quy trình.

### 6.6. Kiểm `apksigner` với giới hạn đúng

~~~bash
apksigner verify --print-certs --verbose "<candidate.apk>"
~~~

Lệnh cho biết signing checks ở APK được đưa vào, không cho biết Play sẽ xử lý AAB thế nào hay App Store/MDM có chấp nhận hay không. Nếu APK có nhiều signers/lineage, output cần phân tích bằng SDK và tài liệu scheme tương ứng; **không chỉ so một phần rút gọn của SHA-256 fingerprint**.

### 6.7. Snapshot provenance của artifact

Một bản phát hành nên gắn build commit, dependency lock, toolchain/Gradle version, artifact SHA-256, signer certificate fingerprints (upload và app signer nếu khác), build variant, release channel và Store track. Provenance giúp điều tra “hôm qua CI ký đúng, hôm nay không cập nhật được” mà không cần truy xuất private key.

### 6.8. Tránh phá offline data khi thử rollback

Khi update fail, đừng đưa ra hướng dẫn gỡ ứng dụng rồi cài lại nếu người dùng đang có drafts chưa sync. Nếu business bắt buộc có đường chuyển kênh và signing identity không tương thích, phải xây **data export/import hoặc server reconciliation được ủy quyền** trước khi triển khai, đồng thời kiểm privacy/account scopes.

## 7. Apple: signing identity, Team ID và provisioning không giống Android

### 7.1. Khung tư duy Apple

Hệ sinh thái Apple dùng certificates/private keys, App ID/Bundle ID, Team ID, entitlements và provisioning profiles/đường distribution tương ứng. Code signing trên iOS/macOS có cơ chế xác minh và trust policy riêng, không tương đương so SHA fingerprint Android. App Store/TestFlight có xử lý phân phối của Apple; development/ad hoc/enterprise có điều kiện khác. **Không áp nguyên logic Play upload key reset lên chứng chỉ Apple**.

~~~mermaid
flowchart LR
    X["Xcode project + bundle ID + entitlements"] --> ARCH["Archive/build"]
    ARCH --> SIGN["Authorized signing identity + profile as required"]
    SIGN --> CHANNEL{"Distribution channel"}
    CHANNEL --> STORE["App Store / TestFlight processing"]
    CHANNEL --> ADHOC["Ad hoc / enterprise / development"]
    STORE --> IOS["iOS installation/update with Apple rules"]
    ADHOC --> IOS
~~~

### 7.2. Các thành phần Apple khác nhau

| Thành phần | Dùng để làm gì | Có phải private binary signing key? |
| --- | --- | --- |
| Apple Development certificate | Ký debug/development theo policy/provisioning | Certificate công khai; private key đi kèm là bí mật. |
| Apple Distribution certificate | Ký archive/export theo kênh hỗ trợ | Certificate công khai; private key đi kèm là bí mật. |
| Team ID | Định danh tổ chức/nhóm trong Apple Developer ecosystem | Không. |
| Bundle ID / App ID | Định danh ứng dụng và capabilities | Không. |
| Provisioning profile | Liên kết app/capabilities/devices/certificates theo loại profile | Không phải private key; có thể cần lưu để tái lập. |
| Entitlements | Quyền/capabilities ký trong binary | Không; phải được profile/account cho phép. |
| App Store Connect API key | Cho CI/truy cập API theo role | Private auth credential, **không** là code signing key. |
| APNs authentication key | Cho server gửi notifications | Private server credential, **không** là code signing key. |

### 7.3. Certificate và private key phải đi cùng

Tải file `.cer` từ developer portal **chỉ có chứng chỉ**, không tự khôi phục private key từng dùng ký. Một Mac tạo CSR/key pair trước đây có thể đang giữ private key trong Keychain; nếu máy mất và không có escrow/Xcode managed signing hoặc recovery path phù hợp, không thể ký bằng **đúng** key cũ chỉ từ `.cer`. Cần inventory gắn fingerprint và nơi giữ private key.

### 7.4. `p12` thường là bản xuất identity để chuyển sang Mac/CI

Khi private key **exportable** và policy cho phép, người được ủy quyền có thể xuất code-signing identity (certificate + private key) thành PKCS#12, bảo vệ bằng mật khẩu đủ mạnh, mã hóa lưu ở vault, và tách recovery secret. Không đăng `.p12` vào repo, issue, artifact release hay gửi qua email/chat. **Không phải mọi identity đều xuất được** (ví dụ được quản lý bởi dịch vụ hoặc key phần cứng theo policy).

### 7.5. Automatic signing không có nghĩa “không cần backup/recovery plan”

Xcode automatic signing và dịch vụ managed signing có thể tự tạo/tải profiles/certificates nếu account/roles cho phép; các signing assets có thể do nhà cung cấp quản lý. Kế hoạch tổ chức vẫn cần:

- Ai giữ quyền truy cập Apple Developer/App Store Connect?
- Nếu nhân viên hoặc machine rời khỏi tổ chức, ai tiếp tục archive/upload?
- Asset nào exportable, asset nào managed/non-exportable?
- Có thể tạo/renew identity/profile hợp lệ theo channel không?
- App ID/capabilities, entitlements và update continuity có được bảo toàn?

Không dùng `.p12` backup như **điều kiện duy nhất** khi provider managed signing vốn không cho export; thay bằng documented account-level recovery và build verification.

### 7.6. Signing renewal khác Bundle ID migration

Renew một Apple Distribution certificate và profile đúng tài khoản có thể cho build mới hợp lệ mà không đổi Bundle ID/App Store app record. **Đổi Team ID, Bundle ID hoặc entitlement groups** là quyết định định danh/đường nâng cấp riêng, có thể ảnh hưởng data/keychain/app groups/associated domains. Không biến một sự cố certificate hết hạn thành yêu cầu tạo app mới với Bundle ID khác nếu chưa có lý do và migration plan.

### 7.7. Certificates thay theo kênh, không gán một kết luận chung

Với App Store distribution, Apple xử lý phân phối và trust chain của App Store apps; expiration/renewal của developer distribution certificate **không nên tự suy rằng tất cả App Store apps đã cài sẽ dừng chạy**. Với development/ad hoc/enterprise provisioning, expiration/revocation/profile validity có thể ảnh hưởng cài/chạy theo kênh và thời điểm. Kiểm Apple docs cho loại profile/cert cụ thể và test trên thiết bị được quản lý.

### 7.8. iOS signing không thay APNs

Thay Apple Distribution certificate không đồng nghĩa cần thay APNs authentication key. Tuy nhiên nếu ứng dụng/đội còn dùng **APNs certificate-based authentication** cho server push, các chứng chỉ đó có vòng đời riêng; tránh gộp signing IPA với server-side push credential. Test push sau release nhưng quản lý inventory khác.

## 8. Apple: sao lưu signing identity và tái dựng môi trường ký iOS

### 8.1. Danh sách phải bảo toàn

~~~text
App identity:
  Apple Developer Team ID, Bundle ID, app record, capability IDs
Signing:
  certificate type, subject, serial/fingerprint, expiration
  corresponding private key reference and exportability
Provisioning:
  profile type, App ID, entitlements, certificate links
  device UDIDs only for channels that require them
Build:
  Xcode version, SDK, bundle version/build number, export method
Access:
  authorized Apple Developer/App Store Connect roles
Recovery:
  manual escrow or managed signing access with approval trail
~~~

Tránh lưu device UDIDs hoặc tên tài khoản cá nhân trong bảng inventory mở rộng nếu không cần; các metadata này cũng nên có quyền truy cập và retention phù hợp.

### 8.2. Tách public certificate và private identity

Tệp `.cer` hoặc public certificate fingerprint có thể đủ để **nhận dạng** signing identity, nhưng không thể tạo chữ ký mới. Bản xuất `.p12` chứa private key thì có thể hỗ trợ khôi phục **nếu đúng key, đúng password và policy cho phép**. Provisioning profile `.mobileprovision` không thay private key dù có certificate và entitlements. Đừng lưu một bộ `.cer + .mobileprovision` rồi đánh dấu `PRIVATE_KEY_BACKUP=PASS`.

### 8.3. Xuất PKCS#12 theo quy trình được phép

Với identity exportable ở macOS, Keychain Access hoặc tooling được tổ chức chấp thuận có thể xuất certificate+private key vào `.p12`. Yêu cầu:

- Chỉ account được ủy quyền mới được export.
- Xác minh identity đúng Team, certificate type, ngày hết hạn.
- Dùng encryption/password đủ mạnh, recovery secret escrow tách biệt.
- Upload ciphertext qua secret store có audit/retention; không qua hệ thống artifact công khai.
- Hạn chế quyền `read` trên vault và quyền import trên CI runner.
- Kiểm restore thử trên máy Mac/runner biệt lập và ghi fingerprint.
- Xóa temporary keychain sau job/diễn tập theo policy.

Không xuất production identity chỉ để thỏa một bài demo. Nếu identity do cloud-managed signing nắm giữ, dùng provider recovery/wiring thay vì tìm cách trích xuất.

### 8.4. Quan sát identity trên Mac không cần tiết lộ private key

~~~bash
# Chỉ là thao tác kiểm metadata trên macOS/Xcode host được ủy quyền.
security find-identity -v -p codesigning
~~~

Lệnh có thể liệt kê identities và hash public certificate; **không chứng minh account có quyền publish hay profile hợp lệ**. Không paste output/Keychain Access screenshots chứa thông tin tổ chức nhạy cảm lên kênh công khai. Một identity hiện trong Keychain nhưng `codesign` không có quyền private key hoặc profile không khớp vẫn có thể build fail.

### 8.5. Môi trường khôi phục thử

~~~text
1. Request approval for recovery rehearsal.
2. Create an isolated macOS test keychain with temporary access.
3. Import approved encrypted identity / restore managed signing access.
4. Inspect certificate fingerprint, Team ID and expiry.
5. Retrieve/regenerate correct provisioning profile where applicable.
6. Archive and sign a nonproduction variant or authorized test artifact.
7. Verify signature, entitlements and expected signing team.
8. Exercise distribution-specific validation/test install if required.
9. Record evidence; revoke temp access and dispose test keychain.
~~~

Nếu bước 4 kiểm chỉ certificate, bước 6 sẽ kiểm luôn private key usable. Một bản export được import thành công nhưng không ký được **không đạt** restore drill.

### 8.6. Provisioning profile thay đổi được mà không nhất thiết thay private key

Profile có thể cần tái tạo khi thêm thiết bị (development/ad hoc), đổi capabilities/entitlements, thay certificate được liên kết hoặc khi hết hạn. Profile và App ID phải khớp binary/project. **Không copy profile cũ mãi** vào CI nếu app capabilities hoặc signing certificate đã đổi; phát hiện mismatch bằng build/export validation và device installation.

### 8.7. Entitlements là một phần compatibility

Keychain access groups, App Groups, Associated Domains, Push notifications và các capabilities khác có thể liên quan Team ID/App ID/profile và chữ ký. Một ký thành công với certificate mới không chứng minh dữ liệu cũ còn truy cập được nếu nhóm cố ý đổi Team ID hay Keychain group. Diễn tập khôi phục cần test **đọc dữ liệu app đã cài**, liên kết app extension và deep links nếu feature sử dụng.

### 8.8. Automatic signing trong CI

Nếu chọn Xcode Cloud hoặc managed Apple signing, bí mật có thể do service quản lý chứ không cấp `.p12` cho mọi runner. Kiểm:

1. Quyền truy cập tổ chức và recovery owner.
2. Service-specific quota/approval/certificate management.
3. Nhân viên rời nhóm có làm hỏng quyền tạo archive hay không.
4. Khả năng ký cả development/TestFlight/App Store/ad hoc nếu sản phẩm cần.
5. Giới hạn export/cross-account và phương án chuyển CI provider.

Khả năng đổi provider khác với khả năng export private key; không hứa “tải khóa từ cloud về Mac” khi chưa xác minh provider hỗ trợ.

### 8.9. Không sao lưu Apple credential chung với private binary identity

App Store Connect API `.p8`, APNs `.p8`, private key của distribution certificate và credential đăng nhập Apple Developer là những bí mật **khác vai trò**. Mỗi loại có scope và recovery riêng. Nếu tất cả được đưa vào cùng một archive/vault role, mất một account đọc có thể dẫn đến lộ toàn bộ kênh phát hành lẫn push; áp least privilege và separation.

### 8.10. Điều kiện restore PASS cho iOS

Đúng identity/team/Bundle ID, private key usable hoặc managed signing đã xác thực, profile/entitlements hợp lệ, Xcode archive/export hoạt động trong kênh thử, test trên device phù hợp và dữ liệu nâng cấp được giữ. **Chỉ thấy certificate trong Keychain hoặc archive thành công trên Simulator chưa đủ**.

## 9. Apple: gia hạn, cấp lại và thu hồi chứng chỉ/profile theo kênh

### 9.1. Certificate sắp hết hạn: phân biệt đang phát hành ở đâu

Một certificate hết hạn có thể cản việc **ký bản mới** hoặc khiến provisioning không còn hợp lệ theo kênh. Không suy từ đó rằng **mọi** binary App Store đã phát sẽ đồng loạt dừng chạy; App Store và development/ad hoc/enterprise có trust/distribution rules khác. Xem chính sách hiện hành và test loại profile đang sử dụng.

### 9.2. Apple Distribution certificate renewal/reissue

Một quy trình mẫu:

~~~text
Current identity inventory + expiration date
  -> verify Apple Developer team and role permissions
  -> decide use managed signing or new authorized private key/CSR
  -> obtain valid certificate under correct team
  -> update/recreate provisioning profiles if required
  -> update Xcode/CI identities and export options
  -> archive/test distribution-like build
  -> verify Bundle ID, Team ID, entitlements and upgrade path
  -> retire old cert/key only after release dependencies checked
~~~

Không mặc định chứng chỉ mới giữ nguyên key pair; phải so fingerprint và key reference. **Reissue** certificate khác việc đổi app record hoặc signing identity mà hệ thống dùng để kiểm in-place upgrade.

### 9.3. Revocation khác expiration

**Expire:** certificate đến hạn hết hiệu lực theo thời gian. **Revoke:** tổ chức/provider thu hồi trước hạn, có thể ảnh hưởng ngay các workflows và profiles tùy channel. Khi nghi private key lộ, cần containment/revoke/replace phù hợp, nhưng trước khi thu hồi phải hiểu tác động đến development, enterprise, ad hoc và các app đang dùng chung identity.

Không giữ key bị nghi compromise làm production signer chỉ vì muốn tránh gián đoạn; cũng không revoke mọi certificate trong portal nếu chưa xác định chúng đang ký những app nào.

### 9.4. Provisioning profile: update devices và capabilities

| Thay đổi | Có thể cần làm gì? | Điều phải test |
| --- | --- | --- |
| Thêm thiết bị ad hoc | Tạo profile có device membership đúng | Cài/chạy trên device được chỉ định. |
| Đổi entitlements/capabilities | Recreate/update profile và app configuration | Keychain/App Groups/Push/Associated Domains. |
| Certificate được thay | Profile phù hợp signing identity mới | Archive/export/installation. |
| Profile hết hạn | Renew/regenerate theo channel | Bản development/ad hoc/enterprise theo policy. |
| Bundle ID/Team ID đổi | Không phải renewal đơn giản | App identity, data continuity, account migration. |

### 9.5. TestFlight là kênh thử khác với enterprise

TestFlight builds có hạn sử dụng và processing riêng; không lấy bằng chứng “TestFlight app còn mở hôm nay” để suy enterprise provisioned app cũng vậy. Ngược lại, enterprise certificate/profile lifecycle không đại diện App Store. Quy trình backup và incident phải ghi **distribution channel** ở mọi bug.

### 9.6. Enterprise distribution có blast radius lớn

Một enterprise signing identity có thể được dùng cho nhiều ứng dụng nội bộ; revocation/expiration có thể gây gián đoạn trên fleet tùy cấu hình/quy định Apple. Phải có app inventory theo certificate, MDM owner, nhóm thiết bị, kế hoạch phân phối bản thay thế và thông báo người dùng. **Không áp dụng enterprise certificate cho mục đích phát hành công khai ngoài điều khoản**.

### 9.7. APNs key không xoay cùng distribution certificate một cách máy móc

Nếu server dùng APNs token-based auth key, rotation theo lộ key/role/expiry provider-specific, cần có kiểm soát việc key cũ/mới và server deployments. Ứng dụng có thể cần re-register device token theo app/device lifecycle, nhưng **đổi APNs key không có nghĩa đổi bundle signing certificate**. Test push delivery riêng sau rotation; không nhúng APNs private key trong IPA.

### 9.8. App Store Connect API key cũng là kênh cấp quyền CI

API key dùng để upload/quản lý metadata hoặc automation theo quyền được cấp, không tự ký binary. Mất `.p8` riêng có thể yêu cầu tạo API credential mới theo chính sách Apple; không coi việc tạo lại `.p8` là phục hồi private code-signing identity. Ghi key ID, issuer/team role, scopes và owner; private bytes ở vault, không trong repository.

### 9.9. Trạng thái sau rotation phải được quan sát

Chỉ khi cert mới được nhận và archive/export thành công, profile/entitlements đúng, TestFlight/App Store processing hoặc kênh tương ứng chấp nhận, **bản update của app đang cài** hoạt động, mới nói rotation đã ổn. `codesign` exit code 0 trên Mac là một điều kiện cần nhưng không thay tất cả kiểm chứng.

### 9.10. Thu hồi identity cũ phải theo dependency graph

Trước khi revoke:

- Có app nào khác dùng cùng certificate/private key không?
- Profiles nào tham chiếu certificate cũ?
- CI machines/MDM apps/enterprise fleet đang phụ thuộc nó?
- Đã xác nhận distribution theo kênh và update continuity chưa?
- Có cần emergency policy nếu key bị compromise và chưa sẵn sàng chuyển đổi?

Với key bị lộ, ưu tiên containment/quản trị rủi ro cùng chủ tài khoản và security; **không trì hoãn vô hạn việc xử lý compromise để giữ pipeline xanh**.

## 10. Tách API credentials, app-signing keys và provider recovery

### 10.1. Đừng cho release job có quyền cao hơn cần thiết

Một CI job build Android không nhất thiết được phép reset Play signing keys; CI ký upload không cần quyền administrator của Play Console. iOS archive không nhất thiết cần quyền quản lý toàn bộ App Store Connect users, và server gửi push không cần download distribution `.p12`. Chia roles theo **build, sign, upload, approve, publish, revoke**.

### 10.2. Credential inventory phải có issuer và đối tượng dùng

~~~text
Credential: APPSTORE-CONNECT-CI-KEY-02
Principal: CI service identity
Issuer / key ID: recorded in secret manager metadata
Purpose: automated authorized upload or metadata action
Permissions: least privilege required by provider
Expiration / review: provider policy + local review date
Recovery: revoke/create scoped replacement via account admin
Not for: codesign IPA, APNs push signing, Android release APK
~~~

Tương tự, Google Play Developer API service-account credential không phải Android app signing key và không thể dùng để ký APK.

### 10.3. OAuth/CI access, 2FA và break-glass

Nếu người quản trị mất thiết bị 2FA hoặc đổi nhân sự, **account recovery** là một incident riêng so với **private key restore**. Tổ chức phải có ít nhất hai đường quản trị được phê duyệt, role offboarding và break-glass với audit, không dựa vào email/laptop của một người. Không thu thập recovery code qua chat; dùng approved secret escrow.

### 10.4. Keychain/Android Keystore trong app không phải kho khóa phát hành

Android Keystore và iOS Keychain thường dùng để bảo vệ token/credential tại thiết bị người dùng; **phần lớn release signing secrets được quản lý trong build/CI hoặc store signing services**, không “đồng bộ key từ app người dùng” để ký phát hành. Kịch bản backup thiết bị của user và backup signing material thuộc hai threat models khác nhau.

### 10.5. Một khóa có thể hỗ trợ nhiều ứng dụng nhưng tăng rủi ro

Tái sử dụng một Apple Distribution certificate hoặc Android release key trên nhiều app/channel có thể giảm thao tác quản trị nhưng tăng blast radius và phụ thuộc lẫn nhau. Tách danh tính khi provider/chính sách cho phép, giữ app certificate mapping và test update requirements; không chia sẻ khóa chỉ vì “cấu hình CI cho nhanh”.

### 10.6. Quyết định rotate credential theo exposure

| Sự cố | Thao tác cần đánh giá | Không nên suy |
| --- | --- | --- |
| App Store Connect API key lộ | Revoke/replace API credential, audit actions | Bắt buộc đổi iOS binary signing identity. |
| APNs server key lộ | Revoke/replace push auth credential, test provider/server | Phải thay Bundle ID của app. |
| Play API service account lộ | Revoke/rotate service credential và IAM, audit uploads | Thay Play app signing private key. |
| Android upload key lộ | Play upload key reset theo điều kiện; audit artifacts | App signing key tự động đổi. |
| Apple distribution private key lộ | Phân tích ảnh hưởng theo channel, revoke/reissue và migrate profiles | Mọi App Store app đang cài chắc chắn bị gỡ/chặn. |
| Self-managed APK signing key lộ | Containment, lineage/support analysis, thiết kế migration | Reset upload key Play sửa được kênh này. |

## 11. HSM/KMS, khóa không thể xuất và chữ ký từ xa

### 11.1. Phân biệt nơi lưu và nơi ký

Một key có thể:

1. Được tạo trên máy rồi lưu trong JKS/PKCS#12 **exportable**.
2. Được nhập vào KMS/HSM với quyền sử dụng có kiểm soát.
3. Được **tạo bên trong HSM/KMS**, đánh dấu non-exportable, cho phép gọi API ký nhưng không trả private bytes.
4. Được quản lý bởi dịch vụ signing của cửa hàng hoặc cloud service, có quy trình riêng.

“Có KMS” không tự bảo đảm khóa không xuất được, đạt FIPS, có backup hay có integration với `apksigner`/`codesign`; phụ thuộc **provider, key class, thuật toán, mode import/generation, IAM và signer integration**.

### 11.2. Vòng đời non-exportable key

~~~text
Authorized key creation inside provider boundary
  -> key reference + algorithm + public certificate/fingerprint
  -> policy: authorized signing identities and approvers
  -> signing request from release pipeline with artifact digest
  -> HSM/KMS returns signature (not private bytes)
  -> signing tool assembles/validates platform-specific package
  -> provider logs key use + CI logs artifact provenance
~~~

Đây là sơ đồ khái niệm. Android APK/AAB, Apple code signing và các signature formats có yêu cầu cryptographic primitives và packaging riêng. **Không mặc định mọi KMS sign-digest API có thể dùng trực tiếp để ký APK/IPA**; phải xác minh integration được platform signing tool và provider hỗ trợ.

### 11.3. “Backup” non-exportable key là kiểm soát khả năng phục hồi

Không thể lưu một bản sao `private.pem` nếu provider cấm export. Tổ chức cần:

- Availability và disaster recovery promises của provider/region/cluster.
- Có cơ chế replica/backup key object hay provider-managed durability không?
- Xử lý mất key ID, disabled/deleted key, account lockout và IAM compromise.
- Có thể chuyển quyền quản trị mà không thay key pair không?
- Nếu provider mất key không thể khôi phục, **đường upgrade signer** có được hỗ trợ không?
- Có documented RTO/RPO, service escalation và cost/tradeoffs không?

Không ghi `BACKUP=PASS` chỉ vì “KMS tự sao lưu”; cần bằng chứng chính sách provider và diễn tập **gọi ký bằng cùng reference** sau recovery scenario được hỗ trợ.

### 11.4. HSM key wrapping không tự tương đương export

Một số HSM có backup/wrapping/replication workflows với kiểm soát phần cứng, nhưng không đồng nghĩa private key được xuất thành bytes bình thường. Nếu provider cho phép backup encrypted wrapped key blob, lifecycle/restore vẫn phải tuân role và hardware boundary cụ thể. Không tự tạo công cụ “dump key từ HSM” để giảm chi phí vận hành.

### 11.5. Có thể dùng HSM cho Android nhưng phải kiểm thuật toán/signer

Android signing tooling yêu cầu formats và signature schemes; remote signing có thể cần provider/plugin/SDK hỗ trợ. Kiểm build pipeline có thể tạo Android artifact đúng signature schemes trên API mục tiêu, xuất certificate chain/public digest đúng, và **ký stable reproducible artifact**. Nếu remote signer không hỗ trợ signing algorithm cần thiết, đừng chuyển production key vào HSM mà không có đường test/rollback.

### 11.6. iOS identity non-exportable và managed signing

Apple/Xcode cloud signing, secure key storage và certificate services có những chế độ custody khác nhau. Một signing identity do dịch vụ quản lý có thể **không export ra Mac/CI khác**, do đó recovery là **account access và provider-managed continuity**, không phải `.p12` backup. Nếu cần chuyển từ managed signing sang tự vận hành, đánh giá khả năng cấp identity mới, provisioning và update continuity từng kênh trước.

### 11.7. Least privilege của signer API

Build workers có thể yêu cầu chữ ký nhưng không được tạo/xóa key, sửa IAM, xem private bytes hoặc thay đổi release approval. Signing request nên gắn artifact digest, application ID, approved environment, release ticket, người phê duyệt; key use audit phải cảnh báo bất thường. Nếu provider không hỗ trợ ràng buộc nội dung ký, dùng **bộ điều khiển workflow** trước khi gọi signer thay vì coi IAM `Sign` là chính sách đủ mạnh.

### 11.8. Key version không tự đồng nghĩa rotation app signer

KMS có thể có nhiều versions của symmetric encryption keys hoặc signing keys. Một `rotate` mặc định của symmetric KMS key thường phục vụ **mã hóa/giải mã dữ liệu**, không có cùng semantics với đổi **private-key signature identity** của APK/IPA. Nếu signer public key đổi, certificate fingerprints/trust chain cũng cần xem xét, đặc biệt Android update continuity. Đừng bật automatic rotation của release signing key mà không hiểu outcome platform.

### 11.9. Khả năng dịch chuyển nhà cung cấp

Nếu private key thực sự non-exportable, chuyển provider có thể buộc **new signing identity**; không tự bảo đảm cross-provider backup. Rủi ro vendor lock-in phải được chấp thuận trước onboarding, nhất là Android self-managed APK đã có installed base. Thiết kế dựa trên account-level continuity và platform-supported key transition; đối với Play-managed signing, đánh giá provider-specific upgrade process.

### 11.10. Diễn tập phục hồi key-reference

Một bài test hợp lệ có thể chứng minh: tài khoản vận hành cũ bị vô hiệu, người kế nhiệm được cấp quyền thích hợp qua break-glass, cùng key reference được gọi ký trong môi trường tách biệt, signature verify, event audit và quyền tạm thu hồi. Không giả lập xóa key production thật hoặc vô hiệu tất cả HSM vùng sản xuất chỉ để thử DR; dùng environment/test key cô lập và provider-sanctioned recovery exercise.

## 12. Thiết kế backup/restore thực chiến: an toàn, kiểm chứng được, có người sở hữu

### 12.1. Tách ba thứ phải khôi phục

~~~text
Release capability =
  (A) signing private key OR managed signing service authorization
  + (B) identity metadata and matching certificate/profile/configuration
  + (C) store/distribution account + CI/toolchain release permissions
~~~

Thiếu A có thể không ký được; thiếu B có thể ký sai app/entitlements; thiếu C có thể ký được file nhưng không upload/phát hành. Backup riêng một `.p12` mà mất account Store, key password hoặc pipeline policy **không đủ** để khôi phục phát hành.

### 12.2. Mục tiêu RPO/RTO cho signing capability

- **RPO (Recovery Point Objective):** Tổ chức cho phép mất tối đa bao nhiêu thay đổi inventory/cert/profiles/release configuration gần nhất. Với private signing key không thể tái tạo tùy ý, một bản backup **đúng key** thường quan trọng hơn snapshot mỗi ngày.
- **RTO (Recovery Time Objective):** Mất bao lâu để người được ủy quyền có thể ký, verify và gửi bản cập nhật an toàn sau incident; bao gồm restore, approval, CI rebuild, store acceptance và test update.
- **Không gộp** RTO nội bộ với SLA review/phân phối cửa hàng mà nhóm không kiểm soát; ghi component latency riêng.

Ví dụ số học RTO trong bài thực hành sẽ được ghi rõ giả định và các giai đoạn, không phải SLA Google/Apple.

### 12.3. Backup object cấu trúc đề xuất

~~~yaml
backupRecord: ESCROW-SIGN-2026-01
materialId: "<inventory identifier>"
materialClass: "exportable-private-identity"
encryption: "approved authenticated encryption, key wrapping"
ciphertextLocation: "<approved vault reference>"
recoveryAuthority: "<two authorized roles>"
metadataSnapshot:
  publicFingerprint: "<full verified digest>"
  appIdentifiers: ["<approved app IDs>"]
  validSigningChannel: "<release channel>"
backupCompletedAt: "<UTC timestamp>"
restoreTestedAt: "<UTC timestamp or NOT_RUN>"
restoreEvidence: "<sanitized ticket>"
retentionPolicy: "<policy and expiry>"
~~~

Bản ghi không chứa ciphertext/private bytes/password, chỉ tham chiếu. **Authenticated encryption** giúp phát hiện bản sao bị thay đổi; phải giữ quyền giải mã và quy trình recovery khi mất chính wrapping key.

### 12.4. Mã hóa và custody

Một thiết kế thường có:

- Backup dữ liệu key material (nếu exportable) dưới dạng **ciphertext có integrity protection**.
- Recovery credentials/tokens không lưu cùng repository/runner.
- Ít nhất hai approved custodians hoặc cơ chế cấp quyền khẩn cấp được audit.
- Khu vực lưu độc lập lỗi máy build, account nhân viên và CI workspace.
- Access log/cảnh báo khi download/decrypt và review định kỳ.
- Kịch bản người quản trị nghỉ việc, mất thiết bị MFA, mất vùng cloud/provider.

Không tự xây cryptographic escrow scheme mới trong script release; chọn hệ thống đã được security team phê duyệt, thử nghiệm khôi phục thật và ghi threat model.

### 12.5. Kiểm integrity của bản sao

Ciphertext hash/metadata giúp phát hiện trôi/tamper, nhưng hash một tệp backup không chứng minh nó chứa **đúng key**. Cần restore drill verify public certificate fingerprint và ký test artifact. So với expected fingerprint từ inventory có trusted provenance, không chỉ so fingerprint mà chính file backup tự khai báo.

### 12.6. Chuỗi quyền phê duyệt

~~~mermaid
flowchart TD
    INCIDENT["Incident or scheduled restore drill"] --> APPROVAL["Dual authorization + release ticket"]
    APPROVAL --> ACCESS["Time-bound access to encrypted backup or managed signer"]
    ACCESS --> RESTORE["Isolated restore/key reference recovery"]
    RESTORE --> CHECK["Fingerprint/identity and signature verification"]
    CHECK --> TEST["Test update/Store acceptance if applicable"]
    TEST --> CLOSE["Revoke temp access, retain sanitized audit"]
~~~

Trong trường hợp compromise nghiêm trọng, bảo vệ evidence, revoke/rotate có thể đi trước restore; sơ đồ là quy trình bình thường, không bắt buộc phải khôi phục **khóa bị lộ**.

### 12.7. Chu kỳ diễn tập

Định kỳ theo criticality, sau thay đổi custodian/provider/CI, sau rotate/renew, trước kỳ phát hành quan trọng. **Một lịch “mỗi quý” là lựa chọn nội bộ**, không tiêu chuẩn bắt buộc cho mọi dự án. Khi diễn tập, kiểm cả bản backup cũ phù hợp retention và key mới để tránh chứa stale identity không còn cấp quyền.

### 12.8. Kết quả diễn tập có thể FAIL dù giải mã được

Ví dụ:

- Khôi phục đúng key nhưng certificate đã hết hạn và không có replacement profile hợp lệ.
- Nhân viên mới không có quyền App Store Connect/Play Console.
- JKS alias/pwd đúng nhưng CI không dùng được vì algorithm/toolchain mismatch.
- `.p12` import thành công nhưng profile/Team ID không khớp.
- Restore rồi ký APK có signer khác expected, update fail.
- Logs chứa private-key material/password khi debug restore.

Mọi tình huống trên phải được báo FAIL/NEEDS_REMEDIATION, không gộp thành “khôi phục thành công”.

### 12.9. Không biến backup thành đường vượt kiểm soát

Nếu một tài khoản đọc được ciphertext **và** unwrap key, họ có thể âm thầm ký trái phép. Phân tách quyền và kiểm SoD: người sửa code không tự cấp quyền production signing; người giữ escrow không tự phát bản app; release candidate cần approval và provenance. Không nên in keystore password ra logs dù job chạy trong private runner.

### 12.10. Thời gian, audit và bằng chứng tối thiểu

~~~text
Ticket: DR-SIGN-014
Start/end timestamps (UTC) and time-to-restore:
Material IDs and purpose, no private bytes:
Approval records:
Backup or key-service references:
Expected and actual public certificate fingerprints:
Test artifact digest, signer verification:
Store/device integration result or NOT RUN:
Temp access revoked at:
Residual risk and next owner:
~~~

Không dùng screenshot màn hình hiển thị mật khẩu hoặc export secret vault content làm bằng chứng.

## 13. Signing trong CI/CD: không biến pipeline thành nơi rò khóa

### 13.1. Tách build, sign, upload, publish

Một mô hình có kiểm soát:

~~~mermaid
flowchart TD
    SOURCE["Reviewed commit + locked dependencies"] --> BUILD["Build isolated artifact"]
    BUILD --> DIGEST["Hash + provenance + scans"]
    DIGEST --> APPROVE["Authorized release approval"]
    APPROVE --> SIGN["Restricted signing job/service"]
    SIGN --> VERIFY["Verify signature, identity, entitlements"]
    VERIFY --> UPLOAD["Store/API upload via scoped credentials"]
    UPLOAD --> GATE["Store processing + staged tester checks"]
    GATE --> RELEASE["Authorized publish/rollout"]
~~~

Không phải tổ chức nào cũng cần một service signing riêng, nhưng **vai trò và điểm kiểm** phải tách về policy. Người có quyền sửa source/CI config trong PR không được tự chạy signing production trên fork hoặc workflow chưa được duyệt.

### 13.2. Ranh giới tin cậy của runner

Release secrets chỉ đi vào jobs được bảo vệ; pin runner/container images/versions, không chạy untrusted pull-request code trong cùng bước có private signing key. Nếu dùng self-hosted runners, xem xét persistence trên disk, shared workspace giữa jobs, quyền admin và log collection. Prefer short-lived runners/sandbox, cô lập network, không tải toàn bộ vault vào environment.

### 13.3. Các lỗi cấu hình dễ rò

| Sai sót | Nguy cơ | Kiểm soát |
| --- | --- | --- |
| JKS/`.p12` commit vào Git, dù sau xóa commit | Vẫn còn trong lịch sử/forks/backups | Treat compromise, rotate và điều tra; không chỉ xóa HEAD. |
| Passphrase qua command-line literal | Process list/history/CI logs | Provider/secret manager injection, tránh echo. |
| CI uploads toàn bộ working directory | Secrets nằm trong build artifacts | Allowlist artifacts, exclude decrypted key files. |
| PR from fork có production secret | Lấy cắp key bằng modified build script | Protected branches/environments, approvals, secret isolation. |
| Credential tái sử dụng dev/staging/prod | Lộ từ môi trường thấp | Tách credentials/roles. |
| Runner dùng cùng workspace nhiều job | Tệp giải mã còn sót | Ephemeral workspace, cleanup verified. |
| Signer cấp quyền luôn cho mọi repo | Unauthorized signing | IAM theo repo/job/environment và approval. |
| Auto-fallback debug key nếu missing secret | Release sai signer | Fail closed và alert. |

### 13.4. Hạn chế chữ ký trái phép

Khi key được bảo vệ tốt nhưng CI có quyền ký bất kỳ commit nào, kẻ có quyền sửa workflow vẫn có thể tạo bản app độc hại rồi ký. Vì vậy cần **provenance và signed release policy**: commit từ branch được bảo vệ, reviewer độc lập, version/track kiểm, artifact digest được approved trước khi ký, signer/service audit. Không chỉ bảo vệ bytes private key; bảo vệ **quyền yêu cầu chữ ký**.

### 13.5. Pin toolchain và tính tái lập

Lưu Android Gradle Plugin/Gradle/JDK/build tools/NDK versions, Xcode/SDK/CocoaPods/Swift versions, dependency locks/SBOM khi phù hợp. Hai artifacts từ cùng source nhưng toolchain khác có thể khác bytes và permissions; signature verify chỉ nói artifact không bị đổi sau khi ký, không đảm bảo source provenance. Tái lập build hỗ trợ audit nhưng không thay code review hay store approval.

### 13.6. Tránh ghép private key vào container image

Docker image/runner snapshot và shared cache có thể lưu keystore; không bake `.jks`, `.p12` hoặc APNs `.p8` vào image layers, kể cả xóa ở layer sau. Cấp private material hoặc signing service permission **chỉ trong release job**, giới hạn scope/time và đảm bảo artifacts không chứa vault contents.

### 13.7. Android Play upload và Google Play API credentials tách rời

CI cần **upload signing private key** để ký AAB theo workflow, và có thể cần **Google Play Developer API credential** để upload/publish theo quyền cụ thể. Hai secrets khác nhau; reset upload key không cần reset API service account trừ khi bị lộ/đổi role. Một worker chỉ upload artifact không cần khả năng thay app signing key của Play.

### 13.8. Apple signing và upload cũng tách rời

CI có thể có code-signing identity/profile hoặc quyền Xcode managed signing; riêng `App Store Connect API Key` được dùng cho upload/automation với scope được cấp. Một archive ký thành công nhưng upload fail do API credential không phải lỗi private distribution key. Ngược lại upload thành công chưa có nghĩa Store processing/entitlements/device install đạt.

### 13.9. Kiểm fingerprint và Team ID như build gate

Trước upload:

~~~text
Expected Android upload certificate SHA-256 from verified inventory
Actual signed upload artifact certificate SHA-256
Must match exactly for intended Play upload.

Expected self-distributed APK signer or approved lineage
Actual APK signer / signature scheme / OS targeting
Must match authorized distribution policy.

Expected Apple Team ID, Bundle ID, entitlements, profile/channel
Actual signed archive/export identity and embedded entitlements
Must match distribution policy.
~~~

**Không hardcode một fingerprint cũ vĩnh viễn** trong check khi có approved rotation; kiểm theo versioned release policy với explicit old/new identities. Đừng lấy công khai một certificate từ Internet rồi dùng làm trusted expected value khi chưa xác thực nguồn.

### 13.10. Không lưu private bytes trong provenance

Provenance gồm artifact hash, commit, toolchain, signer certificate fingerprint/key ID, release approval, track, time và signer audit event ID. Private key, passphrases, raw upload tokens và API private `.p8` **không** nằm trong provenance. Có thể dùng cryptographic attestations do trusted service ký theo policy, nhưng không nhầm attestation với APK/IPA code signature.

### 13.11. Rotation CI secret là thay đổi production

Khi thay upload JKS/`.p12`/KMS key reference, dùng release ticket, verify expected signer ở sandbox rồi mới thay production environment secret. Một typo alias hoặc mất password có thể khiến build fail; **fail đóng** là trạng thái an toàn hơn ký bằng khóa lạ. Rollback secret reference chỉ hợp lệ nếu old material vẫn đáng tin và platform chấp nhận; không quay lại key bị lộ.

### 13.12. Kiểm một pipeline trên tất cả tracks

Play internal testing, closed testing, production, TestFlight và enterprise/internal channels có quyền/cấu hình khác. Test đúng lane mà key sử dụng; một internal build bằng debug certificate chưa đủ để chứng minh production AAB/IPA signing và Store acceptance. Đối với TestFlight, kiểm processing và tester installation; đối với MDM/enterprise, kiểm đúng certificates/profiles của kênh.

## 14. Quy trình xoay vòng có kiểm soát và kế hoạch cắt chuyển

### 14.1. Định nghĩa trước khi làm

~~~text
Change ID: KEY-ROT-0XX
Trigger: loss / compromise / planned renewal / policy requirement
Platform + channel + app identifiers:
Old material ID and public fingerprint:
New material ID and public fingerprint:
Operation: password change / upload reset / app-key upgrade /
           certificate renewal / key replacement / provider migration
Provider eligibility verified at:
Installed-base and OS/API/version cohorts affected:
Distribution accounts and roles:
Test / rollback / forward-fix plan:
Approvals + audit owner:
~~~

“Rotate signing key” mà không điền **operation** cụ thể thường quá mơ hồ để an toàn.

### 14.2. Trình tự bình thường

~~~mermaid
flowchart TD
    INV["Inventory + impact/compromise assessment"] --> ELIG["Verify provider/channel eligibility"]
    ELIG --> NEW["Create/authorize new identity in approved custody"]
    NEW --> TEST["Sign + verify isolated artifact"]
    TEST --> UPDATE["Controlled update/install tests on supported cohorts"]
    UPDATE --> INTEG["Check integrations, Store processing, app data"]
    INTEG --> CUT["Approved CI/store cutover and staged distribution"]
    CUT --> OBS["Observe fingerprints, installs, auth, crashes"]
    OBS --> RETIRE["Retire old credential when safe and authorized"]
~~~

Nếu key bị nghi compromise, containment có thể cần **trước** các bước thử nghiệm thông thường; không giữ “old compromised key” sống chỉ để đầy đủ sơ đồ.

### 14.3. Preflight trước cutover

- Đã xác định app/kênh/bản cài đang dùng old identity.
- Đã xác nhận Google/Apple/provider **hỗ trợ** operation mong muốn.
- Có actual new key/cert/provisioning reference và expected fingerprints.
- CI có thể ký/verify artifact thử mà không lộ private bytes.
- Có test A0→A1/old→new trên device/API cohorts cần thiết.
- Đã cập nhật integration certificate allowlists/associated domains/SDK registration khi cần.
- Có break-glass plan, owner, metrics và thông báo khi sự cố.
- Có quyết định GO/NO-GO với rủi ro chưa kiểm rõ.

### 14.4. Cắt chuyển không nên đồng thời nâng SDK và DB schema lớn

Đổi signing key, nâng Android `targetSdk`, nâng Swift/Xcode SDK, đổi database và đổi backend cùng lúc làm điều tra lỗi khó hơn. Khi có thể, chia phát hành:

~~~text
R0: baseline app, original signing identity.
R1: same code/business behavior, approved signer/cert transition.
R2: independent SDK/target/dependency/data migrations.
~~~

Nếu policy/store deadline buộc kết hợp, ghi **confounding factors** và mở rộng regression; không kết luận lỗi update do signer nếu migration mới cũng làm app crash.

### 14.5. Fingerprint thay nhưng API integrations chưa cập nhật

Một số integration kiểm package name + SHA fingerprint, entitlement/application identifier hoặc Team/Bundle ID. Sau transition, app có thể **cài được** nhưng đăng nhập federated, map API, app links hoặc signature-based permissions không hoạt động. Test end-to-end các tính năng phụ thuộc identity thay vì chỉ “installer succeeded”.

### 14.6. Cắt chuyển theo cohort

Android Play app signing key upgrade có thể phụ thuộc OS/API và cơ chế Play; với Apple certificate renewal, test App Store/TestFlight processing và các kênh khác riêng; với self-managed APK, device/API matrix quan trọng. Không dùng một percentage rollout để bỏ qua các OS cũ có thể không hỗ trợ lineage. **Mỗi cohort cần denominator và exact installed artifact identity**.

### 14.7. Phản ứng khi update fail

Tạm dừng publish/rollout nếu installer từ chối signature, profile mismatch hoặc certificate-based integration fail rộng. Không đề nghị gỡ app và xóa dữ liệu ngoại tuyến làm workaround mặc định. Kiểm package/Bundle ID, version, signer fingerprints, store channel và OS build trước khi quyết định forward-fix, re-provision hoặc hướng dẫn migration người dùng.

### 14.8. Đóng thay đổi khi nào?

Chỉ khi:

1. Signing/Store account workflow đã chấp nhận vật liệu mới.
2. Artifact cuối được xác minh danh tính và provenance.
3. Update từ installed baseline thành công trên cohorts mục tiêu, dữ liệu còn.
4. API integrations/entitlements/permissions còn hoạt động.
5. Không có anomaly nổi bật trong rollout monitoring.
6. Quyền old material được thu hồi/đưa vào retention escrow **đúng policy**; không xóa trước khi đánh giá compatibility.
7. Runbook/backup inventory và restore drill của identity mới được cập nhật.

### 14.9. Old key retirement không phải chỉ `rm release.jks`

Cần kiểm nhiều bản sao ở vault, CI secrets, build runners, laptop, managed service keys, profile/certificate references, scheduled jobs và partner stores. Đối với private key bị lộ, dùng containment/revocation theo provider; xóa local file không xóa key đã bị sao chép. Đối với key cũ vẫn cần hỗ trợ legacy installation, phải có thời hạn/dual-control policy và rủi ro được duyệt.

### 14.10. Không dựa vào khả năng hoàn nguyên không có thật

Nhiều thao tác signing/Store là irreversible hoặc có điều kiện rollback. Nếu không thể quay lại key/cert cũ, plan phải có **forward-fix, backup user data, kênh support và communication** trước GO. Một phiên bản cũ ký đúng key nhưng `versionCode` thấp không tự cài đè bản mới, và một iOS app khác Bundle ID không tự kế thừa local data.

## 15. Runbook sự cố: nhận diện, cô lập, khôi phục, xoay vòng và báo cáo

### 15.1. Phân biệt ba trạng thái khẩn cấp

| Tình trạng | Mức rủi ro | Hướng đầu tiên |
| --- | --- | --- |
| **Lost access**, chưa có dấu hiệu lộ | Hotfix/release bị chặn | Kiểm inventory, backup/escrow, account recovery, restore drill. |
| **Suspected compromise** | Có thể bị ký/upload trái phép | Cô lập, thu thập dấu vết, revoke/reset theo provider, điều tra artifacts. |
| **Expired/mismatched** certificate/profile | Không tạo/export/cài được release theo kênh | Kiểm cert/profile/identity expiry/entitlements/channel, renew theo policy. |

Không xử lý “mất file keystore” bằng cùng runbook với “private key đã bị đẩy lên Git public”. Khóa nghi bị lộ cần response bảo mật, không chỉ khôi phục hoạt động build.

### 15.2. Runbook A — Android mất Play upload key

~~~text
1. Freeze production signing change; confirm exact app/Play enrollment.
2. Determine if old upload key is missing vs actually compromised.
3. Audit Play Console app signing/upload certificate fingerprints.
4. Check approved encrypted escrow/restore; avoid unauthorized copies.
5. If needed, request upload-key reset via authorized Play workflow.
6. Register new upload certificate as required; wait for acceptance.
7. Update protected CI material, never commit JKS/password.
8. Sign/upload a permitted test artifact; verify expected upload cert.
9. Test Play install/update behavior and capture sanitized evidence.
10. Revoke/retire exposed old material and close incident audit.
~~~

Điều quan trọng: việc này thường **không đòi tự thay Play app signing private key**, vì hai vai trò khác nhau. Nếu tài khoản Play cũng mất quyền, xử lý account recovery/roles song song, không thử vượt cơ chế xác thực.

### 15.3. Runbook B — Android tự phân phối APK mất private signing key

~~~text
1. Identify installed APK certificate identity and distribution channels.
2. Determine whether exact key can be restored from authorized escrow.
3. If safe, restore same key in isolated environment and verify digest.
4. If no restore, assess supported Android signing lineage/OS cohorts.
5. Evaluate MDM/provider update mechanisms and user data backup path.
6. Test in-place update on old installed APK across OS/API cohorts.
7. If incompatible, prepare authorized migration/reinstall only after
   offline drafts/data recovery and clear user communication.
8. Do not assume Google Play upload reset fixes self-managed APK.
~~~

Nếu khóa không còn và OS/kênh không hỗ trợ một trust-preserving transition, có thể **không có cách an toàn để nâng cấp tại chỗ**. Báo blocker thực thay vì hứa khắc phục đơn giản bằng `keytool`.

### 15.4. Runbook C — Android nghi app signing identity bị lộ

Phân loại app signing key do Google quản lý hay self-managed; thu thập artifact/upload logs, vai trò accounts/CI, public fingerprints và app update observations. Khi có nghi ngờ compromise, ưu tiên containment và phối hợp security/Store provider; đánh giá app signing key upgrade/lineage theo khả năng platform. Kiểm các integration tin cậy fingerprint và thông báo các nhóm ứng dụng phụ thuộc chữ ký. **Không phát bản thử ký bằng key mới trên production track** nếu chưa có gate và device test.

### 15.5. Runbook D — Apple Mac cũ bị hỏng, cần tiếp tục phát hành

~~~text
1. Inventory Team ID, Bundle ID, certificate and profile for channel.
2. Determine exportable identity backup or Apple managed signing path.
3. Recover credentials/account roles through approved process.
4. Import authorized .p12 into isolated Mac keychain, OR restore
   managed signing access without claiming private-key export.
5. Verify certificate fingerprint and private-key availability.
6. Retrieve/regenerate valid profile/entitlements as required.
7. Archive/export test build with pinned Xcode and correct channel.
8. Verify signing team, Bundle ID, capabilities and install/update.
9. Revoke temporary keychain/CI access and archive audit evidence.
~~~

Tệp `.cer` không thể tự phục hồi private key. Nếu cert cũ không thể dùng, xem đường cấp identity/profile mới và khả năng update theo kênh. Không kết luận App Store users cần cài lại chỉ vì một Mac bị mất.

### 15.6. Runbook E — Apple distribution certificate hết hạn

1. Xác nhận loại certificate và **distribution channel** của app bị ảnh hưởng.
2. Kiểm xem lỗi xảy ra lúc archive, export, upload, cài hay chạy trên thiết bị; không gộp.
3. Kiểm Apple Developer roles, số lượng/cấp chứng chỉ và profile dependencies theo policy hiện hành.
4. Renew/reissue signing identity phù hợp, cập nhật profile và CI/Keychain.
5. Verify signature/Team/entitlements, thử TestFlight/App Store hoặc ad hoc/enterprise theo đúng kênh.
6. Chỉ revoke old certificate khi đã hiểu ảnh hưởng tới tất cả dependent apps/installed enterprise fleet.

### 15.7. Runbook F — Repo/CI log lộ JKS, p12 hoặc private p8

~~~text
1. Isolate access and preserve incident evidence; restrict artifact paths.
2. Classify which private credential is exposed and which accounts/roles.
3. Revoke/reset/rotate via provider-specific mechanism as appropriate.
4. Audit signing/upload/publish/push actions during exposure window.
5. Replace affected secrets in approved vault and protected workflows.
6. Review repository history, caches, runner snapshots and backups.
7. Test artifact update continuity before shipping a replacement key.
8. Review why secret entered log/repo and add CI preventive controls.
9. Communicate to affected owners/users under response policy.
~~~

Xóa commit HEAD hoặc đổi password JKS **không thu hồi private key bytes đã bị sao chép**. Nếu cert đã sign multiple apps, phân tích blast radius trước revoke và ưu tiên phòng chống giả mạo phát hành.

### 15.8. Runbook G — HSM/KMS không khả dụng

Kiểm key reference còn tồn tại hay chỉ signer API outage, IAM/role bị revoke, account billing/config, region/provider incident, algorithm/cert mismatch. Dùng provider-supported disaster recovery/replica/alternate authorized signer theo thiết kế; **không tạo key mới cùng alias** như một “failover” tự động. Nếu provider non-exportable key mất vĩnh viễn, gọi security/platform owner để đánh giá supported key transition và installed-base continuity.

### 15.9. Runbook H — Ứng dụng đã ký nhưng Store từ chối hoặc không cập nhật được

~~~text
Android:
  expected package + versionCode and upload/app signing cert?
  which artifact was verified: uploaded AAB or Play-delivered APK?
  is update from Play, sideload or enterprise channel?
  does installed OS support intended rotated lineage?

iOS:
  bundle ID + Team ID + signing certificate + profile type correct?
  entitlement requirements and associated app groups unchanged?
  archive/export/store processing errors or device install errors?
  is this TestFlight, App Store, ad hoc or enterprise?

Both:
  preserve user data; never recommend uninstall before recovery plan.
~~~

Không paste full Keychain/keytool secret output vào support ticket. Dùng public fingerprint, error code, artifact hash, OS version và sanitized build logs.

### 15.10. Hậu kiểm sau incident

Một postmortem cần mô tả **sự kiện, thời điểm, key IDs (không phải bytes), build/track affected, blast radius, lost release time, user data impact, bước containment, khôi phục có chứng cứ, corrective controls và owner**. Nếu chưa xác định chính xác key bị lộ, ghi `UNKNOWN/PENDING_INVESTIGATION`, không tự gọi “đã xử lý”.

## 16. Ma trận 64 ca SIG01–SIG64: diễn tập có phạm vi và kết quả kiểm chứng

**Toàn bộ SIG01–SIG64 là kế hoạch thử nghiệm, không phải kết quả đã chạy.** Mỗi ca là **kịch bản độc lập**, trừ khi mô tả timeline riêng. Kết quả phải có đúng key/material ID, platform, channel, expected/actual, app build, test environment và evidence (không chứa private bytes). Không đánh PASS cho một hành vi chỉ đọc được trên lý thuyết; nếu không có điều kiện làm thử, ghi `NOT RUN` hoặc `N/A` với lý do.

### 16.1. SIG01–SIG08: inventory và ranh giới danh tính

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG01** | Có `.cer` nhưng không có private key. | Không đánh `signing identity restored`; kiểm custody/reissue path. |
| **SIG02** | Có `.p12` trong vault nhưng mất recovery password. | Restore BLOCKED, escrow/recovery policy cần sửa. |
| **SIG03** | Play Console có app signer khác upload signer. | Inventory ghi **hai public fingerprints/roles** riêng. |
| **SIG04** | Same Android package name nhưng Play và enterprise signatures khác. | Không assume cross-channel in-place update. |
| **SIG05** | Apple Team ID và Bundle ID không đồng nhất với archive target. | Signing/export validation FAIL; không upload sai app. |
| **SIG06** | Apple provisioning profile có entitlement khác app. | Build/export/install failure được phát hiện, cập nhật profile hợp lệ. |
| **SIG07** | Người rời công ty là admin/sole custodian. | Có account recovery/role transfer đã phê duyệt và audit. |
| **SIG08** | Một API key App Store Connect bị gọi là IPA private signing key. | Phân loại sai, sửa inventory và recovery flow. |

### 16.2. SIG09–SIG16: encrypted backup và restore drill

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG09** | Exportable JKS backup ciphertext + separate escrow. | Authorized restore thử, fingerprint **đúng**. |
| **SIG10** | JKS mới tạo cùng alias nhưng private key khác. | Fingerprint mismatch; **không** gọi restore thành công. |
| **SIG11** | Đổi password file JKS giữ private key. | Certificate identity không đổi; không xem là key rotation. |
| **SIG12** | Encrypted backup bị sửa một byte. | Integrity verification FAIL, không sử dụng signing material. |
| **SIG13** | Backup nhập được nhưng không ký artifact. | Restore drill FAIL, xem quyền/alias/toolchain. |
| **SIG14** | iOS `.p12` import trong isolated Mac. | Verify private identity + profile/export/install khi applicable. |
| **SIG15** | Apple managed identity không cho export private bytes. | Kế hoạch provider-managed recovery, không tự dump key. |
| **SIG16** | Drilled restore xong runner còn file/key permission. | Cleanup/credential revoke FAIL, sửa lifecycle/retention. |

### 16.3. SIG17–SIG24: Android Play và tự phân phối

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG17** | Mất Play upload JKS, app enrolled Play App Signing. | Kiểm/reset upload key theo policy, app signer không tự đổi. |
| **SIG18** | Play upload key reset rồi CI vẫn ký bằng key cũ. | Play upload không được giả PASS; cập nhật reference/fingerprint. |
| **SIG19** | Upload AAB bằng key mới được chấp nhận. | Kiểm thêm APK cuối và Play install/update; upload ≠ install proof. |
| **SIG20** | Play app signing key upgrade requested. | Kiểm eligibility/device API cohorts và integrations trước release. |
| **SIG21** | Self-managed APK mất signer, không backup. | BLOCKED hoặc validated lineage/migration plan, không đổi JKS tùy tiện. |
| **SIG22** | New signer without accepted lineage updates old APK. | Installer rejects expected, không xóa app/draft để “fix”. |
| **SIG23** | Signature lineage passes API mới, fail API cũ. | Scope support theo OS, no blanket compatibility claim. |
| **SIG24** | Play APK và enterprise APK khác signing identity. | Test chuyển kênh, report incompatibility/data migration. |

### 16.4. SIG25–SIG32: Android artifacts và integrations

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG25** | `apksigner verify` APK release-like. | Signature/cert/scheme được check với expected channel. |
| **SIG26** | `versionCode` tăng nhưng signer sai. | Update vẫn fail, không coi version là fix chữ ký. |
| **SIG27** | Play upload signer fingerprint bị nhầm thành device signer. | Báo mapping sai, phân biệt AAB upload/Play APK. |
| **SIG28** | OAuth/map SDK gắn cert fingerprint cũ. | Cập nhật registration đúng staged certs, test login/maps. |
| **SIG29** | App A0 có D-17 offline rồi update A1. | Update in place và durable data preserved. |
| **SIG30** | CI thiếu keystore, script tự tạo key mới. | Fail closed; no hidden release signer change. |
| **SIG31** | Debug APK test được nhưng production AAB chưa thử. | Production lane NOT RUN, không claim update continuity. |
| **SIG32** | Partner MDM installer trả signature mismatch. | Giữ user data, điều tra signing identity và channel. |

### 16.5. SIG33–SIG40: Apple certificates, profiles và distribution

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG33** | Distribution cert hết hạn, App Store app đã cài. | Không tự nói mọi user bị khóa; phân loại new release vs installed app. |
| **SIG34** | Development profile hết hạn trên test device. | Renew/re-provision theo đúng channel, test cài/chạy. |
| **SIG35** | Enterprise certificate bị revoke. | Điều tra fleet/profile impacts, coordinated MDM response. |
| **SIG36** | Tạo Apple Distribution identity mới, Bundle ID giữ. | Archive/export/profile/Store workflow hợp lệ, test upgrade. |
| **SIG37** | Build App Store và ad hoc dùng sai export/profile. | Phát hiện channel mismatch, không coi mọi IPA giống nhau. |
| **SIG38** | Thêm entitlement Keychain/App Group khi renew. | Kiểm profile capability và dữ liệu cũ còn truy cập. |
| **SIG39** | iOS certificate còn, private key đã mất. | Không ký được bằng cert một mình; authorized reissue/restore. |
| **SIG40** | Managed signing recover nhưng mất Apple Developer admin. | Recovery chưa hoàn chỉnh, cần account role/break-glass. |

### 16.6. SIG41–SIG48: API credentials, HSM và audit

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG41** | App Store Connect `.p8` bị lộ. | Revoke/replace API credential, không tự đổi IPA signing key. |
| **SIG42** | APNs auth key bị lộ. | Server push credential rotation, không đổi Bundle ID tùy tiện. |
| **SIG43** | Google Play API service account bị thu hồi. | CI upload auth fail riêng, signer/certificate still classified. |
| **SIG44** | HSM non-exportable key: yêu cầu export PKCS#12. | Not supported; dùng provider recovery/signing test. |
| **SIG45** | HSM IAM mất quyền `Sign` nhưng key còn. | Authorized role recovery, không sinh key mới. |
| **SIG46** | KMS symmetric key auto-rotate được bật. | Không giả Android/iOS app signing key cũng rotate an toàn. |
| **SIG47** | CI signer request không có release approval. | Signing job denied/held theo policy, audit event rõ. |
| **SIG48** | Key reference/algorithm không được signing tool hỗ trợ. | Integration FAIL, không migrate production trước khi sửa. |

### 16.7. SIG49–SIG56: CI/CD và supply-chain controls

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG49** | Pull request không tin cậy cố đọc production keystore. | Không có secrets trong untrusted job; alert policy. |
| **SIG50** | `.p12`/JKS bị gói vào CI artifact. | Artifact allowlist FAIL, quarantine/delete theo response plan. |
| **SIG51** | Signing password in command history/log. | Secret exposure response, loại cách truyền plaintext. |
| **SIG52** | Build toolchain đổi, signer fingerprint vẫn đúng. | Vẫn cần artifact provenance/security regression, fingerprint chưa đủ. |
| **SIG53** | CI tạo artifact từ unreviewed source branch. | Protected-environment approval gate chặn production sign/publish. |
| **SIG54** | Signing job thành công nhưng Store upload bị 401. | Tách API credential failure khỏi private signing key. |
| **SIG55** | Signed artifact hash không khớp approved digest. | Chặn publish, kiểm artifact mutation/build substitution. |
| **SIG56** | Runner còn decrypted keystore sau job. | Cleanup failure, invalidate temporary access/snapshot policy. |

### 16.8. SIG57–SIG64: release gate, khôi phục và incident

| ID | Thử nghiệm | Kết quả kỳ vọng |
| --- | --- | --- |
| **SIG57** | Chỉ test restore file, chưa tạo artifact ký. | Restore status NOT RUN/INCOMPLETE, không PASS. |
| **SIG58** | Key rotation thử trên OS mới, không thử OS cũ còn hỗ trợ. | Update continuity unverified, limited/NO-GO review. |
| **SIG59** | App ký mới cài được nhưng API OAuth fingerprint sai. | End-to-end FAIL; cập nhật allowlist và regression. |
| **SIG60** | Rollout bị chặn sau 10% installs, một số users đã cài. | Mitigation/hotfix cho installed base, không giả rollback binaries. |
| **SIG61** | Suspected compromised signing key, backup còn dùng được. | Contain/revoke/rotate theo provider; không dùng backup nghi lộ. |
| **SIG62** | Provider signing outage, key vẫn tồn tại. | Recover access/service theo playbook, không tạo identity mới tự động. |
| **SIG63** | App upgrade fail; người dùng còn nháp offline. | Không hướng dẫn uninstall xóa dữ liệu nếu chưa recovery/consent. |
| **SIG64** | Go/no-go committee chỉ có public cert và chưa có owner. | NO-GO/NOT RUN cho signing/restore, phân công custodian/evidence. |

### 16.9. Mẫu evidence một ca thay đổi signer

~~~yaml
caseId: SIG36
platform: ios
channel: app-store
candidate: "<app version and commit>"
oldIdentity: "<public metadata reference>"
newIdentity: "<public metadata reference>"
bundleId: "<actual authorized bundle ID>"
teamId: "<actual team ID>"
profileAndEntitlements: "<checked version>"
testDeviceAndOs: "<actual or NOT_RUN>"
expected: "archive/export + Store validation + supported update path"
actual: "NOT_RUN"
evidence: "<sanitized CI/store/device links>"
privacyCheck: "<no key/password in artifacts>"
owner: "<release role>"
~~~

### 16.10. Bằng chứng “đã ký” không phải “đã phát”

Một unit script tạo signed APK/IPA chỉ chứng minh signing stage cụ thể. Cần bổ sung provider acceptance, install/update, offline data continuity, integration/cert trust, app entitlement và server authorization nếu tuyên bố **phát hành an toàn**. Tất cả 64 ca trên là **kế hoạch**, không có case nào tự được ghi PASS khi chỉ soạn Markdown.

## 17. Bài thực hành FieldNotes: bảo vệ và chuyển giao khả năng phát hành

### 17.1. Bối cảnh và dữ liệu giả dùng cho toàn bài

Ứng dụng **FieldNotes** có ba kênh phân phối: (1) Android Google Play `com.example.fieldnotes`, (2) Android APK trực tiếp cho đội kiểm tra hiện trường qua MDM với **package khác** `com.example.fieldnotes.enterprise`, và (3) iOS App Store/TestFlight `com.example.fieldnotes.ios`. Một máy Mac CI cũ bị hỏng và người phụ trách phát hành Android rời công ty. Nhóm phải phục hồi khả năng ký/đẩy bản mới, giảm phụ thuộc cá nhân và tránh phá update path hay nháp offline.

| Mã/asset giả | Thuộc tính | Ghi chú |
| --- | --- | --- |
| `A-PLAY-APP` | Play-managed app signing key, public fingerprint `FP-PA-01` | Google Play nắm giữ theo cấu hình giả định. |
| `A-PLAY-UP` | Developer upload key, cert fingerprint `FP-PU-01` | Private JKS của release team. |
| `A-ENT-APK` | Direct APK signing key, fingerprint `FP-EA-01` | JKS riêng cho enterprise/MDM APK. |
| `IOS-DIST` | Apple distribution identity, fingerprint `FP-ID-01` | Có certificate và private key exportable theo policy giả định. |
| `IOS-CER` | Chỉ certificate công khai cho `IOS-DIST` | Không chứa private key. |
| `IOS-PROFILE` | Provisioning profile theo kênh thử nghiệm giả định | Phải kiểm validity/capabilities và certificate link. |
| `ASC-CI` | App Store Connect API credential private `.p8` | Cho automation, **không** ký IPA. |
| `APNS-SERVER` | APNs authentication key private `.p8` | Chỉ cấp quyền gửi push. |
| `CI-SIGN-STORE` | Vault giữ ciphertext JKS/`.p12` và metadata | Recovery secrets ở escrow riêng. |
| `R-101` | Biên bản của account A | Dữ liệu synthetic. |
| `D-17` | Nháp offline của A, revision 5 | Phải còn sau update in-place. |
| `OP-17` | Outbox PENDING của A | Chưa server ACK trong mỗi ca độc lập. |

**Quy tắc:** Fingerprints `FP-...` là **nhãn nhận dạng minh họa, không phải SHA-256 thật**; ngoài đời phải đối chiếu full verified fingerprints. Dữ liệu ngày giờ dùng **UTC**, không phải giờ địa phương. Mỗi phần A–L **độc lập**, trừ dòng thời gian bên trong một phần. Không cộng dồn các lần đổi khóa, cấp profile, số nháp hay kết quả update giữa các phần. Không thao tác trên tài khoản/khóa production thật.

### 17.2. Phần A — Phân loại năm loại “khóa ký”

Trên bàn làm việc có:

~~~text
1. A-PLAY-APP public fingerprint FP-PA-01.
2. A-PLAY-UP encrypted release-upload.jks.
3. A-ENT-APK encrypted enterprise-release.jks.
4. IOS-CER file (.cer) and IOS-PROFILE (.mobileprovision).
5. ASC-CI private auth key (.p8).
~~~

Hãy xác định cái nào trực tiếp là **private signing key mà team có thể dùng ký artifact**, cái nào là **public certificate**, cái nào do provider giữ, cái nào chỉ xác thực automation. Nếu chỉ có (4), team có tự khôi phục private iOS signing identity không? Nêu vì sao.

### 17.3. Phần B — Restore JKS hay tạo signer mới?

Hai test độc lập, cùng alias `release`:

~~~text
B1: encrypted backup restored, full certificate fingerprint FP-EA-01.
B2: operator generates a new key pair using alias "release",
    full certificate fingerprint FP-EA-02.
Expected installed MDM APK signer: FP-EA-01.
~~~

Hãy phân loại ca nào là **restore đúng key**, ca nào là **rotation/signature mismatch**, và với B2 có được phát update trực tiếp cho tất cả thiết bị không. Cần kiểm OS/API/lineage, không dựa alias.

### 17.4. Phần C — Play upload key reset

Scenario giả riêng:

~~~text
Before: Play upload cert FP-PU-01, Play app signer FP-PA-01.
Lost: private upload JKS unavailable, no evidence of compromise.
Authorized Play upload reset is approved.
After: new upload cert FP-PU-02 registered, app signer FP-PA-01.
~~~

Hãy mô tả CI secret cần đổi, loại fingerprint nào phải kiểm ở uploaded artifact và Play-delivered APK, và vì sao user đang cài từ Play **không tự bị buộc uninstall** chỉ vì reset upload key.

### 17.5. Phần D — Direct APK signer bị mất

Scenario D độc lập:

~~~text
Installed enterprise APK E0 signed with FP-EA-01.
Private A-ENT-APK key lost; no tested backup.
New signer FP-EA-02 can be generated.
Device pool includes OS versions with unknown support for lineage.
Users retain local D-17 and OP-17, not yet synced.
~~~

Hãy quyết định có thể claim `UPDATE_SUPPORTED` không, những điều cần xác minh trước (platform rotation rules, OS cohorts, MDM distribution), và data recovery plan nếu buộc reinstall. Vì sao Play upload reset không giải quyết ca này?

### 17.6. Phần E — iOS .cer, .p12, profile

Ba tình huống **độc lập**:

- E1: Mac cũ hỏng; chỉ giữ `IOS-CER` public certificate và profile.
- E2: Có `.p12` đúng private identity `IOS-DIST`, certificate hợp lệ, nhưng provisioning profile cho kênh thử nghiệm đã hết hạn.
- E3: App dùng Apple-managed signing không xuất private key; admin cũ rời nhóm, account recovery roles còn.

Hãy nêu khả năng phục hồi, bước cần làm tiếp và evidence tối thiểu để đánh dấu restore PASS; không áp một câu “import .p12” cho E3.

### 17.7. Phần F — Lộ sai loại secret

Ba scenario độc lập:

~~~text
F1: ASC-CI private .p8 leaked in CI log.
F2: APNS-SERVER private .p8 leaked in backend logs.
F3: A-PLAY-UP private JKS leaked in public Git history.
~~~

Hãy chọn loại credential cần rotate/revoke, blast radius cần audit và tác động tới **binary signing identity**. Nêu tại sao “xóa commit chứa key” không đủ nếu material đã bị sao chép.

### 17.8. Phần G — HSM key không thể xuất

Một release signer mới `HSM-SIGN-01` được tạo bên trong provider ở chế độ non-exportable, có public fingerprint `FP-HSM-01`. Một người đề xuất “xuất `.p12` để dự phòng rồi upload vào cloud của nhóm”. Hãy đánh giá đề xuất, mô tả **provider-supported recovery**, IAM/dual-approval/audit và bài thử ký với cùng key reference. Nếu provider mất key vĩnh viễn, có thể tự bảo đảm cùng fingerprint chỉ bằng cách tạo key mới không?

### 17.9. Phần H — Tính Recovery Time Objective thực tế

Một ca **độc lập** có timeline giả rõ ràng:

~~~text
09:00 UTC: approved incident declared; release signing unavailable.
09:25 UTC: dual approval completed.
10:05 UTC: restored key access.
10:25 UTC: harmless test artifact successfully signed and verified.
10:45 UTC: permitted candidate uploaded to store.
11:35 UTC: store processing/acceptance confirmed.
12:10 UTC: test device update and D-17 persistence verified.
Internal signing capability RTO gate: <= 90 minutes.
End-to-end distribution-readiness RTO gate: <= 180 minutes.
~~~

Tính số phút từ incident đến **ký/verify được**, từ incident đến **store acceptance**, và đến **update+data validation**. Hai gate nào PASS/FAIL? Tại sao không dùng thời điểm “đã decrypt file” thay cho “đã ký/verify”?

### 17.10. Phần I — RPO của cấu hình khôi phục

Một bài toán **độc lập** khác:

~~~text
08:00 UTC: encrypted backup of current signing identity and config.
10:00 UTC: legitimate profile/capability configuration changes.
11:00 UTC: Mac/CI configuration lost.
Private signing key itself has NOT changed since 08:00.
Recovery target: restore same private key and reconstruct latest config.
~~~

Tính độ lệch config `11:00 - 08:00`, xác định signing key có stale không, và nêu evidence cần để tái tạo profile/capabilities lúc 10:00. Không đồng nhất “backup cũ ba giờ” với “key pair khác” khi key chưa rotate.

### 17.11. Phần J — Ranh giới CI và quyền ký

Scenario:

~~~text
Untrusted fork PR can modify Gradle scripts.
Current CI job injects release JKS and key password before build.
The same job can upload artifacts to an unreviewed destination.
~~~

Hãy vẽ lại pipeline theo build untrusted/no secret và protected release job with approval; chứng minh signer identity, digest, artifact provenance và secrets cleanup. Nêu cách ngăn key lộ qua artifact/log, và tại sao “secret mask enabled” không phải bảo vệ duy nhất.

### 17.12. Phần K — Test đường update với khóa mới

Cho bốn thiết bị/nhóm giả, **mỗi hàng độc lập**:

| Cohort | A0 đã cài | Kênh | Candidate | Kết luận ban đầu |
| --- | --- | --- | --- | --- |
| K1 | Play-signed `FP-PA-01` | Play | Play A1 sau upload reset, app signer `FP-PA-01` | Chưa chạy. |
| K2 | Enterprise `FP-EA-01` | MDM, Android OS đời cũ | APK mới `FP-EA-02`, lineage chưa xác minh | Chưa chạy. |
| K3 | Enterprise `FP-EA-01` | MDM, Android OS mới hơn | APK mới `FP-EA-02`, lineage tool support chưa test | Chưa chạy. |
| K4 | iOS `IOS-DIST`, Bundle ID giữ nguyên | App Store | IPA archive với renewed certificate hợp lệ | Chưa chạy. |

Hãy ghi mục nào **có cơ sở kỳ vọng tốt hơn** nhưng vẫn cần actual tests, mục nào **không thể kết luận** nếu chưa xác minh lineage, và vì sao K4 cần kiểm entitlements/App Store processing/installed update chứ không chỉ `.p12` import.

### 17.13. Phần L — Biên bản GO/NO-GO

Một dossier mẫu:

~~~text
Release decision: FIELDNOTES-SIGN-REHEARSAL
App/platform/channel:
Old/new signing material IDs and full public fingerprints:
Key ownership and exportability:
Backup/recovery method and last restore drill:
Provider approval / reset / upgrade eligibility evidence:
CI protected signer + artifact hashes:
Certificate/profile validity and Team/Bundle/Package identifiers:
Existing app update cohorts, offline D-17/OP-17:
Integration fingerprints / entitlements / API roles:
SIG01-SIG64 PASS/FAIL/NOT RUN/N/A:
Open P0 blockers:
Decision: GO / LIMITED GO / NO-GO
Incident owner, RTO/RPO, release rollback/forward-fix plan:
~~~

Nếu ký thành công nhưng không biết update từ một bản APK tự ký cũ trên OS đời cũ có hoạt động không, ghi **NOT RUN/rủi ro cụ thể**, không biến diễn tập thành production-ready release.

## 18. Đáp án tự đối chiếu bài thực hành A–L

### 18.1. Đáp án A — Vai trò asset

`A-PLAY-APP` là **Google-managed app signing key**; trong fixture, nhóm chỉ có public fingerprint `FP-PA-01`, không có private bytes. `A-PLAY-UP` và `A-ENT-APK` là những JKS có thể chứa private keys mà team có thể phục hồi/sử dụng khi có quyền và mật khẩu hợp lệ; **vai trò của chúng khác nhau**. `IOS-CER` là certificate công khai và `IOS-PROFILE` là profile, **không** cung cấp private iOS signing key. `ASC-CI` `.p8` là API authentication, không phải IPA signing identity. Chỉ có file (4) **không đủ** để ký bằng private identity cũ.

### 18.2. Đáp án B — So fingerprint, không so alias

- **B1:** `FP-EA-01` đúng trusted fingerprint đã kiểm chứng ⇒ có cơ sở kết luận khôi phục **cùng signing identity**. Vẫn phải test sign/verify artifact và quyền signer.
- **B2:** Cùng alias nhưng `FP-EA-02` ⇒ **key pair mới**, không phải restore. Không có bằng chứng update in place trên MDM APK E0 `FP-EA-01`. Cần xác minh signing scheme/lineage/OS versions và test device; có thể cần migration/managed reinstall nếu không tương thích.

### 18.3. Đáp án C — Upload reset không đổi Play app signer

Đăng ký `FP-PU-02` qua authorized upload-key reset, thay private upload JKS và secret-manager reference của CI, verify **uploaded artifact fingerprint `FP-PU-02`**, rồi verify **Play-delivered APK signing identity `FP-PA-01`** theo fixture. Bản cài Play dùng app signer không đổi, vì thế không tự gây khác certificate identity chỉ do thay upload key. **Tuy nhiên** vẫn cần kiểm Store acceptance, versionCode và installed update trên device; không tự điền PASS chưa chạy.

### 18.4. Đáp án D — Self-managed signer mất, không claim update

`FP-EA-02` là signer khác `FP-EA-01`; với OS support lineage chưa xác minh, **không được công bố `UPDATE_SUPPORTED`**. Test khả năng rotation/lineage của Android schemes trên từng OS cohort và MDM deployment. Nếu không có trust-preserving update path, phải thiết kế authorized export/sync/recovery của `D-17`/`OP-17` trước khi yêu cầu cài lại. Play upload reset **chỉ** tác động danh tính upload tới Play, không thay signer của enterprise APK.

### 18.5. Đáp án E — Apple recovery

- **E1:** Chỉ `.cer`/profile không có private key ⇒ **không** phục hồi được cùng signing identity; tìm approved escrow/managed signing, hoặc cấp identity mới hợp lệ theo channel nếu đủ điều kiện, kiểm update.
- **E2:** `.p12` đúng key cho phép restore private identity; nhưng profile hết hạn phải được renew/recreate phù hợp certificate/App ID/entitlements. Restore PASS chỉ khi ký/export và test kênh tương ứng đạt.
- **E3:** Managed non-exportable identity ⇒ hồi phục **vai trò/account/provider signing capability**, không yêu cầu xuất `.p12`. Kiểm certificate/public identity, archive/export/provider processing và thiết bị, có owner kế nhiệm.

### 18.6. Đáp án F — Credential nào bị lộ?

- **F1:** Revoke/replace `ASC-CI` API key, xem actions/tokens/roles trong App Store Connect; không tự rotate iOS distribution private key.
- **F2:** Revoke/replace `APNS-SERVER` push auth key theo server/provider policy, audit push traffic; không đổi Bundle ID hay IPA certificate vô cớ.
- **F3:** Xử lý `A-PLAY-UP` như private upload-key compromise, cô lập logs/repos/runners, request Play upload key reset theo quy trình, audit unauthorized uploads. Không tự thay `A-PLAY-APP` nếu không có lý do và provider-specific action.

Xóa commit hiện tại không thu hồi bytes có thể đã bị clone, nằm trong Git history/caches/backups.

### 18.7. Đáp án G — Non-exportable HSM

Đề xuất export `.p12` trái semantics **non-exportable**, không phải phương án backup khả thi. Cần provider-supported key durability/replication, IAM break-glass, dual approval, signing API integration, audit và drill dùng **cùng key reference** để sign/verify. Nếu provider mất key thật và không có recovery, tạo key pair mới sẽ thường tạo public fingerprint **khác**; không thể tự cam kết cùng identity bằng cách chọn cùng key ID/alias.

### 18.8. Đáp án H — RTO theo mốc thực

Từ 09:00 UTC:

| Mốc | Phép tính | Thời lượng |
| --- | --- | --- |
| Ký và verify artifact 10:25 | 1 giờ 25 phút | **85 phút** |
| Store acceptance 11:35 | 2 giờ 35 phút | **155 phút** |
| Update thiết bị + kiểm D-17 lúc 12:10 | 3 giờ 10 phút | **190 phút** |

Internal signing capability gate **85 ≤ 90 phút: PASS**. End-to-end distribution-readiness gate **190 > 180 phút: FAIL (trễ 10 phút)**. Store acceptance đến sau 155 phút chưa đủ để tính end-to-end readiness nếu test update/data chưa hoàn thành. Chỉ giải mã bản backup lúc 10:05 (65 phút) không chứng minh private key usable hoặc signature đúng.

### 18.9. Đáp án I — RPO của config khác key pair

Snapshot cấu hình cũ **3 giờ** tính từ 08:00 tới 11:00. Thay đổi profile/capability lúc 10:00 chưa nằm trong snapshot, nên nếu chỉ restore 08:00 sẽ thiếu **một giờ thay đổi gần nhất** tính tới incident và cần tái tạo từ approved Apple Developer/project/CI audit records. **Private signing key không stale** theo fixture vì key chưa đổi sau 08:00; restore cùng key vẫn phải verify fingerprint và recreate đúng latest profile/entitlements.

### 18.10. Đáp án J — CI phải cô lập untrusted code

Tách:

~~~text
Fork PR -> build/test only in untrusted environment, NO release secrets.
Protected branch + approved release ticket -> pinned build artifact.
Independent approval of artifact digest/signing identity.
Protected signer job -> only time-bound key access/signing permission.
Verify certificate fingerprint and signed artifact hash.
Store upload by separately scoped API credential.
Cleanup decrypted files and temp rights; retain sanitized provenance.
~~~

Secret masking không bảo vệ khỏi build scripts tự upload bytes qua network, filesystem artifacts hoặc process introspection; bảo vệ chính là **không cấp release secret cho untrusted code**.

### 18.11. Đáp án K — Update theo từng cohort

| Cohort | Diễn giải |
| --- | --- |
| K1 | Có cơ sở update continuity vì Play app signer vẫn `FP-PA-01`; vẫn **NOT RUN** tới khi thử Store/device/version/data. |
| K2 | Không đủ bằng chứng; OS cũ có thể không hỗ trợ lineage, candidate signer khác. **NO blanket update claim**. |
| K3 | OS mới hơn *có thể* hỗ trợ scheme/lineage phù hợp, nhưng tool/capability chưa xác minh nên vẫn **NOT RUN**. |
| K4 | Renew certificate trong cùng app record/Team/Bundle ID có cơ sở phát tiếp nếu Apple policy cho phép, nhưng phải thử profile, entitlements, App Store processing, in-place update và `D-17` data. |

Trong cả bốn, **“có cơ sở kỳ vọng” khác “đã đạt PASS”**. Không dùng thử trên một cohort thay cho cohort còn lại.

### 18.12. Đáp án L — Release decision

Mỗi material cần custody/exportability và recovery owner, fingerprints verified, build/CI scopes, provider eligibility, update tests, data preservation và incident plan. **GO** chỉ khi gating cases đạt, không còn P0 data loss/identity mismatch/unauthorized signing, và residual risks được duyệt. **LIMITED GO** chỉ khi phạm vi kênh/OS chưa kiểm được loại khỏi tuyên bố và có mitigation an toàn; **NO-GO** nếu direct-APK user cohort không có verified update path hoặc private key compromise chưa được xử lý. Những case chưa thực hiện là **NOT RUN**, không chép bảng SIG như test result.

### 18.13. Bài học chấm điểm

Một câu trả lời đạt chuẩn phải phân biệt **private bytes vs certificate**, **identity signing vs account permission**, **backup vs restore drill**, **Play upload reset vs app signing upgrade**, **Apple cert renew vs provisioning/Team/Bundle change**, và **khả năng ký thử vs khả năng cập nhật bản cài**. Không cộng tình huống độc lập, không giả một provider policy berlaku cho mọi Android/iOS version, không dùng production secrets trong bài thực hành.

## 19. Checklist nghiệm thu trước khi giao khóa, thay signer hoặc phát hành

### 19.1. Kiểm inventory và ownership

- [ ] Mỗi material có `materialId`, platform, distribution channel, app identifier và purpose chính xác.
- [ ] Public fingerprint/serial/certificate/key ID được xác minh từ nguồn có thẩm quyền; không dựa tên file.
- [ ] Phân biệt private key, certificate, password, provisioning profile, API credential và provider key reference.
- [ ] Có chủ thể sở hữu theo **vai trò/tổ chức**, không phụ thuộc một nhân viên hoặc laptop.
- [ ] Ghi exportability: exportable/private container hay provider/HSM non-exportable.
- [ ] Inventory tách development, staging, production và các kênh Play/MDM/App Store/enterprise.
- [ ] Có người chịu trách nhiệm kiểm hạn chứng chỉ/profile, account roles và recovery status.
- [ ] Không có private bytes, full secret strings hay recovery codes trong inventory.

### 19.2. Kiểm backup của vật liệu exportable

- [ ] Backup ciphertext có integrity, phù hợp encryption policy và được lưu ở approved vault.
- [ ] Password/unwrap credentials không nằm cùng tệp backup hoặc repository.
- [ ] Có dual control và approved break-glass khi mất một custodian.
- [ ] Có bản backup và key access nằm ngoài failure domain của CI machine.
- [ ] Restore drill so **expected public fingerprint**, không chỉ import alias thành công.
- [ ] Sign/verify artifact thử trong môi trường cô lập, đúng signing identity.
- [ ] Tệp giải mã và temporary Keychain/runner access được cleanup/thu hồi sau drill.
- [ ] Recovery test có Actual, date, owner, ticket và evidence đã scrub.
- [ ] Không dùng backup key bị nghi compromise để tiếp tục ký production.
- [ ] Backup/retention policy bao gồm bản cũ sau rotation khi còn hợp lệ về compliance/legacy support.

### 19.3. Kiểm non-exportable HSM/KMS/managed signing

- [ ] Provider xác nhận capability sign/verify, thuật toán và platform signing tooling integration.
- [ ] Có tài liệu provider về key durability, replica/recovery và account lockout.
- [ ] Không giả private key exportable để điền “backup `.p12`”.
- [ ] Có role có thể recovery key reference sau khi principal hiện tại rời tổ chức.
- [ ] IAM giới hạn quyền `Sign`, `Create`, `Delete`, `Revoke` theo nhiệm vụ.
- [ ] Có audit mọi signing request, approvals và artifact digest.
- [ ] Có documented limitation nếu provider mất non-exportable key vĩnh viễn.
- [ ] Đã test authorized recovery path với test key/environment hợp lệ, không phá production.
- [ ] Không bật default symmetric-key rotation cho app signing identity nếu chưa thiết kế.

### 19.4. Kiểm Android Google Play

- [ ] App đăng ký Play App Signing hay không đã được xác nhận tại Play Console.
- [ ] Ghi **upload key fingerprint** và **app signing certificate fingerprint** riêng.
- [ ] Bản AAB upload được ký bằng upload key đúng; toolchain/Play chấp nhận.
- [ ] Không nhầm fingerprint của uploaded artifact với Play-delivered APK.
- [ ] Nếu reset upload key: approved provider workflow và CI secret replacement đã xong.
- [ ] Nếu app signing key upgrade: verified eligibility và OS/API cohort behavior; không tự reset JKS.
- [ ] SDK/API fingerprint registrations, signature-dependent integrations đã test.
- [ ] Có Play tester installation/update từ A0→A1, dữ liệu offline được giữ.
- [ ] Có artifact hash, build provenance, Store track/version và release approval.
- [ ] Không gọi upload key reset là Android key-rotation cho mọi kênh.

### 19.5. Kiểm Android APK trực tiếp/MDM

- [ ] Public signer fingerprint của APK đang cài đã được ghi từ **actual artifact**.
- [ ] Private signing key hiện tại khôi phục được hoặc có approved compatible transition.
- [ ] Nếu key mới, platform signature lineage/scheme/OS support matrix được kiểm.
- [ ] Một OS API mới PASS không thay thế old-OS test.
- [ ] MDM/store distribution path thử update in-place, không chỉ install fresh.
- [ ] `applicationId`/package name và `versionCode` đúng expected values.
- [ ] Draft/revision/outbox/credentials được giữ đúng theo authorized update path.
- [ ] Nếu in-place update không thể, có data export/restore và user communication policy.
- [ ] Không khuyên uninstall app có nháp quan trọng khi chưa có backup.

### 19.6. Kiểm Apple Developer và iOS

- [ ] Bundle ID, App ID, Team ID, certificate identity và entitlement policy ghi đúng.
- [ ] `.cer` không bị đánh dấu là private-key backup; `.p12` được bảo vệ nếu exportable.
- [ ] Xcode automatic/managed signing recovery được mô tả thực tế nếu dùng.
- [ ] Certificate expiration, provisioning profile expiration và device/channel applicability được tách.
- [ ] Renew/reissue không âm thầm đổi Bundle ID hay Team ID.
- [ ] App Groups/Keychain groups/Associated Domains/Push entitlements được kiểm sau đổi profile.
- [ ] TestFlight/App Store/ad hoc/enterprise phân loại riêng, đúng export and testing lane.
- [ ] Có actual device archive/export/install/update tests trong kênh dự kiến.
- [ ] Không suy mọi App Store app đã cài sẽ dừng vì cert developer hết hạn.
- [ ] Account role/break-glass và provisioning regeneration path đã diễn tập.

### 19.7. Kiểm API credentials khác signing key

- [ ] App Store Connect private `.p8` chỉ phục vụ API/auth được cấp quyền.
- [ ] APNs server auth key/certificate thuộc push infrastructure, không đóng gói vào IPA.
- [ ] Google Play Developer API service credential chỉ có scopes cần thiết.
- [ ] Không có admin/owner credentials nhúng trong mobile binary.
- [ ] Mỗi credential có rotation/revoke/access log và recovery owner riêng.
- [ ] Khi lộ một credential, blast radius không bị tự phóng đại hoặc đánh giá thiếu.
- [ ] Quyền user offboarding và MFA recovery được xem là control riêng.

### 19.8. Kiểm CI/CD và supply-chain

- [ ] Không có release secrets trong fork PR/unreviewed branch jobs.
- [ ] Protected environment có release approval, verified commit và artifact digest.
- [ ] Runner/provider access là time-bound, giới hạn theo job/repo/channel.
- [ ] Keystore/p12/p8 không được bake vào images hoặc phát cùng artifacts.
- [ ] Secret masking không phải kiểm soát duy nhất; không có arbitrary network egress của untrusted code.
- [ ] Missing release secret khiến signing job fail closed, không fallback debug/new key.
- [ ] Signer public identity/provenance được verify trước upload và sau Store processing.
- [ ] API upload credential tách quyền ký local; publisher tách quyền Store admin.
- [ ] Logging/network traces không chứa private key, passphrase hoặc bearer token.
- [ ] Đã review toolchain/package dependencies và build reproducibility theo khả năng.

### 19.9. Kiểm rollback, dữ liệu người dùng và rủi ro vận hành

- [ ] Đã thử **old installed app → new candidate** trên OS/device/channel cohort được công bố.
- [ ] Đã đánh giá khả năng rollback; nếu không supported, có forward-fix plan.
- [ ] RTO ký nội bộ, RTO distribution readiness và provider/store delay được tách.
- [ ] Có RPO/recovery config target và lưu metadata thay đổi gần nhất.
- [ ] Không phá dữ liệu offline khi kiểm certificate/installer failure.
- [ ] Kênh support biết rõ thao tác nào có thể buộc re-provision/reinstall và điều kiện consent.
- [ ] Staged rollout/halt không bị nhầm với thu hồi các bản đã cài.
- [ ] Có artifact/signature/Store error monitoring theo platform/cohort.
- [ ] Key compromised/custodian lost là incident có ownership và escalation path.

### 19.10. Kiểm trạng thái test và release gate

- [ ] SIG01–SIG64 đều có Actual/Expected và status hợp lệ; test chưa chạy = `NOT RUN`.
- [ ] Restore drill hiện tại có evidence **ký/verify artifact**, không chỉ file-readable.
- [ ] Provider eligibility/Store acceptance được xác nhận, không dựa suy đoán bản cũ.
- [ ] Không còn open P0 update-incompatibility trên supported installed base.
- [ ] Không còn private signing key exposed/uncontained theo security review.
- [ ] Không có gaps về account authorization, API fingerprint/entitlement hoặc offline data migration.
- [ ] Đã chọn `GO`, `LIMITED GO` hoặc `NO-GO` có lý do, người duyệt và phạm vi.
- [ ] Quyền old material đã được thu hồi/retire **khi an toàn**, không tự xóa trước khi xét dependency.
- [ ] Runbook và inventory updated, lần rehearsal tiếp theo có owner.

### 19.11. Mười hai câu hỏi trước khi ký bản cuối

1. Ai quản lý **private key**, ai chỉ quản lý certificate và ai có quyền **upload**?
2. Bản phát cho user được ký bằng key nào: Play-managed, self-managed, Apple/store channel?
3. Bản backup là private material thật hay chỉ certificate/profile?
4. Nếu key non-exportable, có phương án recovery nào **provider thực sự hỗ trợ**?
5. Đã thử restore trong môi trường cách ly và ký/verify artifact chưa?
6. Key mất hay bị lộ? Cách xử lý nào là containment, không chỉ recovery?
7. Việc thay key có làm fingerprint của APK/install identity đổi không?
8. OS/API cũ còn hỗ trợ rotation/lineage hay cần migration path?
9. iOS Team/Bundle ID, provisioning và entitlements còn đúng sau renew không?
10. Production signing secrets có được cách ly khỏi untrusted PR và logs không?
11. Đã thử update in place mà không mất nháp/outbox và API integrations chưa?
12. Nếu rollout lỗi, team có phương án **ngăn mở rộng và hỗ trợ bản đã cài** hay không?

Một checklist được tick không thay thế test thực tế; bản ghi cuối vẫn cần **người thực hiện, thời điểm, signer fingerprint và bằng chứng**.

## 20. Tài liệu chính thức, nhầm lẫn phổ biến và kết luận

### 20.1. Android: ký, kiểm chữ ký, Play App Signing

- [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing): signing configs, APK/AAB, upload keys, app signing và các khái niệm kênh phát hành.
- [Android Developers — apksigner](https://developer.android.com/tools/apksigner): công cụ ký/verify APK, signature schemes và các tùy chọn xác minh.
- [Google Play Console Help — Use Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756): enrollment, upload key và app signing key management; kiểm workflow hiện hành tại tài khoản.
- [Android Developers — App Bundles](https://developer.android.com/guide/app-bundle): AAB, split APKs và cơ chế phân phối Play.
- [Android Developers — Android releases](https://developer.android.com/about/versions): tra cứu behavior/support API theo từng bản OS.
- [Android Developers — Release your app](https://developer.android.com/studio/publish): preparation, signing, testing và distribution.

Đối với **upload key reset**, **app signing key upgrade** và **APK signing certificate lineage**: đối chiếu tài liệu chính thức **đúng cấu hình app, signing scheme, API-level và trạng thái Play Console tại thời điểm triển khai**. Bài này không khẳng định mọi ứng dụng đều đủ điều kiện upgrade, không đưa ngày/target mới nhất chưa được xác minh.

### 20.2. Apple: certificates, provisioning và phân phối

- [Apple Developer — Certificates overview](https://developer.apple.com/help/account/certificates/): certificates, certificate requests và quản lý danh tính ký.
- [Apple Developer — Provisioning profiles](https://developer.apple.com/help/account/provisioning-profiles/): app IDs, profiles, devices và entitlements theo channel.
- [Apple Developer — Code signing](https://developer.apple.com/support/code-signing/): hướng dẫn và khái niệm về signing với Apple platforms.
- [Apple Developer — Xcode documentation](https://developer.apple.com/documentation/xcode): signing, archiving, export và TestFlight/App Store workflows.
- [Apple Developer — App Store Connect](https://developer.apple.com/help/app-store-connect/): users/roles, API automation, app records và processing.
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/): testing distribution và lifecycle của test builds.
- [Apple Developer — User Notifications](https://developer.apple.com/documentation/usernotifications): ứng dụng nhận push, khác với APNs server credential management.
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services): lưu credential phía thiết bị, **không** thay code-signing key escrow.

Apple Developer program rules, Team roles, certificates/profile limits, automatic signing và TestFlight processing có thể thay. Kiểm Apple account/kênh cụ thể thay vì coi tất cả `.p12`/`.mobileprovision` như nhau.

### 20.3. Bảo mật khóa và supply chain

- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): khung tham chiếu vòng đời cryptographic keys, bảo vệ, lưu trữ và quản trị.
- [NIST SP 800-57 Part 2](https://csrc.nist.gov/publications/detail/sp/800-57-part-2/rev-1/final): tổ chức và chính sách quản lý khóa.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): provenance và mức bảo vệ chuỗi cung ứng build.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security requirements.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): testing guidance cho mobile artifacts, tampering, platform storage và network.

Đây là nguồn để **tra cứu và đối chiếu** khi triển khai; không có tra cứu web/live policy hoặc thao tác signing thực tế trong bước viết. Khi yêu cầu compliance cụ thể, tổ chức phải dùng phiên bản policy/standard có hiệu lực và nhờ owner xác nhận, không coi các ví dụ là chứng nhận đạt chuẩn.

### 20.4. Bảng tóm tắt lựa chọn khôi phục

| Tôi mất... | Tôi còn... | Việc phù hợp để đánh giá |
| --- | --- | --- |
| Private Play upload key | Play App Signing active, account quyền hợp lệ | Upload key reset workflow; app signer thường riêng. |
| Private self-managed APK key | Backup đúng key, password/authority | Restore same fingerprint; sign/verify và test in-place update. |
| Private self-managed APK key | Chỉ cert public, không key backup | Rotation/lineage eligibility, MDM/data migration, có thể BLOCKER. |
| Private Apple distribution identity | `.p12` đúng key và profile hoặc khả năng regenerate | Restore vào approved Mac, kiểm identity/Team/profile/export/update. |
| Private Apple distribution identity | Chỉ `.cer`, managed signing không áp dụng | Không khôi phục same key bằng public cert; cần cấp identity mới hợp lệ. |
| Apple managed signing account access | Provider vẫn giữ signing identity | Account/role recovery, ký/verify qua provider. |
| HSM/KMS signing key access | Provider key còn nhưng IAM mất | Restore authorized role/reference, audit; không sinh signer mới. |
| HSM/KMS non-exportable key vĩnh viễn | Không có provider recovery | Key-transition/installed-base risk assessment, không hứa same public key. |
| App Store Connect API key | Signing identity iOS vẫn còn | Reissue API credential theo role, tách khỏi code signing. |
| APNs push auth key | IPA signing vẫn bình thường | Rotate server push credential và test delivery. |

### 20.5. 14 khẳng định dễ sai

~~~text
"A .cer file is a private signing key backup."                 -> FALSE
"Same JKS alias means same signing identity."                 -> FALSE
"Changing JKS password rotates app signing key."             -> FALSE
"Google Play upload key is the cert on every device APK."    -> FALSE
"Lost Play upload key always means losing all users."        -> FALSE
"Any self-managed Android APK can change signer freely."     -> FALSE
"A successful APK signature check proves in-place update."   -> FALSE
"Every HSM key can be exported into .p12 for backup."        -> FALSE
"KMS symmetric key auto-rotation rotates app signing safely."-> FALSE
"Apple .mobileprovision contains the missing private key."   -> FALSE
"Every expired Apple developer cert stops all App Store apps."-> FALSE
"App Store Connect .p8 signs the application IPA."           -> FALSE
"Deleting a secret from Git HEAD revokes leaked private key."-> FALSE
"An approved CI signing job guarantees source is trustworthy."-> FALSE
~~~

Mỗi khẳng định sai do **đánh đồng vật liệu, quyền, provider responsibility hoặc bằng chứng**. Trên một cấu hình cụ thể, một số thao tác có thể thực hiện được theo chính sách nền tảng; luôn xác minh điều kiện thay vì nói “luôn luôn” hoặc “không bao giờ” không có căn cứ.

### 20.6. Cây quyết định khi được yêu cầu “xoay khóa release”

~~~text
Which app/channel/material is affected?
  |
  +-- Google Play upload identity?
  |      -> Restore approved JKS or request upload-key reset.
  |      -> Do not assume Play app signing cert changes.
  |
  +-- Google-managed Play app signing identity?
  |      -> Verify Play key upgrade eligibility, OS cohorts, integrations.
  |
  +-- Self-managed Android APK signing identity?
  |      -> Can we restore SAME key?
  |           YES -> restore, fingerprint verify, in-place update test.
  |           NO  -> investigate platform lineage/OS support and data migration.
  |
  +-- Apple Distribution / Development private identity?
  |      -> Exportable .p12 escrow or provider-managed signing recovery?
  |      -> Check certificate, profile, Team/Bundle, entitlements, channel.
  |
  +-- App Store Connect API / APNs key?
  |      -> Credential-specific revoke/rotation and service tests.
  |
  +-- Non-exportable HSM/KMS key?
         -> Provider-supported recovery/key reference + signing integration.
         -> Do not fabricate an exportable backup or same-key replacement.

For every branch:
  record approval + expected public identity
  -> isolate restore or rotation
  -> sign and verify
  -> test store acceptance and installed update where applicable
  -> protect user data, revoke temporary access, record evidence
~~~

### 20.7. Tóm tắt theo trách nhiệm

**Release engineering** duy trì build configuration, artifact provenance và test update. **Security/key custodians** quản lý private-key confidentiality, encryption/escrow, IAM, dual control, incident và restore drill. **Store account administrators** duy trì quyền Play Console/Apple Developer và xác minh reset/upgrade/renew workflows hiện hành. **QA/product/support** xác nhận installed-base continuity, dữ liệu offline và communication khi không thể cập nhật. Những vai trò có thể do ít người đảm trách trong nhóm nhỏ, nhưng các **quyền và phê duyệt** vẫn phải nhìn thấy, không mất cùng một laptop.

### 20.8. Kết luận

**Sao lưu, khôi phục và xoay vòng vật liệu ký theo khả năng nền tảng** không phải là bài toán chép một file `.jks` hay `.p12` ra ổ khác. Trước tiên cần phân loại **private key, certificate, password, profile, account/API credential và managed signing reference**. Sau đó xác định **ai đang ký artifact nào**: Android Google Play tách upload key và app signing key, APK tự phân phối phải bảo vệ khả năng cập nhật theo signer/OS, còn Apple có certificates, private identities, provisioning, Team/Bundle IDs và nhiều kênh phân phối với chính sách riêng.

Với khóa **exportable**, backup phải được mã hóa, kiểm soát quyền và **diễn tập restore bằng đúng fingerprint + chữ ký thử**. Với khóa **non-exportable hoặc provider-managed**, kế hoạch khôi phục là durability/service recovery, quyền account và key reference có audit, **không giả có thể xuất private bytes**. Với rotation, phải xác định đó là **password change, certificate renew, upload key reset, signing-key upgrade hay credential revocation**; mỗi thao tác cần test update continuity, integrations và dữ liệu người dùng trên kênh/OS thực. CI/CD phải ngăn untrusted code tiếp cận release secrets, xác minh artifact/provenance và có đường response khi người giữ khóa hoặc provider gặp sự cố.

Ma trận **SIG01–SIG64**, bài thực hành FieldNotes A–L và checklists/runbooks cho thấy thành công không được đo bằng “file đã copy” hoặc “lệnh ký không báo lỗi”, mà bằng **khả năng ký được khi được phép, không ký được khi không được phép, artifact được cửa hàng/thiết bị chấp nhận, bản cũ cập nhật an toàn và nháp offline không bị mất**. Khi chưa có Actual trên target channel/OS, ghi **NOT RUN** thay vì khẳng định đã an toàn. Một kế hoạch phát hành đáng tin phải có **custody, recovery, rotation eligibility, evidence và chủ sở hữu chịu trách nhiệm**.
