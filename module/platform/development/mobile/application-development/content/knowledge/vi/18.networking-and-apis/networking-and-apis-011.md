# Mock API, dữ liệu lỗi và tình huống mạng chậm trong kiểm thử

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **fake, stub, mock, spy, mock HTTP server, contract test và kiểm thử trên mạng thực**, chọn đúng mức giả lập cho từng mục tiêu.
2. Xây dựng **hợp đồng HTTP/API có thể kiểm chứng** (method, path, headers, status, schema, error codes, phân trang, xác thực, timeout) và tập dữ liệu kiểm thử đại diện.
3. Giả lập cả **trả về thành công**, **lỗi nghiệp vụ**, **dữ liệu sai/thiếu**, **response đến muộn**, **timeout**, **mất mạng**, **ngắt kết nối giữa chừng** và **thử lại nhiều lần**.
4. Viết kiểm thử Android bằng Kotlin với **dependency injection, fake repository, OkHttp MockWebServer**; viết kiểm thử iOS bằng Swift với **injected API client, URLProtocol** và XCTest.
5. Thiết kế bộ kiểm thử tái lập được để xác minh **loading/error/empty/success state**, cancellation, retry/backoff, response cũ, pagination, 401/403/409/429 và tình huống offline-first.
6. Hiểu vì sao mock pass **không chứng minh backend thực, TLS, DNS, API gateway, quyền truy cập, nền hệ điều hành hoặc mạng di động thật đều hoạt động**, từ đó bổ sung contract/integration/end-to-end test phù hợp.
7. Áp dụng phép thử vào ứng dụng Android/iOS có SDK native, vòng đời ứng dụng, dữ liệu offline và tác vụ nền mà không làm lộ credential hay dữ liệu nhạy cảm.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, người phát triển không chỉ tạo request tới API. Ứng dụng còn phải xử lý mạng yếu, mất kết nối, chuyển foreground/background, quyền truy cập và hàng đợi offline. Trên thiết bị thật, lỗi thường đến **không đúng thứ tự mong đợi**: một kết quả tìm kiếm cũ quay về sau kết quả mới, response có status 200 nhưng body không đúng schema, request gửi đi thành công nhưng client mất phản hồi, hoặc backend đổi quy tắc khi điện thoại offline.

**Nguyên tắc:** *mock dùng để kiểm soát tình huống và đo hành vi của client, không phải chứng cứ rằng thế giới thật luôn hành xử như mock*. Một bộ kiểm thử tốt chủ động đưa ứng dụng vào những tình huống hiếm, đáng sợ và có thể gây mất dữ liệu — rồi kiểm tra **đúng kết quả nghiệp vụ**, không chỉ kiểm tra một dòng chữ lỗi.

## 1. Ví dụ xuyên suốt: ứng dụng kiểm kê nhận phiếu từ API

Giả định nhóm xây ứng dụng Android và iOS cho nhân viên kiểm kê. Các thao tác:

- **GET danh sách phiếu** để hiển thị những phiếu cần xử lý.
- **GET chi tiết phiếu** theo ID.
- **POST tạo phiếu** hoặc **PATCH cập nhật** khi có quyền.
- **Lưu trên thiết bị khi offline**, tạo outbox và đồng bộ khi mạng trở lại.
- Chụp ảnh qua camera SDK rồi upload attachment.
- Khi backend xác nhận, chuyển trạng thái **Chờ đồng bộ → Đã đồng bộ**.

Hợp đồng API minh họa của bài:

| Thao tác | HTTP | Phản hồi giả định | Những lỗi phải thử |
| --- | --- | --- | --- |
| Danh sách | `GET /v1/documents?cursor=...` | `200`, `items[]`, `nextCursor`. | Empty, 401, 429, 500, JSON sai, cursor lặp, phản hồi chậm. |
| Chi tiết | `GET /v1/documents/{id}` | `200`, `id/status/revision`. | 404, 403, thiếu field, type mismatch, stale revision. |
| Tạo phiếu | `POST /v1/documents` | `201`, `id/revision`. | 422, 409, timeout sau commit, gửi trùng. |
| Sửa phiếu | `PATCH /v1/documents/{id}` | `200`, revision tăng. | 401/403, 409/412 conflict, replay, body sai. |
| Đính kèm ảnh | `POST /v1/documents/{id}/photos` | `201`, asset ID. | File quá lớn, 413, ngắt upload, mạng thay đổi. |

**Chỉ là hợp đồng đào tạo**, không phải endpoint thật hoặc cam kết mọi API dùng đúng status ở trên. Khi triển khai, dùng specification/OpenAPI và tài liệu sản phẩm thực tế làm nguồn. Đặc biệt, API có thể dùng `422` cho validation, `409`/`412` cho conflict hoặc chọn schema error khác; test phải bám theo hợp đồng đã thống nhất.

### 1.1. Dữ liệu mẫu có kiểm soát

```json
{
  "items": [
    {
      "id": "DOC-101",
      "warehouseId": "WH-01",
      "status": "PENDING",
      "revision": 7,
      "quantity": 12
    },
    {
      "id": "DOC-102",
      "warehouseId": "WH-02",
      "status": "APPROVED",
      "revision": 3,
      "quantity": 5
    }
  ],
  "nextCursor": null
}
```

Đặt giá trị ID và số lượng ổn định giúp dễ so assertion. Các dữ kiện như `DOC-101`, `WH-01`, `revision=7` chỉ dùng trong ví dụ; **không dùng dữ liệu khách hàng thật** trong fixture được commit vào repository.

## 2. Test double là gì? Đừng gọi tất cả là “mock”

Một **test double** là đối tượng/hệ thống thay thế thành phần thật để kiểm soát hành vi trong kiểm thử. Các tên khác nhau có ý nghĩa:

| Loại | Đặc điểm | Dùng khi |
| --- | --- | --- |
| **Dummy** | Giá trị giả chỉ để thỏa tham số, không đóng vai trò trong case test. | Một dependency bắt buộc nhưng không tham gia. |
| **Stub** | Trả dữ liệu đã lập trình, thường không ghi nhận nhiều tương tác. | Thử UI success/empty/field error. |
| **Fake** | Có triển khai đơn giản có hành vi, thường lưu state trong RAM. | Fake repository hỗ trợ CRUD cho unit test. |
| **Mock** | Kỳ vọng lời gọi/đối số/số lần gọi; test xác minh tương tác. | Xác nhận repository.save được gọi một lần. |
| **Spy** | Ghi nhận lời gọi của implementation thật/giả để kiểm tra thêm. | Đếm retry, chụp request. |
| **Mock HTTP server** | Lắng nghe request HTTP thật từ client và trả response giả lập. | Kiểm tra serialization, headers, status, timeout, URL/path. |
| **Record/replay** | Ghi lại một số traffic và phát lại có kiểm soát. | Reproduce lỗi; phải scrub credential và tránh phụ thuộc môi trường. |

Thuật ngữ đôi khi dùng linh hoạt trong công cụ/framework, nhưng nên luôn nêu rõ **đang thay thế tầng nào** và **assert điều gì**.

### 2.1. Bốn tầng test khác nhau

```mermaid
flowchart TB
    UI["UI Android Compose / iOS SwiftUI"] --> VM["Presentation Model / ViewModel"]
    VM --> REPO["Repository / Use Case"]
    REPO --> HTTP["HTTP Client + JSON Decoder + Auth"]
    HTTP --> SERVER["Backend thật / Gateway"]
    A["Fake Repository"] -. thay REPO .-> REPO
    B["Mock HTTP Server / URLProtocol"] -. chặn phía HTTP .-> HTTP
    C["Staging Backend"] -. bản server kiểm thử .-> SERVER
```

Nếu chỉ fake repository, bạn kiểm tra logic UI nhưng **không** kiểm tra Retrofit/URLSession có deserialize JSON đúng hay gửi header chính xác không. Nếu sử dụng HTTP mock, bạn thử được client transport/parser, nhưng **không** chứng minh server thật kiểm tra quyền/transaction đúng. Cần phối hợp các tầng thay vì trùng lặp mọi case ở tất cả các tầng.

### 2.2. Chọn tầng thay thế theo câu hỏi kiểm thử

| Câu hỏi | Tầng nên kiểm tra |
| --- | --- |
| Nhấn Tải có hiện spinner không? | Presentation + fake repository, unit/UI test. |
| Request có gửi query cursor/authorization header đúng không? | Mock HTTP server/URLProtocol hoặc integration test client. |
| Decoder xử lý `quantity: "12"` thay vì số như thế nào? | HTTP fixture + decoder test. |
| Lỗi 401 có làm logout không? | Presentation/auth state + mock HTTP và contract. |
| Backend có thật sự enforce quyền kho không? | Backend authorization/integration test trên server. |
| TLS/certificate pinning/DNS/proxy có đúng trên thiết bị? | Test môi trường tích hợp/thiết bị thật có kiểm soát. |
| Phiếu offline còn sau process death không? | DB/storage/integration test + thiết bị thực. |
| Upload tiếp tục theo chính sách background OS không? | Device test Android/iOS; mock không thay scheduler OS. |

## 3. Thiết kế hợp đồng API trước khi tạo response giả

Mock chất lượng phải xuất phát từ **hợp đồng**, không viết body tùy ý chỉ để app pass.

### 3.1. Những thành phần cần mô tả

- **Method và path:** `GET/POST/PATCH`, path parameters, query và encoding.
- **Headers:** `Accept`, `Content-Type`, auth token, idempotency key, `If-Match`, request ID.
- **Status code và semantics:** 200/201/204/400/401/403/404/409/412/422/429/5xx, timeout và redirect theo contract.
- **Schema JSON:** required/optional/null, kiểu số, enum, date/time, pagination, lỗi theo field.
- **Auth/retry:** thời hạn token, refresh, phản hồi permission, retryable vs non-retryable.
- **Consistency:** revision/ETag, cập nhật đồng thời, idempotency và kết quả khi timeout.
- **Limits:** payload/file size, request body streaming, số trang, giới hạn API.
- **Transport:** TLS và certificate requirements, network error, response body bị cắt, JSON không decode được.
- **Tương thích:** app cũ gặp field mới/enum lạ; server thay hợp đồng cần rollout rõ.

### 3.2. Những assertion không nên bỏ qua

Test không chỉ cần thấy `200`; còn phải kiểm tra **client đã gửi đúng request**:

```http
POST /v1/documents HTTP/1.1
Authorization: Bearer TEST_TOKEN
Content-Type: application/json
Idempotency-Key: OP-abc123

{"warehouseId":"WH-01","quantity":12,"clientRevision":7}
```

Ví dụ trên dùng token **giả**. Test thật phải cấp token test, không hard-code token production hoặc lưu secret trong bản ghi traffic. Với token nhạy cảm, ưu tiên assert **có header** hoặc dạng redacted; không ghi nguyên giá trị vào snapshot output.

### 3.3. Mismatch giữa API mock và server thật

Một mock có thể trả `200` cùng body hợp lệ, trong khi backend đã đổi từ `quantity` thành `amount`. Nếu không có **contract test hoặc CI đối chiếu schema**, app mock vẫn xanh và bản Release thất bại. Giữ fixtures được version hóa, review cùng thay đổi API và có lịch kiểm tra staging/backend thật theo chính sách.

## 4. Danh mục lỗi cần cố tình tạo ra

Đừng kiểm thử chỉ hai trường hợp “success” và “server error”.

### 4.1. Các loại lỗi

| Nhóm | Ví dụ giả lập | Expected behavior của client |
| --- | --- | --- |
| **HTTP lỗi** | 400, 401, 403, 404, 409, 412, 422, 429, 500, 503. | Map đúng loại lỗi và hướng xử lý. |
| **Schema sai** | Trường `id` thiếu, `revision` là chuỗi, enum mới. | Decode an toàn, lỗi có cấu trúc, không crash. |
| **Body sai định dạng** | JSON bị cắt, rỗng ở status đòi body, sai encoding. | Phân biệt parse/contract error với network error. |
| **Dữ liệu bất thường** | `items=[]`, rất nhiều item, trùng ID, `nextCursor` lặp. | Empty/large-state, tránh loop vô hạn/memory spike. |
| **Chậm** | Delay trước headers, delay giữa chunks, server giữ kết nối. | Loading, timeout và cancel phù hợp. |
| **Transport failure** | DNS failure, offline, reset TCP, connection drop. | Báo mất kết nối, retry theo policy, giữ draft. |
| **Race** | Request B trả trước A, callback cũ đến sau cancel. | Không ghi đè UI bằng kết quả lỗi thời. |
| **Auth/permission** | Token hết hạn; kho bị thu hồi quyền. | Refresh/login đúng flow, không tự retry 403 mãi. |
| **Xung đột** | `409/412` vì revision thay đổi. | Hiện đối chiếu, không ghi đè không hỏi. |
| **Partial success** | Một ảnh upload thành công, ảnh khác thất bại. | State từng file, retry idempotent, không báo hoàn tất sai. |

### 4.2. “Dữ liệu xấu” không giống “mạng bị lỗi”

Một response `HTTP 200` vẫn có thể không dùng được:

```json
{
  "items": [
    {
      "id": null,
      "warehouseId": "WH-01",
      "revision": "seven",
      "quantity": -8
    }
  ],
  "nextCursor": "same-cursor"
}
```

Với schema yêu cầu `id` non-null và `revision` numeric, decoder phải trả lỗi rõ chứ không **ép mọi giá trị bất thường thành 0** rồi coi là hợp lệ. Trong các API cho phép field tùy chọn/null, cần mô hình hóa `optional` đúng; đừng quá khắt khe với field mới nếu hợp đồng cho phép forward compatibility.

**Cách mong đợi còn tùy domain:** dữ liệu có `quantity=-8` có thể là lỗi nếu ứng dụng cấm âm; nhưng một hệ thống điều chỉnh tồn kho có thể cho phép số âm trong một representation khác. Test phải bám theo business contract thay vì suy đoán từ UI.

### 4.3. Ma trận trạng thái không trộn lỗi

```text
NetworkTransportError
  ├─ offline / DNS / no route
  ├─ timeout / connection reset
  └─ TLS/trust failure

HTTPResponse
  ├─ 2xx -> Decode/Schema -> Domain validation
  ├─ 401/403 -> Auth/Permission
  ├─ 409/412/422 -> Business/Conflict
  ├─ 429 -> Rate limit
  └─ 5xx -> Server unavailable

ClientOperation
  ├─ Cancelled -> Không báo lỗi mạng giả
  └─ StaleResult -> Bỏ qua UI, không hủy transaction đã commit
```

Không hiển thị “Mất mạng” khi nhận được `422` (server đã phản hồi và dữ liệu chưa hợp lệ); không xóa cache khi chỉ có timeout; không hiển thị “Đã lưu” khi mới gửi request mà chưa có ACK hoặc commit local.

## 5. Thiết kế fixtures đáng tin và dễ bảo trì

### 5.1. Một fixture cho một mục đích

Nên có tập response được đặt tên rõ theo tình huống, ví dụ:

| Tên fixture giả định | Thay đổi có chủ đích | Assertion trọng tâm |
| --- | --- | --- |
| `documents_success` | Hai phiếu hợp lệ. | UI hiển thị đúng, cursor null. |
| `documents_empty` | `items=[]`. | Empty state, không báo lỗi. |
| `documents_missing_id` | Một phần tử thiếu `id`. | Decoder/validator bắt lỗi theo policy. |
| `documents_unknown_status` | Status enum mới. | Fallback hoặc error theo chiến lược tương thích. |
| `documents_duplicate_ids` | Hai phần tử cùng ID. | Repository/list dùng identity ổn định hoặc báo lỗi. |
| `documents_cursor_loop` | Cursor trang sau giống trang trước. | Không tải vô hạn. |
| `submit_conflict` | 409/412 + revision. | Giữ nháp, mở đường đối chiếu. |
| `submit_validation` | 422 + fieldErrors. | Focus trường sai, không xóa dữ liệu. |
| `submit_rate_limited` | 429 + Retry-After. | Tôn trọng retry policy; không spam server. |

Khi fixture lớn, có thể dùng builder để biến đổi một vài field từ dữ liệu nền hợp lệ; **nhưng assertion không được bị quá phụ thuộc vào builder** đến mức lỗi parser không bao giờ được thử. Cần vài raw JSON fixtures để kiểm thử thật serializer/decoder.

### 5.2. Biên dữ liệu cần nghĩ tới

- Chuỗi rỗng, chỉ whitespace, tiếng Việt Unicode NFC/NFD, emoji.
- Số 0, âm, cực lớn, số thập phân, độ chính xác và overflow.
- ISO-8601 có timezone, ngày không hợp lệ, timestamp tương lai/quá khứ.
- `null` khác field bị thiếu; `[]` khác `null`.
- Danh sách rất lớn hoặc phân trang hàng nghìn mục.
- IDs có ký tự cần URL encoding; không tự nối URL bằng raw input.
- Nội dung response có cấu trúc lồng nhau, field error thuộc item ID ổn định.
- JSON chứa field không nhận diện trong API mở rộng (nên có forward-compatible handling khi contract cho phép).

**Không cố tình dùng JSON độc hại để log ra nội dung nhạy cảm hoặc thực thi code.** Test input phải an toàn, còn backend/client cần giới hạn kích thước và decode tài nguyên theo chính sách.

### 5.3. Không để test phụ thuộc thứ tự của test khác

Mỗi case nên khởi tạo fixture, state/repository, clock, auth và session riêng hoặc reset rõ. Mock server có hàng đợi responses: test A còn response chưa dùng có thể làm test B nhận sai status. Dùng setup/teardown nhất quán và không dùng singleton mock mutable không bảo vệ khi chạy test song song.

## 6. Kiểm thử mạng chậm: độ trễ được tạo ở đâu?

**Mạng chậm** có nhiều dạng, không chỉ “ngủ 2 giây rồi trả 200”.

### 6.1. Các chiều độ trễ

| Thành phần | Cách giả lập | Thứ có thể hỏng |
| --- | --- | --- |
| Trước khi có headers (*server think time/TTFB*) | Delay bắt đầu response. | Loading dài, timeout cho toàn request. |
| Sau headers, trước body | Trả headers rồi giữ body. | Client đã thấy status nhưng chưa decode xong. |
| Body tải nhỏ giọt | Throttle từng chunk/bytes per period. | Progress/streaming, read timeout, peak memory. |
| Upload gửi chậm | Hạn chế upstream hoặc fake upload transport. | Progress, cancel, socket timeout, file handle. |
| Một request rất chậm trong nhiều request | Để A trả sau B. | Stale UI result, loading/error thuộc sai request. |
| Mất mạng sau khi gửi request | Drop connection sau request/giữa response. | UnknownResult: server có thể đã commit. |
| Network switch Wi-Fi ↔ di động | Device/network-shaping test. | Connection retry, DNS, cache, OS policy. |

### 6.2. Độ trễ giả lập ở repository khác HTTP

```mermaid
sequenceDiagram
    participant U as UI
    participant V as ViewModel
    participant F as Fake Repository
    participant H as HTTP Client + Mock Server
    U->>V: Tải phiếu
    V->>F: Fake trả sau delay 2s
    Note over F: Chỉ thử UI/state; không thử HTTP parser
    F-->>V: Fixture phiếu
    V-->>U: Success
    U->>V: Tải phiếu qua HTTP test
    V->>H: GET /v1/documents
    Note over H: Delay headers/body, status/schema cụ thể
    H-->>V: HTTP 200 và JSON
    V-->>U: Decoder + UI state
```

**Fake repository + virtual time** thích hợp để kiểm thử UI nhanh và ổn định. **Mock HTTP server + độ trễ mạng thực** thích hợp để kiểm tra timeout, request headers và transport. Đừng cố thay mọi network test bằng `delay` trong fake: điều đó không tái hiện socket reset, body bị cắt hay khác biệt giữa header timeout và body timeout.

### 6.3. Chọn timeout có ý nghĩa

Một request có thể có:

- **Connection timeout:** thời gian thiết lập kết nối.
- **Read timeout:** giới hạn chờ dữ liệu tại một giai đoạn đọc, tùy thư viện.
- **Write timeout:** giới hạn viết payload theo network API.
- **Call/request timeout:** hạn tổng cho toàn request, nếu client hỗ trợ.
- **Deadline UI:** thời gian người dùng muốn đợi trước khi hiển thị trạng thái/thử lại, có thể khác timeout transport.

Một case giả lập *header delay 1500 ms* chỉ gây timeout khi nó vượt loại timeout mà client thực sự kiểm soát. Test cần xác minh **cấu hình client đang dùng** thay vì cứ delay 2 giây rồi kết luận timeout chắc chắn xảy ra trên mọi phiên bản SDK.

## 7. Android: fake repository để kiểm thử UI và vòng đời

### 7.1. Tách giao diện repository khỏi transport

Ví dụ Kotlin tối giản:

```kotlin
data class Document(
    val id: String,
    val quantity: Int,
    val revision: Long
)

interface DocumentRepository {
    suspend fun loadDocuments(): List<Document>
}

class FakeDocumentRepository(
    private val documents: List<Document>,
    private val beforeReturn: suspend () -> Unit = {}
) : DocumentRepository {
    var calls = 0
        private set

    override suspend fun loadDocuments(): List<Document> {
        calls += 1
        beforeReturn()
        return documents
    }
}
```

Trong unit test của ViewModel, truyền `beforeReturn = { delay(2000) }` hoặc một `CompletableDeferred<Unit>` để chủ động kiểm soát lúc dữ liệu trả về. Các giá trị `calls` trong ví dụ giả định test gọi tuần tự; khi có nhiều thread, dùng cơ chế đồng bộ an toàn.

### 7.2. State cần kiểm tra không chỉ là danh sách

```kotlin
sealed interface DocumentsUiState {
    data object Idle : DocumentsUiState
    data object Loading : DocumentsUiState
    data class Success(val documents: List<Document>) : DocumentsUiState
    data object Empty : DocumentsUiState
    data class Failure(val message: String) : DocumentsUiState
}
```

Đặt sự khác nhau rõ:

1. `Loading`: đang chờ, không treo main thread.
2. `Success(emptyList())` có thể được map sang `Empty`, không phải lỗi.
3. `Failure`: kết quả lỗi; quyết định có giữ dữ liệu cache đang hiển thị hay không tùy UX.
4. Khi rời màn hình, job tải phục vụ UI nên được hủy/không nhận kết quả muộn; repository vẫn phải giữ dữ liệu đã commit.
5. Nếu một lần refresh mới đã bắt đầu, response lần trước không được làm UI quay về state cũ.

### 7.3. Kiểm thử bằng virtual time

Với `kotlinx-coroutines-test`, dùng `runTest`, test dispatcher và scheduler để điều khiển thời gian:

```kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.async
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

class FakeRepositoryTest {
    @Test
    fun returnsAfterControlledSignal() = runTest {
        val gate = CompletableDeferred<Unit>()
        val fake = FakeDocumentRepository(
            documents = listOf(Document("DOC-101", 12, 7)),
            beforeReturn = { gate.await() }
        )

        val task = backgroundScope.async {
            fake.loadDocuments()
        }

        gate.complete(Unit)
        assertEquals("DOC-101", task.await().first().id)
        assertEquals(1, fake.calls)
    }
}
```

Ví dụ dùng `kotlinx.coroutines.async` và test dependencies tương ứng. `CompletableDeferred` cho phép chủ động giải phóng hoạt động; không phụ thuộc ngủ 2 giây ngoài đời. Khi kiểm thử ViewModel thực, phải cấu hình `Dispatchers.Main` bằng test dispatcher và reset sau test theo quy tắc test framework để không làm ảnh hưởng test khác.

## 8. Android: kiểm thử HTTP bằng OkHttp MockWebServer

### 8.1. Tại sao cần mock ở tầng HTTP?

Fake repository đã bỏ qua những bước như tạo URL, gắn query/header, serialize JSON, chọn timeout, kết nối, đọc response và decode. **MockWebServer** là một lựa chọn trên JVM/Android để dựng server HTTP trong bài test; client thật gửi request tới `server.url(...)`, server trả những `MockResponse` do test định nghĩa.

Phần này minh họa API theo phong cách **OkHttp MockWebServer 4.x** (`okhttp3.mockwebserver`). Các phiên bản MockWebServer/OkHttp khác có thể thay đổi artifact, package hoặc API; hãy dùng tài liệu tương ứng với dependency dự án. Không coi code minh họa là cam kết tương thích với mọi bản thư viện.

### 8.2. Một test kiểm tra request và JSON thành công

```kotlin
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Before
import org.junit.Test
import java.util.concurrent.TimeUnit

class DocumentsHttpTest {
    private val server = MockWebServer()
    private val client = OkHttpClient.Builder()
        .callTimeout(3, TimeUnit.SECONDS)
        .build()

    @Before
    fun setUp() {
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
        client.dispatcher.executorService.shutdown()
        client.connectionPool.evictAll()
    }

    @Test
    fun requestIncludesPathAndParsesJson() {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody(
                    """{"items":[{"id":"DOC-101",
                      "warehouseId":"WH-01",
                      "status":"PENDING",
                      "revision":7,
                      "quantity":12}],"nextCursor":null}"""
                )
        )

        val request = Request.Builder()
            .url(server.url("/v1/documents"))
            .get()
            .header("Accept", "application/json")
            .build()

        // Chỉ chạy trong JUnit test thread, KHÔNG trên Android main.
        client.newCall(request).execute().use { response ->
            assertEquals(200, response.code)
            val json = response.body?.string()
            assertNotNull(json)
            // Trong test production, decode bằng parser thật của app
            // và assert Document DTO, không chỉ contains chuỗi.
            check(json!!.contains("DOC-101"))
        }

        val recorded = server.takeRequest(2, TimeUnit.SECONDS)
        assertNotNull(recorded)
        assertEquals("GET", recorded!!.method)
        assertEquals("/v1/documents", recorded.path)
        assertEquals("application/json", recorded.getHeader("Accept"))
    }
}
```

Ví dụ này kiểm tra request HTTP thực của OkHttp và response mẫu, nhưng assertion trên body **chưa thử serializer JSON chuyên dụng**. Trong dự án thật, truyền `server.url("/")` qua dependency injection vào Retrofit/HTTP client hoặc repository đang dùng, để kiểm thử chính decoder, interceptor và DTO của app. Đừng duy trì một client thứ hai chỉ dùng trong test rồi tưởng ứng dụng thật đã được kiểm tra.

**Vòng đời server:** khởi tạo và shutdown mỗi test hoặc fixture scope thích hợp, không để test khác dùng lại response còn trong hàng đợi. Một số client có dispatcher/connection pool do app chia sẻ; việc shutdown test client phải đúng owner, không đóng nhầm singleton đang dùng bởi các test khác.

### 8.3. Mock HTTP 422 cho lỗi validation

```kotlin
server.enqueue(
    MockResponse()
        .setResponseCode(422)
        .setHeader("Content-Type", "application/json")
        .setBody(
            """{"type":"VALIDATION_FAILED",
              "fieldErrors":[
                {"field":"quantity",
                 "code":"QUANTITY_OUT_OF_RANGE",
                 "params":{"min":1,"max":500}}
              ]}"""
        )
)
```

Test logic application phải xác nhận:

1. Không đánh dấu phiếu là server accepted.
2. Lỗi được map vào đúng `quantity` theo mã lỗi ổn định.
3. Giá trị nhân viên đã nhập vẫn còn để sửa.
4. Không tự retry vô hạn vì lỗi validation có thể sửa.
5. Tác vụ submit hoàn tất trạng thái loading và không sinh bản ghi mới không mong muốn.

**Không chỉ assert `response.code == 422`.** Bài toán mobile là state và dữ liệu của người dùng sau lỗi.

### 8.4. Mock response chậm và socket bị ngắt

```kotlin
import okhttp3.mockwebserver.SocketPolicy

// Tình huống A: server trả 200 nhưng đợi trước khi gửi body.
server.enqueue(
    MockResponse()
        .setResponseCode(200)
        .setBody("""{"items":[],"nextCursor":null}""")
        .setBodyDelay(1500, TimeUnit.MILLISECONDS)
)

// Tình huống B: kết nối bị ngắt khi bắt đầu xử lý.
server.enqueue(
    MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START)
)
```

Đây là hai **response nối tiếp trong hàng đợi** của server, không phải hai response cho cùng một request. Nếu cần kiểm soát request A/B đồng thời, thay vì chỉ `enqueue` tuần tự, dùng **dispatcher của mock server** hoặc fake/gate có request identity để trả response theo yêu cầu. Kiểm thử thời gian thật có thể chậm; dùng nó cho integration cases cần TCP/timeout, còn unit tests nên dùng virtual time.

`setBodyDelay` không nhất thiết đại diện cho một mạng bị giới hạn băng thông; để mô phỏng body tải nhỏ giọt, phiên bản MockWebServer hỗ trợ `throttleBody` theo tham số bytes/period. Với test mất mạng nhiều kiểu, chọn socket policy chính xác và kiểm tra exception/timeout tương ứng. Đừng dựa vào exception message theo ngôn ngữ của hệ điều hành; assert **loại lỗi đã map vào domain**.

### 8.5. Kiểm tra timeout phải rõ loại

```kotlin
val shortClient = OkHttpClient.Builder()
    .connectTimeout(1, TimeUnit.SECONDS)
    .readTimeout(300, TimeUnit.MILLISECONDS)
    .callTimeout(2, TimeUnit.SECONDS)
    .build()

server.enqueue(
    MockResponse()
        .setResponseCode(200)
        .setBody("""{"items":[]}""")
        .setBodyDelay(1, TimeUnit.SECONDS)
)

// Chạy client request trên test worker/background context:
// Xác minh timeout/error mapping của app, không assert
// mọi thiết bị đều ném cùng một chuỗi exception.
```

Trong ví dụ, read timeout nhỏ hơn body delay, nên request có thể thất bại **khi đọc body**; test thật cần đọc body tới khi hoàn tất, không chỉ lấy status/header. Cấu hình `callTimeout` là hạn cho toàn call. Kiểm thử connection timeout cần điều kiện transport khác; gọi `localhost` mock server thường kết nối nhanh, nên **không dùng body delay để tuyên bố đã thử connect timeout**.

## 9. Android: tích hợp Retrofit, JSON decoder và StateFlow

### 9.1. Retrofit interface theo hợp đồng minh họa

```kotlin
import retrofit2.http.GET
import retrofit2.http.Query
import retrofit2.http.Header

data class DocumentsDto(
    val items: List<DocumentDto>,
    val nextCursor: String?
)

data class DocumentDto(
    val id: String,
    val warehouseId: String,
    val status: String,
    val revision: Long,
    val quantity: Int
)

interface DocumentsApi {
    @GET("v1/documents")
    suspend fun listDocuments(
        @Query("cursor") cursor: String? = null,
        @Header("Authorization") authorization: String
    ): DocumentsDto
}
```

Đây là **DTO minh họa**; cấu hình converter (Moshi/Gson/kotlinx.serialization), adapter và base URL thực tế cần được khởi tạo trong ứng dụng/test. Khi server trả `id=null` hoặc `revision="seven"`, kết quả decode phụ thuộc converter và cấu hình strictness. Cần test **bộ decoder thật** để xác minh nullability, thiếu field và enum unknown; không giả định mọi converter ném cùng exception cho mọi trường hợp.

### 9.2. Cách đưa mock server vào client thật

```kotlin
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

val retrofit = Retrofit.Builder()
    .baseUrl(server.url("/"))
    .client(client)
    .addConverterFactory(GsonConverterFactory.create())
    .build()

val api = retrofit.create(DocumentsApi::class.java)
```

Ví dụ này giả định đã có biến `server` và `client` từ mục 8. Nếu production dùng converter khác, **test với chính converter đó**. Kết hợp fake token provider để kiểm tra 401/refresh mà không cần token production.

### 9.3. Luồng state UI khi mạng chậm

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Load
    Loading --> Content: 200 + items hợp lệ
    Loading --> Empty: 200 + items rỗng
    Loading --> Unauthorized: 401
    Loading --> Failure: 5xx / transport / parse
    Loading --> Cancelled: User rời màn hình
    Failure --> Loading: Retry nếu phù hợp
    Content --> Refreshing: Pull-to-refresh
    Refreshing --> Content: Response mới hợp lệ
    Refreshing --> Content: Request lỗi, giữ cache + cảnh báo
```

Đây là một state machine **minh họa**, không phải tất cả app phải dùng đúng các state. Với offline-first, nguồn chính có thể là Room database `Flow`; network refresh ghi repository rồi UI quan sát DB, nên một lỗi request không nhất thiết làm mất `Content` cũ.

**Tránh phản mẫu:** spinner chỉ biến mất khi success, còn lỗi hoặc cancellation làm `loading=true` mãi; hoặc hủy request rồi nhận callback muộn ghi đè kết quả của màn hình khác.

## 10. iOS: dependency injection trước khi giả lập URLSession

### 10.1. Tách interface HTTP khỏi logic màn hình

Swift cho phép định nghĩa transport có thể thay thế trong test:

```swift
import Foundation

protocol HTTPTransport: Sendable {
    func send(_ request: URLRequest)
        async throws -> (Data, HTTPURLResponse)
}

struct URLSessionTransport: HTTPTransport {
    let session: URLSession

    func send(_ request: URLRequest)
        async throws -> (Data, HTTPURLResponse) {
        let (data, response) = try await session.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw URLError(.badServerResponse)
        }
        return (data, http)
    }
}

struct DocumentPage: Decodable, Sendable {
    let items: [DocumentDto]
    let nextCursor: String?
}

struct DocumentDto: Decodable, Sendable {
    let id: String
    let warehouseId: String
    let status: String
    let revision: Int
    let quantity: Int
}

struct DocumentsAPI: Sendable {
    let transport: any HTTPTransport
    let baseURL: URL

    func load() async throws -> DocumentPage {
        let url = baseURL.appending(path: "v1/documents")
        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue("application/json",
                         forHTTPHeaderField: "Accept")

        let (data, http) = try await transport.send(request)
        guard (200...299).contains(http.statusCode) else {
            // App thật map 401/403/409/429/5xx và error body.
            throw URLError(.badServerResponse)
        }
        return try JSONDecoder().decode(DocumentPage.self, from: data)
    }
}
```

Trong ứng dụng thật, nên dùng **transport injected ở app composition root** và auth provider chuyên trách; tránh lưu Bearer token trong đối tượng `Sendable` có thể bị log hoặc cache không đúng phạm vi. API URL composition nên được kiểm tra về dấu `/`, percent encoding, query và HTTPS.

`URL.appending(path:)` yêu cầu xét **availability của deployment target** tương ứng (hoặc dùng `URLComponents` nếu cần hỗ trợ bản iOS cũ); đoạn ví dụ ưu tiên diễn đạt contract API. Thêm pagination và mapping lỗi có cấu trúc ở service/repository chứ không diễn giải tất cả non-2xx là “mất mạng”.

### 10.2. Fake transport trả kết quả có kiểm soát

```swift
import Foundation

struct StubHTTPTransport: HTTPTransport {
    let reply: @Sendable (URLRequest) async throws
        -> (Data, HTTPURLResponse)

    func send(_ request: URLRequest)
        async throws -> (Data, HTTPURLResponse) {
        try await reply(request)
    }
}

func makeStubSuccess() -> StubHTTPTransport {
    StubHTTPTransport { request in
        let json = """
        {"items":[{"id":"DOC-101","warehouseId":"WH-01",
          "status":"PENDING","revision":7,"quantity":12}],
          "nextCursor":null}
        """
        let response = HTTPURLResponse(
            url: request.url!,
            statusCode: 200,
            httpVersion: "HTTP/1.1",
            headerFields: ["Content-Type": "application/json"]
        )!
        return (Data(json.utf8), response)
    }
}
```

Ở đây `StubHTTPTransport` giúp test decoder/service với dữ liệu kiểm soát mà không mở TCP socket. Các force unwrap `!` chỉ phù hợp khi fixture URL do test thiết lập chắc chắn hợp lệ; trong production tránh force unwrap trên dữ liệu không tin cậy.

### 10.3. Test Swift async trên XCTest

```swift
import XCTest

final class DocumentsAPITests: XCTestCase {
    func testDecodesKnownResponse() async throws {
        let api = DocumentsAPI(
            transport: makeStubSuccess(),
            baseURL: URL(string: "https://example.invalid/")!
        )
        let page = try await api.load()

        XCTAssertEqual(page.items.count, 1)
        XCTAssertEqual(page.items.first?.id, "DOC-101")
        XCTAssertNil(page.nextCursor)
    }
}
```

Domain `example.invalid` là địa chỉ không dùng cho dịch vụ thật; fake transport không thực hiện network. Test này kiểm decoder và logic của `DocumentsAPI`, **không kiểm tra URLSession thực có gửi headers qua HTTP đúng không**. Để kiểm tra phần đó, dùng `URLProtocol` hoặc local HTTP server.

## 11. iOS: URLProtocol chặn request của URLSession

### 11.1. Khi nào dùng URLProtocol?

`URLProtocol` có thể được đăng ký trong `URLSessionConfiguration.protocolClasses` cho session kiểm thử, cho phép client dùng chính `URLSession.data(for:)` nhưng nhận response từ test adapter.

Ưu điểm:

- Thử phần tạo `URLRequest`, headers, HTTP status và decoder thực.
- Không cần server mạng ngoài hoặc quyền đăng nhập.
- Có thể điều khiển lỗi transport hoặc dữ liệu HTTP ở test level.

Hạn chế:

- Cần quản lý state handler cẩn thận nếu test chạy song song.
- Không tái hiện đầy đủ DNS/TLS/trust/cellular path vì request đã bị chặn trước transport thực.
- Một số cơ chế như **background URLSession** có quy tắc riêng; không giả định custom URLProtocol sẽ thay thế kiểm thử upload nền trên thiết bị thật.

### 11.2. MockURLProtocol tối giản, trả response ngay

```swift
import Foundation

final class ProtocolStubStore: @unchecked Sendable {
    typealias Handler = @Sendable (URLRequest) throws
        -> (HTTPURLResponse, Data)

    private let lock = NSLock()
    private var handler: Handler?

    func setHandler(_ newHandler: @escaping Handler) {
        lock.lock()
        handler = newHandler
        lock.unlock()
    }

    func reset() {
        lock.lock()
        handler = nil
        lock.unlock()
    }

    func respond(to request: URLRequest) throws
        -> (HTTPURLResponse, Data) {
        lock.lock()
        let selected = handler
        lock.unlock()
        guard let selected else {
            throw URLError(.resourceUnavailable)
        }
        return try selected(request)
    }
}

final class StubURLProtocol: URLProtocol {
    static let store = ProtocolStubStore()

    override class func canInit(with request: URLRequest) -> Bool {
        true
    }

    override class func canonicalRequest(
        for request: URLRequest
    ) -> URLRequest {
        request
    }

    override func startLoading() {
        do {
            let (response, data) = try Self.store.respond(to: request)
            client?.urlProtocol(
                self,
                didReceive: response,
                cacheStoragePolicy: .notAllowed
            )
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }

    override func stopLoading() {
        // Bản đơn giản trả ngay, không có delayed callback để cancel.
    }
}
```

`ProtocolStubStore` dùng lock để đọc/ghi handler một cách đồng bộ. `@unchecked Sendable` đặt trách nhiệm an toàn dữ liệu lên implementation; cần review và test theo Swift strict concurrency khi dự án nâng toolchain. **Không dùng một static store chung cho các XCTest chạy song song có handler khác nhau**; mỗi test phải serialize setup/teardown hoặc xây registry theo test/session riêng.

### 11.3. Cấu hình session riêng cho test

```swift
let config = URLSessionConfiguration.ephemeral
config.protocolClasses = [StubURLProtocol.self]
let session = URLSession(configuration: config)

StubURLProtocol.store.setHandler { request in
    let response = HTTPURLResponse(
        url: request.url!,
        statusCode: 503,
        httpVersion: "HTTP/1.1",
        headerFields: ["Content-Type": "application/json"]
    )!
    return (response, Data(#"{"code":"TEMPORARY_UNAVAILABLE"}"#.utf8))
}

let api = DocumentsAPI(
    transport: URLSessionTransport(session: session),
    baseURL: URL(string: "https://example.invalid/")!
)
// Trong XCTest async: gọi api.load(), assert lỗi được map.
// Trong tearDown: store.reset(); session.invalidateAndCancel().
```

Ở ví dụ 503, `DocumentsAPI.load()` hiện chỉ ném `URLError(.badServerResponse)`. Để kiểm thử UX phân biệt 503/422/401, trước hết phải mở rộng implementation thực thành domain `APIError` dựa trên `http.statusCode` và error body; đừng viết một test “chờ 503 map đúng” khi code hiện tại cố tình chưa map.

### 11.4. Trường hợp delay và cancellation với URLProtocol

Để giả lập response **đến muộn** qua URLProtocol, subclass cần:

1. Sắp lịch callback trên queue/test scheduler thay vì trả ngay trong `startLoading()`.
2. Lưu một token hủy và đánh dấu khi `stopLoading()` được gọi.
3. Không gửi callback `urlProtocolDidFinishLoading` sau khi task đã bị hủy.
4. Test riêng cho SDK callback **không hợp tác với cancellation** ở tầng adapter; đây là kịch bản stale result khác với contract của URLProtocol.

Với unit test UI, dùng injected fake có **gate/continuation** sẽ đơn giản và ổn định hơn timer thời gian thực. Với integration test socket/timeout trên iOS, có thể dùng local mock HTTP server hoặc công cụ network conditioning ở môi trường phát triển/thiết bị, theo điều kiện cấu hình OS.

## 12. Response lỗi HTTP: mapping, retry và giao diện

### 12.1. Không phải lỗi nào cũng “thử lại”

| Loại | Diễn giải theo hợp đồng ví dụ | Hành vi cần thử |
| --- | --- | --- |
| `400` | Payload/syntax không đúng. | Không retry vô điều kiện; log an toàn, kiểm parser/client contract. |
| `401` | Cần xác thực lại hoặc token hết hạn. | Thử refresh theo policy, giới hạn vòng lặp; nếu thất bại chuyển đăng nhập. |
| `403` | Không có quyền. | Không refresh/retry vô tận; giữ draft nếu được phép, hiển thị quyền. |
| `404` | Không tìm được resource. | Thể hiện removed/not-found; tránh tự tạo ID mới. |
| `409/412` | Xung đột hoặc failed precondition. | Tải revision, reconcile, cho sửa hoặc giải quyết xung đột. |
| `422` | Validation/business rule không hợp lệ theo API. | Map fieldErrors, giữ input, không retry tới khi dữ liệu đổi. |
| `429` | Rate limit. | Tôn trọng `Retry-After` và giới hạn retry/thông lượng. |
| `500/502/503/504` | Lỗi server/gateway tạm thời có thể retry theo policy. | Backoff có jitter, giới hạn số lần; hiển thị pending hợp lý. |
| Transport timeout/reset | Không nhận được kết quả xác nhận. | Phân biệt GET với POST có tác dụng; POST cần idempotency/reconcile. |
| Decoder error | HTTP có thể trả 200 nhưng JSON/schema sai. | Không tự động gắn nhãn “không có mạng”; quan sát contract error. |

**Không áp quy tắc trên thành “chuẩn cố định”.** Mỗi API có contract retry khác nhau; một `503` có thể có side effect đã được ghi trước khi gateway lỗi. Với lệnh tạo/sửa, tính an toàn của retry phụ thuộc **idempotency key và nguồn sự thật server**, không chỉ HTTP status.

### 12.2. Ví dụ error body có cấu trúc

```json
{
  "type": "VALIDATION_FAILED",
  "requestId": "req-test-007",
  "fieldErrors": [
    {
      "field": "quantity",
      "code": "QUANTITY_OUT_OF_RANGE",
      "params": { "min": 1, "max": 500 }
    }
  ],
  "formErrors": []
}
```

Client nên parse lỗi theo **schema được tài liệu hóa**, ánh xạ `code` sang thông báo bản địa hóa, hiển thị trường sai và cho phép sửa. Nếu server trả field/code chưa nhận diện, app cũ cần fallback an toàn ở cấp form và giữ dữ liệu nháp, không crash hoặc hiển thị nguyên stack trace.

### 12.3. Thử lỗi auth khi nhiều request cùng nhận 401

Giả sử ba request đồng thời nhận 401:

```mermaid
sequenceDiagram
    participant A as API A
    participant B as API B
    participant C as API C
    participant T as Token Coordinator
    participant S as Auth Server
    A-->>T: 401
    B-->>T: 401
    C-->>T: 401
    T->>S: Refresh token (một lượt phù hợp policy)
    S-->>T: Access token mới
    T-->>A: Retry có kiểm soát
    T-->>B: Retry có kiểm soát
    T-->>C: Retry có kiểm soát
```

Test cần xác minh auth coordinator không phát **ba refresh requests song song ngoài ý muốn**, không retry 401 vô hạn, không gửi token tài khoản A sau khi người dùng đã đăng nhập tài khoản B và không log Bearer token. Một số API refresh token có cơ chế rotation; việc tự retry đồng thời sai cách có thể làm token cũ bị vô hiệu hóa và người dùng bị logout bất ngờ.

### 12.4. Retry-After và backoff

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/json

{"code":"RATE_LIMITED"}
```

Trong ví dụ, `Retry-After: 5` gợi ý đợi 5 giây theo semantics HTTP. Header cũng có thể mang ngày HTTP; cần parser đáng tin cậy và giới hạn an toàn cho các giá trị quá lớn/không hợp lệ. Trường hợp offline hoặc app nền, scheduler OS có thể thực thi **sau** thời điểm tính toán chứ không nhất thiết đúng tại thời điểm mong muốn.

**Backoff có jitter** giúp tránh hàng nghìn thiết bị cùng retry tại một giây khi server phục hồi. Không test bằng việc ngủ 5 giây thật trong mọi unit test: tách scheduler/clock thành dependency có thể điều khiển và kiểm tra `nextRetryAt`, số lần gọi, giới hạn retry.

## 13. Tình huống mạng chậm và kết quả đến muộn

### 13.1. Search A, B và response đảo thứ tự

Người dùng gõ `"DOC-1"` rồi sửa thành `"DOC-10"`. Request A có độ trễ 2 giây, B chỉ 100 ms. B đến trước A; nếu UI nhận kết quả nào cuối cùng thì hiển thị kết quả đó, A sẽ đè B.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as UI state holder
    participant A as Request A: DOC-1
    participant B as Request B: DOC-10
    U->>VM: Nhập DOC-1
    VM->>A: Bắt đầu A, generation=1
    U->>VM: Sửa DOC-10
    VM->>VM: generation=2, cancel A nếu có thể
    VM->>B: Bắt đầu B
    B-->>VM: Kết quả B đến trước
    VM->>VM: Áp B vì generation=2
    A-->>VM: Response A đến muộn
    VM->>VM: Bỏ A vì generation=1 không còn hiện hành
```

**Ba lớp bảo vệ:**

1. **Debounce** giảm số request không cần thiết.
2. **Cancellation** tránh tốn tài nguyên nếu transport/SDK hợp tác.
3. **Generation/query/account/scene guard** đảm bảo response cũ không được ghi vào UI mới.

**Đừng chỉ hủy request.** Khi server đã phản hồi/callback ở hàng đợi khác, cancellation có thể không ngăn callback cũ tới. Test fake phải cố tình trả A **sau khi nhận cancel** để kiểm tra guard.

### 13.2. Fake có cổng điều khiển thay vì sleep

Trong Kotlin unit test, có thể dùng `CompletableDeferred` cho A và B, để test chọn thứ tự hoàn tất. Trong Swift, dùng actor giữ `CheckedContinuation` hoặc một fake transport có gate tương đương.

Một bộ test tốt:

- B hoàn tất trước A → chỉ B được hiển thị.
- A thất bại sau khi B đã thành công → lỗi A không thay thế kết quả B.
- Người dùng thay đổi query **trong khi debounce B chưa hết** → A không còn quyền cập nhật UI ngay.
- Người dùng rời màn hình → request đã hủy/response muộn không cập nhật view không còn tồn tại.
- Đổi tài khoản/tenant/scene → response thuộc context cũ không xuất hiện ở context mới.

### 13.3. Loading là state theo request hiện tại

Một lỗi tinh vi:

```text
T0: A bắt đầu, loading=true
T1: User đổi input, B bắt đầu, loading=true
T2: A kết thúc, finally { loading=false }
T3: B vẫn đang chạy, UI không còn spinner
```

Khi cleanup, chỉ thay loading nếu operation đang kết thúc **vẫn là attempt hiện hành**. Ví dụ dùng `requestId` hoặc `generation` kiểm tra trước khi thay state. Không chỉ kiểm tra lúc gán kết quả thành công; lỗi và `finally` cũng có thể ghi đè state mới.

### 13.4. Không dùng latest-wins cho mọi hành động

Search có thể là latest-wins, nhưng một **POST tạo phiếu** là tác vụ có side effect. Người dùng bấm Lưu rồi chuyển màn hình không có nghĩa yêu cầu trước bị “xóa khỏi lịch sử” hoặc backend rollback. Cần operation ID, trạng thái local pending và quy tắc đối soát. Đặc biệt, **response muộn từ POST** không được mù quáng hiển thị ở màn hình khác, nhưng có thể cần cập nhật **repository** nếu ACK phù hợp operation/revision.

## 14. Timeout sau khi server có thể đã ghi dữ liệu

### 14.1. Vì sao timeout không có nghĩa server chưa làm gì?

```mermaid
sequenceDiagram
    participant U as App
    participant N as Network
    participant S as Server
    U->>N: POST /documents, operationId=OP-101
    N->>S: Truyền request
    S->>S: Validate, transaction commit DOC-101
    S--xN: Response ACK bị mất
    N--xU: Timeout
    Note over U: Không biết chắc server đã commit hay chưa
    U->>S: Retry / reconcile với CÙNG OP-101
    S-->>U: Kết quả operation cũ, không tạo thêm phiếu
```

Nếu client mỗi lần retry tạo **operationId mới**, server có thể coi là hai yêu cầu tạo phiếu độc lập và ghi hai lần. Nếu client xóa nháp sau timeout, người dùng có thể mất dữ liệu hoặc không tìm được phiếu đã tạo.

### 14.2. Hợp đồng idempotency tối thiểu

Với một thao tác nghiệp vụ có side effect:

- Sinh operation ID **một lần khi tạo ý định gửi**.
- Lưu ID cùng payload/snapshot trong DB/outbox nếu cần retry qua process death.
- Gửi cùng ID ở mọi attempt của **cùng operation**, ví dụ header `Idempotency-Key` theo hợp đồng backend.
- Backend xác minh ID được scope đúng tenant/user/operation và bảo vệ bằng transaction hoặc constraint.
- Nếu ID đã xử lý, backend trả lại kết quả tương ứng hoặc trạng thái để client đối soát.
- Nếu payload thay đổi có ý nghĩa, đó là **operation/revision mới** theo hợp đồng; không tái sử dụng ID cũ với payload khác.
- Client đánh dấu `SYNCED` chỉ sau ACK đúng operation và phiên bản.

**Idempotency không giống optimistic concurrency:** idempotency ngăn một operation lặp gây side effect nhiều lần; version/ETag/expectedRevision chống hai operation **khác nhau** ghi đè dữ liệu cũ. Bộ test phải có cả hai.

### 14.3. Test case cụ thể cho lỗi khó

1. Fake backend **đã ghi thành công** và gắn `operationId=OP-101`.
2. Transport của lần gửi đầu trả `timeout` cho client, không chuyển ACK.
3. Ứng dụng giữ `OP-101` ở trạng thái `UNKNOWN/PENDING`, không báo thất bại nghiệp vụ vĩnh viễn.
4. Sync engine retry hoặc query kết quả cùng operation ID.
5. Fake backend trả kết quả đã commit.
6. Assert server có **đúng một phiếu**, client có **đúng một operation đã ACK**, không mất file/ảnh.
7. Khởi động lại tiến trình giữa bước 3 và 4 để chứng minh ID đã lưu bền.

Đừng chỉ dùng `SocketPolicy.DISCONNECT_AT_START` rồi kết luận đã test “timeout sau commit”: ngắt kết nối **trước khi server xử lý** và ngắt response **sau khi backend đã commit** có hậu quả nghiệp vụ khác nhau. Trường hợp sau nên được mô phỏng ở fake backend/integration fixture có state hoặc server test chủ động “commit rồi drop response”.

## 15. Offline-first, mạng đổi trạng thái và tác vụ nền

### 15.1. Có mạng không đồng nghĩa API sử dụng được

Thiết bị báo network available nhưng có thể gặp:

- Captive portal hoặc DNS resolution lỗi.
- TLS/trust error, proxy chặn hoặc backend unreachable.
- 4G chập chờn, đổi Wi-Fi sang cellular, request chỉ gửi được một phần.
- Backend 503/429 dù Internet hoạt động.
- App bị background/suspended trong khi upload.

Không kiểm connectivity flag rồi **bỏ hẳn xử lý lỗi network tại request**. Connectivity status chỉ là tín hiệu hỗ trợ UX/scheduling; request thật vẫn phải xử lý timeout và response.

### 15.2. Luồng dữ liệu bền vững

```mermaid
flowchart TD
    A["User tạo phiếu"] --> B["Validation local"]
    B --> C["DB transaction: document + outbox"]
    C --> D["UI: Đã lưu trên thiết bị, chờ đồng bộ"]
    C --> E["Sync scheduler / OS constraints"]
    E --> F["POST cùng operationId"]
    F --> G{"Result"}
    G -->|ACK| H["DB transaction: SYNCED"]
    G -->|Timeout / 5xx| I["Giữ PENDING, retry an toàn"]
    G -->|409 / 422 / 403| J["NEEDS_CORRECTION / conflict"]
    H --> K["UI observe repository"]
    I --> E
    J --> K
```

Khi mock mạng chậm hoặc offline, cần xác minh:

- Phiếu và attachment **được ghi cục bộ thành công** trước khi UI báo đã lưu.
- Thời điểm server offline không làm mất transaction đã commit.
- Lỗi retryable vẫn giữ operation ID và dữ liệu đúng snapshot.
- Lỗi nghiệp vụ không retry vô hạn; người dùng có đường sửa.
- Khi server ACK, repository cập nhật đúng revision, không đánh dấu phiên bản mới hơn là synced do ACK cũ.
- Khi app bị chấm dứt, pending operations vẫn đọc lại được từ DB/outbox.

### 15.3. Android và iOS khác nhau ở nền hệ điều hành

**Android:** có thể dùng WorkManager cho công việc cần tiếp tục khi điều kiện cho phép, nhưng phải lưu operation vào DB trước và không hứa chạy ngay. **iOS:** sử dụng các cơ chế như BGTaskScheduler/background URLSession nếu phù hợp loại việc, theo giới hạn hệ điều hành; Swift `Task` không tự sống xuyên process death.

Một mock repository với `delay(1000)` không chứng minh WorkManager hoặc background URLSession hoạt động khi OS đình chỉ app. Phải có **instrumentation/device tests** kết hợp network conditioning và quan sát bền vững.

### 15.4. Một lỗi retry phụ thuộc trật tự

Giả sử outbox có `CREATE DOC-101` và `ADD_PHOTO DOC-101`. Mock server làm CREATE chậm 2 giây, ADD_PHOTO nhanh 100 ms. Nếu hai operation gửi song song không có dependency, ADD_PHOTO có thể nhận 404 vì document chưa tồn tại.

Test cần kiểm tra `dependsOn`, sequence hoặc revision để ADD_PHOTO chỉ gửi khi CREATE được ACK theo hợp đồng. Các phiếu **độc lập** vẫn có thể đồng bộ song song có giới hạn. Đây là **ordering test**, không giải quyết bằng cách tăng timeout hay cho phép 404 retry vô hạn.

## 16. Phân trang, cache và dữ liệu lỗi

### 16.1. Test cursor lặp và kết quả chồng trang

Một API cursor-based pagination trả:

```json
{
  "items": [{"id":"DOC-101","revision":7}],
  "nextCursor": "cursor-A"
}
```

Nếu trang sau cũng trả `nextCursor="cursor-A"`, client không được fetch vô hạn. Có thể nhận diện cursor lặp, giới hạn số trang/dữ liệu hoặc trả lỗi contract phù hợp. Một số backend cho phép cùng ID xuất hiện ở hai trang khi dữ liệu thay đổi; repository/UI nên có identity/version strategy, không dựa vào index của list để bảo vệ dữ liệu.

### 16.2. Cache cũ và response chậm

Giả sử DB chứa DOC-101 revision 8, nhưng HTTP mock trả bản cũ revision 7 sau 2 giây. Nếu repository ghi đè 8 bằng 7 không điều kiện, người dùng bị “lùi” dữ liệu. Test:

1. Seed DB revision 8.
2. Cho request revision 7 trả chậm.
3. Trong lúc chờ, UI vẫn quan sát revision 8 từ DB.
4. Khi 7 tới, repository áp chính sách revision/merge, **không ghi đè 8** nếu contract coi 8 mới hơn.
5. Khi server trả revision 9, repository cập nhật phù hợp.

**Không có một quy tắc merge phổ quát.** Một số dữ liệu có server authoritative timestamp, eventual consistency hoặc vector clocks; test phải ghi rõ giả định và dùng cùng contract với backend. `max(revision)` chỉ đúng nếu revision thực sự có thứ tự toàn phần theo aggregate tương ứng.

### 16.3. Cache và HTTP status

Các trường hợp đáng thử:

- `304 Not Modified` khi client gửi `If-None-Match` theo cache policy.
- `204 No Content`: không cố decode JSON body bắt buộc nếu API quy định không có body.
- Response `200` với body rỗng bất thường: parser phải báo contract error hoặc fallback có quy tắc.
- `206 Partial Content` hoặc Range requests nếu API upload/download hỗ trợ.
- ETag thay đổi giữa hai lần GET/PATCH.
- Phân trang trùng/cursor lỗi, tổng số item thay đổi trong khi tải.

Đừng áp `304` thành Empty state nếu cache đang có dữ liệu hợp lệ. Đừng coi JSON sai schema là “không có phiếu” và thay thế toàn bộ DB bằng danh sách rỗng.

## 17. Thiết kế bộ kiểm thử có thể chạy lặp lại

### 17.1. Vì sao test dựa vào đồng hồ thật thường flake?

Trong một unit test, cách sau khá yếu:

```text
start request A
sleep(500 ms)
assert spinner...
sleep(1500 ms)
assert result...
```

Trên CI bận hoặc máy khác, callback có thể chạy chậm hơn. Test tự đoán thời gian hoàn tất không phân biệt **lỗi trong code** với **scheduling của môi trường**.

Với các state thuần và retry logic:

- **Inject clock/scheduler** để kiểm soát thời gian.
- **Fake network có gate** để test chủ động giải phóng response.
- **Barrier/continuation** xác nhận request A/B thực sự đã bắt đầu.
- **Test dispatcher/virtual time** trên Kotlin; điều khiển `Task`/continuation/fake scheduler thích hợp trên Swift.
- Không dùng thời gian hệ thống như một khóa identity; dùng request ID, operation ID hoặc generation.

Với **HTTP timeout thật**, test cần sử dụng kết nối/mock server và một độ trễ thực tương ứng; tách nhóm integration này khỏi unit tests chạy nhanh. Không cố làm cho timer mạng của OkHttp/URLSession chạy theo coroutine virtual time nếu thư viện không dùng scheduler đó.

### 17.2. Một tên test nên nêu “given–when–then”

Ví dụ:

- `given_200_empty_when_load_then_empty_state`
- `given_422_field_error_when_submit_then_preserve_draft`
- `given_401_concurrent_when_refresh_then_single_refresh_attempt`
- `given_A_slow_B_fast_when_search_then_B_remains_visible`
- `given_post_committed_response_lost_when_retry_then_one_server_document`
- `given_500_during_refresh_when_cached_then_show_cache_with_warning`

Tên test không thay assertion. Nên assert cả **state**, **side effects** và **tương tác** tương ứng.

### 17.3. Đặt các test cases theo độ tin cậy

| Mức | Phần test | Thường nên dùng |
| --- | --- | --- |
| Unit | Retry policy, state reducer, validation, error mapping. | Fake, injected clock/gate, không cần mạng. |
| Client component | HTTP request builder, converter/decoder, interceptors, auth headers. | MockWebServer/URLProtocol, parser thật. |
| Contract | DTO/schema/status/error codes giữa mobile và backend. | OpenAPI/provider contract, fixtures do hai bên review. |
| Integration | Auth backend, DB, cache, idempotency, file upload. | Staging/test backend hoặc test containers server có kiểm soát. |
| Device E2E | OS permissions, foreground/background, mobile radio, network switch, TLS. | Thiết bị thật/emulator/simulator phù hợp, network shaping. |

Một tầng test không phải “cao cấp hơn” là thay thế được tầng kia. Unit test nhanh giúp bao phủ nhiều failure paths; contract test bắt API drift; device E2E kiểm sự tương tác với hệ điều hành và transport thật.

### 17.4. Kiểm soát test isolation

Trước mỗi test:

1. Seed DB/fake repository/fixture cụ thể.
2. Reset request logs, mock response queue, token/auth context và request generation.
3. Khởi tạo clock, scheduler, network state, account/scene owner.
4. Khởi tạo operation ID nếu test idempotency; lưu lại ID đó cho retry.
5. Khi kết thúc, đóng HTTP server/session, hủy tasks, giải phóng file tạm và reset protocol hooks.

Không chia sẻ một `MockWebServer` hoặc `StubURLProtocol.store` có mutable handler giữa các case chạy song song nếu chưa có isolation tường minh. Nếu test A tiêu thụ nhầm response của test B, kết quả có thể phụ thuộc thứ tự thực thi — đúng điều bộ test cần loại trừ.

## 18. Bảo mật và quyền riêng tư của mock API

### 18.1. Test không được vô tình tắt bảo mật sản phẩm

- URL `http://localhost` cho mock server chỉ nên xuất hiện trong cấu hình test/phát triển đã giới hạn; **không cho phép cleartext toàn ứng dụng trong Release** chỉ để test thuận tiện.
- Không tắt TLS certificate verification, hostname validation hoặc certificate pinning trong production để mock pass.
- Nếu có certificate pinning, cần chiến lược test client rõ (test-specific trust/certificate hoặc integration environment), không tự chấp nhận mọi certificate khi user sử dụng thật.
- Không ghi token, cookie, Authorization header nguyên văn, ảnh người dùng, số điện thoại hoặc payload nhạy cảm vào log/snapshot test.
- Mock API trả 200 cho thao tác không có quyền **không chứng minh** server có kiểm quyền; phải có backend auth tests.
- Test việc đổi account/tenant khi request đang chạy để phát hiện response cũ rò dữ liệu qua cache/scene.

### 18.2. Fixtures phải là dữ liệu giả, đủ đại diện

Sử dụng IDs, tên, số lượng và ảnh giả được tạo cho test. Nếu sao chép response thật để record/replay, phải lọc/redact thông tin cá nhân, token, cookie và dữ liệu bảo mật trước khi lưu, đồng thời tuân thủ chính sách dữ liệu.

Để kiểm thử text tiếng Việt, ngày giờ, ký tự Unicode, permission hoặc ảnh kích thước lớn, hãy tạo **dữ liệu tổng hợp** với đúng schema và kích thước. Không phải tải ảnh thật của nhân viên/khách hàng mới thử được upload/cancel.

### 18.3. Bảo vệ khỏi response quá lớn hoặc độc hại

Ngoài việc mock JSON sai, cần thử:

- Body cực lớn vượt giới hạn app kỳ vọng.
- Nhiều cấp JSON lồng nhau bất thường theo chính sách parser.
- Trùng ID/ký tự điều khiển trong string.
- File upload/download loại MIME không khớp content bytes.
- Header `Retry-After` bất thường hoặc server redirect tới URL không tin cậy.
- Metadata ảnh/document không hợp lệ, decode lỗi hoặc vượt memory budget.

Client nên giới hạn tài nguyên và xử lý lỗi rõ ràng, không để response không tin cậy tự động ghi vào file/cơ sở dữ liệu mà bỏ qua validation và quyền.

## 19. Ma trận kiểm thử mạng, API và vòng đời

| Mã | Tình huống | Tầng test phù hợp | Tiêu chí đạt |
| --- | --- | --- | --- |
| NET-01 | 200 và hai phiếu hợp lệ. | Fake + mock HTTP. | Hiển thị đúng id/revision, parser chuẩn. |
| NET-02 | 200 với `items=[]`. | Fake/HTTP. | Empty state đúng, không báo lỗi mạng. |
| NET-03 | 200 thiếu field bắt buộc. | HTTP/decoder. | Decode/contract error an toàn; không ghi dữ liệu giả. |
| NET-04 | 200 có enum status mới. | Contract/client. | Fallback hoặc lỗi theo policy; không crash. |
| NET-05 | 204 không có body. | HTTP client. | Không ép parse body khi contract cho phép. |
| NET-06 | 304 có cache. | HTTP/cache. | Giữ cache và xử lý ETag đúng. |
| NET-07 | 401 trên ba request cùng lúc. | Auth/client integration. | Refresh có kiểm soát; không refresh storm. |
| NET-08 | 403 do mất quyền kho. | API/client/backend. | Không retry vô hạn; dữ liệu local được xử lý theo policy. |
| NET-09 | 404 chi tiết phiếu bị xóa. | HTTP/UI. | Not found đúng; không hiển thị phiếu khác. |
| NET-10 | 409/412 xung đột revision. | Contract/integration. | Không ghi đè; hiện đối chiếu và giữ draft. |
| NET-11 | 422 fieldErrors. | Contract/UI. | Focus đúng field, giá trị nhập còn nguyên. |
| NET-12 | 429 với Retry-After. | Scheduler/HTTP. | Delay/retry policy đúng, không request storm. |
| NET-13 | 503 trả nhanh. | HTTP/UI. | Hiện lỗi dịch vụ, cho retry nếu phù hợp. |
| NET-14 | Response 200 chậm trước headers. | Mock server/device. | UI vẫn phản hồi, timeout tính đúng. |
| NET-15 | Body tải chậm từng chunk. | Mock server/device. | Progress/cancel đúng, không ngốn RAM vô hạn. |
| NET-16 | Ngắt socket giữa response. | Mock server. | Transport failure được map đúng; không coi body thiếu là success. |
| NET-17 | Request tìm kiếm A trả sau B. | Fake gate/UI. | B vẫn hiển thị; A không ghi đè. |
| NET-18 | Lỗi A đến sau thành công B. | Fake gate/UI. | Lỗi cũ không phủ lên B; loading đúng. |
| NET-19 | Đổi tài khoản khi đang tải. | Fake/context test. | Không rò data tài khoản trước. |
| NET-20 | Cursor phân trang lặp. | Fake/HTTP. | Dừng vòng lặp, báo/fallback phù hợp. |
| NET-21 | DB revision 8, API trả revision 7. | Repository integration. | Không ghi đè dữ liệu mới bởi bản cũ. |
| NET-22 | POST commit rồi response mất. | Stateful fake backend. | Retry cùng operation ID, đúng một phiếu. |
| NET-23 | CREATE rồi ATTACH cùng phiếu. | Sync/outbox test. | Dependency theo ACK, không gửi attachment sớm. |
| NET-24 | App offline rồi process chết. | DB/device. | Draft/outbox còn; status pending trung thực. |
| NET-25 | App vào nền khi upload ảnh. | OS/device. | Hành vi đúng chính sách WorkManager/background URLSession. |
| NET-26 | Cancel request khi rời màn hình. | UI/transport. | Không cập nhật view cũ; DB operation bền không mất. |
| NET-27 | Chuyển Wi-Fi sang cellular. | Device/network test. | Không crash, không báo sync giả; retry an toàn. |
| NET-28 | Camera permission bị thu hồi. | Native SDK/device. | Không gửi ảnh sai; thông báo lỗi và giữ phiếu phù hợp. |
| NET-29 | Font lớn + TalkBack/VoiceOver. | Accessibility UI test. | Lỗi, progress và retry có thể nhận biết/thao tác. |
| NET-30 | Build Release trên máy thật. | Release E2E. | URL/config/TLS/native/background đúng, không leak dữ liệu. |

### 19.1. Ưu tiên theo rủi ro

Nếu ngân sách kiểm thử hạn chế, ưu tiên:

1. **Không mất dữ liệu/không nhân đôi giao dịch:** timeout sau commit, offline outbox, idempotency.
2. **Không hiển thị dữ liệu sai hoặc sai quyền:** response cũ, account change, 401/403, revision.
3. **Không crash khi API lỗi:** JSON malformed, optional/null, enum mới, 5xx.
4. **Phản hồi UX dưới mạng yếu:** loading/cancel/retry/empty, accessibility.
5. **Hiệu năng và thiết bị thật:** body chậm, file lớn, switch network, nền OS, Release.

Đây là cách xếp ưu tiên theo tác hại thường gặp của ứng dụng dữ liệu offline, không phải mọi sản phẩm đều có cùng mức độ rủi ro. Ứng dụng y tế/tài chính hoặc quyền truy cập nhạy cảm có thể cần mức bảo đảm khác.

## 20. Tình huống xuyên suốt: kiểm kê trong mạng yếu

### 20.1. Bối cảnh và dữ kiện

Nhóm phát triển một ứng dụng kiểm kê có Android Compose và iOS SwiftUI, lấy dữ liệu qua API và chụp ảnh bằng SDK camera gốc. Một nhân viên làm việc tại kho `WH-01`.

- Ban đầu local database có phiếu `DOC-101`, `revision=8`, đang **LOCAL_PENDING**.
- Màn hình tìm kiếm gửi request A cho từ khóa `"DOC-1"`, sau đó B cho `"DOC-10"`.
- Theo mô phỏng, A mất **2.000 ms**, B mất **100 ms** (tính từ lúc từng request bắt đầu).
- API có thể trả `200` với dữ liệu revision 7, chậm hơn dữ liệu local revision 8.
- Người dùng tạo một phiếu mới với `operationId=OP-101`. Backend **commit thành công** nhưng client **không nhận được ACK** vì kết nối bị ngắt.
- App có thể offline, chuyển nền hoặc bị hệ điều hành chấm dứt tiến trình trước khi retry.
- Backend hỗ trợ idempotency key và expected revision; các quyền kho phải được server kiểm tra.

Các mốc thời gian và IDs là **dữ kiện giả định phục vụ học tập**, không phải tiêu chuẩn SLA hoặc cấu hình mặc định của ứng dụng thật.

### 20.2. Năm lỗi QA báo cáo

1. **Kết quả A đè B:** sau khoảng 2 giây, UI quay lại danh sách phiếu khớp `"DOC-1"` dù ô tìm kiếm hiện `"DOC-10"`.
2. **State local bị lùi:** response chứa revision 7 ghi đè record revision 8.
3. **Nhấn Gửi lại tạo hai phiếu:** request đầu đã commit nhưng timeout; lần sau app sinh operation ID khác.
4. **Chờ đồng bộ bị coi là đã hoàn tất:** app đánh dấu synced ngay khi request được enqueue chứ không chờ ACK.
5. **Mở lại app mất ảnh:** file và outbox chỉ nằm trong RAM của task đang upload, chưa được commit bền vững.

### 20.3. Phân tích nguyên nhân và cách kiểm tra

| Lỗi | Tầng sai | Test chứng minh cách sửa |
| --- | --- | --- |
| A ghi đè B | Presentation/request identity. | Fake trả B trước A; generation guard loại A, kể cả A không hủy được. |
| Revision 7 ghi đè 8 | Repository merge policy. | Seed DB rev 8; mock API rev 7; DB vẫn rev 8. |
| Tạo phiếu hai lần | Client retry + backend idempotency. | Commit OP-101 rồi drop ACK; retry OP-101 → server vẫn một phiếu. |
| Báo synced sai | Business state model. | Enqueue/HTTP sent không đổi pending; chỉ ACK đúng operation mới đổi. |
| Mất file khi process death | Storage/outbox ownership. | Local commit file+DB metadata/outbox, restart vẫn có dữ liệu. |

### 20.4. Kiến trúc kiểm thử đề xuất

```mermaid
flowchart TB
    A["Android/iOS UI"] --> B["Screen ViewModel / Presentation"]
    B --> C["Repository"]
    C --> D["Local DB + File + Outbox"]
    C --> E["HTTP Client + Auth"]
    E --> F["MockWebServer / URLProtocol"]
    E --> G["Staging Backend khi integration"]
    D --> H["Sync Worker / OS scheduler"]
    H --> E
    I["Fake Repository + Virtual Scheduler"] -. Unit UI .-> B
    J["Fixtures / Contract Tests"] -. Schema/status .-> E
    K["Device Network Conditioning"] -. E2E .-> G
```

**Phân chia test:**

- Test state A/B và loading bằng fake repository, không cần network thật.
- Test URL/header/decoder/422/503 bằng MockWebServer hoặc URLProtocol.
- Test backend idempotency/authorization trên server test/staging có transaction thật.
- Test offline/process death/native camera/background bằng repository integration và device E2E.

### 20.5. Phân biệt thành công của từng tầng

```text
Đã ghi vào Local DB/Outbox:
  "Đã lưu trên thiết bị · Chờ đồng bộ"

Đã gửi request HTTP:
  "Đang gửi / Đang đồng bộ"
  (không phải server accepted)

Timeout hoặc mất response:
  "Chưa xác minh được kết quả · Sẽ đối soát"
  (không khẳng định server thất bại)

Backend đã ACK operation/revision:
  "Đã đồng bộ"

Backend từ chối 422/409:
  "Cần sửa/đối chiếu"
  (giữ dữ liệu để người dùng xử lý)
```

Thông báo phải tương ứng với kết quả thực tế do source of truth xác nhận. Trong UI, hiển thị trạng thái bằng **text có thể đọc bởi VoiceOver/TalkBack**, không chỉ icon màu xanh hoặc thanh tiến trình.

### 20.6. Tiêu chí nghiệm thu

| ID | Yêu cầu | Bằng chứng |
| --- | --- | --- |
| API-01 | UI không bị kẹt khi response 2.000 ms. | UI test nhận touch/scroll trong lúc loading. |
| API-02 | Search B mới nhất thắng A. | Fake A/B đảo thứ tự, guard theo query/account. |
| API-03 | DB rev 8 không bị rev 7 ghi đè. | Repository test với revision rule cụ thể. |
| API-04 | 422 thể hiện lỗi quantity và giữ nhập liệu. | HTTP fixture + UI state assertion. |
| API-05 | 429 làm retry có điều kiện, không storm. | Fake clock kiểm retryAt/Retry-After. |
| API-06 | Không báo sync trước ACK. | Test outbox state khi HTTP vừa được enqueue. |
| API-07 | Timeout sau commit không tạo phiếu thứ hai. | Stateful mock backend + OP-101 cố định. |
| API-08 | Process death không mất file/phiếu. | DB/device restart và file assertions. |
| API-09 | Phân quyền vẫn được server kiểm tra. | Backend integration tests; UI 403. |
| API-10 | Mã lỗi lạ/JSON sai không crash. | Decoder/error fallback fixtures. |
| API-11 | Accessibility hoạt động dưới loading và lỗi. | TalkBack/VoiceOver và font lớn. |
| API-12 | Release kết nối đúng endpoint/TLS. | Kiểm thử bản phát hành trên thiết bị thật. |

## 21. Bài tập thực hành

**Đề bài:** xây dựng bộ kiểm thử cho màn hình “Phiếu giao nhận” có danh sách từ API, tạo phiếu và đồng bộ offline trên Android/iOS.

Hợp đồng giả định:

- `GET /v1/deliveries?cursor=...` trả `items[]` và `nextCursor`.
- `POST /v1/deliveries` nhận `Idempotency-Key`; server trả ID khi commit.
- `PATCH /v1/deliveries/{id}` yêu cầu `If-Match` theo revision.
- Trường bắt buộc: `id`, `status`, `revision`, còn `note` có thể null theo contract.
- Client có local database/outbox, có thể bị chấm dứt khi offline.

Bộ kịch bản cần có:

1. `200` với hai phiếu hợp lệ.
2. `200` với danh sách rỗng.
3. `200` nhưng thiếu `id`, `revision` là string, hoặc `status` chưa biết.
4. `401` và ba request cùng cần refresh token.
5. `403` khi quyền kho bị thu hồi.
6. `409`/`412` vì revision thay đổi.
7. `422` với fieldErrors theo ID trường.
8. `429` kèm `Retry-After: 5`.
9. `503`, body chậm, socket reset và timeout.
10. Search A chậm 2 giây/B nhanh 100 ms, B phải giữ nguyên trên UI.
11. POST đã commit rồi mất ACK, retry không tạo bản ghi trùng.
12. Lưu offline, process death, đồng bộ khi trở lại; dữ liệu local không mất.

### 21.1. Nhiệm vụ

1. Vẽ sơ đồ các tầng cần mock; giải thích test nào dùng fake repository, test nào cần MockWebServer/URLProtocol và test nào phải dùng backend/thiết bị thật.
2. Tạo ít nhất **sáu fixtures raw JSON**: thành công, rỗng, missing field, enum lạ, validation error và pagination cursor lặp.
3. Viết Kotlin test với MockWebServer để assert HTTP method, URL/path, status, `Accept` và idempotency key khi tạo phiếu.
4. Viết Swift test dùng `HTTPTransport` injected để kiểm decoder, rồi mở rộng bằng `URLProtocol` để kiểm URLSession request.
5. Tạo fake scheduler/clock và test `Retry-After`/backoff **không dùng sleep thật** cho unit tests.
6. Dùng hai deferred/continuations để trả B trước A, đảm bảo loading/error/result A không ghi đè B.
7. Thiết kế test backend `commit + drop ACK` và khẳng định đúng một kết quả khi retry cùng `operationId`.
8. Kiểm thử local DB/outbox/file khi offline và sau process restart; giải thích tại sao UI `Task`/`Job` không đủ làm nguồn sự thật.
9. Lập ma trận tối thiểu 15 case, gắn mỗi case với tầng test, precondition, action, expected state và cách cleanup.
10. Đề xuất những giới hạn của mock phải bù bằng test Release trên Android/iOS thật: TLS, DNS, network handover, permission/camera, background execution.

### 21.2. Gợi ý tự đối chiếu

- Fake repository giúp kiểm state/retry nhanh, nhưng **không** kiểm request HTTP/decoder thật.
- Mock HTTP cho status/body/headers/timeout/connection behavior, nhưng không chứng minh authorization/transaction của backend.
- Một `200` có schema sai không được xem thành danh sách rỗng chỉ để giao diện không lỗi.
- Lỗi `422`/`409`/`403` không nên retry như lỗi mất mạng; giữ draft và cho sửa/đối chiếu khi phù hợp.
- Mạng chậm gồm thời gian trước headers, body chậm, upload chậm và response bị ngắt — test cần chọn đúng loại.
- `Cancellation` không tự bảo đảm callback cũ sẽ không tới; luôn kiểm request/scene/account generation.
- Timeout sau `POST` có thể xảy ra **sau khi server đã commit**; retry với cùng operation ID, không tạo một ý định mới.
- Phiếu offline chỉ “đã lưu trên thiết bị” sau local commit; chỉ “đã đồng bộ” sau server ACK.
- Đối với 401 song song, cần tránh refresh token storm và kiểm tra account scope.
- Unit tests phải deterministic; network/OS E2E vẫn cần môi trường và thiết bị thật.

## 22. Checklist trước khi phát hành

- [ ] Hợp đồng API có method/path/header/status/schema/error code/revision rõ ràng và được version hóa.
- [ ] Fixtures không chứa thông tin nhạy cảm; có đủ success, empty, malformed, error và data boundary.
- [ ] Đã phân biệt fake/stub/mock/spy, HTTP mock và backend integration test.
- [ ] UI có loading, empty, content, failure và retry states phù hợp; không bị treo khi API chậm.
- [ ] Mock HTTP dùng **client/parser/interceptor thật của app** thay vì một implementation khác chỉ dành cho test.
- [ ] Test các 200/201/204/304 theo body/cache contract tương ứng.
- [ ] Decoder xử lý null, missing fields, unexpected enum/types và payload quá lớn mà không crash.
- [ ] Test 401, 403, 404, 409/412, 422, 429, 5xx theo đúng business/error mapping.
- [ ] Có chính sách auth refresh tránh nhiều request 401 tạo refresh storm.
- [ ] Retry phân biệt lỗi có thể thử lại và lỗi cần người dùng sửa; có backoff/jitter/giới hạn số lần.
- [ ] Thời gian timeout được cấu hình rõ cho connect/read/write/call/deadline theo client đang dùng.
- [ ] Có test header delay, body throttling, connection reset và timeout sau khi server có thể commit.
- [ ] Search/refresh có cancellation và generation guard, không nhận kết quả của query/scene/account cũ.
- [ ] Loading/error cleanup không bị response cũ ghi đè attempt mới.
- [ ] Pagination xử lý cursor lặp, trùng ID và kích thước danh sách lớn an toàn.
- [ ] Repository áp revision/merge theo domain contract, không vô tình ghi bản server cũ lên local mới.
- [ ] Operation có side effect dùng idempotency/reconciliation; không nhân đôi khi retry sau timeout.
- [ ] Local DB/file/outbox được commit trước khi app thông báo đã lưu trên thiết bị.
- [ ] Sync worker chỉ đánh dấu server accepted sau ACK đúng operation/revision; không phụ thuộc UI còn mở.
- [ ] Android WorkManager/iOS background APIs đã được kiểm thử riêng theo giới hạn OS.
- [ ] Không tắt TLS verification hoặc cho phép cleartext Release chỉ để mock server hoạt động.
- [ ] Mỗi test reset fixtures, response queues, clock, auth, protocol handlers và tài nguyên.
- [ ] Phần lớn unit tests dùng clock/gates điều khiển được, không phụ thuộc `Thread.sleep`/`Task.sleep` thời gian thật.
- [ ] Có test backend/staging để phát hiện schema drift, auth/permission và transaction khác mock.
- [ ] Trạng thái lỗi/progress/retry tiếp cận được bằng TalkBack/VoiceOver và không chỉ dựa vào màu.
- [ ] Đã thử Android/iOS Release trên thiết bị thật với mạng yếu, network switch, lifecycle, camera và file upload.

**Ghi nhớ:** **Mock API** giúp biến lỗi mạng khó tái hiện thành kịch bản có thể kiểm soát; **dữ liệu lỗi** kiểm sức chịu đựng của parser, domain và UI; **mạng chậm** kiểm cách ứng dụng quản lý thời gian chờ, tác vụ đến muộn và trạng thái nghiệp vụ. Trên Android/iOS, hãy kết hợp **fake repository + mock HTTP + contract/backend tests + device tests**. Quan trọng nhất, đừng để response lỗi/chậm làm người dùng **mất phiếu đã lưu, nhìn thấy dữ liệu sai tài khoản, hiểu nhầm pending là synced hoặc gửi trùng giao dịch khi retry**.





