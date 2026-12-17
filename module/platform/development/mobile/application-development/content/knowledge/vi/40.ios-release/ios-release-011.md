# Lập kế hoạch sửa nhanh khi phiên bản mới gặp lỗi

> **Chương:** Phát hành iOS  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, quản lý vòng đời, quyền, dữ liệu ngoại tuyến và tác vụ nền; cân nhắc giải pháp đa nền tảng theo bối cảnh.  
> **Bài học tập trung:** khi một phiên bản iOS/iPadOS mới đã lên App Store và phát sinh lỗi, lập **kế hoạch containment → mitigation → hotfix → review/distribution → hỗ trợ → xác nhận phục hồi**. Tài liệu sử dụng dữ liệu thực hành tổng hợp, không phải bản ghi của một ứng dụng thực tế.
>
> **Quy ước:** những thao tác App Store Connect, công cụ Apple, ngưỡng chất lượng và tính khả dụng phải được kiểm theo quyền tài khoản, OS, quốc gia/kênh và tài liệu tại thời điểm vận hành. Các ví dụ mã/CI không được chạy trong lượt soạn bài này.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **phased release**, *pause phased release*, app đã cài, người dùng tải thủ công và việc dừng bán/ẩn khỏi App Store.
2. Trình bày lịch phased release **7 ngày, 1%→2%→5%→10%→20%→50%→100%** cho người bật cập nhật tự động và giới hạn của **tổng 30 ngày tạm dừng** theo tài liệu Apple.
3. Giải thích vì sao pause **không chặn manual download** và **không hạ phiên bản đã cài**, cũng như vì sao không thể đưa phiên bản App Store cũ lên thay một cách trực tiếp.
4. Phân biệt thao tác vận hành App Store Connect với giảm tác động trong client, server feature flag, server read-only mode, hotfix và hỗ trợ người dùng.
5. Xác lập severity P0/P1/P2, quyền phê duyệt, incident commander, release manager, iOS/Backend/Security/QA/Support và audit trail.
6. Hiểu bản sửa App Store cần **version marketing mới** và **build string phân biệt build**, giữ đúng bundle identifier, signing, entitlements và khả năng đọc dữ liệu đã tạo bởi bản lỗi.
7. Dùng TestFlight có chừng mực: build beta **không đồng nghĩa** production App Store approved; bản beta có thời hạn và external testing có review riêng.
8. Biết điều kiện **request expedited App Review** cho lỗi nghiêm trọng: gửi bản hoàn chỉnh trước, cung cấp thông tin tái hiện, **không đảm bảo được duyệt hoặc thời gian cụ thể**.
9. Bảo toàn SQLite/Core Data/SwiftData, offline drafts, attachments, Keychain/session và outbox qua update; không khuyên người dùng uninstall khi dữ liệu chưa đồng bộ.
10. Thiết kế kill switch/remote config an toàn khi app chưa mở, crash trước fetch, offline, token đổi hoặc rollout đang có các phiên bản cũ cùng hoạt động.
11. Tách crash *events*, sessions, active devices, unique devices có crash và mẫu người opt-in; đọc đúng định nghĩa **App Store Connect Analytics crash rate = crashes / sessions**, khác các tỷ lệ custom.
12. Thu thập crash/hang diagnostics bằng Xcode Organizer, dSYM/archive, MetricKit hoặc SDK được phê duyệt; ghi rõ reporting lag và coverage.
13. Kiểm phương án server-side containment, idempotency, expectedRevision và tài khoản A/B, thay vì đánh dấu `SYNCED` khi mới lưu local.
14. Đánh giá hotfix theo hai đường **old→hotfix** và **bad→hotfix**, App Store install, OS/iPhone/iPad, low storage/offline, accessibility và background behavior.
15. Hướng dẫn người dùng giữ dữ liệu, nhận biết phiên bản thực sự có thể tải về và liên hệ hỗ trợ mà không gửi OTP, password, ảnh phiếu hoặc token.
16. Xử lý riêng **App Store, TestFlight, MDM/enterprise và alternative distribution nơi áp dụng**, không giả App Store pause điều khiển mọi kênh.
17. Giải tình huống tổng hợp: 60.000 người/thiết bị đủ điều kiện, auto assignment 600, actual installs 700, crash analytics và feature flag ACK; tính các mẫu số, không cộng cohort.
18. Lập 80 ca kiểm thử incident, timeline, mô hình gate Swift/XCTest, checklist App Review và điều kiện dừng/tiếp tục phased rollout.

## 1. Tình huống: bản 6.4.0 phát hành xong, người dùng phản ánh mất kết nối

Ứng dụng **Phiếu hiện trường** chạy iPhone/iPad. Nhân viên có thể làm việc offline, lưu nháp phiếu và đính kèm ảnh trước khi đồng bộ. Sau khi iOS bản `6.4.0` xuất hiện trên App Store, một số máy crash khi mở màn **Quét tài liệu ngoại tuyến**. Một số người dùng nghĩ bản nháp bị mất vì không thấy phiếu trên web; bộ phận hỗ trợ nhận nhiều ticket.

Có người đề nghị: “Pause phased release ngay, đưa lại IPA `6.3.9`, tất cả máy sẽ trở về bản ổn định”. Câu nói này chứa nhiều giả định sai:

- **Pause phased release** chỉ tạm dừng tiến trình **cập nhật tự động theo lịch** của bản đang phát hành; người dùng vẫn có thể tải thủ công bản mới từ App Store khi nó còn khả dụng.
- Máy **đã cài `6.4.0` giữ bản này**; pause không uninstall hoặc tự downgrade.
- Apple nêu không có cách đơn giản **revert về bản App Store trước** khi bản mới có lỗi; cần tạo và nộp **một phiên bản mới**.
- Tải một IPA cũ từ TestFlight/enterprise không phải quy trình cập nhật App Store chuẩn và có thể dẫn đến sai signing/entitlements, mất dữ liệu, vi phạm phân phối.
- “Phiếu chưa thấy trên web” **khác** “phiếu đã bị xóa”: cần kiểm local outbox, server receipts và quyền truy cập.

Mục tiêu là giảm tiếp xúc với lỗi **mà không gây sự cố thứ hai do workaround thiếu kiểm chứng**.

## 2. Bốn đối tượng độc lập trong incident iOS

| Đối tượng | Trạng thái cần theo dõi | Bằng chứng |
|---|---|---|
| **App Store version** | `READY_FOR_DISTRIBUTION`, `PHASED_ACTIVE`, `PHASED_PAUSED`, update mới `IN_REVIEW` | App Store Connect version page/phased release state |
| **Thiết bị** | Chưa update, cài bad, cài hotfix, chưa online | Phiên bản app nhận từ telemetry/device/support; không suy chỉ từ App Store % |
| **Mitigation** | Config đã tạo, fetch, apply, ACK, fallback, server write blocked | Client event, policy revision, backend logs đã giảm thiểu PII |
| **Dữ liệu & hỗ trợ** | Draft `PENDING`, op `UNKNOWN`, receipt `ACKED`, ticket `NEW/RESOLVED` | Database/outbox, backend ledger, support case |

**Kết luận trọng tâm:** trạng thái `PHASED_PAUSED` không nói gì chắc chắn về việc một máy đang chạy bản lỗi đã phục hồi. Tương tự, `FEATURE_FLAG_PUBLISHED` không khẳng định app đã tải và áp dụng policy.

## 3. Phased release iOS: 7 ngày, chỉ cập nhật tự động

Theo [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases), với một **version update** được chọn phased release, Apple cung cấp theo tỷ lệ ngẫu nhiên cho thiết bị đủ điều kiện **đã bật automatic updates**:

| Ngày phased release | Tỷ lệ theo lịch Apple |
|---|---:|
| Ngày 1 | **1%** |
| Ngày 2 | **2%** |
| Ngày 3 | **5%** |
| Ngày 4 | **10%** |
| Ngày 5 | **20%** |
| Ngày 6 | **50%** |
| Ngày 7 | **100%** |

Tỷ lệ này **không phải** phần trăm tất cả thiết bị đã cài xong, không phải crash sampling, cũng không phải cam kết số lượng download chính xác.

**Điểm khác với cách diễn giải staged rollout thông thường:** trong phased release iOS, **bất kỳ người dùng đủ điều kiện nào cũng có thể tải bản mới thủ công từ App Store ngay khi bản đó khả dụng**, bất kể chưa được chọn trong nhóm automatic updates. Vì thế `auto assignment` và `actual bad installs` có thể có mối quan hệ không phải tập con đơn giản nếu có manual downloads.

## 4. Pause/resume: quyền lực thực và giới hạn của đồng hồ 30 ngày

App Store Connect có phần **Phased Release for Automatic Updates** trên trang version. Người có quyền thích hợp có thể chọn **Pause Phased Release** rồi Save; API cũng có trạng thái `ACTIVE/PAUSED/COMPLETE/INACTIVE`. Tuy nhiên:

- Apple cho phép **tạm dừng tổng cộng 30 ngày** cho một đợt phased release, **có thể chia nhiều lần pause**.
- Ví dụ pause 10 ngày, resume rồi pause lại thì tổng còn **20 ngày**; không phải 30 ngày mới cho mỗi lần pause.
- Resume tiếp tục ở **ngày/phần trăm đang dở** theo logic Apple, không khởi động lại ngày 1.
- Nếu chọn **Release to All Users**, bản cập nhật được phát rộng qua automatic update; không dùng khi incident chưa được xử lý.
- **Pause không chặn manual update/download**, không ngăn mọi thiết bị nhận bad version từ mọi nguồn.
- Khi bản bị *remove from sale*, phased process **dừng và không có lại cho chính version đó**; khi app được phục hồi, Apple mô tả có thể khả dụng với tất cả, không quay lại % cũ.
- Quyền vận hành: xem vai trò **Account Holder/Admin/App Manager** và quyền app cụ thể theo Console hiện hành.
- Cần ghi **thời điểm yêu cầu lẫn thời điểm quan sát trạng thái**, vì một click không phải chứng cứ đã xử lý xong mọi máy.

**Mô hình trách nhiệm:** pause nhằm *giảm tốc phân phối tự động*. Nếu lỗi là P0 về bảo mật/dữ liệu, cân nhắc thêm giải pháp ở server và khả năng ứng dụng còn sẵn cho manual downloads, thay vì chỉ bấm Pause rồi đóng incident.

## 5. “Remove from Sale” không phải nút rollback bình thường

Apple hỗ trợ **Remove App From Sale** và thay đổi khả dụng theo vùng, nhưng đây là biện pháp phân phối **phạm vi rộng** với tác động đến người muốn cài mới. Theo [Apple — Manage availability for your app](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-for-your-app-on-the-app-store):

- Remove from sale không xóa app đã cài trên iPhone/iPad.
- Người đã tải trước đó **có thể tiếp tục nhận cập nhật** và tải lại từ lịch sử mua khi hợp đồng/điều kiện còn hợp lệ.
- Việc thay đổi khả dụng có thể cần đến **24 giờ** để thể hiện cho tất cả người dùng.
- Khi remove from sale làm phased release dừng, không thể giả resume đúng đợt/phiên bản cũ.

Đây là biện pháp cần Incident Commander/Release Manager cùng Product/Legal/Support xem xét. **Không chọn remove from sale chỉ để “đảm bảo không ai tải 6.4.0” mà chưa hiểu ảnh hưởng của app hiện có, đăng ký mới, subscription hoặc khách hàng doanh nghiệp.**

## 6. Không có thao tác tự động đưa bản App Store cũ trở lại thiết bị

Theo [Apple — Create a new version](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version/), khi bản App Store đã phát hành bị lỗi, **không thể revert về một previous App Store version**; cần tạo, nộp và phát hành **version mới**.

Với fixture:
- **A / bản tốt:** `6.3.9`, build string `63911`.
- **B / bản lỗi:** `6.4.0`, build string `64012`.
- **H / hotfix:** `6.4.1`, build string `64105`.

Trong iOS, **`CFBundleShortVersionString`** là phiên bản marketing như `6.4.1`, **`CFBundleVersion`** là build string. Đừng gọi `64012` là Android `versionCode` hoặc giả iOS có cùng quy tắc số nguyên của Play. Khi tạo bản sửa mới trên App Store, tạo bản marketing version **tăng phù hợp**, và dùng build string phân biệt các bản upload theo điều kiện của App Store Connect.

Không sửa một IPA đã ký rồi đổi tên `6.3.9` thành `6.4.1`: cần source đã review, archive/build mới, ký đúng, data compatibility tests và gửi App Review.

## 7. Lớp giảm tác động: containment khác remediation

~~~mermaid
flowchart TD
    A["Tín hiệu crash/data incident từ iOS 6.4.0"] --> B{"P0 privacy/data loss hay P1 availability?"}
    B --> C["Incident command + bảo toàn evidence"]
    C --> D["Pause phased automatic updates"]
    D --> E["Kiểm manual-download exposure + remove-from-sale risk"]
    E --> F["Remote flag / backend safe mode + support"]
    F --> G{"Máy đã cài có thực nhận mitigation?"}
    G -->|"Đã nhận và ổn định"| H["Quan sát metrics + receipts"]
    G -->|"Offline/crash trước fetch"| I["Hotfix binary + hỗ trợ ngoài app"]
    H --> J["Reviewed source + build 6.4.1"]
    I --> J
    J --> K["TestFlight/device QA + App Review"]
    K --> L{"App Store approved và hard gates PASS?"}
    L -->|"Không"| M["HOLD và tiếp tục containment"]
    L -->|"Có"| N["Phased H + monitor + hỗ trợ B offline"]
~~~

Dừng phân phối, tắt đường UI lỗi, dừng một endpoint backend, sửa mã iOS, xin review ưu tiên và hỗ trợ người dùng **là các hành động có hiệu lực trên những cohort khác nhau**.

## 8. Severity: tính đúng hậu quả thay vì nhìn mỗi crash rate

| Mức | Ví dụ | Hành động mặc định |
|---|---|---|
| **P0 — integrity/security** | Lộ phiếu A cho B, xóa nháp offline, gửi hai lần lệnh nghiệp vụ, token/log bị lộ | Pause/containment ngay; Security/Data tham gia, bảo toàn evidence, ngăn mutation sai, xem xét thông báo theo nghĩa vụ |
| **P1 — chức năng chính** | Crash mở Quét tài liệu offline, crash loop trước login, nhiều người không làm việc được | Pause phased, tắt feature an toàn nếu có, hỗ trợ và hotfix priority |
| **P2 — suy giảm có workaround** | Một màn optional lỗi, không mất quyền/dữ liệu, workaround đã xác minh | Giữ hoặc pause theo policy, có fix owner |
| **P3 — thẩm mỹ** | Icon/copy/spacing nhỏ | Theo dõi và đưa vào bản tiếp |

**Một lỗi xác thực hoặc mất bản nháp được xác nhận có thể là P0 dù crash count thấp.** Ngược lại, crash report có 2 events chưa có đủ mẫu/call stack cần triage thay vì tự suy tất cả user bị ảnh hưởng.

## 9. Incident command: ai có quyền bấm, ai có quyền kết luận?

| Vai trò | Trách nhiệm | Ranh giới |
|---|---|---|
| Incident Commander | Severity, timeline, risk acceptance, phê duyệt tiếp tục/đóng | Không chỉ dựa vào lời “PR merged” |
| Release Manager | App Store Connect phased state, review/approval/version, audit trail | Không tự công bố Hotfix published khi còn review |
| iOS Lead | Reproducer, Swift/Objective-C crash, Xcode archive, feature flag, data migration | Không dùng uninstall làm kiểm nâng cấp |
| Backend/Data Lead | Server kill switch, authz, idempotency ledger, state recovery | Không đánh dấu pending ACKED khi chưa có receipt |
| QA Lead | Device matrix iPhone/iPad, TestFlight và production update tests | Không gắn PASS khi test `NOT_RUN` |
| Security/Privacy | Privacy incident, redaction, tokens/certificates, thông báo luật nếu áp dụng | Không phát raw PII vào public logs |
| SRE/Analytics | App Store analytics/MetricKit/SDK telemetry, sample coverage | Không nói 0 crash chỉ vì Apple report chưa về |
| Support Lead | Ticket intake, hướng dẫn dữ liệu offline, user follow-up | Không hứa ETA hoặc downgrade ngoài khả năng |

Cần chỉ rõ App Store Connect role có quyền thao tác, ai giữ App Store Connect API keys, signing certificate/private key, ai kiểm policy remote config và ai duyệt nội dung khách hàng.

## 10. Audit log của một hành động Pause

~~~yaml
incident_id: "IOS-REL-14"
action: "PAUSE_PHASED_RELEASE"
bundle_id: "com.example.field"
app_store_version: "6.4.0"
build_string: "64012"
release_mode: "PHASED_AUTOMATIC_UPDATES"
requested_at: "2026-12-12T09:12:00+07:00"
requested_by_role: "ReleaseManager"
approved_by_role: "IncidentCommander"
observed_app_store_connect_state: "PAUSED"
observed_state_at: "2026-12-12T09:18:00+07:00"
evidence_ref: "redacted-internal-audit-id"
limits: "Manual download remains possible; installed 6.4.0 persists"
~~~

Dữ kiện minh họa; chưa có một nút App Store Connect nào được bấm khi soạn bài. Ghi **action requested** và **observed provider state** tách nhau, không cho ticket tự tạo dữ kiện “Apple đã pause” chỉ từ yêu cầu gửi đi.

## 11. Làm gì cho máy đã cài B mà chưa thể cập nhật H?

| Kịch bản | Biện pháp hợp lý | Không hứa |
|---|---|---|
| B đã cài, đang online | Remote flag cho UI fallback **nếu binary chứa sẵn đường này** | Config issued = applied |
| B crash trước khi fetch | Backend mitigation/ngoài-app hỗ trợ; hotfix binary | App sẽ tự tải flag trước crash |
| B offline có nháp | Giữ local save/outbox; UI báo “Chưa đồng bộ” | Nháp đã có trên server |
| B đang ghi lệnh sai | Server-side authz/typed reject/idempotent ledger | Disable button là đủ bảo vệ |
| B không hiện App Store update | Kiểm vùng/Apple Account/compatibility/phased/manual path | Chắc chắn máy sẽ update trong giờ cụ thể |
| B do MDM cấp | IT admin sửa kênh update bằng app hợp lệ | App Store pause áp trực tiếp cho MDM |
| B có DB state đã được migrate | Hotfix forward-compatible/migration | Install IPA cũ sẽ đọc DB mới |
| Người dùng không thể mở app | Status page/support email/IT channel | “Hãy mở app để xem hướng dẫn” |

**Nguyên tắc bảo vệ người dùng:** không yêu cầu gỡ app hoặc xóa dữ liệu app khi còn draft/attachment chưa đồng bộ. Cài mới sạch khác kiểm *in-place update*.

## 12. Feature flag: chống crash không đánh đổi trạng thái dữ liệu

Ví dụ flag `offline_scan_advanced_enabled`:
- Điều khiển **quyền hiển thị/tải giao diện Quét nâng cao**, không điều khiển backend authorization.
- Khi B không có config, UI có **fallback scan cơ bản/danh sách phiếu đã test**, không xóa draft.
- Khi offline, config cache có TTL và giới hạn tin cậy; với bản đang có lỗi, safe default có thể tắt nhánh nâng cao.
- Nếu crash xảy ra **trước** điều kiện kiểm flag, flag sẽ **không thể cứu** phiên bản đó; hotfix là bắt buộc.
- Có policy revision, target app version, approval/audit, khách hàng đủ consent/telemetry coverage và event ACK.
- Không thay app bằng đoạn native code tự tải ở runtime; giữ feature flags cho **hành vi đã được review và có trong binary**.
- Không viết `ACKED/SYNCED` cho business operation chỉ vì flag đã apply.

**Trạng thái cần phân biệt:** config published → fetched → validated → applied → journey completed → domain receipt received. Chỉ trạng thái cuối cùng xác nhận một mutation đã có kết quả server.

## 13. Swift: policy fallback thuần logic, không giả remote code có sẵn

~~~swift
struct ScanSafetyPolicy {
    let affectedBuild: String
    let disableAdvancedScan: Bool
    let revision: Int
    let verified: Bool
}

enum ScanMode: Equatable {
    case advanced
    case basicFallback
}

func chooseScanMode(
    installedBuild: String,
    policy: ScanSafetyPolicy?
) -> ScanMode {
    guard let policy, policy.verified else {
        // Chính sách demo: build B bị lỗi dùng fallback.
        return installedBuild == "64012"
            ? .basicFallback : .advanced
    }

    if installedBuild == policy.affectedBuild &&
       policy.disableAdvancedScan {
        return .basicFallback
    }
    return .advanced
}
~~~

Đây là **quy tắc mẫu**, chỉ áp dụng nếu code **đã tồn tại trong app đã cài**. Không thể patch binary B từ server bằng đoạn Swift mới. `verified` phải có cơ sở từ transport/config trust và policy chính thức; **không** lấy Boolean do user gửi lên làm chứng cứ. Một policy nâng cao cần kiểm TTL, quá hạn, account scope và cold start.

## 14. Backend kill switch: ngăn side effects sai nhưng không xóa outbox

Nếu nghi bản B đang gửi sai nội dung phiếu, server có thể tạm `READ_ONLY` một mutation endpoint, trả lỗi tạm thời có typed error và `Retry-After` phù hợp. Client phải:
1. Giữ nguyên record local `PENDING`.
2. Không tái tạo `opId` cho cùng lệnh.
3. Retry sau khi điều kiện an toàn được khôi phục.
4. Khi response mất mà server có thể đã commit, reconcile với ledger theo `(accountId, opId, bodyHash, expectedRevision)`.
5. Chỉ set `ACKED` khi có **receipt xác thực**, không coi HTTP request start là thành công.
6. Tách dữ liệu account A khi B login, dù các màn và cache được giữ qua update.

**Server authz luôn bắt buộc.** App flag chỉ giảm việc người dùng chọn một nút; attacker vẫn có thể gọi API. Không dùng workaround “cho phép tất cả phiếu” để giải quyết 403.

## 15. Hotfix có ba loại: server, config và bản phát hành iOS mới

| Loại | Chữa được gì | Yêu cầu và giới hạn |
|---|---|---|
| **Server correction** | Authz bug, API payload compatibility, idempotency, feature data | Phải tương thích với app old/bad; không patch code đã cài |
| **Remote config** | Tắt luồng tùy chọn đã có fallback, thay giá trị được kiểm | Offline, crash-before-fetch, cache TTL; không gửi code tuỳ ý thay review |
| **Binary hotfix** | Swift/ObjC crash, Core Data migration, native framework bug, asset/symbol/package fix | Source → archive → TestFlight/QA → App Review → App Store availability → user update |

Thông thường incident nghiêm trọng cần **kết hợp**: pause automatic update của B, server chặn nghiệp vụ nguy hiểm, config giảm crash cho B đang reachable, triển khai H và tiếp tục hỗ trợ người dùng offline/đã cài B.

**Không biến “tắt endpoint” thành mất nghiệp vụ:** khi tắt mutation trên server, iOS app vẫn có thể lưu bản nháp cục bộ theo transaction (nếu thiết kế cho phép), giữ `PENDING`, thông báo “Chưa đồng bộ” và retry an toàn. Không silently drop request hay mark ACKED.

## 16. Mã phiên bản iOS: `CFBundleShortVersionString` và `CFBundleVersion`

Ví dụ cho cùng app iOS:

| Release | Marketing version (`CFBundleShortVersionString`) | Build string (`CFBundleVersion`) | Phân phối |
|---|---|---|---|
| A tốt | `6.3.9` | `63911` | App Store bản trước |
| B lỗi | `6.4.0` | `64012` | App Store phased, đã pause |
| H sửa | `6.4.1` | `64105` | Bản mới gửi review/phased |
| H2 QA | `6.4.1` | `64106` | Có thể là build thử khác nếu chưa phát hành |

- **Marketing version** giúp người dùng/app record nhận diện release. Với một App Store version đã live, cần tạo **App Store version mới tăng thích hợp** để sửa, không thể đơn giản chọn lại bản trước.
- **Build string** nhận diện bản build được upload; khi upload lại binary đã sửa cùng version đang chuẩn bị review, tăng build string theo quy tắc App Store Connect.
- **Bundle identifier** như `com.example.field` xác định app record và identity; đổi bundle identifier thường tạo app **khác**, không in-place update dữ liệu app cũ.
- Phải giữ đúng Team/capabilities/entitlements như App Groups, Keychain Access Groups, Associated Domains, Push và background modes; phân phối sai có thể làm đăng nhập, URL/deep link hoặc dữ liệu shared group lỗi.
- Không hardcode “versionCode iOS” hoặc coi `CFBundleVersion` là một số nguyên Android; quy tắc format và upload của Apple phải được tuân theo.

Apple: [Create a new version](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version/) và [Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds).

## 17. Ký và App Store delivery: đừng lấy IPA thử nghiệm thay production

Build iOS qua Xcode có:
- `Bundle ID`, Team, provisioning profile, signing certificate/private key.
- Entitlements đã approve, quyền Push/iCloud/App Groups/Keychain/Associated Domains.
- Release configuration/architecture/SDK và export method theo phân phối.
- Một `.xcarchive` và có thể `.ipa` export; build TestFlight/App Store được upload xử lý bởi Apple.
- Artifact metadata: source SHA, Xcode/Swift/iOS SDK, shared scheme, `CFBundleShortVersionString`, `CFBundleVersion`, archive/dSYM digest, signing policy.

**Không hứa IPA Ad Hoc/Enterprise của nhà phát triển có thể cập nhật App Store bản cài trên thiết bị bất kỳ**, và không kết luận installed App Store certificate fingerprint luôn bằng certificate dùng upload. Hệ thống phân phối và entitlements/signing phải được xác minh trên **đúng đường thử nghiệm**.

### Lệnh archive minh họa trên macOS đã cấu hình signing

~~~bash
xcodebuild -version
xcrun --sdk iphoneos --show-sdk-version

xcodebuild \
  -workspace FieldApp.xcworkspace \
  -scheme FieldApp \
  -configuration Release \
  -destination "generic/platform=iOS" \
  -archivePath "$PWD/artifacts/FieldApp-H.xcarchive" \
  archive
~~~

Lệnh chỉ minh họa tên workspace/scheme, **chưa chạy**; việc export cần `-exportArchive` và `ExportOptions.plist` phù hợp, không copy signing key/password vào YAML hoặc CI log. Luồng phân phối App Store nên sử dụng tính năng Xcode Organizer/Transporter hoặc công cụ CI được cấp quyền và kiểm provenance.

## 18. Đừng bỏ qua TestFlight, nhưng cũng đừng coi TestFlight là App Store

Theo [Apple — TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/):
- Có thể thử build TestFlight trong khoảng thời hạn **tối đa 90 ngày**.
- Internal testers (tối đa 100 users thuộc nhóm App Store Connect đủ quyền) và external testers (tối đa 10.000 testers theo policy).
- External beta build có thể cần **TestFlight App Review**; bản build external đầu tiên của app/group thường phải qua review.
- TestFlight build chạy trên thiết bị và cung cấp feedback/crash reports, nhưng **không tự thành production App Store release**.
- Đường receipt, app environment, provisioning/distribution details, entitlement policy và business real traffic có thể khác production.
- TestFlight test từ trạng thái cài B với dữ liệu vẫn rất hữu ích, nhưng phải thêm **App Store-delivered hotfix upgrade** khi H có thể tải trong track thật.
- TestFlight không nên lưu full phiếu/ảnh khách hàng thật trong logs của QA; seed dữ liệu giả.

**Mốc 90 ngày là thời hạn beta build**, không phải SLA App Review hay thời hạn đủ dài để tự động QA một hotfix.

## 19. Gửi xin review nhanh chỉ khi bản đã thực sự sẵn sàng

Apple cho phép **request expedited App Review** với trường hợp cấp thiết, ví dụ sửa critical bug ([Apple — Request an expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review)):

1. Hoàn thiện nguồn sửa và có reproducer/risk assessment, tests và metadata.
2. Upload H build lên App Store Connect và **submit App Review** với đủ yêu cầu (đường login/demo account nếu app cần).
3. Trình bày trong **Review Notes** bug cụ thể, ảnh hưởng người dùng, cách tái hiện, cách hotfix xử lý; không gửi token/PII.
4. Chỉ **sau khi submission đã được gửi review**, yêu cầu expedite qua đường chính thức.
5. Apple đánh giá theo mức khẩn cấp và nguồn lực. **Expedite request không là approval**, không đảm bảo thời điểm xét duyệt, không thay compliance/security/QA.
6. Nếu bị từ chối hoặc yêu cầu bổ sung, xử lý review feedback, giữ containment và cập nhật support.

**Không viết ETA kiểu “Apple chắc chắn duyệt trong 2 giờ”.** Thời gian xử lý thay đổi theo tình huống, Apple đưa mục tiêu chung cho nhiều submission nhưng không phải bảo đảm cho từng hotfix.

## 20. Chọn phát hành tự động hay thủ công sau review

App Store Connect có các lựa chọn release sau review (manual release, automatic release hoặc schedule theo khả năng). Với hotfix, release manager cần xác định:

- Thời điểm app version/binary đã **Approved** vs lúc **Ready for Distribution**.
- Nếu chọn **phased release**, ngày 1 là 1% automatic updates; manual downloads vẫn có thể tải H.
- Có đủ on-call, crash dashboard, rollback mitigation và support để quan sát thời gian đầu không?
- Có cần release ngay tới mọi người khi P0 đã được chữa và rủi ro bản cũ lớn hơn? Quyết định phải được document; phased là lựa chọn, **không phải đáp án duy nhất**.
- Nếu có một thời điểm set release thủ công, đừng coi `REVIEW_APPROVED` là `RELEASED`.
- Nếu có nhiều địa bàn/OS/thiết bị hỗ trợ, test availability theo cấu hình; Apple Account region có thể ảnh hưởng ứng dụng được phép tải.

Không áp lịch % riêng của Google Play lên iOS; Apple phased update có **lịch 7 ngày cố định** theo tài liệu hiện hành.

## 21. Đo crash đúng định nghĩa App Store Connect Analytics

Tài liệu chính thức [Apple App Analytics — Crash rate](https://developer.apple.com/app-store-connect/analytics/) mô tả:

\[
\text{App Store Connect crash rate} =
\frac{\text{số sự kiện crash}}{\text{số sessions}}\times100\%.
\]

Đó là **trung bình số crash trên mỗi session** trong phạm vi analytics, không phải phần trăm **unique devices có crash**. Vì một session/app có thể crash nhiều lần và nguồn dữ liệu opt-in/có ngưỡng, phải cẩn trọng khi so.

Tài liệu [Metric definitions](https://developer.apple.com/help/app-store-connect-analytics/reference/metrics-definitions) phân biệt:
- **Sessions:** số lần app được sử dụng ít nhất 2 giây; trở lại app sau background cũng có thể tính session mới.
- **Active Devices:** thiết bị có ≥1 session trong phạm vi thời gian, áp điều kiện hỗ trợ và **opt-in analytics**.
- **Crashes:** tổng sự kiện crash, không phải unique devices bị crash.
- **Installations:** lượt cài hoàn tất; không phải tập device được phased release chọn.

Trong khi đó, đội vận hành có thể tạo **custom diagnostic unique affected device ratio**, ví dụ `56/560=10%` *trong tập telemetry có consent và định nghĩa rõ*, **không được đặt tên nó là “Apple Crash Rate”**.

## 22. Ma trận so metric và bẫy mẫu số

| Metric | Công thức hợp lệ | Không được làm |
|---|---|---|
| App Store-style crash events/session | Crash events / sessions trong cùng source+window | Thay sessions bằng active devices rồi gọi Apple crash rate |
| Custom crash-affected device ratio | Unique active devices có ≥1 crash / active devices cùng cohort | Lấy 2 crashes của một người tính hai devices |
| Installation fraction | Actual completed installs / số auto-assigned hoặc eligible với tập định nghĩa | Lấy % phased release làm install fraction |
| Config ACK coverage | Verified policy applied ACK / reachable hoặc installed rõ ràng | Config issued = applied |
| Support ticket distribution | Tickets category / total tickets | Tickets = unique affected users |
| Server correctness | Unique committed effects / logical ops và receipts | HTTP attempts = committed effects |
| Hotfix regression coverage | Passed required test cases / executed, tách `NOT_RUN` | Beta crash rate thấp = mọi test đã chạy |

Nếu metrics được rút từ nhiều nguồn (App Store Analytics, Xcode Organizer, MetricKit, SDK có consent), **không trộn tử số ở nguồn A với mẫu số nguồn B** nếu không có cơ sở đồng nhất và coverage.

## 23. Apple Analytics không là real-time transaction log

Một số lưu ý đã được Apple công bố trong [App Crashes Analytics Reports](https://developer.apple.com/documentation/analytics-reports/app-crashes):

- Crash reports có thể có **độ trễ hoàn thiện theo ngày**, báo cáo daily có thể hoàn chỉnh trong khoảng **5 ngày** theo dạng báo cáo được cung cấp.
- Nhiều dữ liệu usage/crash phụ thuộc **người dùng opt-in** chia sẻ diagnostics và usage, có privacy aggregation.
- Report có thể ẩn những cell dữ liệu ít người để bảo vệ privacy; thiếu số không đồng nghĩa zero crash.
- Một báo cáo phân tích version/OS/device vẫn có selection/sampling bias.
- Để **phát hiện sớm** ở canary, có thể dùng SDK analytics/telemetry riêng **đã thông báo quyền riêng tư** và có cơ chế ghi version/time/coverage.
- Crash event timestamp và ingest timestamp khác nhau; máy offline có thể gửi chậm.

Không lấy “không thấy crash trong 10 phút trên App Store Connect” làm chứng cứ để resume/release toàn bộ H. Khi báo cáo, nêu **chỉ số nào là nội bộ, chỉ số nào lấy Apple, dữ liệu bao phủ thế nào**.

## 24. Xcode Organizer và crash symbolication: giữ đúng archive/dSYM

Apple hướng dẫn tại [Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs):

1. Giữ `.xcarchive`/dSYM **đúng build H/B** và Debug Information Format tương ứng; không dùng dSYM bản khác để symbolicate.
2. Lấy crash/hang reports qua Xcode Organizer hoặc cơ chế Apple cho phép; TestFlight beta testers tự động chia sẻ crash reports theo quy định.
3. Đối chiếu `bundle identifier`, `CFBundleVersion`, UUID của executable/dSYM, OS/iPhone model và distribution source.
4. Với jetsam/memory pressure, watchdog, thermal hay invalid code signature, có những loại báo cáo **không hiện trong Crashes Organizer**; cần device logs/Reports hub/MetricKit theo khả năng.
5. Tìm **first actionable stack frame**, không coi mọi crash cùng message là một nguyên nhân.
6. Tạo automated regression test cho đúng precondition (ví dụ scan cache nil/empty).
7. Không upload crash logs chứa đường dẫn user, identifier, filename/tokens nhạy cảm lên kênh không có quyền.

**Không có crash report ở Xcode Organizer ≠ không có crash.** Có thể thiếu symbol files, opt-in, sampling, thời gian, loại termination hoặc device chưa gửi dữ liệu.

## 25. MetricKit: nhận diagnostics đúng vòng đời, không hứa real-time mọi thứ

[Apple — MetricKit](https://developer.apple.com/documentation/metrickit) cung cấp performance metrics và diagnostics:

- Trên những API của phiên bản OS được hỗ trợ, metrics là **daily reports** về khoảng 24 giờ trước, không là live stream các phiên âm crash của mọi người.
- Từ iOS 15, diagnostics có thể được gửi nhanh hơn cho các lớp crash/hang; **không bảo đảm mọi thiết bị đều gửi ngay**.
- API trong hệ điều hành mới thay đổi theo phiên bản (ví dụ MetricKit hiện có các kiểu async `MetricManager`, `DiagnosticReport` ở iOS 27+); không copy code API cũ chưa kiểm lên project mới.
- Dữ liệu có thể đến trễ, thiếu khi app không chạy, không có quyền chia sẻ hoặc hạn chế thiết bị.
- Khi thiết bị offline, telemetry và remote flag ACK bị delay; không đánh đồng không có events với “đã phục hồi”.

Ví dụ pseudocode thay vì gắn một phiên bản SDK cố định:

~~~text
Receive MetricKit diagnostic for a supported OS/version
  -> verify scope, app build, event time, report type
  -> retain minimum necessary crash/hang metadata
  -> attach correct symbol archive/dSYM
  -> group by call-stack and device tier
  -> correlate app version and update channel
  -> route critical cluster to incident owner
  -> exclude raw PII before sharing/retaining
~~~

## 26. Phân tích crash loop và lỗi chỉ xuất hiện sau nâng cấp

Trường hợp giả định: B thay đổi cách khởi tạo cache Quét ngoại tuyến. App mở lại sau khi người dùng nâng A→B, cache đang rỗng; code mới force-unwrap và crash, trong khi fresh install có thể tạo cache mặc định khác nên không tái hiện.

**Hai nhóm test tối thiểu:**
- Fresh install B/H trên thiết bị sạch.
- **In-place update** A→H và B→H, giữ `Documents`, `Application Support`, DB, attachment refs, Keychain access, app groups và pending work.

Kiểm:
- Cold start, warm start, background→foreground, process death, low-memory/jetsam recovery.
- Empty cache, corrupted cache, partially-downloaded attachment và vùng lưu trữ thấp.
- Auth/session đổi A→B, remote flag chưa fetch, network mất rồi có.
- iPhone/iPad models, iOS min-supported và newest, accessibility settings, dynamic text, VoiceOver.
- SDK camera/Vision/image processing thay đổi quyền hoặc metadata.
- App extensions, shared Keychain, Push/deep links và background tasks được ký/entitled đúng.

Không xóa data rồi nói “hotfix đã sửa” nếu lỗi thực chỉ xuất hiện với bản cài lâu năm.

## 27. SQLite, Core Data, SwiftData: không “sửa nhanh” bằng reset store

Khi một user có bản nháp chưa đồng bộ, thư mục app có thể là nơi duy nhất còn giữ dữ liệu. Các điểm cần test:

| Thành phần | Bất biến sau update |
|---|---|
| `draftId`, `ownerAccount` | Không đổi danh tính, không lộ sang account khác |
| `opId`, `bodyHash`, `expectedRevision` | Giữ nguyên qua retry/update |
| `PENDING/ACKED/CONFLICT` | Chỉ ACK khi có server receipt |
| SQLite/Core Data | Schema migration có đường từ mọi build còn được hỗ trợ |
| SwiftData | Migrations/schema plan được test bằng real fixtures |
| Attachments/media | Paths/file protection/bookmarks và checksum hợp lệ |
| Keychain/session | Token/key accessibility và logout lifecycle đúng |
| App Groups/extension data | Access group/signing entitlement tương thích |
| Background tasks | Không tự bảo đảm sẽ chạy ngay sau app update |
| Backend API | App A, B và H có thể cùng hoạt động trong support window |

Một hotfix quay về đoạn source cũ **không tự đảo migration dữ liệu đã commit**. Với destructive migrations, không hứa phục hồi nếu data bị xóa và không có backup hợp lệ. Nếu cần repair, phải giữ provenance của bản sao và kiểm privacy/authorization.

## 28. Vòng đời app khiến recovery không thể xảy ra tức thì

Ứng dụng iOS có thể bị suspended hoặc terminated; iOS không cho background processing tùy ý. Bởi vậy:
- Không hứa remote flag luôn được fetch khi app tắt.
- Silent push và background refresh là **best effort**, không bảo đảm giờ hoặc lần chạy.
- Crash trước init analytics có thể không tạo ACK/log client.
- Một network request đã gửi có thể commit backend nhưng response bị mất khi app bị kill.
- Backend replay phải idempotent, app outbox bền vững và không phụ thuộc một callback chắc chắn đến.
- `BGTaskScheduler` không phải công cụ cưỡng chế người dùng update bản mới từ App Store.
- Hướng dẫn support phải gồm đường offline cho những người không thể mở app để đọc banner.

## 29. Quy trình xin lỗi và hỗ trợ khi có draft PENDING

**Không được hướng dẫn người dùng làm mặc định:** uninstall, clear app data, đổi máy/account không có export, cài IPA lạ từ link nhóm chat, gửi OTP/password, upload ảnh phiếu thật để “debug”.

Lộ trình an toàn hơn:
1. Ghi loại thiết bị, phiên bản iOS/app và triệu chứng; chỉ thu dữ liệu cần thiết.
2. Nếu app còn mở, hiển thị danh sách nháp và trạng thái **“Đã lưu trên thiết bị; chưa đồng bộ”** khi chưa có receipt.
3. Đề nghị tránh màn đang lỗi nếu workaround đã được QA xác minh.
4. Giữ nguyên dữ liệu cục bộ và tránh bấm lặp mutation khi outcome chưa rõ.
5. Khi H thực sự có trên App Store cho tài khoản/vùng, cập nhật qua **đường chính thức**; thử khôi phục flow, xác nhận drafts và receipts.
6. Nếu app không mở được, chuyển sang Support/IT với quy trình bảo toàn thiết bị/app container; không gỡ app rồi thử lại.
7. Nếu dữ liệu hoặc quyền tài khoản bị ảnh hưởng, escalate Security/Data, kiểm server ledger và nghĩa vụ thông báo theo vùng pháp lý.
8. Không đóng case chỉ vì email “bản vá đã có” được gửi đi; cần trạng thái người dùng phục hồi hoặc follow-up owner rõ.

## 30. Thông báo cho người dùng: tình trạng trước khi hotfix sẵn có

Nội dung mẫu **chỉ dùng sau khi nhóm có bằng chứng**, cần chỉnh cho incident thật:

> Chúng tôi đang điều tra sự cố ứng dụng thoát khi mở tính năng Quét tài liệu ngoại tuyến trên một số máy sử dụng phiên bản 6.4.0. Chúng tôi đã tạm dừng **phát hành cập nhật tự động theo giai đoạn** của phiên bản này. Nếu bạn đã cài 6.4.0, sự cố vẫn có thể xuất hiện. Trước khi có bản sửa, vui lòng hạn chế dùng tính năng Quét nâng cao nếu cách này đã được bộ phận hỗ trợ xác nhận là an toàn. **Nếu còn bản nháp chưa đồng bộ, đừng gỡ cài đặt hoặc xóa dữ liệu ứng dụng.** Chúng tôi sẽ cập nhật qua kênh chính thức khi bản sửa đã được kiểm thử và được App Store cung cấp cho bạn.

Nội dung **không được hứa**:
- “Đã pause nên không ai còn tải 6.4.0” (manual download vẫn có thể).
- “Tất cả điện thoại tự quay về 6.3.9” (không downgrade).
- “Bản 6.4.1 chắc chắn xuất hiện vào 3 giờ chiều” (còn App Review/availability).
- “Mọi nháp đều đã lên server” nếu có dữ liệu đang `PENDING`.
- “Cài IPA từ một link bên ngoài là an toàn” nếu chưa được xác minh channel/signing.

## 31. Khi hotfix H được duyệt nhưng chưa phải ai cũng có

Một thông báo khác khi **6.4.1 Ready for Distribution và đã bắt đầu phased release**:

> Bản sửa 6.4.1 đã bắt đầu được phân phối trên App Store để khắc phục lỗi Quét tài liệu ngoại tuyến. Cập nhật tự động đang diễn ra theo giai đoạn; tùy thiết bị và cài đặt, bạn có thể chưa nhận tự động ngay. Nếu App Store hiển thị bản 6.4.1 trên trang ứng dụng chính thức, bạn có thể **chủ động cập nhật thủ công**. Hãy bảo đảm các phiếu đang sửa đã được lưu trên thiết bị trước khi cập nhật; nếu còn phiếu chưa đồng bộ, **không gỡ app hoặc xóa dữ liệu**. Nếu cập nhật không xuất hiện, app vẫn crash hoặc thấy phiếu không đúng, vui lòng liên hệ hỗ trợ qua kênh chính thức với số phiên bản và mô tả tối thiểu.

Điểm khó: **manual download của H trong phased release thường có sẵn cho eligible users**, chứ không nên nói “bạn bắt buộc phải thuộc nhóm 1% mới tải được”. Ngược lại, availability còn phụ thuộc vùng, thiết bị/OS, Apple Account và Store state; không hứa tất cả user đều tải được tức thì.

## 32. Tổ chức intake và bảo vệ quyền riêng tư

| Trường support | Nên thu | Không yêu cầu |
|---|---|---|
| Ticket/case ID | Mã riêng do support cấp | Public raw account ID |
| Build app | 6.4.0/64012, lấy từ About hoặc settings | Provisioning private key |
| Install source | App Store/TestFlight/MDM, nếu user biết | IPA được tải từ nguồn lạ |
| Device/OS | iPhone/iPad và iOS version đủ tái hiện | UDID/IMEI không phục vụ mục tiêu |
| Lỗi | Màn Quét, offline, thời điểm ước lượng | Raw ảnh tài liệu công việc |
| Nháp | “Có bản nháp chưa đồng bộ?” | Toàn bộ DB/Keychain/export không được duyệt |
| Network | Online/offline, khả năng truy cập App Store | Wi-Fi password |
| Biện pháp đã thử | Đã cập nhật qua Store hay chưa | Mật khẩu, OTP, refresh token |
| Consent | Chấp thuận gửi diagnostic redacted khi cần | Ép người dùng bật tracking ngoài chính sách |

Phân loại `SCAN_CRASH`, `PENDING_DRAFT_QUESTION`, `LOGIN_DELAY`, `OTHER`. Một ticket có thể nêu nhiều triệu chứng nhưng **bài tập gán đúng một primary category** để phép cộng có ý nghĩa. Số ticket **không phải số người dùng duy nhất**.

## 33. Tách iOS App Store khỏi MDM/Enterprise và TestFlight

| Kênh | Có nút Pause của App Store phased? | Quy trình hotfix | Lưu ý |
|---|---|---|---|
| **App Store** | Có cho phased automatic updates | New App Store version, App Review, phased/manual | Manual updates vẫn khả dụng |
| **TestFlight** | Không cùng cơ chế production phased | Upload build mới, phân nhóm test | Beta hết hạn, khác production |
| **MDM app từ App Store** | App Store availability + MDM deployment policy | Cần phối hợp Apple managed distribution & MDM | Pause Apple không thay IT policy |
| **Enterprise/in-house IPA** | Không | IT dùng signing/provisioning/distribution đúng quyền | Chứng chỉ khác có thể không update được |
| **Alternative distribution theo điều kiện vùng/policy** | Không thể giả một nút Pause chung | Theo marketplace/notarization/channel policy | Kiểm contract, entitlement và user impact |
| **Thiết bị offline/kiosk** | Không tác động đến binary đã cài | Chờ đường IT update/kết nối, dùng safe fallback | Không bảo đảm giờ nhận hotfix |

Với custom app/Apple Business Manager/MDM, cần biết **app được phát qua App Store hay IPA nội bộ**, ai quản lý assignment, app identity, certificate và update. Không dùng nút App Store Connect để tuyên đã cô lập mọi kênh.

## 34. Chiến lược app version gate ở backend

Nếu phiên bản B có lỗ hổng nghiêm trọng, backend có thể kiểm `minSupportedAppVersion` cho một endpoint. Cần cẩn trọng:

- **Version gate ở server là chính sách an toàn cho API**, không phải cơ chế tự cài H.
- Không tin `appVersion` client tự gửi để thay authorization; server authz vẫn độc lập.
- Nếu chặn ghi từ B, phải giữ outbox `PENDING`/typed error, không xóa/ACK request.
- Nếu B đã có thao tác offline và chưa upload, không chặn toàn bộ app không có đường export/hỗ trợ.
- Đối với người chưa thể update do vùng/OS, giữ read-only/hỗ trợ hoặc một lộ trình tương thích rõ.
- A/B/H có thể cùng hoạt động trên backend trong giai đoạn chuyển tiếp.
- Release manager phải xem số máy còn B và backlog outbox trước khi hoàn toàn retire API cũ.

**Không đặt lệnh “force update” trong app rồi xoá dữ liệu local nếu user không tuân**, cũng không tự thực thi silent IPA install trên App Store device.

## 35. Điều kiện bắt đầu hotfix production phased release

Một hotfix được đánh giá theo nhiều loại evidence:
- **Root cause:** iOS Lead tái hiện B trên cached scan index nil; fix Swift code và có regression tests.
- **Data:** SQLite/Core Data/SwiftData migrations đã kiểm; old→H và bad→H giữ đủ drafts/attachments.
- **Security:** xác nhận server 403 cross-account và một server effect khi ACK mất; không nới authz.
- **Packaging:** App Store version mới, build string, bundle ID, profiles/entitlements, archive/dSYM, app icon/permissions đúng.
- **Device:** iPhone/iPad, iOS min/newest, low-storage, no-network, accessibility, background lifecycle.
- **Review:** App Review submission được approved, availability hiện đúng; expedited request nếu có chỉ là yêu cầu.
- **Telemetry:** source, consent, sample size/time window, baselines, crashes-per-session và unique-device metric được phân biệt.
- **Support:** có thông báo cho người đã cài B, contact ngoài app, data-preservation script.
- **Containment:** pause của B và remote config vẫn có plan; không mở nhánh lỗi vì H tồn tại.

Không có một phép trung bình điểm có thể bù cho **một confirmed cross-account leak hoặc destructive data loss**. Đó là hard blocker.

## 36. Điều kiện tiếp tục ngày tiếp theo và tính chất tự động của lịch 7 ngày

**Lưu ý quan trọng về thuật ngữ:** khi bật phased release của iOS, **App Store tự tiến theo lịch ngày** nếu không pause. Không có một “nút ramp 1%→2%” tương tự cách một số hệ thống rollout cho phép chỉnh tỷ lệ tùy ý.

Vì vậy dashboard nên phân biệt:
1. **`READY_FOR_PHASED_START`**: artifact H đã review/approved, QA và support gates đạt.
2. **`PHASED_DAY1_ACTIVE`**: App Store đã phát H ngày 1 (1% automatic), manual download có thể.
3. **`ELIGIBLE_TO_KEEP_ACTIVE`**: sample/metrics hard gates đạt, đề xuất **không pause** khi lịch tự sang ngày 2 (2%).
4. **`PHASED_DAY2_ACTIVE`**: App Store xác nhận đã chuyển ngày 2, không chỉ là release manager đề xuất.
5. **`PAUSED`**: release manager đã pause khi có nguy cơ hoặc thiếu evidence.
6. **`COMPLETE`**: App Store phased schedule đã tới mức toàn bộ eligible auto-update; **không chứng minh mọi người cài H**.
7. **`INCIDENT_RESOLVED`**: thêm evidence máy B offline, support tickets, dữ liệu và closure.

Nếu chưa có dữ liệu đầy đủ đúng lúc Apple chuẩn bị nâng ngày, đội có thể **pause H** để kiểm; không dựa vào việc theo lịch ngày 2 là “đã được QA phê duyệt”. Khi resume, Apple tiếp tục lịch và tổng pause budget áp dụng.

## 37. Tình huống phát hiện data loss trong canary H

Giả sử một người dùng đã có B rồi cập nhật H, mất ảnh đính kèm duy nhất. Đội phát hiện:
- Một case có **dữ liệu thật** có thể kích hoạt P0/P1 tùy chính sách.
- Dù `8 crashes/1.950 sessions` rất thấp, **không nên tiếp tục lịch phasing** khi chưa xác định phạm vi data loss.
- Pause H, giữ server receipts/backup/evidence, mở incident Data/Security, kiểm `FileManager` move paths, file protection và migration.
- Không bắt người dùng gỡ app hoặc upload toàn bộ ảnh cá nhân qua email.
- Chỉ khôi phục nếu có backup hoặc bản sao hợp lệ, đúng owner/privacy; nếu chưa thể khôi phục, nói rõ mức độ không chắc chắn.
- Cần H2 mới/review nếu fix binary; việc khôi phục server data và release binary là hai workstreams riêng.

**Trong RC-14 ở mục 42, data loss được giả định bằng 0 trong required tests**. Đây là phản ví dụ để rèn tư duy, không thêm case mất dữ liệu vào timeline.

## 38. Rủi ro của việc ép thoát/logout hoặc đảo session lúc nâng app

Sau hotfix, account session có thể có Keychain item cũ, app group/shared extension, token refresh inflight, background work được khôi phục. Cần:
- Cancel collectors/work cho user A sau logout; không replay A outbox dưới token B.
- Không xóa pending drafts của A chỉ vì B login; tách/tạm khoá theo account scope.
- Hệ thống backend xác minh account token, resource owner, expectedRevision và opId uniqueness.
- Không đăng raw `Keychain` values/tokens vào crash analytics.
- Nếu phải invalidate sessions do security incident, hỗ trợ người dùng login lại **không mất local data**.
- Nếu khóa mã hóa dữ liệu gắn với Keychain/access group thay đổi trong hotfix, test migration trên device trước rollout.

## 39. Đo thời gian phản ứng không trộn job duration và incident elapsed

Các mốc nên ghi:
- `detected_at`: alert đầu tiên có kiểm.
- `triaged_at`: severity/root-cause owner được chỉ định.
- `pause_requested_at`, `pause_observed_at`: hành động App Store Connect.
- `flag_published_at`, `flag_applied_acks_at`: server → client coverage.
- `source_fixed_at`, `build_uploaded_at`, `review_submitted_at`, `expedite_requested_at`, `review_approved_at`.
- `hotfix_available_at`: App Store H có thể tải.
- `hotfix_observed_24h_window`: số mẫu và metrics thật.
- `support_resolved_at`: chỉ nếu user case evidence đã được xác nhận.

**Không cộng** thời lượng CI jobs, thời gian Apple Review và thời gian chờ nhận telemetry để tự gọi là MTTR nếu tính từ các mốc khác nhau. Khi đưa MTTR, định nghĩa **bắt đầu/kết thúc** và time source, timezone.

## 40. Điều kiện khép incident: chưa đủ nếu H đã lên App Store

Các cổng thoát:

| Cổng | Điều kiện thực tế | Nếu thiếu |
|---|---|---|
| Distribution | B đã được kiểm soát, H available đúng vùng/OS, Apple phased state biết rõ | `HOLD` |
| Functional | Fix scan offline trên device loại bị ảnh hưởng; fallback khi nil cache | `BLOCK` nếu fail |
| Data integrity | Không mất drafts/outbox/ảnh; idempotency, authz và migrations PASS | `P0/P1 BLOCK` |
| Telemetry | Active sample/window/consent coverage đủ, guardrails đạt | `INSUFFICIENT_EVIDENCE` |
| Support | User đã cài B có đường update/hỗ trợ, ticket categories và owner | `OPEN_FOLLOW_UP` |
| Risk | Không có unresolved critical security/privacy incident | `BLOCK` |
| Audit | Signed artifact, App Review/availability, flag revisions, phê duyệt và postmortem | `HOLD` |

Có thể kết thúc **giai đoạn ứng phó khẩn cấp** và chuyển sang **theo dõi với owner/SLA** khi bản H đã an toàn nhưng vẫn còn user offline chưa cập nhật. Không báo “mọi người đã khỏi” chỉ vì App Store đã đến ngày 7/100%.

## 41. Ma trận 80 ca kiểm thử ứng cứu và sửa nhanh iOS

**IOS-01 đến IOS-80** là **kế hoạch kiểm thử**, mặc định **`NOT_RUN`** cho tới khi có `testRunId`, build/source SHA, OS/device/channel, expected/actual, evidence và reviewer. Dữ kiện RC-14 là **fixture mô phỏng**, không biến danh mục dưới đây thành QA thực tế đã PASS.

| ID | Tình huống/giới hạn | Kết quả đúng / hành động |
|---|---|---|
| IOS-01 | Nhầm app/team/bundle ID khi pause | Chặn thao tác sai app |
| IOS-02 | B day1 phased automatic 1% | Phân biệt assigned vs installed |
| IOS-03 | Manual App Store update trong phased | **Vẫn khả dụng** cho eligible |
| IOS-04 | Pause B khi đã có người tải thủ công | Không claim mọi đường phân phối đã chặn |
| IOS-05 | App Store Connect state PAUSED nhưng máy có B | Máy giữ B, cần mitigation |
| IOS-06 | Pause lần1 10 ngày, lần2 20 ngày | Tổng budget30, không reset |
| IOS-07 | Pause quá 30 ngày tổng | Không hứa có thêm pause |
| IOS-08 | Resume sau ngày đang dở | Tiếp tục phase schedule theo Apple |
| IOS-09 | “Release to All” khi P0 chưa xử lý | BLOCK |
| IOS-10 | Remove from sale khi chưa review side effects | HOLD/approval |
| IOS-11 | Remove from sale rồi kỳ vọng resume phase B | Sai, phase cũ không còn |
| IOS-12 | Remove app khỏi sale làm máy đã cài bị xóa | Sai giả định |
| IOS-13 | Người đã mua/đã tải vẫn có đường redownload | Kiểm điều kiện Apple/contract |
| IOS-14 | Khi B đã live, chọn lại A ở App Store | Không thể revert trực tiếp |
| IOS-15 | H marketing version không tăng phù hợp | Block App Store submission |
| IOS-16 | H bundle ID khác A/B | App khác, không in-place update |
| IOS-17 | H build string trùng một build upload | Xử lý theo App Store version rules |
| IOS-18 | H Team/signing/capabilities sai | Signing/entitlement FAIL |
| IOS-19 | H đổi Keychain access group không migration | Data/auth regression |
| IOS-20 | IPA Ad Hoc được gọi App Store build | Invalid evidence |
| IOS-21 | H archive không giữ dSYM | Crash symbolication rủi ro |
| IOS-22 | H chỉ chạy Debug/Simulator | Chưa đủ release-device QA |
| IOS-23 | H build upload mà chưa xử lý App Store | Không gọi ready/published |
| IOS-24 | Yêu cầu expedited review trước khi submit review | Sai thứ tự |
| IOS-25 | Expedite requested được ghi approved | False status |
| IOS-26 | Review Notes không có reproduce/QA | Bổ sung review context |
| IOS-27 | TestFlight external build còn chờ beta review | Không coi production approval |
| IOS-28 | TestFlight build quá hạn 90 ngày | Not valid beta evidence |
| IOS-29 | TestFlight có 350 active | Không cộng production active |
| IOS-30 | H phased day1 scheduled1% | Check manual downloads separately |
| IOS-31 | Điều khiển day1→day2 bằng “ramp 2%” button giả | Apple tiến theo lịch, không giả |
| IOS-32 | Chưa đủ sample trước ngày chuyển phase | Pause/HOLD theo policy |
| IOS-33 | Source SHA H khác B nhưng gọi same binary | Invalid comparison |
| IOS-34 | App Store crash rate đo unique devices / active | Sai định nghĩa chính thức |
| IOS-35 | Custom unique device crash ratio đo events/sessions | Sai định nghĩa custom |
| IOS-36 | 84 crash events trong 1.400 sessions | 6% event/session |
| IOS-37 | 56 unique crashed trong 560 active | 10% custom ratio |
| IOS-38 | 8 events/1.950 H sessions | 0,410% event/session |
| IOS-39 | Crash events có thể nhiều lần/device | Không cộng event thành unique users |
| IOS-40 | Apple diagnostics còn processing/opt-in | `INSUFFICIENT_EVIDENCE` không zero |
| IOS-41 | Xcode Organizer thiếu jetsam/watchdog | Device/MetricKit fallback |
| IOS-42 | dSYM từ build A dùng symbolicate H | Reject wrong UUID |
| IOS-43 | MetricKit daily report chưa về | Không giả live zero errors |
| IOS-44 | Feature policy4 phát nhưng chưa ACK | Không tự suy applied |
| IOS-45 | Máy offline, config stale | Safe fallback/hotfix |
| IOS-46 | B crash trước remote fetch | Flag không giúp, cần binary |
| IOS-47 | Flag cho phép bỏ server authz | Security BLOCK |
| IOS-48 | Server kill endpoint nhưng client mark ACKED | Data BLOCK |
| IOS-49 | Retry lost-ACK với opId mới | Duplicate effect risk |
| IOS-50 | Retry same opId/bodyHash | One server effect/receipt |
| IOS-51 | G→H 90 drafts sau update | 90/90 preserved |
| IOS-52 | B→H 90 drafts sau update | 90/90 preserved |
| IOS-53 | H xóa SQLite để tránh mở store lỗi | BLOCK |
| IOS-54 | Test chỉ fresh install H | Missing in-place coverage |
| IOS-55 | Attachment bookmark/path invalid sau H | BLOCK/recover data |
| IOS-56 | Background task không chạy khi device offline | No promised run time |
| IOS-57 | User A logout→B login | Cache/outbox account-scoped |
| IOS-58 | User B GET phiếu #42 của A | Backend 403 |
| IOS-59 | App crash cold start trên iPhone cũ | Reproducer + device gate |
| IOS-60 | iPad stage manager/multitasking state | Test lifecycle/layout |
| IOS-61 | Scan Vision/camera permissions khác sau H | Runtime permission QA |
| IOS-62 | VoiceOver và text size trong fallback | Accessible errors/CTA |
| IOS-63 | Low disk khi upgrade H | Preserve local DB/attachments |
| IOS-64 | Crash reporter không hoạt động khi early crash | Device logs/coverage |
| IOS-65 | Client báo crash0 nhưng backend có auth leak | P0 BLOCK |
| IOS-66 | 420 flag ACK trên 500 reachable | 84% reachable coverage |
| IOS-67 | 420 ACK trên 700 installed | 60% installed coverage |
| IOS-68 | 280 chưa ACK được coi “đã hồi phục” | Reporting FAIL |
| IOS-69 | Support 24 ticket hỏi pending | Không gọi 24 drafts lost |
| IOS-70 | Support hỏi user gửi OTP/ảnh phiếu thật | Privacy FAIL |
| IOS-71 | Support khuyên uninstall khi còn offline drafts | Unsafe |
| IOS-72 | Support hứa Apple duyệt expedited trong 2h | False promise |
| IOS-73 | Support gửi một IPA không có App Store trust | Unsafe distribution |
| IOS-74 | User không thấy H ở Apple Account region | Check availability/source |
| IOS-75 | MDM phân phối app riêng nhưng App Store pause B | No cross-channel guarantee |
| IOS-76 | H TestFlight đạt sample nhưng chưa Review | `NOT_APPROVED_FOR_STORE` |
| IOS-77 | H day1 events/session tốt, data integrity fail | P0/P1 BLOCK |
| IOS-78 | H chỉ approved; actual phased state chưa check | HOLD |
| IOS-79 | 80 ca chưa chạy mà ghi PASS | QA reporting FAIL |
| IOS-80 | B offline còn hàng nháp nhưng incident đóng “all resolved” | OPEN_FOLLOW_UP with owner |

### Chuyển trạng thái test

- `NOT_RUN`: chỉ có kế hoạch, chưa có log/test run ID.
- `PASS`: expected đúng trên artifact, thiết bị, điều kiện và dữ liệu đã ghi.
- `FAIL`: expected sai, cần phân biệt lỗi test harness và lỗi sản phẩm.
- `BLOCK`: hard gate bảo mật/dữ liệu/signing/app review phân phối không đạt.
- `INSUFFICIENT_EVIDENCE`: thiếu OS/region/consent/production sample/source hoặc telemetry.
- `N/A`: test thực sự không áp dụng cho kênh và phải ghi lý do, **không tính là PASS**.

Ưu tiên **IOS-03–05, IOS-14–25, IOS-34–58, IOS-65–80** khi đang sự cố, nhưng vẫn phải chọn theo impact cụ thể; bảng 80 ca **không có nghĩa chúng đã được thực thi**.

## 42. Fixture RC-14: sự cố Quét ngoại tuyến ở app iOS

### 42.1. Mục đích, giả định và nguồn dữ liệu

Đây là **tình huống thực hành tổng hợp**, sử dụng múi giờ **Asia/Ho_Chi_Minh, UTC+7** trong khoảng **10–15/12/2026**. Không có App Store Connect, TestFlight, Xcode archive, thiết bị hoặc backend thật nào được điều khiển trong bước tạo tài liệu.

**Định danh:** ứng dụng `com.example.field`, Team/entitlements tương thích giữa các bản. Các source SHA rút gọn chỉ là nhãn kịch bản, **không phải hash đang tồn tại trong Git workspace**.

| Release | Source giả định | Marketing version | Build string | Trạng thái | SQLite |
|---|---|---|---|---|---|
| **A** tốt | `7ac4e90` | `6.3.9` | `63911` | Đã live trước B | v7 |
| **B** lỗi | `82dbaf1` | `6.4.0` | `64012` | Phased 1%, được pause | v7 |
| **H** hotfix | `bc91ed4` | `6.4.1` | `64105` | TestFlight → App Review → phased mới | v7 |

**Root cause giả định:** iOS B dùng force-unwrap `cachedScanIndex!` trên luồng mở Quét tài liệu khi local cache không tồn tại. H thay bằng guard/fallback trả người dùng về danh sách phiếu, giữ `PENDING` drafts. Các app **không** đổi schema SQLite v7, bundle ID hoặc Keychain access group; backend API hỗ trợ A/B/H song song.

**Kênh:** mọi số dưới đây cho **App Store iOS** hoặc TestFlight H (nêu rõ). Nhóm MDM/alternative distribution **ngoài phạm vi số liệu**. Không trộn TestFlight users với production users.

### 42.2. Phased B ngày 1: eligible, assigned, automatic installed, manual installed

Tại lúc B được phát hành theo phased release ngày 1:

- **60.000** thiết bị/tài khoản đủ điều kiện automatic update (được đơn giản hóa thành một tập thiết bị trong fixture, không phải số toàn bộ Apple Accounts).
- Theo ngày 1 **1%**, giả định **600** thiết bị được chọn để automatic update.
- **440** trong 600 đã hoàn tất cài B **qua automatic updates**.
- **260** lượt cài B **qua manual App Store update** thuộc thiết bị **không nằm trong 600 assigned**; disjoint theo giả định.
- Tổng B installed theo snapshot: **440+260 = 700** thiết bị.
- Trong 700 installed, **560** active thuộc tập telemetry cho cùng cửa sổ 24h; số còn lại không được giả là crash-free.
- Người dùng tải thủ công là lý do **700 installed lớn hơn 600 auto-assigned** mà không có mâu thuẫn.
- Số liệu này là **bộ đếm mô phỏng có coverage rõ**, không hứa App Store Connect tự cung cấp chính xác từng tập theo cách nhóm định nghĩa.

**Không cộng** 60.000 + 600 + 700 + 560 để tạo “tổng người dùng”. Không gọi phased **1%** là phần trăm người **đã cài B**.

### 42.3. Hai cửa sổ 24h baseline và bad build

Trong bài này, hai metric được tạo từ **cùng tập telemetry mô phỏng có opt-in** cho từng cửa sổ, không giả chúng là số liệu Apple API thật:

| Cửa sổ | Version / nguồn | Active devices telemetry | Unique active devices có ≥1 crash | Total crash events | Sessions |
|---|---|---:|---:|---:|---:|
| **10/12 09:00 → 11/12 09:00** | A baseline, production | **2.400** | **12** | **20** | **8.000** |
| **11/12 09:00 → 12/12 09:00** | B bad, production | **560** | **56** | **84** | **1.400** |

Tất cả thời điểm theo UTC+7. Trong fixture, `activeDevices` và crash unique cùng tracking scope và **mỗi unique device được đếm một lần trong cửa sổ**; crash events có thể nhiều hơn thiết bị có crash. Nguồn dữ liệu production thật của Apple chịu giới hạn opt-in/aggregation/privacy/delay; **không** so các giá trị giả định này như provider SLA.

**Định nghĩa hai metric bài tập:**

\[
r_{\text{custom affected}} = \frac{\text{unique active devices có ≥1 crash}}{\text{active devices đo được}}\times 100\%.
\]

\[
r_{\text{crashes/session}} = \frac{\text{tổng crash events}}{\text{tổng sessions cùng scope}}\times 100\%.
\]

Metric thứ hai có công thức tương đồng định nghĩa App Store Analytics **crash rate**, nhưng các con số của fixture **không phải báo cáo thật của Apple**, nên gọi **App Store-style sessions ratio**. Không dùng hai rate thay nhau.

### 42.4. Tạm dừng B và áp dụng remote flag

Sau khi dừng **B phased automatic updates**, config service phát `offline_scan_advanced_enabled=false`, revision **4**.

Snapshot phân nhóm **700 thiết bị đã cài B**:

| Phân nhóm | Số máy | Ý nghĩa |
|---|---:|---|
| Reachable đã gửi **ACK applied revision4** | **420** | Có event áp dụng policy, không đồng nghĩa hành trình được hoàn tất |
| Reachable nhưng **chưa thấy ACK** | **80** | Thiếu xác nhận; chưa kết luận chưa apply |
| Chưa reachable (offline/chưa mở app/không telemetry) | **200** | Không thể hứa nhận policy |
| **Tổng B installed** | **700** | Ba nhóm không overlap |

**Tổng reachable = 420+80 = 500**. Máy chưa có ACK quan sát = **80+200 = 280**. Không gọi 280 “chắc chắn chưa hề nhận config”: telemetry thiếu cũng có thể làm không thấy ACK. Một số app crash trước khi fetch, nên H vẫn cần được phát.

### 42.5. Support tickets và mức độ xác nhận

Support nhận **120 tickets**, phân loại mỗi ticket vào đúng một *primary category*:

| Category | Tickets | Ý nghĩa |
|---|---:|---|
| `SCAN_CRASH` | **72** | Crash khi mở Quét |
| `PENDING_DRAFT_QUESTION` | **24** | Người dùng hỏi về phiếu chưa lên web |
| `LOGIN_DELAY` | **14** | Login chậm/timeout |
| `OTHER` | **10** | Triệu chứng khác |
| **Tổng** | **120** | Không phải 120 người dùng duy nhất |

Có **0 lost drafts được xác nhận trong required fixture tests**; điều đó **không** chứng minh 0 lost drafts ở production. `24 pending question tickets` không phải 24 records đã mất. Không có dữ kiện về số tickets đã resolved, nên cuối bài **không tự viết 120/120 resolved**.

### 42.6. Tiêu chí release nội bộ được đặt trước khi nhìn hotfix metrics

Đây là **ngưỡng giả định của nhóm**, không phải yêu cầu từ Apple:

| Gate | Điều kiện |
|---|---|
| `SIGNING/IDENTITY` | H cùng `com.example.field`, signing/entitlements và App Store version/build chính xác |
| `REVIEW` | Có TestFlight/device QA, H đã nộp review, được **Approved** trước khi production |
| `DATA` | **0 lost drafts / 0 cross-account leaks / 0 duplicate business effects** trong required tests |
| `UPGRADE` | **90/90** records giữ nguyên trên **mỗi** fixture A→H và B→H |
| `SCAN` | Cache nil/empty không force-unwrap crash; safe fallback hoạt động |
| `CUSTOM AFFECTED RATE` | < **2,0%** unique affected / active trong cùng 24h window |
| `SESSION CRASH RATIO` | < **1,0%** crash events / sessions trong cùng window |
| `MIN_TESTFLIGHT_SAMPLE` | ≥ **300** active trong một 24h cửa sổ TestFlight H |
| `MIN_DAY1_PROD_SAMPLE` | ≥ **600** active trong 24h sản xuất đầu tiên của H |
| `SUPPORT/PROVENANCE` | Archive/dSYM, review record, contact/support offline owner, redacted metrics sẵn |
| `AUTO SCHEDULE` | Nếu đạt ngưỡng, owner **đề xuất để phased schedule tiếp tục**; nếu thiếu/fail thì **pause**, không có nút ramp % tự chọn |

Tại bất kỳ giai đoạn nào, confirmed data/security P0 **không bị bù** bởi crash rate thấp. Cột `sample` là active **cùng nguồn** trong 24h đo; không lấy 300 tickets/beta download để thay 300 active.

### 42.7. Hotfix H: TestFlight khác App Store Production ngày 1

| Tập H | Window | Active | Unique devices crash | Crash events | Sessions | Distribution |
|---|---|---:|---:|---:|---:|---|
| **TestFlight H** | 12/12 16:00 → 13/12 16:00 | **350** | **4** | **5** | **900** | Beta, chưa App Store approved |
| **App Store H day1** | 14/12 09:00 → 15/12 09:00 | **650** | **6** | **8** | **1.950** | Phased ngày1: 1% auto, manual allowed |

**Cài H trong App Store day1** (snapshot tách khỏi telemetry):
- Tập đủ điều kiện automatic updates giả định vẫn **60.000**.
- Apple ngày1 **1%**, chọn **600** auto-assigned.
- **520** trong 600 đã cài H tự động.
- **300** cập nhật H thủ công từ nhóm **ngoài 600 auto-assigned** (disjoint theo fixture).
- Tổng H installed **520+300=820**.
- Trong 820 installed có **650 active** trong cửa sổ telemetry ở bảng.

Một người có thể từng cài B rồi đến H hoặc từ A→H; fixture **không cho ma trận giao nhau** nên **không** cộng `700 B installed + 820 H installed` rồi gọi là 1.520 người dùng duy nhất. TestFlight350 và H production650 cũng có thể overlap; **không** cộng thành 1.000 unique users.

### 42.8. Hai fixture upgrade riêng và một operation có ACK mất

Có **hai bản sao DB độc lập**, mỗi bản được seed **90 bản nháp/outbox của user A đang `PENDING`**, phiếu #42 revision **12**; user B có phiếu #77 revision **4**.

- **Nhánh A→H:** Update trực tiếp A63911→H64105, **90/90 giữ lại**, không gửi HTTP; cả 90 tiếp tục PENDING. Đây là *independent seed*.
- **Nhánh B→H:** Update B64012→H64105, **90/90 giữ lại**. Sau update, A sync đúng `op-A42-13` với `(account=A, bodyHash ổn định, expectedRev=12)`.
- **Attempt 1:** Server authz hợp lệ, idempotency key mới, commit #42 **rev12→13**, nhưng HTTP ACK response bị mất.
- **Attempt 2:** Client retry cùng `(A, op-A42-13, bodyHash)`, ledger trả receipt rev13, **không tạo rev14**.
- Client ghi `1 ACKED +89 PENDING` trên bản sao B→H; nhánh A→H vẫn **90 PENDING**.
- Sau đó user A logout, B login; B thử GET #42 bị **403** và không thấy cache A, #77 của B vẫn rev4. GET này là **read request**, không nằm trong 2 HTTP mutating attempts.
- **Không cộng** hai bản seed90 thành 180 người dùng hoặc 180 mutations. Chỉ có **1 logical operation, 2 HTTP mutating attempts, 1 server effect** ở nhánh B→H.

### 42.9. Những gì được xem là đã xảy ra và chưa xảy ra trong fixture

| Đối tượng | Trạng thái giả định tại lúc đánh giá | Không được suy |
|---|---|---|
| B phased | `PAUSED`, observed App Store Connect | 700 machines đã hạ về A |
| Manual B availability khi B phased pause | Có thể còn đường manual từ Store khi B còn live | Pause đồng nghĩa ban toàn bộ downloads |
| Config revision4 | 420 ACK/500 reachable/700 installed | Tất cả B đã hết crash |
| H TestFlight | 350 active, QA DATA gates PASS | H đã qua production App Review |
| H App Review | Submitted, expedite **requested**, rồi approved theo timeline | Expedite đảm bảo được duyệt mọi lần |
| H App Store | Day1 phased 1%, day2 tự tiếp diễn nếu không pause | Đã phân phối tới 100% users |
| Support120 tickets | Phân loại; số resolved **không được cho** | 120 người đã hồi phục |
| MDM/alternate channels | Ngoài số liệu | App Store pause tự xử lý kênh khác |

## 43. Timeline T0–T23: sáu ngày quan sát, không giả “review lập tức”

Toàn bộ thời điểm dưới đây là **15/12/2026 trở về trước**, theo **UTC+7**, thuộc **fixture RC-14**, không phải log của App Store Connect. Các cửa sổ crash kéo dài **đủ 24 giờ**; không lấy thời gian giữa hai hành động 5 phút để tự sinh dữ liệu 24h.

| Mốc | Ngày giờ | Sự kiện và bằng chứng |
|---|---|---|
| **T0** | **10/12 09:00** | Bắt đầu quan sát A6.3.9/b63911, baseline production. |
| **T1** | **11/12 09:00** | Kết thúc baseline A 24h: 2.400 active, 12 crashed devices, 20 crash events, 8.000 sessions. Cùng thời điểm B6.4.0/b64012 bắt đầu phased day1 **1% automatic**. |
| **T2** | **12/12 09:00** | Kết thúc B 24h: eligible60.000, auto-assigned600, auto-installed440, manual260 ngoài assigned, total installed700. Telemetry B: active560, unique crashed56, crash events84, sessions1.400. |
| **T3** | **12/12 09:05** | SRE tính B custom affected ratio10% và crashes/session6%; Incident Commander đặt P1, Data/Security vẫn rà lỗi quyền/nháp riêng. |
| **T4** | **12/12 09:12** | Release Manager **yêu cầu Pause Phased Release** của B trong App Store Connect, không chọn Remove from Sale hoặc “Release to All”. |
| **T5** | **12/12 09:18** | Quan sát state B `PAUSED`; user đã có B vẫn chạy, manual update có thể tiếp tục khi B còn Store availability. |
| **T6** | **12/12 09:20** | Backend phát policy revision**4** `offline_scan_advanced_enabled=false` cho build B, không xóa local drafts. |
| **T7** | **12/12 09:50** | Snapshot B700 installed: reachable500, trong đó ACK applied420, chưa ACK80; unreachable200; tổng không ACK quan sát280. |
| **T8** | **12/12 10:00** | Support tổng kết **120 tickets**: 72 scan crash, 24 pending question, 14 login, 10 other; không coi 24 drafts đã mất. |
| **T9** | **12/12 10:30** | iOS Lead tái hiện B force-unwrap `cachedScanIndex!` khi cache nil; QA thêm regression test, fallback cơ bản. |
| **T10** | **12/12 12:00** | Hotfix H6.4.1/b64105 ở source **`bc91ed4`**, khác A/B; cùng bundle ID và schema v7, code phòng nil. |
| **T11** | **12/12 13:00** | Hai test datasets độc lập A→H/B→H đều giữ **90/90 drafts/outbox PENDING** sau in-place update, không uninstall. |
| **T12** | **12/12 13:10** | Chỉ B→H sync `op-A42-13`: attempt1 commit #42 rev12→13 nhưng ACK mất; attempt2 nhận receipt rev13, **1 effect**. B GET #42 bị403, #77 rev4. |
| **T13** | **12/12 15:30** | H TestFlight build được xử lý/available cho group test theo fixture; không phải production approval. |
| **T14** | **12/12 16:00** | Bắt đầu cửa sổ **24h TestFlight H**, kiểm scan, offline upgrade, permissions/device. |
| **T15** | **13/12 16:00** | TestFlight H 24h: active350, crashed devices4, crash events5, sessions900; required DATA/SCAN gates PASS theo fixture. |
| **T16** | **13/12 17:00** | H đã hoàn chỉnh/QA, **submit App Review** với reproducer, Review Notes, test credentials được cấp đúng quy trình. |
| **T17** | **13/12 17:10** | Release Manager **request expedited review** vì lỗi nghiêm trọng, không hứa Apple phải duyệt hoặc duyệt vì request. |
| **T18** | **14/12 08:00** | App Review của H **Approved theo fixture**; không chứng minh expedite luôn thành công trong thực tế. |
| **T19** | **14/12 09:00** | H App Store **phased day1 1%** bắt đầu, manual update vẫn khả dụng; B phased đã PAUSED. |
| **T20** | **15/12 09:00** | Đủ 24h H production day1: auto-assigned600, auto-installed520, manual300 ngoài assigned, total installed820; telemetry active650, crashed devices6, crash events8, sessions1.950. |
| **T21** | **15/12 09:05** | Provider state của fixture ghi H tiếp tục theo lịch **phased day2 2%** vì không bị pause, **không phải** Release Manager bấm một nút ramp2%. |
| **T22** | **15/12 09:10** | Đánh giá 650 active ≥600; custom affected≈0,923%<2%, events/session≈0,410%<1%, required safety tests PASS. Đủ căn cứ **duy trì giám sát**, không chứng minh 100% đã cài. |
| **T23** | **15/12 09:30** | H **đang phased day2 2%**, B vẫn `PAUSED`; chưa 100%, nhóm B offline và 120 support tickets chưa có dữ liệu resolved cần owner/follow-up. Incident chưa “all users recovered”. |

### Ba suy luận tuyệt đối không được viết

1. `700 B installed > 600 auto-assigned` **không** chứng minh Apple phát vượt 1% tự động: có 260 lượt tải thủ công **disjoint** theo fixture.
2. `H TestFlight 350` cộng `H production 650` thành **1.000 unique users** là sai: hai tập có thể overlap, cửa sổ và distribution khác.
3. `H day2 2%` **không** là thao tác manual ramp đã được nhóm QA phê duyệt; App Store phased schedule tự tiến nếu không pause, phải quan sát state thực.

### Incident elapsed và lời hứa hỗ trợ

T4→T5 là 6 phút giữa **pause requested** và **observed**, chỉ là thời gian trong fixture; không khẳng định tác động phân phối đến mọi device trong 6 phút. T16→T18 là quãng chờ review **theo tình huống**, không phải Apple SLA. Không suy “phát hành hotfix xong 100% users cập nhật” từ trạng thái H day2.

## 44. Bài thực hành 40 câu: quyết định, phép tính, support

**Quy ước giải:** chỉ dùng fixture mục 42, timeline mục 43 và định nghĩa mục 1–41. Không tự thêm Apple users, trộn TestFlight với production, giả 24 support tickets là 24 drafts lost hoặc tự tạo App Review action khác. Các số 1%/2% theo phased schedule; threshold 2%/1%/n300/600 là chính sách **nội bộ giả định**, không phải Apple.

### A. Phased release, review và app identity (1–10)

1. Phased release iOS phân phối cho nhóm nào? Nêu tỷ lệ **bảy ngày** và liệu manual download có bị chặn khi chưa được chọn auto hay không.
2. Pause khác Remove from Sale và khác rollback binary trên máy đã cài thế nào?
3. Apple cho phép bao nhiêu ngày **pause cộng dồn**, và resume tiếp tục ở giai đoạn nào?
4. Vì sao trong RC-14 có **700 máy B đã cài**, dù day1 chỉ có **600 assigned** auto?
5. Người dùng B đã cài khi T5 PAUSED sẽ tự quay lại A không? Cần đường xử lý gì?
6. Nêu `CFBundleShortVersionString`, `CFBundleVersion` và bundle ID của A/B/H; vì sao không gọi build string là Android versionCode?
7. Tại sao cần **new App Store version** H thay vì đẩy ngược A6.3.9 từ Store?
8. TestFlight H sẵn sàng có tương đương H được App Store Review approved không? Thời hạn beta build là bao nhiêu?
9. Điều kiện **thứ tự** để request expedited review là gì? Có thể hứa được duyệt trong vài giờ không?
10. T23 H đang ở day1 hay day2, tỷ lệ auto bao nhiêu, ai đã quyết định “ramp 2%”?

### B. Các mẫu số, crash rates và flag (11–20)

11. Baseline A có **custom affected-device ratio** bao nhiêu?
12. Baseline A có **crash events/session** bao nhiêu?
13. Bad B có **custom affected-device ratio** và **crash events/session** bao nhiêu?
14. Số học mô tả: B cao hơn A bao nhiêu lần ở từng rate? Có khẳng định quan hệ nhân quả 100% không?
15. Trong 600 B auto-assigned, tỷ lệ 440 auto-installed là bao nhiêu? 260 manual chiếm bao nhiêu % trong 700 total B installs?
16. B700 installed chiếm bao nhiêu % của 60.000 auto-eligible; B560 active chiếm bao nhiêu % của B700 installed? Các tỷ lệ này có cùng mẫu số không?
17. Tại T7, `420 ACK /500 reachable` và `420 ACK /700 installed` bằng bao nhiêu %?
18. B chưa có ACK quan sát bao nhiêu máy, chiếm bao nhiêu % installed? Chúng có chắc chắn chưa apply flag không?
19. Vì sao Apple Analytics crash rate không giống unique devices có crash/active devices? Với 84 events/1.400 sessions, metric nào đang được tính?
20. Tại sao `0 crash reports` trên các máy offline/không opt-in không đủ kết luận app an toàn?

### C. Hotfix, TestFlight, App Store và dữ liệu (21–30)

21. TestFlight H 4 crashed/350 active và 5 events/900 sessions có hai tỷ lệ nào?
22. TestFlight350 đạt n≥300 cùng ngưỡng internal crash<2%, events/session<1% không? Đủ tự gọi H đã production approved chưa?
23. H App Store day1 6 crashed/650 active, 8 events/1.950 sessions: tính hai tỷ lệ (làm tròn 3 chữ số thập phân).
24. H production active650 có đủ n≥600 để **xét duy trì lịch phased** không? Dữ kiện có chứng minh H đã tới 100% không?
25. H520 auto installs trong 600 assigned chiếm bao nhiêu %? 300 manual chiếm bao nhiêu % trong 820 H installs?
26. Có thể cộng 700 B installed và 820 H installed để lấy unique users trong incident không? Vì sao?
27. Support120 tickets chia 72/24/14/10: tính tỷ lệ từng category.
28. Có thể coi 24 `PENDING_DRAFT_QUESTION` là 24 drafts mất? Cần kiểm nguồn dữ liệu nào?
29. A→H và B→H giữ bao nhiêu nháp trên mỗi nhánh, có thể cộng thành 180 unique người dùng không?
30. B→H sync `op-A42-13` bao nhiêu logical operations/HTTP mutating attempts/server effects, ticket #42 revision cuối nào? User B GET #42 có là một mutation không?

### D. Quy trình ứng cứu và báo cáo (31–40)

31. Sắp xếp các hành động: điều tra, pause B, flag4, fix H, TestFlight, submit App Review, request expedite, release H, monitor.
32. Nếu H crash xảy ra trước fetch flag, có thể chữa chỉ bằng remote config không? Cần biện pháp nào?
33. Soạn thông báo 5–7 câu cho người đã cài B còn drafts chưa sync, tránh hứa auto downgrade/ETA.
34. Chọn ít nhất **16 ca IOS-xx** cần thực sự test, bao phủ phase/manual, signing, data, offline, review, analytics, support.
35. Nêu cách bảo toàn dữ liệu offline và Keychain khi hotfix thay đổi code nhưng cùng SQLite schema v7.
36. Tạo ma trận `APPROVED_FOR_REVIEW`, `READY_FOR_PHASED_START`, `PHASED_ACTIVE`, `PAUSED`, `INCIDENT_RESOLVED` với evidence.
37. Nếu App Store chưa duyệt hotfix, support có được nói “bản 6.4.1 đã sẵn cho mọi người” không? Nêu status đúng.
38. Nếu một thiết bị B đã cài qua MDM/enterprise, thao tác Pause trong App Store Connect có chặn bản cập nhật MDM không?
39. Viết RCA 7–10 dòng về root cause, giai đoạn phát hiện, cohort, flag ACK, review/approval, 2 đường nâng cấp và follow-up.
40. Tại T23, phân loại A/B/H, config, support và những bước chưa hoàn tất; có đóng incident hoàn toàn được không?

### Yêu cầu bài nộp

- Bảng đầy đủ version/build/source A/B/H và **nhật ký T0–T23** cùng timezone.
- Bảng tách `eligible / auto-assigned / auto-installed / manual-installed / total-installed / active` cho **B và H**, không cộng hai releases.
- Công thức/đáp số hai crash metrics theo từng dataset A, B, H TestFlight, H Production; nguồn và mẫu số rõ.
- Kết quả config revision4 ACK theo **reachable** và theo **installed**, chia đủ ba nhóm 420/80/200.
- Hai đường upgrade A→H/B→H 90 drafts độc lập, outcome của `op-A42-13` không double effect.
- Tối thiểu 16 ca IOS-xx với `NOT_RUN` khi chưa chạy ngoài fixture, approval roles và data-risk controls.
- Một incident memo/support notice có **App Review state** thực và cảnh báo pause chỉ auto updates.

## 45. Đáp án tự đối chiếu: quyết định theo App Store state, không theo một tỷ lệ

<details>
<summary>Mở đáp án RC-14 sau khi tự giải 40 câu và các bảng số liệu</summary>

### 45.1. App Store, phased và App Review (câu 1–10)

**1.** Phased iOS áp cho **automatic updates** theo ngày1→7: **1%, 2%, 5%, 10%, 20%, 50%, 100%**. Người dùng đủ điều kiện có thể **tải thủ công** bản update từ App Store dù không được auto-assigned. Đây là khác biệt quan trọng với cách nghĩ “1% nghĩa chỉ 1% có thể nhận”.

**2.** **Pause** dừng tiến trình automatic phased của một bản; không chặn manual download và không downgrade bản đã cài. **Remove from Sale** làm app không còn bán/cung cấp công khai theo vùng, có tác động đến new users, có điều kiện redownload/update cho previous users và phá phased process cũ; không phải nút rollback. Máy đã cài B vẫn có B.

**3.** Apple cho **tổng 30 ngày** pause trong một phased release, có thể nhiều đợt; resume từ ngày đang dở, không reset 30 ngày hay quay về ngày1 sau mỗi lần pause.

**4.** 600 là **auto-assigned**, 440 trong số đó tự động cài, và **260 manual** từ các máy ngoài 600; `440+260=700` installed, không có lỗi về vượt 1% vì manual không thuộc hạn mức automatic assignment.

**5.** Không tự quay lại A6.3.9. Người có B cần mitigation flag/server hợp lệ, hướng dẫn tạm thời và bản **H6.4.1** mới được phát/cài qua đường update chuẩn; hỗ trợ người offline.

**6.** A=`6.3.9`/`63911`, B=`6.4.0`/`64012`, H=`6.4.1`/`64105`, tất cả cùng **bundle ID `com.example.field`**. Marketing version là `CFBundleShortVersionString`, build string là `CFBundleVersion`; không phải Android `versionCode`, không áp quy tắc integer của Android.

**7.** Apple yêu cầu tạo/nộp **new App Store version** khi bản hiện hành bị lỗi; không trực tiếp revert previous version. H cần source fix, signing, tests từ A/B lên H, review và distribution.

**8.** TestFlight có thể thử beta **tối đa 90 ngày**, external build có thể cần TestFlight App Review. Beta available/testers PASS **không** tương đương H được duyệt production App Store.

**9.** Phải **submit App Review trước**, cung cấp Notes/reproducer, demo/test credentials đúng policy, rồi yêu cầu expedite. Apple đánh giá; **không hứa thời điểm hoặc chắc chắn approved**. Ở fixture T17 request và T18 approved là hai sự kiện riêng, không có dữ kiện chứng minh request đã gây ra approval.

**10.** T23 H đang **phased day2 2% automatic** theo state fixture; App Store tự tăng theo lịch, **không ai bấm manual “ramp 2%”**. Không đồng nghĩa H đã cài trên 2% toàn bộ eligible hoặc 100%.

### 45.2. Hai crash rates, installed cohorts và flag ACK (câu 11–20)

Hai phép chia:

\[
r_{\text{custom affected}} =
100\frac{\text{unique crash-affected active devices}}{\text{measured active devices}},
\quad
r_{\text{events/session}} =
100\frac{\text{crash events}}{\text{sessions}}.
\]

| Dataset | Custom affected-device ratio | Crashes per session (App Store-style) |
|---|---|---|
| **A baseline** | `12 / 2.400` = **0,500%** | `20 / 8.000` = **0,250%** |
| **B bad** | `56 / 560` = **10,000%** | `84 / 1.400` = **6,000%** |
| **H TestFlight** | `4 / 350` ≈ **1,143%** | `5 / 900` ≈ **0,556%** |
| **H App Store day1** | `6 / 650` ≈ **0,923%** | `8 / 1.950` ≈ **0,410%** |

**11.** `12/2400×100=0,5%` custom affected devices ở A.

**12.** `20/8000×100=0,25%` crashes/session ở A.

**13.** B custom `56/560=10%`, events/session `84/1400=6%`. **Đừng gọi 10% là Apple Crash Rate**; Apple Analytics dùng events/session.

**14.** B so A: custom `10/0,5=20 lần`, events/session `6/0,25=24 lần` — **tỷ số mô tả** giữa hai tập/cửa sổ khác, không khẳng định toàn bộ chênh lệch do riêng code B; có thể có device mix, scan exposure, consent/coverage bias.

**15.** Auto-installed trong assigned B `440/600×100≈73,333%`; manual trong total B installed `260/700×100≈37,143%`. Không dùng `700/600` làm auto installation success rate, vì tổng chứa manual ngoài assignment.

**16.** B700 installed trong eligible60.000 `700/60.000×100≈1,167%`. B560 active trong installed700 `560/700×100=80%`. Một bên mẫu số eligible, bên kia mẫu số installed; **không cùng metric**.

**17.** Flag ACK/reachable `420/500×100=84%`. Flag ACK/all installed `420/700×100=60%`.

**18.** Không thấy ACK `80 reachable +200 unreachable =280` hay `280/700×100=40%` installed. Thiếu ACK có thể do offline/crash-before-fetch/không gửi telemetry; không suy tất cả 280 chắc chắn chưa áp dụng policy.

**19.** Apple Analytics **crash rate** đếm events/sessions; custom unique crash-affected devices dùng unique/devices. `84/1400=6%` là **crash-events-per-session ratio** tương đồng công thức Apple; trong fixture dữ liệu nội bộ giả định, không phải report do Apple đo.

**20.** App offline/không consent/chưa khởi chạy SDK hoặc crash trước init có thể không tạo telemetry; Apple reports có threshold/delay. Không thấy events **không** bằng 0 errors.

### 45.3. Hotfix, TestFlight, hỗ trợ và đường nâng cấp (câu 21–30)

**21.** H TestFlight custom `4/350×100≈1,143%`; session crash ratio `5/900×100≈0,556%`.

**22.** `350≥300`, `1,143%<2%`, `0,556%<1%` cùng safety/QA gates PASS theo fixture ⇒ **đủ điều kiện đề xuất gửi hotfix theo quy trình App Review/phased**, không tự thành approved production. Apple approval riêng ở T18.

**23.** H App Store day1 custom `6/650×100≈0,923%`; events/session `8/1950×100≈0,410%` (làm tròn ba chữ số thập phân). Đây vẫn là hai metric khác.

**24.** `650≥600`, custom<2% và events/session<1%, safety/upgrade gates PASS ⇒ **đủ điều kiện để đề xuất duy trì phased automatic schedule**. Không chứng minh H đã đến 100%; tại T23 App Store mới ở day2 2% automatic.

**25.** H auto `520/600×100≈86,667%`; manual share trong installed `300/820×100≈36,585%`. Manual H có thể từ trước đó cài B hoặc A; fixture không biết union.

**26.** Không. B700 và H820 là snapshots khác ngày/version, **có thể cùng một thiết bị xuất hiện ở cả hai**. Không có giao nhau hoặc distinct user IDs nên không tính unique union.

**27.** Tickets: `72+24+14+10=120`. Scan crash `72/120=60%`; pending question `24/120=20%`; login `14/120≈11,667%`; other `10/120≈8,333%`. Một user có thể mở nhiều tickets.

**28.** `24 PENDING_DRAFT_QUESTION` là **triệu chứng/hỏi trạng thái**, chưa chứng minh mất 24 drafts. Kiểm local DB snapshots, opId, accountScope, file attachments, backend receipts, expectedRevision và support follow-up trước khi gắn data loss.

**29.** A→H **90/90**, B→H **90/90** records sau in-place update. Hai datasets seed độc lập, **không** tương đương 180 người dùng/records production duy nhất.

**30.** B→H chỉ một `op-A42-13`, **2 mutating HTTP attempts**, **1 server effect**, ticket #42 rev**12→13**; sau ACK client là **1 ACKED +89 PENDING**. A→H vẫn **90 PENDING** và không có HTTP. GET B→#42 nhận **403** là **read denied**, không thêm mutation; #77 của B rev4.

### 45.4. Cách triển khai và báo cáo (câu 31–40)

**31.** Thứ tự: thu metric B và đặt severity → yêu cầu/kiểm Play/App Store state B `PAUSED` → publish flag4 và đo ACK → tái hiện cachedScanIndex nil, sửa H → old/bad upgrade QA + TestFlight → **submit App Review** → **request expedited review** sau submit → khi approved và release readiness PASS thì phát H phased → quan sát day1/day2 và Support.

**32.** Không. Nếu crash trước code remote fetch, không có nơi áp dụng flag. Cần binary H sửa nil guard, fallback nằm trong code, có thể phối hợp backend containment và hỗ trợ ngoài app.

**33.** Thông báo mẫu: “Chúng tôi đang điều tra lỗi Quét tài liệu ngoại tuyến trên phiên bản 6.4.0. Cập nhật tự động theo giai đoạn đã được tạm dừng, nhưng người đã cài vẫn có thể gặp lỗi. Nếu ứng dụng còn mở được, hãy tạm tránh Quét nâng cao nếu support xác minh workaround. **Đừng gỡ hoặc xóa dữ liệu khi còn bản nháp chưa đồng bộ.** Không cần gửi OTP hay nội dung phiếu nhạy cảm để báo lỗi. Chúng tôi sẽ thông báo trên kênh chính thức khi bản sửa App Store được duyệt và cung cấp cho bạn; việc cập nhật phụ thuộc thiết bị/vùng/Store. Hãy liên hệ bộ phận hỗ trợ nếu app không mở được.”

**34.** Ví dụ 24 ca cần chạy: `IOS-01, IOS-03, IOS-04, IOS-05, IOS-06, IOS-14, IOS-16, IOS-18, IOS-21, IOS-24, IOS-27, IOS-34, IOS-36, IOS-38, IOS-42, IOS-45, IOS-46, IOS-48, IOS-51, IOS-52, IOS-57, IOS-63, IOS-70, IOS-80`. Có **24 ca được đề xuất**, lớn hơn yêu cầu 16; mọi ca ngoài fixture vẫn `NOT_RUN` cho tới khi có evidence. Phải chọn thêm các devices/iOS versions đúng impact khi áp dụng.

**35.** Test in-place upgrade cùng `com.example.field`, đúng signing/entitlements/Keychain group; giữ DB v7, 90/90 records, attachments, opId, user scope. Test process death, logout/login, offline save; so server receipts, không dùng uninstall để làm sạch fixture.

**36.** Ma trận:

| State | Bằng chứng cần có |
|---|---|
| `APPROVED_FOR_REVIEW` (nội bộ) | Reviewed source, signed archive, QA/test data/security, review notes |
| `READY_FOR_PHASED_START` | Apple **approved** build, availability/metadata đúng, on-call/telemetry/support sẵn |
| `PHASED_ACTIVE` | App Store Connect xác nhận phase và ngày hiện hành; manual distribution giải thích rõ |
| `PAUSED` | Request+observed provider state, timestamp, total pause days và manual exposure |
| `INCIDENT_RESOLVED` | Quality/data/support gates, impacted B cohort update path, audit/RCA và follow-up owner |

**37.** Không. Khi review chưa duyệt, thông báo đúng là **“đã nộp bản sửa và đang chờ App Review”**; expedited request không là approval. Nếu chỉ TestFlight thì nói *đang thử nghiệm*, không nói production available.

**38.** Không tự động. MDM/enterprise có deployment policy và signing riêng; phối hợp IT owner để pause/phát IPA mới/managed App Store update theo kênh, không coi App Store Connect phase là chính sách cho mọi MDM.

**39.** RCA mẫu:

> IOS-REL-14: B6.4.0/b64012 đọc `cachedScanIndex!` khi scan offline chưa có cache, gây crash trên subset users; QA thiếu empty-cache in-place regression.  
> B day1 auto-assigned600, auto-installed440, manual260 nên installed700; telemetry B560 active, 56 unique crashed, 84 events trong 1.400 sessions.  
> Release Manager pause automatic phased B, xác nhận `PAUSED`; manual downloads vẫn có thể.  
> Policy revision4 tắt Quét nâng cao nhưng chỉ 420 ACK/500 reachable/700 installed, nên không coi triage đã chữa hết.  
> H6.4.1/b64105 sửa nil guard và fallback; A→H/B→H đều giữ 90/90 drafts, outbox op-A42-13 retry chỉ 1 server effect.  
> H TestFlight350 active qua gates; App Review được submit trước khi request expedite, Apple approved theo fixture.  
> H App Store day1 có custom 0,923% và sessions 0,410%; schedule tiến tự động tới day2 2%.  
> Support Lead tiếp tục theo dõi 120 tickets và B offline; QA/SRE bổ sung empty-cache, device/analytics regression. Incident chưa all-resolved.

**40.** T23: A6.3.9 vẫn trên các máy chưa update; B6.4.0 **phased PAUSED** nhưng vẫn cài trên subset devices, manual path có thể còn; H6.4.1 **phased day2 2%** và chưa full 100%. Policy4 có420 ACK trên 700 B installed. 120 tickets chưa có số resolved. Các B offline chưa được chứng minh update/mitigated; chưa nên đóng incident hoàn toàn.

### 45.5. Tự kiểm tránh nhầm dữ liệu

- **1% phased** là automatic update schedule; manual download không bị cohort cap.
- App Store crash rate **events/sessions**, custom unique ratio **devices/devices**.
- A/B/H metrics ở các window/source khác nhau; tỷ số quan sát không chứng minh tác động nhân quả.
- H TestFlight350 có thể overlap H production650; không cộng unique users.
- `420 ACK` không là 420 hoàn thành business tasks.
- 90+90 là **hai bản seed độc lập**, không là số users production.
- App Review expedite request **không** đảm bảo approval.
- Day2 2% **tự theo lịch**, không có nút thủ công “ramp 2%”.
- `PAUSED` không có nghĩa installed B đã downgrade, và manual update B có thể vẫn tồn tại khi bản đó available.
- Ticket được gửi thông báo **không** tự trở thành `RESOLVED`.

</details>

## 46. Swift: mô hình quyết định hotfix không tự điều khiển App Store

Đây là **policy model thuần Swift**. Mục tiêu là hiển thị **đủ điều kiện đề xuất** hay **phải pause/điều tra**, không tự gọi App Store Connect API và không nhận kết quả từ client do user tự khai.

~~~swift
import Foundation

enum HotfixGoal {
    case startPhasedRelease
    case keepPhasedReleaseActive
}

enum HotfixVerdict: Equatable {
    case readyForPhasedStart
    case eligibleToKeepActive
    case holdInsufficientEvidence
    case block
}

struct HotfixEvidence {
    let activeDevices24h: Int?
    let uniqueCrashDevices24h: Int?
    let crashEvents24h: Int?
    let sessions24h: Int?

    // Two separate seed datasets from RC-14.
    let oldToHotfixDraftsRetained: Int?
    let badToHotfixDraftsRetained: Int?

    let noCrossAccountLeak: Bool?
    let noDuplicateServerEffect: Bool?
    let scanFallbackPassed: Bool?
    let signingAndIdentityPassed: Bool?
    let artifactProvenancePassed: Bool?
    let supportPlanReady: Bool?
    let appReviewApproved: Bool?
    let measuredOnProduction: Bool
}

func assessHotfix(
    _ e: HotfixEvidence,
    goal: HotfixGoal
) -> HotfixVerdict {
    // A confirmed critical failure outranks
    // a low crash rate or missing telemetry.
    let hardChecks: [Bool?] = [
        e.noCrossAccountLeak,
        e.noDuplicateServerEffect,
        e.scanFallbackPassed,
        e.signingAndIdentityPassed,
        e.artifactProvenancePassed,
        e.supportPlanReady
    ]

    if hardChecks.contains(where: { $0 == false }) {
        return .block
    }

    if let retained = e.oldToHotfixDraftsRetained,
       retained != 90 {
        return .block
    }
    if let retained = e.badToHotfixDraftsRetained,
       retained != 90 {
        return .block
    }

    // Review not yet approved: still possible later.
    if e.appReviewApproved != true {
        return .holdInsufficientEvidence
    }

    guard !hardChecks.contains(where: { $0 == nil }),
          e.oldToHotfixDraftsRetained != nil,
          e.badToHotfixDraftsRetained != nil,
          let active = e.activeDevices24h,
          let uniqueCrash = e.uniqueCrashDevices24h,
          let crashEvents = e.crashEvents24h,
          let sessions = e.sessions24h
    else {
        return .holdInsufficientEvidence
    }

    guard active > 0,
          sessions > 0,
          (0...active).contains(uniqueCrash),
          crashEvents >= 0
    else {
        return .holdInsufficientEvidence
    }

    let affectedRatio = Double(uniqueCrash) / Double(active)
    let crashesPerSession = Double(crashEvents) / Double(sessions)

    // Team policy in RC-14, NOT official Apple thresholds.
    if affectedRatio >= 0.02 ||
       crashesPerSession >= 0.01 {
        return .block
    }

    switch goal {
    case .startPhasedRelease:
        // Accepted TestFlight sample + Apple review approval.
        guard !e.measuredOnProduction, active >= 300 else {
            return .holdInsufficientEvidence
        }
        return .readyForPhasedStart

    case .keepPhasedReleaseActive:
        guard e.measuredOnProduction, active >= 600 else {
            return .holdInsufficientEvidence
        }
        return .eligibleToKeepActive
    }
}
~~~

**Tính đúng theo bài tập:** `affectedRatio` chỉ lấy unique crashed/active, còn `crashesPerSession` lấy events/sessions. Không được viết một biến `crashRate` rồi tráo mẫu số khi trình bày với Release Manager.

### Ranh giới của hàm

- Không kiểm Apple analytics opt-in/privacy thresholds/reporting delay; caller phải gắn **source và event window** đã được QA kiểm.
- Không suy `appReviewApproved` từ “đã request expedited”; phải lấy trạng thái thực.
- Mỗi test `90/90` chỉ là **fixture cụ thể**, sản phẩm thật thay bằng số record thực và hash/owner/draft preservation verification.
- Không tự kiểm archive, dSYM, signing entitlements, Store availability, session dedup hoặc offline recovery.
- Một confirmed data leak **ngoài test fixtures** phải được incident command chặn độc lập, dù dữ liệu đưa vào hàm còn ghi true.
- `eligibleToKeepActive` chỉ đề xuất **không pause**; Apple tự tiếp tục lịch phased nếu đang active, không có hành động thủ công “ramp 2%”.
- Nếu Apple App Review chưa duyệt, kết quả `hold`, không gọi binary hotfix đã có production.

## 47. XCTest: ngưỡng, thiếu evidence và một bản nháp bị mất

Ví dụ XCTest áp policy trên cùng một `HotfixEvidence` có tên trường cụ thể:

~~~swift
import XCTest

final class HotfixGateTests: XCTestCase {
    private func evidence(
        active: Int,
        crashedDevices: Int,
        crashEvents: Int,
        sessions: Int,
        production: Bool,
        draftsB: Int = 90,
        authOK: Bool? = true,
        approved: Bool? = true
    ) -> HotfixEvidence {
        HotfixEvidence(
            activeDevices24h: active,
            uniqueCrashDevices24h: crashedDevices,
            crashEvents24h: crashEvents,
            sessions24h: sessions,
            oldToHotfixDraftsRetained: 90,
            badToHotfixDraftsRetained: draftsB,
            noCrossAccountLeak: authOK,
            noDuplicateServerEffect: true,
            scanFallbackPassed: true,
            signingAndIdentityPassed: true,
            artifactProvenancePassed: true,
            supportPlanReady: true,
            appReviewApproved: approved,
            measuredOnProduction: production
        )
    }

    func testTestFlightCanSupportPhasedStartProposal() {
        let e = evidence(
            active: 350, crashedDevices: 4,
            crashEvents: 5, sessions: 900,
            production: false
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .startPhasedRelease),
            .readyForPhasedStart
        )
    }

    func testTestFlightCannotReplaceProduction24hSample() {
        let e = evidence(
            active: 350, crashedDevices: 4,
            crashEvents: 5, sessions: 900,
            production: false
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .holdInsufficientEvidence
        )
    }

    func testProductionDayOneEligibleToStayActive() {
        let e = evidence(
            active: 650, crashedDevices: 6,
            crashEvents: 8, sessions: 1950,
            production: true
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .eligibleToKeepActive
        )
    }

    func testOneMissingDraftBlocksRegardlessOfCrashes() {
        let e = evidence(
            active: 650, crashedDevices: 0,
            crashEvents: 0, sessions: 1950,
            production: true, draftsB: 89
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .block
        )
    }

    func testCrossAccountLeakBlocks() {
        let e = evidence(
            active: 650, crashedDevices: 0,
            crashEvents: 0, sessions: 1950,
            production: true, authOK: false
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .block
        )
    }

    func testAppReviewRequestIsNotApproval() {
        let e = evidence(
            active: 350, crashedDevices: 4,
            crashEvents: 5, sessions: 900,
            production: false, approved: false
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .startPhasedRelease),
            .holdInsufficientEvidence
        )
    }

    func testBadBuildCrashesExceedPolicyLimits() {
        let e = evidence(
            active: 560, crashedDevices: 56,
            crashEvents: 84, sessions: 1400,
            production: true
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .block
        )
    }

    func testTooFewProductionDevicesIsNotPass() {
        let e = evidence(
            active: 30, crashedDevices: 0,
            crashEvents: 0, sessions: 90,
            production: true
        )
        XCTAssertEqual(
            assessHotfix(e, goal: .keepPhasedReleaseActive),
            .holdInsufficientEvidence
        )
    }
}
~~~

**Không chạy XCTest/Xcode trong bước soạn bài**. Unit test thuần logic chỉ chứng minh hàm quyết định dự kiến với **dữ liệu giả định**, chưa chứng minh H đã cài được từ App Store, crash reports đã được symbolicate hay offline drafts của người dùng thật được bảo toàn.

### Thí nghiệm khác cần có ở project thật

- Source A/B/H ở đúng commits và dSYM UUIDs; CI signed archive với provenance.
- In-place update hai nguồn A→H, B→H có 90 drafts thật trong fixture test và attachments.
- Server replay opId lost-ACK có **một** commit.
- Cold start offline scan nil, background reactivation, Keychain data protection.
- Đồng nhất analytics window/source/consent, report ingest delays.
- Xcode Organizer crash groups cho B và H, không dùng event count làm unique devices.
- Manual App Store download trong phased release và Store availability theo vùng/Apple Account.

## 48. Mẫu Incident Decision Record và release-state audit

Một bản ghi YAML **minh họa trong bài học**, không tạo tệp riêng:

~~~yaml
incident_id: "IOS-REL-14"
severity: "P1"
opened_at: "2026-12-12T09:05:00+07:00"
status: "PHASED_H_DAY2_MONITORING"
app:
  bundle_id: "com.example.field"
  previous_good: "6.3.9/63911"
  bad: "6.4.0/64012"
  hotfix: "6.4.1/64105"
bad_phased:
  provider_state: "PAUSED"
  pause_requested_at: "2026-12-12T09:12:00+07:00"
  pause_observed_at: "2026-12-12T09:18:00+07:00"
  auto_eligible: 60000
  auto_assigned_day1: 600
  auto_installed: 440
  manual_installed_outside_assigned: 260
  total_installed: 700
  active_telemetry: 560
  unique_crash_devices: 56
  crash_events: 84
  sessions: 1400
mitigation:
  scan_flag_revision: 4
  installed_scope: 700
  reachable: 500
  applied_acks: 420
  reachable_no_ack: 80
  not_reachable: 200
hotfix:
  reviewed_source_sha: "bc91ed4"
  archive_sha256: "<verify-from-real-build>"
  dSYM_ref: "<secure-symbol-store-reference>"
  testflight_active_24h: 350
  testflight_unique_crashed: 4
  app_review_submitted_at: "2026-12-13T17:00:00+07:00"
  expedite_requested_at: "2026-12-13T17:10:00+07:00"
  review_approved_at: "2026-12-14T08:00:00+07:00"
  phased_started_at: "2026-12-14T09:00:00+07:00"
  phased_current_day: 2
  phased_auto_percent: 2
  production_day1_active: 650
  production_day1_unique_crash_devices: 6
  production_day1_crash_events: 8
  production_day1_sessions: 1950
data_safety:
  a_to_h_drafts_retained: "90/90 (independent fixture)"
  b_to_h_drafts_retained: "90/90 (independent fixture)"
  b_to_h_logical_op: 1
  b_to_h_http_mutating_attempts: 2
  b_to_h_server_effects: 1
  server_ticket_42_revision_after_sync: 13
support:
  tickets_total: 120
  tickets_resolved: "NOT_PROVIDED"
  offline_bad_users_followup: "OPEN_WITH_OWNER"
release:
  hotfix_day7_100_percent: "NOT_REACHED"
  all_users_recovered: false
  app_review_expedite_guaranteed: false
approvals:
  incident_commander: "<role-or-audit-id>"
  release_manager: "<role-or-audit-id>"
  qa_data_security: "<role-or-audit-id>"
~~~

Không có SHA-256 thực tế trong fixture, nên placeholder phải được **giữ nguyên như chưa xác minh** thay vì bịa hash. `review_approved_at` là dữ kiện kịch bản, **không** suy mọi expedite request được chấp nhận.

### Release state là chuỗi, không phải một Boolean

~~~mermaid
stateDiagram-v2
    [*] --> IncidentDetected
    IncidentDetected --> BadPhasedPaused
    BadPhasedPaused --> ContainmentAndSupport
    ContainmentAndSupport --> HotfixTestFlight
    HotfixTestFlight --> AppReviewSubmitted
    AppReviewSubmitted --> AppReviewApproved
    AppReviewApproved --> HotfixDay1
    HotfixDay1 --> HotfixDay2
    HotfixDay1 --> HotfixPaused
    HotfixDay2 --> HotfixPaused
    HotfixDay2 --> Monitoring
    Monitoring --> FollowUp
    FollowUp --> Resolved: data/support/rollout closure evidenced
~~~

**Cảnh báo:** sơ đồ này là happy path + nhánh pause, không quy định Apple review luôn approved; trong thực tế có review rejection, metadata correction, version resubmission và alternate branch cần runbook.

## 49. Dashboard khi điều phối hotfix: ba loại “tiến độ”

| Panel | Chỉ số/cột bắt buộc | Vì sao cần |
|---|---|---|
| **App Store State** | A/B/H, marketing/build, phased day, `ACTIVE/PAUSED`, automatic %, manual availability, regions | Không tráo trạng thái phasing với installed |
| **Health & Data** | Active devices, unique crashed, events, sessions, event/source/window, opId receipts, authz403, drafts | Thấy crash và data errors theo đúng mẫu số |
| **Mitigation & Support** | Config applied ACK by reachable/installed, B offline, ticket types/open/resolved, contact owner | Không đóng case khi user còn bị ảnh hưởng |

### Bốn hàng số liệu minh họa có thể hiển thị

~~~text
WINDOW                  DATASET         ACTIVE  UNIQUE CRASH  EVENTS  SESSIONS
10/12 09 - 11/12 09    A / App Store    2400      12          20      8000
11/12 09 - 12/12 09    B / App Store     560      56          84      1400
12/12 16 - 13/12 16    H / TestFlight    350       4           5       900
14/12 09 - 15/12 09    H / App Store     650       6           8      1950
~~~

Bảng này **không phải time series liên tục trên cùng một tập thiết bị**: release, channel, population và consent/feature exposure khác nhau. Dashboard thực tế phải cho lọc iOS version, device tier, Apple Account region phù hợp, device memory class, app build, event time và data source. Không cộng 560+650 rồi nói “1.210 users trong cùng cohort”.

## 50. Checklist Release Manager — tạm dừng và phát bản mới trên App Store

### Chuẩn bị trước khi có sự cố

- [ ] Có danh sách chính xác **app record, bundle ID, Team, App Store Connect roles, owner** và kênh phân phối.
- [ ] Có playbook tìm **Phased Release for Automatic Updates** trên app/version phù hợp; biết cách Pause/Resume và ghi observed state.
- [ ] Đã ghi lịch Apple ngày1–7 là **1/2/5/10/20/50/100%**, **chỉ automatic updates**; manual App Store update vẫn có thể.
- [ ] Có kiểm soát **tổng ngân sách pause 30 ngày** cho một version, không reset qua các lần pause.
- [ ] Có policy về **Remove from Sale** do Incident Commander/Product/Legal duyệt, không dùng như thao tác rollback mặc định.
- [ ] Không hứa Apple có thể revert về previous App Store version; quy trình sửa là **new version + new reviewed build**.
- [ ] Lưu source SHA, Xcode/Swift/iOS SDK, workspace/shared scheme, `.xcarchive`, dSYM, signing entitlements và artifact checksum theo ACL.
- [ ] Dùng Keychain/profiles và App Store Connect API keys đúng quyền cho trusted release CI; không cấp credentials cho untrusted pull request.
- [ ] Có bảng rollout **assigned / auto-installed / manual-installed / installed total / active** theo **phạm vi đo riêng**.
- [ ] Có người có quyền App Store Connect phù hợp và một owner cho quyết định **Pause/Resume/Release**.
- [ ] Đã diễn tập app hết mạng, crash trước remote config, nền/background và hỗ trợ user không mở được app.
- [ ] Có hỗ trợ từ iOS, Backend, Data, Security, QA, SRE/Analytics và Support ngoài giờ.

### Trong lúc xử lý phiên bản B có lỗi

- [ ] Kiểm **đúng bundle ID, marketing version/build, App Store state và timezone** trước khi Pause.
- [ ] Thu first actionable crash/hang, sample và các tình huống P0 data/authz theo incident command.
- [ ] Với P0 hoặc P1 theo policy, **yêu cầu Pause** và xác nhận lại `PAUSED`; lưu hai timestamps.
- [ ] Ghi rõ manual App Store download **không bị chặn bởi Pause**; nếu cần biện pháp mạnh hơn phải đánh giá Remove from Sale và hậu quả.
- [ ] Nhớ máy đã cài B vẫn có B; thông báo hỗ trợ + kill switch + hotfix là workstreams riêng.
- [ ] Kiểm những người mua/đã tải từ trước, vùng/Apple Account availability, subscription/IAP impacts khi cân nhắc Remove from Sale.
- [ ] Không dùng App Store pause để tuyên đã dừng TestFlight, MDM/enterprise hoặc kênh thay thế.
- [ ] Đảm bảo `PENDING` drafts/outbox không bị xóa, backend authz/ledger không nới lỏng.
- [ ] Cập nhật incident status page và support script theo **state thực**, không theo kỳ vọng.
- [ ] Không gửi crash logs chứa token, dữ liệu phiếu, ảnh hoặc Apple Account nhạy cảm vào public chat.

### Trước khi nộp H

- [ ] Root cause B có reproducer (cachedScanIndex nil), fix H được code review, không chỉ catch-and-ignore.
- [ ] New App Store marketing version, build string hợp lệ; bundle ID, Team/entitlements và archive/dSYM đúng.
- [ ] In-place A→H và B→H đều PASS với offline pending records, attachments, sessions và owner scope.
- [ ] Crash/scan, low storage, process death, camera/Vision permission, iPhone/iPad, accessibility và networking đã được QA.
- [ ] Backend idempotency retry lost-ACK tạo **một** effect, 403 đúng khi account B truy cập ticket A.
- [ ] TestFlight group phù hợp, beta review khi áp dụng, phản hồi/test report; không nhầm beta với App Review production.
- [ ] Review Notes có cách tái hiện lỗi, mô tả phạm vi và demo credentials an toàn nếu cần.
- [ ] **Submit App Review trước khi request expedite**; request chỉ cho trường hợp thực sự cấp thiết.
- [ ] Không hứa review được chấp nhận hay hoàn tất vào thời điểm cụ thể.
- [ ] Khi Apple Approved, phải kiểm **release action/availability** thực, không lấy `APPROVED` thay `PUBLISHED`.
- [ ] Phased H có QA/incident owner biết rằng Apple tự tiến 1→2→5... nếu không Pause.

### Sau khi H có thể tải

- [ ] Theo dõi cả **custom unique crash/device rate** và **crash events/sessions**, cùng source, window và opt-in.
- [ ] Không cộng H TestFlight users với H production users để tạo unique totals.
- [ ] Có stop rules độc lập cho lost drafts, authz leak, duplicate server mutation.
- [ ] Check App Store day1/day2 provider state; “đủ điều kiện tiếp tục” khác **đã hoàn tất 100%**.
- [ ] Giao Support thông tin về manual App Store update và availability của phiên bản thực tế.
- [ ] Trường hợp B offline/user không nhìn thấy H phải có owner/ticket escalation và data safety guidance.
- [ ] Sau review/rollout có postmortem, regression action items, owner và ngày đánh giá lại.

## 51. Checklist kỹ thuật iOS và Backend — giữ tính toàn vẹn qua hotfix

### iOS native, data và background

- [ ] Cold start từ **B đang có cache nil** tái hiện crash và H không crash; có unit/UI regression test.
- [ ] Biết vị trí lấy config trong app lifecycle; crash trước fetch có binary fallback, không chỉ server flag.
- [ ] Core Data/SwiftData/SQLite schema, lightweight/manual migrations hoặc explicit migration plan được test trên dữ liệu seeded.
- [ ] Bản nháp, attachments, thumbnails, file URLs/bookmarks và file protection không bị mất do update.
- [ ] Keychain Accessibility/Access Groups, App Groups, extension entitlements và session state giữ đúng.
- [ ] Background tasks/silent pushes không được giả luôn chạy ngay; durable local outbox phục hồi sau process death.
- [ ] Swift Concurrency cancellation không tự xóa pending operation hoặc làm queue worker chạy trùng.
- [ ] Sau B→H, token account A logout được gỡ khỏi B, không render A cache cho user B.
- [ ] Xử lý server 401/403/409, conflict revisions và expired auth không đổi PENDING thành SYNCED.
- [ ] Không hardcode forced update screen khiến user không thể đọc/xuất pending drafts mà không có hỗ trợ.
- [ ] Scan/camera/Vision/media permissions và denied/restricted paths có UI fallback an toàn.
- [ ] iPhone/iPad orientation, multitasking, Text Size/VoiceOver, dark mode và Dynamic Type được thử.
- [ ] Low-RAM/jetsam, low storage, offline reconnect, app bị kill giữa DB commit và HTTP response đã test.
- [ ] App Store extension/notification/deep-link paths vẫn hoạt động theo package/entitlement được phát thật.

### Backend/remote flags

- [ ] Feature flags chỉ điều khiển UI/behavior đã có trong binary, **không** bypass backend authz.
- [ ] Flag có review/audit, target version, TTL/cache policy và safe default được test offline.
- [ ] Đếm `issued/fetched/applied/ACK` theo đúng reachable/installed; không tính client chưa telemetry là đã an toàn.
- [ ] Mutating operations có stable `(accountId, opId, bodyHash)`, expectedRevision và receipt ledger.
- [ ] Retry lost ACK không tạo rev14 nếu attempt1 đã tạo rev13; body/opId mismatch bị xử lý rõ.
- [ ] Backend có typed error/retry/backoff khi tạm read-only, giữ pending outbox.
- [ ] Khi re-enable writes có rate-limit/queue-replay safeguards; không double-submit hàng loạt.
- [ ] Backend phục vụ A/B/H cùng lúc trong supported window hoặc có version gate có giải pháp cho B offline.
- [ ] Không ghi raw tokens, bản nháp, ảnh, tọa độ định danh nhạy cảm vào client analytics.
- [ ] Cross-account GET/update luôn được server authz, không phụ thuộc client feature flags.
- [ ] Data recovery/forensics nếu có lost draft được quản lý riêng, không bị đóng chỉ vì crash fix.

### QA/observability

- [ ] Giữ Xcode archives/dSYM tương ứng từng `CFBundleVersion`, source SHA và symbol UUID.
- [ ] Kiểm crash, hangs/jetsam/watchdog theo đúng loại và nguồn, không chỉ Crashes Organizer.
- [ ] Apple Analytics opt-in/aggregation/lag được ghi, không lấy sample suppression làm zero errors.
- [ ] Event time/ingest time/timezone và repeated crash events được deduplicate đúng định nghĩa metric.
- [ ] TestFlight và App Store production có hai nguồn; không cộng nếu không có cohort join.
- [ ] Mỗi hard gate có `PASS/FAIL/NOT_RUN/INSUFFICIENT_EVIDENCE` cùng `testRunId`.
- [ ] `RAMP_PROPOSED` không thay Apple phased schedule; nhóm chủ động **Pause** nếu dữ liệu fail/missing.
- [ ] Có cảnh báo P0 data/privacy độc lập crash ratio.
- [ ] Không tuyên release 100% khi App Store mới ngày 2 (2% auto), hoặc khi manual downloads tăng.

## 52. Checklist Support/Customer Operations — không làm mất dữ liệu người dùng

### Triage và thu dữ liệu tối thiểu

- [ ] Hỏi iOS/app version/build, iPhone/iPad, App Store/TestFlight/MDM source, triệu chứng và trạng thái mạng.
- [ ] Phân loại scan crash, nháp pending, login delay, other; mỗi ticket có owner/severity.
- [ ] Không yêu cầu OTP, Apple Account password, access token, certificate/private key hoặc raw Keychain.
- [ ] Không yêu cầu user gửi ảnh tài liệu/phiếu nhạy cảm khi có thể thay bằng redacted diagnostics.
- [ ] Không xem ticket count là unique affected users hoặc crash affected devices.
- [ ] Có cách hỗ trợ ngoài app nếu người dùng crash trước khi mở status banner.
- [ ] Escalate P0 nếu có confirmed data loss/account isolation leak, không chờ crash rate tăng.

### Khi bản B đang PAUSED

- [ ] Giải thích pause **chỉ giảm auto update**, không khóa manual download và không downgrade B đã cài.
- [ ] Nếu vẫn thấy bản B trên App Store, không nói “Apple đã gỡ bản này”.
- [ ] Khuyên tránh scan nâng cao **chỉ khi workaround được QA xác minh**.
- [ ] Với bản nháp chưa sync, không uninstall hoặc clear app storage theo hướng dẫn mặc định.
- [ ] Không hứa một bản nháp local đã được server ACK khi chưa có receipt.
- [ ] Người không mở app được cần được hướng dẫn giữ dữ liệu, dùng kênh hỗ trợ chính thức.
- [ ] Người đang offline cần lộ trình kết nối/IT assistance; không giả push/background task bảo đảm chạy.
- [ ] Không phát IPA ký không rõ qua nhóm chat để “sửa khẩn”.
- [ ] Cập nhật user-facing message khi có App Review submission/approval/Store release **thực**.

### Khi H đã có trên App Store

- [ ] Dùng đúng version `6.4.1/64105` trong **fixture**, thay bằng version thật khi vận hành.
- [ ] Thông báo manual update từ trang App Store chính thức có thể tải nếu eligible, dù không auto-assigned day1.
- [ ] Nếu chưa thấy bản H, kiểm Apple Account vùng, OS compatibility, network/Store và App Store status.
- [ ] Trước khi nâng cấp, hướng dẫn lưu transaction local đã được app hỗ trợ và tránh xóa dữ liệu.
- [ ] Sau khi H cài, kiểm lại draft/outbox, không chỉ xem app mở được.
- [ ] Case vẫn crash/không thấy phiếu phải tiếp tục có owner, version/build mới và hướng điều tra.
- [ ] Không hứa mọi thiết bị đều đã cài H khi phased ngày 7/100% automatic.
- [ ] Ticket chỉ `RESOLVED` theo tiêu chí xác nhận phục hồi/owner review, không phải vì email được gửi.
- [ ] Có kế hoạch chăm sóc các B installed offline/thiết bị không còn được OS mới hỗ trợ.
- [ ] Khi báo cáo công khai, Security/Privacy review nội dung có thể gợi lộ identity/phiếu.

## 53. Các phản mẫu tạo sự cố thứ hai khi sửa nhanh trên iOS

| Phản mẫu | Tại sao sai | Thay bằng |
|---|---|---|
| “Pause phased = cấm tất cả tải B” | Manual download vẫn được khi B còn available | Theo dõi cả manual path, cân nhắc biện pháp phù hợp |
| “Ngày1 1% = đúng 1% đã cài” | Auto assignment khác install thực | Tách eligible/assigned/installed |
| “700 installed >600 assigned tức Apple làm sai” | Có 260 manual ngoài assigned | Phân loại install source |
| “Pause 10 ngày hai lần có thêm 30 ngày” | Pause tối đa **30 ngày tổng** | Theo dõi cumulative budget |
| “Resume bắt đầu ngày1” | Resume từ phase đang dở | Dùng App Store Connect state |
| “Pause tự hạ bản B về A” | Không downgrade installed | Mitigation + H new version |
| “Remove from sale là rollback vô hại” | Ảnh hưởng new users/availability và phased process | Product/Legal/Support approval |
| “Remove App From Sale = xoá app trên máy” | Installed app vẫn còn | Mô tả rõ ranh giới |
| “Có thể chọn lại A6.3.9 đã live” | Apple không hỗ trợ revert previous App Store version | Tạo H6.4.1 mới |
| “Build string = Android versionCode” | Platform version fields/rules khác | ShortVersionString vs BundleVersion |
| “TestFlight approved = App Store approved” | Beta khác production review | Submit App Review riêng |
| “90 ngày TestFlight là thời hạn Apple sửa lỗi” | Beta availability không là review SLA | QA timeline/communication thực |
| “Xin expedite trước khi submit review” | Sai thứ tự Apple | Submit hoàn chỉnh rồi request |
| “Expedite request chắc duyệt trong 2h” | Apple không bảo đảm | Status updates trung thực |
| “H source fix rồi có thể bypass App Review” | Distribution/policy vẫn cần | Review/approval/availability |
| “Archive đúng tên đủ symbolicate” | Cần dSYM/executable đúng UUID | Giữ archive/dSYM mỗi build |
| “No crash trong Organizer nghĩa app ổn” | Opt-in/lag/jetsam missing | Multiple sources/coverage |
| “App Store Crash Rate = crashed devices/active” | Apple dùng crash events/sessions | Tách metrics |
| “B10% unique = Apple crash rate10%” | Custom vs Apple ratio khác | Nhãn+nguồn+mẫu số |
| “H0,410% thấp hơn B6% chứng minh fix giảm chính xác...” | Cohort/source/time khác, confounders | Descriptive results + controlled QA |
| “Không có analytics tức zero errors” | Opt-in/privacy threshold/delay | INSUFFICIENT_EVIDENCE |
| “420 ACK là 420 user hết crash” | ACK không chứng minh journey | Observe task completion/crash separately |
| “Flag đã phát tới tất cả B700” | 200 unreachable +80 no ACK | Coverage plan + H |
| “Crash-before-fetch vẫn sửa bằng flag mới từ server” | Code không chạy tới điểm fetch | Binary hotfix/safe embedded fallback |
| “Client flag có thể bỏ server authz” | API vẫn gọi được trực tiếp | Server permission checks |
| “Server tắt endpoint thì xóa outbox cho sạch” | Mất lệnh chưa ACK | Retain opId/typed retry |
| “Thất lạc ACK = server chưa commit” | Outcome unknown, có thể commit | Idempotent receipt reconciliation |
| “Tạo opId mới khi retry” | Duplicate effect | Stable idempotency key |
| “A→H PASS là đủ, không cần B→H” | B có state riêng | Test cả hai sources |
| “Update test là uninstall rồi reinstall” | Uninstall có thể xóa app data | In-place update |
| “Đổi bundle ID để né crash” | App khác/sandbox khác | Same ID + repair |
| “H xóa SQLite store để hết lỗi” | Data loss | Schema-safe migration |
| “Đổi Keychain access group không cần QA” | Mất token/key access | Entitlement continuity tests |
| “Tất cả bản H đã cài khi phase100%” | Percent chỉ automatic schedule | Actual installed telemetry |
| “Có nút ramp2% thủ công mỗi ngày” | Apple phased auto-advances | Pause/resume/observe state |
| “Support thông báo App Store released ngay khi PR merged” | Review/availability riêng | Verify provider state |
| “Nhờ user gửi OTP hay ảnh phiếu để debug” | Privacy/security risk | Redacted minimal diagnostics |
| “Clear cache luôn an toàn” | Offline attachments/state có thể ở cache | Storage-aware QA before advice |
| “Không cần hỗ trợ B offline vì H đã ra” | Chưa nhận update, vẫn chịu lỗi | Follow-up owner/IT assistance |
| “Bị App Store Review từ chối vẫn tuyên APPROVED” | Reporting false | Review feedback & resubmit |
| “Đóng incident khi H ngày2 pass metric” | B offline/support tickets còn | Closure gates + postmortem |

**Cốt lõi:** một thao tác nhìn giống “nhanh hơn” nhưng làm mất dữ liệu, giảm bảo mật hoặc nói sai trạng thái Apple có thể gây thiệt hại lớn hơn lỗi crash ban đầu.

## 54. Tài liệu nguồn chính thức và đối chiếu theo thời điểm

Đây là các đường dẫn cho **Apple iOS/App Store** và tài liệu reliability/security để tra cứu. Nhiều policy/UI thay đổi theo thời gian; trước incident thực, đọc **trang hiện tại** và kiểm tài khoản/OS thực tế. Bài viết được đối chiếu về những điểm quan trọng tính đến **15/12/2026**; toàn bộ RC-14, số liệu, ngưỡng và source SHA là **mô phỏng**, không phải Apple metrics thật.

### Apple App Store Connect, phased release và review

- [Apple — Release a version update in phases](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases): lịch 1/2/5/10/20/50/100%, chỉ automatic updates, manual downloads, cumulative pause 30 days và remove-from-sale caveat.
- [Apple — PhasedReleaseState (API)](https://developer.apple.com/documentation/appstoreconnectapi/phasedreleasestate): `INACTIVE`, `ACTIVE`, `PAUSED`, `COMPLETE` và mục đích.
- [Apple — Manage availability for your app on the App Store](https://developer.apple.com/help/app-store-connect/manage-your-apps-availability/manage-availability-for-your-app-on-the-app-store): Remove from Sale/regions, previous users, 24h visibility caveat.
- [Apple — Create a new version](https://developer.apple.com/help/app-store-connect/update-your-app/create-a-new-version/): không revert về previous App Store version; tạo version mới.
- [Apple — Upload builds](https://developer.apple.com/help/app-store-connect/manage-builds/upload-builds): Bundle ID, marketing version, build string, Xcode/Transporter upload.
- [Apple — Request an expedited review](https://developer.apple.com/help/app-review/after-submitting-for-review/request-expedited-review): submit review trước, trường hợp critical bug, request không bảo đảm approval/ETA.
- [Apple — App Review Guidelines](https://developer.apple.com/app-store/review/guidelines/): tiêu chuẩn nội dung, chức năng, phân phối và bảo mật.
- [Apple — TestFlight overview](https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/): 90-day builds, internal/external testers và beta review.

### Apple Analytics, crash reports, data và SDK

- [Apple — App Analytics Crash rate](https://developer.apple.com/app-store-connect/analytics/): **average crashes per session** trong selected period.
- [Apple — Metric definitions](https://developer.apple.com/help/app-store-connect-analytics/reference/metrics-definitions): sessions, active devices, installs, crashes và opt-in caveats.
- [Apple — App Crashes Analytics Reports](https://developer.apple.com/documentation/analytics-reports/app-crashes): unique devices/events, privacy thresholds, daily report completeness.
- [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs): Xcode Organizer, jetsam/watchdog caveats, TestFlight reports.
- [Apple — Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): dSYM và giữ archives theo build.
- [Apple — MetricKit](https://developer.apple.com/documentation/metrickit): 24h metrics/diagnostic reports, API/version variations.
- [Apple — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): best-effort execution và scheduling.
- [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata): data model và migration considerations.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata): persistent store, migrations, integrity.
- [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services): keychain storage/access groups và lifecycle.

### Incident response, secure mobile development

- [Google SRE Workbook — Incident response](https://sre.google/workbook/incident-response/): triage, command, response roles và comms.
- [Google SRE Workbook — Canarying releases](https://sre.google/workbook/canarying-releases/): progressive rollout, guardrails, sample and stop rules.
- [Google SRE Workbook — Postmortem culture](https://sre.google/workbook/postmortem-culture/): RCA và action owner.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile storage, authentication, crypto và privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): testing thực tế cho app security.

### Bảy câu hỏi đóng trước một hotfix

1. **Đã xác nhận version/build/bundle ID và App Store Connect state thực**, không chỉ hearsay?
2. **Pause** có được hiểu đúng là giảm automatic updates trong khi **manual downloads vẫn khả dụng**?
3. H **có source fix**, đúng signing/entitlements, App Review approved và có availability thực chưa?
4. TestFlight QA, iPhone/iPad production-style tests, **A→H và B→H** data/Keychain checks đủ chưa?
5. Crash events/sessions, unique affected devices, active devices và opt-in/lag có **mẫu số riêng**?
6. `opId/receipt`, support ticket status và B offline users có người xử lý, không bị đóng giả?
7. Đã ghi rõ **H phased day nào**, phần trăm cập nhật tự động nào, và số máy đã cài thực sự được quan sát thế nào?

## 55. Kết luận

**Lập kế hoạch sửa nhanh phiên bản iOS gặp lỗi là một quy trình kiểm soát tác động lên người dùng, không phải chỉ phát lại IPA hoặc bấm Pause.** Đội phát hành cần biết trạng thái App Store, thiết bị, remote config, dữ liệu và support **đang khác nhau ở đâu**.

Mười nguyên tắc quan trọng:

1. **Apple phased release áp vào automatic updates** theo lịch 7 ngày **1/2/5/10/20/50/100%**; manual downloads vẫn có thể diễn ra.
2. **Pause có tổng 30 ngày cho một version**, không tự downgrade và không đảm bảo mọi manual update bị dừng.
3. **Remove from Sale không phải rollback thường dùng**; phải đánh giá tác động store, re-download, users và phased state.
4. **Bản App Store đã live không revert trực tiếp về binary cũ**; hotfix là new version/build, review và phát hành mới.
5. **Expedited App Review là yêu cầu sau khi submit**, không có bảo đảm kết quả hoặc thời gian.
6. **TestFlight khác App Store Production**, và dSYM/archive phải đúng build để debug crash.
7. **Apple crash rate là crashes/sessions**, không đồng nhất với unique affected/active devices; nguồn dữ liệu còn có opt-in/reporting lag.
8. **Remote flag không cứu máy offline hoặc crash-before-fetch**; backend vẫn phải giữ authz, receipt/idempotency.
9. **Bảo vệ offline drafts, attachments, accountScope, Keychain và DB khi nâng**, không dùng uninstall/destructive reset làm workaround.
10. **Đủ điều kiện giữ phased active không bằng mọi user đã phục hồi**; phasing tiến tự động, Support phải tiếp tục với người đã cài B.

Trong **fixture RC-14**, B6.4.0 có **700 máy đã cài** dù ngày đầu chỉ **600 được chọn automatic update** vì còn **260 manual downloads**. Quan sát B cho hai metric khác nhau: **56/560=10%** thiết bị active có crash, và **84/1.400=6%** crash events/session. Sau khi pause phased B, flag revision4 mới có **420 ACK** trên **500 reachable /700 installed**. H6.4.1 giữ **90/90 offline drafts** trên từng đường A→H và B→H, chỉ có **một server effect từ hai HTTP mutating attempts**. H vào App Store phased day1 có **6/650≈0,923%** unique affected và **8/1.950≈0,410%** crashes/session; tới T23, **H đang day2 2% automatic**, B vẫn PAUSED, **không hề có 100% rollout hay chứng cứ đã xử lý hết 120 support tickets**.

**Một bản sửa iOS chỉ có thể gọi là thành công khi người dùng có đường cập nhật hợp lệ, lỗi và dữ liệu đã được kiểm trên đúng cohort, thông tin hỗ trợ trung thực và các nhóm chưa thể cập nhật vẫn có người chịu trách nhiệm.**







