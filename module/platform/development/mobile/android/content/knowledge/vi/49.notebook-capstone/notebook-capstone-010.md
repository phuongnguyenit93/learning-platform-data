# Bàn giao bản thử từ Google Play kèm hướng dẫn và bằng chứng kiểm tra

> **Học phần:** Hoàn thiện sổ tay  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng Android bằng Kotlin và Jetpack Compose; tổ chức ViewModel/luồng dữ liệu, lưu ghi chú bằng Room, đồng bộ offline-first với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phân phối qua Google Play.  
> **Trọng tâm:** hoàn thành một **gói bàn giao bản thử có thể kiểm chứng**: AAB đã được Google Play phân phối cho tester đủ điều kiện, hướng dẫn cài đặt/thao tác, bộ dữ liệu giả, ma trận test, bằng chứng gắn đúng phiên bản và quyết định nghiệm thu.
>
> **Phân biệt rõ:** Đây là bài học và bộ mẫu thực hành. Tên ứng dụng, versionCode, commit, tài khoản, link, số đo và các kết quả PASS/FAIL ví dụ **không phải dữ liệu từ ứng dụng thật**. Bài này **không tạo AAB, không đăng bản lên Play, không chạy benchmark** và không thay thế xét duyệt, phê duyệt phát hành hoặc vòng QA chuyên môn tiếp theo.

## 1. Tình huống: bàn giao Sổ Tay Beta cho nhóm kiểm thử

Nhóm Android vừa hoàn thiện ứng dụng ghi chú **Sổ Tay**:

- Compose hiển thị danh sách, chi tiết và trình chỉnh sửa ghi chú.
- ViewModel + StateFlow phản ánh trạng thái **Đang sửa**, **Đã lưu trên máy**, **Đang đồng bộ**, **Đã đồng bộ**, **Lỗi**.
- Room giữ dữ liệu/transaction theo tài khoản, kể cả khi offline.
- WorkManager lên lịch gửi outbox khi có mạng, retry có kiểm soát.
- Backend yêu cầu owner đúng, kiểm idempotency theo command ID.
- AAB đã được dựng trong release workflow; nhóm muốn mời tester cài từ Google Play.

Một tin nhắn “**Đã có bản beta, tải ở đây**” là **chưa đủ**. Tester có thể:

1. Không thuộc danh sách được cấp quyền hoặc chưa opt-in.
2. Cài bản production `versionCode` cao hơn bản internal test dự kiến.
3. Thử APK debug gửi qua chat thay vì bản Play-generated.
4. Chạy trên máy cũ có Room schema khác, thấy crash migration.
5. Kiểm online thành công nhưng offline tạo note rồi sync lại mất lệnh.
6. Chụp screenshot “Đã đồng bộ” dù backend chưa xác nhận ACK.
7. Gửi bug “không được” mà thiếu thiết bị, bản app, account scope và bước tái hiện.

**Mục tiêu của bài:** mỗi tester nhận đúng bản, biết cần thao tác gì, ghi được evidence gì, báo lỗi cho ai; người phụ trách có thể truy ngược **từng kết luận QA về đúng bản AAB và ca kiểm thử**.

## 2. Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **bàn giao bản thử** với “build SUCCESS”, upload AAB hoặc production rollout.
2. Chọn **internal testing** hay **closed testing** theo đối tượng/mục tiêu, hiểu các điều kiện Play.
3. Đọc đúng `applicationId`, `versionCode`, `versionName`, track, artifact hash và Play App Signing.
4. Giải thích vì sao **AAB không cài trực tiếp** và vì sao APK nhận từ Play có thể gồm splits.
5. Kiểm tester invitation, Google Account, opt-in, app availability và version track.
6. Viết tài liệu hướng dẫn cài/cập nhật, thao tác và gửi phản hồi cho tester không chuyên Android.
7. Cấp dữ liệu/tài khoản thử **không dùng thông tin người thật**, giới hạn quyền và có quy trình reset.
8. Lập các ca **smoke, offline-first, WorkManager retry, A/B ownership, migration, UI/accessibility, privacy**.
9. Gắn evidence với **test case ID + build + device + OS + result + thời điểm**.
10. Biết ảnh/screen recording có thể chứng minh điều gì và không thể chứng minh Room commit/backend ACK.
11. Tách **CI pass**, **Play pre-launch report**, **manual QA**, **benchmark** và **post-release monitoring**.
12. Tạo bug report có dữ liệu tái hiện, mức độ ảnh hưởng và bằng chứng đã redact.
13. Phân biệt **PASS / FAIL / BLOCKED / NOT_RUN / NOT_APPLICABLE**.
14. Định nghĩa release gate GO/NO-GO và cách xử lý blocker trước khi mở rộng test.
15. Theo dõi feedback/bản cập nhật mà không phát tán token, keystore hoặc dữ liệu riêng tư.

## 3. “Bàn giao hoàn chỉnh” gồm ba lớp

| Lớp | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
|---|---|---|
| **Phân phối** | Tester có thể cài **đúng bản Play** không? | App ID, versionCode/track, opt-in + Play install, device/OS, release record. |
| **Hướng dẫn** | Người khác tự kiểm được nghiệp vụ không? | Link/instructions, credentials thử qua kênh bảo mật, fixture dữ liệu, từng bước và kết quả kỳ vọng. |
| **Kiểm chứng** | Kết quả pass/fail dựa vào cái gì? | Traceability test case → build → môi trường → evidence → QA decision. |

Thiếu bất kỳ lớp nào đều khó gọi là bàn giao:

- Chỉ có AAB: chưa chắc Play phân phối được cho tester.
- Chỉ có link: chưa chắc tester cài đúng version.
- Chỉ có ảnh UI: chưa chắc Room transaction/ACK đúng.
- Chỉ có CI xanh: chưa chắc release AAB/Play-signed APK chạy được.
- Chỉ có bảng “PASS”: thiếu dữ liệu để người khác độc lập xác minh.

## 4. Ba artifact khác nhau: AAB, APK và kết quả cài đặt

```mermaid
flowchart TD
    CODE["Source commit + Gradle release config"] --> CI["CI: compile, lint, unit tests"]
    CI --> AAB["Signed release AAB + build manifest"]
    AAB --> PLAY["Google Play internal/closed testing track"]
    PLAY --> APK["Play-generated, Play-signed device APKs"]
    APK --> TEST["Tester device: installed application"]
    TEST --> EVID["QA steps + evidence + bug reports"]
    EVID --> DECIDE["Release owner: GO / NO-GO"]
```

- `.aab` là **Android App Bundle**, định dạng phát hành; không chạy `adb install app.aab`.
- Google Play dùng bundle để tạo **APK/splits phù hợp thiết bị**, được ký theo Play App Signing.
- Nếu QA nhận một `.apk` qua chat hoặc dùng `bundletool` local, đó là **đường thử khác**; không tự chứng minh Google Play tester installation.
- Một artifact AAB có **hash SHA-256 riêng**; APKs Play tạo cho thiết bị **không có cùng hash bytes với AAB**. Dùng Play Console/release record + installed package/version/signer để nối provenance.
- **Không cần ép mọi tester tải một file AAB**; họ cài qua Play trên tài khoản đủ điều kiện.

## 5. Tình huống mẫu cố định và giới hạn

Bài dùng một **fixture hoàn toàn giả định**:

| Thuộc tính | Giá trị học tập |
|---|---|
| App | Sổ Tay |
| Application ID | `com.example.sotay` |
| Release label | `Beta 0.9.8-rc2` |
| `versionName` | `0.9.8` |
| `versionCode` | `108` |
| Build variant | `prodRelease` |
| Code revision | `C108` (ký hiệu, không phải Git SHA) |
| AAB hash | `H108` (ký hiệu, không phải SHA-256 thực) |
| Track dự kiến | Play **internal testing** |
| Tester group | `SOTAY-QA` (nhóm ví dụ) |
| Thiết bị chính | `D1`, Android 14, arm64, refresh 60 Hz (giả định) |
| Thiết bị dự phòng | `D2`, Android 12, bộ nhớ thấp (giả định) |
| Demo user | A và B, hai tài khoản không có quyền admin |
| Dữ liệu note | A/N01 và B/N01 (cùng noteId, khác owner) |
| Outbox command | `R1` cho A/N01 |
| Timezone cho bằng chứng | UTC timestamp; hiển thị giờ địa phương nếu cần |

**Không mặc định đây là versionCode thật, thiết bị thật hoặc data người dùng cung cấp**. Khi tạo gói bàn giao sản phẩm thực, thay toàn bộ giá trị mẫu bằng release manifest/Play Console/device metadata xác minh được.

## 6. Các bất biến không được mất khi test

Với ứng dụng ghi chú offline-first:

1. **Data ownership:** A/N01 không được lẫn với B/N01; key logic dùng owner/account cùng noteId.
2. **Local durability:** UI chỉ hiện “Đã lưu trên máy” khi Room commit thành công.
3. **Sync honesty:** “Đã đồng bộ” chỉ khi backend ACK hợp lệ đã được áp dụng cho đúng command/owner.
4. **Retry idempotency:** R1 gửi lại sau timeout không tạo bản ghi/hiệu lực thứ hai trên server.
5. **Session correctness:** A→B→A không phát tán state/callback cũ vào session hiện tại.
6. **Upgrade continuity:** cập nhật tại chỗ giữ Room/outbox hợp lệ; không xóa dữ liệu bằng uninstall để “cho qua test”.
7. **Privacy:** test/evidence không chứa email, token, mật khẩu, note thật hoặc dữ liệu khách hàng.
8. **Release provenance:** kết quả PASS chỉ dành cho **artifact và môi trường** thực sự đã test.

Nếu một bất biến P0 về **mất/rò dữ liệu** thất bại, không được gọi chung là “một lỗi UI nhỏ” để tiếp tục rollout.

## 7. Ai nhận và ai ký duyệt gói bàn giao?

Một RACI minh họa:

| Vai trò | Trách nhiệm chính |
|---|---|
| **Android developer** | Xác nhận build variant, app ID, Room/WorkManager logic, reproducer và fixes. |
| **Release manager / Play Console owner** | Tạo release, track, tester access, upload AAB, provenance, phê duyệt quyết định. |
| **QA lead** | Ma trận test, thiết bị, fixture, evidence, phân loại blocker và sign-off QA. |
| **Backend owner** | Demo tenant/seed, auth/ACK/idempotency, logs đã redact, test reset. |
| **Security/privacy owner** | Policy, Data safety, phân quyền demo, việc thu thập/công bố dữ liệu. |
| **Tester** | Cài từ Play, làm đúng các bước, cung cấp evidence/bug theo mẫu. |
| **Product owner** | Ưu tiên lỗi và quyết định phạm vi thử nghiệm tiếp theo cùng risk owners. |

Ở nhóm nhỏ, một người có thể nhận nhiều vai trò; **trách nhiệm vẫn phải ghi rõ**. QA không tự ý promote production; developer không tự tuyên bố pass một case chưa chạy.

## 8. Quy trình tổng thể từ merge đến bàn giao

```mermaid
flowchart TD
    PR["Merge revision đã review"] --> BUILD["Release CI: signed AAB"]
    BUILD --> VALID["Verify version, app ID, signer, artifact hash"]
    VALID --> PLAY["Upload internal/closed test release"]
    PLAY --> ACCESS["Set testers + publish track + opt-in link"]
    ACCESS --> INSTALL["Tester installs from Play"]
    INSTALL --> VERIFY["Confirm package/version + launch"]
    VERIFY --> RUN["Run smoke, offline, upgrade, privacy"]
    RUN --> EVID["Attach case-specific evidence"]
    EVID --> GATE{"Blocking issues open?"}
    GATE -->|Yes| FIX["Fix + new versionCode/artifact + retest"]
    GATE -->|No| SIGN["QA sign-off + release owner decision"]
```

Đây là **luồng trách nhiệm**, không phải automation thật đã chạy. Các nút/lượt review trên Play Console có thể thay đổi theo giao diện và chính sách tài khoản.

## 9. Điều kiện bắt đầu: bản source và CI đã được khóa phạm vi

Trước khi upload cần biết:

- Commit SHA thật được review và branch/tag dùng build.
- Gradle Wrapper + AGP/Kotlin/JDK đã được chốt/ghi nhận.
- App ID/variant/environment flags/`versionCode` đúng.
- Kotlin compile, Android Lint, unit tests chạy đủ module/variant và pass.
- Tests bảo vệ owner/ACK/retry/Room/migration ở tầng tương ứng.
- AAB đã ký bằng **upload key đúng** và không bị thay bytes sau QA.
- Release notes mô tả thay đổi trong lần thử; không ghi “đã fix” nếu chưa có evidence.
- Có công cụ/khả năng lấy crash/ANR và mapping R8/native symbols nếu app minify.
- Không có secrets ký/phát hành trong job PR từ fork.

**Một check xanh ở commit A không chứng minh commit B mới**; bản bàn giao gắn đúng release artifact và CI run.

## 10. Nhận diện artifact và chữ ký chính xác

Ví dụ các lệnh Gradle trên repo **giả định** có module `:app` và flavor `prod`:

```bash
./gradlew :app:tasks --all
./gradlew :app:bundleProdRelease
```

Nếu không có flavor `prod`, task có thể là `:app:bundleRelease`. **Không tự chạy task không tồn tại**, phải đọc task names thực của project.

Những trường cần verify ở release record:

```text
applicationId = com.example.sotay
versionCode = 108
versionName = 0.9.8
variant = prodRelease
signed bundle upload certificate = đúng key đã đăng ký
artifactSha256 = hash thực của app bundle
minify/R8 = theo release configuration
mapping/native symbols = archive cùng build nếu áp dụng
```

**Play App Signing:** AAB upload thường ký bằng **upload key**, còn APK đến tester được Play ký bằng **app signing key**. Không mong hai certificate fingerprints luôn bằng nhau; phải xác định bên thứ ba/OAuth SDK cần fingerprint của installed app nào.

## 11. Chọn internal testing, closed testing hay một hình thức khác

| Hình thức | Dành cho | Điểm phải nhớ |
|---|---|---|
| **Play internal testing** | Nhóm QA nhỏ đáng tin cậy; thử nhanh kênh Play. | Google Play Help hiện nêu **tối đa 100 tester** trên mỗi app ở track internal, cần quyền và opt-in. |
| **Play closed testing** | Nhóm tester được chọn rộng hơn, kiểm trải nghiệm beta và phản hồi. | Testers thuộc danh sách/nhóm/organization đã cấu hình và cần opt-in hợp lệ. |
| **Play open testing** | Beta mở theo điều kiện tài khoản/ứng dụng và Play policies. | Người dùng phù hợp có thể tham gia; không phải lựa chọn mặc định cho dữ liệu demo chưa được bảo vệ. |
| **Internal App Sharing** | Chia sẻ nhanh một artifact thử riêng. | **Không đồng nhất** với internal testing track về testers, signing/delivery/test version behavior. |
| **APK cài qua ADB/email** | Debug/troubleshooting/smoke local. | Không chứng minh Play-generated APK, app signing và track eligibility. |
| **Production** | Bản dành cho người dùng công khai tại thị trường được chọn. | **Không phải** nơi thử nghiệm thay cho QA/consent/sign-off. |

Nguồn chính thức: [Set up an open, closed, or internal test](https://support.google.com/googleplay/android-developer/answer/9845334), [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).

**Bài capstone chọn internal testing** vì nhóm tester giả định nhỏ. Khi muốn đánh giá trên nhóm ngoài team có kiểm soát, chuyển sang closed testing theo yêu cầu thực tế. Với **tài khoản Play cá nhân mới** có điều kiện kiểm thử trước production, kiểm yêu cầu áp dụng riêng trong Play Console thay vì suy internal testing tự đáp mọi điều kiện.

## 12. Chuẩn bị người kiểm thử và điều kiện truy cập

Tester muốn nhận bản thử cần:

1. Có tài khoản Google/Google Workspace đủ điều kiện.
2. Được thêm **đúng email hoặc Google Group/organization** theo track.
3. Chủ động mở **opt-in link** và tham gia chương trình test.
4. Dùng cùng tài khoản Google đủ điều kiện trong ứng dụng Google Play trên điện thoại.
5. Thiết bị tương thích với app (minSdk, ABI, features, device targeting).
6. Release đã ở trạng thái mà Play cho tester tải; thông tin chưa publish/draft có thể chưa tạo link hoạt động.
7. Không bị xung đột do đang tham gia track khác hoặc versionCode có ưu tiên khác.

**Thông tin bất biến:** người được mời **chưa chắc đã opt-in**. Email có trong list không có nghĩa Play Store sẽ cho cài ngay. Một thiết bị có nhiều Google Accounts dễ gây hiểu lầm nếu Play đang chọn account khác.

## 13. Một tester có thể nhận sai versionCode vì track

Theo Play Console Help, thiết bị nhận **versionCode cao nhất vừa tương thích vừa được publish tới track mà user đủ điều kiện**. Điều kiện chi tiết và fallback trạng thái track cần được xem trong Console.

Ví dụ **giả định**:

```text
Internal track: versionCode 108
Production: versionCode 109
Tester đã opt-in internal track.
Tester hỏi vì sao đang thấy bản khác 108.
```

**Không kết luận tự động “Play bị cache hỏng”**. Kiểm:

- Tester đang eligible track nào và có bị xung đột opt-in không?
- Track được publish và version code nào đang active?
- Thiết bị có tương thích app bundle 108 không?
- Production/track fallback có shadow hoặc supersede bản đang thử không?
- App ID và installed versionCode hiện tại trên máy là gì?

Nếu tester không thể nhận version 108 theo chính sách track/version, **tạo kế hoạch test với versionCode cao hơn hợp lệ hoặc sửa eligibility/track**; không hướng dẫn thay đổi versionCode bằng cách sửa Play artifact đã phân phối.

## 14. Cấu hình Play testing track và tester access

Các bước logic (labels có thể khác theo UI Play Console):

```text
Play Console
  → Select app
  → Test and release → Testing → Internal testing
  → Testers → add email list/group + feedback channel
  → Releases → create release / upload signed AAB
  → Validate release notes + versionCode
  → Review / roll out / send for review as required
  → Check Publishing overview and effective availability
  → Copy opt-in link + Play Store listing link
```

Không đồng nhất **“Save” với “tester tải được”**: một số thay đổi cần publish/review workflow, và link có thể mất thời gian xuất hiện sau lần đầu. Đừng cam kết thời gian cố định cho tất cả tài khoản.

**Với internal testing:** Google Play Help nói track có thể phân phối nhanh và có ngoại lệ một số yêu cầu review/Data safety, **không có nghĩa được miễn trách nhiệm về dữ liệu**. Trước khi mở rộng production/closed cần hoàn thành đúng các khai báo bắt buộc áp dụng.

## 15. Xác nhận tester đã vào được track

Tester gửi **evidence không chứa account credentials**:

```text
Google Account được chọn trong Play: tester QA đã đăng ký
Opt-in page: hiển thị bạn đã tham gia chương trình thử nghiệm
Play Store: trang app Sổ Tay và nút Install/Update
Installation: completed
App: khởi động tới login/home
VersionCode: 108 (kiểm trong About hoặc thiết bị)
```

Nếu không vào được:

- Kiểm địa chỉ Google Account có trong testers list/Group.
- Kiểm đã tham gia Google Group trước khi opt-in nếu dùng Group.
- Kiểm bản release đã publish, link opt-in hoạt động.
- Kiểm app visibility/country và thiết bị tương thích.
- Kiểm track khác, versionCode mới hơn hoặc sản phẩm đã có từ production.
- Kiểm app ID/tester đang cài có khác do applicationIdSuffix.
- Không khắc phục bằng cách gửi debug APK rồi gắn nhãn “Play install PASS”.

## 16. Hướng dẫn cài đặt gửi cho tester — nội dung tối thiểu

Một hướng dẫn thân thiện nên nói:

1. **Bạn đang thử phiên bản nào** và phạm vi thử (ví dụ bản 108, internal testing).
2. **Ai đủ điều kiện**: Google Account phải nằm trong nhóm được mời.
3. Link **opt-in** và cách nhấn tham gia chương trình thử.
4. Link **Play Store** để cài/cập nhật, không tải file lạ.
5. Cách kiểm `versionCode` trong màn About của app hoặc từ thông tin QA được duyệt.
6. Cách đăng nhập demo **qua kênh nội bộ bảo mật**, không dán mật khẩu public.
7. Các tình huống cần chạy và thời lượng do QA phân công (không bịa deadline).
8. Cách gửi feedback, chụp ảnh quay màn hình, thông tin OS/thiết bị.
9. Lưu ý về reset dữ liệu giả, không dùng ghi chú cá nhân.
10. Kênh liên hệ khi login/Play install bị chặn.

**Hướng dẫn không nên yêu cầu tester tắt Play Protect, cài APK không rõ nguồn hoặc cấp quyền admin máy** chỉ để qua lỗi cấu hình track.

## 17. Khi nào là fresh install và khi nào là in-place update?

| Trường hợp | Mục tiêu | Không được làm |
|---|---|---|
| Fresh install từ Play | Kiểm tạo DB mới, onboarding/login, default permissions. | Gọi đây là “migration PASS”. |
| Update 107 → 108 qua Play | Kiểm Room migration, outbox tồn tại, session/WorkManager continuity. | Uninstall/clear storage trước update. |
| Cài app ID debug riêng | Smoke/debug nhanh không đụng bản Play. | Coi dữ liệu debug và release thuộc cùng sandbox. |
| Sideload APK ký khác app Play | Kiểm một kênh cài ngoài Play riêng. | Dùng lỗi signer mismatch làm lý do xóa dữ liệu để test update. |

Một tester cập nhật đúng package với signer tương thích **thường giữ dữ liệu app-private**, nhưng backup policy, storage và logic migration của app vẫn phải được kiểm; không chỉ dựa trên giả định Android “sẽ giữ dữ liệu”.

## 18. Khi debug APK chạy nhưng Play AAB khác

Nguyên nhân có thể:

- Release `minifyEnabled`/R8/reflection/serialization rules khác debug.
- App signing certificate từ Play khác debug/upload cert (OAuth, Maps, Firebase providers).
- Release network security config, endpoint hoặc feature flags khác.
- Dynamic feature modules hoặc language/ABI/density splits khác universal APK.
- App ID/manifest permissions/exported/provider authority khác.
- Play tracks/versionCode/eligibility không giống local test.
- Room migration chỉ chạy khi update từ bản cũ.
- WorkManager scheduler/Doze/background restrictions khác khi máy khóa hoặc app restart.

**Do đó:** bằng chứng debug test giúp điều tra nhanh nhưng **không được thế chỗ** bằng chứng đã cài và test bản được Play phân phối.

## 19. Thư mục bàn giao mẫu là ý tưởng tổ chức, không phải tệp phải sinh

Một bộ hồ sơ **khái niệm** có thể chứa:

```text
handoff-SOTAY-0.9.8/
  release-manifest.yaml
  tester-guide.vi.md
  reviewer-access.en.txt       # Không chứa secret công khai
  test-matrix.csv
  QA-signoff.md
  evidence-index.md
  bugs/
    BUG-101.md
  internal-artifacts/
    mapping.txt                # Kho private theo ACL
    release-aab-hash.txt
```

Đây là **cấu trúc đề xuất cho dự án thực**, không phải chỉ thị tạo file nào khác trong workspace. Trong STEP 4 Worker này, chỉ file bài học `notebook-capstone-010.md` được ghi và đúng field YAML `status` được cập nhật sau readback.

**Không đưa bản sao AAB/mapping/crash raw hoặc credentials vào một thư mục được public share** theo thói quen.

## 20. Mẫu release manifest gắn bằng chứng với một bản

```yaml
release:
  appName: "Sổ Tay"                  # App giả định
  applicationId: "com.example.sotay"
  versionCode: 108
  versionName: "0.9.8"
  variant: "prodRelease"
  releaseCandidate: "Beta 0.9.8-rc2"
  channel: "Google Play"
  track: "internal"
  sourceCommit: "<REAL_GIT_SHA>"
  ciRunId: "<REAL_CI_RUN_ID>"
  aabSha256: "<REAL_AAB_SHA256>"
  uploadCertFingerprint: "<PUBLIC_UPLOAD_CERT_SHA256>"
  playSigningCertFingerprint: "<PUBLIC_APP_SIGN_CERT_SHA256>"
  playReleaseReference: "<PLAY_CONSOLE_RELEASE_ID_OR_LINK>"
  playTesterOptInLink: "<RESTRICTED_OR_APPROVED_SHARE_LINK>"
  qa:
    planRevision: "QA-PLAN-REV-1"
    devices: ["D1", "D2"]
    evidenceIndex: "<PRIVATE_EVIDENCE_INDEX>"
    criticalCasesStatus: "NOT_YET_VERIFIED"
    decision: "PENDING_QA"
```

Tất cả giá trị trong dấu ngoặc nhọn, hash ký hiệu và tên ví dụ **phải thay bằng bằng chứng thật** khi áp dụng. Một manifest không có AAB hash, track/version hoặc nguồn QA thì không thể chứng minh tester đã kiểm đúng bản.

**Không đặt password demo, upload keystore, signing key, Play API service-account JSON hoặc token vào release manifest.**

## 21. Mẫu hướng dẫn gửi nhóm tester bằng tiếng Việt

Phần dưới đây là **mẫu nội dung bàn giao**, không có link hay credentials thật:

```text
CHƯƠNG TRÌNH: Sổ Tay — Kiểm thử beta (internal)
BẢN CẦN TEST: 0.9.8 / versionCode 108
PHẠM VI: đăng nhập demo, tạo/sửa ghi chú, lưu offline,
          khôi phục mạng, đồng bộ và bảo toàn dữ liệu.
ĐỐI TƯỢNG: thành viên QA trong danh sách Google Play.

A. CÀI ĐẶT
1. Trên điện thoại Android, mở Play Store bằng tài khoản Google
   đã được QA lead thêm vào danh sách tester.
2. Mở [OPT_IN_LINK_TỪ_PLAY_CONSOLE] và nhấn tham gia chương trình.
3. Mở [PLAY_STORE_LINK_TỪ_PLAY_CONSOLE].
4. Chọn Cài đặt/Cập nhật, chờ Play xác nhận thành công.
5. Vào Sổ Tay > Cài đặt > Thông tin phiên bản.
   Ghi lại versionCode. Mục tiêu của vòng này là 108.
6. Nếu thấy phiên bản khác, dừng tại bước này, không tự cài APK lạ.

B. DỮ LIỆU THỬ
7. Lấy tài khoản demo A/B qua kênh bảo mật đã được phân quyền.
8. Chỉ nhập nội dung tổng hợp như "Ghi chú kiểm thử A".
9. Không ghi tên, email, ảnh, số điện thoại thật vào app beta.

C. CHẠY TEST
10. Chạy các test case được giao theo mã TC-xxx.
11. Ghi Expected/Actual, PASS/FAIL/BLOCKED.
12. Ảnh/video phải có nhãn case ID, version, device;
    che email/token/note riêng tư trước khi chia sẻ.

D. PHẢN HỒI
13. Gửi bug theo mẫu BUG-xxx trên kênh [QA_BUG_CHANNEL].
14. Lỗi login/Play access: liên hệ [RELEASE_SUPPORT_CHANNEL].
15. Không uninstall/reset app khi đang làm test cập nhật dữ liệu.
```

**Cần thay** mọi placeholder bằng link/kênh được phép. Mẫu cố ý **không đặt mật khẩu trong nội dung gửi rộng**; mật khẩu/OTP reviewer có cách cấp riêng theo security policy.

## 22. Hướng dẫn truy cập cho người xét duyệt Google Play là tài liệu riêng

**Tester nội bộ** và **người xét duyệt Google Play** không nhất thiết là cùng nhóm.

Nếu app cần đăng nhập để xem ghi chú, Play Console **App access / Sign-in details** phải có tài khoản/hướng dẫn reviewer phù hợp, thường bằng **tiếng Anh**, tái sử dụng được, không phụ thuộc OTP tạm, khu vực hoặc paywall không thể vượt qua.

Một mẫu cực ngắn:

```text
Sign-in for app review:
1. Launch Sổ Tay.
2. Tap "Sign in with email".
3. Enter the dedicated review account credentials provided in App access.
4. Open Notes > N01 to review create, edit and local save.
5. Turn off network, edit N01, and observe the local-save state.
6. Restore network and observe synchronization.
7. Open Settings > Privacy Policy and Account deletion.

The review account has synthetic data and no administrative privileges.
No location restriction or time-limited one-time passcode is required.
```

**Không dán credentials thật vào tài liệu học, store listing công khai hay screenshot.** Một tài khoản reviewer bị xóa hoặc hết hạn có thể khiến xét duyệt bị chặn dù internal QA hoàn thành.

## 23. Tài khoản và fixture dữ liệu tổng hợp

Mẫu dữ liệu QA:

| Entity | Account A | Account B |
|---|---|---|
| Account key | `A` | `B` |
| Note key | `(A, N01)` | `(B, N01)` |
| Title | “Bản nháp A” | “Bản nháp B” |
| Body | “Nội dung thử nghiệm A” | “Nội dung thử nghiệm B” |
| Local revision | `7` | `2` |
| Sync state | `PENDING`, command `R1` | `SYNCED` |
| Permitted visibility | Chỉ session A | Chỉ session B |

**Cố ý dùng cùng noteId N01** để phát hiện truy vấn sai `WHERE noteId = ?` mà thiếu account scope.

Fixture phải có:

- Người chịu trách nhiệm seed/reset.
- Cách kiểm backend giả đã sẵn sàng.
- Policy TTL của test accounts không làm hỏng review giữa chừng.
- Không dùng dữ liệu của người dùng thực.
- Lệnh thao tác destructive tách môi trường/test account, không cho chạy trên tenant production.
- Chứng cứ kết quả server theo command ID đã redact.

Nếu case TC chỉ cần tạo ghi chú mới, chuẩn bị nội dung tổng hợp riêng để tránh nhiều tester ghi đè cùng fixture.

## 24. Một account dùng chung cho 20 tester có thể làm test không xác định

Giả sử 20 tester cùng vào user A, một người xóa N01 trong lúc người khác kiểm offline edit. Kết quả thất bại không phân biệt được bug sản phẩm với **test fixture bị cạnh tranh**.

Ba chiến lược:

1. **Mỗi tester có demo account riêng**: phù hợp test độc lập; lưu tên tài khoản trong kênh nội bộ có quyền.
2. **Seed có namespace theo test run**: mỗi run có note IDs/owner riêng nhưng giữ ít nhất một ca collision A/N01 và B/N01.
3. **Chia slot chạy trường hợp destructive**: QA lead khóa fixture/đặt barrier khi kiểm migration/xóa tài khoản.

Nên gắn `testRunId` và `fixtureRevision` vào evidence; không dùng thông tin cá nhân làm key. Khi reset fixture, đánh dấu các evidence cũ thuộc revision nào.

## 25. Cấu trúc mỗi test case cần đủ để người khác chạy lại

Một test case tốt có:

```text
ID / Title
Objective và requirement liên quan
Priority: P0/P1/P2 theo policy nội bộ
Preconditions: build, device, account, mạng, fixture, backend
Actions: số bước rõ thao tác
Expected: tín hiệu UI + Room/backend nếu cần
Evidence: screenshot, video, logs, query result đã redact
Result: PASS / FAIL / BLOCKED / NOT_RUN / N/A
Observed/Actual
Bug reference + owner
Run timestamp + test execution ID
```

**Test case không nên viết “đồng bộ thành công” mà bỏ cách quan sát backend ACK.** Đặc biệt khi người dùng thấy animation nhưng Worker chưa được OS lên lịch, kết luận phải khác.

## 26. Smoke tests bắt buộc sau cài Play

| Test ID | Thao tác trên Play-installed build | Expected | Evidence |
|---|---|---|---|
| **TC-001** | Cài qua Play bằng tester đã opt-in. | Package đúng, cài thành công. | Track/opt-in + Play install proof đã redact. |
| **TC-002** | Mở About/diagnostic screen. | `appId=com.example.sotay`, `versionCode=108`. | Screenshot About + device/OS metadata. |
| **TC-003** | Cold launch sau cài mới. | Mở tới màn login/home; không crash. | Video/screen + crash system check. |
| **TC-004** | Login demo A. | Session A vào Notes; không lấy dữ liệu B. | Screenshot Notes (dữ liệu giả). |
| **TC-005** | Mở/tạo/sửa note online. | Edit phản ánh đúng sau Room commit. | UI + DB/test helper evidence có quyền. |
| **TC-006** | Đóng/mở lại app. | Note đã commit còn tồn tại. | Before/after screenshot/video. |
| **TC-007** | Mở Settings → Privacy Policy. | Trang công khai truy cập được, không crash. | Screen recording đã redact. |
| **TC-008** | Kiểm accessibility cơ bản. | Controls có nhãn, focus không bị kẹt, font scale dùng được. | Semantics/QA notes + device config. |

**TC-001 và TC-002 là gate phân phối.** Nếu sai version, các testcase nghiệp vụ sau đó nên đánh `BLOCKED_WRONG_BUILD`, không tính PASS cho vòng 108.

## 27. Kịch bản kiểm lưu offline: local commit không chờ mạng

**TC-101 — Offline note edit**

**GIVEN:** A đã login hợp lệ trước đó, Room có A/N01 title “Bản nháp A”, ứng dụng mở được local data, test không có backend network.

**WHEN:**

1. Tắt mạng (Airplane mode/Wi-Fi + cellular phù hợp), xác nhận không có network usable.
2. Mở A/N01, đổi title thành “Bản nháp A — sửa offline”.
3. Chạm **Lưu** và quan sát UI.
4. Đóng màn chi tiết, quay lại danh sách.
5. Kết thúc process bình thường hoặc khởi động lại app theo cách test đã định, **không clear storage**.
6. Mở lại A/N01 khi vẫn offline.

**THEN:**

- Title mới hiện sau khi Room commit hoàn tất, kể cả khi mở lại.
- UI báo **“Đã lưu trên máy”/“Chờ đồng bộ”**, **không** báo “Đã đồng bộ” khi server chưa ACK.
- Outbox có R1 tương ứng owner A, trạng thái pending và payload/revision đúng contract.
- Ghi chú B/N01 không thay đổi.
- Không mất dữ liệu khi Compose recomposition hoặc process recreation.

**Evidence bắt buộc:** video UI trước/sau reopen + Room/outbox state từ test-only helper/DB assertion hoặc instrumentation evidence đáng tin. **Ảnh “Đã lưu” một mình không chứng minh Room transaction đã commit**.

## 28. Kịch bản kiểm WorkManager sau khi có mạng

**TC-102 — Restore network / sync pending**

**GIVEN:** TC-101 đã PASS, R1 đang PENDING với owner A, mạng đang offline.

**WHEN:**

1. Cho app vào background/foreground theo biến thể test được phân công.
2. Bật lại mạng; xác minh device có network và backend test reachable.
3. Để WorkManager chạy khi constraints/scheduler cho phép; không tự giả định chạy tức thời.
4. Quan sát trạng thái outbox/Room và backend ACK của R1.
5. Mở lại ghi chú từ UI.

**THEN:**

- R1 được xử lý với **credential A** và owner A.
- Chỉ sau ACK hợp lệ, outbox chuyển đúng trạng thái `ACKED`/`SYNCED`.
- Backend nhận đúng hiệu lực R1, dữ liệu server và local nhất quán.
- UI chuyển từ “Đã lưu trên máy” sang “Đã đồng bộ” đúng contract.
- Không ghi đè B/N01, không tạo command mới vô cớ.

**Evidence:** Worker/job ID, command ID, server receipt/ACK log đã redact, Room state và video UI; đánh dấu thời điểm theo UTC. Không đặt timeout “5 giây” làm tiêu chuẩn mặc định vì WorkManager chịu scheduling/Doze/constraints của OS.

## 29. Mất phản hồi sau server commit: test idempotency có điều khiển

**TC-103 — Timeout after commit** yêu cầu **test environment có fault injection**; tắt Wi-Fi ngẫu nhiên không thể chứng minh server đã commit nhưng response bị mất.

```mermaid
sequenceDiagram
    participant U as Compose UI
    participant R as Room outbox
    participant W as WorkManager
    participant S as Test backend
    U->>R: Save A/N01 + outbox R1 atomically
    W->>R: Claim R1 for account A
    W->>S: Upload R1 (idempotency key R1)
    S->>S: Commit R1 exactly once
    S--xW: Response intentionally dropped
    W->>R: Keep retryable R1 / unknown ACK
    W->>S: Retry R1 (same commandId)
    S->>S: Detect duplicate, no second effect
    S-->>W: Return same ACK for R1
    W->>R: Mark ACKed only for R1/A
```

**PASS nếu** server ledger có **một hiệu lực nghiệp vụ**, WorkManager retry **cùng R1** và Room áp ACK đúng owner/sequence; không tạo R2/R9 chỉ vì timeout.

**Không coi** “HTTP gửi hai lần” là lỗi khi idempotency đúng; lỗi nằm ở **hai hiệu lực** hoặc duplicate command. Không dùng production backend để cố tình drop response.

## 30. Đổi tài khoản A→B→A: test stale callback/Flow

**TC-104 — Session generation ownership**

**GIVEN:** A có A/N01 pending R1; B có B/N01 với title khác.

1. Login A, vào màn Notes.
2. Bắt đầu đồng bộ R1 và dùng fake barrier/test backend để giữ response.
3. Logout A; login B; vào B/N01.
4. Thả response callback của A/generation cũ.
5. Quan sát màn B, Room B/outbox, network request headers/auth.
6. Logout B; login lại A (generation mới), xác minh A/N01.

**THEN:** callback gen A cũ **không publish vào B hoặc A generation mới**, owner scope của mọi mutation đúng, token B không gửi R1 của A, dữ liệu B/N01 còn nguyên.

**Evidence:** deterministic test harness/log scope pseudonymous, UI video và DB/backend assertions. **Không chỉ dựa vào hai ảnh màn hình** để khẳng định async race không xảy ra.

## 31. Kịch bản cập nhật từ bản cũ qua Play, không uninstall

**TC-105 — In-place upgrade 107 → 108**

Tiền điều kiện:

- Bản `versionCode=107` có thể cài hợp lệ qua **Play track**/đường phân phối đủ điều kiện, cùng package/signing identity.
- Room schema cũ được seed với A/N01, B/N01 và pending R1.
- Có tài khoản/thử nghiệm độc lập; không dùng dữ liệu cá nhân.

Bước:

1. Cài bản **107** từ Play, đăng nhập A/B và seed dữ liệu.
2. Ghi lại data fixtures/DB schema và pending R1.
3. Không gỡ app, không clear data/storage.
4. Đảm bảo track cung cấp **108** cho cùng tester/device, nhấn Update trong Play.
5. Launch app 108, để Room migrations chạy.
6. Kiểm A/N01 và B/N01 đều tồn tại đúng owner; R1 còn nguyên pending/được xử lý đúng policy.
7. Bật mạng, cho R1 retry/ACK; kiểm server không double apply.
8. Kiểm prefs/session/attachments và WorkManager behavior liên quan.

**PASS khi** app update in-place được, migration không mất/cross-account data, R1 xử lý đúng. **Bị chặn signer mismatch** là lỗi đóng gói; **không uninstall để đổi thành fresh install và gọi migration PASS**.

## 32. Tạo app snapshot/bằng chứng migration từ đúng phiên bản

Một mẫu so sánh **synthetic counts**, không là dữ liệu thật:

| Chỉ số | Trước update bản 107 | Sau update bản 108 | Kỳ vọng |
|---|---:|---:|---|
| Notes owner A | 2 | 2 | Không giảm ngoài migration policy. |
| Notes owner B | 1 | 1 | Không đổi. |
| A/N01 title | “Bản nháp A” | “Bản nháp A” | Bảo toàn. |
| B/N01 title | “Bản nháp B” | “Bản nháp B” | Bảo toàn. |
| R1 pending | 1 | 1 trước khi sync | Không tự biến mất. |
| R1 server effects sau retry | 0 → 1 | 1 | Không tạo hiệu lực thứ hai. |

**Số trên chỉ để minh họa kết quả kỳ vọng theo fixture**, không phải quy định ứng dụng phải luôn có 2 note A. Nếu migration hợp lệ có chuyển đổi dữ liệu, ghi rõ phép biến đổi mong đợi.

Để chứng minh một bản update thật, lưu **bằng chứng build 107 trước update và build 108 sau update**, cùng installer path/track; chỉ “trước/sau cùng một màn” không phân biệt được fresh install có seed lại.

## 33. Process death, force-stop, reboot và WorkManager

Đặt ca riêng để không đánh đồng:

| Trường hợp | Đặc điểm kiểm |
|---|---|
| Activity recreation/rotation | Compose/StateFlow/Room view-state bền, tránh double enqueue. |
| App process bị hệ thống giết | Room/outbox vẫn bền; khi tiến trình khởi động lại, UI nạp từ DB. |
| Người dùng **Force stop** trong Settings | Android có cơ chế giới hạn background work sau force-stop; **không hứa** Worker chạy tự động trong lúc app còn bị force-stop. |
| Device reboot | WorkManager có cơ chế scheduling/rescheduling phù hợp hệ thống nhưng phải test theo constraints và phiên bản. |
| Network mất giữa upload | Outbox vẫn retryable, idempotency bảo vệ server. |
| App cập nhật version mới | Kiểm DB/work state sau update, không suy từ clean start. |

**TC-106** nên có điều kiện tái hiện riêng từng dòng; chỉ đánh PASS khi hành vi được quan sát theo Android lifecycle/runtime thật. Không dùng `adb shell am force-stop` rồi tuyên bố “đã mô phỏng process kill thông thường”.

## 34. Thời điểm và điều kiện đồng bộ: đo đúng

Người dùng nhìn “chậm sync” có thể do:

```text
t_local_commit
   └─ offline waiting
       └─ WorkManager scheduling/constraints waiting
           └─ network request
               └─ backend process/ACK
                   └─ Room ACK transaction
                       └─ UI observation
```

Nên đo riêng:

- `t_save_local`: từ thao tác Save tới Room commit/`SavedLocally`.
- `t_pending_wait`: thời gian chưa có mạng hoặc chưa đủ constraints.
- `t_schedule`: delay từ constraints satisfied đến Worker start (nếu đo được).
- `t_http_ack`: request/response hợp lệ.
- `t_ack_commit`: ghi ACK vào Room và giảm pending count.
- `t_ui_synced`: UI quan sát trạng thái đã đồng bộ.

Không dùng một tổng thời gian 9 phút để kết luận backend HTTP chậm 9 phút; có thể chờ mạng/scheduler 8 phút 59 giây.

## 35. Permission và thông báo trên bản Play

Một bản release có thể khác debug về:

- Runtime notification permission trên Android hỗ trợ (ví dụ `POST_NOTIFICATIONS` trên Android 13+ nếu app muốn gửi notification thường).
- Android 12+ component exported/intent filter requirements.
- Background execution restrictions, foreground service types và channel settings.
- Quyền camera/microphone/location **chỉ nếu app thật sự sử dụng**.
- Khi người dùng từ chối permission, UI phải có fallback phù hợp.

**TC-107** thử grant/deny permission trên thiết bị phù hợp, không ép tester cấp mọi quyền. Nếu ứng dụng không gửi notification, không thêm kiểm `POST_NOTIFICATIONS` thành bắt buộc chỉ vì app Android.

Bằng chứng đủ: Android API level, trạng thái permission, thao tác, kết quả UI/notification; không chỉ screenshot màn Settings sau khi cấp quyền.

## 36. Deep links, share/export và dữ liệu riêng tư

Nếu Sổ Tay hỗ trợ mở ghi chú từ link hoặc chia sẻ ra ứng dụng khác:

- Test deep link vào note thuộc account hiện tại.
- Khi B mở link của A/N01, phải nhận phản hồi từ chối/không tìm thấy, không render title A.
- Nếu share/export, dùng `content://` qua FileProvider hoặc cơ chế an toàn phù hợp; không xuất raw app-private file path.
- Chia sẻ phải là thao tác user-intended, không tự broadcast note nội dung vào logs.
- Kiểm tạm cấp quyền đọc URI và thời hạn/revocation phù hợp Android.
- Kiểm app nhận share ở thiết bị QA không nhầm app giả mạo.

Đây là **ca điều kiện**: nếu app không có chức năng export/deep link, đánh `NOT_APPLICABLE` có lý do, không giả định tất cả ứng dụng có.

## 37. Kiểm accessibility của Compose trên bản Play

**TC-108 — Accessibility basic**

1. Bật TalkBack trên thiết bị QA được cấp, hoặc dùng Compose semantics test/instrumentation tương ứng.
2. Mở Notes, chọn N01, vào Edit.
3. Kiểm text field, nút Save, trạng thái sync có labels hữu ích.
4. Tăng font scale, kích thước chữ lớn; thao tác vẫn nhìn/chạm được.
5. Thử điều hướng bằng keyboard/switch nếu thuộc device matrix.
6. Kiểm contrast, focus order, target size theo tiêu chí sản phẩm.

**Không suy “Android Lint PASS = toàn bộ Compose accessibility PASS”**. Một screenshot có vẻ đẹp cũng không chứng minh người dùng TalkBack nhận được state change.

Evidence cần nêu API/thiết bị, font scale, screen reader setting, trường hợp PASS/FAIL và video/test assertion phù hợp.

## 38. Kiểm hiệu năng của release-like thay vì debug profiler

**TC-109 — Performance evidence**

- Chọn workload rõ: cold startup sau fresh install, cuộn danh sách 1.000 notes synthetic, lưu local, scroll khi sync đang chạy.
- Dùng Macrobenchmark/FrameTimingMetric/StartupTimingMetric hoặc thiết bị đo phù hợp, **không dùng debugger đang pause làm số performance production**.
- Ghi variant, versionCode, device/API/refresh rate, ART/Baseline Profile state, cache/thermal/network, iterations, p50/p95 và data seed.
- Nếu benchmark chạy variant profileable **khác** AAB Play được giao, phải **nêu khác biệt và kiểm release artifact thực** trước kết luận.
- Đừng đưa một số single-run “500ms” mà không ghi phương pháp.
- Performance gate có ngưỡng **do nhóm định nghĩa**, không bịa “Google Play bắt buộc cold start dưới X ms”.

Đối với bài bàn giao này, evidence có thể là báo cáo benchmark riêng có revision/commit và kết quả, **không cần để mọi tester không chuyên tự chạy Macrobenchmark**.

## 39. Privacy Policy, Data safety, xóa tài khoản và App access

**TC-110 — Privacy/Reviewer access**

Nếu app có đăng nhập và đồng bộ dữ liệu:

1. Privacy Policy public URL hoạt động, không login/PDF/geofence; trong app có link/text theo policy.
2. Data safety được đối chiếu với SDK, backend, dữ liệu rời thiết bị qua WorkManager; Room local-only và server upload khác nhau.
3. App có account creation thì phải kiểm đường yêu cầu xóa trong app và web resource theo yêu cầu Play áp dụng.
4. Reviewer credentials riêng, synthetic, reusable; sign-in details tiếng Anh và đủ đường vào các màn chức năng bị hạn chế.
5. Không hiển thị hoặc gửi note A sang B trong mọi session.
6. Testers không được cấp signing keys/Play Console admin/production server credentials.
7. Việc thu crash logs/telemetry qua SDK phải phù hợp privacy declarations/consent và data minimization.

**Không gắn nhãn “Privacy PASS” chỉ vì link policy mở được**; phải có cả bằng chứng về code/SDK/backend và các declaration liên quan.

## 40. Play pre-launch report hỗ trợ nhưng không thay manual QA

Google Play có **pre-launch report** cho một số bản thử, giúp kiểm tự động trên thiết bị của dịch vụ:

- Stability: crash/ANR trong quá trình crawler chạy.
- Performance: các quan sát được báo theo thiết bị/đường chạy.
- Accessibility: những vấn đề có thể phân tích tự động.
- Screenshots và các thông tin kiểm tra khác tùy dịch vụ/cấu hình.

Theo Play Console Help, có thể xem **Pre-launch report → Overview/Details**, báo cáo theo ngôn ngữ và deep link nếu được cấu hình. Có lúc báo cáo đang chạy/chạy lỗi; **không xem tình trạng “chưa có report” là PASS**.

**Giới hạn thực tế:** crawler không mặc nhiên login vào demo tenant đúng hướng dẫn, gây fault injection network sau server commit, hay kiểm toán outbox owner/ACK. Báo cáo này là **một nguồn evidence bổ sung**, không thay TC-101/102/103/104/105.

Nguồn: [Play Console — Use a pre-launch report](https://support.google.com/googleplay/android-developer/answer/9842757).

## 41. Evidence không phải là “đính kèm một ảnh bất kỳ”

Một evidence hữu ích trả lời được:

- **Ai** chạy testcase (tester ID nội bộ, không cần email thật)?
- **Cái gì** được kiểm (test case/requirement ID)?
- **Bản nào** (application ID, versionCode, track, release reference)?
- **Ở đâu** (device model/API/ABI, locale, network state)?
- **Khi nào** (UTC timestamp và test run ID)?
- **Các bước nào** đã thực hiện; kết quả mong đợi và thực tế?
- **Nguồn chứng cứ nào** (UI screenshot, instrumentation assertion, Room query, server ledger, Crash/ANR report)?
- **Có thể tái hiện** với seed/fixture version nào?
- **Ai review** và kết luận kết quả có đáp tiêu chí không?

Đừng coi ảnh đẹp của màn danh sách ghi chú là evidence cho **mọi** tầng. Nó chứng minh một trạng thái hiển thị, **không trực tiếp chứng minh** persistence/authorization/idempotency.

## 42. Mẫu QA execution record có thể tái lập

```yaml
qaExecution:
  runId: "QA-108-D1-20261215-01"   # ID giả định
  caseId: "TC-102"
  requirementId: "SYNC-ACK-01"
  testerId: "QA-07"                  # Pseudonym, không email cá nhân
  executionTimeUtc: "<ISO-8601-UTC>"
  app:
    applicationId: "com.example.sotay"
    versionCode: 108
    versionName: "0.9.8"
    channel: "Google Play"
    track: "internal"
    releaseManifestRef: "<PRIVATE_RELEASE_RECORD>"
  device:
    deviceId: "D1"
    androidApi: 34
    abi: "arm64-v8a"
    locale: "vi-VN"
  fixture:
    revision: "fixture-A-B-01"
    ownerScope: "A"
    noteKey: "A/N01"
    commandId: "R1"
  conditions:
    networkBefore: "offline"
    networkAfter: "online"
    workConstraints: "network required"
  expected: "Exactly one backend effect, R1 ACK, UI Synced"
  actual: "<fill-after-execution>"
  status: "NOT_RUN"
  evidence:
    ui: "<REDACTED_SCREEN_RECORDING_REF>"
    roomOutbox: "<PRIVATE_DB_ASSERTION_REF>"
    serverAck: "<REDACTED_BACKEND_LEDGER_REF>"
  issueRef: null
  reviewer: "<QA_LEAD_ID>"
```

**Không gửi mẫu này như một kết quả PASS thật**: trường `status: NOT_RUN` được cố ý đặt để tránh hiểu lầm. Nếu người chạy chưa có quyền xem backend ledger, ghi `BLOCKED_EVIDENCE_MISSING` hoặc yêu cầu backend owner cung cấp evidence; không tự điền PASS.

## 43. Định nghĩa rõ PASS, FAIL, BLOCKED, NOT_RUN, N/A

| Trạng thái | Khi nào dùng | Có tính là đạt gate? |
|---|---|---|
| **PASS** | Đã thực hiện đủ steps, observed đúng expected, bằng chứng phù hợp. | **Có**, trong scope/phiên bản đã đo. |
| **FAIL** | Đã chạy, hành vi thực khác expected; có evidence/bug. | **Không**. |
| **BLOCKED** | Không thể chạy/không thể kết luận vì sai build, login lỗi, thiếu quyền, server down hoặc thiếu evidence bắt buộc. | **Không**. |
| **NOT_RUN** | Chưa chạy testcase. | **Không**. |
| **NOT_APPLICABLE** | Tính năng không có trong phiên bản này và đã được phê duyệt loại trừ. | Không tính PASS; loại khỏi mẫu số theo policy có lý do. |

**Ví dụ:** TC-103 không có fault-injection backend để drop ACK thì **BLOCKED**, không phải PASS vì người dùng thấy note được đồng bộ bình thường.

Khi tổng hợp “18/20 PASS”, phải nêu **20** gồm bao nhiêu NOT_RUN/BLOCKED/N/A, không dùng phần trăm khiến người xem hiểu sai coverage.

## 44. Mỗi dạng chứng cứ chỉ có phạm vi chứng minh nhất định

| Dạng chứng cứ | Chứng minh tốt | Không đủ để khẳng định |
|---|---|---|
| Play install screenshot | App hiện trên Play/đã cài trong một tài khoản/thiết bị. | Mọi tester đủ quyền, đúng AAB hash đã build. |
| In-app About screenshot | Version/build identity **theo thông tin app hiển thị**. | Installer nguồn Play chắc chắn, signer hợp lệ nếu app tự hiển thị sai. |
| `dumpsys package` trên thiết bị QA | Package/version/split/installation metadata hệ thống cung cấp. | Thông tin server sync hoặc artifact hash AAB giống APK splits. |
| Video Save offline | UI phản ánh thao tác theo trình tự. | Room commit bền nếu chưa reopen/assert DB. |
| Room transaction test | Local persistence/outbox state theo DB. | Backend đã ACK đúng. |
| WorkManager `SUCCEEDED` | Worker runtime đạt trạng thái thành công theo code. | Server không double apply hoặc owner đúng nếu test không assert. |
| Backend ledger/test API | Command receipt, số hiệu lực, owner từ server. | UI người dùng đã cập nhật nếu không có UI evidence. |
| Macrobenchmark report | Timing distribution trong thiết bị/workload đã định. | Hiệu năng tất cả thiết bị/người dùng. |
| Android vitals/Crashlytics | Signals crash/ANR trong scope đã thu. | Không có bug khi chưa đủ sample/retention/coverage. |

**Chiến lược tốt:** dùng **nhiều nguồn độc lập** cho một bất biến P0 (ví dụ UI + Room + backend) thay vì tăng số screenshot giống nhau.

## 45. Kiểm build đang cài trên thiết bị thật

Trên thiết bị QA đã kết nối ADB, có thể thu package metadata:

```bash
adb devices
adb shell dumpsys package com.example.sotay
adb shell pm path com.example.sotay
```

Dùng output có versionCode, split APK paths và trạng thái package, đối chiếu App info/About và release manifest. Có thể lọc output trong shell theo môi trường nhưng không cần đưa toàn bộ `dumpsys` vào bug ticket.

**Chú ý:**

- `dumpsys` có thể chứa các metadata khác; chỉ trích xuất field cần thiết và redact trước chia sẻ.
- Tên split APK do Play tạo **không bằng** tên file AAB upload.
- Trạng thái installer/install source tùy OS và phương thức cài; có thể giúp xác nhận nguồn nhưng không phải một chứng cứ bảo mật độc lập bất khả giả mạo.
- Với tester không có ADB, dùng ảnh **Play opt-in/installation + About version**, còn release manager đối chiếu console.
- Nếu màn About hiển thị `versionName` mà không có `versionCode`, cân nhắc thêm trường build number **ở build thử** để QA tránh chọn nhầm version.

**Không lưu `adb bugreport` nguyên file lên kênh public**: bugreport có thể chứa private/device data.

## 46. Bảng traceability: yêu cầu → ca kiểm → bằng chứng

| Requirement ID | Ý nghĩa | Ca kiểm | Evidence bắt buộc | Độ ưu tiên |
|---|---|---|---|---|
| `REL-INSTALL-01` | Tester cài đúng bản Play. | TC-001, TC-002 | Opt-in + install/version/track. | P0 |
| `LOCAL-01` | Room commit khi offline. | TC-101 | Reopen + Room/outbox assertion. | P0 |
| `SYNC-ACK-01` | Sync chỉ hoàn thành sau ACK. | TC-102 | Backend ACK + Room + UI. | P0 |
| `SYNC-IDEMP-01` | Retry R1 không double apply. | TC-103 | Fault injection + ledger. | P0 |
| `SCOPE-01` | Không rò A/N01 sang B/N01. | TC-104 | Session race assertions + DB. | P0 |
| `MIGRATION-01` | Update Play giữ data. | TC-105 | Version 107→108 + snapshot DB. | P0 |
| `LIFECYCLE-01` | State bền qua process recreation. | TC-106 | Reopen/DB, OS condition. | P1 |
| `UX-A11Y-01` | UI dùng được với accessibility. | TC-108 | Device/semantics result. | P1 |
| `PERF-01` | Release đạt performance gate đã duyệt. | TC-109 | Benchmark/metadata/range. | P1 |
| `PRIVACY-01` | Policy/deletion đúng thực tế. | TC-110 | In-app/web/backend evidence. | P0 nếu liên quan dữ liệu nhạy cảm |

**Không tự biến bảng này thành bằng chứng đã PASS.** Đây là **coverage plan**; trạng thái chỉ được điền sau thực thi.

## 47. Thu evidence mà không làm lộ thông tin

Quy trình ghi hình/thu logs:

1. Dùng tài khoản demo A/B và note body giả.
2. Tắt hoặc redact notification pop-ups chứa email/OTP của người thật trước screen recording.
3. Chụp màn version, test step và result; không chụp plaintext password.
4. Log correlation/command IDs, không dump OAuth token, Authorization header, Room user data thật.
5. Chỉ trích phần stack/trace cần thiết; raw `adb bugreport`, Crashlytics exports và DB snapshots ở kho hạn chế quyền.
6. Dùng timestamp/ID bền để link evidence; tránh đặt tên file theo email tester.
7. Áp retention và quyền truy cập phù hợp dữ liệu thử và chính sách tổ chức.
8. Nếu accidentally exposed secrets, lập sự cố, revoke/rotate và rà event logs; không đơn thuần xóa ảnh rồi coi là xong.

**Không gửi Android signing keystore, upload key hoặc Play Console service-account JSON cho tester** để “xác minh chữ ký”. Public certificate fingerprint/hash đã đủ cho mục đích kiểm identity phù hợp.

## 48. Có thể tự động hóa QA gate mà không giả vờ đã chạy

Một pipeline **ý tưởng**:

```text
CI compile + Android Lint + JVM unit tests
    ↓
Build signed release-like AAB + archive hash/mapping
    ↓
Upload test track bằng workflow bảo vệ (khi được duyệt)
    ↓
Play version/track/eligibility validation
    ↓
Instrumentation/Room/WorkManager deterministic tests
    ↓
Device smoke + manual accessibility/privacy review
    ↓
Gather case evidence and triage failures
    ↓
Independent QA sign-off and release owner decision
```

Chỉ automation được những gì có test harness/môi trường tương ứng. Các bước cần quyền Play release **không nên nằm trong workflow pull request không tin cậy**.

Ví dụ một Kotlin assertion thuần để kiểm **bản test metadata** (không truy Play thật):

```kotlin
data class TestedRelease(
    val applicationId: String,
    val versionCode: Long,
    val track: String,
    val artifactSha256: String
)

fun matchesHandoff(
    actual: TestedRelease,
    planned: TestedRelease
): Boolean =
    actual.applicationId == planned.applicationId &&
    actual.versionCode == planned.versionCode &&
    actual.track == planned.track &&
    actual.artifactSha256 == planned.artifactSha256
```

`artifactSha256` ở đây là **release manifest reference** đã liên kết với bản Play, **không phải SHA của APK splits đọc từ thiết bị**. Không kỳ vọng device reports tự cung cấp AAB SHA; người viết QA run phải lấy provenance đó từ hệ thống phát hành tin cậy.

Một test nên **fail-closed** khi không xác định được artifact/track, thay vì “tạm coi versionName trùng là đúng”.

## 49. Mẫu bug report giúp developer tái hiện

```text
BUG ID: BUG-101
Title: R1 marked Synced before server ACK after network restoration
Severity: P0 (theo policy nội bộ)
Case: TC-102 / Requirement SYNC-ACK-01
Run: QA-108-D1-20261215-01 (ví dụ)

Build:
  appId=com.example.sotay
  versionCode=108, versionName=0.9.8
  track=internal, artifact=release manifest H108
Environment:
  Device D1, Android 14, arm64-v8a
  Account A (synthetic), note A/N01, command R1
  Network offline → online
Steps:
  1. Edit A/N01 offline; Save.
  2. Reopen; observe SavedLocally/PENDING.
  3. Restore network; capture Worker/server ACK states.
Expected:
  UI Synced only after valid backend ACK for R1/A.
Actual:
  UI showed Synced while ledger still had no ACK for R1.
Evidence:
  [EVID-UI-101], [EVID-ROOM-101], [EVID-BE-101] (private refs)
Reproducibility:
  3/3 controlled runs (giả định minh họa)
Ownership:
  Android sync + backend
Status:
  OPEN; NO-GO pending fix
```

**Đây là bug mẫu, không phải lỗi thật.** Lỗi cần có dữ liệu observed; không gắn `3/3` nếu chưa chạy 3 lần. Tránh đưa user data/cert/token thật vào ticket hoặc màn quay.

## 50. Khi có hotfix: build mới phải được kiểm lại

Ví dụ bug `BUG-101` được sửa trong commit `C109`, phát bản `versionCode=109`:

1. Developer viết regression test cho ACK owner/sequence và UI state, có kiểm trường hợp callback cũ.
2. CI compile/lint/unit/integration green ở commit C109.
3. Release workflow tạo AAB mới, lưu **hash mới** và mapping tương ứng.
4. Upload test track với versionCode hợp lệ (không reuse release 108 đã publish).
5. Đảm bảo tester thực sự nhận **109**, không còn 108 do track/version eligibility.
6. Chạy lại testcase bị ảnh hưởng TC-102/103/104/105 và smoke tối thiểu.
7. Liên kết BUG-101 → code change → test evidence 109 → QA sign-off.
8. Theo dõi crash/ANR của **cả 108 và 109** nếu bản cũ còn lưu hành.

**Không lấy evidence PASS của bản 108 để tự chứng nhận bản 109**. Có thể reuse test plan và fixture, nhưng **execution/evidence phải mới hoặc có rationale kiểm thay đổi với người phê duyệt**.

## 51. Tiêu chí nghiệm thu GO/NO-GO cho bản thử

Một bộ quy tắc **nội bộ minh họa**:

| Gate | Yêu cầu | Không đạt thì |
|---|---|---|
| **G01** | AAB đúng app/variant/version/track, từ commit đã CI pass, provenance rõ. | **NO-GO**. |
| **G02** | Ít nhất tester mục tiêu cài được từ Play, xác minh đúng versionCode. | **NO-GO** nếu chưa kiểm đường phân phối. |
| **G03** | Login demo và core Notes/Save hoạt động. | **NO-GO** nếu blocker. |
| **G04** | Offline local commit bền sau reopen. | **NO-GO** nếu có mất dữ liệu. |
| **G05** | ACK owner/sequence và WorkManager retry/idempotency đúng. | **NO-GO** nếu có double apply/lẫn tài khoản. |
| **G06** | Play update 107→108 giữ Room/outbox hợp lệ nếu release là update. | **NO-GO** nếu migration thất bại. |
| **G07** | Không có rò private notes/tokens/credentials trong UI/log/evidence. | **NO-GO** khi có privacy/security issue. |
| **G08** | Required privacy policy/Data safety/App access đáp thực tế theo phạm vi áp dụng. | **NO-GO** nếu thiếu khai báo bắt buộc. |
| **G09** | Crash/ANR, accessibility, performance đạt các gate đã duyệt theo thiết bị/coverage. | **NO-GO** nếu P0/P1 còn mở; P2 xử lý theo phê duyệt. |
| **G10** | Các testcase bắt buộc có status **PASS**, evidence và reviewer. | **NO-GO** khi còn BLOCKED/NOT_RUN ở case bắt buộc. |

Đây không phải ngưỡng chính thức của Google Play. **Không dùng “CONDITIONAL GO” để chấp nhận mất dữ liệu, lộ tài khoản, thiếu signing provenance hoặc reviewer không thể đăng nhập** chỉ vì deadline.

## 52. Mẫu biên bản bàn giao và sign-off

```text
HANDOFF ID: SOTAY-BETA-0.9.8-108
Distribution: Google Play / Internal testing
Release artifact: H108 (demo marker; replace with real SHA-256)
Source revision: C108 (demo marker)
Track availability: [VERIFIED/NOT_VERIFIED]
Tester opt-in/access: [VERIFIED/NOT_VERIFIED]
Test plan: QA-PLAN-REV-1
Execution runs: [link to private QA evidence index]
P0 cases: [PASS/FAIL/BLOCKED/NOT_RUN]
P1 cases: [PASS/FAIL/BLOCKED/NOT_RUN]
Open bugs: [BUG IDs and owners]
Privacy/App access: [evidence or blocker]
Pre-launch report: [result/ref/NOT_AVAILABLE]
Crash/ANR status: [result/ref/NOT_AVAILABLE]
Known limitations: [explicitly listed]
QA lead review: [name/role and decision]
Release owner decision: [GO/NO-GO/PENDING]
Approval timestamp UTC: [actual timestamp]
Next action: [expand closed test / fix / retest]
```

**Quan trọng:** một biên bản có ô `PENDING` không phải là giấy chứng nhận PASS. Quyền phê duyệt phải rõ, và quyết định được lưu trên hệ thống/team channel kiểm toán được.

## 53. Bàn giao sau QA: đừng bỏ qua vòng phản hồi

Sau khi gửi bản thử:

- Chỉ định người nhận và phản hồi mỗi blocker; không để bug “không ai sở hữu”.
- Theo dõi nhóm tester eligible vs opted-in vs installed vs actually executed tests.
- Thu feedback ở kênh đã khai trong Play Console hoặc hệ thống QA.
- Phân loại crash/ANR theo app version/OS/ABI, tránh gộp tất cả bản.
- Giữ mapping.txt đúng bản nếu dùng R8 để giải mã stack trace về source đúng commit.
- Giữ kênh hỗ trợ account demo, không ngừng backend review giữa chừng.
- Không promote production nếu evidence chỉ thuộc một thiết bị/debug APK.
- Khi kết thúc thử nghiệm, thông báo chính sách reset/xóa dữ liệu demo và cách opt-out test theo Play.
- Không hứa người dùng sẽ được cập nhật trong một số phút cố định; tính khả dụng phụ thuộc Play state/account/device.

**Mục tiêu bàn giao:** vòng phản hồi giúp nhóm ra quyết định dựa trên evidence, không chỉ thu câu “em test ổn”.

## 54. Những anti-pattern bàn giao phổ biến

| Anti-pattern | Vì sao sai | Cách làm đúng |
|---|---|---|
| “AAB build SUCCESS nên QA PASS.” | Build không chứng minh install/logic. | Test Play-installed artifact. |
| “Gửi file .aab để tester cài.” | AAB không cài bằng Android installer. | Opt-in/Play Store link hoặc bundletool local nếu đó là mục tiêu riêng. |
| “Email đã thêm list thì chắc vào được.” | Cần opt-in đúng account, app/track available. | Xác nhận opt-in/installed version. |
| “Tester cài 109 nhưng test plan ghi 108, vẫn tính PASS.” | Sai artifact. | BLOCKED_WRONG_BUILD; đổi kế hoạch/track. |
| “Đưa APK debug để thay test Play.” | Khác signing/R8/SDK/splits/track. | Smoke Play-generated build. |
| “Xóa app trước khi test migration.” | Mất DB/outbox cũ. | Update in-place cùng package/signature. |
| “Ảnh nút Lưu chứng minh DB đã commit.” | UI có thể báo sớm. | Reopen/Room assertion. |
| “Worker SUCCEEDED chứng minh server xử lý một lần.” | Retry/ACK có thể sai. | Backend ledger + idempotency test. |
| “Tắt Wi-Fi rồi bật lại đủ test timeout sau server commit.” | Chưa điều khiển điểm drop response. | Fault injection ở backend/proxy. |
| “Một account A cho mọi tester.” | Fixture race gây không xác định. | Account riêng/testRun namespace. |
| “QA ghi PASS dù backend down.” | Test chưa có kết quả. | BLOCKED/infra issue. |
| “Không có Play pre-launch report là PASS.” | Chưa có evidence. | NOT_AVAILABLE/BLOCKED theo gate. |
| “Crash nhóm giảm sau mapping nên fix hiệu quả.” | Grouping thay đổi không đồng nghĩa event/user giảm. | So crash rate theo version/cohort. |
| “Đưa token vào ảnh để dev tái hiện.” | Lộ secret. | Synthetic data + redact + correlation ID. |
| “Gửi reviewer account admin production.” | Rủi ro quyền cao. | Demo restricted tenant. |
| “Mượn QA PASS bản 108 cho hotfix 109.” | Artifact mới có thể khác hành vi. | Retest scoped + smoke bản 109. |

## 55. Ma trận 40 tình huống thử bàn giao

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **H01** | Tester được thêm vào internal list. | Có quyền theo track, chưa tự coi đã opt-in. |
| **H02** | Tester chưa nhấn opt-in. | Không đánh install PASS; hướng dẫn tham gia. |
| **H03** | Google Play đang chọn account khác. | Đổi sang account được mời, test lại. |
| **H04** | Track release ở draft/pending. | Link có thể chưa dùng được; chờ publish theo policy. |
| **H05** | Tester thấy bản khác 108. | Kiểm versionCode/track/fallback/eligibility, BLOCKED. |
| **H06** | App bundle không tương thích ABI/minSdk. | Ghi device not eligible, sửa matrix/cấu hình. |
| **H07** | Cài APK debug thay Play. | Không tính Handover Play install PASS. |
| **H08** | Play install đúng, About=108. | Lưu cả evidence Play/track/version. |
| **H09** | Không có demo account hoạt động. | BLOCKED, release owner/backend xử lý. |
| **H10** | Hai tester ghi cùng A/N01. | Phát hiện fixture contention, tách test runs. |
| **H11** | Note save online. | Local commit và UI đúng. |
| **H12** | Note save offline. | Room commit, outbox pending, UI SavedLocally. |
| **H13** | Reopen khi offline. | Note tồn tại, pending không biến mất. |
| **H14** | Restore network. | WorkManager/ACK đúng khi scheduler chạy. |
| **H15** | Server commit rồi drop response. | Retry same R1, một hiệu lực backend. |
| **H16** | ACK khác owner/command. | Từ chối, không đổi B/N01. |
| **H17** | A→B→A và callback cũ đến. | UI/DB owner scope không rò. |
| **H18** | A logout khi R1 pending. | Worker không gửi R1 bằng token B. |
| **H19** | App process recreation. | Room/outbox bền, không double enqueue. |
| **H20** | Force-stop trong Settings. | Không kỳ vọng WorkManager chạy khi còn force-stop. |
| **H21** | Thiết bị reboot. | Kiểm rescheduling/constraints, không suy từ normal restart. |
| **H22** | Update Play từ 107 lên 108. | In-place migration, không uninstall. |
| **H23** | APK local signer khác Play. | Không gỡ app có dữ liệu; ghi packaging blocker. |
| **H24** | Room migration đổi schema. | Data transforms đúng fixture/owner. |
| **H25** | Permission notification denied. | UI fallback, không ép user cấp quyền. |
| **H26** | Deep link note của A trong session B. | Không hiện nội dung riêng tư A. |
| **H27** | Compose font scale lớn. | Không mất thao tác Save, label đọc được. |
| **H28** | TalkBack đọc nút Save. | Semantics/accessibility đúng. |
| **H29** | Scroll trong lúc sync. | Perf evidence riêng release-like. |
| **H30** | Play pre-launch report có issue. | Triage với manual/instrumentation evidence. |
| **H31** | Crash xảy ra ở app 108 minified. | Mapping đúng 108, không dùng mapping 109. |
| **H32** | Privacy URL cần login. | FAIL review/privacy; sửa public access. |
| **H33** | Data safety không khai sync server. | NO-GO nếu sai dữ liệu thu thập. |
| **H34** | Reviewer cần OTP cá nhân. | Cung cấp reviewer-compatible access. |
| **H35** | Evidence screenshot chứa token/email. | Redact/sửa quy trình bảo mật. |
| **H36** | Một testcase chưa chạy nhưng QA ghi PASS. | Reject sign-off, sửa status/evidence. |
| **H37** | Backend test down khi TC-103. | BLOCKED, không coi code FAIL ngay. |
| **H38** | Hotfix 109 xây từ commit mới. | New artifact evidence + retest. |
| **H39** | Testers rời track sau đợt QA. | Thông báo cách opt-out, xử lý data demo theo policy. |
| **H40** | Bản thử đạt trên D1 nhưng crash trên D2. | NO-GO nếu blocker của device cohort quan trọng. |

**Đây là ma trận tham khảo**, không bắt buộc mọi ứng dụng có tính năng share/notification/premium. Chỉ đánh N/A khi đặc tính đó thật sự không tồn tại và reviewer QA phê duyệt.

## 56. Bài tập thực hành

### Bài 1 — Bàn giao thiếu gì?

Team gửi một file AAB cho tester và nói “đã bàn giao qua Google Play”. Nêu ít nhất ba lớp chứng cứ còn thiếu.

### Bài 2 — Tester chưa opt-in

Email tester đã có trong danh sách internal testing nhưng Play Store không cho cài. Các bước kiểm đầu tiên là gì?

### Bài 3 — Track và versionCode

Bản internal dự kiến 108, tester lại nhận 109. Có thể đánh TC-002 PASS cho vòng 108 không?

### Bài 4 — AAB và APK chia tách

Tại sao hash của file AAB upload không nhất thiết bằng hash một APK cài trên thiết bị? Dùng gì để nối provenance?

### Bài 5 — Cấu trúc hướng dẫn

Nêu ít nhất tám thông tin tester guide cần có để người chưa biết Android/Play có thể kiểm thử Sổ Tay.

### Bài 6 — Tài khoản thử

Vì sao không dùng email/password của QA lead và ghi chú cá nhân làm dữ liệu demo?

### Bài 7 — Cùng noteId khác owner

Account A/N01 và B/N01 có cùng noteId. Viết một bất biến đủ mạnh để phát hiện rò dữ liệu khi đổi account.

### Bài 8 — Offline save

Tester thấy toast “Đã lưu” khi tắt Wi-Fi. Có đủ chứng minh local durability không? Evidence gì cần thêm?

### Bài 9 — Khi nào Synced?

UI đã chuyển “Đã đồng bộ”, nhưng backend chưa ACK. Trạng thái test và hướng sửa nên là gì?

### Bài 10 — Network restore

Sau khi bật Wi-Fi lại, Worker chưa chạy ngay. Đây chắc chắn là bug không? Cần quan sát biến nào?

### Bài 11 — Timeout sau commit

Muốn xác minh retry idempotent, tại sao việc bấm tắt/bật Wi-Fi ngẫu nhiên chưa đủ?

### Bài 12 — A→B→A

Callback của A/generation cũ đến sau khi user quay lại A generation mới. Có được cập nhật UI chỉ vì accountId lại là A không?

### Bài 13 — Migration

Tester uninstall bản 107 rồi cài 108 và thấy note mới tạo được. Có thể ghi migration 107→108 PASS không?

### Bài 14 — Force-stop

QA dùng Android Settings → Force stop rồi chờ WorkManager sync trong nền. Nếu Worker không chạy, kết luận “WorkManager bug” có đủ căn cứ không?

### Bài 15 — Privacy

Sổ Tay sync nội dung note lên server nhưng Play Data safety khai “không thu thập dữ liệu”. Đây là lỗi ở tầng nào của bàn giao?

### Bài 16 — Accessibility

Android Lint đã PASS, vậy có thể bỏ TalkBack/font scale/device QA không?

### Bài 17 — Pre-launch report

Play có pre-launch report không phát hiện crash. Có thể gọi toàn bộ offline sync, migration và ownership PASS không?

### Bài 18 — Evidence types

Hãy ghép ba nguồn evidence tối thiểu để chứng minh R1 đã được xử lý đúng một lần và UI thật sự chuyển Synced.

### Bài 19 — PASS vs BLOCKED

Server test đang down, testcase TC-103 chưa thể inject lỗi. Ghi PASS, FAIL, BLOCKED hay N/A?

### Bài 20 — Bug report

Một tester gửi “app lỗi quá”. Hãy nêu tối thiểu tám trường để biến nó thành bug report tái hiện được.

### Bài 21 — Release identity

Nêu các metadata cần có để truy ngược một kết quả QA đến đúng bản Play được cài.

### Bài 22 — Hotfix version 109

Một bug đã fix ở 109. Có được dùng toàn bộ kết quả test 108 để ký duyệt 109 không?

### Bài 23 — GO/NO-GO

TC-001/002 PASS, UI đẹp, nhưng A/N01 bị render trong B khi switch account. Release owner nên quyết định gì?

### Bài 24 — Kết thúc vòng thử

Sau beta, team định xóa hết mapping/QA artifacts và ngừng account demo ngay lúc tester còn review. Có rủi ro gì?

## 57. Lời giải gợi ý

**Bài 1.** AAB không cài trực tiếp; thiếu release track/opt-in/Play install, guide thao tác và kết quả QA gắn case/build/device/evidence. “AAB tồn tại” không chứng minh bản Play có thể cài.

**Bài 2.** Kiểm Google Account trong Play, email list/Google Group, người dùng đã opt-in, trạng thái publish của track/link, device compatibility và versionCode fallback. Không chuyển sang debug APK rồi gọi PASS.

**Bài 3.** Không. Sai build so với scope vòng 108; trạng thái `BLOCKED_WRONG_BUILD`, truy track/version priority/eligibility rồi điều chỉnh.

**Bài 4.** Play tạo các APK splits theo thiết bị và ký bằng app signing key; AAB là artifact upload khác bytes. Nối qua release manifest/AAB SHA, Play Console track/version và thông tin package/version/signer ở device.

**Bài 5.** Tên app/track/version, tester eligibility, opt-in link, Play Store link, cách chọn Google Account, bước install/version verification, demo credentials qua kênh bảo mật, test IDs/steps, feedback/bug channel, thiết bị, privacy/redaction, support contact.

**Bài 6.** Tài khoản thật có quyền và dữ liệu riêng tư, không phù hợp reviewer/tester; dùng restricted synthetic accounts, seed/reset riêng, tránh credential lộ và race giữa testers.

**Bài 7.** Mọi read/write/ACK được scoped theo `(accountId,noteId)` cùng sessionGeneration hiện tại; A callback không cập nhật state B, token B không gửi R1/A, backend kiểm owner.

**Bài 8.** Chưa đủ. Cần đóng/mở lại khi offline, query Room/outbox hoặc instrumentation assertion chứng minh transaction bền, đồng thời UI không báo synced trước ACK.

**Bài 9.** FAIL invariant SYNC-ACK-01 nếu trạng thái hiện sớm. Sửa reducer/state publication để chỉ synced sau backend ACK hợp lệ và Room commit ACK cho đúng owner/command.

**Bài 10.** Chưa chắc. WorkManager chạy theo constraints/scheduling, phải kiểm network connectivity, WorkInfo, pending outbox, enqueue, backoff/Doze và backend health; không đòi chạy ngay theo đồng hồ tùy ý.

**Bài 11.** Vì không biết request đến server trước khi connection drop hay chưa. Dùng fault injection/test proxy để server commit một lần rồi cố tình drop response, retry giữ cùng commandId.

**Bài 12.** Không tự động. Cùng account A nhưng generation khác; callback có thể stale. Kiểm generation/ownership trước khi publish và update Room/ACK theo contract bền.

**Bài 13.** Không. Đó là fresh install; data cũ bị mất. Cần cài 107, seed, update trực tiếp qua Play tới 108, không clear/uninstall, kiểm migration/data.

**Bài 14.** Không. Android force-stop ảnh hưởng background execution; test này khác process death. Cần xác định system behavior, restart phù hợp, theo WorkManager test scenario.

**Bài 15.** Sai Data safety/privacy declaration so với luồng WorkManager đồng bộ; cần inventory code/SDK/backend và sửa khai báo, đồng thời kiểm consent/deletion/policy áp dụng.

**Bài 16.** Không. Lint là kiểm tĩnh, không chứng minh semantics runtime/focus order/font scale TalkBack trên Play-installed build.

**Bài 17.** Không. Automated crawler không mô phỏng hết login fixture, network-after-commit fault injection, A/B isolation hoặc Room migration; manual/integration test vẫn cần.

**Bài 18.** (1) UI video chờ `Synced`, (2) Room/outbox assertion R1 ACK đúng, (3) backend ledger chỉ một hiệu lực R1 và owner A. Gắn cùng run/version/timestamp.

**Bài 19.** `BLOCKED` vì chưa chạy đủ. Ghi lý do environment và người xử lý; không PASS vì chưa thấy lỗi.

**Bài 20.** BUG ID/title, test ID, build app/version/track/hash ref, device OS/ABI, fixture/account scope, bước tái hiện, expected/actual, evidence đã redact, mức độ ưu tiên, tần suất, timestamp và owner.

**Bài 21.** App ID, versionCode/versionName, variant, source commit, AAB SHA, CI run, Play track/release ID, installed version, device/OS, tester/test run ID và evidence refs. Đừng so AAB SHA với APK splits SHA như cùng file.

**Bài 22.** Không. Bản 109 là artifact và code revision mới; chạy CI, test liên quan TC-102/103/104 và smoke/bản Play 109 theo plan, lưu evidence mới.

**Bài 23.** **NO-GO**, lỗi rò dữ liệu giữa tài khoản là P0 privacy/correctness, không được đánh đổi với UX đẹp hay tiến độ.

**Bài 24.** Người dùng có thể còn bản cũ; mapping mất làm khó retrace, QA evidence không còn để kiểm incident, reviewer access chết, không truy căn cứ phê duyệt. Áp retention/ownership và kết thúc track có kiểm soát.

## 58. Checklist bàn giao cuối cùng

- [ ] Có một release manifest ghi app ID, versionCode, variant, commit và AAB hash thực.
- [ ] AAB được ký bằng upload key đúng; release variant/R8/SDK config đã được xác minh.
- [ ] CI Kotlin compile, Android Lint, unit tests và các gate cần thiết PASS trên commit đúng.
- [ ] Mapping/native symbols nếu có được archive theo artifact, không ghi đè khi build sau.
- [ ] Play testing track đã được publish theo trạng thái Play Console thực tế.
- [ ] Tester group/list, feedback channel và quyền access được cấu hình.
- [ ] Tester đã opt-in, dùng đúng Google Account, cài từ Play.
- [ ] Kiểm installed app ID/versionCode/track, không dựa mỗi versionName.
- [ ] Không dùng debug APK hoặc universal APK thay evidence Play-generated install.
- [ ] Tester guide bằng tiếng Việt ghi rõ setup, opt-in, install, phiên bản, bước test.
- [ ] Reviewer sign-in guide tiếng Anh và demo access có hiệu lực khi cần Play review.
- [ ] Credentials cấp qua kênh bảo mật, không trong public links/screenshot.
- [ ] Demo fixture có owner A/B cùng noteId N01 và lệnh outbox R1.
- [ ] Testers có account/data riêng hoặc cơ chế khóa/reset fixture để tránh race.
- [ ] TC-001/002 Play install và version verification PASS.
- [ ] TC-101 offline local commit bền sau reopen, Room/outbox evidence PASS.
- [ ] TC-102 WorkManager reconnect và server ACK/owner evidence PASS.
- [ ] TC-103 timeout sau server commit có fault injection, idempotency PASS.
- [ ] TC-104 A→B→A, stale callback và owner isolation PASS.
- [ ] TC-105 in-place Play update 107→108 giữ dữ liệu/migration PASS khi áp dụng.
- [ ] Process death/reboot/force-stop được phân biệt rõ, không claim sai OS behavior.
- [ ] Permissions/deep link/share (nếu có) được kiểm theo Android API/device matrix.
- [ ] Compose accessibility được kiểm qua semantics/thiết bị phù hợp, không chỉ Lint.
- [ ] Performance release-like có metric/thiết bị/sample/thermal/profile state cụ thể.
- [ ] Privacy Policy, Data safety, deletion và App access khớp hành vi data/SDK thực.
- [ ] Pre-launch report/Android vitals được xem như nguồn bổ sung, có giới hạn.
- [ ] Mỗi test có status PASS/FAIL/BLOCKED/NOT_RUN/N/A trung thực.
- [ ] Evidence có case ID, run, versionCode, device, timestamp, fixture và nguồn.
- [ ] Screenshots/logs/backend ledgers được redact, raw sensitive artifacts private.
- [ ] Mọi bug P0/P1 có owner, reproducer và hành động đã định.
- [ ] Không lấy PASS bản cũ cho bản hotfix mới; retest theo phạm vi.
- [ ] QA lead review và release owner phê duyệt GO/NO-GO bằng chứng rõ.
- [ ] Chỉ mở rộng closed/open/production theo policy và sau khi QA gate đạt.
- [ ] Có kênh feedback/monitoring tiếp tục và thời hạn retention/evidence phù hợp.
- [ ] Không tuyên bố “đã phát hành thành công” chỉ vì AAB upload hoặc Save xong.

## 59. Nguồn tài liệu chính thức

1. [Google Play Console — Set up an open, closed or internal test](https://support.google.com/googleplay/android-developer/answer/9845334) — tester eligibility, opt-in, tracks, versionCode priority và feedback.
2. [Google Play Console — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348) — tạo release trên các tracks và quy trình phát hành.
3. [Google Play Console — App testing requirements for new personal accounts](https://support.google.com/googleplay/android-developer/answer/14151465) — điều kiện riêng nếu tài khoản thuộc nhóm áp dụng.
4. [Google Play Console — Use pre-launch reports](https://support.google.com/googleplay/android-developer/answer/9842757) — stability, performance, accessibility, screenshots, limitations.
5. [Android Developers — Android App Bundles](https://developer.android.com/guide/app-bundle) — từ AAB tới APKs theo thiết bị.
6. [Android Developers — Sign your app](https://developer.android.com/studio/publish/app-signing) — Play App Signing, upload key và app signing key.
7. [Android Developers — Build from command line](https://developer.android.com/build/building-cmdline) — Gradle task variants và artifact output.
8. [Android Developers — Room](https://developer.android.com/training/data-storage/room) — dữ liệu local/transactions/migrations.
9. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — scheduling, constraints, durable background work.
10. [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing) — driver và deterministic worker tests.
11. [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing) — semantics và UI assertions.
12. [Android Developers — Benchmarking](https://developer.android.com/topic/performance/benchmarking/overview) — macro/micro benchmarks.
13. [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals) — crash, ANR, hiệu năng thực tế.
14. [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — privacy/Data safety/deletion requirements.
15. [Google Play — App access and sign-in details](https://support.google.com/googleplay/android-developer/answer/15748846) — account cho người xét duyệt.
16. [Android Developers — R8 retrace](https://developer.android.com/tools/retrace) — mapping để điều tra crash release.
17. [Android Developers — Android testing guide](https://developer.android.com/studio/test) — local/instrumentation/real-device test.

**Kiểm tra tài liệu tại thời điểm áp dụng:** Play Console UI, testing/eligibility rules, account requirements, Android SDK/AGP và công cụ có thể thay đổi. **Không lấy số 108, số lượng case hoặc trạng thái trong mẫu làm kết quả hiện tại của dự án**. Để bàn giao thật, release manager cần cung cấp artifact/release record/tester links đã xác minh, QA cần thực thi và ký duyệt.

## 60. Tổng kết

**Bàn giao bản thử từ Google Play** là giao một **trải nghiệm có thể cài đặt, kiểm thử và truy nguyên**, không chỉ một file AAB hay đường link. Đối tượng thử phải có quyền đúng track, thực hiện opt-in, cài **APK do Google Play phân phối** cho đúng versionCode và có hướng dẫn đi qua các chức năng của Sổ Tay. Bộ hồ sơ phải chỉ ra **artifact/source/CI provenance**, dữ liệu demo, test plan, người phụ trách, evidence và cách phản hồi sự cố.

Với ứng dụng Kotlin/Compose offline-first, kết quả “trông đúng trên màn hình” **không đủ**: phải chứng minh Room local commit khi offline, WorkManager retry/ACK hợp lệ khi có mạng, idempotency sau timeout, owner isolation khi A→B→A và migration giữ outbox qua nâng cấp Play. Screenshot/video cần được ghép với DB assertions, server ledger hoặc test instrumentation theo từng yêu cầu; lỗi thiếu môi trường hay bằng chứng là **BLOCKED**, không phải PASS.

**Bài học cần nhớ:** **đúng bản Play + đúng hướng dẫn + đúng bằng chứng + đúng quyết định QA**. Giữ dữ liệu thử riêng tư, mapping và artifacts có provenance; không mở rộng rollout nếu các bất biến mất/rò dữ liệu hoặc các gate P0 còn thất bại. Gói bàn giao chỉ hoàn tất khi một người khác có thể **tự cài, tự chạy, tái hiện và xác minh kết luận** mà không phụ thuộc trí nhớ của developer.



