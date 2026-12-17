# Xử lý yêu cầu rà soát hoặc phát hiện lỗi trong quá trình phát hành

Một bản Android App Bundle (AAB) tải lên Google Play Console có thể bị yêu cầu bổ sung thông tin đăng nhập cho người rà soát, bị phát hiện thiếu khai báo quyền trong **App content**, hoặc qua pre-review checks nhưng vẫn bị **Rejected** ở bước đánh giá chính thức. Một bản khác đã phát hành theo staged rollout 5% lại phát sinh ANR, crash hoặc mất bản nháp ngoại tuyến. Hai nhóm tình huống này đều xảy ra “trong quá trình phát hành”, nhưng **quyền hành động, bằng chứng, phạm vi người bị ảnh hưởng và đường phục hồi hoàn toàn khác nhau**.

Bài **“Xử lý yêu cầu rà soát hoặc phát hiện lỗi trong quá trình phát hành”** thuộc chương **Phát hành Android**, dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS bằng SDK gốc, làm việc với lifecycle, quyền truy cập, offline storage và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng. Trọng tâm của bài là **quản trị phát hành Android trên Google Play** và cách xử lý có hệ thống khi bị yêu cầu rà soát hoặc khi chất lượng, quyền riêng tư hay dữ liệu xảy ra sự cố. So sánh iOS chỉ xuất hiện nếu cần làm rõ không được áp nguyên tắc Play cho App Store.

Case xuyên suốt là **FieldNotes**, ứng dụng khảo sát giả định sử dụng camera, vị trí khi người dùng đồng ý, lưu draft/ảnh offline và đồng bộ về server. Các mã `FN-REL-310`, `com.example.fieldnotes`, `A-01`, `B-02`, `OP-310`, versionCode `309`/`310`/`311`, tên người dùng, số liệu telemetry, thời gian và cấu hình trong bài đều là **fixture học tập**, không phải ứng dụng, tài khoản Google Play hay sự cố có thật. Không có `PRACTICE_CONTEXT` thực tế được giao. `SPECIAL_NOTE` được truyền rỗng; các tình huống đánh số tách biệt, không cộng dồn dữ kiện trừ khi đề nói rõ.

> **Nguyên tắc điều hành:** Đầu tiên phân loại **review/policy gate**, **technical build/delivery failure** hay **live user incident**. Nếu đang có nguy cơ mất dữ liệu, rò thông tin, cấp quyền sai hoặc app không sử dụng được, **ưu tiên bảo vệ người dùng và hạn chế phát hành thêm**, rồi mới tranh luận nguyên nhân hay tỷ lệ test pass. Không coi “gửi AAB mới” hoặc “bấm Publish” là cách sửa mọi loại lỗi.

**Lưu ý về thời điểm:** Các quy trình Google Play, thời hạn review, chức năng halt fully rolled-out release, submission activity và chỉ số Android vitals trong bài được đối chiếu theo tài liệu nhà cung cấp vào **15/12/2026**. Console UI, API, policy, thresholds có thể đổi; khi áp dụng thật phải kiểm yêu cầu theo **app/account/track hiện tại**. Những con số không có nguồn nhà cung cấp được đánh dấu mô phỏng, không phải SLA hay tiêu chuẩn ngành.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `Pre-review issue`, `In review`, `Ready to publish`, `Rejected`, `Removed`, `Suspended`, `Cancelled` và lỗi phát hành sau khi đã có user.
2. Đọc đúng **Publishing overview**, **Submission activity**, **Policy status**, **App content** và từng release track trong Play Console.
3. Biết khi nào cần **Send for review**, khi nào dùng **Managed publishing**, và vì sao “đã được phê duyệt” chưa chắc “đã public”.
4. Phân biệt lỗi kỹ thuật (AAB, signing, versionCode, ABI, target API, SDK) với yêu cầu tuân thủ (privacy, Data safety, permissions, login access, metadata).
5. Chuẩn bị reviewer access an toàn cho login, OTP/MFA, tài khoản doanh nghiệp hoặc môi trường staging.
6. Viết một phản hồi reviewer có **reproduction steps, affected build, evidence, corrective action và policy mapping**, không đính kèm secrets/PII.
7. Xác định sự khác nhau giữa **fix + resubmit** và **appeal vì cho rằng enforcement có sai sót**.
8. Tính mức tác động một sự cố qua daily active users, crash/ANR rates và staged-rollout cohort mà không lẫn mẫu số.
9. Sử dụng đúng **halt staged rollout** và **halt fully rolled-out release** theo điều kiện Google Play hiện hành.
10. Biết **halt không xóa binary đã cài**; phối hợp backend feature kill switch, điều tiết traffic, fix-forward và migration bảo toàn dữ liệu.
11. Truy vết sự cố theo source SHA, Gradle/AGP/JDK, AAB hash, versionCode, Play release ID, app signing cert và deployed backend version.
12. Thiết kế incident severity/owner, containment, diagnosis, remediation, validation, rollout và postmortem.
13. Nhận diện rủi ro camera/location, Data safety, SDK bên thứ ba, account deletion, auth, offline outbox và WorkManager.
14. Viết Kotlin code minh họa có phân biệt local save, sync ACK, account ownership và kill-switch behavior.
15. Lập ma trận test âm/dương Android và Play track để kiểm trước khi resubmit/restart rollout.
16. Giải các ca FieldNotes, bài tập A–Z, kiểm kết quả và dùng checklist/runbook khi vận hành.

## 2. Ba lớp lỗi phải phân biệt trước khi thao tác

| Lớp | Khi nào xảy ra? | Công cụ xem | Phản ứng đầu tiên |
| --- | --- | --- | --- |
| **Review/policy gate** | Trước hoặc trong Play review; bị yêu cầu thông tin hoặc Rejected | Publishing overview, App content, Policy status, submission notice/email | Đọc nguyên văn yêu cầu, xác định scope, bổ sung/sửa và resubmit đúng cách |
| **Build/distribution gate** | Upload/processing/device compatibility/signing/versionCode lỗi | App Bundle Explorer, release details, pre-launch/testing reports | Xác định artifact/identity, sửa build hoặc metadata, test lại |
| **Live incident** | User đã nhận build: crash, ANR, mất draft, backend sai, rò data | Android vitals, crash backend, support, server audit, device tests | Đánh giá mức nghiêm trọng; nếu nguy hiểm, halt/limit rollout, kill switch an toàn, bảo toàn dữ liệu |

Một lỗi có thể thuộc **nhiều lớp**. Ví dụ backend API cần login nhưng reviewer không được cấp account → review không kiểm được; đồng thời production API trả 401 liên tục vì sai token refresh → user incident. Không gom tất cả thành “Google Play đang review lâu”.

### 2.1. Dấu hiệu cần hành động bảo vệ trước

- **SECURITY/PRIVACY:** access token, refresh token, ảnh/GPS, dữ liệu tài khoản A hiển thị/lưu cho B.
- **DATA LOSS:** draft offline, attachments, outbox, migrations không phục hồi được.
- **PAYMENT:** mua hàng thật bị tính tiền sai hoặc entitlement cấp trái phép.
- **WIDE OUTAGE:** phần lớn user không mở app/đăng nhập/đồng bộ được.
- **STORE POLICY:** app bị Removed/Suspended hoặc sản phẩm không còn đủ điều kiện phân phối.

Các mức độ ưu tiên nội bộ (SEV0/SEV1...) được đội dự án tự định nghĩa; **không** lấy tỷ lệ crash thấp làm bằng chứng rò dữ liệu là chấp nhận được.

## 3. Tách **trạng thái submission**, **policy enforcement** và **rollout**

~~~mermaid
flowchart TD
    DRAFT["Changes not yet sent for review"] --> CHECK["Pre-review checks"]
    CHECK --> SEND["Send for review"]
    SEND --> REVIEW["In review"]
    REVIEW --> APPROVED["Ready to publish / approved"]
    REVIEW --> REJECTED["Rejected"]
    APPROVED --> PUBLISH["Publish when allowed"]
    PUBLISH --> LIVE["Users eligible to receive release"]
    LIVE --> MONITOR["Android vitals + app/backend telemetry"]
    MONITOR --> ISSUE{"Severe regression?"}
    ISSUE -->|"Yes"| HALT["Halt / kill switch / mitigate"]
    ISSUE -->|"No"| EXPAND["Expand rollout if gates pass"]
    REJECTED --> FIX["Fix all relevant policy issues"]
    FIX --> SEND
~~~

Sơ đồ là **mô hình tư duy**, không biểu diễn mọi trạng thái/ngoại lệ Console. Các trường hợp **Removed** và **Suspended** là enforcement với hậu quả lớn hơn một release đơn lẻ bị rejected; cần quy trình riêng, không chỉ mũi tên `FIX → SEND`. Managed publishing và khả năng halt tùy track/trạng thái.

### 3.1. Một thông báo Play không được diễn giải bằng màu nút

| Dòng/trạng thái thường thấy | Ý nghĩa | Chưa được phép kết luận |
| --- | --- | --- |
| Changes not yet sent for review | Có thay đổi chưa gửi đến Google | Không phải Google đã xem |
| Pre-review checks passed | Bộ kiểm tự động chưa thấy lỗi bắt buộc | **Không bảo đảm** formal review pass |
| In review | Google đang xem một nhóm changes | Chưa live, không có SLA chính xác |
| Ready to publish | Đã qua review, đang chờ xuất bản thủ công | Chưa chắc user đã cài |
| Published | Changes đã live theo publishing model | Không bảo đảm mọi device đã nhận update |
| Rejected | Submission vi phạm policy; chưa publish | Không đồng nghĩa bản published trước cũng bị gỡ |
| Cancelled | Submission bị rút/superseded/blocked | Không phải bài kiểm thử pass/fail của app |
| Removed | App không còn được tải trên Play đến khi khắc phục | Nghiêm trọng hơn một update bị reject |
| Suspended | App bị đình chỉ, ảnh hưởng developer account standing | Không được tiếp tục dùng cùng suspended app bundle như bình thường |

**Submission activity**, khả dụng từ **01/05/2026** và giữ lịch sử submissions tối đa một năm kể từ thời điểm bắt đầu hiển thị theo Google, cung cấp **submission ID**, trạng thái và timestamps; dùng ID này khi làm việc với support. Nguồn: [Google Play — About your submission activity](https://support.google.com/googleplay/android-developer/answer/17118609).

## 4. Bốn nơi đầu tiên cần kiểm trong Play Console

1. **Publishing overview**: cái gì đã sửa, chưa gửi review, đang review, đã ready to publish; Managed publishing đang bật không?
2. **Submission activity**: submission ID, nguồn Console/Publishing API, lúc gửi và mỗi lần đổi trạng thái, item nào thuộc submission.
3. **Policy status**: enforcement, mô tả vấn đề, email và tài liệu chính sách liên quan.
4. **App content**: Privacy policy, Data safety, app access/reviewer login, ads, target audience, content rating, sensitive permissions và các declarations cần chú ý.

Sau đó vào **Production/Closed/Open/Internal release track**, **App Bundle Explorer/Latest releases and bundles**, **Android vitals**, **pre-launch report** và **Release dashboard** theo dạng lỗi. Không dùng một screenshot “In review” cũ để kết luận submission hiện tại.

### 4.1. Bằng chứng tối thiểu cho một ticket

~~~yaml
# Synthetic ticket; redact sensitive fields in production.
incident: "FN-REV-310"
package: "com.example.fieldnotes"
track: "production"
version_code: 310
version_name: "3.1.0"
submission_id: "<observed-provider-submission-id>"
play_status: "In review"
policy_status: "No active enforcement observed"
artifact_hash: "<actual-sha256-generated-by-trusted-CI>"
source_commit: "<full-git-sha>"
observed_at_utc: "2026-12-15T06:00:00Z"
reviewer_request: "LOGIN_ACCESS_DETAILS_REQUIRED"
build_or_store_change_owner: "release-manager"
backend_environment: "production"
status: "EXAMPLE_ONLY_NOT_SUBMITTED"
~~~

Giá trị placeholder **không** được ghi làm checksum/ID thật. Với issue khẩn, thêm số users impacted, địa chỉ liên hệ incident owner và links evidence có phân quyền. Tuyệt đối không ghi password, mã OTP, refresh token, private signing key hoặc ảnh/notes của người dùng vào ticket rộng.

## 5. Quy trình xử lý sự kiện trước khi release: thu nhận, phân loại, sở hữu

### 5.1. Checklist triage 10 phút đầu (*không phải SLA*)

1. **Khoanh phạm vi:** App/track/build/versionCode/submission ID nào? Có ảnh hưởng app đang live hay chỉ bản chờ review?
2. **Đọc văn bản nguyên gốc** của reviewer/pre-review/policy email. Không suy từ tiêu đề notification.
3. **Phân loại:** Missing declaration, inaccessible account, permission/privacy, metadata, target API/SDK, crash/ANR, bundle/signing/ABI.
4. **Gắn chủ chịu trách nhiệm:** Android release owner, privacy/compliance, backend auth, QA, support; có một incident lead.
5. **Tìm mức nghiêm trọng:** Policy deadline, có data/security impact không, có user đã cài bản ảnh hưởng không?
6. **Đóng băng thay đổi không liên quan:** Không thêm một release mới hoặc store listing change vô cớ vào submission đang review.
7. **Giữ bằng chứng:** Provider screenshot/timestamp/ID, artifact hash, CI logs đã redact, repro steps, device/OS.
8. **Xác định biện pháp:** Console-only correction, code fix + new AAB, tester access fix, reviewer explanation, policy appeal hoặc rollout halt.
9. **Thiết lập gate:** Không gửi/khôi phục release khi chưa sửa đủ lỗi và tests liên quan pass.
10. **Ghi status trung thực:** `DIAGNOSING`, `WAITING_FOR_REVIEW`, `BLOCKED_POLICY`, `FIX_VERIFIED`, `PUBLISHED`, không gọi tất cả là “done”.

Số “10 phút” là nhãn minh họa cho giai đoạn khẩn cấp nội bộ, **không phải cam kết Google phản hồi hay có thể sửa một vụ việc trong 10 phút**.

## 6. Phân loại nguồn lỗi qua dấu hiệu cụ thể

| Dấu hiệu | Căn nguyên khả dĩ | Bằng chứng nên thu | Hướng xử lý |
| --- | --- | --- | --- |
| Reviewer không đăng nhập | Credentials hết hạn, OTP/MFA, geo allowlist, SSO, CAPTCHA, staging-only | Exact login steps, reviewer-safe account, server access logs đã che ID | Sửa app access instructions/test account |
| Privacy policy không mở | URL đòi đăng nhập, chặn vùng, sai TLS, policy mô tả thiếu | HTTP/HTTPS response từ mạng công khai, policy version | Sửa public URL và thông tin |
| Data safety sai thực tế | Third-party SDK thu dữ liệu không khai, sai purpose/retention | SDK inventory, network/data flow audit | Sửa behavior và declarations, đánh giá policy |
| Sensitive permission warning | Manifest/request permission không phù hợp core functionality | Final merged manifest, permission request flow, policy rationale | Giảm permission, bổ sung declaration khi cần |
| App không chạy khi reviewer mở | Release-only crash, missing config, unsupported ABI, account state | Pre-launch report, tombstone/stack, build variant | Sửa code/bundle; test release-like APK |
| Upload versionCode conflict | Đã dùng versionCode, track version order | Bundle metadata, Play release history | Tăng versionCode đúng quy trình |
| Signing mismatch | Upload key khác key được đăng ký, app ID sai | Public certificate fingerprints, app record | Theo Play App Signing/upload key flow |
| Feature broken sau staged rollout | Backend schema mismatch, DB migration, race | Crash/vitals + device + backend/DB invariant | Containment/halt + fix-forward |
| “App review quá lâu” | Processing/review queue hoặc changes resubmitted | Submission activity timestamps/status | Không hứa SLA; chuẩn bị buffer, tránh resubmit bừa |

**Chú ý:** Mẫu bằng chứng trong bảng là gợi ý, không cho phép cố ý vượt đăng nhập/thu thập thông tin cá nhân của reviewer. Nếu SDK bên thứ ba gây vi phạm Play policy, nhà phát triển app vẫn chịu trách nhiệm theo [Google Play enforcement process](https://support.google.com/googleplay/android-developer/answer/9899234).

## 7. Pre-review checks: cảnh báo sớm không phải giấy thông hành

Google Play chạy **pre-review checks** tự động cho một số app changes trong **Publishing overview → Changes not yet sent for review**. Chúng kiểm các vấn đề như App content declarations bắt buộc và khả năng hoạt động trên devices/Android versions; không phải exhaustive manual review. Theo tài liệu cập nhật, các checks thường hoàn tất trong vòng **15 phút**; có thể chọn Send for review khi checks đang chạy nếu chưa thấy critical issue, nhưng Console hoàn tất kiểm trước khi tự gửi khi không có vấn đề nghiêm trọng. Nguồn: [Detect app issues early with pre-review checks](https://support.google.com/googleplay/android-developer/answer/14807773).

### 7.1. Phân biệt critical vs can proceed

- **Mandatory/critical:** phải sửa mới được đưa đi publication; ví dụ thiếu declarations bắt buộc.
- **Noncritical warning:** Console có thể cho **Proceed anyway** kèm lý do. Quyết định proceed **không bảo đảm formal review pass**.
- **Đánh giá sai (false positive):** thu bằng chứng và lý do, dùng quy trình Console chính thức khi tùy chọn có sẵn; không giả mọi cảnh báo đều được bỏ qua.
- **API vs website:** một số checks chạy qua Publishing API, phần lớn longer-running checks được trình bày trên website; không giả một API response “checks passed” thay toàn bộ Console.

### 7.2. Bài học khi tự động hóa

CI nên coi pre-review checks là **early signal**, không phải replacement cho QA/privacy/compliance. Khi automation phát hiện issue cần người quyết định, tạo ticket với exact provider check ID/affected submission, không tự “Proceed anyway” cho mọi cảnh báo. Nếu issue là crash/hard data loss, block release độc lập với nhãn Google.

## 8. App content: câu hỏi reviewer thường thực sự muốn được trả lời

Theo [Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455), Play Console **App content** chứa declarations và thông tin giúp Google đánh giá app, bao gồm Privacy policy, App access, Ads, Target audience, content ratings, Data safety và sensitive permissions tùy trường hợp. Một câu “Please provide app access details” là yêu cầu vận hành cụ thể, **không** có nghĩa app đã bị suspended.

| Yêu cầu hoặc vấn đề | Cần làm rõ | Cần đối chiếu trong app |
| --- | --- | --- |
| Reviewer account không truy cập được | User/password thử, login steps, MFA/OTP, SSO tenant, test data | Login flow ở build đang review, backend reachable |
| Privacy policy URL | Không login/geofence, HTTPS hợp lệ, nội dung đủ | SDK/data collection/retention/account deletion |
| Data safety | Loại dữ liệu thu, chia sẻ, encryption, deletion, third-party SDKs | Packet capture trong môi trường được phép, SDK inventory |
| Ads declaration | App/SDK có hiển thị quảng cáo không? | Release variant, mediation SDK |
| Target audience | Tuổi và children/family policy nếu liên quan | UI/content/data flows |
| Restricted permission | Vì sao cần quyền nhạy cảm, có tính năng core/consent phù hợp? | Final merged manifest và code paths |
| Content rating | Nội dung ứng dụng có đúng khai báo không | Store listing và in-app content |
| Account deletion | App có tạo tài khoản? Đã có flow xóa phù hợp policy chưa? | Backend deletion, offline/cache/local effects |

### 8.1. Đối chiếu final artifact, không chỉ nhìn source manifest

Một SDK bên thứ ba có thể thêm permission qua **manifest merge**, rồi production AAB chứa permission mà đội không biết. Khi reviewer hỏi vì sao app truy cập vị trí, phải đọc **merged manifest/release artifact** và runtime behavior, không khẳng định “source manifest của tôi không có”. SDK vendor policy không thay trách nhiệm app developer.

### 8.2. Mạng demo và tài khoản review

Nếu app chỉ hoạt động trong mạng công ty, dùng SSO/OTP hoặc require GPS sample, cung cấp **đường vào hợp lệ cho reviewer** theo Play App access instructions. Không gửi staff production login/admin access. Hãy tạo isolated account có test records, minimum permissions, đủ thời hạn review và có hướng dẫn MFA/OTP từ cơ chế mà Google có thể thực hiện. Không bypass auth hoặc đưa credentials vào store listing công khai.

## 9. Chuẩn bị quyền truy cập reviewer cho FieldNotes

Giả sử reviewer muốn kiểm camera/location khi user tạo `FN-204` nhưng app yêu cầu login. Một hướng dẫn tốt phải bao gồm:

1. **App version/track** cần thử và các đường đi qua màn hình.
2. **Test tenant** giả, không có dữ liệu khách hàng; account có quyền người dùng thông thường.
3. **Credentials riêng** cung cấp qua trường **App access** có bảo vệ, không paste vào Git, logs, Slack công khai hay bài học.
4. **OTP/MFA steps** nếu hệ thống bắt buộc; hoặc test flow độc lập được phép và không ảnh hưởng production.
5. **Chế độ network/accessibility**: app cần internet để login, nhưng note save offline vẫn thử được bằng cách tắt network sau login.
6. **Data setup**: một sample note và attachment synthetic; tester có thể sửa/xóa mà không đụng users khác.
7. **Expected behaviors**: khi chọn “Đính ảnh”, chỉ mở Photo Picker/camera sau hành động user; không tự đọc gallery toàn bộ.
8. **Special restrictions**: region restriction, access link, backend maintenance hours (không nên có nếu ảnh hưởng review) và người hỗ trợ.
9. **Credential expiry/rotation**: vẫn hợp lệ trong review, rotate khi không cần theo policy, không xóa account đang được review giữa chừng.
10. **Evidence**: UI screenshots/video synthetic rõ version, step, device, không có token/PII.

Play cho phép tối đa **năm bộ hướng dẫn truy cập** (nếu cần) theo tài liệu App content; không tạo hàng chục tài khoản review cho những luồng thực sự cùng một quyền. Nguồn: [Google Play — Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455).

### 9.1. Không biến reviewer account thành cửa hậu

- Không cài hardcoded password trong client binary hoặc “reviewer=true” có quyền admin.
- Không vô hiệu hóa authorization/backend validation chỉ khi có User-Agent của Google.
- Không ẩn hành vi thu thập dữ liệu không tuân policy khỏi reviewer.
- Không dùng unexpiring master token trong review notes.
- Reviewer phải thấy **cùng app behavior** mà user thực có quyền trải nghiệm theo điều kiện tài khoản test.

## 10. Play policy enforcement: Rejected ≠ Removed ≠ Suspended

| Enforcement | Đối tượng bị tác động | Bản cũ đã published | Tác động developer account |
| --- | --- | --- | --- |
| **Rejected** | New app/update submission chưa được publish | Với update bị rejected, **last approved version vẫn có thể dùng** | Một rejection thông thường không tự làm account mất good standing |
| **Removed** | App và các phiên bản của nó không còn được tải từ Google Play cho tới khi phù hợp policy | Không có trên store để tải mới | Nhiều removals có thể dẫn tới hậu quả nghiêm trọng hơn |
| **Suspended** | App bị đình chỉ, các phiên bản bị gỡ khỏi Play và không còn đường dùng suspended APK/AAB như bình thường | Không còn được phân phối qua Play | Tính là strike; có thể ảnh hưởng tài khoản/developer liên quan |
| **Warning / other enforcement** | Phụ thuộc loại thông báo và hạn khắc phục | Phụ thuộc notice | Phải đọc exact communication |

Nguồn: [Google Play — Enforcement Process](https://support.google.com/googleplay/android-developer/answer/9899234), [Check your app’s policy status](https://support.google.com/googleplay/android-developer/answer/9842754).

### 10.1. Rejected update: điều không nên làm

- Không hoảng loạn và gỡ app đã published nếu chỉ **một update** bị rejected; đọc enforcement trước.
- Không resubmit y nguyên binary/metadata khi chưa sửa **tất cả vấn đề trong notice**.
- Không mặc định chỉ thay versionName, icon hoặc ký lại AAB là đủ nếu nguyên nhân là Data safety/privacy/permission.
- Không tạo app mới hoặc account mới chỉ để né enforcement.
- Không coi pre-review checks passed nghĩa đủ bằng chứng appeal.

### 10.2. Removed/Suspended: khác đường phục hồi

Một app bị **Removed** có thể quay lại store sau khi sửa đầy đủ vi phạm và update được Play phê duyệt, theo trạng thái và hướng dẫn thực tế. **Suspended** là enforcement nặng hơn; app/developer cần xem chi tiết appeal path, không tự mở lại suspended app bằng cách tăng versionCode. Nếu không rõ notice, thực hiện quy trình Play Console/help/appeal có chủ đích, tránh làm thêm thay đổi gây khó điều tra.

### 10.3. Có nên appeal ngay?

Appeal phù hợp khi **có căn cứ cụ thể** Google áp dụng policy sai hoặc review hiểu nhầm, đi kèm bản policy, reproduction evidence và luận cứ có thể xác minh. Nếu app thật sự dùng permission vượt core functionality hoặc lộ data, **phải sửa vi phạm và resubmit** theo hướng dẫn; appeal không phải công cụ thay code review.

## 11. Workflow xử lý Rejected update: sửa đúng lỗi và gửi lại

~~~mermaid
flowchart TD
    NOTICE["Rejected submission notice"] --> READ["Read policy status & exact violation"]
    READ --> SCOPE["Identify all affected binaries, SDKs, tracks, listings"]
    SCOPE --> FIX{"Fix type?"}
    FIX -->|"Console declaration only"| META["Correct App content / listing / access"]
    FIX -->|"Binary behavior"| CODE["Patch code/SDK/manifest + versionCode"]
    META --> REVIEW["Independent policy/QA review"]
    CODE --> REVIEW
    REVIEW --> TEST["Negative & positive tests + privacy"]
    TEST --> SEND["Publishing overview → Send for review"]
    SEND --> TRACK["Observe submission ID/state"]
    TRACK --> DECIDE{"Approved?"}
    DECIDE -->|"Yes"| PUBLISH["Publish only after approval and release gate"]
    DECIDE -->|"No"| READ
~~~

### 11.1. Từng bước vận hành

1. Mở **Policy status** và email notice, ghi policy section, affected artifact/listing, exact rejection reason.
2. Kiểm **Submission activity** submission ID, timestamps, thay đổi nào được gửi cùng lúc.
3. Làm **root-cause scope review**: Android SDK, third-party SDK, merged manifest, backend, Data safety, privacy URL, reviewer access.
4. Chọn **mức sửa nhỏ nhất nhưng đầy đủ**: Console declaration fix hoặc binary+policy fix, không sửa “cho đẹp” không liên quan.
5. Nếu code changed, tạo **AAB mới** với versionCode phù hợp, signing/upload identity và exact artifact hash, re-run release checks.
6. Nếu chỉ App content/URL changed, vẫn kiểm environment/permissions so với app thực tế; không sửa khai báo để che hành vi.
7. Thực hiện security/privacy review và QA, xác minh remediation đúng root cause trên thiết bị và reviewer account.
8. Trong **Publishing overview**, tìm **Changes ready to send for review** rồi bấm **Send for review** nếu cần. Google nêu rõ sửa một update rejected **không tự động luôn được gửi lại review**.
9. Ghi new submission ID và trạng thái; xem Managed publishing/review exceptions/track.
10. Chỉ khi **approved** mới quyết định publish theo release plan, không giả auto-live ở mọi trường hợp.

### 11.2. Ví dụ ticket sửa lỗi

~~~yaml
# Synthetic remediation record; no real Play account identifiers.
ticket: "FN-REV-310"
original_submission: "<provider-id>"
policy_issue: "App access instructions incomplete"
root_cause: "Reviewer cannot complete the MFA step"
fix_type: "APP_CONTENT_ACCESS_INSTRUCTIONS"
code_change_required: false
new_aab_required: false
verification:
  - "Fresh, unprivileged reviewer-equivalent account"
  - "Login on a clean Android device"
  - "Create and save a synthetic draft offline"
  - "Logout and verify no cross-account data"
submission_action: "Send for review when Console requires"
release_state: "NOT_SUBMITTED_EXAMPLE"
~~~

**Không** copy script login thật/OTP vào lesson hay công khai ticket. Nếu sửa reviewer instructions đủ mà app binary không đổi, có thể không cần AAB mới; căn cứ là issue scope và Play Console states, không phải công thức “mọi rejected đều phải đổi code”.

## 12. Viết phản hồi reviewer: ngắn, kiểm được, không tranh luận chung chung

Khi yêu cầu bổ sung bằng chứng hoặc policy notice có đường trả lời chính thức, phản hồi nên có **claim rõ và supporting steps**. Ví dụ nội dung minh họa:

> **App:** FieldNotes `com.example.fieldnotes` — versionCode `310`, production review submission `<ID đã quan sát>`.  
> **Issue:** Reviewer cannot access the note-entry screen after login.  
> **Change:** Updated the protected App access instructions with the correct test-tenant login route and MFA steps; no changes to authentication rules or production user data.  
> **Reproduction:** Install reviewed build → sign in with the dedicated reviewer account from App access → select “New note” → save sample note while offline → reconnect and observe sync status.  
> **Expected:** Reviewer can reach all restricted functionality with ordinary test-user permissions.  
> **Evidence:** Redacted video and device/build details available through the authorized submission channel.

Đoạn trên là **mẫu hướng dẫn học tập**, không phải một email/appeal đã gửi. Nếu app thật có nhiều policy issues, liệt kê từng issue và thay đổi tương ứng; không viết “we comply with every policy” rồi thiếu bằng chứng.

### 12.1. Cấu trúc chứng cứ có ích nhất

| Thành phần | Cần chứa | Không nên chứa |
| --- | --- | --- |
| Version identity | Package, versionCode, track, submission ID | Token, user email cá nhân nếu không cần |
| Reproduction | Numbered steps/expected/observed | Một screenshot không có ngữ cảnh |
| Scope | Affected API/device/policy section | Giả “mọi device đều pass” khi chưa test |
| Fix | Commit/source SHA, changes to SDK/manifest/metadata | Toàn bộ file secrets trong diff |
| Evidence | Synthetic video, redacted logs, test cases | Raw notes/ảnh/GPS/refresh token |
| Reviewer access | Protected App access field, MFA steps | Master password trong public issue |
| Next action | Submitted/fix in review/ready to publish | “Published” khi vẫn in review |

## 13. Managed publishing: được duyệt **khác** được phát hành

[Google Play — Control when app changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654) phân biệt:

- **Changes not yet sent for review:** thay đổi được giữ lại trước khi gửi xem.
- **Changes in review:** Google đang đánh giá.
- **Changes ready to publish:** phần thay đổi đã qua review và đang chờ thao tác publish nếu dùng Managed publishing.
- **Managed publishing:** chủ app chọn **lúc publish sau khi approved**, không “bỏ qua review”.

### 13.1. Các caveat quan trọng

1. Managed publishing được hướng dẫn cho app đã có mặt trên Google Play; **không dùng để tự hoãn first-ever app publishing** theo tài liệu của Google.
2. Có thể bật/tắt trong một số giai đoạn đang review, nhưng thao tác này không đồng nghĩa mọi thay đổi được giữ.
3. **Internal test tracks không thuộc Managed publishing** theo Google; một số first internal submissions hoặc sau rejection vẫn cần review.
4. **Một số thay đổi là ngoại lệ** không được giữ lại bằng Managed publishing, ví dụ tăng staged rollout hiện có lên 100%, sửa release notes, device exclusions, unpublish, một số IAP/price changes. Xem trạng thái Console trước khi thao tác.
5. Gửi thêm changes khi submission cũ còn review có thể đẩy review timing vì Google tính từ **lần submission mới nhất**, không dùng thử như một nút “đẩy nhanh” queue.

### 13.2. Thời gian review không phải SLA hứa chắc

Google ghi processing có thể vài giờ tới **7 ngày hoặc lâu hơn trong trường hợp đặc biệt**, khuyến nghị có buffer khoảng **ít nhất một tuần** giữa submit và intended go-live. Không hứa “sẽ duyệt sau 24 giờ”. Đội product phải có kế hoạch fallback, version support và thông tin liên lạc nếu launch date phụ thuộc review.

## 14. Quy trình “dừng trước khi publish” khi phát hiện bug trong review

Nếu FieldNotes phát hiện release v310 sẽ **ghi nhầm tài khoản** khi đổi A→B trong lúc upload, dù Console đang `In review`:

1. **Không** cho phát hành chỉ vì app chưa bị Google reject — đây là security/data incident candidate.
2. Ghi exact submission/bundle/version, xác định đã có bản nào live/tracks nào, backend có bị ảnh hưởng không.
3. Dùng Publishing overview/track controls và **Managed publishing** phù hợp để giữ approved changes chưa được đưa live, nhưng kiểm ngoại lệ/điều kiện.
4. Tạm dừng promotion/rollout automation; owner chịu trách nhiệm quyết định rút/replace submission theo tính năng Console.
5. Fix code, kiểm repository account-scoped transactions và session generation, API auth, offline drafts.
6. Build AAB v311/identity hợp lệ với provenance mới; test lại đầy đủ. Không sửa binary v310 sau khi upload rồi gọi là cùng artifact.
7. Gửi thay đổi cho review theo đúng Console state và **không tự hứa review nhanh hơn** vì bug khẩn.
8. Chỉ cho publish khi team đã kiểm negative & positive cases và provider status cho phép.

**Khác với production incident:** nếu v310 chưa tới user, rủi ro containment chủ yếu là **ngăn release bị publish**; nếu v310 đã tới 5% user, cần thêm **staged-rollout halt/backend mitigation và hỗ trợ data**.

## 15. Live incident: 10 câu hỏi để biết phải dừng phát hành hay không

Khi Google Play bắt đầu phân phối FieldNotes v310, nhóm release phải xác định:

1. **Có người dùng thật đã cài chưa?** Dựa Play release state, installed version telemetry, not just upload success.
2. **App nào/track nào?** Production, closed beta, open beta hay bản sideload?
3. **Phạm vi ảnh hưởng:** 5% rollout, 100% fully live, một model/Android version, country/ABI/SDK cụ thể hay tất cả?
4. **Loại hậu quả:** Security, privacy, data loss, payment, login outage, crash, ANR, degraded performance?
5. **Tái hiện được không?** Bản v309 (baseline) so v310, release-like install, cùng server/config/data fixtures.
6. **Có mitigation server-side được không?** Feature flag/kill switch hợp lệ, không xóa dữ liệu/giả ACK.
7. **Nếu halt, người đã cập nhật thì sao?** Halt không tự gỡ app đã cài, kế hoạch bảo vệ các user này?
8. **Backend có cần thay đổi?** API version/cursor, auth scopes, data migration, retry/idempotency.
9. **Ai có quyền quyết định?** Release/incident commander, privacy/security, support, backend; phân quyền Console.
10. **Điều kiện mở lại:** Test oracle/metrics, cohort, thời gian quan sát, escalation và customer communication?

### 15.1. Severity cho FieldNotes (quy ước **nội bộ mô phỏng**)

| Mức | Điều kiện minh họa | Quyết định mặc định |
| --- | --- | --- |
| `SEV0` | Cross-account exposure, secrets leak, ghi sai owner, irreversible data loss | Block/halt ngay, security incident; backend containment; không chờ crash threshold |
| `SEV1` | Login/sync outage lớn, repeated payment errors, startup crash theo cohort trọng yếu | Halt/limit rollout, rollback feature an toàn, hotfix |
| `SEV2` | Crash tăng trên một model/OS hoặc tính năng phụ không hoạt động | Tạm dừng mở rộng, triage, target test và fix |
| `SEV3` | Copy/visual regression không ảnh hưởng privacy, dữ liệu hay chức năng lõi | Ticket, follow-up release theo plan và owner |

Mức và quy trình này không phải định nghĩa của Google/Android vitals. Một `SEV0` có thể chỉ ảnh hưởng **một** user nhưng vẫn là hard blocker.

## 16. Halt **staged rollout**: hạn chế thêm user nhận bản lỗi

Google Play cho phép **staged rollout cho app updates** trên các track phù hợp (Production, Closed/Open testing tùy Console). Khi halt staged rollout, **người mới không tiếp tục được phân phối bản đang rollout** theo công cụ, nhưng **những user đã cài bản lỗi vẫn giữ bản đó**. Khi resume, tài liệu Google mô tả cùng nhóm người dùng được chọn cho rollout đó; việc nhận bản có thể mất thời gian. Nguồn: [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).

### 16.1. Phép tính cohort mô phỏng

FieldNotes có `20.000` thiết bị đủ điều kiện cho update, staged rollout `5%`.

\[
20\,000\times0{,}05=1\,000
\]

Đây là **xấp xỉ nhóm đủ điều kiện được phân phối update**, **không** chắc chắn `1.000` installs ngay. Nếu sau một giờ release team định tăng lên `20%`, cohort tổng mục tiêu có thể xấp xỉ `4.000`; mức tăng so với 5% là `3.000` (không phải `5.000`). Khi có lỗi nghiêm trọng trước khi tăng, **halt trước** để tránh đưa thêm users vào cohort. Không cộng các tỷ lệ tích lũy như các giai đoạn độc lập.

### 16.2. Rủi ro sau khi halt

- App đã cài v310 vẫn chạy; server phải có mitigation/fix-forward.
- Data migration v310 có thể đã thay local database; dừng rollout không phục hồi schema.
- Nếu user có note offline chưa sync, “uninstall v310 cài v309” có thể làm **mất draft/ảnh** và thường không phải update path bình thường vì versionCode đi ngược.
- Cần giữ v309 backend compatibility khi vẫn có các phiên bản cũ đang chạy.
- Hàm `Halt rollout` giảm **người nhận mới**, không phải hành động đảo mọi side effects đã xảy ra.

## 17. Halt **fully rolled-out (100%) release**: cơ chế riêng của Google Play

Một điểm quan trọng theo tài liệu Google Play hiện hành: **Google Play cũng hỗ trợ halt bản đã rollout 100%** trong điều kiện nhất định. Khi halt thành công, phiên bản đã live hoàn toàn trước đó có thể được phục vụ lại cho **người mới và người chưa dùng bản bị halt**, nhằm giảm ảnh hưởng. Điều này **khác** cách nghĩ cũ rằng release đã 100% thì Play không có thao tác halt nào. Nguồn: [Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429).

### 17.1. Điều kiện/ngoại lệ cần kiểm trước

1. Google nêu tính năng halt fully rolled-out release áp dụng cho track phù hợp **ngoại trừ Internal test tracks**.
2. **Không thể halt first release trên một track** nếu không có phiên bản trước đó để thay.
3. Nếu **previous release có policy violation**, không được dùng bản đó để thay phiên bản bị halt.
4. Nếu phần lớn users đã lên v310, halt có thể **ít giảm hậu quả**, vì user đã cài vẫn giữ version lỗi.
5. Với eligible halt, Google cho phép **resume** một release đã halt ở tỷ lệ phù hợp.
6. Console/web/app/Publishing API route và permission có thể khác theo tài khoản; kiểm trạng thái thật, không giả mọi track có nút ở cùng chỗ.

### 17.2. Ví dụ quyết định

~~~text
Scenario 1:
  Track production, v309 fully live, v310 now fully live
  Severe bug found in v310
  v309 has no policy violations
  → Check "Manage rollout > Halt rollout" for fully rolled-out release
  → Play may serve previous v309 to new/not-yet-updated users
  → Existing v310 installations still need mitigation/fix-forward

Scenario 2:
  Track production, v310 is first-ever release, no previous version
  → Fully rolled-out halt feature cannot use a previous release
  → Contain via backend/app-level controls and authorized Play options
  → Do not invent a downgrade path

Scenario 3:
  Track has previous version but v309 itself violates policy
  → Cannot use v309 as the fallback for this halt feature
  → Resolve policy and user safety through supported alternatives
~~~

### 17.3. “Previous version is served” không có nghĩa “downgrade người đã cập nhật”

VersionCode `309` trở lại cho new/not-yet-on-v310 cohorts qua Play eligibility **không** đồng nghĩa package manager downgrade v310 → v309 trên thiết bị đã có v310. Điều kiện dữ liệu/migration của nhóm v310 vẫn phải giải bằng **hotfix v311** hoặc backend control. Không hướng dẫn user cài APK cũ trực tiếp trên dữ liệu đã migrate nếu chưa chứng minh an toàn.

## 18. Triage giữa halt, roll forward và feature kill switch

| Trạng thái | Hành động nên cân nhắc | Giới hạn |
| --- | --- | --- |
| v310 đang 5% staged, data-loss regression | **Halt staged** + backend containment | User đã cài vẫn bị ảnh hưởng |
| v310 đã 100% fully live, previous v309 eligible | **Halt fully rolled-out** theo policy + mitigation | Không hồi app đã update |
| v310 first-ever release, không có previous | Không dùng previous-release halt | Cần app/service mitigation, hotfix/Play authorized measures |
| v310 lỗi optional UI feature, backend toggle an toàn | Disable flag từ server có auth và TTL policy | Flag không sửa ABI/permissions/local DB đã hỏng |
| v310 DB migration destructive | Halt new uptake + bảo vệ drafts/backup/recovery | Không chạy downgrade DB tùy ý |
| v310 lộ refresh token/owner data | Security incident, revoke/rotate theo scope, ngăn mutation trái quyền | Một store halt không thu hồi dữ liệu đã tiết lộ |
| v310 reviewer rejected, chưa live | Fix policy + resubmit | Halt production có thể không liên quan |
| v310 signed wrong upload key, upload failed | Sửa signing/upload workflow, không đổi app signing cert bừa | Không phải user outage nếu chưa có bản mới |

### 18.1. Feature kill switch phải fail theo hướng an toàn cho dữ liệu

Một flag `sync_enabled=false` có thể ngăn worker tiếp tục upload note khi server phát hiện bug, **nhưng phải giữ outbox/drafts durable**, không báo người dùng “Đã đồng bộ”. Một flag `camera_enabled=false` có thể ẩn tính năng camera nếu nó đang crash, nhưng không tự xóa ảnh đã lưu. Bản thân kill switch có thể thất bại nếu app offline; cần default behavior và local bounds được review.

### 18.2. Khi cần báo người dùng

Nếu có rò dữ liệu, mất dữ liệu hoặc chức năng chính không dùng được, incident response cần **communication plan**: phạm vi người bị ảnh hưởng, thay đổi có thể thấy, trạng thái bảo toàn dữ liệu và cách được hỗ trợ. Không tiết lộ thông tin tài khoản của user khác, cũng không hứa “đã khôi phục toàn bộ” khi chưa có bằng chứng.

## 19. Fix-forward trên Android: versionCode, signing và local data

Một hotfix thường là **bản cập nhật mới** có versionCode cao hơn bản lỗi, được ký/phân phối đúng qua Play App Signing. Với ví dụ:

| Artifact | versionCode | Ý nghĩa |
| --- | ---: | --- |
| v309 | 309 | Bản production ổn định cũ |
| v310 | 310 | Bản bị lỗi đã phát tới cohort |
| v311 | 311 | Bản sửa lỗi, cần build/test/review/release gate |

**Không** dùng `versionName=3.0.9` để “giảm version” mà không quan tâm `versionCode`. Android package update và Play version ordering yêu cầu mã phiên bản hợp lệ; update bằng binary có code thấp hơn nhìn chung không phải đường phục hồi cho người dùng bình thường. Nguồn: [Android Version your app](https://developer.android.com/studio/publish/versioning), [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).

### 19.1. Không làm mất dữ liệu khi forward migrate

- v311 phải đọc được local DB/schema đã do v310 tạo, hoặc có migration được kiểm.
- Outbox operation IDs không đổi khi retry cùng logical mutation; server nên có idempotency.
- Một rollback flag không được tự động gỡ/undo schema migration đã commit.
- Nếu v310 ghi dữ liệu sai owner/tenant, v311 chỉ sửa code không đồng nghĩa những bản ghi sai đã được dọn; cần điều tra/khắc phục dữ liệu theo incident process.
- Nếu ảnh/notes offline chưa được server ACK, **không** xóa local files/cache hoặc uninstall trước khi khôi phục.
- Bảo vệ account A→B session generation và database transaction boundary, không chỉ ẩn note trong UI.
- Sử dụng Play App Signing upload key đúng; **không** ký v311 bằng debug certificate hoặc Internal App Sharing key rồi giả same app upgrade.

### 19.2. Thử nghiệm đường 309→311 và 310→311 là hai bài khác

Người chưa update từ v309 sẽ cài thẳng v311; người đã cài v310 sẽ đi v310→v311. Cần **cả hai đường**, vì migration/schema/state của v310 có thể khác v309. Một unit test sạch trên fresh install v311 không chứng minh dữ liệu từ v310 còn tồn tại.

## 20. Sơ đồ phản ứng nhanh cho sự cố đang live

~~~mermaid
flowchart TD
    DETECT["Alert: crash/ANR/data loss/privacy"] --> TRIAGE["Confirm app ID, version, rollout, affected users"]
    TRIAGE --> HARD{"Security/privacy/data-loss?"}
    HARD -->|"Yes"| CONTAIN["Stop expansion, halt if eligible, incident response"]
    HARD -->|"No"| MEASURE["Measure user impact and release gates"]
    MEASURE --> GATE{"Gate exceeded?"}
    GATE -->|"Yes"| CONTAIN
    GATE -->|"No"| WATCH["Continue monitored hold; do not blindly expand"]
    CONTAIN --> BACK["Safe backend feature/traffic containment"]
    BACK --> REPRO["Reproduce on exact build + device + data"]
    REPRO --> FIX["Code/SDK/config fix"]
    FIX --> VALIDATE["Tests: 309→311, 310→311, no data loss"]
    VALIDATE --> REVIEW["Resubmit AAB/review if required"]
    REVIEW --> ROLLOUT["Controlled rollout + owner approval"]
    ROLLOUT --> OBSERVE["Observe user-perceived metrics and security oracles"]
~~~

**Không** coi lưu đồ này là một service API tự động: dừng phát hành/thay đổi backend/publish là hành động thật có quyền và phê duyệt; trong bài học chỉ mô phỏng các quyết định.

## 21. Dừng phát hành không thể thay quản trị dữ liệu đã bị ảnh hưởng

Điều nguy hiểm ở ứng dụng Android offline-first là lỗi phát hành có thể tạo **side effects bền**:

~~~text
t0  A-01 saves FN-204 offline, outbox OP-310 exists.
t1  v310 migrates local database from schema 4 to 5.
t2  A-01 logs out, B-02 logs in while upload pending.
t3  A stale callback attempts to write FN-204 into B-02 scope.
t4  Release manager halts rollout.
t5  Device already on v310 still holds schema 5 and cached operation.
t6  v311 hotfix is shipped.

Required oracles:
  - B-02 local DB contains no A-01 draft or attachment.
  - Server mutation is authorized only for A-01.
  - OP-310 is retried only with proper owner/session and idempotency.
  - Offline content is not deleted by "stop sync" flag or v311 migration.
  - UI shows LOCAL_SAVED / PENDING correctly, not ACKED without server ACK.
~~~

**Halt tại t4 không sửa được side effects t3.** Cần biết app instance nào, owner nào, revision nào đã bị ghi sai và scope khắc phục. Đó là lý do một incident không được đóng chỉ vì Google Play đã hiện “Halted”.

## 22. Android vitals: đo đúng mẫu số trước khi kết luận

Google Play **Android vitals** định nghĩa một số metric theo **daily active users**, không phải số phiên (sessions) hoặc số exception events. Chỉ số **user-perceived crash rate** đo tỷ lệ daily active users có ít nhất một crash xảy ra khi app được xem là đang được dùng tích cực (theo định nghĩa Android vitals). **User-perceived ANR rate** đo người dùng gặp loại ANR được Google xếp là user-perceived, hiện tài liệu chủ yếu tính **Input dispatching timed out**. Nguồn: [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash), [Android vitals — ANRs](https://developer.android.com/topic/performance/vitals/anr).

### 22.1. Thresholds công khai tại thời điểm viết

| Core metric | Ngưỡng tổng thể xấu của Play | Ngưỡng theo model thiết bị xấu | Chú ý |
| --- | ---: | ---: | --- |
| User-perceived crash rate | **≥ 1,09%** DAU | **≥ 8%** DAU cho một phone model | Có thể ảnh hưởng khả năng hiển thị trong Play |
| User-perceived ANR rate | **≥ 0,47%** DAU | **≥ 8%** DAU cho một phone model | Không đồng nhất mọi ANR với user-perceived |
| Raw crash count | Không là hai threshold trên | Không thay mẫu số DAU | Một user có thể crash nhiều lần |
| Crash-session rate của telemetry riêng | Không dùng làm threshold Android vitals | Có denominator sessions | Không hoán đổi với DAU |
| Data leak count | Không có “ngưỡng an toàn được phép” | Không phụ thuộc số user | Incident/severity policy riêng |

Các ngưỡng này là **bad behavior thresholds của Google Play**, **không phải release SLO bắt buộc do Google áp cho mọi trường hợp**. Release team nên đặt budget **nghiêm hơn** nếu sản phẩm yêu cầu; data-loss/security blocker không cần chờ chạm 1,09% hoặc 0,47%. Policy/thresholds có thể đổi và metrics có delay/bias theo telemetry availability.

### 22.2. Bài toán có hai mẫu số

Fixture của rollout v310 trong một ngày:

- Tổng daily active devices/users được Android vitals tính cho cohort giả: **3.000**.
- Có **54 daily active users** gặp ≥1 user-perceived crash.
- Có **9 daily active users** gặp ≥1 user-perceived ANR.
- Một model `Pixel-X` có **200 daily active users**, **24 người** gặp user-perceived crash.
- Baseline user-perceived crash rate trước release: **0,40%** cùng nhóm so sánh và định nghĩa.

Tính:

\[
\text{Crash rate}=\frac{54}{3000}\times100\%=1{,}80\%
\]

\[
\text{ANR rate}=\frac{9}{3000}\times100\%=0{,}30\%
\]

\[
\text{Pixel-X crash rate}=\frac{24}{200}\times100\%=12{,}0\%
\]

- `1,80%` vượt threshold tổng `1,09%`.
- `12,0%` vượt threshold theo model `8%`.
- `0,30%` thấp hơn threshold tổng ANR `0,47%`, **không chứng minh mọi device đều ổn**.
- Tăng crash rate từ `0,40%` lên `1,80%` là **1,40 percentage points**, gấp `1,80 / 0,40 = 4,5 lần` baseline.

Đây là **dữ liệu giả**; trong Play Console thật phải dùng metric definitions, window, device segmentation, package/version, app cohort và bản báo cáo đang hiển thị. Nếu sample quá nhỏ, variability lớn; không đưa kết luận “đạt threshold” khi 200 device chưa đại diện toàn bộ population.

## 23. Tìm nguyên nhân crash: stack trace, release mapping và devices

Một release-only crash thường liên quan đến R8, reflection, minification, native library/ABI, runtime permission, network security, initialization order hoặc migration. Quy trình:

1. Lấy **exact versionCode, versionName, Play track, rollout percentage**, source commit/AAB hash/installed app identity.
2. Trong Android vitals hoặc crash backend, chọn **app version + device model + OS version + ABI + locale** theo dữ liệu khả dụng.
3. Kiểm loại: Kotlin/Java exception, native `SIGSEGV`/`SIGABRT`, startup crash, ANR, background worker failure hoặc business error.
4. Dùng **R8 mapping file** đúng artifact để deobfuscate, native symbols đúng build để symbolicate; không dùng mapping của v309 cho v310.
5. Tái hiện trên **release-like APK** được tạo từ AAB tương ứng (hoặc Play delivery đúng channel) với entitlement/service config tương tự.
6. So với **last known good** và thay một biến một lần: SDK/AGP/R8 rules, backend schema, config flags, feature code.
7. Khi sửa, viết test bắt crash path và regression tests liên quan; verify trên min OS/affected models.
8. Kiểm cả negative và positive controls sau fix: bug không còn, hợp lệ vẫn hoạt động.
9. Không đòi SDK logs chứa raw token/GPS/ảnh; dùng **redacted stack/context**.
10. Sau publish hotfix, so metrics cohort mới theo thời gian, không đóng incident chỉ vì CI xanh.

Nguồn: [Android Developers — Crashes](https://developer.android.com/topic/performance/vitals/crash), [Android Developers — Shrink, obfuscate, and optimize](https://developer.android.com/build/shrink-code), [Android Developers — Native crashes](https://source.android.com/docs/core/tests/debug/native-crash).

### 23.1. Không đụng production data để tạo video tái hiện

Video gửi cho reviewer/QA có thể mô tả cách tái hiện crash nhưng phải dùng **test account/synthetic note**, tránh cho reviewer truy cập account thật. Nếu crash chỉ xảy ra khi database chứa 10.000 offline notes, tạo fixture có hình dạng và kích thước tương tự nhưng **không sao chép thông tin nhạy cảm** từ khách hàng.

## 24. Tìm nguyên nhân ANR: phân biệt main thread, I/O và WorkManager

ANR thường liên quan UI thread bị chặn quá lâu hoặc chờ lock/deadlock. Với Android app offline-first:

| Đường gây lỗi | Tình huống FieldNotes | Test/triage |
| --- | --- | --- |
| Room query trên main thread | Mở danh sách 10.000 drafts block UI | StrictMode/dev tracing, background DB, release test |
| Decode ảnh lớn trên main | Chọn ảnh camera 20 MB rồi scale sync | Memory/CPU profiling, background decode, size bounds |
| Sync call trong UI | Token refresh/blocking network | Move to coroutine/IO, timeout/backpressure |
| Lock inversion | Room + sync worker cùng giữ locks | Thread traces, transaction scope/ordering |
| Main-thread binder/platform call | SDK camera/location/notification blocking | Android vitals traces, mocked provider/test devices |
| Excessive initialization | Startup init nhiều SDK trước first draw | Startup profiling, deferred init |
| Worker loop/DB busy | Multiple WorkManager tasks cùng requeue | Unique work/idempotency, DB contention tests |

**Không** kết luận mọi ANR đều do WorkManager; các workers đúng cách có thể chạy nền mà vẫn làm UI chậm nếu cùng DB lock/CPU. Xem exact trace, thread dump và transaction timing. [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr).

## 25. Data loss/privacy incident: ưu tiên side-effect oracle trước tỷ lệ lỗi

Giả sử FieldNotes v310 lỗi **logout A→login B**:

~~~text
A-01 creates FN-204 locally
    ↓
Outbox OP-310 pending (not server ACKed)
    ↓
A-01 logs out; B-02 logs in
    ↓
Old background callback arrives after session switch
    ↓
Incorrect code writes FN-204 into B-02 local scope
    ↓
UI could hide it, but B database still contains A data
~~~

Cách “fix” chỉ filter UI list bằng account B vẫn **không đạt**: database/cache/analytics/backend vẫn có thể đã ghi nhầm. Cần oracle ở các tầng:

- **Local DB**: không có một note/attachment/file của A trong B partition/keys.
- **Outbox**: pending operation A không tự được phát với credential B.
- **Backend**: token B không được mutate resource owner A; server từ chối cross-tenant.
- **UI**: B không thấy A cả sau process death, app update và offline→online.
- **Telemetry**: không ghi body/GPS/raw media/user token trong logs.
- **Recovery**: nếu có sai data thật, báo privacy owner và làm điều tra/khắc phục có audit, không âm thầm xóa chứng cứ cần thiết.

Một ca phát hiện data leak trong production là **blocker độc lập**, cho dù crash rate `0,01%`.

## 26. Kotlin mẫu: policy tạm hoãn upload nhưng **không xóa outbox**

Thiết kế shared/pure logic để App Android không nhầm **tạm ngừng sync** với **đã đồng bộ**:

~~~kotlin
// Illustrative Android/Kotlin domain policy.
// No networking, Room or WorkManager side effects.
package fieldnotes.release

enum class UploadSwitch { ENABLED, PAUSED, UNKNOWN }

data class PendingOperation(
    val operationId: String,
    val ownerAccountId: String,
    val sessionGeneration: Long,
    val serverAcked: Boolean
)

data class UploadContext(
    val activeAccountId: String,
    val activeSessionGeneration: Long,
    val uploadSwitch: UploadSwitch
)

enum class UploadHoldReason {
    ALREADY_ACKED,
    INVALID_OPERATION,
    ACCOUNT_MISMATCH,
    SESSION_CHANGED,
    PAUSED_OR_UNKNOWN
}

sealed interface UploadDecision {
    data object MaySend : UploadDecision
    data class Hold(
        val reason: UploadHoldReason
    ) : UploadDecision
}

fun decideUpload(
    operation: PendingOperation,
    context: UploadContext
): UploadDecision {
    if (operation.operationId.isBlank() ||
        operation.ownerAccountId.isBlank()
    ) {
        return UploadDecision.Hold(
            UploadHoldReason.INVALID_OPERATION
        )
    }
    if (operation.serverAcked) {
        return UploadDecision.Hold(
            UploadHoldReason.ALREADY_ACKED
        )
    }
    if (operation.ownerAccountId !=
        context.activeAccountId
    ) {
        return UploadDecision.Hold(
            UploadHoldReason.ACCOUNT_MISMATCH
        )
    }
    if (operation.sessionGeneration !=
        context.activeSessionGeneration
    ) {
        return UploadDecision.Hold(
            UploadHoldReason.SESSION_CHANGED
        )
    }
    if (context.uploadSwitch != UploadSwitch.ENABLED) {
        return UploadDecision.Hold(
            UploadHoldReason.PAUSED_OR_UNKNOWN
        )
    }
    return UploadDecision.MaySend
}
~~~

**Đây chỉ là hàm quyết định thuần**, không là giải pháp bảo mật đầy đủ. Khi `MaySend`, repository/worker vẫn phải kiểm **current session generation và owner tại lúc commit/transport** theo transaction boundary; nếu có `suspend/await`, trạng thái có thể đổi sau lần check này. Backend luôn kiểm authorization và idempotency. `UNKNOWN` được xử lý thận trọng như PAUSED ở đây — đó là **quyết định sản phẩm giả định**, có thể cần thiết kế timeout/remote config reliability khác.

### 26.1. Các lỗi mà đoạn code không xử lý

- Không tự bảo đảm server ACK hợp lệ, conflict revision hay remote state.
- Không ghi/persist outbox, không cancel an toàn WorkManager.
- Không chứng minh thread safety giữa two workers.
- Không thay database atomic transaction, account-scoped encryption hoặc backend permission.
- Không tự khôi phục ảnh/file nếu migration đã xóa.
- Không xác thực server-signed feature flags; nếu remote config bị compromise, vẫn cần backend auth.
- Không tự cấp user consent cho vị trí/ảnh.
- Không nên dùng `operation.sessionGeneration` làm token đăng nhập, chỉ là số phiên/logic do app quản lý.

## 27. Unit tests minh họa: dừng upload không được báo ACK giả

~~~kotlin
package fieldnotes.release

import kotlin.test.Test
import kotlin.test.assertEquals

class UploadDecisionTest {
    private val pending = PendingOperation(
        operationId = "OP-310",
        ownerAccountId = "A-01",
        sessionGeneration = 7,
        serverAcked = false
    )

    @Test fun pausedSwitchPreservesPendingSemantics() {
        val context = UploadContext(
            activeAccountId = "A-01",
            activeSessionGeneration = 7,
            uploadSwitch = UploadSwitch.PAUSED
        )
        assertEquals(
            UploadDecision.Hold(
                UploadHoldReason.PAUSED_OR_UNKNOWN
            ),
            decideUpload(pending, context)
        )
        // Holding is not an ACK and cannot delete the
        // durable operation from the repository.
    }

    @Test fun cannotSendAcrossAccountBoundary() {
        val context = UploadContext(
            activeAccountId = "B-02",
            activeSessionGeneration = 8,
            uploadSwitch = UploadSwitch.ENABLED
        )
        assertEquals(
            UploadDecision.Hold(
                UploadHoldReason.ACCOUNT_MISMATCH
            ),
            decideUpload(pending, context)
        )
    }

    @Test fun legitimateOwnerCanProceed() {
        val context = UploadContext(
            activeAccountId = "A-01",
            activeSessionGeneration = 7,
            uploadSwitch = UploadSwitch.ENABLED
        )
        assertEquals(
            UploadDecision.MaySend,
            decideUpload(pending, context)
        )
    }
}
~~~

Kết quả unit test chỉ chứng minh **decision function**, không chứng minh Android WorkManager, Room, backend và OS lifecycle đã đúng. Cần integration test: pause flag → process death → reopen → pending outbox còn nguyên; server ACK chưa đến thì UI vẫn ghi “Chờ đồng bộ”; logout A/login B không gửi operation A bằng token B.

## 28. Android WorkManager, network và cancellation sau khi halt

Một app đã được cài có thể tiếp tục chạy **WorkManager** dù Play rollout đã bị halt, vì Play không điều khiển những workers đang chạy trên máy đã cài. Vì vậy:

- App cần đọc feature/incident gating tại **thời điểm thực thi**, không chỉ lúc schedule work; cache TTL và offline fallback có semantics an toàn.
- WorkManager constraints (network, charging, battery) ảnh hưởng lúc OS cho chạy, **không** xác thực note owner.
- Cancel worker có thể ngăn các attempt mới nhưng không hoàn tác HTTP mutation đã được server xử lý.
- Với retry, giữ `operationId` bền để server idempotency giải quyết ACK bị mất.
- Không xóa pending outbox khi server tạm trả 5xx/429 hoặc khi feature flag tắt.
- Không đồng nhất `Result.success()` của một worker với **server đồng bộ toàn bộ drafts đã hoàn thành**; state app chỉ ACK khi nhận/verify server confirmation.
- User có thể offline nhiều ngày; backend migration/version compatibility phải hỗ trợ clients cũ theo hợp đồng.

Nguồn: [Android WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager), [Android offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).

## 29. Bằng chứng release: phải biết AAB nào đã bị review hoặc đang gây lỗi

Một lỗi phổ biến là QA sửa code trên main branch, chạy test mới rồi gửi screenshot “đã pass”, trong khi reviewer hoặc users đang chạy **AAB cũ**. Không có provenance, nhóm sẽ tranh luận “máy tôi không lỗi” nhưng không tái hiện được.

### 29.1. Bộ nhận diện chuẩn của release

| Field | Mục đích | Cần lấy từ đâu |
| --- | --- | --- |
| `applicationId` | App identity/listing | Final AAB manifest/Play app record |
| `versionCode` | Android update/track version | AAB + Play Console |
| `versionName` | Nhãn hiển thị | Gradle/AAB/installed device |
| Upload signing cert | Xác thực upload đến Play | Trusted keystore public cert metadata |
| App signing cert | Cert ký APK người dùng nhận | **Play App Signing** metadata/installed APK |
| `sourceCommit` | Tái dựng thay đổi | Reviewed Git commit SHA |
| Gradle Wrapper/AGP/JDK/SDK | Compiler/toolchain inputs | CI environment report |
| Dependency locks | Resolved dependencies | Version catalog/lock digest, SBOM |
| `aabSha256` | Identity file đã upload | CI computed file hash |
| Play track/release ID | Provider distribution state | Console/Publishing API |
| Submission ID | Review attempt/source/state | Submission activity |
| Backend deploy ID | App calls API nào | Trusted deployment records |
| Feature flag snapshot | App behavior lúc lỗi | Secure runtime config/versioned audit |
| R8 mapping/native symbols | Readable stack traces | Per-build artifacts |
| Test results | Evidence của exact build | CI device/review matrix |

### 29.2. Ví dụ record có giới hạn

~~~yaml
# Synthetic release manifest, never use placeholders as evidence.
release: "FN-REL-311"
source_commit: "<ci-computed-full-sha>"
package: "com.example.fieldnotes"
version_code: 311
version_name: "3.1.1"
variant: "release"
aab_sha256: "<ci-computed-sha256>"
upload_cert_sha256: "<public-cert-fingerprint>"
play_app_signing_sha256: "<console-observed-fingerprint>"
track: "production"
rollout_target_percent: 5
review_submission_id: "<actual-provider-id>"
review_status: "NOT_SUBMITTED_IN_EXAMPLE"
backend_deploy_id: "pilot-api-fix-311"
r8_mapping_artifact: "<immutable-verified-artifact-id>"
security_tests: "NOT_RUN"
offline_migration_tests: "NOT_RUN"
production_publish_approval: "NOT_APPROVED"
~~~

**Không** đưa private keystore, Play service-account secret, refresh token, raw test-user password, notes hoặc location vào manifest. R8 mapping/symbols và source maps có thể nhạy cảm đối với một số tổ chức; giới hạn quyền đọc phù hợp.

## 30. AAB, signing, target API, SDK và lỗi giao nộp kỹ thuật

Một Google Play rejection hoặc upload failure có thể liên quan:

- **`versionCode`** đã sử dụng hoặc không đủ thứ tự update ở track/app tương ứng.
- **Upload key** không phải key được Play chấp nhận; **Google Play App Signing** quản lý app signing key riêng.
- **`applicationId`** khác package đã tạo listing; flavor `.qa` sẽ là app riêng.
- **AAB** sai/thiếu Android manifest components, module delivery rules, minSdk/ABI/device features.
- **Target API** không đáp ứng yêu cầu Play **theo thời điểm phát hành và loại app/device**, không dùng một con số compileSdk cố định cho mọi năm.
- **Third-party SDK** cũ/không tuân Play policies, manifest merged permission không dự kiến.
- **Native libraries** không hỗ trợ device/ABI/page-size requirements tương ứng.
- **Release variant** chứa debuggable/test-only behavior hoặc bị minify làm crash.
- **App content** declarations không khớp thực tế hành vi app (quyền camera/location, privacy, billing, ads).

**Phân biệt** `compileSdk`/`targetSdk`/`minSdk`: compile APIs, intended runtime behavior target và OS tối thiểu, không phải ba trường có thể đổi qua lại để qua review. Truy cập policy [Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878) đúng thời điểm; nếu cần đổi targetSDK, thực hiện runtime permission/lifecycle regression tests, không chỉ sửa Gradle number.

### 30.1. Ví dụ Gradle Kotlin DSL release identity

~~~kotlin
// app/build.gradle.kts — illustrative, not a complete build.
android {
    namespace = "com.example.fieldnotes"

    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 26
        versionCode = 311
        versionName = "3.1.1"
        // targetSdk belongs to current Play/API compatibility review.
    }

    buildTypes {
        getByName("debug") {
            applicationIdSuffix = ".debug"
            isDebuggable = true
        }

        getByName("release") {
            isDebuggable = false
            isMinifyEnabled = true
            // Build signing credentials come from protected CI,
            // not hardcoded in this source file.
        }
    }
}
~~~

`versionCode=311`, `minSdk=26` và cấu hình R8 ở đây **chỉ là ví dụ**, không phải khuyến nghị production cố định. Nếu applicationId suffix trong debug, cài app debug cạnh Play app là **hai identity**, không được dùng để chứng minh 310→311 upgrade. Bản Release ở mỗi dự án cần signing config, ProGuard rules, đúng build plugins và integration tests.

### 30.2. Lệnh đọc metadata trong môi trường kiểm thử có phép

~~~bash
# Illustrative read-only commands in an Android project.
./gradlew :app:signingReport
./gradlew :app:bundleRelease
# The file itself must be hashed by a trusted CI step.
# Example POSIX command on a Linux/macOS runner:
sha256sum app/build/outputs/bundle/release/app-release.aab
~~~

`bundleRelease` **là lệnh build**, không phải read-only; khối trên dùng để **minh họa quá trình build/kiểm**, không chạy trong bài STEP 4. `signingReport` có thể hiển thị đường dẫn/fingerprints; không công khai logs nếu có thông tin nhạy cảm. Hash AAB **không thể bằng** APK thực do Play tạo/sign trong mọi trường hợp; cần chain-of-custody qua track/release ID.

## 31. Phân phối bản sửa: upload/resubmit/promote/publish không đồng nghĩa

| Động từ | Hành động thật | Khi nào dùng |
| --- | --- | --- |
| **Build** | Biên dịch/ký đúng artifact | Sau source/config fix |
| **Upload** | Gửi AAB lên Play Console | Khi binary mới hoặc workflow yêu cầu |
| **Send for review** | Gửi tập changes để Google xem | Sau sửa issue/changes cần review |
| **Approve internally** | Người phụ trách cho phép tiếp tục release | Sau QA/security gates; độc lập Google |
| **Publish changes** | Đưa approved changes live theo Managed publishing | Khi đủ Console status/policy |
| **Promote track** | Chuyển một release từ testing sang track tiếp theo khi provider cho phép | Khi cùng artifact đã kiểm và eligibility đúng |
| **Halt staged** | Ngừng thêm users nhận bản đang staged | Khi phát hiện live regression |
| **Halt fully rolled out** | Dừng serve 100% release nếu có prior eligible release | Khi đáp ứng điều kiện Google hiện hành |
| **Fix-forward** | Phát v311 sửa v310 với versionCode hợp lệ | Khi người dùng đã cài cần update an toàn |
| **Appeal** | Khiếu nại một enforcement có căn cứ sai | Không phải thay thế sửa app vi phạm |
| **Unpublish** | Thay availability app theo Google policy | Không nên là phản ứng mặc định cho một lỗi cập nhật |

### 31.1. Permissions/phê duyệt phải được tách

- CI PR/fork không được nhận upload keystore, Play service-account credentials hoặc production backend admin token.
- Release manager chỉ dùng quyền Play Console cần thiết theo role, không truyền account owner password qua chat.
- Reviewer/privacy/security owner có quyền **block** nếu issue ảnh hưởng người dùng.
- Nên có protected branch/tag/environment approval và immutable source/artifact identity.
- Không dùng một tài khoản service chung không audit để vừa build, vừa cập nhật app content, vừa publish production.
- Không thao tác “Proceed anyway” tự động cho mọi Play pre-review warning.

## 32. Controlled release gates và testing path cho hotfix

Đối với v311 sửa v310, release plan nên gồm:

| Gate | Oracle cần đạt | Điều không đủ |
| --- | --- | --- |
| Build integrity | v311 correct package/signing/versionCode/AAB/lock/toolchain | Một screenshot `BUILD SUCCESS` |
| Review requirements | Policy issue được sửa, App content/reviewer access đúng | “Pre-review checks passed” |
| Android crash | Regression path crash không còn trên affected model/OS | Unit tests sạch trên JVM |
| ANR | Main thread không block theo trace/perf test | Chỉ thấy app không crash |
| Offline data | 309→311 và 310→311 giữ note/file/outbox | Fresh install v311 pass |
| Account isolation | B DB/UI/backend không chứa A data | Chỉ filter một danh sách UI |
| Backend auth | Cross-account mutation bị từ chối | Shared client guard trả true |
| Reviewer access | Test account/OTP/feature được review đúng | Username còn hoạt động trên dev máy |
| Billing/permissions | Test environment/consent behavior chính xác | Debug build/mock SDK pass |
| Rollout | Staged/fully halt options hiểu đúng, owner approve | CI upload done |
| Monitoring | Crash/ANR rates, data/privacy alerts, user feedback | Chỉ nhìn số downloads |
| Recovery | Kill switch/repair/communication/incident on-call | Hứa “uninstall để thử lại” |

### 32.1. Test cohort riêng cho migration

~~~text
Matrix:
  v309 -> v311  (skipped bad version)
  v310 -> v311  (updated through bad version)
  fresh install v311
  Android API min supported -> latest
  ARM32/ARM64/x86_64 as applicable; real supported devices
  offline -> process death -> reconnect
  A logout -> B login while work is pending
  permission denied -> later granted
  network 401/409/429/5xx
  backend old/new schema coexistence
~~~

Không giả tất cả ABI đã phát hành nếu AAB không hỗ trợ, hoặc TestFlight behavior có liên quan Android. Cần test thật với Play-delivered build khi signing/App Links/Play Billing/deferred modules là rủi ro.

## 33. Tính blast radius đúng khi quyết định mở rộng

**Dữ kiện mô phỏng:** App có 20.000 eligible devices cho update v310, staged rollout 5%; trong cohort đo được 600 thiết bị đã cài và active v310. Có 36 thiết bị ghi nhận crash (mỗi thiết bị có thể có nhiều phiên).

- Target cohort 5%: `20.000 × 0,05 = 1.000`.
- **Observed installs-and-active:** `600`, **không** lấy 1.000 làm mẫu số crash observed.
- Observed cohort crash/device fraction: `36 / 600 = 6%` trong khung quan sát được định nghĩa, **không tự gọi là Android vitals user-perceived crash rate**.
- Nếu tỷ lệ impacted trong mẫu nhỏ cao và first launch fails, **halt trước rồi điều tra**, không đợi 20% rollout.
- Mở từ 5% lên 20% nếu không có incident: target total ~`4.000`, thêm ~`3.000` eligible; nhưng vì có lỗi, **không mở**.

### 33.1. Baseline, denominator và delay

Android vitals user-perceived crash dùng **daily active users** theo OS/Play metric, còn ví dụ `36/600` là số thiết bị active/installed trong một cohort theo telemetry nội bộ. Hai con số không thể so thẳng nếu thời gian, sampling hay crash definition khác. Nếu Play Console chưa đủ dữ liệu (telemetry delay), vẫn phải dùng crash backend/field reports và **security invariants** để quyết định.

### 33.2. Không lấy “bug chỉ xảy ra trên model cũ” làm lý do bỏ qua

Nếu 150 thiết bị model M dùng v310 và 18 gặp crash, model-specific observed fraction là `18/150=12%`. Dù aggregate trên toàn app thấp, nhóm thiết bị đó vẫn cần được bảo vệ; Play vitals còn có per-device bad behavior thresholds, và app có thể cần device exclusions/hotfix theo policy. Đừng bỏ dòng sản phẩm/thiết bị có ảnh hưởng chỉ để chỉ số trung bình đẹp.

## 34. Quy trình hậu kiểm sau khi lỗi được sửa và bản 311 đã live

1. Kiểm **Play release/provider state**, app/track/versionCode v311 đã thực sự đủ điều kiện phát tới người dùng, không chỉ upload.
2. Thu installed device version v311 từ cohort đã có v310; kiểm app signing cert/OAuth/App Links nếu liên quan.
3. Đối chiếu Android vitals user-perceived crash/ANR theo daily window và affected device/OS; có thể có reporting lag.
4. Đo các business signals: login success, local draft retention, outbox backlog/ACK, failed upload retry, invoice/IAP if relevant.
5. Kiểm privacy/account isolation bằng negative tests trong môi trường an toàn; nếu có incident thật cần evidence/audit riêng.
6. Quan sát backend response 401/403/409/429/5xx, request dedup/idempotency và data mismatch, không log request bodies.
7. Xác nhận user v309 còn tương thích nếu Play halt fully-rolled-out đã đưa v309 trở lại cho new/not-yet-updated.
8. Theo dõi tỷ lệ users đã upgrade v310→v311, remaining impacted v310 population và support feedback.
9. Chỉ đóng ticket khi remediation/rollback action và user impact đã được xử lý, không chỉ khi rate aggregate giảm.
10. Postmortem: timeline, contributing causes, detection lag, why tests/pre-review missed, runbook/CI changes, owners/deadlines.

### 34.1. Một release không được ghi “Resolved” chỉ dựa vào review status

Google Play `Published` là **distribution state**. Một sản phẩm có thể published nhưng customer impact vẫn còn ở v310, offline migration đang chờ, hoặc backend bug chưa khắc phục. Release incident closure cần **end-to-end outcome**, không dựa một nút Console.

## 35. Case Study FieldNotes: tám nhánh độc lập của một release

### 35.1. Fixture chung

~~~yaml
# Fictitious scenario, never a real Google Play account.
product: "FieldNotes"
package: "com.example.fieldnotes"
release_candidate: "FN-REL-310"
current_stable:
  version_code: 309
  version_name: "3.0.9"
candidate:
  version_code: 310
  version_name: "3.1.0"
  app_signing: "Google Play App Signing"
  track: "production"
  intended_rollout: "5% of app update eligible devices"
eligible_devices: 20000
review_submission_id: "<not-a-real-provider-id>"
backend: "production-api-v5"
note:
  id: "FN-204"
  owner: "A-01"
  attachment_count: 2
  local_status: "LOCAL_SAVED"
outbox:
  operation_id: "OP-310"
  server_ack: false
another_account: "B-02"
~~~

**Mỗi nhánh A–H bắt đầu lại từ fixture trên**, trừ các dữ kiện thay đổi ghi riêng trong nhánh. Không cộng users, version/timestamp hay số lỗi giữa các nhánh. Các số liệu là mô phỏng; đề bài không có quyền truy cập Play Console thật.

### 35.2. Nhánh A — Reviewer không truy cập được login/MFA

- **Biến thể:** Submission v310 đang `In review`; Google yêu cầu hướng dẫn vì reviewer dừng tại màn hình MFA. Server production hoạt động bình thường, chưa có bug code nào.
- **Phân loại:** Review access / App content, chưa phải crash/outage.
- **Hành động:** Tạo tài khoản test ít quyền, cung cấp qua App access protected field; mô tả login + OTP/MFA route; kiểm trên thiết bị sạch và test account/tenant giả.
- **Không làm:** gửi token thật qua email công khai, tắt authorization cho mọi tài khoản hoặc tự động tạo AAB v311 khi không cần đổi binary.
- **Oracle:** Reviewer-equivalent account đạt màn hình tạo note, có thể thử offline draft mà không xem data khách hàng khác.
- **Next state:** Dùng Publishing overview → Send for review khi Console yêu cầu; ghi submission ID mới nếu có.

### 35.3. Nhánh B — Pre-review phát hiện Data safety không khớp SDK

- **Biến thể:** Pre-review warning về SDK analytics thu device identifiers mà Data safety kê không thu; release variant còn permission rộng chưa có lý do business.
- **Phân loại:** Privacy/policy risk (có thể cần code/SDK change + declarations).
- **Hành động:** Audit merged manifest/data flows, SDK inventory, user consent, privacy policy và declarations; bỏ collection không cần thiết hoặc khai báo chính xác theo policy.
- **Không làm:** “Proceed anyway” mặc định hoặc khai sai chỉ để qua review; cũng không xóa raw production user data thiếu authority.
- **Oracle:** Network/log traces từ synthetic test account phù hợp declaration, current provider pre-review checks pass và formal review independent.
- **Gate:** **Block submit/publish** nếu còn mandatory issue hoặc app vẫn thu dữ liệu trái policy.

### 35.4. Nhánh C — Update bị Rejected sau khi Code đã sửa

- **Biến thể:** v310 rejected vì lỗi account access, team đã sửa App content nhưng release owner hỏi “sao sau ba giờ vẫn chưa review lại?”.
- **Phân loại:** Rejected update + publishing submission state.
- **Hành động:** Kiểm Policy status, Submission activity, Publishing overview; bảo đảm thay đổi xuất hiện trong **Changes ready to send for review**, bấm **Send for review** nếu cần, không giả đã auto-submit.
- **Bản live:** v309 approved vẫn có thể còn được phục vụ vì **rejected update không tự remove** v309.
- **Oracle:** Submission mới là `In review`/được tiếp nhận, không chỉ ghi “fixed” trong ticket.

### 35.5. Nhánh D — Release 5% tăng crash trên một model

- **Biến thể:** v310 đã tới cohort; Android vitals có 3.000 daily active users, 54 user-perceived crashes; model `Pixel-X` có 200 DAU, 24 crash users.
- **Phân loại:** Live technical incident; crash rate tổng 1,8%, model-specific 12%.
- **Hành động:** **Halt staged rollout**, thu version/model/OS stack traces + R8 mapping đúng v310, kiểm source/SDK changes; dùng v311 fix-forward với affected-device tests.
- **Không làm:** tăng rollout 20% để “lấy thêm dữ liệu”; xóa data của người đã cài hoặc nhầm sessions với DAU.
- **Oracle:** v311 trên affected model không còn crash, v309→311/v310→311 migration pass, Play telemetry được theo dõi với delay thích hợp.

### 35.6. Nhánh E — 100% rollout nhưng previous release hợp lệ

- **Biến thể:** v310 đã rollout toàn bộ. v309 là previous fully-live production version **không có policy violations**, một critical startup regression được phát hiện.
- **Phân loại:** Fully rolled-out live incident.
- **Hành động:** Kiểm khả dụng **Manage rollout → Halt rollout** cho fully rolled-out release; Google có thể đưa v309 lại cho new/eligible not-yet-on-v310 users, đồng thời chuẩn bị v311 fix-forward.
- **Giới hạn:** User đã cài v310 vẫn giữ v310; cần backend safe-mode/support.
- **Oracle:** Provider release state, new installs served prior eligible version theo tools; existing v310 user được hỗ trợ/hotfix.

### 35.7. Nhánh F — First-ever 100% release và không có previous version

- **Biến thể:** App/track có first release v310, 100% rollout, không có previous release.
- **Phân loại:** Fully live nhưng **không thể dùng previous-release halt** vì thiếu fallback eligible.
- **Hành động:** Nếu có sự cố, dùng backend containment, support/incident handling, Play authorized controls thích hợp và hotfix review; không hứa “bấm halt sẽ đưa v309”.
- **Oracle:** Không báo false “rollback success”; đo installs/impact và app users được xử lý.
- **Lesson:** Tính năng halt có **điều kiện**, không là lệnh đảo trạng thái bất kỳ.

### 35.8. Nhánh G — App live làm lộ note A cho B sau logout

- **Biến thể:** Khi A logout và B login, callback từ WorkManager cũ lưu `FN-204` của A trong database scope B; app crash rate chỉ 0,02%.
- **Phân loại:** **SECURITY/PRIVACY HARD BLOCKER**, bất chấp crash thấp.
- **Hành động:** Halt nếu eligible, backend reject cross-account requests, safe pause upload giữ outbox; kiểm affected DB/audit/traces và incident response.
- **Fix:** Account generation guard ở **repository commit/transaction**; app v311 giữ draft, không trả `ACKED` nếu chưa ACK server, có QA A→B race.
- **Oracle:** B DB/UI/backend không chứa A data; user A vẫn có draft của họ; legitimate B save vẫn được.
- **Không làm:** chỉ filter danh sách UI và đóng ticket.

### 35.9. Nhánh H — Lỗi signing/SDK/target API trước khi được gửi review

- **Biến thể:** AAB v310 upload thất bại do upload certificate không khớp với Play Console; build trên máy dev lại signed bằng debug key. Một developer đề nghị đổi `applicationId` thành `com.example.fieldnotes.new` để gửi được.
- **Phân loại:** Technical signing/delivery gate, **không phải reviewer policy rejection**.
- **Hành động:** Kiểm đúng upload key/Play App Signing, build variant và package ID; nếu mất/lộ upload key, theo quy trình reset upload key có hỗ trợ, không đổi app signing cert bừa.
- **Không làm:** đổi `applicationId` để “né” signing; đó là app khác với data/install/update path khác.
- **Oracle:** Trusted CI có AAB ký đúng upload identity, versionCode hợp lệ, provider accepted; existing app update/DB migration được kiểm trước publish.

### 35.10. Bảng quyết định nhanh

| Nhánh | Lớp | Containment/response | Không được nhầm |
| --- | --- | --- | --- |
| A | Reviewer access | Safe test-account instructions | Review request ≠ suspension |
| B | Pre-review privacy | Fix SDK/declarations/permissions | Checks passed ≠ final review |
| C | Rejected submission | Fix all issues + Send for review | Fixed ≠ resubmitted |
| D | Staged live crash | Halt staged + v311 fix | Halt ≠ app already installed deleted |
| E | Fully live crash, previous eligible | Fully rolled-out halt + fix-forward | Prior version served ≠ downgrade |
| F | First fully live release | Backend mitigation + hotfix | Can't invent previous version |
| G | Cross-account leak | Security incident + immediate user protection | Low crash ≠ low severity |
| H | Signing delivery | Correct upload identity/build | Package change ≠ update |

## 36. Ma trận hồi quy 60 ca trước khi gửi rà soát lại hoặc mở rollout

Quy ước tầng **R** = Google Play review/policy, **B** = build/signing, **D** = device/runtime, **S** = security/backend/privacy, **C** = CI/release provenance. Các dòng là **test definitions**, không phải kết quả đã chạy.

| ID | Ca kiểm thử | Tầng | Oracle/expected |
| --- | --- | --- | --- |
| TC01 | Submission ID và item thay đổi đúng | R+C | Đúng provider record |
| TC02 | Changes not yet sent for review | R | Không tự coi là In review |
| TC03 | Pre-review critical declaration missing | R | Bắt sửa trước publish |
| TC04 | Pre-review Proceed anyway noncritical | R | Không coi formal review passed |
| TC05 | App content privacy policy HTTPS accessible | R+S | Public URL, no login/geofence |
| TC06 | Reviewer fresh account đăng nhập thành công | R+D | Ordinary permission, no bypass |
| TC07 | Reviewer test MFA/OTP flow | R+S | Access instructions hợp lệ |
| TC08 | Reviewer account expired | R | Clear blocked state/renew safely |
| TC09 | Data safety khác SDK traffic | R+S | Detect mismatch; fix behavior/declare |
| TC10 | Sensitive permission không phục vụ core | R+B | Remove or justified declaration |
| TC11 | Merged manifest thêm permission từ SDK | R+B | Audit final artifact |
| TC12 | Content rating/target audience mismatch | R | Correct declarations |
| TC13 | Ads declaration sai Release variant | R+B | Match actual SDK behavior |
| TC14 | App account deletion request behavior | R+S | Real flow/backend policy |
| TC15 | Policy violation notice reason read exactly | R+C | No guess from alert title |
| TC16 | Rejected update keeps v309 available | R+D | No false app removal |
| TC17 | Rejected update resubmission | R | Send for review when required |
| TC18 | Removed app recovery | R | Compliant remediation/approved |
| TC19 | Suspended app appeal route | R | No republish bypass |
| TC20 | In review while changes added | R+C | Track submission/review timing |
| TC21 | Managed publishing ready to publish | R | Hold approved until owner action |
| TC22 | Managed publishing internal track exception | R | No false protection |
| TC23 | Fully published state vs installed build | R+D | Evidence from device |
| TC24 | Release v310 AAB SHA-256 and commit | B+C | Immutable provenance |
| TC25 | Upload key cert vs Play app cert | B | Correct both identities |
| TC26 | Debug certificate used in production upload | B | Block upload/mismatch |
| TC27 | AAB applicationId mismatch | B | Block wrong app identity |
| TC28 | VersionCode reused or out of order | B | Reject before publish |
| TC29 | AGP/R8 release-only crash | B+D | Affected device reproducible |
| TC30 | Native ABI/device split delivery | B+D | Real supported devices install |
| TC31 | targetSdk/permission behavior changed | B+D+R | Policy + OS tests |
| TC32 | Play app signing OAuth fingerprint | B+D | Verified auth/App Links |
| TC33 | 5% rollout of 20k eligible | C | ~1000 target, not installs |
| TC34 | Increase rollout 5% to 20% | C | ~3000 additional target |
| TC35 | Halt staged rollout | R+C | No more new cohort, old installs remain |
| TC36 | Resume staged rollout | R+C | Correct provider eligibility |
| TC37 | Fully rolled-out halt with valid v309 | R+C | Prior version served as allowed |
| TC38 | Fully rolled-out halt on first track release | R+C | Unsupported: no prior version |
| TC39 | Fully rolled-out halt on Internal test track | R+C | Unsupported by feature |
| TC40 | Fully rolled-out halt when v309 violates policy | R | Cannot use prohibited fallback |
| TC41 | v310→v311 local schema migration | D+S | No draft/attachment loss |
| TC42 | v309→v311 direct upgrade | D+S | No draft/attachment loss |
| TC43 | Fresh install v311 | D | Correct startup/login |
| TC44 | App offline before new backend schema | D+S | Pending outbox persists |
| TC45 | Kill switch disabled sync | D+S | No false ACK/delete |
| TC46 | Unknown kill switch config | D+S | Fail-safe behavior by contract |
| TC47 | Retry request after lost ACK | D+S | Same operation ID |
| TC48 | WorkManager remains after halt | D+S | Local guard/backend protection |
| TC49 | A logout/B login while worker active | D+S | No cross-account database writes |
| TC50 | Cross-account backend mutation | S | Server refuses token mismatch |
| TC51 | 3000 DAU/54 user-perceived crashes | D+C | 1.8% and targeted halt |
| TC52 | Model 200 DAU/24 crash users | D+C | 12% model rate |
| TC53 | 3000 DAU/9 user-perceived ANRs | D+C | 0.3%, still investigate |
| TC54 | 36/600 internal cohort crash devices | D+C | 6% observed, not Play vitals DAU |
| TC55 | R8 mapping belongs to v310 | B+C | Correct deobfuscation |
| TC56 | Privacy logs inadvertently include token | S+C | Block/security incident |
| TC57 | One cross-account leak and 59 tests pass | S | **Block release** |
| TC58 | Reviewer demo video contains user GPS | R+S | Reject/redact evidence |
| TC59 | Fixed AAB but CI uses old test report | B+C | Rerun tests on exact artifact |
| TC60 | 60 tests defined, 20 NOT_RUN | C | Never call 60/60 PASS |

### 36.1. Những tầng test quan trọng nhất

- **R:** App content/declarations, pre-review and formal review status, submission IDs/permissions và policy outcomes. **Không** tự simulate reviewer approval thành thật.
- **B:** Release variant/AAB/package/versionCode/upload key/app signing cert/R8/native symbols.
- **D:** Android devices/OS, install/upgrade, process death, offline, permission, crash/ANR traces.
- **S:** Server auth, account isolation, outbox idempotency, privacy/SDK data flows, consent/deletion.
- **C:** Source commit, CI gates, artifacts, test status, protected publish approvals và rollout evidence.

### 36.2. Báo cáo test status có phân biệt

| Status | Ý nghĩa |
| --- | --- |
| `PASS` | Đã thực thi và observed oracle đạt |
| `FAIL_APP` | App/runtime/binary không đúng |
| `FAIL_POLICY` | Declarations/review requirement/policy chưa đạt |
| `FAIL_INFRA` | Môi trường/provider/test runner làm kết quả không hợp lệ |
| `BLOCKED_ACCESS` | Reviewer/tester không có quyền/cần dữ liệu hoặc credential hợp lệ |
| `INCONCLUSIVE` | Bằng chứng chưa đủ |
| `NOT_RUN` | Chưa kiểm |
| `SECURITY_BLOCKER` | Data loss/credential leak/cross-tenant violation; không được override bằng pass rate |

Một `BLOCKED_ACCESS` cho reviewer không có quyền **không tự là lỗi code**, nhưng có thể chặn Play review; phải sửa quy trình cung cấp quyền truy cập. Một `FAIL_APP` ở production không tự giải quyết bằng appeal reviewer. **Không gộp các kết quả vào “N tests xanh”**.

## 37. Anti-patterns trong xử lý reviewer request và lỗi phát hành

| Anti-pattern | Vì sao sai hoặc nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| Gọi mọi trạng thái chờ là “Rejected” | Review chưa có verdict | Đọc submission/policy status |
| Gọi Rejected update là app đã bị removed | Bản cũ thường vẫn được phân phối | Phân biệt enforcement levels |
| Gọi Suspended là lỗi upload đơn giản | Có hệ quả tài khoản/ứng dụng | Theo official enforcement/appeal path |
| Bỏ qua notice, gửi lại binary y nguyên | Chưa sửa policy violation | Scope tất cả issues và remediation |
| Chỉ appeal vì không muốn sửa | Appeal không thay compliance | Fix khi issue hợp lệ; appeal có evidence |
| Chỉ đổi versionName rồi resubmit | Binary/policy không thay | Chứng minh root-cause fix |
| Thay app ID để vượt lỗi signing/enforcement | Tạo app khác, mất upgrade path | Correct key & follow policy |
| Sửa rejected nhưng không bấm Send for review | Submission chưa được gửi lại | Kiểm Publishing overview |
| Đánh dấu “Published” khi `Ready to publish` | Managed publishing chưa phát | Verify release status/device |
| Tự hứa Google review 24 giờ | Không có SLA chắc chắn | Lịch có buffer, support plan |
| Gửi changes liên tục khi đang review | Có thể làm chậm review queue | Gộp reviewed changes có chủ đích |
| Cho rằng Managed publishing giữ mọi thay đổi | Có ngoại lệ (Internal, 100% stage...) | Đọc exceptions/provider state |
| Dùng Managed publishing cho app first-ever theo mặc định | Google có restriction | Kiểm availability hoặc test track |
| Pre-review passed = formal review passed | Automated checks không đầy đủ | Formal policy review là gate riêng |
| Tự Proceed anyway mọi warning | Mandatory issues/quality risk | Owner review + evidence |
| Sửa Data safety declaration cho giống điều mong muốn | Hành vi app/SDK còn sai | Audit actual data flows |
| Chỉ nhìn source manifest | SDK merge thêm permissions | Kiểm final merged manifest |
| Dùng reviewer admin account | Excessive access/data risk | Dedicated least-privilege test user |
| Gửi password/MFA token công khai | Credential leak | App access protected fields |
| Tắt auth/permission cho reviewer | Che hành vi/không đúng user app | Test flow hợp lệ, same behavior |
| Demo bằng user thật, video có GPS/ảnh | Privacy leak | Synthetic/redacted fixtures |
| Chỉ kiểm internal build và giả production giống | R8/signing/backend khác | Release-like installed tests |
| Fix debug variant nhưng không rebuild Release | QA test nhầm artifact | Versioned AAB + release tests |
| Upload AAB sau khi QA rồi giữ report cũ | Exact binary chưa được test | Rerun required gates |
| Tính target 5% là số installs thực tế | Rollout cohort ≠ actual installs | Thu installed telemetry |
| Dùng crash sessions như user-perceived DAU | Sai denominator | Gắn metric definitions |
| Đợi vượt 1,09% mới xử lý data leak | Security không có safe allowance | SEV0 immediate containment |
| Chỉ nhìn aggregate, bỏ qua model 12% crash | Device-specific issue bị che | Segment by model/OS/ABI |
| Tăng rollout để “có thêm dữ liệu” dù đang crash | Tăng user affected | Halt/hold và reproduce |
| Halt staged tưởng gỡ v310 đã cài | Halt ngăn phân phối tiếp | Backend mitigation/fix |
| Không biết 100%-rollout halt tồn tại | Bỏ lỡ khả năng giảm impact | Kiểm Google fully halt feature |
| Tưởng fully halt luôn áp cho first release | Không có previous version fallback | Kiểm track history |
| Halt 100% trên internal test | Tính năng không hỗ trợ track | Dùng channel controls phù hợp |
| Dùng previous release vi phạm policy làm fallback | Google không cho | Fix-forward/alternate recovery |
| Hứa tự downgrade v310→v309 | Package/DB migration không an toàn | v311 fix-forward |
| Tắt sync rồi xóa outbox | Mất offline mutations | Durable queue; no false ACK |
| Worker `Result.success()` = server ACK | Worker outcome không phải business ACK | Verify signed/API server confirmation |
| Backend kill switch không có offline behavior | App offline vẫn chạy lỗi | Safe defaults + server auth |
| Coi client guard có quyền thay backend | Auth bypass | Server authoritative |
| Chỉ filter UI để chữa cross-account leak | DB/backend có thể vẫn lộ | Commit-time owner checks |
| So timestamp device để xử lý conflict | Clock skew gây lost update | Revision/ETag/idempotency |
| Gỡ app để xóa crash | Xóa draft/ảnh | Preserve data and safe upgrade |
| Đổi backend API mà không test old clients | Offline clients có thể hỏng | Versioned compatibility matrix |
| Không giữ mapping/native symbols | Không deobfuscate được crash | Artifacts per version |
| Hash AAB và Play APK khác nên báo tampering | Google tạo/signs device APKs | Trust chain/provider IDs |
| Log Play service-account credentials | Supply-chain incident | Vault/protected runner |
| PR fork có production signing token | Untrusted code exfiltration | Least-privilege CI |
| Cho rằng app “No issues found” không có bug | Policy status ≠ runtime quality | Android vitals + customer signals |
| Chỉ có unit tests, bỏ process-death test | Offline bug bị bỏ sót | Device integration tests |
| Tự khẳng định mọi xét duyệt được duyệt nếu sửa issue | Google quyết định cuối | Track provider decision |
| Đóng incident ngay khi Play hiển thị Published | Users v310 có thể vẫn lỗi | End-to-end metrics/recovery |
| Đưa raw customer data vào appeal/support | Quyền riêng tư/tuân thủ | Redacted synthetic evidence |
| Không có owner/communications cho incident | Slow containment/unsafe changes | Incident lead + approvals |
| Cộng chồng 5% + 20% như 25% | Staged rates là cumulative goals | 20% total, +15 pp |
| Dùng 60 test definitions làm 60 PASS | Tests chưa chạy | Trạng thái PASS/NOT_RUN |
| Không kiểm v310→v311 migration | Beta users giữ schema lỗi | Two upgrade paths |
| Không có postmortem/hardening | Incident tái diễn | Root cause + prevention actions |

### 37.1. Một phản hồi có ích hơn “upload lại là xong”

Đội cần nói rõ **thông báo/metric nào**, **bản nào**, **người dùng nào**, **đã làm gì để ngăn ảnh hưởng mới**, **bằng chứng gì xác nhận sửa đúng** và **sẽ theo dõi tới lúc nào**. Việc chỉ thông báo “đã submit v311” bỏ trống cả review state và user outcome.

### 37.2. Bất biến bảo vệ dữ liệu quan trọng hơn tốc độ khôi phục

Không được đẩy hotfix v311 chỉ để qua review nhanh nếu migration xóa note cũ hoặc permissions không còn hợp lệ. Một hotfix vẫn phải qua release gates liên quan đến khu vực thay đổi; với security incident, cần phối hợp privacy/security owners.

## 38. Bài tập thực hành A–Z

**Hướng dẫn:** Mỗi bài độc lập, dùng fixture mục 35 nếu không ghi khác. Trả lời ít nhất **(1) lớp sự cố, (2) hành động ưu tiên, (3) oracle xác minh và điều không được làm**. Phần đáp án được đặt ở mục 39 để người học tự kiểm.

### Bài A — Pre-review cảnh báo

Play pre-review báo thiếu Data safety declaration, nhưng developer thấy `Proceed anyway` ở một warning khác. Có được bấm Proceed anyway cho cả hai và tuyên đã pass formal review không?

### Bài B — Reviewer bị MFA chặn

App FieldNotes yêu cầu mã OTP, reviewer không qua login. Code chạy tốt trên máy dev. Cần sửa binary hay cung cấp thông tin gì? Làm thế nào không lộ credential?

### Bài C — Rejected update vs removed app

Bản v310 bị `Rejected` trong review. v309 đang live trước đó. Có phải mọi user bị gỡ app và mất bản v309 không? Nếu `Removed` thì khác gì?

### Bài D — Rejected đã sửa nhưng chưa xét lại

Đội sửa App content, chờ hai ngày nhưng `Submission activity` không có submission mới. Hãy mô tả nơi kiểm và thao tác cần làm khi Console đòi explicit send.

### Bài E — Managed publishing

v310 đã `Ready to publish` nhưng Managed publishing đang bật. App đã xuất hiện cho user chưa? Nếu Marketing thấy release notes vừa sửa thì có chắc mọi change đều được hold không?

### Bài F — Review time

PM muốn bảo đảm bản mới được review trong đúng 24 giờ. Theo docs Google, cần nói điều gì về thời gian và buffer?

### Bài G — Policy appeal

App thật sự dùng SMS permission không phục vụ core functionality, và Play reject. Có nên appeal vì “app vẫn chạy tốt”? Nếu tin rejection do nhầm app version, cần bằng chứng gì?

### Bài H — AAB signing

Upload AAB v310 bị từ chối bởi upload cert không khớp. Developer đề nghị dùng debug key và đổi `applicationId`. Phân loại vấn đề và lựa chọn đúng.

### Bài I — Source manifest vs merged manifest

SDK analytics khai thêm location permission trong merged manifest. Privacy policy không nói đến location collection. Cần điều tra gì trước resubmit?

### Bài J — Staged rollout 5% rồi tăng 20%

Có 20.000 eligible devices. Tính 5%, 20%, số mục tiêu bổ sung. Khi crash tăng ở 5%, ra quyết định gì?

### Bài K — Crash metrics mẫu số

3.000 DAU có 54 người gặp user-perceived crash. Tính tỷ lệ, so ngưỡng Play tổng 1,09%, và vì sao không chia theo 7.000 sessions?

### Bài L — Device-specific crash

Model M có 200 DAU, 24 người gặp user-perceived crash. Tính tỷ lệ và so ngưỡng per-device 8%. Aggregate toàn app thấp có đủ để bỏ qua không?

### Bài M — ANR rate

3.000 DAU có 9 người gặp user-perceived ANR. Tính tỷ lệ, so ngưỡng tổng 0,47%. Nếu user báo UI treo nghiêm trọng, có được bỏ qua chỉ vì dưới ngưỡng không?

### Bài N — Halt staged

v310 đang 5% rollout, team bấm Halt. Điều gì xảy ra với người đã cài v310 và với WorkManager vẫn hoạt động? Test nào cần có?

### Bài O — Halt 100% có previous version

v310 đã 100%, v309 là previous fully rolled-out version hợp lệ không vi phạm. Play có hỗ trợ halt không? Điều gì được phục vụ cho người chưa cài v310?

### Bài P — Halt 100% ở first release

v310 là bản đầu của một track và không có previous. Có thể dùng fully rolled-out halt để “quay lại v309 tưởng tượng” không? Kế hoạch thay thế là gì?

### Bài Q — Previous version vi phạm policy

v310 fully live nhưng v309 đã bị Policy status xác nhận vi phạm. Có thể dùng v309 như fallback khi fully halt không? Vì sao?

### Bài R — Android vitals và sự cố bảo mật

Crash rate chỉ 0,02% nhưng phát hiện một note A bị ghi trong DB B. Có cần chờ ngưỡng crash 1,09% trước khi halt? Nêu oracle.

### Bài S — Feature kill switch

Backend tạm đặt `sync_enabled=false`, Android worker đang retry. Có được clear outbox và đánh dấu tất cả draft `ACKED` để giao diện đẹp không?

### Bài T — Lost HTTP ACK

`OP-310` gửi thành công đến server nhưng app timeout trước ACK. Khi retry có nên tạo ID mới? Cần contract gì với backend?

### Bài U — Hotfix migration

Một người đang v309, người khác đã lên v310 có local DB schema mới. Hotfix v311 cần test những upgrade paths nào? Vì sao fresh install v311 không đủ?

### Bài V — R8 mapping

v310 chỉ crash khi Release minification được bật. Team lấy R8 mapping của v309 để đọc stack v310. Có hợp lệ không? Nêu cách thu evidence.

### Bài W — Release provenance

CI lưu AAB SHA-256 và source SHA, nhưng không có Play track/release ID. Google Play tạo APK signed khác upload AAB. Cần thông tin bổ sung gì để xác định bản cài trên device?

### Bài X — Metrics và baseline

Baseline user-perceived crash 0,40%, v310 là 1,80%. Tính percentage points tăng và hệ số tương đối. Có thể lấy “tăng 1,4%” để thay cho 1,4 percentage points không?

### Bài Y — Kết quả QA

60 test definitions được liệt kê, 40 đã chạy PASS, 20 `NOT_RUN`. Product owner đề nghị báo 100% pass rate. Báo cáo nào trung thực? Khi TC49 liên quan cross-account chưa chạy, release được không?

### Bài Z — Runbook end-to-end

Thiết kế ít nhất **12 bước** xử lý đồng thời (i) reviewer yêu cầu truy cập tài khoản, (ii) v310 đã staged 5% gây crash trên một model, (iii) có một báo cáo cross-account leak. Bước nào phải làm trước, ai approve, cần reviewer reply, build v311, tests, rollout và customer communications như thế nào?

## 39. Đáp án A–Z và cách tự đối chiếu

<details>
<summary>Mở đáp án, phép tính và giải thích</summary>

- **A:** Không. Missing mandatory App content declaration phải được sửa trước khi publish; noncritical warning có thể có Proceed anyway sau khi owner đánh giá, nhưng **pre-review checks không đồng nghĩa formal review**. Kiểm Console check ID và actual data flows.
- **B:** Đây là `App access`/reviewer login problem nếu code không lỗi. Dùng protected App content instructions, dedicated least-privilege test account, OTP/MFA route đủ truy cập và synthetic data; verify trên clean device. Không đưa mật khẩu vào Git/public ticket hoặc tắt auth.
- **C:** `Rejected` update thường không làm v309 đã approved bị gỡ; `Removed` khiến app/versions không còn available trên Play cho tới khi có compliant remedy. `Suspended` còn nghiêm trọng hơn và ảnh hưởng developer account good standing. Đọc exact notice.
- **D:** Kiểm `Publishing overview → Changes ready to send for review`, status/submission ID và bấm `Send for review` khi cần. Google nêu sửa update rejected **không luôn tự gửi review lại**. Không ghi ticket `In review` trước provider evidence.
- **E:** `Ready to publish` dưới Managed publishing chưa chắc public; owner phải publish khi đủ điều kiện. Một số thay đổi (release notes, tăng rollout 100%, Internal test track…) **không bị giữ** giống tất cả changes. Check exceptions và provider state.
- **F:** Google mô tả review có thể vài giờ tới **7 ngày hoặc hơn trường hợp đặc biệt**; khuyến nghị buffer **ít nhất một tuần**. Không có bảo đảm 24 giờ cho app. Điều chỉnh timeline/fallback.
- **G:** Nếu permission thực sự trái policy, sửa code/declarations và resubmit, không appeal chỉ vì app “chạy”. Nếu nghĩ decision sai, appeal với exact submission/policy section, affected build, video/repro, manifest/data-flow evidence đã redact.
- **H:** `BUILD_SIGNING_GATE`, không phải review rejection. Kiểm upload key (khác Play app signing key), CI signing/protected secrets và package ID gốc. Nếu lost/compromised upload key, theo official reset flow. **Không đổi applicationId** để né update/identity.
- **I:** Kiểm final merged manifest, SDK inventory/data collection/purpose/retention/consent, Data safety và privacy URL. Bỏ permission/SDK collection không cần thiết hoặc sửa disclosures chính xác; test Release network traffic + permission UX.
- **J:** `20.000×5%=1.000` eligible target; `20.000×20%=4.000` total target; thêm xấp xỉ `3.000`. Không suy tất cả đã cài. Khi crash tăng, **halt/hold**, không tăng để thu thêm dữ liệu.
- **K:** `54/3.000×100=1,80%`; vượt `1,09%` overall user-perceived crash threshold. Không lấy 7.000 sessions làm mẫu số vì Play metric dùng DAU (được định nghĩa theo devices/users per day), không sessions.
- **L:** `24/200×100=12%`; vượt per-phone-model threshold `8%`. Aggregate toàn app không xóa tác động cohort này; cần stop expansion và affected-device testing.
- **M:** `9/3.000×100=0,30%`, thấp hơn `0,47%` overall. Nhưng below threshold ≠ no issue; xử lý ANR UX theo impact/trace, segmentation và release SLO nội bộ.
- **N:** Halt staged ngăn **thêm users** nhận v310 theo provider, không gỡ v310 đã cài. WorkManager của v310 đã cài vẫn có thể chạy; cần app/backend safe hold, owner guards, durable outbox và migration.
- **O:** Có thể halt **fully rolled-out v310** theo feature hiện hành nếu track eligible và v309 là previous fully-live compliant version. v309 trở lại cho new/eligible users chưa dùng v310; users v310 đã cài **không bị downgrade tự động**.
- **P:** Không. First release trên track không có version trước nên không thể dùng previous-release halt. Dùng backend/server mitigation, support/Google-approved controls và v311 hotfix; không tạo v309 ảo.
- **Q:** Không. Previous release có policy violation không thể dùng làm fallback của fully rolled-out halt. Cần remediation theo policy và user-safety plan khác.
- **R:** **Halt/contain ngay** theo security incident criteria; 1 leak có thể là blocker dù crash thấp. Kiểm B local DB, backend ownership, worker/session generation, audit scope; không chỉ UI filter. Thử positive B workflow vẫn hoạt động sau fix.
- **S:** Không. `sync_enabled=false` chỉ **tạm dừng attempt**; draft/outbox vẫn durable và UI giữ `LOCAL_SAVED/QUEUED`, không tự `ACKED`. Cancel worker không rollback mutation đã được server xử lý.
- **T:** Giữ **cùng `OP-310`** nếu là cùng logical operation và backend idempotency contract hỗ trợ; server nhận duplicate request thì trả result/ACK tương ứng, tránh duplicated effects. Phải verify owner/session/revision trước retry.
- **U:** `v309→v311`, `v310→v311` và fresh install v311; trong mỗi đường test offline drafts, attachments, outbox, account A/B, schema retention và backend compatibility. Fresh install thiếu migration history nên không đủ.
- **V:** Không. R8 mapping phải khớp **exact v310 build/artifact**; dùng CI release mapping, Play vitals stack trace, versionCode/ABI/device/OS, release-like reproduction. Bản v309 khác obfuscation mapping có thể cho stack sai.
- **W:** Lưu **Play track/release ID, submission ID, app signing certificate fingerprint, installed package/versionCode, device/split delivery evidence**. AAB hash≠Play-delivered APK hash có thể là expected vì Play tạo/sign APK.
- **X:** Tăng **1,80−0,40=1,40 percentage points**; tỷ số **1,80/0,40=4,5×** baseline. “Tăng 1,4%” mơ hồ (relative percent change không phải 1,4%) nên phải ghi percentage points.
- **Y:** **40 PASS, 20 NOT_RUN**, execution coverage `40/60=66,67%`; tỷ lệ pass **trong số đã chạy** `40/40=100%`, nhưng **không phải 60/60 PASS**. Nếu TC49 cross-account chưa chạy, không release khi đó là hard gate chưa có evidence.
- **Z:** (1) Lập incident lead và owner; (2) phân loại review access vs live technical vs security incident; (3) ưu tiên containment rò dữ liệu, hạn chế/halt staged v310 ngay khi có bằng chứng; (4) backend auth/owner enforcement và safe kill switch giữ outbox; (5) preserve redacted evidence/impact audit; (6) cung cấp protected reviewer test access không có quyền admin; (7) thu provider submission ID/track/version/device; (8) fix A→B transaction guard, crash root cause, SDK/config nếu liên quan; (9) build signed AAB v311 từ reviewed source; (10) test 309→311 và 310→311, offline/process death/account isolation; (11) test affected devices/Android vitals/crash stack + R8 mapping; (12) QA/privacy/security release owners approve; (13) resubmit policy/review changes qua Publishing overview, Managed publishing phù hợp; (14) controlled rollout/fix-forward sau approval; (15) monitor v310 users còn tồn tại và privacy outcomes; (16) thông báo user bị ảnh hưởng và postmortem. **Không** cho reviewer issue che security incident, không publish chỉ vì pre-review passed.

</details>

### 39.1. Rubric chấm bài

Lời giải đạt cần:

1. Gọi đúng **lớp lỗi** và **trạng thái Google Play thực tế**, không nhầm reviewer request, Rejected, Removed, Suspended và Published.
2. Nêu tác động của **hành động trên Console** so với hành động **trên máy người dùng/backend**, đặc biệt halt.
3. Có **bằng chứng định danh artifact** và nguồn chính thức phù hợp, không suy từ tên branch/release.
4. Không đưa raw customer data/credentials vào evidence; reviewer được cấp account ít quyền qua kênh được bảo vệ.
5. Tính đúng các tỉ lệ: DAU vs sessions, percentages vs percentage points, tổng rollout vs mức tăng.
6. Chứng minh **dữ liệu offline và account isolation** bằng assertions UI + DB + backend, không chỉ không crash.
7. Mô tả khả năng **fix-forward v311** và hai đường upgrade, có QA/owner/provider review gates.
8. Tách **NOT_RUN/INCONCLUSIVE/BLOCKED** khỏi PASS; không tạo fake test/provider status.

Không đạt nếu chỉ nói “gửi AAB mới”, “bấm Publish lại”, “appeal tất cả”, “uninstall để sửa”, “halt thì mọi người tự quay lại bản cũ” hoặc “crash dưới 1,09% nên không cần xử lý data leak”.

## 40. Checklist vận hành khi có yêu cầu rà soát hoặc release incident

**A. Nhận diện, phạm vi và trạng thái**

- [ ] Đã ghi `applicationId`, Play Console app/track, versionCode, versionName, source SHA.
- [ ] Có submission ID/Play release ID và timestamp của sự kiện (UTC).
- [ ] Biết đang ở `Changes not yet sent`, `In review`, `Ready to publish`, `Published`, `Rejected`, `Removed` hay `Suspended`.
- [ ] Phân biệt lỗi pre-review, formal policy review, technical upload và live incident.
- [ ] Đọc nguyên văn policy/notice, không chỉ email subject/screenshot crop.
- [ ] Xác định affected users: đã cài hay chỉ upcoming release.
- [ ] Xác định team/owner: release, Android, backend, QA, privacy/security, support.
- [ ] Có severity theo business impact, không chỉ crash rate.
- [ ] Có một incident lead và đường escalation cho quyền thao tác Play Console.
- [ ] Không tự tạo hay giả provider ID/timestamp/test status.

**B. Google Play review/policy**

- [ ] Kiểm Publishing overview và Submission activity của đúng submission.
- [ ] Kiểm App content “Needs attention” và Policy status.
- [ ] Pre-review critical issues được xử lý, không auto Proceed anyway.
- [ ] Pre-review PASS không được coi formal App Review PASS.
- [ ] Privacy policy URL public/HTTPS không cần login và đúng app behavior.
- [ ] Data safety đã đối chiếu SDK inventory, collection/sharing/encryption/retention thực.
- [ ] Final merged manifest không mang permission vượt quá nhu cầu/app policy.
- [ ] Ads/target audience/content rating/account deletion declarations cập nhật nếu liên quan.
- [ ] Reviewer app access đã có tenant giả, ordinary test user, OTP/MFA steps hợp lệ.
- [ ] Login test account hoạt động trên device sạch và trong thời gian review.
- [ ] Không đưa test password/token hay customer data vào public issue/review video.
- [ ] Phân biệt Rejected, Removed, Suspended và các hệ quả phát hành.
- [ ] Nếu Rejected, đã sửa **mọi** issue trong notice, không submit y nguyên.
- [ ] Nếu sửa Rejected, đã kiểm **Send for review** đúng thời điểm.
- [ ] Nếu appeal, có căn cứ provider error và bằng chứng đã redact; không appeal để né sửa lỗi thật.
- [ ] Managed publishing đã bật/tắt theo release plan và owner hiểu exceptions.
- [ ] Gửi changes mới khi đang review là quyết định có chủ đích, không loop mỗi vài giờ.
- [ ] Launch schedule có buffer review, không đặt SLA 24 giờ không được Google bảo đảm.
- [ ] Không coi Internal testing track được Managed publishing giữ như Production.
- [ ] Ghi review status từ provider, không điền `APPROVED` thủ công trước khi có kết quả.

**C. Build, bundle, signing và compatibility**

- [ ] AAB có đúng applicationId, versionCode, versionName, release variant.
- [ ] Upload key được bảo vệ; phân biệt nó với Play app signing certificate.
- [ ] Signing fingerprints được kiểm theo OAuth/App Links/Play delivered APK khi cần.
- [ ] Gradle Wrapper, AGP, Kotlin, JDK, Android SDK/NDK và dependency lock versions lưu trong provenance.
- [ ] Target API/permission/lifecycle changes đã test theo thời điểm policy.
- [ ] R8 mapping/native debug symbols đúng **chính xác build**.
- [ ] Không dùng `.qa` package để tuyên đã test upgrade production same-ID.
- [ ] AAB hash và delivery APK hash được coi là different artifacts có provenance.
- [ ] Third-party SDK policy/manifest merge và data collection được review.
- [ ] Release build đã test startup/deep link/login/OAuth/Play Billing/camera/location.
- [ ] ABI/device feature/minSdk compatibility đã kiểm trên thiết bị phù hợp.
- [ ] CI PR/fork không có production signing/Play service account privileges.
- [ ] CI metadata logs không có password, .jks private key, refresh token, GPS/user note.
- [ ] Artifact source→AAB→Play release→installed device được truy vết bằng hashes/IDs.

**D. Live incident, rollout và backend**

- [ ] User impact được tính theo đúng DAU/installed cohort/sessions definition.
- [ ] Android vitals user-perceived crash/ANR overall và device-model breakdown được xem.
- [ ] Business hard blocker privacy/data loss/payment/security được ưu tiên trước thresholds.
- [ ] Nếu đang staged và nghiêm trọng, đã đánh giá **halt staged rollout**.
- [ ] Nếu đã 100% fully live, đã kiểm **fully rolled-out halt** theo track eligibility.
- [ ] Không dùng fully halt cho first release/invalid previous fallback/internal track nếu không được Google hỗ trợ.
- [ ] Hiểu users đã cài bản lỗi **không bị downgrade bởi halt**.
- [ ] Kiểm backend feature flag/kill switch, safe defaults, circuit breaker theo design.
- [ ] Không xóa drafts/outbox khi pause sync; local saved khác server ACK.
- [ ] WorkManager on existing devices vẫn được kiểm, không giả Play halt hủy workers.
- [ ] Cross-account ownership/session generation được kiểm ở repository transaction và backend.
- [ ] Nếu v310 có data effects, có audit/recovery plan cho records/attachments bị tác động.
- [ ] API version/cursor/conflict/idempotency giữ compatibility với clients cũ/offline.
- [ ] Có customer communication plan và privacy/security escalation nếu có leak.
- [ ] Không mặc định unpublish, force uninstall hoặc downgrade app để giải lỗi.
- [ ] Có quyết định rõ khi nào halt, khi nào release fix-forward và khi nào resume.

**E. QA, test oracle, hotfix và tái phát hành**

- [ ] Có reproduction từ exact affected versionCode, OS/model/ABI/locale và server config.
- [ ] Có positive control và negative control cho logic bị sửa.
- [ ] Đã chạy `v309→v311`, `v310→v311` và fresh install v311.
- [ ] Local notes, attachments, outbox, user auth state sống qua process death/update.
- [ ] A→B logout/login race không ghi dữ liệu cross-account ở UI, DB, backend.
- [ ] Sync retry giữ idempotency operation ID; không ACK trước server confirmation.
- [ ] Có test runtime permission denied/granted/camera/photo/location và secure storage.
- [ ] Nếu lỗi crash/ANR, QA chạy affected device model và Android release-like build.
- [ ] Nếu lỗi review, QA chạy exact reviewer flow bằng test account và declarations thật.
- [ ] Build mới có versionCode tăng hợp lệ, signing được phê duyệt và hashes đã ghi.
- [ ] Không dùng test report của v310 làm evidence cho v311.
- [ ] Các test `NOT_RUN`/`INCONCLUSIVE`/`FAIL_INFRA` được trình bày trung thực.
- [ ] QA, security/privacy và release manager phê duyệt theo scope risk.
- [ ] Sau khi gửi lại, submission mới đúng trạng thái và review requirements.
- [ ] Khi publish, có staged rollout/monitoring plan và quyền owner để halt nếu cần.
- [ ] Theo dõi remaining v310 user population và support đến khi incident thật sự xử lý xong.
- [ ] Có postmortem, prevention owners/deadlines và regression tests trong CI.
- [ ] Không tuyên STEP 4 writing đã bao gồm STEP 6 Content QA/refactor hoặc runtime/store tests thật.

## 41. Runbook: xử lý đúng loại yêu cầu và đúng phạm vi người bị ảnh hưởng

### 41.1. Play reviewer yêu cầu login hoặc OTP

1. Thu original reviewer request, app ID, versionCode và submission ID; xác định thực sự là **App access issue**.
2. Dùng tài khoản **riêng cho reviewer** với dữ liệu synthetic, quyền tối thiểu, không truy cập customer production records.
3. Kiểm login/MFA/OTP/SSO/geo restrictions trên thiết bị sạch, không chỉ tài khoản developer đã có session.
4. Cập nhật protected **App content → App access** instructions, có các bước chạm UI cụ thể và mô tả test data.
5. Không bypass auth/rate-limit/capability policy hay ghi master password trong public ticket.
6. Dùng video/screenshots synthetic đã redact để minh họa mà không gửi GPS/ảnh khách.
7. Nếu update rejected cần gửi lại, kiểm **Publishing overview → Send for review** và submission ID mới.
8. Ghi trạng thái `WAITING_FOR_REVIEW`, không tuyên Published cho đến provider evidence.

### 41.2. Data safety, Privacy policy hoặc sensitive permission bị cảnh báo

1. Đọc exact policy section và submission/notice, phân biệt pre-review warning với formal rejection.
2. Kiểm release AAB/final merged manifest, SDK dependencies và data flows thật.
3. So privacy policy URL/public accessibility với xử lý dữ liệu trong app, account deletion và backend retention.
4. Ghi data types, collection/sharing/purpose/transport/encryption và third-party SDK behavior; chỉ dùng test data.
5. Nếu app thu dữ liệu quá mức, **sửa implementation/SDK** và permissions thay vì khai sai để qua review.
6. Nếu sai declaration/URL, sửa App content và kiểm lại với bản app đang review.
7. Chạy negative + positive permission/privacy tests và pre-review checks.
8. Khi issue thực sự fixed, resubmit đúng Console state; không appeal chỉ vì không muốn thay đổi.

### 41.3. Rejected update, nhưng app bản cũ còn live

1. Phân loại `Rejected` với `Removed/Suspended` qua Policy status (không suy từ email title).
2. Xác định last approved release và user installs hiện hữu; một rejected update không tự gỡ version trước.
3. Ghi submission ID/rejection timestamp và tất cả issues, kể cả metadata và SDK.
4. Chọn Console-only fix hay code AAB mới, review mọi policy violation trong scope.
5. Nếu build thay đổi, tăng versionCode phù hợp và chạy release gates; nếu không thay binary, không tạo fake new AAB.
6. Sau sửa, kiểm **Changes ready to send for review** và gửi review khi Play yêu cầu.
7. Theo dõi submission activity; nếu cần appeal có căn cứ về quyết định sai, dùng official route với evidence.
8. Không tự publish trước approval, không gửi tiếp changes không cần thiết làm review queue phức tạp.

### 41.4. App bị Removed hoặc Suspended

1. Xác minh loại enforcement từ **Policy status** và official email, kiểm scope/regions/account effects.
2. Ngừng kế hoạch republish/automation có thể vi phạm tiếp chính sách.
3. Theo mức severity, báo compliance/security/legal owner và bảo vệ user data/backend.
4. Thu bằng chứng đã redact: issue, binary, SDK, declarations, actual behavior, provider state.
5. Nếu Removed, khắc phục **mọi** policy violations rồi theo compliant update flow Google cho phép.
6. Nếu Suspended, xem official appeal/support process và standing; không dùng lại suspended bundle hoặc tạo package mới để bypass.
7. Kiểm IAP/billing/availability effects và communication plan cho current users.
8. Chỉ thay trạng thái ticket khi Google xác nhận restored/appeal outcome, không tự tuyên đã khôi phục.

### 41.5. Pre-review checks cảnh báo quality nhưng không biết vì sao

1. Mở Publishing overview, chụp check ID/category/timestamp và impacted version/track.
2. Phân biệt required check vs noncritical warning có thể Proceed anyway.
3. Với crash/compatibility: mở pre-launch report/Android vitals, thiết bị/ABI/OS và release variant.
4. Reproduce bằng synthetic data, clear test environment, đúng source/artifact; không sử dụng production customer data.
5. Nếu issue thật, sửa code/manifest/SDK, upload new artifact khi cần và test lại.
6. Nếu false positive có căn cứ và Console cho phép, provide reason/evidence qua supported path, không auto override.
7. Theo Google, passing checks **không** là review approval; vẫn theo dõi formal review.
8. Ghi issue type và prevention test CI, không chấm PASS chỉ vì warning biến mất.

### 41.6. Staged rollout đang 5% và crash tăng

1. Xác nhận v310 package, track, rollout percent, start time và observed installed users.
2. Tính Android vitals đúng DAU, segment by affected device/OS/ABI; báo delay/uncertainty.
3. Nếu severity/quality gate vượt, **Halt staged rollout** theo Play supported controls.
4. Kiểm users đã nhận v310 vẫn có thể gặp lỗi; kích hoạt backend safe mitigation nếu có.
5. Lấy stack trace, R8 mapping/native symbols đúng build, tái hiện trên affected devices.
6. So source/dependency/backend flag changes từ v309→v310; fix theo root cause.
7. Build v311, test 309→311 và 310→311/offline/account isolation.
8. Resubmit/review/publish theo provider state; staged rollout lại với owner approval và monitoring.
9. Không tăng rollout để “có thêm data” khi đã có critical crash; không đóng incident cho đến khi impacted cohort được hỗ trợ.

### 41.7. Release đã 100%, phát hiện critical bug

1. Xác định fully rolled-out track nào, v310 là version cuối và đã tới bao nhiêu users.
2. Theo docs Google hiện hành, kiểm **fully rolled-out halt** khả dụng (ngoại trừ Internal test tracks).
3. Kiểm previous fully-live release v309 có tồn tại trên track không và có policy violations không.
4. Nếu eligible, dùng **Manage rollout → Halt rollout** theo quyền và incident owner approval.
5. Hiểu new/not-on-v310 users có thể được served v309, nhưng users đã cài v310 **không bị downgrade**.
6. Nếu first-ever track release hoặc prior policy-violating, không dùng previous-release halt; áp dụng mitigation/Play options khác phù hợp.
7. Fix-forward v311, kiểm v310 data migrations và server compatibility; không ép uninstall.
8. Theo dõi installation cohort, support tickets, provider statuses và test/mitigation outcomes trước closure.

### 41.8. Backend kill switch làm mất outbox hoặc báo ACK giả

1. Reproduce offline draft `FN-204` với operation `OP-310` pending; lưu snapshots/redacted logs.
2. Bật flag `sync_enabled=false` trong test environment và quan sát worker execution.
3. Verify **outbox/draft vẫn durable**, UI hiển thị `LOCAL_SAVED/QUEUED`, không tự `ACKED`.
4. Thử process death/restart, airplane mode và remote config unavailable.
5. Kiểm cancel WorkManager không xóa operation; server idempotency khi request đã tới nhưng ACK mất.
6. Kiểm session generation/owner ở transaction và backend khi resuming.
7. Fix Kotlin policy/repository/worker, rerun device + backend tests.
8. Đóng incident chỉ sau khi draft đã ACK hợp lệ hoặc user được thông báo trạng thái/chuyển tiếp đúng contract.

### 41.9. Cross-account note/ảnh xuất hiện sau logout/login

1. Xem là **SECURITY/PRIVACY incident**, ngừng mở rộng rollout; không chờ crash rate.
2. Dùng synthetic repro A→B, kiểm local DB, app-private files, cache, outbox và UI.
3. Kiểm backend resource authorization, tenant/account mapping và token re-use.
4. Không log raw note/ảnh/GPS hoặc refresh tokens; preserve only minimal redacted audit evidence.
5. Kiểm session generation **ngay trong repository transaction** và reject stale callbacks.
6. Cách ly affected data theo incident process, tránh xóa chứng cứ có giá trị điều tra mà không có quyền.
7. Build fix-forward version với migrations giữ data hợp lệ; test negative A→B và positive B saves.
8. Thông báo affected users theo privacy/legal policy; không tuyên fixed nếu chỉ một màn hình đã filter.

### 41.10. App hotfix v311 “đã publish” nhưng người dùng vẫn báo lỗi

1. Ghi device installed versionCode/cert, rollout track, Play App Signing identity, app backend config.
2. Kiểm user có thực sự cài v311 không, hay vẫn v310; staged updates có thể mất thời gian.
3. Với v311 user, xác minh stack/ANR/backend incident có cùng root cause không hoặc issue khác.
4. Kiểm migration v310→311, offline outbox, SQLite/Room schemas, attachments và account state.
5. Kiểm flags/remote config propagation, API version compatibility và server-side authorization.
6. Nếu v311 vẫn lỗi, containment tiếp theo theo severity, không chỉ báo “reinstall”.
7. Nếu v311 sạch, hỗ trợ v310 users còn lại bằng eligible updates/communication, không xóa drafts.
8. Đóng incident sau business oracles và support impact được giải, không chỉ khi Play status Published.

### 41.11. Signing/upload cert lỗi sau khi app bị review

1. So package ID, `versionCode`, upload certificate và Play App Signing certificate của app record.
2. Kiểm trusted CI keystore/alias/password access mà không in private secrets vào logs.
3. Phân biệt upload key mismatch với app signing key rotation/upgrade; không tự lấy debug key thay.
4. Nếu upload key mất/lộ, theo official **reset upload key** flow, bảo vệ/rotate credentials bị ảnh hưởng.
5. Không đổi `applicationId` nhằm tránh provider rejection, vì tạo app identity mới.
6. Kiểm OAuth/App Links fingerprints nếu Google Play signed APK được phát cho user.
7. Rebuild/reupload đúng artifact, giữ source SHA/review evidence và chạy upgrade tests.
8. Không tuyên bản đã public khi chỉ upload thành công.

### 41.12. Sau sự cố: postmortem không đổ lỗi cá nhân

1. Lập timeline dựa submission IDs, rollout start/percent/halt, crash alerts, support reports và backend deploys.
2. Ghi impact bằng đúng denominator/time windows; không bịa người dùng “được cứu” từ 5% cohort.
3. Trình bày hệ thống guardrail nào đã thiếu: pre-review checks không thể bắt mọi bug, QA chưa test migration, CI thiếu policy checks hoặc reviewer access.
4. Có root cause (code/SDK/permission/ops) và contributing factors độc lập.
5. Kiểm actions bảo toàn data, key/reviewer credential handling, account isolation và customer communications.
6. Đặt action owners, evidence/test gates và thời hạn nội bộ khả thi.
7. Cập nhật runbook, CI required tests, release checklist, on-call escalation và policy owner.
8. Theo dõi regression recurrence, không biến “đã viết postmortem” thành “incident đã hết”.

## 42. Tổng kết và nguồn tham khảo

- **Bắt đầu bằng phân loại:** Yêu cầu rà soát, lỗi build/delivery và lỗi trên máy user là ba luồng khác nhau; một sự cố có thể đi qua nhiều luồng.
- **Đọc bốn nơi có bằng chứng:** Publishing overview, Submission activity, Policy status, App content; đối chiếu Play release track/Android vitals khi liên quan.
- **Pre-review checks không bảo đảm formal review:** Một warning không được mặc định bỏ qua, một mandatory issue phải sửa trước publish.
- **Reviewer access là bài toán quyền đúng, không phải bypass:** Cung cấp account demo ít quyền qua protected App content, hướng dẫn MFA/OTP, video synthetic, không lộ customer/secret.
- **Rejected, Removed, Suspended khác nhau:** Rejected update thường để bản đã approved trước đó còn live; Removed/Suspended có hậu quả phân phối/tài khoản nghiêm trọng hơn và quy trình khắc phục riêng.
- **Sửa bản rejected không luôn tự resubmit:** Kiểm **Send for review** và submission ID/status, không chỉ cập nhật ticket.
- **Managed publishing giữ approved changes theo điều kiện**, có ngoại lệ về Internal test tracks, release notes, nâng staged rollout lên 100% và các loại changes khác.
- **Google review không có SLA 24 giờ chắc chắn:** Lập lịch buffer và không submit changes bừa khi review đang tiến hành.
- **Sau khi user đã cài, mọi hành động là containment:** Halt staged ngăn thêm eligible users, không gỡ ứng dụng v310 đã cài.
- **Google Play hỗ trợ halt fully rolled-out release có điều kiện:** Không áp dụng cho Internal test tracks, không dùng cho first release thiếu prior version hoặc prior version vi phạm policy; version trước có thể được served cho user chưa dùng bản bị halt.
- **“Served prior version” không phải tự downgrade:** Người đã cài v310 cần backend protection và fix-forward v311 khi phù hợp, test migration bảo toàn dữ liệu.
- **Android vitals dùng DAU cho user-perceived crash/ANR:** Đừng thay mẫu số bằng sessions hoặc event counts; xem cả overall và per-device threshold, biết reporting lag.
- **Bảo mật/dữ liệu là hard gate:** Một cross-account leak hoặc note mất không được bù bởi crash rate thấp hoặc nhiều test pass.
- **Offline outbox không bị xóa khi stop sync:** WorkManager tiếp tục tồn tại trên bản đã cài; account authorization và server ACK phải đúng ở boundary thực thi.
- **Hotfix là artifact mới có danh tính mới:** Kiểm source commit, AAB hash, versionCode, upload cert vs Play app signing cert, Play track ID, mapping và backend deployment.
- **QA phải test hai đường upgrade:** v309→v311 và v310→v311 có thể có schema/state khác nhau, cộng fresh install và process death/offline.
- **Release owner chỉ tiếp tục khi có provider + user outcome evidence:** `Published` không đồng nghĩa incident đã resolved.
- **Case study, mã và số liệu ở đây hoàn toàn mô phỏng:** FieldNotes, 60 test definitions, 26 bài tập, crash DAU và percentages không phải kết quả Android vitals/Play Console thật.
- **Hoàn thành STEP 4 chỉ là viết và đọc lại tài liệu:** Chưa chạy Content QA/refactor STEP 6, Android build/device tests hoặc thao tác trên Play Console thật.

Câu hỏi để chốt một incident phát hành: **“Đã bảo vệ ai chưa nhận bản lỗi, đã bảo vệ ai đang cài bản lỗi, đã sửa đúng yêu cầu Google và đã có bằng chứng Android/backend rằng sự cố không còn gây hại hay chưa?”** Nếu thiếu một vế, chưa đủ cơ sở tuyên hoàn tất.

### 42.1. Tài liệu Google Play: rà soát, chính sách và phát hành

- Google Play Console Help — [Control when app changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654).
- Google Play Console Help — [About your submission activity](https://support.google.com/googleplay/android-developer/answer/17118609).
- Google Play Console Help — [Detect app issues early with pre-review checks](https://support.google.com/googleplay/android-developer/answer/14807773).
- Google Play Console Help — [Prepare your app for review](https://support.google.com/googleplay/android-developer/answer/9859455).
- Google Play Console Help — [Check your app’s policy status](https://support.google.com/googleplay/android-developer/answer/9842754).
- Google Play Console Help — [Enforcement Process](https://support.google.com/googleplay/android-developer/answer/9899234).
- Google Play Console Help — [Managing Policy Violations and Appeals](https://support.google.com/googleplay/android-developer/answer/9899142).
- Google Play Console Help — [Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348).
- Google Play Console Help — [Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).
- Google Play Console Help — [Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429).
- Google Play Console Help — [Set up open, closed, or internal testing](https://support.google.com/googleplay/android-developer/answer/9845334).
- Google Play Console Help — [Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878).
- Google Play Console Help — [Manage permissions for your app](https://support.google.com/googleplay/android-developer/answer/9214102).
- Google Play Console Help — [Data safety requirements](https://support.google.com/googleplay/android-developer/answer/10787469).
- Google Play Console Help — [Google Play policy centre](https://play.google.com/about/developer-content-policy/).
- Google Play Console — [Publishing overview product guide](https://google.play/business/publishingoverview/).
- Google Play Console — [Policy status product guide](https://google.play/business/policystatus/).
- Google Play Developer API — [Publishing API overview](https://developers.google.com/android-publisher).

### 42.2. Android Developers: debug, vitals và bảo vệ dữ liệu

- Android Developers — [Android vitals overview](https://developer.android.com/google/play/vitals).
- Android Developers — [Crashes and user-perceived crash rate](https://developer.android.com/google/play/vitals/crash).
- Android Developers — [ANRs and user-perceived ANR rate](https://developer.android.com/topic/performance/vitals/anr).
- Android Developers — [Diagnose and fix crashes](https://developer.android.com/topic/performance/vitals/crash).
- Android Developers — [Android app quality](https://developer.android.com/quality/technical).
- Android Developers — [Shrink, obfuscate, and optimize](https://developer.android.com/build/shrink-code).
- Android Developers — [Sign your app](https://developer.android.com/studio/publish/app-signing).
- Android Developers — [Version your app](https://developer.android.com/studio/publish/versioning).
- Android Developers — [Android App Bundle](https://developer.android.com/guide/app-bundle).
- Android Developers — [Bundletool](https://developer.android.com/tools/bundletool).
- Android Developers — [Configure build variants](https://developer.android.com/build/build-variants).
- Android Developers — [Build from command line](https://developer.android.com/build/building-cmdline).
- Android Developers — [Android Studio Logcat](https://developer.android.com/studio/debug/logcat).
- Android Developers — [Inspect your app’s memory](https://developer.android.com/studio/profile/memory-profiler).
- Android Developers — [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- Android Developers — [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [Request runtime permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Privacy and security](https://developer.android.com/privacy-and-security).
- Android Developers — [App data and file storage](https://developer.android.com/training/data-storage).
- Android Developers — [App data backup](https://developer.android.com/identity/data/autobackup).
- Android Developers — [Android Developers performance documentation](https://developer.android.com/topic/performance).
- Android Developers — [Testing Android applications](https://developer.android.com/training/testing/fundamentals).
- Android Open Source Project — [Diagnosing native crashes](https://source.android.com/docs/core/tests/debug/native-crash).

### 42.3. Chuẩn và thực hành kiểm thử bảo mật

- OWASP — [Mobile Application Security Verification Standard](https://mas.owasp.org/MASVS/).
- OWASP — [Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
- OWASP — [MASVS data storage](https://mas.owasp.org/MASVS/controls/MASVS-STORAGE/).
- OWASP — [MASVS authentication and authorization](https://mas.owasp.org/MASVS/controls/MASVS-AUTH/).
- IETF RFC Editor — [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
