# Phát hành thử từ Play và xác minh đúng bản đã tải lên

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Phân biệt **AAB được build**, **AAB đã upload**, **release trên testing track đã active**, và **APK/split APK Play cài vào thiết bị**.
2. Chọn Internal testing, Closed testing hoặc Internal app sharing đúng mục đích, xác định tester đủ điều kiện và đường opt-in.
3. Đóng băng application ID, `versionCode`, `versionName`, commit, SHA-256 AAB, build ID và track trong một release manifest.
4. Hiểu **Play App Signing**: upload certificate khác app signing certificate, và Play-generated APK có bytes khác AAB.
5. Tạo release thử trong Play Console, phân biệt draft, review, ready to publish và active.
6. Chứng minh tester đã cài **đúng bản từ Play**, thay vì APK sideload hoặc version của production track.
7. Kiểm trên thiết bị bằng PackageManager/`adb`: package name, versionCode, source build ID, installer/install source và signing certificate.
8. Nhận diện rule **versionCode cao nhất tương thích trong track đủ điều kiện**, track shadowing và sự chậm trễ của cập nhật.
9. Kiểm Android Kotlin/Compose/ViewModel, Room, outbox, WorkManager, deep links và đồng bộ bằng **bản Play-delivered**.
10. Viết checklist, bản ghi bằng chứng, xử lý sự cố và kế hoạch halt/hotfix khi bản thử không đạt.
11. Dùng dữ liệu giả và quyền thử tối thiểu; không upload, phát hành hay dùng dữ liệu thật chỉ để thực hành.
12. Phân biệt hướng dẫn STEP 4 với việc đã thực sự phát hành, tải APK và kiểm định trên thiết bị.

## 1. Bối cảnh: upload thành công chưa chứng minh đúng bản

Dịch vụ **ANDROID_APPLICATION_DEVELOPMENT** xây ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/Flow, lưu trữ bằng Room, hỗ trợ làm việc offline và đồng bộ nền qua WorkManager, kiểm thử trên thiết bị rồi phát hành bằng Google Play.

Ở chương **Phát hành Google Play**, bài học trực tiếp là **“Phát hành thử từ Play và xác minh đúng bản đã tải lên”**.

Một đội phát triển Notebook thấy Play Console nhận file AAB. Tester báo “app vẫn chạy bình thường”. Câu kết luận **“đã thử đúng bản vừa upload”** chưa có bằng chứng, vì tester có thể:

- Đang chạy bản debug/sideload đã cài trước đó.
- Nhận bản production có versionCode cao hơn bản internal test.
- Dùng Google Account khác tài khoản được thêm làm tester.
- Chưa opt in, release còn draft/pending review hoặc managed publishing chưa xuất bản.
- Đã cài đúng versionName nhưng khác commit hoặc flavor.
- Nhận APK do Play xử lý/split và ký lại bằng app signing key nên hash khác AAB local.
- Truy cập backend thật hoặc dữ liệu người dùng thật trong một bản thử không an toàn.

**Đích nghiệm thu:** chứng minh được chuỗi **artifact → Play release → tester eligibility → bản cài trên thiết bị → hành vi ứng dụng**.

## 2. Fixture xuyên suốt: release candidate NOTEBOOK-RC-208

Các định danh và dữ liệu dưới đây **đều giả lập**, không có PRACTICE_CONTEXT được giao và không đại diện một app đang phát hành thực.

| Thành phần | Dữ kiện bài học |
| --- | --- |
| Application ID | `com.example.offlinenotebook` |
| AAB | `notebook-208-release.aab` |
| Internal release ID | `NOTEBOOK-RC-208` |
| Version name | `2.8.0-rc1` |
| Version code | **208** |
| Source commit | `a17c9e4` (minh họa) |
| Build ID | `NOTEBOOK-RC-208-a17c9e4` |
| AAB SHA-256 | `<SHA256_TINH_SAU_KHI_BUILD>` |
| Track mục tiêu | **Internal testing** |
| Play tester | Google Account trong danh sách tester |
| App account A | Tài khoản thử A |
| App account B | Tài khoản thử B |
| Note của A | N01: “Kế hoạch tuần” |
| Note của B | B01: “Ghi chú riêng của B” |
| Local revision khi save | 7 → 8 |
| Outbox | C01, owner A/N01, PENDING |
| API | Test server/fake gateway, **không production** |
| Sau khi giả ACK C01 | Room được commit SYNCED |

**Google Account của Play tester** quyết định ai được phân phối bản thử; **account A/B của Notebook** quyết định ai được đọc dữ liệu nào. Không lấy một loại danh tính thay loại kia.

Khi bài tập nói “xác minh đúng 208”, phải kiểm versionCode, app ID, build ID và đường phân phối, không chỉ `2.8.0-rc1`.

## 3. Bốn tầng chứng minh release được thử đúng

```mermaid
flowchart TD
  CI["CI: AAB + SHA-256 + build manifest"] --> UP["Play nhận AAB versionCode 208"]
  UP --> TRACK["Internal track release Active"]
  TRACK --> USER["Google Account có quyền + đã opt in"]
  USER --> STORE["Tester cài/cập nhật qua Play Store"]
  STORE --> VERIFY["Đối chiếu package/versionCode/build ID/cert"]
  VERIFY --> TEST["Kiểm F01-F16 trên bản Play-delivered"]
  TEST --> G{"Đủ bằng chứng?"}
  G -->|Có| PASS["Ghi nhận kiểm thử đạt"]
  G -->|Không| BLOCK["Dừng, tìm mismatch"]
```

| Điều cần biết | Bằng chứng | Giới hạn |
| --- | --- | --- |
| AAB đúng source | Commit + artifact hash CI | Chưa chứng minh Play đã publish |
| Play nhận đúng version | Console hiển thị app/versionCode 208 | Chưa chứng minh tester nhận |
| Track đã phát hành | Release status active và targeting | Chưa chứng minh cài đúng device |
| Tester đủ điều kiện | Email list/group + opt-in | Chưa chứng minh update đã cài |
| Thiết bị chạy đúng code | VersionCode, build ID, package và signing cert | Chưa chứng minh mọi use case pass |
| Luồng N01 chạy đúng | Assertion UI/Room/outbox/WorkManager | Không suy ra mọi máy đều đúng |

**Không lấy một mảnh bằng chứng làm thay cả chuỗi.** Play Store hiển thị nút “Open” chỉ chứng minh có ứng dụng để mở, không chứng minh version 208 vừa upload đã cài.

## 4. Internal testing, Closed testing và Internal app sharing

| Cơ chế | Mục đích | Phân phối | Điểm phân biệt |
| --- | --- | --- | --- |
| **Internal testing** | QA nhanh với nhóm nhỏ, Play hiện giới hạn khoảng 100 tester | Track thật, tester đủ điều kiện và opt in | Phù hợp kiểm thử bản Play-delivered |
| **Closed testing** | Test có chọn nhóm rộng hơn, phản hồi theo vòng | Track thật, email list/Google Groups | Có thể cần cho quyền production của một số tài khoản |
| **Open testing** | Kiểm thử rộng, có thể hiển thị listing | Track thật theo eligibility | Đừng dùng khi app chưa sẵn cho công khai |
| **Internal app sharing** | Chia sẻ nhanh file AAB/APK thử qua link | Cơ chế riêng, có bước bật trong Play Store | **Không tương đương Internal testing** |
| **Production** | Phân phối cho người dùng chính thức | Release track sản phẩm | Không phải kênh thử an toàn mặc định |

**Internal app sharing** có thể ký lại artifact với **chứng chỉ test riêng**. Nếu mục tiêu là kiểm track, opt-in, review và chữ ký của bản qua Play App Signing, phải thử **Internal testing/Closed testing**, không coi link internal app sharing là bằng chứng thay thế.

### Quy định tài khoản có thể khác

Theo hướng dẫn Play Console hiện hành, **tài khoản cá nhân tạo sau 13/11/2023** có thể phải hoàn thành **Closed testing** với ít nhất **12 tester opt in liên tục trong 14 ngày**, sau đó xin quyền production. Đây **không phải** điều kiện để tạo Internal testing cho mọi tài khoản. Kiểm Dashboard/Production access thực tế vì chính sách/điều kiện có thể cập nhật.

## 5. Chọn tester và kiểm phiên bản có thể được nhận

Trước khi upload:

1. Xác định track thử **Internal** hay **Closed**.
2. Thu đúng Google Account được phép thử; không đồng nhất với login app.
3. Chọn danh sách email/Google Groups và kênh phản hồi.
4. Kiểm `versionCode` trên production, internal, closed/open tracks đã active.
5. Kiểm thiết bị/API/ABI/locale và yêu cầu device compatibility.
6. Ghi rõ người nào sẽ opt in bằng account Play nào.
7. Bảo đảm tester sử dụng **dữ liệu giả**, không cần credentials sản phẩm thật.
8. Nếu đang làm theo thủ tục duyệt phát hành, có người có quyền **review/publish** riêng với người build.

### Quy tắc versionCode và track

Play chọn bản có **versionCode cao nhất**, **tương thích** và thuộc các track mà user đủ điều kiện nhận. Với một tester đủ điều kiện Production và Closed, production có versionCode cao hơn có thể **che bản closed**. Người đang tham gia Internal testing có quy tắc ưu tiên/eligibility riêng; tài liệu Play nêu rằng internal tester không đồng thời đủ điều kiện open/closed testing.

Ví dụ production 210, internal 208, closed 212 **không thể** mặc định kết luận mọi tester sẽ nhận 208 chỉ vì bạn vừa upload nó. Xem Console status như `shadowed`, `superseded`, `partially shadowed`, sau đó kiểm **bản thực sự cài**.

Không hạ versionCode chỉ để “ép cập nhật”: Android không cho update/downgrade theo cách tùy tiện. Khi cần phát hành bản mới, sử dụng versionCode mới hợp lệ và quy trình track được phê duyệt.

## 6. Gắn định danh bất biến cho bản release candidate

Các trường nên được đóng băng:

- **`applicationId`**: package ID của app đã đăng ký.
- **`versionCode`**: số được Play dùng chọn bản nâng cấp.
- **`versionName`**: text hiển thị, có thể bị trùng giữa các build.
- **Source commit**: commit Git thực dùng build.
- **Artifact SHA-256**: hash bytes của **file AAB được upload**.
- **Build ID**: token độc nhất, nhúng vào app để đối chiếu trên máy.
- **Release track**: internal/closed/production được lựa chọn.
- **R8 mapping**: mapping tương ứng đúng artifact nếu minify.
- **Signing certificate fingerprint**: upload certificate vs app signing certificate.

Một release manifest minh họa:

```yaml
releaseId: NOTEBOOK-RC-208
applicationId: com.example.offlinenotebook
versionCode: 208
versionName: 2.8.0-rc1
sourceCommit: a17c9e4
buildId: NOTEBOOK-RC-208-a17c9e4
variant: prodRelease
targetTrack: internal
bundleFile: notebook-208-release.aab
bundleSha256: <VALUE_FROM_CI>
signing:
  uploadedBundle: UPLOAD_CERTIFICATE
  playDeliveredApk: APP_SIGNING_CERTIFICATE
testFixture:
  accountA: A
  noteA: N01
  outboxCommand: C01
releaseStatus: NOT_PUBLISHED
```

Đây chỉ là **mẫu trong Markdown**, không phải file đã tạo. Không tự nhập hash tưởng tượng hoặc đổi `releaseStatus` thành Published nếu chưa có Console evidence.

## 7. Gradle: versionCode và build ID phải nhất quán

Ví dụ **Kotlin DSL** cho application module:

```kotlin
android {
    defaultConfig {
        applicationId = "com.example.offlinenotebook"
        versionCode = 208
        versionName = "2.8.0-rc1"
    }
    buildFeatures {
        buildConfig = true
    }
}
```

Trong project có flavors, **effective applicationId** của `prodRelease` có thể khác `mockDebug` do suffix/variant overrides. Không upload một AAB có `.qa` suffix cho app ID production và không thay app ID đã công bố để giải quyết update mismatch.

### Build ID đưa vào app

Cần màn “Thông tin bản dựng” cho tester:

```text
Package        com.example.offlinenotebook
Version        2.8.0-rc1 (208)
Build ID       NOTEBOOK-RC-208-a17c9e4
Source commit  a17c9e4
Release cohort internal-rc
```

CI nên inject giá trị từ build hiện tại và **fail khi không có thông tin bắt buộc**, không hardcode Build ID rồi quên tăng. Không đưa token, keystore password, API secret, dữ liệu người dùng vào BuildConfig: APK công khai có thể bị phân tích.

## 8. SHA-256 AAB và giới hạn so sánh

Trong CI, lưu SHA-256 của file AAB được chọn để upload. Một lệnh minh họa ở Linux runner:

```bash
sha256sum app/build/outputs/bundle/prodRelease/app-prod-release.aab
```

Trong PowerShell có thể dùng `Get-FileHash -Algorithm SHA256 -LiteralPath <đường-dẫn-AAB>`.

Từ kết quả, lưu hash **của file AAB thật**, checksum cùng git commit/build ID. Nếu quy trình cho phép tải lại **chính AAB gốc**, so SHA bytes với archive. Không giả định Play Console luôn hiển thị cùng loại checksum ở mọi phiên bản UI.

### Đừng so hash AAB upload với base.apk trên thiết bị

Google Play **dùng AAB sinh APK/split APK và ký bằng app signing key**. Do đó:

```text
SHA256(notebook-208-release.aab)
  != SHA256(base.apk downloaded by Play)
```

sẽ là điều bình thường. Hai file **khác định dạng, bytes và chữ ký**. Không suy ra “sai bản” từ phép so sai loại artifact; xác minh bằng versionCode/build ID/Console track, signing identity và chức năng thực.

## 9. Play App Signing: hai vai trò chứng chỉ

| Thành phần | Tác dụng | Kiểm ở đâu |
| --- | --- | --- |
| **Upload key/certificate** | Ký và xác minh AAB được gửi lên Play | Artifact upload, Play Console App integrity |
| **App signing key/certificate** | Play ký APK phân phối tới thiết bị | Play Console App integrity + APK cài |
| Debug/QA key | Ký APK local, không đại diện Play distribution | Dev machine/QA sandbox |
| Internal app sharing test certificate | Có thể dùng cho file tải qua Internal app sharing | Mục Internal app sharing tương ứng |

Nếu `uploadCertSHA256 != installedApkCertSHA256`, đây **có thể là đúng thiết kế**. Với Play App Signing phải so **installed APK** với **app signing certificate** chứ không lấy upload certificate làm kỳ vọng.

Khi có **signing key upgrade/rotation**, cần đối chiếu certificate lineage/version Android theo policy cụ thể; không hardcode giả định chỉ có duy nhất một fingerprint cho mọi thiết bị.

**Không đưa private key hoặc signing password vào test notes, Logcat, Git hay artifact.** Fingerprint public dùng để so sánh không phải private key.

## 10. Kiểm điều kiện trước upload release candidate

- [ ] Đúng package ID trên Play Console và trong `prodRelease`.
- [ ] `versionCode=208` chưa bị dùng, hợp lệ với các track đang có.
- [ ] `versionName`, commit, Build ID và AAB SHA-256 khớp release manifest.
- [ ] AAB ký bằng upload key được quản lý hợp lệ.
- [ ] R8/resource shrinking, Room migration, WorkManager được test trong release-like variant.
- [ ] Target SDK, app content declarations, store listing và Play policy được kiểm theo tài khoản/thời điểm.
- [ ] Test backend/tenant có quyền riêng và dữ liệu **giả**, không production.
- [ ] Tester list và feedback channel đã sẵn sàng.
- [ ] Không có debug credentials/keys hoặc endpoint sai trong final artifact.
- [ ] Release notes ghi rõ scope test, không chứa PII.
- [ ] Artifact/mapping/checksums được lưu an toàn; không trộn bản local và candidate khác.
- [ ] Người upload/duyệt có quyền phù hợp; PR job không có publishing credentials.

Internal testing thường phân phối nhanh hơn một số track nhưng **không bảo đảm tức thì** hoặc luôn miễn review. Các trạng thái app setup/review/managed publishing vẫn cần xác minh trong Console.


## 11. Tạo release thử trên Play Console: upload chưa phải publish

Một quy trình tổng quát trên Play Console (tên nút có thể thay đổi):

1. Đăng nhập Console, **chọn đúng ứng dụng** có package `com.example.offlinenotebook`.
2. Vào **Test and release → Testing → Internal testing**.
3. Mở trang **Releases** của track và chọn **Create new release** hoặc tương đương.
4. Nếu cần, hoàn tất đăng ký **Play App Signing** bằng quyền/khóa phù hợp.
5. Chọn **AAB 208 từ release manifest**, không chọn file `debug` hoặc artifact được build lại sau đó.
6. Chờ Console xử lý và xác minh **versionCode 208**, tên file, versionName/package và cảnh báo.
7. Đặt release name như `NOTEBOOK-RC-208`, ghi release notes dành cho tester.
8. Chọn **Review release / Next**; xem lại AAB, track, targeting, errors và những thay đổi chờ review.
9. Chỉ người được ủy quyền mới thực hiện **Start rollout / Publish / Send for review** theo trạng thái cụ thể.
10. Theo dõi **Publishing overview** và Release details cho đến khi release được **phân phối thật**; lưu thời điểm/trạng thái làm bằng chứng.

**Bấm Save chỉ có thể lưu một bản nháp.** Với Managed publishing, một thay đổi đã được duyệt vẫn có thể ở trạng thái **ready to publish** nhưng chưa live. Link cho tester không đủ chứng minh release đã active.

### Phân biệt các trạng thái

| Trạng thái/điều kiện | Ý nghĩa vận hành | Hành động |
| --- | --- | --- |
| Draft | Release chưa được phân phối | Kiểm thông tin, submit theo quy trình |
| In review / Pending publication | Chưa sẵn cho tester | Theo dõi review/publishing |
| Approved / Ready to publish | Có thể còn chờ thao tác publish | Kiểm Managed publishing |
| Active / Available | Có thể phân phối cho đối tượng đủ điều kiện | Bắt đầu xác minh tester |
| Halted / Superseded | Có thể không còn phục vụ bản đã chọn | Kiểm track/versionCode |

Các nhãn chính xác và thời điểm chuyển trạng thái khác theo app, track và giao diện Play. **Không đoán** rằng sau upload một phút tester sẽ nhận bản mới.

## 12. Thêm tester và quy trình opt-in

Ở trang **Testers** của Internal testing:

1. Thêm **email list** hoặc nhóm được hỗ trợ; nhớ chọn đúng danh sách cho track.
2. Ghi kênh gửi feedback (email/form nội bộ).
3. Lưu thay đổi trong Console.
4. Lấy **link tham gia thử nghiệm (opt-in)** và link tới Play Store của app.
5. Gửi tester hướng dẫn mở link bằng **đúng Google Account đã có quyền**.
6. Tester tham gia/opt in trên trang Play theo hướng dẫn.
7. Tester mở Play Store trên thiết bị cùng account, chờ release sẵn sàng rồi **Install/Update**.
8. Ghi email tester dạng mã nội bộ (ví dụ T01), thời điểm opt-in, thiết bị, app version nhận được; không đăng email thật vào artifact công khai.

Nếu trước khi publish, opt-in link chưa xuất hiện hoặc chưa mở được, hãy kiểm trạng thái app/release. Trong một số kịch bản app chưa public, **không tìm được app bằng ô Search là bình thường**; chia sẻ link trực tiếp là cách phù hợp.

### Tester phải dùng hai tài khoản đúng tầng

- **Google Account Play Store:** nằm trong danh sách được cho phép và đã opt in.
- **Notebook app account:** dùng A/B là tài khoản thử bên trong app.

Không lấy credentials của người dùng production để thực hiện N01/C01. Nếu Console tester đang dùng email đúng mà Play Store trên thiết bị đang chuyển sang Google Account khác, tester có thể **không nhận bản test**.

## 13. Internal testing và Internal app sharing không thay thế nhau

Dễ nhầm vì đều có chữ *internal*:

| Thuộc tính | Internal testing | Internal app sharing |
| --- | --- | --- |
| Quản lý qua testing track | **Có** | Không theo cùng cơ chế release track |
| Tester list/opt-in | Theo track | Theo quyền/link chia sẻ |
| Version precedence với các track | Theo cơ chế Play testing | Không dùng làm bằng chứng track selection |
| Ký APK | Play App Signing theo đường phân phối track | Có thể dùng **test certificate riêng** |
| Thích hợp để xác minh release candidate 208 trên track | **Có** | Chỉ hỗ trợ kiểm build khác loại |
| Thay thế review/publishing và track? | Không | **Không** |

Nếu một tester dùng Internal app sharing rồi báo “cài qua Play”, cần xác định rõ **cơ chế**. Có thể đúng họ tải từ Play Store, nhưng không nhất thiết là APK của release **Internal testing 208**.

Trong nhiệm vụ của bài, kết luận “đã xác minh Play release 208” yêu cầu dùng **track đã tạo** và chứng cứ theo đường đó.

## 14. Play Console: xác minh artifact và release nào đang active

Sau khi release được phát hành, mở **Test and release → Latest releases and bundles** hoặc đường tương đương trong Play Console.

Đối chiếu:

- Tên **ứng dụng/package**.
- Release ID/name `NOTEBOOK-RC-208`.
- **Track Internal testing**.
- **VersionCode 208**, versionName tương ứng.
- Trạng thái phát hành và thời điểm active.
- Có AAB mới, retained/deactivated artifacts nào trong cùng release.
- Warnings như device compatibility, shadowing, policy.
- Nội dung **App bundle / APK details**, modules, supported devices và delivery.
- Mapping/deobfuscation assets nếu đã upload/gắn với version.

### Latest releases vs All app versions

Console có thể hiển thị trang **Latest releases and bundles**, **All app versions** và các tab **Details / Downloads / Delivery**. Người kiểm thử có thể dùng trang này để xem:

1. Metadata của AAB/version 208.
2. APKs mà Play sinh cho các cấu hình thiết bị.
3. Download **device-specific APKs**, nếu Console cho phép.
4. Download **signed universal APK** để đối chiếu chứng chỉ.
5. Các assets/deobfuscation files gắn với đúng version.

Không mặc định mọi tab, tên nút hoặc checksum đều xuất hiện giống nhau trên mọi tài khoản. Lưu bằng chứng thực sự thấy được trong giao diện hiện tại.

### Đối chiếu artifact theo nhiều dấu hiệu

AAB hash CI + versionCode + app ID + release name + build ID là bộ dấu hiệu mạnh hơn chỉ file name. Nếu Play Console có hai artifacts cùng versionName nhưng khác versionCode, chọn đúng **versionCode**.

## 15. Managed publishing và review: “được duyệt” khác “được phục vụ”

Một release có thể:

- Đã upload nhưng vẫn **draft**.
- Đã gửi review nhưng **in review**.
- Đã được xét duyệt nhưng đang **chờ publish** do Managed publishing.
- Đã publish nhưng chỉ **nhóm tester đã opt in** được nhận.
- Đã active nhưng thiết bị không tương thích hoặc tester không đủ điều kiện.
- Bị shadowed bởi version trên track khác.

Vì vậy trước khi yêu cầu tester cài:

```text
Play Console:
  App        com.example.offlinenotebook
  Track      Internal testing
  Release    NOTEBOOK-RC-208
  AAB        versionCode 208
  Status     ACTIVE / AVAILABLE
  Tester T01 in selected tester list
  Opt-in link supplied
```

Đây là **mẫu bằng chứng mong đợi**, không phải xác nhận đã publish ở phiên hiện tại.

**Nếu release chưa active, không xử lý bằng cách build lại tùy tiện.** Đầu tiên xác định đang thiếu bước review, publishing hay quyền track. Mỗi lần build lại AAB có thể tạo hash khác và phải ghi lại provenance.

## 16. Tester cài bản Play-delivered: quy trình sạch và không phá dữ liệu thật

Từ **thiết bị thử có quyền**, không phải thiết bị chứa dữ liệu cá nhân chưa được phép:

1. Xác nhận thiết bị đang dùng Google Account T01 được thêm vào track và đã opt in.
2. Kiểm app đang cài có versionCode bao nhiêu. Nếu có sideload/debug build, ghi lại trước khi quyết định gỡ.
3. Nếu đang cài package khác/ký khác, **chỉ xóa dữ liệu app trên thiết bị QA sandbox** theo kế hoạch; không gỡ trên điện thoại chứa dữ liệu thật.
4. Mở link Play Store của app từ opt-in/trang tester.
5. Chọn **Install** hoặc **Update** khi Play phục vụ bản cho account/thiết bị.
6. Chờ Play báo cài thành công, mở app.
7. Mở màn “Thông tin bản dựng” để ghi `applicationId`, `versionCode=208`, build ID.
8. Dùng `adb` hoặc PackageManager kiểm định thêm installed version, install source và app signing certificate.
9. Thực hiện F01–F16 bên dưới **trên chính bản vừa tải qua Play**, không cài một APK local đè lên giữa chừng.
10. Lưu kết quả và trạng thái Console/thiết bị trong cùng test record.

### Nếu trên máy đã có version cao hơn 208

Không cố `adb install -d` hoặc xóa app user thật để làm kết quả “đúng”. Kiểm nguyên nhân: app đã có production/closed cao hơn, hoặc test track bị che. Chọn một **thiết bị QA sạch** hoặc lập kế hoạch versionCode mới phù hợp.

### Nếu Play Store hiện “Open” chứ không “Update”

Có thể app đã ở bản được chọn, nhưng cũng có thể Play đang phục vụ bản khác hoặc chưa nhận cập nhật. **Đọc installed versionCode** và track eligibility thay vì bấm Open rồi suy luận.

## 17. Xác minh installed identity bằng các tầng bằng chứng

Nên lưu **ít nhất bốn trường**:

| Trường | Dữ liệu kỳ vọng | Công dụng |
| --- | --- | --- |
| Package name | `com.example.offlinenotebook` | Nhận đúng ứng dụng |
| Version code | **208** | Nhận đúng version trong Console |
| Build ID | `NOTEBOOK-RC-208-a17c9e4` | Quy chiếu source/CI artifact |
| Signing certificate | SHA-256 **app signing cert** | Kiểm bản ký theo Play |
| Install source | Thường là Play Store | Bằng chứng hỗ trợ, không quyết định một mình |
| Track entitlement | Internal tester/opt-in | Chứng minh có quyền nhận release |

**Không có một API Android thông thường bảo đảm tuyệt đối installed APK được tải chính từ track Internal**. Install source có thể thiếu/khác do install history, restore hoặc quản lý thiết bị. Cần kết hợp **tài khoản/opt-in/Console/version/certificate/provenance**.

### Độ mạnh của từng bằng chứng

- `versionName="2.8.0-rc1"` yếu nếu nhiều AAB cùng tên.
- `versionCode=208` mạnh hơn nhưng không chứng minh source hash.
- Build ID do CI sinh độc nhất giúp nối app đang chạy với artifact, nhưng chỉ đáng tin nếu pipeline kiểm đúng.
- SHA-256 app signing certificate khớp Console giúp loại nhầm debug/upload key.
- Cài từ Play qua đúng tester account và đối chiếu Release details nâng mức chắc chắn.

## 18. Kiểm bằng ADB mà không sửa ứng dụng

Khi thiết bị QA cho phép kết nối ADB:

```bash
# Liệt kê các APK/splits của package đang cài.
adb shell pm path com.example.offlinenotebook

# Thông tin package; tìm versionCode, versionName,
# signing/installer khi Android xuất các trường đó.
adb shell dumpsys package com.example.offlinenotebook

# Một số Android version có lệnh sau:
adb shell cmd package get-install-source com.example.offlinenotebook
```

**Không phải mọi Android version đều hỗ trợ cùng lệnh/định dạng**. Nếu `cmd package get-install-source` không có, dùng `PackageManager.getInstallSourceInfo()` (Android API 30+) hoặc API cũ theo khả năng tương thích.

### Kiểm versionCode chứ không chỉ tên

Trong output `dumpsys package`, tìm versionCode/versionName gắn với **package đang cài**. Một thiết bị có nhiều user/work profile có thể có trạng thái cài theo user khác nhau, nên xem **đúng Android user/profile của tester**.

### Không sửa bằng sideload sau khi xác minh

Nếu bạn `adb install -r local.apk` sau bước Play Install, bằng chứng “đang chạy bản Play-delivered” đã không còn chắc chắn. Ghi lại thao tác cài và nếu có sideload, **lặp kiểm từ Play**.

## 19. Màn thông tin bản dựng trong ứng dụng Kotlin

Một màn “About build” dùng để tester đọc nhanh metadata. Đây là mã minh họa, giả định CI đã tạo `BuildConfig.BUILD_ID`:

```kotlin
data class InstalledBuildInfo(
    val packageName: String,
    val versionCode: Long,
    val versionName: String,
    val buildId: String
)

fun readBuildInfo(
    context: android.content.Context
): InstalledBuildInfo {
    val pm = context.packageManager
    val name = context.packageName

    val packageInfo =
        if (android.os.Build.VERSION.SDK_INT >= 33) {
            pm.getPackageInfo(
                name,
                android.content.pm.PackageManager
                    .PackageInfoFlags.of(0L)
            )
        } else {
            @Suppress("DEPRECATION")
            pm.getPackageInfo(name, 0)
        }

    return InstalledBuildInfo(
        packageName = name,
        versionCode =
            androidx.core.content.pm.PackageInfoCompat
                .getLongVersionCode(packageInfo),
        versionName = packageInfo.versionName.orEmpty(),
        buildId = BuildConfig.BUILD_ID
    )
}
```

`BuildConfig.BUILD_ID` **không phải field mặc định** của mọi Gradle module; ứng dụng phải khai báo buildConfigField/generated metadata trong build pipeline.

Composable:

```kotlin
@Composable
fun BuildInfoCard(info: InstalledBuildInfo) {
    Column {
        Text("Package: " + info.packageName)
        Text("Version: " + info.versionName)
        Text("Version code: " + info.versionCode)
        Text("Build: " + info.buildId)
    }
}
```

Ví dụ cần các import Compose Material3/Layout tương ứng. Màn này **không hiển thị token, tài khoản, ghi chú hoặc credential**. Các build IDs và commit hashes có thể công khai trong APK; không coi chúng là secret.

## 20. Xác minh install source: chỉ là tín hiệu hỗ trợ

Trên Android API 30+, ứng dụng có thể đọc:

```kotlin
fun installerPackageName(
    context: android.content.Context
): String? {
    val pm = context.packageManager
    val name = context.packageName

    return if (android.os.Build.VERSION.SDK_INT >= 30) {
        pm.getInstallSourceInfo(name)
            .installingPackageName
    } else {
        @Suppress("DEPRECATION")
        pm.getInstallerPackageName(name)
    }
}
```

`com.android.vending` là tên package thường gặp của Google Play Store. Nhưng:

- Không đồng nhất `installingPackageName` với “nguồn tuyệt đối” trong mọi trường hợp.
- Một số thiết bị enterprise/work profile/restore có source đặc biệt hoặc null.
- Install source có thể thay đổi qua các lần cài/khôi phục.
- Một app được cài lại bằng ADB có thể không mang installer như trước.
- Vẫn cần kiểm versionCode, cert, Build ID và quy trình opt-in/Play.

**Đừng coi chỉ có installer=`com.android.vending` là bằng chứng rằng chính AAB 208 đã được chọn**.

## 21. Kiểm chứng chỉ ký Play của APK trên máy

Nếu người test cần đối chiếu signing certificate ở mức code, ví dụ Android API 28+:

```kotlin
fun installedSignerSha256(
    context: android.content.Context
): List<String> {
    require(android.os.Build.VERSION.SDK_INT >= 28)
    val pm = context.packageManager
    val packageName = context.packageName

    val info = if (android.os.Build.VERSION.SDK_INT >= 33) {
        pm.getPackageInfo(
            packageName,
            android.content.pm.PackageManager
                .PackageInfoFlags.of(
                    android.content.pm.PackageManager
                        .GET_SIGNING_CERTIFICATES.toLong()
                )
        )
    } else {
        @Suppress("DEPRECATION")
        pm.getPackageInfo(
            packageName,
            android.content.pm.PackageManager
                .GET_SIGNING_CERTIFICATES
        )
    }

    val signers = requireNotNull(info.signingInfo)
        .apkContentsSigners

    val digest = java.security.MessageDigest
        .getInstance("SHA-256")

    return signers.map { signer ->
        digest.digest(signer.toByteArray())
            .joinToString(":") { byte ->
                "%02X".format(byte.toInt() and 0xFF)
            }
    }
}
```

Đây là ví dụ **đọc signer đang ký APK** và so với fingerprint đã lưu trong mục **App integrity / App signing** của Play Console. API này không tự mô hình hóa đầy đủ **signing certificate history/rotation**; khi app dùng signing upgrade và thiết bị API khác nhau, cần kiểm chính sách Play/Android tương ứng, kể cả signing lineage.

### Cách kiểm với APK được kéo ra từ thiết bị

Nếu được phép sao chép APK từ **thiết bị thử**:

```text
adb shell pm path com.example.offlinenotebook
# Xác định đường base.apk từ output
adb pull <base.apk_path> <qa_artifact_path>
apksigner verify --print-certs <qa_artifact_path>
```

Đường ví dụ phụ thuộc thiết bị, permissions và môi trường. `apksigner` phải là công cụ Android SDK Build Tools tương thích. Với split APKs, có thể có nhiều đường `pm path`; đừng coi base APK riêng là toàn bộ app đã phân phối.

**Không so signer của local AAB upload với signer của installed APK và yêu cầu trùng nhau** nếu upload key khác app signing key.

## 22. Vì sao Play-generated APK không giống file AAB upload?

AAB gồm module code/resource metadata; Play có thể sinh các APK tương thích với thiết bị:

```text
Uploaded:
  notebook-208-release.aab
    base module
    configuration / metadata
    optional features

Installed (ví dụ trên một thiết bị):
  base.apk
  split_config.arm64_v8a.apk
  split_config.xxhdpi.apk
  split_config.vi.apk
  (các feature/asset splits nếu được phân phối)
```

Các split tên thực tế tùy Play/Android, locale, ABI, density và dynamic features, không nhất thiết giống dòng minh họa.

### Ba phép so dễ sai

1. `SHA256(AAB) == SHA256(base.apk)` → **không được kỳ vọng**.
2. `size(AAB) == installed APK total bytes` → **không được kỳ vọng**.
3. `uploadCert == appSigningCert` → **không bắt buộc**.

### Kiểm đúng với Play Console

Trong **Latest releases and bundles → All app versions → Downloads / Delivery**, kiểm APK được tạo cho cấu hình thiết bị, ký bằng app signing cert, modules/resources phù hợp. Đối với tester, bản Play Store cài tự động là kiểm thử sát thực tế nhất cho đường phân phối.

Nếu cần kiểm offline artifact, có thể tải **signed universal APK** hoặc device-specific APK từ Console nơi hỗ trợ; việc cài bằng ADB từ Console-download **không chứng minh tester đã nhận bản qua testing track/opt-in**. Nó chỉ bổ sung test packaging/signing.


## 23. Danh sách luồng F01–F16 phải chạy trên bản tải từ Play

Khi đã chứng minh app trên thiết bị là **versionCode 208**, bắt đầu kiểm chức năng bằng tài khoản thử, dữ liệu tổng hợp và một backend thử được phân quyền rõ.

| ID | Luồng | Hành động | Kết quả phải kiểm |
| --- | --- | --- | --- |
| **F01** | First launch | Cài từ Play, mở lần đầu | App không crash, onboarding và permissions hợp lệ |
| **F02** | Session | Đăng nhập account A thử | Session đúng chủ, không lộ token |
| **F03** | Home/Room | Tải danh sách ghi chú local | N01 xuất hiện, không có B01 |
| **F04** | Navigation | Mở editor N01 | NoteId/account và state đúng |
| **F05** | Offline save | Tắt mạng, sửa title và Lưu | Revision 8, C01 PENDING, UI chờ đồng bộ |
| **F06** | Recompose | Quay Home, mở lại N01 | Title đã sửa, Flow không bị stale |
| **F07** | Process restart | Đóng/kết thúc process thử rồi mở lại | Room N01/C01 còn đúng |
| **F08** | Background sync | Cho mạng/test gateway sẵn | Worker chạy và gửi đúng C01/owner A |
| **F09** | ACK | Backend giả ACK C01 | Repository commit Room SYNCED sau ACK |
| **F10** | Retry | Gateway giả lỗi 503/timeout | Giữ PENDING, retry đúng, không mất dữ liệu |
| **F11** | Account switch | A logout, B login | B không thấy N01 và callback A không ghi sang B |
| **F12** | Deep link | Mở link N01 khi app tắt/đang mở | Đúng destination/guard auth |
| **F13** | Notifications | Nhận/bấm thông báo thử | Icon/text/action/permission đúng |
| **F14** | FileProvider | Chia sẻ attachment giả | URI/grant/MIME đúng, không lộ file thật |
| **F15** | Device configs | Đổi locale, font, rotation, background | UI/resources/state ổn định |
| **F16** | Update path | Cài bản trước, cập nhật qua Play → 208 | Room migration, pending work và session còn hợp lệ |

F16 chỉ chạy trên **thiết bị sandbox và bản trước có signing/update path hợp lệ**; không downgrade hoặc xóa dữ liệu người dùng thật để tạo điều kiện thử.

### “Pass” là gì?

Một screenshot Home đẹp **không đủ**. Với F05 cần kiểm Room note và outbox sau transaction. Với F09 phải chứng minh ACK tương ứng **C01** đã được backend giả xác minh, rồi database mới chuyển SYNCED. Với F11 cần assert dữ liệu A không xuất hiện ở account B kể cả khi callback A trả muộn.

## 24. Tình huống offline save N01 trên bản Play-delivered

Bắt đầu từ trạng thái test:

```text
Google Play tester: T01, Internal track, installed 208
Notebook account: A
N01 title="Kế hoạch tuần"
Room localRevision=7; syncState=SYNCED
Outbox không có C01
Network: OFFLINE
```

Thực hiện:

1. Từ Home, mở N01.
2. Sửa title thành **“Kế hoạch tuần mới”**.
3. Bấm Lưu **một lần**, chờ kết quả local save xác định.
4. Xem UI hiện title mới và badge **“Chờ đồng bộ”**.
5. Qua test diagnostic/DAO assertion được thiết kế sẵn, kiểm Room revision 8, `PENDING` và outbox C01.
6. Tắt/mở lại màn hoặc process, kiểm dữ liệu vẫn đúng.
7. Kết nối tới **backend thử**; để worker có điều kiện chạy.
8. Trước ACK: C01 phải chưa bị đánh dấu SYNCED sai.
9. Sau ACK hợp lệ: Room commit syncState SYNCED, UI mới hiện “Đã đồng bộ”.
10. Lưu kết quả theo installed Build ID 208, không chỉ theo giờ chạy.

**Không mở Database Inspector trên APK release production nếu app không debuggable** rồi giả định công cụ sẽ hoạt động như debug. Với Play test build, có thể dùng **diagnostic test-safe**, backend log của test tenant hoặc instrumentation được phép. Tính đúng của Room/outbox còn cần chứng minh qua DAO/integration tests riêng.

### Phân biệt test trên Play với test engine nội bộ

WorkManager TestDriver rất hữu ích cho automated integration tests, nhưng bản Play-delivered bình thường **không nên nhúng một debug TestDriver vào production artifact**. Trên bản Play-installed hãy điều khiển điều kiện qua test backend/fixture, giữ quyền truy cập an toàn và ghi event. Test WorkManager thực thể bằng AndroidTest trong pipeline khác khi cần xác định constraints/retry.

## 25. Kiểm nâng cấp dữ liệu thay vì chỉ cài mới

Một bản release có thể chạy tốt khi cài mới nhưng hỏng khi nâng cấp từ version cũ.

### Đường nâng cấp phải hợp lệ

```text
Bản cũ đang cài:
  applicationId = com.example.offlinenotebook
  versionCode   = 207 (giả định)
  signing identity tương thích
  Room chứa A/N01 rev7, command C01 PENDING

Play update lên:
  versionCode   = 208
  app ID và signer/lineage hợp lệ

Kỳ vọng:
  Room migration không mất N01 hoặc outbox
  WorkManager biết xử lý pending work hợp lệ
  Session không lộ account A cho B
  UI/Resources hoạt động
```

### Vì sao không kiểm bằng uninstall/reinstall?

Gỡ app thường xóa data sandbox; bạn sẽ bỏ qua migration và pending worker. Khi cần kiểm cập nhật, **giữ data** và update qua Play theo luồng hợp lệ trên thiết bị thử. Nếu trước đó sideload bằng debug key không tương thích Play App Signing, việc không cài đè được là vấn đề signing identity/test setup, **không phải lỗi Room migration**.

### WorkManager lưu tên lớp theo phiên bản

Pending work từ 207 có thể lưu class name cũ của worker. Nếu source được rename/R8 làm thay class, một bản 208 minified có thể lỗi chỉ sau upgrade. Dùng test setup hợp lệ để kiểm tạo lại worker, owner account và kết quả ACK đúng; không chỉ kiểm enqueue mới của bản 208.

## 26. Resource và split APK: kiểm UI đúng trên cấu hình thiết bị

Với Android App Bundle, Play phân phối module và resources theo thiết bị. Khi một tester thấy icon mất hoặc text sai:

1. Ghi thiết bị model, Android/API, ABI, density và locale.
2. Kiểm package/versionCode/Build ID 208.
3. Kiểm **Delivery** trong Console cho artifact 208.
4. Kiểm những split APK đã cài bằng `adb shell pm path`.
5. Nếu đang dùng dynamic feature hoặc asset pack, kiểm module đã được phân phối theo điều kiện nào.
6. Mở màn có tài nguyên lỗi: sync icon, plural/string translation, font, notification icon hoặc FileProvider XML.
7. Đối chiếu app resource shrinking/dynamic `getIdentifier()` và manifest overlays của đúng variant.
8. Sửa lỗi rồi tạo **versionCode mới** với artifact mới, không “thay bytes” của version 208 đã phát hành.

### Locale không phải kết luận chỉ từ máy Việt ngữ

Nếu app hỗ trợ tiếng Việt và tiếng Anh, thử cả hai ngôn ngữ (và nếu có RTL) theo requirement. Một split locale bị thiếu hoặc string dịch sai có thể không xuất hiện trên máy mặc định tiếng Việt.

### Kiểm ABI

Nếu ứng dụng có native library hoặc thư viện camera/crypto ở ABI cụ thể, một máy arm64 pass không chứng minh máy x86/32-bit được hỗ trợ. Đối chiếu thiết bị được phép cài từ Play với ABI configs trong AAB delivery.

## 27. Test session A → B và đường đăng nhập

Quyền Play tester không phải quyền dữ liệu bên trong ứng dụng. Sau khi bản 208 được cài:

```text
T0: App account A đăng nhập, N01 hiển thị
T1: A yêu cầu lưu N01, HTTP/test callback đang chờ
T2: A logout -> session generation đổi
T3: App account B đăng nhập, chỉ có B01
T4: Callback của A đến muộn
Expected:
  B không thấy title/body N01
  Không có commit thuộc owner A sang dữ liệu B
  WorkManager C01 không dùng auth token B
  Deep link N01 khi B active bị kiểm quyền
```

Phải test **account scope ở Repository và backend**, không chỉ ẩn item khỏi Compose. Nếu dùng một test backend có nhiều tenant, A/B phải là synthetic accounts có quyền tách biệt; không đưa credential production vào Play test.

### Session generation

Nếu A logout rồi login lại A, account ID vẫn A nhưng request của phiên cũ có thể không còn hợp lệ. Guard nên xét **generation/request token** theo session lifecycle, không chỉ xét text accountId.

## 28. Quy trình báo lỗi của tester có đủ dấu vết mà không lộ dữ liệu

Mỗi báo cáo lỗi nên ghi:

```text
Case ID: F05
Test run: PLAY208-T01-DEVICE02
Track intended: INTERNAL
Console release: NOTEBOOK-RC-208, Active
Package: com.example.offlinenotebook
Installed version: 2.8.0-rc1 (208)
Build ID: NOTEBOOK-RC-208-a17c9e4
Android: API <actual>
Installer/source: <observed, not assumed>
Network: OFFLINE
Account fixture: A
Note fixture: N01
Expected: Room rev8, C01 PENDING, UI Pending
Actual: UI old title (example)
Trace/test evidence: <safe attachment identifier>
Reproduced: yes/no
```

Không đưa email Play tester thật, token, private notes hoặc HTTP Authorization headers vào ảnh/log công khai. Dữ liệu backend giả có thể được ghi bằng **event code**, correlation ID và trạng thái.

### Một ảnh màn hình thiếu versionCode có ích đến đâu?

Ảnh UI có thể giúp chỉ ra lỗi bố cục, nhưng nếu không có installed build identity, khó biết lỗi thuộc artifact 208 hay bản khác. Khi có thể, chụp **About build** riêng hoặc đính kèm metadata (đã redacted) cùng báo cáo.

## 29. Dùng Play pre-launch report và Android vitals đúng phạm vi

Play Console có các công cụ đánh giá như **pre-launch report**, thông tin compatibility, crash/ANR và Android vitals, tùy loại app/track/trạng thái.

### Pre-launch report

Có thể cung cấp bằng chứng bổ trợ về launch, crashes, accessibility hoặc compatibility trên thiết bị thử do Play hỗ trợ. Tuy nhiên:

- Không thay thế việc tester **opt in và cài bản từ track**.
- Không bảo đảm đã đi qua luồng N01 offline/WorkManager của bài.
- Có thể phụ thuộc vào quyền đăng nhập, test account, môi trường automation và Play configuration.
- Không dùng production user credentials cho automated crawl.
- Chỉ kết luận về **test paths đã được chạy**.

### Android vitals/crash monitoring

Giúp theo dõi crash, ANR và sự cố theo phiên bản/track khi có đủ dữ liệu. Không kết luận “0 crash” chỉ vì **chưa có telemetry** từ vài tester. Giữ release versionCode/build ID trong report để correlate.

### Kết quả release thử cần nhiều bằng chứng

Một pre-launch report xanh nhưng F09 chưa test ACK hoặc F11 chưa test A/B **chưa đủ** để chấp nhận app offline-first.

## 30. Thu thập bằng chứng theo “release proof matrix”

Một bảng điều tra có thể lưu trong công cụ QA được cấp quyền:

| ID | Điều cần chứng minh | Bằng chứng mong đợi | Trạng thái giả |
| --- | --- | --- | --- |
| P01 | AAB gốc đúng commit | CI build manifest + SHA-256 | PENDING |
| P02 | Upload đúng file/version | Console artifact 208 | PENDING |
| P03 | Release active ở Internal | Release details/track | PENDING |
| P04 | Tester T01 đủ điều kiện | Tester list + opt-in | PENDING |
| P05 | Play Store cài version 208 | Test install record | PENDING |
| P06 | App ID/version đúng | PackageManager/ADB | PENDING |
| P07 | Build ID đúng | About build/CI manifest | PENDING |
| P08 | Cert đúng Play App Signing | SHA-256 cert vs Console | PENDING |
| P09 | Installer/source phù hợp | Install-source record | PENDING |
| P10 | F01–F16 pass | Functional results/fixtures | PENDING |
| P11 | Không có production data exposure | Test tenant/auth/telemetry audit | PENDING |
| P12 | Release decision được duyệt | QA sign-off / owner | PENDING |

**PENDING là trạng thái mặc định đúng** trước khi thực sự làm các thao tác này. Không điền PASS từ một bài Markdown, một lời xác nhận miệng hay URL tự tạo.

### Lưu dữ liệu theo build, không theo thời điểm mơ hồ

Một file/report nên gắn với `releaseId`, `versionCode`, `buildId` và tester ID ẩn danh. Nếu có bug ở 209, đừng ghi chồng kết quả của 208; mỗi artifact có hồ sơ riêng.

## 31. Các trục trặc thường gặp khi tester không nhận 208

| Triệu chứng | Nguyên nhân cần kiểm | Cách giải quyết có kiểm soát |
| --- | --- | --- |
| Link opt-in không mở | App chưa Published / trạng thái track | Kiểm review/publishing, link đúng |
| Link mở nhưng không đủ quyền | Google Account chưa nằm trong list hoặc chưa opt in | Chọn đúng Google Account, tester settings |
| Play Store chỉ hiện production | Track fallback/precedence/eligibility | Đọc release track/status/versionCode |
| Play Store hiện “Open” nhưng app cũ | Cập nhật chưa có, version higher, cache | Đọc installed versionCode, không đoán |
| Tester có version 210, internal 208 | Có thể không downgrade | Test device sạch hoặc version mới hợp lệ |
| AAB upload nhưng tester không thấy | Release draft/pending/managed publishing | Chờ/hoàn tất publish theo quyền |
| Internal link khác Internal app sharing link | Nhầm hai cơ chế | Xác định track và test certificate |
| Android không cho cài đè | App ID/signature không tương thích | Kiểm signed update path, không xóa data thật |
| Chứng chỉ upload khác APK cert | Play App Signing ký lại | So với **app signing cert** |
| SHA AAB khác base.apk | So khác loại artifact | Kiểm build ID, cert, version |
| Note UI vẫn trạng thái cũ | StateFlow/Compose/Room bug | Test F05/F06 với fixture |
| Worker không chạy sau update | Network constraint/worker class migration | Kiểm pending work, F08/F16 |
| Tester trên thiết bị khác không thấy app | Device compatibility/ABI/targeting | Console Device catalog/Delivery |
| Deep link crash nhưng Home pass | Route/manifest/permissions | Test F12 trên installed artifact |
| Báo “đã Synced” khi offline | Mapping ACK và outbox sai | Kiểm F05/F09/F10 |
| B thấy N01 của A | Lỗi account scope/auth | Chặn phát hành, điều tra security |
| Pre-launch report không có dữ liệu | Chưa chạy/không hỗ trợ môi trường này | Không ghi PASS thay cho thiếu dữ liệu |

### Thứ tự tìm lỗi khuyến nghị

1. **Console status/track** có active không?
2. **Tester eligibility/opt-in** có đúng không?
3. **Version precedence/device compatibility** có cho nhận 208 không?
4. **Thực tế installed package/version/build ID** là gì?
5. **Signing/installer/source** có phù hợp không?
6. **Chức năng app** sai hay chỉ đường phân phối sai?

Những câu hỏi này giúp tránh sửa Repository/Compose khi thực ra Play vẫn chưa giao bản 208 đến thiết bị.

## 32. Dừng phát hành, hotfix và giới hạn của “rollback”

Trong testing track hoặc production, khi phát hiện lỗi nghiêm trọng:

1. Ghi rõ release/versionCode/build ID và ảnh hưởng.
2. Nếu cơ chế track hỗ trợ, **halt rollout** để giảm số người mới nhận phiên bản lỗi.
3. Hiểu rằng **những thiết bị đã cài thường không tự downgrade** chỉ vì rollout bị dừng.
4. Tạo **artifact hotfix có versionCode mới hợp lệ**, test trên cùng đường Play và phù hợp signing/update path.
5. Khi cần, làm việc với backend để **bảo vệ dữ liệu và vô hiệu hóa chức năng nguy hiểm** có kiểm soát.
6. Đánh giá rủi ro database migration: cài lại phiên bản cũ có thể không đọc được schema mới.
7. Chỉ mở lại staged rollout sau khi xác nhận lỗi đã được xử lý và được phê duyệt.

### Halt không phải “thu hồi cài đặt”

Tài liệu Play hiện có cơ chế halt cả một số **fully rolled-out releases** (trừ các trường hợp/track nhất định), nhưng không có nghĩa mọi release đều có thể halt giống nhau hoặc app lỗi bị gỡ khỏi máy. Ví dụ **Internal testing** có giới hạn khác về tính năng halt. Kiểm quyền và trạng thái track trước khi thao tác.

**Không bảo tester xóa app để về phiên bản cũ** khi có thể mất Room data/outbox, tài khoản hoặc attachment của họ. Với thiết bị QA sandbox, có thể thiết lập test riêng nhưng phải ghi rõ fixture reset.


## 33. Gate quyết định: khi nào release thử được coi là đạt?

Một đội có thể đặt quy tắc chấp nhận như sau (chỉ là **chính sách minh họa**, không phải điều kiện Google Play bắt buộc cho mọi app):

| Gate | Điều kiện cần đạt | Hậu quả nếu chưa đạt |
| --- | --- | --- |
| G01 Artifact | AAB upload có commit, SHA-256 và Build ID đã lưu | **Không phát hành thử** |
| G02 Console | Đúng app/track, versionCode 208, release active | **Chưa bắt đầu test thiết bị** |
| G03 Tester | Google Account T01 được quyền và opt in | **Chưa xác minh Play delivery** |
| G04 Installed | App ID/versionCode/build ID khớp | **FAIL identity** |
| G05 Signature | APK signing cert hợp lệ với Play App Signing | **FAIL signing identity** |
| G06 Source | Có bằng chứng cài qua Play, không sideload giữa lúc test | **FAIL provenance** nếu không chứng minh được |
| G07 Offline | F05–F10 pass, N01/C01 không bị mất hoặc SYNCED sớm | **FAIL chức năng** |
| G08 Account | F11/F12 pass, không lộ dữ liệu A/B | **BLOCK release** |
| G09 Packaging | F13–F16 pass theo matrix thiết bị quan trọng | **Chưa mở rộng rollout** |
| G10 Incident | Có người phụ trách, feedback, kế hoạch halt/hotfix | **Chưa sẵn sàng phát hành rộng** |

### Ba loại kết luận

- **PASS:** Có bằng chứng cho toàn bộ gates áp dụng, đã kiểm bản cài qua Play ở thiết bị/tài khoản đã nêu.
- **FAIL:** Có bất biến sai rõ ràng, ví dụ B thấy N01 của A hoặc versionCode không đúng.
- **INCONCLUSIVE / BLOCKED:** Chưa thể cài vì review, chưa xác minh certificate, không có thiết bị phù hợp hoặc thiếu dữ liệu quan sát.

Đừng đổi INCONCLUSIVE thành PASS để có một báo cáo đẹp; **thiếu bằng chứng khác với test thành công**.

## 34. Bản ghi nghiệm thu mẫu và ranh giới xác minh

Một báo cáo cuối nên có cả **dữ liệu upload** lẫn **dữ liệu installed**:

```yaml
runId: PLAY-QA-208-T01-DEVICE02
releaseId: NOTEBOOK-RC-208
observedAt: <TIMESTAMP_ACTUAL>
playConsole:
  app: com.example.offlinenotebook
  track: INTERNAL
  versionCode: 208
  status: <OBSERVED_STATUS>
  artifactReference: <CONSOLE_ARTIFACT_ID>
ci:
  sourceCommit: a17c9e4
  buildId: NOTEBOOK-RC-208-a17c9e4
  aabSha256: <ACTUAL_HASH>
tester:
  id: T01
  eligible: <TRUE_OR_FALSE>
  optedIn: <TRUE_OR_FALSE>
device:
  id: DEVICE02
  apiLevel: <ACTUAL>
  abi: <ACTUAL>
  locale: <ACTUAL>
installed:
  packageName: <READ_PACKAGE>
  versionCode: <READ_VERSION_CODE>
  versionName: <READ_VERSION_NAME>
  buildId: <READ_BUILD_ID>
  installer: <OBSERVED_SOURCE>
  signerSha256: <OBSERVED_SIGNER_HASH>
  matchesPlayAppSigning: <TRUE_OR_FALSE>
functional:
  F01_F16: <RESULTS_WITH_EVIDENCE_IDS>
  accountIsolation: <RESULT>
releaseDecision: INCONCLUSIVE
notes: "Template only; no test executed"
```

**Không điền dữ liệu giả vào các trường `<ACTUAL>` rồi báo đã kiểm nghiệm**. Ví dụ trên không đại diện bản upload thật. Khi chạy thật, bảng phải có bằng chứng từ Console, CI và thiết bị, lưu trong hệ thống được phép.

### Đừng xuất private credentials trong release report

Báo cáo có thể lưu **hash AAB, build ID, fingerprint cert công khai**, nhưng không đưa upload/app signing **private key**, keystore password, Google service account JSON, bearer token hoặc nội dung ghi chú người dùng.

### Tại sao không ghi “checksum APK phải bằng checksum AAB”?

Kết quả đó sẽ luôn sai về mặt mô hình khi Play sinh APK phân phối. Nếu cần so file từ Play với bản được archive, **đầu tiên xác định chính xác cùng định dạng/cùng bytes/cùng signing context**; nếu khác, dùng metadata và signer đúng cách.

## 35. Bài thực hành: xác minh bản Play 208 trên thiết bị thử

### Dữ kiện nền

Ứng dụng Android Notebook theo đúng bối cảnh trong bài:

| Thuộc tính | Giá trị |
| --- | --- |
| App ID | `com.example.offlinenotebook` |
| Release | `NOTEBOOK-RC-208` |
| Version | `2.8.0-rc1` |
| VersionCode mục tiêu | **208** |
| Commit minh họa | `a17c9e4` |
| Build ID | `NOTEBOOK-RC-208-a17c9e4` |
| AAB | `notebook-208-release.aab` |
| AAB SHA-256 | Giá trị được CI tính khi build, **không cho sẵn** |
| Track | Internal testing |
| Tester | T01, Google Account thử |
| App account A | Có N01 “Kế hoạch tuần”, revision 7 |
| App account B | Có B01, không được xem N01 |
| Lưu offline | A sửa N01 → revision 8, outbox C01 PENDING |
| Kết quả giả server | ACK C01 hợp lệ → Room SYNCED |
| Backend | Môi trường thử riêng, không dữ liệu sản phẩm thật |

**Mỗi câu A–L độc lập.** Khi câu giả định tester nhận bản khác, chỉnh track hoặc đổi trạng thái mạng, chỉ áp điều đó **trong chính câu đó**; không cộng dồn tác động từ những câu trước.

### Câu A — AAB đã upload nhưng release chưa publish

Play Console đã nhận AAB `versionCode=208`, nhưng release còn **Draft**. Tester T01 nói Play Store chưa có bản 208. Đã có đủ bằng chứng “phát hành thử thành công” chưa? Bước kiểm kế tiếp?

### Câu B — versionName đúng nhưng versionCode sai

Màn About hiển thị “2.8.0-rc1” nhưng `versionCode=207`. T01 khẳng định đúng bản vì tên phiên bản giống. Kết luận?

### Câu C — bản production cao hơn

Console có Internal testing 208 và Production 210. Tester T01 thấy 210 sau khi cài. Nêu hai điều phải xem trước khi gọi là lỗi Play Cache.

### Câu D — chứng chỉ ký khác

AAB upload được ký bằng upload certificate `U`; APK trên máy có certificate `S` và Console hiển thị `S` là **Play App Signing certificate**. Có phải sai artifact không?

### Câu E — so sai checksum

CI tính SHA-256 của file AAB. Tester kéo `base.apk` và hash không bằng AAB. Có thể kết luận sai bản upload không? Nên đối chiếu những gì?

### Câu F — Internal app sharing thay cho track

T01 tải app qua **Internal app sharing link** và thấy version 208. Có đủ chứng cứ đã chạy release Internal testing 208 không?

### Câu G — đã cài đúng version nhưng không có opt-in record

Thiết bị có package 208, build ID khớp, nhưng không ai ghi Google Account tester/track và source cài. Có thể báo “đã xác minh phân phối từ Internal testing” không?

### Câu H — offline save chỉ đổi UI

Trên bản Play 208, UI hiện “Đã lưu” sau bấm Lưu offline, nhưng local Room không có C01. Luồng F05 có đạt không? Vì sao?

### Câu I — WorkManager nhận response muộn

T01 lưu N01 offline rồi logout A/login B. Khi mạng có lại, C01 của A được gửi bằng token B. Bản Play 208 có được mở rộng test track không?

### Câu J — update migration

Bản 208 cài mới chạy đúng. Khi update qua Play từ 207 có outbox C01 pending, worker bị lỗi ClassNotFound sau R8. Cần test và sửa ở đâu?

### Câu K — release bị halt

Một release gặp crash nghiêm trọng và quản trị viên halt rollout. Những tester đã cài lỗi có tự về bản cũ không? Nên xử lý tiếp thế nào?

### Câu L — điều kiện ký nghiệm thu

Console active, T01 opt-in, versionCode 208/build ID/signing cert khớp; F01–F06 pass, nhưng F08–F11 chưa chạy. Có thể ký “toàn bộ luồng quan trọng đạt” không? Kết luận đúng?

## 36. Đáp án tự đối chiếu

| Câu | Đáp án |
| --- | --- |
| **A** | **Chưa.** Upload không phải publish. Kiểm review/managed publishing rồi xác minh release active trên đúng track trước khi yêu cầu tester cài. |
| **B** | **Sai bản mục tiêu.** `versionName` không đủ duy nhất; `versionCode=207` khác 208. Kiểm track/opt-in/Play update. |
| **C** | Kiểm **track eligibility/version precedence** và trạng thái `shadowed/superseded` cùng thiết bị/production compatibility; không mặc định do cache. |
| **D** | **Không nhất thiết sai.** Upload key và Play app signing key có thể khác. Nếu S đúng cert trong App integrity, đây là hành vi hợp lệ; vẫn kiểm version/build. |
| **E** | **Không.** AAB khác APK/splits do Play sinh. So package/version/build ID, release identity và app signing cert; hash AAB chỉ dùng xác minh đúng file AAB khi cùng loại artifact. |
| **F** | **Chưa.** Internal app sharing khác Internal testing và có thể dùng test certificate riêng. Cần opt in track thực và cài theo đường thử đã chọn. |
| **G** | **Chưa đủ provenance.** Installed version đúng chưa chứng minh nguồn/track; cần account/opt-in/Play install evidence và Console release. |
| **H** | **Không đạt.** Offline save phải commit note + outbox C01; không ACK vẫn PENDING. UI không thay thế DB assertion. |
| **I** | **Không đạt; chặn release.** Vi phạm owner/session boundary, có nguy cơ lộ hoặc sửa dữ liệu. Sửa WorkerFactory/SessionProvider/token scope rồi test A/B. |
| **J** | Test **nâng cấp giữ dữ liệu/WorkSpec** từ 207 lên 208 và xử lý class name compatibility, DI/WorkerFactory/R8 rules; không chỉ kiểm cài mới. |
| **K** | **Không tự downgrade.** Halt chủ yếu ngăn phân phối thêm theo cơ chế track; đã cài vẫn có thể giữ version lỗi. Chuẩn bị hotfix versionCode mới, xử lý backend an toàn và thông báo tester phù hợp. |
| **L** | **Chưa đủ.** Identity đạt trong phạm vi đã xác minh; chức năng F08–F11 vẫn **INCONCLUSIVE/BLOCKED**. Không ký “toàn bộ luồng đạt”. |

### Bài tập triển khai có kiểm soát

1. Tạo release manifest cho `NOTEBOOK-RC-208` với placeholders của CI.
2. Kiểm AAB `versionCode=208`, file hash và app ID trước upload.
3. Diễn tập quy trình Internal testing trên tài liệu; **không thực sự publish nếu chưa có quyền**.
4. Lập danh sách Google Account T01 và đường opt-in chính thức.
5. Viết UI “About build” hiển thị app ID/version/build ID.
6. Viết utility đọc `PackageInfo` và install source tương thích API.
7. Lập bảng chứng chỉ upload vs app signing certificate, tránh so nhầm.
8. Lập bảng F01–F16 có các assertion Room/outbox/backend ACK.
9. Tạo test account A/B và command C01 trong backend test tenant.
10. Viết case upgrade 207→208 bảo toàn pending WorkManager work.
11. Lập play-delivery debug checklist: active status, eligibility, precedence, version, signing, splits.
12. Điền báo cáo với **INCONCLUSIVE** cho mọi bước chưa có thực nghiệm, không tự tạo bằng chứng.

**Tiêu chí đạt:** nêu đúng bốn tầng bằng chứng, phân biệt ký/phân phối, kiểm release identity và nghiệp vụ, biết dừng phát hành khi còn lỗ hổng.

## 37. Một hàm kiểm release identity ở tầng domain

Không cần có Play Console hay thiết bị thật để **unit test quy tắc so các metadata đã đọc**. Ví dụ Kotlin thuần:

```kotlin
data class ExpectedReleaseIdentity(
    val packageName: String,
    val versionCode: Long,
    val buildId: String
)

data class ObservedReleaseIdentity(
    val packageName: String,
    val versionCode: Long,
    val buildId: String
)

data class ReleaseCheck(
    val matches: Boolean,
    val reasons: List<String>
)

fun compareReleaseIdentity(
    expected: ExpectedReleaseIdentity,
    observed: ObservedReleaseIdentity
): ReleaseCheck {
    val issues = buildList {
        if (observed.packageName != expected.packageName) {
            add("PACKAGE_MISMATCH")
        }
        if (observed.versionCode != expected.versionCode) {
            add("VERSION_CODE_MISMATCH")
        }
        if (observed.buildId != expected.buildId) {
            add("BUILD_ID_MISMATCH")
        }
    }

    return ReleaseCheck(
        matches = issues.isEmpty(),
        reasons = issues
    )
}
```

Test:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReleaseIdentityTest {
    private val expected = ExpectedReleaseIdentity(
        packageName = "com.example.offlinenotebook",
        versionCode = 208L,
        buildId = "NOTEBOOK-RC-208-a17c9e4"
    )

    @Test
    fun correctCandidatePassesMetadataCheck() {
        val actual = ObservedReleaseIdentity(
            packageName = "com.example.offlinenotebook",
            versionCode = 208L,
            buildId = "NOTEBOOK-RC-208-a17c9e4"
        )

        val check = compareReleaseIdentity(expected, actual)
        assertTrue(check.matches)
        assertEquals(emptyList<String>(), check.reasons)
    }

    @Test
    fun oldCodeCannotBeAcceptedByVersionName() {
        val actual = ObservedReleaseIdentity(
            packageName = "com.example.offlinenotebook",
            versionCode = 207L,
            buildId = "NOTEBOOK-RC-207-older"
        )

        val check = compareReleaseIdentity(expected, actual)
        assertFalse(check.matches)
        assertTrue(
            check.reasons.contains("VERSION_CODE_MISMATCH")
        )
        assertTrue(
            check.reasons.contains("BUILD_ID_MISMATCH")
        )
    }
}
```

### Giới hạn của test thuần

- Nó kiểm **logic so sánh** đã đưa vào, không đọc thiết bị thật.
- Nó **không chứng minh** installed signer đúng, app cài qua Play Store hay track active.
- Build ID có thể bị nhập sai hoặc giả mạo nếu pipeline không được kiểm soát.
- Chứng chỉ ký, installer, device compatibility và thực nghiệm F01–F16 cần bằng chứng bổ sung.

Sản phẩm nên dùng utility này như **một thành phần** của release audit, không phải toàn bộ kiểm định.

## 38. Những sai lầm dễ khiến báo cáo “đã xác minh” bị sai

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xem upload thành công là publish | Tester không nhận bản | Kiểm Release status active |
| Chỉ nhìn versionName | Nhầm build trùng tên | Kiểm versionCode + Build ID |
| Quên track đang dùng | Cài bản production | Ghi track/eligibility rõ |
| Dùng Internal app sharing thay Internal testing | Nhầm signing/test flow | Opt in track đúng |
| Tester dùng Google Account khác | Không có entitlement | Xác minh account Play Store |
| Không opt in | Không nhận testing build | Dùng official opt-in link |
| Internal 208 bị version cao hơn che | Play chọn bản khác | Kiểm version precedence |
| Chưa publish do Managed publishing | Release chưa active | Kiểm Publishing overview |
| So SHA AAB với base.apk | False mismatch | So cùng loại artifact, còn không dùng metadata/cert |
| So installed cert với upload cert | False signature mismatch | So App Signing certificate |
| Không xét signing key rotation | False negative | Kiểm signer lineage/Android API |
| Chỉ xem installer package | Provenance yếu | Kết hợp account/version/build/cert |
| Sideload APK đè sau Play Install | Bằng chứng track không còn chắc | Test lại từ Play |
| Uninstall app để “test update” | Xóa database/outbox | Giữ sandbox data trong update path |
| Nhầm account Play với account app | Sai quyền tester/dữ liệu | Ghi hai danh tính riêng |
| Chỉ test cài mới | Bỏ migration/WorkSpec | F16 upgrade test |
| Chỉ kiểm UI báo Saved | Outbox có thể mất | DAO/transaction assertion |
| Coi WorkInfo SUCCEEDED là ACK | Báo SYNCED sai | Xác minh backend ACK + Room |
| Không kiểm A/B authorization | Có nguy cơ lộ dữ liệu | F11/F12 và backend auth |
| Chỉ thử một ABI/locale | Bỏ lỗi splits/resource | Device matrix |
| Chỉ dựa pre-launch report | Luồng offline chưa thử | F01–F16 trực tiếp |
| Thấy 0 crash khi không có data | Nhầm thiếu telemetry với an toàn | Ghi sample size/coverage |
| Ghi email/token trong QA artifact | Lộ dữ liệu | Synthetic fixture/redaction |
| Halt rồi nghĩ app tự downgrade | Lỗi còn trên máy | Hotfix versionCode mới + mitigation |
| Test QA debug thay bản Play | Sai signing/runtime | Kiểm candidate Play-delivered |
| Bỏ qua trạng thái INCONCLUSIVE | Báo pass giả | Gate rõ và audit evidence |
| Dùng commit ID nhưng không verify CI provenance | Có thể nhúng ID sai | Build manifest, checksum, CI gate |

## 39. Checklist nghiệm thu release thử qua Google Play

- [ ] Chọn đúng ứng dụng/package trên Play Console.
- [ ] Chọn đúng testing track và tester group.
- [ ] Có release manifest với source commit, versionCode/name, build ID.
- [ ] Tính SHA-256 của **AAB thật** và lưu artifact an toàn.
- [ ] CI không thay AAB sau khi tính hash nhưng trước khi upload.
- [ ] Build variant/manifest không chứa debug/prod data sai mục tiêu.
- [ ] R8/mapping, Room migration, Worker upgrade được kiểm trước release.
- [ ] AAB có signing upload identity hợp lệ.
- [ ] Không cấp keystore/private keys vào PR test jobs.
- [ ] AAB versionCode 208 trên Console đúng artifact đã chọn.
- [ ] Release name/notes/track/targeting đúng.
- [ ] Review/Publishing overview không còn chặn phân phối.
- [ ] Release **active**, không chỉ Uploaded/Draft/Ready to publish.
- [ ] Tester T01 nằm trong danh sách được cho phép.
- [ ] T01 **đã opt in bằng đúng Google Account** dùng trên Play Store.
- [ ] Đã kiểm version precedence, track shadowing/fallback.
- [ ] Thiết bị/API/ABI/locale tương thích và eligible.
- [ ] App được **Install/Update từ Play track** và thao tác cài được ghi.
- [ ] Không sideload APK khác trong thời gian lấy bằng chứng.
- [ ] Installed app ID đúng `com.example.offlinenotebook`.
- [ ] Installed versionCode đúng **208**.
- [ ] Installed versionName phù hợp nhưng không dùng nó một mình.
- [ ] Build ID khớp `NOTEBOOK-RC-208-a17c9e4` đã build.
- [ ] Install source được ghi như tín hiệu hỗ trợ, không bị overclaim.
- [ ] Installed APK cert so với **Play app signing cert**, không upload cert.
- [ ] Nếu có signing rotation, kiểm chính sách/lineage theo thiết bị.
- [ ] Không so hash AAB trực tiếp với base.apk/split APK.
- [ ] Có kiểm Console device-specific APK/split delivery nếu cần.
- [ ] Test first launch, session, Home/Room, Navigation (F01–F04).
- [ ] Test offline save N01 rev7→8 + outbox C01 PENDING (F05).
- [ ] Test Compose StateFlow/Home refresh và process reopen (F06–F07).
- [ ] Test WorkManager, fake ACK, retry/offline (F08–F10).
- [ ] Test A logout/B login, không lộ N01 (F11).
- [ ] Test deep links, notification, FileProvider (F12–F14).
- [ ] Test locale/font/device configuration theo ma trận (F15).
- [ ] Test Play update 207→208 có DB/WorkSpec cũ (F16).
- [ ] Backend test account/tenant không truy cập dữ liệu người dùng thật.
- [ ] Logs/screenshots không chứa email/token hoặc note production.
- [ ] Pre-launch/vitals được dùng nếu có, không thay use-case tests.
- [ ] Có mẫu release proof matrix P01–P12 và evidence IDs.
- [ ] Mọi bước chưa chạy được đánh dấu PENDING/INCONCLUSIVE, không tự PASS.
- [ ] Có người phụ trách feedback, halt/hotfix và release owner.
- [ ] Không coi halt rollout là gỡ/downgrade thiết bị đã cài.
- [ ] Ký quyết định chỉ khi toàn bộ gates áp dụng được kiểm.
- [ ] Bài STEP 4 chưa được hiểu là đã upload/publish/test thật.

## 40. Ghi nhớ

- **Upload AAB thành công không đồng nghĩa release đã được phân phối hoặc thiết bị đã cài đúng version**.
- **Track + opt-in + eligibility + version precedence** quyết định user có thể nhận bản nào; tên app/versionName không đủ.
- **Internal testing khác Internal app sharing**; cơ chế ký/chia sẻ có thể khác.
- **Artifact SHA-256 chỉ so được khi cùng bytes/cùng loại artifact**; AAB upload khác APK/splits mà Play tạo.
- **Upload key và Play App Signing key có vai trò khác nhau**; installed APK signer phải so theo App Signing identity.
- **Bộ bằng chứng mạnh** gồm CI manifest, Console release 208 active, tester opt-in, Play install record, installed versionCode/build ID/cert và use-case results.
- **Source installer chỉ là tín hiệu hỗ trợ**; không đủ để suy ra chính xác testing track.
- **Kiểm bản Play-delivered**, không dùng một APK debug/QA sideload làm bằng chứng thay thế.
- **Test nghiệp vụ quan trọng**: Room N01 rev8, outbox C01 PENDING khi offline, ACK hợp lệ mới SYNCED, WorkManager giữ đúng owner/session.
- **Cài mới và nâng cấp khác nhau**: cần kiểm Room migration và pending WorkSpec trên thiết bị thử.
- **Halt không tự downgrade** những máy đã cài; cần hotfix/version mới và chiến lược xử lý dữ liệu.
- **Thiếu bằng chứng thì ghi INCONCLUSIVE**; không biến bản thảo hay một link Play thành xác nhận release đã đạt.
- **STEP 4 chỉ soạn bài học**. Việc upload, xác minh thiết bị, phê duyệt phát hành và Content QA chuyên môn thuộc quy trình khác.

### Tài liệu tham khảo chính thức

- [Google Play Console Help — Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334): testers, opt-in, version precedence và track statuses.
- [Google Play Console Help — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348): tạo/duyệt/publish release và release details.
- [Google Play Console Help — Latest releases and bundles](https://support.google.com/googleplay/android-developer/answer/9844279): version, device-specific APKs, signed universal APK và delivery.
- [Google Play Console Help — Internal app sharing](https://support.google.com/googleplay/android-developer/answer/9844679): phân phối thử riêng, test certificate và cách bật trên Play Store.
- [Google Play Console Help — Testing requirements for new personal developer accounts](https://support.google.com/googleplay/android-developer/answer/14151465): điều kiện closed test/production access với tài khoản áp dụng.
- [Google Play Console Help — Version codes](https://support.google.com/googleplay/android-developer/answer/17367361): quản lý số phiên bản.
- [Google Play Console Help — Staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): mở rộng, dừng và xử lý bản phát hành.
- [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429): khả năng halt và giới hạn theo track.
- [Android Developers — Sign your app / Play App Signing](https://developer.android.com/studio/publish/app-signing): upload key, app signing key và certificate.
- [Android Developers — App Bundle overview](https://developer.android.com/guide/app-bundle): AAB và device-optimized delivery.
- [Android Developers — Bundletool](https://developer.android.com/studio/command-line/bundletool): tạo và kiểm APK set từ AAB.
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): versionCode/versionName.
- [Android Developers — PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager): version, signing info và install source.
- [Android Developers — Android testing](https://developer.android.com/training/testing): test trên thiết bị.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu trữ và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): sync tasks và persistent work.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): crashes/ANRs theo phiên bản khi có số liệu.
