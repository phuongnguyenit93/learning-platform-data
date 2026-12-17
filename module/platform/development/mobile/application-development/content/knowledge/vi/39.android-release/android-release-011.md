# Lập phương án dừng rollout, sửa nhanh và hỗ trợ người dùng

> **Chương:** Phát hành Android  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền, dữ liệu ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng khi cần.  
> **Phạm vi:** ứng cứu một bản Android vừa phát hành có sự cố: **dừng phân phối**, **giảm tác động đối với phiên bản đã cài**, **tạo và phát hành hotfix**, **hỗ trợ người dùng** và **đo xác nhận phục hồi**. Những con số và nhân vật trong thực hành RC-08 là dữ liệu **giả định**, không phải log Play Console hay hoạt động phát hành thật.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích staged rollout, halted staged release, halted fully rolled-out release, app đã cài và *rollback* theo từng lớp.
2. Biết Google Play có thể **dừng một số bản đã rollout 100%** theo điều kiện hiện hành, và vì sao thao tác đó vẫn **không downgrade app đang chạy**.
3. Phân biệt việc dừng phân phối qua Play với tắt feature flag, khoá server operation, thay đổi backend, hotfix APK/AAB và hướng dẫn hỗ trợ người dùng.
4. Xây ma trận **P0/P1/P2**, điều kiện HALT, xử lý sự cố bảo mật/dữ liệu, quyền dừng rollout, đường escalation và người chịu trách nhiệm.
5. Xác định số mẫu và mẫu số chính xác cho crash/ANR, mất bản nháp, lỗi sync và hỗ trợ khách hàng; tránh cộng gộp những cohort khác nhau.
6. Sử dụng Android vitals, crash reports, Play release status, metrics app/backend và support tickets mà không coi dữ liệu chưa về là bằng chứng an toàn.
7. Phân biệt **ngưỡng nội bộ cho canary** với **bad-behavior thresholds của Android vitals**; không áp ngưỡng toàn app lên cohort 30 phút.
8. Lập phương án kill switch/feature flag với safe default, TTL, offline path, quyền author và rollback rehearsal; nhận biết các thay đổi không thể đảo.
9. Bảo vệ offline drafts, Room/SQLite migration, outbox, `opId`, `revision` và `accountScope` khi cập nhật liên tục.
10. Giữ backend tương thích với app cũ/đã phát hành; server authz là điểm kiểm soát tối hậu, không được giao cho UI flag.
11. Thiết kế hotfix cùng package ID, **versionCode cao hơn**, signing tương thích, không cắt bỏ kiểm thử quan trọng vì áp lực thời gian.
12. Dùng Play internal/closed test và staged update đúng thứ tự, kiểm Play App Signing, track approval và release status.
13. Đánh giá khả năng Play Console Recovery tools và Play In-App Updates, nắm điều kiện và giới hạn trước khi hứa “bắt mọi máy lên bản mới ngay”.
14. Lập playbook riêng cho Play, alternative store, direct APK/MDM, thiết bị offline và user đã cài bản lỗi.
15. Thu thập tối thiểu dữ liệu ticket hỗ trợ, viết thông báo minh bạch không hứa điều không thể và có phương án hỗ trợ trường hợp cần giữ dữ liệu.
16. Phân tích một tình huống nhiều cohort, nhiều lần đo có các bản `520199`, `520200`, `520201`, tính tỷ lệ và quyết định **HALT / HOLD / ELIGIBLE_FOR_CANARY**.
17. Viết bảng trách nhiệm, báo cáo tình hình, postmortem và điều kiện khép incident dựa trên evidence thực.

## 1. Sự cố mở đầu: “Dừng release” nghĩa là dừng điều gì?

Ứng dụng giả định **Phiếu hiện trường** cho nhân viên ghi phiếu, chụp ảnh và lưu bản nháp offline. Bản `5.2.0` đã bắt đầu rollout Google Play 10%. Trong buổi sáng, nhóm thấy crash tăng khi mở **bản đồ offline**, một số người báo phiếu “chưa đồng bộ”, còn bộ phận hỗ trợ nhận nhiều phản ánh đăng nhập chậm.

Release manager bảo “rollback ngay”. Nhưng câu hỏi kỹ thuật là:

- Dừng cho **người chưa cài** nhận thêm `5.2.0`?
- Ngăn người **đã cài `5.2.0`** mở đường tính năng bị lỗi?
- Khôi phục một DB đã migrate sang schema mới?
- Đưa phiên bản **mới** `5.2.1` sửa lỗi đến máy đã update?
- Hỗ trợ user **đang offline** và không thể nhận server feature flag?
- Ngăn backend nhận operation sai mà không làm mất bản nháp/transaction?
- Hướng dẫn người dùng lúc chưa có hotfix mà không bắt họ gỡ app?

Những việc này có **chủ sở hữu, tốc độ, khả năng đảo ngược và rủi ro khác nhau**. Đóng incident chỉ khi tất cả nhóm ảnh hưởng đã có đường xử lý, không chỉ khi nút *Halt rollout* hiện thành công.

## 2. Từ điển trạng thái: artifact, release, thiết bị và dữ liệu

| Lớp | Ví dụ trạng thái | Bằng chứng thực |
|---|---|---|
| Source/artifact | `BUILT`, `SIGNED`, `TESTED`, `APPROVED` | SHA commit, AAB digest, signer, CI/tests |
| Play Console | `IN_REVIEW`, `STAGED_10_PERCENT`, `HALTED`, `FULLY_RELEASED` | Console/Publishing API, track, thời điểm |
| Thiết bị | `OLD_INSTALLED`, `BAD_INSTALLED`, `HOTFIX_INSTALLED` | VersionCode do app/Play/device ghi, không suy từ rollout % |
| Kill switch | `CONFIG_ISSUED`, `ACKNOWLEDGED`, `NOT_OBSERVED` | Config version + client event nếu có telemetry |
| Domain data | `LOCAL_PENDING`, `SYNCED_WITH_RECEIPT`, `CONFLICT`, `UNKNOWN_OUTCOME` | DB/outbox, server ledger, revision |
| Support | `NEW`, `TRIAGED`, `WORKAROUND_SENT`, `FIX_AVAILABLE`, `RESOLVED` | Ticket và xác nhận khách hàng, không phải push sent |

**Một Play release bị `HALTED` không chuyển mọi dòng thiết bị từ `BAD_INSTALLED` về `OLD_INSTALLED`.** Một email gửi đi không tự biến support ticket thành resolved. Một request HTTP timeout không khẳng định server chưa commit.

## 3. Staged rollout: phần trăm được chọn không phải số máy đã cập nhật

Google Play cho phép phân phối **bản cập nhật** theo tỷ lệ người dùng được chọn. Trong staged rollout, chỉ một phần người dùng đủ điều kiện thấy/nhận phiên bản; quá trình cài thực tế phụ thuộc Play, mạng, thiết bị và thời điểm. Đây là cập nhật, **không phải cơ chế staged publishing phiên bản đầu tiên** theo cùng mô hình. <https://support.google.com/googleplay/android-developer/answer/6346149>

- `10%` là **mức phân phối của track**, không phải khẳng định chính xác 10% tổng MAU đã cài.
- Người dùng đã được cập nhật **có thể giữ phiên bản lỗi sau khi dừng**.
- Tăng tỷ lệ từ 10% lên 25% tạo **phạm vi ảnh hưởng bổ sung**, phải qua gates trước khi ramp.
- Khi halt và resume một staged release, Play ghi nhận **cùng tập người dùng được chọn** theo quy tắc của rollout; đừng nhầm điều đó với việc mọi máy đã update.
- Bản phát hành mới xen giữa rollout cũ có quy tắc chọn cohort cần kiểm Play Console tại thời điểm phát hành.
- Người dùng không nhất thiết nhận được một thông báo rõ rằng họ thuộc staged rollout.

**Cần lấy hai số tách biệt:** số người/thiết bị *eligible/assigned* trong kế hoạch phân phối và số cài/active users thực sự **được quan sát**; không cộng chúng rồi gọi là “affected users”.

## 4. Dừng staged rollout qua Play Console

Hướng đi cho **một bản cập nhật** đang rollout theo tỷ lệ:

1. Người có quyền phù hợp vào **Play Console**, chọn đúng app và track (Production, Open/Closed test theo release hiện hành).
2. Mở **Releases** trong trang track.
3. Dưới bản đang phát hành, dùng **Manage rollout → Halt rollout** (giao diện có thể thay đổi).
4. Xác nhận thao tác; ghi release/versionCode/track, người thao tác, timestamp và trạng thái Play Console nhận được.
5. Không tăng tỷ lệ/resume cho tới khi incident owner chấp thuận.
6. Sau halt, tiếp tục **tìm thiết bị đã cài** và áp dụng mitigation/hotfix/support.

Theo Google Play, halt staged rollout giúp **ngăn thêm người** nhận phiên bản trong đợt rollout đó; **người đã nhận vẫn giữ nó**. Đọc [Play Console Help: Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).

**Không giả một nút nhấn đã hoàn tất ngay mọi thứ**: kiểm lại track state, release details, audit log và dữ liệu distribution theo khả năng provider. Dữ liệu thống kê có độ trễ; không lấy một đồ thị trống trong 5 phút làm xác nhận zero new installs tuyệt đối.

## 5. Trường hợp 100%: Google Play cũng có cơ chế halt bản đã phát hành đầy đủ

Tài liệu Google Play hiện tại mô tả **Halt a fully rolled-out release**: có thể dừng một bản đã rollout **100%** ở những track được hỗ trợ, ngăn phiên bản bị dừng tiếp tục được cung cấp cho người mới/người chưa cập nhật; một bản **trước đó đã live đầy đủ** có thể được Play đưa lại làm bản cung cấp cho người đủ điều kiện. <https://support.google.com/googleplay/android-developer/answer/16285429>

**Điều kiện/giới hạn quan trọng:**
- Không áp dụng cho **internal test tracks** theo mô tả hiện hành.
- Không dừng được **bản đầu tiên của một track** nếu không có bản trước làm lựa chọn thay thế.
- Bản trước **vi phạm policy** không thể dùng để thay thế.
- Nếu phiên bản lỗi đã được cài rộng rãi, dừng phân phối có thể ít hiệu quả vì các máy đó **vẫn chạy phiên bản lỗi**.
- Cần kiểm track UI/API và provider policy thực tế trước khi hứa công cụ có sẵn trong một tài khoản cụ thể.
- **Đưa bản cũ trở lại cho người chưa nhận** khác hẳn **downgrade bản đã cài**. Không hứa Play tự gỡ bản mới khỏi user device.

Điều này khác một quy tắc cũ “100% rồi thì không thể halt”: với Google Play hiện tại, câu đó **quá tuyệt đối**. Nhưng vẫn **không có một nút rollback binary/data đã cài trên hàng nghìn máy**.

## 6. Năm lớp “rollback” thường bị trộn

| Lớp | Có thể làm gì | Không thể hứa |
|---|---|---|
| Play distribution | Halt staged/full release theo điều kiện, thay artifact phục vụ người chưa update | Tự động hạ mã phiên bản máy đã cài |
| Remote UI flag | Tắt tuyến tính năng, đổi renderer/CTA trên app nhận config | Chạy trên máy offline/chưa mở app |
| Backend kill switch | Từ chối/giảm một operation, tăng an toàn ở server | Tự sửa DB local hoặc giao diện đã crash trước fetch |
| Hotfix Android | Tạo phiên bản **mới** với versionCode cao hơn, sửa lỗi và update | Gọi đó là reinstall phiên bản cũ mà không nâng code |
| Data recovery | Restore/reconcile với receipts/backups/chính sách | Dùng feature flag khôi phục bytes bị destructive DB migration xóa |

**Halt distribution là containment, không phải rollback state**. Khi soạn runbook, tên action phải xác định lớp nào chịu tác động và cohort nào không được xử lý.

## 7. Bản đồ vùng ảnh hưởng và chuỗi hành động

~~~mermaid
flowchart TD
    A["Crash/ANR/data incident trên bản mới"] --> B{"Có rủi ro mất dữ liệu / lộ dữ liệu?"}
    B -->|"Có"| C["P0: cô lập tác động + bảo toàn evidence + security/data lead"]
    B -->|"Chưa/Không"| D["Triage theo severity và affected cohort"]
    C --> E["Halt Play distribution nếu khả dụng"]
    D --> E
    E --> F["Server kill switch / safe feature fallback"]
    F --> G{"Bản đã cài có nhận được mitigation?"}
    G -->|"Có"| H["Đo ACK, không coi flag issued = applied"]
    G -->|"Không/offline"| I["Hướng dẫn safe offline path + ưu tiên hotfix"]
    H --> J["Sửa mã, test in-place upgrade, build signed AAB"]
    I --> J
    J --> K["Internal/closed testing và reviews"]
    K --> L{"Hard gates + evidence đầy đủ?"}
    L -->|"Không"| M["HOLD/BLOCK, sửa/retest"]
    L -->|"Có"| N["Controlled hotfix rollout + theo dõi"]
    N --> O["Support xác nhận + postmortem + close"]
~~~

Không thực hiện **backend write kill** chỉ để tăng availability nếu hành vi domain yêu cầu receipt/authorization đúng. Ví dụ có thể tạm khóa lệnh “Hoàn tất phiếu” nhưng vẫn để app **lưu nháp cục bộ** và hiển thị `PENDING`; người dùng không được thấy “Đã đồng bộ” giả.

## 8. Ưu tiên xử lý: P0/P1/P2 cần tiêu chí theo nghiệp vụ

| Mức | Ví dụ | Quyết định mặc định |
|---|---|---|
| **P0 / Security & integrity** | Cross-account access, mất offline drafts, double charge/submit, key leakage, không thể xác định ai bị ảnh hưởng | **Halt + incident response ngay**, bảo vệ dữ liệu/forensic evidence, chặn server operation sai khi cần |
| **P1 / Major disruption** | Crash khi mở màn bắt buộc, ANR tăng mạnh trong cohort, người dùng không thể hoàn thành công việc trọng yếu | Halt hoặc giữ rollout theo approved policy; mitigation/hotfix ưu tiên, support cập nhật |
| **P2 / Limited regression** | Lỗi hiển thị phụ, workaround an toàn, không ảnh hưởng dữ liệu/authorization | Giữ tỷ lệ hiện tại nếu có evidence và owner, sửa trong release tiếp |
| **P3 / Cosmetic** | Text/spacing ít tác động | Backlog/kiểm ảnh hưởng, không tự nâng cấp severity |

Một P0 **không** được chuyển thành P2 chỉ vì tỷ lệ xảy ra thấp; 1 trường hợp lộ dữ liệu xác thực có thể đủ dừng. Ngược lại, chỉ một stacktrace chưa rõ mẫu số cần **triage**, không tự suy mọi device bị ảnh hưởng.

## 9. Bộ chỉ huy incident: vai trò và quyền quyết định

| Vai trò | Quyết định/chứng cứ sở hữu | Không được tự làm |
|---|---|---|
| Incident Commander | Severity, timeline, bridge, quyết định pause/continue theo policy | Tự “đóng sự cố” khi chưa đủ evidence |
| Release Manager | Play track, halt/resume, versionCode, rollout plan, Console approvals | Phát hành hotfix chưa QA/signature |
| Android Lead | Tái hiện, source fix, app lifecycle/ABI/Room, QA matrix | Dọn sạch dữ liệu trên máy khách để chữa crash |
| Backend/Data Lead | Feature switch server, ledger, authz, schema compatibility, replay | Mark all pending ACKED không receipt |
| QA Lead | Test matrices, sample sizes, run IDs, release gate PASS/BLOCK | Đổi `NOT_RUN` thành PASS |
| Security/Privacy | Cross-account/secret/PII incident, logs retention, disclosure obligations | Gửi raw PII vào public incident chat |
| Support Lead | Intake/ticket categories, user communication, escalation và xác nhận khắc phục | Hứa ETA/khôi phục dữ liệu khi chưa có chứng cứ |
| SRE/Observability | Crash/ANR dashboards, alerts, canary monitoring, data delays | Dựa vào alert im lặng làm “0 errors” |

**Một người có thể kiêm nhiều vai**, nhưng incident cần chỉ rõ ai có quyền **halt/resume** thực tế trong Play Console, ai có quyền đổi remote config, ai ký hotfix và ai xác nhận người dùng đã phục hồi.

## 10. Mỗi thao tác phải có log có thể kiểm tra

Tối thiểu một action record:

~~~yaml
incident_id: "MOB-REL-08"
source: "PLAY_CONSOLE"
action: "HALT_STAGED_ROLLOUT"
package: "com.example.field"
track: "production"
affected_version_code: 520200
requested_at: "2026-12-15T08:22:00+07:00"
requested_by_role: "ReleaseManager"
approval_role: "IncidentCommander"
observed_provider_state: "HALTED"
provider_state_checked_at: "2026-12-15T08:24:00+07:00"
evidence_ref: "internal-redacted-audit-id"
notes: "Stops new delivery; installed 520200 remains"
~~~

Đây là **dữ liệu minh họa**, không tạo file YAML khác trong workspace. Log không nên chứa thông tin định danh khách hàng, email, authentication tokens, signing secrets hoặc chi tiết bảo mật đang điều tra.

## 11. Crash/ANR metrics: định nghĩa đúng tử số, mẫu số

Google Play Android vitals định nghĩa **user-perceived crash rate** là tỷ lệ *daily active users theo device/day* có ít nhất một crash khi dùng app; **user-perceived ANR rate** là tỷ lệ tương tự cho ANR được coi là user-perceived theo quy định Vitals.

| Chỉ số | Tử số | Mẫu số | Không được nhầm |
|---|---|---|---|
| User-perceived crash rate | Unique device-day active có ≥1 crash loại này | Daily active device-days trong cùng phạm vi/ngày | Crash event count / session count |
| User-perceived ANR rate | Unique device-day active có ≥1 user-perceived ANR | Active device-days trong cùng phạm vi/ngày | Mọi ANR events |
| Crash events | Tổng events có thể nhiều/user | Không tự có denominator là users | Crash rate theo người dùng |
| Affected version share | Số máy đã cài/được quan sát có version lỗi | Tập thiết bị định nghĩa rõ | Rollout% trong Play |
| Feature flag ack coverage | App/installation đã report đúng flag version | Nhóm **reachable/eligible** tương ứng | Config sent = config applied |
| Support ticket volume | Số ticket/ticket categories | Tickets có thể nhiều/user | Unique affected users |
| Data integrity violations | Dữ liệu mất/owner leak/duplicate server effects | Ledger/DB verified operations | “0 logs” = an toàn |

**Nguồn chính thức:** [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash), [ANRs](https://developer.android.com/google/play/vitals/anr) và [Play Console: Monitor technical quality](https://support.google.com/googleplay/android-developer/answer/9844486). Các con số trên cần cohort/time windows đồng nhất; một người có nhiều crash chỉ tính **một** vào tử số user-perceived crash rate của ngày theo device.

## 12. Ngưỡng Play là cảnh báo khám phá sản phẩm, không phải hotfix go/no-go tự động

Tại thời điểm bài này được soạn, tài liệu Android vitals nêu các ngưỡng **bad behavior**:

| Android vitals core metric | Tổng thể | Theo từng mẫu thiết bị |
|---|---:|---:|
| User-perceived crash rate | **≥1,09%** daily active users | **≥8%** cho một device model |
| User-perceived ANR rate | **≥0,47%** daily active users | **≥8%** cho một device model |

Đây là ngưỡng có thể ảnh hưởng **khả năng được khám phá/hiển thị trên Google Play**. Chúng **không** thay chỗ cho tiêu chí nội bộ P0, dữ liệu, UX, có thể khác về time-window, sampling, reporting delay và cohort.

Ví dụ tổ chức có thể quy định **halt canary** khi crash >1,5% hoặc ANR >0,6% trong một cohort đã có **đủ mẫu**. Đó là **ngưỡng ví dụ của tổ chức**, không phải tiêu chuẩn Android bắt buộc. Một bằng chứng data leak vẫn HALT dù crash=0,1%.

## 13. Kỷ luật so số liệu: cohort, phiên bản, vùng và độ trễ

Trước khi so crash của `5.1.9` với `5.2.0`, cần xác định:

- Cùng hay khác tập **device tier** (low-RAM, flagship), Android API và ROM?
- Có cùng khoảng thời gian/ngày, cách tính **active devices** và timezone?
- Cùng đường `mapOffline` hay bản cũ ít người mở tính năng hơn?
- Play staged sampling tạo cohort ngẫu nhiên theo release nhưng **installed/active subset** có selection bias.
- Client crash reporter có gửi event khi offline không? Event đến trễ có thuộc ngày đo khác?
- VersionName có thể trùng giữa flavors/kênh; ưu tiên **versionCode + channel + build ID**.
- Android vitals và SDK crash analytics có coverage/consent/processing **khác nhau**.
- Có tài khoản/test bots/MDM excluded khỏi production metric hay không?
- Crash cluster có root cause chung không, hay chỉ là triệu chứng?
- Alert 10 phút có thể hữu ích dừng canary, nhưng không được gọi là Android vitals daily bad behavior rate.

**Không lấy 18 crashes/1.800 người đã ACK flag ở 30 phút sau so trực tiếp với 96/2.400 active một ngày** để tuyên flag chữa 75% crash; điều kiện thời gian và khả năng reach không tương đương.

## 14. Một bộ điều khiển có thể dùng để giảm lỗi ngay nhưng có giới hạn

| Công cụ | Phản ứng nhanh khi | Có tác dụng khi offline? | Rủi ro |
|---|---|---|---|
| **Halt Play staged release** | Còn người chưa tải bản lỗi | Không sửa máy đã cài | Giảm blast radius, không gỡ bad version |
| **Halt Play full release (nếu đủ điều kiện)** | Lỗi nghiêm trọng sau 100%, có eligible previous version | Không sửa máy đã cài | Không khả dụng cho một số track/release |
| **Remote config flag** | Client có sẵn nhánh fallback và fetch/ACK config | **Không bảo đảm** | Offline/stale config/app crash trước fetch |
| **Backend disable endpoint** | Ngăn effect nguy hiểm trước server commit | Không tác động ngay lệnh chỉ local | Cần giữ outbox/receipt semantics |
| **Read-only server mode** | Đang điều tra consistency/authz | Client offline vẫn ghi local nếu policy cho | Queue tăng, support phải minh bạch |
| **Hotfix versionCode mới** | Bug client cần binary/code thay đổi | Cần đường cập nhật | Review/distribution delay và rollout riêng |
| **Force-update prompt (nếu đủ điều kiện)** | Đã có **bản tốt mới** tương thích | Cần Play/online và user tương tác | Không tự rollback, có exceptions |
| **Support workaround** | Người dùng cần làm việc trước hotfix | Có thể offline nếu đã cài fallback | Không được yêu cầu xóa app data vô cớ |

Trong tình huống crash do đoạn code được thực thi **trước khi lấy config**, một remote switch gửi từ server có thể **không có cơ hội chạy**. Khi đó cần safe default đã nhúng vào binary, server mitigation ở điểm có thẩm quyền và hotfix chính thức.

## 15. Định nghĩa “kill switch an toàn” ở mức domain

Giả sử feature **Bản đồ ngoại tuyến nâng cao** không thiết yếu để hoàn thành phiếu. Một kill switch tốt có:

- **Phạm vi:** `map_advanced_enabled`, chỉ ảnh hưởng renderer/tác vụ đọc tùy chọn, **không** xóa draft, outbox, DB tables.
- **Authority:** flag service được bảo vệ bởi IAM, owner/phê duyệt/audit; client không gửi giá trị để vượt server authz.
- **Targeting:** app version, device tier, Android API, region khi cần, có ràng buộc privacy.
- **Safe fallback:** UI có luồng xem phiếu không bản đồ và nút tải lại khi hợp lệ.
- **TTL/cache:** có chính sách cho config cũ khi offline; tránh dùng flag đã hết hạn để cho phép operation nhạy cảm.
- **Observability:** config version/decision/ack và client branch được ghi theo privacy policy; `issued` khác `applied`.
- **Idempotence:** nhận cùng config hai lần không gây double navigation/work enqueue.
- **Reversibility:** rehearsal bật/tắt và behavior khi app foreground/background/cold-start.
- **Release compatibility:** máy `5.1.9` không biết key mới phải có behavior an toàn; backend không được giả tất cả clients đã update.

**Kill switch nên mặc định chặn tính năng đang lỗi ở bản bị ảnh hưởng khi không thể xác minh flag**, nhưng chính sách default còn tùy rủi ro: một flag hiển thị không giống flag kiểm tra authorization. Server vẫn phải kiểm authz dù UI đang tắt tính năng.

## 16. Kotlin: feature policy tách khỏi UI và không gửi side effect hai lần

Ví dụ pure Kotlin minh họa việc quyết định có mở bản đồ offline nâng cao hay không:

~~~kotlin
data class MapSafetyPolicy(
    val affectedVersionCode: Long,
    val disableAdvancedMap: Boolean,
    val policyRevision: Long,
    val sourceVerified: Boolean
)

enum class MapAvailability {
    ADVANCED_ALLOWED,
    FALLBACK_ONLY
}

fun decideMapMode(
    runningVersionCode: Long,
    policy: MapSafetyPolicy?
): MapAvailability {
    if (policy == null || !policy.sourceVerified) {
        // Hành vi safe cho phiên bản đang bị điều tra.
        return if (runningVersionCode == 520200L) {
            MapAvailability.FALLBACK_ONLY
        } else {
            MapAvailability.ADVANCED_ALLOWED
        }
    }

    return if (
        runningVersionCode == policy.affectedVersionCode &&
        policy.disableAdvancedMap
    ) {
        MapAvailability.FALLBACK_ONLY
    } else {
        MapAvailability.ADVANCED_ALLOWED
    }
}
~~~

**Lưu ý quan trọng:** Đoạn code này là **logic mẫu** để review. Nó không thay thế SDK remote-config, không xác minh chữ ký config, không giải quyết first-launch bug và **không thể được thêm từ xa vào binary đã cài** nếu client chưa có từ trước. `sourceVerified` phải dựa vào code tin cậy/transport/policy thực, không cho caller tự đặt `true`.

**Một crash xảy ra trước lời gọi `decideMapMode` sẽ không được chặn**. Khi có incident, kiểm call graph, startup order và các tác vụ background đã lên lịch; cần hotfix nếu code lỗi chạy trước điểm kiểm flag.

## 17. Client config ACK không phải kết quả nghiệp vụ

Một event telemetry có thể là:

~~~json
{
  "event": "feature_policy_applied",
  "appVersionCode": 520200,
  "policyRevision": 12,
  "feature": "map_advanced_enabled",
  "effectiveValue": false,
  "status": "APPLIED",
  "observedAtUtc": "2026-12-12T02:30:00Z",
  "scope": "pseudonymous-installation"
}
~~~

`observedAtUtc` trong log minh họa khác timezone ngày địa phương; phải convert có ý thức. Không đưa stable device IDs, phone number, precise location hoặc raw ticket content vào event. Với privacy/consent limitations, **tỷ lệ ACK đo được** có thể thấp hơn tỷ lệ thực sự áp dụng; điều này cần nêu trên dashboard.

Các mức riêng biệt:
1. `CONFIG_PUBLISHED` ở server.
2. `FETCH_ATTEMPTED` ở client.
3. `FETCH_SUCCEEDED` và signature/TTL hợp lệ.
4. `POLICY_APPLIED` vào luồng UI.
5. `USER_COMPLETED_TASK` không crash.
6. `DOMAIN_OPERATION_ACKED` có server receipt khi là thao tác ghi.

Không được suy từ mức 1 → 6. Đặc biệt, **tắt nút “Hoàn tất”** chỉ giảm thao tác UI; backend vẫn phải xác minh token/owner và trạng thái phiếu.

## 18. Backend mitigation: chặn hậu quả không làm mất lệnh chờ

Khi có bằng chứng thao tác **server write có thể sai**, backend có thể:
- Tạm **reject** những operation cụ thể bằng typed error `SERVICE_TEMPORARILY_UNAVAILABLE`, có `Retry-After` phù hợp.
- Giữ authz/idempotency ledger và status ACK của operation đã commit.
- Đặt một số endpoint **read-only** trong khi kiểm consistency.
- Tạm dừng async consumer của một queue khi cần bảo toàn thứ tự/uniqueness, không xóa message.
- Chỉ invalidate token/session khi có nguy cơ bảo mật thực, với tác động login/support được đánh giá.
- Đảm bảo app cũ nhận error thuộc contract và không tự biến `FAILED_RETRYABLE` thành `SYNCED`.
- Có runbook để bật trở lại với rate-limit/replay và theo dõi số queued operations.

Không dùng backend switch để đánh dấu toàn bộ outbox pending như đã gửi xong. Phải có **server receipt có thể xác minh** hoặc reconciliation theo `(account, opId, bodyHash, expectedRevision)`.

## 19. Hai trường hợp đối nghịch: dừng writes và giữ offline drafts

| Rủi ro | Hành động an toàn | Lỗi thường gặp |
|---|---|---|
| Server đang commit sai dữ liệu | Reject mutation path ở server, giữ receipt cho đã-commit | Cho queue worker gửi lại bằng opId mới |
| App UI báo thành công dù mới lưu local | Sửa label, giữ outbox PENDING, cho retry sau | Đổi PENDING→ACKED chỉ để ẩn cảnh báo |
| Token A logout, B login | Stop A collectors/worker, scope cache/account, verify backend authz | Cho B thấy phiếu A từ cache |
| Conflict rev7/rev8 | Hiện conflict/rebase policy; giữ local draft | Ghi đè version mới mù quáng |
| Device offline | Lưu draft vào DB transaction nếu tính năng vẫn cho phép | Bắt user uninstall/reinstall để khắc phục |
| DB migration destructive | Không disable data migration checks; phương án repair/backup | Bật destructive fallback để app hết crash |

**Dữ liệu offline có thể là bản sao duy nhất** của công việc người dùng chưa gửi lên server. Mọi hướng dẫn support “xóa dữ liệu app để thử lại” cần bị loại khỏi kịch bản mặc định.

## 20. Hotfix không phải “revert về AAB cũ” ở cùng versionCode

Để **sửa máy đã cài bản lỗi** qua cơ chế update thông thường:

- Giữ `applicationId` để update cùng app, ví dụ `com.example.field`.
- Giữ **app-signing certificate/lineage tương thích** với phiên bản đã cài.
- Tăng `versionCode` theo chính sách Android/Play. Ví dụ `520199` (tốt cũ) → `520200` (lỗi) → **`520201` (hotfix)**.
- `versionName` có thể thành `5.2.1`, nhưng **versionCode** mới là mã thứ tự cập nhật.
- Nếu chỉ revert source logic về một implementation cũ, **vẫn build artifact mới** và chứng minh nó đọc được dữ liệu/schema đã được binary lỗi ghi.
- Kiểm hotfix nâng cấp từ **cả bản tốt cũ** và **bản lỗi**: cohort chưa cập nhật cũng có thể nhảy trực tiếp lên hotfix.
- Đưa hotfix qua signing AAB upload và Play App Signing; kiểm APK đến thiết bị có đúng app signer.

**Không chỉ tải AAB `520199` lên track có người đã cài `520200` rồi kỳ vọng hệ thống hạ code về 520199.** Dừng bản 100% có thể đưa bản cũ trở lại cho những người chưa có bản lỗi, **không phải downgrade hàng loạt**.

## 21. Những lớp hotfix có thể triển khai khác nhau

| Biện pháp | Thường cần app binary mới? | Điều kiện/giới hạn |
|---|---|---|
| Backend rejects malicious writes | Không | Server kiểm authz và có typed response |
| Remote flag tắt UI đã có fallback | Không, nếu client đã chứa code flag | Cần fetch, validation, offline default |
| Đổi server response compatibility | Không nếu contract giữ | Old/new app cùng tồn tại |
| Sửa Kotlin crash code | **Có** | Build/test AAB, versionCode tăng |
| Thay Room schema migration | **Có**, có thể cần repair/forward migration | Không xóa dữ liệu chưa sync |
| Sửa native library `.so` thiếu ABI | **Có** | Repackage/test ABI/page size |
| Sửa notification permissions/manifest | Thường **có** | Android OS behavior/target SDK |
| App data đã xóa bởi migration | Không thể chỉ bằng hotfix UI | Recovery từ bản sao hợp lệ nếu có |
| Thông báo user trên support channel | Không | Thông tin đúng, không lộ user data |
| Play recovery update prompt | Không sửa bug trực tiếp | Cần **hotfix có sẵn và điều kiện đủ** |

Đề xuất biện pháp nhanh nhất **an toàn** cho nhóm bị ảnh hưởng, không đồng nhất “nhanh nhất” với “ít review nhất”.

## 22. Pipeline hotfix tối thiểu nhưng không bỏ hard gates

~~~mermaid
flowchart TD
    A["Incident root-cause + fix diff"] --> B["Code review + security/data review"]
    B --> C["Pinned CI release build, exact SHA"]
    C --> D["Unit + migration + auth/idempotency tests"]
    D --> E["Release-like instrumentation/device matrix"]
    E --> F["Signed AAB/metadata/provenance"]
    F --> G["Play internal/closed test install/update"]
    G --> H{"Hard gates and sample evidence pass?"}
    H -->|"Không"| I["BLOCK, fix/retest"]
    H -->|"Có"| J["Approve new staged release 520201"]
    J --> K["Crash/ANR/data/support canary monitoring"]
    K --> L{"Go/ramp policy met?"}
    L -->|"Không"| M["Halt new release, continue containment"]
    L -->|"Có"| N["Controlled increase, close only with evidence"]
~~~

**Đừng cắt bước nâng cấp từ `520200`** chỉ vì QA đã cài sạch `520201`. User đã có binary lỗi và có thể sở hữu DB state/outbox được tạo bằng bản lỗi, khác hẳn fresh install.

## 23. Cửa sổ tương thích: ba phiên bản cùng sống

Trong lúc hotfix đang triển khai, backend phải có thể gặp **ba nhóm**:

| VersionCode | Trạng thái | Điều backend phải giữ |
|---|---|---|
| `520199` | Bản tốt cũ, vẫn có người dùng | Không phá API/schema payload đang dùng |
| `520200` | Bản lỗi, đã cài trước khi halt | Cung cấp safe degradation/typed errors, hỗ trợ nếu chưa thể update |
| `520201` | Hotfix, dần được phân phối | Authz/receipt/compatibility và telemetry đầy đủ |

- API field mới cần compatible hoặc versioned; không đổi nghĩa `revision`, `owner`, `PENDING`, `ACKED`.
- Server luôn validate quyền đọc/ghi, dù app version cũ có UI bug.
- Schema backend phải xử lý clients cũ nếu chưa hết support window.
- Nếu cần block một build vì lỗ hổng nghiêm trọng, phải **thông báo rõ** và có đường update/khôi phục an toàn, nhất là user offline.
- Phát hành client mới không tự dọn worker jobs và server queues từ app cũ.

## 24. Room/SQLite nâng cấp và vì sao “rollback binary” có thể phá dữ liệu

Giả sử bản lỗi đã nâng DB schema v12→v13. Sau đó nhóm định trả app về một binary cũ chỉ hiểu v12. Một số rủi ro:
- Room có thể từ chối mở DB v13 với code v12 nếu không có đường downgrade.
- Nếu bật **destructive fallback** cho migration thiếu, Room có thể **xóa dữ liệu** của user.
- New outbox records/fields có thể không còn hiểu được ở schema cũ.
- Media attachment paths/keychain/session và encryption key lifecycle có thể đã thay.
- Rollback chỉ renderer/remote flag không đảo transaction đã commit.

Android [Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions) nêu rõ **destructive fallback có thể xóa data** khi không tìm thấy migration path. Vì vậy cần giải pháp **expand → migrate → contract**, replay fixtures mọi supported versions, safe data repair/roll-forward hoặc backup/restore có kiểm quyền.

**Hotfix tốt thường “sửa tiến”** (roll forward) trên versionCode và data schema hiện có, không bắt thiết bị quay về đường schema chưa được kiểm.

## 25. Feature flag không được điều khiển quyền và dữ liệu

Một nguyên tắc bảo mật: `map_advanced_enabled=false` có thể quyết định **UI không hiển thị bản đồ**, nhưng không quyết định **ai được xem bản đồ của account nào**. Quyền phải do backend resource authorization, authentication và data scope kiểm.

Một cấu hình có vẻ “khẩn cấp” như `allow_all_users_to_read_map=true` làm hết 403 không phải hotfix hợp lệ. Tương tự, bỏ TLS validation/certificate pinning để làm API gọi thành công tạo rủi ro không liên quan UI crash.

Với dữ liệu nhạy cảm, dùng:
- **Quy tắc privilege tối thiểu** cho admin thay flags/Play tracks.
- Audit trail có version/approver/reason, không ghi raw ticket bodies.
- Kill switch riêng cho read-only behavior và write side effects.
- Revoke/rotate signing/api credentials chỉ khi có điều tra và plan compatibility.
- Thông báo người dùng và các bên phụ trách riêng nếu có nghĩa vụ pháp lý về breach; không tự suy là mọi crash đều là data breach.

## 26. Play hotfix: phê duyệt, review và managed publishing

Một hotfix AAB phải đi qua cơ chế Play track/review phù hợp:

1. Tạo **artifact mới** từ reviewed commit, versionCode cao hơn, đúng package/upload certificate.
2. Upload vào **internal/closed testing** nếu phù hợp và thực hiện cài/cập nhật từ Play.
3. Phân tích pre-launch, user testing, `Android vitals`, permission/policy warnings.
4. Xác nhận trạng thái review/phát hành trên Console; **Managed publishing** có thể giữ một số thay đổi đến lúc chủ tài khoản bấm publish khi được phép.
5. Đưa production staged rollout mới sau release approval và xác định cohort/guardrail.
6. Giữ khả năng halt hotfix nếu phát hiện regression mới; không tự resume bad release cũ.
7. Theo dõi phiên bản `520199/520200/520201` và support cases trong cùng cửa sổ hỗ trợ.

Theo [Play Console: Control when app changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654), managed publishing **không giữ lại mọi loại thay đổi**, có ngoại lệ; đừng dùng nó như một công tắc chặn tất cả updates đã live.

## 27. Recovery tools và prompt update cho bản lỗi đã cài

Google Play Console có **Recovery tools → Prompt users to update**, cho phép nhắc người dùng trên một số phiên bản lỗi/lỗi thời cập nhật lên **phiên bản mới có sẵn và tương thích**. Theo [Play Console Help](https://support.google.com/googleplay/android-developer/answer/13812041):

- App phải dùng **Play App Signing** và phát hành bằng **Android App Bundle**.
- Cần có **phiên bản mới** ở các track chứa phiên bản muốn nhắc; có thể chọn version/country/Android version theo khả năng.
- Đây là **prompt** khi người dùng mở app; người dùng có thể chọn cập nhật hoặc bỏ qua và có thể thấy prompt lần sau. **Không đảm bảo cưỡng bức update ngay với máy đang offline**.
- Tài liệu hiện mô tả các ngoại lệ như **Code Transparency, Play Automatic Protections, Key Upgrade** và một số form factors; phải kiểm eligibility cụ thể.
- Một số điều kiện Signing Key Upgrade có thể giới hạn tạo mới recovery action; không suy mọi app luôn có Recovery tab.
- Chỉ dùng sau khi **bản hotfix đủ an toàn đã sẵn trên Play** và app/track đáp ứng điều kiện.

Nếu thiếu điều kiện, hướng dẫn user vào Play Store kiểm bản cập nhật theo cách bình thường, hoặc dùng in-app update flow đã được app hỗ trợ. Không “fix” bằng phát push liên tục hoặc nội dung đe dọa người dùng.

## 28. Play In-App Updates: flexible và immediate

Android Play In-App Updates có thể giúp app **đã triển khai SDK** hướng người dùng nâng phiên bản, với hai flow phổ biến:
- **Flexible:** tải bản mới trong khi user tiếp tục dùng app, sau đó hiển thị hoàn tất/cài.
- **Immediate:** flow ưu tiên, chặn nhiều tương tác cho tới khi xử lý cập nhật; cần xét gián đoạn công việc và dữ liệu chưa lưu.

Tài liệu [Android Developers — In-app updates](https://developer.android.com/guide/playcore/in-app-updates/kotlin-java) mô tả kiểm `UpdateAvailability` và `isUpdateTypeAllowed(...)`, cũng như *update priority* do Play release quy định. Không phải mọi device/installer/track đều hỗ trợ flow này; verify theo app được cài từ Play và SDK.

**Không cho app tự thực hiện `ACTION_INSTALL_PACKAGE` lên APK không tin cậy** hoặc tự tải một file unsigned ngoài Play để “vá khẩn”. Đối với MDM, đường update thuộc IT/enterprise policy riêng. Nếu user đang có offline draft, cần đảm bảo giao dịch lưu cục bộ hoàn tất trước khi chuyển sang immediate update.

## 29. Tình huống Play, alternative store và MDM phải tách

| Kênh | Nút dừng phân phối | Cách sửa đã cài | Ai hỗ trợ |
|---|---|---|---|
| Google Play staged | Halt rollout theo Play Console/API | Hotfix Play update; recovery/in-app update khi hỗ trợ | App developer + Play support phân phối theo phạm vi |
| Google Play full release | Halt full rollout có điều kiện | Hotfix versionCode cao hơn; không auto downgrade | App developer |
| Store thứ ba | Theo chức năng provider thực tế | Artifact & signing theo contract | Developer + store operator |
| MDM/enterprise direct APK | Pause assignment/deployment ở MDM console | Signed APK cùng package/cert, higher versionCode | IT admin + mobile team |
| Sideload được phép | Không có “Play halt” cho file đã tải | Phân phối signed update qua kênh được phép; verify source | App provider/IT |
| Offline kiosk fleet | Sync policy khi online, local safe fallback | IT assisted update/provisioning | Device owner/support |

**Không khuyên gỡ app rồi cài lại** như hướng xử lý đầu tiên với app có dữ liệu offline. Gỡ có thể xóa app-private local data. Không đưa APK ký khóa khác vào hệ thống MDM đã có bản Play ký bởi `K_APP` và hứa Android sẽ cho update.

## 30. Support intake: hiểu triệu chứng thay vì chỉ đếm số email

Một ticket hỗ trợ ban đầu nên hỏi những gì **phục vụ chẩn đoán**, không đòi người dùng tự lấy bí mật:

| Trường | Giá trị nên có | Không thu thập |
|---|---|---|
| Case ID | Mã ticket hỗ trợ | Raw credentials/password |
| App version | VersionName + versionCode nếu người dùng xem được | Signing private key |
| Install source | Play, MDM, other store nếu biết | Link APK ngẫu nhiên |
| Android OS/device tier | Phiên bản OS và dòng thiết bị đủ chẩn đoán | IMEI/advertising ID không cần thiết |
| Impacted journey | Mở bản đồ, lưu phiếu, login, ảnh, đồng bộ | Nội dung phiếu nhạy cảm qua email |
| Network state | Online/offline/captive portal | Wi-Fi password |
| Draft state | Có bản nháp chưa đồng bộ? Có thông báo cụ thể nào? | Yêu cầu xóa local DB |
| Start time | Giờ gần đúng + timezone | Precise location nếu không cần |
| Workaround tried | Đã đóng màn/tắt map/reopen app chưa? | “Cài APK bất kỳ từ nhóm chat” |
| Privacy/consent | Chấp thuận gửi redacted diagnostics | Ép bật telemetry không có consent |

**Support không nên yêu cầu khách hàng gửi mã OTP, token, Keychain contents, ảnh nhạy cảm hoặc exports DB đầy đủ** chỉ để phân loại crash. Nếu phải thu dữ liệu phục vụ incident, sử dụng cơ chế upload/retention/access có kiểm soát và quyền rõ.

## 31. Phân loại support tickets và tránh đánh đồng người dùng

Ví dụ taxonomy:

| Nhóm | Mẫu ticket | Chuyển đến |
|---|---|---|
| `CRASH_MAP_OFFLINE` | App thoát khi mở bản đồ ngoại tuyến | Android on-call, affected version |
| `DRAFT_NOT_SYNCED` | “Đã lưu trên máy, chưa thấy trên web” | Data/backend; kiểm outbox/receipt |
| `LOGIN_DELAY` | Đăng nhập chậm/timeout | Identity/backend + network |
| `UPDATE_BLOCKED` | Không thấy nút cập nhật/Play error | Release/support |
| `PERMISSION_OR_DEVICE` | Permission/ABI/low-storage | Device/QA |
| `OTHER` | UX/regression chưa phân loại | Triage owner |

Một user có thể gửi **nhiều ticket** và một ticket có thể nêu nhiều triệu chứng; để làm bài tập, nếu dùng phân vùng tổng cần nói rõ **một ticket chỉ một category chính**. Không biến `120 tickets` thành `120 unique active devices`, cũng không lấy ticket counts làm numerator user-perceived crash rate.

## 32. Mẫu thông báo khi đã dừng rollout, chưa có hotfix

Một thông báo dùng được nên:
- Xác nhận đang có lỗi **theo chức năng/phiên bản bị ảnh hưởng**.
- Nêu đã **tạm dừng phân phối** bản cập nhật cho người chưa nhận, nhưng người đã cài có thể vẫn gặp lỗi.
- Chỉ cung cấp workaround **đã kiểm**, ví dụ tạm không mở bản đồ nâng cao, vẫn có thể xem/lưu bản nháp nếu thật sự an toàn.
- Hướng dẫn bảo vệ dữ liệu: **không gỡ cài đặt hoặc xóa dữ liệu ứng dụng** nếu còn phiếu chưa đồng bộ; không nhắn “logout là chắc chắn xóa dữ liệu” nếu app thực tế không có hành vi đó.
- Cho biết đường kiểm tra khi bản vá sẵn và kênh hỗ trợ.
- Không hứa “mọi thiết bị tự quay lại bản cũ” hay một thời điểm hoàn tất không có bằng chứng.
- Không dùng lỗi xuất hiện để đổ lỗi cho người dùng.

Ví dụ **nội dung tình huống giả định**:

> Chúng tôi đang điều tra tình trạng ứng dụng thoát khi mở Bản đồ ngoại tuyến trên một số thiết bị chạy phiên bản 5.2.0. Việc phát hành thêm bản cập nhật này đã được tạm dừng. Nếu bạn đã cài phiên bản đó, hãy hạn chế mở tính năng Bản đồ ngoại tuyến nâng cao cho tới khi có bản sửa; các chức năng khác chỉ nên tiếp tục sử dụng nếu hoạt động bình thường. **Nếu còn phiếu lưu trên thiết bị chưa đồng bộ, vui lòng không gỡ cài đặt hoặc xóa dữ liệu ứng dụng.** Bạn có thể liên hệ bộ phận hỗ trợ qua kênh chính thức; chúng tôi sẽ cập nhật khi bản sửa đã được xác minh và sẵn sàng.

**Đây là mẫu**, không được copy như thông báo production nếu chưa xác minh chức năng nào an toàn. Khi sự cố có rủi ro dữ liệu/bảo mật, lời khuyên cần điều chỉnh theo incident commander và nhóm privacy/legal.

## 33. Mẫu thông báo khi hotfix đã có trên Play

> Bản cập nhật 5.2.1 đã được phát hành theo kênh phân phối được xác minh để xử lý sự cố mở Bản đồ ngoại tuyến trên một số máy chạy 5.2.0. Nếu Play Store hiển thị bản cập nhật, bạn có thể cài từ trang ứng dụng chính thức. Trước khi cập nhật, hãy chắc chắn công việc đang làm được **lưu trên thiết bị**; nếu ứng dụng đang báo phiếu chưa đồng bộ, đừng gỡ cài đặt hoặc xóa dữ liệu. Nếu thiết bị không hiển thị bản mới hoặc vẫn gặp lỗi sau cập nhật, hãy gửi mã phiên bản, loại thiết bị và mô tả hiện tượng qua kênh hỗ trợ. Không gửi mật khẩu, mã xác thực hay nội dung phiếu nhạy cảm.

Một bản hotfix đã có trên **internal test track** không nên được mô tả là “đã phát hành cho mọi người”. Nếu vẫn đang ở 5% production canary, phải nói **đang phát hành giới hạn** và user chưa đủ điều kiện có thể chưa thấy update.

## 34. Kênh liên lạc và nghĩa vụ hỗ trợ trên Play

Google Play yêu cầu **địa chỉ email hỗ trợ hợp lệ** cho app; Play không thay nhà phát triển xử lý khi người dùng gặp defect/performance/missing content. Theo [Play Console Help: How to support your app's users](https://support.google.com/googleplay/android-developer/answer/113477), với câu hỏi về **paid apps hoặc in-app purchases**, nhà phát triển phải phản hồi trong **ba ngày làm việc**; khi Google liên hệ về vấn đề sản phẩm khẩn cấp, tài liệu nêu phản hồi **trong 24 giờ**.

Đây là **yêu cầu Play được mô tả theo loại yêu cầu**, không nên chuyển thành “mọi ticket kỹ thuật của mọi app luôn có SLA ba ngày”. Nhóm phát hành nên đặt **incident response SLA nội bộ ngắn hơn** cho P0/P1 và xác định phương án khi support ngoài giờ.

Các kênh thường gồm:
- In-app banner/status screen (nếu app còn mở được).
- Play Console support email và trang hướng dẫn/trang trạng thái chính thức.
- Email/push tới nhóm bị ảnh hưởng khi có cơ sở pháp lý và consent phù hợp.
- Enterprise IT/MDM admin với thông tin phiên bản/installer.
- Public status page nếu sự cố ảnh hưởng diện rộng, nội dung đã privacy review.
- Thông báo trong cửa hàng **không** thay được đường nhắn tới app đã cài mà user không mở store.

## 35. Hỗ trợ người dùng offline: đưa ra điều không nên làm trước

Đối với app giữ offline drafts, support phải biết quy tắc vàng:

**Đừng yêu cầu gỡ cài đặt, xóa cache/data một cách đại trà, đổi account hoặc cài APK từ nguồn không rõ** khi chưa xác minh nguy cơ mất draft và app signing certificate.

Một chuỗi kiểm an toàn hơn:
1. Hỏi người dùng còn bản nháp `PENDING` không, hiện có mất kết nối không.
2. Nếu app mở được, hướng dẫn xem trạng thái nháp **mà không yêu cầu thao tác rủi ro**.
3. Nếu lỗi ở bản đồ nâng cao, chuyển sang luồng danh sách phiếu/chi tiết **đã kiểm là an toàn**.
4. Không bấm “Hoàn tất” lặp nhiều lần khi status unknown, trừ khi app có idempotency đảm bảo.
5. Khi cập nhật hiển thị qua nguồn chính thức, bảo đảm đã lưu local transaction trước khi update.
6. Nếu app không mở được hoặc dữ liệu có nguy cơ mất, tạo ticket P0/P1, giữ nguyên app data, hỗ trợ có kiểm theo device/IT policy.
7. Chỉ đề xuất export/backup khi có **cơ chế được app hỗ trợ, được kiểm privacy và bảo toàn identity**.
8. Sau hotfix, xác nhận draft còn, sync có receipt, không ghi đè dữ liệu server mới.

Ngay cả “clear app cache” cũng cần hiểu app lưu gì ở cache; nhiều ứng dụng đặt ảnh/metadata cục bộ ở vị trí dễ bị xóa. Không gọi một thao tác là an toàn chỉ theo tên nút OS.

## 36. Kịch bản user không thể mở app

Nếu crash xảy ra trước login/remote-config fetch:
- Support không thể yêu cầu người dùng “mở app để nhận feature flag” như một điều chắc chắn.
- Cung cấp thông báo qua Play Store/status page/email phù hợp hoặc enterprise IT.
- Nếu hotfix phát hành, hướng dẫn cập nhật qua **kênh đã cài/được phê duyệt**.
- Không ép cài một APK khác signing cert, không yêu cầu bật Unknown Sources để thay bản Play như workaround chung.
- Khi không thể update offline, dùng IT assisted update và bảo toàn dữ liệu.
- Nếu crash do local DB malformed, hotfix cần mở/repair state bền vững; reinstall xóa DB không phải phương án mặc định.
- Trong một số tình huống cực đoan, khôi phục dữ liệu không thể nếu bytes đã xóa và không có backup; support phải nói **chưa xác định khả năng khôi phục** thay vì hứa chắc.

**Mục tiêu support là giảm tổn thất và giữ bằng chứng**, không làm dashboard ít ticket bằng cách khiến người dùng tự xóa dữ liệu.

## 37. Support escalation và phản hồi vòng kín

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Support
    participant IC as Incident Commander
    participant DEV as Mobile/Backend
    participant REL as Release Manager
    U->>S: Báo lỗi, app version, mô tả tối thiểu
    S->>IC: Triage category + severity + case ID
    IC->>DEV: Tái hiện/điều tra trace redacted
    DEV-->>IC: Root cause + mitigation + test evidence
    IC->>REL: Approve halt/hotfix action
    REL-->>S: Track/version availability verified
    S-->>U: Workaround/update chỉ khi phù hợp
    U-->>S: Xác nhận có/không phục hồi
    S->>IC: Close individual ticket evidence / open follow-up
~~~

Nên có **một nguồn sự thật** về incident status và user-facing message. Tránh Android team nói “đã sửa” vì PR merge, trong khi Support nói “đã có trên Play” nhưng Console còn review. Ghi `CODE_FIXED`, `BUILD_READY`, `TRACK_ACCEPTED`, `ROLLING_OUT`, `USER_CONFIRMED` thành **các trạng thái riêng**.

## 38. Postmortem không chỉ ghi “release quá nhanh”

Một RCA/postmortem có:
- Timeline theo timezone nhất quán và mọi action đã thực hiện.
- Phạm vi ảnh hưởng: versionCode, Play track, device tiers, installer, feature flag revision.
- Root cause code/config/test gap, vì sao QA/canary gate không chặn.
- Signals/metrics: first alert, crash/ANR, data integrity, support tickets, coverage/lag.
- Vì sao lựa chọn halt/flag/hotfix an toàn hơn phương án khác.
- Điều gì **đã hiệu quả** và điều gì thiếu (e.g., offline safe fallback).
- Impact đến người dùng và đường hỗ trợ, refunds/disclosures nếu áp dụng.
- Remediation owner, due date, verification and cleanup.
- Regression tests/monitoring/new thresholds và diễn tập kế tiếp.
- Review không đổ lỗi cá nhân: tập trung quy trình và quyết định có thể cải tiến.

Một postmortem chỉ đếm “đã fix PR trong 30 phút” không thể hiện mất dữ liệu, user tickets chưa giải quyết hay người chưa nhận update.

## 39. Bảng so phương án trước khi chốt hotfix

| Phương án | Lợi ích | Giới hạn | Quyết định phù hợp |
|---|---|---|---|
| Chỉ halt Play | Ngăn máy chưa cập nhật nhận lỗi | Không chữa máy đã cài | Làm ngay cho P0/P1 khi điều kiện |
| Chỉ remote flag | Giảm lỗi ở máy nhận config | Offline/cold-start không chắc được bảo vệ | Mitigation tạm thời đã test |
| Chỉ backend kill | Chặn mutation nguy hiểm | Có thể gián đoạn thao tác | Integrity/security incidents |
| Re-upload binary cũ code thấp | Không cần sửa code mới | Không update được máy đã có code cao hơn | **Không** dùng như hotfix cho đã cài |
| Hotfix new code/review/test | Sửa root client bug ở máy được cập nhật | Cần thời gian review/availability | Phương án bền vững |
| Play recovery prompt | Tăng nhận biết version mới | Có eligibility và cần hotfix available | Bổ sung, không thay QA |
| Hướng dẫn xóa dữ liệu/reinstall | Có thể hết crash của DB state | Có thể mất offline drafts | **Không** dùng mặc định |
| MDM signed patch | IT kiểm phân phối fleet | Quy trình ký/version/installer riêng | Enterprise cohort |
| Tạm ngừng operation bằng server flag | Tránh server effect nguy hiểm | Queue/pending tăng | Có typed error và replay plan |

Lựa chọn thường là **nhiều lớp phối hợp**: halt để chặn lan rộng, flag/backend để giảm tổn thất, hotfix để sửa, support để xử lý các nhóm không được chữa ngay.

## 40. Điều kiện để resume/ramp và đóng sự cố

### Điều kiện có thể xem là `ELIGIBLE_FOR_CANARY`

- Bug được tái hiện/có root-cause đủ tin cậy hoặc fix được chứng minh bằng regression test.
- AAB hotfix mới có versionCode cao hơn và signing compatibility, đúng package/track.
- Các đường upgrade **old→hotfix** và **bad→hotfix** PASS với offline drafts/outbox.
- No critical authz/privacy/data loss/idempotency regression.
- Device/OS cohort gây lỗi được test thật, không chỉ flagship.
- Rollback/containment plan sẵn cho bản hotfix mới; feature flag safe default và offline behavior rõ.
- Metrics instrumentation và sample denominator/minimum theo policy; dashboard chưa đủ dữ liệu thì HOLD.
- Release/security/QA/support owners ký rõ.
- User-facing comms được cập nhật dựa trên track status thực.
- Có escalation/stop rules trong live canary.

### Điều kiện `RESOLVED`, mạnh hơn “code fixed”

- Tập phiên bản và nhóm thiết bị bị ảnh hưởng đã được xác định; bản lỗi đã cài có đường khôi phục hoặc support case rõ.
- Hotfix có telemetry production đủ sample/time windows và ổn định theo policy.
- Zero known unresolved critical data/security impacts hoặc có incident riêng với remediation owner.
- Support tickets được phân loại/điều tra; trường hợp không thể khôi phục được báo trung thực.
- Trạng thái Play/MDM/alternative stores và bản đã cài được kiểm; không chỉ nhìn percentage.
- Người có quyền xác nhận close, postmortem action owners và follow-up.

**Một canary tốt không cho phép đóng incident khi người đã cài bản lỗi nhưng offline vẫn chưa có đường update/giảm tác động phù hợp.** Có thể chuyển incident sang giai đoạn follow-up có owner và SLA thay vì tuyên hoàn toàn giải quyết.

## 41. Ma trận 80 ca kiểm thử sẵn sàng dừng rollout và hotfix

Các trường hợp **IR-01 đến IR-80** là **test plan**, không phải 80 ca đã thực thi. Nếu chưa có build, thiết bị, dữ liệu, timestamp và `runId`, trạng thái là `NOT_RUN`. Với P0 data leak/lost draft, không tắt cảnh báo bằng cách đổi threshold.

| ID | Trường hợp / thiết lập | Oracle và quyết định |
|---|---|---|
| IR-01 | Nhầm Google Play app/package khi halt | Chặn thao tác sai app |
| IR-02 | Staged rollout mới ở 10% | Ghi track/versionCode/owner |
| IR-03 | 10% assigned nhưng 6,4% eligible đã cài | Không dùng tỷ lệ thay thế nhau |
| IR-04 | Người đã cài bản lỗi khi halt | **Giữ bản đó**, cần mitigation |
| IR-05 | Halt staged mà người mới vẫn được served do lag | Verify provider state/time |
| IR-06 | Resume staged release sau halt | Cùng tập assigned theo Play policy |
| IR-07 | Ramp 10→25% thiếu gate | HOLD |
| IR-08 | Halt full release track có bản trước | Kiểm supported feature/track |
| IR-09 | Halt full release trên internal track | Không giả feature được hỗ trợ |
| IR-10 | Halt full release đầu tiên của track | Không có bản trước để thay |
| IR-11 | Previous release bị policy violation | Không coi fallback available |
| IR-12 | Full release halt, app đã cài vẫn chạy lỗi | Không hứa downgrade |
| IR-13 | Bản lỗi đã cài rộng rãi trước halt | Containment khác remediation |
| IR-14 | Play Console trạng thái không rõ | Escalate, không giả thành công |
| IR-15 | Track và account thiếu quyền halt | Approved release operator |
| IR-16 | Managed publishing đang bật | Review exceptions/approval |
| IR-17 | Untrusted PR có publishing token | Security BLOCK |
| IR-18 | Signing private key xuất hiện trong logs | Security incident |
| IR-19 | Old signer và hotfix signer không tương thích | BLOCK update |
| IR-20 | Hotfix versionCode không tăng | BLOCK update |
| IR-21 | Hotfix package ID thay đổi | App khác, không in-place update |
| IR-22 | Reupload binary cũ code thấp | Không sửa máy đã cài code cao |
| IR-23 | Source hotfix thiếu fix commit/review | BLOCK |
| IR-24 | AAB hotfix chưa thử từ Play track | HOLD |
| IR-25 | Internal track PASS nhưng gọi production published | Reporting FAIL |
| IR-26 | Old→hotfix nâng cấp Room v12 | Drafts/outbox preserved |
| IR-27 | Bad→hotfix nâng cấp Room v12 | Drafts/outbox preserved |
| IR-28 | Hotfix đổi schema mà thiếu migration path | BLOCK |
| IR-29 | Room destructive fallback trên pending data | BLOCK dữ liệu |
| IR-30 | Process death giữa local commit và HTTP | opId survives |
| IR-31 | ACK mất sau server commit | Retry same opId, 1 effect |
| IR-32 | Client retry với opId mới | Duplicate risk, BLOCK |
| IR-33 | Server rev8, client stale rev7 | Conflict/reconciliation |
| IR-34 | Logout A, login B sau update | No A cache/outbox in B |
| IR-35 | B GET ticket A | Backend 403 |
| IR-36 | Feature flag tắt map, app online fetch | Fallback đúng |
| IR-37 | Flag issued nhưng không ACK | Không suy applied |
| IR-38 | Máy offline 48h, flag cũ | Safe default / support |
| IR-39 | App crash trước config fetch | Flag không giúp, cần binary fix |
| IR-40 | Flag lặp events khi resume | Idempotent apply |
| IR-41 | Feature flag quyết định authorization | Security FAIL |
| IR-42 | Backend chặn mutation sai | Typed retryable error |
| IR-43 | Backend queue pause nhưng client ghi ACKED | FAIL integrity |
| IR-44 | Một endpoint read-only nhưng UI vẫn gửi | User state/CTA rõ |
| IR-45 | Re-enable backend jobs quá nhanh | Replay/rate-limit guarded |
| IR-46 | Feature policy server chưa có audit | HOLD |
| IR-47 | ANR metric dùng event count làm users | Invalid denominator |
| IR-48 | Crash metric dùng sessions thay active devices | Invalid denominator |
| IR-49 | Cohort bad/new khác day/device tier | Không so causal mù |
| IR-50 | Crash/ANR sample chưa đủ n | INSUFFICIENT_EVIDENCE |
| IR-51 | Data leak một account dù crash thấp | P0 HALT |
| IR-52 | Một offline draft mất trên upgrade | P0/P1 BLOCK theo policy |
| IR-53 | 0 logs do SDK telemetry không hoạt động | Not PASS |
| IR-54 | Crash reports đến trễ | Event vs ingest time |
| IR-55 | Crash cluster do offline map metadata | Reproducer + guard |
| IR-56 | Android 13+/14 permission/Doze changes | Device tests |
| IR-57 | Low-RAM device OOM/hang | Stability budget |
| IR-58 | Native `.so` thiếu ABI ở cohort | Device compatibility |
| IR-59 | MDM update không đến offline fleet | IT channel separate |
| IR-60 | APK MDM ký upload key thay app key | Update fails |
| IR-61 | Recovery update prompt chưa có new version | Not eligible |
| IR-62 | Recovery tool app không đáp ứng conditions | Use alternative |
| IR-63 | In-app immediate update mất unsaved draft | UX/data BLOCK |
| IR-64 | User offline nhận push update prompt | Không giả đã cập nhật |
| IR-65 | Hotfix chỉ test fresh install | HOLD upgrade coverage |
| IR-66 | Hotfix test only flagship/API newest | Incomplete matrix |
| IR-67 | Hotfix QA 400 active, n≥1000 để ramp25 | HOLD ramp |
| IR-68 | Hotfix canary n1500, crash9, ANR4 | Policy math & gates |
| IR-69 | Tăng release % khi QA data missing | HOLD |
| IR-70 | Hotfix canary xuất hiện auth leak | Halt regardless of rate |
| IR-71 | Hỗ trợ yêu cầu user gửi OTP | Privacy FAIL |
| IR-72 | Support khuyên uninstall có drafts | Unsafe advice |
| IR-73 | Support tickets 120, nhiều ticket/user | Không gọi 120 unique users |
| IR-74 | Support hứa tất cả auto downgrade | False communication |
| IR-75 | Hotline nêu hotfix published khi còn review | False status |
| IR-76 | Paid app/IAP support obligations | Verify Play response policy |
| IR-77 | Ticket resolved chỉ vì email đã gửi | Require customer/evidence |
| IR-78 | Release status từ Play Console không verified | HOLD |
| IR-79 | 80 case `NOT_RUN` ghi PASS | QA reporting FAIL |
| IR-80 | Đóng incident khi offline bad users chưa có hướng xử lý | HOLD follow-up with owner |

### Cách sử dụng

- **Critical safety:** IR-17–22, IR-26–35, IR-39–46, IR-51–52, IR-70–75.
- **Play distribution:** IR-01–16, IR-23–25, IR-61–65, IR-78.
- **Telemetry/performance:** IR-47–50, IR-53–58, IR-66–69.
- **Support/closure:** IR-59–60, IR-71–80.
- Mỗi trường hợp ghi `channel`, `track`, `versionCode`, `build SHA`, `device API/ABI`, `expected/actual`, `runId`, `evidenceRef`, owner và kết quả. `NOT_APPLICABLE` cần có lý do, không tính là PASS.

## 42. Fixture RC-08: sự cố bản đồ offline trong staged rollout

### 42.1. Những gì là thật và những gì là giả định

Đây là **bộ dữ kiện giảng dạy giả định**, không phải incident đang diễn ra. Tất cả mốc ngày **10–15/12/2026**, múi giờ **Asia/Ho_Chi_Minh (UTC+7)**. Không có thao tác Play Console, gửi email hay phát hành binary thật nào được thực hiện.

**Package và kênh:** `com.example.field` phân phối chủ yếu qua Google Play Production (AAB, Play App Signing); có một nhóm MDM riêng nhưng **không nằm trong mẫu số** của đợt rollout Play bên dưới.

| Build | VersionName | VersionCode | Trạng thái trong fixture | DB schema |
|---|---|---:|---|---:|
| **G** | `5.1.9` | `520199` | Bản tốt trước, compatible backend | v12 |
| **B** | `5.2.0` | `520200` | Bản lỗi, đã rollout 10% rồi halt | v12 |
| **H** | `5.2.1` | `520201` | Hotfix, đã đến canary production 5% | v12 |

**Signing:** Developer dùng upload key `K_UP`, Play dùng **app-signing cert `K_APP`** trên APK thiết bị. Ba builds G/B/H đều update được nhau khi versionCode tăng; **không có rotation key** và **không đổi schema DB** trong fixture.

**Root cause giả định:** một nhánh renderer Bản đồ ngoại tuyến nâng cao trong build B đọc `tileIndex!!.count` khi chưa có cache index, gây `NullPointerException` trên một số đường offline. Hotfix H kiểm null và dùng danh sách phiếu fallback, đồng thời giữ đường lưu nháp độc lập bản đồ. Đây là lỗi ở app code; backend authz, ledger và local outbox không bị thay đổi về semantics.

### 42.2. Số liệu baseline và bản lỗi (hai cửa sổ 24 giờ)

| Nhóm đo | Time window | Daily active thiết bị theo scope này | Thiết bị có ≥1 user-perceived crash | Thiết bị có ≥1 user-perceived ANR |
|---|---|---:|---:|---:|
| **G / baseline** | 10/12 08:00 → 11/12 08:00 | **2.000** | **10** | **4** |
| **B / affected** | 11/12 09:00 → 12/12 09:00 | **2.400** | **96** | **24** |

Các số đều là **unique active device-day** đã đếm theo cùng cách **trong từng phạm vi**, nhưng cohort/version và lịch khác nhau. Mỗi thiết bị có ≥1 crash được tính **một** trong numerator crash; một máy có crash và ANR có thể xuất hiện ở cả hai numerators. Không tự tính tổng unique affected devices là `96+24` vì hai nhóm có thể overlap.

**Bản B staged 10% trên 50.000 thiết bị đủ điều kiện** theo fixture:
- **5.000** được chọn/eligible cho release B tại mức 10% (giả định chọn đúng 10%).
- **3.200** đã thực sự cài B theo snapshot phục vụ bài toán.
- **2.400** trong 3.200 có active telemetry trong cửa sổ 24h; không giả 800 còn lại bị crash hoặc khỏe.
- **Không cộng** 50.000, 5.000, 3.200 và 2.400 thành “tổng người dùng”; đây là những tập lồng nhau theo mục đích đo.

### 42.3. Cấu hình giảm tác động bằng remote flag

Sau khi halt, server phát `map_advanced_enabled=false` cho B. Tại một thời điểm snapshot riêng:
- Trong **3.200 máy B đã cài**, có **2.000 máy được phân loại reachable** theo hệ thống config (online/đã contact).
- **1.800** trong 2.000 đã gửi telemetry xác nhận *applied policy revision 12*.
- **200** reachable còn lại chưa có ACK.
- **1.200** máy còn lại chưa được xem là reachable (offline/chưa mở app/chưa có telemetry).
- Các số này **partition** 3.200 máy đã cài tại snapshot: `1.800 + 200 + 1.200 = 3.200`.

**Không giả `ACK=1.800` chứng minh 1.800 người đã hoàn thành phiếu mà không crash**; ACK chỉ là quan sát một policy stage. Việc group chưa ACK có thể bao gồm thiếu telemetry. Một số thiết bị crash trước fetch nên cần hotfix ngay cả khi remote switch đã được phát.

### 42.4. Support intake trong incident

Trong cùng incident, support ghi **120 tickets**, mỗi ticket được gán **một primary category** cho bài tập:

| Nhóm | Tickets | Phạm vi |
|---|---:|---|
| `CRASH_MAP_OFFLINE` | **60** | App thoát khi mở bản đồ |
| `DRAFT_PENDING_CONCERN` | **24** | Hỏi về trạng thái bản nháp |
| `LOGIN_DELAY` | **16** | Đăng nhập/timeout |
| `OTHER` | **20** | Lỗi khác/chưa phân loại |
| **Tổng** | **120** | Tickets, **không** phải unique users |

Không có bằng chứng từ những ticket này cho thấy 24 drafts đã bị mất. Kết quả điều tra phải kiểm DB/outbox và server receipts; không chuyển “hỏi trạng thái” thành “data loss confirmed”.

### 42.5. Policy release/hotfix của fixture

**Các ngưỡng nội bộ được ký trước khi nhìn hotfix results:**

| Gate | Điều kiện |
|---|---|
| `DATA` | **0 lost drafts, 0 account isolation leak, 0 duplicate server effects** trong required tests |
| `UPGRADE` | **120/120 drafts** giữ nguyên trên **mỗi** fixture upgrade G→H và B→H |
| `CODE_SIGN` | Same `applicationId`, Play `K_UP` upload và device `K_APP`, `520201>520200` |
| `MAPPING` | Offline map empty-cache → safe fallback, no unhandled crash |
| `CRASH` | User-perceived crash rate **<1,5%** trong cohort/time window đã xác định |
| `ANR` | User-perceived ANR rate **<0,6%** tương tự |
| `MIN_TO_START_CANARY` | ≥**300** active devices/24h trong internal/limited check **và** các hard gates trên PASS |
| `MIN_TO_RAMP_25` | ≥**1.000** active devices/24h trên hotfix **production canary** và guards PASS |
| `PROVENANCE` | Signed reviewed AAB, QA/device test, track status, crash event source verified |
| `SUPPORT` | Có hướng dẫn bảo toàn drafts, owner hỗ trợ máy B chưa update, không hứa downgrade |

**Quan trọng:** `1,5%`, `0,6%`, `300`, `1.000` là **chính sách mô phỏng của đội**, không phải tiêu chuẩn chính thức của Google Play. Các Play Vitals bad-behavior thresholds **1,09%/0,47%** thuộc metrics toàn app/device model với cửa sổ của Play; không lấy chúng thay internal sample requirements.

### 42.6. Hai vòng đo hotfix độc lập

| Nhóm H | Cửa sổ 24 giờ | Active devices | Có crash | Có ANR | Diễn giải |
|---|---|---:|---:|---:|---|
| **H Internal Check** | 13/12 07:00 → 14/12 07:00 | **400** | **3** | **1** | Đủ tối thiểu 300 để **đề xuất bắt đầu** canary5%; **chưa đủ 1.000** để quyết định ramp25% |
| **H Production Canary 5%** | 14/12 08:00 → 15/12 08:00 | **1.500** | **9** | **4** | Đủ sample để **đề xuất** ramp25% nếu các hard gates/review khác PASS; **chưa tự triển khai ramp** |

Các nhóm H có thể **overlap với người thuộc B staged rollout** do quy tắc Play khi có release mới trong rollout cũ; dữ kiện không cho unique union, nên **không** tính `400+1500=1900 unique users`. Không tính hai cửa sổ H như một tổng production reliability.

### 42.7. Dữ liệu offline và phép thử idempotency

Có **hai bản sao DB fixture độc lập**, mỗi bản **120 records** của account A ở `PENDING` và phiếu #42 revision **7**; account B có phiếu #77 revision **4**:
1. **G→H:** nâng trực tiếp code `520199→520201`, giữ **120/120 records**, không gửi HTTP trong nhánh này; tất cả còn PENDING.
2. **B→H:** nâng code `520200→520201`, giữ **120/120 records**; sau upgrade, sync riêng operation `op-A42-8`. Server nhận request attempt1 (account A, bodyHash cố định, expectedRev7), **commit ticket #42 revision8**, nhưng ACK response mất. Attempt2 cùng identity trả receipt từ ledger, **không tạo revision9**. Sau receipt, **1 ACKED +119 PENDING** trong bản sao này.
3. Khi A logout rồi B login trên bản B→H, B đọc ticket #42 bị **backend 403**, cache A không hiển thị; ticket #77 của B vẫn revision4.

**Không được cộng 120+120 thành 240 unique người dùng hoặc thành 240 server mutations.** Chỉ có **một logical operation, hai HTTP mutating attempts, một server effect** trong nhánh B→H. Trường hợp B GET #42 là một read bị 403, không phải mutating attempt.

### 42.8. Các kết quả phải phân loại

| Action/case | Trạng thái theo fixture | Điều không được suy |
|---|---|---|
| Halt rollout B ở 10% | **HALTED** theo provider state của tình huống | 3.200 máy đã cài quay về G |
| Config revision12 issued | ACK **1.800** trong 2.000 reachable | Toàn bộ 3.200 đã có policy |
| H internal check | 400 active, integrity PASS, performance under internal limits | Đã đủ data để rollout 25% |
| H canary5% | 1.500 active, integrity PASS, performance under limits | Đã được phép tự phát hành 100% |
| Play version H | Signed AAB/Play test + canary accepted theo fixture | Mọi máy B đã nâng H |
| Support | 120 tickets phân loại | 120 unique crash victims |
| G→H/B→H upgrade | Data integrity PASS trong two lab fixtures | Đã đo hết các device/OS trong production |
| MDM/sideload | **Ngoài scope số liệu rollout** | Play halt ảnh hưởng những APK đã phát ở kênh khác |

## 43. Timeline T0–T23: từ bản B lỗi đến hotfix H canary

Tất cả mốc là **fixture giả định** theo giờ Việt Nam **UTC+7**, gồm giai đoạn đo đủ 24 giờ trước khi so sánh. Mốc 10–15/12/2026 được chọn để các tỷ lệ daily-active có cửa sổ thật; **không** trình bày dữ liệu 24h như thể đã thu trong 5 phút sau rollout.

| Mốc | Thời điểm | Diễn biến, chứng cứ, quyết định |
|---|---|---|
| **T0** | 10/12 08:00 | Bắt đầu đo baseline G=520199, không có rollout B. |
| **T1** | 11/12 08:00 | Kết thúc 24h G: 2.000 active, 10 unique crash, 4 unique ANR; tỷ lệ **0,50%/0,20%**. |
| **T2** | 11/12 09:00 | Play Production staged B=520200 ở **10%**; 50.000 eligible, mục tiêu theo fixture 5.000 assigned. |
| **T3** | 12/12 09:00 | Đủ 24h B: **3.200** đã cài trong 5.000 assigned, **2.400** active, 96 crash, 24 ANR. |
| **T4** | 12/12 09:05 | Tính B crash **4,00%**, ANR **1,00%**; cả hai vượt internal stop limits 1,5%/0,6%. |
| **T5** | 12/12 09:10 | Incident Commander đánh giá P1, chưa có bằng chứng mất draft/lộ dữ liệu; Security/Data vẫn kiểm độc lập. |
| **T6** | 12/12 09:12 | Release Manager thực hiện **Halt staged rollout B** trên Production track, không yêu cầu uninstall. |
| **T7** | 12/12 09:18 | Play Console xác nhận trạng thái **HALTED** theo fixture; 3.200 máy đã cài không tự downgrade. |
| **T8** | 12/12 09:20 | Server phát `map_advanced_enabled=false`, policy revision12; vẫn để danh sách phiếu và local draft save. |
| **T9** | 12/12 09:30 | Snapshot 3.200 B installed: 2.000 reachable, **1.800 ACK** policy12, 200 reachable no ACK, 1.200 chưa reachable. |
| **T10** | 12/12 09:40 | Backend/QA kiểm authz/ledger và các báo cáo bản nháp, **chưa xác nhận data loss**; support không khuyên xóa app. |
| **T11** | 12/12 10:00 | Support thống kê **120 tickets** theo primary category: 60 crash, 24 pending concern, 16 login, 20 other. |
| **T12** | 12/12 11:00 | Android Lead tái hiện `tileIndex!!.count` với cache offline trống; tạo regression test và fallback. |
| **T13** | 12/12 12:00 | Commit hotfix reviewed H=520201, cùng package/cert và DB schema v12; giữ fallback tách khỏi map renderer. |
| **T14** | 12/12 14:00 | Hai fixture **G→H** và **B→H** độc lập đều giữ **120/120 drafts/outbox**; không destructive migration. |
| **T15** | 12/12 14:15 | Chỉ B→H gửi op-A42-8: attempt1 commit #42 rev7→8 nhưng mất ACK, attempt2 cùng opId trả receipt; **1 effect**. |
| **T16** | 12/12 15:00 | CI reviewed AAB H ký upload `K_UP`, Play ký installed APKs `K_APP`; artifact digest/test evidence lưu có quyền. |
| **T17** | 12/12 16:00 | Internal/closed Play test track chấp nhận bản H theo fixture; chưa production release. |
| **T18** | 13/12 07:00 | Bắt đầu internal observation H có cửa sổ đủ 24h; regression và security gates vẫn theo dõi. |
| **T19** | 14/12 07:00 | H Internal: **400** active, 3 crash và 1 ANR ⇒ 0,75%/0,25%, đủ **300** để đề xuất canary5%, nhưng chưa đủ 1.000 để ramp25%. |
| **T20** | 14/12 08:00 | Release Manager được phê duyệt bắt đầu **H Production canary 5%**; B vẫn HALTED; có overlap cohort nên không cộng unique users. |
| **T21** | 15/12 08:00 | Kết thúc 24h H canary: 1.500 active, 9 crash và 4 ANR ⇒ **0,60%/0,267%**; integrity gates tiếp tục PASS theo fixture. |
| **T22** | 15/12 08:30 | Incident review: đủ sample ≥1.000 và internal limits, **đề xuất** tăng H từ5%→25% sau approval; **chưa bật 25%**. |
| **T23** | 15/12 09:00 | Hiện trạng: **B HALTED**, H đang **5% canary**, G còn trên máy cũ, máy B offline cần theo dõi hỗ trợ; chưa 25% hay 100%, chưa đóng incident hoàn toàn. |

### Trạng thái end-to-end quan trọng

- **B** không được resume: đã được chứng minh vượt ngưỡng và có reproducer crash.
- **H** có hotfix AAB mới và đã được phát 5% Production trong fixture; tuy nhiên chưa phải full rollout.
- **Flag revision12** chỉ có 1.800 ACK, không sửa những máy không nhận được config.
- **Offline data** của hai fixture nâng cấp được giữ, nhưng chúng là **hai bộ seed độc lập**, không chứng minh zero data loss production.
- **Support** có 120 tickets, chưa được cung cấp dữ kiện bao nhiêu ticket đã resolved; không tự viết “120/120 resolved”.
- **Số liệu H canary** là một cửa sổ khác và cohort có thể overlap với B; không tính tổng unique users hoặc tuyên giảm crash **do duy nhất** hotfix theo phép so thô.

## 44. Thực hành: 40 câu hỏi ra quyết định ứng cứu RC-08

Giải từ dữ kiện **mục 42–43**, không thêm commit, users, phiên bản, server effects, support status, giả định rollout hay thresholds. Phần 45 cung cấp lời giải độc lập, nên hãy tự tính trước.

### A. Cơ chế dừng và quyền quyết định

1. Nêu khác biệt giữa **halt staged rollout**, **halt fully rolled-out release** và **uninstall/downgrade app trên thiết bị**.
2. Vì sao staged 10% không nghĩa đúng 5.000 máy đã cài B? Play xử lý người đã nhận B khi halt thế nào?
3. Cơ chế Play halt full release 100% có những điều kiện/ngoại lệ nào? Có thực hiện được ở internal test track không?
4. Vì sao Play halt không xử lý được user offline đã cài `520200`?
5. Phân biệt `K_UP` với `K_APP` trong hotfix. Nếu `520201` ký APK phân phối bằng cert không tương thích, hệ quả gì?
6. Vì sao bản G=520199 không thể đơn giản được cài đè lên B=520200 qua đường update thông thường?
7. Tắt remote map flag, chặn backend mutation và xây hotfix khác nhau về khả năng sửa lỗi như thế nào?
8. Trong incident này, một người phát hiện auth leak hoặc mất draft xác nhận phải xử lý severity/ramp ra sao, dù crash rate đã thấp?
9. Kể các vai trò cần thiết trước khi resume/ramp hotfix, ai có quyền Play Console?
10. Tại sao kết quả `BUILD SUCCESSFUL` hoặc `APPROVED AAB` chưa đủ kết luận rollout phục hồi?

### B. Chẩn đoán số liệu crash, ANR và cohorts

11. Baseline G có user-perceived crash và ANR rate bao nhiêu?
12. Nhóm B có crash/ANR rate bao nhiêu? Hai gate nội bộ `1,5%` và `0,6%` có đạt không?
13. Tỷ lệ B crash so baseline G là bao nhiêu lần? Vì sao **không được kết luận nhân quả trực tiếp**?
14. Tỷ lệ B ANR so baseline G là bao nhiêu lần? Cần lưu ý khác mẫu số gì?
15. Từ 50.000 eligible và staged10%, bao nhiêu được chọn theo fixture?
16. Trong 5.000 assigned, bao nhiêu % đã cài B? Trong 50.000 eligible, bao nhiêu % đã cài B?
17. Trong 3.200 máy B đã cài, 2.400 active chiếm bao nhiêu %?
18. Trong 2.000 reachable, 1.800 ACK flag chiếm bao nhiêu %? Nếu so tất cả 3.200 installed thì bao nhiêu %?
19. 3.200 installed được chia thành ba nhóm flag trạng thái nào? Có bao nhiêu máy chưa có ACK và bao nhiêu %?
20. Vì sao `config issued=3.200`, `ACK=1.800` và `0 crash reports ở máy offline` không đủ chứng minh mọi người dùng đã an toàn?

### C. Hotfix canary, support và dữ liệu

21. H Internal 3/400 crashes là bao nhiêu %; 1/400 ANR là bao nhiêu %?
22. H Internal có đủ điều kiện **bắt đầu 5% canary** theo policy? Có đủ để **ramp 25%** chưa?
23. H 5% production 9/1500 crash và 4/1500 ANR cho tỷ lệ nào (làm tròn 3 chữ số thập phân)?
24. H production canary có thỏa `<1,5%`, `<0,6%` và n≥1.000 không? Điều đó đã tự bật 25% chưa?
25. So số B 96/2.400 với H 9/1.500, có thể tuyên hotfix làm giảm crash rate “chính xác 85%” không? Vì sao?
26. Support có tổng bao nhiêu tickets? Tính tỷ lệ của từng category 60/24/16/20.
27. Có thể coi 24 tickets `DRAFT_PENDING_CONCERN` là 24 drafts đã mất không? Cần xác minh gì?
28. G→H và B→H giữ bao nhiêu records? Vì sao không cộng thành 240 unique users?
29. T15 operation `op-A42-8` có bao nhiêu HTTP attempts, logical operations, server effects? Ticket #42 rev cuối là bao nhiêu?
30. Tại T23, Play đã triển khai 25%/100% chưa? Có thể đóng incident hoàn toàn không?

### D. Thực hiện runbook, support và điều kiện phục hồi

31. Trình bày 6–8 bước incident timeline từ alert tới halt, flag, hotfix và canary.
32. Đề xuất ít nhất 16 ca IR-xx phải chạy thật, bao phủ Play halt, security, DB, offline, hotfix signing, support và metric.
33. Viết 6 dòng thông báo cho người dùng đã cài B nhưng chưa thể update, không hứa auto downgrade.
34. Khi user có draft `PENDING`, support nên tránh ba hành động nào và nên kiểm dữ kiện gì?
35. Hệ thống feature flag đã gửi revision12 nhưng chỉ có 1.800 ACK; kế hoạch cho nhóm chưa ACK là gì?
36. Nếu Google Play Recovery tools chưa available do điều kiện app/track, làm thế nào hỗ trợ user update mà không bypass signing?
37. Khi MDM fleet cũng có bản lỗi nhưng không nằm trong data Play, có dùng nút halt Play cho MDM được không?
38. Viết bảng hard gates giữ/không giữ sau hotfix, phân biệt `ELIGIBLE_FOR_CANARY`, `RAMP_PROPOSED`, `ROLLED_OUT`.
39. Soạn một RCA ngắn nêu root cause, các blockers, hành động đã thực hiện và follow-up owners.
40. Kết luận ở T23: trạng thái B/H/G, flags, support và công việc nào **chưa** hoàn tất?

### Bài nộp

- Bảng cohort B: eligible/assigned/installed/active/flag applied với **đúng mẫu số và cửa sổ**.
- Bảng crash/ANR G/B/H Internal/H Canary, tính **tử số/mẫu số và %**, không cộng các cohort như một population.
- Timeline **T0–T23** với source of truth cho Play state, flag version và hotfix status.
- Hai bảng upgrade **G→H** và **B→H** giữ 120 drafts riêng, kết quả opId/receipt sau lost ACK.
- Ít nhất 16 ca IR-xx có `expected`, `actual`, `testRunId` hoặc `NOT_RUN` nếu chưa test.
- Support memo không khuyên uninstall/xóa dữ liệu, không yêu cầu OTP/token/ảnh nhạy cảm.
- Một trang Incident RCA/ADR nêu chặn rollout, hotfix, đo metrics, owners và tiêu chí đóng.

## 45. Đáp án tự đối chiếu: từ halt đến hotfix và hỗ trợ

<details>
<summary>Mở đáp án sau khi tự giải 40 câu thực hành RC-08</summary>

### 45.1. Hạn chế của dừng rollout và công cụ giảm tác động (câu 1–10)

**1.** Halt staged chặn **phân phối thêm phiên bản đang rollout theo tỷ lệ** cho eligible users theo Play policy, không hạ app của người đã cài. Halt full 100% là công cụ Play hiện có theo điều kiện, có thể phục vụ bản trước cho người **chưa** nhận bản lỗi; không phải uninstall/downgrade. Downgrade installed app có versionCode/schema/signing constraints riêng.

**2.** 10% của 50.000 là **5.000 assigned** theo fixture; thực cài B chỉ **3.200**. Sau halt, Play không đẩy thêm B theo staged release nhưng 3.200 máy đó vẫn chạy B cho tới khi có update/mitigation khác.

**3.** Theo docs hiện hành, halt full không áp dụng internal test tracks, không thể halt first release của một track không có prior live release, không lấy bản trước bị policy violation làm fallback. Phải kiểm feature availability cụ thể; **không** tự động hạ code máy đã update.

**4.** Máy offline đang chạy B không nhận remote config, không tải hotfix và không đọc thông báo Play. Halt chỉ thay **delivery tương lai**. Cần safe fallback embedded, support guidance/IT assisted update khi có mạng và đường khôi phục được kiểm.

**5.** AAB H upload ký `K_UP`, Play APK delivered ký app-signing `K_APP`. APK không tương thích signer/lineage có thể bị Android từ chối in-place update dù versionCode cao.

**6.** G520199 có versionCode thấp hơn B520200; thông thường update không hạ code. Nếu DB đã lên version mới (không xảy ra trong fixture), app cũ có thể không đọc được schema. Hotfix H520201 phải được build mới, giữ package/cert.

**7.** Halt tác động tập **chưa nhận B**; flag tác động client **đã có fallback và thực nhận** config; backend switch chặn server effects nguy hiểm tại điểm kiểm quyền; hotfix sửa code crash ngay cả khi client không nhận flag (sau khi hotfix được cài).

**8.** Data-loss/cross-account leak xác nhận là P0 theo policy: halt và ngăn mutation/hiển thị sai phù hợp, bảo toàn evidence và cho security/data lead xử lý, không đợi metric crash cao.

**9.** Incident Commander, Release Manager có Play rights, Android Lead, QA, Backend/Data, Security/Privacy, SRE và Support Lead. Người thao tác halt/ramp phải có đúng quyền track; quyết định ramp có approval theo tổ chức, không do alert bot tự suy.

**10.** Build/AAB verified chỉ có code/artifact; còn Play track review, install/signature continuity, in-place upgrades, device tests, auth/data protection, sample đủ và support readiness.

### 45.2. Cohort và crash/ANR (câu 11–20)

\[
\text{Rate} = 100\times\frac{\text{unique active devices with ≥1 event}}{\text{active devices in same scoped 24h window}}.
\]

| Nhóm | Crash numerator/denominator | Crash rate | ANR numerator/denominator | ANR rate |
|---|---:|---:|---:|---:|
| **G Baseline** | 10/2.000 | **0,500%** | 4/2.000 | **0,200%** |
| **B Bad** | 96/2.400 | **4,000%** | 24/2.400 | **1,000%** |
| **H Internal** | 3/400 | **0,750%** | 1/400 | **0,250%** |
| **H Canary5%** | 9/1.500 | **0,600%** | 4/1.500 | **0,267%** |

**11.** G crash `10/2000=0,5%`; ANR `4/2000=0,2%`.

**12.** B crash `96/2400=4%>1,5%`; ANR `24/2400=1%>0,6%`. **Cả hai internal stop gates FAIL**, nên T6 halt theo policy, kể cả chưa thấy P0 data loss.

**13.** Tỷ số thô crash `4%/0,5%=8×`. **Không khẳng định thay B gây toàn bộ khác biệt** vì version cohort, device mix, thời gian, feature exposure và telemetry coverage có thể khác.

**14.** Tỷ số thô ANR `1%/0,2%=5×`, với mẫu số active 2.400 so 2.000 ở hai cửa sổ; crash devices và ANR devices có thể overlap, không cộng raw counts để lấy unique impacted.

**15.** `50.000×0,10=5.000 assigned` theo fixture; **không phải** đã cài.

**16.** Trong 5.000 assigned, B installed: `3.200/5.000×100=64%`. Trong tổng 50.000 eligible: `3.200/50.000×100=6,4%`. Hai mẫu số có nghĩa khác nhau.

**17.** `2.400/3.200×100=75%` B installed có active telemetry trong cửa sổ. 800 còn lại không được chứng minh là không crash; họ có thể không mở app/không telemetry.

**18.** Flag ACK coverage trong reachable: `1.800/2.000×100=90%`. Trong B installed: `1.800/3.200×100=56,25%`. Không tráo hai tỷ lệ trong incident report.

**19.** Installed partition: 1.800 có ACK, 200 reachable chưa ACK, 1.200 chưa reachable. Chưa có ACK là `200+1.200=1.400` hay `1.400/3.200×100=43,75%`. Điều này không xác nhận 1.400 chắc chắn chưa có policy; một số có thể thiếu telemetry.

**20.** Config issue không đảm bảo app fetch/validate/apply, máy offline không gửi crash logs kịp, crash có thể xảy ra trước config fetch và policy ACK không chứng minh business journey thành công. Cần hotfix và device tests.

### 45.3. Hotfix gating, support và offline (câu 21–30)

**21.** H Internal crash `3/400×100=0,75%`, ANR `1/400×100=0,25%`. Cả hai dưới giới hạn mô phỏng.

**22.** H internal có `400≥300`, crash/ANR trong giới hạn và required integrity/device gates PASS theo fixture, nên **được đề xuất/đủ điều kiện bắt đầu canary5% sau approval**. `400<1.000` chưa đủ cho policy ramp25% (cũng chưa phải production canary data).

**23.** H canary crash `9/1500×100=0,600%`, ANR `4/1500×100≈0,267%` làm tròn 3 chữ số thập phân.

**24.** `0,600<1,5`, `0,267<0,6`, `1500≥1000` và DATA/UPGRADE/CODE_SIGN/MAPPING/PROVENANCE/SUPPORT theo fixture PASS → **RAMP_PROPOSED**. Chưa có Play action tăng 25%, vẫn ở **5%** khi kết thúc.

**25.** So tỷ lệ B4% với H0,6% cho relative difference `1−0,6/4=85%` dưới dạng **số học mô tả hai cohort**. Nhưng gọi hotfix **gây giảm chính xác 85%** là không đủ cơ sở vì không phải randomized comparable cohorts/time exposures; chưa kiểm bias/instrumentation/confounders và độ bất định.

**26.** Support có `60+24+16+20=120` tickets. Tỷ lệ: crash `60/120=50%`; draft concern `24/120=20%`; login `16/120≈13,33%`; other `20/120≈16,67%`. Không gọi 120 unique users.

**27.** 24 tickets chỉ hỏi về pending status, **không** chứng minh mất 24 drafts. Cần DB snapshot, opId, receipt, revision, account scope và kiểm local-vs-server; không hướng dẫn wipe dữ liệu.

**28.** G→H giữ 120/120, B→H giữ 120/120 **trên hai bản sao seed riêng**. Hai test cases không tương ứng 240 unique production users, cũng không phải 240 server operations.

**29.** Chỉ B→H sync `op-A42-8`: **2 HTTP mutating attempts, 1 logical operation, 1 server effect**, ticket #42 rev**8**. G→H không gửi HTTP.

**30.** T23 **H 5% canary**, B halted; **chưa** ramp25/100, support offline machines chưa resolved. Có thể chuyển incident sang monitoring/follow-up có owner, chưa đủ chứng cứ để tuyên đóng hoàn toàn.

### 45.4. Quy trình, user communication và RCA (câu 31–40)

**31.** Tối thiểu: (1) định danh phiên bản/cohort/metrics; (2) đặt severity và chỉ huy; (3) halt staged distribution có audit; (4) server flag/fallback và kiểm ACK; (5) security/data review; (6) fix root code + test old/bad upgrades; (7) release AAB mới qua protected review/test tracks; (8) canary theo sample và support follow-up.

**32.** Ví dụ **28 ca ưu tiên** để lên kế hoạch thực thi: `IR-02`, `IR-04`, `IR-05`, `IR-08`, `IR-12`, `IR-19`, `IR-20`, `IR-26`, `IR-27`, `IR-29`, `IR-31`, `IR-34`, `IR-35`, `IR-37`, `IR-38`, `IR-39`, `IR-41`, `IR-50`, `IR-52`, `IR-58`, `IR-61`, `IR-63`, `IR-67`, `IR-68`, `IR-70`, `IR-72`, `IR-78`, `IR-80`. Đây là **28 ca được liệt kê** (nhiều hơn tối thiểu 16); tất cả `NOT_RUN` nếu chưa có test run thực ngoài fixture.

**33.** Thông báo có thể nêu: phát hiện crash map offline ở B5.2.0; đã dừng phân phối B; người đã cài vẫn có thể gặp lỗi; tạm tránh map nâng cao nhưng giữ draft cục bộ; không uninstall/xóa app data nếu còn PENDING; chờ bản sửa qua Play chính thức và liên hệ support nếu còn lỗi. Không nói tự downgrade/ETA chắc chắn.

**34.** Tránh **uninstall**, **clear app storage/cache không qua phân tích**, **cài APK từ nguồn không chính thức hoặc đổi account khi chưa bảo vệ drafts**. Hỏi versionCode, channel, state PENDING, mô tả crash, OS và network; không thu OTP/token.

**35.** Trong 1.400 chưa có ACK: xác định 200 reachable chưa xác nhận và 1.200 chưa reachable, kiểm telemetry/config pipeline và thiết bị offline, dùng hotfix binary/fallback/support channel; không tự ép config applied. Tránh gửi push lặp gây phiền hoặc lộ dữ liệu.

**36.** Khi Recovery tools không đủ điều kiện, hướng dẫn update qua Play Store page chính thức sau khi hotfix available, hoặc dùng SDK Play In-App Updates **nếu app đã hỗ trợ và eligible**, hoặc enterprise IT cho MDM. Không bypass signer/cài APK lạ.

**37.** Không. MDM direct APK/alternative store có cơ chế riêng: IT admin pause deployment, ký APK cùng package/cert versionCode cao hơn, test offline drafts. Play halt không điều khiển những APK MDM đã được cài.

**38.** Bảng verdict:

| Cấp độ | Đã kiểm theo fixture | Kết luận |
|---|---|---|
| B staged10 | 4% crash, 1% ANR | **HALTED**; không resume |
| H internal | 400 active, 0,75/0,25%, integrity PASS | **ELIGIBLE_FOR_CANARY5** sau approval |
| H production canary5 | 1.500 active, 0,6/0,267%, integrity PASS | **RAMP_25_PROPOSED**, cần approval |
| H production25/100 | Chưa có thao tác hay telemetry | **NOT_ROLLED_OUT** ở các mức đó |

**39.** RCA mẫu:

> `MOB-REL-08`, B520200: offline map renderer dereference `tileIndex!!` khi cache index trống; Android QA thiếu empty-cache offline repro trên đường map. Sau 24h B có crash4%/ANR1% trên cohort2400 active, vượt internal gates. Release Manager halt staged10 trên Play; app B đã cài không được downgrade. Team phát policy revision12 tắt map nâng cao nhưng chỉ thấy 1.800 ACK/3.200 installed, nên không coi mitigation đầy đủ. Android Lead tạo H520201 null guard+fallback; QA giữ 120/120 drafts ở cả G→H và B→H, backend ledger chứng minh một effect từ hai attempts. H internal 400 active đạt điều kiện canary5; H canary1500 active đạt điều kiện đề xuất ramp25. Support Lead tiếp tục chăm sóc máy B offline, privacy review và cập nhật thông báo; Release Manager chưa triển khai 25%/100%.

**40.** T23: B520200 **HALTED**, H520201 **5% production canary**, G520199 vẫn ở thiết bị chưa nâng; flag revision12 **1.800 ACK** trong B installed snapshot. 120 support tickets chưa được chứng minh resolved. Chưa ramp25/100, chưa bảo đảm B offline đã update; cần monitor, hỗ trợ và approval trước khi mở rộng.

### 45.5. Điểm tự kiểm cuối cùng

- Ngưỡng **crash1,5%/ANR0,6%** chỉ là internal fixture, không phải chính sách Google Play.
- Ngưỡng **Play vitals1,09%/0,47%** dùng cho metric do Play định nghĩa, không tự áp lên mọi cohort.
- **Halt là containment**, không là downgrade installed.
- **Flag ACK không là completed workflow** và **không bao phủ offline users**.
- **B→H** tạo 1 server effect; G→H không gửi HTTP; không cộng hai fixtures.
- 25% chỉ được **đề xuất**, không được gọi đã launched.
- Support ticket count không là unique affected users hay confirmed data loss.
- Không đóng incident chỉ từ PR merge hoặc Play AAB accepted.

</details>

## 46. Kotlin: mô hình gate bảo thủ cho hotfix rollout

Đây là **pure Kotlin policy evaluator** để ngăn dashboard/CI tự tuyên `GO` khi thiếu evidence. Mọi số liệu phải lấy từ **trusted test/telemetry reports**, gắn `runId`, source, window và approval; không gửi kết quả do app client tự điền rồi coi là kiểm chứng.

~~~kotlin
enum class HotfixAction {
    START_CANARY_5_PERCENT,
    PROPOSE_RAMP_25_PERCENT
}

enum class HotfixDecision {
    ELIGIBLE_FOR_CANARY,
    RAMP_PROPOSED,
    HOLD_INSUFFICIENT_EVIDENCE,
    BLOCK
}

data class HotfixEvidence(
    val activeDevices24h: Int?,
    val userPerceivedCrashDevices: Int?,
    val userPerceivedAnrDevices: Int?,
    val oldToHotfixDraftsRetained: Int?,
    val badToHotfixDraftsRetained: Int?,
    val oldToHotfixDraftsExpected: Int = 120,
    val badToHotfixDraftsExpected: Int = 120,
    val accountIsolationPassed: Boolean?,
    val noDuplicateBusinessEffectPassed: Boolean?,
    val offlineMapFallbackPassed: Boolean?,
    val signingAndVersionPassed: Boolean?,
    val reviewedArtifactPassed: Boolean?,
    val supportPlanReady: Boolean?,
    val observedOnProductionCanary: Boolean
)

fun assessHotfix(
    e: HotfixEvidence,
    action: HotfixAction
): HotfixDecision {
    // Block on any known critical safety failure before
    // considering missing or incomplete evidence.
    val safetyChecks = listOf(
        e.accountIsolationPassed,
        e.noDuplicateBusinessEffectPassed,
        e.offlineMapFallbackPassed,
        e.signingAndVersionPassed,
        e.reviewedArtifactPassed,
        e.supportPlanReady
    )
    if (safetyChecks.any { it == false }) {
        return HotfixDecision.BLOCK
    }

    if (e.oldToHotfixDraftsRetained != null &&
        e.oldToHotfixDraftsRetained != e.oldToHotfixDraftsExpected
    ) {
        return HotfixDecision.BLOCK
    }
    if (e.badToHotfixDraftsRetained != null &&
        e.badToHotfixDraftsRetained != e.badToHotfixDraftsExpected
    ) {
        return HotfixDecision.BLOCK
    }

    // Unknown test status must not be reported as PASS.
    if (safetyChecks.any { it == null } ||
        e.oldToHotfixDraftsRetained == null ||
        e.badToHotfixDraftsRetained == null ||
        e.activeDevices24h == null ||
        e.userPerceivedCrashDevices == null ||
        e.userPerceivedAnrDevices == null
    ) {
        return HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE
    }

    val active = e.activeDevices24h
    val crashed = e.userPerceivedCrashDevices
    val anr = e.userPerceivedAnrDevices

    if (active <= 0 || crashed !in 0..active ||
        anr !in 0..active ||
        e.oldToHotfixDraftsExpected <= 0 ||
        e.badToHotfixDraftsExpected <= 0
    ) {
        return HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE
    }

    // Internal fixture thresholds, NOT Google Play policy.
    val crashRate = crashed.toDouble() / active
    val anrRate = anr.toDouble() / active
    if (crashRate >= 0.015 || anrRate >= 0.006) {
        return HotfixDecision.BLOCK
    }

    return when (action) {
        HotfixAction.START_CANARY_5_PERCENT -> {
            if (active >= 300) {
                HotfixDecision.ELIGIBLE_FOR_CANARY
            } else {
                HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE
            }
        }
        HotfixAction.PROPOSE_RAMP_25_PERCENT -> {
            if (!e.observedOnProductionCanary ||
                active < 1_000
            ) {
                HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE
            } else {
                HotfixDecision.RAMP_PROPOSED
            }
        }
    }
}
~~~

### Điều mã này không quyết định

- `RAMP_PROPOSED` **không gọi Google Play API** và không có quyền thay đổi staged percentage.
- Nó không chứng minh sample thật là *unique daily active devices*, không kiểm timezone/coverage, không thống kê confidence interval.
- Nó chưa phân biệt các model/Android versions/low-RAM tiers; sản phẩm thật cần guardrails per cohort.
- Không tự kiểm CRC/SHA-256, Play App Signing, Room DB physical content hoặc users' consent.
- Thay thresholds, gate versions hoặc định nghĩa `activeDevices24h` phải được policy owner duyệt trước khi xem outcome.
- `dataPreservedOld`/`Bad` chỉ được xác nhận từ **hai test fixture thật** và backend receipts.
- Một account leak production P0 sẽ chặn rollout ngay cả khi unit test của model trả PASS; cần incident state riêng với authority cao hơn.

Mục tiêu là **giúp đọc và truyền đạt evidence**: dấu hiệu *chưa đủ*, *chặn*, *đủ điều kiện để xin phê duyệt*; không tự động hoá quyết định đạo đức/bảo mật thành một hàm Boolean.

## 47. JUnit: test cổng quyết định và phản ví dụ nguy hiểm

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class HotfixGatePolicyTest {
    private fun evidence(
        active: Int,
        crash: Int,
        anr: Int,
        onProductionCanary: Boolean
    ) = HotfixEvidence(
        activeDevices24h = active,
        userPerceivedCrashDevices = crash,
        userPerceivedAnrDevices = anr,
        oldToHotfixDraftsRetained = 120,
        badToHotfixDraftsRetained = 120,
        accountIsolationPassed = true,
        noDuplicateBusinessEffectPassed = true,
        offlineMapFallbackPassed = true,
        signingAndVersionPassed = true,
        reviewedArtifactPassed = true,
        supportPlanReady = true,
        observedOnProductionCanary = onProductionCanary
    )

    @Test
    fun internalSampleAllowsProposalToStartCanary() {
        val internal = evidence(400, 3, 1, false)
        assertEquals(
            HotfixDecision.ELIGIBLE_FOR_CANARY,
            assessHotfix(
                internal, HotfixAction.START_CANARY_5_PERCENT
            )
        )
    }

    @Test
    fun internalSampleDoesNotAllow25PercentRamp() {
        val internal = evidence(400, 3, 1, false)
        assertEquals(
            HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE,
            assessHotfix(
                internal, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun productionCanaryQualifiesForRampProposalOnly() {
        val canary = evidence(1500, 9, 4, true)
        assertEquals(
            HotfixDecision.RAMP_PROPOSED,
            assessHotfix(
                canary, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun oneLostOfflineDraftAlwaysBlocks() {
        val canary = evidence(1500, 9, 4, true)
            .copy(badToHotfixDraftsRetained = 119)
        assertEquals(
            HotfixDecision.BLOCK,
            assessHotfix(
                canary, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun unknownSecurityEvidenceNeverBecomesPass() {
        val canary = evidence(1500, 9, 4, true)
            .copy(accountIsolationPassed = null)
        assertEquals(
            HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE,
            assessHotfix(
                canary, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun knownAuthLeakBlocksRegardlessOfCrashRate() {
        val canary = evidence(1500, 0, 0, true)
            .copy(accountIsolationPassed = false)
        assertEquals(
            HotfixDecision.BLOCK,
            assessHotfix(
                canary, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun canaryWith20SamplesCannotRamp() {
        val shortRun = evidence(20, 0, 0, true)
        assertEquals(
            HotfixDecision.HOLD_INSUFFICIENT_EVIDENCE,
            assessHotfix(
                shortRun, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }

    @Test
    fun badBuildIsBlockedForCrashAndAnr() {
        val bad = evidence(2400, 96, 24, true)
        assertEquals(
            HotfixDecision.BLOCK,
            assessHotfix(
                bad, HotfixAction.PROPOSE_RAMP_25_PERCENT
            )
        )
    }
}
~~~

**Các đoạn mã Kotlin/JUnit chưa được chạy trên Gradle/project thật.** Không hiểu `assertEquals(...)` trong tài liệu là bằng chứng Android release trên device thành công; phần này chỉ minh họa policy đã xác định.

### Cần test riêng việc thống kê tử số

- Nhiều crash events của cùng một thiết bị trong ngày chỉ tính một device-day crash.
- Một thiết bị vừa crash vừa ANR có thể thuộc hai numerator, không cộng thành hai unique impacted users.
- Ingest events trễ phải gắn event time và versionCode tại lúc xảy ra.
- Device có hai app versions trong cùng ngày phải có policy attribution rõ, không tùy ý nhân đôi active denominator.
- SDK telemetry thiếu do offline/crash-before-init tạo coverage bias.
- Play Vitals và app SDK analytics không chắc cho cùng rate trên cùng window.
- Security/data incident có cơ chế hard stop độc lập mọi performance gate.

## 48. Biểu mẫu Incident Command / Release Decision Record

Sử dụng mẫu **YAML minh họa**, không ghi thành file khác ngoài bài học này:

~~~yaml
incident_id: "MOB-REL-08"
severity: "P1"
status: "CANARY_MONITORING"
opened_at: "2026-12-12T09:10:00+07:00"
app:
  package_name: "com.example.field"
  track: "production"
  old_good_version_code: 520199
  bad_version_code: 520200
  hotfix_version_code: 520201
bad_release:
  initial_percent: 10
  halted_at: "2026-12-12T09:12:00+07:00"
  provider_halt_confirmed_at: "2026-12-12T09:18:00+07:00"
  installed_snapshot: 3200
  daily_active_scope: 2400
  unique_crash_devices: 96
  unique_anr_devices: 24
mitigation:
  map_flag_revision: 12
  installed_snapshot: 3200
  reachable_snapshot: 2000
  applied_acks: 1800
  not_ack_reachable: 200
  not_reachable: 1200
hotfix:
  source_sha: "<reviewed-commit-id>"
  aab_sha256: "<verified-file-digest>"
  upload_signer: "K_UP"
  installed_app_signer: "K_APP"
  current_percent: 5
  measured_active_24h: 1500
  measured_unique_crashes_24h: 9
  measured_unique_anrs_24h: 4
  data_integrity_result: "PASS_IN_FIXTURE"
  proposed_next_percent: 25
  proposed_next_status: "AWAITING_APPROVAL"
support:
  tickets_total: 120
  confirmed_resolved_count: "NOT_PROVIDED"
  offline_bad_users_follow_up: "OPEN_WITH_OWNER"
approvals:
  incident_commander: "role-or-audit-id"
  release_manager: "role-or-audit-id"
  qa: "role-or-audit-id"
  data_security: "role-or-audit-id"
release_status:
  hotfix_25_percent: "NOT_LAUNCHED"
  hotfix_100_percent: "NOT_LAUNCHED"
  incident_fully_resolved: false
~~~

Các placeholder trong YAML **không phải SHA/digest đã tồn tại**. Mẫu này nhắc người vận hành tách `CODE_FIXED`, `ARTIFACT_TESTED`, `TRACK_ACCEPTED`, `LIVE_PERCENT`, `APPLIED_FLAG`, `ISSUE_RESOLVED`. Trong release thật, source of truth cần có audit trail và quyền cập nhật, không cho ai sửa `"PASS_IN_FIXTURE"` thành production PASS mà không chạy tests.

## 49. Dashboard theo thời gian và các câu hỏi phải hỏi khi đọc số

Một dashboard vận hành có thể chia ba bảng, đặt cạnh nhau nhưng **không nhập chung mẫu số**:

| Bảng | Chỉ số, dimension | Mục đích |
|---|---|---|
| **Release state** | Track, versionCode, percent, action/approval, package/signing, installed estimate | Phân biệt đã phát hành và đã cài |
| **User/system health** | DAU device-days, user-perceived crash/ANR, high-impact journeys, authz/409, opId duplicate ledger | Quyết định halt/ramp theo cohort |
| **Recovery/support** | Flag ACK by version, hotfix install/update availability, tickets by primary category, open/closed cases, offline cohort | Đánh giá bản lỗi đã cài được xử lý đến đâu |

### Câu hỏi phân tích trước khi tuyên “an toàn”

1. Tử số crash/ANR tính **unique active devices theo đúng window** chưa?
2. Có coverage cho Android API/device model/low-RAM mà crash chủ yếu xảy ra không?
3. Telemetry bản lỗi có đến trễ hơn bản hotfix không?
4. Tỷ lệ update percent được Play assign hay đã thực cài?
5. User nào đã nhận flag revision12, user nào offline, ai crash trước fetch?
6. Hai upgrade fixtures có `pending outbox` và media attachments không?
7. Việc mất một HTTP ACK có tạo duplicate business effect không?
8. Có 401/403/409 phát sinh mới, đặc biệt sau A logout/B login không?
9. Có tester/MDM users bị đưa vào production cohort một cách sai không?
10. Bao nhiêu support tickets vẫn open, bao nhiêu user còn ở bản lỗi?
11. Đã có Play Console approval cho 25% hay **chỉ** có `RAMP_PROPOSED`?
12. Có root-cause fix và theo dõi đủ lâu trước khi tăng blast radius không?

### Biểu đồ mô tả minh họa

~~~text
WINDOW            BUILD     ACTIVE  CRASH UNIQUE  ANR UNIQUE  CRASH% ANR%
10→11 Dec 08:00   G          2000       10           4       0.50   0.20
11→12 Dec 09:00   B          2400       96          24       4.00   1.00
13→14 Dec 07:00   H/internal  400        3           1       0.75   0.25
14→15 Dec 08:00   H/canary   1500        9           4       0.60   0.267
~~~

**Không nối bốn điểm thành một biểu đồ time series liên tục mà không hiển thị cohort/window differences.** Chúng là quan sát của bốn tập mẫu, không phải bốn phép đo lặp cùng một population bất biến. Mỗi số liệu trong bảng này thuộc fixture, không là báo cáo vận hành của app thật.

## 50. Checklist Release Manager: trước, trong và sau khi halt Play

### Trước incident — chuẩn bị trước khi phát hành

- [ ] Có **runbook dừng staged và full rollout** theo Play Console policy hiện hành, quyền truy cập/release owner được xác minh.
- [ ] Có bảng `packageId`, `track`, `versionCode`, `versionName`, upload/app signing cert role, AAB digest và CI source SHA.
- [ ] Có cơ chế phân biệt **10% assigned, installed version và active device cohort**, không trộn những số này.
- [ ] Đã công bố **hard stop** cho data loss/authz leak, crash/ANR và support impact.
- [ ] Rollout plan có các mức 1/5/10/25/50/100% **theo policy nội bộ**, không coi các con số là menu cố định của Play.
- [ ] Có named approvers và emergency delegated access nhưng không cấp console publish quyền rộng cho mọi dev.
- [ ] Có test track để cài **Play-delivered APKs**, không chỉ thử debug APK.
- [ ] Có số liên lạc on-call, internal status channel, Support Lead, Security/Data Lead.
- [ ] Có feature flag/kill switch đã kiểm trên app old/new, với offline behavior.
- [ ] Có kế hoạch versionCode allocator và signing key disaster recovery; không tạo keystore mới trong lúc P1 mà không review.
- [ ] Có user support contact hợp lệ, status page/FAQ được phê duyệt.
- [ ] Tài liệu này phải được **diễn tập**: một nút trong Console chỉ hoạt động nếu account có quyền và release đủ điều kiện.

### Khi incident bắt đầu

- [ ] Xác định đúng **app, package, track, release code** đang có lỗi, không dừng nhầm release.
- [ ] Ghi cảnh báo đầu tiên theo timezone, metric source và số lượng mẫu.
- [ ] Đánh severity; nếu P0 privacy/data thì kích hoạt incident response độc lập crash thresholds.
- [ ] **Halt staged rollout** nếu đang phân phối B có hại; ghi confirm state + audit/time.
- [ ] Nếu đã 100%, kiểm tính đủ điều kiện **halt fully rolled-out release** theo Play Console, không tự suy.
- [ ] Ghi cụ thể **đã cài thì không tự hạ phiên bản** trong incident timeline.
- [ ] Dừng auto-ramp, freeze release commands và review các publishing API integrations.
- [ ] Thông báo Android/Backend/QA/Security/Support về trạng thái mới, không gửi private keys/logs có PII.
- [ ] Điều tra phân bố theo OS/device/region/install source, đặc biệt bản cũ và bản lỗi cùng tồn tại.
- [ ] Theo dõi user đã cài và máy offline, không nghĩ việc halt làm hết support impact.

### Trước phát hotfix

- [ ] New hotfix `versionCode` **cao hơn bad version**, same app identity/signing trust.
- [ ] AAB ký upload key đúng và Play delivery signature tương thích.
- [ ] Old→H và Bad→H được QA thử nâng **có dữ liệu thật dạng fixture**, không uninstall.
- [ ] Không destructive migration hoặc backward-incompatible API change chưa được kiểm.
- [ ] Test offline/no-cache case từng gây crash và essential journeys khác.
- [ ] Build release-like, R8, ABI, permission, native SDK/device tiers có coverage.
- [ ] `Android vitals`, app analytics và backend events có source rõ, biết reporting delay.
- [ ] Có câu trả lời support cho máy đã cài và máy chưa có update.
- [ ] Device/asset/network/MDM channels được đánh giá riêng nếu app phân phối nhiều nơi.
- [ ] Không bật 25/100% khi mới có `RAMP_PROPOSED`, chưa có approved Play action.

### Sau khi mở H canary

- [ ] Theo dõi active device-day numerator và denominator, không chỉ crash events.
- [ ] Theo dõi **authz violations, lost drafts, duplicate operations**, coi là hard-stop.
- [ ] Flag issued/ACK/client applied và online/offline coverage được phân loại.
- [ ] Cập nhật Support với trạng thái **thật** của track, không dùng “đã publish 100%” khi đang 5%.
- [ ] Pause/ramp audit và approvals được lưu theo thời gian.
- [ ] Các tickets liên quan người dùng bản B offline được gán owner/follow-up.
- [ ] Khi đóng incident, có postmortem, follow-up actions và bằng chứng đã xử lý tác động còn lại.

## 51. Checklist Android + Backend: fix an toàn trên bản đã cài

### Android native/công việc chạy nền

- [ ] Có reproducer crash đúng device/cache/network state, không chỉ debugger máy phát triển.
- [ ] Crash trước remote config fetch được kiểm, có binary fallback khi cần.
- [ ] Đổi renderer/feature flag không sửa sai `accountScope`/resource authorization.
- [ ] `Application` startup, `Activity` lifecycle, process death và background recovery không tạo lặp init/network.
- [ ] WorkManager sync giữ outbox opId, không enqueue hai work requests gây double mutation.
- [ ] `PENDING`/`ACKED`/`CONFLICT` dùng server receipt/revision, không theo UI animation.
- [ ] Room schema paths kiểm mọi supported source versions; không chọn destructive fallback cho user data.
- [ ] Old G/B và hotfix H đều có đường gọi API còn hỗ trợ.
- [ ] Dữ liệu offline/attachments/session keys tồn tại qua in-place update.
- [ ] Có test logout A→login B và server 403 cho resource A.
- [ ] UI accessibility/error states giữ rõ ngay cả trong safe fallback.
- [ ] Low-RAM/Android API và no-network matrix có expected result trước khi canary.
- [ ] Privacy telemetry không ghi raw token/phiếu/media/precise location.
- [ ] Signed production artifact build đúng, dSYM tương đương iOS không áp; Android R8 mapping/proguard symbols được lưu để symbolicate stacktraces.

### Backend/data và kill switches

- [ ] Có server-side authz, không dựa client feature flag.
- [ ] Kill switch cho write path có typed 4xx/5xx/rate-limit semantics phù hợp, không ngầm ACK pending.
- [ ] Idempotency ledger được kiểm sau lost HTTP ACK, duplicate opIds/body mismatch.
- [ ] Có quan sát số PENDING/retry/409/403 và backlog, không xóa hàng đợi khi lỗi.
- [ ] Thay đổi policy có owner, audit log, target version và TTL/safe default.
- [ ] Có thể quay lại config cũ **khi điều đó vẫn an toàn**; không auto resume bản B.
- [ ] Feature flag ACK chỉ dùng cho coverage, không coi business journey success.
- [ ] Có recovery/repair plan nếu phát hiện data loss, tách khỏi crash hotfix.
- [ ] Có backup policy và policy không export dữ liệu khách hàng qua chat.
- [ ] Có rate-limit khi mở lại hàng đợi, tránh stampede/duplicate effects.

### QA/observability

- [ ] Tách raw crash events và unique user-perceived affected device-days.
- [ ] Giữ exact 24h windows, app version, OS/API/device tier, active denominator.
- [ ] Xác định Play vitals vs client SDK analytics và thời gian trễ.
- [ ] Mọi hard gate có result `PASS/BLOCK/NOT_RUN/INSUFFICIENT_EVIDENCE`.
- [ ] Test code policy không được gọi là device release QA.
- [ ] Lab pass không được gọi production recovery.
- [ ] `RAMP_PROPOSED` không có side effect lên Play Console.
- [ ] Có rollback rehearsal cho hotfix H nếu cũng xảy ra lỗi.

## 52. Checklist Support/Customer Operations: người dùng và dữ liệu phải được bảo vệ

### Khi tiếp nhận

- [ ] Support biết rõ B520200 là version lỗi và H520201 là hotfix trong **fixture**, phải thay bằng version thực khi áp dụng.
- [ ] Hỏi app version/install source/OS/affected journey/network/draft status với dữ liệu tối thiểu.
- [ ] Không yêu cầu OTP/password/refresh token/Google account secrets.
- [ ] Không yêu cầu gửi ảnh phiếu nhạy cảm nếu có thể dùng redacted diagnostics.
- [ ] Không hướng dẫn uninstall/clear storage khi còn bản nháp PENDING.
- [ ] Không ép người dùng cài unsigned APK hoặc APK ký sai app-signing cert.
- [ ] Mỗi ticket có primary category + severity + owner + privacy consent/source.
- [ ] Ticket volume không bị biến thành unique affected users trên dashboard.
- [ ] Có đường escalation security/data incident riêng so với UI crash.

### Khi đang halt nhưng chưa có hotfix

- [ ] Giải thích Play halt **không tự downgrade** bản đã cài.
- [ ] Workaround chỉ nêu điều QA xác nhận không mất dữ liệu.
- [ ] Máy offline có đường tư vấn riêng, không yêu cầu luôn phải fetch flag.
- [ ] Những người không thể mở app vẫn có đường liên hệ bên ngoài app.
- [ ] MDM/enterprise IT có playbook riêng, không giả Play Console quản lý installer.
- [ ] Có cập nhật định kỳ theo incident policy, không hứa ETA chưa có.
- [ ] Có FAQ cho bản nháp chưa sync và cách xác định status/receipt.
- [ ] Các lời nhắn công khai được Security/Privacy review khi có nguy cơ dữ liệu.

### Khi hotfix đã được phát

- [ ] Chỉ nói “hotfix có trên Play” khi release/track cho **đúng user** đã có.
- [ ] Nếu đang 5%, nói phân phối giới hạn; user chưa đủ điều kiện có thể không thấy.
- [ ] Hướng dẫn nâng app qua nguồn **chính thức**, không bypass Play App Signing.
- [ ] Trước Immediate In-App Update, app phải bảo vệ unsaved drafts.
- [ ] Sau update, hướng dẫn kiểm lại phiếu, outbox và quyền truy cập.
- [ ] Người dùng báo vẫn lỗi được tạo follow-up với versionCode mới, không tự đóng ticket.
- [ ] Có policy hỗ trợ trường hợp chưa thể recover local data, không hứa hồi phục chắc chắn.
- [ ] Google Play support obligations cho paid/IAP và urgent Google notices được theo dõi theo phạm vi tài liệu.
- [ ] Ticket chỉ đóng khi có tiêu chí giải quyết, không chỉ vì support đã gửi email.
- [ ] QA/Release nhận tín hiệu user feedback để quyết định ramp/halt.

## 53. Những phản mẫu dễ biến sự cố nhỏ thành sự cố lớn

| Phản mẫu | Vì sao nguy hiểm | Thay bằng |
|---|---|---|
| “Halt rollout là rollback bản đã cài” | Máy đã cài giữ bad version | Phân biệt distribution vs device state |
| “100% rồi không thể halt bao giờ” | Bỏ sót công cụ Play hiện hành có điều kiện | Kiểm full-release halt eligibility |
| “Halt full là OS tự downgrade” | Không có binary downgrade hàng loạt | Hotfix versionCode cao hơn |
| “Rollout10% tức 5.000 đã cài” | Assigned khác installed | Log cả eligible/assigned/installed |
| “Đã gửi config, mọi máy đều tắt map” | Offline/telemetry/client crash | Đo ACK + binary fallback |
| “ACK flag tức không crash nữa” | ACK không phải journey success | Theo dõi task/crash separate |
| “Backend switch có thể ACK hết pending” | Thất lạc dữ liệu/duplicate mutations | Receipt/ledger reconciliation |
| “App không còn log data-loss nghĩa data sạch” | Missing telemetry có thể che lỗi | DB tests+support investigation |
| “Một data leak nhỏ không cần halt nếu P95 tốt” | Hard privacy violation | P0 protocol |
| “Crash events/MAU là user-perceived crash rate” | Mẫu số sai | Unique active device-day |
| “Vượt Google vitals 1,09% thì luôn phải halt ngay” | Threshold Play khác nội bộ/risk | Định nghĩa policy và severity |
| “Dưới 1,09% là an toàn” | Data/authz có thể fail | Independent hard gates |
| “So hai cohort khác nhau ⇒ fix cải thiện chính xác 85%” | Selection/coverage bias | Controlled analysis and caveats |
| “400 internal samples đủ ramp25” | Minimum n1000 riêng | HOLD ramp |
| “RAMP_PROPOSED nghĩa đã tăng tỷ lệ” | Chưa có Play action | State/audit separation |
| “B đã halt nên không cần support nữa” | 3.200 máy đã cài còn bị ảnh hưởng | Hotfix + support |
| “Bản G code thấp có thể upload đè lên B” | Android update/version constraints | H new higher versionCode |
| “Sửa crash bằng destructive Room migration” | Mất offline drafts | Explicit migrations/repair |
| “Uninstall cho sạch rồi cài lại” | Dữ liệu app-private có thể mất | In-place update test |
| “UI safe fallback có thể thay server authz” | Không chặn truy cập trực tiếp API | Backend authorization |
| “Force update qua APK từ nhóm chat” | Signing/supply-chain risk | Play/MDM official channel |
| “Recovery prompt hoạt động cho mọi app” | Play App Signing/AAB eligibility/exceptions | Check availability and fallback |
| “Immediate update được phép bỏ draft chưa lưu” | Data loss | Commit durable local data first |
| “Chỉ test fresh install của hotfix” | Không thấy schema/state sau B | Test G→H và B→H |
| “Dùng signed AAB là đủ test” | Runtime/Play-delivered APK khác | Internal track device QA |
| “Hotfix phát 5% tức user nào cũng đã thấy” | Eligibility/installation delay | Scope-specific messaging |
| “120 tickets là 120 người bị crash” | Một ticket/user khác nhau, categories khác | Ticket taxonomy |
| “24 hỏi pending = 24 drafts bị mất” | Triệu chứng khác confirmed loss | Outbox/ledger investigation |
| “Hỏi khách hàng gửi OTP để debug login” | Xâm phạm bảo mật | Safe diagnostics |
| “Clear cache luôn vô hại” | Offline/attachment state khác nhau | Storage-aware advice |
| “Hứa ETA khi chưa biết Play review” | Cam kết không có bằng chứng | Update status honestly |
| “Play internal test accepted = published100%” | Track/state khác | Approved/published status per track |
| “MDM sẽ được Play halt hộ” | Channel control riêng | IT deployment pause |
| “Không có user report ⇒ không còn lỗi” | Support/analytics coverage thiếu | Active monitoring |
| “Một JUnit gate PASS = production QA PASS” | Chỉ kiểm logic report | Device + server evidence |
| “Đóng incident khi PR merged” | User affected/outage còn | Exit criteria and follow-up |
| “Không làm postmortem vì đã chữa” | Lặp sự cố | Owner/verification/regression plan |

**Một playbook có giá trị khi đội khác có thể dùng nó vào thời điểm khẩn cấp mà không phá dữ liệu, quyền truy cập hay chuỗi ký ứng dụng.** Vì thế cần diễn tập **cả thao tác halt** lẫn **đường hỗ trợ máy đã cài bản lỗi và offline**.

## 54. Nguồn tham khảo chính thức và kiểm chứng theo thời điểm

Tài liệu dưới đây được kiểm tra cho nội dung **ngày 15/12/2026**. Google Play Console và Android SDK/policies có thể đổi giao diện, quyền và mức hỗ trợ; trước khi thực hiện incident thật, dùng **docs/Console hiện hành** và quyền tài khoản được cấp. **Không** suy những ngưỡng nội bộ giả định RC-08 là yêu cầu Google.

### Google Play: staged release, halt và hỗ trợ người dùng

- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): staged update%, halt/resume, users already updated remain on release.
- [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429): 100% halt conditions, eligible previous release, not first/internal track, no downgrade of installed.
- [Google Play Console Help — Control when app changes are reviewed and published](https://support.google.com/googleplay/android-developer/answer/9859654): managed publishing, review/exception nuances.
- [Google Play Console Help — Prompt users to update to your latest app version](https://support.google.com/googleplay/android-developer/answer/13812041): Recovery tools, AAB/Play App Signing requirements and exceptions.
- [Google Play Console Help — How to support your app's users](https://support.google.com/googleplay/android-developer/answer/113477): developer support contact, paid app/IAP response obligations, urgent notices.
- [Google Play Console Help — Monitor your app's technical quality with Android vitals](https://support.google.com/googleplay/android-developer/answer/9844486): stability metrics/bad behavior thresholds.
- [Google Play Console Help — Reply to reviews and user feedback](https://support.google.com/googleplay/android-developer/answer/138230): kênh trả lời đánh giá/feedback, privacy review trước trả lời.

### Android/Play: crash, update, data và release integrity

- [Android Developers — Crashes in Android vitals](https://developer.android.com/google/play/vitals/crash): user-perceived crash rate and daily active device scope.
- [Android Developers — ANRs in Android vitals](https://developer.android.com/games/optimize/vitals/anr): user-perceived ANR semantics and thresholds.
- [Android Developers — Support in-app updates](https://developer.android.com/guide/playcore/in-app-updates/kotlin-java): flexible/immediate update flow, availability and priority.
- [Android Developers — App signing](https://developer.android.com/studio/publish/app-signing): Play App Signing, upload key vs app-signing key.
- [Android Developers — Version your app](https://developer.android.com/studio/publish/versioning): versionCode/versionName/update compatibility.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration paths, destructive fallback data-loss warning.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable background work.
- [Android Developers — App architecture](https://developer.android.com/topic/architecture): state/repository and source of truth.
- [Android Developers — Security](https://developer.android.com/privacy-and-security/security): auth/privacy best practices.
- [Android Developers — Android vitals overview](https://developer.android.com/google/play/vitals): production crash/ANR/other quality metrics.

### Reliability, incident response và kiểm thử bảo mật

- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): progressive rollout and guardrails.
- [Google SRE Workbook — Incident Response](https://sre.google/workbook/incident-response/): incident command, communication and mitigation.
- [Google SRE Workbook — Postmortem Culture](https://sre.google/workbook/postmortem-culture/): learning and follow-up ownership.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile auth/crypto/storage requirements.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile security test guidance.

**Giới hạn khoa học:** Docs về threshold là số liệu Google Play; các số `50.000`, `3.200`, `2.400`, `96`, `1.800`, `520201`, `120 drafts`, `1,5%`, `0,6%`, n≥300/1.000 trong bài là **bộ dữ kiện giả định nội bộ** để luyện quyết định. Không mô tả những con số đó thành sản lượng Play Console thật.

## 55. Kết luận

**Phương án dừng rollout, sửa nhanh và hỗ trợ người dùng chỉ thành công khi bảo vệ được cả người chưa cập nhật lẫn người đã cài bản lỗi.** Dừng thêm người nhận bản lỗi là bước quan trọng, nhưng chưa phải khắc phục trên thiết bị và chưa phải kết thúc hỗ trợ.

Mười nguyên tắc cần nhớ:

1. **Halt Play staged hay đủ điều kiện halt full release là containment**, không tự downgrade phiên bản đã cài.
2. **Đọc đúng ba nhóm:** người đủ điều kiện/được chọn, máy đã cài và thiết bị đang hoạt động; không tráo rollout% cho install rate.
3. **Halt trước khi mở rộng blast radius** khi có chứng cứ P0/P1; giữ audit/approval và người có quyền.
4. **Giảm tác động theo nhiều lớp:** remote flag, backend safety, safe offline fallback, hotfix signed app với versionCode cao hơn.
5. **Kiểm đúng số liệu:** unique device-day crash/ANR, time windows, Play vitals vs internal thresholds và đủ mẫu.
6. **Bảo toàn bản nháp/outbox/receipt/account scope:** không dùng destructive migration/uninstall để che crash.
7. **Hotfix phải có đường update từ cả bản cũ lẫn bản lỗi**, cùng package và signer hợp lệ, test release-like trên thiết bị.
8. **Hỗ trợ người dùng bằng thông tin đúng:** không hứa auto downgrade, không yêu cầu OTP, không khuyên xóa dữ liệu khi còn phiếu PENDING.
9. **Đủ điều kiện ramp không đồng nghĩa đã ramp:** `ELIGIBLE_FOR_CANARY`, `RAMP_PROPOSED`, `ROLLED_OUT` và `USER_CONFIRMED` phải khác nhau.
10. **Đóng incident bằng bằng chứng và trách nhiệm tiếp tục:** còn offline users hoặc support tickets chưa xử lý thì phải có owner/follow-up.

Trong fixture RC-08, bản B520200 đạt crash **4,0%** và ANR **1,0%** trên 2.400 active devices, vượt hai ngưỡng nội bộ nên được **halt**. Trong 3.200 máy đã cài B, chỉ **1.800** xác nhận áp dụng policy tắt bản đồ tại snapshot; các máy khác cần hotfix và hỗ trợ. H520201 giữ **120/120 bản nháp trên hai upgrade fixtures riêng**, đồng thời chỉ tạo **một server effect từ hai mutating HTTP attempts**. Hotfix H đạt **0,600% crash / 0,267% ANR** trên 1.500 active devices trong canary5%, nên **đề xuất** ramp25% nhưng **chưa triển khai 25%, chưa 100% và chưa đóng incident hoàn toàn**. Tất cả là **dữ kiện giảng dạy**, không phải phiên phát hành thực tế.

**Đội phát hành chuyên nghiệp không chỉ biết bấm “Halt”. Họ biết ai vẫn đang chịu ảnh hưởng, dữ liệu nào cần giữ, phiên bản nào có thể cập nhật an toàn, bằng chứng nào cho phép mở rộng trở lại và phải nói gì với người dùng cho tới khi sự cố thật sự được khắc phục.**






