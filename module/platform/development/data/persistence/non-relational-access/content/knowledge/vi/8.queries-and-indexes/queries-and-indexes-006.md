# Thứ tự ổn định và biến động dữ liệu giữa các trang

## 1. Bài toán: cùng một danh sách nhưng trang tiếp theo có thể khác

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập nhiều mô hình NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Khi danh sách có hàng nghìn đến hàng triệu phần tử, API thường trả từng trang. Nhưng giữa hai lần gọi API, hệ thống có thể tiếp tục nhận bản ghi mới, xóa bản ghi cũ, sửa thời điểm hoặc thay đổi mức ưu tiên. Kết quả phân trang vì thế không cố định.

Giả sử API hiển thị các sự kiện mới nhất, sắp theo `createdAt` giảm dần. Tại thời điểm đọc trang đầu, dữ liệu là:

| Thứ tự | ID | createdAt (giá trị minh họa) |
|---:|---|---:|
| 1 | A | 100 |
| 2 | B | 99 |
| 3 | C | 98 |
| 4 | D | 97 |
| 5 | E | 96 |
| 6 | F | 95 |

Với kích thước trang là 3, trang đầu chứa **A, B, C**. Trước khi người dùng yêu cầu trang thứ hai, hệ thống chèn thêm **X** có `createdAt = 101`. Danh sách mới là **X, A, B, C, D, E, F**.

| Cách lấy trang thứ hai | Kết quả | Vấn đề hoặc lợi ích |
|---|---|---|
| Bỏ qua 3 bản ghi đầu của danh sách hiện tại (offset 3) | C, D, E | C bị lặp vì bản ghi mới X đã đẩy vị trí các phần tử |
| Tiếp tục sau khóa cuối của trang trước (keyset: `createdAt < 98`) | D, E, F | Không lặp C trong tình huống **chèn dữ liệu mới ở phía trước** |

Ví dụ trên chưa có hai bản ghi trùng thời gian. Thực tế, nhiều sự kiện có thể cùng `createdAt`, khiến điều kiện chỉ dựa trên thời gian không đủ. Ngoài ra, nếu một bản ghi **đổi thời gian sắp xếp** thì keyset cũng có thể bỏ sót hoặc lặp nó. Đây là hai vấn đề cần giải quyết riêng:

1. **Thứ tự xác định (deterministic total order):** khi dữ liệu không đổi, một bản ghi phải có vị trí xác định đối với các bản ghi khác.
2. **Tính nhất quán qua nhiều lần đọc:** khi dữ liệu thay đổi, người dùng muốn danh sách trực tiếp (live) hay một ảnh chụp cố định (snapshot)?

Một câu lệnh `sort` hoặc `ORDER BY` chỉ giải quyết phần đầu nếu bộ khóa sắp xếp đủ phân biệt mọi bản ghi. Nó không tự đóng băng tập dữ liệu cho toàn bộ phiên phân trang.

## 2. Thế nào là thứ tự ổn định?

Giả sử danh sách đơn hàng được sắp theo `createdAt DESC`. Hai đơn có cùng thời điểm:

```text
o-100  createdAt = 2026-11-29T09:00:00Z
o-101  createdAt = 2026-11-29T09:00:00Z
```

Nếu chỉ sắp theo `createdAt`, tiêu chí này không xác định được đơn nào đứng trước. Database có thể trả hai bản ghi bằng nhau ở những vị trí khác nhau tùy execution plan, shard/replica, cập nhật hoặc cách thực thi. Khi lấy trang ở hai request riêng, việc hoán đổi vị trí có thể dẫn tới lặp hoặc thiếu bản ghi **ngay cả khi không có insert/delete đáng kể**.

Giải pháp là thêm **khóa phân xử (tie-breaker)** duy nhất và có thể so sánh nhất quán:

```text
ORDER BY createdAt DESC, id DESC
```

Với mỗi cặp bản ghi khác nhau, ít nhất một thành phần của khóa sắp xếp phải khác nhau. Nếu `id` là duy nhất trong tập đang xem và có kiểu dữ liệu/so sánh ổn định, cặp `(createdAt, id)` tạo ra thứ tự toàn phần.

### 2.1. Điều kiện của một khóa sắp xếp tốt

| Yêu cầu | Vì sao quan trọng? |
|---|---|
| Có thứ tự được xác định | Mọi bản ghi được so sánh theo cùng tiêu chí |
| Có khóa phân xử duy nhất | Tránh mơ hồ khi nhiều bản ghi có cùng giá trị chính |
| Có kiểu và chuẩn hóa nhất quán | String, số, timestamp, timezone và collation khác nhau có thể tạo thứ tự khác |
| Ưu tiên bất biến trong phiên phân trang | Nếu sort key đổi, bản ghi có thể đi qua ranh giới trang |
| Có thể dựng điều kiện tiếp nối | Cursor cần xác định rõ những bản ghi đứng sau vị trí đã xem |
| Phù hợp chỉ mục/cấu trúc lưu trữ | Thứ tự đúng mà phải quét hoặc sort dữ liệu quá lớn vẫn không đáp ứng tải |

**Không giả định `createdAt` là duy nhất.** Timestamp có thể được làm tròn đến mili giây hoặc được sinh đồng thời trên nhiều node. **Không giả định ID được tạo theo thứ tự thời gian**: một ID như UUID ngẫu nhiên có thể dùng để phân xử thứ tự, nhưng không diễn đạt thời gian tạo.

Với tập dữ liệu có `null`, missing, nhiều kiểu số, chuỗi có dấu hoặc timezone khác nhau, cần định nghĩa rõ cách chuẩn hóa và thứ tự của chúng. Ví dụ: chuyển timestamp sang UTC và cùng một kiểu BSON/CQL; trong hệ thống nhiều tenant, áp dụng filter tenant trước khi phân trang. Nếu dùng collation không phân biệt hoa/thường cho tên, vẫn cần ID để phân xử các tên được xem là tương đương.

### 2.2. Khóa sắp xếp và chỉ mục cần thiết

Sắp xếp ổn định **không tự đồng nghĩa với truy vấn nhanh**. Ví dụ MongoDB với điều kiện `tenantId` và thứ tự giảm dần theo thời điểm, ID:

```javascript
db.events.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});

db.events.find({ tenantId: "tenant-7" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

Chỉ mục ghép là một phương án để đánh giá trên mẫu truy vấn này. Cần dùng `explain("executionStats")` để xác nhận plan, số bản ghi đã xem xét và chi phí. Nếu truy vấn thêm điều kiện lọc hoặc sắp theo trường khác, chỉ mục đang có chưa chắc vẫn là lựa chọn hiệu quả.

## 3. Offset pagination và keyset pagination

### 3.1. Offset: lấy “vị trí thứ N” của tập hiện tại

Offset pagination dùng chỉ số trang và kích thước trang:

```text
page = 2, size = 20
offset = (page - 1) * size = 20
```

Ví dụ MongoDB:

```javascript
db.events.find({ tenantId: "tenant-7" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(20)
  .limit(20);
```

Offset thuận tiện cho giao diện muốn nhảy đến trang theo số. Tuy nhiên, nó phụ thuộc **vị trí tương đối của bản ghi tại thời điểm mỗi request**. Nếu chèn/xóa bản ghi phía trước, phần tử ở offset 20 thay đổi. Với offset sâu, database còn phải xử lý việc bỏ qua nhiều kết quả, gây chi phí tăng theo vị trí trang.

Thứ tự có khóa phân xử giúp kết quả ổn định **trong cùng một trạng thái dữ liệu** nhưng vẫn không xử lý được dịch chuyển vị trí vì insert/delete giữa hai request.

### 3.2. Keyset/cursor: tiếp tục sau “khóa cuối đã thấy”

Keyset (còn gọi là seek pagination) dùng giá trị sắp xếp cuối cùng của trang trước làm điểm bắt đầu. Với thứ tự `createdAt DESC, _id DESC`, điều kiện lấy những bản ghi **đứng sau** khóa cuối `(lastCreatedAt, lastId)` là:

```text
createdAt < lastCreatedAt
OR
(createdAt = lastCreatedAt AND id < lastId)
```

Với thứ tự tăng dần, dấu so sánh đảo lại thành `>`. Nếu sort hỗn hợp tăng/giảm theo các trường khác nhau, điều kiện lexicographic phải được dựng theo từng chiều tương ứng; không thể đổi dấu một cách máy móc.

Keyset có các tính chất:

- Không phụ thuộc số phần tử đứng **trước** cursor, nên thường ổn định hơn offset khi có bản ghi mới chen vào đầu feed.
- Có thể tận dụng chỉ mục phù hợp với điều kiện và thứ tự, tránh bỏ qua lượng offset rất lớn.
- Không hỗ trợ nhảy ngẫu nhiên đến “trang 500” chỉ bằng số trang nếu chưa có cursor/anchor tương ứng.
- Không tạo snapshot; các bản ghi đổi sort key hoặc bị xóa giữa hai request vẫn ảnh hưởng kết quả.

### 3.3. Đọc thêm một phần tử để biết còn trang kế tiếp

Nếu API trả 20 bản ghi, nhiều trường hợp có thể query **21 bản ghi** để xác định có trang tiếp:

1. Truy vấn với `limit = pageSize + 1`.
2. Lấy **tối đa 20 bản ghi đầu** làm dữ liệu trả về.
3. Nếu đã nhận được bản ghi thứ 21, đặt `hasNext = true`.
4. Tạo cursor từ **bản ghi cuối đã trả cho người dùng**, không phải phần tử thứ 21 bị giữ lại.

Lấy cursor từ phần tử “đọc thêm” sẽ vô tình bỏ qua phần tử đó ở request tiếp theo. Cách này chỉ phản ánh việc có bản ghi tiếp theo ở thời điểm query; nó không bảo đảm bản ghi đó vẫn tồn tại khi client gọi trang kế.

## 4. Dữ liệu thay đổi giữa các trang ảnh hưởng thế nào?

Trong hệ thống ghi liên tục, nên phân tích riêng từng loại biến động:

| Biến động sau khi đã đọc trang 1 | Offset | Keyset theo khóa bất biến |
|---|---|---|
| Chèn bản ghi mới **trước** vị trí đang đọc | Dễ lặp bản ghi cuối của trang trước | Thường không làm lặp phần đã đọc; bản ghi mới phía trước không nằm trong các trang tiếp theo |
| Xóa bản ghi **trước** vị trí đang đọc | Có thể bỏ qua bản ghi chưa thấy vì offset dịch về trước | Thường không dịch điểm tiếp nối |
| Chèn bản ghi mới **sau** cursor | Có thể xuất hiện trong các trang sau | Có thể xuất hiện nếu nằm sau cursor; không phải snapshot |
| Xóa bản ghi chưa đọc ở phía sau | Tập kết quả thu hẹp | Tập kết quả thu hẹp |
| Sửa trường dùng để sắp xếp | Có thể lặp hoặc bỏ sót | **Vẫn có thể lặp hoặc bỏ sót** khi bản ghi đi qua cursor |
| Thay giá trị trường không ảnh hưởng filter/sort | Nội dung kết quả có thể mới hơn | Nội dung kết quả có thể mới hơn; thứ tự ít bị ảnh hưởng hơn |
| Thay thuộc tính thuộc điều kiện lọc | Tập kết quả có thể thêm/bớt bản ghi | Tập kết quả cũng có thể thêm/bớt bản ghi |

**Phản ví dụ với keyset:** Trang đầu là A(100), B(99), C(98). Sau đó E tăng `createdAt` từ 96 lên 102, nên E chuyển lên phía trước cursor C(98). Trang tiếp theo với điều kiện `createdAt < 98` sẽ đọc D và F, **bỏ sót E** dù E từng thuộc tập kết quả ban đầu.

Chiều ngược lại, nếu A sau khi đã được trả bị giảm thời gian từ 100 xuống 94, A có thể xuất hiện lần nữa ở trang sau. **Khóa phân xử duy nhất chỉ loại bỏ sự mơ hồ ở cùng một thời điểm**, không ngăn bản ghi đang thay đổi đi qua ranh giới cursor.

### 4.1. Cần định nghĩa “đúng” theo mục đích sản phẩm

| Loại danh sách | Hợp đồng phù hợp | Chiến lược bắt đầu |
|---|---|---|
| News feed, hoạt động gần nhất | Ưu tiên cập nhật liên tục; chấp nhận bản ghi mới cần refresh để thấy | Keyset theo khóa thời gian bất biến + ID; nút “tải mục mới” |
| Danh sách quản trị | Chấp nhận dữ liệu thay đổi; tránh lặp trong phiên nếu có thể | Keyset, filter/sort rõ ràng, cân nhắc dedup ở client |
| Export báo cáo tại thời điểm chốt | Muốn tập kết quả nhất quán, không thiếu/lặp do cập nhật | Snapshot/transaction phù hợp, hoặc materialize danh sách ID |
| Lịch sử sự kiện bất biến | Ghi append-only, sort key không sửa | Keyset hoặc paging state theo partition; thiết kế policy cho late-arriving events |
| Danh sách có thứ tự theo điểm động | Điểm có thể liên tục thay đổi | Cố định “ranking version”/snapshot kết quả theo phiên khi yêu cầu không lặp |

Không có cơ chế phân trang nào phù hợp mọi nghiệp vụ. Nếu cần “toàn bộ tập kết quả đúng tại thời điểm T”, **chỉ dùng keyset và chỉ mục là chưa đủ**. Cần thêm bảo đảm về dữ liệu được quan sát: snapshot, dữ liệu bất biến, phiên bản kết quả hoặc danh sách ID đã được cố định.

### 4.2. Các chiến lược tăng tính ổn định

**Khóa bất biến:** dùng `eventSequence`, `createdAt` được ghi một lần hoặc ID có thứ tự đã được kiểm soát. Tránh sắp theo `updatedAt` nếu mục tiêu là phân trang lịch sử không đổi thứ tự.

**High-water mark:** tại trang đầu, ghi nhớ mốc lớn nhất được phép xuất hiện ở các trang sau, ví dụ `sequence <= maxSequenceAtStart`. Điều này ngăn các phần tử có sequence mới hơn xuất hiện, nhưng **không** đóng băng cập nhật/xóa hoặc bản ghi cũ đến muộn. Nếu ID/sequence được gán trước rồi ghi trễ, mốc này cũng không nhất thiết tạo snapshot.

**Đóng băng danh sách ID:** tạo tập ID/điểm xếp hạng tại thời điểm bắt đầu, lưu kết quả có TTL rồi phân trang trên tập này. Cần ngân sách bộ nhớ, giới hạn số kết quả, xử lý phần tử bị xóa và quyền truy cập theo tenant/người dùng.

**Snapshot do database hỗ trợ:** nếu có transaction hoặc snapshot read phù hợp, có thể đọc nhiều trang trong cùng một ảnh chụp. Cần đánh giá thời gian duy trì snapshot, isolation, chi phí và việc giữ transaction qua nhiều HTTP request; thường không hợp lý cho người dùng duyệt rất lâu.

**Dedup theo ID:** client/server có thể loại bản ghi đã hiển thị, nhưng điều đó chỉ xử lý lặp **mà không tự khôi phục bản ghi bị bỏ sót**. Không nên trình bày dedup như giải pháp snapshot.

## 5. MongoDB: sort toàn phần và seek pagination

MongoDB cung cấp `find`, `sort`, `skip`, `limit`, chỉ mục và các loại read concern. Với lịch sử dữ liệu theo tenant, có thể thiết kế thứ tự `createdAt DESC, _id DESC`.

### 5.1. Trang đầu và trang sau bằng MongoDB query

Giả định `createdAt` được lưu là BSON Date, `_id` là String duy nhất, mọi document cần hiển thị có đủ hai trường. Chỉ mục dự kiến:

```javascript
db.events.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});

// Trang đầu, cần trả 20 mục: lấy 21 để xác định hasNext.
db.events.find(
  { tenantId: "tenant-7" },
  { _id: 1, createdAt: 1, eventType: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(21);
```

Giả sử bản ghi cuối **đã trả** có `createdAt = 2026-11-29T09:00:00Z` và `_id = "evt-42"`:

```javascript
const cursorTime = ISODate("2026-11-29T09:00:00Z");
const cursorId = "evt-42";

db.events.find(
  {
    tenantId: "tenant-7",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  },
  { _id: 1, createdAt: 1, eventType: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(21);
```

Điều kiện `$or` mô tả thứ tự lexicographic của cặp `(createdAt, _id)`. Nó giữ bản ghi có timestamp trùng với bản ghi cuối nhưng có ID nhỏ hơn theo cùng quy tắc so sánh. **Không chỉ lọc `createdAt < cursorTime`**, vì như vậy sẽ bỏ qua mọi bản ghi trùng thời điểm còn chưa được trả.

Nếu `_id` lưu dưới dạng BSON ObjectId, cursor phải mang lại ObjectId đúng kiểu, không chuyển tùy ý thành String trong so sánh. Nếu dùng collation hoặc có nhiều kiểu dữ liệu trong cùng trường, cần đảm bảo biểu diễn trong token và phép so sánh tương thích với query ban đầu.

### 5.2. Java với MongoDB Sync Driver

Ví dụ xây điều kiện trang kế tiếp một cách tường minh:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

record EventCursor(Date createdAt, String id) {}

final class MongoEventPages {
  static List<Document> readPage(
        MongoCollection<Document> events,
        String tenantId,
        EventCursor after,
        int pageSize) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid pageSize");
    }

    Bson filter = Filters.eq("tenantId", tenantId);
    if (after != null) {
        Bson afterCursor = Filters.or(
            Filters.lt("createdAt", after.createdAt()),
            Filters.and(
                Filters.eq("createdAt", after.createdAt()),
                Filters.lt("_id", after.id())));
        filter = Filters.and(filter, afterCursor);
    }

    return events.find(filter)
        .projection(Projections.include("_id", "createdAt", "eventType"))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .limit(pageSize + 1)
        .into(new ArrayList<>());
  }
}
```

Trong tầng service, cắt phần tử bổ sung, xác định `hasNext` rồi tạo token từ cặp `createdAt, _id` của bản ghi **cuối được trả**. Kết quả cursor cần được mã hóa/ký hoặc kiểm tra tính toàn vẹn theo chính sách API. Đoạn mã giả định tài khoản database chỉ đọc dữ liệu được phép và filter tenant do server lấy từ danh tính xác thực, không tin tenantId do client tự chọn.

### 5.3. Tính nhất quán qua các lần đọc MongoDB

Một truy vấn có read concern thích hợp có thể cung cấp bảo đảm về dữ liệu trả ở *lần đọc đó*. Nhưng **hai HTTP request thực hiện hai truy vấn riêng không tự chia sẻ cùng một snapshot**, ngay cả khi mỗi request có `sort` cố định hay dùng read concern `majority`.

Khi thực sự cần chụp một tập kết quả tại thời điểm xác định, xem xét transaction/snapshot read phù hợp với topology và phiên bản MongoDB, hoặc materialize danh sách ID/phiên bản kết quả. Đừng giữ transaction dài trong suốt nhiều phút người dùng lật trang mà không đánh giá timeout, tài nguyên, replication và giới hạn vận hành.

Với API live feed, keyset thường đủ cho trải nghiệm hợp lý nếu sort key bất biến. Dù vậy, insert có khóa cũ hơn cursor, xóa hoặc cập nhật vẫn có thể làm tập kết quả thay đổi. Cần định nghĩa có chấp nhận điều đó hay không.

## 6. Redis: thứ tự của sorted set và ranh giới theo score

Trong Redis, một danh sách xếp hạng hoặc feed có thể dùng **sorted set (ZSET)**. Mỗi member có score, các member được sắp theo score; khi score trùng nhau, Redis dùng thứ tự từ điển của member để phân xử theo quy tắc của sorted set. Đây là một cơ chế khác với câu truy vấn `ORDER BY` trên document.

Ví dụ dữ liệu feed:

```text
ZADD feed:tenant-7 100 event-100
ZADD feed:tenant-7 101 event-101
ZADD feed:tenant-7 102 event-102
ZADD feed:tenant-7 103 event-103
```

Đọc ba mục mới nhất theo thứ tự score giảm dần bằng cú pháp Redis hỗ trợ `ZRANGE ... BYSCORE REV`:

```text
ZRANGE feed:tenant-7 +inf -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

Nếu trang đầu trả các score 103, 102, 101 và score **được bảo đảm duy nhất**, trang tiếp có thể dùng điều kiện upper bound loại trừ 101:

```text
ZRANGE feed:tenant-7 (101 -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

Ký hiệu `(101` nghĩa là **score nhỏ hơn 101**, không lấy chính 101. Khi có thêm event score 104 ở đầu, truy vấn trang sau vẫn bắt đầu ở các score thấp hơn 101. Đây là keyset theo score trong trường hợp **score duy nhất và không bị sửa**.

### 6.1. Bẫy khi nhiều member có cùng score

Giả sử nhiều sự kiện dùng timestamp tính bằng giây làm score:

```text
ZADD feed:tenant-7 1700000100 event-A
ZADD feed:tenant-7 1700000100 event-B
ZADD feed:tenant-7 1700000100 event-C
ZADD feed:tenant-7 1700000099 event-D
```

Nếu trang đầu chỉ chứa A và B tại score 1700000100, dùng `(1700000100` cho trang tiếp sẽ **bỏ qua C**. Redis đã có thứ tự phân xử giữa các member cùng score, nhưng **cursor chỉ mang score không lưu vị trí bên trong nhóm trùng score**.

Cần lựa chọn rõ một phương án:

- **Tạo score duy nhất và bất biến:** ví dụ sequence tăng đơn điệu dành riêng cho feed; sau đó dùng exclusive score bound. Redis lưu ZSET score là số dấu phẩy động double, nên các số nguyên chỉ được biểu diễn chính xác trong khoảng an toàn tới `2^53`; không tạo sequence vượt giới hạn này mà kỳ vọng chính xác tuyệt đối.
- **Cursor chứa cả score và member:** tự cài đường truy cập bảo đảm so sánh cặp khóa, hoặc dùng cấu trúc/cơ chế phù hợp để tiếp tục trong nhóm score trùng. Không chỉ gắn member vào token rồi gửi cùng một câu lệnh `BYSCORE` và coi như Redis tự hiểu tie-breaker đó.
- **Lưu danh sách kết quả cố định:** chụp các ID cho một phiên truy cập, phù hợp khi cần thứ tự ổn định dù score thay đổi hoặc có nhiều tie.

Nếu dùng sequence do `INCR` sinh ra, nên thiết kế bước **cấp sequence và thêm member** an toàn trước cạnh tranh và retry. Hai lệnh độc lập có thể tạo khoảng thời gian sequence đã cấp nhưng member chưa được thêm; xử lý trễ có thể khiến một member có sequence thấp xuất hiện sau khi client đã đi qua cursor. Có thể dùng script/transaction phù hợp để kết hợp các thao tác với key nằm đúng hash slot trong Redis Cluster, đồng thời thiết kế idempotency khi ghi lặp.

### 6.2. Vị trí theo rank cũng có thể dịch chuyển

Redis có thể đọc theo vị trí của ZSET bằng `ZRANGE`/`ZREVRANGE` theo rank. Đây tương tự offset: nếu có member mới hoặc score thay đổi trước vị trí đang đọc, rank của các phần tử phía sau sẽ dịch chuyển. **Sorted set giữ thứ tự tại thời điểm lệnh chạy**, không tự bảo đảm nhiều lệnh đọc là một snapshot bất biến.

Nếu ZSET chỉ chứa ID và dữ liệu chi tiết nằm ở hash/JSON key khác, việc đọc rank/score rồi lấy chi tiết là nhiều thao tác. Trong khoảng giữa, ID có thể bị xóa hoặc hash đã cập nhật, tạo kết quả thiếu hoặc lệch phiên bản. Phải quy định hành vi khi cache miss, dữ liệu đã hết TTL, và khi có thay đổi điểm xếp hạng.

Với ứng dụng Java, có thể dùng Spring Data Redis `ZSetOperations` hoặc các lệnh driver tương đương, nhưng cần kiểm tra API hiện có hỗ trợ **exclusive score bound** và tie-break theo đúng quy tắc mong muốn. Không thay thế điều kiện exclusive bằng hàm lấy khoảng bao gồm score cuối rồi mong không có lặp.

## 7. Cassandra: thứ tự clustering trong partition và paging state

Cassandra (wide-column) ưu tiên đọc dữ liệu bằng **partition key**; các hàng trong một partition được tổ chức theo **clustering columns**. Thứ tự này là một phần của thiết kế bảng, không phải khả năng sort tùy ý trên mọi thuộc tính.

Ví dụ bảng lịch sử sự kiện theo thiết bị và ngày:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Ở đây:

- `(device_id, day_bucket)` là **partition key ghép**.
- `occurred_at` và `event_id` là **clustering columns**.
- Trong mỗi partition, thứ tự cấu hình giảm dần theo cả hai clustering columns. `event_id` phân biệt những hàng có cùng timestamp trong phạm vi partition (giả sử event ID khác nhau).

Truy vấn phù hợp:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29';
```

Khi điều kiện định vị đúng một partition, dữ liệu được đọc theo clustering order tương ứng. Nhưng yêu cầu “sắp xếp mọi sự kiện trên toàn cluster theo thời gian” **không tự có lời giải** từ thứ tự trong từng partition. Nếu cần một feed toàn hệ thống, phải thiết kế read model riêng, hợp nhất nhiều nguồn có quy tắc thứ tự toàn phần, hoặc chọn kho khác có access path phù hợp.

### 7.1. Driver pagination không giống offset

Cassandra Java Driver hỗ trợ phân trang kết quả với **page size** và trạng thái đọc tiếp, thường gọi là **paging state**. Nó giúp driver tiếp tục lấy kết quả từ truy vấn đang phân trang, không cung cấp phép nhảy tự do tới trang số 500 bằng offset như một bảng SQL truyền thống.

Ví dụ Java Driver 4.x với API asynchronous:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, event_type " +
        "FROM events_by_device " +
        "WHERE device_id = ? AND day_bucket = ?")
    .addPositionalValues(
        deviceId, java.time.LocalDate.of(2026, 11, 29))
    .setPageSize(20)
    .build();

AsyncResultSet first = session.executeAsync(statement)
    .toCompletableFuture()
    .join();

for (Row row : first.currentPage()) {
    // Map row -> EventSummary; chỉ duyệt page hiện tại.
}

if (first.hasMorePages()) {
    AsyncResultSet second = first.fetchNextPage()
        .toCompletableFuture()
        .join();
    // Xử lý second.currentPage().
}
```

Mã dùng `session` kiểu `CqlSession` đã được tạo bên ngoài; `java.time.LocalDate` phù hợp với CQL `date` trong những driver hỗ trợ mapping tương ứng. Nếu driver hoặc môi trường dùng kiểu date khác, phải bind đúng codec. Trong ứng dụng web không nên gọi `join()` trên event loop; ví dụ chủ yếu minh họa API lấy các trang của driver.

**Paging state là trạng thái do driver/backend tạo**, không phải chỉ số hàng ổn định và không nên để client tùy ý chỉnh sửa. Nếu truyền qua HTTP, cần ràng buộc với query parameters và danh tính người dùng, giới hạn thời gian sử dụng, kiểm tra định dạng và tính tương thích của driver. Khi thay đổi CQL, tham số, page size, driver/version hoặc dữ liệu, không được mặc định paging state vẫn sử dụng an toàn và cho kết quả y nguyên.

### 7.2. Thứ tự trong một partition vẫn chịu thay đổi dữ liệu

Nếu ghi thêm sự kiện mới vào đầu partition trong lúc client đang lấy trang, hoặc cập nhật/xóa một hàng, các trang có thể phản ánh trạng thái dữ liệu khác nhau. **Paging state không tự tạo snapshot nhất quán qua nhiều lần fetch**. Cơ chế nhất quán đọc theo replica và các thao tác ghi của Cassandra có bảo đảm riêng; cần chọn consistency level theo nghiệp vụ nhưng không được suy ra nó đóng băng danh sách.

Tình huống sự kiện IoT cần cân nhắc **late-arriving events**: một sự kiện xảy ra từ 10 phút trước nhưng đến hệ thống sau thời điểm user đã lướt qua mốc đó. Nếu clustering theo `occurred_at`, sự kiện sẽ được thêm vào “phía sau” vị trí tương ứng và có thể xuất hiện hoặc bị bỏ lỡ tùy thời điểm cursor. Nếu nghiệp vụ muốn thứ tự **ingestion** thay vì thời điểm thực tế, thiết kế clustering theo sequence/ingestedAt theo quy tắc thích hợp và mô tả cách so sánh.

Với yêu cầu export nhất quán lớn, có thể cần quy trình snapshot dữ liệu, bảng kết quả cố định, watermark kết hợp dữ liệu append-only hoặc cơ chế đồng bộ khác. Không dựa vào một paging state để kết luận “đã đọc đúng toàn bộ bản ghi tồn tại tại thời điểm bắt đầu”.

### 7.3. Phân vùng, phân trang và hiệu năng

Cần kiểm tra partition lớn, bucket theo ngày/giờ, tombstone, TTL, số lần fetch và consistency level. Dù truy vấn có `LIMIT` hoặc page size nhỏ, partition quá nóng và nhiều tombstone vẫn có thể làm tăng độ trễ. Việc chia partition theo ngày giúp giới hạn kích thước nhưng khiến truy vấn kéo dài nhiều ngày phải **tự hợp nhất kết quả**; thứ tự tổng thể không tự hình thành chỉ bằng việc nối từng trang của các partition.

## 8. Neo4j: ORDER BY rõ ràng trước LIMIT và phân trang

Trong graph, database có thể duyệt node hoặc relationship theo nhiều execution plan khác nhau. **Không có `ORDER BY`, thứ tự của các dòng kết quả Cypher không được xem là hợp đồng ổn định**, kể cả khi lần thử đầu tình cờ trả cùng một thứ tự.

Giả sử hệ thống muốn phân trang danh sách người dùng của một tenant theo thời điểm tạo, lấy thuộc tính `userId` là ID ổn định và duy nhất trong tenant:

```cypher
CREATE INDEX user_tenant_created IF NOT EXISTS
FOR (u:User)
ON (u.tenantId, u.createdAt, u.userId);

MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND u.createdAt IS NOT NULL
  AND u.userId IS NOT NULL
RETURN u.userId AS id,
       u.createdAt AS createdAt,
       u.displayName AS displayName
ORDER BY createdAt DESC, id DESC
LIMIT $pageSize;
```

Index ghép là **ứng viên cần đo bằng `PROFILE`**, không phải cam kết rằng query planner luôn bỏ qua bước sort. Việc định nghĩa unique property/constraint cho ID nghiệp vụ và các loại dữ liệu timestamp nhất quán là trách nhiệm thiết kế dữ liệu.

### 8.1. Tạo điều kiện seek tương ứng với thứ tự

Giả sử cursor chứa thời điểm và ID của bản ghi cuối đã trả:

```cypher
MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND (
    u.createdAt < $cursorAt
    OR (
      u.createdAt = $cursorAt
      AND u.userId < $cursorId
    )
  )
RETURN u.userId AS id,
       u.createdAt AS createdAt,
       u.displayName AS displayName
ORDER BY createdAt DESC, id DESC
LIMIT $pageSize;
```

Ở đây `$cursorAt` phải được bind bằng cùng loại temporal mà property `createdAt` đang dùng; `$cursorId` là String theo cùng quy tắc so sánh với `userId`. Điều kiện chỉ đúng khi sort keys của các bản ghi đủ ổn định và ID duy nhất trong tập kết quả. Đối với trang đầu, thực hiện truy vấn không có điều kiện cursor.

Ví dụ dùng Neo4j Java Driver:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.Driver;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;

record UserItem(String id, OffsetDateTime createdAt, String name) {}

final class Neo4jUserPages {
  static List<UserItem> readNext(
      Driver driver, String tenantId,
      OffsetDateTime cursorAt, String cursorId, int pageSize) {
    try (Session session = driver.session()) {
      return session.executeRead(tx -> tx.run(
          "MATCH (u:User) " +
          "WHERE u.tenantId = $tenantId " +
          "  AND (u.createdAt < $cursorAt " +
          "       OR (u.createdAt = $cursorAt AND u.userId < $cursorId)) " +
          "RETURN u.userId AS id, u.createdAt AS createdAt, " +
          "       u.displayName AS name " +
          "ORDER BY createdAt DESC, id DESC LIMIT $limit",
          Map.of(
              "tenantId", tenantId,
              "cursorAt", cursorAt,
              "cursorId", cursorId,
              "limit", pageSize + 1)
      ).list(row -> new UserItem(
          row.get("id").asString(),
          row.get("createdAt").asOffsetDateTime(),
          row.get("name").asString())));
    }
  }
}
```

Ví dụ áp dụng cho **trang tiếp theo** và giả định `driver` đã cấu hình, `cursorAt` là `OffsetDateTime`, `cursorId` là String, mọi field trả về hợp lệ. Tên property và projection phụ thuộc mô hình thật. Tầng service cắt phần tử thứ `pageSize + 1` và tạo cursor từ phần tử cuối được trả. Nếu cần bảo đảm query không dùng toàn bộ graph, dùng `PROFILE` xem số node được quét, số hàng và bước sort.

### 8.2. Phân trang quan hệ có độ phân nhánh lớn

Một truy vấn như:

```cypher
MATCH (u:User {userId: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.userId AS id, friend.displayName AS name
ORDER BY id
LIMIT 20;
```

đã có thứ tự theo ID, nhưng vẫn có thể phải duyệt nhiều cạnh nếu người dùng theo dõi hàng triệu người. Nếu có khả năng tồn tại nhiều cạnh `FOLLOWS` tới cùng `friend`, trả `friend.userId` **không đủ phân biệt từng hàng kết quả** trừ khi hợp đồng đảm bảo mỗi cặp user chỉ có một relationship hoặc query chủ động khử trùng lặp. Với trang theo **quan hệ**, có thể cần ID duy nhất của cạnh làm tie-breaker thay cho ID của node đích.

Với đường đi nhiều bước, số lượng đường đi đến cùng một node có thể rất lớn. `ORDER BY` và `LIMIT` chỉ kiểm soát thứ tự và giới hạn kết quả trả; chúng không tự bảo đảm phần traversal trước đó rẻ. Thiết kế pattern, giới hạn độ sâu, chọn node xuất phát bằng index/constraint và đánh giá cardinality bằng `PROFILE`.

Tương tự các kho khác, nếu một node bị đổi `createdAt`, xóa hoặc đổi thuộc tính filter giữa trang 1 và trang 2, keyset có thể bỏ sót/lặp. Transaction trong một lượt truy vấn không tự kéo dài thành một snapshot qua nhiều HTTP request.

## 9. Thiết kế cursor token cho API Java

Với HTTP API, client thường không cần biết backend đang dùng MongoDB, Redis, Cassandra hay Neo4j. Nó chỉ cần nhận dữ liệu, biết còn trang tiếp theo hay không, và có token để tiếp tục. Tuy nhiên, **ý nghĩa của token phụ thuộc vào adapter**.

Ví dụ response:

```json
{
  "items": [
    {
      "id": "evt-42",
      "createdAt": "2026-11-29T09:00:00Z",
      "eventType": "ORDER_CREATED"
    }
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-cursor"
}
```

Thay vì yêu cầu client gửi `page=42`, endpoint có thể dùng:

```text
GET /v1/events?size=20
GET /v1/events?size=20&cursor=<opaque-token>
```

`nextCursor` nên là một token mà client chỉ giữ và gửi lại, **không tự giải mã để sửa filter, tenant hay sort**. Nó có thể là token do server mã hóa/ký chứa giá trị khóa sắp xếp, hoặc là mã tham chiếu tới trạng thái phân trang lưu ở phía server.

### 9.1. Nội dung logic của một token

Ví dụ payload khái niệm cho adapter MongoDB (trước khi mã hóa/ký):

```json
{
  "version": 1,
  "kind": "mongodb-keyset",
  "tenantId": "tenant-7",
  "filterFingerprint": "hash-of-normalized-filters",
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-11-29T09:00:00Z",
  "lastId": "evt-42",
  "pageSize": 20,
  "expiresAt": "2026-11-29T09:15:00Z"
}
```

Các trường này có mục đích:

| Trường | Vì sao cần? |
|---|---|
| `version`/`kind` | Phân biệt cấu trúc token và adapter khi thay đổi thuật toán |
| `tenantId` hoặc thông tin ngữ cảnh quyền | Không cho dùng cursor của người khác để chuyển phạm vi truy vấn |
| `filterFingerprint` | Phát hiện filter/search query đã đổi kể từ trang đầu |
| `sort` | Không áp dụng cursor cũ cho một thứ tự mới |
| `lastCreatedAt` và `lastId` | Giữ đủ khóa phân xử để tạo điều kiện tiếp nối |
| `pageSize` | Kiểm tra thay đổi giới hạn và chi phí truy vấn |
| `expiresAt` | Không giữ token vô hạn, đặc biệt khi có server-side snapshot/paging state |

**Base64 chỉ là encoding**, không có tính toàn vẹn hay bảo mật. Có thể dùng chữ ký HMAC hoặc cơ chế xác thực token phù hợp để ngăn thay đổi giá trị. Nếu token chứa dữ liệu không được phép lộ, cần **mã hóa** hoặc dùng ID tham chiếu server-side; HMAC **không giấu** payload.

Với Cassandra, token có thể cần chứa paging state của driver. Paging state là dữ liệu opaque, phải được ràng buộc với CQL/parameters và phiên bản/chính sách adapter, kiểm tra tính toàn vẹn và không sử dụng tùy ý giữa các truy vấn. Với Redis, token phải mang đúng ngữ nghĩa score/member hoặc snapshot reference. Với Neo4j, token có thể mang cặp temporal/ID hoặc mã phiên bản bảng kết quả.

### 9.2. Thiết kế hợp đồng và adapter Java

```java
import java.time.Instant;
import java.util.List;

record EventItem(
    String id,
    Instant createdAt,
    String eventType
) {}

record CursorPage<T>(
    List<T> items,
    boolean hasNext,
    String nextCursor
) {}

interface EventFeed {
    CursorPage<EventItem> readAfter(
        String tenantId,
        int pageSize,
        String opaqueCursor
    );
}
```

Tầng controller xác định tenant từ thông tin xác thực, kiểm tra kích thước trang và truyền token tới adapter. Adapter có trách nhiệm:

1. Xác minh chữ ký, thời hạn, loại token và phiên bản cấu trúc.
2. Đối chiếu token với tenant, filter, sort và phạm vi quyền hiện tại.
3. Khôi phục đúng kiểu dữ liệu dùng làm khóa so sánh, không chuyển timestamp/ID tùy tiện.
4. Thực thi query trên datastore, giới hạn kết quả và tạo cursor từ phần tử cuối **thực sự trả**.
5. Phân loại trường hợp token hết hạn/sai định dạng/khác query thành lỗi có thể giải thích cho client, thay vì trả ngầm dữ liệu từ trang đầu.

Nếu dùng nhiều service hoặc nhiều phiên bản ứng dụng, cần duy trì khả năng đọc token đã cấp trong một khoảng thời gian hoặc có chiến lược hết hạn rõ ràng. Chữ ký phải được xác minh với key được quản lý qua secret manager; việc xoay vòng key ký cursor cũng phải có chính sách chuyển tiếp.

**Không tin** `tenantId`, `pageSize` hoặc filter nhúng trong token chỉ vì token có thể decode. Server phải áp dụng authorization cho request hiện tại. Token được ký chỉ chứng minh nó do hệ thống phát hành và chưa bị sửa, không chứng minh quyền của người dùng chưa thay đổi.

### 9.3. Token và thông tin tổng số bản ghi

Trả thêm `totalElements` hoặc `totalPages` có thể khiến API phải thực hiện count query tốn kém. Hơn nữa, với danh sách live, tổng số phần tử **có thể thay đổi ngay sau khi tính**. Nên cân nhắc chỉ trả `items`, `hasNext` và `nextCursor` cho feed lớn. Nếu UI cần tổng số chính xác của một báo cáo, có thể dùng tập kết quả được cố định hoặc tác vụ tính toán riêng với ngữ nghĩa thời điểm được nêu rõ.

## 10. Nhất quán, tính đúng và phạm vi snapshot

Khái niệm **“thứ tự ổn định”** dễ bị hiểu nhầm thành **“mọi trang là ảnh chụp cùng một thời điểm”**. Hai bảo đảm này độc lập:

| Thuộc tính | Điều được bảo đảm | Điều không được bảo đảm |
|---|---|---|
| Sort có khóa duy nhất | Trong một tập dữ liệu cố định, vị trí của mỗi bản ghi có thể xác định | Tập dữ liệu không đổi giữa các request |
| Keyset | Tiếp tục theo một khóa so sánh, không phụ thuộc offset | Không có bản ghi mới/sửa/xóa vượt qua cursor |
| Đọc với consistency level/read concern | Mức bảo đảm riêng của **một thao tác đọc** | Mọi request về sau tự dùng cùng snapshot |
| Transaction/snapshot trong phạm vi DB | Có thể tạo cách nhìn nhất quán theo hợp đồng isolation của DB | Snapshot tự kéo dài qua các service và kho khác nhau |
| Materialized result set | Có thể cố định thứ tự/ID đã chọn cho một phiên | Chi tiết bản ghi nguồn không thay đổi nếu vẫn đọc lại từ nguồn live |

### 10.1. Materialize ID chưa chắc cố định cả nội dung

Nếu đầu trang 1 tạo danh sách ID `[A, B, C, D, E]` và lưu ở Redis, các trang sau có thể trả đúng các ID này theo thứ tự cố định. Nhưng nếu lần đọc chi tiết D diễn ra sau một cập nhật, trường `price`/`status` của D vẫn có thể khác lúc tạo danh sách.

Vì vậy phải phân biệt:

- **Snapshot membership/order:** cố định tập ID và thứ tự.
- **Snapshot values:** cố định cả giá trị các thuộc tính tại thời điểm xác định.

Nếu nghiệp vụ yêu cầu xuất báo cáo tài chính chính xác tại ngày chốt, chỉ materialize ID có thể chưa đủ; cần lưu bản ghi đã chốt, version dữ liệu hoặc cơ chế snapshot được hỗ trợ. Nếu chỉ là feed bài viết, tập ID ổn định và nội dung luôn mới có thể là hợp đồng chấp nhận được.

### 10.2. Read-your-writes và các replica

Khi một người dùng vừa tạo bản ghi rồi gọi API trang đầu, liệu bản ghi phải xuất hiện ngay không? Câu trả lời phụ thuộc nhu cầu nghiệp vụ và cấu hình đọc/ghi:

- **MongoDB:** write concern, read concern, read preference, session/transaction ảnh hưởng dữ liệu nhìn thấy ở replica.
- **Redis:** primary/replica và độ trễ nhân bản có thể khiến kết quả khác nhau; việc ZSET có thứ tự không quyết định tính mới.
- **Cassandra:** replication factor, consistency level và cập nhật song song quyết định phạm vi phiên bản được đọc; paging state không phải snapshot.
- **Neo4j:** cấu hình session/routing và causal consistency trong cluster giúp điều phối thứ tự nhân quả theo hợp đồng driver, nhưng không đóng băng danh sách qua nhiều request.

Một request đọc với thứ tự hoàn toàn xác định vẫn có thể trả **tập dữ liệu cũ** nếu đọc từ nguồn chưa nhận cập nhật. Cần mô tả mục tiêu freshness và thử trong topology thực, không chỉ trên một database chạy local.

## 11. Khi hợp nhất kết quả từ nhiều kho hoặc nhiều phân vùng

Một ứng dụng có thể lấy sự kiện từ nhiều Cassandra partition, các ZSET Redis theo nguồn, hoặc kết hợp MongoDB và Neo4j. Mỗi nguồn có thể có thứ tự nội bộ, nhưng **nối thẳng trang của nguồn A với trang của nguồn B không tạo thứ tự toàn cục**.

Ví dụ hai nguồn trả:

```text
Nguồn A: A(105), B(102), C(97)
Nguồn B: D(104), E(101), F(98)

Thứ tự toàn cục phải là:
A(105), D(104), B(102), E(101), F(98), C(97)
```

Một cách là **k-way merge** theo bộ khóa toàn phần:

```text
(eventTime DESC, sourceId ASC, eventId ASC)
```

Từng nguồn cần cung cấp đủ phần tử theo thứ tự tương thích để hệ thống hợp nhất. Cursor tổng hợp có thể phải giữ **vị trí đọc riêng của từng nguồn, phần tử đã fetch nhưng chưa trả và watermark/snapshot version**. Nếu chỉ giữ ID cuối của danh sách hợp nhất, một nguồn đến muộn hoặc có thứ tự khác có thể gây bỏ sót.

Điều này đặc biệt quan trọng với Cassandra: clustering order có hiệu lực **trong partition**. Muốn hiển thị sự kiện của 20 thiết bị theo một dòng thời gian, cần thiết kế truy vấn/merge, giới hạn số partition fan-out và tính chi phí. Không coi `ORDER BY occurred_at DESC` trong từng partition là bằng chứng cho thứ tự toàn hệ thống.

Ngay cả khi các nguồn dùng chung một timestamp UTC, cần khóa phân xử duy nhất toàn cục như `(sourceId, eventId)`. Đồng hồ các hệ thống có thể lệch; timestamp nghiệp vụ và timestamp ingest có thể khác nhau. Chọn thứ tự nào phải dựa trên mục tiêu sử dụng, rồi mới chọn giải pháp lưu trữ.

## 12. Đo hiệu năng và kiểm tra truy vấn

Một thiết kế phân trang đúng về mặt logic có thể vẫn rất chậm. Khi chuyển offset sang keyset hoặc bổ sung trường sort, hãy kiểm tra:

| Chỉ số | Câu hỏi |
|---|---|
| p50/p95/p99 latency | Trang đầu và trang sâu có vượt ngân sách độ trễ không? |
| Số bản ghi/khóa/cạnh đã đọc | Database phải duyệt bao nhiêu dữ liệu để trả 20 kết quả? |
| Sort trong bộ nhớ | Có index hoặc clustering order hỗ trợ thứ tự mong muốn không? |
| Kích thước kết quả | Projection có chỉ trả field cần thiết không? |
| Số round-trip | Có phải gọi nhiều request để lấy detail sau khi có ID không? |
| Độ lệch dữ liệu | Tenant lớn, partition nóng, node bậc cao có làm p99 tăng mạnh không? |
| Chi phí state | Token/snapshot/server-side cursor lưu ở đâu, tồn tại bao lâu? |
| Tính đúng khi thay đổi | Insert/delete/update có gây lặp, bỏ sót hoặc dữ liệu không nhất quán không? |

Theo từng kho:

- **MongoDB:** đo kế hoạch qua `explain("executionStats")`, kiểm tra index theo filter và sort, số key/doc examined, hiệu ứng của `skip` lớn.
- **Redis:** đo lệnh `ZRANGE` theo score/rank, số byte trả về, độ trễ truy vấn chi tiết từ hash, hot key, kích thước ZSET.
- **Cassandra:** đo số partition, tracing/metrics, paging state, tombstone, TTL, compaction và consistency level.
- **Neo4j:** dùng `PROFILE`/`EXPLAIN` theo phiên bản Cypher, quan sát node scan, index seek, row cardinality, sort và relationship traversal.

Một phép thử công bằng dùng cùng filter, thứ tự và page size; so sánh trang đầu/trang sâu tại các kích thước dữ liệu khác nhau. Không khẳng định “cursor luôn nhanh hơn offset” nếu truy vấn cursor thiếu access path phù hợp hoặc phải tính toán điều kiện phức tạp qua nhiều nguồn.

## 13. Bảng kiểm thử tính đúng khi dữ liệu biến động

Một bộ thử tích hợp nên tạo dữ liệu có các trạng thái được kiểm soát, gọi trang đầu, thay đổi dữ liệu, rồi gọi trang tiếp theo:

| Trường hợp | Kỳ vọng cần kiểm tra |
|---|---|
| Hai bản ghi cùng `createdAt` nằm sát ranh giới trang | Không bỏ sót chỉ vì timestamp bằng nhau; cursor mang cả tie-breaker |
| Chèn bản ghi mới trước cursor | Keyset không lặp bản ghi cuối; danh sách live có thể chỉ thấy mục mới khi refresh |
| Xóa bản ghi trước cursor | Keyset không phụ thuộc vị trí offset đã dịch |
| Chèn bản ghi sau cursor | Xác định rõ có được xuất hiện ở các trang sau hay không |
| Sửa sort key của bản ghi đã trả | Kiểm tra khả năng lặp; không tuyên bố keyset tự loại trùng |
| Sửa sort key của bản ghi chưa trả sang trước cursor | Kiểm tra khả năng bỏ sót |
| Sửa thuộc tính filter | Xác nhận tập kết quả có thể thay đổi theo hợp đồng live/snapshot |
| Chuỗi có collation khác hoặc timestamp khác kiểu | Thứ tự query và điều kiện cursor nhất quán |
| Trả về 21 phần tử cho trang size 20 | `hasNext = true`, cursor lấy từ phần tử thứ 20 |
| Chỉ có 20 phần tử cuối cùng | Không tạo `hasNext` sai khi không còn bản ghi |
| Cursor của tenant A gửi kèm request tenant B | Bị từ chối; không rò rỉ dữ liệu liên tenant |
| Cursor hết hạn/sai chữ ký/khác filter | Bị từ chối với lỗi phân loại; không tự đổi query |
| Cassandra thay query nhưng tái sử dụng paging state cũ | Không cho phép tái sử dụng state không tương thích |
| Redis có 3 member cùng score, page size 2 | Không bỏ sót member thứ ba do exclusive score |
| Neo4j có relationship trùng target | Kiểm tra uniqueness hoặc khử trùng lặp theo đúng hợp đồng kết quả |
| Nguồn phụ chậm khi merge | Không bỏ mất phần tử vì cursor tổng hợp chỉ giữ vị trí của một nguồn |

### 13.1. Ví dụ kiểm thử đơn giản cho keyset

Giả sử bộ dữ liệu được sắp theo cặp `(createdAt DESC, id DESC)`, với ID duy nhất:

```text
Trang đầu (size=3):
  A(100), B(99), C(98)

Thêm X(101) trước khi gọi trang 2:
  D(97), E(96), F(95) là trang 2 theo cursor C(98)

Sửa E từ 96 lên 102 trước khi gọi trang 2:
  D(97), F(95) là các phần tử còn nằm sau cursor
  E(102) đã vượt lên trước cursor và không còn xuất hiện ở trang 2
```

Hai tình huống cần được kiểm thử tách biệt: với một cursor, **tính ổn định khi insert ở đầu** không đồng nghĩa **không bao giờ thiếu/lặp khi sort key bị sửa**. Nếu nghiệp vụ đòi hỏi thuộc tính sau, phải bổ sung cơ chế cố định kết quả hoặc bất biến khóa.

## 14. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Sort chỉ theo timestamp, bỏ ID duy nhất | Bản ghi cùng thời điểm có thứ tự không xác định | Thêm tie-breaker và điều kiện seek tương ứng |
| Cho rằng `ORDER BY` tạo snapshot | Hai request vẫn thấy tập dữ liệu khác nhau | Quy định live/snapshot và chọn cơ chế phù hợp |
| Offset sâu cho danh sách ghi liên tục | Dễ lặp/bỏ sót khi insert/delete, chi phí tăng theo offset | Cân nhắc keyset/cursor có index |
| Cursor chỉ chứa timestamp | Bỏ sót bản ghi trùng thời điểm | Mang đủ mọi trường khóa sắp xếp |
| Đổi sort key của bản ghi đã phân trang mà không có chính sách | Bản ghi chuyển qua ranh giới cursor | Ưu tiên khóa bất biến hoặc snapshot/ranking version |
| Tạo cursor từ phần tử thứ `pageSize+1` | Bỏ qua một bản ghi chưa trả | Lấy cursor từ phần tử cuối được trả |
| Redis dùng score giây với nhiều tie rồi lọc score exclusive | Mất các member cùng score còn lại | Score duy nhất hoặc phân trang theo cả score/member bằng cơ chế đúng |
| Cassandra paging state bị hiểu là snapshot hoặc page number | Bỏ sót kỳ vọng nhất quán, không thể nhảy trang tùy ý | Quản lý state đúng query, định nghĩa consistency |
| Neo4j `LIMIT` mà không có `ORDER BY` | Thứ tự trang không xác định | Chọn total order, dùng `PROFILE` |
| Nhầm sort trong một partition thành sort toàn hệ thống | Ghép kết quả nhiều partition sai thứ tự | Hợp nhất với comparator chung và cursor từng nguồn |
| Base64 cursor mà không kiểm tra chữ ký/tenant | Có thể bị sửa token hoặc truy cập sai phạm vi | HMAC/AEAD hoặc opaque server-side token, kiểm tra quyền |
| Thấy `hasNext = true` rồi coi tập kết quả bất biến | Bản ghi có thể bị xóa trước lần đọc tiếp | Nêu ngữ nghĩa thời điểm của API |

## 15. Bài tập thực hành

### Bài tập 1 — MongoDB và Java

Một collection `orders` lưu `tenantId`, `createdAt` (BSON Date), `_id` (String), `status` và `totalAmount`. API cần trả 25 đơn mới nhất của một tenant.

1. Đề xuất chỉ mục phục vụ filter và sort `createdAt DESC, _id DESC`.
2. Viết truy vấn trang đầu với `limit = 26` và projection chỉ gồm dữ liệu cần hiển thị và tạo cursor.
3. Viết điều kiện trang tiếp theo khi bản ghi cuối đã trả là `(createdAt = T, _id = "o-123")`.
4. Giải thích vì sao phải lấy cursor từ bản ghi thứ 25 thay vì bản ghi thứ 26.
5. Mô tả kết quả nếu một đơn hàng đổi `createdAt` từ trước sang sau cursor.

### Bài tập 2 — Redis và Cassandra

Redis ZSET chứa danh sách sự kiện với score là Unix time tính theo giây. Trong một giây có thể có hàng nghìn sự kiện.

1. Giải thích vì sao dùng `ZRANGE ... BYSCORE REV` rồi lấy upper bound exclusive bằng score cuối có thể làm mất dữ liệu.
2. Đề xuất cách tạo score duy nhất hoặc một cấu trúc có thứ tự theo cặp khóa; mô tả chi phí và hành vi khi retry insert.
3. Khi score bị cập nhật sau khi người dùng lật trang, cursor có còn bảo đảm không lặp hay không?

Cassandra có bảng `events_by_device` phân vùng theo `(device_id, day_bucket)` và clustering theo `(occurred_at DESC, event_id DESC)`. Hãy mô tả cách Java Driver đọc hai trang, vì sao paging state không phải offset và vì sao không được xem nó như một snapshot qua những thao tác ghi mới.

### Bài tập 3 — Neo4j và API kết hợp

Một API hiển thị danh sách người dùng theo `createdAt` giảm dần. Hãy viết Cypher có tie-breaker ID, điều kiện seek và `LIMIT` phù hợp. Dùng `PROFILE` để kiểm tra liệu truy vấn có quét quá nhiều node không.

Sau đó, giả sử dữ liệu đến từ hai nguồn đã được sắp riêng:

```text
A: 108, 104, 100
B: 107, 105, 99
```

Xác định thứ tự tổng hợp, đề xuất khóa phân xử cho trường hợp cùng timestamp và liệt kê những thông tin cursor cần giữ nếu hai nguồn có thể trả chậm khác nhau.

### Câu hỏi tự kiểm tra

1. Vì sao `createdAt DESC` chưa chắc tạo thứ tự toàn phần?
2. Vì sao thêm `id DESC` giúp giải quyết tie nhưng không ngăn dữ liệu thay đổi giữa các trang?
3. Sự khác biệt quan trọng giữa offset và keyset khi chèn phần tử mới ở đầu danh sách là gì?
4. Trong điều kiện seek có hai trường cùng DESC, vì sao phải dùng nhánh `createdAt = lastCreatedAt AND id < lastId`?
5. Khi nào high-water mark đủ hữu ích, và điều gì nó không đảm bảo?
6. Vì sao hai truy vấn MongoDB với read concern giống nhau không tự có cùng snapshot?
7. Nếu Redis score trùng nhau, tại sao cursor chỉ có score có thể làm mất member?
8. Cassandra paging state có thể dùng để nhảy tự do đến trang số 500 không?
9. `LIMIT 20` trong truy vấn graph có tự giảm mọi bước duyệt cạnh về tối đa 20 không?
10. Vì sao cursor cần ràng buộc với tenant, filter và sort, đồng thời phải được xác thực tính toàn vẹn?

**Ghi nhớ:** Phân trang đúng đòi hỏi một **thứ tự toàn phần**, một **đường truy cập phù hợp** và một **hợp đồng rõ ràng khi dữ liệu biến động**. MongoDB có thể dùng sort ghép với keyset; Redis cần quản lý score và các member trùng điểm; Cassandra dùng clustering order và paging state trong phạm vi partition/query; Neo4j phải chỉ rõ `ORDER BY` và kiểm soát traversal. Trong Java, token phải giữ đủ khóa, được bảo vệ và kiểm tra theo quyền truy cập. **Cursor không thay thế snapshot**: khi tính đúng qua nhiều trang là yêu cầu bắt buộc, hãy cố định tập kết quả hoặc dùng cơ chế nhất quán phù hợp với từng kho và nghiệp vụ.
