# Upload, download và theo dõi tiến độ

## 1. Vì sao truyền tệp cần mô hình riêng?

Một API trả JSON thường kết thúc nhanh và UI chỉ cần Loading → Content/Error. Upload ảnh chứng từ, video lớn hoặc tải tài liệu offline lại khác: thiết bị có thể đổi mạng, app chuyển nền, quyền truy cập file hết hạn, ổ đĩa đầy hoặc server đã nhận đủ byte nhưng chưa kiểm tra và lưu dữ liệu. Nếu chỉ xây một progress bar, ứng dụng có thể báo “Đã gửi” quá sớm hoặc mất toàn bộ tiến độ khi bị kết thúc tiến trình.

Ví dụ app giao nhận **Delivery**: nhân viên A xem đơn **73**, chọn ảnh chứng từ **30 MiB**, lưu offline và bắt đầu upload với operation ID `op-73`. Backend chia file thành nhiều phần và sau cùng trả biên nhận `BB-73`. **Callback báo truyền hết byte không phải server ACK.** Backend vẫn có thể từ chối checksum, hết dung lượng hoặc chưa finalize.

Bài **“Upload, download và theo dõi tiến độ”** thuộc chương **API và kết nối mạng**, module **MOBILE_APPLICATION_DEVELOPMENT**. Chủ đề gắn với thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, lifecycle, quyền truy cập, offline storage, background task và quyết định chọn giải pháp đa nền tảng. Ví dụ dùng OkHttp/ContentResolver/Kotlin và URLSession/Swift. Các endpoint nghiệp vụ dưới đây là **giả định bài tập**, không tự động có trong mọi SDK/backend.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt byte đã đọc/gửi/nhận với byte server ACK, dữ liệu đã verify và kết quả nghiệp vụ.
2. Upload/download theo **stream**, xử lý kích thước unknown, hạn chế RAM và giữ file an toàn.
3. Thiết kế retry, cancel, pause/resume, checksum, idempotency và checkpoint không sai nghĩa.
4. Áp dụng API Android/iOS, lựa chọn công việc nền phù hợp với OS và nguồn tệp.
5. Thiết kế UI progress theo trạng thái, hỗ trợ accessibility và Reduced Motion.
6. Viết test cho HTTP Range/ETag, multipart session, mất mạng, process death và đổi tài khoản.

## 2. Trạng thái transfer không chỉ là phần trăm

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Preparing: Kiểm tra file và quyền
    Preparing --> Queued: Lưu manifest/đợi mạng
    Preparing --> Failed: File không hợp lệ
    Queued --> Transferring: Bắt đầu I/O
    Transferring --> Paused: Giao thức cho phép
    Paused --> Queued: Resume có xác minh
    Transferring --> RetryWaiting: Lỗi tạm
    RetryWaiting --> Queued: Hết backoff
    Transferring --> Verifying: Đã truyền đủ byte
    Verifying --> Finalizing: File/parts hợp lệ
    Finalizing --> Completed: Receipt/commit
    Finalizing --> Failed: Không thể hoàn tất
    Transferring --> Cancelled: User cancel
    Queued --> Cancelled: User cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

| Trạng thái | Ý nghĩa | Thông điệp UI |
| --- | --- | --- |
| Preparing | Kiểm tra file, kích thước, checksum, URI grant | “Đang chuẩn bị…” |
| Queued | Yêu cầu đã lưu; chờ network/scheduler | “Đang chờ kết nối” |
| Transferring | Client đang nhận/gửi body | Byte và % nếu xác định được |
| Paused | Có checkpoint thực sự cho resume | “Đã tạm dừng” |
| RetryWaiting | Lỗi tạm, đợi backoff | “Sẽ thử lại” |
| Verifying | Kiểm tra size, checksum, MIME | “Đang kiểm tra file…” |
| Finalizing | Chờ kết thúc session hoặc commit local | “Đang hoàn tất…” |
| Completed | Đã verify và nhận bằng chứng nghiệp vụ cần thiết | “Tải xong” hoặc “Đã gửi” |
| Failed | Không thể hoàn tất, có/không thể thử lại | Lý do và hành động phù hợp |
| Cancelled | Đã hủy theo yêu cầu user | Thông báo và policy dọn file |

**Không đặt nghiệp vụ trong callback kết thúc animation.** Một transfer có thể đạt 100% ở giai đoạn Transferring nhưng vẫn đang Verifying/Finalizing. Khi UI không chạy animation, trạng thái vẫn phải đúng.

## 3. Bốn thước đo progress và ví dụ 30 MiB

| Thước đo | Nó chứng minh gì? | Không chứng minh gì? |
| --- | --- | --- |
| `bytesRead` | Đã đọc byte từ nguồn vào client | Socket đã gửi/server đã nhận |
| `bytesTransferred` | Callback truyền hoặc ghi body đã báo số byte | Server persist/ACK |
| `bytesConfirmed` | Server đã xác nhận part hoặc checkpoint | Biên bản nghiệp vụ đã finalize |
| `bytesCommitted` | Download đã ghi và xác minh đến checkpoint local | File cuối đã được publish |
| `receiptId` | Backend xác nhận thao tác theo contract | Không thay thế quyền xem file ở client |

**Tình huống có số:** file 30 MiB = **31.457.280 byte**, chia 5 part × 6 MiB. Server đã xác nhận **part 1–2: 12 MiB**. Client đã gửi thêm part 3 (6 MiB) nhưng **chưa có ACK part 3**. Tổng byte client đã báo gửi: 18 MiB.

\[p_{\text{attempt}}=\frac{18}{30}=60\%,\qquad p_{\text{confirmed}}=\frac{12}{30}=40\%.\]

Khi client timeout, **60% attempt sent** có thể phải reset nếu part 3 cần gửi lại. **40% server-confirmed** là mốc có thể giữ nếu backend/session còn hợp lệ. Nếu không có giao thức query part ACK, client **không được tự suy ra** server đã lưu 12 MiB từ callback local.

### 3.1. Một hàm tính phần trăm an toàn

~~~kotlin
fun progressFraction(
    transferred: Long,
    total: Long?
): Float? {
    if (total == null || total <= 0L) return null
    val safe = transferred.coerceIn(0L, total)
    return (safe.toDouble() / total.toDouble()).toFloat()
}
~~~

- Total `null`, `-1` hoặc 0: không chia, hiển thị progress **không xác định**. File 0 byte vẫn cần protocol hoàn tất rồi mới Completed.
- Dùng `Long`/`Int64` vì file lớn có thể vượt giới hạn `Int`.
- Cùng đơn vị ở tử/mẫu. **1 MiB = 1.048.576 byte** và **1 MB = 1.000.000 byte**; không pha trộn.
- ProgressFraction trả giá trị `0..1` nhưng **không tự quyết định transfer Completed**.
- Đừng giấu việc % tụt khi attempt retry: tách confirmed progress và progress của attempt hiện tại.

## 4. Định nghĩa API contract và idempotency trước khi code

Một endpoint upload một lần **không tự hỗ trợ resumable** chỉ vì client gửi Range hoặc chia file. Backend phải cung cấp giao thức tương ứng. Ví dụ contract **giả định**:

~~~text
POST /upload-sessions
  body: { orderId, fileSizeBytes, sha256, mime }
  header: Idempotency-Key: op-73
  response: { uploadSessionId, partSizeBytes, expiresAt }

PUT /upload-sessions/{id}/parts/{partNo}
  body: exactly one part, checksum theo contract
  response: { partNo, partETag, confirmedBytes }

GET /upload-sessions/{id}
  response: { acknowledgedParts, state, expiresAt }

POST /upload-sessions/{id}/complete
  body: { orderedPartsWithETags }
  response: { processingId hoặc receiptId }
~~~

Giao thức thực có thể là **tus, multipart object-storage signed URLs** hoặc API riêng. Không trộn tùy tiện quy tắc các giao thức. Tài khoản, session và biên nhận nghiệp vụ là những thực thể khác nhau.

| Trường manifest | Ý nghĩa |
| --- | --- |
| `operationId` = `op-73` | Chống xử lý trùng nghiệp vụ |
| `uploadSessionId` = `upl-73-v1` | Phiên upload cụ thể trên server |
| `fileId` | File local không dựa vào đường dẫn user nhập |
| `fileSizeBytes` / `sha256` | Xác minh file nguồn không đổi khi retry |
| `partSizeBytes` | Xác định part offset/length |
| `acknowledgedPartNumbers` | Checkpoint server đã xác nhận |
| `partETags` | Dữ kiện finalize theo backend |
| `sessionExpiresAt` | Phát hiện session/signed URL hết hạn |
| `accountId` | Không gửi dữ liệu account A bằng token B |
| `state` | Phục hồi UI từ DB sau app restart |

Nếu server timeout sau khi nhận part, client nên **query part state** trước khi resend. Cùng operation ID có thể được gửi qua nhiều HTTP attempts theo chính sách, nhưng backend phải bảo đảm idempotency theo contract. TCP/HTTP không tự bảo đảm “đúng một lần” cho thao tác nghiệp vụ.

## 5. HTTP body và vì sao không luôn biết tổng số byte

`Content-Length` có thể thiếu khi response là stream/chunked, body bị nén, nguồn content URI không công bố size hoặc dữ liệu được tạo động. Trên Android, `ResponseBody.contentLength()` có thể trả `-1`; trên iOS, tổng dự kiến có thể là `NSURLSessionTransferSizeUnknown`. Không được đoán “95%” khi không biết mẫu số.

**Multipart overhead:** nếu file gốc 30 MiB nhưng request còn chứa boundary, metadata và part headers, tổng HTTP body có thể lớn hơn 30 MiB. Nếu callback đếm body bytes, tử số phải so với **body length**, không chia cho file gốc rồi ra >100%.

**Compression:** nếu HTTP response được giải nén trong thư viện, số byte decoded khác wire bytes; có thể không xác định được content length ở lớp decode. HTTP Range offset áp vào **representation** server cung cấp, không phải tùy ý vào số byte sau decompress.

### 5.1. Tốc độ và ETA là ước lượng

\[v\approx\frac{\Delta\text{bytes}}{\Delta t},\qquad
ETA\approx\frac{total-transferred}{v}.\]

Trên LTE/5G, tốc độ thay đổi do handover, radio, server throttling, packet loss. Chỉ hiển thị ETA **ước tính** khi có total và tốc độ đủ tin cậy; ẩn khi không có mẫu dữ liệu. UI progress nên được throttle/coalesce, ví dụ một lần mỗi **100–250 ms** là mốc tham khảo để thử UX, không phải chuẩn tuyệt đối. **Event Completed/Failed/Cancelled phải đi qua ngay**, không bị throttle làm mất.

## 6. Android: chọn file bằng ContentResolver thay vì File(uri.path)

Photo Picker và Storage Access Framework thường trả `content://` URI. Đây là đối tượng truy cập theo **quyền URI**, không phải đường dẫn file thật có thể dùng với `File(uri.path)`.

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.InputStream
import java.io.FileNotFoundException

fun openPickedMedia(
    resolver: ContentResolver,
    uri: Uri
): InputStream {
    return resolver.openInputStream(uri)
        ?: throw FileNotFoundException("Provider không trả stream")
}
~~~

- `openInputStream` có thể trả null nếu provider gặp lỗi, hoặc ném `FileNotFoundException`.
- URI có thể đến từ cloud provider: kích thước unknown, stream chậm hoặc không seek được.
- Quyền đọc có thể hết hạn khi app restart; phải kiểm tra loại picker/SAF grant. Android Photo Picker và `ACTION_OPEN_DOCUMENT` có những đường dùng `takePersistableUriPermission` khi grant hỗ trợ, **không áp dụng bừa cho mọi URI**.
- Với background upload dài, cân nhắc **stage** source vào file riêng trong app trước khi enqueue, verify hash và dọn file theo retention.
- Đừng xin quyền toàn bộ thư viện ảnh nếu Photo Picker đáp ứng yêu cầu.

### 6.1. Không load nguyên video vào RAM

~~~kotlin
// Anti-pattern với file lớn:
// val allBytes = resolver.openInputStream(uri)!!.readBytes()
// val body = allBytes.toRequestBody(...)
~~~

Một buffer 64 KiB có kích thước không phụ thuộc tổng số byte; stream là cách phù hợp để tránh OOM. Tuy nhiên, **stream không tự bảo đảm resumable**: provider có thể không hỗ trợ seek hoặc mở lại khi quyền hết hạn.

## 7. Android upload: OkHttp RequestBody và progress callback

### 7.1. Wrapper đếm byte gửi qua Sink

~~~kotlin
import okhttp3.MediaType
import okhttp3.RequestBody
import okio.Buffer
import okio.BufferedSink
import okio.ForwardingSink
import okio.buffer

class ProgressRequestBody(
    private val delegate: RequestBody,
    private val onProgress: (Long, Long?) -> Unit
) : RequestBody() {

    override fun contentType(): MediaType? =
        delegate.contentType()

    override fun contentLength(): Long =
        delegate.contentLength()

    override fun isOneShot(): Boolean =
        delegate.isOneShot()

    override fun writeTo(sink: BufferedSink) {
        val total = contentLength().takeIf { it >= 0L }
        var sent = 0L

        val counting = object : ForwardingSink(sink) {
            override fun write(source: Buffer, byteCount: Long) {
                super.write(source, byteCount)
                sent += byteCount
                onProgress(sent, total)
            }
        }
        val buffered = counting.buffer()
        delegate.writeTo(buffered)
        buffered.flush()
    }
}
~~~

**Quan trọng:**

- Callback phản ánh byte body qua sink theo attempt, **không phải server ACK**.
- `writeTo` có thể được gọi lại do retry/redirect/auth theo client; mỗi lần ghi cần logic attempt riêng, không cộng nhầm.
- Body one-shot hoặc URI không đọc lại được có thể khiến retry thất bại; wrapper phải chuyển tiếp cờ `isOneShot()` để HTTP client không mặc định phát lại một body không an toàn. Đoạn ví dụ dành cho request body thông thường, **không hỗ trợ thiết kế duplex streaming**; các body duplex cần adapter và quy tắc theo dõi riêng.
- `contentLength() == -1` thì hiển thị byte, không phần trăm.
- Callback I/O không được trực tiếp sửa Compose state trên thread không phù hợp; gửi event vào state owner và throttle.
- Mã minh họa không bao gồm auth, cancel, backend response/finalize; cần bổ sung trong production.

### 7.2. RequestBody đọc từ URI bằng stream

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import okhttp3.MediaType
import okhttp3.RequestBody
import okio.BufferedSink
import java.io.FileNotFoundException

class UriStreamRequestBody(
    private val resolver: ContentResolver,
    private val uri: Uri,
    private val type: MediaType?
) : RequestBody() {

    override fun contentType(): MediaType? = type
    override fun contentLength(): Long = -1L
    // Không cho HTTP client tự replay URI có thể hết quyền/đổi nội dung.
    // Retry chủ động sau khi kiểm tra lại source/session/idempotency.
    override fun isOneShot(): Boolean = true

    override fun writeTo(sink: BufferedSink) {
        val input = resolver.openInputStream(uri)
            ?: throw FileNotFoundException("Không mở được URI")

        input.use { stream ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val n = stream.read(buffer)
                if (n < 0) break
                if (n > 0) sink.write(buffer, 0, n)
            }
        }
    }
}
~~~

Có thể wrap `UriStreamRequestBody` trong `ProgressRequestBody`. Nếu provider công bố size qua metadata, kiểm tra nó tương thích dữ liệu thật; không coi size từ content URI là chắc chắn. Với part upload phải đọc **đúng offset và length** từ file có khả năng seek/stage, không gửi nguyên URI stream cho mọi part.

## 8. Android download theo stream, không dùng bytes() với file lớn

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.File

suspend fun downloadToTemp(
    client: OkHttpClient,
    request: Request,
    temp: File,
    onProgress: (Long, Long?) -> Unit
): Long = withContext(Dispatchers.IO) {
    client.newCall(request).execute().use { response ->
        check(response.isSuccessful) {
            "HTTP không thành công: " + response.code
        }

        val body = checkNotNull(response.body)
        val total = body.contentLength().takeIf { it >= 0L }
        var written = 0L

        body.byteStream().use { input ->
            temp.outputStream().buffered().use { output ->
                val buffer = ByteArray(64 * 1024)
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    if (count == 0) continue
                    output.write(buffer, 0, count)
                    written += count
                    onProgress(written, total)
                }
            }
        }
        written
    }
}
~~~

**Giới hạn:** đây là download mới ghi đè temp, **không phải code resume**. Phải tạo đường dẫn temp do app quản lý, kiểm tra dung lượng, giới hạn byte, MIME/checksum, cancel I/O và cleanup file lỗi; sau verify mới publish vào vị trí chính thức. `withContext(Dispatchers.IO)` không tự biến blocking socket thành cancellation-aware — cần cancel HTTP `Call` và đóng resource. Không lấy raw filename từ URL/`Content-Disposition` ghép vào đường dẫn, tránh path traversal.

Nếu lưu ra `MediaStore`/Downloads/SAF, dùng API scoped-storage phù hợp, không tùy ý mở file public path.

## 9. Download resume: Range, Content-Range, If-Range và ETag

Tình huống: tài liệu dài **80 MiB**, app đã lưu/kiểm tra **20 MiB = 20.971.520 byte**, server hỗ trợ HTTP byte range và có **strong ETag** `"manual-v7"`.

~~~http
GET /manuals/delivery-v7.pdf HTTP/1.1
Host: files.example.com
Range: bytes=20971520-
If-Range: "manual-v7"
~~~

Nếu thành công, server có thể trả:

~~~http
HTTP/1.1 206 Partial Content
ETag: "manual-v7"
Content-Range: bytes 20971520-83886079/83886080
Content-Length: 62914560
~~~

**Không append trước khi verify:**

1. HTTP **206**, và `Content-Range` start đúng offset 20971520.
2. Total resource và ETag/version khớp manifest.
3. File temp local thực sự dài 20 MiB và cùng representation/server version.
4. `200 OK` (server bỏ qua Range hoặc file đổi) → **restart/truncate** theo policy, không append.
5. `416 Range Not Satisfiable` → đối chiếu file đã đủ chưa, ETag/size rồi restart/commit khi có bằng chứng.
6. Dải byte phải áp lên representation thống nhất; đừng nối byte đã giải nén với offset của representation nén.
7. Khi đã đủ toàn bộ, verify checksum/kích thước rồi commit/publish.

**Tại sao strong ETag quan trọng?** Nếu 20 MiB đầu thuộc bản v7 còn 60 MiB sau thuộc v8, ghép file sẽ hỏng. `If-Range` giúp server chỉ trả đoạn tiếp khi validator khớp; nếu server không hỗ trợ hoặc validator không đáng tin, tải lại toàn bộ là fallback an toàn.

Trên iOS, `URLSessionDownloadTask` có thể cung cấp **resume data** trong điều kiện phù hợp nhưng dữ liệu này không bảo đảm dùng được sau mọi kiểu lỗi/OS/redirect. Vẫn cần fallback tải lại và verify.

## 10. Upload nhiều phần: checkpoint là ACK, không phải byte ghi qua socket

~~~mermaid
sequenceDiagram
    participant UI as UI
    participant Repo as Repository
    participant Client as HTTP
    participant Server
    UI->>Repo: Lưu proof-73 và op-73
    Repo->>Server: Tạo upload session
    Server-->>Repo: upl-73-v1, part size 6 MiB
    Client->>Server: PUT part 1
    Server-->>Repo: ACK part 1
    Client->>Server: PUT part 2
    Server-->>Repo: ACK part 2
    Client->>Server: PUT part 3
    Note over Client,Server: Client báo sent xong; ACK chưa đến
    Repo->>Server: Query part state
    Server-->>Repo: Parts 1,2 confirmed
    Client->>Server: Retry part 3 (cùng session/opId)
    Server-->>Repo: ACK part 3
    Repo->>Server: Complete parts 1..5
    Server-->>Repo: Final receipt BB-73
    Repo-->>UI: Completed, có BB-73
~~~

Upload có thể chia thành 5 × 6 MiB nếu backend hỗ trợ. Một endpoint POST thông thường **không thể resume một cách tự động**. Sau timeout, hỏi server part nào ACK, đối chiếu checksum/`partETag` và session expiry. Nếu upload session hết hạn, có thể cần phiên mới, nhưng `operationId` nghiệp vụ vẫn phải được xử lý idempotently theo contract.

**Persist manifest** gồm operationId, uploadSessionId, file ID/hash/size, partSize, acknowledged part list/ETags, expiry và account ID. Sau process death kiểm tra lại file nguồn/URI grant, phiên và quyền; đừng tin manifest lưu được nghĩa là server vẫn công nhận.

## 11. Retry, cancel, pause, resume: bốn hợp đồng khác nhau

| Hành vi | Ý nghĩa thật |
| --- | --- |
| Retry | Gửi/nhận lại khi lỗi tạm, có backoff/jitter và giới hạn |
| Cancel | User không muốn tiếp tục; hủy HTTP call, cleanup theo policy |
| Pause | Dừng có checkpoint **được backend/local protocol hỗ trợ** |
| Resume | Đối chiếu session/ETag/offset/part ACK rồi tiếp tục |
| Restart | Tải lại toàn bộ, reset tệp temp và attempt progress có giải thích |

**Không hiển thị nút “Tạm dừng” nếu backend không hỗ trợ tiếp tục.** Nút Cancel/Retry phải được gọi đúng tên. Cancel ở 99% **không chứng minh server chưa nhận** — có thể đã ACK nhưng response mất, cần reconcile theo operation ID.

### 11.1. Phân loại lỗi thực hành

| Lỗi | Hành vi |
| --- | --- |
| Timeout/DNS/offline | Retry có giới hạn và backoff, chờ mạng phù hợp |
| 400/422 | Sửa input, không lặp vô hạn |
| 401 | Refresh token có kiểm soát, rồi retry nếu được phép |
| 403 | Không có quyền, dừng, không đổi sang token account khác |
| 404 | Resource/session mất; xin phiên hợp lệ hoặc báo không tồn tại |
| 408/429 | Có thể retry; tôn trọng `Retry-After` |
| 409 | Query state/conflict, không ghi đè mù |
| 413 | File quá lớn; báo giới hạn và hướng xử lý |
| 416 | Reconcile offset/ETag, không append |
| 5xx | Retry có jitter, ngân sách retry và telemetry |
| Checksum mismatch | Không commit; retry phần/file theo protocol |
| Disk full/URI grant revoked | Failed với khả năng dọn dung lượng/chọn lại |
| User cancel | Cancelled; không giả success |

HTTP status là chỉ báo tầng transport/API; backend có thể định nghĩa contract chi tiết hơn. **Không đánh đồng WorkManager enqueue hoặc HTTP 2xx cho một part với business receipt.**

## 12. Offline outbox, quyền và tính bền vững

Khi user lưu chứng từ, transaction DB có thể lưu metadata và outbox trong **cùng database**, nhưng không tự bao phủ file ảnh nằm ngoài DB. Nếu có file, dùng staged write/validate/commit reference và cleanup khi lỗi.

**Quy trình đáng tin**:

1. Chụp/chọn file, lưu bản chứng từ trong app-private storage hoặc giữ URI grant hợp lệ.
2. Tạo operation ID ổn định `op-73` và commit bản ghi/outbox liên quan đến **account A**.
3. Enqueue transfer theo API nền thích hợp, không phụ thuộc ViewModel còn sống.
4. Đọc manifest; kiểm tra file, size/hash, account, session và quyền hiện hành.
5. Upload/download với checkpoint đáng tin, retry bằng **cùng operation ID**.
6. Chỉ chuyển sang Confirmed khi server trả **receipt `BB-73`** được đối chiếu/lưu.
7. Nếu A logout và B login, worker không thể dùng token B để upload file của A; dừng/hoãn và reauthorize theo nghiệp vụ.

Phân biệt **Đã lưu trên thiết bị** với **Đã lên lịch transfer** và **Server đã xác nhận**. UI khôi phục từ repository/DB, không từ `rememberSaveable`, `@State`, progress frame hay một coroutine đã bị hủy.

## 13. Android: WorkManager, UIDT và giới hạn chạy nền

Một upload ngắn khi màn hình đang mở có thể chạy theo scope của nghiệp vụ/UI phù hợp. Tuy nhiên, nếu người dùng rời màn hình hoặc app bị kill, một coroutine trong `viewModelScope` **không phải cơ chế lưu công việc bền vững**. Android cung cấp nhiều cách chạy transfer và **không có một lựa chọn đúng cho mọi use case**.

| Nhu cầu | Công cụ cân nhắc | Điều cần nhớ |
| --- | --- | --- |
| Đồng bộ outbox sau khi có mạng, có thể hoãn | **WorkManager** | Constraints, quota, retry, OS có thể dừng/chạy lại |
| Transfer ngắn cần tiếp tục sau đóng màn | WorkManager / mechanism phù hợp | Không bảo đảm chạy ngay |
| Tải video dài do user bấm và cần thông báo tiến độ | **User-Initiated Data Transfer (UIDT)** trên Android 14/API 34+ nếu đáp ứng điều kiện | JobScheduler, notification, điều kiện khởi tạo và quyền |
| Transfer foreground thật sự cần duy trì | Foreground service hợp lệ hoặc UIDT | Giới hạn loại service, launch, runtime, OS |
| Download thông dụng được OS quản lý | DownloadManager khi phù hợp | Không tự giải quyết checksum custom hay quyền business |
| Transfer có session/chunk riêng | Repository + HTTP client + scheduler thích hợp | Server ACK và checkpoint do app quản lý |

Tài liệu Android mô tả **UIDT** cho transfer có thời lượng lớn do **người dùng khởi xướng** từ **API 34**, với yêu cầu về khai báo job, thông báo và điều kiện schedule. Không dùng UIDT để che mọi đồng bộ định kỳ không có user action. **Android 16** có thay đổi về job quota ảnh hưởng long-running WorkManager workers dù chúng sử dụng foreground service; không hứa “foreground worker luôn chạy vô hạn”.

### 13.1. WorkInfo progress không phải part ACK

`CoroutineWorker.setProgress`/`WorkInfo.progress` có thể cung cấp giá trị quan sát cho UI; nhưng tiến độ này không nhất thiết bền vững hoặc có ngữ nghĩa bằng **manifest server-confirmed** trong DB.

- **Chỉ checkpoint khi có mốc đáng tin**, như part ACK, không ghi DB cho mỗi 4 KiB.
- Khi worker bị stop, đóng HTTP call/file stream; retry theo WorkManager và hợp đồng backend.
- Nếu user nhấn Cancel, chọn chính sách dọn session/temp/manifest rõ, **không xóa chứng từ offline** chỉ vì upload bị hủy.
- WorkRequest có thể được chạy lại; đảm bảo idempotency theo `operationId`.
- Với transfer do user cần quan sát, notification và action phải tuân yêu cầu quyền/foreground service của OS.
- Nếu target API mới thay đổi hạn chế, kiểm tra tài liệu từng version và thử thiết bị, không giả định hành vi của emulator cũ.

### 13.2. Khi app mở lại

UI đọc `operationId, confirmedParts, totalBytes, state` từ repository. Nếu part 1–2 của file 30 MiB đã ACK, progress bền vững là **40%**, dù lần HTTP attempt mới cho part 3 lại bắt đầu từ 0%. Có thể hiển thị “**Tiếp tục gửi phần 3/5**”. Không âm thầm chuyển label đã lưu thành “Tải lại từ 0” nếu dữ liệu server vẫn còn.

## 14. iOS: URLSessionTaskDelegate và upload progress

Với iOS, `URLSessionTaskDelegate` có callback `urlSession(_:task:didSendBodyData:totalBytesSent:totalBytesExpectedToSend:)`. Nó thông báo tiến độ gửi body của task, **không** xác nhận server đã lưu.

~~~swift
import Foundation

final class TransferObserver: NSObject, URLSessionDownloadDelegate {

    // Callback tới tầng state owner; không tự sửa SwiftUI @State
    // từ delegate queue. Production phải đồng bộ hóa closures,
    // task mapping và actor isolation theo Swift/toolchain.
    var uploadProgress: ((Int, Int64, Int64?) -> Void)?
    var downloadProgress: ((Int, Int64, Int64?) -> Void)?

    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didSendBodyData bytesSent: Int64,
        totalBytesSent: Int64,
        totalBytesExpectedToSend: Int64
    ) {
        let total = totalBytesExpectedToSend >= 0
            ? totalBytesExpectedToSend : nil

        uploadProgress?(
            task.taskIdentifier,
            totalBytesSent,
            total
        )
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didWriteData bytesWritten: Int64,
        totalBytesWritten: Int64,
        totalBytesExpectedToWrite: Int64
    ) {
        let total = totalBytesExpectedToWrite >= 0
            ? totalBytesExpectedToWrite : nil

        downloadProgress?(
            downloadTask.taskIdentifier,
            totalBytesWritten,
            total
        )
    }

    func urlSession(
        _ session: URLSession,
        downloadTask: URLSessionDownloadTask,
        didFinishDownloadingTo location: URL
    ) {
        // Phải mở/di chuyển tệp tạm trước khi callback trả về.
        // Xem ví dụ staging ở mục 15.
    }
}
~~~

`totalBytesExpectedToSend` và `totalBytesExpectedToWrite` có thể **unknown** (giá trị âm). Không thể chia để lấy % khi tổng không biết. `bytesSent` và `bytesWritten` là lượng của callback gần nhất; `totalBytesSent` và `totalBytesWritten` đã tích lũy theo task. **Đừng cộng `totalBytesSent` qua từng callback**, sẽ đếm lặp.

**Task ID không phải operation ID.** `task.taskIdentifier` giúp tìm task trong session, còn `op-73` là ID nghiệp vụ do app/backend quản lý. Cần mapping bền vững giữa session/task và record để xử lý sự kiện sau app relaunch; không dựa vào closure/`@State` cũ còn sống.

### 14.1. Upload từ file

~~~swift
import Foundation

func makeUploadTask(
    session: URLSession,
    request: URLRequest,
    localFileURL: URL
) -> URLSessionUploadTask {
    session.uploadTask(
        with: request,
        fromFile: localFileURL
    )
}
~~~

Caller cần `resume()`, theo dõi auth/status/body, xử lý retry và receipt. Đây không phải ví dụ hoàn chỉnh một upload. Với background URLSession, upload từ **file** đặc biệt quan trọng: Apple mô tả chỉ file-based upload được hỗ trợ để tiếp tục đáng tin khi app rời process; upload từ data/stream có thể fail.

## 15. iOS: download vào tệp tạm và chuyển ngay sang staging

`URLSessionDownloadTask` có delegate `urlSession(_:downloadTask:didWriteData:totalBytesWritten:totalBytesExpectedToWrite:)`. Khi hoàn thành download, `didFinishDownloadingTo location` cung cấp **file tạm của hệ thống**. Tài liệu Apple yêu cầu mở file hoặc chuyển đến nơi lưu bền vững **trước khi delegate method trả về**.

Ví dụ hàm chuyển temp sang app-owned staging:

~~~swift
import Foundation

func stageDownloadedFile(from temporaryURL: URL) throws -> URL {
    let fm = FileManager.default
    let folder = fm.urls(
        for: .applicationSupportDirectory,
        in: .userDomainMask
    )[0].appendingPathComponent(
        "IncomingTransfers",
        isDirectory: true
    )

    try fm.createDirectory(
        at: folder,
        withIntermediateDirectories: true
    )

    // App tự sinh tên, không tin filename từ server.
    let destination = folder.appendingPathComponent(
        UUID().uuidString + ".part"
    )
    try fm.moveItem(at: temporaryURL, to: destination)
    return destination
}
~~~

Trong `didFinishDownloadingTo`, gọi `stageDownloadedFile(from:location)` bằng `do/catch`, ghi nhận staging URL và lỗi theo operation ID trước khi callback trả về. Sau đó ở luồng xử lý phù hợp:

1. Kiểm tra `downloadTask.response as? HTTPURLResponse` có status đúng (ví dụ 200 hoặc 206 theo contract).
2. Đối chiếu byte length, hash/checksum, MIME/nội dung, quyền hiện hành.
3. Chuyển staging → final theo policy filesystem/storage an toàn.
4. Chỉ sau commit/verify thành công mới chuyển UI sang Completed.

**Đừng cho rằng download delegate báo kết thúc không lỗi nghĩa là HTTP 2xx**: lỗi HTTP 404 có thể là một body HTML được download thành file tạm. URLSession task completion error có thể chỉ phản ánh lỗi transport; server status vẫn phải được kiểm tra.

### 15.1. URLSession resume data

iOS có `cancel(byProducingResumeData:)` và khởi tạo download task từ resume data trong những điều kiện phù hợp. Resume data có thể không hợp lệ khi server/resource đổi, redirect hoặc OS thay đổi; luôn có fallback restart và verify. Không tùy tiện chỉnh nội dung blob resume data rồi coi là chuẩn công khai có thể đọc/sửa.

## 16. iOS: background URLSession và giới hạn hệ điều hành

Background `URLSession` cho phép hệ thống quản lý transfer ngoài tiến trình app trong điều kiện được hỗ trợ. Một cấu hình giản lược:

~~~swift
import Foundation

func makeBackgroundTransferSession(
    delegate: URLSessionDelegate
) -> URLSession {
    let config = URLSessionConfiguration.background(
        withIdentifier: "com.example.delivery.transfer"
    )
    config.sessionSendsLaunchEvents = true

    return URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
}
~~~

**Lưu ý triển khai:**

- Dùng session identifier **ổn định và duy nhất** cho hệ thống quản lý transfer; không tạo trùng session tùy tiện.
- Background session **cần delegate** cho kết quả/progress và xử lý event lúc app được OS relaunch; phải tái tạo session với **cùng identifier**.
- Background transfer thực hiện ở process riêng của hệ thống, **không đảm bảo chạy ngay** vì có chính sách mạng/năng lượng và rate limiting.
- Background upload từ `Data` hoặc InputStream không được xem là bền vững sau app process exit; dùng `fromFile` khi phù hợp.
- Một số redirect/callback có hành vi khác foreground; không giả định callback redirect sẽ luôn được hỏi.
- Khi app nhận `application(_:handleEventsForBackgroundURLSession:completionHandler:)`, quản lý completion handler và gọi khi session đã giao sự kiện theo lifecycle documented; không gọi sớm trước khi kết quả được xử lý.
- Không hứa iOS sẽ **tự relaunch app sau khi người dùng chủ động force-quit**. Kiểm thử riêng OS termination, force-quit và app foreground.
- Nếu nguồn file được chọn qua Files/document picker, đảm bảo security-scoped access/copy vào sandbox theo chính sách trước khi schedule background.

`BGTaskScheduler` có thể dùng cho xử lý/cleanup/đặt lịch tương ứng, nhưng **không là bản sao** của progress delegate hay bảo đảm transfer chạy tại một giờ chính xác. Không trộn “BGTask đã schedule” với “URLSession server đã xác nhận”.

## 17. Tổng hợp progress nhiều tệp: trọng số theo byte

Nếu file A dài **10 MiB** đã nhận đủ, file B dài **30 MiB** chưa nhận byte nào, trung bình phần trăm đơn giản là (100 + 0)/2 = **50%**. Nhưng tính theo tổng byte:

\[p_{\text{tổng}}=
\frac{10+0}{10+30}\times100=25\%.\]

**Đúng là 25% bytes**, không phải 50% chỉ vì một trong hai file hoàn tất.

| Nhu cầu | Cách biểu diễn |
| --- | --- |
| Mọi file có size đáng tin | Tổng transferred bytes / tổng expected bytes |
| Một file unknown size | Có thể hiện riêng từng file và “1/3 tệp”, không gọi đó là % tổng byte |
| Upload multipart | Theo tổng part ACK bytes, hoặc gửi attempt bytes có nhãn tách biệt |
| Một file đang Finalizing | Báo “Đang xác nhận” dù progress bytes có thể đã 100% |
| Một file failed nhưng còn ba file khác | Nêu số file hoàn tất/thất bại, không che lỗi bằng % tổng |
| Retry một file từ đầu | Nêu attempt progress và confirmed progress nếu có, tránh % tự tụt khó hiểu |

Progress tổng hợp của **một batch** cũng không chứng minh từng file hợp lệ. Kiểm tra hash, server receipt và quyền sử dụng từng file trước khi cho thao tác “Mở tất cả”.

## 18. UI tiến độ: thông tin có thể tin cậy và truy cập được

Một thanh progress cần câu trả lời: **đang xử lý tệp nào, ở giai đoạn nào, phần trăm nghĩa là gì, bao giờ có thể thao tác tiếp và có thể làm gì nếu lỗi?**

- Tên file hiển thị đã được sanitize, loại file và kích thước được phép công bố.
- Thông báo **Đang chuẩn bị / Chờ mạng / Đang gửi / Đang xác minh / Đang hoàn tất** khác nhau.
- Chỉ hiển thị % khi mẫu số xác định và cùng tầng đo. Unknown size → progress indeterminate + byte đã gửi/nhận.
- Nút **Hủy / Thử lại / Tiếp tục** chỉ khi client và protocol hỗ trợ ý nghĩa tương ứng.
- Sau local commit offline có thể ghi “Đã lưu trên thiết bị”; chưa server ACK thì không ghi “Đã gửi”.
- Tốc độ, ETA được ghi **ước tính** và bỏ qua khi số liệu không đáng tin.
- Với TalkBack/VoiceOver, có label, accessible progress value, error/retry rõ, không announce mỗi 4 KiB.
- Theo Reduced Motion, tắt shimmer hoặc animation trang trí **không được xóa trạng thái**, khóa Back hoặc hủy transfer.

### 18.1. UI state minh họa bằng Kotlin

~~~kotlin
sealed interface UploadUiState {
    data object Preparing : UploadUiState
    data object WaitingForNetwork : UploadUiState

    data class Transferring(
        val sentBytes: Long,
        val totalBytes: Long?,
        val serverConfirmedBytes: Long
    ) : UploadUiState

    data class Verifying(val reason: String) : UploadUiState
    data object Finalizing : UploadUiState
    data class Completed(val receiptId: String) : UploadUiState
    data class Failed(
        val retryable: Boolean,
        val message: String
    ) : UploadUiState
    data object Cancelled : UploadUiState
}
~~~

`serverConfirmedBytes` lấy từ repository/backend chứ không tự tăng từ socket callback. Với download dùng kiểu `Receiving(received, expected, savedCheckpoint)` riêng để tránh gọi download là Sending. Backend đang xử lý sau khi byte đủ phải là Verifying/Finalizing, không tự tạo receipt giả.

### 18.2. Jetpack Compose: determinate và indeterminate

~~~kotlin
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun TransferProgress(sent: Long, total: Long?) {
    val fraction = progressFraction(sent, total)

    if (fraction == null) {
        LinearProgressIndicator()
        Text("Đang truyền dữ liệu; chưa biết tổng dung lượng")
    } else {
        LinearProgressIndicator(progress = { fraction })
        Text("Đang truyền: " + (fraction * 100).toInt() + "%")
    }
}
~~~

Đây là ví dụ Material3 theo những phiên bản có overload `progress = { ... }`; kiểm tra BOM/API của dự án. Callback I/O phải đi qua state owner/dispatcher phù hợp và throttle để tránh recomposition quá thường xuyên. Tương tự, SwiftUI dùng `ProgressView(value:total:)` khi size xác định, hoặc `ProgressView("Đang tải…")` khi size chưa biết. Accessibility label của **Completed** phải có nghĩa kết quả đã thực sự confirmed.

## 19. Lưu tệp, quyền và an toàn dữ liệu

### 19.1. Nguồn

- Android `ContentResolver`, Photo Picker/SAF grants: giữ quyền đến lúc I/O thật, hoặc stage vào app-private storage để background worker đọc ổn định.
- iOS Document Picker/Files: xử lý security-scoped resource và file URL theo API, cân nhắc copy nguồn vào app sandbox cho background upload.
- Dữ liệu có thể bị user sửa trong lúc đang truyền; cần snapshot/version/hash để phát hiện.
- Không giữ ảnh/video lớn trong ViewModel/`rememberSaveable`/`@SceneStorage` hoặc serialize vào Worker input.

### 19.2. Đích và integrity

- Tải về **staging** trước, giới hạn kích thước/byte, verify checksum/hash khi có contract.
- Kiểm tra MIME, file signature/nội dung khi cần; không tin mỗi extension hoặc Content-Type.
- Chỉ publish file vào vị trí người dùng thấy sau verify/commit, đảm bảo không ghi đè ngoài ý định.
- Dùng tên file tự tạo, không lấy raw path từ URL/`Content-Disposition`; chống path traversal.
- Kiểm tra disk full, quota, file lỗi/truncated; cleanup file mồ côi có retention.
- Với dữ liệu nhạy cảm, dùng app-private storage, access protection/encryption phù hợp và cấu hình backup.
- Hủy upload **khác** với xóa chứng từ gốc đã lưu offline. Phải tách hai event.

### 19.3. Account và token

Manifest/outbox phải gắn với account A; nếu B login cùng máy, **không được dùng token B upload biên bản A**. Signed URL có query/token nhạy cảm có thể hết hạn: khi retry cần làm mới qua kênh được phép, **không log URL đầy đủ**, không tự lặp URL cũ vô hạn. Backend vẫn phải xác minh quyền đối với đối tượng, không chỉ vì client biết một URL.

## 20. Bảo mật và hiệu năng trong truyền file

| Rủi ro | Phòng vệ |
| --- | --- |
| HTTP không TLS hoặc bỏ kiểm tra cert | HTTPS/TLS đúng, không vô hiệu hóa xác minh |
| URL/path không tin cậy | Host allowlist, kiểm soát redirect và credential |
| File name chứa `../` | Sinh path app-owned từ ID đã validate |
| Content-Type giả | Kiểm tra nội dung/checksum/signature khi cần |
| Payload rất lớn hoặc zip bomb | Giới hạn byte, số file và dung lượng giải nén |
| Signed URL lộ trong log | Allowlist telemetry, redact query/header |
| File lưu ở thư mục public không phù hợp | App-private / scoped storage và quyền tối thiểu |
| Request retry không idempotent | Operation ID và server-side reconciliation |
| Nhiều transfer đồng thời | Giới hạn concurrency, backpressure/buffer |
| Progress DB update quá dày | Throttle UI; checkpoint part ACK |
| Mạng di động/roaming tốn phí | Chính sách metered, hỏi user khi cần |
| OS saver/thermal/battery | Tôn trọng scheduler, dừng tác vụ không thiết yếu |

**Buffer 32–128 KiB** có thể là khoảng thử nghiệm thực dụng, không phải “mức tối ưu cho mọi thiết bị”. Đo bộ nhớ, CPU, pin, tốc độ và ảnh hưởng scroll/camera trên thiết bị Android/iOS mục tiêu. Tốc độ mạng thay đổi; ETA cần làm trơn và có thể không hiển thị.

**Không dùng signed URL/Authorization header làm label progress, notification hoặc analytics event.** Tránh lưu byte/file nhạy cảm vào crash report. Với upload chứng từ của account A, mọi bước dùng quyền của A, kể cả khi worker chạy sau app restart.

## 21. Chiến lược kiểm thử theo tầng

| Tầng | Điều cần kiểm chứng | Cách thử |
| --- | --- | --- |
| **Unit: progress math** | total null/0, Long lớn, clamp, weighted batch | JUnit/XCTest với hàm thuần |
| **State machine** | Không Completed trước finalize/ACK; cancel/retry đúng | Reducer/use case fake |
| **HTTP integration** | Streaming, Content-Length unknown, Range, 206/200/416, ETag, retry | MockWebServer/local server có kiểm soát |
| **Repository/filesystem** | Temp, checksum, manifest, disk full, crash giữa commit | DB + file fault injection |
| **Background scheduler** | Constraints, unique jobs, retry, notification | WorkManager work-testing/UIDT harness/URLSession integration |
| **Device/OS** | URI grant, process death, app nền, Wi-Fi/cellular, screen lock | Thiết bị thật, log/telemetry an toàn |
| **Security** | Redirect auth, signed URL, account switch, path traversal | Fakes + integration + review |
| **Accessibility/performance** | Reduced Motion, VoiceOver/TalkBack, buffer/jank | UI test và profiler |

### 21.1. Unit test tính phần trăm và trọng số

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TransferProgressTest {
    @Test
    fun fractionNeedsKnownTotal() {
        assertEquals(
            0.6f,
            progressFraction(18, 30)!!,
            0.0001f
        )
        assertNull(progressFraction(10, null))
        assertNull(progressFraction(0, 0))
    }

    @Test
    fun clampsAndAvoidsIntOverflow() {
        assertEquals(
            1f,
            progressFraction(Long.MAX_VALUE, 100)!!,
            0.0001f
        )
        assertEquals(
            0f,
            progressFraction(-4, 100)!!,
            0.0001f
        )
    }

    @Test
    fun weightsByTotalBytes() {
        val tenMiB = 10L * 1024 * 1024
        val fortyMiB = 40L * 1024 * 1024
        assertEquals(
            0.25f,
            progressFraction(tenMiB, fortyMiB)!!,
            0.0001f
        )
    }
}
~~~

### 21.2. Các phép thử HTTP quan trọng

1. Server phát body theo nhiều chunk, callback đúng byte; total unknown thì indeterminate.
2. Response có Content-Length không đúng/stream bị cắt: không commit file.
3. Download `206` start đúng, offset/ETag đúng: append và verify.
4. Server **200** cho request Range: restart, không append thành file sai.
5. Server trả **416** hoặc ETag đổi: kiểm tra rồi restart/hoàn tất theo bằng chứng.
6. Server timeout sau khi ACK part 3: query trạng thái, không sinh operation ID mới.
7. `429 Retry-After`, `401`, `403`, `413`, `5xx`: response policy khác nhau.
8. Cancel tại 10% và 99%, server ACK đồng thời: không giả định cancel = server chưa lưu.
9. File hash mismatch, disk full, file source đổi trong khi retry: không báo Completed.
10. Redirect sang host lạ, signed URL expired: không leak token, không retry vô hạn.
11. Progress callback rất dày: throttle; terminal event vẫn tới UI.
12. App rời screen và process restart: DB/manifest/receipt đúng, không gửi trùng.

**Đừng dựa vào `Thread.sleep` để test deadline hoặc completion.** Dùng fake clock/scheduler, Mock HTTP server, barrier/expectation điều khiển và điều kiện DB/UI quan sát được. Progress của socket và checkpoint của server cần được giả lập **độc lập**.

### 21.3. Khác biệt của test device

`ActivityScenario.recreate()` không chứng minh Android process death. Force-stop có quy tắc package stopped khác OS kill do thiếu bộ nhớ; tương tự iOS force-quit khác hệ thống tự kết thúc suspended app. Nếu cần chứng minh background resume, phải xác nhận **process đã mất và transfer/session thực sự phục hồi** theo OS. Không suy ra điều đó chỉ vì một fake scheduler đã chạy.

## 22. Ma trận 30 ca kiểm thử upload/download

Các case độc lập trừ khi ghi rõ nhiều bước. Nên lưu fixture size/hash, account và backend response tương ứng.

| ID | Điều kiện / tác động | Kỳ vọng |
| --- | --- | --- |
| TR-01 | Gửi file 30 MiB, 0 byte sent | 0% attempt, chưa Completed |
| TR-02 | 18 MiB sent, 12 MiB server confirmed | 60% sent, 40% confirmed |
| TR-03 | `Content-Length` không biết | Hiện byte + indeterminate, không bịa % |
| TR-04 | File rỗng | Không chia 0; Completed cần protocol hoàn tất |
| TR-05 | File vượt 2 GiB | Dùng Long/Int64, không overflow |
| TR-06 | Multipart body có overhead | Không chia byte body cho file size gốc |
| TR-07 | 200 progress callbacks/giây | UI throttle, terminal state không bị mất |
| TR-08 | Server còn đang verify khi bytes 100% | Verifying/Finalizing, chưa Confirmed |
| TR-09 | Backend trả biên nhận `BB-73` | Completed sau ACK được lưu |
| TR-10 | Part 3 timeout chưa ACK | Query session, retry đúng part |
| TR-11 | Part 3 đã ACK nhưng response bị mất | Không tạo biên bản trùng |
| TR-12 | Cancel upload ở 99% | Hủy client, reconcile server state |
| TR-13 | Endpoint không hỗ trợ resume | Không hiển thị nút Pause sai nghĩa |
| TR-14 | PDF 80 MiB đã lưu 20 MiB | Staging 25%, offset 20971520 |
| TR-15 | Range trả 206, ETag đúng | Append 60 MiB còn lại, verify |
| TR-16 | Range request nhận 200 | Restart, không append sai file |
| TR-17 | ETag đổi v7 → v8 | Không trộn hai phiên bản |
| TR-18 | 416 Range Not Satisfiable | Reconcile size/version rồi quyết định |
| TR-19 | Body download bị truncate | Không publish trước verify |
| TR-20 | Hết dung lượng khi ghi staging | Lỗi/cleanup, không tạo file final hỏng |
| TR-21 | Android URI grant bị thu hồi | Xin chọn lại hoặc dùng staged file hợp lệ |
| TR-22 | WorkManager bị quota/constraint chặn | UI Pending, không hứa chạy tức thì |
| TR-23 | User-initiated transfer lớn Android 14+ | Chọn UIDT phù hợp/notification đúng |
| TR-24 | iOS background upload từ Data khi process mất | Không giả định sống; chọn fromFile |
| TR-25 | iOS download temp callback | Move staging trước callback return |
| TR-26 | Process death sau ACK 2 parts | Manifest hồi phục 40% confirmed |
| TR-27 | A logout, B login | Không upload outbox A bằng token B |
| TR-28 | Signed URL hết hạn/redirect ngoài allowlist | Reauthorize an toàn, không leak token |
| TR-29 | Reduced Motion + VoiceOver/TalkBack | Text/semantics đúng cả khi không có animation |
| TR-30 | Wi-Fi chuyển data di động, 429/5xx | Retry/backoff/constraints đúng, không storm |

**Bằng chứng cho mỗi case:** OS/API, app/build version, source file/size/hash, server headers/status, network profile, manifest/part ACK, account, operation ID, commit state, UI label, và cách kích hoạt lỗi. Một screenshot thanh progress ở 100% **không đủ chứng minh** file tồn tại hợp lệ hoặc server đã nhận.

## 23. Bài thực hành: upload ảnh 30 MiB và download PDF 80 MiB

### 23.1. Bối cảnh giả định và dữ kiện

Ứng dụng **Delivery** phục vụ nhân viên **A** với đơn **73**. Ảnh chứng từ có kích thước **30 MiB = 31.457.280 byte**; backend hỗ trợ 5 part × **6 MiB = 6.291.456 byte**, session `upl-73-v1`, operation ID `op-73`, endpoint kiểm tra part và hoàn tất. Chỉ khi backend verify/commit mới cấp receipt **`BB-73`**.

Các ca độc lập:

- **T1:** part 1–2 được ACK (12 MiB); part 3 đã được client ghi đủ 6 MiB tới transport, ACK part 3 **chưa tới**. Tổng attempt/session byte đã gửi **18 MiB**.
- **T2:** 5 part đã ACK, finalize thành công và backend trả `BB-73`; đây là lần kết thúc hợp lệ.
- **OS process death ở T1:** repository còn `op-73`, session ID, file hash/size, part ACK 1–2, account A. Khi app mở lại phải reconcile trước khi retry.
- **Download độc lập:** một PDF **80 MiB = 83.886.080 byte**, app đã lưu staging **20 MiB = 20.971.520 byte**, server cho Range với strong ETag `"manual-v7"`.
- **Account switch độc lập:** nhân viên B không có quyền đơn 73. Dữ liệu/outbox account A không được gửi với token B.

**Không tự cộng dồn các ca độc lập** để suy ra đã upload xong cùng lúc với download. Mọi tên endpoint, receipt, kích thước là **dữ liệu học tập giả định**, không phải dữ liệu production.

### 23.2. Nhiệm vụ

1. Vẽ state machine của transfer với trạng thái Queued/Transferring/Verifying/Finalizing/Completed/Failed/Cancelled.
2. Tính **sent fraction** và **confirmed fraction** ở T1, nói rõ thước đo nào có thể giữ khi resume.
3. Viết `progressFraction` dùng `Long` và test unknown length/0/file lớn.
4. Viết Android code đọc Photo Picker/SAF URI bằng ContentResolver, nêu khi nào cần persist grant hoặc stage file cho background.
5. Dùng OkHttp wrapper đếm bytes; giải thích khi multipart overhead làm `Content-Length` khác file size.
6. Thiết kế upload manifest, part ACK, checksum, session expiry và account. Khi process chết ở T1, app cần hỏi server gì trước khi gửi lại part 3?
7. Viết Range/If-Range của PDF 80 MiB với offset đúng; mô tả cách xử lý 206/200/416 và ETag mismatch.
8. Chọn Android WorkManager/UIDT và iOS URLSession background cho những tình huống phù hợp; nêu giới hạn OS không thể bỏ qua.
9. Phác thảo màn hình hiển thị attempt progress, confirmed progress và Finalizing, có Reduce Motion/accessibility.
10. Đặt hành vi khi user hủy ở 99%, nguồn bị thu hồi quyền, signed URL hết hạn, ổ đĩa đầy và account B login.
11. Chọn ít nhất 15 ca TR-01…TR-30, chia unit/Mock HTTP/DB/device, ghi expected state và bằng chứng.
12. Giải thích tại sao server receipt `BB-73` mới là căn cứ “Đã gửi”, không phải progress callback 100%.

### 23.3. Hướng tự đối chiếu

| Đại lượng | Kết quả |
| --- | --- |
| T1 sent | 18/30 MiB = **60%** |
| T1 server-confirmed | 12/30 MiB = **40%** |
| Part 3 chưa ACK | Không được tự thêm vào acknowledged set |
| Process restart | Đọc manifest, query server, retry có cùng `op-73` |
| T2 | Completed sau receipt **BB-73** và lưu state |
| Download staging | 20/80 MiB = **25%** |
| Range offset | **20971520** |
| Remaining | **60 MiB = 62.914.560 byte** |
| Status 206 | Content-Range start đúng, validator phù hợp |
| Status 200 hoặc ETag khác | Restart, không ghép bản v7/v8 |
| Unknown size | Byte count + indeterminate |
| Account B | Không có quyền với đơn/file A, không dùng token B |

Điểm cộng của bài làm là mô tả **hai thanh tiến độ** (attempt sent và server-confirmed) hoặc một thanh có nhãn nhất quán. Một thanh giảm từ 60% xuống 40% sau retry mà không giải thích là trải nghiệm dễ gây hiểu sai.

## 24. Các sai lầm phổ biến và phương án sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Byte 100% → báo gửi thành công | Chưa verify/ACK | Finalizing và receipt riêng |
| Không biết Content-Length vẫn hiện 95% | Tiến độ giả | Indeterminate + byte |
| Dùng `readBytes()` với video lớn | OOM/jank | Streaming với buffer |
| Tính file bytes / multipart body length | Sai % | Dùng cùng thước đo |
| Dùng `File(uri.path)` từ Photo Picker | Mất quyền/đường dẫn sai | ContentResolver, URI grant |
| Retry POST tự tạo operation ID | Backend xử lý trùng | Idempotency + reconcile |
| Có header Range thì append luôn | File hỏng nếu server trả 200 | Kiểm tra 206/Content-Range/ETag |
| Không di chuyển iOS download temp ngay | Tệp biến mất | Staging trong delegate |
| Dùng background iOS upload từ Data | Có thể fail khi process exit | URLSession fromFile |
| Coi foreground worker Android là vô hạn | OS quota/timeout | Chọn API theo Android version/UIDT |
| Persist progress mỗi 4 KiB | Tốn DB/CPU/pin | Throttle; checkpoint khi ACK |
| Hủy upload đồng nghĩa xóa bản ghi | Mất chứng từ offline | Tách hai hành động |
| Tin response filename/path | Path traversal/overwrite | Tên file do app tạo |
| Chỉ kiểm tra 2xx | Có thể là part ACK hoặc HTML lỗi | Verify/status/receipt |
| Worker A upload bằng token B | Lộ dữ liệu account | Account scoping |
| Chỉ test Wi-Fi nhanh | Không phát hiện timeout/resume | Fault injection + device |
| Enqueue WorkManager coi là ACK | Báo thành công giả | Server receipt |
| Bỏ qua file 0 byte, disk full, unknown size | Crash/progress NaN | Test biên và fallback |

## 25. Checklist phát hành và nguồn tham khảo

### 25.1. Checklist nghiệm thu

- [ ] API contract phân biệt byte transfer, part ACK, finalize và business receipt.
- [ ] Progress đo đúng tử/mẫu, hiển thị rõ unknown total và 0-byte.
- [ ] Dùng streaming; không đưa file lớn nguyên khối vào RAM.
- [ ] Android URI grant/Photo Picker/SAF có đường xử lý khi chạy nền/restart.
- [ ] iOS background URLSession upload từ file; download temp được move trước callback return.
- [ ] Không hứa WorkManager/UIDT/BGTaskScheduler chạy đúng giờ hoặc không bị dừng.
- [ ] Retry có giới hạn/backoff, 401/403, 429/Retry-After và 5xx theo contract.
- [ ] Cancel/Pause/Resume đúng khả năng giao thức; không có nút Pause giả.
- [ ] Range/Content-Range/ETag/206/200/416 được validate trước khi append.
- [ ] Manifest/hash/size/parts/operationId/account được persist và reconcile sau process death.
- [ ] Download chỉ publish khi file verify/commit; upload Completed chỉ sau receipt.
- [ ] Signed URL/token không lọt vào URL logs, telemetry, notification hay analytics.
- [ ] Filename được sanitize; disk quota, staging, cleanup và permission được test.
- [ ] Progress UI có text/accessibility value, Reduced Motion và terminal events rõ.
- [ ] Có unit, Mock HTTP, filesystem/DB, OS/background, mạng yếu, account switch tests.
- [ ] Hủy transfer không vô tình xóa chứng từ đã lưu bền vững.
- [ ] Đánh giá adapter native cho Flutter/React Native/KMP về URI, security-scoped resources, notification, scheduler, lifecycle.

### 25.2. Tự kiểm tra

1. Callback upload 100% có chứng minh server đã lưu file không?
2. Content-Length = -1 nên hiển thị % thế nào?
3. Multipart request body có thể dài hơn file gốc vì sao?
4. Với 18 MiB sent và 12 MiB confirmed, progress nào là checkpoint bền vững?
5. Tại sao content URI không phải file path?
6. Download 20/80 MiB, Range bắt đầu tại byte nào?
7. Server trả 200 cho Range request: có được append không?
8. `didFinishDownloadingTo` bảo đảm file temp tồn tại sau return không?
9. Tại sao background upload iOS nên dùng fromFile?
10. WorkManager bị quota dừng thì nguồn thật của recovery ở đâu?
11. Nếu backend ACK part 3 nhưng response mất, client nên làm gì?
12. Sau account A logout và B login, outbox A có thể dùng token B không?

**Đáp án:** (1) không; (2) indeterminate; (3) boundaries/metadata; (4) **40% confirmed**; (5) phải dùng ContentResolver/grant; (6) **20971520**; (7) không, restart; (8) không, move ngay; (9) hỗ trợ background transfer khi process không còn; (10) repository/manifest và scheduler policy; (11) query session/reconcile; (12) không, authorization/account scope.

### 25.3. Tài liệu nền tảng chính thức

- Android — [ContentResolver.openInputStream](https://developer.android.com/reference/android/content/ContentResolver#openInputStream(android.net.Uri)): đọc URI an toàn.
- Android — [Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker): URI access và quyền lưu dài hạn.
- Android — [Data transfer background task options](https://developer.android.com/develop/background-work/background-tasks/data-transfer-options): WorkManager/UIDT/service.
- Android — [User-Initiated Data Transfer](https://developer.android.com/develop/background-work/background-tasks/uidt): API 34+, job và notification.
- Android — [Long-running Workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running): foreground worker, quota Android 16.
- Apple — [URLSessionTaskDelegate](https://developer.apple.com/documentation/foundation/urlsessiontaskdelegate): upload progress.
- Apple — [URLSessionDownloadDelegate](https://developer.apple.com/documentation/foundation/urlsessiondownloaddelegate): download callback/progress.
- Apple — [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background): background session/file-based upload và temp file.
- Apple — [URLSessionDownloadTask](https://developer.apple.com/documentation/foundation/urlsessiondownloadtask): download/resume behavior.
- HTTP — [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): Range/Content-Range/validators.

**Kết luận:** upload/download đáng tin cậy là bài toán **streaming, trạng thái nghiệp vụ, giao thức resume, quyền đọc file, idempotency và lịch hệ điều hành** — không chỉ là thanh phần trăm. Ứng dụng phải biết tiến độ đang đo ở tầng nào, server đã xác nhận điều gì, checkpoint còn hợp lệ sau restart hay không và file đã verify/commit chưa. Khi những bằng chứng này được bảo đảm, thông báo “Đã tải xong” hoặc “Đã gửi” mới thực sự đáng tin.

