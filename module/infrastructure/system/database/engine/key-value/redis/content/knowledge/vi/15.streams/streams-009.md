# XTRIM, XDEL và giới hạn lưu giữ

Redis **Streams** là cấu trúc dữ liệu lưu chuỗi các bản ghi (*entry*) theo ID tăng dần. Mỗi entry có một ID và những cặp field–value; nhiều producer có thể thêm dữ liệu bằng `XADD`, trong khi client hoặc **consumer group** đọc và xử lý bằng `XREAD`, `XREADGROUP`. Streams hữu ích cho sự kiện ứng dụng, hàng đợi tác vụ, nhật ký thay đổi và các luồng tích hợp, nhưng nếu dữ liệu liên tục được ghi mà không có chính sách dọn, số entry và bộ nhớ sử dụng sẽ tiếp tục tăng.

Hai lệnh quan trọng để quản lý vòng đời là **`XTRIM`**, loại bỏ các entry cũ theo một ngưỡng, và **`XDEL`**, xóa một hoặc nhiều entry theo ID cụ thể. Quyết định xóa không chỉ liên quan đến dung lượng: **một entry đã được giao cho consumer nhưng chưa xác nhận có thể vẫn nằm trong Pending Entries List (PEL)**. Nếu nội dung entry bị dọn trước khi xử lý xong, cơ chế đọc lại không thể khôi phục được payload đã mất.

Bài này thuộc chương **Streams** của mô-đun Redis. Trọng tâm là phân biệt giữ tối đa N entry, giữ dữ liệu sau mốc ID/thời gian, xóa chọn lọc, xử lý consumer group và xây dựng giới hạn lưu giữ có thể quan sát, kiểm thử và phục hồi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích vì sao Streams cần chính sách **retention** và vì sao TTL của Redis key không thay thế được retention từng entry.
- Sử dụng `XTRIM ... MAXLEN` và `XTRIM ... MINID`, phân biệt cắt chính xác `=` với cắt gần đúng `~`.
- Hiểu kết quả trả về, độ phức tạp và giới hạn của `LIMIT` trong thao tác trim.
- Sử dụng `XDEL key id [id ...]` để xóa entry chọn lọc; hiểu sự khác nhau giữa giảm số entry và thu hồi bộ nhớ ngay.
- Nhận biết ảnh hưởng của trim/delete tới consumer group và PEL, bao gồm tình huống **tham chiếu còn nhưng payload đã bị xóa**.
- Phân biệt hành vi cũ của `XDEL`/`XTRIM` với các cơ chế `KEEPREF`, `DELREF`, `ACKED`, `XDELEX` và `XACKDEL` từ Redis 8.2.
- Thiết kế chính sách theo dung lượng, thời gian và trạng thái xác nhận; kiểm thử trước khi áp dụng lên dữ liệu sản xuất.

## 2. Mô hình Streams và ba khái niệm dễ nhầm

Một Stream có thể được hình dung như sau:

```text
Redis key: events:orders         Type: stream

Entry ID           Payload
1000-0             type=created   orderId=O-1
2000-0             type=paid      orderId=O-1
3000-0             type=created   orderId=O-2
4000-0             type=shipped   orderId=O-1
5000-0             type=paid      orderId=O-2

     ID thấp / cũ hơn    ───────────────→    ID cao / mới hơn
       XTRIM loại từ đầu Stream (phía ID thấp) trước
```

Các khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Stream key** | Redis key chứa toàn bộ stream, ví dụ `events:orders` |
| **Entry ID** | Định danh có thứ tự như `1700000000000-0`, không phải Redis key độc lập |
| **Entry payload** | Các cặp field–value trong một entry |
| **Stream length** | Số entry hiện còn trong Stream, đọc bằng `XLEN` |
| **Consumer group** | Nhóm consumer phối hợp đọc một Stream, có trạng thái riêng |
| **PEL** | Danh sách tham chiếu đến entry đã giao cho group nhưng chưa được `XACK` |

Điểm cốt lõi: **Stream, entry và PEL không phải cùng một đối tượng**. `XDEL` hoặc `XTRIM` có thể xóa payload khỏi Stream trong khi tham chiếu entry vẫn còn trong PEL. Ngược lại, `XACK` xóa tham chiếu pending của **một group** nhưng không tự xóa payload của entry khỏi Stream.

### 2.1. ID của Stream có ý nghĩa gì?

ID thường có dạng:

```text
<millisecondsTime>-<sequence>

1700000000000-0
1700000000000-1
1700000000001-0
```

Khi dùng `XADD key * ...`, Redis tự tạo ID tăng dần, thường gắn với thời gian mili giây của máy chủ và phần thứ tự. Ứng dụng cũng có thể cung cấp ID hợp lệ theo quy tắc tăng đơn điệu. **ID không phải bằng chứng chắc chắn về thời gian sự kiện xảy ra**, nhất là khi producer đưa ID tùy chỉnh hoặc một sự kiện đến muộn.

Vì `XTRIM MINID` so sánh **ID**, không truy vấn field `createdAt` trong payload, chính sách “giữ 7 ngày theo thời gian sự kiện” cần xác định rõ cách tạo ID và nguồn đồng hồ.

### 2.2. Thực hành tạo Stream nhỏ

Ví dụ sau dùng ID cố định để dễ dự đoán và chỉ nên chạy trên key thử nghiệm:

```redis
DEL demo:stream:trim
XADD demo:stream:trim 1000-0 type created orderId O-1
XADD demo:stream:trim 2000-0 type paid orderId O-1
XADD demo:stream:trim 3000-0 type created orderId O-2
XADD demo:stream:trim 4000-0 type shipped orderId O-1
XADD demo:stream:trim 5000-0 type paid orderId O-2
XLEN demo:stream:trim
XRANGE demo:stream:trim - +
```

Khi không có thao tác khác thay đổi dữ liệu, `XLEN` trả `5` và `XRANGE` trả năm entry theo ID tăng dần. Với dữ liệu thực tế, producer thường để Redis tạo ID:

```redis
XADD events:orders * type created orderId O-123
```

ID mẫu cố định `1000-0` chỉ giúp bài thực hành có đầu ra quyết định; không nên dùng làm ID của sự kiện sản xuất năm 2026.

## 3. Vì sao cần giới hạn lưu giữ?

Không giống hàng đợi chỉ lưu phần tử chưa được lấy, **đọc một Stream không tự xóa entry**:

- `XREAD` lấy dữ liệu nhưng không xóa entry.
- `XREADGROUP` giao dữ liệu và có thể đưa ID vào PEL.
- `XACK` xác nhận xử lý trong group, thường chỉ xóa trạng thái pending.
- Nếu không trim hoặc xóa, các entry đã đọc/xác nhận vẫn tiếp tục chiếm chỗ.

```mermaid
flowchart LR
    P["Producer"] -->|"XADD"| S["Redis Stream"]
    S -->|"XREADGROUP"| C["Consumer"]
    C -->|"XACK"| G["PEL của group được cập nhật"]
    S -->|"XTRIM / XDEL"| D["Entry bị xóa khỏi Stream"]
    G -.->|"Không tự xóa payload"| S
```

Chính sách lưu giữ thường nhằm đạt một hoặc nhiều mục tiêu:

1. **Khống chế dung lượng:** chỉ cần khoảng 100.000 sự kiện mới nhất.
2. **Khống chế tuổi dữ liệu:** chỉ cần sự kiện thuộc 7 ngày gần đây.
3. **Chỉ dọn khi đã xử lý:** không loại entry mà consumer group còn cần.
4. **Yêu cầu pháp lý/riêng tư:** xóa một entry chứa thông tin cần loại bỏ.
5. **Quản lý chi phí vận hành:** tránh bộ nhớ tăng vô hạn và tránh các tác vụ dọn lớn bất ngờ.

Ba mục tiêu đầu có thể **mâu thuẫn**: nếu consumer xử lý chậm hơn tốc độ tạo dữ liệu, bạn không thể đồng thời bảo đảm “không mất entry chưa xử lý” và “Stream luôn có tối đa chính xác N entry” trong mọi tình huống. Phải chọn ưu tiên, giám sát và có phương án lưu trữ/khôi phục.

## 4. XTRIM: xóa từ đầu Stream theo một ngưỡng

### 4.1. Cú pháp

```redis
XTRIM key MAXLEN [= | ~] count [LIMIT count]
XTRIM key MINID  [= | ~] id    [LIMIT count]
```

Trong Redis **8.2 trở lên**, lệnh còn có tùy chọn kiểm soát tham chiếu consumer group ở cuối:

```redis
XTRIM key <MAXLEN | MINID> [= | ~] threshold [LIMIT count] [KEEPREF | DELREF | ACKED]
```

Trong các cú pháp trên, ký hiệu `<...>` và `[...]` là cách trình bày lựa chọn, **không gõ nguyên các dấu đó** vào `redis-cli`. Với phiên bản chưa hỗ trợ `MINID`, `LIMIT` hoặc `ACKED`, phải chọn cú pháp đúng phiên bản.

`XTRIM`:

- Xóa các entry **có ID thấp nhất** trước, theo mục tiêu giữ lại.
- Trả về **số entry thực tế bị loại khỏi Stream** trong lần gọi.
- Không trả về danh sách payload đã bị xóa.
- Không tự biến thành công việc chạy nền theo lịch: việc dọn chỉ xảy ra khi ứng dụng gửi lệnh hoặc dùng tùy chọn trim kèm `XADD`.

Nếu ngưỡng đã được đáp ứng, kết quả là `0`. Độ phức tạp phụ thuộc số entry cần loại bỏ, nhưng Redis tối ưu việc dọn các nút chứa nhiều entry; không nên suy từ “mỗi lệnh có cùng độ trễ” khi số entry bị xóa rất khác nhau.

## 5. XTRIM MAXLEN: giữ tối đa một số entry

`MAXLEN` là chính sách **theo số lượng**: giữ lại những entry mới hơn về mặt **ID**, loại từ đầu Stream cho đến khi đạt ngưỡng.

### 5.1. Cắt chính xác với dấu bằng

Tiếp tục ví dụ năm entry từ `1000-0` đến `5000-0`:

```redis
XTRIM demo:stream:trim MAXLEN = 3
XLEN demo:stream:trim
XRANGE demo:stream:trim - +
```

Nếu dữ liệu chưa thay đổi:

```text
XTRIM -> (integer) 2
XLEN  -> (integer) 3

XRANGE còn:
3000-0
4000-0
5000-0
```

Hai entry `1000-0` và `2000-0` đã bị loại. Dấu `=` chỉ rõ chế độ **exact trimming**, nhưng đây cũng là mặc định:

```redis
XTRIM demo:stream:trim MAXLEN 3
```

Trong trường hợp không dùng cơ chế bảo vệ theo ACK của Redis 8.2, ngưỡng exact có thể làm Stream giảm về tối đa N entry ngay cả khi consumer chưa kịp xử lý những entry cũ.

### 5.2. MAXLEN không phải TTL của entry

`MAXLEN 1000` có nghĩa giới hạn **số entry**, không phải 1.000 giây và không phải 1.000 MB. Nếu trong một phút có 10.000 sự kiện, một policy giữ 1.000 entry chỉ giữ khoảng một phần rất ngắn của lịch sử. Nếu mỗi phút chỉ có 1 entry, 1.000 entry có thể bao phủ nhiều ngày.

Do đó, chọn `MAXLEN` dựa trên tốc độ ghi và khả năng tiêu thụ:

\[
\text{số entry cần giữ} \approx
\text{tốc độ ghi trung bình (entry/s)}
\times \text{thời gian muốn giữ (s)}
\]

Đây chỉ là **ước lượng sơ bộ**. Tải tăng đột biến, consumer chậm, retry, kích thước payload biến thiên và dữ liệu chưa ack đều làm kết quả thực tế khác đáng kể.

### 5.3. Cắt gần đúng với ~

```redis
XTRIM events:orders MAXLEN ~ 1000
```

Ký hiệu `~` cho phép Redis tối ưu việc dọn theo cấu trúc lưu trữ nội bộ. Với Stream được đóng gói thành các macro node, dọn nguyên một node thường rẻ hơn loại từng entry.

Hệ quả:

- Stream có thể **giữ nhiều hơn 1.000 entry** sau khi trim gần đúng.
- Một lần trim trên Stream nhỏ có thể loại **0 entry** dù số lượng hơi lớn hơn ngưỡng.
- Không thể viết kiểm thử rằng `XLEN == 1000` ngay sau lệnh gần đúng.
- Có thể hiệu quả hơn khi ghi liên tục với throughput cao.

`~` là một **hợp đồng chấp nhận xấp xỉ**, không phải yêu cầu giảm xuống ngưỡng ngay tức thì. Nếu giới hạn cứng là điều kiện an toàn hoặc pháp lý, cần đánh giá exact trim hoặc cơ chế khác phù hợp.

### 5.4. Giới hạn kết quả theo điều kiện bảo vệ ACK

Trong Redis 8.2+, `XTRIM ... ACKED` có thể **giữ lại nhiều entry hơn MAXLEN** nếu một số entry chưa được xác nhận bởi tất cả consumer group. Đây không phải lỗi trim: retention khi ấy ưu tiên không xóa dữ liệu mà group vẫn cần.

Đừng dùng `XLEN > MAXLEN` để kết luận Redis bị lỗi khi hệ thống đang dùng `~`, `LIMIT` hoặc `ACKED`.

## 6. XTRIM MINID: dọn những entry có ID thấp hơn ngưỡng

`MINID` được hỗ trợ từ **Redis 6.2**. Thay vì giữ N entry, lệnh cắt theo một **mốc Stream ID**:

```redis
XTRIM key MINID = minimum-id
```

Redis loại những entry có ID **nhỏ hơn** `minimum-id` và giữ entry có ID **bằng hoặc lớn hơn** ngưỡng.

### 6.1. Ví dụ có kết quả cố định

```redis
DEL demo:stream:minid
XADD demo:stream:minid 1000-0 e a
XADD demo:stream:minid 2000-0 e b
XADD demo:stream:minid 3000-0 e c
XADD demo:stream:minid 4000-0 e d
XTRIM demo:stream:minid MINID = 3000-0
XRANGE demo:stream:minid - +
```

Kết quả `XTRIM` là `2` nếu dữ liệu chỉ gồm bốn entry trên. Stream còn `3000-0` và `4000-0`.

**Ngưỡng là độc quyền ở phía bị xóa**: `ID < 3000-0` bị xóa; `3000-0` không bị xóa. Điều này rất quan trọng khi thiết kế ranh giới theo thời gian hoặc theo một checkpoint.

### 6.2. MINID và “giữ N ngày” không tự động tương đương

Ví dụ muốn bỏ những entry có ID tự sinh trước **mốc Unix milliseconds** nào đó:

```redis
XTRIM events:orders MINID ~ 1760000000000-0
```

Đây là một ví dụ cú pháp; giá trị epoch chỉ minh họa ngưỡng, không phải “7 ngày trước thời điểm hiện tại”. Trong production, ngưỡng nên được tính động từ nguồn đồng hồ đã chọn.

Nếu ID do Redis tự tạo theo đồng hồ máy chủ và ứng dụng dùng mốc epoch phù hợp, `MINID` có thể giúp giữ lịch sử **xấp xỉ theo thời điểm ghi vào Redis**. Tuy nhiên:

- ID có thể do producer cung cấp thủ công, không phản ánh thời gian thực.
- Sự kiện đến muộn có thể có field `occurredAt` cũ nhưng ID mới.
- Đồng hồ của ứng dụng và Redis có thể lệch nhau.
- `~` có thể giữ những entry cũ hơn ngưỡng vì tối ưu cấu trúc.
- Không có lệnh `XTRIM` tự động chạy mỗi phút nếu Stream không nhận thêm lệnh hoặc không có job dọn.

Đừng đồng nhất `MINID` với truy vấn theo field timestamp nằm trong payload. Nếu yêu cầu retention dựa trên **thời gian sự kiện thực tế**, phải thiết kế nguồn timestamp, cách tạo ID và dọn dữ liệu tương ứng.

### 6.3. MAXLEN hay MINID?

| Yêu cầu | Nên cân nhắc | Lý do |
| --- | --- | --- |
| Giữ khoảng 50.000 sự kiện gần nhất | `MAXLEN ~ 50000` | Dễ đặt ngưỡng theo số entry |
| Giữ bản ghi sau một mốc Stream ID | `MINID = id` | Ranh giới ID rõ ràng |
| Giữ dữ liệu ~24 giờ theo ID tự sinh | `MINID ~ cutoff-ms-0` | Ước lượng cửa sổ thời gian |
| Không xóa entry đang chờ nhiều group | Cơ chế `ACKED` từ Redis 8.2 hoặc retention phối hợp | Số lượng có thể vượt ngưỡng |
| Xóa riêng một entry sai/cần loại bỏ | `XDEL` / `XDELEX` | Không cần cắt toàn bộ đoạn đầu |

## 7. LIMIT: giới hạn công việc trong một lượt trim

`LIMIT count` (từ Redis 6.2) khống chế số **entry Redis kiểm tra trong quá trình trim**, thường được dùng cùng `~` để tránh mỗi lệnh phải rà soát quá nhiều entry.

```redis
XTRIM events:orders MAXLEN ~ 100000 LIMIT 1000
```

Đừng nhầm:

- `MAXLEN 100000`: mục tiêu số entry cần giữ.
- `LIMIT 1000`: giới hạn công việc **kiểm tra** trong một lượt trim.
- Giá trị trả về của `XTRIM`: số entry **thực tế bị loại**.

`LIMIT` không phải số entry phải xóa và cũng không phải số entry tối đa trong Stream. Nếu cần dọn một lượng lớn dữ liệu trong một lần bảo trì, có thể lựa chọn cách chia lượt phù hợp, đo thời gian và tránh làm ảnh hưởng độ trễ của workload chính.

Với ngữ nghĩa Redis, bỏ `LIMIT` sẽ dùng giới hạn mặc định dựa trên số entry trong macro node. Đặt `LIMIT 0` vô hiệu hóa cơ chế giới hạn đó. Vì vậy `LIMIT 0` **không có nghĩa là “không dọn entry nào”**.

Không tự động coi `LIMIT` là tham số phù hợp cho exact trim: cần kiểm tra ràng buộc cú pháp và phiên bản Redis thực tế, ưu tiên phối hợp `LIMIT` với `~` trong những ví dụ vận hành.

## 8. Trim khi ghi bằng XADD

Một cách đơn giản để giới hạn Stream liên tục là yêu cầu dọn ngay trong lúc thêm entry:

```redis
XADD events:orders MAXLEN ~ 100000 * type created orderId O-123
```

Lệnh này vừa thêm entry mới, vừa áp dụng chính sách gần đúng giữ khoảng 100.000 entry. Đây là một phương án phổ biến vì không yêu cầu job dọn riêng để chống tăng không giới hạn **khi Stream có ghi mới**.

Có thể dùng chính sách theo ID trên các phiên bản hỗ trợ:

```redis
XADD events:orders MINID ~ 1760000000000-0 * type created orderId O-124
```

Lưu ý:

1. `XADD` trả **ID của entry mới**, không trả số entry vừa bị trim.
2. Dọn kèm `XADD` vẫn có thể xóa entry chưa được consumer xử lý theo hành vi mặc định.
3. `~` vẫn là ngưỡng gần đúng, không cam kết `XLEN` bằng giới hạn.
4. Chính sách theo thời gian cần **mốc MINID được tính lại**; không giữ một epoch cố định mãi trong code.
5. Nếu không có `XADD` mới, một Stream không tự dọn chỉ vì đồng hồ đã đi qua thời điểm retention. Có thể cần một job `XTRIM MINID` định kỳ.

### 8.1. Có nên dùng đồng thời MAXLEN và MINID?

Mỗi lần `XTRIM` chọn **một** chiến lược. Nếu bài toán cần vừa giới hạn số lượng vừa giới hạn tuổi, ứng dụng có thể thực hiện hai chính sách riêng trong lịch vận hành, ví dụ thêm dữ liệu với `MAXLEN ~ N` và chạy job `MINID ~ cutoff`.

Nhưng **hai giới hạn không tự bảo vệ entry chưa xử lý**. Khi xử lý chậm, cơ chế dọn theo count/time có thể xóa dữ liệu mà consumer chưa kịp nhận. Với yêu cầu không mất dữ liệu, cần đặt điều kiện dựa trên trạng thái tiêu thụ hoặc một kho lưu trữ khác.

## 9. XDEL: xóa một hoặc nhiều entry theo ID

Khác với `XTRIM`, `XDEL` không cắt một đoạn đầu theo quy tắc chung. Nó xóa **đúng những ID được liệt kê**:

```redis
XDEL key id [id ...]
```

`XDEL` có từ Redis 5.0. Kết quả là **số entry thực sự đã xóa khỏi Stream**, không phải số ID được truyền và cũng không phải số byte bộ nhớ đã giải phóng.

### 9.1. Ví dụ xóa chọn lọc

```redis
DEL demo:stream:xdel
XADD demo:stream:xdel 1000-0 type keep
XADD demo:stream:xdel 2000-0 type remove
XADD demo:stream:xdel 3000-0 type keep
XDEL demo:stream:xdel 2000-0
XRANGE demo:stream:xdel - +
XLEN demo:stream:xdel
```

Kết quả kỳ vọng:

```text
XDEL -> (integer) 1
XRANGE -> còn 1000-0 và 3000-0
XLEN -> (integer) 2
```

Xóa `2000-0` **không đánh lại ID** của `3000-0` thành `2000-0`. ID Stream không phải chỉ số mảng liên tiếp; các khoảng trống sau xóa là bình thường.

### 9.2. Xóa nhiều ID và gọi lại

```redis
XDEL demo:stream:xdel 1000-0 2000-0 9999-0
```

Giả sử chỉ `1000-0` còn tồn tại, kết quả là `1`. ID `2000-0` đã xóa và `9999-0` chưa tồn tại nên không làm tăng số đếm.

Gửi lại cùng lệnh `XDEL` thường không xóa thêm gì nếu các ID ấy chưa được tạo lại. Tuy vậy, **XDEL idempotent trên phần dữ liệu của Stream không đồng nghĩa mọi bước xử lý nghiệp vụ đều idempotent**: có thể vẫn có tham chiếu trong PEL hoặc các tác động ngoài Redis.

### 9.3. XDEL không bảo đảm giải phóng bộ nhớ ngay

Redis tổ chức Stream thành các cấu trúc chứa nhiều entry. `XDEL` xóa một entry nhưng có thể còn các entry khác trong cùng vùng lưu trữ, nên bộ nhớ không nhất thiết giảm tương ứng ngay sau lệnh. Khi dọn số lượng lớn dữ liệu theo quy tắc tuổi/số entry, `XTRIM` thường phù hợp hơn là gọi `XDEL` từng ID chỉ để giảm bộ nhớ.

Ngược lại, khi cần xóa **một entry cụ thể ở giữa Stream**, `XDEL` là công cụ đúng mục đích.

### 9.4. XDEL không làm Stream “quay ngược” ID

Nếu entry có ID lớn nhất bị xóa, Redis vẫn duy trì metadata của Stream như mốc ID từng được tạo. Không được mặc định rằng một `XADD` mới có thể tái sử dụng ID cũ chỉ vì `XDEL` đã xóa entry đó.

Một Stream có thể có `XLEN = 0` mà vẫn chứa metadata và consumer group. Vì vậy không suy từ “không có entry nào” rằng khóa chắc chắn đã biến mất và mọi trạng thái lịch sử đã được làm mới.

## 10. Điểm nguy hiểm: PEL vẫn có thể tham chiếu entry đã xóa

Đối với consumer group, Redis theo dõi entry đã giao mà chưa `XACK` trong **Pending Entries List**. Đây là lý do retention cần được thiết kế cùng cơ chế tiêu thụ.

### 10.1. Ví dụ entry đang pending

Chuẩn bị một Stream thử nghiệm:

```redis
DEL demo:stream:pel
XADD demo:stream:pel 1000-0 type start
XADD demo:stream:pel 2000-0 type next
XGROUP CREATE demo:stream:pel workers 0
XREADGROUP GROUP workers consumer-1 COUNT 1 STREAMS demo:stream:pel >
XPENDING demo:stream:pel workers
```

Sau `XREADGROUP`, entry `1000-0` đã được giao cho `consumer-1` và đang pending nếu chưa `XACK`. Giả sử nó **chưa được xử lý xong**:

```redis
XDEL demo:stream:pel 1000-0
XRANGE demo:stream:pel - +
XPENDING demo:stream:pel workers
```

Entry `1000-0` đã bị xóa khỏi Stream, nhưng với hành vi `XDEL` thông thường, **tham chiếu của nó vẫn có thể nằm trong PEL**. Việc đọc lại pending không khôi phục được payload đã xóa; tùy lệnh và phiên bản, ứng dụng có thể thấy entry với dữ liệu null hoặc việc tham chiếu bị dọn trong một số thao tác recovery.

Hậu quả:

- Consumer không thể xử lý lại message từ nội dung gốc.
- Công cụ giám sát có thể thấy pending ID mà `XRANGE` không còn trả payload.
- Một chương trình chỉ đếm PEL để kết luận “vẫn có thể retry mọi job” là sai.

### 10.2. XTRIM có vấn đề tương tự

```redis
XTRIM demo:stream:pel MAXLEN = 1
```

Nếu Stream có hai entry `1000-0` và `2000-0`, lệnh cắt còn một entry có thể loại `1000-0` **mặc dù consumer chưa ack**. Ở các phiên bản cũ, việc trim mặc định không hỏi consumer group đã xử lý xong hay chưa.

```mermaid
flowchart TD
    A["XREADGROUP giao entry 1000-0"] --> B["PEL: còn 1000-0 chưa ack"]
    B --> C["XDEL hoặc XTRIM loại payload 1000-0"]
    C --> D["Stream không còn entry 1000-0"]
    C --> E["PEL có thể vẫn giữ ID 1000-0"]
    D --> F["Không thể khôi phục payload chỉ từ PEL"]
    E --> F
```

**PEL là trạng thái giao việc, không phải bản sao của payload**. Đây là nguyên tắc quan trọng nhất khi thiết kế retention cho Streams có consumer group.

### 10.3. XACK cũng không tự xóa entry

```redis
XACK demo:stream:pel workers 1000-0
```

`XACK` bỏ trạng thái pending của ID trong group `workers` nếu có. Nó **không tự loại entry khỏi Stream** và không thể tái tạo một entry đã bị `XDEL`/`XTRIM`. Nếu Redis đã xóa payload, việc ack chỉ xử lý trạng thái tham chiếu còn lại, không khôi phục dữ liệu.

Một Stream có thể có **nhiều consumer group**: ack tại group A không có nghĩa group B đã đọc hoặc đã ack cùng entry.

## 11. Redis 8.2+: KEEPREF, DELREF và ACKED

Từ **Redis 8.2**, lệnh `XTRIM` và tính năng trim của `XADD` có lựa chọn cách xử lý tham chiếu consumer group. Redis 8.2 cũng giới thiệu `XDELEX` và `XACKDEL` để điều khiển việc xóa cụ thể.

### 11.1. Ba chế độ

| Chế độ | Khi nào entry bị xóa khỏi Stream? | Xử lý tham chiếu PEL | Rủi ro/đặc điểm |
| --- | --- | --- | --- |
| `KEEPREF` | Theo ngưỡng trim hoặc ID xóa | **Giữ** các tham chiếu còn có | Có thể còn PEL ID nhưng không còn payload |
| `DELREF` | Theo ngưỡng trim hoặc ID xóa | **Xóa** tham chiếu khỏi các consumer group | Có thể loại bỏ dấu vết pending khi chưa xử lý xong |
| `ACKED` | Chỉ khi entry đã được đọc và ack bởi **tất cả group** liên quan | Không dọn entry vẫn cần xử lý | Có thể giữ nhiều entry hơn giới hạn count |

**`KEEPREF` là mặc định** cho `XTRIM` để giữ hành vi tương thích trước Redis 8.2. Nếu một Stream không có consumer group, các chế độ tham chiếu không có ý nghĩa thực tế.

### 11.2. Cú pháp XTRIM với chế độ tham chiếu

```redis
XTRIM events:orders MAXLEN ~ 100000 KEEPREF
XTRIM events:orders MAXLEN = 100000 ACKED
XTRIM events:orders MINID = 1760000000000-0 DELREF
```

Các lệnh trên là **ba lựa chọn chính sách**, không phải ba lệnh nên chạy nối tiếp một cách vô điều kiện:

- `KEEPREF`: ưu tiên dọn theo ngưỡng, giữ trạng thái pending cũ.
- `ACKED`: ưu tiên không xóa entry chưa được tất cả group ack, có thể vượt ngưỡng.
- `DELREF`: dọn triệt để cả tham chiếu PEL, chấp nhận rằng trạng thái chờ xử lý có thể mất.

Lưu ý: `DELREF` không được dùng chỉ vì muốn con số `XPENDING` giảm; làm vậy có thể che giấu công việc chưa hoàn tất.

### 11.3. Trimming kèm XADD từ Redis 8.2

Ví dụ:

```redis
XADD events:orders ACKED MAXLEN ~ 100000 * type updated orderId O-125
```

Tùy chọn `ACKED` khi trim giúp tránh loại entry chưa được mọi group xác nhận. Điều này có thể khiến Stream tăng lớn hơn 100.000 entry khi một group bị chậm hoặc ngừng xử lý. Ứng dụng phải giám sát và có kế hoạch xử lý consumer bị đình trệ.

### 11.4. XDELEX: phiên bản mở rộng của XDEL

**Không thêm trực tiếp `ACKED` hay `DELREF` vào cú pháp `XDEL` truyền thống.** Redis 8.2 cung cấp lệnh khác:

```redis
XDELEX key [KEEPREF | DELREF | ACKED] IDS numids id [id ...]
```

Ví dụ:

```redis
XDELEX events:orders ACKED IDS 2 1700000000000-0 1700000000001-0
```

Ở đây `IDS 2` nghĩa là phía sau có **hai ID**. Tùy chọn `ACKED` chỉ cho phép xóa các entry đã được tất cả group liên quan xác nhận; nếu chưa đáp ứng, entry sẽ được giữ.

Với `DELREF`, `XDELEX` có thể xóa cả tham chiếu PEL, kể cả tham chiếu còn sót với entry vốn đã mất khỏi Stream. Phải dùng cẩn trọng vì không thể dựa vào PEL để phục hồi job sau đó.

### 11.5. XACKDEL: xác nhận và xóa có điều kiện

Redis 8.2 có `XACKDEL` để kết hợp xác nhận trong một group và quyết định xóa:

```redis
XACKDEL key group [KEEPREF | DELREF | ACKED] IDS numids id [id ...]
```

Ví dụ:

```redis
XACKDEL events:orders workers ACKED IDS 1 1700000000000-0
```

Lệnh này xác nhận entry cho group `workers` và chỉ xóa payload khi điều kiện `ACKED` được thỏa với các group khác. Đây là một lựa chọn cho workflow cần phối hợp nhiều consumer group, **không thay thế việc hoàn tất tác động nghiệp vụ và xác nhận theo đúng thứ tự**.

Các lệnh `XDELEX`/`XACKDEL` không có trên Redis 7.x hoặc 8.0. Phải kiểm tra phiên bản máy chủ/client trước khi sử dụng; không viết logic giả định tất cả bản Redis đều hỗ trợ.

## 12. Thiết kế retention theo ba mục tiêu

### 12.1. Theo số entry: giới hạn bộ nhớ tương đối

**Use case:** dữ liệu telemetry chỉ cần khoảng 50.000 entry mới nhất, có thể bỏ dữ liệu cũ theo chính sách.

```redis
XADD telemetry:{device42}:events MAXLEN ~ 50000 * temp 27.5
```

Ưu điểm: đơn giản, đưa cắt tỉa vào đường ghi. Hạn chế: 50.000 entry **không tương ứng một kích thước byte cố định**; payload dài và các cấu trúc metadata cũng tiêu thụ bộ nhớ.

Nếu telemetry cần được xử lý bởi consumer group, phải đánh giá khả năng entry bị dọn trước khi consumer theo kịp. Không chọn MAXLEN chỉ dựa vào QPS trung bình; cần xét burst cao điểm và thời gian dừng lâu nhất có thể của consumer.

### 12.2. Theo thời gian: giữ cửa sổ trượt

**Use case:** giữ khoảng bảy ngày dữ liệu dựa trên Stream ID được tạo theo đồng hồ Redis.

Ở tầng ứng dụng hoặc job vận hành:

```text
cutoffMs = nowEpochMs - 7 * 24 * 60 * 60 * 1000
minId = cutoffMs + "-0"
XTRIM events:orders MINID ~ minId
```

Nếu muốn ngưỡng chính xác theo ID:

```redis
XTRIM events:orders MINID = 1760000000000-0
```

Ví dụ epoch trên không phải timestamp động. Thời gian được tính trong **mili giây Unix** và nên được lấy từ một nguồn clock đáng tin cậy. Có thể dùng `TIME` ở Redis để đối chiếu với đồng hồ client; không nhầm giây của `TIME` với mili giây của Stream ID.

Một số lưu ý:

- `MINID` không nhìn field `timestamp` trong payload.
- Dữ liệu có ID cũ hơn cutoff bị loại theo thứ tự ID dù có thể chưa được xử lý.
- Dữ liệu đến muộn nhưng được gắn ID mới có thể tồn tại lâu hơn thời gian sự kiện thực.
- Nếu dọn theo lịch, cần xử lý job dọn thất bại, tránh việc chính sách mất hiệu lực khi Stream ít có ghi mới.

### 12.3. Theo trạng thái xử lý: ưu tiên an toàn dữ liệu

**Use case:** entry chỉ được dọn khi các nhóm `billing` và `analytics` đều đã xác nhận xử lý.

Với Redis 8.2+, có thể cân nhắc:

```redis
XTRIM events:orders MAXLEN ~ 100000 ACKED
```

Hoặc, khi xử lý xong một ID trong group, dùng `XACKDEL ... ACKED` để kết hợp xác nhận và xóa có điều kiện. Tuy nhiên:

- Nếu một group không đọc hoặc không ack, Stream có thể tiếp tục lớn.
- Các group mới tạo, group bị hủy và quy tắc khôi phục ảnh hưởng semantics vận hành.
- `ACKED` không thay thế chính sách sao lưu, replay, xử lý sự kiện trùng và nhất quán dữ liệu ngoài Redis.

Nếu dùng Redis trước 8.2, ứng dụng phải tự phối hợp trạng thái các group và retention, hoặc lưu trữ lâu dài ở hệ thống có hợp đồng phù hợp. Chỉ kiểm tra `XPENDING == 0` của một group chưa đủ vì một entry có thể **chưa từng được group khác đọc**.

### 12.4. Khi yêu cầu mâu thuẫn

Giả sử hệ thống phải đồng thời bảo đảm:

1. Stream có tối đa 100.000 entry.
2. Không xóa entry chưa được mọi group xử lý.
3. Producer luôn được ghi, không giảm tốc hoặc chặn.

Nếu các consumer ngừng hoạt động trong thời gian dài, ba yêu cầu trên không thể cùng giữ vô thời hạn với chỉ một Stream. Cần thêm quyết định nghiệp vụ: chấp nhận tăng bộ nhớ, tạm giới hạn producer, chuyển dữ liệu sang kho bền vững, tăng năng lực tiêu thụ, hoặc chấp nhận mất dữ liệu theo SLA đã định.

## 13. Tương tác với Redis TTL, eviction và lưu bền

### 13.1. TTL áp dụng cho toàn Stream key

```redis
EXPIRE events:orders 3600
TTL events:orders
```

`EXPIRE` gắn thời hạn cho **cả Redis key**, không gắn TTL riêng cho từng entry. Khi key hết hạn, toàn bộ entry và trạng thái consumer group thuộc Stream đó không còn như trước.

Không dùng TTL 1 giờ trên một Stream chứa công việc cần được giữ 7 ngày. Nếu cần giữ entry theo tuổi, chọn `MINID` hoặc cơ chế phù hợp; nếu cần xóa toàn bộ phiên làm việc sau một thời điểm, TTL cấp khóa có thể đúng mục đích nhưng phải chấp nhận xóa toàn Stream.

Thêm entry bằng `XADD` trên key hiện có thường không tự gia hạn TTL của key. Vì thế một Stream có lượng ghi liên tục vẫn có thể hết hạn đúng mốc đã đặt trước đó.

### 13.2. Eviction không giống trim

Khi Redis đạt giới hạn bộ nhớ và dùng chính sách eviction, một **Redis key** có thể bị loại bỏ trước hạn. Đây không phải việc `XTRIM` đang chọn entry cũ nhất theo ID. Nếu Stream có dữ liệu không được phép mất, phải cân nhắc chính sách `maxmemory`, sức chứa bộ nhớ, persistence và chiến lược backup/khôi phục.

### 13.3. Persistence và replication

Stream và trạng thái consumer group có thể được lưu qua AOF/RDB và replication theo cấu hình Redis. Nhưng replication thường có độ trễ; một ghi hoặc lệnh dọn vừa chạy trên primary chưa chắc đã được replica mới nhận trước khi xảy ra failover.

Không suy luận “`XTRIM` đã trả thành công” đồng nghĩa việc xóa đã được áp dụng ngay đến mọi backup/replica và không thể phục hồi từ mọi snapshot. Nếu mục tiêu là xóa dữ liệu vì bảo mật/quy định, chính sách phải xét **AOF, RDB, backups, replicas, logs, hệ thống downstream và thời gian lưu trữ**.

### 13.4. Xóa payload không hoàn tác tác động bên ngoài

`XDEL` hoặc `XTRIM` chỉ thay đổi dữ liệu trong Redis Stream. Nó không xóa email đã gửi, bản ghi đã chuyển sang database khác, file đã ghi ra object storage hay tác động thanh toán đã hoàn tất. Retention của luồng sự kiện và retention của hệ thống nhận dữ liệu là hai bài toán phải phối hợp.

## 14. Giới hạn theo số entry không phải giới hạn theo byte

Ví dụ:

```text
Stream A: 10000 entry, mỗi payload ~100 byte
Stream B: 10000 entry, mỗi payload ~10 KB

Cùng MAXLEN 10000 nhưng mức sử dụng bộ nhớ có thể khác rất lớn.
```

Thực tế còn có overhead do key, ID, cấu trúc macro node, metadata consumer group, PEL và allocator. Vì vậy:

- `XLEN` trả số entry hiện còn, **không phải byte**.
- `MEMORY USAGE key` ước lượng lượng bộ nhớ dùng cho key tại thời điểm đo.
- `XINFO STREAM key` cho biết length, ID đầu/cuối và nhiều thông tin cấu trúc hữu ích.
- `XPENDING`, `XINFO GROUPS` và `XINFO CONSUMERS` giúp kiểm tra tiến độ tiêu thụ.

`XDEL` từng entry ở giữa có thể chưa thu hồi tương ứng với payload đã xóa ngay lập tức. Khi quan sát memory, đừng nhầm sự giảm `XLEN` với số byte chắc chắn đã trả lại hệ thống.

Nếu bộ nhớ cao, nên xem cả việc **payload quá lớn**, throughput, số group/consumer, số pending, độ trễ dọn và fragmentation; không tăng mức độ xóa một cách mù quáng.

## 15. Giám sát retention và consumer group

Các lệnh kiểm tra hữu ích:

```redis
XLEN events:orders
XINFO STREAM events:orders
XINFO GROUPS events:orders
XPENDING events:orders billing
MEMORY USAGE events:orders
XRANGE events:orders - + COUNT 3
XREVRANGE events:orders + - COUNT 3
```

Các kết quả cần đọc đúng:

| Tín hiệu | Đọc thế nào | Điểm dễ nhầm |
| --- | --- | --- |
| `XLEN` | Số entry hiện giữ | Không phải tổng sự kiện đã từng ghi |
| `XINFO STREAM` | Metadata, entry đầu/cuối, ID mới nhất… | ID lớn nhất từng tạo không nhất thiết còn payload |
| `XINFO GROUPS` | Trạng thái group, pending, tiến độ | Lag không phải lúc nào cũng tính được chính xác |
| `XPENDING` | Các tham chiếu chưa ack trong một group | Entry có thể đã mất payload vì trim/delete |
| `MEMORY USAGE` | Ước lượng bộ nhớ của key | Không quy đổi tuyến tính từ `XLEN` |
| `XRANGE ... COUNT n` | Mẫu entry đầu Stream | Không cho biết tất cả entry hay trạng thái group |
| `XREVRANGE ... COUNT n` | Mẫu entry cuối Stream | Không đồng nghĩa những entry này đã ack |

Nên có metric và cảnh báo:

1. **Stream length / memory** và tốc độ tăng theo thời gian.
2. **Số entry mới/giây**, số entry trim/xóa mỗi lượt, thời gian chạy lệnh.
3. **Pending count và độ tuổi pending lâu nhất** cho từng group.
4. **Consumer lag**, lỗi, retry, số lần nhận lại message và số job không tìm được payload.
5. **Ngưỡng retention thực tế:** ID đầu Stream so với cutoff mong muốn.
6. **Số lần dọn bị từ chối do ACKED** hoặc Stream vượt target khi group xử lý chậm.

Không đưa từng entry ID hoặc payload nhạy cảm vào nhãn metric; điều đó làm tăng cardinality và có thể rò rỉ dữ liệu. Log nên lưu stream key ở phạm vi thích hợp, số entry được dọn, policy và thời điểm chạy.

## 16. Java: biểu diễn chính sách retention rõ đơn vị

Ví dụ Java dưới đây dùng một **adapter trừu tượng cho Redis** để tránh ràng buộc vào chữ ký thư viện Lettuce/Jedis/Spring Data Redis chưa xác minh. Mỗi phương thức của adapter đại diện cho một lệnh Redis được ghi rõ bên dưới. Khi triển khai thực tế, dùng API phù hợp với client và phiên bản Redis hiện có.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class StreamRetentionService {
    public interface RedisStreamGateway {
        // XTRIM key MAXLEN ~ maxEntries
        long trimApproxMaxLen(String key, long maxEntries);

        // XTRIM key MINID ~ minimumId
        long trimApproxMinId(String key, String minimumId);

        // XLEN key
        long length(String key);
    }

    private final RedisStreamGateway redis;
    private final Clock clock;

    public StreamRetentionService(RedisStreamGateway redis, Clock clock) {
        this.redis = Objects.requireNonNull(redis);
        this.clock = Objects.requireNonNull(clock);
    }

    public long keepApproximatelyLatest(String key, long maxEntries) {
        if (key == null || key.isBlank() || maxEntries <= 0) {
            throw new IllegalArgumentException("Invalid key or maxEntries");
        }
        return redis.trimApproxMaxLen(key, maxEntries);
    }

    public long keepApproximatelySince(String key, Duration retention) {
        if (key == null || key.isBlank() || retention == null
                || retention.isZero() || retention.isNegative()) {
            throw new IllegalArgumentException("Invalid retention policy");
        }

        Instant cutoff = Instant.now(clock).minus(retention);
        String minimumId = cutoff.toEpochMilli() + "-0";
        return redis.trimApproxMinId(key, minimumId);
    }

    public long currentLength(String key) {
        return redis.length(key);
    }
}
```

Điểm đáng chú ý:

- `Clock` giúp **unit test logic tính cutoff** không phải chờ thời gian thực.
- `Duration` giúp tránh lẫn giây/phút/mili giây ở tầng ứng dụng.
- `minimumId = epochMillis + "-0"` đặt một ngưỡng ID; entry có ID nhỏ hơn ngưỡng sẽ bị dọn theo chính sách.
- Kết quả `trimApproxMaxLen` / `trimApproxMinId` là **số entry đã dọn**, không phải chiều dài còn lại.
- Ví dụ dùng `~` nên **không kiểm tra chiều dài bằng chính xác ngưỡng**.
- Đoạn code chưa có cơ chế `ACKED`; nó chỉ phù hợp khi chính sách cho phép dọn theo count/time hoặc khi việc bảo vệ consumer đã được giải quyết ở một tầng khác.

**Giới hạn quan trọng:** `Clock` ở Java phản ánh đồng hồ ứng dụng, còn ID tự sinh của Redis dựa trên thời gian máy chủ. Nếu hai đồng hồ lệch, cutoff có thể sớm hoặc muộn hơn mong muốn. Khi cần chặt chẽ, hãy đối chiếu `TIME` của Redis và thiết kế nguồn thời gian có kiểm soát.

### 16.1. Cơ chế thực thi của adapter

| Lời gọi Java | Redis command tương ứng |
| --- | --- |
| `trimApproxMaxLen("events:orders", 100000)` | `XTRIM events:orders MAXLEN ~ 100000` |
| `trimApproxMinId("events:orders", "1760000000000-0")` | `XTRIM events:orders MINID ~ 1760000000000-0` |
| `length("events:orders")` | `XLEN events:orders` |

Không tự nối chuỗi lệnh Redis từ dữ liệu không kiểm tra rồi chuyển qua shell. Client Java phù hợp nên xây câu lệnh theo API/protocol, có xác thực, TLS, timeout và retry policy được cấu hình riêng.

### 16.2. Test unit cho cutoff

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class RetentionCutoffTest {
    @Test
    void sevenDaysBeforeFixedClockIsDeterministic() {
        Instant now = Instant.parse("2026-11-29T01:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);

        Instant cutoff = Instant.now(clock).minus(Duration.ofDays(7));

        assertEquals(
            Instant.parse("2026-11-22T01:00:00Z").toEpochMilli() + "-0",
            cutoff.toEpochMilli() + "-0"
        );
    }
}
```

Kiểm thử này chỉ xác minh cách **tính ID cutoff**, không xác nhận Redis đã dọn dữ liệu đúng kỳ vọng. Kiểm thử tích hợp cần chạy Redis thật và dùng Stream ID được kiểm soát, như các kịch bản ở phần tiếp theo.

## 17. Kiểm thử XTRIM, XDEL và PEL

### 17.1. MAXLEN exact

```redis
DEL test:stream:maxlen
XADD test:stream:maxlen 1000-0 e a
XADD test:stream:maxlen 2000-0 e b
XADD test:stream:maxlen 3000-0 e c
XADD test:stream:maxlen 4000-0 e d
XTRIM test:stream:maxlen MAXLEN = 2
XLEN test:stream:maxlen
XRANGE test:stream:maxlen - +
```

Kỳ vọng: `XTRIM` trả `2`; `XLEN` trả `2`; hai ID còn lại là `3000-0` và `4000-0`.

### 17.2. MINID có ranh giới chính xác

```redis
DEL test:stream:minid
XADD test:stream:minid 1000-0 e a
XADD test:stream:minid 2000-0 e b
XADD test:stream:minid 3000-0 e c
XTRIM test:stream:minid MINID = 2000-0
XRANGE test:stream:minid - +
```

Kỳ vọng: xóa `1000-0`; giữ `2000-0` và `3000-0`. Điều kiện là `ID < minId`, không phải `ID <= minId`.

### 17.3. XDEL chọn lọc

```redis
DEL test:stream:xdel
XADD test:stream:xdel 1000-0 e a
XADD test:stream:xdel 2000-0 e b
XADD test:stream:xdel 3000-0 e c
XDEL test:stream:xdel 2000-0
XDEL test:stream:xdel 2000-0
XLEN test:stream:xdel
```

Kỳ vọng: `XDEL` lần đầu trả `1`, lần hai trả `0`, `XLEN` là `2`.

### 17.4. Không kiểm thử ~ bằng equality

```redis
XTRIM test:stream:maxlen MAXLEN ~ 2
```

Kiểm thử đúng nên chấp nhận rằng kết quả có thể không cắt chính xác về `2`. Kiểm thử ở mức nhỏ có thể không quan sát được việc dọn vì cách Redis tổ chức các node; muốn kiểm tra **tính chính xác của ngưỡng**, dùng `=` thay vì `~`.

### 17.5. PEL và entry mất payload

```redis
DEL test:stream:pel
XADD test:stream:pel 1000-0 e pending
XADD test:stream:pel 2000-0 e later
XGROUP CREATE test:stream:pel group-a 0
XREADGROUP GROUP group-a c1 COUNT 1 STREAMS test:stream:pel >
XPENDING test:stream:pel group-a
XDEL test:stream:pel 1000-0
XRANGE test:stream:pel - +
XPENDING test:stream:pel group-a
```

Kỳ vọng:

- `1000-0` không còn payload trong `XRANGE`.
- PEL của `group-a` có thể vẫn tham chiếu `1000-0` theo hành vi mặc định.
- Không được diễn giải “PEL có ID” thành “dữ liệu có thể xử lý lại nguyên vẹn”.

Nếu máy chủ hỗ trợ Redis 8.2+, nên tách bài test `XTRIM ... KEEPREF` / `DELREF` / `ACKED` để thấy khác biệt. Không chạy `DELREF` trên Stream sản xuất trước khi hiểu hệ quả đối với các group chưa xử lý.

## 18. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Không trim Stream có ghi liên tục | Bộ nhớ tăng theo thời gian | Chính sách `MAXLEN`/`MINID` và giám sát |
| Dùng `MAXLEN 1000` rồi tưởng giữ 1.000 giây | Retention lệch rất xa ý định | Phân biệt count với thời gian |
| Dùng `~` nhưng đòi `XLEN == N` | Test báo lỗi giả | Dùng `=` nếu thực sự cần exact |
| Cho rằng `LIMIT 0` là không dọn | Một lệnh có thể làm quá nhiều việc | Hiểu LIMIT là giới hạn quét, 0 tắt giới hạn |
| Tính MINID bằng giây Unix thay vì mili giây | Dọn sai mốc | Dùng epoch milliseconds và ID phù hợp |
| Dùng thời gian sự kiện trong payload làm như Stream ID | Dọn sai theo thời gian nghiệp vụ | Xác định cách tạo ID và nguồn clock |
| Dùng `XDEL` để giải phóng toàn bộ bộ nhớ tức thì | Bộ nhớ có thể không giảm tương ứng | Theo dõi `MEMORY USAGE`, hiểu cấu trúc lưu trữ |
| Xóa pending entry rồi tin PEL còn payload | Job không thể replay nguyên vẹn | Phân biệt payload và PEL |
| Coi `XACK` là xóa entry | Stream tiếp tục lớn dù group đã ack | Dùng retention/xóa payload riêng |
| Coi ack ở một group là đủ cho mọi group | Group khác có thể chưa xử lý | Dùng chính sách bảo vệ all-groups nếu cần |
| Dùng `DELREF` để “làm sạch pending” | Mất dấu vết job chưa hoàn tất | Chỉ chọn sau khi đã xác định chính sách dữ liệu |
| Dùng `XDEL key ACKED id` | Sai cú pháp XDEL | Redis 8.2 dùng `XDELEX ... ACKED IDS ...` |
| Dùng TTL cho Stream và nghĩ mỗi entry có TTL riêng | Toàn Stream và group biến mất khi key hết hạn | Dùng MINID/retention entry |
| Chỉ giới hạn số entry mà không tính byte | Vẫn có thể hết bộ nhớ | Theo dõi payload, PEL, memory và eviction |
| Đặt giới hạn cứng đồng thời đòi không mất entry chưa ack | Không thể bảo đảm khi consumer quá chậm | Chọn ưu tiên, backpressure hoặc kho lưu trữ khác |

## 19. Bài tập vận dụng

**Bài 1 — MAXLEN.** Stream có ID `10-0, 20-0, 30-0, 40-0, 50-0`. Chạy `XTRIM s MAXLEN = 2` khi chưa có các chính sách bảo vệ khác. Còn ID nào?

**Đáp án:** `40-0` và `50-0`; `XTRIM` trả số entry bị xóa là `3`.

**Bài 2 — MINID.** Với Stream gồm `1000-0, 2000-0, 3000-0`, chạy `XTRIM s MINID = 2000-0`. Entry `2000-0` có bị xóa không?

**Đáp án:** Không. Chỉ các ID nhỏ hơn `2000-0` bị xóa.

**Bài 3 — Cắt gần đúng.** `XTRIM s MAXLEN ~ 1000` trả `0` nhưng `XLEN s` là `1020`. Redis có nhất thiết bị lỗi?

**Đáp án:** Không. `~` cho phép cắt gần đúng theo cấu trúc lưu trữ; có thể giữ nhiều hơn ngưỡng.

**Bài 4 — XDEL.** Chạy `XDEL s 2000-0` hai lần liên tiếp, không có ghi mới. Phản hồi của hai lần có thể là gì?

**Đáp án:** Lần đầu `1` nếu entry tồn tại; lần sau `0` vì không còn entry để xóa.

**Bài 5 — PEL.** Consumer đã nhận ID `5000-0` nhưng chưa ack. Ứng dụng dùng `XDEL s 5000-0`. Có thể đọc lại payload chỉ từ PEL không?

**Đáp án:** Không. PEL lưu tham chiếu và trạng thái giao việc, không phải bản sao payload.

**Bài 6 — Multiple groups.** Group A đã `XACK`, group B chưa hề đọc entry. Có nên mặc định xóa entry chỉ vì A không còn pending?

**Đáp án:** Không. B có thể vẫn cần entry; trong Redis 8.2, `ACKED` hỗ trợ yêu cầu được tất cả group xác nhận trước khi xóa.

**Bài 7 — Retention theo thời gian.** Muốn cắt theo khoảng bảy ngày kể từ lúc Redis gắn ID tự sinh, nên dùng `MAXLEN` hay `MINID`?

**Đáp án:** `MINID` với cutoff epoch milliseconds phù hợp. Cần tính mốc động, đối chiếu đồng hồ và chấp nhận các giới hạn khi ID không phản ánh thời gian sự kiện.

**Bài 8 — Giới hạn cứng và an toàn.** Producer ghi 10.000 entry/s, consumer ngừng 2 giờ, nhưng hệ thống yêu cầu “Stream luôn ≤ 10.000 entry và không mất job chưa xử lý”. Có thể bảo đảm đồng thời không?

**Đáp án:** Không với chỉ một giới hạn count cố định khi không giảm tốc producer hoặc có kho đệm khác. Cần ưu tiên, backpressure, lưu trữ ngoài hoặc tăng năng lực xử lý.

**Bài 9 — XDELEX.** Redis 8.2 có lệnh nào hỗ trợ xóa theo ID nhưng chỉ khi tất cả group đã ack? `XDEL` có sẵn tùy chọn `ACKED` không?

**Đáp án:** Dùng `XDELEX ... ACKED IDS n ...`; `XDEL` truyền thống không có tùy chọn đó.

**Bài 10 — XADD và idle Stream.** Một job chỉ thực thi retention bằng `XADD ... MINID ~ cutoff` khi có sự kiện mới. Nếu không có sự kiện trong vài ngày, entry cũ có tự bị dọn theo lịch không?

**Đáp án:** Không. Việc trim chỉ diễn ra khi có lệnh thực thi. Cần job `XTRIM MINID` định kỳ nếu yêu cầu lưu giữ theo giờ/ngày phải được thực hiện ngay cả lúc Stream không nhận ghi.

## 20. Checklist triển khai thực tế

- [ ] Đã xác định retention theo **số entry**, **mốc Stream ID/thời gian**, **ACK của các group** hay kết hợp.
- [ ] Đã phân biệt Stream ID với timestamp của sự kiện nghiệp vụ.
- [ ] Đã quyết định rõ `MAXLEN =` hay `MAXLEN ~`; không kiểm thử ~ bằng equality.
- [ ] Đã hiểu `MINID` xóa ID **nhỏ hơn** ngưỡng, không xóa ID bằng ngưỡng.
- [ ] Với `LIMIT`, đã kiểm soát chi phí mỗi lệnh và không nhầm LIMIT 0 với không dọn.
- [ ] Với `XADD` kèm trim, đã biết nó không tạo job dọn định kỳ khi không có ghi mới.
- [ ] Với `XDEL`, đã xác định ID và chấp nhận việc bộ nhớ không giảm ngay theo số entry.
- [ ] Đã đánh giá khả năng còn PEL reference nhưng không còn payload; không phụ thuộc PEL để replay dữ liệu đã xóa.
- [ ] Đã kiểm tra version Redis trước khi sử dụng `KEEPREF`, `DELREF`, `ACKED`, `XDELEX` hoặc `XACKDEL`.
- [ ] Không dùng `DELREF` chỉ để giảm số pending nếu chưa xác nhận an toàn nghiệp vụ.
- [ ] Đã có phương án khi consumer chậm khiến retention an toàn vượt ngưỡng bộ nhớ.
- [ ] Đã tách TTL cấp key, eviction và persistence khỏi chính sách dọn entry.
- [ ] Đã giám sát `XLEN`, `MEMORY USAGE`, `XINFO GROUPS`, `XPENDING` và tiến độ các group.
- [ ] Đã kiểm thử các trường hợp exact/approximate, ID ranh giới, entry đã bị xóa, consumer pending và failover/retry.
- [ ] Đã có quyết định lưu trữ/bảo mật đối với bản sao ở replica, AOF/RDB, backup và hệ thống nhận dữ liệu.

**Kết luận:** `XTRIM` dọn **đoạn đầu Stream** theo số lượng (`MAXLEN`) hoặc ngưỡng ID (`MINID`); `XDEL` xóa **entry cụ thể theo ID**. Hai lệnh không tự hiểu một message đã được mọi consumer xử lý hay chưa. Khi dùng Streams làm hàng đợi quan trọng, cần thiết kế retention cùng **PEL, ACK, khả năng replay và sức chứa bộ nhớ**. Redis 8.2 bổ sung các chế độ `KEEPREF`, `DELREF`, `ACKED` và lệnh `XDELEX`/`XACKDEL` để kiểm soát tốt hơn, nhưng lựa chọn đúng vẫn phụ thuộc yêu cầu về an toàn dữ liệu và khả năng chấp nhận tăng dung lượng.

## Tài liệu tham khảo

- [Redis — XTRIM: MAXLEN, MINID, approximate và tham chiếu consumer group](https://redis.io/docs/latest/commands/xtrim/)
- [Redis — XDEL: xóa entry theo ID](https://redis.io/docs/latest/commands/xdel/)
- [Redis — XDELEX: xóa entry có kiểm soát nhóm tiêu thụ (Redis 8.2+)](https://redis.io/docs/latest/commands/xdelex/)
- [Redis — XACKDEL: xác nhận và xóa có điều kiện (Redis 8.2+)](https://redis.io/docs/latest/commands/xackdel/)
- [Redis — XADD: thêm entry kèm tùy chọn trim](https://redis.io/docs/latest/commands/xadd/)
- [Redis — Streams: consumer groups, pending và retention](https://redis.io/docs/latest/develop/data-types/streams/)
