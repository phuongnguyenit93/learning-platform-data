# Chọn kho dữ liệu theo yêu cầu truy vấn, độ bền và tính nhất quán

Chọn cơ sở dữ liệu NoSQL không bắt đầu bằng câu hỏi “hệ nào nhanh nhất?”. Một lựa chọn chỉ có ý nghĩa khi gắn với các truy vấn cụ thể, điều kiện được phép báo ghi thành công, dữ liệu có thể mất khi lỗi và trạng thái người dùng được phép nhìn thấy sau một lần ghi.

Bài thực hành tổng hợp này thuộc module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Người học thiết kế đường truy cập dữ liệu cho một ứng dụng Java, so sánh MongoDB, Redis, Cassandra và Neo4j, rồi bảo vệ quyết định bằng truy vấn mẫu và kịch bản lỗi. Kết quả cần là một phương án có thể kiểm chứng, không phải danh sách đặc tính sản phẩm.

## 1. Mục tiêu và sản phẩm cần nộp

Sau bài thực hành, bạn cần:

- Chuyển yêu cầu chức năng thành các mẫu đọc/ghi có khóa, bộ lọc, thứ tự và giới hạn kết quả.
- Phân biệt tính nhất quán, độ bền và tính sẵn sàng; xác định mức bảo đảm theo từng thao tác.
- Chọn mô hình document, key-value, wide-column hoặc graph phù hợp với từng nhóm truy vấn.
- Chỉ rõ nguồn dữ liệu có thẩm quyền, bản sao phục vụ truy vấn và cách khôi phục chúng.
- Chọn cách dùng Java driver, chỉ mục, partition key, timeout và xử lý kết quả ghi chưa xác định.
- Giải thích vì sao một lựa chọn thay thế bị loại trong bối cảnh này.

Sản phẩm gồm một ma trận yêu cầu, sơ đồ luồng dữ liệu, mô hình lưu trữ tối thiểu, một số câu lệnh minh họa, kế hoạch kiểm chứng và một bản quyết định kiến trúc ngắn. Không bắt buộc triển khai đủ bốn hệ quản trị; số kho dữ liệu phải được biện minh bằng nhu cầu và năng lực vận hành.

## 2. Bối cảnh bài toán

Bạn xây dựng backend Java cho một nền tảng học trực tuyến một tenant. Hệ thống có các chức năng:

1. Đọc và chỉnh sửa thông tin khóa học có cấu trúc nội dung linh hoạt.
2. Ghi nhận quyền học sau khi xử lý một thông báo thanh toán đã được xác thực.
3. Hiển thị dữ liệu tóm tắt được truy cập thường xuyên.
4. Ghi hoạt động học và xem lịch sử gần đây của một học viên.
5. Tìm các khóa học tiên quyết trước khi đề xuất lộ trình.

Các con số sau là **giả định để thiết kế và đo thử**, không phải năng lực bảo đảm của bất kỳ sản phẩm nào:

| Nhóm dữ liệu | Quy mô và tải giả định | Truy vấn chính | Yêu cầu đáng chú ý |
|---|---|---|---|
| Danh mục khóa học | 50.000 khóa; document tối đa 200 KB; 1.000 lượt đọc/giây, 10 lượt sửa/giây | Đọc theo ID; liệt kê khóa đã xuất bản theo chủ đề và thời điểm | Trang công khai có thể trễ 60 giây; người biên tập cần thấy lần sửa của mình |
| Quyền học | 30 thao tác ghi/giây | Kiểm tra quyền theo học viên và khóa; xử lý lại cùng thông báo thanh toán | Không cấp quyền trùng; không mất bản ghi đã xác nhận trong mô hình lỗi đã cam kết |
| Dữ liệu tóm tắt | 10.000 lượt đọc/giây | Đọc theo một khóa xác định | Được phép dựng lại; không dùng cache cũ để quyết định cấp quyền |
| Hoạt động học | Trung bình 2.000 sự kiện/giây, khoảng 1 KB/sự kiện; giữ 30 ngày | 100 hoạt động mới nhất của một học viên trong khoảng thời gian | Có thể chậm vài giây; chấp nhận nhận lại sự kiện và phải xử lý trùng |
| Quan hệ tiên quyết | Khoảng 100.000 cạnh | Tìm khóa tiên quyết trong tối đa 5 bước | Dữ liệu đề xuất có thể trễ 30 giây; không dùng bản chiếu cũ cho quyết định bắt buộc |

Giả định nghiệp vụ giới hạn độ sâu quan hệ tiên quyết là 5 và kiểm tra giới hạn này khi thay đổi quan hệ. Nếu bỏ giả định đó, truy vấn giới hạn 5 bước không còn trả lời đầy đủ yêu cầu.

Trước khi chọn kho, hãy ghi lại các thông tin còn thiếu: tải đỉnh, số hoạt động tối đa của một học viên trong ngày, số quan hệ tại một node, kích thước payload thực tế, topology triển khai, ngân sách và mức lỗi cần chịu được. Các giá trị này có thể làm thay đổi thiết kế.

## 3. Chuyển yêu cầu thành hợp đồng dữ liệu

### 3.1. Viết câu hỏi truy vấn trước khi vẽ schema

Một yêu cầu “lưu hoạt động học” chưa đủ để thiết kế Cassandra hoặc lập chỉ mục MongoDB. Hãy viết cụ thể:

```text
Q1: Lấy khóa học theo courseId.
Q2: Lấy 20 khóa PUBLISHED thuộc một topic,
    sắp theo publishedAt giảm dần, phân trang ổn định.
Q3: Học viên learnerId hiện có quyền học courseId hay không?
Q4: Thông báo paymentEventId này đã được áp dụng chưa?
Q5: Lấy 100 hoạt động mới nhất của learnerId trong 7 ngày gần nhất.
Q6: Tìm tập khóa tiên quyết của courseId trong tối đa 5 bước.
```

Bổ sung cả truy vấn vận hành. Ví dụ: cần tìm sự kiện lỗi để phát lại không, có phải xuất toàn bộ dữ liệu của một học viên không, và phải xóa dữ liệu theo yêu cầu bằng những khóa nào? Một mô hình chỉ trả lời màn hình chính nhưng không hỗ trợ khôi phục hoặc quản trị sẽ tạo chi phí về sau.

### 3.2. Quy định ý nghĩa của “thành công”

Với thao tác cấp quyền học, phản hồi thành công phải có nghĩa rằng quyền đã được ghi bền vững theo cấu hình cam kết, hoặc một công việc bền vững đã được nhận và API đang trả trạng thái chờ xử lý. Không trả thông báo “đã cấp quyền” chỉ vì một message đã nằm trong bộ nhớ tiến trình.

Cần phân biệt:

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Tính nhất quán | Người đọc có thể thấy phiên bản nào, theo thứ tự nào? |
| Độ bền | Sau khi báo ghi thành công, dữ liệu sống sót qua những lỗi nào? |
| Tính sẵn sàng | Khi thiếu node hoặc mất kết nối, thao tác còn được phục vụ không? |
| RPO | Trong một sự cố và cách khôi phục đã định, chấp nhận mất dữ liệu đến đâu? |
| RTO | Chấp nhận mất bao lâu để khôi phục mức phục vụ yêu cầu? |

RPO bằng 0 chỉ có ý nghĩa khi nêu mô hình lỗi và phạm vi khôi phục. Không có cấu hình đơn lẻ nào bảo đảm không mất dữ liệu trước mọi lỗi đồng thời, mọi lỗi phần mềm, xóa nhầm và mất toàn bộ hạ tầng.

### 3.3. Chia yêu cầu nhất quán theo thao tác

Không nhất thiết toàn hệ thống cùng dùng một mức nhất quán:

- Người biên tập cần đọc lại được nội dung mình vừa sửa; có thể thực hiện qua nguồn chính và session phù hợp.
- Người xem danh mục chấp nhận bản công khai chậm tối đa theo ngân sách đã định.
- Kiểm tra quyền học phải dựa trên nguồn có thẩm quyền hoặc cơ chế được thiết kế để bảo đảm đúng quyền.
- Lịch sử hoạt động và đề xuất lộ trình chấp nhận trễ, nhưng cần đo độ trễ và có cách phát hiện bản chiếu không còn cập nhật.

“Eventual consistency” không tự đặt ra giới hạn 30 giây. Giới hạn đó là mục tiêu của toàn pipeline, cần theo dõi, kiểm thử và xử lý khi vi phạm.

## 4. So sánh bốn mô hình theo chính bài toán

| Kho dữ liệu | Điểm phù hợp | Điều phải thiết kế cẩn thận | Không được suy ra tự động |
|---|---|---|---|
| MongoDB | Document khóa học; bộ lọc và chỉ mục; nhóm ghi có giao dịch khi cần | Kích thước document, index theo truy vấn, write/read concern, session, transaction và shard key nếu mở rộng | Document có nghĩa là mọi truy vấn đều rẻ; đọc majority luôn là phiên bản mới nhất trên mọi đường đọc |
| Redis | Cache và trạng thái truy cập theo key; thao tác nguyên tử theo cấu trúc dữ liệu | TTL, eviction, cache miss, persistence nếu cần, replication và xử lý hot key | Nhanh đồng nghĩa bền; replica failover bảo đảm không mất mọi ghi đã nhận |
| Cassandra | Ghi hoạt động lớn, truy vấn theo partition và khoảng thời gian | Thiết kế theo truy vấn, kích thước partition, consistency level, commit log, TTL, repair và xóa dữ liệu | Tăng node sửa được mọi partition key; QUORUM biến mọi chuỗi đọc-sửa-ghi thành transaction |
| Neo4j | Truy vấn quan hệ nhiều bước, điều kiện theo đường đi | Cardinality, điểm bắt đầu có index, giới hạn traversal, transaction, routing và đọc sau ghi | Graph luôn cần cho mọi quan hệ; giới hạn độ sâu tự ngăn mọi truy vấn nổ kết quả |

Các hệ này có thể đảm nhiệm nhiều vai trò hơn bảng nêu. Bảng chỉ đánh giá mức phù hợp đối với bộ yêu cầu của bài thực hành.

Một phương án dùng MongoDB cho cả danh mục, quyền học và hoạt động có thể hợp lý ở giai đoạn đầu. Việc bổ sung Cassandra hoặc Neo4j chỉ đáng làm khi truy vấn, tải đo được hoặc yêu cầu vận hành tạo ra lợi ích đủ lớn để bù chi phí hệ phân tán và pipeline đồng bộ.

## 5. Phương án tham chiếu và nguồn có thẩm quyền

Một phương án mở rộng cho toàn bộ bài tập:

```mermaid
flowchart LR
    API[Backend Java] --> M[(MongoDB: khóa học, quyền học, outbox)]
    API --> R[(Redis: cache)]
    API --> C[(Cassandra: hoạt động theo học viên và ngày)]
    API --> G[(Neo4j: bản chiếu quan hệ tiên quyết)]
    M --> W[Worker đọc outbox]
    W --> R
    W --> G
    E[Luồng sự kiện có khả năng phát lại] --> I[Consumer hoạt động]
    I --> C
```

Đây là phương án tham chiếu để phân tích, không phải yêu cầu triển khai bốn cơ sở dữ liệu ngay từ đầu.

| Dữ liệu | Nguồn có thẩm quyền | Bản phục vụ đọc bổ sung | Khi bản bổ sung hỏng |
|---|---|---|---|
| Nội dung khóa học | MongoDB | Redis | Đọc nguồn theo giới hạn tải, rồi nạp lại cache |
| Quyền học | MongoDB | Có thể cache theo hợp đồng riêng | Quay về nguồn; không tự suy ra quyền từ cache thiếu dữ liệu |
| Quan hệ tiên quyết | Dữ liệu gốc trong MongoDB | Neo4j | Dựng lại từ snapshot và thay đổi phát sinh sau snapshot |
| Hoạt động gần đây | Cassandra cho truy vấn trực tuyến; luồng lưu giữ sự kiện hỗ trợ phát lại trong cửa sổ cam kết | Có thể có trang tổng hợp | Phát lại dữ liệu còn trong cửa sổ lưu giữ |

Nếu luồng sự kiện chỉ giữ 7 ngày nhưng Cassandra giữ 30 ngày, bạn không thể khẳng định phát lại sẽ dựng lại được toàn bộ 30 ngày. Muốn có khả năng đó cần thời hạn lưu phù hợp hoặc bản sao lưu khác đã được kiểm chứng phục hồi.

## 6. Thiết kế đường đọc/ghi cụ thể

### 6.1. MongoDB cho danh mục và quyền học

Document khóa học có thể nhóm các trường thường được đọc cùng nhau:

```json
{
  "_id": "course-101",
  "title": "Java và truy cập NoSQL",
  "topic": "data",
  "status": "PUBLISHED",
  "publishedAt": "2026-11-01T08:00:00Z",
  "summary": "...",
  "version": 12
}
```

Trong triển khai thật, `publishedAt` nên được lưu bằng kiểu thời gian phù hợp của driver, không mặc định chuỗi minh họa là schema bắt buộc. Không nhét toàn bộ hoạt động học hay danh sách học viên tăng vô hạn vào document khóa học.

Chỉ mục cho Q2 cần được xét cùng bộ lọc và sort:

```javascript
db.courses.createIndex({
  status: 1,
  topic: 1,
  publishedAt: -1,
  _id: -1
})
```

Dùng `_id` làm khóa phân xử khi nhiều khóa học có cùng `publishedAt`. Phân trang bằng con trỏ cần áp điều kiện tiếp nối trên cặp `(publishedAt, _id)`, không chỉ trên thời gian. Kiểm tra execution plan bằng dữ liệu có cardinality gần thực tế trước khi kết luận index phù hợp.

Quyền học có thể dùng một khóa xác định từ học viên và khóa học hoặc unique index trên cặp này. Mã sự kiện thanh toán cũng cần ràng buộc chống xử lý trùng. Nếu một lần xử lý phải đồng thời ghi dấu đã nhận sự kiện, cập nhật quyền học và tạo outbox, cần một transaction phù hợp hoặc một mô hình document có đơn vị ghi nguyên tử tương đương.

Cấu hình minh họa cho thao tác quan trọng trong Java Sync Driver:

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> durableEnrollments = database
    .getCollection("enrollments")
    .withWriteConcern(WriteConcern.MAJORITY.withJournal(true))
    .withReadConcern(ReadConcern.MAJORITY);
```

Đoạn mã chỉ minh họa concern cho collection. Cần cấu hình topology, read preference, timeout, transaction và session theo đường thao tác thực tế. `majority` read concern tránh đọc dữ liệu chưa được majority commit theo ngữ nghĩa của hệ thống; nó không đồng nghĩa mọi lần đọc ở mọi replica luôn nhận giá trị mới nhất theo thời gian thực.

Để đáp ứng yêu cầu người biên tập thấy lần ghi của mình khi dùng nhiều thao tác liên tiếp, xem xét session có causal consistency và concern phù hợp, hoặc luồng đọc trực tiếp từ nguồn có thẩm quyền đáp ứng hợp đồng. Session cũng phải được truyền xuyên suốt các thao tác liên quan.

Nếu có sự cố khiến không đáp ứng được write concern, API không được đổi sang mức ghi yếu hơn một cách âm thầm chỉ để trả thành công. Write concern timeout cũng không chứng minh dữ liệu chưa được ghi; kết quả có thể chưa xác định và cần đối soát bằng mã thao tác.

### 6.2. Redis cho cache có thể dựng lại

Cache tóm tắt khóa học theo key:

```redis
SET course:summary:course-101 "<serialized-summary>" EX 60
GET course:summary:course-101
```

Luồng cache-aside:

1. Đọc key trong Redis.
2. Nếu hit và dữ liệu hợp lệ, trả về.
3. Nếu miss, đọc MongoDB, tạo summary và ghi cache với TTL.
4. Khi dữ liệu gốc đổi, phát yêu cầu invalidation qua pipeline có thể thử lại.

TTL 60 giây không tự chứng minh dữ liệu luôn trễ tối đa 60 giây. Nếu nguồn đọc để nạp cache cũng cũ, hoặc một lần đọc cũ ghi cache sau invalidation, tổng độ trễ có thể lớn hơn. Cần tính cả độ trễ nguồn, thời gian request và race khi nạp lại; có thể đưa version vào cache và dùng chiến lược nạp/loại bỏ phù hợp.

Khi Redis lỗi, không cho mọi request đồng loạt đổ về MongoDB mà không giới hạn. Dùng giới hạn đồng thời, hợp nhất các lần nạp cùng key, timeout ngắn và chính sách suy giảm phù hợp. Dữ liệu công khai có thể được phục vụ từ bản cũ nếu hợp đồng cho phép; kiểm tra quyền học cần đường xử lý riêng.

Trong phương án này, mất cache không mất dữ liệu có thẩm quyền. Do đó tiêu chí chọn persistence cho Redis dựa vào thời gian khôi phục và tải nạp lại. Nếu đổi Redis thành nơi giữ dữ liệu không thể dựng lại, phải đánh giá lại persistence, fsync, replication, failover, eviction và RPO; không kế thừa kết luận của bài toán cache.

### 6.3. Cassandra cho lịch sử hoạt động theo khóa truy vấn

Một bảng phục vụ Q5:

```sql
CREATE TABLE activity_by_learner_day (
    learner_id text,
    activity_day date,
    occurred_at timestamp,
    event_id uuid,
    course_id text,
    activity_type text,
    payload text,
    PRIMARY KEY ((learner_id, activity_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Partition key là `(learner_id, activity_day)`. Clustering key phục vụ truy vấn theo thời gian trong partition. `event_id` phân biệt các sự kiện có cùng timestamp, nhưng không tự chống trùng trên mọi dữ liệu: khi phát lại phải giữ nguyên cả ngày, thời điểm và event ID để cùng sự kiện đi vào cùng primary key.

Truy vấn một ngày:

```sql
SELECT occurred_at, event_id, course_id, activity_type, payload
FROM activity_by_learner_day
WHERE learner_id = ?
  AND activity_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 100;
```

Để lấy 100 sự kiện gần nhất trong 7 ngày, ứng dụng duyệt các bucket ngày từ mới tới cũ, chỉ đọc đủ số cần thiết và giữ quy tắc thứ tự ổn định. Không dùng một truy vấn không giới hạn trên toàn cluster để bù cho partition key chưa phù hợp.

Driver Java cần tái sử dụng `CqlSession`, chuẩn bị câu lệnh một lần cho hình dạng truy vấn ổn định, bind tham số và đặt consistency/timeout phù hợp. Khi tải lớn, giới hạn số request đang chờ thay vì mở kết nối hoặc tạo session theo từng HTTP request.

Thiết kế này còn cần trả lời:

- Một học viên rất hoạt động có tạo partition quá lớn trong một ngày không?
- Nếu một học viên tạo hot partition, chia bucket nhỏ hơn hay thêm shard sẽ làm đường đọc phức tạp thế nào?
- Cách gán TTL có giữ đúng 30 ngày theo thời điểm sự kiện không? Nếu phát lại sự kiện cũ với TTL đầy đủ mới, dữ liệu có thể được giữ lâu hơn dự kiến.
- Compaction, tombstone và repair có phù hợp với dữ liệu có TTL không?

Với replication factor 3 trong một datacenter, `LOCAL_QUORUM` thường yêu cầu hai replica trong datacenter đó đáp ứng thao tác. Mức này không tự biến nhiều câu lệnh thành transaction và không giải quyết mọi xung đột ghi. Nó cũng không xác định toàn bộ độ bền trước mất điện: cần xem `durable_writes`, commit log, chế độ đồng bộ ghi log, loại lưu trữ và mô hình lỗi.

### 6.4. Neo4j cho bản chiếu quan hệ tiên quyết

Mô hình graph:

```text
(:Course {courseId: "course-advanced"})
    -[:REQUIRES]->
(:Course {courseId: "course-basic"})
```

Ràng buộc ID giúp đảm bảo điểm bắt đầu xác định:

```cypher
CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course) REQUIRE c.courseId IS UNIQUE;
```

Truy vấn tập tiên quyết:

```cypher
MATCH (c:Course {courseId: $courseId})-[:REQUIRES*1..5]->(p:Course)
RETURN DISTINCT p.courseId AS prerequisiteId;
```

Giới hạn 5 bước dựa trên ràng buộc nghiệp vụ của đề bài. Dù vậy, số đường đi vẫn có thể rất lớn nếu graph dày. Cần kiểm tra execution plan, cardinality, timeout và dữ liệu có nhiều nhánh; không kết luận truy vấn rẻ chỉ vì kết quả cuối cùng có `DISTINCT`.

Java driver nên được tái sử dụng ở mức ứng dụng; session/transaction được quản lý theo đơn vị công việc phù hợp. Trong một cluster có routing, đường đọc sau ghi cần xét bookmark và chế độ truy cập. Một managed transaction có thể được driver thực thi lại, vì vậy không đặt tác dụng phụ bên ngoài không thể lặp an toàn vào callback transaction.

Bản chiếu cần mang version hoặc mốc sự kiện để consumer bỏ qua bản cập nhật cũ và theo dõi độ trễ. Nếu graph chậm hơn 30 giây, màn hình đề xuất phải có cách báo trạng thái hoặc dùng phương án suy giảm đã định. Khi nghiệp vụ đổi thành kiểm tra điều kiện tiên quyết bắt buộc trước cấp quyền, cần đánh giá lại việc dùng bản chiếu trễ cho quyết định đó.

## 7. Không coi hai lần ghi là một giao dịch

Một sai lầm phổ biến là:

```text
1. Ghi khóa học vào MongoDB.
2. Ghi quan hệ sang Neo4j.
3. Xóa cache Redis.
4. Trả thành công.
```

Nếu tiến trình chết giữa bước 1 và bước 2, ba kho không đồng bộ. Bọc đoạn Java bằng một annotation transaction không tự tạo transaction phân tán cho các driver độc lập.

Một hướng triển khai là outbox:

1. Ghi thay đổi dữ liệu gốc và bản ghi outbox trong cùng transaction MongoDB phù hợp.
2. Worker nhận outbox và cập nhật graph/cache.
3. Worker ghi nhận kết quả theo cơ chế có thể khôi phục sau lỗi.
4. Consumer xử lý lặp an toàn bằng event ID, version và thao tác cập nhật phù hợp.

Outbox không tự cung cấp exactly-once trên toàn hệ. Worker có thể chết sau khi ghi Neo4j nhưng trước khi đánh dấu đã xử lý. Vì vậy consumer phải chịu được việc cùng sự kiện được gửi lại. Thứ tự sự kiện theo từng aggregate cũng cần được bảo vệ; chống trùng không đồng nghĩa xử lý đúng thứ tự.

Khi dựng lại graph từ snapshot, cần giữ mốc snapshot và áp dụng những thay đổi sau mốc đó. Không dựng lại từ snapshot trong nhiều giờ rồi tuyên bố graph đã cập nhật nếu không có bước bắt kịp thay đổi phát sinh.

## 8. Ước lượng dung lượng trước khi thử tải

Với hoạt động học, nếu trung bình thật sự là 2.000 sự kiện/giây liên tục và mỗi sự kiện 1.000 byte:

```text
Dung lượng thô/ngày
= 2.000 × 86.400 × 1.000
= 172.800.000.000 byte ≈ 172,8 GB

Dung lượng thô/30 ngày
≈ 5,184 TB

Với replication factor 3
≈ 15,552 TB dữ liệu được nhân bản trước các chi phí khác
```

Các con số dùng GB/TB thập phân. Chưa tính khóa, metadata, index, log, compaction, khoảng trống vận hành, backup và hiệu quả nén. Chúng cũng không phải dự toán đĩa cuối cùng. Nếu 2.000 chỉ là tải đỉnh thì không được dùng nó như tải trung bình cả ngày.

Tiếp theo cần ước lượng dung lượng và tốc độ ghi trên **mỗi partition**, không chỉ toàn cluster. Một cluster còn dư tài nguyên vẫn có thể chậm vì một partition hoặc một key nhận quá nhiều truy cập.

Với cache, đo kích thước sau serialize và overhead thực tế trong Redis. Với graph, số cạnh, độ phân nhánh và số đường đi thường ảnh hưởng truy vấn hơn chỉ riêng số node. Với MongoDB, kích thước index và working set cần được xét cùng document.

## 9. Kế hoạch kiểm chứng quyết định

### 9.1. Kiểm chứng truy vấn và độ trễ

Tạo bộ dữ liệu có phân bố gần thực tế: khóa học ít người xem và khóa học nóng, học viên ít hoạt động và học viên rất hoạt động, graph thưa và graph có nhiều nhánh.

Với mỗi đường truy cập, đo:

- Throughput và latency p50/p95/p99 ở tải ổn định và tải đỉnh.
- Kích thước kết quả, thời gian chờ kết nối và request đang chờ.
- Index/partition thực sự được truy cập, số dữ liệu phải đọc và số vòng gọi mạng.
- Cache hit ratio, tải tăng tại nguồn khi miss và độ trễ bản chiếu.

SLO do nhóm đặt dựa trên trải nghiệm và ngân sách. Không điền kết quả giả để chứng minh phương án tham chiếu; một lựa chọn chỉ đạt sau khi đo.

### 9.2. Kiểm chứng nhất quán và ghi lặp

| Kịch bản | Kết quả cần quan sát |
|---|---|
| Hai request cùng sửa một phiên bản khóa học | Phát hiện xung đột theo hợp đồng; không âm thầm làm mất cập nhật |
| Nhận lại cùng thông báo thanh toán | Không tạo quyền hoặc tác dụng phụ trùng |
| Đọc sau khi biên tập lưu thành công | Đường đọc đáp ứng cam kết thấy lần ghi của mình |
| Outbox được xử lý lại | Graph và cache vẫn đúng; không nhân đôi quan hệ hoặc lùi version |
| Sự kiện đến sai thứ tự | Bản cũ không ghi đè bản mới |
| Activity được phát lại | Không tạo dòng mới cho cùng sự kiện do đổi khóa hoặc thời điểm |

### 9.3. Kiểm chứng lỗi và độ bền

Thực hiện trên môi trường thử nghiệm có kiểm soát:

1. Dừng node hoặc cô lập kết nối trong giới hạn mô hình lỗi, ghi nhận thao tác nào được xác nhận và thao tác nào timeout.
2. Khởi động lại và đối chiếu dữ liệu đã được xác nhận bằng một sổ theo dõi độc lập của bài thử.
3. Làm Redis mất dữ liệu, đo thời gian dựng cache và tải dồn xuống MongoDB.
4. Dừng consumer graph, đo độ trễ tăng rồi thời gian bắt kịp khi khởi động lại.
5. Mô phỏng worker chết sau khi ghi đích nhưng trước khi đánh dấu outbox hoàn tất.
6. Phục hồi từ backup vào môi trường riêng và đo RPO/RTO thực tế.

Một bài thử dừng process không đại diện đầy đủ cho mất điện, hỏng đĩa hay mất toàn vùng. Báo cáo phải ghi rõ loại lỗi đã kiểm chứng và những loại lỗi chưa được kiểm chứng.

## 10. Ma trận quyết định cần hoàn thành

Dùng mẫu dưới đây cho mỗi nhóm dữ liệu:

| Tiêu chí | Quyết định của nhóm |
|---|---|
| Truy vấn và khóa truy cập | Ghi bộ lọc, thứ tự, giới hạn và đường phân trang |
| Nguồn có thẩm quyền | Chỉ rõ kho nào quyết định trạng thái đúng |
| Mô hình và schema | Document/key/partition/graph cùng ví dụ cụ thể |
| Index hoặc partition key | Giải thích bằng truy vấn và phân bố dữ liệu |
| Nhất quán | Ghi rõ bảo đảm của từng đường đọc/ghi và cấu hình liên quan |
| Độ bền | Định nghĩa lúc báo thành công, topology và loại lỗi phải chịu được |
| RPO/RTO | Nêu phạm vi, backup và bằng chứng khôi phục |
| Java driver | Vòng đời client/session, timeout, pool và giới hạn đồng thời |
| Retry | Thao tác nào lặp an toàn, mã chống trùng và cách xử lý kết quả chưa rõ |
| Mở rộng | Hot key/partition, tăng trưởng dữ liệu và chi phí truy vấn |
| Phương án thay thế | Một lựa chọn khác và điều kiện khiến nó tốt hơn |
| Bằng chứng | Kết quả đo, truy vấn mẫu, execution plan và thử lỗi |

Một bản quyết định tốt có thể ngắn nhưng phải nối được từ yêu cầu đến cách kiểm chứng:

> Chọn Redis cho tóm tắt công khai theo key vì dữ liệu có thể dựng lại và chấp nhận trễ. MongoDB vẫn là nguồn nội dung. Dùng TTL, invalidation qua outbox và giới hạn nạp lại khi cache lỗi. Quyết định được chấp nhận khi thử mất cache không làm vượt giới hạn tải của nguồn và độ cũ của summary đạt ngân sách đã đặt.

## 11. Biến thể để kiểm tra khả năng thích nghi

Hãy sửa phương án khi nhận một trong các yêu cầu mới:

- **Chỉ có hai kỹ sư vận hành và tải hoạt động còn thấp:** cân nhắc một kho chính cùng Redis, hoãn graph/wide-column đến khi truy vấn hoặc tải chứng minh nhu cầu.
- **Hoạt động phải phân tích tùy ý trên toàn bộ học viên:** bảng theo học viên/ngày không tự phục vụ mọi báo cáo; cân nhắc pipeline và hệ phân tích bổ sung thay vì ép truy vấn quét vào API trực tuyến.
- **Quan hệ tiên quyết chỉ có một cấp và ít thay đổi:** MongoDB có thể lưu danh sách ID phù hợp; chi phí Neo4j có thể chưa cần thiết.
- **Người dùng ở nhiều vùng và yêu cầu cấp quyền phải luôn sẵn sàng khi mất liên lạc giữa vùng:** cần làm rõ xung đột, quyền sở hữu ghi, mức trễ và loại thao tác được phép tiếp tục. Không chỉ đổi tên cơ sở dữ liệu rồi coi yêu cầu đã được giải quyết.
- **Lịch sử hoạt động trở thành chứng cứ không được mất sau xác nhận:** đánh giá lại điểm nhận bền vững, cấu hình ghi, lưu giữ, backup và cách xác nhận đầu cuối; chấp nhận trễ vài giây không đồng nghĩa chấp nhận mất dữ liệu.

Bài thực hành đạt yêu cầu khi mỗi lựa chọn kho dữ liệu đều trả lời được ba câu hỏi: truy vấn nào làm nó phù hợp, dữ liệu nào có thể mất dưới loại lỗi nào, và người đọc được phép thấy trạng thái nào. Tên sản phẩm chỉ là kết quả của ba câu trả lời đó.