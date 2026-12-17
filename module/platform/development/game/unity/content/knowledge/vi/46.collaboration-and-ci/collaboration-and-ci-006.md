# Quản lý thông tin ký, license và secret trong môi trường tự động với Unity

Một nhóm phát triển trò chơi bằng Unity có pipeline **kiểm tra pull request (PR)**, **build thử nghiệm nội bộ** và **đóng gói phát hành Android/iOS**. Để build chạy tự động, runner có thể cần quyền dùng **Unity Editor**, keystore để ký Android, chứng chỉ/provisioning cho iOS, cùng token truy cập dịch vụ cloud. Nếu tất cả được chép vào repository, ghi thẳng trong build script hoặc chuyển cho mọi job CI, chỉ một log bị chia sẻ hay một PR độc hại cũng có thể làm lộ quyền ký và phát hành game.

Bài thuộc chương **Cộng tác và CI** của **GAME_UNITY** — module phát triển và phát hành trò chơi Unity, tổ chức Scene, GameObject/prefab, lập trình C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là **quản lý quyền và vòng đời credential**, không phải hướng dẫn vượt qua license hoặc lấy thông tin ký của người khác. Ta thiết kế pipeline theo ba mức tin cậy, dùng secret manager, tách bản unsigned/test khỏi bản release, cung cấp mã C# Editor để build Android có kiểm tra đầu vào, viết unit test cho quy tắc phát hành và xác minh bằng một bài thực hành.

Các sản phẩm Unity, Unity Build Automation, Unity Licensing, Apple/Xcode, Google Play và CI provider có thể đổi giao diện, tên biến hay điều kiện quyền sử dụng theo phiên bản. **Tên biến ví dụ trong bài là hợp đồng do nhóm tự đặt**, không mặc định là biến chuẩn của Unity hoặc nhà cung cấp CI. Khi triển khai, đối chiếu tài liệu của đúng **Unity Editor/Hub, OS, build service và gói quyền sử dụng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ký ứng dụng (code signing)**, **license/entitlement cho Unity Editor**, **token dịch vụ** và cấu hình môi trường không bí mật.
2. Xác định tài sản cần bảo vệ, chủ sở hữu, phạm vi quyền, thời gian sống và cách thu hồi.
3. Thiết kế CI theo nguyên tắc **least privilege**, **separation of duties** và **ephemeral credentials/runner** khi có thể.
4. Quản lý Android keystore/alias/password, Apple certificate/private key/provisioning và signing assets theo đúng target.
5. Cấp quyền Unity Editor cho headless build bằng **cơ chế cấp phép hợp lệ của phiên bản đang dùng** mà không nhúng serial hoặc tài khoản cá nhân trong repository.
6. Truyền secret vào bước build qua secret store, **không để lộ trong log, cache, artifact hoặc PR job không đáng tin**.
7. Dùng `BuildPipeline.BuildPlayer` và `PlayerSettings` trong một build script có kiểm tra môi trường/kết quả, không ghi giá trị bí mật ra Console.
8. Kiểm thử chính sách CI, quy trình ký và khôi phục/rotation khi thông tin xác thực bị lộ hoặc hết hạn.

## 2. Bốn nhóm dữ liệu không được đánh đồng

| Loại | Ví dụ | Dùng để làm gì | Có phải secret? |
| --- | --- | --- | --- |
| **Signing identity** | Android upload keystore/private key + alias/password; Apple distribution certificate/private key. | Chứng minh bên phát hành có quyền ký artifact. | **Có, mức ảnh hưởng cao** đối với private key/password. |
| **License/entitlement Unity** | Quyền sử dụng Editor, cơ chế kích hoạt build runner, license file/credential nếu được cung cấp. | Cho Unity Editor chạy hợp lệ trong CI. | Tùy loại; thông tin có khả năng cấp quyền phải **bảo vệ như credential**. |
| **Cloud/service credential** | Token Unity Gaming Services (UGS), CI deploy token, Apple App Store Connect API key, Google Play service-account key. | Truy cập API, tải assets, upload/release, quản trị môi trường. | **Có**, phạm vi quyền có thể rất lớn. |
| **Cấu hình thông thường** | Bundle ID, tên sản phẩm, versionCode, Unity version, build target, API base URL công khai. | Xác định bản build và endpoint/metadata. | **Không mặc định**; vẫn cần review vì có thể chỉ tới môi trường production. |

**Không dùng license Unity thay cho token UGS**, cũng không dùng Android signing key làm credential upload Play Store. Để phân phối Android qua Google Play, **artifact signing** và **quyền gọi Google Play Developer API** là hai lớp riêng. Trên Apple, **certificate/provisioning** để ký app và **App Store Connect API key** dùng cho upload/quản trị cũng không đồng nhất.

### 2.1. Ba câu hỏi kiểm mỗi credential

1. **Ai có quyền đọc và sử dụng?** Người duy trì release/CI được ủy quyền, không phải toàn bộ contributor hoặc mọi fork PR.
2. **Credential có thể làm gì?** Chỉ build/test, ký upload, upload bản beta hay phát hành production? Cần giới hạn đến quyền nhỏ nhất.
3. **Nếu bị lộ hoặc hết hạn, khôi phục thế nào?** Thu hồi/rotation, cập nhật CI, kiểm các artifact đã xuất bản, thông báo tới bên quản trị platform.

Không phải mọi signing key đều có thể được thay bằng một nút **Rotate**. Đặc biệt, cần tuân chính sách của Google Play/App Store và phân biệt khóa ký ứng dụng lâu dài với khóa upload hoặc API token có thể xoay vòng.

## 3. Mô hình rủi ro và phân tầng CI

~~~text
Repository có mã nguồn/Scene/prefab
                  |
          +-------+-------+
          |               |
     PR từ fork       Protected main/tag
          |               |
          v               v
  CI không secret    CI build/test đã review
  test/lint/build    môi trường staging
  không ký release        |
          |               v
          |          Release approval
          |               |
          v               v
  Artifact thử      Release runner cô lập
  không có key      lấy secret theo scope
                          |
                          v
                   Android/iOS signing
                          |
                          v
                   Verify artifact + upload
                          |
                          v
                   Cleanup + audit log
~~~

**Nguồn rủi ro không chỉ là hacker ngoài repo.** Một file workflow hoặc script build được sửa trong PR có thể đọc biến môi trường và gửi secret đi. Một third-party CI action bị chiếm quyền cũng có thể làm vậy. Vì thế, **không chỉ bật mask secret trong log là đủ**: điều cốt lõi là **không cấp quyền vào job chạy mã chưa được tin cậy**.

**Ngay cả Unity license cũng cần xét mức tin cậy của PR runner.** Nếu chạy Editor trên mã PR không đáng tin, mã trong asset/editor assembly có thể thực thi và tiếp cận những gì process/runner đang được cấp. Không đặt license credential có giá trị cao, Unity Hub account token hoặc secrets production trong môi trường PR có thể đọc; dùng cơ chế entitlement/runner cô lập được nhà cung cấp hỗ trợ và policy của tổ chức. Nếu không cô lập được quyền, đừng chạy untrusted Editor code trong cùng môi trường privileged release.

### 3.1. Phân chia theo nguồn sự kiện

| Job | Nguồn kích hoạt | Có signing secrets production? | Nhiệm vụ |
| --- | --- | --- | --- |
| **PR Verify** | PR/fork không đáng tin | **Không** | Kiểm asset metadata, Unit/Editor tests, build thử không ký release nếu license cho phép. |
| **Main CI** | Nhánh bảo vệ sau review | Không hoặc chỉ staging scopes | Chạy tests, xây artifact nội bộ, kiểm chất lượng. |
| **Release candidate** | Tag/branch được xác thực, có approval | Chỉ những key **bắt buộc cho target** | Build và ký RC, kiểm chứng kết quả, phát hành nội bộ. |
| **Production publish** | Approval riêng từ người có thẩm quyền | Upload/deploy token tối thiểu | Đẩy artifact đã xác minh; hạn chế khả năng tự sửa source/binary. |

Nếu hệ CI có **protected environments, required reviewers, branch protection** hoặc protected runners, hãy sử dụng đúng khả năng. Không dựa riêng vào tên job “release” trong YAML để bảo đảm job đó đáng tin.

### 3.2. Least privilege, tách ký và phát hành

Một workflow an toàn hơn khi có thể là:

1. Build runner tạo artifact từ **revision đã được phê duyệt**.
2. Bước ký có quyền đọc signing key nhưng **không** có token thay đổi code hoặc xóa dữ liệu production.
3. Bước upload/publish chỉ có quyền trên **đường phân phối phù hợp**, không tự tạo/chỉnh private key ký.
4. Mỗi bước tạo **audit trail**: ai phê duyệt, commit, target, checksum artifact và kết quả xác minh.

Không có nghĩa mọi Unity build đều hỗ trợ tách ký hoàn toàn khỏi build: **Android và iOS có đặc thù toolchain**; khi phải cấp key ngay trong build, giữ runner cô lập và yêu cầu approval trước khi cấp.

## 4. Bí mật nằm ở đâu trong quá trình build?

Một key có thể lộ ở nhiều nơi hơn file `secrets.yml`:

| Bề mặt | Ví dụ rò rỉ | Biện pháp |
| --- | --- | --- |
| **Git history** | Commit `.keystore`, `.p12`, private key hoặc `.env`. | Ignore, secret scanning, review commit; khi lộ phải rotate/revoke theo chính sách. |
| **Build script/command line** | Đặt password trong `-executeMethod` args, `-password` hoặc echo. | Đọc từ secret manager/env/file được kiểm soát; tránh command-line arguments mang secret. |
| **Log** | `Debug.Log(secret)`, `set -x`, stack trace chứa request headers. | Mask/redact, tắt shell tracing, ghi trạng thái chứ không ghi giá trị. |
| **Artifacts** | Đính kèm keystore/`.p12`/`.mobileprovision`/license file cùng APK. | Chỉ upload sản phẩm đã ký, output báo cáo đã lọc; kiểm danh sách artifact. |
| **Cache** | Cache toàn bộ thư mục `Library`/`HOME` chứa credential hoặc keychain. | Cache theo allowlist, tách user home và secret dir; không cache secret files. |
| **Runner disk** | Temp file còn sau job crash hoặc shell thoát không cleanup. | Ephemeral runner, temp dir private, trap/finally; xóa bí mật khi xong. |
| **CI metadata** | Biến hiện trong UI, workflow logs hoặc debug dump. | Secret scope/approval, hạn chế bật debug, bảo vệ audit records. |
| **Dependency/action** | Third-party action tự đọc toàn bộ env. | Pin bản theo full commit SHA nếu có thể, review action/source và quyền token. |

**Secret masking không phải mã hóa.** CI có thể chỉ che **chính xác chuỗi secret**; nếu giá trị bị encode, cắt nhỏ, đưa vào file hoặc chuyển sang bước khác, hệ mask có thể không nhận ra. Không dùng kết quả “log có dấu ***” làm bằng chứng không thể rò rỉ.

## 5. Android: keystore, upload key, mật khẩu và alias

Một Android release có thể cần:

- **Keystore file** chứa private key.
- **Keystore password** để mở kho.
- **Key alias** chỉ định cặp khóa (alias thường là identifier, **không phải mật khẩu**).
- **Key password** để sử dụng private key.
- **Application ID**, versionCode và cấu hình Android ABI/SDK được team quản lý.

Trong Unity, Android Player Settings có các thông tin thường thấy như **Custom Keystore**, `PlayerSettings.Android.keystoreName`, `keystorePass`, `keyaliasName` và `keyaliasPass`. API và đường thiết lập cụ thể có thể thay đổi theo Unity version; kiểm Editor scripting API tương ứng.

### 5.1. App signing key khác upload key

Nếu sử dụng **Play App Signing**, Google Play có thể quản lý **app signing key** dùng để ký bản phân phối tới người dùng, còn team sử dụng **upload key** để xác thực AAB/APK upload. Đây là hai vai trò khác nhau. Có chính sách **reset upload key** của Google Play theo điều kiện cho phép; **không** suy rằng app signing key lâu dài cũng có thể thay dễ dàng như token CI.

Trước khi lên CI, team cần biết: dự án dùng **upload key hay self-managed app signing**, ai sở hữu bản backup, vị trí lưu dự phòng, quy trình phục hồi và trách nhiệm khi người quản trị rời công ty.

### 5.2. Đóng gói Android đúng cách

| Môi trường | Phương án | Mức tin cậy |
| --- | --- | --- |
| PR/test local | Debug/development signing do toolchain xử lý, không dùng release key. | Không phát hành production. |
| Internal RC | Key/provisioning của kênh nội bộ nếu phù hợp. | Không lẫn với production credentials. |
| Android Release | Release/upload key từ secret store + policy approval. | Chỉ runner/nhân sự được ủy quyền. |

Không lưu `upload.keystore` trong `Assets/StreamingAssets`, `Resources` hoặc cạnh bundle game. Nếu file nằm trong workspace build, phải bảo đảm **không bị import vào nội dung Player**, không được commit và bị dọn sau khi build xong.

### 5.3. Không nhúng secret vào `ProjectSettings.asset`

Một số trường `PlayerSettings` có thể được serialize hoặc bị lưu khi Editor thay đổi settings. Vì vậy trong CI:

1. Dùng **workspace sạch, tạm thời**, không dùng lại bản dự án người phát triển đang chỉnh.
2. Chỉ đặt password/keystore từ môi trường bí mật **ngay trước build**.
3. Không upload lại thư mục `ProjectSettings`/`Library` sau build như một artifact; không tự commit thay đổi đã được CI inject.
4. Xóa giá trị nhạy cảm khỏi bộ nhớ/settings nếu workflow còn dùng Editor, và **hủy workspace/runner** sau khi xong.
5. Kiểm cả file output, logs và cache vì clean code không ngăn credential bị ghi ra đĩa bởi plugin hoặc IDE/toolchain.

Một quy tắc tốt: **source revision không chứa private key**, còn runner release chỉ nhận quyền sử dụng key trong khoảng thời gian cần ký.

## 6. iOS: certificate, private key, provisioning và App Store Connect

Đối với game iOS, build Unity thường xuất **Xcode project**; Xcode tiếp tục archive/export và áp code signing. Các đối tượng quan trọng gồm:

| Thành phần | Vai trò | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Apple Development/Distribution certificate** | Chứng nhận danh tính ký; đi với private key tương ứng. | Certificate công khai không thay được private key; thời hạn/thu hồi phải theo Apple. |
| **Private key + file `.p12`** | Cho phép dùng identity để ký; P12 thường được bảo vệ bằng password. | Nếu lộ P12 và password, người khác có thể dùng signing identity. |
| **Provisioning profile `.mobileprovision`** | Ràng buộc App ID, certificate, entitlements và điều kiện phân phối; dev/ad hoc có thiết bị được phép. | Profile không đúng bundle ID/entitlements có thể làm archive hoặc cài đặt fail. |
| **Apple Team ID / Bundle ID** | Metadata xác định team và ứng dụng. | Không nhất thiết bí mật, nhưng phải nhất quán và được review. |
| **App Store Connect API key `.p8`** | Xác thực một số thao tác API/upload/quản lý trên App Store Connect. | **Secret riêng**, không phải signing certificate hay P12. |
| **Keychain của macOS runner** | Nơi giữ private key để `codesign`/Xcode sử dụng. | Quyền truy cập và cleanup/khóa keychain sau job. |

**P12, provisioning profile và P8 không hoán đổi cho nhau.** Một bản `.ipa` được ký hợp lệ cũng chưa chắc có quyền upload lên App Store Connect; ngược lại token upload không làm Xcode tự có private key phù hợp.

### 6.1. Một quy trình iOS Release có kiểm soát

1. Dùng **macOS runner được ủy quyền** với Xcode, Unity iOS Build Support và toolchain đúng phiên bản.
2. Nhận signing certificate/private key và provisioning profile từ **secret store/managed signing service**; không lấy từ repository hoặc thư mục chia sẻ công khai.
3. Import private key vào **keychain tạm có quyền truy cập hẹp** theo công cụ macOS/Xcode hợp lệ; không in password hoặc identity secrets vào stdout.
4. Xuất Xcode project của Unity, bảo đảm đúng **Bundle ID, Team ID, capabilities/entitlements**, architecture và SDK.
5. Archive/export theo profile/team đã duyệt; thực hiện **xác minh chữ ký/entitlements** trên artifact được tạo.
6. Chỉ bước publish mới được nhận **App Store Connect API credential** nếu cần; không cấp token upload cho PR test.
7. Dọn keychain tạm, profile, file `.p12`/`.p8` từ runner; giữ **audit trail** và artifact đã ký đúng retention policy.

Không nên cung cấp một lệnh `security import -P <password>` chứa password thật trong script có bật shell tracing; command-line arguments và trace có thể xuất hiện ở process/log tùy môi trường. Dùng tooling nhập keychain an toàn của CI provider, secret-file mounts hoặc signing service chuyên dụng đã được kiểm tra. Nếu phải dùng CLI, đánh giá nơi password xuất hiện ở **arguments, logs và debug artifacts**.

### 6.2. Các lỗi cần phân biệt

| Dấu hiệu | Khả năng | Hướng xử lý |
| --- | --- | --- |
| Xcode không thấy signing identity | P12 chưa import, keychain locked, certificate/private key không khớp. | Kiểm identity/keychain bằng công cụ macOS, không mở rộng quyền vô hạn. |
| `No matching provisioning profiles` | Bundle ID/capabilities/team hoặc profile hết hạn/sai kênh. | Kiểm mapping profile với target và entitlements. |
| `Code signing is required` | Archive/export chưa có cấu hình signing phù hợp. | Bổ sung profile/identity cho bước Xcode được duyệt. |
| Build archive được nhưng upload fail | App Store Connect credential/role/version metadata không đúng. | Kiểm API key, vai trò và quyền phân phối — không thay signing key. |
| Chỉ CI fail, máy dev pass | Máy dev có keychain/profile cá nhân mà CI không có. | Cấu hình CI đầy đủ và kiểm quyền, không chép keychain cá nhân. |

Nếu nhà cung cấp CI hỗ trợ **managed signing** (kết nối account và quản lý credentials trong vault), có thể dùng thay import P12 thủ công, nhưng vẫn phải biết **ai cấp quyền, phạm vi và khả năng thu hồi**. Không giả định dịch vụ tự động bảo mật mọi artifact nếu workflow đã cấp quyền publish cho mã không đáng tin.

### 6.3. Desktop cũng có thể cần code signing

Windows/macOS Player có thể cần chữ ký phù hợp để phân phối đáng tin, đặc biệt khi kênh phát hành yêu cầu notarization hoặc chứng chỉ ký code. **Code signing desktop** khác với Unity license và SDK token. Trên một số pipeline, private key có thể nằm trong **HSM/cloud signing service** thay vì file P12 xuất được — đây thường là cơ chế tốt khi cần kiểm soát quyền ký và audit. Phải kiểm quy tắc của certificate issuer/nền tảng, không xuất private key từ HSM chỉ để tiện CI.

## 7. Unity Editor license trong headless CI

Một Unity build tự động cần **Editor hợp lệ**, **modules tương ứng target** và một cách cấp phép/entitlement phù hợp với phiên bản Unity và loại tài khoản/seat của tổ chức. Điều này khác hoàn toàn với quyền ký AAB hay IPA.

### 7.1. Điều kiện trước khi chạy `-batchmode`

- **Unity Editor version khớp project**, target modules đã cài: Android Build Support (SDK/NDK/OpenJDK nếu Unity yêu cầu), iOS Build Support trên macOS, và toolchain khác.
- Runner có **quyền chạy Editor** theo chính sách cấp phép hiện hành của Unity và phương thức được phép cho automation.
- Nếu cần license credential/file, nó được cấp qua **cơ chế hỗ trợ chính thức**, phạm vi tài khoản/organization được kiểm soát và được dọn/return khi mô hình cấp phép yêu cầu.
- Không copy một file license từ máy cá nhân của đồng nghiệp hoặc mượn account chia sẻ trái điều khoản.
- Có **cache chiến lược** cho Unity Library/PackageCache mà không kèm token/Unity Hub credentials và không gây race giữa hai build.
- Có đường điều tra `License activation failed` riêng; không đổi signing keystore để sửa lỗi kích hoạt Unity Editor.

Tùy Unity release và gói license, hình thức kích hoạt có thể là entitlement dựa trên đăng nhập, license file hoặc cơ chế automation/cloud build được nhà cung cấp hỗ trợ. **Không có một cặp lệnh kích hoạt/thu hồi duy nhất áp dụng cho mọi Unity version.** Khi triển khai, tham chiếu **Unity Licensing documentation cho chính phiên bản và loại giấy phép**; kiểm khả năng dùng trên runner không tương tác và giới hạn số lượng seats/build agents.

### 7.2. Luồng cấp license trong CI

~~~text
CI runner nhận job từ protected branch
               |
               v
Kiểm Unity version + build modules
               |
               v
Cấp Editor entitlement/license bằng phương thức được phép
               |
        +------+------+
        |             |
      Failure       Licensed
        |             |
      FAIL job         v
                 Unity -batchmode
                   tests/build
                        |
                        v
                 Lưu build report
                        |
                        v
           Return/deactivate nếu license scheme yêu cầu
                        |
                        v
                Cleanup runner session
~~~

**Không log serial, token đăng nhập, license file, Unity ID password hoặc debug dump chứa chúng**. Một giá trị `UNITY_LICENSE` trong snippet CI có thể là tên secret do dự án đặt; không được hiểu là Unity Editor sẽ tự động đọc đúng biến này trên mọi release. Cần một **license bootstrap step** tương ứng provider thật. Nếu dùng Unity Build Automation, phải kiểm cách dịch vụ được cấp license, secrets và entitlement ở chính môi trường đó.

### 7.3. Phân biệt lỗi license với lỗi build

| Giai đoạn | Lỗi | Suy luận đúng |
| --- | --- | --- |
| Chưa mở Unity | Thiếu binary/editor modules. | Runner setup, Unity version/modules. |
| Khi Unity khởi chạy | License/entitlement chưa hợp lệ. | Unity licensing/organization/seat, không phải Android keystore. |
| Khi compile script | CS compiler error/assembly mismatch. | Mã C#, packages, scripting backend. |
| Khi BuildPlayer | Scene/SDK/Gradle/Xcode hoặc signing failure. | Build/config/signing, không phải “Unity chưa active” nếu Editor đã được cấp phép. |
| Khi upload | Credential cloud store hoặc App Store Connect/Google Play role fail. | Deployment token/role, tách khỏi signing identity. |

Không bỏ qua license error rồi tiếp tục build một artifact “trông như đã thành công”. Release gate phải **fail closed** khi Editor chưa được cấp quyền chạy hợp lệ.

## 8. Token dịch vụ, quyền tài khoản và môi trường

Một game có thể dùng **Unity Gaming Services**, Addressables remote content/CDN, telemetry, asset store nội bộ, Google Play Developer API, App Store Connect hoặc một backend riêng. Mỗi tích hợp cần **credential riêng và quyền riêng**.

| Credential | Phạm vi gợi ý | Ai cần |
| --- | --- | --- |
| UGS/Unity services CI token | Chỉ project/environment/operation cần cho build hoặc deploy. | Job tương ứng, không phải mọi test. |
| CDN upload token | Chỉ bucket/path/environment được phép ghi. | Job upload remote content. |
| Android store publish credential | Chỉ app/track/quyền phát hành thực sự cần. | Publish job đã phê duyệt. |
| Apple App Store Connect API key | Chỉ role/endpoint cần upload hoặc release. | macOS/iOS publish job. |
| Cloud telemetry read key | Read-only hoặc scope cụ thể. | Job báo cáo, không cần quyền admin. |
| Game client public identifier | Project ID/app ID không bí mật. | Có thể nằm trong cấu hình ứng dụng nếu SDK cho phép. |

**Không cấp service-account có quyền quản trị toàn tổ chức chỉ để upload một AAB**, và không nhúng server admin key vào Player Unity. Với key dài hạn, đặt lịch rà soát/rotation; nếu platform hỗ trợ **short-lived identity federation (OIDC, workload identity)** thì ưu tiên tránh phát hành file key tĩnh. Nhưng phải cấu hình trust relationship chặt theo repository/branch/environment; federation cấu hình quá rộng cũng cho kẻ tấn công quyền tương đương key.

### 8.1. Tách staging, production và game client

- **Staging project/environment** có tài nguyên và account test, không chứa dữ liệu người dùng production.
- **Production** chỉ được truy cập từ protected release workflow và nhân sự được phê duyệt.
- **Client build** chỉ có các identifier công khai và token người dùng được phát hành đúng luồng đăng nhập; không bao giờ đóng gói backend admin secret.
- **Không dùng `PlayerPrefs` để giấu token/secret** trong trò chơi: `PlayerPrefs` là nơi lưu tùy chọn ứng dụng, không phải secure credential vault; các khóa server và signing identity tuyệt đối không nằm trong Player.
- Nếu phải dùng cùng một binary cho hai môi trường, endpoint/config chuyển đổi phải được kiểm soát; không cho client thay server-trusted authority chỉ bằng một file cấu hình không bảo vệ.
- Những secrets có cùng tên (ví dụ `API_TOKEN`) nhưng khác môi trường cần scope rõ; ưu tiên tên như `STAGING_CONTENT_WRITE_TOKEN` và `PRODUCTION_CONTENT_WRITE_TOKEN`.

## 9. Lưu secret: nguồn chính, phạm vi và vòng đời

**Secret store** có thể do CI provider quản lý (repository/organization/environment secrets), cloud vault hoặc signing service/HSM. Không tạo cơ chế “mã hóa secret bằng một chuỗi khác cũng nằm trong repo” rồi coi là an toàn.

### 9.1. Sơ đồ trao secret cho build

~~~text
Secret manager (production scope)
      |
      | Chỉ release job được phê duyệt truy cập
      v
Ephemeral runner / restricted environment
      |
      +--> secret input (process env hoặc private file)
      |         |
      |         v
      |    Unity Editor / Gradle / Xcode / upload tool
      |         |
      |         v
      |     Artifact ký, không chứa secret
      |
      +--> cleanup / revoke temporary access
      |
      v
Audit: ai/commit/job, key ID (không phải secret), success/fail
~~~

### 9.2. Dùng biến môi trường có nghĩa gì?

Biến môi trường thuận tiện để truyền secret trong một process tree, nhưng **không phải nơi lưu trữ an toàn tuyệt đối**: process con, công cụ debug, crash dump hoặc job step khác cùng runner có thể đọc tùy quyền. Vì vậy cần:

1. Chỉ gắn secret vào **step cần dùng**, không khai báo job-wide khi mọi step đều kế thừa.
2. Không in cả `env`, không bật `set -x` hoặc log command chứa password.
3. Ưu tiên **file mount có permission hẹp** với binary như keystore/P12 thay vì nhét bytes vào command line.
4. Dọn temp files bằng trap/finally và runner lifecycle; không đưa temp directory vào cache/artifact.
5. Dùng **separate credentials** cho ký, upload, package registry và license.
6. Kiểm quyền **script/action chạy cùng step** vì nó có thể đọc env được cấp.

**Chống rò rỉ quan trọng hơn che log:** ngay cả log mask hoàn hảo cũng không ngăn một script độc hại gửi secret tới mạng. Nguồn mã và workflow dùng trong privileged job phải qua review/approval và có policy chặn workflow tự cấp thêm quyền.

## 10. C#: build Android từ CI mà không hardcode signing password

Ví dụ này đặt mã **`CIAndroidRelease.cs`** trong một thư mục **`Editor`** của Unity Project khi triển khai thực tế. Trong phạm vi bài học, chỉ trình bày code **bên trong Markdown**, không yêu cầu tạo file code mới. Script được gọi bằng `-executeMethod CIAndroidRelease.Build` từ Unity Editor ở `-batchmode`.

### 10.1. Hợp đồng đầu vào của script

| Tên biến (quy ước của dự án mẫu) | Nội dung | Phải có khi ký Android release? |
| --- | --- | --- |
| `UNITY_ANDROID_KEYSTORE_PATH` | Đường dẫn tới file keystore **đã được giải mã vào temp dir riêng**. | Có. |
| `UNITY_ANDROID_KEYSTORE_PASS` | Mật khẩu keystore. | Có. |
| `UNITY_ANDROID_ALIAS_NAME` | Alias của upload/signing key đã duyệt. | Có. |
| `UNITY_ANDROID_ALIAS_PASS` | Mật khẩu sử dụng private key. | Có. |
| `UNITY_EDITOR_BIN` | Đường dẫn Unity Editor trên runner do job quản lý, **không được script dùng để đọc secret**. | Dùng ở shell step. |

**Tên biến trên không phải Unity predefined environment variables.** Chúng được C# script phía dưới đọc qua `Environment.GetEnvironmentVariable`. CI phải có bước thiết lập chúng theo đúng secret manager, còn Unity cần được **license bootstrap** bằng phương án hợp lệ trước khi gọi script.

### 10.2. Editor build method có fail-closed

~~~csharp
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class CIAndroidRelease
{
    private const string OutputPath =
        "Builds/android/ForestRunner.aab";

    public static void Build()
    {
        // Không in giá trị của bất kỳ biến môi trường bí mật.
        string keystorePath =
            RequiredEnvironment("UNITY_ANDROID_KEYSTORE_PATH");
        string keystorePassword =
            RequiredEnvironment("UNITY_ANDROID_KEYSTORE_PASS");
        string aliasName =
            RequiredEnvironment("UNITY_ANDROID_ALIAS_NAME");
        string aliasPassword =
            RequiredEnvironment("UNITY_ANDROID_ALIAS_PASS");

        if (!File.Exists(keystorePath))
        {
            throw new BuildFailedException(
                "Keystore file không tồn tại trên release runner.");
        }

        string[] scenes = EditorBuildSettings.scenes
            .Where(scene => scene.enabled)
            .Select(scene => scene.path)
            .ToArray();

        if (scenes.Length == 0)
            throw new BuildFailedException(
                "Không có Scene nào được đưa vào Player build.");

        Directory.CreateDirectory(
            Path.GetDirectoryName(OutputPath));

        bool oldAppBundle = EditorUserBuildSettings.buildAppBundle;

        try
        {
            // Phải gọi trong Editor process của workspace release.
            PlayerSettings.Android.useCustomKeystore = true;
            PlayerSettings.Android.keystoreName = keystorePath;
            PlayerSettings.Android.keystorePass = keystorePassword;
            PlayerSettings.Android.keyaliasName = aliasName;
            PlayerSettings.Android.keyaliasPass = aliasPassword;

            EditorUserBuildSettings.buildAppBundle = true;

            var options = new BuildPlayerOptions
            {
                scenes = scenes,
                locationPathName = OutputPath,
                target = BuildTarget.Android,
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report == null ||
                report.summary.result != BuildResult.Succeeded ||
                !File.Exists(OutputPath))
            {
                throw new BuildFailedException(
                    "Android release build không thành công.");
            }

            Debug.Log(
                "CI Android build PASS; output: " + OutputPath);
        }
        finally
        {
            // Cleanup ở mức Editor state. Vẫn phải xóa runner/temp files
            // và không upload ProjectSettings sau khi chạy.
            PlayerSettings.Android.keystorePass = string.Empty;
            PlayerSettings.Android.keyaliasPass = string.Empty;
            PlayerSettings.Android.keystoreName = string.Empty;
            PlayerSettings.Android.keyaliasName = string.Empty;
            PlayerSettings.Android.useCustomKeystore = false;
            EditorUserBuildSettings.buildAppBundle = oldAppBundle;
        }
    }

    private static string RequiredEnvironment(string key)
    {
        string value = Environment.GetEnvironmentVariable(key);
        if (string.IsNullOrWhiteSpace(value))
        {
            // Chỉ ghi TÊN biến thiếu, không ghi giá trị.
            throw new BuildFailedException(
                "Release job thiếu input bắt buộc: " + key);
        }

        return value;
    }
}
~~~

### 10.3. Giới hạn và điểm cần kiểm trong project thật

- **Chỉ gọi method này trên release runner cô lập.** Vì script sửa `PlayerSettings` trong Editor process, không chạy như một tiện ích thường xuyên trong workspace của người phát triển; cách cleanup trong `finally` **không chứng minh mọi bản sao trên đĩa/RAM đều đã biến mất**.
- `BuildPipeline.BuildPlayer` có thể trả report lỗi hoặc throw; job phải dùng exit code Unity và kiểm artifact, không chỉ tìm dòng “Build completed” trong log. **Mã mẫu có fail-closed**, không tiếp tục publish khi build lỗi.
- `EditorUserBuildSettings.buildAppBundle = true` phù hợp **Android App Bundle** của ví dụ; nếu kênh nội bộ cần APK, phải có build profile riêng, không sửa tùy tiện artifact extension.
- Phần **versionCode**, scripting backend IL2CPP, target architecture ARM64, package name, scenes, quality/graphics settings và define symbols cần được quản lý qua cấu hình release đã review; **không** tin các giá trị mặc định máy developer.
- Việc build AAB thành công không đủ chứng minh **chữ ký và upload key** hợp lệ với store. Thực hiện bước xác minh chữ ký/metadata độc lập bằng toolchain thích hợp, rồi thử upload vào kênh test được phép.
- Nếu CI cần dùng state Unity Editor sau `finally`, phải đảm bảo plugin khác chưa giữ bản sao password và không ghi các thông tin đó vào `ProjectSettings`/cache. **Runner ephemeral** vẫn là lớp bảo vệ quan trọng.
- Không truyền password qua arguments lệnh Unity như `-keyPass SomeSecret`, không đưa vào assembly defines hoặc file `.rsp` nằm trong source.

### 10.4. Vì sao không đưa nút ký vào game runtime?

`CIAndroidRelease` thuộc **Editor-only assembly**; code ký và tên biến secret không thuộc C# gameplay. Nếu code dùng `UnityEditor` đi vào assembly runtime, Android/iOS build có thể fail và cũng làm sai boundary bảo mật. **Game client không cần biết upload key hay private key** để tải Scene, phát âm thanh hoặc gọi gameplay backend.

## 11. Ví dụ pipeline: protected release trên runner có Unity cài sẵn

Đây là mẫu **minh họa cấu trúc GitHub Actions**, không phải workflow copy-paste chạy ngay: tổ chức phải cấu hình **protected environment `android-production` với required reviewers/branch rules**, chuẩn bị **ephemeral runner Linux có Unity Editor + Android modules được cấp license hợp lệ** và cập nhật đường dẫn Editor. Khóa quyền source + release environment là điều kiện an toàn; **không sử dụng mẫu này cho `pull_request_target` chạy mã fork**.

~~~yaml
name: Android release (illustrative)

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  android-release:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, linux, unity-ephemeral]
    environment: android-production

    steps:
      - name: Checkout approved source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      # Organization-specific step:
      # acquire legitimate Unity Editor entitlement on this runner.
      # Do not echo/license-dump credentials.

      - name: Build Android AAB with restricted signing inputs
        shell: bash
        env:
          UNITY_EDITOR_BIN: /opt/unity/Editor/Unity
          ANDROID_KEYSTORE_B64: ${{ secrets.ANDROID_RELEASE_KEYSTORE_B64 }}
          UNITY_ANDROID_KEYSTORE_PASS: ${{ secrets.ANDROID_RELEASE_KEYSTORE_PASS }}
          UNITY_ANDROID_ALIAS_NAME: ${{ vars.ANDROID_UPLOAD_KEY_ALIAS }}
          UNITY_ANDROID_ALIAS_PASS: ${{ secrets.ANDROID_RELEASE_ALIAS_PASS }}
        run: |
          set -eu
          set +x
          umask 077

          signing_dir="$(mktemp -d)"
          trap 'rm -rf "$signing_dir"' EXIT

          printf '%s' "$ANDROID_KEYSTORE_B64" |
            base64 --decode > "$signing_dir/upload.keystore"

          export UNITY_ANDROID_KEYSTORE_PATH="$signing_dir/upload.keystore"

          "$UNITY_EDITOR_BIN" -batchmode -nographics -quit \
            -projectPath "$GITHUB_WORKSPACE" \
            -buildTarget Android \
            -executeMethod CIAndroidRelease.Build \
            -logFile "$signing_dir/unity.log"

          test -s "Builds/android/ForestRunner.aab"

      # The signed output still requires independent signature,
      # track/version verification and a separately authorized
      # publish step. No keystore or Unity license is uploaded.
~~~

**Thay `actions/checkout@v4` bằng commit SHA đã review/pin trong production** nếu policy bảo mật yêu cầu không dùng mutable tags. Tương tự, review/pin tất cả third-party actions hoặc scripts trước khi cấp secrets. Nhãn runner `unity-ephemeral`, đường dẫn `/opt/unity/Editor/Unity` và secret names chỉ là giả định của ví dụ.

### 11.1. Các giới hạn cố ý của YAML

- YAML trên **chưa có bước cấp Unity license** vì cơ chế phụ thuộc quyền sử dụng/version/provider. Job thực tế phải cung cấp bước hợp lệ **trước build**, không tự chế password hoặc bỏ qua điều khoản license.
- File log Unity được đặt trong temp dir giới hạn quyền và không được tự upload. Trong thực tế cần chiến lược **lưu log chẩn đoán đã lọc/redact trong kho truy cập hạn chế**; mẫu này không giả vờ đã có hệ log an toàn hoàn chỉnh.
- Secret `ANDROID_RELEASE_KEYSTORE_B64` là **bytes keystore được encode Base64**, **không phải mã hóa**. Nó vẫn là private material, phải nằm trong secret store. Không lưu chuỗi Base64 trong repository.
- `set +x` ngăn shell tracing cơ bản, **không ngăn mã trong repo, toolchain hoặc action bị tấn công đọc secret**. Do đó job chỉ chạy source/workflow được review và phải tách khỏi PR untrusted.
- `trap` giúp cleanup khi shell thoát bình thường hoặc báo lỗi; nó không bảo đảm xóa nếu runner bị kill đột ngột. **Ephemeral runner/disk encryption/host cleanup** vẫn cần thiết.
- Chạy trên self-hosted runner có rủi ro **persistence giữa các job** nếu runner không được tái tạo thật sự. Không dùng self-hosted runner dùng chung cho PR không đáng tin rồi tái sử dụng nó cho release chứa signing key.
- `test -s` chỉ xác nhận artifact tồn tại và không rỗng; chưa chứng minh **được ký bằng đúng key, có đúng versionCode và hợp lệ với store**.

### 11.2. Đường kiểm sau build

~~~text
Source đã review + release approval
                |
                v
Unity Editor được cấp license hợp lệ
                |
                v
Keystore từ secret store -> temp dir private
                |
                v
BuildPlayer -> ForestRunner.aab
                |
                v
Verify artifact: checksum, application ID,
version, signing certificate/public fingerprint
                |
                v
Upload lên internal track với credential riêng
                |
                v
Play Console/API xác nhận artifact accepted
                |
                v
Audit + cleanup; không archive private key
~~~

Trong Google Play App Signing, certificate mà người dùng cuối nhận có thể là **app signing certificate** do Play quản lý, không nhất thiết trùng với **upload certificate** của AAB CI. Vì vậy bước xác minh phải biết **đang xác minh chữ ký ở đâu và thuộc giai đoạn nào**, không so hai fingerprint khác vai trò rồi báo lỗi giả.

## 12. CI không nên lưu những gì?

| Thứ | Có lưu trong Git? | Có giữ trong artifact/caches mặc định? |
| --- | --- | --- |
| Build scripts đã review, `asmdef`, Scene list, release version policy | **Có** | Có thể trong source artifact theo nhu cầu. |
| Keystore/P12/P8/private key, password, service-account credential | **Không** | **Không**. |
| Unity licensing secrets/file có thể cấp quyền | **Không** | **Không**. |
| Public certificate/fingerprint hoặc key ID dùng audit | Có thể, nếu không chứa private material | Có thể trong manifest/báo cáo. |
| Signed AAB/IPA hoặc player build | Không thường lưu binary trong Git | Có thể giữ trong **kho phát hành có kiểm soát**, retention/ràng buộc quyền. |
| Editor log đã làm sạch | Không tự commit | Có thể giữ nội bộ, kiểm tránh token/PII. |
| Unity `Library`/package caches | Không commit | Chỉ cache phần an toàn; không chứa license/keychain/secret configs. |

**`.gitignore` không xóa secret đã commit trước đó.** Nếu keystore/token đã vào Git history, thêm ignore là chưa đủ: cần xử lý **revocation/rotation hoặc reset theo khả năng nền tảng**, xem xét history và các bản clone/cache/log đã phát tán. Không phá history một cách tùy tiện nếu chưa đánh giá tác động tới cộng tác; ưu tiên ứng phó sự cố và thông báo người quản lý khóa.

## 13. C#: kiểm logic release gate bằng quy tắc thuần

Một số vấn đề bảo mật không dễ unit test khi phụ thuộc trực tiếp CI provider. Tuy nhiên ta vẫn có thể **định nghĩa chính sách release rõ ràng** và kiểm logic đó bằng NUnit.

Tạo `ReleaseSigningGate.cs` trong một managed assembly đơn giản; không phụ thuộc Unity Editor hay bất kỳ secret nào:

~~~csharp
public enum ReleaseTarget
{
    Android,
    IOS,
    Desktop
}

public readonly struct ReleaseJobContext
{
    public readonly bool TrustedSource;
    public readonly bool ProtectedEnvironment;
    public readonly bool ReviewerApproved;
    public readonly bool EphemeralIsolatedRunner;
    public readonly bool ImmutableRevision;
    public readonly ReleaseTarget Target;

    public ReleaseJobContext(
        bool trustedSource,
        bool protectedEnvironment,
        bool reviewerApproved,
        bool ephemeralIsolatedRunner,
        bool immutableRevision,
        ReleaseTarget target)
    {
        TrustedSource = trustedSource;
        ProtectedEnvironment = protectedEnvironment;
        ReviewerApproved = reviewerApproved;
        EphemeralIsolatedRunner = ephemeralIsolatedRunner;
        ImmutableRevision = immutableRevision;
        Target = target;
    }
}

public static class ReleaseSigningGate
{
    // Đây là "policy as code" của workshop, không phải
    // hệ bảo mật của CI provider hoặc secret vault.
    public static bool CanRequestAndroidSigning(
        ReleaseJobContext context)
    {
        return context.Target == ReleaseTarget.Android &&
               context.TrustedSource &&
               context.ProtectedEnvironment &&
               context.ReviewerApproved &&
               context.EphemeralIsolatedRunner &&
               context.ImmutableRevision;
    }

    public static bool CanPublishAndroidArtifact(
        ReleaseJobContext context,
        bool artifactSignatureVerified,
        bool versionApproved)
    {
        return CanRequestAndroidSigning(context) &&
               artifactSignatureVerified &&
               versionApproved;
    }
}
~~~

**Không cho script trong PR tự gửi `TrustedSource=true` rồi được cấp quyền.** Những giá trị này phải được **CI environment/server-side release policy xác định từ sự kiện, protected ref, approval và runner identity**, không phải một JSON do repository có thể sửa. C# chỉ thể hiện **điều kiện cần** để review và test; cơ chế cấp secret thật phải do hệ CI/vault thực thi bằng quyền ngoài code của PR.

### 13.1. EditMode NUnit cho chính sách ký

Tạo `ReleaseSigningGateTests.cs` trong một EditMode Test Assembly tham chiếu runtime assembly chứa rule:

~~~csharp
using NUnit.Framework;

public sealed class ReleaseSigningGateTests
{
    private static ReleaseJobContext AndroidRelease(
        bool trusted = true,
        bool protectedEnv = true,
        bool approved = true,
        bool isolated = true,
        bool immutable = true)
    {
        return new ReleaseJobContext(
            trusted, protectedEnv, approved, isolated, immutable,
            ReleaseTarget.Android);
    }

    [Test]
    public void ApprovedProtectedAndroidJob_CanRequestSigning()
    {
        Assert.IsTrue(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease()));
    }

    [Test]
    public void UntrustedPullRequest_CannotRequestSigning()
    {
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease(trusted: false)));
    }

    [Test]
    public void MissingApproval_OrUnprotectedEnvironment_Fails()
    {
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease(approved: false)));
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease(protectedEnv: false)));
    }

    [Test]
    public void ReusedRunner_OrMutableRevision_Fails()
    {
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease(isolated: false)));
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(
            AndroidRelease(immutable: false)));
    }

    [Test]
    public void OtherTarget_CannotUseAndroidSigningPath()
    {
        var ios = new ReleaseJobContext(
            true, true, true, true, true, ReleaseTarget.IOS);
        Assert.IsFalse(ReleaseSigningGate.CanRequestAndroidSigning(ios));
    }

    [Test]
    public void Publish_RequiresVerifiedArtifactAndApprovedVersion()
    {
        var context = AndroidRelease();

        Assert.IsFalse(ReleaseSigningGate.CanPublishAndroidArtifact(
            context, artifactSignatureVerified: false,
            versionApproved: true));

        Assert.IsFalse(ReleaseSigningGate.CanPublishAndroidArtifact(
            context, artifactSignatureVerified: true,
            versionApproved: false));

        Assert.IsTrue(ReleaseSigningGate.CanPublishAndroidArtifact(
            context, artifactSignatureVerified: true,
            versionApproved: true));
    }
}
~~~

Các test trên **không ký AAB thật**, không xác minh certificate, cũng không ép CI provider tuân chính sách. Giá trị học được là **định nghĩa và review rõ điều kiện phát hành**, rồi viết integration test cho **protected environment/secret scope** và build Player. Bản sản phẩm không nên dùng class này để thay thế branch protection hoặc server-side policy.

## 14. Phân biệt fail do secret, license và build thực tế

Một pipeline cần báo **đúng giai đoạn lỗi**, không có một thông báo chung “Release failed” rồi đoán secret nào sai.

| Giai đoạn | Triệu chứng | Chẩn đoán ưu tiên | Không nên làm |
| --- | --- | --- | --- |
| **Checkout** | Không lấy được commit hoặc submodule. | SCM permissions/ref/credentials. | Cấp publish token production cho checkout. |
| **Unity bootstrap** | Editor báo thiếu entitlement/license. | Editor version, organization license, runner activation. | Đưa keystore Android vào tham số license. |
| **Script compilation** | C# compile/asmdef error. | Source, packages, define symbols, Unity version. | Tắt bảo mật signing để thử. |
| **Android signing setup** | Keystore file không tồn tại, alias/password sai. | Secret scope, file mount, keystore metadata. | In password hoặc base64 secret vào log. |
| **Android Gradle** | Fail minSdk/dependency/NDK/packaging. | Android toolchain/modules/dependencies. | Đổi signing password khi Gradle báo thiếu class. |
| **iOS Xcode signing** | Không thấy signing identity/profile. | P12/private key, keychain, provisioning, entitlements. | Cấp App Store Connect admin key để bù P12. |
| **Artifact verification** | Signature/fingerprint, Bundle ID/version sai. | Build profile, upload certificate, version policy. | Vẫn upload vì file AAB tồn tại. |
| **Store upload** | 401/403, track/version policy fail. | Store API role/token và artifact metadata. | Tạo key ký mới khi vấn đề là publish API. |
| **Test Player** | Runtime crash/asset missing/native plugin ABI lỗi. | Player logs, smoke/functional tests. | Đánh dấu PASS chỉ vì upload accepted. |

**Không tiết lộ credential để debug.** Chỉ cần ghi **tên biến thiếu**, loại credential, ID/fingerprint công khai của certificate nếu chính sách cho phép, status code và bước build. Nếu một lỗi cần kiểm secret thực, dùng công cụ quản trị vault được phép để xác minh quyền/lifecycle thay vì chép nội dung vào issue.

### 14.1. Cách kiểm artifact mà không làm lộ private key

Android/Apple có công cụ xem **public signing certificate fingerprint** và chữ ký trên artifact. Fingerprint public phục vụ đối chiếu key ID; **không phải bản sao private key**. Báo cáo ví dụ:

~~~text
Source revision      : 4f2a... (approved release commit)
Unity Editor version : <version from project>
Android package ID   : com.example.forest.runner
Artifact             : ForestRunner.aab
Artifact SHA-256     : <hash of final artifact>
Upload cert SHA-256  : <public certificate fingerprint>
Signing key location : vault / android-production (identifier only)
License bootstrap    : success (no credential included)
Tests                : PASS/FAIL, with evidence
Store upload         : authorized test track
Secrets in artifacts : none verified by packaging scan
~~~

Hash **artifact** được tính sau build/ký để bảo đảm file được upload là file đã kiểm. Không nhầm **SHA-256 artifact** với **SHA-256 public certificate fingerprint** — hai thứ này kiểm những đối tượng khác nhau. Lưu metadata cần thiết và giới hạn thời gian giữ log theo chính sách.

## 15. Rotation, thu hồi và xử lý sự cố lộ secret

**Rotation** là thay credential theo quy trình hợp lệ; **revoke** là vô hiệu hóa quyền cũ. Không phải secret nào cũng xoay được cùng một cách.

| Tình huống | Phương án cần cân nhắc |
| --- | --- |
| Token UGS/CDN bị lộ | Thu hồi/rotate token, xác định phạm vi, kiểm access logs, cập nhật vault và đánh giá dữ liệu bị truy cập. |
| Store API key bị lộ | Thu hồi key, tạo key mới đúng quyền, kiểm hoạt động publish đáng ngờ và notification của platform. |
| Android **upload key** bị lộ | Dùng quy trình reset/recovery được Google Play hỗ trợ nếu có, phối hợp với người quản lý ứng dụng. |
| Android **app signing key** bị lộ | Đánh giá cơ chế quản lý key và chính sách Google Play/thiết bị; không giả định reset upload key giải quyết. |
| Apple P12/private key bị lộ | Thu hồi/thay signing identity theo điều kiện Apple, cập nhật provisioning, keychain, CI và đánh giá tác động bản phát hành. |
| Unity license credential bị lộ | Liên hệ/admin quản lý entitlement, thu hồi hoặc thay thông tin truy cập theo cơ chế Unity cho phép, rà soát seats và audit. |
| CI runner bị chiếm quyền | Dừng jobs, thu hồi **tất cả credentials runner có quyền dùng**, cô lập host, rebuild runner từ image tin cậy và rà artifact. |
| Secret từng được commit vào Git | Thu hồi/rotate trước, xác định fork/history/cache/log bị ảnh hưởng; xử lý history theo quy trình ứng phó sự cố. |

### 15.1. Quy trình ứng phó tối thiểu

~~~text
Phát hiện lộ secret / nghi rò rỉ
                 |
                 v
Khoanh vùng: loại key, thời gian, jobs, nơi có quyền
                 |
                 v
Tạm dừng job/quyền bị ảnh hưởng nếu cần
                 |
                 v
Revoke/rotate/reset theo cơ chế chính thức của platform
                 |
                 v
Kiểm hoạt động trái phép + artifact đã xuất bản
                 |
                 v
Cập nhật vault, workflow, runner và approvals
                 |
                 v
Chạy lại build/test/phát hành từ môi trường tin cậy
                 |
                 v
Ghi incident report + cải thiện kiểm soát
~~~

Với signing identity lâu dài, không tự “revoke ngay cho xong” nếu không hiểu tác động tới khả năng cập nhật app đã phát hành; phối hợp với **platform owner/security/release manager** để giảm thiểu hậu quả và làm đúng quy trình. Với token dịch vụ có thể thu hồi ngay mà không làm mất khả năng ký các phiên bản hiện có, thường cần hành động nhanh hơn.

### 15.2. Sao lưu key nhưng không tạo thêm nguồn rò

Một Android signing/upload keystore hoặc Apple identity có thể cần **backup/recovery plan**. Backup phải được mã hóa/quản lý bởi hệ thống cho phép, tách quyền truy cập và được **thử khôi phục theo quy trình được phê duyệt**. Không gửi backup qua chat/email, không đặt ở ổ dùng chung không kiểm soát và không đưa vào artifact CI vì “tiện cho lần build sau”.

## 16. Giám sát và bảo trì định kỳ

| Công việc | Thời điểm phù hợp | Kết quả cần lưu |
| --- | --- | --- |
| Kiểm scope secrets và quyền repo/environment | Khi thêm người hoặc thay quyền release, và định kỳ. | Danh sách owner, role và lý do cần quyền. |
| Kiểm thời hạn certificate/profile/API key | Trước release milestone và theo lịch nội bộ. | Ngày hết hạn và kế hoạch gia hạn không gây downtime. |
| Kiểm Unity licensing/runner configuration | Khi nâng Unity version, đổi license model/runner image. | Build headless thành công với quyền hợp lệ. |
| Review CI third-party actions và dependencies | Khi cập nhật workflow hoặc có cảnh báo bảo mật. | Commit SHA/phiên bản được duyệt, checksum nếu phù hợp. |
| Chạy secret scanner | Trên commits/PR và định kỳ theo lịch tổ chức. | Phát hiện và xử lý false positive/credential thật. |
| Kiểm output artifact/cache/log | Mỗi thay đổi đáng kể của pipeline. | Không có key, password hoặc licensing material. |
| Thử quy trình revoke/restore trên staging | Khi thay vai trò/quy trình hoặc theo định kỳ có kiểm soát. | Runbook và evidence, không dùng key production vô cớ. |
| Verify chữ ký và upload track | Mỗi candidate phát hành. | Artifact hash, certificate fingerprint, acceptance status. |

Nếu sản phẩm dùng CI mỗi ngày, có thể tự động hóa **kiểm tra ngày hết hạn certificate/token theo metadata an toàn** và gửi nhắc cho chủ sở hữu; không cần cho monitor quyền đọc private key nếu chỉ cần metadata. Không xây một dashboard hiển thị raw credential để đội release “tiện xem”.

## 17. Bài thực hành: phân quyền CI cho ForestRunner

### 17.1. Bối cảnh và dữ kiện

Team phát triển game **ForestRunner** bằng Unity, có ba loại CI jobs:

- **PR Verify:** contributor gửi PR từ nhánh riêng hoặc fork; code trong PR **chưa được review**.
- **Staging Build:** code đã merge vào `main`, dùng để chạy tests và gửi bản Android nội bộ không dùng signing key production.
- **Production Release:** người quản lý phát hành phê duyệt một revision đã review, runner Linux **ephemeral** có Unity Android Build Support và license hợp lệ, build **AAB** rồi chuyển bước upload lên internal track bằng credential phát hành riêng.

Secret store đang giữ những mục sau (chỉ có **tên** và vai trò, không cung cấp giá trị thật):

| ID | Nội dung | Được cấp cho |
| --- | --- | --- |
| **S1** | Android upload keystore được quản lý trong vault. | Android production signing step. |
| **S2** | Keystore password. | Android production signing step. |
| **S3** | Alias password. | Android production signing step. |
| **S4** | Unity Editor entitlement/credential nếu bootstrap yêu cầu. | License bootstrap được ủy quyền. |
| **S5** | Google Play Developer API credential chỉ cho app/track đã duyệt. | Publish step được phê duyệt. |
| **S6** | Apple signing P12/private key cho iOS. | macOS iOS signing job, **không** cho Android. |
| **S7** | App Store Connect API key. | iOS publish job riêng. |

Nhóm còn có các giá trị **không mặc định bí mật**: `ANDROID_UPLOAD_KEY_ALIAS`, `APPLICATION_ID` và versionCode. Mọi credential thực vẫn nằm trong secret manager, không ghi vào bài hoặc source.

Các tình huống cần phân loại:

| Case | Tình huống |
| --- | --- |
| **P1** | PR từ fork sửa `CIAndroidRelease.cs` để in `Environment.GetEnvironmentVariables()` vào Console. |
| **P2** | Code đã merge vào main nhưng chưa có reviewer approval cho production environment. |
| **R1** | Revision được review và cố định, runner ephemeral, environment protected, reviewer đã duyệt, Android keystore/password đủ. |
| **R2** | Unity Editor báo entitlement/license chưa hợp lệ trước khi BuildPlayer chạy. |
| **R3** | AAB đã được tạo nhưng certificate fingerprint không trùng upload certificate được phê duyệt. |
| **R4** | AAB ký đúng nhưng bước upload Play Store trả `403 Forbidden`. |
| **I1** | Nhóm định đưa Apple P12 vào Android runner để “chuẩn bị sẵn cho release sau”. |
| **X1** | Lỡ commit chuỗi Base64 của Android keystore vào Git, sau đó đã thêm `*.keystore` vào `.gitignore`. |

### 17.2. Nhiệm vụ

1. Vẽ lại luồng **PR Verify → Main CI → Approved Release → Publish**; đánh dấu bước nào được phép đọc S1–S7 và bước nào tuyệt đối không.
2. Với P1, giải thích vì sao **mask logs không đủ** nếu untrusted PR thực sự được cấp S1–S3. Đề xuất rule ngăn job nhận secrets.
3. Với P2, xác định kết quả `ReleaseSigningGate.CanRequestAndroidSigning` khi `ReviewerApproved=false` và xem cả chính sách trên CI provider.
4. Với R1, xác minh đầu vào của `CIAndroidRelease.Build`, file temp keystore và output `ForestRunner.aab`; kiểm thứ gì **không được có trong artifact**.
5. Với R2, chọn lớp cần sửa giữa **Unity licensing**, Android signing hay Store token.
6. Với R3, xác định vì sao file AAB tồn tại không đủ để publish; chỉ cách đối chiếu **upload certificate fingerprint** trước khi dùng S5.
7. Với R4, xác định quyền/role của **Play Store publishing credential S5** có thể thiếu và vì sao không nên đổi S1.
8. Với I1, xác định nguyên tắc **least privilege** nào bị vi phạm và việc chạy Android job có cần Apple P12 không.
9. Với X1, lập quy trình ứng phó sau khi secret đã vào **Git history**, phân biệt thêm `.gitignore` với thu hồi/reset key.
10. Chạy `ReleaseSigningGateTests` trong môi trường Unity EditMode, rồi giải thích vì sao cần integration checks của CI/secret manager ngoài Unit Test.

### 17.3. Đáp án tự đối chiếu

| Case | Phân tích và hành động đúng |
| --- | --- |
| **P1** | PR untrusted **không được cấp S1–S7**; đây là phòng thủ gốc. Mask log không chặn mã PR gửi secrets ra ngoài. |
| **P2** | `ReviewerApproved=false` → `CanRequestAndroidSigning=false`; CI protected environment cũng phải enforce, không dựa riêng vào boolean trong code. |
| **R1** | Release job hợp lệ **có thể nhận S1–S3 tại bước ký**, còn S5 chỉ cần cho bước publish; S6/S7 không liên quan Android. Cần verify keystore, AAB, fingerprint, không upload secret. |
| **R2** | Sửa **Unity Editor license/entitlement** ở bootstrap, không đổi Android keystore/Play Store API token. |
| **R3** | Chữ ký không đúng → **No-Go**; kiểm import/certificate, alias, đúng loại upload key, build profile và tính hợp lệ của AAB. |
| **R4** | `403` thường chỉ ra thiếu quyền/scoping ở publishing API hoặc track/app policy; kiểm S5/quyền, không tự tạo signing key mới. |
| **I1** | **Từ chối**; Apple P12 chỉ dành cho iOS signing job được phê duyệt. Cấp thêm secret cho Android runner làm tăng phạm vi rò rỉ. |
| **X1** | `.gitignore` chỉ ngăn commit mới; cần điều tra nơi đã lộ, **reset/thu hồi/rotation theo cơ chế Google Play**, cập nhật vault/runner và xem xét repository history/cache. |

### 17.4. Bài tính ngắn về thời gian sống của secret

Giả sử một release job chạy **14 phút**, trong đó **10 phút đầu** chỉ compile/build thử không cần signing secret, sau đó **2 phút** signing và **2 phút** xác minh/upload. Nếu cấp S1–S3 cho **toàn job**, chúng có thể hiện diện tới **14 phút**. Nếu hệ thống thật sự tách signing thành bước/job biệt lập và chỉ cấp S1–S3 trong **2 phút** ký, thời gian có quyền truy cập trực tiếp giảm từ 14 xuống 2 phút, tức giảm **12 phút**, hay khoảng **85,7%**.

Đây là **ví dụ toán học về cửa sổ cấp quyền**, không phải công thức giảm xác suất tấn công 85,7%. Runner, process hoặc mã độc đã lấy được key có thể giữ bản sao vô hạn nếu không bị thu hồi; cơ chế approval, isolation và vault vẫn quyết định an toàn thật. Nếu secret env được truyền job-wide dù chỉ dùng hai phút, **không có giảm quyền thực chất**.

### 17.5. Mẫu báo cáo sau buổi thực hành

~~~text
Game               : ForestRunner
Unity / CI version : <versions used>
Source revision    : <reviewed immutable revision>
Workflow event     : approved main release
Environment        : android-production, protected
Runner             : ephemeral / isolated
Unity license      : active via legitimate bootstrap (no value shown)
Signing secret     : vault key identifier only
Signing access     : S1-S3 only in authorized step
Artifact           : ForestRunner.aab
Artifact SHA-256   : <computed hash after build>
Certificate        : <public upload cert fingerprint>
Signature verify   : PASS / FAIL / NOT TESTED
Publish permission : S5 for test track only
No secret in logs  : verified with controlled artifact/log scan
Incident blockers  : none / issue IDs
Result             : PASS / FAIL / NOT TESTED
~~~

Trong bài học chưa chạy CI, chưa có key và không có AAB thật: các dòng trên là **mẫu báo cáo**, không phải một kết quả PASS đã được xác nhận.

## 18. Tiêu chí kiểm chứng trên runner thật

Một pipeline Unity an toàn cần nhiều lớp test, không chỉ unit test C#:

| Lớp kiểm | Thử điều gì | Kết quả đạt |
| --- | --- | --- |
| **Policy unit test** | `ReleaseSigningGate` cho P1/P2/R1 và publish eligibility. | Từ chối untrusted/missing approval, chấp nhận đúng điều kiện logic. |
| **Secret scope integration** | PR/fork cố truy cập tên credential nhưng không có quyền. | PR job **không nhận secret** từ CI provider/vault. |
| **License bootstrap** | Unity headless chạy đúng version và quyền sử dụng. | Editor hoạt động hợp lệ; lỗi license làm job FAIL. |
| **Editor build** | Scene, assembly, Gradle, IL2CPP, Android target. | BuildReport thành công và AAB tồn tại. |
| **Artifact signing** | Certificate fingerprint, application ID, version và signature. | Trùng release manifest được duyệt. |
| **Security scan** | Log/cache/artifact/workspace upload có chứa keystore, P12, key, token không? | Không có credential thực trong output được công bố. |
| **Publish authorization** | Token chỉ upload đúng app/track. | Thành công trên kênh thử được duyệt; token thiếu quyền không được mở rộng vô cớ. |
| **Revocation/rotation drill** | Thay credential staging và cập nhật workflow. | Token/key cũ không còn hoạt động theo contract; pipeline dùng key mới đúng. |
| **Runner lifecycle** | Job lỗi hoặc bị hủy giữa signing. | Temp dir/keychain được xử lý và runner không tái sử dụng không an toàn. |
| **Device smoke** | Cài/chạy artifact trên Android/iOS target. | Trò chơi mở Scene, prefab, audio/graphics/SDK hoạt động; không chỉ ký đúng. |

Đừng kiểm tra secret scanning bằng cách **in credential thật ra log rồi mong masking che đi**. Kiểm bằng mô hình thử **giá trị giả/canary được thiết kế có kiểm soát** hoặc công cụ scan trên artifact giới hạn quyền; không tạo thí nghiệm rò rỉ với production key.

## 19. Checklist phát hành an toàn trong GAME_UNITY

- **Phân loại credential:** Android keystore/upload key, Apple P12/provisioning, Unity license và service token có owner/role riêng.
- **Không nhúng vào source/client:** không commit private key/password, không đưa vào StreamingAssets/Resources, không hardcode trong C# runtime hoặc Editor script.
- **PR không có quyền release:** fork/untrusted workflows không được đọc production secrets, bất kể log masking.
- **Protected release:** revision đã review, environment/runner có approval, quyền tối thiểu và audit.
- **License hợp lệ:** Unity Editor được cấp quyền đúng phiên bản và mô hình tổ chức trước khi chạy `-batchmode`.
- **Secret chỉ cấp khi cần:** env/file permissions hẹp, không truyền qua command-line args hoặc debug logs, cleanup trên runner ephemeral.
- **Ký đúng nền tảng:** Android keystore + alias; iOS identity/keychain/provisioning; desktop code signing theo yêu cầu kênh.
- **Tách publish token:** Google Play/App Store Connect token không tự động đi cùng signing job.
- **Fail-closed:** thiếu secret, license sai, build lỗi hoặc signature không khớp phải ngừng trước publish.
- **Verify artifact:** hash, package/bundle ID, version, certificate, file size, smoke trên Player.
- **Không cache key:** kiểm artifact, Console, `Library`, `ProjectSettings`, keychain và log retention.
- **Có incident runbook:** revoke/rotate/reset theo platform, có cách backup/recovery và quy trình kiểm khi nhân sự rời nhóm.
- **Test nhiều lớp:** NUnit rule, CI secret scope, build target, signing verification, store upload và thiết bị thật.

## Ghi nhớ

**Quản lý thông tin ký, license và secret trong CI không chỉ là đặt password vào một biến môi trường.** Hãy tách **quyền chạy Unity Editor**, **quyền ký Android/iOS** và **quyền truy cập dịch vụ/upload**, chỉ cấp theo **protected environment, revision đã review và đúng bước cần dùng**. PR không đáng tin không được nhận secret production; runner release cần cô lập, key nằm trong vault hoặc signing service và không xuất hiện trong source, log, cache hay artifact. Kiểm **BuildReport, chữ ký, certificate fingerprint, quyền upload và Player thực**, rồi chuẩn bị quy trình **backup, rotation và ứng phó sự cố**. Một bản build chỉ được coi là sẵn sàng phát hành khi **cả chất lượng trò chơi lẫn quyền sử dụng, an toàn thông tin ký và chuỗi phát hành đều được xác minh**.
