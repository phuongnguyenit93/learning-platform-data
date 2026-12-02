# Truy vấn có phạm vi phân vùng rõ ràng và nguy cơ dùng ALLOW FILTERING

Trong cơ sở dữ liệu quan hệ, một lập trình viên quen viết `SELECT ... WHERE state = 'COMPLETED'` rồi hy vọng bộ tối ưu sẽ chọn index hoặc quét bảng khi cần. Với **Apache Cassandra**, cùng tư duy đó có thể khiến truy vấn CQL **bị từ chối** hoặc, nếu cố thêm `ALLOW FILTERING`, phải đọc và lọc lượng dữ liệu lớn trên nhiều node trước khi trả vài hàng. Cassandra thường đạt hiệu quả cao khi **biết chính xác partition nào chứa dữ liệu cần đọc** và chỉ duyệt một đoạn phù hợp trong partition đó.

Bài thuộc chương **Cassandra căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, phục vụ việc xây dựng ứng dụng Java truy cập MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), có xét chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trọng tâm là **partition key, clustering key, CQL WHERE, partition-bounded query**, cách nhận diện **`ALLOW FILTERING` nguy hiểm**, mô hình hóa bảng theo access pattern và triển khai qua **Apache Cassandra Java Driver 4.x**. Các câu lệnh và lựa chọn index có thể phụ thuộc phiên bản Cassandra/distribution đang triển khai; luôn kiểm thử trên topology tương ứng.

> **Quy tắc nền tảng:** Trong Cassandra, hãy thiết kế **truy vấn cần chạy trước**, rồi mới thiết kế bảng và khóa. `ALLOW FILTERING` không phải “bật optimizer tìm cách nhanh hơn”, mà là cho phép một số truy vấn phải lọc dữ liệu ngoài đường truy cập tối ưu; khối lượng quét có thể rất lớn và khó dự đoán từ số hàng trả về.

## 1. Vì sao Cassandra quan tâm partition hơn một bảng SQL thông thường?

Cassandra là cơ sở dữ liệu wide-column phân tán. Dữ liệu được phân phối tới các node dựa trên **partition key** và cơ chế partitioner/token ring. Một bảng CQL có thể chứa hàng tỷ hàng, nhưng nếu request biết đầy đủ partition key, coordinator có thể định tuyến tới nhóm replica chịu trách nhiệm cho partition đó, theo topology và consistency level.

```mermaid
flowchart LR
    J["Java service"] --> C["Coordinator"]
    C --> K["Hash đầy đủ partition key → token"]
    K --> P1["Replica nhóm partition A"]
    K --> P2["Replica nhóm partition B"]
    K --> P3["Replica nhóm partition C"]
    P2 --> S["Đọc hàng theo clustering key"]
    S --> J
```

Sơ đồ này mô tả **đường định tuyến logic**, không hàm ý một truy vấn luôn đọc từ đúng một replica. Cassandra có thể liên hệ nhiều replica theo consistency level, speculation/retry và điều kiện lỗi. Nhưng việc xác định partition giúp **khoanh phạm vi dữ liệu** trước khi đọc hàng.

Nếu thiếu partition key, Cassandra không thể suy ra tập replica nhỏ chỉ từ một cột bất kỳ. Một truy vấn kiểu `WHERE state='COMPLETED'` có thể phải tìm khắp nhiều partition và node, thay vì đọc trực tiếp tập hàng cần thiết.

### 1.1. Kết quả nhỏ không đồng nghĩa công việc nhỏ

Một API chỉ trả `LIMIT 10` hàng vẫn có thể tiêu tốn nhiều CPU, mạng và I/O nếu nó phải kiểm tra hàng triệu candidate trước khi tìm đủ 10 hàng phù hợp. Đối với Cassandra, **khoảng dữ liệu cần đọc và số partition chạm tới** quan trọng không kém số hàng được gửi lại cho Java.

### 1.2. Ba thành phần của đường đọc

| Thành phần | Chức năng | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Partition key** | Định vị nhóm replica chứa partition | Truy vấn có cung cấp **đầy đủ** partition key không? |
| **Clustering columns** | Tổ chức thứ tự các hàng **bên trong** một partition | Có lọc/đọc theo prefix và phạm vi phù hợp không? |
| **Regular/static columns** | Mang dữ liệu nghiệp vụ | Có đang cố lọc chúng như thể là khóa truy cập chính không? |

Trong Cassandra, một bảng vật lý thường được thiết kế để phục vụ một hoặc vài mẫu truy vấn cụ thể. Mô hình “một bảng chuẩn hóa rồi query tùy ý” dễ tạo nhu cầu `ALLOW FILTERING` trên các cột không thuộc đường khóa.

## 2. Đọc khóa chính CQL: partition key không giống clustering key

Giả sử nền tảng học tập lưu **trạng thái hiện tại của một bài học** theo người học và khóa học:

```sql
CREATE TABLE lesson_progress_by_user_course (
    tenant_id text,
    user_id text,
    course_id text,
    lesson_id text,
    state text,
    updated_at timestamp,
    attempt_count int,
    version bigint,
    PRIMARY KEY ((tenant_id, user_id, course_id), lesson_id)
) WITH CLUSTERING ORDER BY (lesson_id ASC);
```

Khóa chính có hai phần:

- `(tenant_id, user_id, course_id)` trong **hai lớp ngoặc tròn** là **composite partition key**. Toàn bộ ba giá trị được dùng để xác định partition; `tenant_id` đơn lẻ **không** là partition key hoàn chỉnh.
- `lesson_id` là **clustering column**. Các hàng `lesson_id=l01`, `l02`, `l03` của cùng một `(tenant, user, course)` nằm trong cùng partition và có thứ tự theo `lesson_id`.
- `state`, `updated_at`, `attempt_count` và `version` là các cột dữ liệu. Chúng **không mặc nhiên là điều kiện truy vấn hiệu quả** chỉ vì xuất hiện trong bảng.

Ví dụ các hàng logic:

| Partition key | Clustering key | state | updated_at |
| --- | --- | --- | --- |
| `(t1,u42,c17)` | `l01` | COMPLETED | 2026-11-27 09:00Z |
| `(t1,u42,c17)` | `l02` | IN_PROGRESS | 2026-11-28 11:00Z |
| `(t1,u42,c17)` | `l03` | COMPLETED | 2026-11-29 08:00Z |
| `(t1,u55,c17)` | `l01` | COMPLETED | 2026-11-29 10:00Z |

Ba hàng của `u42,c17` có cùng partition; hàng `u55,c17` ở partition khác. Chúng có thể ở những replica/node khác nhau tùy hash token.

### 2.1. Vì sao không chỉ đặt `PRIMARY KEY (user_id)`?

Nếu user có hàng chục nghìn bài học hoặc nhiều khóa học, gộp toàn bộ vào một partition duy nhất sẽ khiến partition quá lớn và có thể nóng. Ngược lại, `PRIMARY KEY ((tenant_id,user_id,course_id), lesson_id)` tạo partition cho **một khóa học của một user**, có thể hợp lý khi số bài học/khóa học được giới hạn.

Không có một khóa đúng cho mọi workload. Nếu API thường đọc “20 hoạt động mới nhất **trên mọi khóa học**”, partition theo `course_id` sẽ không trực tiếp đáp ứng truy vấn đó; cần một bảng truy cập khác.

### 2.2. Không nhầm partition với physical disk page

Partition key xác định đơn vị phân phối và định tuyến. Nó **không bảo đảm** toàn bộ dữ liệu luôn nằm trong một page đĩa liên tục hoặc một replica duy nhất. SSTable, memtable, compaction, tombstone và consistency level vẫn ảnh hưởng lượng công việc khi đọc. “Partition-bounded” nghĩa là **phạm vi truy cập logic rõ ràng**, không có nghĩa đọc luôn O(1) bất kể kích thước partition.

## 3. Ba truy vấn CQL đúng phạm vi partition

### 3.1. Lấy một bài học theo đủ khóa

```sql
SELECT lesson_id, state, version, updated_at
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03';
```

Truy vấn chỉ định **đầy đủ partition key** và một clustering key. Đây là mẫu point lookup phù hợp, dễ định tuyến và không cần `ALLOW FILTERING`.

### 3.2. Lấy tất cả tiến độ trong một khóa học của một người

```sql
SELECT lesson_id, state, version
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';
```

Truy vấn đọc trong **một partition đã biết**, theo thứ tự clustering mặc định. Nó vẫn có thể tốn tài nguyên nếu partition chứa số lượng hàng lớn. Vì thế chọn partition theo course chỉ tốt khi số lesson và kích thước mỗi hàng có thể quản lý.

### 3.3. Lấy đoạn clustering key trong partition

```sql
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id >= 'l010'
  AND lesson_id < 'l020';
```

Với khóa `lesson_id` là text, so sánh là **theo thứ tự giá trị chuỗi**, không tự hiểu `l10` và `l2` theo thứ tự số. Nếu cần thứ tự học, hãy dùng `lesson_order int` làm clustering column hoặc bổ sung bảng theo lesson_order. Đừng áp range chuỗi nếu ID không được thiết kế để sắp xếp.

**Nhận xét chung:** hai điều kiện quan trọng nhất là biết **partition cần đến** và dùng **clustering key đúng thiết kế** để giới hạn hàng trong partition.

## 4. Truy vấn sai phạm vi và thông điệp `ALLOW FILTERING`

Xét yêu cầu từ sản phẩm: “Hiển thị 20 người học mới nhất có `state=COMPLETED`”. Với bảng ở phần 2, truy vấn ngây thơ là:

```sql
SELECT user_id, course_id, lesson_id, state
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20;
```

`state` là cột thông thường, không có index và không có partition key trong `WHERE`. Cassandra có thể từ chối với thông điệp tương đương:

```text
Cannot execute this query as it might involve data filtering
and thus may have unpredictable performance.
If you want to execute this query despite the performance
unpredictability, use ALLOW FILTERING.
```

Cách “sửa cho chạy được”:

```sql
SELECT user_id, course_id, lesson_id, state
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20 ALLOW FILTERING;
```

Câu lệnh có thể được chấp nhận trong một số phiên bản/cấu hình, nhưng **không có đảm bảo** rằng server chỉ cần đọc 20 hàng. Nó có thể phải xem nhiều partition và nhiều hàng không phù hợp để tìm đủ kết quả.

### 4.1. Vì sao Cassandra bắt lập trình viên ghi `ALLOW FILTERING`?

Cassandra muốn ngăn một số query có chi phí **khó dự đoán** từ bên ngoài. Một điều kiện trên regular column, hoặc chỉ cung cấp **một phần** composite partition key, không đủ để định vị nhanh dữ liệu. Với `ALLOW FILTERING`, lập trình viên đang nói: “Tôi chấp nhận kiểu lọc này dù có thể tốn kém”.

Cờ này **không**:

- Tự tạo index cho `state`.
- Tự bảo đảm query dùng một partition.
- Đặt ngưỡng quét tối đa bằng `LIMIT`.
- Làm kết quả nhất quán hơn hoặc mới hơn.
- Thay đổi mô hình partitioning.
- Cho phép mọi kiểu `WHERE`/`ORDER BY` vốn không hợp lệ trong CQL.
- Bỏ qua kiểm soát quyền hoặc consistency level.

Trong dịch vụ nhiều tenant, query thiếu partition và chỉ có `state` còn có thể đụng dữ liệu thuộc nhiều tenant. Cờ `ALLOW FILTERING` **không phải cách chấp nhận được** để thay kiểm soát quyền ở tầng ứng dụng.

### 4.2. Thiếu một thành phần của partition key cũng là vấn đề

```sql
-- Composite partition key = (tenant_id, user_id, course_id).
-- Chỉ có tenant_id và user_id: chưa đủ định vị partition.
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42';
```

Lập trình viên SQL có thể nghĩ `tenant_id, user_id` là prefix của index ghép, nên Cassandra sẽ tìm được một đoạn gần nhau. Nhưng Cassandra hash **toàn bộ tuple partition key**, nên các khóa học khác nhau của `u42` không mặc nhiên nằm liền nhau hoặc trên cùng node. Kể cả khi thêm `ALLOW FILTERING` để câu query được chạy, nguy cơ phải tìm trên nhiều partition vẫn tồn tại.

Nếu API thường xuyên cần “tất cả tiến độ của user trên mọi course”, nên thiết kế **bảng riêng** có partition key theo user và có chiến lược giới hạn kích thước, thay vì cố dùng prefix của composite partition key.

## 5. `ALLOW FILTERING` ngay trong một partition: khi nào cân nhắc?

Không phải mọi lần xuất hiện của `ALLOW FILTERING` đều có cùng chi phí. Nếu đã biết **đầy đủ partition key**, query có thể chỉ cần quét các hàng bên trong partition đó rồi lọc một regular column:

```sql
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND state = 'COMPLETED'
ALLOW FILTERING;
```

Nếu một khóa học chỉ có tối đa 50 bài, số row nhỏ và schema đã được kiểm soát, một câu query dạng này **có thể chấp nhận được** sau khi đo trên dữ liệu thật. Nhưng nó vẫn phải xem các hàng của partition để xác định `state`, vì clustering key không sắp theo `state`.

Ngược lại, nếu một partition chứa 5 triệu row (ví dụ bỏ `course_id` ra khỏi partition key và không bucket), cùng điều kiện có thể trở thành điểm nghẽn.

### 5.1. Tiêu chí để chấp nhận filtering có giới hạn

Chỉ cân nhắc khi **tất cả** câu hỏi sau có câu trả lời rõ:

1. Query có full partition key, hoặc một phạm vi partition được giới hạn/điều khiển từ trước không?
2. Số row/byte lớn nhất **có thể** nằm trong phạm vi đó, không chỉ trung bình, là bao nhiêu?
3. Có thống kê nào chứng minh độ trễ p95/p99 và lượng row/tombstone được quét đáp ứng SLO?
4. Nếu dữ liệu tăng gấp 10 lần hoặc một tenant nóng, chi phí còn chấp nhận không?
5. Query có chạy trên đường request quan trọng hay chỉ job nền hiếm gặp?
6. Vì sao không tạo bảng theo access pattern để query bằng khóa?
7. Có deadline, paging, load shedding và theo dõi cảnh báo phù hợp không?

**Tránh “thấy query chạy nhanh trên dữ liệu thử nghiệm rồi cho production”**. Trong cluster thử nghiệm chỉ có 500 hàng, một scan trông có vẻ vô hại; khi tăng tới hàng trăm triệu hàng, chi phí và khả năng timeout có thể hoàn toàn khác.

## 6. `LIMIT`, paging và `COUNT(*)` không biến scan thành lookup

Ba cơ chế thường bị hiểu sai khi điều tra `ALLOW FILTERING`.

### 6.1. `LIMIT` giới hạn kết quả, không giới hạn công việc phải đọc

```sql
SELECT user_id, lesson_id
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 10 ALLOW FILTERING;
```

Giả sử chỉ một trong 10.000 hàng có `state=COMPLETED`. Để tìm đủ 10 kết quả, server **có thể phải xét rất nhiều row** trước khi trả đủ, và có thể liên hệ nhiều node. `LIMIT 10` không hứa tối đa 10 row đọc từ ổ đĩa.

### 6.2. Driver page size khác business limit

Với Cassandra Java Driver 4.x, `setPageSize(100)` yêu cầu lấy dữ liệu **theo page** để giảm bộ nhớ/lượng truyền trong mỗi lượt. Nó không định nghĩa rằng toàn bộ truy vấn chỉ có tối đa 100 row; khi ứng dụng duyệt hết `ResultSet`, driver có thể tự lấy các page tiếp theo. `LIMIT 100` là giới hạn số hàng trả về của câu query, nhưng cả hai đều **không sửa được access pattern thiếu partition key**.

Đừng đặt page size rất lớn rồi hy vọng throughput tốt hơn trong mọi tình huống: response lớn có thể làm tăng peak memory, latency và timeout.

### 6.3. `COUNT(*)` cũng có thể phải đọc nhiều dữ liệu

```sql
SELECT COUNT(*)
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';
```

Nếu partition nhỏ, câu này có thể hữu ích. Nhưng Cassandra không giữ một bộ đếm `COUNT(*)` chính xác, truy cập O(1) cho mọi predicate bất kỳ. Đếm trên phạm vi lớn thường đắt; báo cáo/dashboard hay truy vấn thường xuyên có thể cần **counter/materialized aggregate hoặc read model** với quy tắc cập nhật và đối soát rõ.

**Thêm `LIMIT` vào count không làm nó đếm toàn bộ dữ liệu miễn phí.** Nếu muốn số đã hoàn thành theo course, quyết định tính trực tiếp, lưu một projection hay dùng event log tùy mức mới và độ chính xác nghiệp vụ.

## 7. Clustering key quyết định lọc và thứ tự trong partition

Cassandra sắp hàng trong partition theo **clustering columns** khai báo trong `PRIMARY KEY`; `WITH CLUSTERING ORDER BY` quy định thứ tự mặc định.

Ví dụ cần đọc lịch sử hoạt động mới nhất của một user trong một tháng:

```sql
CREATE TABLE progress_events_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id timeuuid,
    course_id text,
    lesson_id text,
    event_type text,
    PRIMARY KEY (
        (tenant_id, user_id, event_month),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Truy vấn:

```sql
SELECT occurred_at, event_id, course_id, lesson_id, event_type
FROM progress_events_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

Với clustering theo `occurred_at DESC`, đây là 20 sự kiện đầu theo thứ tự trong **partition tháng được chỉ định**. Nếu cần 20 sự kiện mới nhất qua nhiều tháng, ứng dụng phải truy vấn thêm các partition tháng phù hợp và **hợp nhất có kiểm soát**, hoặc thiết kế một read model khác. Không có `ORDER BY occurred_at DESC` toàn cluster mặc định.

### 7.1. Range trên clustering key

```sql
SELECT occurred_at, event_type
FROM progress_events_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
  AND occurred_at >= '2026-11-01T00:00:00Z'
  AND occurred_at < '2026-11-30T00:00:00Z';
```

Truy vấn vẫn biết một partition, có range trên **clustering key**; điều kiện này rõ ràng hơn nhiều so với lọc ngày trên một regular column. Khoảng ở ví dụ dùng mốc UTC; với tháng theo múi giờ nghiệp vụ, tính chính xác đầu/cuối theo timezone rồi chuyển sang UTC ở tầng Java.

### 7.2. Quy tắc prefix của nhiều clustering columns

Với khóa `PRIMARY KEY ((tenant_id,user_id), course_id, lesson_id)`, muốn lọc/range theo `lesson_id` thông thường phải tuân quy tắc ràng buộc các clustering column đứng trước, ví dụ `course_id` đã được chỉ định. Không thể tùy ý bỏ `course_id` rồi kỳ vọng điều kiện `lesson_id` sẽ dùng một chỉ mục thứ cấp tự có.

Các trường hợp `IN`, range và `ORDER BY` có quy tắc CQL riêng theo phiên bản. Hãy đánh giá câu query cụ thể bằng kiểm thử schema thật, không coi clustering key là B-tree hỗ trợ mọi tổ hợp predicate.

## 8. Thiết kế theo access pattern thay cho `ALLOW FILTERING`

Một cách nghĩ hiệu quả là chuyển từ “tôi có những field nào?” sang “endpoint cần đọc theo khóa nào?”. Với hệ thống học tập:

| Endpoint | Access pattern | Bảng/partition gợi ý |
| --- | --- | --- |
| `GET /users/{u}/courses/{c}/progress` | Tất cả bài của một user trong một course | `lesson_progress_by_user_course`, partition `(tenant,user,course)` |
| `GET /users/{u}/recent-events?month=...` | Sự kiện mới theo người và tháng | `progress_events_by_user_month`, partition `(tenant,user,month)` |
| `GET /courses/{c}/lessons/{l}/completions?day=...` | Danh sách hoàn thành theo bài và ngày | `completions_by_lesson_day`, partition `(tenant,course,lesson,day)` |
| `GET /courses/{c}/stats` | Tổng số hoàn thành theo course | Bảng tóm tắt / projection có cập nhật và đối soát |
| `GET /admin/recent-failures` | Các lỗi theo loại/thời gian | Bảng sự kiện/bucket riêng hoặc hệ thống quan sát phù hợp |

Nếu endpoint cần nhiều access pattern, **việc lưu trùng dữ liệu theo nhiều bảng là bình thường trong Cassandra**. Đánh đổi là phải quản lý cập nhật các bản sao và khôi phục lệch dữ liệu. Không nên dựa vào `ALLOW FILTERING` để giả lập khả năng join/filter tự do như cơ sở dữ liệu quan hệ.

### 8.1. Ví dụ bảng theo bài học và ngày

```sql
CREATE TABLE completions_by_lesson_day (
    tenant_id text,
    course_id text,
    lesson_id text,
    event_day date,
    completed_at timestamp,
    event_id timeuuid,
    user_id text,
    PRIMARY KEY (
        (tenant_id, course_id, lesson_id, event_day),
        completed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    completed_at DESC,
    event_id DESC
);
```

```sql
SELECT user_id, completed_at, event_id
FROM completions_by_lesson_day
WHERE tenant_id = 't1'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
  AND event_day = '2026-11-29'
LIMIT 50;
```

API đã biết partition `(tenant,course,lesson,day)`, có thể đọc 50 sự kiện mới nhất trong ngày. Tuy nhiên, nó **không tự trả 50 người duy nhất** nếu một người có nhiều sự kiện `COMPLETED` hoặc retry; cần quyết định semantics dedup theo event ID hay user ID.

### 8.2. Time bucket không tự đảm bảo phân bố đều

Bucket theo **ngày** hoặc **tháng** giới hạn lượng dữ liệu theo thời gian, nhưng một course cực kỳ phổ biến có thể có hàng triệu sự kiện trong một ngày. Lúc đó có thể cần thêm bucket theo hash/nhóm người:

```text
partition key = (tenant_id, course_id, lesson_id, event_day, bucket_no)
bucket_no = stableHash(userId hoặc eventId) % K
```

Đổi lại, một API phải đọc **K partition** rồi hợp nhất/sắp xếp kết quả. Không nên chọn `K` tùy tiện: cần ước lượng số write/giây, kích thước mỗi row, phân bố sự kiện, TTL và số partition đọc mỗi request.

### 8.3. Một bảng không cần phục vụ mọi câu hỏi

Nếu cần dashboard chuyên sâu như “tất cả user COMPLETED trên toàn hệ thống, nhóm theo quốc gia”, Cassandra không phải công cụ aggregation ad hoc tự nhiên của cùng bảng progress. Có thể xuất dữ liệu sang nền tảng phân tích, lưu projection có khóa phù hợp hoặc dùng MongoDB aggregation ở nơi kiến trúc cho phép. Việc chọn công cụ phụ thuộc throughput, freshness, consistency và chi phí đồng bộ.

## 9. Phân biệt lọc trong một partition với scan nhiều partition

Hai truy vấn đều có `ALLOW FILTERING` nhưng rủi ro khác nhau:

| Truy vấn | Có full partition key? | Phạm vi dữ liệu phải xem | Đánh giá |
| --- | --- | --- | --- |
| `tenant=t1,user=u42,course=c17,state=COMPLETED` | Có | Những hàng trong một course của một user | Có thể chấp nhận khi partition nhỏ và đã đo |
| `tenant=t1,user=u42` trên composite key `(tenant,user,course)` | Không | Các partition của nhiều course phân tán theo token | Không nên dùng cho API nóng |
| `state=COMPLETED LIMIT 10` | Không | Nhiều partition, tiềm ẩn toàn cluster | Rủi ro đặc biệt lớn |
| `tenant=t1,course=c17,lesson=l03,day=...` trên bảng được thiết kế đúng key | Có | Một partition thời gian/bài | Truy vấn tự nhiên, không cần filtering |
| `SELECT *` trên partition chứa hàng triệu row | Có | Có thể rất nhiều row dù không filtering | Vẫn nguy hiểm nếu không giới hạn partition/paging |

**Kết luận:** quan trọng không phải có hay không có chữ `ALLOW FILTERING`, mà là **đường truy cập có phạm vi được định lượng** hay không. Dù không dùng `ALLOW FILTERING`, một partition quá lớn vẫn khiến ứng dụng gặp latency cao và tải hot partition.

## 10. `IN`, token range và khả năng “quét có chủ đích”

CQL có thể truy vấn một số partition đã biết bằng `IN` theo các điều kiện được hỗ trợ, nhưng **tập partition càng rộng, fan-out càng lớn**. Một câu query `IN` lên hàng nghìn partition key không phải phép join miễn phí.

Ví dụ khi toàn bộ partition key chỉ có một cột:

```sql
CREATE TABLE course_metadata_by_id (
    course_id text PRIMARY KEY,
    title text,
    status text
);

SELECT course_id, title
FROM course_metadata_by_id
WHERE course_id IN ('c17', 'c18', 'c19');
```

Truy vấn này định vị một **tập nhỏ khóa đã biết**, khác với `WHERE status='ACTIVE' ALLOW FILTERING` không biết khóa. Dù vậy, không nên tăng `IN` lên hàng nghìn giá trị và mong một request nhỏ luôn nhanh; có thể cần batching ở Java với concurrency hữu hạn.

### 10.1. `token(...)` phục vụ trường hợp đặc biệt, không thay index nghiệp vụ

Cassandra cho phép một số truy vấn dựa trên token range để duyệt không gian partition trong tác vụ chuyên dụng. Chẳng hạn với composite partition key `(tenant_id,user_id,course_id)`:

```sql
-- Dạng minh họa phục vụ maintenance; cần điều phối toàn token range.
SELECT tenant_id, user_id, course_id, lesson_id
FROM lesson_progress_by_user_course
WHERE token(tenant_id, user_id, course_id)
      > token('t1', 'u00', 'c00');
```

Một điều kiện token **không có nghĩa** truy vấn đã được giới hạn trong một user hay một course. Nó là một cách đi qua vùng token, có thể đụng rất nhiều partition; nếu dùng cho job export/maintenance, phải quản lý vùng token, page size, tốc độ và checkpoint. Tránh dùng để thay cho lookup nghiệp vụ trên HTTP endpoint.

### 10.2. `ALLOW FILTERING` không cấp thêm tính năng SQL tùy ý

Ngay cả khi ghi `ALLOW FILTERING`, Cassandra vẫn có các giới hạn CQL về phép join, `GROUP BY`, `ORDER BY` và tính hợp lệ của predicate. Ví dụ, không thể tùy ý `ORDER BY state DESC` nếu `state` chỉ là regular column và không được schema/engine cho phép. Nếu cần sort theo state rồi cập nhật gần nhất, hãy **mô hình hóa đường đọc** phù hợp, hoặc sử dụng hệ phân tích/search khác.

## 11. Chỉ mục thứ cấp và SAI: có ích nhưng không thay partition design

Không phải cứ cần lọc regular column là chỉ có hai lựa chọn “quét cả cluster” và “thêm bảng”. Cassandra còn có cơ chế **secondary index** và, ở các phiên bản/distribution hỗ trợ, **Storage-Attached Index (SAI)**. Nhưng index cũng có phạm vi, chi phí ghi, giới hạn truy vấn và hành vi cluster riêng.

### 11.1. Index không phải bảng SQL có mọi optimizer option

Một index trên `state` có thể giúp truy vấn `WHERE state='COMPLETED'` được phép hoặc nhanh hơn theo một số điều kiện, nhưng:

- `state` chỉ có vài giá trị, nên mỗi giá trị có thể khớp **rất nhiều partition**.
- Tỷ lệ `COMPLETED` lớn khiến số candidate cao, phải đi nhiều node và trả nhiều row.
- Index có chi phí cập nhật, tombstone và lưu trữ; cần theo dõi compaction/repair/index health theo kiểu index.
- Cassandra không mặc nhiên biến một query `ORDER BY updated_at DESC` trên regular column thành global sorted query.
- Query bảo mật multi-tenant vẫn cần điều kiện tenant đúng, **không** được bỏ qua authorization vì index có thể truy ra khóa của tenant khác.

### 11.2. SAI trên Apache Cassandra 5.x và những phiên bản tương ứng

Ở Apache Cassandra 5.0 trở lên có hỗ trợ SAI, cú pháp minh họa cho một cột:

```sql
-- Chỉ dùng nếu phiên bản/distribution đã xác nhận hỗ trợ SAI.
CREATE CUSTOM INDEX idx_lesson_progress_state_sai
ON lesson_progress_by_user_course (state)
USING 'StorageAttachedIndex';
```

Cú pháp, kiểu dữ liệu, khả năng kết hợp predicate và chi phí truy vấn cần được kiểm chứng trên **đúng phiên bản Cassandra**. Một số dịch vụ được quản lý có cơ chế index khác, và không phải cluster Cassandra cũ nào cũng có SAI.

**SAI không bảo đảm truy vấn theo state trên toàn hệ sẽ rẻ hoặc có độ trễ ổn định**. Với hàng tỷ bản ghi và `state='COMPLETED'` xuất hiện rất nhiều, số hàng khớp vẫn có thể cực lớn. Chỉ mục nên là giải pháp đã được đo cho một truy vấn cụ thể, không phải cách sửa toàn bộ mô hình dữ liệu.

### 11.3. Khi nào dùng bảng theo truy vấn thay vì index?

Hãy cân nhắc bảng riêng khi:

1. Endpoint nóng có thể xác định partition theo một khóa nghiệp vụ rõ.
2. Cần **sort/range** theo thời gian hoặc thứ tự trong partition.
3. Cần lấy **top N mới nhất** và biết phạm vi ngày/tháng.
4. Chi phí duy trì một projection thấp hơn chi phí tìm kiếm qua index rộng.
5. Phải giới hạn chặt các tenant, course hoặc user tham gia truy vấn.

Chỉ mục có thể hữu ích cho câu hỏi bổ trợ chọn lọc hoặc khi mô hình/trình tự cập nhật không thuận tiện để tạo bảng thứ hai. Quyết định dựa vào **latency p95/p99, số partition chạm tới, write amplification, dữ liệu mới và tombstone**, không chỉ việc CQL chạy được.

## 12. Java Driver 4.x: prepared statement cho partition-bounded query

Tầng Java nên thể hiện rõ các thành phần khóa bắt buộc trong API, thay vì cho controller truyền một `Map<String,Object> filters` tùy ý rồi tự ghép `ALLOW FILTERING`.

Ví dụ **Apache Cassandra Java Driver 4.x** (API `com.datastax.oss.driver.api`), giả sử `CqlSession` đã được cấu hình với keyspace `learning`, datacenter local, credentials/TLS và cluster phù hợp:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record LessonProgress(String lessonId,
                      String state,
                      Instant updatedAt) {}

List<LessonProgress> loadCourseProgress(
        CqlSession session,
        String tenantId,
        String userId,
        String courseId) {

    PreparedStatement query = session.prepare("""
        SELECT lesson_id, state, updated_at
        FROM lesson_progress_by_user_course
        WHERE tenant_id = ?
          AND user_id = ?
          AND course_id = ?
        """);

    BoundStatement statement = query.bind(
            tenantId, userId, courseId)
        .setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(50)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(true); // Chỉ SELECT thuần đọc.

    ResultSet result = session.execute(statement);
    List<LessonProgress> rows = new ArrayList<>();

    // Driver có thể lấy các page tiếp theo khi iterator tiếp tục.
    for (Row row : result) {
        rows.add(new LessonProgress(
            row.getString("lesson_id"),
            row.getString("state"),
            row.getInstant("updated_at")
        ));
    }
    return rows;
}
```

**Giải thích:**

- `PreparedStatement` tách **cấu trúc truy vấn** khỏi **giá trị đầu vào**, tránh ghép CQL và cho driver biết metadata của marker. `CqlSession` nên sống dài hạn, còn statement được tái sử dụng/cached theo thiết kế.
- Truy vấn luôn yêu cầu `tenantId, userId, courseId`: không có đường gọi thiếu full partition key.
- `setConsistencyLevel(LOCAL_QUORUM)` là lựa chọn **minh họa**, phải tương thích RF/datacenter và hợp đồng freshness/availability của dịch vụ. Không đổi CL chỉ để query “nhanh hơn” khi đang lỗi.
- `setPageSize(50)` là số hàng mục tiêu mỗi page, **không** phải hard limit và không bảo đảm truy vấn chỉ quét 50 hàng. Vòng `for` có thể tiếp tục lấy các page và tích lũy toàn bộ dữ liệu vào `List`.
- `setTimeout(2s)` là giới hạn cho request theo driver API; overall HTTP deadline vẫn phải tính thêm queue, mapping, retries và các page tiếp theo.
- `setIdempotent(true)` đúng cho SELECT thuần đọc trong ví dụ; không áp cùng cờ cho lệnh tăng counter, ghi LWT hoặc thao tác có side effect khi chưa hiểu retry semantics.
- Code mang tính minh họa: production cần phân loại timeout, giới hạn số hàng/memory, log tracing an toàn và chính sách xử lý exception. Nếu một course có số bài học được giới hạn, đọc hết có thể chấp nhận; nếu partition lớn, cần API phân trang và hạn mức.

### 12.1. Không tạo session mới cho mỗi lần `SELECT`

`CqlSession` quản lý kết nối, metadata cluster, routing và các tài nguyên I/O. Tạo session mới theo mỗi HTTP request tăng chi phí handshake, heap và số connection. Nên để container/DI quản lý vòng đời, tạo prepared statement dùng chung ở repository, đóng session khi ứng dụng tắt.

### 12.2. Nên cung cấp khóa ở method signature

```java
interface LessonProgressReader {
    List<LessonProgress> findByUserAndCourse(
        String tenantId, String userId, String courseId);

    // Đọc một lesson trên một partition cụ thể.
    LessonProgress findOne(
        String tenantId, String userId,
        String courseId, String lessonId);
}
```

Một API `findByArbitraryFilters(Map<String,Object>)` có thể khuyến khích truy vấn thiếu partition key và thêm `ALLOW FILTERING` tự động. Repository nên có **mỗi phương thức tương ứng một access pattern đã review**, không cho request tạo CQL tùy ý.

## 13. Java paging: mỗi trang có giới hạn, toàn việc phải có ngân sách

Với async API Driver 4.x, `AsyncResultSet` trả một page hiện tại và cơ chế lấy trang tiếp theo:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

List<String> readOnePageAndMaybeNext(
        com.datastax.oss.driver.api.core.CqlSession session,
        BoundStatement statement) throws Exception {

    AsyncResultSet page = session.executeAsync(
            statement.setPageSize(25))
        .toCompletableFuture()
        .get(2, TimeUnit.SECONDS);

    List<String> lessonIds = new ArrayList<>();
    for (Row row : page.currentPage()) {
        lessonIds.add(row.getString("lesson_id"));
    }

    // Ví dụ: chỉ lấy trang kế tiếp khi client còn muốn và còn deadline.
    if (page.hasMorePages()) {
        AsyncResultSet secondPage = page.fetchNextPage()
            .toCompletableFuture()
            .get(2, TimeUnit.SECONDS);
        for (Row row : secondPage.currentPage()) {
            lessonIds.add(row.getString("lesson_id"));
        }
    }
    return lessonIds;
}
```

Đây là ví dụ để thấy **page boundary**, chưa phải implementation phân trang cho production. Đặc biệt:

1. Hai lần `get(2s)` không tạo deadline tổng 2 giây; phải tính **deadline còn lại** từ khi bắt đầu request.
2. Không lấy trang tiếp theo nếu client đã hủy request hoặc không còn nhu cầu; quản lý backpressure với dữ liệu trả dần.
3. Cassandra paging state là opaque state **gắn với truy vấn/statement tương ứng** và có giới hạn tương thích khi schema/query thay đổi; không tự sửa hoặc cho client dùng state của tenant khác.
4. Paging giữa nhiều lần gọi **không bảo đảm snapshot bất biến** khi dữ liệu đồng thời được ghi/xóa. Nếu UI cần “bản chụp kết quả cố định”, phải xem lại mô hình dữ liệu/phiên bản sự kiện hoặc cơ chế báo cáo phù hợp.
5. Page size kiểm soát kích thước truyền/heap mỗi lần; nó không xóa đi chi phí của truy vấn `ALLOW FILTERING` trên nhiều partition.

### 13.1. Không dùng offset pagination kiểu SQL trên tập phân tán

Cassandra CQL không có một cơ chế `OFFSET n` hiệu quả tổng quát tương đương một bảng SQL. Driver paging state và clustering key giúp đọc tiếp từ vị trí phù hợp trong một truy vấn đã có phạm vi partition. Đừng đọc 10.000 row rồi bỏ 9.980 hàng đầu chỉ để mô phỏng “trang 500” của API; việc đó vẫn tạo I/O/mạng và khó ổn định khi dữ liệu thay đổi.

## 14. Consistency level không sửa được truy vấn có phạm vi sai

Cassandra cho phép chọn mức nhất quán như `ONE`, `LOCAL_ONE`, `QUORUM`, `LOCAL_QUORUM` khi deployment hỗ trợ. Chúng chủ yếu xác định mức replica cần tham gia/xác nhận trong thao tác, **không xác định index cho regular column**.

| Khía cạnh | Partition key / schema | Consistency level |
| --- | --- | --- |
| Định vị dữ liệu | Xác định partition/token và đường truy cập | Xác định mức phản hồi replica theo cấu hình |
| Truy vấn có cần `ALLOW FILTERING`? | Có thể phụ thuộc khóa/index/điều kiện CQL | Không chữa được chỉ bằng tăng CL |
| Độ trễ | Ít/many partitions; scan/tombstone | Số replica chờ và tình trạng mạng/replica |
| Đọc dữ liệu mới | Mô hình cập nhật/partition đọc | CL phù hợp cùng replication/repair/write CL mới có ý nghĩa |
| Lỗi | Hot partition, phạm vi scan, thiếu index | Unavailable, read/write timeout do không đáp ứng replica |

Một query `state='COMPLETED' ALLOW FILTERING` với `LOCAL_QUORUM` **không tự nhanh hơn**. Ngược lại, khi nhiều replica chậm, mức CL cao hơn có thể tăng latency hoặc bị từ chối. Không hạ `LOCAL_QUORUM` xuống `LOCAL_ONE` chỉ để vượt lỗi nếu nghiệp vụ cần khả năng đọc đủ mới.

### 14.1. Read-your-writes cần xét đường ghi và đường đọc

Một ghi trạng thái `COMPLETED` được xác nhận ở CL cụ thể, rồi request đọc từ replica khác với CL yếu hơn, có thể thấy bản cũ tùy replication lag. Thiết kế phải kết hợp **partition, consistency level, topology và thứ tự thao tác**. Một query có partition key hoàn chỉnh vẫn có thể stale nếu mức đọc chưa đáp ứng hợp đồng.

### 14.2. LWT khác truy vấn phân vùng

Lệnh `UPDATE ... IF version=?` dùng **lightweight transaction (LWT)** để thực hiện CAS trong phạm vi hỗ trợ, nhưng nó không biến `SELECT WHERE state=?` thành truy vấn theo index. Một request có điều kiện đúng khóa còn phải cân nhắc chi phí đồng thuận và timeout/unknown outcome; hai vấn đề độc lập.

## 15. TTL, tombstone và scan trong partition

Cassandra dùng SSTable/LSM-tree; dữ liệu xóa hoặc hết TTL có thể được biểu diễn bằng **tombstone** cho tới khi đủ điều kiện thu hồi an toàn qua compaction/replica synchronization.

Một partition có 100.000 event nhưng chỉ còn 100 event chưa hết TTL có thể khiến query phải xem nhiều tombstone trước khi trả đủ 20 hàng sống. Việc có **đầy đủ partition key** vẫn không loại được chi phí scan tombstone nếu partition quá lớn hoặc clustering range rộng.

### 15.1. Ví dụ lịch sử sự kiện có TTL

```sql
INSERT INTO progress_events_by_user_month (
    tenant_id, user_id, event_month,
    occurred_at, event_id, course_id, lesson_id, event_type
)
VALUES (
    't1', 'u42', '2026-11',
    '2026-11-29T08:00:00Z', now(),
    'c17', 'l03', 'LESSON_VIEWED'
)
USING TTL 604800;
```

TTL ở đây là 7 ngày. Nhưng `USING TTL` không đảm bảo SSTable được thu nhỏ đúng sau 7 ngày. Khi hết hạn, thông tin xóa/tombstone cần được xử lý theo điều kiện compaction và `gc_grace_seconds`/repair tương ứng.

Nếu workload có TTL và dữ liệu theo thời gian, thiết kế bucket và compaction strategy phù hợp giúp hạn chế khối lượng dữ liệu cũ đan xen hàng sống. Không giảm `gc_grace_seconds` tùy tiện chỉ để “xóa tombstone cho nhanh”, vì có thể gây rủi ro dữ liệu cũ từ replica chưa repair sống lại.

### 15.2. Filtering làm tombstone amplification dễ nghiêm trọng hơn

Một query `state='COMPLETED' ALLOW FILTERING` trên nhiều partition có thể phải xử lý cả các entry chưa hết hạn, entry hết TTL và tombstone. Vì vậy truy vấn chậm không nhất thiết do “thiếu RAM Java”; có thể do **read amplification ở Cassandra**.

Nên giám sát số tombstone được quét, partition size, compaction backlog và read latency, đặc biệt với các truy vấn range và partition lâu đời.

## 16. Hot partition, data skew và giới hạn dung lượng

Một khóa phân vùng tốt không chỉ giúp query được chấp nhận, mà còn phải **phân phối tải** giữa các node. Nếu mọi người học ghi vào một partition `(tenant_id='t1')`, toàn bộ tenant có thể tập trung vào một nhóm replica, gây hot partition.

Những câu hỏi cần đo:

- Mỗi partition có thể chứa bao nhiêu row và byte ở mức **cao nhất**, không chỉ trung bình?
- Một partition nhận bao nhiêu read/write mỗi giây, nhất là trong giờ cao điểm?
- Có một user/course “siêu lớn” làm các partition khác bị lệch không?
- Có TTL/tombstone, wide rows, compaction hoặc backup gây tăng chi phí không?
- Nếu cần thêm bucket, việc đọc qua nhiều bucket làm API phức tạp thêm bao nhiêu?
- Khi thay partition key, dữ liệu cũ có được migrate/rebuild an toàn không?

Không có một giới hạn partition-size “tối ưu” phổ quát cho mọi Cassandra version/hardware. Partition nên được thiết kế **đủ nhỏ và có giới hạn có thể kiểm chứng**, tránh các cụm quá lớn dẫn tới latency/repair/compaction khó kiểm soát.

### 16.1. Partition key phân bố đều không tự bảo vệ key nóng

Dù hash token phân phối hàng triệu partition khá đều, một partition có 80% traffic của ứng dụng vẫn có thể là điểm nóng. Thêm node không tự chia **một partition** thành nhiều nhóm replica độc lập. Nếu một user/course quá nóng, có thể cần bucket, cache có kiểm soát, write sharding hoặc đổi mô hình truy vấn.

## 17. Quan sát chi phí truy vấn Cassandra

Khác với MongoDB có `explain("executionStats")`, Cassandra không cung cấp một cơ chế `EXPLAIN` SQL tổng quát giống relational query planner cho mọi truy vấn CQL. Để biết thực tế xảy ra, phối hợp:

1. **CQL tracing** trong lab: `TRACING ON` trên `cqlsh` hoặc tracing ở driver cho một phần nhỏ request khi được hỗ trợ; xem coordinator, các thao tác replica và thời gian.
2. **Driver metrics:** request latency p50/p95/p99, timeout, retry, speculative executions, in-flight requests, queue/wait.
3. **Server metrics:** read latency, tombstone warnings, SSTable per read, compaction pending, dropped messages, coordinator/replica load.
4. **Công cụ vận hành:** `nodetool tablestats`, `nodetool tablehistograms` hoặc công cụ tương ứng theo phiên bản/phân phối.
5. **Dữ liệu mẫu gần production:** độ lớn tenant/course/user, phân bố key và TTL thật.

### 17.1. Tracing chỉ bật có kiểm soát

```sql
-- Trong cqlsh, thực hiện riêng ở môi trường kiểm thử có quyền.
TRACING ON;

SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';

TRACING OFF;
```

Tracing có overhead và có thể tạo dữ liệu trace nội bộ. Không bật đại trà trên workload production hoặc log toàn bộ key/userID nhạy cảm; chọn mẫu nhỏ và tuân quy định quan sát hệ thống.

### 17.2. Đọc metric theo câu hỏi đúng

| Tín hiệu | Diễn giải cần kiểm tra |
| --- | --- |
| `p95/p99` tăng chỉ với query state filtering | Có nhiều partition/candidate được quét? |
| Tombstone warnings tăng | TTL/deletion có làm scan đọc chậm? |
| One partition hot, coordinator load lệch | Partition key phân bố chưa hợp với traffic |
| Read timeouts khi CL cao | Replica nào chậm/không đủ; không tự giảm consistency |
| `ResultSet` nhiều page | Truy vấn trả nhiều row hay page size quá nhỏ? |
| `LIMIT 10` nhưng latency vẫn cao | Work scan lớn so với số result |
| SAI index mới nhưng latency không giảm | Selectivity thấp, nhiều candidate, plan/index health cần kiểm tra |
| Fetch next page tăng thời gian tổng | Deadline của toàn API khác timeout mỗi request |

Chẩn đoán “Cassandra chậm” mà chỉ nhìn số request/giây thường không đủ. Đo theo **bảng, câu query/access pattern, partition-size bucket và loại client**.

## 18. Xử lý lỗi: timeout không có nghĩa cần `ALLOW FILTERING` hoặc retry vô hạn

Một truy vấn hợp lệ theo khóa vẫn có thể timeout nếu node đang failover, đủ replica theo CL không phản hồi, partition quá nóng hoặc driver queue đầy. Thêm `ALLOW FILTERING` **không** giải quyết sự cố này và có thể khiến query nặng hơn.

| Tình huống | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| CQL từ chối query vì cần filtering | Access pattern không được schema/index hỗ trợ trực tiếp | Thiết kế lại truy vấn/bảng, không tự chèn `ALLOW FILTERING` |
| Query partition-bounded trả 0 row | Không có record trong phạm vi được đọc | Trả kết quả nghiệp vụ phù hợp |
| Read timeout | Không có kết quả trong thời hạn | Kiểm tra topology/CL/latency; retry có giới hạn nếu an toàn |
| Unavailable theo CL | Thiếu replica đủ điều kiện | Trả lỗi tạm thời hoặc degraded theo hợp đồng, không tự hạ CL |
| Driver queue/connection quá tải | Too many in-flight, backpressure | Bulkhead, deadline, giới hạn page/batch |
| Tombstone scan lớn | Nhiều entry hết hạn/xóa cần bỏ qua | Chỉnh model/TTL/compaction theo quy trình |
| LWT `[applied]=false` | Điều kiện CAS không thỏa | Conflict nghiệp vụ, không coi cluster hỏng |
| Timeout sau ghi | Ghi có thể đã được một phần hoặc toàn bộ replica nhận | Không retry ghi tăng đếm mù; đối soát theo operation ID |

### 18.1. Idempotency trên các bảng denormalized

Nếu một event `LESSON_COMPLETED` được ghi vào bảng `lesson_progress_by_user_course` và `completions_by_lesson_day`, Java có thể chết sau khi ghi bảng thứ nhất. Cassandra không tự cung cấp transaction ACID tổng quát giữa mọi partition cho workflow này.

Đối với nguồn chuẩn, dùng event/operation ID ổn định và outbox phù hợp; consumer cập nhật các projection có thể retry/dedup và sửa lệch. `BATCH` trong Cassandra có ngữ nghĩa atomicity cho mutation theo phạm vi riêng, nhưng **không** thay cho isolation tổng quát nhiều partition hoặc workflow bền vững xuyên MongoDB/Redis/Neo4j.

## 19. Bài tập thiết kế: dashboard người học và danh sách hoàn thành

Nền tảng Java có dữ liệu của nhiều tenant. Mỗi tenant có hàng trăm khóa học; mỗi khóa học có tối đa 200 bài; người học có thể tham gia hàng chục khóa; hệ thống nhận sự kiện hoàn thành từ nhiều client cùng lúc.

**Các endpoint cần phục vụ:**

1. `GET /tenants/t1/users/u42/courses/c17/progress` — liệt kê trạng thái các bài của user `u42` trong `c17`.
2. `GET /tenants/t1/users/u42/recent-events?month=2026-11` — trả 20 event mới nhất trong một tháng.
3. `GET /tenants/t1/courses/c17/lessons/l03/completions?day=2026-11-29` — trả 50 event hoàn thành mới nhất trong ngày.
4. `GET /tenants/t1/courses/c17/stats` — đếm số user đã hoàn thành từng lesson.
5. `GET /admin/completions?state=COMPLETED` — yêu cầu admin muốn tìm trên nhiều tenant/course, với quyền và thời gian thực thi hạn chế.

**Câu hỏi thực hành:**

1. Dùng `PRIMARY KEY ((tenant_id,user_id,course_id),lesson_id)`, truy vấn endpoint (1) có cần `ALLOW FILTERING` không? Vì sao?
2. Khi chỉ có `tenant_id,u42` mà không có `course_id`, Cassandra có thể định vị một partition không? Có nên thêm `ALLOW FILTERING`?
3. Thiết kế bảng sự kiện theo `(tenant,user,month)` với clustering theo thời gian; vì sao `LIMIT 20` chỉ có nghĩa trong phạm vi tháng đó?
4. Với endpoint (3), chọn `(tenant,course,lesson,day)` làm partition key và `completed_at` làm clustering key; khi một bài quá nóng cần thêm bucket nào?
5. Endpoint (4) nên chạy `SELECT COUNT(*)` trên tất cả event mỗi request hay duy trì projection/counter? Điều kiện nào khiến counter không chính xác nếu retry?
6. Đánh giá `WHERE state='COMPLETED' LIMIT 10 ALLOW FILTERING` trên hàng trăm triệu event. Vì sao limit nhỏ không đủ?
7. Nếu Cassandra 5.x có SAI trên state, điều gì còn phải đo trước khi đưa query toàn cluster vào API?
8. Viết Java Driver 4.x prepared statement buộc truyền đầy đủ partition key; dùng page size, CL và deadline phù hợp.
9. Nếu UI yêu cầu đi tới trang 100 của lịch sử, vì sao không nên mô phỏng offset bằng cách đọc rồi bỏ 9.900 row?
10. Tạo test có cả user lớn, course nóng, TTL, tombstone và một replica chậm; quan sát metric nào?
11. Nếu event `version=7` đến sau `version=8` trong projection, cần quy tắc nào để không ghi lùi trạng thái?
12. So sánh khi nào Cassandra phù hợp với endpoint theo khóa, MongoDB aggregation phù hợp thống kê, Redis phù hợp cache và Neo4j phù hợp traversal.

**Gợi ý lời giải:** endpoint (1) và (2) có full partition key; endpoint (3) có thể truy vấn trong bucket theo ngày, cần giới hạn cỡ partition. Endpoint (4) thường cần read model tổng hợp cập nhật theo event ID; phải có xử lý retry/đối soát. Endpoint admin (5) là truy vấn **ad hoc xuyên tập lớn**, cần chiến lược search/analytics/SAI đã đo hoặc job có thời hạn, không bật `ALLOW FILTERING` trên bảng chính vô điều kiện. Các bảng denormalized phải được cập nhật theo sự kiện có định danh ổn định, và mọi query production phải có ranh giới tenant/authorization rõ ràng.

### 19.1. Ví dụ truy vấn đối chứng

```sql
-- Nên: một partition đã biết.
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';

-- Nguy hiểm: thiếu partition key, có thể quét rất nhiều.
SELECT tenant_id, user_id, lesson_id
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20 ALLOW FILTERING;

-- Nên: bảng đã được thiết kế theo sự kiện ngày/bài.
SELECT user_id, completed_at
FROM completions_by_lesson_day
WHERE tenant_id = 't1'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
  AND event_day = '2026-11-29'
LIMIT 20;
```

## 20. Checklist khi triển khai query Cassandra từ Java

1. **Access pattern:** Endpoint muốn lấy **bản ghi theo khóa**, danh sách trong một partition, hay thống kê/search xuyên partition?
2. **Khóa phân vùng:** `WHERE` có đủ tất cả thành phần composite partition key không? Có đúng tenant/cơ chế phân quyền?
3. **Clustering:** Điều kiện range/sort có phù hợp prefix và thứ tự clustering? Có hiểu text ID không phải số thứ tự?
4. **Phạm vi:** Partition lớn nhất có bao nhiêu row/byte, và một key nóng nhận bao nhiêu QPS?
5. **`ALLOW FILTERING`:** Nếu dùng, phạm vi quét có được định lượng và đo trong điều kiện xấu nhất? Có phương án bỏ nó?
6. **`LIMIT` và paging:** Có phân biệt số result với số row phải quét? Driver có deadline tổng thay vì timeout lặp từng page?
7. **Index:** Có thật sự cần secondary/SAI và đã xác minh version, selectivity, write overhead, tombstone?
8. **Thiết kế bảng:** Có cần bảng theo user/course/month/day hoặc bucket theo hash để phục vụ query mà không scan?
9. **Nhất quán:** CL và cách đọc replica có đáp ứng freshness/read-your-writes khi nghiệp vụ yêu cầu?
10. **Java Driver:** `CqlSession` dài hạn, prepared statement, bind values, idempotency và query timeout đúng cách?
11. **Lỗi:** Timeout/Unavailable có được tách khỏi kết quả rỗng và `[applied]=false` không?
12. **Vận hành:** Có p95/p99, request rate, tombstones scanned, compaction, hot partition và retry metrics?
13. **Bảo mật:** Không cho user gửi CQL/`ALLOW FILTERING` tùy ý; tenant lấy từ auth context; không rò dữ liệu qua chỉ mục hoặc trace?
14. **Thử tải:** Đã test phân phối dữ liệu lệch, hàng triệu row, nhiều page và failover thực tế chưa?
15. **Phục hồi:** Với nhiều bảng denormalized, có event ID, replay, checkpoint và đối soát khi ghi một phần không?

## 21. Kết luận

**Cassandra truy vấn hiệu quả nhất khi biết rõ dữ liệu nằm trong partition nào và cách đi tới các hàng bên trong partition đó.** Partition key định tuyến; clustering key giới hạn đoạn và thứ tự đọc; regular column không tự có đường lookup. `ALLOW FILTERING` có thể làm một truy vấn được chấp nhận nhưng **không làm truy vấn được tối ưu**: nó có thể cho phép Cassandra đọc nhiều partition/hàng rồi mới lọc, với chi phí không thể suy từ `LIMIT`.

Trong Java, hãy thiết kế mỗi repository method theo **một access pattern đã kiểm chứng**, dùng prepared statement với full partition key, page size hợp lý, deadline/bulkhead và consistency level đúng hợp đồng. Khi cần truy vấn khác hướng dữ liệu, hãy cân nhắc **bảng denormalized theo truy vấn, time bucket, index/SAI được đo hoặc công cụ phân tích phù hợp**, thay vì chèn `ALLOW FILTERING` vào mọi CQL bị từ chối. Tính đúng đắn và hiệu năng phải được kiểm chứng bằng cả dữ liệu thật, độ trễ trong điều kiện xấu và khả năng phục hồi sau lỗi.

### Tài liệu tham khảo định hướng

- Apache Cassandra Documentation — Data Modeling và Partition Keys: https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/
- Apache Cassandra Documentation — CQL Reference: https://cassandra.apache.org/doc/latest/cassandra/developing/cql/
- Apache Cassandra Documentation — Secondary Indexes / SAI, kiểm tra theo phiên bản cài đặt: https://cassandra.apache.org/doc/latest/
- Apache Cassandra Java Driver 4.x Documentation: https://docs.datastax.com/en/developer/java-driver/4.17/
- Apache Cassandra Documentation — Operations và Observability: https://cassandra.apache.org/doc/latest/cassandra/managing/
