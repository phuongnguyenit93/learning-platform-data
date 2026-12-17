# Phân biệt kết quả thành công, thất bại và cần thử lại

Ứng dụng sổ tay Android cho phép người dùng tạo ghi chú khi không có mạng. Nội dung được lưu ngay trong **Room**, còn **WorkManager** chịu trách nhiệm gửi các thay đổi lên máy chủ khi điều kiện kết nối phù hợp. Một lần đồng bộ có thể thành công, thất bại vì dữ liệu không hợp lệ hoặc tạm thời không thực hiện được vì mất mạng.

Ba kết quả mà một `Worker` trả về là **`Result.success()`**, **`Result.failure()`** và **`Result.retry()`**. Chúng có ý nghĩa khác nhau về **trạng thái công việc, việc lên lịch tiếp, các công việc phụ thuộc và cách ứng dụng nói với người dùng**. Chọn sai kết quả có thể gây retry vô hạn, bỏ sót bản nháp, chuỗi tác vụ bị chặn hoặc UI báo “Đã đồng bộ” dù server chưa xác nhận.

Bài thuộc chương **WorkManager** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, dùng ViewModel và luồng dữ liệu, lưu bền vững bằng Room, hỗ trợ ngoại tuyến, WorkManager để xử lý nền, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Trọng tâm là **quyết định đúng kết quả cho mỗi lần chạy Worker**, kiểm chứng sự khác biệt bằng code, trạng thái `WorkInfo` và bộ ca thử có dữ kiện rõ ràng.

> **Phạm vi:** Các ví dụ dùng họ API AndroidX `androidx.work:work-runtime-ktx` (WorkManager 2.x), `CoroutineWorker` và `ListenableWorker.Result`. Đối với phiên bản WorkManager, Room, Retrofit, Hilt và bộ test, dùng một tập phiên bản tương thích đã chọn cho dự án; không suy đoán “latest” từ đoạn code mẫu. Mã `@HiltWorker` giả định ứng dụng đã cấu hình Hilt `HiltWorkerFactory` đúng cách. Bài viết code và phương pháp kiểm thử nhưng **không tuyên bố đã chạy Gradle hoặc test thiết bị**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả ba kết quả `Result.success()`, `Result.failure()`, `Result.retry()` của WorkManager.
2. Phân biệt kết quả Worker trả về với các trạng thái vòng đời `WorkInfo.State`.
3. Giải thích vì sao `retry()` làm công việc **quay lại ENQUEUED** thay vì chuyển sang một trạng thái “RETRY” độc lập.
4. Biết những trạng thái cuối `SUCCEEDED`, `FAILED`, `CANCELLED` của công việc **one-time**.
5. Phân biệt **lỗi tạm thời** cần thử lại với **lỗi không thể tự khôi phục** cần xử lý khác.
6. Áp dụng chính sách cho `IOException`, HTTP 408/429/5xx, HTTP 400/401/403/409, lỗi validation và dữ liệu local đã thay đổi trong khi gửi.
7. Dùng `Constraints` để yêu cầu có kết nối nhưng hiểu rằng điều kiện đó không bảo đảm API truy cập được.
8. Cấu hình `BackoffPolicy.LINEAR` và `EXPONENTIAL` cùng thời gian backoff hợp lệ.
9. Dùng `runAttemptCount` và ngân sách retry có giới hạn mà không xoá ghi chú cục bộ.
10. Xây `CoroutineWorker` gửi một ghi chú đang chờ đồng bộ, chỉ đánh dấu đã đồng bộ **sau server ACK**.
11. Bảo vệ bản sửa mới bằng **revision check** khi response mạng tới muộn.
12. Hiểu tác động của `success/failure/retry` lên chuỗi `WorkContinuation` và unique work.
13. Phân biệt công việc một lần với `PeriodicWorkRequest` (không có trạng thái terminal SUCCEEDED/FAILED theo từng chu kỳ).
14. Đọc `WorkInfo`, `outputData`, `progress`, `runAttemptCount` và `stopReason` theo đúng mục đích.
15. Không coi `WorkInfo.SUCCEEDED` là nguồn duy nhất quyết định một ghi chú đã đồng bộ: phải có trạng thái Room/server riêng.
16. Kiểm thử policy bằng unit test, Worker bằng `TestListenableWorkerBuilder` và việc điều phối bằng `WorkManagerTestInitHelper`.
17. Viết kịch bản nghiệm thu offline → retry → server ACK, lỗi vĩnh viễn và trường hợp hủy công việc.
18. Tìm các lỗi thường gặp như catch mọi exception rồi retry vô hạn, tự `delay` trong Worker, lặp enqueue, nuốt `CancellationException` và mất idempotency.

## 2. Ba kết quả: cùng một hàm, ba quyết định

Trong một `CoroutineWorker`:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class ResultDemoWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Chỉ chọn MỘT trong ba nhánh cho lần chạy.
        return Result.success()
        // return Result.failure()
        // return Result.retry()
    }
}
```

Đây chỉ là sơ đồ API; trong code thật, từng kết quả phụ thuộc vào điều kiện nghiệp vụ và ngoại lệ xảy ra.

| Kết quả Worker trả | Ý nghĩa | WorkManager xử lý công việc một lần | Khi nên dùng |
| --- | --- | --- | --- |
| **`Result.success()`** | Công việc được giao cho lần chạy đã hoàn tất. | Chuyển sang **`SUCCEEDED`**; công việc phụ thuộc có thể tiếp tục nếu các điều kiện khác đáp ứng. | Không còn thao tác cần làm, hoặc server đã ACK và local state cập nhật đúng. |
| **`Result.failure()`** | Công việc kết thúc với lỗi không thể tự khôi phục bằng cùng cấu hình/request. | Chuyển sang **`FAILED`**; công việc phụ thuộc trong chuỗi cũng không chạy thành công theo chuỗi đó. | Input thiếu, quyền bị từ chối cần hành động của người dùng, dữ liệu không hợp lệ. |
| **`Result.retry()`** | Lần chạy gặp lỗi tạm hoặc trạng thái chưa hoàn tất có thể phục hồi. | Quay về **`ENQUEUED`** và được thử lại theo `backoff`/constraints. | Mất mạng tạm, timeout, HTTP 503, 429 theo chính sách, local revision đổi khi đang upload. |

**Quy tắc quan trọng:** `failure` không có nghĩa xóa dữ liệu trong Room. Nó chỉ nói rằng **WorkRequest này kết thúc không thành công**. Ghi chú gốc vẫn cần được giữ và có thể cần thao tác của người dùng hoặc một WorkRequest mới sau khi vấn đề được giải quyết.

### 2.1. Trả `success` không chứng minh “đã gửi lên server”

Ví dụ:

```kotlin
override suspend fun doWork(): Result {
    return Result.success()
}
```

WorkManager sẽ đánh dấu WorkRequest thành công, nhưng đoạn code này **không gửi** ghi chú nào và không kiểm tra máy chủ. Do đó, `SUCCEEDED` là trạng thái của **công việc theo hợp đồng do developer viết**, không phải giấy chứng nhận dữ liệu trên cloud chắc chắn đã cập nhật.

Muốn UI thông báo “Đã đồng bộ”, cần có quy trình:

```text
Room: pendingSync = true
   → Worker đọc đúng version ghi chú
   → Gửi request idempotent
   → Server trả kết quả xác nhận
   → Room cập nhật trạng thái đồng bộ có điều kiện
   → UI quan sát Room và hiển thị đúng trạng thái
```

### 2.2. Vì sao `retry` không phải `failure`?

Giả sử điện thoại đi vào thang máy. Một `IOException` do mạng mất vài giây **không chứng minh** ghi chú vĩnh viễn không thể đồng bộ. Nếu trả `failure()` cho mọi `IOException`, WorkManager sẽ **không tự chạy lại WorkRequest đó** khi mạng phục hồi.

Ngược lại, nếu server trả HTTP 400 vì payload không hợp lệ, việc gửi lại **y nguyên dữ liệu** hàng trăm lần thường không giải quyết được. Lúc ấy `retry()` không phù hợp bằng một kết quả lỗi có kiểm soát.

### 2.3. `retry` không phải một vòng lặp tự viết

Không cần:

```kotlin
while (true) {
    try {
        upload()
        return Result.success()
    } catch (e: Exception) {
        delay(30_000)
    }
}
```

Mẫu này giữ Worker chiếm thời gian thực thi, xử lý hủy không đúng nếu nuốt cancellation, tiêu tốn tài nguyên và không dùng lịch backoff của WorkManager. **Trả `Result.retry()` để scheduler quyết định lần chạy tiếp theo** thay vì giữ một vòng retry vô hạn trong `doWork()`.

## 3. Kết quả Worker khác với `WorkInfo.State`

`Result` là **giá trị Worker trả ra cho WorkManager**. `WorkInfo.State` là **trạng thái hiện tại của WorkRequest** mà UI/tầng điều phối có thể quan sát.

Đối với **one-time work**, vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> ENQUEUED
    ENQUEUED --> RUNNING: Đủ constraints / lịch
    RUNNING --> SUCCEEDED: Result.success()
    RUNNING --> FAILED: Result.failure()
    RUNNING --> ENQUEUED: Result.retry()
    ENQUEUED --> CANCELLED: Hủy
    RUNNING --> CANCELLED: Hủy
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

Sơ đồ giản lược việc WorkManager có thể dừng một lần thực thi vì hệ thống/constraints rồi lên lịch lại. `BLOCKED` xuất hiện khi một work chờ prerequisite của chuỗi.

| `WorkInfo.State` | Đang diễn ra điều gì? | Terminal cho one-time? |
| --- | --- | --- |
| `ENQUEUED` | Đã ghi lịch, chờ đủ điều kiện, tài nguyên, delay hoặc backoff sau retry. | Không. |
| `RUNNING` | Worker đang thực hiện. | Không. |
| `BLOCKED` | Work trong chain đang đợi prerequisite thành công. | Không. |
| `SUCCEEDED` | One-time WorkRequest đã hoàn tất thành công. | **Có**. |
| `FAILED` | One-time WorkRequest kết thúc thất bại. | **Có**. |
| `CANCELLED` | WorkRequest bị hủy; không phải cùng nghĩa với Worker chủ động trả `failure`. | **Có**. |

**Không có enum `WorkInfo.State.RETRY`.** Sau khi Worker trả `Result.retry()`, WorkManager thường đưa work trở lại `ENQUEUED` cùng backoff/constraints. `ENQUEUED` vì thế có thể là **chưa từng chạy** hoặc **đã thử và đang chờ lại**; cần xem `runAttemptCount` và thông tin trạng thái khác nếu cần chẩn đoán.

### 3.1. Ví dụ dòng thời gian khi timeout

```text
00:00  ENQUEUED    Chờ kết nối
00:15  RUNNING     Lần chạy đầu, runAttemptCount ≈ 0
00:16  Worker trả Result.retry() vì timeout
00:16  ENQUEUED    WorkManager lên lịch theo backoff
sau đó RUNNING     Lần chạy tiếp theo
...    SUCCEEDED   Khi thực sự hoàn tất
```

**Các thời điểm chỉ để minh họa**, không phải SLA. Android có thể trì hoãn công việc do điều kiện thiết bị, Doze, pin, hạn chế nền, quota và lịch JobScheduler.

### 3.2. `isFinished` không mô tả “đã sync” của ghi chú

`WorkInfo.State.isFinished` là true cho `SUCCEEDED`, `FAILED` và `CANCELLED` của one-time work. Một note có thể vẫn `pendingSync=true` sau khi WorkRequest đã FAILED.

Ví dụ:

```text
WorkInfo.state = FAILED
Note.pendingSync = true
UI: "Chưa thể đồng bộ; ghi chú vẫn lưu trên thiết bị"
```

Đó là tình huống **đúng**: lỗi đồng bộ không được xóa một bản lưu offline đã commit.

## 4. Kịch bản sổ tay: định nghĩa “thành công” của một công việc

Ứng dụng có ghi chú:

| Trường | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| `id` | `note-014` | ID ổn định do client sinh, dùng cho đường sync. |
| `ownerId` | `user-test-a` | Phân vùng tài khoản. |
| `title` | `Bài học WorkManager` | Tiêu đề do người dùng nhập. |
| `body` | `Đồng bộ khi có mạng.` | Nội dung đã commit vào Room. |
| `localRevision` | 7 | Version của bản sửa local. |
| `pendingSync` | true | Có thay đổi chưa được server xác nhận. |

**Giả định ứng dụng mẫu:** Backend có endpoint idempotent `PUT /v1/notes/{id}` và chấp nhận client ID. Máy chủ kiểm tra quyền trên owner của token; client **không được tự giả định** rằng ownerId trong body là quyền truy cập hợp lệ. Khi server ACK revision được gửi, tầng local chỉ đánh dấu synced nếu note vẫn ở **chính revision đó**.

Công việc **UploadOneNote** có hợp đồng:

> Khi nhận `ownerId` và `noteId`, đọc phiên bản ghi chú hiện tại trong Room, gửi đúng phiên bản đó, nhận xác nhận từ server và cập nhật `pendingSync` có điều kiện. Nếu không còn pending, hoàn tất mà không gửi lại. Nếu lỗi có thể hồi phục, yêu cầu thử lại. Nếu thiếu input/không có quyền/xung đột cần người xử lý, kết thúc thất bại mà vẫn giữ dữ liệu local.

### 4.1. Không đánh đồng ba trạng thái nghiệp vụ

```text
Save in Room  → Saved locally (pendingSync=true)
Upload Worker → Running / waiting / retry
Server ACK    → Synced (pendingSync=false) nếu revision không đổi
```

- `pendingSync = true` và `WorkInfo.ENQUEUED`: hợp lý khi chờ mạng.
- `pendingSync = true` và `WorkInfo.FAILED`: hợp lý khi cần đăng nhập lại/xử lý conflict.
- `pendingSync = false` và `WorkInfo.SUCCEEDED`: thường phù hợp khi công việc đã sync thành công.
- `pendingSync = false` và `WorkInfo.ENQUEUED`: có thể xảy ra nếu work dư hoặc note đã được một worker khác sync; Worker có thể trả success no-op.

Không suy ra chiều ngược lại một cách tuyệt đối: một WorkRequest có thể `SUCCEEDED` vì **note không còn pending** hoặc không còn thuộc scope xử lý; phải đối chiếu trạng thái Room thực.

## 5. Ma trận quyết định: khi nào success, failure, retry?

Đây là bảng cần thuộc trước khi viết `catch`:

| Sự kiện trong đồng bộ ghi chú | Loại | Kết quả Worker đề xuất | Điều phải giữ trong Room |
| --- | --- | --- | --- |
| Server trả 2xx, đã đánh dấu đúng revision | Thành công | `success` | `pendingSync=false` cho revision đã ACK. |
| Note đã được sync trước khi Worker chạy | Không còn việc | `success` (no-op) | Nội dung không đổi. |
| Note được xóa local và xóa được xử lý bởi tombstone/outbox riêng | Không còn upload của note này | `success` (no-op theo hợp đồng) | Không hồi sinh note đã xóa. |
| Không có `noteId`/`ownerId` trong input | Sai cấu hình cố định | `failure` | Không sửa note nào. |
| Mất mạng, DNS không phân giải, socket timeout | Tạm thời | `retry` | `pendingSync=true`. |
| HTTP **408** | Timeout phía server/proxy | `retry` có giới hạn | `pendingSync=true`. |
| HTTP **429** | Rate limit | `retry`/backoff theo chính sách server | `pendingSync=true`. |
| HTTP **500–599** | Server hoặc gateway không sẵn sàng | `retry` có giới hạn | `pendingSync=true`. |
| HTTP **400/422** | Payload/validation không hợp lệ | `failure` + mã lỗi | Giữ bản sửa để người dùng sửa. |
| HTTP **401** | Phiên không hợp lệ | `failure` nếu cần login; hoặc token-refresh policy riêng | Giữ bản sửa, không retry token lỗi vô hạn. |
| HTTP **403** | Không được phép | `failure` | Giữ bản sửa, yêu cầu xử lý quyền. |
| HTTP **404** | Endpoint/id không tồn tại | Phụ thuộc hợp đồng API; thường `failure` | Giữ dữ liệu, điều tra endpoint/ID. |
| HTTP **409** | Xung đột revision | `failure` và ghi nhận conflict; hoặc resolver riêng | Không ghi đè thay đổi chưa xử lý. |
| 2xx nhưng localRevision đổi lúc request đang gửi | Chưa hoàn tất bản sửa mới | `retry`/đặt work tiếp theo | `pendingSync=true` cho revision mới. |
| SQLite schema không khớp/corruption | Không tự khôi phục với cùng request | Thường `failure` + báo lỗi | Không xóa DB, cần xử lý/migration. |
| Worker bị hủy bởi WorkManager | Cancellation | **Lan truyền cancellation**, không biến thành retry/failure tùy tiện | Giữ pending đúng. |
| Cần chờ người dùng chọn cách hợp nhất conflict | Cần tương tác | `failure` hoặc luồng resolution riêng | Không làm mất nội dung local. |

**Đây là chính sách minh họa**, không phải tiêu chuẩn HTTP áp dụng giống nhau cho mọi backend. Ví dụ một dịch vụ có token refresh an toàn có thể phục hồi 401 và thử lại **sau khi refresh token thành công**; một API khác dùng 409 cho một thao tác idempotent đã thành công có thể xử lý khác. Mọi quyết định phải theo **hợp đồng API** và quy tắc giữ dữ liệu của sản phẩm.

### 5.1. HTTP 429 và `Retry-After`

Khi server trả 429, có thể có header `Retry-After`. `Result.retry()` dùng **backoff của WorkManager**, không tự bảo đảm tuân thủ thời điểm trong header. Với API có giới hạn nghiêm ngặt, thiết kế policy phải tôn trọng thời gian server yêu cầu, có thể điều phối work request mới/delay phù hợp và tránh tạo nhiều job cùng lúc.

Đừng khẳng định chỉ cần `setBackoffCriteria` là đã hoàn toàn tuân thủ `Retry-After`.

### 5.2. HTTP 401/403 và an toàn dữ liệu

Nếu token hết hạn:

- Không xóa note local.
- Không xuất token qua `Data`, log hoặc outputData.
- Có thể yêu cầu người dùng xác thực lại, hoặc thực hiện cơ chế refresh token **giới hạn** nếu ứng dụng hỗ trợ.
- Không đánh dấu note đã sync chỉ vì request được gửi.
- Không lặp vô hạn request với token không còn hợp lệ.

### 5.3. Không trả success để “ẩn” lỗi đồng bộ

Sai:

```kotlin
try {
    api.upload(note)
} catch (error: Exception) {
    logger.log(error)
}
return Result.success()
```

Nếu API đã thất bại, WorkInfo báo thành công và các job phụ thuộc có thể chạy, trong khi note vẫn pending. Một số sản phẩm có thể **cố ý** định nghĩa work là “ghi nhận lỗi” và trả success cho bước riêng, nhưng phải đặt tên và hợp đồng khác; không dùng để giả vờ upload đã hoàn tất.

## 6. `Result.success(outputData)` và `Result.failure(outputData)`

Bạn có thể trả một `Data` nhỏ để ghi lý do hoàn tất của WorkRequest.

```kotlin
import androidx.work.ListenableWorker
import androidx.work.workDataOf

fun completedWithSync(): ListenableWorker.Result =
    ListenableWorker.Result.success(
        workDataOf("outcome" to "SYNCED")
    )

fun completedWithoutPending(): ListenableWorker.Result =
    ListenableWorker.Result.success(
        workDataOf("outcome" to "ALREADY_UP_TO_DATE")
    )

fun permanentFailure(): ListenableWorker.Result =
    ListenableWorker.Result.failure(
        workDataOf("error_code" to "AUTH_REQUIRED")
    )
```

### 6.1. Tại sao không có `retry(outputData)`?

WorkManager `Result.retry()` **không nhận output Data** theo API chuẩn. Nó yêu cầu scheduler chạy lại theo backoff, không kết thúc một work để cung cấp output cuối cùng.

Nếu muốn quan sát lý do retry, dùng logging/telemetry an toàn hoặc dữ liệu trạng thái riêng được thiết kế trong Room. `setProgress` có mục đích **tiến độ trong lúc work chạy**, không phải sổ lịch sử vĩnh viễn cho mỗi lần retry.

### 6.2. `Data` không phải chỗ lưu nội dung ghi chú

`Data` dành cho khóa–giá trị nhỏ và có giới hạn kích thước (được mô tả trong tài liệu WorkManager). Không nhét `body` dài, file ảnh, bearer token hoặc thông tin cá nhân vào `inputData` hoặc `outputData`.

**Đúng:** truyền note ID và một owner key an toàn; Worker truy vấn Room khi chạy. Như vậy nếu ghi chú đã sửa trước lúc Worker được thực thi, Worker đọc **bản mới nhất**, tránh tải một bản copy cũ được đóng gói trong Data.

### 6.3. `progress` khác `outputData`

```kotlin
setProgress(
    workDataOf("processed_count" to 5)
)
```

`setProgress` dùng cho thông tin tiến độ trong quá trình chạy, còn `Result.success(outputData)` là dữ liệu hoàn tất. Không dùng outputData để mô phỏng progress đang chạy, và không xem progress = 100 là bằng chứng server đã ACK.

## 7. Cấu hình `Constraints` để không cố upload khi offline

Khi đăng ký một WorkRequest cần Internet:

```kotlin
import androidx.work.Constraints
import androidx.work.NetworkType

val uploadConstraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()
```

WorkManager chỉ lên lịch chạy khi điều kiện đáp ứng theo hệ thống. Nhưng `CONNECTED` **không chứng minh endpoint API truy cập được**:

- Thiết bị có Wi‑Fi nhưng bị captive portal.
- DNS lỗi.
- Máy chủ đang bảo trì.
- Token hết hạn.
- Mạng mất giữa request.
- VPN/đường truyền thay đổi.

Vì vậy Worker **vẫn phải xử lý network exceptions** và trả `retry` nếu lỗi tạm thời.

### 7.1. Constraints và kết quả là hai lớp khác nhau

```text
Constraints: Có đủ điều kiện để thử làm việc chưa?
Result:    Lần thử vừa thực hiện đã hoàn tất, lỗi vĩnh viễn
           hay cần lịch thử lại?
```

Không dùng `NetworkType.CONNECTED` để bỏ qua xử lý `IOException` trong Worker. Không dùng `Result.retry()` thay cho constraint cần mạng: nếu work không hề có lý do chạy offline, constraint giúp scheduler tránh lần thực thi vô ích.

### 7.2. Hết pin, dung lượng và giới hạn nền

WorkManager hỗ trợ các điều kiện như pin không thấp, đang sạc, dung lượng đủ theo khả năng hệ thống/phiên bản. Cân nhắc chúng nếu upload có dữ liệu lớn, nhưng đừng tự cấm sync mọi ghi chú nhỏ khi chỉ còn 40% pin nếu sản phẩm không cần.

WorkManager **không** hứa chạy ngay khi mạng trở lại: còn lịch hệ thống, Doze, quota và ưu tiên thiết bị. UI phải giữ trạng thái “Đang chờ đồng bộ” trung thực.

## 8. Backoff: trả retry và để WorkManager lên lịch

WorkManager có hai chính sách:

- **`BackoffPolicy.LINEAR`:** thời gian chờ tăng tuyến tính qua các lần thử.
- **`BackoffPolicy.EXPONENTIAL`:** thời gian chờ tăng theo cấp số nhân.

Ví dụ:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.OneTimeWorkRequestBuilder
import java.util.concurrent.TimeUnit

val request = OneTimeWorkRequestBuilder<ResultDemoWorker>()
    .setBackoffCriteria(
        BackoffPolicy.EXPONENTIAL,
        30,
        TimeUnit.SECONDS
    )
    .build()
```

Tài liệu WorkManager nêu **backoff delay tối thiểu 10 giây**, mặc định cho work request là **exponential với 30 giây**, và có giới hạn tối đa do thư viện quy định. Một cấu hình `30 giây` là **độ trễ cơ sở**, không phải cam kết chính xác lần chạy sẽ bắt đầu sau đúng 30 giây.

### 8.1. Minh họa tuyến tính và lũy thừa

Với cơ sở 30 giây, trong mô hình lý tưởng chưa tính giới hạn tối đa/constraints/lịch hệ thống:

| Lần chờ sau lỗi | LINEAR (minh họa) | EXPONENTIAL (minh họa) |
| --- | ---: | ---: |
| Sau lần lỗi thứ 1 | 30 giây | 30 giây |
| Sau lần lỗi thứ 2 | 60 giây | 60 giây |
| Sau lần lỗi thứ 3 | 90 giây | 120 giây |
| Sau lần lỗi thứ 4 | 120 giây | 240 giây |

Đây là **mô hình dễ hiểu**, không phải thời điểm chính xác trên điện thoại. Android/WorkManager có thể lùi lịch vì quota hoặc điều kiện khác; backoff bị giới hạn bởi ngưỡng của thư viện.

### 8.2. Vì sao tránh retry ngay lập tức vô hạn?

- Khi server lỗi, hàng nghìn máy retry dồn dập tạo thêm tải.
- Khi mạng không ổn định, request lặp tốn pin và dữ liệu.
- Nếu payload sai vĩnh viễn, retry không làm nó đúng hơn.
- Cả WorkManager và backend có thể áp dụng hạn mức/quota.

Hãy phân loại lỗi và đặt **ngân sách retry** hoặc chính sách dừng phù hợp. Công việc thất bại sau ngân sách retry vẫn cần giữ note local để có thể xử lý/sync lại về sau.

## 9. `runAttemptCount` và ngân sách thử lại

`runAttemptCount` của Worker cho biết số lần công việc đã thử chạy trước/tại lần hiện tại theo cách WorkManager đếm. Với one-time work thông thường, **lần chạy đầu có giá trị 0**, sau một lần retry thành 1, v.v.

Ví dụ chọn tối đa **5 lần thực thi** cho cùng WorkRequest (lần đầu + tối đa 4 lần thử lại):

```kotlin
private const val MAX_ATTEMPTS = 5

fun shouldRetry(
    runAttemptCount: Int
): Boolean =
    runAttemptCount < MAX_ATTEMPTS - 1
```

| Lần thực thi minh họa | `runAttemptCount` | Nếu gặp lỗi tạm |
| --- | ---: | --- |
| Thứ 1 | 0 | `retry()`. |
| Thứ 2 | 1 | `retry()`. |
| Thứ 3 | 2 | `retry()`. |
| Thứ 4 | 3 | `retry()`. |
| Thứ 5 | 4 | `failure()` với mã `RETRY_EXHAUSTED`. |

**WorkManager không mặc định tự dừng sau 5 lần retry vì bạn đã khai báo backoff.** Ngân sách trên là **chính sách do ứng dụng tự áp đặt**, cần xét đặc điểm API và UX. Với công việc tối quan trọng, có thể dùng một lịch phục hồi dài hạn/tái enqueue sau khi điều kiện thay đổi thay vì xem kết thúc WorkRequest là bỏ hẳn dữ liệu.

### 9.1. Mẫu hàm chọn retry/failure

```kotlin
import androidx.work.ListenableWorker
import androidx.work.workDataOf

fun transientResult(
    attemptCount: Int,
    reason: String
): ListenableWorker.Result =
    if (shouldRetry(attemptCount)) {
        ListenableWorker.Result.retry()
    } else {
        ListenableWorker.Result.failure(
            workDataOf(
                "error_code" to "RETRY_EXHAUSTED",
                "error_category" to reason
            )
        )
    }
```

Không chứa chi tiết nội dung ghi chú/token trong `reason`. Chỉ dùng mã phân loại như `NETWORK`, `HTTP_503`, `LOCAL_CHANGED`.

### 9.2. `runAttemptCount` không phải số lần người dùng bấm Retry

Nó thuộc WorkRequest. Khi app tạo một WorkRequest mới, bộ đếm của WorkRequest mới không tự cộng số lần của request trước. Nếu sản phẩm cần tổng số lần upload trên nhiều phiên bản app, nhiều worker hoặc nhiều ngày, lưu **thống kê nghiệp vụ riêng** trong Room/telemetry, có quy tắc bảo mật.

### 9.3. Một lần chạy có thể bị dừng mà không trả Result

Hệ thống có thể dừng Worker do constraints không còn đáp ứng, giới hạn thời gian hoặc ứng dụng bị hủy. Những tình huống đó **không giống** code chủ động trả `Result.retry()`. WorkManager có `stopReason` ở các phiên bản hỗ trợ để hỗ trợ chẩn đoán.

Không dựa chỉ vào `runAttemptCount > 0` để tuyên bố “Worker đã trả retry”; nó còn có thể từng bị dừng.

## 10. Thiết kế Room để không mất bản sửa mới khi upload cũ hoàn tất

Giả sử người dùng sửa ghi chú trong lúc Worker đang gửi request:

```text
10:00  Room note-014: revision=7, pendingSync=true
10:01  Worker gửi revision=7 lên server
10:02  Người dùng sửa nội dung: revision=8, pendingSync=true
10:03  Server ACK cho revision=7
10:04  Nếu app đánh dấu pendingSync=false vô điều kiện:
       → revision=8 bị hiểu sai là đã sync
```

Giải pháp: cập nhật trạng thái đồng bộ **có điều kiện theo revision**.

### 10.1. Entity Room minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = ["ownerId", "pendingSync", "localRevision"],
            name = "idx_notes_pending_by_owner"
        )
    ]
)
data class NoteEntity(
    @PrimaryKey
    val id: String,
    val ownerId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val pendingSync: Boolean
)
```

`localRevision` là số phiên bản **tăng khi có chỉnh sửa nội dung theo transaction**, không phải epoch time. Nếu nhiều thiết bị cùng sửa, client revision **không thay thế** server revision hoặc conflict policy của hệ thống đồng bộ; đây chỉ là cách chặn việc đánh dấu đồng bộ sai đối với thay đổi local mới.

### 10.2. DAO minh họa

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert

@Dao
interface NotesDao {

    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND id = :noteId
        LIMIT 1
        """
    )
    suspend fun findById(
        ownerId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        """
        UPDATE notes
        SET pendingSync = 0
        WHERE ownerId = :ownerId
          AND id = :noteId
          AND localRevision = :sentRevision
          AND pendingSync = 1
        """
    )
    suspend fun markSyncedIfUnchanged(
        ownerId: String,
        noteId: String,
        sentRevision: Long
    ): Int

    @Query(
        """
        SELECT COUNT(*) FROM notes
        WHERE ownerId = :ownerId
          AND pendingSync = 1
        """
    )
    suspend fun countPending(
        ownerId: String
    ): Int

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

`markSyncedIfUnchanged` trả **số hàng được cập nhật**:

- `1`: đúng owner, id, revision và pending; có thể xem revision vừa upload đã đồng bộ.
- `0`: không tìm thấy hàng khớp. Có thể note bị xóa, đã sync ở nơi khác hoặc **revision đã đổi**. Worker phải đọc lại để quyết định có cần gửi bản mới.

**Không đánh dấu toàn bộ notes đang pending thành synced** chỉ vì một request trả 200. Thao tác này mất tính nhất quán khi có nhiều note hoặc nhiều lần sửa song song.

### 10.3. Ghi chú về schema đã phát hành

`@Database(version = 1)` nếu được dùng trong ví dụ fresh project là một khởi điểm mới, không dùng để reset database người dùng thật. Khi thêm `localRevision`/`pendingSync` vào dự án đã phát hành, phải có migration tương ứng, xuất schema và kiểm thử từ các version trước.

## 11. Hợp đồng API và cách phân loại lỗi

Giả định backend có endpoint PUT ổn định:

```kotlin
import retrofit2.http.Body
import retrofit2.http.PUT
import retrofit2.http.Path

data class UploadNoteRequest(
    val title: String,
    val body: String,
    val clientRevision: Long
)

interface NotesSyncApi {
    @PUT("v1/notes/{noteId}")
    suspend fun putNote(
        @Path("noteId") noteId: String,
        @Body request: UploadNoteRequest
    )
}
```

**Điều kiện hợp đồng:** Dù client dùng `PUT`, backend vẫn phải thực hiện xử lý cập nhật **idempotent** theo ID/revision phù hợp để retry không tạo bản ghi trùng hoặc side effect nguy hiểm. Server phải xác thực owner từ phiên/token; không tin `ownerId` do client tự cung cấp như bằng chứng quyền truy cập.

### 11.1. Tách phân loại mã HTTP thành hàm kiểm thử được

```kotlin
enum class HttpDecision {
    RETRYABLE,
    REAUTH_REQUIRED,
    PERMISSION_DENIED,
    CONFLICT,
    PERMANENT
}

fun classifyHttpStatus(statusCode: Int): HttpDecision =
    when {
        statusCode == 408 || statusCode == 429 ->
            HttpDecision.RETRYABLE

        statusCode in 500..599 ->
            HttpDecision.RETRYABLE

        statusCode == 401 ->
            HttpDecision.REAUTH_REQUIRED

        statusCode == 403 ->
            HttpDecision.PERMISSION_DENIED

        statusCode == 409 ->
            HttpDecision.CONFLICT

        else ->
            HttpDecision.PERMANENT
    }
```

**Phạm vi:** Hàm này được gọi **khi Retrofit đã ném `HttpException` cho HTTP không thành công**. Không gọi nó cho mọi response 2xx rồi coi là PERMANENT; 2xx đi theo đường hoàn tất bình thường. Những API không dùng mã chuẩn hoặc có error body riêng có thể cần policy khác.

### 11.2. Giữ phân biệt lỗi mạng và HTTP

`IOException` thường biểu diễn lỗi giao tiếp như timeout, socket, DNS. `HttpException` biểu diễn server đã trả HTTP response không thành công và Retrofit phát exception.

```kotlin
try {
    api.putNote(note.id, request)
} catch (network: java.io.IOException) {
    // Trả retry theo policy.
} catch (http: retrofit2.HttpException) {
    // Phân loại http.code().
}
```

Với Java/Kotlin, `HttpException` không kế thừa `IOException`; thứ tự hai catch này có thể hoạt động như trên. Nhưng **đừng dùng `catch (Exception) { retry() }` cho tất cả lỗi**, vì SQLite schema error, invalid input và lỗi lập trình có thể trở thành một vòng retry vô ích.

## 12. `CoroutineWorker` đồng bộ một ghi chú: ví dụ xuyên suốt

Ví dụ sau kết hợp các phần trên. Nó giả định ứng dụng đã cấu hình Hilt cho WorkManager và tiêm `NotesDao`/`NotesSyncApi` đúng phạm vi. Nếu dự án không dùng Hilt, hãy triển khai `WorkerFactory` và dependency injection tương đương; **đừng tự thêm constructor tùy ý rồi mong WorkManager khởi tạo qua reflection**.

```kotlin
import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException
import kotlinx.coroutines.CancellationException
import retrofit2.HttpException

const val KEY_OWNER_ID = "owner_id"
const val KEY_NOTE_ID = "note_id"
const val KEY_OUTCOME = "outcome"
const val KEY_ERROR_CODE = "error_code"

@HiltWorker
class UploadOneNoteWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val dao: NotesDao,
    private val api: NotesSyncApi
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val ownerId = inputData.getString(KEY_OWNER_ID)
        val noteId = inputData.getString(KEY_NOTE_ID)

        if (ownerId.isNullOrBlank() ||
            noteId.isNullOrBlank()
        ) {
            return terminal("INVALID_INPUT")
        }

        return try {
            val snapshot = dao.findById(ownerId, noteId)

            // Theo contract mẫu: upload không xử lý xóa note.
            // Việc xóa được xử lý bằng tombstone/outbox riêng.
            if (snapshot == null) {
                return Result.success(
                    workDataOf(KEY_OUTCOME to "NO_RECORD")
                )
            }

            if (!snapshot.pendingSync) {
                return Result.success(
                    workDataOf(KEY_OUTCOME to "ALREADY_SYNCED")
                )
            }

            api.putNote(
                noteId = snapshot.id,
                request = UploadNoteRequest(
                    title = snapshot.title,
                    body = snapshot.body,
                    clientRevision = snapshot.localRevision
                )
            )

            // Chỉ thay đổi Room sau khi server ACK.
            // UPDATE có điều kiện tránh xóa pending của bản sửa mới.
            val updated = dao.markSyncedIfUnchanged(
                ownerId = ownerId,
                noteId = noteId,
                sentRevision = snapshot.localRevision
            )

            if (updated == 1) {
                Result.success(
                    workDataOf(KEY_OUTCOME to "SYNCED")
                )
            } else {
                val newest = dao.findById(ownerId, noteId)

                if (newest == null || !newest.pendingSync) {
                    Result.success(
                        workDataOf(KEY_OUTCOME to "NO_PENDING")
                    )
                } else {
                    // Revision có thể đã thay đổi trong lúc upload.
                    temporary("LOCAL_CHANGED")
                }
            }

        } catch (cancel: CancellationException) {
            // Để WorkManager/coroutines xử lý hủy đúng.
            throw cancel

        } catch (network: IOException) {
            temporary("NETWORK")

        } catch (http: HttpException) {
            when (classifyHttpStatus(http.code())) {
                HttpDecision.RETRYABLE ->
                    temporary("HTTP_TRANSIENT")

                HttpDecision.REAUTH_REQUIRED ->
                    terminal("AUTH_REQUIRED")

                HttpDecision.PERMISSION_DENIED ->
                    terminal("PERMISSION_DENIED")

                HttpDecision.CONFLICT ->
                    terminal("CONFLICT_NEEDS_RESOLUTION")

                HttpDecision.PERMANENT ->
                    terminal("HTTP_PERMANENT")
            }

        } catch (unexpected: Exception) {
            // Đừng tự retry mọi bug/SQLite schema error.
            // Ghi chẩn đoán nội bộ có kiểm soát bên ngoài Data.
            terminal("UNEXPECTED")
        }
    }

    private fun temporary(category: String): Result =
        if (runAttemptCount < 4) {
            Result.retry()
        } else {
            terminal("RETRY_EXHAUSTED_" + category)
        }

    private fun terminal(code: String): Result =
        Result.failure(
            workDataOf(KEY_ERROR_CODE to code)
        )
}
```

### 12.1. Thứ tự thao tác trong Worker

1. Đọc `ownerId` và `noteId` từ input Data.
2. Nếu thiếu input, trả **failure** chứ không retry mãi.
3. Tìm ghi chú đúng owner/id trong Room.
4. Nếu không còn record/pending, trả **success no-op** theo hợp đồng.
5. Snapshot revision hiện tại.
6. Gửi một request PUT tới server.
7. Nếu server xác nhận, cập nhật `pendingSync=false` **chỉ khi revision chưa thay đổi**.
8. Nếu revision đổi, giữ pending và yêu cầu một lần chạy tiếp.
9. Phân loại IOException/HTTP status và chọn retry/failure.
10. Lan truyền cancellation.

### 12.2. Vì sao chỉ sync một note trong ví dụ?

Để giải thích `Result` chính xác, mỗi WorkRequest có một phạm vi rõ: **một note ID**. Khi nhiều note cần sync, ứng dụng có thể:

- Enqueue work cho từng note với unique name theo ID.
- Dùng một WorkRequest quét **nhiều note pending** và quản lý batch/cursor/chunks.
- Dùng transactional outbox và một Worker đọc các sự kiện.
- Kết hợp phương án theo throughput/backend policy.

Nếu dùng batch, **`success` chỉ khi hợp đồng batch thực sự hoàn tất**. Không trả success sau khi xử lý 25/100 note mà không có kế hoạch xử lý 75 note còn lại.

### 12.3. Giới hạn ví dụ khi lỗi database

Nếu server đã nhận request và thao tác `markSyncedIfUnchanged` bị lỗi SQLite, code generic trả `failure(UNEXPECTED)`. Bản ghi Room vẫn có thể pending; **không tự xóa nó**. Cần hệ thống phục hồi/lên lịch lại sau khi sửa lỗi cục bộ và **API idempotent** để gửi lặp an toàn.

Một số lỗi I/O SQLite là tạm thời, nhưng phân loại phải dựa vào loại lỗi và chính sách thật, không tự xem mọi `Exception` đều transient.

### 12.4. Khi code thiếu cấu hình Hilt

Để `@HiltWorker` hoạt động, ứng dụng phải có các artifact phù hợp (`androidx.hilt:hilt-work`, Hilt compiler...), `HiltWorkerFactory` được cấp cho WorkManager qua `Configuration.Provider` và xử lý AndroidX Startup initializer theo hướng dẫn Hilt phiên bản dự án. Không cần triển khai Hilt từ đầu trong bài này, nhưng **chỉ copy class trên mà không cấu hình WorkerFactory thì chưa chạy được**.

### 12.5. Trường hợp note bị xóa khi upload đang chạy

Ở đây, việc xoá note được giả định đi qua **tombstone hoặc outbox riêng**. Nếu ứng dụng xóa hẳn local record mà không có sự kiện xóa server, Worker upload no-op có thể khiến server vẫn giữ note cũ. Đây là lỗi thiết kế đồng bộ; hãy thêm hàng đợi delete/tombstone, không thay `Result.success()` thành `failure()` một cách tùy tiện cho mọi missing note.

## 13. Đăng ký `OneTimeWorkRequest` với backoff và unique work

Sau khi Room lưu note với `pendingSync=true`, tầng scheduler lên lịch upload khi có mạng:

```kotlin
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun enqueueNoteUpload(
    workManager: WorkManager,
    ownerKey: String,
    noteId: String
) {
    require(ownerKey.isNotBlank())
    require(noteId.isNotBlank())

    val request = OneTimeWorkRequestBuilder<UploadOneNoteWorker>()
        .setInputData(
            workDataOf(
                KEY_OWNER_ID to ownerKey,
                KEY_NOTE_ID to noteId
            )
        )
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .addTag("notes-sync")
        .build()

    workManager.enqueueUniqueWork(
        "upload:" + ownerKey + ":" + noteId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`ownerKey` và `noteId` trong ví dụ phải là **opaque IDs**, không phải email, tên cá nhân hoặc nội dung ghi chú. Tên unique work/tag có thể được hệ thống công cụ phát triển quan sát; đừng đặt token hoặc thông tin nhạy cảm vào tên.

### 13.1. Vì sao `ExistingWorkPolicy.KEEP`?

Nếu app gọi enqueue nhiều lần trong lúc work cho cùng note chưa hoàn tất, `KEEP` tránh tạo work trùng không cần thiết. Tuy nhiên:

- Nó **không** bảo đảm một request mới sẽ được tạo khi đã có work unfinished.
- Nếu note được sửa trong lúc worker đang chạy, request mới có thể bị bỏ qua do KEEP.
- Worker mẫu kiểm tra `localRevision` để giữ pending và trả retry khi nhận ACK cho revision cũ.
- Vẫn có **race window** giữa Room commit, enqueue và thời điểm work kết thúc.

Vì vậy, ứng dụng có yêu cầu sync bền vững cần **reconciliation**: sau app start, sau thay đổi kết nối hoặc từ một công việc quét outbox, đọc `pendingSync=true` và đảm bảo còn lịch đồng bộ phù hợp. `KEEP` không thay thế outbox.

### 13.2. Enqueue không nguyên tử cùng Room insert

Đường:

```text
Room insert thành công
→ process chết
→ chưa gọi enqueueUniqueWork
```

để lại note pending nhưng chưa có WorkRequest. Đây không phải lỗi `Result` mà là **khoảng trống nguyên tử giữa hai kho lưu trữ**.

Cách mạnh hơn: lưu note và **outbox event** trong một transaction Room; scheduler quét outbox và tạo/cập nhật work. Khi process trở lại, queue được phục hồi. Không cần tạo WorkManager job bên trong transaction Room đang giữ lock.

### 13.3. `ExistingWorkPolicy.REPLACE` không phải nút retry đơn giản

`REPLACE` có thể hủy công việc cũ và enqueue request mới. Nếu upload HTTP của worker cũ đang diễn ra, việc hủy tại client **không chắc có thể thu hồi request đã tới server**. Không dùng REPLACE trên mọi lần người dùng gõ chữ khiến nhiều upload bị cancel/restart và tạo xung đột.

Chọn `KEEP`/`REPLACE`/`APPEND_OR_REPLACE` theo sơ đồ dữ liệu và chính sách công việc; không có lựa chọn đúng cho mọi ứng dụng.

## 14. Quan sát `WorkInfo` từ ViewModel mà không nói sai trạng thái

WorkManager cho phép quan sát một WorkRequest theo ID hoặc unique work name, ví dụ:

```kotlin
import androidx.work.WorkManager
import androidx.work.WorkInfo
import kotlinx.coroutines.flow.Flow

class SyncWorkObserver(
    private val manager: WorkManager
) {
    fun watch(requestId: java.util.UUID): Flow<WorkInfo?> =
        manager.getWorkInfoByIdFlow(requestId)
}
```

`getWorkInfoByIdFlow` thuộc API WorkManager ở các phiên bản có hỗ trợ Kotlin Flow; với phiên bản cũ, có `getWorkInfoByIdLiveData` hoặc các API khác. Một ứng dụng có thể quan sát **unique work name**, nhưng cần xác định mình muốn quan sát request nào vì có thể có nhiều record đã hoàn tất trong lịch sử.

### 14.1. Map state công việc sang thông báo kỹ thuật

```kotlin
fun workStateLabel(info: WorkInfo?): String =
    when (info?.state) {
        null -> "Chưa tìm thấy thông tin công việc"
        WorkInfo.State.ENQUEUED ->
            "Công việc đang chờ điều kiện hoặc lần thử tiếp"
        WorkInfo.State.RUNNING ->
            "Công việc đang chạy"
        WorkInfo.State.BLOCKED ->
            "Công việc đang chờ bước trước"
        WorkInfo.State.SUCCEEDED ->
            "Công việc đã hoàn tất"
        WorkInfo.State.FAILED ->
            "Công việc cần kiểm tra lỗi"
        WorkInfo.State.CANCELLED ->
            "Công việc đã bị hủy"
    }
```

**Đây là nhãn kỹ thuật dành cho WorkInfo**, không phải câu trạng thái sync cuối cùng cho từng ghi chú. Trên màn hình note, ưu tiên **Room state**:

- `pendingSync=true` → “Đã lưu trên thiết bị; chờ đồng bộ”.
- `pendingSync=false` sau server ACK đúng revision → “Đã đồng bộ”.
- Nếu WorkInfo FAILED và pending vẫn true → “Chưa thể đồng bộ; cần xử lý”.
- Khi WorkInfo retry và pending vẫn true → “Đang chờ thử lại”.

### 14.2. Đọc `outputData` khi terminal

```kotlin
fun technicalOutcome(info: WorkInfo): String? =
    when (info.state) {
        WorkInfo.State.SUCCEEDED ->
            info.outputData.getString(KEY_OUTCOME)

        WorkInfo.State.FAILED ->
            info.outputData.getString(KEY_ERROR_CODE)

        else -> null
    }
```

Một WorkRequest `ENQUEUED` sau retry **chưa có outputData cuối**; đừng đòi `"RETRY"` trong `outputData`. Nếu cần mô tả lỗi tạm thời giữa các lần chạy, đó là **state/log riêng** do ứng dụng thiết kế, không phải output của `Result.retry()`.

### 14.3. `progress` trong công việc dài

```kotlin
setProgress(
    workDataOf(
        "processed" to 12,
        "total" to 30
    )
)
```

`setProgress` hữu ích cho batch uploads dài trong `doWork()`. `WorkInfo.progress` có thể được quan sát trong lúc worker chạy, nhưng nó không phải “đã ACK toàn bộ dữ liệu”. Không dùng progress 100% nếu còn transaction finalization có thể lỗi.

### 14.4. Đừng gán biểu tượng “Đồng bộ xong” cho mọi `SUCCEEDED`

Worker có thể trả `success("NO_RECORD")` hoặc `success("ALREADY_SYNCED")`. Cả hai có thể là thành công đúng của công việc, nhưng UX cần hiểu **trạng thái note hiện tại**. Ngược lại, một request FAILED không có nghĩa bản local đã hỏng. Tách **domain state** và **work scheduling state** là nguyên tắc then chốt.

## 15. Chuỗi công việc: success cho phép bước sau, failure chặn phụ thuộc

WorkManager hỗ trợ chain, ví dụ:

```mermaid
flowchart LR
    A["Chuẩn bị dữ liệu"] --> B["Upload ghi chú"]
    B --> C["Tạo bản tóm tắt đồng bộ"]
```

Nếu bước B:

- Trả **`success()`** → C có thể chạy sau khi các prerequisite khác thỏa.
- Trả **`retry()`** → B được lên lịch lại; C chưa được giải phóng để chạy.
- Trả **`failure()`** → C là dependent của B bị đánh dấu FAILED, không chạy.
- Bị hủy → các dependent cũng có thể bị CANCELLED theo chuỗi.

### 15.1. Mẫu chain đơn giản

```kotlin
val prepare = OneTimeWorkRequestBuilder<PrepareNoteWorker>()
    .build()

val upload = OneTimeWorkRequestBuilder<UploadOneNoteWorker>()
    .setInputData(
        workDataOf(
            KEY_OWNER_ID to "user-test-a",
            KEY_NOTE_ID to "note-014"
        )
    )
    .build()

val report = OneTimeWorkRequestBuilder<ReportSyncWorker>()
    .build()

workManager
    .beginWith(prepare)
    .then(upload)
    .then(report)
    .enqueue()
```

`PrepareNoteWorker` và `ReportSyncWorker` là **classes giả định** minh họa chain; không cần xây chúng cho phần thực hành chính. Nếu muốn chạy được, phải có implementation và cấu hình WorkManager/DI cho từng Worker.

### 15.2. Lưu ý `Data` khi chain

Output từ một worker thành công có thể được đưa vào input của worker phụ thuộc qua `InputMerger`. Nhưng không nên dựa vào `Result.retry()` tạo output cho bước sau: bước sau còn **chưa chạy** khi prerequisite đang retry.

Nếu chain có nhiều prerequisite chạy song song, input merger và sự phụ thuộc ảnh hưởng dữ liệu đầu vào; cần test riêng khi kiến trúc dùng chain fan-in/fan-out.

### 15.3. Không để chain FAILED chặn công việc mới ngoài ý muốn

Khi dùng unique chain và `ExistingWorkPolicy.APPEND`, append vào một chain đã FAILED/CANCELLED có thể khiến công việc mới cũng không chạy. `APPEND_OR_REPLACE` có hành vi khác cho trường hợp chain trước đã kết thúc thất bại.

Không xem các chính sách unique work là tương đương. Với outbox đồng bộ ghi chú, nên cân nhắc liệu một note lỗi 403 có được phép làm **tất cả** ghi chú khác không thể sync hay không. Thường không nên gắn các note độc lập vào một chain mà lỗi vĩnh viễn của một note làm chặn toàn bộ phần còn lại.

## 16. Công việc định kỳ không có terminal `SUCCEEDED`/`FAILED` theo chu kỳ

`PeriodicWorkRequest` dùng cho công việc có nhịp lặp, chẳng hạn kiểm tra định kỳ trạng thái sync. Nó khác `OneTimeWorkRequest` ở vòng đời:

- One-time work có terminal `SUCCEEDED`, `FAILED`, `CANCELLED`.
- Periodic work **không kết thúc thành SUCCEEDED hay FAILED sau mỗi chu kỳ**; sau mỗi lần chạy nó được lên lịch lại. Trạng thái terminal duy nhất của periodic work trong mô hình WorkManager là **CANCELLED**.
- Vì vậy, **không chờ `WorkInfo.State.SUCCEEDED` để xác nhận một kỳ periodic sync**.
- `runAttemptCount` của periodic work có thể được reset giữa các lần chạy đã hoàn tất thành công; không coi là tổng số lần chạy vĩnh viễn.

### 16.1. Đừng chọn periodic work nếu cần sync sớm một note vừa tạo

Một ghi chú vừa được tạo có thể cần upload khi mạng trở lại. One-time work với network constraint và backoff phù hợp hơn cho nhu cầu **phát sinh khi có thay đổi**. Periodic work có độ linh hoạt lịch và không chạy chính xác theo giờ; có thể dùng làm **reconciliation/maintenance** nếu sản phẩm cần.

### 16.2. Không lấy trạng thái periodic làm trạng thái bản ghi

Một periodic Worker có thể xử lý 100 note, trong đó 99 đã sync và một note bị 409. Không thể lấy một cờ `Result.success` hay `WorkInfo.state` của kỳ periodic để hiển thị “mọi ghi chú đã đồng bộ”.

Cần trạng thái **theo từng note hoặc từng outbox operation**, cùng chính sách báo cáo lỗi phù hợp.

## 17. Khi bị hủy: `CancellationException` không phải lỗi mạng

`CoroutineWorker` chạy theo coroutine lifecycle. WorkManager có thể dừng/hủy Worker khi:

- Người dùng/app gọi hủy WorkRequest.
- Constraints không còn đáp ứng.
- Hệ thống giới hạn thời gian/tài nguyên.
- Job được thay thế bởi một chính sách enqueue mới.
- Quy trình chạy bị dừng vì nguyên nhân hệ thống khác.

Trong `doWork()`:

```kotlin
try {
    remoteUpload()
} catch (cancel: CancellationException) {
    throw cancel
} catch (network: IOException) {
    return Result.retry()
}
```

**Không viết:**

```kotlin
catch (error: Exception) {
    return Result.retry()
}
```

mà không loại trừ cancellation. Nếu nuốt `CancellationException`, coroutine có thể không phản ứng đúng với việc WorkManager dừng công việc; bạn có thể tạo side effect muộn và nhầm kết quả.

### 17.1. `CANCELLED` khác `FAILED`

`CANCELLED` là trạng thái lifecycle khi work bị hủy. `FAILED` thường là kết quả hoàn tất lỗi. Không hướng dẫn người dùng “Kiểm tra mật khẩu” chỉ vì work bị cancel trong lúc app đăng xuất hoặc đổi tài khoản.

### 17.2. Stop reason khác retry reason

Ở WorkManager có `WorkInfo.stopReason`, giá trị đó giúp nhận biết **lần trước Worker bị dừng vì lý do gì** trong những tình huống API hỗ trợ. Một WorkInfo ENQUEUED với `runAttemptCount > 0` có thể do **retry** hoặc do **worker bị dừng**.

Nếu `stopReason` là `STOP_REASON_NOT_STOPPED`, điều đó có thể tương ứng work đã trả retry; không suy ra một lý do hủy cụ thể. Dùng log, WorkInfo state và lịch sự kiện cùng nhau.

### 17.3. Giới hạn thời gian chạy

`ListenableWorker` có cửa sổ thực thi hữu hạn, thường khoảng **10 phút** cho đơn vị công việc thông thường. Không giữ một Worker trong vòng `while(true)` với `delay` kéo dài hoặc bắt coroutine bị hủy. Với batch lớn, chia công việc, dùng outbox/chunks và theo hướng dẫn foreground/long-running work của WorkManager khi thật sự cần.

Đừng dùng `Result.retry()` làm cơ chế giữ một thao tác interactive kéo dài hàng giờ. Mỗi lần Worker chạy nên có một hợp đồng hoàn tất hữu hạn.

## 18. Kết quả cuối của một WorkRequest không phải chính sách bỏ dữ liệu

Một app offline-first phải trả lời:

1. Người dùng tạo note, Room đã commit chưa?
2. Có pendingSync/outbox record chưa?
3. WorkRequest đã lên lịch hay không?
4. Worker hiện chờ, chạy, retry hay terminal?
5. Server đã ACK đúng revision chưa?
6. Nếu bị FAILED, còn cách phục hồi nào mà không mất bản nháp?

Ví dụ:

| Tình huống | Room | WorkInfo | UX đề xuất |
| --- | --- | --- | --- |
| Không có Internet | pending=true | ENQUEUED/chờ constraint | “Đã lưu trên thiết bị, chờ mạng.” |
| Timeout, thử lại còn lượt | pending=true | ENQUEUED sau retry | “Đang chờ thử đồng bộ lại.” |
| Upload thành công | pending=false | SUCCEEDED | “Đã đồng bộ.” |
| HTTP 401 cần đăng nhập | pending=true | FAILED | “Cần đăng nhập để đồng bộ.” |
| HTTP 409 cần xử lý conflict | pending=true | FAILED | “Có xung đột; bản trên máy vẫn được giữ.” |
| Worker bị cancel | pending thường vẫn true | CANCELLED | “Đồng bộ tạm dừng; dữ liệu đã lưu trên máy.” |
| Lỗi cục bộ chưa thể sửa | pending=true | FAILED | “Chưa thể đồng bộ; cần kiểm tra ứng dụng/dữ liệu.” |

Nếu WorkRequest FAILED vĩnh viễn, người dùng có thể cần tác vụ mới sau khi đăng nhập hoặc sửa dữ liệu. **Không gọi `retry()` trên một WorkInfo đã FAILED như thể WorkManager có thể hồi sinh cùng request**; muốn làm lại thường cần tạo WorkRequest mới theo chính sách ứng dụng.

## 19. Bài toán nhập sai dữ liệu: `failure` phải có lý do

Một WorkRequest có thể nhận input thiếu:

```kotlin
val ownerId = inputData.getString(KEY_OWNER_ID)
val noteId = inputData.getString(KEY_NOTE_ID)

if (ownerId.isNullOrBlank() || noteId.isNullOrBlank()) {
    return Result.failure(
        workDataOf(
            KEY_ERROR_CODE to "INVALID_INPUT"
        )
    )
}
```

Đây là **lỗi không tự sửa được bằng cách chờ 30 giây rồi gửi lại y nguyên input**. Vì thế `failure` là quyết định đúng hơn `retry`.

Một số lỗi khác cần coi là permanent:

- Chuỗi ownerId không khớp phân vùng được quyền truy cập.
- API báo format không hợp lệ và người dùng phải sửa.
- Máy chủ từ chối quyền 403.
- Xung đột 409 cần quy trình chọn phiên bản.
- Worker không có được dependency vì cấu hình DI sai.

Tuy nhiên, đừng nuốt chi tiết lỗi trong log debug đến mức không thể tìm nguyên nhân. Ghi **mã phân loại**, exception type (nếu an toàn) và work ID; không log body ghi chú/token.

## 20. Kiểm tra trạng thái theo tài khoản và tránh lộ dữ liệu

Một ứng dụng sổ tay có nhiều hồ sơ cần tránh để WorkRequest cũ của user A chạy với token hiện tại của user B.

**Các điểm an toàn:**

- Truy vấn Room theo `ownerId` và `noteId`.
- Khi Worker chạy, xác minh phiên xác thực thích hợp cho owner đó; nếu tài khoản đã đổi, không tự dùng token của user khác.
- Có policy khi logout: hủy/đình chỉ work của tài khoản cũ hoặc giữ outbox đã mã hóa và chỉ chạy khi xác thực đúng.
- Không đặt email, nội dung note hoặc access token trong unique work name/inputData/outputData.
- Backend kiểm tra quyền thực, không dựa trên ownerId từ client.
- WorkManager có thể chạy sau process restart, nên dependency/auth phải khởi tạo được **từ Application/DI**, không phụ thuộc Activity đang mở.

`Result.failure(AUTH_REQUIRED)` phù hợp khi worker không thể lấy phiên hợp lệ. Nó không có nghĩa ứng dụng được phép xóa local data hoặc gửi ghi chú cho tài khoản khác để “cố thành công”.


## 21. Test thuần Kotlin: quy tắc phân loại HTTP

Một bảng quyết định quan trọng phải có **unit test không cần Android emulator**. Hàm `classifyHttpStatus` ở mục 11 là pure function; các test sau có thể đặt trong `src/test`.

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class HttpDecisionTest {

    @Test
    fun transientStatusesAreRetryable() {
        listOf(408, 429, 500, 502, 503, 504)
            .forEach { code ->
                assertEquals(
                    "HTTP " + code,
                    HttpDecision.RETRYABLE,
                    classifyHttpStatus(code)
                )
            }
    }

    @Test
    fun authenticationRequiresIntervention() {
        assertEquals(
            HttpDecision.REAUTH_REQUIRED,
            classifyHttpStatus(401)
        )
        assertEquals(
            HttpDecision.PERMISSION_DENIED,
            classifyHttpStatus(403)
        )
    }

    @Test
    fun conflictIsNotBlindlyRetried() {
        assertEquals(
            HttpDecision.CONFLICT,
            classifyHttpStatus(409)
        )
    }

    @Test
    fun malformedInputIsPermanentInExamplePolicy() {
        listOf(400, 404, 422).forEach { code ->
            assertEquals(
                HttpDecision.PERMANENT,
                classifyHttpStatus(code)
            )
        }
    }
}
```

**Đọc kết quả test đúng phạm vi:** Những test này chứng minh hàm phân loại trả đúng enum theo **policy bài mẫu**. Chúng **không** chứng minh Retrofit đã parse API đúng, WorkManager đã enqueue/retry chính xác hoặc server có quy tắc idempotency như giả định.

### 21.1. Test ngân sách retry bằng dữ liệu biên

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class RetryBudgetTest {

    @Test
    fun firstFourAttemptsMayRetry() {
        assertTrue(shouldRetry(0))
        assertTrue(shouldRetry(1))
        assertTrue(shouldRetry(2))
        assertTrue(shouldRetry(3))
    }

    @Test
    fun fifthAttemptStopsInExamplePolicy() {
        assertFalse(shouldRetry(4))
        assertFalse(shouldRetry(5))
    }
}
```

Đây là lý do phải viết rõ **“tối đa năm lần thực thi”**. Nếu thay từ `runAttemptCount < 4` sang `< 5`, công việc có thể thử **sáu** lần thực thi theo cách đếm 0-based của bài.

### 21.2. Test các decision chứ không test đúng chuỗi Throwable

Một test phụ thuộc toàn bộ message của `SocketTimeoutException` hoặc body HTTP có thể dễ vỡ giữa thiết bị/ngôn ngữ. Thay vào đó, assert:

- Loại lỗi đã được xếp vào `RETRYABLE`.
- Worker trả `Result.retry()` khi còn ngân sách.
- WorkInfo trở về ENQUEUED trong integration test.
- Note vẫn pending, dữ liệu không mất.

Khi lỗi quyền, assert mã `AUTH_REQUIRED`, không assert nguyên văn stack trace.

## 22. Kiểm thử trực tiếp `CoroutineWorker` bằng `TestListenableWorkerBuilder`

WorkManager cung cấp thư viện `work-testing`. Với `CoroutineWorker`, dùng **`TestListenableWorkerBuilder`**, không dùng `TestWorkerBuilder` dành riêng cho `Worker` đồng bộ.

### 22.1. Phụ thuộc test

```kotlin
dependencies {
    // Thay bằng phiên bản AndroidX WorkManager 2.x
    // đang được sử dụng đồng bộ trong dự án.
    implementation(
        "androidx.work:work-runtime-ktx:<work-version>"
    )

    androidTestImplementation(
        "androidx.work:work-testing:<work-version>"
    )

    // AndroidX Test + JUnit theo catalog của dự án.
    androidTestImplementation(libs.androidx.test.ext.junit)
    androidTestImplementation(libs.androidx.test.core)
}
```

`<work-version>` trong code là placeholder cần thay bằng số phiên bản thật. `libs...` là alias **giả định** của version catalog; không mặc định có ở mọi dự án. Ngoài ra, để chạy code worker Hilt/Room/Retrofit, cần đúng dependencies và compiler của các thư viện đó.

### 22.2. Tạo fake API có lỗi kiểm soát

```kotlin
import java.io.IOException

class FakeNotesSyncApi(
    var shouldThrowNetworkError: Boolean = false,
    var afterPut: suspend (
        String,
        UploadNoteRequest
    ) -> Unit = { _, _ -> }
) : NotesSyncApi {

    var uploadCount: Int = 0
        private set

    override suspend fun putNote(
        noteId: String,
        request: UploadNoteRequest
    ) {
        uploadCount++

        if (shouldThrowNetworkError) {
            throw IOException("Network error from test fake")
        }

        afterPut(noteId, request)
    }
}
```

Đây là **fake nội bộ test**, không phải Retrofit proxy của production. Nó cho phép mô phỏng:

- Upload thành công.
- IOException.
- Một thao tác local mutation xảy ra trong lúc giả lập network ACK.
- Số lần upload, để kiểm tra việc worker no-op hoặc retry.

### 22.3. WorkerFactory dành riêng cho test

Vì `UploadOneNoteWorker` dùng assisted injection, test phải cấp fake DAO/API qua `WorkerFactory`:

```kotlin
import android.content.Context
import androidx.work.ListenableWorker
import androidx.work.WorkerFactory
import androidx.work.WorkerParameters

class SyncTestWorkerFactory(
    private val dao: NotesDao,
    private val api: NotesSyncApi
) : WorkerFactory() {

    override fun createWorker(
        appContext: Context,
        workerClassName: String,
        workerParameters: WorkerParameters
    ): ListenableWorker? =
        if (workerClassName ==
            UploadOneNoteWorker::class.java.name
        ) {
            UploadOneNoteWorker(
                appContext,
                workerParameters,
                dao,
                api
            )
        } else {
            null
        }
}
```

**Lưu ý:** `TestListenableWorkerBuilder` chỉ xây worker và cho gọi `doWork()` trực tiếp. Nó **không tự chạy lịch WorkManager/backoff thật**. Muốn kiểm tra thay đổi `WorkInfo.State`, constraints hoặc chain, cần integration test WorkManager ở mục 23.

### 22.4. Test chạy một worker với Room in-memory

Ví dụ instrumented test:

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import androidx.work.workDataOf
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class UploadOneNoteWorkerTest {

    private lateinit var context: Context
    private lateinit var db: NotebookDatabase
    private lateinit var dao: NotesDao

    @Before
    fun setUp() {
        context = ApplicationProvider.getApplicationContext()

        db = Room.inMemoryDatabaseBuilder(
            context,
            NotebookDatabase::class.java
        ).build()

        dao = db.notesDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    private fun worker(
        api: NotesSyncApi,
        attempt: Int = 0
    ): UploadOneNoteWorker =
        TestListenableWorkerBuilder<UploadOneNoteWorker>(
            context
        )
            .setInputData(
                workDataOf(
                    KEY_OWNER_ID to "user-test-a",
                    KEY_NOTE_ID to "note-014"
                )
            )
            .setWorkerFactory(
                SyncTestWorkerFactory(dao, api)
            )
            .setRunAttemptCount(attempt)
            .build()

    private suspend fun seedPending() {
        dao.upsert(
            NoteEntity(
                id = "note-014",
                ownerId = "user-test-a",
                title = "Bài học WorkManager",
                body = "Đồng bộ khi có mạng.",
                localRevision = 7L,
                pendingSync = true
            )
        )
    }

    @Test
    fun successfulUploadMarksRevisionAsSynced() = runBlocking {
        seedPending()

        val api = FakeNotesSyncApi()
        val result = worker(api).doWork()

        assertEquals(
            "SYNCED",
            result.outputData.getString(KEY_OUTCOME)
        )
        assertEquals(1, api.uploadCount)
        assertEquals(
            false,
            dao.findById(
                "user-test-a", "note-014"
            )?.pendingSync
        )
    }

    @Test
    fun networkErrorRequestsRetryAndKeepsNote() = runBlocking {
        seedPending()

        val api = FakeNotesSyncApi(
            shouldThrowNetworkError = true
        )

        val result = worker(api).doWork()

        assertEquals(
            ListenableWorker.Result.retry(),
            result
        )
        assertEquals(
            true,
            dao.findById(
                "user-test-a", "note-014"
            )?.pendingSync
        )
    }

    @Test
    fun retryBudgetExhaustedFailsWithoutDeletingNote() =
        runBlocking {
            seedPending()

            val api = FakeNotesSyncApi(
                shouldThrowNetworkError = true
            )

            val result = worker(
                api = api,
                attempt = 4
            ).doWork()

            assertEquals(
                "RETRY_EXHAUSTED_NETWORK",
                result.outputData.getString(KEY_ERROR_CODE)
            )
            assertEquals(
                true,
                dao.findById(
                    "user-test-a", "note-014"
                )?.pendingSync
            )
        }
}
```

**Giả định cần có:** `NotebookDatabase` là Room database **trong project test** chứa `NoteEntity` và `NotesDao` của mục 10. Ví dụ cần `@Database` định nghĩa:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

Chỉ dùng `version = 1` khi đây là **database mới độc lập**. Với ứng dụng đã phát hành Room schema version khác, không hạ version hoặc bỏ migrations.

### 22.5. Vì sao outputData test vẫn cần phân biệt kiểu Result?

Trong test trên, một `Result.retry()` không cung cấp outputData cuối; test so sánh Result. Hai test kia kiểm tra outputData, nhưng **để thật chặt**, còn cần kiểm tra đúng loại Result.Success/Failure; không chỉ thấy key tương ứng.

Với API WorkManager version đang dùng, có thể so sánh đối tượng Result do factory trả hoặc dùng assertion thư viện tương thích. Tránh cast không chắc vào loại Result mà API không public theo version.

### 22.6. Test revision đổi trong lúc request

Thêm ca:

```kotlin
@Test
fun localEditDuringUploadIsNotMarkedSynced() = runBlocking {
    seedPending()

    val api = FakeNotesSyncApi(
        afterPut = { _, _ ->
            val current = requireNotNull(
                dao.findById("user-test-a", "note-014")
            )
            dao.upsert(
                current.copy(
                    body = "Bản sửa mới, revision 8",
                    localRevision = 8L,
                    pendingSync = true
                )
            )
        }
    )

    val result = worker(api).doWork()

    assertEquals(
        ListenableWorker.Result.retry(),
        result
    )

    val newest = requireNotNull(
        dao.findById("user-test-a", "note-014")
    )
    assertEquals(8L, newest.localRevision)
    assertEquals(true, newest.pendingSync)
    assertEquals(
        "Bản sửa mới, revision 8",
        newest.body
    )
}
```

Đây là ca **quan trọng hơn chỉ test HTTP 200**. Nó chứng minh Worker không xóa nhầm dấu pending khi server ACK cho revision 7 nhưng người dùng đã viết revision 8 trong lúc đợi.

### 22.7. Không dùng test in-memory làm bằng chứng persistence

`Room.inMemoryDatabaseBuilder` giúp kiểm tra nhanh SQL và Worker. Nó **không chứng minh dữ liệu sống qua process death hoặc reboot**. Với bài học offline-first, bổ sung database có tên file thật, đóng/mở lại Room instance và test trên thiết bị khi cần.

## 23. Integration test `WorkManagerTestInitHelper`: trạng thái và constraints

Để kiểm tra một WorkRequest đã enqueue đi qua `ENQUEUED`/`RUNNING`/`SUCCEEDED` hoặc quay về `ENQUEUED` sau retry, dùng `WorkManagerTestInitHelper` và `TestDriver`.

### 23.1. Phân biệt hai loại test

| Công cụ | Mục tiêu |
| --- | --- |
| `TestListenableWorkerBuilder` | Tạo một Worker, gọi `doWork()`, kiểm tra `Result` và side effects. |
| `WorkManagerTestInitHelper` | Khởi tạo WorkManager ở chế độ test, enqueue, điều khiển constraints/delay, quan sát `WorkInfo`. |
| `TestDriver` | Giả lập điều kiện như “constraints met”, initial delay và chu kỳ trong môi trường test. |
| Kiểm thử thiết bị tắt mạng thật | Xác nhận network constraint/persistence/hành vi hệ thống ngoài fake. |

**Đừng gọi `TestListenableWorkerBuilder.build().doWork()` rồi khẳng định đã kiểm tra backoff thật**: ở bước đó WorkManager scheduler chưa được sử dụng.

### 23.2. Một Worker đơn giản cho integration test

```kotlin
import android.content.Context
import androidx.work.Worker
import androidx.work.WorkerParameters
import androidx.work.workDataOf

class SuccessProbeWorker(
    context: Context,
    params: WorkerParameters
) : Worker(context, params) {

    override fun doWork(): Result =
        Result.success(
            workDataOf(KEY_OUTCOME to "PROBE_OK")
        )
}
```

Lớp này chỉ giúp thử **điều phối**. Nó không gọi Room/Retrofit, không thể chứng minh nghiệp vụ upload. Đó là chủ đích của bài test: cô lập behavior của scheduler.

### 23.3. Phác thảo test constraints (instrumented)

```kotlin
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Assert.assertEquals

// Thực hiện trong test đã cô lập/khởi tạo WorkManager.
// Khởi tạo một lần theo từng test fixture phù hợp.
val context =
    ApplicationProvider.getApplicationContext<Context>()

val config = Configuration.Builder()
    .setExecutor(SynchronousExecutor())
    .build()

WorkManagerTestInitHelper.initializeTestWorkManager(
    context,
    config
)

val manager = WorkManager.getInstance(context)

val request = OneTimeWorkRequestBuilder<SuccessProbeWorker>()
    .setConstraints(
        Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()
    )
    .build()

manager.enqueue(request).result.get()

val driver = requireNotNull(
    WorkManagerTestInitHelper.getTestDriver(context)
)

// Giả lập rằng ràng buộc của request đã được thỏa.
driver.setAllConstraintsMet(request.id)

// Môi trường test cần chờ/tổng hợp hoàn tất bằng cơ chế
// đồng bộ phù hợp với executor/test framework.
val info = manager.getWorkInfoById(request.id).get()
assertEquals(WorkInfo.State.SUCCEEDED, info?.state)
```

**Đây là phác thảo chạy trong fixture**, không phải một class `@Test` độc lập đã cấu hình đầy đủ. Vì scheduling có thể phụ thuộc executor/test mode, đừng copy `.get()` vào UI thread sản xuất hoặc giả định cứ set constraints xong là luôn đọc được SUCCEEDED ngay trong mọi test mode. Tích hợp với `@Before`/`@After` và cơ chế chờ đúng theo phiên bản WorkManager hiện tại.

### 23.4. Kiểm tra `retry` không terminal

Với một `Worker` probe được thiết kế **trả `retry()` đúng một lần** rồi `success()`, hãy assert chuỗi:

```text
ENQUEUED
  → RUNNING
  → ENQUEUED (sau Result.retry)
  → chờ backoff theo TestDriver / lịch
  → RUNNING
  → SUCCEEDED
```

Không assert có một trạng thái tên `RETRY`; không assert chính xác thời gian thực của lần chạy sau theo đồng hồ thiết bị.

### 23.5. Test chuỗi phụ thuộc

Tạo chain A→B bằng `beginWith(...).then(...).enqueue()`:

- A trả success: B được chạy khi đủ điều kiện.
- A trả retry: B không chạy trước khi A thành công.
- A trả failure: B bị đánh dấu FAILED, không thực thi.
- A bị cancel: B bị cancel theo chuỗi.

Test nên xác minh không có side effect của B trong trường hợp A retry/failure, chứ không chỉ so sánh chuỗi log.

## 24. Mô phỏng lỗi HTTP có kiểm soát

Fake `NotesSyncApi` ở mục 22 chỉ mô phỏng IOException hoặc thành công. Để kiểm tra HTTP responses đúng hợp đồng, có thể dùng **MockWebServer** của OkHttp.

### 24.1. Các response mẫu

```text
HTTP/1.1 200 OK
Body: {...}        → thành công theo contract mẫu

HTTP/1.1 408 Request Timeout
                   → retry có giới hạn

HTTP/1.1 429 Too Many Requests
Retry-After: 120   → xử lý rate limit và delay phù hợp

HTTP/1.1 503 Service Unavailable
                   → retry có giới hạn

HTTP/1.1 400 Bad Request
                   → failure (sửa payload)

HTTP/1.1 401 Unauthorized
                   → failure + đăng nhập lại, trừ policy refresh token riêng

HTTP/1.1 403 Forbidden
                   → failure (quyền)

HTTP/1.1 409 Conflict
                   → failure + giải quyết xung đột
```

Đây là các **fixture**, không phải response API thực đã được quan sát. Nếu backend dùng 202 Accepted cho yêu cầu đang xếp hàng, cần biết nó có thực sự xác nhận note đã được ghi bền vững và revision nào, thay vì đánh dấu Room synced quá sớm.

### 24.2. Kiểm tra “server xử lý nhưng client timeout”

Một ca đặc biệt:

1. Client gửi PUT revision 7.
2. Server **đã ghi** revision 7.
3. Mạng ngắt trước khi client nhận response.
4. Worker bắt `IOException` và trả retry.
5. Lần thử tiếp gửi lại **cùng ID/revision**.
6. Backend không tạo một note mới hoặc ghi nhận tác vụ hai lần sai.

Nếu backend không idempotent, `retry()` có thể gây duplicate/side effect. **WorkManager bảo đảm điều phối thử lại, không bảo đảm exactly-once effect trên server**.

### 24.3. Test tình huống server trả 2xx nhưng Room update lỗi

Khi response đã về nhưng cập nhật Room thất bại:

- Không báo note đã đồng bộ nếu local state chưa phản ánh đúng.
- Giữ pending để phục hồi.
- API phải hỗ trợ gửi trùng an toàn.
- Cần chẩn đoán SQLite error khác HTTP/network.
- Không xóa ghi chú vì đã có ACK.

Kịch bản này nhắc rằng **request mạng và transaction Room không nằm trong một transaction nguyên tử**.

## 25. Kế hoạch E2E trên thiết bị thật

Ngoài unit/instrumented tests, ứng dụng offline-first cần kiểm tra tình huống hệ thống thực tế.

### 25.1. OFF → ENQUEUED → mạng trở lại → SUCCEEDED

**Đầu vào:**

```text
Owner: user-test-a
Note ID: note-014
Title: Bài học WorkManager
Body: Đồng bộ khi có mạng.
Local revision: 7
pendingSync: true
Network: OFFLINE CONFIRMED
Backend: Có thể nhận PUT idempotent khi mạng trở lại
```

Quy trình:

1. Tạo note trên thiết bị, commit Room.
2. Xác nhận không có đường Internet.
3. Enqueue unique upload work với `NetworkType.CONNECTED`.
4. Kiểm tra UI vẫn xem/sửa note local được.
5. Quan sát WorkInfo đang **ENQUEUED** chờ constraints, không báo “Đã đồng bộ”.
6. Bật mạng lại và xác nhận endpoint test có thể truy cập.
7. Chờ WorkManager được hệ thống cho phép thực thi (không đặt deadline giả).
8. Xác nhận server nhận đúng ID/revision.
9. Xác nhận Room chuyển `pendingSync=false` cho revision 7.
10. WorkInfo one-time tương ứng vào `SUCCEEDED` và có outcome phù hợp.

**Không coi việc bật Wi‑Fi là bằng chứng work đã chạy.** Chỉ PASS khi có quan sát thực về server ACK và Room state.

### 25.2. Timeout tạm thời → RETRY → thành công

1. Seed cùng note test pending.
2. Fake API/MockWebServer lần đầu timeout.
3. Worker phân loại `IOException`.
4. Trả `Result.retry()`.
5. WorkInfo trở lại `ENQUEUED`, note vẫn pending.
6. Lần thử tiếp server trả kết quả xác nhận.
7. Room mark synced đúng revision.
8. WorkInfo thành `SUCCEEDED`.

Không tự tăng revision chỉ vì một lần retry: **retry cùng bản nội dung** cần gửi an toàn nếu người dùng chưa sửa.

### 25.3. HTTP 401 → failure cần xác thực

1. Note pending vẫn lưu Room.
2. Server trả 401.
3. Worker trả `failure(KEY_ERROR_CODE=AUTH_REQUIRED)` theo policy mẫu.
4. WorkInfo thành `FAILED`.
5. UI thông báo cần xác thực, **không xóa note**.
6. Sau khi người dùng đăng nhập lại, scheduler có thể tạo WorkRequest mới theo chính sách phù hợp.
7. Chỉ đánh dấu note synced sau ACK của request mới.

Không lập lịch retry vô hạn với cùng token sai. Nếu có cơ chế refresh token hợp lệ, test riêng nhánh refresh và retry có giới hạn.

### 25.4. HTTP 409 → xung đột

1. Note local revision 7 pending.
2. Server xác định revision cloud khác với contract.
3. Worker trả failure conflict.
4. Room giữ bản local để người dùng/merge policy xử lý.
5. UI không báo “Đã đồng bộ”.
6. Conflict resolution xác định bản được giữ hoặc merge.
7. Khi dữ liệu đã được xử lý và có revision mới, enqueue một work mới.

**Không mặc định remote thắng** và ghi đè note offline chỉ để work SUCCEEDED.

### 25.5. Hủy work trong lúc đang chạy

1. Upload request bị trì hoãn có kiểm soát trong QA.
2. Hủy WorkRequest.
3. Quan sát WorkInfo có thể chuyển CANCELLED.
4. Worker phải tôn trọng cancellation và không gây side effect local muộn ngoài ý muốn.
5. Room pending không bị xóa sai.
6. Với request đã tới server, test idempotency/đối chiếu trạng thái ở lần phục hồi.

Không lấy hủy work làm cách xóa note. Hủy scheduler và xóa bản ghi là hai nghiệp vụ riêng.

## 26. Ma trận quyết định và kiểm thử chi tiết

**Quy ước:** Các ca dưới là **fixture độc lập** trừ khi mô tả rõ một chuỗi. Không cộng dồn runAttemptCount của các test khác nhau hoặc giả định trạng thái Room từ một ca được giữ cho ca sau.

| Mã | Đầu vào/trạng thái | Kết quả Worker | WorkInfo sau xử lý one-time | Room phải giữ gì? |
| --- | --- | --- | --- | --- |
| **WM-01** | Note đang pending, server ACK 200, revision không đổi. | `success("SYNCED")` | SUCCEEDED | pending=false. |
| **WM-02** | Note đã sync từ trước. | `success("ALREADY_SYNCED")` | SUCCEEDED | Không đổi note. |
| **WM-03** | Không còn record; xóa xử lý qua outbox riêng. | `success("NO_RECORD")` | SUCCEEDED | Không hồi sinh note. |
| **WM-04** | Thiếu noteId. | `failure("INVALID_INPUT")` | FAILED | Không sửa note. |
| **WM-05** | Thiếu ownerId. | `failure("INVALID_INPUT")` | FAILED | Không đọc dữ liệu owner khác. |
| **WM-06** | Lần đầu `IOException`, attempt=0. | retry | ENQUEUED | pending=true. |
| **WM-07** | Timeout, attempt=1. | retry | ENQUEUED | pending=true. |
| **WM-08** | Timeout, attempt=4. | failure retry exhausted | FAILED | pending=true. |
| **WM-09** | HTTP 408, còn ngân sách. | retry | ENQUEUED | pending=true. |
| **WM-10** | HTTP 429, còn ngân sách. | retry/backoff policy | ENQUEUED | pending=true. |
| **WM-11** | HTTP 503, còn ngân sách. | retry | ENQUEUED | pending=true. |
| **WM-12** | HTTP 400 payload sai. | failure | FAILED | pending=true. |
| **WM-13** | HTTP 401, thiếu phiên hợp lệ. | failure auth required | FAILED | pending=true. |
| **WM-14** | HTTP 403, không có quyền. | failure | FAILED | pending=true. |
| **WM-15** | HTTP 409 conflict. | failure conflict | FAILED | Bản local không bị mất. |
| **WM-16** | HTTP 404 theo API của bài. | failure | FAILED | pending=true. |
| **WM-17** | Server ACK rev7, local đã thành rev8. | retry/local changed | ENQUEUED | rev8 pending=true. |
| **WM-18** | Server ACK rev7, local vẫn rev7. | success | SUCCEEDED | rev7 pending=false. |
| **WM-19** | Network OFF, constraint CONNECTED không đạt. | Worker chưa chạy | ENQUEUED | pending=true. |
| **WM-20** | Work bị cancel. | Không nhất thiết có Result từ `doWork` | CANCELLED | Không xóa note. |
| **WM-21** | Work A thành công, B phụ thuộc. | A success | B có thể chạy | B giữ contract riêng. |
| **WM-22** | Work A retry, B phụ thuộc. | A retry | B BLOCKED/đợi | Không chạy B sớm. |
| **WM-23** | Work A failure, B phụ thuộc. | A failure | B FAILED | Không có side effect B. |
| **WM-24** | App gọi KEEP khi work cùng tên còn unfinished. | Có thể bỏ qua request mới | Work cũ tiếp tục | Reconciliation vẫn đảm bảo pending. |
| **WM-25** | Worker đọc note thuộc owner khác. | No record / policy auth, không upload | Tùy hợp đồng | Không lộ dữ liệu chéo owner. |
| **WM-26** | Periodic worker hoàn tất một kỳ. | success/failure theo kỳ | Không terminal SUCCEEDED/FAILED | Trạng thái theo note riêng. |
| **WM-27** | Server đã ghi nhưng response timeout. | retry | ENQUEUED | Không tạo duplicate khi upload lại. |
| **WM-28** | Hủy trong coroutine. | Cancellation được lan truyền | CANCELLED hoặc được điều phối lại theo nguyên nhân stop | pending đúng. |
| **WM-29** | WorkInfo SUCCEEDED do no-op. | success("NO_RECORD") | SUCCEEDED | Không tự hiển thị “note đã sync” nếu note không còn. |
| **WM-30** | Storage/Room update lỗi sau ACK. | failure theo policy mẫu | FAILED | pending vẫn được lưu và cần phục hồi. |

**Không tự đánh PASS cho WorkInfo chỉ dựa vào hàm trả Result trong unit test.** WM-01 đến WM-18 có thể kiểm tra giá trị trả bằng TestListenableWorkerBuilder, còn transition WorkInfo cần WorkManager integration test. WM-19/20/24/26 còn cần môi trường/lịch WorkManager phù hợp.

### 26.1. Đáp án mẫu cho bốn ca trọng tâm

- **WM-01:** success; sau ACK và conditional Room update, note synced.
- **WM-06:** retry; WorkManager chờ backoff, note pending.
- **WM-13:** failure với mã AUTH_REQUIRED, không retry token lỗi vô hạn.
- **WM-17:** retry (hoặc lên lịch lại một work mới có bảo đảm); **không xóa dấu pending của revision 8**.

### 26.2. Dữ liệu cần ghi khi chạy kiểm thử

```text
Case ID:
Device / Android:
App / WorkManager version:
WorkRequest id:
Unique work name (opaque):
Input owner/note ID:
Network constraint:
runAttemptCount:
Injected HTTP result / error:
Expected Result:
Observed Result:
Expected WorkInfo.State:
Observed WorkInfo.State:
Room revision before:
Room revision after:
Room pendingSync before:
Room pendingSync after:
Server-side record count (if test API):
PASS / FAIL / NOT RUN:
```

Không ghi access token, email, body note thật hoặc stack trace chứa dữ liệu nhạy cảm trong báo cáo công khai.

## 27. Kịch bản thực hành: tự thiết kế kết quả cho mười lần chạy

**Bài toán:** Ứng dụng sổ tay có ba note:

| Note | Revision | pendingSync | Mô tả |
| --- | ---: | --- | --- |
| **A — note-014** | 7 | true | Ghi chú cần gửi. |
| **B — note-015** | 3 | false | Đã đồng bộ từ trước. |
| **C — note-016** | 10 | true | Có xung đột dữ liệu với server. |

Các điều kiện:

- `ownerId = "user-test-a"` cho cả ba.
- Mỗi note có WorkRequest riêng, theo contract `UploadOneNoteWorker`.
- WorkManager dùng `NetworkType.CONNECTED`, `BackoffPolicy.EXPONENTIAL` và delay cơ sở **30 giây**.
- `runAttemptCount` là giá trị của từng WorkRequest; không cộng giữa các note.
- API idempotent theo client ID và revision của note.
- Đây là **10 tình huống độc lập**, trừ một tình huống có mô tả rõ tiến trình nhiều lượt.

### 27.1. Đề bài

| Mã | Note | Điều kiện mô phỏng | Học viên cần xác định |
| --- | --- | --- | --- |
| T01 | A | Server 200, Room conditional update=1. | Result, WorkInfo, pendingSync. |
| T02 | A | IOException, attempt=0. | Result, WorkInfo sau lỗi, pendingSync. |
| T03 | A | HTTP 503, attempt=2. | Result, WorkInfo, backoff. |
| T04 | A | HTTP 503, attempt=4. | Result, mã lỗi, pendingSync. |
| T05 | B | Worker thấy pendingSync=false. | Có gọi server không? Result? |
| T06 | A | Thiếu noteId. | Result, có nên retry? |
| T07 | A | HTTP 401. | Result, thao tác người dùng cần làm. |
| T08 | C | HTTP 409. | Result, xử lý dữ liệu local thế nào? |
| T09 | A | Gửi revision 7, người dùng sửa thành revision 8 trước ACK. | Result, điều kiện UPDATE, pendingSync. |
| T10 | A | Constraint CONNECTED chưa đạt. | Worker đã chạy chưa? WorkInfo? |

Không đoán trạng thái SUCCEEDED của T10 chỉ vì thiết bị có WorkRequest trong hệ thống. Đồng thời, T04 là **lần thử thứ năm của cùng WorkRequest** theo cách đếm 0-based, không phải lần thứ tư.

### 27.2. Yêu cầu thực hiện

1. Viết bảng quyết định ba kết quả.
2. Giải thích `Result.retry` không tạo `WorkInfo.State.RETRY`.
3. Dùng `classifyHttpStatus`, `shouldRetry` và `UploadOneNoteWorker` để ánh xạ từng tình huống.
4. Với T09, viết SQL update có điều kiện theo `localRevision`.
5. Với T05, kiểm tra request no-op không sửa note.
6. Dùng unit tests cho HTTP policy và retry budget.
7. Dùng fake API/Room in-memory cho T01, T02, T04, T09.
8. Dùng WorkManagerTestInitHelper để kiểm tra ít nhất một chuyển trạng thái ENQUEUED→RUNNING→SUCCEEDED.
9. Dùng môi trường kiểm soát network constraints cho T10.
10. Ghi lại expected/observed Result, WorkInfo.State và Room state; không điền PASS nếu test chưa chạy.
11. Nêu cách phục hồi khi T07 đã FAILED nhưng người dùng đăng nhập lại.
12. Phân biệt trường hợp note C conflict với lỗi mạng của note A; tránh một lỗi vĩnh viễn chặn đồng bộ mọi note khác.
13. Trình bày vì sao không xóa note khi WorkInfo FAILED.
14. Mô tả cách đảm bảo upload lại không tạo duplicate khi server đã xử lý nhưng response bị mất.

### 27.3. Phiếu kết quả

| Ca | Expected Result | Expected WorkInfo.State | Room pending | Observed | PASS/FAIL |
| --- | --- | --- | --- | --- | --- |
| T01 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T02 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T03 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T04 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T05 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T06 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T07 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T08 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T09 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |
| T10 | [Điền] | [Điền] | [Điền] | [Điền] | [Điền] |

Đây là bài tập chưa được thực thi trong STEP 4. Học viên phải **điền giá trị thực** sau khi chạy test trên project của mình và tách rõ những trường hợp phụ thuộc WorkManager scheduler với test pure function.

### 27.4. Tiêu chí hoàn thành bài thực hành

- Chọn đúng `success/failure/retry` cho cả 10 ca theo policy bài.
- Không có enum WorkInfo.State.RETRY trong báo cáo.
- Retry dùng backoff, không vòng `while(true)` tự sleep.
- Lỗi HTTP 401/403/409 không bị lẫn với mất mạng tạm.
- Có giới hạn retry hoặc chính sách bảo đảm phục hồi lâu dài.
- Room pending chỉ chuyển false sau ACK và đúng revision.
- Công việc failure/cancel không làm mất note.
- Worker không gửi dữ liệu tài khoản khác.
- Test 1 note đã sync là success no-op hợp lệ.
- Có unit test, worker test và WorkManager integration test riêng.
- Ghi rõ phần chưa chạy thay vì tự công bố PASS.
- Có chính sách idempotency server và xử lý race giữa Room insert/enqueue/ACK.

## 28. Đối chiếu đáp án sau khi tự làm

Chỉ đọc phần này sau khi đã tự điền T01–T10.

| Mã | Đáp án theo policy minh họa | Lý do |
| --- | --- | --- |
| **T01** | `success("SYNCED")` → SUCCEEDED, pending=false. | ACK và update revision 7 thành công. |
| **T02** | `retry()` → ENQUEUED, pending=true. | IOException lần đầu, còn ngân sách. |
| **T03** | `retry()` → ENQUEUED, pending=true. | HTTP 503 tạm, attempt=2 còn lượt; lịch retry theo backoff không tức thời. |
| **T04** | `failure("RETRY_EXHAUSTED_HTTP_TRANSIENT")` → FAILED, pending=true. | Attempt=4, không còn lượt theo giới hạn 5 lần thực thi. |
| **T05** | Không gửi HTTP; `success("ALREADY_SYNCED")` → SUCCEEDED, pending=false. | Không có thay đổi cần làm. |
| **T06** | `failure("INVALID_INPUT")` → FAILED, không sửa Room. | Chờ thêm không thể tạo ra noteId bị thiếu. |
| **T07** | `failure("AUTH_REQUIRED")` → FAILED, pending=true. | Cần xác thực hoặc token-refresh policy riêng. |
| **T08** | `failure("CONFLICT_NEEDS_RESOLUTION")` → FAILED, pending=true. | Không ghi đè local; cần giải quyết conflict. |
| **T09** | `retry()` → ENQUEUED, revision 8 pending=true. | UPDATE theo revision 7 không khớp; bản mới chưa ACK. |
| **T10** | Chưa chạy; ENQUEUED, pending=true. | Constraints không đạt; Worker chưa trả Result. |

**Lưu ý diễn giải:** Các kết quả T01–T09 ở cột WorkInfo là **kỳ vọng sau khi WorkManager xử lý Result** trong test tích hợp, không phải trạng thái được trả trực tiếp bởi `worker.doWork()`. Trong test unit trực tiếp Worker, chỉ có Result/Room side effect, không có scheduler transition.

## 29. Những lỗi triển khai phổ biến

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Worker mất mạng nhưng WorkInfo thành FAILED ngay. | Catch IOException rồi trả failure. | Phân loại temporary, dùng retry có backoff. |
| Worker bị HTTP 400 nhưng retry vô hạn. | Mọi exception đều trả retry. | Validation failure cần sửa payload. |
| HTTP 401 liên tục gửi lại token cũ. | Thiếu policy đăng nhập/refresh token. | Failure AUTH_REQUIRED hoặc refresh token an toàn có giới hạn. |
| Note hiển thị “Đã đồng bộ” dù server timeout. | Đánh dấu Room synced trước ACK hoặc chỉ nhìn WorkInfo. | ACK + conditional revision update, quan sát Room. |
| Note mới bị đánh dấu synced sau upload bản cũ. | UPDATE pendingSync=false không kiểm tra revision. | UPDATE WHERE id, ownerId, revision. |
| Work retry không có trạng thái RETRY trong WorkInfo. | Hiểu nhầm Result với State. | Quan sát ENQUEUED/runAttemptCount/stopReason. |
| WorkInfo ENQUEUED nhưng không chạy ngay. | Chờ constraints, backoff, Doze, quota. | Kiểm tra network constraint và scheduler, đừng cam kết ETA. |
| Không còn Internet nhưng Worker vẫn cố upload rồi lỗi. | Không đặt NetworkType.CONNECTED. | Thêm constraint, vẫn xử lý IOException. |
| Worker tự delay nhiều phút. | Retry loop viết tay. | Trả Result.retry() và setBackoffCriteria. |
| Worker không thoát khi app hủy work. | Nuốt CancellationException. | Catch cancellation trước, throw lại. |
| Sau khi app đổi tài khoản, note upload sai server account. | Worker lấy token hiện tại mà không xác nhận owner. | Kiểm tra auth/owner scope và policy logout. |
| Log/WorkInfo lộ body note hoặc token. | Đưa payload vào Data/unique name/log. | Chỉ truyền opaque IDs/mã lỗi, đọc Room. |
| Một note lỗi làm tất cả note khác không sync. | Chain note độc lập, failure lan sang dependents. | Tách work độc lập/outbox, thiết kế chain phù hợp. |
| APPEND vào chain FAILED khiến work mới không chạy. | Dùng ExistingWorkPolicy.APPEND thiếu kiểm tra chain. | Xem APPEND_OR_REPLACE hoặc kiến trúc khác. |
| KEEP không tạo work mới khi note sửa. | Có work cùng tên chưa kết thúc. | Revision guard + reconciliation/outbox. |
| REPLACE dẫn tới nhiều upload bị cancel. | Mỗi lần gõ lại replace work. | Coalesce/debounce và chính sách unique work rõ. |
| Enqueue đã gọi mà note vẫn không đồng bộ sau crash. | Crash giữa Room commit và enqueue. | Transactional outbox/quét pending. |
| Test direct doWork PASS nhưng WorkInfo không như mong đợi. | Chưa chạy WorkManager scheduler. | Dùng WorkManagerTestInitHelper. |
| Test dùng TestWorkerBuilder cho CoroutineWorker. | Sai loại test builder. | Dùng TestListenableWorkerBuilder. |
| Test 503 giả thành công. | Fake network không trả exception thực. | Dùng fake/MockWebServer kiểm soát mã HTTP. |
| Test retry mong outputData error. | retry không có outputData cuối. | Ghi log/domain state nếu cần lý do tạm. |
| WorkRequest periodic không chuyển SUCCEEDED. | Periodic work không terminal theo mỗi chu kỳ. | Quan sát dữ liệu Room/kết quả từng kỳ riêng. |
| UI thấy WorkInfo FAILED rồi xóa note. | Hiểu failure là lỗi dữ liệu. | Giữ local pending, đưa ra đường phục hồi. |
| Worker bị SQLite error nhưng được retry vô hạn. | Catch Exception chung trả retry. | Phân biệt lỗi deterministic/vấn đề dữ liệu, ghi diagnostic. |
| Server tạo note trùng sau retry. | API thiếu idempotency. | Dùng stable ID/idempotency key và contract backend. |
| Server đã ACK nhưng local pending mãi. | SQLite update lỗi/revision thay đổi; thiếu reconciliation. | Kiểm tra revision, retry an toàn, theo dõi outbox. |
| Backoff được tính đúng nhưng chạy muộn hơn bảng. | Scheduler/Doze/quota/constraints. | Coi delay là tối thiểu/chính sách, không thời gian cam kết. |
| Một lần retry sửa dữ liệu note vô tình. | Worker cập nhật timestamp/revision khi chỉ sync. | Tách lastEdited và lastSync, tránh thay revision khi retry. |
| App báo lỗi sync dù đã xóa note đúng cách. | Worker không hiểu tombstone/no-op contract. | Thiết kế riêng thao tác DELETE và kết quả hoàn tất. |
| WorkInfo.State.CANCELLED bị nhầm FAILED. | Không phân biệt hủy với kết quả worker. | Đọc State; tách cancellation policy khỏi HTTP error. |
| Sau logout work cũ vẫn chạy. | Không có cancellation/owner check. | Kiểm tra auth đúng account, policy cleanup/di chuyển outbox. |

### 29.1. Trình tự chẩn đoán

Nếu một work không đưa ghi chú về trạng thái synced:

1. Note có tồn tại đúng owner/id trong Room không?
2. `pendingSync` và `localRevision` hiện tại là gì?
3. WorkRequest đã được enqueue chưa, unique name có trùng với unfinished work không?
4. `WorkInfo.State` là ENQUEUED, RUNNING, FAILED hay CANCELLED?
5. Nếu ENQUEUED, constraint nào chưa đạt? Có backoff không?
6. Nếu RUNNING, Worker đang chờ IO nào, có bị vượt cửa sổ thực thi không?
7. `runAttemptCount` bao nhiêu; đã tới ngân sách retry chưa?
8. Có `stopReason` hoặc dấu hiệu worker bị hệ thống dừng không?
9. Exception là IOException, HttpException hay SQLite/runtime error?
10. HTTP status/mã lỗi thuộc transient hay cần người dùng?
11. API có idempotent theo note ID/revision không?
12. Server đã nhận request nhưng ACK mất trên đường về không?
13. Local note có sửa trong khi request đang thực hiện không?
14. `markSyncedIfUnchanged` trả 1 hay 0?
15. WorkManager Result thực tế là success, failure hay retry?
16. UI có đang đọc WorkInfo mà bỏ qua trạng thái Room không?
17. Có chain prerequisite FAILED/BLOCKED làm work bị chặn không?
18. App có chuyển tài khoản/token sai khi work chạy lại không?
19. Có race Room commit→enqueue hoặc KEEP bỏ qua work mới không?
20. Có log kỹ thuật an toàn và test tái hiện được lỗi không?

## 30. Hiệu năng, năng lượng và quan sát lỗi trong sản phẩm

Một quyết định retry đúng về mặt logic vẫn có thể kém về hiệu năng nếu app tạo quá nhiều WorkRequest.

### 30.1. Những chỉ số nên đo

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số work ENQUEUED theo owner | Có tích tụ hàng đợi bất thường không? |
| Thời gian từ Room commit tới server ACK | Trải nghiệm đồng bộ thực tế, không nhầm thời gian scheduling. |
| Số lần retry theo nhóm lỗi | Phân biệt mạng yếu, 503, 429 và lỗi auth. |
| Phân bố runAttemptCount | Chính sách backoff/cap có hợp lý không? |
| Số note pending qua restart | Có bị bỏ sót enqueue/outbox không? |
| Tỷ lệ work FAILED theo error code | Chọn hành động người dùng/sửa bug. |
| Số duplicate requests trên cùng note revision | Kiểm tra idempotency/coalescing. |
| Thời gian và dung lượng Room transaction | Có ghi thừa khi worker retry không? |
| Tác động pin/đường truyền | Có request trùng hoặc retry khi mạng không ổn định không? |
| Số conflict per account | Cần cải thiện merge policy/server contract không? |

**Không đưa ra số liệu “nhanh X lần” khi chưa benchmark.** Đo ở thiết bị và điều kiện mạng phù hợp, ghi chú phiên bản app/WorkManager/API contract và kích thước dataset.

### 30.2. Dấu vết đủ nhưng không lộ dữ liệu

Ghi các trường như:

```text
work_id
worker_type = UploadOneNoteWorker
attempt_count
work_state
reason_category = NETWORK | HTTP_TRANSIENT | AUTH_REQUIRED
duration_ms
result_type = SUCCESS | FAILURE | RETRY
room_pending_count
```

Không ghi:

```text
Bearer <token>
Nội dung body ghi chú người dùng
Email/phone thật
Nguyên response body chứa dữ liệu nhạy cảm
```

Với WorkInfo, `outputData` chỉ nên chứa mã ngắn, không phải snapshot dữ liệu ghi chú.

### 30.3. Reconciliation sau offline dài

Một điện thoại có thể offline nhiều ngày. Khi app mở lại:

- Room vẫn có note pending.
- Một số work có thể đã bị hủy/FAILED vì hết ngân sách.
- User có thể đổi tài khoản.
- Token có thể hết hạn.
- Backend có thể thay đổi schema/version.

Một quy trình reconciliation nên duyệt **các bản ghi pending/outbox** và quyết định công việc phù hợp, không chỉ dựa vào “lần trước WorkManager có enqueue”. WorkManager là scheduler bền vững, nhưng nguồn sự thật cho thao tác đồng bộ chưa hoàn tất là **dữ liệu nghiệp vụ đã lưu**.

## 31. Câu hỏi tự kiểm tra

1. Ba `Result` mà Worker có thể trả về là gì?
2. `Result.retry()` có tự tạo `WorkInfo.State.RETRY` không?
3. Khi one-time Worker trả `Result.success()`, WorkInfo thường ở trạng thái nào?
4. Khi Worker trả `Result.failure()`, các dependent work trong chain chịu tác động gì?
5. Khi Worker trả `Result.retry()`, WorkInfo quay về đâu?
6. `CANCELLED` có nghĩa giống `FAILED` không?
7. `ENQUEUED` có chắc là work chưa chạy lần nào không?
8. `runAttemptCount = 0` thường đại diện lần chạy thứ mấy?
9. Với giới hạn năm lần thực thi, `runAttemptCount = 4` gặp timeout nên làm gì theo bài?
10. Backoff exponential khác linear thế nào?
11. `setBackoffCriteria` có bảo đảm chạy lại đúng sau 30 giây không?
12. `NetworkType.CONNECTED` có bảo đảm endpoint API server đang hoạt động không?
13. Nếu DNS timeout, theo policy mẫu nên trả gì?
14. HTTP 503 nên xử lý thế nào khi còn ngân sách?
15. HTTP 400 payload sai nên retry vô hạn không?
16. HTTP 401 có thể cần điều gì ngoài retry?
17. Vì sao HTTP 409 không được mặc định ghi đè bản local?
18. Có nên đưa body ghi chú vào WorkManager `Data` không?
19. `Result.retry()` có thể trả outputData mã lỗi không?
20. `setProgress` khác `Result.success(outputData)` ở đâu?
21. Vì sao UI không được báo “Đã đồng bộ” chỉ vì `WorkInfo.SUCCEEDED`?
22. Tại sao phải có revision trong WHERE của câu UPDATE đánh dấu synced?
23. Nếu server ACK revision 7 nhưng Room đang revision 8, pendingSync nên là gì?
24. `@HiltWorker` có tự hoạt động nếu thiếu HiltWorkerFactory/configuration không?
25. Vì sao `CoroutineWorker` cần lan truyền `CancellationException`?
26. Nếu `catch (Exception)` rồi trả retry, rủi ro là gì?
27. Vì sao một note đã sync có thể cho Worker trả success no-op?
28. `ExistingWorkPolicy.KEEP` có thể bỏ qua một enqueue mới trong trường hợp nào?
29. Vì sao KEEP không thay thế transactional outbox?
30. Nếu worker upload nhiều note và chỉ xử lý một nửa, có nên báo success toàn bộ không?
31. Điều gì xảy ra với dependent work nếu prerequisite đang retry?
32. Vì sao không nên đặt các note độc lập vào một chain mà một note 403 làm fail cả chuỗi?
33. Với periodic work, có chờ `WorkInfo.SUCCEEDED` sau mỗi kỳ không?
34. Vì sao `runAttemptCount` của periodic không nên xem là tổng số lần chạy vĩnh viễn?
35. `TestListenableWorkerBuilder` kiểm tra gì, và không kiểm tra gì?
36. `WorkManagerTestInitHelper`/`TestDriver` giúp kiểm tra điều gì?
37. Vì sao một fake HTTP 503 chưa chứng minh Worker đã lên lịch backoff thật?
38. Nếu server đã tạo note rồi client timeout, cần cơ chế gì để retry không tạo duplicate?
39. Nếu Room update lỗi sau server ACK, vì sao phải giữ pending và phục hồi cẩn thận?
40. Vì sao WorkRequest FAILED không đồng nghĩa ghi chú local phải bị xóa?
41. Khi người dùng đăng nhập lại sau `AUTH_REQUIRED`, có thể dùng lại chính WorkRequest đã FAILED không?
42. `stopReason` có thể giúp phân biệt loại điều gì?
43. Vì sao WorkManager không đảm bảo chạy ngay khi bật mạng?
44. Có nên log token hoặc body note vào `outputData` để debug không?
45. Bài học này đã chứng minh mọi tính năng đồng bộ nhiều thiết bị đều an toàn chưa?

### 31.1. Đáp án gợi ý

1. Success, failure, retry.
2. Không; work có thể quay về ENQUEUED.
3. SUCCEEDED cho one-time work.
4. Dependent work bị FAILED, không chạy.
5. ENQUEUED chờ backoff/constraints.
6. Không; cancelled do hủy/lifecycle, failed là kết thúc lỗi.
7. Không; có thể đã retry hoặc bị stop.
8. Lần đầu theo cách đếm 0-based của Worker.
9. Failure với mã RETRY_EXHAUSTED, note vẫn pending.
10. Tuyến tính tăng đều; lũy thừa tăng nhanh hơn qua các lượt.
11. Không; scheduler/constraints/Doze có thể trì hoãn.
12. Không; chỉ là điều kiện kết nối hệ thống.
13. Retry có giới hạn.
14. Retry với backoff khi còn ngân sách.
15. Không; cần sửa input/contract.
16. Đăng nhập lại hoặc refresh token hợp lệ theo policy.
17. Conflict cần merge/resolution, không được làm mất bản sửa.
18. Không; chỉ truyền opaque ID, đọc Room.
19. Không theo API Result.retry chuẩn.
20. Progress là trong lúc chạy; outputData là dữ liệu cuối của Result.
21. Worker có thể success no-op hoặc không đúng hợp đồng server.
22. Tránh ACK bản cũ xóa dấu pending của bản sửa mới.
23. True, vì revision 8 chưa ACK.
24. Không; cần setup DI/WorkManager.
25. Để WorkManager/coroutine dừng đúng.
26. Bug/SQLite/auth có thể bị retry vô hạn và cancellation bị nuốt.
27. Công việc đã hết nghĩa vụ, không cần gửi lại.
28. Khi unique work cùng tên chưa kết thúc.
29. Race Room commit→enqueue và công việc mới bị bỏ qua.
30. Không nếu hợp đồng yêu cầu toàn bộ batch hoàn tất và chưa có continuation.
31. Dependent đợi, chưa chạy.
32. Failure lan qua dependent chain.
33. Không; periodic không terminal SUCCEEDED/FAILED theo kỳ.
34. Nó có thể reset giữa các chu kỳ hoàn tất.
35. Tạo Worker và kiểm tra Result/side effect; không tự test scheduler.
36. Điều phối enqueue, constraints, delays và trạng thái qua WorkManager test.
37. Cần integration test WorkManager/TestDriver cho scheduling.
38. Idempotency theo client ID/revision hoặc idempotency key.
39. Hai hệ thống không giao dịch nguyên tử, cần upload lại an toàn/repair.
40. Work state và dữ liệu người dùng là hai khái niệm riêng.
41. Thường cần tạo WorkRequest mới theo policy, không “retry” terminal request.
42. Lý do Worker bị dừng bởi hệ thống/WorkManager.
43. Thiết bị có constraints, quota, scheduler và năng lượng.
44. Không, bảo vệ dữ liệu riêng tư.
45. Chưa; còn conflict policy, auth, server revision, multi-device E2E.

## 32. Ghi nhớ

- **`success` = công việc hoàn tất**, **`failure` = kết thúc lỗi**, **`retry` = cần WorkManager thử lại theo backoff**. Ba ý nghĩa không hoán đổi được.
- **WorkInfo.State khác Result**: retry đưa one-time work về ENQUEUED, không có State.RETRY.
- **`FAILED` và `CANCELLED` là hai trường hợp khác nhau**, cùng không nên dẫn tới xóa ghi chú Room.
- **Phân loại lỗi trước khi chọn Result**: timeout/408/429/5xx thường transient; input lỗi/403/409 cần xử lý khác theo contract.
- **Constraints ≠ API luôn hoạt động**. Mạng có thể mất sau khi Worker bắt đầu.
- **Retry có backoff và ngân sách rõ**. Đừng viết vòng lặp delay vô hạn hoặc catch tất cả ngoại lệ rồi retry.
- **`CancellationException` phải được lan truyền** khi Worker bị dừng/hủy.
- **`runAttemptCount` là bộ đếm theo WorkRequest**, không phải tổng số lần đồng bộ toàn bộ ghi chú.
- **Đồng bộ một note phải có idempotency**: server có thể xử lý request trước khi response bị mất.
- **Đánh dấu synced có điều kiện theo revision** để không làm mất dấu bản sửa mới.
- **Room giữ dữ liệu offline**; WorkManager scheduling state không thay thế pending/outbox/domain state.
- **Unique work/KEEP không thay thế outbox** hoặc recovery khi process chết giữa Room commit và enqueue.
- **Chain phụ thuộc vào kết quả**: success cho phép chạy tiếp, retry khiến chờ, failure/cancel lan sang dependent.
- **Periodic work không có SUCCEEDED/FAILED terminal theo từng chu kỳ**. Đừng đợi trạng thái này để cập nhật UI.
- **Test theo tầng**: policy unit test, Worker result test, WorkManager scheduling integration test và E2E trên thiết bị.
- **Báo cáo đúng PASS/FAIL/NOT RUN**; mã mẫu chưa chạy không phải bằng chứng sản phẩm đã đồng bộ đúng.

### Tài liệu tham khảo chính thức

- [Android Developers — Define work requests, retry and backoff](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work).
- [Android Developers — Work states](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states).
- [Android Developers — Chaining work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/chain-work).
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — CoroutineWorker API](https://developer.android.com/reference/kotlin/androidx/work/CoroutineWorker).
- [Android Developers — ListenableWorker.Result API](https://developer.android.com/reference/kotlin/androidx/work/ListenableWorker.Result).
- [Android Developers — WorkInfo and runAttemptCount](https://developer.android.com/reference/kotlin/androidx/work/WorkInfo).
- [Android Developers — WorkInfo.State API](https://developer.android.com/reference/kotlin/androidx/work/WorkInfo.State).
- [Android Developers — Test Worker implementations](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl).
- [Android Developers — Integration tests with WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing).
- [Android Developers — WorkManager testing API](https://developer.android.com/reference/kotlin/androidx/work/testing/package-summary).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — Hilt and WorkManager](https://developer.android.com/training/dependency-injection/hilt-jetpack).
- [Android Developers — WorkManager release notes](https://developer.android.com/jetpack/androidx/releases/work).
