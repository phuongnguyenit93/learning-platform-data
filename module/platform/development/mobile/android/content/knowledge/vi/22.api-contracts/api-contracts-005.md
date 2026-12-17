# Dùng mã lệnh làm khóa chống thực hiện trùng

> **Chương:** Hợp đồng API  
> **Ngữ cảnh:** Ứng dụng Android xây dựng bằng Kotlin và Jetpack Compose có thể tạo ghi chú ngoại tuyến, lưu bản nháp và gửi lệnh lên máy chủ khi mạng trở lại. ViewModel quản lý trạng thái màn hình, Room lưu dữ liệu và hàng đợi lệnh, WorkManager thực hiện gửi lại có kiểm soát. Khi HTTP timeout hoặc kết nối bị mất sau khi máy chủ đã nhận lệnh, việc retry thiếu cơ chế chống trùng có thể tạo **hai ghi chú, hai đơn hàng hoặc hai giao dịch** từ một ý định của người dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **timeout không chứng minh lệnh thất bại**, đặc biệt khi phản hồi bị mất sau khi server đã commit.
2. Phân biệt **mã lệnh (commandId)**, **khóa idempotency**, **ID tài nguyên**, **ID yêu cầu HTTP** và **mã theo dõi (trace/correlation ID)**.
3. Thiết kế hợp đồng API có trường hoặc header **Idempotency-Key**, gắn với một **ý định nghiệp vụ duy nhất**.
4. Tạo khóa một lần, lưu bền vững bằng Room và **sử dụng lại chính khóa đó** qua retry, thay đổi cấu hình, kết thúc process và WorkManager chạy lại.
5. Xác định phía server cần kiểm tra **khóa + chủ thể + loại lệnh + nội dung**, giữ kết quả đã xử lý và chặn hai lệnh đồng thời mang cùng khóa.
6. Phân loại phản hồi thành công, đang xử lý, lặp cùng nội dung, dùng lại khóa với nội dung khác, lỗi xác thực và lỗi mạng.
7. Viết các ca kiểm thử cho tình huống phản hồi bị mất, nhấn nút liên tiếp, hai request chạy đồng thời, offline/online và hết thời hạn giữ khóa.

**Kết quả cần đạt:** Một thao tác **“Tạo ghi chú”** có một mã lệnh ổn định, dù thiết bị gửi cùng yêu cầu nhiều lần do lỗi mạng. Máy chủ không tạo thêm ghi chú từ những lần gửi lại hợp lệ trong phạm vi bảo đảm đã công bố, và ứng dụng hiển thị chính xác trạng thái chưa biết kết quả thay vì coi timeout là thất bại chắc chắn.

## 2. Bài toán: máy chủ đã tạo ghi chú nhưng phản hồi biến mất

Giả sử người dùng bấm **Tạo ghi chú** lúc đang có kết nối không ổn định:

~~~text
Android                          Server
   │                               │
   │ POST /v1/notes                │
   │ {title, body}                 │
   ├──────────────────────────────►│
   │                               │ Tạo ghi chú #731
   │                               │ COMMIT thành công
   │           HTTP 201            │
   │◄- - - - - - - - - - - - - - -┤
   │         Phản hồi bị mất       │
   │                               │
   │ Client gặp timeout           │
   │                               │
   │ Retry POST /v1/notes          │
   ├──────────────────────────────►│
   │                               │ Tạo ghi chú #732 (!)
   │◄──────────────────────────────┤
   │                               │
   ▼                               ▼
Một lần nhấn nhưng có hai bản ghi!
~~~

Lỗi không nhất thiết do người dùng bấm hai lần. Mạng có thể đứt sau khi server hoàn thành. **Socket timeout**, **request timeout** và mất kết nối không đủ thông tin để kết luận server chưa thực thi.

Nếu mỗi lần retry lại được xem như **lệnh tạo mới**, nghiệp vụ tạo tài nguyên có thể bị thực hiện trùng.

Giải pháp là gắn **mã lệnh** vào ý định tạo ghi chú và yêu cầu server ghi nhận mã đó:

~~~text
POST /v1/notes
Idempotency-Key: 3d98d8a8-08a3-4c71-a0fa-89fe7a41eb74
{"title":"Học Android","body":"Ôn Room và WorkManager"}
~~~

Nếu client không nhận được phản hồi, lần retry **giữ nguyên Idempotency-Key và nội dung của cùng lệnh**.

~~~text
Lần gửi 1: commandId = K, body = A
       │
       ▼
Server tạo ghi chú #731, lưu kết quả cho K
       │
       └── Phản hồi bị mất

Lần gửi 2: commandId = K, body = A
       │
       ▼
Server nhận ra K đã hoàn tất
       │
       ▼
Trả lại kết quả #731, không tạo #732
~~~

**Mục tiêu là không thực hiện lại side effect nghiệp vụ**, chứ không phải ngăn mọi gói HTTP bị gửi trùng. Một HTTP request có thể đến máy chủ nhiều lần nhưng tương ứng **một thao tác nghiệp vụ đã chấp nhận**.

## 3. Mã lệnh là gì và khác những ID khác ra sao?

Trong bài này, **commandId** là định danh của **một ý định thay đổi trạng thái hệ thống**. Ví dụ, “người dùng yêu cầu tạo ghi chú với nội dung A”. Client tạo ID trước khi gửi, giữ nguyên ID đó khi retry.

| Loại ID | Ý nghĩa | Ví dụ | Có dùng làm khóa chống trùng không? |
| --- | --- | --- | --- |
| **commandId / Idempotency-Key** | Định danh một lệnh nghiệp vụ cụ thể. | UUID được tạo một lần khi người dùng xác nhận tạo. | **Có**, khi API/server có hợp đồng xử lý khóa. |
| **noteId** | Định danh ghi chú đã được tạo. | 731 | Không thay thế commandId cho lệnh tạo trước khi biết noteId. |
| **HTTP request ID** | Định danh một lượt HTTP cụ thể. | req-101, req-102 ở hai lần retry | Thường **khác nhau mỗi lượt**, không phải khóa chống trùng. |
| **Trace/Correlation ID** | Theo dõi một chuỗi tác vụ giữa client và các dịch vụ. | trace-abc | Phục vụ quan sát/log; không tự bảo đảm idempotency. |
| **WorkManager work ID** | Định danh một WorkRequest trong Android. | UUID của work request | Có thể giúp điều phối local, nhưng server không tự biết và không tự chống trùng. |
| **userId / tenantId** | Định danh chủ thể/không gian dữ liệu. | user-42 | Dùng để **scope** commandId và kiểm tra quyền, không thay commandId. |

Một lệnh có thể sinh ra một tài nguyên hoặc nhiều tác động nghiệp vụ. **ID của lệnh** và **ID tài nguyên kết quả** có vòng đời khác nhau.

### Một ý định, một khóa; ý định mới, khóa mới

Giả sử người dùng nhấn Tạo một lần, mạng lỗi rồi ứng dụng tự retry ba lần:

~~~text
Một ý định tạo ghi chú A:
  Gửi lần 1 → K1
  Retry lần 2 → K1
  Retry lần 3 → K1
  Retry sau mở lại app → K1
~~~

Sau đó người dùng **chủ động tạo một ghi chú mới**, dù vô tình nhập đúng cùng nội dung A:

~~~text
Ý định tạo ghi chú thứ hai:
  Gửi lần 1 → K2 (khác K1)
~~~

**Không suy ra khóa từ riêng nội dung ghi chú.** Hai ghi chú hợp pháp có thể có cùng tiêu đề và nội dung. Dùng hash của nội dung làm commandId sẽ chặn nhầm những lần tạo riêng biệt.

Một cách sinh commandId trên Android là **UUID.randomUUID().toString()**. UUID ngẫu nhiên giúp giảm nguy cơ trùng mã giữa nhiều thiết bị nhưng **không thay thế cơ chế ràng buộc duy nhất ở server**. Tạo UUID tại **thời điểm hình thành lệnh**, không phải ở interceptor HTTP chạy mỗi lần retry.

## 4. Idempotency là hợp đồng hai phía

Từ **idempotent** mô tả hành vi mà thực hiện lại cùng một thao tác không tạo tác dụng phụ bổ sung ngoài lần đầu đã xử lý. Trong API ghi dữ liệu, hợp đồng thường quy định **client gửi khóa** và **server dùng khóa đó để nhận diện lệnh đã được chấp nhận**.

Không phải chỉ thêm header **Idempotency-Key** là đủ. Nếu server bỏ qua header, client vẫn có thể tạo bản ghi trùng.

### 4.1. Hợp đồng đề xuất

Ví dụ API tạo ghi chú:

~~~http
POST /v1/notes HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 3d98d8a8-08a3-4c71-a0fa-89fe7a41eb74

{
  "title": "Học Android",
  "body": "Ôn Room và WorkManager"
}
~~~

Ở đây **api.example.com** chỉ là tên minh họa, **<access-token>** là ký hiệu thay thế không phải token thật, và nội dung ghi chú là dữ liệu thử.

Một hợp đồng tối thiểu cần trả lời rõ:

1. **Phạm vi khóa:** khóa có hiệu lực cho tài khoản/tenant nào, endpoint/loại lệnh nào?
2. **Định dạng:** ví dụ UUID hợp lệ, tối đa 128 ký tự; dữ liệu sai hoặc thiếu khóa được xử lý thế nào?
3. **Tính bất biến:** cùng khóa chỉ được phép dùng lại với **cùng nội dung lệnh có ý nghĩa nghiệp vụ**.
4. **Lần đầu thành công:** server lưu kết quả nào để dùng cho lần gửi lại?
5. **Lần gửi lại:** cùng khóa/cùng nội dung có nhận lại cùng resource ID, trạng thái và nội dung phản hồi không?
6. **Hai request đồng thời:** server xử lý/khóa như thế nào để không có hai tác dụng phụ?
7. **Lệnh đang xử lý:** trả trạng thái gì, có **Retry-After** hoặc endpoint truy vấn trạng thái không?
8. **Lỗi và hết hạn:** khóa giữ bao lâu; với lỗi 5xx, xác thực, validation, timeout thì được retry hay không?
9. **Khả năng quan sát:** có lưu mã lệnh để hỗ trợ đối soát, không để lộ dữ liệu cá nhân hay token không?

### 4.2. Ví dụ kết quả cho cùng khóa

| Lượt gửi | Khóa | Nội dung | Phản hồi theo hợp đồng ví dụ | Tác động nghiệp vụ |
| --- | --- | --- | --- | --- |
| Đầu tiên | K1 | A | **201 Created**, noteId 731 | Tạo #731 một lần. |
| Retry sau phản hồi bị mất | K1 | A | **201 Created**, noteId 731 từ kết quả đã lưu | **Không** tạo ghi chú mới. |
| Retry đồng thời khi lệnh trước còn chạy | K1 | A | Chờ kết quả hoặc báo **409 Conflict** với mã lỗi **COMMAND_IN_PROGRESS** và hướng retry | **Không** chạy lệnh tạo lần thứ hai. |
| Dùng lại khóa nhưng sửa title | K1 | B | **409 Conflict**, mã lỗi **IDEMPOTENCY_KEY_REUSED** | Không chấp nhận B như lệnh mới. |
| Tạo ghi chú thứ hai do người dùng yêu cầu | K2 | A | **201 Created**, noteId 732 | Tạo #732 hợp lệ. |
| Retry sau khi khóa đã hết thời gian bảo lưu | K1 | A | **Không còn bảo đảm chống trùng nếu không có cơ chế bổ sung** | Có nguy cơ thực hiện lại. |

Đây là **một hợp đồng được thiết kế cho bài học**, không phải mọi API đều dùng chính xác mã HTTP hoặc body trên. Một hệ thống có thể chọn trả **200**, **202**, **409**, hay trạng thái khác theo tài liệu riêng; quan trọng là hành vi nhất quán và client biết cách xử lý.

Trong hợp đồng ví dụ này, cùng khóa và cùng payload đã hoàn tất phải nhận **cùng noteId** và phản hồi có ý nghĩa tương đương kết quả đầu, thay vì tạo lại ghi chú.

### 4.3. Mã lệnh không phải “bằng chứng quyền”

Server vẫn phải xác thực token và kiểm tra quyền cho từng yêu cầu. Người A biết commandId của B không được phép lấy lại kết quả hoặc xem nội dung của B. Tra cứu idempotency record phải được **scope theo chủ thể đã xác thực** và kiểm soát trả dữ liệu.

Không nên xem **commandId** như một mật khẩu hoặc phương tiện cấp quyền. Nó là định danh phục vụ **deduplication**.

## 5. Sinh và giữ khóa trên Android: đúng thời điểm mới là điều quan trọng

### Cách sai: UUID được tạo mỗi lần gọi HTTP

~~~kotlin
// Sai: retry lần nào cũng phát sinh khóa khác.
suspend fun createNoteWrong(api: NotesApi, body: CreateNoteRequest) {
    api.createNote(
        commandId = UUID.randomUUID().toString(),
        body = body
    )
}
~~~

Nếu timeout và WorkManager gọi lại hàm, khóa mới khiến server tưởng đây là một lệnh tạo khác.

### Cách đúng: tạo một lần khi người dùng xác nhận

~~~kotlin
data class CreateNoteCommand(
    val commandId: String,
    val title: String,
    val body: String
)

fun newCreateNoteCommand(title: String, body: String): CreateNoteCommand =
    CreateNoteCommand(
        commandId = UUID.randomUUID().toString(),
        title = title,
        body = body
    )
~~~

**CreateNoteCommand** là một lệnh được hình thành từ ý định người dùng. Sau khi tạo, cần lưu cả **commandId và payload tương ứng** vào nguồn dữ liệu bền vững trước khi bắt đầu một quy trình gửi lại có thể sống qua việc kết thúc process.

Nếu người dùng chỉnh sửa bản nháp sau khi lệnh đã được tạo, hãy quyết định rõ đó là **một lệnh mới** hay một hành động sửa ghi chú khác. Không thay đổi payload của một commandId đã được phát lên server rồi tiếp tục retry bằng cùng khóa.

### 5.1. Trạng thái của một lệnh đang chờ

Một hàng đợi bền vững có thể dùng trạng thái:

~~~text
DRAFT / chưa tạo commandId
           │ Người dùng bấm Tạo
           ▼
PENDING (đã tạo commandId và lưu payload vào Room)
           │
           ▼
SENDING
           ├── Không rõ kết quả do timeout → PENDING (retry cùng ID)
           ├── 429/503 có thể retry → PENDING (chờ backoff)
           ├── Lỗi validation vĩnh viễn → FAILED_PERMANENT
           ├── 409 payload mismatch → CONFLICT / xử lý sự cố
           └── Server xác nhận thành công → SUCCEEDED
                                              │
                                              └── Lưu noteId máy chủ
~~~

**SENDING** không nhất thiết được ghi lâu dài mỗi lần; nếu ghi, phải có cơ chế khôi phục khi process chết giữa chừng. Một bản ghi đang ở SENDING sau khi khởi động lại thường phải được xem là **chưa biết kết quả** và có thể được đối soát/retry cùng ID, không được tự đánh dấu thất bại.

### 5.2. Room entity cho hàng đợi lệnh

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.PrimaryKey
import androidx.room.Query

@Entity(tableName = "pending_note_commands")
data class PendingNoteCommandEntity(
    @PrimaryKey val commandId: String,
    val title: String,
    val body: String,
    val state: String = "PENDING",
    val serverNoteId: Long? = null,
    val createdAtMillis: Long
)

@Dao
interface PendingNoteCommandDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: PendingNoteCommandEntity)

    @Query(
        "SELECT * FROM pending_note_commands " +
            "WHERE commandId = :commandId LIMIT 1"
    )
    suspend fun find(commandId: String): PendingNoteCommandEntity?

    @Query(
        "UPDATE pending_note_commands " +
            "SET state = 'SUCCEEDED', serverNoteId = :serverId " +
            "WHERE commandId = :commandId"
    )
    suspend fun markSucceeded(commandId: String, serverId: Long)

    @Query(
        "UPDATE pending_note_commands SET state = :newState " +
            "WHERE commandId = :commandId"
    )
    suspend fun setState(commandId: String, newState: String)

    @Query(
        "SELECT * FROM pending_note_commands " +
            "WHERE state = 'PENDING' ORDER BY createdAtMillis"
    )
    suspend fun pendingCommands(): List<PendingNoteCommandEntity>
}
~~~

Đây là phần entity/DAO của ví dụ, chưa phải cả dự án Room. Cần khai báo **RoomDatabase**, cấu hình dependency và phần sinh mã Room. Vì đơn giản, state dùng String; trong sản phẩm nên quy định một tập trạng thái hợp lệ bằng enum kèm TypeConverter hoặc một mô hình tương đương, và cân nhắc **userId/account scope** nếu có nhiều tài khoản.

**Đặc biệt:** bản ghi hàng đợi phải gắn với **tài khoản tạo lệnh**. Khi đăng xuất hoặc chuyển tài khoản, không được gửi lệnh của A bằng token của B. Cần chính sách lưu, xóa, tạm dừng hoặc cô lập hàng đợi theo tài khoản và kiểm tra lại quyền trước khi gửi.

### 5.3. Thứ tự cần bảo đảm tại client

~~~text
Nhấn Tạo ghi chú
        │
        ▼
Tạo commandId = K và snapshot payload = A
        │
        ▼
Ghi (K, A, PENDING) vào Room
        │
        ▼
Ghi hoàn tất
        │
        ▼
Enqueue WorkManager gửi K
        │
        ▼
Worker đọc đúng (K, A) từ Room
        │
        ▼
Gửi HTTP; retry luôn giữ K và A
~~~

Nếu tạo WorkRequest trước khi lưu lệnh bền vững, Worker có thể chạy nhưng không tìm thấy payload. Vì vậy, thứ tự **lưu hàng đợi trước → enqueue sau** là một bất biến quan trọng. Sau crash xảy ra ở khoảng giữa hai bước, cần có quy trình quét các lệnh PENDING và enqueue lại khi ứng dụng khởi động hoặc ở thời điểm phù hợp.

## 6. Hợp đồng Retrofit: khóa đi cùng lệnh, không đi cùng lượt thử

Ví dụ khai báo Retrofit:

~~~kotlin
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

data class CreateNoteRequest(
    val title: String,
    val body: String
)

data class CreateNoteResponse(
    val id: Long,
    val title: String,
    val body: String
)

interface NotesApi {
    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") commandId: String,
        @Body request: CreateNoteRequest
    ): Response<CreateNoteResponse>
}
~~~

**Lưu ý:** tên header và endpoint là hợp đồng do client/server thống nhất; không có cơ chế tự chống trùng chỉ vì Retrofit nhận một chuỗi header. Nếu API thực dùng trường **commandId** trong JSON body thay vì header, cần theo đúng tài liệu của API đó.

Đoạn gửi:

~~~kotlin
suspend fun sendPersistedCommand(
    command: PendingNoteCommandEntity,
    api: NotesApi
): Response<CreateNoteResponse> {
    return api.createNote(
        commandId = command.commandId,
        request = CreateNoteRequest(
            title = command.title,
            body = command.body
        )
    )
}
~~~

Tham số đã được lấy từ **bản ghi Room**, không tái tạo từ TextField đang thay đổi. Nếu người dùng chỉnh sửa TextField trong lúc WorkManager gửi một lệnh cũ, dữ liệu của lệnh cũ vẫn giữ nguyên.

### 6.1. Một UUID không tự tạo ra idempotency

Mã phía client chỉ giải quyết **giữ khóa nhất quán**. Máy chủ phải hiểu **Idempotency-Key**, lưu trạng thái xử lý và kết quả, so sánh payload, đồng bộ các request trùng chạy song song và có cơ chế giải quyết crash.

Đó là phần cốt lõi của **hợp đồng API**, không chỉ là một tối ưu mạng ở Android.

## 7. Máy chủ cần thực hiện chống trùng như thế nào?

**Đừng chỉ dùng một Map trong bộ nhớ** để ghi nhận commandId đã thấy. Khi server khởi động lại, chạy nhiều instance hoặc cache hết hạn, một bản ghi chỉ ở RAM sẽ mất khả năng chống thực hiện trùng.

Nếu muốn cam kết chống trùng trong một khoảng thời gian cụ thể, server thường cần:

1. Kho dữ liệu **bền vững** cho định danh lệnh và kết quả.
2. Ràng buộc **unique** được thực thi ngay ở tầng lưu trữ.
3. So sánh nội dung nghiệp vụ để chống **dùng lại khóa với payload khác**.
4. Cơ chế đồng bộ request **đồng thời** dùng cùng khóa.
5. Liên kết **thao tác nghiệp vụ** với **bản ghi kết quả lệnh** một cách nguyên tử khi có thể.
6. Quy tắc lưu, hết hạn và truy vấn trạng thái được công bố trong hợp đồng API.

### 7.1. Bảng kết quả lệnh phía server

Ví dụ một mô hình dữ liệu SQL ý tưởng:

~~~sql
CREATE TABLE command_receipts (
    tenant_id          TEXT NOT NULL,
    actor_id           TEXT NOT NULL,
    command_kind       TEXT NOT NULL,
    command_id         UUID NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    state              TEXT NOT NULL,
    http_status        INTEGER,
    response_json      TEXT,
    resource_id        BIGINT,
    created_at         TIMESTAMP NOT NULL,
    completed_at       TIMESTAMP,
    PRIMARY KEY (
        tenant_id,
        actor_id,
        command_kind,
        command_id
    )
);
~~~

**Đây là lược đồ minh họa**, không phải migration production hoàn chỉnh. Kiểu timestamp, UUID, JSON, chính sách index và thao tác khóa phụ thuộc hệ quản trị CSDL.

Các cột mang ý nghĩa:

- **tenant_id, actor_id:** phạm vi xác thực; phải kiểm tra quyền truy cập theo chính sách hiện tại khi trả kết quả.
- **command_kind:** phân biệt **CREATE_NOTE**, **SUBMIT_ORDER** hoặc các loại lệnh khác; một khóa không vô tình đụng giữa hai nghiệp vụ.
- **command_id:** định danh do client tạo.
- **payload_fingerprint:** dấu vân tay của nội dung lệnh được chuẩn hóa nhất quán.
- **state:** ví dụ PROCESSING, COMPLETED hoặc FAILED_FINAL theo hợp đồng.
- **http_status, response_json, resource_id:** kết quả có thể tái sử dụng khi nhận lệnh trùng.

Không cần lưu mọi thông tin nhạy cảm trong bản ghi chống trùng. Nếu phải lưu response, cần áp dụng chính sách truy cập, mã hóa, giữ hạn và ẩn dữ liệu tương tự dữ liệu nghiệp vụ.

### 7.2. Thuật toán nguyên tử cho lệnh tạo ghi chú trong cùng database

Giả sử việc tạo ghi chú và command_receipts nằm trong **cùng cơ sở dữ liệu giao dịch**. Một chiến lược là:

~~~text
Nhận POST /v1/notes, commandId = K, body = A
       │
       ▼
Xác thực chủ thể; kiểm tra quyền và input
       │
       ▼
Tính fingerprint của lệnh A
       │
       ▼
BEGIN TRANSACTION
       │
       ▼
Thử INSERT command_receipt (K, A, PROCESSING)
       │
       ├── INSERT được (lệnh lần đầu)
       │       │
       │       ▼
       │   Tạo ghi chú #731 trong CÙNG transaction
       │       │
       │       ▼
       │   UPDATE receipt = COMPLETED, result = #731
       │       │
       │       ▼
       │   COMMIT
       │       │
       │       ▼
       │   HTTP 201, noteId = 731
       │
       └── Trùng unique key
               │
               ▼
           Đọc/khóa receipt hiện có
               │
               ├── fingerprint khác → CONFLICT
               ├── đã hoàn tất → trả kết quả #731
               └── đang xử lý → chờ hoặc trả mã
                                   COMMAND_IN_PROGRESS
~~~

**Bất biến mong muốn:** Việc ghi ghi chú và lưu receipt hoàn tất phải cùng thành công hoặc cùng rollback. Nếu transaction thất bại, cả hai thay đổi được rollback; request retry có thể tiếp tục thực hiện lệnh.

Trong nhiều cơ sở dữ liệu hỗ trợ unique constraint, request B đến cùng khóa khi request A **chưa commit** sẽ phải chờ hoặc bị xử lý theo cơ chế tranh chấp của database. Khi A commit, B mới được quyết định dựa trên bản ghi đã lưu; khi A rollback, B có thể trở thành request được thực hiện. Hành vi cụ thể phụ thuộc hệ quản trị CSDL và cách dùng transaction; không thay thế ràng buộc unique bằng kiểu “SELECT xem đã có rồi mới INSERT” không có khóa.

### 7.3. Vì sao SELECT rồi INSERT đơn giản không an toàn?

Hai request A và B đến cùng lúc:

~~~text
Request A                        Request B
    │                                │
    ├─ SELECT commandId=K            │
    │     → chưa tồn tại             │
    │                                ├─ SELECT commandId=K
    │                                │     → chưa tồn tại
    ├─ INSERT ghi chú #731           │
    │                                ├─ INSERT ghi chú #732
    └─ INSERT commandId=K            └─ INSERT commandId=K
~~~

Nếu thao tác tạo ghi chú diễn ra trước khi có ràng buộc/khóa đủ mạnh, **hai side effect có thể đã xảy ra**. Thậm chí nếu lần INSERT receipt thứ hai thất bại, việc tạo #732 có thể đã commit trước đó nếu không cùng transaction.

**Cách sửa:** dùng unique constraint kết hợp **transaction/lock** và chỉ tạo ghi chú sau khi request đã có quyền thực thi khóa K. Bản ghi kết quả và thay đổi nghiệp vụ phải được commit nguyên tử khi cả hai cùng nằm trong database.

### 7.4. Một khung mã giả server để thảo luận hợp đồng

~~~kotlin
// Pseudocode phía SERVER, không phải mã Kotlin/Android chạy độc lập.
fun handleCreateNote(actor: Actor, key: UUID, payload: CreateNotePayload):
    HttpResponse {

    authenticateAndAuthorize(actor)
    validate(payload)
    val fingerprint = fingerprintCanonicalPayload(payload)

    return database.transaction {
        val attempt = receipts.tryReserveUnique(
            scope = actor.tenantId to actor.userId,
            kind = "CREATE_NOTE",
            commandId = key,
            fingerprint = fingerprint
        )

        if (attempt.isExisting) {
            val previous = receipts.lockAndLoad(attempt.key)
            if (previous.fingerprint != fingerprint) {
                return@transaction conflict("IDEMPOTENCY_KEY_REUSED")
            }
            if (previous.completed) {
                return@transaction previous.savedResponse
            }
            return@transaction retryableConflict("COMMAND_IN_PROGRESS")
        }

        val created = notes.insertForActor(actor, payload)
        val response = createdResponse(created.id)
        receipts.markCompleted(
            attempt.key,
            response,
            resourceId = created.id
        )
        response
    }
}
~~~

Các kiểu **Actor**, **CreateNotePayload**, **HttpResponse**, receipts/database chỉ mô tả các trách nhiệm; đây là **pseudocode**, không phải thư viện server sẵn có. Điều kiện **tryReserveUnique** phải thực sự dùng primitive nguyên tử của database, và transaction phải bao trùm thao tác ghi ghi chú. Nếu receipt mới vẫn chưa commit, request khác có thể phải đợi khóa thay vì nhìn thấy trạng thái PROCESSING; cách trả trạng thái **đang xử lý** tùy cơ chế transaction đã chọn.

### 7.5. Nếu lệnh tạo ra tác dụng phụ ở hệ thống khác?

Một lệnh có thể vừa tạo ghi chú trong database vừa gọi dịch vụ email, thanh toán hoặc hệ thống tìm kiếm. **Transaction của database hiện tại không tự bao trùm HTTP call tới hệ thống bên ngoài**.

Nếu email được gửi thành công rồi server crash trước khi lưu receipt, retry có thể gửi email lần hai. Nếu giao dịch thanh toán đã thành công ở nhà cung cấp nhưng server không nhận kết quả, một cuộc gọi mới thiếu khóa có thể trừ tiền trùng.

Các kỹ thuật thường cần phối hợp:

- **Transactional outbox:** ghi bản ghi nghiệp vụ và một công việc cần gửi ra ngoài trong cùng transaction; worker nền gửi các bản ghi outbox.
- **Idempotent consumer:** phía nhận event có mã event/command để loại lặp.
- **Truyền idempotency key sang downstream** khi nhà cung cấp hỗ trợ, thay vì tạo mã mới ở mỗi lần retry.
- **Đối soát theo định danh nghiệp vụ** khi không thể xác nhận chắc chắn kết quả từ đối tác.

Vì vậy, câu nói **“exactly once trên toàn hệ thống”** cần được kiểm tra rất kỹ. Một khóa chống trùng tại một endpoint chỉ cung cấp bảo đảm **trong phạm vi các side effect và thời hạn mà hệ thống đó thực sự kiểm soát**.

## 8. Payload fingerprint: ngăn dùng lại khóa cho một lệnh khác

Giả sử một client gửi:

~~~text
K1 + title="Học Compose", body="Bài 1"
~~~

Sau timeout, người dùng sửa nội dung thành:

~~~text
K1 + title="Học Compose", body="Bài 2"
~~~

Nếu server chỉ so khớp commandId rồi trả kết quả cũ, người dùng có thể tưởng **“Bài 2”** đã được lưu, trong khi tài nguyên #731 vẫn chứa **“Bài 1”**. Nếu server cho thực thi lại, mất ý nghĩa chống trùng.

Do đó hợp đồng nên quy định: **một commandId gắn với đúng một nội dung lệnh đã cố định**.

### 8.1. Dấu vân tay phải có quy tắc rõ

Một lựa chọn là tính fingerprint từ những trường có ý nghĩa nghiệp vụ của yêu cầu sau khi chuẩn hóa theo một schema xác định. Ví dụ:

~~~text
Loại lệnh: CREATE_NOTE
title: "Học Compose"
body: "Bài 1"
owner: lấy từ phiên đã xác thực, không tin body client
             │
             ▼
Canonical payload theo schema
             │
             ▼
SHA-256 → fingerprint
~~~

**Hash ở đây nhằm so sánh nhất quán payload**, không tự tạo cơ chế xác thực và không bảo vệ một lệnh khỏi bị giả mạo nếu endpoint thiếu kiểm tra token/quyền. Hash không phải token cấp quyền.

Quy tắc chuẩn hóa cần rõ: có bỏ qua thứ tự key của JSON không, có coi whitespace trong body là dữ liệu quan trọng không, có chuẩn hóa Unicode không, trường nào nằm ngoài fingerprint. Với ghi chú văn bản tự do, **khoảng trắng và dấu xuống dòng có thể là nội dung quan trọng**, không nên tùy tiện trim rồi coi hai payload khác nhau là cùng lệnh.

Một giải pháp đơn giản khi dùng snapshot immutable là so sánh **các trường đã xác thực của cùng phiên bản schema** hoặc một biểu diễn chuẩn do server xác định. Đừng dùng hash từ một biểu diễn JSON ngẫu nhiên nếu thư viện serialize có thể đổi thứ tự field theo cách chưa được hợp đồng cho phép.

### 8.2. Một khóa cho nhiều đường dẫn?

Nếu cùng commandId được gửi tới **POST /v1/notes** và **POST /v1/orders**, hệ thống không được coi chúng là cùng một lệnh. Vì vậy receipt nên được scope theo **loại lệnh/endpoint, chủ thể và tenant** bên cạnh ID; các quy tắc cụ thể phải được mô tả trong API contract.

Không trả response của tài khoản A cho tài khoản B chỉ vì cả hai gửi cùng chuỗi commandId.

## 9. WorkManager: retry cùng lệnh đã lưu trong Room

WorkManager phù hợp cho công việc **có thể trì hoãn và cần retry bền vững** sau khi ứng dụng rời foreground. Tuy nhiên, nó không tự bảo đảm server chỉ xử lý một lần.

Quy trình thường gồm:

1. ViewModel nhận sự kiện **onCreateNote()** từ Compose.
2. Repository tạo **commandId**, lưu payload và trạng thái **PENDING** vào Room.
3. Repository enqueue WorkManager với **ID lệnh** (không nhất thiết nhét toàn bộ ghi chú vào input data).
4. Worker đọc bản ghi qua DAO, gửi HTTP với chính **commandId** đó.
5. Khi nhận kết quả thành công, Worker ghi **serverNoteId** và **SUCCEEDED** vào Room.
6. Nếu kết quả chưa rõ do mất mạng, Worker yêu cầu retry. Lần sau lấy lại bản ghi cũ và tiếp tục với cùng khóa.
7. UI quan sát bảng trạng thái qua **Flow/StateFlow**, hiển thị PENDING/SENDING/SUCCEEDED/FAILED tương ứng.

### 9.1. Enqueue unique work là bảo vệ local, không thay idempotency server

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.Data
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueueNoteUpload(context: Context, commandId: String) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<NoteUploadWorker>()
        .setConstraints(constraints)
        .setInputData(
            Data.Builder()
                .putString("commandId", commandId)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "send-note-" + commandId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
~~~

Đoạn trên giả định có **NoteUploadWorker : CoroutineWorker** cùng các dependency WorkManager KTX phù hợp. Đối với bản triển khai thật, Worker cần một cách lấy DAO và NotesApi thông qua dependency injection/WorkerFactory hoặc một factory hợp lệ. Đừng tạo lại cơ sở dữ liệu và Retrofit theo cách tùy tiện cho mỗi lần chạy.

**ExistingWorkPolicy.KEEP** giúp không enqueue thêm một công việc cùng tên khi work trước còn chưa hoàn tất, nhưng **không thay thế idempotency phía server**. Work có thể được chạy lại, yêu cầu HTTP có thể đến server trước khi WorkManager biết kết quả, và hai thiết bị khác nhau không chia sẻ bộ lập lịch WorkManager.

**NetworkType.CONNECTED** chỉ yêu cầu trạng thái mạng theo tiêu chí của hệ thống, không bảo đảm API reachable hoặc request sẽ không timeout. Worker vẫn cần xử lý lỗi mạng và chính sách retry.

### 9.2. Phân loại kết quả mạng

Một đoạn xử lý có chủ ý nên phân biệt:

| Tình huống | Client nên làm gì? | Giữ commandId? |
| --- | --- | --- |
| HTTP **201/200** kèm noteId hợp lệ theo contract | Ghi SUCCEEDED và serverNoteId vào Room; không gửi thêm. | Có, giữ để đối soát/audit theo chính sách. |
| **Timeout**, **IOException**, kết nối đóng không rõ lúc nào | Đánh dấu kết quả **chưa xác định**, retry/backoff hoặc truy vấn trạng thái. | **Bắt buộc giữ K cũ.** |
| HTTP **429**, **503**, lỗi server tạm thời theo hợp đồng | Backoff, theo hướng dẫn **Retry-After** nếu áp dụng. | **Giữ K cũ.** |
| HTTP **409 COMMAND_IN_PROGRESS** | Chờ rồi retry/query trạng thái theo hướng dẫn server. | **Giữ K cũ.** |
| HTTP **409 IDEMPOTENCY_KEY_REUSED** | Dừng retry tự động; kiểm tra payload và quy trình hình thành lệnh. | Không tự thay K để che lỗi. |
| HTTP **400/422** do nội dung không hợp lệ | Hiển thị cần sửa dữ liệu; tạo **lệnh mới** nếu người dùng sửa và gửi lại. | Không sửa payload của K đã phát. |
| HTTP **401/403** | Xử lý đăng nhập/quyền; không tiếp tục gửi bừa bằng tài khoản khác. | Không tự đổi ID; cần quy tắc scope tài khoản. |
| HTTP **202 Accepted** khi lệnh chưa hoàn tất | Theo dõi trạng thái lệnh / retry theo hợp đồng; **chưa** đánh dấu SUCCEEDED. | Giữ K cũ. |
| HTTP **201** nhưng body thiếu ID bắt buộc | Báo lỗi giao thức/đối soát, không tự khẳng định đã thành công. | Giữ K để truy vấn lại. |

Nếu contract cho biết một lỗi 5xx có thể xảy ra **sau khi side effect hoàn tất**, retry cùng K vẫn an toàn trong thời gian giữ khóa. Nếu server không thực hiện idempotency thực chất, retry POST có nguy cơ tạo bản ghi trùng.

### 9.3. Ví dụ hàm phân loại một lượt gửi

Đoạn sau được viết để minh họa quyết định của Worker. Phần đọc mã lỗi máy móc **error.code** từ HTTP error body cần triển khai bằng converter/schema JSON mà server cam kết.

~~~kotlin
sealed interface UploadOutcome {
    data class Succeeded(val serverId: Long) : UploadOutcome
    data object RetryLater : UploadOutcome
    data object AuthenticationRequired : UploadOutcome
    data object NeedsUserCorrection : UploadOutcome
    data object ContractConflict : UploadOutcome
}

suspend fun uploadOnce(
    command: PendingNoteCommandEntity,
    api: NotesApi,
    parseErrorCode: (String?) -> String?
): UploadOutcome {
    val response = try {
        sendPersistedCommand(command, api)
    } catch (error: java.io.IOException) {
        // Timeout, DNS, socket...: không thể khẳng định server chưa commit.
        return UploadOutcome.RetryLater
    }

    return when (response.code()) {
        200, 201 -> {
            val id = response.body()?.id
            if (id != null && id > 0L) {
                UploadOutcome.Succeeded(id)
            } else {
                UploadOutcome.RetryLater
            }
        }

        202, 408, 429, 500, 502, 503, 504 ->
            UploadOutcome.RetryLater

        409 -> {
            val errorCode = parseErrorCode(
                response.errorBody()?.string()
            )
            when (errorCode) {
                "COMMAND_IN_PROGRESS" -> UploadOutcome.RetryLater
                "IDEMPOTENCY_KEY_REUSED" ->
                    UploadOutcome.ContractConflict
                else -> UploadOutcome.ContractConflict
            }
        }

        401, 403 -> UploadOutcome.AuthenticationRequired
        400, 422 -> UploadOutcome.NeedsUserCorrection
        else -> UploadOutcome.ContractConflict
    }
}
~~~

**Đoạn mã này là ví dụ phân loại, chưa phải một CoroutineWorker hoàn chỉnh.** Cần import **UploadOutcome**, kiểu DTO/DAO và các dependency trước đó; **parseErrorCode** cần triển khai theo schema lỗi thực. **response.errorBody()?.string()** chỉ đọc được một lần và nên được parse tại một nơi. Trong triển khai production, **không gom mọi mã HTTP lạ về một cơ chế vô nghĩa**: cần định nghĩa chính sách rõ cho từng mã và ghi chẩn đoán an toàn.

Trong Worker, sau khi nhận **Succeeded**, gọi DAO **markSucceeded(command.commandId, serverId)** rồi mới trả **Result.success()**. Nếu **RetryLater**, trả **Result.retry()** để WorkManager áp dụng chính sách backoff đã cấu hình. Với **AuthenticationRequired**, nên giữ trạng thái lệnh để chờ người dùng đăng nhập/chọn tài khoản đúng, tránh vòng retry vô hạn không có hành động khắc phục.

**Không nuốt CancellationException** khi WorkManager hủy coroutine. Mã minh họa chỉ bắt **IOException** quanh gọi mạng; cancellation của coroutine cần được truyền đi. Lưu ý rằng hủy Worker **không thể rút lại** một request đã đến server, nên lần tiếp tục vẫn phải dùng cùng commandId.

### 9.4. Tránh thao tác hai lần ở lớp UI

Trong Compose, nút Tạo nên bị khóa trong lúc ứng dụng đang **tạo bản ghi hàng đợi** cho ý định hiện tại:

~~~kotlin
@Composable
fun CreateNoteButton(
    submitting: Boolean,
    onCreate: () -> Unit
) {
    Button(
        enabled = !submitting,
        onClick = onCreate
    ) {
        Text(if (submitting) "Đang tạo lệnh..." else "Tạo ghi chú")
    }
}
~~~

Đoạn này giả định import Button, Text và @Composable của Material 3/Compose. **Vô hiệu hóa nút không đủ chống trùng**: hai sự kiện vẫn có thể đến rất gần nhau trước khi state cập nhật, hoặc hai tiến trình/thiết bị khác nhau cùng gửi. ViewModel/repository cũng nên có guard cho thao tác đang tạo và một cơ chế đảm bảo một bản ghi local cho ý định hiện tại.

**Hãy phân biệt:** hai lần bấm Tạo cố ý sau khi thao tác đầu hoàn thành có thể là hai ý định hợp lệ. Cơ chế chống trùng không được chặn các ý định khác nhau chỉ vì nội dung trùng.

## 10. Khi lệnh được gửi lại sau khi ứng dụng khởi động lại

Một phiên gửi offline có thể kéo dài nhiều lần sống của Activity và process:

~~~text
Lần mở app 1:
  Người dùng tạo ghi chú
  → commandId K
  → Room lưu (K, payload A, PENDING)
  → WorkManager lên lịch
  → App bị kết thúc

Lần mở app 2:
  Room vẫn còn bản ghi (K, payload A)
  → WorkManager chạy/được enqueue lại
  → Gửi K và A, không sinh UUID mới

Server:
  Nếu K chưa xử lý → tạo một lần
  Nếu K đã xử lý → trả kết quả đã lưu

UI:
  Quan sát trạng thái hàng đợi và noteId,
  không suy luận từ việc Snackbar còn hay mất.
~~~

Điểm dễ sai là tạo commandId trong **LaunchedEffect(Unit)** hoặc trong **Worker.doWork()**. Hai vị trí này có thể chạy lại khi composition/worker được khởi tạo lại; nếu không có bản ghi lệnh được lưu từ trước, mỗi lượt trở thành một mã mới.

**Vị trí đúng:** tạo commandId khi hình thành một ý định nghiệp vụ, lưu cùng payload, sau đó mọi thành phần khác chỉ nhận hoặc tra cứu ID đã có.

### 10.1. Hàng đợi không được xóa quá sớm

Đừng xóa bản ghi PENDING chỉ vì request đã được gửi đi. Nếu client xóa lệnh trước khi nhận xác nhận bền vững rồi process chết, ứng dụng không còn ID để đối soát hoặc retry.

Khi nhận kết quả thành công, nên ghi trạng thái **SUCCEEDED** kèm **serverNoteId** vào Room trước khi dọn dữ liệu đã hết nhu cầu. Có thể có một chính sách dọn các command receipt cũ, nhưng phải cân bằng thời gian retry, nhu cầu hỗ trợ khách hàng và dung lượng lưu.

### 10.2. Hết hạn khóa phía server

Một số server chỉ giữ idempotency record trong khoảng thời gian định sẵn, chẳng hạn **30 ngày** theo **giả định hợp đồng ví dụ**, không phải quy tắc chung của mọi API.

Nếu ứng dụng giữ lệnh offline **45 ngày** rồi gửi lại K sau khi server đã tạo tài nguyên nhưng xóa receipt của K, server có thể xem đó là lệnh mới.

Vì vậy, hợp đồng phải xác định:

- Khoảng giữ khóa và mốc tính thời gian.
- Thời gian tối đa client được retry tự động.
- Điều gì xảy ra khi lệnh quá hạn: đối soát bằng ID nghiệp vụ, tra cứu command status hoặc yêu cầu người dùng quyết định?
- Chính sách khôi phục sau khi dữ liệu bị chuyển/khôi phục trên thiết bị mới.

Nếu cần chống trùng **vĩnh viễn** cho một nghiệp vụ quan trọng, nên có ràng buộc nghiệp vụ bền vững hơn việc chỉ giữ một receipt có TTL, ví dụ một ID đơn hàng được gán trước và có unique constraint ở domain. Không mặc nhiên coi thời hạn idempotency key là vô hạn.

## 11. Idempotency không tự giải quyết việc ghi đè dữ liệu và thứ tự lệnh

Xét hai lệnh **khác nhau** để sửa cùng ghi chú:

~~~text
Ghi chú #42 ban đầu: "Bản A"

Người dùng sửa lần 1:
  commandId = K1, đổi nội dung thành "Bản B"

Người dùng sửa lần 2:
  commandId = K2, đổi nội dung thành "Bản C"
~~~

Nếu mạng khiến **K2 đến server trước K1**, server có thể ghi **“Bản C”** rồi sau đó ghi **“Bản B”**, dù mỗi lệnh đều được thực hiện đúng một lần. **Idempotency không giải quyết thứ tự giữa hai lệnh khác nhau**.

Một số giải pháp bổ sung:

- **Optimistic concurrency:** gửi phiên bản tài nguyên hoặc **If-Match/ETag**, server chỉ cập nhật khi phiên bản đầu vào còn đúng.
- **Phụ thuộc giữa các lệnh:** chỉ gửi K2 sau khi đã xác nhận K1 nếu nghiệp vụ yêu cầu tuần tự.
- **Chính sách giải quyết xung đột:** với ứng dụng offline-first nhiều thiết bị, cần quy tắc hợp nhất, phiên bản hoặc quyền quyết định rõ ràng.
- **ID của lần cập nhật:** tách định danh lệnh khỏi phiên bản tài nguyên và kiểm tra cả hai.

Ví dụ hợp đồng cập nhật:

~~~http
PATCH /v1/notes/42 HTTP/1.1
If-Match: "note-version-7"
Idempotency-Key: 24addfb0-3749-4bed-8bba-a59ee78273f8
Content-Type: application/json

{"body":"Bản C"}
~~~

Ở đây **If-Match** thể hiện một điều kiện phiên bản được server hỗ trợ; **Idempotency-Key** ngăn áp dụng lặp cùng lệnh. Hai thuộc tính giải quyết **hai loại rủi ro khác nhau**. Server cần công bố chính sách cho trường hợp retry của cùng K khi tài nguyên đã tiến sang version mới: nếu lệnh K đã hoàn tất, phải đối chiếu kết quả đã lưu của K trước khi áp dụng một phép kiểm tra cập nhật mới có thể làm thay đổi phản hồi.

### POST với khóa và PUT theo tài nguyên có giống nhau không?

**PUT /notes/{id}** được thiết kế với semantics idempotent ở mức phương thức HTTP khi cùng một yêu cầu thay thế representation được gửi lại, nhưng các side effect phụ như gửi email hay ghi ledger vẫn phải được thiết kế cẩn thận. **POST /notes** thường tạo tài nguyên mới và không mặc định idempotent; khóa lệnh có thể bổ sung ràng buộc chống trùng.

Không nên giả định rằng:

- Mọi POST đều được chống trùng vì có header.
- Mọi PUT/PATCH sẽ an toàn với mọi lệnh nghiệp vụ.
- Trùng payload luôn đồng nghĩa trùng ý định.
- Có WorkManager thì server bảo đảm exactly-once.

## 12. Bài kiểm thử có khả năng phát hiện xử lý trùng thật

Chỉ kiểm tra một request thành công không đủ. Hãy thiết kế test ở cả **API server** lẫn **Android client/worker**.

### 12.1. Ma trận kiểm thử hợp đồng API

| Ca | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Gửi K1 + A lần đầu. | 201 với noteId X; chỉ một bản ghi được tạo. |
| 02 | Gửi lại K1 + A sau khi nhận 201. | Nhận lại X; số bản ghi không tăng. |
| 03 | Server COMMIT K1 + A, **cố ý làm mất response**; client timeout rồi retry. | Retry K1 nhận X; không có ghi chú mới. |
| 04 | Hai request **K1 + A đồng thời** ở hai kết nối. | Một side effect; request còn lại chờ hoặc nhận kết quả/trạng thái đang xử lý như hợp đồng. |
| 05 | K1 + A đã hoàn tất, gửi K1 + B. | 409 IDEMPOTENCY_KEY_REUSED, không tạo B. |
| 06 | Gửi K2 + A, đây là ý định tạo ghi chú mới. | Có thêm bản ghi mới Y, Y khác X. |
| 07 | Một người gửi K1 của người khác. | Không xem được response/dữ liệu của chủ thể khác; server kiểm tra xác thực và scope. |
| 08 | Tạm mất mạng trước khi gửi. | Client giữ lệnh PENDING ở Room; retry K cũ khi có mạng. |
| 09 | Request đến server nhưng Worker bị hủy trước khi nhận kết quả. | Khi WorkManager chạy lại vẫn dùng K cũ; kết quả được đối soát. |
| 10 | Client gửi 201 nhưng body thiếu noteId theo contract. | Không đánh dấu SUCCEEDED sai; giữ K để truy vấn/đối soát. |
| 11 | Server trả 409 COMMAND_IN_PROGRESS. | Client chờ/retry với K cũ, không tạo UUID khác. |
| 12 | Server trả 401 sau khi token hết hạn. | Dừng hoặc chờ refresh/đăng nhập; không dùng token tài khoản khác gửi lệnh của A. |
| 13 | Trùng commandId khác loại lệnh/tenant. | Xử lý theo scope contract; không rò rỉ kết quả giữa chủ thể. |
| 14 | Server restart sau khi commit K1. | Receipt vẫn còn trong kho bền vững; retry không tạo trùng. |
| 15 | Server rollback transaction khi tạo ghi chú thất bại. | Không để một ghi chú đã commit mà receipt lại bị mất trong cùng transaction. |
| 16 | Gửi K1 sau thời hạn giữ khóa. | Xử lý đúng chính sách hết hạn/đối soát; không được giả định vẫn chống trùng mãi mãi. |
| 17 | Hai lệnh sửa K1/K2 đến ngược thứ tự. | Kiểm tra version/If-Match hoặc chính sách xung đột; không chỉ dựa vào idempotency. |
| 18 | ViewModel/Activity tạo lại trong lúc lệnh PENDING. | Không tạo commandId mới cho chính ý định cũ; UI nhận state từ Room/Flow. |

### 12.2. Kịch bản quan trọng nhất: mất phản hồi sau commit

Để kiểm tra tính chống trùng thực sự, công cụ test server nên có khả năng tạo tình huống:

~~~text
1. Client gửi K1 + A.
2. Server nhận và thực hiện ghi chú X.
3. Server commit receipt cho K1 cùng kết quả X.
4. Trước khi phản hồi đến client, kết nối bị ngắt có chủ ý.
5. Client nhận IOException/timeout; trạng thái vẫn chưa xác định.
6. Client gửi lại K1 + A.
7. Server trả kết quả X từ receipt đã lưu.
8. Kiểm tra database: CHỈ MỘT ghi chú từ K1 được tạo.
~~~

Đây là test có thể chứng minh nhiều hơn việc chỉ mock network failure **trước khi request được gửi**. Nếu chỉ cắt mạng từ đầu, server chưa nhận request và không có nguy cơ thực hiện trùng thật để kiểm chứng.

**Không dùng dữ liệu cá nhân thật** trong các bài test gây lỗi. Dùng fixture ghi chú giả và môi trường kiểm thử tách biệt production.

### 12.3. Kiểm thử concurrent bằng ràng buộc duy nhất

Tạo hai request với cùng **K1 + A**, dùng một hàng rào đồng bộ (*barrier*) trong test để chúng đến server gần đồng thời, rồi xác minh:

1. Server có đúng **một** receipt hoàn tất cho scope K1.
2. Có đúng **một** ghi chú nghiệp vụ được tạo.
3. Cả hai lời gọi nhận kết quả hoặc trạng thái được contract cho phép.
4. Không có một request nào bỏ qua unique constraint và commit thêm dữ liệu.
5. Sau khi cả hai đã hoàn tất, retry thêm một lần vẫn trả cùng noteId.

Tùy transaction và lock, request thứ hai có thể phải đợi request đầu. Kết quả kiểm thử không bắt buộc cả hai trả 201 tức thì, nhưng **không được có hai side effect đã commit**.

### 12.4. Kiểm thử Android với Room/WorkManager

Ở bản debug hoặc instrumented test:

1. Nhấn Tạo ghi chú một lần, xác minh đúng một **PendingNoteCommandEntity** được lưu với K.
2. Cho fake API trả timeout lần đầu; xác minh Room vẫn giữ K và payload A.
3. Cho lượt sau trả 201, noteId X; xác minh hàng đợi được cập nhật SUCCEEDED với X.
4. Tạo lại Activity rồi kiểm tra UI không phát sinh K mới do recomposition.
5. Giả lập việc Worker chạy lại; xác minh request thứ hai vẫn có **Idempotency-Key = K**.
6. Thử đăng xuất rồi đăng nhập bằng tài khoản khác; xác minh không tự gửi hàng đợi của chủ thể cũ bằng token mới.
7. Cố tình có một bản ghi PENDING chưa được enqueue do crash giữa hai bước; kiểm tra quy trình quét/enqueue phục hồi.

Nên tách **đo số lượt HTTP** khỏi **đếm số tài nguyên được tạo**. Retry đúng có thể tạo hai request HTTP mà chỉ một ghi chú. Đó là hành vi mong muốn.

## 13. Ghi log, đo lường và đối soát

Trong ứng dụng phát hành, các số liệu giúp phát hiện việc chống trùng hoạt động sai:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số lệnh được người dùng tạo | Số ý định nghiệp vụ thực tế, không phải tổng số request HTTP. |
| Số lượt HTTP mỗi commandId | Cho biết mức độ retry hoặc mạng không ổn định. |
| Số phản hồi deduplicated | Số lần server nhận lại một lệnh đã xử lý. |
| Số **IDEMPOTENCY_KEY_REUSED** | Có thể chỉ ra bug client thay payload nhưng giữ khóa, hoặc một yêu cầu không hợp lệ. |
| Thời gian từ PENDING đến SUCCEEDED | Đo thời gian đồng bộ ở client, có thể kéo dài khi offline. |
| Tuổi của lệnh PENDING | Phát hiện lệnh sắp vượt thời hạn giữ khóa phía server. |
| Số lệnh phải đối soát thủ công | Phản ánh điểm yếu trong handling timeout, expiry và hệ thống bên ngoài. |

**Quy tắc riêng tư:** Chỉ ghi commandId với phạm vi truy cập và thời gian lưu phù hợp, không log Authorization token hoặc toàn bộ nội dung ghi chú. Một commandId có thể hỗ trợ chẩn đoán giữa client và server, nhưng cũng cần đánh giá việc liên kết log với tài khoản theo chính sách dữ liệu.

Nếu server dùng response cache để replay kết quả, phải kiểm tra quyền theo phiên hiện tại; không gửi nội dung cũ cho một caller không còn quyền chỉ vì commandId trùng.

## 14. Những lỗi triển khai thường gặp

### Lỗi 1 — Tạo khóa ngay trong interceptor

Interceptor HTTP thường chạy **mỗi lượt request**. Sinh UUID tại đây có thể khiến mọi retry mang khóa mới.

**Khắc phục:** lệnh đã được tạo phải có commandId lưu trong Room, và interceptor chỉ có thể chuyển tiếp ID từ ngữ cảnh lệnh nếu contract yêu cầu.

### Lỗi 2 — Dùng payload hash làm commandId

Hai ý định hợp lệ có nội dung giống nhau bị coi là cùng một lệnh.

**Khắc phục:** dùng ID riêng cho từng ý định và fingerprint nội dung **để kiểm tra tính bất biến của cùng ID**, không dùng fingerprint để thay ID.

### Lỗi 3 — Tạo mã mới sau timeout

Client không biết server đã commit hay chưa, nhưng tự tạo K2 để thử lại.

**Khắc phục:** giữ K1, thực hiện retry/query status theo contract; không dùng mã mới để né lỗi.

### Lỗi 4 — Kiểm tra trùng bằng một biến trong RAM server

Khi server restart hoặc chạy nhiều instance, hai nơi có thể cùng chấp nhận một lệnh.

**Khắc phục:** dùng kho bền vững với unique constraint và transaction/lock phù hợp.

### Lỗi 5 — Đọc receipt và tạo tài nguyên không nguyên tử

Hai request đồng thời cùng thấy chưa có receipt, rồi mỗi request tạo một tài nguyên.

**Khắc phục:** claim khóa trước khi làm side effect; ghi receipt và tác động nghiệp vụ trong cùng transaction nếu có thể.

### Lỗi 6 — Chỉ kiểm tra commandId, không kiểm tra payload

Client gửi lại K1 với nội dung B nhưng server trả thành công của A hoặc thực thi B thêm lần nữa.

**Khắc phục:** so sánh payload fingerprint theo một quy tắc chuẩn đã định nghĩa và trả lỗi conflict khi khác.

### Lỗi 7 — Dùng WorkManager unique work thay cho server dedup

Một work cục bộ không ngăn được retry ngoài ứng dụng, request đã tới server, app khác hay thiết bị khác.

**Khắc phục:** giữ cả dedup local để giảm việc thừa và idempotency bền vững tại server.

### Lỗi 8 — Coi timeout là chắc chắn không thành công

UI báo “Tạo thất bại” rồi cho người dùng bấm Tạo mới bằng K2, dù K1 có thể đã tạo ghi chú.

**Khắc phục:** hiển thị **“Chưa xác định được kết quả, đang kiểm tra/gửi lại”** trong khi đối soát cùng K1.

### Lỗi 9 — Quên ràng buộc tài khoản

WorkManager giữ hàng đợi của tài khoản A rồi ứng dụng chuyển sang B; worker lấy token hiện tại của B và gửi payload của A.

**Khắc phục:** lưu chủ thể của lệnh, kiểm tra chủ thể trước khi gửi và dùng cơ chế tách dữ liệu/khóa theo tài khoản.

### Lỗi 10 — Cho rằng khóa chống trùng tồn tại vô hạn

Receipt bị xóa theo TTL nhưng client tiếp tục retry cùng K sau nhiều tháng.

**Khắc phục:** công bố và kiểm soát thời gian retry, thiết kế đối soát hoặc ràng buộc nghiệp vụ lâu dài nếu cần.

### Lỗi 11 — Đồng nhất idempotency với xử lý xung đột cập nhật

Hai lệnh K1 và K2 đều hợp lệ nhưng đến ngược thứ tự, khiến bản cập nhật cũ ghi đè bản mới.

**Khắc phục:** dùng version/ETag/If-Match hoặc chính sách đồng bộ xung đột bên cạnh commandId.

## 15. Bài tập thực hành

### Bài 1 — Phân biệt các mã

Người dùng nhấn **Tạo ghi chú** một lần. Máy Android gửi ba HTTP request vì lần đầu mất phản hồi và lần thứ hai bị timeout.

Hãy xác định mã nào phải **giữ nguyên**, mã nào **có thể khác nhau** giữa ba lượt: **commandId**, HTTP request ID, trace ID, WorkManager work ID và noteId do server cấp. Nêu điều kiện để ba lượt chỉ tạo một ghi chú.

### Bài 2 — Kiểm tra cách sinh khóa

So sánh:

~~~kotlin
// A:
fun upload(body: CreateNoteRequest) =
    api.createNote(
        commandId = UUID.randomUUID().toString(),
        request = body
    )

// B:
fun upload(command: PendingNoteCommandEntity) =
    api.createNote(
        commandId = command.commandId,
        request = CreateNoteRequest(command.title, command.body)
    )
~~~

Đoạn nào phù hợp với WorkManager có thể retry? Nếu command trong B bị sửa trường **body** nhưng commandId không đổi, còn thiếu ràng buộc gì?

### Bài 3 — Dự đoán kết quả server

Server đang có receipt: **K9**, chủ thể **U1**, loại lệnh **CREATE_NOTE**, fingerprint của payload **A**, trạng thái **COMPLETED**, kết quả **noteId=731**.

Hãy dự đoán phản hồi và tác động nghiệp vụ của bốn yêu cầu độc lập:

1. U1 gửi K9 + A.
2. U1 gửi K9 + B.
3. U1 gửi K10 + A.
4. U2 gửi K9 + A.

Giải thích tại sao trường hợp 4 không được lấy response riêng của U1 chỉ vì cùng chuỗi khóa.

### Bài 4 — Mô phỏng timeout sau commit

Thiết kế một bài test có thể ép server **commit ghi chú trước khi làm mất phản hồi**. Nêu ít nhất bốn điều cần kiểm tra ở database, HTTP response, bản ghi receipt và hàng đợi Room sau lượt retry.

### Bài 5 — Hai request chạy đồng thời

Hai server instance nhận **K1 + A** gần như cùng lúc. Cả hai đều thực hiện **SELECT** và thấy chưa có lệnh nào. Sau đó, chúng cùng định INSERT ghi chú.

Hãy giải thích vì sao chiến lược này có thể tạo trùng, và cách **unique constraint + transaction** sửa tình huống đó.

### Bài 6 — Offline 45 ngày

Một API chỉ lưu idempotency receipt trong **30 ngày theo hợp đồng ví dụ**. Android có lệnh K1 đã được server xử lý nhưng không nhận được response, sau đó thiết bị offline 45 ngày.

Khi mạng trở lại, ứng dụng có nên retry K1 vô điều kiện không? Đề xuất cơ chế đối soát và cách thể hiện trạng thái cho người dùng.

### Bài 7 — Hai lệnh sửa một ghi chú

K1 đổi nội dung từ **A** thành **B**; K2 đổi từ **B** thành **C**. K2 đến server trước K1. Hãy mô tả vì sao idempotency riêng từng lệnh chưa đủ và đề xuất version/ETag/If-Match để tránh ghi đè sai.

### Bài 8 — Thiết kế lệnh từ Compose đến WorkManager

Hãy phác thảo luồng sự kiện khi nhấn Tạo trong Jetpack Compose: ViewModel tạo ID lúc nào, repository lưu những trường nào vào Room, khi nào enqueue unique work, worker lấy payload ở đâu, và khi nào UI được phép hiển thị **Đã tạo ghi chú trên máy chủ**.

### Gợi ý tự đối chiếu

- **Bài 1:** commandId và payload của một ý định phải giữ nguyên; HTTP request ID có thể khác mỗi lượt, trace ID tùy chính sách quan sát; WorkManager work ID không quyết định chống trùng phía server. noteId do server tạo một lần và các lần retry lấy lại cùng ID. Cần server có dedup thật.
- **Bài 2:** chọn B vì ID đến từ command đã lưu; payload phải cố định theo cùng commandId. Server phải kiểm tra fingerprint để từ chối dùng lại khóa với nội dung khác.
- **Bài 3:** (1) trả kết quả #731, không tạo mới; (2) 409 conflict, không thực hiện B; (3) tạo lệnh mới hợp lệ, có thể thêm ghi chú mới; (4) xử lý theo scope và quyền của U2, tuyệt đối không trả response riêng của U1.
- **Bài 4:** kiểm tra chỉ một ghi chú được tạo, receipt K1 lưu đúng response/noteId, retry nhận cùng ID, Room chuyển từ PENDING sang SUCCEEDED mà không tạo commandId mới.
- **Bài 5:** SELECT trước rồi INSERT không khóa để lại race; cần một ràng buộc unique ở database, claim khóa nguyên tử và transaction bao trùm receipt cùng thao tác nghiệp vụ.
- **Bài 6:** không được giả định receipt còn. Cần truy vấn trạng thái qua ID nghiệp vụ, tìm tài nguyên đã tạo hoặc cơ chế đối soát phù hợp trước khi phát lệnh mới; UI báo **Chưa xác nhận được kết quả** thay vì khẳng định thất bại.
- **Bài 7:** hai commandId khác nhau không chống ghi đè do thứ tự mạng; phiên bản dự kiến/If-Match giúp server từ chối cập nhật dựa trên bản cũ.
- **Bài 8:** ViewModel/repository hình thành lệnh từ hành động của người dùng; Room lưu ID, payload, chủ thể, trạng thái và thời gian; enqueue sau khi commit local; Worker đọc lại commandId/payload, retry cùng ID; chỉ khi API xác nhận thành công và ghi kết quả vào Room, UI mới báo thành công chắc chắn.

## 16. Checklist hợp đồng API trước khi đưa vào production

- [ ] **Mỗi ý định nghiệp vụ** có commandId riêng, được tạo đúng một lần.
- [ ] Client giữ cùng commandId và payload qua retry, timeout, xoay màn hình và khởi động lại.
- [ ] Header/trường chứa idempotency key được client/server thỏa thuận và kiểm thử.
- [ ] Server xác thực, kiểm tra quyền, scope theo chủ thể/loại lệnh và không làm lộ response của người khác.
- [ ] Có unique constraint và transaction/lock xử lý request trùng đồng thời.
- [ ] Payload fingerprint được kiểm tra; dùng lại khóa với nội dung khác nhận lỗi rõ ràng.
- [ ] Receipt và kết quả nghiệp vụ được commit nguyên tử trong phạm vi có thể.
- [ ] Side effect ngoài database có outbox/idempotent consumer/đối soát phù hợp.
- [ ] Trạng thái đang xử lý, thành công, lỗi vĩnh viễn và lỗi có thể retry được định nghĩa bằng mã phản hồi rõ.
- [ ] Thời hạn giữ khóa và giới hạn retry được công bố, không suy luận bảo đảm vĩnh viễn.
- [ ] Room lưu lệnh PENDING trước khi enqueue WorkManager; có cơ chế phục hồi lệnh chưa enqueue.
- [ ] Khi đổi tài khoản, không gửi command của tài khoản khác.
- [ ] Có test **mất response sau commit**, test concurrent và test app restart.
- [ ] Không lấy số lượt HTTP làm số ý định tạo mới; có log/metric chống trùng phù hợp.
- [ ] Với lệnh sửa, có chính sách version/conflict ngoài idempotency.

## 17. Tổng kết

**Mã lệnh là định danh của một ý định, không phải của một lượt HTTP.** Khi người dùng chỉ muốn tạo một ghi chú, ứng dụng cần tạo một **commandId** và giữ nguyên mã đó trong mọi lần gửi lại cùng payload. **Timeout chỉ cho biết client chưa có kết quả chắc chắn**, không có nghĩa server chưa commit. Vì thế, retry thiếu khóa ổn định có thể gây thao tác trùng.

Giải pháp hoàn chỉnh cần cả hai phía. **Android** lưu lệnh bền vững bằng **Room**, ViewModel/Flow phản ánh trạng thái cho Jetpack Compose và **WorkManager** gửi lại cùng mã khi mất mạng. **Server** xác thực chủ thể, kiểm tra nội dung, áp dụng unique constraint, điều phối request đồng thời và lưu kết quả chống trùng trong cùng transaction với tác động nghiệp vụ khi có thể.

Mục tiêu là **một tác động nghiệp vụ cho một lệnh được chấp nhận trong phạm vi hợp đồng**, không phải hứa rằng toàn bộ mạng chỉ phát một request hoặc mọi hệ thống đều bảo đảm exactly-once. Hãy kiểm thử timeout sau commit, concurrency, hết hạn khóa, đổi tài khoản và đồng bộ offline trước khi đo hiệu năng và phát hành ứng dụng Android lên Google Play.
