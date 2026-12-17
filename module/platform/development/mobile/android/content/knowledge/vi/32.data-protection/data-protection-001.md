# Lập mô hình rủi ro cho ghi chú, bản nháp và thông tin phiên

**Chương:** Bảo vệ dữ liệu  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức UI bằng ViewModel và luồng dữ liệu, lưu ghi chú trong Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị và phát hành qua Google Play.  
**Trọng tâm:** Trước khi chọn thư viện mã hóa hay viết thêm permission, hãy **xác định tài sản cần bảo vệ, nơi dữ liệu đi qua, ranh giới tin cậy, tình huống lạm dụng, mức rủi ro và biện pháp kiểm chứng**. Bài học tập trung vào ba loại thông tin của một ứng dụng sổ tay ngoại tuyến: **ghi chú**, **bản nháp đang sửa** và **thông tin phiên đăng nhập**.

Một ứng dụng có thể dùng HTTPS, Room trong thư mục private và token hết hạn nhanh nhưng vẫn rò nội dung ghi chú nếu đặt nguyên văn vào log, notification trên màn hình khóa, WorkManager input data, backup không được cấu hình hoặc Activity được mở bởi Intent không được xác thực đúng. Ngược lại, việc chặn screenshot hay mã hóa file không tự giải quyết lỗi **hiển thị ghi chú của tài khoản A khi đang đăng nhập B**.

Vì vậy, kết quả của bài không phải chỉ là danh sách mẹo bảo mật. Người học sẽ tạo một **threat model có thể kiểm thử**, có các mã rủi ro, tài sản, giả định, điểm vào, attacker capability, mức ưu tiên, owner và điều kiện hoàn thành.

> **Phạm vi dữ kiện:** Đề bài không cung cấp kiến trúc đã triển khai, loại dữ liệu thực tế hay practice context. Các tài khoản `A`, `B`, ghi chú `N01`, bản nháp `D01`, operation `R1`, phiên `S1` và số điểm rủi ro trong bài là **tình huống giả định do bài học thiết kế**. Không được xem các mã hoặc điểm số này là sự thật về một sản phẩm, tổ chức hay người dùng cụ thể.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

1. Phân biệt **mô hình đe dọa (threat model)** với checklist triển khai, audit pentest và compliance.
2. Xác định tài sản cần bảo vệ: note content, draft, accountId, session token, refresh token, outbox payload, attachment, metadata, logs và backup.
3. Đặt mục tiêu **bí mật, toàn vẹn, sẵn sàng**, cùng tính riêng tư và khả năng xóa dữ liệu.
4. Vẽ luồng dữ liệu giữa Compose, ViewModel, Repository, Room, DataStore, WorkManager, API, analytics/crash SDK, hệ điều hành và dịch vụ backup.
5. Đánh dấu **trust boundary**: giữa account A/B, app sandbox/ứng dụng khác, thiết bị/server, bộ nhớ cục bộ/dịch vụ ngoài và UI hệ thống.
6. Mô tả threat actor/capability một cách thực tế, không giả định mọi app khác có thể đọc dữ liệu private của Android.
7. Dùng **STRIDE** làm khung hỏi và bổ sung rủi ro riêng tư như thu thập quá mức, lưu quá hạn hoặc tiết lộ không mong muốn.
8. Viết threat scenario theo chuỗi **nguồn → điều kiện → tài sản → hậu quả → biện pháp → test**.
9. Chấm rủi ro theo một thang điểm **tự khai báo**, phân biệt rủi ro trước/sau kiểm soát và không xem điểm số là kết luận khách quan.
10. Quyết định nơi lưu note/draft/session metadata và cách bảo vệ token theo yêu cầu thiết bị, backup, mất khóa, logout và khôi phục.
11. Phát hiện kênh rò ngoài Room: SavedState/Bundle, screenshot/Recents, clipboard, notification, Intent, log, crash reports, telemetry và WorkManager Data.
12. Đưa phân quyền theo tài khoản vào DAO/Repository/API và kiểm tra quyền lại khi WorkManager chạy.
13. Viết test bảo vệ dữ liệu khi chuyển tài khoản, logout, backup/restore, process death và lỗi mạng.
14. Thiết kế quy trình xử lý rủi ro còn lại, rà soát SDK bên thứ ba, kiểm chứng trước khi phát hành Google Play.
15. Trình bày một **risk register có owner, ưu tiên và bằng chứng** thay vì tuyên bố “đã an toàn tuyệt đối”.

**Yêu cầu trước:** Kotlin, Room `@Entity`/`@Dao`, Compose `rememberSaveable`, ViewModel/StateFlow, WorkManager và khái niệm access/refresh token. Bài là công cụ phân tích và ví dụ triển khai điểm kiểm soát, **không** phải thiết kế hoàn chỉnh một hệ thống xác thực hay thư viện mật mã.

## 2. Một tình huống xuyên suốt để mô hình hóa

### 2.1. Bối cảnh giả định

Ứng dụng “Sổ tay học Android” có các chức năng:

- Người dùng có thể đăng nhập nhiều tài khoản vào **cùng một ứng dụng trên cùng thiết bị**, nhưng UI chỉ hoạt động dưới một account mỗi thời điểm.
- Ghi chú được lưu vào **Room** và có thể đọc/sửa khi không có mạng.
- Màn hình soạn thảo có **draft** chưa bấm Lưu; tùy thiết kế, draft có thể chỉ ở RAM hoặc được autosave cục bộ.
- Khi có mạng, **WorkManager** gửi operation `R1` trong outbox đến backend; backend kiểm tra quyền với token phiên.
- Ứng dụng dùng HTTPS, có thể có SDK crash reporting (cần xác minh bản build thực tế), hiển thị thông báo đồng bộ và có Android Auto Backup/thiết bị mới nếu được cấu hình cho phép.
- Ứng dụng hỗ trợ đổi account, logout và khởi động lại sau process death.

Trong bài, giả sử:

| Ký hiệu | Giải thích | Dữ kiện minh họa |
| --- | --- | --- |
| `A` | Tài khoản thứ nhất | Có note `N01` |
| `B` | Tài khoản thứ hai | Cũng có note `N01`, **khác nội dung** |
| `N01` của A | Ghi chú riêng | `body="Kế hoạch học Kotlin"` |
| `N01` của B | Ghi chú riêng | `body="Ghi chú cá nhân B"` |
| `D01` | Draft của A/N01 | `body="Kế hoạch học Kotlin và Room"`, chưa gửi server |
| `R1` | Operation offline | `accountId=A`, `noteId=N01`, `state=PENDING` |
| `S1` | Phiên đăng nhập của A | Access token có expiry, có thể có refresh credential |
| Backend | Nguồn xác thực quyền cuối cùng | Kiểm tra quyền mỗi request |

**Không dùng mã `S1` làm access token thật** và không chép chuỗi token giả kiểu “Bearer secret123” vào mã test rồi để trong source release. Trong bài, một token thật được coi là **secret** không cần biết giá trị.

### 2.2. Ba hành vi có thể gây hậu quả khác nhau

**Hành vi 1 — chuyển tài khoản:** A có draft D01; người dùng chuyển sang B. Nếu ViewModel cũ còn phát StateFlow hoặc UI restore Bundle cũ, màn hình B có thể hiển thị bản nháp của A.

**Hành vi 2 — crash analytics:** Repository gặp lỗi lưu R1 và ghi `Log.e("Sync", "request=$request")`. Nếu `request.toString()` chứa cả body note và Authorization header, crash/log pipeline có thể thu thập nội dung nhạy cảm.

**Hành vi 3 — khôi phục dữ liệu:** Thiết bị mới nhận backup có ciphertext token nhưng **không có khóa Android Keystore gốc**. App không giải mã được, có thể crash hoặc bị khóa trong trạng thái “đã đăng nhập” giả. Cần quyết định file nào được backup, dữ liệu nào khôi phục được và khi nào yêu cầu đăng nhập lại.

Ba tình huống này cần **những kiểm soát khác nhau**. Chỉ cài một “secure storage library” không thể thay thế mô hình rủi ro.

## 3. Threat modeling là gì, không phải là gì?

**Threat modeling** là quá trình có cấu trúc để trả lời:

1. **Đang bảo vệ cái gì?** (tài sản, mức nhạy cảm, giá trị người dùng).
2. **Hệ thống hoạt động thế nào?** (data flow, thành phần, trust boundary).
3. **Điều gì có thể sai?** (threat actor, điểm vào, điều kiện, tác động).
4. **Kiểm soát nào đáng ưu tiên?** (phòng ngừa, phát hiện, phục hồi).
5. **Làm sao biết đã đủ?** (test, review, risk owner, residual risk).

Không phải mọi threat model đều bắt đầu bằng STRIDE. Bạn có thể dùng STRIDE theo từng data flow, attack tree, abuse cases, OWASP MASVS/MASTG, privacy threat modeling hoặc một kết hợp đơn giản phù hợp nhóm.

**Threat modeling không đồng nghĩa:**
- cài thêm HTTPS và tuyên bố mọi dữ liệu được bảo vệ;
- checklist 100 mục không gắn với đường truyền dữ liệu thực;
- kết luận rằng app có thể chống hoàn toàn thiết bị bị root/hook hoặc người dùng tự chụp ảnh màn hình bằng máy khác;
- tự động chặn lỗi sai quyền trên server bằng một khóa dữ liệu ở client;
- thay pen test, review code, review backend access control hay chính sách pháp lý;
- chấm rủi ro bằng một con số “chuẩn phổ quát”. Điểm số trong bài là **thang nội bộ tự chọn**.

### 3.1. Mục tiêu bảo mật đối với ba nhóm dữ liệu

| Thuộc tính | Ghi chú | Bản nháp | Phiên/token |
| --- | --- | --- | --- |
| **Confidentiality** | Không lộ nội dung sang app/account/SDK/backup ngoài mong đợi | Không lộ bản nháp khi đổi account, process restore hoặc clipboard | Token không lộ qua log, file plain, Intents, backup |
| **Integrity** | Bản A không bị B sửa; sync cũ không ghi đè bản mới | Không mất thay đổi chưa bấm Lưu hoặc bị autosave của phiên khác ghi đè | Identity/expiry/owner không bị tin tưởng chỉ theo một cờ Boolean local |
| **Availability** | Dùng được offline; khôi phục khi key/backup lỗi có kế hoạch | UX có cảnh báo nếu draft chưa lưu | Hết hạn/thu hồi token dẫn đến đăng nhập lại an toàn, không bị app khóa cứng |
| **Privacy** | Chỉ dùng cho tính năng người dùng đồng ý; hạn chế telemetry | Không thu thập/đưa vào crash payload ngoài nhu cầu | Session metadata tối thiểu, retention hợp lý |
| **Deletion** | Xóa đúng owner, có retention/tombstone khi sync | Có chính sách xóa khi đóng form/logout | Logout thu hồi/xóa credential phù hợp, worker không dùng session cũ |

**Một trade-off thật:** Xóa draft khi app nền giúp giảm thời gian tồn tại của dữ liệu nhạy cảm nhưng có thể làm người dùng mất nội dung. Nếu sản phẩm cần offline editing đáng tin, giải pháp tốt hơn có thể là **autosave bản nháp có bảo vệ và có thời hạn giữ**, không đơn giản xóa mọi dữ liệu ngay khi app nền.

## 4. Kiểm kê tài sản và phân loại dữ liệu

### 4.1. Định nghĩa ba mức nhạy cảm

Để chấm điểm nhất quán trong bài:

- **Cao (H):** nội dung ghi chú riêng tư, draft chưa gửi, refresh token/access token, API credential, dữ liệu người dùng có thể gây tổn hại nếu lộ.
- **Trung bình (M):** note title nếu có thể tiết lộ ngữ cảnh, accountId/metadata sync, số lượng bản ghi, thời điểm sử dụng; có thể tăng lên H theo tình huống.
- **Thấp (L):** cấu hình giao diện chung không liên quan tài khoản như theme/language, **không** có secret.

Đây là **đánh giá theo sản phẩm giả định**, không phải mọi title đều vô hại hoặc mọi accountId đều có mức M. Một tiêu đề “Kết quả xét nghiệm...” có thể thuộc mức H như body.

### 4.2. Asset inventory

| ID | Tài sản | Nơi phát sinh/lưu điển hình | Mức | Rủi ro chính |
| --- | --- | --- | --- | --- |
| AS01 | Body/title note | Room `notes`, UI, backup, API | H | Lộ, truy cập nhầm account, ghi đè |
| AS02 | Draft chưa nhấn Lưu | Compose/ViewModel, SavedState, draft table nếu autosave | H | Lộ qua state restore, mất draft, sai account |
| AS03 | Operation outbox `R1` và payload | Room `pending_ops`, Worker | H | Payload lộ, mất thao tác, gửi bằng token sai |
| AS04 | Access token | Session manager, request HTTP | H | Đánh cắp và giả mạo phiên |
| AS05 | Refresh credential | Bộ lưu secret được bảo vệ | H | Chiếm phiên lâu dài |
| AS06 | Account ID, session ID, expiry | Auth/session metadata, logs nếu bất cẩn | M–H | Liên kết hoạt động, nhầm quyền |
| AS07 | Attachment/ảnh đính kèm | Private files/cache, server, share URI | H | Lộ file qua URI/file provider/cache |
| AS08 | Crash reports, analytics breadcrumbs | SDK/process/bên thứ ba | H nếu chứa payload | Truyền dữ liệu ra tổ chức ngoài |
| AS09 | Android backup, device transfer | Dịch vụ backup/hệ điều hành | H nếu gồm note/token | Lộ, khôi phục sai khóa |
| AS10 | Clipboard/notification/screenshot | System UI hoặc ứng dụng khác theo quyền | H | Shoulder-surfing, hiển thị ngoài màn hình |
| AS11 | WorkManager input/progress/output | WorkManager database riêng | M–H | Tồn tại payload/secret ngoài kho mong muốn |
| AS12 | Room schema, index, search cache | Internal app storage | M–H | Metadata tiết lộ nội dung, xóa sai owner |
| AS13 | User settings (theme) | DataStore | L | Sai lựa chọn; không cần crypto riêng nếu chỉ theme |

### 4.3. Data minimization trước encryption

Trước khi hỏi “mã hóa gì?”, hãy hỏi:
- Có thật cần lưu refresh token trên thiết bị không, hay phiên đăng nhập có thể do cơ chế an toàn khác quản lý?
- Có phải giữ cả full body trong outbox, hay chỉ giữ thao tác cần thiết theo API contract?
- Cần gửi **title/body** lên crash telemetry không? Thường **không**.
- WorkManager có cần truyền payload vào `Data` không? Thường chỉ cần một opaque account-slot/queue selector, rồi đọc Room.
- Có cần backup bản nháp chưa được người dùng lưu hoặc chứa thông tin riêng tư cao không?
- Sau khi R1 ACK, có thể purge payload theo retention mà vẫn giữ idempotency/diagnostic metadata tối thiểu không?
- “Logout” có nghĩa xóa cache tất cả tài khoản, chỉ account hiện hành, hay giữ encrypted offline data theo quyền người dùng?

**Không thu thập/không lưu một bản sao không cần thiết** thường là kiểm soát hiệu quả hơn mã hóa thêm bản sao đó.

## 5. Sơ đồ luồng dữ liệu (DFD) và ranh giới tin cậy

### 5.1. DFD cấp 0

```text
                         [Người dùng A/B]
                                |
                          nhập note/draft
                                |
                                v
  ┌────────────── Thiết bị Android / APP PROCESS ────────────────┐
  │                                                              │
  │ Compose UI <---- StateFlow <---- ViewModel                     │
  │      |                           |                            │
  │  Save / autosave           Repository + Auth/session         │
  │      |                           |                            │
  │      +---------------------------+                            │
  │                                  |                            │
  │                      +-----------+-----------+                │
  │                      |                       |                │
  │                      v                       v                │
  │              Room notes/drafts         Session metadata       │
  │              Room outbox R1            Protected credentials  │
  │                      |                       |                │
  │                      v                       |                │
  │                 WorkManager -----------------+                │
  │                      |                   auth cho account A   │
  │                      v                                       │
  │                  HTTPS Client                                 │
  │                      |                                       │
  │    [SystemUI: notifications, task snapshot, clipboard]        │
  │    [OS backup / device transfer]                              │
  │    [Crash SDK / analytics SDK]                                │
  └──────────────────────┬───────────────────────────────────────┘
                         |
                 ═══ Network / TLS ═══   <--- Trust boundary
                         |
                         v
                 Backend Auth + API
                         |
                         v
               Server database / audit
```

Đây là sơ đồ **logic**, không phải xác nhận mọi phiên bản Android lưu snapshot task hoặc backup theo cùng một cách. Thực tế phụ thuộc API level, tính năng đang bật, cấu hình app và chính sách hệ điều hành.

### 5.2. Đánh dấu ranh giới trước khi chọn biện pháp

| Boundary | Dữ liệu vượt qua | Câu hỏi cần trả lời |
| --- | --- | --- |
| TB01 — Compose ↔ ViewModel | Draft, note text, account context | Khi đổi account, state cũ có thể còn không? |
| TB02 — ViewModel ↔ Room | Note/draft, operation, metadata | Query có accountId? Transaction có giữ outbox? |
| TB03 — App ↔ Android OS/SystemUI | Clipboard, notification, snapshot, saved state | Nội dung nào bị đưa ra khỏi UI private? |
| TB04 — App ↔ WorkManager DB | InputData, tags, progress/output | Có secret/payload được lưu thêm không? |
| TB05 — App ↔ SDK thứ ba | Breadcrumbs, error context, analytics | Dữ liệu nào thực sự bị gửi? Có thể tắt/redact? |
| TB06 — Local storage ↔ backup/restore | Room, DataStore, ciphertext | Backup có thể mang credential? Restore thiếu key? |
| TB07 — Device ↔ backend | Token, note payload, operations | TLS, auth, authorization, replay/idempotency? |
| TB08 — Account A ↔ account B | NoteId trùng, draft, cache, Worker | Có cách nào A thấy B hoặc ngược lại? |
| TB09 — Device credential/Keystore ↔ app | Khóa dùng giải mã | Nếu khóa invalidated/mất khi restore thì recovery? |
| TB10 — App ↔ external apps via Intent/FileProvider | Share URI, file, deep link | Exported component/URI grant có bị dùng ngoài ý định? |

### 5.3. Ghi dòng dữ liệu, không chỉ thành phần

Ví dụ mô hình hóa luồng **Save draft**:

```text
DF-01 User types text
  -> Compose draft state
  -> ViewModel
  -> optional draft autosave in Room
  -> app can restore after process death
  -> user logs out
  -> state and saved draft must be hidden/handled per account policy
```

Dòng **sync**:

```text
DF-02 User taps Save
  -> Repository transaction: note + outbox R1
  -> WorkManager receives opaque account-slot
  -> Worker reads Room R1 under verified account context
  -> HTTPS request with credential A
  -> Backend validates A owns note N01
  -> ACK transaction updates R1/room state
```

Dòng **backup**:

```text
DF-03 System backup/transfer
  -> evaluates app backup rules for cloud vs device-transfer
  -> may copy app databases/settings allowed by those rules
  -> new device restores data
  -> session credentials & device-bound key need explicit recovery policy
```

**Câu hỏi chủ đạo:** Mỗi lần dữ liệu rời khỏi ranh giới đang tin cậy, nó có **đúng mục đích, đúng người nhận, đúng phạm vi account và đúng thời hạn lưu** không?

## 6. Threat actor và giả định năng lực

Một mô hình hữu ích phải nói rõ ai có thể làm gì; không đánh đồng một ứng dụng thông thường với thiết bị đã root.

| Mã | Tác nhân | Năng lực được giả định | Không tự giả định |
| --- | --- | --- | --- |
| TA01 | Người sử dụng chung thiết bị, biết mở app đã unlock | Có thể nhìn màn hình, task switcher, notification, clipboard | Không mặc nhiên có quyền root hoặc mở Room sandbox |
| TA02 | Ứng dụng độc hại thông thường | Có thể gửi Intent đến exported component, nhận URI grant/clipboard theo giới hạn Android | Không thể tự đọc file internal private của app khác |
| TA03 | Kẻ tấn công trên mạng không tin cậy | Chặn/quan sát lưu lượng cleartext, thử MITM | Không tự phá TLS đã xác thực đúng |
| TA04 | Người chiếm access/refresh token | Có thể gọi API theo quyền token | Không tự có mọi quyền server nếu backend kiểm tra owner |
| TA05 | Insider/third-party telemetry | Có thể xem những dữ liệu app **đã gửi** vào log/crash/analytics | Không tự xem Room nếu app chưa truyền dữ liệu |
| TA06 | Người có quyền cao trên thiết bị/root/forensic | Có thể thử truy cập storage/process memory | Không coi app-layer encryption là tuyệt đối chống mọi hook/runtime dump |
| TA07 | Lỗi lập trình nội bộ, không có attacker chủ động | StateFlow sai owner, backup config sai, log body, Work duplicate | Không cần giả định ý định xấu để có mất dữ liệu |
| TA08 | Backend account bị cấu hình sai | Bypass authorization, lộ note khác tài khoản | Không được client tự quyết định quyền server |

### 6.1. Những giả định cần xác nhận trong dự án thật

- App minSdk/targetSdk bao nhiêu? Có Android 11/12+ phải hỗ trợ backup rule khác nhau không?
- Có nhiều tài khoản lưu local trên một thiết bị hay chỉ một?
- Room đang giữ note bản rõ, được bảo vệ bởi OS sandbox, hay app cần mã hóa cột/toàn DB?
- Có SDK crash reporting/network interceptor không, và redaction đã cấu hình chưa?
- Notification hiển thị nội dung note hay chỉ trạng thái đồng bộ?
- DataStore dùng lưu **theme/flag** hay đang giữ token? Token thực tế được mã hóa theo cơ chế nào?
- Session refresh/rotation/revocation được backend hỗ trợ tới đâu?
- Logout giữ lại outbox pending không? Có yêu cầu pháp lý/retention cụ thể?
- App hỗ trợ chia sẻ note qua ACTION_SEND/FileProvider không?
- Dữ liệu nào được cloud backup và transfer sang thiết bị mới?

Đừng đưa một điều kiện chưa được kiểm tra thành “kiểm soát đã có”. Đánh dấu **UNKNOWN** để thu thập bằng chứng khi đánh giá code thật.

## 7. STRIDE áp dụng vào ứng dụng ghi chú

STRIDE là khung đặt câu hỏi về sáu loại đe dọa:

| Chữ | Thuộc tính bị đe dọa | Câu hỏi trong ứng dụng |
| --- | --- | --- |
| **S — Spoofing** | Danh tính | Token B có bị dùng thay A trong Worker không? App có tin accountId từ Intent? |
| **T — Tampering** | Toàn vẹn | Bản tải cũ có ghi đè draft/note mới? Request ngoại nhập có đổi noteId/owner? |
| **R — Repudiation** | Khả năng đối chiếu hành động | Có metadata an toàn để biết operation R1 đã được server ACK chưa? |
| **I — Information Disclosure** | Bí mật | Token/note có vào log, backup, notification, clipboard, snapshot không? |
| **D — Denial of Service** | Sẵn sàng | File encryption key mất sau restore làm app crash và mất offline notes? |
| **E — Elevation of Privilege** | Quyền hạn | Exported component hoặc backend thiếu owner check có cho mở note A từ account B? |

**Đừng chỉ hỏi STRIDE cho một đối tượng “App”**. Hãy hỏi trên **mỗi cạnh DFD**, đặc biệt tại TB02 (account/Room), TB04 (WorkManager), TB05 (SDK), TB06 (backup), TB07 (API) và TB10 (Intents).

### 7.1. Bổ sung câu hỏi riêng tư bên ngoài STRIDE

STRIDE thiên về bảo mật kỹ thuật. Với ghi chú cá nhân, cũng cần hỏi:
- Người dùng có biết draft đang được **autosave** và có thể được backup?
- Có thể xóa draft đã bỏ dở theo lịch retention mà không làm mất nội dung chưa kịp lưu?
- Analytics có thật cần gửi title hoặc noteId?
- Có thể suy ra người dùng đang học/chăm sóc sức khỏe từ **metadata timestamp/tên note** không?
- Khi người dùng yêu cầu xóa, dữ liệu trên thiết bị, backup, server, outbox và crash SDK có quy trình riêng không?
- Dữ liệu có bị dùng cho một mục đích khác với mục đích người dùng đồng ý không?
- Trẻ em/người dùng thiết bị chung có rủi ro cao hơn khi hiển thị notification không?

Đây là khía cạnh **data minimization, transparency, retention và data subject control**, không giải quyết chỉ bằng mật mã.

## 8. Viết threat scenario cụ thể

Một threat record tốt có ít nhất:

```text
Threat ID:
Tài sản + owner:
Entry point / data flow:
Threat actor + capability:
Điều kiện khai thác / lỗi:
Sự kiện không mong muốn:
Tác động:
Kiểm soát hiện có:
Kiểm soát đề xuất:
Cách test / bằng chứng:
Risk owner + residual risk:
```

### 8.1. Ví dụ T01 — đọc nhầm ghi chú khi đổi account

**Luồng:** A đang xem note N01 → logout A → login B → mở màn hình ghi chú.  
**Điều kiện:** Repository/DAO truy vấn `WHERE noteId='N01'` mà không có `accountId`; ViewModel/Compose còn cache của A.  
**Tác động:** B nhìn thấy note A (vi phạm confidentiality và account isolation).  
**Kiểm soát:** Room composite key `(accountId,noteId)`, mọi DAO query theo owner, UI scope theo session/route, kiểm tra lại backend authorization.  
**Test:** Tạo A/N01 body khác B/N01; login B; kiểm tra UI, DAO, Worker và API không trả nội dung A.

### 8.2. Ví dụ T02 — token lọt vào log và crash SDK

**Luồng:** HTTP client tạo request có Authorization → exception → logger/toString gửi request object vào crash SDK.  
**Điều kiện:** Logging interceptor level BODY hoặc in nguyên headers/payload trong release.  
**Tác động:** Người đọc crash/log có thể chiếm phiên, xem nội dung note.  
**Kiểm soát:** Không log Authorization/Refresh token/body; redaction ở interceptor, logger và crash SDK; review release build.  
**Test:** Gây lỗi 401/timeout với token canary giả; quan sát logcat, local diagnostics và crash payload thử nghiệm; xác nhận không chứa canary.

### 8.3. Ví dụ T03 — draft rò sau process recreation

**Luồng:** A nhập bản nháp D01 → app bị recreate hoặc chuyển sang B → Compose restoration/StateFlow trả draft cũ.  
**Điều kiện:** Draft được lưu bằng `rememberSaveable`/`SavedStateHandle` không scope theo account hoặc không bị xoá/ẩn lúc logout.  
**Tác động:** B nhìn thấy nội dung A, hoặc draft A được autosave nhầm vào note B.  
**Kiểm soát:** Account-scoped editor state, không reuse ViewModel across account, chính sách persist draft có bảo vệ, invalidate UI trên auth change.  
**Test:** Tạo A/D01, rotate/process restore/chuyển B; không hiển thị A, không ghi B, A login lại có UX khôi phục theo policy.

### 8.4. Ví dụ T04 — backup chứa dữ liệu không dự kiến

**Luồng:** OS backup quét internal database/preferences → tạo cloud backup hoặc transfer sang thiết bị khác.  
**Điều kiện:** Rule không loại credential/ciphertext hoặc đội phát triển nhầm `allowBackup=false` giải quyết mọi D2D mode.  
**Tác động:** Secret bị sao chép ngoài threat boundary mong muốn; trên máy mới bản mã không giải được nếu khóa Keystore không đi cùng.  
**Kiểm soát:** Thiết kế backup matrix cho cloud/D2D/OS versions, exclude session material, test restore mất key; bảo vệ user data cần backup hợp lệ.  
**Test:** Dùng môi trường thử nghiệm và các công cụ backup/restore được hệ điều hành hỗ trợ; đối chiếu file được chọn và kết quả session recovery.

### 8.5. Ví dụ T05 — outbox bị gửi bằng phiên sai

**Luồng:** A tạo R1 offline → logout A/login B → WorkManager chạy lại R1.  
**Điều kiện:** Worker lấy “token hiện tại” của B nhưng operation còn `accountId=A`.  
**Tác động:** R1 gửi sai người sở hữu; backend yếu có thể sửa sai dữ liệu.  
**Kiểm soát:** Outbox scoped account, auth context cho mỗi operation, server verify owner; khi token A không sẵn có thì giữ R1.  
**Test:** Fake auth B, pending R1/A, chạy Worker và khẳng định không có API request dùng token B cho R1.

### 8.6. Ví dụ T06 — notification/screenshot lộ nội dung riêng tư

**Luồng:** Worker gửi “Đã đồng bộ ghi chú: <title>” hoặc màn hình note xuất hiện ở Recents/khóa màn hình.  
**Điều kiện:** Notification dùng title thật ở lock screen; window không có chính sách screenshot phù hợp.  
**Tác động:** Người gần thiết bị thấy thông tin A mà không cần đăng nhập app.  
**Kiểm soát:** Notification text chung + visibility phù hợp; cân nhắc `FLAG_SECURE` cho màn hình nhạy cảm, kèm đánh đổi accessibility/hỗ trợ người dùng.  
**Test:** Khóa màn hình, chuyển sang Recents, chụp màn hình, bật chia sẻ màn hình khi có thể; kiểm tra nội dung hiển thị trên thiết bị mục tiêu.

## 9. Đánh giá mức rủi ro: phương pháp và bảng ưu tiên

### 9.1. Thang điểm được công bố rõ

Trong bài sử dụng cách chấm **giả định nội bộ**, không phải chuẩn ISO/OWASP bắt buộc:

**Likelihood (P)** — khả năng xảy ra dưới kiến trúc và user behavior đã giả định:
- 1: hiếm, cần điều kiện đặc biệt;
- 2: ít khả năng, cần vài điều kiện;
- 3: có thể xảy ra trong vận hành bình thường;
- 4: dễ gặp khi cấu hình sai hay dùng thường xuyên;
- 5: gần như chắc chắn dưới điều kiện đang xét.

**Impact (I)** — tác động nếu xảy ra:
- 1: bất tiện nhỏ, không lộ dữ liệu;
- 2: gián đoạn nhẹ, khôi phục dễ;
- 3: lộ metadata/hạn chế phạm vi hoặc mất một phần draft có cách khôi phục;
- 4: lộ note riêng tư hoặc mất dữ liệu đáng kể;
- 5: chiếm phiên, rò nhiều tài khoản hoặc thiệt hại riêng tư nghiêm trọng.

**Điểm = P × I**, từ 1 đến 25:
- **1–4:** thấp;
- **5–9:** trung bình;
- **10–15:** cao;
- **16–25:** rất cao.

Với cùng một kịch bản, Impact **không tự giảm** chỉ vì đã có kiểm soát ngăn chặn; nếu sự kiện vẫn xảy ra và hậu quả không đổi, chỉ giảm Likelihood. Impact chỉ giảm nếu có kiểm soát thật sự giới hạn phạm vi thiệt hại (ví dụ token ngắn hạn, scope hẹp) và có bằng chứng.

### 9.2. Risk register minh họa trước/sau kiểm soát

| ID | Threat và đường rò | P/I gốc | Điểm | Kiểm soát ưu tiên | P/I còn lại | Điểm còn lại |
| --- | --- | --- | ---: | --- | --- | ---: |
| **R01** | A/N01 xuất hiện khi B đăng nhập | 4/5 | **20** | Account-scoped DAO + UI session invalidation + backend authorization | 2/5 | **10** |
| **R02** | Token/body đi vào crash logs | 3/5 | **15** | Disable BODY logs, redaction, crash SDK config, canary tests | 1/5 | **5** |
| **R03** | Backup/transfer chứa secret hoặc ciphertext sai khóa | 4/4 | **16** | Exclude secret cả cloud/D2D, restore test | 2/4 | **8** |
| **R04** | Exported Intent mở note thiếu auth | 3/5 | **15** | `exported=false` khi có thể, validate deep link và owner | 1/5 | **5** |
| **R05** | Nội dung hiện ở screenshot/lock screen | 4/4 | **16** | Generic notification, FLAG_SECURE trên màn nhạy cảm, UX policy | 3/4 | **12** |
| **R06** | Worker lưu token/payload trong Work Data | 3/5 | **15** | Work Data chỉ có opaque queue ID; token lấy khi chạy | 1/5 | **5** |
| **R07** | Phiên cũ vẫn được dùng sau logout | 3/5 | **15** | Revoke/clear, cancel work thích hợp, server expiry, recheck auth | 2/5 | **10** |
| **R08** | Xóa draft quá gắt làm mất nội dung offline | 3/4 | **12** | Draft policy, protected autosave, recovery UX và tests | 2/4 | **8** |
| **R09** | Change feed/old download ghi đè note local | 3/4 | **12** | Room transaction + dirty/outbox + version guard | 2/4 | **8** |
| **R10** | Bản nháp A lộ qua saved state khi chuyển B | 3/4 | **12** | Editor scope theo account, clear/lock state, UI tests | 1/4 | **4** |

**Kiểm tra số học:** R01 có 4 × 5 = 20, còn 2 × 5 = 10; R03 có 4 × 4 = 16, còn 2 × 4 = 8; R05 có 4 × 4 = 16, còn 3 × 4 = 12. Các số là **ví dụ để luyện cách ưu tiên**. Khi đánh giá app thật, đội phát triển phải chứng minh P còn lại đã giảm nhờ test/review, không tự ghi P=1 chỉ vì đã thêm dòng code.

### 9.3. Quy tắc hành động theo ưu tiên

- **Rất cao (16–25):** xem như blocker trước khi mở rộng rollout nếu threat thuộc phạm vi release và không có ngoại lệ được phê duyệt.
- **Cao (10–15):** có owner, action cụ thể và deadline/release gate; không “accepted” bằng một comment không có lý do.
- **Trung bình (5–9):** lập kế hoạch giảm rủi ro hoặc ghi nhận chấp nhận có trách nhiệm, theo dõi điều kiện thay đổi.
- **Thấp (1–4):** có thể chấp nhận tạm thời theo policy nhưng không bỏ khỏi sổ rủi ro khi threat landscape thay đổi.

Không dùng thang số này để ấn định trách nhiệm pháp lý hay thay thế quy trình đánh giá dữ liệu cá nhân theo khu vực. Nếu có dữ liệu sức khỏe, tài chính, trẻ em hoặc dữ liệu tổ chức nhạy cảm, phải điều chỉnh threat model, mức tác động và yêu cầu compliance tương ứng.

### 9.4. Risk register phải có owner và kiểm chứng

Ví dụ một hàng hoàn chỉnh:

```text
ID: R02
Asset: AS01 note body, AS04 token
Data flow: HTTPS client -> error logging -> crash SDK
Actor: TA05 operator/vendor with crash report access
Threat: request.toString() exposes Authorization + body
Initial: P3 x I5 = 15 (High)
Controls: no BODY logging in release; redact sensitive fields;
          crash SDK event allowlist; canary negative tests
Verification: release build crash payload has no canary token/body
Owner: Mobile security + Observability
Residual: P1 x I5 = 5 (Medium) after verified controls
Status: Proposed -> Implemented -> Verified -> Accepted
Review trigger: network SDK replacement or new crash vendor
```

**Owner** là người chịu trách nhiệm giải quyết, không nhất thiết là người đã viết một dòng code. Mỗi threat nên được cập nhật khi thay đổi kiến trúc, thêm SDK, hỗ trợ backup mới hoặc đổi account model.

## 10. Từ threat model đến kiểm soát phòng ngừa, phát hiện và phục hồi

Một threat có thể cần nhiều lớp bảo vệ, không chỉ một cấu hình Android.

| Threat | Phòng ngừa | Phát hiện | Phục hồi |
| --- | --- | --- | --- |
| A nhìn thấy note B | Room DAO scoped theo account, UI state theo session, backend authorization | API/UI isolation tests | Revoke session, rà soát dữ liệu đã truy cập |
| Token/body rò qua SDK | Không log header/body, SDK allowlist và redaction | Canary scan log, crash report thử nghiệm | Thu hồi token, xóa report theo quy trình |
| Backup dữ liệu sai | Exclude secrets, backup rule theo OS/transfer | Backup/restore tests nhiều OS | Reauth, hướng dẫn recover đúng policy |
| Draft lộ khi đổi account | Editor state theo account, lock/clear state | Navigation/recreation tests | Dọn state, điều tra phạm vi lộ |
| WorkManager gửi sai owner | Scoped outbox, auth recheck, backend permission | Fake API assert account/token | Dừng work, thu hồi phiên, đối chiếu server |
| Key bị invalidated | Key lifecycle, phục hồi được dự liệu | Restore/missing-key tests | Reauth, phục hồi nội dung từ nguồn có thẩm quyền |

**Không lấy tên biện pháp làm bằng chứng.** “Có Keystore” không chứng minh bản mã được loại khỏi backup; “có `FLAG_SECURE`” không chứng minh clipboard hoặc notification không lộ; “có Room private” không tự ngăn query nhầm account.

### 10.1. Android OS, ứng dụng và backend có trách nhiệm khác nhau

| Hệ thống | Điều có thể bảo vệ | Điều không thể tự làm |
| --- | --- | --- |
| Android OS | Sandbox theo UID, permission, KeyStore primitive, backup/screenshot APIs | Quyết định A có quyền đọc N01 của B hay không |
| Client | Account-scoped DAO, redaction, secret storage, policy logout, UI protection | Buộc backend từ chối request vượt quyền nếu backend sai |
| Backend | Auth, authorization, revoke token, rate limit, idempotency, audit | Tự xóa một bản nháp còn ở RAM/clipboard trên điện thoại |
| SDK bên thứ ba | Cấu hình mức thu thập, retention và quyền truy cập | Biết field nào nhạy cảm nếu app đã gửi raw body/token |
| Nhóm phát triển | Threat modeling, review, test, incident response | Bảo đảm tuyệt đối trên mọi máy đã root/hook/camera ngoài |

**Nguyên tắc:** Phân quyền tài nguyên được thực thi tại server; hạn chế query ở client làm giảm rò do lỗi local, không thay backend authorization.

## 11. Bảo vệ ranh giới tài khoản bằng Room và ViewModel

### 11.1. Tách A/N01 và B/N01 bằng khóa đúng

```text
PRIMARY KEY(accountId, noteId)
(A, N01) = note của A
(B, N01) = note của B
```

Ví dụ entity:

```kotlin
package com.example.secure.notes

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"],
    indices = [Index(value = ["accountId", "updatedAtEpochMs"])]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val updatedAtEpochMs: Long,
    val isDeleted: Boolean = false
)
```

**Đây là schema giả định cho bài học.** Nếu app đã phát hành với schema khác, thay primary key cần Room migration có kiểm thử. Không giảm version database hoặc dùng destructive fallback để “chuyển” dữ liệu người dùng.

### 11.2. DAO bắt buộc accountId ở mọi đường đọc/ghi

```kotlin
package com.example.secure.notes

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNote(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND isDeleted = 0 " +
        "ORDER BY updatedAtEpochMs DESC, noteId ASC"
    )
    fun observeNotes(accountId: String): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "LIMIT 1"
    )
    suspend fun getNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "UPDATE notes SET title = :title, body = :body, " +
        "updatedAtEpochMs = :updatedAt " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND isDeleted = 0"
    )
    suspend fun updateNoteText(
        accountId: String,
        noteId: String,
        title: String,
        body: String,
        updatedAt: Long
    ): Int
}
```

Không viết:

```kotlin
// SAI khi noteId chỉ unique trong account:
// @Query("SELECT * FROM notes WHERE noteId = :id LIMIT 1")
// suspend fun getNote(id: String): NoteEntity?
```

Nếu `noteId=N01` trùng giữa A và B, query thiếu owner có thể trả bản sai. Quy tắc này áp dụng cả full-text search, file attachment, cached view, outbox, UPDATE và DELETE.

### 11.3. Không tin accountId từ Intent hoặc UI

Một deep link như `app://notes/N01?account=B` không tự chứng minh người gọi được quyền xem B/N01. Mô hình đúng:

1. Session manager cung cấp account đang được xác thực.
2. Repository so sánh owner của tài nguyên với account đã được phép, không lấy account từ query param làm “quyền”.
3. DAO đọc đúng cặp account + note ID.
4. Backend xác thực token và **kiểm tra quyền ở server** với tài nguyên; client filtering không phải security boundary đủ mạnh.

### 11.4. UI cache theo đời phiên

Ví dụ chuyển dữ liệu khi session đổi:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf

data class AccountScope(
    val accountId: String,
    val generation: Long
)

class NotesViewModel(
    sessionScopes: Flow<AccountScope?>,
    noteDao: NoteDao
) : ViewModel() {
    @OptIn(ExperimentalCoroutinesApi::class)
    val notes = sessionScopes.flatMapLatest { scope ->
        if (scope == null) {
            flowOf(emptyList())
        } else {
            noteDao.observeNotes(scope.accountId)
        }
    }
}
```

`generation` giúp thể hiện phiên logic thay đổi khi logout/relogin; code hoàn chỉnh nên quản lý state reset theo cặp `(accountId,generation)` và vòng đời navigation. `flatMapLatest` hủy collector cũ, nhưng không thể “thu hồi” HTTP đã xử lý trên server hoặc tự xóa mọi cached state Compose. Repository vẫn cần kiểm tra session tại ranh giới commit và backend cần enforce quyền.

### 11.5. Test isolation cần có dữ kiện trùng ID

```text
A/N01 body = "Kế hoạch học Kotlin"
B/N01 body = "Ghi chú cá nhân B"
```

Các assertion:
- `observeNotes("A")` không có body B.
- `observeNotes("B")` không có body A.
- `getNote("A","N01")` đọc bản A.
- `updateNoteText("A","N01",...)` không sửa bản B.
- Logout A/login B không khôi phục draft và note của A qua UI state.
- Backend với token A không thể truy cập note B chỉ bằng cách đổi noteId/accountId trong request.

**Giới hạn:** `updateNoteText` minh họa account isolation, **chưa** lưu outbox hoặc kiểm tra revision. Trong ứng dụng offline-first, cần transaction ghi note + pending operation và chống stale update.

## 12. Bản nháp: từ Compose state đến dữ liệu nhạy cảm

### 12.1. Draft xuất hiện ở nhiều nơi hơn TextField

Một draft có thể tồn tại tại:
- Compose `mutableStateOf` và ViewModel `StateFlow`;
- `rememberSaveable`/`SavedStateHandle`/SavedState Bundle;
- Room bảng autosave;
- clipboard hoặc thao tác Share;
- notification, task snapshot, screen sharing;
- IME/accessibility theo quyền trên thiết bị;
- error logs và crash SDK nếu app truyền nội dung lên telemetry.

**`rememberSaveable` không phải secure storage.** Nó giúp khôi phục UI state theo cơ chế SavedState của Android, không mặc định mã hóa nội dung hoặc bảo đảm tồn tại qua mọi process death. `SavedStateHandle` cũng không tự trở thành “encrypted database”. Nếu draft nhạy cảm cần giữ lâu, chọn policy persistence và bảo vệ cụ thể.

### 12.2. Chính sách draft là một trade-off

| Chính sách | Lợi ích | Giới hạn |
| --- | --- | --- |
| Chỉ giữ trong ViewModel RAM | Giảm bản sao trên disk/backup | Process death có thể mất draft |
| `rememberSaveable` | Giữ form khi recreation | Dữ liệu có thể đi qua saved state, không phải secret vault |
| Autosave Room private | Có thể khôi phục offline sau restart | Tăng thời gian tồn tại dữ liệu nhạy cảm |
| Autosave có encryption | Giảm một số rủi ro đọc file trái phép | Quản lý key và restore phức tạp |
| Xóa draft khi logout | Giảm dữ liệu sót lại | Có thể làm mất nội dung chưa Save |

Trong sản phẩm cần offline editing thực sự, **autosave được bảo vệ với retention rõ ràng** có thể tốt hơn xóa mọi draft mỗi khi app nền. Chính sách phải được giải thích trong UX.

### 12.3. Entity/DAO draft có account scope

```kotlin
package com.example.secure.notes

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Entity(
    tableName = "note_drafts",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteDraftEntity(
    val accountId: String,
    val noteId: String,
    val draftTitle: String,
    val draftBody: String,
    val lastEditedEpochMs: Long
)

@Dao
interface DraftDao {
    @Query(
        "SELECT * FROM note_drafts " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun getDraft(
        accountId: String,
        noteId: String
    ): NoteDraftEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun replaceDraft(draft: NoteDraftEntity)

    @Query(
        "DELETE FROM note_drafts " +
        "WHERE accountId = :accountId AND noteId = :noteId"
    )
    suspend fun deleteDraft(
        accountId: String,
        noteId: String
    ): Int

    @Query(
        "DELETE FROM note_drafts " +
        "WHERE accountId = :accountId " +
        "AND lastEditedEpochMs < :cutoffEpochMs"
    )
    suspend fun deleteExpired(
        accountId: String,
        cutoffEpochMs: Long
    ): Int
}
```

Để dùng code trong project, phải khai báo `NoteDraftEntity` và `DraftDao` trong RoomDatabase và viết migration nếu schema production đã tồn tại. `REPLACE` phù hợp với chính sách draft đơn editor. Nếu có **hai editor đồng thời**, cần `draftRevision`/CAS; không dùng REPLACE âm thầm làm mất bản nháp mới.

### 12.4. Mô hình đóng editor khi đổi account

```text
A/N01: D01 chưa lưu
     |
     v
User chọn chuyển sang B
     |
     +-- Hỏi giữ/loại draft A theo policy, bảo đảm save đã commit
     +-- Invalidate UI scope A
     +-- Xóa hoặc khóa dữ liệu A khỏi màn hình
     |
     v
Session B được xác thực
     |
     v
UI chỉ lấy notes/drafts WHERE accountId=B
```

Không chỉ xóa token A mà để một ViewModel global tiếp tục emit D01. Nếu app có nhiều cửa sổ/back stack, phải rà soát các owner còn active.

### 12.5. Retention cho draft

Ví dụ trong bài chọn một chính sách **minh họa**: “Draft chưa mở trong 7 ngày sẽ được người dùng xem xét hoặc hệ thống cảnh báo trước khi xóa”. Số 7 ngày không phải tiêu chuẩn bắt buộc. Khi triển khai:
- thống nhất mốc epoch milliseconds;
- không coi đồng hồ thiết bị là nguồn tin cậy tuyệt đối;
- chỉ xóa draft đúng account, không xóa note chính hoặc outbox pending;
- thông báo khả năng mất nội dung;
- kiểm thử cutoff ngay ranh giới;
- ghi lại quyết định retention và cách người dùng lấy lại dữ liệu nếu có.

## 13. Phiên đăng nhập: metadata khác secret

### 13.1. Tách các thành phần của phiên

| Trường | Ví dụ | Có phải secret? | Mục đích |
| --- | --- | --- | --- |
| `accountId` | Opaque account slot A | Có thể là dữ liệu cá nhân | Phân vùng dữ liệu |
| `sessionGeneration` | 12 | Không phải token | Phát hiện callback/Worker cũ |
| `accessToken` | Bearer token opaque | **Có** | Gọi API trong thời gian được phép |
| `refreshCredential` | Token/cơ chế cấp lại access token | **Rất nhạy cảm** | Duy trì phiên đúng điều kiện |
| `expiresAtEpochMs` | Unix millis | Không phải secret | Chuẩn bị refresh, backend vẫn quyết định |
| `isLoggedIn` | Cờ dùng cho UI | **Không phải bằng chứng quyền** | Hiển thị giao diện |

**Không để nguyên token trong** `data class Session(...)` rồi log cả object qua `toString()`. Một Boolean `isLoggedIn=true` lưu trong DataStore không chứng minh token chưa hết hạn hoặc được backend chấp nhận.

### 13.2. DataStore không tự mã hóa

DataStore phù hợp để lưu các tuỳ chọn không nhạy cảm như theme và language. **DataStore không mã hóa dữ liệu theo mặc định.** Nếu app lưu access/refresh credential vào DataStore/file, giá trị phải được bảo vệ bằng cơ chế encryption/authentication được thiết kế và kiểm thử.

Tài liệu Android hiện đánh dấu các API `EncryptedSharedPreferences`, `EncryptedFile` và `MasterKey` của `androidx.security:security-crypto` là **deprecated**. Vì thế không lấy một tutorial cũ dùng `EncryptedSharedPreferences.create(...)` làm lời giải mặc định cho dự án mới.

Một kiến trúc có thể dùng **Tink AEAD** với khóa được bảo vệ bằng **Android Keystore** và ciphertext lưu trong DataStore/file private, hoặc một secret storage đã được nhóm bảo mật thẩm định. Việc chọn thư viện/key format cần căn cứ minSdk, backup, restore, biometric policy và khả năng rotate key.

### 13.3. SecretVault là contract, không phải implementation cryptography

```kotlin
package com.example.secure.session

/**
 * Implementation phải dùng authenticated encryption thật,
 * key lifecycle, account binding và backup policy.
 */
interface SecretVault {
    suspend fun saveRefreshCredential(
        opaqueAccountSlot: String,
        secret: ByteArray
    )

    suspend fun loadRefreshCredential(
        opaqueAccountSlot: String
    ): ByteArray?

    suspend fun deleteForAccount(opaqueAccountSlot: String)
}

data class SessionContext(
    val opaqueAccountSlot: String,
    val generation: Long,
    val expiresAtEpochMs: Long
)

interface AuthSessionProvider {
    suspend fun currentSession(): SessionContext?
    suspend fun accessTokenFor(
        opaqueAccountSlot: String
    ): String?
}
```

**Quan trọng:** Interface trên **không mã hóa bất cứ thứ gì**. Viết một class chỉ `SharedPreferences.putString("token",...)` rồi gọi nó là `SecretVault` sẽ **không đáp ứng contract**. Phải có AEAD/key management, test restore/lost key, failure handling và secret retention. Mã nguồn ở bài threat modeling cố ý không giả vờ triển khai một thư viện mật mã hoàn chỉnh.

### 13.4. Android Keystore bảo vệ gì và có giới hạn gì?

Android Keystore hỗ trợ giữ key material không xuất trực tiếp qua API và có thể giới hạn điều kiện sử dụng khóa theo thiết bị. Tuy nhiên:

- **Keystore không tự mã hóa Room/DataStore**; ứng dụng phải dùng key với crypto API đúng cách.
- Plaintext vẫn xuất hiện trong RAM/UI khi người dùng mở note hoặc app tạo request; root/hook/runtime compromise vẫn có thể là threat nếu nằm trong threat model.
- Một số khóa có thể bị **invalidated** khi thiết lập khóa màn hình thay đổi hoặc biometric enrollment thay đổi, tùy tham số khi tạo.
- Khóa ràng buộc thiết bị **không mặc định được khôi phục** cùng backup ciphertext trên thiết bị khác.
- Nếu mất key bảo vệ refresh credential, hướng xử lý thường là **reauthentication**; nếu mất key duy nhất bảo vệ **draft offline chưa sync**, có thể gây mất nội dung không khôi phục được.
- Không tạo key mới rồi cố decrypt ciphertext cũ như thể cùng một khóa.

Mức bảo vệ phù hợp là một quyết định giữa **confidentiality** và **availability**; team phải có recovery policy trước khi triển khai encryption cho dữ liệu không có bản server.

### 13.5. Session generation chống callback của phiên cũ

Giả sử A có session generation 12, sau đó logout/login B với generation 13. Một callback từ request A đến sau không được đưa ghi chú A lên UI B.

```kotlin
data class SessionTicket(
    val opaqueAccountSlot: String,
    val generation: Long
)

suspend fun belongsToCurrentSession(
    captured: SessionTicket,
    provider: AuthSessionProvider
): Boolean {
    val current = provider.currentSession() ?: return false
    return current.opaqueAccountSlot ==
        captured.opaqueAccountSlot &&
        current.generation == captured.generation
}
```

Đây là **kiểm tra bổ sung**. Session có thể đổi ngay sau khi check; Repository vẫn cần kiểm soát owner ngay tại bước áp dữ liệu/Room transaction, và backend phải kiểm tra token/quyền ở thời điểm request. Không coi `generation` là một access token hoặc permission server.

### 13.6. Mô hình logout đúng

1. Ngừng cấp token cho request mới và invalidated generation.
2. Hủy/giới hạn Worker liên quan theo policy; **không tự xóa outbox pending** chỉ vì người dùng logout.
3. Xóa credential trong secret vault và thông báo backend revoke nếu hợp đồng có hỗ trợ; khi offline, không hứa revoke server ngay.
4. Ẩn/clear editor state hiện trên màn hình của account cũ.
5. Quyết định giữ hay xóa offline notes/drafts theo chính sách đã công bố; cảnh báo dữ liệu chưa đồng bộ.
6. Dọn cache attachment/temp file liên quan theo account.
7. Nếu key đã mất/invalidated, xử lý reauthentication thay vì giả vờ “đã đăng nhập”.

**Threat còn lại:** Access token có thể còn dùng được cho đến lúc hết hạn nếu chưa được backend thu hồi. Không hứa xóa local token đồng nghĩa revoke tức thì ở server.

## 14. Backup và restore phải có threat model riêng

### 14.1. Cloud backup và device transfer không giống nhau

Android có nhiều con đường chuyển dữ liệu: cloud backup và device-to-device transfer, cùng những chế độ mới tùy phiên bản Android. Với Android 12+ và target API 31+, `android:dataExtractionRules` cho phép khai báo luật cloud/transfer; trên các bản cũ dùng định dạng `full-backup-content` qua `android:fullBackupContent`.

**Không mặc định `android:allowBackup="false"` giải quyết tất cả chế độ transfer trên mọi OEM**. Tài liệu Android nêu hành vi có thể khác theo phiên bản và nhà sản xuất. Kiểm thử đúng thiết bị/OS mục tiêu.

### 14.2. Quyết định từng loại dữ liệu

| Dữ liệu | Chính sách minh họa | Trade-off |
| --- | --- | --- |
| Access/refresh credential | Không backup | Đảm bảo không restore secret sai thiết bị; cần login lại |
| Android Keystore-bound ciphertext | Exclude nếu không có recovery key | Restore không giải mã được |
| Note đã đồng bộ server | Có thể lấy lại từ backend | Nếu không backup, cần UX tải lại |
| Note/draft chưa đồng bộ | Cần phương án khôi phục có bảo vệ | Exclude tất cả có thể gây mất dữ liệu khi mất điện thoại |
| Theme/language | Có thể backup | Ít nhạy cảm |
| WorkManager outbox payload | Cùng chính sách với note nhạy cảm | Nếu mất máy trước sync, mất operation |
| Thumbnail/temp image | Thường không cần backup | Tạo lại được, giảm diện tích rò |

**Một quyết định khó:** Loại toàn bộ Room DB khỏi cloud backup có thể bảo vệ confidentiality nhưng có thể làm mất **bản nháp chưa đồng bộ** nếu người dùng mất thiết bị. Nếu cả hai yêu cầu đều cao, cân nhắc recovery do người dùng kiểm soát, backup có encryption/recovery key, hoặc sync đủ an toàn trước device transfer. Không dùng “exclude everything” như một công thức không cần đánh giá tác động.

### 14.3. XML ví dụ cho một chính sách giới hạn backup

Giả sử sản phẩm đã có cơ chế khôi phục riêng và quyết định **không backup** DB ghi chú và file session. Ví dụ này chỉ minh họa cú pháp, không phải backup policy mặc định cho mọi sản phẩm.

**AndroidManifest.xml — trích đoạn:**

```xml
<application
    android:allowBackup="true"
    android:dataExtractionRules="@xml/data_extraction_rules"
    android:fullBackupContent="@xml/backup_rules">
    <!-- các component thật của ứng dụng -->
</application>
```

**res/xml/data_extraction_rules.xml — Android 12+ theo target phù hợp:**

```xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude domain="database" path="private_notes.db"/>
        <exclude domain="sharedpref" path="session_state.xml"/>
    </cloud-backup>
    <device-transfer>
        <exclude domain="database" path="private_notes.db"/>
        <exclude domain="sharedpref" path="session_state.xml"/>
    </device-transfer>
</data-extraction-rules>
```

**res/xml/backup_rules.xml — cho hệ thống dùng full-backup-content:**

```xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude domain="database" path="private_notes.db"/>
    <exclude domain="sharedpref" path="session_state.xml"/>
</full-backup-content>
```

**Lưu ý kiểm thử quan trọng:**

- `private_notes.db` và `session_state.xml` chỉ là **tên giả định**. Phải map sang đúng file thật của Room/SharedPreferences và tất cả dữ liệu nhạy cảm liên quan.
- File DataStore có thể nằm trong `files/datastore/`, **không phải** `sharedpref`. Không loại “session_state.xml” rồi cho rằng đã loại toàn bộ token trong DataStore.
- Xác minh những file phụ liên quan SQLite WAL/SHM, nhiều database, file attachment hoặc dữ liệu ở các domain khác. Không coi một exclude rule là bằng chứng duy nhất.
- Nếu chỉ khai báo exclude cho một số file, **những file khác vẫn có thể được backup theo mặc định**. Chọn rõ các phần cho phép/không cho phép.
- Rule ví dụ **ngăn backup DB** ở cả cloud và device transfer, gây nguy cơ mất dữ liệu local-only nếu người dùng hỏng máy; chỉ áp dụng khi policy recovery đã được phê duyệt.
- Khi có mode transfer mới trên OS mới, rà soát luật tương ứng. Không suy rằng cloud + device-transfer đã bao phủ mọi kênh.
- Thư mục `noBackupFilesDir` được Android loại khỏi Auto Backup, nhưng **không tự mã hóa** nội dung. Đó là một công cụ chọn chính sách backup, không phải secure vault.

### 14.4. Ma trận kiểm chứng backup/restore

| Ca | Thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| BR01 | Backup, reinstall cùng thiết bị | Không hồi sinh token cũ trái policy |
| BR02 | Restore sang điện thoại mới | Ciphertext không có key cũ được xử lý bằng reauth/recovery, không crash |
| BR03 | Device transfer | File exclude thực sự không xuất hiện trong mode này |
| BR04 | Mất máy khi note còn offline-only | UX/cảnh báo và recovery đúng cam kết |
| BR05 | Khôi phục theme | Theme hợp lệ, không restore secret |
| BR06 | Đường từ Android 11 → Android 12+ | Cấu hình backup cho cả nhóm OS được kiểm chứng |
| BR07 | Room schema trong backup cũ | Migration có đường đi, không dùng destructive reset |
| BR08 | App thêm bảng drafts trong bản mới | Backup inventory được cập nhật, không bỏ lọt dữ liệu mới |

**Cách test:** Dùng dữ liệu canary không nhạy cảm trong môi trường phát triển/thiết bị thử nghiệm, kiểm tra output của backup/restore theo công cụ chính thức và cấu hình OS thực tế. Không đưa note/token thật vào screenshot/log/CI artifact làm bằng chứng.

## 15. Bảo vệ dữ liệu trên đường mạng và tại backend

### 15.1. HTTPS là điều kiện cần, không phải toàn bộ bảo mật

Để đồng bộ ghi chú và session token:
- Dùng HTTPS/TLS với kiểm tra certificate chain và hostname đúng.
- Không vô hiệu hostname verification hay cho phép mọi certificate chỉ để “dev test chạy”.
- Hạn chế cleartext traffic trong release; API/SDK hỗ trợ kết nối an toàn.
- Kiểm tra token ở backend; một request có token A **không** được xem tài nguyên B/N01.
- Token chỉ mang quyền thật sự cần; expiry, rotation và revoke do backend contract quyết định.
- Không ghi access token vào URL query, vì URL có thể được lưu vào log, telemetry và cache.
- Nếu HTTP client có logging interceptor, bảo đảm headers/body được redact trong **release build**.

Android Network Security Configuration có thể dùng để mô tả chính sách cleartext. Ví dụ một chính sách ngắn gọn cho ứng dụng chỉ gọi HTTPS:

**res/xml/network_security_config.xml**

```xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false"/>
</network-security-config>
```

**AndroidManifest.xml — trích đoạn:**

```xml
<application
    android:networkSecurityConfig="@xml/network_security_config">
</application>
```

Đây là **cấu hình minh họa**, cần ghép với Manifest thật, không tạo hai thẻ `application`. Trên Android 9+ khi app target phù hợp, cleartext mặc định bị giới hạn; khai báo rõ giúp giảm rủi ro regression. Trên các bản/SDK khác, kiểm tra chính sách thực tế. Cấu hình trên không làm app chống được mọi MITM nếu có trust-store compromise hoặc kiểm tra TLS sai ở nơi khác.

### 15.2. Không thêm certificate pinning chỉ để có “thêm một lớp”

Certificate pinning có thể hữu ích trong một số threat model nhưng cũng có rủi ro vận hành:
- server thay certificate/key làm app cũ không kết nối được;
- cần backup pins và chiến lược rotation;
- thiết bị offline lâu không cập nhật app có thể mất khả năng sync;
- không sửa được lỗi backend authorization;
- không thay TLS validation và không làm rủi ro mã hóa local biến mất.

Chỉ đưa pinning vào controls khi tác động/điều kiện khai thác và khả năng vận hành justify nó. Android Developers có tài liệu về `network-security-config`, trust anchors, debug overrides và pin-set.

### 15.3. Backend phải thực thi ownership

Sai về logic:

```text
GET /notes/N01?accountId=B
Authorization: Bearer token-of-A
Backend tin query accountId=B -> trả note B
```

Đúng:
- backend xác thực token A;
- xác định account/resource scope được phép theo server-side session;
- yêu cầu truy cập B/N01 từ A bị từ chối trừ khi có quyền chia sẻ hợp lệ;
- không dùng `noteId` trùng giữa A/B như ID toàn cục nếu hợp đồng không đảm bảo;
- hoạt động tạo/sửa/xóa và file attachment kiểm tra quyền ở **mỗi operation**, không chỉ list screen.

Nếu người dùng được cấp quyền share note giữa nhiều account, threat model phải bổ sung vai trò share, quyền đọc/ghi, thu hồi và liên kết file. Không mặc định mọi note riêng tư đều có cùng policy với note được chia sẻ.

### 15.4. Sync retry, outbox và payload nhạy cảm

Một operation offline `R1` có thể chứa text note, ID và base version:
- Lưu trong Room theo account và transaction cùng nội dung local.
- Không để mất `R1` chỉ vì Worker báo success chưa nhận ACK.
- Giữ `operationId` ổn định cho retry, đồng thời có server idempotency.
- Không log raw payload/headers khi gặp 401/409/412/500.
- Đảm bảo response tải cũ không ghi đè note/draft mới: compare revision, dirty/outbox guard trong Room transaction.
- Khi logout A, không cho Worker gửi R1 bằng token B.

**Phân biệt rủi ro:** Gửi operation trùng là vấn đề integrity/availability; in operation body vào log là confidentiality; dùng token sai account là spoofing/elevation; một thiết kế tốt cần nhận diện **cả ba**.

## 16. Rò dữ liệu ở UI, SystemUI, clipboard và Intents

### 16.1. Screenshot, task snapshot và screen sharing

`WindowManager.LayoutParams.FLAG_SECURE` yêu cầu Android không cho chụp nội dung window và không hiển thị window trên các bề mặt hiển thị không an toàn theo khả năng hệ điều hành. Nó hữu ích cho màn hình có token/ghi chú rất nhạy cảm.

Trích đoạn trong Activity/luồng điều phối window:

```kotlin
import android.view.WindowManager

fun android.app.Activity.protectSensitiveWindow() {
    window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
}

fun android.app.Activity.allowNormalWindowCapture() {
    window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
}
```

**Giới hạn quan trọng:**
- Cờ áp cho **window**, không cho một `Text` riêng lẻ. Nếu nhiều màn hình Compose cùng Activity, việc clear trong một composable có thể vô tình bỏ bảo vệ của màn khác; quản lý tập trung theo screen/navigation sensitivity.
- Hệ thống và thiết bị có khác biệt; cần test screenshot, Recents và screen sharing ở các Android versions/OEM đại diện.
- Không thể ngăn người khác dùng một camera vật lý chụp màn hình đã hiển thị hoặc người được quyền xem tự chép nội dung.
- Có thể ảnh hưởng người dùng cần ghi hình để hỗ trợ, accessibility và quy trình báo lỗi. Nên cân nhắc lựa chọn/cảnh báo theo mức độ dữ liệu và policy.

**Threat model đúng:** `FLAG_SECURE` chỉ giảm một số đường rò thông qua capture/system surfaces, không thay encryption, session check và cấm log nội dung.

### 16.2. Notification ở màn hình khóa

Thông báo kiểu:

```text
Đồng bộ hoàn tất: "Kế hoạch học Kotlin và Room"
```

có thể lộ **title note** dù người xem chưa mở app. Mẫu an toàn hơn:

```text
Sổ tay: Đã đồng bộ dữ liệu của bạn
```

Nếu dùng Android notification API/`NotificationCompat`, chọn `VISIBILITY_PRIVATE` hoặc `VISIBILITY_SECRET` theo yêu cầu. `PRIVATE` ẩn nội dung nhạy cảm trong những tình huống lock screen không tin cậy theo semantics hệ thống; `SECRET` hạn chế cả sự hiện diện của notification trong tình huống không tin cậy. Người dùng và phiên bản OS có thể có cài đặt riêng.

**Không chỉ dựa vào visibility.** Hãy đặt **contentTitle/contentText ngay từ đầu không chứa title/body/secret**, vì thông báo vẫn có thể hiện trong notification shade sau khi mở khóa, trên thiết bị đồng bộ hóa hoặc qua đường khác. Dùng `setPublicVersion` nếu cần một bản public khác, nhưng tránh nhét dữ liệu nhạy cảm vào public text.

### 16.3. Clipboard không phải kho dữ liệu riêng của ứng dụng

Khi người dùng chọn Copy note:
- Clipboard thuộc một dịch vụ hệ thống có khả năng tương tác nhiều ứng dụng theo phiên bản Android và policy.
- Ứng dụng không thể hứa dữ liệu copy sẽ không bị người dùng paste sang app khác.
- Android có cờ `ClipDescription.EXTRA_IS_SENSITIVE` / tên string tương thích để hạn chế preview nhạy cảm ở giao diện clipboard/keyboard trên các phiên bản hỗ trợ.
- **Sensitive flag giảm một đường hiển thị**, không mã hóa clipboard và không biến copy thành một hành vi không thể trích xuất.
- Cân nhắc cảnh báo hoặc hạn chế “Copy all” với loại dữ liệu cực kỳ nhạy cảm theo yêu cầu sản phẩm; đừng cấm sao chép vô cớ nếu đó là chức năng người dùng thực sự cần.

### 16.4. Intents, exported components và deep links

Một entry point dễ bị bỏ quên:

```xml
<!-- Internal Activity: không cho app khác gọi trực tiếp. -->
<activity
    android:name=".InternalNoteActivity"
    android:exported="false"/>
```

Với một Activity phải `exported=true` để nhận app links/deep links:
1. Validate URI scheme/host/path và tham số, không coi URI là quyền.
2. Không tin `accountId`, `noteId`, nested Intent hoặc parcelable do app khác gửi.
3. Yêu cầu session hợp lệ trước khi mở ghi chú, kiểm tra owner tại Repository/backend.
4. Không khởi chạy nested Intent lấy từ extras một cách vô điều kiện; đó có thể là **intent redirection**.
5. Không chuyển bearer token/title/body vào Intent extras chỉ để một màn hình trong app đọc thuận tiện khi có thể truyền ID và đọc Room.
6. Thử các payload không có ID, ID của B khi login A, malformed URI, path traversal-like input, và nested Intents.

Một exported Activity không nhất thiết là lỗ hổng; rủi ro xuất hiện khi nó **bỏ qua xác thực/ủy quyền hoặc xử lý input không đáng tin**.

### 16.5. File attachments và FileProvider

Với ảnh/pdf đính kèm:
- lưu trong app-specific private storage khi không cần chia sẻ;
- nếu cần share ra app khác, dùng `FileProvider` hoặc cơ chế URI grant phù hợp, không dùng `file://` path tùy ý;
- cấp quyền đọc **đúng URI, đúng thời điểm và đúng người nhận**, không để provider xuất toàn bộ thư mục notes;
- đặt attachment name/metadata tránh chứa secret hoặc title nếu không cần;
- cleanup temporary share files theo retention;
- không coi một share URI là token vĩnh viễn, và test hủy/revoke permission theo contract.

Nếu share tính năng được bổ sung sau khi threat model đã viết, bắt buộc cập nhật **TB10** và thêm tests mới. Đó là một **thay đổi kiến trúc**, không chỉ thêm nút Share.

## 17. WorkManager và thông tin phiên: tín hiệu không mang bí mật

### 17.1. Vì sao không để token trong WorkManager Data?

`WorkManager Data` được lưu trong WorkManager database và có giới hạn kích thước; nó được thiết kế để truyền tham số công việc, **không phải secret vault**.

Sai:

```kotlin
// KHÔNG làm trong production:
val data = androidx.work.workDataOf(
    "bearer_token" to accessToken,
    "note_body" to draftBody,
    "operation_json" to fullOutboxPayload
)
```

Đúng hơn:
 
```kotlin
val data = androidx.work.workDataOf(
    "account_slot" to opaqueAccountSlot
)
```

Worker lấy account scope, đọc outbox từ Room và lấy credential đúng account từ session provider **khi chuẩn bị gửi**. `opaqueAccountSlot` ở đây là ID cục bộ không chứa email/token/PII trực tiếp; không có nghĩa nó tự xác thực quyền.

### 17.2. Coordinator xác nhận owner ở tầng ứng dụng

Ví dụ contract:

```kotlin
package com.example.secure.sync

data class PendingOperation(
    val operationId: String,
    val opaqueAccountSlot: String,
    val noteId: String
)

interface OutboxReader {
    suspend fun nextPending(
        opaqueAccountSlot: String
    ): PendingOperation?
}

interface AuthorizedSender {
    suspend fun send(
        operation: PendingOperation,
        accessToken: String
    )
}

class ScopedSyncGate(
    private val sessions: AuthSessionProvider,
    private val outbox: OutboxReader,
    private val sender: AuthorizedSender
) {
    suspend fun sendOne(
        requestedAccountSlot: String
    ): Boolean {
        val session = sessions.currentSession() ?: return false
        if (session.opaqueAccountSlot != requestedAccountSlot) {
            return false
        }

        val operation = outbox.nextPending(requestedAccountSlot)
            ?: return false

        if (operation.opaqueAccountSlot != requestedAccountSlot) {
            return false
        }

        val token = sessions.accessTokenFor(requestedAccountSlot)
            ?: return false

        val stillCurrent = sessions.currentSession() ?: return false
        if (stillCurrent != session) {
            return false
        }

        sender.send(operation, token)
        return true
    }
}
```

**Đây chỉ là cổng kiểm tra phạm vi trước khi gửi, không phải worker hoàn chỉnh.** Cần import `AuthSessionProvider` từ phần session và implementation thật của OutboxReader/Sender. Trong production, xử lý cancellation, retry/HTTP status, idempotency, per-note ordering, ACK transaction và account logout trong lúc gửi. Session có thể đổi ngay sau check: token còn được server kiểm tra và API phải từ chối owner sai. `true` nghĩa request đã được gọi trong ví dụ, **không phải server đã ACK**.

### 17.3. Unique work giúp gì cho threat model?

Một work name ổn định theo queue làm giảm duplicate Workers khi người dùng sửa nhiều lần. Nhưng:
- `enqueueUniqueWork(KEEP)` không làm HTTP “exactly once”;
- một tên chung `notes-sync` cho A và B có thể làm bỏ trigger của B nếu Worker chỉ xử lý A;
- tên theo account có thể rò accountId trong WorkManager metadata nếu dùng email/PII thật;
- `KEEP` có cửa sổ bỏ wake-up ở cuối Worker; pending operation phải được giữ trong Room và có recovery trigger;
- periodic worker và one-time worker tên khác nhau vẫn có thể gửi cùng outbox nếu không có lease/claim/protocol chung.

**Kết luận:** Bảo mật và độ tin cậy của đồng bộ nằm ở **auth scope + durable outbox + backend authorization + retry/idempotency + conflict policy**, không nằm ở riêng một work policy.

### 17.4. Thử đổi account trong lúc Worker đang chạy

Kịch bản kiểm thử:

```text
T0  A đăng nhập, R1 của A đang PENDING
T1  Worker A bắt đầu, đọc owner=A
T2  Người dùng logout A, login B
T3  Worker chuẩn bị lấy credential để gửi R1
T4  Session provider xác nhận không còn credential A hợp lệ
T5  Không có HTTP request của R1 bằng token B
T6  R1 vẫn trong Room theo policy và chờ khi A trở lại
```

Trong mô hình nhiều account có session riêng đồng thời, quy tắc “chỉ gửi khi account đang active” có thể thay bằng “chỉ gửi khi còn credential được phép của **đúng account operation**”, nếu product đã thiết kế session isolation đúng. Điều bắt buộc là **không dùng credential B cho operation A**.

## 18. Logs, crash reports, analytics và SDK bên thứ ba

### 18.1. Thứ không nên có trong telemetry

Không gửi vào log/crash/analytics dưới dạng raw:
- note title/body, draft text, attachment bytes;
- Authorization header, access/refresh token, API key;
- full HTTP request/response khi endpoint chứa nội dung ghi chú;
- full data class `toString()` chứa sensitive fields;
- full URI chia sẻ nếu nó mang secret/grant;
- account ID/email không cần thiết;
- Room dump, SQL query với bind values nhạy cảm;
- WorkManager Data chứa payload;
- exception message từ SDK nếu nó đã nhúng request.

Android docs khuyến nghị tránh log dữ liệu riêng tư ra `logcat` trên bản release. Không giả định hệ thống log hiện đại cho phép **mọi app thường** đọc hết logcat; threat actor cần năng lực phù hợp. Dù vậy, log có thể bị đưa vào bugreport, công cụ phát triển, SDK hoặc thiết bị có quyền cao, nên **giảm dữ liệu log vẫn quan trọng**.

### 18.2. Log metadata an toàn hơn raw payload

Sai:

```kotlin
// SAI: operation có thể bao gồm body/secret.
android.util.Log.e(
    "Sync",
    "Không gửi được: operation=$operation token=$accessToken"
)
```

Một event chẩn đoán theo allowlist:

```kotlin
data class SyncDiagnostic(
    val eventCode: String,
    val operationType: String,
    val httpStatusBucket: String
)

fun errorToDiagnostic(
    operationType: String,
    statusCode: Int?
): SyncDiagnostic = SyncDiagnostic(
    eventCode = "sync_failed",
    operationType = when (operationType) {
        "UPSERT", "DELETE" -> operationType
        else -> "OTHER"
    },
    httpStatusBucket = when (statusCode) {
        null -> "NETWORK_OR_UNKNOWN"
        in 400..499 -> "CLIENT_ERROR"
        in 500..599 -> "SERVER_ERROR"
        else -> "OTHER"
    }
)
```

Chỉ log các **giá trị do code định nghĩa/allowlist** và tổng hợp không định danh khi đủ nhu cầu. Thậm chí operationId có thể liên kết được với một người dùng khi kết hợp nguồn dữ liệu khác, nên không mặc định mọi ID là vô hại.

### 18.3. HTTP logging interceptor

Với Retrofit/OkHttp, bật `HttpLoggingInterceptor.Level.BODY` trong release có thể ghi cả note body, cookies, auth headers và response lỗi. Thiết kế đúng:
- không bật BODY/HEADERS mức nhạy cảm trong release;
- dùng redaction nếu cần metadata header;
- tách cấu hình debug khỏi release;
- kiểm tra lỗi HTTP có chứa request payload trong exception message hay không;
- rà soát những SDK tự thêm network interceptors;
- test bằng token/note **canary giả** để tìm dấu vết trong log/crash report.

Không coi R8/obfuscation là giải pháp chính cho log nhạy cảm; rủi ro nằm ở dữ liệu được gửi ra hệ thống logging.

### 18.4. Crash reports và analytics có thể trở thành dữ liệu cá nhân

Một SDK crash có thể thu thập stack trace, breadcrumbs, screen names, custom keys và user identifiers. Cần:
1. Có danh sách field được phép.
2. Tắt hoặc redact custom key chứa note/draft/session.
3. Có chính sách retention và quyền truy cập phù hợp.
4. Không dùng note title/body làm “screen name”.
5. Kiểm tra network calls của SDK và bản build release.
6. Đối chiếu Data safety disclosure/consent policy của sản phẩm nếu áp dụng.
7. Đảm bảo test data không đi vào production analytics.

### 18.5. Kiểm soát rò qua lỗi/tình huống bất thường

Khi Room migration lỗi, WorkManager retry hoặc API 412:
- UI chỉ nên hiển thị thông điệp có thể hiểu, không có raw SQL dump/token;
- support logs chỉ giữ mã lỗi, schema version, step code, trạng thái mạng theo allowlist;
- nếu cần xuất chẩn đoán chi tiết, có luồng người dùng đồng ý, giới hạn phạm vi, lọc dữ liệu và đặt expiration;
- không gửi toàn bộ database note “để dễ debug” mặc định;
- khi có rò token, quy trình phải có revoke/rotate thay vì chỉ xóa dòng log ở client.

## 19. Chuyển threat model thành kiểm thử có bằng chứng

Không có test nào chứng minh “ứng dụng bảo mật tuyệt đối”. Mỗi test chỉ kiểm tra **một giả định hoặc một bất biến cụ thể** trong môi trường xác định.

### 19.1. Phân lớp kiểm thử

| Lớp | Ví dụ test | Chứng minh gì |
| --- | --- | --- |
| Unit / pure Kotlin | `SessionTicket`, risk score, redaction mapping | Quy tắc logic không phụ thuộc Android |
| Room instrumented | Account isolation A/N01, B/N01; draft isolation | SQL do Room sinh, dữ liệu trong SQLite thật |
| ViewModel/Compose | Chuyển A → B khi draft A còn mở | Không rò state trên UI sau session change |
| WorkManager integration | Worker A đang chờ, người dùng login B | Không gửi R1 với credential B |
| Network/mock backend | Token A truy cập B/N01 bị từ chối | Backend authorization contract |
| Restore/device test | File backup, Keystore key invalidated | Hành vi OS thực, recovery UX |
| Release canary scan | Crash/log/analytics có token giả không | Redaction cấu hình ở đúng build |
| Manual adversarial tests | Deep link forged, share URI, screenshot | Entry points và user-visible surfaces |

### 19.2. Room database chỉ dành cho test

Code Room giả định ở mục 11–12 có thể gộp thành một database demo:

```kotlin
package com.example.secure.notes

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        NoteDraftEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class RiskNotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun draftDao(): DraftDao
}
```

Đây là **database cho project học tập mới**. Nếu ứng dụng thực tế đã có Room schema, không copy `version=1` đè lên version hiện tại; phải viết migration, giữ dữ liệu chưa sync và kiểm thử chuyển đổi.

### 19.3. Kiểm thử ghi chú và bản nháp không bị trộn tài khoản

Tạo `src/androidTest/java/com/example/secure/notes/AccountIsolationTest.kt`:

```kotlin
package com.example.secure.notes

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class AccountIsolationTest {
    private lateinit var db: RiskNotesDatabase
    private lateinit var notes: NoteDao
    private lateinit var drafts: DraftDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        db = Room.inMemoryDatabaseBuilder(
            context, RiskNotesDatabase::class.java
        ).build()

        notes = db.noteDao()
        drafts = db.draftDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun sameNoteIdInAAndBDoesNotLeakAcrossAccounts() = runTest {
        notes.insertNote(
            NoteEntity(
                accountId = "A",
                noteId = "N01",
                title = "Ghi chú A",
                body = "Kế hoạch học Kotlin",
                updatedAtEpochMs = 1_000L
            )
        )
        notes.insertNote(
            NoteEntity(
                accountId = "B",
                noteId = "N01",
                title = "Ghi chú B",
                body = "Ghi chú cá nhân B",
                updatedAtEpochMs = 2_000L
            )
        )

        assertEquals(
            listOf("Kế hoạch học Kotlin"),
            notes.observeNotes("A").first().map { it.body }
        )
        assertEquals(
            listOf("Ghi chú cá nhân B"),
            notes.observeNotes("B").first().map { it.body }
        )

        assertEquals(
            1,
            notes.updateNoteText(
                accountId = "A",
                noteId = "N01",
                title = "Đã sửa A",
                body = "Phiên bản mới A",
                updatedAt = 3_000L
            )
        )

        assertEquals("Phiên bản mới A", notes.getNote("A", "N01")?.body)
        assertEquals("Ghi chú cá nhân B", notes.getNote("B", "N01")?.body)
    }

    @Test
    fun draftOfAIsNotReturnedForB() = runTest {
        drafts.replaceDraft(
            NoteDraftEntity(
                accountId = "A",
                noteId = "N01",
                draftTitle = "Bản nháp A",
                draftBody = "Kế hoạch học Kotlin và Room",
                lastEditedEpochMs = 1_000L
            )
        )

        assertEquals(
            "Kế hoạch học Kotlin và Room",
            drafts.getDraft("A", "N01")?.draftBody
        )
        assertNull(drafts.getDraft("B", "N01"))
    }

    @Test
    fun draftRetentionDeletesOnlyTargetAccount() = runTest {
        drafts.replaceDraft(
            NoteDraftEntity(
                "A", "N01", "Cũ A", "Draft A cũ", 1_000L
            )
        )
        drafts.replaceDraft(
            NoteDraftEntity(
                "A", "N02", "Mới A", "Draft A mới", 2_000L
            )
        )
        drafts.replaceDraft(
            NoteDraftEntity(
                "B", "N01", "Cũ B", "Draft B", 1_000L
            )
        )

        // cutoff=1500ms: chỉ hàng A/N01 cũ hơn ngưỡng.
        assertEquals(
            1,
            drafts.deleteExpired(
                accountId = "A",
                cutoffEpochMs = 1_500L
            )
        )

        assertNull(drafts.getDraft("A", "N01"))
        assertEquals("Draft A mới", drafts.getDraft("A", "N02")?.draftBody)
        assertEquals("Draft B", drafts.getDraft("B", "N01")?.draftBody)
    }
}
```

**Điều test đã kiểm tra:** Query theo owner, cập nhật theo owner và retention draft không chạm dữ liệu B. Nó **không chứng minh** ciphertext được mã hóa, session token không xuất log, backend đã kiểm tra quyền hoặc UI không render cache A — đó là những test khác.

### 19.4. Kiểm thử SessionGate từ chối work sai account

Giả sử code `ScopedSyncGate` ở mục 17 nằm trong package `com.example.secure.sync`. Test logic với fake dependencies:

```kotlin
package com.example.secure.sync

import com.example.secure.session.AuthSessionProvider
import com.example.secure.session.SessionContext
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class SessionGateTest {
    private class FakeSessionProvider(
        var current: SessionContext?
    ) : AuthSessionProvider {
        override suspend fun currentSession(): SessionContext? =
            current

        override suspend fun accessTokenFor(
            opaqueAccountSlot: String
        ): String? =
            if (current?.opaqueAccountSlot == opaqueAccountSlot) {
                "test-token"  // Can be used only with a fake sender.
            } else {
                null
            }
    }

    @Test
    fun pendingOperationOfAIsNotSentWithSessionB() = runTest {
        val auth = FakeSessionProvider(
            SessionContext(
                opaqueAccountSlot = "B",
                generation = 13L,
                expiresAtEpochMs = 10_000L
            )
        )

        var sentCount = 0

        val outbox = object : OutboxReader {
            override suspend fun nextPending(
                opaqueAccountSlot: String
            ): PendingOperation? =
                PendingOperation(
                    operationId = "R1",
                    opaqueAccountSlot = "A",
                    noteId = "N01"
                )
        }

        val sender = object : AuthorizedSender {
            override suspend fun send(
                operation: PendingOperation,
                accessToken: String
            ) {
                sentCount++
            }
        }

        val gate = ScopedSyncGate(auth, outbox, sender)

        assertFalse(gate.sendOne("A"))
        assertEquals(0, sentCount)
    }
}
```

**Giới hạn:** Fake session kiểm tra logic client, **không phải** một test của backend. Token fake không cấp quyền gì; cần contract/integration test xác minh backend từ chối việc dùng token A với note chỉ thuộc B.

### 19.5. Canary negative test cho log và crash reporting

Chuẩn bị hai chuỗi **không phải secret thật**:

```text
CANARY_NOTE_7C4D9_EVAL_ONLY
CANARY_TOKEN_91BE2_TEST_ONLY
```

Quy trình:
1. Cho test account dùng note body và token giả đúng hai canary.
2. Build **release-like** (cấu hình logger/crash SDK gần giống sản phẩm thật).
3. Gây lỗi API 401, timeout, Room constraint và worker retry.
4. Thu thập **logcat/test diagnostics/crash payload** trong môi trường kiểm soát.
5. Tìm hai canary; **không được xuất hiện** trong các vùng telemetry/log mà threat model đã đặt ngoài mục đích.
6. Kiểm tra thêm email/accountId, Authorization header, base64/URL-encoded payload nếu serializer/interceptor có biến đổi.
7. Lưu **kết quả PASS/FAIL** và metadata test, không đính kèm raw token hoặc dữ liệu người dùng thật vào báo cáo.

Một test kiểu `assertFalse(log.contains(canary))` chỉ có giá trị nếu bạn đã xác nhận **đúng nguồn log/crash payload** được kiểm tra. Scan mỗi Logcat nhưng bỏ qua SDK đã upload dữ liệu lên cloud sẽ cho cảm giác an toàn sai.

### 19.6. Kiểm thử Compose/UI và screenshot

Các ca bắt buộc:
- A/N01 draft D01 đang mở → đổi B → màn B không hiển thị D01.
- A/N01 draft chưa lưu → Activity recreate → dữ liệu được giữ/không giữ **đúng policy**, không tự chuyển chủ sở hữu.
- Màn riêng tư có `FLAG_SECURE` → screenshot và Recents theo thiết bị mục tiêu không lộ content ngoài ý định.
- Notification khi màn khóa → không có title/body note dù người dùng chưa unlock.
- Clipboard copy → OS-sensitive flag và UX phù hợp, không tuyên bố tuyệt đối.
- Share URI → đúng file được share, không lộ toàn bộ thư mục attachment.
- Deep link chứa `account=B` trong lúc đang login A → bị xác minh/quyền hoặc từ chối theo policy.
- Logout A khi WorkManager có R1 → không thấy API request gửi R1 với credential B.

### 19.7. Ma trận kiểm thử rủi ro gắn với mã

| Test ID | Risk ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- | --- |
| SEC01 | R01 | A/B cùng N01, query owner | Không trộn note |
| SEC02 | R10 | Draft A tồn tại, B login | B không nhận D01 |
| SEC03 | R02 | Log lỗi HTTP với canary | Không log token/body |
| SEC04 | R03 | Restore sang thiết bị thiếu Keystore key | Recovery/reauth, không crash loop |
| SEC05 | R04 | Intent giả mạo account B | Không mở note B không được phép |
| SEC06 | R05 | Màn khóa + notification | Không lộ title/body |
| SEC07 | R06 | WorkManager input/progress/output | Không chứa token/payload |
| SEC08 | R07 | Logout trước Worker send | Không dùng credential cũ/sai owner |
| SEC09 | R08 | Draft chưa sync, policy cleanup | Không xóa ngoài policy; có cảnh báo |
| SEC10 | R09 | Server GET cũ đến sau local edit | Room giữ local pending, outbox còn |
| SEC11 | R01 | Token A truy cập B/N01 trên backend | Server từ chối |
| SEC12 | R03 | Android 11 và 12+ backup modes | Rules match expected files |
| SEC13 | R02 | Release build với crash SDK | Canary không đi vào report |
| SEC14 | R05 | Màn hình trong Recents/casting | Đúng capture policy |
| SEC15 | R04 | FileProvider grant/deep link | Quyền chia sẻ được giới hạn |
| SEC16 | R07 | Token expired/revoked | Reauth hợp lý, UI không tin boolean local |

### 19.8. Kiểm thử quy tắc xóa dữ liệu

“Xóa ghi chú” có thể bao gồm:
- Xóa/đánh tombstone trong Room để không xuất hiện lại khi sync.
- Xóa/sửa outbox theo trình tự server contract, không làm mất operation đang gửi.
- Xóa draft liên quan theo user intent.
- Xóa attachment/cache đã không cần.
- Gửi yêu cầu server delete và theo dõi ACK.
- Có chính sách retention/backup và crash reports riêng.

Test phải phân biệt **xóa khỏi UI** với **đã xóa khỏi server**, và **đã xóa dữ liệu hiện hành** với **đã xóa khỏi bản backup/analytics theo thời hạn retention**. Không hứa delete ngay ở tất cả hệ thống nếu chưa có contract và khả năng thực hiện.

## 20. Khi mô hình phát hiện rủi ro: đưa vào quy trình xử lý

### 20.1. Các trạng thái phù hợp cho một threat record

```text
DISCOVERED
   |
   v
TRIAGED ----> OUT_OF_SCOPE (có lý do)
   |
   v
MITIGATION_PLANNED
   |
   v
IMPLEMENTED
   |
   v
VERIFIED  ---> RISK_ACCEPTED (có chủ sở hữu và thời hạn review)
   |
   +------> FOLLOW_UP (còn residual risk vượt ngưỡng)
```

Một risk không nên đóng chỉ vì developer đã merge PR. Cần:
- bằng chứng review/test thực tế;
- owner phê duyệt residual risk;
- ngày hoặc điều kiện xem xét lại;
- reference tới issue/test và phạm vi release;
- ghi rõ giả định nào chưa được xác minh.

### 20.2. Threat model không phải tài liệu viết một lần

Cập nhật khi có thay đổi:
- thêm login bằng passkey/social, thêm account switch;
- thêm bảng Room/outbox/FTS/draft autosave;
- thêm SDK crash, analytics, ads hoặc image loader;
- đổi domain API, auth/refresh token, backend shared notes;
- bật backup, chuyển thiết bị, cross-platform transfer;
- thêm share/export/file provider/deep link;
- nâng targetSdk, WorkManager, AndroidX Security hoặc thay crypto;
- dùng multi-window, đồng bộ trên nhiều thiết bị;
- thay đổi chính sách retention, quyền người dùng hoặc yêu cầu pháp lý.

Mỗi thay đổi có thể thêm **asset, data flow hoặc trust boundary** mới. Một bảng risk register chỉ có giá trị khi phản ánh kiến trúc đang chạy.

### 20.3. Incident response khi phát hiện rò token hoặc note

Ví dụ phát hiện crash SDK đã nhận Authorization header:
1. **Xác minh phạm vi** trong môi trường được phép: SDK nào, trường nào, bản app nào, thời gian, tài khoản bị ảnh hưởng.
2. Ngừng gửi dữ liệu mới bằng cách disable/redact logging/SDK path theo phương án giảm thiểu.
3. Xem xét revoke/rotate credential cùng backend, đánh giá phiên còn hiệu lực.
4. Phối hợp với người chịu trách nhiệm bảo mật/quyền riêng tư về thông báo, retention/deletion và yêu cầu pháp lý theo nơi hoạt động.
5. Cung cấp bản vá qua kênh phát hành phù hợp; kiểm tra telemetry tiếp tục không chứa dữ liệu canary.
6. Ghi postmortem kỹ thuật, test hồi quy và cập nhật threat model/Risk R02.

Nếu là lỗi truy cập sai tài khoản (R01), cần điều tra authorization phía server và phạm vi dữ liệu đã truy cập, không chỉ xóa Room cache rồi xem là xong.

**Không log thêm secret để điều tra secret leak.** Thu thập chứng cứ theo quy trình hạn chế quyền, redaction và retention.

### 20.4. Hai loại sự cố cần cách ưu tiên khác

| Sự cố | Ưu tiên | Đừng sửa bằng |
| --- | --- | --- |
| A truy cập note của B | Kiểm tra quyền và ngăn rò tại backend/client, incident response | Chỉ thêm `FLAG_SECURE` |
| Token vào crash report | Chặn log/upload, revoke token, vendor data handling | Chỉ đặt Room trong internal storage |
| Draft mất sau key invalidated | Recovery UX, thiết kế key/backup và tính sẵn sàng | Chỉ thêm mã hóa mạnh hơn |
| Worker gửi R1 lặp | Idempotency, outbox ACK, retry protocol | Chỉ dùng `enqueueUniqueWork(KEEP)` |
| Note xóa rồi sống lại | Tombstone, server change feed và merge policy | Chỉ ẩn note bằng UI flag |
| Wrong-data restore giữa thiết bị | Backup rules, owner mapping, schema/Keystore recovery | Chỉ giảm thời gian token expiry |

## 21. Checklist trước khi phát hành lên Google Play

### 21.1. Release gate kỹ thuật

| Gate | Bằng chứng tối thiểu |
| --- | --- |
| **Inventory** | Có danh sách note/draft/session/outbox/cache/attachment/SDK data |
| **Data flow** | DFD và trust boundaries đã được nhóm duyệt |
| **Identity** | A/B account isolation tests, server-side authorization tests |
| **Local storage** | File owner/private storage, encryption decision và recovery |
| **Backup** | Cloud + device transfer rules được kiểm tra trên OS mục tiêu |
| **Session** | Token không nằm trong log, Work Data, URL/Intent; expiry/logout/revoke tested |
| **Draft UX** | Retention, autosave và đổi account không làm lộ/mất ngoài policy |
| **Network** | TLS/cleartext policy, HTTP logging redaction, no relaxed TLS in release |
| **System surfaces** | Notification/capture/clipboard/deep link/file share tests |
| **Worker** | Account-scoped outbox, retry cùng operation ID, không sai credential |
| **Dependencies** | SDK permissions, telemetry, data collection và retention reviewed |
| **Observability** | Test canary scan crash logs ở release-like build |
| **Privacy** | User-facing explanation và delete/export policy nhất quán với hành vi |
| **Risk register** | Risk còn cao có owner/mitigation/decision rõ |
| **Release** | Staged rollout, theo dõi an toàn, phương án rollback ứng dụng và migration |

### 21.2. Data safety và SDK của Google Play

Google Play yêu cầu bản kê khai **Data safety** phản ánh dữ liệu ứng dụng **thu thập, dùng và chia sẻ**, bao gồm dữ liệu do SDK bên thứ ba xử lý. Một dữ liệu chỉ ở Room trên máy và dữ liệu được app gửi lên backend/crash SDK có thể được phân loại khác nhau theo chính sách khai báo; không đoán dựa trên cảm giác “app chỉ để ghi chú”.

Các bước:
1. Liệt kê mọi SDK có network transmission và mục đích thu thập.
2. Kiểm tra field nào rời thiết bị, khi nào, có mã hóa truyền tải hay không.
3. Phân biệt SDK vendor/service provider và việc chia sẻ theo hướng dẫn Play.
4. Đối chiếu với privacy policy và thông tin giải thích trong app.
5. Cập nhật kê khai khi thêm analytics, crash reporting, upload attachment hoặc share.
6. Không khai “không thu thập dữ liệu” nếu code/SDK thực sự gửi user data đi.

**Lưu ý:** Đây là hướng dẫn kỹ thuật rà soát, không thay lời tư vấn pháp lý. Chính sách Play thay đổi theo thời gian và loại app; trước phát hành phải đọc tài liệu hiện hành và dữ liệu thực của build được phát hành.

### 21.3. Staged rollout và vận hành

Trong rollout:
- theo dõi lỗi login/refresh, Room open/decrypt, backup restore và Worker;
- không thu raw note/secret vào monitoring chỉ vì cần debug;
- theo dõi số sự kiện access denied, restore failures và pending operation count bằng metadata an toàn;
- có phương án ngăn telemetry leak nhanh (configuration/feature flag phù hợp);
- không tự rollback database schema bằng cài APK cũ nếu schema đã migrate sang version cao hơn;
- không xóa DB của người dùng để chữa lỗi mở app mà chưa có kế hoạch recovery.

Một bài threat modeling được coi là **thành công** khi nhóm biết phải dừng release ở đâu, kiểm tra gì và xử lý ai chịu trách nhiệm — không phải khi tài liệu có nhiều thuật ngữ.

## 22. Bài thực hành: tự lập threat model cho ứng dụng sổ tay

### 22.1. Đề bài và phạm vi

Bạn là Android developer trong nhóm làm ứng dụng **Sổ tay học Android**. App hỗ trợ:
- Compose hiển thị và sửa note;
- Room lưu notes, drafts và outbox trên thiết bị;
- ViewModel/StateFlow quản lý UI;
- WorkManager gửi pending operations qua HTTPS;
- đăng nhập/đăng xuất và đổi account;
- crash reports/analytics do nhóm tích hợp;
- backup/restore theo Android và cấu hình release.

**Dữ kiện thực hành được cung cấp riêng cho bài:**

| Mã | Giá trị giả định |
| --- | --- |
| Account A | `A` |
| Account B | `B` |
| Note A/N01 | `title="Kotlin"`, `body="Kế hoạch học Kotlin"` |
| Note B/N01 | `title="Riêng B"`, `body="Ghi chú cá nhân B"` |
| Draft A/N01 | `D01: body="Kế hoạch học Kotlin và Room"` |
| Pending operation | `R1: accountId=A, noteId=N01, state=PENDING` |
| Session A | `S1: access token còn hiệu lực trong một khoảng ngắn` |
| UI hiện tại | Người dùng A đang mở form sửa N01 |
| Logging hiện tại | Giả định có một interceptor chưa được review |
| Backup hiện tại | **UNKNOWN** — cần kiểm tra cấu hình dự án, không giả định đã an toàn |
| Mức độ rủi ro | Sử dụng P/I 1–5 như mục 9 |

Không cần tạo token thật hoặc hệ thống backend thật để làm bài. Những ca mở rộng ở dưới **độc lập** nếu không ghi rõ phải liên kết.

### 22.2. Phần A — tài sản, mục tiêu và ranh giới

1. Liệt kê ít nhất **10 tài sản**, bao gồm note, draft, outbox, access token, refresh token, account metadata, backup, notification, log và attachment.
2. Với mỗi tài sản, ghi nơi phát sinh, nơi lưu, thành phần có quyền xử lý, độ nhạy cảm và retention dự kiến.
3. Vẽ DFD thể hiện ít nhất **Compose → ViewModel → Repository → Room → WorkManager → HTTPS → API server**.
4. Thêm ít nhất **5 trust boundaries**, trong đó bắt buộc có account A/B, app/OS, app/backend, app/SDK bên thứ ba, device/backup.
5. Xác định mỗi dữ liệu vượt boundary có được sử dụng đúng mục đích hay không.
6. Ghi ít nhất ba **giả định chưa xác minh**, ví dụ “crash SDK không log body” hoặc “cloud backup excludes token”. Đánh dấu UNKNOWN, không đổi thành PASS tùy tiện.

### 22.3. Phần B — STRIDE và sáu tình huống

Viết ít nhất sáu threat scenarios riêng:
- **S:** Worker R1 thuộc A nhưng token của B đang active.
- **T:** Server response cũ hoặc editor stale ghi đè ghi chú mới.
- **R:** Không có metadata ACK cho operation R1, người dùng tranh cãi thao tác đã đến server hay chưa.
- **I:** Access token/note body bị log bởi HTTP interceptor hoặc crash SDK.
- **D:** Thiết bị mới restore ciphertext note không có key cũ, app không mở dữ liệu được.
- **E:** Exported Activity nhận deep link B/N01 rồi bỏ qua authorization.

Với mỗi threat phải chỉ rõ:
1. tài sản và owner;
2. data flow/entry point;
3. threat actor + năng lực;
4. điều kiện để threat xảy ra;
5. impact với người dùng;
6. control hiện có (nếu chưa xác minh ghi UNKNOWN);
7. đề xuất một prevention, một detection và một recovery;
8. test hoặc bằng chứng chấp nhận được.

**Không gộp “Token leak” và “Mất draft vì key” làm một risk**: một cái là confidentiality, một cái chủ yếu là availability; phương án và owner khác nhau.

### 22.4. Phần C — chấm điểm và ưu tiên

Áp dụng phương pháp `Risk=P×I` như mục 9. Đối với bài này, **giá trị giả định đầu vào** cho sáu threat tương ứng là:

| Threat | P gốc | I gốc | Điểm cần tính |
| --- | ---: | ---: | ---: |
| S — sai account khi sync | 3 | 5 | ? |
| T — stale overwrite | 3 | 4 | ? |
| R — thiếu ACK metadata | 2 | 3 | ? |
| I — token/body trong crash log | 3 | 5 | ? |
| D — restore thiếu key | 4 | 4 | ? |
| E — deep link bypass | 3 | 5 | ? |

Yêu cầu:
1. Tính điểm và phân loại theo ngưỡng đã công bố.
2. Chọn **hai rủi ro ưu tiên nhất** và giải thích ngoài điểm số nếu có nhiều risk cùng điểm.
3. Đề xuất residual P/I sau kiểm soát, nhưng phải ghi **giả định để P thực sự giảm**.
4. Đề xuất owner, kiểm thử và release gate.
5. Viết lý do chấp nhận hoặc không chấp nhận residual risk, không tự ghi “đã an toàn” chỉ vì đã có mã.

### 22.5. Phần D — viết kiểm soát Android

Thực hiện hoặc viết thiết kế review có thể triển khai:

1. Dùng Room `PRIMARY KEY(accountId,noteId)` và DAO `WHERE accountId=:accountId` cho note.
2. Tạo bảng draft hoặc chính sách ViewModel state; giải thích trade-off saved state và process death.
3. Thiết kế `SecretVault`: nơi lưu ciphertext, key lifecycle, backup exclusion và recovery khi mất key.
4. Kiểm tra tên file thật của Room/DataStore trước khi viết XML backup rules.
5. Cấu hình release network không cho cleartext với backend production.
6. Bỏ raw token/body khỏi log và WorkManager Data.
7. Bảo vệ notification và chọn `FLAG_SECURE` có chủ đích cho màn nhạy cảm.
8. Nếu Activity nhận deep link, xác minh owner/session trước khi hiển thị.
9. Worker chỉ nhận opaque account slot, lấy token khi chạy, recheck session và giữ R1 pending nếu session A không hợp lệ.
10. Test logout/đổi account và backup restore trên thiết bị thật/emulator phù hợp.

### 22.6. Phần E — chứng minh bằng test

Bằng chứng yêu cầu:

| Test | Bằng chứng nên nộp |
| --- | --- |
| A/B cùng N01 | Room test xác nhận hai body không trộn |
| D01 thuộc A | UI/DAO không trả draft A khi B đăng nhập |
| Worker R1 khi đang là B | Fake API nhận **0** request sai credential |
| Log canary | Báo cáo scan không có canary trong release-like logs/crash SDK |
| Backup/restore | Ma trận và kết quả mỗi mode/test device |
| Screenshot/lockscreen | Mô tả thực nghiệm và ảnh **không chứa dữ liệu thật** |
| Expired token | Worker/Auth manager chờ reauth, không sử dụng token cũ |
| Deep link giả | Không mở note B dưới account A |
| Room stale download | Local edit/outbox không bị dữ liệu cũ ghi đè |
| Error recovery | Mất key không tạo crash loop hoặc silent data loss |

**Quy tắc báo cáo:** Test không chạy được thì ghi `NOT_RUN` và lý do. Không biến expected result trong tài liệu thành khẳng định rằng bạn đã chạy test thật.

### 22.7. Ba ca mở rộng độc lập

**Ca X — màn hình cực kỳ nhạy cảm:** Người dùng mở note chứa dữ liệu riêng tư cao. Nhóm muốn chặn screenshot. Hãy đánh giá `FLAG_SECURE` có giảm những đường rò nào và không giảm được clipboard, camera ngoài, log, backend authorization như thế nào. Lập ma trận tác động accessibility/support.

**Ca Y — thiết bị mới:** Người dùng mất điện thoại cũ, có draft offline chưa gửi. Nhóm đã exclude toàn bộ Room DB khỏi backup. Hãy giải thích hậu quả về khả năng khôi phục, đề xuất một policy khác hoặc UX cảnh báo, và ghi rủi ro còn lại. Không giả sử draft đã tồn tại trên server.

**Ca Z — thêm crash SDK mới:** SDK thu custom key `note_title` và network breadcrumbs. Hãy bổ sung AS08, TB05, R02, canary tests, quyền truy cập, retention và cập nhật nội dung Data safety nếu SDK có truyền user data off-device.

Các ca không cộng dồn điều kiện với nhau nếu người học không tự nêu một thiết kế mới kết hợp.

### 22.8. Rubric tự đánh giá

| Tiêu chí | Tỷ trọng | Dấu hiệu đạt |
| --- | ---: | --- |
| Asset inventory và phân loại | 15% | Ít nhất 10 tài sản, có nơi lưu/retention |
| DFD và trust boundaries | 15% | Luồng offline/backup/SDK/account rõ |
| Threat scenarios | 20% | Đủ actor, điều kiện, tài sản, hậu quả, không nói chung chung |
| Risk scoring/prioritization | 10% | Phép tính đúng, residual có bằng chứng |
| Android controls | 15% | Room, session, backup, UI, Worker đúng phạm vi |
| Test & evidence | 15% | Có negative tests và phân biệt PASS/NOT_RUN |
| Privacy/release/incident | 10% | Owner, Play Data safety và recovery chính đáng |
| **Tổng** | **100%** | Mô hình hành động được, không tuyên bố an toàn tuyệt đối |

### 22.9. Tự đối chiếu phép tính phần C

Tính theo P×I:
- S: 3×5 = **15** — **cao**.
- T: 3×4 = **12** — **cao**.
- R: 2×3 = **6** — **trung bình**.
- I: 3×5 = **15** — **cao**.
- D: 4×4 = **16** — **rất cao**.
- E: 3×5 = **15** — **cao**.

**Ưu tiên số học trước:** D điểm 16 cao nhất; S/I/E cùng điểm 15, cần quyết định dựa trên khả năng khai thác, số người ảnh hưởng, dữ liệu token/notes và control hiện có thực sự đã xác minh. Đây là **kết quả riêng của bài tập phần C**, không thay bảng R01–R10 của mục 9 và không coi các ca độc lập như đã xảy ra đồng thời.

### 22.10. Kết quả mô hình hóa mong đợi

Sản phẩm nộp nên có:
- **1 sơ đồ DFD** có trust boundaries và dòng dữ liệu draft/session/outbox.
- **1 asset inventory** có owner, sensitivity, retention.
- **1 risk register** với ít nhất sáu threats, điểm gốc và residual.
- **1 bảng controls** nối mỗi threat tới test và owner.
- **1 bộ test hoặc kế hoạch test** gắn với release build/OS version cụ thể.
- **1 quyết định backup** nói rõ confidentiality/availability trade-off.
- **1 nhận định release gate**: rủi ro nào blocker, rủi ro nào accepted và vì sao.
- **1 kế hoạch cập nhật threat model** khi app thêm tính năng/SDK.

Nếu một mục vẫn UNKNOWN, hãy nêu biện pháp xác minh. **Threat modeling tốt không che giấu sự không chắc chắn.**

## 23. Câu hỏi tự kiểm tra

**1. Threat model khác checklist bảo mật thế nào?**  
Threat model liên kết tài sản, luồng, actor, điều kiện, hậu quả và test. Checklist chỉ liệt kê việc nên làm, chưa chắc khớp kiến trúc.

**2. Ghi chú và bản nháp có cùng mức nhạy cảm không?**  
Có thể cùng mức cao, nhưng **lifetime/retention** khác: draft chưa Save có thể chỉ trong RAM hoặc autosave và chưa từng lên server.

**3. Vì sao Room internal storage chưa bảo đảm tuyệt đối không lộ note?**  
OS sandbox bảo vệ khỏi app thường nhưng dữ liệu có thể lộ qua log, UI, SDK, backup, chia sẻ và môi trường đã compromise.

**4. Vì sao `noteId=N01` không đủ nhận diện tài nguyên của app nhiều account?**  
Vì A/N01 và B/N01 có thể khác nhau; cần owner trong query/khóa và server authorization.

**5. Dùng `rememberSaveable` có nghĩa draft được mã hóa không?**  
Không. Nó dùng SavedState để hỗ trợ restoration, không phải secret vault.

**6. Nếu không autosave draft thì app an toàn hơn tuyệt đối không?**  
Không. Giảm một bản sao lưu nhưng tăng nguy cơ mất dữ liệu chưa Save khi process death.

**7. DataStore có tự mã hóa token không?**  
Không. Phải có encryption/authenticated key management hoặc một storage đã thẩm định.

**8. Android Keystore có tự mã hóa toàn bộ Room không?**  
Không. Nó cung cấp primitive quản lý khóa; app hoặc library phải thực hiện mã hóa dữ liệu.

**9. Vì sao Keystore-bound ciphertext có thể lỗi sau restore?**  
Khóa bảo vệ có thể không đi theo backup sang thiết bị khác; cần reauth/recovery policy.

**10. Có nên đưa access token vào WorkManager Data để Worker khỏi gọi AuthManager không?**  
Không. Work Data không phải secret vault và có thể lưu bền vững; Worker nên lấy credential đúng account khi thực hiện.

**11. Token bị xóa trên máy khi logout có chắc bị backend revoke ngay không?**  
Không nếu offline hoặc backend không hỗ trợ revoke; access token có thể còn hiệu lực tới expiry.

**12. Vì sao cần session generation?**  
Để phát hiện callback/state thuộc phiên cũ sau logout/relogin; đó không phải permission server.

**13. Nếu A/B cùng N01 và deep link chứa `account=B`, có thể tin tham số đó không?**  
Không. Account ở URL là untrusted input, phải xác minh session và quyền backend.

**14. `FLAG_SECURE` bảo vệ được gì?**  
Giúp ngăn capture/hiển thị window trên bề mặt không an toàn theo cơ chế Android, nhưng không chống camera vật lý, log và backend sai quyền.

**15. Vì sao notification nên dùng nội dung chung thay vì title thật?**  
Title có thể tiết lộ thông tin nhạy cảm trên lock screen hoặc surfaces khác.

**16. Cờ sensitive trên clipboard có mã hóa clipboard không?**  
Không. Nó hạn chế một số preview, không biến clipboard thành storage bí mật.

**17. `android:allowBackup=false` có đủ cho mọi Android/OEM/device transfer không?**  
Không nên giả định. Cần kiểm tra data extraction rules và behavior theo OS/target/manufacturer.

**18. Nếu exclude Room DB khỏi backup thì rủi ro gì?**  
Dữ liệu note/draft chưa đồng bộ có thể mất khi thiết bị hỏng; cần recovery policy và UX tương ứng.

**19. Vì sao title có thể là dữ liệu nhạy cảm?**  
Một tiêu đề có thể tiết lộ thông tin về sức khỏe, công việc, mối quan hệ hoặc hoạt động cá nhân dù body không lộ.

**20. STRIDE có bao phủ hoàn toàn quyền riêng tư không?**  
Không. Cần bổ sung data minimization, consent, retention, secondary uses và quyền kiểm soát của người dùng.

**21. Chỉ số Risk=P×I có phải chuẩn khách quan toàn cầu không?**  
Không. Bài dùng thang nội bộ 1–5, phải nêu assumptions và bằng chứng; nhóm có thể chọn phương pháp khác.

**22. Tại sao rủi ro còn lại vẫn có thể cao dù đã thêm control?**  
Control không triệt tiêu mọi đường khai thác; impact có thể giữ nguyên, và threat actor vẫn có các năng lực khác.

**23. Log một `data class Session` có nguy hiểm không?**  
Có thể, vì `toString()` mặc định có thể hiển thị raw token/credential nếu nó là property.

**24. Nếu Worker A thấy token B đang active, có được gửi R1 bằng token B không?**  
Không. Outbox operation A chỉ gửi với credential có quyền của A theo backend; nếu không có, giữ pending.

**25. WorkManager `KEEP` có đảm bảo gửi HTTP đúng một lần không?**  
Không. Nó gộp scheduling khi còn unfinished work; retry sau crash/mất ACK vẫn có thể gửi lại.

**26. Nếu crash SDK truyền note body off-device, có cần kiểm tra Data safety không?**  
Có. Người phát hành phải đánh giá và kê khai theo hướng dẫn Play, kể cả dữ liệu SDK thu thập/chia sẻ.

**27. Test Room account isolation có chứng minh backend authorization không?**  
Không. Cần API contract/integration test với token A/B và tài nguyên khác owner.

**28. Khi nào một threat được xem là hoàn thành xử lý?**  
Khi có implementation, bằng chứng verification, owner xác nhận residual risk và điều kiện review lại; không chỉ khi merge code.

**29. Một rủi ro restore key ảnh hưởng thuộc tính nào?**  
Chủ yếu availability, có thể integrity nếu dữ liệu restore sai trạng thái; dùng encryption nhiều hơn không tự giải quyết recovery.

**30. Vì sao phải cập nhật threat model khi thêm SDK hoặc tính năng Share?**  
Vì nó tạo data flow/recipient/trust boundary mới; risk register cũ không còn mô tả đầy đủ hệ thống.

## 24. Tài liệu tham khảo chính thức

### Android Developers

- [Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — nguyên tắc bảo vệ dữ liệu, quyền và component.
- [Security recommendations for backups](https://developer.android.com/privacy-and-security/risks/backup-best-practices) — backup, encryption, cloud/D2D và nguy cơ lộ dữ liệu.
- [Back up user data with Auto Backup](https://developer.android.com/identity/data/autobackup) — `data-extraction-rules`, `full-backup-content` và các mode transfer.
- [Android Keystore system](https://developer.android.com/privacy-and-security/keystore) — key generation, storage và giới hạn key usage.
- [KeyGenParameterSpec.Builder](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder) — user authentication, key invalidation và tham số key.
- [AndroidX Security Crypto API](https://developer.android.com/reference/kotlin/androidx/security/crypto/package-summary) — trạng thái deprecated của `EncryptedSharedPreferences`/`MasterKey`/`EncryptedFile`.
- [DataStore](https://developer.android.com/topic/libraries/architecture/datastore) — lưu preferences/state nhỏ, không mặc định mã hóa.
- [Room](https://developer.android.com/training/data-storage/room) — Entity, DAO, DB và storage cục bộ.
- [Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data) — query với bind parameters và data access.
- [Write asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries) — `Flow`/Room observable queries.
- [Room transactions](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase) — kiểm soát nhiều thao tác DB atomically.
- [Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving) — `rememberSaveable`, `SavedStateHandle` và giới hạn.
- [UI layer architecture](https://developer.android.com/topic/architecture/ui-layer) — ViewModel/StateFlow, state holder và unidirectional data flow.
- [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — local source of truth, queued writes và sync.
- [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — persistent work, retry và constraints.
- [Network Security Configuration](https://developer.android.com/privacy-and-security/security-config) — cleartext, trust anchors, pinning và debug overrides.
- [Log Info Disclosure](https://developer.android.com/privacy-and-security/risks/log-info-disclosure) — nguy cơ lộ dữ liệu nhạy cảm trong logcat.
- [Secure Clipboard Handling](https://developer.android.com/privacy-and-security/risks/secure-clipboard-handling) — sensitive clipboard metadata và UX.
- [Secure sensitive activities](https://developer.android.com/security/fraud-prevention/activities) — `FLAG_SECURE` và các rủi ro liên quan.
- [Notification API](https://developer.android.com/reference/android/app/Notification) — `VISIBILITY_PRIVATE`/`VISIBILITY_SECRET` và lockscreen.
- [Intent redirection](https://developer.android.com/privacy-and-security/risks/intent-redirection) — xử lý nested intents và exported entry points.
- [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider) — share URI theo quyền.
- [Declare your app's data use](https://developer.android.com/privacy-and-security/declare-data-use) — yêu cầu tự rà soát dữ liệu SDK và Data safety.

### OWASP và Google Play

- [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/05-MASVS-STORAGE/) — bảo vệ thông tin nhạy cảm khi lưu và ngăn rò.
- [OWASP MASTG — Android Data Storage](https://mas.owasp.org/MASTG/0x05d-Testing-Data-Storage/) — mô hình và kiểm thử storage risk.
- [OWASP MASWE — Sensitive data stored unencrypted](https://mas.owasp.org/MASWE/MASVS-STORAGE/MASWE-0001/) — threat/mitigation khi dữ liệu riêng tư nằm trên thiết bị.
- [Google Play — Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469) — kê khai thu thập/chia sẻ dữ liệu, kể cả qua SDK.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311) — privacy policy, consent và khai báo.
- [Google Play — Using SDKs safely and securely](https://support.google.com/googleplay/android-developer/answer/13326895) — kiểm soát xử lý dữ liệu qua SDK bên thứ ba.

**Điều cần ghi nhớ:** **Mô hình rủi ro bắt đầu từ dữ liệu và ranh giới tin cậy, không bắt đầu từ việc chọn một thư viện mã hóa.** Ghi chú, bản nháp và thông tin phiên có **vòng đời và hậu quả khác nhau**: note cần account isolation và đồng bộ đúng, draft cần cân bằng bảo mật với khả năng khôi phục, token cần secret storage và quản lý phiên. Hãy vẽ DFD, phân loại tài sản, viết threat scenario cụ thể, chấm điểm có giả định, thiết kế phòng ngừa/phát hiện/phục hồi và kiểm chứng bằng Room/UI/WorkManager/backend/backup/release tests. **Không được coi app “an toàn” chỉ vì có HTTPS, Room private, Keystore hoặc FLAG_SECURE** nếu log, SDK, backup, deep link hay chuyển tài khoản vẫn có thể đưa dữ liệu tới người nhận sai.











