# Thu thập phản hồi có thông tin tái hiện và giới hạn dữ liệu

Một người dùng **Study Notes** vừa cập nhật ứng dụng Android lên bản **1.4.1**, bấm **Lưu** khi không có mạng rồi viết đánh giá trên Google Play: *“Ghi chú của tôi không đồng bộ, ứng dụng làm mất dữ liệu!”*. Nhóm phát triển muốn xử lý thật nhanh, nhưng nội dung này **chưa đủ để tái hiện** và cũng **không cho phép** nhóm xin toàn bộ cơ sở dữ liệu Room, token đăng nhập hoặc ảnh chứa ghi chú riêng tư. Một báo cáo tốt phải giúp phân biệt **đã lưu cục bộ nhưng còn chờ đồng bộ** với **ghi chú thực sự bị mất**, xác định thiết bị/bản phát hành/điều kiện mạng, mô tả **bước làm – kết quả mong đợi – kết quả thực tế**, và chỉ thu phần chẩn đoán cần thiết với giới hạn rõ ràng.

Bài thuộc chương **Theo dõi sau phát hành** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Bối cảnh là ứng dụng viết bằng **Kotlin + Jetpack Compose**, tổ chức màn hình bằng **ViewModel/StateFlow**, đọc ghi chú từ **Room**, dùng **WorkManager** cho đồng bộ khi thiết bị mất mạng và được phát hành qua **Google Play**. Mục tiêu không phải thu “càng nhiều log càng tốt” mà là tạo được **vòng phản hồi → phân loại → tái hiện → sửa → xác minh → phản hồi người dùng** vừa hiệu quả vừa giảm thiểu rủi ro riêng tư.

**Nguyên tắc xuyên suốt:** Thu **đúng dữ kiện để tái hiện**, **ít nhất có thể**, **minh bạch với người gửi**, có quyền truy cập/retention/xóa rõ ràng; không suy một đánh giá 1 sao là crash, không suy `WorkInfo.SUCCEEDED` là server đã xác nhận R5, và không gán “đã đồng bộ” khi Room vẫn còn lệnh chưa được ACK.

Các tên miền `*.example`, ID, số liệu và thời điểm trong bài là **dữ kiện giả lập** để học; không phải endpoint, tài khoản hay báo cáo thực tế. Các hướng dẫn về Play Console được đối chiếu với trang chính thức tính tới **tháng 12/2026**; giao diện/chính sách có thể thay đổi theo thời điểm và loại tài khoản.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt **phản hồi sản phẩm**, **bug có thể tái hiện**, **đánh giá sao**, **crash/ANR tự động** và **sự cố an toàn dữ liệu**.
2. Thiết kế luồng báo lỗi trong Compose có các trường **bước tái hiện, expected/actual, thời điểm, app versionCode, Android API, tình trạng mạng**, để người dùng không phải viết một bài mô tả dài không cấu trúc.
3. Thu bối cảnh từ **ViewModel/Room/WorkManager** bằng **trạng thái và số lượng** thay vì tải toàn bộ nội dung ghi chú, bảng outbox, session hoặc token.
4. Chọn thông tin **bắt buộc, tùy chọn, không được thu**; xác định **giới hạn kích thước, mục đích, thời hạn lưu, phân quyền và cách xóa**.
5. Nhận biết rằng free-text, ảnh, video, screenshot, bugreport/Logcat và stack traces **đều có thể chứa dữ liệu nhạy cảm**, ngay cả khi app tự động che một số trường.
6. Lựa chọn kênh phù hợp: **Play public reviews**, **testing feedback**, **support form/in-app feedback**, **Android vitals**, **Crashlytics** hoặc backend operational metrics.
7. Phân biệt **In-App Review API** của Google Play với **luồng gửi báo lỗi riêng**; không dùng dialog đánh giá như form thu diagnostic và không giả định dialog luôn hiển thị.
8. Viết ví dụ Kotlin cho **feedback metadata DTO**, **snapshot chẩn đoán an toàn**, **Compose feedback form** và **gửi phản hồi khi offline** với consent phù hợp.
9. Thiết kế API nhận feedback có **validation, rate limit, authorization, access control, encryption, retention, deletion, deduplication** và chống lộ dữ liệu ở server/log.
10. Xây quy trình **triage**, gắn phiên bản/nhóm thiết bị, liên kết phản hồi với crash/ANR khi có bằng chứng và phân biệt **correlation ID** với thông tin định danh cá nhân.
11. Tái hiện một lỗi sync sau phát hành bằng fixture **note-17 v5, R5 PENDING**, giữ ranh giới **SavedLocal vs ServerAcknowledged**.
12. Viết kiểm thử **lọc metadata, quyền chọn gửi chẩn đoán, offline draft, retry không gửi trùng, không đính kèm note/token**.
13. Đo chất lượng phản hồi và xu hướng theo **app version, Android API, tỷ lệ báo có bước tái hiện, số issue xác nhận**, không diễn giải số review thành tỷ lệ crash.
14. Trả lời review/support một cách **không yêu cầu người dùng đăng PII lên Google Play** và không hứa hoàn tất khi chưa xác minh.
15. Giải bài thực hành gồm một bộ ticket sau release, phân loại mức ưu tiên, chọn dữ liệu cần hỏi thêm, xác định những trường không được gửi và đề xuất kế hoạch kiểm tra.

## 2. Case xuyên suốt: phản hồi “mất ghi chú” sau bản 1.4.1

Để có thể học và kiểm, **mọi dữ kiện dưới đây là giả lập**. Study Notes đã được phát hành qua Google Play với `applicationId=com.example.studynotes`. Hai bản tồn tại:

| Thuộc tính | Bản A (đối chứng) | Bản B (nghi có lỗi) |
| --- | --- | --- |
| `versionName` / `versionCode` | `1.4.0` / **140** | `1.4.1` / **141** |
| Build | `productionRelease` | `productionRelease` |
| Backend | `https://api.studynotes.example/` | Cùng production |
| Android | Có người dùng API 33–35 | Có người dùng API 33–35 |
| Hành vi chính | Room lưu cục bộ, WorkManager sync khi có mạng | Giữ cùng hợp đồng UX |
| Account test | `scope-A` và `scope-B` | Cùng fixture |
| Note test | `note-17` | Cùng fixture |
| Chính sách privacy | Không tự tải note contents/logcat | Không đổi |

### Timeline sự kiện của một người dùng giả lập

**Ngày 15/12/2026, múi giờ Asia/Ho_Chi_Minh (UTC+07:00):**

~~~text
09:00  scope-A mở note-17 khi thiết bị đã offline.
       Trong Room: localRevision=4, syncedLocalRevision=4.

09:02  User sửa note-17 rồi bấm Lưu.
       Room transaction commit:
         note.localRevision = 5
         note.syncedLocalRevision = 4
         outbox R5(accountScopeKey=scope-A,
                   targetLocalRevision=5,
                   state=PENDING)
       UI báo: "Đã lưu cục bộ · Chờ đồng bộ".

09:05  User đóng app, vẫn offline.
       WorkManager có constraint mạng nên chưa ACK.
       Dữ liệu local v5 vẫn phải đọc được.

09:12  User thấy có Wi-Fi; OS chưa chắc coi mạng
       đã VALIDATED hoặc cho Worker chạy ngay.
       R5 vẫn PENDING trong dữ kiện hiện có.

09:13  User viết Play review:
       "Ghi chú của tôi không đồng bộ, làm mất dữ liệu!"

09:15  Nhóm support nhìn thấy review.
       Chưa có bằng chứng Room data bị xóa.
       Chưa biết app versionCode của user,
       cờ mạng VALIDATED, foreground/background,
       phiên đăng nhập hoặc trạng thái Worker.
~~~

**Không được tự thêm một server ACK vào timeline.** Với dữ kiện đến 09:15, ghi chú **đã được lưu cục bộ v5**, trong khi đồng bộ **chưa được chứng minh hoàn tất**. Câu nói “mất dữ liệu” cần được điều tra tôn trọng trải nghiệm user, nhưng chưa thể kết luận có data loss. Cũng không được kết luận “mọi thứ bình thường” chỉ vì WorkManager có thể bị trì hoãn: nếu sau nhiều lần mạng đủ điều kiện lệnh vẫn không ACK, đây có thể là sự cố sync thật.

### Sơ đồ ba bề mặt quan sát

~~~mermaid
flowchart LR
    U["Người dùng: Play review / Feedback form"] --> T["Ticket triage"]
    V["Android vitals: crash/ANR + device/version cohorts"] --> T
    O["Bộ đo safe metadata: Room/outbox counts, Worker state"] --> T
    T --> D{"Có bước tái hiện và dữ liệu đủ?"}
    D -->|Chưa| Q["Hỏi ít thông tin nhất cần thêm"]
    D -->|Có| R["Tái hiện trên fixture, xét mức ưu tiên"]
    R --> F["Sửa + regression test"]
    F --> P["Phát hành có kiểm soát và xác nhận"]
    P --> C["Phản hồi người dùng, đóng ticket theo bằng chứng"]
~~~

Bề mặt quan sát khác nhau **không được trộn thẳng**: Play review có thể không đủ log; Android vitals là báo cáo tổng hợp/crash theo điều kiện thu thập; Room/outbox metadata chỉ có nếu ứng dụng **thực sự thiết kế** khả năng thu với thông báo/quyền thích hợp. Không được giả định Play review tự cung cấp `accountScopeKey` hoặc local revision.

## 3. Thế nào là phản hồi có thể tái hiện?

Một thông điệp “App chậm” hoặc “Không đồng bộ” có giá trị báo hiệu, nhưng để tái hiện cần ít nhất một **hành trình thao tác** và **kết quả quan sát**. Bản báo lỗi không nhất thiết có log kỹ thuật; mô tả đúng bối cảnh thường có ích hơn một file Logcat dài chứa nội dung riêng tư.

### Sáu thành phần của một báo cáo tốt

1. **Phiên bản**: app `versionName + versionCode + release channel`, Android API, phân nhóm thiết bị nếu được phép.
2. **Điều kiện trước khi lỗi xảy ra**: đang offline hay online, account đã đăng nhập (không cần email), note được tạo/chỉnh sửa trước khi mất mạng không.
3. **Bước tái hiện theo thứ tự**: mở màn nào → chạm gì → kết nối mạng thế nào → quay lại màn nào.
4. **Expected**: khi Lưu offline, note phải còn trong Room và UI báo đã lưu cục bộ; khi mạng đủ điều kiện và server ACK, trạng thái sync phải cập nhật.
5. **Actual**: màn/nhãn nào hiện, có crash hay không, có thể mở note local không; không tự khẳng định trạng thái server nếu không thấy.
6. **Thời điểm và tần suất**: xảy ra lúc nào (có múi giờ), một lần/hay lặp, bao nhiêu lần trên cùng phiên bản.

### Hai mẫu phản hồi

**Thiếu dữ kiện:**

> “App mất hết note. Sửa ngay!”

**Có thể tái hiện hơn, không cần nội dung ghi chú:**

> “Study Notes 1.4.1 (141), Android 14. Tôi tắt mạng, sửa một ghi chú có sẵn, bấm Lưu rồi thấy ‘Đã lưu cục bộ’. Đóng app, bật Wi-Fi và mở lại sau khoảng 10 phút; màn danh sách vẫn thấy ghi chú, nhưng trạng thái còn ‘Chờ đồng bộ’. Tôi mong ghi chú được đồng bộ khi đủ điều kiện. Xảy ra 2/3 lần; không có crash.”

Từ mẫu thứ hai, kỹ sư có thể tạo fixture/NetworkCapabilities test, kiểm UI state với WorkManager và server ACK. Nhưng **chưa đủ** để xác nhận “server không bao giờ nhận R5”: cần thêm trạng thái queue/retry, môi trường và server receipt ở hệ thống được phép. **Tuyệt đối không yêu cầu người dùng công khai note title/body, mật khẩu hay access token** để điều tra.

### Khi thiếu một bước không có nghĩa báo cáo vô giá trị

Người dùng gặp crash trước khi nhìn thấy màn, người khuyết tật gặp lỗi đọc màn hoặc lỗi rất hiếm có thể không cung cấp steps rõ. Nhóm vẫn nhận báo cáo, gắn **NEEDS_REPRO/NEEDS_CONTEXT** và tra vitals/test theo cohort. Không ép hoàn thành biểu mẫu dài mới cho gửi ý kiến; tối thiểu có **một mô tả ngắn** và thông báo về dữ liệu thu.

## 4. Kênh thu thập: review công khai khác support riêng tư

| Kênh | Phù hợp | Giới hạn và cách xử lý |
| --- | --- | --- |
| **Google Play public reviews** | Đánh giá trải nghiệm, vấn đề nổi bật, sentiment | Công khai; **không** xin email/note/token trong phản hồi public |
| **Play testing feedback** | Ý kiến trong closed/open tests khi được cung cấp | Tester feedback có thể không hiện công khai; xem riêng trong Play Console |
| **In-app “Gửi phản hồi”** | Form có bước tái hiện và safe metadata | Cần UI/privacy/consent, giới hạn kích thước và backend |
| **Support website/email** | Trao đổi riêng khi user tự chọn | Có thể chứa PII tự gõ; cần retention/access controls |
| **Android vitals** | Crash, ANR, startup/render issues trên thực tế | Không thay steps tái hiện, dữ liệu theo giới hạn thu thập của Play |
| **Crashlytics hoặc SDK tương tự** | Crash/non-fatal và key được allowlist | Không thêm raw note/title/token vào custom keys/logs; audit SDK Data safety |
| **Backend operational metrics** | HTTP status family, retry/ACK rate, request correlation | Không gán account/operation từ public review nếu chưa có bằng chứng |
| **Play In-App Review API** | Mời đánh giá trải nghiệm sau hành trình phù hợp | **Không phải bug-report form**, quota của Play, dialog không bảo đảm hiển thị |

Theo [Play Console Help về ratings/reviews](https://support.google.com/googleplay/android-developer/answer/138230), đường xem feedback có thể là **Ratings and reviews → Reviews**; phản hồi của tester có đường **Testing feedback**. Các tên menu có thể đổi. Việc **Reply to reviews** cần permission tương ứng; phản hồi developer trên review là **công khai**, khác hoàn toàn một support ticket có quyền xem hạn chế.

### Quy tắc với In-App Review API

[Google Play In-App Reviews API](https://developer.android.com/guide/playcore/in-app-review) cho phép hiện rating/review card theo chính sách Play. **Không** nên hỏi “Bạn thích app không?” để lọc người đánh giá tốt sang Play còn người không hài lòng sang form riêng; Play hướng dẫn không đặt câu hỏi trước hoặc trong review card kiểu rating-gating. Không dùng nút “Báo lỗi” để gọi `launchReviewFlow`: Play có quota không công khai và dialog có thể không xuất hiện, nên user mất đường phản hồi.

**Luồng hợp lý:** Menu **Trợ giúp → Gửi phản hồi** là form tự quản lý, luôn có thể gửi/giữ bản nháp; một thời điểm khác, sau khi user đã trải nghiệm đủ, ứng dụng có thể cân nhắc lời mời review tuân thủ Play UI và quota. Không đồng nhất hai luồng.

## 5. Cấu trúc tối thiểu của báo cáo tái hiện

Đề xuất nhóm field phục vụ **reproduce** mà không đòi dữ liệu nhạy cảm:

| Field | Ví dụ fixture | Thu thế nào? | Bắt buộc? |
| --- | --- | --- | --- |
| Loại vấn đề | `SYNC_PENDING` | User chọn | Có |
| Bước tái hiện | 4 bước cụ thể | User gõ/chọn, giới hạn độ dài | Khuyến nghị bắt buộc để triage, không chặn ý kiến khác |
| Expected | “Khi mạng ổn định, sync hoàn tất” | User mô tả/chọn | Có với report bug |
| Actual | “Còn Chờ đồng bộ sau 10 phút” | User mô tả/chọn | Có với report bug |
| App versionCode | `141` | `BuildConfig.VERSION_CODE` | Có, nếu attach metadata được thông báo |
| VersionName | `1.4.1` | `BuildConfig.VERSION_NAME` | Có |
| Android API | `34` | `Build.VERSION.SDK_INT` | Có, nếu attach metadata |
| Device cohort | `RAM-low / 60Hz` | Phân nhóm/selection, không cần device serial | Tùy chọn |
| Locale | `vi-VN` | Locale app; không phải địa chỉ | Tùy chọn |
| Network condition | `OFFLINE → WIFI` | Người dùng chọn/trạng thái phân loại | Có với bug sync |
| Issue time | `2026-12-15 09:13 +07:00` | User mô tả hoặc thời điểm gửi | Khuyến nghị |
| Tần suất | `2/3 lần` | Người dùng chọn | Tùy chọn |
| Screen/route | `notes_detail` | Enum cố định, không chứa note ID | Tùy chọn |
| Room/outbox safe state | `pendingCount=1`, `syncStatus=PENDING` | Chỉ qua safe diagnostics đã opt-in | **Tùy chọn và cần thông báo** |
| Screenshot | Không gửi mặc định | User chọn/preview/redact | **Không mặc định** |
| Raw logs/DB | Không có | **Không thu tự động** | **Không** |
| Contact address | Không bắt buộc | Người dùng tự nguyện nhập, mục đích follow-up | Tùy chọn |

**Tiêu chí “bắt buộc” là chính sách form minh họa**, không phải quy tắc của Android/Play Console. Nếu app muốn nhận ý kiến không có steps, cung cấp category **FEATURE_REQUEST/GENERAL_FEEDBACK** và cho gửi mô tả một câu. Đừng bắt người khiếm thị hoặc một người chỉ gặp crash khó tái hiện phải điền 10 ô mới được nhấn Gửi.

### Định danh tối thiểu

- **Feedback ID**: UUID ngẫu nhiên cho mỗi report, phục vụ support/dedup, không chứa email/ID note.
- **Session diagnostic ID**: UUID ngẫu nhiên tuổi ngắn, chỉ liên kết khi thực cần và có cơ sở xử lý dữ liệu.
- **Operation ID** (R5): có thể liên kết với server receipt **trong hệ thống truy cập hạn chế**. Không tự đính kèm R5 hoặc noteId của người dùng vào public review.
- **Account ID/email**: không đưa vào report public; nếu support cần xác minh tài khoản, thực hiện qua authenticated private channel và policy liên quan.
- **Hash của email/phone** không tự thành “ẩn danh”: hash ổn định có thể bị liên kết/tấn công từ điển. Tránh dùng làm “anonymized userId” nếu không đánh giá cụ thể.

## 6. Bảng phân loại dữ liệu: không thu, thu có giới hạn, xin riêng

| Nhóm | Ví dụ | Quyết định mặc định | Lý do |
| --- | --- | --- | --- |
| **Bối cảnh vô danh** | VersionCode, Android API, locale bucket, screen enum | Cho phép trong opt-in safe diagnostics | Hữu ích, cần thông báo/giới hạn |
| **Trạng thái kỹ thuật** | WorkManager `ENQUEUED`, `RUNNING`, retry bucket | Thu dạng enum/count khi user đồng ý | Phân biệt pending/failed |
| **Bucket thay vì giá trị** | “1–5 pending commands”, “error family 5xx” | Ưu tiên | Giảm độ phân giải/risks |
| **Nội dung note** | Title/body/attachment | **Không tự thu** | Có thể chứa bí mật cá nhân |
| **Room database** | File DB hoặc dump tables | **Không** | Có note, account, outbox payload |
| **Outbox payload** | JSON R5 với content/token | **Không** | Có thể tái phát lệnh hoặc lộ dữ liệu |
| **Auth/session** | Bearer token, refresh token, cookies | **Không** | Credential nguy hiểm |
| **Định danh phần cứng** | IMEI, advertising ID, serial, Android ID | **Không** cho bug form này | Không cần để reproduce |
| **Vị trí** | GPS/địa chỉ chính xác | **Không** | Không liên quan lỗi sync |
| **Ảnh screenshot** | Có thể hiện note, notifications | Chỉ user chủ động chọn/preview/redact | PII có thể nhìn thấy |
| **Logcat/bugreport** | Network headers, file paths, app-specific data | Không thu mặc định; quy trình riêng có review | Khó đảm bảo không có secret |
| **Tài liệu user upload** | Attachment, document | Chỉ khi cần và user chủ động chọn | Cần loại file, scan, kích thước, retention |
| **Email liên hệ** | User muốn nhận trả lời | Tự nguyện, kênh private, tách mục đích | Dữ liệu cá nhân có retention riêng |

**Tối thiểu hóa không chỉ là xóa field trên UI**: dữ liệu có thể rò trong HTTP body/query, exception messages, Crashlytics custom keys, WorkManager `Data`, backend access logs, analytics events, server debug logs, screenshot thumbnails và backups. Kiểm toàn bộ đường đi.

## 7. Dữ liệu người dùng tự gõ vẫn có thể chứa bí mật

Một form yêu cầu “Hãy mô tả lỗi” là **free-text**. Người dùng có thể vô tình viết mật khẩu, email, số điện thoại, nội dung note hoặc token vào ô. Do đó:

- Nêu rõ **“Không nhập mật khẩu, mã OTP, token hoặc nội dung ghi chú riêng tư”** ngay bên cạnh trường mô tả.
- Gắn **giới hạn độ dài**, ví dụ 2.000 ký tự cho mô tả và 20 bước ngắn, để không vô tình gửi cả file log.
- Cho người dùng **xem trước nội dung sẽ gửi**, sửa hoặc xóa.
- Không tự động chép note title/body vào ô chỉ vì user đang ở màn detail.
- Client có thể làm **redaction cơ bản** và backend có bộ lọc DLP, nhưng không hứa regex “loại bỏ 100% PII”.
- Nếu user đã gửi thông tin nhạy cảm, cần **quy trình xóa/sửa report, giới hạn người truy cập và phản hồi an toàn**; không repost lên issue tracker công khai.

### Screenshot có thể chứa nhiều hơn nội dung thấy rõ

Một ảnh có thể chứa **notification preview**, tên Wi-Fi, tên tài khoản, keyboard suggestion, nội dung note, ảnh đính kèm hoặc trạng thái login. Metadata ảnh có thể chứa thông tin không mong muốn. Nếu cho upload, dùng **Android Photo Picker/SAF** khi phù hợp, preview rõ ràng, cho phép user tự crop/redact và **không upload ngầm**. Không chụp màn hình tự động lúc crash rồi gửi về backend nếu chưa có thiết kế chính sách/consent.

**Tuyệt đối không coi một ảnh đã blur bằng client là chắc chắn không còn dữ liệu nhạy cảm**: blur có thể không che được bản thumbnail/cache, OCR hoặc text trên các vùng khác. Cần kiểm sau render và giới hạn retention; với dữ liệu cực nhạy cảm, tốt nhất **không nhận ảnh** nếu không thật sự cần.

## 8. Thiết kế hợp đồng feedback: dữ kiện có kiểu, phiên bản schema rõ

Một payload tự do với key `details` có thể đẩy cả note contents vào server, còn một payload chỉ có `error=true` thì quá nghèo để tái hiện. Kết hợp **structured fields giới hạn kiểu** và **free-text do user chủ động viết**, có schema version và thời điểm rõ ràng.

### Schema minh họa

~~~json
{
  "schemaVersion": 1,
  "reportId": "4c88ca4b-4b12-4f65-9874-f65d109c9621",
  "type": "BUG",
  "category": "SYNC_PENDING",
  "steps": [
    "Đăng nhập tài khoản thử nghiệm",
    "Tắt mạng, sửa ghi chú có sẵn rồi bấm Lưu",
    "Bật Wi-Fi, mở lại danh sách sau khoảng 10 phút"
  ],
  "expected": "Khi có mạng và đồng bộ thành công, app hiện đã đồng bộ",
  "actual": "Danh sách vẫn hiện chờ đồng bộ, đọc local vẫn được",
  "reportedFrequency": "SOMETIMES",
  "observedAt": "2026-12-15T09:13:00+07:00",
  "app": {
    "versionName": "1.4.1",
    "versionCode": 141,
    "buildType": "release",
    "channel": "google_play"
  },
  "deviceContext": {
    "androidApi": 34,
    "locale": "vi-VN",
    "networkTransition": "OFFLINE_TO_WIFI"
  },
  "optionalDiagnosticsIncluded": true,
  "safeDiagnostics": {
    "route": "notes_detail",
    "pendingCommandCountBucket": "1_TO_5",
    "lastSyncState": "WAITING_FOR_CONSTRAINTS",
    "lastSyncErrorFamily": "NONE"
  }
}
~~~

Toàn bộ object là **ví dụ được tạo bằng fixture**; `reportId` là UUID tùy ý, không phải report thực. Tài liệu hiện **không đính kèm email/account ID, note ID/title/content, payload R5, HTTP Authorization, request body, URL query hoặc fingerprint thiết bị**. `route` là enum như `notes_detail` chứ không phải đường dẫn `/note/17?token=...`. Trường `optionalDiagnosticsIncluded` phải khớp **đồng ý của người dùng tại thời điểm gửi**.

### Tách loại phản hồi

| Type | Ví dụ | Bắt buộc cần thêm |
| --- | --- | --- |
| `BUG` | “Tải ghi chú bị kẹt” | Steps + expected/actual nếu user biết |
| `FEATURE_REQUEST` | “Muốn khóa bằng sinh trắc học” | Use case và giá trị mong muốn, không cần crash logs |
| `USABILITY` | “Nút Lưu khó thấy trên màn nhỏ” | Thiết bị/form factor, bước UI |
| `ACCESSIBILITY` | “TalkBack không đọc trạng thái sync” | TalkBack/font scale/layout, ưu tiên phản hồi hữu dụng |
| `DATA_SAFETY` | “Ứng dụng gửi note sang sai account” | Triage ngay qua kênh riêng, không yêu cầu upload note |
| `GENERAL` | “Tôi thích màn danh sách” | Không ép user trả expected/actual |

Nếu người dùng chỉ muốn gửi ý kiến tích cực, không buộc họ kiểm tra WorkManager hay điền API level thủ công. **Metadata kỹ thuật là công cụ phục vụ chẩn đoán, không phải điều kiện để gửi cảm nhận.**

## 9. Kotlin: DTO giới hạn trường thay vì `Map<String, Any>` tự do

Ví dụ domain model dưới đây được thiết kế **không có thuộc tính note content/token/account email**. Trong project thật, sử dụng serialization library và DI đã có; code là mẫu định nghĩa hợp đồng, không gồm toàn bộ retrofit/backend.

~~~kotlin
package com.example.studynotes.feedback

enum class FeedbackType {
    BUG, FEATURE_REQUEST, USABILITY, ACCESSIBILITY,
    DATA_SAFETY, GENERAL
}

enum class FeedbackCategory {
    SYNC_PENDING, LOCAL_SAVE, NOTE_LIST,
    NOTE_DETAIL, LOGIN, PERFORMANCE, OTHER
}

enum class Frequency {
    ONCE, SOMETIMES, ALWAYS, UNKNOWN
}

enum class NetworkTransition {
    OFFLINE, WIFI, MOBILE, OFFLINE_TO_WIFI, UNKNOWN
}

enum class PendingBucket {
    ZERO, ONE_TO_FIVE, SIX_TO_TWENTY, OVER_TWENTY, UNKNOWN
}

enum class SafeWorkerState {
    NOT_SCHEDULED, ENQUEUED, RUNNING, WAITING_FOR_CONSTRAINTS,
    FINISHED, FAILED, UNKNOWN
}

enum class ErrorFamily {
    NONE, NETWORK_UNAVAILABLE, TIMEOUT, HTTP_4XX,
    HTTP_5XX, AUTH_REQUIRED, CONFLICT, UNKNOWN
}

data class SafeAppContext(
    val versionName: String,
    val versionCode: Long,
    val androidApi: Int,
    val localeTag: String,
    val screen: String,
    val releaseChannel: String
)

data class SafeSyncSnapshot(
    val pendingBucket: PendingBucket,
    val workerState: SafeWorkerState,
    val lastErrorFamily: ErrorFamily
)

data class FeedbackDraft(
    val type: FeedbackType,
    val category: FeedbackCategory,
    val steps: List<String>,
    val expected: String,
    val actual: String,
    val frequency: Frequency,
    val network: NetworkTransition
)

data class FeedbackEnvelope(
    val schemaVersion: Int,
    val reportId: String,
    val draft: FeedbackDraft,
    val app: SafeAppContext,
    // null nếu user không chọn gửi metadata bổ sung
    val diagnostics: SafeSyncSnapshot?
)
~~~

**Không tự chuyển toàn bộ object `Throwable`, `WorkInfo.outputData` hoặc Room Entity sang JSON** để làm `FeedbackEnvelope`. Object `Throwable.message`, SQL exception và HTTP error body có thể chứa query/path/payload. `WorkManager Data` có thể chứa tham số do chính app đưa vào. Chỉ dùng **mapping được allowlist** đến enum đã kiểm.

### Kiểm giới hạn free-text

~~~kotlin
private const val MAX_FIELD_CHARS = 2_000
private const val MAX_STEPS = 12

fun validateDraft(draft: FeedbackDraft): List<String> {
    val errors = mutableListOf<String>()
    if (draft.steps.size > MAX_STEPS) {
        errors += "Tối đa 12 bước tái hiện"
    }
    val texts = draft.steps + draft.expected + draft.actual
    if (texts.any { it.length > MAX_FIELD_CHARS }) {
        errors += "Mỗi trường tối đa 2000 ký tự"
    }
    if (
        draft.type == FeedbackType.BUG &&
        draft.actual.isBlank()
    ) {
        errors += "Hãy mô tả kết quả thực tế"
    }
    return errors
}
~~~

`validateDraft` là **kiểm cấu trúc/kích thước**, không phải thuật toán phát hiện mọi PII. Với data tự nhập, cung cấp preview và hướng dẫn bảo vệ quyền riêng tư; nếu phát hiện chuỗi có vẻ là token/mật khẩu, cân nhắc chặn gửi và yêu cầu sửa, nhưng không hứa một regex xử lý được mọi trường hợp. **Server cũng phải kiểm lại** vì client có thể bị thay đổi hoặc gọi API ngoài app.

### Độ dài tính thế nào?

Kotlin `String.length` đếm **UTF-16 code units**, không hoàn toàn tương đương số chữ người dùng thấy khi có emoji/combining characters. Đặt ngưỡng payload byte ở cả client/server và kiểm encoding JSON thực; UI nên hiển thị bộ đếm phù hợp UX. Không dùng `length < 2_000` rồi cho upload một attachment vài chục MB vì nó nằm ở field khác.

## 10. Chụp bối cảnh an toàn từ Android và domain state

Chỉ có một số metadata có thể đọc mà không cần truy vấn dữ liệu user. Đoạn sau minh họa thu **version**, **API**, **locale** và **route cố định**; không tự lấy số điện thoại, Advertising ID, serial hay GPS.

~~~kotlin
package com.example.studynotes.feedback

import android.os.Build
import com.example.studynotes.BuildConfig
import java.util.Locale

fun safeContext(
    route: String,
    appLocale: Locale
): SafeAppContext {
    val allowedRoutes = setOf(
        "notes_list", "notes_detail", "settings",
        "sign_in", "feedback", "unknown"
    )
    val safeRoute =
        if (route in allowedRoutes) route else "unknown"

    return SafeAppContext(
        versionName = BuildConfig.VERSION_NAME,
        versionCode = BuildConfig.VERSION_CODE.toLong(),
        androidApi = Build.VERSION.SDK_INT,
        localeTag = appLocale.toLanguageTag().take(20),
        screen = safeRoute,
        releaseChannel = "google_play"
    )
}
~~~

**Đây là app-module snippet**: `BuildConfig` đúng package/generated API phải khả dụng với AGP hiện hành, và `releaseChannel` được minh họa cố định cho bản phát qua Play. Một app phân phối thêm enterprise/sideload **không nên nói dối** tất cả là Google Play; lấy channel từ build/distribution config đã kiểm. Locale có thể cần lấy **app-specific locale** thay vì `Locale.getDefault()` khi user chọn ngôn ngữ khác hệ thống. Nếu không cần locale để reproduce, không thu.

### Domain snapshot thay vì dump Room

~~~kotlin
// Pseudocode domain types do app triển khai:
data class OutboxDiagnostics(
    val pendingCount: Int,
    val activeWorkerState: SafeWorkerState,
    val lastErrorFamily: ErrorFamily
)

fun OutboxDiagnostics.toSafeSnapshot(): SafeSyncSnapshot =
    SafeSyncSnapshot(
        pendingBucket = when {
            pendingCount == 0 -> PendingBucket.ZERO
            pendingCount in 1..5 -> PendingBucket.ONE_TO_FIVE
            pendingCount in 6..20 -> PendingBucket.SIX_TO_TWENTY
            pendingCount > 20 -> PendingBucket.OVER_TWENTY
            else -> PendingBucket.UNKNOWN
        },
        workerState = activeWorkerState,
        lastErrorFamily = lastErrorFamily
    )
~~~

**Phạm vi:** `pendingCount` phải chỉ đếm các commands thuộc **đúng environment và account scope hiện hành** qua DAO đã kiểm, không dùng SQL trả tất cả account rồi ghép vào diagnostics. Thậm chí count và locale có thể là dữ liệu nhạy cảm theo ngữ cảnh, nên bản chụp chỉ được thêm nếu **người dùng chủ động bật gửi chẩn đoán** và policy/retention thích hợp.

### Vì sao không thu nguyên `Build.MODEL` mặc định?

Tên model hữu ích để chẩn đoán, nhưng kết hợp với version, locale, thời điểm và các metadata khác có thể làm tăng khả năng nhận diện. Có thể thu **cohort thiết bị** (API, RAM tier, refresh bucket) ở mode tối thiểu và chỉ hỏi model cụ thể khi **thật cần để tái hiện** và user đồng ý. **Không cần IMEI, Android ID, Wi-Fi SSID hay MAC** cho câu hỏi sync pending thường gặp.

## 11. Compose: mẫu form chủ động và có bước xem trước

UI nên nằm ở **Help → Gửi phản hồi**, cho phép người dùng báo lỗi ngay khi **offline** bằng bản nháp, không phụ thuộc server đang truy cập được. Không tự chụp note content khi mở form từ màn detail.

### Mẫu màn nhập

~~~kotlin
package com.example.studynotes.feedback

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun FeedbackForm(
    onReview: (
        message: String,
        includeDiagnostics: Boolean
    ) -> Unit
) {
    var message by rememberSaveable {
        mutableStateOf("")
    }
    var includeDiagnostics by rememberSaveable {
        mutableStateOf(false)
    }

    Column(Modifier.padding(16.dp)) {
        Text("Điều gì đã xảy ra? Bạn đã thao tác thế nào?")
        OutlinedTextField(
            value = message,
            onValueChange = { next ->
                if (next.length <= 2_000) message = next
            },
            label = { Text("Bước làm và kết quả thực tế") },
            supportingText = {
                Text("Không nhập mật khẩu, OTP, token hoặc nội dung ghi chú riêng tư.")
            }
        )
        Row {
            Checkbox(
                checked = includeDiagnostics,
                onCheckedChange = { includeDiagnostics = it }
            )
            Text(
                "Gửi thêm phiên bản, Android API và trạng thái " +
                    "đồng bộ đã được giới hạn; không gửi ghi chú."
            )
        }
        Button(
            enabled = message.isNotBlank(),
            onClick = {
                // Chỉ sang màn REVIEW, chưa gửi network!
                onReview(message, includeDiagnostics)
            }
        ) {
            Text("Xem trước phản hồi")
        }
    }
}
~~~

Đây là mẫu UI tối giản; trong sản phẩm thật cần thêm lựa chọn **type/category**, expected/actual và steps, UI accessibility semantics, hỗ trợ TalkBack/font scale và xử lý dữ liệu sau rotate/process death. `rememberSaveable` hữu ích cho state UI ngắn, **không** phải lớp lưu draft bền vững qua uninstall hoặc process kill bất kỳ. Nếu cần offline draft bền vững, dùng Room/DataStore tùy độ nhạy và chính sách trong mục 12.

### Hai màn khác nhau là hai hành vi khác nhau

1. **Màn nhập**: người dùng gõ mô tả, chọn loại và checkbox metadata chẩn đoán **mặc định OFF**.
2. **Màn xem trước**: liệt kê rõ *text người dùng gõ*, *app version/API/network category nếu được chọn*, *không có note/đính kèm*. Có nút **Sửa**, **Xóa bản nháp**, **Gửi**.
3. **Màn trạng thái**: sau khi nhấn Gửi, app có thể báo **Đã lưu yêu cầu trên máy, chờ mạng** hoặc **Đã gửi cho bộ phận hỗ trợ** tùy ACK thật. Không gọi request đã queue là gửi thành công đến server.
4. **Màn quản lý gửi**: nếu retention policy hỗ trợ, cho user xóa draft/cancel pending; nếu đã tới server, hỗ trợ yêu cầu xóa từ backend theo chính sách.

**Không trộn checkbox gửi diagnostic với chấp thuận toàn bộ privacy policy**, và không giấu phần gửi tự động trong một điều khoản dài. Nếu luật/chính sách áp dụng yêu cầu lựa chọn khác, phải theo yêu cầu thực tế; checkbox trong bài là **thiết kế minh bạch theo mặc định**, không là kết luận pháp lý cho mọi jurisdiction.

## 12. Offline feedback: Room draft riêng và WorkManager gửi sau

Study Notes đang dùng WorkManager để gửi R5 notes. **Phản hồi support là một loại dữ liệu khác**, không được đẩy vào cùng note outbox rồi để server sync ghi chú nhận nhầm payload. Dùng **feedback queue riêng** có dedup ID và retention khác.

### Trạng thái gợi ý

~~~mermaid
stateDiagram-v2
    [*] --> EDITING
    EDITING --> READY_TO_SEND: User xem trước và xác nhận
    EDITING --> DELETED: User bỏ bản nháp
    READY_TO_SEND --> PENDING_NETWORK: Offline / enqueue
    READY_TO_SEND --> SENDING: Network đủ điều kiện
    PENDING_NETWORK --> SENDING: WorkManager chạy
    SENDING --> RECEIVED: Server xác nhận reportId
    SENDING --> RETRYABLE: Timeout / 5xx
    RETRYABLE --> PENDING_NETWORK: Backoff / constraint
    SENDING --> NEEDS_ACTION: 4xx do validation, auth, policy
    PENDING_NETWORK --> DELETED: Cancel/delete chưa gửi
    RETRYABLE --> DELETED: Cancel/delete chưa gửi
    RECEIVED --> [*]
    DELETED --> [*]
    NEEDS_ACTION --> EDITING: User sửa hoặc chọn bỏ
~~~

**Không gọi `SENDING` thành `RECEIVED` khi có request timeout.** Giống R5, phản hồi support có thể đã được server lưu nhưng ACK mất. Backend cần xử lý **idempotency bằng reportId**; nếu client retry, không tạo hai tickets. `WorkManager` cung cấp thực thi bền vững có retry, **không cung cấp exactly-once network effect**.

### Room Entity tách với outbox notes

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "feedback_drafts")
data class FeedbackDraftEntity(
    @PrimaryKey val reportId: String,
    val schemaVersion: Int,
    val draftJson: String,
    val optionalDiagnosticsJson: String?,
    val status: String,
    val createdAtEpochMs: Long,
    val expiresAtEpochMs: Long
)
~~~

**Đừng hiểu “Room private app storage” đồng nghĩa “database đã mã hóa”**. SQLite/Room thông thường **không tự mã hóa dữ liệu**. Vì `draftJson` chứa free-text, nó **vẫn có thể có PII do user nhập**, nên cân nhắc không lưu lâu, mã hóa tại rest nếu threat model yêu cầu, không backup tùy tiện, dùng TTL và xóa theo yêu cầu. Không ghi bất kỳ draft nào vào Crashlytics custom log/analytics.

### WorkManager chỉ nhận reportId, không nhận body

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun scheduleFeedbackSend(
    context: Context,
    reportId: String
) {
    val request = OneTimeWorkRequestBuilder<SubmitFeedbackWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setInputData(
            workDataOf("feedback_report_id" to reportId)
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "feedback_send_" + reportId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

`SubmitFeedbackWorker` là Worker của ứng dụng, **chưa được triển khai trong snippet này**. Worker thực cần:

- Lấy bản draft từ Room bằng `reportId` (sau khi user đã xác nhận gửi), kiểm trạng thái không phải `DELETED`.
- Đọc lại **lựa chọn diagnostics mà user đã chấp thuận**; nếu user rút chọn, **không** tự dùng snapshot cũ.
- Kiểm timeout/network constraints và dùng HTTPS, auth phù hợp (hoặc API anonymous được bảo vệ).
- Gửi request với **reportId ổn định**; 2xx/receipt xác định mới mark `RECEIVED`. HTTP 400 validation không retry vô hạn; 401/403 tùy auth policy; 429 theo retry/backoff có giới hạn; 5xx/timeout retry.
- Không in `draftJson`, full URL query hoặc response body vào Logcat/Crashlytics.
- Với user cancel/delete, yêu cầu backend xử lý nếu request đã in-flight/đã nhận; **`cancelUniqueWork` không bảo đảm thu hồi một request đã tới server**.

### Một race quan trọng

~~~text
10:00 User nhấn Gửi khi offline → reportId=F-100 PENDING.
10:05 User xóa report F-100 ở local.
10:06 Network trở lại, Worker cũ thức dậy.

Đúng:
  Worker tra lại DB, thấy report DELETED/absent → không gửi.
Nhưng nếu request đã gửi lúc 10:05:59:
  Server có thể đã nhận; cần đường xóa server-side.
Sai:
  Worker giữ bản JSON trong WorkData → gửi cả khi user xóa.
~~~

Chính vì vậy **WorkData chỉ chứa ID** và worker đọc state mới nhất trong DB. Tuy vậy app process/cancel và gửi HTTP vẫn có race; thiết kế API/tombstone/sync của deletion tương ứng chứ không cam kết “xóa local là xóa toàn bộ nơi khác”.

## 13. Server nhận phản hồi: giới hạn đầu vào, lưu giữ và khả năng xóa

Một ứng dụng client chỉ gửi metadata tối thiểu **chưa đủ** nếu backend tiếp tục ghi full request body vào reverse-proxy log, mở ticket công khai hoặc giữ dữ liệu vô thời hạn.

### Hợp đồng endpoint minh họa

~~~text
POST /v1/support/feedback
Content-Type: application/json
Idempotency-Key: <reportId ngẫu nhiên của report>

Allowed body:
  schemaVersion, reportId, type, category,
  steps[], expected, actual, frequency,
  appVersion/build/AndroidApi,
  optional safeDiagnostics theo consent.

Server:
  validate schema + size caps
  reject fields outside allowlist
  rate limit by appropriately scoped controls
  deduplicate by reportId (unique index)
  encrypt in transit, protect at rest per threat model
  redact sensitive request logs
  restrict ticket read access by role
  set retention/deletion policy
  return opaque receipt ID (không chứa PII)
~~~

**Đây là API contract giả lập**, không phải Google Play Feedback API chính thức. Nếu report IDs do client cấp, backend cần validate uniqueness/auth scope và ngăn người khác đoán/truy xuất ticket bằng một ID rò rỉ. Idempotency không được mở ra endpoint `GET /feedback/{reportId}` trả nội dung cho bất cứ ai chỉ biết report ID.

### Giới hạn tham khảo để nhóm tự quyết định

| Hạng mục | Chính sách ví dụ | Lý do |
| --- | --- | --- |
| Số bước | Tối đa 12 | Không nhận log dump dạng một list rất dài |
| Free-text mỗi trường | 2.000 UTF-16 units phía client, server có giới hạn byte | Giảm lưu nội dung quá rộng |
| JSON total | Ví dụ 16 KiB sau mã hóa UTF-8 | Giảm abuse và vô tình đính kèm secrets |
| Attachments | Không hỗ trợ trong bản đầu | Đủ reproduce bằng steps/metadata |
| Local draft | Ví dụ tối đa 7 ngày khi user chưa gửi | Không giữ PII ở máy quá lâu |
| Server raw feedback | Ví dụ xóa/ẩn danh sau 30 ngày khi xử lý xong | Giới hạn thời hạn truy cập |
| Aggregated issue tags | Ví dụ 90 ngày nếu không liên kết PII | Phục vụ trend |
| Support role | Chỉ support/triage được phép | Least privilege |
| User deletion | Có quy trình request/check/notify | Tuân thủ policy/law thực |

**Các con số 12/2.000/16KiB/7/30/90 đều là giả định của sản phẩm trong bài**, **không phải bắt buộc do Android/Google Play quy định**. Doanh nghiệp phải chọn retention/size theo dữ liệu, luật và mục đích; không hứa có thể “xóa khỏi mọi bản backup ngay lập tức” nếu kiến trúc chưa bảo đảm. Backup và export cũng phải có lifecycle deletion hợp lệ.

### Bảo vệ kênh hỗ trợ

- Dùng **HTTPS** và backend authentication/authorization phù hợp.
- Nếu cho feedback anonymous, chống spam/rate limiting mà không thu ID thiết bị cứng chỉ để rate limit.
- Không echo input chưa escape trong HTML issue dashboard (nguy cơ stored XSS).
- Không đính kèm file vô hạn kích thước; nếu mở attachment cần allowlist MIME, kiểm kích thước, anti-malware, download authorization, retention và sanitize metadata.
- Không đưa report nội dung vào bảng đo analytics với quyền xem rộng; tách aggregate counters khỏi free-text tickets.
- Với ticket có thể là **security/privacy incident**, route riêng đến người phụ trách phù hợp, tránh tự gửi raw report qua nhiều kênh không được phép.
- Có quy trình xử lý **data subject request** và điều chỉnh Data safety/privacy policy khi cách thu feedback/SDK thay đổi.

## 14. Đối chiếu Play reviews, Android vitals và Crashlytics: không trộn tỷ lệ

Một review “mất dữ liệu” là **tín hiệu trải nghiệm**, nhưng không phải bằng chứng Room xóa row. Ngược lại, Android vitals/Crashlytics có thể ghi nhận crash hoặc ANR mà người dùng không kịp viết review. Ba kênh cần được dùng **bổ sung** cho nhau.

### Google Play Console

Theo [Play Console — View and analyze ratings and reviews](https://support.google.com/googleplay/android-developer/answer/138230), có thể lọc reviews theo thời gian, ngôn ngữ, rating, app version và device **khi dữ liệu khả dụng**. Với testing feedback, phản hồi từ tester có khu vực riêng và không đồng nhất với review công khai. Cách dùng:

1. Lọc **versionCode/versionName tương ứng** nếu Console có trường đó; không quy mọi review trong ngày cho bản 141 nếu người dùng còn bản 140.
2. Tìm keyword liên quan `sync`, `offline`, `saved locally`, `mất ghi chú` và các ngôn ngữ app hỗ trợ; xem **ngữ cảnh**, không chỉ đếm từ.
3. Nhóm những review có **cùng biểu hiện** thành một candidate issue, giữ link/reference Play nội bộ theo quyền.
4. Không copy tên user, avatar, nội dung đầy đủ lên một dashboard công khai cho cả công ty.
5. Dùng **trả lời công khai** để xác nhận tiếp nhận vấn đề và mời gửi reproduction qua kênh riêng, không nói ra thông tin tài khoản.
6. Ghi **triage status** riêng, vì Play Console không phải bug tracker đầy đủ của đội.

### Android vitals

[Android vitals](https://developer.android.com/topic/performance/vitals) theo dõi những vấn đề thực tế như crash, **user-perceived ANR**, startup/rendering, pin và chỉ số khác theo dữ liệu được cung cấp. Hãy chọn **phân phối theo version/device/OS** khi có, để xác định ảnh hưởng của bản phát hành mới.

- Review có thể nói “đơ” dù không có ANR (ví dụ UI luôn loading).
- ANR có thể xảy ra không ai viết review; **user-perceived ANR rate** là một phép đo riêng, không phải % review một sao.
- Tăng crash sau build 141 là tín hiệu quan trọng cần điều tra, nhưng **không chứng minh** tất cả bug “note chưa sync” là crash.
- Vitals có các giới hạn về lấy mẫu, độ trễ, tính khả dụng; **không thể tự liên kết review của người X với crash của X** nếu không có thiết kế được phép.

### Crashlytics hoặc công cụ tương đương

Crashlytics có thể ghi stack traces và custom keys/logs. [Firebase hướng dẫn](https://firebase.google.com/docs/crashlytics/customize-crash-reports) lưu ý **không chứa thông tin bảo mật hoặc dữ liệu nhận dạng cá nhân** trong custom logs. Các key hữu ích **cần giới hạn cardinality**:

~~~text
safe keys:
  app_version_code = 141
  android_api = 34
  flow = note_sync
  sync_outcome = TIMEOUT
  local_save_outcome = COMMITTED
  work_state = ENQUEUED
  pending_bucket = 1_TO_5

DO NOT:
  note_title = "Kế hoạch khám bệnh..."
  note_body = ...
  auth_token = ...
  request_body = {"noteContent":"..."}
  full_endpoint = https://...?...token=...
  user_email = someone@real-provider.example
~~~

Không chèn exception message từ HTTP/SQL tùy ý vào `log()`: message đôi khi chứa URL/SQL bindings hoặc user content. Nếu dùng Crashlytics SDK, **chính sách tự động thu thập và khả năng opt-in** cần được kiểm theo SDK version/app policy, không suy checkbox của Feedback Form tự động kiểm soát mọi event SDK. Data safety/privacy phải phản ánh cả những con đường collection khác.

## 15. Làm phản hồi có thể truy vết mà không tạo hệ thống theo dõi cá nhân

**Correlation** là liên kết một sự kiện người dùng mô tả với một thời điểm/nhóm lỗi ở hệ thống. Không cần thu nhiều identifier nhất có thể.

### Ba loại ID với ba mức rủi ro

| ID | Công dụng | Giới hạn |
| --- | --- | --- |
| **Feedback reportId** | Phát ticket receipt, dedup request | UUID ngẫu nhiên; vẫn có thể liên kết ticket/private text, cần bảo vệ |
| **Request correlation ID** | Ghép một request lỗi với server logs | Opaque, thời hạn ngắn, đừng chứa email/account/noteId |
| **Outbox operationId R5** | Idempotency và kiểm server receipt | Thuộc lệnh ghi chú; chỉ truy xuất trong backend domain có quyền phù hợp |

**Không in operationId user lên public Play reply**. Nếu support đã được user xác thực qua kênh riêng và có ticket hợp lệ, có thể dùng một **lookup theo quyền** từ reportId đến backend correlation/receipt phù hợp — không cấp cho mọi QA quyền query raw note content.

### Tránh định danh gián tiếp quá mức

Một tổ hợp **exact timestamp + rare device model + locale + account cohort** có thể trở thành fingerprint dù từng trường có vẻ không nhạy cảm. Trong dashboard aggregate:

- Bucket thời điểm theo ngày/giờ khi không cần millisecond precision.
- Bucket Android API/refresh/RAM thay vì serial/IMEI.
- Không giữ IP address/host headers không cần trong ticket.
- Khi cần support một người cụ thể, chỉ liên kết identity qua **authenticated private workflow** có quyền và retention riêng.
- Tách **aggregate metrics** khỏi **raw free-text**, vì số lượng issue không cần chứa lời người dùng.

### Liên kết tới release

Gắn `versionCode=141` và phát hành theo production track để biết issue xuất hiện sau một rollout, nhưng **không quy lỗi cho commit mới chỉ vì thời gian trùng**. Kiểm reproducer trên bản 140 và 141 cùng fixture/thiết bị, để xác nhận regression. Tách build number/country/Android version nếu khi phát hành có nhiều cohorts.

## 16. Triage: mức ưu tiên dựa trên mức hại và bằng chứng

Một ticket có thể chưa tái hiện nhưng phải được ưu tiên cao nếu báo **rò dữ liệu tài khoản** hoặc **mất ghi chú không thể khôi phục**. Ngược lại, có nhiều review “chưa sync” khi offline có thể chỉ là kỳ vọng UX cần giải thích rõ — vẫn đáng cải tiến, nhưng không tự kết luận server mất dữ liệu.

### Đề xuất mức độ (chính sách nhóm giả lập)

| Mức | Biểu hiện | Phản ứng |
| --- | --- | --- |
| **S0 – Security/data loss nghiêm trọng** | Ghi chú account A hiển thị ở B; note local bị xóa không backup, token lộ | Hạn chế truy cập incident, đánh giá dừng rollout/mitigation ngay, không yêu cầu raw note qua review |
| **S1 – Core functionality hỏng diện rộng** | Save local không commit, crash khi mở danh sách trên bản mới, sync queue hỏng với phần lớn user | Ưu tiên cao, tái hiện theo cohort, cân nhắc pause rollout/hotfix |
| **S2 – Chức năng hỏng có workaround** | Worker retry bị kẹt trên một API/device, một số note sync chậm vượt kỳ vọng | Lấy steps + safe context, xác định pattern, fix theo sprint/rollout |
| **S3 – UX/copy/feature suggestion** | Trạng thái chờ sync khó hiểu, yêu cầu lọc ghi chú | Sửa copy hoặc lên kế hoạch, phản hồi người dùng |
| **NEEDS_CONTEXT** | “Không chạy” không có bước/phiên bản | Hỏi thông tin tối thiểu, không giả là “không lỗi” |

**S0/S1/S2/S3 là mã nội bộ do bài học tạo ra**, không phải severity chính thức của Google Play. Mức độ có thể được nâng/hạ khi tìm thấy bằng chứng, nhưng **đừng ép người dùng nộp logs/DB mới được xem ticket là cấp bách**.

### Bước triage cơ bản

~~~mermaid
flowchart TD
    A["Nhận review/ticket/crash signal"] --> B["Lọc secret/PII, bảo vệ kênh lưu"]
    B --> C{"Có dấu hiệu data leak/loss/security?"}
    C -->|Có| D["S0: escalation + incident protocol"]
    C -->|Không| E["Gắn type/category/version/Android/cohort"]
    E --> F{"Steps và expected/actual đủ?"}
    F -->|Không| G["Hỏi tối thiểu, giữ ticket NEEDS_CONTEXT"]
    F -->|Có| H["Tái hiện trên fixture không có dữ liệu thật"]
    H --> I{"Reproduce được?"}
    I -->|Có| J["Gắn regression test + root cause"]
    I -->|Chưa| K["Thử thiết bị/network/trace khác; không đóng vô căn cứ"]
    J --> L["Sửa, QA release, theo dõi rollout"]
    K --> L
    D --> L
~~~

### Trường triage nội bộ hữu ích

~~~text
ticket_id           = F-141-001 (giả lập)
source              = PLAY_REVIEW / IN_APP / TESTING
app_version_code    = 141
category            = SYNC_PENDING
impact              = S2 pending until more evidence
repro_status        = NOT_YET_REPRODUCED
steps_quality       = PARTIAL
privacy_status      = PASS / NEEDS_REDACTION
owner_team          = Android sync
linked_issue        = ISSUE-SYNC-141
next_action         = Ask about network transition and wait
contact_permission  = PRIVATE_CHANNEL_ONLY
raw_note_contents   = NOT_COLLECTED
~~~

Không gửi toàn bộ feedback raw text qua Slack/channel công khai chỉ để “bàn nhanh”. Khi cần escalation, chia sẻ **tóm tắt đã redact**, link ticket phân quyền và dấu hiệu kỹ thuật đủ để hành động.

## 17. Tái hiện đúng lỗi offline-sync: đừng nhầm chờ mạng với mất ghi chú

### Ba sự thật phải phân biệt

1. **Room local saved:** `note.localRevision=5` và note v5 đọc lại được sau process restart; R5 đã nằm trong outbox cùng transaction.
2. **Sync scheduling:** WorkManager có thể `ENQUEUED`, `RUNNING` hoặc `RETRY`; connected network constraint không bảo đảm backend đã reachable/đã ACK.
3. **Server acknowledgment:** Backend đã nhận lệnh R5 với operationId ổn định và commit/receipt; Room chỉ cập nhật `syncedLocalRevision=5` sau ACK hợp lệ.

Một người dùng nhìn `WorkManager` chạy chậm khi Wi-Fi bật có thể trải qua trải nghiệm khó chịu, nhưng vấn đề kỹ thuật khác hoàn toàn với Room xóa note. **Lý do cần feedback có bước tái hiện** là để xác định ranh giới bị phá.

### Timeline chi tiết để thử

~~~text
Fixture trước test:
  scope-A + scope-B đều có noteId "note-17".
  A.note-17 localRevision = syncedLocalRevision = 4.
  Network = OFFLINE.
  App version = 141 (test thêm bản 140 đối chứng).

Step 1:
  A sửa note-17 trong màn Compose, nhấn Save.
Expected:
  @Transaction commit note v5 + outbox R5 PENDING.
  UI "Đã lưu cục bộ, chờ đồng bộ".

Step 2:
  Force-stop/process death theo protocol đã định.
  Mở app lại, vẫn OFFLINE.
Expected:
  Room đọc note v5; outbox R5 vẫn PENDING.
  B.note-17 không bị thay đổi.

Step 3:
  Cho network CONNECTED; kiểm internet VALIDATED
  nếu backend cần access; Worker được phép chạy.
Expected:
  Worker gửi command R5 đúng account/env,
  hoặc nêu retry/wait reason có thể giải thích.

Step 4:
  Fake server nhận R5, commit note rồi trả ACK.
Expected:
  Room mark syncedLocalRevision=5 sau valid ACK,
  outbox không còn PENDING theo policy.

Step 5:
  Mô phỏng server commit nhưng response ACK mất.
Expected:
  Client retry cùng operationId R5 và payload bất biến,
  server idempotent chỉ apply một logical mutation.
  Client nhận receipt rồi mới mark synced.
~~~

**Không áp một deadline 10 phút tuyệt đối cho mọi WorkManager job**: JobScheduler/Doze, constraints, network validation, battery saver, retry backoff và lịch hệ thống có thể trì hoãn tác vụ; đó là lý do report cần **điều kiện mạng và thời gian quan sát**. Đồng thời, **không dùng đặc tính “best effort” để bỏ qua worker bị kẹt vô hạn** — cần thống kê pending age, error family và kiểm thử trên cohort ảnh hưởng.

### Kotlin: ánh xạ trạng thái UX trung thực

~~~kotlin
enum class LocalSaveState { UNSAVED, SAVED }
enum class ServerSyncState { PENDING, ACKED, NEEDS_AUTH, FAILED }

data class NoteSyncSummary(
    val localRevision: Long,
    val syncedLocalRevision: Long,
    val localSave: LocalSaveState,
    val server: ServerSyncState
)

fun syncStatusLabel(s: NoteSyncSummary): String = when {
    s.localSave == LocalSaveState.UNSAVED ->
        "Chưa lưu trên thiết bị"
    s.syncedLocalRevision >= s.localRevision &&
        s.server == ServerSyncState.ACKED ->
        "Đã đồng bộ"
    s.server == ServerSyncState.NEEDS_AUTH ->
        "Đã lưu cục bộ · Cần đăng nhập để đồng bộ"
    s.server == ServerSyncState.FAILED ->
        "Đã lưu cục bộ · Đồng bộ gặp lỗi"
    else ->
        "Đã lưu cục bộ · Chờ đồng bộ"
}
~~~

**Bất biến:** Nếu note v5 chưa ACK, không hiển thị `Đã đồng bộ` chỉ vì `WorkInfo.State.SUCCEEDED`. Nếu app quy ước Worker trả `Result.success()` **sau khi có server receipt và cập nhật Room**, trạng thái work có thể giúp giám sát, nhưng **nguồn đúng của UI vẫn là domain sync state** trong Room.

### Safe diagnostics nên trả lời được gì?

| Câu hỏi kỹ thuật | Safe metadata được phép với opt-in | Không cần |
| --- | --- | --- |
| Lỗi xuất hiện ở app mới? | `versionCode=141`, cohort API | Email user |
| Local Save thật sự xong? | `local_save=COMMITTED`/`PENDING` enum | Nội dung note v5 |
| Worker đã được enqueue? | State bucket, constraint reason | `WorkInfo.inputData` toàn bộ |
| Có timeout? | `errorFamily=TIMEOUT`, attempt bucket | Raw response/body/headers |
| Có pending dài? | `pendingAgeBucket=10_TO_30_MIN` | Timestamp chính xác của từng note |
| Auth cần làm mới? | `AUTH_REQUIRED` enum | Refresh token |
| Server commit? | Receipt lookup theo quyền/backend | Note JSON/raw account email |
| Account isolation? | Test fixture A/B, owner filter result | Database của user thật |

**Không thể kết luận “no data loss” chỉ nhờ một feedback envelope có `pendingCount=1`**. Cần tái hiện đọc note local và đối chiếu server receipt trong môi trường phù hợp; với dữ liệu cá nhân, chỉ xem nội dung khi có cơ sở quyền rõ ràng và quy trình bảo mật được phê duyệt, ưu tiên fixture tổng hợp.

## 18. Bộ kiểm thử để bảo đảm feedback collection không làm hỏng ứng dụng

### Nhóm unit tests

- `validateDraft`: actual rỗng khi BUG → trả thông báo; FEATURE_REQUEST không bị bắt expected/actual.
- Max 12 steps và max 2.000 ký tự/trường; server enforce byte caps riêng.
- `safeContext`: route lạ bị biến thành `unknown`; không chứa noteId/tokens/SSIDs.
- `OutboxDiagnostics.toSafeSnapshot`: pending count 0/1/6/21/negative vào bucket tương ứng.
- Optional diagnostics **false** → serialized envelope `diagnostics=null`, không chỉ ẩn checkbox UI.
- Preview hiển thị đủ fields; user hủy → không tạo HTTP request.

### Nhóm integration/workflow

| Test | Setup | Chứng minh |
| --- | --- | --- |
| F-I01 | User gửi khi offline | Tạo draft/queue, không gọi endpoint ngay |
| F-I02 | WorkData của worker | Chỉ reportId, không có raw free-text/note |
| F-I03 | User bỏ opt-in diagnostics | Worker gửi envelope không có diagnostics |
| F-I04 | User xóa draft trước khi Worker chạy | Worker đọc DB mới, không gửi |
| F-I05 | Server commit, ACK response mất | Retry cùng reportId, chỉ một ticket backend |
| F-I06 | HTTP 400 vì schema sai | Không retry vô tận, báo user sửa hoặc log safe error |
| F-I07 | HTTP 5xx rồi kết nối lại | Retry backoff có giới hạn, không duplicate |
| F-I08 | Backend chặn request quá kích thước | Không lưu raw request body trong logs |
| F-I09 | Khi user logout account A | Không gửi A-related diagnostic bằng credential của B |
| F-I10 | Room note sync đang R5 PENDING | Feedback queue không xóa/đánh dấu R5 ACK |
| F-I11 | Crash sau submit, trước receipt lưu local | Worker recover idempotently |
| F-I12 | User request deletion sau server RECEIVED | Backend dọn ticket theo policy/retention |
| F-I13 | Analytics/Crash SDK có thu riêng | Data safety/privacy/consent policy phản ánh đúng |
| F-I14 | TalkBack/font scale lớn | Form, checkbox và preview dùng được |
| F-I15 | Người dùng nhập token vào free-text | Chặn/cảnh báo với detector có giới hạn, cho sửa/xóa; không tin detector tuyệt đối |
| F-I16 | Screenshot chứa note thật | Không tự upload, preview và xác nhận/chặn theo policy |

### Tách test feedback với test đồng bộ ghi chú

Một bài test `SubmitFeedbackWorker` PASS không chứng minh `SyncNotesWorker` PASS. Hai loại worker có endpoint/auth/schema/retention riêng. Trong ca lỗi offline, nhóm cần **cả** F-I10 và kiểm functional note R5 từ mục 17, nếu không “sửa” support flow có thể vô tình làm WorkManager note queue bị hỏng.

## 19. Chỉ số chất lượng phản hồi sau phát hành

Thu ý kiến không chỉ để đếm sao. Đội nên theo dõi **feedback quality** và **issue resolution**, nhưng các metrics cũng cần có mẫu số/nguồn và giới hạn riêng tư.

| Metric | Định nghĩa hữu ích | Cảnh báo diễn giải |
| --- | --- | --- |
| **Actionable report rate** | Reports có category, steps/expected/actual đủ theo policy chia tổng bug reports nhận | Không xem user không viết steps là vô giá trị |
| **Reproduction success rate** | Số confirmed repro chia số ticket đã thử repro | Không chia tổng Play reviews nếu chưa thử |
| **Duplicate cluster rate** | Reports gộp issue đã biết chia tổng reports được triage | Tăng có thể do một lỗi phổ biến, không nhất thiết chất lượng form kém |
| **Time to first response** | Từ lúc nhận đến phản hồi đầu tiên hữu ích | Một auto-ack không phải sửa xong |
| **Time to verified fix** | Từ lần xác nhận issue đến khi test/fix/rollout có bằng chứng | Không chỉ ngày merge PR |
| **Privacy hygiene rate** | Tỷ lệ reports không chứa forbidden fields trong payload kiểm | Detector không đảm bảo không có PII trong free-text |
| **Feedback submit success** | Server receipt / user-initiated send attempts | Chú ý network offline và retries |
| **Sync pending age** | Bucket tuổi queue note outbox theo cohort | Domain metric riêng, không suy từ feedback queue |
| **Crash/ANR** | Android vitals/Crashlytics theo định nghĩa nguồn | Không tính bằng % review 1 sao |

### Một báo cáo số lượng nhỏ (giả lập)

~~~text
Trong ngày 15/12/2026, versionCode 141:
  20 bug reports (in-app + support + Play summarized)
  12 có steps + expected + actual phù hợp
   8 thiếu bối cảnh ít nhất một trường

Actionable = 12 / 20 = 60%

Đội thử reproduce 10 ticket đã triage:
  6 reproduced bằng fixture / device matched
  4 chưa reproduced

Reproduction success = 6 / 10 = 60%

2 tickets phát hiện free-text chứa dữ liệu cá nhân,
đã xử lý theo kênh privacy:
  Không được suy cả 18 tickets còn lại
  chắc chắn không có PII chỉ từ detector.
~~~

**Không cộng các nguồn không tương đương mà không dedup:** một người có thể viết Play review và gửi in-app ticket cho cùng sự cố. Nếu chỉ phân loại 20 raw messages, **actionable rate theo messages** khác **actionable rate theo unique issues/users**. Đừng gọi 20 báo cáo là “20 người ảnh hưởng” khi không có cách xác định hợp lệ.

### Chỉ dùng phân tích trend đúng mẫu

- So **versionCode 140 vs 141** theo khoảng thời gian, cohort device/API, release rollout exposure.
- Nếu 141 mới phát 10% người dùng, số feedback thô ít hơn 140 không có nghĩa ổn định hơn.
- Khi phân tích theo tỷ lệ active users phải có mẫu số tương thích từ nguồn tin cậy và quy định quyền riêng tư; không suy từ số review.
- Nếu báo lỗi tăng ở API 34/60Hz/RAM thấp, tái hiện trên cohort đó; không gộp mọi thiết bị rồi bỏ sót.
- Kết quả review language/sentiment có thể thiên lệch theo người sẵn sàng viết review; dùng kênh khác để xác nhận mức ảnh hưởng.

## 20. Giới hạn dữ liệu sau phát hành: hợp đồng với người dùng và quản trị

Mẫu feedback này là một **tính năng thu dữ liệu mới**. Nếu app chỉ có Room local và đồng bộ notes trước đây, việc thêm feedback text và optional diagnostics có thể thay đổi **Data safety disclosure và privacy policy**, kể cả khi nhóm cho rằng metadata “vô danh”. [Google Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) yêu cầu khai đúng dữ liệu thu/được chia sẻ bởi ứng dụng và SDK.

### Kiểm soát cần quyết định trước khi triển khai

1. **Purpose limitation:** chỉ dùng feedback để chẩn đoán, cải thiện app, liên hệ theo yêu cầu; không tái sử dụng raw feedback cho quảng cáo/AI training nếu chưa có cơ sở và disclosures tương ứng.
2. **Data minimization:** chỉ schema allowlist, no raw note, token, account dump hoặc whole-device log.
3. **Transparency:** cho user thấy loại diagnostics được gửi, kể cả app version/API/sync metadata; không chỉ nói “dữ liệu kỹ thuật”.
4. **User choice:** checkbox optional diagnostics default OFF, preview, hủy draft và xử lý deletion theo chính sách.
5. **Access controls:** support thấy nội dung đã được user gửi, engineering thấy case summary/safe metadata, security ticket được tách.
6. **Retention:** có TTL cho local drafts và tickets, xóa sau hạn, policy về backup và audit.
7. **Security:** TLS, authentication phù hợp, server validation/rate limit/DLP, không echo input trong lỗi.
8. **SDK disclosures:** Crashlytics/analytics có thể tự thu riêng; không suy consent của feedback = consent cho SDK. Kiểm cấu hình thu thập và quyền của user.
9. **Storage boundaries:** Room private storage không tự là encryption; mã hóa nếu threat model/pháp luật yêu cầu, bảo vệ backups.
10. **Cross-account:** logout/switch user không tự gửi report chứa dữ liệu account trước; tránh giữ contact data lâu hơn cần.
11. **Policy updates:** khi thêm screenshot, attachment hoặc full logs vào phiên bản sau, phải review lại Data safety/privacy trước release.
12. **Incident response:** khi nhận nhầm token/raw note, phân loại security incident, hạn chế/xóa ticket phù hợp, không chuyển tiếp qua kênh rộng.

### Quy trình hỏi người dùng thêm bối cảnh

Hỏi **đúng thông tin còn thiếu**, theo thứ tự ưu tiên:

~~~text
Ưu tiên 1: Người dùng còn nhìn thấy note trong app?
Ưu tiên 2: "Đã lưu cục bộ" hay "Đã đồng bộ" đang hiện?
Ưu tiên 3: App version / Android version (nếu chưa có).
Ưu tiên 4: Tắt/bật mạng lúc nào, đã đợi bao lâu?
Ưu tiên 5: Lỗi 1 lần hay nhiều lần?
Ưu tiên 6: Nếu cần, mời user bật safe diagnostics
           và xem trước trước khi gửi.
KHÔNG HỎI:
  mật khẩu, mã OTP, token,
  toàn bộ nội dung note, file database hoặc logcat dump.
~~~

Mức độ hỏi phải phù hợp mức độ nghiêm trọng: khi có báo cáo account B thấy note A, **ưu tiên ngăn rò dữ liệu và escalation**, không chờ user nộp lại video chứa nội dung của người khác.

## 21. Ma trận kiểm tra: đủ tái hiện nhưng không vượt ranh giới dữ liệu

Mỗi hàng là **một test/review criterion**, không mặc định cần một instrumented UI test riêng. Có thể dùng unit test cho validator/DTO, instrumentation cho Compose/Room/Worker, integration test cho backend, kiểm chính sách cho retention và manual Play Console check cho public reviews. Kỳ vọng áp dụng cho Study Notes fixture trong bài; nhóm thực phải xác minh data flows của release artifact.

| Mã | Tình huống | Kết quả đúng |
| --- | --- | --- |
| F01 | Review chỉ có “app không chạy” | Nhận, gắn NEEDS_CONTEXT, hỏi bước tối thiểu |
| F02 | Review có version 141 và bước cụ thể | Tạo ticket có khả năng reproduce |
| F03 | Bug report có steps nhưng thiếu actual | Hỏi actual, không đoán |
| F04 | “Mất ghi chú” nhưng Room v5 còn | Chưa kết luận mất dữ liệu, tách sync pending |
| F05 | Note v5 không thấy sau process restart | Nâng ưu tiên data loss, thử trên fixture |
| F06 | User mô tả “Wi-Fi có sóng” | Không suy có validated Internet |
| F07 | User thấy WorkManager ENQUEUED | Không suy server ACK |
| F08 | WorkManager Result.success nhưng Room rev chưa ACK | Xem domain state, không gán “Synced” |
| F09 | R5 server commit, response mất | Retry cùng operationId, idempotent server |
| F10 | R5 chưa gửi do constraint | Không gọi HTTP failure/đã gửi |
| F11 | User A logout, B login trước retry | Không gửi A command bằng B credential |
| F12 | Hai account có cùng noteId | Repository/DAO phải lọc scope |
| F13 | App versionName trùng nhưng versionCode khác | Lưu versionCode để phân biệt build |
| F14 | Người dùng không biết Android API | Thu từ API khi user chọn safe metadata |
| F15 | Device model không cần thiết | Ưu tiên API/cohort; không thu serial |
| F16 | Đính kèm IMEI/advertising ID | FAIL data minimization |
| F17 | Form tự đính kèm note title/body | FAIL; không tự trích dữ liệu |
| F18 | Form tự dump Room database | FAIL; xâm phạm dữ liệu |
| F19 | Form tự chụp Logcat | Không làm; rủi ro token/PII |
| F20 | Screenshot chứa email thật | Không tự upload, yêu cầu preview/redact |
| F21 | User tự nhập token vào free-text | Cảnh báo/chặn sửa, xử lý nếu đã gửi |
| F22 | Regex che được email nhưng còn số điện thoại | Không tuyên bố “đã sạch mọi PII” |
| F23 | Feedback gồm 200 trang log | Áp dụng giới hạn độ dài/size, không nhận |
| F24 | Free-text 1.999 UTF-16 units nhưng JSON >16KiB | Server cap byte vẫn phải kiểm |
| F25 | Optional diagnostics checkbox khởi đầu bật | Không phù hợp thiết kế opt-in trong bài |
| F26 | User tắt diagnostics, payload vẫn có snapshot | FAIL; serialize null |
| F27 | User chỉ gửi feature request | Không ép steps/expected/actual như BUG |
| F28 | Accessibility report không tái hiện do TalkBack | Ghi TalkBack/settings không cần data riêng tư |
| F29 | Người dùng chưa đăng nhập vẫn muốn báo UI lỗi | Cung cấp kênh phù hợp nếu policy cho phép |
| F30 | Chọn “Gửi” khi offline | Lưu pending/draft theo consent, không báo server received |
| F31 | Draft nằm trong `rememberSaveable` rồi app bị kill | Không bảo đảm lưu bền vững |
| F32 | Room feedback draft plaintext | Không gọi tự động là encrypted at rest |
| F33 | WorkData chứa draftJson | FAIL; chỉ chứa reportId |
| F34 | User xóa draft trước Worker chạy | Worker đọc DB mới, không gửi |
| F35 | Request đã tới server, user xóa local | Cần backend deletion workflow, cancel không thu hồi |
| F36 | HTTP timeout sau server đã lưu report | Retry cùng reportId, một server ticket |
| F37 | HTTP 400 malformed payload | Không retry vô tận |
| F38 | HTTP 429 quota/rate limited | Backoff/retry theo policy, tránh spam |
| F39 | HTTP 500 rồi mạng hồi | Retry có giới hạn, không tạo ticket duplicate |
| F40 | Backend nhận JSON có trường rawNoteBody ngoài allowlist | Reject field/mapping, không log raw |
| F41 | Backend log toàn bộ request body | FAIL privacy dù client ít fields |
| F42 | Ticket dashboard render free-text không escape | FAIL stored XSS |
| F43 | Support ticket public cho toàn tổ chức | FAIL least privilege |
| F44 | Retention raw report không xác định | FAIL data governance |
| F45 | User yêu cầu xóa ticket có PII | Có quy trình xóa/các ngoại lệ đúng policy |
| F46 | Local draft quá TTL nhưng vẫn tồn tại vô hạn | Cleanup đúng retention |
| F47 | Analytics copy free-text từ feedback | FAIL purpose limitation |
| F48 | Crashlytics custom key ghi note content | FAIL; chỉ safe enums |
| F49 | Throwable.message chứa HTTP body | Không chuyển nguyên vào Crashlytics |
| F50 | Crashlytics tự thu, form checkbox OFF | SDK policy/collection độc lập phải được kiểm |
| F51 | Team khai Data safety không đổi sau thêm feedback endpoint | Review lại declarations/privacy |
| F52 | Public Play reply yêu cầu người dùng đăng email/token | FAIL; mời kênh riêng |
| F53 | Developer reply công khai lộ tài khoản user | FAIL privacy |
| F54 | Review có 1 sao | Không tự gán crash/data loss |
| F55 | Review “ứng dụng đơ” nhưng vitals ANR không tăng | Điều tra loading/UI state; chưa loại bỏ bug |
| F56 | Vitals ANR tăng mà không có review | Điều tra bằng vitals/trace; không chờ review |
| F57 | Số review tăng khi rollout lớn hơn | Không tự suy quality giảm nếu không có mẫu số |
| F58 | 20 bug reports, 12 actionable | Actionable rate = 60% theo định nghĩa |
| F59 | 10 tickets thử reproduce, 6 thành công | Repro success = 60%, không chia 20 |
| F60 | Tính p95 crash bằng 1-star review rate | Sai định nghĩa/chỉ số |
| F61 | Public review app v140 bị gán lỗi v141 | Kiểm version thực/correlation |
| F62 | Report ID chứa account email | Không; UUID opaque |
| F63 | Hash email ổn định được gọi “vô danh tuyệt đối” | Sai; vẫn có khả năng liên kết |
| F64 | Telemetry lưu GPS của user để debug sync | Không liên quan, không thu |
| F65 | Error family TIMEOUT nhưng user bảo “mất note” | Tái hiện đúng, không ngầm bác bỏ trải nghiệm |
| F66 | Repro không được sau một lần test | Giữ NEEDS_REPRO, đổi cohort/fixture có kiểm |
| F67 | QA dùng note thật để tái hiện | Dùng synthetic fixture, không lấy user DB |
| F68 | Fix sync qua review nhưng chưa regression tests | Chưa đóng ticket chỉ vì code merge |
| F69 | Fix phát hành v142, review tự động biến mất? | Không; theo dõi và phản hồi bằng chứng |
| F70 | Dùng Play In-App Review API cho nút Gửi báo lỗi | Không phù hợp/quota; tạo feedback form riêng |
| F71 | Hỏi “thích app không?” để chỉ mời 5 sao | Không thực hiện rating-gating kiểu này |
| F72 | Hai reportId khác nhau cùng một issue | Group vào cluster, không xóa từng user feedback vô cớ |
| F73 | Hai lần HTTP retry cùng reportId | Backend idempotent không tạo 2 ticket |
| F74 | User chuyển sang account B, feedback draft A còn | Lọc scope/policy, không gửi A data với B credentials |
| F75 | Gửi screenshot chứa notification preview | Người dùng phải chọn/preview, quyền/retention phù hợp |
| F76 | App tự lấy Wi-Fi SSID để debug network | Không cần; dùng network category |
| F77 | VersionCode và release channel không đồng nhất | Chặn/đánh dấu invalid diagnostic |
| F78 | Safe metadata có exact noteId trong route | Fail allowlist route |
| F79 | User report tài khoản B nhìn thấy note A | Escalate S0, không chờ screenshot riêng tư |
| F80 | Team công bố "sửa xong" khi chưa đo sau rollout | Chỉ xác nhận khi fix được kiểm, phát hành và monitor |

### Phân nhóm bắt buộc trong bài

- **Tái hiện và correctness:** F01–F15, F65–F69, F79–F80.
- **Data minimization / consent:** F16–F29, F40–F53, F62–F64, F75–F78.
- **Offline feedback delivery:** F30–F39, F73–F74.
- **Monitoring và đánh giá:** F54–F61, F70–F72.

**80 case không đồng nghĩa 80 assertions cho một Compose UI test:** một form test không thể chứng minh server retention, Play review permission hoặc Data safety đã cập nhật. Chọn đơn vị kiểm đúng tầng và lưu bằng chứng: unit/instrumentation results, API contract, artifact/source review, policy audit và phản hồi support.

### Mười anti-pattern thường gặp

1. **Xin “gửi toàn bộ Logcat” ngay trong public review:** rủi ro secret/PII.
2. **Ghi raw note title/body vào Crashlytics custom keys:** dễ lộ nội dung người dùng.
3. **Không hỏi expected/actual:** vẫn chỉ có câu “không chạy” khó tái hiện.
4. **Chỉ dùng review sao để tính crash rate:** sai mẫu số và định nghĩa.
5. **Bật optional diagnostics mặc định, giấu trong privacy:** không minh bạch.
6. **Gửi free-text bằng WorkData:** dễ giữ payload sau khi user muốn xóa.
7. **Chỉ xóa local draft, coi server đã xóa:** sai trong race in-flight/received.
8. **Dùng screenshot tự động để lấy bằng chứng:** có thể chứa note/notification.
9. **Gộp Room notes outbox và feedback support queue:** dữ liệu khác mục đích và retention.
10. **Đóng issue vì “không reproduce trên flagship”** dù người dùng ở API thấp/RAM ít.

## 22. Bài thực hành: phân loại phản hồi sau bản 1.4.1

### Dữ kiện ca cơ sở

Study Notes đã phát hành bản **1.4.1/versionCode 141** đến **10% người dùng** qua Google Play, phần còn lại dùng **1.4.0/versionCode 140**. Đây là Android app Kotlin + Jetpack Compose + Room + WorkManager, cho phép lưu ghi chú local khi offline và gửi outbox khi có mạng.

| Thuộc tính | Giá trị fixture |
| --- | --- |
| App ID/variant | `com.example.studynotes` / `productionRelease` |
| Backend | `https://api.studynotes.example/` |
| Account | `scope-A`, `scope-B` là hai tài khoản tách biệt |
| Note mẫu | Cả A/B có `note-17` với nội dung **giả**, khác nhau |
| 09:00 | A.note-17 localRevision=4, syncedLocalRevision=4, offline |
| 09:02 | Room transaction commit A.note-17 v5 + outbox R5 PENDING; synced rev vẫn 4 |
| 09:05 | User đóng app, vẫn offline; v5 vẫn phải đọc local |
| 09:12 | User bật Wi-Fi, **chưa xác minh** network VALIDATED hoặc Worker chạy |
| 09:13 | Review “mất note/không sync” trên Play |
| Feedback form | Category/steps/expected/actual, optional diagnostics checkbox mặc định OFF |
| Feedback queue | Room riêng và WorkManager, WorkData chỉ reportId |
| Safe payload | Version/API/screen enum, network category, pending bucket/Worker enum **nếu opt-in** |
| Payload giới hạn | Tối đa 12 steps, 2.000 ký tự/trường, JSON server ≤16 KiB (**giả lập**) |
| Retention | Draft 7 ngày, ticket raw 30 ngày sau xử lý (**giả lập**) |
| Reviewer không có | DB user, raw note, token, backend receipt thực |
| Triage severity | S0/S1/S2/S3/NEEDS_CONTEXT theo mục 16 |

**Điều kiện:** Trong dữ kiện hiện tại, **không có server ACK cho R5**; không tự suy sync xong hoặc note mất. Mọi report ID, mốc giờ, domain và thống kê đều là **fixture**, không phải dữ liệu người dùng thật.

### Tám tín hiệu độc lập trong ngày 15/12/2026

| Ticket | Kênh, version | Nội dung và chẩn đoán an toàn | Bước tiếp theo |
| --- | --- | --- | --- |
| **F-101** | Play review, **version chưa rõ** | “Mất ghi chú, app hỏng!” 1 sao | Hỏi bối cảnh tối thiểu, không xin PII public |
| **F-102** | In-app, `141/API34` | Offline→Save→Wi-Fi sau 10 phút vẫn “Chờ đồng bộ”; opt-in ON, pending=1_TO_5, Work=ENQUEUED, error=NONE | Reproduce local vs server ACK |
| **F-103** | Support private, `141/API33` | Người A báo thấy nội dung ghi chú **của tài khoản B**, không gửi ảnh | **S0 security/data isolation** |
| **F-104** | Vitals/Crashlytics, `140/API35` | Crash khi mở detail, không có review | Điều tra bản 140, không gán 141 |
| **F-105** | In-app, `141/API34` | “Muốn sắp xếp note theo màu” | FEATURE_REQUEST, không ép steps |
| **F-106** | Support email, `141` | Screenshot có **email và nội dung note thật** | Privacy handling, hạn chế truy cập/xóa theo policy |
| **F-107** | Synthetic integration test, `141/API34` | Fake server commit R5 nhưng ACK mất; retry cùng R5, server mutation count=1, sau đó receipt | Đã chứng minh idempotency trong fixture, không phải ACK cho user |
| **F-108** | In-app, `141/API34` | “Cần đăng nhập để đồng bộ”; auth session hết hạn | Kiểm UI/cần user action, không xin token |

F-103 phải được **escalate ngay** dù chưa có steps/video. F-107 là kết quả integration test tổng hợp, **không** chứng minh F-101/F-102 đã được server ACK. F-104 thuộc **v140**, không mặc nhiên là regression của v141.

### Số liệu phân tích riêng, không gộp với tám ticket

~~~text
Trong một mẫu độc lập:
  20 bug reports (theo ticket ID).
  12 có category + steps + expected + actual đủ chuẩn.
   8 cần thêm context.
  10 tickets thực sự đã được thử tái hiện.
   6 reproduced, 4 chưa reproduced.

Một mẫu exposure khác, cùng cửa sổ thời gian:
  v140: 8 in-app bug submissions / 8.000 active devices.
  v141: 12 in-app bug submissions / 1.200 active devices.

Chưa có dữ liệu raw về crash/ANR, mẫu user mix hay
tỷ lệ usage feature để rút kết luận causal.
~~~

**Không cộng tám ticket minh họa thành 28 bug reports**: đây là ba bộ dữ kiện để học ba câu hỏi khác nhau. “Active devices” **không được tự đổi nhãn thành unique people** nếu nguồn metric không định nghĩa như vậy.

### Câu hỏi bài thực hành

1. Phân biệt review công khai Play, testing feedback, in-app form và Android vitals.
2. Chỉ ra **ba câu hỏi tối thiểu** cần hỏi F-101 để biết user đang nói note mất local hay sync chờ.
3. Viết câu trả lời Play review công khai cho F-101 không hỏi PII, không hứa đã fix.
4. Có thể kết luận note v5 mất tại 09:13 không? Có thể kết luận R5 đã ACK không?
5. F-102 cung cấp thông tin nào đủ giúp tái hiện mà không đính kèm note body?
6. F-102 `Work=ENQUEUED` có chứng minh mạng/server nhận R5 không? Vì sao?
7. Những điều kiện Android/Network có thể giải thích Wi-Fi bật nhưng Worker chưa chạy?
8. F-103 mức độ nào, cần xử lý khác phản hồi bình thường thế nào?
9. F-104 có là bằng chứng crash mới của build 141 không? Cần test gì?
10. F-105 có cần bắt buộc expected/actual và crash logs không?
11. F-106 có rủi ro gì **ngay cả khi bug không reproduce**, và cần làm gì?
12. F-107 chứng minh điều gì trong **fake server test**; không chứng minh điều gì về user?
13. F-108 có thể là một trạng thái cần login bình thường không? Phân biệt auth issue với data loss thế nào?
14. Hãy tạo **FeedbackEnvelope** tối thiểu cho F-102 có reportId ngẫu nhiên, versionCode 141/API34, steps/expected/actual và optional safe snapshot.
15. Trường nào **không được phép** tự thêm: noteId/title/body, R5 payload, token, email, IP, Wi-Fi SSID? Giải thích.
16. Khi opt-in diagnostics tắt, giá trị serialize của `diagnostics` nên là gì?
17. Cách phân biệt `reportId` với `operationId R5`; cái nào dùng để deduplicate support ticket?
18. Nếu user bấm gửi khi offline, UI hiển thị thông báo gì để không nói dối đã gửi server?
19. Nếu user xóa draft trước Worker chạy, worker phải kiểm trạng thái nào?
20. Nếu HTTP ACK cho feedback mất sau server commit, cần idempotency contract gì?
21. Khi user xóa ticket **sau** server nhận, `cancelUniqueWork` local có đủ không?
22. Tính **actionable report rate** trong bộ 20 reports.
23. Tính **reproduction success rate** trong bộ 10 đã thử.
24. Tính **in-app bug submissions trên 1.000 active devices** của v140/v141.
25. Có thể gọi hai tỷ lệ ở câu 24 là crash rates hoặc khẳng định lỗi 141 gây tăng đúng 10 lần không? Vì sao?
26. Android vitals, Crashlytics và Play reviews bổ sung nhau ở đâu? Cái nào thay thế được reproduction test?
27. Khi regex loại được một token trông giống JWT khỏi free-text, có bảo đảm sạch mọi PII không?
28. Viết ít nhất **năm kiểm thử** cho consent/preview/offline/cancel/dedup/privacy.
29. Nếu sau phát hành phát hiện v141 thật sự trộn note A/B, quyết định rollout/incident nên thế nào?
30. Viết kết luận **có điều kiện**: điều đã biết, chưa biết và hành động tiếp theo.

### Bảng phân loại tham khảo cho tám ticket

| Ticket | Type/category | Triage đầu | Không được làm |
| --- | --- | --- | --- |
| F-101 | BUG/?SYNC_PENDING | NEEDS_CONTEXT | Public reply lộ thông tin user |
| F-102 | BUG/SYNC_PENDING | S2/NEEDS_REPRO | Gán server ACK vì Worker ENQUEUED |
| F-103 | DATA_SAFETY/ACCOUNT_ISOLATION | **S0** | Xin ảnh nội dung của B |
| F-104 | CRASH/NOTE_DETAIL (v140) | Theo vitals/impact | Gán lỗi v141 mà không có chứng cứ |
| F-105 | FEATURE_REQUEST | S3 backlog | Bắt gửi logs/stacktrace |
| F-106 | PRIVACY_HANDLING | Escalation riêng | Forward ảnh qua nhóm rộng |
| F-107 | SYNTHETIC_INTEGRATION_RESULT | Test PASS trong fixture | Suy server đã ACK cho F-102 |
| F-108 | NEEDS_AUTH | S2/S3 tùy tác động | Xin refresh token/password |

## 23. Lời giải bài thực hành và các biến thể độc lập

### Giải thích ca cơ sở

**Câu 1–3 — kênh và trả lời công khai:** Review Google Play **công khai** và thường chỉ có cảm nhận/thiếu steps; testing feedback dùng trong test track, mức hiển thị khác; in-app form có thể hỏi steps/expected/actual và metadata được user chọn; Android vitals là tín hiệu crash/ANR/hiệu năng, không phải hội thoại support. Hỏi F-101 ít nhất: (1) **Có còn đọc được ghi chú local trên thiết bị không?** (2) **UI đang hiện Đã lưu cục bộ, Chờ đồng bộ hay Đã đồng bộ?** (3) **Vấn đề xảy ra sau khi tắt/bật mạng, ở bản app nào?** Mời gửi chi tiết qua form/kênh riêng, không yêu cầu email/ghi chú công khai.

Mẫu trả lời trên Play:

> “Cảm ơn bạn đã báo vấn đề đồng bộ ghi chú. Chúng tôi đang kiểm tra trạng thái lưu trên thiết bị và đồng bộ. Bạn có thể vào Trợ giúp → Gửi phản hồi để cung cấp các bước gặp lỗi và trạng thái hiển thị. Vui lòng không đăng mật khẩu hoặc nội dung ghi chú tại đây.”

Không nói “đã sửa xong” khi chưa có bản fix được kiểm, không phủ nhận cảm nhận user và không hứa “dữ liệu của bạn chắc chắn không mất” khi chưa có bằng chứng riêng về phiên của họ.

**Câu 4–7 — R5 và Wi-Fi:** Trong fixture tại 09:13, note A v5 **đã commit Room**, synced rev vẫn 4 và R5 **PENDING**. Không có bằng chứng ghi chú local mất hoặc server ACK. F-102 có versionCode 141, API34, steps/expected/actual, network transition và snapshot đã opt-in gồm pending bucket 1–5, Worker ENQUEUED, error family NONE. `ENQUEUED` không có nghĩa backend đã nhận lệnh; Wi-Fi bật không chắc Internet đã VALIDATED, còn Doze, battery saver, constraints, backoff, OS scheduling và endpoint reachability. Cần kiểm pending age/retry/auth/receipt theo nguồn tương ứng.

**Câu 8 — F-103:** Nghi account A thấy note của B là **S0 nghi rò dữ liệu/isolation**, escalation bảo mật và đội phụ trách ngay, đánh giá containment/pause rollout theo policy, tái hiện bằng fixture A/B cùng noteId. Không yêu cầu screenshot note B (dữ liệu của người khác) làm điều kiện triage; giữ evidence/ticket có quyền truy cập hạn chế.

**Câu 9 — F-104:** Crash có dấu **v140/API35**, không tự quy là regression của v141. Kiểm cluster/vitals theo app version/API và tái hiện v140/v141 với cùng fixture, thiết bị/sự kiện. Một vấn đề từ bản 140 vẫn cần fix nếu tác động đáng kể.

**Câu 10 — F-105:** Đây là **FEATURE_REQUEST**; hỏi bối cảnh sản phẩm, tần suất muốn sắp xếp theo màu. Không bắt cung cấp crash logs, network metadata hoặc expected/actual giống bug report.

**Câu 11 — F-106:** Screenshot có email/note thật tạo rủi ro privacy ngay cả khi không có bug. Giới hạn quyền xem, gỡ/xóa hoặc redact theo policy và đánh giá hậu quả nếu đã chia sẻ rộng; không forward qua chat công khai. Đề nghị user dùng synthetic fixture/steps thay cho ảnh khi có thể.

**Câu 12 — F-107:** Test fake server đã commit R5, response mất, client retry **cùng operationId và payload**, backend chỉ có **1 logical mutation**; receipt tới được client sau retry. Đây là **bằng chứng idempotency trong test**, không phải bằng chứng F-102 hay F-101 đã được ACK trong production.

**Câu 13 — F-108:** Session hết hạn có thể khiến sync cần user đăng nhập lại; UI/Room phải giữ note local và outbox đúng scope trong lúc `NEEDS_AUTH`. Nếu đăng nhập lại rồi Worker vẫn stuck, đó là bug cần tái hiện. Không xin refresh token/mật khẩu/OTP từ user.

**Câu 14 — FeedbackEnvelope mẫu an toàn:**

~~~json
{
  "schemaVersion": 1,
  "reportId": "f0542b29-ccf2-4f81-977a-4aa4d7f6e6aa",
  "draft": {
    "type": "BUG",
    "category": "SYNC_PENDING",
    "steps": [
      "Tắt mạng, sửa ghi chú giả rồi nhấn Lưu",
      "Bật Wi-Fi, chờ khoảng 10 phút",
      "Mở lại app để kiểm trạng thái"
    ],
    "expected": "Khi server ACK, trạng thái trở thành Đã đồng bộ",
    "actual": "Vẫn hiện Chờ đồng bộ, ghi chú local còn",
    "frequency": "SOMETIMES",
    "network": "OFFLINE_TO_WIFI"
  },
  "app": {
    "versionName": "1.4.1",
    "versionCode": 141,
    "androidApi": 34,
    "screen": "notes_detail",
    "releaseChannel": "google_play"
  },
  "diagnostics": {
    "pendingBucket": "ONE_TO_FIVE",
    "workerState": "ENQUEUED",
    "lastErrorFamily": "NONE"
  }
}
~~~

Trong ví dụ, user giả lập đã **chọn gửi diagnostics**; payload không có note ID/title/body, email, token, Wi-Fi SSID hay URL với query. Triển khai thật phải cho user preview và server validate allowlist.

**Câu 15–17 — dữ liệu và định danh:** Không tự gửi note/user content, R5 raw JSON, bearer token, email, IMEI, SSID, GPS, raw DB/Logcat. `reportId` là UUID ngẫu nhiên định danh report để backend **deduplicate ticket**; R5 operationId chỉ dùng cho **idempotency của lệnh ghi chú**, không đưa vào public review. Khi checkbox OFF thì `diagnostics=null` (hoặc không có field theo API), không giữ snapshot ẩn trong JSON.

**Câu 18–21 — offline draft, deletion, retry:** User bấm Gửi offline thì UI nói **“Đã lưu yêu cầu trên thiết bị; sẽ gửi khi có mạng”**, không nói server đã nhận. Worker chỉ giữ reportId trong WorkData, đọc lại Room khi chạy; draft DELETED/absent không gửi. Backend có unique `reportId` và receipt ổn định để retry sau ACK mất mà **không tạo hai tickets**. Nếu request đã tới server trước khi user xóa/cancel, `cancelUniqueWork` **không** xóa server copy; cần server-side deletion workflow/retention.

**Câu 22–23 — phép tính:**

~~~text
Actionable = 12 / 20 * 100 = 60%
  mẫu số = 20 bug reports nhận trong sample.

Reproduction success = 6 / 10 * 100 = 60%
  mẫu số = 10 tickets thực sự đã thử reproduce.
~~~

Không được gọi `6/20=30%` là reproduction success theo định nghĩa này vì 10 reports còn lại chưa thử; không được coi 20 tickets là 20 người riêng biệt nếu không có nguồn xác nhận.

**Câu 24–25 — cùng thời gian, khác exposure:**

~~~text
v140: 8 / 8.000 * 1.000 = 1 in-app bug submission
      trên 1.000 active devices.

v141: 12 / 1.200 * 1.000 = 10 submissions
      trên 1.000 active devices.
~~~

Chênh **10 lần trong sample giả lập**, **không phải crash rate và chưa chứng minh quan hệ nhân quả**. Có thể có selection/rollout bias, thay đổi cách mời feedback, OS/device mix khác, số lượt dùng tính năng sync khác, duplicate tickets, sample nhỏ hoặc lỗi đo. Cần reproduction/vitals/backend metrics, không chỉ tỷ lệ phản hồi.

**Câu 26 — kênh bổ trợ:** Android vitals đo crash/ANR/quality signals theo nguồn Play, Crashlytics cho stacktrace và safe custom keys nếu SDK cấu hình phù hợp; review cho cảm nhận user, đôi khi có steps. Không kênh nào tự thay **reproduction test** với bản build/fixture/device đúng.

**Câu 27 — regex redaction:** Không. Regex không bảo đảm loại mọi PII/token, đặc biệt free-text tùy ý, attachment, stacktrace hay nội dung tiếng Việt/Unicode. Ưu tiên hạn chế loại dữ liệu từ thiết kế, cảnh báo/preview và quản trị server; nếu data nhạy cảm lọt qua, xử lý incident.

**Câu 28 — bộ kiểm thử:** (1) checkbox OFF → JSON diagnostics null; (2) ON → preview đúng safe fields; (3) offline send → queue trong Room, WorkData chỉ reportId; (4) delete trước Worker → không gửi; (5) server commit ACK mất → retry cùng ID, một ticket; (6) HTTP 400 không retry vô tận; (7) switch account không gửi data A bằng B credential; (8) screenshot/text có secret → cảnh báo/không auto-upload; (9) TalkBack hoạt động; (10) policy retention/deletion tests.

**Câu 29 — sự cố A/B:** Khi **xác nhận v141 trộn note A/B**, escalate S0, đánh giá dừng rollout/ngăn rò dữ liệu theo incident policy, phối hợp bảo mật, kiểm DAO/Repository/Worker và server authorization bằng fixture tổng hợp, thêm regression tests, hotfix và theo dõi. Không xin người dùng đưa nội dung note của account B vào public ticket.

**Câu 30 — kết luận mẫu:**

> “Bản 141 có phản hồi về đồng bộ ghi chú sau khi offline. Tại 09:13, dữ kiện ca mẫu chỉ chứng minh local note-17 v5 đã được lưu; **chưa có ACK**, nên không kết luận note bị mất hoặc đã lên server. Cần steps/network condition và safe diagnostics nếu người dùng đồng ý để tái hiện trên API34, kiểm WorkManager/receipt và đối chứng v140. F-103 là dấu hiệu account isolation nghiêm trọng, phải xử lý riêng ngay. Tỷ lệ báo lỗi tăng trong một sample chưa phải crash rate hay bằng chứng nguyên nhân. Chỉ xác nhận đã sửa khi có fix, regression tests và theo dõi sau phát hành.”

### Biến thể độc lập với đáp án

**Biến thể A — Room thật sự mất row sau update:** Thay dữ kiện 09:05: sau nâng app, note A v5 biến mất và migration đã dùng destructive reset. **Đáp án:** Đây là nghi vấn local data loss thực, ưu tiên S0/S1 tùy ảnh hưởng, điều tra migration từ DB cũ có fixture/outbox R5, không đổ cho WorkManager delayed; không lấy database người dùng thật làm dữ liệu thử mặc định.

**Biến thể B — mạng chưa đủ điều kiện:** Bật Wi-Fi nhưng network captive portal/unvalidated, Worker vẫn ENQUEUED. **Đáp án:** Local Save thành công; không có bằng chứng server sync fail. Diễn giải trạng thái chờ mạng và theo dõi khi validated; không gán ACK giả, cũng không bỏ qua nếu kẹt nhiều lần.

**Biến thể C — Worker báo thành công quá sớm:** Worker trả `Result.success()` ngay sau khi gửi request, tự tăng `syncedLocalRevision=5` trước receipt. **Đáp án:** Lỗi correctness; cần receipt hợp lệ từ server trước khi mark synced trong Room. Sửa worker/retry state và thêm integration test mất ACK.

**Biến thể D — opt-in OFF nhưng JSON vẫn có snapshot:** User tắt diagnostics nhưng backend nhận pendingBucket/workerState. **Đáp án:** FAIL transparency/consent contract, serializer phải null/omit diagnostics; kiểm data đã gửi và khắc phục theo policy.

**Biến thể E — QA yêu cầu gửi Logcat có Bearer token:** **Đáp án:** Không yêu cầu log thô. Chọn structured safe metrics; nếu token đã gửi, xử lý như credential exposure, hạn chế/xóa artifact và revoke/rotate khi cần.

**Biến thể F — user xóa draft ngay khi Worker bắt đầu HTTP:** **Đáp án:** Kiểm DB state trước send, nhưng còn race in-flight; nếu backend đã nhận, có server-side deletion workflow. `cancelUniqueWork` không tự thu hồi request trên mạng.

**Biến thể G — review ngày hôm nay thuộc v140:** Analyst gán cho v141 vì bản mới đang rollout. **Đáp án:** Gắn version theo bằng chứng hoặc unknown, không suy từ ngày review; dùng test v140/v141 để phân biệt.

**Biến thể H — crash xảy ra trước khi có steps:** Vitals cho crash cluster v141/API33, user không nhớ thao tác. **Đáp án:** Nhận ticket, dùng trace/cohort và synthetic cold-launch repro; không bắt user đưa logs hay steps trước khi điều tra.

**Biến thể I — backend tạo hai rows khi HTTP ACK mất:** Client retry đúng reportId nhưng backend thiếu unique check. **Đáp án:** Thêm unique/idempotency theo reportId, kiểm concurrent requests và receipt stability. WorkManager retry không bảo đảm đúng một ticket.

**Biến thể J — màn đang có ghi chú y tế nhạy cảm:** App định tự chụp screenshot cho feedback. **Đáp án:** Không tự chụp/đính kèm; dùng enum/steps và cho người dùng tự chọn/preview/crop khi thật cần, hoặc không nhận ảnh theo threat model.

**Biến thể K — cùng bug gửi hai kênh:** Một user viết Play review và gửi support report nhưng nhóm đếm thành hai người ảnh hưởng. **Đáp án:** Tách raw messages, tickets, unique issues và unique affected devices; không dựng hệ thống identity tracking từ public nickname để dedup.

**Biến thể L — thêm Crashlytics ở v142:** SDK truyền diagnostics nhưng privacy/Data safety vẫn y hệt v141. **Đáp án:** Audit SDK custom keys/network/default collection, cập nhật policy/declarations và user controls trước phát hành; không coi SDK bên thứ ba “không tính”.

## 24. Checklist vận hành, mẫu ticket và nguồn tham khảo

### Checklist trước khi bật “Gửi phản hồi” trong production

| Nhóm | Câu hỏi phải xác minh | PASS khi |
| --- | --- | --- |
| **Mục đích** | Phản hồi dùng cho bug/UX/support rõ ràng? | Purpose được thông báo và giới hạn |
| **Kênh công khai** | Reply Google Play có xin PII không? | Không; chỉ mời kênh riêng |
| **Kênh trong app** | Có Help → Feedback dễ tìm? | Có, không phụ thuộc review card |
| **Form** | Có steps, expected, actual, frequency cho BUG? | Có nhưng không ép feature request |
| **Feedback type** | Category khác crash/sync/data safety? | Có taxonomy và route |
| **Version** | Có versionCode/release channel không? | Có khi cần và được thông báo |
| **Thiết bị** | Chỉ thu Android API/cohort cần thiết? | Không IMEI/Android ID/SSID/GPS |
| **Network context** | Có OFFLINE→WIFI/validated condition khi cần? | Enum/bucket, không full Wi-Fi metadata |
| **Domain state** | Có phân biệt SavedLocal vs ACK? | UI/diagnostics đúng |
| **Scope** | Counts chỉ thuộc account/env hiện hành? | Có, không trộn A/B |
| **Nội dung ghi chú** | Form có tự lấy note title/body không? | **Không** |
| **Outbox** | Có upload R5 raw payload/Room dump không? | **Không** |
| **Credentials** | Có log token/cookie/password/OTP không? | **Không** |
| **Free-text** | Có giới hạn và cảnh báo privacy? | Có; không tin redaction tuyệt đối |
| **Ảnh/đính kèm** | User có chủ động chọn, preview, sửa/xóa? | Có hoặc không hỗ trợ attachments |
| **Consent** | Optional diagnostics mặc định OFF? | Có, chi tiết data hiển thị trước gửi |
| **Serialization** | User OFF → `diagnostics=null`? | Test request body đã xác nhận |
| **Draft local** | Dữ liệu được quản lý đúng retention/backup? | Có, không tự coi Room là mã hóa |
| **Offline UX** | User offline vẫn gửi/giữ bản nháp được? | Pending local được phân biệt server received |
| **Worker payload** | WorkData chỉ có reportId? | Có, không raw text/PII |
| **Retry** | Cùng reportId khi ACK mất? | Server idempotency/receipt |
| **Delete pending** | Worker đọc state mới trước send? | Có; race server được xử lý riêng |
| **Backend validation** | Có schema/size caps/allowlist/rate limit? | Có |
| **Retention** | Có TTL, quyền xem và deletion? | Có; policy được công bố |
| **Security** | HTTPS, không echo PII/log request body? | Có, issue dashboard chống XSS |
| **Crash/SDK** | Custom keys/logs chỉ dữ kiện an toàn? | Có, SDK collection disclosure đúng |
| **Play reviews** | Có người chịu trách nhiệm phản hồi công khai? | Có permission và reply template an toàn |
| **Android vitals** | Có theo dõi crash/ANR theo version/cohort? | Có, không nhầm review rate |
| **Triage** | S0 data leak/loss được escalate ngay? | Có procedure và owner |
| **Reproduction** | Có fixture A/B và offline R5 mất ACK? | Có test dữ liệu giả |
| **Data safety** | Đã cập nhật khi thêm feedback endpoint/SDK? | Phản ánh behavior thực |
| **Analytics** | Free-text không bị phát tán như event property? | Có separation/least privilege |
| **Quality metrics** | Actionable/repro rates có mẫu số cụ thể? | Có, không dùng để suy crash |
| **Release follow-up** | Có fix, tests, rollout monitoring và phản hồi? | Có bằng chứng trước khi đóng |

### Mẫu ticket đã loại dữ liệu không cần thiết

~~~text
TICKET: F-141-001 (fixture)
Source: in-app feedback
Status: NEEDS_REPRO
Severity: S2 pending verification
Category: SYNC_PENDING

Application:
  Study Notes 1.4.1 / versionCode 141
  Channel: Google Play / productionRelease
  Android: API 34
  Locale: vi-VN (tùy chọn đã thông báo)

Steps:
  1. Đăng nhập tài khoản thử nghiệm A.
  2. Tắt mạng, sửa một ghi chú, bấm Lưu.
  3. Thấy "Đã lưu cục bộ".
  4. Bật Wi-Fi, chờ 10 phút, mở danh sách.

Expected:
  Sau khi có ACK hợp lệ, thấy "Đã đồng bộ".

Actual:
  Vẫn thấy "Chờ đồng bộ".
  Không thấy crash; ghi chú local vẫn mở được.

Optional safe diagnostics (user opted in):
  pending bucket: ONE_TO_FIVE
  worker state: ENQUEUED
  last error family: NONE

Not collected:
  note title/body, raw Room/outbox, tokens,
  email, precise location, raw Logcat, screenshot.

Repro plan:
  Same fixture on v140 and v141; offline→online,
  inspect worker constraints, backend receipt and UI state.

Next action:
  Validate network transition and safe Worker state.
  Escalate separately if evidence of actual data loss.

Contact:
  Only via approved private support channel.
Retention:
  According to active feedback/privacy policy.
~~~

**Điều “không thu” là điều cần kiểm trên payload/network/log thực tế**, không phải câu thần chú: nếu SDK tự ghi free-text vào crash analytics thì bản ticket text sạch vẫn chưa đủ bảo vệ user. Khi support nhận report chứa secret, cần xử lý theo quy trình incident/deletion, không đơn giản copy sang template khác.

### Mẫu phản hồi nội bộ cho người sửa lỗi

~~~text
BUG TRIAGE HANDOFF
- Bug: Sync pending after offline, possible regression in 141.
- Evidence: Room note v5 committed locally in synthetic fixture.
- Missing: actual server receipt, constraint/network state for user.
- Repro: API34, v140 vs v141, offline Save R5,
         reconnect validated network, simulate ACK loss.
- Privacy: no user note contents, no auth token, no DB dump.
- Risk: current evidence does NOT prove note loss.
- Priority: S2 until evidence changes; escalate S0
            immediately for account cross-data exposure.
- Acceptance: user-facing state correct; server idempotent;
              R5 remains pending until ACK; no A/B account mix.
- Verify: tests + physical device + staged rollout metrics.
~~~

Một bản handoff tốt làm rõ **điều đã biết** và **điều chưa có chứng cứ**, để kỹ sư không sửa sai theo câu review quá ngắn. Không hứa xử lý trong một thời gian cố định khi chưa có cam kết SLA và bằng chứng thực thi.

### Tài liệu chính thức

- [Play Console Help — View and analyze your app's ratings and reviews](https://support.google.com/googleplay/android-developer/answer/138230): lọc review, phản hồi trên Play, testing feedback và quyền trả lời.
- [Play Console Help — Manage users and permissions](https://support.google.com/googleplay/android-developer/answer/9844686): quyền `Reply to reviews` và phân quyền trong Play Console.
- [Android Developers — Google Play In-App Reviews API](https://developer.android.com/guide/playcore/in-app-review): card đánh giá, giới hạn quota và không rating-gate, **khác in-app bug form**.
- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): crash/ANR, startup/rendering/power signals và phân tích chất lượng sau release.
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs): phân biệt UI bị treo với lỗi logic không tạo ANR.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): UI layer/ViewModel, domain/data, source of truth.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room local source, outbox/sync và xử lý mất mạng.
- [Android Developers — Room persistence](https://developer.android.com/training/data-storage/room): query local, database transactions và migration.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): constraints, scheduling/retry/WorkInfo và công việc nền bền vững.
- [Android Developers — Observe intermediate Worker progress](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/observe): quan sát WorkInfo/progress và lưu ý data state.
- [Firebase Crashlytics — Customize crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports): custom keys/logs, non-fatal errors, user controls và tránh PII.
- [Google Play User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): privacy policy, user data collection, data safety và quyền xóa.
- [Google Play — Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469): khai dữ liệu thu bởi app và SDK, mục đích, sharing, security/deletion.
- [Android Developers — Storage best practices](https://developer.android.com/training/data-storage): giới hạn file/DB/attachment và bảo vệ dữ liệu trên máy.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): tránh lộ thông tin nhạy cảm và thiết kế quyền truy cập.

### Tóm tắt quyết định thực hành

**Thu thập phản hồi có thông tin tái hiện và giới hạn dữ liệu** không có nghĩa ép mọi người gửi ảnh chụp/logs, cũng không phải đếm review 1 sao. Với Study Notes, báo cáo hữu ích nhất cho lỗi sync phải chỉ rõ **bản app/Android**, **các bước offline→Save→online**, **expected và actual**, trạng thái **local Saved vs server ACK** và bối cảnh WorkManager ở dạng **enum/bucket đã được người dùng chủ động chọn gửi**. Phản hồi công khai trên Google Play cần lịch sự và mời đi kênh riêng; không yêu cầu nội dung note, email, token, Room database, raw outbox hay Logcat.

Về kỹ thuật, tách **feedback queue** khỏi **note sync outbox**, giữ `reportId` ngẫu nhiên/idempotent, WorkManager chỉ nhận ID, kiểm consent/xóa draft lúc thực thi và dùng backend có **validation, rate limit, retention, quyền xem, xóa**. **Review, Crashlytics và Android vitals bổ sung nhau chứ không thay test tái hiện**. Khi người dùng nói “mất ghi chú”, điều đúng là kiểm xem note còn trong Room, Worker có được chạy và server có ACK không; không phủ nhận người dùng hoặc công bố dữ liệu riêng để chứng minh điều gì đó. Khi có dấu hiệu **rò dữ liệu giữa hai tài khoản hoặc data loss thật**, ưu tiên bảo vệ người dùng và xử lý incident, dù báo cáo chưa đủ bước tái hiện.














