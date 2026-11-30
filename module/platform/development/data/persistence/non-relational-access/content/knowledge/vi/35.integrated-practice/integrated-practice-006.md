# Lưu dữ liệu theo mẫu truy cập phân vùng bằng Cassandra

## Mục tiêu thực hành

Trong Cassandra, thiết kế bảng bắt đầu từ câu hỏi ứng dụng cần đọc dữ liệu như thế nào. Một bảng chứa đủ mọi trường chưa chắc phục vụ được truy vấn nếu partition key và clustering key không khớp với cách đọc.

Bài thực hành tổng hợp này xây dựng kho sự kiện học tập cho ứng dụng Java. Ta lưu các sự kiện như bắt đầu bài học, cập nhật tiến độ và hoàn thành bài học, rồi đọc lịch sử mới nhất của một học viên trong một khoảng ngày. Trọng tâm là lựa chọn phân vùng, viết CQL, sử dụng driver Java và kiểm chứng thiết kế khi có tải hoặc lỗi.

Sau bài học, bạn có thể:

- Chuyển yêu cầu đọc thành partition key và clustering key cụ thể.
- Ước lượng kích thước phân vùng, nhận diện phân vùng nóng và chọn bucket phù hợp.
- Ghi bằng prepared statement, sử dụng event ID ổn định để xử lý gửi lại.
- Đọc theo phân vùng, phân trang và tổng hợp nhiều bucket có giới hạn.
- Giải thích consistency level, TTL, tombstone và giới hạn giao dịch của mô hình.

## 1. Chốt yêu cầu trước khi viết CREATE TABLE

Giả sử mỗi sự kiện có tenant, học viên, khóa học, bài học, thời điểm xảy ra, loại sự kiện và một payload nhỏ.

Các mẫu truy cập được chấp nhận:

| Mã | Yêu cầu | Giới hạn |
|---|---|---|
| Q1 | Lấy tối đa 100 sự kiện mới nhất của một học viên trong một ngày UTC | Biết tenant, learner và ngày |
| Q2 | Đọc tiếp lịch sử của học viên trong khoảng ngày | Tối đa 7 ngày cho mỗi yêu cầu; cursor có giới hạn thời gian |
| Q3 | Đọc lại một sự kiện để đối chiếu kết quả ghi | Có đủ tenant, learner, ngày, thời điểm và event ID |

Những truy vấn sau không thuộc hợp đồng của bảng chính:

- Tìm mọi sự kiện hoàn thành bài học của toàn hệ thống trong một tháng.
- Tìm mọi học viên có tiến độ lớn hơn một mức bất kỳ trong JSON.
- Xếp hạng theo tổng số sự kiện bằng cách quét tất cả phân vùng.

Nếu sản phẩm cần các truy vấn đó, ta thiết kế bảng phục vụ riêng, pipeline tổng hợp hoặc công cụ phân tích phù hợp. Không mặc định thêm `ALLOW FILTERING` để bảng hiện tại nhận mọi kiểu truy vấn.

### Hợp đồng sự kiện

Bản thực hành sử dụng các quy tắc sau:

1. `event_id` được cấp một lần tại phía phát sinh hoặc tầng tiếp nhận, giữ nguyên trong mọi lần gửi lại cùng sự kiện.
2. Các trường của một sự kiện đã chấp nhận là bất biến. Nếu cần sửa nghiệp vụ, phát sinh sự kiện hiệu chỉnh mới.
3. `occurred_at` được chuẩn hóa về mili giây và dùng UTC để xác định ngày phân vùng.
4. Một event ID chỉ có ý nghĩa nhận diện trùng lặp khi các thành phần còn lại của primary key cũng giữ nguyên.
5. Payload là JSON UTF-8 đã kiểm tra schema, tối đa 8 KiB; không dùng nó làm kho nhị phân hoặc tài liệu lớn.
6. Bảng dùng TTL mặc định 30 ngày tính từ lần ghi áp dụng. Việc ghi lại có thể thay đổi thời điểm hết hạn; đây không phải chính sách xóa chính xác sau 30 ngày kể từ lúc sự kiện xảy ra.

Quy tắc cuối cần được ghi vào hợp đồng lưu trữ. Nếu có yêu cầu lưu giữ chặt hơn theo thời điểm sự kiện, phần TTL bên dưới giải thích thiết kế bổ sung cần có.

## 2. Từ mẫu truy cập đến khóa phân vùng

Ta chọn:

```text
partition key  = (tenant_id, learner_id, event_day)
clustering key = (occurred_at, event_id)
```

Ý nghĩa:

- `tenant_id` và `learner_id` giới hạn phạm vi đọc của một học viên.
- `event_day` chia dòng thời gian thành bucket ngày, tránh một phân vùng tăng mãi theo nhiều năm học.
- `occurred_at` sắp các sự kiện theo thời điểm.
- `event_id` phân biệt những sự kiện có cùng mili giây.

Một partition key tổng hợp không có nghĩa dữ liệu của cả tenant nằm trên một node. Cassandra băm toàn bộ bộ giá trị của partition key để định tuyến tới các replica chịu trách nhiệm. Hai học viên hoặc hai ngày khác nhau có thể thuộc các vùng token khác nhau.

### Vì sao không chỉ dùng learner_id?

Nếu khóa phân vùng chỉ là học viên, mọi sự kiện của học viên đó có thể tích lũy trong cùng một phân vùng trong suốt vòng đời hệ thống. Người dùng hoạt động mạnh hoặc tác vụ lỗi gửi nhiều sự kiện có thể tạo phân vùng rất lớn và tải tập trung.

### Vì sao không chỉ dùng ngày?

Nếu chỉ dùng `event_day`, mọi sự kiện trong cùng ngày của toàn nền tảng sẽ đổ vào một phân vùng logic. Đây là lựa chọn dễ tạo điểm nóng. Thêm nhiều node không tự chia một phân vùng logic thành nhiều phân vùng mới.

### Vì sao thêm event_id vào clustering key?

Kiểu `timestamp` của Cassandra biểu diễn thời gian ở độ chính xác mili giây. Hai sự kiện có thể cùng thời điểm ở mức này. Nếu primary key chỉ đến `occurred_at`, lần ghi sau có thể cập nhật cùng hàng thay vì tạo thêm sự kiện.

UUID làm khóa phụ phân biệt hàng, không biểu diễn thứ tự thời gian phát sinh. Khi hai sự kiện cùng mili giây, thứ tự giữa chúng tuân theo comparator của Cassandra cho cột UUID. Nếu nghiệp vụ cần thứ tự nhân quả hoặc số thứ tự nghiêm ngặt, phải đưa khái niệm đó vào mô hình thay vì suy ra từ UUID ngẫu nhiên.

## 3. Tạo keyspace và bảng

Ví dụ sau giả định môi trường có ba replica trong datacenter tên `dc1`:

```cql
CREATE KEYSPACE IF NOT EXISTS learning
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};
```

Tên datacenter phải khớp topology thực tế. Một máy chạy một node không có ba replica khả dụng chỉ vì cấu hình replication factor là 3. Với môi trường một node để học, có thể dùng replication factor 1 cho đúng topology, nhưng kết quả thử không đại diện cho khả năng chịu lỗi của cụm nhiều replica.

Bảng chính:

```cql
CREATE TABLE IF NOT EXISTS learning.events_by_learner_day (
    tenant_id uuid,
    learner_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    course_id uuid,
    lesson_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, learner_id, event_day),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
) AND default_time_to_live = 2592000;
```

Hai lớp ngoặc trong `PRIMARY KEY` có ý nghĩa khác nhau. Nhóm `(tenant_id, learner_id, event_day)` tạo partition key tổng hợp; các cột bên ngoài nhóm đó là clustering columns.

TTL mặc định 2.592.000 giây tương ứng 30 ngày. TTL được áp dụng cho dữ liệu ghi theo quy tắc của bảng, không biến `event_day` thành một cơ chế tự xóa vật lý cả phân vùng đúng vào nửa đêm.

Schema cần được triển khai qua migration có kiểm soát. Không để mỗi request Java chạy DDL và chờ schema agreement trong đường xử lý nghiệp vụ.

## 4. Ghi dữ liệu bằng prepared statement

### 4.1. INSERT ở đây là upsert

```cql
INSERT INTO learning.events_by_learner_day (
    tenant_id, learner_id, event_day,
    occurred_at, event_id,
    course_id, lesson_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
```

Nếu primary key chưa tồn tại, Cassandra tạo dữ liệu cho hàng đó. Nếu primary key đã tồn tại, các giá trị được ghi vào cùng hàng theo cơ chế cập nhật của Cassandra. Một lệnh `INSERT` thông thường không báo lỗi trùng khóa như một ràng buộc duy nhất kiểu quan hệ.

Do đó:

- Gửi lại cùng primary key và cùng các giá trị không tạo thêm một sự kiện logic.
- Cùng event ID nhưng khác `event_day` hoặc `occurred_at` vẫn tạo một primary key khác.
- Gửi lại cùng primary key nhưng payload khác có thể thay đổi dữ liệu. Driver không tự biết đó là lỗi hợp đồng bất biến.

Nếu cần phát hiện payload khác cho cùng định danh, phải thiết kế kiểm tra và cơ chế điều phối tương ứng. Có thể cân nhắc LWT trong phạm vi thích hợp, nhưng không dùng `IF NOT EXISTS` trên mọi ghi chỉ vì muốn mọi thứ an toàn hơn mà chưa đo chi phí và xác định ngữ nghĩa.

### 4.2. Kết nối Java

Ví dụ dùng dòng API driver có namespace `com.datastax.oss.driver.api`. Chọn dependency và phiên bản tương thích với Cassandra của dự án; các cấu hình production như TLS, xác thực và contact points phải được cung cấp theo môi trường.

```java
import com.datastax.oss.driver.api.core.CqlSession;

import java.net.InetSocketAddress;

CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("dc1")
    .withKeyspace("learning")
    .build();
```

`CqlSession` là tài nguyên dùng lâu dài ở cấp ứng dụng, không tạo mới cho từng sự kiện. Đóng session khi ứng dụng dừng. Nên cung cấp nhiều contact point phù hợp cho bootstrap; contact point không phải danh sách cố định mọi node mà driver có thể sử dụng sau khi khám phá topology.

### 4.3. Mã ghi và đọc một phân vùng

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class LearningEventStore {
    private static final Set<String> EVENT_TYPES = Set.of(
        "STARTED", "PROGRESS", "COMPLETED"
    );

    public record LearningEvent(
        UUID tenantId,
        UUID learnerId,
        Instant occurredAt,
        UUID eventId,
        UUID courseId,
        UUID lessonId,
        String eventType,
        String payload
    ) {}

    public record Position(Instant occurredAt, UUID eventId) {}

    private final CqlSession session;
    private final PreparedStatement insert;
    private final PreparedStatement firstPage;
    private final PreparedStatement nextPage;

    public LearningEventStore(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO learning.events_by_learner_day (
                tenant_id, learner_id, event_day,
                occurred_at, event_id,
                course_id, lesson_id, event_type, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);

        this.firstPage = session.prepare("""
            SELECT occurred_at, event_id,
                   course_id, lesson_id, event_type, payload
            FROM learning.events_by_learner_day
            WHERE tenant_id = ? AND learner_id = ? AND event_day = ?
            LIMIT ?
            """);

        this.nextPage = session.prepare("""
            SELECT occurred_at, event_id,
                   course_id, lesson_id, event_type, payload
            FROM learning.events_by_learner_day
            WHERE tenant_id = ? AND learner_id = ? AND event_day = ?
              AND (occurred_at, event_id) < (?, ?)
            LIMIT ?
            """);
    }

    private static Instant normalize(Instant value) {
        return Objects.requireNonNull(value)
            .truncatedTo(ChronoUnit.MILLIS);
    }

    private static void checkLimit(int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }

    public void write(LearningEvent event) {
        Objects.requireNonNull(event.tenantId());
        Objects.requireNonNull(event.learnerId());
        Objects.requireNonNull(event.eventId());
        Objects.requireNonNull(event.courseId());
        Objects.requireNonNull(event.lessonId());
        Objects.requireNonNull(event.payload());

        if (!EVENT_TYPES.contains(event.eventType())) {
            throw new IllegalArgumentException("Unknown event type");
        }
        if (event.payload().getBytes(StandardCharsets.UTF_8).length > 8192) {
            throw new IllegalArgumentException("Payload exceeds 8 KiB");
        }

        Instant occurredAt = normalize(event.occurredAt());
        LocalDate day = occurredAt.atZone(ZoneOffset.UTC).toLocalDate();

        BoundStatement statement = insert.bind(
            event.tenantId(), event.learnerId(), day,
            occurredAt, event.eventId(),
            event.courseId(), event.lessonId(),
            event.eventType(), event.payload()
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setIdempotent(true);

        session.execute(statement);
    }

    public List<LearningEvent> readDay(
            UUID tenantId,
            UUID learnerId,
            LocalDate day,
            Position before,
            int limit) {
        checkLimit(limit);

        BoundStatement statement;
        if (before == null) {
            statement = firstPage.bind(tenantId, learnerId, day, limit);
        } else {
            statement = nextPage.bind(
                tenantId, learnerId, day,
                normalize(before.occurredAt()), before.eventId(), limit
            );
        }

        statement = statement
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(limit)
            .setIdempotent(true);

        ResultSet result = session.execute(statement);
        List<LearningEvent> events = new ArrayList<>();
        for (Row row : result) {
            events.add(new LearningEvent(
                tenantId,
                learnerId,
                row.getInstant("occurred_at"),
                row.getUuid("event_id"),
                row.getUuid("course_id"),
                row.getUuid("lesson_id"),
                row.getString("event_type"),
                row.getString("payload")
            ));
        }
        return events;
    }
}
```

Mã sử dụng text block và record nên cần phiên bản Java hỗ trợ các cú pháp này. Đây là lớp lưu trữ; tầng API còn phải kiểm tra schema JSON, quyền truy cập tenant/learner, độ trễ sự kiện chấp nhận được và phạm vi ngày đọc. Khóa phân vùng chứa tenant không tự thực thi phân quyền.

Prepared statement được tạo một lần và tái sử dụng. Không nối các giá trị từ request vào câu CQL. Khi đủ partition key, thông tin định tuyến trong prepared/bound statement còn giúp driver chọn đường đi phù hợp với chính sách định tuyến đã cấu hình.

### Ý nghĩa của setIdempotent(true)

Ở đây ta khai báo rằng việc thực hiện lại cùng thao tác ghi với cùng primary key và cùng nội dung không tạo thêm sự kiện logic. Khai báo này giúp driver đưa ra quyết định retry hoặc speculative execution theo cấu hình; nó không xác thực rằng payload là bất biến.

TTL mặc định có thể được tính lại khi ghi lại, nên idempotence về số lượng và nội dung sự kiện không đồng nghĩa thời điểm hết hạn vật lý hoàn toàn giống nhau. Hợp đồng của bài đã chấp nhận giới hạn đó. Nếu thời điểm hết hạn là một phần kết quả bắt buộc không được thay đổi, phải thiết kế lại TTL và đánh giá lại cách khai báo idempotence, retry, speculation.

Không sao chép cờ này sang thao tác counter hoặc thao tác có tác dụng phụ khác khi chưa chứng minh khả năng thực hiện lại an toàn.

## 5. Đọc có giới hạn và phân trang

### 5.1. Đọc một ngày

```cql
SELECT occurred_at, event_id, course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
LIMIT 100;
```

Với clustering order đã chọn, kết quả đi từ mới đến cũ trong phân vùng. Không có thứ tự toàn cục giữa các phân vùng khác nhau chỉ vì từng phân vùng đã có thứ tự.

Truy vấn đọc tiếp dùng vị trí cuối trang:

```cql
SELECT occurred_at, event_id, course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
  AND (occurred_at, event_id) < (?, ?)
LIMIT 100;
```

So sánh tuple dùng cả thời điểm và event ID, nên không bỏ sót các sự kiện cùng mili giây chỉ vì cursor chỉ giữ `occurred_at`. Thứ tự giảm dần của truy vấn phù hợp với điều kiện lấy các tuple nhỏ hơn vị trí cuối cùng theo comparator của Cassandra.

Không tự mô phỏng thứ tự UUID bằng cách sắp xếp chuỗi UUID trong Java. Hãy giữ nguyên thứ tự trả về và dùng lại chính các giá trị clustering key làm cursor.

### 5.2. LIMIT và page size không cùng một khái niệm

`LIMIT` giới hạn số hàng của kết quả truy vấn. Page size của driver chủ yếu điều khiển việc chia kết quả thành các lần lấy dữ liệu; không nên xem nó là một giới hạn nghiệp vụ tuyệt đối cho toàn bộ truy vấn.

Trong ví dụ, `LIMIT` được chặn ở mức 100 và page size đặt cùng mức để việc đọc bộ nhớ có giới hạn rõ ràng. Với truy vấn không có `LIMIT`, lặp qua `ResultSet` có thể tiếp tục lấy các trang tiếp theo. Không gọi `.all()` trên một truy vấn có thể trả khối lượng dữ liệu lớn.

Nếu dùng paging state của driver thay vì cursor theo clustering key, chỉ tái sử dụng với đúng truy vấn và các tham số phù hợp. Paging state không phải một offset độc lập có thể áp vào truy vấn bất kỳ.

### 5.3. Đọc qua nhiều ngày

Vì bucket được tính từ `occurred_at` theo UTC, mọi sự kiện của ngày mới hơn đều có thời điểm muộn hơn sự kiện của ngày cũ hơn. Ta có thể đọc các bucket từ ngày mới tới ngày cũ:

```text
remaining = số phần tử còn thiếu của trang
currentDay = ngày trong cursor hoặc ngày kết thúc yêu cầu
position = vị trí trong ngày từ cursor, nếu có

Trong khi remaining > 0 và currentDay còn trong khoảng cho phép:
    đọc currentDay với LIMIT remaining và position
    thêm kết quả theo thứ tự Cassandra trả về
    nếu đã đủ trang:
        lưu currentDay và clustering key cuối cùng vào cursor
        dừng
    nếu ngày đã đọc hết:
        currentDay = currentDay - 1 ngày
        position = không có
```

Nếu một truy vấn trả đúng số phần tử còn thiếu, có thể chưa biết bucket đã hết hay chưa. Trang sau tiếp tục từ vị trí cuối; nếu không còn hàng thì chuyển sang ngày cũ hơn.

Cursor API nên chứa phiên bản cursor, tenant/learner tương ứng, khoảng ngày, ngày đang đọc và tuple cuối. Mã hóa rồi ký hoặc bảo vệ tính toàn vẹn; không tin tưởng cursor do client tự sửa. Chặn khoảng truy vấn quá rộng và số bucket tối đa để tránh một request tạo hàng nghìn truy vấn.

Với truy vấn này, đọc tuần tự từng ngày thường đủ đơn giản. Nếu cần fan-out song song, phải có giới hạn số request đang chạy và cách hợp nhất kết quả. Không dùng `IN` với danh sách phân vùng khổng lồ để che việc fan-out.

### 5.4. Cursor không tạo snapshot xuyên nhiều request

Trong lúc người dùng phân trang, sự kiện đến trễ có thể được ghi vào vị trí trước hoặc sau cursor, và dữ liệu TTL có thể hết hạn. Vì vậy API này cung cấp lịch sử theo cursor, không cam kết một snapshot bất biến của toàn bộ khoảng ngày.

Đặt một mốc `occurred_at` tối đa ở trang đầu chỉ giới hạn thời điểm sự kiện; nó không ngăn một sự kiện có thời điểm cũ được ghi đến sau. Nếu cần xuất báo cáo nhất quán theo một snapshot, phải thiết kế quy trình snapshot/export hoặc nguồn phân tích phù hợp.

## 6. Ước lượng phân vùng trước khi tăng tải

Một ước lượng ban đầu:

```text
số hàng/phân vùng ≈ tốc độ sự kiện của một học viên × số giây trong bucket
kích thước thô ≈ số hàng × kích thước trung bình một hàng
```

Giả sử kích thước thô trung bình là 1.000 byte/hàng:

| Tốc độ của một học viên | Bucket một ngày | Dữ liệu thô xấp xỉ |
|---|---:|---:|
| 0,2 sự kiện/giây | 17.280 hàng | 17,28 MB |
| 20 sự kiện/giây | 1.728.000 hàng | 1,728 GB |

Đây là số thập phân ước lượng, chưa tính đầy đủ metadata, index, compression, replication, compaction và dung lượng dự phòng. Replication factor 3 làm tổng dữ liệu bản sao tăng tương ứng về bậc độ lớn, nhưng không có nghĩa mỗi phân vùng logic được chia thành ba phân vùng nhỏ hơn.

Không lấy mức trung bình toàn hệ thống để kết luận an toàn. Cần đo phân vị cao của tốc độ theo từng partition key, payload lớn, học viên có hoạt động bất thường và các đợt backfill.

### Khi nào đổi bucket?

Nếu một ngày quá lớn, có thể dùng bucket giờ:

```text
partition key = (tenant_id, learner_id, event_hour)
```

Ở mức 20 sự kiện/giây, một giờ có khoảng 72.000 hàng, tương ứng khoảng 72 MB dữ liệu thô theo giả định trên. Đổi lại, đọc một ngày có thể phải chạm 24 bucket.

Chọn bucket là cân bằng giữa:

- Dữ liệu và tải của một phân vùng.
- Số phân vùng cần đọc cho mỗi yêu cầu.
- Số request đang chạy, độ trễ và chi phí hợp nhất.
- Dữ liệu đến trễ và thời gian lưu giữ.

Không có một kích thước phân vùng cố định phù hợp mọi hệ thống. Chọn giới hạn vận hành dựa trên phiên bản Cassandra, phần cứng, mẫu đọc/ghi và kết quả đo.

### Khi nào thêm shard?

Nếu cùng một học viên trong cùng bucket vẫn tạo tải quá lớn, có thể thêm `shard_id` vào partition key. Shard được tính bằng hàm băm ổn định của event ID với số shard đã xác định.

Lựa chọn này phân tán ghi nhưng buộc truy vấn đọc một bucket phải đọc nhiều shard rồi hợp nhất theo clustering key. Cần lưu/biết phiên bản quy tắc shard; đổi từ 4 lên 8 shard mà không có chiến lược tương thích có thể làm reader bỏ sót dữ liệu cũ.

Không thêm shard theo thói quen nếu bucket hiện tại đã đáp ứng yêu cầu. Mỗi chiều phân mảnh mới tạo thêm chi phí đọc và vận hành.

## 7. Consistency level và độ bền

Trong ví dụ một datacenter có replication factor 3, `LOCAL_QUORUM` cần đủ số phản hồi theo quorum của datacenter cục bộ: hai replica.

Cặp đọc/ghi quorum có giao nhau trên cùng tập replica và là cơ sở để tăng khả năng thấy ghi đã được xác nhận trong mô hình nhất quán của Cassandra. Tuy vậy, không nên từ đó kết luận mọi thao tác đọc/ghi thông thường có tính chất serializable hoặc mọi cập nhật có điều kiện đều được bảo vệ.

| Lựa chọn | Tác động chính | Điều phải cân nhắc |
|---|---|---|
| `LOCAL_ONE` | Cần phản hồi ít replica hơn | Có thể đọc dữ liệu chưa cập nhật; bảo đảm của cặp đọc/ghi khác quorum |
| `LOCAL_QUORUM` | Cần quorum trong datacenter cục bộ | Khi không đủ replica, có thể không đáp ứng thao tác |
| LWT với consistency phù hợp | Điều phối điều kiện như `IF NOT EXISTS` trong phạm vi hỗ trợ | Chi phí và contention cao hơn; không phải giao dịch SQL xuyên hệ thống |

Consistency level là số lượng/phạm vi xác nhận cần chờ, không phải nút thay thế mọi thiết lập độ bền. Dữ liệu đi qua commit log, memtable và SSTable theo cơ chế Cassandra; thời điểm fsync, loại lưu trữ, replication và loại sự cố ảnh hưởng khả năng phục hồi.

Không tự hạ từ quorum xuống one khi có lỗi nếu hợp đồng API yêu cầu quorum. Việc hạ mức xác nhận là thay đổi ngữ nghĩa và phải được thiết kế, quan sát và công bố.

### Timestamp ghi không phải occurred_at

`occurred_at` là một cột nghiệp vụ. Timestamp dùng để phân xử cập nhật trong Cassandra là khái niệm khác. Không tùy tiện lấy thời gian sự kiện làm write timestamp rồi kỳ vọng giải quyết mọi thứ tự cập nhật.

Đồng bộ đồng hồ và cách cấp timestamp vẫn quan trọng khi có nhiều writer. Với sự kiện bất biến, giải pháp chính là giữ primary key và nội dung ổn định; không dựa vào last-write-wins để phát hiện xung đột nghiệp vụ.

## 8. Timeout, gửi lại và LWT

Một lần `execute()` bị timeout có thể đã ghi dữ liệu trên một số hoặc đủ replica nhưng phản hồi không đến Java. Timeout không chứng minh chưa có gì được ghi.

Quy trình xử lý hợp lý:

1. Giữ nguyên event ID, thời điểm đã chuẩn hóa và mọi thành phần primary key.
2. Phân loại lỗi: timeout hoặc mất kết nối khác lỗi schema, quyền hoặc giá trị không hợp lệ.
3. Nếu hợp đồng cho phép gửi lại, dùng lại cùng nội dung và giới hạn số lần/thời gian retry.
4. Có thể đọc lại bằng đầy đủ primary key với consistency phù hợp để đối chiếu dữ liệu đang có.
5. Nếu vẫn không xác định, giữ trạng thái yêu cầu chưa xác định hoặc chuyển sang xử lý đối soát; không cấp event ID mới để thử cho chắc.

Đọc đối chiếu:

```cql
SELECT course_id, lesson_id, event_type, payload
FROM learning.events_by_learner_day
WHERE tenant_id = ?
  AND learner_id = ?
  AND event_day = ?
  AND occurred_at = ?
  AND event_id = ?;
```

Hàng không tồn tại sau một lần đọc không tái dựng được toàn bộ lịch sử: có thể liên quan đến mức nhất quán, dữ liệu đã hết hạn hoặc các sự cố cần phân tích. Bản ghi hiện có cũng phải được đối chiếu nội dung, không chỉ kiểm tra rằng khóa tồn tại.

### Khi cân nhắc IF NOT EXISTS

Nếu yêu cầu là chỉ một writer được tạo bản ghi cho primary key này, có thể dùng:

```cql
INSERT INTO learning.events_by_learner_day (
    tenant_id, learner_id, event_day,
    occurred_at, event_id,
    course_id, lesson_id, event_type, payload
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
```

Đây là LWT và cần được đánh giá consistency, serial consistency, độ trễ và tải tranh chấp. Khi điều kiện không áp dụng, ứng dụng phải kiểm tra kết quả `[applied]` và xử lý dữ liệu hiện có theo hợp đồng.

Điều kiện chỉ bảo vệ primary key được dùng. Nó không tạo tính duy nhất toàn cục cho `event_id` nếu cùng ID xuất hiện ở ngày hoặc học viên khác. Nó cũng không biến hai bảng denormalized thành một giao dịch có isolation xuyên mọi phân vùng.

## 9. Batch và bất đồng bộ

Không coi batch là cách mặc định để tăng tốc việc gửi hàng nghìn sự kiện tới nhiều phân vùng.

- Batch cùng phân vùng có thể phù hợp khi các thay đổi có quan hệ và cần ngữ nghĩa được thiết kế trong phạm vi đó.
- Logged batch nhiều phân vùng có cơ chế batch log phục vụ việc hoàn tất các mutation, nhưng không cung cấp isolation toàn cục như một giao dịch quan hệ. Reader vẫn có thể quan sát trạng thái chuyển tiếp giữa các phân vùng.
- Unlogged batch không tự cung cấp tính nguyên tử xuyên phân vùng và vẫn có thể tạo tải tập trung không cần thiết nếu gom nhiều partition.

Với luồng ghi sự kiện độc lập, thường bắt đầu bằng prepared statement bất đồng bộ với số request đang chạy được chặn. Chọn giới hạn dựa trên độ trễ, throughput, bộ nhớ và năng lực cụm.

```text
nguồn sự kiện
    -> kiểm tra hợp đồng và chuẩn hóa primary key
    -> hàng đợi có giới hạn
    -> một số hữu hạn executeAsync đang chạy
    -> xác nhận / retry có giới hạn / đối soát
```

Không dùng `CompletableFuture.allOf` với toàn bộ một tệp hàng triệu sự kiện cùng lúc. Cần backpressure để nguồn gửi chậm lại hoặc lưu đệm có giới hạn khi Cassandra không theo kịp. Giới hạn concurrency không thay thế giới hạn tốc độ nếu workload có thể tạo burst lớn.

## 10. TTL, tombstone và compaction

### 10.1. TTL của bài có ý nghĩa gì?

Với TTL mặc định, một lần ghi mới áp dụng có thể làm thời hạn của dữ liệu được ghi lại thay đổi. Vì vậy hợp đồng hiện tại là giữ khoảng 30 ngày sau lần ghi cuối của sự kiện, không phải đúng 30 ngày từ `occurred_at`.

Nếu cần giữ theo deadline cố định, có thể lưu thêm `expires_at` bất biến và tính TTL còn lại khi ghi:

```text
expiresAt = occurredAt + thời hạn lưu giữ
remainingTtl = expiresAt - thời điểm hiện tại
nếu remainingTtl <= 0: từ chối ghi lại sự kiện đã hết hạn
nếu còn hạn: ghi với USING TTL bằng số giây còn lại hợp lệ
```

Tuy nhiên, TTL tương đối được áp dụng khi Cassandra xử lý ghi; độ trễ mạng, retry và đồng hồ gây sai số. Một retry tự động dùng lại TTL đã bind có thể kéo dài thời hạn so với deadline mong muốn. Cần kiểm soát cách retry, làm mới TTL phù hợp, kiểm tra deadline ở reader nếu cần và công bố độ chính xác thực tế. Không truyền TTL bằng 0 cho sự kiện đã hết hạn vì ý nghĩa của nó không phải xóa ngay.

Nếu yêu cầu pháp lý hoặc nghiệp vụ đòi hỏi xóa vật lý đúng hạn trên cả replica, backup và snapshot, TTL của một bảng không đủ để chứng minh yêu cầu đó.

### 10.2. Hết TTL không đồng nghĩa byte biến mất ngay

Dữ liệu hết TTL không còn được trả như dữ liệu sống, nhưng dấu vết xóa và dữ liệu trên đĩa cần được xử lý theo compaction và các quy tắc an toàn của hệ thống. Xóa nhiều hoặc TTL lớn theo lô có thể tạo nhiều tombstone ảnh hưởng đọc.

Điều cần theo dõi gồm:

- Số tombstone được quét so với số hàng sống trả về.
- Compaction backlog và dung lượng đĩa dự phòng.
- Các SSTable và phân vùng gây độ trễ cao.
- Sức khỏe replica, lịch repair và thời gian node có thể vắng mặt.

Không giảm `gc_grace_seconds` tùy tiện để dọn tombstone nhanh. Thời gian giữ dấu xóa có liên hệ với việc các replica nhận được xóa và chiến lược repair; cấu hình sai có thể gây dữ liệu xuất hiện lại trong những tình huống hệ thống không đồng bộ.

### 10.3. Compaction theo thời gian

Workload gần dạng append-only, TTL tương đối đồng nhất và dữ liệu theo thời gian có thể là ứng viên cho chiến lược compaction theo cửa sổ thời gian. Tuy nhiên cần đánh giá phiên bản Cassandra, đặc tính dữ liệu đến trễ, backfill và cập nhật.

`event_day` và cửa sổ compaction là hai cơ chế khác nhau. Đưa một sự kiện có `occurred_at` cũ vào partition cũ không tự bảo đảm mutation mới sẽ được tổ chức như thể nó đã được ghi từ nhiều ngày trước. Dữ liệu đến trễ và việc ghi lại có thể làm thay đổi hiệu quả hết hạn SSTable.

Không sao chép một cấu hình compaction chỉ vì bảng có cột ngày. Thử với phân bố tuổi dữ liệu và tải thực tế.

## 11. Khi có thêm mẫu truy cập

Giả sử sản phẩm cần lịch sử theo khóa học:

```text
Q4: các sự kiện mới nhất của một course trong một ngày
```

Một bảng riêng có thể dùng:

```text
partition key  = (tenant_id, course_id, event_day, shard_id)
clustering key = (occurred_at, event_id)
```

Số shard cần dựa trên lưu lượng của course, không mặc định sao chép cách chia của bảng học viên. Course rất đông học viên có thể nóng hơn một learner nhiều lần.

Ghi cùng sự kiện vào hai bảng tạo bài toán duy trì các bản biểu diễn:

- Một bảng có thể đã nhận ghi trong khi bảng kia chưa nhận.
- Retry phải giữ event ID và nội dung ổn định ở cả hai nơi.
- Cần nguồn sự kiện hoặc cơ chế đối soát để phát hiện và sửa thiếu dữ liệu.
- Nếu dùng batch, phải hiểu đúng ngữ nghĩa và chi phí, không suy ra isolation toàn cục.

Cassandra phù hợp khi ứng dụng có mẫu truy cập biết trước và có thể denormalize. Với truy vấn tùy ý trên nội dung tài liệu, MongoDB có thể phù hợp hơn; với cache theo khóa và TTL ngắn có thể cân nhắc Redis; với đường đi quan hệ có thể cân nhắc Neo4j. Việc chọn kho NoSQL phụ thuộc mô hình đọc/ghi và bảo đảm cần có, không chỉ loại dữ liệu được biểu diễn trong JSON.

## 12. Kịch bản kiểm chứng

### 12.1. Kiểm tra tính đúng của mô hình

| Kịch bản | Kết quả cần chứng minh |
|---|---|
| Hai sự kiện cùng mili giây, event ID khác | Có đủ hai hàng và phân trang không bỏ sót |
| Gửi lại cùng primary key và cùng payload | Không tạo thêm hàng logic |
| Cùng event ID nhưng đổi ngày hoặc thời điểm | Tạo primary key khác; tầng tiếp nhận phải phát hiện vi phạm hợp đồng nếu không được phép |
| Sự kiện sát nửa đêm UTC | Bucket tính từ thời điểm chuẩn hóa, không phụ thuộc timezone máy |
| Đọc tiếp sau một hàng cuối trang | Không lặp lại hàng cuối và vẫn đọc đủ các hàng còn lại |
| Chuyển từ ngày mới sang ngày cũ | Giữ thứ tự thời gian và không bỏ qua bucket |
| Payload lớn hơn 8 KiB | Bị từ chối trước khi ghi |
| Cursor bị sửa hoặc khác tenant | Bị từ chối ở tầng API |
| TTL hết trong lúc phân trang | API xử lý dữ liệu biến mất theo hợp đồng, không hứa snapshot |

### 12.2. Kiểm tra hiệu năng

Sinh dữ liệu theo nhiều mức hoạt động của học viên, gồm nhóm nhỏ có lưu lượng rất cao. Đo:

- Throughput ghi và độ trễ p50/p95/p99.
- Độ trễ đọc bucket ít dữ liệu, nhiều dữ liệu và bucket có nhiều dữ liệu hết hạn.
- Kích thước phân vùng thực tế, hàng trên phân vùng và các khóa nóng.
- Số request Cassandra cần cho một trang lịch sử.
- Tác động của bucket ngày so với bucket giờ và phương án shard nếu có.
- Bộ nhớ ứng dụng và concurrency khi tăng tải hoặc tăng độ trễ.

Không so throughput khi các phương án sử dụng consistency level, payload hoặc dữ liệu khác nhau mà không nêu rõ. Kết quả benchmark phải đi cùng topology, replication factor, cấu hình driver và trạng thái compaction.

### 12.3. Kiểm tra lỗi

Trên môi trường thử nghiệm phù hợp:

1. Làm chậm hoặc ngắt một replica, quan sát độ trễ và khả năng đáp ứng `LOCAL_QUORUM`.
2. Làm mất quorum trong datacenter và kiểm tra ứng dụng không tự âm thầm hạ consistency.
3. Tạo tình huống ghi đã được gửi nhưng phản hồi thất lạc; đối chiếu bằng đầy đủ primary key và thử lại cùng sự kiện.
4. Cho nguồn gửi nhanh hơn tốc độ xử lý, xác minh backpressure và giới hạn bộ nhớ.
5. Để dữ liệu hết TTL, tiếp tục đọc và quan sát tombstone/compaction trong khoảng thời gian đủ dài.
6. Thử dữ liệu đến trễ hoặc backfill thay vì chỉ ghi dữ liệu mới theo thời gian thuận.

Một cụm một node không kiểm chứng được hành vi quorum và mất replica giống cụm ba node. Kết luận phải khớp phạm vi môi trường đã thử.

## 13. Kết quả cần bàn giao

Bản thực hành hoàn chỉnh cần có:

1. Danh sách mẫu truy cập cùng các truy vấn bị loại khỏi phạm vi bảng.
2. DDL với giải thích partition key, clustering key, TTL và topology giả định.
3. Mã Java dùng session lâu dài, prepared statement và giới hạn kích thước/phân trang.
4. Quy tắc event ID, timestamp chuẩn hóa, retry và xử lý kết quả không xác định.
5. Ước lượng phân vùng và bằng chứng đo trên dữ liệu phân bố lệch.
6. Chính sách consistency, retention, repair/compaction và quan sát vận hành.
7. Mô tả cách thêm bảng phục vụ mẫu truy cập mới và khắc phục ghi thiếu giữa các bảng.

Điểm cốt lõi của lời giải là giải thích được mỗi lần đọc chạm những phân vùng nào, các phân vùng đó tăng ra sao và ứng dụng còn bảo đảm điều gì khi có ghi đồng thời hoặc lỗi. Khi trả lời được những câu hỏi đó, việc dùng Cassandra trong ứng dụng Java mới đi từ một câu lệnh CQL chạy được thành một thiết kế lưu trữ có thể vận hành.