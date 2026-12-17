# Kiểm tra khởi động lại thiết bị và hệ thống trì hoãn tác vụ

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể tạo ghi chú khi không có mạng. **Room** giữ nội dung và một hàng đợi thay đổi chưa gửi; **WorkManager** lên lịch đồng bộ khi kết nối trở lại. Một phép kiểm thử chỉ cần bật Wi-Fi rồi thấy đồng bộ thành công chưa đủ: thiết bị có thể **khởi động lại**, Android có thể **trì hoãn** tác vụ để tiết kiệm pin, app có thể bị thu hồi process, hoặc điều kiện mạng chưa đáp ứng. Người dùng vẫn cần được bảo đảm rằng nội dung đã lưu trên máy không biến mất và hệ thống có thể tiếp tục công việc khi đủ điều kiện.

Bài thuộc chương **WorkManager** này hướng dẫn kiểm tra **độ bền của công việc đã enqueue** qua reboot và các nguyên nhân khiến lịch chạy bị dời. Trọng tâm không phải “ép Worker chạy đúng vào phút thứ mười”, mà là **thiết kế quan sát được, tái lập được và kiểm chứng đúng bất biến**: WorkRequest còn tồn tại, không phát công việc trùng vô ích, tác vụ chỉ chạy khi có điều kiện thích hợp, xử lý lại an toàn và trạng thái đồng bộ của ghi chú chỉ chuyển thành đã xác nhận khi **máy chủ thực sự ACK**.

## 1. Mục tiêu học tập và dữ kiện ví dụ

Sau bài học, bạn có thể:

1. Giải thích **công việc bền vững** của WorkManager nghĩa là gì và điều gì **không được bảo đảm** về thời gian chạy sau khi thiết bị reboot.
2. Phân biệt **đóng màn hình**, **thu hồi process**, **vuốt ứng dụng khỏi Recent Apps**, **force-stop**, **reboot**, và **gỡ/xóa dữ liệu ứng dụng** khi kiểm thử.
3. Tạo `OneTimeWorkRequest` với `Constraints`, `initialDelay` và `BackoffPolicy`; biết sự khác nhau giữa **đủ điều kiện chạy** và **được hệ thống thực thi**.
4. Đọc `WorkInfo` và trạng thái Room để kiểm tra lịch chạy sau reboot, tránh nhầm `SUCCEEDED` của WorkRequest với việc mọi ghi chú đã được server xác nhận.
5. Thiết kế một Worker đọc outbox bền trong Room, sử dụng `operationId` và idempotency để phục hồi sau kill/reboot mà không xóa hoặc gửi trùng dữ liệu.
6. Kiểm thử các tình huống **mất mạng**, **không sạc**, **Doze/App Standby**, **backoff**, **reboot trước thời điểm đủ điều kiện** và **reboot trong khi gửi**.
7. Phân biệt unit/instrumented test bằng công cụ kiểm thử WorkManager với **end-to-end test trên emulator/thiết bị thật** cần quan sát scheduler và thời gian hệ thống.

**Bối cảnh học tập.** Ghi chú `note-42` thuộc tài khoản `acct-A` có nội dung cục bộ chưa được gửi, được lưu trong Room với operation `op-101`. Ứng dụng muốn yêu cầu WorkManager **chờ ít nhất 10 phút** trước khi cân nhắc tác vụ đồng bộ và chỉ chạy khi Android báo **có kết nối mạng**. Máy chủ hỗ trợ idempotency theo `operationId` và trả ACK/phiên bản sau khi commit. Các tên, ID và thời điểm dưới đây là **ví dụ tự chứa**, không phải mã dự án đang triển khai.

## 2. WorkManager bền vững như thế nào?

WorkManager phù hợp cho **công việc nền có thể trì hoãn nhưng cần được thực thi đáng tin cậy**, đặc biệt khi phải chạy sau khi ứng dụng không còn trên màn hình, phù hợp với lịch do Android quản lý. Yêu cầu công việc và trạng thái của nó được WorkManager lưu trong **cơ sở dữ liệu riêng của thư viện**; hệ thống lập lịch tác vụ qua cơ chế tương thích phiên bản Android, thường là **JobScheduler** trên Android hiện đại.

```text
Người dùng sửa ghi chú
        │
        ▼
Room: note + outbox(op-101, PENDING) — transaction thành công
        │
        ▼
WorkManager.enqueueUniqueWork("sync-acct-A", ...)
        │
        ├── WorkManager lưu WorkSpec bền vững
        ├── Có initialDelay 10 phút
        ├── Có Constraint: mạng CONNECTED
        └── Chờ Android Scheduler cấp thời điểm chạy
                 │
      Thiết bị reboot / process bị kill
                 │
                 ▼
       WorkManager phục hồi/lập lịch lại
                 │
         Nếu còn work hợp lệ, chưa bị hủy
                 ▼
         Hệ thống cho phép chạy
                 │
                 ▼
        CoroutineWorker đọc lại Room
                 │
                 ▼
       Gửi op-101 với idempotency key
                 │
                 ▼
           Server ACK thành công
                 │
                 ▼
       Room cập nhật ACK và xóa/đóng op-101
```

**Giới hạn cốt lõi:** WorkManager không phải đồng hồ báo thức chính xác. Việc tạo `WorkRequest` với độ trễ 10 phút không có nghĩa Worker **phải bắt đầu đúng phút 10**; đó là **thời điểm sớm nhất được phép xem xét** đối với công việc đã đặt initial delay, còn thời điểm thực tế phụ thuộc vào ràng buộc, lịch hệ thống, quota, Doze, chế độ tiết kiệm pin, standby bucket và tình trạng thiết bị.

### 2.1. Ba lớp trạng thái không nên trộn

| Lớp | Nguồn sự thật | Ví dụ | Điều có thể khẳng định |
| --- | --- | --- | --- |
| **Lập lịch** | WorkManager `WorkInfo` | `ENQUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED` | Vòng đời **WorkRequest** theo phạm vi mà Worker định nghĩa. |
| **Nội dung và hàng đợi offline** | Room của ứng dụng | `PENDING`, `IN_FLIGHT`, `WAITING_AUTH`, `ACKED` | Có thay đổi nào còn phải gửi, đang chờ điều kiện nào và có bản nháp nào trên máy. |
| **Thực tế phía máy chủ** | API/operation ACK/phiên bản server | Operation `op-101` được commit với version `v8` | Thay đổi đã được máy chủ xác nhận theo hợp đồng. |

Một WorkRequest `SUCCEEDED` có thể chỉ mang nghĩa **“đã quét hết phần queue hiện có thể xử lý”** trong khi một ghi chú khác đang chờ người dùng đăng nhập. Một WorkRequest `RUNNING` không chứng minh server đã thấy request. Một bản ghi Room vẫn còn `PENDING` sau reboot **không phải bị mất**; nó có thể còn chờ scheduler hoặc kết nối.

### 2.2. Trường hợp nào không thuộc cam kết bền vững?

- **Người dùng hủy** work bằng hành động được hỗ trợ hoặc ứng dụng gọi `cancel...`: không được kỳ vọng work vẫn chạy.
- **Gỡ app / xóa dữ liệu app**: cả dữ liệu riêng của WorkManager lẫn Room có thể bị xóa; không gọi đó là “reboot”.
- **Force-stop** từ Settings hoặc `adb shell am force-stop`: Android đặt package vào trạng thái *stopped* và hạn chế việc khởi chạy nền cho tới khi ứng dụng được người dùng khởi động lại. Không được dùng force-stop để chứng minh rằng work nhất định sẽ tự chạy khi app chưa mở.
- **Thiết bị chưa mở khóa sau boot**: ứng dụng dùng credential-encrypted storage có thể chưa truy cập được database cho tới khi người dùng mở khóa; không giả định WorkManager hoạt động như direct-boot aware component.
- **Người dùng/thiết bị áp giới hạn chạy nền đặc biệt**: OEM, cấu hình battery restriction và chính sách quản lý thiết bị có thể làm chậm hoặc giới hạn thêm.

Một bài test phải **ghi chính xác biến cố đã tạo**; không thay từ “reboot” bằng “đóng Activity” hay “force-stop” rồi coi kết quả tương đương.

## 3. Phân biệt các biến cố vòng đời khi kiểm thử

| Biến cố | Điều gì xảy ra? | Có thể dùng để chứng minh gì? |
| --- | --- | --- |
| Compose recomposition/Activity rotation | UI dựng lại, process thường còn. | ViewModel/UI state, không phải phục hồi scheduler qua reboot. |
| Nhấn Home/đóng màn | Activity ngừng foreground; app có thể còn process. | Worker không phụ thuộc Activity, có thể chạy khi đủ điều kiện. |
| Android thu hồi process do bộ nhớ | Process bị kết thúc; dữ liệu bền ở đĩa vẫn còn. | Worker không giữ state RAM/Activity; có thể khôi phục qua WorkManager và Room. |
| Vuốt một task khỏi Recents | Task UI bị loại; hành vi nền còn chịu nền tảng/OEM. | Không đồng nhất chắc chắn với force-stop hay reboot. |
| `adb shell am force-stop <package>` | Package bị force-stop, có hiệu ứng đặc biệt với lịch và broadcast. | Kiểm thử recovery sau khi người dùng mở lại, không dùng làm mô phỏng duy nhất của low-memory kill. |
| Reboot thực tế/`adb reboot` | Kernel/system/app processes khởi động lại; các lịch nền cần được phục hồi. | Kiểm tra WorkSpec còn bền, scheduler được khôi phục, work chạy khi đủ điều kiện. |
| Xóa dữ liệu/gỡ cài đặt | Storage riêng ứng dụng bị xóa. | Kiểm thử cài mới/phục hồi backup, **không** phải bền vững work. |

**Nguyên tắc đo lường:** ghi lại mốc **enqueue**, mốc **đủ initial delay**, mốc **reboot hoàn tất**, mốc **worker thực sự bắt đầu**, mốc **network đáp ứng**, và mốc **server ACK**. Chỉ có một ảnh chụp màn hình “Đã đồng bộ” không đủ để phân biệt scheduler chạy đúng với ứng dụng vô tình sync ngay trong Activity.

## 4. Lịch trì hoãn: delay, constraints, backoff, Doze và quota

### 4.1. Initial delay không phải thời điểm bắt buộc

`OneTimeWorkRequestBuilder<SyncWorker>().setInitialDelay(10, TimeUnit.MINUTES)` làm công việc chưa đủ điều kiện chạy **trước khoảng trì hoãn ban đầu**. Sau mốc đó, nếu mạng không có hoặc Android đang trì hoãn công việc, Worker vẫn có thể ở trạng thái `ENQUEUED`. Hãy hiểu:

```text
T_enqueued = 09:00
initialDelay = 10 phút
T_eligible sớm nhất ≈ 09:10

09:10: không có mạng         → Work chưa được chạy
09:15: có mạng nhưng Doze    → có thể vẫn chưa chạy
09:40: hệ thống cấp lịch     → Worker bắt đầu

Kết quả không nhất thiết sai: WorkManager không bảo đảm đúng 09:10.
```

Mốc trên là **ví dụ**. Trong test cần đo đồng hồ đơn điệu/elapsed time khi phân tích thời lượng trong cùng boot và đồng hồ wall-clock khi so mốc trước/sau reboot; vì đồng hồ đơn điệu reset khi reboot và wall-clock có thể bị chỉnh do NTP/người dùng, không dùng một timestamp hệ thống duy nhất như bằng chứng tuyệt đối về giới hạn thời gian qua mọi boot.

### 4.2. Constraints: điều kiện bắt đầu và tiếp tục

WorkManager hỗ trợ các ràng buộc như mạng, thiết bị đang sạc, battery not low và storage not low. Chọn theo **nhu cầu thực tế**:

| Constraint | Công việc nào cần? | Cảnh báo kiểm thử |
| --- | --- | --- |
| `NetworkType.CONNECTED` | Đồng bộ ghi chú phải gọi server. | “Có mạng” không bảo đảm truy cập được máy chủ hoặc credential còn hợp lệ. |
| `NetworkType.UNMETERED` | Upload tệp lớn khi muốn tránh mạng tính phí. | Có thể chờ rất lâu nếu chỉ có dữ liệu di động. |
| `requiresCharging(true)` | Công việc nặng có thể hoãn tới khi sạc. | Một thiết bị không sạc sẽ không bắt đầu; test phải bật/tắt nguồn sạc có chủ đích. |
| `requiresBatteryNotLow(true)` | Tránh xử lý dài khi pin yếu. | Không suy ngưỡng pin cụ thể từ một số phần trăm cố định ở mọi thiết bị. |
| `requiresStorageNotLow(true)` | Import tệp hoặc tạo cache cần chỗ lưu. | Storage low có thể ngăn chạy; cần kịch bản riêng. |

Ràng buộc là điều kiện để **được phép chạy**, không là bảo đảm sẽ chạy ngay khi điều kiện đúng. Nếu constraints trở nên không thỏa **trong khi work đang chạy**, hệ thống có thể yêu cầu dừng; worker cần cộng tác với cancellation và giữ dữ liệu chưa ACK để retry an toàn sau.

### 4.3. Backoff sau `Result.retry()`

Khi Worker trả `Result.retry()`, WorkManager áp chính sách backoff (linear hoặc exponential) và lập lịch lại. Delay của lần retry **khác** initial delay của lần chạy đầu; không đo nhầm thời điểm lần thứ hai bằng công thức chỉ có initial delay.

Lỗi mạng/HTTP 503 có thể retry. Ngược lại, nếu backend trả 401 cần đăng nhập hoặc 422 cần sửa nội dung, retry vô hạn theo backoff **không tự giải quyết được**; hãy lưu trạng thái chờ người dùng trong Room và kết thúc WorkRequest theo chính sách. Phần học về WorkManager cần gắn với việc **không làm mất outbox**.

### 4.4. Doze, App Standby, chế độ tiết kiệm pin và expedited work

Android có thể gom và trì hoãn công việc nền để tiết kiệm điện, nhất là khi màn hình tắt lâu, thiết bị không sạc hoặc ứng dụng ít được sử dụng. Hệ thống có các khoảng bảo trì (*maintenance windows*) và chính sách quota tùy phiên bản. **Không dùng WorkManager như API báo thức exact-time**.

`Expedited work` phục vụ một số công việc quan trọng cần làm sớm nhưng có **quota**, chính sách fallback và những yêu cầu nền tảng liên quan. Nó **không loại bỏ** mọi hạn chế về pin/network và **không bảo đảm chạy đúng giây**. Với một ghi chú offline có thể chờ, thường nên dùng ordinary one-time work; nếu nghiệp vụ yêu cầu thao tác tức thì khi app đang ở foreground, hãy cân nhắc coroutine ở scope phù hợp rồi vẫn bảo vệ thay đổi bằng Room/outbox, không biến mọi thao tác thành expedited work.

### 4.5. PeriodicWorkRequest không là đồng hồ phút

WorkManager có hỗ trợ periodic work với **khoảng lặp tối thiểu do thư viện quy định** (thường 15 phút với các bản WorkManager thông dụng), nhưng thời điểm chạy vẫn chịu constraints và hệ thống. Nếu muốn gửi outbox ngay sau khi người dùng lưu, **one-time unique work** là tín hiệu phù hợp hơn; periodic work có thể đóng vai trò đối soát dự phòng ở tần suất được phép. Không tạo periodic request mỗi phút bằng cách “lách” giới hạn để ép đồng bộ.

## 5. Xây dựng một phép thử reboot có bằng chứng lưu bền

Trước khi đo đồng bộ thật qua server, nên tạo một **phép thử thăm dò (probe)** độc lập: Worker chỉ ghi lại thời điểm nó được thực thi trong một Room database thử nghiệm. Khi reboot, lịch WorkManager và bản ghi probe còn trên đĩa. Ta có thể đối chiếu **thời điểm dự định**, **thời điểm thực thi thực tế** và số lần chạy, không phụ thuộc vào việc logcat có bị xóa sau boot.

> **Mục đích:** ví dụ `RebootProbeWorker` phục vụ học và kiểm thử, không phải worker upload thực tế. Thư viện Room/WorkManager trong project thật phải được cấu hình phiên bản tương thích, có AndroidX Room compiler (KSP/KAPT) và schema export khi build. Không tạo schema trong production bằng cách chép tay SQL của bài.

### 5.1. Entity và DAO lưu thời điểm đã chạy

```kotlin
// com.example.notes.probe.ProbeRunEntity.kt
package com.example.notes.probe

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "probe_runs")
data class ProbeRunEntity(
    @PrimaryKey val runId: String,
    val experimentId: String,
    val workId: String,
    val attempt: Int,
    val startedAtWallClockMs: Long,
    val elapsedSinceBootMs: Long
)
```

```kotlin
// com.example.notes.probe.ProbeRunDao.kt
package com.example.notes.probe

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ProbeRunDao {
    @Insert
    suspend fun insert(run: ProbeRunEntity)

    @Query("""
        SELECT * FROM probe_runs
        WHERE experimentId = :experimentId
        ORDER BY startedAtWallClockMs, runId
    """)
    fun observeRuns(
        experimentId: String
    ): Flow<List<ProbeRunEntity>>
}
```

```kotlin
// com.example.notes.probe.ProbeDatabase.kt
package com.example.notes.probe

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [ProbeRunEntity::class],
    version = 1,
    exportSchema = true
)
abstract class ProbeDatabase : RoomDatabase() {
    abstract fun probeRunDao(): ProbeRunDao
}
```

`startedAtWallClockMs` có thể so với thời điểm lịch được enqueue và mốc reboot ghi từ thiết bị. `elapsedSinceBootMs` là thời gian kể từ lần boot hiện tại, có thể giúp xác nhận worker bắt đầu sau reboot và đo độ trễ **trong cùng boot**, nhưng giá trị này **reset ở lần reboot mới**, không phải epoch timestamp. Không trừ hai giá trị elapsed của hai boot khác nhau để tính khoảng cách tổng.

### 5.2. Worker ghi kết quả đã thực sự chạy

```kotlin
// com.example.notes.probe.RebootProbeWorker.kt
package com.example.notes.probe

import android.content.Context
import android.os.SystemClock
import androidx.room.Room
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.UUID

class RebootProbeWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result =
        withContext(Dispatchers.IO) {
            val experimentId = inputData
                .getString("experimentId")
                ?: return@withContext Result.failure()

            // Chỉ để probe tự chứa. Production dùng DI/singleton DB.
            val db = Room.databaseBuilder(
                applicationContext,
                ProbeDatabase::class.java,
                "work-probe.db"
            ).build()

            try {
                db.probeRunDao().insert(
                    ProbeRunEntity(
                        runId = UUID.randomUUID().toString(),
                        experimentId = experimentId,
                        workId = id.toString(),
                        attempt = runAttemptCount,
                        startedAtWallClockMs =
                            System.currentTimeMillis(),
                        elapsedSinceBootMs =
                            SystemClock.elapsedRealtime()
                    )
                )
                Result.success()
            } finally {
                db.close()
            }
        }
}
```

Đây là worker rất ngắn để **không phát request mạng thật**. Khi nó chạy và Room insert thành công, ta có bằng chứng bền rằng `doWork()` đã được gọi. Vì WorkManager có thể retry khi lỗi và một attempt có thể bị dừng trong quá trình thực hiện, một ID riêng cho bản ghi probe giúp không **ghi đè** lịch sử; để biết operation nghiệp vụ có thực thi đúng một lần hay không, cần **operationId/idempotency** ở mục 7.

Trong app production không nên mở/đóng Room database riêng trong từng Worker như snippet nhỏ này; hãy cung cấp một database dùng chung qua DI/`WorkerFactory` và chọn phạm vi phù hợp. Cũng đừng coi một entry probe được ghi là bằng chứng server đã ACK: probe chỉ đo **lịch thực thi**.

### 5.3. Tạo OneTimeWorkRequest có delay + mạng

```kotlin
// com.example.notes.probe.ProbeScheduler.kt
package com.example.notes.probe

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

class ProbeScheduler(context: Context) {
    private val manager = WorkManager.getInstance(
        context.applicationContext
    )

    fun enqueueOnce(experimentId: String) {
        require(experimentId.isNotBlank())
        val request =
            OneTimeWorkRequestBuilder<RebootProbeWorker>()
                .setInputData(
                    Data.Builder()
                        .putString("experimentId", experimentId)
                        .build()
                )
                .setInitialDelay(10, TimeUnit.MINUTES)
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
                .addTag("reboot-probe")
                .build()

        manager.enqueueUniqueWork(
            "reboot-probe-" + experimentId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

Giải thích cấu hình:

- `setInitialDelay(10, MINUTES)`: hạn chế bắt đầu **trước mốc sớm nhất**, không đặt báo thức chính xác.
- `NetworkType.CONNECTED`: Worker cần thiết bị đang có mạng tại thời điểm được chạy, dù bản thân probe không gọi server. Điều này giúp thử riêng ảnh hưởng của constraint.
- `setBackoffCriteria(EXPONENTIAL, 30, SECONDS)`: ảnh hưởng tới **lần thử lại khi Worker trả retry hoặc bị dừng theo cơ chế tương ứng**, không khiến lần đầu chạy sau 30 giây.
- `enqueueUniqueWork(..., KEEP, ...)`: nếu cùng unique name đã có work chưa kết thúc, WorkManager giữ công việc hiện có. Điều này giúp tránh enqueue hai lần một thí nghiệm nhưng cũng có nghĩa **một request mới có thể bị bỏ qua**: phải kiểm tra `WorkInfo` của request đã được chấp nhận, không khẳng định mọi request được tạo đã chạy.
- `experimentId` nên là ID không chứa thông tin nhạy cảm; nên dùng ID khác nhau cho các ca thử **độc lập** để tránh kết quả cũ gây nhiễu.

**Lưu ý:** gọi `enqueueOnce()` từ một nút test **một lần trước reboot**. Đừng tự gọi lại trong `Application.onCreate()` sau khi máy khởi động rồi coi lần chạy mới là bằng chứng **work cũ đã sống qua reboot**. Có thể dùng WorkManager query theo **unique name** để đối chiếu UUID/`WorkInfo` đã có từ trước.

### 5.4. Các dependency cần thiết để hiểu snippet

Một project Android dùng các ví dụ trên thường cần các nhóm dependency:

```kotlin
// app/build.gradle.kts — minh họa phần dependencies
dependencies {
    implementation("androidx.work:work-runtime-ktx:<work-version>")
    implementation("androidx.room:room-runtime:<room-version>")
    implementation("androidx.room:room-ktx:<room-version>")
    ksp("androidx.room:room-compiler:<room-version>")

    androidTestImplementation(
        "androidx.work:work-testing:<work-version>"
    )
    androidTestImplementation(
        "androidx.room:room-testing:<room-version>"
    )
}
```

Đây chỉ là **nhóm dependency gợi ý** chứ không phải file Gradle hoàn chỉnh: phải thay các token version, áp plugin KSP/Kotlin/Android tương thích và khai báo schema directory của Room. Không dùng literal `<work-version>` trong dự án thật.

## 6. Theo dõi WorkInfo và kết quả Room sau reboot

Một phép thử có ít nhất **hai loại bằng chứng**:

1. **WorkManager:** trước reboot đã có WorkRequest ở trạng thái `ENQUEUED` (hoặc state thích hợp), sau reboot truy vấn lại **cùng Work ID/unique name**; khi đủ điều kiện nó chuyển trạng thái hợp lệ như `RUNNING → SUCCEEDED`.
2. **Room probe:** có bản ghi `ProbeRunEntity` mang đúng `experimentId` và `workId`, thời điểm bắt đầu thực tế; dữ liệu này phải còn qua reboot.

### 6.1. Truy vấn WorkInfo bằng unique name

```kotlin
// Ví dụ hàm suspend dành cho màn hình chẩn đoán/test.
// Hãy dùng trên coroutine/background thread, không block main.
import androidx.work.WorkInfo
import androidx.work.WorkManager
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun workInfosForExperiment(
    manager: WorkManager,
    experimentId: String
): List<WorkInfo> = withContext(Dispatchers.IO) {
    manager.getWorkInfosForUniqueWork(
        "reboot-probe-" + experimentId
    ).get()
}
```

Một unique chain có thể có **nhiều WorkInfo** (ví dụ sau khi thay thế/tạo chuỗi ở ca khác). Không chọn tùy tiện phần tử đầu rồi khẳng định đó là request cần kiểm tra: đối chiếu ID, tag, state, thời điểm và lịch sử thí nghiệm. Cách dùng `ListenableFuture.get()` ở đây được đẩy sang dispatcher I/O để **không block main**; trong app thật, có thể dùng API quan sát phù hợp phiên bản WorkManager và vòng đời UI.

### 6.2. Ý nghĩa của các WorkInfo state

| `WorkInfo.State` | Ý nghĩa | Diễn giải sau reboot |
| --- | --- | --- |
| `ENQUEUED` | Đã đưa vào WorkManager, có thể đang chờ điều kiện/giới hạn. | Có thể hoàn toàn đúng khi mạng chưa có hoặc Doze trì hoãn. |
| `BLOCKED` | Đang chờ **work tiền nhiệm** trong một chain; không chỉ là network constraint. | Nếu là unique chain, kiểm tra prerequisite; không gán nhãn “mất Wi-Fi” chỉ vì BLOCKED. |
| `RUNNING` | Worker đang được thực thi ở thời điểm quan sát. | Không phải bằng chứng server đã ACK. |
| `SUCCEEDED` | WorkRequest hoàn tất theo `Result.success()`. | Đối chiếu với bản ghi probe/Room ACK, không suy ra toàn queue đồng bộ. |
| `FAILED` | Worker báo thất bại cuối cùng cho request. | Kiểm tra lý do ở domain storage/log thích hợp; WorkInfo không tự lưu mọi lỗi người dùng. |
| `CANCELLED` | Công việc bị hủy. | Nếu app đã hủy có chủ đích, không kỳ vọng nó tự chạy lại chỉ nhờ reboot. |

**Quan sát cần có thời gian:** `RUNNING` có thể chỉ xuất hiện thoáng qua và không được UI polling bắt kịp. Test không được yêu cầu phải nhìn thấy mọi state trung gian để coi kết quả đúng; có thể dùng kết quả cuối, run history và log có thời điểm.

### 6.3. Compose và ViewModel chỉ hiển thị trạng thái, không tự schedule lại

Trong UI chẩn đoán, có thể dùng `ProbeRunDao.observeRuns(experimentId)` thành `StateFlow` qua ViewModel, sau đó `collectAsStateWithLifecycle()` trong Compose để hiển thị lịch sử chạy. Hành động “Làm mới” chỉ **đọc lại Room/WorkInfo**, không tự enqueue một request mới nếu đang đo việc phục hồi request cũ.

Nguyên tắc này cũng áp dụng cho app ghi chú: Compose không trực tiếp tạo WorkRequest trong thân Composable vì recomposition có thể xảy ra nhiều lần. Enqueue là **side effect** của một use case/repository sau khi ghi outbox thành công, có chính sách unique work và cơ chế reconcile.

## 7. Worker đồng bộ thật: thiết kế để có thể chạy lại mà không gây hại

Thí nghiệm ở mục 5 chỉ chứng minh Worker có được gọi. Với sổ tay ngoại tuyến, reboot có thể xảy ra **giữa lúc đang gửi request**, lúc server vừa commit nhưng response chưa về, hoặc lúc Room chưa kịp ghi ACK. WorkManager không bảo đảm request mạng được thực thi **đúng một lần**. Ứng dụng phải thiết kế theo hướng **at-least-once attempts, idempotent operation**, và chỉ hoàn tất khi biết kết quả.

### 7.1. Giữ nội dung và ý định gửi trong Room

Ví dụ mô hình tối thiểu:

```kotlin
// com.example.notes.data.local.PendingSyncEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "pending_sync",
    primaryKeys = ["accountId", "operationId"],
    indices = [Index(value = ["accountId", "noteId", "localRevision"])]
)
data class PendingSyncEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val localRevision: Long,
    val titleSnapshot: String,
    val baseServerVersion: String,
    val state: String = "PENDING"
)
```

Một thao tác sửa nên:

1. Ghi `notes.title`/`localRevision` mới.
2. Tạo `PendingSyncEntity` với `operationId` ổn định, snapshot đúng revision và serverVersion nền.
3. Commit **hai bước trong cùng Room transaction**.
4. Sau khi commit, enqueue WorkManager cho tài khoản.

Nếu app bị kill giữa bước 3 và 4, outbox **vẫn còn**, nhưng WorkRequest có thể chưa được enqueue. Vì vậy cần **reconciliation** ở lần app khởi động tiếp theo hoặc theo lịch đối soát hợp lệ: nếu có pending operation mà không có công việc phù hợp, schedule lại. WorkManager **không tự biến** một hàng trong Room app thành WorkRequest.

### 7.2. Worker đọc nguồn dữ liệu bền, không dựa vào RAM

Một khung Worker sử dụng một use case được inject:

```kotlin
// com.example.notes.sync.SyncNotesWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

sealed interface DrainResult {
    data object FinishedThisPass : DrainResult
    data object RetryLater : DrainResult
    data object InvalidInput : DrainResult
}

interface SyncOutboxUseCase {
    suspend fun drainForAccount(accountId: String): DrainResult
}

class SyncNotesWorker(
    context: Context,
    params: WorkerParameters,
    private val syncOutbox: SyncOutboxUseCase
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()

        return try {
            when (syncOutbox.drainForAccount(accountId)) {
                DrainResult.FinishedThisPass -> Result.success()
                DrainResult.RetryLater -> Result.retry()
                DrainResult.InvalidInput -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

Đây là **khung kiến trúc**, không phải Worker tự chạy nếu chưa cấu hình `WorkerFactory`/Hilt WorkManager integration để inject `SyncOutboxUseCase`. Hàm `drainForAccount()` cần thực thi các bước thực: đọc Room, claim operation đúng account, gửi HTTP, phân loại response và ghi ACK/khôi phục state. Không sử dụng Activity, ViewModel hay tham chiếu singleton chứa draft chưa commit làm nguồn dữ liệu khi Worker khởi chạy sau reboot.

**Phân biệt kết quả:** `FinishedThisPass` chỉ có nghĩa lượt xử lý này đã xong, có thể vì các operation còn lại đang chờ người dùng đăng nhập; không phải lời hứa “mọi ghi chú đã đồng bộ”. UI hiển thị server-confirmed dựa trên ACK ở Room, không dựa vào `WorkInfo.SUCCEEDED`.

### 7.3. Nếu reboot xảy ra ngay sau khi server commit

```text
09:00: Room chứa op-101 (PENDING, baseVersion="v7")
09:12: Worker gửi PATCH với Idempotency-Key: op-101
09:12: Server commit, trả version "v8"
09:12: Thiết bị reboot trước khi client lưu ACK

Sau reboot:
  Room vẫn có op-101 chưa ACK.
  WorkManager/đối soát cho phép chạy lại khi thích hợp.
  Client retry CHÍNH op-101 (không tạo op-102 tùy tiện).
  Server nhận diện idempotency key và trả kết quả đã commit.
  Room ghi ACK version "v8" rồi mới xóa/đóng op-101.
```

Nếu backend không hỗ trợ idempotency/tra cứu operation, client có thể không phân biệt được **server đã commit nhưng response mất** với **server chưa nhận**. Một HTTP 412 khi retry với `If-Match: "v7"` có thể do chính op-101 đã nâng version lên v8, không nhất thiết do người khác sửa. Cần bổ sung hợp đồng đối soát; không xóa outbox hoặc tự đánh dấu conflict chỉ dựa trên phỏng đoán.

### 7.4. Tránh xóa nhầm revision mới

Người dùng có thể sửa tiếp ghi chú lúc Worker đang gửi. Nếu server ACK `localRevision=3` nhưng Room đã lên `localRevision=4`, phải:

- Ghi ACK cho **revision 3** đã gửi.
- Giữ snapshot revision 4 và operation tương ứng để gửi tiếp.
- Không ghi đè tiêu đề mới nhất bằng snapshot revision 3.
- Không đặt `syncState=CONFIRMED` khi revision 4 chưa được ACK.

Transaction xác nhận nên kiểm tra **accountId + operationId + localRevision**, cập nhật `acknowledgedRevision` theo thứ tự operation và chỉ chuyển sang Confirmed khi không còn thay đổi đang chờ. WorkManager chỉ điều phối attempts; Room và API là nơi bảo vệ bất biến dữ liệu.

### 7.5. Không có trạng thái nào được phép bị quên khi bị dừng

| Tình huống dừng | Điều phải còn trên đĩa | Cách phục hồi |
| --- | --- | --- |
| Reboot trước khi worker bắt đầu. | WorkSpec chưa hoàn tất, outbox trong Room. | Lập lịch lại và chạy khi eligible. |
| Process chết sau claim nhưng trước HTTP. | Operation ID + snapshot, trạng thái IN_FLIGHT có khả năng recover. | Claim/lease hết hạn, đối soát rồi thử lại an toàn. |
| Reboot trong lúc gửi HTTP. | Bản outbox còn, chưa có ACK bền. | Retry/tra cứu cùng operation ID; không tạo bản trùng. |
| HTTP success, app chết trước commit ACK Room. | Operation vẫn chưa ACK trong Room. | Server idempotency trả kết quả cũ, ghi ACK. |
| Đã commit ACK rồi reboot. | Room không còn pending cho operation đó. | Không gửi lại từ outbox; WorkInfo cũ không tự tạo request mới. |
| Người dùng logout trong khi worker chờ. | Outbox vẫn đúng account theo chính sách dữ liệu. | Không gửi bằng token của account khác; chờ phiên phù hợp. |
| Worker bị dừng do constraint thay đổi. | Pending/in-flight có logic phục hồi, chưa ACK thì chưa xóa. | Khi điều kiện trở lại, một attempt khác có thể xử lý. |

## 8. Kịch bản kiểm thử reboot thực tế, từ chuẩn bị đến đối chiếu

Phần này là **quy trình để người học thực hiện trên emulator/thiết bị thử nghiệm**, không phải kết quả đã chạy. Dùng thiết bị thử với dữ liệu không quan trọng; reboot có thể gây gián đoạn mọi ứng dụng trên thiết bị đó.

### 8.1. Chuẩn bị môi trường và baseline

1. Cài bản app có `RebootProbeWorker` và bảng Room probe; bật quyền/điều kiện cần thiết cho app.
2. Chọn một `experimentId` mới, ví dụ `boot-001`. Ghi thời gian địa phương/UTC và trạng thái mạng, pin, charging, Doze (nếu biết), Android API level và cấu hình hạn chế pin.
3. Đảm bảo thí nghiệm chưa có một WorkRequest cũ cùng unique name; **không** hủy hoặc thay thế một WorkRequest đang được dùng để kiểm chứng.
4. Enqueue **một lần** qua nút của ứng dụng với `initialDelay=10 phút` và `NetworkType.CONNECTED`.
5. Trước reboot, lấy `WorkInfo` theo unique name; ghi **WorkRequest ID, state ENQUEUED, runAttemptCount, tags**. Kiểm tra chưa có bản ghi probe cho `boot-001` nếu chưa tới mốc.
6. Ghi thời điểm enqueue; không dùng Activity timer là nguồn duy nhất của dữ liệu vì timer RAM không sống qua reboot.

### 8.2. Reboot trước khi đến hạn

**Thí nghiệm A:** enqueue lúc thời gian mốc T, reboot **trước mốc T + 10 phút**. Sau boot và khi thiết bị/app storage sẵn sàng:

1. **Không bấm enqueue lần nữa**.
2. Mở màn chẩn đoán chỉ đọc (hoặc đọc WorkInfo/Room bằng API công cụ test).
3. Xác minh công việc **cùng ID/unique name** còn được WorkManager biết tới, trừ khi đã bị hủy theo một hành động test có chủ đích.
4. Nếu chưa tới thời điểm eligible, không kỳ vọng Worker phải chạy. Kiểm tra Room probe chưa có dòng chạy trước hạn trong điều kiện đo đúng thời gian.
5. Sau khi đủ delay và constraints, chờ hệ thống cấp lịch và kiểm tra WorkInfo terminal cùng bản ghi probe.

**Kết luận đạt:** work cũ không bị biến mất vì reboot; khi cuối cùng có điều kiện và hệ thống thực thi, một bản ghi có cùng experiment/work ID được lưu. **Không đặt deadline chính xác** kiểu “phải chạy trong 10 giây sau boot”, vì đó không phải contract WorkManager.

### 8.3. Reboot trong lúc thiết bị mất mạng

**Thí nghiệm B độc lập:** tạo `boot-002`, với `initialDelay` đã hoặc sắp hết, **tắt mạng trước reboot** (hoặc bảo đảm sau boot vẫn không có mạng). Work có `CONNECTED` constraint.

| Giai đoạn | Điều nên quan sát | Không nên kết luận |
| --- | --- | --- |
| Trước reboot, mạng tắt. | Work ENQUEUED/chờ constraint, không có bản ghi probe mới. | Không gọi đây là “mất công việc”. |
| Sau reboot, mạng vẫn tắt. | Work có thể còn ENQUEUED, Room probe chưa ghi. | Không coi đây là lỗi scheduler nếu chưa thỏa mạng. |
| Mạng bật trở lại. | Hệ thống có thể chạy work khi constraints và quota cho phép. | Không kỳ vọng thời gian chạy bằng đúng lúc bật Wi-Fi. |
| Work đã SUCCEEDED. | Có dòng probe của experiment đúng, thời điểm bắt đầu hợp lệ. | Không suy đây là ACK của ghi chú thật. |

Khi kiểm thử mạng, nên biết **người dùng tắt Wi-Fi nhưng dữ liệu di động vẫn bật** không đồng nghĩa thiết bị offline. Đối với `NetworkType.CONNECTED`, điều kiện có thể vẫn thỏa qua mạng khác. Test phải kiểm tra connectivity thực tế thay vì chỉ nhìn biểu tượng Wi-Fi.

### 8.4. Một WorkRequest sau reboot không cần người dùng mở app

Nếu môi trường/thiết bị cho phép WorkManager phục hồi lịch và ràng buộc được đáp ứng, tác vụ nền có thể được hệ thống xử lý **khi Activity không mở**. Để kiểm chứng, nên giữ app không ở foreground sau boot, rồi đọc dấu vết Room/WorkInfo khi người dùng mở app lại.

Nếu kết quả chỉ xuất hiện **sau khi mở Activity**, phải phân biệt:

- WorkManager thực sự được scheduler chạy sau khi Activity mở vì lịch/điều kiện vừa được khôi phục.
- Ứng dụng có logic `onCreate()` **tự enqueue công việc mới**, gây nhiễu bài kiểm thử.
- App đọc lại Room và đổi UI nhưng Worker chưa hề chạy.

Vì vậy luôn đối chiếu **WorkRequest ID gốc** và **ProbeRun.workId**. Trong test chẩn đoán, tạm ngắt logic enqueue mới của màn hình nếu nó làm phép đo không còn phân biệt được.

## 9. Thử hệ thống trì hoãn: màn hình tắt, pin, charging và Doze

### 9.1. Lập ma trận kiểm thử delay/constraint

| Ca | Điều kiện được dựng | Kết quả mong đợi (không ràng buộc thời điểm tuyệt đối) |
| --- | --- | --- |
| C1 | Hết initialDelay, mạng CONNECTED, thiết bị bình thường. | Worker có thể được chạy; quan sát WorkInfo và probe. |
| C2 | Hết initialDelay, mạng không khả dụng. | Không kỳ vọng chạy khi CONNECTED constraint chưa được đáp ứng. |
| C3 | Hết delay, có mạng, `requiresCharging=true` nhưng không sạc. | Chờ charging; cắm sạc chưa đồng nghĩa chạy ngay. |
| C4 | Có mạng nhưng battery-low constraint không thỏa. | Chờ khi hệ thống đánh giá đủ pin; không đo bằng một % tùy tiện. |
| C5 | Có mạng, Doze đang hạn chế nền. | Work có thể bị trì hoãn; khi hệ thống cho phép thì thực thi. |
| C6 | App ở standby bucket hạn chế hoặc battery restriction. | Có thể chậm hơn bình thường; ghi rõ môi trường/OEM. |
| C7 | Work đang RUNNING, mạng mất giữa chừng. | Worker có thể bị dừng; thao tác chưa ACK phải phục hồi an toàn. |
| C8 | Worker trả `Result.retry()` một lần. | Lần sau tuân theo backoff và điều kiện, không chạy sớm như request mới. |
| C9 | Reboot khi Work chưa đủ delay. | WorkSpec được bảo toàn; không coi reboot là lệnh hủy hoặc reset nghiệp vụ. |
| C10 | Reboot khi work đang IN_FLIGHT tới server. | Outbox/idempotency chống mất/trùng; không kỳ vọng exactly-once HTTP. |

Mỗi ca nên dùng **experimentId riêng**, reset môi trường sau thử nghiệm, và lưu các mốc quan sát. Không cộng dồn C2 với C5 rồi khẳng định độ trễ hoàn toàn do Doze khi cả mạng và pin cùng thay đổi.

### 9.2. Lệnh ADB phục vụ quan sát (không tự chạy trong bài)

Những lệnh sau là ví dụ cho môi trường **thiết bị/emulator thử nghiệm do bạn kiểm soát**:

```bash
# Kiểm tra ADB thấy thiết bị thử nghiệm.
adb devices

# Lấy thông tin thiết bị / Android version cho hồ sơ kiểm thử.
adb shell getprop ro.build.version.sdk

# Xem các job mà Android đang quản lý (output có thể rất dài).
adb shell dumpsys jobscheduler

# Xem tình trạng chế độ idle của hệ thống.
adb shell dumpsys deviceidle

# Yêu cầu thiết bị khởi động lại; chỉ thực hiện trên máy thử.
adb reboot
```

Lệnh `adb reboot` làm thiết bị **khởi động lại thực sự**; trong môi trường nhiều thiết bị, cần chỉ rõ serial bằng `adb -s <serial> ...` để tránh reboot sai máy. Ghi nhận lại khi thiết bị đã boot xong và **mở khóa** nếu database app nằm ở credential-encrypted storage. Không xem output `dumpsys jobscheduler` là hợp đồng ổn định giữa mọi phiên bản Android; nó là công cụ chẩn đoán, tên job/ID có thể thay.

### 9.3. Mô phỏng Doze có kiểm soát trên thiết bị thử

Đối với thí nghiệm Doze có công cụ ADB, một quy trình thường dùng là:

```bash
# Chỉ làm trên emulator/thiết bị thử nghiệm phù hợp.
# Giả lập thiết bị không cắm sạc theo công cụ shell.
adb shell dumpsys battery unplug

# Thử yêu cầu hệ thống chuyển sang trạng thái idle.
adb shell dumpsys deviceidle force-idle

# Quan sát trạng thái; không suy từ lệnh exit 0 rằng
# mọi nền tảng sẽ có Doze như nhau.
adb shell dumpsys deviceidle

# Sau phép thử: bỏ force-idle và khôi phục mô phỏng pin.
adb shell dumpsys deviceidle unforce
adb shell dumpsys battery reset
```

Tùy thiết bị, quyền ADB, Android version và trạng thái hoạt động, cách mô phỏng hoặc ý nghĩa của lệnh có thể khác. **Không áp các lệnh này lên điện thoại cá nhân của người khác** hay thiết bị production. Nếu công cụ không hỗ trợ, ghi rõ hạn chế và kiểm thử bằng điều kiện idle thực tế, không gán kết quả sai cho WorkManager.

**Điều cần chứng minh:** khi hệ thống đang trì hoãn, work **không nhất thiết mất**, và sau khi điều kiện/giới hạn được gỡ, work có thể được thực thi. Đừng viết assertion “phải chạy đúng sau 1 phút” cho Doze; hạn mức bảo trì và pin không có SLA chính xác cho app thông thường.

### 9.4. Backoff test là một nhánh riêng

Muốn kiểm tra retry, dùng một Worker test được điều khiển để **trả `Result.retry()` ở một attempt** rồi trả `Result.success()` ở attempt sau. Ghi lại `runAttemptCount` vào Room cùng Work ID. Không dùng `RebootProbeWorker` luôn trả success để tuyên bố đã kiểm tra backoff.

Ví dụ logic test minh họa trong `doWork()` (không phải class đầy đủ):

```kotlin
val decision = if (runAttemptCount == 0) {
    Result.retry()
} else {
    Result.success()
}
return decision
```

Với retry, test nên kiểm tra **lần chạy sau có attempt cao hơn và WorkInfo đúng**, không đòi đúng một con số giây. Khi một request bị dừng vì constraint, hành vi đếm attempt và cách lên lịch lại có thể khác một `Result.retry()` chủ động; hai trường hợp nên có test riêng.

## 10. WorkManager TestDriver: kiểm tra logic không cần chờ thời gian thật

AndroidX cung cấp `work-testing` với `WorkManagerTestInitHelper` và `TestDriver`. Trong test, có thể **đánh dấu initial delay đã qua** và **đánh dấu constraint đã thỏa** mà không phải chờ 10 phút hay ngắt mạng thật. Đây là cách tốt để kiểm tra ứng dụng tạo request đúng và Worker xử lý theo trạng thái scheduler được mô phỏng.

### 10.1. Khởi tạo WorkManager test

Ví dụ rút gọn cho Android instrumented test:

```kotlin
// src/androidTest/.../ProbeSchedulingTest.kt
package com.example.notes.probe

import android.content.Context
import android.util.Log
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.Configuration
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.SynchronousExecutor
import androidx.work.testing.WorkManagerTestInitHelper
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class ProbeSchedulingTest {
    @Test
    fun delayAndConstraintCanBeReleasedByTestDriver() {
        val context = ApplicationProvider
            .getApplicationContext<Context>()

        val config = Configuration.Builder()
            .setMinimumLoggingLevel(Log.DEBUG)
            .setExecutor(SynchronousExecutor())
            .build()
        WorkManagerTestInitHelper.initializeTestWorkManager(
            context, config
        )

        val manager = WorkManager.getInstance(context)
        val request =
            OneTimeWorkRequestBuilder<RebootProbeWorker>()
                .setInputData(
                    androidx.work.workDataOf(
                        "experimentId" to "test-driver-001"
                    )
                )
                .setInitialDelay(10, TimeUnit.MINUTES)
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(NetworkType.CONNECTED)
                        .build()
                )
                .build()

        manager.enqueue(request).result.get()

        val before = manager.getWorkInfoById(request.id).get()
        assertNotNull(before)
        assertNotEquals(WorkInfo.State.SUCCEEDED, before!!.state)

        val driver = WorkManagerTestInitHelper
            .getTestDriver(context)!!
        driver.setInitialDelayMet(request.id)
        driver.setAllConstraintsMet(request.id)

        // Từ đây test scheduler cho phép thực thi Worker.
        // Với CoroutineWorker cần ĐỢI kết quả bằng observation/test helper
        // rồi assert WorkInfo.State.SUCCEEDED và ProbeRunEntity trong Room;
        // không nên assert trạng thái terminal ngay trong một tick bất đồng bộ.
    }
}
```

Đoạn test là **minh họa phần thiết lập và kích hoạt scheduler giả lập**. Cần cấu hình môi trường test để `WorkManagerTestInitHelper` được khởi tạo **trước WorkManager bình thường**, tránh trường hợp bộ khởi tạo tự động của ứng dụng đã tạo một WorkManager khác; cấu hình manifest/test application phải phù hợp phiên bản thư viện. Một test hoàn chỉnh nên quan sát WorkInfo cho tới trạng thái terminal bằng cơ chế có timeout phù hợp và truy vấn Room probe để xác nhận có bản ghi tương ứng. Nếu dùng WorkManager version mới với API test khác, điều chỉnh import/constructor cho tương thích. Nên test riêng từng điều kiện để chứng minh delay chưa đủ không chạy, mạng chưa đủ không chạy, rồi cuối cùng cả hai cùng thỏa.

### 10.2. TestDriver chứng minh gì và không chứng minh gì?

| Loại kiểm thử | Có thể kiểm chứng | Không thể kết luận từ riêng kiểm thử này |
| --- | --- | --- |
| `TestDriver.setInitialDelayMet()` | Work được cho phép vượt initial delay trong scheduler test. | Job thực chạy chính xác sau 10 phút wall-clock trên Android thật. |
| `TestDriver.setAllConstraintsMet()` | Logic code nhận thời điểm constraints đủ và Worker được phép thực thi trong test. | Doze/standby/quota của hệ thống thật sẽ xử lý giống scheduler test. |
| Unit test Worker/use case bằng fake Room/API | Mapping `Result.success/retry/failure`, ACK/outbox, xử lý lỗi. | WorkRequest cũ tự sống qua reboot. |
| Room in-memory | Câu SQL/transaction trong test. | Dữ liệu vẫn còn sau reboot, vì DB in-memory sẽ mất khi process kết thúc. |
| Room on-disk + reboot thật | Dữ liệu persisted và lịch công việc được phục hồi. | Mọi loại thiết bị/OEM có cùng độ trễ chính xác. |

**Lỗi suy luận phổ biến:** “TestDriver đã chạy thành công” không đủ để báo rằng đã kiểm thử **khởi động lại thiết bị**. Reboot thực phải được kiểm tra qua emulator/thiết bị với database **on-disk** và WorkManager có lịch đã enqueue trước reboot. Dùng Room in-memory cho bài test đơn vị là hợp lý, nhưng **không dùng** nó để kết luận dữ liệu vẫn sống qua process death.

### 10.3. Test business state khác test scheduler

Trong test Worker đồng bộ:

- Giả API trả HTTP 503: bảo đảm outbox còn và Worker quyết định retry, không xóa note.
- Giả API trả 401 không thể refresh: lưu trạng thái cần đăng nhập và kết thúc lượt worker, không auto retry vô hạn.
- Giả backend ACK `op-101`: Room ghi ACK đúng revision và đóng operation.
- Giả người dùng sửa revision mới trước khi ACK cũ: bảo đảm bản mới chưa được xác nhận vẫn còn.

Các ca này có thể chạy **không cần reboot** và nên được thực hiện trước test end-to-end. Sau đó test reboot tập trung vào **tính bền và khả năng phục hồi lịch** thay vì cố kiểm tra cùng lúc mọi logic API.

## 11. Quan sát và ghi log an toàn khi hệ thống thực sự trì hoãn

Không nên chỉ dựa vào một dòng `Log.d("Worker started")`: log có thể bị xóa/ghi đè khi reboot, app bị hủy hoặc thiết bị quá nhiều log. Nên có **dữ liệu chẩn đoán bền vững** hoặc một hệ thống test host có thể thu thập mốc trước/sau.

### 11.1. Mẫu nhật ký thí nghiệm nên ghi

| Trường | Mục đích |
| --- | --- |
| `experimentId` | Tách mỗi ca thử độc lập. |
| `workRequestId` và `uniqueWorkName` | Chứng minh đang quan sát **cùng công việc**, không phải request được enqueue lại sau boot. |
| Android API level, loại thiết bị/emulator | So sánh kết quả trên nhiều môi trường. |
| Thời điểm enqueue (UTC), độ trễ yêu cầu | Xác định mốc đủ điều kiện sớm nhất. |
| Thời điểm reboot và thời điểm mở khóa | Biết device/storage khi nào sẵn sàng. |
| Các constraints và trạng thái thực tế | Phân biệt chờ mạng/sạc với chờ quota/scheduler. |
| `WorkInfo.State`, `runAttemptCount` | Quan sát quá trình lập lịch, retry và kết quả của request. |
| `ProbeRunEntity.startedAtWallClockMs` | Bằng chứng Worker **đã thật sự chạy**. |
| Mốc ACK operation nếu test đồng bộ thật | Phân biệt Worker hoàn thành với server đã xác nhận. |
| Chính sách pin/Doze/standby | Giải thích sự khác nhau giữa ca thử. |

Không ghi nguyên payload ghi chú, access token, refresh token, URI tệp hoặc thông tin người dùng nhạy cảm vào log chẩn đoán. Dùng ID thử nghiệm giả lập và tài khoản test; khi hỗ trợ sản phẩm thật, chỉ thu metric cần thiết theo chính sách riêng tư.

### 11.2. Diễn giải các tình huống sau reboot

**Trường hợp 1 — Work còn ENQUEUED:** có thể vì chưa hết initial delay, constraints chưa thỏa, scheduler đang trì hoãn, hoặc ứng dụng đang chịu giới hạn nền. Kiểm tra mốc/điều kiện thay vì lập tức gán lỗi “WorkManager không chạy”.

**Trường hợp 2 — Work đã SUCCEEDED nhưng Room probe rỗng:** cần xem có đang đọc **đúng database/experimentId**, có Worker test thật hay một WorkRequest khác được chạy, và kết quả Room đã commit trước khi Worker return success hay chưa. Đối với `RebootProbeWorker` đã viết, trả success chỉ sau khi Room insert hoàn tất; nếu quan sát không nhất quán, cần điều tra đúng công việc và môi trường.

**Trường hợp 3 — Room probe có nhiều dòng:** kiểm tra nhiều attempt/retry, unique names bị trùng, người dùng bấm enqueue nhiều lần, hoặc Worker bị thực thi lại sau một trạng thái không chắc chắn. Không tự xóa các dòng “thừa” trước khi hiểu nguyên nhân.

**Trường hợp 4 — Không thấy WorkInfo gốc:** kiểm tra UUID/unique name, app data đã bị xóa hay chưa, một request trước đó bị cancel/replace/hoàn tất, WorkManager pruning policy và hành động test. Lịch sử WorkInfo **không nhất thiết được giữ mãi mãi** sau khi terminal/pruned; dùng chứng cứ bền từ Room probe và mốc test để tránh suy luận sai.

**Trường hợp 5 — Worker chỉ chạy sau khi mở Activity:** kiểm tra logic enqueue/reconcile ở lúc app khởi động, điều kiện storage sau reboot và ràng buộc nền/OEM; không gọi đó là “chắc chắn WorkManager mất khả năng reboot” chỉ vì một lần đo. Lặp lại trên thiết bị khác hoặc loại bỏ trigger UI trong môi trường kiểm soát.

### 11.3. Không dùng WorkInfo để thay domain ACK

Ví dụ sync của account A có ba operations: op-101 đã ACK, op-102 chờ đăng nhập lại, op-103 đang offline. Worker có thể hoàn tất nhiệm vụ “xử lý mọi operation runnable” và trả success, nhưng UI **không được** hiển thị “3/3 ghi chú đã đồng bộ”.

Hãy dùng Room để đếm `ACKED/PENDING/WAITING_AUTH` và chỉ tuyên bố operation đã được server xác nhận khi có ACK bền. Điều này đặc biệt quan trọng sau reboot: một WorkRequest bị scheduling chậm **không làm mất** bản nháp, còn một WorkRequest được hoàn tất **không tự bảo đảm** mọi thay đổi đã lên máy chủ.

## 12. Cách đọc kết quả thử nghiệm: tiêu chí PASS/FAIL có thể kiểm chứng

### 12.1. Phát biểu đúng cho bài reboot

Khi một test có work được enqueue trước reboot và chưa hoàn tất:

**PASS về tính bền** nếu sau reboot có bằng chứng rằng:

1. Dữ liệu Room ứng dụng (note/outbox hoặc probe history) vẫn tồn tại trên đĩa.
2. WorkManager tiếp tục quản lý **công việc đã được chấp nhận trước reboot**; không cần Activity tự tạo WorkRequest khác chỉ để che giấu mất lịch.
3. Work không chạy trái với các điều kiện bắt buộc đã định nghĩa trong test.
4. Khi đủ điều kiện và hệ thống cho phép, Worker được thực thi; nếu test yêu cầu backend, kết quả ACK cũng được kiểm chứng riêng.
5. Không mất hoặc đồng bộ nhân đôi thao tác nghiệp vụ khi nhiều lần thực thi có thể xảy ra.

**Không nên đặt tiêu chí PASS là** “Worker phải chạy ngay sau khi boot hoàn tất” hoặc “phải chạy chính xác sau 10 phút”. Hai câu đó hứa hẹn thời gian mà WorkManager không cung cấp.

### 12.2. Một số FAIL cần phân loại trước khi sửa

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
| --- | --- | --- |
| Work thực sự biến mất sau reboot nhưng app data còn. | Hủy/replace, sai ID, cấu hình/initialization, scheduler issue, restore/migration. | Kiểm tra unique name, WorkManager DB và thay đổi app tại boot. |
| Work không chạy khi tắt mạng. | Constraint CONNECTED chưa thỏa. | Đây có thể **đúng kỳ vọng**; bật mạng và kiểm tra lại. |
| Work không chạy trong Doze. | Hệ thống trì hoãn. | Có thể đúng; quan sát maintenance windows/giới hạn và trạng thái sau khi thoát Doze. |
| Work chạy trước khi đủ initial delay. | App enqueue request khác, dữ liệu mốc sai, clock bị chỉnh, cấu hình delay sai. | Đối chiếu exact WorkRequest ID và thời gian ghi nhận. |
| Work chạy hai lần, server nhận hai ghi chú giống nhau. | Thiếu idempotency hoặc create request thay đổi ID qua retry. | Kiểm tra operationId, ACK transaction và backend dedup. |
| Work RUNNING rồi quay ENQUEUED. | Constraint thay đổi, dừng hệ thống, retry/stop, app bị kill. | Kiểm tra stop reason nếu API hỗ trợ, log/test event; không mặc định bug. |
| Work SUCCEEDED nhưng còn outbox pending. | Worker chỉ drain một phần, chờ auth, race enqueue/KEEP. | Reconciliation, domain state, dependency và tiêu chí “success” của Worker. |
| Sau force-stop không chạy dù đã đủ delay. | Package đang stopped. | Mở lại ứng dụng để test recovery; không dùng force-stop thay reboot. |
| Sau reboot không mở được Room trước unlock. | Storage mã hóa theo credential. | Đo lại sau mở khóa, không tự thay đổi sang Device Protected Storage khi chưa có yêu cầu/sửa kiến trúc an toàn. |

### 12.3. Khi kết quả không chắc chắn, không tự tuyên bố pass

Một thử nghiệm không thu thập được WorkRequest ID trước reboot hoặc đã để logic UI enqueue lại sau boot **không đủ bằng chứng** về việc WorkManager đã phục hồi công việc ban đầu. Ghi trạng thái **INCONCLUSIVE** cho phép đo đó, sửa thiết kế phép thử rồi chạy lại. Điều này tốt hơn kết luận sai từ một ảnh chụp trạng thái cuối.

## 13. Những lỗi thiết kế và kiểm thử thường gặp

| Sai lầm | Hậu quả | Cách sửa/kiểm tra |
| --- | --- | --- |
| Coi `initialDelay=10 phút` là “phải chạy đúng phút 10”. | Test flake vì JobScheduler/Doze/constraints. | Chỉ đo mốc eligible sớm nhất và thời điểm chạy thực; không đặt SLA không được bảo đảm. |
| Reboot xong bấm enqueue lại rồi kết luận work cũ được phục hồi. | Không chứng minh WorkSpec sống qua reboot. | Lưu/capture WorkRequest ID trước reboot và đối chiếu cùng unique name/ID sau. |
| Dùng Room in-memory để chứng minh bền qua reboot. | Database biến mất cùng process. | Với reboot thực dùng Room on-disk và dữ liệu test riêng. |
| Chỉ dùng Logcat làm bằng chứng. | Log có thể mất sau reboot; không nhận diện run nào. | Ghi ProbeRun bền hoặc log từ host có mốc và ID. |
| Đóng Activity để thay cho reboot. | Chỉ kiểm tra UI lifecycle. | Phân biệt rõ các biến cố và thực hiện reboot thật cho ca reboot. |
| Dùng `force-stop` để mô phỏng low-memory kill. | Force-stop hạn chế tự chạy nền. | Test kill do hệ thống và recovery sau force-stop thành hai ca khác nhau. |
| Không mở khóa sau reboot nhưng kỳ vọng đọc credential-encrypted Room. | Database chưa khả dụng trong giai đoạn trước unlock. | Ghi mốc unlock và test sau unlock trừ khi thiết kế direct boot chuyên biệt. |
| Tắt Wi-Fi nhưng vẫn có mobile data. | Constraint CONNECTED vẫn có thể thỏa. | Kiểm tra connectivity thực tế của thiết bị test. |
| Bật mạng và kỳ vọng work chạy ngay. | Android có thể trì hoãn theo quotas/pin. | Quan sát WorkInfo, Doze/standby và đủ điều kiện; không ép deadline sai. |
| Bỏ qua việc WorkManager có chain `BLOCKED` bởi prerequisite. | Chẩn đoán nhầm thành chờ network. | Đọc trạng thái chain và các work tiền nhiệm. |
| Re-enqueue WorkRequest từ thân Composable. | Recomposition gây enqueue lặp/nhiễu thí nghiệm. | Đưa side effect scheduling vào use case, có unique policy. |
| Dùng `ExistingWorkPolicy.REPLACE` trong phép đo nhưng quên ghi nhận. | Hủy work gốc rồi theo dõi work mới. | Chọn KEEP/ID riêng và xác nhận policy từng ca. |
| Cho rằng `KEEP` luôn xử lý mọi operation tạo thêm. | Race khi work cũ sắp kết thúc có thể bỏ tín hiệu enqueue. | Worker drain tới trạng thái ổn định và có reconciliation. |
| Worker giữ tham chiếu Activity/ViewModel/stream ở RAM. | Không thể khôi phục sau process death/reboot. | Đọc lại ID và dữ liệu bền từ Room/InputData. |
| Đưa cả ảnh/PDF lớn vào WorkManager `Data`. | Vượt kích thước dữ liệu; lưu trữ và truy cập khó an toàn. | InputData chỉ chứa ID nhỏ; nội dung trong Room/file riêng có chính sách. |
| Chỉ gọi `Result.retry()` cho mọi lỗi. | 401/422/conflict retry vô ích. | Phân loại transient, auth, validation, conflict; state chặn bền trong Room. |
| Đọc HTTP timeout là request chắc chắn chưa commit. | Retry không an toàn có thể tạo thay đổi trùng. | OperationId ổn định, backend idempotency/đối soát. |
| Đặt work `SUCCEEDED` bằng “đã đồng bộ hết” ở UI. | Có thể còn outbox chờ auth hoặc operation chưa ACK. | UI dựa trên Room ACK theo revision. |
| Xóa outbox ngay khi enqueue. | Reboot trước lần gửi làm mất ý định sync. | Chỉ đóng/xóa operation sau ACK bền. |
| Gửi operation của account A bằng phiên B sau reboot. | Rò dữ liệu hoặc bị 403, sai quyền. | Scope account/credential, backend authorization. |
| Cho rằng WorkManager đảm bảo exactly-once HTTP. | Process death/retry tạo nhiều attempt. | Idempotency và transaction ACK. |
| Không cleanup cấu hình Doze/pin sau test. | Ca test tiếp theo bị nhiễu, khó tái lập. | Gỡ mô phỏng và ghi môi trường, `battery reset` khi thích hợp. |
| Tuyên bố “tất cả thiết bị Android chạy như nhau” sau một emulator. | OEM/chính sách pin khác biệt. | Test trên nhiều API level/thiết bị phù hợp, ghi giới hạn. |
| Thiết kế foreground service tùy tiện để tránh scheduler. | Có thể vi phạm giới hạn nền/quy tắc hệ điều hành. | Chỉ dùng foreground/expedited khi nghiệp vụ và nền tảng thực sự phù hợp. |

## 14. Bài thực hành: reboot giữa lịch trì hoãn của sổ tay

**Đề bài.** Một ứng dụng sổ tay Android dùng Kotlin/Jetpack Compose. Người dùng `acct-A` đã sửa ghi chú `note-42` offline. Room có bản ghi `op-101` chưa được server ACK. Ứng dụng enqueue **một** `OneTimeWorkRequest` tên `sync-acct-A` (giả định test cung cấp ID `work-001`), với:

- `initialDelay = 10 phút`.
- `NetworkType.CONNECTED`.
- Backoff exponential cho lỗi tạm thời, với giá trị base chỉ mang tính cấu hình của ví dụ.
- Worker đọc `op-101` từ Room, dùng operationId làm idempotency key, rồi chỉ xóa/đóng operation sau ACK từ server.
- WorkSpec và Room dùng storage bền, app không tự enqueue work khác trong `Activity.onCreate()` khi chạy phép thử.

### 14.1. Ca A — Reboot trước hạn, mạng trở lại muộn

Các mốc thời gian trong cùng một ngày thử nghiệm, **không có sự kiện ngoài bảng**:

| Mốc | Sự kiện |
| --- | --- |
| 08:00 | Enqueue `work-001` khi thiết bị có mạng. |
| 08:03 | Reboot thiết bị trước khi hết initial delay. |
| 08:05 | Thiết bị boot xong và mở khóa, nhưng mạng đang tắt. |
| 08:10 | Đã đủ 10 phút kể từ lúc enqueue. |
| 08:28 | Bật lại kết nối mạng phù hợp. |
| 08:35 | Android cuối cùng cấp lịch chạy; Worker bắt đầu. |

**Câu hỏi:**

1. Mốc sớm nhất **có thể** bắt đầu do initial delay là lúc nào? Work có nên bắt đầu lúc 08:05 không?
2. Tại 08:10, vì sao work vẫn có thể ở `ENQUEUED` và không có ProbeRun?
3. Việc Worker chạy lúc 08:35 có tự chứng minh WorkManager bị lỗi do trễ 25 phút không?
4. Cần những bằng chứng nào để chứng minh đây là **work-001 được phục hồi** chứ không phải work-002 do Activity enqueue sau boot?
5. Nếu worker hoàn tất phần quét queue và WorkInfo báo `SUCCEEDED`, UI có được tự hiển thị “Đã đồng bộ mọi ghi chú” không?

### 14.2. Ca B — Reboot giữa lúc gửi HTTP

Đây là **ca độc lập** với A. Bắt đầu với Room có `op-101` chưa ACK, server version `"v7"`. Worker đã được hệ thống chạy và gửi:

```http
PATCH /v1/notes/note-42 HTTP/1.1
Authorization: Bearer <access-token-for-acct-A>
If-Match: "v7"
Idempotency-Key: op-101
Content-Type: application/json

{"title":"Lịch họp tuần tới"}
```

Server đã **commit** và tạo version `"v8"`, nhưng thiết bị reboot trước khi ACK được lưu vào Room.

**Câu hỏi:**

1. Sau reboot, outbox có nên còn `op-101` không? Tại sao?
2. WorkManager có bảo đảm HTTP chỉ phát **một lần** không?
3. Lần retry cần giữ những gì? Vì sao không được đổi `Idempotency-Key` thành `op-102`?
4. Backend phải trả kết quả/đối soát thế nào để client biết request đã commit, thay vì nhầm HTTP 412 là conflict mới?
5. Nếu sau lần retry Room ghi ACK v8, những thao tác nào cần được thực hiện trong cùng transaction?

### 14.3. Ca C — Hệ thống trì hoãn vì pin và Doze

Trong một thí nghiệm **độc lập**, một work khác đã đủ initial delay và có `CONNECTED`, nhưng thiết bị đang trong Doze và app bị hạn chế nền. Worker chưa bắt đầu.

**Câu hỏi:**

1. Có đủ cơ sở gọi đây là lỗi không thực thi công việc không?
2. Nêu ít nhất ba chỉ số/mốc cần thu thập trước khi kết luận scheduler có bất thường.
3. Nếu người dùng bật màn hình và thoát Doze, có thể bảo đảm Worker chạy đúng trong 5 giây tiếp theo không?
4. Nên dùng TestDriver hay reboot thật để xác minh ảnh hưởng thật của Doze? Vì sao?
5. Nếu worker bị dừng giữa lúc mạng mất, outbox phải có tính chất gì để lần chạy sau không làm mất bản nháp?

### 14.4. Ca D — Force-stop không giống reboot

Trong thí nghiệm riêng khác, người kiểm thử chạy `adb shell am force-stop com.example.notes` rồi để máy không mở lại app. Có WorkRequest trước đó đang chờ.

**Câu hỏi:**

1. Có được dùng ca này thay thế kiểm thử reboot không?
2. Tại sao việc work chưa chạy khi package ở trạng thái stopped chưa chứng minh WorkManager mất work?
3. Sau khi người dùng mở app, nên kiểm tra WorkInfo, Room và reconciliation thế nào để phát hiện work cần được phục hồi?
4. Nếu app đang chờ user đăng nhập lại, có nên tự requeue mọi operation chỉ vì ứng dụng đã được mở lại không?

### 14.5. Gợi ý tự đối chiếu

| Câu hỏi | Kết quả cần đạt |
| --- | --- |
| A — Mốc initial delay | Sớm nhất khoảng **08:10**; reboot lúc 08:03 không phải lệnh chạy tức thì. |
| A — 08:10 vẫn ENQUEUED | Mạng còn tắt, CONNECTED constraint chưa thỏa; kể cả thỏa còn có lịch hệ thống. |
| A — Chạy lúc 08:35 | Có thể hoàn toàn hợp lệ; WorkManager không hứa chạy đúng giờ. |
| A — Chứng minh phục hồi | Đối chiếu **work-001/unique name gốc**, thông tin trước/sau boot và Room probe, không enqueue lại. |
| A — SUCCEEDED | Chỉ kết luận WorkRequest hoàn tất; ACK của từng operation kiểm tra ở Room/backend. |
| B — Sau server commit nhưng Room chưa ACK | Outbox vẫn còn, là bằng chứng phải đối soát, không tự xóa. |
| B — Retry | Giữ **operationId=op-101**, payload và baseVersion, backend idempotency trả lại kết quả đã commit v8. |
| B — Commit ACK | Ghi serverVersion/ackRevision và đóng đúng operation trong cùng transaction, không mất sửa đổi mới. |
| C — Doze | Có thể trì hoãn hợp lệ; không đặt deadline “5 giây” không được bảo đảm. |
| C — TestDriver | Chỉ kiểm tra logic scheduler **mô phỏng**, không tái hiện Doze thật. |
| D — Force-stop | Khác reboot/kill process; chỉ đánh giá phục hồi sau khi app được mở lại theo đúng chính sách Android. |
| D — Chờ đăng nhập | Không tự chuyển WAITING_AUTH sang PENDING chỉ vì mở app. |

### 14.6. Bài tập thêm: thiết kế báo cáo một lần đo

Tạo một bản ghi kết quả theo mẫu:

```text
ExperimentId: boot-001
Android API / Device: [ghi từ thiết bị thử]
WorkRequest ID: [ID trước reboot]
Unique name: reboot-probe-boot-001
Enqueued at (UTC): [mốc]
Initial delay: 10 phút
Constraints: CONNECTED
Reboot started/finished: [mốc thực tế]
User unlock: [mốc nếu cần]
Network available: [mốc]
Observed WorkInfo states: [state + mốc]
ProbeRun persisted: [yes/no; workId; thời điểm]
Backend ACK (nếu sync thật): [operationId + version]
Actual result: [mô tả dữ kiện]
Verdict: PASS / FAIL / INCONCLUSIVE
Reason: [dựa trên bằng chứng, không suy đoán]
```

Người học chỉ điền **những gì thật sự quan sát được**. Nếu không có ID gốc, không biết mạng có tắt hoàn toàn hay đã vô tình enqueue request mới, nên chọn `INCONCLUSIVE` và sửa test.

## 15. Checklist triển khai và kiểm thử trước khi phát hành

1. **Chọn WorkManager đúng mục đích:** công việc có thể trì hoãn, không cần SLA thời điểm exact-time; nếu nghiệp vụ cần hành động tức thời, dùng kiến trúc phù hợp và vẫn giữ dữ liệu bền.
2. **Ghi nguồn dữ liệu trước:** thay đổi note và outbox commit cùng Room transaction rồi mới enqueue công việc.
3. **Định danh công việc:** dùng unique work theo phạm vi nghiệp vụ/tài khoản; đảm bảo enqueue lặp không tạo tác dụng phụ không mong muốn.
4. **Không phụ thuộc RAM/UI:** Worker đọc Room/InputData ID khi chạy lại; không giữ Activity/stream/draft chưa commit.
5. **Constraints có ý nghĩa:** mạng, sạc, pin, storage chỉ khi cần; hiểu điều kiện thỏa không bảo đảm chạy ngay.
6. **Backoff và phân loại lỗi:** retry các lỗi tạm, dừng khi cần đăng nhập/sửa/hòa giải; không busy loop hay retry 401/422 mãi.
7. **Idempotency và ACK:** retry cùng operation ID/payload/base; chỉ ghi xác nhận theo response đã commit; không xóa pending sớm.
8. **Reconciliation:** sau app restart hoặc enqueue bị gián đoạn, quét outbox đúng account và lên lịch lại khi hợp lệ; không unblock các operation cần user.
9. **Quan sát đáng tin:** WorkInfo + bản ghi Room probe + backend ACK; không dựa duy nhất vào logcat hay UI spinner.
10. **Thử nhiều biến cố:** đóng Activity, process kill, force-stop, reboot, mạng mất, pin/Doze, backoff và đổi account là **những ca riêng**.
11. **Không đòi thời gian chính xác:** test dựa trên ranh giới eligible, constraints, lịch sử thực thi và sự kiện cuối; chấp nhận chậm do scheduler.
12. **Kiểm tra trên thiết bị:** TestDriver kiểm tra logic, còn reboot và Doze cần kiểm chứng ở môi trường Android thật với dữ liệu on-disk.
13. **Bảo vệ quá trình nâng cấp:** schema Room/migration phải giữ outbox và trạng thái ACK; gỡ hoặc xóa dữ liệu app không phải trường hợp reboot.
14. **Ghi nhận kết quả đúng bằng chứng:** khi thiếu dữ kiện, báo INCONCLUSIVE chứ không đánh giá PASS chỉ vì app vẫn hiển thị ghi chú.

**Kết luận:** WorkManager giúp Android **ghi nhớ và khôi phục những công việc nền phù hợp** qua các biến cố như process death hoặc khởi động lại thiết bị, nhưng hệ thống vẫn có quyền **trì hoãn thời điểm thực thi** theo ràng buộc, pin, Doze và chính sách lịch. Một bài test tốt phải chứng minh **cùng một công việc từ trước reboot** vẫn được quản lý, có dấu vết thực thi bền, không chạy trái điều kiện và không làm mất hay gửi trùng thay đổi ngoại tuyến. Kết hợp Room outbox, operationId/idempotency, WorkInfo, probe trên đĩa và thử nghiệm thực tế sẽ giúp ứng dụng Android đồng bộ an toàn mà không hứa hẹn thời gian chạy mà nền tảng không bảo đảm.
