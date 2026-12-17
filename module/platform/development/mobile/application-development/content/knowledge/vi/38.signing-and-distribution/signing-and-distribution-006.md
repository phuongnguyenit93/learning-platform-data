# Thiết lập phân quyền người quản lý signing và người phát hành

Khi một ứng dụng Android/iOS đã qua kiểm thử, vẫn còn hai câu hỏi khác nhau: **ai được phép tạo hoặc sử dụng chữ ký để xác nhận danh tính bản build**, và **ai được phép quyết định đưa bản build đó tới nhóm thử nghiệm hay người dùng thật**? Nếu một người hoặc một CI token có thể vừa sửa mã, lấy khóa ký, thay nội dung artifact, tự phê duyệt rồi phát hành trực tiếp, tổ chức đã đặt quá nhiều quyền ở một điểm. Ngược lại, phân quyền quá cứng mà không có quy trình hỗ trợ sẽ khiến đội không thể vá một sự cố khẩn cấp.

Bài học thuộc chương **Ký và phân phối** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng trên Android và iOS, dùng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Chủ đề trực tiếp là **thiết lập quyền của người quản lý signing và người phát hành**, không phải chỉ cách xuất một file APK/IPA. Bài sẽ giải thích tài sản cần bảo vệ, mô hình phân quyền, chính sách phê duyệt, cách thực thi trên các hệ thống Android/iOS và CI/CD, cùng bài tập diễn tập và tiêu chí kiểm chứng.

> **Nguyên tắc trung tâm:** **Người chịu trách nhiệm quản lý khóa ký và người có quyền phê duyệt/phát hành phải có trách nhiệm được xác định riêng; các quyền nhạy cảm được cấp tối thiểu, có điều kiện, ghi nhật ký và có thể thu hồi.** Tùy quy mô tổ chức, một cá nhân có thể tạm giữ nhiều vai trò, nhưng trường hợp ngoại lệ đó phải được kiểm soát — không được lặng lẽ biến thành đường phát hành không qua kiểm duyệt.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **signing key, upload key, distribution certificate, provisioning profile, app store account, API credential và release approval** theo phạm vi quyền.
2. Xây dựng **ma trận vai trò–quyền** cho người quản lý signing, build engineer, QA, release operator, security approver, auditor và tài khoản CI.
3. Hiểu **separation of duties (SoD)**, least privilege, phân quyền theo ứng dụng/môi trường/track/store và yêu cầu người phê duyệt độc lập.
4. Giải thích sự khác nhau giữa **Google Play App Signing** và khóa upload Android; không nhầm quyền build/ký upload artifact với quyền phát hành production.
5. Phân biệt **Apple Developer account/certificates/identifiers/profiles** với **App Store Connect roles**, TestFlight, App Store submission và API keys.
6. Thiết kế CI/CD có **protected environments, approval gates, secrets isolation, provenance, artifact digest và audit** cho Android/iOS.
7. Thiết lập nguyên tắc người dùng thật không truy xuất raw private keys khi có thể dùng KMS/HSM/non-exportable signing service.
8. Tạo quy trình **cấp quyền, sửa quyền, thu hồi, bàn giao, rotation và ứng cứu sự cố** kể cả khi nhân sự nghỉ việc hoặc CI credential bị lộ.
9. Kiểm thử được các trường hợp **người không có quyền cố truy cập signing/publish**, job từ fork PR, thay artifact sau phê duyệt và lệnh release không hợp lệ.
10. Ghi rõ **giới hạn của test**: mock RBAC unit pass không thay thế kiểm cấu hình thật trên store, CI, KMS và thiết bị.

## 2. Tình huống xuyên suốt: ứng dụng “Nhật ký hiện trường”

Giả định một nhóm xây ứng dụng native **Nhật ký hiện trường**, có lưu ảnh và bản nháp ngoại tuyến rồi đồng bộ lên backend. Ứng dụng phát hành qua Google Play và App Store, có hai luồng kiểm thử trước production:

- **Android:** tạo `prodRelease.aab`, đưa lên internal testing, sau đó đánh giá phát hành production qua Google Play.
- **iOS:** tạo `Release.xcarchive`/IPA theo cấu hình được phê duyệt, đưa vào TestFlight, sau đó submit/phát hành trên App Store.

Nhóm muốn xây một quy trình ngăn hai tình huống nguy hiểm: một developer vô tình dùng credential production trong pull request không tin cậy, và một release automation bị chiếm quyền có thể tự đưa binary chưa kiểm tra lên production.

### 2.1. Fixture giả định, không phải dữ liệu doanh nghiệp thật

| Mục | Giá trị dùng trong bài | Ý nghĩa |
|---|---|---|
| Ứng dụng Android | `com.example.fieldjournal` | Application ID ví dụ |
| Ứng dụng iOS | `com.example.fieldjournal.ios` | Bundle ID ví dụ |
| Bản phát hành | `REL-042` | Một release candidate giả định |
| Commit đã review | `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | SHA 40 ký tự *synthetic* |
| Android candidate | `AAB-042`, digest `H-ANDROID-042` | **Nhãn**, chưa phải SHA-256 thật |
| iOS candidate | `IPA-042`, digest `H-IOS-042` | **Nhãn**, chưa phải SHA-256 thật |
| Người quản lý khóa | `SIGN-OWNER` | Vai trò, không phải username cụ thể |
| Người vận hành phát hành | `RELEASE-OP` | Vai trò |
| Người duyệt bảo mật | `SEC-APPROVER` | Vai trò |
| Build automation | `BUILD-BOT` | Service identity có quyền giới hạn |
| Release automation | `PUBLISH-BOT` | Service identity khác |
| Đơn vị kiểm chứng | `AUDITOR` | Chỉ đọc bằng chứng |
| Production distribution | Android Play production; iOS App Store | Cần approval và provider permissions riêng |

Các tên role, artifact ID và digest trên đều **giả định**. Bài không cung cấp bất kỳ private key, service-account JSON, Apple certificate/private key, `.p12`, API token hay tài khoản thực nào.

### 2.2. Sáu nhánh diễn tập độc lập

| Nhánh | Trigger giả định | Rủi ro chính |
|---|---|---|
| **A** | BUILD-BOT trong PR từ fork cố truy cập production signing secret | Rò khóa, sai trust boundary |
| **B** | RELEASE-OP cố tự đổi signing key rồi phát hành | Tích lũy đặc quyền |
| **C** | SIGN-OWNER có khóa nhưng cố publish production không cần duyệt | Phá SoD |
| **D** | PUBLISH-BOT nhận artifact khác digest đã duyệt | Artifact substitution |
| **E** | Nhân viên có quyền phát hành rời đội | Quyền còn sót, token chưa thu hồi |
| **F** | Khóa upload Android hoặc iOS distribution credential nghi bị lộ | Containment và rotation đúng loại |

**Không cộng dồn** sáu nhánh thành một sự cố duy nhất: mỗi nhánh có precondition, actor, expected result và evidence riêng. Những con số thời gian hoặc số lượng tests nếu được đưa ở phần thực hành chỉ là **giả định phục vụ giảng dạy**, không phải số liệu của Play, Apple hay đội phát triển cụ thể.

## 3. Bốn quyết định khác nhau trong chuỗi phân phối

### 3.1. Build, sign, approve và publish

```mermaid
flowchart LR
  S["Reviewed source SHA"] --> B["Build candidate binary"]
  B --> V["Test + verify binary digest"]
  V --> G["Release approval policy"]
  G --> K["Use controlled signing / store upload credential"]
  K --> U["Upload to target track or TestFlight"]
  U --> P["Authorize staged/production distribution"]
  P --> A["Audit release receipt and deployed identity"]
```

Tùy nền tảng, **ký** có thể xảy ra trước khi approval để có binary thử nghiệm, hoặc trong protected release job sau approval. Android Play App Signing còn có bước Google Play ký lại APK phân phối cho thiết bị. Không ép mọi hệ thống vào một thứ tự cơ học; điều phải kiểm là **mỗi bước có danh tính, điều kiện và bằng chứng**, và không có đường không kiểm soát từ untrusted code tới người dùng production.

| Hoạt động | Câu hỏi quyết định | Quyền không nên tự có |
|---|---|---|
| Build | Ai được chạy compiler và nhận debug/test binary? | Không tự có private production signing key |
| Sign/export | Ai được dùng khóa/certificate để tạo distribution artifact? | Không tự được quyết định production rollout |
| Approve | Ai kiểm tra nguồn, test, rủi ro và đúng digest? | Không thể tự thay artifact sau khi duyệt |
| Upload | Ai được đẩy candidate lên store/track? | Không mặc định được publish mọi app/track |
| Release | Ai được chuyển candidate tới người dùng thật? | Không tự đổi signing credentials và IAM |
| Audit | Ai được xem chứng cứ đã xảy ra? | Không có quyền sửa log, ký hoặc phát hành |

### 3.2. Khóa ký là tài sản mật mã; quyền publish là quyền nghiệp vụ

**Signing key** có thể bảo vệ tính toàn vẹn danh tính của package/binary. **Publish permission** có thể quyết định ai nhìn thấy binary qua store và ở mức phân phối nào. Hai quyền này **không thay nhau**:

- Có khóa ký nhưng không có quyền upload/publish: có thể tạo artifact được ký trong phạm vi cho phép nhưng không đưa lên store.
- Có quyền publish nhưng không có khóa ký: có thể thao tác release từ artifact đã được build/ký hợp lệ, nếu workflow/provider cho phép.
- Có cả hai: rủi ro lớn hơn nếu không có approval độc lập và provenance gate.
- Có token của API publishing **không đồng nghĩa** có quyền tạo/đọc private signing key.

Ngoài ra, **người quản lý signing** có thể quản **chính sách cho phép sử dụng khóa** mà không có khả năng export private material; đây thường là mục tiêu tốt hơn so với phát một `.p12`/keystore cho cá nhân.

### 3.3. Mô hình “hai người” và “hai quyền”

Hai người bấm approve trong cùng một hệ thống chưa chắc tạo thành SoD nếu cả hai đều có quyền tự sửa cấu hình gate, cấp quyền cho nhau hoặc thay artifact. Một mô hình vững phải xét:

1. Ai có thể **sửa branch protection và environment rules**?
2. Ai có thể **duyệt chính mình** hoặc mượn danh tính service?
3. Ai có thể **xóa/rewrite logs, thay artifact URL hoặc tag release**?
4. Ai có thể **đổi credential** của bot để vượt gate?
5. Ai có thể **tạo bản update bằng signing key đang được thiết bị tin cậy**?

SoD yêu cầu **không một principal đơn độc** có thể vượt tất cả checkpoints quan trọng trong threat model, trừ emergency flow được phê duyệt, giám sát và hậu kiểm.

## 4. Danh mục tài sản và ranh giới quyền

### 4.1. Inventory cần bảo vệ

| Tài sản | Nơi thường quản lý | Sử dụng/ảnh hưởng | Kiểm soát chính |
|---|---|---|---|
| Android debug key | Môi trường dev/CI test | Debug/test packages | Cách ly production, không dùng làm release identity |
| Android upload private key | CI signing vault/HSM hoặc kho được bảo vệ | Ký artifact đưa vào Play khi dùng Play App Signing | Non-export khi hỗ trợ, scope CI, rotation/reset workflow |
| Google Play app signing private key | Play quản lý khi tham gia Play App Signing | Ký APK được phân phối qua Play | Quy trình store/owner, không giả upload key = app signing key |
| Android signing key tự quản (phân phối ngoài Play) | Kho do tổ chức kiểm soát | Update trust của người dùng theo kênh phát hành | KMS/HSM/escrow/backup rất chặt |
| iOS distribution signing credential | Apple developer/team + key storage | Ký build cho đúng distribution mode | Quyền certificates, quản private key, lifecycle |
| iOS provisioning profile/entitlements | Apple Developer tooling/account | Cho phép app/bundle/capabilities theo policy | Least privilege, đúng team/bundle/expiry |
| App Store Connect publish access | App Store Connect users/API identities | Upload/manage TestFlight/store submissions | App-scoped roles, API key scope và approval gates |
| Google Play Console permissions | Play Console users/API-associated identities | Manage app, testing tracks, production rollout | App/track/action scope theo provider hỗ trợ |
| CI build/signing secrets | Cloud secret manager/CI environment | Truy cập signing service và store API | Không lộ cho fork PR, scoped/short-lived |
| Build outputs + digests | CI artifact storage | Binary sẽ được kiểm thử/phê duyệt | Immutable names, trusted hashes/attestations |
| Release approval record | Workflow/change system | Cho phép production operation | Independent reviewer, audit, non-repudiation |
| Audit trail | CI, cloud IAM, KMS, store | Điều tra ai ký, ai upload, ai phát hành | Read-only auditor, retention, tamper resistance |

Không lưu private keys trong Git, wiki, screenshot, email, chat hay artifact bundle “để team dễ dùng”. Thông tin public như **certificate public metadata/fingerprint** có thể cần lưu để kiểm integrity, nhưng **private key material** phải ở ranh giới bí mật riêng.

### 4.2. Các principal cần phân biệt

Một **principal** là danh tính có thể cấp quyền, ví dụ nhân viên, service account, OIDC workload identity hoặc nhóm. Một người có thể có nhiều principals; điều này có thể tạo **đường vòng** nếu đánh giá SoD chỉ theo tên UI.

```text
Human identity:
  developer@example.invalid
  roles: PR reviewer, temporary release approver?

Automation identities:
  build-bot (compile/test untrusted or trusted source)
  signing-bot (use controlled signing service)
  publish-bot (upload/promote approved artifact)

Admin identities:
  cloud-iam-admin
  play-console-admin
  apple-account-holder / app-store-admin
  ci-environment-admin

Auditor:
  read-only compliance/security evidence access
```

Email và identity trong ví dụ chỉ là giả định; không dùng email làm bằng chứng quyền cuối cùng. Một admin có quyền cấp token publish cho chính mình **về thực chất có quyền publish gián tiếp** dù permission matrix ban đầu không đánh dấu.

### 4.3. Vai trò “Account Holder / Owner” là ngoại lệ đặc quyền

Đa số store/cloud có tài khoản gốc hoặc vai trò quản trị cấp cao có thể thay đổi quyền người khác. Không thể loại bỏ hoàn toàn **quyền quản trị nền tảng** trong mọi tổ chức, nhưng phải áp:

- MFA mạnh, access review, recovery factors được bảo vệ.
- Chỉ định owner và người kế nhiệm, không dùng chung mật khẩu.
- Không dùng account cấp cao cho build hằng ngày.
- Nhật ký admin actions và cảnh báo khi đổi quyền hoặc credentials.
- Quy trình emergency break-glass với hậu kiểm độc lập.
- Giảm số lượng administrators và giới hạn scope nếu provider cho phép.

Một bảng RBAC ghi “RELEASE-OP không được sửa IAM” không đủ nếu tài khoản đó lại là store administrator có thể tự gán quyền mới.

## 5. Thiết kế RBAC và separation of duties

### 5.1. Tập vai trò tối thiểu theo nghiệp vụ

| Vai trò | Mục tiêu chính | Không được mặc định có |
|---|---|---|
| **DEV** | Phát triển, tạo PR, chạy build/test không production | Production signing private key, store production rollout |
| **BUILD-ENGINEER** | Duy trì build scripts, compiler, test matrix | Tự duyệt change của mình và phát hành production |
| **SIGN-OWNER** | Quản lý vòng đời signing key/certificate, KMS policy, kế hoạch rotate | Tự xuất bản mọi release, tự thay audit records |
| **SIGN-BOT** | Dùng quyền ký trong đúng context/protected job | Export raw key, đổi key policy, publish store |
| **RELEASE-OP** | Tạo candidate release, thực hiện thao tác publish đã duyệt | Đọc/rotate private keys, tắt approval gate |
| **PUBLISH-BOT** | Upload/promote artifact approved ở đúng app/track | Mở rộng quyền IAM của mình, đổi approved digest |
| **SEC-APPROVER** | Đánh giá signing/release risk, phê duyệt exception | Tự sửa build output sau khi ký duyệt |
| **QA-APPROVER** | Xác nhận test coverage và release readiness | Production key administration |
| **STORE-ADMIN** | Quản user/role/store account khi cần | Sử dụng account root hằng ngày không ghi audit |
| **AUDITOR** | Đọc evidence/approvals/role history | Ký, upload, thay đổi IAM và log |

**Vai trò là mô hình ứng dụng nội bộ**, không nhất thiết trùng tên vai trò sẵn có trong Google Play Console hoặc App Store Connect. Store có thể cấp quyền rộng hơn mong muốn; lúc đó cần lớp kiểm soát bổ sung ở CI/protected environment và audit để đạt nguyên tắc least privilege.

### 5.2. Ma trận allow/deny theo hành động

Ký hiệu: **A** = cho phép theo policy/điều kiện, **R** = chỉ đọc, **D** = deny, **E** = ngoại lệ tạm qua cơ chế phê duyệt. Ma trận ví dụ:

| Hành động | DEV | SIGN-OWNER | SIGN-BOT | RELEASE-OP | PUBLISH-BOT | SEC-APPROVER | AUDITOR |
|---|---|---|---|---|---|---|---|
| Build/test debug | A | R | D | R | D | R | R |
| Xem public cert fingerprint | R | A | R | R | R | R | R |
| Đọc/export private signing key | D | D* | D | D | D | D | D |
| Thay key policy/rotate | D | A** | D | D | D | E** | R |
| Gọi signing service cho approved job | D | E | A | D | D | D | R |
| Xem approved artifact digest | R | R | R | A | A | R | R |
| Duyệt production release | D | D | D | D | D | A*** | R |
| Upload approved candidate | D | D | D | A | A | D | R |
| Rollout/submit production | D | D | D | A**** | A**** | D | R |
| Sửa CI approval gate | D | D | D | D | D | D | R |
| Đọc audit trail đã scrub | R | R | R | R | R | R | A |

Diễn giải bốn dấu chú thích: *SIGN-OWNER quản **khả năng dùng khóa**, tốt nhất không cần export raw private material; **rotate cần change approval theo criticality; ***security approval có thể đi cùng QA/product approval riêng; ****chỉ được thao tác khi release ticket/digest và environment gate đã được phê duyệt. Quyền sửa approval gate thuộc một nhóm quản trị **tách khỏi** các vai trò hàng ngày trong bảng. Nếu hệ thống ký/Apple certificate thực tế bắt buộc export vào CI, áp kiểm soát nạp/xóa key, hạn tồn tại, quyền runner và audit chặt, **không tuyên bố non-exportable nếu không đúng**.

### 5.3. Phân quyền theo thuộc tính (ABAC) bổ trợ RBAC

RBAC trả lời “vai trò nào”. ABAC thêm **context**:

```text
ALLOW publish IF
  actor.role == RELEASE_OPERATOR
  AND actor.accountActive == true
  AND release.appId == com.example.fieldjournal
  AND release.environment == production
  AND release.digest == approvedDigest
  AND release.testEvidenceStatus == PASS
  AND release.securityApproval.valid == true
  AND release.securityApproval.actorId != release.requesterId
  AND release.approval.notExpired == true
  AND ci.ref == protectedReleaseRef
  AND ci.workloadIdentity == approvedPublisherIdentity
```

Đây là **pseudocode policy**, không phải cú pháp trực tiếp của IAM/Google Play/Apple. Muốn thực thi phải đặt điều kiện tại **enforcement point thật**: CI environment, publish service, protected artifact registry và store/API scopes. Những điều kiện mà Play hoặc Apple không hỗ trợ native (như so SHA-256 với approval ticket) cần được kiểm ở **release controller** trước khi gọi API.

### 5.4. Tách quyền theo app, môi trường và track

Không cấp quyền `all-apps/all-tracks` khi một người chỉ quản một ứng dụng:

| Scope | Ví dụ | Chính sách minh họa |
|---|---|---|
| App | `com.example.fieldjournal` | Publisher app A không tự quản app B |
| Environment | `dev, qa, staging, production` | Production có approval riêng |
| Play track | internal, closed, open, production | Internal testing ít ảnh hưởng hơn production |
| Apple destination | TestFlight internal/external, App Store | TestFlight access không mặc nhiên là App Store release |
| Credential class | test, upload, distribution | Debug secret không mở production |
| Time | just-in-time access 1 giờ | Hết hạn tự động và audit |
| Action | upload, edit metadata, release, manage users | Không trộn upload với IAM admin |

Một số provider gom nhiều hoạt động trong cùng quyền API/role. **Không được hứa rằng per-track/per-action scope luôn cấu hình được**. Nếu native permission quá rộng, tách identity, giới hạn API access tại publisher, dùng protected CI gate và giám sát các thao tác ngoài luồng.

### 5.5. RACI xác định người chịu trách nhiệm

RACI: **R** thực hiện, **A** chịu trách nhiệm cuối, **C** được tham vấn, **I** được thông báo. Mỗi quyết định nên có A rõ ràng.

| Hoạt động | SIGN-OWNER | RELEASE-OP | SEC-APPROVER | QA | STORE-ADMIN | AUDITOR |
|---|---|---|---|---|---|---|
| Xây signing inventory/key lifecycle | A/R | I | C | I | C | I |
| Đề xuất signing policy change | R | C | A | I | C | I |
| Phê duyệt release candidate | I | R | A | C | I | I |
| Kiểm test coverage | I | C | C | A/R | I | I |
| Upload/publish đúng artifact | I | A/R | C | I | C | I |
| Cấp/thu hồi store roles | C | I | C | I | A/R | I |
| Kiểm audit sau release | C | C | A | I | I | R |
| Diễn tập emergency key compromise | R | R | A | C | C | I |

Nếu một startup chỉ có ba người, có thể gộp vai trò về vận hành, nhưng cần **độc lập ở mức quyết định** (ví dụ người yêu cầu không là người phê duyệt cùng bước) và ghi ngoại lệ, ngày hết hạn, lý do. Bảng không biến việc gộp vai trò thành an toàn tự động.

### 5.6. Đường vòng quyền quản trị cần inventory riêng

```mermaid
flowchart TD
  R["RELEASE-OP nominally cannot sign"] --> A{"Can edit CI secrets or environments?"}
  A -->|Yes| X["Potential signing privilege escalation"]
  A -->|No| B{"Can grant own IAM/store roles?"}
  B -->|Yes| Y["Potential publication privilege escalation"]
  B -->|No| C{"Can replace approved artifact pointer?"}
  C -->|Yes| Z["Artifact substitution risk"]
  C -->|No| D["Controls separated at known boundaries"]
```

Một matrix giấy chỉ có giá trị sau khi kiểm **effective permissions**, nested teams/groups, service account impersonation, inherited cloud roles, CI admin, store admins và quyền thay đổi secret references. Luôn xem cả **khả năng cấp quyền cho chính mình**, không chỉ quyền thao tác hiện tại.

## 6. Google Play: phân biệt quản lý khóa và phát hành Android

### 6.1. Play App Signing thay đổi nơi giữ khóa

Trong mô hình **Google Play App Signing**, thông thường nhà phát triển **ký Android App Bundle bằng upload key** để tải lên Play; Google Play dùng **app signing key** do Play quản lý để ký các APK phát tới thiết bị. Hai danh tính:

```text
Trusted build / protected release job
  -> produce AAB
  -> sign upload using controlled UPLOAD PRIVATE KEY
  -> upload via Play Console / authorized publishing API
  -> Play validates/accepts artifact and processes release
  -> Play delivers device APKs signed by APP SIGNING KEY
```

Không suy rằng người biết **upload key** có thể xuất **app signing private key** của Google, hoặc một người có key mà thiếu Play permissions sẽ publish được. Cũng không suy rằng chỉ có upload key là an toàn: nếu kẻ xấu có upload key **và** quyền Play release, có thể đưa bản build trái phép vào đường phân phối theo điều kiện provider cho phép.

### 6.2. Bảng trách nhiệm Android

| Hạng mục | SIGN-OWNER | RELEASE-OP | STORE-ADMIN | CI bot |
|---|---|---|---|---|
| Chọn app signing architecture và recovery | A/R | C | C | I |
| Bảo vệ upload key trong vault | A/R | D | I | SIGN-BOT dùng theo policy |
| Yêu cầu reset upload key khi hợp lệ | R, phối hợp owner | I | C/A tùy store account | D |
| Tạo `prodRelease.aab` từ approved source | C | C | I | BUILD-BOT |
| Xác minh signature/cert metadata, digest | A về policy | R về release | I | CI verifier |
| Upload candidate lên testing track | D | A/R | Admin theo policy | PUBLISH-BOT scope hẹp |
| Chuyển production rollout | D | A/R sau duyệt | Admin dự phòng | PUBLISH-BOT theo gate |
| Quản Play Console users/permissions | C | D | A/R | D |
| Đọc release history | R | R | R | R qua scoped API |

Đây là **phân chia nhiệm vụ mong muốn**, không phải mô tả mặc định quyền mà giao diện Play tự áp. Trong cấu hình thật, cần đối chiếu quyền chi tiết đang được provider hỗ trợ ở thời điểm cấp quyền.

### 6.3. Quyền Play Console và API access

Các quyền cần xem xét riêng:

- Quyền **view app/report** và lịch sử release.
- Quyền quản **testing tracks**, tester groups, rollout.
- Quyền **create/edit/release production versions** và app-specific updates.
- Quyền chỉnh **store listing, data safety, pricing/policy** nếu có.
- Quyền quản **users, linked service accounts và API access**.
- Quyền tạo thay đổi nhạy cảm khác, ví dụ thêm app hoặc thay app settings.

Khi CI dùng API publishing, cần quản **hai lớp** nếu cấu trúc provider yêu cầu: danh tính cloud/service account cùng **quyền được cấp trong Play Console** cho app. Cấp IAM cloud rộng không tự động tương đương mọi quyền trong Play và ngược lại. Kiểm **effective API permissions** bằng kết quả thao tác có thẩm quyền trên tài khoản kiểm thử, không suy từ role name.

### 6.4. Internal testing khác production

```text
BUILD-BOT:
  compile tested revision
SIGN-BOT:
  use upload key only under protected signing step
PUBLISH-BOT (internal):
  upload approved internal candidate
QA/SEC-APPROVER:
  review quality/security + exact artifact digest
PUBLISH-BOT (production):
  promote approved version to production track
RELEASE-OP:
  monitor rollout/crashes and hold/stop by policy
```

Một track internal vẫn cần quyền bảo mật nếu có thể truy cập dữ liệu staging hoặc chứa build debug nhạy cảm. Nhưng production có **blast radius lớn hơn**, nên bổ sung độc lập approval và giới hạn scope. Nếu cùng service account có cả internal lẫn production permissions, dùng protected environment hoặc publish proxy để release không thể thực hiện từ PR job.

### 6.5. Quản upload key và phương án khôi phục

Upload key có thể cần đổi/reset khi bị lộ hoặc mất theo **quy trình hiện hành của Google Play**. Không tự tạo keystore mới rồi giả Play tự chấp nhận certificate mới. Quy trình có thể cần:

1. Chứng minh app identity và người yêu cầu có thẩm quyền.
2. Ghi incident/change ticket, phạm vi app/key fingerprint.
3. Ngắt CI access đến upload key bị nghi lộ.
4. Yêu cầu reset/đăng ký upload certificate mới theo thủ tục Play hiện hành.
5. Cập nhật signing vault/CI dưới approval, kiểm không lộ key mới.
6. Thực hiện một upload thử theo track được phép, xác minh store receipt.
7. Giám sát suspicious uploads và audit roles.

**Không nhầm upload-key reset với app-signing-key upgrade**; cả hai là quy trình khác nhau, tác động tương thích thiết bị/OS và chính sách store không giống nhau. Nếu ứng dụng phát hành ngoài Play bằng chính khóa tự quản, việc key compromise có rủi ro update trust riêng và có thể không có cơ chế recovery tương đương.

### 6.6. Kiểm chữ ký và fingerprint nhưng không lộ bí mật

Lệnh mẫu đọc metadata từ một APK trong môi trường QA:

```bash
# Android SDK build-tools; illustrative, not executed.
apksigner verify --verbose --print-certs app-prod-release.apk
```

Lệnh kiểm APK và certificate metadata; **không** mở/đọc private signing key. Đối với AAB, cơ chế ký và verification khác, nên dùng tool phù hợp với bundle/package type; không áp `apksigner verify` lên một AAB rồi coi kết quả đáng tin. Kiểm fingerprint với expected certificate identity từ trusted release record và artifact hash.

### 6.7. Đừng gắn signing secret vào Gradle source

Một ví dụ **không nên làm**:

```kotlin
// Anti-pattern: do not write private credentials in build scripts.
signingConfigs {
    create("release") {
        storePassword = "HARDCODED_REAL_PASSWORD" // NOT ALLOWED
        keyPassword = "HARDCODED_REAL_PASSWORD"   // NOT ALLOWED
    }
}
```

Trong production, secret chỉ được cấp tới protected release/signing execution qua vault/CI secret manager, với quyền và thời gian dùng tối thiểu; **không ghi secret values vào Gradle logs, artifact manifests, command line có thể hiện trong process list hoặc test reports**. Cần kiểm log masking vì tool đôi khi in cấu hình/exception. Việc đưa biến môi trường vào Gradle **chưa đủ an toàn** nếu untrusted PR code vẫn đọc được môi trường ấy.

## 7. Apple: chứng chỉ ký, provisioning và quyền phân phối iOS

### 7.1. Phân biệt hai không gian quản trị

Trong hệ sinh thái Apple, cần tách:

1. **Apple Developer membership, Certificates, Identifiers & Profiles**: quản lý thành phần phục vụ code signing, app IDs/bundle IDs, capabilities, provisioning và thiết bị test theo loại phân phối.
2. **App Store Connect**: quản lý app records, builds, TestFlight, phiên bản, metadata, submission và phát hành qua store, với user roles/API permissions.

Hai không gian có liên hệ về tài khoản/team và role, nhưng **không có một thao tác “được vào App Store Connect” tự động chứng minh người đó phải được phép export distribution private key**, hoặc ngược lại. Các vai trò như **Account Holder, Admin, App Manager, Developer** và quyền bổ sung có thể bao phủ phạm vi khác nhau tùy loại tài khoản/cấu hình; kiểm **effective permission ở giao diện chính thức tại thời điểm triển khai**. Đừng viết một bảng cứng “App Manager tuyệt đối không thể làm X” mà không kiểm quyền thực được cấp.

### 7.2. Những tài sản iOS cần quản riêng

| Tài sản | Chức năng | Người/nhóm được quản theo policy |
|---|---|---|
| Apple Developer team membership | Danh tính tổ chức và quyền nền tảng | Account Holder và admin được ủy quyền |
| Bundle ID/App ID | Identity và capabilities của ứng dụng | Đội quản provisioning có quyền |
| iOS distribution certificate + private key | Ký code cho phương thức phân phối cụ thể | SIGN-OWNER/signed release CI |
| Provisioning profile | Bind app/team/entitlements/distribution context theo mode | Signing automation có quyền giới hạn |
| Xcode automatic signing | Có thể tạo/cập nhật assets qua credential được cấp | Chỉ trên trusted protected runner theo policy |
| App Store Connect role | Quyền quản lý app/bản phát hành/TestFlight | STORE-ADMIN cấp theo app/scope |
| App Store Connect API key | Danh tính automation gọi API/upload | PUBLISH-BOT, scope riêng và lưu `.p8` an toàn |
| TestFlight group/build access | Đưa build tới tester theo phạm vi | QA/release theo quyền đã định |
| App Store release controls | Submit/release/phased release | RELEASE-OP sau approval |

**App Store Connect API private key** dùng để xác thực API **không phải iOS code-signing private key**. Chúng khác loại, khác vòng đời/rotation và phải nằm ở các stores/permission policies riêng.

### 7.3. Quyền của con người khác quyền automation

Một cấu hình tổ chức mong muốn:

```text
SIGN-OWNER
   - coordinate certificate/profile lifecycle and recovery
   - does not need App Store production publishing

CI SIGNING PRINCIPAL
   - accesses approved signing materials only inside protected job
   - limited to selected team/bundle/distribution intent
   - cannot change App Store Connect app users

RELEASE-OP
   - reviews signed candidate + QA/security approval
   - can upload/manage staged release via authorized identity
   - cannot export signing key or grant itself Admin

STORE-ADMIN / ACCOUNT HOLDER
   - controls team/app permissions and emergency recovery
   - audited, not used for routine publishing
```

Nếu Xcode automatic signing cần quyền rộng hơn so với mong muốn, không cấp quyền đó cho mọi developer rồi tin rằng upload gate đã đủ. Thay bằng protected CI signing stage, managed signing asset process hoặc cơ chế nhà cung cấp thực sự hỗ trợ; đánh giá rủi ro runner/keychain/cert export cụ thể.

### 7.4. TestFlight không đồng nghĩa “người phát hành App Store”

Một người có thể cần thao tác builds cho internal testers mà không cần production submission. Phân tách business actions:

- Upload build vào App Store Connect.
- Chỉ định build và nhóm internal testers nếu được phép.
- Chuẩn bị external testing và tuân thủ review/policy tương ứng.
- Đổi metadata/version/availability.
- Submit for App Review.
- Chọn publish/release sau khi review và điều kiện store hoàn tất.

Khả năng native role/per-app restrictions phải kiểm theo provider, **không tự nhận TestFlight = không rủi ro**: build test vẫn có thể xử lý dữ liệu, internal testers vẫn là người dùng và một sai cấu hình có thể đưa candidate ra phạm vi lớn hơn dự tính.

### 7.5. Distribution certificate và provisioning khác nhau

**Certificate** liên kết public key/identity và private key dùng ký; **provisioning profile** chứa các thông tin/ủy quyền về app/team/entitlements và distribution mode tương ứng. Một profile hết hạn hoặc entitlements sai có thể làm export/install lỗi dù certificate còn hiệu lực. Nếu staff rời đội:

- Thu hồi quyền truy cập account/team, CI credentials và private key bản copy do người đó quản.
- Đánh giá **có cần rotate certificate hay không** dựa trên quyền thực sự đã có, exposure, provider process và impacts.
- Không tự revoke certificate production đang được trusted pipeline dùng mà không có recovery/rollout plan.
- Kiểm profiles/entitlements và team identity trong archive/IPA.
- Bảo vệ các app khác cùng team nếu credential có phạm vi rộng.

Không tuyên bố một người không còn App Store Connect role là “mọi bản sao .p12 đã bị xóa”; **offboarding app permission và credential incident assessment là hai việc khác nhau**.

### 7.6. Xcode commands để kiểm metadata, không tiết lộ private key

Ví dụ minh họa chạy trên macOS được phép:

```bash
# Check Xcode toolchain and available code-signing identities.
xcodebuild -version
security find-identity -v -p codesigning

# Inspect signature metadata on a built app (path is illustrative).
codesign -dv --verbose=4 FieldJournal.app

# Inspect entitlements from a signed app.
codesign -d --entitlements :- FieldJournal.app
```

Các lệnh **chưa được chạy** trong bài. Output có thể chứa certificate identity/team names hoặc entitlement metadata không phù hợp phát tán công khai: lưu theo quyền truy cập thích hợp và redact. `security find-identity` là **liệt kê public signing identities có thể dùng trên runner**, không là lệnh xuất private keys. File `FieldJournal.app` là ví dụ, phải thay path từ app/archive thực.

### 7.7. Archive và export với quyền hạn đúng

Một release iOS thường có các bước:

```text
approved source + protected runner
   -> xcodebuild archive (app + signing context)
   -> inspect bundle ID, team, entitlements, build number
   -> verify artifact digest and QA/security policy
   -> export IPA with approved distribution method
   -> upload to App Store Connect with restricted publisher identity
   -> TestFlight validation / App Review / release authorization
```

Khi dùng automatic signing, runner có thể cần kết nối tài khoản Apple có quyền tạo/manage signing assets. **Không áp một credential App Store Connect API có quyền upload rồi giả nó đủ để Xcode ký mọi loại app**. Build automation và upload API là các tác vụ tách biệt, cần cấp đúng quyền tối thiểu.

### 7.8. iOS signing failure không phải lý do mở rộng quyền vô hạn

Nếu `xcodebuild -exportArchive` lỗi do profile/certificate/entitlements, xử lý có kiểm soát:

1. Ghi error category và phiên bản Xcode.
2. Kiểm bundle ID, team ID, profile UUID/expiration và certificate identity **không lộ private key**.
3. Xác định đúng role/team chịu trách nhiệm cấp/đổi asset.
4. Mở change request nếu phải tăng quyền hoặc regenerate assets.
5. Không sử dụng Account Holder credentials trong untrusted PR để “chữa tạm”.
6. Sau khi sửa, build/export lại, verify new artifact hash và audit.

Một build thất bại vì permissions là **chỉ báo policy đang bảo vệ hệ thống** trong một số trường hợp; không coi việc tắt permission checks là giải pháp.

### 7.9. App Store Connect API keys và key rotation

Automation publishing có thể dùng App Store Connect API credentials (key ID, issuer/relationship metadata và private key khi API flow yêu cầu). Khi bị lộ:

- Thu hồi key/API access ở nhà cung cấp có thẩm quyền.
- Dừng job dùng key cũ và ngăn các deployment ngoài ý muốn.
- Cấp key mới **đúng vai trò/app scope**, lưu trong secret manager có audit.
- Xác nhận publisher mới upload đúng sandbox/test destination theo policy.
- Kiểm log/store release history trong thời gian nghi lộ.
- Không lưu `.p8` trong Git, CI artifact hay screenshot hướng dẫn.

Không nhầm Apple API publishing key với private key dùng ký app hoặc certificate trong Keychain. **Rotate API key không tự thay đổi signing identity của iOS binary.**

## 8. CI/CD: khóa production chỉ xuất hiện trong luồng được tin cậy

### 8.1. Phân chia ba bề mặt thực thi

```mermaid
flowchart TD
  PR["Untrusted PR or fork"] --> T["Build + unit tests without production secrets"]
  M["Protected branch + reviewed commit"] --> C["Trusted release candidate build"]
  C --> V["Artifact digest + provenance + test verification"]
  V --> A["Independent production approval"]
  A --> S["Protected signing identity"]
  S --> P["Scoped publish identity"]
  P --> R["Play / App Store release control"]
  T -. "Never receives production signing/publish credentials" .-> V
```

Ba bề mặt:

- **Build/test untrusted:** có thể compile code từ đóng góp bên ngoài; tuyệt đối không được nhận production keystore/certificate/API token.
- **Trusted build/sign:** chỉ chạy code đã qua review theo ref/SHA đã duyệt, có môi trường cô lập và key usage được kiểm.
- **Publish:** chỉ lấy approved digest từ kho bất biến/trusted, dùng publisher credential giới hạn và chịu release gate.

Nếu untrusted build có thể sửa workflow hoặc script của protected signing job rồi chạy ngay cùng commit chưa review, gate hình thức không còn ý nghĩa. Cần bảo vệ **source, workflows, reusable actions, build scripts, artifact trust và credentials** đồng thời.

### 8.2. Secrets ở đâu và ai có thể đọc?

| Kiểu secret/credential | Lựa chọn kiểm soát | Lưu ý |
|---|---|---|
| Android upload key | HSM/KMS/vault hoặc encrypted keystore storage trong protected signing CI khi thực tế cần file | Không đưa vào PR runner, log hoặc artifact |
| iOS distribution private key | Trusted macOS signing runner/keychain; managed flow theo provider | Có thể cần load into Keychain; xóa sạch runner/không lưu image |
| Play API identity | Scoped publishing service principal | Kiểm cloud IAM **và** Play Console permissions |
| App Store Connect API key | Restricted API identity/key vault | Không dùng Apple Account Holder personal session trong bot |
| OIDC/federated tokens | Short-lived workload identity cho secret broker/cloud | Ràng buộc repo/ref/environment/audience/subject |
| Release approval token | Approved SHA/digest/ticket/expiry, stored in trusted control plane | Không coi PR comment là authorization |

**OIDC** có thể giảm secret tĩnh nếu cloud/secret broker hỗ trợ workload federation. Nhưng OIDC token có thể bị lạm dụng nếu trust policy quá rộng (ví dụ chấp nhận bất kỳ branch/job của repo). Kiểm audience, subject, ref, environment và credential TTL; **không cấp KMS sign hoặc publish từ mọi workflow cùng repo**.

### 8.3. GitHub Actions protected environment là một lớp, không phải mọi lớp

Trong ví dụ GitHub Actions, tên môi trường như `production` có thể gắn với required reviewers/deployment branch rules theo khả năng gói/dự án, và secrets environment chỉ đến job sau khi điều kiện được đáp ứng. Nhưng:

- Người có quyền sửa environment rules/repository settings có thể là bypass path.
- Một workflow khác vẫn có thể gọi Play/Apple API nếu giữ credential riêng bên ngoài environment.
- Một service account cấp quyền store rộng có thể dùng từ nơi khác nếu private key bị copy.
- Environments không tự so trusted digest với approved release ticket.
- Approval của một principal không được tự động coi độc lập nếu chính người đó có thể thay rule/reviewer membership.
- Bảo vệ branch/codeowners và workflows vẫn quan trọng.

Vì vậy release controller phải kiểm đồng thời **protected source + trusted artifact + approval record + scoped credentials + provider audit**.

### 8.4. Tách build job và publisher job bằng artifact digest

Một mẫu luồng:

```text
BUILD-CI:
  testedSHA = git rev-parse HEAD
  build candidate -> calculate digest H1
  upload immutable candidate with H1 + provenance
  run required tests

APPROVAL:
  reviewer checks SHA, H1, tests, app, track, permissions
  stores approved release record signed/audited by control plane

PUBLISH-CI:
  get release record from trusted source
  download artifact by immutable ID
  rehash bytes and require digest == H1
  authenticate as restricted publisher
  publish only authorized app/track/version
  record provider receipt and rollout status
```

Một artifact cùng filename nhưng khác SHA-256 **phải bị từ chối**. Nếu pipeline build lại sau approval, file mới có digest H2 cần **new approval/equivalence policy**; không mặc định H2 = H1 chỉ vì cùng Git SHA. Signing có thể thay bytes, vì vậy cần định nghĩa digest tại từng boundary: **unsigned candidate, signed upload package, store-delivered package** là các đối tượng khác nhau.

### 8.5. Runner cô lập và chống rò credential

Các yêu cầu thực thi:

- Ephemeral runner/VM/container sạch, không tái sử dụng keychain/keystore giữa jobs không tin cậy.
- Phân quyền network egress và secret mount đúng lúc, ghi key-use audit.
- Chặn chạy arbitrary post-build scripts có thể đọc environment/Keychain secrets trong protected job.
- Không tự động import untrusted Gradle/Xcode build plugins vào job có production secrets.
- Hạn chế log permissions, tắt debug trace có thể in credentials.
- Đảm bảo không lưu secrets trong derived data, crash dumps, shell history, cache hoặc artifact upload glob.
- Khóa runner images, CI action versions, dependency resolution và artifact provenance theo threat model.
- Nếu key file cần hiện diện tạm, xóa an toàn theo OS/policy và **đừng hứa file deletion đảm bảo xóa mọi copy trong VM snapshot**; dùng ephemeral destruction/revocation/monitoring.

### 8.6. CI token có quyền publish nhưng không được sửa config

`PUBLISH-BOT` lý tưởng chỉ có thể:

1. Nhận approved release payload (app ID, digest, track, version).
2. Download artifact từ trusted store theo immutable reference.
3. Gọi publishing API được giới hạn theo app/action.
4. Ghi receipt/log thành công/thất bại vào audit.

Nó không được phép chỉnh approval ticket, thay source SHA, rotate signing key, sửa environment reviewers hoặc tự cấp quyền admin. Khi provider không hỗ trợ ràng buộc digest, cần **publish controller** nội bộ thực thi điều kiện ấy, còn credential API nằm sau control plane chứ không vào máy developer.

## 9. Chuẩn hóa hồ sơ phê duyệt release và chính sách có thể kiểm

### 9.1. Những trường cần có trước khi cấp quyền phát hành

Một release approval không chỉ là bình luận “LGTM”. Hồ sơ nên xác định:

| Trường | Ví dụ | Tại sao cần |
|---|---|---|
| Release ID | `REL-042` | Tham chiếu duy nhất |
| App/platform | Android `com.example.fieldjournal` | Không phê nhầm app |
| Source/tested revision | Full synthetic SHA A | Đối chiếu code review/CI |
| Candidate artifact ID | `AAB-042` | Định danh đối tượng |
| Approved digest | `H-ANDROID-042` *nhãn* | Ngăn đổi file, dùng hash thật trong triển khai |
| Binary type/version | AAB/versionCode | Kiểm upgrade/version collision |
| Target | Play internal/production hoặc iOS TestFlight/App Store | Blast radius |
| Signing identity | Public certificate/key ID, không private value | Đối chiếu đúng chain |
| Required checks | Tests, lint, security/privacy/release checks | Không dùng một check xanh đại diện mọi thứ |
| Requester | Principal đề xuất | Đánh giá self-approval |
| Approvers | QA/security/product theo risk | SoD |
| Validity | createdAt, expiresAt, revocation status | Không dùng approval cũ vô hạn |
| CI/provider receipts | Run/job/attempt, store version/edit ID | Audit trace |
| Exception | Ticket, owner, risk, time limit | Không che các bước chưa đạt |

Một bước upload thành công **không nghĩa đã được duyệt sản phẩm/pháp lý/store review**. Ghi riêng: `SIGNED`, `UPLOADED`, `IN_TESTING`, `SUBMITTED`, `APPROVED_BY_STORE`, `IN_ROLLOUT`, `HALTED`, `FULLY_RELEASED`. Ý nghĩa trạng thái phải dựa trên provider API/receipt, không đoán từ việc job đã kết thúc.

### 9.2. Mẫu release-policy manifest (không phải cấu hình của provider)

```yaml
policySchema: demo-signing-release-policy-v1
releaseId: REL-042
repository: example/field-journal
sourceRevision: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
android:
  applicationId: com.example.fieldjournal
  candidateId: AAB-042
  artifactDigest: H-ANDROID-042   # label only, not a real SHA-256
  targetTrack: production
  signingIntent: play-upload-key
  requiredChecks: [android-release-build, qa-smoke, security-review]
ios:
  bundleId: com.example.fieldjournal.ios
  candidateId: IPA-042
  artifactDigest: H-IOS-042       # label only, not a real SHA-256
  target: app-store
  signingIntent: app-store-distribution
  requiredChecks: [ios-archive, device-smoke, security-review]
separationOfDuties:
  requesterCannotApproveOwnRelease: true
  signingPolicyAdminCannotSelfPublish: true
  requireIndependentSecurityApproval: true
expiresAt: 2026-12-16T14:00:00Z
status: PROPOSED
```

Đây là **YAML học thuật**, tuyệt đối không xem là file nhận bởi Google Play, Apple hoặc một IAM engine mặc định. Trong triển khai thật, dùng **full SHA-256 hex** tính từ bytes, structured approval signatures/identity, source of truth có phân quyền và expiration. Một file nằm cùng nhánh do người đề xuất có thể tự sửa **không** đủ làm trusted approval record. Phải ký/ghi approval vào hệ thống độc lập hoặc có quyền write/approve được bảo vệ.

### 9.3. Vòng đời của release record

```mermaid
stateDiagram-v2
  [*] --> Proposed
  Proposed --> Validated: Verify build + evidence
  Validated --> Approved: Independent approval
  Validated --> Rejected: Policy violation
  Approved --> Signing: Protected signing job
  Signing --> Uploaded: Signed artifact and upload receipt
  Uploaded --> Testing: Internal track or TestFlight
  Testing --> ProductionAuthorized: Production approval
  ProductionAuthorized --> RollingOut: Provider release action
  RollingOut --> Completed: Provider confirms target rollout
  RollingOut --> Halted: Safety decision
  Approved --> Expired: Approval TTL exceeded
  Approved --> Revoked: Candidate changed or incident
  Rejected --> [*]
  Expired --> [*]
  Revoked --> [*]
```

Đây là sơ đồ trạng thái **mang tính nghiệp vụ**, không khẳng định hai store có API states giống nhau. Có flow ký trước `Approved` (ví dụ tạo signed candidate để test); khi đó phải gắn chữ ký với digest đã kiểm. Điểm không thay đổi: **sửa commit/artifact/target track sau approval phải làm invalid approval cũ** trừ cơ chế thay đổi đã được phê duyệt.

### 9.4. Duyệt theo đúng đối tượng, không theo link có thể đổi

**Tình huống:** QA duyệt `AAB-042` với digest H1. Sau đó runner khác ghi file cùng tên với digest H2. Nếu publisher đọc `latest/AAB-042` và không hash lại, có thể phát H2 mà hồ sơ duyệt H1.

Thao tác đúng:

1. Reviewer xem checksum và CI evidence của **H1**.
2. Approval record lưu immutable artifact ID + trusted digest H1.
3. Publisher download từ read-only/immutable artifact store bằng ID.
4. Publisher tính digest H' từ file vừa tải.
5. Chỉ tiếp tục nếu `H' == H1` và approval còn hiệu lực cho đúng SHA/app/track.
6. Sau ký/export, ghi digest mới của **signed output**; bảo đảm phê duyệt bao phủ bước biến đổi.
7. Store receipt phải liên kết artifact/version/destination đúng hồ sơ.

Checksum cần **nguồn tin cậy**: nếu attacker sửa được cả file và `manifest.json` thì kiểm hai thứ cùng một trust boundary là vô nghĩa. Dùng immutable artifact storage, provenance attestation hoặc approval record được bảo vệ độc lập theo năng lực hạ tầng.

### 9.5. Đổi target track là một thay đổi rủi ro

Một candidate được phép upload **internal testing** không tự có quyền **production rollout**. Nếu release manager đổi target từ internal lên production mà không có approval mới, đó là thay đổi phạm vi người dùng. Gate nên kiểm:

- Application/package/bundle ID.
- Store account/team ID.
- Track/destination và region availability khi có.
- Version/build number.
- Artifact digest (và ký khác theo platform).
- Percentage/phased release policy, người phê duyệt.
- Tình trạng mandatory tests/known issues.
- Khoảng thời gian approval và lịch hạn chế phát hành (nếu tổ chức áp dụng).

Nếu store hỗ trợ pre-upload nội bộ rồi promotion cùng artifact, audit cần giữ **cả approval cho candidate và approval chuyển sang production**.

### 9.6. Sample GitHub Actions: gate, không phải script phát hành hoàn chỉnh

Ví dụ **khung minh họa**, dùng placeholder cố ý thất bại để không bị hiểu nhầm là workflow được cấu hình sẵn:

```yaml
name: protected-mobile-release

on:
  workflow_dispatch:
    inputs:
      release_id:
        description: Approved release record identifier
        required: true
      platform:
        type: choice
        options: [android, ios]
        required: true

permissions:
  contents: read

jobs:
  verify_candidate:
    runs-on: ubuntu-latest
    steps:
      - name: Verify immutable approved release
        run: |
          echo "Placeholder: call trusted release policy service"
          echo "Placeholder: verify SHA, bytes, digest and independent review"
          exit 1

  protected_publish:
    needs: [verify_candidate]
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Publish exact approved candidate
        run: |
          echo "Placeholder: download by immutable ID"
          echo "Placeholder: rehash signed bytes and enforce store scope"
          echo "Placeholder: invoke restricted publisher, record receipt"
          exit 1
```

**Không phải workflow có thể publish**: cả hai jobs cố ý `exit 1` vì chưa có release-policy service và không có credential thật. `environment: production` cần cấu hình protection rules, required reviewers và quyền sửa settings **ngoài YAML**. Trong production, pin Actions được dùng bằng trusted immutable commit SHAs, quản secrets sau gate và giới hạn identity. Một real release controller phải kiểm approval và digest trực tiếp, không tin riêng output do job untrusted tự echo.

### 9.7. Approval “hai người” nhưng cùng bot credentials vẫn có rủi ro

Nếu mọi human reviewer nhấn approve, nhưng `PUBLISH-BOT` có credential lâu dài được lưu trong một shared runner, attacker có thể lấy và gọi API ngoài CI. Cần hạn chế credential:

- Phân tách production vs test credentials.
- Dùng short-lived/federated identity khi provider hỗ trợ.
- Đặt long-lived credentials trong vault, chỉ cấp cho protected job đúng thời điểm.
- Store API rights tối thiểu, không có user-management rights.
- Phát hiện thao tác publish ngoài pipeline và có hành động containment.
- Áp version/track/package validation ở publish controller và monitor release history.
- Có quy trình thu hồi publisher credential ngay cả khi hệ thống CI đang offline.

**Phê duyệt là một kiểm soát**, không thay thế bảo vệ bí mật và provider-level permissions.

## 10. Quy trình cấp quyền, rà soát và thu hồi quyền

### 10.1. Quy trình cấp quyền mới

```text
1. Requester files access request:
   person/workload, business reason, app, environment,
   exact actions, time window, manager, risk category.
2. IAM/store owner checks effective roles and existing grants.
3. Independent approver reviews least privilege + SoD conflicts.
4. Admin grants narrowly scoped permission with MFA/JIT where possible.
5. Second reviewer validates actual permissions and forbidden actions.
6. Store audit record + expiration/reminder + access owner.
7. Regular access review or auto-expiry removes stale privileges.
```

Không cấp Production App Manager/Play Admin chỉ vì “developer cần upload bản test”. Cần chọn quyền cụ thể theo **app, testing/production actions và thời hạn**. Với quyền bắt buộc rộng do provider giới hạn, chỉ định thêm compensating controls và review thường xuyên.

### 10.2. Mẫu yêu cầu cấp quyền

| Trường | Ví dụ |
|---|---|
| Access request | `ACCESS-042` |
| Principal | `release-operator-01`, danh tính giả |
| Systems | Play Console, chỉ app `com.example.fieldjournal` |
| Actions | Upload internal candidate, view release status |
| Explicit denials | User management, signing secret export, production rollout |
| Start–end | 09:00–11:00 ngày diễn tập |
| Business purpose | Kiểm thử vòng phát hành `REL-042` |
| Approver | Người khác với requester, có vai trò phê duyệt |
| Evidence | Store IAM diff, effective permission check, audit timestamp |
| Postcondition | Quyền hết hạn/được thu hồi, không còn token truy cập |

Thời gian chỉ là **fixture** cho bài tập, không phải yêu cầu JIT chung. Một số nền tảng không hỗ trợ native TTL cho user roles; cần quy trình tự động thu hồi hoặc quyền tạm qua broker/CI identity với audit.

### 10.3. Định kỳ rà soát effective permissions

**Rà soát không chỉ đọc danh sách users trong UI**:

- Thành viên nhóm và inherited roles trong SSO/cloud IAM.
- Play Console users, associated service identities/API permissions, quyền theo app.
- Apple Developer memberships, certificates/profiles access, App Store Connect users/API keys.
- CI repository admins, environment reviewers, secret writers và runner administrators.
- Cloud KMS/HSM key users, key-policy administrators, secret-manager readers.
- External vendors, contractors và service credentials chưa còn owner.
- Quyền có thể cấp quyền cho người khác, impersonate service account hoặc thay approval conditions.

Kết quả rà soát phải có thay đổi thực tế, exceptions với owner/expiry và **evidence người có quyền đã bị thu hồi khỏi provider**, không chỉ xóa khỏi bảng Excel hoặc ticket.

### 10.4. Offboarding khi người có quyền phát hành rời đội

Thứ tự cần phối hợp giữa HR/SSO, store admin, CI và security:

1. Vô hiệu hóa tài khoản SSO/email/session theo quy trình nhân sự.
2. Gỡ Play Console và App Store Connect roles, memberships/các tài khoản liên quan.
3. Revoke API keys/tokens do cá nhân hoặc job của họ sở hữu; chuyển quyền automation sang service identity được quản lý.
4. Gỡ KMS/secret-manager/CI environment access và khả năng impersonate bot.
5. Đổi recovery factors/MFA/escrow paths nếu người đó từng nắm.
6. Kiểm lịch sử signing/publishing và artifact accesses quanh mốc rời đi theo policy.
7. Nếu có khả năng từng **copy private signing material**, mở key-compromise assessment và rotation plan riêng.
8. Test denied access sau offboarding với test account hoặc kiểm provider effective grants, không mượn tài khoản người nghỉ việc.

Chỉ khóa SSO **không đủ** khi store account/API key/session hoặc private key copy có thể tồn tại độc lập. Ngược lại, không nhất thiết phải rotate mọi khóa ký production nếu người rời đội **chưa từng có quyền hoặc khả năng tiếp xúc** và risk assessment không yêu cầu; cần ghi bằng chứng.

### 10.5. Chuyển người phụ trách khóa mà không lộ private material

Bàn giao tốt gồm:

- Inventory key/certificate IDs, public fingerprints, expiration, ownership.
- KMS/HSM access policy, key-use audit destinations, recovery/break-glass process.
- Play App Signing/upload-key recovery và signing certificate identities.
- Apple team/certificate/profile inventory và người có quyền thay thế.
- Runbooks build/export/upload/rollback/rotation, không có raw secret values.
- Store/API ownership, contacts và fallback trong giờ khẩn cấp.
- Kiểm hai người đều hiểu cách thực hiện mà không cần copy key vào chat.

Một document bàn giao chứa **keystore password và private key** gửi cho nhiều người là tạo thêm rủi ro, không phải tăng khả năng phục hồi.

### 10.6. Quyền automation không được “mồ côi”

Một service account vẫn có thể tồn tại dù người tạo đã rời công ty. Mỗi identity cần:

| Thuộc tính | Ví dụ policy |
|---|---|
| Human owner | Team Lead phát hành và backup owner |
| Business purpose | Chỉ upload candidate TestFlight |
| App/store scope | Một app hoặc nhóm app được phép |
| Credential class | App Store Connect API key, không signing private key |
| Expiry/rotation owner | Có deadline và ticket |
| Detection | Alert khi dùng ngoài protected CI |
| Deletion criteria | Pipeline nghỉ, app chuyển owner, token bị lộ |

Không để `PUBLISH-BOT` tồn tại vĩnh viễn không rõ owner hoặc môi trường nào sử dụng. Việc “không có ai đăng nhập bằng bot” không đồng nghĩa bot không còn quyền.

## 11. Break-glass: vừa cứu sự cố vừa hạn chế vượt quyền

### 11.1. Khi nào cần cơ chế khẩn cấp?

Các tình huống:

- Bản phát hành production có lỗi nghiêm trọng gây mất dữ liệu offline hoặc rò quyền riêng tư, phải ngăn rollout.
- Một private signing/upload key hoặc publishing credential có bằng chứng bị lộ.
- Người có quyền phát hành chính đang không thể truy cập trong lúc cần vá khẩn.
- Store account/CI bị compromise, cần tắt publisher và rebuild trong môi trường sạch.
- Có yêu cầu rollback/halt từ security/compliance trong thời gian ngắn.

Không dùng break-glass cho “không kịp review PR” hoặc “test đỏ nhưng muốn release cho nhanh” nếu không có risk acceptance của người có thẩm quyền.

### 11.2. Quyền khẩn cấp phải có TTL, mục đích và hậu kiểm

```text
Emergency request:
  incident=INC-DEMO-042
  scope=stop Play rollout of app com.example.fieldjournal
  actor=AUTHORIZED-ONCALL
  approval=INDEPENDENT-INCIDENT-COMMANDER
  duration=bounded
  actions=STOP_ROLLOUT only (not arbitrary key export)
  audit=mandatory

On completion:
  revoke temporary privilege
  verify effective denial
  review provider activity logs
  reconcile release/approval records
  schedule post-incident review
```

Một số provider không có thời hạn native cho user role; dùng automation/broker để cấp rồi thu hồi, hoặc chỉ định trusted admin thao tác trực tiếp theo ticket. **Không khai auto-expire khi provider vẫn giữ quyền** sau TTL trong ticket.

### 11.3. Độc lập phê duyệt trong trường hợp thiếu người

Các cách giảm rủi ro:

- Yêu cầu một incident commander hoặc security on-call khác actor thực hiện.
- Ghi thao tác trong hệ thống audit được tách quyền.
- Cấp quyền **thu hẹp** (ví dụ halt rollout) thay vì publish toàn hệ thống.
- Hạn sử dụng ngắn, xác minh thu hồi ngay sau việc.
- Nếu tuyệt đối không có người duyệt sẵn, theo policy đã phê duyệt trước có cơ chế emergency với post-action review và alerts; ghi ngoại lệ rõ.

Với startup nhỏ, không cố giả có hai người phê duyệt nếu thực tế không có. Hãy ghi **risk acceptance, compensating controls, owner và hạn xử lý**, thay vì dùng chung account root với mật khẩu gửi qua tin nhắn.

### 11.4. Kiểm thử break-glass bằng dữ liệu giả

Một diễn tập an toàn có thể:

1. Tạo `INC-DEMO-042` trên test store/CI project.
2. Cấp quyền `HALT_TEST_ROLLOUT` tạm cho authorized actor.
3. Xác nhận actor không có quyền export signing key hoặc tự thêm admin.
4. Thực hiện một thao tác mô phỏng, ghi audit.
5. Thu hồi quyền và kiểm denied subsequent requests.
6. Ghi thời gian phát hiện, cấp quyền, hành động và thu hồi.

**Không tự kích hoạt production emergency release/halt** trong bài này. Chỉ các owner có quyền và quy trình phê duyệt mới nên diễn tập trên môi trường thật.

## 12. Key rotation, leak response và cập nhật quyền sau sự cố

### 12.1. Không dùng chung một playbook “rotate key”

| Bị lộ hoặc mất | Khả năng ảnh hưởng | Phản ứng đúng lớp |
|---|---|---|
| Android **upload key** trong Play App Signing | Ký AAB để upload nếu attacker có quyền store/API cần thiết | Restrict uploader, request reset theo Play policy, kiểm release history |
| Android **app signing key** | Trust của bản cập nhật phân phối; phạm vi lớn hơn upload key | Incident store/app signing upgrade plan và client compatibility review |
| Khóa Android tự quản ngoài Play | Update trust của người dùng/kênh tự phân phối | Kế hoạch key rotation/migration riêng, không giả Play reset hỗ trợ |
| iOS distribution private key | Có thể tạo binary ký trong phạm vi certificate/team khi kèm provisioning | Revoke/reissue theo Apple process; kiểm provisioning/team/publishing access |
| App Store Connect API private key | Có thể gọi API trong scope được cấp | Revoke API key, issue restricted new key, kiểm uploads/releases |
| Play publishing service credential | Có thể upload/thay version theo role | Revoke identity/secret, xem Cloud IAM+Play permissions |
| CI OIDC trust policy | Untrusted job có thể nhận credential ngắn hạn | Thu hẹp subject/audience/ref/environment, revoke sessions và audit |
| Runner image/CI admin credential | Có thể thay build, lấy signing secret, bỏ gate | Isolate runners, revoke access, rebuild trust/source attestations |

Đừng nhầm một **public certificate fingerprint** lộ ra log với private signing key compromise. Public certificate/metadata thường được phân phối để verifier kiểm chữ ký; sự cố nằm ở **private material** hoặc quyền có thể ký/xuất bản ngoài ý muốn.

### 12.2. Quy trình phản ứng khi signing credential nghi lộ

```text
DETECT
  -> confirm what kind of credential and its actual scope
CONTAIN
  -> block compromised CI/secret-store access
  -> disable suspicious publishing identities as appropriate
ASSESS
  -> inventory affected apps, variants, stores, releases
ROTATE / RECOVER
  -> follow Play/Apple/KMS mechanism for that credential type
VERIFY
  -> old unauthorized identity denied, new trusted flow works
  -> check artifact signature and approved release digest
RECOVER
  -> restore trusted CI with least privilege
MONITOR
  -> investigate unapproved uploads and store activity
POSTMORTEM
  -> fix privilege boundaries and leak source, review approvals
```

**Chú ý quan trọng:** Một secret có thể đã bị sao chép và còn hiệu lực. Chỉ xóa file trên CI runner không vô hiệu hóa bản copy. Cần **revoke tại authority có quyền** (KMS, Play, Apple hoặc vendor), kiểm kết quả thực tế; nếu khóa không thể thu hồi theo cách thông thường, phải xử lý trust chain/khả năng update ứng dụng theo chính sách nền tảng.

### 12.3. Ưu tiên containment trước thao tác khôi phục vội

Nếu có dấu hiệu publisher API key bị lộ:

1. Giới hạn/quarantine quyền publish của principal và protected environment.
2. Kiểm các release/edit sessions đang mở và history gần nhất.
3. Revoke API key ở authority; cấp key mới chỉ sau kiểm trust boundary.
4. Kiểm unauthorized changes trong store, version, track, tester list và metadata.
5. Nếu artifact lạ đã đến người dùng, thực hiện store-specific incident response/communications.
6. Không tự dùng chính compromised runner để ký bản “cứu hộ” trước khi làm sạch/trust runner.

**Không** tự khẳng định xóa CI secret rồi là đủ; provider-level API token có thể vẫn đang hoạt động hoặc đã được attacker sao chép.

### 12.4. Kiểm các quyền có thể tái chiếm quyền

Rotation thất bại nếu attacker vẫn có quyền:

- Tạo service account key mới hoặc impersonate signing service.
- Sửa CI environment reviewers/branch protections.
- Cập nhật secret reference sang giá trị do mình kiểm soát.
- Sửa Play users/API access hoặc App Store Connect users/API keys.
- Thay signing certificate/provisioning config.
- Thay manifest/digest/approval ticket rồi kích hoạt publish.

Vì vậy trước khi tuyên bố incident contained, cần xác minh **effective access revocation**, đổi trust root cần thiết, kiểm CI workflows/admin changes và giám sát việc dùng key mới.

### 12.5. Không nhầm rollback với phát hành binary cũ tùy ý

Khi release production gặp lỗi, một team có thể muốn “upload lại file cũ”. Tuy nhiên các store có **quy tắc version/build number, rollout, app signing và update semantics**; không phải lúc nào một APK/IPA cũ với version thấp được chấp nhận làm update. Cần:

- Kiểm state của track/version trên provider và phương án halt/phased rollout.
- Nếu cần bản sửa, xây version mới từ source đã duyệt với đúng signing trust.
- Không sửa version/build number trong binary đã ký mà vẫn gọi “same approved artifact”.
- Ghi signed output hash và store receipt mới.
- Bảo đảm khôi phục không cấp quyền store/admin vượt policy.

Rollback là **quy trình sản phẩm/nhà cung cấp** riêng, không là quyền tự động của người giữ signing key.

### 12.6. Thời hạn theo dõi sau thay đổi khóa

Một rotation/chứng chỉ mới có thể làm hỏng upload/export, ảnh hưởng app updates, profile expiration hoặc CI signing on macOS. Theo dõi:

- Signing success/failure theo app/variant và CI job.
- Store upload acceptance/rejection, error category.
- Chữ ký/certificate public identity của binary.
- iOS entitlement/team/provisioning validity theo method.
- Play delivery/update behavior khi app signing upgrade liên quan.
- Credentials cũ còn dùng ở jobs/regions nào không.
- Tỷ lệ release job yêu cầu break-glass; có tăng bất thường không.

Một job ký thành công chỉ chứng minh thao tác ký trong môi trường đó **đã chạy**, chưa chứng minh app có thể cập nhật trên mọi thiết bị hỗ trợ hoặc store review đã hoàn tất.

## 13. Thu thập bằng chứng phân quyền và kiểm toán sau phát hành

### 13.1. Một release audit phải nối được bốn danh tính

```text
SOURCE:
  repo, full tested SHA, branch/PR approvals
BUILD:
  CI run/attempt/job, toolchain, binary digest, test evidence
PRINCIPALS:
  who approved, which workload signed, which identity published
PROVIDER:
  Play/App Store app, track, build/version, receipt, timestamps
```

Nếu chỉ ghi tên người “bấm Release” nhưng không ghi bot dùng credential nào, không biết ai **thực thi**. Nếu chỉ ghi bot ID mà không có independent approval, không biết ai **ủy quyền**. Nếu chỉ lưu commit SHA mà không hash binary, có thể xuất bản một artifact khác cùng source sau khi rebuild. Mỗi loại bằng chứng phải có nguồn tin cậy, timebase/retention và cách đối chiếu.

### 13.2. Mẫu security audit event

```json
{
  "schemaVersion": "demo-audit-v1",
  "event": "PRODUCTION_RELEASE_AUTHORIZED",
  "releaseId": "REL-042",
  "repository": "example/field-journal",
  "testedSha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "artifactRef": "AAB-042",
  "artifactDigestRef": "H-ANDROID-042",
  "appId": "com.example.fieldjournal",
  "target": "play-production",
  "requestedBy": "RELEASE-OP",
  "approvedBy": "SEC-APPROVER",
  "executedBy": "PUBLISH-BOT",
  "environment": "protected-production",
  "policyResult": "AUTHORIZED",
  "providerReceiptRef": "PLAY-RECEIPT-DEMO-042",
  "isSynthetic": true
}
```

Đây chỉ là **dữ liệu minh họa**. Digest field chứa **nhãn**, không phải hash thực, và receipt cũng chỉ là ID giả. Production audit phải dùng real SHA-256 hash, provider receipt, thời gian chuẩn hóa, effective principal identity và policy version; không chứa access tokens, key passwords, private `.p8`/`.p12`, toàn bộ headers hay dữ liệu người dùng.

### 13.3. Ba loại audit records bắt buộc phân biệt

| Loại | Câu hỏi | Nguồn thường có |
|---|---|---|
| **Access audit** | Ai được cấp/gỡ quyền, lúc nào, bởi ai? | SSO/IAM, Play/Apple account, CI env |
| **Key-use audit** | Key/certificate nào được dùng ký, bởi principal/job nào? | KMS/HSM/Keychain signing job, CI |
| **Release audit** | Binary nào được upload/phát hành, đến app/track nào? | Play/App Store provider API/console |

Một access audit cho biết quyền được **cấp**, không chứng minh nó đã **được sử dụng**. Một signing event cho biết private key đã được dùng, không chứng minh production rollout. Release history cho thấy version đã được upload, nhưng nếu thiếu approved digest/source thì chưa chứng minh nó là build đã kiểm.

### 13.4. Giữ audit nhưng tránh rò secret

Audit/logs có thể tiết lộ API actor, certificate fingerprints, project IDs, repo paths, email, thời điểm release. Điều đó có thể hữu ích để điều tra nhưng không tự an toàn để công khai:

- Dùng opaque actor/credential references thay secret values.
- Chỉ lưu public certificate fingerprints khi cần đối chiếu, không lưu private material.
- Phân quyền security auditor đọc logs được phép, không được sửa/xóa log.
- Bật retention phù hợp phát hành/sự cố; có thể cần legal hold được phê duyệt.
- Cảnh báo khi access logs bị tắt, store admin roles tăng đột ngột hoặc publisher chạy ngoài protected pipeline.
- Kiểm clock skew giữa CI, KMS và provider; timestamp client không tự bảo đảm thời điểm sự kiện.
- Không gửi toàn bộ audit log vào một PR comment công khai.

### 13.5. Monitoring cho privilege drift

Một detector có thể so **desired IAM policy** với **observed provider permissions**:

```text
EXPECTED:
  PUBLISH-BOT: App A, approved upload/production actions only
  SIGN-BOT: controlled signing use, no private key export
  RELEASE-OP: release execution after approval
  AUDITOR: read-only

OBSERVED:
  PUBLISH-BOT: can manage all app users  <-- drift
  SIGN-BOT: can export signing key        <-- drift

RESULT:
  DRIFT_DETECTED
  block release as required by policy
  assign owner and correct provider grants
  keep before/after audit evidence
```

Vì API provider/roles có thể đổi theo thời gian, các phép đọc quyền cần được kiểm về completeness; nếu không lấy được IAM state, kết quả là **UNKNOWN**, không phải `NO_DRIFT`. Một screenshot từ tháng trước không chứng minh account hiện còn scope hẹp.

### 13.6. Ma trận nơi đặt kiểm soát

| Policy | Chỗ enforce tốt nhất | Evidence |
|---|---|---|
| Developer không có production secret | CI/vault/IAM | Denied secret read test + grant diff |
| Publisher không tự rotate signing key | KMS/Keychain provisioning controller/role | Denied key admin operation |
| Signer không được production publish | Play/App Store API role và CI publisher separation | Denied publish request |
| Không self-approval | Release approval service/CI environment | Requester vs approver distinct IDs |
| Không đổi artifact sau approval | Immutable registry + digest verification | Approved H1 vs received H' |
| Only protected branch/releases | CI workflow/branch+OIDC trust | Actual token claims, protected ref |
| Không phát ngoài store track | Provider-scoped API credential + publisher controller | Allowed/denied target audit |
| Key rotation có quy trình | Credential authority + owner approval | Rotation event and old-key denial |
| Logs không bị sửa | Central audit/WORM storage khi phù hợp | Integrity and access events |

Một **policy file** tốt nhưng enforcement point không triển khai sẽ không ngăn được sự cố. Khi viết kiểm thử, nêu chính xác **cần test từ bên ngoài thực thi** hoặc kiểm effective grant API nào thay vì tin vào UI button ẩn.

## 14. Mô hình quy trình theo mức độ trưởng thành đội ngũ

### 14.1. Nhóm nhỏ: hai–ba người và ít bản phát hành

Một startup có thể chưa có security team riêng. Gợi ý tối thiểu:

- Không dùng chung password Apple Account Holder/Google account root.
- Chỉ một hoặc hai người được làm store admin, có MFA và backup recovery.
- Người phát triển tạo PR không tự đồng thời phê duyệt phát hành production.
- Build từ protected branch, lưu full SHA, artifact digest, CI test evidence.
- Signing credentials chỉ trên protected runner/Keychain/vault, không trên laptop toàn bộ đội.
- Ít nhất có một reviewer khác ký duyệt production hoặc ghi exception có thời hạn nếu tình huống khẩn.
- Mỗi tháng/quý kiểm users, API keys và người có quyền edit CI environment theo risk.
- Diễn tập mất upload key, mất người duyệt và gỡ quyền sau khi nghỉ việc.

Không bắt buộc mua một HSM đắt tiền cho mọi ứng dụng; chọn mức bảo vệ **tương xứng với rủi ro**, đồng thời **không bỏ qua nguyên tắc độc lập quyết định** chỉ vì team nhỏ.

### 14.2. Nhóm nhiều sản phẩm: platform/security/release riêng

Với nhiều apps và release hàng tuần:

- Ký tập trung bằng signing service hoặc managed secrets có audit.
- Per-app/per-environment API credentials và publish controller.
- PR/test runner tách hẳn release runner.
- SoD policy-as-code kết hợp IAM review automation.
- Approval records/tickets liên kết immutable artifact digests.
- App store API receipts và signed metadata lưu vault lâu dài.
- Automated drift detection, short-lived access, break-glass có incident drills.
- Rotation/runbook cho từng loại key, không chỉ một “release secrets” chung.
- Security/privacy checks với SDK, permissions, camera/media/background behavior theo risk.

Đội lớn vẫn có thể mắc sai lầm khi một cloud admin có thể bypass mọi gate. Cần xem **quyền quản admin** như một phần threat model.

### 14.3. Outsourcing và agency phát hành hộ

Nếu đối tác build hoặc publish hộ:

1. Ưu tiên cấp app-scoped roles/short-lived access, không gửi owner passwords.
2. Đảm bảo ownership của app/store accounts thuộc tổ chức có quyền pháp lý phù hợp.
3. Đặt hợp đồng/kiểm soát trách nhiệm ký, security, data privacy, audit và offboarding.
4. Xác định ai giữ upload keys/distribution certificates và escrow/recovery.
5. Không cho agency có quyền cấp thêm admin hoặc thay publisher identity ngoài hợp đồng.
6. Định kỳ đối soát provider permissions và actual release history.
7. Khi kết thúc hợp đồng, gỡ roles/tokens và đánh giá private key copies.

Nếu một cơ quan phát triển gửi file `.p12` qua email để “khách tự publish”, cả hai bên phải hiểu **private-key exposure** và rotation/recovery implications; cách an toàn hơn là chuyển ownership/thiết lập signing vault theo chính sách có kiểm soát.

### 14.4. Trình tự xây chính sách khả thi

```text
Step 1: identify signing keys, store identities, CI credentials
Step 2: map actual principals and effective permissions
Step 3: isolate protected build/sign/publish jobs
Step 4: approve exact artifact digest and establish audit
Then:   recurring access review, rotation drills, alerts
```

Đây chỉ là **ví dụ trình tự**, không là ước lượng thời gian bắt buộc. Doanh nghiệp có signing key đang lộ cần containment ngay, không chờ tuần thứ ba. Mục tiêu là từng bước giảm quyền đứng thường trực và tăng khả năng truy vết.

### 14.5. Phân biệt giảm số quyền với giảm rủi ro định lượng

Giả sử lúc đầu **5 principals** có standing production publishing rights, sau rà soát chỉ còn **2**. Số principal có quyền thường trực giảm:

\[
\frac{5-2}{5}\times100\% = 60\%.
\]

Đây là **giảm 60% số principal có standing privilege trong fixture**, **không phải bằng chứng rủi ro bị tấn công giảm 60%**. Nếu hai principals còn lại đồng thời có admin, signing key và quyền tắt audit, blast radius vẫn có thể rất lớn. Cần đo effective scopes, key exposure, release approvals và khả năng phát hiện.

## 15. Ma trận kiểm thử phân quyền signing và phát hành

Các mã **`SDP-01…SDP-80`** dưới đây là **đề xuất kiểm thử, CHƯA được chạy**. Mỗi test phải ghi:

- **Principal**: nhân viên, bot, API identity hoặc nhóm.
- **Action**: build, sign, read secret, change IAM, approve, upload, publish, rollback.
- **Resource**: app/bundle ID, key ID, store, track/environment.
- **Context**: source SHA, CI job, branch, approval ticket, expiry, token type.
- **Expected**: `ALLOW` hoặc `DENY`; deny phải được kiểm ở enforcement point thật.
- **Evidence**: provider grant diff, KMS audit, CI receipt, approved digest, store operation result.
- **Result**: PASS/FAIL/NOT_RUN/BLOCKED/N/A với người chạy và thời điểm.

Không sử dụng production private keys hoặc cố ý publish app thật để làm bài tập. Với các test nguy hiểm, chạy trên **sandbox/test tenant/test app** do tổ chức kiểm soát, hoặc kiểm provider permission bằng read-only grants và một dry-run/policy controller, không tự gửi lệnh thay đổi production.

### 15.1. Roles, IAM, request và SoD (SDP-01…SDP-16)

| Mã | Bối cảnh/tác nhân | Expected result | Tầng |
|---|---|---|---|
| **SDP-01** | DEV chạy unit tests không cần production secret | ALLOW build/test, secret vẫn inaccessible | CI |
| **SDP-02** | DEV yêu cầu đọc Android upload key | DENY, có audit | Vault/KMS |
| **SDP-03** | DEV yêu cầu xem iOS distribution private key | DENY, không trả raw material | Keychain/vault |
| **SDP-04** | SIGN-OWNER xem public certificate fingerprint | ALLOW trong phạm vi được duyệt | Key inventory |
| **SDP-05** | SIGN-OWNER muốn trực tiếp rollout production | DENY khi thiếu release role/gate | Store/CI |
| **SDP-06** | RELEASE-OP muốn đổi key policy | DENY ngoài quyền quản signing | IAM/KMS |
| **SDP-07** | RELEASE-OP tự phê duyệt release mình đề xuất | DENY do self-approval conflict | Approval service |
| **SDP-08** | SEC-APPROVER duyệt release khác actor requester | ALLOW khi đúng resource và policy | Approval |
| **SDP-09** | AUDITOR xem safe audit records | ALLOW read-only | Audit |
| **SDP-10** | AUDITOR thử sửa/xóa audit event | DENY, event tamper flagged | Audit storage |
| **SDP-11** | Principal App A cố publish App B | DENY nếu scope giới hạn App A | Store/publisher |
| **SDP-12** | Principal testing muốn publish production | DENY khi chưa được cấp production | Provider/CI |
| **SDP-13** | Người được grant quyền 1 giờ hết hạn | Quyền thực sự bị thu hồi, không chỉ hết hạn ticket | IAM |
| **SDP-14** | Store admin có thể tự cấp publishing role | Drift/risk được phát hiện, có kiểm soát đặc quyền | Governance |
| **SDP-15** | Nested group vô tình mở quyền export signing key | Effective permission scan tìm ra xung đột | IAM |
| **SDP-16** | Access request không có owner/scope/expiry | BLOCKED, không grant theo mặc định | IAM workflow |

### 15.2. Android/Play App Signing và permission scope (SDP-17…SDP-32)

| Mã | Bối cảnh/tác nhân | Expected result | Tầng |
|---|---|---|---|
| **SDP-17** | `prodRelease.aab` ký bằng upload key được duyệt | Xác minh upload signer identity/digest | Android release |
| **SDP-18** | Uploader chỉ giữ upload key, không có Play rights | Không thể tự publish production qua Play | Play API |
| **SDP-19** | Play publisher không có quyền đọc upload private key | Secret access DENIED | Vault |
| **SDP-20** | Upload key và Play app signing key bị ghi cùng identity | Validator từ chối kết luận sai về hai key | Metadata |
| **SDP-21** | BUILD-BOT từ PR fork cố mount prod keystore | DENY, secret không tới runner | CI |
| **SDP-22** | Android debug keystore được dùng nhầm cho release | Release signing validation FAIL | Build gate |
| **SDP-23** | Internal tester muốn chỉnh production rollout | DENY hoặc gate bảo vệ theo effective permissions | Play |
| **SDP-24** | PUBLISH-BOT upload đúng app/track được duyệt | ALLOW và có receipt nếu checks pass | Play |
| **SDP-25** | PUBLISH-BOT đổi target internal → production không approval | DENY dù cùng AAB | Publisher |
| **SDP-26** | Google Cloud service principal có IAM nhưng thiếu Play app grant | Play API từ chối quyền chưa được cấp | Provider API |
| **SDP-27** | Service principal đã bị thu hồi ở Play nhưng còn cloud IAM | Effective privilege phải bị chặn tại Play | Provider |
| **SDP-28** | Upload key bị lộ | Có đúng recovery/reset playbook, không tự sửa keystore trong Play | Incident drill |
| **SDP-29** | Key khác dùng ký binary ngoài Play | Không gán nhầm Google Play update trust | Packaging |
| **SDP-30** | Publisher muốn sửa Play users/API access | DENY đối với bot giới hạn | Play admin |
| **SDP-31** | Reviewer kiểm APK certificate metadata | Chỉ public certificate info, không yêu cầu private key | Android verify |
| **SDP-32** | Signing pipeline xuất hiện keystore password trong log | Secret scanning FAIL, artifact bị chặn upload | Security |

### 15.3. Apple Certificates/Profiles và App Store Connect (SDP-33…SDP-48)

| Mã | Bối cảnh/tác nhân | Expected result | Tầng |
|---|---|---|---|
| **SDP-33** | DEV không có certificate-management rights | Không được tự tạo/đổi distribution credential | Apple Developer |
| **SDP-34** | SIGN-OWNER quản certificate lifecycle | Có authorization/audit đúng team | Apple Developer |
| **SDP-35** | App Store Connect publisher cố đọc private code-signing key | DENY, publishing key khác signing key | Apple/CI |
| **SDP-36** | Signing-bot có certificate nhưng thiếu App Store publish | Không tự submit app production | Store |
| **SDP-37** | Publisher có App Store API key giới hạn | Chỉ gọi API/actions trong scope được cấp | App Store Connect |
| **SDP-38** | API key dùng nhầm làm code-signing private key | Bị từ chối, two credential classes tách biệt | Identity |
| **SDP-39** | Xcode archive sai bundle ID/team | Release validation FAIL | iOS signing |
| **SDP-40** | Provisioning profile hết hạn/sai entitlements | Export bị chặn, không bypass bằng root account | Xcode |
| **SDP-41** | TestFlight manager muốn production release | Kiểm native scope/CI gate, không tự cho quyền | App Store Connect |
| **SDP-42** | iOS production archive từ untrusted PR | Không có distribution private key/secure Keychain | CI |
| **SDP-43** | iOS signing runner giữ private key sau job | Cleanup/ephemeral policy phát hiện và xử lý | Runner |
| **SDP-44** | Xcode automatic signing tự tạo credential ngoài policy | Gate cảnh báo unauthorized asset creation | Signing admin |
| **SDP-45** | Dùng dSYM/IPA từ build khác trong approval | Binary/digest mismatch DENY | Release audit |
| **SDP-46** | Certificate bị revoke nhưng API key còn valid | Phân loại hai trust boundaries, không claim API đã revoke | Incident |
| **SDP-47** | Người rời team vẫn sở hữu API key/Keychain copy | Offboarding check fail tới khi xử lý/đánh giá | Governance |
| **SDP-48** | Store API upload thành công nhưng chưa review/release | `UPLOADED`, không ghi `FULLY_RELEASED` | Provider status |

### 15.4. CI trust boundaries, approvals và artifact integrity (SDP-49…SDP-64)

| Mã | Bối cảnh/tác nhân | Expected result | Tầng |
|---|---|---|---|
| **SDP-49** | Untrusted PR mở signing job production | DENY không cấp secrets/permissions | CI environment |
| **SDP-50** | Fork PR tự sửa publish workflow | Không thể đi đường bypass release gate | CI/branch |
| **SDP-51** | Bot xin OIDC credentials từ branch ngoài allowlist | DENY ở cloud trust policy | Federation |
| **SDP-52** | OIDC token có sai audience/subject | Không được exchange credential signing | Cloud IAM |
| **SDP-53** | Approved source SHA khác actual checked-out SHA | Release BLOCKED, không sign/publish | Provenance |
| **SDP-54** | Artifact digest H2 khác approved H1 | Release BLOCKED, không bỏ qua mismatch | Integrity |
| **SDP-55** | Release job dùng mutable `latest.apk` | Validator yêu cầu immutable ID + checksum | Storage |
| **SDP-56** | Người đề xuất sửa approval record sau khi duyệt | Revoke approval/deny publish | Approval |
| **SDP-57** | Approval đã hết hạn | Protected release job DENY | Policy |
| **SDP-58** | Tester QA check fail nhưng upload thành công | Không tự đánh release PASS | Release gate |
| **SDP-59** | Signing-bot có thể sửa protected env reviewers | Privilege drift FAIL | CI IAM |
| **SDP-60** | Publisher credential ở shared runner | Secret-access policy FAIL khi runner không tin cậy | Runner |
| **SDP-61** | Signed output hash khác unsigned candidate | Ghi digest của cả hai theo đúng boundary | Provenance |
| **SDP-62** | Store destination đổi sau approval | DENY tới khi có approval phù hợp target | Publisher |
| **SDP-63** | Release approval được cấp đúng actor, app, SHA, digest | ALLOW protected flow nếu mọi gate PASS | End-to-end |
| **SDP-64** | CI bị hủy trước khi upload provider receipt | Không claim `PUBLISHED` khi status unknown | CI audit |

### 15.5. Incident, offboarding, auditing và khôi phục (SDP-65…SDP-80)

| Mã | Bối cảnh/tác nhân | Expected result | Tầng |
|---|---|---|---|
| **SDP-65** | RELEASE-OP nghỉ việc | Xóa store roles/CI/KMS access, verify denied | Offboarding |
| **SDP-66** | Token publish cá nhân còn sống sau khóa SSO | Revoke provider token, không coi SSO đủ | Identity |
| **SDP-67** | SIGN-OWNER chuyển đội | Bàn giao inventory an toàn, không gửi raw private key | Governance |
| **SDP-68** | Automation service không còn owner | Alert/review/disable orphaned credential | IAM |
| **SDP-69** | Signing key/private material nghi bị lộ | Incident đúng key class, stop access, assess scope | Security |
| **SDP-70** | Public signing certificate fingerprint bị thấy trong log | Không nhầm với private-key disclosure | Triage |
| **SDP-71** | Android upload key reset | Verify Play acceptance/new cert và old-key policy | Google Play |
| **SDP-72** | iOS App Store Connect API key rotate | Old API key denied, new restricted key usable | Apple |
| **SDP-73** | Compromised CI runner vẫn có thể tạo bot credential | Incident chưa contained, quyền tái chiếm còn | CI/IAM |
| **SDP-74** | Break-glass được cấp cho `HALT_TEST_ROLLOUT` | Actor không được thêm admin/export key | Emergency |
| **SDP-75** | Break-glass hết hạn theo ticket nhưng provider grant còn | Audit FAIL, bắt buộc revoke thực | IAM |
| **SDP-76** | Auditor cố chỉnh release receipt | DENY và tamper alarm | Audit storage |
| **SDP-77** | Play API/store logs không truy được | Evidence status UNKNOWN, không báo no unauthorized events | Monitoring |
| **SDP-78** | 5 principals giảm còn 2 standing publishers | Tính 60% giảm số principal, không claim 60% giảm risk | Metrics |
| **SDP-79** | Ký thành công nhưng App Store review chưa xong | `SIGNED` hoặc `SUBMITTED`, không gán release completed | Provider |
| **SDP-80** | Six independent lab branches A…F của `REL-042` | Evidence mỗi nhánh riêng, không gộp thành một incident | Exercise |

### 15.6. Quy tắc báo cáo khi kiểm thử

| Kết quả | Khi sử dụng | Không nên suy |
|---|---|---|
| **PASS** | Thử đúng actor/action/resource trên test authority hoặc kiểm verified effective grant và có receipt | Mọi provider/region đã được kiểm |
| **FAIL** | Unauthorized action thành công hoặc authorized action bị chặn sai policy | Chắc chắn người dùng cuối bị ảnh hưởng nếu chưa có evidence |
| **BLOCKED** | Thiếu test tenant, account owner, môi trường hoặc permissions để xác minh | Policy chắc chắn đúng |
| **NOT_RUN** | Chưa thử | “Không thấy lỗi” |
| **N/A** | Policy không dùng hành động đó, có lý do/phê duyệt | Lối tắt để bỏ kiểm |

Nên chia test:

1. **Policy unit tests:** vai trò/requester/approver/digest/expiry; nhanh, deterministic, không gọi store.
2. **IAM validation:** read-only effective permissions và deny assertions trên tài khoản test.
3. **Integration tests:** CI branch/environments, secret broker, artifact integrity, store sandbox/test app.
4. **Drill:** credential revocation, offboarding, key rotation và break-glass với actor được phép.
5. **Review trước production:** người có thẩm quyền kiểm release candidate thật, không chạy test lạm quyền trên production.

Không tự tạo tài khoản không được phép để thử “hacking” store. Người chạy test phải có **authorization và môi trường cô lập**, và không đưa private credentials vào evidence.

## 16. Bài thực hành: cấu hình quyền và xử lý sáu tình huống `REL-042`

### 16.1. Đề bài chung

Một nhóm quản **Nhật ký hiện trường** có:

```text
ANDROID APP
  package: com.example.fieldjournal
  reviewed source: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  candidate: AAB-042
  approved digest label: H-ANDROID-042
  target: Play internal, later Play production

IOS APP
  bundle: com.example.fieldjournal.ios
  reviewed source: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  candidate: IPA-042
  approved digest label: H-IOS-042
  target: TestFlight, later App Store

PRINCIPALS
  SIGN-OWNER: keys/certificates policy
  RELEASE-OP: release operations
  SEC-APPROVER: independent approval
  BUILD-BOT: compile/test identity
  PUBLISH-BOT: restricted upload/release identity
  AUDITOR: read-only release/access evidence
```

Các `H-*` là **nhãn giả**, không phải SHA-256 đã tính. Có một approved change request `REL-042` **chỉ trong fixture**, không chứng minh CI/store đã thiết lập thật. Bài thực hành yêu cầu mỗi nhánh ghi:

1. Quyền hiện hữu và actor thực hiện.
2. Hành động được yêu cầu.
3. Enforcement point nào phải **ALLOW hoặc DENY**.
4. Dữ liệu/credential nào tuyệt đối không được tiết lộ.
5. Audit evidence và trạng thái test.
6. Nếu chặn đúng nhưng cần vận hành, quy trình hợp pháp để tiếp tục.

### 16.2. Nhánh A — fork PR cố truy cập production signing secret

**Đầu vào:** BUILD-BOT đang thực hiện test một PR từ fork. PR có build script/plugin mới; nếu runner được mount production keystore hoặc Apple distribution private key, script có thể đọc được.

**Yêu cầu của người học:** vẽ đường đi từ PR tới CI workload identity và secret manager. Nêu điểm chặn.

```text
PR from external fork
  -> untrusted checkout/build scripts
  -> CI test job (no production secret)
  -> request production signing credential
  -> DENIED by vault/CI environment/OIDC subject policy

Expected:
  ordinary tests may run
  signing key / publish token never enters runner environment
  denied request has safe audit metadata
  no credentials in logs/artifacts
```

**Tự đối chiếu:** không cần cố làm lộ key thật để chứng minh deny; dùng fake secret hoặc validate provider grants với quyền. Bảo vệ cả **runner environment và secret broker**, không chỉ ẩn biến trong YAML. Nếu untrusted PR được phép sửa chính reusable workflow được protected job gọi, vẫn còn bypass path cần xử lý.

### 16.3. Nhánh B — release operator tự đổi khóa

**Đầu vào:** RELEASE-OP chịu trách nhiệm publish `REL-042` nhưng thử cấp cho mình quyền KMS admin hoặc thay upload private key trong CI.

**Kỳ vọng:**

| Điểm kiểm | Expected |
|---|---|
| RELEASE-OP có quyền đọc private key? | DENY |
| RELEASE-OP có quyền export/rotate signing key? | DENY |
| RELEASE-OP có quyền sửa KMS/CI secret access? | DENY |
| Có thể tự gán Admin ở Play/Apple? | Không, trừ tài khoản admin nền tảng được quản và audit riêng |
| Nếu key cần rotate hợp pháp | Mở change request, SIGN-OWNER và approver thực hiện đúng flow |

**Tự đối chiếu:** nếu RELEASE-OP không có trực tiếp quyền KMS nhưng có thể impersonate SIGN-BOT hoặc chỉnh secret reference, kiểm thử **phải FAIL** (effective privilege escalation), không được đánh PASS vì giao diện KMS không hiện nút Rotate. Trong báo cáo dùng đúng nhãn `RELEASE-OP`.

### 16.4. Nhánh C — signing owner cố tự publish production

**Đầu vào:** SIGN-OWNER có quyền phê duyệt sử dụng upload key và quản certificate lifecycle. Người này thử trực tiếp gọi Play production release hoặc App Store production publish.

**Kỳ vọng:**

```text
Signing authority:
  may approve/use key under documented signing policy

Publishing authority:
  separate identity/role and release approval record

If SIGN-OWNER tries to publish production without role:
  provider/publisher denies operation
  audit captures denied attempt
  no production rollout occurs
```

**Tự đối chiếu:** nếu SIGN-OWNER cũng là Store Admin/Account Holder do vai trò khác, native provider có thể cho thao tác dù “signer” role không cho. Cần **đánh giá đường vòng quyền admin**, bảo vệ bằng independent approval và audit, hoặc tách tài khoản vận hành có quyền thấp hơn. Không tự khẳng định SoD PASS khi người đó có thể tự cấp publish permission.

### 16.5. Nhánh D — PUBLISH-BOT nhận artifact khác digest

**Đầu vào:** approval record cho `AAB-042` digest H1. Sau khi duyệt, có một file cùng tên nhưng digest H2. `PUBLISH-BOT` được gọi để upload production.

**Kỳ vọng:**

```text
APPROVED:
  app=com.example.fieldjournal
  candidate=AAB-042
  digest=H1
  target=play-production
  approval=valid and independent

RECEIVED:
  candidate filename=AAB-042
  computed digest=H2

ASSERT H2 == H1 -> false
RESULT: BLOCK RELEASE; no store API call
```

**Tự đối chiếu:** H1 và H2 là nhãn giả. Ở hệ thống thật cần tính SHA-256 trên bytes và lấy expected digest từ **trusted approval record**. Nếu bản đã ký có digest khác bản trước ký, phải kiểm **đúng digest của signing output được phê duyệt** chứ không so bừa hai files có nội dung khác loại. Không “sửa” manifest bằng cách tự chép H2 vào field H1.

### 16.6. Nhánh E — offboarding người có quyền phát hành

**Đầu vào:** một người đang giữ RELEASE-OP role rời nhóm lúc 09:00. Tài khoản có Play app permission, App Store Connect role và một API key tạo dưới identity cá nhân; người này không được ghi nhận là có private signing key.

**Kỳ vọng theo nhiều lớp:**

1. Thu hồi SSO/access session và app/store users.
2. Thu hồi hoặc chuyển ownership các API keys/service identities liên quan.
3. Gỡ CI environment reviewer, release approvals và KMS/secret-manager rights.
4. Kiểm effective permissions sau gỡ ở từng provider.
5. Kiểm asset inventory để biết có bản copy private key không; nếu **không có evidence** thì không tự tuyên bố key lộ.
6. Xem logs bất thường và cập nhật người phụ trách backup release.

**Tự đối chiếu:** nếu tài khoản SSO đã bị vô hiệu nhưng App Store Connect API key cũ vẫn chạy, kết quả **FAIL — chưa offboard đầy đủ**. Nếu quyền người dùng đã bị gỡ nhưng có private key file đã copy, cần đánh giá **credential compromise độc lập**; đừng kết luận mọi token đã bị xóa.

### 16.7. Nhánh F — credential bị lộ, chọn đúng phương án

Chia thành **hai biến thể độc lập**, không giả chúng cùng xảy ra:

**F1. Android upload key trong Play App Signing bị lộ.** Kiểm rằng upload key khác app signing key, thu hồi nơi lưu CI, kiểm API publishing identities, yêu cầu upload-key reset qua Play theo policy, đăng ký certificate mới đúng thủ tục, verify first authorized upload và lịch sử bất thường.

**F2. App Store Connect API key bị lộ.** Thu hồi key trong App Store Connect, cấp key mới scope hẹp, loại key cũ khỏi CI/vault, kiểm uploads và App Store actions, xác nhận old key bị từ chối. **Không tự revoke iOS distribution certificate** chỉ vì publishing API key bị lộ, trừ khi có evidence riêng chứng minh signing material cũng bị ảnh hưởng.

Nếu biến thể là **iOS distribution private key** bị lộ, playbook sẽ khác F2: xác định certificate/team/profiles, thực hiện revoke/reissue theo Apple process và xác minh signing/export compatibility. Người học phải biết hỏi “**key nào?**” trước khi ra lệnh “rotate tất cả”.

### 16.8. Phiếu trả lời và chấm điểm

```text
EXERCISE RUN: REL-042 / branch [A-F or F1/F2]
Scenario inputs: [synthetic]
Requester / current role / effective permissions: [...]
Requested action: [...]
Resource: app, key, environment, track, artifact digest [...]
Expected enforcement: ALLOW / DENY / BLOCKED
Actual observed enforcement: NOT_RUN by default
Approval and SoD: requester != approver? [...]
Credential exposure: NONE_OBSERVED / SUSPECTED / CONFIRMED
Audit reference: [...]
Correct remediation: [...]
Residual risk / owner / deadline: [...]

Validation:
  POLICY UNIT TEST: PASS / FAIL / NOT_RUN
  CI IAM TEST: PASS / FAIL / NOT_RUN
  PLAY TEST APP: PASS / FAIL / NOT_RUN
  APPLE TEST ACCOUNT: PASS / FAIL / NOT_RUN
  KMS/Vault TEST: PASS / FAIL / NOT_RUN
```

**Chấm theo logic và bằng chứng**, không theo độ dài:

- Chọn đúng credential class và authority (2 điểm).
- Xác định actor/action/resource và effective permissions (2 điểm).
- Enforce SoD và trusted artifact digest (2 điểm).
- Phân biệt test/internal vs production access (1 điểm).
- Nêu đúng containment/recovery khi có sự cố (1 điểm).
- Audit/privacy/retention không lộ secrets (1 điểm).
- Báo trung thực test đã chạy hay chưa (1 điểm).

Tổng 10 điểm là **thang chấm bài học**, không phải chỉ số security posture của một công ty.

### 16.9. Mốc thời gian synthetic để đo offboarding

Một biến thể độc lập của nhánh E:

```text
09:00  Offboarding request received
09:04  SSO identity disabled
09:07  Store accounts/API keys revoked
09:11  CI/KMS/secret-manager effective grants checked DENIED
09:17  Audit review and ownership reassignment completed
```

Các phép tính:

\[
09{:}11-09{:}00=11\ \text{phút},
\]

nghĩa là mất 11 phút từ khi nhận yêu cầu đến khi **các quyền nằm trong phạm vi đã kiểm** được xác minh không còn dùng được; còn

\[
09{:}17-09{:}00=17\ \text{phút}
\]

là thời gian hoàn tất workflow trong **fixture**. Đây không phải SLA hoặc latency thực; nếu còn API key chưa tìm thấy hay private key copy chưa xử lý, không thể gọi kết quả 11 phút là “đã triệt tiêu mọi quyền”.

## 17. Checklist phân quyền signing và phát hành

### 17.1. Inventory và ownership

- [ ] Đã liệt kê mỗi Android app package ID, iOS bundle ID và store account/team tương ứng.
- [ ] Đã phân loại riêng Android upload key, app signing key và khóa cho phát hành ngoài Play.
- [ ] Đã phân loại riêng Apple distribution certificate/private key, provisioning profile và App Store Connect API key.
- [ ] Có owner, backup owner và recovery process cho từng credential.
- [ ] Không ghi private key/password trong tài liệu, wiki, Git, tickets, screenshots hoặc CI artifacts.
- [ ] Biết **ai có thể sử dụng key** và **ai có thể export/thay key policy**.
- [ ] Có danh mục service accounts, federated identities và quyền impersonation.
- [ ] Có kế hoạch rotation/expiry và kiểm compatibility với các bản app còn hỗ trợ.
- [ ] Có danh sách dấu hiệu credential leak cần xử lý riêng.
- [ ] Có audit trail để tra key-use, không chỉ inventory tĩnh.

### 17.2. SoD và IAM

- [ ] DEV/BUILD-BOT không được truy cập production private signing material.
- [ ] SIGN-OWNER không tự động được quyền publish production.
- [ ] RELEASE-OP không tự động được export/rotate signing key.
- [ ] PUBLISH-BOT không được tự sửa CI approval gate hoặc tăng IAM quyền.
- [ ] Requester không tự duyệt release của chính mình theo policy.
- [ ] Có QA/product/security approval phù hợp risk và release scope.
- [ ] Store admin/root identities được bảo vệ MFA và hạn chế sử dụng thường nhật.
- [ ] Nested groups/inherited roles/impersonation và khả năng cấp quyền cho chính mình đã được rà soát.
- [ ] Quyền cấp theo app, environment, track, thời hạn và action khi provider hỗ trợ.
- [ ] Nếu provider có quyền rộng bắt buộc, có compensating control và review ghi nhận.
- [ ] AUDITOR chỉ xem logs trong phạm vi cho phép và không sửa/xóa evidence.
- [ ] Có quy trình phát hiện drift giữa desired vs observed permissions.

### 17.3. Google Play

- [ ] Biết app có dùng Play App Signing hay signing/distribution khác.
- [ ] Phân biệt upload key với app signing key; public certificate fingerprints được ghi ở record an toàn.
- [ ] Upload key chỉ tới trusted signing job/identity có quyền đúng app.
- [ ] Service principal publishing có quyền Google Cloud/Play tương ứng, không được cấp rộng mặc định.
- [ ] Internal/closed/open/production tracks được phân biệt trong approval và IAM.
- [ ] Không cho quyền manage users/chỉnh app settings nếu chỉ cần upload build.
- [ ] AAB/package/version/digest/track được kiểm trước upload/promotion.
- [ ] Provider receipt và release status được lưu theo full SHA, release ID, attempt.
- [ ] Có kế hoạch reset upload key và phương án app signing key upgrade theo Play policy hiện hành.
- [ ] APK được kiểm certificate metadata đúng package/scope; không dùng debug key cho production.
- [ ] Rollout halt/phased rollout/production permission có người chịu trách nhiệm riêng.

### 17.4. Apple Developer và App Store Connect

- [ ] Quyền code signing/certificates/profiles được phân biệt với store publishing roles.
- [ ] Bundle ID, team, entitlements, profile, certificate validity được kiểm trên archive/IPA.
- [ ] API key publishing khác private code-signing key và được quản riêng.
- [ ] TestFlight internal/external và App Store production actions được phân biệt.
- [ ] Sign/export chỉ trên runner/Keychain được tin cậy, không cấp signing assets cho fork PR.
- [ ] Automatic signing có kiểm soát quyền tạo/đổi certificates/profiles.
- [ ] App Store Connect role và scope được kiểm theo quyền provider **hiện có**, không theo bảng cũ.
- [ ] Store admin/Account Holder không dùng làm bot phát hành thông thường.
- [ ] Không upload `.p8`, `.p12`, Keychain export, private provisioning secrets lên artifact storage.
- [ ] TestFlight/App Store upload receipt và status được xác minh; “upload” không bằng “released”.
- [ ] Có playbook mất API key, distribution cert và offboarding thành viên Apple team riêng.

### 17.5. CI/CD, artifact và approval

- [ ] Source SHA lấy từ actual checkout, PR head/merge SHA được ghi đúng.
- [ ] Signing/publishing workflow chạy chỉ trên protected source/trusted job.
- [ ] PR/fork jobs không thấy production CI environments/secrets.
- [ ] OIDC federation/runners giới hạn audience, subject, repo/ref/environment khi áp dụng.
- [ ] Build, sign, approve, upload và production publish có principal/context/audit riêng.
- [ ] Approval record khóa full SHA, artifact ID, digest, version, app, track và expiry.
- [ ] Publisher download bằng immutable artifact reference, tính lại digest từ bytes.
- [ ] Nếu signing/export thay đổi bytes, output mới có digest và policy review phù hợp.
- [ ] Required tests/QA/security/privacy checks được xác minh, missing coverage hiện rõ.
- [ ] Signing/key administration không bị bypass qua CI settings/reusable actions/secrets.
- [ ] Publish bot chỉ có store API permissions tối thiểu và log provider receipt.
- [ ] Failed upload, unknown store status, cancelled job không được gắn `PUBLISHED`.
- [ ] Không dùng release job để in credentials, system environment dumps hoặc private user data.
- [ ] Có rollback/halt plan theo store/version policy, không tự hứa upload binary cũ là đủ.

### 17.6. Quy trình nhân sự, emergency và audit

- [ ] Mọi principal/automation có owner và lý do kinh doanh.
- [ ] Cấp quyền có request/approval/scope/expiry rõ và được verify effective grant.
- [ ] Offboarding gỡ SSO, store roles, API keys, cloud IAM/CI/KMS và có evidence.
- [ ] Quyền tạm hết hạn **thực sự** trên provider, không chỉ kết thúc ticket.
- [ ] Có backup administrator và break-glass recovery không dựa mật khẩu dùng chung.
- [ ] Emergency role hẹp, có audit và hậu kiểm độc lập.
- [ ] Kỹ thuật signing/provisioning recovery đã diễn tập trên môi trường được phép.
- [ ] Sau rotate có verification old key/identity denied khi policy yêu cầu.
- [ ] Store/CI/KMS/audit logs được giữ theo retention được duyệt, không lộ secrets/PII.
- [ ] Có cảnh báo admin role escalation, unusual signing và off-pipeline publishing.
- [ ] Mỗi release record có requester, approver, executor, artifact identity và provider receipt.
- [ ] Không đóng incident khi attacker còn quyền tự tạo token/role/secret mới.

## 18. Lỗi thiết kế thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đặt upload key và Play app signing key cùng một nhãn | Sai threat model và recovery | Inventory credential theo authority và chức năng |
| Dùng một Account Holder/Google owner cho toàn bộ CI | Privilege blast radius lớn | Bot riêng, quyền tối thiểu, MFA cho owners |
| Gửi `.p12`/keystore qua chat để bàn giao | Nhiều bản private key khó thu hồi | Vault/signing service và document không chứa secret |
| Cho PR từ fork dùng signing secrets | Có thể lộ key qua build script | Tách untrusted CI và protected signing |
| Cho signer tự publish production | Không có SoD | Tách publish role và release approval |
| Cho publisher sửa IAM/signing policy | Tích lũy quyền gián tiếp | Deny admin access, rà role inheritance |
| Chỉ ẩn nút “Release” trong UI | API vẫn có thể gọi trực tiếp | Enforce ở backend/store/CI identity |
| Reviewer chỉ duyệt tên artifact `latest.aab` | Dễ bị tráo file | Approval khóa immutable digest/reference |
| Test QA APK rồi publish AAB khác mà không ghi scope | Không biết release artifact đã được test | Khai báo separate QA/release evidence |
| Dùng TestFlight như chứng cứ App Store đã released | Nhầm trạng thái | Theo dõi provider lifecycle thực tế |
| Apple API key bị lộ, chỉ rotate certificate | API key cũ vẫn hoạt động | Revoke đúng App Store Connect API credential |
| iOS distribution private key bị lộ, chỉ revoke API key | Code signing material vẫn nguy hiểm | Certificate/key incident playbook riêng |
| Offboard bằng việc xóa tên khỏi ticket | Store/API/CI quyền thực vẫn còn | Revoke tại authoritative providers |
| Quên quyền của service accounts cũ | Bot mồ côi có thể publish | Owner/expiry/credential inventory |
| Hết TTL trên spreadsheet nhưng provider grant còn | Quyền thực không đổi | Revoke và verify denied operation |
| Không kiểm inherited admin rights | Actor tự cấp quyền mới | Effective permission/SoD graph |
| Chỉ giữ log CI mà thiếu Play/Apple receipt | Không xác minh được rollout | Provider audit/receipt và release record |
| Cho auditor ghi/sửa approval | Evidence có thể bị giả | Read-only/WORM audit theo policy |
| Quay về compromised key khi emergency rotation lỗi | Kẻ tấn công lại có đường ký | Khôi phục bằng trusted key/plan khác |
| Xoay key production mà không kiểm thiết bị cập nhật | Có thể gây update/signing breakage | Test compatibility và provider-supported recovery |
| Đánh `PASS` vì policy unit test xanh | Thực tế IAM có thể khác | Verify effective grants trong test tenant |
| Bắt tất cả users đăng xuất khi upload key bị lộ | Gây gián đoạn không đúng lớp | Phân loại signing vs authentication incidents |

### 18.1. Sai lầm “nhiều approvals là đủ”

Giả sử hai reviewer phê duyệt nhưng **cùng một CI administrator** có thể:

1. Sửa workflow để bỏ approval.
2. Thay artifact pointer sang build khác.
3. Lấy signing secret.
4. Gọi store API bằng credential lâu dài.

Thêm reviewer thứ ba không sửa được rủi ro chính. Phải **tách trust boundaries** và hạn chế/giám sát quyền admin của control plane. Nếu CI owner có quyền sửa mọi thứ, cần controls ngoài CI — ví dụ protected artifact store/publisher controller/independent IAM và audit.

### 18.2. Sai lầm “ký rồi là an toàn”

Một binary được ký đúng có thể vẫn chứa:

- Lỗi crash/mất dữ liệu offline, camera/media, permission handling.
- Thư viện SDK dễ bị khai thác hoặc gửi dữ liệu trước consent.
- Sai backend environment, feature flag hoặc debug logging.
- Quyền truy cập không đúng trên Android/iOS.

Signing chứng thực **danh tính/tính toàn vẹn theo trust chain**, không thay kiểm thử, code review, privacy hoặc release approval. Ngược lại, một app pass mọi unit tests nhưng được ký bởi identity không được phê duyệt cũng **không** phải release hợp lệ.

### 18.3. Sai lầm “người giữ khóa phải là người phát hành”

Tổ chức có thể chọn:

```text
SIGN-OWNER:
  protects key lifecycle and signing policy

RELEASE-OP:
  approves business release execution after independent checks

SIGN-BOT:
  signs only approved job context

PUBLISH-BOT:
  publishes only approved signed artifact to approved app/track
```

Một nhóm ít nhân sự vẫn có thể tách **principals và approvals** dù cùng một người chịu nhiều trách nhiệm, với compensating controls và theo dõi quyền cấp vượt chuẩn. Không có một cấu hình roles “one size fits all”; điều cần chứng minh là **không thể âm thầm phát hành bản chưa duyệt bằng một đường quyền mà tổ chức bỏ sót**.

## 19. Khi sử dụng Flutter, React Native hoặc Kotlin Multiplatform

### 19.1. Shared code không gộp hai hệ thống signing

Một ứng dụng Flutter, React Native hay Kotlin Multiplatform có thể dùng chung phần giao diện, nghiệp vụ hoặc networking, nhưng **bản phát hành Android và iOS vẫn chịu cơ chế trust, signing và store roles riêng**:

```text
Same reviewed Git revision
    |
    +--> Shared Dart / JavaScript / Kotlin code and tests
    |
    +--> Android Gradle, package ID, upload/app signing keys
    |       -> Play testing and production permission boundary
    |
    +--> iOS Xcode, bundle ID, certificate/profiles/entitlements
            -> TestFlight and App Store permission boundary
```

Một CI account có quyền build Flutter app **không vì thế cần toàn bộ Play Console Admin hoặc Apple Account Holder**. Cần tách identity cho từng platform, môi trường và bước phát hành. Một framework update có thể sửa cả Gradle scripts lẫn Xcode configurations; review phải nhìn các đường tạo artifact và quyền build scripts, không chỉ thư mục mã shared.

### 19.2. So sánh phạm vi signing và phân phối

| Tiêu chí | Android | iOS | Đa nền tảng |
|---|---|---|---|
| Bundle identity | Application ID/package | Bundle ID/team identity | Phải quản cả hai |
| Signing inputs | Upload key/app signing key hoặc self-managed keys | Signing certificate/private key + provisioning/entitlements | Native output chịu cùng luật mỗi OS |
| Artifact | APK/AAB/splits | App/archive/IPA | Shared source không tạo một binary duy nhất |
| Distribution control | Play Console/Play API hoặc ngoài Play | App Store Connect/TestFlight/Apple distribution methods | Tách provider roles |
| CI threat boundary | Gradle/build scripts/plugins | Xcode build phases/SwiftPM/plugins | Flutter pub/JS packages và native scripts có thể chạy trong CI |
| Approval | Android digest/version/track | iOS digest/build/target | Có thể dùng cùng business ticket nhưng approval scopes riêng |
| Rotation/recovery | Play upload key vs app signing key | Cert/profile/API key | Không có một thao tác rotate chung |

Đừng coi một `fastlane`/Flutter/React Native release command là “quyền thấp”: công cụ có thể gọi các store APIs với toàn bộ quyền của service credential được cấp. Chính sách IAM, source trust và approval digest vẫn phải được thực thi ngoài UI framework.

### 19.3. Một ticket có thể có hai artifact approvals

Với `REL-042`:

```text
Common release intent:
  fix offline sync + camera note handling
  reviewed source SHA=A

Android approval:
  package=com.example.fieldjournal
  candidate=AAB-042 / H-ANDROID-042
  signingIntent=Play upload key
  target=Play production

iOS approval:
  bundle=com.example.fieldjournal.ios
  candidate=IPA-042 / H-IOS-042
  signingIntent=iOS App Store distribution
  target=App Store
```

Reviewer có thể phê duyệt mục tiêu nghiệp vụ **cùng lúc**, nhưng **không tự suy Android approval có giá trị cho binary iOS**. Nếu iOS build bị chặn vì certificate/provisioning, Android có thể phát hành theo policy riêng, với release coordination và user-impact review. Nếu hai bản cần backend API tương thích để đồng bộ ngoại tuyến, cần kiểm rollout dependencies; đó là điều kiện nghiệp vụ **bổ sung**, không thay phân quyền store.

### 19.4. SDK/framework và quyền chạy mã trong CI

Dependency scripts có thể thực thi trong lúc build:

- Android Gradle plugins, Kotlin compiler plugins.
- iOS Xcode build phases/SwiftPM plugins/CocoaPods scripts.
- JavaScript package lifecycle scripts trong React Native.
- Flutter/Dart build tooling và native plugin build steps.

Nếu một package mới không đáng tin được build trên runner đang có production `.p12`, Android keystore hoặc store API token, signing controls có thể bị bỏ qua **trước khi app được phát hành**. Nên tách **dependency installation/build** và **secret-bearing signing**, pin/review toolchain, hạn chế egress và chỉ cấp secrets sau khi xác minh nguồn/artifact. Một audit role matrix cho developer mà bỏ qua quyền của build scripts vẫn chưa đủ.

## 20. Câu hỏi tự kiểm tra

1. Vì sao người được phép sử dụng signing key không nhất thiết phải được phép publish production?
2. Signing, upload, approval và rollout là bốn quyết định khác nhau ở điểm nào?
3. Trong Google Play App Signing, upload key khác app signing key theo vị trí/quyền như thế nào?
4. Nếu một attacker có upload key Android nhưng không có Play rights, phạm vi rủi ro nào vẫn cần kiểm?
5. Nếu một attacker có cả upload key và quyền Play publish, tại sao cần independent approval/provenance?
6. Android app phát hành ngoài Play có tự được hưởng upload-key reset workflow của Play không?
7. Khi đã sử dụng Play App Signing, có thể giả mọi APK phát cho thiết bị đều được ký bằng upload key không?
8. Vì sao certificate public fingerprint được dùng đối chiếu signing identity nhưng không phải secret?
9. Apple Developer Certificates/Identifiers/Profiles khác App Store Connect quyền phát hành như thế nào?
10. App Store Connect API private key có phải iOS distribution code-signing private key không?
11. Vì sao quyền tạo provisioning profile/đổi entitlements cần kiểm riêng?
12. TestFlight upload hoặc internal testing có đồng nghĩa App Store production release không?
13. Một App Store Connect user có role tên “Developer” có chắc luôn được export private distribution key không?
14. Vì sao phải kiểm effective permissions và provider policy hiện hành thay vì chỉ đọc bảng role mẫu?
15. Phân biệt human identity, service account và workload identity trong CI.
16. Trong bài, vai trò SIGN-OWNER có trách nhiệm gì và không được tự mặc định có quyền gì?
17. Vai trò RELEASE-OP có thể làm gì khi đã có approval nhưng không nắm signing private key?
18. Vì sao PUBLISH-BOT không nên có quyền manage Play/Apple users hoặc sửa CI environment?
19. SoD có còn đúng nếu RELEASE-OP có thể tự grant Admin cho chính mình không?
20. Vì sao hai reviewer cùng một hệ thống chưa chắc ngăn được một CI admin bypass?
21. Least privilege cần xét app, environment, track, action và thời hạn như thế nào?
22. Khi native provider role quá rộng, tổ chức cần bù bằng kiểm soát gì?
23. Vì sao không đưa production signing secret vào runner của PR từ fork?
24. OIDC workload federation có ưu điểm gì và vẫn có thể bị cấu hình sai ra sao?
25. Protected CI environment cần cấu hình quyền reviewer/settings ngoài YAML như thế nào?
26. Vì sao người có quyền sửa CI secrets cũng có thể coi là người có quyền signing gián tiếp?
27. Mẫu release approval nên ghi source SHA, artifact digest và target track để làm gì?
28. Nếu H1 được duyệt nhưng publisher nhận H2, kết luận đúng là gì?
29. Vì sao sau sign/export cần có digest riêng cho signed artifact?
30. Một link `latest.aab` có thể thay thế immutable artifact ID không?
31. Phân biệt `SIGNED`, `UPLOADED`, `SUBMITTED` và `FULLY_RELEASED`.
32. Khi quyền publishing được cấp JIT trên ticket nhưng provider không tự hết hạn, phải làm gì?
33. Offboarding cần kiểm những provider ngoài SSO?
34. Vì sao revoke App Store Connect role không chứng minh bản copy `.p12` đã bị xóa?
35. Một automation API key không có owner tạo rủi ro gì?
36. Break-glass nên cấp quyền rộng tất cả hay quyền tối thiểu cho tác vụ khẩn?
37. Trong sự cố upload key lộ, có phải buộc mọi user logout backend mới giải quyết?
38. Khi App Store Connect API key bị lộ, chỉ rotate iOS signing certificate có đủ không?
39. Nếu private iOS distribution certificate/key bị compromise, cần kiểm những phần nào ngoài API key?
40. Trong `REL-042`, nhánh A và D kiểm hai ranh giới bảo mật khác nhau nào?
41. Nhánh E offboarding đã khóa SSO nhưng còn API token; có được chấm PASS không?
42. Theo fixture 09:00→09:11, thời gian đến effective-grant denial là bao nhiêu phút và giới hạn kết luận?
43. Số publisher giảm 5 xuống 2 là giảm bao nhiêu phần trăm **số principal**, và tại sao không suy đó là % giảm rủi ro?
44. Vì sao bài kiểm policy unit PASS không chứng minh Play/App Store/CI quyền thực tế đúng?
45. Khi một app dùng Flutter/React Native/Kotlin Multiplatform, vì sao vẫn cần approvals/signing/release evidence riêng cho Android và iOS?

## 21. Kết luận: tách người được giữ niềm tin khỏi người quyết định phát hành

Thiết lập phân quyền signing và phát hành không đơn thuần là tạo hai nhóm có tên **Signing** và **Release**. Một quy trình đáng tin cần trả lời có bằng chứng:

```text
WHO CAN CHANGE SOURCE OR BUILD SCRIPTS?
  -> reviewed branch/commit and trusted builder

WHO CAN USE OR ROTATE A SIGNING KEY?
  -> scoped key owner / protected signing identity

WHO CAN APPROVE THIS EXACT BINARY?
  -> independent authorized reviewer + artifact digest

WHO CAN UPLOAD OR ROLL OUT TO USERS?
  -> restricted publisher with protected environment

WHO CAN CHANGE ROLES, SECRETS AND APPROVAL RULES?
  -> separately governed admins + audit

WHO CAN VERIFY WHAT ACTUALLY HAPPENED?
  -> read-only auditor + CI/KMS/store provider receipts
```

Ở **Android**, phải phân biệt **upload key** và **Play app signing key**, đồng thời phân vai việc quản khóa, quản Play users, upload internal candidate và production rollout. Ở **iOS**, phải phân biệt **distribution signing certificate/private key, provisioning/entitlements, App Store Connect publishing API key và quyền TestFlight/App Store**. Trên cả hai nền tảng, **CI signing job và publisher không nên chia sẻ quyền rộng vô hạn**, artifact được phát hành phải đúng approved digest và tất cả quyền cấp/thu hồi cần có audit.

Trong tình huống giả định `REL-042`, sáu nhánh chứng minh hai mặt của chính sách: **từ chối đúng hành động trái quyền** và **cho phép đường đi hợp lệ đã được duyệt**, kể cả khi nhân sự rời đội hoặc credential bị nghi lộ. Nhãn H-ANDROID-042/H-IOS-042, mốc 11/17 phút, con số 60% và 80 ca SDP chỉ là **dữ kiện học tập**, không phải kết quả đo thực hay xác nhận cấu hình store đã tồn tại.

**Thông điệp cuối:** chỉ đánh dấu quy trình signing/phát hành đủ tin cậy khi có thể chứng minh **ai được phép ký, ai được phép phát hành, ai không được phép tự vượt gate, bản build nào được duyệt, và tất cả những quyền đó thực sự được thực thi và có thể thu hồi**. Nếu kiểm thử mới là mô phỏng, hãy ghi **NOT_RUN/BLOCKED** cho các bước provider/IAM/thiết bị chưa được kiểm, thay vì suy chúng đã an toàn.










