# Thực hiện staged rollout và theo dõi chất lượng theo nhóm phiên bản

Một bản Android App Bundle được Google Play chấp nhận **không có nghĩa tất cả người dùng đã cập nhật, càng không có nghĩa bản mới an toàn trên mọi thiết bị**. Một lỗi chỉ xuất hiện ở Android phiên bản cũ, trên máy có ít bộ nhớ hoặc sau khi một bản nháp ngoại tuyến được di chuyển dữ liệu có thể không lộ ra trong internal testing. Vì vậy, đội phát hành cần đưa bản mới tới **một phần người dùng đủ điều kiện**, đo chất lượng theo **phiên bản và nhóm điều kiện chạy**, rồi quyết định **giữ, mở rộng, tạm dừng hay phát hành bản sửa** bằng bằng chứng.

Bài **“Thực hiện staged rollout và theo dõi chất lượng theo nhóm phiên bản”** thuộc chương **Phát hành Android**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Phạm vi trực tiếp ở đây là **quy trình staged rollout trên Google Play**, cách định nghĩa cohort theo **versionCode/versionName, thiết bị, Android API, thời điểm và môi trường**, cách đọc crash/ANR/performance/báo cáo nghiệp vụ, và phương án xử lý khi một nhánh rollout có tín hiệu xấu.

> **Nguyên tắc trọng tâm:** tỷ lệ rollout là **phạm vi phân phối dự kiến của Play**, không phải phần trăm thiết bị đã cài, người đã mở app, request đã chạy hoặc dữ liệu telemetry đã thu. **Halt rollout ngăn mở rộng phân phối trong phạm vi cơ chế Play; không tự gỡ bản mới khỏi thiết bị đã cập nhật, không xóa dữ liệu và không đưa mọi người về bản cũ.**

Các tỷ lệ, thời điểm, số liệu sản phẩm và mã phát hành trong bài là **fixture học thuật giả định**; không khẳng định đã có bản phát hành thật hoặc đã truy cập Play Console. Đường dẫn giao diện, ngưỡng Android vitals và API của Google có thể thay đổi theo thời gian; trong dự án thật luôn đối chiếu tài liệu/hiển thị hiện hành trong chính tài khoản có thẩm quyền trước khi thao tác.

## 1. Mục tiêu học tập và tiêu chí thành công

Sau bài này, người học có thể:

1. Phân biệt **internal/closed/open testing**, **production staged rollout**, production full rollout và phân phối ngoài Google Play; không dùng kết quả testing track như bằng chứng production đã an toàn.
2. Giải thích **tỷ lệ rollout**, người đủ điều kiện, người được phân phối, người đã cập nhật, người đang hoạt động, nhóm phiên bản và các sai khác giữa chúng.
3. Chuẩn bị candidate AAB có **package name, versionCode, versionName, targetSdk, signing identity, full commit SHA và artifact digest** khớp hồ sơ kiểm thử/phê duyệt.
4. Thiết kế các mốc **5% → 20% → 50% → 100%** như ví dụ chính sách, không coi một lịch cố định là quy tắc của Google.
5. Thực hiện logic chọn bản phát hành, kiểm track/country/version, bắt đầu rollout, giám sát, tăng tỷ lệ, **halt**, cân nhắc resume hoặc xuất bản **versionCode mới** để sửa lỗi.
6. Theo dõi **crash rate theo người dùng, ANR rate, cold start, memory, battery, network errors, offline-sync và camera/media** theo nhóm phiên bản/thiết bị.
7. Tính đúng mẫu số: **unique active users bị ảnh hưởng** khác **số crash events**; phân biệt **%** và **điểm phần trăm**.
8. Dùng kết quả từ **Google Play Android vitals**, crash reporting, app analytics và backend telemetry theo đúng giới hạn, độ trễ, sampling, consent và quyền riêng tư.
9. Thiết kế **release gate** có ngưỡng địa phương, thời gian quan sát, mức tin cậy, cỡ mẫu, chống nhiễu và quyết định có owner/audit.
10. Xử lý lỗi qua **halt rollout + containment + hotfix versionCode lớn hơn**, không hứa rollback/downgrade thiết bị bằng một nút.
11. Giải thích sai lệch cohort do thiết bị, OS, quốc gia, feature flags, network, session duration và khác biệt người dùng cũ/mới.
12. Xây dựng ma trận kiểm thử và bảng bàn giao đủ để người khác kiểm tra **bản nào đã phân phối, điều gì đã chạy, và bằng chứng nào cho phép mở rộng**.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

Đội phát triển ứng dụng Android **Nhật ký hiện trường**. Nhân viên tại công trường có thể tạo ghi chú, chụp ảnh, lưu dữ liệu ngoại tuyến, sau đó đồng bộ qua tác vụ nền khi trở lại mạng. Release mới sửa cách xử lý bản nháp sau khi bị mất mạng và thay đổi màn hình danh sách ảnh.

### 2.1. Bản phát hành minh họa

| Thuộc tính | Giá trị **giả định** | Mục đích |
|---|---|---|
| Application ID | `com.example.fieldjournal` | Package của Android app học thuật |
| Production version cũ | `2.3.9`, `versionCode=239900` | Nhóm baseline `V0` |
| Candidate version mới | `2.4.0`, `versionCode=240100` | Nhóm rollout `V1` |
| Hotfix nếu cần | `2.4.1`, `versionCode=240200` | Nhóm sửa lỗi `V2`, chưa tồn tại lúc bắt đầu |
| Reviewed source | `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` | Full synthetic Git SHA |
| AAB | `field-journal-240100.aab` | Tên file minh họa |
| Digest | `H-V1` | Nhãn đại diện, **không phải SHA-256 thực** |
| Play track | `production` | Không đồng nhất với internal testing |
| Eligible audience | 100.000 người dùng/thiết bị theo **giả định đơn giản hóa** | Chỉ dùng tính số danh nghĩa |
| First rollout | 5% | Ví dụ bước đầu |
| Next rollout | 20%, rồi 50%, rồi 100% nếu gate cho phép | Không phải lịch bắt buộc |
| Data fixture | `NOTE-084`, `OP-084` | Note và offline operation giả |
| Android vitals guardrail nội bộ | Crash-user rate ≤0,60%; ANR-user rate ≤0,40% | **Chính sách học thuật**, không phải Play thresholds |
| Observation window | Mỗi cửa sổ 24 giờ trong ví dụ | Không phải độ trễ hoặc SLA của Play |

**Quan trọng về đơn vị:** trong ví dụ có 100.000 “eligible” để học phép nhân. Thực tế Play đánh giá điều kiện theo tài khoản/thiết bị/phân phối, country, release eligibility, track, update state và cơ chế của Play. Vì vậy **không được dùng 100.000 × 5% để kết luận chính xác có 5.000 người đã cài**. Bảng chỉ diễn giải tỷ lệ danh nghĩa trong một mô hình đơn giản.

### 2.2. Nhóm V0, V1 và V2 là ba định danh riêng

```text
V0: versionCode 239900, versionName 2.3.9
  existing production users / baseline

V1: versionCode 240100, versionName 2.4.0
  staged production candidate, artifact H-V1

V2: versionCode 240200, versionName 2.4.1
  possible hotfix after incident, artifact H-V2
```

**Không được trộn** crash events của V0 vào V1 chỉ vì chúng cùng `applicationId`, hoặc gắn telemetry V1 cho V2 chỉ vì release train cùng ngày. Cũng không được tự giả V2 đã được build, ký hay duyệt nếu nó mới là phương án dự kiến.

### 2.3. Chỉ số minh họa qua hai cửa sổ đo

| Cửa sổ | Nhóm | DAU có dữ liệu hợp lệ | Unique users gặp ≥1 user-perceived crash | Unique users gặp ≥1 user-perceived ANR |
|---|---|---:|---:|---:|
| **W0**, so sánh baseline | V0 | 8.000 | 40 | 24 |
| **W1**, sau rollout 5% | V1 | 2.400 | 9 | 6 |
| **W2**, sau mở rộng lên 20% | V1 | 8.000 | 60 | 44 |

Đây là **ba dòng dữ liệu synthetic**, không phải dashboard thật. W1 và W2 là hai **cửa sổ độc lập theo ngày**, **không cộng gộp** rồi gọi là “một cohort lớn”; người dùng có thể xuất hiện ở cả hai cửa sổ. Người dùng bị crash cũng có thể bị ANR; không cộng hai numerators thành số người dùng bị lỗi duy nhất. Số DAU là **denominator của đúng nguồn đo giả định**, không lấy 2.400 active users rồi chia cho 100.000 eligible của Play để tính crash rate.

### 2.4. Tín hiệu nghiệp vụ bắt buộc

Ngoài crash/ANR, đội cần biết sau cập nhật có:

- Bản nháp `NOTE-084` còn đọc được sau nâng cấp database không?
- `OP-084` được retry đúng owner, không gửi trùng khi mạng chập chờn?
- Ảnh cũ và ảnh mới có được giải mã đúng, không bùng memory?
- WorkManager có bị trì hoãn nền nhưng UI vẫn báo trạng thái **chưa đồng bộ** trung thực?
- Tỷ lệ HTTP 401/409/5xx tăng do backend, do client version hay do rollout đồng thời của server?
- Phiên bản V1 có bị ảnh hưởng riêng trên Android API thấp, RAM thấp hoặc một hãng OEM?

Một bản không crash có thể vẫn **làm mất dữ liệu, gửi sai quyền hoặc âm thầm ngừng đồng bộ**. Gate phải có thêm kiểm nghiệp vụ và quyền riêng tư, không chỉ hai số crash/ANR.

## 3. Hiểu đúng staged rollout trên Google Play

### 3.1. Các track không thay nhau

| Kênh | Mục tiêu | Sai lầm cần tránh |
|---|---|---|
| **Internal testing** | Vòng kiểm nhanh với danh sách tester giới hạn | Nhầm với phân phối ngẫu nhiên người dùng production |
| **Closed testing** | Một nhóm tester được quản lý | Suy dữ liệu chất lượng đại diện production |
| **Open testing** | Nhóm beta rộng hơn theo policy | Coi như đã duyệt production |
| **Production staged rollout** | Triển khai dần một release production tới tỷ lệ đủ điều kiện | Nghĩ 5% tương đương đúng 5% tổng MAU/DAU |
| **Production full rollout** | Cấp cho toàn bộ audience đủ điều kiện của release/track | Nghĩ mọi máy lập tức cài bản mới |
| **Outside Play** | Enterprise MDM, sideload, store khác | Mặc định nhận cùng tỷ lệ và điều khiển rollout của Play |

Một tester nằm ở track thử nghiệm có thể đang dùng build khác production; nếu so crash chỉ theo package name thì số liệu dễ bị nhiễu. Cần xác định **distribution source, versionCode, build channel, test marker** nếu nguồn đo hỗ trợ. Phải bảo vệ dữ liệu thật của tester và tuân thủ quy tắc Play về testing/production đối với tài khoản ứng dụng.

### 3.2. Release fraction không phải tốc độ download

Giả sử 100.000 người/thiết bị đủ điều kiện trong bài:

\[
100\,000 \times 5\%=5\,000.
\]

**5.000** là số được suy ra **theo mô hình lý tưởng**, không phải số cài đặt quan sát. Một người nằm trong tập đủ điều kiện có thể không bật mạng, tắt auto-update, chưa mở Play, không nhận bản cập nhật ngay hoặc đã chuyển track/country. Có thể có delays của Play và timezones. Metrics người dùng hoạt động trong app cũng không thể thay thế metrics phân phối của store.

Định nghĩa độc lập:

```text
eligibleAudience:
  estimated users/devices eligible for this production release

rolloutFraction:
  percentage configured for production staged rollout

nominalReach:
  eligibleAudience * rolloutFraction (illustrative only)

updatedInstalls:
  devices/users actually running versionCode 240100
  as observed by a specified trustworthy data source

observedDAU:
  distinct eligible active users/devices in defined metric source/window

incidentUsers:
  distinct observed users with qualifying event in same source/window
```

Những trường trên **không cùng mẫu số**. Không chia crash events cho `nominalReach` để đưa ra “user-perceived crash rate” nếu nguồn metrics thực tế dùng mẫu số DAU khác.

### 3.3. “5% người dùng” phải được diễn giải thận trọng

Google Play phân phối một staged production release theo tỷ lệ thiết lập, nhưng **không bảo đảm chính xác số người trong từng vùng, thiết bị/OS/hardware hay thời điểm**. Những điều cần xác minh trong Play Console:

- Release đang ở track nào, trạng thái gì và versionCode nào?
- Phạm vi quốc gia/khu vực, thiết bị được hỗ trợ, minSdk/targetSdk, targeting/rules?
- Có nhiều artifacts/versionCodes trong release hoặc tồn tại track khác ưu tiên không?
- Thiết bị đã cài/đã cập nhật từ release trước, auto-update và propagation có độ trễ không?
- Feature flag/backend config có thay đổi **độc lập** với Play distribution không?

Người được Play phân phối bản mới **không nhất thiết là mẫu ngẫu nhiên cân bằng** theo các biến doanh nghiệp cần kiểm. Vì vậy cohort monitoring phải phân tầng và tránh ngụy biện “chỉ 5% thì rủi ro luôn thấp”.

### 3.4. Staged rollout là giới hạn blast radius, không là rollback

Các hành động cần phân biệt:

| Hành động | Tác động dự kiến | Không làm được |
|---|---|---|
| **Start staged rollout** | Bắt đầu đưa production release tới tỷ lệ đã chọn | Không ép mọi thiết bị lập tức nâng cấp |
| **Increase rollout fraction** | Mở rộng phạm vi đủ điều kiện nhận release | Không đảm bảo đã có đủ samples/trải nghiệm |
| **Halt staged rollout** | Dừng mở rộng rollout theo cơ chế Play | Không tự gỡ V1 đã cài, không khôi phục database |
| **Resume** (khi trạng thái Play cho phép) | Tiếp tục release đang bị halt theo policy/console | Không sửa lỗi code đã ship |
| **Complete/full rollout** | Đưa release tới toàn audience đủ điều kiện | Không phải mọi người đều cập nhật cùng lúc |
| **Hotfix release với versionCode mới** | Phân phối bản có sửa lỗi sau khi kiểm và phê duyệt | Không tự bảo đảm phục hồi dữ liệu đã mất |

Không giả nút/câu chữ UI không bao giờ đổi. Trong vận hành, kiểm đúng action và hậu quả trong phiên bản Play Console đang dùng; những store khác hay MDM có semantics khác.

### 3.5. Tại sao không thể coi “halt” là khôi phục?

Một người dùng đã nâng cấp lên V1 có thể giữ V1 sau khi bạn halt. Trên Android, quá trình update còn chịu phiên bản, chữ ký và versionCode; **không nên hứa có thể ép hàng loạt máy về V0**. Cần phương án:

1. Chặn rollout tới người mới qua Play.
2. Dùng **server-side mitigation/feature flag** chỉ khi được thiết kế và kiểm an toàn.
3. Bảo vệ dữ liệu V1 đang tạo, không làm hỏng schema thêm.
4. Build **V2 với versionCode cao hơn** và quy trình phê duyệt riêng.
5. Triển khai hotfix/rollout theo rủi ro, kiểm migration và dữ liệu đã được V1 chạm tới.
6. Thông báo/support người dùng bị ảnh hưởng và giám sát tới khi active users trên V1 giảm.

**Không phải mọi lỗi đều cần đợi hotfix:** nếu có rò dữ liệu hay mất dữ liệu nghiêm trọng, containment server-side và incident response có thể là ưu tiên khẩn hơn; nhưng cũng không tắt bừa endpoint khiến những phiên bản cũ mất đồng bộ.

## 4. Chuẩn bị candidate đáng tin trước khi mở staged rollout

### 4.1. Kiểm đúng identity của AAB

Trước khi upload phải đối chiếu:

- Application ID/package name đúng `com.example.fieldjournal`, không trỏ app khác.
- VersionCode `240100` lớn hơn versionCode hiện tại trong kế hoạch update; versionName `2.4.0` để hiển thị, **không** thay versionCode.
- AAB release variant, không nhầm `qaDebug`, debug signing, debug logging hoặc endpoint test.
- Full Git tested SHA và CI run/attempt/job, Gradle/AGP/Kotlin/JDK/Android SDK toolchain.
- File digest SHA-256 tính từ actual bytes, signing/upload certificate identity và Play App Signing mode.
- Lint/unit/instrumentation/smoke/security/privacy/accessibility checks theo policy, có `NOT_RUN` nếu thiếu.
- Release notes, version policy, targetSdk/permissions, Data safety/Play policy declarations theo sản phẩm.
- Backend API backward compatibility với V0 vì có người dùng cũ và V1 cùng online.

Một artifact có tên `field-journal-240100.aab` **không chứng minh versionCode trong bundle**, càng không chứng minh file đó là artifact đã được QA duyệt; cần verify nội dung và digest bằng công cụ phù hợp.

### 4.2. Chữ ký, định danh và Play App Signing

Trong **Google Play App Signing**, upload key và app signing key là hai vai trò khác nhau. CI có thể ký AAB bằng upload key trong protected job rồi Play dùng app signing key để phân phối APK. Không để developer/fork PR đọc private production upload key hoặc Play publisher credential. Phân tách:

```text
Reviewed source SHA + approved test results
          |
          v
Trusted release build -> AAB bytes -> SHA-256 H1
          |
          v
Protected upload signing identity
          |
          v
Scoped Play publisher identity + production approval
          |
          v
Play acceptance and rollout receipts
```

Nếu ký, zipalign hoặc build lại sau approval làm artifact bytes đổi H1→H2, phải xác định **digest tại boundary đang được phê duyệt** và kiểm bản cuối trước upload. Không upload file khác file đã ký duyệt rồi nói “cùng SHA nên giống”.

### 4.3. Cân nhắc migration trước staged rollout

Thay đổi Room/SQLite schema, mã hóa dữ liệu, file format ảnh hoặc outbox nghiệp vụ có thể **không rollback được về bản cũ**. Trước rollout:

1. Test upgrade từ ít nhất các phiên bản cũ còn support.
2. Kiểm offline notes/drafts, camera EXIF, file permissions, WorkManager outbox.
3. Test crash giữa migration, mất điện/dung lượng, process death, app force-stop.
4. Test khi V0 và V1 cùng gọi backend, token owner/session và idempotency.
5. Nếu schema forward-only, định nghĩa phương án repair trong V2 thay vì hứa downgrade.
6. Backup/recovery policy tôn trọng privacy; tránh ghi raw ảnh/người dùng trong crash reports.
7. Track crash/ANR và **data correctness** riêng; app có thể không crash nhưng đã xóa nhầm `NOTE-084`.

Một rollout 5% **vẫn có thể làm hỏng dữ liệu thật của rất nhiều người**. Không dùng tỷ lệ nhỏ để biện hộ cho một migration chưa được kiểm.

### 4.4. Release checklist trước giai đoạn production

| Gate | Evidence đủ | Khi thiếu |
|---|---|---|
| Source | Reviewed full SHA, branch protection | BLOCKED |
| Binary | AAB/versionCode/real digest, đúng signing identity | BLOCKED |
| Tests | Unit, integration, device/smoke theo risk, failures resolved | FAIL/BLOCKED |
| Compatibility | V0↔V1 API/data schema, offline data migration | BLOCKED nếu rủi ro mất dữ liệu |
| Privacy/security | Permissions, SDK/data flows, data-safety review | BLOCKED |
| Play policy | App identity, release notes, required declarations | BLOCKED khi chưa đủ |
| Monitoring | Android vitals, Crashlytics/telemetry, dashboards, alert ownership | BLOCKED nếu không nhìn được chất lượng |
| Mitigation | Halt/feature flag/hotfix/on-call/playbook | BLOCKED nếu không containment được lỗi nặng |
| Approval | App/track/SHA/digest/rollout fraction được phê duyệt | BLOCKED |

Trạng thái **BLOCKED** không có nghĩa mã lỗi; nó có nghĩa **chưa đủ điều kiện để quyết định an toàn**. Không ép QA ghi PASS cho test chưa chạy để đạt lịch phát hành.

## 5. Thao tác staged rollout trong Google Play Console

### 5.1. Quyền quản lý và nguyên tắc hai người

Người vận hành release phải có quyền đối với **đúng ứng dụng, production track và hành động**; người phê duyệt có thể là QA/security/product owner độc lập theo chính sách. Không dùng Google account owner hay API credential cấp tất cả ứng dụng cho một thao tác thử nghiệm thường ngày. Đối chiếu Play Console permission thực tế trước khi thao tác vì vai trò/quyền chi tiết có thể thay đổi.

Sơ đồ nghiệp vụ:

```mermaid
flowchart TD
  A["AAB + test evidence + SHA-256"] --> B["Release record approved for App A / production"]
  B --> C["Authorized operator opens Play production release"]
  C --> D["Select exact candidate versionCode"]
  D --> E["Set staged fraction e.g. 5%"]
  E --> F["Review affected markets / warnings / policy"]
  F --> G["Submit and confirm Play rollout state"]
  G --> H["Observe version-specific quality"]
  H --> I{"Guardrails + evidence sufficient?"}
  I -->|"Yes"| J["Approve next fraction"]
  I -->|"No"| K["Halt/hold and incident triage"]
  J --> H
```

Mỗi bước cần có **audit** (actor, app, versionCode, track, requested fraction, time, Play receipt, approval ID). Không giả thao tác trong UI có hiệu lực tức thời trên thiết bị: upload/review/processing/serving là các mốc khác nhau.

### 5.2. Checklist thực hiện ở Console

Tên mục có thể thay đổi theo giao diện/đặc quyền tài khoản, nên xem đây là **quy trình**, không phải hướng dẫn click cố định:

1. Chọn ứng dụng đúng package `com.example.fieldjournal` trong Play Console.
2. Mở vùng quản lý **release** cho **Production**; không chọn nhầm Internal testing.
3. Xem release đang active, country targeting, versionCode hiện có và cảnh báo/ràng buộc đang pending.
4. Chọn/tạo production release với **đúng AAB đã được QA/owner phê duyệt**, kiểm versionCode và identity.
5. Nhập release notes/phạm vi quốc gia, đáp ứng policy/declarations cần thiết.
6. Chọn **staged rollout** và tỷ lệ ban đầu được duyệt, ví dụ 5%, nếu workflow cho phép.
7. Kiểm màn hình review/confirmation lần cuối: app, track, candidate, release warnings, fraction và thao tác phê duyệt.
8. Xác nhận gửi/rollout bằng account có thẩm quyền; ghi Play release ID/versionCode/status.
9. Không mặc định đã có người dùng nhận: theo dõi store processing và distribution metrics.
10. Bắt đầu cửa sổ giám sát **khi có exposure thực/telemetry**, không chỉ theo thời gian bấm nút.

Nếu Play bắt buộc review hoặc xử lý thời gian dài trước khi serving, chờ trạng thái provider xác nhận; **không tính “24 giờ quan sát sau có người dùng” bằng 24 giờ sau click**.

### 5.3. Tăng fraction cần phê duyệt mới khi rủi ro đổi

```text
V1 released:
  fraction=5%, observation W1, approved
    |
    v
Increase request:
  fraction=20%, approval ID, evidence W1
    |
    v
Observe W2 after actual V1 exposure expands
    |
    +--> green: may request 50% after planned dwell/QA
    |
    +--> red/unknown: hold or halt; do not expand
```

**Không coi 5% → 20% là một thay đổi vô hại:** số người có thể nhận bản gặp lỗi tăng. Bước mở rộng nên yêu cầu reviewer xem dữ liệu mới, không chỉ tin cron job đến hạn.

### 5.4. Tạm dừng (halt) khi chất lượng xuống

Khi phát hiện guardrail nghiêm trọng:

1. Người trực release xác minh **đúng V1/versionCode, track và cửa sổ**; không halt nhầm app.
2. Nếu rủi ro cao, kích hoạt **halt rollout** qua UI/API có thẩm quyền theo playbook; không chờ thống kê hoàn hảo khi có dấu hiệu mất dữ liệu.
3. Ghi timestamp action, actor, provider acknowledgment, release status và fraction đang dừng.
4. Thông báo QA, Android lead, backend, support, security/privacy nếu liên quan.
5. Kiểm những người **đã nâng cấp V1**; halt không làm họ quay về V0.
6. Sử dụng mitigation an toàn và phát triển V2 nếu cần; tránh tác vụ destructive.
7. Quyết định resume V1 **chỉ nếu lỗi không còn/được chứng minh không ảnh hưởng**, hoặc xuất V2 dưới approval mới.
8. Theo dõi số người vẫn ở V1, chất lượng theo version, tỷ lệ V2 adoption và backend compatibility.

**Halt là hành động containment**, không phải fix code, data repair hay “reverse migration”. Ngay khi Play xác nhận halt, người dùng còn V1 vẫn có thể tạo dữ liệu.

### 5.5. “Resume V1” không tương đương “release hotfix V2”

| Quyết định | Khi phù hợp | Rủi ro |
|---|---|---|
| **Resume V1** | Tín hiệu xấu được giải thích bằng lỗi hạ tầng độc lập; xác minh V1 an toàn | Có thể phát tiếp binary V1 vốn bị lỗi |
| **Giữ halt V1** | Chưa rõ nguyên nhân, thiếu bằng chứng | V1 users hiện hữu vẫn bị ảnh hưởng |
| **Release V2** | Có lỗi thật cần thay code/data migration | Cần QA/phê duyệt/vitals mới, versionCode tăng |
| **Disable remote feature** | Lỗi được cô lập vào feature có kill switch an toàn | Flag cached/offline có thể khiến một số máy vẫn chạy feature |
| **Server mitigation** | Lỗi do backend/contract có khả năng sửa độc lập | Có thể phá V0 nếu backend không backward-compatible |

Quyết định phải dựa trên **chứng cứ và blast radius**. Đừng “resume để lấy thêm dữ liệu” khi đã có dấu hiệu mất dữ liệu người dùng mà chưa có phương án an toàn.

### 5.6. Staged rollout qua Android Publisher API

Google Play Developer/Android Publisher APIs cho phép thao tác với **edits/tracks/releases** trong các trường hợp được hỗ trợ. Một release record cho production staged rollout có thể liên quan các trường như `status` và `userFraction`; ví dụ biểu diễn **khái niệm**:

```json
{
  "track": "production",
  "releases": [
    {
      "versionCodes": ["240100"],
      "status": "inProgress",
      "userFraction": 0.05
    }
  ]
}
```

**Không copy JSON này gọi API trực tiếp:** API cần authentication, app/edit ID, cấu trúc request đúng version, trạng thái release hiện tại, edit validation/commit, giới hạn/quyền và đôi khi thông tin release notes/country targeting. Đây là mẫu để hiểu **fraction 0.05 = 5%**, không phải request đã gửi. Kiểm current Android Publisher API docs/Play Console và thử trong **app test do bạn sở hữu** trước khi automation production.

Với automation, phải bảo vệ:

- Chỉ versionCode/digest được phê duyệt, không chọn “latest” theo tên.
- Chỉ app/track được bot phép, không quản users/key policy nếu không cần.
- Idempotent/reconcile khi API timeout: một request có thể đã commit dù client không nhận ACK.
- Compare-and-set hoặc kiểm trạng thái thực trước khi thay fraction để tránh concurrent operators.
- Audit before/after state và provider receipt, không log service account JSON/token.
- Safety halt có đường thao tác khi CI chính gặp sự cố.
- Tài liệu runbook cập nhật theo behavior API hiện hành, không đoán status strings còn tương thích mãi.

### 5.7. Các thao tác bất đồng bộ và dấu vết trạng thái

```text
T0: operator approves REL-084 (business event)
T1: release API edit committed (request acknowledged)
T2: Play processing/review/serving updated (provider event)
T3: first V1 install/update observed (distribution/telemetry)
T4: first V1 active session in monitored metric source
T5: observation window reaches gate minimum
```

**T0–T5 không phải cùng một thời điểm**. Không tính tốc độ “từ bấm rollout đến Android vitals ổn định” bằng cách giả Play processing và telemetry không có độ trễ. Nếu reviewer không thấy dữ liệu V1 ở T4, nguyên nhân có thể là zero exposure, delay, sampling/consent, crash trước telemetry init hoặc sai filter.

## 6. Định nghĩa nhóm phiên bản để theo dõi đúng đối tượng

### 6.1. Cohort gốc: versionCode và cửa sổ đo

Một phân tích chất lượng cần gắn mỗi sample với:

```text
cohortKey =
  (appId, distributionChannel, versionCode,
   eventDate/window, device/OS grouping,
   metricProvider, eligibility/observation rules)
```

**VersionName** là nhãn người dùng nhìn thấy, có thể không đơn trị trong quá trình phát triển. **VersionCode** của artifact build/release và app version được ghi tại runtime là khóa quan trọng hơn khi so Android production; nhưng còn phụ thuộc vào versionCode splits, nhiều APK/variant và data source. Trong Play, nếu có nhiều versionCodes trong một release, cần lưu **tập versionCodes** và artifact relationships chứ không ép một bản phát hành = một số code.

### 6.2. Các chiều phân đoạn hữu ích

| Chiều | Giá trị ví dụ | Tại sao quan trọng |
|---|---|---|
| App versionCode | `239900, 240100, 240200` | Chỉ ra build hành vi |
| Date/cohort-entry time | W0, W1, W2, install/update time | Hạn chế lệch thời gian |
| Play track/distribution | Production, internal, outside Play | Không trộn tester/MDM |
| Android API level | API thấp vs API mới | Behavior lifecycle/permission/background khác |
| Device brand/model/RAM tier | Low-RAM/OEM-specific | OOM/ANR khác |
| ABI/CPU/GPU | arm64-v8a, others | Native image/codec/library issues |
| Network | Cellular/Wi-Fi, offline/online | Sync failures, latency khác |
| Region/country | Approved rollout countries | Play eligibility/backend latency khác |
| Feature flag/version | `offline-sync-v2 enabled` vs disabled | Lỗi có thể do flag, không phải AAB đơn thuần |
| User journey | Upgrade từ V0, fresh install V1 | Migration vs fresh DB |
| Session length | Active days/minutes | Exposure risk khác |
| Backend/API version | Deployment/feature revision | Lỗi phối hợp server/client |

Những chiều có thể **không được Google Play vitals cung cấp đầy đủ** hoặc có privacy thresholds. Không suy rằng UI có mọi filter. Nếu cần custom telemetry, dùng aggregated, privacy-compliant instrumentation và ghi rõ source/coverage/consent.

### 6.3. Cohort theo thời điểm cập nhật khác cohort theo ngày sử dụng

| Cohort | Định nghĩa | Dùng kiểm |
|---|---|---|
| **Release cohort** | Tập được Play cho bản trong một phần rollout | Blast radius, nhưng không biết chính xác exposure app |
| **Updated cohort** | Người/thiết bị đã cài versionCode mới | Adoption sau Play delivery |
| **Active version cohort** | Người/thiết bị thực sự chạy versionCode trong cửa sổ | Crash/ANR rate và UX trong use |
| **First-launch cohort** | Người mở lần đầu sau nâng cấp | Migration, cold start, permissions |
| **Feature-exposed cohort** | Thực sự đi qua code path do flag/journey kích hoạt | Regression liên quan feature |
| **Returning-offline cohort** | Có dữ liệu nháp từ bản cũ rồi reconnect | Rủi ro mất dữ liệu/workers |

Ví dụ V1 đã cài trên 3.200 thiết bị nhưng chỉ 2.400 active trong W1; **không thể** dùng 3.200 làm mẫu số Android vitals crash rate nếu metric yêu cầu DAU theo định nghĩa của chính nó. Phải xuất rõ định nghĩa mỗi biểu đồ.

### 6.4. Không trộn các nhóm có baseline risk khác nhau

Nếu 5% rollout tình cờ có nhiều máy mới, còn nhóm V0 chủ yếu máy cũ, tỷ lệ crash V1 thấp **không chứng minh V1 tốt hơn**. Ngược lại, nếu người dùng V1 tập trung vùng mạng yếu, HTTP timeouts có thể tăng dù app không đổi networking.

Khi so:

1. Stratify theo Android API/device class/region/use case.
2. Dùng các cửa sổ thời gian gần nhau, so ngày trong tuần/hệ thống backend.
3. So cùng **định nghĩa sự kiện và mẫu số** giữa sources.
4. Ghi sự khác nhau về consent/sampling/instrumentation.
5. Với vài nhóm ít mẫu, báo uncertainty thay vì kết luận chắc.
6. Không tự coi matching/stratification xóa hết confounding.

### 6.5. Phân biệt installs, updates và crashes

```text
nominal rollout eligible count ≠ updated installs
updated installs ≠ DAU
DAU ≠ unique sessions
crash events ≠ distinct affected users
distinct affected users across days ≠ sum of daily uniques
ANR event count ≠ distinct ANR-affected daily active users
0 observed crashes ≠ proof that crash probability = 0
```

Đặc biệt trong rollout nhỏ, 0 crash events ở 50 active users chỉ cho biết **chưa quan sát thấy crash trong exposure đó**; không chứng minh một code path hiếm đã an toàn trên mọi thiết bị.

## 7. Nguồn dữ liệu theo dõi chất lượng và giới hạn của từng nguồn

### 7.1. Google Play Android vitals

Android vitals trong Play Console là nguồn chính thức hữu ích để quan sát chất lượng app được phân phối qua Play, bao gồm các nhóm chỉ số **crash, ANR, hiệu năng và một số chỉ số thiết bị** theo khả năng sản phẩm. Các giao diện/API, định nghĩa metric, mức phân đoạn và cảnh báo chất lượng có thể đổi theo phiên bản; **không hardcode ngưỡng Play tự đưa ra như một hằng số áp dụng vĩnh viễn**.

Những câu hỏi quan trọng khi đọc:

- Metric đang hiển thị **user-perceived crash rate**, **user-perceived ANR rate**, số sự kiện hay số người dùng bị ảnh hưởng?
- Denominator có phải **daily active users** theo định nghĩa Android vitals, và cửa sổ thời gian là ngày nào?
- Có lọc đúng **app version/versionCode** và đúng production distribution không?
- Dữ liệu đã đủ/hợp lệ hay bị **delay, ngưỡng ẩn do cỡ mẫu, sampling**?
- Cột “overall” có đang gộp nhiều phiên bản/thiết bị/quốc gia không?
- Đã so với **baseline V0 cùng cửa sổ tương ứng** hay so ngày khác?
- Những máy không thuộc phân phối Play có được nguồn này phản ánh không?

**Không dựa duy nhất vào Android vitals để phản ứng trong vài phút**: dữ liệu tổng hợp có độ trễ và quy tắc availability. Trong incident nghiêm trọng, kết hợp crash reporting/telemetry sớm, báo cáo hỗ trợ và backend evidence; cập nhật kết luận sau khi nguồn Play đủ số liệu.

### 7.2. Phân biệt user-perceived crash và crash events

Giả sử **một** người dùng V1 gặp **5 crash events** trong W2:

- **Crash event count** = 5.
- **Distinct active users gặp ≥1 qualifying crash** từ người ấy = 1, nếu đủ tiêu chí và thuộc cùng cửa sổ.

Với cửa sổ W2 có 8.000 active users và 60 distinct affected users, tỷ lệ người dùng bị crash là:

\[
\frac{60}{8\,000}\times100\%=0{,}75\%.
\]

Nếu có 240 crash events do 60 users này tạo ra, **240/8.000 = 3,00% không phải user-perceived crash rate**. Các nguồn báo cáo có thể dùng khái niệm session-based crash-free users hoặc số sessions; không đổi mẫu số chỉ để cho tỷ lệ đẹp.

### 7.3. ANR không đơn giản là “app crash”

**ANR (Application Not Responding)** có thể xuất hiện khi main thread bị chặn, input/event không được xử lý kịp, hoặc các điều kiện OS khác khiến app bị đánh giá không phản hồi. Phải phân biệt:

- Một sự kiện ANR hay hang trace.
- Một active user gặp ít nhất một **qualifying user-perceived ANR**.
- Lỗi không đồng bộ ảnh/hệ thống file trên main thread.
- Công việc nền bị trì hoãn bởi OS nhưng **không** làm UI treo.
- Crash do native/Java/OOM, không phải ANR.

Giả định W2 có 44 distinct ANR-affected active users trên 8.000 DAU:

\[
\frac{44}{8\,000}\times100\%=0{,}55\%.
\]

**44** không phải số ANR events nếu một người gặp nhiều lần. Không cộng 60 users crash + 44 users ANR để suy ra 104 người bị lỗi; hai tập có thể giao nhau.

### 7.4. Crash reporting SDK (ví dụ Crashlytics hoặc hệ thống tương đương)

Crash reporting có thể hỗ trợ:

- Stack trace, exception type, build/version, distribution marker.
- Crash-free sessions/users theo định nghĩa của sản phẩm.
- Early signals trước khi Android vitals tổng hợp đủ dữ liệu.
- Non-fatal events khi offline sync/ảnh bị lỗi nhưng app chưa crash.
- Symbolication khi có đúng R8 mapping/native symbols của **chính binary**.

Nhưng không đồng nhất chỉ số crash-free users của SDK với Android vitals user-perceived crash rate: **coverage, consent, filter, sessions, definition, collection latency và population có thể khác**. Khi nghi crash trong cold start trước SDK init, không có event SDK **không chứng minh không crash**.

### 7.5. Telemetry nghiệp vụ và backend

Với Nhật ký hiện trường, theo dõi:

| Event/metric | Mục đích | Vấn đề diễn giải |
|---|---|---|
| `offline_note_migration_success/failure` | Phát hiện mất/không đọc được note sau update | Crash trước emit có thể làm thiếu event |
| `sync_attempt/success/error` | Theo dõi đồng bộ OP-084 | Retry là nhiều attempts, không phải nhiều notes |
| `conflict_detected/resolved` | Kiểm xung đột server revision | Conflict nhiều có thể do backend change |
| `media_decode_fail` | Bắt lỗi ảnh/EXIF/codec | Cần device/format cohort nhưng tránh ảnh thật |
| `permission_denied_optional` | Kiểm UX khi thiếu quyền camera | User choice không mặc nhiên là bug |
| `http_401/409/5xx_by_client_version` | Tìm contract/auth/server regressions | Server rollout đồng thời gây confounding |
| `foreground_start_latency_ms` | Tìm regression cold/warm start | Device/RAM và measurement method khác |
| `background_work_pending_age` | Kiểm deferred sync | OS scheduling không có SLA chạy tức thời |
| `unsynced_local_drafts_count` | Phát hiện data at risk | Không upload nội dung bản nháp vào analytics |

Mỗi event cần **type, versionCode, timestamp, app state, privacy classification và hợp lệ về mẫu số**. Không gọi số lần sync failure/tổng HTTP requests là “% users bị lỗi” nếu chưa dedupe theo user/account theo chính sách quyền riêng tư.

### 7.6. Số liệu business không thay thế số liệu crash

Nếu DAU V1 giảm, có thể do không nhận Play update, mùa vụ, quảng cáo, server downtime hoặc crash khi mở app. Đừng quy ngay sự khác biệt DAU cho V1. Một dashboard tốt có **health metrics** (crash/ANR), **workflow outcomes** (lưu bản nháp/sync/ảnh), **adoption/exposure**, **delivery/provider status** riêng.

Thứ tự kiểm khi một metric xấu:

1. Bảo đảm dashboard/filter **đúng versionCode và time window**.
2. Xem sample size, missing data, sampling/consent.
3. Stratify theo API level/model/country/feature exposure.
4. Xem crash traces/ANR stacks và backend correlation.
5. Kiểm thay đổi server/remote flags cùng thời điểm.
6. Quyết định an toàn; nếu data loss/security, ưu tiên halt/containment hơn chờ thống kê đẹp.

### 7.7. Độ trễ khác giữa các hệ thống

```text
On-device issue occurs
   |
   +--> app local log/crash captured (if instrumentation runs)
   |         -> SDK buffers/consent/network
   |         -> crash dashboard processing
   |
   +--> Android OS / Play vitals pipeline
   |         -> aggregation, sampling, privacy thresholds
   |         -> Play Console display
   |
   +--> backend request/event
             -> backend telemetry/log aggregation
             -> incident dashboard
```

Các mốc đồng hồ không hoàn toàn đồng bộ, và người dùng V1 có thể offline nhiều giờ. Một so sánh “vẫn 0 crash trong 5 phút sau Play click” **không đủ** để tăng 5%→20%.

## 8. Tính crash/ANR theo nhóm phiên bản: phép tính và ngưỡng

### 8.1. Công thức đúng mẫu số

Với một source/window đã định nghĩa nhất quán:

\[
\text{User-perceived crash rate}=
\frac{\text{distinct qualifying crash-affected DAU}}
{\text{observed qualifying DAU}}\times100\%.
\]

\[
\text{User-perceived ANR rate}=
\frac{\text{distinct qualifying ANR-affected DAU}}
{\text{observed qualifying DAU}}\times100\%.
\]

Các định nghĩa chính xác về **qualifying**, mẫu số và cách Play tính theo giai đoạn có thể thay đổi theo sản phẩm/phiên bản; bài dùng công thức minh họa cơ bản cho user-based rates. Không sử dụng công thức này để thay thế chính sách/định nghĩa được Play công bố trong tài khoản thực.

### 8.2. W0 baseline V0

Theo fixture:

\[
\text{Crash rate}_{V0,W0}=\frac{40}{8\,000}\times100\%=0{,}50\%.
\]

\[
\text{ANR rate}_{V0,W0}=\frac{24}{8\,000}\times100\%=0{,}30\%.
\]

Đây là baseline **tham chiếu**, không phải ngưỡng của Google. Cả hai sự kiện chỉ gồm users distinct trong chính cửa sổ. Không tự suy baseline là “healthy tuyệt đối”; có thể baseline đã xấu.

### 8.3. W1 sau rollout V1 5%

Giả sử V1 có 2.400 observed DAU, 9 crash-affected users và 6 ANR-affected users:

\[
\text{Crash rate}_{V1,W1}=\frac{9}{2\,400}\times100\%=0{,}375\%.
\]

\[
\text{ANR rate}_{V1,W1}=\frac{6}{2\,400}\times100\%=0{,}25\%.
\]

So baseline W0 theo phép trừ **điểm phần trăm**:

\[
0{,}375\%-0{,}50\%=-0{,}125\ \text{điểm phần trăm (pp)}.
\]

\[
0{,}25\%-0{,}30\%=-0{,}05\ \text{pp}.
\]

So với **ngưỡng nội bộ synthetic** crash ≤0,60%, ANR ≤0,40%, W1 nằm dưới cả hai. Nhưng **9 và 6 users** vẫn là số ít để kết luận về những lỗi hiếm hoặc một phân nhóm máy ít phổ biến. Muốn tăng rollout, ngoài rates phải kiểm đủ observation/min sample, không có P0/P1, dữ liệu migration/sync và hoạt động của telemetry.

### 8.4. W2 sau mở rộng V1 lên 20%

W2 là **cửa sổ khác**, có 8.000 DAU, 60 crash-affected users và 44 ANR-affected users:

\[
\text{Crash rate}_{V1,W2}=\frac{60}{8\,000}\times100\%=0{,}75\%.
\]

\[
\text{ANR rate}_{V1,W2}=\frac{44}{8\,000}\times100\%=0{,}55\%.
\]

So ngưỡng nội bộ:

| Metric | W2 | Guardrail trong fixture | Vượt |
|---|---:|---:|---:|
| Crash-user rate | 0,75% | 0,60% | **+0,15 pp** |
| ANR-user rate | 0,55% | 0,40% | **+0,15 pp** |

So baseline V0 0,50% crash:

\[
0{,}75\%-0{,}50\%=0{,}25\ \text{pp},
\quad
\frac{0{,}75-0{,}50}{0{,}50}\times100\%=50\%
\]

nghĩa là **cao hơn 0,25 điểm phần trăm**, tương ứng **tăng 50% tương đối** so baseline trong fixture. Không diễn đạt “crash tăng 50 điểm phần trăm”. Với ANR, W2–baseline = 0,55%–0,30% = **+0,25 pp** (tăng khoảng **83,3% tương đối**).

**Quyết định gợi ý:** **không tăng 20%→50%**; điều tra và kích hoạt halt theo policy khi metrics đã được xác minh hoặc risk cao. Đừng coi tốc độ tăng rollout là mục tiêu quan trọng hơn dữ liệu người dùng.

### 8.5. 5%/20% danh nghĩa và cài đặt thực

Giả sử nguồn phân phối/telemetry giả định báo:

| Fraction | Eligible giả | Nominal reach | Observed updated installs giả | Observed DAU của V1 |
|---|---:|---:|---:|---:|
| 5% W1 | 100.000 | 5.000 | 3.200 | 2.400 |
| 20% W2 | 100.000 | 20.000 | 14.000 | 8.000 |

Những số 3.200 và 14.000 **được đặt ra cho bài tập**, không tính ra được chỉ bằng rollout fraction. **Không được suy 5.000 – 3.200 = 1.800 máy “không chịu update”** trong production vì eligible audience/fraction không tạo một tập cụ thể biết chính xác theo cách mô hình giản lược.

### 8.6. Phân biệt tổng sự kiện và số người

Giả sử trong W2 ghi 140 crash events xảy ra ở 60 distinct users, và 90 ANR events ở 44 distinct users. Khi đó:

- Crash events per observed DAU = 140/8.000 = **0,0175 events/user/day**, không phải 1,75% distinct affected users.
- User-perceived crash rate của fixture vẫn **60/8.000 = 0,75%**.
- ANR event count 90 **không** dùng thay 44 affected users trong mẫu số 8.000.
- Một người có thể có cả crash và ANR; giao của hai tập chưa biết, nên số distinct users bị ít nhất một trong hai lỗi nằm trong khoảng **60–104**, không phải mặc định 104.

Khoảng 60–104 được suy từ tập A kích thước 60 và B kích thước 44: hợp tối thiểu bằng max(60,44) nếu toàn bộ 44 users ANR nằm trong tập crash, và tối đa bằng 60+44 nếu không giao nhau. Không cần truy raw user identifiers để hiển thị trong dashboard; có thể tổng hợp privacy-safe.

### 8.7. Lý do chưa thể gọi W1 “an toàn”

Ngay cả W1 dưới ngưỡng có thể bỏ sót:

- Một lỗi xuất hiện sau **7 ngày sử dụng** chứ không trong 24 giờ.
- Bug chỉ chạy khi hơn 1.000 notes offline hoặc dung lượng bộ nhớ gần đầy.
- Ít máy Android API 26/RAM thấp trong 2.400 DAU.
- Người cập nhật V1 nhưng không mở app vì mất mạng; crash/ANR chưa có cơ hội xảy ra.
- Lỗi data loss im lặng không tạo crash hoặc ANR.
- Crash reporting bị tắt/tạm ngừng do consent hoặc SDK init.
- Backend vừa roll out fix che hiện tượng ngắn hạn.

Do đó ngưỡng là **guardrail**, không phải chứng minh thống kê hoàn chỉnh. Khi có dấu hiệu lỗi nghiêm trọng, override gate bằng nguyên tắc bảo vệ dữ liệu ngay cả khi tỷ lệ tổng chưa vượt.

### 8.8. Mức độ tin cậy, cỡ mẫu và sai lệch đo

Với 9 crash-affected users trên 2.400 DAU, một thay đổi nhỏ của numerator sẽ ảnh hưởng tỷ lệ đáng kể: thêm **1** affected user làm 10/2.400 ≈ **0,417%** (tăng ≈0,042 pp). Không kết luận “0,375% chính xác tuyệt đối”. Những quan sát từ từng active user có thể tương quan theo thiết bị, phiên bản Android, giờ sử dụng; một khoảng tin cậy nhị thức đơn giản chưa chắc phản ánh hết bias.

Một policy nội bộ có thể yêu cầu:

- Tối thiểu **2.000 valid observed DAU** trên V1 mỗi cửa sổ chính, *chỉ là ngưỡng bài học*.
- Dữ liệu các nguồn health/migration/sync đã qua kiểm validity; không báo `missing=0`.
- Ít nhất một **cửa sổ ngày hoàn chỉnh** và thời gian đủ để event/report về dashboard.
- Không có P0/P1 chưa giải quyết; riêng data loss/security có quyền **halt sớm không cần chờ mẫu**.
- Tối thiểu các nhóm API/device trọng yếu có exposure hoặc có device QA bù.
- Approval độc lập trước mỗi lần tăng fraction.

**Không coi 2.000 là con số thống kê/pháp lý bắt buộc.** Cỡ mẫu phải dựa trên baseline crash/ANR, mức tăng muốn phát hiện, power/false alarms, đặc trưng population và thời gian quan sát; cần chuyên môn thống kê khi quyết định ngưỡng production lớn.

## 9. Thiết kế release gate dựa vào chỉ số và mức nghiêm trọng

### 9.1. Bốn trạng thái thay vì chỉ xanh/đỏ

```text
PASS:
  all mandatory checks available and within thresholds
  no unresolved severe business/security incidents
  sufficient validated observation and approval

FAIL:
  confirmed threshold violation or severe incident
  rollout must not increase; halt/contain as policy

BLOCKED:
  required telemetry unavailable, too little exposure,
  Play processing incomplete, missing version mapping

NEEDS_REVIEW:
  borderline signal, conflicting sources, segment-specific
  issue, approved exception not yet decided
```

**Không chuyển BLOCKED thành PASS** chỉ vì chart không có crash events. Không chuyển một severe data-loss report thành NEEDS_REVIEW vô thời hạn chỉ vì dashboard tổng chưa vượt 0,60%.

### 9.2. Mẫu policy nội bộ (không phải quy định của Google)

```yaml
policyId: field-journal-rollout-v1
appId: com.example.fieldjournal
track: production
candidateVersionCode: 240100
stages: [0.05, 0.20, 0.50, 1.00]
guardrails:
  maxUserPerceivedCrashRatePercent: 0.60
  maxUserPerceivedAnrRatePercent: 0.40
observation:
  minimumValidActiveUsers: 2000
  minimumCompleteWindows: 1
  requireTelemetryHealth: true
  requireBackendAndOfflineSyncReview: true
severeIncidents:
  dataLossOrSecurityOverride: HALT_AND_ESCALATE
onUnknown: BLOCK_EXPANSION
requireIndependentApprovalForEachIncrease: true
```

Các số trong YAML là **quy ước bài tập**, không phải Android Publisher API request, không phải ngưỡng Android vitals chính thức. Trong vận hành, policy phải được bảo vệ khỏi người tự sửa sau khi biết số liệu, gắn version/checkpoint và có owner. Khi metric có sampling/small segments, cần xét uncertainty và impact chứ không áp hai so sánh dấu số học một cách máy móc.

### 9.3. Sơ đồ quyết định cho người trực rollout

```mermaid
flowchart TD
  D["New rollout stage is serving V1"] --> S{"P0 data loss/security?"}
  S -->|"Yes"| H["Halt/contain immediately; incident command"]
  S -->|"No"| T{"Telemetry + version mapping valid?"}
  T -->|"No"| B["BLOCKED: hold fraction, fix monitoring"]
  T -->|"Yes"| N{"Enough observation/exposure?"}
  N -->|"No"| W["HOLD: observe longer, don't auto-pass"]
  N -->|"Yes"| M{"Crash/ANR/business guardrails healthy?"}
  M -->|"No"| H
  M -->|"Conflicting/borderline"| R["Review segments and anomalies"]
  M -->|"Yes"| A{"Independent approval for next stage?"}
  A -->|"No"| B
  A -->|"Yes"| P["Increase only authorized fraction"]
  P --> D
```

**HOLD** có thể là quyết định không tăng, không nhất thiết phải dùng API halt nếu chưa có rủi ro. **HALT** là hành động dừng phân phối theo provider; dùng khi rủi ro hoặc policy yêu cầu. Cần định nghĩa quyền ra quyết định và thời gian trực on-call.

### 9.4. Gate kết hợp telemetry có thể khác độ trễ

Một gate cho W2 nên đối chiếu:

| Tín hiệu | W2 ví dụ | Hành động |
|---|---|---|
| Android vitals crash/ANR đã complete | 0,75% và 0,55% | **FAIL guardrails** |
| Crash SDK alert realtime | Cùng stack trace sau sync migration | Điều tra tác nhân/phiên bản |
| Backend sync error | Có thể tăng đồng thời | Tách lỗi server và lỗi app |
| Offline drafts | Một số drafts chưa SYNCED | Giữ dữ liệu, không tự đánh “đã đồng bộ” |
| Play distribution | 20% configured | Không tăng 50% |
| Release status | In progress/serving đúng version | Halt theo operator/policy |
| Candidate digest | H-V1 giả, real H phải khớp | Chống halt nhầm artifact |

Nếu Android vitals chưa có snapshot complete nhưng crash SDK và customer support cho thấy lỗi mất dữ liệu nghiêm trọng, không cần chờ một ngày để **bắt đầu incident response**. Ngược lại, nếu chỉ có một spike 5xx trên mọi phiên bản do backend outage, cần containment backend/điều tra nguyên nhân, không mặc định V1 code bug.

### 9.5. Cơ chế chống rung lắc quyết định

Một metric gần ngưỡng có thể dao động giữa 0,59 và 0,61% do sampling/một ngày có nhiều users:

- Không tự tăng/giảm rollout fraction trên mỗi điểm data chưa hoàn chỉnh.
- Xem xu hướng nhiều cửa sổ, phân đoạn/impact, telemetry gaps.
- Ghi version của policy và thời điểm snapshot đã hoàn tất.
- Có **cooldown/required dwell** và người duyệt trước mở rộng.
- Với P0/P1, emergency override rõ ràng, không chờ hysteresis.
- Khi nhiều alerts cùng sự cố, dedupe và gắn incident ID.

**Đừng dùng hysteresis để che lỗi nghiêm trọng.** Nó giúp giảm false alarms ở metric nhiều nhiễu, không thay nguyên tắc bảo vệ dữ liệu.

## 10. Theo dõi chất lượng theo thiết bị, Android API và hành trình cập nhật

### 10.1. Mục tiêu của phân đoạn

Một crash rate tổng 0,375% có thể che nhóm thiết bị cực kỳ xấu hoặc có thể do một số nhóm chiếm tỷ trọng lớn. Vì vậy, dashboard nên có hai tầng:

**Tầng global:** versionCode, release track, rollout fraction, crash/ANR trends, sampled DAU, app adoption, backend overall health, incident alerts.

**Tầng phân đoạn:** API level, model/OEM, RAM tier, ABI, quốc gia, thiết bị mới/cũ, thời điểm cập nhật, offline-vs-online, tính năng được bật và các vấn đề riêng như camera/SQLite/background work.

Không nên tạo hàng nghìn biểu đồ nhỏ rồi tìm “chỉ số đỏ” ngẫu nhiên để kết luận; nhiều phép so sánh và mẫu ít sẽ tạo false positives. Bắt đầu từ nhóm có rủi ro cơ chế và evidence stack trace, rồi kiểm nhóm đối chứng phù hợp.

### 10.2. Ví dụ một phân nhóm máy cũ bị ảnh hưởng

**Nhánh độc lập SEG-A**, không cộng vào W1/W2: trên V1 có **120 observed active users** thuộc nhóm Android API thấp với **6 distinct crash-affected users**:

\[
\frac{6}{120}\times100\%=5{,}00\%.
\]

Toàn bộ V1 ở cùng snapshot giả định có 4.000 observed active users và 24 crash-affected users:

\[
\frac{24}{4\,000}\times100\%=0{,}60\%.
\]

Nhóm API thấp có tín hiệu **5,00%** đáng điều tra dù global chỉ 0,60%. Tuy nhiên nhóm 120 người có uncertainty lớn; trước khi khẳng định regression toàn population, phải kiểm crash signatures, device count, exposure, same app version, dữ liệu telemetry và cơ chế lỗi.

### 10.3. Cách tránh “nhóm nhỏ bị xóa khỏi quyết định”

- Không gộp những nhóm thiết bị hỗ trợ chính vào overall rồi tuyên bố đạt nếu một nhóm có crash nghiêm trọng.
- Đặt **safety override** khi có crash gây mất dữ liệu, không phụ thuộc cỡ mẫu.
- Với nhóm chỉ 20 users có 1 crash (5%), không biến một tỷ lệ cao nhưng ít mẫu thành kết luận chắc chắn.
- Phân tích logs/stack traces **đã scrub** để tìm cùng lỗi cụ thể.
- Mở device lab tương ứng model/API/ABI, kiểm camera, database migration và RAM pressure.
- Nếu nhóm không có Play vitals do privacy minimum, báo **NOT_OBSERVABLE/LOW_SAMPLE** và dùng device QA/other privacy-safe evidence.
- Khi có devices bị app crash ngay khi start, custom telemetry thường thiếu; cần nguồn OS/Play/support bổ trợ.

### 10.4. Simpson's paradox trong rollout

**Nhánh độc lập SEG-B**, không liên quan W0–W2, minh họa vì sao mẫu người dùng có thể đánh lừa:

| Version | Nhóm | Active | Crash-affected | Rate |
|---|---|---:|---:|---:|
| V0 | Thiết bị rủi ro thấp | 9.500 | 10 | ≈0,105% |
| V0 | Thiết bị rủi ro cao | 500 | 15 | 3,00% |
| V1 | Thiết bị rủi ro thấp | 5.000 | 5 | 0,10% |
| V1 | Thiết bị rủi ro cao | 5.000 | 100 | 2,00% |

Trong **cả hai nhóm**, V1 có rate thấp hơn V0: 0,10% so 0,105%, và 2% so 3%. Nhưng nếu tính tổng:

\[
V0=\frac{25}{10\,000}\times100\%=0{,}25\%,
\qquad
V1=\frac{105}{10\,000}\times100\%=1{,}05\%.
\]

V1 overall có vẻ xấu hơn vì V1 có **nhiều người dùng ở nhóm rủi ro cao hơn**. Đây là ví dụ số học cố ý cực đoan, **không chứng minh V1 tốt hơn trong thực tế**; vẫn cần so cửa sổ, exposure, mức độ nghiêm trọng và các biến chưa đo. Chính sách bảo vệ người dùng vẫn có thể halt khi V1 absolute risk cao ngay cả khi mỗi nhóm so baseline có cải thiện.

### 10.5. Nhóm OS/thiết bị và incompatibility

Android lifecycle và quyền thay đổi theo API level. Staged rollout cần kiểm:

- Camera/storage permission và photo picker behavior theo API version.
- Foreground/background process restrictions, WorkManager scheduling/Doze.
- Notification permission và UI không phụ thuộc optional permission.
- Scoped storage/file migration từ bản cũ.
- Network/TLS/IPv6 captive portal behavior.
- ABI-specific native crashes và image codec.
- Low-memory process death, recreation, GC pressure và ANR.
- Foldable/tablet orientation nếu app hỗ trợ.
- Font scale/accessibility và UI performance trên thiết bị cấp thấp.

Với native SDK hoặc framework đa nền tảng, một regression có thể chỉ xuất hiện sau khi plugin camera/SQLite/WorkManager cập nhật. Version segmentation vẫn phải bao gồm **binary identity** và plugin native runtime behavior.

### 10.6. Người cũ nâng cấp vs người mới cài

**Existing-user upgrades** có thể có database và 300 drafts cũ; **fresh installs** có DB trống, permissions chưa cấp. Để đánh giá V1:

| Đường vào | Test/metric quan trọng |
|---|---|
| V0→V1 migration | Room schema, file paths, persisted jobs, auth/session |
| Fresh install V1 | Onboarding, permissions UX, initial sync |
| Return after 30 days offline | Backend version compatibility, conflict/outbox, token expiry |
| Reinstall/restore backup | Android auto backup/key storage behavior |
| Multi-account A→B switch | Owner fencing, không đồng bộ chéo |
| V1 hotfix V2 | DB sửa lỗi, forward migration, data repair |

Không sử dụng tài khoản thật và ảnh hiện trường để log test. Trong release monitor, có thể theo dõi **tỷ lệ thành công của migration** mà không upload nội dung local notes.

### 10.7. Quốc gia/region và tính khả dụng

Phân bố network, Play availability, backend latency và smartphone models có thể khác theo region. Một country rollout khác có thể cần:

- Kiểm region và eligibility đã được reviewer phê duyệt.
- Đối chiếu client-server endpoints theo data-residency/legal policy.
- Kiểm language, timezone, locale, number/date parsing.
- Xem error/latency baseline cùng region.
- Không kết luận “region A không có crash vì V1 tốt hơn” khi chưa đủ exposure.
- Tránh nhóm quá nhỏ gây privacy re-identification.

**Không nhầm staged fraction với lựa chọn quốc gia:** đó là hai trục targeting khác nhau, có thể phối hợp theo cơ chế Play hiện có nhưng phải kiểm thực tế và đánh giá blast radius.

## 11. Thu thập metadata Android đúng phiên bản một cách an toàn

### 11.1. VersionCode tại runtime và artifact build

App có thể ghi **versionCode** runtime vào event để liên kết với backend/error telemetry. Kotlin mẫu minh họa:

```kotlin
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.pm.PackageInfoCompat

data class ReleaseIdentity(
    val packageName: String,
    val versionCode: Long,
    val versionName: String,
    val sdkInt: Int
)

fun readReleaseIdentity(context: Context): ReleaseIdentity {
    val pm = context.packageManager
    val name = context.packageName
    val info = if (Build.VERSION.SDK_INT >= 33) {
        pm.getPackageInfo(name, PackageManager.PackageInfoFlags.of(0))
    } else {
        @Suppress("DEPRECATION")
        pm.getPackageInfo(name, 0)
    }
    return ReleaseIdentity(
        packageName = name,
        versionCode = PackageInfoCompat.getLongVersionCode(info),
        versionName = info.versionName.orEmpty(),
        sdkInt = Build.VERSION.SDK_INT
    )
}
```

**Ví dụ source Kotlin chưa biên dịch/chạy**, cần AndroidX Core phiên bản tương thích với dự án và kiểm lint/compilation trong module thật. `versionCode` trên một device là giá trị package được cài; có thể cần metadata Play track/release campaign từ một nguồn trusted **riêng**. Không thể kết luận chắc người dùng thuộc **Play staged cohort 5%** chỉ từ versionCode, vì có thể có internal track/sideload/other distribution.

### 11.2. Định danh release channel đáng tin

Một trường `BuildConfig.FLAVOR` hay `BuildConfig.BUILD_TYPE` cho biết **variant lúc build**, không nhất thiết biết **store track thực tế** người dùng đã nhận. Nếu app cài thông qua Play internal testing nhưng build artifacts cùng code và package, không được tự gán tất cả event `production-cohort`.

Gợi ý:

- Record `appVersionCode`, `appVersionName`, `buildFlavor` có giá trị không nhạy cảm.
- Sử dụng Play/CI/store metadata ở **dashboard server-side** để join theo versionCode/release cohort nếu được phép.
- Khi phân phối ngoài Play, ghi channel/provenance theo cơ chế phù hợp; thông tin client có thể giả mạo, không dùng nó như auth.
- Nếu không biết track, để `track=UNKNOWN` thay vì gán “production” mặc định.
- Không tự đưa toàn bộ signing certificate/installer details vào raw analytics nếu không cần và không có consent.

### 11.3. Event schema gọn và phân biệt metrics

```json
{
  "eventType": "offline_sync_outcome",
  "appId": "com.example.fieldjournal",
  "versionCode": 240100,
  "versionName": "2.4.0",
  "osApiLevel": 35,
  "buildChannel": "production-candidate",
  "distributionTrack": "UNKNOWN_UNTIL_VALIDATED",
  "featureFlagSet": "offline-v2-enabled",
  "outcome": "RETRYABLE_NETWORK_FAILURE",
  "operationReference": "OP-084",
  "synthetic": true,
  "rawNoteBody": "NOT_COLLECTED",
  "accessToken": "NOT_COLLECTED"
}
```

Đây là schema giả định phục vụ giảng dạy. Trong sản phẩm thật, operation references và user-level identifiers cần **privacy review/consent/retention**; không gửi `NOTE-084` content hoặc ảnh/EXIF. Các SDK analytics có thể chỉ cho phép một số custom keys; kiểm hạn mức và data classification của vendor. Không dùng app telemetry client để quyết định bảo mật backend; nó chỉ phục vụ chẩn đoán.

### 11.4. Không thu mọi metric từ cùng event stream

| Metric | Producer/cần biết | Có thể suy từ `offline_sync_outcome` không? |
|---|---|---|
| Crash rate | OS/Play hoặc crash reporter theo user/session definition | **Không** |
| ANR rate | OS/Play hoặc ANR reporter | **Không** |
| Offline sync success | Backend receipt + client operation state | Có nếu schema/events đủ và ACK authoritative |
| Install/update exposure | Play/distribution và active app analytics | Không trực tiếp |
| Cold-start latency | Performance instrumentation thực | Không |
| Draft data loss | Invariant tests/recovery checks, incident evidence | Không nếu chỉ sync outcome |
| Consent/permission choices | Permission event schema được duyệt | Không |

Nếu một source không quan sát được lỗi do crash xảy ra **trước event emit**, báo coverage gap. Cần nhiều nguồn nhất quán, không ép một SDK trả lời tất cả.

### 11.5. Thu log đủ điều tra nhưng không tạo lỗ hổng

Trong staged rollout, telemetry thường tăng mạnh và dễ dẫn tới ghi quá nhiều:

- Không log HTTP Authorization, session cookies, API keys, private signing material.
- Không log nội dung raw notes, ảnh, location chính xác, customer identifiers ngoài policy.
- Dùng opaque correlation references và hashed/salted telemetry IDs theo yêu cầu privacy, không phát minh khả năng ẩn danh tuyệt đối.
- Giới hạn per-event payload/retention; làm sạch screenshots/native dumps trước chia sẻ.
- Hạn chế access dashboard theo vai trò release/security/support.
- Cẩn thận đặc biệt với **nhóm nhỏ** khi phân đoạn model/country/API; tránh xác định lại cá nhân từ dashboard.
- Khi user từ chối optional analytics/consent, app vẫn hoạt động; missing telemetry không bị coi là success.

### 11.6. Crash symbolication và versionCode

Khi ứng dụng có R8/minification hoặc native libraries:

1. Lưu `mapping.txt` và native debug symbols từ **đúng production AAB/build**.
2. Gắn mapping/symbol artifacts vào CI job, full SHA, versionCode, digest và ABI.
3. Upload mapping/symbols tới crash monitoring theo quyền/retention phù hợp.
4. Xác minh test stack trace synthetic được symbolicate đúng; không lấy mapping từ V0 cho V1.
5. Theo dõi mismatched/unsymbolicated crash events như **evidence gap**, vì không thể triage root cause chắc chắn.

Một crash SDK chỉ cho obfuscated stack traces không có mapping đúng version **không đủ** để quyết định lỗi thuộc lớp nghiệp vụ nào. Không upload private signing keys vào crash analysis để giải mã stack; đó là loại bí mật khác.

## 12. Tạo một release dashboard có thể dùng để ra quyết định

### 12.1. Các khối hiển thị quan trọng

```text
RELEASE IDENTITY
  appId, source SHA, artifact digest, versionCodes, track
  configured rollout fraction, provider state, approval ID

EXPOSURE / ADOPTION
  estimated eligible, observed update installs, V1 active users
  first-launch after update, by device/OS/region

QUALITY
  user-perceived crash/ANR rates, baseline, windows, sample counts
  crash signatures, ANR clusters, severe issue alerts

BUSINESS CORRECTNESS
  note migrations, sync receipts, conflict/error rates
  media decode failures, local draft retention, background backlog

OBSERVABILITY HEALTH
  source freshness, parser completeness, telemetry consent/coverage
  missing release mapping, segment low sample

ACTIONS / DECISIONS
  last increase/halt/resume, actor, provider receipt, approval
  next proposed action, incident link, hotfix status
```

Dashboard phải hiển thị **đã biết/chưa biết**. Không chỉ dùng một điểm màu xanh/đỏ: hiện **sample size, time window, metric unit, source, baseline và delay** ngay bên cạnh tỷ lệ.

### 12.2. Bảng theo dõi mẫu

| Ngày/cửa sổ | Version | Fraction | Observed DAU | Crash users/rate | ANR users/rate | Dữ liệu | Quyết định |
|---|---|---:|---:|---|---|---|---|
| W0 | V0/239900 | Baseline | 8.000 | 40 / 0,50% | 24 / 0,30% | Synthetic complete | Reference only |
| W1 | V1/240100 | 5% | 2.400 | 9 / 0,375% | 6 / 0,25% | Synthetic complete | Review expansion |
| W2 | V1/240100 | 20% | 8.000 | 60 / 0,75% | 44 / 0,55% | Synthetic complete | **HALT/triage** |
| W3 | V1/240100 | Halt | UNKNOWN | UNKNOWN | UNKNOWN | No data supplied | **NOT_ASSESSED** |
| W4 | V2/240200 | Not published | 0 observed | N/A | N/A | Candidate hypothetical | **NOT_RELEASED** |

Không điền W3 bằng “0 crash” vì **chưa có dữ liệu**; cũng không gọi 0 DAU cho V2 là “0% crash” khi V2 chưa phát hành. Trong hệ thống thực, đôi khi metrics W2 còn chưa đủ, khi ấy `dataStatus=PARTIAL` và gate có thể cần halt sớm dựa trên evidence khác.

### 12.3. Tránh “chart nhìn ổn” khi metrics trễ

Mỗi dòng có thể có:

```text
metricWindowStartUTC
metricWindowEndUTC
sourceName + metricDefinitionVersion
collectedAtUTC / dataAsOfUTC
expectedDelayPolicy
isWindowComplete
sampleSize
excludedSegmentsReason
timeZoneUsedByProvider
releaseIdentity
```

**Không cộng daily uniques** qua nhiều ngày để suy total unique users nhiều ngày nếu không có phép dedupe cross-day. Time zone của Play/report source có thể khác UTC nội bộ; ghi conversions rõ để không so W1 của một source với W2 của source khác.

### 12.4. Phân quyền dashboard và cảnh báo

| Vai trò | Quyền gợi ý |
|---|---|
| QA/Android engineer | Xem metrics, stack traces đã scrub; ghi triage note |
| Release operator | Xem approvals, đề xuất fraction/halt theo policy |
| Security/privacy | Xem incident privacy/security cần thiết |
| Backend team | Xem sync/API telemetry và server changes |
| Product owner | Xem safe aggregates, adoption và impact |
| Auditor | Đọc immutable release decisions, no edit |

Không mở raw crash attachments/dữ liệu cá nhân cho toàn bộ product org. Có thể tách dashboards aggregate và restricted debugging evidence, với retention và log access khác nhau.

### 12.5. Cảnh báo cần có ngữ cảnh và tác vụ

Một alert hữu ích:

```text
ALERT: ROLLOUT_GUARDRAIL_BREACH
App: com.example.fieldjournal
VersionCode: 240100
Track: production
Rollout fraction: 0.20 (configured)
Window: W2 (synthetic)
Crash user rate: 0.75% (60/8000)
ANR user rate: 0.55% (44/8000)
Policy: 0.60% crash / 0.40% ANR (synthetic)
Source freshness: COMPLETE_IN_FIXTURE
Action owner: release on-call
Recommended next action: HOLD EXPANSION / HALT AND TRIAGE
No personal user data attached.
```

Không tự động gửi lệnh Play halt chỉ bằng một email cảnh báo chưa xác minh nguồn/version; hành động cần authenticated owner, audit và policy. Với P0/P1 có thể thiết kế automation dừng khẩn khi tín hiệu đáng tin, nhưng phải diễn tập **không halt nhầm một app/track** và ghi incident/receipt.

## 13. Định nghĩa máy quyết định rollout và kiểm thử logic

### 13.1. Đừng để dashboard trực tiếp nhấn nút phát hành

Một release controller an toàn có thể chia ba lớp:

1. **Measurement:** thu các snapshot theo version/window từ đúng data sources, tính mẫu số và trạng thái đầy đủ.
2. **Recommendation:** áp ngưỡng/risk policy tạo quyết định **HOLD, HALT, READY_FOR_REVIEW**.
3. **Authorized execution:** người duyệt hoặc service có quyền xác nhận đúng app/version/fraction rồi mới gửi thao tác Play; kiểm provider receipt.

Tách lớp giúp test policy deterministically mà không cần phát hành lên store. Mã đề xuất sau đây là **source mẫu**, không biên dịch/chạy trong nhiệm vụ viết bài, không tự có quyền Play hoặc analytics.

### 13.2. Kotlin pure policy engine

```kotlin
data class RolloutSnapshot(
    val versionCode: Long,
    val validDailyActiveUsers: Long,
    val crashAffectedUsers: Long,
    val anrAffectedUsers: Long,
    val sourceValidated: Boolean,
    val windowComplete: Boolean,
    val telemetryHealthy: Boolean,
    val severeDataLossOrSecurityIncident: Boolean,
    val criticalBusinessInvariantFailed: Boolean
)

enum class RolloutRecommendation {
    BLOCK_INSUFFICIENT_EVIDENCE,
    HOLD_FOR_MORE_EXPOSURE,
    HALT_AND_TRIAGE,
    READY_FOR_INDEPENDENT_REVIEW
}

fun recommendRollout(
    s: RolloutSnapshot
): RolloutRecommendation {
    // Fail safe on severe incidents, regardless of sample size.
    if (s.severeDataLossOrSecurityIncident) {
        return RolloutRecommendation.HALT_AND_TRIAGE
    }

    if (!s.sourceValidated || !s.windowComplete ||
        !s.telemetryHealthy || s.validDailyActiveUsers <= 0L ||
        s.crashAffectedUsers < 0L || s.anrAffectedUsers < 0L ||
        s.crashAffectedUsers > s.validDailyActiveUsers ||
        s.anrAffectedUsers > s.validDailyActiveUsers
    ) {
        return RolloutRecommendation.BLOCK_INSUFFICIENT_EVIDENCE
    }

    if (s.criticalBusinessInvariantFailed) {
        return RolloutRecommendation.HALT_AND_TRIAGE
    }

    // 2,000 users is an illustrative local policy, not Google policy.
    if (s.validDailyActiveUsers < 2_000L) {
        return RolloutRecommendation.HOLD_FOR_MORE_EXPOSURE
    }

    val crashPct = 100.0 * s.crashAffectedUsers /
        s.validDailyActiveUsers
    val anrPct = 100.0 * s.anrAffectedUsers /
        s.validDailyActiveUsers

    // The 0.60/0.40 limits belong to the synthetic lesson fixture.
    if (crashPct > 0.60 || anrPct > 0.40) {
        return RolloutRecommendation.HALT_AND_TRIAGE
    }

    // Still requires authorized review and provider-state checks.
    return RolloutRecommendation.READY_FOR_INDEPENDENT_REVIEW
}
```

Lớp policy này **không có** chức năng tăng rollout trực tiếp, và không biết Play fraction/app ID; đây là cố ý để tránh trộn quyết định với credential. Trong sản phẩm thật phải bổ sung **critical severity classification**, metric freshness, uncertainty, minimum duration, filters/segmented gate, concurrency, authorization và state persistence. Nếu source gửi W2 thiếu window complete, kết quả không tự biết `0,75%` đáng tin; cần quy trình khẩn khi có evidence P0 ngoài tổng hợp.

### 13.3. Kotlin JUnit test các nhánh quan trọng

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RolloutRecommendationTest {
    private fun snap(
        active: Long = 2400,
        crash: Long = 9,
        anr: Long = 6,
        sourceValid: Boolean = true,
        complete: Boolean = true,
        telemetry: Boolean = true,
        severe: Boolean = false,
        invariantFailed: Boolean = false
    ) = RolloutSnapshot(
        versionCode = 240100,
        validDailyActiveUsers = active,
        crashAffectedUsers = crash,
        anrAffectedUsers = anr,
        sourceValidated = sourceValid,
        windowComplete = complete,
        telemetryHealthy = telemetry,
        severeDataLossOrSecurityIncident = severe,
        criticalBusinessInvariantFailed = invariantFailed
    )

    @Test fun windowW1IsOnlyReadyForReview() {
        assertEquals(
            RolloutRecommendation.READY_FOR_INDEPENDENT_REVIEW,
            recommendRollout(snap())
        )
    }

    @Test fun windowW2BreachesBothGuardrails() {
        assertEquals(
            RolloutRecommendation.HALT_AND_TRIAGE,
            recommendRollout(snap(active = 8000, crash = 60, anr = 44))
        )
    }

    @Test fun missingDataCannotPass() {
        assertEquals(
            RolloutRecommendation.BLOCK_INSUFFICIENT_EVIDENCE,
            recommendRollout(snap(sourceValid = false))
        )
    }

    @Test fun smallSampleMustWait() {
        assertEquals(
            RolloutRecommendation.HOLD_FOR_MORE_EXPOSURE,
            recommendRollout(snap(active = 300, crash = 0, anr = 0))
        )
    }

    @Test fun dataLossOverridesLowSample() {
        assertEquals(
            RolloutRecommendation.HALT_AND_TRIAGE,
            recommendRollout(
                snap(active = 10, crash = 0, anr = 0, severe = true)
            )
        )
    }
}
```

Các test ở trên chỉ kiểm **hàm thuần** và **chưa chạy**; chúng không chứng minh Play API work, telemetry đúng, CI approved artifact đúng, coroutine/network races hay hiện tượng trên thiết bị thật. Tách integration tests cho data parser, snapshots, artifact/store adapter và E2E release dry run trên **test app** có quyền.

### 13.4. Hạn chế của policy engine

**Lỗi nếu áp máy móc:** W2 có 60 crash users và 44 ANR users nhưng bạn vô tình nhập 80.000 DAU thay vì 8.000; function sẽ trả signal quá thấp. Giải pháp là:

- Source identity và checksum/validation của snapshot, unit đúng.
- Metric source version, window start/end và aggregator completeness.
- Boundary checks/aggregation tests với fixture từ upstream.
- Human review khi số liệu giảm bất ngờ do telemetry outage.
- Một gate riêng theo **critical user journeys/segment** bên cạnh global crash/ANR.
- Log reasons của quyết định, không chỉ enum.

**Mã chạy đúng nhưng dữ liệu đầu vào sai vẫn dẫn tới quyết định sai**. Trạng thái `READY_FOR_INDEPENDENT_REVIEW` không phải `AUTO_PUBLISH`.

### 13.5. Policy thay đổi phải được versioned

Giả sử sau W2, một người sửa guardrail crash 0,60% → 0,90% rồi nói “V1 đạt”. Nếu người đó có quyền độc lập thay policy và publish, gate không có ý nghĩa. Cần:

- Policy version và hash được gắn với release stage.
- Approved change ticket nếu threshold hoặc sample min thay đổi.
- Audit người đề xuất/thực hiện/duyệt, thời điểm và lý do.
- Không retroactively làm biến mất **W2 breach** dưới policy trước.
- Có chính sách exception với owner, hạn hiệu lực, residual risk.
- Quyền sửa policy tách với quyền thao tác store.

Một quyền “quản cấu hình dashboard” có thể trở thành quyền gián tiếp “mở rộng rollout” nếu gate tin tất cả values từ dashboard mà không có integrity.

### 13.6. Điều khiển đồng thời khi hai người cùng thao tác

```text
Operator A reviews fraction=5% -> proposes 20%.
Operator B sees versionCode=240100 but proposes HALT.

Wrong:
  A's stale increase request commits after B's halt,
  reopening exposure unintentionally.

Safer:
  read latest Play state under release lock/ETag-equivalent
  enforce incident hold and approval version
  authorize transition from exact expected prior state
  serialize or reject conflicting write
  reconcile provider result even after timeout
```

Không giả Play Publisher API tự cung cấp một CAS primitive phù hợp mọi workflow; có thể cần release controller lock/transaction/reconciliation riêng. Khi API trả timeout, không gửi lại một lệnh tăng fraction mù quáng; kiểm trạng thái hiện hành và incident hold trước khi retry.

## 14. Tác vụ nền, dữ liệu ngoại tuyến và tác động khi hai phiên bản cùng tồn tại

### 14.1. Không để staged rollout phá API backward compatibility

Ở 5%, 20% hoặc ngay cả 100% configured, vẫn có thiết bị V0 không cập nhật. Backend phải hỗ trợ **V0, V1 và về sau V2** trong giai đoạn overlap được công bố. Rủi ro thường gặp:

- Server đổi schema/field bắt buộc khiến V0 không parse được.
- V1 gửi format sync mới mà server cũ chưa hỗ trợ.
- Feature flag bật global nhưng chỉ V1 hiểu.
- Token/auth behavior mới không tương thích phiên cũ.
- V1 migration DB khiến một draft không còn đọc được nếu user downgrade/sideload.
- Push payload gửi action mới cho V0.
- Background uploads chạy sau khi user chuyển account/logout.

Trước rollout, định nghĩa **contract version** và compatibility matrix server×client. Khi không thể hỗ trợ forever, có deprecation/update policy và thông báo minh bạch; không âm thầm phá workflow offline.

### 14.2. WorkManager và OS scheduling không có SLA tức thời

V1 có thể thay cách enqueue/cancel WorkManager jobs. Một job background không chạy trong 30 phút khi máy Doze/offline **không tự là bug**; OS quyết định lịch chạy theo constraints và trạng thái app. Tuy nhiên:

- Không đánh `OP-084=SYNCED` chỉ vì work enqueued.
- Không xoá local draft vì upload HTTP timeout.
- Retry có idempotency key/account owner và server receipt.
- Khi V0→V1, kiểm existing pending work/cursor/progress có được migrate/reconcile.
- Khi app force-stop, background work có thể không chạy tới lúc user mở lại.
- Khi V1 rollout halt, những máy đã cài V1 vẫn giữ outbox/workers V1.

Release gate nên đo **pending backlog age**, sync success sau reconnect và data safety; không biến một OS delay bình thường thành mục tiêu “100% jobs luôn chạy trong N giây”.

### 14.3. Migration dữ liệu có thể là lỗi lâu phát hiện

Một bug làm mất `NOTE-084` có thể không tạo crash. Thiết kế canary QA:

```text
Given:
  V0 installed, account A
  local note NOTE-084 with 2 media attachments
  pending outbox operation OP-084
  device offline for 20 minutes (synthetic)

When:
  update to V1, process recreated, device goes online

Then:
  NOTE-084 remains readable before sync
  OP-084 remains owned by A, not by account B
  server receipt confirms exactly-once effect semantically
  conflicts are detected, not overwritten silently
  media references still resolve
```

Đây là bài kiểm trên **test account và synthetic media**, không phải recipe làm việc trên dữ liệu người thật. “Exactly-once effect” đạt bằng idempotent server operation/receipt/reconciliation, không đồng nghĩa WorkManager chỉ execute đúng một lần.

### 14.4. Feature flag và staged rollout là hai tầng khác nhau

| Tầng | Điều khiển gì? | Không đảm bảo |
|---|---|---|
| Play staged rollout | Ai được phân phối binary V1 theo cơ chế Play | Người đã cài V1 sẽ ngừng chạy feature |
| Remote feature flag | Có chạy một code path hay không trong phiên bản hỗ trợ flag | Client offline nhận flag mới tức thì |
| Backend kill switch | Server có chấp nhận operation/endpoint nhất định không | UI/local migration của app tự được sửa |
| App version hotfix V2 | Thay client code/package trên máy đã update | Mọi thiết bị lập tức cài V2 |

Kết hợp giúp hạn chế blast radius nếu thiết kế từ đầu. Nhưng flag phải có **safe default**, cache/TTL policy, owner, audit và fallback khi offline. Không dùng một flag để “sửa” dữ liệu đã bị xóa trước đó. Một feature flag đổi độc lập với binary tạo **nhóm exposure mới**: cần ghi flag version trong telemetry để tránh đổ lỗi nhầm cho app version.

### 14.5. Tắt tính năng có thể phá giao thức

Ví dụ sau khi V1 đã tạo outbox operation với schema mới, tắt `offline-sync-v2` global có thể khiến client không parse được pending operation:

- Feature flag cần được đánh giá trước release với **existing persisted data**.
- Nếu không thể quay về engine cũ, thiết kế mode **read-only/quarantine/reconcile**, không tự drop operations.
- Backend cần nhận/convert payload hợp lệ từ cả V0/V1.
- Khi mở lại feature, không gửi trùng/cross-account.
- Track flag assignment và worker changes như một rollout riêng.

**Remote kill switch không phải phép thuật rollback**. Nó chỉ giới hạn code path có thể điều khiển và sẽ chịu độ trễ/cache/offline của thiết bị.

### 14.6. Camera/media và tác vụ nền trong rollout

V1 có thể cập nhật decoder hoặc camera permissions. Kiểm:

- Có segmentation theo codec/ABI/model/RAM/Android API level.
- Memory/bitmap downsampling không gây OOM trên low-RAM devices.
- Quyền camera optional; từ chối quyền không làm app không dùng được.
- Foreground capture ↔ background upload transition đúng lifecycle/owner.
- Media files trong app sandbox không bị dọn trước khi upload receipt.
- Tập ảnh migration/synthetic EXIF, không log vị trí/cảnh thật.
- Retry upload idempotent, app bị kill giữa upload không đánh “success”.

Một lỗi chỉ xuất hiện khi user quay phim dài hoặc có 500 ảnh có thể không được phát hiện trong 2.400 DAU của W1; phải thêm scenario device QA trước khi mở 100%.

## 15. Runbook khi phải halt rollout

### 15.1. Tình huống W2 đạt ngưỡng báo động

Theo **fixture W2**, Play đang cấu hình V1 rollout **20%**; nguồn đo giả định có 8.000 observed DAU, 60 crash-affected users (0,75%) và 44 ANR-affected users (0,55%). Cả hai vượt guardrail nội bộ 0,60% và 0,40%.

**Không nên làm:** tăng lên 50% vì “chưa ai báo lỗi”, báo “0,75% là nhỏ”, hoặc gộp V0 vào denominator làm rate V1 nhìn thấp. Cũng không nên vội xoá toàn bộ nháp người dùng để giảm crash count.

**Nên làm:**

1. Xác minh data quality, versionCode, measurement window và incident signatures nhanh.
2. **Giữ không mở rộng**, kích hoạt halt theo policy/quyền khi guardrail được xác nhận hoặc có high-severity incident.
3. Ghi actor, provider action/receipt/state, fraction, approved artifact digest, thời điểm.
4. Tạo incident có severity, owners (Android/backend/release/support/security nếu cần) và communication plan.
5. Kiểm user impact trong nhóm đã V1: crash traces, ANR stacks, offline data, worker receipts.
6. Dùng feature flag/server mitigation nếu an toàn và được kiểm; không hứa tức thì trên máy offline.
7. Nếu lỗi client thực, build V2 với versionCode lớn hơn, QA từ V0/V1→V2 và khai báo remediation.
8. Theo dõi hậu quả sau halt tới khi V1 active cohort giảm/được hỗ trợ.

### 15.2. Ai được quyền halt?

| Actor | Trách nhiệm |
|---|---|
| Release on-call | Chọn đúng app/version/track, kích hoạt halt nếu được ủy quyền |
| Android lead | Phân tích crash/ANR và xác nhận client regression |
| Backend lead | Đánh giá sync/API compatibility, server mitigation |
| QA owner | Reproduce ở device/API cohorts, test hotfix |
| Security/privacy | Tham gia khi có data loss/auth/privacy exposure |
| Product/support | Đánh giá ảnh hưởng khách hàng, thông báo minh bạch |
| Store admin | Dự phòng emergency với quyền có kiểm soát |
| Auditor | Đọc receipts/approvals không sửa kết quả |

Emergency halt nên được quyền nhanh nhưng **không mở toàn bộ signing/production admin** cho ai chỉ cần dừng rollout. Nếu Play API credential không hoạt động do sự cố CI, cần backup console/authorized operator có MFA; tránh để một automation outage biến thành không thể cứu user.

### 15.3. Người dùng đã V1 vẫn cần bảo vệ

```text
Before HALT:
  V0 active users
  V1 active users already updated
  eligible users not yet updated

After HALT:
  V0 still exists
  V1 users still run V1 unless they update later
  new rollout expansion is stopped per Play action
  V1 data/jobs/local migration are NOT automatically reverted
```

Cần theo dõi **V1 active share**, số user vẫn gặp crash sau halt và bản sửa đến họ qua versionCode mới. Không nhìn rollout fraction=halt rồi đặt V1 active users=0.

### 15.4. Rollout halt không chặn tất cả distribution paths

Play production halt không tự kiểm soát:

- Thiết bị cài binary ngoài Play trước đó.
- Internal/closed testing tracks vẫn đang phát phiên bản khác.
- App được cài từ enterprise MDM khác.
- Feature flag/backend behavior thay đổi độc lập.
- Thiết bị đã có V1 trong cache/đã install.
- Người dùng restore/reinstall theo cơ chế có thể khác tùy Play/provider state.

Một incident cần inventory **tất cả kênh phân phối** nếu rủi ro nghiêm trọng, nhưng không tự suy mọi channel chịu cùng một nút halt. Kiểm provider-level effective status và user exposure thực tế.

### 15.5. Quy trình báo cho người dùng và support

Thông báo nên nêu:

- Đối tượng/phiên bản có thể bị ảnh hưởng, theo bằng chứng hiện có.
- Hành vi cần tránh nếu có rủi ro mất dữ liệu (không yêu cầu destructive reinstall).
- Có phương án lưu giữ drafts/ảnh và cách liên hệ support.
- Khi nào bản sửa đã được **phát hành thực** (không chỉ “đang build”).
- Cập nhật tình trạng và những điều chưa chắc chắn, không cam kết rollback ngay.
- Không yêu cầu user gửi token/password hoặc raw ảnh nhạy cảm để debug.

Nếu một sự cố có nghĩa vụ thông báo bảo mật/pháp lý, phối hợp nhóm có thẩm quyền; tài liệu này không thay chính sách pháp lý áp dụng.

### 15.6. Xử lý dữ liệu nháp sau khi lỗi được xác nhận

Giả sử V1 làm hỏng cơ chế đọc `NOTE-084` sau một crash, nhưng bytes ảnh/SQLite vẫn còn trong sandbox:

1. **Không xoá dữ liệu** chỉ để app start lại nếu chưa phân tích.
2. Ngắt code path gây tiếp tục ghi hỏng khi có thể, bằng safe mode/feature flag.
3. Ghi metadata kỹ thuật tối thiểu, không upload raw nội dung.
4. Phát triển V2 có repair/reconciliation logic, test cases corrupted + healthy.
5. Kiểm outbox owner/session và idempotency, tránh gửi lại dưới tài khoản khác.
6. Thử migration/repair trên synthetic fixtures đại diện nhiều versionCode và device conditions.
7. Cung cấp support/recovery theo policy nếu dữ liệu người dùng thật đã mất.

**Không coi crash rate giảm là sự cố đã đóng** nếu note data corruption chưa được phục hồi hoặc người dùng vẫn bị chặn thao tác quan trọng.

## 16. Hotfix versionCode mới và kiểm chất lượng sau khắc phục

### 16.1. Vì sao không “đổi tên file V1 thành V2”?

Một release hotfix cần:

- Source code được fix/review riêng, không sửa source đã phê duyệt âm thầm.
- VersionCode mới đủ điều kiện cập nhật theo Android/Play semantics (ví dụ `240200` lớn hơn `240100`).
- Binary AAB mới, real SHA-256 digest và signing identity được xác minh.
- QA test đúng upgrade paths **V0→V2** và **V1→V2**.
- App schema/data repair, permissions/background work behavior tương thích.
- Release approval/target/notes mới; không tái sử dụng approval H-V1 cho H-V2.
- Monitoring/dashboard nhóm V2 riêng, không trộn V1.
- Phân phối qua Play theo cách/phạm vi provider hỗ trợ và được owner phê duyệt.

**VersionName** có thể là `2.4.1` để người dùng nhìn, nhưng logic update cần coi **versionCode** và signing trust là quan trọng. Một số app có nhiều artifact versionCodes do cấu hình thiết bị; phải kiểm versionCode ordering thực tế thay vì nghĩ mọi bản chỉ có một số.

### 16.2. Kiểm sửa lỗi bằng release candidate mới

Ví dụ test V2 (vẫn **chưa build thật**):

| Test | Xuất phát | Dự kiến |
|---|---|---|
| DB upgrade | V0/239900 | V2 đọc note và migrate an toàn |
| DB repair | V1/240100 với NOTE-084 lỗi giả | V2 không làm mất thêm dữ liệu |
| Pending WorkManager | V1 với OP-084 chưa ACK | V2 reconcile và không gửi trùng |
| Media decode | Ảnh EXIF lớn trên low-RAM | Không OOM; graceful fallback |
| Login/account switch | User A→B trong sync | Không cross-owner data |
| Permissions | Camera denied/limited | App vẫn cho lưu text-only draft |
| Offline app open | Không mạng hàng giờ | Draft còn, sync pending trung thực |
| API backward compatibility | V0, V1, V2 đồng thời | Backend xử lý đúng contract |
| Release signing | H-V2 AAB | Upload/app signing identities đúng |
| Crash/ANR monitoring | V2 trong test/prod staging | Distinct dashboards và mapping |

Tất cả expected results ở bảng là **yêu cầu test**, không phải tests đã pass. Không công bố V2 “khắc phục xong” trước khi có bằng chứng.

### 16.3. Một timeline hậu sự cố minh họa

```text
T0:  V1 20% snapshot W2 reports guardrail breach.
T1:  authorized operator requests halt.
T2:  Play confirms rollout state updated.
T3:  V1 users already updated still remain exposed.
T4:  backend mitigates safe code path where possible.
T5:  V2 candidate built/tested/approved; not automatically live.
T6:  V2 rollout begins under new release identity.
T7:  V2 adoption and health are measured independently.
T8:  incident closes only with data/business recovery evidence.
```

**Các mốc không có khoảng phút cụ thể** vì Play processing, app store review, telemetry lag, fix complexity và device update phụ thuộc điều kiện thực. Không hứa “sau 15 phút mọi người về bản cũ”.

### 16.4. Monitoring “hotfix tốt” đòi so nhiều nhóm

Sau V2, xem:

- Crash/ANR V2 ở cùng device/OS/region/use-case với V1.
- Tỷ lệ V1 still-active, số lỗi còn tồn tại.
- Data repair success và note/outbox integrity, không chỉ startup.
- V0 users có bị backend mitigation/flags làm hỏng không.
- App cold start/battery/performance, không chỉ crash.
- Release distribution/review state, actual update adoption.
- Tín hiệu privacy/security và user support tickets.
- Các migration paths khác nhau (V0→V2 so V1→V2).

Nếu V2 chỉ có 50 active users thì 0 crash chưa đủ kết luận V2 đã giải quyết lỗi toàn population. Tỷ lệ rollout sau hotfix cũng phải có policy cho **urgent high-severity safety fixes**; có thể mở nhanh hơn nếu cần nhưng vẫn ghi risk, approvals và monitoring.

### 16.5. Không làm mất chức năng khi bật/tắt server flags

Một hotfix server-side có thể chặn endpoint new sync engine chỉ cho V1. Nhưng phải đảm bảo:

1. Old clients V0 không nhận response schema lạ.
2. V1 giữ pending offline operations, không drop khi 503/disabled.
3. V2 có thể đọc/reconcile cả old/new op formats.
4. Không dùng client-provided `versionCode` làm **security authorization** cho backend.
5. Feature flag đánh giá theo trusted auth/account/operation context khi cần.
6. Có kế hoạch dỡ mitigation và rollback của **server config**, không đồng nhất với Play rollback.

**Một feature flag thay đổi tỷ lệ exposure của code path chứ không đổi bytes đã được cài**. Cần ghi version flag khi so metrics V1/V2.

### 16.6. Khi không thể phục hồi dữ liệu đã hỏng

Phải xử lý như incident data integrity:

- Xác minh phạm vi/mức độ chính xác bằng dữ liệu/chứng cứ được phép.
- Hạn chế ghi đè tiếp; bảo toàn logs và backups theo retention/consent.
- Có support/recovery options trung thực; không hứa repair toàn phần khi không có backup.
- Thông báo theo quy trình sự cố/quy định áp dụng nếu dữ liệu nhạy cảm.
- Root cause và regression tests cho migration/sync/camera.
- Không đóng ticket chỉ vì Android vitals trở về ngưỡng khi users bỏ app.

Staged rollout giảm khả năng tiếp cận ban đầu của lỗi nhưng **không làm nhẹ trách nhiệm với những người trong nhóm đã bị ảnh hưởng**.

## 17. Các quyết định gây nhầm lẫn thường gặp

### 17.1. “5% thì chính xác 5.000 người đã nâng cấp”

**Sai.** Trong fixture 100.000 × 5% = 5.000 là **nominal reach**, không phải actual installed/active count. Thực tế còn eligibility/device targeting/country, auto-update, thời điểm serving và telemetry. Dùng số liệu adoption được nguồn đo định nghĩa rõ.

### 17.2. “Không có crash trong Android vitals sáng nay”

**Chưa đủ.** Có thể dữ liệu chưa về, cohort quá nhỏ, consent/sampling thiếu, app crash trước khi mở thành công. Xem freshness/coverage và nguồn bổ trợ, không tăng rollout theo 0 dữ liệu.

### 17.3. “Crashlytics báo 99,5% crash-free sessions nên Play vitals 0,5%”

**Không nhất thiết.** Session crash-free metric và user-perceived crash rate khác population, mẫu số/definition/cửa sổ/SDK sampling. Không lấy `100 – crash-freeSessionsPct` làm Play user-perceived crash rate khi không có chứng cứ tương đương.

### 17.4. “Đã dừng Play thì tất cả máy về bản cũ”

**Sai.** Người đã update V1 vẫn cài V1; Android không cung cấp cơ chế Play staged halt để ép downgrade mọi thiết bị. Cần mitigation/V2/support và version adoption monitoring.

### 17.5. “Thấy lỗi chỉ trên API 26 nên cứ tăng production ở nơi khác”

Có thể cần device-targeting/region restriction theo provider policy, nhưng **không tự loại trừ users đang hỗ trợ** mà không xét trách nhiệm support và số người V1 đã chịu lỗi. Phải kiểm effective targeting, feature flag scope, test trên device thật, và impact người dùng. Một nhóm ít người vẫn có thể có data-loss severity cao.

### 17.6. “Thêm crash counts của nhiều ngày rồi chia cho hôm nay”

**Sai mẫu số.** Numerator multi-day events/users và denominator one-day DAU không đồng nhất. Cần tính theo mỗi ngày hoặc xây metric multi-day với distinct users deduped across period, ghi methodology. Không cộng daily distinct affected users như thể họ khác người qua mọi ngày.

### 17.7. “Một lỗi HTTP 503 tăng chứng minh V1 sync bug”

**Không mặc định.** Kiểm backend deploy, region, traffic spike, V0 cùng thời điểm, retry idempotency và request counts. 503 có thể do server; tuy vậy nếu V1 retry vô hạn gây quá tải backend thì client vẫn có trách nhiệm. Cần root cause, không chỉ correlation.

### 17.8. “100% rollout đồng nghĩa 100% active base lên V1”

**Sai.** Phần trăm cấu hình của release và tỷ lệ installed/active update khác nhau. Người offline, tắt auto-update hoặc không tương thích có thể còn V0 rất lâu. Backend compatibility và telemetry V0 vẫn cần.

### 17.9. “Chỉ cần nhìn crash/ANR thì xong”

**Thiếu.** Một lỗi làm mất ảnh nhưng không crash vẫn là blocker; cần workflow correctness, security/privacy, accessibility, performance, battery, background sync và data integrity. Data loss severity có thể vượt qua sample-size guard.

### 17.10. “Chúng ta có thể resume V1 sau khi dashboard hết đỏ”

**Không tự động.** Snapshot giảm có thể do user impact/adoption giảm, metric delayed hoặc vì backend feature bị tắt tạm thời. Phải có root-cause review, xác minh V1 an toàn hoặc quyết định V2, và approval mới nếu policy yêu cầu.

## 18. Ma trận 80 ca kiểm thử rollout và giám sát theo phiên bản

Các ca **`ROL-01…ROL-80`** là **test design đề xuất, CHƯA được thực thi**. Chúng kiểm release controller, candidate provenance, Google Play test app, telemetry parser, Android device lab và incident dry run. Không kết luận đã test 80 ca chỉ vì bảng có 80 hàng.

Mỗi ca ghi **run ID, full tested SHA, versionCode, app/track, actor, fraction, sample/window, expected vs observed, evidence ref và result**. Trạng thái kết quả:

- **PASS:** kịch bản được thực thi trong môi trường được phép và expected behavior có chứng cứ.
- **FAIL:** có evidence cho thấy expectation bị vi phạm.
- **NOT_RUN:** chưa thực thi; không viết PASS mặc định.
- **BLOCKED:** thiếu test app, quyền, telemetry/device hoặc dữ liệu cần thiết.
- **N/A:** không thuộc scope, có lý do/policy owner rõ.

### 18.1. Release artifact, track và cơ chế staged rollout (ROL-01…ROL-16)

| Mã | Tình huống | Kỳ vọng | Tầng |
|---|---|---|---|
| **ROL-01** | V1 AAB từ reviewed SHA | Manifest có full SHA, versionCode 240100, real artifact digest | CI |
| **ROL-02** | AAB bị thay sau phê duyệt | Publisher phát hiện digest mismatch, chặn upload | Integrity |
| **ROL-03** | Nhầm qaDebug APK thay prodRelease AAB | Release gate từ chối loại artifact/variant sai | Build |
| **ROL-04** | VersionCode V1 không cao hơn bản đang dùng | Phát hiện update/version conflict, không phát | Android |
| **ROL-05** | Release thử vào internal testing | Không gắn nhầm telemetry production cohort | Track |
| **ROL-06** | Production stage 5% được duyệt | Play state và audit ghi đúng track/version/fraction | Play test app |
| **ROL-07** | Một operator chọn sai applicationId | Policy deny release sang app khác | Authorization |
| **ROL-08** | Một operator thiếu production permission | Play/publisher từ chối, không tự cấp admin | IAM |
| **ROL-09** | Fraction 0.05 biểu diễn 5% | Policy parser tính 5%, không 0.05% | Math/contract |
| **ROL-10** | Eligible giả 100.000 và stage 5% | Nominal reach=5.000, không claim installed=5.000 | Reporting |
| **ROL-11** | Stage 20% mà actual updated installs=14.000 | Không thay denominator user crash rate bằng 20.000 | Metrics |
| **ROL-12** | Store xử lý release chưa serving | Stage status pending, chưa bắt đồng hồ user exposure | Play |
| **ROL-13** | Nhiều versionCodes cùng một release | Manifest có set versionCodes, không tự ép một code | Play/version |
| **ROL-14** | Countries/targeting khác policy đã duyệt | Gate từ chối target thay đổi không approval | Governance |
| **ROL-15** | Play status API timeout sau update | Reconcile state, không retry tăng fraction mù | Resilience |
| **ROL-16** | Commit cũ hoàn tất CI sau commit mới | Không overwrite approved release pointer/digest | Race |

### 18.2. Start, expand, halt, concurrency và hotfix (ROL-17…ROL-32)

| Mã | Tình huống | Kỳ vọng | Tầng |
|---|---|---|---|
| **ROL-17** | Bắt đầu 5% với approved candidate | ALLOW chỉ khi QA/security/provenance gate PASS | Controller |
| **ROL-18** | 5%→20% không có independent approval | BLOCK, không gọi API increase | Controller |
| **ROL-19** | W1 thiếu data freshness | BLOCKED/HOLD, không tự mở 20% | Policy |
| **ROL-20** | W1 đủ dữ liệu và guardrails healthy | READY_FOR_REVIEW, không auto-publish | Kotlin |
| **ROL-21** | W2 crash/ANR vượt policy | HALT_AND_TRIAGE và không tăng 50% | Policy |
| **ROL-22** | Operator halt V1 ở đúng app/track | Audit/provider receipt và release state được kiểm | Play test app |
| **ROL-23** | Halt V1 sau khi đã có updated users | V1 active users vẫn được theo dõi, không gán 0 | Monitoring |
| **ROL-24** | Một người yêu cầu resume V1 chưa root cause | Chặn cho tới khi có evidence/approval | Governance |
| **ROL-25** | Operator A increase đồng thời B halt | Incident hold thắng stale increase, không unhalt do race | Concurrency |
| **ROL-26** | Cancel CI trong lúc Play API processing | Không claim success nếu không có provider receipt | Integration |
| **ROL-27** | 20% configured nhưng users chưa update | Không tăng nếu chưa đủ valid exposure | Metrics |
| **ROL-28** | User V1 bị crash sau khi halt | Incident/traces tiếp tục được theo dõi | Device |
| **ROL-29** | V2 hotfix versionCode 240200 | New candidate, digest, QA/approval riêng | Release |
| **ROL-30** | V2 build khác nhưng dùng H-V1 approval | DENY provenance/approval mismatch | Integrity |
| **ROL-31** | Android/Play không hỗ trợ downgrade như kỳ vọng | Runbook không hứa rollback tự động về V0 | Recovery |
| **ROL-32** | Play rollout 100% configured | Adoption dashboard vẫn cho thấy V0 users | Reporting |

### 18.3. Crash, ANR, mẫu số, nguồn dữ liệu (ROL-33…ROL-48)

| Mã | Tình huống | Kỳ vọng | Tầng |
|---|---|---|---|
| **ROL-33** | V0 W0 40 crash users/8.000 DAU | Tính 0,50% | Math |
| **ROL-34** | V0 W0 24 ANR users/8.000 DAU | Tính 0,30% | Math |
| **ROL-35** | V1 W1 9 crash users/2.400 DAU | Tính 0,375% | Math |
| **ROL-36** | V1 W1 6 ANR users/2.400 DAU | Tính 0,25% | Math |
| **ROL-37** | V1 W2 60 crash users/8.000 DAU | Tính 0,75% | Math |
| **ROL-38** | V1 W2 44 ANR users/8.000 DAU | Tính 0,55% | Math |
| **ROL-39** | W2 crash 0,75% so baseline 0,50% | Báo +0,25 pp và +50% tương đối, không +50 pp | Reporting |
| **ROL-40** | W2 rate 0,75% so guardrail 0,60% | Ghi vượt +0,15 pp | Policy |
| **ROL-41** | Có 140 crash events ở 60 distinct users | Không dùng 140 thay numerator user-perceived rate | Parser |
| **ROL-42** | 60 crash users + 44 ANR users | Không mặc định có 104 distinct affected users | Analytics |
| **ROL-43** | Dữ liệu Android vitals đang chậm | Freshness=PARTIAL, không coi 0 mới là PASS | Monitoring |
| **ROL-44** | SDK crash-free sessions và Play user-rate khác | Không trộn units/denominators | Data contract |
| **ROL-45** | Test suite SDK reporting không khởi động khi cold crash | Ghi telemetry gap, bổ sung nguồn OS/Play | Observability |
| **ROL-46** | 24h window có 0 valid DAU | Rate=UNKNOWN/N/A, không chia 0 | Parser |
| **ROL-47** | Daily distinct users của W1/W2 trùng nhau | Không cộng thành multi-day unique count | Aggregation |
| **ROL-48** | Metrics bị lọc nhầm cả V0+V1 | Validator phát hiện version grouping sai | Aggregation |

### 18.4. Device/OS, offline, migration, feature flags (ROL-49…ROL-64)

| Mã | Tình huống | Kỳ vọng | Tầng |
|---|---|---|---|
| **ROL-49** | API thấp 6 crash users/120 DAU | Báo 5,00%, đồng thời low sample caveat | Segment |
| **ROL-50** | Một model 1 affected/20 active | Không kết luận bằng rate 5% đơn độc | Stats |
| **ROL-51** | SEG-B device mix Simpson's paradox | Overall tăng dù từng subgroup giảm; phân tích composition | Stats |
| **ROL-52** | V0→V1 Room migration với NOTE-084 | Draft tồn tại, nội dung có thể đọc | Device |
| **ROL-53** | Fresh install V1 không có dữ liệu cũ | Startup/onboarding/permissions hoạt động | Device |
| **ROL-54** | App crash trong migration rồi khởi động lại | Idempotent migration/repair, không mất note | Device |
| **ROL-55** | Mất mạng 20 phút với OP-084 pending | Không đánh SYNCED trước server receipt | Sync |
| **ROL-56** | WorkManager trì hoãn khi Doze | Không suy OS scheduling delay = app bug tức thời | Android |
| **ROL-57** | Logout A/login B khi old sync callback trả | Không ghi note/outbox A vào B | Security |
| **ROL-58** | Camera permission bị từ chối | Text-only workflow vẫn hữu ích | UX/privacy |
| **ROL-59** | Low-RAM device decode ảnh lớn | Không OOM; fallback an toàn | Media |
| **ROL-60** | Native ABI/codec crash riêng trên model | Phân đoạn đúng ABI/device/version | Crash triage |
| **ROL-61** | Feature flag off khi offline client chưa nhận | Monitoring không giả tất cả client đã tắt feature | Remote config |
| **ROL-62** | Tắt new sync engine khi còn pending new operations | Quarantine/reconcile, không drop outbox | Data integrity |
| **ROL-63** | Backend deploy gây 503 cả V0/V1 | Không quy 503 cho V1 một cách tự động | Causality |
| **ROL-64** | Client V0 và V1 cùng backend sau rollout | API backward compatibility verified | Contract |

### 18.5. Incidents, security, hotfix, release governance (ROL-65…ROL-80)

| Mã | Tình huống | Kỳ vọng | Tầng |
|---|---|---|---|
| **ROL-65** | P0 mất dữ liệu khi sample <2.000 | HALT ngay, severe override sample rule | Policy |
| **ROL-66** | Alert gửi nhầm app/track/version | Operator/controller từ chối hành động sai | Safety |
| **ROL-67** | Play halt chưa xác nhận provider state | Không claim đã hoàn thành halt | Audit |
| **ROL-68** | Incident còn V1 users sau halt | Tiếp tục support, telemetry và mitigation | Operations |
| **ROL-69** | V2 candidate chưa build nhưng dashboard hiển thị | `NOT_RELEASED`, không gán crash 0% | Reporting |
| **ROL-70** | V1→V2 database repair | Không xóa/mix account data; note integrity verified | Device |
| **ROL-71** | V0→V2 direct upgrade | Có QA path riêng, không chỉ test V1→V2 | Migration |
| **ROL-72** | Bản mapping.txt của V0 gán crash V1 | Detector reject mapping/symbol mismatch | Diagnostics |
| **ROL-73** | Crash attachment chứa raw user photo/token | Privacy gate chặn upload/public access | Security |
| **ROL-74** | Optional analytics permission/consent không có | App vẫn hoạt động, denominator coverage ghi rõ | Privacy |
| **ROL-75** | Incident alert P0 ngoài giờ | On-call có đường halt an toàn, MFA/audit | Incident |
| **ROL-76** | Rollout fraction tăng bởi bot thiếu approval | DENY và ghi security audit | SoD |
| **ROL-77** | Play API timeout sau halt | Reconcile trước retry và không mở lại do stale job | Resilience |
| **ROL-78** | W2 user-perceived rates vượt cả hai guardrails | Gate không tăng lên 50%; triage/halt | End-to-end |
| **ROL-79** | Sau V2, Android vitals tốt nhưng NOTE-084 chưa khôi phục | Incident không đóng chỉ theo crash rate | Business correctness |
| **ROL-80** | Các nhánh học thuật W0/W1/W2, SEG-A/B và hotfix | Tách fixture/cửa sổ, không cộng dữ liệu độc lập | Full exercise |

### 18.6. Xác minh bằng chứng theo test tier

| Tier | Bài test | Chứng minh được | Chưa chứng minh |
|---|---|---|---|
| **Unit** | Kotlin policy, math rates, source validation | Logic recommendation cho fixture | Google Play API/OS behavior |
| **Contract** | Metric schema/parser, versionKey join, upload manifest | Input/outputs chuẩn, error state | Số liệu production thật |
| **CI integration** | Artifact SHA/digest, role/approval, release controller dry run | Không tự phát file chưa duyệt trong setup test | Store sẽ phục vụ mọi thiết bị đúng |
| **Play test app** | Staged fraction/halt/resume với user có quyền | Provider behavior trong test app/account | Production rollout SLO hoặc real user cohorts |
| **Android device** | Room migration, camera, WorkManager, OOM | Behavior trên thiết bị/model test | Mọi OS/OEM/môi trường |
| **Production monitoring** | Android vitals/SDK/backend/support | Chất lượng trong population quan sát | Người không telemetry/nhóm ẩn do privacy |

Một bài test với mock Play API **không đủ** để tuyên bố operator đã biết halt thật trong Play Console; cần diễn tập trên môi trường được cấp phép và kiểm permissions/receipts. Không chạy thử halt trên app production hoặc chia sẻ private publisher credentials chỉ để làm nội dung học thuật.

## 19. Bài thực hành: quyết định tăng, giữ hay halt V1

### 19.1. Đề bài: vai trò và đầu vào

Bạn là release operator và QA reviewer của ứng dụng **Nhật ký hiện trường**. App có:

```text
App: com.example.fieldjournal
V0: versionName 2.3.9, versionCode 239900
V1: versionName 2.4.0, versionCode 240100
Candidate: field-journal-240100.aab
Approved digest label: H-V1 (not a real SHA-256)
Reviewed source SHA: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
Production rollout stages: 5% -> 20% -> 50% -> 100%
Guardrails for lesson: crash rate <=0.60%, ANR rate <=0.40%
Minimum synthetic DAU: 2,000
Critical incident: immediate halt/review regardless of DAU

Baseline V0 W0:
  active users = 8,000
  distinct crash users = 40
  distinct ANR users = 24

V1 W1 (5%):
  eligible population ~100,000 (simplified)
  nominal reach = 5,000
  observed installs = 3,200 (synthetic)
  active users = 2,400
  distinct crash users = 9
  distinct ANR users = 6

V1 W2 (20%):
  eligible population ~100,000 (simplified)
  nominal reach = 20,000
  observed installs = 14,000 (synthetic)
  active users = 8,000
  distinct crash users = 60
  distinct ANR users = 44
```

**W0/W1/W2 là các cửa sổ ngày riêng, không cộng distinct users giữa ngày.** Giả định dữ liệu đã qua kiểm freshness/completeness cho các phép tính ở nhiệm vụ A/B; các nhánh C–J bên dưới thay đổi điều kiện **độc lập**, không được gộp tất cả vào W2. Không có hoạt động Google Play nào được thực thi ở bài học này.

### 19.2. Nhiệm vụ A — đánh giá W1 để quyết định 5%→20%

**Đề:** tính crash/ANR rates V0 và V1, so guardrail, kiểm sample minimum và đề xuất. Liệt kê điều kiện ngoài số học còn phải đạt.

**Tự đối chiếu:**

| Metric | V0 W0 | V1 W1 | Ngưỡng V1 synthetic |
|---|---:|---:|---:|
| Crash-user rate | 40/8.000 = 0,50% | 9/2.400 = **0,375%** | ≤0,60% |
| ANR-user rate | 24/8.000 = 0,30% | 6/2.400 = **0,25%** | ≤0,40% |
| Observed DAU | 8.000 | **2.400** | ≥2.000 |

W1 **đủ điều kiện đưa sang independent review theo policy bài tập**, không tự động là **“production safe/100% ready”**. Phải kiểm release identity, source/telemetry validity, device coverage, NOTE-084/OP-084, API 26/low-RAM risk, Play processing và phê duyệt. Nếu dữ liệu chưa đủ freshness, kết quả chuyển thành BLOCKED/HOLD. Không coi W1 thấp hơn V0 là chứng minh quan hệ nhân quả.

### 19.3. Nhiệm vụ B — đánh giá W2 trước khi tăng 20%→50%

**Đề:** W2 có 8.000 active V1, 60 users crash và 44 users ANR. Tính số chênh so guardrails và baseline, quyết định.

**Tự đối chiếu:**

```text
Crash:
  60 / 8000 * 100 = 0.75%.
  Guardrail 0.60% -> +0.15 percentage points.
  V0 baseline 0.50% -> +0.25 percentage points;
  relative difference = (0.75 - 0.50) / 0.50 = +50%.

ANR:
  44 / 8000 * 100 = 0.55%.
  Guardrail 0.40% -> +0.15 percentage points.
  V0 baseline 0.30% -> +0.25 percentage points.

Recommended:
  DO NOT increase to 50%.
  Triage and HALT under lesson risk policy if confirmed.
  Preserve evidence and protect users already on V1.
```

Không đề xuất “tăng lên 50% lấy thêm mẫu” khi đã xác nhận vi phạm guardrails và có thể có data corruption. Nếu telemetry bị nhiễu, nghiên cứu nguyên nhân song song với containment theo severity.

### 19.4. Nhiệm vụ C — không có dữ liệu đầy đủ

**Nhánh độc lập C:** Play vừa phục vụ V1 cách đây 2 giờ, crash dashboard trả 0 events nhưng only 120 active users và Android vitals chưa complete.

**Tự đối chiếu:** `0/120=0` ở một nguồn chưa hoàn chỉnh **không** chứng minh an toàn. Source/window validity=FALSE hoặc sample 120 chưa đủ; gate = `BLOCK_INSUFFICIENT_EVIDENCE` hoặc `HOLD_FOR_MORE_EXPOSURE` theo input cụ thể, không tăng rollout tự động. Kiểm first V1 installs/active, SDK init/consent, data arrival và cần bao lâu quan sát theo policy; không suy ra Play không phân phối bản.

### 19.5. Nhiệm vụ D — mất dữ liệu dù crash rate thấp

**Nhánh độc lập D:** V1 chỉ 300 observed active users, 0 crash/0 ANR, nhưng test/support xác minh V1 overwrite nội dung `NOTE-084` sau migration.

**Tự đối chiếu:** đây là **critical business invariant/data-loss incident**. Gate = **HALT_AND_TRIAGE ngay**, bất kể dưới sample 2.000 và rate 0%. Ngăn thao tác phá dữ liệu khi có thể, giữ local drafts, phân tích rollback-free repair và hỗ trợ user. Không đợi một ngày để số crash tăng, vì dữ liệu bị ghi đè có thể không tạo crash.

### 19.6. Nhiệm vụ E — lỗi chỉ ở Android API cũ

**Nhánh độc lập SEG-A:** một nhóm có 120 DAU và 6 crash users, toàn V1 4.000 DAU và 24 crash users.

**Tự đối chiếu:**

| Nhóm | Numerator/Denominator | Rate |
|---|---|---:|
| Android API cũ | 6/120 | **5,00%** |
| Global V1 | 24/4.000 | **0,60%** |

Không lấy overall 0,60% để xóa nhóm API cũ; phải điều tra device/OS, stack trace, severity, reproduction và sample uncertainty. Nếu crash gây dữ liệu mất, halt/contain dù global không vượt. Nếu chỉ có 1/20 model crash, không tuyên bố chính xác 5% population sẽ lỗi mà chưa có thêm mẫu/evidence.

### 19.7. Nhiệm vụ F — composition bias

**Nhánh độc lập SEG-B:** dùng bảng hai nhóm thiết bị ở mục 10.4, không trộn với W1/W2.

**Tự đối chiếu:** V0 overall =25/10.000=0,25%; V1 overall =105/10.000=1,05%, dù trong từng subgroup V1 thấp hơn V0 một chút. Nguyên nhân là **tỷ trọng nhóm high-risk** của V1 cao hơn. Bài học: so per-segment và app version, đồng thời ưu tiên absolute risk/impact; đây là illustration của Simpson's paradox, không có nghĩa rollout chắc chắn tốt.

### 19.8. Nhiệm vụ G — Play đã halt thì còn cần làm gì?

**Nhánh độc lập G:** operator halt V1 production khi có 14.000 observed updated installs. Sau đó trong W3, support còn nhận báo cáo crash từ người đã cài V1.

**Tự đối chiếu:** bình thường có thể vẫn còn V1 users. Halt không uninstall/downgrade. Cần giữ support, crash/ANR V1 cohort monitoring, server/flag mitigation nếu có, phát triển V2 và đo adoption/repair. Không ghi `W3 crash=0` nếu chưa có số liệu. Không đổ lỗi Play vì “halt không hiệu lực” chỉ do users cũ vẫn chạy V1; kiểm provider status và **new serving** riêng.

### 19.9. Nhiệm vụ H — hotfix V2

**Nhánh độc lập H:** QA tạo V2 versionCode 240200, versionName 2.4.1, với patch media decoder và recovery note metadata. V2 **mới là candidate**, chưa được Play nhận.

**Tự đối chiếu:** cần:

- Source commit/CI/tests/real SHA-256 digest riêng, không dùng H-V1.
- Ký/upload đúng identity và Play production release policy.
- Test V0→V2 và V1→V2, NOTE-084/OP-084/media repairs, account A/B.
- Bảo toàn V1 support và backend compatibility.
- Theo dõi vitals V2 khi đã serving, không suy “0 errors” trước release.
- Approval cho bản hotfix đúng artifact/track/version.

Không thể chỉ đổi `versionName` để biến V1 thành hotfix đã sửa code. Nếu file đã build mới nhưng mang cùng approved digest H-V1 là sai provenance.

### 19.10. Nhiệm vụ I — quyền Play và artifact substitution

**Nhánh độc lập I:** một release bot có quyền production API nhưng nhận `field-journal-240100.aab` khác digest đã duyệt.

**Tự đối chiếu:** publisher phải **DENY** trước store call khi computed digest khác trusted approved digest. Dù bot được quyền track, permission không thay approval. Ghi audit actor, expected/actual digest refs, target track và incident status. Không copy key/JSON service account vào test report.

### 19.11. Nhiệm vụ J — backend 503 cùng lúc rollout

**Nhánh độc lập J:** cả V0 và V1 trong cùng quốc gia báo HTTP 503 tăng 10 lần khi backend deploy; chỉ crash/ANR V1 chưa đổi, sync success giảm.

**Tự đối chiếu:** điều tra backend deployment, region, retry/timeout, server capacity và client version-specific behavior. Có thể **HOLD expansion** vì business guardrail xấu, nhưng chưa được kết luận V1 client bug. Nếu V1 retry storm gây server overload, đó có thể là tương tác client/server cần fix V1. Không chỉ so stack trace; phối hợp backend metrics và verified outbox receipts.

### 19.12. Bảng quyết định cuối của bài thực hành

| Nhánh | Kết luận đúng | Điều tuyệt đối không suy |
|---|---|---|
| A – W1 | READY_FOR_REVIEW nếu toàn bộ evidence khác đạt | V1 chắc chắn an toàn 100% |
| B – W2 | **KHÔNG tăng 50%; HALT/triage theo policy** | Crash tăng 50 điểm phần trăm |
| C – dữ liệu thiếu | BLOCKED/HOLD | 0 events nghĩa là 0 risk |
| D – data loss | HALT/contain ngay | Phải đủ 2.000 DAU mới được dừng |
| E – Android API cũ | Segment-specific triage | Overall xanh xóa được subgroup risk |
| F – composition | Kiểm device mix/Simpson's paradox | So overall đủ để suy causality |
| G – sau halt | V1 còn users, cần theo dõi | Halt tự động downgrade/uninstall |
| H – hotfix V2 | New versionCode, new release evidence | Dùng H-V1 approval được |
| I – tamper | DENY release với digest mismatch | File cùng tên là file đã duyệt |
| J – backend 503 | HOLD/điều tra client-server | Tất cả 503 đều do V1 |

### 19.13. Phiếu ghi bằng chứng cho mỗi lần diễn tập

```text
ROLLOUT EXPERIMENT EVIDENCE
Exercise/Incident: ROL-DEMO-084/<branch A-J>
IsSynthetic: TRUE
AppId: com.example.fieldjournal
Provider/track: Play / production or test app
Release/versionCode: V0 / V1 / V2
Git full tested SHA: [...]
Artifact digest/ref: [...]
Approved fraction/current fraction: [...]
Actual Play state and receipt: [NOT_RUN by default]
Execution actor/permission: [...]

Metric:
  Source and definition: [...]
  Window start/end/time zone: [...]
  Data as of / completeness: [...]
  DAU denominator: [...]
  Distinct crash affected users: [...]
  Distinct ANR affected users: [...]
  Crash/ANR calculated rates: [...]
  Comparison cohort and source: [...]
  Segment/device/feature exposure: [...]
  Business invariants (notes/sync/media): [...]

Decision:
  PASS_FOR_REVIEW / FAIL_HALT / BLOCKED / NEEDS_REVIEW
  Proposed stage: [...]
  Reviewer/owner: [...]
  Incident ID: [...]
  Safety mitigation and user impact: [...]
  Test results (unit / Play test app / device / prod): NOT_RUN
  Residual uncertainty and deadline: [...]
```

Không ghi “Play production PASS” khi chỉ mới chạy hàm Kotlin trên mock, và không lưu raw crash user identifiers/ảnh thật trong phiếu. Nếu một số value thiếu, viết **UNKNOWN** kèm lý do, không tự bịa ra mốc thời gian/số người được phân phối.

## 20. Checklist trước, trong và sau staged rollout

### 20.1. Trước khi đưa V1 vào Play production

- [ ] Xác định full source SHA, tested SHA nếu khác PR head, run ID và CI attempt.
- [ ] AAB `prodRelease` đúng applicationId và versionCode, có SHA-256 **thực**.
- [ ] Release package phù hợp Play App Signing/upload-key policy, secret không nằm trong Git/PR runner.
- [ ] Release versionName/release notes/country/device support đúng và được duyệt.
- [ ] Mọi Play policy/declarations/targetSdk yêu cầu đã được kiểm theo tài khoản thực.
- [ ] QA kiểm unit, integration, instrumentation, device smoke và known high-risk journeys.
- [ ] Các test `NOT_RUN`/`SKIPPED`/quarantined có owner và release risk acceptance rõ.
- [ ] R8 mapping/native symbols đúng binary có thể truy lại sau crash.
- [ ] V0→V1 upgrade/migration trên devices có draft/media thật dạng synthetic fixtures.
- [ ] Fresh install, camera denied, offline reconnect, account switching A/B được kiểm.
- [ ] Backend phục vụ đồng thời V0 và V1 theo contract version.
- [ ] WorkManager/outbox retry không mất/nhân bản dữ liệu khi tiến trình bị giết.
- [ ] Feature flags có safe defaults và không bật code path chưa được kiểm.
- [ ] Metrics/telemetry release versionCode và data freshness hoạt động trên test devices.
- [ ] Có dashboard Play vitals, crash reporter, backend sync/perf và support incidents.
- [ ] Có on-call và backup actor có quyền halt, không chỉ một người đang đi nghỉ.
- [ ] Guardrails/min sample/time window/override cho P0/P1 đã được phê duyệt.
- [ ] Có plan V2/hotfix, server mitigations và phương án support cho existing V1 users.
- [ ] Production release approval khóa exact artifact digest, versionCode và fraction ban đầu.
- [ ] Kho logs/telemetry có quyền/retention, không chứa user photos/tokens hoặc raw notes.

### 20.2. Khi cấu hình staged 5%

- [ ] Đúng app `com.example.fieldjournal`/track `production`/versionCode `240100`.
- [ ] Fraction đúng 5% (không nhầm 0,05% hoặc 50%).
- [ ] Bản phát hành đã qua review/processing cần thiết, không suy serving từ upload.
- [ ] Ghi Play Console/API receipt, actor, thời điểm, status và countries/target.
- [ ] Có thông báo nội bộ mở cửa sổ giám sát và owner trực.
- [ ] Không gắn “eligible=100.000” thành “đã cài=100.000” hoặc “5.000”.
- [ ] Kiểm app version adoption/exposure thực và data sources availability.
- [ ] Bảo đảm test tracks không trộn vào production metrics nếu phân đoạn được.
- [ ] Kiểm initial migration failures và error spikes cho first-launch cohort.
- [ ] QA/Support nhận biết cách báo P0 data loss/critical security incident.

### 20.3. Khi quan sát W1 ở mức 5%

- [ ] Metric snapshot có window start/end, source, freshness và complete status.
- [ ] Numerator dùng distinct qualifying affected users khi tính user-based rate.
- [ ] Denominator dùng active users theo cùng metric source/window.
- [ ] Baseline V0 không bị trộn với V1 trong cùng denominator.
- [ ] Theo fixture W1, crash 9/2.400 = 0,375%; ANR 6/2.400 = 0,25%.
- [ ] Không nhầm mức chênh 0,125 điểm phần trăm với 12,5% tuyệt đối.
- [ ] Đánh giá sample size, low API/RAM, OEM/ABI, country/flag differences.
- [ ] Kiểm NOTE-084/OP-084 và media integrity, không chỉ crash/ANR.
- [ ] Xem crash signatures/ANR stacks, mapping/symbols có khớp V1 không.
- [ ] Kiểm backend/errors V0 so với V1 để tránh quy nhầm 503.
- [ ] Nếu thiếu telemetry, giữ rollout thay vì tự pass.
- [ ] Nếu có P0/P1 data loss, halt/contain ngay dù sample nhỏ.
- [ ] Trước tăng lên 20%, có independent approval và Play current-state verification.

### 20.4. Khi mở rộng lên 20% hoặc cao hơn

- [ ] Mỗi lần tăng fraction có approval và policy/risk assessment mới.
- [ ] Đã quan sát đủ exposure **sau** khi release thực serving ở fraction hiện tại.
- [ ] Đừng dùng dữ liệu trước lần tăng để nói nhóm mới đã được quan sát.
- [ ] Phân đoạn device/Android API/region và critical journeys tiếp tục được theo dõi.
- [ ] Khi W2 0,75% crash và 0,55% ANR theo fixture, **không** tăng 50%.
- [ ] Khi P0/P1 hoặc guardrail breach có owner quyết định halt và ghi receipt.
- [ ] Nếu rate giảm vì sampling/source outage, dashboard báo UNTRUSTED/UNKNOWN.
- [ ] Có cảnh báo cho người dùng đã cài V1, feature/server mitigation nếu cần.
- [ ] Dashboard không tự thay đổi approval thresholds khi metric xấu.
- [ ] Không để hai operators có thể tăng fraction sau incident halt từ stale state.

### 20.5. Sau halt hoặc khi phát hành V2

- [ ] Kiểm Play trạng thái halt thực tế, không tin một API timeout là thành công.
- [ ] Vẫn đo existing V1 active users; không đặt exposure=0 vì đã halt.
- [ ] Báo incident owner, severity và root-cause tracking.
- [ ] Bảo vệ local drafts/outbox và tránh destructively clearing data.
- [ ] Có V2 new source SHA, versionCode, artifact digest và release approvals.
- [ ] V0→V2 và V1→V2 migration/repair đều được kiểm trên synthetic data.
- [ ] App V2 hỗ trợ WorkManager jobs/owner fencing chưa hoàn tất từ V1.
- [ ] API backend giữ compatibility cho versionCode còn tồn tại.
- [ ] Monitor adoption V2, crash/ANR, business correctness và remaining V1 complaints.
- [ ] Support/cập nhật store notes thông báo trung thực trạng thái fix/rollout.
- [ ] Không đóng incident chỉ vì một ngày crash rate thấp sau khi ít users active.
- [ ] Postmortem ghi vì sao canary chưa phát hiện lỗi, test/monitoring/guardrail gaps.
- [ ] Lưu immutable provider receipts/approvals/changelogs và retention đúng privacy.

## 21. Vận hành release giữa các nhóm và các trường hợp ngoại lệ

### 21.1. RACI giản lược cho một lần tăng rollout

RACI: **R** thực hiện, **A** chịu trách nhiệm quyết định, **C** tham vấn, **I** nhận thông báo.

| Hoạt động | Release operator | Android lead | QA | Backend lead | Security/privacy | Product owner |
|---|---|---|---|---|---|---|
| Chuẩn bị AAB/provenance | C | A/R | C | I | C | I |
| Chạy smoke/migration tests | I | C | A/R | C | C | I |
| Xác nhận telemetry quality | C | R | R | C | C | A theo policy |
| Duyệt fraction 5→20 | R | C | C | C | C nếu risk | A |
| Gửi lệnh Play và kiểm receipt | A/R | I | I | I | I | C |
| Phân loại severe data loss | C | R | R | R | A nếu privacy/security | C |
| Halt rollout P0 | A/R theo emergency policy | C | C | C | C/A theo mức | I |
| Phát triển/test V2 | C | A/R | R | C | C | I |
| Đóng incident | R | C | C | C | A theo incident governance | C |

Tùy tổ chức, một người có thể kiêm nhiều vai trò; RACI không thay store IAM/CI approvals. **Người duyệt và người trực tiếp sửa policy threshold không nên có khả năng âm thầm hợp thức hóa sự cố.**

### 21.2. Quy trình họp release health ngắn

Một checklist điều hành tại mỗi stage:

```text
1. Read appId, versionCode, exact AAB digest and Play release state.
2. Read configured fraction and actual observed active exposure.
3. Check latest complete windows and freshness of each data source.
4. Show numerator, denominator, rate, baseline, device/API segments.
5. Review P0/P1 incidents and NOTE-084/OP-084 business invariants.
6. Review rollout risks: offline/camera/permissions/backend flags.
7. Decide HOLD / HALT / READY_FOR_REVIEW.
8. If increasing, obtain independent approval on exact next fraction.
9. Execute only through authorized Play operator, verify provider receipt.
10. Publish safe internal summary and set next decision checkpoint.
```

Không biến cuộc họp thành mục tiêu “luôn phải tăng fraction”. Quyết định **HOLD** khi không đủ dữ liệu là kết quả vận hành hợp lệ. Nếu có dấu hiệu P0, không chờ hết cuộc họp.

### 21.3. Một ví dụ biên bản quyết định W2

```text
Release: REL-DEMO-084
AppId: com.example.fieldjournal
VersionCode: 240100
Fraction configured: 0.20 (synthetic)
Decision: HALT_AND_TRIAGE (recommendation)
Data source: SYNTHETIC_VITALS_FIXTURE
Window: W2 (complete in exercise only)
Observed V1 DAU: 8000
Crash users/rate: 60 / 0.75%
ANR users/rate: 44 / 0.55%
Policy: crash <=0.60%, ANR <=0.40% (synthetic)
Business risks: NOTE-084 / OP-084 need further checks
Play API/Console action: NOT_EXECUTED
Provider receipt: NONE (lesson only)
Next step: authorized operator verifies and halts in real incident
Audit owner: release on-call
```

Điều quan trọng: ngay cả “biên bản” cũng **không khẳng định Play đã halt** khi công cụ chưa chạy. Trong production, sau khi thao tác, điền chính xác `requested/acknowledged/servedState` và mốc thời gian từ provider; các field nhạy cảm cần quyền truy cập thích hợp.

### 21.4. Ngân sách thời gian trực và cảnh báo

Không có một SLA universal “mỗi staged rollout phải 24 giờ”. Thời gian dwell phụ thuộc:

- Thói quen active của người dùng (daily/weekly, offline dài).
- Độ trễ Android vitals/crash SDK/backend metrics.
- Mức rủi ro thay đổi (UI text vs DB migration).
- Số active users/thời điểm/region/device exposure.
- Có direct mitigation/hotfix hay không.
- Play processing/review và on-call availability.

Một app dùng mỗi tuần một lần có thể cần quan sát **hàng tuần** để thấy lỗi; 24 giờ có thể chỉ thu 2% người dùng thực sự chạy feature. Với lỗi nghiêm trọng, cần phản ứng **ngay khi có evidence**, không chờ hết dwell.

### 21.5. Canary ngoài Play và rollout qua MDM

Với doanh nghiệp có kênh MDM hoặc phát hành nội bộ:

- Google Play fraction không điều khiển các kênh khác.
- MDM có nhóm thiết bị/vòng triển khai và policy riêng; giữ identifier/digest.
- Nếu cùng applicationId/signing trust nhưng installer khác, dữ liệu telemetry cần ghi distribution source nếu có thể xác minh.
- Không phân phối APK/keystore tùy tiện cho người dùng để “test rollout”.
- Có thể có policy chặn nâng cấp tự động hoặc buộc cập nhật qua thiết bị quản trị.
- Khi incident, phối hợp admin các kênh khác, không giả nút halt Play cứu tất cả.

Trên các kênh khác, thuật ngữ “staged rollout” có thể có semantics khác; không sao chép `userFraction` của Android Publisher API sang MDM.

### 21.6. Khi dùng Flutter/React Native/Kotlin Multiplatform

Mặc dù bài này tập trung Android:

- Framework release vẫn tạo **Android AAB** với package/versionCode/signing identity/Play track.
- Plugin native (camera, SQLite, push, background tasks) chịu ảnh hưởng theo Android API/OEM.
- Shared Dart/JS/Kotlin code có thể được test trên môi trường khác, nhưng **runtime Android trên device vẫn cần giám sát**.
- Một thay đổi shared code có thể tạo regression iOS riêng; **không gộp crash rates Android/iOS** vì user populations và distribution semantics khác.
- Có thể dùng release train chung để điều phối business, nhưng Android Play rollout và iOS phased releases là **hai controls/platforms khác nhau**, với telemetry/rollout evidence riêng.
- Nếu backend flag ảnh hưởng cả hai, cần xem impact cross-platform trước khi tắt bật.

Mọi bản phát hành đều cần gắn **binary thực, kênh phân phối và source/test evidence**; không chỉ tên framework.

### 21.7. Vấn đề privacy và dữ liệu thấp mẫu

Phân chia cohort nhiều chiều (API x model x region x account) có thể tạo những nhóm chỉ vài người, làm tăng rủi ro re-identification. Cách phòng:

- Dùng aggregation và ngưỡng công bố phù hợp, tránh raw user IDs trong dashboard.
- Ẩn nhóm nhỏ ở giao diện chung nhưng vẫn có security incident path được phân quyền.
- Không gửi raw screenshots, ảnh công trường, location, note text hoặc session tokens vào crash provider.
- Test dùng synthetic users/notes/media.
- Ghi consent/SDK coverage khi làm denominator, nhưng không suy “người thiếu consent khỏe mạnh”.
- Giữ logs/retention theo chính sách và quy định áp dụng.
- Quyền release operator xem aggregated health không đồng nghĩa xem mọi dữ liệu cá nhân.

Một dashboard chỉ dành cho QA nên có **cấu trúc tối thiểu đủ điều tra**; chi tiết nhạy cảm thuộc kho forensic restricted nếu bắt buộc.

## 22. Tối ưu chất lượng quyết định: phân biệt signal, noise và tác động

### 22.1. Guardrail không phải chỉ số duy nhất

Một đội giám sát tốt có thể xếp metrics theo ba loại:

| Loại | Ví dụ | Cách sử dụng |
|---|---|---|
| **Safety guardrail** | Data loss, privacy exposure, auth boundary failure | Emergency halt/containment không phụ thuộc sample |
| **Reliability guardrail** | User-perceived crash/ANR, server 5xx, migration failures | Gate theo rate/severity/sample/window |
| **Product/performance signal** | Startup p95, sync time, battery drain, active usage | Theo dõi regression có điều kiện và chất lượng |

Một số quality signals xấu nhưng chưa chắc do binary V1 (ví dụ backend latency tăng trên cả V0 và V1); release operator vẫn có thể **hold expansion** vì user experience xấu dù root cause nằm phía server. Đừng cố gắn một lỗi cho đúng team trước khi hạn chế tác hại.

### 22.2. Một metric vượt ngưỡng đôi khi vẫn cần kiểm định nguồn

Một dashboard có thể:

- Nhận dữ liệu W1 trễ sau khi fraction đã tăng lên 20%.
- Trộn V0/V1 vì version filter mất khi app upgraded.
- Tính số crash **events** như số crash **users**.
- Chỉ ghi DAU của users đồng ý analytics nhưng crash numerator đến từ nguồn rộng hơn.
- Dùng tỷ lệ chưa cập nhật với snapshot backend mới.
- Nhiều test devices bị tính như production users.

Khi không có **P0/P1 evidence**, xác minh nguồn có thể tránh halt nhầm. Nhưng trong sự cố rõ ràng như data-loss, không chờ sửa dashboard mới bảo vệ người dùng. Cần song song **data validation** và **incident safety**.

### 22.3. Baseline khác không đồng nghĩa nguyên nhân được chứng minh

Để hiểu W2 cao hơn W0:

1. Có versionCode/track chính xác không?
2. Cùng type metrics, cùng data provider, cùng definition/window không?
3. Có thay backend/flags, phân phối region, device mix, update timing?
4. Cùng seasonality/time-of-week/usage intensity?
5. V1 tạo crash signature mới hay chỉ tăng traffic đến lỗi cũ?
6. Có severity cao dù percentage thấp?

Muốn khẳng định quan hệ nhân quả mạnh, có thể cần phân tích thống kê/experiment design có thiết lập cohort hợp lệ. **Staged rollout mặc định không phải A/B experiment có assignment/measurement cân bằng mà bạn có thể tự kiểm soát**.

### 22.4. Những câu nói gây sai lệch

| Phát biểu rủi ro | Viết lại có bằng chứng |
|---|---|
| “5% người dùng đã update” | “Play configured staged 5%; observed V1 installs theo nguồn A là N” |
| “Tất cả số liệu hôm nay 0 lỗi” | “Snapshot hiện có X users, data as-of T; một nguồn còn delay” |
| “Crash rate tăng 50% nghĩa là 50% người dùng crash” | “W2 0,75% so baseline 0,50%, +0,25 pp, +50% tương đối” |
| “Play halt xong thì rollback hoàn tất” | “Play confirmed halt; V1 existing users vẫn cần theo dõi/mitigation” |
| “V2 đang build tức là fix đã phát” | “V2 candidate chưa approved/uploaded/serving; versionCode=240200 theo kế hoạch” |
| “Dashboard xanh nên được tăng fraction” | “Release gate READY_FOR_REVIEW; cần sample, device coverage và approval” |
| “Tỷ lệ ANR 0,55% tức 44 ANR events” | “44 distinct ANR-affected DAU/8.000; event count khác” |
| “V1 không có data loss vì không crash” | “Cần invariant tests và user support/data repair evidence” |
| “Chạy Gradle unit tests là đã test Play release” | “JVM unit tests thuộc scope riêng; AAB/device/store cần chứng cứ khác” |
| “Hôm qua đã 20%, hôm nay tự lên 50%” | “Tăng fraction là quyết định mới cần fresh evidence và approval” |

### 22.5. Cần cảnh báo nào sau khi đã rollout 100%?

**Hoàn thành 100% không phải kết thúc monitoring.** Bản V1 hoặc V2 vẫn có thể tạo:

- Crash sau 7 ngày/ứng dụng có dữ liệu lớn.
- Một lỗi ở model mới xuất hiện trong population.
- Độ trễ WorkManager gây backlog trên máy ít mở app.
- Xung đột đồng bộ xảy ra khi nhiều user trở lại mạng sau kỳ nghỉ.
- Memory/battery regression lũy tích.
- Backend backward-compatibility issue với users chậm update.
- Security/privacy incident chỉ được phát hiện sau khi app ở production nhiều ngày.

Tiếp tục theo dõi **đến khi hết support** và duy trì khả năng symbolication bằng đúng mapping/native symbols. Staged rollout là một bước quản lý rủi ro lúc phân phối, không thay vòng đời vận hành lâu dài.

### 22.6. Theo dõi hiệu quả của chính quy trình rollout

Đội có thể đo chất lượng release operations:

- % releases có artifact/provenance/QA approval đầy đủ.
- % stages được mở rộng khi snapshot chưa complete (mục tiêu nên rất thấp).
- Incident detection-to-halt request time và **provider effective-state confirmation** time, nêu định nghĩa.
- Thời gian từ phát hiện đến khi hotfix V2 available/observed adoption.
- Tỷ lệ false alert do nguồn telemetry/aggregation.
- Phần trăm critical device cohorts được thử trước khi 100%.
- Missing mapping/symbolication rate theo released versions.
- User-impact count và data repair completion, không chỉ crash rate.

Đừng trộn **latency phát hiện**, **thời gian ra quyết định**, **lệnh API được nhận**, **Play serving state cập nhật**, **người dùng cài V2** thành một con số “recovery time” không định nghĩa. Mỗi stage có dependency và nguồn evidence khác nhau.

### 22.7. Khi nào được thay đổi rollout policy?

Một policy 5→20→50→100 là ví dụ, không phải công thức tối ưu mọi app. Sửa theo:

- Tần suất sử dụng app và thời gian cần để đủ exposure.
- Mức độ thay đổi (network library vs text/copy).
- Rủi ro data migration/offline/mobile device compatibility.
- Incident history và expected crash baseline.
- Số lượng active users và phân bố API/OEM.
- Tốc độ provider processing và khả năng on-call.
- Cost of failure/rollback constraints.

Việc thay thresholds/fractions cần approval, audit và regression analysis; **không nới guardrail chỉ vì release đang đỏ**.

### 22.8. Không có một nút “tự làm tất cả”

Một automation rollout hoàn chỉnh phải kiểm:

```text
  Trusted build + approved digest
              |
              v
  Authorized Play state read
              |
              v
  Version/track/country comparison
              |
              v
  Data sources validated and complete?
              |
              v
  Severe incident? ----yes----> HALT / containment
              |
             no
              |
              v
  Sample / segment / business gates healthy?
              |
              v
  Independent approval and protected credential
              |
              v
  Idempotent safe state change, provider receipt
              |
              v
  Fresh observation cycle and review
```

Vì Play state, artifacts, telemetry và incident statuses có thể thay đổi **giữa thời điểm đọc và lúc ghi**, cần kiểm concurrency, stale approvals và retries. Một workflow chỉ dựa cron + crash threshold mà không kiểm exact version/track/digest có thể làm tăng rollout **nhầm release**.

## 23. Câu hỏi tự kiểm tra

1. Vì sao một bản AAB được Play chấp nhận chưa chứng minh app an toàn trên mọi thiết bị?
2. Staged rollout khác internal/closed/open testing tracks thế nào?
3. Sự khác biệt giữa Play rollout fraction và số observed updated installs là gì?
4. Với 100.000 eligible giả định, 5% cho nominal reach bao nhiêu? Vì sao chưa biết chính xác số đã cài?
5. `versionName` và `versionCode` có vai trò khác nhau thế nào khi so chất lượng?
6. Vì sao cần full source SHA và real SHA-256 digest của artifact thay vì chỉ tên `release.aab`?
7. Người có quyền ký AAB có mặc nhiên được production rollout trên Play không?
8. Nếu dùng Play App Signing, upload key khác app signing key ở điểm nào?
9. Một Play production release có thể có nhiều versionCodes và device variants không? Hệ quả cho dashboard?
10. Các mốc Play upload/processing/serving/first V1 active có phải cùng một thời điểm không?
11. Khi cấu hình staged 5%, một người đã nhận binary qua testing track có nhất thiết thuộc production cohort không?
12. User-perceived crash rate theo người dùng khác số crash events thế nào?
13. Một user gặp năm crashes trong cùng ngày đóng góp bao nhiêu vào distinct affected users?
14. Tính crash rate V0 W0 với 40 crash-affected users/8.000 observed DAU.
15. Tính ANR rate V0 W0 với 24 ANR-affected users/8.000 DAU.
16. Tính crash rate V1 W1 với 9/2.400 và giải thích đơn vị.
17. Tính ANR rate V1 W1 với 6/2.400.
18. V1 W1 0,375% crash so V0 0,50% thay đổi bao nhiêu điểm phần trăm?
19. Tính crash rate V1 W2 với 60/8.000 và so ngưỡng nội bộ 0,60%.
20. Tính ANR rate V1 W2 với 44/8.000 và so ngưỡng 0,40%.
21. W2 crash 0,75% so V0 0,50% tăng bao nhiêu điểm phần trăm và bao nhiêu phần trăm tương đối?
22. Vì sao 60 crash users cộng 44 ANR users không chứng minh 104 unique users bị ảnh hưởng?
23. Tại sao không thể chia 140 crash events của W2 cho DAU rồi gọi đó là user-perceived crash rate?
24. Với 2.400 observed DAU ở W1, gate bài học yêu cầu thêm những điều kiện nào ngoài cỡ mẫu?
25. Nếu Play vitals báo 0 crash nhưng dữ liệu chưa hoàn chỉnh, gate phải là gì?
26. Nếu có P0 data loss chỉ trên 300 users và 0 crash, có cần đợi đạt sample minimum 2.000 không?
27. Crash-free sessions của một SDK có đồng nhất với user-perceived crash rate trên Android vitals không?
28. Sự khác nhau giữa `HALT rollout` và `HOLD expansion` là gì?
29. Sau khi halt V1, người đã cài V1 có bị ép downgrade về V0 không?
30. Vì sao hotfix V2 cần versionCode mới và approval/digest riêng?
31. Trong migration V1→V2, vì sao phải kiểm lại pending WorkManager jobs và local drafts?
32. Vì sao V0→V2 direct upgrade cũng cần test riêng khi người dùng cập nhật chậm?
33. Nếu V1 lỗi trên Android API thấp, nhóm thiết bị cần được phân tích như thế nào?
34. Một nhóm 6 crash users/120 DAU có rate bao nhiêu và cảnh báo thống kê gì?
35. Simpson's paradox ở ví dụ SEG-B dạy điều gì về composition bias?
36. Nếu HTTP 503 tăng trên cả V0 và V1 khi backend deploy, có thể khẳng định lỗi client V1 không?
37. Remote feature flag khác Play staged rollout và backend kill switch như thế nào?
38. Một người dùng offline có luôn nhận được remote flag mới tức thì không?
39. Khi tắt `offline-sync-v2` nhưng đã có pending operations schema mới, cần xử lý gì?
40. Vì sao Play rollout 100% configured không đồng nghĩa mọi active users đã lên V1?
41. Ghi `versionCode` từ app runtime có đủ để chứng minh Play production track cohort không?
42. Những thông tin nào phải redact khỏi crash/ANR logs và camera screenshots?
43. Một release dashboard cần những trường gì để phân biệt dữ liệu stale/partial/complete?
44. Khi operator A tăng fraction và operator B halt gần cùng lúc, release controller cần kiểm gì để tránh stale write?
45. Tại sao `READY_FOR_INDEPENDENT_REVIEW` trong Kotlin policy không có nghĩa tự gọi Play API?
46. Vì sao một thử nghiệm Android device trên API 35 không thay thế test API 26/low-RAM nếu app hỗ trợ?
47. Một incident đã hạ crash rate nhưng `NOTE-084` chưa phục hồi; có nên đóng incident không?
48. Nhóm V1 đã cập nhật và nhóm Play eligible khác nhau thế nào khi quyết định customer communications?
49. Vì sao rollback một AAB cũ với versionCode thấp không phải giải pháp Play phổ quát?
50. Bằng chứng tối thiểu nào cho phép bạn nói “bản 2.4.0 đã qua bước 5%, có thể xem xét nâng lên 20%” mà không khẳng định quá mức?

## 24. Kết luận: staged rollout là một quá trình ra quyết định liên tục

Staged rollout Android không chỉ là nhập tỷ lệ 5%, 20%, 50%, 100% trong Google Play Console. Đây là **một chu trình có bằng chứng**, bắt đầu từ binary và nguồn đã được kiểm thử, tiếp diễn qua phân phối thực, cohort exposure, chất lượng theo phiên bản, vận hành trực và phương án khôi phục:

```text
RELEASE IDENTITY
  reviewed full Git SHA + versionCode + signed AAB digest
       |
       v
APPROVED PLAY PRODUCTION STAGE
  app / track / countries / fraction / actor / receipt
       |
       v
OBSERVED VERSION COHORT
  updated installs -> active DAU -> feature-exposed users
       |
       v
QUALITY EVIDENCE
  Android vitals + crashes + ANRs + backend/notes/media/sync
  source definitions + numerators/denominators + data freshness
       |
       v
RELEASE GATE
  sufficient evidence + device segments + critical safety signals
       |
       +--> READY_FOR_REVIEW -> approved expansion
       |
       +--> HOLD / BLOCKED -> fix monitoring or observe longer
       |
       +--> HALT -> protect already-updated users + investigate
                        |
                        v
                  hotfix V2, new versionCode, new QA/approval
```

Trong tình huống **Nhật ký hiện trường**, baseline V0 có crash 0,50% và ANR 0,30%. V1 ở W1 sau 5% có crash **0,375%** và ANR **0,25%**, đủ đưa sang bước review nếu monitoring, sample, data integrity và approvals đều đạt. Sau mở rộng lên 20%, V1 ở W2 có crash **0,75%** và ANR **0,55%**, vượt hai guardrails học thuật nên **không tăng lên 50%**; theo playbook phải triage/halt và tiếp tục chăm sóc những người đã nâng cấp. Một bản V2 với versionCode 240200 nếu được tạo là **release mới cần kiểm riêng**, không phải thao tác đảo V1 về V0.

Các số **100.000 eligible, 3.200/14.000 observed installs, 2.400/8.000 observed DAU, ngưỡng 0,60%/0,40%, cỡ mẫu 2.000, các cửa sổ W0/W1/W2, nhánh SEG-A/B và 80 ca ROL** đều là dữ kiện **synthetic** dùng để học cách tính và quyết định. Chúng **không là metrics đo thực, ngưỡng chính thức của Google hay bằng chứng một release đã được triển khai**.

Một ứng dụng có camera, offline storage, quyền tùy chọn, các công việc WorkManager và backend sync đòi hỏi giám sát **data correctness, quyền riêng tư, hiệu năng và migration** bên cạnh crash/ANR. Trong một rollout, điều cần hỏi không chỉ “bao nhiêu phần trăm user đã được phục vụ” mà là **“đúng binary nào đang ở đâu, ai đã thực sự sử dụng, nhóm nào có rủi ro, dữ liệu nào đáng tin, và chúng ta có thể bảo vệ người đang dùng bản này ngay bây giờ bằng cách nào?”**

**Nguyên tắc cuối:** chỉ mở rộng khi dữ liệu **đúng phiên bản, đúng cửa sổ, đúng mẫu số và đủ tin cậy**, không có sự cố an toàn chưa giải quyết và có approval hợp lệ. Khi rủi ro vượt ngưỡng, **giữ hoặc halt có kiểm chứng**, không hứa rollback tự động; phát hành bản sửa với provenance riêng và theo dõi đến khi **người dùng lẫn dữ liệu được bảo vệ**, không chỉ khi biểu đồ trở lại màu xanh.











