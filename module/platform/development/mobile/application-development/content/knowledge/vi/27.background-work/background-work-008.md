# Thiết kế tác vụ ngắn, có thể tiếp tục và có thể chạy lại an toàn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **tác vụ ngắn có giới hạn** (*bounded unit of work*), **tác vụ có thể tiếp tục** (*resumable work*) và **tác vụ chạy lại an toàn** (*retry-safe work*); hiểu vì sao ba tính chất này bổ sung cho nhau nhưng không đồng nghĩa.
2. Chia một quá trình xử lý dài thành các **lô nhỏ có checkpoint bền**, xác định giới hạn theo số mục, bytes, thời gian và tài nguyên; không giả định một lần được chạy nền sẽ hoàn tất mọi việc.
3. Thiết kế trạng thái **PENDING → CLAIMED/IN_FLIGHT → ACKED**, cùng **RETRY_WAIT, NEEDS_ACTION, CANCELLED**, quy tắc chuyển trạng thái, **lease/attempt token** và recovery khi process bị kill.
4. Tách **trạng thái của scheduler** khỏi **sự thật nghiệp vụ**: WorkManager/BGTaskScheduler có thể yêu cầu chạy hoặc dừng, trong khi SQLite/Room/Core Data và file bền lưu dữ liệu cần tiếp tục.
5. Áp dụng **operation ID ổn định, payload bất biến, idempotency phía server**, tránh gửi trùng biên nhận, thanh toán, ảnh và lệnh có tác dụng phụ dù một bước chạy nhiều lần hoặc ACK bị mất.
6. Cài đặt ví dụ Kotlin với `CoroutineWorker`, Room/outbox, kiểm cancellation giữa các mục, retry có backoff và đánh dấu ACK theo giao dịch ngắn; định hướng triển khai tương đương trên iOS với `BGTaskScheduler`/background `URLSession`.
7. Phân loại lỗi **tạm thời, cần đối soát, cần người dùng xử lý và không thể tự sửa**, bảo vệ account/tenant scope và quyền truy cập tệp khi worker chạy muộn.
8. Đánh giá các race: nhiều worker claim một record, worker cũ hoàn thành muộn, nguồn file bị xóa, timeout sau server commit, logout giữa upload, cập nhật bản ghi trong khi retry.
9. Xây **kiểm thử có tiêm lỗi (fault injection)** và ma trận Android/iOS thực tế để chứng minh không mất dữ liệu/không nhân đôi tác dụng phụ, thay vì chỉ kiểm worker trả `success`.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS cần xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, SDK gốc và các tác vụ nền trong điều kiện hệ điều hành không bảo đảm chạy liên tục. Bài thuộc chương **Tác vụ nền** và đặt câu hỏi thiết kế rất cụ thể: **khi hệ điều hành cho một khoảng thực thi ngắn rồi có thể thu hồi, làm sao vẫn hoàn thành được công việc trong nhiều lần và không gây side effect trùng?**

**Ý chính:** *Đừng thiết kế một tác vụ nền như một hàm lớn “chạy đến khi xong”. Hãy coi mỗi lần được chạy là một cơ hội xử lý một phần nhỏ của một ý định nghiệp vụ đã lưu bền.* Phần nào đã xác nhận được thì đánh dấu bền; phần nào chưa biết kết quả phải được **đối soát hoặc chạy lại bằng cùng danh tính thao tác**, không lặng lẽ tạo giao dịch mới.

## 1. Tình huống mở đầu: 120 biên nhận cần đồng bộ khi app nền

Ứng dụng giao hàng nhận **120 biên nhận** khi điện thoại mất mạng. Mỗi biên nhận có một số trường dữ liệu nhỏ và có thể có ảnh đính kèm đã được ứng dụng import vào vùng lưu bền. Nhân viên bấm **“Đồng bộ khi có mạng”**, khóa điện thoại; vài phút sau mạng trở lại.

Các giả định **chỉ dành cho ví dụ trong bài**:

- Mỗi biên nhận có `receiptId` và một **`operationId` bất biến** được tạo khi người dùng xác nhận.
- Mỗi bản upload đã chuẩn bị có **file path bền + checksum/hash + phiên bản payload** trong DB.
- Android có thể dùng WorkManager; iOS có thể dùng cơ chế background transfer hoặc background task tương ứng, nhưng **không bên nào bảo đảm được chạy vô hạn**.
- Một lần được cấp cơ hội chạy sẽ thử tối đa **10 biên nhận** hoặc dừng sớm khi gần hết **ngân sách thời gian nội bộ 20 giây**, tùy điều kiện nào đến trước. **20 giây là policy minh họa do ứng dụng tự đặt, không phải hạn mức cố định của Android/iOS**.
- Backend hỗ trợ API idempotent theo tenant/operation ID và trả receipt khi gặp lại cùng request.

Một quá trình gửi cả 120 biên nhận có thể cần **12 lô nếu mỗi lô xử lý đủ 10 mục**; trên thực tế có thể cần nhiều hơn vì từng lô có lỗi, cỡ file khác nhau, chính sách backoff hoặc bị dừng sớm.

### 1.1. Phản mẫu: một hàm lớn giữ tất cả trong RAM

```text
fun syncEverything():
    rows = loadAll120Receipts()
    for each row:
        upload(row)
    markAllSynced()

Vấn đề:
  - App/process bị kill ở mục thứ 87.
  - Server đã nhận 86 mục, local chưa kịp mark ACK từng mục.
  - Lần sau đọc lại 120 mục và gửi trùng.
  - Nếu user logout giữa chừng, callback có thể ghi sai tenant.
```

Nếu server không hỗ trợ idempotency, một callback upload **đã được gửi đi** mà client không nhận ACK có thể tạo bản ghi thứ hai khi gửi lại. Nếu app chỉ lưu một con trỏ `currentIndex=87` trong RAM, tiến độ đó mất khi process chết. Nếu app mark tất cả ở cuối, cả 86 mục đã thành công cũng không có bằng chứng cục bộ từng mục.

### 1.2. Mẫu đúng: chia lô và xác nhận từng operation

```mermaid
flowchart TD
    A["Local DB: 120 immutable operations"] --> B["Scheduler cấp cơ hội thực thi"]
    B --> C["Claim lô nhỏ đủ điều kiện"]
    C --> D["Kiểm account/permission/file/hash"]
    D --> E["Gửi từng operation bằng idempotency key ổn định"]
    E --> F{"Kết quả đã biết?"}
    F -->|Server ACK| G["DB transaction: mark ACKED"]
    F -->|Lỗi tạm/unknown| H["Persist RETRY_WAIT/UNKNOWN"]
    F -->|Không tự khôi phục| I["Persist NEEDS_ACTION"]
    G --> J{"Còn thời gian và mục hợp lệ?"}
    H --> J
    I --> J
    J -->|Có| C
    J -->|Không| K["Trả quyền điều khiển; tạo cơ hội chạy tiếp nếu cần"]
```

**Lô không phải giao dịch khổng lồ:** một lô có 10 items, nhưng mỗi item được chốt trạng thái **riêng** và độc lập với HTTP requests khác. Nếu worker dừng ở item 7, các item 1–6 đã ghi ACK không bị gửi như những operation mới; item đang dang dở có thể được claim lại sau lease timeout.

### 1.3. Ba tiêu chí nghiệm thu ngay từ đầu

1. **Ngắn:** mỗi lần chạy có giới hạn rõ, không chiếm CPU/radio/network vô hạn khi OS cấp một khoảng thực thi.
2. **Có thể tiếp tục:** sau process death, app tìm được item nào đã ACK, item nào đang chờ và file nào còn cần gửi mà không phụ thuộc biến RAM.
3. **Chạy lại an toàn:** nếu item 7 đã được server commit nhưng ACK mất, lần sau gửi lại **cùng operation ID và cùng payload** sẽ nhận lại kết quả cũ, không tạo một biên nhận thứ hai.

## 2. Ba khái niệm cần tách bạch

| Thuộc tính | Câu hỏi quyết định | Cơ chế điển hình | Không được suy ra |
| --- | --- | --- | --- |
| **Ngắn/bounded** | Một lần chạy có biết lúc nào dừng và nhường tài nguyên không? | Giới hạn số mục/bytes/deadline, cancel check, không lock dài. | Bản thân công việc tổng thể phải hoàn thành trong một lần. |
| **Có thể tiếp tục/resumable** | Sau app bị kill, hệ thống biết phần nào đã hoàn tất chưa? | DB checkpoint, state/lease, file bền, recovery. | Mọi request chưa nhận ACK đều chưa được server thực hiện. |
| **Chạy lại an toàn/retry-safe** | Nếu cùng bước thực thi lần nữa, có tạo side effect sai/trùng không? | Stable operation ID, immutable payload, server idempotency, conditional writes. | Bước sẽ chỉ chạy một lần hoặc scheduler bảo đảm exactly-once. |

### 2.1. Một tác vụ có thể ngắn nhưng không resumable

Đọc 10 ảnh, tạo thumbnails trong RAM rồi app bị kill trước khi ghi DB/file: việc xử lý tương đối ngắn nhưng **không có checkpoint**, phải làm lại từ nguồn. Điều đó có thể chấp nhận nếu ảnh nguồn còn bền và việc tạo thumbnail là **pure deterministic transform**. Nhưng nếu nguồn chỉ là picker URL tạm đã hết quyền, tác vụ không thể tự tiếp tục.

### 2.2. Resumable nhưng không retry-safe

App lưu `lastSentIndex=50`. Upload mục 51 đã tới server, ACK bị mất; app giữ con trỏ 50 và sau đó gửi mục 51 lần nữa dưới ID mới. App có checkpoint nhưng **không có bảo đảm chống side effect lặp**. Vì vậy chỉ nhớ “đã đến dòng nào” không đủ với POST tạo dữ liệu, lệnh in, thanh toán hoặc cập nhật kho.

### 2.3. Retry-safe nhưng không ngắn

Một worker có API idempotent hoàn hảo nhưng gửi 500.000 mục trong một vòng lặp dài hàng giờ. Không có giới hạn lô/tài nguyên, tác vụ có thể bị OS stop giữa chừng, dùng quá pin/mạng hoặc làm các loại công việc khác đói tài nguyên. Idempotency cứu dữ liệu trùng, **không cứu thiết kế sử dụng tài nguyên không hợp lý**.

### 2.4. “At least once” khác “exactly once”

Trong thực tế, scheduler/worker/network có thể **thử một operation nhiều lần**; gọi đúng một lần ở phía client không thể xác nhận side effect remote chỉ xảy ra một lần khi response bị mất. Kiến trúc thường nhắm đến:

- **At-least-once attempts:** có thể gửi lại khi còn work và OS cho phép.
- **Idempotent effect:** server bảo vệ một kết quả nghiệp vụ cho cùng operation key/payload.
- **Durable result tracking:** client đánh dấu ACK theo giao dịch bền khi đã có chứng cứ.

Không hứa “exactly once end-to-end” chỉ vì WorkManager request có từ **OneTime** hoặc iOS task callback được gọi một lần.

## 3. Nhận diện việc phù hợp: scheduler không phải logic nghiệp vụ

### 3.1. Chọn cơ chế theo nhu cầu

| Nhu cầu | Cơ chế đánh giá | Lý do |
| --- | --- | --- |
| Màn hình lọc 20 dòng và cần kết quả ngay. | Coroutine/Task gắn UI lifecycle. | Không cần durable background scheduler. |
| Ghi biên nhận cục bộ khi người dùng nhấn Xác nhận. | Local DB transaction ngay trong luồng tương tác phù hợp. | Không trì hoãn điểm commit mà UI đã hứa. |
| Upload biên nhận sau khi mất mạng, có thể chờ. | Android **WorkManager**, iOS **background URLSession/BGTaskScheduler** theo loại tác vụ. | Cần công việc bền, có retry theo điều kiện OS. |
| Tạo thumbnails từ file đã lưu, có thể làm lại. | WorkManager/BGTask theo điều kiện nếu cần bền; hoặc coroutine/Task nếu chỉ phục vụ UI. | Pure transform dễ retry, nhưng thời điểm không cần chính xác. |
| Nhắc chuông đúng giờ theo chức năng hệ thống. | API alarm/notification đúng chính sách. | Background work định kỳ không là đồng hồ chính xác. |
| Lấy GPS, đọc microphone hoặc stream Bluetooth liên tục. | API sensor/specialized background mode/FGS nếu được phép. | Scheduler không cấp thêm quyền hoặc bảo đảm callback liên tục. |
| Upload do người dùng khởi tạo, kéo dài và phải theo dõi. | Cân nhắc foreground/system transfer APIs theo Android/iOS version. | Long-running transfer có chính sách riêng, không tự ép vào short worker. |
| Thanh toán tạo giao dịch có side effect. | Backend transaction/idempotency + domain workflow; worker chỉ chuyển tải ý định. | Scheduler không quyết định tiền bị trừ bao nhiêu lần. |

WorkManager là **Android scheduling adapter**, không phải nơi dữ liệu nghiệp vụ sống. iOS dùng các API khác, nhưng cả hai nên chia sẻ một **hợp đồng domain** gồm operation ID, checkpoint và retry policy.

### 3.2. “Ngắn” nghĩa là ngắn theo ngân sách sản phẩm

Không chọn một con số “mọi Android worker chỉ chạy đúng 10 phút” rồi coi đó là thời lượng ứng dụng được phép dùng trong mọi OS/target. Có những giới hạn khác nhau giữa normal/expedited/long-running jobs, Doze, quotas và background execution. Thiết kế bền:

1. Đặt **ngân sách mềm** do ứng dụng kiểm soát, thường thấp hơn mức hệ điều hành có thể thu hồi trong điều kiện xấu.
2. Dừng tại **ranh giới một item/chunk** hợp lệ nếu gần hết ngân sách.
3. Lưu ACK/checkpoint trước khi nhường lượt.
4. Để scheduler tạo cơ hội chạy tiếp khi điều kiện cho phép.
5. Chấp nhận OS vẫn có thể dừng **bất kỳ lúc nào**, kể cả giữa request.

Trong ví dụ, 20 giây không phải SLA. Nếu network request đơn lẻ mất 30 giây và không được hủy, policy “mỗi lần chỉ 20 giây” sẽ bị phá; cần **timeout hợp lý, API chunking và cancellation**.

### 3.3. Một câu hỏi lọc thiết kế

Hãy hỏi: **“Nếu dòng code kế tiếp không bao giờ chạy, hệ thống vẫn biết phải làm gì không?”** Nếu câu trả lời là “không, vì biến `i` trong loop chứa toàn bộ tiến độ”, tác vụ chưa có khả năng tiếp tục đáng tin.

## 4. Thiết kế đơn vị công việc nhỏ (unit of work)

### 4.1. Chọn biên của một operation

Một operation cần có:

- **Identity**: `operationId` ổn định xuyên nhiều lần chạy.
- **Owner scope**: account/tenant và quyền truy cập.
- **Immutable payload**: snapshot fields và file/hash đã xác nhận.
- **Effect**: điều mà server hoặc thiết bị sẽ thực hiện.
- **Completion proof**: ACK/receipt hoặc trạng thái kiểm chứng khác.
- **Recovery rule**: nếu kết quả chưa rõ thì query/retry thế nào?

Ví dụ **gửi biên nhận** có thể là một operation. Nếu biên nhận phải gửi 5 ảnh, có thể lựa chọn **upload từng asset với ID riêng trước rồi tạo receipt tham chiếu assets**, hoặc dùng API upload một giao dịch gói nếu backend hỗ trợ. **Không phụ thuộc vào thứ tự ngẫu nhiên của thread** để bảo đảm ảnh và receipt đã được liên kết đúng.

### 4.2. Chia theo item và theo chunk

| Tầng chia | Ví dụ | Khi nào dùng |
| --- | --- | --- |
| Theo **item** | Một receipt/outbox row. | Các items độc lập, ACK từng mục. |
| Theo **batch** | Tối đa 10 receipts/lần chạy. | Giảm scheduler overhead, có giới hạn fairness. |
| Theo **chunk** | Một ảnh 40 MiB upload trong các block có protocol resume. | Một item quá lớn để gửi trọn trong execution window. |
| Theo **stage/DAG** | Stage ảnh → verify → upload asset → finalize receipt. | Có dependency và recovery điểm giữa. |

**Không tự chia binary file thành các HTTP POST tùy ý** rồi hứa resume: cần **server protocol** hỗ trợ upload session/offset/chunk IDs, kiểm tổng hash và finalize đúng một lần. Nếu server chỉ nhận multipart POST toàn file, client không thể tiếp tục từ byte N một cách an toàn sau khi TCP request bị dừng.

### 4.3. Ví dụ kế hoạch xử lý 120 mục

```text
Total: 120 receipt operations.
Policy: max 10 items or 20 seconds per slice.

Slice #1:
  claim OP-001..OP-010
  ACK OP-001..OP-008
  OP-009 timeout (unknown)
  OP-010 not started => remain eligible

Slice #2:
  claim other eligible operations, respect retryAt for OP-009
  persist each ACK immediately

After n slices:
  no eligible records now => stop, defer until retryAt/new event
  some records NEEDS_ACTION => prompt in UI; no blind retry
```

Mặc dù mục tiêu là 10 items/lần, một timeout ở mục 9 có thể làm slice dừng sớm. **Không yêu cầu xử lý đủ 10 mục để được commit kết quả**; mỗi item đã hoàn thành phải được ghi nhận.

### 4.4. Ngân sách nhiều chiều

Một bộ giới hạn thực tế có thể là:

```text
maxItemsPerSlice    = 10       // Ví dụ.
maxWallTime         = 20 s     // Soft budget, not OS guarantee.
maxInFlightRequests = 1..2     // Tùy backend/load/phone.
maxBytesPerSlice    = 8 MiB    // Cho phép giảm pin/network.
perRequestTimeout   = 8 s      // Phải có recovery khi kết quả unknown.
maxMemory           = bounded // Stream file; không load mọi ảnh vào RAM.
```

Các giá trị trên **chỉ là dữ kiện minh họa**. Nếu một file 40 MiB còn phải upload, không nên để `maxBytesPerSlice=8 MiB` khiến nó **vĩnh viễn không đủ điều kiện**. Cần exception có kiểm soát, protocol chia chunk hoặc một transfer API phù hợp.

### 4.5. Không tách quá nhỏ tới mức mất tính nhất quán

Nếu một command nghiệp vụ là “giảm tồn kho 3 đơn vị và tạo phiếu”, tách thành hai requests không idempotent rồi retry từng phần có thể dẫn đến trừ kho hai lần. Chọn **ranh giới side effect được backend hỗ trợ bằng giao dịch/conditional update**. Scheduler slice là ranh giới sử dụng tài nguyên, **không mặc nhiên là ranh giới nghiệp vụ atomic**.

## 5. Checkpoint bền: lưu “đã xác nhận gì”, không chỉ “đã thử đến đâu”

### 5.1. Con trỏ RAM không phải checkpoint

```text
BAD:
  var lastSentIndex = 55
  fun onStop() { ... }      // Hy vọng luôn được gọi.

GOOD:
  Outbox row OP-055 = ACKED with serverReceiptId.
  Outbox row OP-056 = RETRY_WAIT, same payloadHash.
  Outbox row OP-057 = PENDING.
```

OS có thể kill process mà không gọi callback dọn dẹp cuối. **Đừng để trạng thái quan trọng chỉ được flush trong `onStop()`, `deinit` hoặc `finally`**. Checkpoint khi có kết quả có nghĩa và ở ranh giới giao dịch ngắn.

### 5.2. Checkpoint phải diễn tả bằng chứng

| Trường | Dùng cho | Không được dùng thay |
| --- | --- | --- |
| `operationId` | Idempotency/buộc cùng ý định. | Credential bảo mật. |
| `payloadHash` | Kiểm payload không đổi sau khi được chốt. | Operation identity hoặc chữ ký chống gian lận. |
| `state` | PENDING/IN_FLIGHT/ACKED/RETRY_WAIT... | Toàn bộ lịch sử audit nếu cần chứng cứ pháp lý. |
| `serverReceiptId` | Bằng chứng từ server cho operation đã commit. | Bằng chứng một file local đã được ghi bền. |
| `leaseToken` | Phát hiện callback cũ/worker khác cùng claim. | Server-side idempotency. |
| `nextRetryAt` | Chính sách lùi một item đến khi đủ điều kiện. | Exact scheduler wakeup time. |
| `lastAckedChunk` | Tiếp tục upload nếu server xác nhận chunk theo protocol. | Một byte offset client đoán từ progress bar. |

### 5.3. Hai loại tiến độ

1. **Tiến độ hiển thị:** đã xử lý khoảng 60%, dùng làm UX/telemetry, có thể reset giữa worker attempts.
2. **Checkpoint bền:** các operation/chunk thực sự có ACK và được ghi trong DB. Đây là dữ liệu phục hồi sau crash.

Ví dụ thanh tiến trình hiển thị “80% bytes đã gửi” không khẳng định server đã **commit** 80% một file upload không hỗ trợ resume. Với API có upload session, cần kiểm **server-confirmed offset/part receipt** thay vì ước tính của socket.

### 5.4. Quy tắc checkpoint đúng chỗ

- Persist payload/operation trước khi bắt đầu một side effect.
- Persist ACK ngay sau khi nhận kết quả phù hợp và trước khi chuyển sang item tiếp theo.
- Không giữ một transaction DB mở trong lúc gọi HTTP/network.
- Nếu chưa rõ kết quả, giữ **UNKNOWN/RETRY_WAIT**, không chuyển thẳng ACKED hoặc tạo operation mới.
- Nếu tài khoản/permission/nguồn file sai, chuyển **NEEDS_ACTION** hoặc trạng thái domain phù hợp thay vì retry vô hạn.

## 6. State machine và bất biến để tiếp tục sau gián đoạn

### 6.1. Những trạng thái tối thiểu

```mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo operation trong DB
    PENDING --> IN_FLIGHT: Claim lease hợp lệ
    RETRY_WAIT --> IN_FLIGHT: RetryAt đã đến; claim lease
    IN_FLIGHT --> ACKED: Server receipt được xác nhận
    IN_FLIGHT --> RETRY_WAIT: Temporary failure / unknown outcome
    IN_FLIGHT --> NEEDS_ACTION: Quyền hoặc payload không hợp lệ
    IN_FLIGHT --> PENDING: Lease expired; đủ điều kiện claim lại
    PENDING --> CANCELLED: User hủy trước side effect theo policy
    RETRY_WAIT --> CANCELLED: User hủy theo policy
    NEEDS_ACTION --> PENDING: User sửa / tạo revision hợp lệ
    ACKED --> [*]
    CANCELLED --> [*]
```

Sơ đồ là mô hình **domain** chứ không phải enum `WorkInfo.State` của WorkManager. Trong ứng dụng thật:

- `IN_FLIGHT` có thể có outcome chưa xác định khi worker chết; lease hết hạn cho phép claim lại, **không chứng minh server chưa nhận**.
- `NEEDS_ACTION → PENDING` chỉ phù hợp khi sửa lỗi không thay ý định đã commit; nếu nội dung đã gửi được thay đổi, nên tạo **payload revision/operation mới** theo hợp đồng.
- `CANCELLED` không tự rollback request đã tới server. Nếu hệ thống hỗ trợ thu hồi, đó là **compensating operation** riêng.
- `ACKED` phải gắn chứng cứ phản hồi server và tenant/operation cụ thể; không chỉ “TCP socket write returned”.

### 6.2. Bất biến nên được kiểm bằng code/DB

| Bất biến | Vì sao |
| --- | --- |
| Mỗi `operationId` thuộc đúng một tenant và một payload fingerprint đã chốt. | Không lấy operation của A gửi dưới B, không mutate payload khi retry. |
| Chỉ owner có **leaseToken hiện hành** được cập nhật outcome của attempt tương ứng. | Callback cũ không ghi đè worker mới. |
| `ACKED` là terminal cho operation đó; không tự chuyển ngược sang PENDING. | Không gửi lại như ý định mới sau khi đã xác nhận. |
| Retry giữ operation ID, cùng payload/revision, đúng server endpoint. | Server idempotency có thể đối soát hiệu ứng. |
| Failed/unknown item không chặn vô hạn các items độc lập phía sau. | Tránh starvation của toàn outbox. |
| `nextRetryAt` và lease expiry dùng clock được chuẩn hóa, có xử lý clock drift/reboot. | Tránh job kẹt hoặc retry storm. |
| Work completion không đồng nghĩa business completion. | UI/report phải dựa DB ACK. |

Nếu cần audit pháp lý, nên lưu **operation event log** riêng với snapshot state hiện tại. Không đổi enum nhiều lần rồi coi nó là lịch sử đầy đủ của những gì từng xảy ra.

### 6.3. Phân biệt lease timeout và network timeout

```text
networkTimeout: request không có response trong giới hạn client
leaseExpiresAt: thời điểm worker khác có thể claim lại item
nextRetryAt: thời điểm policy cho phép bắt đầu attempt mới
businessDeadline: thời hạn do backend/domain quyết định
```

Các thời điểm này có **ý nghĩa khác nhau**. Một network timeout 8 giây không tự nói rằng server đã hủy request. Một lease 60 giây không nên là “business order expires in 60 seconds”. Khi đồng hồ hệ thống bị chỉnh, cần sử dụng deadline/clock hợp lý và reconciliation an toàn; **không dùng wall clock client để chứng minh quyền giao dịch server**.

## 7. Schema bền cho operation, attachment và checkpoint

### 7.1. Mô hình dữ liệu khái niệm

```text
BusinessRecord:
  recordId           stable UUID
  tenantId           account/warehouse scope
  businessRevision   integer
  locallyCommittedAt timestamp
  state              SAVED_LOCALLY | SYNCED | NEEDS_ACTION

OutboxOperation:
  operationId        stable UUID, unique within scope
  tenantId           immutable
  recordId           reference to immutable snapshot
  operationType      SUBMIT_RECEIPT | UPLOAD_ASSET | ...
  payloadVersion     integer
  payloadSha256      hash of canonical payload bytes/contract
  payloadFileRef?    app-private durable file path/reference
  state              PENDING | IN_FLIGHT | RETRY_WAIT | ACKED | NEEDS_ACTION
  attemptCount       integer
  nextRetryAtUtc?    timestamp
  leaseToken?        opaque per-claim token
  leaseExpiresAtUtc? timestamp
  serverReceiptId?   returned by backend
  lastErrorCode?     redacted diagnostic
  createdAtUtc       timestamp
  updatedAtUtc       timestamp

UploadCheckpoint (only if protocol supports resumable upload):
  operationId        same immutable upload operation
  uploadSessionId    server-issued handle
  acknowledgedParts  set of server-confirmed part IDs/ETags
  totalBytes         immutable
  totalSha256        immutable
  expiresAtUtc       server-defined session validity
```

**Không bắt buộc mọi app có đầy đủ các bảng này.** Một form chỉ gửi JSON nhỏ có thể không cần `UploadCheckpoint`. Ngược lại, ảnh/video lớn không nên giả có thể tiếp tục từ byte N nếu backend không có API parts/offset. Chỉ lưu checkpoint mà **cả phía nhận hiểu và xác nhận**.

### 7.2. Room entities minh họa

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

enum class OperationState {
    PENDING, IN_FLIGHT, RETRY_WAIT, ACKED, NEEDS_ACTION
}

@Entity(
    tableName = "outbox",
    indices = [
        Index(value = ["tenantId", "state", "nextRetryAtUtc"]),
        Index(value = ["recordId"])
    ]
)
data class OutboxRow(
    @PrimaryKey val operationId: String,
    val tenantId: String,
    val recordId: String,
    val payloadSha256: String,
    val payloadRevision: Int,
    val payloadFileRef: String?,
    val state: OperationState,
    val attemptCount: Int,
    val nextRetryAtUtc: Long?,
    val leaseToken: String?,
    val leaseExpiresAtUtc: Long?,
    val serverReceiptId: String?
)
```

Để Room lưu enum cần `TypeConverter` hoặc strategy lưu mã trạng thái được khai báo trong DB; đoạn trên minh họa schema và **chưa bao gồm converters, migrations hay DB factory**. Với nhiều tenant, cần xét unique key `(tenantId,operationId)` nếu IDs không toàn cục, dùng foreign keys phù hợp và **không coi `operationId` là secret**.

### 7.3. DAO: cập nhật trạng thái bằng lease token

Ví dụ phần cập nhật outcome, nhằm **tránh callback cũ ghi đè**:

```kotlin
import androidx.room.Dao
import androidx.room.Query

@Dao
interface OutboxDao {
    @Query(
        """
        UPDATE outbox
        SET state = 'ACKED',
            serverReceiptId = :serverReceiptId,
            leaseToken = NULL,
            leaseExpiresAtUtc = NULL
        WHERE operationId = :operationId
          AND tenantId = :tenantId
          AND state = 'IN_FLIGHT'
          AND leaseToken = :leaseToken
        """
    )
    suspend fun ackIfOwned(
        operationId: String,
        tenantId: String,
        leaseToken: String,
        serverReceiptId: String
    ): Int

    @Query(
        """
        UPDATE outbox
        SET state = 'RETRY_WAIT',
            nextRetryAtUtc = :retryAtUtc,
            leaseToken = NULL,
            leaseExpiresAtUtc = NULL
        WHERE operationId = :operationId
          AND tenantId = :tenantId
          AND state = 'IN_FLIGHT'
          AND leaseToken = :leaseToken
        """
    )
    suspend fun deferIfOwned(
        operationId: String,
        tenantId: String,
        leaseToken: String,
        retryAtUtc: Long
    ): Int
}
```

**Giải thích:** hàm trả số hàng được cập nhật. `0` nghĩa lease/state không còn khớp — không được tự retry SQL update thiếu `leaseToken` để ép ACK lên phiên khác. Use case phải ghi telemetry/correlation ID an toàn và để reconciliation xác định trạng thái đúng.

Ví dụ chưa có `claimBatch`; bước claim phải được thực hiện trong **transaction có kiểm tranh chấp** để nhiều workers không cùng lấy một item. Nếu dùng raw SQLite/Room, thiết kế câu lệnh atomic `UPDATE...WHERE...RETURNING` phù hợp với SQLite version hoặc transaction CAS/claim có kiểm thử race; không chỉ `SELECT pending` rồi `UPDATE` trên hai threads mà không có lock/CAS.

### 7.4. Transaction boundaries

```mermaid
sequenceDiagram
    participant W as Worker slice
    participant DB as Local DB
    participant FS as Private File
    participant API as Backend
    W->>DB: BEGIN; claim eligible item, assign lease; COMMIT
    W->>FS: Verify file/hash and load streaming source
    W->>API: Send immutable payload + operation ID
    API-->>W: Success receipt / error / unknown
    W->>DB: BEGIN; compare lease; ACK or RETRY_WAIT; COMMIT
    Note over W,DB: No open DB transaction across network request
```

Việc đóng transaction trước network tránh khóa DB lâu và giúp UI/worker khác đọc được dữ liệu. Nhưng **không biến local DB và remote API thành một giao dịch atomic**; idempotency phía backend vẫn là yêu cầu quan trọng.

### 7.5. File không nằm trong Room transaction

Ảnh đính kèm có thể được ghi vào filesystem trong khi record nằm trong SQLite:

1. Tạo file `.tmp` ở app-private staging.
2. Ghi bytes, kiểm decode/type/size/hash, đóng file.
3. Promote sang stable path bằng thao tác phù hợp trong cùng filesystem.
4. Trong DB transaction, tạo attachment/outbox tham chiếu stable path.
5. Nếu crash ở bước 3→4, có **orphan file**; cleanup cần kiểm age/reference/worker lease.
6. Nếu DB còn reference nhưng file bị xóa/hỏng, operation chuyển `NEEDS_ACTION`, không retry network vô hạn.

Không đưa **picker URI/temporary file URL** vào outbox và hứa worker vài ngày sau vẫn đọc được. Thay đổi này tách công việc **import/stage file** (phải hoàn thành khi còn quyền) với công việc **upload** (có thể trì hoãn).

## 8. Thiết kế bộ xử lý một lát (slice processor)

### 8.1. Thuật toán cấp cao

```text
processSlice(scope, limits):
  require current account allows scope
  deadline = monotonicClock.now + softBudget
  processed = 0
  bytes = 0

  while processed < maxItems and now < deadline:
      checkCancellation()
      item = store.claimNextEligible(scope, lease, retryAt)
      if item == none:
          break

      verify immutable payload, file availability and session
      if verification fails permanently:
          store.markNeedsActionIfOwned(item, lease)
          continue

      try:
          response = api.send(item.operationId, item.payload)
          verify response scope/receipt
          store.ackIfOwned(item, lease, response.receiptId)
      catch temporaryOrUnknown:
          store.deferIfOwned(item, lease, nextRetryAt)
      catch nonRecoverable:
          store.markNeedsActionIfOwned(item, lease)

      processed++
      bytes += item.size

  read remaining eligible counts/retry horizon
  release execution to OS and request later opportunity as appropriate
```

Đây là **thuật toán tham chiếu**, không phải code production có thể dán nguyên: bước claim, API send, check cancellation, hash verification và error classification phải có implementation thật. Đặc biệt, không catch cancellation chung với lỗi mạng; nếu worker bị stop, cần để cơ chế hủy hoạt động.

### 8.2. Kotlin: mô hình kết quả tường minh

```kotlin
data class ClaimedItem(
    val operationId: String,
    val tenantId: String,
    val leaseToken: String,
    val payloadRevision: Int,
    val payloadHash: String,
    val localFileRef: String?
)

sealed interface TransferOutcome {
    data class Accepted(val serverReceiptId: String) : TransferOutcome
    data class Temporary(val retryAfterEpochMs: Long?) :
        TransferOutcome
    data class NeedsAction(val code: String) : TransferOutcome
}

data class SliceResult(
    val itemsAttempted: Int,
    val acked: Int,
    val deferred: Int,
    val needsAction: Int,
    val hasMoreEligibleNow: Boolean,
    val earliestRetryEpochMs: Long?
)

interface BoundedOutboxStore {
    suspend fun claimNext(
        tenantId: String,
        leaseDurationMs: Long
    ): ClaimedItem?

    suspend fun ackIfOwned(
        item: ClaimedItem,
        serverReceiptId: String
    ): Boolean

    suspend fun deferIfOwned(
        item: ClaimedItem,
        nextRetryEpochMs: Long
    ): Boolean

    suspend fun needsActionIfOwned(
        item: ClaimedItem,
        errorCode: String
    ): Boolean

    suspend fun snapshotRemaining(tenantId: String):
        Pair<Boolean, Long?>
}

interface IdempotentUploadPort {
    suspend fun send(item: ClaimedItem): TransferOutcome
}
```

`BoundedOutboxStore` **chưa phải Room DAO**: đó là hợp đồng để unit test riêng business logic. Lớp triển khai sẽ map typed methods vào transaction/CAS, kiểm scope và file hash; `IdempotentUploadPort` không tin input key từ scheduler như bằng chứng quyền.

### 8.3. Kotlin: processor kiểm hủy ở ranh giới từng item

```kotlin
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

class OutboxSliceProcessor(
    private val store: BoundedOutboxStore,
    private val uploader: IdempotentUploadPort,
    private val time: () -> Long
) {
    suspend fun runOneSlice(
        tenantId: String,
        maxItems: Int,
        softBudgetMs: Long
    ): SliceResult {
        require(maxItems in 1..100)
        require(softBudgetMs > 0)

        val deadline = time() + softBudgetMs
        var attempted = 0
        var acked = 0
        var deferred = 0
        var needsAction = 0

        while (attempted < maxItems && time() < deadline) {
            currentCoroutineContext().ensureActive()

            val item = store.claimNext(
                tenantId = tenantId,
                leaseDurationMs = 60_000L
            ) ?: break

            try {
                currentCoroutineContext().ensureActive()
                when (val outcome = uploader.send(item)) {
                    is TransferOutcome.Accepted -> {
                        if (store.ackIfOwned(
                                item, outcome.serverReceiptId
                            )
                        ) {
                            acked++
                        }
                    }
                    is TransferOutcome.Temporary -> {
                        val retryAt =
                            outcome.retryAfterEpochMs
                                ?: (System.currentTimeMillis() + 30_000L)
                        if (store.deferIfOwned(item, retryAt)) {
                            deferred++
                        }
                    }
                    is TransferOutcome.NeedsAction -> {
                        if (store.needsActionIfOwned(
                                item, outcome.code
                            )
                        ) {
                            needsAction++
                        }
                    }
                }
            } catch (cancel: CancellationException) {
                // Không nuốt cancellation. Lease sẽ được reconcile
                // khi worker bị dừng. Không tuyên bố server rollback.
                throw cancel
            }
            attempted++
        }

        val (hasEligible, nextRetry) =
            store.snapshotRemaining(tenantId)
        return SliceResult(
            itemsAttempted = attempted,
            acked = acked,
            deferred = deferred,
            needsAction = needsAction,
            hasMoreEligibleNow = hasEligible,
            earliestRetryEpochMs = nextRetry
        )
    }
}
```

**Các chi tiết phải bổ sung trước khi ship:**

1. `time(){...}` trong ví dụ là nguồn thời gian để đo **soft budget**. Trong production nên dùng **monotonic elapsed-time clock** cho duration (ví dụ `SystemClock.elapsedRealtime()` trên Android), không dùng wall clock có thể bị chỉnh; `retryAfterEpochMs` là một mốc wall-clock riêng.
2. `System.currentTimeMillis()+30_000` là **fallback policy minh họa**, chưa có exponential backoff, jitter, Retry-After parsing và overflow guard.
3. Cần **per-request timeout** và cơ chế đóng resource để một request duy nhất không kéo dài vượt soft budget. Cancellation không bảo đảm server chưa commit.
4. Store phải kiểm lease token, tenant, current account và payloadHash trước side effect; nếu lease không còn, outcome đến muộn **không được** ghi đè state.
5. Code hiện chưa catch `IOException`; adapter cần **chuyển các lỗi network/http có thể retry thành `TransferOutcome.Temporary`**, và phân loại file missing/403/422 thành `NeedsAction`. Lỗi lập trình bất ngờ nên đi vào diagnostics thay vì vòng retry vô hạn.
6. `snapshotRemaining` có thể bị race với một insert mới sau khi query; scheduler/reconciliation phải có một đường tạo cơ hội chạy tiếp. Không coi `hasMoreEligibleNow=false` là bảo đảm outbox sẽ mãi rỗng.
7. Khi cần giới hạn bytes, phải bổ sung `maxBytesPerSlice` và chính sách dành cho item riêng lẻ lớn; processor hiện mới giới hạn **số mục + thời gian mềm**.

### 8.4. Không cố nuốt cancellation để “dọn nốt cho xong”

Phản mẫu:

```kotlin
try {
    api.upload(item)
} catch (_: Exception) {
    // BAD: CancellationException cũng có thể bị nuốt.
    return Result.retry()
}
```

Nếu coroutine bị cancel, phải cho phép hủy lan truyền. Có thể thực hiện **cleanup ngắn, có giới hạn và an toàn** nếu lifecycle cho phép, nhưng **không dựa vào finally như điểm checkpoint duy nhất**. OS có thể chấm dứt process bất kỳ lúc nào; lease expiry và server idempotency mới là cơ chế khôi phục cuối cùng.

## 9. Android: dùng CoroutineWorker làm adapter cho từng lát công việc

### 9.1. Worker chỉ điều phối một lát, không giữ UI state

Khi công việc **có thể trì hoãn và cần tồn tại qua Activity/process**, Android WorkManager là cơ chế thích hợp để **yêu cầu** một cơ hội thực thi. Worker nên:

1. Nhận **tham chiếu scope nhỏ** trong `InputData`, không mang bytes ảnh/token.
2. Kiểm runtime session/tenant tại lúc thực thi, không chỉ lúc enqueue.
3. Gọi `OutboxSliceProcessor.runOneSlice(...)` với giới hạn rõ.
4. Persist kết quả từng item qua repository.
5. Nếu còn mục đủ điều kiện, yêu cầu **một lần chạy tiếp** theo policy phù hợp; nếu chỉ còn mục có `nextRetryAt` tương lai, lên lịch cơ hội sau và không spin.
6. Trả `Result` theo trạng thái **lát worker**, không gán nhãn mọi biên nhận đã đồng bộ.

### 9.2. Kotlin: lớp Worker với dependency qua Application

Ví dụ sau dùng service provider để đơn giản hóa giải thích. Trong ứng dụng thực có thể dùng `WorkerFactory`, Hilt/Dagger/Koin theo phiên bản WorkManager/DI đã chọn.

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

interface BackgroundSliceServices {
    val processor: OutboxSliceProcessor
    val scopes: ActiveTenantAuthorizer
    val continuation: SliceContinuationScheduler
}

interface ActiveTenantAuthorizer {
    suspend fun canSync(tenantId: String): Boolean
}

interface SliceContinuationScheduler {
    suspend fun requestNextOpportunity(
        tenantId: String,
        result: SliceResult
    )
}

class ReceiptSliceWorker(
    context: Context,
    params: WorkerParameters
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        val scope = inputData.getString("tenant_id")
            ?.takeIf { it.isNotBlank() }
            ?: return Result.failure()

        val deps = applicationContext as? BackgroundSliceServices
            ?: return Result.failure()

        if (!deps.scopes.canSync(scope)) {
            // Không dùng token tenant khác. Domain có thể giữ hold state.
            return Result.success()
        }

        return try {
            val result = deps.processor.runOneSlice(
                tenantId = scope,
                maxItems = 10,
                softBudgetMs = 20_000L
            )
            deps.continuation.requestNextOpportunity(scope, result)
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (temporary: IOException) {
            // Chỉ lỗi I/O tạm thật sự mới retry ở cấp worker.
            Result.retry()
        }
    }
}
```

**Điều kiện để skeleton hoạt động:**

- `Application` của app phải implement `BackgroundSliceServices`; `OutboxSliceProcessor` cần sử dụng clock **monotonic**, ví dụ `SystemClock.elapsedRealtime` do DI cung cấp. Import `SystemClock` ở ví dụ là gợi ý dependency; worker không cần gọi trực tiếp khi processor đã được cấu hình.
- Việc trả `Result.success()` sau một lát chỉ nói worker **đã xử lý và ghi trạng thái cho lát đó**, không có nghĩa outbox rỗng hoặc server đã ACK mọi item.
- `requestNextOpportunity` phải có chính sách **chống enqueue storm/chuỗi quá dài**, không tự lặp vô hạn nếu một record luôn báo “eligible” nhưng không thể claim.
- Nếu app crash **sau khi ghi kết quả batch nhưng trước khi yêu cầu lát tiếp theo**, một reconciler dựa DB phải tìm work chưa hoàn tất. Không dựa duy nhất vào lệnh enqueue ở cuối hàm.
- `IOException` production phải được phân loại: file không còn tồn tại thường là **lỗi bền cần xử lý**, không phải lý do gọi `Result.retry()` hàng nghìn lần.
- Cancellation của WorkManager không phải rollback remote side effect. Một HTTP request đã commit vẫn cần đối soát bằng operation ID.

### 9.3. WorkManager request + constraints

```kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf

fun requestReceiptSlice(
    context: Context,
    tenantScope: String
) {
    val request = OneTimeWorkRequestBuilder<ReceiptSliceWorker>()
        .setInputData(workDataOf("tenant_id" to tenantScope))
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .addTag("receipt-slice")
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "receipt-slice:$tenantScope",
        ExistingWorkPolicy.APPEND_OR_REPLACE,
        request
    )
}
```

Điểm cần hiểu:

- `NetworkType.CONNECTED` **không** chứng minh backend reachable; DNS/TLS/captive portal/503 vẫn xảy ra.
- `APPEND_OR_REPLACE` có semantics theo trạng thái **chuỗi unique work** và có thể tạo chain dài nếu mỗi event enqueue thêm một worker. Đừng gọi `requestReceiptSlice` mỗi frame UI hoặc mỗi lần `Flow` phát cùng một pending count.
- Một số dự án chọn `ExistingWorkPolicy.KEEP` để coalesce request. Nhưng có **race**: worker đã query outbox rỗng, record mới được insert, enqueue KEEP thấy worker cũ còn active nên không thêm work; worker cũ kết thúc. Cần reconcile/trigger khác để không bỏ sót.
- `Result.retry()` dùng backoff WorkManager ở mức **work attempt**, còn `nextRetryAtUtc` là policy của **từng operation**. Không dùng một vòng `while(true) { delay(100) }` để chờ record đủ điều kiện.

### 9.4. Chống backlog bị kẹt sau lát cuối

Một thiết kế scheduler là:

```text
Event: local outbox transaction committed
  -> request a coalesced sync opportunity.

Worker slice completes:
  -> if eligible records remain, append/coalesce a follow-up
     with bounded scheduling frequency.
  -> if only retryAt in future, request a later opportunity
     but do not promise exact wakeup time.

Reconciliation:
  -> on app start/login/network-trigger/safe periodic check,
     query DB pending/expired leases.
  -> if work is missing and records are eligible, schedule.
  -> never infer "no work needed" only from WorkInfo.SUCCEEDED.
```

Lựa chọn giữa `KEEP`, `APPEND_OR_REPLACE`, một orchestrator work hoặc coalescing trigger phụ thuộc chính xác WorkManager version và throughput; **bất biến bắt buộc là DB không mất pending operations**. Lệnh enqueue mới có thể thất bại hoặc app bị kill ngay trước khi enqueue được persist; reconciliation là đường bảo hiểm.

### 9.5. Khi không nên dùng WorkManager

Nếu đang xử lý 20 ảnh trong màn hình mà người dùng **cần xem kết quả ngay** và có thể bỏ tác vụ khi rời màn hình, coroutine/Task theo lifecycle có thể đơn giản hơn. Nếu upload cực lớn hoặc do user khởi tạo có yêu cầu tiến trình liên tục, phải đánh giá **long-running worker/foreground service hoặc API truyền tải dữ liệu do OS quản** theo target SDK, không giả mỗi job WorkManager được chạy hàng giờ.

Trên Android hiện đại, job quota, foreground-service type/permission và hạn chế khởi động nền có thể tác động đến cách triển khai. WorkManager không cấp quyền mới cho GPS/camera/microphone, và **one-time work** không bảo đảm chỉ chạy code một lần.

## 10. iOS: cùng thiết kế domain, adapter khác Android

### 10.1. Không có WorkManager 1:1 trên iOS

iOS cho một số cơ hội xử lý nền qua **BGTaskScheduler**, cùng cơ chế **background URLSession** cho các transfer phù hợp, và những background modes đặc thù theo use case. Scheduler có thể trì hoãn, hết thời gian hoặc không gọi callback tại thời điểm ứng dụng mong muốn. Vì vậy **state machine/outbox/checkpoint** vẫn cần tồn tại ở local database và file app-owned, độc lập với callback iOS.

| Loại việc | Android | iOS | Domain invariant |
| --- | --- | --- | --- |
| Gửi 10 biên nhận JSON nhỏ khi có mạng. | WorkManager one-time slice. | BGAppRefresh/BGProcessing theo điều kiện hoặc cơ hội app foreground, tùy nhu cầu. | Mỗi operation có ACK riêng. |
| Upload file lớn sau khi app rời foreground. | Chọn WorkManager/transfer API phù hợp. | **Background URLSession** với file bền khi được hỗ trợ. | Không giữ chỉ Data/UIImage trong RAM. |
| Đồng bộ định kỳ có thể trễ. | Periodic work theo constraints. | BGTaskScheduler với system-selected execution opportunities. | Không hứa chính xác thời điểm. |
| Thu cảm biến liên tục khi background. | Specialized API/FGS/permission. | Background mode/specialized API nếu hợp lệ. | Scheduling không thay consent/permissions. |

### 10.2. Swift domain: snapshot bất biến, đồng bộ bởi actor

Để tránh truyền object UI/Photos Picker tạm qua actor boundaries, tách payload domain:

```swift
import Foundation

struct PendingOperation: Sendable, Equatable {
    let operationID: UUID
    let tenantID: String
    let payloadHash: String
    let relativeFilePath: String?
    let revision: Int
}

enum TransferResult: Sendable {
    case accepted(serverReceiptID: String)
    case retryLater(after: Date?)
    case needsAction(errorCode: String)
}

protocol AsyncOutboxStore: Sendable {
    func claimNext(
        tenantID: String
    ) async throws -> PendingOperation?

    func persistOutcome(
        _ outcome: TransferResult,
        for operation: PendingOperation
    ) async throws
}

protocol IdempotentTransferClient: Sendable {
    func send(
        _ operation: PendingOperation
    ) async throws -> TransferResult
}

actor IOSliceProcessor {
    private let store: any AsyncOutboxStore
    private let client: any IdempotentTransferClient

    init(
        store: any AsyncOutboxStore,
        client: any IdempotentTransferClient
    ) {
        self.store = store
        self.client = client
    }

    func process(maxItems: Int) async throws {
        guard maxItems > 0 else { return }
        for _ in 0..<maxItems {
            try Task.checkCancellation()
            guard let item = try await store.claimNext(
                tenantID: "current-authorized-tenant"
            ) else { break }

            // Production: re-check auth/scope/file/lease and timeout.
            let result = try await client.send(item)
            try Task.checkCancellation()
            try await store.persistOutcome(result, for: item)
        }
    }
}
```

**Phạm vi ví dụ:** chuỗi `"current-authorized-tenant"` là placeholder minh họa. Trong ứng dụng thật, truyền **tenant có ủy quyền hiện hành** qua actor/service, store claim với lease token và kiểm quyền ở mỗi attempt. Đoạn này **chưa xử lý** trường hợp `client.send` throw hoặc task bị cancel sau claim nhưng trước persist; cơ chế lease expiry + idempotency/recovery ở DB phải giải quyết. Không copy prototype vào production mà bỏ bước này.

Với Swift strict concurrency, giữ database/network clients trong actor hoặc adapters `Sendable` được thiết kế đúng, không dùng `@unchecked Sendable` chỉ để tắt compiler warnings. Background callback/OS framework có actor isolation và threading riêng cần kiểm theo SDK hiện hành.

### 10.3. BGTaskScheduler với expiration handler

Một hướng triển khai với `BGProcessingTask` là:

```swift
import BackgroundTasks
import Foundation

final class BackgroundSliceEntry {
    private let processor: IOSliceProcessor

    init(processor: IOSliceProcessor) {
        self.processor = processor
    }

    func handle(_ task: BGProcessingTask) {
        let run = Task { [processor] in
            do {
                try await processor.process(maxItems: 10)
                return true
            } catch {
                return false
            }
        }

        // Khi OS chấm dứt cơ hội, yêu cầu hủy công việc.
        task.expirationHandler = {
            run.cancel()
        }

        Task {
            let success = await run.value
            task.setTaskCompleted(success: success)
        }
    }
}
```

Ví dụ cho thấy **ý tưởng cancellation + complete callback**, không phải file cấu hình BGTaskScheduler hoàn chỉnh. Ứng dụng thật phải:

1. Đăng ký đúng task identifier và handler theo lifecycle app.
2. Khai `BGTaskSchedulerPermittedIdentifiers` và Background Modes/capabilities theo loại task được dùng.
3. Submit `BGProcessingTaskRequest` (hoặc loại khác phù hợp) với yêu cầu network/power và `earliestBeginDate` khi cần; **không coi earliestBeginDate là hẹn giờ chính xác**.
4. Gắn task/expiration handler với concurrency isolation đúng SDK; không để callback late completion đánh dấu một task đã hoàn tất hoặc đã bị hủy theo cách không hợp lệ.
5. Khi task hết thời gian, không cần hoàn thành toàn bộ outbox; chỉ cần **lưu checkpoint bền**, để cơ hội sau tiếp tục.
6. Test cả trạng thái OS **không cấp task** trong khoảng mong muốn; không hứa iOS relaunch app trong mọi trường hợp force quit.

### 10.4. Background URLSession và file-based upload

Nếu một upload ảnh/video lớn vượt ngân sách CPU/foreground của một slice, iOS có thể phù hợp hơn với `URLSessionConfiguration.background(withIdentifier:)` và `uploadTask(with:fromFile:)` theo contract hệ thống:

```swift
import Foundation

func makeBackgroundUploadTask(
    request: URLRequest,
    stagedFile: URL,
    sessionIdentifier: String,
    delegate: any URLSessionDelegate
) -> URLSessionUploadTask {
    let config = URLSessionConfiguration.background(
        withIdentifier: sessionIdentifier
    )
    let session = URLSession(
        configuration: config,
        delegate: delegate,
        delegateQueue: nil
    )
    return session.uploadTask(
        with: request,
        fromFile: stagedFile
    )
}
```

**Không gọi function nhiều lần để tạo nhiều sessions cùng identifier một cách thiếu kiểm soát.** Production có session owner duy nhất/reassociation sau relaunch, task delegate theo contract hiện hành, durable mapping giữa `URLSessionTask.taskIdentifier` và `operationId`, xử lý authentication/response, file protection khi máy khóa, cancellation và server idempotency.

Trên iOS, **OS có thể quản network transfer ngoài lifetime của app process**, nhưng completion callback vẫn có thể tới muộn hoặc request đã tới server khi client tưởng thất bại. Vì thế vẫn phải đối soát payload/key và lưu ACK trong DB. `Background URLSession` không phải một cơ chế “exactly once” tự động cho hiệu ứng nghiệp vụ.

### 10.5. Chọn cùng domain, không hứa cùng scheduler timing

Một interface đa nền tảng hữu ích:

```text
interface SyncOpportunityScheduler:
  requestOpportunity(scope)
  cancelOrSuspend(scope)

Shared domain:
  persist immutable outbox operation
  process bounded slice
  re-check account/permissions/timeout
  persist ACK/retry/needs-action
  reconcile missing work and expired leases

Android implementation: WorkManager.
iOS implementation: BGTaskScheduler / background URLSession.
```

Đừng tạo interface hứa `runExactlyAt(09:00)` nếu cả hai OS không hỗ trợ với điều kiện sản phẩm. Abstraction nên che khác biệt API nhưng **bộc lộ rõ độ bất định lịch thực thi**.

## 11. Resumable upload: checkpoint phải được bên nhận xác nhận

### 11.1. Ba kiểu upload thường gặp

| Giao thức nhận | Có thể resume từ byte/chunk sau khi process chết? | Cách xử lý |
| --- | --- | --- |
| HTTP POST multipart nguyên file, không có upload session. | **Không thể bảo đảm** tiếp tục từ offset tùy ý. | Gửi lại toàn request theo idempotency key; chấp nhận resend bytes. |
| Server hỗ trợ **resumable upload session** với offset được hỏi/ACK. | **Có**, theo contract và thời hạn session. | Lưu uploadSessionId + server-confirmed offset, query lại trước resume. |
| Server hỗ trợ **multipart parts** với part IDs/ETags và finalize. | **Có**, theo contract part size/ETag/commit. | Lưu part receipts, retry từng part idempotently, finalize có bảo vệ. |

Không tự thêm `Range` header vào POST và nghĩ server sẽ hiểu “tiếp từ byte 8 MiB”. `Content-Range`, upload offsets, part ordering và finalize đều cần **protocol cụ thể** được backend tài liệu hóa.

### 11.2. Bản ghi checkpoint theo part

```json
{
  "operationId": "OP-UPLOAD-77",
  "tenantId": "WAREHOUSE-A",
  "uploadSessionId": "SESSION-77",
  "payloadSha256": "SHA256-PLACEHOLDER",
  "totalBytes": 41943040,
  "partSizeBytes": 5242880,
  "acknowledgedPartIds": [1, 2, 3],
  "serverSessionExpiresAtUtc": "2026-12-16T12:00:00Z"
}
```

Đây là **JSON minh họa**, không phải format API chuẩn. Tệp **40 MiB** chia thành **8 phần 5 MiB** trong ví dụ. Ba phần đầu chỉ được đánh dấu acknowledged khi **server trả part receipt/ETag** phù hợp; tiến độ “đã đọc 15 MiB khỏi file” chưa đủ. Nếu server session hết hạn, phải **reconcile/trở lại protocol mới**, không tự tiếp tục gửi part 4 vào một session không còn tồn tại.

### 11.3. Checkpoint phải gắn phiên bản payload

Trước khi resume:

1. Kiểm `operationId + tenantId` và auth hiện tại.
2. Kiểm total bytes/hash/revision **không bị thay đổi** từ lúc mở upload session.
3. Query server để xác nhận session tồn tại, những parts/offset đã ACK.
4. Đối chiếu với local checkpoint; khi lệch, **server acknowledgement** là thông tin cần phân giải theo hợp đồng, không tự tin con trỏ local.
5. Chỉ gửi phần còn thiếu, với part ID/checksum/ordering được API quy định.
6. Finalize **có idempotency**, nhận server asset ID/receipt, ghi ACK bền.

Nếu người dùng thay ảnh hoặc file đã bị sửa khi đang upload, không tiếp tục session cũ với bytes khác. Tạo **operation/revision mới** và huỷ/thu hồi session cũ theo chính sách.

### 11.4. Một upload complete chưa chắc nghiệp vụ complete

Ví dụ:

```text
UPLOAD_ASSET OP-A:
  server saved binary -> assetId ASSET-501, ACKED.

SUBMIT_RECEIPT OP-B:
  body references ASSET-501.
  server validates business record -> receiptId RCPT-501, ACKED.
```

Không coi asset upload thành công là biên nhận đã hoàn tất. Nếu backend có transaction gộp asset+receipt, tuân hợp đồng của nó; nếu tách hai stages, cần **dependency rõ** và mỗi stage có operation ID/checkpoint. Không gửi lại asset thành asset mới mỗi lần receipt submit thất bại.

### 11.5. File lớn và bảo vệ bộ nhớ

Upload file cần **stream/from-file API** khi có thể; không gọi `readBytes()` để tải cả ảnh/video lớn vào RAM trước khi network request. Nếu cần SHA-256, tính qua stream với buffer giới hạn; nếu tệp đã được hashed và bất biến, tránh tính lại quá nhiều lần không cần thiết nhưng vẫn kiểm file tồn tại/integrity trước gửi theo threat model.

## 12. Retry/backoff: phân loại lỗi và thời điểm thử lại

### 12.1. Bảng xử lý lỗi ở cấp operation

| Tình huống | Loại outcome | Tình trạng local nên ghi | Hành động |
| --- | --- | --- | --- |
| Socket timeout, DNS/network tạm thời. | **Unknown/temporary** | RETRY_WAIT hoặc UNKNOWN rõ. | Retry cùng operation/payload sau backoff. |
| HTTP 502/503/504. | Có thể tạm thời; contract cần xác minh. | RETRY_WAIT. | Bounded backoff, idempotency. |
| HTTP 429 + Retry-After. | Rate limited. | RETRY_WAIT với mốc không sớm hơn policy. | Tránh spam, tôn trọng server guidance. |
| HTTP 401 và token có thể refresh hợp lệ. | Re-auth flow. | Tạm giữ pending trong lúc refresh. | Refresh đúng account **có giới hạn**, retry. |
| HTTP 401 không còn session. | Cần người dùng. | NEEDS_ACTION/HELD_FOR_AUTH. | Không dùng token account khác. |
| HTTP 403. | Forbidden/tenant scope mismatch. | NEEDS_ACTION hoặc security hold. | Không retry mù hoặc bỏ qua quyền. |
| HTTP 400/422. | Payload/validation. | NEEDS_ACTION. | Cho user sửa dữ liệu, version/operation mới theo contract. |
| HTTP 409/412. | Conflict/precondition. | Conflict state/NEEDS_ACTION. | Fetch/reconcile theo business rules, không blind overwrite. |
| Local file missing/hỏng hash. | Nguồn bền không hợp lệ. | NEEDS_ACTION. | Không retry HTTP vô hạn; khôi phục file nếu hợp lệ. |
| Worker bị OS stop giữa HTTP request. | Unknown remote outcome. | Lease expires, retry/reconcile. | Không giả server rollback. |
| Backend ACK operation hợp lệ. | Accepted. | ACKED + server ID. | Không gửi lại như operation mới. |

Mã HTTP có thể có semantics **khác** theo backend; một số API dùng 409 cho idempotency replay, 202 Accepted cho processing chưa hoàn thành. Phải đọc **application-level response contract**, không dựa một status code đơn lẻ để tuyên bố nghiệp vụ đã ACK.

### 12.2. Exponential backoff và jitter

Một chính sách minh họa:

\[
d_n=\min(d_{\max}, d_0 \cdot 2^{n-1}),\qquad
\mathrm{retryDelay} \sim \mathrm{Uniform}(0,d_n)
\]

với `d0=30 giây`, `dmax=30 phút`. Đây là **full jitter**, giúp tránh hàng nghìn điện thoại retry cùng lúc khi server vừa khôi phục. Cần capping integer/overflow, lưu số attempt và tôn trọng **server Retry-After** có ý nghĩa.

Đừng xem `nextRetryAtUtc` là một lệnh hẹn giờ OS chính xác. Scheduler có thể đánh thức muộn; khi đến lượt, truy vấn lại DB để xem item còn đủ điều kiện không, và không dùng một retry loop chiếm CPU trong suốt thời gian chờ.

### 12.3. Retry sau khi đã xử lý một phần batch

Giả sử slice xử lý 10 items:

```text
OP-01..OP-06: ACKED
OP-07:        HTTP 503 -> RETRY_WAIT
OP-08:        HTTP 422 -> NEEDS_ACTION
OP-09:        timeout -> UNKNOWN/RETRY_WAIT
OP-10:        chưa bắt đầu vì hết ngân sách
```

Trong lần tiếp theo, chỉ chọn **eligible** items: OP-10, OP-07/09 khi đủ điều kiện retry; không gửi lại OP-01..06 như mới. OP-08 chỉ quay lại khi người dùng sửa theo domain policy. **Kết quả của slice** có thể là hoàn thành về mặt checkpoint/scheduler dù chưa có đủ ACK cho toàn bộ 120 items.

### 12.4. Retry ceiling và trường hợp rất lâu chưa thể đồng bộ

Không giữ retry vô hạn một lỗi không sửa được. Có thể đặt chính sách:

- Đếm attempts theo **operation** và loại lỗi, không chỉ theo work request.
- Sau N lần gặp cùng 422/403, chuyển needs-action ngay thay vì chờ hết N.
- Với lỗi mạng kéo dài, giữ dữ liệu nhưng báo **tuổi pending** cho UI/support và dùng backoff tăng dần.
- Với endpoint mất dịch vụ nhiều ngày, vẫn giữ operation/ảnh theo retention policy; không tự xóa source để “dọn queue”.
- Nếu deadline nghiệp vụ đã qua, **backend** kiểm liệu operation còn được chấp nhận; worker không tự thay event timestamp để hợp thức hóa việc gửi muộn.

### 12.5. Phải tách thời gian thực thi và thời gian nghiệp vụ

`time budget` có thể dựa **monotonic clock** để tránh ảnh hưởng của user chỉnh đồng hồ. `Retry-After` và dữ liệu nghiệp vụ thường được quy đổi về timestamp wall-clock/UTC có kiểm clock skew. Khi thay đổi timezone hoặc đồng hồ thiết bị, việc resume phải vẫn đúng về **operation identity và thứ tự ACK**, không tự tạo bản mới.

## 13. Idempotency end-to-end: không để một lần chạy lại gây side effect mới

### 13.1. Bài toán commit rồi mất ACK

```mermaid
sequenceDiagram
    participant C as Client worker
    participant DB as Local Outbox
    participant S as Server + Idempotency ledger
    C->>DB: Claim OP-077 / hash H77
    C->>S: POST OP-077, payload H77
    S->>S: Transaction commit receipt + key OP-077
    S--xC: ACK mất sau khi commit
    Note over C,DB: Client không biết đã được commit
    C->>DB: RETRY_WAIT / outcome UNKNOWN
    Note over C,S: Sau backoff và được OS cho chạy
    C->>S: POST OP-077 với SAME payload H77
    S-->>C: Trả lại serverReceiptId đã commit
    C->>DB: ACK OP-077, lưu serverReceiptId
```

**Không** phát sinh `OP-078` chỉ vì lần trước timeout. Mã lỗi timeout mô tả **kiến thức của client**, không mô tả sự thật server chưa làm gì.

### 13.2. Hợp đồng tối thiểu với backend

Backend nên định nghĩa:

1. **Scope idempotency key**: ví dụ `(tenantId, operationType, operationId)`; nếu thiếu scope, hai tenant có thể vô tình xung đột keys.
2. **Fingerprint**: cùng key chỉ hợp lệ với cùng payload/revision/hash theo chuẩn canonicalization đã quy định.
3. **Atomic decision**: idempotency ledger và business side effect phải được commit theo một cơ chế tránh race giữa hai requests đồng thời.
4. **Replay**: cùng key + cùng payload trả về kết quả đã commit hoặc hướng đối soát rõ ràng.
5. **Conflict**: cùng key + payload khác không được âm thầm ghi đè; trả lỗi có cấu trúc.
6. **Retention**: server công bố key được giữ bao lâu; client không giả giữ vĩnh viễn.
7. **Authorization**: key không phải secret/token; mỗi attempt vẫn phải được kiểm quyền hiện hành.

Không thể chỉ cho client gắn `Idempotency-Key` header nếu backend **bỏ qua** header đó hoặc lưu ledger tách rời side effect không bảo đảm atomicity.

### 13.3. Pseudocode xử lý server-side cùng key

```text
handle SubmitReceipt(tenant, opId, payload):
  authenticate and authorize current caller
  fingerprint = canonicalHash(payload)

  BEGIN TRANSACTION
    existing = ledger.findForUpdate(tenant, "SUBMIT_RECEIPT", opId)
    if existing:
        if existing.fingerprint != fingerprint:
            reject key/payload collision
        if existing.status == COMMITTED:
            return existing.savedResult
        else:
            follow in-progress/recovery contract
    else:
        create idempotency reservation
        create receipt side effect once
        save exact response in ledger
  COMMIT TRANSACTION
  return stored response
```

Pseudocode cố ý bỏ chi tiết locking/database isolation và lỗi ở giữa transaction; production phải chọn cơ chế **unique constraints/locks/transaction** phù hợp, kể cả hai requests đến đồng thời. Nếu side effect nằm ở hệ thống khác (máy in, cổng thanh toán), một DB transaction đơn lẻ có thể chưa đủ; cần **mã giao dịch/receipt từ hệ thống đó, compensating workflow và reconciliation riêng**.

### 13.4. Không có idempotency phía server thì sao?

Nếu API chỉ hỗ trợ POST không có operation ID/lookup status, **client không thể bảo đảm không nhân đôi hiệu ứng trong mọi kịch bản mất ACK**. Có thể:

- Đề xuất bổ sung server idempotency/status lookup.
- Dùng API PUT với resource ID ổn định/conditional update **nếu hợp đồng cho phép**.
- Yêu cầu user xác minh thủ công trước khi thử lại với nghiệp vụ không an toàn.
- Đánh dấu **outcome unknown** và tránh retry tự động đối với lệnh nguy hiểm (thanh toán, mở khóa, xóa/hiệu chuẩn thiết bị).

**Không mô tả một hệ thống “exactly once” khi không có bằng chứng giao thức.** Retry-safe là thuộc tính của toàn chuỗi từ client tới nơi tạo side effect.

### 13.5. Phân biệt idempotency của phép ghi và idempotency của ý định

Một `PUT /inventory/item/1=100` có thể là idempotent về mặt HTTP resource state, nhưng nếu người khác sửa tồn kho giữa các lần retry, phép ghi cũ có thể ghi đè dữ liệu mới. Cần **revision/ETag/If-Match** hoặc transaction domain, không chỉ dựa vào tính idempotent cú pháp HTTP.

Tương tự, hai lần người dùng bấm “In lại tem” có thể là **hai ý định** khác nhau; không nên dedup bằng hash hình tem giống nhau. Một lần **retry** cùng lệnh là khác với một lần **in lại do user xác nhận**.

## 14. Concurrency, lease và fencing: ai được ghi ACK?

### 14.1. Nhiều worker có thể gặp cùng outbox

Ngay cả khi có unique work, các tình huống sau vẫn có thể xuất hiện:

- Work request mới được enqueue từ màn hình khác hoặc ở process khác.
- Worker cũ bị stop nhưng network callback đến muộn.
- Lease hết hạn, worker mới claim cùng item.
- App có nhiều màn hình/scene dùng chung repository.
- Hai thiết bị của cùng tài khoản cùng gửi operation (nếu server contract cho phép).

**Unique WorkManager name không phải khóa phân tán của dữ liệu.** Cần DB claim/CAS và server idempotency.

### 14.2. Lease token và callback đến muộn

```text
T1: Worker A claims OP-077, leaseToken=A1, expires in 60s.
T2: A sends HTTP; phone sleeps; response delayed.
T3: Lease A1 expires.
T4: Worker B claims OP-077 with new leaseToken=B2.
T5: B gets server receipt and marks ACKED with B2.
T6: A's callback arrives late, attempts update using A1.

Correct local behavior:
  UPDATE ... WHERE state=IN_FLIGHT AND leaseToken=A1
  -> 0 rows updated; A cannot overwrite B's ACK.
```

Nếu callback A có một **ACK hợp lệ từ server** nhưng lease đã đổi, không vứt thông tin một cách làm mất khả năng đồng bộ: ghi correlation/receipt vào một cơ chế đối soát an toàn hoặc để B/reconciler xác nhận lại theo operation ID. Điều bắt buộc là **không ghi đè state không còn thuộc attempt A**.

### 14.3. Lease local không chặn request đã gửi ở server

Lease chỉ bảo vệ **quyền ghi local state**. Nếu A đã gửi request, B có thể gửi lại cùng operation trước khi A nhận ACK; **server idempotency** phải bảo vệ business side effect. Nếu có remote mutation nhạy cảm, một **fencing token/version** do backend hiểu hoặc conditional request có thể cần thiết để ngăn worker cũ thao tác sau worker mới.

Không tự tuyên bố “chỉ một worker gửi” chỉ vì local lease có expiry; lease giúp coalesce attempts, **không thể thu hồi bytes đã rời khỏi điện thoại**.

### 14.4. Claim phải atomic

Phản mẫu:

```text
Worker A: SELECT row WHERE state=PENDING -> OP-077
Worker B: SELECT row WHERE state=PENDING -> OP-077
Worker A: UPDATE state=IN_FLIGHT
Worker B: UPDATE state=IN_FLIGHT
=> Hai workers cùng gửi nếu không có CAS/transaction đúng.
```

Thiết kế:

- Claim trong **DB transaction** và/hoặc atomic update có điều kiện (state, retryAt, leaseExpiry, tenant).
- Chỉ worker có lease token mới được update kết quả.
- Expired lease reclaim theo policy, không claim lại mọi `IN_FLIGHT` chưa tới hạn.
- Giới hạn **number of concurrent claims** và fairness theo tenant/loại tác vụ.
- Test bằng nhiều coroutine/threads và **barrier** để ép race, không chỉ chạy thủ công một lần.

### 14.5. Khi work thuộc nhiều account

Trong môi trường nhiều tenant, key/scope phải đi qua **DB claim, repository, API request và ACK**. Chỉ dùng một biến global `currentTenant` trong callback network là không đủ: khi user đổi tài khoản, callback cũ có thể ghi/hiển thị sai. Chọn:

```text
ClaimedItem {
  tenantId: immutable
  operationId: immutable
  leaseToken: immutable
  payloadHash: immutable
  attemptGeneration: immutable
}
```

UI quan sát state theo tenant hiện hành, còn repository chỉ cập nhật row đúng scope. Server phải kiểm auth của request, không xem operation ID là bằng chứng quyền.

## 15. Những cửa sổ crash dễ gây mất hoặc nhân đôi dữ liệu

### 15.1. Ma trận crash recovery

| Thời điểm xảy ra sự cố | Có thể còn lại | Recovery đúng |
| --- | --- | --- |
| Trước khi local DB transaction commit. | Chưa có operation bền. | Không báo lưu thành công; người dùng có thể thử lại. |
| Sau khi DB commit nhưng trước khi enqueue scheduler. | Operation PENDING bền. | Reconciliation tìm pending và yêu cầu cơ hội chạy mới. |
| Sau khi file temp được ghi nhưng trước DB reference. | Orphan temp/staged file. | Cleanup/recover theo policy, không để tệp không kiểm soát. |
| Sau khi claim lease nhưng trước HTTP request. | IN_FLIGHT, chưa có remote effect từ attempt này. | Lease timeout → reclaim, kiểm lại file/auth. |
| HTTP request đã gửi nhưng chưa nhận response. | Local IN_FLIGHT, remote outcome unknown. | Retry/lookup cùng operation ID và payload. |
| Server commit, response mất. | Server có effect; client chưa ACK. | Server idempotency replay; local ACK khi có receipt. |
| Client có ACK trong RAM nhưng chưa commit DB. | Local chưa có durable ACK. | Retry/lookup cùng key; không tạo operation mới. |
| DB ghi ACK nhưng worker chưa return success. | Row ACKED; scheduler có thể chạy lại. | Worker mới bỏ qua ACKED row. |
| User logout khi worker chạy. | Operation có thể pending/unknown. | Không dùng credential mới cho tenant cũ; giữ scope. |
| Tệp bị xóa trước upload. | DB reference không có bytes. | NEEDS_ACTION, không retry mạng vô hạn. |
| Server upload session hết hạn. | Local part checkpoint có thể stale. | Query/create session theo contract, không resume sai offset. |
| Device reboot/force-stop. | Work scheduling có thể hoãn; DB/files còn nếu lưu đúng. | Reconcile khi được OS/app cho chạy, không hứa callback đúng giờ. |

### 15.2. “Cứ đặt trong finally” không đủ

OS có thể kill process mà không thực thi `finally` hoặc lifecycle cleanup. Với operation đã gửi remote:

- **Trước request:** operation+payload đã bền.
- **Sau response:** ACK/checkpoint được ghi ngay vào DB bằng transaction ngắn.
- **Giữa hai thời điểm:** nếu crash, giữ **UNKNOWN** và cho cơ chế retry-safe đối soát.

`finally` có thể giải phóng tài nguyên/đóng stream khi code còn cơ hội chạy, nhưng **không thay durable state và lease expiry**.

### 15.3. Partial success là kết quả bình thường

Nếu batch 10 items có 7 ACK, 2 retry và 1 needs-action, đó **không nhất thiết là “job failure toàn bộ”**. Lần tiếp theo cần đọc eligible operations, không xóa 7 ACK hay gửi lại 10 mục như mới. Với API batch trả partial results, phải ghép **từng result vào operation ID**, không chỉ đếm `successCount=7` rồi đoán các dòng đầu thành công.

### 15.4. Thứ tự nghiệp vụ và phụ thuộc giữa operations

Ví dụ:

```text
OP-IMAGE-1 -> Upload and receive ASSET-1
OP-RECEIPT-1 -> Submit receipt referencing ASSET-1
OP-CLOSE-ROUTE -> Close route after all receipts are ACKED
```

Một DAG nghiệp vụ cần lưu **dependency/expected revision** rõ: `OP-RECEIPT-1` không được chạy trước khi asset ID được xác nhận nếu backend yêu cầu. `OP-CLOSE-ROUTE` phải kiểm tất cả biên nhận thuộc route đã ACK hoặc được xử lý theo policy, không chỉ “worker gửi ảnh cuối thành công”.

Nếu không có dependency, không nên tạo một chuỗi dài làm **một item lỗi khóa toàn bộ queue**; tách nhóm độc lập để xử lý song song có kiểm soát.

## 16. Cancellation, vòng đời và tình trạng app bị hạn chế nền

### 16.1. Chỉ một ít điểm được bảo đảm

Trong Android WorkManager hoặc iOS BGTaskScheduler, OS có thể dừng công việc do:

- Constraints không còn đúng, mất mạng.
- Thời lượng/quota/pin/thermal pressure.
- App chuyển trạng thái, process bị kill hoặc tài nguyên bị thu hồi.
- User force-stop, reboot hoặc cài đặt hạn chế nền.
- Background task expiration trên iOS.

**Không** dựa vào một callback cuối để hoàn tất tất cả trạng thái. Thiết kế phải sống được với “mất điện ngay sau dòng HTTP request”.

### 16.2. Cancellation kiểm ở giữa items, không “ăn” kết quả trước đó

Trong processor:

```text
For each item:
  check cancellation
  claim item
  send request with timeout
  persist outcome in short transaction
  check cancellation before next item

If cancelled:
  leave already ACKED items untouched
  leave unknown/in-flight attempt recoverable by lease
  stop starting new remote side effects
```

Nếu worker bị cancel **ngay sau server response nhưng trước DB update**, local chưa có ACK nhưng retry-safe contract cho phép đối soát. Không chuyển tất cả batch về PENDING bằng một lệnh tùy tiện rồi tạo lại operation IDs.

### 16.3. Structured concurrency vs detached tasks

- **Kotlin:** `CoroutineWorker` cung cấp lifecycle cancellation; không tạo `GlobalScope.launch` cho một upload rồi return `Result.success()` khi upload thực tế chưa xong.
- **Swift:** task do BGTask handler tạo phải có **owner và expiration cancellation**; không tạo `Task.detached` không ai quản rồi coi work vẫn chạy sau khi handler đã kết thúc.
- **HTTP/file I/O:** cancellation của coroutine/Task không chắc chắn thu hồi được request đã được server commit; test theo adapter/hệ điều hành thật.

### 16.4. Foreground service không phải cách “trốn stop”

Android có foreground service/long-running WorkManager mechanisms trong những use case được phép, nhưng:

- Vẫn chịu Android foreground service types/permissions và background start limits.
- Không tự cung cấp quyền truy cập camera/microphone/location khi app ở nền.
- Có thể chịu job quotas/time limits theo phiên bản Android/target SDK, đặc biệt các chính sách mới.
- Phải có notification/điều khiển rõ khi người dùng thực sự cần biết quá trình dài.

**Tác vụ ngắn + checkpoint** thường đơn giản hơn một FGS kéo dài hàng giờ cho hàng trăm bản ghi nhỏ. Ngược lại, transfer dữ liệu rất lớn do người dùng trực tiếp bắt đầu có thể hợp API transfer chuyên biệt hơn, cần đánh giá từng OS.

### 16.5. Khi nào worker không nên tự lên lịch lại?

Nếu chỉ còn `NEEDS_ACTION`, scheduling loop liên tục sẽ **tốn pin mà không thay đổi kết quả**. Nếu chỉ còn `RETRY_WAIT` chưa đến hạn, đừng chạy mỗi 100 ms chờ đến `retryAt`. Nếu user đã hủy job và domain có chính sách dừng, không tự khởi động lại chỉ vì một observer đếm pending cũ.

Đường phục hồi cần phân biệt **eligible now**, **retry later** và **blocked until user action**.

## 17. Account, quyền riêng tư và dữ liệu bảo vệ khi chạy muộn

### 17.1. Chạy muộn phải kiểm quyền mới

User A có thể tạo operation lúc 08:30. Worker chạy lúc 10:30 khi:

- User A đã logout, người dùng B đang đăng nhập.
- Backend đã thu hồi quyền truy cập kho của A.
- Ảnh nguồn bị người dùng xóa; file tạm không còn.
- Network policy chuyển từ cellular sang chỉ Wi-Fi.
- Auth token hết hạn hoặc thiết bị bị khóa.

**InputData chỉ chứa `tenantId` không phải chứng nhận người đang chạy có quyền cho tenant đó.** Mỗi lần gửi phải kiểm local session policy và backend authorization. Không dùng access token của B để upload OP của A.

### 17.2. Khi một operation đã chứa dữ liệu nhạy cảm

Ảnh, vị trí, âm thanh hoặc dữ liệu đơn hàng có thể chứa thông tin riêng tư. Không lưu chúng thô trong:

- WorkManager `InputData`/`progress`/`tags`.
- BGTaskScheduler identifier/logs.
- Crash analytics hoặc HTTP error messages.
- Temporary file trong thư mục công khai khi không có nhu cầu.

Payload cần nằm trong **app-owned protected storage** và được truy cập theo scope/retention. Nếu ảnh được chọn từ picker, trước khi enqueue nền phải import/stage file khi URI/URL còn quyền đọc; **không xin thêm Photo Library permission để làm một upload từ file đã lưu**.

### 17.3. Thu dữ liệu mới khác gửi dữ liệu đã lưu

Một worker **upload tọa độ đã được thu hợp lệ lúc người dùng check-in** không cần khởi chạy camera/GPS mới, và không có lý do tự xin background location chỉ để gửi JSON. Nhưng nếu worker định **lấy tọa độ mới** khi app đã nền, phải đáp ứng permission/capability, execution policy và business consent phù hợp trên Android/iOS. WorkManager/BGTaskScheduler không phải lối đi tắt.

### 17.4. Encrypted storage và thiết bị bị khóa

Trên Android, loại credential-encrypted/device-encrypted storage và trạng thái unlock ảnh hưởng khả năng đọc file/credential. Trên iOS, **Data Protection classes** có thể hạn chế truy cập file khi máy khóa, kể cả với background URLSession tùy cấu hình. Nếu worker không thể đọc file khi máy khóa:

- Chờ điều kiện thích hợp và retry khi file có thể truy cập.
- Tránh hạ mức bảo vệ một cách tùy tiện chỉ để chạy sớm.
- Không chuyển token/ảnh nhạy cảm sang vùng lưu kém bảo vệ mà chưa security review.
- UI nói rõ dữ liệu đã lưu cục bộ và có thể chưa đồng bộ.

### 17.5. Data retention và xóa có chủ đích

Không xóa attachment ngay sau khi **socket write kết thúc**, chỉ dọn khi có bằng chứng server ACK và policy cho phép. Nếu user hủy một receipt đã server ACK, đó có thể là **nghiệp vụ thu hồi/delete** với operation riêng, không đơn giản xóa local file và assume server được rollback.

### 17.6. Correlation IDs không nên là PII

Telemetry nên dùng opaque operation IDs, lỗi đã loại thông tin nhạy cảm, số attempts, tuổi queue và bytes tổng hợp. Không dùng số điện thoại/email/địa chỉ GPS trong unique work names, request tags hoặc console logs để tiện tìm kiếm.

## 18. Hiệu năng, fairness và bảo vệ tài nguyên

### 18.1. Ngân sách một lần chạy cần được đo

| Thành phần | Chỉ số nên đo | Rủi ro |
| --- | --- | --- |
| Thời gian của một slice | P50/P95, soft deadline reached. | Công việc kéo dài vượt cơ hội OS. |
| Số operations/slice | Đã attempt, ACK, retry, needs-action. | Batch quá lớn/nhỏ, scheduler overhead. |
| Kích thước payload | Bytes network, file read, memory peak. | OOM, hao pin/roaming. |
| Nhiều worker song song | Active leases, concurrency cap. | Tranh claim, quá tải API. |
| Retry rate | Attempts/item, duplicate replays. | Retry storm, network waste. |
| Thời gian từ local commit tới ACK | P50/P95 và pending age. | SLA thực sự của người dùng. |
| Thiếu kết nối/suspend | Stopped work, expired lease recovery. | Backlog tồn đọng lâu. |

P95 có ý nghĩa khi đo trên dữ liệu đủ mẫu và thiết bị đại diện, không lấy một lần chạy Wi-Fi tốt trên emulator làm cam kết nền cho hàng nghìn điện thoại.

### 18.2. Fairness: tránh một item lớn chặn 119 item nhỏ

Nếu OP-001 là file 1 GiB và không có resumable protocol, một worker xử lý theo thứ tự FIFO cứng có thể làm các biên nhận nhỏ phía sau chờ rất lâu. Phương án:

- Tách queue theo **class công việc** (small JSON / media transfer).
- Giới hạn số việc lớn đang chạy.
- Cho cơ hội xử lý items nhỏ, có priority aging để items cũ không đói.
- Không cho lỗi không tự sửa ở đầu queue chặn items khác.
- Nếu có dependencies, chỉ những operations phụ thuộc thật mới phải chờ.

Không chỉ đơn giản bỏ qua một item lớn mãi mãi vì vượt byte budget; phải có **specialized route** hoặc NEEDS_ACTION/unsupported rõ ràng.

### 18.3. Backpressure và số requests song song

Một quy tắc minh họa `maxConcurrentRequests=2` có thể giảm áp lực RAM/mạng. Nhưng 2 operations cùng tenant có thể phụ thuộc revision; nếu backend yêu cầu thứ tự, cần serialize đúng stream. Không tăng số workers/song song chỉ để đạt throughput khi server đã trả 429.

### 18.4. “Có mạng” khác “server xử lý được”

Android WorkManager network constraint hay iOS network requirement chỉ là điều kiện OS. Trong worker vẫn cần:

- TLS và server certificate hợp lệ.
- Endpoint connectivity, timeout, backoff.
- Authentication/authorization đúng.
- Quota/rate limits và Retry-After.
- Integrity/hash và đủ storage.

Không báo `ACKED` khi chỉ phát hiện Wi-Fi connected, cũng không biến một HTTP 500 thành “worker đã xong” mà không ghi retry/needs-action của item.

### 18.5. Không tự đánh đổi chất lượng dữ liệu lấy thời gian chạy ngắn

Mục tiêu slice 20 giây **không cho phép**:

- Cắt một ảnh ở giữa file nhưng báo đã upload nguyên bản.
- Bỏ 5 receipt chưa ACK chỉ để kết thúc worker đúng hạn.
- Tạo operation ID mới để retry nhanh hơn.
- Bỏ qua kiểm tenant/hash/permissions.
- Đưa toàn bộ queue vào RAM và xóa outbox sau khi enqueue.

**Chia nhỏ tại ranh giới có thể xác nhận và tiếp tục được** mới là tối ưu đúng. Nếu một thao tác không thể chia an toàn, cần API chuyên biệt hoặc điều chỉnh yêu cầu.

## 19. Kiểm thử tác vụ ngắn, tiếp tục được và retry-safe

### 19.1. Ba tầng kiểm thử có mục đích khác nhau

| Tầng | Kiểm điều gì? | Cần Android/iOS thật? |
| --- | --- | --- |
| **Pure domain/unit** | State transition, lease/CAS, batch policy, clock, retry classification, idempotency identity, account scope. | Không; dùng fake store/API/clock. |
| **Integration/DB/scheduler** | Room transaction, WorkerFactory, WorkManager constraints/unique work, iOS BGTask registration, file-backed transfer. | Có thể chạy test environment tương ứng, kết hợp fake adapters. |
| **Device/end-to-end** | OS stop/cancel, Doze, quotas, reboot, background file accessibility, server ACK lost, foreground service policy. | Có; thiết bị và network/OS thật với backend test. |

Một unit test `processor.runOneSlice()` trả 10 attempts **không** chứng minh WorkManager được schedule đúng trong Doze, và một test worker `Result.success()` **không** chứng minh đã có 10 ACK từ server.

### 19.2. Kiểm policy với fake clock

Một helper thuần để chọn điều kiện xử lý:

```kotlin
data class SliceBudget(
    val maxItems: Int,
    val maxElapsedMs: Long,
    val maxBytes: Long
)

fun shouldStartAnother(
    attemptedItems: Int,
    elapsedMs: Long,
    sentBytes: Long,
    budget: SliceBudget
): Boolean {
    require(attemptedItems >= 0)
    require(elapsedMs >= 0)
    require(sentBytes >= 0)
    require(budget.maxItems > 0)
    require(budget.maxElapsedMs > 0)
    require(budget.maxBytes > 0)

    return attemptedItems < budget.maxItems &&
        elapsedMs < budget.maxElapsedMs &&
        sentBytes < budget.maxBytes
}
```

Đây là **điều kiện được bắt đầu item tiếp theo**, chưa kiểm item có vừa byte budget không. Nếu item lớn hơn bytes còn lại, phải có quyết định đặc biệt (chuyển loại transfer, hoãn có hạn hoặc báo NEEDS_ACTION), **không được bỏ qua mãi mãi**.

Ví dụ unit test:

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SliceBudgetTests {
    private val budget = SliceBudget(
        maxItems = 10,
        maxElapsedMs = 20_000,
        maxBytes = 8L * 1024 * 1024
    )

    @Test
    fun startsWhenWithinAllLimits() {
        assertTrue(shouldStartAnother(9, 19_000, 1024, budget))
    }

    @Test
    fun stopsAtItemLimit() {
        assertFalse(shouldStartAnother(10, 10_000, 1024, budget))
    }

    @Test
    fun stopsAtSoftDeadline() {
        assertFalse(shouldStartAnother(1, 20_000, 1024, budget))
    }

    @Test
    fun stopsAtByteBudget() {
        assertFalse(shouldStartAnother(
            1, 2_000, 8L * 1024 * 1024, budget
        ))
    }
}
```

Một fake clock có thể tăng từ 0→20.000 ms ngay giữa các operations mà **không cần test thực chạy 20 giây**. Nhưng do native I/O/cancellation là chuyện khác, cần test end-to-end riêng cho trường hợp một request lâu hơn soft deadline.

### 19.3. Fake server: commit rồi drop response

```text
Fake API rules:
  first send(tenant=A, op=OP-009, hash=H009):
    commit server receipt R009
    DROP response / throw IOException

  second send(same tenant, same op, same hash):
    REPLAY receipt R009

  send(same op but different payload hash):
    REJECT idempotency conflict

Assertions:
  server receipt count for OP-009 == 1
  client operationId stays OP-009
  first attempt remains UNKNOWN/RETRY_WAIT
  second attempt persists ACKED with R009
  UI never shows ACKED before persisted receipt
```

Đây là ca phải có nếu muốn khẳng định **chạy lại an toàn**. Việc mock API luôn trả 200 ở lần đầu quá dễ, không kiểm được hậu quả của mạng mất đúng sau commit.

### 19.4. Test lease bằng interleaving cố ý

```text
Test:
  worker A claims OP-077 with token A1
  freeze A before network response
  advance fake clock beyond lease expiry
  worker B claims same OP-077 with token B2
  B records ACK
  release A's delayed response

Expect:
  A's compare-and-set using A1 updates 0 rows
  DB remains ACKED with B's server receipt
  backend still has only one business effect
```

Không chỉ test hai workers trên cùng dispatcher chạy tuần tự; dùng barrier/coroutine scheduler để tạo race **có thể lặp lại**. Nếu backend idempotency được kiểm qua fake, có thể thêm test thật với hai requests đồng thời dùng cùng key và unique database constraint phía server.

### 19.5. Ma trận 52 ca kiểm thử

| ID | Tình huống | Kết quả mong đợi | Tầng |
| --- | --- | --- | --- |
| SL-01 | 120 records, batch cap 10. | Không claim quá 10 items/lát; tổng work không cần xong một lần. | Domain. |
| SL-02 | Soft budget 20s sắp hết. | Dừng nhận item mới tại ranh giới hợp lệ, giữ ACK đã ghi. | Unit/clock. |
| SL-03 | Một HTTP request kéo dài 25s. | Timeout/cancellation có policy, không hứa soft budget cứng. | Integration. |
| SL-04 | Có một ảnh 40 MiB, byte budget 8 MiB. | Route file lớn/chunk protocol; không starve vĩnh viễn. | Architecture. |
| SL-05 | App bị kill trước local DB commit. | Không báo lưu thành công, không tạo outbox giả. | Crash. |
| SL-06 | DB commit xong, chưa enqueue WorkManager. | Reconcile PENDING và yêu cầu cơ hội chạy. | Crash/scheduler. |
| SL-07 | Đã ghi file temp, DB chưa tham chiếu. | Orphan cleanup/recovery, không mất file người dùng. | Storage/crash. |
| SL-08 | In-flight claim xong nhưng HTTP chưa bắt đầu. | Lease expiry → reclaim, stable operation ID. | Lease. |
| SL-09 | HTTP đã gửi, network timeout. | UNKNOWN/RETRY_WAIT, không khẳng định server chưa commit. | Network. |
| SL-10 | Server commit, response drop. | Retry cùng key/payload, một server effect. | Idempotency. |
| SL-11 | Có ACK trong RAM, DB commit thất bại. | Retry/reconcile, không tạo operation mới. | DB/network. |
| SL-12 | DB ACKED, worker chưa return success đã chết. | Lần sau bỏ qua ACKED row. | Crash. |
| SL-13 | Một item HTTP 422. | NEEDS_ACTION; items khác tiếp tục. | Domain/API. |
| SL-14 | Một item HTTP 403. | Không retry mù/bypass auth; giữ record đúng scope. | Security. |
| SL-15 | HTTP 401 có refresh thành công. | Refresh đúng account, số attempts có giới hạn. | Auth. |
| SL-16 | HTTP 429 Retry-After. | Không retry sớm trái policy, tránh thundering herd. | Retry. |
| SL-17 | HTTP 503. | Backoff có jitter, stable payload. | Retry. |
| SL-18 | File upload bị xóa sau khi tạo outbox. | NEEDS_ACTION, không retry I/O mạng vô hạn. | Storage. |
| SL-19 | File còn nhưng SHA-256 không khớp. | Không gửi payload đã bị thay, chuyển xử lý phù hợp. | Integrity. |
| SL-20 | Cùng key nhưng payload revision mới. | Server/client phát hiện conflict, dùng operation mới nếu hợp đồng yêu cầu. | Idempotency. |
| SL-21 | Hai workers SELECT PENDING cùng lúc. | Atomic claim chỉ cấp lease hợp lệ một phía. | DB/concurrency. |
| SL-22 | Lease A1 hết, B2 claim; callback A tới muộn. | A không overwrite ACK B, CAS cập nhật 0 rows. | Lease/race. |
| SL-23 | Lease local hợp lệ nhưng backend đã commit từ attempt trước. | Server replay kết quả, không nhân đôi. | Idempotency. |
| SL-24 | Hai devices cùng gửi một operation key/payload. | Server unique/transaction bảo vệ effect; auth được kiểm. | Backend. |
| SL-25 | Hai user intents khác nhau nhưng payload bytes giống nhau. | Không tự dedup bằng hash như cùng operation. | Domain. |
| SL-26 | Một slice 7 ACK, 2 retry, 1 needs-action. | Persist per-item, không mark toàn batch success/failure như nhau. | Batch. |
| SL-27 | WorkManager constraint CONNECTED chưa thỏa. | Không gửi HTTP; outbox vẫn bền. | Android scheduler. |
| SL-28 | CONNECTED nhưng endpoint unreachable. | Retry tạm thời, không false ACK. | Android network. |
| SL-29 | WorkManager unique KEEP bỏ qua trigger mới ở race finish. | Reconciliation bảo đảm pending có cơ hội tiếp tục. | Scheduling/race. |
| SL-30 | APPEND_OR_REPLACE enqueue quá nhiều. | Coalescing/bounded chain không tạo backlog lịch vô hạn. | Scheduler/performance. |
| SL-31 | Android OS stop/cancel giữa HTTP. | Cancellation propagate, unknown recovered by lease/idempotency. | Android lifecycle. |
| SL-32 | Android app bị kill vì low memory. | DB/files sống, worker/reconciler có cơ hội resume. | Android device. |
| SL-33 | Android force-stop bởi user. | Không hứa work chạy âm thầm, pending vẫn recover khi app hoạt động lại. | Android device. |
| SL-34 | Android reboot, credential storage chưa unlock. | Không đọc credentials trái policy, đợi unlock. | Android security. |
| SL-35 | Android FGS/job quota hạn chế long-running work. | Không hứa stream vô hạn, chia lát/API chuyên biệt. | Android release. |
| SL-36 | iOS BGTaskScheduler không cấp callback trong khung giờ mong muốn. | Không mất outbox, UI vẫn pending, no exact-time promise. | iOS device. |
| SL-37 | iOS expiration handler cancel Task. | Task dừng nhận items mới, checkpoint/lease phục hồi. | iOS lifecycle. |
| SL-38 | iOS BGTask kết thúc sau khi commit ACK DB. | Recovered task không gửi lại như operation mới. | iOS integration. |
| SL-39 | iOS background URLSession hoàn thành khi app bị suspend. | Mapping taskId→operationId và ACK đúng, không dựa vào UIImage RAM. | iOS transfer. |
| SL-40 | iOS Data Protection chặn đọc file khi máy khóa. | Giữ pending, retry khi được phép, không hạ bảo vệ vô cớ. | iOS security. |
| SL-41 | Upload parts 1–3 đã ACK, part 4 timeout. | Query server, resume các part chưa ACK theo protocol. | Chunk upload. |
| SL-42 | Client progress 80% nhưng server chỉ ACK 60%. | Không đánh dấu 80% là checkpoint bền. | Chunk upload. |
| SL-43 | Upload session hết hạn. | Không gửi tiếp session stale; tạo/reconcile đúng contract. | Chunk upload. |
| SL-44 | OP-IMAGE ACK nhưng OP-RECEIPT chưa đủ dependency. | Receipt không được submit trước khi có asset ID cần thiết. | DAG/domain. |
| SL-45 | User logout A/login B giữa upload. | Không dùng token B cho operation A hoặc gắn ACK vào B. | Security/account. |
| SL-46 | Server thu hồi quyền A trong lúc app offline. | Khi sync A, 403 được giữ NEEDS_ACTION. | Backend/security. |
| SL-47 | User xóa/hủy attachment khi worker đang đọc. | Reference/lease/generation chặn stale publish; không xóa file đang dùng sai. | Lifecycle/storage. |
| SL-48 | User đổi ảnh nhưng retry dùng operation ID cũ. | Payload immutability guard phát hiện, tạo revision/operation mới. | Domain. |
| SL-49 | Đồng hồ máy bị chỉnh về quá khứ. | Time budget dựa monotonic, retry policy/reconciliation không mất record. | Clock. |
| SL-50 | Một item không thể tự sửa nằm đầu queue. | Các items độc lập sau được xử lý; không starvation. | Fairness. |
| SL-51 | WorkInfo/BGTask báo task complete nhưng còn NEEDS_ACTION. | UI báo đúng số pending/needs-action từ DB. | UX. |
| SL-52 | Bản Release ở Android/iOS theo SDK mục tiêu. | Tests chức năng, permission, background, telemetry đạt trên thiết bị thật. | Release E2E. |

### 19.6. Dùng fake clock, fake API và test DB thật cùng nhau

Một bộ test bền nên:

1. Pure unit tests kiểm budget/state/lease rules bằng clock giả và fake uploader.
2. Room/SQLite tests chạy transaction thật để kiểm atomic claim, DB restart, migration/indices.
3. Android `work-testing`/test driver kiểm constraints, worker factory, unique policies, retry scheduling theo WorkManager version hiện dùng.
4. iOS integration kiểm BGTask registration/expiration paths, background session mapping, task completion callback và file protection.
5. Backend integration/fault injection kiểm **commit-then-drop-ACK, duplicate concurrent requests và conflict key/payload**.
6. Device tests thử network switching, process death, Doze/App Standby, reboot, device lock/force-stop và OS quota.

Nếu chỉ có một fake API và một test worker return `Result.success()`, ta **chưa chứng minh** OS sẽ cấp cơ hội, file thật sẽ truy cập được hoặc server thật có unique constraint.

### 19.7. Quan sát để phát hiện backlog chết âm thầm

Theo dõi các số liệu:

- `pendingCount`, `retryCount`, `needsActionCount`, `ackedCount`.
- Tuổi operation chưa ACK lâu nhất (theo tenant và loại công việc).
- Số lease hết hạn/late callback bị CAS từ chối.
- Số server idempotency replays, số conflict cùng key khác payload.
- P50/P95 thời gian một slice và từ local commit tới ACK.
- Số lần OS stop/expiration, WorkManager retry attempts, thời gian chờ constraints.
- Bytes upload lại do không có resume protocol, battery/network impact.

Không log raw ảnh, tọa độ, token, địa chỉ hoặc thiết bị cá nhân chỉ để đo hiệu năng. Work IDs/correlation IDs phải được đặt/sử dụng theo privacy policy.

## 20. Tình huống tổng hợp: 120 biên nhận qua nhiều lát thực thi

### 20.1. Hợp đồng nghiệp vụ của bài tập tình huống

Một doanh nghiệp cần app **MOBILE_APPLICATION_DEVELOPMENT** chạy trên Android và iOS, nhân viên giao hàng có thể lưu biên nhận kèm ảnh khi offline. Yêu cầu không phải “work phải chạy vào 09:05” mà là **không mất biên nhận đã lưu, không gửi trùng side effect, biết kết quả nào chắc chắn đã ACK và có thể khôi phục khi app bị kill**.

**Dữ kiện giả định:**

| Thành phần | Giá trị |
| --- | --- |
| Số biên nhận cần gửi | 120; mỗi biên nhận có operation ID riêng từ `OP-001` đến `OP-120`. |
| Tài khoản/tenant | Nhân viên A ở `WAREHOUSE-A`, sau đó có thể login tài khoản B. |
| File ảnh | Đã được import vào app-private durable storage trước khi tạo outbox. |
| Payload | Một snapshot immutable theo revision và SHA-256, không nén ảnh/đổi timestamp khi retry. |
| Giới hạn slice | **Tối đa 10 mục hoặc ngân sách mềm 20 giây**, điều kiện nào đến trước. |
| Scheduling | Android WorkManager; iOS BGTask/background URLSession tùy loại tải, không có exact-time SLA. |
| API | Hỗ trợ idempotency key theo `(tenantId, operationType, operationId)`. |
| Outbox | Có state, lease token/expiry, retryAt, serverReceiptId và callback CAS. |
| Mạng | Có thể mất sau khi HTTP request đã được server nhận. |

**Tính tối thiểu:** nếu tất cả 120 biên nhận đều độc lập, mỗi slice xử lý đủ 10 mục và không lỗi, cần ít nhất

\[
\left\lceil \frac{120}{10}\right\rceil = 12
\]

lần xử lý theo lô. **12 không phải một lịch WorkManager cố định**; nếu một lát chỉ xử lý 7/9 mục vì hết thời gian hoặc bị hủy, sẽ cần nhiều cơ hội hơn.

### 20.2. Thời gian giả định

| Thời điểm | Diễn biến | Hành vi đúng |
| --- | --- | --- |
| **08:30** | Nhân viên A xác nhận 120 biên nhận khi offline. | Local DB transaction lưu records + operations; file ảnh đã stage; UI “Đã lưu trên thiết bị”. |
| **08:31** | Mạng mất; Android/iOS app ra background. | Giữ outbox PENDING, scheduler có cơ hội chạy sau. |
| **09:05** | Network trở lại. | CONNECTED có thể thỏa, **không bảo đảm worker chạy ngay**. |
| **09:12** | OS cho một lát xử lý. | Claim tối đa 10 items, re-check account/file và bắt đầu gửi. |
| **09:12** | `OP-001..OP-007` được server ACK. | Ghi bền ACK của **7 rows**, không chờ gửi hết cả lô. |
| **09:12** | `OP-008` nhận HTTP 503. | RETRY_WAIT theo backoff. |
| **09:12** | `OP-009` được server commit nhưng response mất. | Local UNKNOWN/RETRY_WAIT, **giữ OP-009 và payload cũ**. |
| **09:12** | Ngân sách mềm đến ngưỡng, `OP-010` chưa gửi. | Dừng nhận item mới; OP-010 vẫn PENDING. |
| **09:13** | User A logout, B login. | Không flush A bằng token B, callback/lease ràng buộc tenant. |
| **09:25** | User đăng nhập lại A và mở màn hình đồng bộ. | Reconciliation thấy eligible/pending/expired leases, tạo cơ hội thực thi phù hợp. |
| **09:30** | OS cấp một lát khác. | Gửi các item hợp lệ tiếp theo; khi OP-009 đủ điều kiện, retry cùng ID/hash. |
| **09:31** | Backend replay receipt cũ cho OP-009. | Local ACK đúng OP-009, **server không có receipt thứ hai**. |
| **Sau đó** | Những lô còn lại được xử lý khi OS cho chạy. | Tiếp tục tới khi tất cả ACKED hoặc một số NEEDS_ACTION; UI hiển thị chính xác. |

Mốc 09:12/09:30 chỉ mô tả **một lần chạy thử giả định**. Chúng không phải số liệu đảm bảo của WorkManager hay BGTaskScheduler. Nếu OS không cấp cơ hội suốt vài giờ, app vẫn phải **giữ dữ liệu và báo pending**, không tự thay `capturedAt` cho hợp thời điểm upload.

### 20.3. Dòng dữ liệu qua một slice

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant UI as Mobile UI
    participant DB as Local DB/Files
    participant OS as Background Scheduler
    participant API as Backend
    U->>UI: Xác nhận biên nhận offline
    UI->>DB: Commit immutable operations OP-001..OP-120
    DB-->>UI: Local commit success
    UI-->>U: Đã lưu trên thiết bị
    UI->>OS: Request sync opportunity
    Note over OS,API: OS chờ network/quota/conditions
    OS->>DB: Claim OP-001.. (lease)
    OS->>API: Send OP-001..OP-007
    API-->>OS: ACK từng operation
    OS->>DB: Persist ACK từng item
    OS->>API: Send OP-008
    API-->>OS: 503
    OS->>DB: RETRY_WAIT OP-008
    OS->>API: Send OP-009
    API->>API: Commit OP-009 once
    API--xOS: Drop HTTP response
    OS->>DB: Retry/unknown outcome for OP-009
    Note over OS,DB: Soft budget reached / finish slice
    U->>UI: Logout A, login B
    Note over UI,DB: Không upload A dưới B
    U->>UI: Login lại A
    UI->>DB: Reconcile pending/unknown
    UI->>OS: Request next opportunity
    OS->>API: Retry OP-009 same payload/key
    API-->>OS: Replay original receipt
    OS->>DB: Mark OP-009 ACKED
```

### 20.4. Cách đọc số liệu sau lát đầu tiên

Một lát thực hiện tới `OP-009` có thể báo:

```json
{
  "sliceAttempted": 9,
  "acceptedAndPersisted": 7,
  "temporarilyDeferred": 2,
  "needsAction": 0,
  "nextNotStarted": "OP-010",
  "businessState": "PARTIALLY_SYNCED",
  "workerState": "COMPLETED_SLICE"
}
```

**Đừng nhầm:** server đã commit **8** operations trong tình huống (OP-001..007 và OP-009), nhưng **client chỉ có 7 ACK bền** ngay sau lát đầu. Đây không phải sai lệch cần che giấu; đó là **outcome unknown** mà idempotency/reconciliation được thiết kế để xử lý. Khi OP-009 nhận receipt replay, client tăng ACK lên 8 mà server vẫn chỉ có 8 effects từ nhóm này.

### 20.5. Khi người dùng đổi tài khoản

Nếu user B đang active, worker của tenant A:

- Không đọc/sử dụng access token của B cho A.
- Không thêm receipt A vào danh sách của B.
- Không gán `serverReceiptId` của A vào operation B trùng tên.
- Không tự xóa pending A chỉ vì user đã logout.
- Có thể dừng/hold work A và đợi A được ủy quyền lại, hoặc dùng service account scope riêng **nếu sản phẩm thực sự có ủy quyền hợp lệ**.

Server phải kiểm auth trên **mỗi attempt**, kể cả idempotency replay. Khi nhận kết quả trễ, local cập nhật bằng `tenantId + operationId + leaseToken` đúng owner, không dựa vào mutable global `currentUser`.

### 20.6. Nếu ảnh lớn thì sao?

Giả sử OP-050 có file ảnh **40 MiB**, trong khi slice đặt **8 MiB byte budget**. Không được làm OP-050 PENDING mãi; chọn:

1. Một **resumable upload API**: 8 parts × 5 MiB, lưu acknowledged part IDs của server rồi finalize.
2. Một specialized background transfer API phù hợp OS và file-backed storage.
3. Nếu backend chỉ hỗ trợ whole-file upload nhưng OS có thể cho một upload trong cơ hội phù hợp, chuyển sang workflow có ngân sách/notification/cancellation policy riêng.
4. Nếu không đáp ứng được, báo giới hạn sản phẩm rõ thay vì giả “đã đồng bộ”.

**Một item lớn là yêu cầu thiết kế riêng**, không nên được “giải quyết” bằng việc vô hiệu hóa mọi giới hạn tài nguyên của toàn queue.

### 20.7. Các phản mẫu được loại bỏ

| Phản mẫu | Hậu quả | Quy tắc thay thế |
| --- | --- | --- |
| Gửi 120 items trong một giao dịch DB dài. | DB bị khóa, crash làm rollback local nhưng server đã commit. | Claim/ACK từng item trong transactions ngắn; network ngoài transaction. |
| Giữ `index=87` trong RAM. | Process death làm mất tiến độ. | DB state per operation, server receipt per ACK. |
| Retry tạo operationId mới. | Server side effect trùng. | Same ID/same payload, idempotency server. |
| Tin vào `HTTP request sent` như đã ACK. | Có thể chưa tới server/response mất. | Only receipt/persisted ACK chứng minh state. |
| Xem WorkManager `SUCCEEDED` là tất cả ACKED. | Còn RETRY_WAIT/NEEDS_ACTION bị che. | UI đếm từ DB theo operation. |
| Đọc file ảnh picker URL tạm trong worker. | File không còn quyền sau nhiều giờ. | Stage app-private durable file trước enqueue. |
| Đóng app thì gửi lại cùng payload nhưng timestamp mới. | Fingerprint thay đổi, sai nguồn gốc sự kiện. | CapturedAt/payload immutable, uploadAt là timestamp khác. |
| Khi A logout, dùng token B vì “đang đăng nhập”. | Rò dữ liệu A sang B. | Scope-auth check tại lúc gửi, CAS theo tenant. |
| Hứa task chạy đúng 09:05. | OS có thể hoãn/giới hạn. | SLA về dữ liệu, giao tiếp pending/ACK trung thực. |
| Không giới hạn retry 422. | Tốn pin, queue bị kẹt. | NEEDS_ACTION và sửa bằng operation revision mới. |

### 20.8. Ma trận nghiệm thu tình huống

| Mã | Kiểm gì? | Bằng chứng đạt |
| --- | --- | --- |
| CASE-01 | 120 biên nhận được xác nhận offline. | Local DB/outbox đủ 120 operations bền. |
| CASE-02 | Policy max 10 items hoặc 20 giây. | Slice không claim quá budget, dừng nhận item mới khi hết ngân sách. |
| CASE-03 | OP-001..007 nhận server ACK. | Chỉ 7 rows ACKED ban đầu, server receipt IDs được lưu. |
| CASE-04 | OP-008 trả 503. | RETRY_WAIT, cùng ID/payload cho attempt sau. |
| CASE-05 | OP-009 commit và ACK mất. | Client unknown/retry; server có đúng một effect. |
| CASE-06 | OP-010 chưa gửi trước stop. | Vẫn PENDING, không báo đã gửi. |
| CASE-07 | A logout/B login. | Không request A dưới B/token B; tenant isolation được kiểm. |
| CASE-08 | A login lại/reconcile. | Có cơ hội xử lý các rows chưa ACK, không tạo bản ghi mới. |
| CASE-09 | Retry OP-009. | Server replay cùng receipt, không tạo trùng. |
| CASE-10 | App kill/reboot trong bất kỳ mốc. | DB/files còn, lease/reconciliation tìm được state thích hợp. |
| CASE-11 | Một item 40 MiB vượt budget 8 MiB. | Có route/part checkpoint hợp lệ, không starve vô hạn. |
| CASE-12 | Một item trả 422 hoặc 403. | NEEDS_ACTION/hold đúng, không cản items độc lập. |
| CASE-13 | Callback của worker A cũ tới sau B. | CAS lease token chặn overwrite outcome mới. |
| CASE-14 | Android/iOS OS hoãn cơ hội chạy. | UI pending chính xác, không hứa exact schedule. |
| CASE-15 | Mọi operation cuối cùng ACKED hoặc NEEDS_ACTION. | UI tổng hợp từ DB và đối soát server; không dựa chỉ WorkInfo. |
| CASE-16 | Thu hồi quyền/đổi network policy khi pending. | Worker kiểm lại runtime conditions, không bypass consent/quyền. |

**Kết luận tình huống:** Hệ thống có thể phải dùng **nhiều hơn 12 cơ hội xử lý**, nhưng đó không phải lỗi nếu dữ liệu được chốt bền, retry tuân policy, server effects không trùng và người dùng thấy chính xác mục nào đã ACK. Thiết kế đúng tối ưu **khả năng hoàn thành an toàn qua gián đoạn**, không tối ưu “đủ 120 mục bằng mọi giá trong một lần chạy”.

## 21. Bài tập thực hành và gợi ý tự đối chiếu

### 21.1. Đề bài độc lập: 36 phiếu kiểm kho và một video

Thiết kế tính năng đồng bộ cho ứng dụng kiểm kho trên Android và iOS. Dữ kiện **riêng cho bài tập này**:

- Có **36 phiếu** `INV-001..INV-036`, mỗi phiếu có một `operationId` ổn định và snapshot dữ liệu được commit offline.
- Chính sách **mỗi lát tối đa 6 phiếu hoặc ngân sách mềm 15 giây**; worker có thể bị hệ điều hành dừng sớm hơn.
- Backend hỗ trợ **idempotency** khi gửi phiếu theo `(tenantId, operationId, payloadHash)`.
- Một phiếu có đính kèm video **12 MiB**. Server hỗ trợ **upload session** với parts tối đa **4 MiB**, trả receipt/ETag cho từng part rồi finalize.
- Một số file được chọn từ Photo Picker/Photos Picker; phải import vào app-owned file trước khi yêu cầu upload nền.
- User A lưu phiếu, có thể logout và user B login giữa các lần chạy.
- Hệ thống có thể không cấp background execution trong **3 giờ** khi thiết bị offline/đang tiết kiệm pin.
- Backend có thể trả HTTP 503, 422, 429 và có thể commit một operation rồi làm mất response.
- Đội sản phẩm muốn hiển thị **SAVED_LOCALLY, PENDING, RETRY_WAIT, ACKED, NEEDS_ACTION** chính xác theo từng phiếu.

**Lưu ý:** các số 36/6/15 giây/12 MiB là dữ kiện của bài tập, **không cộng dồn** với 120/10/20 giây/40 MiB ở mục 20.

### 21.2. Nhiệm vụ

1. Giải thích bằng lời vì sao ba thuộc tính **ngắn, có thể tiếp tục, chạy lại an toàn** là độc lập; mỗi thuộc tính cho một phản ví dụ nếu thiếu.
2. Tính **số lát tối thiểu** để xử lý 36 phiếu khi mỗi lát đủ 6 items, không timeout và không có dependency.
3. Thiết kế **state machine** và bảng transitions với PENDING, IN_FLIGHT, RETRY_WAIT, ACKED, NEEDS_ACTION; nói rõ terminal states và lease expiry.
4. Định nghĩa schema SQLite/Room/Core Data cho `BusinessRecord`, `OutboxOperation`, `UploadCheckpoint`; chọn primary keys, tenant scope và unique constraints.
5. Thiết kế transaction ghi một phiếu và một operation đồng thời, rồi chỉ enqueue scheduler **sau khi commit thành công**.
6. Phân tích crash **giữa DB commit và enqueue**; viết thuật toán reconciliation không bỏ rơi operation.
7. Phân tích crash **giữa HTTP server commit và local ACK**; giải thích vì sao không được tạo operation ID mới.
8. Viết pseudocode claim 6 items bằng **transaction/CAS**, lease token, retryAt, check authorization, và cách từ chối callback stale.
9. Viết coroutine/Task processor giới hạn theo **maxItems, maxElapsed, maxBytes**; kiểm hủy ở ranh giới mỗi item.
10. Chọn WorkManager one-time/unique cho Android; chọn BGTaskScheduler/background URLSession phù hợp iOS; nêu **điều không thể cam kết** về thời điểm chạy.
11. Thiết kế upload video 12 MiB thành parts 4 MiB; chỉ lưu checkpoint phần đã được server xác nhận, xử lý session hết hạn.
12. Định nghĩa HTTP error policy cho 503/429/422/401/403; có backoff+jitter và needs-action khi không tự sửa được.
13. Thiết kế **fake API** trả commit-then-drop-response, để retry cùng key/payload trả receipt cũ.
14. Mô phỏng hai workers claim cùng phiếu, và callback A đến muộn sau khi lease của B thay thế; chứng minh DB không bị ghi đè.
15. Thiết kế bảo vệ tenant: không gửi operation A dưới token B và không xóa pending A chỉ vì logout.
16. Lập tối thiểu **20 test cases**, bắt buộc có process death, thiếu file, input URI hết quyền, mất mạng, clock shift, upload session expired, retry collision và OS không cấp callback.
17. Viết một **ADR** nêu ranh giới một operation, kích thước slice, cơ chế scheduler của Android/iOS, idempotency contract và những trường hợp cần đổi API.
18. Thiết kế UI tách **scheduler đang chờ/đang chạy** khỏi **phiếu đã ACK hoặc cần xử lý**, không dùng progress bar làm checkpoint bền.

### 21.3. Mini-case để kiểm logic

Trong lát xử lý đầu:

| Operation | Lần xử lý đầu | Sự thật phía server giả định |
| --- | --- | --- |
| OP-I01 | HTTP 200 với receipt R01. | Đã commit. |
| OP-I02 | HTTP 503. | Chưa có ACK, outcome có thể tạm thời. |
| OP-I03 | Server commit, client timeout. | Đã commit nhưng client chưa biết. |
| OP-I04 | HTTP 422 do thiếu mã sản phẩm. | Bị từ chối. |
| OP-I05 | HTTP 200 với receipt R05. | Đã commit. |
| OP-I06 | Chưa bắt đầu vì ngân sách mềm đã hết. | Chưa có attempt từ lát này. |

Hãy xác định: số items attempted, số ACK bền, số deferred/unknown, số needs-action, số still PENDING; những operations nào cần retry, những operations nào không được gửi như một ý định mới? Nếu user B login ngay sau khi lát kết thúc, điều gì phải xảy ra với các mục của A?

### 21.4. Gợi ý tự đối chiếu

**Số lát tối thiểu:**

\[
\left\lceil \frac{36}{6} \right\rceil = 6
\]

Đây chỉ là **lý thuyết nếu mỗi lát luôn xử lý đủ 6 mục**. Trong thực tế slice có thể dừng sớm vì 15 giây, OS stop, file lớn, lỗi hoặc backoff; số lần có thể lớn hơn.

**Video 12 MiB:**

\[
\frac{12\;\mathrm{MiB}}{4\;\mathrm{MiB/part}} = 3\;\text{parts}.
\]

Ba parts chỉ được đánh dấu ACK khi server trả receipt/ETag; không tin client gửi được 12 MiB nghĩa là finalize thành công.

**Mini-case sau lát đầu:**

| Chỉ số | Giá trị | Lý do |
| --- | --- | --- |
| Attempted | **5** | OP-I06 chưa bắt đầu. |
| ACKED bền | **2** | OP-I01, OP-I05. |
| RETRY_WAIT/UNKNOWN | **2** | OP-I02 (503), OP-I03 (commit nhưng response mất). |
| NEEDS_ACTION | **1** | OP-I04 (422). |
| PENDING chưa bắt đầu | **1** | OP-I06. |

OP-I03 phải **đối soát/retry bằng cùng operation ID/hash**; backend replay receipt đã commit. OP-I04 chỉ quay lại sau khi người dùng sửa và tạo version/operation mới theo hợp đồng. OP-I01/I05 **không gửi lại như operations mới**. Khi B login, không dùng token B gửi các phiếu tenant A.

**Nguyên tắc khóa:**

- `operationId` phải do domain tạo, tồn tại độc lập với work request/task ID.
- Lease token chỉ bảo vệ **local state**; server idempotency bảo vệ **remote side effect**.
- Worker bị cancel giữa request vẫn có thể có side effect ở server; không giả cancellation là rollback.
- Scheduler có thể không chạy suốt 3 giờ, nhưng phiếu đã lưu và files bền **không được mất** chỉ vì scheduler chưa có cơ hội.
- Nếu upload session hết hạn, query/recreate theo contract; không tự bắt đầu từ part N khi chưa xác minh server checkpoint.

### 21.5. Câu hỏi tự kiểm tra

1. Một vòng lặp xử lý 1.000 items mà mỗi POST có idempotency có đủ gọi là “tác vụ nền tốt” không? Vì sao?
2. Khác nhau giữa **đã đọc 80% bytes từ file** và **server đã xác nhận 80% chunks** là gì?
3. Nếu user force-stop app Android, vì sao không được hứa WorkManager tự chạy đúng giờ dù DB còn pending?
4. Vì sao **không** nên lưu `lastSentIndex` chỉ trong RAM và chờ `onStop()` mới ghi?
5. Khi worker A bị hủy nhưng HTTP request đã tới server, điều gì ngăn side effect trùng nếu worker B chạy lại?
6. `leaseToken` và `Idempotency-Key` bảo vệ hai rủi ro khác nhau như thế nào?
7. Khi WorkInfo/BGTask báo thành công, có chắc mọi operation đã ACKED không?
8. Khi nào một HTTP 422 nên chuyển NEEDS_ACTION thay vì retry vô hạn?
9. Vì sao không dùng `User B` token cho file của tenant A trong một worker chạy muộn?
10. Tại sao upload file nhiều parts chỉ có thể resume nếu backend định nghĩa upload session/offset/part receipts?
11. Nếu source photo picker URI hết hạn, WorkManager/BGTaskScheduler có tự cấp lại quyền đọc không?
12. Một slice vượt soft budget vì network request kéo dài có thể được coi là “hard failure của mọi operation” không?
13. Làm thế nào để tránh một item 1 GiB chặn 119 items nhỏ trong cùng outbox?
14. Nếu backend giữ idempotency key trong 24 giờ nhưng app có thể retry sau 7 ngày, hợp đồng cần bổ sung điều gì?
15. Vì sao local SQLite transaction không thể rollback một POST đã được backend commit?

## 22. Checklist triển khai, phát hành và tài liệu tra cứu

### 22.1. Checklist thiết kế ranh giới công việc

- [ ] Mỗi operation có **identity, owner scope, immutable payload, side effect, completion proof và recovery rule**.
- [ ] Có giới hạn số items/bytes/time/memory/concurrent requests trong mỗi slice.
- [ ] Soft budget là policy ứng dụng; không ghi đó là hạn mức OS hay SLA exact time.
- [ ] Worker kiểm cancellation giữa items và có network timeout/resource cleanup.
- [ ] Có cách xử lý **item riêng lẻ lớn hơn byte budget**; không bỏ nó ở PENDING vô hạn.
- [ ] Công việc có dependency được lưu DAG/stage rõ, không dựa vào thứ tự thread tình cờ.
- [ ] Không dùng background worker để thay exact alarm, UI countdown, camera/GPS/BLE background không được phép.
- [ ] Work được chia theo **ranh giới nghiệp vụ có thể xác nhận**, không chỉ cắt vòng lặp tại một chỉ số.

### 22.2. Checklist durable state và checkpoint

- [ ] Operation được persist trước mọi remote side effect.
- [ ] Local DB transaction ghi business record + outbox nhất quán.
- [ ] File attachment đã import/stage app-owned trước khi lưu outbox; không phụ thuộc picker URI tạm.
- [ ] Payload/hash/revision bất biến trong cùng operation ID.
- [ ] ACK được ghi **per operation** bằng transaction ngắn, không đợi cả batch hoàn thành.
- [ ] Không giữ DB transaction mở qua HTTP request.
- [ ] State machine có PENDING, IN_FLIGHT, RETRY_WAIT, ACKED, NEEDS_ACTION rõ ràng.
- [ ] Có lease token/expiry, claim CAS và chống callback cũ ghi đè state mới.
- [ ] Expired lease được reconcile an toàn, **không** coi lease expiry là bằng chứng remote request thất bại.
- [ ] Nếu có upload chunk/part, chỉ ghi checkpoint được **server xác nhận**.
- [ ] Có recovery cho orphan file, missing file, database crash window, app kill và session expiration.
- [ ] Scheduler không phải bản sao duy nhất của pending operation; có reconciliation khi thiếu work.

### 22.3. Checklist retry/idempotency/backend

- [ ] Backend thực sự hỗ trợ idempotency, không chỉ client gắn header.
- [ ] Idempotency key có scope tenant/operation type/ID; server xác minh fingerprint.
- [ ] Server atomic commit operation ledger và business side effect theo contract.
- [ ] Cùng key + cùng payload trả replay/receipt hoặc status lookup; cùng key + payload khác bị xử lý rõ.
- [ ] Có tài liệu **retention window** của idempotency ledger và phương án khi retry sau window.
- [ ] Không tạo operation ID mới chỉ vì timeout/cancel/mất ACK.
- [ ] Retry/lookup cùng payload hash và immutable files đã commit.
- [ ] HTTP 503/429/timeout có backoff+jitter, Retry-After khi phù hợp; không retry storm.
- [ ] HTTP 401/403/409/412/422 và missing local file được phân loại theo contract, không retry vô hạn một kiểu.
- [ ] Có retry ceiling/NEEDS_ACTION/monitoring khi lỗi không tự sửa được.
- [ ] Lệnh không thể làm lại an toàn (payment, in tem, điều khiển thiết bị) có receipt/reconciliation hoặc yêu cầu xác nhận thủ công.
- [ ] Tác dụng phụ và business deadlines được backend kiểm, không phụ thuộc thời điểm worker được OS cho chạy.

### 22.4. Checklist Android

- [ ] WorkManager dùng cho **deferrable persistent work**, không dùng để chạy một vòng lặp nền bất tận.
- [ ] `OneTimeWorkRequest`/constraints/unique policy được chọn theo lưu lượng, không enqueue storm.
- [ ] Đã kiểm race của `KEEP` khi row mới đến lúc worker cũ sắp hoàn thành.
- [ ] `APPEND/APPEND_OR_REPLACE` không tạo chain quá dài; có coalescing/reconciliation.
- [ ] `CoroutineWorker` tôn trọng cancellation, không tạo `GlobalScope` upload không ai quản.
- [ ] InputData chỉ chứa reference nhỏ, không chứa ảnh/PII/token.
- [ ] WorkInfo progress/result không được dùng làm business ACK.
- [ ] Constraints được kiểm lại ở mức nghiệp vụ (auth, file, quyền, network policy, backend).
- [ ] Nếu cần long-running/foreground transfer, đã kiểm FGS type, manifest, notification, quota và target SDK.
- [ ] Đã thử process death, reboot, force-stop, Doze, App Standby và Android API levels được hỗ trợ.
- [ ] Không tự thu GPS, chụp camera, quét BLE chỉ vì worker có thể chạy nền.

### 22.5. Checklist iOS

- [ ] Dùng BGTaskScheduler cho background opportunity phù hợp, không hứa callback exact time.
- [ ] Task identifiers/capabilities/registration/scheduling có cấu hình đúng phiên bản iOS.
- [ ] Expiration handler hủy task và để checkpoint/reconciliation phục hồi, không giả cleanup cuối luôn chạy.
- [ ] Background URLSession upload đọc từ **file bền**, không phụ thuộc UIImage/Data tạm trong RAM.
- [ ] Mapping `URLSessionTask.taskIdentifier`→operation ID được persist/restore đúng.
- [ ] Khi iOS relaunch/callback tới muộn, ACK được ghép đúng operation/tenant và generation.
- [ ] Có test iOS device lock/Data Protection/file accessibility khi background transfer.
- [ ] Không coi BGTaskScheduler và Android WorkManager là cùng một API/hạn mức/quota.
- [ ] Không dùng `Task.detached` không owner để né thời lượng BGTask.
- [ ] Có trạng thái pending trung thực khi OS không cấp background execution.

### 22.6. Checklist bảo mật, privacy và tài khoản

- [ ] Mỗi attempt kiểm current auth/tenant policy và backend authorization.
- [ ] User A logout/B login không làm worker gửi dữ liệu A bằng token B.
- [ ] Late callbacks không ghi ACK theo mutable global current account.
- [ ] Không lưu tokens, GPS raw, địa chỉ, ảnh trong WorkManager Data/tags/logs.
- [ ] App-private files có quyền truy cập/backup/encryption/retention phù hợp dữ liệu.
- [ ] Camera/location/media permissions được đánh giá khi **thu dữ liệu mới**, không xin thêm quyền chỉ để upload file đã lưu.
- [ ] Không tự hạ Data Protection/storage security chỉ để work chạy sớm khi máy khóa.
- [ ] User cancel/delete có business policy rõ; cancellation không được gọi là server rollback.
- [ ] Telemetry dùng opaque IDs và thống kê tổng hợp, không lộ raw payloads.

### 22.7. Checklist QA và vận hành

- [ ] Unit tests state machine, budget, retry policy, fake clock và account scope.
- [ ] Database tests transaction, CAS/lease expiry, simultaneous claims, stale callback.
- [ ] Fake API có commit-then-drop-response và key collision cases.
- [ ] Test partial batch: ACK + RETRY_WAIT + NEEDS_ACTION cùng một lát.
- [ ] Test file missing/hash mismatch/expired upload session và server-confirmed part checkpoint.
- [ ] Test DB commit→enqueue gap và reconciliation.
- [ ] Android WorkManager test helpers/constraints/unique policy và iOS BGTask/background transfer integration.
- [ ] Device tests Android/iOS background/lock/low memory/network changes/OS quota/force-stop.
- [ ] Đã đo pending age, P50/P95 sync latency, slice duration, bytes retry và server idempotency replay.
- [ ] Có cảnh báo khi queue bị kẹt lâu, số NEEDS_ACTION tăng hoặc một item luôn bị bỏ qua vì budget.
- [ ] Release notes/ADR ghi rõ **những thời điểm OS không bảo đảm**, backend idempotency retention và danh sách môi trường QA.

### 22.8. Tài liệu chính thức để đối chiếu với SDK hiện hành

Các quy tắc background scheduling, quota, transfer và foreground services có thể đổi theo phiên bản Android/iOS, target SDK và thư viện. Trước khi phát hành, kiểm tài liệu đúng version đang triển khai:

- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work)
- [Android Developers — Manage work / unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Observe and manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Long-running workers](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/long-running)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing)
- [Android Developers — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks)
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Android Developers — Room persistence](https://developer.android.com/training/data-storage/room)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — BGTaskScheduler](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler)
- [Apple Developer — URLSession background transfers](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background(withidentifier:))
- [Apple Developer — Data Protection](https://developer.apple.com/documentation/security/protecting-data-using-on-disk-encryption)
- [HTTP Semantics — Idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html)

**Ghi nhớ:** Một tác vụ nền đủ tốt phải **ngắn để nhường tài nguyên**, **có checkpoint bền để tiếp tục sau gián đoạn** và **retry-safe để chạy lại không tạo side effect sai**. WorkManager hay BGTaskScheduler **chỉ cấp cơ hội thực thi**, không giữ thay dữ liệu nghiệp vụ hoặc bảo đảm ACK server. Hãy lưu **operation ID + payload bất biến + tenant + file bền**, claim bằng lease/CAS, xử lý theo lô có budget, chốt ACK từng item và dùng **idempotency/reconciliation phía server** khi kết quả chưa rõ. Nếu hệ điều hành dừng ngay giữa request, hệ thống vẫn phải **không mất dữ liệu đã commit, không trộn tài khoản và không nhân đôi tác dụng phụ**.






