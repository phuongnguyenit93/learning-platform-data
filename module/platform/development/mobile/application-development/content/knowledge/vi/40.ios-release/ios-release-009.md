# Quản lý thời điểm phát hành và cơ chế triển khai theo giai đoạn khi phù hợp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **hoàn tất build, upload, App Review, được chấp thuận, bắt đầu phát hành, xuất hiện tại cửa hàng, được tải và được mở trên thiết bị**; không dùng một thời điểm làm đại diện cho tất cả.
2. Lựa chọn có lý do giữa **phát hành thủ công sau phê duyệt, phát hành tự động sau phê duyệt, lựa chọn ngày không sớm hơn khi giao diện/quy trình hiện hành hỗ trợ** và kế hoạch phối hợp công bố thông tin.
3. Giải thích phạm vi của **phased release cho bản cập nhật iOS**, đặc biệt với **automatic updates**, người dùng chủ động vào App Store tải/cập nhật và tính bất khả thi của việc bảo đảm tất cả thiết bị đều chưa nhận phiên bản mới.
4. Nhận diện đúng các giới hạn của **tạm dừng, tiếp tục hoặc kết thúc triển khai theo giai đoạn**; kiểm chính sách Apple đang áp dụng thay vì coi lịch phần trăm hoặc thời hạn tạm dừng là một hợp đồng cố định.
5. Thiết kế **release calendar** có mốc UTC, múi giờ địa phương, ngày công bố, khoảng thời gian App Review bất định, ngày nghỉ, thay đổi giờ mùa hè và người duyệt.
6. Xây **release readiness dossier** gồm Bundle ID, App Store Connect app record, marketing/build version, signing, entitlements, privacy/compliance, backend/API compatibility, TestFlight, artifact hash và test evidence.
7. Phân biệt **TestFlight internal/external testing** với phân phối production qua App Store; beta coverage không thay tỷ lệ người dùng nhận update và không là phê duyệt phát hành.
8. Thiết kế metric và phân tầng theo **version/build, nhóm đã cài, nhóm active, OS/device, quốc gia/vùng, đường cập nhật, feature exposure và ingestion delay** trước khi quyết định tăng tốc.
9. Tính toán **các kịch bản phơi nhiễm minh họa** và tỷ lệ crash-free, sync success, dữ liệu được giữ nguyên bằng **mẫu số đúng**; không lấy phân số tự động cập nhật làm số lượng thiết bị thật đã nâng.
10. Đặt **gates phát hành** dựa trên sự cố nghiêm trọng, crash/ANR/hang, đăng nhập, push, mua hàng, khả năng truy cập, dữ liệu ngoại tuyến, quyền và an toàn tenant, thay vì chỉ dựa rating hoặc tải xuống.
11. Phối hợp **phased release tại store** với **feature flags, remote configuration, backend kill switch** mà không giả các biện pháp này có tác dụng tức thì trên thiết bị offline.
12. Chuẩn bị **tương thích app cũ–app mới–backend**, database migration, Core Data/SwiftData/SQLite, background URLSession và pending offline operations, tránh bị buộc downgrade dữ liệu.
13. Hiểu vì sao **tạm dừng phased release không gỡ hoặc hạ cấp** những thiết bị đã cài bản mới; biết ưu tiên containment, sửa backend, tạm ngừng tính năng khi an toàn và **roll-forward hotfix**.
14. Phân biệt **tạm ngừng tự động phát bản cập nhật**, **thay đổi khả dụng theo lãnh thổ**, **gỡ app khỏi bán/tải** và **thu hồi một tính năng**, vì những thao tác này tác động khác nhau đến người dùng hiện hữu.
15. Phân công **release owner, App Store Connect operator, QA, backend, security/privacy, data owner, support và on-call**, với điểm quyết định GO/NO GO rõ ràng.
16. Thu thập phản hồi TestFlight và dữ liệu crash/hang từ các nguồn phù hợp như **Xcode Organizer, MetricKit, crash SDK, App Store Connect analytics, phản hồi hỗ trợ**, đồng thời hiểu giới hạn quyền riêng tư và độ trễ.
17. Thiết kế runbook khi App Review kéo dài, ngày hẹn bị lỡ, app chưa xuất hiện ở một vùng, crash tăng, phơi nhiễm tăng do cập nhật thủ công hoặc đã phát sai phiên bản.
18. Hoàn thành **64 ca kiểm thử** và **16 tiêu chí nghiệm thu**, phân tích tình huống mô phỏng và bài tập độc lập để đưa ra quyết định có thể kiểm toán trước, trong và sau phát hành.

Bài thuộc chương **Phát hành iOS** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá đa nền tảng khi phù hợp. Trọng tâm là **kiểm soát thời điểm và phạm vi triển khai iOS trên App Store**, không chỉ cách chọn một nút trên giao diện App Store Connect (ASC).

> **Nguyên tắc cốt lõi:** *App đã được phê duyệt không đồng nghĩa đã có mặt trên mọi cửa hàng; đã có mặt trên cửa hàng không đồng nghĩa tất cả người dùng đã cài. Phased release hạn chế một luồng automatic update, không phải công tắc rollback thiết bị. Quyết định mở rộng phải dựa trên chất lượng và dữ liệu thật của đúng build.*

**Phạm vi và độ tin cậy:** các tùy chọn, tỷ lệ/ngày của phased release, tên trạng thái ASC, giới hạn tạm dừng và thời gian xử lý của Apple có thể thay đổi theo thời điểm/loại app. Bài dùng các nguyên tắc phân phối thông dụng và **yêu cầu xác minh lại tài liệu chính thức khi phát hành thật**; không khẳng định đã kiểm trạng thái App Store Connect thời gian thực. Mọi tên tổ chức, bundles, app records, telemetry, lịch và số test phía dưới đều **synthetic**, được xây riêng để minh họa bài học.

## 1. Tình huống xuyên suốt: FieldInspection iOS chuẩn bị bản 3.2.0

### 1.1. Sản phẩm và rủi ro

**FieldInspection iOS** cho phép kiểm tra hiện trường, chụp ảnh, lưu biên bản offline, đồng bộ qua backend và nhận thông báo. Đội vừa bổ sung nén ảnh và đồng bộ nền trong **3.2.0**, định công bố vào một thời điểm do bộ phận kinh doanh chọn. Tuy nhiên, người dùng có thể offline nhiều ngày, backend triển khai độc lập, App Review không có thời gian chấp thuận bảo đảm và bản mới có khả năng gây crash hoặc mất ảnh gốc pending nếu migration/cleanup sai.

Ba nhóm cần phối hợp:

- **Store/marketing:** App Review, chọn thời điểm, khai báo availability từng lãnh thổ, phased automatic updates, lịch công bố.
- **Kỹ thuật/QA:** binary đã ký, schema/API compatibility, startup/crash/hang, background sync, entitlement/authentication.
- **Vận hành/dữ liệu:** theo dõi đúng build, phát hiện mất dữ liệu/quyền sai, dừng mở rộng và sửa cho thiết bị đã nâng.

### 1.2. Bộ dữ liệu tình huống giả lập

| Thuộc tính | Giá trị synthetic | Ý nghĩa |
| --- | --- | --- |
| Run ID | `ios-release-window-320` | Dữ liệu học tập độc lập |
| iOS Bundle ID | `com.example.fieldinspection` | Không phải Bundle ID được đăng ký thật |
| ASC app record | `asc-fieldinspection-prod` | Mã giả định |
| Apple Team | `TEAMFIA123` | Tên giả định, không là Team ID hợp lệ đã xác minh |
| Phiên bản đang production | `3.1.4`, build `790` | Baseline app |
| Candidate | `3.2.0`, build `812` | Update cần quản thời điểm |
| Hotfix giả định nếu cần | `3.2.1`, build `813` | Chưa có artifact/approval |
| Local schema cũ/mới | `14 → 15` | Migration cần test |
| Tập app đang hoạt động | **20.000** tài khoản synthetic | Không phải eligible auto-update |
| Nhóm auto-update planning | **8.000** thiết bị synthetic | Chỉ giả định cho phép tính |
| Nhóm chọn update thủ công | **4.000** thiết bị synthetic khác, không trùng nhóm trên | Chỉ dùng để minh họa |
| Ngày 1 — mô phỏng | **1%** của nhóm 8.000, cộng **500** người cập nhật thủ công | Không là số Apple cam kết |
| Quan sát trên 3.2.0 | **400 active users, 1.200 sessions** | Dùng tính tỷ lệ riêng |
| Người gặp fatal trên 3.2.0 | **8** | 8/400 affected users |
| Sessions có fatal trên 3.2.0 | **20** | 20/1.200 crashed sessions |
| Baseline 3.1.4 | **2.000 active users, 5.000 sessions** | Population khác |
| Baseline fatal | **8 users, 15 sessions** | Không nhất thiết cùng device mix |
| Offline fixture | **42 biên bản, 8 ảnh gốc pending** | Kiểm toàn vẹn |
| Biên bản và operation | `INSP-IOS-320` / `OP-IOS-320-1` | Stable operation ID |
| User A | `INSPECTOR-A / TENANT-NORTH` | Owner bản nháp |
| User B | `INSPECTOR-B / TENANT-SOUTH` | Không có quyền dữ liệu A |
| Backend | `api-v2 + api-v3` | Cửa sổ tương thích |
| Mốc dự kiến công bố | **18/12/2026, 09:00 ICT** | 02:00 UTC, chỉ là lịch mô phỏng |

**Không diễn giải 8.000 thiết bị là số Apple sẽ thực sự chọn trong đợt đầu, hoặc 500 lượt tải thủ công là sự kiện đã được đo.** Các nhóm và tỷ lệ do bài đặt để minh họa cách nghĩ; người dùng thực có thể đổi thiết bị, bật/tắt automatic updates, nhận update qua kênh khác và App Store có propagation/eligibility riêng.

### 1.3. Câu hỏi người quản lý phải trả lời

1. Nếu App Review chưa phê duyệt vào **18/12/2026 02:00 UTC**, một lịch công bố cố định có còn khả thi không?
2. Chọn manual release hay automatic release thì ai giữ trách nhiệm nhấn phát hành khi bản đã approved?
3. Nếu bật phased release, **người dùng bấm Update thủ công** có thể nhận 3.2.0 trước cohort automatic update không?
4. Nếu team thấy 8/400 users crash, có được xem đó là **App Store user-perceived crash rate của tất cả khách hàng** không?
5. Nếu 1/8 ảnh pending bị dọn trước server ACK, phased rollout có nên tiếp tục dù crash rate thấp?
6. Nếu dừng phased release, những thiết bị đã cập nhật có tự trở về 3.1.4 không?
7. Nếu marketing không muốn bản mới tải được ở một vùng, có thể dùng **phased auto-update** làm geofence chính xác không?
8. Nếu người dùng offline khi remote-config tắt tính năng, phải thiết kế fail-safe nào?

### 1.4. Quy tắc quyết định của case

Trong bài, **mất dữ liệu pending, quyền truy cập sai tenant, sự cố đăng nhập/mua hàng nghiêm trọng, binary/signing không đúng và thiếu bằng chứng mandatory** là lý do dừng/không mở rộng. Crash rate và thời điểm công bố là yếu tố quan trọng nhưng **không được đè lên an toàn dữ liệu/người dùng**. Mỗi kết luận sau này phải nói rõ dựa vào dữ kiện giả lập nào, với phạm vi nào.

## 2. Phân biệt sáu thời điểm trong vòng đời phát hành

### 2.1. Từ binary đến người dùng là nhiều bước

~~~mermaid
flowchart TB
    A["Build + sign đúng archive"] --> B["Upload và processing"]
    B --> C["Metadata/compliance sẵn sàng và submit for review"]
    C --> D{"App Review approved?"}
    D -->|No hoặc đang review| H["Chờ, bổ sung, sửa, submit lại nếu cần"]
    D -->|Yes| E["Manual/automatic/no-earlier-than release choice"]
    E --> F["Phiên bản sẵn trên App Store theo vùng/propagation"]
    F --> G["Người dùng tải thủ công hoặc nhận auto-update"]
    G --> I["App được khởi chạy, feature được sử dụng và telemetry đến"]
~~~

Một bước đã thành công **không suy ra** các bước sau đã hoàn tất. Trạng thái cụ thể trong ASC có thể khác theo quy trình và thay đổi sản phẩm; cần đọc tình trạng thực tế của **app record + platform + version**.

### 2.2. Bảng timepoints quan trọng

| Mốc | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| `build_created_at` | Archive/xcodebuild hoàn thành | Đã upload |
| `build_uploaded_at` | Store nhận binary để xử lý | Đã đủ điều kiện submit |
| `review_submitted_at` | Bắt đầu quy trình App Review | Sẽ approved đúng giờ |
| `approved_at` | Phiên bản vượt review cần thiết | Đã có tại mọi storefront |
| `release_triggered_at` | Manual action hoặc automatic condition được kích hoạt | Mọi vùng nhìn thấy ngay |
| `store_available_at` | Ghi nhận có khả dụng tại storefront/kênh | Người dùng đã cập nhật |
| `install/update_observed_at` | Có bằng chứng một thiết bị đã cài | Thiết bị đã mở feature |
| `feature_exposed_at` | User thực dùng tính năng mục tiêu | Telemetry đã upload |

Các mốc cuối có thể không quan sát được chính xác tới từng thiết bị do quyền riêng tư/thiếu telemetry. Ghi rõ **observed** và nguồn đo, không tự điền timestamp mặc định từ lịch marketing.

### 2.3. Upload không bằng submitted và approved

Upload thành công qua Xcode/Transporter/App Store Connect API (khi được phép) có thể chỉ tạo build đang xử lý; còn metadata, privacy/compliance, export requirements, content rights, review notes, in-app purchases hoặc feature access cho reviewer. Release owner phải xác nhận trạng thái **sẵn sàng review** và trạng thái **review thực**, không hứa thời gian publish dựa trên output upload.

### 2.4. Review approval không phải user update

Nếu chọn **manual release**, app có thể được approved nhưng chờ người có quyền kích hoạt phát hành (tên trạng thái ASC cần đối chiếu tại thời điểm thao tác). Nếu chọn **automatic release**, store có thể phát bản mới khi các điều kiện review và phân phối được đáp ứng, nhưng **propagation qua storefront** vẫn có độ trễ. Dù đã “Ready for Distribution”, thiết bị có thể chưa cài bản mới vì lịch auto-update, mạng, pin, settings và hành động người dùng.

### 2.5. Store availability theo vùng khác feature availability

Một bản cập nhật có thể khả dụng ở nhiều lãnh thổ trong khi server-side feature chỉ bật cho nhóm được phép. **Lãnh thổ App Store** không phải địa lý hiện tại đáng tin cho backend authorization; roaming, Apple Account storefront và location có thể khác. Các quy tắc pháp lý/sản phẩm phải được triển khai đúng lớp, không suy từ IP hoặc phần trăm phased release.

### 2.6. Người dùng vẫn tồn tại trên nhiều phiên bản

Ngay cả khi bản mới được phát rộng, sẽ còn thiết bị:

- Chưa bật automatic updates.
- Chưa có mạng hoặc thiếu dung lượng.
- Đang dùng bản cũ vì giới hạn OS/support policy.
- Có dữ liệu offline/worker pending.
- Chủ động chọn Update hoặc mới cài từ store vào những thời điểm khác nhau.

Do đó backend/API và dữ liệu phải tương thích với **nhiều client versions đang còn trong support window**, không bật một thay đổi bắt buộc chỉ vì release trigger đã diễn ra.

## 3. Các lựa chọn thời điểm phát hành trên App Store Connect

### 3.1. Manual release sau review

**Khi phù hợp:** lịch công bố cần coordinated launch, phải có **human GO gate** sau khi approved, backend/marketing/support cần thời điểm chủ động. Quy trình khái quát:

1. Upload và chọn build phù hợp.
2. Hoàn tất metadata/review submission, chọn manual release khi ASC hỗ trợ cho version.
3. Chờ review kết quả; không giả review đã pass.
4. Sau khi approved, kiểm lại backend, privacy, on-call, version/territories và release approvals.
5. Người có quyền ASC xác nhận và kích hoạt manual release.
6. Theo dõi store availability/propagation, cài và telemetry thực.

**Rủi ro:** người chịu trách nhiệm vắng mặt, quyền thao tác thiếu, approved sát giờ hoặc nhấn nhầm phiên bản. Cần primary/backup owner, checklist và bằng chứng hành động.

### 3.2. Automatic release sau approval

**Khi phù hợp:** bản update thông thường, ít phụ thuộc embargo/đối tác, backend đã sẵn sàng và đội chấp nhận thời điểm phê duyệt ảnh hưởng thời điểm phát. Không nên chọn khi **phải có quyết định sau review mới được phát**, vì release có thể được kích hoạt theo trạng thái hệ thống.

**Không hiểu automatic release là automatic phased rollout.** Đây là lựa chọn **khi nào bản được phát**; phased release là cơ chế **phân phối automatic updates theo giai đoạn** cho những bản cập nhật phù hợp. Chúng là hai trục khác nhau và phải kiểm cách kết hợp trong ASC của app cụ thể.

### 3.3. “Không sớm hơn ngày/giờ” khi workflow hỗ trợ

Một số quy trình App Store Connect có tùy chọn phát hành **không sớm hơn ngày/giờ đã định** (tên/giới hạn chọn trên UI thay đổi). Nếu chức năng đó có sẵn:

- Nó là **earliest eligible release** chứ không phải lời hứa App Review hoàn tất đúng thời điểm.
- Nếu review kết thúc sau lịch, bản có thể phát sau lịch theo quy trình, không “du hành ngược” về ngày đã đặt.
- Nếu review sớm, cần kiểm release conditions, khoảng propagation và time zone ASC hiển thị.
- Backend/data policy không được dựa vào việc mọi người dùng nhận build đúng phút đó.

**Không khẳng định scheduled release đến giây/phút như một job trong hệ thống của chính mình.** Nếu marketing cần công bố chính xác, chọn manual release với **buffer sau review** và chỉ đăng thông báo khi store availability đã được kiểm ở thị trường mục tiêu.

### 3.4. Lựa chọn phụ thuộc mục tiêu

| Tình huống | Lựa chọn hợp lý để xem xét | Điểm phải kiểm |
| --- | --- | --- |
| Sửa lỗi nhỏ, không có embargo | Automatic sau approval | Test + backend ready, monitoring |
| Có hợp đồng công bố đúng sự kiện | Manual sau approval | Người phát hành, buffer, store propagation |
| Dự kiến ra mắt không trước ngày | Scheduled/no-earlier-than nếu available | Review uncertainty, timezone |
| Update có nguy cơ regression | Phased automatic updates khi được hỗ trợ | Manual downloads vẫn có thể truy cập |
| App mới lần đầu xuất hiện | Lựa chọn release timing/territories | Không giả phased update áp dụng cho initial version |
| Chỉ muốn bật tính năng cho nhóm user | Server-side feature rollout có bảo mật | Không coi phased update là phân nhóm nghiệp vụ |
| Backend không tương thích bản cũ | **Không nên phát** tới khi thiết kế tương thích | Không dùng release option che lỗi API |

### 3.5. Quy tắc “đã approved” vẫn cần pre-release check

Khoảng giữa approved và manual release có thể có:

- Backend deploy mới hoặc API compatibility thay đổi.
- Credential/remote config/certificate/provisioning bị thu hồi hoặc rotate.
- Một security finding mới từ TestFlight.
- Tính năng in-app purchase chưa sẵn sàng theo thị trường.
- Support/on-call chưa trực.

Vì vậy release manager cần **pre-flight ngay trước trigger**, không coi QA report tuần trước là bảo đảm tuyệt đối cho mọi dependency đã thay.

### 3.6. Không dùng một trạng thái giả để điều khiển

Mẫu trạng thái nội bộ:

~~~text
BUILD_READY
  -> SUBMITTED_FOR_REVIEW
  -> REVIEW_APPROVED
  -> READY_FOR_RELEASE_GATE
  -> RELEASE_TRIGGERED
  -> STORE_AVAILABILITY_VERIFIED
  -> DEVICE_ADOPTION_OBSERVED
~~~

Đây là **state machine của đội sản phẩm**, không phải toàn bộ các trạng thái chuẩn có tên tương ứng 1:1 trong App Store Connect. Thiết kế evidence mapping từ ASC/store API sang các trạng thái này; không viết automation chỉ dựa vào so string tên màn hình vốn có thể đổi.

## 4. Phased release cho bản cập nhật: phạm vi và giới hạn

### 4.1. Phased release là gì?

Với một **bản cập nhật app iOS phù hợp**, App Store Connect có cơ chế **phát hành theo giai đoạn cho người dùng nhận automatic updates** theo nhịp tăng dần mà Apple quản lý. Mục đích là **giảm tốc độ phơi nhiễm qua cập nhật tự động**, để đội phát hiện regression trước khi lượng thiết bị tự cập nhật lớn hơn.

Đây **không phải**:

- Phát hành beta/TestFlight.
- Phân phối theo tài khoản hoặc tenant do backend chọn.
- Cam kết người dùng không thể chủ động lấy bản mới.
- Cơ chế rollback những thiết bị đã cập nhật.
- Lời hứa rằng đúng X% trong population analytics đã cài và sử dụng.
- Công cụ bảo đảm chặn một chức năng nguy hiểm trên thiết bị offline.

### 4.2. Khác biệt automatic update và user-initiated update

Trong phased release, **người dùng có thể chủ động tải/cập nhật bản mới từ App Store khi bản đã khả dụng**, dù thiết bị của họ chưa được hệ thống chọn cho automatic update ở giai đoạn đó. Vì thế **phased update không phải vòng rào tuyệt đối cho mọi lượt cài đặt**.

Một sản phẩm có thông cáo rộng “hãy vào App Store bấm Update ngay” có thể khiến **manual uptake vượt rất nhiều so với số tự cập nhật dự tính**. Điều này phải được tính trước khi kết hợp marketing campaign với phased release.

### 4.3. Nhịp tăng minh họa, không là lịch điều khiển chính xác

Ví dụ đội dùng dãy **1%, 2%, 5%, 10%, 20%, 50%, 100% trong bảy chặng** để mô phỏng quy mô tăng dần; đây là **dãy tham chiếu thường được mô tả cho cơ chế này trong tài liệu**, nhưng **phải xác minh con số, độ dài, điều kiện và trạng thái thực trong ASC hiện hành**, không tự hardcode làm SLA của Apple.

Nếu nhóm synthetic **8.000 thiết bị giả định đủ điều kiện automatic update**, các lượng tham chiếu lý thuyết:

| Chặng ví dụ | Tỷ lệ lũy kế giả định | Lượng tham chiếu 8.000 × tỷ lệ | Không được suy |
| --- | ---: | ---: | --- |
| 1 | 1% | 80 | Đúng 80 đã mở app |
| 2 | 2% | 160 | Tăng đúng 80 mới ngay hôm sau |
| 3 | 5% | 400 | Tất cả có cùng OS/device |
| 4 | 10% | 800 | Không ai tự bấm Update |
| 5 | 20% | 1.600 | Mọi telemetry đã gửi |
| 6 | 50% | 4.000 | Không còn người dùng ở build cũ |
| 7 | 100% | 8.000 | Mọi máy đã cài phiên bản mới |

**Các số chỉ là phép nhân toán học của fixture**, không phải số thiết bị Apple phân phát thực. Eligibility và timing theo store, automatic-update settings, device/network, country availability và số lượt tải thủ công có thể làm quan sát khác.

### 4.4. Tạm dừng phased release

Apple có các thao tác **pause/resume** với giới hạn/thời lượng theo quy trình hiện hành. **Kiểm số lần, tổng thời gian cho phép và hành vi khi hết thời hạn trong tài liệu/ASC thực tế**; không giả có thể pause vô hạn hoặc tự đặt lại pha 1 khi mở tiếp.

Điều quan trọng không thay đổi về mặt vận hành: **pause chỉ kiểm soát phần phát tiếp trong cơ chế rollout**, không thể gỡ bản update đã cài, không bảo đảm chặn cập nhật thủ công hoặc ngăn người đã nhận build tiếp tục dùng.

### 4.5. Tiếp tục hoặc tăng tốc

Trước khi resume/hoàn tất sớm, release owner phải kiểm:

1. Lỗi P0/P1 và dữ liệu/bảo mật đã được triage.
2. Telemetry đã đủ exposure và freshness theo build.
3. Backend/app-old/app-new compatibility vẫn đúng.
4. Support/on-call và incident mitigation sẵn sàng.
5. Có record quyết định với người có thẩm quyền.

Không tăng rollout chỉ vì **chưa nhận được ticket**; có thể SDK chưa upload, người dùng chưa dùng tính năng hoặc vẫn đang offline.

### 4.6. Điều phased release không thể bảo đảm

| Yêu cầu | Phased automatic updates có đảm bảo? | Giải pháp bổ sung |
| --- | --- | --- |
| Chặn mọi người dùng cài bản mới | **Không** | Không mở public release khi chưa sẵn sàng |
| Phát đúng cho tenant A, không tenant B | **Không** | Server-side entitlement/feature flags |
| Đảm bảo dữ liệu offline không bị mất | **Không** | Migration/retention/idempotency tests |
| Thu hồi build đã cài trên máy | **Không** | Roll-forward repair/incident response |
| Giới hạn theo quốc gia chính xác | **Không dùng làm công cụ này** | Store territory availability + policy |
| Đảm bảo tự động có đủ 1% active testers | **Không** | Đo actual installs/active exposures |
| Đảm bảo Store tự khắc phục backend lỗi | **Không** | Backend compatibility/mitigation |

### 4.7. Lúc nào không nên chọn phased release?

- Phiên bản **đầu tiên của app**, khi chức năng staged *update* không áp dụng.
- Cần **chặn tuyệt đối lượt tải thủ công** trước một embargo.
- App có migration dữ liệu chưa được test: **không phát công khai để “thử trên 1%”**.
- Không có người theo dõi/không có khả năng pause và khắc phục khi sự cố.
- Backend sắp cắt hỗ trợ client cũ ngay khi release.
- Không quan sát được các chỉ số an toàn quan trọng do thiết kế thiếu telemetry/test.

Phased release là **một phương tiện giảm tốc độ rủi ro**, không phải “chiến lược bảo đảm an toàn”.

### 4.8. Kết hợp planned release và phased update

Một kế hoạch có thể chọn **manual/no-earlier-than** để kiểm thời điểm *bản trở nên public*, rồi bật **phased release khi cấu hình cho bản cập nhật cho phép** để kiểm tốc độ automatic update. Hai quyết định phải được xác thực trên ASC app/version cụ thể; không giả mọi tổ hợp đều khả dụng hoặc store bắt buộc thực hiện ngay.

Nếu đội chưa đủ thời gian QA phê duyệt, **chưa trigger release** là biện pháp an toàn hơn hy vọng phased update sẽ giới hạn tuyệt đối lỗi.

## 5. Xây release calendar thực tế: review, UTC và điểm quyết định

### 5.1. Tách thời hạn mong muốn khỏi điều kiện phụ thuộc

Ngày marketing muốn công bố là **mục tiêu kinh doanh**, không là lời hứa App Review chắc chắn hoàn tất. Lịch cần có:

- Ngày đóng băng release branch và dependency.
- Ngày build/sign, QA trên **final archive**.
- Ngày chuẩn bị screenshot, mô tả, privacy disclosures, review notes.
- Ngày submit for App Review và buffer cho yêu cầu thông tin/rejection.
- Ngày backend compatible đã sẵn sàng; **không chờ app new install mới bật API dual**.
- Hạn chót kiểm crash/dữ liệu/TestFlight.
- **GO/NO GO checkpoint** sau approval, trước manual trigger.
- Ngày và giờ bắt đầu distribution, kiểm storefront availability.
- Các phiên theo dõi sau release và khả năng pause/hotfix.

Không bao giờ đặt release deadline bằng công thức cố định `submit_time + 24h`; thời gian App Review và store propagation có thể thay đổi. Nếu thông báo marketing có embargo, cần phương án **lùi công bố**.

### 5.2. Chuyển đổi giờ theo quy tắc chính xác

Trong ví dụ, **18/12/2026 lúc 09:00 tại Việt Nam (UTC+07:00)** tương ứng **18/12/2026 02:00 UTC**. Sử dụng **offset-aware timestamp** thay vì chỉ ghi “9:00”, đồng thời luôn nêu thị trường:

~~~text
marketing_target_local: 2026-12-18T09:00:00+07:00
marketing_target_utc:   2026-12-18T02:00:00Z
release_gate_local:     2026-12-18T08:00:00+07:00
release_gate_utc:       2026-12-18T01:00:00Z
status:                SIMULATED_NOT_APPROVED
~~~

Đây là **lịch giả định**, không phải tác vụ đã hẹn hay store release đã thực hiện. Khi đội hoạt động đa quốc gia, dùng **IANA timezone** như `Asia/Ho_Chi_Minh` cùng timestamp UTC; không suy giờ mùa hè từ offset hiện tại của một thành phố khác.

### 5.3. Lịch phối hợp mẫu

| Mốc giả (UTC) | Đầu việc | Owner | Exit criterion |
| --- | --- | --- | --- |
| 10/12 08:00 | Freeze source, chuẩn bị build 812 | Mobile | Source SHA/lockfiles recorded |
| 11/12 10:00 | QA archive/TestFlight + data migration | QA/Data | P0/P1 resolved |
| 12/12 09:00 | Submit for review | Release operator | ASC submission accepted |
| 15/12 09:00 | Check review status + backup communications | Release/Marketing | Updated plan, không giả approved |
| 17/12 08:00 | Backend dual protocol/feature guard ready | Backend/SRE | Compatibility evidence |
| 18/12 01:00 | Final GO/NO GO checkpoint | Release/Security | All mandatory gates PASS |
| 18/12 02:00 | **Target** release trigger | Authorized ASC operator | Only if approved/GO |
| 18/12 03:00+ | Observe storefront(s)/telemetry | QA/On-call | Availability & actual active cohorts |
| Sau khi live | Evaluate phased release at review checkpoints | Release owner | Continue/pause based on evidence |

Mốc **“03:00+” không hứa bản sẽ thấy đúng giờ**; đó là thời điểm đội *bắt đầu kiểm*. Nếu review chưa xong, lịch tự động chuyển sang **BLOCKED/RESCHEDULE**, không ép store.

### 5.4. Thiết kế quyết định “muộn thì sao?”

Nếu app chưa approved trước marketing deadline:

1. **Không** nói “đã phát” khi chưa có status thực.
2. Kiểm nhận phản hồi App Review; trả lời bằng thông tin chính xác và credentials test an toàn nếu cần.
3. Không tự đăng binary khác dưới cùng approval giả.
4. Thông báo support/marketing/đối tác theo contingency plan.
5. Đặt một mốc mới sau khi có đủ review/QA và owner.
6. Nếu phụ thuộc API backend đã mở, đảm bảo app cũ **vẫn chạy được**.

Điểm then chốt là **deadline không được biến thành lý do bypass review, privacy hoặc dữ liệu offline**.

### 5.5. Giao diện Apple và định dạng thời gian

Khi chỉnh release date trong ASC, xác minh:

- UI hiển thị **ngày/giờ với timezone nào** theo cấu hình hiện hành?
- Có thể chọn cách release cụ thể cho **bản app/update** của mình không?
- Nếu thay đổi lựa chọn sau khi submit/approve, có ràng buộc nào?
- Storefront nào đang khả dụng và khi nào?
- Review/processing/phased status có được cập nhật mới nhất không?

**Không** copy timestamp sang ASC rồi giả nó là cron của hệ thống nội bộ. Ghi screenshot/text evidence của cấu hình được duyệt (đã ẩn thông tin nhạy cảm) và kiểm lại sau lưu.

### 5.6. Kênh thông báo không được chạy trước evidence

Một email “Bản mới đã có trên App Store” nên được gửi sau khi **đúng app/version đã khả dụng ở thị trường mục tiêu**. Có thể dùng nội dung “dự kiến” trước đó với điều kiện rõ. Nếu phased release, thông điệp “Hãy bấm Update ngay” có thể **thúc đẩy lượt cập nhật thủ công** và giảm tác dụng giới hạn ban đầu; marketing cần hiểu tradeoff này.

### 5.7. Các mốc UTC không phải thời gian tiếp nhận dữ liệu

Crash reports/analytics/sessions có thể gửi muộn vì người dùng offline, consent, SDK buffering hay store ingestion. Lịch monitoring phải ghi:

~~~text
release_triggered_at_utc
store_available_verified_at_utc
auto_update_phase_observed_at_utc
first_install_observed_at_utc
first_new_build_session_at_utc
crash_occurred_at_utc
crash_report_received_at_utc
last_data_refresh_at_utc
~~~

Không kết luận “không có crash trong 30 phút sau phát hành” khi **chưa có phiên sử dụng mới hoặc dữ liệu còn trễ**.

## 6. Preflight App Store Connect: đúng binary, record và điều kiện phát hành

### 6.1. Tại sao release timing bắt đầu bằng release integrity?

Cho dù đội chọn manual hay phased release, phát sai **Bundle ID, build, signing hoặc metadata** đều có thể dẫn đến reject/distribution sai. Vì vậy trước mọi thao tác phát hành, lập **release dossier có nguồn evidence độc lập**:

~~~text
Approved release intent
  != Automatically trusted Xcode scheme
  != Automatically trusted uploaded IPA filename
  != Automatically trusted App Store Connect screen title
~~~

Ba nguồn phải đối chiếu: **intent đã duyệt**, **artifact archive/IPA đã ký** và **developer/store app record thực**.

### 6.2. Mapping định danh iOS

| Đối tượng | Expected synthetic | Bằng chứng thật cần thu |
| --- | --- | --- |
| Xcode `PRODUCT_BUNDLE_IDENTIFIER` resolved | `com.example.fieldinspection` | Build settings đúng scheme/target |
| App archive `CFBundleIdentifier` | `com.example.fieldinspection` | Packaged Info.plist |
| Registered Bundle ID/App ID | App ID cho production | Apple Developer registration |
| App Store Connect app record | `asc-fieldinspection-prod` | Bundle ID/owner thật |
| Team/signing/provisioning | Đúng distribution resources | Code-sign entitlements/profile evidence |
| Marketing version | `3.2.0` | Final `CFBundleShortVersionString` |
| Build number | `812` | Final `CFBundleVersion` |
| Binary provenance | Source SHA + hash | Final archived/IPA artifact SHA-256 |

**Đúng Team ID nhưng Bundle ID sai vẫn là FAIL.** Widget, notification service và share extensions (nếu có) có Bundle IDs/entitlements riêng cần inspect; một main app đúng không tự chứng minh embedded targets đúng.

### 6.3. Cần xác nhận các trạng thái review/metadata

Lập bảng:

- Build đã **processing** xong và được gắn với đúng version.
- App Review đã **approved** cho version được phát; không lẫn TestFlight review.
- Export compliance, privacy nutrition labels, quyền sở hữu nội dung, app age rating và disclosures cần thiết được hoàn tất.
- Screenshots, description, review notes, test login/credentials trong phạm vi được phép đã được kiểm.
- In-app purchase products/subscription flows có trạng thái/quyền phù hợp nếu app phụ thuộc.
- Territories/availability/pricing nếu áp dụng đúng business decision.
- Signing entitlements như APNs, Associated Domains, App Groups, Keychain được kiểm theo production.

Không phải mọi app cần mọi capability, nhưng **có feature nào phải có evidence cho feature đó**. Không cho rằng “build đã qua CI” tương đương “App Review metadata đã đủ”.

### 6.4. Review credentials an toàn

Nếu reviewer cần đăng nhập để kiểm tính năng:

- Dùng **tài khoản demo/sandbox** không chứa dữ liệu thật.
- Cung cấp hướng dẫn chính xác và điều kiện backend/API test.
- Không đưa production admin/password secrets vào trường public release notes.
- Đảm bảo reviewer có thể truy cập feature trong review window mà không bypass security của user thật.
- Đối với MFA, OTP, subscription/access controls, dùng workflow được Apple cho phép và security team phê duyệt.

Đừng trì hoãn reviewer bằng một tài khoản demo vừa bị xóa giữa App Review. Đồng thời **không** làm yếu authentication/authorization cho mọi users chỉ để review đơn giản hơn.

### 6.5. Điểm khác giữa IPA, archive và store distributed build

`.xcarchive` chứa app + symbol/dSYM/provenance cho một build, còn IPA là container xuất để phân phối qua workflow tương ứng. Sau khi Apple xử lý, bản người dùng nhận có thể có store-specific processing/signing/app thinning. Vì vậy:

- Inspect **đúng archive/IPA upload** và giữ hashes theo giai đoạn.
- Kiểm **store record và build ID** sau processing.
- Test **App Store-distributed version** khi có khả năng, không chỉ TestFlight artifact.
- Giữ dSYM/BCSymbolMap/symbol data liên quan theo yêu cầu toolchain/version; không giả mọi iOS build đều sinh cùng loại file.

### 6.6. Quyền phát hành và nguyên tắc hai người

Một release có thể cần quyền trên ASC app record mà CI không có. Tổ chức nên có primary/backup operator, separation of duties và audit:

1. QA owner xác nhận test evidence.
2. Release owner xác nhận app/version/territories/time.
3. Security/data owner duyệt các mandatory gates.
4. Người đủ quyền ASC thực hiện manual release hoặc cấu hình lịch/phased release.
5. Người độc lập quan sát actual store state và ghi evidence.

**Không** chia sẻ Apple ID/password qua chat để khắc phục thiếu quyền, và không tự thêm một quyền publish cho untrusted workflow.

### 6.7. Cơ chế “freeze” không chặn đổi backend

App binary được freeze không có nghĩa backend, remote config, DNS, APNs credentials hoặc product pricing đứng yên. Final release gate phải có **change review** đối với dependencies có thể làm app 3.2.0 lỗi sau khi đã QA. Một release đã approved nhưng đang chờ manual trigger vẫn có thể **NO GO** khi API compatibility bị phá.

## 7. TestFlight là tầng thử nghiệm, không là phased App Store release

### 7.1. Phân biệt bốn chiều

| Thuộc tính | TestFlight | App Store production | Phased App Store update |
| --- | --- | --- | --- |
| Mục đích | Beta/test và feedback | Phân phối public/được phép | Giảm tốc automatic updates |
| Population | Internal/external testers theo quy trình | Users của storefront và availability | Subset automatic-update users theo cơ chế Apple |
| Build/review | TestFlight processing và review khi cần | App Review/production submission | Bản update đã được phát public |
| Chủ động download | Tester theo invitation/opt-in | User tải/update qua Store | User có thể chủ động Update khi available |
| Data and signing | TestFlight runtime distribution behavior có thể khác production | Production environment | Cùng bản update production |
| Rollback | Tester có thể chọn/được phân phối test build khác theo quy trình | Không tự downgrade đã cài | Pause không hạ cấp máy |

**TestFlight không phải bản production được giấu trong 1%**. External testing review và production App Review là các quy trình khác nhau; một bản TestFlight chạy tốt không chứng minh app mới đã được duyệt trên App Store.

### 7.2. TestFlight trước khi phát hành

Test charter nên bao gồm:

1. Fresh install và upgrade từ production hiện hành khi có test path phù hợp.
2. Login, App Groups/Keychain, APNs, Universal Links, in-app purchases theo test environment.
3. Core Data/SwiftData/SQLite migration và dữ liệu pending offline.
4. Scene/background lifecycle, BGTaskScheduler và background URLSession.
5. Quyền Photos/Camera/Location/Notifications; denial/limited access/revoke.
6. Cold start từ notification/deep link và account switch.
7. Device/OS/locale/accessibility coverage.
8. Crash, hang, memory, disk pressure và network retries.

**Beta feedback chỉ có giá trị với build được cài thật**, vì vậy lưu `CFBundleShortVersionString + CFBundleVersion + source SHA + artifact reference` trong ticket thay vì nói “bản mới”.

### 7.3. TestFlight feedback có độ lệch mẫu

Người thử có thể chủ động dùng tính năng nhiều hơn, là nhân viên có máy đời mới, có dữ liệu synthetic hoặc đang dùng backend staging. Population không giống users production. Vì vậy:

- Ghi tester invited/installed/active/feature-exposed.
- Theo dõi device/OS/locale/mạng.
- Không đưa tỷ lệ crash TestFlight thay thế App Store live metrics.
- Không gọi “0 crash từ 10 testers” là bằng chứng zero production risk.
- Kết hợp **targeted regression** với telemetry sau phased live.

### 7.4. TestFlight review không bảo đảm marketing deadline

Nếu App Store production đang pending review, việc TestFlight build được testers cài không làm production tự approved. Đừng gửi truyền thông “Đã phát hành” dựa trên TestFlight ready status, và đừng trộn danh sách testers với người dùng đã được nhận automatic update qua App Store.

### 7.5. Internal vs external testers

TestFlight có các đường phân phối internal/external theo khả năng và giới hạn tài khoản/build; Apple có thể yêu cầu review với external testing. Người quản lý cần kiểm các **tùy chọn/giới hạn hiện hành**, quyền của tester group, expiration/expiry build và release metadata. Không hứa một số lượng testers tối đa hoặc thời gian còn hiệu lực cố định nếu chưa kiểm portal.

### 7.6. Data migration đặc biệt với TestFlight

Một tester đã cài beta có schema **15** có thể không trở về app 3.1.4/schema **14** an toàn dù màn store cho phép một bản khác; phải có **kế hoạch dữ liệu và upgrade path**. Gỡ app beta và cài lại có thể xóa dữ liệu sandbox; **không dùng như một test rollback mặc định** khi có draft chưa đồng bộ.

### 7.7. Cách dùng feedback để sửa trước public release

Nếu TestFlight phát hiện P0 data loss, tạo issue, sửa root cause, build candidate mới, test trên old-data fixture, review symbols/SDK telemetry và **không chuyển version cũ ra public chỉ vì đã qua App Review**. Có thể cần thay build/gửi review lại tùy trạng thái; không assume có thể thay bytes dưới build ID đã approved.

## 8. Lãnh thổ, embargo, thông cáo và trải nghiệm người dùng

### 8.1. Availability theo storefront

ASC có các thiết lập khả dụng theo quốc gia/vùng lãnh thổ theo chính sách/app. Chúng ảnh hưởng **nơi có thể tải/mua app qua store**, nhưng không là policy cấp quyền cấp dữ liệu ở backend. Cần xác định:

- App có mặt ở đâu theo business/legal decision?
- Phiên bản update và metadata có khả dụng khác nhau không?
- App mới đã được duyệt ở vùng cần thiết chưa?
- Tiền tệ/giá/mua hàng/thuế và nội dung khu vực có cần review?
- Có dịch vụ hoặc entitlement bị hạn chế theo quốc gia không?

Không dùng phased release để “làm rollout theo VN trước, US sau” nếu tính năng không cung cấp phân vùng địa lý đó. Dùng công cụ availability phù hợp kết hợp server policy và tuân thủ, với các kiểm chứng riêng.

### 8.2. Local time, daylight saving và đồng hồ store

Khi công bố đồng thời nhiều thị trường:

- Ghi **UTC canonical timestamp**.
- Ghi local display theo IANA zone: `Asia/Ho_Chi_Minh`, `America/Los_Angeles`, `Europe/London` nếu áp dụng.
- Đừng tự cho mọi nơi có offset cố định qua các mùa.
- Trước khi kích hoạt, kiểm thời gian hiển thị trên ASC và lịch truyền thông.
- Đo store availability ở **các storefront mục tiêu**, không chỉ thiết bị release engineer.

Thời điểm App Store hiển thị/update có thể trễ khác nhau; không coi “đã nhấn nút” bằng “đã hiển thị trên thiết bị mọi người”.

### 8.3. Embargo cần tránh tăng manual update quá sớm

Giả sử bản update public nhưng marketing chưa công bố tính năng; người dùng chủ động tìm app vẫn có thể tải bản mới. Nếu có **tính năng phải được bật sau giờ pháp lý/đối tác**, nên cân nhắc:

1. **Không public release** trước mốc khi thực sự phải cấm tải.
2. Hoặc build có **feature disabled by default** cho đến khi server cho phép (được kiểm cả offline).
3. Backend thực hiện authorization cho entitlement/time-based access.
4. Không đặt bí mật/feature value nhạy cảm vào client chỉ dựa vào cờ UI.

Phased release không thay **embargo enforcement**.

### 8.4. Product screenshots và “đã có”

Ảnh App Store và release notes nên mô tả chức năng thực có thể sử dụng trong thời điểm phân phối. Nếu staged server feature chưa được mở, cần review cách viết để không hứa tính năng mà người dùng chưa thể dùng. Không lấy việc Apple duyệt screenshot làm bảo đảm API/feature flag đã sẵn sàng.

### 8.5. Phân biệt update được thấy và feature được bật

Một user có 3.2.0 nhưng remote flag `photo_v2=false` sẽ chưa dùng flow mới. Một user 3.1.4 có thể dùng backend API v2 như cũ. Dashboard cần cột **installed build** và **feature exposure**, không chỉ track phased percentage. Điều này giúp phân tích lỗi feature chính xác hơn và tránh gộp người không dùng tính năng vào mẫu số.

### 8.6. Kịch bản phát sai vùng

Nếu phát hiện một version được khả dụng tại vùng ngoài kế hoạch, điều tra:

- App Store Connect availability setting và version-specific workflow.
- Storefront/Apple Account của tester (không chỉ GPS).
- Độ trễ update/sync store metadata.
- Bản đã cài trước khi thay settings có tiếp tục tồn tại không?
- Server-side feature/data policy độc lập với store location.

Không giả remove-from-sale khiến app biến mất ngay khỏi máy đã cài hoặc thu hồi dữ liệu đã được download.

### 8.7. Công bố khi phased rollout đang chạy

Đội nên chọn một trong hai chiến lược rõ:

- **Soft launch:** hạn chế truyền thông kêu gọi bấm Update, ưu tiên quan sát automatic updates và backend gates.
- **Broad announcement:** chấp nhận người dùng **tự cập nhật thủ công** tăng, cần chuẩn bị backend/support đủ sức phục vụ; không mô tả phơi nhiễm như “chỉ 1%”.

Hai chiến lược đều có thể hợp lý trong bối cảnh khác nhau; điều quan trọng là **marketing hiểu giới hạn công cụ Apple** và quality gating thích hợp.

## 9. Quan sát sau release: dữ liệu nào chứng minh điều gì?

### 9.1. Nguồn bằng chứng không trùng nhau

| Nguồn | Thông tin có ích | Giới hạn quan trọng |
| --- | --- | --- |
| App Store Connect app/version status | Review, release, version/build, availability | Không nói mỗi người đã dùng app |
| App Analytics/Store metrics | Tải, update, sessions, crashes hoặc các metrics được hỗ trợ | Phụ thuộc định nghĩa, opt-in/coverage/ingestion |
| Xcode Organizer | Crash/hang/performance diagnostics khi có dữ liệu | Phụ thuộc thiết bị/OS, sharing, latency |
| MetricKit | Metrics/diagnostics trong app theo các điều kiện được hỗ trợ | Payload/chu kỳ gửi, quyền riêng tư, không đảm bảo đầy đủ tức thì |
| Crash SDK như Crashlytics | Fatal/nonfatal, breadcrumbs, custom context nếu thu hợp lệ | SDK init, consent, delivery, issue grouping |
| Backend/server logs | Lỗi auth/API, ledger, upload ACK, feature exposure có quyền | Không thấy mọi lỗi UI/OS lifecycle |
| TestFlight feedback | Tái hiện, UX, beta crashes | Testers khác production population |
| Helpdesk/App Store reviews | Hành vi người dùng thực mô tả | Selection bias, delay, privacy, thiếu build |

**Không cộng** crash counts của Organizer, SDK và helpdesk thành một tổng: chúng có thể trùng sự kiện, khác đối tượng và đơn vị đo. Dùng mỗi nguồn theo định nghĩa của chính nó và liên kết bằng **version/build + time + cohorts** khi quyền/privacy cho phép.

### 9.2. Tên metric và mẫu số đi cùng nhau

Một dashboard hữu ích có:

~~~text
metric_name, metric_source, unit
start_utc, end_utc, last_refreshed_utc
app_bundle_id, version_name, build_number
distribution_channel, country/storefront if supported
eligible_population_definition
observed_install_or_update_count
active_users, sessions, feature_exposed_users
fatal_affected_users, crashed_sessions, hang_events
privacy_coverage_or_unknowns
owner_and_evidence_reference
~~~

Nếu App Analytics chỉ công bố một aggregate và crash SDK có per-build data, **không tự nối chúng** để tạo ra rate “iOS store crash-free users” có vẻ chính xác nhưng không cùng population.

### 9.3. Phân biệt received, installed, active, exposed

Trong kịch bản:

- **8.000** chỉ là nhóm synthetic được dùng để mô phỏng automatic-update eligibility.
- Chặng **1%** tạo giá trị toán học **80** *tham chiếu*, không phải installs đã ghi nhận.
- **500** lượt cập nhật thủ công là giả định của nhóm khác trong một mô hình disjoint.
- **400** users active trên 3.2.0 là một số đo synthetic **độc lập**, không suy ra tất cả 400 thuộc automatic hay manual update.
- Một tỷ lệ lỗi **màn nén ảnh** nên dùng mẫu số **người thực sự mở flow**, không phải 8.000 hay toàn bộ 20.000 người dùng production.

**Mỗi bước phơi nhiễm cần evidence riêng**, không tự gắn cùng một số cho store selection, cài đặt và dùng tính năng.

### 9.4. Gắn build rõ ràng, không chỉ marketing version

Một hotfix `3.2.1 (813)` có bytecode và dSYM khác `3.2.0 (812)`. App Analytics/traces/feedback cần gắn **CFBundleShortVersionString, CFBundleVersion, source SHA, artifact reference**. Một App Store version có thể có nhiều builds trải qua TestFlight hoặc review, nhưng **chỉ bản được chọn/published thực** mới là đối tượng quyết định cho cohort production.

### 9.5. Tổ chức nhận sự cố trong phased rollout

~~~mermaid
flowchart TD
  LIVE["Phased update đang diễn ra"] --> OBS["Observe adoption, crash, hangs, API, sync, support"]
  OBS --> Q{"Có P0 / security / mất dữ liệu?"}
  Q -->|Yes| STOP["Pause khi được phép + incident + containment"]
  Q -->|No| R{"Có P1 hoặc vượt ngưỡng đã duyệt?"}
  R -->|Yes| REVIEW["Hold, investigate, targeted QA"]
  R -->|No| DATA{"Coverage/time/exposure đủ?"}
  DATA -->|No| WAIT["Giữ phạm vi phù hợp, chưa kết luận"]
  DATA -->|Yes| NEXT["Owner quyết định tiếp tục hoặc hoàn tất"]
  STOP --> FIX["Rollback feature an toàn hoặc roll-forward hotfix"]
  REVIEW --> FIX
~~~

Chú thích: đây là **runbook nội bộ**, không phải hành vi API tự động của ASC. Việc pause/resume/complete phải do người có quyền và theo trạng thái thực của phased release. Không chạy automation thay đổi phân phối nếu chưa được cấp phép và không có safeguards.

### 9.6. Hang khác crash; app không thoát vẫn có thể bị chặn

iOS có thể gặp UI hang, main-thread stall, watchdog termination, memory pressure termination, crash Swift/Objective-C hoặc native. Một user báo “màn đứng, sau đó app mất” không đủ để gán fatal. Dùng các chẩn đoán thích hợp như Organizer/MetricKit, signposts/profiling, crash SDK và QA reproduction. Đừng đồng nhất **OS kill do memory** với uncaught exception nếu chưa có diagnostics.

### 9.7. Cần biết phiên bản người dùng thực đã cài

Trong app có thể hiển thị:

~~~swift
import Foundation

struct BuildIdentity {
    static let marketingVersion =
        Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String
        ?? "unknown"
    static let buildNumber =
        Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String
        ?? "unknown"
}
~~~

Đoạn code chỉ minh họa **runtime metadata**, không là bằng chứng đã được Store phát. Phải xác minh **đúng App Store archive/IPA, signing và App Store Connect record** trong release dossier. Không dùng client-reported build strings để cấp quyền backend.

### 9.8. Thiếu dữ liệu không phải bằng không

Một SDK có thể chưa upload vì device offline, user không consent, app crash sớm hoặc nhân viên chưa mở flow. Do đó nếu một metric mandatory không đủ coverage, ghi **UNKNOWN/BLOCKED**; không điền “0 issues” chỉ để release gate đạt. Quan sát sau phát hành nên có **monitoring window, min sample/exposure, freshness check và điều kiện dừng**.

## 10. Tính quy mô phơi nhiễm và crash rate có đúng mẫu số

### 10.1. Ngày 1: automatic fraction và manual update

Theo giả định hai nhóm **tách biệt**:

`8.000` thiết bị eligible auto-update × `1%` = **80 thiết bị** tham chiếu.

`500` người nhóm khác được giả định bấm Update thủ công. Tổng lý thuyết:

\[
N_{\mathrm{potential}}=8\,000\times 0.01+500=580.
\]

Phần thủ công trong mô hình:

\[
P_{\mathrm{manual}}=\frac{500}{580}\times100\%\approx86.21\%.
\]

**Đây không phải số App Store đã cấp phát.** Tỷ lệ 86,21% cho thấy **người chủ động cập nhật có thể lấn át lượng automatic update**, khiến thông điệp “chỉ 1%” gây hiểu nhầm. Trong đời thực các nhóm có thể chồng lặp và không được cộng đơn giản; phải dùng **cohort được dedupe hợp lệ**, hoặc chỉ báo cáo từng nguồn với uncertainty.

### 10.2. Crash-free users mới và baseline

Trong fixture trên **3.2.0 (812)**:

- Active users: `400`.
- Users có ít nhất một fatal crash: `8`.

\[
\mathrm{CrashFreeUsers}_{3.2.0}
=\frac{400-8}{400}\times100\%
=98.00\%.
\]

Baseline **3.1.4 (790)** với `2.000 active users`, `8 affected users`:

\[
\mathrm{CrashFreeUsers}_{3.1.4}
=\frac{2\,000-8}{2\,000}\times100\%
=99.60\%.
\]

Chênh lệch **3.2.0 − 3.1.4 = −1,60 điểm phần trăm** theo cùng công thức giả định. Tỷ lệ người gặp crash tương ứng **2,00%** và **0,40%**. Không gọi đây là causal regression chắc chắn nếu device/OS mix, thời gian quan sát và SDK population khác.

### 10.3. Crash-free sessions mới và baseline

Bản 3.2.0 có `1.200 sessions`, `20 crashed sessions`:

\[
\mathrm{CrashFreeSessions}_{3.2.0}
=\frac{1\,200-20}{1\,200}\times100\%
\approx98.33\%.
\]

Baseline 3.1.4 có `5.000 sessions`, `15 crashed sessions`:

\[
\mathrm{CrashFreeSessions}_{3.1.4}
=\frac{5\,000-15}{5\,000}\times100\%
=99.70\%.
\]

Chênh lệch **≈−1,37 điểm phần trăm** (98,333…−99,70). **Không** trộn affected-users numerator với sessions denominator. Không suy một session chỉ có một crash event; issue groups/events/sessions/users là những đơn vị khác nhau.

### 10.4. Gating theo cohort chứ không chỉ tổng

Giả lập phân tích 3.2.0:

| Subgroup | Active users | Users gặp fatal | Tỷ lệ affected | Lưu ý |
| --- | ---: | ---: | ---: | --- |
| Máy cũ/ít RAM hơn | 120 | 6 | **5,00%** | Cần targeted image-memory test |
| Các máy còn lại | 280 | 2 | **≈0,71%** | Exposure khác có thể gây bias |
| Tổng | 400 | 8 | **2,00%** | Không chứng minh tất cả OS/device |

Không gọi 5,00% là “iOS system crash rate” cho mọi máy cũ; đây là **affected-user rate synthetic theo một subgroup**. Phải xem người dùng có thực mở flow nén ảnh, OS versions và data sizes tương đương.

### 10.5. Data integrity: tỷ lệ thấp cũng là blocker

Trong test upgrade offline có **42 biên bản và 8 ảnh gốc pending**. Sau update 3.2.0, synthetic test thấy **1 ảnh biến mất trước ACK**:

\[
\mathrm{PendingOriginalRetention}=\frac{7}{8}\times100\%=87.50\%.
\]

Nếu invariant là **8/8 originals bền cho đến canonical server ACK**, kết quả **7/8 = FAIL/NO GO**, dù crash-free users được 98%. Không dùng tỷ lệ “chỉ mất 12,5%” để chấp nhận tổn thất dữ liệu chưa gửi.

### 10.6. Số lượng sample ít có uncertainty

400 users với 8 affected users là sample giả, không đủ để khẳng định lỗi do bản mới mà không xét:

- Cohort tự chọn (người dùng bấm Update khác automatic cohort).
- Thiết bị/OS, storage, camera image workload.
- Thời gian active sessions/feature exposures.
- Consent và SDK/reporting coverage.
- Backend deployment/trạng thái feature flag.
- Correlation giữa sessions của cùng user.

Đặt confidence interval/bounds hoặc kế hoạch đo có phương pháp khi cần; **không** coi 1.200 sessions là 1.200 người độc lập. Để dừng P0 data loss, **không phải chờ thống kê đủ lớn** nếu evidence đủ tin cậy.

### 10.7. Ngưỡng không được bịa thành luật Apple

Đội có thể đặt SLO nội bộ, ví dụ:

~~~text
Internal illustrative policy:
  P0 data-loss/security: no tolerance, pause immediately.
  Fatal affected-user regression:
      investigate whenever materially above approved baseline.
  Limited rollout expansion:
      require minimum meaningful exposed users and freshness.
  Error budget:
      defined by organization, not copied from this lesson.
~~~

Không gán một số phần trăm cụ thể là **App Store requirement** khi không xác minh tài liệu chính thức. Quyết định dừng/tiếp tục phải nêu **owner, threshold định nghĩa từ trước, sample size, độ tin cậy và tác động**.

### 10.8. Tách “adoption” khỏi “quality”

Một bản có 100.000 installs nhưng 0 feature exposure không chứng minh tính năng ổn. Một bản có 500 manual updates vào ngày đầu không phủ định tính hữu ích của phased automatic updates; nó cho thấy **một đường tiếp nhận khác**. Dashboard nên đặt cạnh nhau:

- Store availability, app units/update counts nếu có.
- Installed/active build distribution.
- Phần người dùng mở flow mới.
- Crash/hang, user/session metrics.
- Upload ACK/data integrity.
- Feedback/support incidents.

Chỉ so metrics **cùng định nghĩa/kỳ và population**, không gộp mọi số thành một “health score”.

## 11. Thiết kế release gates cho lịch phát hành và phased rollout

### 11.1. Ba lớp điều kiện

1. **Store integrity:** đúng binary/build/Bundle ID/App Review/availability, phát hành đúng kênh và thời điểm.
2. **App/backend integrity:** migration/API/entitlement/privacy/security, stable pending data và compatibility.
3. **Operational readiness:** telemetry, feedback, on-call, pause/hotfix, truyền thông và owner.

Một release được approved ở lớp store có thể **NO GO** nếu lớp dữ liệu còn lỗi. Một bản không có crash trong TestFlight có thể **BLOCKED** vì thiếu artifact signing evidence hoặc chưa review.

### 11.2. Mandatory vs risk-based gates

**Mandatory gates** minh họa:

- Final archive/IPA được QA đúng source/build/hash và signing.
- App Review đủ điều kiện, không bypass review/metadata/compliance.
- Không có confirmed data loss, cross-tenant leak hoặc authentication/payment blocker.
- Old-client/backend compatibility, migration và offline queue được test.
- Có monitor/incident response/owner và tài liệu rollback/roll-forward.
- Người thao tác ASC có quyền và đã kiểm đúng app/version.

**Risk-based gates**: crash/hang rate thresholds, giới hạn tăng rollout, mức coverage OS/thiết bị theo population, thời gian quan sát cần thiết, known P2/P3 UX. Chúng phải được xác lập trong policy trước khi nhìn dashboard, không “nới số” để kịp deadline.

### 11.3. Ma trận quyết định

| Kết quả | Tình huống | Hành động |
| --- | --- | --- |
| **NO GO** | Mất original trước ACK, lộ tenant, signing sai, app không đăng nhập được trên cohort trọng yếu | Không trigger/không mở rộng, fix |
| **BLOCKED** | Review chưa approved, store state unknown, crash symbols/test bắt buộc chưa có | Thu evidence, lịch lại |
| **HOLD/PAUSE** | Bản đã public và có regression cần kiểm | Pause phased auto-updates khi có thể, điều tra |
| **CONDITIONAL GO** | Mandatory PASS, rủi ro còn lại nhỏ có owner và policy cho phép | Tiếp tục có giới hạn + monitor |
| **GO** | Đủ evidence/approvals, test/telemetry sẵn sàng | Manual trigger hoặc cho lộ trình theo kế hoạch |

**HOLD/PAUSE** không phải trạng thái làm thiết bị đã cập nhật chạy lại bản cũ. Khi đã public, cần một **incident plan độc lập**.

### 11.4. Quyết định theo bằng chứng, không theo lịch đã in

Đúng 02:00 UTC nhưng QA phát hiện data loss: **NO GO**. Bản approved sớm nhưng backend chưa hỗ trợ: **NO GO**. Bản đã public nhưng SDK không có dữ liệu do ingestion delay: **HOLD/BLOCKED** cho quyết định tăng exposure nếu metrics bắt buộc chưa đáng tin cậy. Release calendar cần có quyền **trượt lịch mà không trượt chất lượng**.

### 11.5. “Không có phản hồi xấu” có phải bằng chứng?

Không, nếu:

- Chưa có users active của bản mới.
- Feedback channel hỏng hoặc tester chưa được mời.
- Crash SDK không khởi tạo/không consent.
- Feature mới bị tắt trên tất cả users.
- App Store propagation khiến không ai nhận update.
- Reporting ingestion chưa bắt kịp.

Một metric trống nên có trạng thái **NO_DATA/UNKNOWN**, không đánh PASS.

### 11.6. Quy trình hai lớp khi tăng phased rollout

**Đội kỹ thuật** xác nhận metrics, bug severity, data/tenant/API invariants. **Release owner** xác nhận store state, campaign, timezone, legal/privacy và operational coverage. **Hai lớp đều cần approval** theo quy trình của tổ chức; không ủy quyền cho dashboard tự nhấn “resume” nếu chưa có quy tắc an toàn và quyền phù hợp.

### 11.7. Có quyền pause không đồng nghĩa được tùy ý pause

App Store Connect có phân quyền người dùng và hạn chế thao tác/tình trạng release; cần kiểm **operator chính, backup, role và lịch sử audit**. Nếu team chưa xác minh quyền hoặc giới hạn pause, không viết runbook “nhấn Pause bất cứ lúc nào” rồi mặc định hoạt động. Đặt **contingency** gồm backend mitigation và kênh support.

### 11.8. Quan sát sau khi tăng pha

Ở mỗi checkpoint, ghi:

~~~text
release_id / version/build
phased release state observed in ASC
decision timestamp UTC / operator
store availability by relevant territory
active installed new-build cohort / feature exposure
crash/hang/data/API signals with denominators/freshness
open P0/P1, known P2/P3 and dispositions
next checkpoint and stop conditions
~~~

**Không** dùng dãy phần trăm của ASC làm mẫu số crash-rate; dùng **actual exposed users/sessions** theo nguồn telemetry được phép và có định nghĩa.

## 12. Feature flags và backend kill switch không thay phased release

### 12.1. Hai cơ chế kiểm soát hai việc khác nhau

| Công cụ | Kiểm soát chính | Không đảm bảo |
| --- | --- | --- |
| ASC phased release | Tốc độ một luồng automatic updates | Cấm user manual update |
| Manual/scheduled availability | Thời điểm bản được phát public | Mọi máy cài đúng phút |
| Feature flag | Bật/tắt một code path đã có trong app | Offline devices nhận cờ ngay |
| Backend kill switch | Chặn/giảm API operation từ server | Xóa code client đã phân phối |
| Compatibility API | Client versions cũ/mới tiếp tục làm việc | Không có bug trong local migration |
| Roll-forward hotfix | Phân phối bản sửa có build mới | Tức thì thay app trên mọi máy |

Phải thiết kế thành **defense in depth**, không đặt một lớp làm điều kiện duy nhất bảo vệ dữ liệu.

### 12.2. Default-off khi tính năng rủi ro cao

Ví dụ bản 3.2.0 đưa code nén ảnh mới nhưng feature **chưa bật**:

~~~swift
struct FeaturePolicy: Sendable {
    let photoPipelineV2Enabled: Bool
}

func shouldUseNewPhotoPipeline(
    policy: FeaturePolicy?,
    authenticated: Bool
) -> Bool {
    guard authenticated else { return false }
    return policy?.photoPipelineV2Enabled == true
}
~~~

Mẫu chỉ minh họa **quy tắc safe default**, không là production client với authz. **Không dùng flag UI để cấp quyền server**; backend phải xác thực session, tenant và quyền. Đồng thời, khi offline flag stale, phải quyết định flow nào được phép an toàn và **không mất staged files** nếu client quay về pipeline cũ.

### 12.3. Flag update có thể trễ

Thiết bị offline 12 giờ có thể dùng **cached flag**. Một kill switch trên server có thể từ chối API mới ngay với requests online, nhưng không ngăn một code path local được chạy ở thiết bị hoàn toàn offline. Nếu lỗi có thể **xóa ảnh offline**, phải sửa client để không dọn file trước ACK và có **safe fail-closed defaults/lease rules**, không hứa remote flag vô hiệu hóa code nguy hiểm tức thời.

### 12.4. Phải có kill-switch runbook

Mỗi feature flag quan trọng có:

- Owner, phạm vi tenant/OS/build khi được hỗ trợ.
- Semantics khi flag missing/expired/offline.
- Thời gian/điều kiện propagation **không bảo đảm tức thì**.
- Chỉ số phải xem sau tắt.
- Dữ liệu đã tạo theo schema/operation mới sẽ đọc lại ra sao?
- Restore path/incident owner.
- Log audit ai thay cờ và khi nào.

Không đặt một cờ `disable_all_auth_check` để sửa lỗi nhanh; đó là security risk. Kill switch nên **giảm chức năng nguy hiểm nhưng giữ dữ liệu an toàn**, không bỏ authorization.

### 12.5. A/B feature rollout khác store phased release

Một A/B experiment có thể chọn user theo account/feature exposures; ASC phased automatic updates chọn luồng phân phối store, **không do team trực tiếp quyết định từng user**. Nếu cần so A/B trong cùng build, dùng experiment/feature flag có assignment, consent và telemetry hợp lệ; không giả Apple phased buckets là nhóm thí nghiệm random có thể được join vào server.

### 12.6. Rủi ro double rollout

Nếu cùng lúc bật:

1. Phased update từ chặng 1 lên chặng 2.
2. Feature flag từ 10% lên 50%.
3. Backend API migration.

thì khó phân biệt regression do thay đổi nào. Nên **stagger changes**, ghi release/config/deployment events và tạm đóng băng thay đổi không cần thiết quanh các checkpoint critical. Không phải lúc nào cũng có thể freeze toàn hệ thống; quan trọng là có **timeline để quy nguyên nhân**.

### 12.7. Feature flag không che thiếu App Review/metadata

Một feature được giấu trong binary vẫn phải tuân App Review, privacy disclosures và content policy áp dụng. Không dùng flags để cố tình lách review hoặc làm khác đáng kể trải nghiệm reviewer so với người dùng. Khi tính năng mới có tác động tới thu thập dữ liệu, quyền truy cập hoặc mua hàng, cần kiểm **disclosure/compliance theo ứng dụng thực**.

## 13. Backend compatibility khi nhiều phiên bản iOS chạy song song

### 13.1. Điều không thể tránh: client cũ còn hoạt động

Khi version 3.2.0 bắt đầu phased update, **3.1.4 vẫn hoạt động** trên nhiều máy. Một số app có thể bị chặn cập nhật bởi OS tối thiểu, người dùng trì hoãn hoặc đang offline. Backend phải:

- Giữ protocol contract cho các client trong **support window**.
- Phân biệt new optional fields với breaking changes.
- Giữ API authz/resource permissions nhất quán.
- Định nghĩa feature-flag/schema capability có thể thương lượng.
- Không gỡ API v2 chỉ vì đã mở App Store update dùng API v3.
- Theo dõi actual old-client usage trước sunset.

Phased release **tăng khoảng thời gian co-existence**, chứ không giải quyết nó.

### 13.2. Ma trận tương thích cụ thể

| Installed app | Local schema | Backend api-v2 | Backend api-v3 | Decision/notes |
| --- | --- | --- | --- | --- |
| 3.1.4 (790) | 14 | **Phải hỗ trợ** theo policy | Chỉ khi client hiểu | Giữ old flow |
| 3.2.0 (812) | 15 | Optional fallback đã test | **Phải hỗ trợ** | Tính năng mới theo flag |
| 3.2.1 hotfix (813) | 15 | Theo chiến lược sửa | Phải hỗ trợ | Không giả đã build |
| TestFlight beta đã migrate | 15/experimental | Kiểm đường ra khỏi beta | Theo beta contract | Tránh downgrade dữ liệu |

Các ô “phải hỗ trợ” là **giả định product policy của case**, không có nghĩa API v2/v3 có format chuẩn. Trong thực tế, mapping phải dựa trên backend contract, version negotiation và time-to-sunset đã được duyệt.

### 13.3. Tương thích theo tính năng thay vì dựa hoàn toàn vào số build

Một HTTP header `X-App-Build: 812` giúp diagnostics, nhưng client có thể giả. Backend **không cấp quyền** dựa trên số build, cũng không giả hai client cùng version luôn có cùng capabilities nếu feature flags khác.

Ví dụ domain model:

~~~text
request capability:
  photo_upload_protocol = v3
  supports_idempotency_key = true
  media_staging_format = original_plus_preview

backend:
  validates authenticated account/tenant/resource ownership
  validates payload schema
  enforces idempotent operation ledger
  responds with supported protocol/explicit errors
~~~

Đây là **schema minh họa**; với tính năng nhạy cảm hoặc giao dịch, backend phải xác minh capabilities/versions theo cơ chế đáng tin và vẫn áp policy authorizations riêng.

### 13.4. Expand-and-contract API migration

Quy trình an toàn:

1. **Expand:** backend triển khai v2 + v3, giữ được clients cũ.
2. **Instrument:** thêm metrics/error IDs cho v3 và deprecation countdown cho v2.
3. **Deploy app candidate:** TestFlight, rồi public update/phased nếu phù hợp.
4. **Observe:** actual v2/v3 traffic theo khách và hành vi, không chỉ app download count.
5. **Contract:** chỉ loại v2 khi policy/support window, người dùng/khả năng offline và cách xử lý lỗi đã được duyệt.

**Đừng** release backend breaking change vào đúng phút marketing nếu chưa có rollback/data strategy; ứng dụng cũ có thể tiếp tục hoạt động hàng tháng.

### 13.5. Service flags và compatibility guard

Một flag bật image-v2 trên backend cần:

- App có khả năng hiểu response protocol.
- Session/tenant hợp lệ.
- Dữ liệu image original đã được staging bền trước worker.
- Retry behavior idempotent và phục hồi sau process death.
- Backend có thể từ chối payload không hỗ trợ bằng lỗi an toàn.
- Old clients vẫn có cách sync theo protocol cũ.

**Không** chỉ kiểm “server trả 200 cho client 812” rồi tuyên bố tương thích; phải thử HTTP timeout, partial upload, duplicate request, credential expiry và lost ACK.

### 13.6. Khi backend đã triển khai tính năng nhưng app review trễ

Nếu server đã sẵn sàng v3 nhưng App Review chưa xong:

- Giữ v2 available cho old clients.
- Giữ feature-v3 default-off hoặc chỉ bật cho sandbox/TestFlight accounts theo đúng authz.
- Không gửi notification bắt người dùng mở flow mà app 3.1.4 không hiểu.
- Không xóa DB rows/fields v2 đang cần.
- Có cách đổi thông điệp marketing mà không nói app đã phát.

### 13.7. Khi app update nhanh hơn backend

Nếu người dùng chủ động Update ngay khi release public nhưng backend v3 chưa sẵn sàng, họ có thể lỗi trước nhóm automatic rollout. Do đó **backend compatibility phải sẵn sàng trước public availability**, không phải trước “chặng 20%”. Đây là lý do phased update **không bảo vệ deployment phụ thuộc server** khỏi manual update.

### 13.8. Đường thoát khi API/feature v3 hỏng

Ưu tiên:

1. Server-side mitigation chặn v3 mới **theo protocol đúng** khi an toàn.
2. App fallback có kiểm tra dữ liệu/owner/ACK, không làm mất originals.
3. Store pause phased updates khi quyền/trạng thái cho phép để giảm phơi nhiễm mới.
4. Roll-forward hotfix cho devices đã cài nếu lỗi nằm trong client.
5. Tiếp tục support old clients và đánh giá dữ liệu cần khôi phục.

Một fallback không được **tự xóa outbox v3** để ép sync lại theo v2 khi đó là dữ liệu chưa được gửi.

## 14. Migration và dữ liệu offline: release timing không giải quyết lỗi bền vững

### 14.1. Thế nào là dữ liệu cần giữ?

Với ứng dụng hiện trường, **biên bản, ảnh gốc staged và outbox operation** là dữ liệu người dùng có thể mất vĩnh viễn nếu app xóa trước server ACK. Trong khi đó **thumbnail cache** có thể được dọn và tái tạo. Hai loại file không được chung chính sách xóa chỉ vì chúng đều nằm trong sandbox.

### 14.2. State machine ảnh gốc

~~~text
CAPTURED
  -> STAGED_DURABLY
  -> PENDING_UPLOAD
  -> RETRYING_ON_NETWORK_FAILURE
  -> ACKED_BY_SERVER_FOR_SAME_OPERATION_AND_OWNER
  -> ELIGIBLE_FOR_CLEANUP_BY_POLICY
~~~

Không được chuyển `PENDING_UPLOAD → CLEANUP` chỉ vì HTTP request đã kết thúc không ném exception; **mất ACK sau server commit** khác **upload chưa commit**. Backend ledger và client idempotency key phải xác nhận cùng operation.

### 14.3. Fixture 42/8 trước update

~~~text
Installed:
  version=3.1.4, build=790
  local_schema=14
  account=INSPECTOR-A
  tenant=TENANT-NORTH
  records=42
  staged_original_photos=8
  recordId=INSP-IOS-320
  operationId=OP-IOS-320-1
  operationState=PENDING
  serverAck=NONE
~~~

Sau over-install version 3.2.0 (812) trên **cùng Bundle ID/signing/update path**, migration 14→15 phải giữ đầy đủ **42 records, 8 files, ownership và operation ID** trước ACK. App Store có thể update thành công về distribution nhưng migration vẫn hỏng; do đó **test dữ liệu là release gate độc lập**.

### 14.4. Core Data/SwiftData/SQLite migration

Tùy persistence stack:

- Có **schema version**/model migration plan độc lập marketing version.
- Đảm bảo dữ liệu có thể đọc sau migration hoặc có recovery strategy.
- Dự trù disk-space/incomplete migration/power loss.
- Kiểm file protection và sandbox paths.
- Không dùng “drop DB and recreate” khi có unsynced user data.
- Nếu thêm mandatory fields, có default/migration logic, không ép old data bị bỏ qua.

**Không** gọi downgrading binary 3.2.0→3.1.4 là rollback dữ liệu an toàn: schema 15 có thể không tương thích schema 14. Vì vậy incident plan thường cần **roll-forward repair**.

### 14.5. Background URLSession và BGTaskScheduler

iOS quản background task execution theo ngân sách/điều kiện OS; app không được hứa một giờ thực thi cố định. Khi chuyển phiên bản:

- Background transfer identifiers và completion handling phải tương thích.
- Task state/outbox IDs phải bền; không tạo duplicate upload chỉ vì app restart.
- Session/account ownership phải được kiểm trước khi gửi/cập nhật UI.
- Khi OS hủy/gián đoạn task, lưu trạng thái retryable.
- Nếu user force quits hoặc không có mạng, dữ liệu không được tự xóa vì “quá hạn upload”.

Kiểm trên physical devices và release-like environment thích hợp; simulator/foreground happy path không chứng minh mọi OS background policy.

### 14.6. Test mất ACK

Thiết kế hai trường hợp:

1. Server **chưa commit**, client timeout: giữ operation, retry theo policy.
2. Server **đã commit** nhưng ACK response bị mất: retry cùng `OP-IOS-320-1`, backend trả canonical result, **không tạo hai biên bản/two charges/two uploads**.

Không coi việc SDK crash logs ghi `upload_success=true` là chứng cứ ACK có thẩm quyền. Cần backend ledger và client DB states.

### 14.7. Một ảnh bị mất là P0 nếu không thể khôi phục

Nếu sau update số ảnh giảm **8→7** trong khi server chưa ACK, dữ liệu synthetic cho retention 87,5%. Đội không được chấp nhận bằng threshold 95% crash-free. **Data integrity là invariant bắt buộc**, cần investigate, fix, target QA và ngăn phát thêm.

### 14.8. Thiết bị offline lâu có thể không nhận mitigation

Trong phased release, người đã cài 3.2.0 rồi offline 3 ngày vẫn chạy binary 812 và cached flags cũ. Server có thể dừng endpoint v3 nhưng không làm file local tự khôi phục nếu app cleanup đã chạy. Thiết kế:

- Không xóa original trước ACK.
- Có safe offline defaults.
- Khi reconnect, reconcile state từ ledger/canonical server.
- Cảnh báo UX nếu operation không thể đồng bộ mà **không phá data**.
- Có support/recovery path nếu file đã biến mất.

### 14.9. Đừng bắt người dùng gỡ app để sửa

Gỡ cài đặt có thể làm mất sandbox và pending data. Một chỉ dẫn “uninstall/reinstall để reset” là **không an toàn** khi users còn offline drafts. Nếu bắt buộc reset, cần kiểm đã backup/sync theo quyền, informed consent và recovery strategy. Không coi việc app fresh install chạy tốt là bằng chứng over-install an toàn.

### 14.10. Chọn checkpoint theo data exposure

Phased stage 1 có thể nhận ít users nhưng mỗi user có hàng trăm ảnh pending; một sự cố cleanup có ảnh hưởng lớn. Dashboard phải xem:

- Số **users/operations/bytes** đang pending trước và sau update khi privacy cho phép.
- Staged original presence/integrity checks của QA.
- Upload ACK rate và duplicate conflict.
- Schema migration failures.
- Account logout/owner-change incidents.

Không lấy số installs làm mẫu số duy nhất cho một lỗi phụ thuộc **số biên bản/ảnh**.

## 15. Quyền, tài khoản và dữ liệu nhạy cảm khi rollout

### 15.1. User/tenant permission không do store version cấp

Trong case, `INSP-IOS-320` thuộc **INSPECTOR-A / TENANT-NORTH**. User B ở TENANT-SOUTH không được xem hoặc sửa biên bản A, dù cả hai cài cùng version hoặc B báo build 812.

Backend phải xác minh **session + tenant + resource ownership**, không tin một trường `X-App-Version`, Bundle ID do client gửi hoặc cờ `isBetaTester`.

### 15.2. Late callback sau account switch

Kịch bản:

1. A mở màn ảnh, bắt đầu upload.
2. App được background, response bị trì hoãn.
3. A logout, B login.
4. Callback cũ của A quay về.
5. UI/cache/outbox của B **không** nhận A data hoặc dùng B token để tiếp tục A operation.

Một crash do UI state bị dispose và một silent data leak có thể cùng xuất hiện; sửa bằng cách `try?` bỏ qua exception **không bảo vệ quyền**. Cần session revision/owner-aware cancellation và server authz.

### 15.3. Apple Account/storefront không bằng user identity

Người cài app qua Apple Account/storefront có thể đăng nhập ứng dụng bằng user account khác, di chuyển quốc gia hoặc dùng family-shared device. **Không** dùng storefront country hoặc Apple Account metadata làm tenant authorization; backend phải dựa hệ thống định danh riêng và entitlement đã được xác minh phù hợp.

### 15.4. Mua hàng/thuê bao trong phát hành theo giai đoạn

Nếu app có IAP/subscriptions:

- Store products và transaction verification phải gắn **đúng ASC app/product identity**.
- Server-side entitlements không được cấp vì client báo `3.2.0`.
- Thử restore/renew/refund và grace/expiry ở both old/new clients nếu flow thay đổi.
- Store phased update không đồng nghĩa sản phẩm IAP chỉ có thể mua bởi “cohort được chọn”.
- Khi phát hành hotfix, không làm mất local cache quyền trong offline window nếu policy cho phép.

Nếu có lỗi thanh toán hoặc mở nhầm entitlement, coi là high-severity/mandatory gate tùy hậu quả, không chờ crash rate tăng.

### 15.5. Crash/analytics không được làm lộ thông tin thật

Logs có thể chứa deep-link URLs, server error bodies, file paths, account IDs, image metadata hoặc GPS. Chỉ ghi **enum/safe error code, version/build, OS/device class** cần cho phân tích; không gửi access token, ảnh hiện trường, email/OTP hoặc raw database vào MetricKit/SDK logs. Khi cần correlation, dùng ID ngẫu nhiên, scope/TTL và RBAC phù hợp.

### 15.6. Consent/collection coverage

Một số diagnostic/analytics sources phụ thuộc user choice, permissions, device settings hoặc SDK opt-in; **missing telemetry không là zero issues**. Tuân thủ App Privacy disclosures, vùng pháp lý và privacy policies phù hợp; không ép thu dữ liệu trái kỳ vọng chỉ để có crash metrics đẹp.

### 15.7. Release theo vùng không là kiểm soát dữ liệu

Nếu business muốn chỉ nhân viên ở vùng A dùng tính năng, **không dùng App Store territories hoặc phased percentage** làm bảo đảm quyền. Người dùng ở store vùng khác có thể di chuyển, thiết bị đã cài tiếp tục hoạt động và backend có thể phục vụ toàn cầu. Authorization, data residency và legal compliance phải được thiết kế **ở backend/storage/network layers** có kiểm toán.

### 15.8. Điều kiện dừng theo bảo mật

**Không mở rộng** khi có evidence B đọc được A data, unauthenticated mutation, token leak, purchase entitlement bypass hoặc mất original không thể khôi phục. Chỉ một báo cáo có chứng cứ đáng tin cũng cần **incident triage và containment**, không yêu cầu phải đủ 1%/5% sample rồi mới xử lý.

## 16. Phân công vai trò và vận hành release window

### 16.1. Bảng trách nhiệm

| Vai trò | Trách nhiệm | Evidence cần ký |
| --- | --- | --- |
| Release manager | Tổng thể thời điểm, release gate, tradeoffs | GO/NO GO and schedule |
| ASC operator | Chọn đúng app/version, manual/automatic/phased settings | Store state/action audit |
| iOS lead | Bundle/build, signing, archive, migrations/lifecycle | Artifact hash, app tests |
| QA lead | TestFlight, devices, old-data/regression tests | Targeted test matrix/report |
| Backend lead | v2/v3 compatibility, kill switch, ledger | API/rollback readiness |
| SRE/on-call | Monitoring, incident containment, reliability | Alerts/dashboards/runbook |
| Security/privacy | Authz, logs/consent, entitlements, sensitive data | Mandatory security approval |
| Data owner | Schema 14→15, pending originals, recovery | Data integrity checklist |
| Support | Hướng dẫn người dùng, tickets, known issues | Support readiness |
| Marketing/product | Embargo, announcement, release notes, territories | Communications plan |

Không nhất thiết mỗi vai trò là một người; trong team nhỏ có thể kiêm nhiệm, nhưng các **trách nhiệm/approvals quan trọng** phải có người được chỉ định, và người thao tác ASC có quyền thực tế.

### 16.2. Release bridge / command timeline

Trong khoảng trước/sau manual trigger:

~~~text
T-24h:  review status / backend compatibility / on-call coverage
T-6h:   validate final archive, store record, data regression, flags
T-1h:   mandatory GO/NO GO with owners
T0:     authorized release action if eligible
T+...:  verify availability in target storefronts
T+...:  measure actual new-build active sessions and feedback
T+...:  decide pause/continue according to verified evidence
~~~

Các mốc `T+...` **cố tình không cam kết khoảng phút**: store propagation, App Review, user adoption và telemetry ingestion không deterministic. Đội thiết lập review cadence thực tế theo rủi ro/app traffic; không áp dụng ví dụ như SLA Apple.

### 16.3. Mẫu GO/NO GO decision record

~~~yaml
release_id: fieldinspection-ios-3.2.0
bundle_id: com.example.fieldinspection
marketing_version: "3.2.0"
build_number: "812"
expected_asc_app_record: asc-fieldinspection-prod
review_state: "MUST_BE_QUERIED"
planned_release_utc: "2026-12-18T02:00:00Z"
release_strategy: "MANUAL_PLUS_PHASED_UPDATE_IF_ELIGIBLE"
artifact_sha256: "MUST_BE_MEASURED"
backend_compatibility: "NOT_RUN"
offline_integrity: "NOT_RUN"
security_review: "NOT_RUN"
crash_and_hang_baseline: "NOT_OBSERVED"
on_call_owner: "NOT_ASSIGNED"
go_no_go: "BLOCKED_EXAMPLE_ONLY"
~~~

Đây là hồ sơ synthetic. **Không** gửi file này vào App Store Connect hoặc coi đã có approval. Trong thực tế, mọi giá trị tạm, quyền và trạng thái phải được kiểm từ **hệ thống thật**.

### 16.4. Truyền đạt quyết định theo evidence

Mẫu giao tiếp nội bộ có thể có:

~~~text
Decision: HOLD release 3.2.0 (812).
Reason: pending original regression 7/8 before server ACK.
Scope: public release / phased expansion not approved.
Mitigation: leave backend v2 compatible; keep photo-v2 default-off.
Next step: fix + signed new candidate + old-data retest.
Owner: release manager + data/mobile leads.
Customer communication: not "available now"; update plan after verification.
~~~

Chỉ báo “đang xử lý” cho người dùng khi chưa thể cung cấp timeline chính xác; không hứa rollout sẽ diễn ra vào ngày cụ thể khi evidence chưa đủ.

### 16.5. Đừng giao cho một người theo dõi mọi nơi

ASC operator có thể thấy phased status nhưng không nhìn thấy backend ledger. Backend lead có thể thấy upload ACK nhưng không thấy App Store availability. QA nhìn thấy TestFlight repro nhưng không nắm mọi device telemetry. Một **release bridge** cần cơ chế trao đổi các bằng chứng với timestamp/owner rõ, không tập trung toàn quyền/keys vào một bảng chat không kiểm soát.

### 16.6. Thay đổi sau approval phải re-gate

Nếu store build không đổi nhưng backend deployment/remote config/entitlement policy đổi, cần đánh giá **delta risk** và chạy lại tests liên quan. Nếu final IPA được thay, **artifact/QA provenance** phải được tạo lại, tùy quy trình có thể cần submit/review mới. Không dùng approval của file/behavior khác để bảo đảm candidate mới.

### 16.7. Sau phát hành phải tiếp tục chăm sóc users cũ

Support cần biết user đang dùng 3.1.4 hay 3.2.0, pending data và cách cập nhật an toàn; backend không được cắt API v2 ngay. Khi hotfix ra đời, QA phải thử từ **cả bản cũ lẫn bản lỗi đã cài**, vì database schema/feature flags có thể khác. Phased release chỉ là **quản lý tốc độ tiếp xúc mới**, không thay chính sách support/version lifecycle.

## 17. Incident response: pause, remove availability và roll-forward

### 17.1. Ba hành động dễ bị nhầm

1. **Pause phased automatic updates:** khi được ASC hỗ trợ, giảm/hạn chế luồng tiếp tục tự cập nhật theo cơ chế rollout, **không** gỡ binary khỏi máy đã cài và **không** bảo đảm chặn manual Update.
2. **Điều chỉnh availability/remove from sale:** tác động khả năng **tải/mua qua store** theo chính sách và territory, không tự thu hồi ứng dụng đang chạy trên thiết bị.
3. **Tắt tính năng bằng backend/remote config:** tác động **hành vi tính năng/API**, không thay bytes của app; offline devices và cached flags có thể chưa nhận lệnh.

Khi xử lý incident, phải chọn **mục tiêu containment**: ngăn tải mới, ngăn auto-update thêm, hạn chế một feature nguy hiểm hoặc xử lý server data. Không giả một thao tác giải quyết tất cả.

### 17.2. Phát hiện sự cố trên 3.2.0 sau public availability

Giả lập: store đã khả dụng, **400 active users** mở 3.2.0, **8 users gặp fatal** và **1 staged original bị xóa trước server ACK**. Release manager muốn pause phased rollout.

**Hành động ưu tiên:** đánh dấu **P0 data integrity**, ngăn mở rộng exposure nếu quyền/trạng thái cho phép, kiểm remote flag/backend behavior và thiết kế bảo toàn dữ liệu trên máy đã cài. Không chờ một ngưỡng crash-rate mới xử lý.

### 17.3. Phần không thể hoàn tác

Những thiết bị đã cài 3.2.0:

- Có thể đã migrate schema 14→15 hoặc có outbox protocol v3.
- Đã nhận binary build 812; vẫn được người dùng mở dù phased release tạm dừng.
- Không thể dựa vào một nút ASC để tự hạ về 3.1.4.
- Có thể đã tạo/sửa dữ liệu không được 3.1.4 đọc an toàn.

Cần **roll-forward update/hotfix** và/hoặc server-side mitigation an toàn, không thiết kế runbook “pause → tất cả máy revert”.

### 17.4. Tạm dừng mà không phá chức năng cũ

1. Đóng feature flag theo **safe semantics** đã QA, không loại bỏ outbox v3.
2. Giữ backend v2/v3 compatibility cho app cũ/mới.
3. Đảm bảo client vẫn **không xóa staged files** khi chưa ACK kể cả khi offline với cached flag.
4. Dùng UX thông báo “đang chờ” thay vì “Done” trước canonical ACK.
5. Chặn chỉ thao tác server gây mất dữ liệu, không tắt authentication/authorization.

Nếu client code đã xóa ảnh offline, **server kill switch không thể khôi phục file đã mất**. Mở incident recovery và đánh giá ảnh hưởng thay vì tô status PASS.

### 17.5. Roll-forward hotfix

Một candidate `3.2.1 (813)` cần:

- Source fix và regression tests.
- Correct Bundle ID/App ID/signing/entitlements.
- Archive/IPA hash, dSYM/symbol provenance.
- App Review/submission theo quy trình; không giả “hotfix được duyệt ngay”.
- Compatibility từ **3.1.4/schema14 → 3.2.1** và **3.2.0/schema15 → 3.2.1**.
- Backend old/new/feature flag, offline queue và authz negative tests.
- Release notes/support guidance phù hợp.

**Không** tuyên bố hotfix 813 “đã phát” khi còn trong ví dụ; nó chỉ là ứng viên trong kế hoạch.

### 17.6. Expedited review không phải SLA

Trong tình huống nghiêm trọng, Apple có quy trình yêu cầu review khẩn cấp khi đáp ứng điều kiện. Tổ chức cần tra **eligibility/thủ tục chính thức** và cung cấp lý do/evidence trung thực; **không** giả request sẽ được chấp thuận hoặc xử lý trong một số giờ cố định. Trong khi chờ, ưu tiên backend mitigations và support đã QA.

### 17.7. Phased release đã hoàn tất hoặc không thể pause

Nếu không thể pause vì stage đã xong hoặc giới hạn pause:

- Không lặp automation vô hạn.
- Ghi ASC state và giới hạn thực.
- Dùng backend mitigation an toàn khi có.
- Chuẩn bị hotfix/data remediation/support.
- Nếu cần đổi store availability, đánh giá hậu quả với legal/product; **không giả điều đó thu hồi máy đã cài**.

Một incident plan tốt **không phụ thuộc duy nhất nút Pause**.

### 17.8. Số installs tăng không nhất thiết là lỗi

Nếu marketing kêu gọi bấm Update ngay ở chặng đầu, số manual updates có thể vượt automatic theoretical count; cần kiểm actual installed build/cohorts và crash/hang/data signals. Không pause chỉ vì “1% mà thấy 500 installs” khi hai khái niệm khác nhau, nhưng phải **đánh giá capacity/backend/support** cho lượng người tiếp xúc thật.

### 17.9. Dữ liệu chưa đủ vẫn có thể phải hành động

8/400 affected users là snapshot mô phỏng, chưa chắc telemetry đủ mới nhất. Với P1 phải điều tra sample/ingestion/OS mix; với **confirmed P0 data loss** phải containment mà không đợi sample size. Chưa có fatal event không phủ định một lỗi dữ liệu không crash.

### 17.10. Sau incident

Postmortem gồm:

~~~text
first_detection_utc / impacted build and territories
observed auto/manual adoption sources and uncertainty
crash/hang/data/security impact
phased state and authorized operator actions
feature flag / backend deployment timeline
client migration and recovery implications
fixed build, review, availability timestamps
preventive regression tests, owners and due dates
~~~

Không ghi raw PII, signing keys hoặc access tokens vào postmortem public; link evidence có quyền.

## 18. Kế hoạch kiểm thử trước, trong và sau phased rollout

### 18.1. Trước App Review

- Final release-like archive được QA trên **target devices/OS**.
- Main Bundle ID, extension identifiers/signing/capabilities đúng.
- Privacy/permissions/consent/IAP restore (nếu có) được test.
- App cold start, scene lifecycle, App Groups/Keychain, Universal Links.
- Migration schema14→15 với data/offline queue.
- Background tasks/network/ACK-loss và account switch.
- Crash/hang logs/dSYM mapping đủ chẩn đoán.
- Review notes/test account/screenshot metadata chính xác.
- Backend v2/v3 compatibility sẵn.

**Không** dùng TestFlight UI smoke vài phút để thay toàn bộ old-data tests.

### 18.2. Sau approval, trước trigger

- Query actual ASC review/build status.
- Reconfirm release mode/date, territories và phased eligibility.
- Check backend/dependencies thay đổi kể từ QA.
- Data/security/product owners duyệt.
- On-call/support/marketing có lịch UTC và backup.
- Verify feature flags safe defaults.
- ASC operator có đủ quyền, chọn đúng app/version.
- Đặt checkpoint và stop conditions.

Nếu approved nhưng data test FAIL, **không bấm release**. App Review approval không thay quyết định sản phẩm.

### 18.3. Sau khi Store cho phép tải

Thu:

1. Store availability verified từ storefronts trọng yếu.
2. Version/build thực được cài trên QA devices qua Store.
3. New-build active users/sessions/feature exposures.
4. Crash/hang/termination diagnostics và freshness.
5. Backend auth, purchase, media ACK, migration errors.
6. Feedback/support theo build/timestamp.
7. Unknown/ingestion latency và evidence gaps.

**Không gọi đã phân phối hết** khi chỉ có store availability.

### 18.4. Trong các chặng phased rollout

Mỗi checkpoint:

~~~text
Query store phase/status and pause limits.
Measure actual new-build active cohorts and freshness.
Check P0 security/data and P1 core functionality.
Compare crash/hang by build, OS, model, exposure.
Check API v2/v3, outbox ACK and duplicate rate.
Review manual uptake and marketing announcements.
Authorize continue / hold / pause / fix with audit trail.
~~~

Không tự động tăng exposure vì lịch bảy chặng minh họa khi số liệu báo P0, cũng không giả team có thể tùy chỉnh **mọi phần trăm từng chặng** Apple cấp.

### 18.5. Test QA về paused state

Trong mock/test workflow:

- Paused state **không** đồng nghĩa manual updater bị block.
- Installed new-build users vẫn có backend support.
- Feature flag mitigation không xóa dữ liệu.
- Runbook không yêu cầu downgrade binary.
- Support trả lời đúng thông tin.
- Resume ghi timestamp/owner/ASC evidence.

**Không bấm Pause trên app production chỉ để chạy QA**; dùng mô phỏng/authorized environment và thực thi thật theo release/incident approval.

### 18.6. Test lịch quốc tế

Chạy unit/integration tests cho:

- UTC ↔ `Asia/Ho_Chi_Minh`.
- Daylight saving tại zones có DST.
- Approval trễ hơn scheduled earliest time.
- Không gửi “live now” khi chưa verify availability.
- Operator handover đúng timezone.

Code ứng dụng hiển thị timestamp **có timezone**; backend cron và ASC release timeline có sources of truth độc lập.

### 18.7. Test một vùng chưa thấy bản mới

Kiểm ASC territory availability, Apple Account storefront của QA device, propagation/cache, app record và version. Không sửa bằng đổi Bundle ID/giả storefront; duy trì backend compatibility và thông báo theo evidence.

### 18.8. Exit criteria sau rollout

- Store release/phased states thực đã ghi.
- Đủ observation window và feature exposure theo policy.
- Không open mandatory P0/P1.
- Crash/hang/business-error metrics có scope rõ.
- Old/new clients và dữ liệu offline được bảo vệ.
- Incident/runbook/owner/post-release support tiếp tục sẵn.

**100% phased stage theo portal không chứng minh mọi thiết bị đã cài hoặc app không còn lỗi**; nó chỉ phản ánh trạng thái rollout của cơ chế Store.

## 19. Hai mươi bốn phản mẫu khi lên lịch và phát hành iOS

### 19.1. “Đã upload IPA là app đã lên Store”

**Sai:** upload còn processing/review/metadata/approval/trigger/propagation. **Thay thế:** theo dõi từng trạng thái, gắn evidence cho đúng version/build.

### 19.2. “App Review đảm bảo xong đúng giờ”

**Sai:** thời gian review có biến động và có thể cần phản hồi. **Thay thế:** buffer, contingency plan, manual gate và truyền thông trung thực.

### 19.3. “Automatic release nghĩa tự động chia 1%”

**Sai:** thời điểm release và cơ chế phased automatic updates là hai lựa chọn khác nhau. **Thay thế:** cấu hình/kiểm từng chức năng riêng.

### 19.4. “Scheduled date là giờ Store hiển thị chính xác trên mọi máy”

**Sai:** earliest eligible condition/processing và storefront propagation. **Thay thế:** UTC plan + actual availability check.

### 19.5. “Chỉ 1% người dùng có thể cài ở chặng đầu”

**Sai:** user-initiated downloads/updates có thể nhận bản mới. **Thay thế:** phân biệt automatic reference fraction với actual adoption.

### 19.6. “Phased release để phát app lần đầu”

**Sai:** cơ chế này thường áp dụng cho **updates phù hợp**, không thay release strategy initial app. **Thay thế:** kiểm eligibility của từng app/version.

### 19.7. “Pause sẽ gỡ binary khỏi thiết bị”

**Sai:** pause giới hạn luồng phát tiếp, không uninstall/downgrade. **Thay thế:** mitigation, support, roll-forward hotfix.

### 19.8. “Pause bao nhiêu lần và lâu bao nhiêu cũng được”

**Sai:** Apple có giới hạn/trạng thái theo chính sách. **Thay thế:** kiểm UI/docs hiện hành và có fallback khi không pause được.

### 19.9. “Phased release chọn chính xác tenant nào được update”

**Sai:** Apple phân phối automatic updates theo cơ chế store, không theo server account. **Thay thế:** backend feature flags/authorization.

### 19.10. “Cứ tắt remote flag là mọi máy offline dừng tính năng ngay”

**Sai:** thiết bị offline có cached flags. **Thay thế:** fail-safe client logic, không dọn original trước ACK và server validation.

### 19.11. “Store country quyết định backend tenant rights”

**Sai:** storefront/account country không là authorization. **Thay thế:** server role/tenant/resource checks.

### 19.12. “App được approved thì migration chắc chắn an toàn”

**Sai:** App Review không kiểm toàn bộ old-data/offline fixtures. **Thay thế:** schema/migration/data integrity regression trên signed candidate.

### 19.13. “Có thể rollback bằng cách phát build cũ”

**Sai:** bản cũ/version/build ordering, App Review và schema mới có thể không tương thích. **Thay thế:** roll-forward repair + backend mitigation.

### 19.14. “Tăng phased nhanh khi chưa ai gửi ticket”

**Sai:** có thể chưa có exposure hoặc telemetry trễ. **Thay thế:** kiểm active build/feature usage, ingestion và observation window.

### 19.15. “Store 1% nghĩa 1% active users ở dashboard”

**Sai:** denominator automatic-update eligibility khác active users và manual update. **Thay thế:** giữ đơn vị/nguồn riêng.

### 19.16. “Một mức crash-free users có thể so với crash-free sessions”

**Sai:** mẫu số khác. **Thay thế:** so metrics cùng định nghĩa/source/cohort/kỳ đo.

### 19.17. “Mọi crash sources cộng lại thành tổng”

**Sai:** Organizer/MetricKit/crash SDK/support có thể trùng events và population. **Thay thế:** report theo nguồn/đơn vị, dedupe có quyền.

### 19.18. “Một lỗi mất ảnh có thể defer vì crash rate còn đẹp”

**Sai:** mất pending original là data integrity P0 khi không thể khôi phục. **Thay thế:** NO GO/pause và regression 8/8 trước ACK.

### 19.19. “Tắt API v2 khi bản 3.2.0 public”

**Sai:** người dùng bản cũ có thể sống lâu trong support window. **Thay thế:** expand-contract/backend compatibility.

### 19.20. “TestFlight PASS nghĩa production review và users đều ổn”

**Sai:** review/collection/population khác nhau. **Thay thế:** store evidence và post-release monitoring.

### 19.21. “Marketing có thể hô Update ngay mà phased vẫn luôn 1%”

**Sai:** manual update có thể vượt automatic reference. **Thay thế:** thống nhất soft launch hoặc chuẩn bị broad uptake.

### 19.22. “Sửa Info.plist sau QA mà không cần làm lại”

**Sai:** bytes/signing/provenance thay. **Thay thế:** rebuild, sign, inspect, retest và review quy trình submit.

### 19.23. “Có App Store version mới thì app cũ không còn”

**Sai:** offline, old OS, disable auto-update, storage limits. **Thay thế:** đo actual installed versions và duy trì backend v2.

### 19.24. “Một người nhấn Release là đủ, chẳng cần incident owner”

**Sai:** kỹ thuật, legal, support, data, security cần kiểm/ứng phó. **Thay thế:** owner/backup, approval và monitoring từng điểm.

## 20. Ma trận 64 ca kiểm thử lịch phát hành và rollout iOS

### 20.1. Cấu trúc bằng chứng một testcase

~~~text
test_id:
release_id, app_bundle_id, version/build:
signed_archive_or_ipa_hash:
environment: TestFlight / ASC mock / production authorized
device_os/storefront/territory/timezone:
precondition and action:
expected:
observed:
status: PASS | FAIL | BLOCKED | NOT_RUN | N/A
evidence_url_or_reference:
owner / reviewed_at:
~~~

Một **expected result** trong bảng **không phải kết quả đã chạy**. Đối với thao tác ASC thật, chỉ operator có quyền thực hiện theo phê duyệt. Negative tests “pause store” có thể test qua **mock operational model** thay vì can thiệp production để chạy QA.

### 20.2. Nhóm A — ASC lifecycle, timing và availability

| ID | Input/thao tác | Expected/Oracle | Scope |
| --- | --- | --- | --- |
| IOSR-01 | Đúng App Store Connect app record/Bundle ID | Exact production identity match | Store integrity |
| IOSR-02 | Archive 3.2.0/build 812 | Correct signing, entitlements, hash | Artifact |
| IOSR-03 | Upload hoàn thành nhưng build processing | Không gắn trạng thái published | ASC lifecycle |
| IOSR-04 | Metadata chưa đủ khi muốn submit | Block until required fields verified | App Review |
| IOSR-05 | Submission pending review | Release không tự được coi approved | Review |
| IOSR-06 | Manual release selected, review approved | Chỉ operator có quyền trigger | Manual |
| IOSR-07 | Automatic after approval selected | Release condition khác phased setting | Automatic |
| IOSR-08 | No-earlier-than có trong workflow | Earliest condition, không SLA thời gian | Scheduled |
| IOSR-09 | Approval xảy ra sau planned release | Reschedule, không công bố sai | Scheduling |
| IOSR-10 | Planned ICT 18/12/2026 09:00 | UTC = 18/12/2026 02:00 | Timezone |
| IOSR-11 | Operator timezone khác | Cùng UTC canonical instant, DST handled | Timezone |
| IOSR-12 | Store availability chưa quan sát được | Không gửi “live now” | Store |
| IOSR-13 | Storefront A thấy app, B chưa thấy | Territory/storefront evidence separate | Territory |
| IOSR-14 | App đã public, user chưa cài | Availability ≠ installed | Adoption |
| IOSR-15 | ASC không hỗ trợ setting dự kiến | BLOCKED hoặc chọn policy phù hợp, không invent | Capability |
| IOSR-16 | Build signing/Bundle ID sai sau QA | NO GO, rebuild/retest | Release |

### 20.3. Nhóm B — phased automatic updates, TestFlight, truyền thông

| ID | Input/thao tác | Expected/Oracle | Scope |
| --- | --- | --- | --- |
| IOSR-17 | Initial app version muốn phased update | Eligibility phải xác minh; không mặc định hỗ trợ | Phased |
| IOSR-18 | Update phù hợp bật phased rollout | State/selection thực được ghi | Phased |
| IOSR-19 | Chặng minh họa 1% trên nhóm 8.000 | Giá trị toán học 80, **không** là actual installs | Arithmetic |
| IOSR-20 | 500 manual updates ngày đầu | Không bị giới hạn bởi 80 tham chiếu | Manual uptake |
| IOSR-21 | Hai nhóm synthetic 80+500 tách biệt | Cộng lý thuyết = 580 | Arithmetic |
| IOSR-22 | Auto cohort chồng lên manual cohort | Không cộng mù, phải dedupe/ghi uncertainty | Sampling |
| IOSR-23 | User chủ động vào App Store bấm Update | Có thể tiếp cận bản public dù chưa auto-update | Availability |
| IOSR-24 | Phased status paused | Không gỡ installed app hoặc chặn mọi manual update | Incident |
| IOSR-25 | Phased status resumed | Store limits/owner/audit được kiểm | Operations |
| IOSR-26 | Pause limit đã đạt | Có containment/hotfix khác, không vòng lặp pause | Operations |
| IOSR-27 | Chặng tham chiếu đã đạt 100% | Không suy mọi máy đã update | Metrics |
| IOSR-28 | TestFlight build available | Không suy production App Review approved | Beta |
| IOSR-29 | Beta testers không đại diện population | Coverage gap/mix được ghi | Sampling |
| IOSR-30 | Marketing kêu gọi Update ngay | Manual uptake có thể tăng, điều chỉnh support | Communication |
| IOSR-31 | App availability ngoài vùng dự kiến | Điều tra ASC territory/storefront, không dùng phase geofence | Territory |
| IOSR-32 | Production feature bật theo tenant | Backend authz/flag độc lập store phased cohort | Feature rollout |

### 20.4. Nhóm C — crash, data, authz và compatibility

| ID | Input/thao tác | Expected/Oracle | Scope |
| --- | --- | --- | --- |
| IOSR-33 | 3.2.0 400 active, 8 affected users | Crash-free users = 98.00% | Metrics |
| IOSR-34 | 3.2.0 1.200 sessions, 20 crashed | Crash-free sessions ≈98.33% | Metrics |
| IOSR-35 | Baseline 2.000 active, 8 affected | Crash-free users = 99.60% | Metrics |
| IOSR-36 | Baseline 5.000 sessions, 15 crashed | Crash-free sessions = 99.70% | Metrics |
| IOSR-37 | Crash data đến muộn/opt-out | Ghi freshness/coverage, không giả 0 | Observability |
| IOSR-38 | Crash SDK vs Organizer vs MetricKit | Không cộng duplicated counts | Metrics |
| IOSR-39 | New build 120 old devices/6 affected | 5.00%, targeted device QA | Cohort |
| IOSR-40 | Old app 3.1.4/schema14 cập nhật 3.2.0 | Migration14→15 giữ 42 records | Migration |
| IOSR-41 | 8 staged originals trước ACK | Giữ 8/8 file gốc + checksums | Offline |
| IOSR-42 | Sau update còn 7/8 trước ACK | FAIL/NO GO | Integrity |
| IOSR-43 | Network timeout trước server commit | Retry same operation ID, no data loss | Networking |
| IOSR-44 | Server commit nhưng ACK mất | Idempotent ledger, no duplicate | Networking |
| IOSR-45 | Background URLSession interrupted | Durable state, owner-aware resume | Lifecycle |
| IOSR-46 | A logout, B login, callback A đến muộn | B không thấy A data | Security |
| IOSR-47 | B token dùng thử với OP của A | Backend DENY, no cross-tenant mutation | Authz |
| IOSR-48 | Backend api-v2 bị tắt khi users 3.1.4 còn | FAIL compatibility gate | Backend |

### 20.5. Nhóm D — flags, monitoring, quyết định và phục hồi

| ID | Input/thao tác | Expected/Oracle | Scope |
| --- | --- | --- | --- |
| IOSR-49 | Backend photo-v2 default-off | Không vô ý bật feature chưa QA | Feature |
| IOSR-50 | Offline device chưa nhận kill switch | Safe local default/retention, không kỳ vọng immediate disable | Feature |
| IOSR-51 | Thay flags và backend cùng lúc | Versioned audit/causal attribution | Change mgmt |
| IOSR-52 | P0 mất original từ một tester có evidence | Pause/NO GO/incident without threshold wait | Incident |
| IOSR-53 | Pause khi bản đã có trên máy | Không giả auto downgrade | Recovery |
| IOSR-54 | Hotfix 3.2.1 (813) được đề xuất | New signed candidate/review/QA, không giả đã published | Hotfix |
| IOSR-55 | Hotfix trên schema15 từ bản lỗi | Migration/update path vẫn an toàn | Recovery |
| IOSR-56 | Apple expedited review được yêu cầu | Không hứa approval trong N giờ | Review |
| IOSR-57 | P1 crash tăng nhưng sample nhỏ | Triage theo severity/coverage, không tự kết luận | Metrics |
| IOSR-58 | Support ticket không có version/build | NEEDS_INFO, không gán newest build | Support |
| IOSR-59 | ASC operator không có quyền pause/release | BLOCKED/escalate, không chia sẻ credentials | Governance |
| IOSR-60 | Release approved nhưng backend thay đổi | Re-gate dependency/compatibility | QA |
| IOSR-61 | App 3.1.4 vẫn active sau phase 100% | API/support compatibility vẫn tồn tại | Lifecycle |
| IOSR-62 | Testing metric/required evidence chưa có | BLOCKED/NOT_RUN, không tô PASS | Governance |
| IOSR-63 | Store live nhưng release notes claim sai feature | Correct communication, flag/embargo review | Product |
| IOSR-64 | Final release readiness decision | All mandatory evidence/owners PASS, incident plan ready | Release gate |

### 20.6. Trạng thái có ý nghĩa

| Status | Ý nghĩa | Có vượt mandatory gate? |
| --- | --- | --- |
| **PASS** | Quan sát và đối chiếu expected/actual trên đúng candidate | Có, trong phạm vi kiểm |
| **FAIL** | Có bằng chứng vi phạm invariant | Không |
| **BLOCKED** | Thiếu quyền store/test device/evidence bắt buộc | Không |
| **NOT_RUN** | Chưa thực hiện | Không |
| **N/A** | Kiến trúc không có bề mặt, đã ghi lý do | Không đếm thành PASS |
| **ACCEPTED_RISK** | Exception được phép theo policy, có owner/expiry | Không biến data/security P0 thành PASS |

**63/64 PASS vẫn NO GO khi IOSR-42 FAIL.** Quy trình phát hành không thể dùng “% test đạt cao” để bù mất ảnh gốc hoặc quyền sai tenant.

### 20.7. Unit test thuần tính toán

~~~swift
import XCTest

final class ReleaseMetricsTests: XCTestCase {
    func crashFreePercent(total: Int, affected: Int) -> Double? {
        guard total > 0, affected >= 0, affected <= total else {
            return nil
        }
        return 100.0 * Double(total - affected) / Double(total)
    }

    func testUsersVersusSessions() {
        XCTAssertEqual(crashFreePercent(total: 400, affected: 8)!, 98, accuracy: 0.001)
        XCTAssertEqual(crashFreePercent(total: 1_200, affected: 20)!, 98.33333, accuracy: 0.001)
        XCTAssertEqual(crashFreePercent(total: 2_000, affected: 8)!, 99.6, accuracy: 0.001)
        XCTAssertEqual(crashFreePercent(total: 5_000, affected: 15)!, 99.7, accuracy: 0.001)
    }

    func testUnknownDenominatorDoesNotBecomeZeroCrashes() {
        XCTAssertNil(crashFreePercent(total: 0, affected: 0))
    }
}
~~~

Đây là bài test **toán học**, không phải công thức hay population mà Apple bắt buộc dùng cho App Analytics/MetricKit. Phải lấy dữ liệu thực có **cùng đơn vị/khoảng/kênh** khi áp dụng. Ví dụ không có kết quả chạy Xcode hay XCTest thật đính kèm; người học cần chạy kiểm thử trong môi trường dự án được phép.

### 20.8. Test simulation của release state

Mô hình kiểm:

~~~text
function canTriggerRelease(state, gates):
  if state.review != APPROVED: return BLOCKED
  if state.bundle != expectedBundle: return NO_GO
  if any mandatory gate != PASS: return NO_GO_OR_BLOCKED
  if state.releaseChoice == MANUAL:
      require authorized operator and explicit approval
  return ELIGIBLE_TO_TRIGGER_NOT_PUBLISHED
~~~

**Không** coi pseudocode là App Store Connect API hoặc một hệ thống quyền thực: hành động publish cần user/admin authorization và kiểm provider state. Unit test có thể chứng minh logic release gate nhưng không chứng minh Store đã phát bản.

### 20.9. Coverage theo rủi ro

Tạo ma trận các thiết bị iPhone/iPad, OS versions còn hỗ trợ, storage thấp, offline nhiều ngày, schema14/15, camera/Photos permissions và ngôn ngữ có text dài. Không cần mọi tổ hợp Cartesian nếu quá tốn, nhưng **critical user journeys và data invariants** phải được kiểm. TestFlight happy path trên một iPhone không thay thế regression thực trên old-data/offline/cohort rủi ro.

### 20.10. Mọi fix phải gắn đúng build mới

Khi sửa IOSR-42, QA cần:

1. Commit/source SHA cố định.
2. Build/sign archive/IPA mới và hash.
3. Test upgrade từ schema14 lẫn schema15 nếu đã phát build lỗi.
4. Force network loss/ACK loss, verify 8/8 originals/ledger.
5. Test account switch/tenant negative.
6. Ghi store review/release state thật.
7. Monitor theo **new build** sau khi public.

Không dùng screenshot tester trên bản khác để đóng issue này.

## 21. Tình huống nghiệm thu: FieldInspection 3.2.0 và mốc công bố 18/12/2026

### 21.1. Mục tiêu quyết định

Release manager nhận đề xuất **manual release khi App Review approved**, công bố lúc **09:00 ICT ngày 18/12/2026**, và **phased automatic updates nếu Apple cho phép** vì thay đổi ảnh + migration có rủi ro. Phải quyết định:

- Có thể phát public ngay không?
- Khi public, có thể giả chỉ 1% users nhận build không?
- Điều gì xảy ra nếu phát hiện P0 sau một phần users đã update?
- Phải giữ backend/API và local data ra sao?

**Tất cả số liệu, trạng thái approval/store và kết quả trong phần này đều là tình huống giả**, không phản ánh một app thật. Lịch trong bài diễn ra ở tương lai theo ngữ cảnh học tập và không phải tác vụ đã được lên lịch.

### 21.2. Release intent

~~~yaml
case_id: ios-release-window-320
release_id: fieldinspection-ios-3.2.0
environment: production
bundle_id: com.example.fieldinspection
asc_app_record: asc-fieldinspection-prod
marketing_version: "3.2.0"
build_number: "812"
old_build: "3.1.4 (790)"
local_schema_transition: "14_to_15"
backend_required: "api-v2+api-v3"
release_target_local: "2026-12-18T09:00:00+07:00"
release_target_utc: "2026-12-18T02:00:00Z"
release_choice: "manual_after_approval"
phased_automatic_updates: "IF_ELIGIBLE_AND_CONFIGURED"
artifact_sha256: "REQUIRES_ACTUAL_MEASUREMENT"
approval_evidence: "NOT_PROVIDED"
~~~

**Status của hồ sơ ở thời điểm soạn:** chỉ có *intent*, không có approved artifact, Apple developer record hay App Review status thật. Mọi release gate về store thực tế phải giữ **BLOCKED** nếu chưa có bằng chứng.

### 21.3. Trục thời gian có dependency

| Mốc UTC synthetic | Hoạt động | Quyết định |
| --- | --- | --- |
| 10/12/2026 08:00 | Freeze iOS source và archive plan | Chưa cho phát |
| 11/12/2026 10:00 | QA/TestFlight data migration | Bắt buộc PASS |
| 12/12/2026 09:00 | Submit production version for review | Không bảo đảm approval |
| 17/12/2026 08:00 | Backend v2/v3 compatible | Bắt buộc |
| 18/12/2026 01:00 | Release GO/NO GO checkpoint | Owner ký |
| 18/12/2026 02:00 | Target public release | Chỉ khi approved và GO |
| Sau khi public | Measure store availability/adoption | Không suy installed=eligible |
| Các checkpoint sau | Review phased state và dữ liệu user | Continue/HOLD/Pause |

**Nếu App Review approved lúc 03:00 UTC ngày 18/12** thì target 02:00 đã qua; phải **reschedule** và chỉnh truyền thông. Không coi manual release “đã xảy ra” vì calendar có sự kiện.

### 21.4. Kịch bản A: QA tìm P0 trước khi bản được công khai

Trong QA over-install từ 3.1.4 (790) với fixture **42 records, 8 pending originals**:

~~~text
Before:
  schema=14
  record_count=42
  staged_original_count=8
  OP-IOS-320-1=PENDING
  serverAck=NONE

After installing 3.2.0 (812):
  schema=15
  record_count=42
  staged_original_count=7  <-- FAIL
  OP-IOS-320-1=PENDING
  serverAck=NONE
~~~

**Kết luận trước public: NO GO.** Dù App Review đã approved, release manager **không trigger manual release**. Cần sửa cleanup/migration, build candidate mới và retest. Không “bật phased 1% để xem ảnh có mất ngoài thực tế không”: lỗi đã xác nhận và có nguy cơ hủy dữ liệu người dùng.

### 21.5. Kịch bản B: lỗi chỉ được phát hiện sau public

Giả sử mọi gate đã được đội đánh dấu PASS bằng evidence có thẩm quyền nhưng sau public phát hiện P0 mới:

- Store availability đã được kiểm.
- Phased update đang ở chặng tham chiếu đầu tiên.
- Users chủ động update thủ công; có users đã cài build 812.
- Crash rate và một phản hồi mất pending original xuất hiện.

**Không thể lùi về kịch bản A.** Hành động:

1. Pause/hold việc tăng automatic updates **nếu state/limits cho phép**.
2. Điều tra severity, containment backend/feature flags.
3. Giữ API v2/v3 hỗ trợ cả old/new clients.
4. Không yêu cầu mọi user gỡ cài đặt/hạ cấp.
5. Chuẩn bị hotfix 3.2.1 (813) với data repair/regression và App Review.
6. Kiểm dữ liệu đã ảnh hưởng, support/incident notifications theo policy.

### 21.6. Ngày đầu: dự đoán automatic khác manual uptake

Hai nhóm synthetic được giả định **không giao nhau**:

~~~text
auto-update eligible model pool: 8,000
reference first phase: 1%
reference auto count: 80
separate manual-update cohort: 4,000
assumed manual updates first day: 500
theoretical sum for disjoint sets: 580
manual share of model sum: 500 / 580 = 86.21%
~~~

Số **580 không phải số Apple thực sự phân phối**. Trong thực tế, một user thuộc nhóm auto eligible vẫn có thể tự bấm Update, và telemetry không luôn phân biệt đường nhận. Nếu không dedupe được, không cộng hai nguồn như hai tập tách biệt.

**Điểm vận hành:** thông cáo “Update now” có thể làm người dùng tự tải bản mới nhiều hơn **80 tham chiếu**, vì vậy phased automatic-update setting không được marketing mô tả như “chỉ 1% khách có thể cập nhật”.

### 21.7. Theo dõi crash tại cohort mới

Snapshot synthetic của 3.2.0:

| Metric | 3.1.4 baseline | 3.2.0 updated | Cách diễn giải |
| --- | ---: | ---: | --- |
| Active users | 2.000 | 400 | Không cùng population |
| Sessions | 5.000 | 1.200 | Không là eligible devices |
| Users có fatal | 8 | 8 | Count giống nhưng rate khác |
| Crashed sessions | 15 | 20 | Đơn vị khác users |
| Crash-free users | **99,60%** | **98,00%** | Chênh **−1,60 pp** |
| Crash-free sessions | **99,70%** | **≈98,33%** | Chênh **≈−1,37 pp** |

Theo fixture, số liệu gợi ý regression, nhưng **không phải metric definition chính thức của App Store**; cohort selection, SDK coverage/ingestion, device OS mix khác nhau. Cần OS/device/feature-exposure analysis, traces/dSYMs và incident severity. **Không** đợi xác nhận causal link giữa crashes và mất dữ liệu mới bảo vệ P0 original files.

### 21.8. Phân tầng thiết bị

Trong 400 active users mới:

- **120** trên máy cũ/nhóm RAM thấp hơn, **6 affected users** ⇒ **5,00%**.
- **280** còn lại, **2 affected users** ⇒ **0,714...%**.

Điều này gợi ý kiểm decode full-resolution/thumbnail, disk pressure và background lifecycle trên đúng devices, không tự kết luận một dòng code cụ thể. Hệ thống crash SDK có thể chưa bao phủ mọi user. Tỷ lệ cao ở nhóm nhỏ vẫn cần chặn/điều tra tùy severity/core flow.

### 21.9. Khi backend flags tắt nhưng thiết bị offline

Một user đã cài build 812 rồi offline 36 giờ vẫn có thể giữ cached flag cho photo-v2. Do đó nếu lỗi xảy ra trước upload, server-side kill switch **không làm original quay trở lại**. Quy tắc cần có trong app:

~~~text
if original is PENDING and no canonical ACK:
    original file remains durable
    operation stays retryable
    cleanup is not allowed

if device offline and config expired:
    use safe policy and preserve all originals

after reconnect:
    verify operation identity, owner and canonical server state
~~~

Đây là invariant/pseudocode giảng dạy, không là implementation production. Với dữ liệu nhạy cảm cần bảo đảm auth/session và server authorization khi reconnect.

### 21.10. Khi hotfix chưa được App Review phê duyệt

Hotfix 3.2.1 (813) chỉ là **ứng viên**. Trong thời gian đợi:

- Giữ backend v2/v3, không phá old clients.
- Pause phased auto-update nếu có quyền và tình trạng cho phép.
- Dùng feature flag/backend mitigation theo khả năng đã QA.
- Hướng dẫn người dùng không xóa app/drafts chưa sync.
- Không tự dựng một download link phát hành iOS ngoài kênh được phép để bypass App Review.
- Thu crash/data evidence có privacy review.

Không tự hứa hotfix sẽ được Store duyệt trước một mốc cụ thể; có thể phải cập nhật communications.

### 21.11. Mười sáu tiêu chí nghiệm thu

| ID | Mandatory acceptance criterion | Evidence/owner |
| --- | --- | --- |
| REL-01 | Release intent/marketing/timezones và owner đã duyệt | Product + release calendar UTC |
| REL-02 | App record, Bundle ID, signing và final build chính xác | Archive/IPA/ASC/developer evidence |
| REL-03 | Metadata/compliance/App Review state được xác minh | ASC operator records |
| REL-04 | Manual/automatic/no-earlier-than choice đúng business goal | Configuration screenshot/state audit |
| REL-05 | Phased release eligible/limits, manual update exception được hiểu | Current Apple policy và runbook |
| REL-06 | Store territories/availability và communications nhất quán | Storefront QA + marketing |
| REL-07 | TestFlight/release-like QA đủ critical devices/OS/flows | QA charter/test evidence |
| REL-08 | Old/new app và backend v2/v3 tương thích | Contract and integration tests |
| REL-09 | Migration 14→15 giữ **42 records** và ownership | Old-app data/DB tests |
| REL-10 | Trước server ACK giữ **8/8 staged originals**, stable op ID | Durable media/ledger tests |
| REL-11 | Account switch, tenant API authorization không rò data | Security negative tests |
| REL-12 | Crash/hang/analytics có đúng build, source, denominator, freshness | Observability dashboard |
| REL-13 | Feature flags/kill switch/offline behavior an toàn | On-device/server fallback tests |
| REL-14 | Không còn unresolved mandatory P0/P1 và privacy blockers | QA/Security/Data approvals |
| REL-15 | Có operator quyền pause, on-call/support, hotfix/runbook | Operations owner and incident drills |
| REL-16 | GO/NO GO và release/phased decisions có evidence thật | Release manager approval/audit |

### 21.12. Quyết định trên ba trạng thái

| Điều kiện quan sát | Release decision |
| --- | --- |
| Review approved nhưng QA còn 7/8 originals | **NO GO**, không manual release |
| Đã public, phát hiện 7/8 originals | **PAUSE/HOLD + INCIDENT**, không giả rollback thiết bị |
| Hotfix 813 mới có trong kế hoạch, chưa có App Review/QA | **BLOCKED**, không tuyên bố live |
| Hotfix 813 có 8/8 data, authz PASS, store approved, monitored và owners duyệt | **Có thể xét CONDITIONAL GO** |
| Phased status 100% nhưng nhiều users vẫn ở bản cũ | **Không đóng backend v2 vô điều kiện** |

### 21.13. Bài học từ case

**Release time** là quyết định về thời điểm public; **phased rollout** là tốc độ một luồng automatic updates; **data/authorization** là an toàn của người đã cài. Không lớp nào thay lớp còn lại. Trong case này, QA/data evidence quyết định NO GO **ngay cả khi marketing có deadline**, và khi đã live, team phải xử lý hậu quả cho thiết bị đã nâng chứ không chỉ tạm dừng phát tiếp.

### 21.14. Hồ sơ nghiệm thu cuối (ví dụ chưa được duyệt)

~~~yaml
release_id: fieldinspection-ios-3.2.0
status: "SIMULATED_NO_GO"
bundle_id: com.example.fieldinspection
build_number: "812"
planned_release_utc: "2026-12-18T02:00:00Z"
asc_review_state: "NOT_ACTUALLY_QUERIED"
signed_ipa_sha256: "NOT_ACTUALLY_MEASURED"
phased_state: "NOT_ACTUALLY_QUERIED"
active_users: 400
users_with_fatal: 8
crash_free_users_pct_fixture: 98.0
offline_originals_before_ack: 7
offline_originals_expected: 8
release_gates: "REL-01..REL-16 require real evidence"
approval: "NONE"
~~~

Đây là bản ghi **mô phỏng phép ra quyết định**, không phải status ASC hay một phê duyệt thật. Khi triển khai thật, không để giá trị số đo/hash chưa xác minh mà đánh dấu PASS.

## 22. Bài tập độc lập: WarehouseAudit iOS 4.1.0 và release theo lịch

### 22.1. Đề bài và nguyên tắc tách bạch

**WarehouseAudit iOS** giúp nhân viên kho kiểm đếm, chụp ảnh hàng, lưu offline và đồng bộ khi có mạng. Đội chuẩn bị **4.1.0** thêm tính năng scan nhanh và schema mới. Marketing muốn công bố vào buổi chiều một ngày cố định; sản phẩm lo rủi ro crash trên thiết bị cũ và mất ảnh trước server ACK.

Người học đóng vai **iOS release engineer** phải chọn release timing, đánh giá phased automatic updates, lập lịch UTC, tính tỷ lệ theo mẫu số, chạy data/security gates và quyết định GO/NO GO.

**Đây là bài tập riêng**, không cộng các users/sessions/thiết bị với FieldInspection. Các Bundle IDs, số liệu, app records, nhóm tester, giờ và kết quả đều **giả lập**, không có App Store Connect account hoặc device telemetry thật.

### 22.2. Bộ dữ liệu bài tập

| Trường | Giá trị | Ghi chú |
| --- | --- | --- |
| Case ID | `warehouse-ios-release-410` | Fixture mới |
| Bundle ID | `org.example.warehouseaudit` | Giả định |
| ASC app record | `asc-warehouse-prod` | Không phải ID thật |
| Production hiện hành | `4.0.5` / build `900` | Local schema 20 |
| Candidate | `4.1.0` / build `925` | Local schema 21 |
| Hotfix dự kiến | `4.1.1` / build `926` | Chưa tạo/approved |
| Ngày công bố mong muốn | **20/12/2026 16:30 ICT** | Timezone UTC+07:00 |
| Auto-update modeling pool | **3.000** thiết bị synthetic | Không phải actual eligible count Apple |
| Manual update modeling pool | **900** thiết bị khác, tách biệt | Tập giả để tính |
| Chặng đầu tham chiếu | **1%** của 3.000 | Không bảo đảm Apple phát đúng |
| Manual updates giả định ngày 1 | **110** | Tách biệt nhóm trên trong bài |
| Old build active users | **1.000** | Theo kỳ đo fixture |
| Old users có fatal | **4** | Affected user count |
| Old sessions/crashed sessions | **2.600 / 8** | Metric khác |
| New build active users | **180** | Không bằng installs |
| New users có fatal | **5** | Affected user count |
| New sessions/crashed sessions | **500 / 9** | Cùng kỳ/definition trong fixture |
| Offline data | **36 phiếu, 9 ảnh gốc pending** | Bắt buộc bảo toàn |
| Main record | `COUNT-IOS-410`, revision 2 | Data synthetic |
| Operation | `OP-IOS-410-1` | Idempotency key |
| User C | `AUDITOR-C / DEPOT-WEST` | Owner |
| User D | `AUDITOR-D / DEPOT-EAST` | Negative authz |
| Backend | `api-v4 + api-v5` | Cửa sổ tương thích |

**Đây là bộ dữ kiện tự chứa, độc lập với tình huống FieldInspection.** Khi làm thật, phải thay bằng App Review/build/store/device records được xác minh, không tạo giả một approval hoặc certificate.

### 22.3. Nhiệm vụ A — thiết kế release calendar

1. Chuyển **20/12/2026 16:30 ICT** thành UTC và ISO 8601 offset-aware.
2. Lập lịch freeze, QA old-data, submit App Review, approved check, backend compatible, final GO checkpoint, trigger, verify availability và monitoring.
3. Chọn **manual release**, automatic after approval hoặc no-earlier-than khi ASC hỗ trợ; giải thích tại sao lựa chọn phục vụ mục tiêu marketing.
4. Tình huống App Review chưa approved tới 16:30: viết contingency mà **không hứa store lên đúng giờ**.
5. Thiết kế người chịu trách nhiệm primary/backup ASC và quyền release.
6. Viết email/notice đúng: phân biệt “dự kiến”, “đã approved” và “đã khả dụng trên Store”.

### 22.4. Nhiệm vụ B — phased release và marketing

1. Xác định candidate 4.1.0 là **update**, khác initial app release.
2. Tính số automatic-update **tham chiếu** 3.000×1%, không gắn nó thành actual installs.
3. Cộng **110 manual updaters** trong hai tập giả disjoint và tính phần manual trong tổng mô phỏng.
4. Giải thích vì sao truyền thông “Bấm Update ngay” có thể làm lượt manual vượt automatic reference.
5. Phác họa điều gì xảy ra khi pause phased release: **những máy đã cài build 925** ra sao?
6. Nêu ít nhất ba việc phased release **không thể** làm: tenant targeting, dữ liệu migration, thu hồi bản đã cài.
7. Nêu khi nào nên dùng server-side feature flag và khi nào nó không hoạt động tức thì do offline.
8. Nếu approval trễ, không dùng phased release như công cụ sửa timeline sai.

### 22.5. Nhiệm vụ C — tính quality metrics

1. Old build **crash-free users** = (1.000−4)/1.000.
2. Old build **crash-free sessions** = (2.600−8)/2.600.
3. New build **crash-free users** = (180−5)/180.
4. New build **crash-free sessions** = (500−9)/500.
5. Chênh lệch điểm phần trăm **new−old** cho hai metric.
6. Phân biệt “5 affected users” với “9 crashed sessions”.
7. Giải thích vì sao số installs không tự làm sample crash-rate.
8. Đề xuất cohort split theo OS/iPhone models/feature scan exposure.
9. Nêu điều kiện dữ liệu còn UNKNOWN khi SDK/MetricKit ingests muộn.
10. Không tự đặt nhãn “tỷ lệ chính thức của Apple” cho số fixture.

### 22.6. Nhiệm vụ D — migration và backend compatibility

Trước update:

~~~text
WarehouseAudit 4.0.5 (900), schema=20
owner: AUDITOR-C / DEPOT-WEST
local_records=36
staged_original_photos=9
operation: OP-IOS-410-1, PENDING
serverAck=NONE
network=OFFLINE
~~~

Đề xuất tối thiểu các tests:

- Over-install update đúng Bundle ID/signing từ 4.0.5→4.1.0.
- Schema migration 20→21 giữ **36/36 records**.
- Process death/relaunch trước server ACK giữ **9/9 originals**.
- Network 503 và server commit/lost ACK subtests.
- Retry với **same operation ID** không tạo duplicate.
- Background URLSession/BGTaskScheduler không hứa chạy đúng giờ.
- C logout/D login, callback C đến muộn không ghi vào D cache/DB.
- Backend v4 cho old app và v5 cho new app theo support policy.
- Roll-forward từ build 925/schema21 nếu hotfix 926 được phát sau này.

### 22.7. Nhiệm vụ E — sáu phản hồi giả định

| ID | Tín hiệu | Phải xử lý |
| --- | --- | --- |
| `WHI-F01` | App thoát khi scan barcode camera trên máy cũ | Fatal/OS/device trace + QA repro |
| `WHI-F02` | UI đứng khi lưu hàng trăm records | Hang/main-thread/DB profiling |
| `WHI-F03` | Photo original mất trước ACK | **P0 data integrity**, chặn rollout |
| `WHI-F04` | User D mở được COUNT-IOS-410 của C | **P0 security**, backend deny |
| `WHI-F05` | Lượt update thủ công lớn hơn tỷ lệ tự động tham chiếu | Kiểm nguồn, không kết luận phase failure |
| `WHI-F06` | ASC đã approved nhưng app chưa hiện ở storefront | Kiểm release trigger/territory/propagation |

Viết owner, severity, dữ liệu cần thu, privacy/consent, expected/observed, và runbook; không dùng raw accounts/photos của người thật.

### 22.8. Nhiệm vụ F — bắt buộc ra quyết định

Giả sử post-update test thấy **36/36 records** nhưng chỉ còn **8/9 pending original files**, server chưa ACK; crash-free sessions bản 4.1.0 đã là 98,20%. Chọn:

- **GO** vì 98,20% là tốt?
- **CONDITIONAL GO** vì phased 1% nhỏ?
- **NO GO** nếu chưa public, hoặc **PAUSE/INCIDENT** nếu đã public?

Lý giải bằng **data invariant**, không chỉ crash metric. Nêu rõ người dùng **đã cài build 925** không thể bị hạ cấp tự động bằng Pause.

### 22.9. Tự đối chiếu số học

| Đại lượng | Phép tính | Kết quả |
| --- | --- | ---: |
| Giờ UTC dự kiến | 16:30 − 7h | **20/12/2026 09:30 UTC** |
| Auto reference chặng đầu | 3.000×1% | **30** thiết bị giả định |
| Tổng hai tập disjoint | 30 + 110 | **140** tham chiếu |
| Tỷ lệ manual trong mô hình | 110/140×100% | **≈78,57%** |
| Old crash-free users | 996/1.000×100% | **99,60%** |
| Old crash-free sessions | 2.592/2.600×100% | **≈99,6923%** |
| New crash-free users | 175/180×100% | **≈97,22%** |
| New crash-free sessions | 491/500×100% | **98,20%** |
| Chênh users new−old | 97,222...−99,60 | **≈−2,38 điểm %** |
| Chênh sessions new−old | 98,20−99,6923... | **≈−1,49 điểm %** |
| Pending original retention | 8/9×100% | **≈88,89%, FAIL** |

Chỉ ghi **30+110=140** vì bài quy định hai nhóm giả định không trùng nhau. Với dữ liệu thực, phải dedupe/phân biệt source và không giả 30 là actual installs chỉ vì ASC đang ở 1%.

### 22.10. Đáp án về release decision

**Nếu chưa public:** **NO GO** vì một original pending bị mất, dù crash-free sessions 98,20% hoặc phased update dự tính chỉ 1%. Sửa data lifecycle, tạo candidate mới, retest 9/9 trước ACK, review/approve theo store workflow.

**Nếu đã public:** **HOLD/PAUSE khi được phép + INCIDENT**, dùng backend mitigation và support an toàn, lên **roll-forward hotfix**. Không nói “Pause thu hồi build 925” hoặc yêu cầu user gỡ app có ảnh pending.

Một **4.1.1 (926)** chỉ được xét CONDITIONAL GO khi có **artifact thật, 9/9 data PASS, session/tenant authz PASS, crash/hang evidence và App Review/phát hành đúng**. Ở đây nó chỉ là tên build giả định, không là bản đã được phát.

### 22.11. Hồ sơ bài làm cần nộp

- **Release calendar:** UTC/local/owner/backup và contingency khi review trễ.
- **Release choice memo:** manual/automatic/no-earlier-than + phased eligibility/limitations.
- **Metric sheet:** sources, periods, numerators/denominators, uncertainties và phép tính.
- **Compatibility matrix:** old/new local schema, backend v4/v5, feature/offline flags.
- **Testing plan:** ít nhất 20 cases có actual/expected/status/evidence fields.
- **Risk register:** App Review, availability, manual updates, privacy/data, crash, OS compatibility.
- **GO/NO GO record:** evidence/owner/roll-forward plan.

### 22.12. Hai mươi câu hỏi tự kiểm tra

1. Vì sao `REVIEW_APPROVED` không bằng `STORE_AVAILABLE`?
2. Manual release hữu ích khi cần coordinated launch ở điểm nào?
3. Automatic after approval khác phased automatic updates như thế nào?
4. No-earlier-than date có đảm bảo App Review hoàn tất trước mốc không?
5. TestFlight có phải phased App Store production không?
6. Vì sao người dùng vẫn có thể bấm Update trong chặng phased đầu?
7. 1% của 3.000 có là 30 actual active users không?
8. Khi manual update tăng nhanh, dashboard nên báo điều gì?
9. Pause phased update có gỡ app đã cài không?
10. Có thể dùng phased release để chọn tenant bằng email không?
11. Những user chưa auto-update có còn dùng backend v4 không?
12. Một user offline không nhận kill switch ngay thì cần invariant nào?
13. MetricKit và crash SDK có thể có missingness vì sao?
14. Crash-free users khác crash-free sessions ở mẫu số nào?
15. Khi event sources trùng, có được cộng lại không?
16. Tại sao 8/9 originals trước ACK bắt buộc NO GO?
17. Hotfix schema21 có cần test từ schema20 không?
18. Nếu 4.1.0 approved nhưng chưa public, trách nhiệm release manager là gì?
19. Nếu 4.1.0 đã public, người dùng build925 được hỗ trợ bằng cách nào?
20. Cần nguồn nào để xác nhận Store territory đã thấy đúng version?

## 23. Runbook phát hành iOS: các sự cố về thời điểm và phạm vi triển khai

### 23.1. Runbook chung — xác nhận trước khi hành động

Khi có vấn đề, operator ghi tối thiểu:

~~~text
incident_or_change_id
ASC account / app record / Bundle ID
marketing version / build number / signed artifact hash
approved release intent / selected timing strategy
actual App Review and release/phased states
territory/storefront and UTC timestamps
active installed versions, feature exposure and metric freshness
severity / impact on data, auth, purchase and privacy
authorized operator, reviewer and next safe action
~~~

**Đừng** xử lý bằng cách chỉ nhìn tên app trên điện thoại, một email Apple chưa đối chiếu portal, hoặc screenshot từ tuần trước. Tình trạng App Review/availability/phased state cần evidence gần thời điểm hành động, và người thao tác phải có quyền.

### 23.2. Runbook A — App Review kéo dài qua ngày marketing dự kiến

1. Query review status của **đúng ASC app/version**.
2. Kiểm có yêu cầu bổ sung metadata, review notes, test account, purchase/subscription access hoặc compliance không.
3. Phản hồi trung thực, tránh cung cấp production admin credential.
4. **Không nói bản đã được phát** khi chưa approved/triggered.
5. Review backend/feature flags: app cũ vẫn phải hoạt động.
6. Thông báo product/marketing/support theo contingency; chuyển thông điệp sang “dự kiến”.
7. Lùi release checkpoint và giữ owner/backup.
8. Khi approved, **re-run release gate** trước manual trigger.

Không tự hứa “App Review trong 24 giờ” hoặc tự động gọi expedited review như một giải pháp bảo đảm. Nếu cần expedited review, làm đúng quy trình được Apple hỗ trợ với bằng chứng đủ điều kiện.

### 23.3. Runbook B — đã approved nhưng manual release chưa được thực hiện

1. Kiểm version thực đang ở trạng thái chờ hành động developer (tên cụ thể thay theo ASC).
2. Kiểm operator có đúng role/authorization.
3. Kiểm **không có new P0**, backend compatible, metrics/QA và support on-call.
4. Xác nhận intended storefronts/availability/release notes.
5. Nếu có approval, người được phép thực hiện manual release, lưu timestamp/audit.
6. Sau đó kiểm actual storefront availability; không gọi release xong chỉ vì đã nhấn nút.

Nếu operator không có quyền, **escalate đúng chủ sở hữu**, không chia sẻ Apple ID/password hoặc quyền ký qua chat.

### 23.4. Runbook C — lịch “không sớm hơn” bị trễ hoặc khác giờ

1. Kiểm source schedule là UTC hay local timezone của giao diện.
2. Kiểm `release_target_utc` và `release_target_local` có cùng instant không.
3. Kiểm review approval đã có trước earliest date chưa.
4. Kiểm ASC vẫn áp lựa chọn timing được duyệt không.
5. Kiểm store propagation/territories; không suy rằng Apple sai vì QA thấy trễ vài phút.
6. Ghi actual availability time, cập nhật truyền thông.
7. Thêm regression timezone/approval-late tests.

Không “sửa nhanh” bằng cách đổi ngày quá khứ và mặc định app sẽ live ngay. Các điều kiện theo store workflow cần được xác minh thực.

### 23.5. Runbook D — phased release không xuất hiện hoặc không cho bật

Các câu hỏi:

- Đây có phải **version update** phù hợp, không phải initial app release?
- Store app/version hiện ở trạng thái nào?
- App Store Connect hỗ trợ tính năng này cho đúng loại app/workflow không?
- Vai trò người thao tác có quyền không?
- Có conflict với lựa chọn release timing hoặc cấu hình khác không?
- Apple có thay đổi eligibility/limits không?

Nếu không được hỗ trợ, **không bịa API/ẩn chức năng**. Có thể chọn release strategy khác sau approval (manual/availability/feature flags) hoặc trì hoãn cho đến khi quản lý rủi ro đủ. Phased release **không phải requirement bắt buộc để phát một app an toàn**.

### 23.6. Runbook E — đã chặng đầu nhưng manual updates vượt dự tính

1. Đọc actual Store new-build install/update/active metrics, định nghĩa source.
2. Kiểm ngày truyền thông/kêu gọi “Update now”.
3. Xác định eligible automatic-update reference vs user-initiated installs **không có denominator chung**.
4. Không kết luận Apple phát sai 1% chỉ vì có hơn 1% active new-build.
5. Kiểm backend capacity, crash/hang, offline/data incidents theo **actual exposure**.
6. Điều chỉnh marketing/support/feature flag nếu có quyền và an toàn.
7. Nếu risk vượt capacity hoặc P0, xem xét hold/pause/hotfix theo runbook.

**Số phần trăm giai đoạn không giới hạn mọi lượt tải**; manual uptake phải nằm trong release risk assessment.

### 23.7. Runbook F — muốn Pause nhưng đã hết hạn/quyền hoặc state không cho

- Query actual ASC phased status và giới hạn pause hiện hành.
- Không cố retry vô hạn hoặc gọi unpublished control endpoint.
- Ghi reason/owner và tạo incident timeline.
- Nếu pause được, dùng theo release policy, **không gọi đó là uninstall/rollback**.
- Nếu pause không được, ưu tiên server mitigation an toàn, hotfix, support, availability review với owner.
- Cân nhắc hậu quả của remove-from-sale theo lãnh thổ trước khi thao tác.

**Không** phụ thuộc chỉ một thao tác pause để bảo vệ tài khoản/dữ liệu. Bảo vệ data cần logic server/client đúng từ trước.

### 23.8. Runbook G — crash/hang tăng ở bản 3.2.0

1. Đọc **version/build/source/period** và actual new-build active cohort.
2. Xác định fatal crash, hang/watchdog, OOM/termination hay nonfatal.
3. Kiểm Xcode Organizer, MetricKit, crash SDK, support feedback theo nguồn/coverage.
4. Phân tầng theo iPhone/iPad, OS version, model, RAM/storage, feature exposure.
5. De-symbolicate bằng **đúng dSYM/build** khi cần.
6. So cùng metric/definition với baseline, không cộng sources.
7. Giao owner/tái hiện, xem severity và P0/P1.
8. Nếu ảnh hưởng nghiêm trọng, hold/pause và lên hotfix; không đợi crash rate rất cao khi core flow bị chặn.

Một hang ở nút **Lưu biên bản** có thể gây mất dữ liệu dù không có fatal event; phải có test business invariant riêng.

### 23.9. Runbook H — mất ảnh pending sau update

**Tình huống:** từ 8 originals còn 7 khi server ACK chưa tồn tại.

1. **Dừng mở rộng/khởi động incident** theo policy P0.
2. Bảo toàn bằng chứng test/thiết bị theo quyền và consent, không lấy dữ liệu khách ngoài scope.
3. So checksum/file/DB/outbox trước/sau migration.
4. Truy vết cleanup, caches, file protection, pending background transfer, URI access.
5. Kiểm server ledger/ACK thật; không tin một crash custom key.
6. Sửa durable file staging/retention, xử lý idempotent retries.
7. QA từ schema14 và schema15, cả khi offline/process death/lost ACK.
8. Kiểm owner A→B, backend authz và không duplicate.
9. Tạo signed candidate mới, App Review/hotfix workflow; không hứa có thể hạ cấp thiết bị.
10. Giao support plan cho những người đã bị ảnh hưởng.

Không khuyến nghị gỡ/cài lại trước khi dữ liệu offline được backup/sync có xác thực; việc gỡ app có thể xóa sandbox.

### 23.10. Runbook I — app 3.1.4 không sync sau backend deploy

1. Xác định old-client traffic/installed base thực.
2. Kiểm thay đổi contract/API v2, token/session, HTTP status và server flags.
3. Giữ v2 hoặc phục hồi compatibility khi có thể và an toàn.
4. Không bắt app cũ gửi payload v3 mà nó không hiểu.
5. Test cả 3.1.4 + v2 và 3.2.0 + v3 với stable operation IDs.
6. Chỉ sunset v2 khi support window, adoption và legal/product owner cho phép.

**Phased rollout càng cần backend dual support**, vì nhiều clients cũ được cố ý giữ lại lâu hơn.

### 23.11. Runbook J — App Store khác vùng hiển thị khác phiên bản

1. Query availability/territories của đúng ASC app.
2. Kiểm Apple Account storefront của QA devices.
3. Kiểm trạng thái review/release và version đang public.
4. Đợi/quan sát propagation hợp lý, không đoán một SLA.
5. So App Store URLs/version IDs, không dùng Google kết quả cache làm source of truth.
6. Nếu có vấn đề phân phối thật, escalate qua provider support.
7. Thông báo users theo thị trường, giữ backend compatibility.

Không dùng VPN/IP giả làm bằng chứng đủ cho store territory eligibility, cũng không cấp backend quyền tenant dựa trên storefront.

### 23.12. Runbook K — Store update đã public nhưng marketing/feature chưa sẵn

1. Xác nhận app version trên store thực.
2. Kiểm feature flag default-off và backend server permissions.
3. Ngăn truyền thông hứa tính năng không khả dụng; chỉnh thông tin khi cần.
4. Nếu feature lộ nhầm có rủi ro P0, incident/hold/mitigation, không chỉ sửa release notes.
5. Đánh giá manual update population, bản cũ và consent/privacy disclosures.
6. Ghi product owner và mốc bật feature riêng theo policy.

Không gắn tính khả dụng của feature với phased percentage nếu không có hệ server assignment phù hợp.

### 23.13. Runbook L — hotfix 3.2.1 đã build nhưng chưa approved

1. Xác minh binary build813 và source SHA/new dSYM/IPA hash.
2. Kiểm compatibility cả **3.1.4/schema14** và **3.2.0/schema15**.
3. Kiểm data regression **8/8 originals**, account/tenant, backend dual API.
4. Nộp App Review theo đúng quy trình, cung cấp review notes/test creds hợp lệ.
5. Nếu cần expedited review, gửi đề nghị đủ điều kiện, không hứa thời gian.
6. Trong khi chờ, tiếp tục containment/feature flag đã QA.
7. Chỉ công bố “đã phát hotfix” khi ASC/store availability thực.
8. Monitor hotfix theo version/build và data remediation.

Không đổi buildNumber/Info.plist trong IPA đã QA rồi giữ nguyên test approval. Một candidate mới đòi provenance và release decision mới.

### 23.14. Runbook M — người dùng báo app bị cài thành ứng dụng khác

Nếu có hai icon hoặc sandbox cũ không thấy:

- So `CFBundleIdentifier` của build mới/cũ và ASC app record.
- Kiểm app transfer/Team changes/Keychain/App Groups, signing và App ID prefix.
- Xác định offline drafts ở app cũ còn không.
- Dừng phát nhầm identity nếu thực sự có lỗi; không yêu cầu xóa app cũ tùy tiện.
- Lập **migration/support plan** theo OS/store policy và backend authentication.
- Không coi rebranding/app display name đổi là nguyên nhân duy nhất.

Thay Bundle ID thường tạo identity app khác; phased release không giải quyết một binary đã chứa sai identity.

### 23.15. Runbook N — không có crash data khi phased đang diễn ra

Một dashboard trống có thể do:

- Chưa có active new-build sessions.
- MetricKit/Organizer/SDK chưa có data/ingestion đủ.
- Collection opt-out/privacy policy.
- Lọc nhầm build/channel/territory/UTC.
- App crash trước SDK init.
- Feature flag chưa bật nên flow chưa được dùng.

Giữ **NO_DATA/UNKNOWN** và kiểm nguồn bổ sung/QA, không tự gắn "zero crashes". Nếu observability là release gate mandatory, **giữ/không tăng exposure** cho đến khi đủ evidence.

### 23.16. Chốt sự cố bằng kiểm thử

Một incident chỉ nên đóng khi:

- Root cause/mitigation được ghi với evidence đáng tin.
- Fix nằm trong **đúng signed build** và được review/phân phối hợp lệ.
- Old-data/session/backend/regression tests PASS.
- Dữ liệu bị ảnh hưởng có remediation/reporting phù hợp.
- Release operator/QA/security/on-call xác nhận trạng thái.
- Postmortem có prevention tests và owner.

Một dashboard crash đẹp sau hotfix **không bù** thiếu test dữ liệu hoặc không hỗ trợ được người dùng đang dùng build lỗi.

## 24. Checklist phát hành, nguồn chính thức và tổng kết

### 24.1. Checklist trước App Review

- [ ] Có **release intent** rõ: app ID/Bundle ID, platform iOS, marketing/build version, source SHA và owner.
- [ ] Đã build/sign archive bằng scheme/configuration/Team/App ID phù hợp.
- [ ] Đã kiểm `CFBundleIdentifier` trong **archived Info.plist**, không chỉ nhìn Xcode scheme.
- [ ] Đã kiểm main app, widget/notification/share extensions (nếu có) và entitlements.
- [ ] App Store Connect app record/Bundle ID độc lập khớp binary.
- [ ] Final IPA/archive SHA-256, dSYM/symbol files và provenance được giữ.
- [ ] TestFlight/internal QA chạy đúng candidate hoặc release-like build có khác biệt được đánh giá.
- [ ] Login/MFA, purchases/restores, camera/photos, APNs, Universal Links/Keychain được kiểm theo features.
- [ ] Old-app migration/schema và pending offline queue được test trước khi public.
- [ ] Backend dual API, authz, idempotency và feature flags sẵn sàng.
- [ ] Có App Review notes và test credentials **an toàn**, không dữ liệu khách thật.
- [ ] Metadata, privacy disclosure, content rights, age rating/export compliance (khi áp dụng) đầy đủ.
- [ ] Không còn **confirmed P0 dữ liệu/bảo mật**.
- [ ] Nhóm support và product biết giới hạn version/phased rollout.

### 24.2. Checklist chọn thời điểm phát hành

- [ ] Phân biệt **build uploaded, submitted, approved, release triggered, store available, installed, active**.
- [ ] Chọn manual, automatic-after-approval hoặc no-earlier-than **theo khả năng ASC hiện hành**.
- [ ] Không đặt App Review completion thành deadline có bảo đảm.
- [ ] Có **UTC canonical target**, local timestamp kèm timezone và daylight-saving checks khi cần.
- [ ] Release calendar có review buffer, backend-ready milestone và contingency.
- [ ] Với manual release, có operator **primary/backup**, role và điểm GO/NO GO.
- [ ] Chỉ nhấn release sau khi mandatory gates PASS và đúng ASC app/version.
- [ ] Nếu approved sau mốc mong muốn, chuyển lịch/truyền thông; không tự nói “đã phát”.
- [ ] Territories/storefront availability phù hợp business/legal plan.
- [ ] Truyền thông “đã có trên Store” chỉ sau **actual availability verification**.
- [ ] Marketing hiểu rằng lời kêu gọi bấm Update có thể tăng **manual adoption**.
- [ ] Release notes không hứa feature đang default-off như đã sử dụng được bởi tất cả.

### 24.3. Checklist khi chọn phased release

- [ ] Đã xác nhận **đây là update đủ điều kiện**, không tự áp vào initial launch.
- [ ] Đã kiểm tính năng/limits/trạng thái Apple trên ASC app/version cụ thể.
- [ ] Đã phân biệt **automatic-update staging** với **manual user-initiated updates**.
- [ ] Không gọi 1%, 2%, 5% theo dãy tham chiếu là **actual installed users**.
- [ ] Có nguồn đo actual users/sessions/feature exposures sau public.
- [ ] Biết cách pause/resume/complete theo quyền/giới hạn thực, không tự điều khiển từng user.
- [ ] Đã kiểm điều gì xảy ra nếu hết pause allowance hoặc release đã hoàn tất.
- [ ] Runbook **không hứa gỡ/downgrade** thiết bị đã cài khi Pause.
- [ ] Có backend-compatible state cho người dùng chưa cập nhật.
- [ ] Có feature flag/kill switch với safe offline fallback và owner.
- [ ] Không dùng phased automatic update để chọn chính xác territory/tenant/A/B experiment.
- [ ] Có kế hoạch canary observation/stop condition theo actual data, không chỉ ASC phase %.
- [ ] Không bỏ qua P0/P1 vì exposure đang ở chặng thấp.
- [ ] Manual update và marketing có thể làm phơi nhiễm rộng hơn mô hình; capacity/support đã chuẩn bị.

### 24.4. Checklist crash, telemetry và hỗ trợ

- [ ] Store/ASC state và crash metrics có source + timestamp/freshness rõ.
- [ ] App Analytics, Xcode Organizer, MetricKit, crash SDK, support không bị cộng trùng.
- [ ] Numerator/denominator riêng cho active users, sessions, feature exposure.
- [ ] Không dùng number of invited testers hoặc phase fraction làm mẫu số crash-free.
- [ ] Actual build `3.2.0 (812)` được phân biệt với 3.1.4 (790) và hotfix 3.2.1 (813).
- [ ] OS/device/storage/locale/cohort differences được phân tích khi cần.
- [ ] Crash/hang/nonfatal/data failures được triage tách biệt.
- [ ] dSYM/symbolication đúng build và có QA evidence.
- [ ] Offline devices/opt-out/ingestion delay được ghi là unknown coverage.
- [ ] Không log raw tokens, email, GPS, ảnh hiện trường, signed URLs hoặc raw DB vào crash telemetry.
- [ ] Consent/privacy disclosure, RBAC và retention của dữ liệu diagnostic được review.
- [ ] Feedback channel/support escalation và owner trực sau public.
- [ ] Crash rate tăng/P0 có alerting và runbook pause/mitigation phù hợp.

### 24.5. Checklist backend, dữ liệu và quyền

- [ ] Bản cũ 3.1.4 tiếp tục hoạt động với backend v2 trong support window.
- [ ] Bản mới 3.2.0 hoạt động với backend v3 và fallback/safety khi flag đổi.
- [ ] API migration có **expand–observe–contract**, không cắt v2 ngay khi Store public.
- [ ] Migration schema 14→15 giữ dữ liệu, có recovery path nếu lỗi.
- [ ] Dữ liệu old-app synthetic được seed **trước over-install**.
- [ ] **42/42 records và 8/8 originals** còn trước canonical server ACK.
- [ ] Operation `OP-IOS-320-1` giữ stable ID và owner qua retry.
- [ ] Network loss/server-commit-lost-ACK không tạo duplicate side effects.
- [ ] Background URLSession/BGTaskScheduler có lifecycle/retry phù hợp, không hứa chạy đúng giờ.
- [ ] Thiết bị offline không tự xóa original dù chưa nhận remote config.
- [ ] A logout/B login không hiển thị A cache/outbox trong phiên B.
- [ ] Backend object/tenant authorization độc lập `CFBundleVersion` client báo.
- [ ] Không bắt gỡ app khi còn pending data.
- [ ] Nếu hotfix từ schema15, đã test đường **3.2.0→3.2.1** và **3.1.4→3.2.1**.
- [ ] Lỗi mất một original/lộ tenant là **NO GO/incident**, không có ngưỡng tỷ lệ được bù.

### 24.6. Checklist GO/NO GO và hành động thực

- [ ] `IOSR-01..IOSR-64` có PASS/FAIL/BLOCKED/NOT_RUN/N/A và evidence.
- [ ] `REL-01..REL-16` có owner/approval hợp lệ.
- [ ] Không có mandatory P0/P1/data/security/signing/review blockers.
- [ ] Người phát hành biết **đúng ASC app record/version/Bundle ID**.
- [ ] Lịch UTC/availability/marketing được xác minh trước trigger.
- [ ] Có change-freeze hoặc delta review cho backend/flags khi cần.
- [ ] Rollout checkpoint có metrics definitions và freshness threshold theo policy.
- [ ] Phased status/pause limits được kiểm theo tài liệu Apple thật.
- [ ] Không dùng store “ready/processing” thay cho published.
- [ ] Các users đã cài được hỗ trợ dù distribution bị pause.
- [ ] Có hotfix/roll-forward plan, không hứa binary downgrade.
- [ ] Có on-call, support, backend/data/security owners và primary/backup ASC operator.
- [ ] Khi không đủ evidence, ghi **BLOCKED** chứ không tự tạo một APPROVED/PASS.

### 24.7. Quyết định nhanh cho release owner

| Câu hỏi | Nếu chưa đạt |
| --- | --- |
| Binary/Bundle ID/signing/store record đúng? | Không submit/trigger |
| Review approved và metadata/compliance xong? | BLOCKED, không tuyên bố live |
| Manual/auto/earliest-date đúng mục tiêu? | Sửa lựa chọn theo quyền/policy |
| App Store availability đã quan sát? | Chưa gửi “live now” |
| Phased release eligible và team hiểu manual update? | Không dựa vào phase để giới hạn tất cả downloads |
| Data migration/8 pending originals PASS? | **NO GO**, không release/mở rộng |
| Authz/account/session/tenant đúng? | **NO GO/incident** |
| Backend v2/v3 cùng hỗ trợ? | BLOCKED/NO GO |
| Crash/hang/feedback đủ data/freshness? | HOLD khi metrics bắt buộc unknown |
| Operator có quyền Pause/Resume khi cần? | Có contingency, escalation |
| Đã phát mà có P0? | Pause/incident/mitigation/roll-forward |
| Hotfix chưa approved? | Không hứa thời điểm public |

### 24.8. Mẫu release dossier một trang

~~~text
PRODUCT / RELEASING:
  product, marketing version and build:
  release intent / app record / Bundle ID:
  source SHA / archive/IPA SHA256 / signing evidence:
  App Review status and review evidence:
  manual / automatic / no-earlier-than choice:
  phased update configured? eligibility/state/limits:
  planned release UTC and local IANA timezone:
  territories/storefronts and availability evidence:

MOBILE QUALITY:
  TestFlight and final release candidate QA:
  migration, pending data, background tasks, permissions:
  versions/builds currently active:
  crash/hang/analytics source, scope, freshness:
  feedback/security/privacy dispositions:

BACKEND/OPERATIONS:
  API v2/v3 support matrix:
  feature flags and offline safe defaults:
  incident stop conditions / operator rights:
  rollout checkpoints and on-call coverage:
  hotfix/roll-forward/data recovery plan:
  IOSR-01..IOSR-64 result references:
  REL-01..REL-16 gate approvals:
  GO / CONDITIONAL GO / NO GO / BLOCKED:
  signer / timestamp / evidence:
~~~

**Không nộp dossier với các giá trị giả thành bản phát hành thật.** Những fields như approved, artifact hash, App Review status, store availability, actual active metrics và signer phải đến từ nguồn evidence có thẩm quyền.

### 24.9. Nguồn tài liệu chính thức để kiểm lúc phát hành

Trước khi thao tác trên App Store Connect, tra cứu **tài liệu Apple đang áp dụng** cho app/version và quyền của operator:

- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/) — tra mục *release a version*, *select an app version release option*, *release a version update in phases*, *availability*, *App Analytics*.
- [Apple Developer — App Review](https://developer.apple.com/app-store/review/) — quy trình và chính sách review.
- [Apple Developer — App Store Connect API](https://developer.apple.com/documentation/appstoreconnectapi) — các resources/trạng thái/API có thể khác giao diện.
- [Apple Developer — TestFlight](https://developer.apple.com/testflight/) — quy trình beta và feedback.
- [Apple Developer — Distributing your app for beta testing and releases](https://developer.apple.com/documentation/xcode/distributing-your-app-for-beta-testing-and-releases) — archive, export và phân phối.
- [Apple Developer — Xcode Documentation](https://developer.apple.com/documentation/xcode) — signing, App Store distribution, diagnostics, organizer.
- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit) — metrics/diagnostics, coverage và collection.
- [Apple Developer — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs) — đọc crash reports/dSYM.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks) — giới hạn thực thi nền.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession) — background transfers theo OS.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata) — lưu dữ liệu và model migration khi phù hợp.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata) — persistence/migration.
- [Apple Developer — StoreKit](https://developer.apple.com/documentation/storekit) — mua hàng, entitlement và transaction validation.
- [Apple Developer — App Privacy Details](https://developer.apple.com/app-store/app-privacy-details/) — disclosure và thu dữ liệu.
- [Apple Developer — App Store Connect overview](https://developer.apple.com/app-store-connect/) — công cụ phân phối và phân tích.

**Lưu ý về độ mới:** tài liệu không cung cấp kiểm chứng thời gian thực từ ASC, App Store Connect API hoặc thiết bị. Những liên kết trên là **các điểm bắt đầu tra cứu chính thức**, không phải bằng chứng rằng từng nút, giới hạn pause, dãy phần trăm, review SLA hoặc đường dẫn con vẫn giống ở ngày phát hành. Phải kiểm trên **ASC account, app version, quốc gia, SDK/Xcode và chính sách thực tế** trước khi thực hiện hành động phân phối.

### 24.10. Sơ đồ kết nối ba lớp quyết định

~~~text
WHEN:
  App Review approval
    + manual/automatic/no-earlier-than release choice
    + UTC/timezone/embargo/territories

WHO/WHEN RECEIVES:
  App Store availability
    + phased automatic-update mechanism when eligible
    + user-initiated manual updates
    + actual install/open/feature exposure

WHAT HAPPENS SAFELY:
  binary/signing/entitlements verified
    + old/new backend compatibility
    + durable offline data / idempotent ACK
    + authentication/tenant rights
    + crash/hang/feedback and incident response
~~~

Ba lớp **không thay thế** nhau. Release timing đúng không làm migration an toàn; phased release không bảo đảm chỉ một nhóm tenant được dùng tính năng; data tests PASS không làm App Review tự được phê duyệt.

### 24.11. Kết luận

**Ghi nhớ:** Khi phát hành iOS, hãy quyết định **khi nào** bản được public bằng lựa chọn release phù hợp App Store Connect và một lịch **UTC có buffer App Review**; phân biệt review approved, store available, installed và active. Với **bản cập nhật đủ điều kiện**, phased release giúp **giảm tốc automatic updates**, nhưng **người dùng vẫn có thể chủ động cập nhật** và Pause **không hạ cấp/thu hồi** những máy đã cài. Hãy kết hợp công cụ store với **feature flags an toàn, backend compatible, migration, dữ liệu offline bền tới ACK và authorization độc lập client**, rồi theo dõi crash/hang/feedback theo **đúng build, population và mẫu số**. Nếu phát hiện mất một ảnh pending hoặc lộ quyền tenant, **NO GO nếu chưa public; PAUSE/INCIDENT và roll-forward repair nếu đã public**—không đợi tỷ lệ crash vượt ngưỡng. **Quản lý thời điểm phát hành tốt là biết cái gì đã thực sự xảy ra trên Store và thiết bị, giới hạn của từng công tắc triển khai, và cách bảo vệ người dùng trước, trong, sau mỗi bản cập nhật.**
