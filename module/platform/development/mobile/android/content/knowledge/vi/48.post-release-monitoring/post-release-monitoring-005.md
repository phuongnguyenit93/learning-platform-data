# Dừng mở rộng phân phối khi phát hiện lỗi nghiêm trọng

Một bản cập nhật ứng dụng sổ tay đã vượt qua kiểm thử và đang được phát hành theo tỷ lệ 5% người dùng trên Google Play. Trong hai giờ đầu, Firebase Crashlytics báo tăng `NullPointerException` khi mở ghi chú từ thông báo; một nhóm người dùng khác phản ánh rằng sau khi sửa ghi chú offline, nội dung mới bị mất khi bật mạng trở lại. Đội phát hành cần quyết định **có tiếp tục tăng từ 5% lên 20% hay dừng ngay**.

Nếu chỉ nhìn tổng số crashes hoặc chờ đủ ngày thống kê, nhiều người dùng có thể bị ảnh hưởng thêm. Nếu vội tăng tỷ lệ vì “chưa thấy nhiều lỗi”, đội sẽ mở rộng phân phối khi chưa có bằng chứng an toàn. Nếu chỉ nhấn **Halt rollout** rồi tuyên bố lỗi đã biến mất, đội lại bỏ qua những thiết bị **đã cài bản lỗi**, dữ liệu Room chưa đồng bộ và các tác vụ WorkManager có thể tiếp tục chạy.

Bài này thuộc chương **Theo dõi sau phát hành** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý màn hình qua **ViewModel/Flow**, lưu trữ với **Room**, đồng bộ khi mất mạng và chạy tác vụ nền bằng **WorkManager**, kiểm thử hiệu năng và phát hành qua **Google Play**. Trọng tâm là **dừng mở rộng phân phối khi phát hiện lỗi nghiêm trọng**, xác định ranh giới của thao tác dừng, và phối hợp xử lý những người đã cập nhật.

> **Quy tắc trước hết:** Khi có bằng chứng đáng tin về **mất hoặc ghi đè dữ liệu, rò rỉ dữ liệu giữa tài khoản, lỗi bảo mật có thể khai thác, hoặc crash/ANR nghiêm trọng**, ưu tiên **chặn tiếp xúc mới** với bản lỗi và bảo vệ người dùng. Đừng chờ “đạt ngưỡng Android vitals” mới được dừng. **Halt rollout không phải uninstall, downgrade hay rollback tự động trên thiết bị đã cài.**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích ý nghĩa của `staged rollout`, `rollout percentage`, `halt`, `resume` và một bản phát hành đã đạt 100%.
2. Phân biệt **dừng tăng tỷ lệ theo kế hoạch**, **Halt rollout trong Play Console**, **dừng phát hành đã 100%**, **hotfix** và **tắt tính năng ở backend**.
3. Nêu giới hạn quan trọng nhất: người đã nhận bản lỗi **không tự quay về** phiên bản trước khi đội nhấn Halt.
4. Biết staged rollout áp dụng cho **bản cập nhật**, không áp dụng cho lần phát hành đầu tiên.
5. Đọc tín hiệu từ Google Play Android vitals, Firebase Crashlytics, backend, Room/outbox, phản hồi hỗ trợ và dữ liệu hiệu năng.
6. Phân biệt **crash rate**, **user-perceived crash rate**, **ANR rate**, **crash-free users**, số sự kiện và số người bị ảnh hưởng.
7. Chỉ ra mẫu số, thời gian cửa sổ, phiên bản, device model, Android API, quốc gia và channel cho mỗi so sánh.
8. Định nghĩa mức nghiêm trọng `SEV-0` đến `SEV-3` và **hard stop** cho lỗi dữ liệu/bảo mật.
9. Xây quyết định `CONTINUE / HOLD / HALT / MITIGATE / HOTFIX / RESUME` theo bằng chứng, không dùng một con số duy nhất.
10. Tổ chức trực canh thời điểm phát hành, đường cảnh báo và người có quyền nhấn Halt.
11. Thực hiện thao tác Halt trong Play Console đúng track/version và xác minh trạng thái sau thao tác.
12. Biết hiện nay Play có khả năng Halt cả bản **đã phát hành 100%** với giới hạn riêng.
13. Giải thích vì sao một bản phát hành trước không phải luôn là đường fallback an toàn.
14. Xác định người dùng đã cập nhật và những tác vụ/data migrations tiếp tục có tác động.
15. Tách lỗi do APK/AAB mới khỏi lỗi backend/service chung ảnh hưởng nhiều phiên bản.
16. Thiết kế tính năng **kill switch** từ xa nhưng hiểu cache, offline, delay và phiên bản cũ.
17. Bảo vệ note/draft/outbox Room khỏi ghi đè khi sync WorkManager có bug.
18. Không “sửa lỗi” bằng xóa dữ liệu/clear database hoặc force downgrade app tùy tiện.
19. Chuẩn bị hotfix với `versionCode` mới, ký đúng, lưu mapping, kiểm Room migrations và release gate.
20. Giải thích khi nào có thể **resume** một release đã Halt, và khi nào phải ship binary mới.
21. Xây tiêu chí mở rộng lại theo cohort, crash/ANR, dữ liệu và hiệu quả mitigation.
22. Viết incident log với mốc thời gian, decision owner, trạng thái xác minh và hành động còn tồn đọng.
23. Truyền thông cho QA, support, backend, on-call và người dùng mà không tiết lộ dữ liệu cá nhân.
24. Phân biệt dashboard chậm/chưa có đủ dữ liệu với “không có lỗi”.
25. Chạy bài thực hành theo ma trận tình huống, tính số liệu và báo cáo `PASS/FAIL/NOT RUN` trung thực.

## 2. Phân biệt năm hành động dễ nhầm

| Thuật ngữ | Ý nghĩa | Có cứu người đã cài bản lỗi không? |
| --- | --- | --- |
| **Giữ nguyên tỷ lệ (HOLD)** | Không chủ động tăng từ 5% lên 10%; vẫn có thể có thiết bị trong tập đủ điều kiện nhận bản đó. | **Không**. Đây không phải nút Halt. |
| **Halt staged rollout** | Play ngừng phân phối **thêm** phiên bản trong đợt staged rollout hiện có. | **Không tự gỡ hoặc hạ phiên bản**. |
| **Halt fully rolled-out release** | Với điều kiện Play hỗ trợ, ngừng phục vụ bản đã đạt 100% và đưa bản hợp lệ trước đó trở lại phục vụ người chưa có bản bị Halt. | **Không tự downgrade người đang dùng bản bị Halt**. |
| **Mitigate remotely** | Tắt feature/server route hoặc chặn thao tác nguy hiểm bằng cấu hình/backend được thiết kế trước. | **Có thể** giảm thiệt hại cho bản đã cài, tùy kết nối/khả năng hỗ trợ. |
| **Ship hotfix** | Phát hành AAB/APK mới với code sửa và `versionCode` phù hợp. | Có thể giúp người dùng **sau khi họ nhận bản mới**; không tức thì. |

**Không gọi HOLD là HALT.** Khi thấy nguy cơ đáng kể, thao tác có hiệu lực phân phối phải được thực hiện ở Play (hoặc qua kênh Publishing API có quyền), không chỉ bỏ lịch tăng phần trăm trong bảng kế hoạch.

### 2.1. Một điểm rất quan trọng về quyền tác động

Người chỉ có quyền xem Android vitals **không mặc định có quyền thay đổi production release**. Quy trình trực phải có chủ sở hữu phát hành có quyền dùng Play Console và người dự phòng; alert mà không có người thực hiện được Halt sẽ không bảo vệ người dùng.

## 3. Staged rollout thực sự phân phối như thế nào?

Google Play cho phép rollout bản **cập nhật** theo tỷ lệ phần trăm người dùng, thay vì ngay lập tức tới toàn bộ tập đủ điều kiện. Người dùng mới và hiện có đều có thể thuộc tập được chọn theo chính sách Play.

- Tỷ lệ 5% là **mức sẵn có/đủ điều kiện phân phối**, không chứng minh đúng 5% người dùng **đã cài và mở** bản mới.
- Việc phân phối tới toàn bộ tập được chọn có thể cần thời gian; tỷ lệ tải/cập nhật phụ thuộc thiết bị, kết nối và hành vi.
- Phần trăm staged rollout **không tự tăng**; người quản lý phải quyết định và điều chỉnh.
- Khi Halt rồi Resume **chính đợt** staged rollout đó, Play giữ nhóm người dùng liên quan theo cơ chế rollout.
- Có thể chọn quốc gia/khu vực cho staged rollout bản cập nhật trên Production; sau khi bắt đầu có hạn chế khi loại bỏ quốc gia.
- Play không gửi thông báo riêng cho từng người dùng chỉ vì họ được chọn vào staged rollout.

### 3.1. Một lịch tăng tỷ lệ là chính sách của team, không phải hành vi Play mặc định

Ví dụ đội dự định:

| Giai đoạn | Tỷ lệ kế hoạch | Điều kiện xem xét trước khi tăng |
| --- | ---: | --- |
| C0 | 5% | Có người chịu trách nhiệm trực, có mapping crash, backend/outbox observability. |
| C1 | 10% | Không có hard stop; đủ cohort data theo thiết bị/phiên bản. |
| C2 | 25% | Ổn định crash/ANR và các luồng ghi chú offline/sync. |
| C3 | 50% | Tăng quy mô không làm đổi lỗi backend/tải hệ thống. |
| C4 | 100% | Có quyết định phê duyệt và kế hoạch hậu kiểm. |

Các tỷ lệ và giai đoạn trên là **ví dụ chính sách nội bộ**, không phải lịch bắt buộc hay số ngưỡng Google Play áp đặt. Nếu bất kỳ stage nào xuất hiện lỗi nghiêm trọng, **được quyền dừng trước thời điểm kế hoạch**.

### 3.2. Chưa có dữ liệu không phải tín hiệu an toàn

Trong 10 phút đầu ở cohort nhỏ, chưa có crash event có thể vì:

- Chưa đủ người cài bản mới.
- Crashlytics chưa gửi event do app/thiết bị không có mạng.
- Crash xảy ra trước khi crash SDK được khởi tạo hoặc có consent.
- Android vitals có độ trễ và quy tắc mẫu riêng.
- Feature lỗi chỉ kích hoạt ở note có attachment, tài khoản cũ hoặc thiết bị RAM thấp.
- Backend đã nhận yêu cầu lỗi nhưng app không crash.
- Đường đo đã hỏng do chính release mới.

Vì vậy **không tự tăng rollout khi sample chưa đủ**, nhất là khi hệ thống đang báo lỗi data-integrity hoặc bảo mật.

## 4. Fixture thực hành: Notebook 3.0.5 đang ở 5%

Bài sử dụng **dữ kiện giả định**, không mô tả một incident có thật hay trạng thái Play Console thật.

| Thuộc tính | Fixture | Ý nghĩa |
| --- | --- | --- |
| Application ID | `com.example.notebook` | App học tập. |
| Release trước | `3.0.4` / `versionCode=304` | Nhóm baseline. |
| Release đang rollout | `3.0.5` / `versionCode=305` | Bản nghi vấn. |
| Track | Production | Kênh phát hành. |
| Tỷ lệ hiện tại | 5% | Planned next step là 20%. |
| Thời điểm release | `2026-12-15 08:00 UTC` | Mốc giả lập, không phải thao tác thật. |
| Cửa sổ quan sát | 08:00–10:00 UTC | So theo cùng cửa sổ. |
| Active users ở bản 305 | 2.000 | Mẫu số giả định cho ví dụ tính nội bộ. |
| Users có ≥1 fatal crash ở 305 | 34 | Phân biệt user count và event count. |
| Active users ở bản 304 | 2.000 | Baseline cùng thời gian giả định. |
| Users có ≥1 fatal crash ở 304 | 8 | Mẫu đối chiếu. |
| Device nhóm RAM thấp trên 305 | 100 active, 12 có crash | Segment cần chú ý. |
| Triệu chứng phụ | Note v2 local bị ghi đè sau sync | **Hard stop** nếu xác minh được. |
| Tác vụ nền | `SyncNotesWorker` trên WorkManager | Có thể tiếp tục khi app đã cài. |
| Local database | Room lưu note/draft/outbox | Bảo vệ dữ liệu người dùng. |
| Telemetry | Crashlytics + Android vitals + backend | Có độ trễ/mẫu số khác. |

**Các con số là bài tập.** Không được dùng chúng để khẳng định tỷ lệ thật của một ứng dụng hay rằng release 305 đã phát hành.

### 4.1. Hai nhóm ảnh hưởng không giống nhau

- **Nhóm chưa cài 305:** cần tránh nhận bản nghi ngờ, bằng Halt rollout.
- **Nhóm đã cài 305:** vẫn có code cũ trên máy; cần hạn chế lỗi qua server/feature flags khi an toàn, hỗ trợ lưu data và phát hành hotfix.

Một lần nhấn Halt chỉ giải quyết **phân phối tiếp**, không tự giải quyết nhóm thứ hai.

## 5. Đọc crash rate: thống kê và ý nghĩa

Để so phiên bản, cần ghi đúng **định nghĩa tử số và mẫu số**.

### 5.1. Số người bị crash không phải số crash events

Giả sử user A crash 10 lần; user B crash 1 lần. **Events = 11**, **users impacted = 2**. Nếu sample có 100 active users, tỷ lệ impacted users là `2/100=2%`, không phải `11/100=11%`.

Các hệ thống có thể thu riêng:

- Crash event count.
- Số users có ít nhất một fatal crash.
- Crash-free users percentage.
- Crash-free sessions percentage.
- User-perceived crash rate ở Android vitals.
- Crash velocity/increasing-velocity issue alerts.

**Không hoán đổi** các metric do định nghĩa “user”, “active use”, “session”, thời gian tính và nguồn telemetry khác nhau.

### 5.2. Tính nhanh từ fixture

Tại cùng một cửa sổ giả định:

\[
\text{Fatal-impacted users rate}_{305}
=\frac{34}{2{,}000}\times100\%
=1{,}7\%
\]

\[
\text{Fatal-impacted users rate}_{304}
=\frac{8}{2{,}000}\times100\%
=0{,}4\%
\]

Chênh lệch tuyệt đối:

\[
1{,}7\%-0{,}4\% = 1{,}3\text{ điểm phần trăm}
\]

Tỷ số tương đối:

\[
\frac{1{,}7}{0{,}4}=4{,}25
\]

Trong dữ liệu mẫu, tỷ lệ người bị fatal crash của build mới **cao gấp 4,25 lần** baseline, nhưng chỉ là **so sánh quan sát**, chưa đủ để chứng minh chính release gây mọi crash. Cần kiểm cohort, thiết bị, route, backend và ngữ cảnh.

### 5.3. Segment thiết bị RAM thấp

`12/100 = 12%` active users ở nhóm RAM thấp của build 305 gặp fatal crash. Nếu nhìn tỷ lệ tổng `1,7%`, đội có thể bỏ qua một thiết bị cụ thể đang rất xấu. Không được tăng rollout chỉ dựa trên trung bình nếu có **per-device cohort** chịu ảnh hưởng nặng.

### 5.4. Đừng nhầm ví dụ này với Android vitals

Các tỷ lệ `1,7%`/`0,4%` bên trên được tính từ **fixture giả định của hệ thống telemetry riêng** trong cửa sổ 2 giờ, **không phải** số liệu `user-perceived crash rate` chính thức của Play. Android vitals dùng định nghĩa và cửa sổ riêng, trong đó user-perceived crash liên quan người dùng đang tương tác/foreground-service.

## 6. Android vitals: ngưỡng chất lượng Play không phải ngưỡng quyết định Halt

Android vitals theo dõi các metric crash/ANR, trong đó **user-perceived crash rate** và **user-perceived ANR rate** là core vitals ảnh hưởng khả năng khám phá ứng dụng trên Play.

Tại thời điểm biên soạn, tài liệu Android Developers công bố ngưỡng hành vi xấu cho app trên điện thoại:

| Core vital | Toàn bộ thiết bị | Theo một phone model |
| --- | ---: | ---: |
| User-perceived crash rate | **≥ 1,09%** | **≥ 8%** |
| User-perceived ANR rate | **≥ 0,47%** | **≥ 8%** |

Nguồn: [Android vitals — Crashes](https://developer.android.com/google/play/vitals/crash) và [Android vitals — ANRs](https://developer.android.com/google/play/vitals/anr). Giá trị chính sách có thể được cập nhật; kiểm tài liệu hiện hành khi làm release gate.

**Quan trọng:** Đây là các ngưỡng **bad behavior của Google Play**, **không phải lời khuyên “chỉ dừng rollout khi vượt ngưỡng này”**. Một bug làm mất 10 bản nháp vĩnh viễn hoặc lộ dữ liệu của một tài khoản khác có thể bắt buộc dừng ngay dù crash rate bằng **0%**.

### 6.1. Android vitals và Crashlytics khác nhau

| Nguồn | Mạnh ở đâu | Giới hạn/độ trễ |
| --- | --- | --- |
| **Android vitals** | User-perceived stability, phân tích device model, Android version, dữ liệu Play. | Aggregation/lag/eligibility; không đồng nhất với sessions Crashlytics. |
| **Crashlytics** | New/regressed issues, affected users/sessions, version uptake, velocity alerts, stack traces. | Phụ thuộc SDK/consent/network/reporting; sample có thể lệch. |
| **Backend** | HTTP failures, sync ACK conflict, lỗi ghi DB server, permission checks. | Không thấy local Room draft nếu không có telemetry an toàn. |
| **In-app diagnostics** | Local save failed, pendingSync, feature errors. | App đã crash/offline có thể chưa gửi dữ liệu. |
| **Support/ratings** | Mất dữ liệu, thiết bị/case đặc thù mà metrics không thấy. | Không đại diện thống kê; cần bảo vệ PII. |
| **Synthetics/E2E** | Tái hiện luồng Room/WorkManager/Compose có kiểm soát. | Chỉ bao phủ fixture và device được chạy. |

### 6.2. Crashlytics Release Monitoring

Firebase có dashboard **Release Monitoring** cho bản production gần nhất với version uptake, crash-free metrics, so sánh build trước và issues mới. Dashboard có điều kiện về SDK/số users; đôi khi thấy trạng thái “waiting for more users” hoặc chưa có số đủ.

Đừng hiểu “dashboard trống” là 0 crash. Có thể dùng Crashlytics velocity alerts, new/regressed issues và kênh trực, nhưng một alert không tự thực thi Halt rollout.

Nguồn: [Firebase Release Monitoring](https://firebase.google.com/docs/release/release-monitoring), [Crashlytics alerts](https://firebase.google.com/docs/crashlytics/alerts).

## 7. Quyết định bằng mức nghiêm trọng, không chỉ một biểu đồ

Ví dụ **severity policy đề xuất** cho app sổ tay offline-first:

| Mức | Dấu hiệu | Hành động mặc định |
| --- | --- | --- |
| **SEV-0** | Lộ ghi chú giữa tài khoản; mất hàng loạt dữ liệu; xóa dữ liệu không hồi phục; lỗ hổng đang bị khai thác. | **HALT ngay nếu đang phân phối**, kích hoạt incident command và mitigation an toàn. |
| **SEV-1** | Crash/ANR chặn chức năng chính; lỗi sync có nguy cơ ghi đè dữ liệu; không mở được app trên một nhóm thiết bị lớn. | **HALT ngay khi có bằng chứng đáng tin**, đồng thời điều tra và giới hạn tác động. |
| **SEV-2** | Lỗi chức năng đáng kể nhưng có workaround an toàn, phạm vi đã khoanh rõ. | **HOLD** tăng tỷ lệ, điều tra; HALT nếu tăng/tác động chưa kiểm soát. |
| **SEV-3** | UI cosmetic, text nhỏ sai; chưa thấy ảnh hưởng dữ liệu, crash hay khả năng sử dụng. | Có thể tiếp tục theo review/risk acceptance. |

Các mức này là **quy định học tập**, không phải severity taxonomy bắt buộc của Google. Người chịu trách nhiệm release phải có quyền **nâng severity** khi xuất hiện dữ liệu mới, chứ không bị ràng buộc bởi số liệu crash aggregate.

### 7.1. Hard stops độc lập với số người bị ảnh hưởng

Các tín hiệu **chỉ cần một case đáng tin để tạm dừng mở rộng/Halt trong lúc kiểm tra**:

- Note của tài khoản A hiển thị cho B do sai owner scope.
- WorkManager sync xóa/ghi đè local note đã lưu mà không có cơ chế hồi phục.
- Migration Room làm mất draft/outbox chưa sync.
- Token/session bị log công khai hay gửi sai account.
- Mã hóa/backup phục hồi làm hỏng dữ liệu hàng loạt.
- Crash launch liên tục trên một lớp thiết bị quan trọng.
- Backend API mới cho phép update note không kiểm tra quyền.

**Ngừng mở rộng sớm không có nghĩa khẳng định root cause.** Có thể ghi `SEV-1 SUSPECTED / HALTED PRECAUTIONARILY` và tiếp tục thu bằng chứng.

### 7.2. Lỗi nghiêm trọng cần action trước khi dashboard kịp tăng

Sự cố mất note có thể không tạo `FATAL EXCEPTION`. “Crash-free users = 100%” **không phải dữ liệu an toàn 100%**. Team phải có đường cảnh báo riêng cho bất biến nghiệp vụ như revision monotonicity, account isolation, outbox consistency và local save acknowledgment.

## 8. Sơ đồ quyết định phát hành

```mermaid
flowchart TD
  A["Theo dõi release 305 ở 5%"] --> B{"Có bằng chứng nghiêm trọng về bảo mật/mất dữ liệu?"}
  B -- Có --> H["HALT ngay, bảo vệ users đã cài, mở incident"]
  B -- Chưa --> C{"Crash/ANR hoặc core flow regression đáng kể?"}
  C -- Có --> D["HOLD tỷ lệ, triage nhanh; HALT nếu impact chưa kiểm soát"]
  C -- Không --> E{"Cohort đủ mẫu, telemetry tin cậy và health gates PASS?"}
  E -- Không --> F["Giữ tỷ lệ, tăng quan sát; không tự coi là PASS"]
  E -- Có --> G["Phê duyệt tăng tỷ lệ có kiểm soát"]
  H --> I["Mitigation an toàn + hotfix hoặc phục hồi"]
  D --> I
  I --> J{"Các exit criteria đã đạt trên đúng bản/cấu hình?"}
  J -- Không --> K["Giữ HALTED/HOLD, tiếp tục xử lý"]
  J -- Có --> L["Quyết định resume hoặc phát hành bản sửa mới"]
```

### 8.1. Vai trò của HOLD trong thực tế

Nếu chưa có hard-stop nhưng sample quá nhỏ, HOLD có thể hợp lý. Khi đã có hard-stop hoặc lỗi SEV-1 đáng tin, **HOLD không đủ bảo vệ** vì một tỷ lệ người dùng chưa cài vẫn có thể nhận bản đang active. Đội cần dùng **Halt rollout**.

### 8.2. Không tiếp tục chỉ vì “không có cảnh báo nữa”

Crashlytics alert có thể ngừng khi mạng kém, sample nhỏ hoặc cấu hình báo động bị tắt. Resume cần xét **root cause/mitigation, data integrity, observability, thời gian quan sát, thiết bị liên quan và người phê duyệt**.

## 9. Người chịu trách nhiệm và quyền tác động

Một cơ chế ứng cứu tối thiểu:

| Vai trò | Công việc chính | Quyền tối thiểu |
| --- | --- | --- |
| Incident commander | Xác định mức, gọi HALT, chốt quyết định/nhịp cập nhật. | Quyền điều phối/kích hoạt người có quyền Play. |
| Release operator | Kiểm đúng app/version/track, thao tác Halt/Resume trong Play, lưu bằng chứng. | Quyền quản lý release tương ứng. |
| Android on-call | Phân tích crash/ANR, Room/Compose/WorkManager, chuẩn bị hotfix. | Crash dashboards/source/mapping/release test. |
| Backend/on-call | Phân tích sync/conflict/auth, thao tác server mitigation theo runbook. | Quyền backend có audit/approval. |
| QA/automation | Tái hiện và chạy regression trên affected devices/versions. | Test builds/devices, dữ liệu giả. |
| Data/privacy/security | Đánh giá dữ liệu người dùng và nghĩa vụ xử lý. | Incident details theo quyền. |
| Support/comms | Soạn thông điệp người dùng, gom signals. | Summary đã xác minh, không raw secrets. |

Một người có thể kiêm nhiều vai trò trong nhóm nhỏ, nhưng **người chịu trách nhiệm quyết định và người thực hiện thay đổi phải được ghi**.

### 9.1. Chuẩn bị trước rollout

- Có ít nhất một release operator trực và một người dự phòng.
- Trình duyệt/Play Console/2FA quyền truy cập đã kiểm từ trước, không đợi sự cố mới xin quyền.
- Crashlytics/Android vitals và backend on-call alert channels hoạt động.
- Có release registry: `applicationId/versionCode/variant/buildId/AAB SHA/mapping`.
- Có sẵn synthetic account/dataset tái hiện sync ngoại tuyến.
- Feature flags/killswitch và các điều kiện an toàn đã được thử nghiệm.
- Có draft thông điệp “tạm dừng phát hành do phát hiện lỗi”.
- Có quy định ai được Resume và yêu cầu bằng chứng.

## 10. Chuẩn bị bằng chứng trước và ngay sau HALT

**Không được trì hoãn thao tác Halt lâu để điền mọi trường.** Với lỗi nghiêm trọng, ưu tiên chặn tiếp xúc mới rồi hoàn thiện record.

### 10.1. Thông tin tối thiểu

```text
App: com.example.notebook
Track: Production
Suspect release: versionName 3.0.5 / versionCode 305
Rollout percentage observed: 5%
Decision: HALT staged rollout
Severity: SEV-1 suspected (pending root-cause)
Triggered by: 34 impacted/2000 active in sample,
              12/100 on low-RAM device cohort,
              possible offline note overwrite
Time of decision: [UTC from actual incident log]
Decision owner: [on-call]
Play operator: [authorized release operator]
Affected users already installed: UNKNOWN / estimate source
Backend mitigation: NOT YET VERIFIED
Hotfix version: NOT YET BUILT
```

Đây là **mẫu điền báo cáo**, không phải lịch sử thao tác đã thực hiện. Mốc giờ và user counts khi chạy thật phải lấy từ dashboard/incident system, không copy fixture thành “production incident”.

### 10.2. Nguyên tắc evidence

- Chụp/ghi link dashboard với thời gian/phiên bản/filter rõ.
- Giữ raw exception và stack retraced với mapping đúng release.
- Không đưa note body, token hoặc email vào report công khai.
- Ghi rõ source metric: Crashlytics users, Android vitals daily active users hay backend events.
- Nếu chỉ là phản ánh từ support, ghi `SUSPECTED` và kế hoạch xác minh; không chờ số liệu đẹp mới bảo vệ dữ liệu.

## 11. Halt staged rollout trong Google Play Console

**Tài liệu Play chính thức** mô tả thao tác cho bản staged rollout đang hoạt động:

1. Đăng nhập **Play Console** và chọn đúng app.
2. Vào trang track tương ứng, ví dụ **Production** (hoặc Open/Closed testing nếu đó là track đang rollout).
3. Chọn tab **Releases**.
4. Tìm đúng release `versionCode=305`, xác nhận trạng thái/phần trăm.
5. Chọn **Manage rollout → Halt rollout** (giao diện có thể hiển thị nhãn kết hợp `Halt rollout / Resume rollout / Update rollout`).
6. Kiểm tra hộp thoại/xác nhận theo UI hiện tại, xác nhận thao tác.
7. Tải lại trang và **xác minh trạng thái đã Halt** cho đúng version/track.
8. Lưu mốc UTC, operator, phiên bản, tỷ lệ lúc dừng và evidence vào incident log.
9. Tiếp tục theo dõi những người đã cài 305; không đóng incident chỉ vì nút đã nhấn.

Nguồn: [Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149).

### 11.1. Điều gì xảy ra sau Halt?

Tài liệu Play xác nhận: **không có người dùng thêm nào được nhận phiên bản trong đợt staged rollout đang bị Halt**, nhưng **người đã nhận phiên bản đó vẫn ở phiên bản đó**. Đây là biện pháp **giảm mở rộng phơi nhiễm**, không phải rollback user binaries.

### 11.2. Đừng tự kết luận phần trăm installed

Nếu tỷ lệ rollout là 5%, không nên ghi “đã có đúng 5% tổng user cài 305”. Cần số liệu **version adoption/active users** thực tế từ dashboard, vì rollout targeting là eligibility còn installation/usage có độ trễ.

### 11.3. Có thể có nhiều tracks

Không nhấn Halt nhầm Closed testing khi vấn đề ở Production. Với nhiều app IDs/flavors, xác nhận package, release versionCode, track và người phê duyệt trước khi thực hiện. Nếu có bản khác đang phân phối trên track khác, điều tra đường phơi nhiễm đó riêng.

## 12. Khi bản phát hành đã đạt 100%

Google Play hiện hỗ trợ **Halt một bản đã fully rolled out (100%)** trên các tracks đủ điều kiện, **ngoại trừ internal test tracks**. Khi Halt 100%, **bản phát hành đã live và đạt 100% trước đó** có thể được phục vụ trở lại cho **new và eligible users chưa dùng bản bị Halt**.

Nguồn: [Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429).

### 12.1. Ba điều kiện quan trọng

1. **Không thể Halt phiên bản đầu tiên của track** bằng cơ chế fallback đó, vì không có previous release.
2. **Previous release có vi phạm policy** không thể được dùng làm fallback.
3. Nếu bản 100% đã có phần lớn người dùng cài, Halt có thể **giảm rất ít phơi nhiễm hiện tại**, vì những máy đó tiếp tục chạy bản đã cài.

### 12.2. Không đồng nghĩa hạ versionCode trên thiết bị

Google Play/Android không tự cài phiên bản thấp hơn lên một ứng dụng đang chạy versionCode cao hơn chỉ nhờ Halt. Muốn sửa cho nhóm đang dùng bản lỗi, thông thường cần **phát hành bản sửa mới có versionCode tăng**, hoặc có phương án server mitigation an toàn trước khi update đến máy.

### 12.3. Resume bản 100% đã Halt

Play hỗ trợ Resume theo tỷ lệ phù hợp khi lý do Halt đã được giải quyết, nhưng không nên Resume **chính binary lỗi** nếu nguyên nhân nằm trong code chưa được fix. Trong trường hợp đó, nên phát hành **AAB mới** và tăng tỷ lệ từ cohort nhỏ sau khi kiểm chứng.

### 12.4. Chức năng của Play không thay đánh giá kỹ thuật

Một bản trước đó có thể không tương thích schema Room mới nếu người dùng đã nâng và dữ liệu đã migrate. Dù fallback được Play phục vụ cho người **chưa cài bản lỗi**, người **đã cài** không thể được xem là “đã rollback” hoặc an toàn. Chiến lược phục hồi dữ liệu và hotfix phải là kế hoạch riêng.


## 13. Sau khi Halt, ai còn bị ảnh hưởng?

Halt staged rollout không rollback bản đã cài. Phải tách **ba nhóm**:

| Nhóm | Tình trạng sau Halt | Phương án hỗ trợ |
| --- | --- | --- |
| **U0: Chưa cài 305** | Vẫn chạy 304 hoặc phiên bản phù hợp khác, không nhận thêm 305 từ đợt bị Halt. | Duy trì backend tương thích và phân phối an toàn. |
| **U1: Đã cài 305, online** | Tiếp tục chạy mã 305, có thể nhận cấu hình từ backend. | Mitigation trên server/client nếu có, hướng dẫn, hotfix 306. |
| **U2: Đã cài 305, offline** | Có thể không nhận Remote Config hoặc fix server ngay; Room/outbox vẫn ở máy. | Bảo vệ bản nháp, tránh xóa DB, update khi có mạng. |

Một người dùng U2 có thể soạn note v3 offline hôm nay và bật mạng ba ngày sau. Nếu WorkManager 305 có bug xóa local note sau ACK cũ, việc Play Halt hôm nay **không** đảm bảo note đó được bảo vệ khi U2 trở lại. Cần **server-side write guard, chính sách client fail-safe, hotfix và dữ liệu bền vững**.

### 13.1. Không khuyên xóa dữ liệu ứng dụng

`Clear storage`, uninstall/reinstall hoặc xóa Room database có thể xóa note/draft/outbox chưa đồng bộ. Không dùng thao tác đó làm hướng dẫn khắc phục mặc định. Nếu buộc phải reset app, cần phương án bảo tồn/khôi phục đã được kiểm chứng và sự đồng ý phù hợp của người dùng.

## 14. Feature flag và kill switch khi có lỗi nghiêm trọng

Một ứng dụng có thể chuẩn bị trước một cờ vận hành để vô hiệu hóa một đường thao tác nguy hiểm, chẳng hạn **tạm dừng tự động gửi note writes của bản 305**.

- UI Compose có thể ẩn nút khởi chạy tính năng mới.
- ViewModel/use case từ chối thao tác nguy hiểm trước khi tạo tác dụng phụ.
- WorkManager có thể hoãn upload khi đọc policy mới.
- Backend có thể chặn version/operation nguy hiểm tại API nhận write.
- Room outbox cần **giữ nguyên** pending operations khi tạm hoãn.

**Cẩn thận:** Remote Config/client flags không cập nhật đồng thời trên mọi máy. Có máy offline, có cached config, có Worker đã gửi request, có bản cũ chưa biết tên flag. Do đó, với lỗi mất dữ liệu/bảo mật, **phải có server safety gate ở nơi ghi hoặc xác thực** khi có thể, không chỉ ẩn nút.

### 14.1. Các tầng chặn

| Tầng | Có thể ngăn | Không đảm bảo |
| --- | --- | --- |
| UI flag | Tác vụ mới người dùng bấm sau khi nhận config. | Worker cũ đã chạy hoặc offline. |
| ViewModel/repository guard | Lệnh nghiệp vụ mới từ app có policy cập nhật. | Client chưa nhận flag, endpoint cũ. |
| Worker guard | Lượt upload tương lai khi Worker đọc policy. | Request đang xử lý ở server. |
| Server-side gate | Chặn request mới ở write endpoint theo version/authorization. | Phục hồi writes sai đã thực hiện. |
| Revision/idempotency checks | Hạn chế duplicate và ghi đè stale revision. | Hoàn nguyên data đã mất nếu không có history. |

### 14.2. Kotlin: hàm thuần quyết định có thể gửi operation không

```kotlin
data class SyncSafetyPolicy(
    val uploadsAllowed: Boolean,
    val policyVersion: Long,
    val description: String?
)

sealed interface UploadDecision {
    data object NoPending : UploadDecision
    data class Paused(
        val message: String
    ) : UploadDecision
    data class Send(
        val operationId: String
    ) : UploadDecision
}

fun decideUpload(
    policy: SyncSafetyPolicy,
    operationIds: List<String>
): UploadDecision {
    if (operationIds.isEmpty()) {
        return UploadDecision.NoPending
    }
    if (!policy.uploadsAllowed) {
        return UploadDecision.Paused(
            message = policy.description
                ?: "Tạm dừng đồng bộ để bảo vệ ghi chú"
        )
    }
    return UploadDecision.Send(
        operationId = operationIds.first()
    )
}
```

`Paused` nghĩa là **không xóa Room outbox, không thay local note thành synced và không gửi HTTP**. `policyVersion` chỉ hỗ trợ kiểm soát/correlate cấu hình, không thay session/owner authorization.

### 14.3. WorkManager khi bị tạm dừng

Không gọi `Result.success()` rồi xóa pending op. Nếu job kết thúc `success` do đang pause, **phải có cơ chế reschedule/reconciliation** khi policy bật lại. Nếu chọn `Result.retry()`, cần backoff/constraints thích hợp để tránh vòng retry nóng và không giả định WorkManager sẽ chạy đúng giờ. Cũng không dùng `cancelAllWork()` bừa bãi vì nó có thể xóa các tác vụ không liên quan.

**Dữ liệu cần bền nằm trong Room/outbox, không nằm duy nhất trong WorkInfo.** Sau khi phục hồi, Worker chỉ lấy operation đã lưu và gửi **cùng idempotency key/payload**.

## 15. Room và WorkManager: giữ đúng trạng thái offline-first

Giả sử user sửa `note-a-042` thành local v3, trong khi server mới ACK v2.

| Trạng thái | Trước ACK | Sau ACK v2 xử lý đúng | Xử lý sai |
| --- | --- | --- | --- |
| LocalVersion | v3 | **v3** | Bị ghi đè v2. |
| AckedVersion | v1 | v2 | Đánh nhầm v3. |
| Outbox `op-a-042-v3` | Pending | **Pending** | Bị xóa. |
| UI | Đã lưu local, chờ sync | Tiếp tục chờ sync v3 | Báo Synced giả. |

### 15.1. Các điều bắt buộc bảo toàn

1. Note/draft đã commit Room không bị xóa chỉ vì worker bị dừng.
2. ACK cho v2 không xác nhận v3.
3. Gửi lại cùng operation ID khi server đã xử lý nhưng ACK bị mất.
4. Operation của account A không được gửi dưới token account B.
5. Không tự động ghi đè local edit mới hơn bằng server snapshot cũ.
6. Nếu backend tạm chặn write, giữ outbox và phản hồi UI đúng.
7. Khôi phục dữ liệu hỏng phải có snapshot/version history và approval.

**Không** khẳng định crash rate tốt nghĩa là sync an toàn: mất ghi chú có thể xảy ra **không crash**.

### 15.2. Server-side mitigation có thể cần độc lập Play

Nếu server phát hiện request từ 305 có nguy cơ overwrite, team có thể tạm chặn endpoint write hoặc yêu cầu revision precondition. Khi đó app nên hiển thị trạng thái “Chờ đồng bộ; ghi chú vẫn lưu trên thiết bị”, không tự xóa pending operation và không gọi thành công. Backend cần phân biệt policy suspension với lỗi vĩnh viễn.

## 16. An toàn tài khoản khi xử lý sự cố

Một lỗi lộ ghi chú A cho B là **hard stop** ngay cả khi user-perceived crash rate bằng 0%. Thứ tự ứng cứu:

1. Halt bản mới nếu đang phân phối.
2. Chặn đường truy cập sai ở **server authorization boundary**.
3. Giữ audit metadata đúng privacy policy, không log body/token.
4. Kiểm A logout/B login và cả persisted session sau process death.
5. Không phục hồi dữ liệu bằng cách mở quyền truy cập cho mọi account.
6. Nếu có dữ liệu bị lộ, phối hợp security/privacy theo quy định.
7. Hotfix client nếu cached/Flow/Navigation owner validation có bug.
8. Chỉ xác nhận mitigated sau backend access-denied tests thực sự PASS.

**Ẩn nút trong UI không khắc phục được một API thiếu authorization.**

## 17. Phân biệt HALT, rollback backend và hotfix client

| Tình huống | Hành động thường đúng | Cần kiểm thêm |
| --- | --- | --- |
| NPE riêng 305 khi mở note đã xóa. | HALT nếu impact đáng kể, chuẩn bị hotfix. | Màn hình NotFound, deep-link regression. |
| WorkManager 305 có khả năng ghi đè local v3. | **HALT ngay**, server safety gate, hotfix và data protection. | Outbox/revision checks và mất dữ liệu thực tế. |
| HTTP 500 tăng trên cả 304/305 từ backend deploy. | Sửa/rollback backend; HALT 305 nếu phơi nhiễm/rủi ro mới tăng. | Version/API compatibility. |
| B truy cập note A qua endpoint. | **HALT** và fix server authorization ngay. | Scope/audit/privacy. |
| Lỗi text/cosmetic nhỏ. | HOLD hoặc tiếp tục theo risk review. | Không có data loss/crash impact. |
| Chỉ Android API 35 trên thiết bị cụ thể bị ANR. | HALT nếu impact đủ nghiêm trọng, test hotfix theo segment. | Device-specific Android vitals. |
| Đã 100%, bản trước còn hợp lệ. | Xem xét **fully rolled-out Halt**. | Người đã cài bản lỗi vẫn cần hotfix. |
| Đã 100%, first release trên track. | Không có previous release fallback qua cơ chế này. | Fix mới và hỗ trợ Play khi cần. |

Một bản release trước được Play phục vụ cho người **chưa cài** bản bị Halt không đồng nghĩa rollback những người đã cài. Phải nói rõ ai chịu ảnh hưởng của từng thao tác.

## 18. Chuẩn bị hotfix 3.0.6 với versionCode mới

Nếu lỗi nằm trong binary 305, cần phát hành **AAB mới** (ví dụ `versionCode=306`), không đổi tên file cũ hay kỳ vọng người dùng 305 tự downgrade về 304.

### 18.1. Checklist

1. Checkout đúng source commit và R8 mapping của bản 305 để retrace lỗi.
2. Thêm regression test tái hiện trước khi sửa.
3. Sửa root cause nhỏ nhất, review tác động.
4. Không xóa note/draft/outbox để tránh crash.
5. Test Room schema đã tồn tại trên thiết bị 305.
6. Test Worker retry, ACK v2/v3, account scope và offline→online.
7. Test Compose Navigation/deep link note đã xóa.
8. Chạy minified/release-like build trên thiết bị bị ảnh hưởng.
9. Tăng versionCode, giữ package/signature phù hợp, archive AAB+mapping+checksum.
10. Test đường nâng cấp **304→306** và **305→306**.
11. Phát hành theo track và tỷ lệ an toàn, có on-call và khả năng Halt.
12. Theo dõi adoption 306, không kết luận mọi user 305 đã update.

### 18.2. Room migrations không “đảo ngược” khi revert code

Nếu bản 305 đã nâng Room schema v7→v8, một binary chứa code/schema v7 không tự có thể đọc DB v8. Bản 306 phải tương thích **cả dữ liệu của user từng cài 305** lẫn user nhảy thẳng từ 304 lên 306. Không dùng `fallbackToDestructiveMigration()` khi có note chưa sync.

### 18.3. Hai tuyến offline cũng cần test

- `304 offline → 306 → online`: pending outbox cũ còn và gửi đúng.
- `305 offline → 306 → online`: local v3 không bị ACK v2 ghi đè.
- `305 online → 306`: remoteRevision/owner giữ đúng.
- `304 → 306`: app không cần từng cài 305 để migrate.

## 19. Khi nào được Resume release đã Halt?

Có thể Resume **chính build bị Halt** nếu đã xác minh vấn đề nằm ngoài binary và môi trường/mitigation đã sửa đầy đủ. Nếu bug nằm trong code 305, thường phải **phát hành build mới**; Resume 305 sẽ mở rộng lỗi.

### 19.1. Exit criteria ví dụ

- Không còn hard-stop chưa xử lý.
- Root cause/ảnh hưởng được đánh giá và có bằng chứng.
- Backend/client mitigation đã test trên đúng API, device và flow.
- Không còn tín hiệu local data loss/account leak.
- Crash/ANR phiên bản và device liên quan trở lại mức chấp nhận theo sample đủ.
- Room/WorkManager sync regression PASS, có cả offline cases.
- Có người phê duyệt và on-call giám sát.
- Có khả năng Halt lại nếu metric xấu.
- Có kế hoạch cho người đã cài bản lỗi.
- Điều kiện và thời gian quan sát được ghi trong incident record.

### 19.2. Không coi 10 phút “không crash” là proof

Nếu chỉ có 50 active users và 0 crashes, quy tắc thống kê **rule of three** cho một phép thử độc lập cho cận trên khoảng 95% xấp xỉ `3/50=6%`. Đây là **ước lượng thô**, không áp dụng trực tiếp như tiêu chuẩn Play vì telemetry có sampling bias, correlation và reporting delays. Ý chính: **0/50 không có nghĩa xác suất lỗi thật bằng 0**.

### 19.3. Resume từng bước

Khi Resume một staged rollout đã Halt, có thể giữ tỷ lệ thấp rồi đánh giá lại. Google Play không tự tăng phần trăm; người có quyền phải cập nhật và xác minh. Tập người dùng của đợt resumed được giữ theo cơ chế Play, không giả định đó là nhóm người hoàn toàn mới.

## 20. Phân tích theo cohort để tránh trung bình đánh lừa

Chia số liệu theo:

- versionCode/build ID/applicationId.
- Device model, Android API, RAM tier, ABI.
- Quốc gia/vùng, track và đường nâng phiên bản.
- Online/offline, pending outbox age.
- App foreground/background, feature path bị lỗi.
- Backend deployment thời điểm xảy ra.
- Room schema/migration history.
- Users active theo cùng cửa sổ và cùng định nghĩa mẫu số.

Nếu `12/100` user của máy RAM thấp gặp crash, tổng rate của build có thể chưa phản ánh đúng mức độ sự cố trên thiết bị đó. Không trộn số Crashlytics sessions với Android vitals DAU để tạo ra một “core vital” tự đặt tên.

### 20.1. Lỗi backend chung hay client riêng?

| Quan sát | Hướng điều tra |
| --- | --- |
| 305 crash, 304 ổn cùng thời gian. | Client code/R8/Room/navigation 305. |
| 304 và 305 đều tăng lỗi HTTP 500. | Backend/infra/deployment. |
| 305 mất note khi sync nhưng 304 không. | Revision/outbox client 305. |
| Crashlytics đột nhiên 0 events nhưng backend 5xx tăng. | Telemetry ingestion/SDK blind spot. |
| Chỉ một API/ABI gặp ANR. | OS-specific code, JNI/render/Room contention. |
| Remote flag tắt nhưng request vẫn tới server. | Client offline/cache/in-flight Worker; cần server guard. |

**Root cause chưa chắc không ngăn Halt.** Khi có rủi ro nghiêm trọng, giảm phơi nhiễm trước và tiếp tục điều tra song song.

## 21. Quy trình ứng cứu có mốc trách nhiệm

Đây là **runbook đề xuất**, không phải SLA chính thức của Play:

| Giai đoạn | Hành động | Bằng chứng |
| --- | --- | --- |
| `DETECTED` | Alert/ticket, xác định app, version, track. | Incident ID/timestamp. |
| `TRIAGED` | Phân loại severity, data/security impact và sample. | Decision owner, hypothesis. |
| `HALT_REQUESTED` | Operator thực hiện thao tác Play nếu cần. | Ticket/operator được phân công. |
| `HALTED_VERIFIED` | Mở lại Play, xác nhận đúng release trạng thái Halt. | Screenshot/link trạng thái + UTC. |
| `MITIGATED` | Backend write guard/feature safety được test. | Server client acceptance evidence. |
| `HOTFIX_TESTED` | Build 306 test on target versions/devices. | Artifacts/tests/Room migration results. |
| `FIX_ROLLING_OUT` | Phát hành 306 có canary/monitoring. | Version adoption + alert panel. |
| `RECOVERY_VERIFIED` | Không còn lỗi mới; pending/outbox phục hồi. | Data integrity + crash/ANR metrics. |
| `CLOSED` | Impact & remaining affected users được theo dõi/đóng. | RCA/postmortem, action owners. |

**Khác biệt bắt buộc:** `HALT_REQUESTED` không phải `HALTED_VERIFIED`. Một thông báo “đã nhắn team release dừng” không bảo đảm Play đã áp dụng.

### 21.1. Nếu không có người có quyền Play

Kích hoạt người dự phòng/admin, ghi rõ blocker và dùng các biện pháp **backend safety** có phê duyệt. Không tuyên bố đã Halt; chuẩn bị quyền truy cập trước release để tránh tình huống này.

## 22. Giao tiếp với người dùng và support

Thông điệp đúng cần nói:

- Version bị ảnh hưởng và rằng **đang tạm dừng phân phối mới**.
- Người đã cài bản lỗi vẫn có thể bị ảnh hưởng.
- Có nguy cơ nào được **xác minh**, nguy cơ nào còn đang điều tra.
- Người dùng nên tránh thao tác nào nếu cần bảo vệ dữ liệu (không mặc định yêu cầu uninstall).
- Cách liên hệ support và cung cấp thông tin tối thiểu.
- Không hứa ngày phát hành hotfix khi chưa được phê duyệt.
- Không yêu cầu gửi note body/token qua email.

### 22.1. Mẫu thông báo

> Chúng tôi đã tạm dừng phân phối bản cập nhật 3.0.5 sau khi phát hiện vấn đề có thể ảnh hưởng đến việc mở và đồng bộ ghi chú trên một số thiết bị. Việc tạm dừng không tự hạ phiên bản trên những máy đã cập nhật. Nhóm đang kiểm tra nguyên nhân và chuẩn bị biện pháp khắc phục. Nếu bạn còn ghi chú chưa đồng bộ, vui lòng không xóa dữ liệu ứng dụng. Hãy liên hệ hỗ trợ nếu gặp lỗi để nhận hướng dẫn phù hợp.

Đây là **mẫu minh họa**, không phải tin đã được gửi hay khẳng định bản 305 có sự cố thật.

## 23. Bảo vệ quyền riêng tư trong incident

- Không ghi note body, session token, file URI đầy đủ hay email vào Crashlytics custom keys.
- Không upload raw database Room của người dùng vào một bug tracker public.
- Khi cần reproducer, dùng tài khoản và dữ liệu giả trên test backend.
- Thu user/device count với chính sách đồng ý và giới hạn retention phù hợp.
- Giữ access audit với những ai có quyền Play release, backend kill switch và incident details.
- Nếu nghi lộ dữ liệu, làm việc với security/privacy ngay; không chỉ sửa metric.

### 23.1. Mapping và stack trace cũng cần đúng release

Một stack trace bị R8 obfuscate cần `mapping.txt` của đúng build 305 mới retrace đáng tin. Dùng mapping 304 hoặc 306 có thể tạo class name sai. Mapping là artifact nội bộ cần lưu với AAB/CI commit; không phải private signing key.

## 24. Cách ghi mốc thời gian và nhận định

Mẫu incident log:

```text
INCIDENT: NOTE-ROLLOUT-305
App: com.example.notebook
Track: Production
Version: 3.0.5 / versionCode 305
Observed rollout: 5%
Decision: HALT
Severity: SEV-1 suspected
Signal 1: 34 fatal-impacted users / 2,000 active (sample)
Signal 2: 12/100 low-RAM users affected (sample)
Signal 3: possible local note overwrite, not yet confirmed
Halt requested UTC: [fill]
Halt verified UTC: [fill]
Decision owner: [fill]
Release operator: [fill]
Crashlytics/Play references: [private links]
Backend mitigation: [PASS/FAIL/NOT RUN]
Room/outbox integrity: [PASS/FAIL/NOT RUN]
Hotfix candidate: [version, buildId, tests]
Users already running 305: [measured value or unknown]
Next decision checkpoint: [fill]
```

Không thay `Halt verified UTC` bằng thời điểm gửi tin nhắn Slack. Không điền `PASS` cho trạng thái chưa truy cập Play/backend, và không đưa danh tính/token người dùng thật vào báo cáo.


## 25. Đặt health gates theo ba lớp

Không nên dùng một con số “crash dưới 1%” làm điều kiện duy nhất để tăng tỷ lệ. Một release gate thực tiễn cần ít nhất ba lớp:

| Lớp | Câu hỏi | Chỉ thị quyết định |
| --- | --- | --- |
| **G1 — Safety** | Có data loss, account leak, security incident, migration destructive hoặc sync corruption không? | Có bằng chứng đáng tin → **HALT**, bất kể crash rate. |
| **G2 — Stability** | Crash/ANR/launch failures có tăng theo version/device so baseline không? | Tăng đáng kể → HOLD/HALT theo severity và tác động. |
| **G3 — Observability** | Có đủ số người active, sự kiện và dữ liệu theo cohort, backend và offline flow không? | Chưa đủ → **HOLD**, không tự tăng. |

### 25.1. Ví dụ ngưỡng nội bộ (không phải ngưỡng Play)

Một đội có thể đặt **mục tiêu học tập**:

- G1 phải không có hard-stop đang mở.
- G2 yêu cầu tỷ lệ impacted users không vượt quá baseline + một tolerance đã được phê duyệt; xem cả từng device model.
- G3 yêu cầu theo dõi ít nhất một cửa sổ có sample phù hợp và đủ hoạt động ở flow rủi ro.
- Sau mỗi lần tăng từ 5% lên 10%/20%, đánh giá lại theo cùng gates.
- Khi tín hiệu contradictory, ưu tiên điều tra/HOLD; khi data loss/security đáng tin, **HALT** trước.

**Các giá trị tolerance, min sample và cửa sổ phải do team chọn theo phân phối người dùng và mục tiêu bảo vệ**, không sao chép ngưỡng Play core vitals thành con số SLO nội bộ.

### 25.2. Kotlin: một hàm ra quyết định minh bạch

Đây là **logic minh họa** cho chương trình phát hành, không phải đoạn mã tự nhấn Play Halt.

```kotlin
enum class RolloutAdvice {
    CONTINUE_REVIEW,
    HOLD,
    HALT_IMMEDIATELY
}

data class ReleaseSignals(
    val credibleDataLoss: Boolean,
    val credibleAccountLeak: Boolean,
    val credibleSecurityIssue: Boolean,
    val severeCrashRegression: Boolean,
    val severeAnrRegression: Boolean,
    val enoughComparableData: Boolean
)

fun adviseRollout(signals: ReleaseSignals): RolloutAdvice {
    if (
        signals.credibleDataLoss ||
        signals.credibleAccountLeak ||
        signals.credibleSecurityIssue
    ) {
        return RolloutAdvice.HALT_IMMEDIATELY
    }
    if (
        signals.severeCrashRegression ||
        signals.severeAnrRegression
    ) {
        return RolloutAdvice.HOLD
    }
    if (!signals.enoughComparableData) {
        return RolloutAdvice.HOLD
    }
    return RolloutAdvice.CONTINUE_REVIEW
}
```

`HOLD` ở đây là một **advice nội bộ**, không tác động Play. Trong tình huống crash/ANR SEV-1 đã được xác nhận, incident commander có thể nâng thành **HALT ngay**; không coi hàm mẫu này là engine chính sách hoàn chỉnh. `CONTINUE_REVIEW` cũng **không tự tăng 100%** — vẫn cần người phê duyệt và kiểm soát phát hành.

### 25.3. Unit test những bất biến an toàn

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RolloutAdviceTest {

    @Test
    fun oneCredibleDataLossOverridesHealthyCrashCounts() {
        val result = adviseRollout(
            ReleaseSignals(
                credibleDataLoss = true,
                credibleAccountLeak = false,
                credibleSecurityIssue = false,
                severeCrashRegression = false,
                severeAnrRegression = false,
                enoughComparableData = true
            )
        )

        assertEquals(
            RolloutAdvice.HALT_IMMEDIATELY,
            result
        )
    }

    @Test
    fun insufficientSamplesMustNotAutoContinue() {
        val result = adviseRollout(
            ReleaseSignals(
                credibleDataLoss = false,
                credibleAccountLeak = false,
                credibleSecurityIssue = false,
                severeCrashRegression = false,
                severeAnrRegression = false,
                enoughComparableData = false
            )
        )

        assertEquals(RolloutAdvice.HOLD, result)
    }
}
```

**Giới hạn test:** Nó chỉ chứng minh policy pure function. Không chứng minh Play đã Halt, Firebase đã gửi alert, server đã chặn writes hay người dùng đã nhận hotfix. Những thành phần đó cần integration/ops verification riêng.

## 26. Tự động cảnh báo nhưng không tự động hành động mù quáng

### 26.1. Các loại alert nên cấu hình

- Crashlytics new fatal/regressed issues.
- Crashlytics increasing-velocity alerts theo app version.
- Android vitals device-specific crash/ANR warnings.
- Backend error rate, write rejection/concurrency conflict.
- Outbox stuck/pending age bất thường.
- Sự kiện sync ACK version guard mismatch.
- Support tickets có từ khóa mất dữ liệu/không mở app.
- Release dashboard có độ trễ ingestion vượt mức cho phép.

Tài liệu Crashlytics cho phép velocity alert dùng **tỷ lệ sessions và tối thiểu số người bị ảnh hưởng** trong khoảng quan sát, có yêu cầu SDK và quyền/cấu hình notification. Khi dùng cần kiểm channel thực sự nhận alert; **không giả định mọi loại alert bật mặc định**.

### 26.2. Bản thân alert phải có runbook

Một alert hữu ích chứa: app/version, cohort, thời gian UTC, số impacted users, metric source, severity gợi ý, link raw issue, người nhận, hành động kiểm Play/kill switch có quyền và cách ghi nhận **HALTED_VERIFIED**. Không gửi note body/token vào Slack/email để tăng context.

### 26.3. Cơ chế phê duyệt có lý do

Không thiết lập bot tự Halt/Resume tất cả release chỉ vì một sample nhỏ nếu chưa có guard tránh false positives, quyền hạn và audit. Ngược lại, **hard-stop đáng tin** cần quyền xử lý nhanh; có thể có chính sách incident commander ra quyết định rồi release operator thực thi. Nếu tự động hóa thật, cần test sandbox, idempotency, rollback của chính automation và đường override rõ.

## 27. Các giới hạn và cạm bẫy của Play Console

| Cạm bẫy | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đã 5% nên chỉ bỏ lịch tăng. | Eligible users vẫn có thể nhận bản lỗi. | Sử dụng **Halt rollout** thật khi cần. |
| Nhấn Halt trên version/track khác. | Bản lỗi vẫn được phân phối. | Kiểm app ID, versionCode, track, trạng thái sau hành động. |
| Nghĩ Halt gỡ app khỏi người đã cài. | Bỏ qua hotfix/mitigation cho U1/U2. | Theo dõi active users theo version. |
| Nghĩ bản 100% không thể Halt. | Bỏ qua khả năng hiện có của Play. | Xem tài liệu full-release Halt và điều kiện. |
| Nghĩ mọi bản 100% đều Halt được. | First release/policy violation không có fallback phù hợp. | Kiểm previous fully live release. |
| Nhấn Resume khi bug trong binary chưa sửa. | Mở rộng lại lỗi. | Phát hành fixed AAB hoặc chứng minh external mitigation an toàn. |
| Không có quyền production release. | Không thực thi kịp khi xảy ra SEV-1. | Chuẩn bị operator/admin dự phòng. |
| Đánh giá theo tổng crash rate. | Bỏ sót per-device 12% hoặc data corruption 0 crash. | Segment và business invariants. |
| Không xác minh sau Halt. | Báo đã dừng nhưng Play chưa áp dụng. | Refresh/reopen và lưu bằng chứng. |
| Tắt backend write toàn cục không review. | Chặn cả users khỏe, nguy cơ mất/treo pending work. | Scoped mitigation, business owner, rollback policy. |
| Thay đổi config không có tracking. | Không biết thiết bị nào đã nhận flag. | Config version/timestamp + telemetry phù hợp. |
| Hotfix không tương thích schema 305. | App tiếp tục crash khi update. | Test 304→306 và 305→306. |
| Xóa outbox để dashboard “pending=0”. | Dữ liệu chưa sync bị mất. | Giữ bền, reconciliation. |
| Đẩy 306 ngay 100% chưa test. | Có thể phát sinh incident mới. | Canary/hotfix rollout với critical-flow tests. |

### 27.1. Cập nhật giao diện không thay nguyên tắc

Tên menu Play Console có thể đổi. Khi sử dụng tài liệu, kiểm **track → Releases → đúng release → Manage rollout → Halt/Resume/Update**, rồi xác minh trạng thái. Không viết script dựa hoàn toàn vào tọa độ pixel/screenshot cũ.

## 28. Khi sự cố đến từ backend chứ không từ binary mới

Một lỗi HTTP 500 có thể xuất hiện trên cả 304 và 305 ngay sau backend deployment. HALT 305 có thể cần khi rollout tăng nguy cơ hoặc đang có bug khác, nhưng **không đủ khôi phục dịch vụ**. Cần quản lý backend incident độc lập.

### 28.1. Bảng evidence

| Bằng chứng | Cách diễn giải |
| --- | --- |
| 304 và 305 cùng thấy tỷ lệ 500 tăng sau deploy server. | Nghiêng về backend problem. |
| Chỉ 305 gửi payload có field mới. | Client/backend compatibility problem. |
| Server nhận duplicate opKey từ 305, 304 không. | Có thể bug WorkManager/retry client mới. |
| Server ACK v2 khi local client 305 đã v3. | Cần inspect revision guard hai phía. |
| 304 vẫn ghi được notes nhưng 305 bị 403. | Kiểm version-gated auth/endpoint changes. |
| Crashlytics 305 0 crashes, server logs báo overwrite. | Data-loss issue không cần fatal crash. |

Đừng chờ attribution 100% mới bảo vệ người dùng. Nếu chưa có nguyên nhân, ghi `ROOT_CAUSE_PENDING` và làm containment theo mức rủi ro.

### 28.2. Một kill switch phải có test fail-safe

Khi backend từ chối write, client không được coi đó là success rồi xóa outbox. Khi user offline, client tiếp tục local save đúng. Khi backend cho phép trở lại, WorkManager dùng same operation ID và đúng account. Test cả điều kiện client không nhận remote config mới.

## 29. Bằng chứng xác minh sau mỗi thao tác

| Thao tác | Trạng thái dễ báo nhầm | Oracle hợp lệ |
| --- | --- | --- |
| Gửi yêu cầu Halt. | "Đã Halt" khi chưa xác nhận. | Play hiển thị release/track chính xác ở trạng thái Halt. |
| Backend deploy write gate. | "Đã an toàn" khi code merge. | API integration tests/rejected write thật. |
| Remote config tắt sync. | "Tất cả app đã dừng". | Config delivery/adoption, kiểm in-flight/offline behavior. |
| Worker pause. | "Không còn pending data". | Room outbox còn, không HTTP side effect. |
| Build 306 thành công. | "Người dùng đã được sửa". | Package 306 đã phân phối và adoption thực. |
| Crashlytics ít events. | "Không còn crash". | Cùng sample/window và ingestion health tốt. |
| Android vitals không cảnh báo. | "Không có lỗi dữ liệu". | Business invariants/audit/Room test độc lập. |
| Đổi versionName. | "Đã có hotfix". | AAB mới/versionCode đúng, ký/verify build. |
| Test synthetic crash. | "Production toàn diện PASS". | Chỉ test đúng code path, release QA scope được ghi. |

## 30. Mẫu báo cáo sau sự cố

Mẫu timeline **giả định**:

```text
08:00 UTC  — 305 starts rollout at 5%.
09:15 UTC  — Crashlytics issue volume spikes in NoteDetail.
09:24 UTC  — Support reports possible offline overwrite.
09:27 UTC  — SEV-1 suspected; HALT requested.
09:31 UTC  — Play 305 Production HALTED verified.
09:45 UTC  — Backend guard rejects stale note revisions.
11:10 UTC  — QA reproduces old-notification NPE.
12:20 UTC  — Fix and Room/outbox regression tests underway.
T+next      — 306 candidate and release gating pending.
```

**Đây không phải lịch sử có thật**, nên không dùng thời gian này làm bằng chứng incident. Một timeline thật cần timestamp UTC của từng hệ thống, source logs và người thực hiện.

### 30.1. Postmortem không đổ lỗi cá nhân

Các câu hỏi nên đặt:

- Vì sao test trước release không bắt được note đã xóa hoặc outbox ACK race?
- Vì sao alert mất dữ liệu không hiện rõ trước khi tăng tỷ lệ?
- Có đường xác nhận Halt và dự phòng quyền Play không?
- Có bỏ qua thiết bị RAM thấp trong canary?
- Có đủ data-loss oracle ngoài crash dashboard không?
- Remote flag có hiệu lực khi offline không; cần server guard nào?
- Migration 305→306 có cần support đặc biệt không?
- Những người đã cài 305 được hỗ trợ ra sao?
- Có giữ mapping/source đúng build để đọc trace không?
- Release gate nào sẽ ngăn lặp lại incident?

Mục tiêu postmortem là giảm xác suất/tác động lần tới, không biến biểu đồ xanh thành lời khẳng định không có lỗi.

## 31. Chọn hình thức thử nghiệm an toàn

Trong bài học, người học có thể thực hành qua **tabletop simulation** và **build QA trên internal/closed test**. Không cần hay không nên tự ý dừng một production rollout thật để làm bài.

- Tạo release status giả lập trong tài liệu, không gọi Play Publishing API thật.
- Dùng Firebase test app/backend test với tài khoản giả.
- Unit test quyết định severity và save policy.
- Room file-backed tests cho note/outbox.
- WorkManager test driver cho constraints/retry.
- Instrumented UI test mở notification cũ.
- Manual Play walkthrough trong môi trường có quyền chỉ khi được phê duyệt.
- Báo `NOT RUN — NO_PLAY_ACCESS` nếu không được thao tác console.

**Phân biệt kiểm tra hiểu quy trình và việc đã thực hiện trên production.** Chỉ thao tác thật trên track được cấp quyền mới chứng minh rollout state; sách bài học không là lịch sử release.


## 32. Ma trận 44 tình huống sau phát hành

**Tất cả ca bên dưới là đề kiểm thử, chưa có kết quả chạy.** Mỗi ca độc lập, trừ khi nêu rõ một chuỗi trong chính hàng đó.

| Mã | Tình huống | Kết quả cần kiểm |
| --- | --- | --- |
| **RL-01** | 305 đang rollout 5%, phát hiện crash nghiêm trọng. | HALT ở đúng Production release; xác minh status. |
| **RL-02** | Incident commander chỉ bảo không tăng 20%. | Đánh dấu HOLD, không báo đã HALT. |
| **RL-03** | 305 đã Halt nhưng user đã cài. | User vẫn chạy 305; cần mitigation/hotfix. |
| **RL-04** | Staged 5%, dashboard có đúng 5% installed? | Không suy phần trăm installed từ rollout targeting. |
| **RL-05** | 305 Resume sau Halt ở 5%. | Tập users theo chính rollout, không mặc định có cohort mới. |
| **RL-06** | Auto-increase 5→20 không có operator. | Phát hiện không đúng policy; Play không tự tăng theo lịch mặc định. |
| **RL-07** | Bản 305 đã 100% và có bản 304 trước hợp lệ. | Xem khả năng fully rolled-out Halt và fallback đúng. |
| **RL-08** | Bản hiện tại là first release trên track. | Không hứa full-release Halt có previous fallback. |
| **RL-09** | Bản trước vi phạm Play policy. | Không dùng previous release làm fallback. |
| **RL-10** | Nhấn Halt nhầm Closed testing. | Production 305 còn, test FAIL. |
| **RL-11** | Operator gửi yêu cầu Halt nhưng chưa kiểm trạng thái. | HALT_REQUESTED, không HALTED_VERIFIED. |
| **RL-12** | User 305 offline ba ngày sau khi Halt. | Local draft/outbox vẫn bền, không tin Remote Config tác động ngay. |
| **RL-13** | User bị crash một lần nhưng có 10 crash events. | Impact user count không phải event count. |
| **RL-14** | 305 có 34/2.000 impacted users. | Tính 1,7% theo mẫu số riêng; không gán thành Android vitals. |
| **RL-15** | 304 có 8/2.000 impacted users. | Baseline 0,4%; chênh lệch 1,3 điểm %. |
| **RL-16** | 12/100 users nhóm RAM thấp gặp fatal crash. | Phát hiện 12% segment, không để tổng che lấp. |
| **RL-17** | Không có event trong 10 phút đầu. | Không tự cho phép tăng nếu sample/ingestion thiếu. |
| **RL-18** | Android vitals core vital vượt ngưỡng. | Phân tích device/cohort, không coi threshold là ngưỡng duy nhất của Halt. |
| **RL-19** | Có một case đáng tin ghi đè note. | HALT precautionary, điều tra data integrity. |
| **RL-20** | B đọc được note A nhưng crash rate 0. | HALT/security incident, xử lý backend auth. |
| **RL-21** | Backend mới gây HTTP 500 cho cả 304/305. | Backend triage song song; Halt 305 không đủ sửa server. |
| **RL-22** | Crashlytics report 0 do collection SDK lỗi. | Không khẳng định 0 crashes. |
| **RL-23** | Crashlytics velocity alert đến muộn. | Kiểm SDK/channel/notification settings; không thay backend signals. |
| **RL-24** | Firebase Release Monitoring chờ thêm users. | HOLD khi thiếu evidence theo risk; không giả dashboard healthy. |
| **RL-25** | Client flag tắt sync, app 305 đang offline. | Không tin flag đã tới; cần server protection. |
| **RL-26** | Worker đang gửi request khi flag đổi. | Xử lý in-flight request, server idempotency/write guard. |
| **RL-27** | Worker thấy paused policy. | Không xóa Room pending op. |
| **RL-28** | App gọi `cancelAllWork()` khi incident. | Không làm hỏng các worker ngoài sync; scope đúng. |
| **RL-29** | Server ACK v2 khi local có v3. | v3 vẫn pending, không bị overwrite. |
| **RL-30** | Server đã commit nhưng response ACK mất. | Retry same operationId, không double-write. |
| **RL-31** | A logout, B login; Worker A pending. | Không gửi A operation bằng token B. |
| **RL-32** | 305 cập nhật Room v7→v8. | Hotfix 306 đọc DB v8 được, không downgrade phá data. |
| **RL-33** | User 304 nâng thẳng lên 306. | Migration từ schema cũ đúng. |
| **RL-34** | User 305 offline nâng 306, rồi online. | Outbox/v3 không mất, sync hợp lệ. |
| **RL-35** | Team revert code 304 rồi muốn phát hành versionCode 304. | Không dùng cách downgrade mặc định; tạo update versionCode mới. |
| **RL-36** | Hotfix 306 phát hành nhưng nhiều máy vẫn ở 305. | Theo dõi adoption, không tuyên bố mọi user đã fix. |
| **RL-37** | Resume lại chính binary 305 dù code vẫn lỗi. | Không đạt exit criteria; cần fixed AAB. |
| **RL-38** | Crash/ANR ổn nhưng data-loss signal còn. | Không Resume; hard stop ưu tiên. |
| **RL-39** | Crashlytics và Android vitals có mẫu số khác. | Không trộn hai tỷ lệ. |
| **RL-40** | Mapping trace của 305 lấy từ 304. | Không tin retrace; dùng đúng build/mapping archive. |
| **RL-41** | Dùng `pm clear` để “sửa” outbox. | Không được; có nguy cơ mất notes chưa sync. |
| **RL-42** | Support cần raw note body để điều tra. | Dùng test fixture/redacted metadata, hạn chế PII. |
| **RL-43** | Không có quyền Play production khi cần Halt. | Kích hoạt operator dự phòng, ghi blocker. |
| **RL-44** | Chưa truy cập Play nhưng report HALTED PASS. | Đổi NOT VERIFIED, không bịa. |

### 32.1. Phân nhóm kiểm thử

- **Phân phối và thao tác Play:** RL-01–12, RL-43–44.
- **Chỉ số và quan sát:** RL-13–18, RL-22–24, RL-39.
- **Dữ liệu/bảo mật/sync:** RL-19–21, RL-25–31, RL-41–42.
- **Hotfix/khôi phục:** RL-32–38.
- **Truy nguyên lỗi:** RL-40.

Một ca có thể liên quan nhiều nhóm. **Không coi ma trận là bằng chứng test PASS chỉ vì bài đã liệt kê đủ ca.**

## 33. Bài thực hành: quyết định dừng rollout 305

### 33.1. Đề bài

Đội Notebook đang ở **5% Production rollout** của `3.0.5 / versionCode 305`. Dự định tăng lên 20% vào cuối phiên giám sát. Có dữ liệu giả:

- Active users 305: **2.000**, impacted fatal users: **34**.
- Active users 304: **2.000**, impacted fatal users: **8**.
- Nhóm RAM thấp trên 305: **100** active, **12** impacted.
- Support báo một trường hợp đáng tin về note v3 bị ghi đè sau khi sync.
- Worker `SyncNotesWorker` có pending operation `op-a-042-v3`.
- Bản 305 là **staged rollout**, chưa đạt 100%.
- Có người đã cài 305, có người vẫn ở 304 và một nhóm 305 offline.
- Chưa có test xác nhận backend write gate đã bảo vệ stale revision.
- Chưa có bản hotfix 306 và chưa xác minh Play đã Halt.

**Các tình huống độc lập sau đây không cộng dồn tự động**: (i) 305 còn staged 5%, (ii) 305 đã 100%, (iii) backend lỗi chung 304/305. Khi thực hành phần lựa chọn, phải nói rõ bạn đang xét tình huống nào.

### 33.2. T1 — Phân tích mức nghiêm trọng và quyết định

1. Tính fatal-impacted users rate cho 305 và 304.
2. Tính chênh lệch điểm phần trăm và tỷ số tương đối.
3. Tính tỷ lệ của nhóm RAM thấp.
4. Xác định vì sao một phản ánh note bị ghi đè đáng tin là hard-stop, dù chưa có nhiều crash.
5. Chọn `CONTINUE/HOLD/HALT` và giải thích vì sao.
6. Phân biệt dashboard chưa đủ data và dashboard đã xác minh không lỗi.
7. Nêu người có quyền nhấn Halt và người ra quyết định.
8. Chỉ rõ căn cứ cần ghi trước/sau action.

**Đầu ra:** một decision note ngắn có severity, số liệu, action, owner và evidence.

### 33.3. T2 — Thao tác Play (simulation hoặc test environment)

1. Chọn app `com.example.notebook` và Production track.
2. Xác nhận release `305` đang ở 5% trong fixture.
3. Xác định đường **Releases → Manage rollout → Halt rollout**.
4. Nếu chỉ là tabletop, ghi **SIMULATED**, không nói đã thao tác thật.
5. Nếu có quyền theo bài tập trong môi trường được phép, quan sát trạng thái **HALTED_VERIFIED**.
6. Liệt kê tác động cho nhóm U0/U1/U2.
7. Giải thích sự khác nhau với HOLD và Pause một CI job.
8. Nêu điều kiện khác khi đây là bản 100% thay vì staged 5%.
9. Không thao tác Production thật nếu chưa được phép.
10. Lưu audit timestamp/operator/trạng thái đúng mức bằng chứng.

**Đầu ra:** checklist thao tác và xác nhận, hoặc ghi `NOT RUN — NO_PLAY_ACCESS`.

### 33.4. T3 — Bảo vệ dữ liệu trên các máy đã cài

1. Vẽ luồng `Room note v3 → outbox → Worker → server ACK v2`.
2. Chỉ ra nơi ACK cũ có thể ghi đè local v3.
3. Thiết kế version guard/idempotency tại client và server.
4. Đề xuất feature flag/server gate để tạm dừng write nguy hiểm.
5. Đảm bảo app 305 offline không bị giả định nhận config lập tức.
6. Khi paused, test pending op vẫn nằm trong Room.
7. Test A logout/B login không gửi operation A bằng B token.
8. Không xóa app data/outbox để “giảm lỗi”.
9. Đề xuất message cho người dùng đã cài 305.
10. Nêu dữ liệu đã hỏng sẽ cần recovery/audit ra sao.

**Đầu ra:** mô tả invariant, Kotlin/unit test hoặc Room test, và bảng data correctness.

### 33.5. T4 — Hotfix, Resume và hậu kiểm

1. Thiết kế patch riêng cho lỗi NPE mở note đã xóa.
2. Thiết kế patch bảo vệ ACK v2 không ghi đè v3.
3. Build `306` với versionCode mới và mapping riêng khi thực hành.
4. Test đường nâng `304→306` và `305→306`.
5. Test pending ops offline trước/sau update.
6. Đánh giá có nên Resume binary 305 hay ship fixed 306.
7. Đặt exit criteria G1/G2/G3 và thời gian quan sát.
8. Theo dõi adoption 306 và lượng user 305 còn active.
9. Viết bản tóm tắt incident và action items.
10. Ghi `NOT RUN` cho build/Play/Crashlytics không thực hiện.

**Đầu ra:** release/hotfix checklist cùng kế hoạch theo dõi data/quality.

## 34. Hướng dẫn tự đối chiếu bài thực hành

### 34.1. T1 — Kết quả tính toán

\[
\text{305 rate} = \frac{34}{2000}\times100\% = 1{,}7\%
\]

\[
\text{304 rate} = \frac{8}{2000}\times100\% = 0{,}4\%
\]

- Chênh lệch tuyệt đối = `1,3 điểm phần trăm`.
- Tỷ số = `1,7 / 0,4 = 4,25 lần`.
- RAM thấp = `12/100 = 12%`.
- Đây là **tỷ lệ impacted users theo fixture**, không phải Play core vitals.
- Có nghi ngờ đáng tin về note v3 bị ghi đè → **HALT precautionary** là lựa chọn an toàn trong scenario.
- Cần xác minh để tìm root cause, nhưng không chờ xác minh đầy đủ mới chặn thêm người nhận lỗi.

### 34.2. T2 — Hành động Play

- HOLD kế hoạch tăng 5→20 chưa ngăn Play phân phối cho users vẫn eligible trong 5%.
- HALT staged rollout ở đúng version/track **ngăn thêm người nhận trong đợt**; người đã cài 305 còn ở 305.
- Fully rolled-out Halt có cơ chế fallback cho previous fully live release **với giới hạn**, không hạ version đã cài.
- Phải kiểm trạng thái **HALTED_VERIFIED**, không chỉ có tin nhắn yêu cầu.
- Không có quyền Play → `NOT RUN` hoặc `SIMULATED`.

### 34.3. T3 — Bảo vệ Room/WorkManager

- v3 và `op-a-042-v3` còn pending sau ACK v2.
- Pause không xóa outbox/Room data.
- Backend gate chặn stale/destructive writes; có thể cần reject theo revision.
- Client offline không nhận flag ngay, nên backend vẫn phải kiểm.
- Same operationId khi retry, không duplicate data.
- Session/owner validation chặn A→B.
- Không dùng `pm clear`/uninstall làm “phục hồi”.
- Có kế hoạch restore/snapshot cho data đã bị hỏng nếu có thể.

### 34.4. T4 — Release recovery

- 306 là binary mới/versionCode mới, có mapping/QA riêng.
- 304→306 và 305→306 đều test migration; các đường offline cũng được kiểm.
- Không Resume binary 305 khi lỗi nằm trong chính binary chưa được sửa.
- Khách hàng 305 còn cần được hỗ trợ ngay cả sau khi 306 phát hành.
- Exit criteria bao gồm security/data, crash/ANR và telemetry reliability.
- Incident đóng khi evidence đủ, không chỉ dashboard “xanh”.

## 35. Phiếu nghiệm thu 20 mục

| Mã | Bằng chứng phải có | Kết quả |
| --- | --- | --- |
| **E01** | Nắm đúng trạng thái 305 ở 5% Production. | PASS/FAIL/NOT RUN |
| **E02** | Tính 1,7%/0,4%/1,3pp/4,25x đúng. | PASS/FAIL/NOT RUN |
| **E03** | Tính 12% cohort RAM thấp và hiểu impact. | PASS/FAIL/NOT RUN |
| **E04** | Phân biệt impacted user rate với Android vitals core metric. | PASS/FAIL/NOT RUN |
| **E05** | Hard stop cho data loss/account leak, không chờ threshold. | PASS/FAIL/NOT RUN |
| **E06** | Phân biệt HOLD với HALT trên Play. | PASS/FAIL/NOT RUN |
| **E07** | Đúng app/version/track trong Play. | PASS/FAIL/NOT RUN |
| **E08** | HALTED_VERIFIED có bằng chứng hoặc ghi SIMULATED/NOT RUN. | PASS/FAIL/NOT RUN |
| **E09** | Hiểu users đã cài 305 vẫn có 305. | PASS/FAIL/NOT RUN |
| **E10** | Giải thích full 100% Halt và các giới hạn. | PASS/FAIL/NOT RUN |
| **E11** | Mitigation client/backend có kế hoạch cho offline users. | PASS/FAIL/NOT RUN |
| **E12** | Outbox v3 được giữ khi pause. | PASS/FAIL/NOT RUN |
| **E13** | ACK v2 không mark v3 synced. | PASS/FAIL/NOT RUN |
| **E14** | Không gửi account A với token B. | PASS/FAIL/NOT RUN |
| **E15** | Không clear Room/uninstall để tránh crash. | PASS/FAIL/NOT RUN |
| **E16** | Hotfix 306 có versionCode/mapping đúng. | PASS/FAIL/NOT RUN |
| **E17** | Upgrade 304→306 và 305→306 được test. | PASS/FAIL/NOT RUN |
| **E18** | Resume có exit criteria và người phê duyệt. | PASS/FAIL/NOT RUN |
| **E19** | Support/comms không tiết lộ note body/token. | PASS/FAIL/NOT RUN |
| **E20** | Báo cáo đúng PASS/FAIL/NOT RUN theo việc thực làm. | PASS/FAIL/NOT RUN |

**Không tự đánh toàn bộ E01–E20 PASS:** nếu chỉ là bài tabletop, các mục lý thuyết có thể PASS theo đáp án, nhưng thao tác console, backend gate, build hotfix và thiết bị phải là **SIMULATED/NOT RUN** khi chưa thực hiện thực tế.


## 36. Câu hỏi tự kiểm tra

1. Staged rollout dùng cho lần phát hành đầu tiên của ứng dụng hay cho bản cập nhật?
2. Rollout ở 5% có đồng nghĩa đúng 5% người dùng đã cài bản mới không?
3. Google Play có tự tăng tỷ lệ 5→20→100 theo lịch mặc định không?
4. HOLD kế hoạch tăng tỷ lệ có giống HALT trong Play Console không?
5. Khi Halt staged rollout, người đã cài bản đó có tự bị hạ version không?
6. Tại sao chỉ dừng phân phối chưa bảo vệ được người đã cài 305 và đang offline?
7. Google Play hiện có khả năng Halt bản đã rollout 100% không?
8. Cơ chế fully rolled-out Halt có dùng cho internal testing tracks không?
9. Tại sao không Halt được first release trên một track bằng cơ chế fallback?
10. Nếu bản trước có policy violation, Play có dùng nó làm fallback không?
11. Với app 305 đã cài, Halt full 100% có ép quay về 304 không?
12. Khi nào nên dùng binary hotfix mới thay vì Resume bản lỗi?
13. Version 305 có thể được “fix” bằng đổi tên AAB mà không build mới không?
14. Vì sao hotfix 306 cần test cả 304→306 và 305→306?
15. Vì sao revert code Room v8 về v7 có thể nguy hiểm?
16. Crash events khác impacted users thế nào?
17. Từ 34/2.000 người bị fatal crash, tỷ lệ sample là bao nhiêu?
18. Từ 8/2.000 người, tỷ lệ baseline là bao nhiêu?
19. Hai tỷ lệ trên chênh nhau bao nhiêu điểm phần trăm?
20. Tỷ lệ 305 gấp baseline mấy lần?
21. Nhóm RAM thấp có 12/100 impacted users nghĩa là bao nhiêu phần trăm?
22. Các tỷ lệ từ fixture có chính là user-perceived crash rate Android vitals không?
23. Android vitals user-perceived crash và ANR có ngưỡng bad behavior nào cho phone overall?
24. Có cần chờ vượt ngưỡng Android vitals mới Halt khi có mất dữ liệu không?
25. Crash-free users 100% có chứng minh note chưa bao giờ bị ghi đè không?
26. Vì sao một user crash 10 lần không phải 10 impacted users?
27. Vì sao Crashlytics và Android vitals có thể báo tỷ lệ khác nhau?
28. Nếu Crashlytics chưa có event sau rollout 10 phút, có được tự tăng không?
29. Trường hợp nào hard stop dù chưa chứng minh full root cause?
30. Khi remote flag tắt sync, thiết bị offline có nhận flag ngay không?
31. Backend write gate có vai trò gì khi client chưa nhận config?
32. Khi tạm dừng Worker, Room outbox phải làm gì?
33. Nếu ACK v2 đến khi local v3 pending, có được đánh dấu v3 synced không?
34. Vì sao WorkManager retry cần stable idempotency key?
35. Khi A logout rồi B login, op A có được gửi bằng token B không?
36. Trạng thái HALT_REQUESTED khác HALTED_VERIFIED ra sao?
37. Khi operator không có quyền Play, có nên báo “đã dừng” không?
38. Khi nào có thể Resume chính bản AAB bị Halt?
39. Bản 306 đã có trên Play có chứng minh mọi user 305 đã được sửa không?
40. Nếu chưa thao tác Play hoặc backend, báo PASS hay NOT RUN?
41. Vì sao không khuyên xóa dữ liệu ứng dụng khi còn note chưa sync?
42. Native crash và crash Kotlin có cùng công cụ điều tra không?
43. Vì sao không nên dựa vào một tỷ lệ trung bình tổng để phê duyệt tăng rollout?
44. Người học nên dùng tài khoản/note thật để tái hiện incident không?

### 36.1. Đáp án ngắn

1. **Bản cập nhật**, không phải phát hành đầu tiên.
2. Không; tỷ lệ là eligibility/availability, installation/adoption có độ trễ.
3. Không; tỷ lệ cần được cập nhật.
4. Không; HOLD là quyết định nội bộ, HALT thực sự thay trạng thái Play.
5. Không; vẫn chạy phiên bản đã cài.
6. Code/Room/outbox/Worker vẫn tồn tại trên máy; flags có thể chưa được nhận.
7. Có, theo điều kiện Play hỗ trợ hiện hành.
8. Không, full-release Halt loại trừ internal tracks.
9. Không có previous fully live release để phục vụ thay thế.
10. Không, previous release vi phạm policy không hợp lệ.
11. Không, người đã cài 305 không bị hạ 304 tự động.
12. Khi bug nằm trong binary và chưa được sửa bởi external mitigation đáng tin.
13. Không; cần fixed binary/versionCode mới.
14. Vì mỗi nhóm có thể có Room schema/data/outbox khác.
15. DB trên máy có thể đã migration lên v8.
16. Một user có thể tạo nhiều crash events.
17. `1,7%` theo fixture.
18. `0,4%` theo fixture.
19. `1,3 điểm phần trăm`.
20. `4,25 lần`.
21. `12%` impacted users của cohort đó.
22. Không; định nghĩa/cửa sổ/nguồn khác.
23. Crash ≥`1,09%` overall; ANR ≥`0,47%` overall tại thời điểm bài, xem docs mới.
24. Không; data loss/account leak có thể phải Halt khi rate thấp.
25. Không; business data có thể hỏng mà app không crash.
26. Impacted users đếm distinct users theo metric, không events.
27. SDK sampling/consent/session và Play DAU definitions khác.
28. Không nếu sample/ingestion chưa đủ và chưa có health gates.
29. Note bị ghi đè, account leak, nguy cơ bảo mật có bằng chứng đáng tin.
30. Không, app offline/cached config.
31. Chặn write nguy hiểm khi clients chưa cập nhật flag.
32. **Giữ nguyên** pending operations, có đường retry/reschedule phù hợp.
33. Không, v3 vẫn pending.
34. Để request lặp không tạo duplicate business write.
35. Không; owner/session isolation phải được giữ.
36. Requested là yêu cầu; Verified là đã kiểm trạng thái đúng trong Play.
37. Không; phải báo blocker và gọi operator dự phòng.
38. Khi same binary đã được xác minh an toàn, lỗi ngoài app được fix và đủ exit criteria.
39. Không; cần xem actual adoption/users vẫn ở 305.
40. `NOT RUN` hoặc `SIMULATED` đúng scope; không báo PASS thật.
41. Có thể xóa Room note/draft/outbox chưa đồng bộ.
42. Không; Kotlin R8 Retrace, native cần symbols/tombstone.
43. Một cohort device hoặc data-loss path có thể rất xấu dù tổng ổn.
44. Không; dùng synthetic fixtures, privacy-safe telemetry.

## 37. Mười lỗi tư duy phổ biến khi dừng phân phối

1. **“Tỷ lệ 5% đang giữ nguyên, vậy không có ai cập nhật thêm.”** Không đúng: cohort eligible vẫn có thể nhận app.
2. **“Đã Halt thì 305 biến mất khỏi tất cả điện thoại.”** Không đúng: người đã cài tiếp tục dùng.
3. **“Bản 100% không thể Halt.”** Không còn đúng theo khả năng Play hiện hành; cần kiểm các giới hạn.
4. **“Halt 100% nghĩa là đã rollback trên máy người dùng.”** Không đúng: previous release được phục vụ cho người đủ điều kiện, không tự downgrade.
5. **“Crash rate chưa tới 1,09% nên chưa cần làm gì.”** Không đúng: đây là ngưỡng Play core vitals, không là ngưỡng duy nhất quyết định Halt.
6. **“Crash-free nghĩa là không mất ghi chú.”** Không đúng: overwrite/sync corruption có thể không crash.
7. **“Cứ tắt feature flag là an toàn cho cả offline users.”** Không đúng: client có thể không nhận flag và Worker đã gửi request.
8. **“WorkManager job success chứng minh note đã synced.”** Không đúng: phải có server ACK, owner/revision guard, Room state phù hợp.
9. **“Hotfix 306 chỉ cần test trên fresh install.”** Không đúng: cần các đường upgrade và dữ liệu từ 304/305.
10. **“Cứ nhìn dashboard xanh rồi Resume.”** Không đúng: cần data integrity, root-cause/mitigation, sample reliability và phê duyệt.

### 37.1. Điều quan trọng nhất khi hành động khẩn cấp

Đội phát hành không phải lựa chọn giữa **“chặn phân phối ngay”** và **“tiếp tục điều tra”**. Có thể làm cả hai song song:

- Release operator xác minh Halt đúng phiên bản.
- Android engineer phân tích stack/mapping và tái hiện lỗi.
- Backend team chặn thao tác ghi nguy hiểm, giữ idempotency.
- QA kiểm data preservation/upgrade/release-like build.
- Support truyền thông thận trọng cho người đã cài.
- Incident commander cập nhật mức độ, thời gian và bằng chứng.

## 38. Ghi nhớ và nguồn tham khảo

- **HOLD ≠ HALT.** Chỉ bỏ lịch tăng không ngăn cohort hiện tại nhận bản staged.
- **HALT ≠ UNINSTALL/DOWNGRADE.** Người đã cài vẫn có code lỗi; cần mitigation/hotfix.
- **Play hiện hỗ trợ Halt cả bản 100%** trong trường hợp đủ điều kiện, với previous release fallback cho người chưa dùng bản bị Halt; có giới hạn first release/policy/internal tracks.
- **Mất dữ liệu hoặc lộ thông tin là hard stop**, không đợi tỷ lệ crash vượt ngưỡng.
- **Tử số/mẫu số phải rõ.** Crash events khác affected users; Android vitals khác Crashlytics.
- **Nhìn theo version/device/flow.** Cohort RAM thấp có thể lỗi nặng dù aggregate ổn.
- **Room lưu local truth; WorkManager không đồng nghĩa ACK.** Giữ outbox và version guard khi pause.
- **Remote flag không tác động tức thì đến app offline.** Server safety boundaries rất quan trọng.
- **Hotfix cần binary/versionCode mới, kiểm đường nâng schema**, đồng thời giữ mapping và ký đúng.
- **Resume chỉ khi đã có evidence và phê duyệt**; không biến sample nhỏ thành kết luận “an toàn”.
- **Báo cáo trạng thái theo bằng chứng:** `HALT_REQUESTED` khác `HALTED_VERIFIED`; test chưa chạy là `NOT RUN`.

### 38.1. Tài liệu chính thức

- [Google Play Console Help — Release app updates with staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149): tỷ lệ rollout, Halt/Resume, giới hạn và behavior với người đã cài.
- [Google Play Console Help — Halting a fully rolled-out release](https://support.google.com/googleplay/android-developer/answer/16285429): Halt 100%, previous version fallback, limitations.
- [Google Play Console Help — Prepare and roll out a release](https://support.google.com/googleplay/android-developer/answer/9859348): quản lý release/tracks/permissions.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): core quality metrics, device-specific signals.
- [Android Developers — Crashes](https://developer.android.com/google/play/vitals/crash): user-perceived crash rate và bad behavior thresholds.
- [Android Developers — ANRs](https://developer.android.com/google/play/vitals/anr): user-perceived ANR rate, device thresholds.
- [Firebase — Release Monitoring dashboard](https://firebase.google.com/docs/release/release-monitoring): version uptake, crash-free users và issue detection.
- [Firebase — Crashlytics alerts](https://firebase.google.com/docs/crashlytics/alerts): new/regressed/velocity alerts.
- [Firebase — Configure Crashlytics alerts](https://firebase.google.com/docs/crashlytics/alerts-default): alert channels, velocity thresholds và SDK requirements.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room as source of truth và network synchronization.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): local persistence.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): nâng schema không mất dữ liệu.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền, constraints/retry.
- [Android Developers — Test Android apps](https://developer.android.com/training/testing): unit/instrumentation/UI tests.
- [Android Developers — R8 optimization troubleshooting](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization): mapping để đọc lỗi release.

### 38.2. Giới hạn dữ kiện và kiểm thử

Các số 304/305/306, 2.000 users, 34/8/12 crashes, thời điểm, thiết bị và app `com.example.notebook` là **fixture học tập**. Những trạng thái HALT, backend mitigation, build 306 và incident timeline trong bài là ví dụ, **không phải các hành động đã thực hiện hoặc test đã chạy trên Google Play**. Tài liệu Play/Firebase và giao diện có thể thay đổi theo thời gian; khi thao tác thật phải kiểm đúng version/track/permissions hiện tại. Bài chỉ hướng dẫn quy trình ứng cứu phát hành; không tự ý thay thế phê duyệt hoặc quản lý sự cố của tổ chức.
