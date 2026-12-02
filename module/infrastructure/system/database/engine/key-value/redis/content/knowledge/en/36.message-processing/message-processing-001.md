# Chọn List, Pub/Sub hoặc Streams theo yêu cầu

## Mục tiêu và phạm vi

Trong chương **Xử lý thông điệp**, bài này giúp lựa chọn cơ chế truyền công việc và sự kiện trong Redis dựa trên điều gì phải xảy ra khi producer, consumer hoặc Redis gặp lỗi. Sau bài học, bạn có thể:

- Phân biệt hàng đợi chia việc, phát thông báo trực tiếp và nhật ký sự kiện có khả năng đọc lại.
- Nhận ra cửa sổ mất thông điệp hoặc xử lý trùng của từng phương án.
- Dùng lệnh cơ bản để minh họa List, Pub/Sub và Streams.
- Gắn quyết định với lưu bền, quản lý bộ nhớ, thiết kế khóa và cách vận hành ứng dụng Java.

Redis là hệ thống dữ liệu khóa–giá trị với nhiều cấu trúc dữ liệu. List và Stream là dữ liệu nằm tại khóa; Pub/Sub là cơ chế phát thông báo qua channel. Không thể suy từ tên “Redis” rằng cả ba có cùng khả năng lưu trữ hay bảo đảm giao nhận.

Các ví dụ dùng tập lệnh có trên Redis 6.2 trở lên, vì có `BLMOVE` và `XAUTOCLAIM`. Khi thực hành, nhập lệnh trong phiên tương tác `redis-cli` trên môi trường thử nghiệm. Dùng hai phiên khi cần producer và consumer chạy đồng thời. Các ID trả về được minh họa; hãy thay bằng ID thật trong phiên của bạn.

## 1. Bắt đầu bằng hợp đồng xử lý

Giả sử hệ thống bán hàng cần ba luồng:

1. Một trong nhiều worker tạo ảnh xem trước cho sản phẩm. Ảnh có thể tạo lại bằng một lượt quét định kỳ.
2. Các dashboard đang mở nhận thông báo số đơn mới. Khi kết nối lại, dashboard tải trạng thái hiện tại từ API.
3. Dịch vụ giao hàng và dịch vụ phân tích cùng nhận sự kiện đơn đã xác nhận. Mỗi dịch vụ cần xử lý phần còn thiếu sau một lần dừng.

Cả ba đều có “message”, nhưng yêu cầu khác nhau. Trước khi chọn lệnh, hãy trả lời:

| Câu hỏi | Ảnh hưởng đến lựa chọn |
|---|---|
| Một message cần một worker hay nhiều dịch vụ cùng xử lý? | Chia việc khác với phát cùng một sự kiện cho nhiều nhóm. |
| Consumer vắng mặt có được bỏ lỡ message không? | Nếu không, cần nơi giữ backlog và vị trí đọc. |
| Sau khi đọc, worker chết thì ai khôi phục? | Cần theo dõi công việc đang xử lý và cơ chế nhận lại. |
| Có cần đọc lại lịch sử không? | Phải lưu payload đủ lâu; chỉ có thông báo trực tiếp là chưa đủ. |
| Tác động nghiệp vụ có chịu được xử lý trùng không? | Cần idempotency khi có retry hoặc kết quả gửi không rõ ràng. |
| Có cần thứ tự hoàn tất tuyệt đối không? | Nhiều worker và retry có thể phá thứ tự hoàn tất. |
| Có thể giữ backlog bao lâu, tối đa bao nhiêu byte? | Cần giới hạn dung lượng và quy tắc khi đầy. |

Đây là hợp đồng của ứng dụng. Cấu trúc dữ liệu chỉ cung cấp một phần cơ chế để thực hiện hợp đồng đó.

### Những từ cần phân biệt

**Producer** tạo message; **consumer** nhận và xử lý message. **Delivery** là giao message cho consumer, còn **processing** là tác động thực tế như gửi email hoặc cập nhật đơn. **Acknowledgement**, gọi tắt là ack, báo rằng consumer đã xử lý xong theo quy ước của ứng dụng.

- **At-most-once:** message có thể không tới hoặc không được xử lý; cơ chế không tự giao lại để khắc phục.
- **At-least-once:** cơ chế phục hồi có thể giao lại cho đến khi xử lý thành công; phải chấp nhận khả năng trùng. Bảo đảm còn phụ thuộc dữ liệu có được giữ và hệ thống có tiếp tục retry hay không.
- **Exactly-once effect:** tác động nghiệp vụ chỉ được ghi nhận một lần. Đây là yêu cầu rộng hơn việc Redis phân phối một entry cho một consumer.

## 2. Bảng chọn nhanh

| Tiêu chí | List dùng pop trực tiếp | Pub/Sub | Streams với consumer group |
|---|---|---|---|
| Mô hình chính | Hàng đợi chia việc | Phát tới subscriber đang kết nối | Nhật ký và chia việc trong từng group |
| Message khi chưa có consumer | Còn trong List nếu khóa còn tồn tại | Không giữ để giao sau | Còn trong Stream nếu chưa bị xóa hoặc trim |
| Sau khi consumer nhận | Phần tử đã bị lấy khỏi List | Không có ack hay pending ở server | Có thể nằm trong Pending Entries List |
| Phục hồi worker chết | Tự xây; có thể dùng processing List | Không có phát lại message đã bỏ lỡ | Dùng pending, claim và ack |
| Đọc lại lịch sử | Không có sau khi đã pop, trừ khi tự lưu | Không có | Có theo ID trong phạm vi dữ liệu còn giữ |
| Nhiều dịch vụ nhận cùng sự kiện | Tự nhân bản vào nhiều queue | Có, với các subscriber đang online | Mỗi dịch vụ dùng group độc lập |
| Retry, DLQ, lịch chạy lại | Ứng dụng tự xây | Ứng dụng phải có nguồn khác | Có nền tảng pending; chính sách vẫn do ứng dụng xây |
| Trường hợp phù hợp | Công việc đơn giản, yêu cầu phục hồi rõ ràng | Tín hiệu tức thời được phép bỏ lỡ | Công việc cần khôi phục hoặc sự kiện cần đọc lại |

Các cơ chế tương ứng được mô tả trong tài liệu [List](https://redis.io/docs/latest/data-types/lists/), [Pub/Sub](https://redis.io/docs/latest/develop/pubsub/) và [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/). “Có dữ liệu trong Redis” chưa đồng nghĩa dữ liệu đã an toàn trên đĩa hoặc đã tới replica.

```mermaid
flowchart TD
    A[Thông điệp cần truyền] --> B{Consumer offline có được bỏ lỡ?}
    B -->|Có, chỉ cần tín hiệu trực tiếp| C[Pub/Sub]
    B -->|Không| D{Cần lịch sử hoặc nhiều nhóm độc lập?}
    D -->|Có| E[Streams]
    D -->|Không| F{Queue đơn giản và chấp nhận tự xây phục hồi?}
    F -->|Có| G[List]
    F -->|Không| E
    E --> H[Thiết kế ack, reclaim, idempotency và retention]
    G --> I[Chọn pop trực tiếp hoặc processing List theo mức chịu mất]
```

Sơ đồ là hướng dẫn thiết kế trong bài, không phải quy tắc rằng mọi queue đều phải chuyển sang Streams. Một hệ thống đã có broker đáp ứng tốt hợp đồng cũng không cần đổi chỉ vì Redis đã hiện diện trong hạ tầng.

## 3. List: queue nhỏ gọn nhưng phải hiểu lúc phần tử biến mất

### 3.1. FIFO với RPUSH và BLPOP

Producer thêm vào bên phải; consumer lấy bên trái:

```text
RPUSH demo:thumbnail:ready job-101
RPUSH demo:thumbnail:ready job-102
BLPOP demo:thumbnail:ready 5
```

Lần pop đầu trả về tên khóa và `job-101`. Với một List, cặp `RPUSH`/`BLPOP` cho thứ tự lấy ra FIFO. `BLPOP` chờ tối đa 5 giây nếu queue rỗng; timeout không có nghĩa một job đã thất bại. Nhiều worker có thể chờ cùng queue để chia công việc. Tuy nhiên, thứ tự lấy ra không bảo đảm thứ tự hoàn tất khi mỗi job có thời gian xử lý khác nhau. Xem [BLPOP](https://redis.io/docs/latest/commands/blpop/).

Cửa sổ lỗi cần nhìn thấy:

```text
Redis lấy job-101 khỏi List
          |
          v
Worker nhận job-101
          |
          X worker chết trước khi tạo ảnh
```

List không còn `job-101`; không có pending hay ack tự động cho lần pop đó. Cách này phù hợp khi ứng dụng chủ động chấp nhận mất công việc hoặc có cơ chế tái tạo đáng tin cậy từ nguồn khác. Không dùng sự đơn giản của ví dụ làm lý do bỏ qua mất đơn, mất thanh toán hay mất thông báo bắt buộc.

### 3.2. Processing List thu hẹp cửa sổ mất công việc

Thay vì pop rồi tự thêm vào danh sách đang xử lý bằng hai lệnh, `BLMOVE` chuyển phần tử giữa hai List trong một thao tác nguyên tử:

```text
RPUSH demo:{mail}:ready job-201
BLMOVE demo:{mail}:ready demo:{mail}:processing LEFT RIGHT 5
```

Khi xử lý thành công, ứng dụng loại job khỏi processing List:

```text
LREM demo:{mail}:processing 1 job-201
```

`BLMOVE` hỗ trợ blocking và có từ Redis 6.2. Mẫu queue có processing List được mô tả tại [LMOVE](https://redis.io/docs/latest/commands/lmove/) và [BLMOVE](https://redis.io/docs/latest/commands/BLMOVE/). `LREM ... 1` tìm và xóa một phần tử khớp, vì vậy nó không phải thao tác tìm theo một field bên trong JSON; xem [LREM](https://redis.io/docs/latest/commands/lrem/).

Nên dùng ID công việc duy nhất trong List; payload có thể lưu ở một Hash hoặc hệ thống nguồn. Nếu nhiều job có cùng chuỗi payload, xác nhận bằng nội dung có thể xóa nhầm một lần xuất hiện. Nếu payload ở khóa khác có TTL, thời hạn phải bao phủ cả thời gian chờ và retry; còn ID nhưng mất payload vẫn là lỗi xử lý.

Mẫu trên mới là nền tảng. Ứng dụng còn phải xây:

- Thông tin worker sở hữu, thời điểm bắt đầu và số lần thử.
- Reaper phát hiện job bị bỏ lại và đưa về queue.
- Cách phối hợp reaper với worker chậm để tránh chuyển job đang chạy.
- Giới hạn retry, backoff và nơi giữ job lỗi lâu dài.

List không tự ghi timestamp hay lease cho một phần tử. Nếu thời điểm chuyển job và metadata được ghi bằng các thao tác rời nhau, phải xử lý trường hợp crash ở giữa. Nếu cần ghép cập nhật nhiều khóa, chỉ phần cập nhật Redis có thể được bảo vệ bằng giao dịch hoặc script phù hợp; điều đó không tự bao gồm việc gửi email ra ngoài.

Sau khi email đã gửi nhưng trước `LREM`, worker vẫn có thể chết. Reaper đưa job về queue và email có thể gửi lần nữa. Vì vậy, processing List hỗ trợ xây phục hồi theo hướng at-least-once, không tạo ra exactly-once effect.

### 3.3. Khi nên giữ List

Ví dụ quyết định: queue tạo thumbnail chỉ cần một pool worker, dữ liệu nguồn cho phép quét tìm ảnh còn thiếu, lưu lượng nhỏ và đội phát triển chấp nhận vận hành cơ chế bù. List có thể đáp ứng với ít thành phần.

Nếu phải tự xây cả ownership, pending, claim, lịch sử và nhiều nhóm độc lập, hãy đánh giá Streams. Chi phí cần so sánh là toàn bộ mã phục hồi và vận hành, không chỉ độ dài lệnh `RPUSH`.

## 4. Pub/Sub: tín hiệu trực tiếp cho người đang lắng nghe

Mở phiên A:

```text
SUBSCRIBE demo:orders:changed
```

Trong phiên B:

```text
PUBLISH demo:orders:changed '{"eventId":"evt-301","orderId":"ord-42","version":7}'
```

Subscriber nhận payload qua kết nối đang đăng ký. Nếu phiên A ngắt kết nối trước khi publish, message đó không chờ để được giao khi A quay lại. Pub/Sub có ngữ nghĩa at-most-once, không cung cấp kho lịch sử hay ack xử lý tại server. Xem [ngữ nghĩa giao nhận Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).

Giá trị trả về của `PUBLISH` mô tả số client được gửi tới theo quy tắc lệnh; nó không xác nhận rằng một tác động nghiệp vụ đã hoàn tất. Trong Redis Cluster, cách đếm còn có phạm vi riêng được nêu trong tài liệu [PUBLISH](https://redis.io/docs/latest/commands/publish/). Không dùng con số này để kết luận “đã gửi email thành công”.

### Mẫu phù hợp: báo dữ liệu thay đổi rồi đọc nguồn chuẩn

Dashboard có thể xử lý như sau:

```text
Kết nối hoặc kết nối lại
    -> tải trạng thái hiện tại từ API
Nhận orders:changed
    -> tải lại dữ liệu cần thiết hoặc kiểm tra version
Mất kết nối
    -> khi trở lại, đồng bộ lại trạng thái
```

Thông báo là tín hiệu tăng tốc cập nhật. Khả năng sửa sai đến từ việc tải lại trạng thái. Với cache trong JVM, chỉ gửi invalidation qua Pub/Sub mà không có TTL, kiểm tra version hoặc bước đồng bộ khi reconnect có thể để lại cache cũ.

Một channel không phải khóa dữ liệu có thể `GET` hay đặt `EXPIRE` để giữ message. Chọn tên có môi trường và miền nghiệp vụ, ví dụ `prod:orders:changed`, giúp tránh nhầm luồng. Pub/Sub cũng không cách ly theo Redis logical database: chọn database khác không tạo một không gian channel riêng. Chi tiết namespace nằm trong [tài liệu Pub/Sub](https://redis.io/docs/latest/develop/pubsub/).

### Subscriber chậm vẫn là bài toán cần xử lý

Payload có thể dồn trong bộ đệm kết nối nếu subscriber đọc chậm. Khi chạm giới hạn output buffer tương ứng, Redis có thể ngắt client. Bộ đệm này không phải backlog bền để đọc lại sau reconnect; xem [Redis client handling](https://redis.io/docs/latest/develop/reference/clients/).

Trong ứng dụng Java, callback subscription nên chuyển công việc sang executor có hàng đợi giới hạn, giữ callback ngắn và đo số lần reconnect. Việc tự tạo một queue trong RAM của JVM không thay thế khả năng phục hồi sau khi JVM dừng. Nếu không thể bỏ lỡ message, hãy chuyển hợp đồng sang cơ chế có lưu trữ và vị trí đọc.

## 5. Streams: giữ dữ liệu và theo dõi tiến độ theo nhóm

### 5.1. Phân biệt Stream, group và consumer

Một Stream chứa các entry có ID và các cặp field/value. Có hai cách đọc cần phân biệt:

- `XREAD` đọc các entry sau một ID; ứng dụng tự quản lý vị trí đọc. Nhiều reader độc lập có thể đọc cùng dữ liệu. Xem [XREAD](https://redis.io/docs/latest/commands/xread/).
- `XREADGROUP` đọc trong ngữ cảnh consumer group. Các consumer cùng group chia việc; group theo dõi các entry đã giao nhưng chưa ack. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

```text
                         Stream đơn hàng
                         /             \
                  group billing       group analytics
                  /          \              |
             bill-1          bill-2       report-1
```

`bill-1` và `bill-2` chia entry mới trong group `billing`. Group `analytics` có tiến độ độc lập nên cũng có thể xử lý sự kiện đó. Đây là cách kết hợp fan-out giữa các dịch vụ và chia việc bên trong mỗi dịch vụ.

Consumer name nên định danh một worker đang hoạt động. Tránh để nhiều worker đồng thời dùng chung tên rồi hiểu rằng Redis sẽ phân biệt được lịch sử của từng tiến trình.

### 5.2. Tạo group và thêm sự kiện

Dùng namespace thử nghiệm mới, tạo hai group trước:

```text
XGROUP CREATE demo:{orders}:events billing 0 MKSTREAM
XGROUP CREATE demo:{orders}:events analytics 0
```

`MKSTREAM` tạo Stream rỗng nếu chưa có. Vị trí `0` cho phép group bắt đầu từ các entry còn giữ ở đầu Stream. Nếu chọn `$` lúc tạo group, group bắt đầu ở cuối hiện tại và chỉ lấy các entry được thêm sau đó. Chọn vị trí này là quyết định nghiệp vụ khi triển khai dịch vụ mới. Chạy lại lệnh với group đã tồn tại sẽ báo `BUSYGROUP`; không nên xử lý bằng cách xóa group đang dùng. Xem [XGROUP CREATE](https://redis.io/docs/latest/commands/xgroup-create/).

Producer thêm sự kiện:

```text
XADD demo:{orders}:events * eventId evt-401 type OrderConfirmed orderId ord-42 schemaVersion 1
```

Redis trả về ID, chẳng hạn `1730000000000-0`. Đây là ID entry trong Stream; `eventId` là định danh nghiệp vụ do ứng dụng cấp. Giữ `eventId` ổn định khi retry publish giúp consumer nhận diện một sự kiện bị thêm vào Stream nhiều lần với các ID entry khác nhau.

### 5.3. Nhận, xử lý rồi ack

Worker đọc entry chưa từng được giao trong group:

```text
XREADGROUP GROUP billing bill-1 COUNT 10 BLOCK 5000 STREAMS demo:{orders}:events >
```

`>` yêu cầu entry mới đối với group. `BLOCK 5000` tính bằng mili giây, khác đơn vị timeout theo giây của ví dụ `BLPOP` và `BLMOVE`. Khi lệnh giao entry theo cách thông thường, Redis ghi nhận vào **Pending Entries List**, viết tắt **PEL**. Không dùng `NOACK` nếu hợp đồng cần theo dõi và phục hồi entry chưa hoàn tất. Xem [XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/).

Sau khi tác động nghiệp vụ đã được ghi nhận thành công, ack ID thật vừa nhận:

```text
XACK demo:{orders}:events billing 1730000000000-0
```

`XACK` loại entry khỏi PEL của group `billing`. Nó không xóa payload khỏi Stream và không xác nhận thay cho group `analytics`. Xem [XACK](https://redis.io/docs/latest/commands/xack/).

### 5.4. Worker chết không đồng nghĩa entry tự chuyển ngay sang worker khác

Kiểm tra pending:

```text
XPENDING demo:{orders}:events billing
XPENDING demo:{orders}:events billing - + 10
```

Dạng chi tiết giúp quan sát ID, consumer sở hữu, thời gian idle và số lần giao. Đây là công cụ xác định phần việc chưa ack; xem [XPENDING](https://redis.io/docs/latest/commands/xpending/).

Worker `bill-1` có thể đọc lại pending của chính tên consumer đó:

```text
XREADGROUP GROUP billing bill-1 COUNT 10 STREAMS demo:{orders}:events 0
```

Lệnh với `0` không có nghĩa “đọc mọi pending của mọi consumer”. Để nhận lại phần việc của worker khác đã ngừng, có thể dùng:

```text
XAUTOCLAIM demo:{orders}:events billing bill-2 60000 0-0 COUNT 10
```

Lệnh xét pending có idle ít nhất 60.000 mili giây và chuyển ownership phù hợp sang `bill-2`. Ứng dụng phải xử lý các entry trả về, rồi ack sau thành công. Phải tiếp tục quét bằng cursor trả về thay vì luôn bắt đầu tại `0-0`; khi cursor về `0-0`, một lượt quét kết thúc. Định kỳ quét lại để phát hiện các entry trở nên quá hạn sau đó. Xem [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/).

Idle chỉ đo từ lần giao hoặc claim liên quan, không chứng minh tiến trình cũ đã chết. Chọn ngưỡng quá thấp có thể lấy lại việc của một worker vẫn đang chạy. Lấy 60 giây ở ví dụ không phải cấu hình khuyến nghị cho mọi tác vụ; cần dựa vào thời gian xử lý, timeout phụ thuộc và chính sách phục hồi.

Claim cũng không dừng được tác động bên ngoài đang chạy ở worker cũ. Đây là một lý do khác để xử lý idempotent.

## 6. Ack không giải quyết trùng tác động nghiệp vụ

Xét chuỗi sau:

```text
1. Worker nhận evt-401.
2. Cập nhật trạng thái giao hàng trong database thành công.
3. Worker chết trước XACK.
4. Worker khác claim entry và xử lý lại evt-401.
```

Nếu ack trước bước 2, crash có thể làm mất công việc. Nếu ack sau bước 2, crash có thể gây xử lý lại. Không có cách đổi thứ tự hai thao tác đó để tự tạo một giao dịch nguyên tử giữa Redis và database khác.

Một thiết kế ứng dụng có thể dùng transaction trong database nghiệp vụ:

```text
BEGIN
    ghi eventId vào bảng processed_event với ràng buộc UNIQUE
    nếu eventId đã có: coi tác động này đã được ghi nhận
    nếu chưa có: cập nhật trạng thái nghiệp vụ trong cùng transaction
COMMIT
sau đó XACK entry trong Redis
```

Đây là mẫu thiết kế đề xuất, cần triển khai theo khả năng transaction và xử lý unique conflict của database đang dùng. Dấu đã xử lý và thay đổi nghiệp vụ phải commit cùng nhau. Nếu tác động là gọi một nhà cung cấp bên ngoài, cần idempotency key hoặc cơ chế đối soát của hệ thống đó; bảng cục bộ không tự làm cho lời gọi từ xa thành nguyên tử.

Dùng `SET ... NX EX` để đánh dấu “đã xử lý” trước tác động có một cửa sổ mất việc: marker đã ghi nhưng tác động chưa hoàn tất. Ghi marker sau tác động lại có cửa sổ trùng. Khóa Redis có thể phục vụ phối hợp, nhưng không tự thay thế thiết kế idempotency của tác động nghiệp vụ.

Ở phía producer cũng có cửa sổ lỗi: database đã commit đơn, ứng dụng chết trước `XADD`. Nếu hợp đồng yêu cầu không bỏ sót sự kiện sau commit, có thể thiết kế transactional outbox trong database nguồn rồi chuyển tiếp sang Redis với retry. Consumer vẫn cần nhận diện trùng. Đây là quyết định kiến trúc bổ sung cho cả List lẫn Streams.

## 7. Retry, message lỗi và thứ tự

Streams cung cấp thông tin phục hồi, nhưng ứng dụng vẫn phải định nghĩa chính sách:

| Loại lỗi | Cách xử lý đề xuất |
|---|---|
| Timeout tạm thời của phụ thuộc | Retry có giới hạn, có khoảng nghỉ và jitter. |
| Payload không đúng schema | Ghi nguyên nhân, chuyển sang nơi lưu lỗi để kiểm tra. |
| Message luôn làm worker lỗi | Ngừng vòng retry vô hạn, cảnh báo và cách ly. |
| Worker chết giữa chừng | Reclaim pending quá hạn, xử lý idempotent. |
| Consumer xử lý chậm hơn producer lâu dài | Giảm tải, tăng năng lực hoặc áp dụng giới hạn nhận việc. |

**Dead-letter queue**, viết tắt **DLQ**, là nơi cách ly message không thể hoàn tất theo chính sách. Có thể dùng một Stream riêng, nhưng Redis không tự tạo DLQ chỉ vì một entry lỗi nhiều lần. Có thể quan sát delivery count qua pending để hỗ trợ quyết định; xem [Streams và xử lý message lỗi](https://redis.io/docs/latest/develop/data-types/streams/).

Khi chuyển sang DLQ, cần ghi được message và nguyên nhân trước khi bỏ trách nhiệm tại group gốc. Nếu thêm DLQ thành công nhưng crash trước ack, lần retry có thể ghi DLQ trùng. Nếu ack trước rồi ghi DLQ thất bại, có thể mất dấu lỗi. Có thể dùng script/giao dịch Redis phù hợp cho phần cập nhật cùng server/slot hoặc thiết kế DLQ nhận trùng theo `eventId`. Không thực hiện I/O bên ngoài trong script Redis.

**Thứ tự entry khác thứ tự tác động.** Hai worker có thể nhận A rồi B nhưng hoàn tất B trước A. Reclaim A càng làm khoảng cách lớn hơn. Nếu cần thứ tự theo `orderId`, có thể chia partition theo ID đơn, giới hạn xử lý đồng thời trong partition, kiểm tra version nghiệp vụ và từ chối bước chuyển không hợp lệ. Một Stream không tự bảo đảm thứ tự hoàn tất khi xử lý song song.

## 8. Lưu bền, retention, bộ nhớ và clustering

### 8.1. Lưu trong cấu trúc dữ liệu chưa đủ để chống mọi mất dữ liệu

List và Stream có thể tham gia RDB/AOF theo cấu hình Redis. RDB là snapshot; AOF ghi các thao tác thay đổi với chính sách đồng bộ ảnh hưởng cửa sổ mất dữ liệu và độ trễ. Cần chọn dựa trên mức mất dữ liệu chấp nhận được và kiểm tra phục hồi; xem [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/).

Replication mặc định bất đồng bộ. Một lần enqueue được primary trả lời thành công vẫn có thể chưa tới replica khi failover xảy ra. Vì vậy phải đánh giá riêng các lỗi worker chết, Redis restart và primary mất đột ngột. Consumer group giải quyết tiến độ xử lý, không tự thay thế chính sách an toàn dữ liệu; xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Pub/Sub không biến thành nhật ký phát lại khi bật AOF. Khả năng lưu bền của các khóa không tạo lịch sử cho channel.

### 8.2. Retention phải bảo vệ consumer chậm

Có thể giới hạn độ dài Stream bằng:

```text
XTRIM demo:{orders}:events MAXLEN ~ 100000
```

`~` là giới hạn xấp xỉ; `MAXLEN` đo số entry, không đo số giây hay số byte. Trimming xóa dữ liệu ở đầu Stream. Không được mặc định rằng lệnh này chỉ loại entry đã được mọi group xử lý. Các khả năng và tùy chọn phụ thuộc phiên bản; ví dụ dùng cú pháp cơ bản để minh họa. Xem [XTRIM](https://redis.io/docs/latest/commands/xtrim/).

Một ngân sách sơ bộ do người thiết kế tự tính:

```text
số entry cần giữ >= tốc độ vào đỉnh × thời gian offline cần hỗ trợ
```

Ví dụ giả định 500 entry/giây và 2 giờ gián đoạn cần ít nhất 3.600.000 entry, trước khi cộng dư địa và thời gian bắt kịp. Đây chưa phải dự toán RAM: còn payload, cấu trúc dữ liệu, group, pending, fragmentation và bộ đệm. Cần đo với payload thật và chính sách lưu thật.

`EXPIRE` trên khóa Stream hoặc List là hết hạn cả khóa, không phải thời hạn riêng của mỗi message. Không đặt TTL ngắn cho queue quan trọng chỉ để dọn bộ nhớ; cần chính sách retention và phục hồi rõ ràng.

### 8.3. Queue không nên bị đối xử như cache có thể tái tạo

Eviction có thể loại khóa khi Redis thiếu bộ nhớ, tùy chính sách. Mất một khóa cache thường có thể tải lại; mất khóa queue có thể mất toàn bộ công việc chưa hoàn tất. Cân nhắc tách workload và cấu hình phù hợp. Với `noeviction`, phải xử lý lỗi ghi khi không còn đủ bộ nhớ, không được coi enqueue đã thành công. Xem [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

Cần theo dõi cả dung lượng Redis và queue trong JVM. Bỏ giới hạn ở một phía chỉ chuyển nơi tích lũy backlog sang phía đó.

### 8.4. Hash tag và giới hạn mở rộng

Hai khóa `demo:{mail}:ready` và `demo:{mail}:processing` cùng có hash tag `{mail}`, giúp đặt chúng cùng hash slot trong Redis Cluster để phục vụ thao tác nhiều khóa như `BLMOVE`. Tương tự, nếu cần cập nhật nguyên tử Stream gốc và DLQ, phải thiết kế khóa theo ràng buộc của cluster. Xem [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).

Cùng slot cũng có chi phí: một queue hoặc Stream lớn không tự trải công việc lưu trữ sang nhiều shard. Tăng consumer không tự giải quyết một key nóng. Khi partition, phải xác định lại thứ tự theo partition và cách producer chọn partition.

## 9. Lưu ý triển khai với Java client

Dù dùng Lettuce, Jedis hay lớp trừu tượng khác, hãy map rõ các trạng thái nghiệp vụ sau. Đoạn dưới là mã giả Java, không phải API của một thư viện cụ thể:

```java
for (Message message : readNewOrRecoveredBatch()) {
    try {
        applyBusinessChangeIdempotently(message.eventId(), message.payload());
        acknowledge(message.streamEntryId());
    } catch (TemporaryFailure ex) {
        recordFailure(message, ex);
        // Giữ pending; một cơ chế retry/reclaim có giới hạn sẽ xử lý tiếp.
    } catch (PermanentFailure ex) {
        moveToDeadLetterSafely(message, ex);
        // Hàm này phải thực hiện hợp đồng chuyển lỗi và ack đã thiết kế.
    }
}
```

Một vòng đọc mới chỉ dùng `>` là chưa đủ: cần thêm đường xử lý pending và reclaim. Đồng thời nên:

- Dành kết nối phù hợp cho blocking read và subscription; tránh để lệnh chờ giữ tài nguyên mà request ứng dụng đang cần.
- Đặt timeout client lớn hơn thời gian blocking có biên hợp lý; vẫn có cách dừng worker và reconnect.
- Giới hạn batch, số tác vụ đồng thời và queue executor; chỉ ack sau thành công thực tế.
- Phân biệt lỗi nghiệp vụ với lỗi ack. Ack timeout có thể xảy ra sau khi Redis đã nhận ack; lần thử tiếp phải an toàn.
- Khi producer timeout lúc enqueue, coi kết quả là chưa rõ. Retry có thể tạo hai entry; giữ `eventId` ổn định.
- Mang theo `schemaVersion`, ID nghiệp vụ và thông tin truy vết cần thiết; tránh đưa dữ liệu nhạy cảm không cần dùng vào payload.

Đây là các yêu cầu thiết kế client; cần đối chiếu API và quy tắc dùng kết nối của đúng phiên bản thư viện Java được chọn khi viết chương trình chạy thật.

## 10. Quan sát để kiểm chứng lựa chọn

| Cơ chế | Cần quan sát | Dấu hiệu cần điều tra |
|---|---|---|
| List | Độ dài ready/processing, tuổi job, tốc độ enqueue/hoàn tất | Ready tăng liên tục; processing không giảm; nhiều job bị requeue |
| Pub/Sub | Reconnect, subscriber chậm, độ trễ cập nhật, số lần đồng bộ lại | Dashboard bỏ cập nhật hoặc JVM tích lũy callback |
| Streams | Lag của từng group, pending, tuổi pending, retry, DLQ, tốc độ ack | Group chậm dần; pending rất cũ; lỗi lặp lại với cùng eventId |
| Toàn Redis | Bộ nhớ, lỗi ghi, latency, persistence và replication | Enqueue lỗi hoặc độ trễ tăng dù số consumer không đổi |

Với Streams, có thể bắt đầu bằng:

```text
XINFO GROUPS demo:{orders}:events
XPENDING demo:{orders}:events billing - + 10
XLEN demo:{orders}:events
```

`XINFO GROUPS` cung cấp thông tin group; các trường như lag tùy phiên bản và trạng thái có thể không có giá trị sử dụng được. Không lấy `XLEN` trừ pending để suy ra backlog: entry đã ack vẫn có thể còn trong Stream, còn mỗi group có tiến độ khác nhau. Xem [XINFO GROUPS](https://redis.io/docs/latest/commands/xinfo-groups/).

Đo tuổi message và thời gian hoàn tất từ dữ liệu ứng dụng giúp đánh giá SLA sát hơn chỉ đếm số entry.

## 11. Bài thực hành lựa chọn

Thực hiện trên namespace thử nghiệm riêng; không áp dụng thao tác dừng worker hay trimming lên hệ thống thật.

### Tình huống A: thông báo cập nhật dashboard

Yêu cầu: người dùng cần trạng thái hiện tại; bỏ lỡ một tín hiệu khi offline được phép nếu reconnect tải lại đầy đủ.

**Lựa chọn đề xuất:** Pub/Sub kết hợp API đọc trạng thái. Tắt subscriber, publish rồi bật lại để thấy không có phát lại. Sau đó thực hiện bước tải trạng thái để chứng minh hệ thống vẫn đúng theo hợp đồng.

### Tình huống B: queue tạo ảnh có khả năng tái tạo

Yêu cầu: một worker nhận mỗi job; ảnh thiếu được quét và tạo bù; chưa cần lịch sử cho các dịch vụ khác.

**Lựa chọn đề xuất:** List có thể đủ. Dừng worker sau `BLPOP` để quan sát job đã biến mất. Nếu yêu cầu đổi thành “khôi phục ngay job worker bỏ dở”, đánh giá processing List và chi phí reaper hoặc chuyển sang Streams.

### Tình huống C: giao hàng và phân tích cùng xử lý đơn

Yêu cầu: mỗi dịch vụ có tiến độ riêng; gián đoạn một giờ vẫn phải xử lý được sự kiện còn thiếu; tác động giao hàng không được nhân đôi.

**Lựa chọn đề xuất:** Streams với hai group, retention đủ dài và idempotency ở tác động nghiệp vụ. Đọc một entry trong `billing` nhưng chưa ack, kiểm tra pending, chờ quá ngưỡng thử nghiệm rồi claim bằng consumer khác. Xác minh group `analytics` vẫn có thể xử lý entry độc lập.

Cuối cùng, ghi một quyết định gồm: ai nhận message, mức chịu mất, cách phục hồi, cách chống trùng, thời gian giữ dữ liệu, giới hạn bộ nhớ và chỉ số báo lỗi. Nếu chưa mô tả được các mục đó, lựa chọn mới dừng ở cấu trúc dữ liệu, chưa thành thiết kế xử lý thông điệp.