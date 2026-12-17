# Thiết kế con trỏ đồng bộ để lấy phần thay đổi chưa nhận

## Mục tiêu học tập

Ứng dụng ghi chú **Android viết bằng Kotlin và Jetpack Compose** thường phải hoạt động khi không có mạng. Người dùng sửa ghi chú, ứng dụng lưu ở **Room**, sau đó **WorkManager** gửi hoặc nhận thay đổi khi có kết nối. Khi ứng dụng mở lại, không nên tải toàn bộ dữ liệu từ máy chủ ở mọi lần đồng bộ; nhưng nếu chỉ tải “những ghi chú sửa trong 5 phút gần nhất” thì rất dễ bỏ sót thay đổi lúc thiết bị tắt, đồng hồ lệch hoặc kết nối bị gián đoạn.

**Con trỏ đồng bộ (sync cursor)** là một giá trị máy chủ cấp để client biết **đã xử lý bền vững đến đâu trong dòng thay đổi**. Trong chương **Hợp đồng API**, bài học này tập trung vào cách thiết kế API **lấy phần thay đổi chưa nhận**, phân trang không mất sự kiện và lưu checkpoint đúng cùng dữ liệu trong Room.

Sau bài học, bạn có thể:

- Phân biệt **cursor**, **page token**, **server revision**, **change sequence**, **timestamp** và **ETag**.
- Thiết kế hợp đồng API trả **upsert**, **delete/tombstone**, **nextCursor** và **hasMore**.
- Giải thích vì sao con trỏ nên **opaque**, được ràng buộc với **tài khoản, phạm vi dữ liệu và phiên bản hợp đồng**.
- Dùng **mốc high-watermark** hoặc một change log có thứ tự ổn định để không bỏ sót thay đổi khi máy chủ vẫn nhận ghi mới.
- Đảm bảo **mỗi trang thay đổi và checkpoint** được commit trong **cùng transaction Room**.
- Hỗ trợ retry, response trùng, ngắt kết nối, hủy coroutine, 401/403/410/429 và trường hợp quá hạn lưu change log.
- Tránh việc tải delta ghi đè bản nháp **local dirty**, phân biệt download cursor với upload queue.
- Triển khai một coordinator bằng **Kotlin coroutines**, giao việc tải xuống cho **WorkManager**, còn **ViewModel/StateFlow** quan sát Room.
- Thiết kế ma trận kiểm thử không bỏ sót và không tái xuất hiện ghi chú đã xóa.

> **Bối cảnh minh họa:** API ghi chú của một tài khoản có các sự kiện tăng dần. Thiết bị đã xử lý tới vị trí 100 và cần lấy các sự kiện kế tiếp. Các ID, sequence, trang dữ liệu, đường dẫn endpoint trong bài là dữ liệu giả lập để học, **không phải contract của một dịch vụ có thật**. Nếu sản phẩm có nhiều tổ chức hoặc quyền chia sẻ, mỗi scope cần quy tắc cô lập và truy cập rõ ràng.

## 1. Vì sao GET tất cả ghi chú không phải lúc nào cũng phù hợp?

Một endpoint đơn giản có thể trả danh sách đầy đủ:

~~~http
GET /v1/notes
Authorization: Bearer <access-token>
~~~

Nếu tài khoản có **100.000 ghi chú** nhưng chỉ 3 ghi chú thay đổi kể từ lần mở ứng dụng trước, tải lại toàn bộ sẽ tăng:

- Băng thông và pin.
- Chi phí đọc và xử lý JSON.
- Số bản ghi phải so sánh hoặc ghi vào Room.
- Độ trễ trước khi giao diện phản ánh thay đổi mới.
- Rủi ro các vòng đồng bộ trùng nhau khi ứng dụng được mở ở nhiều màn hình.

Một lựa chọn là API **change feed**: client thông báo checkpoint đã lưu; server trả các thay đổi xảy ra **sau checkpoint ấy**. Client xử lý từng trang, lưu kết quả và chỉ sau đó cập nhật cursor. Một đợt thất bại được chạy lại an toàn.

~~~mermaid
sequenceDiagram
    participant UI as Compose/StateFlow
    participant DB as Room
    participant WM as WorkManager
    participant API as Change API
    UI->>DB: Quan sát ghi chú local
    WM->>DB: Đọc cursor bền vững
    WM->>API: GET changes(cursor, limit)
    API-->>WM: changes + nextCursor + hasMore
    WM->>DB: Transaction(apply changes, save cursor)
    DB-->>UI: Flow phát dữ liệu mới
    WM->>API: Trang tiếp nếu hasMore=true
~~~

**Nguồn hiển thị cho UI là Room**, không phải trực tiếp JSON của lần tải cuối. Điều này giúp màn hình Compose sử dụng một luồng dữ liệu nhất quán trong lúc mất mạng. Tài liệu Android về kiến trúc offline-first cũng khuyến khích local data source làm nguồn dữ liệu thực tế mà UI quan sát.

### Hai dòng thay đổi khác nhau

Một ứng dụng offline-first thường có:

1. **Download / pull:** lấy thay đổi từ server về Room. Cursor trong bài này dành cho **pull**.
2. **Upload / push:** gửi thay đổi local chưa đồng bộ lên server. Cần hàng đợi hoặc trạng thái **pending upload**, idempotency key, version và conflict policy riêng.

Một **download cursor** không chứng minh những sửa đổi local đã được server chấp nhận. Không xóa cờ pending upload chỉ vì client đã nhận trang mới của server.

## 2. Định nghĩa chính xác: đã nhận không đồng nghĩa đã xử lý

Giả sử server trả sự kiện **101, 102, 103** cho thiết bị. Có ít nhất bốn mốc:

| Mốc | Ý nghĩa | Có được coi là checkpoint durable? |
|---|---|---|
| Request đã gửi | Client yêu cầu các thay đổi sau cursor 100 | Không |
| Response đã đến bộ nhớ RAM | JSON có 101–103 trong tiến trình Android | Không |
| Đã parse và bắt đầu ghi Room | Một số thay đổi có thể mới nằm trong transaction chưa commit | Không |
| **Room commit thành công thay đổi + cursor** | Dữ liệu và checkpoint cùng tồn tại sau crash | **Có** |

**Cursor đã được lưu** phải có nghĩa: *mọi thay đổi nằm trong phạm vi tiến độ mà cursor xác nhận đã được áp dụng bền vững hoặc đã được xử lý theo quy tắc xung đột bền vững*.

Nếu app lưu cursor trước rồi mới upsert, có thể xảy ra:

~~~text
1. Cursor cũ = C100.
2. Server trả trang [101, 102] và nextCursor=C102.
3. App lưu C102.
4. Tiến trình chết trước khi ghi sự kiện 101, 102.
5. Lần sau GET changes(cursor=C102) chỉ lấy từ 103.
6. 101 và 102 đã bị bỏ sót vĩnh viễn ở client.
~~~

Đây là một lỗi mất dữ liệu có thể **không gây crash khi thao tác thông thường**.

Ngược lại, nếu app ghi 101–102 rồi chết trước khi lưu cursor, lần sau server có thể gửi lại 101–102. Đây là **at-least-once delivery**, có thể xử lý bằng cách **apply idempotent**. Thiết kế tốt thường chọn **khả năng nhận lại sự kiện** thay vì **mạo hiểm bỏ sót sự kiện**.

## 3. Các khái niệm phải phân biệt

| Khái niệm | Ai tạo? | Công dụng | Không nên hiểu là |
|---|---|---|---|
| **Sync cursor** | Máy chủ | Mốc đã xử lý trong change stream, gửi khi gọi lần sau | Timestamp do điện thoại tự nghĩ ra |
| **nextCursor** | Máy chủ trong response | Checkpoint có thể commit sau khi áp dụng trang | Giá trị client được phép đoán |
| **Change sequence/offset** | Hạ tầng log/server | Thứ tự sự kiện có thể replay | Luôn giống version của một ghi chú |
| **Server revision** | Máy chủ cho từng bản ghi | So sánh phiên bản của cùng note, tránh sự kiện cũ ghi đè | Con trỏ toàn bộ dataset |
| **Page size/limit** | Client đề xuất, server giới hạn | Tối đa số sự kiện trong một response | Bằng số ghi chú thay đổi duy nhất |
| **hasMore** | Máy chủ | Cho biết còn trang trong phạm vi đợt duyệt hiện tại | Cam kết không còn sự kiện tương lai |
| **High-watermark** | Máy chủ | Giới hạn trên cố định của một đợt duyệt | Mốc thời gian theo đồng hồ thiết bị |
| **Tombstone** | Máy chủ | Sự kiện xóa để client xóa/ẩn bản sao local | Danh sách server trả thiếu một ghi chú |
| **ETag** | Server cho representation/resource | Cache/conditional request hoặc điều kiện cập nhật | Thay thế tự động cho cursor delta |
| **Pending upload** | Client/Room | Biết sửa đổi local chưa được xác nhận | Thay thế cho download cursor |

**Sequence của sự kiện** và **revision của ghi chú** có thể tăng theo các quy tắc khác nhau. Ví dụ sequence 104 là thay đổi của ghi chú 9 ở revision 2; sequence 105 là thay đổi của ghi chú 42 ở revision 12. Một note có nhiều revision nhưng không nhất thiết mỗi lần sửa là một page riêng.

### Cursor có cần nhìn đọc được không?

Không. Cursor tốt thường là **opaque token**: client lưu nguyên văn và trả lại, không parse để tự tăng hoặc đổi timestamp. Máy chủ có thể mã hóa hoặc ký token chứa:

- Vị trí tiếp tục đọc.
- Giới hạn trên của đợt đọc.
- Phiên bản định dạng cursor và loại stream.
- Định danh phạm vi/tài khoản hoặc hash của filter.
- Thông tin thời hạn/epoch khi đổi cơ chế log.

Đây chỉ là **các thành phần logic có thể cần**. Token không nên chứa dữ liệu nhạy cảm ở dạng không được bảo vệ; base64 đơn thuần **không phải mã hóa**. Server luôn xác thực **tài khoản và quyền** theo thông tin đăng nhập hiện hành, ngay cả khi cursor có chữ ký hợp lệ.

**Client không được tự tạo C101 bằng cách cộng 1 vào C100.** Các ký hiệu C100/C101 trong bài chỉ dùng để học; API thật trả chuỗi opaque.

## 4. Đề xuất hợp đồng GET /v1/notes/changes

Một endpoint tải phần thay đổi chưa nhận:

~~~http
GET /v1/notes/changes?cursor=<opaque-cursor>&limit=2
Authorization: Bearer <access-token>
Accept: application/json
~~~

Đề xuất response:

~~~json
{
  "changes": [
    {
      "changeId": "ev-101",
      "sequence": 101,
      "noteId": "note-42",
      "revision": 11,
      "operation": "UPSERT",
      "note": {
        "title": "Kotlin Flow nâng cao",
        "body": "Quan sát dữ liệu bằng StateFlow"
      }
    },
    {
      "changeId": "ev-102",
      "sequence": 102,
      "noteId": "note-7",
      "revision": 4,
      "operation": "DELETE",
      "note": null
    }
  ],
  "nextCursor": "opaque-page-token-for-position-102",
  "hasMore": true
}
~~~

**Ví dụ response nhằm minh họa cấu trúc**, không phải chuỗi cursor thật. Trong triển khai, server có thể không đưa sequence vào response nếu offset là chi tiết nội bộ; trường này giúp bài tập dễ kiểm chứng thứ tự.

### Contract của request

| Thành phần | Quy tắc đề xuất |
|---|---|
| **Authorization** | Bắt buộc cho ghi chú riêng tư; server xác thực session và quyền |
| **cursor** | Không có ở lần đầu hoặc là opaque token server cấp; không lấy timestamp client làm cursor |
| **limit** | Số nguyên dương, ví dụ tối đa 200; server chặn mức quá lớn |
| **Scope** | Tài khoản, workspace hoặc bộ lọc định nghĩa cố định từ lúc cấp cursor |
| **Thứ tự** | Theo log có thứ tự ổn định được máy chủ bảo đảm |
| **Bản ghi xóa** | Có DELETE/tombstone; không chỉ bỏ ghi chú khỏi danh sách |
| **Retry** | Gọi lại cùng cursor được phép; client phải xử lý duplicate an toàn |
| **Cache** | Thường đặt chính sách chống cache HTTP sai cho dữ liệu riêng tư, ví dụ Cache-Control: no-store nếu phù hợp |

### Contract của response

- **changes** chứa một danh sách sự kiện theo thứ tự mà server định nghĩa.
- **operation** xác định **UPSERT** hoặc **DELETE**.
- **noteId** định danh đối tượng thay đổi, **revision** phục vụ chống áp bản cũ.
- **note** có dữ liệu cho UPSERT và là null đối với DELETE theo quy tắc API.
- **nextCursor** là token để tiếp tục, có thể được commit **chỉ sau khi xử lý trang thành công**.
- **hasMore=true** yêu cầu tiếp tục lấy trang trong phạm vi đợt duyệt.
- **hasMore=false** nói rằng tại thời điểm kết thúc đợt hiện tại không còn trang thuộc phạm vi đó; sự kiện mới có thể xuất hiện sau đó.

**Đừng dùng list ghi chú rỗng làm bằng chứng đã đến cuối** nếu API chưa quy định rõ. Một trang có thể có 0 thay đổi hiển thị vì thay đổi thuộc workspace không được cấp quyền, hoặc vì server có cơ chế lọc. API phải cung cấp tiến độ có nghĩa và hasMore rõ ràng.

## 5. Vì sao cần log sự kiện và trật tự commit ổn định?

Để client lấy thay đổi chưa nhận, server cần biết **những thay đổi gì xảy ra sau checkpoint**. Một cách là **append-only change log**, ví dụ:

| Sequence | Note ID | Operation | Revision | Ý nghĩa |
|---:|---|---|---:|---|
| 101 | note-42 | UPSERT | 11 | Sửa tiêu đề |
| 102 | note-7 | DELETE | 4 | Xóa ghi chú |
| 103 | note-9 | UPSERT | 2 | Tạo ghi chú |
| 104 | note-21 | UPSERT | 8 | Sửa nội dung |
| 105 | note-42 | UPSERT | 12 | Sửa tiếp ghi chú 42 |

**Bất biến quan trọng ở server:**

1. Mỗi thay đổi liên quan tới trạng thái đồng bộ phải có sự kiện đủ thông tin (hoặc representation/version có thể truy xuất).
2. Log có **thứ tự duyệt ổn định**; một sự kiện mới commit không được “xuất hiện lùi” vào đoạn cursor đã vượt qua.
3. Sự kiện được lưu bền vững và không mất khi server crash.
4. Với cùng scope và cursor hợp lệ, server trả lại được những sự kiện chưa xử lý theo hợp đồng.
5. Xóa một note tạo **tombstone**, kể cả khi row dữ liệu chính đã bị xóa khỏi bảng hiện tại.
6. Sự kiện phải đủ để xử lý retry hoặc snapshot/revision nhất quán.

### Cảnh báo: tự tăng ID chưa chắc tương đương commit order

Nếu server cấp sequence bằng một database sequence khi transaction **bắt đầu** nhưng transaction có thể commit khác thứ tự, có thể xảy ra:

~~~text
Transaction A cấp sequence=101, chưa commit.
Transaction B cấp sequence=102, commit trước.
Client đọc 102 rồi lưu cursor=102.
Transaction A sau đó commit 101.
Client đọc "sau 102" và bỏ sót 101.
~~~

Do đó chỉ dùng **AUTO_INCREMENT**, đồng hồ máy chủ hoặc timestamp làm vị trí không đủ để đảm bảo không mất sự kiện. Cần một log/offset phản ánh **thứ tự commit/visibility được bảo đảm**, hoặc một chiến lược snapshot isolation/change capture tương đương. Đây là trách nhiệm của server, không phải một lỗi có thể sửa hoàn toàn bằng Kotlin phía client.

### Không chỉ dựa vào updatedAt

Request kiểu:

~~~http
GET /notes?updatedAfter=2026-12-15T10:00:00Z
~~~

có thể bỏ sót khi:

- Hai ghi chú có cùng updatedAt và client lọc theo dấu **lớn hơn**.
- Timestamp đến từ thiết bị có đồng hồ lệch hoặc múi giờ khác.
- Một event commit sau nhưng mang timestamp trước.
- Ghi chú đã bị xóa, nên không còn row để lọc.
- Nhiều page cùng một timestamp, thiếu khóa phụ ổn định.

Có thể thiết kế phân trang dựa trên cặp **(commitTimestamp, stableId)** khi server thật sự đảm bảo thứ tự tổng và xử lý late arrivals, nhưng không chỉ đơn giản lấy giá trị thời gian lớn nhất đã thấy rồi dùng lớn hơn ở lần sau.

## 6. High-watermark và phân trang khi server tiếp tục thay đổi

Giả sử client đã xử lý đến sequence **100**. Ở lần gọi đầu, server chọn **high-watermark = 105** cho đợt duyệt. Dù máy chủ có thay đổi **106** trong lúc client đang tải, đợt này chỉ lấy tới 105.

~~~mermaid
flowchart LR
    C100["Cursor đã lưu: 100"]
    P1["Trang 1: 101, 102"]
    P2["Trang 2: 103, 104"]
    P3["Trang 3: 105"]
    TAIL["Thay đổi mới: 106"]
    DONE["Checkpoint 105<br/>hasMore=false"]
    C100 --> P1 --> P2 --> P3 --> DONE
    TAIL -. "Lần đồng bộ tiếp theo" .-> DONE
~~~

Với **limit=2**, ví dụ:

| Lần gọi | Phạm vi | changes | nextCursor tượng trưng | hasMore |
|---|---|---|---|---|
| 1 | (100, 105] | 101, 102 | C102 với watermark 105 | true |
| 2 | (102, 105] | 103, 104 | C104 với watermark 105 | true |
| 3 | (104, 105] | 105 | C105 với watermark 105 | false |
| Lần đồng bộ mới | Sau 105 | 106 (nếu đã commit) | Token mới do server cấp | tùy server |

Để giữ phạm vi nhất quán, token **nextCursor** cần giữ **watermark và vị trí đọc** hoặc tham chiếu tới một snapshot/batch server quản lý. Nếu request trang 2 tự chọn high-watermark mới thay vì giữ phạm vi 105, client có thể phải đuổi một dòng ghi vô hạn và khó xác định thời điểm hoàn thành.

**Nhưng watermark không sửa được log có thứ tự sai.** Nếu một transaction commit muộn ở sequence thấp hơn watermark đã áp dụng, client vẫn có thể bỏ sót. Chỉ chọn watermark khi backend có bảo đảm snapshot/commit order phù hợp.

### Phân trang trên server: ý tưởng truy vấn

Pseudocode dưới đây chỉ minh họa khi **sequence đã thực sự có commit order**:

~~~sql
SELECT sequence, note_id, revision, operation, payload
FROM note_change_log
WHERE sequence > :lastProcessedSequence
  AND sequence <= :snapshotHighWatermark
  AND scope_id = :authorizedScope
ORDER BY sequence ASC
LIMIT :pageSizePlusOne;
~~~

Lấy **limit + 1** có thể giúp xác định còn trang. Tuy nhiên, server phải xử lý **lọc quyền** và việc tiến cursor qua những sự kiện bị ẩn; không chỉ đặt nextCursor bằng sequence của sự kiện cuối **hiển thị** nếu những sự kiện không hiển thị có thể làm vòng lặp không tiến.

**Sau trang cuối**, token cần biểu thị checkpoint phù hợp để lần gọi tiếp theo không replay vô hạn những sự kiện đã được xử lý; trong mô hình high-watermark, có thể tiến tới watermark đã được xác nhận, nhưng chỉ khi server đã quét/bao phủ an toàn toàn bộ khoảng liên quan.

### Trang rỗng và vòng lặp vô hạn

Một API có thể trả:

~~~json
{
  "changes": [],
  "nextCursor": "different-opaque-token",
  "hasMore": true
}
~~~

Nếu server đã quét qua một đoạn log chỉ có thay đổi bị lọc, response rỗng **vẫn có thể hợp lệ** miễn token tiến lên và server bảo đảm kết thúc trong giới hạn hợp lý. Ngược lại, response sau là dấu hiệu bất thường:

~~~json
{
  "changes": [],
  "nextCursor": "exact-same-token-as-request",
  "hasMore": true
}
~~~

Vì lặp lại cùng request có thể nhận lại đúng trang ấy mãi mãi. Client nên dừng bằng lỗi contract/retry có kiểm soát, ghi nhận điều kiện này và không quay vô hạn trong Worker.

## 7. Xóa dữ liệu: vì sao cần tombstone?

Giả sử ứng dụng đã tải note-7 và lưu ở Room. Trên máy khác, người dùng xóa note-7. Nếu endpoint trả chỉ “toàn bộ note còn tồn tại đã sửa”, note-7 **vắng mặt** có thể vì:

- Nó bị xóa.
- Nó không nằm trong page hiện tại.
- Nó không còn được cấp quyền.
- Nó bị lọc bởi workspace hoặc giới hạn.
- Response không phải snapshot đầy đủ.

**Không được suy ra xóa từ sự vắng mặt trong một trang delta.** Cần sự kiện xóa tường minh:

~~~json
{
  "changeId": "ev-102",
  "sequence": 102,
  "noteId": "note-7",
  "revision": 4,
  "operation": "DELETE",
  "note": null
}
~~~

Khi nhận DELETE, client nên ẩn/xóa bản ghi trong UI và giữ đủ **server revision/tombstone** để không tái hiện ghi chú từ một event UPSERT cũ đến sau do retry hoặc xử lý trùng. Một cách trong Room là để **deleted=true** và lọc các note deleted khỏi Flow danh sách.

### Tombstone tồn tại bao lâu?

Server không thể giữ toàn bộ sự kiện lịch sử vô hạn nếu không có chính sách lưu trữ. Cần bảo đảm:

- Cursor còn hợp lệ chỉ khi server vẫn giữ đủ log để phục hồi mọi thay đổi từ vị trí đó.
- Nếu tombstone đã bị xóa khỏi log theo retention và client quá lâu chưa đồng bộ, **không được trả “không còn thay đổi”** như thể thiết bị đã cập nhật.
- Server trả một tín hiệu **cursor expired** có thể phân biệt được, ví dụ **HTTP 410 Gone** theo contract.
- Client thực hiện **full snapshot/reconciliation** an toàn, không bỏ pending edits chưa upload.

### Một deletion có thể là xóa hoặc revoke quyền

Ở hệ thống chia sẻ ghi chú, khi user mất quyền, scope dữ liệu của họ có thể cần nhận một sự kiện **REMOVE_FROM_SCOPE** (hoặc tương đương DELETE cho local projection), ngay cả khi ghi chú vẫn tồn tại trên server. Điều quan trọng là máy chủ bảo đảm **client không tiếp tục hiển thị dữ liệu đã mất quyền**; mô hình cần phân biệt thao tác xóa bản ghi thật và thao tác thu hồi khỏi tập được phép xem khi nghiệp vụ yêu cầu.

Với dữ liệu nhạy cảm, nên xử lý cách ly account, thu hồi grant, xóa cache thích hợp và quyền trên backend; sync cursor **không thay thế kiểm tra authorization** ở mọi lần gọi.

## 8. Quy tắc scope: cursor không phải vé mở dữ liệu

Một cursor phải được hiểu trong **phạm vi mà server định nghĩa**, ví dụ:

~~~text
accountId: user-A
workspaceId: workspace-1
stream: notes
filter: active-and-shared-notes
schemaVersion: 3
~~~

Nếu client dùng cursor của user-A cho user-B, server không được đọc tiếp dữ liệu của A. Với cursor đã được cấp cho workspace-1, không được đổi filter sang workspace-2 rồi mặc định dùng lại cùng checkpoint.

Hợp đồng server nên:

1. Xác thực request theo token/session hiện hành.
2. Kiểm tra cursor có thuộc **đúng account, workspace, loại stream và bộ lọc** không.
3. Kiểm tra token nguyên vẹn và còn hiệu lực; ký hoặc lưu server-side theo thiết kế.
4. Không tin accountId do client gửi nếu nó mâu thuẫn với principal trong authentication.
5. Xử lý thay đổi quyền trong stream theo cách không để client tiếp tục giữ dữ liệu bị thu hồi.
6. Có quy tắc riêng cho chuyển account/logout: lưu checkpoint **theo scope** hoặc xóa/khởi tạo lại an toàn.

**Opaque không đồng nghĩa “được phép”.** Một chuỗi cursor bị lộ cũng không được trở thành bearer token có thể xem ghi chú người khác nếu thiếu xác thực độc lập. Log/analytics không nên ghi raw cursor và access token của người dùng tùy tiện.

## 9. Lần đầu đồng bộ: bootstrap và delta là hai bước khác nhau

Khi client cài mới ứng dụng, chưa có cursor. Có hai chiến lược hợp lệ nếu server hỗ trợ:

| Phương án | Cách hoạt động | Điều kiện bắt buộc |
|---|---|---|
| **Replay từ đầu log** | Cursor null đồng nghĩa đọc từ genesis | Máy chủ còn đầy đủ lịch sử hoặc một dạng event materialization phục hồi được toàn bộ trạng thái |
| **Snapshot bootstrap** | Lấy trạng thái hiện tại theo trang, nhận cursor bắt đầu delta | Snapshot ổn định, không mất thay đổi giữa lúc lấy snapshot và bắt đầu delta |

Với hệ thống sản phẩm có retention log, **snapshot bootstrap** thường thực tế hơn. Ví dụ contract gồm:

~~~http
POST /v1/notes/sync/bootstrap
Authorization: Bearer <access-token>
~~~

Response khởi tạo:

~~~json
{
  "snapshotId": "snapshot-abc",
  "snapshotPageCursor": "opaque-snapshot-page-1",
  "deltaStartCursor": "opaque-delta-from-snapshot-cut",
  "hasMoreSnapshotPages": true
}
~~~

Client tải tất cả trang snapshot (dùng endpoint/contract snapshot riêng), xây dựng một **baseline nhất quán**, rồi dùng **deltaStartCursor** để đọc những thay đổi xảy ra sau điểm chụp. Cursor này phải gắn với **snapshot cut** đúng, không phải thời điểm client tải xong.

**Lưu ý quan trọng:** Các trường endpoint và token ở ví dụ là thiết kế minh họa. Nếu backend không có snapshot isolation/cut ổn định, tải trang snapshot có thể thiếu hoặc lặp note khi dữ liệu đổi trong lúc duyệt. Server phải cung cấp cơ chế snapshot/replay tương đương.

**Không xóa ngay toàn bộ Room** trong lần bootstrap nếu thiết bị có sửa đổi local chưa upload. Cần phân biệt những note là bản server chưa chỉnh sửa, những note local dirty, ghi chú tạo offline, trạng thái quyền và conflict resolution.

## 10. Hợp đồng lỗi và cách client phản ứng

Không phải mọi lỗi đều có thể xử lý bằng cùng một **Result.retry()**.

| HTTP / tình huống | Ý nghĩa điển hình | Hành động đề xuất |
|---|---|---|
| **200 OK** | Trả trang delta đúng contract | Validate, apply, commit cursor |
| **400 Bad Request** | Limit/cursor sai định dạng | Không lặp vô hạn; ghi nhận lỗi contract |
| **401 Unauthorized** | Session/token không hợp lệ | Làm mới auth nếu có chính sách, hoặc yêu cầu đăng nhập |
| **403 Forbidden** | Không có quyền với scope hiện hành | Ngừng đồng bộ scope, che/loại bỏ dữ liệu không được phép theo chính sách |
| **404 Not Found** | Endpoint/stream không tồn tại theo contract | Kiểm tra cấu hình/version, không mặc định là “hết delta” |
| **409 Conflict** | Có mâu thuẫn trạng thái mà API định nghĩa | Đưa vào nhánh reconciliation phù hợp |
| **410 Gone** | Cursor quá hạn hoặc log không còn đủ (nếu API quy định) | Full snapshot/rebase an toàn, giữ pending local |
| **429 Too Many Requests** | Server giới hạn tốc độ | Tôn trọng Retry-After và backoff |
| **5xx** | Lỗi server tạm thời | Retry có backoff, không tiến cursor |
| **Timeout / mất mạng** | Chưa biết server đã xử lý request hay chưa | Retry cùng cursor; apply idempotent |
| **JSON/schema lỗi** | Client không hiểu trang | Không cập nhật cursor, báo lỗi hợp đồng |
| **Response hasMore=true nhưng token không tiến** | Vòng lặp không có tiến độ | Dừng để tránh vòng lặp vô hạn |

**Mã lỗi tùy API thực tế.** HTTP 410 không tự mang nghĩa “cursor expired” cho mọi dịch vụ; đây là một **quy ước được thiết kế trong hợp đồng này**. Có thể kèm mã lỗi máy đọc được như **SYNC_CURSOR_EXPIRED** để phân biệt các loại 410.

Với 429/503, việc WorkManager có backoff không tự bảo đảm tôn trọng đầy đủ **Retry-After**. Nếu server trả thời điểm retry cụ thể, scheduler phải định nghĩa cách đưa nó vào thời gian khởi chạy kế tiếp; không spam API bằng một vòng lặp retry ngay trong Worker.

## 11. Kotlin DTO: deserialize đúng hợp đồng

Một cấu trúc DTO phù hợp cho Retrofit + Kotlin serialization:

~~~kotlin
@Serializable
enum class ChangeOperation {
    UPSERT,
    DELETE
}

@Serializable
data class NotePayload(
    val title: String,
    val body: String
)

@Serializable
data class NoteChangeDto(
    val changeId: String,
    val sequence: Long,
    val noteId: String,
    val revision: Long,
    val operation: ChangeOperation,
    val note: NotePayload? = null
)

@Serializable
data class ChangePageDto(
    val changes: List<NoteChangeDto>,
    val nextCursor: String,
    val hasMore: Boolean
)
~~~

Interface Retrofit minh họa:

~~~kotlin
interface NoteChangesApi {
    @GET("v1/notes/changes")
    suspend fun getChanges(
        @Query("cursor") cursor: String,
        @Query("limit") limit: Int
    ): ChangePageDto
}
~~~

Ở đây **cursor là String không null** vì ví dụ coordinator sau đó chỉ xử lý **delta khi đã có bootstrap checkpoint**. Lần đầu đồng bộ phải đi qua bootstrap ở mục 9; không tự truyền chuỗi rỗng làm cursor đầu tiên nếu server không quy định.

**Phải cấu hình Retrofit converter đúng** cho Kotlin serialization (hoặc thư viện JSON khác được chọn) để các DTO thực sự parse được. Chú ý:

- Với **UPSERT**, field **note** phải khác null; nếu null, coi response là lỗi contract.
- Với **DELETE**, field note thường null; noteId và revision vẫn cần tồn tại.
- **revision** phải phù hợp thứ tự version server, không lấy từ local timestamp.
- **changeId** giúp theo dõi/dedupe nhưng client vẫn cần thao tác idempotent dựa trên revision và checkpoint.
- Nếu backend phát operation mới, không được âm thầm coi là DELETE hoặc bỏ qua trong khi vẫn tiến cursor.
- JSON quá lớn hoặc khó parse phải bị giới hạn bằng server page limit và kiểm tra client; không tự kéo không giới hạn vào RAM.

**Điều kiện an toàn:** nếu DTO không được deserialize hoặc validate đầy đủ, **không cập nhật nextCursor**. Cursor chỉ đại diện cho những thay đổi đã được xử lý có chủ đích.

## 12. Room: lưu bản ghi, tombstone và checkpoint theo scope

Ta thiết kế ba nhóm dữ liệu local:

1. **Notes**: bản ghi hiện có, server revision, cờ xóa và cờ local dirty.
2. **SyncCheckpoint**: cursor download cho một scope.
3. **SyncConflict**: ghi nhận trường hợp sự kiện server mới gặp một note đang chờ upload.

Một cấu trúc Room đơn giản:

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val serverRevision: Long,
    val deleted: Boolean,
    val dirty: Boolean
)

@Entity(tableName = "sync_checkpoints")
data class SyncCheckpointEntity(
    @PrimaryKey val scopeKey: String,
    val cursor: String
)

@Entity(tableName = "sync_conflicts")
data class SyncConflictEntity(
    @PrimaryKey val noteId: String,
    val remoteRevision: Long,
    val remoteOperation: String
)
~~~

Các DAO tối thiểu:

~~~kotlin
@Dao
interface NoteDao {
    @Query("SELECT * FROM notes WHERE id = :id LIMIT 1")
    suspend fun findById(id: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query("SELECT * FROM notes WHERE deleted = 0")
    fun observeVisible(): Flow<List<NoteEntity>>
}

@Dao
interface SyncCheckpointDao {
    @Query(
        "SELECT * FROM sync_checkpoints " +
            "WHERE scopeKey = :scope LIMIT 1"
    )
    suspend fun get(scope: String): SyncCheckpointEntity?

    @Upsert
    suspend fun upsert(value: SyncCheckpointEntity)
}

@Dao
interface SyncConflictDao {
    @Upsert
    suspend fun upsert(conflict: SyncConflictEntity)
}
~~~

**Ranh giới quan trọng:** code là mô hình của một **scope duy nhất** dùng database đã được cô lập theo tài khoản. Nếu nhiều tài khoản dùng cùng Room database, **notes** và **sync_conflicts** phải có account/scope trong khóa (ví dụ composite primary key), mọi query phải lọc scope, và không được dùng **noteId** duy nhất nếu các account có thể trùng ID. Không để ví dụ một-account trở thành thiết kế đa-account thiếu an toàn.

### Vì sao giữ deleted=true thay vì xóa vật lý ngay?

Nếu client đã áp dụng DELETE revision 4 rồi nhận lại UPSERT revision 3 từ một nguồn cũ, bản tombstone **serverRevision=4** ngăn hồi sinh sai note. Nếu xóa toàn bộ row mà không lưu revision/tombstone nào, một UPSERT cũ có thể bị coi như ghi chú mới.

Khi hệ thống có quy tắc an toàn để dọn tombstone, có thể compact; nhưng phải xét retry, reset snapshot, event replay và retention. **Đừng dọn ngay sau một lần ẩn ghi chú** rồi hy vọng mọi response luôn đúng thứ tự.

### Trạng thái dirty không được biến mất khi download

Nếu người dùng sửa note-42 offline, **dirty=true** có nghĩa bản local chưa được server xác nhận. Một delta UPSERT mới từ server không được tự overwrite nội dung local này chỉ vì nó có revision mới hơn.

Có thể ghi **SyncConflictEntity** và xử lý theo chính sách: giữ bản nháp local, hợp nhất theo field, báo xung đột hoặc thử upload với điều kiện version. Không có một phương án đúng cho mọi sản phẩm. **Last-write-wins** dựa trên đồng hồ client có thể làm mất nội dung, nên phải cân nhắc hậu quả.

## 13. Áp dụng từng trang delta và lưu cursor trong cùng transaction Room

Đây là **bất biến quan trọng nhất ở Android client**: một cursor đã được lưu phải chứng minh rằng **mọi thay đổi trước cursor đã được ghi bền vững hoặc được xử lý theo một chính sách conflict bền vững**. Không lưu cursor khi một trong những sự kiện của trang chưa xử lý xong.

Quy trình chuẩn:

1. Đọc checkpoint đã có cho đúng account/scope.
2. Gọi API nhận trang **bên ngoài** transaction SQLite.
3. Validate response, bao gồm nextCursor, hasMore và định dạng từng event.
4. Kiểm tra tài khoản và scope không thay đổi trong lúc HTTP chạy.
5. Bắt đầu một transaction Room.
6. Áp từng UPSERT/DELETE, chặn phiên bản cũ, ghi conflict khi local dirty.
7. Lưu **nextCursor** trong cùng transaction.
8. Chỉ khi commit thành công mới dùng nextCursor để gọi trang tiếp.

~~~mermaid
flowchart TD
    CUR["Room checkpoint C100"] --> GET["GET changes(C100)"]
    GET --> VALID{"Trang hợp lệ?"}
    VALID -->|Không| STOP["Dừng, giữ C100"]
    VALID -->|Có| TX["Bắt đầu Room transaction"]
    TX --> DELTA["Áp các event 101, 102"]
    DELTA --> NEXT["Ghi nextCursor C102"]
    NEXT --> COMMIT{"Commit?"}
    COMMIT -->|Thành công| MORE["Tiếp tục từ C102"]
    COMMIT -->|Lỗi/cancel/crash| ROLL["Rollback, retry từ C100"]
~~~

**Không giữ transaction mở trong lúc chờ mạng.** Một request có thể timeout, khiến database bị khóa lâu và ảnh hưởng UI đang quan sát Room.

### Ví dụ coordinator Kotlin

Đoạn code dùng **NotesDatabase** là RoomDatabase tự định nghĩa và các DAO/DTO ở mục 11–12. Nó **chỉ xử lý delta sau khi bootstrap đã tạo checkpoint**, không tự thiết kế toàn bộ quá trình bootstrap.

~~~kotlin
class NeedsBootstrapException :
    IllegalStateException("Chưa có checkpoint")

class ConcurrentCheckpointUpdate :
    IllegalStateException("Checkpoint thay đổi")

class ChangesDownloader(
    private val api: NoteChangesApi,
    private val db: NotesDatabase,
    private val notes: NoteDao,
    private val checkpoints: SyncCheckpointDao,
    private val conflicts: SyncConflictDao,
    private val scopeKey: String
) {
    suspend fun downloadPendingPages(): Int {
        val initial = checkpoints.get(scopeKey)
            ?: throw NeedsBootstrapException()

        var cursor = initial.cursor
        var completedPages = 0

        while (true) {
            currentCoroutineContext().ensureActive()

            // HTTP nằm ngoài Room transaction.
            val page = api.getChanges(
                cursor = cursor,
                limit = 100
            )
            validatePage(page, requestCursor = cursor)

            val requestedCursor = cursor

            db.withTransaction {
                val current = checkpoints.get(scopeKey)
                    ?: throw NeedsBootstrapException()

                // Chặn hai worker áp các trang cũ lên nhau.
                if (current.cursor != requestedCursor) {
                    throw ConcurrentCheckpointUpdate()
                }

                for (change in page.changes) {
                    applyInTransaction(change)
                }

                // Cursor và data commit hoặc rollback cùng nhau.
                checkpoints.upsert(
                    SyncCheckpointEntity(
                        scopeKey = scopeKey,
                        cursor = page.nextCursor
                    )
                )
            }

            cursor = page.nextCursor
            completedPages++

            if (!page.hasMore) {
                return completedPages
            }
        }
    }

    private suspend fun applyInTransaction(
        change: NoteChangeDto
    ) {
        val old = notes.findById(change.noteId)

        // Tombstone cũng giữ serverRevision.
        if (
            old != null &&
            change.revision <= old.serverRevision
        ) return

        if (old?.dirty == true) {
            conflicts.upsert(
                SyncConflictEntity(
                    noteId = change.noteId,
                    remoteRevision = change.revision,
                    remoteOperation = change.operation.name
                )
            )
            return
        }

        when (change.operation) {
            ChangeOperation.UPSERT -> {
                val payload = requireNotNull(change.note)

                notes.upsert(
                    NoteEntity(
                        id = change.noteId,
                        title = payload.title,
                        body = payload.body,
                        serverRevision = change.revision,
                        deleted = false,
                        dirty = false
                    )
                )
            }

            ChangeOperation.DELETE -> {
                notes.upsert(
                    NoteEntity(
                        id = change.noteId,
                        title = "",
                        body = "",
                        serverRevision = change.revision,
                        deleted = true,
                        dirty = false
                    )
                )
            }
        }
    }
}

fun validatePage(
    page: ChangePageDto,
    requestCursor: String
) {
    require(page.nextCursor.isNotBlank()) {
        "Thiếu nextCursor"
    }
    require(page.changes.size <= 100) {
        "Trang vượt giới hạn được yêu cầu"
    }
    require(
        !page.hasMore ||
            page.nextCursor != requestCursor
    ) {
        "hasMore=true nhưng cursor không tiến"
    }

    for (change in page.changes) {
        require(change.noteId.isNotBlank())
        require(change.changeId.isNotBlank())
        require(change.revision > 0L)

        if (change.operation == ChangeOperation.UPSERT) {
            requireNotNull(change.note)
        }
    }
}
~~~

**Các import quan trọng:** **androidx.room.withTransaction**, **kotlinx.coroutines.currentCoroutineContext**, **kotlinx.coroutines.ensureActive** và các DAO/entity của ứng dụng.

**Chính sách đồng bộ một tài khoản trong ví dụ:** **scopeKey** được cấp từ session và checkpoint đã có. Trong ứng dụng nhiều tài khoản, phải kiểm tra session/scope trước commit và dùng dữ liệu phân vùng; chỉ khóa checkpoint không bảo vệ được bản ghi nếu note ID của hai account trùng nhau.

### Vì sao cách ghi này chịu được crash?

| Thời điểm process bị dừng | Dữ liệu sau restart | Cursor sau restart |
|---|---|---|
| Trước khi gọi API | Chưa thay đổi | C100 |
| HTTP trả về, trước transaction | Chưa thay đổi | C100 |
| Sau event 101, trước event 102, chưa commit | Toàn trang rollback | C100 |
| Sau cả hai event và ghi cursor, nhưng chưa commit | Toàn trang rollback | C100 |
| Sau commit trang 101–102, trước request trang 2 | Hai event và checkpoint đã bền vững | C102 |

**Bị gửi lại trang cũ là chấp nhận được**, miễn xử lý event idempotent theo **serverRevision** và tombstone. **Bỏ sót event vĩnh viễn** do lưu cursor quá sớm thì không chấp nhận được.

### Giới hạn của ví dụ

- **SyncConflictEntity** chỉ lưu metadata. Để merge sau này, repository phải có API lấy lại remote note theo ID/version **hoặc** lưu thêm remote payload an toàn trong conflict record. Nếu không, tiến cursor có thể làm mất nguồn dữ liệu cần cho bước hợp nhất.
- Logic validate hiện kiểm tra cấu trúc. Production phải ràng buộc đúng **scope/account**, giới hạn kích thước response, xác minh thứ tự/stream nếu server expose metadata và từ chối operation lạ.
- Nếu cả **note đang dirty** và server gửi **REMOVE_FROM_SCOPE do thu hồi quyền**, chỉ giữ bản nháp mà vẫn hiển thị bí mật có thể vi phạm chính sách. Đây là trường hợp bảo mật riêng: cần che/xóa cache hoặc hạn chế truy cập ngay, đồng thời xử lý pending draft theo quy định.
- **withTransaction** bảo đảm atomic cho các thao tác Room trong block; side effect ngoài Room như notification, analytics hoặc HTTP không tự được rollback.
- Chỉ dùng **Mutex trong process** chưa đủ nếu có nhiều process/worker. Checkpoint phải được kiểm tra trong transaction hoặc có cơ chế compare-and-set bền vững.

### Vì sao không đặt cursor ở DataStore riêng?

Nếu thay đổi ghi vào Room còn cursor ghi sang DataStore trong một thao tác độc lập, crash có thể khiến hai store lệch nhau. Với cursor mô tả chính dữ liệu Room, **checkpoint trong cùng Room transaction** thường đơn giản và đáng tin cậy hơn. Nếu bắt buộc nhiều kho lưu trữ, phải có recovery protocol hoặc write-ahead/outbox riêng.

## 14. Đồng bộ hai chiều: đừng để pull ghi đè local dirty

Giả sử local đang có:

~~~text
note-42 (Room)
title = "Đề cương soạn offline"
serverRevision = 10
dirty = true
~~~

Server trả:

~~~json
{
  "changeId": "ev-105",
  "sequence": 105,
  "noteId": "note-42",
  "revision": 12,
  "operation": "UPSERT",
  "note": {
    "title": "Đề cương chỉnh từ máy khác",
    "body": "Nội dung server"
  }
}
~~~

Nếu download coordinator ghi thẳng revision 12 rồi đặt **dirty=false**, nội dung người dùng sửa offline có thể biến mất. Hợp đồng cần phân biệt:

- **Download cursor**: server đã phát đến mốc nào và client đã xử lý bền vững đến đâu.
- **Upload outbox / dirty**: thay đổi local nào chưa được server chấp nhận.
- **Conflict**: cả hai phía cùng thay đổi cùng một ghi chú hoặc quyền ghi khác nhau.

| Cách giải quyết | Ý nghĩa | Đánh đổi |
|---|---|---|
| **Giữ local và lưu conflict** | Không overwrite draft; chờ giải quyết | Cần lưu hoặc fetch lại remote candidate |
| **Merge theo field** | Gộp trường thay đổi độc lập | Cần thông tin base version/diff |
| **Server-wins** | Chọn bản server | Có thể mất chỉnh sửa local |
| **Client-wins có precondition** | Upload với revision/ETag kỳ vọng | Server phải hỗ trợ concurrency check |
| **Operation log/CRDT** | Hợp nhất thao tác theo mô hình dữ liệu | Chi phí thiết kế lớn, không cần cho mọi app |

Một request upload minh họa:

~~~http
PUT /v1/notes/note-42
Authorization: Bearer <access-token>
If-Match: "server-revision-10"
Idempotency-Key: <stable-operation-id>
Content-Type: application/json

{"title":"Đề cương soạn offline","body":"..."}
~~~

**If-Match và Idempotency-Key chỉ hoạt động nếu backend thực thi semantics tương ứng**. Nếu revision đã lên 12, server có thể trả lỗi conflict và ứng dụng trình bày hai phiên bản cho người dùng lựa chọn. Không tự dùng timestamp thiết bị để quyết định bản nào “mới hơn” rồi âm thầm xóa dữ liệu.

### Pull trước hay push trước?

Không có một thứ tự đúng cho mọi sản phẩm. Pull trước giúp biết remote state mới; push trước có thể cần cho bản ghi mới tạo offline. Nếu API hỗ trợ optimistic concurrency và outbox idempotent, hai luồng có thể phối hợp an toàn. Điều quan trọng là **chính sách mâu thuẫn rõ ràng** và **download cursor không làm mất hàng đợi upload**.

## 15. WorkManager chạy đồng bộ khi có mạng

**WorkManager** phù hợp cho đồng bộ có thể retry sau khi người dùng đóng màn hình hoặc tiến trình bị hủy. **ViewModel/StateFlow** không nên tự giữ một vòng kéo dữ liệu vô hạn trong viewModelScope rồi coi như tác vụ bền vững.

### Worker gọi coordinator

~~~kotlin
class DownloadNotesWorker(
    appContext: Context,
    workerParams: WorkerParameters,
    private val downloader: ChangesDownloader
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result = try {
        downloader.downloadPendingPages()
        Result.success()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (http: HttpException) {
        when (http.code()) {
            408, 429 -> Result.retry()
            in 500..599 -> Result.retry()
            401, 403, 410 -> Result.failure()
            else -> Result.failure()
        }
    } catch (network: IOException) {
        Result.retry()
    } catch (changed: ConcurrentCheckpointUpdate) {
        Result.retry()
    } catch (missing: NeedsBootstrapException) {
        Result.failure()
    } catch (badPage: IllegalArgumentException) {
        Result.failure()
    }
}
~~~

**Đây là khung minh họa, không phải Worker hoàn chỉnh có thể tự khởi tạo bằng WorkManager.** Cần cấu hình **WorkerFactory** hoặc Hilt Worker/AssistedInject đúng để cung cấp ChangesDownloader. Với **401/403/410**, trước khi trả failure, tầng ứng dụng phải có cơ chế ghi trạng thái cần đăng nhập, tạm ngừng scope hoặc chạy bootstrap mới; nếu chỉ trả Result.failure rồi không khởi động recovery thì công việc sẽ bị kẹt.

**Mã 429/503 và Retry-After:** WorkManager có backoff nhưng không tự hiểu toàn bộ lịch retry do server yêu cầu. Cần có chiến lược tôn trọng Retry-After nếu API trả về, không liên tục thử HTTP ngay trong vòng lặp.

### Định nghĩa request

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<DownloadNotesWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .setBackoffCriteria(
            BackoffPolicy.EXPONENTIAL,
            30,
            TimeUnit.SECONDS
        )
        .build()

workManager.enqueueUniqueWork(
    "notes-delta-sync-for-current-scope",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Cần import các API AndroidX WorkManager tương ứng và **java.util.concurrent.TimeUnit**. Tên unique work phải được tách theo scope nếu nhiều tài khoản dùng cùng ứng dụng, và work cũ cần được xử lý khi logout.

**NetworkType.CONNECTED** chỉ nói rằng thiết bị có kết nối theo điều kiện hệ thống, không bảo đảm backend thực sự hoạt động. Timeout, retry và phân loại lỗi HTTP vẫn cần thiết.

### KEEP không đồng nghĩa luôn bắt kịp

Giả sử Worker kéo tới **watermark 105**, server phát event **106** khi Worker đang chạy, và app enqueue thêm work cùng tên. Nếu unique work còn hoạt động, **KEEP có thể bỏ request thứ hai**. Worker xử lý đến 105 rồi dừng; 106 sẽ được lấy **ở lần sync tiếp theo**, nhưng cần một trigger:

- App startup/resume theo chính sách.
- FCM data message làm tín hiệu yêu cầu sync.
- Periodic work phù hợp với giới hạn nền.
- Một continuation được lên lịch có kiểm soát khi phát hiện cần chạy tiếp.

**hasMore=false chỉ hoàn thành phạm vi watermark hiện tại**, không chứng minh sẽ không còn event trong tương lai.

### Room phát lại trạng thái cho Compose

Khi trang delta commit vào Room, DAO **Flow** có thể phát state mới. ViewModel ánh xạ sang **UiState**, Compose dùng **collectAsStateWithLifecycle** để hiển thị. Không để Composable tự parse response và lưu cursor; UI nên quan sát **nguồn dữ liệu local** và trạng thái đồng bộ.

## 16. Cursor hết hạn: HTTP 410 và snapshot/reconciliation

Một server có thể chỉ giữ change log trong **30 ngày** theo chính sách minh họa. Thiết bị offline **45 ngày** có cursor cũ không còn replay được. Theo hợp đồng API này, server có thể trả:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/json

{
  "code": "SYNC_CURSOR_EXPIRED",
  "message": "Client needs a new baseline"
}
~~~

**410 chỉ có nghĩa cursor expired nếu API đã định nghĩa như vậy**. Đây không phải nghĩa mặc định của mọi endpoint HTTP 410.

Client cần:

1. Dừng pull bằng cursor cũ, đánh dấu scope cần bootstrap.
2. **Giữ pending local edits/outbox và conflict records**.
3. Xác minh lại account, workspace, quyền đọc và quyền ghi.
4. Yêu cầu một snapshot với **snapshot cut** nhất quán và **deltaStartCursor** đi kèm.
5. Tải toàn bộ snapshot theo trang vào vùng **staging** hoặc cấu trúc hỗ trợ restart.
6. Chỉ khi đủ snapshot mới reconcile dữ liệu server với note local dirty và note không còn trên server.
7. Lưu baseline mới và cursor tương ứng trong một kế hoạch commit bền vững.
8. Lấy các delta phát sinh sau snapshot cut.
9. Tiếp tục xử lý upload outbox theo chính sách conflict.

**Không dùng DELETE FROM notes rồi tải lại một cách mù quáng.** Làm vậy có thể xóa bản nháp offline và ghi chú mới chưa từng upload.

### Nếu crash giữa snapshot nhiều trang

Tải trang đầu rồi xóa dữ liệu cũ ngay có thể làm màn hình chỉ hiển thị nửa dữ liệu sau crash. Một thiết kế tốt lưu **snapshotId, pageCursor và staged records** riêng, chỉ công bố projection mới khi snapshot hoàn chỉnh. Việc swap và merge phải xét khả năng transaction lớn làm chậm thiết bị; có thể dùng staging table và commit cẩn thận.

### Đổi quyền hoặc tài khoản trong lúc tải

Một request của **user-A** có thể trả về sau khi app đã login **user-B**. Không được áp response A vào Room projection của B. Cần đồng thời:

- Bind cursor với session/scope ở server, kiểm tra authorization cho mọi request.
- Check session/scope ở client ngay trước commit.
- Tách checkpoint và entity theo scope nếu dùng chung database.
- Cancel hoặc vô hiệu work cũ theo chính sách khi logout.
- Khi quyền bị thu hồi, ngừng hiển thị và xử lý cache nhạy cảm an toàn.

**Một cursor opaque không phải vé truy cập dữ liệu.** Chữ ký token hợp lệ vẫn không thay thế quyền của session đang gọi API.

## 17. Phân trang cần có tiến độ và giới hạn tài nguyên

Một server có thể có hàng nghìn hoặc hàng triệu sự kiện tồn đọng. Không nên để client giữ toàn bộ response trong RAM rồi mới ghi Room. **Mỗi trang được xác thực, áp transaction và lưu checkpoint**, vì vậy worker có thể tiếp tục sau crash.

### Khi trang không có sự kiện hiển thị

Một số hệ thống có log chứa cả event thuộc dữ liệu mà tài khoản hiện tại không được phép xem. Server có thể trả:

~~~json
{
  "changes": [],
  "nextCursor": "new-opaque-token-after-hidden-events",
  "hasMore": true
}
~~~

Đây có thể là một trang hợp lệ nếu server đã tiến qua một đoạn log và vẫn còn dữ liệu trong snapshot. Ngược lại, nếu **hasMore=true** nhưng **nextCursor giống requestCursor**, vòng lặp tải có thể không bao giờ kết thúc. **validatePage** từ mục 13 chặn trường hợp đó.

**Trang rỗng không phải dấu kết thúc**, trừ khi contract đã quy định cụ thể. Ở thiết kế này, dùng **hasMore** để quyết định có gọi thêm trang không.

### Tránh tải vô hạn trong một Worker

Một batch có thể có hàng trăm nghìn event; dù giới hạn trang là 100, một Worker không nhất thiết có đủ thời gian chạy đến cuối. Vì vậy production có thể:

- Theo dõi số trang và thời gian đã chạy.
- Dừng có kiểm soát sau một ngân sách công việc và lưu trạng thái **needsContinuation** bền vững.
- Lên lịch lượt tiếp theo từ **checkpoint đã commit**.
- Xử lý hết backlog trước khi đánh dấu trạng thái **đã bắt kịp**.
- Dùng số lượng event, bytes và latency để điều chỉnh page size.

**Không trả Result.success rồi quên còn hasMore=true** nếu hệ thống không có trigger nối tiếp. Bất biến “checkpoint mỗi trang” cho phép dừng an toàn nhưng **không tự lên lịch tiếp**.

### Tối ưu không phải là bỏ kiểm tra

Tránh query đắt tiền cho từng event nếu server có thể gộp hoặc client có batch DAO an toàn, nhưng không bỏ kiểm soát version, dirty và scope. Với dữ liệu lớn, cần đo **thời gian transaction, số event, kích thước response, độ trễ mạng, xung đột và tỷ lệ cursor expired** thay vì tối ưu bằng dự đoán.

**Logging:** không ghi access token, raw cursor hoặc body ghi chú riêng tư vào log sản phẩm. Chỉ lưu metric và ID đã được ẩn danh/phê duyệt theo chính sách.

## 18. Kiểm thử hợp đồng API và thuật toán cursor

Kiểm thử cần chứng minh **không bỏ sót, không tạo lại dữ liệu bị xóa, không ghi đè bản local**. Một test chỉ cho thấy màn hình danh sách xuất hiện là chưa đủ.

### Ma trận test độc lập

| Mã | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| S01 | Cursor C100, server có 101–105, limit=2 | Đọc ba trang đến C105 |
| S02 | Server thêm event 106 sau watermark 105 | 106 lấy trong lần pull sau, không bị mất |
| S03 | HTTP tới nhưng app chết trước transaction | Room và cursor còn C100 |
| S04 | DAO lỗi ở event thứ 2 trước commit | Rollback cả event 1 và cursor |
| S05 | App chết ngay sau commit trang 1 | Room có 101–102, cursor C102 |
| S06 | Trang bị gửi lại với UPSERT revision 11 | Apply idempotent |
| S07 | DELETE revision 4 rồi UPSERT revision 3 cũ | Tombstone chặn hồi sinh note |
| S08 | Local note đang dirty, server có UPSERT mới | Giữ local, tạo conflict có thể giải quyết |
| S09 | Trang rỗng, token tiến, hasMore=true | Tiếp tục đúng trang tiếp |
| S10 | Trang rỗng, token không đổi, hasMore=true | Dừng với lỗi contract |
| S11 | Không có thay đổi, hasMore=false, token giữ nguyên | Kết thúc hợp lệ |
| S12 | Cursor thuộc account khác hoặc filter cũ | Server từ chối, client không ghi sai scope |
| S13 | Đổi từ account A sang B trong lúc HTTP bay | Response A không vào projection B |
| S14 | Server trả 410 do retention | Bootstrap/reconcile, giữ pending upload |
| S15 | Server trả 401, 403 | Không retry vô hạn hoặc đọc sai quyền |
| S16 | Server trả 429/5xx/timeout | Retry/backoff, không tiến cursor trước commit |
| S17 | Coroutine bị hủy giữa Room transaction | Rollback trang chưa hoàn tất |
| S18 | Snapshot nhiều trang bị crash | Không công bố baseline chưa đầy đủ |
| S19 | Hai worker cùng đọc C100 | Chỉ một transaction tiến checkpoint, worker kia retry |
| S20 | Server cấp sequence trước commit, commit ngược thứ tự | Server phải sửa order/snapshot, client không thể tự chữa |
| S21 | WorkManager KEEP bỏ qua trigger khi work đang chạy | Lần chạy sau vẫn lấy event mới |
| S22 | Ghi chú bị thu hồi khỏi scope | Ẩn dữ liệu không còn được phép và không reuse cursor sai scope |

Các tình huống là **ca độc lập**; không suy diễn S05 bắt đầu từ trạng thái sau S04.

### Unit test xác thực page token

Hàm **validatePage** là logic Kotlin thuần, có thể test bằng JUnit không cần Android runtime:

~~~kotlin
class ChangePageValidationTest {

    @Test
    fun rejectsNonProgressingCursor() {
        val page = ChangePageDto(
            changes = emptyList(),
            nextCursor = "C100",
            hasMore = true
        )

        assertFailsWith<IllegalArgumentException> {
            validatePage(
                page = page,
                requestCursor = "C100"
            )
        }
    }

    @Test
    fun acceptsEmptyFinalPage() {
        val page = ChangePageDto(
            changes = emptyList(),
            nextCursor = "C100",
            hasMore = false
        )

        validatePage(
            page = page,
            requestCursor = "C100"
        )
    }
}
~~~

Thêm import JUnit **@Test**, **kotlin.test.assertFailsWith** hoặc assertion tương đương, cùng các DTO trong dự án. Test thứ hai làm rõ: **hasMore=false với cursor không đổi là hợp lệ khi không có thay đổi mới**.

### Integration test transaction Room

Tạo một in-memory RoomDatabase, fake NoteChangesApi trả:

~~~text
Given:
  checkpoint = C100
  changes = [
    UPSERT note-42 revision 11,
    DELETE note-7 revision 4
  ]
  nextCursor = C102

Inject:
  DAO ném exception khi áp event thứ hai.

Expected:
  Không commit event đầu tiên.
  Không commit tombstone event thứ hai.
  Cursor vẫn là C100.
  Retry cùng trang có thể thành công.
~~~

Đây là **test scenario**, không phải test code hoàn chỉnh vì cách tạo database và fault injection phụ thuộc dự án. Để chứng minh **atomicity**, cần chạy qua một transaction SQLite thật; một mock chỉ xác nhận “đã gọi checkpoint.upsert” không chứng minh được rollback.

### Test backend về commit-order inversion

Tạo hai transaction:

~~~text
A: được cấp sequence 101 nhưng chưa commit.
B: được cấp sequence 102 và commit trước.
Client: đọc tới 102.
A: commit sau.
~~~

Hợp đồng phải bảo đảm event 101 **không bị bỏ**. Nếu cơ chế backend hiện tại có thể tạo tình huống này, server cần sửa chiến lược log/commit visibility trước khi đưa endpoint delta vào production.

### Test tích hợp với hai thiết bị

1. Thiết bị A đã đồng bộ tới C100 rồi offline.
2. Thiết bị B sửa và xóa ghi chú trên cùng tài khoản.
3. A online, WorkManager kéo delta, Room cập nhật, Compose quan sát Flow.
4. Giết process trước và sau commit để so kết quả.
5. Tạo local dirty trên A trước khi kéo UPSERT từ B để thử conflict.
6. Thử logout/switch account khi request đang xử lý.
7. Đo số trang, dữ liệu và trạng thái sync; không chỉ nhìn danh sách cuối cùng.

## 19. Bài thực hành: đồng bộ các sự kiện chưa nhận từ C100

### Dữ kiện

Ứng dụng ghi chú Android có Room, WorkManager và một API server bảo đảm thứ tự sự kiện **theo commit visibility**. Máy Android đang giữ checkpoint tượng trưng **C100**. Server có log:

| Sequence | Note | Operation | Revision | Mô tả |
|---:|---|---|---:|---|
| 101 | note-42 | UPSERT | 11 | Đổi tiêu đề thành “Kotlin Flow” |
| 102 | note-7 | DELETE | 4 | Xóa note-7 |
| 103 | note-9 | UPSERT | 2 | Tạo note-9 |
| 104 | note-21 | UPSERT | 8 | Đổi nội dung note-21 |
| 105 | note-42 | UPSERT | 12 | Sửa note-42 thêm lần nữa |

Server chọn **high-watermark=105** tại request trang đầu. Giới hạn **limit=2**. Trong khi A đang tải, server ghi thêm event **106**.

### Yêu cầu bài thực hành

1. Thiết kế schema JSON cho request và response có **cursor**, **limit**, **changes**, **nextCursor**, **hasMore**.
2. Chỉ ra ba trang delta cần tải trong đợt watermark 105.
3. Nêu checkpoint sau khi transaction của mỗi trang commit.
4. Giải thích vì sao event 106 được đọc trong lần đồng bộ tiếp theo.
5. Thiết kế bảng **NoteEntity**, **SyncCheckpointEntity** và **SyncConflictEntity** phục vụ Room.
6. Viết pseudocode hoặc Kotlin về việc áp trang và lưu cursor cùng transaction.
7. Giả sử process chết **sau khi áp event 101 nhưng trước commit**. Checkpoint sau restart là gì?
8. Giả sử process chết **sau khi commit trang 101–102**. Checkpoint sau restart là gì?
9. Nếu note-42 đang dirty vì sửa offline, nêu cách tránh overwrite bởi revision 12.
10. Nếu client nhận DELETE note-7 revision 4 rồi lại nhận UPSERT revision 3, điều gì ngăn ghi chú hồi sinh?
11. Nếu server trả **410 SYNC_CURSOR_EXPIRED**, mô tả bootstrap an toàn.
12. Nếu đổi account khi HTTP còn chạy, nêu biện pháp ở cả server và client.
13. Đề xuất một test server chứng minh không có lỗi commit-order inversion.

### Tự đối chiếu

| Trang | Changes | nextCursor tượng trưng | hasMore | Sau commit |
|---|---|---|---|---|
| 1 | 101, 102 | C102, watermark 105 | true | C102 |
| 2 | 103, 104 | C104, watermark 105 | true | C104 |
| 3 | 105 | C105, watermark 105 | false | C105 |

**C100/C102/C104/C105 chỉ là ký hiệu để giải thích tiến độ**, không phải gợi ý rằng client được tự tạo token bằng cách cộng sequence. Trong API thật, server phát opaque cursor và client lưu nguyên giá trị.

**Hai tình huống lỗi độc lập:**

- **Chết trước commit trang 1:** Room rollback; checkpoint còn **C100**; retry lấy lại 101–102.
- **Chết sau commit trang 1:** Room đã có 101–102 và checkpoint **C102**; tiếp tục ở 103–104.

Đối với **local dirty**, chính sách cần giữ bản sửa local, ghi conflict bền vững hoặc áp chiến lược merge có điều kiện. Không có quyền xóa bản nháp chỉ vì server có revision mới. Đối với **DELETE**, cần giữ tombstone/revision để chống UPSERT cũ.

**Event 106:** không nằm trong đợt snapshot watermark 105, nhưng lần pull kế tiếp từ C105 phải đọc được. Nếu trigger KEEP bị bỏ, cần cơ chế gọi lại theo chính sách; không tuyên bố event đã được nhận chỉ vì Worker hiện tại kết thúc.

### Câu hỏi tự kiểm

1. Vì sao cursor và dữ liệu phải ở cùng Room transaction?
2. Trang rỗng nhưng hasMore=true có nhất thiết là kết thúc không?
3. Vì sao updatedAt từ đồng hồ thiết bị không đủ để làm cursor?
4. Vì sao backend phải bảo đảm commit order, không chỉ tăng sequence?
5. Vì sao DELETE cần tombstone với revision?
6. Nếu local dirty, download cursor có nghĩa upload đã thành công không?
7. Server trả 410 thì có nên xóa toàn bộ local Room không?
8. Cursor cũ của account A có được dùng cho B nếu đã login B không?
9. 429 với Retry-After có nên retry liên tục trong vòng lặp không?
10. Nếu conflict chỉ giữ remoteRevision mà không giữ payload, cần điều kiện bổ sung gì?

**Gợi ý:** transaction ngăn tiến cursor trước khi áp thay đổi; hasMore quyết định tiếp tục; đồng hồ có thể lệch/late commit; log cần visibility order; tombstone ngăn resurrection; pull và upload riêng; bootstrap phải giữ pending; server kiểm scope; scheduler tôn trọng backoff; conflict phải có API fetch remote state hoặc lưu payload phù hợp.

## 20. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Hướng xử lý |
|---|---|---|
| Dùng timestamp thiết bị làm cursor | Event trùng thời gian/late commit bị bỏ sót | Server cấp opaque cursor theo log ổn định |
| Cấp sequence trước commit mà không xét visibility | Event đến muộn nằm sau cursor đã vượt | Commit-ordered change log/snapshot đúng |
| Chỉ trả các row đang tồn tại, không có DELETE | Ghi chú xóa vẫn hiện cục bộ | Tombstone hoặc REMOVE_FROM_SCOPE |
| Lưu cursor trước data | Crash làm mất event chưa áp | Room transaction atomic |
| Room data và DataStore cursor ghi độc lập | Hai kho lệch sau crash | Cùng store/transaction hoặc recovery protocol |
| Mọi response đều ghi đè dirty local | Mất thay đổi offline | Outbox/conflict policy |
| DELETE xóa vật lý cả revision | UPSERT cũ có thể hồi sinh note | Giữ tombstone/revision an toàn |
| Coi trang empty là hết | Bỏ trang sau do filter | hasMore + nextCursor |
| hasMore=true nhưng token không tiến | Infinite loop trong Worker | Validate và dừng |
| Dùng cursor sai account/filter | Lẫn dữ liệu hoặc bỏ thay đổi | Ràng buộc scope server/client |
| Tin opaque token là quyền đọc | Lộ dữ liệu khi token bị chia sẻ | Auth và authorization theo session |
| 410 retry cùng cursor mãi | Không thể phục hồi do log retention | Snapshot bootstrap/reconcile |
| Reset bằng DELETE FROM notes | Mất local pending | Staging, merge, phân loại dirty |
| Worker KEEP được coi là luôn cập nhật | Event mới sau watermark chờ mãi | Trigger tiếp theo |
| Trả success khi backlog vẫn còn và không enqueue lại | Bỏ dở sync | Persist continuation |
| Không kiểm tra transaction crash | Khó phát hiện mất event | Fault injection và kiểm thử rollback |
| Test chỉ bằng một thiết bị có mạng | Không thấy conflict/offline | Hai thiết bị và tình huống mất mạng |
| Ghi raw cursor/token/nội dung note vào log | Rủi ro riêng tư | Telemetry tối thiểu theo chính sách |

## 21. Checklist nghiệm thu

- [ ] Server có cơ chế event log/snapshot không bỏ sót **late commit**.
- [ ] Cursor là opaque token do server cấp; không được tự tạo bằng timestamp client.
- [ ] Cursor gắn đúng tài khoản/workspace/filter/phiên bản contract.
- [ ] Request có limit và xác thực; response có changes, nextCursor, hasMore.
- [ ] High-watermark hoặc snapshot boundary bảo đảm phân trang nhất quán.
- [ ] Có UPSERT, DELETE/tombstone và quy tắc revoke khỏi scope nếu cần.
- [ ] Trang rỗng được xử lý theo hasMore và token phải tiến khi còn trang.
- [ ] Mọi event được validate, không bỏ qua operation lạ rồi vẫn tiến cursor.
- [ ] Áp thay đổi và lưu nextCursor **trong cùng transaction Room**.
- [ ] Crash/cancellation không làm cursor của trang chưa commit bị lưu.
- [ ] Retry idempotent nhờ serverRevision/tombstone/conflict policy.
- [ ] Pending local dirty được giữ và upload outbox quản lý riêng.
- [ ] Cursor quá hạn có quy trình bootstrap/reconcile không mất bản nháp.
- [ ] Client không áp response scope cũ vào database của account mới.
- [ ] WorkManager có network constraint, retry/backoff và continuation.
- [ ] ViewModel/StateFlow/Compose quan sát Room, không trực tiếp suy dữ liệu từ HTTP response.
- [ ] Có test trang rỗng, 410, 429, retry, crash trước/sau commit, concurrent sync.
- [ ] Có test backend về commit-order inversion và snapshot consistency.
- [ ] Không ghi cursor, access token hoặc nội dung riêng tư vào log không kiểm soát.
- [ ] Đã thử trên Emulator/thiết bị ở điều kiện mất mạng và sau process recreation.

## 22. Tổng kết

Một **con trỏ đồng bộ** là hợp đồng giữa server và client về **vị trí trong dòng thay đổi đã được xử lý bền vững**. Để lấy những thay đổi chưa nhận, API phải có **cursor, limit, nextCursor, hasMore**, cung cấp cả **UPSERT** và **DELETE/tombstone** với thứ tự ổn định. **High-watermark** giúp mỗi đợt phân trang có phạm vi nhất quán, nhưng chỉ đúng nếu server bảo đảm thứ tự theo **commit visibility**.

Phía Android, quy tắc then chốt là **áp toàn bộ thay đổi trong một trang và lưu cursor cùng transaction Room**. Nếu crash trước commit thì replay từ cursor cũ; nếu đã commit thì tiếp tục từ cursor mới. **serverRevision/tombstone** làm retry idempotent; **dirty/outbox/conflict** bảo vệ sửa đổi offline; **WorkManager** tổ chức tải theo mạng và retry; **ViewModel/StateFlow/Compose** quan sát dữ liệu bền vững từ Room.

Những tình huống cần được chứng minh bằng test gồm **commit ngược thứ tự, trang rỗng, lỗi mạng, DELETE, local dirty, cursor hết hạn, chuyển tài khoản và sự kiện xuất hiện sau watermark**. Thiết kế có thể coi là đáng tin khi **không bỏ sót thay đổi, không làm mất sửa đổi của người dùng và không cấp quyền truy cập chỉ vì có cursor cũ**.

### Tài liệu tham khảo

- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — RoomDatabase.withTransaction](https://developer.android.com/reference/kotlin/androidx/room/RoomDatabase)
- [Android Developers — WorkManager: define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — WorkManager: manage unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Now in Android sample](https://github.com/android/nowinandroid)
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)





