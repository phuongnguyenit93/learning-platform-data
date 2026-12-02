# Đọc explain để phát hiện quét collection hoặc sắp xếp tốn tài nguyên

## 1. Vì sao truy vấn trả đúng vẫn có thể gây nghẽn hệ thống?

Một endpoint Java trả đúng 20 đơn hàng mới nhất nhưng mất 2 giây khi dữ liệu tăng lên hàng triệu document. Cùng một API chạy nhanh trên môi trường phát triển với vài trăm đơn. Nguyên nhân có thể không nằm ở Java, mà ở cách MongoDB **tìm document, lọc, sắp xếp và giới hạn kết quả**.

Hãy xét nhu cầu:

> Lấy 20 đơn hàng đã thanh toán mới nhất của tenant `T-01`, sắp xếp theo thời điểm tạo giảm dần; nếu trùng thời điểm, sắp theo `_id` giảm dần.

Truy vấn có vẻ đơn giản:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20)
~~~

Nếu không có đường truy cập phù hợp, MongoDB có thể phải xem rất nhiều document rồi thực hiện `SORT` trước khi trả 20 kết quả. **`limit(20)` không bảo đảm server chỉ đọc 20 document**: để biết 20 đơn mới nhất, nó vẫn phải tìm những ứng viên phù hợp và xác định thứ tự.

Công cụ giúp nhìn thấy đường thực thi là **`explain`**. Nó trả thông tin về **kế hoạch truy vấn** và, với verbosity phù hợp, **thống kê thực thi**. Người học cần nhận ra:

- Khi nào `COLLSCAN` là dấu hiệu đang quét collection thay vì sử dụng chỉ mục có ích.
- Khi nào `IXSCAN` vẫn đọc quá nhiều khóa, hoặc `FETCH` phải lấy rất nhiều document để lọc.
- Khi nào `SORT` tiêu tốn bộ nhớ, CPU hoặc tràn ra đĩa, dù kết quả chỉ có một trang nhỏ.
- Cách thiết kế **compound index** theo filter, sort, range và cách phân trang.
- Cách kiểm chứng thay đổi bằng dữ liệu và workload thực, thay vì chỉ thấy chữ `IXSCAN` rồi kết luận đã tối ưu.

Bài thuộc chương **Truy vấn MongoDB** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module tìm hiểu cách ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Chủ đề này tập trung vào **truy vấn MongoDB qua Java Sync Driver và mongosh**; các nguyên tắc đo truy vấn và hạn chế của read model vẫn có ích khi ứng dụng đồng thời sử dụng Redis cache, Cassandra timeline hoặc Neo4j graph.

## 2. Dữ liệu và workload mẫu cần có trước khi chạy explain

Giả sử collection `orders` lưu document dạng:

~~~javascript
{
  _id: "O-1024",
  tenantId: "T-01",
  customerId: "C-71",
  status: "PAID",
  createdAt: ISODate("2026-11-20T09:00:00Z"),
  totalAmount: NumberDecimal("125000.00"),
  shippingAddress: {
    city: "Hà Nội",
    district: "Ba Đình"
  },
  items: [
    { sku: "BOOK-01", quantity: 2 },
    { sku: "PEN-07", quantity: 1 }
  ]
}
~~~

Đây là cú pháp **MongoDB shell minh họa**; `ISODate` và `NumberDecimal` không phải JSON tiêu chuẩn. Trong Java, cần dùng các kiểu BSON tương ứng như `Date`, `Decimal128` hoặc codec đã cấu hình.

Có ít nhất ba kiểu truy vấn thường gặp:

| Query shape | Câu hỏi nghiệp vụ | Vấn đề cần quan sát |
|---|---|---|
| **Q1: Danh sách đơn** | `tenantId + status`, sort `createdAt DESC, _id DESC`, limit 20 | Có `COLLSCAN` hoặc `SORT` không? |
| **Q2: Đơn theo khách** | `tenantId + customerId`, sort `createdAt DESC` | Có dùng đúng prefix của compound index? |
| **Q3: Tìm theo dòng hàng** | `tenantId`, một item có `sku` và `quantity` phù hợp | Có cần `$elemMatch` và multikey index không? |

Để đánh giá hiệu năng, ghi lại tối thiểu:

1. Tổng số document và phân bố theo tenant, trạng thái, thời gian.
2. Tỷ lệ `PAID`, `PENDING`, `CANCELLED`; các tenant lớn/nhỏ có lệch tải không.
3. Kích thước trung bình/p95 của document, đặc biệt mảng `items`.
4. Số lượng index hiện có, kích thước index và mức đọc/ghi.
5. SLO API, ví dụ p95 dưới 100 ms và p99 dưới 250 ms **theo một môi trường được định nghĩa**.

Không có những điều này, một kế hoạch thực thi lấy từ collection 10 document dễ bị diễn giải sai. MongoDB có thể hợp lý khi chọn quét collection nhỏ.

## 3. Các mức explain: xem kế hoạch hay thực thi?

Trong **mongosh**, có thể dùng ba verbosity phổ biến:

~~~javascript
// Chỉ xem cách bộ tối ưu dự định thực hiện.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("queryPlanner")

// Thực thi trong chế độ explain và báo thống kê.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats")

// Thêm thông tin về các phương án cạnh tranh khi có.
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("allPlansExecution")
~~~

| Verbosity | Mục đích chính | Điểm cần hiểu |
|---|---|---|
| `queryPlanner` | Xem kế hoạch thắng, các kế hoạch bị loại và thông tin optimizer | Không cung cấp thống kê thực thi đầy đủ như `executionStats` |
| `executionStats` | Xem lượng work thực tế: kết quả, số khóa và document đã xét, các stage | Có chi phí thực thi; không phải lệnh “miễn phí” trên dữ liệu lớn |
| `allPlansExecution` | Bổ sung thống kê về giai đoạn đánh giá các kế hoạch ứng viên nếu khả dụng | Không có nghĩa mọi kế hoạch đều được chạy tới hết; dữ liệu tùy planner/engine |

**Đừng chạy `executionStats` trên truy vấn có thể quét khối lượng rất lớn ở production mà không cân nhắc tải.** Nó thực hiện công việc truy vấn để lấy số liệu và có thể làm tăng CPU/I/O. Bắt đầu bằng `queryPlanner` hoặc trên môi trường thử nghiệm, sau đó đo có kiểm soát.

MongoDB có các cơ chế và định dạng kế hoạch thay đổi theo phiên bản, bao gồm **classic execution engine** và **slot-based execution engine (SBE)**. `winningPlan` có thể chứa cây `stage` truyền thống hoặc `queryPlan` cùng dữ liệu về `slotBasedPlan`. Đừng viết trình phân tích phụ thuộc cứng vào duy nhất một đường dẫn JSON khi chưa biết phiên bản.

## 4. Đọc kết quả explain theo một thứ tự nhất quán

Kết quả explain có thể dài hàng trăm dòng. Một phương pháp thực dụng:

1. **Xác nhận query shape**: filter, sort, projection, limit, collation và các tùy chọn có đúng ý định không?
2. **Tìm winning plan**: có `COLLSCAN`, `IXSCAN`, `FETCH`, `SORT`, `LIMIT` hoặc stage của aggregation không?
3. **Xác định index**: `indexName`, `keyPattern`, `indexBounds` và các điều kiện sử dụng.
4. **Đọc execution statistics**: `nReturned`, `totalKeysExamined`, `totalDocsExamined`, `executionTimeMillis`.
5. **Kiểm tra stage tốn tài nguyên**: sort, scan, fetch, spill, nhiều candidate bị loại, lượng intermediate rows.
6. **So sánh kỳ vọng và thực tế**: API trả 20 record nhưng xét 300.000 document là tín hiệu khác với trả 20 và xét 20.

Một output **giản lược để học**, không phải kết quả chính xác từ server:

~~~json
{
  "queryPlanner": {
    "winningPlan": {
      "stage": "SORT",
      "inputStage": {
        "stage": "COLLSCAN"
      }
    }
  },
  "executionStats": {
    "nReturned": 20,
    "executionTimeMillis": 180,
    "totalKeysExamined": 0,
    "totalDocsExamined": 300000
  }
}
~~~

Kết luận có căn cứ từ ví dụ **giả lập**: truy vấn đã quét 300.000 document, không xét khóa index nào, có stage sắp xếp và chỉ trả 20 document. Chúng ta nên kiểm tra đường truy cập và sort trước khi xem lỗi ở bộ mapper Java.

### 4.1. Những con số cơ bản có nghĩa gì?

| Trường | Đọc như thế nào | Không nên suy ra |
|---|---|---|
| `nReturned` | Số document/row đầu ra trong phạm vi thống kê tương ứng | Database chỉ đọc đúng số này |
| `totalKeysExamined` | Số khóa index đã xem xét trong quá trình thực thi | Chỉ số này càng nhỏ càng tốt trong mọi query |
| `totalDocsExamined` | Số document đã xét/đọc tại các bước thực thi liên quan | Bằng số document **duy nhất** trong mọi trường hợp |
| `executionTimeMillis` | Thời gian server báo cho lần chạy explain tương ứng | Bằng latency p95/p99 mà người dùng trải nghiệm |
| `indexName` | Index được stage scan sử dụng | Index chắc chắn là tối ưu |
| `indexBounds` | Phạm vi index được duyệt | Mọi predicate đều đã được xử lý trong index |

`totalDocsExamined` và `totalKeysExamined` có thể bao gồm công việc lặp/đọc lại tùy kế hoạch. Không xem các tỷ lệ là phép chứng minh toán học tuyệt đối; chúng là **tín hiệu** để điều tra.

### 4.2. `keysExamined` lớn và `docsExamined` lớn nói lên hai việc khác nhau

Giả sử cùng trả 20 đơn:

- `keysExamined=50, docsExamined=20`: index thu hẹp khá tốt, có thể cần lấy 20 document.
- `keysExamined=200000, docsExamined=20`: index duyệt quá rộng rồi lọc ở index, dù ít document được lấy.
- `keysExamined=200000, docsExamined=150000`: vừa duyệt nhiều index entries vừa fetch nhiều document, có thể do index không phù hợp hoặc predicate chỉ được đánh giá sau `FETCH`.
- `keysExamined=0, docsExamined=500000`: dấu hiệu quét collection nếu kế hoạch chứa `COLLSCAN`.

Cần xem **điều kiện lọc, phân bố và kế hoạch thực tế**. Một collection nhỏ có thể quét nhanh hơn đi qua index và đọc ngẫu nhiên nhiều document; không phải mọi `COLLSCAN` đều là lỗi.

## 5. Phát hiện `COLLSCAN`: quét collection thay vì truy cập chọn lọc

### 5.1. `COLLSCAN` là gì?

`COLLSCAN` là stage duyệt các document của collection theo kế hoạch thực thi. Nó không sử dụng một index scan để thu hẹp tập ứng viên theo predicate tương ứng.

Ví dụ:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).explain("executionStats")
~~~

Nếu chưa có index phục vụ filter, một kế hoạch có thể là:

~~~text
COLLSCAN -> FILTER tenantId/status -> RETURN
~~~

Trong workload multi-tenant, quét cả collection chỉ để tìm đơn của một tenant có thể gây tốn CPU, I/O và làm ảnh hưởng các tenant khác. Nhưng với collection rất nhỏ hoặc query cần đọc gần như toàn bộ document, `COLLSCAN` có thể là lựa chọn hợp lý.

### 5.2. Phân biệt “có index” với “index giúp được query”

Ngay cả khi `orders` có index trên `customerId`, truy vấn lọc `tenantId` và `status` có thể không hưởng lợi. **Index không phải một danh sách trường mà bất kỳ truy vấn nào cũng tự sử dụng**; compound index có cấu trúc khóa và quy tắc prefix/sắp xếp cụ thể.

Ví dụ index:

~~~javascript
db.orders.createIndex(
  { customerId: 1, createdAt: -1 },
  { name: "idx_customer_created" }
)
~~~

Query `tenantId + status` không có ràng buộc trên `customerId` nên index trên không tự trở thành đường truy cập phù hợp. Bộ tối ưu có thể chọn `COLLSCAN` hoặc một index khác.

### 5.3. Cách điều tra COLLSCAN

Hãy hỏi:

1. Predicate có thể dùng index không, hay đang dùng phép tính/regex/kiểu dữ liệu không phù hợp?
2. Có index với **prefix phù hợp** không?
3. Query có thêm collation khác với index không?
4. Có `$or` chứa nhánh không có đường index tốt, hoặc filter tùy chọn quá rộng?
5. Có `$ne`, `$nin` hay điều kiện độ chọn lọc thấp khiến quét index còn đắt hơn quét collection không?
6. Collection nhỏ đến mức quét toàn bộ là hợp lý?
7. Index có bị `hidden`, không tồn tại ở môi trường đang đo hoặc mới thay đổi không?

Đừng “sửa” bằng `hint()` vĩnh viễn trước khi hiểu dữ liệu. Hint có thể làm một query nhanh hơn ở tenant này nhưng chậm hơn ở tenant khác, hoặc buộc dùng index tồi sau khi phân bố dữ liệu thay đổi.

## 6. Phân biệt `IXSCAN`, `FETCH` và query đã được index hỗ trợ

Khi dùng index, explain có thể cho cây:

~~~text
LIMIT
  FETCH
    IXSCAN (idx_tenant_status_created_id)
~~~

`IXSCAN` duyệt các mục index; `FETCH` lấy document nguồn khi cần kiểm tra điều kiện hoặc lấy field không có trong index. Cây stage thực tế thay đổi theo phiên bản, nhưng ý nghĩa phân tích gần tương tự.

### 6.1. `FETCH` không mặc định là vấn đề

Nếu API trả 20 đơn đầy đủ gồm shipping address và items, việc lấy 20 document sau khi index tìm được 20 ứng viên là hợp lý. Vấn đề xuất hiện khi `IXSCAN` tìm quá nhiều ứng viên rồi `FETCH` hàng trăm nghìn document chỉ để cuối cùng trả 20.

**Đánh giá theo tỷ lệ công việc, không theo sự xuất hiện của một tên stage.** Với truy vấn cần thông tin không nằm trong index, `FETCH` thường là cần thiết.

### 6.2. Index bounds có hẹp hay không?

Với:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
~~~

và filter `tenantId="T-01"`, `status="PAID"`, các trường đầu có thể tạo khoảng index theo những **giá trị bằng nhau**, giúp tìm đúng vùng dữ liệu trước khi đọc theo thời gian.

Ngược lại, nếu query chỉ lọc `status="PAID"` mà **không có tenantId**, index trên có thể không phải lựa chọn hiệu quả. Trong hệ đa tenant, bỏ `tenantId` còn có thể gây lỗi cách ly dữ liệu, nên index và điều kiện truy cập phải phản ánh **authorization boundary**.

### 6.3. Một `IXSCAN` vẫn có thể duyệt rất rộng

Ví dụ query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  totalAmount: { $gte: NumberDecimal("100000.00") }
})
~~~

Nếu chỉ có index `{tenantId:1, createdAt:-1}`, MongoDB có thể dùng index này để thu hẹp tenant rồi phải xem rất nhiều document để lọc `totalAmount`. Index đang được dùng nhưng **không tối ưu theo predicate chính**.

Đọc `indexBounds` và so `totalKeysExamined`, `totalDocsExamined`, `nReturned` để biết index có thu hẹp đủ hay không.

## 7. Phát hiện `SORT`: khi database phải tự sắp xếp ứng viên

### 7.1. Sắp xếp bằng index so với sắp xếp sau khi đọc

Hai đường thực thi phổ biến:

~~~mermaid
flowchart TD
    Q["Filter tenantId, status; sort createdAt DESC"] --> A{"Index có cung cấp thứ tự cần thiết?"}
    A -- "Có" --> I["IXSCAN theo thứ tự index"]
    I --> F["FETCH khi cần"]
    F --> L["LIMIT 20"]
    A -- "Không" --> S["Scan ứng viên"]
    S --> B["SORT / blocking sort"]
    B --> K["LIMIT 20"]
~~~

Với index đúng thứ tự, MongoDB có thể lấy các ứng viên theo thứ tự mong muốn và dừng sau khi đủ kết quả, trong các điều kiện phù hợp. Nếu không có index cung cấp thứ tự, server có thể phải **thu thập và so sánh nhiều ứng viên**.

`SORT` trong explain là một tín hiệu cần quan sát, nhưng không có nghĩa lúc nào cũng xấu. Sắp 30 document có thể rất rẻ; sắp 1 triệu document lớn dưới tải cao có thể làm tăng latency, memory pressure và I/O.

### 7.2. Vì sao `limit(20)` không loại bỏ mọi chi phí?

Một bộ thực thi có thể tối ưu sort + limit để chỉ giữ các ứng viên tốt nhất (top-k) trong bộ nhớ, thay vì lưu tất cả kết quả đã sắp. Tuy nhiên **vẫn có thể phải xét rất nhiều ứng viên** để biết 20 phần tử dẫn đầu. Vì vậy hãy đo:

- Số ứng viên trước sort.
- `totalKeysExamined` và `totalDocsExamined`.
- Dấu hiệu sort stage và memory/spill do server báo.
- Latency p95/p99, nhất là khi nhiều query cùng sort.

**Đừng chỉ nhìn `nReturned=20` rồi kết luận sort ít tốn tài nguyên.**

### 7.3. Memory và spill-to-disk

Các sort/aggregation có thể dùng bộ nhớ và, tùy phiên bản, cấu hình, tùy chọn và loại stage, có thể ghi dữ liệu tạm ra đĩa khi vượt ngưỡng. Trong một số phiên bản MongoDB, cơ chế mặc định dùng đĩa cho stage vượt ngưỡng đã thay đổi; hãy kiểm tra phiên bản và chính sách `allowDiskUse`.

Trong explain/diagnostics, có thể thấy thông tin như **`usedDisk`, `spills`, `spilledBytes` hoặc chỉ số bộ nhớ liên quan**, tùy engine/stage/version. Không giả định chúng luôn xuất hiện cùng một tên trường ở mọi server.

**Cho phép spill không làm truy vấn trở nên tối ưu.** Spill có thể tránh lỗi vượt giới hạn bộ nhớ trong vài trường hợp, nhưng đổi bằng I/O đĩa và tail latency. Trước khi tăng memory hoặc bật disk use, hãy xét index, filter, projection, limit và thứ tự pipeline.

## 8. Compound index cho equality, sort và range

### 8.1. Index đúng cho Q1

Với query danh sách đơn:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20)
~~~

Ứng viên phù hợp:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    status: 1,
    createdAt: -1,
    _id: -1
  },
  { name: "idx_tenant_status_created_id" }
)
~~~

**Giải thích:**

1. `tenantId` và `status` được lọc bằng equality, tạo tiền tố hẹp cho query shape này.
2. `createdAt` và `_id` theo thứ tự giảm dần hỗ trợ sort với điều kiện tiền tố phù hợp.
3. `_id` làm khóa sắp xếp phụ, giúp thứ tự **xác định khi createdAt trùng**.
4. Query có thể tránh một `SORT` riêng nếu planner chọn đường index cung cấp đúng thứ tự.

Đây là index **ứng viên**, không phải bảo đảm tự động sẽ thắng mọi kế hoạch. Kiểm chứng bằng `explain("executionStats")`, phân bố dữ liệu và latency dưới tải.

### 8.2. Quy tắc ESR là hướng dẫn, không phải phép toán cố định

Một mẹo thiết kế index phổ biến là nghĩ theo **Equality – Sort – Range (ESR)**:

- **Equality:** các trường lọc bằng nhau thường ở đầu.
- **Sort:** các trường dùng để sắp xếp, khi index có thể cung cấp thứ tự mong muốn.
- **Range:** điều kiện phạm vi trên một trường, có thể hạn chế cách dùng các trường index phía sau.

Ví dụ query:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID",
  totalAmount: { $gte: NumberDecimal("100000.00") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

Hai ứng viên:

~~~javascript
// Ưu tiên đọc theo thứ tự thời gian, sau đó lọc ngưỡng tiền.
db.orders.createIndex({
  tenantId: 1, status: 1,
  createdAt: -1, _id: -1,
  totalAmount: 1
})

// Ưu tiên giới hạn giá trị tiền trước; có thể phát sinh sort.
db.orders.createIndex({
  tenantId: 1, status: 1,
  totalAmount: 1,
  createdAt: -1, _id: -1
})
~~~

Nếu ngưỡng tiền **rất chọn lọc**, đọc ít ứng viên rồi sort có thể rẻ. Nếu ngưỡng tiền **ít chọn lọc** và người dùng chỉ cần 20 đơn mới nhất, index ưu tiên sort có thể tốt hơn. **Không tạo cả hai index ở production chỉ vì có thể**; đo workload, chi phí index và tỷ lệ read/write trước khi quyết định.

### 8.3. Đảo chiều index và tiền tố equality

MongoDB có thể quét một index theo chiều ngược trong một số cấu hình sort tương thích. Vì vậy không nhất thiết cần hai index chỉ để phục vụ cả thứ tự tăng và giảm của cùng tập trường. Tuy nhiên **sort nhiều trường với hướng hỗn hợp** cần đánh giá thứ tự/hướng tương ứng; không mặc định mọi tổ hợp tăng–giảm được một index đáp ứng.

Một sort có thêm field không nằm đúng vị trí phù hợp trong index có thể yêu cầu stage sort, dù những field đầu đã được index.

## 9. Đọc explain trước và sau khi tạo index

Giả sử kiểm tra Q1 trên một bộ dữ liệu **giả lập** nhiều đơn:

| Chỉ số | Trước: không có index phục vụ | Sau: index ứng viên phù hợp |
|---|---:|---:|
| `nReturned` | 20 | 20 |
| `totalKeysExamined` | 0 | 20 |
| `totalDocsExamined` | 600.000 | 20 |
| Stage đáng chú ý | `COLLSCAN`, `SORT` | `IXSCAN`, `FETCH`, `LIMIT` |
| `executionTimeMillis` | 240 | 5 |

**Tất cả số trong bảng là số minh họa, không phải benchmark đã chạy**. Ở dữ liệu thật, index scan có thể xét nhiều hơn 20 khóa, cache có thể làm lần đo sau nhanh hơn, hoặc bộ tối ưu có thể chọn kế hoạch khác.

### 9.1. Quy trình đo A/B tối thiểu

1. Lưu lại query shape và các tham số **đại diện**; không log tenant/customer IDs nhạy cảm.
2. Chạy `explain("queryPlanner")`, sau đó `executionStats` có kiểm soát.
3. Ghi lại winning plan, index name, keys/docs examined, nReturned, sort/spill, server version.
4. Tạo index ứng viên bằng quy trình migration được phê duyệt trong môi trường thử nghiệm hoặc rollout phù hợp.
5. Chạy lại **cùng query và cùng phân bố dữ liệu**, kiểm tra kết quả đúng bằng nhau.
6. Đo p50/p95/p99 và tài nguyên dưới tải cùng mức, không chỉ một lần `explain`.
7. Đánh giá **chi phí ghi và dung lượng index** sau thay đổi; index tối ưu đọc có thể làm chậm ghi.

### 9.2. Explain không phải benchmark toàn hệ thống

Lệnh `explain` có mục đích phân tích đường truy cập. Nó có các hành vi khác với query thông thường, bao gồm tương tác với plan cache không giống mọi lần chạy sản xuất. `executionTimeMillis` là **một quan sát ở phía server** dưới điều kiện đo đó; không cộng đủ thời gian network, deserialize BSON, wait pool, application mapping và queueing.

Nếu API chậm 300 ms nhưng explain nhanh 5 ms, hãy kiểm tra **connection pool, read preference, payload, Java codec, TLS/network, nhiều câu truy vấn trong một request và cache**. Đừng sửa index khi truy vấn thực tế đã hiệu quả.

## 10. Covered query: khi không phải lấy cả document

Một query được **index bao phủ** (*covered query*) khi MongoDB có thể đáp ứng các trường cần đọc/trả về bằng index mà không fetch document, trong những điều kiện cho phép.

Giả sử API chỉ trả `tenantId`, `status` và `createdAt`:

~~~javascript
db.orders.find(
  { tenantId: "T-01", status: "PAID" },
  { _id: 0, tenantId: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(20)
~~~

Với index phù hợp:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
})
~~~

Đây là **ứng viên** để lọc, sắp xếp và trả các field mà không cần document đầy đủ. Trong explain, `totalDocsExamined=0` là tín hiệu mạnh cho kế hoạch không phải lấy document, nhưng vẫn phải xét các điều kiện về index, multikey và projection cụ thể.

**Cẩn thận với `_id`:** MongoDB trả `_id` mặc định trong nhiều phép projection. Nếu index không chứa `_id`, một projection vô tình trả `_id` có thể làm query không còn được bao phủ. Khi API cần `_id`, chọn index/projection phù hợp thay vì bỏ ID trái với hợp đồng.

### 10.1. Covered không luôn thắng việc trả document

Nếu API cần address và items, bạn có thể phải `FETCH` document. Cố đưa **mọi field payload** vào index thường phản tác dụng: index phình to, cập nhật nặng, mảng đa trị làm phức tạp và không thể bảo đảm cover mọi kiểu truy vấn.

Đối với màn hình tóm tắt, một **read DTO/projection nhỏ** hợp lý hơn việc deserialize POJO đơn hàng đầy đủ. Nếu dùng `MongoCollection<OrderDoc>` và projection thiếu field, **không dùng POJO partial để replace toàn bộ document**, vì các trường còn lại có thể bị xóa/ghi sai.

## 11. Phân trang: `skip` lớn và sort không ổn định

Ví dụ:

~~~javascript
db.orders.find({ tenantId: "T-01", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(100000)
  .limit(20)
~~~

Ngay cả khi index hỗ trợ sort, việc bỏ qua 100.000 kết quả vẫn có thể đòi duyệt một số lượng lớn index entries. Với trang sâu, **keyset pagination** thường phù hợp hơn offset pagination.

### 11.1. Keyset cho sort giảm dần theo hai trường

Giả sử phần tử cuối trang trước có:

~~~javascript
{
  createdAt: ISODate("2026-11-20T09:00:00Z"),
  _id: "O-1024"
}
~~~

Query trang tiếp theo:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-20T09:00:00Z") } },
    {
      createdAt: ISODate("2026-11-20T09:00:00Z"),
      _id: { $lt: "O-1024" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

Điều kiện tương ứng với thứ tự giảm dần: lấy các bản ghi có thời gian **cũ hơn**, hoặc cùng thời gian nhưng ID **nhỏ hơn** theo thứ tự so sánh của kiểu `_id`.

**Tiền đề:** mọi `_id` phải có kiểu và collation phù hợp với thứ tự dùng để phân trang. Nếu `_id` là `ObjectId`, cursor token phải mang đúng kiểu, không đổi thành String hex rồi so sánh khác kiểu.

### 11.2. Keyset không phải snapshot bất biến

Khi có đơn mới hoặc thay đổi trạng thái giữa hai request, danh sách có thể thay đổi. Keyset giúp tránh chi phí offset lớn và mang thứ tự xác định, **không tự đóng băng một snapshot nhất quán qua nhiều HTTP request**. Nếu nghiệp vụ cần danh sách không thay đổi xuyên nhiều trang, phải định nghĩa thêm snapshot/version/time boundary với bảo đảm phù hợp.

Hãy đo explain của **trang đầu, trang sâu và các trường hợp trùng createdAt**. Dùng index theo filter + sort tương ứng; `$or` có thể làm kế hoạch phức tạp hơn, cần xem thực tế.

## 12. Explain cho aggregation pipeline: đọc nhiều hơn cây find

Aggregation có thể gồm `$match`, `$project`, `$sort`, `$limit`, `$group`, `$unwind`, `$lookup`. Không phải stage nào cũng tương đương một phép truy vấn index.

Ví dụ:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01", status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 },
  { $project: {
      _id: 1,
      status: 1,
      createdAt: 1,
      customerId: 1
  } }
]).explain("executionStats")
~~~

Nếu pipeline bắt đầu bằng `$match` và `$sort` tương thích, MongoDB có thể đẩy các thao tác xuống đường truy cập index theo quy tắc optimizer. Tuy nhiên, **thứ tự stage và các biến đổi ở giữa** ảnh hưởng khả năng tận dụng index.

### 12.1. `$unwind` và `$group` có thể làm tăng lượng dữ liệu trung gian

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01" } },
  { $unwind: "$items" },
  { $group: {
      _id: "$items.sku",
      totalQuantity: { $sum: "$items.quantity" }
  } },
  { $sort: { totalQuantity: -1 } },
  { $limit: 10 }
]).explain("executionStats")
~~~

Ở đây `$sort` sắp trên **giá trị tổng hợp mới tạo `totalQuantity`**, không phải một field đã tồn tại trong index `orders`. Vì vậy không thể chỉ tạo index trên `items.quantity` rồi mặc định loại được sort sau `$group`.

Nếu một tenant có 500.000 đơn, mỗi đơn 10 item, `$unwind` có thể tạo nhiều triệu phần tử trung gian. Cần kiểm tra lượng input/output qua các stage, bộ nhớ, spill và latency; nếu query phục vụ dashboard thường xuyên, cân nhắc **read model tổng hợp** cập nhật có quy tắc rõ.

### 12.2. Các dạng explain aggregation thay đổi theo optimizer

Kế hoạch có thể nằm trong `stages` (ví dụ một stage `$cursor`) hoặc phần `queryPlanner` ở cấp khác tùy pipeline và phiên bản. Một số stage có thể được optimizer **gộp, đẩy hoặc sắp lại** khi hợp lệ. Vì thế:

- Không giả định output luôn chứa `stages[0].$cursor.queryPlanner.winningPlan`.
- Đọc **tên stage và số liệu thực** thay vì chỉ dựa vào thứ tự JSON.
- Xác minh `$match` có được đẩy xuống trước các biến đổi tốn công khi điều kiện cho phép.
- Đừng thêm `$project` sớm một cách máy móc; optimizer có thể tự tối ưu field pruning. Đo sự khác biệt.

## 13. Multikey index: array có thể làm tăng chi phí quét

MongoDB có **multikey index** để index các giá trị của trường array. Một document có nhiều phần tử có thể tạo nhiều entries, ảnh hưởng footprint và scan cost.

Ví dụ nghiệp vụ: tìm đơn có **một item** mã `BOOK-01` và `quantity >= 2`.

~~~javascript
db.orders.find({
  tenantId: "T-01",
  items: {
    $elemMatch: {
      sku: "BOOK-01",
      quantity: { $gte: 2 }
    }
  }
}).limit(20)
~~~

Nếu viết hai điều kiện `"items.sku"="BOOK-01"` và `"items.quantity">=2` độc lập, MongoDB có thể khớp ở **hai item khác nhau**. **Một chỉ mục tốt không sửa lỗi logic đó.**

Ứng viên index:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  "items.sku": 1,
  "items.quantity": 1
})
~~~

Đây là ví dụ compound multikey index trên các trường của **cùng mảng document `items`**, với những giới hạn multikey tương ứng. Đọc `indexBounds`, xem việc kết hợp các điều kiện của `$elemMatch` và tỷ lệ `keysExamined/docsExamined`. Không tùy tiện ghép các trường thuộc **hai mảng độc lập** vào một compound multikey index; MongoDB có các ràng buộc với parallel arrays.

### 13.1. Khi sort với mảng phức tạp

Sort trên trường array/multikey có semantics khác sort scalar: MongoDB có thể chọn giá trị phần tử dùng làm sort key tùy chiều và query, đồng thời có điều kiện để tránh `SORT`. Đừng giả định “đã index `items.sku` thì sort theo SKU luôn rẻ và đúng nghiệp vụ”.

Nếu ứng dụng cần hiển thị **dòng hàng** theo SKU và phân trang trên mỗi dòng, có thể phù hợp hơn khi mô hình thành collection dòng hàng hoặc một read model riêng, thay vì dùng sort document chứa array rồi suy ra thứ tự của phần tử.

## 14. Partial index, optional fields, collation và bộ lọc khó tối ưu

### 14.1. Partial index cho tập con thường truy vấn

Giả sử 10% đơn ở trạng thái `PAID`, và phần lớn query báo cáo chỉ xem trạng thái này. Một partial index có thể giảm dữ liệu được index:

~~~javascript
db.orders.createIndex(
  {
    tenantId: 1,
    createdAt: -1,
    _id: -1
  },
  {
    name: "idx_paid_tenant_created",
    partialFilterExpression: { status: "PAID" }
  }
)
~~~

Query `{tenantId:"T-01", status:"PAID"}` có thể đủ điều kiện dùng index này, vì filter **bao hàm điều kiện của partial index**. Query không có `status:"PAID"` không được mặc định dùng index nếu như vậy có nguy cơ bỏ sót document.

**Partial index và unique/TTL/sparse index có semantics riêng**; lựa chọn phải dựa trên yêu cầu đọc, cập nhật và khả năng truy vấn đối với document thiếu trường.

### 14.2. `null`, absent và bộ lọc phủ định

Các trường tùy chọn dễ làm selectivity khó đo:

~~~javascript
// Khớp explicit null và có thể cả trường vắng mặt.
db.orders.find({ "promotion.code": null })

// Chỉ trường promotion.code tồn tại.
db.orders.find({ "promotion.code": { $exists: true } })

// Điều kiện phủ định có thể khớp cả document thiếu trường.
db.orders.find({ status: { $ne: "PAID" } })
~~~

Nếu muốn chỉ **explicit BSON null**, cần truy vấn kiểu/hiện diện phù hợp với schema (chẳng hạn `$type:"null"`). Một số phủ định như `$ne` có thể ít chọn lọc, nên index không nhất thiết thu hẹp được tập ứng viên nhiều.

**Tính đúng ngữ nghĩa là điều kiện trước của tối ưu**: chọn đúng tập bản ghi trước, sau đó mới quyết định index. Không vì muốn `IXSCAN` mà thay điều kiện sang loại khác với ý định nghiệp vụ.

### 14.3. Collation phải tương thích

Nếu truy vấn so hoặc sort chuỗi theo một **collation** (ví dụ quy tắc so sánh không phân biệt chữ hoa/thường), index dùng collation khác có thể không phục vụ hiệu quả phần so/sort tương ứng.

Khi explain cho query theo tên khách hoặc sản phẩm, kiểm tra:

- Collation của query và index.
- Kiểu trường lưu: chuỗi, số, date có bị trộn không?
- Sort theo locale có phải yêu cầu nghiệp vụ hay chỉ cần khóa normalized?
- Có sử dụng regex không được anchor hoặc pattern khiến index khó thu hẹp?

Không tạo index case-insensitive rồi cho rằng tất cả truy vấn `regex` sẽ dùng được; cơ chế regex/collation có giới hạn riêng.

### 14.4. `$or`, `$in` và query tùy chọn

Một query nhiều nhánh `$or` hoặc `$in` lớn có thể dùng nhiều index scan rồi hợp nhất/sắp xếp, hoặc chọn scan khác. Hãy kiểm tra cây winning plan, từng nhánh và số khóa xét. Với API có nhiều filter tùy chọn, **đừng vội tạo một compound index cho mọi tổ hợp**; hãy gom query shapes có tải cao, đo độ chọn lọc và thiết kế vài index có mục tiêu.

## 15. Java Sync Driver: lấy explain trực tiếp từ repository

Với MongoDB Java Sync Driver, có thể gọi `explain(ExplainVerbosity)` trên `FindIterable`. Ví dụ một adapter chẩn đoán chỉ dùng trong môi trường/test hoặc công cụ vận hành có kiểm soát:

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

final class OrderExplainProbe {
    private final MongoCollection<Document> orders;

    OrderExplainProbe(MongoDatabase database) {
        this.orders = database.getCollection("orders");
    }

    Document explainLatestPaidOrders(
        String tenantId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        Bson filter = and(
            eq("tenantId", tenantId),
            eq("status", "PAID")
        );
        Bson sort = descending("createdAt", "_id");

        return orders.find(filter)
            .sort(sort)
            .limit(limit)
            .explain(ExplainVerbosity.EXECUTION_STATS);
    }
}
~~~

`MongoDatabase` ở đây được application cung cấp, với `MongoClient` dùng chung, pool, read preference, TLS và authentication đã được cấu hình. Ví dụ chỉ cho thấy **cách gọi explain**, không tạo client mới hay chạy giải thích ở mỗi request production.

### 15.1. Đọc thống kê nếu có, không phụ thuộc cứng vào stage path

~~~java
import org.bson.Document;

static void printTopLevelStats(Document explain) {
    Document stats = explain.get("executionStats", Document.class);
    if (stats == null) {
        System.out.println(
            "No top-level executionStats; inspect explain structure"
        );
        return;
    }

    System.out.println(
        "nReturned=" + stats.get("nReturned")
        + ", keysExamined=" + stats.get("totalKeysExamined")
        + ", docsExamined=" + stats.get("totalDocsExamined")
        + ", timeMs=" + stats.get("executionTimeMillis")
    );
}
~~~

Đây là phương thức mẫu để đặt trong lớp công cụ. Nó **không đủ để phân tích mọi aggregation/SBE output**; các thông tin stage và disk spill có thể ở cấp khác. Trong production, nên xuất metric có cardinality hữu hạn, không log nguyên explain chứa literals nhạy cảm.

### 15.2. Ghi một truy vấn Java thật và giải thích cùng query shape

~~~java
import com.mongodb.client.MongoCollection;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

static List<Document> latestPaidOrders(
    MongoCollection<Document> orders,
    String tenantId, int pageSize
) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    Bson filter = and(
        eq("tenantId", tenantId),
        eq("status", "PAID")
    );
    return orders.find(filter)
        .sort(descending("createdAt", "_id"))
        .limit(pageSize)
        .into(new ArrayList<>());
}
~~~

Hai method sử dụng **cùng filter/sort/limit về ngữ nghĩa**. Nếu method thực có `projection`, `collation`, `readPreference`, `hint`, `skip` hoặc `maxTime`, probe cũng cần phản ánh chúng. Chạy explain cho một query shape khác không lý giải được query đang chậm.

### 15.3. Explain aggregation bằng Java

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import java.util.List;
import org.bson.Document;

import static com.mongodb.client.model.Aggregates.limit;
import static com.mongodb.client.model.Aggregates.match;
import static com.mongodb.client.model.Aggregates.sort;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.descending;

static Document explainAggregation(
    MongoCollection<Document> orders, String tenantId
) {
    return orders.aggregate(List.of(
        match(and(
            eq("tenantId", tenantId),
            eq("status", "PAID")
        )),
        sort(descending("createdAt", "_id")),
        limit(20)
    )).explain(ExplainVerbosity.EXECUTION_STATS);
}
~~~

API cụ thể cần tương thích phiên bản driver dùng trong dự án. Nếu sử dụng **Spring Data MongoDB**, `MongoTemplate` có abstraction khác raw driver; hãy xác định cách truy cập explain đúng phiên bản stack thay vì trộn hai API mapping.

## 16. Chọn index bằng Java: làm ở migration, không phải mỗi request

MongoDB Java Driver hỗ trợ `Indexes` và `IndexOptions`:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import org.bson.Document;

static String createLatestPaidIndex(
    MongoCollection<Document> orders
) {
    return orders.createIndex(
        Indexes.compoundIndex(
            Indexes.ascending("tenantId", "status"),
            Indexes.descending("createdAt", "_id")
        ),
        new IndexOptions().name("idx_tenant_status_created_id")
    );
}
~~~

Hàm minh họa dùng trong **script migration hoặc khâu triển khai có kiểm soát**, không đặt trong controller mỗi lần GET. Với collection lớn:

- Tính dung lượng index, bộ nhớ và ảnh hưởng đến write throughput.
- Chuẩn bị kế hoạch rollout, theo dõi tài nguyên, rủi ro rollback/ẩn index khi phiên bản server hỗ trợ.
- Kiểm tra index có tồn tại trên đúng cluster/database và với đúng collation/partial filter.
- Không drop index cũ chỉ vì một query shape mới nhanh hơn; xem toàn workload.

**Một index mới tiêu tốn chi phí trên mọi lần ghi document liên quan**, đặc biệt với multikey index nhiều entries. Tối ưu đọc luôn cần đánh giá đường ghi và chi phí vận hành.

## 17. Khi explain trông tốt nhưng API vẫn chậm

Một truy vấn có `IXSCAN`, `docsExamined=20`, không `SORT` vẫn có thể khiến endpoint chậm vì vấn đề **ngoài query executor**:

| Nút thắt | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Connection pool cạn | Chờ lấy connection dài, timeout trước khi truy vấn chạy | Pool metrics, active/wait queue, giới hạn concurrency |
| Mạng/TLS | Server execute nhanh, request tổng chậm | Network RTT, topology, TLS handshake, packet/loss |
| Payload lớn | Nhiều byte, GC/memory allocation cao | Projection, document size, BSON decode, memory profiles |
| Java mapping | Query nhanh nhưng map POJO chậm, lỗi codec | Đo deserialize, DTO mapping và collection size |
| N+1 queries | Một request tạo nhiều truy vấn con | Trace theo request, số query/repository calls |
| Đọc replica trễ | Query trả đúng theo node nhưng dữ liệu cũ | Read preference/concern, session context, replication lag |
| Cache Redis miss | GET đi từ cache sang MongoDB thường xuyên | Hit rate, TTL/eviction, fallback cost |
| Độ trễ của downstream | Sau MongoDB còn gọi Cassandra/Neo4j hoặc API khác | Distributed tracing, critical path |
| Retry storm | Timeout dẫn tới nhiều truy vấn lặp, làm nghẽn thêm | Retry metrics, circuit breaker, deadlines |

**Giảm scan không tự sửa vấn đề nhất quán.** MongoDB có thể trả một document từ secondary chưa cập nhật; explain vẫn có kế hoạch tốt. Nếu API yêu cầu read-your-writes, cần read/write/session policy tương ứng thay vì chỉ thêm index.

## 18. Phân tích chậm trong môi trường production an toàn

### 18.1. Tập hợp chứng cứ trước khi thay đổi

Một hồ sơ truy vấn chậm nên chứa:

~~~text
Operation: GET /orders (latest paid)
Query shape: tenantId=?, status=PAID
Sort: createdAt DESC, _id DESC
Projection: summary fields
Page size: 20
Collection size & document size: measured
MongoDB server/driver version: recorded
Index list relevant to shape: recorded
Explain: winning plan + keys/docs examined + sort/spill
API latency: p50 / p95 / p99
Store health: CPU, IOPS, cache, connection pool, replica lag
~~~

**Không lưu nguyên query chứa mã tenant, tên khách hoặc dữ liệu nhạy cảm vào dashboard công khai**. Dùng query shape/fingerprint, redaction và quyền truy cập theo chính sách. Tránh log trực tiếp `Document.toJson()` của mọi query.

### 18.2. Profiler, slow operations và quan sát ngoài explain

MongoDB có công cụ để quan sát hoạt động chậm, metrics, profiling và diagnostics tùy phiên bản/triển khai. Chúng có thể giúp nhận biết **query nào thực sự xảy ra thường xuyên** thay vì chỉ một ví dụ do developer nghĩ ra.

Khi bật profiling chi tiết, cần đánh giá chi phí tài nguyên, retention và dữ liệu nhạy cảm được ghi. Trên cluster đang tải, thay đổi mức profiling hoặc thu thập explain quy mô lớn có thể ảnh hưởng hiệu năng; thực hiện theo quy trình vận hành đã được cho phép.

### 18.3. Plan cache và biến động dữ liệu

Bộ tối ưu có thể dùng kế hoạch đã chọn và plan cache cho query shapes phù hợp. Explain có thể không dùng/chỉnh plan cache giống truy vấn thông thường; thay đổi index hoặc phân bố dữ liệu có thể khiến kế hoạch thực tế thay đổi. Khi thấy production chậm bất thường:

- So sánh nhiều lần thực thi và các giá trị filter đại diện.
- Kiểm tra server đã chọn index nào cho query chậm được ghi nhận.
- Phân tích trường hợp một tenant rất lớn và một tenant rất nhỏ.
- Tránh kết luận bằng **một lần explain trong dữ liệu vừa được làm nóng cache**.
- Có kế hoạch quay lại cấu hình trước nếu index/plan thay đổi làm chậm workload khác.

## 19. Quy trình chẩn đoán có thể sử dụng như runbook

~~~mermaid
flowchart TD
    A["API / truy vấn chậm"] --> B["Xác nhận query shape và SLO"]
    B --> C["explain queryPlanner + executionStats có kiểm soát"]
    C --> D{"COLLSCAN?"}
    D -- "Có" --> E["Kiểm tra index prefix, filter, selectivity, schema"]
    D -- "Không" --> F{"IXSCAN vẫn xét nhiều keys/docs?"}
    F -- "Có" --> G["Đọc indexBounds, FETCH, đổi compound index"]
    F -- "Không" --> H{"Có SORT/spill tốn chi phí?"}
    E --> I["Chọn index/query model ứng viên"]
    G --> I
    H -- "Có" --> J["Khớp index sort, limit, sort stage và pipeline"]
    J --> I
    H -- "Không" --> K["Đo network, pool, codec, read consistency"]
    I --> L["Test đúng kết quả + explain trước/sau"]
    L --> M["Benchmark tải: p95/p99 + write cost"]
    M --> N{"Đạt SLO và không phá workload khác?"}
    N -- "Có" --> O["Rollout có theo dõi và rollback plan"]
    N -- "Không" --> P["Xem lại schema/read model hoặc giải pháp khác"]
~~~

Để tránh thử sai vô hạn, đặt một tiêu chí **dừng**: chỉ thay đổi index khi có query quan trọng, số đo chứng minh chi phí và một index candidate giải quyết được vấn đề trên workload đại diện.

## 20. Bài tập thực hành: điều tra ba truy vấn MongoDB

**Bối cảnh:** một dịch vụ Java lưu 2 triệu đơn trong MongoDB; khoảng 30 tenant, phân bố không đều. `orders` có `tenantId`, `status`, `customerId`, `createdAt`, `totalAmount`, mảng `items` và `shippingAddress`. Giao diện nhận nhiều yêu cầu trong giờ cao điểm, phần lớn cần 20 đơn mới nhất. Redis chỉ là cache; Cassandra lưu timeline và Neo4j phục vụ gợi ý, không có quyền quyết định trạng thái đơn.

### Bài A – Chẩn đoán quét collection

Truy vấn:

~~~javascript
db.orders.find({
  tenantId: "T-01",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 }).limit(20)
~~~

Output explain **giả lập**:

~~~text
winningPlan: SORT <- COLLSCAN
nReturned: 20
totalKeysExamined: 0
totalDocsExamined: 1,850,000
executionTimeMillis: 760
~~~

**Yêu cầu:** chỉ ra hai stage gây tốn công; đề xuất index; nêu ba chỉ số để so sau khi tạo index; giải thích vì sao kết luận “limit 20 nên chỉ đọc 20” là sai.

### Bài B – Index scan nhưng vẫn tốn tài nguyên

Đã có index `{tenantId:1, createdAt:-1}`. Query lọc `tenantId="T-01"` và `totalAmount>=100000`, sort theo `createdAt DESC`, limit 20. Explain **giả lập**:

~~~text
winningPlan: LIMIT <- FETCH <- IXSCAN
nReturned: 20
totalKeysExamined: 120,000
totalDocsExamined: 120,000
~~~

**Yêu cầu:** nêu vì sao IXSCAN chưa đủ tốt; so sánh index ưu tiên range `totalAmount` với index ưu tiên sort `createdAt`; thiết kế benchmark cho hai phân bố tiền khác nhau.

### Bài C – Aggregation không tránh được sort chỉ nhờ index

Pipeline:

~~~javascript
db.orders.aggregate([
  { $match: { tenantId: "T-01" } },
  { $unwind: "$items" },
  { $group: {
      _id: "$items.sku",
      quantity: { $sum: "$items.quantity" }
  } },
  { $sort: { quantity: -1 } },
  { $limit: 10 }
])
~~~

**Yêu cầu:** giải thích vì sao index trên `items.quantity` không tự loại được `$sort` theo tổng `quantity` sau `$group`. Đề xuất read model tổng hợp khi truy vấn rất thường xuyên; nêu chiến lược cập nhật, độ trễ và kiểm tra tính đúng nếu dùng event stream.

### Hướng giải

**A:** `COLLSCAN` quét collection, `SORT` tổ chức lại các ứng viên. Index ứng viên `{tenantId:1,status:1,createdAt:-1,_id:-1}`. Xem stage thắng có chuyển sang `IXSCAN` và tránh `SORT` không; đo `totalKeysExamined`, `totalDocsExamined`, `nReturned`, p95/p99 và write cost. `limit` không loại công tìm và sort ứng viên.

**B:** index hiện tại chỉ lọc theo tenant rồi đọc nhiều document mới biết `totalAmount`. Index dạng `{tenantId:1,totalAmount:1,createdAt:-1}` có thể lọc range tốt hơn nhưng sort cần xử lý riêng; index dạng `{tenantId:1,createdAt:-1,totalAmount:1}` có thể giữ thứ tự thời gian nhưng phải xét nhiều keys theo điều kiện tiền. Chọn bằng explain và workload, không bằng tên stage đơn lẻ.

**C:** tổng theo SKU chỉ được tạo **sau khi group**; index trên giá trị mỗi item không chứa sẵn thứ tự tổng này. Có thể tạo projection `sku_sales_summary` cập nhật từ event đã commit, với event ID để chống lặp và định nghĩa consistency lag, nhưng phải có reconciliation với nguồn.

## 21. Checklist để review một pull request tối ưu query

1. **Tính đúng:** filter, tenant scope, optional fields, array `$elemMatch` và sort có đúng nghiệp vụ?
2. **Query shape:** đã ghi rõ filter, sort, projection, collation, limit/skip, read preference?
3. **Explain:** có winning plan, index name, bounds và execution stats?
4. **Scan:** `COLLSCAN` có thực sự là nút thắt, hay collection nhỏ/quét phần lớn dữ liệu?
5. **IXSCAN:** keys/docs examined có hợp lý với nReturned và selectivity?
6. **FETCH:** có đọc nhiều document chỉ để loại bỏ? Projection có thể thu hẹp không?
7. **SORT:** có blocking sort, memory pressure, spill và đường index thay thế?
8. **Index:** thứ tự equality/sort/range, hướng sort, partial filter, multikey, collation đã xem xét?
9. **Pagination:** skip sâu có được thay bằng keyset nếu phù hợp; sort có khóa phụ xác định?
10. **Aggregation:** `$match` có thu hẹp sớm; `$unwind/$group/$sort` có phát sinh lượng trung gian lớn?
11. **Java mapping:** codec/POJO, payload và số round trip có được đo riêng?
12. **Production safety:** tạo index theo migration/rollout, tính write amplification, có rollback plan?
13. **Thử nghiệm:** kết quả trước/sau đúng nhau, dữ liệu phân bố đại diện, chạy dưới concurrency?
14. **SLO:** p95/p99, throughput, CPU, I/O, pool wait và error rate có cải thiện?
15. **Nhất quán:** truy vấn nhanh nhưng đọc replica/cache trễ có vi phạm yêu cầu người dùng không?

## 22. Ghi nhớ

`explain` là công cụ **nhìn vào đường thực thi**, không phải phép đo thần kỳ thay mọi kiểm thử. `COLLSCAN` cho thấy quét document, `IXSCAN` cho thấy quét index, `FETCH` cho thấy cần lấy document và `SORT` có thể chỉ ra sắp xếp bổ sung tốn tài nguyên. Cần đọc **cả cây kế hoạch lẫn các thống kê `keysExamined`, `docsExamined`, `nReturned` và thông tin sort/spill**.

Khi tối ưu truy vấn MongoDB từ ứng dụng Java, hãy bắt đầu bằng **query shape và kết quả đúng**, thiết kế index theo filter/sort/range, xác minh bằng explain và đo p95/p99 dưới tải. Đừng chỉ tạo thêm index khi gặp truy vấn chậm: cân nhắc projection, phân trang, aggregation, kích thước document, read consistency và tác động đến đường ghi. Một giải pháp tốt phải **trả đúng dữ liệu, đọc ít tài nguyên hơn và duy trì hiệu năng ổn định khi hệ thống mở rộng**.
