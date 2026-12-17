# Kiểm tra máy chủ giả trả lại kết quả cũ cho R1 và từ chối R1 có nội dung khác

> **Chương:** Hàng đợi đồng bộ  
> **Bối cảnh:** Ứng dụng sổ tay ngoại tuyến trên Android dùng Kotlin và Jetpack Compose để người dùng tạo ghi chú, Room để lưu thao tác chờ gửi, ViewModel/Flow để hiển thị trạng thái và WorkManager để thử lại khi có mạng. Một lần gửi lên server có thể đã thành công dù điện thoại gặp timeout và không nhận được phản hồi. Bài học tập trung vào **kiểm tra một máy chủ giả có trạng thái**: khi nhận lại cùng mã lệnh **R1** và cùng nội dung, máy chủ phải **trả lại kết quả cũ**; khi nhận **R1 nhưng nội dung khác**, máy chủ phải **từ chối**, không tạo thêm tài nguyên.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một request POST được gửi lại sau timeout không được mặc nhiên xem là một ý định tạo mới.
2. Phân biệt **mã lệnh R1**, **nội dung lệnh A/B**, **ID tài nguyên do server cấp** và **ID của từng lượt HTTP**.
3. Định nghĩa trước **dữ kiện thử nghiệm**, **kết quả kỳ vọng** và **các bất biến** của cơ chế idempotency.
4. Viết **fake server có state** lưu kết quả theo cặp phạm vi chủ thể và request ID, thay vì trả response cố định cho mọi request.
5. Kiểm tra bằng **JUnit**: R1+A lần đầu tạo thành công; R1+A lần hai trả kết quả đã lưu; R1+B bị từ chối với mã lỗi xác định.
6. Kiểm tra thêm việc **R2+A là lệnh mới**, hai request R1+A chạy đồng thời, cùng khóa ở hai tài khoản khác nhau, và lượt retry sau một lỗi mạng.
7. Sử dụng **MockWebServer** để thử hợp đồng HTTP thực tế với header Idempotency-Key, request body, status code và response JSON.
8. Liên hệ kết quả kiểm thử với **Room transactional outbox**, WorkManager, Retrofit và trạng thái UI trong ứng dụng Android offline-first.
9. Phân biệt điều mà fake server chứng minh được với các bảo đảm cần có ở server production: transaction, unique constraint, retention, quyền truy cập và side effect ngoài database.

**Kết quả cần đạt:** Với đúng dữ liệu trong mục 2, bài kiểm thử phải chứng minh **R1+A tạo đúng một ghi chú**, **mọi retry R1+A được nhận lại note-1**, **R1+B trả 409 IDEMPOTENCY_KEY_REUSED và không thay đổi note-1**, còn **R2+B có thể tạo một ghi chú mới**.

## 2. Bộ dữ kiện chuẩn: chỉ một tình huống R1, A và B

Để mọi phép kiểm tra có thể tự đối chiếu, ta cố định dữ liệu như sau. Các tên và ID này là **fixture minh họa của bài học**, không phải dữ liệu tài khoản thật hoặc kết quả từ một server đang chạy.

| Ký hiệu | Giá trị | Vai trò |
| --- | --- | --- |
| Tài khoản xác thực | **user-A** | Phạm vi khóa của lệnh. |
| Endpoint | **POST /v1/notes** | Nghiệp vụ tạo ghi chú. |
| Mã lệnh | **R1** | Khóa idempotency giữ nguyên khi retry **một** ý định. |
| Nội dung A | title = **Lịch học**, body = **Học Kotlin** | Payload của ý định đầu tiên. |
| Nội dung B | title = **Lịch học**, body = **Học Room** | Payload khác A ở trường body. |
| Kết quả lần đầu | HTTP **201 Created**, noteId = **note-1** | Kết quả được server lưu lại cho R1+A. |
| Lỗi sử dụng lại khóa | HTTP **409 Conflict**, code = **IDEMPOTENCY_KEY_REUSED** | Trả khi R1 được gửi với B sau khi gắn với A. |
| Mã lệnh khác | **R2** | Một ý định tạo ghi chú mới, hợp lệ dù nội dung có thể trùng. |

Nội dung A:

~~~json
{
  "title": "Lịch học",
  "body": "Học Kotlin"
}
~~~

Nội dung B:

~~~json
{
  "title": "Lịch học",
  "body": "Học Room"
}
~~~

Trong thử nghiệm, **R1** được đặt cố định để dễ quan sát. Trong ứng dụng thật, operationId/idempotency key nên được tạo một lần cho mỗi ý định, thường bằng UUID ngẫu nhiên đủ mạnh, rồi lưu bền vững trước khi gửi. Không dùng chung chuỗi R1 cho các lệnh khác nhau ngoài fixture.

### 2.1. Chuỗi kiểm tra bắt buộc

~~~text
Lượt 1: user-A, R1, A
    └── Server chưa biết R1
         ├── Tạo ghi chú note-1
         └── Lưu receipt R1 → (A, HTTP 201, note-1)

Lượt 2: user-A, R1, A
    └── Server đã lưu R1 cùng A
         └── Trả lại HTTP 201 + note-1 đã lưu
             KHÔNG tạo note-2

Lượt 3: user-A, R1, B
    └── Server đã lưu R1 cùng A, B khác A
         └── HTTP 409 IDEMPOTENCY_KEY_REUSED
             KHÔNG tạo bản ghi mới
             KHÔNG sửa note-1

Lượt 4: user-A, R1, A
    └── Vẫn trả lại kết quả note-1
         (lượt 3 không làm hỏng receipt)

Lượt 5: user-A, R2, B
    └── R2 là lệnh mới
         └── Có thể tạo note-2 theo hợp đồng
~~~

**Bất biến quan trọng nhất:** sau các lượt 1–4, số lần tạo ghi chú nghiệp vụ phải bằng **1**, dù máy chủ đã nhận tới **4 lượt request**.

### 2.2. Ma trận dự đoán

| Lượt | Account | Key | Payload | HTTP | noteId/chi tiết | Số ghi chú của user-A sau lượt |
| --- | --- | --- | --- | --- | --- | ---: |
| 1 | user-A | R1 | A | 201 | Tạo **note-1** | **1** |
| 2 | user-A | R1 | A | 201 | Trả lại **note-1** | **1** |
| 3 | user-A | R1 | B | 409 | **IDEMPOTENCY_KEY_REUSED** | **1** |
| 4 | user-A | R1 | A | 201 | Vẫn **note-1** | **1** |
| 5 | user-A | R2 | B | 201 | Tạo **note-2** | **2** |

**201 ở lượt replay** là quy ước của **fake server trong bài**: server lưu và trả lại chính response status/body của lượt đầu. Một API thực có thể chọn status hoặc các header khác cho replay; bài kiểm thử cần theo **hợp đồng cụ thể của server** thay vì giả định mọi API đều trả 201 khi lặp.

## 3. Vì sao phải kiểm tra kết quả cũ, không chỉ kiểm tra mã 2xx?

Giả sử một fake server bị viết sai:

~~~text
POST R1+A lần 1 → 201 note-1
POST R1+A lần 2 → 201 note-2
~~~

Cả hai đều trả **2xx**. Nếu test chỉ kiểm tra `response.isSuccessful`, nó sẽ **PASS sai** dù máy chủ đã tạo trùng. Phải khẳng định cả hai:

1. **Response được trả lại đúng kết quả cũ**: noteId của lần hai **bằng** noteId của lần đầu, và các trường được hợp đồng yêu cầu giữ lại giống nhau.
2. **Tác dụng phụ không tăng**: số ghi chú được tạo và số receipt ghi nhận cho R1 đều không tăng khi retry.

Ngược lại, một fake server có thể trả kết quả cũ cho **mọi** request mang R1, kể cả nội dung khác:

~~~text
POST R1+A → 201 note-1
POST R1+B → 201 note-1   ← SAI: đã âm thầm bỏ yêu cầu B
~~~

Người dùng có thể hiểu nhầm rằng **“Học Room”** đã được lưu, trong khi note-1 vẫn chứa **“Học Kotlin”**. Vì vậy, kiểm tra **R1+B trả 409 và không sửa dữ liệu** là phần không thể thiếu.

### 3.1. Ba loại ID dễ bị nhầm

| Định danh | Ví dụ | Đổi khi retry? |
| --- | --- | --- |
| **Idempotency key / operationId** | R1 | **Không**, nếu vẫn là cùng ý định A. |
| **ID request mạng hoặc trace ID** | http-001, http-002 | Có thể khác nhau mỗi lượt HTTP. |
| **ID ghi chú server** | note-1 | Được tạo ở lần đầu; những lần replay phải nhận lại **note-1**, không có note mới. |

**Key mới cho ý định mới:** R2+B là một lệnh tạo ghi chú khác. Nếu người dùng chủ động tạo ghi chú thứ hai có đúng nội dung A, R2+A cũng có thể hợp lệ; không được lấy **hash nội dung** làm cơ chế duy nhất để coi mọi nội dung giống nhau là cùng một ý định.

### 3.2. Payload phải bất biến trong phạm vi R1

~~~text
R1 ↔ A: hợp lệ lần đầu và hợp lệ khi retry
R1 ↔ B: xung đột, vì R1 đã được gắn với A
R2 ↔ B: hợp lệ, vì đây là lệnh mới
~~~

Ứng dụng Android phải giữ **snapshot A** trong hàng đợi Room thay vì đọc lại TextField mới khi Worker retry R1. Nếu người dùng sửa bản nháp từ A sang B, một thao tác lưu mới phải được hình thành với **operationId mới**, không thay payload của R1.

## 4. Thiết kế hợp đồng HTTP cho fake server

Request lần đầu:

~~~http
POST /v1/notes HTTP/1.1
Host: localhost
Content-Type: application/json
Idempotency-Key: R1

{"title":"Lịch học","body":"Học Kotlin"}
~~~

Response trong bài:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "noteId": "note-1",
  "operationId": "R1",
  "title": "Lịch học",
  "body": "Học Kotlin"
}
~~~

Khi gửi lại cùng header/body, fake server trả **cùng status và JSON có cùng dữ liệu**, không tạo ghi chú khác. Khi gửi khác body:

~~~http
POST /v1/notes HTTP/1.1
Host: localhost
Content-Type: application/json
Idempotency-Key: R1

{"title":"Lịch học","body":"Học Room"}
~~~

Response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "Khóa R1 đã được dùng cho nội dung khác."
}
~~~

**Đây là hợp đồng minh họa được cố định cho bài kiểm thử.** Không có phép màu HTTP nào tự triển khai điều đó chỉ vì request có header **Idempotency-Key**; chính logic server hoặc mock dispatcher phải so sánh khóa, payload và lưu kết quả.

### 4.1. Phạm vi khóa phải có chủ thể và loại lệnh

Một receipt không nên chỉ được tra cứu bằng chuỗi **R1** trên toàn bộ hệ thống. Một thiết kế hợp lý là:

~~~text
receipt key = (authenticatedAccountId, commandKind, operationId)
             (user-A, CREATE_NOTE, R1)
~~~

Điều này tránh trả dữ liệu của **user-A** cho **user-B** chỉ vì hai người dùng ngẫu nhiên có cùng ID lệnh. Trên server thật, **authenticatedAccountId** phải lấy từ phiên đã xác thực và được kiểm tra quyền, không phải một header do bất kỳ client nào cũng có thể giả mạo.

### 4.2. Kết quả cần được giữ bao lâu?

Máy chủ phải công bố **thời gian giữ receipt**. Nếu khóa R1 đã hết hạn và không còn dữ liệu đối soát, một request được gửi lại sau nhiều ngày có thể bị coi là lệnh mới. Fake server trong bài giữ kết quả **tới khi object bị hủy/reset**, để test đơn giản và xác định; điều đó **không phải** bảo đảm về TTL của hệ thống production.

Trong ứng dụng offline, thời hạn retry phải phù hợp với thời hạn server giữ idempotency record, hoặc có cách đối soát bằng ID tài nguyên/operation status lâu hơn.

## 5. Cài đặt fake server có trạng thái bằng Kotlin thuần

Trước khi tích hợp HTTP, hãy viết một **fake server ở tầng nghiệp vụ** không phụ thuộc Android hoặc network. Cách này cho phép kiểm tra logic chống trùng thật nhanh với **local JVM unit test**.

Fake server cần giữ hai tập dữ liệu riêng:

1. **Ghi chú đã tạo** để đo số tác dụng phụ nghiệp vụ.
2. **Receipt của lệnh** để biết R1 đã được xử lý với payload nào và kết quả nào phải được trả lại.

### 5.1. Các kiểu dữ liệu và phản hồi

Tạo file **FakeNotesServer.kt** trong source set dành cho test (ví dụ `src/test/kotlin`):

~~~kotlin
package com.example.syncqueue

data class CreateNotePayload(
    val title: String,
    val body: String
)

data class CreatedNoteResponse(
    val noteId: String,
    val operationId: String,
    val title: String,
    val body: String
)

sealed interface FakeReply {
    data class Created(
        val httpStatus: Int,
        val body: CreatedNoteResponse
    ) : FakeReply

    data class Rejected(
        val httpStatus: Int,
        val code: String,
        val message: String
    ) : FakeReply
}

private data class ReceiptKey(
    val authenticatedAccountId: String,
    val commandKind: String,
    val operationId: String
)

private data class SavedReceipt(
    val originalPayload: CreateNotePayload,
    val originalReply: FakeReply.Created
)

class FakeNotesServer {
    private val lock = Any()
    private var nextNoteNumber = 1L

    private val receipts =
        mutableMapOf<ReceiptKey, SavedReceipt>()
    private val createdNotes =
        mutableListOf<CreatedNoteResponse>()

    fun createNote(
        authenticatedAccountId: String,
        operationId: String,
        payload: CreateNotePayload
    ): FakeReply = synchronized(lock) {

        if (
            authenticatedAccountId.isBlank() ||
            operationId.isBlank() ||
            payload.title.isBlank()
        ) {
            return@synchronized FakeReply.Rejected(
                httpStatus = 400,
                code = "INVALID_REQUEST",
                message = "Thiếu chủ thể, mã lệnh hoặc tiêu đề."
            )
        }

        val key = ReceiptKey(
            authenticatedAccountId = authenticatedAccountId,
            commandKind = "CREATE_NOTE",
            operationId = operationId
        )

        val previous = receipts[key]
        if (previous != null) {
            if (previous.originalPayload == payload) {
                // Return đúng response đã lưu, không tạo note mới.
                return@synchronized previous.originalReply
            }

            return@synchronized FakeReply.Rejected(
                httpStatus = 409,
                code = "IDEMPOTENCY_KEY_REUSED",
                message = "Khóa đã được dùng cho nội dung khác."
            )
        }

        // Khóa chưa được sử dụng trong phạm vi tài khoản/lệnh.
        val created = CreatedNoteResponse(
            noteId = "note-" + nextNoteNumber,
            operationId = operationId,
            title = payload.title,
            body = payload.body
        )
        nextNoteNumber += 1

        val firstReply = FakeReply.Created(
            httpStatus = 201,
            body = created
        )

        createdNotes.add(created)
        receipts[key] = SavedReceipt(
            originalPayload = payload,
            originalReply = firstReply
        )
        firstReply
    }

    fun createdNoteCount(): Int = synchronized(lock) {
        createdNotes.size
    }

    fun receiptCount(): Int = synchronized(lock) {
        receipts.size
    }

    fun snapshotOfCreatedNotes(): List<CreatedNoteResponse> =
        synchronized(lock) {
            createdNotes.toList()
        }
}
~~~

**Các đặc điểm được cố ý thiết kế:**

- **CreateNotePayload** là `data class`, nên so sánh `==` kiểm tra giá trị của cả **title** và **body**; B khác A ngay khi `body` đổi.
- **ReceiptKey** có **authenticatedAccountId**, **CREATE_NOTE**, **operationId**. Khóa R1 của user-A không đụng với R1 của user-B trong fake.
- **SavedReceipt** giữ **payload ban đầu** và **FakeReply.Created ban đầu**. Retry đúng nhận chính đối tượng response đã lưu, thay vì tạo một response mới với ID khác.
- **synchronized(lock)** bao trọn thao tác **tìm receipt → quyết định tạo → ghi dữ liệu và receipt**, để hai thread cùng gửi R1+A không cùng tạo note-1 và note-2.
- **createdNoteCount** đo tác dụng phụ thực sự trong fake; **receiptCount** đo số mã lệnh đã chấp nhận.
- Fake kiểm tra một số dữ liệu đầu vào cơ bản nhưng **không tự xử lý xác thực thật**, rate limiting, transaction CSDL, timeout mạng hay retention.

### 5.2. Vì sao không dùng một MutableMap không có khóa?

Code dễ mắc race:

~~~kotlin
// Sai trong môi trường đồng thời:
val existing = receipts[key]
if (existing == null) {
    val newNote = createBusinessNote()
    receipts[key] = saveResult(newNote)
}
~~~

Hai request cùng tới có thể đều thấy **existing == null** trước khi request nào chèn receipt; từ đó **cả hai tạo ghi chú**. Trong fake JVM, `synchronized` bảo vệ vùng quyết định. Ở server production nhiều tiến trình hoặc nhiều instance, khóa trong một object JVM **không đủ**; cần ràng buộc unique bền vững và transaction/lock ở hệ lưu trữ hoặc cơ chế tương đương.

### 5.3. Fake lưu cả kết quả, không chỉ cờ “đã thấy R1”

Nếu map chỉ lưu `R1 -> true`, server có thể biết không nên tạo lại nhưng **không biết noteId của lần đầu** để trả cho client. Sau timeout, Android cần nhận lại kết quả cũ để ghi **serverNoteId** vào Room. Vì vậy receipt phải giữ **kết quả đã xác nhận**, hoặc giữ một tham chiếu bền vững đủ để tái dựng kết quả theo hợp đồng.

## 6. Viết unit test ba phép kiểm tra trọng tâm

Dùng JUnit4 để chạy trong `src/test`. Ví dụ dưới đây không cần emulator vì FakeNotesServer là Kotlin thuần.

### 6.1. R1+A lần đầu tạo note-1

~~~kotlin
package com.example.syncqueue

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FakeNotesServerTest {
    private val payloadA = CreateNotePayload(
        title = "Lịch học",
        body = "Học Kotlin"
    )

    private val payloadB = CreateNotePayload(
        title = "Lịch học",
        body = "Học Room"
    )

    @Test
    fun firstR1CreatesExactlyOneNote() {
        val server = FakeNotesServer()

        val reply = server.createNote(
            authenticatedAccountId = "user-A",
            operationId = "R1",
            payload = payloadA
        )

        assertTrue(reply is FakeReply.Created)
        val created = reply as FakeReply.Created
        assertEquals(201, created.httpStatus)
        assertEquals("note-1", created.body.noteId)
        assertEquals("R1", created.body.operationId)
        assertEquals("Học Kotlin", created.body.body)
        assertEquals(1, server.createdNoteCount())
        assertEquals(1, server.receiptCount())
    }

    @Test
    fun retryR1WithSameAReplaysOriginalResult() {
        val server = FakeNotesServer()

        val first = server.createNote("user-A", "R1", payloadA)
        val retry = server.createNote("user-A", "R1", payloadA)

        // FakeReply là data class: so sánh status + nội dung.
        assertEquals(first, retry)
        assertTrue(retry is FakeReply.Created)
        val result = retry as FakeReply.Created
        assertEquals("note-1", result.body.noteId)
        assertEquals(1, server.createdNoteCount())
        assertEquals(1, server.receiptCount())
    }

    @Test
    fun r1WithDifferentBReturns409AndDoesNotMutateNote() {
        val server = FakeNotesServer()

        val first = server.createNote("user-A", "R1", payloadA)
        val notesBefore = server.snapshotOfCreatedNotes()

        val conflict = server.createNote("user-A", "R1", payloadB)

        assertTrue(conflict is FakeReply.Rejected)
        val rejected = conflict as FakeReply.Rejected
        assertEquals(409, rejected.httpStatus)
        assertEquals("IDEMPOTENCY_KEY_REUSED", rejected.code)
        assertEquals(notesBefore, server.snapshotOfCreatedNotes())
        assertEquals(1, server.createdNoteCount())
        assertEquals(1, server.receiptCount())

        // Một request sai không được thay receipt của R1.
        val replay = server.createNote("user-A", "R1", payloadA)
        assertEquals(first, replay)
    }
}
~~~

**Bộ test tối thiểu phải kiểm tra cả phản hồi lẫn side effect.** Nếu chỉ kiểm tra HTTP 409 mà không kiểm tra `snapshotOfCreatedNotes()`, fake server có thể đã tạo thêm dữ liệu trước khi từ chối. Nếu chỉ kiểm tra `createdNoteCount == 1` mà không kiểm tra response, client vẫn có thể nhận một ID sai.

### 6.2. Kết quả kỳ vọng của ba test

| Test | Kết quả HTTP/đối tượng | Số note | Số receipt |
| --- | --- | ---: | ---: |
| firstR1CreatesExactlyOneNote | 201, note-1, R1, A | 1 | 1 |
| retryR1WithSameAReplaysOriginalResult | Lượt 2 **bằng** lượt 1, note-1 | 1 | 1 |
| r1WithDifferentBReturns409AndDoesNotMutateNote | 409 IDEMPOTENCY_KEY_REUSED, dữ liệu cũ giữ nguyên | 1 | 1 |

Đây là kết quả **mong đợi theo code và fixture**, chưa phải đầu ra đã được chạy trên máy người học. Khi test thất bại, cần quan sát đối tượng thật và xác định bất biến nào bị vi phạm.

## 7. Thử chuỗi dài: sau một lần dùng sai R1, kết quả cũ vẫn tồn tại

Một test tốt nên kiểm tra **đường đi trọn vẹn**, không chỉ các tình huống độc lập trên những fake server mới.

~~~kotlin
@Test
fun r1ConflictDoesNotPoisonReceiptAndR2IsNewCommand() {
    val server = FakeNotesServer()
    val a = CreateNotePayload("Lịch học", "Học Kotlin")
    val b = CreateNotePayload("Lịch học", "Học Room")

    val first = server.createNote("user-A", "R1", a)
    val same = server.createNote("user-A", "R1", a)
    val invalidReuse = server.createNote("user-A", "R1", b)
    val sameAgain = server.createNote("user-A", "R1", a)

    assertEquals(first, same)
    assertEquals(first, sameAgain)
    assertTrue(invalidReuse is FakeReply.Rejected)
    assertEquals(1, server.createdNoteCount())

    val secondCommand = server.createNote("user-A", "R2", b)
    assertTrue(secondCommand is FakeReply.Created)
    assertEquals(
        "note-2",
        (secondCommand as FakeReply.Created).body.noteId
    )
    assertEquals(2, server.createdNoteCount())
    assertEquals(2, server.receiptCount())
}
~~~

Đoạn test này đặt trong cùng class **FakeNotesServerTest** ở mục 6 hoặc một class test mới có các import JUnit tương đương.

**Bài học:** 409 của R1+B không nên làm mất receipt gốc. Nếu fake ghi đè `receipts[R1]` bằng payload B, một lần retry R1+A sau đó sẽ bị từ chối hoặc trả kết quả sai, khiến hệ thống không thể đối soát sự cố timeout ban đầu.

### 7.1. R2+A vẫn hợp lệ nếu đó là một ý định mới

Giả sử người dùng chủ động nhấn **Tạo ghi chú** lần nữa với đúng nội dung A. Mã lệnh phải khác:

~~~text
R1 + A → note-1
R1 + A → note-1 (replay)
R2 + A → note-2 (lệnh mới)
~~~

Vì vậy, đừng lấy **hash(title, body)** làm idempotency key. Hai ý định hợp lệ có thể có payload giống hệt nhau. Hash/fingerprint chỉ nên giúp **kiểm tra nội dung bất biến của một key đã được cấp**.

## 8. Kiểm tra đồng thời: hai request R1+A cùng đến một lúc

Ở màn hình Android, hai thao tác có thể được phát quá gần nhau; WorkManager cũng có thể retry một request khi kết quả lần trước chưa được ghi nhận. Trên server, hai request cùng key đôi khi cùng đến **trước khi request đầu hoàn tất**.

Nếu fake server xử lý kiểu **SELECT xem có key chưa → tạo note → ghi key** mà không bảo vệ nguyên tử, cả hai thread có thể cùng tạo ghi chú.

### 8.1. Dùng CountDownLatch để bắt đầu cùng thời điểm

~~~kotlin
import java.util.concurrent.Callable
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@Test
fun concurrentR1RequestsCreateOnlyOneNote() {
    val server = FakeNotesServer()
    val payload = CreateNotePayload(
        "Lịch học",
        "Học Kotlin"
    )

    val pool = Executors.newFixedThreadPool(8)
    val start = CountDownLatch(1)
    try {
        val futures = (1..24).map {
            pool.submit(Callable {
                start.await()
                server.createNote("user-A", "R1", payload)
            })
        }

        // Giải phóng cùng tín hiệu; lịch thực thi có thể xen kẽ.
        start.countDown()
        val replies = futures.map {
            it.get(5, TimeUnit.SECONDS)
        }

        assertEquals(24, replies.size)
        assertTrue(replies.all {
            it is FakeReply.Created
        })
        val first = replies.first()
        assertTrue(replies.all { it == first })
        assertEquals(1, server.createdNoteCount())
        assertEquals(1, server.receiptCount())
    } finally {
        pool.shutdownNow()
    }
}
~~~

Đoạn test này có thể đặt trong class JUnit trong `src/test`; các import được liệt kê để rõ những dependency ở JVM. **CountDownLatch** giúp các task đợi một tín hiệu chung, nhưng không bảo đảm cả 24 thread cùng thực thi một lệnh CPU chính xác một nanosecond; mục đích là tạo tranh chấp và quan sát tính nguyên tử.

**Kết quả kỳ vọng:** cả 24 lượt nhận kết quả bằng nhau, chỉ **một note**, một receipt. Nếu loại bỏ `synchronized` khỏi fake, test có thể phát hiện race; test có thể cần lặp hoặc tạo barrier cụ thể hơn để tăng xác suất phát hiện.

### 8.2. R1+A và R1+B đến đồng thời thì sao?

Giả sử chưa có receipt R1, hai request đến cạnh tranh:

~~~text
Thread A: R1 + A ──┐
                   ├── Cạnh tranh để chiếm key R1
Thread B: R1 + B ──┘

Chỉ một payload được chấp nhận đầu tiên.
Payload còn lại phải nhận 409.
Số ghi chú được tạo = 1.
~~~

Khi hai thread bắt đầu đồng thời, bạn **không thể xác định trước A hay B thắng** nếu không điều khiển thứ tự. Test đúng nên kiểm tra bất biến thay vì hardcode rằng A luôn thắng:

~~~kotlin
@Test
fun differentPayloadsWithConcurrentR1CannotBothSucceed() {
    val server = FakeNotesServer()
    val a = CreateNotePayload("Lịch học", "Học Kotlin")
    val b = CreateNotePayload("Lịch học", "Học Room")

    val start = CountDownLatch(1)
    val pool = Executors.newFixedThreadPool(2)
    try {
        val firstFuture = pool.submit(Callable {
            start.await()
            server.createNote("user-A", "R1", a)
        })
        val secondFuture = pool.submit(Callable {
            start.await()
            server.createNote("user-A", "R1", b)
        })
        start.countDown()

        val replies = listOf(
            firstFuture.get(5, TimeUnit.SECONDS),
            secondFuture.get(5, TimeUnit.SECONDS)
        )

        assertEquals(
            1,
            replies.count { it is FakeReply.Created }
        )
        assertEquals(
            1,
            replies.count {
                it is FakeReply.Rejected &&
                    it.httpStatus == 409 &&
                    it.code == "IDEMPOTENCY_KEY_REUSED"
            }
        )
        assertEquals(1, server.createdNoteCount())
        assertEquals(1, server.receiptCount())
    } finally {
        pool.shutdownNow()
    }
}
~~~

**Đúng về logic:** kết quả cuối chứa một receipt gắn R1 với **một** payload. **Sai:** hai payload được tạo thành hai ghi chú; hoặc payload B âm thầm thay payload A của receipt cũ.

### 8.3. Khác tài khoản thì không chia sẻ receipt

~~~kotlin
@Test
fun sameR1FromDifferentAccountsDoesNotLeakResults() {
    val server = FakeNotesServer()
    val a = CreateNotePayload("Lịch học", "Học Kotlin")

    val accountA = server.createNote("user-A", "R1", a)
        as FakeReply.Created
    val accountB = server.createNote("user-B", "R1", a)
        as FakeReply.Created

    assertEquals("note-1", accountA.body.noteId)
    assertEquals("note-2", accountB.body.noteId)
    assertEquals(2, server.createdNoteCount())
    assertEquals(2, server.receiptCount())

    val replayA = server.createNote("user-A", "R1", a)
    assertEquals(accountA, replayA)
}
~~~

Fake server coi mỗi account/commandKind/operationId là một phạm vi riêng. Tuy nhiên, đây **không phải kiểm thử xác thực thật**: trong code fake, accountId được truyền trực tiếp từ test. Server production phải lấy danh tính đáng tin từ phiên được xác thực, xác minh quyền và không cho một request tự chọn accountId của người khác bằng body/header tùy ý.

## 9. Mô phỏng “server đã commit nhưng Android mất phản hồi”

Đây là tình huống quan trọng nhất của hàng đợi đồng bộ offline-first. Một lệnh đã được server chấp nhận nhưng mạng đứt trước khi response tới điện thoại.

~~~text
Android                              Fake Server
   │                                     │
   │        R1 + A                       │
   ├────────────────────────────────────►│
   │                                     │ Tạo note-1
   │                                     │ Lưu receipt R1/A
   │          phản hồi bị mất            │
   │◄ - - - - - - - - - - - - - - - - - -┤
   │                                     │
   │       SocketTimeoutException        │
   │       Room giữ R1+A ở PENDING       │
   │                                     │
   │       Retry R1 + A                  │
   ├────────────────────────────────────►│
   │                                     │ Receipt đã có
   │◄────────────────────────────────────┤ 201 + note-1
   │                                     │
   ▼                                     ▼
Worker ACK R1 sau xác nhận; server chỉ tạo 1 note.
~~~

### 9.1. Fake transport cố ý đánh rơi phản hồi một lần

~~~kotlin
import java.net.SocketTimeoutException

class DropFirstSuccessTransport(
    private val server: FakeNotesServer
) {
    private var shouldDrop = true

    fun send(
        userId: String,
        operationId: String,
        payload: CreateNotePayload
    ): FakeReply {
        val reply = server.createNote(userId, operationId, payload)

        if (shouldDrop && reply is FakeReply.Created) {
            shouldDrop = false
            // Mô phỏng: server đã xử lý và lưu kết quả,
            // nhưng phía Android chỉ thấy timeout.
            throw SocketTimeoutException("Simulated lost response")
        }
        return reply
    }
}
~~~

### 9.2. Test đối soát sau timeout

~~~kotlin
@Test
fun timeoutAfterServerCommitRetriesR1AndReplaysNote1() {
    val server = FakeNotesServer()
    val transport = DropFirstSuccessTransport(server)
    val a = CreateNotePayload("Lịch học", "Học Kotlin")

    var timedOut = false
    try {
        transport.send("user-A", "R1", a)
    } catch (expected: SocketTimeoutException) {
        timedOut = true
    }

    assertTrue(timedOut)
    // Dù Android không nhận response, server đã commit.
    assertEquals(1, server.createdNoteCount())
    assertEquals(1, server.receiptCount())

    val retry = transport.send("user-A", "R1", a)
    assertTrue(retry is FakeReply.Created)
    val replayed = retry as FakeReply.Created
    assertEquals(201, replayed.httpStatus)
    assertEquals("note-1", replayed.body.noteId)
    assertEquals("R1", replayed.body.operationId)
    assertEquals(1, server.createdNoteCount())
}
~~~

Test này chứng minh logic trong **fake transport và fake server**. Nó chưa chứng minh SocketTimeout thực trên OkHttp hay thời điểm commit của database production. Muốn kiểm tra ở tầng HTTP, ta dùng MockWebServer ở phần tiếp theo; muốn chứng minh durability sau server restart, cần một database/receipt store bền vững thay vì một Map trong RAM.

### 9.3. Vì sao không chỉ mô phỏng mất mạng trước khi gửi?

Nếu client mất mạng **trước khi request rời thiết bị**, server chưa nhận R1. Lần gửi sau có thể tạo note-1 một cách bình thường ngay cả khi server **không hỗ trợ idempotency**. Test đó không thể phát hiện lỗi tạo trùng khi **response bị mất sau commit**.

Để kiểm tra đúng rủi ro, fake phải thực hiện theo thứ tự:

1. Nhận lệnh R1+A.
2. **Lưu side effect và receipt**.
3. Làm mất phản hồi đến client.
4. Để client gửi lại **R1+A**, không tạo R2.
5. Đối chiếu số note và noteId.

Nếu bạn đặt lỗi mạng ngay ở bước 1, test quá yếu và có thể PASS với server không có cơ chế chống trùng.

## 10. Nâng cấp kiểm thử: MockWebServer và hợp đồng HTTP thực tế

Unit test FakeNotesServer kiểm tra **quy tắc nghiệp vụ**. Nhưng trong ứng dụng Android còn một tầng quan trọng: header và body HTTP thật mà Retrofit/OkHttp gửi đi. Một bug interceptor có thể tạo lại ID trên mỗi request, hoặc client serialization có thể làm payload khác dữ liệu lưu trong Room.

**MockWebServer** cung cấp một HTTP server chạy ngay trong môi trường test. Nó không yêu cầu backend bên ngoài, nhưng có thể nhận request thật từ Retrofit và trả response có trạng thái qua **Dispatcher**.

### 10.1. Dependency và cấu trúc tệp

Ví dụ dành cho **local JVM test** với bộ API **okhttp3.mockwebserver** và **Retrofit 2** tương thích:

~~~text
app/src/test/kotlin/com/example/syncqueue/
    FakeNotesServer.kt
    FakeNotesServerTest.kt
    StatefulNotesDispatcher.kt
    NotesHttpContractTest.kt
~~~

Các dependency thử nghiệm cần được cấu hình theo phiên bản dùng trong dự án:

| Thành phần | Vai trò |
| --- | --- |
| **junit:junit** | JUnit4 assertions và test runner. |
| **com.squareup.okhttp3:mockwebserver** | HTTP server giả và RecordedRequest. |
| **com.squareup.retrofit2:retrofit** | Gọi API bằng interface suspend. |
| **com.squareup.retrofit2:converter-gson** | Chuyển đổi JSON request/response cho ví dụ. |
| **com.google.code.gson:gson** | Parse body JSON trong dispatcher và đọc lỗi. |
| **kotlinx-coroutines-core** | runBlocking để gọi hàm suspend trong local test. |

**Lưu ý phiên bản:** Package và constructor của MockWebServer có thể khác giữa các major version của OkHttp; code bên dưới dùng API thường gặp trong **OkHttp 4.x**. Nếu dùng bộ OkHttp mới hơn, đối chiếu tài liệu và đồng bộ version với Retrofit/test dependencies. Không thêm nhiều phiên bản OkHttp không tương thích vào cùng classpath.

### 10.2. Dispatcher dùng chung FakeNotesServer

**Điểm khác với MockWebServer.enqueue():** Nếu chỉ enqueue một danh sách cố định 201, 201, 409, test có thể PASS dù server **không hề đọc Idempotency-Key hoặc so sánh payload**. Cần một dispatcher **tự kiểm tra request và giữ state**.

~~~kotlin
package com.example.syncqueue

import com.google.gson.Gson
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.RecordedRequest

class StatefulNotesDispatcher(
    private val fake: FakeNotesServer,
    private val testAccountId: String = "user-A"
) : Dispatcher() {

    private val gson = Gson()

    override fun dispatch(
        request: RecordedRequest
    ): MockResponse {

        val path = request.path?.substringBefore("?")
        if (request.method != "POST" || path != "/v1/notes") {
            return jsonError(404, "ROUTE_NOT_FOUND")
        }

        val operationId = request.getHeader("Idempotency-Key")
            ?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?: return jsonError(400, "MISSING_IDEMPOTENCY_KEY")

        val payload = try {
            gson.fromJson(
                request.body.readUtf8(),
                CreateNotePayload::class.java
            )
        } catch (invalid: Exception) {
            null
        }

        if (
            payload == null ||
            payload.title.isNullOrBlank() ||
            payload.body == null
        ) {
            return jsonError(400, "INVALID_BODY")
        }

        // testAccountId được cấu hình trong test, không lấy từ
        // header do một client bên ngoài tùy ý gửi.
        val reply = fake.createNote(
            authenticatedAccountId = testAccountId,
            operationId = operationId,
            payload = payload
        )

        return when (reply) {
            is FakeReply.Created ->
                MockResponse()
                    .setResponseCode(reply.httpStatus)
                    .addHeader("Content-Type", "application/json")
                    .setBody(gson.toJson(reply.body))

            is FakeReply.Rejected ->
                MockResponse()
                    .setResponseCode(reply.httpStatus)
                    .addHeader("Content-Type", "application/json")
                    .setBody(
                        gson.toJson(
                            mapOf(
                                "code" to reply.code,
                                "message" to reply.message
                            )
                        )
                    )
        }
    }

    private fun jsonError(
        status: Int,
        code: String
    ): MockResponse =
        MockResponse()
            .setResponseCode(status)
            .addHeader("Content-Type", "application/json")
            .setBody(gson.toJson(mapOf("code" to code)))
}
~~~

**Đọc kỹ ranh giới bảo mật:** `testAccountId` là **ngữ cảnh giả lập cố định do test thiết lập**, không phải cách xác thực production. Trong server thật, account phải được xác định qua token/session đã kiểm tra và phép phân quyền tương ứng. Cũng không nên trả lại response chứa nội dung riêng tư của user-A cho user-B chỉ vì hai request cùng mang R1.

Dispatcher chủ động kiểm tra **HTTP method, path, header Idempotency-Key và JSON body**. Nó gọi FakeNotesServer để quyết định response; do vậy test HTTP sẽ thất bại nếu header bị thiếu hoặc payload thay đổi mà key vẫn cũ.

### 10.3. Khai báo Retrofit dành cho test

~~~kotlin
package com.example.syncqueue

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.Header
import retrofit2.http.POST

interface TestNotesApi {
    @POST("v1/notes")
    suspend fun createNote(
        @Header("Idempotency-Key") operationId: String,
        @Body payload: CreateNotePayload
    ): Response<CreatedNoteResponse>
}
~~~

Ở đây **@Header** nhận operationId được truyền từ caller. Không sinh UUID trong interceptor hoặc trong hàm createNote vì điều đó sẽ phá vỡ retry R1+A.

### 10.4. Test từ Retrofit đến MockWebServer

~~~kotlin
package com.example.syncqueue

import com.google.gson.JsonParser
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockWebServer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class NotesHttpContractTest {

    @Test
    fun r1MustReplayOriginalAndRejectChangedPayload() =
        runBlocking {
            val fake = FakeNotesServer()
            val server = MockWebServer()
            server.dispatcher = StatefulNotesDispatcher(fake)
            server.start()

            try {
                val retrofit = Retrofit.Builder()
                    .baseUrl(server.url("/"))
                    .client(OkHttpClient())
                    .addConverterFactory(GsonConverterFactory.create())
                    .build()
                val api = retrofit.create(TestNotesApi::class.java)

                val a = CreateNotePayload(
                    title = "Lịch học",
                    body = "Học Kotlin"
                )
                val b = CreateNotePayload(
                    title = "Lịch học",
                    body = "Học Room"
                )

                // Lượt 1: R1 + A được chấp nhận.
                val first = api.createNote("R1", a)
                assertEquals(201, first.code())
                assertNotNull(first.body())
                assertEquals("note-1", first.body()?.noteId)
                assertEquals("R1", first.body()?.operationId)

                // Lượt 2: cùng R1 + A, kết quả cũ phải được replay.
                val retry = api.createNote("R1", a)
                assertEquals(first.code(), retry.code())
                assertEquals(first.body(), retry.body())
                assertEquals(1, fake.createdNoteCount())

                // Lượt 3: R1 + B bị từ chối, không ghi thêm dữ liệu.
                val changed = api.createNote("R1", b)
                assertEquals(409, changed.code())
                assertFalse(changed.isSuccessful)
                val errorJson = changed.errorBody()?.string()
                assertNotNull(errorJson)
                val code = JsonParser.parseString(errorJson)
                    .asJsonObject.get("code").asString
                assertEquals("IDEMPOTENCY_KEY_REUSED", code)
                assertEquals(1, fake.createdNoteCount())

                // Lượt 4: một lần dùng sai không làm hỏng receipt.
                val again = api.createNote("R1", a)
                assertEquals(first.body(), again.body())

                // Lượt 5: R2 + B là một ý định tạo mới.
                val newCommand = api.createNote("R2", b)
                assertEquals(201, newCommand.code())
                assertEquals("note-2", newCommand.body()?.noteId)
                assertEquals(2, fake.createdNoteCount())

                // Kiểm tra HTTP thực sự mang đúng key.
                assertEquals(5, server.requestCount)
                val keys = (1..5).map {
                    server.takeRequest()
                        .getHeader("Idempotency-Key")
                }
                assertEquals(
                    listOf("R1", "R1", "R1", "R1", "R2"),
                    keys
                )
            } finally {
                server.shutdown()
            }
        }
}
~~~

**Những điều test này kiểm tra trực tiếp:** Retrofit đã gửi đúng header và JSON, MockWebServer đã đọc chúng, server giả dùng state để đưa ra quyết định, response JSON được Retrofit parse và số note được tạo là đúng.

**Những điều test chưa chứng minh:** khả năng giữ receipt sau khi server restart, an toàn giữa nhiều server instance thật, transaction CSDL production hoặc xử lý lệnh thanh toán/email ở dịch vụ khác. Những điều đó cần kiểm thử tích hợp server và cơ chế lưu bền vững riêng.

### 10.5. Không được “diễn” kết quả bằng hàng đợi response cứng

Đoạn sau **không kiểm tra được idempotency logic**:

~~~kotlin
// Không đủ để chứng minh server chống trùng:
mockWebServer.enqueue(MockResponse().setResponseCode(201))
mockWebServer.enqueue(MockResponse().setResponseCode(201))
mockWebServer.enqueue(MockResponse().setResponseCode(409))
~~~

Tại sao? Vì nếu client gửi **R8** hoặc payload B từ lượt đầu tiên, ba response đó vẫn xuất hiện theo thứ tự đã enqueue. Test chỉ chứng minh một kịch bản trao đổi được dàn sẵn, không chứng minh server **đọc và ràng buộc R1 với A**.

**Stateful Dispatcher** giải quyết điểm này bằng cách đưa request thực tế qua một bộ lưu receipt và so sánh nội dung.

## 11. Gắn bài test với hàng đợi đồng bộ Android

Trong ứng dụng ghi chú ngoại tuyến, **R1** không nên là một chuỗi mới được tạo ngay lúc gửi HTTP. Nó phải là **operationId của bản ghi đã lưu trong Room trước khi WorkManager yêu cầu đồng bộ**.

### 11.1. Đường đi đúng của một lệnh

~~~text
Compose: Người dùng bấm "Tạo ghi chú"
                    │
                    ▼
ViewModel lấy snapshot payload A
                    │
                    ▼
Repository hình thành operationId = R1
                    │
                    ▼
Room transaction:
    - Lưu bản ghi note local / trạng thái PENDING
    - INSERT outbox(operationId=R1, payload=A, PENDING)
                    │
                    ▼
COMMIT
                    │
                    ▼
WorkManager enqueue yêu cầu đồng bộ
                    │
                    ▼
Worker đọc outbox R1+A
                    │
                    ▼
Retrofit gửi Idempotency-Key: R1
                    │
       ┌────────────┴──────────────┐
       ▼                           ▼
    201/200 ACK           Timeout/IOException
       │                           │
       ▼                           ▼
Room xóa/ACK R1           Room giữ R1+A PENDING
và cập nhật serverId       WorkManager retry cùng R1+A
~~~

**Tại sao cần lưu trước khi enqueue?** Nếu process bị hủy sau local commit nhưng trước WorkManager, dữ liệu Room vẫn giữ R1+A. Một cơ chế **reconcile** sau khi mở lại app có thể tìm hàng PENDING và lên lịch gửi tiếp, **không tạo R2 để thay thế R1**.

### 11.2. Entity hàng đợi tối giản

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "pending_create_notes")
data class PendingCreateNote(
    @PrimaryKey val operationId: String,
    val accountId: String,
    val titleSnapshot: String,
    val bodySnapshot: String,
    val state: String = "PENDING",
    val remoteNoteId: String? = null,
    val createdAtMillis: Long
)
~~~

**Nguyên tắc:**

- **operationId** là khóa chính và được sinh một lần khi người dùng tạo ý định.
- **titleSnapshot/bodySnapshot** cố định cho R1. Retry không dùng giá trị TextField đang bị sửa.
- **accountId** giữ ranh giới phiên; không lấy token tài khoản khác để gửi lệnh của người đã đăng xuất.
- **PENDING** có nghĩa **chưa có xác nhận cuối cùng được lưu cục bộ**; có thể server đã nhận và commit.
- **remoteNoteId** chỉ được cập nhật khi đã nhận một ACK hợp lệ và ghi vào Room.

Trong hệ thống đầy đủ, cần thêm bảng notes cho hiển thị offline, trạng thái BLOCKED/FAILED, phiên bản server và transaction tạo note+outbox. Entity này chỉ mô tả **phần dữ liệu thiết yếu của ca kiểm tra R1**.

### 11.3. DAO cho phép xem lại trạng thái sau retry

~~~kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface PendingCreateNoteDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(command: PendingCreateNote)

    @Query(
        "SELECT * FROM pending_create_notes " +
            "WHERE operationId = :operationId LIMIT 1"
    )
    suspend fun find(operationId: String): PendingCreateNote?

    @Query(
        "SELECT * FROM pending_create_notes " +
            "WHERE accountId = :accountId AND state = 'PENDING' " +
            "ORDER BY createdAtMillis, operationId"
    )
    suspend fun pending(accountId: String): List<PendingCreateNote>

    @Query(
        "UPDATE pending_create_notes " +
            "SET state = 'SUCCEEDED', remoteNoteId = :remoteId " +
            "WHERE operationId = :operationId AND state = 'PENDING'"
    )
    suspend fun markSucceeded(
        operationId: String,
        remoteId: String
    ): Int

    @Query(
        "UPDATE pending_create_notes SET state = 'BLOCKED' " +
            "WHERE operationId = :operationId AND state = 'PENDING'"
    )
    suspend fun markBlocked(operationId: String): Int

    @Query(
        "SELECT * FROM pending_create_notes " +
            "WHERE operationId = :operationId LIMIT 1"
    )
    fun observe(operationId: String): Flow<PendingCreateNote?>
}
~~~

**Lưu ý:** DAO dùng String state để ngắn gọn; sản phẩm thật nên quy định trạng thái chặt chẽ (enum/TypeConverter hoặc mô hình tương đương) và viết migration phù hợp. Để có thứ tự bền vững qua các lần lưu cùng mili giây, nên thêm **localSequence** do database cấp; ORDER BY timestamp/operationId ở trên chỉ giúp kết quả truy vấn xác định, **không phải cam kết thứ tự nghiệp vụ giữa các thao tác**.

### 11.4. Worker không được sửa R1 thành B để retry

~~~kotlin
// Ý tưởng đúng trong lớp xử lý queue:
suspend fun requestFromStoredOperation(
    dao: PendingCreateNoteDao,
    operationId: String,
    api: ProductionNotesApi
): retrofit2.Response<CreatedNoteResponse> {
    val stored = dao.find(operationId)
        ?: error("Operation không còn trong Room.")

    return api.createNote(
        operationId = stored.operationId,
        payload = CreateNotePayload(
            title = stored.titleSnapshot,
            body = stored.bodySnapshot
        )
    )
}

interface ProductionNotesApi {
    @retrofit2.http.POST("v1/notes")
    suspend fun createNote(
        @retrofit2.http.Header("Idempotency-Key")
        operationId: String,
        @retrofit2.http.Body
        payload: CreateNotePayload
    ): retrofit2.Response<CreatedNoteResponse>
}
~~~

Đây là minh họa tầng gọi API khi đã có lệnh trong Room; để biên dịch ứng dụng thật, chuyển DTO dùng chung ra source set phù hợp (ví dụ `src/main`), không để production import lớp chỉ nằm trong `src/test`.

**Nếu người dùng đã sửa TextField thành B sau khi hình thành R1+A**, Worker vẫn phải gửi **R1+A**. Một lần Lưu khác tạo operationId mới, ví dụ R2+B. Chỉ khi có kết quả ACK hợp lệ và không còn lệnh mới hơn mới được báo ghi chú đã đồng bộ hoàn toàn.

## 12. Khi R1+B bị từ chối: ứng dụng phải làm gì?

Đây là tình huống rất dễ xử lý sai ở client. Fake server trả:

~~~json
{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "Khóa đã được dùng cho nội dung khác."
}
~~~

Lỗi 409 này **không** có nghĩa server đã tạo ghi chú theo B. Nó báo rằng khóa R1 đã được gắn với **payload khác**; nếu dữ liệu gốc là A, việc gửi R1+B là sai hợp đồng.

### 12.1. Cách xử lý đúng trong hàng đợi

1. **Không** tự thay `operationId = R2` rồi gửi lại B như một retry vô hình của R1.
2. Giữ bản ghi và thông tin chẩn đoán để điều tra: R1 đã được tạo khi nào, snapshot A lưu ở đâu, thành phần nào đã đổi payload thành B.
3. Xác minh receipt/trạng thái của R1 bằng endpoint đối soát nếu server cung cấp, hoặc gửi lại **R1+A** đúng snapshot nếu vẫn trong thời hạn idempotency.
4. Nếu người dùng thật sự yêu cầu thay đổi nội dung từ A sang B, tạo **một lệnh mới** với khóa mới theo quy trình sửa/tạo ghi chú của domain; không sửa lịch sử của R1.
5. Hiển thị **“Đồng bộ bị chặn: nội dung của lệnh không khớp với mã đã gửi”** thay vì khẳng định đã lưu B trên server.

### 12.2. Phân biệt 409 do key mismatch với 409 đang xử lý

Một API có thể dùng **409 Conflict** cho nhiều trường hợp:

| Status + mã lỗi | Ý nghĩa | Hành động |
| --- | --- | --- |
| 409 **IDEMPOTENCY_KEY_REUSED** | Cùng key nhưng payload khác; bug hoặc dùng sai key. | **BLOCKED**, không retry B với R1. |
| 409 **COMMAND_IN_PROGRESS** | Lệnh cùng key/payload đang chạy, chưa có receipt hoàn tất. | Chờ/backoff rồi retry **cùng R1+A** theo contract. |
| 409 **VERSION_CONFLICT** | Dữ liệu đã bị sửa ở nơi khác, expectedVersion không khớp. | Quy trình giải quyết xung đột; không tự ghi đè. |
| 429 **TOO_MANY_REQUESTS** | Vượt quota/rate limit. | Tôn trọng Retry-After, backoff; vẫn giữ ID. |
| 401/403 | Phiên hoặc quyền không hợp lệ. | Không dùng token của tài khoản khác; yêu cầu xác thực/quyền phù hợp. |

Không thể chỉ nhìn con số **409** rồi quyết định mọi trường hợp phải retry hay phải xóa lệnh. Contract nên có **error code ổn định** trong JSON để client phân loại.

### 12.3. Khi server trả 5xx thì có lưu receipt không?

Phụ thuộc hợp đồng. Một số API lưu cả kết quả lỗi đầu tiên cho cùng Idempotency-Key, số khác chỉ lưu các lệnh đã được chấp nhận hoặc đã commit. Nếu server đã tạo tài nguyên rồi phát sinh lỗi khi ghi response, retry có thể nhận lại một kết quả thành công; nếu lệnh thất bại trước khi có side effect, retry có thể thử lại.

FakeNotesServer của bài **chỉ lưu receipt của lệnh tạo ghi chú thành công**, và không lưu receipt cho `INVALID_REQUEST` hoặc 409. Điều này giúp mô hình đơn giản; **không áp dụng quy tắc lưu lỗi này một cách mù quáng cho server thật**.

### 12.4. Phản hồi thành công phải khớp thao tác đang chờ

Khi Worker nhận 201, cần kiểm tra ít nhất:

- `operationId` trong response **đúng R1** theo contract.
- `noteId` không rỗng và được server trả hợp lệ.
- Nếu response chứa nội dung đã chuẩn hóa hoặc serverVersion, xác minh theo chính sách dữ liệu.
- Tài khoản và loại nghiệp vụ phù hợp, không dùng kết quả của người khác.

Chỉ sau xác nhận như vậy, Repository mới đánh dấu operation R1 **SUCCEEDED** hoặc ghi ACK/xóa outbox trong transaction local. Một response **201 rỗng body** khi hợp đồng yêu cầu ID không đủ để nói rằng đã đối soát xong.

## 13. Từ fake JVM sang server nhiều instance: những bảo đảm còn thiếu

FakeNotesServer có một object trong RAM và một lock. Nó đủ để kiểm tra quy tắc **R1+A replay, R1+B conflict** trong unit test, nhưng không thay thế thiết kế lưu trữ server production.

### 13.1. Vấn đề với nhiều instance

~~~text
                 Load balancer
                 /           \
             Server A       Server B
             receipts={}    receipts={}
                 │             │
         Nhận R1+A             Nhận R1+A
                 │             │
            Tạo note-1     Tạo note-2  ← Sai
~~~

Nếu từng server instance chỉ có một map riêng, chúng không chia sẻ việc R1 đã được chấp nhận. Một restart còn làm mất toàn bộ receipt và có thể khiến retry tạo lại ghi chú.

**Bảo đảm production** thường cần một kho chung có khả năng áp dụng **unique constraint** cho khóa idempotency và transaction/locking để xử lý **đồng thời, restart và retry**.

### 13.2. Mô hình bảng receipt bền vững

Một ví dụ SQL khái niệm:

~~~sql
CREATE TABLE command_receipts (
    account_id       TEXT NOT NULL,
    command_kind     TEXT NOT NULL,
    operation_id     TEXT NOT NULL,
    payload_hash     TEXT NOT NULL,
    state            TEXT NOT NULL,
    response_status  INTEGER,
    response_json    TEXT,
    resource_id      TEXT,
    created_at       TIMESTAMP NOT NULL,
    completed_at     TIMESTAMP,
    PRIMARY KEY (
        account_id,
        command_kind,
        operation_id
    )
);
~~~

**Các trường quan trọng:**

- **account_id**: phạm vi tài khoản đã được xác thực.
- **command_kind**: loại nghiệp vụ, ví dụ CREATE_NOTE; tránh nhầm lệnh tạo ghi chú và lệnh thanh toán.
- **operation_id**: R1.
- **payload_hash**: dấu vân tay của payload theo quy tắc chuẩn hóa do API định nghĩa.
- **state**: PROCESSING, COMPLETED hoặc trạng thái lỗi theo hợp đồng.
- **response_status/response_json/resource_id**: đủ để replay kết quả cũ mà không tạo lại side effect.

Đây là schema minh họa; cách định nghĩa kiểu dữ liệu, index, timestamp, dữ liệu nhạy cảm và chính sách bảo lưu phụ thuộc database và nghiệp vụ thực tế.

### 13.3. Ràng buộc unique và transaction

Với một nghiệp vụ tạo ghi chú và receipt ở **cùng database giao dịch**, đường đi mong muốn là:

~~~text
BEGIN TRANSACTION
   INSERT receipt(user-A, CREATE_NOTE, R1, hash(A))
   -- Chỉ một transaction có thể chiếm key R1 nhờ unique constraint.

   CREATE note-1
   UPDATE receipt SET completed, response=201/note-1
COMMIT

Retry R1+A:
   Tìm receipt đã hoàn tất → replay 201/note-1

Retry R1+B:
   hash(B) != hash(A) → 409
~~~

Nếu tạo ghi chú và ghi receipt **không nguyên tử**, server có thể tạo note nhưng chưa lưu receipt rồi crash; retry lại tạo note mới. Cần commit cùng transaction hoặc dùng cơ chế bền vững tương đương, không chỉ đặt một **synchronized** trong process.

### 13.4. Payload hash phải có quy tắc chuẩn hóa

Fake dùng `data class` so sánh **title/body** trực tiếp. Server HTTP có thể nhận JSON với thứ tự field khác nhau:

~~~json
{"title":"Lịch học","body":"Học Kotlin"}
~~~

~~~json
{"body":"Học Kotlin","title":"Lịch học"}
~~~

Hai JSON có thứ tự field khác nhau nhưng cùng giá trị nghiệp vụ. Nếu server hash **nguyên chuỗi JSON thô**, chúng có thể bị đánh dấu nhầm là khác payload. Hãy định nghĩa **canonicalization** hoặc so sánh các field nghiệp vụ sau khi parse với schema thống nhất.

Ngược lại, với văn bản ghi chú tự do, khoảng trắng/dấu xuống dòng có thể mang ý nghĩa; đừng tự động trim body rồi coi hai nội dung khác nhau là giống nhau nếu API chưa cam kết.

### 13.5. Side effect ngoài database

Tạo một ghi chú có thể còn gửi email, tạo thông báo, ghi event vào message broker hoặc gọi dịch vụ khác. Nếu server đã gửi email rồi crash trước khi lưu receipt, retry có thể gửi email lần nữa.

Các cơ chế thường phải phối hợp là **transactional outbox**, consumer idempotent, khóa idempotency downstream và đối soát. Một bài unit test với list ghi chú trong RAM **không chứng minh exactly-once trên toàn hệ thống**.

### 13.6. Quyền và bảo vệ dữ liệu

**Không dùng Idempotency-Key làm mật khẩu.** Dù biết R1, một client không có quyền với user-A không được xem lại body ghi chú của user-A. Server phải xác thực và kiểm tra quyền trước khi trả receipt và dữ liệu đã lưu.

Đừng log toàn bộ payload ghi chú hoặc Authorization token vào báo cáo lỗi. Khi cần theo dõi, log operationId theo chính sách bảo mật, mã lỗi và thông tin thời điểm ở mức tối thiểu cần thiết.

## 14. Ma trận kiểm thử mở rộng

Ba ca R1+A lần đầu, R1+A retry và R1+B conflict là **bắt buộc**. Những ca dưới đây giúp tìm lỗi triển khai và hiểu giới hạn của mock.

| Ca | Điều kiện/đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| 01 | user-A gửi R1+A lần đầu | HTTP 201, note-1; một receipt. |
| 02 | user-A gửi lại R1+A sau khi nhận 201 | HTTP 201, **note-1**; số note vẫn 1. |
| 03 | user-A gửi R1+B sau R1+A | HTTP 409 **IDEMPOTENCY_KEY_REUSED**; không tạo/sửa note. |
| 04 | user-A gửi lại R1+A sau lượt 409 | Vẫn 201 note-1; receipt ban đầu không bị ghi đè. |
| 05 | user-A gửi R2+B | Tạo note-2 vì R2 là lệnh mới. |
| 06 | user-A gửi R2+A | Nếu là một ý định mới trong fixture riêng, cũng hợp lệ dù trùng payload A. |
| 07 | user-B gửi R1+A | Theo scope riêng, không nhận dữ liệu riêng của user-A. |
| 08 | Bỏ header Idempotency-Key | HTTP 400 **MISSING_IDEMPOTENCY_KEY** theo fake HTTP. |
| 09 | Header R1 nhưng title rỗng | HTTP 400 **INVALID_BODY/INVALID_REQUEST**; không tạo receipt. |
| 10 | Payload JSON không parse được | HTTP 400, không tạo note hay receipt. |
| 11 | 24 thread cùng R1+A | Tất cả nhận cùng kết quả; một side effect. |
| 12 | Hai thread cạnh tranh R1+A và R1+B | Một payload thắng, payload còn lại 409; một note. |
| 13 | Lần đầu server commit R1+A nhưng client mất response | Retry R1+A nhận note-1; server vẫn có một note. |
| 14 | Client thay R1 bằng R2 sau timeout | Tạo lệnh mới, có thể sinh note-2 — **đây là lỗi client**, không phải fake. |
| 15 | Client giữ R1 nhưng đổi body từ A sang B | Nhận 409; không nên retry B bằng R1. |
| 16 | Server trả 409 **COMMAND_IN_PROGRESS** theo một contract khác | Client chờ rồi retry cùng key/payload, không mặc định BLOCKED. |
| 17 | Server trả 401/403 | Không tự chọn token tài khoản khác để gửi outbox. |
| 18 | App kết thúc trước khi nhận ACK | Room giữ R1+A; lần chạy sau retry cùng ID. |
| 19 | Server thành công, client lỗi khi ghi ACK local | Outbox R1 còn; retry được replay. |
| 20 | Ghi chú đã có thao tác mới hơn R2 | ACK của R1 không đánh dấu toàn bộ note SYNCED nếu R2 còn chờ. |
| 21 | Receipt R1 bị xóa sau thời hạn giữ khóa | Không còn bảo đảm replay nếu không có cơ chế đối soát lâu dài. |
| 22 | Hai server instance dùng hai map RAM độc lập | Có thể tạo trùng; cần thử riêng với kho receipt chung production. |
| 23 | Request cùng nội dung nhưng JSON field order khác | Kết quả nên theo quy tắc canonicalization mà server cam kết. |
| 24 | Một POST R1+A trả 201 nhưng không có noteId | Client không đủ dữ liệu để đối soát, cần xử lý lỗi hợp đồng. |

**Đừng cộng dồn các ca độc lập.** Khi một ca ghi rõ “server mới”, hãy tạo FakeNotesServer mới; note-1 là ghi chú đầu tiên của server mới đó. Riêng chuỗi R1/A/B/R2 ở mục 2 và mục 7 phải chạy **trên cùng một fake server**, vì mục tiêu là giữ state qua nhiều request.

### 14.1. Cách xác minh không có tác dụng phụ trùng

Sau mỗi lượt R1, đối chiếu:

~~~text
HTTP status
  ├── 201 hoặc 409 theo fixture
  └── code lỗi nếu 409

Response body
  ├── operationId
  ├── noteId
  └── title/body được replay

Fake server state
  ├── createdNoteCount()
  ├── receiptCount()
  └── snapshotOfCreatedNotes()

Android/Room (khi tích hợp)
  ├── operationId có giữ nguyên không?
  ├── payload có giữ snapshot không?
  └── có ACK/xóa PENDING đúng lúc không?
~~~

**Số request HTTP tăng không có nghĩa số thao tác nghiệp vụ tăng.** Với cơ chế chống trùng đúng, hai lượt HTTP cùng R1+A có thể được đếm là **hai attempts**, nhưng chỉ có **một note được tạo**.

### 14.2. Ghi kết quả kiểm thử có thể tái hiện

Một biên bản ngắn nên có:

| Lượt | Account/key/payload | HTTP thực tế | noteId thực tế | Note count | Nhận xét |
| --- | --- | --- | --- | --- | --- |
| 1 | user-A / R1 / A | … | … | … | … |
| 2 | user-A / R1 / A | … | … | … | … |
| 3 | user-A / R1 / B | … | … | … | … |
| 4 | user-A / R1 / A | … | … | … | … |
| 5 | user-A / R2 / B | … | … | … | … |

Hãy ghi **giá trị test runner hoặc MockWebServer thực sự trả ra**, không tự điền note-1 chỉ vì đó là kết quả kỳ vọng. Nếu không khớp, xem lại request key, payload và cách lưu receipt trước khi sửa assertion.

## 15. Các lỗi thường gặp khi viết fake server hoặc client

### Lỗi 1 — Mock trả 201/409 theo thứ tự cứng

**Triệu chứng:** test PASS kể cả khi client gửi một operationId hoặc payload khác fixture.

**Nguyên nhân:** dùng `MockWebServer.enqueue()` để phát response cố định, không thực sự kiểm tra key/body.

**Cách sửa:** dùng **StatefulNotesDispatcher** và FakeNotesServer có receipt map; assert request header và payload HTTP thực tế.

### Lỗi 2 — Fake chỉ đếm request chứ không đếm note

**Triệu chứng:** test xác nhận hai request đã đến nhưng không biết có tạo trùng hay không.

**Cách sửa:** đo riêng **HTTP attempts** và **createdNoteCount**. Hai attempts cho R1+A phải tương ứng một side effect.

### Lỗi 3 — Fake trả kết quả mới cho R1+A lần hai

**Triệu chứng:** cả hai response đều 201 nhưng noteId lần hai là note-2.

**Cách sửa:** lưu **originalReply** cho R1 ngay khi lệnh đầu được chấp nhận; retry cùng payload lấy lại chính kết quả đó.

### Lỗi 4 — Fake bỏ qua khác biệt giữa A và B

**Triệu chứng:** R1+B trả 201 note-1 dù body đã đổi thành “Học Room”.

**Cách sửa:** lưu **originalPayload**, so sánh với payload của request trùng. Nếu khác, trả **409 IDEMPOTENCY_KEY_REUSED**, không thay receipt.

### Lỗi 5 — Fake thay payload gốc bằng B sau khi trả 409

**Triệu chứng:** sau R1+B bị từ chối, retry R1+A cũng bị từ chối hoặc trả dữ liệu B.

**Cách sửa:** nhánh 409 **không được sửa receipts** hoặc danh sách notes; thêm test `R1+A → R1+B → R1+A`.

### Lỗi 6 — Dùng một khóa R1 toàn cục cho mọi tài khoản

**Triệu chứng:** user-B có thể nhận lại note-1 của user-A khi gửi R1.

**Cách sửa:** scope receipt theo **tài khoản đã xác thực + loại lệnh + operationId**, kiểm tra quyền trước khi replay.

### Lỗi 7 — Không khóa vùng kiểm tra và tạo

**Triệu chứng:** hai thread cùng thấy không có R1 rồi cùng tạo note.

**Cách sửa:** trong fake dùng synchronization cho toàn bộ read/create/save; ở server production dùng **unique constraint và transaction** hoặc cơ chế nguyên tử tương đương.

### Lỗi 8 — Tạo operationId mới trong WorkManager.doWork()

**Triệu chứng:** timeout sau khi server commit R1+A, retry mang R2+A và tạo thêm note.

**Cách sửa:** Room lưu R1 và snapshot A khi người dùng hình thành lệnh; Worker đọc lại những giá trị đó, không tự sinh ID mới.

### Lỗi 9 — Retry bằng TextField mới thay vì snapshot cũ

**Triệu chứng:** lần đầu R1+A, sau đó người dùng sửa thành B; Worker retry R1+B và nhận 409.

**Cách sửa:** coi thao tác đã vào outbox là **bất biến**; thay đổi mới cần operation mới.

### Lỗi 10 — Nhầm 409 có thể retry với 409 mismatch

**Triệu chứng:** client cứ retry R1+B vô hạn dù server đã liên tục từ chối.

**Cách sửa:** parse **mã lỗi nghiệp vụ** và xử lý đúng. Với **IDEMPOTENCY_KEY_REUSED**, dừng retry sai và chuyển sang chẩn đoán/đối soát.

### Lỗi 11 — Xóa outbox ngay sau gửi HTTP

**Triệu chứng:** Android mất kết nối sau khi gửi R1, mất luôn ID cần retry.

**Cách sửa:** chỉ ACK/xóa bản ghi sau khi xác nhận server hợp lệ; nếu timeout, giữ operation và retry cùng key.

### Lỗi 12 — Fake server giữ dữ liệu chỉ trong RAM nhưng test lại tuyên bố đã bảo đảm restart

**Triệu chứng:** test đơn tiến trình PASS nhưng chạy hai server hoặc restart lại tạo trùng.

**Cách sửa:** nêu rõ phạm vi fake; dùng database bền vững với unique constraint, transaction và test restart/đa instance cho production.

### Lỗi 13 — Dùng hash toàn bộ chuỗi JSON thô không có quy tắc

**Triệu chứng:** hai body cùng ý nghĩa, chỉ khác thứ tự key, bị coi là payload khác.

**Cách sửa:** định nghĩa canonical payload từ trường nghiệp vụ, hoặc so sánh DTO có quy tắc rõ. Không xóa các khác biệt thực sự có ý nghĩa như nội dung văn bản khác nhau.

### Lỗi 14 — Coi một lần replay là đã giải quyết mọi xung đột cập nhật

**Triệu chứng:** cùng R1 được replay đúng nhưng R2 là lệnh sửa mới của ghi chú cũ, đến server sai thứ tự và ghi đè bản mới.

**Cách sửa:** ngoài idempotency, dùng **version/ETag/If-Match**, thứ tự hàng đợi hoặc chính sách giải quyết xung đột giữa các operation khác nhau.

## 16. Bài tập thực hành

### Bài 1 — Điền bảng kết quả R1

Từ trạng thái fake server mới hoàn toàn rỗng, người dùng **user-A** thực hiện lần lượt:

~~~text
L1: R1 + A
L2: R1 + A
L3: R1 + B
L4: R1 + A
L5: R2 + B
~~~

Với A = **“Lịch học” / “Học Kotlin”** và B = **“Lịch học” / “Học Room”**, hãy điền cho mỗi lượt: HTTP status, noteId (nếu thành công), số note tích lũy và số receipt tích lũy. Vì sao L3 không được làm thay đổi nội dung của note-1?

### Bài 2 — Tìm bug trong fake server

Cho pseudocode:

~~~kotlin
fun create(key: String, payload: CreateNotePayload): Reply {
    if (receipts.containsKey(key)) {
        return success(createNewNote(payload))
    }
    val note = createNewNote(payload)
    receipts[key] = note
    return success(note)
}
~~~

Hãy chỉ ra ít nhất **ba lỗi** liên quan tới replay, so sánh payload, account scope và concurrency. Đề xuất thiết kế receipt thay thế.

### Bài 3 — Retry sau timeout

Server đã lưu R1+A và tạo **note-1**, nhưng Android gặp timeout ngay trước khi nhận response. Hai cách retry:

~~~text
Phương án X: gửi R2 + A
Phương án Y: gửi R1 + A
~~~

Phương án nào đúng? Nếu user vừa sửa body sang B trước khi WorkManager chạy lại, Worker nên gửi R1+A, R1+B hay R2+B? Phân biệt **retry** với **ý định mới**.

### Bài 4 — Kiểm tra đồng thời

Hai request R1+A được gửi gần như cùng lúc vào fake server. Hãy viết assertion kiểm tra:

1. Hai response có cùng noteId.
2. Số note được tạo chỉ bằng 1.
3. Receipt cho R1 chỉ có một bản.
4. Điều gì phải thay đổi khi đưa logic lên **hai server instance thật**?

### Bài 5 — Khóa trùng nhưng khác tài khoản

user-A và user-B đều có một request mang operationId **R1** và payload A. Fake server nên trả gì cho hai người? Vì sao không nên tra cứu receipt chỉ bằng R1, và thông tin account lấy ở đâu trong server production?

### Bài 6 — Kiểm tra hợp đồng HTTP

Trong Retrofit, người viết code vô tình bỏ **@Header("Idempotency-Key")**. MockWebServer vẫn được cấu hình với hai response cố định 201 và 201.

Test hiện tại có phát hiện lỗi không? Hãy đề xuất những assertion hoặc thay đổi dispatcher để bảo đảm client thực sự gửi header R1 ở cả lần đầu lẫn retry.

### Bài 7 — Một request khác payload sau khi server lưu A

R1+A đã tạo note-1. R1+B trả 409. Nếu client tự thay key thành R2 và lập tức gửi B, server tạo note-2.

Hành vi này có phải là **retry thành công của R1** không? Khi nào R2+B hợp lệ? UI cần hiển thị tình huống R1 bị BLOCKED như thế nào?

### Bài 8 — So sánh hai cách nhận diện payload

Hai request mang:

~~~json
{"title":"Lịch học","body":"Học Kotlin"}
~~~

~~~json
{"body":"Học Kotlin","title":"Lịch học"}
~~~

Một fake lấy **raw body string** để so sánh, một fake parse thành CreateNotePayload rồi so sánh dữ liệu. Cách nào phù hợp với hợp đồng “cùng nội dung nghiệp vụ”? Nếu body thứ hai đổi thành **“Học  Kotlin”** (hai khoảng trắng), có tự xem là như nhau không?

### Bài 9 — Khôi phục một operation trong Room

Room lưu:

~~~text
operationId = R1
accountId   = user-A
title       = Lịch học
body        = Học Kotlin
state       = PENDING
~~~

Ứng dụng bị kết thúc trước khi lên lịch WorkManager, sau đó mở lại khi đã có mạng. Hãy mô tả thứ tự phục hồi: truy vấn Room, yêu cầu đồng bộ, giữ nguyên operationId, xác nhận server và cập nhật Room. Nêu vì sao không được xóa PENDING chỉ vì enqueue đã trả về.

### Bài 10 — Viết một ca test mới cho R1+A sau 409

Viết một test JUnit dùng `FakeNotesServer` chứng minh rằng sau:

~~~text
R1+A → R1+B → R1+A
~~~

Response cuối **bằng** response đầu. Hãy kiểm tra cả response và state máy chủ. Nếu test thất bại, đoạn logic nào trong `createNote()` có khả năng đã sửa receipt sai?

### Bài 11 — Server restart và thời hạn giữ key

Một fake Map đã bị khởi tạo mới sau khi server tạo note-1. Client retry R1+A. Vì sao test đơn tiến trình không chứng minh được tính an toàn trong trường hợp này? Hãy đề xuất bảng receipt, unique constraint và quy trình xử lý khi receipt hết hạn.

### Bài 12 — Thiết kế kế hoạch test production

Viết một ma trận tối thiểu **8 ca** phải có: R1+A lần đầu, replay R1+A, conflict R1+B, request R1 đồng thời, response mất sau commit, hai tài khoản cùng R1, restart server và operation R2 mới. Với mỗi ca, ghi input, phản hồi kỳ vọng, cách đếm side effect và công cụ test phù hợp.

### Gợi ý tự đối chiếu

- **Bài 1:** L1 201/note-1/count 1/receipt 1; L2 201/note-1/1/1; L3 409/không có note mới/1/1; L4 201/note-1/1/1; L5 201/note-2/2/2. L3 không được sửa payload gốc của receipt.
- **Bài 2:** fake đang tạo ghi chú mới ngay cả khi key đã tồn tại; không so sánh payload; không scope theo account/commandKind; không có bảo vệ đồng thời. Sửa bằng key có scope, lưu originalPayload và originalReply, bảo vệ thao tác nguyên tử.
- **Bài 3:** chọn Y, R1+A. Nếu người dùng muốn lưu B, phải hình thành một thao tác mới với ID mới sau khi phân biệt trạng thái A; không retry R1+B.
- **Bài 4:** assert cả hai response bằng nhau, `createdNoteCount() == 1`, `receiptCount() == 1`. Với nhiều instance cần database chung và unique constraint/transaction, không chỉ synchronized của một JVM.
- **Bài 5:** mỗi tài khoản có receipt riêng và tài nguyên riêng trong phạm vi hợp đồng; không trả note của A cho B. Tài khoản production lấy từ phiên đã xác thực, không tin header tùy ý.
- **Bài 6:** response enqueue cố định có thể che lỗi header; dispatcher phải từ chối nếu thiếu Idempotency-Key, test đọc `RecordedRequest.getHeader` và so sánh R1 qua các lượt.
- **Bài 7:** R2+B là **lệnh mới**, không phải retry R1. Chỉ hợp lệ khi thực sự có một ý định nghiệp vụ mới/được người dùng xác nhận; R1 vẫn cần được đối soát/chẩn đoán nếu bị BLOCKED.
- **Bài 8:** so sánh DTO theo trường nghiệp vụ cho phép coi hai thứ tự key JSON là tương đương; không tự loại khoảng trắng trong body nếu khoảng trắng có ý nghĩa theo contract.
- **Bài 9:** tìm R1+A trong Room, enqueue/reconcile, Worker gửi cùng ID/payload, chỉ ACK sau response hợp lệ. Enqueue không đồng nghĩa server đã xử lý.
- **Bài 10:** receipt của R1 phải được lưu đúng A; nhánh conflict chỉ trả 409 chứ không overwrite map, note list hay originalReply.
- **Bài 11:** RAM Map mất state sau restart; phải có receipt bền vững, unique constraint và transaction. Khi hết retention cần đối soát tài nguyên/lệnh theo hợp đồng, không giả định R1 tự động còn an toàn mãi.
- **Bài 12:** kiểm tra status, body, noteId, receipt count và số side effect cho từng ca; dùng JUnit fake, MockWebServer HTTP test, test database transaction và staging/multi-instance nếu yêu cầu bảo đảm production.

## 17. Checklist nghiệm thu bài kiểm tra R1

- [ ] Đã xác định **R1**, payload **A**, payload **B** và expected response trước khi chạy test.
- [ ] Lần đầu **R1+A** trả **201/note-1** và tạo đúng một ghi chú.
- [ ] Lần thứ hai **R1+A** trả **cùng status/body/noteId** của lượt đầu.
- [ ] Sau retry, số ghi chú không tăng và receipt của R1 vẫn giữ nội dung A.
- [ ] **R1+B** trả **409 IDEMPOTENCY_KEY_REUSED**, không tạo hoặc sửa ghi chú.
- [ ] Sau 409, gửi lại **R1+A** vẫn nhận **note-1**.
- [ ] **R2+B** được xử lý như lệnh mới, tạo note-2 theo fixture.
- [ ] Hai request R1 đồng thời không thể cùng tạo side effect.
- [ ] Receipt được scope theo tài khoản đã xác thực và loại lệnh.
- [ ] Fake HTTP đọc **Idempotency-Key** thực sự, không chỉ phát response cố định.
- [ ] Test kiểm tra **số HTTP attempts** và **số tài nguyên tạo mới** một cách riêng biệt.
- [ ] Test mất response sau commit retry cùng R1, không tự thay thành R2.
- [ ] Android lưu R1 và snapshot A trong Room trước khi yêu cầu WorkManager.
- [ ] Worker chỉ ACK outbox sau xác nhận hợp lệ và xử lý lỗi 409 theo mã lỗi.
- [ ] Server production có kế hoạch lưu receipt bền vững và xử lý nhiều instance.
- [ ] Thời hạn giữ receipt, quyền tài khoản và chính sách xung đột đã được định nghĩa.
- [ ] Không log token hoặc nội dung ghi chú riêng tư vào test report production.
- [ ] Các đoạn test mẫu đã được tích hợp với dependency thích hợp trước khi chạy trên dự án thật.

## 18. Tài liệu để đối chiếu khi triển khai

- **Android Developers – WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager
- **Android Developers – Room:** https://developer.android.com/training/data-storage/room
- **Square – MockWebServer:** https://github.com/square/okhttp/tree/master/mockwebserver
- **Square – Retrofit:** https://square.github.io/retrofit/
- **Kotlin – Coroutines:** https://kotlinlang.org/docs/coroutines-overview.html

Những đường dẫn này là tài liệu tham khảo để tự kiểm tra cách cấu hình thư viện; phần code của bài dùng các API phổ biến trong ví dụ. Khi tích hợp dự án, cần đối chiếu phiên bản JUnit, OkHttp, Retrofit, Gson và Kotlin đang thực sự sử dụng. **Bài soạn không có nghĩa test đã chạy hoặc server production đã được kiểm chứng.**

## 19. Ghi nhớ

**Một mã lệnh chỉ được gắn với một ý định và một nội dung bất biến.** Trong fixture của bài: **R1+A → 201/note-1** lần đầu; **R1+A lần sau → vẫn 201/note-1, không tạo thêm ghi chú**; **R1+B → 409 IDEMPOTENCY_KEY_REUSED, không sửa hoặc tạo dữ liệu**. Nếu người dùng tạo một ý định mới, dùng **R2** hoặc một ID mới tương đương.

Để kiểm tra đúng, fake server phải có **state và receipt**, so sánh payload, lưu response cũ và bảo vệ thao tác kiểm tra/tạo khỏi race. Unit test cần assert cả **response** và **side effect**; MockWebServer với **Stateful Dispatcher** giúp kiểm tra cả header/body HTTP thật. Chỉ enqueue các response giả cố định hoặc chỉ kiểm tra mã 2xx là chưa đủ.

Trên Android, **Room giữ operationId và payload snapshot**, **WorkManager gửi lại cùng lệnh khi mạng lỗi**, **Retrofit truyền Idempotency-Key** và **ViewModel/Compose hiển thị đúng trạng thái chờ hoặc đã đồng bộ**. Khi HTTP timeout sau server commit, retry dùng **R1+A** để nhận kết quả cũ; khi server từ chối **R1+B**, ứng dụng phải xử lý conflict chứ không bí mật thay mã lệnh để thử tiếp.

Hãy giữ rõ giới hạn của thử nghiệm: fake JVM chứng minh quy tắc nghiệp vụ trong một process, còn server production cần kho receipt bền vững, unique constraint, transaction, xác thực/quyền và chính sách hết hạn khóa. Kết hợp những kiểm thử này giúp sổ tay ngoại tuyến an toàn trước retry, đồng bộ đúng khi mạng chập chờn và có cơ sở đáng tin cậy trước khi đo hiệu năng, thử trên thiết bị và phát hành qua Google Play.
