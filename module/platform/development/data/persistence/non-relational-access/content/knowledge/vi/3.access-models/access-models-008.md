# Tránh khóa nóng, bản ghi quá lớn và phân vùng tăng vô hạn

## 1. Đặt vấn đề: mô hình lưu trữ tốt phải chịu được dữ liệu và tải tăng trưởng

Trong ứng dụng Java sử dụng NoSQL, một mô hình dữ liệu có thể hoạt động rất nhanh với vài nghìn bản ghi nhưng suy giảm rõ rệt khi số người dùng hoặc lưu lượng tăng. Nguyên nhân nhiều khi không nằm ở việc thiếu CPU hay RAM của cả cụm mà do **quá nhiều thao tác tập trung vào cùng một khóa, một bản ghi hoặc một phân vùng lưu trữ**.

Hãy tưởng tượng dịch vụ quản lý bài viết: một bài nổi tiếng nhận hàng chục nghìn lượt xem, thích và bình luận; một tài khoản doanh nghiệp có hàng triệu sự kiện; một biểu đồ quan hệ có một người dùng theo dõi rất nhiều tài khoản. Những thiết kế tưởng hợp lý lúc đầu có thể tạo ra ba vấn đề:

1. **Khóa nóng (hot key / contention point):** nhiều thao tác cùng tìm đến một khóa, hàng hoặc điểm đồng bộ, gây nghẽn tài nguyên hoặc cạnh tranh ghi.
2. **Bản ghi/giá trị quá lớn (oversized record / big key):** một document, value hoặc danh sách thuộc cùng một khóa lớn dần, làm tăng chi phí đọc/ghi, truyền dữ liệu và quản lý bộ nhớ.
3. **Phân vùng tăng vô hạn (unbounded partition):** mọi dữ liệu của một thực thể đổ vào cùng partition, không có giới hạn thực tế về số hàng, byte hay thời gian lưu.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j. Vì vậy, khi chọn driver, thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi, cần xem **đơn vị nào thực sự chịu tải**. Tăng số node trong cluster không tự động giải quyết vấn đề nếu mọi request vẫn đi đến một đơn vị ấy.

Sau bài học, bạn cần có khả năng:

- Phân biệt hot key, cạnh tranh ghi, big document/big key, wide partition và supernode.
- Nhận diện những thiết kế có mảng, danh sách, partition hoặc quan hệ tăng không giới hạn.
- Thiết kế **bucketing theo thời gian**, **chia shard có kiểm soát**, **tách bản ghi con**, **phân trang theo khóa** và giới hạn kích thước dữ liệu.
- Giải thích đánh đổi về truy vấn, giao dịch, nhất quán và chi phí gom kết quả sau khi phân tán ghi.
- Đo và kiểm thử tải lệch (skewed workload) thay vì chỉ thử tải trung bình.

## 2. Nhìn đúng ba loại vấn đề

| Vấn đề | Dấu hiệu | Ví dụ | Rủi ro chính |
|---|---|---|---|
| **Hot key / điểm tranh chấp** | Một khóa nhận tỷ lệ request bất thường; p95/p99 tăng khi concurrency cao | Mọi lượt thích cùng cập nhật `posts._id=P-101` hoặc Redis `like_count:P-101` | Nghẽn tại một khóa, hàng, node/partition; ghi xung đột hoặc hàng đợi dài |
| **Bản ghi quá lớn** | Kích thước document/value hoặc danh sách tăng cùng số phần tử | Nhúng toàn bộ bình luận vào mảng `comments[]` của một document MongoDB | Tốn băng thông và bộ nhớ; cập nhật/deserialize nặng; chạm giới hạn kích thước |
| **Phân vùng tăng vô hạn** | Số hàng hoặc byte của một partition liên tục tăng | Cassandra `PRIMARY KEY ((customer_id), event_time)` giữ toàn bộ lịch sử | Đọc partition chậm, áp lực compaction/repair, tombstone và phân bố không đều |
| **Supernode trong graph** | Một node có số quan hệ rất lớn, truy vấn mở rộng nhiều nhánh | Một `(:User)` nối với hàng triệu `:FOLLOWS` | Traversal tốn kém, cập nhật quan hệ có thể tranh chấp tùy thao tác |

Ba vấn đề có thể cùng xuất hiện, nhưng **không đồng nhất**. Một Redis key nhỏ vẫn có thể nóng vì được truy cập hàng chục nghìn lần mỗi giây. Một document MongoDB lớn có thể ít được truy cập, nên gây chi phí I/O mà chưa gây tranh chấp. Một Cassandra partition có hàng triệu hàng có thể chưa nóng tức thời nhưng sẽ gây khó khăn khi truy vấn hoặc bảo trì.

Trong bối cảnh này, từ **khóa** chủ yếu chỉ *key nhận lưu lượng nóng* (hot key). Tranh chấp khóa ghi (lock contention) là một hậu quả có thể xảy ra ở hệ quản trị hoặc mã ứng dụng; không có nghĩa mọi NoSQL đều dùng cùng cơ chế khóa nội bộ.

## 3. Phân tích tải trước khi thiết kế khóa truy cập

Hệ thống cần mô tả **access patterns** thay vì chỉ mô tả thực thể:

| Câu hỏi | Ví dụ về bài viết `P-101` | Hệ quả thiết kế |
|---|---|---|
| Đọc gì, theo khóa nào? | Đọc nội dung bài theo ID | Có thể dùng document + cache theo ID |
| Ghi gì, bao nhiêu lần? | Mỗi lượt thích cập nhật bộ đếm | Một hàng chứa tổng đếm có thể thành điểm ghi nóng |
| Truy vấn danh sách nào? | 30 bình luận mới nhất của bài | Cần lưu bình luận riêng, sắp xếp và phân trang |
| Dữ liệu sống bao lâu? | Sự kiện tương tác cần giữ 90 ngày | Có thể chia partition theo thời gian và TTL phù hợp |
| Đơn vị nào lệch tải? | 1% bài viết chiếm 80% lượt đọc | Kiểm thử phải có hot posts, không chỉ ID ngẫu nhiên |
| Yêu cầu đúng đến mức nào? | Tồn kho phải chính xác; lượt xem có thể cập nhật trễ | Quyết định có được chia bộ đếm và cộng tổng bất đồng bộ hay không |

Cần đo **phân bố theo key/partition**, không chỉ tổng request mỗi giây. Ví dụ có 20.000 request/giây nhưng 10.000 request/giây đi đến duy nhất một `postId`: máy chủ có thể còn tài nguyên rảnh mà key ấy vẫn nghẽn.

Một cách nhìn đơn giản:

> **Độ nóng của đơn vị lưu trữ ≈ số thao tác đồng thời hướng đến đơn vị đó × chi phí mỗi thao tác.**

Đây là cách suy luận, không phải công thức dự đoán latency chính xác: còn phụ thuộc replication, giới hạn mạng, bộ lập lịch, kiểu truy vấn và chiến lược lưu trữ. Tuy vậy nó giúp phát hiện khi nào cần **giảm số thao tác** (cache, batch, gom request), **giảm chi phí mỗi thao tác** (index, đọc ít dữ liệu, phân trang) hoặc **phân tán thao tác** (shard/bucket).

## 4. Tránh khóa nóng: giải quyết theo loại tải

### 4.1. Đọc nóng: giảm tải lên nguồn, nhưng kiểm soát thời điểm làm mới

Ví dụ `GET /posts/P-101` chiếm 30% traffic. Nếu nội dung ít đổi, có thể cache theo ID ở Redis, đưa tài nguyên công khai qua CDN hoặc cache tại lớp ứng dụng. Những kỹ thuật này giảm số lượt đọc MongoDB.

Tuy nhiên, **một key Redis cũng có thể trở thành hot key**. Dùng Redis Cluster không có nghĩa tự chia một key ra các node: mỗi key thuộc một hash slot được phục vụ bởi shard tương ứng. Hash của cùng `postId` vẫn cho ra cùng vị trí.

Các lựa chọn theo tình huống:

- **Request coalescing / single-flight tại ứng dụng:** nhiều request cùng cache miss chỉ kích hoạt một lượt nạp từ nguồn trong phạm vi tiến trình; dùng cơ chế phối hợp khác nếu cần giữa nhiều tiến trình.
- **TTL có jitter:** không để hàng nghìn key cùng hết hạn đúng một giây; ví dụ thêm độ lệch ngẫu nhiên nhỏ vào TTL.
- **Cache nhiều tầng hoặc đọc từ replica phù hợp:** giảm số lần truy cập một node; cần quy tắc invalidation và hiểu rõ độ trễ replica.
- **Giảm dữ liệu trả về:** endpoint danh sách trả thông tin tóm tắt; endpoint chi tiết mới lấy nội dung đầy đủ.
- **Giới hạn/bảo vệ nguồn khi miss đồng loạt:** timeout, rate limit, concurrency limit, circuit breaker và phục vụ stale chỉ khi nghiệp vụ cho phép.

Không nên tùy tiện tạo mười bản sao của cùng một key Redis để phân tải nếu chưa có kế hoạch **đọc phân phối, làm mới và vô hiệu hóa tất cả bản sao**. Cách này tăng chi phí nhất quán.

### 4.2. Ghi nóng: nhiều cập nhật cùng một bản ghi

Thiết kế ban đầu của bộ đếm thích:

~~~text
MongoDB collection: posts
{ _id: "P-101", title: "...", likeCount: 1200 }

Mỗi lượt thích:
  db.posts.updateOne({ _id: "P-101" }, { $inc: { likeCount: 1 } })
~~~

`$inc` là cập nhật nguyên tử trong một document MongoDB. Điều đó giúp tránh lỗi lost update kiểu đọc–sửa–ghi đơn giản, **nhưng không loại bỏ điểm ghi tập trung**: tất cả lượt thích vẫn phải sửa cùng document. Khi cần lưu từng lượt thích để chống đếm trùng, còn phải xử lý idempotency và danh tính sự kiện.

Nếu nghiệp vụ chỉ cần số liệu **gần đúng hoặc chấp nhận trễ**, có thể dùng *sharded counter*: chia tổng đếm thành nhiều ô:

~~~text
like_counter:{postId}:{shardId}
like_counter:P-101:0  -> 351
like_counter:P-101:1  -> 278
like_counter:P-101:2  -> 305
like_counter:P-101:3  -> 292

Tổng hiển thị = tổng các shard đã đọc / giá trị tổng hợp gần nhất
~~~

Ứng dụng chọn shard từ `eventId` hoặc khóa phân phối ổn định, tăng bộ đếm tương ứng, rồi tính tổng khi đọc hoặc cập nhật một projection. Ví dụ Redis `INCR` trên nhiều key; MongoDB có thể dùng các document counter riêng. Để tránh đếm trùng khi retry, phải ghi nhận ID hành động hoặc dùng cơ chế xử lý idempotent phù hợp. Chỉ phân tán `INCR` mà không có idempotency không bảo đảm một lượt thích được tính đúng một lần.

**Đánh đổi:** giảm tải ghi trên một hàng nhưng tăng số khóa phải đọc hoặc chi phí kết hợp kết quả; tổng hiển thị có thể trễ. Nếu dùng Redis Cluster, cần chú ý các key có cùng hash tag trong dấu ngoặc nhọn sẽ cùng hash slot: vô tình gắn cùng tag cho mọi counter shard có thể dồn chúng về một Redis shard. Với số dư tài khoản, tồn kho hoặc quyết định giao dịch không được vượt giới hạn, **không thể tự ý thay một nguồn chính xác bằng phép cộng nhiều bộ đếm độc lập**. Cần cơ chế đặt chỗ, kiểm soát cạnh tranh hoặc mô hình phân bổ hạn mức có invariant rõ ràng.

### 4.3. Khóa phân tán và giao dịch cũng có thể là điểm nghẽn

Một distributed lock chung như `lock:all-orders` khiến mọi đơn hàng phải đi qua cùng một hàng đợi. Nếu thực sự chỉ có tranh chấp theo đơn, khóa ở mức `lock:order:{orderId}` có phạm vi hẹp hơn. Tuy nhiên, phân tán khóa làm nảy sinh bài toán hết hạn lease, retry, crash và thay đổi chủ khóa; với dữ liệu quan trọng, nên ưu tiên primitive nhất quán của **kho có thẩm quyền** (conditional update, transaction, unique constraint, compare-and-set phù hợp) khi có thể.

Ví dụ MongoDB optimistic concurrency:

~~~javascript
db.orders.updateOne(
  { _id: "O-108", status: "PENDING", version: 7 },
  { $set: { status: "PAID" }, $inc: { version: 1 } }
)
// modifiedCount = 1: thành công
// modifiedCount = 0: trạng thái/phiên bản đã đổi hoặc đơn không tồn tại
~~~

Cập nhật có điều kiện bảo vệ quy tắc nghiệp vụ, nhưng với một thực thể được ghi liên tục, số retry/xung đột vẫn có thể cao. Khi đó cần phân tích xem có thể tách các loại ghi độc lập, tuần tự hóa nghiệp vụ theo thực thể hoặc giảm tần suất cập nhật mà không phá invariant.

### 4.4. Hot partition do chọn shard key chưa phù hợp

Trong MongoDB sharding, shard key có cardinality thấp (ví dụ `region` với vài giá trị) hoặc cách phân phối không phù hợp có thể dẫn đến mất cân bằng. Shard key tăng đơn điệu cùng kiểu range cũng có nguy cơ dồn ghi vào một vùng dữ liệu trong một số cấu hình.

Hashed shard key có thể phân tán **nhiều giá trị khóa khác nhau** tốt hơn cho các truy vấn phù hợp; **không chia một giá trị khóa logic đơn lẻ thành nhiều shard**. Nếu toàn bộ write đều vào document `_id=P-101`, muốn phân tán ghi phải thay cấu trúc dữ liệu (ví dụ counter shards), chứ đổi từ range sang hashed đơn thuần chưa giải quyết.

Đổi shard key còn ảnh hưởng truy vấn: một số truy vấn range hoặc truy vấn thiếu phần shard key có thể phải hỏi nhiều shard. Vì vậy phải đối chiếu cả phân bố ghi, truy vấn được định tuyến và chi phí fan-out.

## 5. Bản ghi quá lớn: tránh mảng và giá trị tăng mãi

### 5.1. MongoDB: document không nên ôm toàn bộ dữ liệu con

Giả sử nhúng tất cả bình luận vào bài viết:

~~~javascript
{
  _id: "P-101",
  title: "Một bài viết phổ biến",
  comments: [
    { id: "C-1", text: "...", createdAt: ISODate("2026-01-01T00:00:00Z") }
    // Tiếp tục tăng vô hạn theo số lượt bình luận
  ]
}
~~~

Vấn đề gồm:

- MongoDB áp dụng giới hạn **16 MiB cho một BSON document**. Document chứa mảng không giới hạn có thể đụng trần kích thước.
- Đọc phần cơ bản của bài có thể kéo theo lượng dữ liệu lớn nếu không projection các trường cần thiết.
- Ghi nhiều bình luận vào một document làm tăng cạnh tranh trên thực thể ấy và kích thước cần quản lý.
- Phân trang từng phần tử trong một mảng khổng lồ khó mở rộng bằng mô hình truy vấn/index hơn dữ liệu con riêng.

Thiết kế có giới hạn:

~~~javascript
// posts: chỉ lưu thuộc tính bài và thông tin tổng hợp nhỏ
{ _id: "P-101", title: "...", recentCommentCount: 81234 }

// comments: mỗi bình luận là một document
{
  _id: ObjectId("65a100000000000000000001"),
  postId: "P-101",
  createdAt: ISODate("2026-01-01T00:00:00Z"),
  authorId: "U-19",
  text: "..."
}

db.comments.createIndex({ postId: 1, createdAt: -1, _id: -1 })

// Trang đầu: chỉ lấy 30 bình luận mới nhất
db.comments.find({ postId: "P-101" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(30)
~~~

Khi có nhiều trang, sử dụng **keyset pagination** với cặp (`createdAt`, `_id`) của phần tử cuối trang trước:

~~~javascript
db.comments.find({
  postId: "P-101",
  $or: [
    { createdAt: { $lt: ISODate("2026-01-01T00:00:00Z") } },
    {
      createdAt: ISODate("2026-01-01T00:00:00Z"),
      _id: { $lt: ObjectId("65a100000000000000000001") }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(30)
~~~

Ví dụ trên minh họa nguyên tắc sort/cursor: timestamp và ID cursor phải lấy từ **bản ghi cuối trang thực tế**, không dùng giá trị cố định trong sản phẩm. `_id` đóng vai trò khóa phụ để ổn định thứ tự khi timestamp trùng. Index phải được kiểm tra bằng `explain` trên dữ liệu thật.

**Có nên embed không?** Có, khi tập con nhỏ, số phần tử **được giới hạn bởi quy tắc nghiệp vụ**, và dữ liệu thường được đọc/cập nhật cùng cha. Ví dụ danh sách tối đa năm nhãn hoặc một vài cấu hình. Tránh embed danh sách có thể tăng theo người dùng hoặc thời gian mà không có hạn mức.

### 5.2. Redis: big key không chỉ là một String rất dài

`big key` có thể là String chứa JSON rất lớn, Hash với vô số field, List, Set hoặc Sorted Set có hàng triệu phần tử. Một số thao tác đọc toàn bộ như `HGETALL` hoặc `LRANGE key 0 -1` tạo chi phí cao; một thao tác xóa key lớn có thể làm tăng độ trễ do giải phóng bộ nhớ.

Ví dụ lưu toàn bộ timeline của một người:

~~~text
Không phù hợp:
  SET timeline:U-1 "<JSON chứa hàng triệu bài>"

Hợp lý hơn theo yêu cầu:
  Lưu timeline gốc ở kho phục vụ truy vấn theo thời gian
  Cache trang đầu hoặc các trang nhỏ, có TTL và giới hạn số phần tử
  Dùng ZRANGE/HSCAN theo phần hoặc truy cập từng ID thay vì lấy toàn bộ
~~~

Một số lưu ý:

- Đặt giới hạn số mục và kích thước trên mỗi key khi nghiệp vụ cho phép.
- Chỉ đọc phạm vi thật sự cần; áp dụng cursor/pagination, tránh lệnh quét toàn bộ trên đường nóng.
- Redis có `UNLINK` để tách phần giải phóng bộ nhớ ra khỏi bước xóa key đồng bộ; vẫn cần theo dõi bộ nhớ và tác động của workload.
- Theo dõi key có dung lượng/phần tử bất thường, memory usage và độ trễ lệnh. TTL không sửa được vấn đề giá trị khổng lồ khi key còn tồn tại.

### 5.3. Cassandra: kích thước hàng khác với kích thước partition

Trong Cassandra, một hàng nhỏ không đồng nghĩa một partition nhỏ. Một partition có thể chứa rất nhiều clustering rows; partition lớn tạo áp lực lên truy vấn, compaction, repair, bộ nhớ và I/O. Xóa bằng TTL còn để lại tombstone trong một thời gian, không đồng nghĩa dữ liệu được loại bỏ vật lý ngay.

Ví dụ chưa có giới hạn:

~~~sql
CREATE TABLE events_by_stream (
    tenant_id uuid,
    stream_id uuid,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, stream_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

Mọi sự kiện của một `(tenant_id, stream_id)` luôn ở cùng partition dù lưu 1 ngày hay 10 năm. Nếu stream có tốc độ cao, partition ấy tăng mãi. Chỉ đặt `LIMIT 50` khi truy vấn **không làm partition ngừng tăng**.

### 5.4. Neo4j: tránh gom dữ liệu vô hạn vào property

Trong graph, đừng biến node `(:User {id})` thành nơi giữ property `allFollowerIds` chứa danh sách khổng lồ; mô hình quan hệ thường thích hợp hơn. Tuy nhiên, chuyển thành hàng triệu cạnh trên một node lại tạo **supernode**, có thể làm truy vấn duyệt toàn bộ láng giềng rất đắt.

Giải pháp tùy truy vấn: lọc theo loại quan hệ/hướng duyệt, đặt điều kiện có chọn lọc, giới hạn traversal, phân trang dựa trên khóa phù hợp, dùng projection/tổng hợp riêng, hoặc trong trường hợp có chứng cứ hiệu năng mới cân nhắc nút trung gian theo nhóm/thời gian. Tách một supernode thành nhiều node sẽ làm các truy vấn traversal phức tạp hơn; không nên chia chỉ vì thấy degree cao. Dùng `PROFILE`/`EXPLAIN` và đo thực tế trên độ lớn graph dự kiến.

## 6. Phân vùng tăng vô hạn: thiết kế bucket và shard có giới hạn

### 6.1. Bucketing theo thời gian

Một cách đơn giản để giới hạn dữ liệu Cassandra là đưa **khoảng thời gian** vào partition key:

~~~sql
PRIMARY KEY ((tenant_id, stream_id, bucket_yyyymm), event_time, event_id)
~~~

Thay vì một partition trọn đời của stream, mỗi tháng có partition riêng. Truy vấn các sự kiện gần nhất sẽ tìm trong bucket hiện tại, sau đó bucket trước khi cần.

Điểm quan trọng:

- Bucket **tháng** chỉ phù hợp khi tốc độ phát sinh nhỏ và kích thước partition thực tế có giới hạn chấp nhận được.
- Stream có hàng triệu sự kiện/ngày có thể cần bucket **ngày hoặc giờ**; tránh suy ra kích thước chỉ từ tên bucket.
- Truy vấn qua nhiều bucket tăng số lượt đọc và cần gộp kết quả; lựa chọn bucket phải xuất phát từ cả **lưu lượng ghi** lẫn **phạm vi thời gian hay đọc**.
- Phải xác định timezone cố định (thường UTC) và cách tính ranh giới bucket, tránh sự kiện rơi sai kỳ khi hệ thống có nhiều múi giờ.

### 6.2. Thêm shard khi bucket thời gian vẫn quá nóng

Nếu một stream tạo nhiều sự kiện trong cùng một giờ, kể cả partition theo giờ vẫn có thể bị quá tải. Thêm `shard` vào partition key:

~~~sql
CREATE TABLE events_by_stream_bucket (
    tenant_id uuid,
    stream_id uuid,
    bucket_yyyymm text,
    shard int,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY (
        (tenant_id, stream_id, bucket_yyyymm, shard),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

Với ví dụ này, `bucket_yyyymm` được biểu diễn dưới dạng `202611`, còn `shard` có thể nhận các giá trị `0..7`. Nếu workload cao hơn, cần xem lại độ dài bucket và số shard; tên trường ở ví dụ đang cố định theo tháng, khi chuyển sang bucket ngày/giờ phải đổi cả hợp đồng và tên trường.

~~~mermaid
flowchart LR
    A["Java ghi event vào stream S"]
    B["Tính bucket UTC từ event_time"]
    C["Chọn shard bằng hash(eventId) mod N"]
    D1["Partition S / bucket / 0"]
    D2["Partition S / bucket / 1"]
    D3["Partition S / bucket / ..."]
    DN["Partition S / bucket / N-1"]
    R["Java đọc: chọn các bucket cần thiết,\nđọc các shard và gộp theo thời gian"]
    A --> B --> C
    C --> D1
    C --> D2
    C --> D3
    C --> DN
    D1 --> R
    D2 --> R
    D3 --> R
    DN --> R
~~~

**Mấu chốt:** cả phía ghi lẫn phía đọc phải dùng cùng quy tắc xác định bucket và shard. Với một sự kiện cụ thể, shard dựa trên `eventId` phải ổn định để retry không đổi vị trí. Nếu thay số shard từ 8 lên 16, cần định nghĩa cách đọc dữ liệu cũ (ví dụ version cấu hình theo thời gian/stream hoặc migrate); không nên đổi hằng số rồi kỳ vọng dữ liệu cũ tự dịch chuyển.

### 6.3. Ví dụ Java dùng Cassandra Java Driver

Ví dụ sau dùng DataStax/Apache Cassandra Java Driver 4.x API (`CqlSession`, `PreparedStatement`). `eventId` là UUID ổn định của sự kiện; `eventTime` và bucket được xác định theo UTC. Cấu hình session, retry và timeout thuộc phần khởi tạo ứng dụng.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

public final class StreamEventWriter {
    private static final int SHARDS = 8;
    private static final DateTimeFormatter BUCKET_FORMAT =
            DateTimeFormatter.ofPattern("uuuuMM").withZone(ZoneOffset.UTC);

    private final CqlSession session;
    private final PreparedStatement insert;

    public StreamEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
                "INSERT INTO events_by_stream_bucket " +
                "(tenant_id, stream_id, bucket_yyyymm, shard, event_time, event_id, payload) " +
                "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
    }

    public void append(
            UUID tenantId,
            UUID streamId,
            UUID eventId,
            Instant eventTime,
            String payload
    ) {
        String bucket = BUCKET_FORMAT.format(eventTime);
        int shard = Math.floorMod(eventId.hashCode(), SHARDS);

        session.execute(insert.bind(
                tenantId, streamId, bucket, shard, eventTime, eventId, payload
        ));
    }
}
~~~

Trong thực tế cần xác định thêm:

- **Idempotency:** upsert cùng primary key chỉ tránh tạo *hàng trùng khóa*; nếu payload hoặc timestamp thay đổi giữa các lần retry, hoặc sự kiện phải được xử lý nghiệp vụ đúng một lần, cần chính sách bất biến và kiểm tra tương ứng.
- **Độ bền và nhất quán:** chọn replication factor, consistency level, thời gian chờ và retry phù hợp; một lần gọi driver không làm phát sinh giao dịch phân tán với database khác.
- **Sự kiện muộn:** bucket phải dựa trên `eventTime` hoặc `ingestTime` theo hợp đồng nhất quán; sự kiện đến muộn có thể được ghi vào bucket đã cũ.
- **Xóa/lưu giữ:** TTL và compaction phải tương thích thời gian lưu, số tombstone và hành vi dữ liệu đến trễ; cần đo thay vì mặc định rằng TTL tự giải phóng partition.

### 6.4. Cách đọc từ nhiều partition

Truy vấn trong một partition cụ thể:

~~~sql
SELECT event_time, event_id, payload
FROM events_by_stream_bucket
WHERE tenant_id = ?
  AND stream_id = ?
  AND bucket_yyyymm = ?
  AND shard = ?
  AND event_time <= ?
LIMIT 50;
~~~

Để lấy **50 sự kiện gần nhất của cả stream**, API không thể chỉ đọc một shard rồi trả kết quả. Nó cần:

1. Xác định bucket thời gian gần nhất có thể chứa sự kiện.
2. Đọc song song có giới hạn các shard trong bucket đó.
3. Gộp kết quả theo `(event_time DESC, event_id DESC)`, chọn 50 phần tử toàn cục.
4. Nếu chưa đủ, tiếp tục sang bucket cũ hơn; giữ cursor theo bucket/shard (hoặc một giao thức cursor có thể tái tạo được).
5. Giới hạn fan-out, memory và thời gian thực thi; khi không đáp ứng SLA, trả lỗi hoặc partial data **chỉ nếu hợp đồng API cho phép**.

`LIMIT 50` chỉ giới hạn kết quả của từng truy vấn, không tự tạo giới hạn toàn cục khi có 8 shard. Điều kiện `event_time <= ?` trong ví dụ chỉ là cận thời gian; khi phân trang, phía ứng dụng còn phải xử lý cặp `(event_time, event_id)` và loại phần tử ở hoặc trước cursor theo đúng thứ tự, tránh lặp hoặc bỏ sót các sự kiện có cùng timestamp. Truy vấn nhiều shard làm tăng số request và độ phức tạp ứng dụng. Nếu trường hợp sử dụng chủ yếu đọc 50 sự kiện mới nhất, có thể duy trì thêm một **projection “latest 50” có giới hạn** để giảm fan-out; projection phải có chiến lược làm mới và tái tạo.

### 6.5. Ước lượng kích thước partition trước khi chọn bucket

Giả sử một stream sinh **200 sự kiện/giây**, payload trung bình **500 byte**, chia đều ra **16 shard**. Ước lượng *chỉ tính payload* cho một partition:

\[
\text{byte/partition} \approx
\frac{\text{sự kiện/giây} \times \text{byte/sự kiện} \times \text{giây/bucket}}
{\text{số shard}}
\]

- Bucket **1 ngày**: `200 × 500 × 86.400 / 16 = 540.000.000 byte`, khoảng **540 MB payload/partition**.
- Bucket **1 giờ**: `200 × 500 × 3.600 / 16 = 22.500.000 byte`, khoảng **22,5 MB payload/partition**.

Kích thước thật còn gồm key, metadata, overhead của SSTable, compression và phần dữ liệu tồn dư khi xóa; tải có thể lệch giữa shard. Đây là phép tính khởi đầu để loại bỏ thiết kế rõ ràng thiếu giới hạn, **không phải ngưỡng “partition an toàn” chung cho Cassandra**. Cần kiểm tra bằng số đo thực tế, mô hình truy vấn, compaction và các khuyến nghị tương ứng phiên bản triển khai.

Với các stream nhỏ, 16 shard lại có thể là chi phí không cần thiết; số shard nên được chọn theo phân bố tải và cập nhật có kiểm soát.

## 7. So sánh cách xử lý theo từng NoSQL

| Công nghệ | Điểm nóng/kích thước thường gặp | Giải pháp có thể áp dụng | Đánh đổi cần nhớ |
|---|---|---|---|
| **MongoDB – document** | Một document bị cập nhật liên tục; mảng embedded tăng không giới hạn | Tách collection con, bounded embedding, compound index, optimistic concurrency, sharded counter khi phù hợp | Join ở ứng dụng/aggregation; giao dịch nhiều document có chi phí; không thể chia một document nóng chỉ bằng hashed shard key |
| **Redis – key-value** | Một key đọc/ghi cực lớn; Hash/List/Sorted Set quá nhiều phần tử; cache stampede | Cache phân tầng, giảm kích thước, TTL jitter, đọc theo trang, multi-key/shard có chủ đích, `UNLINK` | Phân tán key ảnh hưởng invalidation, tổng hợp và nhất quán; TTL không bảo đảm không có stale value |
| **Cassandra – wide-column** | Partition key quá rộng về thời gian; một partition quá nhiều hàng hoặc ghi quá dày | Bucket theo giờ/ngày/tháng, bổ sung shard, chọn clustering columns, TTL/retention hợp lý | Read fan-out và merge; cần vận hành phiên bản bucket/shard, compaction, tombstone |
| **Neo4j – graph** | Supernode có rất nhiều quan hệ, truy vấn duyệt rộng; cập nhật quan hệ tập trung | Giới hạn hướng/loại quan hệ, lọc sớm, chỉ mục/constraint, projection chuyên biệt, cân nhắc node trung gian | Thay đổi cấu trúc graph và ngữ nghĩa traversal; degree cao không tự chứng minh là nghẽn |

### Trường hợp không nên phân tán ghi bừa bãi

Một bộ đếm lượt xem có thể chấp nhận tổng hợp trễ; **số lượng hàng có thể bán** thường không được. Nếu chia tồn kho của một SKU thành 16 bản sao rồi cho mỗi nơi tự trừ độc lập, cùng lúc 16 yêu cầu có thể đều được chấp nhận quá giới hạn tổng. Chỉ có thể dùng phân vùng tồn kho khi thiết kế **quota/reservation** phân bổ trước và duy trì invariant, hoặc đặt quyết định cuối tại nguồn dữ liệu có kiểm soát cạnh tranh.

Tương tự, *eventual consistency* của projection không đủ cho API phải bảo đảm “đã trừ tiền đúng một lần”. Cần nêu rõ nơi có thẩm quyền, điều kiện ghi, idempotency và xử lý yêu cầu trùng khi timeout.

## 8. Kế hoạch di chuyển khi dữ liệu đang bị nóng hoặc quá lớn

Với hệ thống đã chạy, sửa schema không chỉ là đổi primary key. Một quy trình an toàn:

1. **Đo và xác nhận:** tìm top keys/partitions theo request rate, kích thước, p99, lỗi/timeout, số lần retry và truy vấn chậm.
2. **Chọn mô hình mới:** định nghĩa giới hạn số phần tử/byte/thời gian của mỗi đơn vị; xác nhận query patterns và đặc tính nhất quán.
3. **Tạo cấu trúc mới có version:** ví dụ `events_by_stream_bucket_v2` với `bucket + shard`; quản lý cách đọc bucket cũ và mới.
4. **Backfill theo lô có kiểm soát:** đọc nguồn có thẩm quyền, ghi sang mô hình mới bằng thao tác idempotent; checkpoint tiến độ, không gây tải đột biến.
5. **Đồng bộ thay đổi trong thời gian chuyển:** qua CDC/outbox hoặc cơ chế đã xác định; xử lý sự kiện đến trễ và ghi trùng.
6. **So sánh, chuyển đọc từng phần:** kiểm tra số hàng, checksum/trường then chốt, độ trễ, p99 và tính đúng thứ tự phân trang; chỉ chuyển hẳn khi mục tiêu đạt.
7. **Thu hồi dữ liệu cũ theo chính sách:** sau khi cửa sổ rollback/retention đã được xác nhận và có phương án khôi phục.

**Dual-write từ application** đến hai kho độc lập có rủi ro ghi một nơi thành công một nơi thất bại. Nếu dùng, phải thiết kế công cụ đối soát/bù và quản lý lỗi; outbox hoặc CDC thường giúp kiểm soát luồng đồng bộ tốt hơn khi có nguồn có thẩm quyền.

## 9. Kiểm thử, quan sát và vận hành

### 9.1. Không chỉ kiểm thử tải phân bố đều

Thiết lập dữ liệu thử nghiệm có cả trường hợp bình thường lẫn cực đoan:

- **Hot read:** 50% request đọc cùng một `postId`; tạo cache hit và cache miss đồng loạt.
- **Hot write:** hàng trăm luồng cùng tăng bộ đếm hoặc cập nhật cùng `orderId`; quan sát conflict, retry và độ trễ.
- **Large record:** document có mảng gần ngưỡng kích thước chấp nhận; Redis key có hàng trăm nghìn phần tử; API chỉ cần trang đầu.
- **Wide partition:** một stream có hàng triệu hàng, nhiều tombstone và sự kiện đến trễ; truy vấn cả trong và ngoài bucket hiện tại.
- **Graph skew:** một node có degree cao bất thường; đo thời gian các truy vấn traversal cụ thể bằng `PROFILE`.
- **Failure/recovery:** Redis mất kết nối, Cassandra node bị chậm, consumer chậm hoặc phát lại sự kiện; xác nhận hành vi retry/backoff và khả năng hội tụ.

### 9.2. Chỉ số cần quan sát

| Nhóm | Chỉ số/chứng cứ cần thu | Câu hỏi cần trả lời |
|---|---|---|
| API/Java | p50/p95/p99, throughput, timeout, queue depth, số retry | Người dùng có gặp chậm khi tải lệch? |
| Phân bố key | Top keys theo số request, cập nhật và kích thước | Có phải một vài key chiếm phần lớn lưu lượng? |
| MongoDB | Profiler/slow query, `explain`, document size, conflict, hoạt động shard | Có document/index/shard nào là nút nghẽn? |
| Redis | Latency/slowlog, memory usage, big keys, evictions, hit/miss | Có thao tác toàn bộ collection hoặc cache stampede? |
| Cassandra | Kích thước partition, tombstone, read/write latency, compaction, GC/repair, phân bố tải | Bucketing có giữ kích thước và tải trong mức đo được? |
| Neo4j | Query plan, thời gian traversal, rows/relationships expanded, contention | Truy vấn có thực sự bị ảnh hưởng bởi supernode? |
| Đồng bộ | Outbox/consumer lag, replay, dữ liệu sai khác giữa nguồn và projection | Sau sự cố có tái dựng được kết quả đúng? |

Với các giá trị cực trị, nên xem cả **max, percentile, phân bố theo tenant/key và xu hướng theo thời gian**, không lấy trung bình toàn cụm để kết luận.

### 9.3. Tiêu chí chấp nhận ví dụ

Thay vì tuyên bố “partition phải nhỏ hơn X MB” trong mọi hệ thống, dự án nên định nghĩa tiêu chí có thể đo: `p99 GET /posts/{id}` dưới mục tiêu latency của API ở tải thực tế; tỷ lệ conflict không vượt mức chấp nhận; partition trong hệ thống thử nghiệm có thể đọc, repair và compact trong thời gian mục tiêu; API nhiều shard không vượt giới hạn số request và memory đã đặt.

Các ngưỡng cụ thể được quyết định qua benchmark với phiên bản database, cấu hình replication, mô hình dữ liệu và hạ tầng thực tế. **Không có một số shard, TTL hay kích thước bucket đúng cho mọi workload.**

## 10. Bài tập thiết kế

### Bài tập 1 — Bộ đếm lượt xem

Trang tin có một bài được xem cực nhiều, mỗi lượt xem cập nhật trực tiếp `viewCount` trên cùng một MongoDB document. Hãy đề xuất cách giảm điểm nóng nếu số lượt xem được phép trễ 30 giây.

**Gợi ý đáp án:** ghi nhận lượt xem qua batch/queue, hoặc chia counter thành nhiều shard, rồi hợp nhất thành một giá trị tổng hợp định kỳ; giảm ghi trực tiếp trên document nội dung. Xác định rõ xử lý sự kiện trùng, độ trễ hiển thị và cách đối soát khi consumer lỗi. Nếu cần số lượt xem duy nhất, phải có quy tắc chống đếm trùng theo ID phù hợp.

### Bài tập 2 — Lịch sử tương tác 3 năm

Một bảng Cassandra dùng `PRIMARY KEY ((user_id), event_time)` và lưu mọi hành động của người dùng trong ba năm. Vì sao `LIMIT 20` chưa giải quyết triệt để?

**Gợi ý đáp án:** `LIMIT` chỉ giới hạn hàng trả về trong một truy vấn; partition vẫn phình to. Thêm bucket theo khoảng thời gian đủ ngắn; nếu bucket mới vẫn nóng, thêm shard. Thiết kế API đọc nhiều bucket và merge để lấy 20 phần tử toàn cục; kiểm tra thời gian lưu và tombstone.

### Bài tập 3 — Cache danh sách quá lớn

Redis lưu một String JSON chứa toàn bộ bình luận của bài `P-101`. API chỉ hiển thị 25 bình luận đầu. Hãy thay đổi mô hình.

**Gợi ý đáp án:** lưu bình luận riêng trong MongoDB, index theo `postId, createdAt, _id`; dùng cursor/keyset pagination, cache từng trang hoặc trang đầu có TTL và giới hạn kích thước. Không đọc/ghi lại JSON của mọi bình luận mỗi khi xuất hiện bình luận mới.

### Bài tập 4 — Hashed shard key có đủ không?

Tất cả lệnh tăng lượt thích của bài `P-101` đi đến cùng một document MongoDB. Đổi shard key sang hashed thì điểm nóng có hết không?

**Gợi ý đáp án:** Không. Hashed shard key phân phối các **giá trị khóa khác nhau**; một document vẫn thuộc một shard. Cần giảm tần suất sửa document, tách counter shards hoặc thay đổi mô hình ghi nếu yêu cầu cho phép.

### Bài tập 5 — Supernode

Trong Neo4j, một node người dùng có vài triệu quan hệ. Có nhất thiết phải chia node này thành nhiều node ảo ngay không?

**Gợi ý đáp án:** Không. Đầu tiên đo các truy vấn thực tế với `PROFILE`; xem có đang duyệt toàn bộ quan hệ hay có thể lọc hướng/type, dùng index/constraint và giới hạn kết quả. Chỉ cân nhắc tái mô hình graph nếu nút này thực sự làm nghẽn truy vấn hoặc cập nhật và đã đánh giá ảnh hưởng đến semantics.

## 11. Kết luận thực hành

- **Khóa nóng** là vấn đề phân bố tải: tìm chính xác key, document, partition hoặc điểm đồng bộ đang tập trung request.
- **Bản ghi quá lớn** là vấn đề giới hạn đơn vị dữ liệu: tránh mảng/collection/value tăng không hạn mức; tách dữ liệu con và phân trang theo index.
- **Partition tăng vô hạn** là vấn đề vòng đời và mô hình khóa: thêm bucket theo thời gian, shard khi cần và đo kích thước/tải của partition trong thực tế.
- **Phân tán ghi luôn có giá:** đọc cần fan-out/merge, đồng bộ có thể trễ, retry cần idempotency và việc đổi quy tắc shard phải có phương án migration.
- **Chọn giải pháp theo invariant nghiệp vụ:** số lượt xem có thể tổng hợp trễ, nhưng tồn kho hoặc tiền không được đánh đổi tính đúng đắn chỉ để phân tán tải.

Với MongoDB, Redis, Cassandra và Neo4j, điểm bắt đầu tốt nhất vẫn là: **truy vấn nào đang xảy ra, khóa nào chịu tải, đơn vị nào tăng theo thời gian, dữ liệu cần chính xác đến đâu và phục hồi bằng cách nào**. Trả lời được năm câu hỏi đó giúp chọn driver và mô hình đọc/ghi phù hợp trước khi tối ưu tài nguyên.
