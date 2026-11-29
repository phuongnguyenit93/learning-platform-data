# Đọc thay đổi qua nhật ký hoặc cơ chế CDC

> **Chương:** Xử lý tăng dần  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Đọc những thay đổi của nguồn dữ liệu thay vì đọc lại toàn bộ bảng; xử lý đúng thao tác thêm, sửa, xóa; giữ tính nhất quán giữa snapshot, nhật ký, state, checkpoint và kết quả tổng hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đọc snapshot đầy đủ**, **truy vấn polling theo thời điểm** và **đọc nhật ký thay đổi/Change Data Capture (CDC)**.
2. Giải thích nguồn gốc, vai trò và giới hạn của **WAL, binlog, redo/transaction log**, cũng như vị trí giao dịch, offset, transaction ID và commit time.
3. Thiết kế hợp đồng **change event** gồm khóa, thao tác, giá trị trước/sau, phiên bản schema và thông tin truy vết.
4. Phân tích cách kết hợp **initial snapshot + log stream** mà không làm mất hoặc tính hai lần thay đổi xuất hiện ở ranh giới chuyển giao.
5. Tạo **materialized state** theo khóa và cập nhật tổng hợp tăng dần bằng phép **rút đóng góp cũ + thêm đóng góp mới** khi có `UPDATE` hoặc `DELETE`.
6. Viết ví dụ **Java 17 với Collections và Stream API** phân loại replay, xung đột phiên bản, gap và lỗi dữ liệu; đối soát kết quả cuối với phép tính lại từ state.
7. Mô tả các yêu cầu bổ sung cho **batch, streaming và xử lý phân tán**: state, ordering, cửa sổ, backpressure, checkpoint, idempotency, retention và thay đổi schema.

## 1. Vì sao cần đọc thay đổi thay vì quét toàn bộ dữ liệu?

Giả sử bảng `order_line` có **20 triệu dòng**. Mỗi giờ chỉ có 10.000 dòng được thêm, sửa hoặc xóa. Nếu mỗi lần cập nhật báo cáo lại chạy:

~~~sql
SELECT order_id, sku, quantity, unit_price_vnd
FROM order_line;
~~~

pipeline phải truyền, parse, chuẩn hóa và xử lý lại toàn bộ 20 triệu dòng, trong khi phần lớn dữ liệu không thay đổi. Điều này có thể làm tăng tải CSDL, độ trễ báo cáo, chi phí mạng và tài nguyên lưu trữ.

**Xử lý tăng dần (incremental processing)** hướng tới việc chỉ xử lý phần thay đổi từ mốc tiến độ trước đó. Có hai nhóm dữ liệu cần phân biệt:

- **Trạng thái hiện tại (current state):** bảng đang chứa những dòng gì?
- **Nhật ký thay đổi (change history):** từ mốc trước tới nay, những dòng nào đã được thêm, cập nhật hay xóa theo thứ tự nào?

Một câu truy vấn bảng hiện tại thường chỉ cho biết **giá trị mới nhất**. CDC có thể cung cấp chuỗi hành động chuyển từ trạng thái cũ sang trạng thái mới, giúp downstream duy trì một **materialized view** thay vì tính lại từ đầu.

Trong module **DATA_PROCESSING**, CDC là nguồn đầu vào cho các công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp**. Đọc đúng thay đổi mới chỉ là bước đầu: phải thiết kế cả cách **áp dụng thay đổi đúng một lần về tác động nghiệp vụ** và cách kiểm chứng kết quả sau lỗi.

### 1.1. Ví dụ: bảng bán hàng thay đổi

Ban đầu:

| orderId | sku | quantity | unitPriceVnd | Giá trị hiện tại |
| --- | --- | ---: | ---: | ---: |
| O-01 | PEN | 2 | 5.000 | 10.000 |
| O-02 | BOOK | 1 | 20.000 | 20.000 |
| O-03 | PEN | 1 | 5.000 | 5.000 |

Tổng hiện tại:

~~~text
PEN  = 15.000 VND
BOOK = 20.000 VND
TOTAL = 35.000 VND
~~~

Sau đó nguồn phát ba thay đổi:

1. `UPDATE O-01`: số lượng PEN từ 2 thành 4.
2. `DELETE O-02`: xóa dòng BOOK.
3. `INSERT O-04`: thêm BOOK, số lượng 2, đơn giá 20.000.

Kết quả đúng:

~~~text
PEN  = 25.000 VND    (+10.000 so với ban đầu)
BOOK = 40.000 VND    (-20.000 rồi +40.000)
TOTAL = 65.000 VND
~~~

**Không cộng nguyên giá trị mới của O-01 vào tổng cũ**: làm vậy PEN thành 35.000 thay vì 25.000. Một sự kiện `UPDATE` thường là **thay thế trạng thái**, không phải một giao dịch bán độc lập cần cộng thêm.

## 2. Các cách phát hiện dữ liệu đã thay đổi

| Phương pháp | Cách hoạt động | Điểm mạnh | Rủi ro và giới hạn |
| --- | --- | --- | --- |
| **Full snapshot** | Đọc toàn bộ bảng tại một mốc nhất quán | Dễ hiểu, cho phép tái tính và đối soát | Đắt khi bảng lớn, khó cập nhật liên tục |
| **Polling theo `updated_at`** | Hỏi các dòng có mốc cập nhật mới hơn watermark | Ít phụ thuộc hạ tầng CDC | Có thể bỏ sót DELETE, cùng timestamp, thay đổi commit muộn hoặc dữ liệu không cập nhật cột mốc |
| **Polling theo version/sequence** | Truy vấn các dòng có version tăng | Tốt khi nguồn có hợp đồng version | Phải kiểm soát tính toàn vẹn và vòng đời của version; DELETE vẫn cần dấu vết |
| **Change table / trigger** | Nguồn ghi bản sao thay đổi vào bảng riêng | Có thể kiểm soát loại thao tác | Tăng tải giao dịch, cần bảo đảm đồng bộ/cleanup |
| **Log-based CDC** | Đọc thông tin thay đổi được ghi vào transaction log | Theo được INSERT/UPDATE/DELETE, thường ít phải quét bảng liên tục | Phụ thuộc CSDL, quyền đọc log, retention, schema và vận hành connector |
| **Transactional outbox** | Ghi dữ liệu nghiệp vụ và bản ghi outbox trong cùng giao dịch, rồi phát thay đổi | Phù hợp phát **sự kiện nghiệp vụ** do ứng dụng chủ động định nghĩa | Cần quản lý outbox, publisher/CDC, idempotency và vòng đời dữ liệu |

### 2.1. Vì sao polling theo timestamp dễ bỏ sót?

Giả sử:

~~~sql
SELECT *
FROM order_line
WHERE updated_at > :last_seen_at;
~~~

Nếu hai dòng có cùng `updated_at` và chương trình chỉ ghi mốc `MAX(updated_at)` của batch trước, truy vấn `>` ở lần sau có thể bỏ sót dòng được commit muộn với cùng timestamp. Dùng `>=` tránh một phần nguy cơ nhưng tạo replay cần dedup; vẫn phải xem thứ tự commit, độ chính xác timestamp, clock và cursor ghép.

Ngoài ra, một dòng **bị xóa vật lý** có thể biến mất khỏi bảng nên polling chỉ đọc dòng hiện hữu không thấy được hành động `DELETE`. Muốn làm đúng cần **tombstone, bảng thay đổi, soft delete có hợp đồng** hoặc đọc log.

**Polling có thể đủ** khi dữ liệu nhỏ, cập nhật chậm, không có hard delete và nguồn có cursor đơn điệu đáng tin. Nhưng không nên gọi một truy vấn `updated_at` đơn giản là CDC có bảo đảm tương đương đọc transaction log.

## 3. Nhật ký giao dịch và luồng CDC

Nhiều CSDL sử dụng **transaction log** để hỗ trợ tính bền vững và khôi phục. Tùy hệ quản trị, nó có tên như **WAL** (write-ahead log), **binlog**, **redo log** hoặc log thay đổi tương đương.

Ở mức khái niệm:

~~~mermaid
flowchart LR
    A["Ứng dụng ghi INSERT / UPDATE / DELETE"] --> B["Giao dịch CSDL"]
    B --> C["Transaction log"]
    C --> D["CDC connector / log reader"]
    D --> E["Change events + vị trí nguồn"]
    E --> F["Broker / batch CDC"]
    F --> G["Normalize + validate + dedup"]
    G --> H["Materialized state"]
    H --> I["Aggregate / join / sink"]
~~~

CDC connector đọc những thay đổi mà nguồn đã commit, chuyển chúng thành **change events** và theo dõi vị trí đã đọc. **Cách ghi log, chính sách retention, hình thức snapshot và khả năng cung cấp before-image phụ thuộc sản phẩm CSDL và cấu hình**; không được suy từ sơ đồ chung rằng mọi connector đều cung cấp mọi thuộc tính.

### 3.1. Các mốc thời gian và vị trí khác nhau

| Trường | Cho biết | Không nên nhầm với |
| --- | --- | --- |
| **Log position / LSN** | Vị trí tiến độ trong nhật ký của nguồn | Phiên bản riêng của một order |
| **Broker partition/offset** | Vị trí của message trong partition khi đã phát tới broker | LSN của CSDL gốc |
| **Transaction ID** | Nhóm thay đổi thuộc cùng một giao dịch | Thứ tự toàn cục có thể so trực tiếp giữa mọi nguồn |
| **Commit time** | Mốc ghi nhận giao dịch đã commit, theo khả năng của nguồn | Event time nghiệp vụ hoặc thứ tự bảo đảm tuyệt đối giữa partition |
| **Event time** | Khi sự kiện có ý nghĩa nghiệp vụ xảy ra | Thời điểm CDC connector đọc được nó |
| **Read/processing time** | Khi pipeline quan sát hoặc xử lý message | Thời điểm giao dịch được commit |
| **Entity version** | Phiên bản của một hàng/entity theo hợp đồng ứng dụng | Log offset hoặc số thứ tự giao dịch của CSDL |

Một log position có thể theo thứ tự bên trong **một luồng nguồn**, nhưng sau khi đưa lên broker có nhiều partition, không có bảo đảm rằng so một offset của partition A với offset của partition B sẽ có ý nghĩa. Để tái lập chính xác, cần lưu đủ **namespace nguồn + partition/stream + position + transaction context**.

### 3.2. CDC là thay đổi đã commit, không mặc nhiên là sự kiện nghiệp vụ

Một lệnh SQL có thể cập nhật cùng một order nhiều lần do hệ thống nội bộ; CDC phản ánh các thay đổi bảng theo cách nguồn phát. Không nên tự hiểu mọi `UPDATE` là một lần “khách mua thêm”.

Ngược lại, một **domain event** như `PaymentCaptured` là lời khẳng định nghiệp vụ và có thể được ứng dụng ghi qua **transactional outbox**. CDC cho phép lấy thay đổi CSDL; outbox giúp ứng dụng kiểm soát ngữ nghĩa của thông điệp phát ra. Hai cách có thể được kết hợp, nhưng **không đồng nhất**.

## 4. Hợp đồng một bản ghi thay đổi

Một message CDC đáng tin cần vừa đủ để trả lời: **đổi dòng nào, đổi như thế nào, theo giao dịch/nguồn nào và đã xử lý tới đâu?**

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| `source` | `sales-db/order_line` | Namespace của dữ liệu |
| `sourcePosition` | `LSN-000104` | Vị trí log minh họa, không phải LSN định dạng chuẩn |
| `transactionId` | `tx-18` | Nhóm nhiều thay đổi cùng giao dịch |
| `operation` | `SNAPSHOT`, `INSERT`, `UPDATE`, `DELETE` | Ngữ nghĩa áp dụng |
| `primaryKey` | `orderId=O-01` | Chọn dòng trong materialized state |
| `before` | `PEN,2,5000` | Đóng góp/trạng thái cũ, nếu nguồn cung cấp |
| `after` | `PEN,4,5000` | Đóng góp/trạng thái mới, nếu còn dòng |
| `sourceCommitTime` | `2026-11-01T10:05:00Z` | Thông tin thời gian commit |
| `schemaVersion` | `order_line_v1` | Giải mã đúng cấu trúc và đơn vị |
| `snapshotMarker` | `true/false` | Phân biệt dữ liệu snapshot với log |

Ví dụ JSON theo **schema tự đặt cho bài học**:

~~~json
{
  "source": "sales-db/order_line",
  "sourcePosition": "LSN-000104",
  "transactionId": "tx-18",
  "operation": "UPDATE",
  "primaryKey": {"orderId": "O-01"},
  "before": {
    "sku": "PEN", "quantity": 2, "unitPriceVnd": 5000
  },
  "after": {
    "sku": "PEN", "quantity": 4, "unitPriceVnd": 5000
  },
  "sourceCommitTime": "2026-11-01T10:05:00Z",
  "schemaVersion": "order_line_v1"
}
~~~

**Đây không phải định dạng CDC chung bắt buộc.** Một connector thật có thể dùng tên thao tác khác, phân phát envelope và transaction metadata riêng, chỉ gửi `after` mà không có `before`, hoặc thể hiện DELETE bằng tombstone đặc biệt.

### 4.1. Ý nghĩa của `before` và `after`

| Thao tác | `before` | `after` | Ý nghĩa downstream |
| --- | --- | --- | --- |
| **SNAPSHOT** | Thường không có | Dòng tại snapshot nhất quán | Khởi tạo trạng thái |
| **INSERT** | Không có | Dòng mới | Thêm trạng thái/đóng góp |
| **UPDATE** | Dòng cũ nếu được hỗ trợ | Dòng mới | Rút đóng góp cũ, thêm đóng góp mới |
| **DELETE** | Dòng cũ nếu được hỗ trợ | Không có | Loại dòng khỏi state và rút đóng góp |
| **Tombstone** | Phụ thuộc giao thức | Có thể là payload null | Phục vụ xóa key/compaction ở tầng truyền tải; phải đọc đúng schema |

Khi nguồn không cung cấp `before`, downstream có thể lấy **trạng thái cũ đang giữ theo khóa** để tính delta. Nếu không có cả `before` lẫn state cũ, không thể khôi phục chính xác phần đóng góp cần trừ chỉ từ một `after` của UPDATE.

### 4.2. Phân biệt giá trị NULL và hành động DELETE

Một trường `quantity = null` trong **bản ghi UPDATE** không nhất thiết nghĩa là xóa dòng. DELETE là **thao tác**, không phải suy từ việc một cột bằng null.

Nếu schema hỗ trợ **partial update** chỉ gửi các cột thay đổi, `after` không nhất thiết là một hàng đầy đủ. Phải merge đúng với row state cũ theo hợp đồng, tránh tự đặt những cột vắng mặt thành null.

## 5. Ghép snapshot ban đầu với nhật ký mà không mất thay đổi

Khi triển khai CDC cho bảng đã có dữ liệu, chỉ đọc log từ **bây giờ** là chưa đủ: downstream sẽ thiếu các dòng tồn tại từ trước. Cần một giai đoạn **khởi tạo state (bootstrap)**.

~~~mermaid
flowchart TD
    A["Chọn mốc log / vị trí nhất quán"] --> B["Đọc snapshot của bảng"]
    B --> C["Khởi tạo materialized state"]
    C --> D["Áp dụng thay đổi sau mốc đã chốt"]
    D --> E["Theo dõi offset/LSN + checkpoint"]
    E --> F["Cập nhật liên tục"]
    G["Log được giữ hoặc buffer trong lúc snapshot"] --> D
~~~

### 5.1. Ranh giới nguy hiểm

Giả sử:

~~~text
10:00:00  Bắt đầu đọc snapshot
10:00:01  Ứng dụng UPDATE O-01 từ quantity=2 thành quantity=4
10:00:04  Snapshot đọc xong
10:00:05  Connector bắt đầu đọc log
~~~

Nếu snapshot chứa giá trị **cũ** nhưng log chỉ bắt đầu từ 10:00:05, thay đổi lúc 10:00:01 bị mất. Nếu snapshot đã chứa giá trị **mới** nhưng connector lại phát cùng UPDATE mà downstream không có cách xử lý nhất quán, thay đổi có thể bị áp dụng sai hoặc tính hai lần.

### 5.2. Một thiết kế an toàn về nguyên tắc

Tùy khả năng của nguồn/connector, một chiến lược là:

1. Ghi nhận **vị trí log** liên quan tới một snapshot có tính nhất quán.
2. Đọc snapshot đúng với mốc đó, hoặc **buffer/reconcile các log phát sinh trong lúc snapshot** theo giao thức connector.
3. Chỉ áp dụng tiếp các thay đổi chưa được phản ánh trong state khởi tạo.
4. Lưu **snapshot marker, vị trí log và trạng thái downstream** đủ để khôi phục.
5. Kiểm chứng số lượng/giá trị với một snapshot nguồn tại một mốc có thể so sánh.

**Không phải mọi CSDL đều cho phép đơn giản “lấy LSN rồi SELECT bảng”** để có ảnh chụp nhất quán với LSN đó. Cách khóa, isolation level, logical snapshot, buffer và chuyển giao phải tuân theo tài liệu của engine/connector cụ thể.

### 5.3. Nếu dữ liệu mới đổi trong khi đang bootstrap?

Có thể chọn:

- Connector có **initial snapshot + log handoff** được hỗ trợ và kiểm thử.
- Thiết kế **log-first + buffer + snapshot reconciliation** theo mốc giao dịch.
- Snapshot nhất quán được tạo tại một mốc đóng băng ghi tạm thời nếu nghiệp vụ và hệ nguồn cho phép.

Điều không được làm là **quét bảng một lần rồi giả định mọi thay đổi trong lúc quét đều tự xuất hiện ở lần polling sau**. Những thay đổi bị xóa hoặc ghi đè có thể không còn dấu vết trong bảng hiện tại.

## 6. Từ changelog sang materialized state và tổng hợp tăng dần

Một dòng `order_line` có thể đóng góp doanh thu:

\[
contribution(row)=quantity\times unitPriceVnd
\]

Ta duy trì:

- `currentByOrderId`: dòng hiện tại (hoặc trạng thái đã bị xóa) theo khóa.
- `revenueBySku`: tổng doanh thu **trạng thái hiện tại** theo SKU.
- `lastVersionByOrderId` hoặc vị trí/offset đã áp dụng: bảo vệ quy tắc nhận thay đổi.

Với một thay đổi từ dòng cũ \(old\) sang dòng mới \(new\):

\[
Aggregate_{\mathrm{after}} =
Aggregate_{\mathrm{before}}
-contribution(old)
+contribution(new)
\]

Trong đó đóng góp của `null` là 0, **và phải rút/ghi vào đúng SKU tương ứng**. Nếu `old.sku != new.sku`, phải trừ nhóm cũ và cộng nhóm mới.

### 6.1. Các thao tác và delta

| Thao tác | Old | New | Delta vào nhóm |
| --- | --- | --- | --- |
| `INSERT` | Không có | PEN 2 × 5.000 | PEN **+10.000** |
| `UPDATE` cùng SKU | PEN 2 × 5.000 | PEN 4 × 5.000 | PEN **−10.000 + 20.000 = +10.000** |
| `UPDATE` đổi SKU | PEN 2 × 5.000 | BOOK 1 × 20.000 | PEN **−10.000**, BOOK **+20.000** |
| `DELETE` | BOOK 1 × 20.000 | Không có | BOOK **−20.000** |

Nếu chỉ dùng `after` rồi cộng tiền của mọi change event, hệ thống sẽ **tính sai các UPDATE và không biết xử lý DELETE**.

### 6.2. Nguyên tắc áp dụng một thay đổi

~~~text
1. Đọc và giải mã change envelope.
2. Kiểm tra schema, thao tác, khóa và miền dữ liệu.
3. Kiểm tra replay, version/sequence, gap và before-image.
4. Tính phần trạng thái mới theo khóa và delta tổng hợp trong vùng tạm.
5. Kiểm tra overflow, bất biến và các nhóm bị ảnh hưởng.
6. Commit state mới, aggregate mới và tiến độ nguồn bằng cơ chế phù hợp.
7. Công bố kết quả dưới dạng snapshot/upsert hoặc delta có idempotency.
~~~

**Quan trọng:** Danh sách này là logic nghiệp vụ. Ở hệ thống thực, bước commit có thể cần **transaction, checkpoint và sink idempotent**. Việc dùng `HashMap` hoặc `TreeMap` trong RAM không làm nhiều thao tác ghi trở thành transaction bền vững qua crash.

### 6.3. Trạng thái nào có thể cập nhật bằng delta?

| Phép tổng hợp | Cập nhật từ thay đổi có thuận tiện không? | State cần giữ |
| --- | --- | --- |
| `sum` | Có: trừ old, cộng new | Tổng theo khóa; kiểm tra overflow |
| `count` | Có: INSERT +1, DELETE −1, UPDATE giữ nguyên nếu không đổi phạm vi | Count theo nhóm/phạm vi |
| `average` | Có thông qua `sum,count`, không sửa trung bình trực tiếp | Cặp `(sum,count)` |
| `min/max` | Khó khi xóa dòng tạo min/max | Multiset, cấu trúc bổ sung hoặc tái tính |
| `distinct count` | Cần xử lý xóa/retraction của khóa | Reference counts hoặc state phù hợp |
| `p95/p99` | Cần cấu trúc hỗ trợ xóa/cập nhật hoặc tái tính | Histogram có count, sketch phù hợp hoặc dữ liệu gốc |
| Join với bảng thay đổi | Có, nếu biết state và kết quả cũ cần rút | Keyed join state, revision và policy |

Không phải thuật toán nào cũng có phép nghịch đảo đơn giản. **Trừ tổng là cần thiết nhưng không đủ để “hoàn tác” mọi thống kê**.

## 7. Tình huống thực hành: mười một lần nhận thay đổi và ngoại lệ

Để minh họa chi tiết, ta giả định bảng `order_line` có **một dòng cho mỗi `orderId`**. Trong một hệ thống có nhiều dòng sản phẩm trên một order, khóa đúng phải là **`lineId` hoặc `(orderId,lineId)`**, không được gộp nhầm các dòng của cùng đơn.

**Giả định của bài tập:** nguồn cung cấp **phiên bản tăng một đơn vị theo từng khóa `orderId`**, kể cả qua DELETE; thao tác UPDATE/DELETE có đủ old row, snapshot chỉ dùng khi khởi tạo. Đây là **hợp đồng mô phỏng để học tập**, không phải bảo đảm tự có của mọi CDC connector. Trong ứng dụng thật, việc xác định thứ tự phải dùng **source position/transaction context** và state thích hợp với engine được chọn.

### 7.1. Mười một lần nhận change event

| Delivery | Order | Version | Thao tác | Old → New | Quyết định |
| --- | --- | ---: | --- | --- | --- |
| D-01 | O-01 | 1 | SNAPSHOT | null → PEN, 2 × 5.000 | APPLIED |
| D-02 | O-02 | 1 | SNAPSHOT | null → BOOK, 1 × 20.000 | APPLIED |
| D-03 | O-03 | 1 | SNAPSHOT | null → PEN, 1 × 5.000 | APPLIED |
| D-04 | O-01 | 2 | UPDATE | PEN, 2 × 5.000 → PEN, 4 × 5.000 | APPLIED |
| D-05 | O-01 | 2 | UPDATE | Giống hệt thay đổi D-04 | DUPLICATE |
| D-06 | O-01 | 2 | UPDATE | PEN, 2 × 5.000 → PEN, 3 × 5.000 | CONFLICT |
| D-07 | O-02 | 2 | DELETE | BOOK, 1 × 20.000 → null | APPLIED |
| D-08 | O-04 | 1 | INSERT | null → BOOK, 2 × 20.000 | APPLIED |
| D-09 | O-03 | 3 | UPDATE | PEN, 1 × 5.000 → PEN, 2 × 5.000 | PENDING (thiếu version 2) |
| D-10 | O-02 | 1 | SNAPSHOT | Snapshot cũ của O-02, sau DELETE v2 | STALE |
| D-11 | O-05 | 1 | INSERT | null → PEN, **−1** × 5.000 | INVALID |

Với sáu thay đổi được áp dụng, materialized state cuối là:

| Order | Trạng thái cuối | Đóng góp |
| --- | --- | ---: |
| O-01 | PEN, 4 × 5.000 | 20.000 VND |
| O-02 | **Deleted**, vẫn nhớ version 2 | 0 VND |
| O-03 | PEN, 1 × 5.000 | 5.000 VND |
| O-04 | BOOK, 2 × 20.000 | 40.000 VND |

Tổng cuối:

\[
PEN=20000+5000=25000\ \text{VND}
\]

\[
BOOK=40000\ \text{VND},\quad TOTAL=65000\ \text{VND}
\]

### 7.2. Dòng thay đổi và tổng theo thời gian

| Sau delivery APPLIED | PEN | BOOK | Tổng |
| --- | ---: | ---: | ---: |
| D-01 | 10.000 | 0 | 10.000 |
| D-02 | 10.000 | 20.000 | 30.000 |
| D-03 | 15.000 | 20.000 | 35.000 |
| D-04 | 25.000 | 20.000 | 45.000 |
| D-07 | 25.000 | 0 | 25.000 |
| D-08 | 25.000 | 40.000 | **65.000** |

Các delivery `D-05`, `D-06`, `D-09`, `D-10`, `D-11` **không thay đổi state được công bố**. Nếu một bản ghi còn `PENDING`, chương trình **không thể khẳng định đã xử lý liên tục toàn bộ lịch sử nguồn**: nó chỉ trình bày tổng của những thay đổi được áp dụng an toàn.

Đối soát số lần nhận:

\[
11=6_{\mathrm{applied}}+1_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}+1_{\mathrm{stale}}+
1_{\mathrm{pending}}+1_{\mathrm{invalid}}
\]

**Phải thống nhất đơn vị:** bảng trên đếm **delivery lần nhận**, không phải 11 giao dịch nghiệp vụ độc lập. `D-05` là một replay và `D-10` là snapshot cũ đến muộn, không tăng số order.

## 8. Java 17: áp dụng changelog vào trạng thái và aggregate

Chương trình sau sử dụng **Java 17, `record`, `Map`, `List`, `TreeMap`, `Collectors`**. Nó mô phỏng trạng thái một tiến trình trong RAM, có phân loại:

- `APPLIED`: thay đổi đủ điều kiện cập nhật state.
- `DUPLICATE`: cùng version và cùng nội dung thay đổi gần nhất đã chấp nhận.
- `CONFLICT`: cùng version khác nội dung, hoặc before-image không khớp state.
- `STALE`: version cũ hơn state hiện có; **không khẳng định là replay hoàn toàn giống** vì ví dụ không giữ toàn bộ lịch sử.
- `PENDING`: chưa có state gốc hoặc thiếu phiên bản trung gian; không tự nhảy qua gap.
- `INVALID`: không đáp ứng schema/miền dữ liệu.

Với mã này, `SNAPSHOT` là một thao tác riêng của **bộ dữ liệu mô phỏng**, dùng để khởi tạo order chưa có state. `deliveryId` là ID lần nhận nhằm đối soát, không được dùng làm version hay source log offset.

### 8.1. Chương trình đầy đủ

Lưu thành **CdcIncrementalDemo.java** và chạy trong môi trường **Java 17 trở lên**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class CdcIncrementalDemo {
    enum Operation { SNAPSHOT, INSERT, UPDATE, DELETE }
    enum Outcome {
        APPLIED, DUPLICATE, CONFLICT, STALE, PENDING, INVALID
    }

    record Line(String sku, long quantity, long unitPriceVnd) {
        long amountVnd() {
            return Math.multiplyExact(quantity, unitPriceVnd);
        }
    }

    record Change(
        String deliveryId,
        String orderId,
        long version,
        Operation operation,
        Line before,
        Line after
    ) {}

    // Chu ky nghiep vu cua change, KHONG gom deliveryId.
    record Signature(
        long version, Operation operation, Line before, Line after
    ) {
        static Signature of(Change e) {
            return new Signature(
                e.version(), e.operation(), e.before(), e.after());
        }
    }

    // Luu version ke ca khi dong da bi DELETE.
    record RowState(
        long lastVersion, Line current, Signature lastAccepted
    ) {}

    record Decision(
        String deliveryId, Outcome outcome, String reason
    ) {}

    static Line normalizeLine(Line line) {
        if (line == null) return null;
        return new Line(
            line.sku() == null ? null
                : line.sku().trim().toUpperCase(Locale.ROOT),
            line.quantity(), line.unitPriceVnd());
    }

    static Change normalize(Change e) {
        if (e == null) return null;
        return new Change(
            e.deliveryId() == null ? null : e.deliveryId().trim(),
            e.orderId() == null ? null : e.orderId().trim(),
            e.version(), e.operation(),
            normalizeLine(e.before()), normalizeLine(e.after()));
    }

    static String validateLine(Line line) {
        if (line == null) return null;
        if (line.sku() == null
            || !Set.of("PEN", "BOOK").contains(line.sku())) {
            return "INVALID_SKU";
        }
        if (line.quantity() <= 0L) return "INVALID_QUANTITY";
        if (line.unitPriceVnd() <= 0L) return "INVALID_PRICE";
        try {
            line.amountVnd();
        } catch (ArithmeticException ex) {
            return "LINE_AMOUNT_OVERFLOW";
        }
        return null;
    }

    static String validationError(Change e) {
        if (e == null) return "NULL_CHANGE";
        if (e.deliveryId() == null || e.deliveryId().isBlank()) {
            return "MISSING_DELIVERY_ID";
        }
        if (e.orderId() == null || e.orderId().isBlank()) {
            return "MISSING_ORDER_ID";
        }
        if (e.version() <= 0L) return "INVALID_VERSION";
        if (e.operation() == null) return "MISSING_OPERATION";

        boolean shapeOk = switch (e.operation()) {
            case SNAPSHOT, INSERT ->
                e.before() == null && e.after() != null;
            case UPDATE ->
                e.before() != null && e.after() != null;
            case DELETE ->
                e.before() != null && e.after() == null;
        };
        if (!shapeOk) return "INVALID_CHANGE_SHAPE";
        String beforeError = validateLine(e.before());
        if (beforeError != null) return "BEFORE_" + beforeError;
        String afterError = validateLine(e.after());
        if (afterError != null) return afterError;
        return null;
    }

    static Decision decision(
        Change e, Outcome outcome, String reason
    ) {
        return new Decision(
            e == null ? "<null>" : e.deliveryId(), outcome, reason);
    }

    static final class Engine {
        final Map<String, RowState> state = new LinkedHashMap<>();
        final Map<String, Long> revenueBySku = new TreeMap<>();

        // Chi duoc goi tren line hop le, amount duong.
        static void applyContribution(
            Map<String, Long> agg, Line line, boolean add
        ) {
            long amount = line.amountVnd();
            long oldTotal = agg.getOrDefault(line.sku(), 0L);
            long nextTotal = add
                ? Math.addExact(oldTotal, amount)
                : Math.subtractExact(oldTotal, amount);
            if (nextTotal < 0L) {
                throw new IllegalStateException(
                    "NEGATIVE_AGGREGATE_INCONSISTENCY");
            }
            if (nextTotal == 0L) agg.remove(line.sku());
            else agg.put(line.sku(), nextTotal);
        }

        Decision apply(Change raw) {
            Change e = normalize(raw);
            String error = validationError(e);
            if (error != null) {
                return decision(e, Outcome.INVALID, error);
            }

            RowState previous = state.get(e.orderId());
            Signature signature = Signature.of(e);

            if (previous == null) {
                if (e.version() != 1L) {
                    return decision(
                        e, Outcome.PENDING, "MISSING_BASE_VERSION");
                }
                if (e.operation() != Operation.SNAPSHOT
                    && e.operation() != Operation.INSERT) {
                    return decision(
                        e, Outcome.PENDING, "MISSING_INITIAL_STATE");
                }
            } else {
                if (e.version() < previous.lastVersion()) {
                    return decision(
                        e, Outcome.STALE, "STALE_VERSION");
                }
                if (e.version() == previous.lastVersion()) {
                    return previous.lastAccepted().equals(signature)
                        ? decision(
                            e, Outcome.DUPLICATE, "EXACT_REPLAY")
                        : decision(
                            e, Outcome.CONFLICT,
                            "SAME_VERSION_CONFLICT");
                }
                if (previous.lastVersion() == Long.MAX_VALUE) {
                    return decision(
                        e, Outcome.CONFLICT, "VERSION_EXHAUSTED");
                }
                if (e.version() != previous.lastVersion() + 1L) {
                    return decision(
                        e, Outcome.PENDING, "VERSION_GAP");
                }
                if (e.operation() == Operation.SNAPSHOT) {
                    return decision(
                        e, Outcome.CONFLICT,
                        "SNAPSHOT_AFTER_INITIAL_STATE");
                }
            }

            Line oldRow = previous == null
                ? null : previous.current();
            if (!Objects.equals(oldRow, e.before())) {
                return decision(
                    e, Outcome.CONFLICT,
                    "BEFORE_IMAGE_MISMATCH");
            }

            // Stage tinh toan: neu so hoc overflow thi khong doi state.
            // Khong phai transaction ben vung qua crash/giua nhieu worker.
            Map<String, Long> nextAgg = new TreeMap<>(revenueBySku);
            if (oldRow != null) {
                applyContribution(nextAgg, oldRow, false);
            }
            if (e.after() != null) {
                applyContribution(nextAgg, e.after(), true);
            }
            // Bao ve ca tong fan-in cua nhieu SKU.
            nextAgg.values().stream()
                .reduce(0L, Math::addExact);

            // Commit local sau khi cac phep tinh deu thanh cong.
            revenueBySku.clear();
            revenueBySku.putAll(nextAgg);
            state.put(
                e.orderId(),
                new RowState(
                    e.version(), e.after(), signature));
            return decision(e, Outcome.APPLIED, "APPLIED");
        }
    }

    static Line line(String sku, long qty, long price) {
        return new Line(sku, qty, price);
    }

    static Change e(
        String delivery, String orderId, long version,
        Operation op, Line before, Line after
    ) {
        return new Change(
            delivery, orderId, version, op, before, after);
    }

    public static void main(String[] args) {
        Line pen2 = line("PEN", 2, 5_000);
        Line pen4 = line("PEN", 4, 5_000);
        Line pen3 = line("PEN", 3, 5_000);
        Line pen1 = line("PEN", 1, 5_000);
        Line book1 = line("BOOK", 1, 20_000);
        Line book2 = line("BOOK", 2, 20_000);

        List<Change> input = List.of(
            e("D-01", "O-01", 1,
                Operation.SNAPSHOT, null, line(" pen ", 2, 5_000)),
            e("D-02", "O-02", 1,
                Operation.SNAPSHOT, null, book1),
            e("D-03", "O-03", 1,
                Operation.SNAPSHOT, null, pen1),
            e("D-04", "O-01", 2,
                Operation.UPDATE, pen2, pen4),
            e("D-05", "O-01", 2,
                Operation.UPDATE, pen2, pen4),
            e("D-06", "O-01", 2,
                Operation.UPDATE, pen2, pen3),
            e("D-07", "O-02", 2,
                Operation.DELETE, book1, null),
            e("D-08", "O-04", 1,
                Operation.INSERT, null, book2),
            e("D-09", "O-03", 3,
                Operation.UPDATE, pen1, pen2),
            e("D-10", "O-02", 1,
                Operation.SNAPSHOT, null, book1),
            e("D-11", "O-05", 1,
                Operation.INSERT, null, line("PEN", -1, 5_000))
        );

        Engine engine = new Engine();
        List<Decision> decisions = new ArrayList<>();
        for (Change c : input) {
            decisions.add(engine.apply(c));
        }

        Map<Outcome, Long> counts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::outcome,
                () -> new EnumMap<>(Outcome.class),
                Collectors.counting()
            ));
        long applied = counts.getOrDefault(Outcome.APPLIED, 0L);
        long duplicate = counts.getOrDefault(Outcome.DUPLICATE, 0L);
        long conflict = counts.getOrDefault(Outcome.CONFLICT, 0L);
        long stale = counts.getOrDefault(Outcome.STALE, 0L);
        long pending = counts.getOrDefault(Outcome.PENDING, 0L);
        long invalid = counts.getOrDefault(Outcome.INVALID, 0L);

        // Independent recomputation tu current row state.
        Map<String, Long> recomputed = engine.state.values().stream()
            .map(RowState::current)
            .filter(Objects::nonNull)
            .collect(Collectors.toMap(
                Line::sku,
                Line::amountVnd,
                Math::addExact,
                TreeMap::new
            ));
        long total = engine.revenueBySku.values().stream()
            .reduce(0L, Math::addExact);
        long activeOrders = engine.state.values().stream()
            .filter(s -> s.current() != null)
            .count();

        if (input.size()
                != applied + duplicate + conflict
                    + stale + pending + invalid
            || applied != 6 || duplicate != 1
            || conflict != 1 || stale != 1
            || pending != 1 || invalid != 1
            || engine.state.size() != 4 || activeOrders != 3
            || !engine.revenueBySku.equals(recomputed)
            || !Long.valueOf(25_000L).equals(
                engine.revenueBySku.get("PEN"))
            || !Long.valueOf(40_000L).equals(
                engine.revenueBySku.get("BOOK"))
            || total != 65_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        engine.revenueBySku.forEach((sku, value) ->
            System.out.printf(
                Locale.ROOT, "%s=%d VND%n", sku, value));
        System.out.printf(
            Locale.ROOT,
            "input=%d applied=%d duplicate=%d"
                + " conflict=%d stale=%d pending=%d invalid=%d%n",
            input.size(), applied, duplicate,
            conflict, stale, pending, invalid);
        System.out.printf(
            Locale.ROOT,
            "activeOrders=%d retainedKeys=%d%n",
            activeOrders, engine.state.size());
        System.out.printf(Locale.ROOT, "total=%d VND%n", total);
        decisions.stream()
            .filter(d -> d.outcome() != Outcome.APPLIED)
            .forEach(d -> System.out.printf(
                Locale.ROOT,
                "issue.%s=%s:%s%n",
                d.deliveryId(), d.outcome(), d.reason()));
        System.out.println("recomputedStateCheck=PASS");
    }
}
~~~

Chạy:

~~~bash
javac CdcIncrementalDemo.java
java CdcIncrementalDemo
~~~

Kết quả mong đợi:

~~~text
BOOK=40000 VND
PEN=25000 VND
input=11 applied=6 duplicate=1 conflict=1 stale=1 pending=1 invalid=1
activeOrders=3 retainedKeys=4
total=65000 VND
issue.D-05=DUPLICATE:EXACT_REPLAY
issue.D-06=CONFLICT:SAME_VERSION_CONFLICT
issue.D-09=PENDING:VERSION_GAP
issue.D-10=STALE:STALE_VERSION
issue.D-11=INVALID:INVALID_QUANTITY
recomputedStateCheck=PASS
~~~

### 8.2. Ý nghĩa của mỗi thành phần

| Thành phần | Trách nhiệm | Giới hạn |
| --- | --- | --- |
| `Change` | Biểu diễn thao tác, khóa, version, old/new | Chưa có log position, partition và transaction ID thật |
| `normalize` | Chuẩn hóa SKU theo hợp đồng | Không tự chuẩn hóa `orderId` thành chữ hoa |
| `validationError` | Chặn thao tác không hợp lệ, số lượng/đơn giá sai | Giả định `Line` đã là dữ liệu typed |
| `Signature` | So replay của **phiên bản cuối đã chấp nhận** | Không lưu toàn bộ lịch sử cũ |
| `RowState` | Giữ version và row hiện tại kể cả khi đã DELETE | State trong RAM, chưa có retention |
| `PENDING` | Từ chối áp dụng v3 khi chưa có v2 | Chưa triển khai hàng đợi chờ/replay bền vững |
| `applyContribution` | Rút đóng góp cũ, thêm đóng góp mới theo SKU | Không hỗ trợ số tiền âm/correction ngoài hợp đồng |
| `recomputed` | Tính lại tổng từ **current state** | So sánh đúng nếu state chứa đủ mọi dòng nguồn thuộc phạm vi |

### 8.3. Những giới hạn không được bỏ qua

1. **Version theo entity là giả định của ví dụ.** Log position của CSDL thường không tăng một đơn vị cho mỗi phiên bản order; không áp dụng trực tiếp quy tắc `version + 1` cho một LSN hoặc broker offset có thể nhảy.
2. **`RowState` giữ tombstone sau DELETE** để chặn replay cũ. Nếu xóa cả thông tin version sau một TTL, sự kiện cũ có thể được nhận như INSERT mới; cần chính sách giữ state và lớp idempotency khác.
3. **`before` phải khớp state hiện tại.** CDC thực tế có thể không có full before-image; khi ấy cần kiểm tra dựa trên nguồn, version và current state, không giả định đủ trường.
4. **Ví dụ xử lý tuần tự trong RAM.** Thay hai map liên tiếp không phải transaction nguyên tử trước crash hoặc truy cập đồng thời. Việc sao chép `TreeMap` trước mỗi thay đổi cũng không phù hợp khối lượng lớn; production cần một state backend/transaction hoặc staging phù hợp.
5. **Phân loại `STALE` không phải xác nhận replay nguyên vẹn.** Muốn chứng minh một event cũ hoàn toàn giống event đã áp dụng phải giữ thêm lịch sử hoặc dấu vết nguồn.
6. **Chưa mô hình hóa source offset, transaction grouping, schema evolution, backpressure, retry và sink bền vững** trong mã. Những cơ chế ấy thuộc kiến trúc thực tế chứ không có sẵn trong Java Collections.
7. Khi phép trừ/cộng số tiền **overflow hoặc tạo tổng âm trái hợp đồng**, ví dụ **ném lỗi và dừng** thay vì đánh dấu delivery là APPLIED. Production phải báo lỗi tổng hợp và giữ nguyên checkpoint/sink theo chính sách.

## 9. Ordering, replay, gap và tính nhất quán giao dịch

### 9.1. Thứ tự quan trọng với UPDATE và DELETE

Với một order đang có lượng 2:

~~~text
UPDATE v2: quantity 2 → 4
DELETE v3: xóa order
~~~

Nếu áp dụng `DELETE v3` trước `UPDATE v2` rồi tiếp tục dùng giá trị `after` của UPDATE, downstream có thể **làm sống lại dòng đã xóa**. Cần:

- Khóa định tuyến bảo đảm thao tác cùng entity được xử lý theo thứ tự được cam kết.
- Sequence/version hoặc vị trí nguồn được chuẩn hóa đúng phạm vi.
- Chính sách khi thấy **gap, xung đột, out-of-order, transaction chưa hoàn tất**.
- Không lấy `commitTime` làm phép so sánh duy nhất khi nguồn không bảo đảm mốc đó đủ chính xác/duy nhất.

### 9.2. Nguồn có version không liên tiếp thì sao?

Không phải mọi bảng có trường `version`. Ngay cả khi có, nó có thể tăng theo những bước không liên tiếp. **Quy tắc chờ `version + 1` chỉ đúng nếu producer cam kết phiên bản liên tục cho từng entity.**

Những cách khác:

- Dùng **log position có thứ tự** theo partition/stream, kết hợp transaction metadata và đảm bảo connector.
- Dùng **row version** đơn điệu (không nhất thiết liên tiếp) với quy tắc phát hiện cập nhật cũ; muốn biết **thiếu một thay đổi trung gian**, cần thông tin riêng.
- Dùng **before-image** để phát hiện state chưa khớp.
- Khi phát hiện thiếu dữ liệu do log retention hoặc snapshot không nhất quán, **resnapshot/backfill** theo mốc an toàn thay vì nhảy qua và coi dữ liệu đầy đủ.

### 9.3. Tính nguyên tử của giao dịch nhiều dòng

Một giao dịch nguồn có thể đồng thời:

~~~text
UPDATE inventory_sku_A
INSERT order_line
INSERT payment_record
COMMIT
~~~

Nếu downstream áp dụng từng message và phát báo cáo ngay trong lúc mới thấy một phần giao dịch, join hoặc aggregate tạm có thể **không phản ánh một trạng thái đã commit nhất quán của toàn bộ giao dịch**.

Cần quyết định liệu downstream:

- Được phép phát **PROVISIONAL** trong lúc xử lý các message đã commit riêng lẻ?
- Phải chờ **đủ toàn bộ giao dịch nguồn** trước khi công bố trạng thái nhất quán?
- Có khả năng nhận **transaction boundary/metadata** từ connector không?
- Có phân vùng nhiều bảng, yêu cầu **transactional apply** hay cách tiếp cận tái đối soát khác?

Đừng suy từ “CDC chỉ phát thay đổi đã commit” rằng **mọi downstream đều tự áp dụng toàn bộ một transaction nguyên tử**.

## 10. Checkpoint, ack và an toàn trước crash

CDC thường chạy lâu dài, nên lỗi là tình huống phải thiết kế trước. Một pipeline có thể đọc message, cập nhật state rồi crash **trước khi commit offset**:

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant CDC as CDC Reader
    participant APP as Processor
    participant SINK as Result Sink
    DB->>CDC: Committed UPDATE O-01
    CDC->>APP: Change + sourcePosition
    APP->>APP: Tính delta và state mới
    APP->>SINK: Ghi aggregate mới
    SINK-->>APP: Thành công
    Note over APP: Crash trước checkpoint/ack
    CDC->>APP: Replay thay đổi
    Note over APP: Nguy cơ áp dụng delta lần hai
~~~

### 10.1. Những điểm cần cam kết

| Bước | Yêu cầu |
| --- | --- |
| **Đọc thay đổi** | Ghi chính xác source/partition/position và schema |
| **Áp dụng state** | Theo khóa và thứ tự phù hợp; bảo vệ trùng/xung đột |
| **Ghi sink** | Idempotent upsert theo key+version hoặc transaction nếu cần |
| **Checkpoint** | Đồng bộ mức tiến độ đã xử lý với state được lưu bền vững |
| **Ack/commit nguồn** | Không xác nhận tiến độ vượt quá dữ liệu chưa được bảo toàn theo bảo đảm của hệ |
| **Recovery** | Khôi phục state và đọc lại từ vị trí tương ứng; replay an toàn |
| **Retention** | Log nguồn còn đủ lâu để replay sau sự cố hoặc có cơ chế resnapshot |

Một cách tổ chức phổ biến là **at-least-once delivery + idempotent sink**. Cũng có hệ thống hỗ trợ transactional processing/exactly-once trong phạm vi nhất định, nhưng phải xác minh **phạm vi bảo đảm của framework, connector và sink**, không chỉ dựa vào tên API.

### 10.2. Vì sao chỉ lưu offset là chưa đủ?

Nếu lưu offset đã xử lý nhưng mất `currentByOrderId`, một UPDATE sau restart có thể không biết giá trị old để tính delta. Ngược lại, nếu đã lưu state mới nhưng checkpoint vẫn cũ, thay đổi được replay có nguy cơ bị cộng lần hai nếu dedup không còn chính xác.

Do đó **state và tiến độ** phải được phục hồi nhất quán, hoặc kết quả được thiết kế sao cho replay từ mốc cũ không tạo tác động trùng.

### 10.3. Log retention và resnapshot

Nếu connector ngừng quá lâu, vị trí nguồn đã lưu có thể **không còn trong transaction log** vì retention/rotation. Khi ấy không được tự nhảy tới log mới nhất rồi coi pipeline vẫn đầy đủ.

Hệ thống cần:

1. Phát hiện mốc log không còn phục vụ được.
2. Đánh dấu trạng thái **INCOMPLETE/NEEDS_RESNAPSHOT**.
3. Thực hiện snapshot/backfill nhất quán theo cơ chế nguồn hỗ trợ.
4. Đối soát với kết quả hiện tại và phát kết quả mới có version.
5. Chỉ công bố hoàn tất khi phạm vi thay đổi đã được phục hồi đúng.

## 11. CDC với batch, micro-batch, streaming và xử lý phân tán

| Khía cạnh | Batch tăng dần | Micro-batch CDC | Streaming CDC | Xử lý phân tán |
| --- | --- | --- | --- | --- |
| **Đầu vào** | Đoạn log/changelog theo mốc tiến độ | Các đoạn offset theo chu kỳ ngắn | Dòng change liên tục | Nhiều partition/worker |
| **Đơn vị xử lý** | Lô thay đổi | Micro-batch | Từng message hoặc nhóm nhỏ | Khóa và partition |
| **State** | Có thể load từ snapshot/DB | State xuyên các micro-batch | Keyed state lâu dài | State chia shard, cần migration |
| **Ordering** | Theo nguồn và transaction trong lô | Không được đổi thứ tự cùng entity qua lô | Cần xử lý out-of-order/gap | Cùng key phải được điều phối |
| **Checkpoint** | Mốc cuối lô đã commit | Offset + state mỗi micro-batch | Tiến độ liên tục | Snapshot/checkpoint phân vùng |
| **Backpressure** | Giới hạn batch size | Điều chỉnh kích thước/tần suất | Bounded queues, flow control | Điều tiết worker và hot keys |
| **Late events** | Backfill dữ liệu theo kỳ | Mốc đến và event time có thể khác | Watermark/allowed lateness | Đồng bộ window/fan-in |
| **Failure** | Rerun có idempotency | Replay cả hoặc một phần lô | Replay từng đoạn | Rebalance/recovery/shard lỗi |

### 11.1. Batch tăng dần: làm ít việc hơn, nhưng phải có cursor đúng

Với một batch đã chốt từ position A tới B, có thể:

1. Xác nhận phạm vi nguồn/position **(A,B]** theo hợp đồng.
2. Đọc đầy đủ các thay đổi đã commit trong phạm vi.
3. Giải mã và áp dụng theo khóa, tính delta/aggregate.
4. Đối soát tổng số message đầu vào, applied, duplicate, pending và error.
5. Ghi state/sink đã kiểm tra rồi mới đánh dấu đã hoàn thành mốc B.

Nếu có pending gap trong lô, phải quyết định **chặn tiến độ**, **lưu chờ bền vững có thể phát lại**, hay **resnapshot**. Không được đánh dấu toàn bộ `(A,B]` hoàn tất chỉ vì đã đọc hết bytes.

### 11.2. Streaming: thay đổi CSDL và thời gian nghiệp vụ là hai trục

`sourceCommitTime` hoặc thời điểm CDC phát message có thể khác **event time của đơn hàng**. Ví dụ order phát sinh lúc 10:04, nhưng được cập nhật trạng thái lúc 10:08; phép tổng hợp theo cửa sổ `[10:00,10:05)` có thể cần **retract/update** cửa sổ cũ.

Nếu downstream chỉ giữ state theo **processing time**, số liệu có thể thay đổi định nghĩa mà không ai nhận ra. Hợp đồng cần:

- Window theo event time hay processing time.
- Quy tắc rút đóng góp cũ khi một UPDATE làm đổi timestamp/window.
- Watermark/allowed lateness và trạng thái PROVISIONAL/FINAL.
- Cách phát lại khi cửa sổ đã xóa state hoặc được chốt.
- Đường xử lý dữ liệu quá muộn ngoài chính sách.

### 11.3. Phân tán: định tuyến theo khóa nhưng vẫn cần consistency

Với thay đổi cùng `orderId`, một hệ thống thường cố gắng đưa chúng tới **cùng vùng trạng thái** để giữ thứ tự theo entity. Nhưng:

- Nếu dùng partition key là `sku` thay vì `orderId`, một UPDATE đổi SKU có thể đi sang worker khác trước khi state cũ được rút.
- Repartition/rebalance phải di chuyển state và offset tương thích.
- Hai worker cùng ghi một order có thể tạo race; cần cơ chế single-writer, CAS/version hoặc transaction.
- Fan-in aggregate phải chống cộng hai lần partial state sau retry.
- Nếu có transaction cập nhật nhiều order, xử lý riêng từng order chưa chắc bảo toàn **trạng thái chung của cả transaction** ở thời điểm công bố.

## 12. Schema evolution, xóa dữ liệu và các giới hạn CDC

### 12.1. Thay đổi schema

Nguồn có thể thêm trường, đổi kiểu số, đổi tên cột hoặc thay đơn vị từ VND sang đơn vị nhỏ khác. CDC message cần đủ **schema ID/version** để decoder biết diễn giải old/new.

| Thay đổi | Rủi ro | Cách ứng phó |
| --- | --- | --- |
| Thêm cột tùy chọn | Code cũ bỏ qua được hay không? | Quy tắc tương thích và default |
| Đổi tên `order_id` | Khóa state có thể mất | Mapping/version rõ |
| `int` sang `bigint` | Downstream cast/overflow | Kiểm tra kiểu và miền |
| Đổi đơn vị tiền | Sai tổng dù parse hợp lệ | Version hợp đồng và migration |
| Thay khóa chính | Tombstone/rekey sai state | Chính sách rekey và backfill |
| `before` không còn đầy đủ | Không tính được delta trực tiếp | Dùng current state, kiểm chứng và resnapshot nếu cần |

**Không áp dụng schema mới bằng cách tự suy** ý nghĩa của giá trị. Một sự kiện VND nguyên và một sự kiện ở đơn vị xu có thể cộng được về mặt kỹ thuật nhưng sai hoàn toàn về nghiệp vụ.

### 12.2. DELETE và retention ở downstream

DELETE nguồn có thể cần:

- Xóa row khỏi materialized view và rút aggregate.
- Giữ **tombstone/version** một thời gian để chặn replay cũ.
- Xử lý yêu cầu lưu/xóa dữ liệu cá nhân đúng chính sách.
- Loại bỏ key khỏi cache và kết quả join liên quan.

**Đừng dùng DELETE như một “bản ghi amount=0” rồi vẫn đếm nó là một order đang tồn tại.** Nếu yêu cầu tính số order hiện tại, DELETE phải giảm count. Nếu muốn biết tổng doanh thu **đã từng phát sinh**, đó là một metric nghiệp vụ khác; không thể suy trực tiếp từ tổng giá trị của bảng `order_line` hiện tại.

### 12.3. CDC không tự giải quyết privacy và security

Transaction log có thể chứa dữ liệu nhạy cảm, bao gồm old/new values của cột cá nhân. Cần:

- Phân quyền đọc log/replication tối thiểu và quản lý secrets của connector.
- Mã hóa đường truyền, lưu trữ và kênh lỗi/quarantine theo chính sách.
- Chỉ phát những trường downstream thực sự cần; mask/redact dữ liệu phù hợp.
- Xác định thời hạn giữ change log, tombstone, bản sao và snapshot.
- Hạn chế ghi raw CDC payload vào log debug công khai.
- Có cơ chế audit ai đọc, sửa, phát lại và xóa dữ liệu.

## 13. Hiệu năng, điều tiết tải và giám sát

Một luồng CDC có thể theo kịp trung bình nhưng vẫn tụt lại khi nguồn thực hiện **một giao dịch lớn**, backfill nhiều dòng hoặc có khóa rất nóng.

### 13.1. Những nút thắt thường gặp

| Nút thắt | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Log reader chậm | Nguồn giữ log lâu, lag tăng | Tối ưu connector/permission/throughput theo engine |
| Broker hoặc queue đầy | Backpressure, tăng thời gian chờ | Bounded buffer, điều tiết nguồn và khả năng lưu |
| Schema decode tốn CPU | Latency parse tăng | Cache schema/version, tối ưu converter |
| State store chậm | Lookup/upsert p95 cao | Chọn backend, cache, partition, batching có kiểm soát |
| Một `orderId` quá nóng | Một worker xử lý chậm | Bảo toàn thứ tự theo key; đánh giá nguyên nhân hot key |
| Merge aggregate quá nhiều | Fan-in lag, checkpoint nặng | Partial aggregate có hợp đồng và idempotency |
| Sink không đáp ứng | Pending writes, retry tăng | Retry có giới hạn/backoff, circuit breaker, DLQ theo chính sách |
| State/window không xóa | Bộ nhớ/đĩa tăng mãi | TTL/retention phù hợp replay và late-event horizon |

**Backpressure không phải dữ liệu lỗi.** Nó báo hệ thống chưa xử lý kịp tải; không được âm thầm bỏ change events để giữ dashboard trông mới. Nếu rơi vào tình huống phải ngừng tiêu thụ, phải bảo đảm log retention/queue đủ lâu hoặc có chiến lược resnapshot.

### 13.2. Các chỉ số nên thu thập

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `source_log_lag_bytes`, `source_log_lag_seconds` | CDC reader có bắt kịp nguồn không? |
| `broker_consumer_lag` | Processor có bắt kịp message đã phát không? |
| `applied_change_count_by_op` | INSERT/UPDATE/DELETE được áp dụng bao nhiêu? |
| `duplicate_count`, `stale_count` | Replay và dữ liệu cũ có tăng bất thường? |
| `version_gap_count`, `pending_age` | Có thiếu thay đổi/đang chờ quá lâu không? |
| `before_image_mismatch_count` | State có lệch với nguồn hoặc message sai thứ tự không? |
| `schema_decode_error_count` | Schema thay đổi chưa tương thích? |
| `checkpoint_age`, `checkpoint_duration` | Tiến độ an toàn và khả năng phục hồi ra sao? |
| `state_size_bytes`, `active_keys`, `tombstone_count` | Chi phí state và retention |
| `source_to_sink_latency_p95` | Độ trễ từ commit đến công bố |
| `reconciliation_mismatch_count` | Kết quả incremental có còn khớp nguồn không? |
| `resnapshot_required_count` | Có mất log hoặc không thể khôi phục liên tục? |

**Metric phải có cùng phạm vi:** số delivery, số giao dịch CSDL, số dòng bị thay đổi và số order đang tồn tại là các đại lượng khác nhau; không cộng hoặc so sánh chúng trực tiếp nếu chưa chuyển về cùng ngữ nghĩa.

## 14. Kiểm chứng và đối soát

### 14.1. Bất biến phân loại

Trong một đoạn đầu vào mà mỗi delivery được phân loại đúng một trạng thái:

\[
N_{\mathrm{input}}=
N_{\mathrm{applied}}+N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+N_{\mathrm{stale}}+
N_{\mathrm{pending}}+N_{\mathrm{invalid}}
\]

Đây là **bất biến đếm delivery**; nó **không tự bảo đảm** state đã đầy đủ khi có `PENDING`, log gap hoặc snapshot chưa hoàn thành.

### 14.2. Bất biến của materialized view

Với tập state hiện tại có các dòng đang tồn tại:

\[
Aggregate_{\mathrm{incremental}}=
\operatorname{groupSum}(\operatorname{currentRows})
\]

Đây là phép kiểm chứng mạnh vì so sánh:

- Cách **cập nhật delta** theo change stream.
- Cách **tính lại từ materialized state hiện tại**.

Nhưng nếu **cả materialized state lẫn aggregate cùng bị thiếu một change**, hai cách vẫn có thể khớp nhau. Muốn xác nhận **không thiếu thay đổi nguồn**, cần thêm đối soát với **snapshot CSDL nhất quán tại một mốc có thể so sánh**, kiểm tra log position và transaction coverage.

### 14.3. Bộ kiểm thử nên có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Snapshot ban đầu | State downstream khớp ảnh chụp nguồn tại mốc |
| INSERT mới | Tạo row mới và cộng đúng đóng góp |
| UPDATE cùng SKU | Rút old rồi cộng new, không cộng đúp |
| UPDATE đổi SKU | Trừ nhóm cũ, cộng nhóm mới |
| DELETE | Xóa current row, rút đóng góp, giữ version/tombstone theo chính sách |
| Replay cùng version/payload | Không thay state hoặc aggregate |
| Cùng version, khác payload | CONFLICT hoặc xử lý correction có version chính thức |
| Version thấp hơn | STALE, không ghi đè state mới |
| Thiếu version trung gian | PENDING; không nhảy gap trong hợp đồng version liên tiếp |
| Before-image không khớp | Dừng áp dụng/cách ly thay đổi để đối soát |
| Thay đổi sai kiểu/quantity âm | INVALID, giữ dấu vết nguồn |
| Dữ liệu sau DELETE rồi INSERT hợp lệ | Tái tạo theo version mới và chính sách nguồn |
| Crash sau sink commit trước checkpoint | Replay không nhân đôi tác động |
| Log bị xóa trước vị trí checkpoint | Phát hiện NEEDS_RESNAPSHOT, không im lặng bỏ qua |
| Nhiều change trong một transaction | Không công bố trạng thái “final” khi mới có một phần nếu hợp đồng đòi tính nguyên tử |
| Thay đổi schema/unit | Decoder và aggregate theo version mới, không trộn đơn vị |
| Event time đổi sang window khác | Rút đóng góp khỏi window cũ, cộng vào window mới theo lateness policy |
| Retry gây hàng đợi đầy | Backpressure, không đánh rơi change |
| So với snapshot nguồn | Kết quả phải khớp tại cùng mốc/phiên bản dữ liệu |

### 14.4. Một checklist triển khai thực tế

1. Nguồn cung cấp những bảng và loại thay đổi nào? Có bao gồm DELETE?
2. Có cơ chế initial snapshot nhất quán và mốc log liên quan không?
3. Phạm vi đảm bảo thứ tự là **per-key, per-partition hay per-transaction**?
4. `before`/`after` có đầy đủ không; nếu không lấy old row ở đâu?
5. Các change event có thể đến lặp, trễ, sai thứ tự hoặc thiếu không?
6. Key materialized state là gì; primary key thay đổi xử lý ra sao?
7. Những aggregate nào có thể cập nhật bằng delta, những aggregate nào cần recompute?
8. Tiến độ nguồn, state và sink được commit/khôi phục cùng nhau thế nào?
9. Nếu connector mất log do retention, hệ thống phát hiện và resnapshot ra sao?
10. SLO độ trễ, throughput, ngân sách state và backpressure là bao nhiêu?
11. Schema version/đơn vị/currency và dữ liệu nhạy cảm được quản trị thế nào?
12. Chứng cứ nào chứng minh kết quả **incremental** khớp snapshot nguồn cùng mốc?

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều đúng |
| --- | --- |
| “CDC nghĩa là không cần snapshot ban đầu.” | Bảng đã có dữ liệu thường cần bootstrap hoặc một nguồn trạng thái tương đương. |
| “Polling `updated_at > lastSeen` luôn đủ.” | Có thể bỏ sót dữ liệu cùng timestamp, commit muộn và DELETE. |
| “Log position là số version tăng 1 của từng order.” | Không; version trong ví dụ là giả định riêng của ứng dụng. |
| “CDC event là một giao dịch bán mới.” | UPDATE/DELETE là thay đổi trạng thái bảng; không phải mọi message đều cộng doanh thu. |
| “UPDATE chỉ cần cộng số tiền `after`.” | Phải rút đóng góp cũ trước khi thêm đóng góp mới. |
| “DELETE nghĩa là amount bằng 0.” | Phải loại dòng khỏi state, rút aggregate và xét count/tombstone. |
| “Nếu message có NULL thì đó là DELETE.” | Null có thể là dữ liệu cột; phải đọc operation/tombstone đúng giao thức. |
| “Cùng offset ở hai partition là cùng vị trí nguồn.” | Offset có phạm vi partition/stream; không so trực tiếp giữa nguồn khác nhau. |
| “CDC chỉ phát dữ liệu đã commit, nên downstream tự có transaction atomicity.” | Cần xử lý group/transaction boundaries và cách công bố nhất quán. |
| “Checkpoint offset xong là state/sink chắc chắn đúng.” | Phải phối hợp state, offset và idempotency/transaction của sink. |
| “Replay sau restart có thể cộng delta thêm lần nữa.” | Không nếu cần đúng; phải nhận diện replay và tránh tác động trùng. |
| “Mất log cũ thì cứ bắt đầu từ log mới nhất.” | Có thể mất thay đổi; phải resnapshot/đối soát và công bố trạng thái thiếu. |
| “Java Stream API là công cụ đọc WAL/CDC.” | Stream API xử lý collection/stream trong Java, không tự cung cấp CDC connector/checkpoint. |
| “Tổng incremental khớp current state là đủ chứng minh không thiếu thay đổi.” | Cả hai có thể cùng thiếu một update; cần so với nguồn ở mốc nhất quán. |

## 16. Tự kiểm tra

### Câu hỏi

1. Vì sao đọc toàn bộ bảng mỗi phút có thể lãng phí khi chỉ một phần nhỏ dữ liệu thay đổi?
2. Polling theo `updated_at` thường khó phát hiện trường hợp DELETE nào? Vì sao `updated_at > lastSeen` còn có nguy cơ bỏ sót dữ liệu cùng timestamp?
3. Phân biệt **log position**, **broker offset**, **transaction ID**, **entity version** và **event time**.
4. Tại sao cần **snapshot ban đầu** trước khi chỉ đọc nhật ký thay đổi?
5. Nếu UPDATE diễn ra trong khi connector đang quét snapshot, cần điều kiện gì để không mất hoặc tính hai lần thay đổi?
6. Với O-01 đang đóng góp 10.000 VND, UPDATE khiến giá trị mới thành 20.000 VND. Delta đúng là bao nhiêu? Vì sao cộng ngay 20.000 vào tổng cũ là sai?
7. Nếu một UPDATE đổi SKU từ PEN sang BOOK, aggregate cần cập nhật những nhóm nào?
8. Nếu DELETE O-02 có old BOOK 20.000 VND, có được chỉ đánh dấu amount=0 mà vẫn giữ `activeOrders` không đổi không?
9. Bản ghi change mới có version 3 trong khi materialized state chỉ có version 1, và nguồn cam kết version tăng từng đơn vị. Nên xử lý thế nào?
10. Tại sao `STALE` không tự đồng nghĩa với `DUPLICATE`?
11. Nếu sink đã áp dụng delta nhưng processor crash trước checkpoint, có nguy cơ gì khi đọc lại CDC?
12. Khi source đã xóa log ở vị trí checkpoint cũ, hệ thống nên làm gì?
13. Vì sao hai worker có cùng khóa orderId mà không phối hợp state có thể làm materialized view sai?
14. Với 11 delivery của ví dụ có 6 APPLIED và năm ngoại lệ mỗi loại một lần, bất biến đối soát là gì?
15. Vì sao đối soát incremental aggregate với current materialized state **vẫn chưa đủ** để chứng minh không thiếu thay đổi từ nguồn?
16. Khi tính p95 trên bảng thay đổi có DELETE, vì sao không thể chỉ cập nhật một số p95 hiện tại bằng phép cộng/trừ đơn giản?

### Gợi ý trả lời

1. Vì chi phí đọc, truyền, parse và tính lại tỷ lệ thuận dữ liệu toàn bảng thay vì số thay đổi thực sự.
2. Hard delete khiến dòng biến mất; polling bảng hiện tại không thấy hành động xóa. Timestamp cùng giá trị hoặc commit muộn làm điều kiện `>` bỏ sót những dòng chưa đọc.
3. Log position là tiến độ nguồn; broker offset là vị trí message theo partition; transaction ID nhóm thay đổi trong một giao dịch; entity version là quy tắc phiên bản của một khóa; event time là thời điểm nghiệp vụ xảy ra.
4. Vì log từ mốc hiện tại chỉ phản ánh **thay đổi tương lai**, không tự tạo các dòng tồn tại trước đó.
5. Cần snapshot nhất quán gắn với mốc log hoặc buffer/reconcile theo giao thức của connector, cùng idempotency để tránh apply lặp.
6. **+10.000 VND**: trừ 10.000 cũ rồi thêm 20.000 mới. Nếu chỉ cộng after, dòng cũ vẫn được tính.
7. **Cả PEN và BOOK**: trừ đóng góp cũ khỏi PEN, cộng đóng góp mới vào BOOK, kiểm tra count/units liên quan.
8. **Không.** DELETE loại row khỏi materialized state, rút đóng góp và giảm active count theo hợp đồng.
9. Đặt **PENDING/VERSION_GAP**, đợi/replay version 2 hoặc khôi phục state thích hợp; không tự nhảy qua gap.
10. STALE chỉ cho biết version cũ hơn state; không chứng minh payload cũ giống một event từng xử lý khi không giữ lịch sử đầy đủ.
11. **Replay có thể áp dụng delta lần hai**; cần checkpoint state/offset và sink idempotent hoặc transaction.
12. Báo **NEEDS_RESNAPSHOT**, backfill/đối soát ở mốc nguồn mới hợp lệ thay vì tự bắt đầu ở log gần nhất.
13. Vì hai worker có thể dùng hai phiên bản row khác nhau, áp dụng UPDATE/DELETE sai thứ tự và ghi chồng kết quả. Cần key routing hoặc concurrency control.
14. **11 = 6 APPLIED + 1 DUPLICATE + 1 CONFLICT + 1 STALE + 1 PENDING + 1 INVALID**.
15. Cả state và aggregate đều có thể thiếu cùng thay đổi. Phải đối chiếu thêm với **snapshot nguồn nhất quán và vị trí log**.
16. Vì phân vị phụ thuộc thứ hạng/phân bố toàn tập; xóa giá trị có thể thay đổi nhiều hạng. Cần state hỗ trợ deletion/retraction hoặc tái tính.

## Ghi nhớ

- **CDC giúp đọc các thay đổi đã commit**, thường dựa trên transaction log, nhưng phải hiểu đặc điểm và khả năng của từng nguồn.
- **Snapshot ban đầu và log handoff phải nhất quán**; nếu không, các thay đổi ở ranh giới có thể bị mất hoặc áp dụng sai.
- **INSERT, UPDATE và DELETE có ngữ nghĩa khác nhau**. UPDATE cần rút old và thêm new; DELETE phải rút đóng góp cũ.
- **Change envelope cần khóa, thao tác, before/after hoặc state tương đương, vị trí nguồn, transaction context và schema version** để truy vết.
- **Log position không phải entity version**; thứ tự, gap và replay cần quy tắc riêng theo phạm vi nguồn/partition.
- **Changelog, state, checkpoint và sink phải phối hợp** để tránh mất/nhân đôi tác động khi retry hoặc crash.
- **Java Collections và Stream API** phù hợp để minh họa materialized view và incremental aggregate, nhưng không tự cung cấp khả năng đọc log, watermark, backpressure hoặc exactly-once.
- Trong **batch, streaming và xử lý phân tán**, phải xét retention, resnapshot, late events, transaction atomicity, schema changes, hot keys và đối soát.

Trong **DATA_PROCESSING**, xử lý tăng dần không chỉ là “đọc ít dữ liệu hơn”. Một pipeline đúng phải tái hiện được **trạng thái hiện tại của nguồn từ snapshot và chuỗi thay đổi**, sau đó duy trì chính xác các phép **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** khi dữ liệu được thêm, sửa hoặc xóa.
