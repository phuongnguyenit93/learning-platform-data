# Phân biệt hủy coroutine với hoàn tác yêu cầu đã gửi

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, một `ViewModel` có thể khởi chạy coroutine để gửi ghi chú lên máy chủ, lưu dữ liệu qua Room hoặc thực hiện đồng bộ bằng WorkManager. Khi người dùng rời màn hình, `viewModelScope` có thể bị hủy; khi hết thời gian chờ, `withTimeout` cũng yêu cầu hủy công việc đang thực hiện. Tuy vậy, **hủy coroutine trên thiết bị không đồng nghĩa với hoàn tác thao tác mà máy chủ đã nhận**.

Bài học thuộc chương **Coroutine** này phân tích ranh giới giữa *hủy việc chờ/kết quả ở client* và *đảo ngược một thay đổi nghiệp vụ đã được chấp nhận*. Bạn sẽ luyện cách nhận diện trạng thái kết quả chưa rõ, thiết kế yêu cầu chống gửi trùng, tổ chức luồng ViewModel → Repository → Room/WorkManager và kiểm thử khi kết nối bị gián đoạn.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích `Job.cancel()`, `cancelAndJoin()`, `CancellationException` và tính hợp tác của coroutine cancellation.
2. Phân biệt **ngừng tác vụ cục bộ**, **hủy yêu cầu mạng đang chờ** và **hoàn tác thay đổi ở máy chủ**.
3. Nhận ra tình huống đã gửi yêu cầu nhưng không nhận được phản hồi, khi đó kết quả có thể là **chưa xác định**.
4. Thiết kế `operationId`/idempotency key, lưu trạng thái chờ và đối soát trước khi gửi lại.
5. Dùng ViewModel, Room và WorkManager đúng vai trò khi xử lý công việc quan trọng hoặc khi mất mạng.

## 2. Coroutine cancellation thực sự làm gì?

Một coroutine chạy trong `CoroutineScope` được quản lý bởi `Job`. Khi gọi `cancel()` trên `Job` hoặc scope cha, Kotlin Coroutines đánh dấu công việc là đang bị hủy và yêu cầu các điểm tạm dừng có hỗ trợ cancellation dừng thực thi. Với cấu trúc cha–con thông thường, hủy `Job` cha cũng hủy các coroutine con.

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

suspend fun observeCancellation(scope: CoroutineScope) {
    val job: Job = scope.launch {
        repeat(10) { step ->
            delay(500) // điểm suspend có hỗ trợ cancellation
            println("Bước $step")
        }
    }

    delay(800)
    job.cancelAndJoin()
    println("Coroutine đã kết thúc sau yêu cầu hủy")
}
```

Ở ví dụ trên, `delay` phản ứng với cancellation và `cancelAndJoin()` đợi `Job` kết thúc. Nhưng nếu coroutine trước đó đã ghi thành công vào Room hoặc đã gửi yêu cầu thay đổi dữ liệu đến máy chủ, **những tác động đã xảy ra không tự biến mất**.

Các điểm cần ghi nhớ:

- **Hủy là hợp tác (*cooperative*):** suspend function hỗ trợ hủy thường ném `CancellationException`. Vòng lặp tính toán hoặc API blocking không kiểm tra cancellation có thể tiếp tục chạy; khi tự viết vòng lặp dài cần kiểm tra `isActive`, `ensureActive()` hoặc gọi các điểm suspend phù hợp.
- `cancel()` là **yêu cầu hủy**, không phải lệnh tua ngược mọi hành động đã thực hiện; `cancelAndJoin()` chờ kết thúc phần công việc cục bộ, không chờ máy chủ hoàn tác.
- `withTimeout(...)` hủy khối coroutine khi quá hạn và có thể ném `TimeoutCancellationException` (một dạng `CancellationException`). Timeout không chứng minh máy chủ chưa xử lý yêu cầu.
- Không được nuốt `CancellationException` trong `catch (Exception)` rồi tiếp tục cập nhật UI như một lỗi bình thường. Khi bắt ngoại lệ rộng, cần nhận diện và **ném lại `CancellationException`**.
- `finally` có thể dùng để giải phóng tài nguyên. Nếu việc dọn dẹp thật sự phải suspend, chỉ dùng `withContext(NonCancellable)` cho đoạn dọn dẹp ngắn có kiểm soát, không biến nó thành cách ép một thao tác mạng nghiệp vụ tiếp tục bất chấp cancellation.

Ví dụ kiểm tra trạng thái khi làm việc nặng mà không có điểm suspend:

```kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

suspend fun processLargeBatch(items: List<String>) {
    for (item in items) {
        currentCoroutineContext().ensureActive()
        // Xử lý CPU cho từng item; không có tác động ngoài minh họa.
        item.hashCode()
    }
}
```

**Phạm vi tác động:** cancellation điều khiển *cách coroutine tiếp tục thực thi*. Nó không mặc định tạo transaction để hoàn tác mọi hệ thống mà coroutine đã gọi, nhất là hệ thống từ xa.

## 3. Một yêu cầu mạng có hai vòng đời độc lập

Giả sử người dùng nhấn **Lưu ghi chú**. Ứng dụng tạo yêu cầu `POST /notes`; API trả về mã ghi chú khi thành công. Xét dòng thời gian sau:

```text
Thời điểm       Android app / coroutine           Máy chủ
---------------------------------------------------------------------
t0              Gửi POST /notes  ----------------> Nhận yêu cầu
t1              Đang chờ phản hồi                  Kiểm tra dữ liệu
t2              Người dùng rời màn hình            Lưu ghi chú thành công
t3              viewModelScope bị hủy              Ghi nhận kết quả
t4              HTTP call có thể bị ngắt <-------X Phản hồi không tới app
```

Ở thời điểm `t4`, client không nhìn thấy phản hồi thành công. Nhưng máy chủ đã có thể hoàn tất ghi dữ liệu. **Không nhận được phản hồi ≠ máy chủ chưa xử lý**. Đó là một trường hợp *outcome unknown* (kết quả chưa xác định từ góc nhìn client).

Khi một thư viện HTTP như Retrofit với OkHttp hỗ trợ hủy lời gọi đang chờ, cancellation thường có thể được truyền xuống lời gọi HTTP ở phía client. Điều này giúp giải phóng kết nối hoặc ngừng chờ, **không bảo đảm gói tin chưa được gửi hay máy chủ sẽ dừng/rollback nghiệp vụ**. Khả năng ngắt I/O cụ thể tùy thư viện, thời điểm và đường xử lý.

| Tình huống | Client biết chắc điều gì? | Chưa thể kết luận điều gì? |
| --- | --- | --- |
| Coroutine bị hủy **trước khi bắt đầu gửi** yêu cầu và có bằng chứng chưa gửi | Phần việc được kiểm soát bởi coroutine dừng trước thao tác gửi. | Không suy rộng cho yêu cầu đã gửi trước đó hoặc cho nguồn khác. |
| Coroutine bị hủy **khi đang chờ phản hồi** | Client ngừng chờ hoặc có thể ngắt local HTTP call. | Máy chủ đã nhận/commit chưa. |
| Lệnh `POST` trả phản hồi thành công hợp lệ | Theo hợp đồng API, máy chủ đã xác nhận xử lý. | Không mặc nhiên bảo đảm các quy trình bất đồng bộ tiếp theo đã hoàn tất nếu API không cam kết. |
| Mạng đứt hoặc timeout sau khi gửi | Client không có kết quả cuối cùng đáng tin cậy. | Không thể tự khẳng định đã thất bại hay có thể gửi lại như thao tác mới. |
| API trả trạng thái từ chối rõ ràng | Có thể kết luận dựa vào **hợp đồng API** và nội dung phản hồi. | Không được suy rằng mọi mã lỗi đều bảo đảm chưa có side effect; cần xem đặc tả backend. |

Không nên dùng thông báo **“Lưu thất bại”** chỉ vì `IOException` hoặc timeout. Với yêu cầu đã có thể gửi đi, trạng thái phù hợp thường là **“Chưa xác định được kết quả; đang kiểm tra”**.

## 4. Hủy công việc khác hoàn tác nghiệp vụ

Ba hành động sau có tên gần giống nhau nhưng thuộc các lớp trách nhiệm khác nhau:

| Hành động | Thực hiện ở đâu? | Tác dụng | Ví dụ |
| --- | --- | --- | --- |
| **Hủy coroutine** | Kotlin runtime, trong ứng dụng | Yêu cầu dừng luồng xử lý cục bộ có hỗ trợ cancellation. | `viewModelScope` bị clear khi destination bị loại khỏi back stack. |
| **Hủy lời gọi HTTP** | HTTP client/transport | Cố ngừng truyền hoặc đợi phản hồi, tùy trạng thái của call. | Retrofit/OkHttp hủy request đang chờ. |
| **Hoàn tác nghiệp vụ** | Hệ thống sở hữu dữ liệu và quy tắc nghiệp vụ | Tạo hành động có chủ đích để đảo ngược/tương đương điều chỉnh tác động đã commit, nếu được phép. | Gọi API **xóa ghi chú vừa tạo**, hoặc chuyển bản ghi sang trạng thái hủy theo hợp đồng server. |

Ví dụ khác: nếu thao tác chuyển tiền đã được máy chủ chấp nhận, đóng màn hình hoặc hủy coroutine trên điện thoại không được xem là “hủy chuyển tiền”. Chỉ dịch vụ có thẩm quyền và quy trình nghiệp vụ tương ứng mới có thể thực hiện hoàn tác/điều chỉnh; việc này có thể không khả dụng hoặc có điều kiện.

### 4.1. Với Room, transaction có quy tắc riêng

Một transaction Room có thể rollback những thay đổi **trong chính transaction chưa commit** khi xảy ra lỗi hoặc cancellation được truyền qua cơ chế transaction phù hợp. Tuy nhiên, một transaction **đã commit** không được tự động hoàn tác chỉ vì coroutine chứa nó bị hủy sau đó. Cũng không tồn tại transaction tự động xuyên qua cả **Room trên thiết bị** và **API ở máy chủ** chỉ vì chúng được gọi tuần tự trong một coroutine.

Giả sử ứng dụng làm:

```text
1. Room lưu ghi chú cục bộ       → commit thành công
2. Gửi POST đồng bộ lên server   → server nhận và có thể commit
3. Coroutine bị cancel          → local job dừng
```

Sau bước 3, dữ liệu local và server có thể vẫn tồn tại. Muốn giữ nhất quán phải thiết kế trạng thái đồng bộ, khả năng gửi lại, đối soát và/hoặc hành động bù trừ; cancellation không thay thế các cơ chế đó.

### 4.2. Hành động bù trừ (*compensating action*) không phải rollback miễn phí

Nếu sản phẩm cho phép “Hoàn tác tạo ghi chú”, ứng dụng có thể gọi API xóa ghi chú vừa tạo, nhưng đây là **một yêu cầu mới**. Nó có thể thất bại do mất mạng, quyền hạn, ghi chú đã bị sửa ở thiết bị khác hoặc ràng buộc nghiệp vụ. Backend cần cung cấp hợp đồng rõ ràng về quyền xóa/hủy, trạng thái hợp lệ và xử lý xung đột; đôi khi bù trừ là tạo sự kiện điều chỉnh thay vì xóa vật lý.

## 5. Idempotency key và đối soát khi không chắc yêu cầu đã thành công

Một giải pháp hữu ích là cấp **một mã thao tác ổn định (`operationId`)** cho mỗi ý định tạo ghi chú. Mỗi lần thử gửi lại **cùng thao tác**, client gửi lại cùng mã. Backend phải triển khai logic chống trùng và lưu kết quả theo khóa đó; chỉ thêm header vào request **không tự tạo ra tính idempotent**.

Giả sử hai lần gửi có cùng khóa `op-2026-001` và cùng nội dung ghi chú:

```text
Android                        Server có hỗ trợ idempotency
------------------------------------------------------------------
POST /notes [key=op-2026-001]  → Tạo ghi chú id=42, lưu kết quả theo key
    (phản hồi bị mất)            
POST /notes [key=op-2026-001]  → Nhận diện thao tác cũ, trả lại kết quả id=42
```

Kết quả mong muốn là **một ghi chú id=42**, dù client đã thử gửi hai lần. Để đạt được kết quả này, hệ thống cần quy ước:

1. **Tạo key một lần cho một ý định nghiệp vụ**, không phát key mới mỗi khi timeout/retry.
2. Lưu key đủ bền trên client, chẳng hạn cùng bản ghi **pending operation** trong Room, nếu thao tác phải sống qua process death.
3. Backend xác định phạm vi duy nhất (ví dụ theo tài khoản + key), kiểm tra nội dung lặp lại có khớp request ban đầu, lưu kết quả trong khoảng thời gian được công bố và xử lý đồng thời an toàn.
4. Chỉ dùng lại **cùng key cho cùng payload/ý định**. Người dùng chủ động tạo ghi chú thứ hai phải nhận key khác.
5. Nếu backend hỗ trợ truy vấn theo `operationId`, gọi API **đối soát trạng thái** trước khi tạo lại hành động có side effect. Endpoint và semantics phải do backend cung cấp, không phải chức năng mặc định của HTTP.

Một cách khác là backend cho phép client chọn ID duy nhất và dùng `PUT /notes/{clientNoteId}` để gửi biểu diễn đầy đủ của ghi chú. `PUT` được thiết kế có tính idempotent ở mức ý nghĩa HTTP đối với tài nguyên đích, nhưng ứng dụng vẫn phải xác minh hợp đồng backend, đặc biệt với side effect phụ như gửi thông báo. Không dùng kết luận “`POST` luôn không thể retry” hoặc “`PUT` chắc chắn không có tác động phụ trùng” như các quy tắc tuyệt đối.

**Khi không có hợp đồng chống trùng hoặc truy vấn đối soát:** kết quả sau timeout có thể phải được hiển thị là chưa rõ và cần quy trình xác minh. Tự động gửi lại `POST` tạo tài nguyên với key mới có thể tạo dữ liệu trùng.

## 6. Ví dụ Kotlin: ViewModel hủy nhưng kết quả yêu cầu vẫn có thể chưa rõ

Ví dụ dưới đây là mô hình API **giả định** cho tính năng tạo ghi chú. Để chạy được, dự án cần dependency Retrofit, Kotlin Coroutines và AndroidX Lifecycle phù hợp. Backend của ví dụ **phải triển khai idempotency** theo header `Idempotency-Key`; đây không phải một tính năng tự động mà Retrofit cung cấp.

### 6.1. Hợp đồng API và repository

```kotlin
// NotesApi.kt
package com.example.notes.data.remote

import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class CreateNoteBody(val text: String)
data class CreateNoteResponse(val noteId: String)

interface NotesApi {
    @POST("notes")
    suspend fun createNote(
        @Header("Idempotency-Key") operationId: String,
        @Body body: CreateNoteBody
    ): CreateNoteResponse
}
```

```kotlin
// NotesRepository.kt (rút gọn để tập trung vào cancellation)
package com.example.notes.data

import com.example.notes.data.remote.CreateNoteBody
import com.example.notes.data.remote.CreateNoteResponse
import com.example.notes.data.remote.NotesApi

class NotesRepository(private val api: NotesApi) {
    suspend fun createNote(operationId: String, text: String): CreateNoteResponse =
        api.createNote(operationId, CreateNoteBody(text))
}
```

Với phương thức `suspend` do Retrofit triển khai, không nhất thiết bọc thêm `withContext(Dispatchers.IO)` **chỉ để gọi HTTP bất đồng bộ**. `Dispatchers.IO` hữu ích khi cần chuyển một đoạn I/O *blocking* do bạn thực hiện sang dispatcher thích hợp; nó không biến thao tác gửi đi thành transaction có thể hoàn tác.

### 6.2. ViewModel xử lý cancellation khác lỗi mạng

```kotlin
// CreateNoteViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.NotesRepository
import java.io.IOException
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import retrofit2.HttpException

sealed interface SubmissionState {
    data object Idle : SubmissionState
    data class Sending(val operationId: String) : SubmissionState
    data class Saved(val noteId: String) : SubmissionState
    data class Unknown(val operationId: String) : SubmissionState
}

class CreateNoteViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val _state = MutableStateFlow<SubmissionState>(SubmissionState.Idle)
    val state: StateFlow<SubmissionState> = _state.asStateFlow()

    fun submit(text: String) {
        // Chỉ tạo ý định mới từ Idle; Unknown cần đối soát/retry cùng key.
        if (_state.value != SubmissionState.Idle) return

        // Key được sinh khi tạo ý định MỚI, không sinh lại khi retry ý định cũ.
        val operationId = UUID.randomUUID().toString()

        viewModelScope.launch {
            _state.value = SubmissionState.Sending(operationId)
            try {
                val response = repository.createNote(operationId, text)
                _state.value = SubmissionState.Saved(response.noteId)
            } catch (cancelled: CancellationException) {
                // Scope bị hủy: không đổi thành Saved/Failed và không nuốt cancel.
                throw cancelled
            } catch (network: IOException) {
                // Một HTTP client có thể báo IOException khi scope đã bị cancel.
                currentCoroutineContext().ensureActive()
                // Có thể request đã gửi, đã commit nhưng response không tới.
                _state.value = SubmissionState.Unknown(operationId)
            } catch (http: HttpException) {
                currentCoroutineContext().ensureActive()
                // Ví dụ chọn Unknown; API thực tế phải phân loại theo hợp đồng.
                _state.value = SubmissionState.Unknown(operationId)
            }
        }
    }
}
```

Ở ví dụ này, nếu mạng đứt sau khi gửi request, `Unknown(operationId)` thể hiện **không biết chắc server đã lưu hay chưa**. Nếu coroutine bị hủy do ViewModel bị clear, nó không cố cập nhật state cũ. Một request đã được server xử lý **không được tự hủy** khi ViewModel biến mất.

**Giới hạn có chủ đích của ví dụ:** `operationId` và trạng thái `Unknown` đang ở trong bộ nhớ ViewModel nên có thể mất khi process death. `submit()` chỉ biểu diễn **ý định tạo mới từ `Idle`**, không phải chức năng retry; sau `Unknown` phải đối soát hoặc retry với key cũ, còn sau `Saved` phải bắt đầu ý định tạo mới một cách tường minh. Với sản phẩm thật cần lưu key, payload và trạng thái trong Room trước khi bắt đầu gửi, rồi xây dựng chức năng retry/đối soát dùng **lại cùng key**. Cũng cần quyết định cách phục hồi trạng thái trong trường hợp có lỗi không thuộc `IOException`/`HttpException`, tránh để UI kẹt ở `Sending`.

Nếu cần bắt ngoại lệ rộng hơn, thứ tự xử lý phải đảm bảo cancellation không bị nuốt:

```kotlin
try {
    repository.createNote(operationId, text)
} catch (cancelled: CancellationException) {
    throw cancelled
} catch (other: Exception) {
    // Phân loại lỗi theo hợp đồng API và tình trạng request.
    // Không tự kết luận server chưa thực hiện thao tác.
}
```

Tùy HTTP client, thời điểm cancellation và loại lỗi có thể khác; việc **cần đối soát** đến từ trạng thái truyền thông/khả năng side effect của server, không chỉ từ tên ngoại lệ.

### 6.3. Vì sao `LaunchedEffect`/`collectLatest` không thích hợp để quản lý lệnh tạo dữ liệu cần bảo đảm?

Khi một `LaunchedEffect(key)` đổi key hoặc rời composition, coroutine gắn với effect bị hủy. Với Flow, `collectLatest` hủy phần xử lý giá trị trước khi giá trị mới đến. Đây là các cơ chế tốt cho **tìm kiếm, tải dữ liệu màn hình, tác vụ chỉ cần kết quả mới nhất**, nhưng nguy hiểm nếu đặt trực tiếp trong đó một yêu cầu **tạo đơn hàng/ghi chú** mà sản phẩm kỳ vọng được xử lý đến cùng.

```kotlin
// Phù hợp hơn cho truy vấn tìm kiếm thay đổi liên tục (không ghi dữ liệu):
searchQueries.collectLatest { query ->
    val results = repository.search(query)
    render(results)
}
```

Một thao tác người dùng chủ động nhấn **Lưu** nên có luồng sự kiện riêng, trạng thái bền vững hoặc cơ chế theo dõi riêng. Đừng “sửa” việc bị hủy bằng cách chuyển mọi lệnh tạo dữ liệu sang `GlobalScope`: tiến trình vẫn có thể bị hệ thống hủy và bạn mất quản lý vòng đời, lỗi cũng như khả năng retry.

## 7. Khi cần sống qua màn hình và mất mạng: Room + WorkManager

Đối với thao tác **phải hoàn thành hoặc được đối soát** dù người dùng rời màn hình, hãy coi đây là một **pending operation** độc lập với ViewModel:

```text
Người dùng nhấn Lưu
    ↓
Tạo operationId ổn định, lưu ghi chú + trạng thái PENDING trong Room
    ↓
Enqueue công việc đồng bộ bằng WorkManager
    ↓
Worker đọc bản ghi PENDING từ Room
    ↓
Đối soát hoặc gửi request với chính operationId đó
    ↓
Server xác nhận → cập nhật Room thành SYNCED
    ↓
Compose quan sát Flow từ Room để hiển thị trạng thái
```

Ưu điểm là việc đóng màn hình không làm mất ý định lưu/đồng bộ. Khi offline, WorkManager có thể chờ ràng buộc mạng; khi tiến trình bị hủy, yêu cầu công việc bền vững có thể được hệ thống lập lịch lại. Tuy nhiên, **WorkManager không phải giao thức giao dịch phân tán** và không bảo đảm một side effect ở server chỉ xảy ra một lần; kết hợp với **idempotency** mới hạn chế nguy cơ gửi trùng.

Ví dụ Worker minh họa, giả định repository đã biết cách đối soát trạng thái trước khi gửi lại:

```kotlin
// SyncNoteWorker.kt — minh họa cách xử lý kết quả, cần WorkerFactory/DI phù hợp.
class SyncNoteWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: PendingNotesRepository
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val operationId = inputData.getString("operationId")
            ?: return Result.failure()

        return try {
            when (repository.reconcileOrSubmit(operationId)) {
                SyncOutcome.Completed -> Result.success()
                SyncOutcome.StillPending -> Result.retry()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            Result.retry()
        }
    }
}

enum class SyncOutcome { Completed, StillPending }
```

`PendingNotesRepository` là giao diện minh họa do ứng dụng tự triển khai, với hợp đồng: đọc operation đã lưu, kiểm tra trạng thái server nếu có endpoint, dùng lại `operationId` khi gửi lại, ghi kết quả vào Room. Worker có constructor nhận repository nên cần **WorkerFactory/dependency injection** phù hợp; nếu không cấu hình, WorkManager mặc định không thể khởi tạo worker qua constructor này. Các kiểu `Context`, `WorkerParameters`, `CoroutineWorker`, `Result`, `CancellationException`, `IOException` phải được import từ Android/WorkManager/Kotlin tương ứng.

**Hủy WorkManager cũng không phải hoàn tác.** `cancelWorkById(...)` hoặc `cancelUniqueWork(...)` có thể đánh dấu/ngừng một worker trên thiết bị, nhưng request mà worker đã gửi có thể vẫn được server xử lý. `Result.retry()` chỉ thể hiện yêu cầu WorkManager thử lại theo chính sách; một worker đang bị stop không được bảo đảm sẽ dùng được giá trị `Result` vừa trả. Nếu nghiệp vụ cần hủy một thao tác đã thực hiện, backend phải cung cấp một **hành động hủy/bù trừ riêng**.

## 8. Tránh gửi trùng và hiển thị sai trạng thái

| Sai lầm | Hậu quả có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| Coi `CancellationException` là “đã rollback”. | Server có thể đã lưu dữ liệu dù coroutine kết thúc. | Tách trạng thái coroutine và trạng thái nghiệp vụ; đối soát khi cần. |
| Sau timeout, sinh UUID mới rồi gửi lại `POST /notes`. | Có thể tạo ghi chú trùng nếu request đầu đã commit. | Lưu và tái sử dụng `operationId` của cùng ý định; yêu cầu backend hỗ trợ deduplication. |
| Dùng `catch (Exception)` và nuốt `CancellationException`. | Coroutine không tuân thủ yêu cầu hủy, có thể cập nhật UI đã rời màn hình. | Bắt/rethrow cancellation trước khi xử lý lỗi khác. |
| Hiển thị “Lưu thất bại” ngay khi không nhận phản hồi. | Người dùng có thể gửi lại và tạo bản sao. | Phân biệt thất bại được xác nhận với kết quả chưa xác định. |
| Đặt thao tác POST quan trọng trong `collectLatest` theo input. | Giá trị mới hủy phần xử lý cũ nhưng request cũ có thể đã gửi. | Dùng luồng lệnh nghiệp vụ và cơ chế lưu pending riêng. |
| Giữ pending operation chỉ trong ViewModel. | Mất ý định xử lý khi process bị hủy. | Lưu payload/ID/trạng thái trong Room; đồng bộ bằng WorkManager. |
| Tin rằng WorkManager `cancel` sẽ xóa dữ liệu server. | Phần đã commit ở server vẫn tồn tại. | Thiết kế API hủy/hoàn tác có quyền hạn và kiểm tra kết quả. |
| Retry vô hạn mà không có giới hạn hay trạng thái theo dõi. | Có thể gây tải thừa, phản hồi chậm và lỗi khó chẩn đoán. | Sử dụng backoff phù hợp, xử lý lỗi vĩnh viễn, log correlation ID không lộ dữ liệu nhạy cảm. |

Khi nhiều thao tác thay đổi cùng một ghi chú, key chống trùng **không tự giải quyết xung đột thứ tự**. Ứng dụng còn cần cơ chế phiên bản/ETag, quy tắc merge hoặc chiến lược cập nhật có điều kiện theo hợp đồng server. Đây là vấn đề **concurrency và đồng bộ dữ liệu**, khác với việc cancellation đã xảy ra hay chưa.

## 9. Kiểm thử các cuộc đua thời điểm

Cần kiểm tra nhiều thời điểm khác nhau, bởi bài toán nằm ở **khoảng giữa gửi yêu cầu và nhận xác nhận**. Một backend thử nghiệm hoặc fake server có thể cố ý trì hoãn phản hồi và ghi dữ liệu vào kho riêng để quan sát kết quả.

| Ca kiểm thử | Cách tạo tình huống | Điều phải xác minh |
| --- | --- | --- |
| A — Hủy trước khi gửi | Chặn coroutine ở điểm suspend trước khi gọi API, sau đó cancel. | Không có request được gửi từ luồng này; coroutine dừng đúng cách. |
| B — Hủy khi server đang xử lý | Cho server nhận request, trì hoãn phản hồi; rời màn hình làm `viewModelScope` bị clear. | Client ngừng chờ nhưng server **có thể** lưu thành công; UI không tự kết luận rollback. |
| C — Mất phản hồi sau commit | Server lưu ghi chú rồi cố ý cắt kết nối trước phản hồi. | Client nhận trạng thái chưa rõ; đối soát hoặc retry cùng key không tạo ghi chú trùng. |
| D — Đổi màn hình trong lúc tìm kiếm | `collectLatest` phát query mới khi query trước chưa xong. | Kết quả tìm kiếm cũ bị bỏ qua; đây là tác vụ đọc có thể hủy hợp lý. |
| E — Process bị thu hồi sau khi enqueue | Lưu pending operation trong Room, lập lịch WorkManager, đưa app về nền. | Sau phục hồi, app vẫn biết operation nào chờ; worker có thể hoàn thành/retry theo ràng buộc. |
| F — Người dùng chọn Hoàn tác | Sau khi đã tạo ghi chú thành công, gọi API xóa/hủy được backend hỗ trợ. | Kết quả được xác nhận riêng; không coi việc cancel `Job` là đã xóa. |

Khi kiểm thử, ghi lại `operationId`, số lần thử gửi, phản hồi server, ID tài nguyên thực tế và trạng thái trong Room. Tránh ghi token, nội dung ghi chú nhạy cảm hoặc thông tin xác thực vào Logcat. Nếu dùng thiết bị thật/emulator, thay đổi mạng trong lúc đang gửi request và theo dõi kết quả trên hệ thống backend thử nghiệm.

## 10. Bài thực hành và tự đối chiếu

**Đề bài.** Ứng dụng Android ghi chú có màn hình Compose **Tạo ghi chú**, `CreateNoteViewModel` gửi `POST /notes` bằng Retrofit và một server có thể ghi dữ liệu trước khi trả phản hồi. Sau khi nhấn **Lưu**, người dùng rời màn hình bằng Back. Một lần chạy khác, thiết bị mất mạng ngay sau khi gửi request. Sản phẩm yêu cầu không tạo ghi chú trùng khi người dùng thử lại và cho phép đồng bộ sau khi offline.

1. Vẽ dòng thời gian gồm: client gửi request, server nhận, server commit, client bị cancel hoặc mất kết nối. Chỉ ra những bước sau đó client **không còn biết chắc**.
2. Nêu sự khác nhau giữa `Job.cancel()`, hủy HTTP call và thao tác “Hoàn tác tạo ghi chú” nếu backend có hỗ trợ.
3. Chỉ ra nhánh `catch` nào phải ném lại `CancellationException`; giải thích vì sao không nên hiện “Lưu thất bại” khi phản hồi bị mất sau khi request có thể đã gửi.
4. Đề xuất cấu trúc dữ liệu `PendingNoteOperation` lưu trong Room, tối thiểu gồm `operationId`, nội dung cần gửi, trạng thái và thông tin kết quả nếu có. Mô tả cách dùng WorkManager mà **không phát ID mới cho cùng thao tác**.
5. Viết kịch bản kiểm thử **server đã commit nhưng phản hồi bị mất**. Nêu điều kiện pass về số bản ghi server, trạng thái Room và thông báo UI.

### Gợi ý tự đối chiếu

| Nội dung | Kết quả mong đợi |
| --- | --- |
| Phạm vi cancellation | Dừng phần tiếp tục thực thi của coroutine; có thể hủy local HTTP call, không tự rollback máy chủ. |
| Trạng thái thiếu phản hồi | **Chưa xác định** cho đến khi API/cơ chế đối soát cung cấp kết quả tin cậy. |
| Hoàn tác | Một lệnh nghiệp vụ riêng (ví dụ xóa/hủy), có hợp đồng, quyền và kết quả xác nhận riêng. |
| Xử lý ngoại lệ | `CancellationException` được truyền tiếp; lỗi mạng sau khi gửi không đồng nhất với kết quả thất bại nghiệp vụ. |
| Chống gửi trùng | Lưu `operationId` ổn định trong Room; backend thực thi deduplication; retry chỉ dùng lại cùng key và payload. |
| Đồng bộ nền | WorkManager đọc pending state từ Room và thực hiện đối soát/retry theo ràng buộc mạng; cancel worker không có nghĩa server đã hoàn tác. |
| Kiểm tra thành công | Khi gửi lại cùng key, máy chủ chỉ có một ghi chú cho một ý định; client đồng bộ đúng ID và trạng thái sau khi nhận xác nhận. |

**Điểm cốt lõi:** cancellation trả lời câu hỏi **“coroutine còn tiếp tục chạy ở client không?”**, còn hoàn tác trả lời **“tác động đã xảy ra trong hệ thống nghiệp vụ có được đảo ngược không?”**. Giữa hai câu hỏi tồn tại mạng, tiến trình server, transaction và quy tắc nhất quán dữ liệu. Ứng dụng Kotlin/Compose đáng tin cậy phải quản lý từng phần đúng chỗ: coroutine cho vòng đời công việc cục bộ, Room cho trạng thái cần bền vững, WorkManager cho lịch thực thi nền và backend cho idempotency, đối soát hoặc bù trừ nghiệp vụ.
