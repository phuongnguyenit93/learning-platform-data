# Thu thập bằng chứng tái hiện lỗi mà không lộ dữ liệu ghi chú

Một người dùng ứng dụng sổ tay Android phản ánh: **“Tôi sửa ghi chú khi mất mạng, ứng dụng báo đã lưu, nhưng sau khi mở lại có lúc thấy nội dung cũ.”** Đội phát triển cần biết thiết bị Android nào gặp lỗi, phiên bản ứng dụng, hành động của người dùng, thứ tự sự kiện ở **Jetpack Compose → ViewModel/Flow → Room → WorkManager → backend**, và điểm nào khiến dữ liệu hiển thị khác với dữ liệu đã lưu. Tuy nhiên, cách nhanh nhất để có nhiều dữ liệu — yêu cầu gửi toàn bộ database, chụp màn hình ghi chú, xuất logcat hoặc bật ghi toàn bộ HTTP body — cũng có thể làm lộ **nội dung riêng tư, hình ảnh, tài khoản, đường dẫn tệp và khóa xác thực**.

Bài thuộc chương **Chẩn đoán lỗi**, hướng dẫn xây dựng một **gói bằng chứng tái hiện lỗi an toàn** cho ứng dụng Android Kotlin/Compose. Mục tiêu không phải thu thập càng nhiều càng tốt mà là thu thập **đúng sự kiện, đúng thứ tự, có thể kiểm chứng, với ít dữ liệu nhất**. Ta sẽ thiết kế danh mục dữ liệu được phép, sự kiện chẩn đoán dạng cấu trúc, định danh tạm của một lượt kiểm thử, log Room/WorkManager/API theo trạng thái thay vì theo nội dung, cơ chế xem trước trước khi chia sẻ, chính sách thời hạn lưu, và bộ test cố ý chèn chuỗi nhạy cảm để phát hiện rò rỉ.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài này, bạn có thể:

1. Phân biệt **bằng chứng tái hiện lỗi** với việc thu thập toàn bộ dữ liệu cá nhân của người dùng.
2. Viết báo cáo có **bước tái hiện, kết quả kỳ vọng, kết quả thực tế, điều kiện mạng, phiên bản ứng dụng và trục thời gian** mà không yêu cầu dán nội dung ghi chú.
3. Nhận diện các điểm rò rỉ phổ biến trong Android: `Logcat`, exception message, URI, SQL bind args, HTTP logging, screenshot, bugreport, stack trace, WorkManager `Data`, crash analytics và file export.
4. Thiết kế **allowlist event code + các trường dữ liệu đã định kiểu**, tránh ghi log bằng chuỗi tùy ý như `"Saved note: " + note.body`.
5. Dùng **report ID và process/session ID ngẫu nhiên**, đồng thời tạo nhãn ghi chú/tài khoản **chỉ tồn tại trong phạm vi báo cáo**, không đưa ID thật, email hay hash ổn định vào gói gửi đi.
6. Thu thập thứ tự `SAVE_REQUESTED → ROOM_COMMIT → WORK_ENQUEUED → NETWORK_ATTEMPT → SERVER_ACK` mà không ghi nội dung ghi chú hay purchase/auth token.
7. Kiểm tra các trường hợp **process death**, đổi tài khoản, pending outbox, retry, Room migration và lỗi Flow/Compose theo dữ kiện kỹ thuật có thể đối chiếu.
8. Tạo **gói xuất dữ liệu tối thiểu**, cho người dùng hoặc tester xem trước, kiểm soát việc gửi, xóa cục bộ và giới hạn thời gian lưu.
9. Viết unit/instrumented tests chứng minh gói chẩn đoán **không chứa chuỗi nhạy cảm** và vẫn đủ thông tin để phân biệt các nhánh lỗi.
10. Đánh giá bằng chứng **PASS/FAIL/INCONCLUSIVE**, không tuyên bố nguyên nhân gốc khi chỉ có suy đoán hoặc dữ liệu đã bị làm sạch quá mức để xác minh.

### 1.1. Dữ kiện ví dụ — chỉ dùng thông tin giả

Ứng dụng minh họa có package `com.example.notes`, hai tài khoản thử `acct-A` và `acct-B`, một ghi chú thử `note-42`. Đội phát triển **không thu ID thật** từ một người dùng đang gặp lỗi. Trong bộ dữ liệu giả dùng khi viết test:

| Trường nội bộ | Giá trị trong fixture giả | Có được đưa nguyên văn vào gói chẩn đoán của người dùng thật? |
| --- | --- | --- |
| Tài khoản | `acct-A` | **Không**; thay bằng nhãn tạm như `A1`. |
| Ghi chú | `note-42` | **Không**; thay bằng nhãn tạm như `N1`. |
| Tiêu đề | “Kế hoạch cuối tuần” | **Không**. |
| Nội dung đã lưu | “Họp nhóm lúc 09:00” | **Không**. |
| Nội dung draft | “Họp nhóm lúc 10:00” | **Không**. |
| `localRevision` | 8 | Có thể lưu số revision nếu hữu ích, không gắn ID thật. |
| `acknowledgedRevision` | 7 | Có thể lưu số revision nếu hữu ích. |
| Outbox operation | `op-008` | Trong báo cáo thật dùng **nhãn operation tạm** hoặc mã ngẫu nhiên giới hạn phạm vi. |
| Mạng | `OFFLINE → CONNECTED` | Có thể lưu loại trạng thái, không lưu SSID/BSSID/IP. |
| Kết quả server | `HTTP 503` rồi `ACK revision 8` | Có thể lưu status class/ACK revision, không lưu response body. |

**Tình huống lỗi giả định:** người dùng chỉnh sửa ghi chú trong lúc mất mạng, bấm Lưu, Room commit revision 8 và outbox được tạo. Khi bật mạng, WorkManager retry sau HTTP 503. Trong một lần tái hiện lỗi, giao diện vẫn hiển thị “Chờ đồng bộ” dù backend đã xác nhận revision 8. Ta cần biết thiếu bước nào: backend ACK chưa tới app, repository chưa ghi ACK xuống Room, Flow chưa phát trạng thái, hoặc Compose đang quan sát sai phiên.

**Không đoán nguyên nhân trước khi có bằng chứng.** Nếu gói thu thập chỉ có `WORK_SUCCEEDED`, chưa thể suy backend đã ACK: Worker có thể kết thúc một lượt kiểm tra chứ chưa đồng bộ xong tất cả operation.

### 1.2. Đầu ra mong muốn của một lần thu thập

Một báo cáo tái hiện an toàn cần trả lời sáu câu hỏi:

1. **Môi trường:** app build/version, Android API, cấu hình mạng ở mức loại, thời điểm tương đối.
2. **Điều kiện đầu:** đã đăng nhập hay chưa, note đã tồn tại trong Room chưa, revision/outbox đang ở trạng thái nào.
3. **Thao tác:** user nhấn những nút nào, mất mạng/bật mạng, đổi màn hoặc khởi động lại ra sao.
4. **Thứ tự sự kiện:** Save request, Room commit, enqueue, worker run, HTTP status, ACK, UI render.
5. **Kết quả kỳ vọng và thực tế:** ví dụ kỳ vọng “Đã đồng bộ” sau ACK nhưng thực tế “Chờ đồng bộ”.
6. **Mức độ chắc chắn:** test đã nhìn thấy Room/server state thật hay chỉ ghi nhận một thông báo UI?

Không câu hỏi nào trong sáu câu này **bắt buộc** đội phát triển phải biết người dùng đã viết gì trong ghi chú.

## 2. Phân loại dữ liệu trước khi bật chẩn đoán

Khái niệm “đã xóa nội dung ghi chú” chưa đủ. Một URI ảnh, câu SQL có bind args, tên tệp ảnh, đường dẫn backup, account ID, access token hoặc vị trí GPS trong EXIF cũng có thể gây lộ dữ liệu. Một báo cáo có nội dung `body=""` nhưng vẫn có `Authorization: Bearer ...` là **không an toàn**.

### 2.1. Danh mục cho phép, hạn chế và cấm mặc định

| Nhóm dữ liệu | Ví dụ | Chính sách mặc định |
| --- | --- | --- |
| **Mã sự kiện định trước** | `ROOM_SAVE_COMMITTED`, `WORK_RETRY_SCHEDULED` | **Cho phép**, nếu schema đã review. |
| **Loại màn hình cố định** | `EDITOR`, `NOTE_LIST`, `SIGN_IN` | Cho phép; không chứa route argument thật. |
| **Mã lỗi dạng enum** | `NETWORK_TIMEOUT`, `DB_CONSTRAINT` | Cho phép sau chuẩn hóa, không lấy raw exception message. |
| **Trạng thái kỹ thuật có giới hạn** | revision, số pending op, latency bucket, HTTP status code | Chỉ thu khi cần, có giới hạn/khoảng giá trị. |
| **ID tạm của lượt báo cáo** | `R-...`, `P-...`, `N1`, `A1` | Cho phép nếu ngẫu nhiên/giới hạn phạm vi. |
| **Thông tin môi trường** | Android API 35, app version code, loại kết nối | Có thể thu tối thiểu; không gom fingerprint thiết bị. |
| **ID ghi chú/tài khoản thật** | UUID note, user ID, email, số điện thoại | **Không gửi mặc định**; nhãn tạm không thể đảo ngược là đủ cho đa số lỗi. |
| **Nội dung ghi chú** | title/body/draft, checklist, search query | **Cấm** trong gói mặc định. |
| **Ảnh và metadata** | thumbnail, bitmap, EXIF GPS, tên ảnh gốc | **Cấm** nếu không có quy trình xử lý riêng và consent rõ. |
| **URI, file path, database file** | `content://...`, `filesDir/...`, `notes.db` | Không xuất nguyên văn; dùng loại nguồn/flag tồn tại. |
| **HTTP request/response body** | JSON note, attachment, response chứa token | **Cấm** trong báo cáo mặc định. |
| **Bí mật xác thực** | bearer token, cookie, OAuth code, API key, session secret | **Cấm tuyệt đối** trong gói support thông thường. |
| **Bản dump/hệ thống thô** | toàn bộ logcat, bugreport, heap dump, full trace | Không mặc định đính kèm; rủi ro cao, cần quy trình tách biệt. |

Một chuỗi cũng có thể chứa nội dung riêng tư khi người dùng **tự đặt tên**: tên notebook, tag, tiêu đề list, tên file, tên mạng Wi‑Fi, search query và error message có chứa URL/SQL. Vì vậy **không dùng một hàm “ẩn password” rồi coi mọi chuỗi còn lại là sạch**.

### 2.2. Mô hình đe dọa

Tự hỏi ai có thể đọc bằng chứng:

- Người dùng/t tester mở bản xem trước.
- Thành viên hỗ trợ có quyền xem ticket.
- Kỹ sư phát triển/QA xem hệ thống crash analytics.
- Nền tảng lưu log, thiết bị test dùng chung, CI artifacts.
- Một hệ thống bên ngoài nhận file ZIP mà người dùng chia sẻ.

**Mục tiêu:** một nhân viên có quyền đọc báo cáo vẫn không học được **nội dung ghi chú, email, token, ảnh hoặc danh tính thiết bị không cần thiết**. Nếu hệ thống phân tích cần nối nhiều sự kiện, hãy dùng **report-scoped correlation**, không biến một báo cáo thành mã theo dõi ổn định qua nhiều tháng.

### 2.3. Không biến metadata thành kênh rò gián tiếp

Ngay cả dữ liệu không chứa body cũng cần cân nhắc:

- **Thời gian chính xác** có thể tiết lộ thói quen; trong nhiều trường hợp dùng `elapsedMs` tính từ lúc bắt đầu ghi chẩn đoán là đủ.
- **Số lượng ghi chú** có thể là thông tin cá nhân; nếu chỉ cần biết “có/không” hoặc bucket `0/1/2-10/>10`, đừng ghi chính xác.
- **Độ dài body** và checksum có thể giúp suy ra nội dung ngắn; không tự lưu `note.body.length` hoặc SHA-256 của body.
- **UUID note** tuy không phải email vẫn là định danh ổn định, có thể nối qua nhiều báo cáo; nên dùng slot `N1` chỉ trong một lượt.
- **Lỗi SQL** có thể lặp lại giá trị vi phạm ràng buộc trong exception message; chỉ xuất `DB_CONSTRAINT` và schema version.

Nguyên tắc là **các trường phải trả lời được một câu hỏi chẩn đoán rõ ràng**; nếu không có giá trị chẩn đoán, loại bỏ.

## 3. Bằng chứng tái hiện: nhiều hơn một screenshot

Một báo cáo lỗi tốt là **một thí nghiệm có điều kiện đầu, hành động, quan sát và dữ liệu so sánh**. Screenshots có thể giúp nhận biết giao diện, nhưng với sổ tay riêng tư, screenshot chụp màn ghi chú thường **chứa nội dung người dùng**; mặc định nên dùng **mô tả trạng thái UI bằng enum** thay cho ảnh.

### 3.1. Mẫu báo cáo có thể tái hiện

```text
REPORT-ID: R-<mã ngẫu nhiên chỉ dùng cho lần báo cáo này>
CASE: OFFLINE_SAVE_ACK_STALE
APP: com.example.notes / versionCode 210 / debug-test
ANDROID: API 35 / phone / compact-window
SESSION: phiên app P1, accountSlot A1, noteSlot N1
INITIAL: Room localRevision=7, ackRevision=7, pendingOps=0

STEPS:
  1. Chuyển mạng tới OFFLINE bằng điều khiển test.
  2. Mở EDITOR, sửa nội dung (KHÔNG lưu nội dung vào report).
  3. Nhấn SAVE, chờ ROOM_SAVE_COMMITTED(localRevision=8).
  4. Bật mạng CONNECTED.
  5. Chờ WORK_ATTEMPT(1), HTTP_RESPONSE(503).
  6. Chờ WORK_ATTEMPT(2), BACKEND_ACK(revision=8).

EXPECTED: UI_SYNC_STATUS = SYNCED khi Room ackRevision=8.
ACTUAL: UI_SYNC_STATUS = PENDING trong lượt đo đầu.
EVIDENCE GAP: cần xác minh Room ackRevision có trở thành 8
              trước khi kết luận lỗi ở Flow/Compose.
DATA SHARED: chỉ event code, revision, trạng thái, thời lượng;
             KHÔNG có note title/body, token, URI hoặc ảnh.
```

**Các con số, thời điểm và phiên bản ở mẫu là giả định của tình huống thực hành**, không phải bằng chứng lỗi thật vừa xảy ra trên thiết bị. Không copy nguyên một ví dụ thành ticket “đã tái hiện”. Khi chạy thật, thay số liệu bằng kết quả test đã kiểm chứng và tách **Expected/Actual**.

### 3.2. Kỷ luật một biến thay đổi mỗi ca

Nếu một lượt test vừa đổi tài khoản, vừa xóa cache, vừa bật VPN và kill process, ta không biết điều gì gây ra lỗi. Nên chia:

- Ca A: **offline → Save → online** không đổi account.
- Ca B: Save xong rồi **Activity recreation**.
- Ca C: Save xong rồi **system process death đã xác minh**.
- Ca D: trong lúc retry, **logout A/login B**.
- Ca E: backend trả **HTTP 503 một lượt**, sau đó ACK hợp lệ.

Mỗi ca bắt đầu bằng fixture và outbox trạng thái xác định, **không cộng dồn revision** từ ca trước khi reset. Nếu có lỗi chỉ tái hiện khi phối hợp nhiều điều kiện, mô tả rõ **thứ tự** và kiểm thử từng biến trước để xác định tương quan.

### 3.3. Tách kết quả quan sát được với giả thuyết

| Quan sát hợp lệ | Giả thuyết cần kiểm tra, chưa phải kết luận |
| --- | --- |
| UI còn “Chờ đồng bộ” sau sự kiện BACKEND_ACK. | Có thể repository chưa commit ACK xuống Room. |
| Room ackRevision=8 nhưng UI vẫn “Chờ đồng bộ”. | Có thể Flow/StateFlow/Compose collect sai owner hoặc stale subscription. |
| Worker kết thúc SUCCEEDED nhưng outbox vẫn pending. | Use case có thể trả success sau một lượt kiểm tra, không phải sync xong. |
| Sau logout B thấy note của A. | Có thể scope DAO/route/session sai — lỗi cô lập dữ liệu, cần ưu tiên. |
| App crash khi mở một note. | Có thể Room migration, decoder ảnh, null state hoặc navigation; không kết luận chỉ từ stack trace đầu. |

Lập luận càng mạnh khi bằng chứng **độc lập**: Room actual state, backend ACK, sự kiện ViewModel và UI semantics cùng chỉ về một bước sai. Nếu chỉ có status string trên giao diện, báo độ chắc chắn thấp.

## 4. Định danh và thời gian: tương quan được nhưng không theo dõi người dùng

Một lỗi bất đồng bộ cần biết sự kiện nào thuộc cùng **lượt thao tác**. Đội phát triển không cần một identifier cố định theo email hay nội dung note; chỉ cần những nhãn ngắn cho **một gói tái hiện**.

### 4.1. Các cấp ID nên tách biệt

| ID | Cách tạo | Phạm vi | Có đưa vào report? |
| --- | --- | --- | --- |
| `reportId` | UUID ngẫu nhiên khi user bật chẩn đoán một lượt | Một báo cáo; có thể nối hai pha test nếu cần | Có, nếu được chọn chia sẻ |
| `processSessionId` | UUID mới trong mỗi process | Từ Application start tới process chết | Có, cho biết lúc nào đã có process mới |
| `flowId` | UUID mới mỗi yêu cầu lưu/tác vụ logic | Một thao tác người dùng | Có, dùng để nối events trong một báo cáo |
| `accountSlot` | `A1, A2...` sinh theo thứ tự gặp trong báo cáo | Nội bộ một lượt | Có, **không** là accountId |
| `noteSlot` | `N1, N2...` cho cặp (accountId,noteId) | Nội bộ một lượt | Có, không cho biết note ID |
| `operationSlot` | `O1, O2...` cho outbox operation thực | Nội bộ một lượt | Có; không xuất raw operationId nếu chứa định danh |
| `elapsedMs` | Đồng hồ đơn điệu từ đầu một đoạn ghi | Trong một process; reset theo process | Có, dùng sắp thứ tự |
| `wallClock` | Đồng hồ hệ thống | Toàn thiết bị | Chỉ thu khi cần đối chiếu logs/server, cân nhắc độ chính xác |

**Không dùng** `SHA-256(noteId)` hoặc `SHA-256(note.body)` làm “mã ẩn danh” mặc định. Hash của ID ổn định vẫn có thể nối báo cáo; hash của body ngắn/có cấu trúc có thể bị đoán từ tập ứng viên. Với nhu cầu debug thông thường, **nhãn ngẫu nhiên/report-local** ít rủi ro hơn. Nếu backend thực sự cần correlation cross-report, thiết kế riêng có kiểm soát quyền truy cập, mục đích, thời hạn và bí mật HMAC phía server; không tự đưa khóa HMAC trong APK.

### 4.2. Bộ cấp slot chỉ giữ ID thật trong RAM

```kotlin
// com.example.notes.diagnostics.ReportSlotRegistry.kt
package com.example.notes.diagnostics

/**
 * Chỉ dùng trong một diagnostic session đã được bật.
 * Không export maps; chỉ xuất slot "A1"/"N1"/"O1".
 */
class ReportSlotRegistry {
    private val accounts = linkedMapOf<String, String>()
    private val notes = linkedMapOf<Pair<String, String>, String>()
    // Operation ID có thể trùng giữa hai tài khoản nếu domain
    // không bảo đảm uniqueness toàn hệ thống.
    private val operations =
        linkedMapOf<Pair<String, String>, String>()

    @Synchronized
    fun accountSlot(accountId: String): String =
        accounts.getOrPut(accountId) {
            "A" + (accounts.size + 1)
        }

    @Synchronized
    fun noteSlot(accountId: String, noteId: String): String =
        notes.getOrPut(accountId to noteId) {
            "N" + (notes.size + 1)
        }

    @Synchronized
    fun operationSlot(
        accountId: String,
        operationId: String
    ): String =
        operations.getOrPut(accountId to operationId) {
            "O" + (operations.size + 1)
        }

    @Synchronized
    fun clear() {
        accounts.clear()
        notes.clear()
        operations.clear()
    }
}
```

**Không thêm hàm `exportMapping()`.** Maps chứa ID thật và chỉ phục vụ chuyển thành slot; log, JSON và gửi support chỉ nhận kết quả `A1/N1/O1`. Slot operation cũng phải tính theo **cặp (accountId,operationId)** để không gộp nhầm hai tài khoản nếu chúng có ID operation giống nhau. Một slot **không** chứng minh ai là chủ dữ liệu; backend vẫn phải kiểm tra session authorization. Sau process death, bộ map trong RAM mất, slot có thể được cấp lại theo thứ tự khác. Muốn nối dữ liệu thật qua hai process mà vẫn hạn chế rò rỉ, cần **một cơ chế remapping cục bộ có giới hạn thời gian/consent rõ**, không giả vờ `N1` process P1 chắc chắn là cùng note với `N1` process P2.

### 4.3. Đồng hồ đơn điệu và restart

Trong một process, lấy `SystemClock.elapsedRealtime()` để đo thời lượng vì nó không nhảy theo việc người dùng chỉnh giờ hệ thống. Ví dụ:

```kotlin
// Trong scope thu thập sự kiện của một process.
val processStartElapsedMs = android.os.SystemClock.elapsedRealtime()

fun msSinceRecorderStarted(): Long =
    (android.os.SystemClock.elapsedRealtime() -
        processStartElapsedMs).coerceAtLeast(0L)
```

Đồng hồ này đo thời gian từ khi thiết bị boot và **bao gồm cả deep sleep**; trừ offset của recorder cho ra thời gian tương đối. Sau process restart tạo recorder mới, thời điểm 0 của mỗi recorder khác nhau. Nếu cần nối timeline nhiều process, ghi **processSessionId khác nhau** và một mốc wall-clock đã giảm độ chính xác hoặc do test driver cung cấp. Không xếp toàn bộ events P1 và P2 theo một số `elapsedMs` đơn lẻ rồi cho rằng P2-100 ms xảy ra trước P1-200 ms.

### 4.4. Trạng thái tài khoản là event, không phải email

Thay vì:

```kotlin
// SAI — tiết lộ account/email và note thật:
// Log.d("Notes", "login " + email + " open " + noteId)
```

Hãy ghi loại:

```text
SESSION_CHANGED
  fromAccountSlot: A1
  toAccountSlot: A2
  reason: USER_LOGIN
  generationChanged: true
```

Nếu user A logout rồi login B trong lúc một WorkManager request đang chạy, chứng cứ này đủ giúp tìm việc **job A đã bị gửi bằng session B hay chưa**, miễn repository và server ghi riêng kết quả scope check. Không cần xuất tên, email, user ID, token hoặc nội dung ghi chú nào.

## 5. Xây bộ mã sự kiện hữu hạn cho Android

Một thiết kế tốt **không nhận bất kỳ chuỗi raw nào** để log. Thay vào đó, định nghĩa danh mục `enum` và trường kỹ thuật rõ kiểu; chuỗi tự do từ network/database/exception **không có đường đi vào report**.

### 5.1. Taxonomy theo các lớp của ứng dụng

| Lớp | Event code | Những trường đủ dùng |
| --- | --- | --- |
| UI/Compose | `EDITOR_OPENED` | screen enum, accountSlot, noteSlot |
| UI | `SAVE_TAPPED` | flowId, noteSlot, draftPresent=true |
| ViewModel | `SAVE_DISPATCHED` | flowId, sessionGeneration, localRevisionBefore |
| Room | `ROOM_SAVE_COMMITTED` | flowId, revisionAfter, outboxPendingCountBucket |
| Room | `ROOM_SAVE_FAILED` | flowId, `DB_CONSTRAINT/IO/FULL/UNKNOWN` |
| WorkManager | `WORK_ENQUEUED` | flowId, workSlot, uniqueWorkPolicy enum |
| Worker | `WORK_STARTED` | workSlot, runAttemptCount |
| Worker | `WORK_DEFERRED` | workSlot, reason enum (no network/auth/constraints) |
| Network | `API_REQUEST_FINISHED` | endpoint template enum, status code/class, duration bucket |
| Sync/domain | `SERVER_ACK_OBSERVED` | operationSlot, acknowledgedRevision |
| Room/domain | `ACK_STORED_IN_ROOM` | acknowledgedRevision, localRevision |
| UI/Flow | `SYNC_STATUS_RENDERED` | state enum `PENDING/SYNCED/ERROR` |
| Lifecycle | `ACTIVITY_RECREATED` | processSessionId, activityInstanceSlot |
| Lifecycle | `PROCESS_SESSION_STARTED` | new processSessionId, app version |
| Session | `SESSION_CHANGED` | accountSlot mới, session generation changed |
| Recovery | `RECOVERY_QUERY_FINISHED` | pendingOpsBucket, result code |

**Mỗi event code có ý nghĩa cụ thể.** `ROOM_SAVE_COMMITTED` chỉ phát **sau Room transaction hoàn tất**; không phát khi user nhấn Save hoặc coroutine mới bắt đầu. `SERVER_ACK_OBSERVED` chỉ nói SDK/repository có response ACK, còn `ACK_STORED_IN_ROOM` xác nhận dữ liệu local đã cập nhật. Chính phân biệt này giúp biết lỗi ở **backend/network**, **repository/Room** hay **Flow/UI**.

### 5.2. Định nghĩa schema sự kiện Kotlin

```kotlin
// com.example.notes.diagnostics.DiagnosticModels.kt
package com.example.notes.diagnostics

enum class DiagnosticCode {
    PROCESS_SESSION_STARTED,
    EDITOR_OPENED,
    SAVE_TAPPED,
    SAVE_DISPATCHED,
    ROOM_SAVE_COMMITTED,
    ROOM_SAVE_FAILED,
    WORK_ENQUEUED,
    WORK_STARTED,
    WORK_DEFERRED,
    API_REQUEST_FINISHED,
    SERVER_ACK_OBSERVED,
    ACK_STORED_IN_ROOM,
    SYNC_STATUS_RENDERED,
    SESSION_CHANGED,
    RECOVERY_QUERY_FINISHED
}

enum class DiagnosticScreen {
    NOTE_LIST, EDITOR, SETTINGS, SIGN_IN, UNKNOWN
}

enum class DiagnosticStatus {
    NONE, PENDING, SYNCED, ERROR, WAITING_NETWORK, WAITING_AUTH
}

enum class DiagnosticFailure {
    NONE, NETWORK_TIMEOUT, HTTP_RETRYABLE,
    UNAUTHORIZED, DB_CONSTRAINT, STORAGE_FULL,
    IO_FAILURE, CANCELLED, UNKNOWN
}

enum class DiagnosticEndpoint {
    NONE, SYNC_NOTES, GET_SYNC_STATUS, AUTH_REFRESH
}

data class DiagnosticEvent(
    val code: DiagnosticCode,
    val timeFromRecorderStartMs: Long,
    val screen: DiagnosticScreen = DiagnosticScreen.UNKNOWN,
    val status: DiagnosticStatus = DiagnosticStatus.NONE,
    val failure: DiagnosticFailure = DiagnosticFailure.NONE,
    val endpoint: DiagnosticEndpoint = DiagnosticEndpoint.NONE,
    val accountSlot: String? = null,
    val noteSlot: String? = null,
    val operationSlot: String? = null,
    val flowSlot: String? = null,
    val localRevision: Long? = null,
    val acknowledgedRevision: Long? = null,
    val attemptBucket: Int? = null,
    val httpStatusCode: Int? = null
)
```

Điều **không có** trong data class cũng quan trọng như những gì có: **không có** `note.title`, `note.body`, `Throwable`, `Uri`, `Request`, `Response`, `File` hoặc raw account ID. Các `...Slot` đều cần được lấy từ registry, **không** nhận chuỗi từ UI/HTTP theo ý muốn. Production cần thêm validation cho slot dạng `A[0-9]+/N[0-9]+/O[0-9]+` và `flowSlot` là mã ngẫu nhiên/báo cáo nội bộ, không truyền thẳng user-supplied string.

### 5.3. Tránh ghi lỗi bằng Throwable.toString()

```kotlin
// SAI:
// Log.e("Notes", "Could not save " + note.body, error)
// logger.log("save failed: " + error.message)
// report["exception"] = error.stackTraceToString()

// ĐÚNG hướng thiết kế: phân loại các exception đã biết
// thành enum kỹ thuật, không đưa raw message vào gói.
fun classifySaveFailure(error: Throwable): DiagnosticFailure =
    when (error) {
        is android.database.sqlite.SQLiteFullException ->
            DiagnosticFailure.STORAGE_FULL
        is android.database.sqlite.SQLiteConstraintException ->
            DiagnosticFailure.DB_CONSTRAINT
        is java.io.IOException ->
            DiagnosticFailure.IO_FAILURE
        is kotlinx.coroutines.CancellationException ->
            DiagnosticFailure.CANCELLED
        else -> DiagnosticFailure.UNKNOWN
    }
```

**Cẩn thận với kiểu wrapper:** một số lỗi Room có thể được bọc trong exception khác; code thực cần phân loại có kiểm soát trong phần nguồn/DAO và không dùng chuỗi `error.message` để “đoán” mọi loại lỗi. `CancellationException` phải được **ném lại** trong coroutine khi cần, không che cancellation thành một lỗi cần retry. Việc phân loại lỗi **không** đồng nghĩa an toàn để tự động gửi full stack trace.

### 5.4. Chỉ báo kỹ thuật khi nó chứng minh được gì

Không dùng code `ROOM_SAVE_COMMITTED` trước khi transaction đã return, không dùng code `SERVER_ACK_OBSERVED` khi request mới được enqueue, không dùng code `SYNCED` chỉ vì WorkManager trả `Result.success()`. Quy tắc tên sự kiện giúp hậu kiểm dựa trên **ý nghĩa định nghĩa trước**, thay vì cần đọc nội dung ghi chú để suy đoán.

**Trường hợp rủi ro:** một event có thể nói “localRevision=8” mà chưa bảo đảm đó là note người dùng vừa chỉnh nếu repository không scope account/note đúng. Diagnostic report **không thay các kiểm tra quyền sở hữu**; nó chỉ giúp phát hiện tình huống cần điều tra.

## 6. Ghi sự kiện giới hạn dung lượng, chỉ xuất allowlist

Ngay cả một event schema an toàn cũng có thể gây hại nếu bật ghi vô hạn 24/7, đọc toàn bộ máy hoặc tự tải lên không thông báo. Cần thiết kế **chế độ chẩn đoán có mục đích, giới hạn thời lượng, giới hạn số lượng và không tự lan truyền**.

### 6.1. Một recorder tối thiểu trong RAM

```kotlin
// com.example.notes.diagnostics.BoundedEventRecorder.kt
package com.example.notes.diagnostics

import android.os.SystemClock
import java.util.ArrayDeque

class BoundedEventRecorder(
    private val capacity: Int = 200
) {
    init {
        require(capacity in 1..1_000)
    }

    private val startedAtMs = SystemClock.elapsedRealtime()
    private val events = ArrayDeque<DiagnosticEvent>()

    @Synchronized
    fun record(build: (elapsedMs: Long) -> DiagnosticEvent) {
        val elapsed = (
            SystemClock.elapsedRealtime() - startedAtMs
        ).coerceAtLeast(0)
        val event = build(elapsed)
        require(event.timeFromRecorderStartMs == elapsed)

        // Chỉ nhận object có schema allowlist.
        if (events.size == capacity) events.removeFirst()
        events.addLast(event)
    }

    @Synchronized
    fun snapshot(): List<DiagnosticEvent> =
        events.toList()

    @Synchronized
    fun clear() {
        events.clear()
    }
}
```

Đây là một **ring buffer in-memory**, không tự tạo file hoặc gửi mạng. Khi process chết, buffer **mất**; không được quảng cáo nó là bằng chứng xuyên process. Nếu muốn thu hai pha trước/sau process death, cần chủ động **checkpoint gói sự kiện an toàn xuống app-private storage** trước khi kill, hoặc test driver bên ngoài giữ bản snapshot không nhạy cảm. Thao tác lưu/copy này phải có consent/TTL và format có kiểm tra, không chép raw logcat để “đỡ mất”.

### 6.2. Ví dụ phát event tại đúng chỗ

```kotlin
// Trong repository lưu ghi chú — sau khi db.withTransaction return.
val revision = notesRepository.saveBody(
    accountId = currentSession.accountId,
    noteId = selectedNoteId,
    newBody = draftText
)

recorder.record { elapsed ->
    DiagnosticEvent(
        code = DiagnosticCode.ROOM_SAVE_COMMITTED,
        timeFromRecorderStartMs = elapsed,
        screen = DiagnosticScreen.EDITOR,
        accountSlot = slotRegistry.accountSlot(
            currentSession.accountId
        ),
        noteSlot = slotRegistry.noteSlot(
            currentSession.accountId, selectedNoteId
        ),
        localRevision = revision
    )
}
```

**Phạm vi snippet:** `notesRepository`, `currentSession`, `selectedNoteId`, `draftText`, `recorder`, `slotRegistry` là dependency của app/test, không phải biến toàn cục tự xuất hiện. Logic production phải xác minh session trước khi commit và xử lý cancellation. Thời điểm code phát sự kiện **sau transaction** là bằng chứng sự kiện cục bộ; nếu process chết ngay sau commit nhưng trước `record()`, dữ liệu Room vẫn được lưu dù report **thiếu event**. Vì vậy khi điều tra không được suy ngược “không thấy event = không có commit”.

### 6.3. Thêm validation chặt trước export

Một lớp `ValidatedReportWriter` của sản phẩm nên:

1. Chỉ serialize **các field có tên định trước** của `DiagnosticEvent`, không serialize `Any/Map<String,Any>` do caller tự truyền.
2. Từ chối `accountSlot/noteSlot/operationSlot` không đúng pattern ngắn.
3. Giới hạn `localRevision/acknowledgedRevision` trong miền hợp lệ của dữ liệu; giá trị bất thường thì bỏ trường hoặc dùng error code.
4. Giới hạn `httpStatusCode` trong phạm vi status code hợp lệ; không bao giờ xuất URL/path/header.
5. Giới hạn **số events**, kích thước gói sau serialize, thời gian thu và số lần xuất.
6. Khi không thể validate, **bỏ event hoặc chặn export** và báo mã lỗi an toàn; **không fallback** sang export raw event object.
7. Không nhận một chuỗi “notes preview” từ caller dù nó có tên `redactedText`; đây vẫn là dữ liệu người dùng chưa được kiểm chứng.

**Biện pháp quan trọng hơn regex:** thiết kế API sao cho **không thể đưa body vào model ngay từ đầu**. Regex che email/tokens thường bỏ sót chuỗi Unicode, ký tự đặc biệt, JSON lồng nhau và các định dạng binary; chỉ nên coi nó là lớp dự phòng trong một đường dữ liệu đã được hạn chế, không phải lá chắn chính.

## 7. Compose, ViewModel và Flow: thu bằng chứng mà không ghi nội dung ô nhập

Trong Compose, một lỗi “nội dung cũ” có thể đến từ **state chưa được nạp**, **ViewModel giữ snapshot cũ**, **Flow bị quan sát theo account sai**, **collector không chạy ở lifecycle mong đợi**, hoặc **Room chưa commit**. Thu text của TextField không cần thiết để phân biệt những nhánh này.

### 7.1. Quan sát trạng thái thay vì giá trị người dùng gõ

Ví dụ một luồng:

```text
EDITOR_OPENED(screen=EDITOR, accountSlot=A1, noteSlot=N1)
SAVE_TAPPED(flow=F1, draftPresent=true)
SAVE_DISPATCHED(flow=F1, localRevision=7)
ROOM_SAVE_COMMITTED(flow=F1, localRevision=8)
SYNC_STATUS_RENDERED(status=PENDING, localRev=8, ackRev=7)
... kết nối mạng ...
ACK_STORED_IN_ROOM(localRev=8, ackRev=8)
SYNC_STATUS_RENDERED(status=PENDING, localRev=8, ackRev=8)
```

Đoạn cuối là một **dấu hiệu nghi ngờ UI/reducer/collector**, không thể kết luận tuyệt đối rằng Compose sai nếu có một outbox operation khác còn chờ. Cần định nghĩa rõ `SYNCED` trong sản phẩm là **theo revision của note**, **theo toàn bộ outbox của account**, hay **theo từng attachment**. Nếu trạng thái đồng bộ cấp account vẫn còn operation khác, UI PENDING có thể đúng.

### 7.2. Side effect trong Compose không được tự tạo dữ liệu nhạy cảm trong log

Ví dụ dễ sai:

```kotlin
// KHÔNG DÙNG:
// LaunchedEffect(note.body) {
//     Log.d("Editor", "New body: " + note.body)
//     api.upload(note.body)
// }
```

`LaunchedEffect` có thể chạy lại khi key đổi hoặc composition được tạo mới. Nếu HTTP/save chạy trực tiếp trong Composable mà không có idempotency, lần xoay/recreate có thể tạo tác vụ trùng. Diagnostic event nên ghi:

- `EDITOR_OPENED` mỗi lần màn thực sự vào scope hiển thị.
- `SAVE_TAPPED` khi có user action, với `flowSlot` riêng.
- `SAVE_DISPATCHED` khi ViewModel bắt đầu use case.
- `ROOM_SAVE_COMMITTED` chỉ sau database transaction.
- `SYNC_STATUS_RENDERED` khi domain status thực sự chuyển, **không** log ở mỗi recomposition.

Nếu dùng `snapshotFlow` hay collect StateFlow để tạo diagnostic event, cân nhắc `distinctUntilChanged()` hoặc gắn state version để tránh hàng nghìn events cùng giá trị. Không thu lại người dùng gõ từng ký tự chỉ để biết tổng số recompositions.

### 7.3. Không thu text bằng semantics test

Trong test Compose, có thể kiểm tra rằng nút Lưu hoặc trạng thái sync xuất hiện:

```kotlin
// src/androidTest — minh họa khi đã có Compose test rule.
composeRule.onNodeWithTag("note-save-button")
    .assertExists()
    .performClick()

composeRule.onNodeWithTag("note-sync-status")
    .assertTextContains("Chờ đồng bộ")
```

Những assertion này hoạt động trên **test fixture giả**, không được tự động lấy `SemanticsNode.printToLog()` của màn ghi chú thật rồi đính kèm, vì semantics tree có thể chứa **text nhập, contentDescription, nhãn riêng**. Với bug report từ người dùng thật, thay vì dump toàn cây semantics, recorder chỉ xuất **enum `SAVE_BUTTON_ENABLED`, `SYNC_PENDING`, `EDITOR_VISIBLE`** nếu cần.

### 7.4. Làm sao phân biệt UI cũ với Room cũ?

Một tiến trình chẩn đoán an toàn:

1. Từ UI ghi `SYNC_STATUS_RENDERED(PENDING)`.
2. Từ repository ghi `ROOM_REVISION_OBSERVED(local=8, ack=8)` tại thời điểm truy vấn xác thực.
3. Từ ViewModel ghi `UI_STATE_REDUCED(PENDING)` nếu reducer có state riêng.
4. So sánh cùng `accountSlot/noteSlot/processSessionId`.
5. Kiểm tra liệu `Room Flow` có subscribe theo note A nhưng route đã đổi sang B không.

Nếu Room ở revision 8/8 nhưng ViewModel render 8/7 cho **cùng note scope và sau khi DB phát update**, nghi ngờ collector/caching. Nếu Room vẫn 8/7, vấn đề chưa được chứng minh ở Compose. **Không bao giờ** thu title/body để phân biệt 8/7 và 8/8.

### 7.5. Ghi vòng đời để điều tra process death

Có thể ghi các sự kiện:

```text
PROCESS_SESSION_STARTED(processSession=P1)
ACTIVITY_STARTED(activitySlot=ACT1)
EDITOR_OPENED(noteSlot=N1)
APP_BACKGROUND
PROCESS_SESSION_STARTED(processSession=P2)
ACTIVITY_STARTED(activitySlot=ACT2)
RECOVERY_QUERY_FINISHED(pendingOpsBucket=ONE)
```

Việc có `P2` mới cho thấy có process session mới **trong phạm vi recorder**; để kết luận OS process death thật, bài test còn cần **thao tác tạo biến cố và bằng chứng PID/process exit** từ test driver. Không thêm tên process/UID máy hoặc stack trace thô khi code chỉ cần phân biệt P1/P2.

## 8. Room: thu bằng chứng giao dịch và migration mà không dump database

Room có thể cho biết **giao dịch đã commit chưa, schema version nào đang mở, số operation chờ và revision đang lưu**. Không cần xuất file `notes.db` hoặc chụp toàn bộ bảng notes.

### 8.1. Tách ranh giới Save ở repository

Ví dụ dùng một repository có transaction:

```kotlin
// Pseudocode dùng các dependency có sẵn trong ứng dụng.
// event record không chứa note.body hoặc token.
val flowSlot = diagnosticFlows.newFlowSlot()
recorder.record { elapsed ->
    DiagnosticEvent(
        code = DiagnosticCode.SAVE_DISPATCHED,
        timeFromRecorderStartMs = elapsed,
        flowSlot = flowSlot,
        noteSlot = noteSlots.noteSlot(accountId, noteId)
    )
}

try {
    val committedRevision = notesRepository.saveBody(
        accountId, noteId, draftBody
    )
    recorder.record { elapsed ->
        DiagnosticEvent(
            code = DiagnosticCode.ROOM_SAVE_COMMITTED,
            timeFromRecorderStartMs = elapsed,
            flowSlot = flowSlot,
            noteSlot = noteSlots.noteSlot(accountId, noteId),
            localRevision = committedRevision
        )
    }
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (error: Exception) {
    recorder.record { elapsed ->
        DiagnosticEvent(
            code = DiagnosticCode.ROOM_SAVE_FAILED,
            timeFromRecorderStartMs = elapsed,
            flowSlot = flowSlot,
            noteSlot = noteSlots.noteSlot(accountId, noteId),
            failure = classifySaveFailure(error)
        )
    }
}
```

**Đây là mã ghép/pseudocode**, cần import coroutine types và nối repository, recorder, slot registry thật trong ứng dụng. Nếu process chết giữa Room commit và event recorder, có thể **không có log `ROOM_SAVE_COMMITTED` dù transaction đã thành công**. Khi điều tra phải đọc Room **qua câu query đã giới hạn trường** để xác minh revision, không suy mất data chỉ từ thiếu event.

### 8.2. Chỉ query metadata kỹ thuật cần thiết

Một DAO dành cho diagnostics có thể truy vấn số revision, không truy vấn title/body:

```kotlin
// com.example.notes.diagnostics.NoteRevisionDao.kt
package com.example.notes.diagnostics

import androidx.room.Dao
import androidx.room.Query

data class NoteRevisionRow(
    val localRevision: Long,
    val acknowledgedRevision: Long
)

@Dao
interface NoteRevisionDao {
    @Query("""
        SELECT localRevision, acknowledgedRevision
        FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun readRevision(
        accountId: String,
        noteId: String
    ): NoteRevisionRow?
}
```

**Chú thích:** DAO trên chỉ là ví dụ bổ sung nếu bảng `notes` có hai cột revision như tình huống; cấu trúc app thực cần đối chiếu Entity hiện tại. Nếu account/note không tồn tại, ghi một mã `ROW_NOT_FOUND`; không xuất raw ID để support tự đi tìm. Dù truy vấn chỉ đọc metadata, nó vẫn phải tôn trọng **session authorization** và giới hạn truy cập của app.

### 8.3. Không bật SQL query logging toàn cục trong production

Các nguồn leak phổ biến:

- SQL bind arguments có thể chứa `note.body`, `title`, search query hoặc URI.
- SQLite error/constraint message có thể in giá trị vi phạm.
- Room query callback/debug logger có thể ghi SQL có literal hoặc arguments.
- Một bản database export chứa bảng note/outbox, cả nội dung offline chưa lên server.
- Tracing instrumented test có thể vô tình ghi statement hoặc result row.

Thay vì:

```text
INSERT INTO notes(..., body) VALUES ('acct-A', '...', 'NỘI DUNG THẬT')
```

Chỉ ghi:

```text
ROOM_TRANSACTION_STARTED(flow=F1, tableGroup=NOTES_AND_OUTBOX)
ROOM_SAVE_COMMITTED(flow=F1, localRevision=8)
OUTBOX_PENDING_BUCKET=ONE
```

Nếu cần kiểm tra migration, log schema version và **mã bước migration** (ví dụ `MIGRATION_4_TO_5_STARTED`, `MIGRATION_SCHEMA_VALIDATION_FAILED`) nhưng **không** dump SQLite database. Lỗi migration có thể đi kèm SQL và values trong exception message: giữ full trace **chỉ trong môi trường test nhân tạo có dữ liệu giả**, không mặc định xuất từ máy người dùng.

### 8.4. Kiểm tra transaction và row count mà không lộ nội dung

Một tình huống Room Save + outbox:

| Sự kiện | Trường đủ để kết luận |
| --- | --- |
| Save nhận yêu cầu | `flowSlot=F1`, `localRevisionBefore=7` |
| Transaction commit | `localRevisionAfter=8`, `outboxOperationSlot=O1` |
| Worker nhìn outbox | `pendingCountBucket=ONE`, `operationSlot=O1` |
| Backend ACK | `ackRevision=8`, `operationSlot=O1` |
| Room cập nhật ACK | `localRevision=8`, `acknowledgedRevision=8` |

**Lưu ý:** số revision và số operation là metadata có thể thu có điều kiện; đừng xuất **mọi note ID và timestamp** nếu chỉ cần một note đang tái hiện. Nếu lỗi phụ thuộc thứ tự nhiều note, tạo slot `N1/N2` trong một lượt và báo trạng thái từng slot, không đưa title để dễ nhớ.

### 8.5. Đổi tài khoản và dữ liệu legacy

Nếu app vừa migration dữ liệu `legacy-local` rồi user đăng nhập B, recorder có thể ghi:

```text
SESSION_CHANGED(from=A1, to=A2)
RECOVERY_QUERY_FINISHED(scope=LEGACY, pendingCountBucket=ONE)
WORK_DEFERRED(reason=WAITING_AUTH)
```

Trường `scope=LEGACY` là một **enum kỹ thuật**, không phải user ID. Không đính kèm ghi chú legacy để kỹ sư “tự chọn chủ”; đây là dữ liệu có thể thuộc người khác trên thiết bị dùng chung. Quy tắc claim/authorization phải được giải quyết riêng, không nhờ dữ liệu chẩn đoán làm đường vòng.

## 9. WorkManager, mạng và xác thực: không dùng raw request/response

Lỗi đồng bộ offline thường liên quan **WorkManager constraints**, `runAttemptCount`, HTTP response, session sai hoặc backend idempotency. Các chỉ số này có thể thu **không cần** request body.

### 9.1. WorkManager có nhiều lớp trạng thái

| Sự kiện | Ý nghĩa | Chưa thể kết luận |
| --- | --- | --- |
| `WORK_ENQUEUED` | WorkRequest được tạo/lên lịch theo policy. | Work đã chạy hoặc server đã nhận. |
| `WORK_STARTED` | Worker bắt đầu lượt xử lý. | Operation đã upload thành công. |
| `WORK_RETRY_SCHEDULED` | Một lượt trả retry/được reschedule. | Toàn bộ domain operation chắc chắn sẽ thành công. |
| `WorkInfo.State.SUCCEEDED` | Worker kết thúc thành công theo implementation. | Mọi note/outbox đã ACK, nếu use case chỉ làm một pass. |
| `SERVER_ACK_OBSERVED` | Client/backend adapter đã thấy kết quả ACK. | Room đã commit ACK. |
| `ACK_STORED_IN_ROOM` | Room đã lưu state ACK sau transaction. | Backend không bao giờ revoke hoặc phát hiện conflict sau này. |

WorkManager `Data` cũng có thể bị truy vấn bằng tooling hoặc lưu trong database nội bộ, nên **không nhét note body, bearer token, raw content URI, ảnh hoặc SQL statement** vào input/output. Chỉ truyền **ID operation nhỏ** trong app nếu policy yêu cầu; gói diagnostic vẫn phải chuyển ID đó thành slot trước khi xuất.

### 9.2. Ghi trạng thái WorkInfo theo kiểu dữ liệu an toàn

```kotlin
// Ví dụ helper chuyển trạng thái Worker thành enum,
// không đưa work tags/inputData/outputData vào report.
import androidx.work.WorkInfo

enum class WorkStateCode {
    ENQUEUED, RUNNING, SUCCEEDED, FAILED,
    BLOCKED, CANCELLED, UNKNOWN
}

fun toCode(state: WorkInfo.State): WorkStateCode =
    when (state) {
        WorkInfo.State.ENQUEUED -> WorkStateCode.ENQUEUED
        WorkInfo.State.RUNNING -> WorkStateCode.RUNNING
        WorkInfo.State.SUCCEEDED -> WorkStateCode.SUCCEEDED
        WorkInfo.State.FAILED -> WorkStateCode.FAILED
        WorkInfo.State.BLOCKED -> WorkStateCode.BLOCKED
        WorkInfo.State.CANCELLED -> WorkStateCode.CANCELLED
    }
```

Sự kiện có thể thêm `runAttemptCount` đã giới hạn/bucket, `NetworkType.CONNECTED/UNMETERED`, và mã nguyên nhân `NO_NETWORK/WAITING_AUTH/SERVER_5XX`. **Không** dùng `workInfo.tags.toString()` khi tags chứa raw accountId/noteId. Nên tránh đặt PII vào unique-work name, tag hoặc debug log ngay từ thiết kế scheduler.

### 9.3. HTTP evidence chỉ cần endpoint template và kết quả

Ví dụ:

```text
API_REQUEST_FINISHED
  endpoint: SYNC_NOTES
  method: POST
  status: 503
  durationBucket: 1-3s
  attemptBucket: SECOND
  operationSlot: O1
```

Những thứ **không** được đưa vào:

```text
POST /v1/users/<email>/notes/<real-note-id>?token=<secret>
Authorization: Bearer <secret>
Cookie: session=<secret>
{"title":"Nội dung thật","body":"Thông tin riêng tư"}
<HTTP response body từ server>
```

Trong implementation, endpoint được ánh xạ về enum cố định như `SYNC_NOTES`, không sử dụng `request.url.toString()` rồi regex thay token. Query strings, headers, path parameters và JSON body có thể mang thông tin nhạy cảm. Status code và thời lượng đã chia bucket thường đủ để biết **lỗi mạng, lỗi 401, 403, 409 hay 5xx**.

### 9.4. Tránh HTTP BODY logging của thư viện mạng

Trong OkHttp hoặc thư viện tương tự, interceptor log mức **BODY** có thể ghi toàn bộ nội dung ghi chú và token. Trong debug build cũng có nguy cơ nếu tester dùng dữ liệu thật rồi chia sẻ logcat. Một chính sách tốt:

- Production **không bật BODY/HEADERS logging** cho request ghi chú/ảnh.
- Chỉ phát event từ **network adapter do app kiểm soát**, trước khi chuyển thành báo cáo.
- Không log raw URL; map `RequestRoute.SYNC_NOTES` từ định danh route đã biết.
- Không đưa response JSON vào exception message công khai.
- Trong môi trường test nhân tạo, nếu cần kiểm tra payload, dùng fake payload và môi trường riêng; không tái sử dụng trên máy người dùng thật.

### 9.5. HTTP 401 và đổi account

Ví dụ user A có pending operation O1, nhưng app đã logout A/login B:

```text
WORK_STARTED(operationSlot=O1, accountSlot=A1)
SESSION_CHANGED(from=A1,to=A2)
WORK_DEFERRED(reason=WAITING_AUTH, accountSlot=A1)
```

Đây là bằng chứng một **hành vi an toàn**: không dùng token B để gửi note A. Nếu hệ thống thực sự gửi request dưới session B, chẩn đoán cần ghi mã `ACCOUNT_SCOPE_MISMATCH` và fail closed, **không** thêm email/token vào report như cách chứng minh. Backend và repository vẫn phải kiểm tra authorization.

### 9.6. HTTP 409/422, retry và idempotency

Không phải mọi mã lỗi đều nên retry:

- `503/timeout`: có thể retry theo backoff nếu operation idempotent; timeout **không chứng minh server chưa commit**.
- `401`: cần refresh/auth hoặc chờ đăng nhập đúng account; không lặp vô hạn bằng token sai.
- `403`: quyền không hợp lệ, cần policy/authorization; không retry mù.
- `409`: conflict/revision mismatch cần reconciliation, không chỉ gửi lại body với ID mới.
- `422`: validation/payload không hợp lệ; cần xử lý người dùng hoặc sửa bug.

Diagnostic evidence nên ghi `HTTP_STATUS + DOMAIN_DECISION` (ví dụ `RETRYABLE/WAITING_AUTH/CONFLICT`), không ghi response body. Dùng **operation ID bền** ở domain để tránh tạo trùng khi server đã commit nhưng response bị mất; trong gói chỉ xuất `operationSlot`.

## 10. Những nguồn dữ liệu tưởng là “log kỹ thuật” nhưng có thể làm lộ ghi chú

Việc chuẩn hóa event code chỉ bảo vệ **kênh recorder do app viết**. Một ứng dụng còn có nhiều kênh gián tiếp: Android Logcat, bugreport, Crashlytics/Sentry, performance traces, screenshot, screen recording, database backup, heap dump, clipboard và thông báo hệ thống. Cần kiểm soát từng nguồn.

### 10.1. Logcat không phải gói support đã được lọc

Lệnh:

```bash
# Chỉ nên dùng trên thiết bị test do bạn kiểm soát,
# với dữ liệu giả; đầu ra chưa mặc định an toàn để chia sẻ.
adb logcat -d
```

có thể thu **logs từ app và nhiều thành phần hệ thống**, tùy quyền/phiên bản Android. Các logs có thể chứa raw URI, tên file, request URL, nội dung ngoại lệ, text nhập hoặc dữ liệu của thư viện bên thứ ba. **Không** gửi cả file logcat cho support chỉ vì đã lọc vài dòng chứa tag `Notes`. Ngay cả `Log.e(tag, "safe", throwable)` cũng có thể làm lộ giá trị nhạy cảm qua `Throwable.message` hoặc stack/cause.

Nếu cần log để điều tra **trên thiết bị test nhân tạo**, chỉ thu tag/sự kiện đã duyệt, dùng fixture không có dữ liệu thật và giữ file trong môi trường thử có quyền truy cập tối thiểu. **Gói gửi người dùng thật** phải được sinh từ **allowlisted recorder**, không bằng cách parse “mọi dòng trừ regex password”.

### 10.2. Bugreport và system traces

`adb bugreport` là công cụ hữu ích khi điều tra Android framework, ANR hoặc lỗi hệ thống, nhưng có thể chứa **logs, danh sách package/process, thông tin mạng, thời điểm sử dụng, dữ liệu hệ thống khác**. Đây **không** phải tài liệu mặc định để người dùng gửi cho một lỗi ghi chú thông thường.

Tương tự, Perfetto/System Trace, ANR trace và heap dump có thể chứa:

- Tên thread, route, file path, account-related labels.
- Raw stack/exception message có tham số.
- Một số chuỗi từ object trong heap, kể cả text ghi chú và token.
- Dữ liệu khác trên thiết bị không liên quan tới bug.

Khi cần những artifacts này cho sự cố khó, dùng **thiết bị thử với dữ liệu giả**, quy trình bảo vệ chuyên biệt, phạm vi chia sẻ hạn chế và thời hạn lưu rõ. Đừng gói chúng vào report chuẩn hay hứa rằng “đã ẩn tên ghi chú nên heap dump an toàn”.

### 10.3. Crash reports: custom keys cũng cần allowlist

Với Crashlytics hoặc SDK crash tương tự, các custom keys và breadcrumbs có thể được gửi tự động lên hệ thống bên ngoài. Không ghi:

```kotlin
// KHÔNG DÙNG:
// crashReporter.setCustomKey("note_title", note.title)
// crashReporter.setCustomKey("note_id", note.id)
// crashReporter.log("save body=" + note.body)
// crashReporter.recordException(
//     IllegalStateException("Could not open " + sourceUri)
// )
```

Nên dùng keys định kiểu đã duyệt như `screen=EDITOR`, `operation=SAVE`, `db_schema_version=5`, `failure_code=DB_CONSTRAINT`, `app_version_code=210`. Ngay cả **message của exception do SDK tự động thu** có thể chứa URL/SQL/URI; phân tích data flow SDK và cấu hình collection thật trước khi bật trong production.

Một vài SDK còn tự thu device identifier/network info hoặc thông tin môi trường. **Kiểm tra chính sách, tùy chọn thu thập và hợp đồng dữ liệu của từng SDK** thay vì suy rằng do app đã dùng enum nên mọi telemetry bên thứ ba đều an toàn.

### 10.4. Screenshot và video màn hình

Màn sổ tay có thể hiện:

- Title và body của ghi chú, checklist, nhắc việc.
- Tên album, ảnh đính kèm và thumbnail.
- Tên account, avatar, nội dung ô tìm kiếm, keyboard suggestion.
- Nội dung notification/toast ngoài dự kiến.

**Phương án mặc định:** thay ảnh/video bằng trạng thái UI có cấu trúc (`EDITOR_VISIBLE`, `SAVE_STATUS=SAVED_LOCALLY`, `BUTTON_ENABLED=true`). Nếu cần **chứng minh lỗi layout**, tốt hơn dùng **fixture ghi chú giả** trong test build và chụp màn hình ở đó.

Nếu thật sự phải thu screenshot từ người dùng, cần một quy trình **opt-in riêng**, hiển thị bản xem trước, công cụ che có thể kiểm tra, và giải thích nguy cơ còn vùng dữ liệu lộ. **Blur mặt chữ không luôn đủ**: tên file, metadata, accessibility overlay hoặc ảnh thu nhỏ có thể vẫn chứa thông tin; không tự chụp rồi upload ngầm.

### 10.5. Clipboard, intents, URI và FileProvider

Khi người dùng chia sẻ báo cáo:

- Không tự copy title/body vào clipboard để “điền bước tái hiện”.
- Không đặt nội dung note trong `Intent.EXTRA_TEXT` của email support.
- Không xuất `content://provider/path?query=...` nguyên văn; nó có thể chứa tên file/ID và quyền truy cập tạm.
- Dùng `FileProvider` để cấp **URI đọc có giới hạn** cho **file report đã kiểm tra**, không trỏ sang file database, thư mục ảnh hoặc cache chung.
- Gỡ/dọn file export cục bộ theo policy; lưu ý người nhận đã tải về **có thể giữ bản sao**, việc xóa file nguồn không thu hồi được bản người nhận.

**Cần phân biệt:** `FileProvider` là cơ chế chia sẻ một file app sở hữu, không phải API dùng để kiểm tra tính an toàn của nội dung file. Gói report phải được validate **trước** khi tạo URI và mở share sheet.

### 10.6. Analytics và search query

Những tên sự kiện như `search_query_submitted` thường bị gắn param `text=...`. Search text có thể chính là nội dung ghi chú hoặc thông tin nhạy cảm. Cho bug “tìm kiếm không trả kết quả”, chỉ cần:

```text
SEARCH_REQUESTED
  queryPresent: true
  filterMode: ALL_NOTES
  resultBucket: ZERO
  indexStatus: READY
```

Nếu lỗi chỉ xảy ra với một chuỗi đầu vào cụ thể, hãy tái hiện bằng **chuỗi giả tương đương về định dạng** như có Unicode, dấu nháy, newline, emoji, độ dài bucket, chứ không xin copy query riêng của người dùng vào ticket.

## 11. Chế độ chẩn đoán phải có phạm vi, quyền kiểm soát và thời hạn

Một recorder “tắt logging mặc định” là chưa đủ nếu thao tác chia sẻ của người dùng không rõ hoặc dữ liệu ở máy chủ bị giữ vô hạn. Thiết kế nên có **toàn bộ vòng đời**:

```text
User mở màn "Báo lỗi"
     │
     ▼
Mô tả dữ liệu sẽ thu + nút BẮT ĐẦU GHI
     │ user chủ động chấp nhận
     ▼
Recorder allowlist bật trong giới hạn (ví dụ <=5 phút)
     │ events bounded, không ảnh/body/token
     ▼
User nhấn DỪNG
     │
     ▼
Validate + loại bỏ dữ liệu quá mức
     │
     ▼
HIỂN THỊ BẢN XEM TRƯỚC DỄ ĐỌC
     │
     ├── Hủy/Xóa bản nháp → không gửi
     │
     └── Chia sẻ → user chọn nơi nhận theo chính sách
                     │
                     ▼
               Dọn file cục bộ theo TTL
```

**Ví dụ giới hạn:** 5 phút và tối đa 200 sự kiện cho một lượt; đây là **giá trị thiết kế minh họa**, không phải yêu cầu chuẩn của Android. Sản phẩm cần cân đối khả năng tái hiện, rủi ro, tài nguyên và thời gian của một lỗi phức tạp. Bật collection dài hơn hoặc gửi telemetry định kỳ cần thiết kế mục đích/quyền người dùng riêng, không ngầm dùng nút “Báo lỗi” làm consent vô thời hạn.

### 11.1. Màn xem trước phải cho biết chính xác dữ liệu sẽ xuất

Ví dụ:

```text
Báo cáo lỗi (bản xem trước)
-----------------------------------------
Mã báo cáo: R-8d4a...
App version: 210
Android API: 35
Thời lượng ghi: 2 phút 10 giây
Số sự kiện: 17
Số tài khoản đã tạo slot: 1
Số ghi chú đã tạo slot: 1

Những dữ liệu CÓ:
  - Mã lỗi, thao tác kỹ thuật, trạng thái đồng bộ
  - Số revision, trạng thái work, HTTP status
  - Mã report/process ngẫu nhiên

Những dữ liệu KHÔNG CÓ:
  - Tên hoặc nội dung ghi chú
  - Ảnh, vị trí, tên file, URL
  - Email/ID tài khoản, token, cookie
  - Logcat/bugreport/database đầy đủ

[Xem chi tiết từng sự kiện] [Hủy] [Chia sẻ]
```

Giao diện nói “KHÔNG CÓ” phải đúng với **file JSON thực tế**. Không làm một preview chỉ liệt kê event code trong khi file ZIP gửi đi lại kèm raw logs. Nếu không có khả năng xác minh nội dung xuất, không nên bật hành động chia sẻ.

### 11.2. Bảo vệ dữ liệu trong giai đoạn lưu tạm

Nếu report chỉ tồn tại trong RAM và người dùng hủy, xóa buffer. Nếu cần ghi ra disk:

- Dùng **app-private directory** và tên ngẫu nhiên; không dùng tên ghi chú.
- Chỉ ghi **đã sanitize/validate**, không lưu raw packet rồi tính “lọc sau”.
- Giới hạn dung lượng, số report tạm và thời gian (ví dụ xóa sau 24 giờ hoặc sớm hơn khi đã gửi/hủy).
- Xóa khi logout/account switch theo policy, tránh gói của session A được gửi khi session B đang dùng.
- Không đưa vào Android backup nếu không có yêu cầu rõ; cân nhắc thư mục `noBackupFilesDir` hoặc cấu hình backup phù hợp.
- Nếu cần mã hóa dữ liệu tạm, quản lý khóa an toàn và kiểm tra đường decrypt/cleanup; mã hóa **không biện minh cho việc thu body/token không cần thiết**.
- Với hồ sơ người dùng thật, tuyệt đối không debug bằng cách gắn cả file `notes.db` vào ZIP.

Khi report được gửi cho server support, server cũng phải có **kiểm soát truy cập, thời hạn lưu/xóa, kiểm toán truy cập và chính sách chia sẻ phù hợp**. Độ an toàn của file không chỉ là bài toán Kotlin trong app.

### 11.3. Không thu tự động khi user từ chối

Các trạng thái UI:

| Hành động | Hành vi recorder |
| --- | --- |
| User chưa bật chẩn đoán | Không tạo report mới hoặc tự thu một loạt state chi tiết. |
| User bật trong phạm vi đã thông báo | Bắt đầu buffer có giới hạn/allowlist. |
| User bấm Dừng | Ngừng thu và mở preview. |
| User bấm Hủy | Xóa bản report draft cục bộ theo policy, không upload. |
| User bấm Chia sẻ | Chỉ chuyển file đã validate theo hành động người dùng. |
| User thoát/logout/chuyển account | Dừng hoặc reset theo policy; không nối report hai account ngầm. |
| App bị kill | Nếu không có checkpoint an toàn, báo có thể mất events RAM. |

**Crash reporting thông thường có thể có chính sách collection riêng**; không tuyên bố rằng nút tắt recorder của bài sẽ tự tắt mọi SDK/crash telemetry trong ứng dụng. Phải kiểm tra cả collection mechanism khác và giải thích chính xác với người dùng.

### 11.4. Consent không làm mọi dữ liệu đều được phép

Ngay cả khi user đồng ý chia sẻ báo cáo, application **không nên** tự thu token bí mật, dữ liệu của tài khoản khác, toàn bộ database, private attachments hoặc raw body khi những thứ đó không cần cho mục tiêu chẩn đoán. Quyền truy cập vào dữ liệu còn được kiểm soát bởi session/auth, phân quyền nội bộ và yêu cầu pháp lý/chính sách liên quan. **Giảm thiểu dữ liệu** là lựa chọn kiến trúc trước khi hỏi người dùng bấm OK.

## 12. Tạo gói báo cáo chỉ từ schema đã xác thực

Một file JSON nhỏ, có version schema và các events hữu hạn, dễ tự kiểm tra hơn một ZIP chứa hàng chục artifacts không rõ nguồn. **Không dùng reflection để serialize mọi field của ViewModel/Room Entity/Throwable**; hãy chuyển `DiagnosticEvent` qua một writer có mapping trường rõ ràng.

### 12.1. Ví dụ serialize một event đã allowlist

```kotlin
// com.example.notes.diagnostics.SafeEventJson.kt
package com.example.notes.diagnostics

import org.json.JSONObject

private val accountPattern = Regex("""A[1-9][0-9]{0,3}""")
private val notePattern = Regex("""N[1-9][0-9]{0,3}""")
private val operationPattern = Regex("""O[1-9][0-9]{0,3}""")
private val flowPattern = Regex("""F[1-9][0-9]{0,3}""")

private fun checkSlot(
    slot: String?,
    pattern: Regex
): String? {
    if (slot == null) return null
    require(pattern.matches(slot))
    return slot
}

fun DiagnosticEvent.toSafeJson(): JSONObject {
    require(timeFromRecorderStartMs >= 0L)
    localRevision?.let { require(it >= 0L) }
    acknowledgedRevision?.let { require(it >= 0L) }
    attemptBucket?.let { require(it in 0..20) }
    httpStatusCode?.let { require(it in 100..599) }

    return JSONObject().apply {
        put("code", code.name)
        put("elapsedMs", timeFromRecorderStartMs)
        put("screen", screen.name)
        put("status", status.name)
        put("failure", failure.name)
        put("endpoint", endpoint.name)

        checkSlot(accountSlot, accountPattern)?.let {
            put("accountSlot", it)
        }
        checkSlot(noteSlot, notePattern)?.let {
            put("noteSlot", it)
        }
        checkSlot(operationSlot, operationPattern)?.let {
            put("operationSlot", it)
        }
        checkSlot(flowSlot, flowPattern)?.let {
            put("flowSlot", it)
        }

        localRevision?.let { put("localRevision", it) }
        acknowledgedRevision?.let {
            put("acknowledgedRevision", it)
        }
        attemptBucket?.let { put("attemptBucket", it) }
        httpStatusCode?.let { put("httpStatusCode", it) }
    }
}
```

**Giới hạn của ví dụ:** chỉ những field đã nêu có thể được serialize; không có đường nhập body, token, URI hoặc raw URL. `flowSlot` có pattern `F1/F2/...` nhưng **phải được cấp bởi một registry của lượt báo cáo**, không dùng arbitrary string người dùng gõ. Một kiểm thử nên cố gắng đưa `flowSlot="token=..."` và xác nhận writer **từ chối export**. Nếu cần thêm trường, phải trải qua review privacy và test cập nhật, không cho phép map extension bất kỳ.

### 12.2. Định dạng báo cáo với schema version

```json
{
  "schemaVersion": 1,
  "reportId": "R-8d4a9e2c",
  "processSessionId": "P-7c08b0d1",
  "appVersionCode": 210,
  "androidApi": 35,
  "scenario": "OFFLINE_SAVE_ACK_STALE",
  "events": [
    {
      "code": "SAVE_DISPATCHED",
      "elapsedMs": 120,
      "screen": "EDITOR",
      "status": "NONE",
      "failure": "NONE",
      "endpoint": "NONE",
      "accountSlot": "A1",
      "noteSlot": "N1",
      "flowSlot": "F1",
      "localRevision": 7
    },
    {
      "code": "ROOM_SAVE_COMMITTED",
      "elapsedMs": 178,
      "screen": "EDITOR",
      "status": "NONE",
      "failure": "NONE",
      "endpoint": "NONE",
      "accountSlot": "A1",
      "noteSlot": "N1",
      "flowSlot": "F1",
      "localRevision": 8
    }
  ]
}
```

**JSON trên là dữ liệu giả để đọc, không phải kết quả ứng dụng đã chạy.** `reportId/processSessionId` trong sản phẩm phải được tạo từ bộ sinh ID ngẫu nhiên và có phạm vi/TTL; các giá trị rút gọn trong ví dụ không phải thuật toán bảo mật. Ngoài validation từng event, writer cần kiểm tra top-level schema, scenario enum, số events, size cap, và ngăn chèn extra key.

### 12.3. Export cần tạo file và chia sẻ thế nào?

Một pipeline hợp lý:

1. User bấm Dừng → recorder `snapshot()`.
2. Validate **mọi** event với `toSafeJson()`, kiểm tra số event và gói bytes tối đa.
3. Tạo nội dung JSON **chỉ từ allowlist**, không lấy nguyên object serialization của UI state.
4. Hiển thị **bản xem trước dựa trên đúng bytes sẽ ghi ra file**.
5. User chọn chia sẻ → tạo file tại app-private cache/no-backup với tên ngẫu nhiên.
6. Dùng FileProvider tạo URI cho **đúng file report**, chỉ cấp quyền đọc cho app nhận theo lựa chọn user.
7. Sau khi hoàn tất/hủy và theo TTL, dọn file tạm; không tự xóa những bản bên nhận đã lưu.

```kotlin
// Pseudocode bước quyết định: không trực tiếp đính kèm
// database/logcat/screenshot trong share intent.
// val events = recorder.snapshot()
// val jsonEvents = JSONArray()
// events.forEach { jsonEvents.put(it.toSafeJson()) }
// val packet = buildValidatedReportJson(jsonEvents, metadata)
// showPreview(packet.toString(2))
// if (userExplicitlyChoosesShare) {
//     val reportFile = savePrivateValidatedJson(packet)
//     val uri = FileProvider.getUriForFile(
//         context, context.packageName + ".diagnostics", reportFile
//     )
//     openChooserWithReadGrant(uri, "application/json")
// }
```

**Đây là khung quy trình, không phải code chạy độc lập.** `savePrivateValidatedJson` phải có quota/TTL, `FileProvider` khai báo authorities/paths chặt và chooser/intent có quyền đọc phù hợp. Không tự mở thư mục `filesDir` hoặc chia sẻ wildcard mọi file cache chỉ vì muốn giảm công setup.

### 12.4. Xử lý quá giới hạn, thiếu consent và lỗi serialization

Nếu báo cáo lớn hơn giới hạn, không cắt ngẫu nhiên phần đuôi khiến thiếu nguyên nhân:

- Giới hạn ring buffer trước khi thu, ưu tiên event cốt lõi và marker `EVENTS_DROPPED` (mã cho biết có mất dữ liệu).
- Khi thiếu event then chốt, **ghi INCONCLUSIVE** thay vì tự bịa Room/ACK state.
- Khi JSON validation lỗi, **không fallback** sang ghi raw `event.toString()` hoặc `Throwable.stackTraceToString()`.
- Nếu người dùng chưa chủ động cho phép chia sẻ, **không upload background**.
- Nếu lỗi file I/O, thông báo “Không thể tạo báo cáo; vui lòng thử lại” và giữ app ghi chú hoạt động, không nhét note data vào thông điệp lỗi.

Gói được làm sạch có thể vẫn chứa metadata nhạy cảm khi kết hợp đủ nhiều sự kiện; vì thế thời hạn, scope, quyền người nhận và review schema vẫn quan trọng.

## 13. Kiểm thử riêng tư và tính hữu ích của bằng chứng

Không đủ để tác giả nói “code của tôi không log `note.body`”. Phải có test **tự động** cho report writer và **thử tái hiện thật** với dữ liệu giả chứa các chuỗi khiến pipeline dễ lộ. Cần đo hai tiêu chí độc lập:

1. **Privacy:** nội dung bị cấm không xuất hiện trong gói, kể cả khi đầu vào có Unicode, dấu nháy, URL query, token hoặc exception message.
2. **Diagnostic value:** report còn đủ event order và trạng thái để phân biệt các đường lỗi; một file rỗng hoàn toàn thì không làm lộ dữ liệu nhưng cũng **không đáp ứng mục tiêu chẩn đoán**.

### 13.1. Fixture nhạy cảm nhân tạo

Chỉ dùng các giá trị **giả, không phải bí mật thật**:

| Kiểu đầu vào | Giá trị test giả | Bằng chứng được phép xuất |
| --- | --- | --- |
| Title | “Nhật ký riêng: kế hoạch cuối tuần” | Không title, chỉ `noteSlot=N1`. |
| Body | “Mã tạm TEST-123\\nNgười liên hệ giả” | Không body, chỉ `draftPresent=true`/revision. |
| Email | `tester.private@example.test` | Không email, chỉ accountSlot. |
| Bearer token | `TEST_TOKEN_DO_NOT_EXPORT` | Không token; mã lỗi auth nếu cần. |
| File URI | `content://fake.provider/private/secret.png` | Không URI, chỉ sourceType enum/READ_FAILED. |
| Network path | `/v1/accounts/private/notes/note42?key=fake` | Không raw path/query; endpoint enum `SYNC_NOTES`. |
| Error message | “constraint failed for TEST-123” | Không message; `DB_CONSTRAINT`. |
| Bitmap/EXIF | Ảnh giả có metadata GPS thử | Không file hoặc EXIF trong report mặc định. |

Không dùng dữ liệu thật chỉ để “test redaction trên trường hợp khó”. Dùng ký tự giả có dấu, emoji, quote, dấu xuống dòng và chuỗi giống token vì chúng giúp bắt lỗi serialization mà không làm lộ bí mật.

### 13.2. Unit test: report chỉ chứa allowlist và slot

```kotlin
// src/androidTest/.../SafeDiagnosticEventTest.kt
package com.example.notes.diagnostics

import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SafeDiagnosticEventTest {
    @Test
    fun reportDoesNotContainUserIdentifiers() {
        val registry = ReportSlotRegistry()
        val realAccountId = "tester.private@example.test"
        val realNoteId = "secret-note-id-42"

        val event = DiagnosticEvent(
            code = DiagnosticCode.ROOM_SAVE_COMMITTED,
            timeFromRecorderStartMs = 143,
            screen = DiagnosticScreen.EDITOR,
            accountSlot = registry.accountSlot(realAccountId),
            noteSlot = registry.noteSlot(
                realAccountId, realNoteId
            ),
            flowSlot = "F1",
            localRevision = 8
        )
        val exported = event.toSafeJson().toString()

        assertEquals("A1", event.accountSlot)
        assertEquals("N1", event.noteSlot)
        assertTrue(exported.contains("ROOM_SAVE_COMMITTED"))
        assertTrue(exported.contains("localRevision"))
        assertFalse(exported.contains(realAccountId))
        assertFalse(exported.contains(realNoteId))
        assertFalse(exported.contains("noteBody"))
        assertFalse(exported.contains("noteTitle"))
    }

    @Test
    fun invalidSlotCannotBeExported() {
        val event = DiagnosticEvent(
            code = DiagnosticCode.SAVE_TAPPED,
            timeFromRecorderStartMs = 100,
            accountSlot = "Bearer TEST_TOKEN_DO_NOT_EXPORT"
        )
        assertThrows(IllegalArgumentException::class.java) {
            event.toSafeJson()
        }
    }

    @Test
    fun structuredStatusCanStillIdentifyMissingAck() {
        val event = DiagnosticEvent(
            code = DiagnosticCode.SYNC_STATUS_RENDERED,
            timeFromRecorderStartMs = 420,
            accountSlot = "A1",
            noteSlot = "N1",
            localRevision = 8,
            acknowledgedRevision = 7,
            status = DiagnosticStatus.PENDING
        )
        val json = event.toSafeJson()
        assertEquals("PENDING", json.getString("status"))
        assertEquals(8L, json.getLong("localRevision"))
        assertEquals(
            7L, json.getLong("acknowledgedRevision")
        )
    }
}
```

**Test environment:** ví dụ đặt trong `androidTest` vì serializer sử dụng `org.json.JSONObject` từ Android và cần một emulator/thiết bị kiểm thử. Nếu muốn đưa các phép thử này sang JVM `src/test`, cấu hình một thư viện JSON JVM phù hợp thay vì dựa vào stub `android.jar` không triển khai thực. `assertThrows()` cần JUnit version hỗ trợ hoặc cách assertion exception tương đương. **Không** “chữa” test bằng cách bỏ validation để writer nhận mọi chuỗi.

### 13.3. Test must fail nếu developer thêm field nhạy cảm

Giả sử một developer sửa serializer:

```kotlin
// SAI - demo điều không được thêm:
// put("noteTitle", note.title)
// put("exceptionMessage", error.message)
// put("requestUrl", request.url.toString())
```

Các unit tests dựa vào một vài chuỗi cấm **không đủ bao phủ mọi field mới**. Nên thêm **schema snapshot test** hoặc JSON key allowlist:

```kotlin
// Chỉ kiểm tra một event không có optional field nào.
val expectedKeys = setOf(
    "code", "elapsedMs", "screen", "status",
    "failure", "endpoint"
)
val json = DiagnosticEvent(
    code = DiagnosticCode.EDITOR_OPENED,
    timeFromRecorderStartMs = 0
).toSafeJson()

val actualKeys = json.keys().asSequence().toSet()
assertEquals(expectedKeys, actualKeys)
```

Trong project thật, kiểm tra **tất cả biến thể optional fields** và review khi schemaVersion tăng. Một thay đổi bất ngờ trong JSON cần làm test fail để đội kỹ thuật phải đánh giá lại privacy, không âm thầm bổ sung `noteTitle` hoặc raw HTTP message vào gói.

### 13.4. Ma trận 20 ca privacy và tái hiện

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| P01 | Event save có account/note ID giả dài. | Export chỉ chứa slot, không có ID gốc. |
| P02 | Title có Unicode, emoji và dấu nháy. | Title không xuất hiện ở file JSON/preview. |
| P03 | Body chứa newline, chuỗi giống mật khẩu. | Không có body hoặc giá trị tương tự. |
| P04 | HTTP URL chứa query token. | Chỉ endpoint enum/status, không URL/path/query. |
| P05 | HTTP 503, response body chứa note. | Không xuất response body, vẫn có 503/retry. |
| P06 | Exception message chứa SQL bind arg. | Chỉ failure enum, không message/SQL. |
| P07 | WorkManager input Data có raw note ID (thiết kế sai). | Report không serialize InputData; sửa scheduler để không lưu PII. |
| P08 | App khác trong thiết bị có logcat chứa dữ liệu. | Report không thu raw logcat/bugreport. |
| P09 | Screenshot màn editor có title/ảnh. | Không tự đính kèm screenshot. |
| P10 | Người dùng không bấm Bắt đầu. | Recorder chi tiết không tự bật cho lượt này. |
| P11 | Người dùng bấm Hủy. | Không upload, dọn report draft. |
| P12 | User bấm Chia sẻ. | Chỉ file đã validate được chia sẻ, có preview đúng file. |
| P13 | Bật recorder quá thời hạn/số events. | Giới hạn được áp dụng, có marker mất dữ liệu nếu thiết kế. |
| P14 | User logout A/login B. | Không nối ID thật A/B; reset/dừng theo policy. |
| P15 | Slot nhận string chứa `Bearer TEST_...`. | Validation từ chối xuất. |
| P16 | App process death làm mất RAM buffer. | Không tự tuyên bố có toàn bộ timeline trước kill. |
| P17 | Đã checkpoint allowlisted report trước kill. | Báo cáo hai pha có process IDs, không có ID thật/note body. |
| P18 | Backend đã ACK nhưng Room chưa commit. | Hai event riêng cho ACK nhận và ACK lưu, đủ phân biệt lỗi. |
| P19 | Room ackRevision=8 nhưng UI PENDING. | Có evidence domain/UI, không cần raw body. |
| P20 | Server support nhận file. | Truy cập bị giới hạn, TTL/retention được áp dụng, không lộ data của account khác. |

### 13.5. Test end-to-end của hệ thống xuất report

Một bài test tích hợp nên:

1. Tạo **Room fixture giả** với title/body/URI chứa chuỗi test nhạy cảm.
2. Thực hiện màn Editor → Save → WorkManager fake → API fake 503 rồi ACK.
3. Bật diagnostic mode, dừng và **export JSON thật** qua serializer/file writer.
4. Đọc file được ghi (test-only), kiểm tra **không chứa** chuỗi giả đã chèn.
5. Assert file có `SAVE_DISPATCHED`, `ROOM_SAVE_COMMITTED`, `API_REQUEST_FINISHED`, `ACK_STORED_IN_ROOM` và thứ tự/scope phù hợp.
6. Assert preview trên UI phản ánh **đúng nội dung JSON** sắp chia sẻ.
7. Hủy chia sẻ, kiểm tra file tạm được dọn theo policy và không có network upload ngầm.
8. Thử process restart: nếu không checkpoint, expected thiếu events trước kill; nếu checkpoint an toàn, file gộp vẫn không có raw content.

**PASS privacy** khi các kênh được phạm vi kiểm thử thực sự bao phủ không lộ dữ liệu cấm. **PASS chẩn đoán** khi report đủ bằng chứng phân nhánh. **FAIL** nếu có title/body/token/raw URI/HTTP body lộ hoặc có upload không được cho phép. **INCONCLUSIVE** nếu chỉ kiểm tra model object nhưng không đọc file export, hoặc chưa kiểm tra SDK telemetry khác đang bật.

### 13.6. Khi test không thể tái hiện lỗi thật

Nếu lỗi chỉ xuất hiện ở người dùng có dữ liệu đặc thù, không nên lập tức yêu cầu bản sao note:

- Dùng fixture giả **giống về cấu trúc**: Unicode, số dòng, ảnh nhiều kiểu, offline/online sequence.
- Thu **mã trường hợp** (ví dụ `HAS_ATTACHMENT=true`) thay vì nội dung.
- Thử với app build/Android API/version đúng.
- Tăng độ chi tiết **cho đúng event domain** trong thời gian ngắn, không bật log toàn bộ hệ thống.
- Nếu không có điều kiện tái hiện hợp lệ, ghi **INCONCLUSIVE** kèm lý do và phần bằng chứng còn thiếu.

Đừng cố “khôi phục nội dung người dùng” từ bug report để bù cho thiếu test fixture; mục tiêu là sửa lỗi mà không tạo thêm một sự cố riêng tư.

## 14. Lỗi thường gặp khi thu thập bằng chứng chẩn đoán

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Bắt người dùng gửi screenshot mọi lần gặp lỗi. | Có thể lộ title/body, ảnh và keyboard suggestions. | Ưu tiên UI state enum; dùng screenshot với dữ liệu giả hoặc quy trình opt-in riêng. |
| Đính kèm `notes.db` “để kỹ sư xem”. | Lộ toàn bộ ghi chú và outbox chưa đồng bộ. | Query metadata tối thiểu theo note/account scope và event codes. |
| Chạy `adb logcat -d` rồi upload nguyên file. | Có thể lộ dữ liệu của app/hệ thống khác. | Recorder allowlist của app, chỉ dùng logcat trong test fixture giả có kiểm soát. |
| Thu `adb bugreport` như file support chuẩn. | Thu rất nhiều dữ liệu hệ thống không liên quan. | Chỉ dùng khi cần điều tra hệ thống với quy trình riêng. |
| Log `Throwable.message`. | Exception có thể chứa URI, SQL values, HTTP body. | Phân loại mã lỗi enum, không serialize Throwable. |
| Gắn note title vào crash custom key. | Nội dung riêng tư bị gửi sang SDK telemetry. | Chỉ custom keys có schema giới hạn. |
| Đặt `HttpLoggingInterceptor.Level.BODY` ở production. | In nội dung ghi chú và token. | Tắt body/header logging; phát event route/status/duration từ adapter. |
| Dùng `request.url.toString()` rồi che `token=...` bằng regex. | URL có thể chứa note ID ở path/fragment và nhiều kiểu secret. | Ánh xạ endpoint template enum định trước. |
| Ghi WorkManager `inputData.toString()`. | InputData có thể chứa raw IDs/URI hoặc dữ liệu nhạy cảm. | Tránh PII trong Data, report chỉ workSlot/state/attempt. |
| Dùng hash body/title để “ẩn danh”. | Có thể bị đoán từ đầu vào ngắn; vẫn là fingerprint ổn định. | Không thu body/title/hash; dùng noteSlot tạm. |
| Hash tài khoản với SHA-256 không salt rồi giữ mã qua nhiều báo cáo. | Có thể liên kết các lượt của cùng một người dùng. | ID tạm theo report; nếu correlation dài hạn thật cần thì thiết kế riêng. |
| Dùng raw noteId dù nó là UUID. | Vẫn là định danh ổn định, có thể lộ qua URL/analytics khác. | Dùng slot N1 trong một lượt. |
| Dùng một slot N1 xuyên process mà không có mapping bền. | N1 có thể là hai note khác nhau sau restart. | Tách process IDs; nếu cần mapping, thiết kế scope/TTL/consent riêng. |
| Ghi tất cả event ở mỗi recomposition. | Nhiễu, đầy buffer, hao CPU và dễ lộ hành vi. | Chỉ log domain transition/thay đổi có nghĩa. |
| Phát `ROOM_SAVE_COMMITTED` trước khi transaction return. | Chẩn đoán báo “đã lưu” dù database rollback. | Ghi event sau commit; đối soát Room khi event mất. |
| Đồng nhất `WORK_SUCCEEDED` với server ACK. | Báo sai quá trình sync. | Event nhận ACK và commit ACK trong Room riêng. |
| Log HTTP 503 nhưng không log operation scope. | Khó biết retry của cùng yêu cầu hay yêu cầu mới. | Dùng report-local O1 và flow F1. |
| Không phân biệt localRev và ackRev. | Khó phân loại UI stale/DB stale/network pending. | Ghi số revision theo noteSlot và state ở các tầng. |
| Dùng accountId trong report để phát hiện account switch. | Lộ định danh và session mapping. | Ghi A1→A2, session generation thay đổi, mã scope mismatch. |
| User chưa bấm Báo lỗi nhưng recorder vẫn thu từng thao tác. | Vượt mục đích chẩn đoán đã thông báo. | Opt-in có giới hạn và on/off rõ, kiểm tra SDK telemetry độc lập. |
| Cho phép map `extra: Any` vào JSON. | Bất kỳ caller nào cũng có thể nhét body/Throwable. | Model typed và strict allowlist serializer. |
| Chỉ che dữ liệu ở màn preview, file export lại khác. | Người dùng không thấy dữ liệu thực đã chia sẻ. | Preview từ **đúng serialized bytes/file** sẽ gửi. |
| Lưu raw packet rồi nói sẽ redaction sau. | Raw packet có thể bị backup/crash/đọc bởi code khác. | Chỉ tạo allowlisted packet trước khi ghi disk. |
| Không giới hạn dung lượng/thời gian. | Tăng chi phí, rủi ro và lộ metadata hành vi. | Ring buffer/TTL/quota/report count; marker thiếu event. |
| Ghi tên file report theo title ghi chú. | Lộ title trong file manager/share sheet. | Tên ngẫu nhiên, không có PII. |
| Chia sẻ FileProvider trỏ cả thư mục notes. | App nhận có thể truy cập dữ liệu khác. | Chỉ cấp quyền đọc URI của file report đã validate. |
| Xóa file cục bộ rồi nói “đã thu hồi mọi bản sao”. | Bên nhận vẫn có bản sao được lưu. | Giải thích giới hạn sau chia sẻ, retention server riêng. |
| Ghi “PASS không lộ” vì unit test `toSafeJson()` thành công. | SDK/preview/FileProvider có thể phát thêm dữ liệu. | Test end-to-end đọc file xuất và rà soát kênh khác. |
| Chẩn đoán sai vì không có callback sau process death. | Process có thể chết ngay sau commit; event trong RAM mất. | Đọc Room bền, báo evidence gap, checkpoint an toàn nếu đã chuẩn bị. |
| Đổi nhiều điều kiện đồng thời khi tái hiện. | Không thể suy nguyên nhân từ một timeline mơ hồ. | Các ca độc lập có setup/expected/actual rõ. |
| Ghi “đã sửa” chỉ vì screenshot không còn lỗi. | Có thể là stale UI tạm hết, outbox vẫn lỗi. | Xác minh Room revision/outbox/server ACK qua tests. |

### 14.1. Đường quyết định khi lỗi có thể thuộc nhiều tầng

```text
User nói "đã lưu nhưng thấy cũ"
           │
           ▼
Có event ROOM_SAVE_COMMITTED?
           │
      ┌────┴─────┐
      │ có       │ không có
      ▼          ▼
Đọc Room rev    Không kết luận ngay:
và body state   process có thể chết trước record.
(không body)    Đọc Room metadata và logs an toàn.
      │
      ▼
Room localRevision mới như mong đợi?
      │
 ┌────┴────┐
 │ có      │ không
 ▼         ▼
Kiểm tra   Kiểm tra transaction/revision
ACK/Flow   hay thao tác Save chưa commit.
 │
 ▼
ackRevision < localRevision?
 │
 ├── có → kiểm tra outbox, WorkManager, HTTP, auth,
 │        ACK và conflict, KHÔNG đổ lỗi ngay cho UI.
 │
 └── không → kiểm tra UI status/reducer/Flow theo scope,
             và pending operations khác.
```

**Lưu ý:** đoạn cây quyết định không thực sự đọc nội dung ghi chú. “Đọc Room body state” có thể là **so sánh equality với snapshot hợp lệ ngay trong app** rồi chỉ xuất `MATCHES_EXPECTED=true/false` nếu fixture test có expected; trong report người dùng thật, **không xuất cả body hoặc hash body**. Nếu không có expected có thể kiểm chứng mà không lộ nội dung, chỉ dựa vào revision/transaction state và ghi rõ giới hạn kết luận.

### 14.2. Khi phải escalated diagnostics

Đôi lúc một lỗi khó như ANR/SQLite corruption cần stack/trace sâu hơn. **Đừng lặng lẽ mở rộng report chuẩn.** Tạo quy trình escalation riêng:

1. Xác định chính xác **câu hỏi kỹ thuật** chưa giải được.
2. Cố tái hiện bằng **tài khoản/ghi chú nhân tạo** trước.
3. Chỉ định artifact bổ sung tối thiểu, phạm vi thu và người được xem.
4. Đánh giá PII/secrets trong artifact và cách làm sạch/giới hạn truy cập.
5. Có hành động người dùng/thiết bị thử phù hợp và xác nhận thông tin chia sẻ.
6. Áp dụng TTL/retention và xóa sau điều tra theo policy.
7. Ghi rõ trong ticket artifact bổ sung **khác** gói allowlisted mặc định.

Ví dụ nếu cần một Android bugreport để điều tra lỗi hệ thống, chỉ thực hiện trên **thiết bị test dùng dữ liệu giả**, không thêm raw bugreport vào gói “Báo lỗi” thông thường của mọi người dùng.

### 14.3. Viết kết luận theo mức bằng chứng

| Kết luận có trách nhiệm | Điều kiện |
| --- | --- |
| “Đã tái hiện lỗi UI stale trong fake fixture.” | Room ackRevision mới, ViewModel/UI render cũ, case được lặp lại. |
| “Đang nghi ngờ callback ACK không được ghi Room.” | Có server ACK event nhưng thiếu Room commit; chưa kiểm tra DB. |
| “Chưa tái hiện lỗi trên thiết bị.” | Từng bước chạy nhưng actual không gặp lỗi, không tự suy từ report. |
| “Không đủ bằng chứng để xác định process death.” | Không ghi PID/process instance hoặc test driver không tạo được kill. |
| “Báo cáo mặc định không chứa note body/title.” | Đã kiểm tra **file export thực** và các đường dữ liệu trong phạm vi test. |
| “Mọi telemetry tuyệt đối không thể rò thông tin.” | **Không nên tuyên bố**: cần audit mọi SDK/kênh và hoàn cảnh triển khai. |

## 15. Bài thực hành: thu bằng chứng lỗi sổ tay mà không thu nội dung ghi chú

**Đề bài.** Ứng dụng `com.example.notes` viết Kotlin/Compose, dùng ViewModel/Flow, Room và WorkManager. User đang mở ghi chú thử thuộc `acct-A`. Khi offline, user chỉnh sửa rồi bấm Save. App có thể gặp lỗi hiển thị “Chờ đồng bộ” sau khi backend xác nhận. Bạn cần thiết kế **gói báo lỗi an toàn**, không thu nội dung riêng tư.

**Fixture giả cho mỗi ca:**

| Thuộc tính | Giá trị |
| --- | --- |
| App | versionCode **210**, Android API **35**, cửa sổ compact |
| Account nội bộ | `acct-A` (báo cáo chỉ xuất `A1`) |
| Note nội bộ | `note-42` (báo cáo chỉ xuất `N1`) |
| Tiêu đề giả | “Kế hoạch cuối tuần” |
| Nội dung đã lưu trước ca | “Họp nhóm lúc 09:00” |
| Nội dung draft mới | “Họp nhóm lúc 10:00” |
| localRevision ban đầu | **7** |
| acknowledgedRevision ban đầu | **7** |
| Outbox ban đầu | Không có operation pending |
| Khi bấm Save thành công | Room localRevision thành **8**, outbox operation mới `op-008` (report xuất `O1`) |
| Khi server ACK revision 8 | Room ackRevision **chỉ thành 8 sau khi repository commit ACK** |
| Dữ liệu report được phép | event code, A1/N1/O1/F1, revision, HTTP code, duration/attempt bucket |
| Dữ liệu cấm | title, body, draft text, email, token, raw URI/URL, HTTP body, ảnh, full database |

**Các ca A–H là độc lập.** Trước mỗi ca reset Room/WorkManager/test backend về fixture đầu, **không cộng dồn revision 8 hoặc ACK** từ ca trước. Token, email hay title nêu trong ca là **chuỗi giả thử pipeline**, không phải dữ liệu người dùng thật.

### 15.1. Ca A — Lưu offline và đồng bộ thành công

User bấm Save khi offline, Room commit localRevision 8 và tạo operation O1. Sau khi mạng CONNECTED, Worker gọi backend và server ACK revision 8; repository commit ackRevision 8. UI trở thành SYNCED.

**Câu hỏi:**

1. Nêu thứ tự tối thiểu của các event từ `SAVE_TAPPED` đến `SYNC_STATUS_RENDERED(SYNCED)`.
2. Phát `ROOM_SAVE_COMMITTED` tại thời điểm nào để tránh báo sai?
3. Những giá trị revision nào đủ chứng minh đã sync bản hiện tại?
4. Có cần đưa nội dung draft 10:00 vào JSON không?
5. WorkManager `SUCCEEDED` một mình có đủ chứng minh ACK không?

### 15.2. Ca B — Backend ACK nhưng UI vẫn PENDING

Độc lập với A: sau Save, backend đã xác nhận revision 8, event `SERVER_ACK_OBSERVED(O1,8)` tồn tại; **không có** `ACK_STORED_IN_ROOM`. Một truy vấn Room an toàn cho thấy localRevision **8**, acknowledgedRevision **7**. UI đang PENDING.

**Câu hỏi:**

1. Có đủ bằng chứng kết luận Compose render sai không?
2. Nên nghi bước nào trước giữa network adapter, repository cập nhật ACK, Room transaction và Flow?
3. Nên thêm event/assertion nào mà không query body?
4. Nếu request ACK commit timeout, có nên gửi operation mới O2 thay cho O1 không?
5. Vì sao không lấy raw HTTP response body làm bằng chứng đầu tiên?

### 15.3. Ca C — Room đã ACK nhưng UI PENDING

Độc lập với A/B: Room đã lưu localRevision **8**, ackRevision **8** và không còn pending operation của note N1. Giao diện vẫn hiển thị PENDING; ViewModel mới được tạo sau navigation.

**Câu hỏi:**

1. Với điều kiện pending của note đã bằng 0, UI dự kiến là gì?
2. Cần so sánh những event nào trong repository/Flow/Compose?
3. Nếu ViewModel đang subscribe accountSlot A2 thay vì A1, lỗi thuộc loại nào?
4. Có cần nội dung ghi chú để phân biệt localRev 8/ackRev 8 không?
5. Nếu còn một operation khác của **account A1** và UI hiển thị trạng thái **toàn tài khoản**, expected có thay đổi không?

### 15.4. Ca D — Exception và URL vô tình chứa bí mật

Độc lập với A–C: một code cũ tạo error message `"Failed note Kế hoạch cuối tuần at content://fake/private/img.png"`; network interceptor in một request giả chứa `Authorization: Bearer TEST_TOKEN_DO_NOT_EXPORT`.

**Câu hỏi:**

1. Có nên đưa `Throwable.message` hoặc `request.url.toString()` vào report?
2. Có nên upload logcat để “bắt đủ lỗi” không?
3. Những mã enum nào có thể dùng thay các chuỗi thô?
4. Nếu chỉ che `TEST_TOKEN_DO_NOT_EXPORT` bằng regex rồi lưu phần còn lại, có đủ an toàn không?
5. Viết một assertion để chắc chắn file JSON không chứa title, URI và token giả.

### 15.5. Ca E — Process death làm mất buffer trong RAM

Độc lập với A–D: user chủ động bật diagnostic mode. Trước khi save event được export, Android kill process nền. App mở lại có Room localRevision **8**, ackRevision **7**, outbox O1 còn pending; nhưng recorder RAM của process cũ đã mất.

**Câu hỏi:**

1. Không thấy `ROOM_SAVE_COMMITTED` trong report của process mới có chứng minh Room chưa commit không?
2. Cần đọc dữ liệu bền nào để xác nhận Save?
3. Muốn có timeline P1 trước kill, nên checkpoint những gì và ở đâu?
4. Có thể mặc định N1 process P1 là cùng note với N1 process P2 không?
5. Nếu chưa có cơ chế mapping/đồng hồ liên process, kết luận về event order nên ghi thế nào?

### 15.6. Ca F — Đổi tài khoản trong lúc Worker retry

Độc lập với A–E: pending operation O1 của A1 vẫn đang chờ mạng. User logout account A rồi login B. WorkManager kiểm tra session và **không gửi note A bằng bearer token B**.

**Câu hỏi:**

1. Những event/slot nào đủ mô tả session switch?
2. Có cần email của A/B để chứng minh scope check không?
3. Nếu scheduler đang đặt unique-work name chứa email A, rủi ro là gì?
4. Khi job không đủ auth, nên ghi reason enum nào?
5. Nếu Worker vẫn gửi O1 bằng token B, mức độ nghiêm trọng và kết luận test thế nào?

### 15.7. Ca G — Người dùng không đồng ý chia sẻ

Độc lập với A–F: người dùng mở màn “Báo lỗi”, xem preview rồi nhấn **Hủy**. Một SDK crash reporting riêng vẫn đang cấu hình thu thập theo chính sách khác.

**Câu hỏi:**

1. Recorder của tính năng báo lỗi có được tự upload JSON không?
2. File report tạm cần được xử lý thế nào?
3. Có được tuyên bố đã tắt mọi loại telemetry trong app không?
4. Nếu app có lỗi crash/analytics khác, cần kiểm tra phạm vi đồng ý/collection nào?
5. Việc user bấm Bắt đầu ghi một lần có nghĩa có quyền thu vô hạn những tuần sau không?

### 15.8. Ca H — File export và màn preview không giống nhau

Độc lập với A–G: preview hiển thị 16 event an toàn, nhưng file JSON đang tạo để chia sẻ có thêm một key `"noteBody":"Họp nhóm lúc 10:00"` do một serializer dùng reflection.

**Câu hỏi:**

1. Gói này có đạt tiêu chí privacy không dù UI preview chỉ thấy event code?
2. Validation nên chạy trên model, trên file bytes hay cả hai?
3. Có thể chữa bằng cách blur text trong preview không?
4. Kiến trúc nào ngăn field mới tự động bị export?
5. Một unit/instrumented test nào bắt được lỗi này trước release?

### 15.9. Gợi ý tự đối chiếu

| Ca | Kết luận đúng |
| --- | --- |
| A — Thứ tự | `SAVE_TAPPED → SAVE_DISPATCHED → ROOM_SAVE_COMMITTED → WORK_ENQUEUED → WORK_STARTED → API_REQUEST_FINISHED → SERVER_ACK_OBSERVED → ACK_STORED_IN_ROOM → SYNC_STATUS_RENDERED(SYNCED)`, với các bước được triển khai thực tế. |
| A — Bằng chứng bền | Room localRev8/ackRev8 và domain pending phù hợp, không chỉ WorkInfo SUCCEEDED. |
| A — Nội dung | Không cần title/body/draft trong report. |
| B — ACK chưa commit | Room 8/7 khiến UI PENDING có thể **đúng**; nghi repository/ACK-to-Room hơn là Compose. |
| B — Retry | Đối soát/retry operation có ID bền O1, backend idempotency; không tạo O2 chỉ vì response mất. |
| B — Network | Status/endpoint/operationSlot đủ trước khi cân nhắc thu thêm; raw body không mặc định an toàn. |
| C — Room 8/8 | Nếu không pending khác và UI theo note, trạng thái kỳ vọng là SYNCED. |
| C — Scope | Kiểm tra Flow/StateFlow/VM lifecycle và account slot đúng; subscribe A2 thay A1 là lỗi scope. |
| C — Account-wide status | Nếu UI theo **tất cả operation account** và còn work khác, PENDING có thể đúng, cần đọc định nghĩa domain. |
| D — Exception/URL | Không xuất raw error.message/URL/headers/logcat; dùng failure/endpoint enum. |
| D — Test | Đọc **file JSON thật**, assert không chứa title, fake URI, fake token. |
| E — Mất RAM | Không có event không chứng minh chưa commit; Room rev8/outbox O1 là bằng chứng Save bền. |
| E — Hai process | Checkpoint allowlisted packet trước kill nếu cần; tách processSessionId và lưu mapping an toàn có điều kiện. |
| E — Slot | Không suy N1 P1=N1 P2 nếu registry đã reset; ghi giới hạn correlation. |
| F — Đổi account | SESSION_CHANGED(A1→A2), WORK_DEFERRED(WAITING_AUTH), không lộ email/token. |
| F — Sai token | Gửi note A bằng token B là lỗi authorization nghiêm trọng, phải FAIL và ưu tiên sửa. |
| G — Hủy | Không upload, dọn report draft; crash analytics độc lập cần audit/config riêng. |
| G — Consent | Một lần chấp nhận không tự cấp quyền thu vô hạn. |
| H — Preview khác file | **FAIL**; người dùng thực tế chia sẻ body dù preview không hiển thị. |
| H — Cách sửa | Serialize allowlist, validate file bytes, preview từ đúng bytes, test file output end-to-end. |

### 15.10. Checklist áp dụng cho tính năng Báo lỗi

1. **Mục tiêu rõ:** chỉ thu events trả lời một câu hỏi tái hiện kỹ thuật.
2. **Dữ kiện giả:** tự tạo fixture cho nội dung, token, URL, URI để kiểm thử rò rỉ.
3. **Schema allowlist:** enum codes/endpoint/status, revision kỹ thuật; không cho arbitrary strings vào export.
4. **Nhãn tạm:** accountSlot/noteSlot/operationSlot/report ID ngẫu nhiên và chỉ dùng trong phạm vi cần thiết.
5. **Không hash nội dung:** không dùng SHA-256 body/title như cách “ẩn danh”.
6. **Room:** chỉ ghi commit/failure/version/revision/outbox state, không dump DB hoặc query args.
7. **WorkManager:** dùng WorkInfo code/attempt, không serialize InputData/OutputData/tags nhạy cảm.
8. **Network:** endpoint enum, HTTP status, duration bucket; không request URL/headers/body.
9. **Crash:** kiểm tra SDK custom keys/breadcrumbs/exception messages, không cho note content đi sang telemetry ngoài.
10. **UI:** dùng semantics status, không dump TextField/semantics tree hoặc chụp screenshot thật mặc định.
11. **Thời gian:** dùng event ordering trong process, có processSessionId, không giả định elapsedMs xuyên process.
12. **Session:** không lẫn slot account A/B và không sử dụng report để vượt authorization.
13. **Consent:** người dùng biết thu gì, có Start/Stop/Preview/Hủy/Chia sẻ rõ.
14. **Export:** validate object và **đúng file bytes sẽ chia sẻ**, không serialize reflection.
15. **Giới hạn:** số lượng events, kích thước gói, thời gian thu, TTL file và retention server.
16. **Share:** FileProvider chỉ cấp URI file đã kiểm tra, không chia sẻ thư mục database/ảnh.
17. **Không mặc định upload:** tôn trọng lựa chọn user, chính sách telemetry khác được giải thích chính xác.
18. **Unit + integration test:** invalid slots, forbidden strings, schema keys và file JSON thực.
19. **Bằng chứng độc lập:** Room/backend/Flow/UI event order, không kết luận từ một callback duy nhất.
20. **Báo cáo trung thực:** PASS/FAIL/INCONCLUSIVE theo phạm vi có kiểm chứng, nêu rõ evidence gap.

### 15.11. Tài liệu kỹ thuật liên quan

- [Android Developers — Logcat](https://developer.android.com/studio/debug/logcat): log ứng dụng, lọc và rủi ro xuất nội dung.
- [Android Developers — App data and files](https://developer.android.com/training/data-storage/app-specific): app-private storage và file tạm.
- [Android Developers — Share files securely](https://developer.android.com/training/secure-file-sharing): FileProvider và cấp URI đọc có giới hạn.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): transaction/Flow và dữ liệu đã lưu trên thiết bị.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): WorkInfo/constraints/retry và giới hạn công việc nền.
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing): testTag/semantics và kiểm thử giao diện.
- [Android Developers — App security best practices](https://developer.android.com/privacy-and-security/security-best-practices): nguyên tắc bảo vệ dữ liệu và log.

**Kết luận:** để **thu thập bằng chứng tái hiện lỗi mà không lộ dữ liệu ghi chú**, hãy bắt đầu từ câu hỏi cần trả lời, xây một **timeline sự kiện có mã hữu hạn và nhãn tạm**, rồi đối chiếu **Compose → ViewModel/Flow → Room → WorkManager → backend** bằng revision, operation state và kết quả ACK thay vì bằng title/body. Không xem raw logcat, screenshot, database, HTTP body hoặc exception message là dữ liệu hỗ trợ an toàn mặc định. Một gói báo lỗi đáng tin phải có **giới hạn, consent, bản xem trước đúng file sẽ gửi, kiểm thử chống rò rỉ và khả năng xóa/giới hạn lưu trữ**. Khi chứng cứ chưa đủ để xác định nguyên nhân, ghi rõ INCONCLUSIVE và thu thêm **đúng sự kiện kỹ thuật cần thiết**, không đánh đổi quyền riêng tư của người dùng lấy một báo cáo trông có vẻ đầy đủ.
