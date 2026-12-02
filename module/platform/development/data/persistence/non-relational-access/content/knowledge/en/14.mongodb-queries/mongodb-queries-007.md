# Aggregation pipeline với lọc, biến đổi, phân nhóm và tổng hợp

Khi một ứng dụng Java cần trả danh sách đơn hàng theo điều kiện, `find()` thường đủ. Nhưng khi API cần **doanh thu theo khách hàng, số đơn theo ngày, số sản phẩm đã bán, top N hoặc nhiều thống kê trên một tập dữ liệu**, việc tải toàn bộ tài liệu về Java rồi lặp bằng vòng `for` thường làm tăng dữ liệu qua mạng, bộ nhớ và chi phí xử lý. MongoDB cung cấp **aggregation pipeline**: chuỗi các *stage* chạy trên máy chủ để nhận tài liệu, lọc, biến đổi, nhóm, tính toán và trả kết quả.

Bài thuộc chương **Truy vấn MongoDB** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trọng tâm là hiểu ngữ nghĩa `$match`, `$project`, `$set`, `$unwind`, `$group`, `$sort`, `$limit` và các bước tổng hợp liên quan; áp dụng qua **MongoDB Java Sync Driver**, đọc `explain`, lựa chọn index, kiểm soát bộ nhớ, tính nhất quán và timeout. Đây là một phần của kỹ năng truy cập NoSQL trong Java bên cạnh Redis, Cassandra và Neo4j: không giả định mọi datastore có ngôn ngữ aggregation tương đương.

## 1. Pipeline là gì? Đầu ra của một stage là đầu vào của stage sau

Một pipeline là **mảng có thứ tự** các stage. Mỗi stage có dạng một document với toán tử như `$match`, `$group`, `$project`. Đầu vào thường là tập tài liệu từ collection; đầu ra có thể vẫn là tài liệu gốc, tài liệu đã biến đổi, một dòng tóm tắt cho mỗi nhóm hoặc một tập con có thứ tự.

```mermaid
flowchart LR
    A[(orders collection)] --> B["$match<br/>tenant, status, time"]
    B --> C["$group<br/>customerId, sum, count"]
    C --> D["$project<br/>đặt tên cột"]
    D --> E["$sort<br/>revenue giảm dần"]
    E --> F["$limit<br/>20 khách hàng"]
    F --> G[Java API: report DTO]
```

**Thứ tự stage ảnh hưởng cả kết quả lẫn hiệu năng.** Nếu đặt `$limit: 20` *trước* `$group`, ta chỉ tổng hợp 20 đơn hàng đầu vào thay vì toàn bộ đơn đủ điều kiện. Nếu đặt `$match` phù hợp sớm, thường có cơ hội giảm tài liệu đi vào các bước tốn kém sau. MongoDB có bộ tối ưu pipeline và có thể sắp xếp lại một số phép toán **khi không đổi ngữ nghĩa**, nhưng không nên dựa vào optimizer để cứu một pipeline thiết kế sai.

Trong MongoDB shell:

```javascript
db.orders.aggregate([
  { $match: { status: "PAID" } },
  { $group: { _id: "$customerId", orderCount: { $sum: 1 } } },
  { $sort: { orderCount: -1 } },
  { $limit: 20 }
]);
```

Đây là truy vấn **đọc và tính toán**. Một số stage đặc biệt như `$merge` hoặc `$out` có thể **ghi dữ liệu**, nên không được coi mọi lời gọi `aggregate()` là thuần đọc.

## 2. Bộ dữ liệu mẫu và hợp đồng nghiệp vụ

Giả sử collection `orders` lưu một đơn hàng dưới dạng một document. Các trường:

| Trường | Kiểu BSON kỳ vọng | Ý nghĩa |
| --- | --- | --- |
| `_id` | String (mẫu này) | ID đơn hàng duy nhất trong collection |
| `tenantId` | String | Phạm vi dữ liệu của tổ chức/người dùng thuê |
| `customerId` | String | ID khách đặt đơn |
| `status` | String | `PAID`, `CANCELLED`, `REFUNDED`… |
| `placedAt` | Date | Thời điểm đặt đơn, lưu mốc UTC |
| `total` | Decimal128 | Tổng tiền đã tính theo quy tắc nghiệp vụ |
| `items` | Array of documents | Các dòng hàng: SKU, số lượng, đơn giá |

Dữ liệu minh họa trong `mongosh`:

```javascript
db.orders.insertMany([
  {
    _id: "o101", tenantId: "t1", customerId: "u42",
    status: "PAID", placedAt: ISODate("2026-11-28T08:00:00Z"),
    total: NumberDecimal("120.50"),
    items: [
      { sku: "C17", qty: 2, unitPrice: NumberDecimal("50.00") },
      { sku: "C18", qty: 1, unitPrice: NumberDecimal("20.50") }
    ]
  },
  {
    _id: "o102", tenantId: "t1", customerId: "u42",
    status: "PAID", placedAt: ISODate("2026-11-29T08:00:00Z"),
    total: NumberDecimal("35.00"),
    items: [
      { sku: "C19", qty: 1, unitPrice: NumberDecimal("35.00") }
    ]
  },
  {
    _id: "o103", tenantId: "t1", customerId: "u55",
    status: "PAID", placedAt: ISODate("2026-11-29T09:00:00Z"),
    total: NumberDecimal("70.00"),
    items: [
      { sku: "C17", qty: 1, unitPrice: NumberDecimal("70.00") }
    ]
  },
  {
    _id: "o104", tenantId: "t1", customerId: "u42",
    status: "CANCELLED", placedAt: ISODate("2026-11-29T10:00:00Z"),
    total: NumberDecimal("50.00"),
    items: [
      { sku: "C18", qty: 1, unitPrice: NumberDecimal("50.00") }
    ]
  }
]);
```

Để tránh sai số dấu phẩy động trong ví dụ tiền tệ, dữ liệu dùng `Decimal128` thay vì dựa vào `double`. Khi thiết kế ứng dụng thật, phải thống nhất **đơn vị tiền, loại tiền tệ, quy tắc làm tròn, thuế, phí, hoàn tiền và trạng thái đơn**. Một pipeline cộng `total` của đơn `PAID` chưa tự là “doanh thu kế toán ròng” nếu chưa xử lý refund/discount theo định nghĩa sản phẩm.

**Dự kiến:** hai đơn `PAID` của `u42` có tổng `155.50`; một đơn `PAID` của `u55` có tổng `70.00`. Đơn `o104` bị hủy **không** được tính khi lọc `PAID`.

## 3. `$match`: lọc đúng tập dữ liệu ngay từ đầu

`$match` dùng cú pháp điều kiện tương tự `find`, giúp chỉ đưa các tài liệu phù hợp vào các stage sau. Ví dụ lọc đơn đã thanh toán thuộc tenant `t1` trong tháng 11/2026:

```javascript
db.orders.aggregate([
  {
    $match: {
      tenantId: "t1",
      status: "PAID",
      placedAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  }
]);
```

### 3.1. Tại sao dùng khoảng nửa mở `[from, to)`?

Điều kiện `$gte` mốc đầu và `$lt` mốc cuối giúp tránh tự đoán độ chính xác mili-giây của BSON Date, không phải viết `23:59:59.999` cho mỗi kỳ. Nếu yêu cầu “tháng theo giờ Việt Nam”, **mốc UTC của đầu/cuối tháng theo Asia/Ho_Chi_Minh** phải được tính đúng ở tầng ứng dụng; không tự dùng `00:00Z` rồi gọi đó là 00:00 giờ địa phương.

Điều kiện ngày phải dùng giá trị BSON Date, không dùng chuỗi `"2026-11-01"` để so sánh với trường Date. Với dữ liệu cũ có thể thiếu `placedAt` hoặc có kiểu khác, cần thống nhất schema và quy tắc xử lý trước khi phân tích.

### 3.2. Không quên phạm vi tenant và quyền truy cập

Nếu `tenantId` đến từ **ngữ cảnh xác thực có kiểm chứng**, các stage đọc phải duy trì ràng buộc đó. Không lấy `tenantId` tùy ý từ query string và tin rằng đã phân vùng quyền. Khi `$lookup` sang collection khác, cũng phải kiểm tra quyền/tenant trên dữ liệu join; lọc đơn hàng theo tenant nhưng join user sai tenant có thể làm lộ thông tin.

Không phải mọi điều kiện `$match` đều sử dụng index. Khi `$match` xuất hiện ở đầu pipeline hoặc được optimizer đẩy về phía nguồn, MongoDB có thể dùng index phù hợp; khi điều kiện phụ thuộc trường tính mới tạo ở `$set`, nó thường không thể dùng index trực tiếp trên dữ liệu gốc cho biểu thức đó.

### 3.3. Không thể đặt `$match` tùy ý trước mọi stage

Giả sử cần khách có doanh thu trên 100:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $match: { revenue: { $gt: NumberDecimal("100.00") } } }
]);
```

`revenue` **chưa tồn tại** trước `$group`. Do đó, `$match` theo trường này phải đặt **sau** phép tính nhóm. Ngược lại, điều kiện `tenantId` và `status` nên xuất hiện trước để hạn chế đầu vào cho `$group`.

## 4. `$project`: chọn, đổi tên và tính trường đầu ra

`$project` định hình lại mỗi document: giữ một số trường, loại trường không cần thiết, đổi tên hoặc tạo trường tính toán.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $project: {
      _id: 0,
      orderId: "$_id",
      customerId: 1,
      placedAt: 1,
      total: 1,
      isHighValue: { $gte: ["$total", NumberDecimal("100.00")] }
    }
  }
]);
```

Ý nghĩa:

- `_id: 0` loại trường `_id` khỏi đầu ra; mặc định `_id` thường được bao gồm trừ khi bị loại.
- `orderId: "$_id"` đưa giá trị ID sang tên trường phù hợp DTO API.
- `customerId: 1` và `total: 1` giữ các trường từ tài liệu nguồn.
- `isHighValue` là một biểu thức được tính ở thời điểm truy vấn, **không ghi** cờ mới vào collection.

Trong cùng một `$project`, MongoDB có quy tắc về việc trộn inclusion và exclusion; nhìn chung không trộn các `1` và `0` cho field tùy ý ngoài ngoại lệ phù hợp của `_id`. Ví dụ chỉ liệt kê các field cần trả, thay vì loại một danh sách rất dài không rõ chủ sở hữu.

### 4.1. Projection không thay được authorization

Loại `email` hoặc `paymentToken` khỏi kết quả là một biện pháp giảm dữ liệu truyền đi, nhưng **không thay thế** kiểm soát quyền ở tầng API. Một pipeline khác hoặc đường đọc trực tiếp vẫn có thể trả trường đó nếu không được hạn chế. Quyết định dùng projection phải được kết hợp với kiểm tra tenant/authorization và schema kết quả.

### 4.2. Loại trường sớm có luôn tối ưu không?

Không nhất thiết. Bộ tối ưu MongoDB có thể tự xác định trường cần thiết cho pipeline; đôi khi đặt `$project` thật sớm không tạo lợi ích vì optimizer đã làm được. Projection cũng có thể khiến một bước sau thiếu trường cần dùng. Thiết kế pipeline rõ ràng rồi dùng `explain` và số liệu thực tế để xác nhận, không coi “`$project` càng sớm càng tốt” là quy tắc cứng.

## 5. `$set`/`$addFields`, `$unset` và biểu thức biến đổi

`$set` là alias của `$addFields`: thêm hoặc thay giá trị một số trường **trong dòng tài liệu đang đi qua pipeline**. `$unset` loại các trường không còn cần ở các bước sau.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $set: {
      orderDay: {
        $dateToString: {
          format: "%Y-%m-%d",
          date: "$placedAt",
          timezone: "Asia/Ho_Chi_Minh"
        }
      },
      isHighValue: { $gte: ["$total", NumberDecimal("100.00")] },
      channel: { $ifNull: ["$channel", "UNSPECIFIED"] }
    }
  },
  { $unset: ["items", "paymentInternalNotes"] },
  {
    $project: {
      _id: 1, customerId: 1, total: 1,
      orderDay: 1, isHighValue: 1, channel: 1
    }
  }
]);
```

Chú ý:

- `$dateToString` biến ngày thành chuỗi theo timezone; có thể thuận tiện khi trả DTO nhưng nếu dùng chuỗi để nhóm/sắp xếp cần hiểu định dạng.
- `$ifNull` dùng giá trị thay thế khi biểu thức đầu tiên là `null` hoặc không có trường, theo quy tắc của toán tử. Việc thay thiếu dữ liệu bằng mặc định phải có **ý nghĩa nghiệp vụ**, không làm sai báo cáo.
- Các stage này **không cập nhật document nguồn**. Muốn ghi kết quả của pipeline, phải dùng cơ chế khác được hỗ trợ, không suy từ tên `$set` rằng nó tương đương `updateOne`.
- Những phép chuyển `$toInt`/`$toDecimal` có thể thất bại với chuỗi sai định dạng; đối với dữ liệu nhập không chuẩn, cân nhắc `$convert` với `onError`/`onNull` và theo dõi lỗi chất lượng dữ liệu.

### 5.1. Biến đổi phải giữ nguyên đơn vị và ý nghĩa

Nếu `total` là Decimal128 tiền VND hoặc USD, không tự ép về Java `double` rồi làm tròn chỉ để tiện tính toán. Chọn schema số đồng nhất, một loại tiền hoặc trường currency rõ ràng; không cộng các đồng tiền khác nhau. Biểu thức như `$multiply`, `$subtract` và `$divide` phải xét null, zero denominator và kiểu số. Cơ chế MongoDB hỗ trợ phép tính nhưng **không định nghĩa sẵn công thức doanh thu hợp lệ**.

## 6. `$group`: nhóm theo khóa và sử dụng accumulator

`$group` biến nhiều document thành **một document cho mỗi khóa nhóm**. Trường `_id` trong stage `$group` là **group key**, không nhất thiết là `_id` của tài liệu nguồn.

Ví dụ tính doanh thu và số đơn `PAID` theo khách:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: "$customerId",
      paidOrderCount: { $sum: 1 },
      revenue: { $sum: "$total" },
      averageOrderValue: { $avg: "$total" },
      firstPaidAt: { $min: "$placedAt" },
      lastPaidAt: { $max: "$placedAt" }
    }
  },
  {
    $project: {
      _id: 0,
      customerId: "$_id",
      paidOrderCount: 1,
      revenue: 1,
      averageOrderValue: 1,
      firstPaidAt: 1,
      lastPaidAt: 1
    }
  },
  { $sort: { revenue: -1, customerId: 1 } }
]);
```

Với dữ liệu mẫu:

| customerId | paidOrderCount | revenue | averageOrderValue |
| --- | ---: | ---: | ---: |
| `u42` | 2 | 155.50 | 77.75 |
| `u55` | 1 | 70.00 | 70.00 |

`$sum: 1` đếm **số document đi vào nhóm**, không nhất thiết là số khách hàng duy nhất hoặc số item. `$sum: "$total"` cộng trường số của từng document. `$avg` tính trung bình trên các giá trị số phù hợp, không mặc nhiên là trung bình có trọng số theo số lượng item.

### 6.1. Accumulator phổ biến và bẫy ngữ nghĩa

| Accumulator | Công dụng | Cảnh báo |
| --- | --- | --- |
| `$sum: 1` | Đếm tài liệu thuộc nhóm | Sau `$unwind` có thể đếm số dòng hàng, không còn là số đơn |
| `$sum: "$total"` | Tổng giá trị số | Giá trị thiếu/không phải số không tự biến thành doanh thu hợp lệ |
| `$avg: "$total"` | Trung bình các giá trị số | Không phải trung bình của tổng mỗi người nếu nhóm ở mức đơn |
| `$min`, `$max` | Giá trị nhỏ nhất/lớn nhất theo biểu thức | Với ngày tháng, phụ thuộc timezone chỉ khi biến đổi thời gian |
| `$first`, `$last` | Giá trị đầu/cuối theo thứ tự document đến stage | Nếu không có thứ tự đầu vào xác định, không dùng để suy “mới nhất” |
| `$push` | Gom giá trị thành mảng, có thể chứa trùng | Mảng rất lớn làm tăng memory và kích thước document |
| `$addToSet` | Gom các giá trị phân biệt vào mảng | Không bảo đảm thứ tự của các phần tử; có thể tốn bộ nhớ |

Đặc biệt, **`$group` không bảo đảm thứ tự đầu ra**. Một pipeline có `$group` rồi `$limit: 20` mà không `$sort` không có nghĩa “top 20”. Nếu muốn “đơn mới nhất theo customer”, có thể cần `$sort` theo `placedAt` và tie-breaker `_id` **trước** `$group` rồi `$first`, hoặc một phương án dùng accumulator mới phù hợp phiên bản; sau đó vẫn sắp xếp kết quả theo yêu cầu hiển thị.

### 6.2. Khóa nhóm bị thiếu hoặc bằng null

Nếu một số đơn thiếu `customerId`, nhóm theo `"$customerId"` có thể tạo một nhóm `_id: null` cho dữ liệu không đầy đủ. Việc hiển thị nhóm đó là “khách hàng thật” là sai. Cần quyết định: loại tài liệu không hợp lệ trong `$match`, nhóm vào nhóm “UNKNOWN” có quy tắc rõ, hoặc báo lỗi chất lượng dữ liệu.

Đối với hệ thống đa tenant, thường nên nhóm theo **tenant và khách hàng** thay vì chỉ `customerId` khi pipeline có thể bao quát nhiều tenant:

```javascript
{
  $group: {
    _id: { tenantId: "$tenantId", customerId: "$customerId" },
    revenue: { $sum: "$total" }
  }
}
```

Điều này không thay thế kiểm tra quyền; nó ngăn việc gộp dữ liệu của hai tenant có ID khách hàng trùng nhau nếu truy vấn đã được phép xử lý nhiều tenant.

## 7. `$sort`, `$skip`, `$limit`: thứ tự và số kết quả

`$sort` đặt thứ tự. `$limit` chỉ giới hạn số document **được chuyển tới đầu ra** của stage, không bảo đảm chỉ đọc đúng ngần ấy document. `$skip` bỏ qua một số document trước khi trả trang.

Để lấy top khách hàng theo revenue:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $sort: { revenue: -1, _id: 1 } },
  { $limit: 20 }
]);
```

Mọi đơn phù hợp vẫn có thể cần được tổng hợp trước khi biết khách nào có doanh thu cao nhất. Index trên `revenue` của đơn hàng **không** giúp trực tiếp sort theo `revenue` vừa tính cho nhóm khách: đó là trường tổng hợp sau `$group`.

Trong ví dụ danh sách đơn có thứ tự theo thời điểm:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $sort: { placedAt: -1, _id: -1 } },
  { $limit: 20 },
  { $project: { _id: 1, placedAt: 1, customerId: 1, total: 1 } }
]);
```

Khi `$match` và `$sort` được index hỗ trợ phù hợp, database có thể không cần sắp xếp một tập lớn trong bộ nhớ. **Luôn dùng tie-breaker ổn định** như `_id` khi trường sort có thể trùng thời gian.

### 7.1. Vì sao không đặt `$limit` trước `$group`?

```javascript
// SAI nếu muốn doanh thu trên TOÀN BỘ đơn PAID:
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $limit: 20 },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } }
]);
```

Lệnh chỉ nhóm tối đa 20 document đầu vào. Nếu không `$sort`, 20 document đó cũng không đại diện “20 mới nhất”. Khi business yêu cầu **thống kê trên một mẫu cố định** thì limit trước group có thể có chủ đích, nhưng phải ghi rõ đó là thống kê của mẫu chứ không phải toàn bộ dữ liệu.

### 7.2. Phân trang theo offset hay khóa?

`$skip` lớn thường phải đi qua nhiều entry/document ở phía trước. Đối với danh sách nguồn có thứ tự ổn định, nên cân nhắc keyset pagination dựa trên cặp `(placedAt, _id)`. Đối với bảng xếp hạng từ `$group`, keyset theo **trường tính toán** không giống keyset trên index nguồn; có thể vẫn phải tính tổng toàn tập cho mỗi trang. Nếu bảng xếp hạng có lượng dữ liệu lớn và được đọc liên tục, cân nhắc materialized read model có quy tắc cập nhật/độ trễ rõ ràng.

## 8. `$unwind`: một document có thể trở thành nhiều dòng

`$unwind` mở rộng một trường array để mỗi phần tử tạo một document đầu ra riêng. Nó phù hợp khi phải tổng hợp theo **mặt hàng** thay vì theo đơn hàng.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $unwind: "$items" },
  {
    $group: {
      _id: "$items.sku",
      unitsSold: { $sum: "$items.qty" },
      grossLineValue: {
        $sum: {
          $multiply: ["$items.qty", "$items.unitPrice"]
        }
      }
    }
  },
  { $sort: { unitsSold: -1, _id: 1 } }
]);
```

Với dữ liệu mẫu:

| SKU | unitsSold | grossLineValue |
| --- | ---: | ---: |
| `C17` | 3 | 170.00 |
| `C18` | 1 | 20.50 |
| `C19` | 1 | 35.00 |

Đây là **giá trị dòng hàng gộp theo SKU** trong ví dụ, không mặc nhiên là `total` của đơn sau giảm giá, thuế, hoàn hàng hoặc vận chuyển. Nếu bảng giao dịch có phân bổ discount, phải dùng quy tắc kế toán của sản phẩm.

### 8.1. Bẫy đếm trùng sau khi `$unwind`

Giả sử đơn `o101` có hai dòng hàng. Sau `$unwind`, nó đóng góp **hai document**. Nếu dùng:

```javascript
{ $group: { _id: "$customerId", orderCount: { $sum: 1 } } }
```

ngay sau unwind, `orderCount` sẽ đếm **dòng hàng**, không còn đếm đơn. Tùy yêu cầu, có thể:

- Đếm số đơn **trước** khi unwind.
- Gom distinct `_id` đơn hàng bằng accumulator/cách nhóm phù hợp, có lưu ý bộ nhớ.
- Nhóm hai cấp: theo `(customerId, orderId)` rồi theo `customerId` nếu thực sự cần cả số đơn và số item.

### 8.2. Array rỗng, null và missing

`$unwind: "$items"` mặc định **không giữ** document có array rỗng, null hoặc thiếu trường theo semantics tương ứng. Nếu cần giữ các đơn không có items để kiểm tra chất lượng dữ liệu:

```javascript
{
  $unwind: {
    path: "$items",
    preserveNullAndEmptyArrays: true
  }
}
```

Nhưng khi giữ chúng, không được nhóm `items.sku` trống thành một SKU thực. Cần thêm `$match`/biểu thức kiểm tra sau unwind hoặc nhánh thống kê riêng để xử lý dữ liệu bất thường. `includeArrayIndex` có thể cung cấp vị trí phần tử khi cần, nhưng không biến thứ tự mảng thành khóa nghiệp vụ duy nhất.

## 9. Nhóm theo ngày và múi giờ bằng `$dateTrunc`

Báo cáo theo **ngày địa phương** dễ sai nếu lấy trực tiếp ngày UTC. MongoDB hỗ trợ `$dateTrunc` trên các phiên bản tương ứng để đưa timestamp về mốc đầu bucket.

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: {
        $dateTrunc: {
          date: "$placedAt",
          unit: "day",
          timezone: "Asia/Ho_Chi_Minh"
        }
      },
      paidOrders: { $sum: 1 },
      revenue: { $sum: "$total" }
    }
  },
  { $sort: { _id: 1 } }
]);
```

`_id` trả về là giá trị Date ứng với **mốc bắt đầu ngày trong timezone chỉ định**, biểu diễn theo UTC khi lưu/hiển thị theo BSON. Nếu API cần `"2026-11-29"`, có thể chuyển mốc đó sang chuỗi ngày theo timezone trong `$project` hoặc tại tầng Java. Dùng `timezone` ở bước nhóm không thay thế việc tính **ranh giới lọc `placedAt`** đúng theo timezone sản phẩm.

Đừng nhóm theo `$dayOfMonth` đơn lẻ: ngày 29 của tháng 11 và ngày 29 của tháng 12 sẽ bị trộn chung. Tương tự, báo cáo theo tuần/tháng cần xác định tuần bắt đầu ngày nào và timezone nào. Nếu cần hỗ trợ phiên bản MongoDB cũ không có `$dateTrunc`, phải chọn biểu thức hoặc mô hình dữ liệu thay thế được kiểm chứng.

### 9.1. Sự kiện đến trễ và tính nhất quán

Một báo cáo ngày được tính ở thời điểm `T1` có thể khác lần tính ở `T2` nếu đơn hàng được sửa trạng thái, refund hoặc ghi trễ. Aggregation chạy trên một collection không mặc nhiên là một snapshot bất biến phục vụ tất cả lần gọi API. Nếu cần báo cáo đã chốt kỳ, có thể phải đóng sổ, lưu kết quả, sử dụng transaction/read concern phù hợp hoặc mô hình event-time với quy trình đối soát.

## 10. `$lookup`: ghép dữ liệu giữa collection

MongoDB cung cấp `$lookup` để kết hợp document với một collection khác. Điều này **không biến mô hình document thành RDBMS với mọi join đều rẻ**. Chi phí phụ thuộc số document đầu vào, index phía được join, độ lớn kết quả và topology.

Ví dụ collection `users` lưu `_id` là ID khách, `tenantId` và `displayName`. Ta muốn gắn tên khách vào tổng doanh thu theo khách:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $group: {
      _id: { tenantId: "$tenantId", customerId: "$customerId" },
      revenue: { $sum: "$total" },
      orderCount: { $sum: 1 }
    }
  },
  {
    $lookup: {
      from: "users",
      let: {
        tenant: "$_id.tenantId",
        user: "$_id.customerId"
      },
      pipeline: [
        {
          $match: {
            $expr: {
              $and: [
                { $eq: ["$tenantId", "$$tenant"] },
                { $eq: ["$_id", "$$user"] }
              ]
            }
          }
        },
        { $project: { _id: 0, displayName: 1 } }
      ],
      as: "matchedUsers"
    }
  },
  {
    $set: {
      customerName: { $arrayElemAt: ["$matchedUsers.displayName", 0] }
    }
  },
  { $unset: "matchedUsers" }
]);
```

Phần `let` khai báo biến cho lookup pipeline; trong `$expr`, `$$tenant` và `$$user` tham chiếu các biến đó. Khi dữ liệu khách hàng độc lập theo tenant, điều kiện tenant trong lookup giúp ngăn ghép nhầm một user ID của tenant khác. Tuy nhiên, **authorization vẫn phải được áp dụng**: điều kiện join chỉ là một phần của kiểm soát phạm vi.

### 10.1. Cần index nào cho `$lookup`?

Nếu `users._id` có unique index và ID đủ chọn lọc, lookup theo ID có thể tận dụng cấu trúc đó; hiệu quả với `$expr` còn phụ thuộc biểu thức, giới hạn indexability, phiên bản MongoDB và planner. Kiểm tra `explain` của pipeline thật. Một `$lookup` từ hàng trăm nghìn nhóm sang collection không có index phù hợp có thể cực kỳ tốn kém.

Nếu cần hiển thị tên khách trên mỗi đơn, đôi khi **denormalize một phần tên hiển thị tại thời điểm đơn hàng** có ý nghĩa nghiệp vụ tốt hơn việc join trạng thái tên hiện tại. Lựa chọn phụ thuộc hợp đồng dữ liệu (cần tên lịch sử hay tên hiện hành), không chỉ hiệu năng.

### 10.2. Kết quả lookup luôn có dạng array

`$lookup` đưa kết quả vào một mảng, kể cả khi nghiệp vụ kỳ vọng chỉ một user. Có thể dùng `$arrayElemAt`, `$first` ở ngữ cảnh phù hợp hoặc `$unwind` với cách xử lý null. Nếu nhiều user khớp do dữ liệu bẩn hoặc khóa join không đủ phân biệt, việc chỉ lấy phần tử đầu sẽ **che lỗi uniqueness**. Với dữ liệu quan trọng, cần unique index và kiểm thử trường hợp không thấy/nhiều kết quả.

## 11. `$count`, `$sortByCount`, `$bucket` và `$facet`

### 11.1. Đếm số document sau khi lọc

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $count: "paidOrderCount" }
]);
```

Ở dữ liệu mẫu, kết quả là một document có `paidOrderCount: 3`. Nếu không có document đầu vào, `$count` không nhất thiết trả `{ paidOrderCount: 0 }`; kết quả có thể là **không có document đầu ra**. Java phải xử lý cursor rỗng mà không xem đó là lỗi database.

### 11.2. Đếm theo từng trạng thái

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1" } },
  { $sortByCount: "$status" }
]);
```

`$sortByCount` là cách ngắn gọn để nhóm theo giá trị biểu thức, đếm số document và sắp theo count giảm dần. Nó khác với `$count` trên toàn pipeline.

### 11.3. Chia nhóm theo khoảng giá trị bằng `$bucket`

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  {
    $bucket: {
      groupBy: "$total",
      boundaries: [0, 50, 100, 200],
      default: "OTHER",
      output: {
        orders: { $sum: 1 },
        revenue: { $sum: "$total" }
      }
    }
  }
]);
```

Các bucket liên tiếp có dạng **cận dưới bao gồm, cận trên loại trừ**; ví dụ số tiền 70 thuộc bucket bắt đầu tại 50, không phải 0. `default` nhận dữ liệu không khớp các khoảng khi được hỗ trợ. Với tiền tệ, nên xét dùng các giá trị ranh giới có kiểu số/đơn vị phù hợp dữ liệu thực, không trộn ngoại tệ hay các đơn vị khác nhau vào một histogram.

### 11.4. `$facet`: nhiều phép thống kê trên một dòng dữ liệu đầu vào

`$facet` cho phép nhiều nhánh pipeline nhận **cùng tập document đầu vào** rồi trả kết quả vào các trường mảng khác nhau. Ví dụ vừa lấy trang đơn vừa đếm tổng số đơn phù hợp:

```javascript
db.orders.aggregate([
  { $match: { tenantId: "t1", status: "PAID" } },
  { $sort: { placedAt: -1, _id: -1 } },
  {
    $facet: {
      page: [
        { $skip: 0 },
        { $limit: 20 },
        { $project: { _id: 1, placedAt: 1, total: 1 } }
      ],
      total: [
        { $count: "count" }
      ]
    }
  }
]);
```

Kết quả là **một document** có mảng `page` và mảng `total` (chứa một document đếm hoặc có thể rỗng). Vì `$facet` có giới hạn bộ nhớ riêng và document kết quả còn chịu giới hạn BSON, không nhét vô số document vào một facet rồi coi nó như API streaming. `allowDiskUse` không làm `$facet` bỏ qua giới hạn bộ nhớ của stage này; cần giới hạn kích thước kết quả và đo thực tế.

Đặt `$match` trước facet để có cơ hội dùng index, tránh đưa `$facet` lên đầu pipeline khiến dữ liệu phải đi qua lượng lớn đầu vào. Với `$skip` rất lớn, mẫu pagination này vẫn có chi phí cao; cân nhắc phân trang theo khóa hoặc materialized view tùy access pattern.

## 12. Pipeline trong MongoDB Java Sync Driver

Java Sync Driver cung cấp các builder như `Aggregates`, `Filters`, `Accumulators`, `Projections` và `Sorts` để tạo `List<Bson>`; có thể dùng document BSON trực tiếp khi cần biểu thức chưa có builder phù hợp.

Ví dụ tạo **top 20 khách hàng theo doanh thu đơn `PAID`** trong một khoảng thời gian. `placedAt` lưu BSON Date và `total` lưu Decimal128. Đoạn mã có thể được đặt trong một phương thức sử dụng `MongoCollection<Document> orders` đã tạo bởi `MongoClient` tái sử dụng:

```java
import com.mongodb.client.AggregateIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Accumulators;
import com.mongodb.client.model.Aggregates;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.Decimal128;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.concurrent.TimeUnit;

Instant from = Instant.parse("2026-11-01T00:00:00Z");
Instant until = Instant.parse("2026-12-01T00:00:00Z");

// Đặt tenantId từ ngữ cảnh xác thực đã kiểm tra.
String tenantId = "t1";

List<Bson> pipeline = List.of(
    Aggregates.match(Filters.and(
        Filters.eq("tenantId", tenantId),
        Filters.eq("status", "PAID"),
        Filters.gte("placedAt", Date.from(from)),
        Filters.lt("placedAt", Date.from(until))
    )),
    Aggregates.group("$customerId",
        Accumulators.sum("paidOrderCount", 1),
        Accumulators.sum("revenue", "$total"),
        Accumulators.max("lastPaidAt", "$placedAt")
    ),
    Aggregates.project(Projections.fields(
        Projections.excludeId(),
        Projections.computed("customerId", "$_id"),
        Projections.include(
            "paidOrderCount", "revenue", "lastPaidAt")
    )),
    Aggregates.sort(Sorts.orderBy(
        Sorts.descending("revenue"),
        Sorts.ascending("customerId")
    )),
    Aggregates.limit(20)
);

AggregateIterable<Document> aggregation = orders.aggregate(pipeline)
    .maxTime(2, TimeUnit.SECONDS)
    .allowDiskUse(true)
    .batchSize(100);

List<Document> resultRows = new ArrayList<>();
try (MongoCursor<Document> cursor = aggregation.iterator()) {
    while (cursor.hasNext()) {
        Document row = cursor.next();

        String customerId = row.getString("customerId");
        Decimal128 revenue = row.get("revenue", Decimal128.class);
        // Trong schema mẫu, revenue là Decimal128.
        // Nếu collection thực có kiểu tiền hỗn hợp, cần xử lý trước.
        resultRows.add(row);
    }
}
```

Những chi tiết quan trọng:

- `List<Bson>` mô tả **đúng thứ tự stage**. Builder giúp giảm nguy cơ ghép BSON sai cấu trúc, nhưng không tự chọn index hay định nghĩa đúng công thức nghiệp vụ.
- `Aggregates.group("$customerId", …)` đưa group key vào `_id`; sau đó `Projections.computed("customerId", "$_id")` đổi tên ở kết quả.
- `maxTime(2, TimeUnit.SECONDS)` đặt giới hạn thực thi cho operation ở phía MongoDB theo khả năng hỗ trợ; **không thay thế** timeout chọn server, chờ connection pool, timeout mạng và overall HTTP deadline.
- `allowDiskUse(true)` cho phép một số stage cần bộ nhớ sử dụng tệp tạm theo phiên bản/cấu hình, **không làm mọi pipeline rẻ hay không giới hạn tài nguyên**.
- `batchSize(100)` điều chỉnh cách cursor trả kết quả theo batch, không có nghĩa `$group` chỉ đọc 100 đơn mỗi lần.
- `MongoCursor` cần được đóng; không tích lũy tất cả kết quả lớn vào một `List` nếu API cần streaming/pagination. Ở đây có `limit 20` nên việc chứa kết quả trong bộ nhớ là có giới hạn.

### 12.1. Truyền tham số an toàn và đúng kiểu

Dùng builder `Filters.eq("tenantId", tenantId)` và các giá trị Date/Decimal128 được chuẩn hóa. Không dựng pipeline từ chuỗi JSON chứa trực tiếp biểu thức người dùng nhập, và **không cho client gửi một pipeline BSON tùy ý** nếu API chỉ định cung cấp báo cáo doanh thu: người gọi có thể truy vấn trường nhạy cảm, tạo biểu thức đắt tiền hoặc tận dụng stage không được phép.

Hãy xác thực trạng thái đơn hàng nằm trong tập hợp được hỗ trợ, kiểm tra range ngày, `limit` tối đa, phạm vi tenant, deadline và các trường group-by cho phép trước khi gọi driver.

### 12.2. Mapping sang DTO thay vì để lộ `Document`

Trong tầng ứng dụng, dùng bản ghi/domain DTO như:

```java
import java.math.BigDecimal;
import java.time.Instant;

record CustomerRevenue(
    String customerId,
    long paidOrderCount,
    BigDecimal revenue,
    Instant lastPaidAt
) {}
```

Kiểu đếm từ accumulator có thể là kiểu BSON số khác nhau theo độ lớn, nên không ép `getInteger` cho mọi báo cáo. Đọc `Number` rồi chuyển hoặc dùng mapping codec phù hợp; ví dụ `((Number) row.get("paidOrderCount")).longValue()` chỉ áp dụng khi giá trị thật là số và đã kiểm tra không null. Với tiền Decimal128, dùng `revenue.bigDecimalValue()`; không chuyển qua `double` nếu cần giữ độ chính xác. Đọc thời điểm `Date` rồi `toInstant()` theo quy ước schema.

## 13. Chỉ mục, thứ tự stage và `explain`: không chỉ tối ưu ở Java

Aggregation pipeline giúp giảm dữ liệu chuyển về Java, nhưng **không bảo đảm chi phí thấp** nếu các bước thực thi phải quét nhiều tài liệu hoặc giữ một tập nhóm rất lớn trong bộ nhớ.

### 13.1. Index cho đường lọc và sort trên collection nguồn

Ví dụ báo cáo theo `tenantId`, `status` và `placedAt`:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  placedAt: 1
});
```

Đây là ứng viên tốt để thu hẹp phạm vi lọc theo hai điều kiện equality và range thời gian. Tuy nhiên, nếu API chủ yếu đọc **đơn mới nhất** theo `placedAt:-1, _id:-1`, một index khác có thể thích hợp hơn:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  placedAt: -1,
  _id: -1
});
```

**Không tạo mọi index gợi ý một cách tự động.** Index tăng chi phí ghi/đĩa/RAM, và một số index có thể trùng lặp về prefix hoặc tác dụng. Chọn từ những truy vấn chính được đo, mức phân bố tenant, tỷ lệ dữ liệu theo status và chi phí update.

Một điểm rất dễ nhầm: index trên `placedAt` có thể hỗ trợ `$match` ở đầu pipeline, **nhưng không hỗ trợ trực tiếp `$sort: { revenue: -1 }`** sau `$group` nếu `revenue` là giá trị tính toán mới. Muốn leaderboard được cập nhật và truy vấn liên tục trên lượng dữ liệu lớn, có thể phải xây read model với số liệu đã cộng theo khóa khách hàng.

### 13.2. Dùng `explain("executionStats")` trên pipeline thật

```javascript
db.orders.explain("executionStats").aggregate([
  {
    $match: {
      tenantId: "t1",
      status: "PAID",
      placedAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  { $group: { _id: "$customerId", revenue: { $sum: "$total" } } },
  { $sort: { revenue: -1 } },
  { $limit: 20 }
]);
```

Khi đọc kế hoạch thực thi, chú ý:

| Tín hiệu / đặc điểm | Điều cần xác minh |
| --- | --- |
| `IXSCAN`, `COLLSCAN`, các operator tương ứng theo engine | Nguồn tài liệu có được truy cập qua index phù hợp hay bị quét rộng? |
| `totalKeysExamined` / `totalDocsExamined` ở các phần thống kê có sẵn | Đã xem bao nhiêu index entry/document để trả kết quả? |
| `nReturned` hoặc số document giữa stage | `$match` có giảm đủ dữ liệu? `$unwind` làm nở bao nhiêu dòng? |
| `$sort` có phải xử lý blocking sort? | Có bước sắp xếp trên nhiều nhóm/tài liệu? |
| `$group` có nhiều group key không? | Có nguy cơ memory pressure/spill? |
| Disk-spill/used disk metrics khi engine báo | Stage có vượt bộ nhớ cần tệp tạm không? |
| Shard targeting/merge | Pipeline có phải tổng hợp từ nhiều shard không? |

Kế hoạch thực thi có cấu trúc khác nhau theo phiên bản MongoDB và query engine; không nên viết parser dựa cứng vào một cây plan duy nhất. Việc chạy `executionStats` trên pipeline rất nặng cũng có chi phí thật: thực hiện ở môi trường có thể chịu tải và giới hạn phạm vi phù hợp.

### 13.3. Nút thắt chính không nhất thiết là network

Một pipeline lọc 10 triệu đơn, nhóm theo 2 triệu khách rồi trả top 20 có thể gửi về Java **chỉ 20 dòng** nhưng vẫn tốn rất nhiều CPU/I/O/RAM trên server. Vì thế cần đo cả **độ trễ, tài nguyên máy chủ, số nhóm, số document xét, kích thước kết quả và tải đồng thời**. Projection làm kết quả nhỏ không giải quyết được chi phí group nhiều khóa.

## 14. Bộ nhớ, disk spill, kích thước kết quả và sharding

Một số stage cần giữ dữ liệu để biết kết quả cuối cùng: `$group`, `$sort` không được index hỗ trợ, `$bucket` hoặc một số window operation. Chúng được gọi là **blocking** hoặc có phần blocking tùy trường hợp.

- **Bộ nhớ:** MongoDB có các giới hạn bộ nhớ cho stage xử lý dữ liệu; trong các phiên bản/cấu hình hiện đại, một số stage có thể spill ra disk nếu được cho phép. Giới hạn chính xác và hành vi `allowDiskUseByDefault` phụ thuộc phiên bản server.
- **BSON document:** document kết quả vẫn phải tuân giới hạn kích thước BSON (thường 16 MiB cho một document). `$group` kèm `$push: "$$ROOT"` để gom hàng trăm nghìn đơn vào **một** document rất dễ chạm giới hạn.
- **`$facet`:** có giới hạn bộ nhớ stage riêng; `allowDiskUse` không bỏ qua giới hạn đó.
- **Cursor và batch:** stream kết quả giúp Java không giữ tất cả dòng, nhưng không có nghĩa server không phải xử lý toàn bộ dữ liệu trước khi phát dòng đầu tiên.
- **Sharding:** một pipeline có thể có phần chạy trên shard và phần hợp nhất trên một nơi; chi phí network/merge và bộ nhớ hợp nhất có thể chi phối. Điều kiện gồm shard key hỗ trợ định tuyến, nhưng index cục bộ và phân vùng shard là hai bài toán riêng.

Cần xác định **giới hạn kích thước input, thời gian, memory, số nhóm, số kết quả và số request đồng thời**, không chỉ bật `allowDiskUse(true)` rồi bỏ mặc. Với pipeline nặng theo thời gian, chạy theo lịch, chia bucket hoặc cập nhật read model gia tăng có thể tốt hơn tính từ đầu trong mọi HTTP request.

### 14.1. Đọc từ replica và consistency của báo cáo

Một aggregation đọc từ secondary có thể thấy dữ liệu chậm hơn primary nếu replication chưa bắt kịp. Ngay cả khi các stage xử lý chính xác, kết quả vẫn có thể **stale**. `readPreference`, `readConcern`, thời điểm snapshot và trạng thái replica phải phù hợp với sản phẩm.

Không được suy rằng một pipeline đơn tự có transaction snapshot cho mọi tài liệu được quét hay tự chặn ghi đồng thời. Nếu cần nhất quán giữa nhiều collection và nhiều bước nghiệp vụ, xem transaction/read concern được triển khai hỗ trợ hoặc cơ chế báo cáo chốt kỳ; lựa chọn này có chi phí và giới hạn riêng.

## 15. Khi nào nên dùng `$merge`/`$out` hoặc read model?

`$merge` và `$out` là những stage đặc biệt có khả năng **ghi kết quả aggregation ra collection**; khác hẳn các pipeline chỉ đọc và trả cursor. Chúng có thể hữu ích để chuẩn bị bảng tổng hợp phục vụ dashboard, nhưng đòi hỏi định nghĩa rõ quy tắc cập nhật.

Giả sử dashboard thường xuyên yêu cầu doanh thu theo khách. Thay vì mỗi request quét tất cả đơn cũ, hệ thống có thể duy trì collection báo cáo:

```text
customer_revenue_by_month
  key: (tenantId, customerId, yearMonth)
  paidOrderCount
  revenue
  updatedAt
  sourceCheckpoint
```

Có hai cách khái quát:

1. **Rebuild theo batch:** chạy pipeline tổng hợp từ nguồn chuẩn và thay/cập nhật kết quả. Cần xem tính đồng nhất của lần xây dựng, thời gian chạy, chi phí, lỗi giữa chừng và xử lý dữ liệu vừa phát sinh.
2. **Incremental projection:** dùng sự kiện đơn hàng và consumer cập nhật số liệu theo `orderId`/`eventId`, có idempotency, version và quy tắc hoàn tiền/hủy. Cần theo dõi checkpoint và độ trễ read model.

**Không tự viết một `$merge` vào production** chỉ vì muốn “cache kết quả”, vì stage này có side effect và giới hạn riêng về collection đích, trường `on`/unique index, khóa trùng, sharding và hành vi failover. Phải có kế hoạch migration, write concern, xử lý lỗi và đối soát. Với dữ liệu quan trọng, lưu `sourceCheckpoint` hoặc thời điểm cập nhật để người dùng biết báo cáo cũ đến mức nào.

So với các mô hình NoSQL khác: Redis sorted set có thể phục vụ bảng xếp hạng được cập nhật bởi ứng dụng, Cassandra thường cần bảng theo access pattern, Neo4j phù hợp khi trọng tâm là duyệt quan hệ, còn MongoDB aggregation thuận tiện để biến đổi document và tổng hợp trên tập đã được lọc. **Không hệ nào miễn phí tính đúng đắn và chi phí đồng bộ giữa nhiều nguồn.**

## 16. Lỗi, timeout, retry và bảo vệ nguồn khi chạy pipeline

Một pipeline đọc có thể chạy lâu vì thiếu index, có group cardinality cao, `$lookup` tốn kém hoặc đang đợi tài nguyên. Java cần phân biệt:

| Trường hợp | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| Pipeline trả **0 dòng** | Có thể không có tài liệu phù hợp hoặc `$count` không sinh output khi rỗng | Trả danh sách rỗng / số 0 theo hợp đồng, không tự gán thành lỗi DB |
| `$group` có `_id: null` | Có tài liệu thiếu khóa nhóm hoặc giá trị null | Xác minh schema, không gọi đó là người dùng hợp lệ |
| Timeout / giới hạn thực thi | Kết quả chưa có hoặc pipeline quá nặng cho deadline | Tối ưu plan, giảm phạm vi, báo lỗi có thể phục hồi; không mặc định 404 |
| MongoDB không có node phù hợp | Lỗi mạng/topology/replica hoặc chính sách đọc không đáp ứng | Retry có giới hạn, circuit breaker, readiness theo phụ thuộc |
| Memory/disk limit | Pipeline đòi quá nhiều tài nguyên hoặc stage không cho spill | Sửa pipeline, giảm group cardinality, chia dữ liệu hoặc read model |
| `$lookup` thiếu user | Join không tìm thấy đối tượng | Chọn chính sách bỏ qua/gắn null/báo dữ liệu không nhất quán |
| `$merge` / `$out` lỗi sau khi bắt đầu | Có thể đã tác động một phần dữ liệu đích theo semantics stage | Không retry như truy vấn thuần; phải có kế hoạch đối soát |

Bảo vệ bằng **deadline**, giới hạn số truy vấn aggregation nặng chạy đồng thời (bulkhead), tránh hàng đợi vô hạn và metric riêng cho nhóm báo cáo. Một pipeline tốn 5 giây ở 1 request/giây có thể chấp nhận trong job nền nhưng gây suy thoái nghiêm trọng ở 500 request/giây.

### 16.1. Retry chỉ an toàn khi hiểu phạm vi và kết quả

Với truy vấn thuần đọc, retry có giới hạn có thể hợp lý nếu lỗi tạm thời và còn thời gian; nhưng retry một pipeline scan lớn trong lúc nguồn đã quá tải có thể làm tình trạng nặng thêm. Nếu pipeline có `$merge`/`$out`, nó là thao tác ghi, cần idempotency/quy tắc thay thế và đối soát riêng. Không đánh đồng `aggregate()` với một lời gọi hoàn toàn không có side effect.

Một báo cáo quan trọng cũng cần biểu diễn **kỳ thống kê, thời điểm chốt, điều kiện lọc, currency và độ mới dữ liệu** trong response hoặc metadata. Hai kết quả cùng tổng tiền nhưng dùng thời điểm/điều kiện khác nhau không nhất thiết có thể so sánh trực tiếp.

## 17. Bài tập thực hành: dashboard tiến độ học tập

Một nền tảng học tập Java lưu collection `lesson_events`:

```javascript
{
  _id: "evt-900",
  tenantId: "t1",
  userId: "u42",
  courseId: "c17",
  lessonId: "l03",
  type: "LESSON_COMPLETED",
  occurredAt: ISODate("2026-11-29T09:30:00Z"),
  durationSeconds: 480,
  tags: ["java", "nosql"]
}
```

Dashboard cần:

1. Đếm số `LESSON_COMPLETED` theo `courseId` trong tenant hiện tại và tháng được chọn.
2. Tính tổng `durationSeconds` theo `userId`; không đếm event không hợp lệ hoặc giá trị âm như thời gian học thật.
3. Nhóm sự kiện theo ngày ở `Asia/Ho_Chi_Minh` rồi sắp theo ngày tăng dần.
4. Tìm top 5 tags xuất hiện nhiều nhất trong một course; không nhầm số tag với số event duy nhất.
5. Lấy `displayName` từ collection `users` khi đã nhóm, kiểm tra cùng tenant và index của khóa join.
6. Trả cả trang dữ liệu và tổng số dòng phù hợp; cân nhắc `$facet` và giới hạn memory.
7. Triển khai bằng Java Sync Driver, dùng `List<Bson>`, cursor đóng đúng vòng đời, `maxTime` và DTO kết quả.
8. Quan sát query plan; không lạm dụng `allowDiskUse` để che quét toàn bộ dữ liệu.

**Gợi ý:**

- Bắt đầu bằng `$match`: tenant, course, type, khoảng `occurredAt` ở dạng BSON Date.
- Dùng `$group` cho đếm/tổng, `$dateTrunc` cho bucket ngày và `$sort` cho thứ tự.
- Muốn top tags, dùng `$unwind: "$tags"` rồi nhóm và đếm, sắp giảm dần, `$limit: 5`. Nếu một event có tag trùng trong cùng array, xác định phải đếm xuất hiện hay đếm event duy nhất.
- Với người dùng có nhiều event, hãy tránh `$push: "$$ROOT"` thành một document khổng lồ.
- Index ứng viên cho lọc: `{tenantId:1, courseId:1, type:1, occurredAt:1}`; phải đối chiếu với truy vấn và dữ liệu thật.
- Nếu kết quả dùng cho xác nhận hoàn thành bài ngay sau khi lưu, cân nhắc read concern/source hoặc causal session để tránh đọc read model/replica cũ.

### 17.1. Kiểm tra lại dữ liệu mẫu đơn hàng

Trước khi kết thúc, hãy tự tính tay với `orders` ở phần 2:

| Câu hỏi | Kết quả kỳ vọng |
| --- | --- |
| Có bao nhiêu đơn `PAID` của `t1`? | 3 |
| Doanh thu `PAID` của `u42`? | `120.50 + 35.00 = 155.50` |
| Doanh thu `PAID` của `u55`? | `70.00` |
| Có bao nhiêu document sau `$unwind` của ba đơn `PAID`? | 4 dòng hàng |
| Tổng số unit của SKU `C17`? | 3 |
| Tổng giá trị dòng hàng `C17`? | `2×50.00 + 1×70.00 = 170.00` |
| Tổng số đơn của `u42` nếu quên lọc status? | 3, bao gồm đơn `CANCELLED` |

Nếu kết quả khác, hãy kiểm tra thứ tự `$match`, `$unwind`, `$group`, cách xử lý currency/Decimal128, điều kiện tenant và kiểu dữ liệu trước khi nghi ngờ driver.

## 18. Checklist cho một aggregation pipeline đáng tin cậy

1. **Ý định:** API muốn đọc danh sách gốc, thống kê trên toàn tập, top N hay materialized report?
2. **Phạm vi:** Có lọc `tenantId`, trạng thái, khoảng thời gian và quyền truy cập tại nguồn không?
3. **Stage:** Thứ tự `$match`, `$unwind`, `$group`, `$project`, `$sort`, `$limit` có giữ đúng công thức không?
4. **Đơn vị đếm:** `$sum: 1` đang đếm đơn, dòng hàng, event hay khách hàng? Có phải đếm distinct?
5. **Số học:** Kiểu Decimal128/currency, giá trị null, dữ liệu sai kiểu, rounding và refund được quy định rõ chưa?
6. **Thời gian:** Filter và grouping có cùng múi giờ/kỳ báo cáo; có khóa phá hòa cho sort?
7. **Hiệu năng:** `explain` có index cho filter/sort thích hợp, có quét rộng hoặc sort/group/cardinality lớn không?
8. **Memory:** Có dùng `$push` mảng khổng lồ, `$facet` quá lớn, `$lookup` thiếu index hay data spill?
9. **Phân tán:** Shard targeting, read preference/read concern, độ mới replica và snapshot có đáp ứng hợp đồng?
10. **Java:** Có dùng BSON builder/codec đúng kiểu, cursor đóng, timeout tổng và mapping DTO rõ ràng không?
11. **Lỗi:** Kết quả rỗng khác timeout; pipeline ghi bằng `$merge`/`$out` cần cách xử lý riêng không?
12. **Kiểm chứng:** Có test với dữ liệu mẫu và dữ liệu lớn, cả ngày biên timezone, đơn bị hủy, array rỗng, dữ liệu thiếu và tenant khác không?

## 19. Kết luận

**MongoDB aggregation pipeline là một chương trình xử lý dữ liệu theo chuỗi stage, không chỉ là một câu `find` dài hơn.** `$match` chọn tập đầu vào; `$set`/`$project` biến đổi hình dạng và tính trường; `$unwind` thay đơn vị xử lý từ tài liệu sang phần tử mảng; `$group` và accumulator gom giá trị theo khóa; `$sort`/`$limit` chọn thứ tự và lượng kết quả; `$lookup`/`$facet` phục vụ bài toán ghép và nhiều phép tổng hợp khi thật sự cần.

Khi viết Java, hãy bắt đầu bằng **định nghĩa đúng của chỉ số nghiệp vụ**, sau đó xây pipeline từ các stage có phạm vi rõ ràng, đo hiệu năng và gắn chính sách nhất quán/timeout. Một pipeline chỉ trả 20 dòng chưa chắc rẻ; một kết quả cộng tổng chính xác về cú pháp chưa chắc đúng nghiệp vụ nếu tính sai đơn vị, thời gian hoặc tenant. Sự khác biệt giữa một báo cáo chạy được và một truy vấn NoSQL đáng tin cậy nằm ở **ngữ nghĩa được kiểm chứng, đường truy cập hiệu quả và khả năng vận hành khi dữ liệu phát triển**.
