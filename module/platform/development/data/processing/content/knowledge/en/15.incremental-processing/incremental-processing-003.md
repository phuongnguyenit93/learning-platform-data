# Giới hạn của việc chỉ dùng thời gian cập nhật để phát hiện thay đổi

Trong pipeline **DATA_PROCESSING**, xử lý tăng dần (*incremental processing*) nhằm chỉ đọc và xử lý những dữ liệu mới hoặc đã thay đổi thay vì tính lại toàn bộ tập dữ liệu ở mỗi lần chạy. Một cách triển khai rất phổ biến là lưu thời gian cập nhật cuối cùng, chẳng hạn `updated_at`, rồi truy vấn các hàng có thời gian mới hơn:

~~~sql
SELECT *
FROM orders
WHERE updated_at > :last_updated_at;
~~~

Cách này dễ hiểu, nhưng **không bảo đảm tìm được mọi thay đổi**. Bản ghi có thể thay đổi mà `updated_at` không đổi; nhiều bản ghi có thể trùng timestamp; giao dịch ghi dữ liệu có thể commit sau khi job đã đọc qua; bản ghi bị xóa cứng không còn hiện diện để truy vấn. Nếu dùng kết quả thiếu này cho lọc, join, gom nhóm, tính tổng doanh thu hoặc dựng trạng thái hiện tại, sai lệch có thể kéo dài qua các lần chạy.

Bài thuộc chương **Xử lý tăng dần** này phân tích chính xác những giới hạn của việc dùng `updated_at`, giải thích khi nào có thể chấp nhận mô hình polling theo thời gian, cách giảm rủi ro và khi nào cần dùng **CDC (*Change Data Capture*)**, log giao dịch, version/sequence hoặc một nguồn sự kiện có hợp đồng mạnh hơn. Ví dụ dùng **Java Collections, Stream API, SQL** và liên hệ đến batch, streaming, xử lý phân tán, trạng thái, điều tiết tải, xử lý lỗi và đối soát đầu ra.

## 1. Phải xác định muốn phát hiện điều gì trước khi chọn cursor

“Có thay đổi” có thể mang ít nhất ba nghĩa khác nhau:

| Mục tiêu | Câu hỏi cần trả lời | Dùng `updated_at` đơn thuần có đủ không? |
|---|---|---|
| **Trạng thái cuối của bản ghi** (*latest state*) | Sau lần đọc, mỗi đơn đang ở trạng thái nào? | Có thể đủ trong phạm vi giới hạn nếu cập nhật timestamp đáng tin cậy và không cần biết bản ghi xóa cứng |
| **Mọi lần thay đổi** (*change history*) | Một đơn đã đi từ `CREATED → PAID → REFUNDED` thế nào? | **Không**: một bản ghi hiện tại chỉ phản ánh một trạng thái tại thời điểm đọc |
| **Tác động chính xác lên downstream** | Cần thêm, sửa hay thu hồi giá trị nào để báo cáo đúng? | Chỉ có thể nếu biết event/version trước, khóa ổn định và cơ chế idempotency/retraction phù hợp |

Ví dụ, bảng `orders` có một hàng `O-101`, status được cập nhật hai lần trong một phút:

~~~text
10:00:00  O-101 = CREATED
10:00:10  O-101 = PAID
10:00:20  O-101 = REFUNDED
10:01:00  Job polling đọc O-101 = REFUNDED
~~~

Job polling trạng thái cuối có thể đọc đúng `REFUNDED`, nhưng **không thấy riêng sự kiện `PAID`**. Nếu hệ thống chỉ cần dựng bảng trạng thái hiện tại, điều đó có thể chấp nhận. Nếu cần ghi sổ chuyển trạng thái, gửi thông báo thanh toán hay đối soát audit, việc mất một sự kiện trung gian là sai.

**Nguyên tắc:** truy vấn các hàng hiện đang có `updated_at` không phải là truy vấn một **lịch sử thay đổi bất biến**.

## 2. Mô hình polling theo thời gian và checkpoint

Một job đơn giản thường làm như sau:

~~~mermaid
flowchart TD
    A[Đọc checkpoint lần trước] --> B[Truy vấn hàng có updated_at mới hơn]
    B --> C[Parse và chuẩn hóa dữ liệu]
    C --> D[Lọc, biến đổi, join, gom nhóm]
    D --> E[Ghi sink/aggregate]
    E --> F[Commit checkpoint mới]
    F --> G[Đợi chu kỳ tiếp theo]
    G --> A
~~~

Giả sử lần trước job lưu checkpoint `2026-11-29T03:00:00Z`, tương đương 10:00 sáng giờ Việt Nam. Sau đó job gọi:

~~~sql
SELECT order_id, status, amount, updated_at
FROM orders
WHERE updated_at > :checkpoint
ORDER BY updated_at, order_id;
~~~

Câu lệnh này **chỉ thấy những hàng còn tồn tại** và có `updated_at` thỏa điều kiện tại thời điểm truy vấn. Nó không trả lời được:

- Có hàng nào đã bị xóa không?
- Có bản cập nhật nào bị bỏ qua vì timestamp quá cũ hoặc bằng checkpoint không?
- Có giao dịch nào đang chạy nhưng chưa commit không?
- Bảng đọc có phải là bản sao trễ so với bảng ghi không?
- Có hàng nào thay đổi nhiều lần kể từ checkpoint không?
- Có bao nhiêu phiên bản của cùng hàng đã xảy ra nhưng không còn lưu trong bảng?
- Ghi sink và lưu checkpoint có thành công cùng nhau không?

Mọi thiết kế incremental phải ghi rõ **định nghĩa checkpoint**: đó là “timestamp lớn nhất đã nhìn thấy”, “thời điểm mở snapshot”, “vị trí cuối trong log nguồn”, hay “vị trí đã xử lý và commit an toàn”? Bốn khái niệm này **không tương đương**.

## 3. Giới hạn thứ nhất: nhiều bản ghi có cùng thời gian cập nhật

Nguồn có thể lưu timestamp ở độ chính xác giây, mili giây hoặc micro giây. Nhiều bản ghi được cập nhật rất gần nhau sẽ có cùng giá trị `updated_at`.

Ví dụ trang đầu chỉ lấy hai hàng:

| order_id | updated_at | amount |
|---|---|---:|
| O-101 | 10:00:00 | 100 |
| O-102 | 10:00:00 | 200 |
| O-103 | 10:00:00 | 300 |
| O-104 | 10:00:01 | 400 |

Nếu page 1 lấy O-101 và O-102 rồi checkpoint thành `10:00:00`, câu truy vấn tiếp theo:

~~~sql
WHERE updated_at > '2026-11-29 10:00:00'
~~~

sẽ **bỏ sót O-103**, vì thời gian của O-103 **bằng** checkpoint dù bản ghi chưa được đọc.

Đổi thành `updated_at >= checkpoint` giúp không bỏ lỡ các giá trị bằng nhau ở biên, nhưng sẽ **đọc lại O-101 và O-102**. Nếu downstream chỉ append hoặc cộng thêm tiền, việc đọc lại có thể gây double count.

### Composite cursor theo timestamp và khóa ổn định

Với một snapshot cố định, có thể sắp xếp và phân trang theo cặp `(updated_at, id)`:

~~~sql
-- Ví dụ keyset pagination: id phải có thứ tự ổn định.
SELECT order_id, amount, updated_at
FROM orders
WHERE updated_at > :cursor_time
   OR (updated_at = :cursor_time AND order_id > :cursor_id)
ORDER BY updated_at ASC, order_id ASC
LIMIT :page_size;
~~~

Sau mỗi trang xử lý và ghi an toàn, cursor là **cặp** của bản ghi cuối, ví dụ `(10:00:00,O-102)`. Trang tiếp theo sẽ thấy O-103 trước O-104.

Đây là cải tiến quan trọng cho **phân trang trong một tập dữ liệu ổn định**. Tuy nhiên:

- Nếu một cập nhật mới commit **sau** khi đã đi qua vị trí `(10:00:00,O-102)` nhưng có khóa nhỏ hơn, composite cursor vẫn có thể bỏ qua nó.
- Nếu `updated_at` của một hàng đang được quét thay đổi, thứ tự có thể bị dịch chuyển khi đọc các trang ở các snapshot khác nhau.
- Nếu `id` không duy nhất hoặc có thể thay đổi, cursor không xác định đầy đủ.
- Nếu dùng `OFFSET` thay vì keyset pagination khi dữ liệu đang được thêm/xóa, có thể đọc lặp hoặc bỏ sót vì vị trí hàng thay đổi.

**Composite cursor giải quyết việc hòa timestamp khi phân trang ổn định; nó không tự giải quyết thứ tự commit, xóa cứng hoặc lịch sử thay đổi.**

## 4. Giới hạn thứ hai: thời gian cập nhật không phản ánh thứ tự commit

Đây là lỗi tinh vi và có hậu quả lớn. Hãy xét hai giao dịch:

~~~text
10:00:00  T1 bắt đầu, cập nhật O-101.updated_at = 10:00:00
10:00:02  T2 bắt đầu, cập nhật O-102.updated_at = 10:00:02
10:00:03  T2 COMMIT
10:00:04  Job polling chỉ thấy O-102; lưu checkpoint = 10:00:02
10:00:06  T1 mới COMMIT
10:00:10  Job polling tiếp theo dùng updated_at > 10:00:02
~~~

O-101 vừa commit nhưng vẫn có `updated_at=10:00:00`, **nhỏ hơn checkpoint**. Job có thể bỏ sót O-101 **mãi mãi**.

Điều này có thể xảy ra ngay cả khi dùng đồng hồ của **cùng một database**, vì thời điểm gán timestamp và thời điểm commit khác nhau. Ví dụ một trường được gán tại lúc bắt đầu giao dịch, tại lúc chạy lệnh `UPDATE` hoặc do ứng dụng tạo ra đều có thể **không theo thứ tự commit**.

Một `ORDER BY updated_at, id` không giải quyết được sự khác biệt này. Ngay cả timestamp do máy chủ DB tạo ra cũng **không mặc nhiên là commit timestamp**. Một source log có **vị trí commit/transaction** được định nghĩa rõ có thể cung cấp trật tự mạnh hơn, nhưng các hệ thống CDC cũng cần tuân thủ hợp đồng log và transaction cụ thể.

### Dùng upper watermark có đủ không?

Chọn khoảng:

~~~text
[lower_bound, upper_bound)
~~~

với `upper_bound` lấy tại đầu job giúp **giới hạn phạm vi truy vấn** và dễ retry, nhưng **chưa đủ** nếu giao dịch chưa commit vẫn có `updated_at < upper_bound`. Khi giao dịch commit sau lần quét, nó vẫn có timestamp cũ.

Muốn khẳng định không bỏ sót, phải có một **ràng buộc nguồn** đáng tin cậy, chẳng hạn: “mọi thay đổi commit sau cutoff bắt buộc có cursor lớn hơn cutoff theo một thứ tự đơn điệu”, hoặc dùng log CDC có vị trí commit được quản lý. Trong DB tổng quát, chỉ chọn `NOW()` rồi coi đó là ranh giới an toàn **không tạo ra ràng buộc này**.

## 5. Giới hạn thứ ba: đồng hồ lệch, timezone và độ chính xác timestamp

Thời gian cập nhật có thể do ứng dụng tạo ở nhiều máy thay vì từ một nguồn đồng hồ thống nhất:

~~~text
Worker A đồng hồ chạy nhanh 4 phút -> updated_at = 10:04
Worker B đồng hồ chạy đúng giờ     -> updated_at = 10:01
~~~

Job đọc giá trị `10:04` và cập nhật checkpoint lên đó. Một thay đổi thực sự **xảy ra sau** ở Worker B nhưng mang timestamp `10:01` có thể không bao giờ được đọc. Đồng hồ bị điều chỉnh bởi NTP hoặc quản trị hệ thống cũng có thể khiến timestamp **đi lùi**.

Những khác biệt thường gặp:

| Nguồn rủi ro | Ví dụ | Hậu quả |
|---|---|---|
| Clock skew giữa máy ứng dụng | Một server chạy trước 4 phút | Cursor nhảy tới tương lai, bỏ thay đổi thật đến sau |
| Ghi timestamp ở độ chính xác thấp | Giây thay vì micro giây | Nhiều hàng trùng `updated_at` |
| Chuyển đổi timezone sai | Lưu `LocalDateTime` không kèm vùng giờ | Hai worker hiểu một timestamp thành hai instant khác nhau |
| Truncate/round khác nhau | Java nanosecond, DB microsecond | Hàng tại biên được phân trang/lọc không nhất quán |
| Giá trị timestamp được backfill | Bổ sung dữ liệu lịch sử mang thời gian cũ | Không vượt qua checkpoint hiện tại |
| Giá trị thiếu hoặc null | `updated_at=null` | Không được chọn bởi điều kiện so sánh |
| Thay đổi timezone mặc định của session | Một job đọc/ghi theo UTC, job khác theo giờ máy | Thay đổi cùng nguồn lại được diễn giải khác |

Nên lưu và so sánh thời điểm bằng `Instant` hoặc biểu diễn UTC có offset/zone rõ, đồng thời hiểu precision của DB. Nhưng **chuẩn hóa timezone chỉ giải quyết cách diễn giải thời điểm**, không giải quyết thứ tự commit và đồng hồ nguồn không đáng tin.

### Không tự thêm một “epsilon” vào checkpoint

Thêm một mili giây để tránh bản đọc lại là sai nếu DB dùng microsecond hoặc nếu có bản ghi timestamp bằng giá trị giữa hai mốc. Tương tự, đổi `>` thành `>=` mà không có idempotency chỉ chuyển nguy cơ **mất bản ghi** thành nguy cơ **đếm trùng**.

Giải pháp phải có **cặp điều kiện truy vấn + cơ chế dedup/upsert**, cùng hợp đồng timestamp rõ ràng; không dựa vào sai số giả định ngẫu nhiên.

## 6. Giới hạn thứ tư: DELETE không còn bản ghi để quét

Giả sử bảng `orders` ban đầu có:

~~~text
(O-101, amount=100, updated_at=10:00)
(O-102, amount=200, updated_at=10:00)
~~~

Sau đó, O-101 bị xóa bằng:

~~~sql
DELETE FROM orders WHERE order_id = 'O-101';
~~~

Lần polling sau theo `updated_at` chỉ thấy **các hàng còn sống**. O-101 không có hàng mới để báo “đã xóa”. Nếu downstream giữ bản sao trong data warehouse hoặc bảng tổng hợp, nó có thể **giữ mãi O-101** và cộng 100 vào báo cáo dù bản ghi nguồn đã biến mất.

Các phương án cần xét:

| Phương án | Có quan sát xóa không? | Điều kiện/ràng buộc |
|---|---|---|
| Poll `updated_at` trên bảng hiện tại | **Không** thấy hard delete | Chỉ phản ánh hàng còn tồn tại |
| Soft delete (`deleted=true`, cập nhật `updated_at`) | Có thể | Mọi đường xóa phải cập nhật trường; poll vẫn có các rủi ro timestamp |
| Bảng tombstone/audit | Có thể | Xóa phải ghi sự kiện xóa bền vững, xử lý cùng giao dịch phù hợp |
| CDC theo transaction log | Có thể | Connector phải phát sự kiện DELETE và giữ đủ log/recovery |
| Full snapshot comparison | Có thể phát hiện thiếu hàng so với snapshot trước | Tốn tài nguyên, cần hai snapshot nhất quán và chính sách xử lý sự vắng mặt |

**Không phải mọi việc thiếu hàng ở kết quả truy vấn đều có nghĩa DELETE.** Hàng có thể bị lọc khỏi phạm vi, không đọc được do lỗi, thay đổi quyền truy cập hoặc nguồn chưa hoàn tất. Phải phân biệt **xóa đã xác nhận** với **không quan sát thấy**.

Trong một sink hỗ trợ trạng thái hiện tại, sự kiện DELETE có thể dẫn đến xóa hàng hoặc ghi tombstone theo key/version; trong một báo cáo đã tổng hợp, có thể cần trừ đóng góp cũ hoặc tính lại nhóm liên quan.

## 7. Giới hạn thứ năm: cập nhật dữ liệu không sửa `updated_at`

Mọi thay đổi cần phát hiện đều phải cập nhật `updated_at` một cách **bắt buộc và nhất quán**. Trong thực tế, điều này dễ bị phá vỡ:

- Một câu `UPDATE` trực tiếp từ script quản trị chỉ sửa `status` hoặc `amount`.
- Bulk import, backfill, ETL hoặc migration cố ý giữ timestamp cũ.
- Một service quên cập nhật `updated_at` trong vài phiên bản ứng dụng.
- ORM tự sửa timestamp trong đường đi này nhưng **SQL thô** ở đường đi khác không đi qua ORM.
- Trigger không được thiết lập cho mọi bảng/sự kiện, hoặc bị thay đổi khi nâng schema.
- Một bảng child thay đổi nhưng bản ghi cha không được cập nhật timestamp.
- Dữ liệu tính toán/derived state thay đổi vì **bảng tham chiếu** thay đổi, dù hàng chính không đổi.

Ví dụ `order_lines` thay đổi `quantity`, nhưng `orders.updated_at` không được cập nhật. Nếu polling chỉ bảng `orders`, pipeline tổng hợp doanh thu theo dòng có thể không phát hiện thay đổi child.

Tương tự, khi bảng `product_prices` thay đổi, một bảng đơn hàng đã join với giá mới có thể cần **tính lại kết quả làm giàu**. Không có thay đổi nào ở `orders.updated_at`, nên polling đơn hàng một mình không đủ để biết kết quả join bị ảnh hưởng.

**Phụ thuộc dữ liệu** là phần của hợp đồng incremental: phải chỉ rõ *thay đổi ở bảng/stream nào có thể làm thay đổi output nào*. Chỉ theo dõi thời gian của một bảng đầu vào là không đủ cho pipeline đa nguồn có join, lookup hoặc aggregation.

## 8. Giới hạn thứ sáu: chỉ thấy trạng thái cuối, không thấy mọi phiên bản

Polling bản ghi hiện tại có thể bỏ qua các trạng thái trung gian ngay cả khi mọi lần UPDATE đều sửa `updated_at`. Giả sử:

~~~text
08:00  account.balance = 100
08:01  account.balance = 70
08:02  account.balance = 90
08:05  Job đọc account.balance = 90
~~~

Nếu mục tiêu là dựng bản sao trạng thái tài khoản hiện tại, kết quả 90 có thể đủ. Nếu mục tiêu là **phát sinh sự kiện thay đổi số dư**, kiểm toán, thống kê số lần thay đổi hoặc cập nhật ledger, việc nhìn thấy 90 không tái tạo được hai phép biến động trung gian.

Tương tự, nếu một bản ghi đổi từ `status=ACTIVE` sang `SUSPENDED` rồi trở lại `ACTIVE` giữa hai lần polling, phép so sánh snapshot có thể không phát hiện **bất kỳ khác biệt nội dung** nào.

Một timestamp thể hiện “lần cập nhật cuối” không chứng minh có **bao nhiêu lần cập nhật**; cần nhật ký sự kiện, lịch sử phiên bản hoặc change log nếu mọi thay đổi đều quan trọng.

## 9. Giới hạn thứ bảy: đọc từ replica, snapshot và phân trang khi dữ liệu đang đổi

Một job có thể đọc từ replica vì muốn giảm tải nguồn chính. Replica có thể áp dụng transaction chậm hơn writer:

~~~text
10:00:01  Writer đã commit event E1
10:00:02  Job đọc replica; E1 chưa được replay tới replica
10:00:03  Job tăng checkpoint dựa trên mốc của writer
10:00:10  Replica mới nhìn thấy E1 với updated_at=10:00:01
~~~

Nếu checkpoint đã vượt timestamp E1, job có thể bỏ E1. Bảo đảm đọc liên tục từ replica cần xem xét **replication lag, vị trí replay, snapshot nhất quán** và cách xác định mốc an toàn; không lấy mốc trên writer để suy rằng replica chắc chắn đã đọc đủ.

Ngay cả khi dùng primary, phân trang bằng nhiều câu SELECT ở các snapshot khác nhau cũng có thể thấy các hàng **thay đổi vị trí** giữa hai trang. `OFFSET/LIMIT` đặc biệt dễ bị ảnh hưởng bởi insert/delete giữa trang. Keyset pagination giải quyết được một số vấn đề vị trí, nhưng vẫn cần snapshot/cutoff và xử lý trường hợp update làm thay đổi khóa sắp xếp.

### Snapshot có thể giải quyết gì?

Một snapshot/transaction đọc nhất quán có thể bảo đảm các trang trong **một lần scan** thấy cùng phiên bản dữ liệu, tùy cơ chế isolation và DB. Điều này giúp:

- Không bỏ sót hàng **đã hiện diện trong snapshot** chỉ vì vị trí bị đổi giữa các trang.
- Có thể cố định tập dữ liệu để áp dụng composite cursor.
- Kết quả đối soát theo một mốc đọc được tái lập tốt hơn.

Nhưng một snapshot **không tự ghi nhận các transaction commit sau snapshot** có timestamp thấp hơn checkpoint. Muốn không mất thay đổi ở giữa snapshot và lượt sau, cần cơ chế **handoff** đáng tin giữa snapshot và change log, hoặc một ràng buộc nguồn bổ sung.

## 10. Các chiến lược giảm rủi ro khi vẫn polling theo `updated_at`

Trong hệ thống không có CDC, đôi khi polling là giải pháp thực dụng. Khi đó cần định nghĩa rõ **phạm vi bảo đảm**, không gắn nhãn “exactly-once mọi thay đổi” cho một timestamp scan.

| Chiến lược | Giảm được rủi ro nào | Không giải quyết hoàn toàn |
|---|---|---|
| Dùng `(updated_at,id)` làm composite cursor | Các hàng cùng timestamp trong một snapshot | Late commit có timestamp cũ, DELETE, trạng thái trung gian |
| Dùng `>=` tại mốc và upsert theo ID | Bỏ sót do bằng timestamp | Timestamp đi lùi xa hơn mốc, hard delete |
| Quét chồng lấn một khoảng (*lookback*) | Các thay đổi đến muộn trong **giới hạn** chồng lấn | Giao dịch có độ trễ lớn hơn lookback |
| Giữ upper bound cố định và keyset pagination | Scan từng đợt rõ phạm vi; dễ retry | Commit sau snapshot với timestamp trước upper bound |
| Dùng server-side timestamp/trigger đáng tin | Giảm clock skew và quên cập nhật | Thứ tự commit, hard delete, chỉ thấy latest state |
| Index `(updated_at,id)` | Tăng hiệu quả truy vấn/pagination | Không thêm bảo đảm correctness |
| Lưu version/tombstone do nguồn tạo | Phát hiện xóa/cập nhật tốt hơn | Cần đảm bảo version/tombstone được ghi đúng và đọc đủ |
| Quét toàn bộ định kỳ để đối soát | Phát hiện drift đang tồn tại | Không khôi phục được mọi event lịch sử |
| CDC/log position | Quan sát insert/update/delete theo log | Phụ thuộc độ tin cậy connector, retention và transaction/sink |

### Cửa sổ nhìn lại (*overlap/lookback*)

Giả sử job cứ 5 phút chạy một lần và chọn nhìn lại 15 phút:

~~~text
Lần chạy trước: mốc upper = 10:00
Lần chạy mới:
    lower = 10:00 - 15 phút = 09:45
    upper = 10:05
Đọc [09:45, 10:05)
~~~

Một bản ghi commit muộn lúc 10:02 nhưng có `updated_at=09:58` sẽ được nhìn thấy nếu nguồn đã công bố hàng trước lúc job quét và job quét đúng khoảng. Mặt khác, các bản ghi từ 09:45 đến 10:00 sẽ bị đọc lại; downstream phải có **khóa và version/upsert idempotent**.

Điều kiện để lookback giúp ích:

1. Có một **giới hạn thực tế đáng tin** cho độ trễ, clock skew và thời gian transaction.
2. Khoảng lookback ít nhất bao trùm các trường hợp nằm trong phạm vi bảo đảm.
3. Job quét đủ dữ liệu trong khoảng, phân trang an toàn và không lưu checkpoint trước commit.
4. Xử lý phát lại bằng khóa/version bền vững, không cộng thêm như sự kiện mới.
5. Có metric/đối soát khi độ trễ vượt ngưỡng.

**Lookback không phải chứng minh không mất dữ liệu.** Một transaction giữ mở hai giờ vẫn có thể commit với `updated_at` cũ hơn mọi khoảng lookback 15 phút.

## 11. SQL: mẫu quét tăng dần với upper bound và keyset

Một thiết kế polling dễ kiểm soát hơn việc quét vô hạn là xác định **khoảng quét** và phân trang trong khoảng đó.

Giả sử `orders(order_id,updated_at,amount,status)`, khóa `order_id` duy nhất, giá trị `updated_at` không null, và có một snapshot đọc ổn định cho toàn lượt quét. Truy vấn mẫu:

~~~sql
SELECT order_id, updated_at, amount, status
FROM orders
WHERE updated_at >= :lower_bound
  AND updated_at <  :upper_bound
  AND (
      :cursor_time IS NULL
      OR updated_at > :cursor_time
      OR (
          updated_at = :cursor_time
          AND order_id > :cursor_id
      )
  )
ORDER BY updated_at ASC, order_id ASC
LIMIT :page_size;
~~~

**Cách dùng:**

1. Chọn `lower_bound` gồm overlap nếu có; chọn `upper_bound` cố định cho lần quét.
2. Đặt `cursor_time = NULL` cho trang đầu; các trang sau dùng cặp `(updated_at,order_id)` của hàng cuối trang trước.
3. Giữ **cùng snapshot** nếu cơ sở dữ liệu và thiết kế job cho phép; hoặc công bố rõ giới hạn khi mỗi trang đọc một snapshot khác.
4. Ghi dữ liệu nhận được vào sink với khóa idempotent hoặc cơ chế transaction thích hợp.
5. Lưu checkpoint hoàn tất **chỉ sau khi kết quả thuộc phạm vi đã commit an toàn**.
6. Nếu job thất bại, quét lại từ mốc trước hoặc một cursor đã checkpoint với chiến lược retry không làm trùng.

Đây là **SQL minh họa dùng named parameters**; cú pháp placeholder, kiểu timestamp, transaction isolation và chiến lược giữ snapshot phụ thuộc hệ quản trị. Truy vấn được thiết kế cho các hàng **hiện diện tại snapshot**; nó không ghi nhận hard delete hay mọi trạng thái trung gian.

### Vì sao `ORDER BY updated_at` đơn lẻ chưa đủ?

Khi nhiều bản ghi có cùng timestamp, thứ tự của chúng có thể thay đổi nếu DB không có khóa phụ phân xử. Sau `LIMIT`, một bản ghi chưa đọc có thể nằm **trước** những bản đã được chọn ở trang tiếp theo. Cặp `(updated_at,order_id)` tạo thứ tự ổn định nếu `order_id` duy nhất và không thay đổi trong snapshot.

### Chọn upper bound như thế nào?

`upper_bound` nên thuộc một quy trình checkpoint/snapshot được định nghĩa: cùng snapshot dữ liệu, cutoff nguồn đáng tin hoặc khoảng thời gian quét có overlap. Đừng khẳng định chỉ vì lấy `CURRENT_TIMESTAMP` từ DB là đã có bảo đảm về **thứ tự commit**.

Nếu dùng timestamp gán trước commit, mốc upper cần có điều kiện bổ sung để bảo đảm không tồn tại transaction chưa commit với timestamp thấp hơn mốc, nếu muốn cam kết không mất bất kỳ thay đổi nào. Nhiều ứng dụng không thể chứng minh điều kiện đó, nên cần chọn CDC hoặc đối soát toàn bộ theo định kỳ.

## 12. Java 17: vì sao chỉ lưu timestamp cuối có thể mất dữ liệu?

Ví dụ dưới đây có thể chạy độc lập trong file `TimestampCursorDemo.java`. Tập dữ liệu được cố định để minh họa **vấn đề các hàng trùng timestamp khi phân trang**; ví dụ **không** tuyên bố giải quyết được transaction commit muộn.

~~~java
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class TimestampCursorDemo {

    record Row(String id, Instant updatedAt, long amountCents) {
        Row {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(updatedAt, "updatedAt");
        }
    }

    record Cursor(Instant time, String id) {
        Cursor {
            Objects.requireNonNull(time, "time");
            Objects.requireNonNull(id, "id");
        }
    }

    static final Comparator<Row> ORDER = Comparator
            .comparing(Row::updatedAt)
            .thenComparing(Row::id);

    static boolean afterCursor(Row row, Cursor cursor) {
        if (cursor == null) {
            return true;
        }
        int cmp = row.updatedAt().compareTo(cursor.time());
        return cmp > 0 || (cmp == 0 && row.id().compareTo(cursor.id()) > 0);
    }

    // snapshot cố định; các hàng không biến đổi trong khi quét.
    static List<Row> page(
            List<Row> snapshot, Cursor cursor, int pageSize) {
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        return snapshot.stream()
                .filter(row -> afterCursor(row, cursor))
                .sorted(ORDER)
                .limit(pageSize)
                .toList();
    }

    public static void main(String[] args) {
        Instant t0 = Instant.parse("2026-11-29T03:00:00Z");
        Instant t1 = Instant.parse("2026-11-29T03:00:01Z");

        List<Row> snapshot = List.of(
                new Row("O-101", t0, 100),
                new Row("O-102", t0, 200),
                new Row("O-103", t0, 300),
                new Row("O-104", t1, 400));

        // Cách sai: trang 1 có 2 hàng, rồi lọc > timestamp cuối.
        List<Row> firstPage = page(snapshot, null, 2);
        Instant lastTimeOnly = firstPage.get(firstPage.size() - 1)
                .updatedAt();

        List<Row> naiveRemainder = snapshot.stream()
                .filter(r -> r.updatedAt().isAfter(lastTimeOnly))
                .sorted(ORDER)
                .toList();

        System.out.println("First page: "
                + firstPage.stream().map(Row::id).toList());
        System.out.println("Naive remainder: "
                + naiveRemainder.stream().map(Row::id).toList());

        // Cách đúng TRONG SNAPSHOT CỐ ĐỊNH: cursor (timestamp, id).
        Cursor cursor = null;
        while (true) {
            List<Row> currentPage = page(snapshot, cursor, 2);
            if (currentPage.isEmpty()) {
                break;
            }
            System.out.println("Cursor page: "
                    + currentPage.stream().map(Row::id).toList());
            Row last = currentPage.get(currentPage.size() - 1);
            cursor = new Cursor(last.updatedAt(), last.id());
        }
    }
}
~~~

Kết quả dự kiến:

~~~text
First page: [O-101, O-102]
Naive remainder: [O-104]
Cursor page: [O-101, O-102]
Cursor page: [O-103, O-104]
~~~

O-103 **bị thiếu** trong `naiveRemainder` vì timestamp bằng hàng cuối của trang trước. Composite cursor cho phép đọc O-103 **trong snapshot cố định**.

### Bài toán nào chưa được giải quyết bởi ví dụ?

Giả sử sau khi vòng lặp hoàn tất, một hàng `O-050` mới được commit với `updated_at=t0`. Khi cursor đang ở `(t1,O-104)`, điều kiện sau cursor vẫn **không chọn O-050**. Không có cách nào suy ra bản ghi đó từ cursor đã tiến qua, nếu nguồn không cung cấp lịch sử/commit order hoặc không có một cơ chế đọc lại/đối soát thích hợp.

Điều này chứng minh một điểm then chốt: **sắp xếp tốt không thể bù cho thiếu thông tin thay đổi ở nguồn**.

## 13. Java 17: mô hình áp dụng sự kiện thay đổi có version và DELETE

Đối với downstream **trạng thái hiện tại**, một sink idempotent có thể dùng khóa thực thể và version đáng tin cậy. Ví dụ sau giả định đã có một **nguồn sự kiện thay đổi** chứa `UPSERT`, `DELETE` và version **tăng nghiêm ngặt theo từng entity**. Đây là điều kiện đầu vào được **nguồn đảm bảo**, không thể tự suy ra từ một `updated_at` thiếu tin cậy.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class VersionedChangeApplier {

    enum Operation { UPSERT, DELETE }

    record Change(
            String entityId,
            long version,
            Operation operation,
            BigDecimal amount) {
        Change {
            Objects.requireNonNull(entityId, "entityId");
            Objects.requireNonNull(operation, "operation");
            if (entityId.isBlank() || version < 0) {
                throw new IllegalArgumentException("Invalid key/version");
            }
            if (operation == Operation.UPSERT && amount == null) {
                throw new IllegalArgumentException(
                        "UPSERT requires amount");
            }
        }
    }

    // Tombstone vẫn giữ version để chặn bản cũ phát lại.
    record State(long version, boolean deleted, BigDecimal amount) {}

    static void apply(Map<String, State> current, Change incoming) {
        State proposed = new State(
                incoming.version(),
                incoming.operation() == Operation.DELETE,
                incoming.operation() == Operation.DELETE
                        ? null : incoming.amount());

        current.compute(incoming.entityId(), (key, previous) -> {
            if (previous == null) {
                return proposed;
            }
            if (proposed.version() < previous.version()) {
                return previous;  // Sự kiện cũ tới trễ.
            }
            if (proposed.version() == previous.version()) {
                if (!proposed.equals(previous)) {
                    throw new IllegalStateException(
                            "Conflicting payload for same version: " + key);
                }
                return previous;  // Replay giống hệt -> no-op.
            }
            return proposed;      // Phiên bản cao hơn.
        });
    }

    public static void main(String[] args) {
        List<Change> changes = List.of(
                new Change("O-101", 1, Operation.UPSERT,
                        new BigDecimal("100")),
                new Change("O-101", 2, Operation.UPSERT,
                        new BigDecimal("150")),
                new Change("O-101", 3, Operation.DELETE, null),
                new Change("O-101", 2, Operation.UPSERT,
                        new BigDecimal("150"))  // Replay cũ.
        );

        Map<String, State> current = new HashMap<>();
        changes.forEach(change -> apply(current, change));
        System.out.println(current.get("O-101"));
        // State[version=3, deleted=true, amount=null]
    }
}
~~~

Ví dụ minh họa **quy tắc lựa chọn version**, không phải một hệ thống transactional state store hoàn chỉnh:

- `HashMap` và `Map.compute` trong ví dụ được gọi **tuần tự**. Với nhiều worker, cần đảm bảo trạng thái/transaction tại sink, không chia sẻ `HashMap` giữa máy rồi coi đã atomic.
- Nếu event version 3 là **delta** phụ thuộc version 2, không được bỏ qua các version trung gian như cách chọn latest snapshot. Ví dụ chỉ phù hợp với **UPSERT mang trạng thái đầy đủ**.
- Khi DELETE, sink có thể xóa hàng hiển thị nhưng vẫn cần giữ **tombstone/version** ở lớp theo dõi để ngăn event version 2 đến muộn làm sống lại hàng.
- Nếu nguồn phát phiên bản khác nhau nhưng không bảo đảm thứ tự/độ duy nhất, cần xử lý conflict bằng audit hoặc một thứ tự log đáng tin.
- Muốn aggregate chính xác qua cập nhật/xóa, phải **thu hồi đóng góp cũ** (`old amount`) hoặc tính lại phần ảnh hưởng; `Map` chỉ lưu latest state chưa tự sửa bảng doanh thu cộng dồn.
- Checkpoint nguồn, cập nhật trạng thái và commit sink phải phối hợp; chỉ có logic trong `apply` chưa bảo đảm exactly-once.

## 14. CDC và log position: khi nào cần giải pháp mạnh hơn timestamp?

**Change Data Capture (CDC)** đọc luồng thay đổi từ cơ chế nguồn, thường là transaction log hoặc cơ sở hạ tầng change stream. Tùy sản phẩm/connector, CDC có thể cung cấp:

- Sự kiện `INSERT`, `UPDATE`, `DELETE`, kèm khóa và thông tin trước/sau theo cấu hình.
- Vị trí log hoặc sequence để tiếp tục đọc.
- Thông tin transaction và ranh giới commit.
- Cơ chế khôi phục cursor sau restart.
- Khả năng đồng bộ **snapshot ban đầu + luồng thay đổi tiếp diễn**.

Ví dụ khái niệm:

~~~text
Initial snapshot (đến mốc LSN X)
                 |
                 v
CDC từ vị trí phù hợp với snapshot
                 |
                 v
INSERT / UPDATE / DELETE
                 |
                 v
Validate → dedup/version → transform/join/aggregate
                 |
                 v
Sink idempotent/transactional + checkpoint log position
~~~

**Vị trí log** khác `updated_at`: nó biểu diễn một vị trí trong luồng thay đổi do hệ nguồn xác định, thay vì một thuộc tính của hàng hiện tại. Nhưng không được suy diễn rằng mọi hệ CDC đều có **một sequence toàn cục**: nhiều hệ chỉ có thứ tự trong từng partition, shard, table hoặc stream. Phải hiểu ngữ nghĩa cụ thể của connector, retention và transaction log.

### Snapshot + CDC phải có điểm giao nhận nhất quán

Nếu snapshot lấy toàn bộ bảng rồi CDC bắt đầu **quá muộn**, có thể bỏ thay đổi xảy ra giữa hai bước. Nếu CDC bắt đầu **quá sớm**, có thể xử lý cùng trạng thái hai lần. Thiết kế đúng phải có **cơ chế handoff** giữa snapshot và log (mốc log, watermark hoặc protocol cụ thể), và sink hỗ trợ dedup/upsert để xử lý replay.

Lưu ý thêm:

- Log có thể bị retention/compaction nếu consumer offline quá lâu; cần phát hiện cursor hết hạn và có quy trình resnapshot/khôi phục.
- CDC có thể thiếu thông tin `before` ở một số cấu hình, ảnh hưởng đến việc retract aggregate.
- Các giao dịch lớn có thể tạo burst sự kiện, cần backpressure và checkpoint hợp lý.
- Thay đổi schema, chuyển loại dữ liệu hoặc đổi khóa cần quy tắc migration.
- CDC **không tự bảo đảm** output đúng nếu downstream join sai, quên event ID, xử lý trùng hoặc commit sai.

### Khi nào timestamp polling vẫn có thể chấp nhận?

Polling có thể là lựa chọn hợp lý nếu **đã xác nhận bằng hợp đồng** rằng:

1. Chỉ cần **latest state**, không cần mọi event trung gian.
2. Mọi sửa đổi quan trọng cập nhật timestamp đúng và thống nhất.
3. Không có hard delete cần phát hiện, hoặc xóa được biểu diễn bằng soft delete/tombstone.
4. Độ trễ commit và clock skew có giới hạn thực tế phù hợp lookback; có đối soát khi vượt giới hạn.
5. Có khóa bản ghi, version/revision và cơ chế sink idempotent để xử lý quét chồng lấn.
6. Có quy trình kiểm chứng định kỳ bằng full snapshot hoặc nguồn audit.
7. Mức sai lệch còn lại (nếu có) được **chấp nhận và công bố**, không coi là bảo đảm tuyệt đối.

Nếu báo cáo tài chính hoặc downstream yêu cầu không mất bất kỳ thay đổi nào, một thiết kế không chứng minh được các điều kiện trên là chưa đủ để cam kết độ tin cậy đó.

## 15. Outbox, trigger, audit table và phiên bản tăng đơn điệu

Khi không thể sử dụng transaction log CDC, có thể cân nhắc:

| Giải pháp | Ý tưởng | Điều kiện để tin cậy |
|---|---|---|
| **Transactional outbox** | Cùng giao dịch nghiệp vụ ghi dữ liệu chính và một event/outbox row | Relay đọc/đẩy event với retry, dedup và trạng thái commit an toàn |
| **Audit/change table** | Trigger/ứng dụng ghi dòng INSERT/UPDATE/DELETE vào bảng lịch sử | Mọi đường ghi đều tạo log và không bị dọn trước khi consumer đọc |
| **Nguồn có change sequence** | Mỗi thay đổi được đánh dấu bằng sequence theo phạm vi được định nghĩa | Sequence bám thứ tự công bố/commit phù hợp; không chỉ là số được cấp trước commit |
| **Soft delete + version** | Giữ bản ghi với `deleted=true` và revision cao hơn | Mọi đường xóa tuân thủ; bản ghi không bị hard delete ngoài quy trình |
| **Snapshot comparison** | Đối chiếu khóa/hash giữa hai snapshot nhất quán | Dữ liệu vừa phải, kiểm soát chi phí, không cần toàn bộ lịch sử |

**Quan trọng với sequence:** số ID tăng tự động được **cấp phát trước commit** có thể chịu cùng vấn đề như timestamp: giao dịch A lấy số 100 nhưng commit sau giao dịch B lấy số 101. Job đã checkpoint tới 101 có thể bỏ 100. Vì vậy “dùng sequence thay timestamp” chỉ thực sự mạnh hơn khi có một **giao ước thứ tự commit/đọc** tương ứng.

Một transactional outbox còn có thể phát lặp do relay bị crash; consumer phải dedup theo event ID. Ghi outbox cùng transaction giải quyết bài toán **dual-write** ở producer, chứ không tự giải quyết checkpoint và sink ở consumer.

## 16. Incremental cho tổng hợp: cập nhật một hàng không chỉ là cộng thêm

Giả sử dashboard lưu doanh thu hiện tại theo vùng. Bảng nguồn có:

~~~text
O-101: region=VN, amount=100, version=1
~~~

Lần sau cùng đơn được cập nhật:

~~~text
O-101: region=VN, amount=150, version=2
~~~

Nếu job incremental đọc trạng thái mới rồi chạy:

~~~text
sumVN = sumVN + 150
~~~

sẽ cho **250** trong khi trạng thái hiện tại của đơn chỉ đóng góp **150**. Muốn cập nhật aggregate đúng cần:

- Biết đóng góp **trước** (100) để thực hiện delta `-100+150`; hoặc
- Duy trì bản sao latest state theo `orderId` và tính lại tổng liên quan; hoặc
- Dùng mô hình event có ngữ nghĩa cộng dồn thực sự được định nghĩa rõ, không đánh đồng snapshot với delta.

Nếu đơn chuyển vùng từ VN sang SG, phải trừ 100 ở VN và cộng 150 ở SG; nếu đơn bị xóa, phải rút đóng góp ra khỏi nhóm tương ứng. Trường `updated_at` của hàng mới **không tự chứa “giá trị trước”**, càng không chứa sự kiện hard delete.

### Phép join và làm giàu

Nếu cùng hàng `O-101` được join với bảng `customers` theo trạng thái khách hàng, một cập nhật ở `customers` có thể làm output cần đổi dù `orders.updated_at` không đổi. Chỉ poll orders sẽ bỏ qua cập nhật cần thiết. Cần thiết kế **đồ thị phụ thuộc**:

~~~text
orders (thay đổi) -----------\
                              +--> join --> groupBy --> aggregate
customers (thay đổi) --------/
~~~

Khi một phía thay đổi, pipeline phải xác định những khóa join và những nhóm nào cần cập nhật hoặc tính lại. Bản đồ phụ thuộc và chiến lược retraction là nội dung thiết yếu của incremental aggregation.

## 17. Batch: checkpoint an toàn và đối soát theo từng đợt

Với batch chạy mỗi 10 phút, quy trình đề xuất khi vẫn dùng timestamp polling:

1. **Đọc checkpoint đã commit** của lần trước, không dùng đơn thuần “thời gian hiện tại của job”.
2. Chọn **khoảng quét** gồm lookback theo chính sách và upper bound cố định.
3. Ghi metadata của lần chạy: `runId`, lower/upper bound, source/snapshot version, schema/policy version.
4. Đọc theo `(updated_at,id)` bằng pagination có kiểm soát, validate các trường khóa/timestamp.
5. Dedupe/upsert với version đáng tin, hoặc lưu và kiểm tra hash/payload để phát hiện xung đột.
6. Biến đổi, join và cập nhật sink; nếu aggregate bị thay đổi, dùng correction/retraction thay vì cộng lại snapshot.
7. Chỉ khi sink commit thành công mới **checkpoint tiến độ quét**; thất bại phải retry có thể lặp dữ liệu mà không nhân kết quả.
8. Đối soát với full snapshot/audit định kỳ và theo dõi dữ liệu phát hiện ngoài lookback.

Không có một trường `updated_at` nào thay thế được **thông tin job đã xử lý những trang nào và đã ghi an toàn đến đâu**.

### Một tình huống sai lệch sau retry

~~~text
10:00  Job đọc 100 đơn -> ghi vào sink thành công
10:01  Worker crash trước khi lưu checkpoint
10:02  Restart từ checkpoint cũ -> đọc lại 100 đơn
~~~

Đây là hành vi có thể xảy ra trong mô hình **at-least-once**. Nếu sink dùng `INSERT` có khóa duy nhất và upsert theo version thì có thể không nhân bản trạng thái cuối. Nếu sink dùng `total = total + amount` mỗi lần đọc, số tổng sẽ tăng sai. Vì vậy **việc chấp nhận reread không giống việc chấp nhận double count**.

## 18. Streaming và phân tán: event time, partition offset và checkpoint

Trong hệ thống streaming, cần phân biệt hai lớp thời gian:

- **Event time**: khi sự kiện nghiệp vụ xảy ra; dùng window, temporal join và logic báo cáo.
- **Update time**: khi bản ghi nguồn bị sửa theo đồng hồ/metadata nguồn.
- **Commit/log position**: một vị trí trong luồng thay đổi, dùng để tiếp tục đọc và kiểm soát tiến độ.
- **Processing time**: khi consumer thực sự xử lý; dùng quan sát latency và một số TTL theo processing time.

Dùng `updated_at` làm cursor có thể bỏ sự kiện đến muộn. Dùng **log offset** để đọc cho đủ không có nghĩa nên dùng offset làm event time; bản ghi đến từ log vẫn cần giữ timestamp nghiệp vụ gốc để gán đúng cửa sổ.

### Watermark không chữa được lỗi đọc nguồn

Watermark phản ánh tiến độ event time mà engine tin là đã đạt được, thường kèm chính sách out-of-order/lateness. Nó giúp quyết định khi nào công bố hoặc dọn state cửa sổ. Nếu một bản ghi không bao giờ được poll do `updated_at` thấp hơn cursor, watermark **không thể tự tái tạo** bản ghi đã mất.

### Position theo partition

Trong các log phân tán, offset có thể chỉ có ý nghĩa **trong từng partition**. Không nên coi offset 500 của partition A xảy ra trước hay sau offset 500 của partition B theo một thứ tự toàn cục. Checkpoint thường cần giữ vị trí của **từng partition**, cộng metadata về epoch/ownership/rebalance khi framework yêu cầu.

Các mối nguy:

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Một partition/replica đọc chậm | Dữ liệu đã commit chưa được quan sát | Theo dõi lag, đừng chốt cutoff toàn cục quá sớm |
| Worker rebalance | Cursor/state nằm ở worker cũ | Restore checkpoint, ownership/fencing |
| Duplicate từ replay | Một event được gửi nhiều lần | Event ID bền vững, sink idempotent |
| Out-of-order theo event time | Event đến sau thuộc cửa sổ cũ | Watermark, allowed lateness và retraction |
| Update/delete sau khi window đã final | Aggregate cũ cần sửa | Chọn correction/backfill hoặc output version |
| State TTL quá ngắn | Mất thông tin version/old contribution | Tính retention theo SLO và horizon replay |
| Backpressure | Consumer không theo kịp nguồn, log hết retention | Giám sát backlog và log retention |
| Không thống nhất timezone/schema | Worker giải mã cursor khác nhau | Protocol, schema/policy version thống nhất |

**Đúng thứ tự đọc** và **đúng ngữ nghĩa xử lý** là hai điều kiện độc lập. Một log có thứ tự ổn định vẫn có thể cho số liệu sai nếu consumer tính tổng bản UPSERT như delta.

## 19. Định nghĩa mức bảo đảm một cách kiểm chứng được

Một tài liệu thiết kế incremental không nên chỉ ghi “đọc các record mới”. Cần nêu:

| Nội dung hợp đồng | Ví dụ câu trả lời cần có |
|---|---|
| Đơn vị thay đổi | Hàng hiện tại, phiên bản thực thể hay sự kiện thay đổi? |
| Nguồn chân lý | Bảng OLTP primary, replica, outbox hay CDC log? |
| Cách nhận diện | `(source,eventId)`, `(entityId,revision)` hoặc log position |
| Chèn/sửa/xóa | Có nhận cả INSERT/UPDATE/DELETE không? |
| Thứ tự | Theo transaction commit, theo partition offset hay timestamp? |
| Trễ tối đa | Bao lâu có thể commit/deliver trễ, có bảo đảm không? |
| Phạm vi replay | Giữ history/tombstone/CDC log trong bao lâu? |
| Thời điểm checkpoint | Sau sink commit và state update nào? |
| Chính sách phát lại | Upsert, dedup, detect conflict, retraction, transaction |
| Độ đầy đủ được cam kết | Latest state gần đúng, latest state đối soát, hay toàn bộ change history? |
| Phương án khi mất cursor | Resnapshot, full reconciliation, backfill thế nào? |
| Chỉ số kiểm chứng | Record count, checksum, lag, mismatch, stale age, retry |

Ví dụ hai phát biểu khác nhau:

- “Job đọc những hàng có `updated_at` trong 15 phút gần nhất, ghi theo `orderId` và đối soát toàn bộ hàng ngày; có thể cập nhật chậm hơn 15 phút bị lỡ cho tới lần đối soát.” Đây là **một hợp đồng giới hạn nhưng trung thực**.
- “Job bảo đảm phát hiện 100% mọi INSERT/UPDATE/DELETE chỉ nhờ `WHERE updated_at > watermark`.” Đây **không phải bảo đảm có thể chứng minh** đối với bảng OLTP tổng quát.

## 20. Quan sát lỗi: đo cả độ trễ và tính đầy đủ

Metrics nên tách rõ **tiến độ quét** khỏi **tính đúng của dữ liệu**:

| Metric | Ý nghĩa |
|---|---|
| `incremental_rows_scanned_total` | Số hàng được truy vấn theo các khoảng |
| `incremental_rows_emitted_total` | Số bản ghi được chuyển downstream |
| `incremental_duplicates_total` | Số lần đọc lại cùng khóa/version |
| `incremental_conflicts_total` | Cùng key/version nhưng payload mâu thuẫn |
| `incremental_missing_timestamp_total` | Hàng có `updated_at` thiếu hoặc sai kiểu |
| `incremental_cursor_age_seconds` | Thời gian từ cursor đến hiện tại; **không** chứng minh completeness |
| `incremental_snapshot_lag_seconds` | Độ trễ hoặc mốc nguồn/replica được quan sát |
| `incremental_lookback_seconds` | Độ dài khoảng chồng lấn cấu hình |
| `incremental_late_commit_detected_total` | Các trường hợp commit muộn phát hiện qua đối soát/log |
| `incremental_reconciliation_mismatch_total` | Số khác biệt với nguồn/snapshot đối soát |
| `incremental_reconciliation_last_success_timestamp` | Mốc đối soát toàn bộ gần nhất |
| `incremental_delete_events_total` | Sự kiện xóa được xử lý từ log/tombstone |
| `incremental_checkpoint_failure_total` | Lỗi lưu tiến độ |
| `incremental_sink_commit_failure_total` | Lỗi ghi kết quả |
| `incremental_backlog_records` | Độ dài backlog log/queue cần xử lý |

Không nên gắn từng `orderId` hoặc `eventId` thành nhãn metric; dùng log/trace/audit có kiểm soát để truy cứu những trường hợp cụ thể. Một job báo **lag=0** vẫn có thể bỏ sót hàng nếu cursor vượt quá timestamp của transaction commit muộn. Vì vậy cần đối soát **nội dung** chứ không chỉ giám sát cursor.

### Ví dụ chiến lược đối soát

Với latest-state pipeline, có thể định kỳ so sánh:

1. Số khóa đang hoạt động theo source/sink, có lọc cùng điều kiện.
2. Hash hoặc tổng kiểm tra theo partition/key range, tính trên các snapshot nhất quán.
3. Tập ID khác biệt giữa source và sink.
4. Số lần thiếu bản ghi do hard delete hoặc thay đổi bảng liên quan.
5. Kết quả aggregate theo nhóm và kỳ, gồm cả số lượng bản ghi, không chỉ sum.

Nếu phát hiện lệch, quy trình **repair/backfill** phải có trạng thái và ID phiên bản để không tự gây trùng khi ghi lại.

## 21. Bộ kiểm thử các giới hạn của timestamp polling

| Tình huống | Cách mô phỏng | Kỳ vọng hệ thống |
|---|---|---|
| Hai hàng cùng timestamp | Hai ID tại 10:00, page size 1 | Composite cursor lấy đủ cả hai trong snapshot |
| Ba hàng cùng timestamp | Ba ID tại 10:00, page size 2 | Không mất ID thứ ba |
| Cập nhật mới commit với timestamp cũ | T1 timestamp 10:00 commit sau job đã vượt 10:02 | Test phải cho thấy timestamp-only có thể mất |
| App clock chạy trước | Timestamp tương lai xuất hiện sớm | Không nhảy cursor rồi bỏ dữ liệu đến sau |
| App clock đi lùi | Update sau có timestamp nhỏ | Có chiến lược đối soát hoặc nguồn khác |
| Độ chính xác giây | Nhiều UPDATE trong một giây | Không mất vì dấu `>` ở biên |
| Java UTC/DB timezone | Timestamp qua hai zone | Cùng instant, không lệch mốc |
| Bản ghi không cập nhật `updated_at` | Script sửa amount nhưng giữ time | Phát hiện bằng audit/full reconciliation |
| Hard delete | Xóa hàng nguồn | Poll không thấy; CDC/tombstone/full comparison xử lý |
| Cập nhật nhiều lần giữa poll | CREATED → PAID → REFUNDED | Latest-state chỉ thấy cuối; history cần log |
| Bảng child thay đổi | Sửa line item, parent timestamp không đổi | Output join/aggregate được cập nhật qua dependency |
| Replica lag | Writer đã commit, replica chưa replay | Không checkpoint vượt vị trí an toàn của nguồn đọc |
| OFFSET giữa insert/delete | Dữ liệu đổi khi phân trang | Keyset/snapshot tránh lặp/mất trong phạm vi cam kết |
| Overlap 15 phút | Bản commit muộn trong khoảng | Đọc lại và upsert không double count |
| Late commit hơn lookback | Bản commit muộn 2 giờ | Phải nhận diện giới hạn/mismatch |
| Sink ghi thành công, checkpoint lỗi | Restart đọc lại cùng hàng | Không nhân đôi latest state hoặc aggregate |
| Checkpoint tiến quá sớm | Sink chưa commit | Không mất thay đổi sau restart |
| UPSERT amount thay đổi | 100 → 150 | Tổng hiện tại là 150, không cộng thành 250 |
| DELETE sau UPSERT | Version 3 xóa | Downstream thu hồi hoặc tombstone đúng |
| Replay sự kiện cũ sau DELETE | Version 2 đến lại | Không phục hồi hàng đã xóa |
| Cùng revision, payload khác | Hai event version 3 khác nhau | Conflict, không ghi đè tùy tiện |
| Log retention hết | Consumer offline lâu | Cảnh báo, resnapshot/repair theo quy trình |
| Streaming late event | Event time cũ đến sau | Vẫn gán event-time window đúng khi policy cho phép |
| Đổi số partition | Rebalance/restore | Cursor/state mỗi partition được bảo tồn |

Kiểm thử nên dùng dữ liệu có **ID và version cố định**, chủ động gây lỗi tại thời điểm commit/checkpoint, rồi đối chiếu source và sink. Một bài kiểm thử chỉ khẳng định “job đọc được vài hàng mới” không chứng minh xử lý tăng dần là đầy đủ.

## 22. Những sai lầm thường gặp

1. **Dùng `WHERE updated_at > last_timestamp` rồi coi như không mất bản ghi.** Dễ mất các hàng hòa timestamp hoặc commit muộn.
2. **Chỉ lưu timestamp mà không có khóa phân xử.** Không thể keyset paginate đúng khi nhiều hàng cùng thời điểm.
3. **Tưởng composite cursor đã giải quyết mọi vấn đề.** Nó không phục hồi hàng commit muộn có vị trí cũ.
4. **Tưởng thời gian gán bởi DB luôn tăng theo thứ tự commit.** Không nhất thiết đúng.
5. **Tưởng `NOW()` là watermark an toàn cho mọi transaction đang chạy.** Không bảo đảm khi có commit sau với timestamp cũ.
6. **Quên hard delete.** Sink giữ dữ liệu đã bị xóa ở nguồn.
7. **Tưởng UPDATE hàng cha bao gồm mọi thay đổi bảng con.** Join hoặc tổng hợp có thể stale.
8. **Tưởng tăng lookback là exactly-once.** Chỉ giảm rủi ro trong một khoảng trễ hữu hạn, có thể reread.
9. **Không idempotent khi quét chồng lấn.** Một bản ghi được cộng nhiều lần vào aggregate.
10. **Dùng `updated_at` để dựng lịch sử event.** Không thu lại được trạng thái trung gian.
11. **Lấy replica lag=0 tại một thời điểm rồi coi snapshot là đầy đủ mãi.** Cần protocol tiến độ và consistency.
12. **Checkpoint trước khi ghi sink an toàn.** Crash có thể làm mất đầu ra.
13. **Trộn timestamp nghiệp vụ với offset/commit position.** Sai cả cửa sổ sự kiện lẫn tiến độ nguồn.
14. **Dùng sequence cấp trước commit như commit order.** Cũng có thể bỏ sót transaction chậm.
15. **Không kiểm chứng drift giữa source và sink.** Job có thể chạy xanh nhưng dữ liệu sai kéo dài.
16. **Không có phương án khi CDC cursor hết retention.** Restart thất bại hoặc resnapshot không nhất quán.
17. **Không quản lý bản xóa/version khi replay.** Trạng thái cũ có thể xuất hiện lại.
18. **Chỉ dựa vào số hàng đọc được để đánh giá completeness.** Không biết được những hàng chưa bao giờ đi qua predicate.

## 23. Checklist trước khi sử dụng `updated_at` làm cơ chế incremental

- [ ] Đã xác định cần **latest state** hay **mọi change event**; không đánh đồng hai mục tiêu.
- [ ] Mọi insert/update/delete cần phát hiện có một cách thể hiện trong nguồn.
- [ ] `updated_at` bắt buộc, không null, đúng timezone/precision và có quy tắc cập nhật được thực thi ở **mọi đường ghi**.
- [ ] Đã xem xét transaction commit muộn, đồng hồ lệch và timestamp có thể đi lùi; biết rõ giới hạn bảo đảm.
- [ ] Pagination dùng khóa thứ cấp duy nhất và ổn định, với snapshot/cutoff phù hợp.
- [ ] Nếu dùng lookback, có phạm vi độ trễ được chứng minh, số liệu đo và sink idempotent.
- [ ] Có cách phát hiện hard delete: CDC, tombstone, soft delete hoặc đối soát snapshot.
- [ ] Có chính sách thay đổi bảng tham chiếu/child và hiệu ứng đối với join/aggregate.
- [ ] Có version/change ID đáng tin, quy tắc xung đột và handling late/replay.
- [ ] Có upper bound, checkpoint và điều kiện commit rõ ràng; không lưu tiến độ trước khi sink an toàn.
- [ ] Có kế hoạch đối soát toàn bộ, sửa drift, backfill và phục hồi khi mất cursor/log.
- [ ] Với streaming, đã tách rõ event time, update time, processing time và log position; watermark không bị dùng sai để che mất dữ liệu chưa đọc.
- [ ] Với phân tán, có checkpoint theo partition, phục hồi state, retention/backpressure và xử lý rebalance.
- [ ] Đã kiểm thử tie timestamp, late commit, clock skew, DELETE, bulk update, retry, rollback, replica lag, và sai số tổng hợp.

**Ghi nhớ:** `updated_at` là **một thuộc tính của trạng thái bản ghi**, không phải bằng chứng đầy đủ về **tất cả những thay đổi đã commit**. Composite cursor, khoảng quét chồng lấn và upsert có thể làm polling hữu ích và đáng tin hơn trong phạm vi có giới hạn, nhưng không tự khôi phục được hard delete, sự kiện trung gian hoặc giao dịch commit muộn ngoài phạm vi. Trong **DATA_PROCESSING**, muốn xử lý tăng dần đúng phải chọn nguồn thay đổi và vị trí tiến độ phù hợp, định nghĩa khóa/version, lưu checkpoint an toàn, áp dụng retraction khi cập nhật tổng hợp và đối soát đầu ra — từ batch tới streaming và hệ phân tán.
