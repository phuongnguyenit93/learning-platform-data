# Quản lý phát hành theo giai đoạn và điều kiện dừng mở rộng trong Unity

Một bản cập nhật trò chơi Unity vượt qua kiểm thử nội bộ vẫn có thể gặp lỗi chỉ xuất hiện khi hàng nghìn người cùng tải tài nguyên, đổi mạng, mở game trên thiết bị yếu hoặc sử dụng các bản lưu từ mùa trước. Phát hành ngay cho toàn bộ người chơi khiến đội vận hành khó giới hạn phạm vi tác động. **Phát hành theo giai đoạn (staged rollout)** giải quyết vấn đề bằng cách đưa phiên bản mới tới **nhóm nhỏ có kiểm soát**, quan sát tín hiệu sức khỏe, rồi mới tăng tỷ lệ phân phối. Nhưng tăng dần chỉ thực sự hữu ích khi có **điều kiện dừng mở rộng (stop/hold gates)** rõ ràng và người chịu trách nhiệm ra quyết định.

Bài thuộc chương **Phát hành và vận hành** của **GAME_UNITY** — phát triển, phát hành trò chơi Unity với Scene, GameObject/prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ta xây một quy trình thực hành cho bản cập nhật `ForestRunner 1.4.0`: định nghĩa các đợt rollout, ghi nhận lỗi/hiệu năng từ Player, dùng policy đánh giá `ADVANCE / HOLD / STOP`, chuẩn bị feature flag và rollback, sau đó thực hành đưa ra quyết định từ số liệu giả định. **Các tỷ lệ, ngưỡng và thời lượng trong bài là ví dụ đào tạo**, không phải giới hạn bắt buộc của Unity, Google Play hay Apple.

## 1. Mục tiêu và kết quả cần bàn giao

Sau bài, bạn có thể:

1. Phân biệt **internal test**, **closed/beta**, **canary**, **staged/phased rollout** và **phát hành rộng**.
2. Lập một **release manifest** có build revision, version, artifact hash, content/catalog version, environment, feature flags và người chịu trách nhiệm.
3. Chọn **mẫu đo và guardrails**: crash-free sessions/users, ANR, startup failures, p95/p99 frame time, bộ nhớ, lỗi tải tài nguyên, lỗi backend và tín hiệu gameplay.
4. Biết **khi nào dừng mở rộng ngay**, khi nào giữ tỷ lệ để chờ dữ liệu, khi nào được tiếp tục.
5. Không nhầm **tạm dừng rollout** với **gỡ bản đã cài**, **rollback binary**, **tắt tính năng từ xa** hoặc **hotfix**.
6. Dùng C# xây một bộ **release gate thuần logic** có kiểm thử NUnit, không dùng client tự quyết định phạm vi phát hành.
7. Thiết kế feature flag/remote configuration có **fallback an toàn** và tương thích với các bản client còn tồn tại.
8. Điều phối phát hành giữa Unity build, Play Console/App Store, backend, CDN/Addressables, QA và đội trực vận hành.

**Sản phẩm cuối bài:** một bản kế hoạch `ForestRunner 1.4.0` với lộ trình tăng tỷ lệ, bảng giám sát, bảng điều kiện `ADVANCE/HOLD/STOP`, đường rollback/mitigation, một bộ NUnit và báo cáo tình huống có đáp án.

## 2. Phát hành theo giai đoạn thực chất gồm những lớp nào?

| Lớp | Đối tượng được kiểm soát | Ví dụ | Điều không nên ngộ nhận |
| --- | --- | --- | --- |
| **Phân phối binary** | Ai được store/update channel cung cấp build mới. | Android staged rollout theo cơ chế của track; iOS phased release theo khả năng App Store. | Tạm dừng phân phối **không tự xóa bản người chơi đã cài**. |
| **Nhóm kiểm thử** | Testers, staff, closed cohort, khu vực/thiết bị mục tiêu. | Internal test/closed test, beta, staged production. | Testers không đại diện đầy đủ mọi máy và hành vi thật. |
| **Feature flags** | Tính năng nào được bật cho người dùng/build hiện có. | Tắt hiệu ứng mới hoặc sự kiện có lỗi. | Không sửa được crash trước lúc client tải config. |
| **Backend rollout** | Version API, database migration, game services. | Deploy API mới tương thích phiên bản 1.3 và 1.4. | Backend rollback có thể không an toàn nếu đã biến đổi dữ liệu không đảo ngược. |
| **Remote content** | AssetBundles/Addressables catalog, CDN, patch data. | Bật gói skin mới cho một nhóm. | Cần khớp Player, shader, catalog và cache; không hoán đổi tùy ý. |
| **Quan sát vận hành** | Khả năng đánh giá an toàn của từng bước. | Crash/ANR/telemetry, frame time, server 5xx, complaint rate. | Thiếu dữ liệu **không tương đương** với không có lỗi. |

Vì những lớp này độc lập, kế hoạch release không thể chỉ viết “10% → 50% → 100%”. Một đợt phân phối 10% có thể khiến 10% người dùng nhận binary mới, nhưng **100% người chơi** cùng gọi API đã đổi nếu backend được triển khai toàn cục. Muốn giới hạn tác động, phải xác định **blast radius ở từng lớp** và đường vô hiệu hóa cho lớp đó.

### 2.1. Staged rollout khác phát hành beta

- **Internal/closed testing:** người dùng được chọn, thường có quyền/đường phân phối riêng, giúp khám phá lỗi trước khi đến production.
- **Canary:** nhóm nhỏ nhận phiên bản/cấu hình mới **trong môi trường có tín hiệu production**; danh sách và tính đại diện phải được kiểm.
- **Staged/phased release:** công cụ phân phối **mở rộng phạm vi người nhận dần** theo chính sách kênh, có thể kiểm soát tỷ lệ và tạm dừng theo những giới hạn của nền tảng.
- **Feature rollout:** bật tính năng từ xa theo cohort độc lập với app version; hữu ích cho thay đổi không đòi native binary.

**Khác biệt cửa hàng ứng dụng:** Google Play có cơ chế staged rollout trên các track phù hợp; App Store có cơ chế phased release cho cập nhật tự động theo điều kiện Apple. **Cách chọn người nhận, thời gian và khả năng pause/resume không giống nhau** và có thể thay đổi. Người dùng có thể **chủ động cập nhật thủ công** theo chính sách cửa hàng ngay cả khi tính năng phân phối theo giai đoạn đang chạy; không dùng một tỷ lệ trong dashboard như cam kết “chỉ đúng từng ấy người có thể cài”. Khi xây runbook, đối chiếu UI/API hiện hành của từng store và kênh phân phối.

### 2.2. Một bản đang ở production không có nghĩa đã được phép mở rộng

Ở từng giai đoạn, một nhóm có thể đã cài `1.4.0`, còn nhóm khác vẫn chơi `1.3.x`. Backend, lưu dữ liệu, remote content và social/multiplayer cần xác định **version compatibility window**. Nếu v1.4 đổi schema save, server phải hiểu cách xử lý cả hai bản hoặc có biện pháp chặn người cũ được thông báo rõ ràng. Không mở rộng chỉ vì build đã được store “Approved”.

## 3. Định nghĩa đợt phát hành cho một bản Unity

Lộ trình mẫu **có thể thay theo sản phẩm**:

| Vòng | Phạm vi gợi ý | Mục tiêu | Điều kiện ra khỏi vòng |
| --- | --- | --- | --- |
| **R0 — QA nội bộ** | Các thiết bị thuộc ma trận tối thiểu, tài khoản test. | Startup, save, input, scene loading, IAP/network, shader/texture. | Build smoke và regression gates PASS. |
| **R1 — closed/beta** | Nhóm tester tự nguyện, môi trường/kênh phù hợp. | Crash/ANR, device coverage, save/backward compatibility. | Không có blocker; telemetry hoạt động. |
| **R2 — production nhỏ** | Ví dụ **5%** phân phối theo cơ chế hỗ trợ. | Tác động thực với số người giới hạn. | Đủ mẫu/thời gian; health gates PASS. |
| **R3 — mở rộng** | Ví dụ **20%**. | Kiểm khi lượng traffic và loại thiết bị phong phú hơn. | Gates PASS, backend/CDN capacity PASS. |
| **R4 — gần toàn bộ** | Ví dụ **50%**. | Kiểm tải lớn, telemetry ổn định, support load. | Gates PASS; không có incident đang mở. |
| **R5 — rộng** | **100%** đối tượng đủ điều kiện. | Hoàn tất mở rộng theo kênh phát hành. | Tiếp tục giám sát, không coi hoàn tất rollout là hết trách nhiệm. |

**5%/20%/50%/100% là lộ trình minh họa**, không phải bắt buộc và cũng không bảo đảm số người chơi tương ứng. Với game mới ít người, mẫu ở 5% có thể quá nhỏ để kết luận; có thể cần **thời gian dài hơn, closed cohort lớn hơn hoặc bước nhảy khác** nhưng phải được QA và release owner duyệt. Với ứng dụng iOS, không ép công cụ phased release phải vận hành theo phần trăm giống Play Console nếu UI/API không cho phép.

### 3.1. Ai có quyền quyết định?

| Vai trò | Câu hỏi cần trả lời | Quyền trong runbook |
| --- | --- | --- |
| **Release owner** | Phiên bản, artifact, mốc rollout, lịch và phụ thuộc. | Chịu trách nhiệm quyết định mở rộng khi đủ gates. |
| **QA lead** | Đã kiểm đúng các build/device/flow có rủi ro? | Chặn khi blocker chưa giải quyết. |
| **Client engineer** | Unity Player, Scene/prefab, shader, save, native SDK có lỗi? | Đề xuất hotfix/cấu hình phù hợp build. |
| **Backend/LiveOps** | API, DB, matchmaking, event economy và remote config an toàn? | Kích hoạt mitigation có quyền, xác nhận tương thích. |
| **Data/Observability** | Denominator, cohort, độ trễ dữ liệu và baseline đáng tin? | Xác nhận gates có đủ dữ liệu để so sánh. |
| **Incident commander/on-call** | Có sự cố đang diễn ra cần dừng ngay không? | Được **STOP/PAUSE** theo quy trình khẩn cấp. |

Không buộc sự cố nghiêm trọng phải chờ cuộc họp định kỳ. Runbook phải có người **được quyền pause rollout ngay** và cách báo cho release owner/nhóm liên quan; quyết định tăng tỷ lệ thường cần **nhiều bằng chứng hơn** quyết định dừng.

## 4. Manifest: khóa chặt bản nào đang phát hành

Trước khi bật R2, xuất một bản manifest nội bộ (từ pipeline release được phê duyệt) với đủ thông tin để mọi log, chart và sự cố có thể **truy ngược chính xác**:

~~~yaml
# Ví dụ nội bộ; không chứa secret hoặc signing private key.
releaseId: "forestrunner-1.4.0-rc3"
sourceRevision: "c7e53b4"        # minh họa
unityEditor: "<record actual Unity version>"
clientVersion: "1.4.0"
androidVersionCode: 140003
androidTrack: "production"
iosBundleVersion: "140003"
contentCatalog: "catalog-2026-12-r3"
backendCompatibility: ["1.3.x", "1.4.x"]
cohort: "store-controlled; see channel runbook"
featureFlagsDefault:
  newBossVfx: false
  experimentalMatchmaking: false
artifactSha256: "<computed hash of signed artifact>"
signingCertificateId: "<public identifier only>"
telemetrySchemaVersion: 3
releaseOwner: "<assigned role/account>"
mitigationRunbookId: "OPS-RELEASE-14"
~~~

**Đây là dữ liệu mẫu**, không phải bản phát hành đã tồn tại. Không chép password, upload token, keystore, Apple P12, private key hoặc license material vào manifest. `artifactSha256` là hash của artifact cụ thể sau bước tạo/ký; không nhầm với fingerprint certificate ký.

### 4.1. Những mối quan hệ cần xác nhận trước khi mở rộng

1. **Binary ↔ backend:** v1.3 và v1.4 cùng hoạt động trong khoảng thời gian triển khai nếu người chơi chưa cập nhật hết.
2. **Binary ↔ remote content:** catalog, shader variants, AssetBundle/Addressables build target và serialization không lệch.
3. **Binary ↔ save:** có migration/recovery; rollback app không làm bản save mới không đọc được ở client cũ nếu không có cơ chế.
4. **Binary ↔ platform SDK:** IAP, auth, analytics, notifications và native plugins đúng version/permission.
5. **Manifest ↔ telemetry:** event phải gắn build/version và cohort để xác định tác động của release, không trộn mọi phiên bản vào một đường tổng.
6. **Manifest ↔ signing/publishing:** store artifact được upload đúng hash/revision/channel đã được duyệt.

Nếu chỉ biết “build mới” mà không biết **exact revision, catalog và backend deployment**, điều tra một crash trong Scene Arena sẽ kéo dài vì mỗi thành viên có thể đang kiểm một tổ hợp khác nhau.

## 5. Lập ngân sách rủi ro và định nghĩa chỉ số đo

Không thể đặt gate chính xác nếu tên metric mơ hồ. “Crash rate 1%” có thể là **số phiên bị crash / số phiên**, **số người bị crash / số người hoạt động** hoặc một metric do store tính theo cách khác. Chúng không đồng nhất.

| Chỉ số | Định nghĩa mẫu của bài | Giá trị khi điều tra |
| --- | --- | --- |
| **Crash-affected sessions** | Số phiên chơi có ít nhất một crash trong khoảng quan sát. | Phát hiện phiên bản/client flow gây thoát bất thường. |
| **Crash-free sessions (%)** | `100 × (1 − crashAffectedSessions / eligibleSessions)`. | Theo dõi mức ổn định trên một denominator nhất quán. |
| **Crash-free users (%)** | `100 × (1 − crashAffectedUsers / activeUsers)`. | Đánh giá mức trải nghiệm người dùng; không lấy thay số phiên. |
| **ANR-affected sessions** | Số phiên liên quan ứng dụng không phản hồi theo **định nghĩa telemetry được kiểm chứng**. | Chủ yếu hữu ích trên các nền tảng có ANR; không ép dùng giả trên iOS. |
| **Startup success** | Tỷ lệ lần khởi động đủ điều kiện đạt được điểm readiness đã định. | Bắt crash/trắng màn hình trước khi vào gameplay. |
| **p95/p99 frame time** | Phân vị frame time của **đúng loại thiết bị, scene, quality và thời gian đo**. | Bắt giật khung hình; FPS trung bình có thể che vấn đề. |
| **Memory/low-memory terminations** | Bộ nhớ và tín hiệu OS kill có thể xác minh. | Tìm crash/memory pressure trên máy yếu. |
| **Content load failure rate** | Số yêu cầu load thất bại / tổng yêu cầu đủ điều kiện theo content version. | Bắt thiếu Addressables/corrupt bundle/CDN. |
| **Backend error rate/latency** | Ví dụ 5xx/timeout và p95 latency cho API gameplay. | Có thể tăng khi người dùng mới đồng loạt đăng nhập. |
| **Gameplay guardrails** | Ví dụ hoàn thành tutorial, mất dữ liệu save, lỗi thanh toán. | Chặn release dù app không crash. |

### 5.1. Mẫu số (denominator) phải đủ rõ

- Một phiên **có nhiều crash event** vẫn chỉ là **một crash-affected session** nếu định nghĩa theo phiên; không chia số event cho số user rồi gọi crash-free sessions.
- Nếu telemetry chỉ upload khi `OnApplicationQuit`, những lần crash nặng có thể không gửi bản ghi kết thúc; metric sẽ **thiên lệch**. Dùng provider crash reporter/OS diagnostics và kiểm cơ chế recovery/flush theo SDK.
- Nếu dữ liệu tới chậm vài giờ, chart nhìn “đẹp” ngay sau rollout có thể chỉ do **chưa đồng bộ đủ sự kiện**. Gate phải xét **độ trễ và completeness**.
- Không so iOS với Android bằng ANR metric giả đồng nhất. Có thể dùng gate riêng từng platform, API, dòng thiết bị, kênh hoặc cohort.
- Không gộp người chơi phiên bản cũ và mới rồi lấy tỷ lệ chung để kết luận bản mới tốt. Phải **slice theo clientVersion/buildId/cohort**.

### 5.2. Ngưỡng dừng và ngưỡng mở rộng không nhất thiết giống nhau

**Dừng khẩn (STOP)** khi gặp tín hiệu có mức độ cao: không vào được game, mất/corrupt save, thanh toán hai lần, lộ dữ liệu, lỗi đăng nhập diện rộng, crash tập trung ở thiết bị được hỗ trợ hoặc một tính năng quan trọng khiến người chơi bị kẹt. Những tín hiệu này có thể đủ nghiêm trọng **trước khi đạt min sample**.

**Giữ nguyên (HOLD)** khi telemetry chưa đủ, không biết đối tượng được phân phối, chưa đủ sample/time, backend chưa có rollback path hoặc một chỉ số mấp mé ngưỡng cần kiểm tra.

**Mở rộng (ADVANCE)** chỉ khi các chỉ số, thời gian quan sát, QA/incident status, backend capacity, recovery plan và người có thẩm quyền cùng đạt.

**Nguyên tắc bất đối xứng:** một bằng chứng đáng tin về lỗi gây mất dữ liệu có thể đủ để dừng, còn thiếu bằng chứng lỗi **không đủ** để mở rộng.

## 6. Thiết kế điều kiện dừng mở rộng cho từng vòng

Đội ForestRunner thống nhất **policy đào tạo** riêng cho `1.4.0`. Đây **không phải SLO mặc định** của một store hoặc tiêu chuẩn dành cho tất cả game. Mọi phép so sánh dùng **cùng một release cohort, platform và thời gian quan sát**.

| Điều kiện | Ngưỡng giả định | Hành động |
| --- | --- | --- |
| Sự cố **P0/P1 đáng tin** (mất dữ liệu, giao dịch sai, crash khởi động diện rộng) | Chỉ cần xác nhận mức độ nghiêm trọng. | **STOP ngay**, không chờ đủ 5.000 phiên. |
| Telemetry thiếu hoặc mất coverage | Không đánh giá được mẫu số/sự kiện. | **HOLD**, sửa luồng đo trước khi mở rộng. |
| Chưa đủ số phiên quan sát | `eligibleSessions < 5.000`. | **HOLD** nếu chưa gặp điều kiện STOP khẩn. |
| Chưa đủ thời gian trong stage | `observationHours < 24`. | **HOLD** để quan sát ít nhất một chu kỳ sử dụng có ý nghĩa. |
| Crash-free sessions ở mẫu đã đủ | Dưới **99,50%**. | **STOP** mở rộng, điều tra/mitigate. |
| ANR-affected sessions ở mẫu đã đủ | Trên **0,20%** trên Android trong ví dụ. | **STOP** mở rộng, điều tra. |
| Hard-stop trước khi đủ mẫu | Sau ít nhất **1.000 phiên**, crash-free dưới **99,00%**, hoặc ANR trên **0,60%**. | **STOP sớm**, không chờ 5.000 phiên. |
| Backend compatibility hoặc recovery chưa được xác minh | Thiếu cam kết hỗ trợ bản cũ hoặc mitigation plan chưa chạy thử. | **HOLD** (nếu đang gây sự cố nghiêm trọng thì STOP). |
| Các điều kiện đã PASS, không có incident mở, owner duyệt | Đủ mẫu/thời gian, telemetry đáng tin và không vi phạm ngưỡng. | Có thể đề xuất **ADVANCE** sang stage được duyệt. |

**Ranh giới chính xác:** tại crash-free **99,50%** và ANR **0,20%**, ví dụ này **cho phép qua** ngưỡng số học; dưới/trên mới STOP. Gate mở rộng không tự động sửa store rollout: nó **đề xuất quyết định cho release owner/incident commander**, người có quyền cần xác nhận dữ liệu và thao tác trên nền tảng.

### 6.1. Cân nhắc baseline và sự đại diện

Ngưỡng tuyệt đối không đủ nếu bản cũ ổn định hơn nhiều. Ví dụ `1.3.9` có crash-free sessions **99,92%** ở cùng cohort, còn `1.4.0` đạt **99,55%**: dù pass ngưỡng tuyệt đối 99,50%, mức giảm **0,37 điểm phần trăm** có thể đáng điều tra. Bổ sung **regression guardrail** theo baseline đã chuẩn hóa để release owner xem xét hoặc HOLD.

Mẫu 5.000 phiên không đồng nghĩa 5.000 người khác nhau. Một nhóm tester chơi 100 lần/ngày không đại diện cho 5.000 người. Cần xem **số người dùng, loại thiết bị, phiên bản Android/iOS, GPU, vùng/kết nối, tải server và thời điểm sử dụng**. Nếu bản cập nhật bổ sung shader URP đắt đỏ chỉ trên Android tầm thấp, tỷ lệ tổng có thể che một nhóm lỗi nhỏ nhưng nghiêm trọng.

### 6.2. Phân loại quyết định bằng ngôn ngữ vận hành

| Quyết định | Ý nghĩa cụ thể | Ai/điều gì xảy ra tiếp |
| --- | --- | --- |
| **ADVANCE** | Đủ điều kiện xem xét tăng tỷ lệ tiếp cận. | Release owner phê duyệt, đổi cấu hình store theo policy, ghi thời điểm và stage. |
| **HOLD** | Giữ nguyên stage, **không tăng tỷ lệ**; chưa xác nhận lỗi mức phải dừng. | Tiếp tục đo, chờ dữ liệu/baseline, sửa telemetry hoặc xác minh recovery. |
| **STOP** | Không mở rộng; tạm dừng phân phối khi kênh cho phép và kích hoạt incident/mitigation. | On-call và release owner xử lý, kiểm người đã cài, đánh giá hotfix/feature kill. |

**STOP không đồng nghĩa “rollback đã thành công”.** Store có thể ngừng phát bản mới tới người chưa nhận nhưng những máy **đã cập nhật** vẫn chạy bản lỗi. Cần xác định riêng cách bảo vệ người đã cài.

## 7. C#: policy đánh giá `ADVANCE/HOLD/STOP`

Tạo `RolloutGate.cs` trong một **assembly thuần C#** dùng cho tooling/CI hoặc dashboard kiểm soát phát hành, không cần gọi trong `MonoBehaviour.Update`. Bộ quy tắc sử dụng các ngưỡng ở mục 6 và **chỉ xử lý dữ liệu đã được thu thập/chuẩn hóa bên ngoài**.

~~~csharp
public enum RolloutDecision
{
    Advance,
    Hold,
    Stop
}

public readonly struct RolloutWindow
{
    public readonly long EligibleSessions;
    public readonly long CrashAffectedSessions;
    public readonly long AnrAffectedSessions;
    public readonly int ObservationHours;
    public readonly bool TelemetryHealthy;
    public readonly bool BackendCompatible;
    public readonly bool RecoveryVerified;
    public readonly bool CriticalIncident;

    public RolloutWindow(
        long eligibleSessions,
        long crashAffectedSessions,
        long anrAffectedSessions,
        int observationHours,
        bool telemetryHealthy,
        bool backendCompatible,
        bool recoveryVerified,
        bool criticalIncident)
    {
        EligibleSessions = eligibleSessions;
        CrashAffectedSessions = crashAffectedSessions;
        AnrAffectedSessions = anrAffectedSessions;
        ObservationHours = observationHours;
        TelemetryHealthy = telemetryHealthy;
        BackendCompatible = backendCompatible;
        RecoveryVerified = recoveryVerified;
        CriticalIncident = criticalIncident;
    }
}

public readonly struct RolloutAssessment
{
    public readonly RolloutDecision Decision;
    public readonly string Reason;

    public RolloutAssessment(
        RolloutDecision decision, string reason)
    {
        Decision = decision;
        Reason = reason;
    }
}

public static class RolloutGate
{
    private const long MinEarlySafetySessions = 1000;
    private const long MinPromotionSessions = 5000;
    private const int MinObservationHours = 24;

    private const decimal MinCrashFreePercent = 99.50m;
    private const decimal MaxAnrPercent = 0.20m;
    private const decimal EarlyCrashFreePercent = 99.00m;
    private const decimal EarlyMaxAnrPercent = 0.60m;

    public static RolloutAssessment Evaluate(RolloutWindow data)
    {
        // Một incident nghiêm trọng được xác minh thì dừng ngay.
        if (data.CriticalIncident)
            return Stop("Critical incident: stop expansion.");

        if (data.EligibleSessions < 0 ||
            data.CrashAffectedSessions < 0 ||
            data.AnrAffectedSessions < 0 ||
            data.CrashAffectedSessions > data.EligibleSessions ||
            data.AnrAffectedSessions > data.EligibleSessions ||
            data.ObservationHours < 0)
        {
            return Hold("Invalid/inconsistent telemetry.");
        }

        if (!data.TelemetryHealthy)
            return Hold("Telemetry missing or unreliable.");

        if (!data.BackendCompatible || !data.RecoveryVerified)
            return Hold("Backend/recovery precondition not verified.");

        if (data.EligibleSessions == 0)
            return Hold("No eligible sessions yet.");

        decimal crashFree = 100m *
            (data.EligibleSessions - data.CrashAffectedSessions) /
            data.EligibleSessions;

        decimal anrAffected = 100m *
            data.AnrAffectedSessions / data.EligibleSessions;

        // Early safety stop nếu lỗi đặc biệt nghiêm trọng và
        // đã có mẫu tối thiểu đủ để tránh quyết định từ 1 phiên.
        if (data.EligibleSessions >= MinEarlySafetySessions &&
            (crashFree < EarlyCrashFreePercent ||
             anrAffected > EarlyMaxAnrPercent))
        {
            return Stop("Early stability threshold breached.");
        }

        if (data.EligibleSessions < MinPromotionSessions ||
            data.ObservationHours < MinObservationHours)
        {
            return Hold("More sessions/time required.");
        }

        if (crashFree < MinCrashFreePercent ||
            anrAffected > MaxAnrPercent)
        {
            return Stop("Promotion stability threshold breached.");
        }

        return new RolloutAssessment(
            RolloutDecision.Advance,
            "Numeric gates passed; human approval still required.");
    }

    private static RolloutAssessment Stop(string reason)
    {
        return new RolloutAssessment(RolloutDecision.Stop, reason);
    }

    private static RolloutAssessment Hold(string reason)
    {
        return new RolloutAssessment(RolloutDecision.Hold, reason);
    }
}
~~~

### 7.1. Đọc đúng ý nghĩa của mã

- `CriticalIncident` được xử lý **trước** min sample: lỗi mất dữ liệu hoặc ảnh hưởng nghiêm trọng cần dừng ngay khi đã xác minh.
- Giá trị đếm âm, crash/ANR vượt số phiên hoặc giờ âm là **dữ liệu không hợp lệ**; policy HOLD, **không** cho qua.
- `TelemetryHealthy=false` trả HOLD, không coi zero crash là sự thật.
- Bộ rule chỉ tính nếu `EligibleSessions > 0` để tránh chia cho zero.
- Ngưỡng STOP sớm cần **ít nhất 1.000 phiên** theo ví dụ. Đây là **giả định để học**, không phải chỉ dẫn bỏ qua các sự cố nghiêm trọng dưới 1.000 phiên.
- Tính phần trăm bằng `decimal` để phép so sánh ngưỡng rõ ràng, không làm tròn trước khi so.
- `BackendCompatible` và `RecoveryVerified` phải được **owner xác nhận có bằng chứng**, không thể do client tự gửi true.
- Kết quả `Advance` **chưa phải quyết định tự động bấm tăng tỷ lệ**. Vẫn cần so baseline, guardrails ngoài mã, QA/incident status và approval.

**Giới hạn rất quan trọng:** cấu trúc này coi ANR là metric hợp lệ, nên **chỉ chạy trực tiếp cho cohort Android đã định nghĩa ANR-affected sessions**. Với iOS/desktop, cần một policy riêng dựa trên signal thật của platform, không điền `AnrAffectedSessions=0` giả rồi cho qua. Nó cũng chưa tính **confidence intervals, baseline regression, phân tầng GPU/OS, sampling bias** hoặc độ trễ ingest chi tiết; những yếu tố đó bắt buộc nằm trong quyết định vận hành.

### 7.2. Ví dụ tính tay trước khi chạy test

| Cửa sổ | Phiên đủ điều kiện | Phiên có crash | Phiên có ANR | Giờ theo dõi | Tính toán | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **W1** | 1.000 | 4 | 1 | 8 | Crash-free **99,60%**, ANR **0,10%**. | **HOLD**: chưa 5.000 phiên/24 giờ. |
| **W2** | 5.000 | 20 | 5 | 30 | Crash-free **99,60%**, ANR **0,10%**. | **ADVANCE** về số học, cần owner duyệt. |
| **W3** | 10.000 | 70 | 15 | 28 | Crash-free **99,30%**, ANR **0,15%**. | **STOP**: dưới 99,50%. |
| **W4** | 5.000 | 10 | 15 | 27 | Crash-free **99,80%**, ANR **0,30%**. | **STOP**: trên 0,20%. |
| **W5** | 2.000 | 30 | 2 | 6 | Crash-free **98,50%**, ANR **0,10%**. | **STOP sớm**: dưới 99,00%. |
| **W6** | 6.000 | 1 | 0 | 25 | Metrics đẹp nhưng telemetry không đáng tin. | **HOLD**. |

Các cửa sổ **độc lập**; **không cộng dồn W1–W6** vì chúng mô tả những tình huống giả định khác nhau. Chúng cũng **không phản ánh một bản phát hành thực tế**. Nếu chọn cửa sổ lăn theo 24 giờ hoặc theo vòng rollout, phải ghi rõ bộ lọc và phương pháp đếm trong dashboard.

### 7.3. NUnit cho quyết định phát hành

Tạo `RolloutGateTests.cs` trong **EditMode Test Assembly** tham chiếu lớp `RolloutGate`. Không cần mở store hoặc backend để kiểm chính sách số học:

~~~csharp
using NUnit.Framework;

public sealed class RolloutGateTests
{
    private static RolloutWindow Window(
        long sessions, long crashes, long anrs,
        int hours = 30, bool telemetryOk = true,
        bool backendOk = true, bool recoveryOk = true,
        bool critical = false)
    {
        return new RolloutWindow(
            sessions, crashes, anrs, hours,
            telemetryOk, backendOk, recoveryOk, critical);
    }

    [Test]
    public void HealthyWindow_ProposesAdvance()
    {
        var result = RolloutGate.Evaluate(
            Window(5000, 20, 5));
        Assert.AreEqual(RolloutDecision.Advance, result.Decision);
    }

    [Test]
    public void SmallWindow_HoldsEvenWithGoodMetrics()
    {
        var result = RolloutGate.Evaluate(
            Window(1000, 4, 1, hours: 8));
        Assert.AreEqual(RolloutDecision.Hold, result.Decision);
    }

    [Test]
    public void CrashThresholdBreach_Stops()
    {
        var result = RolloutGate.Evaluate(
            Window(10000, 70, 15));
        Assert.AreEqual(RolloutDecision.Stop, result.Decision);
    }

    [Test]
    public void AnrThresholdBreach_Stops()
    {
        var result = RolloutGate.Evaluate(
            Window(5000, 10, 15));
        Assert.AreEqual(RolloutDecision.Stop, result.Decision);
    }

    [Test]
    public void EarlyHighCrashRate_Stops()
    {
        var result = RolloutGate.Evaluate(
            Window(2000, 30, 2, hours: 6));
        Assert.AreEqual(RolloutDecision.Stop, result.Decision);
    }

    [Test]
    public void MissingTelemetry_AndInvalidCounts_Hold()
    {
        Assert.AreEqual(
            RolloutDecision.Hold,
            RolloutGate.Evaluate(
                Window(6000, 1, 0, telemetryOk: false)).Decision);

        Assert.AreEqual(
            RolloutDecision.Hold,
            RolloutGate.Evaluate(
                Window(100, 101, 0)).Decision);
    }

    [Test]
    public void CriticalIncident_StopsBeforeAnySamples()
    {
        var result = RolloutGate.Evaluate(
            Window(0, 0, 0, hours: 0, critical: true));
        Assert.AreEqual(RolloutDecision.Stop, result.Decision);
    }

    [Test]
    public void MissingRecoveryProof_Holds()
    {
        var result = RolloutGate.Evaluate(
            Window(10000, 2, 1, recoveryOk: false));
        Assert.AreEqual(RolloutDecision.Hold, result.Decision);
    }
}
~~~

NUnit chỉ chứng minh **hàm quyết định số học hoạt động với input đưa vào**. Nó **không** chứng minh crash reporting đầy đủ, nguồn dữ liệu có đúng build/cohort hay công cụ store được thiết lập chuẩn. Không triển khai API tự tăng tỷ lệ chỉ vì các test của `RolloutGate` đều PASS.

## 8. Gắn version/cohort và đo telemetry trong Unity Player

Muốn biết `1.4.0` đang gặp lỗi hay chỉ có máy dùng `1.3.x` bị mạng chậm, telemetry phải chứa **metadata đủ để lọc**. Nhưng không lấy dữ liệu nhạy cảm tùy tiện hoặc gửi một thiết bị ID cố định cho mọi sự kiện.

### 8.1. Bộ tags tối thiểu

| Nhóm | Field gợi ý | Kiểm soát |
| --- | --- | --- |
| **Bản phát hành** | `clientVersion`, `buildRevision`, `releaseId`, `contentCatalogVersion`. | Build-time immutable; không để tự chỉnh bằng query string. |
| **Nền tảng** | `Application.platform`, OS major version, graphics API/GPU group. | Chỉ thu thập phần cần thiết theo chính sách quyền riêng tư. |
| **Chất lượng** | `QualitySettings.GetQualityLevel()`, render pipeline/quality preset, resolution group. | Không so hai profile GPU khác nhau như một mẫu giống nhau. |
| **Gameplay** | `sceneId`, mode, startup phase, load stage, feature flag version. | Không gửi inventory/PII thô khi chỉ cần nhãn trạng thái. |
| **Phân phối** | Channel/track, rollout stage/cohort do **hệ thống đáng tin** xác định. | Tránh gán cohort bằng số ngẫu nhiên thay đổi mỗi lần khởi động. |
| **Sự kiện** | Event name, timestamp, session ID ngắn hạn, outcome, duration. | Sampling và retention rõ ràng, không log access token. |

Các tham số `Application.version` và `Application.platform` là metadata hữu ích trong Unity, nhưng một mình chúng **không chứng minh** đúng build revision hay bản Addressables catalog nào đang tải. Những giá trị đó cần có bước inject/ghi nhận trong release pipeline và kiểm sau build.

### 8.2. Ví dụ C# tạo context dùng chung

Tạo `ReleaseDiagnosticsContext.cs` trong runtime assembly. Đây là **mẫu tạo metadata local**, không phải crash reporter:

~~~csharp
using UnityEngine;
using UnityEngine.Rendering;

public readonly struct ReleaseDiagnosticsSnapshot
{
    public readonly string ClientVersion;
    public readonly string BuildRevision;
    public readonly string ContentCatalog;
    public readonly RuntimePlatform Platform;
    public readonly GraphicsDeviceType GraphicsApi;
    public readonly int QualityIndex;

    public ReleaseDiagnosticsSnapshot(
        string clientVersion,
        string buildRevision,
        string contentCatalog,
        RuntimePlatform platform,
        GraphicsDeviceType graphicsApi,
        int qualityIndex)
    {
        ClientVersion = clientVersion;
        BuildRevision = buildRevision;
        ContentCatalog = contentCatalog;
        Platform = platform;
        GraphicsApi = graphicsApi;
        QualityIndex = qualityIndex;
    }
}

public sealed class ReleaseDiagnosticsContext : MonoBehaviour
{
    // Các giá trị phải đến từ pipeline release được duyệt,
    // không lấy ngẫu nhiên mỗi lần mở ứng dụng.
    [SerializeField] private string buildRevision = "unset";
    [SerializeField] private string contentCatalog = "bundled";

    public ReleaseDiagnosticsSnapshot ReadSnapshot()
    {
        return new ReleaseDiagnosticsSnapshot(
            Application.version,
            buildRevision,
            contentCatalog,
            Application.platform,
            SystemInfo.graphicsDeviceType,
            QualitySettings.GetQualityLevel());
    }
}
~~~

**Mục đích:** các hệ thống crash/performance analytics có thể đọc snapshot này và gắn các trường **phù hợp chính sách thu thập** vào events. Ví dụ chưa có transport, không tự gửi telemetry ra Internet và không bảo đảm cấu hình crash reporting. Đưa build metadata tới client phải nhất quán với manifest đã ký và được QA kiểm; một chuỗi `"unset"` trong bản release là lỗi đóng gói cần chặn.

### 8.3. Crash telemetry khác logging thường

- `Debug.LogError` cho biết lỗi **trong một process/log** khi ứng dụng còn chạy; nó **không phải** bộ đếm crash-free sessions.
- Crash native/OS kill có thể xảy ra trước khi Unity flush telemetry. Nên dựa vào **provider crash/ANR được hỗ trợ trên target, store diagnostics và server-side events** để đối chiếu coverage.
- Client có thể offline nhiều giờ trước khi sự kiện được gửi; cần theo dõi **ingestion lag** và tỷ lệ phiên đủ điều kiện có báo cáo.
- Nếu bản mới crash ở ngay splash screen trước khi SDK telemetry khởi tạo, chỉ xem event có gửi từ bản mới sẽ tạo **survivorship bias**. Cần store OS crash diagnostics, startup markers, support logs và test thiết bị.
- Dùng báo cáo **aggregate theo nhóm thiết bị**, không phát tán device ID/username, token, payload người dùng hay địa chỉ mạng không cần thiết trong dashboard.

### 8.4. Dữ liệu hiệu năng trên thiết bị đích

Game Unity có thể chạy ổn trên Editor desktop nhưng quá tải ở mobile:

- Theo dõi **CPU main/render thread**, GPU frame time, `GC.Alloc`/GC spikes, low-memory terminations.
- So **p95/p99 frame time** tại cùng Scene, quality, resolution/GPU group và mức nhiệt tương đối; không lấy FPS trung bình thay cho giật khung hình.
- Theo dõi **thời gian load Scene/prefab/Addressables**, cache miss, lỗi SHA/hash/content catalog và CDN.
- Với network multiplayer, thêm **join success, disconnect rate, RTT/p95, session startup**, nhưng không tính mỗi lần disconnect tự nguyện là network outage.
- Khi user gặp lỗi sau update, so phiên bản cũ và mới **cùng phân khúc**, có tính đến giờ cao điểm/sự kiện gameplay thay đổi.

**Không để một chỉ số tổng che lỗi nghiêm trọng ở nhóm nhỏ.** Nếu chỉ 1% người dùng trên GPU cũ gặp màn hình đen 100% số lần mở `Arena`, tỉ lệ crash tổng có thể vẫn đẹp; đó vẫn có thể là STOP cho target đó.

## 9. Cohort, feature flag và đường tắt tính năng có kiểm soát

**Feature flag** giúp vô hiệu hóa tính năng đang chạy khi binary đã được phân phối. Nhưng flag không phải một nút “rollback mọi thứ”: nó chỉ có tác dụng nếu client có **code xử lý flag, đường fallback hợp lệ và thời điểm nhận config trước khi tính năng gây lỗi**.

### 9.1. Cách chọn cohort không đổi liên tục

Một rollout feature theo cohort cần giữ người chơi trong cùng nhóm khi họ đóng/mở game:

1. Backend/live-ops gán **bucket ổn định** từ identity đã xác thực hoặc mã giả danh được cấp phù hợp quyền riêng tư; không gửi secret salt xuống client.
2. Lưu **release/flag version** và các quy tắc chọn nhóm; người dùng cùng cohort thường có trải nghiệm nhất quán qua các lần đăng nhập.
3. Nếu cùng tài khoản đăng nhập nhiều thiết bị, quyết định server-side có thể nhất quán hơn quyết định local random trên từng máy.
4. Với multiplayer, tính năng ảnh hưởng **trạng thái game/luật chơi** phải được server làm chủ; một client flag không được tự thay damage/loot/currency.
5. Kiểm nhóm **disabled** hoạt động bình thường; branch fallback phải được test như feature mới.

**Không dùng `string.GetHashCode()` làm thuật toán cohort bền vững.** Kết quả hash đó không được thiết kế như một định danh cross-process/cross-platform ổn định cho rollout. Dùng assignment/hashing được backend định nghĩa, version hóa và có khả năng kiểm audit.

### 9.2. C#: gate cho một tính năng tùy chọn

Ví dụ `newBossVfx` là **hiệu ứng hình ảnh**, không quyết định số máu hoặc thưởng. Backend cung cấp `bucket 0..9999` cho người dùng và phần trăm được bật; trường này có thể dùng client-side vì **không cấp quyền/bảo mật**. Một emergency kill flag sẽ có ưu tiên cao nhất:

~~~csharp
public static class OptionalBossVfxGate
{
    // Gate dùng cho cosmetic feature. Không dùng nó
    // để cấp quyền mua vật phẩm hoặc anti-cheat.
    public static bool CanEnable(
        bool configVerified,
        bool killSwitch,
        bool deviceSupportsEffect,
        int stableBucket,
        int rolloutPercent)
    {
        if (!configVerified || killSwitch ||
            !deviceSupportsEffect)
            return false; // Fallback hiệu ứng đơn giản.

        if (stableBucket < 0 || stableBucket > 9999 ||
            rolloutPercent < 0 || rolloutPercent > 100)
            return false; // Không chấp nhận config sai.

        return stableBucket < rolloutPercent * 100;
    }
}
~~~

**Giải thích:** với `rolloutPercent=20`, các bucket `0..1999` được bật, tức **20% không gian bucket** theo thuật toán minh họa. Điều này không bảo đảm **chính xác 20% người dùng thực** nếu việc gán bucket bị lệch hoặc số người ít. Cờ `configVerified` là **kết quả kiểm schema/source/version ở tầng tải config**, không phải client tự công bố rằng mọi response đều đáng tin. Nếu config không tải được, mặc định **tắt VFX tùy chọn**.

Nếu config được tải từ backend:

- Có `schemaVersion`, giới hạn kích thước và thời hạn; không áp JSON bất kỳ lên GameObject bằng tên property do server gửi.
- Client xác minh kết quả tải và giữ last-known-good config **chỉ khi chính sách cho phép**; với **kill switch**, cần tránh cache lâu khiến client tiếp tục bật lỗi.
- Không làm màn hình tối/không vào game khi optional VFX bị tắt; có effect mặc định đã được QA trên GPU yếu.
- Ghi event flag version/cohort an toàn để so crash và GPU frame time của hai nhóm.

### 9.3. Ba loại lỗi không thể sửa bằng kill switch

| Lỗi | Vì sao flag không đủ |
| --- | --- |
| Native plugin crash **trước khi tải remote config** | App chưa thể nhận cờ; cần dừng phân phối, hotfix binary hoặc xử lý riêng từ khâu startup. |
| File save v1.4 đã ghi schema không đọc được ở v1.3 | Tắt feature không khôi phục byte save; cần migration/backward-compatibility/backup. |
| Backend đã xóa cột DB cần cho client cũ | Client flag không sửa được server schema đã thay đổi; cần migration compatibility hoặc phục hồi DB theo runbook. |

Với online economy hoặc giao dịch, kill switch client **không phải cơ chế kiểm soát quyền**: người dùng có thể sửa client. Backend phải từ chối các hành động server-authoritative đã bị tạm dừng.

## 10. Biện pháp giảm tác động và rollback theo từng lớp

Khi phát hiện lỗi, chọn biện pháp **nhanh nhất nhưng đủ hiệu lực**. Mỗi lựa chọn có phạm vi, thời gian và điều kiện riêng:

| Biện pháp | Tác động thực sự | Giới hạn |
| --- | --- | --- |
| **Pause/stop staged distribution** | Không mở rộng thêm tới nhóm chưa nhận, nếu kênh hỗ trợ. | Người đã cài bản lỗi **vẫn có bản đó**; manual updates/store rules có thể khác. |
| **Disable remote feature** | Tắt code path/tính năng đã hỗ trợ fallback. | Chỉ khi client còn nhận config và không crash trước đó. |
| **Backend feature guard** | Chặn API/gameplay action rủi ro trên server. | Có thể giảm trải nghiệm/tạm dừng sự kiện; cần thông báo người chơi. |
| **Rollback backend deployment** | Quay về bản service trước nếu còn tương thích dữ liệu và clients. | DB migration không tương thích có thể làm rollback nguy hiểm hơn. |
| **Rollback remote content** | Khôi phục catalog/bundle đã kiểm. | Cache, hash, asset dependencies và version clients phải hợp lệ. |
| **Hotfix client** | Sửa crash/native code/schema và phát build mới. | Phải qua review, ký/duyệt store và rollout mới; không lập tức thay bản đã cài. |
| **Temporarily disable problematic platform/feature** | Hạn chế tác động ở GPU/OS/region bị lỗi, nếu sản phẩm có policy. | Không suy từ một thiết bị để chặn toàn bộ OS; cần bằng chứng. |

### 10.1. Vì sao rollback binary khó hơn rollback feature?

Trên nhiều kênh phát hành mobile, người dùng **không tự động quay về versionCode/build number thấp hơn** khi team “gỡ bản mới”. Bản đã cài có thể tiếp tục chạy, còn store chỉ kiểm soát việc **phân phối bản tiếp theo** theo quy tắc hiện hành. Vì thế cần:

- Dùng **hotfix với version/build number hợp lệ theo store**, không giả định được phát lại một artifact cũ với version thấp hơn.
- Giữ backend tương thích **N và N−1** hoặc version window đã công bố.
- Thiết kế save migration **có backup và đường xử lý bản cũ**, không viết dữ liệu không thể đọc lại mà không có phương án phục hồi.
- Với Addressables, giữ catalog/AssetBundles của các client còn tồn tại, tránh xóa CDN paths ngay sau khi release mới.
- Nếu bản lỗi có crash startup, dừng store distribution + phát hotfix; không hy vọng người dùng tự mở được app để nhận remote config.

### 10.2. Database migration kiểu expand → migrate → contract

Khi API v1.4 cần một field mới:

1. **Expand:** thêm field/table/index theo cách client/backend cũ vẫn hoạt động.
2. **Migrate:** ghi/đọc tương thích, backfill dữ liệu, chạy kiểm thử cả hai client versions.
3. **Rollout:** mở rộng binary sau khi backend sẵn và có cách hãm rủi ro.
4. **Contract:** chỉ xóa schema cũ khi không còn client/service cần nó, dữ liệu đã an toàn và rollback window được đóng.

Đừng drop cột cũ ngay khi 5% người dùng nhận v1.4. Với game multiplayer, **protocol/version negotiation** và server-authoritative state cũng phải được kiểm; hai client versions có thể không chơi cùng session nếu luật gameplay diverge, khi đó cần chính sách tương thích hoặc tách pool có thông báo.

### 10.3. Remote content và Addressables

Nếu rollout đi kèm catalog mới:

- Quản lý **catalog hash/version** theo release ID, dependency và bundle build target.
- Không trộn asset từ content build của một Unity/URP package khác mà chưa xác nhận tương thích.
- Giữ bộ content cũ trong thời gian người chơi cũ còn truy cập; không thay file cùng URL mà **cache/CDN** vẫn trả bytes khác với manifest hash.
- Khi rollback content, kiểm Scene/prefab/shader trên Player cũ và mới, đặc biệt asset serialization/variants.
- Với bản download dở, staging/corrupt cache phải có cách retry/cleanup mà không xóa save và không tạo vòng tải vô hạn.

**Không triển khai biện pháp rollback lần đầu khi sự cố đang xảy ra.** Runbook cần được diễn tập trên staging/test track, bao gồm xác minh kho backup, quyền truy cập dashboard và khả năng tắt flag trong điều kiện backend gặp lỗi.

## 11. Runbook vận hành: từ phát hiện đến quyết định mở rộng

Runbook cần ghi **người phụ trách và hành động cụ thể**, không dừng ở dòng “theo dõi crash”. Mỗi stage có một **go/no-go checkpoint** và kênh liên lạc khi không đạt.

### 11.1. Trước khi tăng tỷ lệ

1. Release owner xác nhận **manifest, artifact hash, signing, đúng store track và rollout stage đang active**.
2. QA ký xác nhận regression trên thiết bị tối thiểu, save upgrade/downgrade strategy, nội dung remote, IAP, login, scene transitions, thiết bị có GPU yếu.
3. Backend xác nhận **API version N/N−1**, database migration và giới hạn traffic; CDN/Addressables có content version đúng.
4. Data owner xác minh **telemetry schema, ingest delay, crash reporting coverage, dashboard filters/cohort**, baseline release cũ.
5. On-call kiểm **quyền pause rollout, kill switch, rollback backend, release hotfix** và người thay thế nếu vắng mặt.
6. Đảm bảo **không có P0/P1 chưa đóng**; nếu có blocker mới, **không tăng stage**.
7. Ghi **đối tượng/phần trăm trước và sau**, người duyệt, thời điểm, ticket, đường tới dashboard và planned observation window.

### 11.2. Khi xuất hiện dấu hiệu bất thường

~~~text
Alert, support report hoặc metric vượt ngưỡng
                    |
                    v
Xác minh nguồn, releaseId, cohort, platform
                    |
             +------+------+
             |             |
     Critical/credible   Chưa đủ bằng chứng
             |             |
             v             v
          STOP            HOLD
             |             |
             v             v
    Pause expansion   Kiểm ingestion/QA,
    + incident       lấy thêm mẫu, không tăng %
             |
             v
    Phân biệt lớp lỗi:
    binary / remote config / content / backend
             |
             v
    Chọn mitigation được duyệt
             |
             v
    Kiểm người đã cài + người chưa cài
             |
             v
    Theo dõi post-mitigation, báo kết quả
             |
             v
  New release decision; không tự resume ngay
~~~

**Dừng mở rộng trước, xác minh nguyên nhân song song** khi tín hiệu nguy hiểm đáng tin. Đừng đợi phân loại chính xác shader, native SDK hay CDN rồi mới bấm pause nếu lỗi đang ảnh hưởng nghiêm trọng.

### 11.3. Danh sách câu hỏi khi STOP

| Câu hỏi | Ai trả lời? | Evidence cần có |
| --- | --- | --- |
| Bản nào lỗi, từ lúc nào và ở stage bao nhiêu? | Release + Data | Release manifest, store dashboard, timestamp, cohort. |
| Số máy đã cài còn tiếp tục bị ảnh hưởng là bao nhiêu? | Store Ops + Analytics | Device adoption, active sessions của build, không suy chỉ từ % rollout. |
| Lỗi chỉ ở một GPU/OS/region hay toàn phiên bản? | Client/QA | Crash stack, GPU/device slice, Player logs, repro. |
| Có mất save, IAP, giao dịch hay dữ liệu cá nhân không? | Backend/Security/QA | Incident severity, server logs đã giới hạn quyền. |
| Tắt flag có giúp người dùng đã cài không? | LiveOps/Client | Cách client nhận config, last-known-good, startup ordering. |
| Có thể rollback backend/content mà không phá client cũ? | Backend/Content | Compatibility matrix, migration/backup test, catalog hash. |
| Cần hotfix binary hay có mitigation không cần store review? | Release/Client | Root-cause hypothesis và smoke/QA matrix. |
| Điều kiện nào cho phép resume? | Incident Commander + Release Owner | Evidence phục hồi, clean observation window, approval. |

Một incident không nhất thiết do game client: CDN hết hạn token, backend 5xx hoặc Play Console provisioning cũng có thể ảnh hưởng launch. Nhưng **nếu người chơi đang gặp lỗi**, pipeline vẫn cần STOP/HOLD theo tác động thay vì đổ trách nhiệm giữa nhóm rồi tiếp tục rollout.

### 11.4. Resume là một quyết định phát hành mới

Sau khi đã STOP:

1. Xác định **mitigation đã được áp lên những ai** và có giải quyết cả người đã cài hay chưa.
2. Nếu tạo hotfix mới, coi đây là **releaseId/artifact/version khác**, chạy lại smoke và gates; không ghi đè kết quả của bản lỗi.
3. Kiểm telemetry của **cohort mới sau mitigation**, không lấy số liệu trước sự cố để chứng minh đã hồi phục.
4. Kiểm hồi quy phần backend/content và kết quả support tickets; không chỉ chờ crash rate xuống do người dùng ngừng mở game.
5. Có **approval minh bạch** trước khi resume/tăng tỷ lệ; ghi lý do, rủi ro còn lại và người chịu trách nhiệm.

Đối với sự cố P0/P1, ưu tiên bảo vệ người đã bị ảnh hưởng, có thể cần thông báo trong game/store/support và bù/trả lại dữ liệu theo chính sách, trước cả việc bàn đến tăng trưởng rollout.

## 12. Dashboard và báo cáo phát hành đọc được bởi người trực

Một dashboard vận hành nên giúp trả lời trong vài thao tác: “**Ai** đang dùng bản nào? **Có sự cố gì**? **Đủ dữ liệu chưa**? **Nên STOP/HOLD/ADVANCE**?”

### 12.1. Bố cục dashboard gợi ý

| Nhóm bảng | Hiển thị | Không được thiếu |
| --- | --- | --- |
| **Release identity** | releaseId, build, signing artifact hash, content catalog, backend deployment, stage. | Timestamp đổi stage và người phê duyệt. |
| **Adoption** | Số installs/active users/sessions của bản 1.3 và 1.4, store channel. | Phân biệt install đủ điều kiện và active sessions; độ trễ báo cáo. |
| **Client stability** | Crash-free sessions/users, crash stacks, startup success, Android ANR. | Mẫu số, cohort, số mẫu, OS/device segmentation. |
| **Performance** | p95/p99 frame time, GC/memory, load scene, frame pacing trên thiết bị mục tiêu. | So baseline cùng Scene/quality/GPU class. |
| **Live services** | API 5xx, latency, auth, matchmaking, CDN error, content hash failures. | Backend/content deployment ID và region. |
| **Gameplay** | Tutorial completion, purchase success, save/load errors, support issues. | Định nghĩa event/retention; không dùng raw PII. |
| **Decision board** | Gate values, STOP/HOLD/ADVANCE, blockers và owner. | Link đến evidence và mitigation plan. |

Không ghi token, tài khoản cá nhân, save file, địa chỉ mạng chi tiết hoặc chuỗi dữ liệu nhạy cảm không cần thiết lên dashboard có nhiều người xem. Dùng aggregate/correlation IDs phù hợp quyền truy cập.

### 12.2. Dữ liệu chưa đủ cũng phải hiển thị

Một biểu đồ không có điểm dữ liệu có thể do **trò chơi không gửi event**, dashboard chưa cập nhật hoặc filter sai, chứ không nhất thiết tỉ lệ lỗi bằng 0. Mỗi gate cần trường như:

~~~text
ReleaseId        : forestrunner-1.4.0-rc3
ClientPlatform   : Android
RolloutStage     : R2 (configured 5%)
Window           : stage start -> current checkpoint
EligibleSessions : 5000
CrashSessions    : 20
AnrSessions      : 5
ObservationHours : 30
IngestionHealth  : COMPLETE / DELAYED / UNKNOWN
Baseline         : 1.3.9, matched cohort / not available
CriticalIncident : NO / YES / UNKNOWN
Decision         : ADVANCE / HOLD / STOP
ApprovedBy       : <release owner role, no secret>
Notes            : link to dashboard and issue IDs
~~~

**UNKNOWN không được tự đổi thành NO.** Với P0/P1 incident status chưa xác minh hoặc không có on-call trực, release owner phải HOLD tới khi kiểm được rủi ro; không đơn giản truyền `criticalIncident=false` vào `RolloutGate` rồi bấm mở rộng.

### 12.3. Bảng baseline theo cùng nhóm thiết bị

Ví dụ so **Android GPU group L**, quality Low, Scene Arena, giờ cao điểm:

| Chỉ số | v1.3.9 baseline (giả định) | v1.4.0 R2 (giả định) | Nhận xét |
| --- | ---: | ---: | --- |
| Crash-free sessions | **99,92%** | **99,60%** | Giảm **0,32 điểm phần trăm** dù vẫn trên ngưỡng 99,50%. |
| p95 GPU frame time | **15,0 ms** | **19,0 ms** | Tăng **4,0 ms** trong cùng test conditions. |
| Load Arena p95 | **2,1 s** | **3,0 s** | Tăng **0,9 s**, cần kiểm AssetBundle/scene changes. |
| Content load failures | **0,05%** | **0,40%** | Có thể liên quan catalog/CDN. |

Trên cùng một stage, bộ rule ở mục 7 có thể trả **ADVANCE** nếu chỉ xem crash/ANR và đủ mẫu; nhưng dashboard **nêu rõ regression** để người có quyền chọn **HOLD** và điều tra. Chỉ dùng một hàm điểm số tổng không đủ khi các guardrails chuyên biệt bị vi phạm.

## 13. Kiểm thử rollout trước production

Kiểm thử rollout là kiểm tra **cơ chế release và recovery**, không chỉ compile Player:

### 13.1. Dry-run kịch bản có kiểm soát

| Thử nghiệm | Cách làm | Điều kiện PASS |
| --- | --- | --- |
| **Read-only gate** | Đưa số liệu giả định vào `RolloutGate`. | Dự kiến đúng ADVANCE/HOLD/STOP, không tự gọi store API. |
| **Telemetry outage** | Tắt hoặc làm trễ pipeline ingest trong môi trường test. | Trả HOLD, UI báo dữ liệu không đáng tin. |
| **Critical incident** | Đặt flag incident đã xác minh trong fixture. | Trả STOP dù chưa đạt 5.000 phiên. |
| **Feature kill** | Tắt `newBossVfx` từ config staging. | Client bật fallback visual; không crash và không mất HUD/gameplay cue. |
| **Remote config offline** | Ngắt endpoint config test. | Optional feature về safe default theo policy, không khóa core loop. |
| **Old/new client** | Chạy 1.3.x và 1.4.x với backend test cùng lúc. | API/save/matchmaking tuân compatibility đã cam kết. |
| **Content rollback** | Đổi về catalog staging cũ đã kiểm. | Không missing prefab/shader và hash đúng ở các Player được hỗ trợ. |
| **Pause drill** | Tạm dừng rollout trên test channel/dry-run theo kênh hỗ trợ. | Owner có quyền; ghi lại trạng thái và xác minh không tự mở rộng. |
| **Hotfix drill** | Tạo bản sửa với version mới trên test track. | Artifact ký/hợp lệ; smoke và release notes cập nhật. |

**Đừng thử pause/rollback trên production khi không được ủy quyền.** Chọn test track, staging backend và dữ liệu giả. Trên một số store, khả năng mô phỏng đầy đủ cơ chế production khác với test track; nêu rõ phần chưa thử và giữ bước xác minh thủ công khi mở R2.

### 13.2. Player smoke cho GAME_UNITY

Trước mỗi vòng lớn:

1. **Khởi động sạch:** cài mới, mở app, login/guest session, vào main menu.
2. **Upgrade:** nâng từ bản `1.3.x` đã có save sang `1.4.0`; xác nhận save migration, camera/quality/input giữ đúng.
3. **Vòng chơi:** load `Arena`, nhặt item, trigger combat, thắng/thua, quay về `Lobby` hoặc menu.
4. **Đồ họa/âm thanh:** material/shader URP/Built-in/HDRP đúng project, VFX, UI, Audio Mixer; ít nhất một thiết bị GPU thấp.
5. **Mạng:** login, retry API, mất kết nối, vào lại phiên Netcode nếu sản phẩm hỗ trợ; kiểm backend version compatibility.
6. **Remote content:** tải catalog/AssetBundles, offline cache và content rollback path; không crash do bundle thiếu.
7. **Monetization:** đường IAP/entitlement phù hợp sandbox của store; không dùng giao dịch thật để test nếu không cần.
8. **Hiệu năng:** CPU/GPU p95/p99, memory, nhiệt, ANR/crash signal trên Player thực.

**Không dùng Editor PlayMode PASS thay cho Android/iOS Player PASS.** Các bug chỉ trên IL2CPP, plugin native, texture format hoặc OS permission có thể xuất hiện sau khi build. Cần đo trên đúng nhóm thiết bị người chơi sẽ dùng.

### 13.3. Chu kỳ quan sát khi tăng stage

Mỗi lần tăng từ R2 lên R3 hoặc R3 lên R4 phải có **cửa sổ quan sát mới**, xác nhận đã có traffic từ nhóm vừa mở rộng; không lấy lại cùng 5.000 phiên của stage trước để tự động vượt tiếp ba mốc. Đồng thời lưu dữ liệu cumulative để so trend dài hạn, nhưng tránh **double counting** và ghi rõ cửa sổ được dùng cho gate.

Không chạy quyết định chỉ theo lịch kiểu “sau 24 giờ chắc chắn tăng”. **24 giờ là điều kiện tối thiểu trong demo**, chưa phải điều kiện đủ; nếu chưa đủ sample, backend load khác thường hoặc nhân sự trực không có, HOLD là kết quả phù hợp.

## 14. Bài thực hành: quyết định có mở rộng ForestRunner 1.4.0?

### 14.1. Đề bài và giả định

Game `ForestRunner` đã qua R0/R1 và dự kiến rollout Android production theo các mốc **5% → 20% → 50% → 100%** nếu cửa hàng/phạm vi phân phối hỗ trợ. Build có revision `c7e53b4`, backend hỗ trợ `1.3.x` và `1.4.x`, content catalog `catalog-2026-12-r3`. Dữ liệu ở bảng dưới **hoàn toàn giả định**, mỗi dòng là một **tình huống độc lập**, không cộng dồn các số liệu.

Quy tắc đào tạo của `RolloutGate`:

- Dừng ngay khi có `CriticalIncident=true`.
- Khi telemetry không đáng tin hoặc backend/recovery chưa xác minh: **HOLD**.
- STOP sớm nếu ít nhất **1.000 phiên** và crash-free dưới **99,00%** hoặc ANR trên **0,60%**.
- Muốn ADVANCE phải có ít nhất **5.000 phiên** và **24 giờ** quan sát sau stage change.
- Sau khi đủ mẫu/thời gian, crash-free phải **≥ 99,50%** và ANR phải **≤ 0,20%**.
- Mọi ngưỡng số học được tính theo **Android sessions** trong cùng release cohort; người duyệt vẫn phải xem baseline và các guardrails khác.

| Case | Phiên đủ điều kiện | Phiên crash | Phiên ANR | Giờ | Telemetry / ghi chú |
| --- | ---: | ---: | ---: | ---: | --- |
| **A** | 1.000 | 4 | 1 | 8 | Healthy, không có critical incident. |
| **B** | 5.000 | 20 | 5 | 30 | Healthy; baseline v1.3.9 cùng cohort crash-free **99,92%**. |
| **C** | 10.000 | 70 | 15 | 28 | Healthy, backend/recovery PASS. |
| **D** | 5.000 | 10 | 15 | 27 | Healthy, backend/recovery PASS. |
| **E** | 2.000 | 30 | 2 | 6 | Healthy, backend/recovery PASS. |
| **F** | 6.000 | 1 | 0 | 25 | Telemetry **không đáng tin**; nghi thiếu startup events. |
| **G** | 0 | 0 | 0 | 0 | Phát hiện **mất save sau update** và đã xác nhận P0/P1. |
| **H** | 5.000 | 10 | 3 | 30 | Metrics tốt; backend chưa xác minh rollback compatibility. |

Tình huống riêng cho feature rollout: `newBossVfx` được bật theo **20% bucket**, có `configVerified=true`, GPU đủ hỗ trợ và `killSwitch=false`. Hai người chơi có `stableBucket=1999` và `stableBucket=2000`. Sau khi nhận báo cáo hiệu ứng khiến tầm nhìn khó đọc, on-call bật `killSwitch=true`.

### 14.2. Nhiệm vụ cần hoàn thành

1. Tính **crash-free sessions** và **ANR-affected sessions** của A–H theo đúng mẫu số.
2. Gán **ADVANCE/HOLD/STOP** dựa trên `RolloutGate` cho từng case. Nếu kết quả số học là ADVANCE nhưng baseline/guardrails đáng nghi, ghi thêm **quyết định vận hành đề xuất**.
3. Với C và D, cho biết cần **pause staged rollout** và điều tra metric nào trước.
4. Với E, giải thích vì sao có thể STOP **trước 5.000 phiên** dù chưa đủ 24 giờ.
5. Với F, cho biết tại sao **0 ANR trong dashboard chưa phải bằng chứng bản build ổn định**.
6. Với G, đề xuất các bước giảm tác động cho **người đã cài** v1.4 và người **chưa nhận** v1.4; không giả định có thể gỡ binary từ máy.
7. Với H, xác định bằng chứng backend nào cần có trước khi phát hành tiếp.
8. Tính kết quả `OptionalBossVfxGate.CanEnable` cho bucket 1999/2000 với 20%, rồi khi kill switch bật.
9. Kiểm giả định iOS: nếu team triển khai qua phased release, có được phép dùng nguyên tỷ lệ Android làm lệnh điều khiển iOS không? Vì sao?
10. Viết một báo cáo GO/NO-GO ngắn gồm releaseId, stage, artifact hash, số đo, câu hỏi chưa có dữ liệu, owner và kế hoạch mitigation.

### 14.3. Đáp án tính toán và quyết định

Áp dụng `100 × (1 − crashes/sessions)` và `100 × (anrs/sessions)`:

| Case | Crash-free sessions | ANR-affected sessions | Kết quả rule | Phân tích vận hành |
| --- | ---: | ---: | --- | --- |
| **A** | **99,60%** | **0,10%** | **HOLD** | 1.000 phiên/8 giờ chưa đủ promotion window. |
| **B** | **99,60%** | **0,10%** | **ADVANCE** | Số học PASS; nhưng baseline 99,92% → giảm **0,32 điểm phần trăm**. Nên **HOLD để điều tra regression** nếu policy baseline đặt ngưỡng phù hợp, trước khi owner cho phép tăng. |
| **C** | **99,30%** | **0,15%** | **STOP** | Crash-free dưới 99,50%, dù ANR không vượt. |
| **D** | **99,80%** | **0,30%** | **STOP** | ANR trên 0,20%, dù crash-free tốt. |
| **E** | **98,50%** | **0,10%** | **STOP sớm** | Đã ≥ 1.000 phiên và crash-free dưới 99,00%. |
| **F** | **99,9833...%** | **0% theo số được gửi** | **HOLD** | `TelemetryHealthy=false`: không tin kết luận số học. |
| **G** | **Không tính được** | **Không tính được** | **STOP ngay** | Sự cố mất save nghiêm trọng được xác nhận, không chờ mẫu. |
| **H** | **99,80%** | **0,06%** | **HOLD** | `BackendCompatible/RecoveryVerified` chưa đủ bằng chứng. |

Khi làm bài, **không** dùng `case G = 100% crash-free` chỉ vì có zero crashes trên zero sessions; **0/0 không xác định**. Các con số ở F có thể tính theo dữ liệu đã được đưa vào, nhưng policy đúng vẫn là **HOLD vì số đo không đáng tin**. Với B, `RolloutGate` không có baseline gate; người vận hành phải dùng dashboard và quy trình phê duyệt để ghi override HOLD cùng nguyên nhân, không tuyên bố code đã tự phát hiện regression.

### 14.4. Đáp án feature flag

Với `rolloutPercent=20`, ngưỡng là `20 × 100 = 2000`:

- `stableBucket=1999`: `1999 < 2000` → **Enable** khi config xác minh, GPU hỗ trợ và kill switch tắt.
- `stableBucket=2000`: `2000 < 2000` sai → **Disable**.
- Khi `killSwitch=true`: cả hai đều **Disable**, nếu client đã nhận config mới và có fallback.
- Nếu client **crash trước khi lấy config**, kill switch **không cứu được phiên khởi động đó**; cần pause store distribution/hotfix và phương án khác.

Ở đây chỉ cho phép tắt **VFX tùy chọn**. Nếu tính năng có gameplay quan trọng như telegraph của boss, hiệu ứng fallback phải **giữ thông tin cần thiết để né đòn**, không làm người chơi mất phản hồi.

### 14.5. Đáp án xử lý G và H

**Case G — mất save:** STOP ngay, tạm dừng rollout theo khả năng kênh, giữ backup/snapshot trước khi sửa; kiểm phạm vi và nguyên nhân save migration. Đối với những người đã cập nhật, tìm mitigation/hotfix để tránh ghi đè thêm dữ liệu, cung cấp thông báo và hỗ trợ phục hồi theo policy. **Không** tự chuyển file save ngược schema bằng cách xóa trường hoặc đổi version string mà không có test.

**Case H — backend rollback chưa kiểm:** HOLD. Backend owner cần xác minh API v1.3/v1.4 cùng hoạt động, rollback có tương thích database/schema và network protocol, có snapshot/backup và có thể tắt tính năng đang gây lỗi. Đừng cho qua chỉ vì 5.000 phiên đầu trông ổn nếu mỗi lần rollback sau đó sẽ phá người dùng bản cũ.

**iOS:** công cụ/phương thức phased release và quyền kiểm soát cohort khác Android, có thể có người tải thủ công. Hãy **xây runbook iOS riêng theo store channel đang dùng**, cùng nguyên tắc guardrails nhưng không giả định lệnh “đặt 5%” có semantics giống Play Console.

## 15. Các sai lầm thường gặp khi vận hành rollout

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| **100% store approval = production an toàn** | Bỏ qua lỗi chỉ xuất hiện trên thiết bị/vùng thật. | R0/R1/R2 và runtime health gates. |
| **Tăng tỷ lệ theo đồng hồ** | Đủ 24 giờ nhưng chưa có traffic hoặc đang thiếu telemetry. | Mẫu số, freshness, QA và owner approval đều phải PASS. |
| **Không phân biệt installs với sessions** | Gate đánh giá sai số người được ảnh hưởng. | Dashboard rõ adoption, active sessions, crash-free definitions. |
| **Crash count = crash-affected sessions** | Đếm một phiên nhiều lỗi hoặc thiếu session IDs. | Chuẩn hóa event/denominator theo provider. |
| **Không có crash events = crash-free 100%** | Startup crash trước SDK init làm số liệu đẹp giả. | Store/OS crash diagnostics và kiểm ingestion. |
| **Gộp toàn bộ GPU/OS** | Một thiết bị yếu bị lỗi diện rộng nhưng metric tổng vẫn tốt. | Slice theo platform/GPU/OS/quality/scene. |
| **Chỉ đo FPS trung bình** | Bỏ qua stutter, memory và startup load spikes. | p95/p99 frame time, memory/ANR/crash trên Player. |
| **Dừng rollout = rollback đã hoàn tất** | Người đã cài tiếp tục gặp lỗi. | Kết hợp feature kill/backend/content mitigation/hotfix. |
| **Feature flag thay đổi economy ở client** | Người dùng sửa client bypass quyền. | Server authoritative cho giao dịch/quyền. |
| **Flag default On khi config lỗi** | Người không có kết nối vẫn chạy tính năng mới lỗi. | Safe default theo feature và policy đã test. |
| **Xóa Addressables catalog cũ** | Client bản cũ không còn tải được asset. | Duy trì content theo version window. |
| **Thay DB schema không đảo ngược trước rollout** | Không thể rollback backend khi client cũ vẫn tồn tại. | Expand/migrate/contract và backup/migration tests. |
| **Chỉ quan tâm buildId, bỏ quên remote content** | Crash khác nhau nhưng log trông cùng version. | Ghi catalog/flag/backend deployment IDs. |
| **Không có người được quyền STOP ngoài giờ** | Sự cố lan rộng trong lúc chờ approval. | On-call escalation và quyền pause khẩn cấp. |
| **Dùng số liệu stage trước để vượt liền nhiều mốc** | Mở 5%→100% mà không quan sát nhóm mới. | Quan sát đủ cửa sổ tại mỗi stage. |
| **Hotfix reuse version thấp hơn** | Store/updater từ chối hoặc cài đặt lỗi. | Version/build number hợp lệ và release manifest mới. |
| **Chỉ nhìn lỗi client, bỏ qua 5xx/CDN** | Mở rộng tăng tải backend đến khi sập. | Backend capacity và content delivery gates. |
| **Làm thử rollback lần đầu ở production** | Mitigation có thể gây lỗi phụ/đánh mất dữ liệu. | Staging/test drill và runbook có owner. |
| **Không công khai lý do HOLD/STOP nội bộ** | Team tranh cãi về kết quả, release thiếu truy vết. | Decision log có số liệu, timestamp và người phê duyệt. |

## 16. Checklist trước khi phát hành rộng

- **Manifest chính xác:** releaseId, Unity version, source revision, binary hash, signing/public certificate ID, content catalog và backend compatibility.
- **Có ma trận QA:** cài mới/upgrade, save/load, scene/prefab, input, đồ họa, âm thanh, native SDK, IAP, network và thiết bị tối thiểu.
- **Có kênh phân phối phù hợp:** test/production tracks, staged rollout và đặc điểm manual updates/phased release của từng store đã được xác minh.
- **Có định nghĩa metric:** crash-free sessions/users, ANR riêng Android, startup, p95/p99 performance, backend/CDN/gameplay với mẫu số rõ.
- **Có mẫu và thời gian quan sát:** min samples, observation window, ingress delay, cohort segmentation và baseline đủ độ tin cậy.
- **Có STOP ngay:** quyền pause khi P0/P1; không chờ đủ mẫu khi lỗi mất dữ liệu, thanh toán hoặc crash diện rộng.
- **Có HOLD mặc định khi thiếu dữ liệu:** không điền zero, không giả định UNKNOWN là PASS.
- **Có ADVANCE approval:** không tăng tỷ lệ tự động chỉ do một metric đẹp; QA, backend, recovery, telemetry và owner đều cần xác nhận.
- **Có mitigations đã diễn tập:** remote config/kill switch, backend guard/rollback, content catalog recovery, hotfix và xử lý người đã cài.
- **Có compatibility window:** giữ client N/N−1 và save/content migrations phù hợp chính sách sản phẩm.
- **Có instrumentation trong Player:** version/revision/cohort/catalog, diagnostics theo thiết bị, giới hạn PII/token và bảo đảm telemetry coverage.
- **Có runbook vận hành:** on-call, escalation, decision logs, hỗ trợ người chơi, incident review và điều kiện resume.
- **Có kiểm thử policy:** EditMode NUnit cho `RolloutGate`, các dry-runs/staging và Player tests trước từng stage quan trọng.

## Ghi nhớ

**Phát hành theo giai đoạn chỉ giảm rủi ro khi mỗi lần mở rộng đều có bằng chứng và quyền dừng rõ ràng.** Với game Unity, hãy khóa **binary, version, remote content, backend và telemetry** trong release manifest; khởi đầu bằng nhóm nhỏ, đo **crash/ANR, startup, frame time, tải tài nguyên, gameplay và backend** trên đúng cohort thiết bị, rồi phân biệt **ADVANCE khi đủ điều kiện, HOLD khi chưa đủ dữ liệu và STOP khi có lỗi nghiêm trọng hoặc vượt ngưỡng**. Nhớ rằng **pause store rollout không gỡ bản đã cài**: cần feature kill an toàn, backend/content compatibility, hotfix và hỗ trợ người chơi. Hãy kiểm thử policy, chạy Player smoke, ghi quyết định của người chịu trách nhiệm và chỉ mở rộng khi **chất lượng, khả năng quan sát và kế hoạch phục hồi đều đã được xác minh**.
