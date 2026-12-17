# Dùng unique work để tránh xếp nhiều chuỗi đồng bộ trùng

**Chương:** WorkManager  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/luồng dữ liệu, lưu trữ Room, đồng bộ ngoại tuyến và xử lý tác vụ nền bằng WorkManager.  
**Trọng tâm:** Dùng **`enqueueUniqueWork()` với tên công việc ổn định và chính sách phù hợp** để nhiều tín hiệu đồng bộ không biến thành hàng loạt chuỗi Worker trùng mục đích. Kết hợp với **Room outbox** để không đánh mất thao tác của người dùng, kể cả khi WorkManager gộp các lần yêu cầu chạy.

Giả sử người dùng chỉnh sửa 10 ghi chú liên tiếp trong lúc offline. Mỗi lần bấm Lưu, Repository tạo một operation trong Room và gọi WorkManager để gửi chúng khi có mạng. Nếu mỗi lần đều dùng `enqueue()` với một `OneTimeWorkRequest` mới, ứng dụng có thể tích lũy **10 work requests độc lập** đều làm cùng công việc “đồng bộ các ghi chú đang chờ”. Khi thiết bị có mạng, chúng có thể cùng đọc hàng đợi, tranh nhau gửi HTTP, lặp tác vụ hoặc gặp xung đột.

**Unique work** giải quyết *trùng lịch công việc*; nó **không tự giải quyết trùng bản ghi, trùng HTTP request, mất ACK hay xung đột dữ liệu**. Vì vậy giải pháp đúng có hai tầng:

- **Tầng lập lịch:** Một tên unique work ổn định cho một phạm vi đồng bộ; các trigger lặp được gộp khi work còn pending/running.
- **Tầng dữ liệu:** Mọi ý định tạo/sửa/xóa được lưu **bền vững trong Room outbox** với operation ID ổn định; Worker đọc queue mỗi lần chạy, xử lý retry và chỉ ACK sau phản hồi server hợp lệ.

Bài học dùng ví dụ sổ tay Android offline-first. Các mã `A`, `N01`, `R1` và mốc thời gian đều là **dữ liệu minh họa tự chọn**, không phải định danh có sẵn của một hệ thống thực tế. `SPECIAL_NOTE` của bài không có nội dung bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra vì sao nhiều lần `enqueue()` tạo nhiều work requests độc lập cho cùng mục đích.
2. Phân biệt **WorkRequest ID**, **tag**, **unique work name**, **work chain** và **operation ID của outbox**.
3. Dùng `WorkManager.enqueueUniqueWork(name, ExistingWorkPolicy.KEEP, request)` để gộp trigger khi có một chain chưa hoàn tất cùng tên.
4. Giải thích đúng `KEEP`, `REPLACE`, `APPEND`, `APPEND_OR_REPLACE`, kể cả trường hợp prerequisite FAILED/CANCELLED.
5. Chọn chính sách theo mục tiêu **gộp trigger** hay **bảo đảm có một lượt chạy nối đuôi**, không gán sai tác dụng cho mỗi policy.
6. Thiết kế unique name theo **tài khoản/phạm vi đồng bộ**, không trộn operation của A với B.
7. Ghi thay đổi ghi chú và operation outbox trong một transaction Room; chỉ enqueue sau khi transaction đã commit.
8. Viết `CoroutineWorker` rút các operation đang chờ từ Room, xử lý lỗi tạm thời và không nuốt cancellation.
9. Nhận diện **race của KEEP ở cuối Worker** và mô tả cách recovery để operation mới không bị kẹt.
10. Phân biệt WorkManager retry với **idempotency tại backend**, tránh tuyên bố “chỉ gửi đúng một lần”.
11. Lập lịch periodic reconciliation bằng `enqueueUniquePeriodicWork` khi phù hợp mà không nhầm periodic với one-time.
12. Quan sát `WorkInfo` để chẩn đoán số work active, trạng thái ENQUEUED/RUNNING/BLOCKED/terminal.
13. Kiểm thử enqueue nhiều lần, network constraints, retry, thao tác mới đến trong lúc đang sync, logout và restart.
14. Biết giới hạn của unique work: không thay thế mutex xuyên hệ thống, DB transaction, server contract hay kiểm thử đa tiến trình.

**Yêu cầu trước:** Kotlin coroutine `suspend`, Room `@Dao`/`@Entity`/`@Database`, WorkManager cơ bản và ý tưởng outbox. Không cần backend thật; phần gửi HTTP được biểu diễn bằng interface có contract rõ để tập trung vào unique scheduling.

## 2. Lỗi khi mỗi sự kiện tạo một Worker mới

### 2.1. Mẫu sai: enqueue vô điều kiện

```kotlin
fun onNoteChanged(context: android.content.Context) {
    val request =
        androidx.work.OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .build()

    // SAI nếu cùng một chức năng sync được kích hoạt liên tục.
    androidx.work.WorkManager.getInstance(context)
        .enqueue(request)
}
```

Nếu người dùng lưu N01, N02, N03 và màn hình lại gọi sync khi resume, có thể xuất hiện:

```text
Lưu N01 -------------> enqueue Work#1: sync ALL pending notes
Lưu N02 -------------> enqueue Work#2: sync ALL pending notes
Lưu N03 -------------> enqueue Work#3: sync ALL pending notes
App foreground ------> enqueue Work#4: sync ALL pending notes

Khi có mạng:
Work#1 ----> đọc Room outbox [R1,R2,R3]
Work#2 ----> đọc Room outbox [R1,R2,R3]
Work#3 ----> đọc Room outbox [R1,R2,R3]
Work#4 ----> đọc Room outbox [R1,R2,R3]
          \---- tranh nhau ghi ACK, gửi HTTP trùng, tăng tải
```

Các request `Work#1`–`Work#4` có **UUID WorkRequest khác nhau**. Một tag chung cũng không khiến WorkManager tự deduplicate chúng.

### 2.2. Unique work thay đổi điều gì?

```kotlin
workManager.enqueueUniqueWork(
    "notes-sync:A",
    ExistingWorkPolicy.KEEP,
    request
)
```

Khi chưa có **unfinished unique work chain** mang tên `notes-sync:A`, WorkManager thêm request mới. Khi đã có chain unfinished mang tên đó, `KEEP` giữ chain cũ và **không thêm** request vừa truyền. Vì thế 10 lần gọi có thể chỉ để lại **một work đang chờ/chạy** cho account A trong cùng giai đoạn.

Đây là hành vi quản lý **work records của WorkManager**, không kiểm tra sự tương đương của payload trong HTTP.

### 2.3. Khác nhau giữa “không có work trùng” và “không mất dữ liệu”

Hai mục tiêu độc lập:

| Mục tiêu | Cơ chế chính | Không tự bảo đảm |
| --- | --- | --- |
| Không xếp 10 worker đồng bộ giống nhau | `enqueueUniqueWork` + `KEEP` | Mọi operation mới đều được xử lý ngay lập tức |
| Không mất lần sửa ghi chú | Room outbox transaction | Chỉ HTTP được gửi đúng một lần |
| Không gửi request lặp gây side effect | Server idempotency key + transaction backend | Một Worker sẽ không bao giờ bị retry |
| Không gửi dữ liệu sai tài khoản | Account-scoped query + auth check | Unique name đơn thuần chứng minh quyền sở hữu |
| Đồng bộ sau khi mạng trở lại | WorkManager constraints + recovery trigger | Tác vụ chạy tức thì, đúng giờ tuyệt đối |
| Chống sửa đè dữ liệu mới | Version/ETag + conflict policy | Unique work tự chọn phiên bản nào thắng |

**Nguyên tắc:** Dữ liệu nghiệp vụ phải sống trong Room; unique work chỉ là **tín hiệu “hãy xử lý queue”**.

## 3. Năm khái niệm không được đánh đồng

### 3.1. WorkRequest ID

Mỗi `OneTimeWorkRequest` có một `UUID`:
 
```kotlin
val request = OneTimeWorkRequestBuilder<NotesSyncWorker>().build()
val workRequestId: java.util.UUID = request.id
```

WorkRequest ID xác định **một request cụ thể**. Nếu bạn tạo object request mới 10 lần, bạn nhận 10 UUID. Ngay cả khi 9 request bị `KEEP` bỏ qua, object bạn vừa build vẫn có ID riêng; **không coi UUID đó là bằng chứng WorkManager đã enqueue request**.

### 3.2. Tag

```kotlin
OneTimeWorkRequestBuilder<NotesSyncWorker>()
    .addTag("notes")
    .addTag("sync")
    .build()
```

Tag dùng để **nhóm, quan sát hoặc hủy** công việc cùng nhãn. Nhiều work requests có thể cùng tag. `addTag("sync")` **không** tự loại các request trùng nhau.

### 3.3. Unique work name

Tên unique là một **`String` do ứng dụng xác định**, ví dụ `"notes-sync:A"`. Tên được WorkManager dùng để tìm unfinished work cùng phạm vi và áp dụng conflict policy khi enqueue.

- Nếu là đồng bộ **một account tại một thời điểm**, có thể dùng unique name ổn định theo account.
- Nếu cùng một account có hai luồng nghiệp vụ độc lập (upload notes và cleanup logs), dùng **hai tên khác nhau**.
- Không dùng UUID ngẫu nhiên làm tên unique **ở mỗi lần enqueue** vì như vậy mọi lần đều có tên khác và cơ chế gộp không còn tác dụng.

### 3.4. Work chain / WorkContinuation

Một chain là một **đồ thị dependency** giữa một hoặc nhiều WorkRequest. Ví dụ:

```text
[A chuẩn bị] ---> [B upload] ---> [C cleanup]
```

Khi dùng `APPEND`, WorkManager nối request mới vào **cuối chain cùng unique name**. Khi dùng `KEEP`, các trigger trùng không được nối thêm nếu chain còn unfinished.

Một unique name **không nhất thiết đồng nghĩa đúng một WorkRequest trong toàn bộ lịch sử**. Với `APPEND` hoặc `APPEND_OR_REPLACE`, cùng tên có thể gắn với nhiều work nodes nối tiếp. Với `KEEP`, sau khi chain cũ **hoàn tất**, một trigger mới hợp lệ có thể khởi tạo lần chạy mới cùng tên.

### 3.5. Operation ID trong outbox

`R1` đại diện một **hành động nghiệp vụ** (ví dụ sửa note N01), không phải UUID WorkManager:
 
```text
WorkRequest ID: aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
Unique work name: notes-sync:A
Room operation ID: R1
Room note ID: N01
Account ID: A
```

Một Worker có thể xử lý **nhiều operation R1, R2, R3**. Nếu Worker bị retry, nó có thể xử lý lại một operation chưa có ACK; vì thế **R1 phải giữ nguyên** cho đến khi backend xác nhận hoặc conflict được giải quyết. Không sinh operation ID mới chỉ vì WorkRequest được tạo mới.

## 4. So sánh bốn ExistingWorkPolicy

Khi gọi `enqueueUniqueWork` với tên đã có **unfinished chain**, WorkManager dùng `ExistingWorkPolicy`:

| Chính sách | Hành vi khi có chain chưa kết thúc | Phù hợp | Rủi ro cần lưu ý |
| --- | --- | --- | --- |
| `KEEP` | **Giữ chain cũ; bỏ qua request mới** | Gộp nhiều trigger đồng bộ cùng queue | Trigger cuối có thể bị bỏ qua gần lúc worker kết thúc; cần recovery |
| `REPLACE` | **Cancel chain cũ, tạo request mới** | Công việc cũ mất giá trị, muốn bắt đầu lại | Dừng tác vụ đang gửi, gây retry/side effect lặp |
| `APPEND` | Thêm request mới **sau các leaf** của chain cũ | Có việc nối tiếp thực sự phải chạy theo thứ tự | Gọi 100 lần có thể tạo **100 node chờ**; failed/cancelled prerequisite làm con bị fail/cancel |
| `APPEND_OR_REPLACE` | Append nếu còn chain; bỏ prerequisites FAILED/CANCELLED và tạo chain mới khi cần | Muốn có lượt chạy tiếp theo cả sau lỗi của chain trước | **Vẫn có thể tạo chain rất dài**, không phải coalescing như KEEP |

**Câu dễ sai nhất:** “`APPEND_OR_REPLACE` ngăn enqueue duplicate vì cùng unique name.” Thực tế nó **giữ một tên chain** nhưng có thể **thêm một node sau mỗi lần gọi**. Điều đó chống tạo nhiều **chain độc lập cùng tên** theo quản lý WorkManager, **không** chống tạo nhiều *work units* trùng.

### 4.1. KEEP: lựa chọn mặc định cho tín hiệu “rút outbox”

```kotlin
workManager.enqueueUniqueWork(
    "notes-sync:A",
    ExistingWorkPolicy.KEEP,
    syncRequest
)
```

Thích hợp khi:
- Worker **mỗi lần chạy đều đọc outbox từ Room** thay vì input noteId cố định;
- một Worker có thể xử lý nhiều pending operations;
- các lần gọi từ nút Lưu, khi có mạng và foreground đều mang cùng ý nghĩa **“đánh thức đồng bộ”**;
- có cơ chế bổ sung để phát hiện operation bị kẹt do race ở cuối Worker.

**Lưu ý:** Nếu công việc bị `Result.retry()` hoặc chờ network constraint, nó vẫn là unfinished work. `KEEP` không tạo request mới mỗi lần người dùng thao tác; đây chính là hiệu ứng giảm số work records cần đạt.

### 4.2. REPLACE: có thể gây hủy và gửi lại

```kotlin
workManager.enqueueUniqueWork(
    "notes-sync:A",
    ExistingWorkPolicy.REPLACE,
    syncRequest
)
```

Nếu request cũ đang gửi R1, `REPLACE` đánh dấu/cancel công việc cũ. Tuy nhiên HTTP request **có thể đã được server commit trước khi Worker bị dừng**, nên request mới lại gửi R1 khi chưa có ACK. WorkManager không thể rollback HTTP server.

Vì thế `REPLACE` **thường không phù hợp** để gộp trigger sync outbox. Nó phù hợp hơn với công việc kết quả cũ thực sự lỗi thời và có thể thay thế an toàn (ví dụ dựng lại một thumbnail từ nội dung mới), nhưng vẫn phải xử lý cancellation/cooperative stop.

### 4.3. APPEND: công việc mới phụ thuộc thành công trước đó

```text
Work X (notes-sync:A) -> Work Y -> Work Z
```

Y là công việc con phụ thuộc X, Z phụ thuộc Y. Nếu X bị đánh dấu FAILED/CANCELLED, work phía sau cũng có thể thừa hưởng FAILED/CANCELLED mà không chạy. Khi app muốn bất kể sync run trước có lỗi hay không vẫn thử lần mới, `APPEND` có thể không đáp ứng.

Dùng APPEND khi cần **chính chuỗi phụ thuộc**, không vì mong hạn chế số lần enqueue.

### 4.4. APPEND_OR_REPLACE: không làm việc mới bị chặn bởi FAILED/CANCELLED

```kotlin
workManager.enqueueUniqueWork(
    "notes-sync:A",
    ExistingWorkPolicy.APPEND_OR_REPLACE,
    syncRequest
)
```

Nếu chain trước chưa hoàn thành, request mới được nối sau. Nếu có prerequisites FAILED/CANCELLED, chính sách này loại bỏ prerequisites không phù hợp để request mới có thể bắt đầu chain mới.

Lợi ích: một request đến **khi worker cũ đang chạy**, kể cả gần lúc worker kết thúc, sẽ tạo lượt chạy nối đuôi khi công việc cũ còn active; do đó giảm nguy cơ bỏ sót trigger cuối so với KEEP.

Đổi lại: với mỗi lượt lưu, bạn vẫn có thể tạo thêm một WorkRequest. Ví dụ có 1.000 lần save, có thể có 1.000 node sync giống nhau; đa số chạy sau đó sẽ thấy queue rỗng rồi trả success. **Đó không phải đáp án tốt nếu mục tiêu chính là giảm số công việc trùng.** Có thể kết hợp một cơ chế giới hạn trigger ở tầng application/DB nhưng phải kiểm soát race và process death.

### 4.5. Terminal states và lần enqueue mới

`KEEP` chỉ bỏ qua request mới khi còn **unfinished work** cùng tên. Nếu chain cũ đã hoàn tất (SUCCEEDED/FAILED/CANCELLED) và không còn unfinished chain theo semantics WorkManager, lần enqueue mới có thể bắt đầu một sequence mới.

Không diễn giải `KEEP` là “một lần trong đời app”: một app có thể đồng bộ hôm nay, hoàn thành, và đồng bộ tiếp vào ngày mai với **cùng tên**. Khi quan sát WorkInfo theo unique name, có thể còn những record lịch sử terminal tùy pruning; phải đếm **các work chưa terminal** chứ không chỉ lấy kích thước list.

## 5. Chọn chính sách theo yêu cầu thật

| Yêu cầu | Hướng phù hợp | Giải thích |
| --- | --- | --- |
| Nhiều trigger nhưng **cùng một queue** | `KEEP` + Worker drain queue + recovery | Chống tích lũy work requests |
| Có việc B **phải chạy sau** A và không phải cùng queue | `APPEND` | Dependency thực sự, không phải dedup |
| Muốn lượt chạy mới không bị FAILED/CANCELLED prerequisite chặn | `APPEND_OR_REPLACE` | Chấp nhận tăng số work nodes |
| Tác vụ cũ vô ích hoàn toàn, có thể cancel an toàn | `REPLACE` | Cẩn trọng với side effects đã phát |
| Tự động đối chiếu mỗi khoảng thời gian | `enqueueUniquePeriodicWork` | Work định kỳ, không dùng one-time policy |
| Muốn cùng operation HTTP không có side effect lặp | Backend idempotency | Unique work **không** thay thế |
| Muốn trigger cuối không bao giờ mất kể cả process death | Outbox bền vững + scheduling/recovery protocol | KEEP một mình chưa đủ |

Trong phần code chính, chọn `KEEP`. Một mục riêng sẽ giải thích **cửa sổ race ở cuối Worker** và chiến lược phục hồi thực dụng bằng startup/foreground/periodic wake-up; điều này là điều kiện cần để không đưa ra lời hứa sai rằng chỉ với KEEP mọi pending operation đều được xử lý ngay.

## 6. Cấu hình WorkManager và Room cho Kotlin

### 6.1. Phiên bản minh họa

Tại thời điểm soạn bài **15/12/2026**, theo AndroidX release notes, **WorkManager 2.12.0** là bản ổn định được phát hành ngày **23/09/2026**. Nhánh 2.12 nâng **minSdk lên API 24** (Android 7.0); WorkManager yêu cầu `compileSdk ≥ 33`. Bài sử dụng `CoroutineWorker` và AndroidX Work 2.12.0.

Nếu dự án vẫn hỗ trợ **minSdk 23**, không thể sao chép nguyên cấu hình 2.12.0 rồi mong dependency hợp lệ; phải chọn một phiên bản WorkManager hỗ trợ minSdk đó sau khi đánh giá release notes và kiểm thử. Room và WorkManager có yêu cầu minSdk riêng, nên cần tuân thủ mức **cao nhất** của toàn bộ dependency graph.

### 6.2. Gradle dependencies

Đoạn bổ sung vào `app/build.gradle.kts` hiện có:

```kotlin
android {
    compileSdk = 36

    defaultConfig {
        minSdk = 24
    }
}

dependencies {
    val workVersion = "2.12.0"
    val roomVersion = "2.8.5"

    implementation("androidx.work:work-runtime-ktx:$workVersion")
    androidTestImplementation("androidx.work:work-testing:$workVersion")

    implementation("androidx.room:room-runtime:$roomVersion")
    ksp("androidx.room:room-compiler:$roomVersion")
    androidTestImplementation("androidx.room:room-testing:$roomVersion")

    // Project cần có Kotlin coroutines/Lifecycle/Compose ở các phần
    // ứng dụng tương ứng; không viết lại toàn bộ Gradle ở đây.
}
```

**Điều kiện:** Plugin KSP được apply trong module với phiên bản tương thích Kotlin/AGP. Nếu dự án đã dùng version catalog, tiếp tục dùng alias có sẵn. `compileSdk = 36` là **giá trị minh họa được chọn cho bài**, không phải một yêu cầu duy nhất cho WorkManager; tài liệu chính thức xác định tối thiểu `compileSdk 33` của thư viện. Các phiên bản dependency thực tế phải theo cấu hình dự án.

### 6.3. Dự án mẫu phân lớp

```text
com.example.notes/
├── data/
│   ├── NoteEntity.kt
│   ├── SyncOperationEntity.kt
│   ├── NotesDao.kt
│   ├── NotesDatabase.kt
│   └── NotesRepository.kt
├── sync/
│   ├── NotesSyncScheduler.kt
│   ├── NotesSyncCoordinator.kt
│   └── NotesSyncWorker.kt
└── ui/
    ├── NotesViewModel.kt
    └── NotesScreen.kt
```

Trong các đoạn code phía dưới, dùng một package `com.example.notes` để dễ sao chép liên tục; bạn có thể tách subpackage và bổ sung import. Không coi cấu trúc này là yêu cầu duy nhất của Android Architecture.

## 7. Room outbox: dữ liệu bền vững nằm ngoài WorkManager Data

### 7.1. Entity cho ghi chú và operation

```kotlin
package com.example.notes

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val serverEtag: String?,
    val syncState: String,
    val updatedAtEpochMs: Long
)

@Entity(
    tableName = "note_sync_ops",
    indices = [
        Index(value = ["accountId", "status", "createdAtEpochMs"])
    ]
)
data class SyncOperationEntity(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val noteId: String,
    val type: String,       // UPSERT / DELETE tùy contract
    val payloadJson: String,
    val baseEtag: String?,
    val localRevision: Long,
    val createdAtEpochMs: Long,
    val status: String = "PENDING"
)
```

**Tách ID:**
- `noteId` định danh ghi chú **trong một tài khoản**.
- `operationId` định danh một lần thay đổi cần gửi, ví dụ `R1`.
- `WorkRequest.id` chỉ định một lần WorkManager scheduling.
- `uniqueWorkName` chỉ định “người rút queue của tài khoản này”, ví dụ `notes-sync:A`.

Không lấy WorkRequest ID làm operation ID: một Worker có thể xử lý nhiều operation; khi Worker retry, operation phải giữ nguyên ID.

### 7.2. DAO đọc pending theo tài khoản

```kotlin
package com.example.notes

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun findNote(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query(
        "SELECT * FROM notes " +
        "WHERE accountId = :accountId " +
        "ORDER BY updatedAtEpochMs DESC, noteId ASC"
    )
    fun observeNotes(accountId: String): Flow<List<NoteEntity>>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertNote(note: NoteEntity)

    @Update
    suspend fun updateNote(note: NoteEntity): Int

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insertOperation(operation: SyncOperationEntity)

    @Query(
        "SELECT candidate.* FROM note_sync_ops AS candidate " +
        "WHERE candidate.accountId = :accountId " +
        "AND candidate.status = 'PENDING' " +
        "AND NOT EXISTS ( " +
        "  SELECT 1 FROM note_sync_ops AS earlier " +
        "  WHERE earlier.accountId = candidate.accountId " +
        "  AND earlier.noteId = candidate.noteId " +
        "  AND earlier.localRevision < candidate.localRevision " +
        "  AND earlier.status IN ('PENDING', 'CONFLICT') " +
        ") " +
        "ORDER BY candidate.createdAtEpochMs ASC, " +
        "candidate.operationId ASC " +
        "LIMIT 1"
    )
    suspend fun nextReady(
        accountId: String
    ): SyncOperationEntity?

    @Query(
        "SELECT COUNT(*) FROM note_sync_ops " +
        "WHERE accountId = :accountId AND status = 'PENDING'"
    )
    suspend fun countPending(accountId: String): Int

    @Query(
        "UPDATE note_sync_ops SET status = 'ACKED' " +
        "WHERE accountId = :accountId AND operationId = :operationId " +
        "AND status = 'PENDING'"
    )
    suspend fun markAcknowledged(
        accountId: String,
        operationId: String
    ): Int

    @Query(
        "UPDATE note_sync_ops SET status = 'CONFLICT' " +
        "WHERE accountId = :accountId AND operationId = :operationId " +
        "AND status = 'PENDING'"
    )
    suspend fun markConflict(
        accountId: String,
        operationId: String
    ): Int

    @Query(
        "SELECT COUNT(*) FROM note_sync_ops " +
        "WHERE accountId = :accountId AND noteId = :noteId " +
        "AND status IN ('PENDING', 'CONFLICT')"
    )
    suspend fun countUnresolved(
        accountId: String,
        noteId: String
    ): Int
}
```

**Điều kiện chọn đúng thứ tự:** `nextReady` chỉ trả operation `PENDING` **không có operation phiên bản local nhỏ hơn trên cùng note còn PENDING/CONFLICT**. Vì vậy khi R1 của N01 chưa được ACK, R2 của N01 không được chọn gửi trước; các note khác vẫn có thể được xử lý. `createdAtEpochMs` chỉ dùng sắp xếp **giữa các operation đã đủ điều kiện**, không thay thế `localRevision` cho thứ tự của một note. Cần đảm bảo `localRevision` tăng đúng bằng Room transaction ở mọi đường lưu.

**Phạm vi của ví dụ:** Để tập trung vào scheduling, DAO chỉ chọn operation có trạng thái `PENDING`. Một production outbox có thể thêm `IN_FLIGHT`, `leaseExpiresAt`, nhiều lần retry và thứ tự operation trên mỗi note. Với trạng thái IN_FLIGHT, **phải có cơ chế phục hồi lease sau crash**, nếu không operation có thể mắc kẹt vĩnh viễn.

### 7.3. Database

```kotlin
package com.example.notes

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        SyncOperationEntity::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

`version=1` chỉ là schema **của dự án học tập mới**. Không giảm version của app đã phát hành hoặc thêm `fallbackToDestructiveMigration()` cho dữ liệu ghi chú đang có outbox. Cần migration thật khi nâng schema.

### 7.4. Repository lưu note và operation cùng một transaction

```kotlin
package com.example.notes

import androidx.room.withTransaction
import java.util.UUID

data class SavedLocally(
    val operationId: String,
    val localRevision: Long
)

class NotesRepository(
    private val database: NotesDatabase,
    private val scheduler: SyncTrigger,
    private val clock: () -> Long = System::currentTimeMillis,
    private val operationIdFactory: () -> String = {
        UUID.randomUUID().toString()
    }
) {
    private val dao = database.notesDao()

    fun observeNotes(accountId: String) =
        dao.observeNotes(accountId)

    suspend fun editNote(
        accountId: String,
        noteId: String,
        expectedLocalRevision: Long,
        title: String,
        body: String
    ): SavedLocally {
        require(accountId.isNotBlank())
        val now = clock()
        val opId = operationIdFactory()

        val saved = database.withTransaction {
            val current = checkNotNull(
                dao.findNote(accountId, noteId)
            ) { "Ghi chú không tồn tại hoặc sai tài khoản" }

            check(current.localRevision == expectedLocalRevision) {
                "Ghi chú đã đổi: giữ bản nháp và yêu cầu đối chiếu"
            }

            val nextRevision = current.localRevision + 1L

            check(
                dao.updateNote(
                    current.copy(
                        title = title,
                        body = body,
                        localRevision = nextRevision,
                        syncState = "PENDING",
                        updatedAtEpochMs = now
                    )
                ) == 1
            )

            dao.insertOperation(
                SyncOperationEntity(
                    operationId = opId,
                    accountId = accountId,
                    noteId = noteId,
                    type = "UPSERT",
                    payloadJson = encodeNotePayload(title, body),
                    baseEtag = current.serverEtag,
                    localRevision = nextRevision,
                    createdAtEpochMs = now
                )
            )

            SavedLocally(opId, nextRevision)
        }

        // Chỉ đánh thức WorkManager SAU khi Room commit thành công.
        // Nếu bước enqueue lỗi, note + operation vẫn đã được lưu;
        // tránh báo "chưa lưu" sai, để recovery quét lại outbox.
        try {
            scheduler.requestSync(accountId)
        } catch (scheduleError: RuntimeException) {
            android.util.Log.w(
                "NotesSync",
                "Không enqueue được; cần recovery từ Room outbox",
                scheduleError
            )
        }

        return saved
    }
}
```

`encodeNotePayload(title, body)` là helper serializer cần được khai báo trong cùng package. Một bản đơn giản trên Android dùng `org.json.JSONObject` để escape ký tự đúng:

```kotlin
private fun encodeNotePayload(title: String, body: String): String =
    org.json.JSONObject()
        .put("title", title)
        .put("body", body)
        .toString()
```

Với payload có cấu trúc phức tạp, dùng kotlinx.serialization/Moshi và schema version theo hợp đồng API. Mẫu trên **kiểm tra expectedLocalRevision ngay trong Room transaction** để không ghi đè form đã mở từ revision cũ; UI phải giữ bản nháp khi điều kiện không khớp và hiển thị xung đột phù hợp.

**Điểm bắt buộc:** Nếu app crash **sau Room commit nhưng trước `scheduler.requestSync()`**, operation vẫn còn trong Room nhưng chưa có wake-up mới. Bởi vậy cần thêm **recovery trigger** lúc app khởi động/đăng nhập, foreground, hoặc periodic wake-up theo chính sách sản phẩm. Nếu việc enqueue ném lỗi đồng bộ, code trên vẫn trả trạng thái **đã lưu cục bộ** và ghi nhận lỗi metadata; nếu quá trình enqueue bất đồng bộ thất bại, cơ chế recovery cũng là lưới an toàn. Chỉ gọi scheduler sau transaction **không tự xóa cửa sổ crash** đó.

**Lưu ý nghiệp vụ:** Hai lần sửa cùng note có thể tạo R1 và R2, cả hai lấy cùng base ETag nếu chưa có ACK. Upload coordinator cần serialize theo note và giải quyết version/ETag của operation sau trước khi gửi, không mù quáng gửi cả hai đồng thời. Điều này độc lập với việc unique work có một Worker hay nhiều Worker.

## 8. Scheduler gộp trigger bằng enqueueUniqueWork + KEEP

### 8.1. API scheduler

Tạo `NotesSyncScheduler.kt`:

```kotlin
package com.example.notes

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

interface SyncTrigger {
    fun requestSync(accountId: String)
}

class NotesSyncScheduler(
    private val context: Context,
    private val workManager: WorkManager =
        WorkManager.getInstance(context.applicationContext)
) : SyncTrigger {
    companion object {
        const val KEY_ACCOUNT_ID = "account_id"

        // Cùng account / cùng ý định sync => luôn cùng name.
        fun uniqueName(accountId: String): String =
            "notes-sync:$accountId"
    }

    override fun requestSync(accountId: String) {
        require(accountId.isNotBlank())

        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setInputData(
                    workDataOf(KEY_ACCOUNT_ID to accountId)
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
            uniqueName(accountId),
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Định nghĩa rõ hợp đồng:**
- 10 lần gọi `requestSync("A")` trong lúc một sync của A còn ENQUEUED/RUNNING/BLOCKED → chỉ một unfinished unique sequence mang tên `notes-sync:A` được giữ (với KEEP).
- `requestSync("B")` dùng tên `notes-sync:B`, không bị KEEP của A làm mất lượt chạy của B.
- `KEY_ACCOUNT_ID` cho Worker biết **queue nào cần kiểm tra**, **không phải bằng chứng đăng nhập**. Worker phải xác thực account đang được phép đồng bộ trước khi gửi.
- `workDataOf` chỉ mang account identifier, **không chứa token, title/body hay toàn bộ outbox**. Với dữ liệu account nhạy cảm, dùng opaque local account slot ID thay vì đưa PII vào WorkManager DB/name.
- `NetworkType.CONNECTED` chỉ cho biết hệ thống thấy mạng; không bảo đảm backend truy cập được. Worker cần retry khi `IOException`/5xx/429 theo contract.

### 8.2. Điều kiện KEEP thực sự làm gì?

```text
T0  requestSync(A)  -> Work A#1 ENQUEUED
T1  requestSync(A)  -> KEEP A#1; request mới không được thêm
T2  requestSync(A)  -> KEEP A#1
T3  network available
T4  Work A#1 RUNNING, đọc tất cả pending operations
T5  Work A#1 SUCCESS
T6  requestSync(A)  -> có thể tạo Work A#2 vì chain trước đã xong
```

**Chính xác hơn:** KEEP gộp **những lần enqueue có một unfinished unique chain cùng tên**. Nó không xóa record lịch sử, không hứa toàn bộ đời ứng dụng chỉ có một UUID, cũng không hứa luôn chỉ có một HTTP request.

### 8.3. Tại sao requestSync không cần biết noteId?

Vì Worker luôn đọc Room:

```text
Room outbox A:
  R1 = UPDATE N01
  R2 = UPDATE N02
  R3 = DELETE N03 (nếu ứng dụng hỗ trợ)

Unique worker A:
  đọc pending theo account=A
  gửi lần lượt R1, R2, R3 theo chính sách
```

Không đưa noteId/R1 vào inputData của `OneTimeWorkRequest` rồi mong `KEEP` vẫn xử lý request R2 mới, vì request mới có thể bị **bỏ qua hoàn toàn**. **Worker phải đọc toàn bộ queue**, không chỉ một operation được truyền qua WorkManager Data.

### 8.4. Scheduler không đồng nghĩa thao tác đã thành công

`workManager.enqueueUniqueWork(...)` trả một `Operation` đại diện thao tác **enqueue**. Điều đó không chứng minh Worker đã chạy, API đã trả ACK hay dữ liệu đã đồng bộ. Trong UX, nhãn nên là “Đã lưu trên thiết bị, chờ đồng bộ” cho đến khi outbox được ACK đúng.

Nếu UI cần quan sát, dùng `WorkInfo` để hiển thị tình trạng scheduler và dữ liệu từ Room outbox để kết luận nghiệp vụ. Không lấy duy nhất `WorkInfo.State.SUCCEEDED` làm bằng chứng mọi operation đều thành công — Worker có thể trả success khi account chưa đăng nhập và vẫn giữ queue.

## 9. CoroutineWorker rút queue: một lượt chạy xử lý nhiều operation

### 9.1. Vì sao Worker không nhận một noteId rồi gửi luôn?

Khi dùng `KEEP`, request thứ hai có thể bị bỏ qua. Nếu Worker chỉ xử lý `noteId` trong `inputData` của **request đầu**, note của lần lưu thứ hai có nguy cơ **không được gửi**.

**Sai về kiến trúc:**

```text
Work A#1 nhận noteId=N01
User sửa N02 -> request Work A#2(input=N02)
KEEP bỏ Work A#2
Work A#1 chỉ gửi N01 -> N02 nằm trong Room nhưng không được xét
```

**Đúng:** Work A#1 nhận account A rồi **đọc mọi operation đủ điều kiện từ Room**, xử lý cho đến khi queue rỗng hoặc có lý do dừng có kiểm soát.

### 9.2. Chuẩn hóa kết quả từ API

Tầng HTTP nên chuyển status/exception thành một kết quả nghiệp vụ rõ:

```kotlin
package com.example.notes

sealed interface SendOutcome {
    data class Accepted(
        val serverEtag: String?
    ) : SendOutcome

    data object RetryLater : SendOutcome
    data object AuthRequired : SendOutcome
    data object Conflict : SendOutcome
}

interface NotesServerApi {
    // Implement Retrofit/Ktor tùy project, gửi theo operationId ổn định.
    suspend fun send(
        operation: SyncOperationEntity,
        bearerToken: String
    ): SendOutcome
}

interface NotesAuth {
    // Chỉ cấp credential đúng account, null khi chưa có quyền.
    suspend fun bearerTokenFor(accountId: String): String?
}
```

Hợp đồng ứng xử của `send` cần được định nghĩa:
- `Accepted` khi server **đã commit** theo contract, ví dụ HTTP 200/204; **không** coi `202 Accepted` là hoàn tất trừ khi backend có cơ chế xác nhận riêng.
- `RetryLater` với 429/5xx/lỗi mạng có thể hồi phục; không mất operation.
- `AuthRequired` với 401 hoặc session A không hợp lệ; không gửi bằng token B.
- `Conflict` với 409/412, cần giữ nội dung local và cho hòa giải.
- Với các mã 400/403/404 hoặc lỗi dữ liệu không thể retry, **không** retry vô hạn; bổ sung kiểu kết quả terminal/needs-review tương ứng theo API thật. Ví dụ chỉ dùng bốn nhánh để minh họa nguyên tắc.

**Đừng dùng một kiểu `Boolean success`** vì false có thể là timeout, conflict, mất quyền, payload sai hoặc server không tồn tại; mỗi trường hợp đòi hỏi cách xử lý khác nhau.

### 9.3. Kết quả xử lý cả queue

```kotlin
package com.example.notes

enum class DrainOutcome {
    EMPTY,
    RETRY_LATER,
    WAITING_FOR_AUTH,
    NEEDS_REVIEW,
    MORE_PENDING
}
```

- `EMPTY`: tại thời điểm kiểm tra, không còn operation PENDING để gửi.
- `RETRY_LATER`: mạng hoặc server lỗi tạm thời; giữ outbox và WorkManager retry.
- `WAITING_FOR_AUTH`: chưa có credential đúng account; giữ outbox, lên lịch lại khi login.
- `NEEDS_REVIEW`: có conflict/operation chưa thể gửi; không cho biến mất nội dung.
- `MORE_PENDING`: lượt chạy đã đạt **giới hạn xử lý minh họa** nhưng vẫn còn queue; phải có lượt tiếp theo, không được trả success rồi quên phần còn lại.

### 9.4. Coordinator xử lý một số operation mỗi lượt

Tạo `NotesSyncCoordinator.kt`:

```kotlin
package com.example.notes

import androidx.room.withTransaction
import java.io.IOException
import kotlinx.coroutines.CancellationException

class NotesSyncCoordinator(
    private val database: NotesDatabase,
    private val auth: NotesAuth,
    private val api: NotesServerApi
) {
    private val dao = database.notesDao()

    suspend fun drain(
        accountId: String,
        maxOperations: Int = 50
    ): DrainOutcome {
        require(accountId.isNotBlank())
        require(maxOperations > 0)

        repeat(maxOperations) {
            val next = dao.nextReady(accountId)

            if (next == null) {
                return if (dao.countPending(accountId) > 0) {
                    // Một operation trước đang CONFLICT nên những
                    // edit sau của cùng note chưa thể đi tiếp.
                    DrainOutcome.NEEDS_REVIEW
                } else {
                    DrainOutcome.EMPTY
                }
            }

            // Token phải thuộc account đang xử lý, không lấy
            // token của một account khác vì app vừa đổi user.
            val bearer = auth.bearerTokenFor(accountId)
                ?: return DrainOutcome.WAITING_FOR_AUTH

            val outcome = try {
                api.send(next, bearer)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (io: IOException) {
                return DrainOutcome.RETRY_LATER
            }

            when (outcome) {
                is SendOutcome.Accepted -> {
                    database.withTransaction {
                        val changed = dao.markAcknowledged(
                            accountId = accountId,
                            operationId = next.operationId
                        )

                        if (changed == 1) {
                            val note = dao.findNote(
                                accountId, next.noteId
                            )

                            if (note != null) {
                                val remaining = dao.countUnresolved(
                                    accountId, next.noteId
                                )
                                val noNewerEdit =
                                    note.localRevision ==
                                        next.localRevision

                                val state = when {
                                    note.syncState == "CONFLICT" ->
                                        "CONFLICT"
                                    noNewerEdit && remaining == 0 ->
                                        "SYNCED"
                                    else -> "PENDING"
                                }

                                check(
                                    dao.updateNote(
                                        note.copy(
                                            // Không ghi đè title/body của
                                            // một edit mới hơn khi ACK cũ đến.
                                            syncState = state,
                                            serverEtag =
                                                outcome.serverEtag
                                                    ?: note.serverEtag
                                        )
                                    ) == 1
                                )
                            }
                        }
                    }
                }

                SendOutcome.RetryLater ->
                    return DrainOutcome.RETRY_LATER

                SendOutcome.AuthRequired ->
                    return DrainOutcome.WAITING_FOR_AUTH

                SendOutcome.Conflict -> {
                    database.withTransaction {
                        val changed = dao.markConflict(
                            accountId, next.operationId
                        )
                        if (changed == 1) {
                            val note = dao.findNote(
                                accountId, next.noteId
                            )
                            if (note != null) {
                                dao.updateNote(
                                    note.copy(syncState = "CONFLICT")
                                )
                            }
                        }
                    }
                    return DrainOutcome.NEEDS_REVIEW
                }
            }
        }

        // Số operation có thể nhiều hơn maxOperations;
        // đừng kết luận queue đã được drain hết.
        return DrainOutcome.MORE_PENDING
    }
}
```

**Chú thích để dùng đúng:**
1. Coordinator **chọn queue theo account** và chỉ gửi operation có dependency theo note được giải quyết.
2. Không bọc `api.send` trong Room transaction. Mạng phải nằm **ngoài** transaction.
3. Khi API đã ACK, cập nhật outbox và trạng thái note trong **một transaction**.
4. ACK cho R1 không chép `payloadJson` của R1 lên note nếu người dùng đã chỉnh tiếp thành R2; `localRevision` bảo vệ bản mới.
5. `IOException` khiến Worker retry; `CancellationException` được ném lại để WorkManager có thể dừng coroutine đúng cách.
6. Code ví dụ chưa có `IN_FLIGHT`/lease hoặc distributed lock; nếu sản phẩm có **nhiều con đường gửi** (manual sync, periodic worker tự gửi, multi-process), cần một cơ chế claim trong Room/backend trước HTTP để không cùng gửi một operation.
7. `serverEtag` trong ACK là ETag của phiên bản server đã commit. Operation sau R1 có thể đang giữ `baseEtag` cũ; **không tự sửa request đã dispatch**. Đối với operation chưa từng dispatch, chuẩn bị precondition theo contract sau ACK của operation trước, hoặc chuyển conflict/rebase có xác nhận; không coi một Worker xử lý nhiều operation là bằng chứng conflict đã được giải.
8. `countPending` không tính operation CONFLICT; khi queue còn thao tác bị chặn bởi conflict, điều kiện `nextReady == null` có thể trả NEEDS_REVIEW. UI/Repository vẫn phải hiển thị tất cả operation chưa được giải quyết, không chỉ số PENDING.
9. Nhánh `changed == 0` cần logging/đối chiếu state trong ứng dụng thật: có thể operation đã được ACK bởi con đường khác. Không tự xóa dữ liệu hoặc coi một worker cũ là owner duy nhất chỉ nhờ WorkManager.

### 9.5. Application cung cấp dependency cho Worker

Một `CoroutineWorker` cần có cách nhận `NotesSyncCoordinator` từ dependency container. Có hai hướng:
- Dùng **Hilt**: `@HiltWorker` + `@AssistedInject` + cấu hình `HiltWorkerFactory` trong `Configuration.Provider`.
- Dùng **Application-level container**: `Application` triển khai interface dưới đây, Worker đọc từ `applicationContext`.

Ví dụ về hợp đồng dependency (không buộc dự án dùng Hilt):

```kotlin
package com.example.notes

interface NotesSyncDependencies {
    val notesSyncCoordinator: NotesSyncCoordinator
}
```

`Application` thật của bạn phải triển khai `NotesSyncDependencies` và cung cấp coordinator bằng Room singleton + authenticated API + auth store. **Không tạo một database mới trong mỗi lần `doWork()`**, cũng không đăng ký hai đường WorkManager initialization khác nhau.

### 9.6. CoroutineWorker

Tạo `NotesSyncWorker.kt`:

```kotlin
package com.example.notes

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            NotesSyncScheduler.KEY_ACCOUNT_ID
        ) ?: return Result.failure()

        val dependencies =
            applicationContext as? NotesSyncDependencies
                ?: return Result.failure()

        return when (
            dependencies.notesSyncCoordinator.drain(
                accountId = accountId,
                maxOperations = 50
            )
        ) {
            DrainOutcome.EMPTY -> Result.success()

            DrainOutcome.RETRY_LATER -> Result.retry()

            // Trong ví dụ, còn việc sau giới hạn 50 operation.
            // Dùng retry/backoff để chắc chắn có lượt xử lý tiếp.
            // Với backlog lớn cần thiết kế re-enqueue hiệu quả hơn.
            DrainOutcome.MORE_PENDING -> Result.retry()

            // Không retry loop lỗi auth/conflict mãi không tiến triển.
            // Outbox vẫn còn, cần trigger mới sau login/resolve.
            DrainOutcome.WAITING_FOR_AUTH,
            DrainOutcome.NEEDS_REVIEW -> Result.success()
        }
    }
}
```

**`Result.success()` ở đây nói về WorkManager run**, không đồng nghĩa toàn bộ notes đã đồng bộ:
- `WAITING_FOR_AUTH`: Worker chủ động kết thúc để chờ người dùng đăng nhập lại.
- `NEEDS_REVIEW`: Operation xung đột vẫn ở Room; cần giải quyết theo UI/Repository.
- `MORE_PENDING`: Worker trả `retry()` để không “quên” queue, dù đây **không phải lỗi mạng**. Trong ứng dụng nhiều nghìn operations, chính sách dùng backoff cho việc còn backlog có thể gây chậm; có thể thiết kế bounded batches và một cơ chế wake-up nối đuôi đáng tin thay vì dùng retry cho mọi batch.

**Giới hạn WorkManager:** Worker thông thường có giới hạn thời gian chạy và có thể bị dừng khi constraint không còn thỏa. Vì vậy coordinator xử lý batch có giới hạn, không chạy vòng vô hạn hoặc cố làm việc khi coroutine đã bị cancel. Công việc rất dài cần chiến lược foreground/long-running worker thích hợp theo Android version và chính sách platform.

## 10. Cửa sổ race của KEEP ở cuối Worker

Đây là nhược điểm quan trọng nhất của `KEEP` khi dùng cho **một lần chạy chỉ quét queue**.

### 10.1. Timeline bỏ sót wake-up

```text
T0  Work A#1 RUNNING, gửi R1
T1  Worker truy vấn note_sync_ops: KHÔNG còn pending
T2  Người dùng lưu R2 vào Room, commit thành công
T3  Repository gọi enqueueUniqueWork("notes-sync:A", KEEP, Work A#2)
T4  Work A#1 vẫn RUNNING -> KEEP bỏ Work A#2
T5  Work A#1 trả Result.success()
T6  Không còn work ENQUEUED/RUNNING cho A, nhưng Room vẫn có R2
```

**Kết quả:** R2 **không bị mất dữ liệu** vì nằm trong Room outbox, nhưng **có thể chưa được gửi** cho đến khi có trigger khác.

WorkManager **không tự biết** Room có thêm R2. Tên unique chỉ quản lý work scheduling, không tạo trigger từ database.

### 10.2. Worker quét queue trong vòng lặp có đủ không?

Nếu Worker quét liên tục cho đến khi queue rỗng, nó giảm rất nhiều trường hợp bị bỏ sót: các operation đến trong lúc Worker còn đang xử lý sẽ được nhặt lên ở lượt `nextReady` tiếp theo.

Nhưng luôn có thể có một khoảng cực ngắn **sau lần kiểm tra rỗng cuối cùng và trước khi WorkManager đánh dấu worker hoàn tất**. Vì vậy drain loop là một cải thiện quan trọng, **không phải bằng chứng toán học rằng trigger không thể mất**.

### 10.3. Ba mức bảo đảm cần phân biệt

| Thiết kế | Lợi ích | Còn thiếu |
| --- | --- | --- |
| `KEEP` + Worker xử lý 1 operation | Gộp enqueue trùng | Operation mới có thể bị bỏ sót đến khi có trigger |
| `KEEP` + Worker drain đến hết queue | Gộp enqueue và xử lý nhiều thao tác một lượt | Race cuối Worker / crash giữa commit và enqueue |
| `KEEP` + drain + **recovery triggers** | Có cơ chế tự phát hiện pending còn lại | Độ trễ recovery tùy trigger/constraints; không hứa ngay lập tức |
| `APPEND_OR_REPLACE` mỗi trigger | Có request theo sau khi chain còn active | Có thể xếp rất nhiều WorkRequests lặp lại |
| Durable outbox + server idempotency | Không mất ý định local qua crash/retry | Vẫn phải có scheduling, auth và conflict resolution |

### 10.4. Recovery sau app restart và khi đăng nhập

Sau khi app mở lại hoặc user đăng nhập A, có thể làm:

```kotlin
suspend fun recoverPendingNotesSync(
    accountId: String,
    dao: NotesDao,
    scheduler: NotesSyncScheduler
) {
    if (dao.countPending(accountId) > 0) {
        scheduler.requestSync(accountId)
    }
}
```

Gọi hàm này từ application/session coordinator (không từ thân composable mỗi lần recompose), sau khi database đã sẵn sàng và identity được xác định.

Đây là **một recovery trigger** hữu ích, nhưng không đảm bảo xử lý khi người dùng **không mở app trở lại** trong thời gian dài. Đối với mục tiêu đó, cần trigger nền bền vững như periodic reconciliation, push signal (không phải nguồn dữ liệu duy nhất) hoặc một protocol scheduling khác đã được kiểm thử.

### 10.5. Reconcile khi app về foreground

Ở những ứng dụng có UI hoạt động thường xuyên, có thể quét pending outbox khi app trở lại foreground rồi gọi `requestSync`.

**Đừng** đăng ký một observer lifecycle mới từ mỗi recomposition; đặt observer theo vòng đời application/session hợp lý, release khi không còn dùng, và không gửi data cross-account khi user đã logout. Nếu dùng `ProcessLifecycleOwner`, cần debounce những sự kiện liên tiếp và xử lý account session thay đổi.

### 10.6. Vì sao periodic wake-up là lớp phục hồi?

Một **periodic wake worker** có thể kiểm tra Room còn pending không; nếu có, nó gọi **cùng scheduler KEEP**. Như vậy một trigger bị bỏ ở T3 sẽ được thử lại trong một thời điểm khác. Đây là cách **eventual recovery**, không bảo đảm latency tuyệt đối.

Nếu bạn cần cam kết “mọi operation mới phải có một lượt Worker sau khi Worker hiện tại hoàn thành”, có thể xem xét `APPEND_OR_REPLACE` hoặc một **protocol coalescing/wake token** bền vững hơn, nhưng phải chấp nhận chi phí chain hoặc xây cơ chế giao nhận trigger có kiểm thử race. Không thể tuyên bố một câu `enqueueUniqueWork(KEEP)` tự cung cấp cả dedup nghiêm ngặt lẫn zero-lost-wakeup guarantee.

## 11. APPEND_OR_REPLACE và yêu cầu “luôn có lượt chạy tiếp”

### 11.1. Timeline tương tự với APPEND_OR_REPLACE

```text
T0 Work A#1 đang RUNNING
T1 Người dùng lưu R2 vào outbox
T2 enqueueUniqueWork("notes-sync:A", APPEND_OR_REPLACE, Work A#2)
T3 Work A#2 trở thành descendant của chain đang RUNNING
T4 Work A#1 SUCCESS
T5 Work A#2 được chạy khi constraints thỏa, đọc R2
```

Ưu điểm: nếu T2 xảy ra **trước khi Work A#1 hoàn tất**, request mới không bị KEEP bỏ qua; nó có lượt chạy được nối sau.

### 11.2. Giá phải trả khi nhiều sự kiện cùng lúc

```text
Work A#1 đang RUNNING
+ 100 lần save
    -> Work A#2 -> Work A#3 -> ... -> Work A#101
```

Nhiều node chỉ đọc queue rỗng sau khi work đầu đã xử lý hết operations. Nếu requirement là **“tránh xếp nhiều chuỗi đồng bộ trùng”**, dùng APPEND_OR_REPLACE cho **mỗi lần save** có thể đi ngược mục tiêu giảm tải work scheduling.

### 11.3. Có thể gộp trigger trước khi append không?

Có thể coalesce ở tầng app, chẳng hạn chỉ enqueue thêm **một tail marker** cho một đợt thay đổi khi chain đang chạy. Nhưng lưu ý:
- `MutableStateFlow`, `Channel.CONFLATED` hoặc một cờ Boolean trong RAM **không bền** qua process death;
- một cờ “đã enqueue tail” trong Room cũng phải được quản lý theo transaction/state WorkManager để không mất wake-up khi enqueue thất bại;
- chỉ một process-mutex không đủ nếu còn WorkManager multi-process hoặc code path khác enqueue;
- phải kiểm thử các điểm crash **trước và sau** ghi cờ, sau enqueue và sau worker completion.

Trong bài này, ví dụ chính dùng **KEEP + durable outbox + recovery** vì đơn giản, dễ bảo trì và phù hợp mức bảo đảm “eventually sync” thường gặp. Nếu product cần độ trễ chặt chẽ hơn, quyết định policy/queueing phải đến từ **SLA đồng bộ**, không chỉ từ tên enum.

## 12. Periodic reconciliation không thay OneTimeWork

### 12.1. Khác nhau giữa periodic và one-time

- `enqueueUniqueWork` nhận `OneTimeWorkRequest` và `ExistingWorkPolicy`.
- `enqueueUniquePeriodicWork` nhận `PeriodicWorkRequest` và `ExistingPeriodicWorkPolicy`.
- Không truyền `APPEND` hay `APPEND_OR_REPLACE` cho periodic: enum đó thuộc **one-time policy**.
- Periodic work có **chu kỳ tối thiểu 15 phút** trong WorkManager; nó không bảo đảm chạy đúng thời điểm lặp, vì còn constraints/Doze/system scheduling.
- Với WorkManager hiện hành, `ExistingPeriodicWorkPolicy.UPDATE` có thể cập nhật đặc tả periodic work mà không cancel run đang chạy; `KEEP` phù hợp khi đặc tả đã ổn định.

### 12.2. Scheduler periodic chỉ đánh thức, không gửi HTTP trực tiếp

Thiết kế tránh hai bộ worker cùng gửi operation song song:

```text
One-time NotesSyncWorker  --------\
                                  \--> cùng tên notes-sync:A (KEEP)
Periodic SyncWakeWorker  ----------/    chỉ enqueue one-time nếu còn pending
             |
             +-- KHÔNG tự HTTP PATCH/DELETE
```

`SyncWakeWorker` chỉ quét pending rồi gọi `requestSync(accountId)`. Nếu periodic worker cũng trực tiếp drain cùng queue, **unique name khác** giữa periodic và one-time không ngăn hai worker cạnh tranh HTTP; phải thêm lease/mutex/DB claim nếu chọn thiết kế đó.

### 12.3. PeriodicWorkRequest theo tài khoản

```kotlin
package com.example.notes

import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

fun schedulePeriodicRecovery(
    workManager: WorkManager,
    accountId: String
) {
    val request =
        PeriodicWorkRequestBuilder<NotesSyncWakeWorker>(
            15,
            TimeUnit.MINUTES
        )
            .setInputData(
                workDataOf(
                    NotesSyncScheduler.KEY_ACCOUNT_ID to accountId
                )
            )
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .addTag("notes-recovery")
            .build()

    workManager.enqueueUniquePeriodicWork(
        "notes-sync-recovery:$accountId",
        ExistingPeriodicWorkPolicy.KEEP,
        request
    )
}
```

**Cảnh báo tài nguyên:** Ví dụ chọn periodic worker cho mỗi account để minh họa scope. Nếu một thiết bị có nhiều account cũ, việc tạo một periodic work **cho từng account lịch sử** có thể không hợp lý. Một sản phẩm có thể chỉ giữ một global recovery worker rồi kiểm tra những account có session hợp lệ theo quyền, hoặc chỉ kích hoạt periodic cho tài khoản đang hoạt động.

### 12.4. Wake Worker

```kotlin
package com.example.notes

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface NotesRecoveryDependencies : NotesSyncDependencies {
    val notesDao: NotesDao
    val notesSyncScheduler: NotesSyncScheduler
}

class NotesSyncWakeWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val accountId = inputData.getString(
            NotesSyncScheduler.KEY_ACCOUNT_ID
        ) ?: return Result.failure()

        val dependencies =
            applicationContext as? NotesRecoveryDependencies
                ?: return Result.failure()

        return if (dependencies.notesDao.countPending(accountId) > 0) {
            dependencies.notesSyncScheduler.requestSync(accountId)
            Result.success()
        } else {
            Result.success()
        }
    }
}
```

Trong integration thực tế, cần kiểm tra **account session hợp lệ** trước khi cố enqueue hoặc bảo đảm Worker sync xử lý `WAITING_FOR_AUTH` đúng cách. Periodic wake-up chỉ là **tín hiệu phục hồi**; không tự giải quyết logout hay 412 conflict.

### 12.5. Periodic có chạy ngay sau người dùng bấm Lưu?

Không nên kỳ vọng như vậy. Bản lưu được xử lý theo một-time request ngay sau Room commit; periodic là **lưới an toàn bổ sung**. Hệ thống có thể hoãn periodic vì Doze, quota, constraints hoặc chính sách platform. Không ghi UX “sẽ đồng bộ chính xác sau 15 phút” chỉ vì `PeriodicWorkRequestBuilder(15, MINUTES)`.

## 13. Quản lý nhiều tài khoản và tên unique work

### 13.1. Tại sao tên “notes-sync” chung có thể sai?

```text
User A offline -> pending R1, enqueue "notes-sync" (KEEP)
User đổi sang B -> pending R2, enqueue "notes-sync" (KEEP)
Worker của A đang ENQUEUED -> request của B bị bỏ qua
```

Nếu Worker A chỉ rút queue A, B có thể phải chờ recovery trigger. Trái lại, nếu Worker A được sửa để rút **mọi account**, nó có thể thiếu token đúng cho B hoặc vô tình gửi lẫn dữ liệu.

**Giải pháp minh họa:** `notes-sync:A` và `notes-sync:B` độc lập, mỗi worker chọn queue theo owner. Tuy nhiên app phải kiểm soát authentication: unique name không có tác dụng phân quyền backend.

### 13.2. Account name, privacy và session key

`"notes-sync:$accountId"` dễ đọc nhưng WorkManager lưu tên trong cơ sở dữ liệu nội bộ. Với accountId nhạy cảm (email/số điện thoại/ID cá nhân), nên dùng một **opaque account slot** ổn định được map cục bộ, chẳng hạn một random UUID không mang PII.

- Không hash email rồi cho rằng đã ẩn danh hoàn toàn; hash của chuỗi dễ đoán có thể bị dò.
- Không dùng token/secret trong work name/tag/inputData.
- Nếu account bị xóa hoàn toàn theo chính sách, dọn mapping và xử lý work/outbox liên quan đúng quy trình, không mặc định xóa mọi pending operation chưa gửi.
- Khi auth token xoay, **unique work name không cần đổi**; token là credential ngắn hạn, không phải danh tính queue.

### 13.3. Cancel khi logout có đủ không?

`workManager.cancelUniqueWork("notes-sync:A")` **hủy công việc theo tên**, không tự xóa hàng Room outbox. Sau logout, product cần quyết định:
- giữ R1 pending trong storage an toàn và tiếp tục khi A đăng nhập lại;
- yêu cầu người dùng đồng bộ trước logout;
- xóa local data theo chính sách đã công bố, bao gồm cảnh báo dữ liệu chưa đồng bộ.

Không để kết quả `CANCELLED` đồng nghĩa “R1 đã hoàn tất”; và không dùng cancellation để rollback một HTTP request server có thể đã commit.

### 13.4. Tính độc nhất chỉ trong phạm vi WorkManager database/cài đặt

WorkManager unique names quản lý các work **được enqueue vào WorkManager của ứng dụng**. Chúng không làm:
- hai điện thoại khác nhau dùng chung một mutex;
- server nhìn thấy một HTTP request duy nhất;
- một tiến trình khác ngoài cùng lịch WorkManager chịu khóa của bạn;
- Room tự chặn đường gọi API trực tiếp từ ViewModel;
- một worker định kỳ tên khác không chạy song song với one-time Worker.

Nếu app có nhiều process, nhiều account hoặc nhiều cơ chế sync, cần kiểm tra cấu hình WorkManager multiprocess, ownership của DB, transaction/lease và concurrency tại backend.

## 14. Quan sát WorkInfo: đừng đếm toàn bộ lịch sử như active jobs

### 14.1. Quan sát bằng unique name

```kotlin
val name = NotesSyncScheduler.uniqueName("A")

val liveData = WorkManager.getInstance(context)
    .getWorkInfosForUniqueWorkLiveData(name)
```

Từ `List<WorkInfo>` có thể đọc:
- `id`: UUID của từng WorkRequest;
- `state`: `ENQUEUED`, `RUNNING`, `BLOCKED`, `SUCCEEDED`, `FAILED`, `CANCELLED`;
- `runAttemptCount`: số lần run attempt theo WorkManager;
- `tags` và progress/output nếu Worker ghi.

Một số record terminal có thể còn trong lịch sử WorkManager cho tới khi được prune; vì thế không khẳng định “có 3 WorkInfo tức là 3 worker cùng chạy”.

### 14.2. Chỉ đếm trạng thái chưa kết thúc

```kotlin
import androidx.work.WorkInfo

fun countActiveOrPendingWork(infos: List<WorkInfo>): Int =
    infos.count { !it.state.isFinished }
```

Với `KEEP`, trong một kịch bản chỉ có một chain **một node** cho account A và chưa hoàn tất, kỳ vọng số active/pending là **1**. Với một chain chứa nhiều node (APPEND), có thể có nhiều WorkInfo chưa terminal cùng name dù các nodes phụ thuộc nhau và không chạy đồng thời.

### 14.3. RUNNING không chứng minh đang gửi HTTP

Một Worker có thể:
- bắt đầu nhưng chờ đọc database;
- gặp no pending và sắp success;
- tạm thời kiểm tra auth;
- làm việc CPU local;
- đang gửi HTTP;
- bị stop do constraints thay đổi.

Để phản ánh trạng thái nghiệp vụ, quan sát **Room operation state** và server ACK, không chỉ WorkInfo. Một Worker báo SUCCEEDED sau nhánh WAITING_FOR_AUTH vẫn có thể còn R1 pending.

### 14.4. Metrics nên ghi nhận

Trong debug/integration test, có thể theo dõi **metadata không nhạy cảm**:
- số lần gọi `requestSync` và số lần WorkManager thực sự tạo request;
- số WorkInfo unfinished theo unique name;
- độ dài outbox PENDING/CONFLICT theo account;
- số operations được ACK mỗi worker run;
- số retry, delay/backoff, lần Worker bị stop;
- thời gian từ Room commit đến ACK server;
- số event bị kẹt sau khi Worker kết thúc;
- độ dài chuỗi khi dùng APPEND/APPEND_OR_REPLACE.

Không log body ghi chú, bearer token, payload nhạy cảm hoặc account ID thực vào telemetry không cần thiết. Dữ liệu nội bộ cần tách theo quyền truy cập.

### 14.5. Việc cancel/reset phải có lý do

```kotlin
val workManager = WorkManager.getInstance(context)
workManager.cancelUniqueWork(
    NotesSyncScheduler.uniqueName("A")
)
```

Đoạn này là **thao tác quản trị công việc**, không phải bước bắt buộc trước mỗi lần sync. Không “cancel rồi enqueue lại” cho mọi lần lưu — đó thực chất gần giống `REPLACE`, làm mất lợi ích KEEP và có thể gây retry trùng. Dùng cancellation khi logout/đổi phạm vi/sửa lỗi theo chính sách xác định.

## 15. Lỗi HTTP, retry và “exactly once”

### 15.1. WorkManager không bảo đảm một HTTP side effect duy nhất

`enqueueUniqueWork(KEEP)` giúp hạn chế **số lịch work**; Worker có thể:
- chạy rồi bị stop vì mất mạng;
- retry do `Result.retry()`;
- process bị kill sau khi server đã commit nhưng trước khi client nhận ACK;
- tiếp tục sau reboot nếu constraints cho phép.

Do đó **R1 có thể được gửi lại nhiều lần**. Backend cần một **idempotency key** ổn định (ví dụ operationId R1) hoặc một mutation có ngữ nghĩa lặp lại an toàn.

### 15.2. Một HTTP contract minh họa

```http
PATCH /v1/notes/N01 HTTP/1.1
Authorization: Bearer <token-cua-A>
If-Match: "s10"
Idempotency-Key: R1
Content-Type: application/json

{"title":"Ôn Room","body":"Học transaction"}
```

- Server phải kiểm tra token thuộc account A và user được phép sửa note N01 trong namespace A.
- `If-Match` bảo vệ khỏi sửa đè một version server đã thay đổi.
- `Idempotency-Key` không phải một header có semantics đồng nhất ở mọi backend; server phải định nghĩa cách scope key, thời gian giữ fingerprint và kết quả retry.
- Retry cùng R1 phải gửi **cùng request fingerprint** theo hợp đồng, không thay body/key vô điều kiện.
- Nếu server đã commit R1 nhưng ACK mất, lần gửi R1 kế tiếp phải được server trả kết quả tương đương hoặc nhận biết operation đã xử lý, không tạo tác động thứ hai ngoài ý muốn.

### 15.3. Bảng xử lý lỗi

| Kết quả HTTP hoặc tình huống | Worker / Coordinator | Outbox |
| --- | --- | --- |
| 200/204 xác nhận commit | Room transaction ACK đúng R1 | ACKED/loại theo retention |
| 202 chỉ mới được chấp nhận | Chờ kết quả cuối theo contract | Chưa coi ACK |
| 401 | Dừng gửi, chờ login/refresh token đúng account | Giữ pending |
| 403 | Không retry vô hạn; báo thiếu quyền | Giữ dữ liệu để xử lý |
| 409/412 | Đánh conflict, không tự ghi đè local | CONFLICT |
| 429 | Retry theo Retry-After/backoff | PENDING |
| 500/502/503 | Retry có backoff và giới hạn hợp lý | PENDING |
| IOException/timeout | Retry cùng operation ID | PENDING |
| Payload 400 không hợp lệ | Needs-review/dead-letter theo contract | Không xóa âm thầm |
| Auth account B thay cho A | Không gửi request | Giữ operation A |
| Worker bị cancel sau khi HTTP đã tới server | Không giả định server rollback | Retry/đối chiếu cùng R1 |

**Chú ý kỹ thuật:** Backoff của WorkManager là **thời gian tối thiểu/ước lượng**, không phải đồng hồ chính xác; với 429 có `Retry-After` cần thiết kế cơ chế delay tôn trọng server mà không tạo busy-loop. Không nuốt `CancellationException` trong Worker chỉ để “bảo đảm gửi xong”: hệ thống đã yêu cầu dừng thì code phải hợp tác và để WorkManager khôi phục theo semantics của nó.

## 16. Kiểm thử unique work và Room outbox

Kiểm thử tốt nên tách **lập lịch WorkManager** khỏi **xử lý dữ liệu nghiệp vụ**:

- Kiểm thử scheduling: gọi enqueue nhiều lần, đếm unfinished WorkInfo, xác minh `KEEP` gộp và `APPEND_OR_REPLACE` tạo thêm node.
- Kiểm thử Room: hai lần lưu tạo đủ hai operation, nội dung và outbox cùng bền vững, đúng tài khoản/thứ tự.
- Kiểm thử coordinator: fake API trả ACK, timeout, 412, 401, kiểm tra queue và state.
- Kiểm thử integration: Worker bị stop/restart, trigger đến gần lúc worker hoàn thành, recovery phát hiện queue còn pending.

Không chỉ assert UI hiển thị spinner; điều quan trọng là **số work requests**, **số operation còn pending** và **số tác động thật trên server**.

### 16.1. Test WorkManager: KEEP không tạo 10 unfinished requests

Test dưới đây kiểm tra scheduling bằng WorkManager test infrastructure. Nó **cố ý đặt initialDelay dài** để work còn ENQUEUED và policy KEEP được đánh giá trong cùng một khoảng unfinished chain; không cần thực thi HTTP thật.

File `src/androidTest/java/com/example/notes/UniqueSyncWorkTest.kt`:

```kotlin
package com.example.notes

import android.content.Context
import android.util.Log
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequest
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class UniqueSyncWorkTest {
    private lateinit var workManager: WorkManager

    @Before
    fun setup() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val configuration = Configuration.Builder()
            .setMinimumLoggingLevel(Log.DEBUG)
            .setExecutor(SynchronousExecutor())
            .build()

        WorkManagerTestInitHelper.initializeTestWorkManager(
            context, configuration
        )
        workManager = WorkManager.getInstance(context)
    }

    private fun deferredRequest(): OneTimeWorkRequest =
        OneTimeWorkRequestBuilder<NotesSyncWorker>()
            .setInitialDelay(1L, TimeUnit.DAYS)
            .build()

    private fun unfinished(name: String): List<WorkInfo> =
        workManager.getWorkInfosForUniqueWork(name)
            .get()
            .filter { !it.state.isFinished }

    @Test
    fun keepCoalescesSameNameButNotDifferentAccounts() {
        val nameA = "test-notes-sync:A"
        val firstA = deferredRequest()

        workManager.enqueueUniqueWork(
            nameA,
            ExistingWorkPolicy.KEEP,
            firstA
        ).result.get()

        repeat(9) {
            workManager.enqueueUniqueWork(
                nameA,
                ExistingWorkPolicy.KEEP,
                deferredRequest()
            ).result.get()
        }

        val activeA = unfinished(nameA)
        assertEquals(1, activeA.size)
        assertEquals(firstA.id, activeA.single().id)

        // Tên của B độc lập với tên của A.
        val nameB = "test-notes-sync:B"
        workManager.enqueueUniqueWork(
            nameB,
            ExistingWorkPolicy.KEEP,
            deferredRequest()
        ).result.get()

        assertEquals(1, unfinished(nameA).size)
        assertEquals(1, unfinished(nameB).size)
    }

    @Test
    fun appendOrReplaceAddsAnotherWorkNode() {
        val name = "test-notes-chain:A"
        workManager.enqueueUniqueWork(
            name,
            ExistingWorkPolicy.KEEP,
            deferredRequest()
        ).result.get()

        workManager.enqueueUniqueWork(
            name,
            ExistingWorkPolicy.APPEND_OR_REPLACE,
            deferredRequest()
        ).result.get()

        val activeNodes = unfinished(name)

        // Một unique chain có thể có nhiều work nodes.
        assertEquals(2, activeNodes.size)
        assertTrue(
            activeNodes.any {
                it.state == WorkInfo.State.BLOCKED
            }
        )
    }
}
```

**Điều kiện chạy test:**
- Cần `work-testing` và các AndroidX Test dependencies; WorkManager phải dùng **test initialization**, không khởi tạo thêm một production WorkManager từ một provider khác trong cùng test process.
- Dùng tên test unique riêng để các ca không tác động tới work thật. Trong một test suite lớn, cần cấu hình isolation/cleanup của WorkManager database và lưu ý singleton giữa các test; không mặc định rằng mỗi `@Before` luôn xóa toàn bộ lịch sử WorkManager.
- `initialDelay=1 DAY` chỉ phục vụ **giữ work unfinished khi assert**, không phải chiến lược đồng bộ production. Khi cần kiểm thử việc Worker thực sự chạy, dùng `TestDriver` để đánh dấu delay/constraints đã thỏa theo tài liệu.
- Hai WorkRequest trong test APPEND_OR_REPLACE thuộc **cùng chain** và node sau thường ở `BLOCKED` cho tới khi node trước hoàn thành. Bài test mô tả hành vi thực của dependency, không chỉ đếm số lần gọi API enqueue.

### 16.2. Test Room: gộp scheduler không làm mất operation R2

Test Room tách biệt với WorkManager bằng `SyncTrigger` fake; số lần gọi trigger có thể nhiều, nhưng outbox phải giữ **mọi thao tác**. File `src/androidTest/java/com/example/notes/OutboxRepositoryTest.kt`:

```kotlin
package com.example.notes

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith

private class RecordingSyncTrigger : SyncTrigger {
    val accounts = mutableListOf<String>()

    override fun requestSync(accountId: String) {
        accounts.add(accountId)
    }
}

@RunWith(AndroidJUnit4::class)
class OutboxRepositoryTest {
    private lateinit var db: NotesDatabase
    private lateinit var dao: NotesDao

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context,
            NotesDatabase::class.java
        ).build()
        dao = db.notesDao()
    }

    @After
    fun tearDown() {
        db.close()
    }

    @Test
    fun twoEditsCreateTwoOperationsButUseOneQueue() = runTest {
        dao.insertNote(
            NoteEntity(
                accountId = "A",
                noteId = "N01",
                title = "Ôn Kotlin",
                body = "Bản gốc",
                localRevision = 0L,
                serverEtag = "\"s10\"",
                syncState = "SYNCED",
                updatedAtEpochMs = 100L
            )
        )

        val trigger = RecordingSyncTrigger()
        val ids = mutableListOf("R1", "R2")
        val repository = NotesRepository(
            database = db,
            scheduler = trigger,
            clock = { 200L },
            operationIdFactory = { ids.removeAt(0) }
        )

        repository.editNote(
            accountId = "A",
            noteId = "N01",
            expectedLocalRevision = 0L,
            title = "Ôn Kotlin",
            body = "Bản sửa 1"
        )
        repository.editNote(
            accountId = "A",
            noteId = "N01",
            expectedLocalRevision = 1L,
            title = "Ôn Kotlin",
            body = "Bản sửa 2"
        )

        val current = dao.findNote("A", "N01")
        assertNotNull(current)
        assertEquals("Bản sửa 2", current?.body)
        assertEquals(2L, current?.localRevision)
        assertEquals("PENDING", current?.syncState)

        // Cả hai ý định nghiệp vụ đều được lưu bền vững.
        assertEquals(2, dao.countPending("A"))
        assertEquals(0, dao.countPending("B"))

        // Scheduler được đánh thức hai lần; KEEP ở lớp WorkManager
        // quyết định không tạo thêm work unfinished.
        assertEquals(listOf("A", "A"), trigger.accounts)

        // R2 chưa được gửi trước khi R1 được ACK.
        val ready = dao.nextReady("A")
        assertEquals("R1", ready?.operationId)

        // Giả lập server đã ACK R1, không xóa R2.
        assertEquals(
            1,
            dao.markAcknowledged("A", "R1")
        )
        assertEquals("R2", dao.nextReady("A")?.operationId)
        assertEquals(1, dao.countPending("A"))
        assertNull(dao.nextReady("B"))
    }
}
```

**Điều test thực sự chứng minh:** Hai edit tạo R1/R2 dù scheduler được gọi lặp; query theo account và điều kiện thứ tự đảm bảo R2 không được chọn trước ACK R1.

**Điều test chưa chứng minh:** WorkManager đã áp dụng KEEP (test `16.1` kiểm tra), backend đã ACK đúng (cần integration/contract test), hoặc transaction rollback khi DB lỗi. Không nói “test Room pass nên không thể có duplicate HTTP”.

### 16.3. Test transaction rollback khi enqueue không chạy

Có hai thời điểm crash cần tách:

1. **Crash trước Room transaction commit:** UPDATE note và INSERT operation phải cùng rollback.
2. **Crash sau Room commit nhưng trước scheduler.requestSync:** Operation đã nằm trong DB; recovery từ startup/periodic phải phát hiện và enqueue.

Để kiểm tra case 1, khiến `insertOperation` ném lỗi constraint trùng operation ID, xác nhận body/localRevision của note không đổi. Để kiểm tra case 2, dùng **database trên file** và một test hook dừng trước gọi scheduler: sau reopen, `countPending(accountId) > 0` và `recoverPendingNotesSync` có thể gọi scheduler.

**Không** dùng `Room.inMemoryDatabaseBuilder` để kết luận outbox sống qua process death; in-memory database biến mất khi đóng.

### 16.4. Test constraints và retry

Dùng `WorkManagerTestInitHelper.getTestDriver(context)` để:
- điều khiển lúc `NetworkType.CONNECTED` trở thành thỏa;
- điều khiển `initialDelay`;
- xác nhận khi Worker trả `Result.retry()`, work được lập lịch theo backoff;
- xác nhận `KEEP` khi có work đang ENQUEUED/RUNNING không tạo thêm request;
- kiểm tra Result.success của Worker không tự xóa pending khi auth còn thiếu.

Đối với test **logic CoroutineWorker** độc lập khỏi hệ thống scheduling, Android Developers khuyến nghị `TestListenableWorkerBuilder` hoặc WorkerFactory fake; các worker có dependency từ Application nên được cấp test Application/container thích hợp, không gọi API thật.

### 16.5. Test race cuối Worker bằng một kịch bản có barrier

Không dùng `Thread.sleep(1000)`. Dùng `CompletableDeferred` hoặc test hook:

```text
1. Cho Worker A#1 đi tới checkpoint: "nextReady(A) == null".
2. Tạm dừng Worker ở đó (barrier/test hook).
3. Ghi R2 vào Room, commit.
4. Repository gọi enqueueUniqueWork(A, KEEP, A#2).
5. Assert A#2 không được thêm vì A#1 vẫn unfinished.
6. Cho A#1 tiếp tục, trả SUCCESS.
7. Assert Room vẫn có R2 PENDING.
8. Gọi recoverPendingNotesSync(A) hoặc chạy periodic wake.
9. Assert một lượt sync mới được enqueue và có thể gửi R2.
```

Nếu chỉ test Worker đã drain trước khi R2 được ghi hoặc Worker đã thành công từ trước, bạn sẽ không bắt được **cửa sổ race đặc trưng của KEEP**.

### 16.6. Test server idempotency

Trong mock backend:
- Khi nhận R1 lần đầu, server commit một update và giữ fingerprint/idempotency result.
- Client mất connection trước khi nhận response.
- Worker retry **cùng R1**.
- Server trả kết quả đã biết/được phép theo contract, không tăng revision và không tạo audit event mới ngoài dự kiến.
- Room ACK R1 sau khi nhận kết quả tương ứng.
- R2 (nếu có) chỉ được gửi với điều kiện phiên bản hợp lệ.

Kiểm tra **số lần request có thể nhiều hơn 1**, nhưng **số side effects của một operation logic đúng bằng 1** theo backend contract; WorkManager một mình không thể kiểm tra điều này.

## 17. Ma trận kiểm thử và dự báo kết quả

Các ca dưới đây **độc lập trừ khi được đánh dấu là chuỗi**. Không gộp số lượng WorkRequest của ca APPEND vào kết quả của ca KEEP.

| Ca | Điều kiện ban đầu | Hành động | Kết quả cần thấy |
| --- | --- | --- | --- |
| 1 | Chưa có work A | `requestSync(A)` một lần | Một unfinished work A |
| 2 | Work A ENQUEUED | `requestSync(A)` 10 lần với KEEP | Vẫn một unfinished work A |
| 3 | Work A RUNNING | Gọi KEEP thêm một lần | Work cũ giữ nguyên, request mới bỏ qua |
| 4 | Work A SUCCEEDED | Gọi KEEP lại | Có thể tạo một work A mới |
| 5 | Work A ENQUEUED | Gọi APPEND 3 lần | Có các node nối đuôi, **không** coalescing |
| 6 | Work A ENQUEUED | Gọi APPEND_OR_REPLACE 3 lần | Có các node nối đuôi, không bị failed prerequisite chặn |
| 7 | Work A RUNNING | Gọi REPLACE | Work A bị cancel, request mới thay thế; HTTP cũ có thể đã commit |
| 8 | Account A và B có queue riêng | Request A rồi B | Hai tên unique độc lập, không mất scope |
| 9 | R1/R2 cùng note | Worker drain | R2 chỉ đủ điều kiện sau khi R1 ACK/resolve |
| 10 | R1 đã ACK nhưng HTTP response mất | Retry cùng R1 | Backend không tạo side effect mới |
| 11 | R1 412 | Worker trả needs-review | R1 CONFLICT, local body vẫn giữ |
| 12 | Token A hết hạn | Worker không có auth | Outbox giữ pending, đánh thức sau login |
| 13 | Worker gần success | R2 commit + KEEP bị bỏ qua | R2 vẫn trong Room, recovery bắt đầu work khác |
| 14 | App crash ngay sau Room commit | Chưa enqueue work | Startup/periodic recovery tìm R1 |
| 15 | Mạng không còn CONNECTED | Worker đang chờ/đang chạy | Work bị hoãn/dừng theo WorkManager; retry có thể xảy ra |
| 16 | Nút “Đồng bộ” bị bấm nhanh | 20 trigger giống nhau | Work queue không phình tuyến tính với KEEP |
| 17 | App logout A, login B | Còn R1 của A | Không gửi R1 bằng token B |
| 18 | Periodic wake và one-time cùng chạy | Wake chỉ gọi scheduler KEEP | Không có hai đường API gửi trực tiếp |
| 19 | WorkInfo có nhiều SUCCEEDED lịch sử | Gọi query by unique name | Chỉ đếm unfinished, không báo “nhiều sync đang chạy” |
| 20 | Có 200 operations pending | Max 50 mỗi worker run | Lượt tiếp theo được đảm bảo qua retry/protocol, không bỏ 150 operation |
| 21 | Server 429 Retry-After | Worker gọi retry/backoff | Không busy-loop; operation vẫn pending |
| 22 | Local note đã được sửa mới hơn ACK cũ | ACK R1, note ở revision R2 | Không thay body R2, không báo synced sai |

## 18. Lỗi thường gặp khi dùng unique work

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Một lần sửa tạo 5 work requests | Nhiều nơi dùng `enqueue()` hoặc unique name khác nhau | Gom tất cả trigger qua một scheduler |
| Dùng unique work nhưng vẫn có 100 job chờ | Chọn `APPEND`/`APPEND_OR_REPLACE` mỗi lần save | Dùng `KEEP` nếu mục tiêu là coalesce, kèm recovery |
| KEEP bỏ work R2 | Worker chỉ đọc noteId trong inputData của request đầu | Worker phải đọc Room outbox toàn bộ account |
| KEEP có lúc “không sync note cuối” | Trigger rơi vào khoảng cuối Worker | Drain loop + startup/foreground/periodic recovery |
| Work mới cancel work đang gửi | `REPLACE` cho mỗi lần save | Dùng KEEP cho queue sync; dùng REPLACE chỉ khi cancel an toàn |
| APPEND không chạy sau một lần thất bại | FAILED/CANCELLED prerequisite làm node con fail/cancel | Kiểm tra policy và ý nghĩa dependency; xem APPEND_OR_REPLACE |
| WorkInfo lịch sử nhiều, tưởng có duplicate active | Đếm mọi SUCCEEDED/FAILED records | Lọc `!state.isFinished` |
| Nút “Đồng bộ” không tạo request mới | KEEP đang giữ unfinished chain | Đây là hành vi đúng; xem Room outbox và WorkInfo |
| WorkManager success nhưng còn pending | Worker kết thúc vì auth/conflict hay logic bỏ sót | Phân biệt work success vs business ACK, recovery khi điều kiện đổi |
| App offline, WorkManager vẫn ENQUEUED | Network constraint chưa thỏa | Không coi là lỗi; UI hiển thị chờ mạng |
| Có mạng nhưng HTTP vẫn lỗi | CONNECTED không bảo đảm server reachable | Retry IOException/5xx với backoff |
| Work cứ retry vô hạn khi token đã hết hạn | 401 bị coi transient | Chờ login đúng account, không busy-loop |
| Operation gửi hai lần sau restart | Server commit nhưng ACK mất | Same operationId, backend idempotency |
| Worker vừa chạy đã thấy queue rỗng | Enqueue trước Room transaction commit hoặc query sai account | Commit Room trước, enqueue sau; kiểm tra session |
| Sau logout A, Worker dùng token B | Auth lookup không scope theo accountId | Cấp credential theo owner, check trước HTTP |
| Work bị chạy nhiều từ periodic và manual | Hai worker khác unique name cùng gọi API | Periodic chỉ wake one-time hoặc dùng shared DB claim/lease |
| Work trùng vì dùng UUID làm unique name | Tên thay đổi ở mỗi lần enqueue | Tên ổn định theo logical sync scope |
| R2 gửi trước R1 | Chọn pending theo timestamp không kiểm tra per-note ordering | Dùng local revision/dependency gating trong DAO |
| R1 conflict nhưng R2 vẫn được gửi | Không giữ dependency khi R1 CONFLICT | Block R2 cho đến khi R1 resolve |
| ACK R1 làm mất nội dung R2 | Ghi lại snapshot ACK cũ lên note | Kiểm tra localRevision, không ghi đè body mới |
| Worker bị stop nhưng code vẫn gọi HTTP | Bắt Throwable/Exception và nuốt cancellation | Propagate CancellationException, hợp tác stop |
| Tests fail không ổn định | Dùng sleep để chờ async WorkManager | WorkManager TestDriver, fake API, barrier có điều khiển |
| Không thấy WorkManager chạy sau nâng cấp | Chưa khởi tạo WorkManager đúng hoặc mất path | Kiểm tra initialization, constraints, DB migration/work setup |
| Đổi minSdk làm build lỗi | WorkManager 2.12 yêu cầu API 24+ | Chọn version tương thích minSdk mục tiêu |

### 18.1. Quy trình debug nhanh

1. **Xác nhận tên unique** ở mọi điểm enqueue: có cùng tên khi đồng bộ cùng account không?
2. **Xem policy**: `KEEP` hay vô tình `APPEND_OR_REPLACE`?
3. **Đếm unfinished WorkInfo**, không chỉ đếm mọi record lịch sử.
4. **Đọc Room outbox**: có operation PENDING/CONFLICT không, accountId đúng không?
5. **Xem Worker code**: đọc queue từ Room hay chỉ xử lý inputData của request đầu?
6. **Xem constraints**: network, battery, thời gian delay, quota?
7. **Xem retry/backoff**: Result.retry và HTTP status đã được phân loại chưa?
8. **Kiểm tra trường hợp cuối Worker**: có trigger KEEP bị bỏ qua giữa lần kiểm tra empty và success không?
9. **Kiểm tra recovery** lúc login, foreground hoặc periodic wake.
10. **Kiểm tra backend idempotency**, vì duplicate work scheduling và duplicate HTTP là hai bài toán khác nhau.

## 19. Bài tập thực hành: gộp tín hiệu đồng bộ cho sổ tay ngoại tuyến

### 19.1. Bối cảnh

Bạn xây dựng ứng dụng *Sổ tay học Android* dùng Room lưu nội dung, ViewModel/Compose hiển thị, WorkManager đồng bộ những lần sửa chưa gửi. Người dùng **A** đang offline và nhanh chóng chỉnh sửa ba ghi chú.

**Dữ kiện cho bài tập chính** (mốc T chỉ là thứ tự sự kiện, không phải giờ đồng hồ):

| Thời điểm | Hành động | Outbox sau commit |
| --- | --- | --- |
| T0 | Không có work đồng bộ A; Room chưa có pending operation | Rỗng |
| T1 | Sửa A/N01, tạo operation **R1** | [R1] |
| T2 | Sửa A/N02, tạo operation **R2** | [R1,R2] |
| T3 | Sửa A/N03, tạo operation **R3** | [R1,R2,R3] |
| T4 | Có mạng; WorkManager bắt đầu xử lý | Worker đọc queue |
| T5 | Server ACK R1, R2, R3 | Không còn pending A |

Giả định:
- `requestSync("A")` được gọi **sau mỗi Room commit**.
- Từ T1 đến T4, work của A còn unfinished.
- Mỗi note là một note khác nhau, nên không phát sinh phụ thuộc revision giữa R1/R2/R3.
- Server hỗ trợ operationId idempotent theo account và request fingerprint.
- Thao tác GET/download, conflict và change feed không nằm trong phạm vi của ca cơ bản.

### 19.2. Phần A — sửa scheduler

1. Viết phiên bản **sai** dùng `enqueue()` sau mỗi edit. Vẽ số work requests khi T1/T2/T3 xảy ra.
2. Chuyển sang `enqueueUniqueWork("notes-sync:A", KEEP, request)`.
3. Dùng `NetworkType.CONNECTED` và exponential backoff.
4. Giải thích vì sao khi work A đã unfinished, T2/T3 **không thêm hai node nữa**.
5. Không đưa noteId hay nội dung ghi chú vào WorkManager Data; worker chỉ nhận account scope.
6. Định nghĩa unique name ổn định cho A và một unique name khác cho B.
7. Dùng `WorkManagerTestInitHelper` để tạo ba request chưa chạy và assert còn **một unfinished work** với KEEP.
8. Chạy một test khác dùng APPEND_OR_REPLACE và quan sát có **ba work nodes** nối tiếp, không phải một.

### 19.3. Phần B — outbox/Worker

9. Tạo `notes` và `note_sync_ops` trong Room.
10. Khi người dùng sửa, ghi nội dung và outbox trong một `withTransaction`.
11. Mỗi operation có operationId ổn định; không phụ thuộc WorkRequest UUID.
12. Worker A đọc R1/R2/R3 từ Room và gửi theo thứ tự phù hợp.
13. Sau HTTP ACK, cập nhật trạng thái operation và note bằng transaction; không xóa operation khác chỉ vì một ACK.
14. Giả lập timeout sau server đã commit R2, Worker retry **R2** (không sinh operation R4).
15. Assert backend chỉ có **một side effect** cho R2 theo contract idempotency.

### 19.4. Phần C — race và recovery

**Ca độc lập**: Worker A đã xử lý hết R1/R2/R3 và vừa đọc queue rỗng, nhưng **chưa trả Result.success()**.

16. Người dùng sửa A/N04 và commit **R4**.
17. `requestSync("A", KEEP, ...)` được gọi khi Work A#1 vẫn RUNNING. Dự đoán request mới có bị bỏ qua không.
18. Cho Work A#1 trả success, kiểm tra R4 vẫn PENDING.
19. Gọi `recoverPendingNotesSync("A")` hoặc chạy periodic wake; assert một work A mới được enqueue.
20. Giả lập không có trigger nào nữa nếu app đã bị kill: giải thích vì sao startup trigger **một mình** không bảo đảm thời hạn đồng bộ; khi nào periodic reconciliation phù hợp?
21. Đề xuất một phương án khác nếu product có SLA đồng bộ ngắn: APPEND_OR_REPLACE với coalescing đáng tin, hoặc một durable scheduling protocol có kiểm thử race.

### 19.5. Phần D — nhiều tài khoản và lỗi

**Ca độc lập**: Người dùng A còn operation **R1**, nhưng đang đăng nhập B và B có operation **S1** cho B/N01.

22. Chứng minh `notes-sync:A` và `notes-sync:B` là hai unique scopes độc lập.
23. Worker xử lý `A` không được dùng token B.
24. Khi thiếu token A, outbox R1 vẫn còn và worker không retry 401 vô hạn.
25. Test `409/412` biến R1 thành CONFLICT, không gửi operation phụ thuộc sau nó trước khi resolve.
26. Test `REPLACE` khi R1 đang gửi và giải thích nguy cơ server đã commit trước cancellation.
27. Nếu API trả 202 Accepted chứ chưa commit, mô tả vì sao không được mark operation ACKED ngay.
28. Nêu cách quan sát WorkInfo và Room để phân biệt “đã enqueue” với “đã đồng bộ”.

### 19.6. Bảng tự đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Scheduler | Một unique name ổn định trên mỗi sync scope |
| KEEP | T1/T2/T3 không tạo thêm unfinished requests trùng |
| Policy | Phân biệt KEEP với APPEND/APPEND_OR_REPLACE/REPLACE |
| Outbox | R1, R2, R3 vẫn tồn tại độc lập trong Room |
| Transaction | Save note + operation cùng commit/rollback |
| Worker | Đọc queue theo account, không chỉ một input noteId |
| Network | Có CONNECTED constraint và backoff phù hợp |
| Retry | Giữ operationId, không tuyên bố HTTP exactly once |
| Race | Biết thời điểm KEEP có thể bỏ trigger cuối |
| Recovery | Có cơ chế đánh thức lại khi còn pending |
| Account | Không gửi operation A dưới token B |
| Conflict | 409/412 không xóa bản sửa local |
| Tests | Có WorkManager test, Room test, race/integration test |
| UX | Work success không bị hiểu sai thành server ACK |

### 19.7. Kết quả tự đối chiếu của ca chính

Nếu T1/T2/T3 xảy ra khi unique work A còn unfinished và dùng **KEEP**:

```text
Room outbox:
  R1 (A/N01) PENDING
  R2 (A/N02) PENDING
  R3 (A/N03) PENDING

WorkManager:
  A#1 ENQUEUED hoặc RUNNING
  Request A#2 từ T2 -> bị KEEP bỏ qua
  Request A#3 từ T3 -> bị KEEP bỏ qua

Sau khi có mạng:
  A#1 đọc và xử lý R1, R2, R3
  server xác nhận từng operation
  Room ACK đúng R1, R2, R3
  cuối cùng queue PENDING của A = 0
```

Điều này minh họa **ba operation nghiệp vụ nhưng một lượt sync worker unfinished**. Không suy ra rằng có đúng ba lần HTTP request trong mọi tình huống: timeout/retry có thể tạo thêm request, còn API/coalescing có thể dùng batch; cần kiểm tra theo contract server.

Trong ca race T4/R4 độc lập, KEEP có thể bỏ wake-up khi Worker còn RUNNING; do đó phải giữ R4 ở Room và bảo đảm một **recovery trigger** ở thời điểm khác.

### 19.8. Mở rộng

- Tạo một periodic wake worker chỉ đọc Room và enqueue unique one-time khi có pending, không trực tiếp gọi API.
- Thay `APPEND_OR_REPLACE` mỗi trigger bằng một chiến lược bounded coalescing có trạng thái bền vững; viết test crash ở mỗi mốc.
- Thêm lease/claim trong Room để chặn hai đường worker khác nhau gửi trùng operation khi dùng multi-process.
- Thêm `WorkInfo` và trạng thái outbox vào một UI debug nội bộ.
- Thiết kế upload theo batch, giới hạn 50 operations/lượt và cơ chế xử lý backlog không busy-loop.
- Kiểm thử tắt mạng giữa HTTP request rồi bật lại; so sánh số work attempts và số server side effects.
- Viết test khi một note có hai operation R1/R2 cùng base ETag, bảo vệ thứ tự và conflict policy.
- Tạo dashboard đếm pending/acked/conflict theo account, không thu thập nội dung note.

## 20. Câu hỏi tự kiểm tra

**1. Vì sao `enqueue(request)` sau mọi lần nhấn Lưu có thể gây duplicate sync?**  
Vì mỗi call tạo một WorkRequest riêng dù tất cả chỉ cần xử lý cùng Room outbox; nhiều worker có thể đọc cùng pending operations.

**2. Unique work name khác WorkRequest UUID thế nào?**  
Unique name do ứng dụng định nghĩa cho một mục đích; UUID do WorkManager cấp cho từng request. Một name có thể gắn với nhiều work requests qua thời gian.

**3. Tag có tự deduplicate work không?**  
Không. Tag để nhóm/quan sát/hủy, không thay thế `enqueueUniqueWork`.

**4. Trong mục tiêu gộp trigger đồng bộ, policy mặc định hợp lý là gì?**  
`ExistingWorkPolicy.KEEP`, nếu Worker drain queue và có recovery cho trigger bị bỏ sát lúc kết thúc.

**5. `KEEP` có bỏ request mới khi chain còn RUNNING không?**  
Có, nó giữ unfinished chain cũ.

**6. Khi chain cũ SUCCEEDED, gọi KEEP lần nữa có thể chạy không?**  
Có thể tạo work mới cùng unique name; KEEP không có nghĩa “chỉ một lần trong đời app”.

**7. `APPEND_OR_REPLACE` có bảo đảm không tạo nhiều work nodes không?**  
Không. Nó có thể nối thêm một node sau mỗi lần enqueue, dù tất cả cùng unique name.

**8. Khác biệt APPEND và APPEND_OR_REPLACE khi prerequisite FAILED/CANCELLED là gì?**  
APPEND có thể khiến work con fail/cancel theo prerequisite; APPEND_OR_REPLACE có thể bỏ những prerequisite không phù hợp và tạo chain mới để work vẫn có cơ hội chạy.

**9. Vì sao REPLACE có thể nguy hiểm với HTTP sync?**  
Nó cancel worker cũ, nhưng server có thể đã xử lý request; worker mới có thể gửi lại và cần idempotency.

**10. Vì sao Worker phải đọc Room outbox thay vì chỉ input noteId?**  
Vì những requests mới bị KEEP bỏ qua không truyền được inputData của chúng cho Worker đầu; mọi operation phải nằm trong queue bền vững.

**11. Vì sao cần transaction khi lưu note + operation?**  
Để không có note đã sửa nhưng thiếu operation gửi server hoặc có operation nhưng UI chưa lưu note.

**12. Vì sao phải enqueue sau Room commit?**  
Worker có thể chạy ngay; nếu enqueue trước commit, nó có thể thấy queue rỗng rồi success.

**13. Có thể còn operation mới mà không còn work sau khi dùng KEEP không?**  
Có, trong cửa sổ Worker vừa kiểm tra queue rỗng nhưng chưa hoàn tất, KEEP có thể bỏ trigger mới.

**14. Làm thế nào khắc phục eventual stuck pending?**  
Dùng drain loop và các recovery trigger có thiết kế: startup/login, foreground, periodic wake hoặc protocol khác có bảo đảm chặt hơn.

**15. WorkManager CONNECTED có nghĩa API chắc chắn hoạt động không?**  
Không. Server có thể unreachable; cần IOException handling, retries và backoff.

**16. WorkManager có bảo đảm một HTTP request chỉ được gửi đúng một lần không?**  
Không. Work có thể retry sau stop/process death. Backend phải xử lý operation ID và idempotency.

**17. Tại sao không dùng token trong unique name?**  
Token là secret và có thể thay đổi; work name cần scope ổn định, không mang thông tin nhạy cảm.

**18. Account A và B cùng có note N01, work nên có scope thế nào?**  
Work name/DAO/credential phải phân biệt account; A/N01 và B/N01 không được trộn.

**19. WorkInfo.SUCCEEDED có chắc toàn bộ operation đã ACK chưa?**  
Không. Worker có thể trả success khi còn pending vì thiếu auth hoặc cần giải quyết conflict.

**20. Phải đếm work requests như thế nào để kiểm tra KEEP?**  
Lọc WorkInfo chưa terminal (`!state.isFinished`) cho unique name; đừng đếm cả history SUCCEEDED/FAILED.

**21. Dùng one-time policy `APPEND` cho `PeriodicWorkRequest` được không?**  
Không. Periodic dùng `enqueueUniquePeriodicWork` với `ExistingPeriodicWorkPolicy` như KEEP/UPDATE.

**22. Periodic 15 phút có bảo đảm đúng 15 phút chạy không?**  
Không. Constraints, Doze và system scheduling có thể làm chạy muộn; periodic là recovery, không đồng hồ chính xác.

**23. Vì sao hai operation cùng note phải được gửi theo thứ tự?**  
Vì R2 có thể dựa trên revision server chỉ thay đổi sau ACK R1; gửi song song có thể gây 412 hoặc lost update.

**24. Khi Worker gửi R1 bị 412, nên làm gì?**  
Giữ dữ liệu local, chuyển conflict và không gửi R2 phụ thuộc cho tới khi resolve theo contract.

**25. Một work name unique có thay thế database lock đa tiến trình không?**  
Không. Cần thiết kế truy cập DB, lease/claim hoặc kiểm soát backend khi nhiều đường gửi song song có thể cùng xử lý operation.

## 21. Tài liệu tham khảo chính thức

- [Android Developers — Managing Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, enqueueUniqueWork, KEEP/REPLACE/APPEND/APPEND_OR_REPLACE, hủy và stop work.
- [Android Developers — ExistingWorkPolicy API](https://developer.android.com/reference/androidx/work/ExistingWorkPolicy): semantics chính xác của bốn policies khi trùng unique work name.
- [Android Developers — Chaining Work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/chain-work): WorkContinuation, dependencies và propagation của FAILED/CANCELLED.
- [Android Developers — Define Work Requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): network constraints, initial delay, retry/backoff.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): WorkManager dùng cho công việc nền bền vững.
- [AndroidX WorkManager releases](https://developer.android.com/jetpack/androidx/releases/work): phiên bản 2.12.0, minSdk API 24 và các cập nhật WorkManager.
- [Android Developers — ExistingPeriodicWorkPolicy](https://developer.android.com/reference/androidx/work/ExistingPeriodicWorkPolicy): KEEP, UPDATE và replacement dành cho periodic.
- [Android Developers — Update existing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/update-work): cập nhật đặc tả work/periodic.
- [Android Developers — Testing WorkManager integration](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/integration-testing): WorkManagerTestInitHelper, TestDriver, constraints và delay.
- [Android Developers — TestListenableWorkerBuilder](https://developer.android.com/reference/androidx/work/testing/TestListenableWorkerBuilder): kiểm thử logic Worker độc lập với scheduling.
- [Android Developers — WorkInfo API](https://developer.android.com/reference/androidx/work/WorkInfo): trạng thái, attempt count và thông tin công việc.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room là nguồn dữ liệu local, queued writes, retry và synchronization.
- [Android Developers — Room transactions](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase): thao tác dữ liệu nhiều bảng atomically qua `withTransaction`.
- [Android Developers — Android app security](https://developer.android.com/privacy-and-security/security-best-practices): bảo vệ token và dữ liệu người dùng.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): precondition `If-Match`, HTTP statuses, idempotency.
- [SQLite — Transactions](https://www.sqlite.org/lang_transaction.html): rollback và tính nguyên tử của các thay đổi local.

**Điều cần ghi nhớ:** **Unique work là cách gộp tín hiệu lập lịch, không phải cách gộp hay xóa ý định nghiệp vụ.** Với sổ tay offline-first, **Room outbox lưu mọi R1/R2/R3 trong transaction**, còn `enqueueUniqueWork("notes-sync:<scope>", KEEP, request)` giúp tránh xếp nhiều request đồng bộ trùng khi một chain chưa hoàn tất. Worker phải **đọc và rút queue**, xử lý auth/retry/conflict và ACK từng operation; server cần idempotency vì HTTP có thể được gửi lại. **KEEP có cửa sổ bỏ trigger cuối Worker**, nên cần cơ chế recovery đáng tin; `APPEND_OR_REPLACE` giải quyết bài toán có lượt nối đuôi nhưng **không** tự giảm số work nodes. Luôn chọn policy theo mục tiêu, kiểm thử race và phân biệt rõ “work đã chạy” với “dữ liệu đã đồng bộ”.





