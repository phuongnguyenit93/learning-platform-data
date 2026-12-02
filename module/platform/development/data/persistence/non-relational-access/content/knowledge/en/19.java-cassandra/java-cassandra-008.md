# Spring Data Cassandra với ánh xạ bảng, khóa ghép và repository

Một API Java cần lấy lịch sử sự kiện của khóa học theo **tổ chức** và **ngày**, sắp xếp sự kiện mới nhất trước. Nếu dùng MongoDB, bạn có thể bắt đầu bằng một document và bộ lọc; nếu dùng Redis, thường bắt đầu từ tên key. Với **Apache Cassandra**, câu hỏi đầu tiên phải là: **request sẽ truy vấn theo partition key nào và các row sẽ được sắp trong partition ra sao?**

Spring Data Cassandra giúp ánh xạ class Java thành bảng CQL, tạo repository và chuẩn hóa một phần thao tác đọc/ghi. Tuy nhiên, annotation không tự sửa một bảng thiết kế sai: một phương thức repository được khai báo hợp lệ trong Java vẫn có thể tạo câu CQL không được Cassandra chấp nhận hoặc làm phát sinh thao tác quét quá rộng.

Bài thuộc chương **Java và Cassandra** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong chương trình học cách ứng dụng Java truy cập NoSQL document, key-value, wide-column và graph bằng MongoDB, Redis, Cassandra, Neo4j, trọng tâm ở đây là **Spring Data Cassandra, ánh xạ bảng, khóa đơn/khóa ghép và repository**. Nội dung cũng liên hệ đến chỉ mục, nhất quán, giao dịch, mở rộng, TTL và xử lý lỗi khi xây dựng một tầng persistence có thể vận hành.

Sau bài học, bạn có thể:

- Ánh xạ bảng CQL với **@Table**, cột thường với **@Column** và khóa đơn với **@PrimaryKey**.
- Mô hình khóa ghép bằng **@PrimaryKeyClass**, **@PrimaryKeyColumn** và **@PrimaryKey**, phân biệt partition key với clustering columns.
- Xây dựng **CassandraRepository**, phương thức truy vấn suy diễn từ tên property và **@Query** theo access pattern hợp lệ.
- Hiểu khác biệt giữa repository **save**, **insert**, cập nhật có điều kiện và transaction kiểu SQL.
- Phân trang bằng **Slice/CassandraPageRequest** và paging state thay vì coi Cassandra là cơ sở dữ liệu hỗ trợ offset tùy ý.
- Chọn lúc nào cần **CassandraTemplate/CassandraOperations** hoặc **CqlSession + PreparedStatement** thay vì cố nhồi mọi truy vấn vào repository.
- Kiểm tra mapping, consistency, idempotency, TTL, tombstone, schema migration và bảo vệ tenant bằng integration test.

## 1. Tư duy đúng: bảng Cassandra được thiết kế từ truy vấn

Trong Cassandra, **PRIMARY KEY** không chỉ là ràng buộc định danh. Nó còn xác định:

- **Partition key:** dữ liệu được gom/phân phối theo nhóm nào; truy vấn thường phải cung cấp đầy đủ các thành phần cần thiết của partition key.
- **Clustering columns:** thứ tự sắp xếp và định danh các row bên trong partition; hỗ trợ các truy vấn theo dải trong giới hạn thiết kế CQL.
- **Row identity:** một row được xác định bởi toàn bộ partition key và clustering key.

Ví dụ một bảng sự kiện:

~~~text
Tổ chức A, ngày 2026-11-29
    10:05  event e-103   COURSE_PUBLISHED
    10:02  event e-102   LESSON_ADDED
    09:57  event e-101   COURSE_CREATED

Tổ chức B, ngày 2026-11-29
    10:00  event e-201   COURSE_CREATED
~~~

API chính cần trả danh sách “sự kiện của **org A trong ngày 2026-11-29**, mới nhất trước”. Một thiết kế phù hợp là dùng **(org_id, day_bucket)** làm partition key ghép, rồi dùng **(occurred_at, event_id)** làm clustering columns.

~~~mermaid
flowchart TB
    A["Request: orgId + ngày + pageSize"] --> B["Partition key: (org_id, day_bucket)"]
    B --> C["Partition org A / 2026-11-29"]
    C --> D["Clustering: occurred_at DESC, event_id ASC"]
    D --> E["Row sự kiện 1"]
    D --> F["Row sự kiện 2"]
    D --> G["Row sự kiện 3"]
    H["Sự kiện ngày khác hoặc org khác"] -.->|"Partition khác"| B
~~~

### 1.1. Vì sao có day_bucket?

Nếu chỉ dùng **org_id** làm partition key, một tổ chức hoạt động lâu năm có thể tạo partition khổng lồ. Việc chia theo **ngày UTC** giúp giới hạn kích thước và phân phối dữ liệu tốt hơn, nhưng cần hiểu:

- Một tổ chức có lưu lượng cực lớn vẫn có thể tạo partition theo ngày quá lớn; lúc đó cân nhắc bucket theo giờ hoặc một cơ chế shard có kiểm soát.
- Truy vấn qua 30 ngày không còn là một SELECT duy nhất; ứng dụng có thể phải đọc nhiều partition, giới hạn số ngày và hợp nhất kết quả.
- Bucket phải được tính **nhất quán** từ timestamp; hai service dùng múi giờ khác nhau có thể ghi cùng sự kiện vào hai partition khác nhau.
- Một API “mọi sự kiện của khóa học” có thể cần **bảng truy vấn riêng theo course_id**, không bắt Cassandra lọc tùy ý qua các partition của tổ chức.

Trong Cassandra, việc tạo các bảng theo nhiều access pattern là cách **chủ động phi chuẩn hóa**. Spring Data repository không có trách nhiệm che giấu chi phí của một access pattern không được mô hình hóa.

## 2. Schema CQL mẫu: keyspace và bảng sự kiện

Để bài học tự chứa, giả sử ta tạo keyspace **academy**. Cấu hình đơn node dưới đây **chỉ phục vụ học tập**:

~~~sql
CREATE KEYSPACE IF NOT EXISTS academy
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
~~~

Với môi trường production, cần chọn chiến lược replication phù hợp, ví dụ **NetworkTopologyStrategy** theo datacenter và replication factor đáp ứng mục tiêu chịu lỗi. Không sao chép RF=1 từ môi trường học vào cluster thực.

Bảng sự kiện:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_event_by_org_day (
    org_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    course_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (org_id, day_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id ASC
);
~~~

Các thành phần khóa:

| Cột CQL | Vai trò | Kiểu Java ví dụ | Ghi chú |
| --- | --- | --- | --- |
| **org_id** | Partition key phần 1 | UUID | Tenant ID đã được kiểm tra quyền |
| **day_bucket** | Partition key phần 2 | LocalDate | Ngày UTC, là bucket chứ không phải timestamp toàn phần |
| **occurred_at** | Clustering column phần 1 | Instant | Thứ tự thời gian **DESC** trong partition |
| **event_id** | Clustering column phần 2 | UUID | Tie-breaker và định danh một event |
| **course_id** | Cột thường | UUID | Không tự trở thành khóa truy vấn tùy ý |
| **event_type** | Cột thường | String | Loại event |
| **payload** | Cột thường | String | Ví dụ text; production cần giới hạn kích thước và schema |

**Khóa ghép có hai tầng:** **(org_id, day_bucket)** là partition key gồm hai thành phần; **occurred_at, event_id** là clustering columns. Từ “khóa ghép” không có nghĩa mọi cột đều cùng một vai trò.

**Cần chọn tie-breaker:** hai event có thể có cùng **occurred_at**. Nếu thiếu **event_id**, một mutation ghi lại cùng khóa thời gian có thể ghi đè row trước theo semantics upsert; đồng thời pagination khó có thứ tự ổn định khi timestamp bằng nhau.

### 2.1. Thao tác CQL được tối ưu cho bảng này

~~~sql
-- Lấy các sự kiện mới nhất trong một partition:
SELECT occurred_at, event_id, course_id, event_type
FROM academy.course_event_by_org_day
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-29'
LIMIT 50;
~~~

~~~sql
-- Lấy một khoảng thời gian trong cùng partition:
SELECT *
FROM academy.course_event_by_org_day
WHERE org_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-29'
  AND occurred_at >= '2026-11-29T09:00:00Z';
~~~

Đây là các câu hỏi bám sát khóa phân vùng và clustering. Chúng khác với việc cố viết **WHERE event_type = 'COURSE_CREATED'** trên toàn bảng mà không có thiết kế index/table phù hợp.

## 3. Các annotation ánh xạ trong Spring Data Cassandra

Các annotation thường dùng nằm trong namespace **org.springframework.data.cassandra.core.mapping**, trừ khi có ghi chú khác:

| Annotation | Đặt tại | Ý nghĩa |
| --- | --- | --- |
| **@Table("...")** | Class entity | Gắn class với bảng CQL |
| **@Column("...")** | Property/field | Chỉ rõ tên cột, nhất là khi Java camelCase và CQL snake_case |
| **@PrimaryKey("...")** | Property ID đơn hoặc property chứa key object | Định danh khóa entity |
| **@PrimaryKeyClass** | Class định danh ghép | Đánh dấu class được dùng làm composite key |
| **@PrimaryKeyColumn** | Các field của primary key | Chỉ rõ tên CQL, **ordinal**, **PrimaryKeyType** và có thể **ordering** |
| **@CassandraType** | Property cần điều khiển kiểu CQL | Khi mapping mặc định không đúng kiểu mục tiêu |
| **@UserDefinedType** | Class value được ánh xạ UDT | Dùng với cấu trúc CQL UDT khi phù hợp |
| **@Version** | Field phiên bản khi được framework hỗ trợ | Phục vụ optimistic locking với semantics riêng của Cassandra |

**@Table không tự biến Cassandra thành JPA**. Spring Data Cassandra không cung cấp **EntityManager** với lazy relations, cascade SQL join, dirty checking trên toàn object graph hay transaction ACID đa bảng giống RDBMS. Nó ánh xạ object theo schema CQL và cung cấp tiện ích truy vấn/CRUD.

### 3.1. Ví dụ đơn giản với khóa đơn

Nếu API chủ yếu đọc khóa học theo một ID đã biết và ID toàn cục được đảm bảo:

~~~sql
CREATE TABLE IF NOT EXISTS academy.course_by_id (
    course_id uuid PRIMARY KEY,
    title text,
    status text
);
~~~

Java entity:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_by_id")
public class CourseById {
    @PrimaryKey("course_id")
    private UUID id;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    public CourseById() {}

    public CourseById(UUID id, String title, String status) {
        this.id = id;
        this.title = title;
        this.status = status;
    }

    public UUID getId() { return id; }
    public void setId(UUID id) { this.id = id; }
    public String getTitle() { return title; }
    public void setTitle(String title) { this.title = title; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
~~~

Đối với khóa đơn, **@PrimaryKey("course_id")** đủ để ánh xạ Java property **id** sang cột **course_id**. Nhưng với bảng **course_event_by_org_day**, khóa có bốn thành phần với vai trò khác nhau, nên cần mô hình composite key rõ ràng.

## 4. @PrimaryKeyClass và @PrimaryKeyColumn: mô hình khóa ghép

Trong Spring Data Cassandra, một cách diễn tả **composite primary key** là tạo class ID riêng, đánh dấu **@PrimaryKeyClass** và annotation trên từng thành phần.

### 4.1. Java class EventKey

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Objects;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class EventKey implements Serializable {
    private static final long serialVersionUID = 1L;

    @PrimaryKeyColumn(
        name = "org_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID orgId;

    @PrimaryKeyColumn(
        name = "day_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private LocalDate dayBucket;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING
    )
    private UUID eventId;

    public EventKey() {}

    public EventKey(
            UUID orgId, LocalDate dayBucket,
            Instant occurredAt, UUID eventId) {
        this.orgId = Objects.requireNonNull(orgId);
        this.dayBucket = Objects.requireNonNull(dayBucket);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.eventId = Objects.requireNonNull(eventId);
    }

    public UUID getOrgId() { return orgId; }
    public void setOrgId(UUID orgId) { this.orgId = orgId; }
    public LocalDate getDayBucket() { return dayBucket; }
    public void setDayBucket(LocalDate dayBucket) {
        this.dayBucket = dayBucket;
    }
    public Instant getOccurredAt() { return occurredAt; }
    public void setOccurredAt(Instant occurredAt) {
        this.occurredAt = occurredAt;
    }
    public UUID getEventId() { return eventId; }
    public void setEventId(UUID eventId) { this.eventId = eventId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EventKey key)) return false;
        return Objects.equals(orgId, key.orgId)
            && Objects.equals(dayBucket, key.dayBucket)
            && Objects.equals(occurredAt, key.occurredAt)
            && Objects.equals(eventId, key.eventId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orgId, dayBucket, occurredAt, eventId);
    }
}
~~~

Điểm phải chú ý:

- **PrimaryKeyType.PARTITIONED** xác định thành phần partition key, còn **CLUSTERED** xác định thành phần clustering.
- **ordinal** là thứ tự của thành phần khóa trong mapping, phải phù hợp với định nghĩa PRIMARY KEY ở CQL. Nó không phải số thứ tự record trong kết quả.
- **ordering = DESCENDING/ASCENDING** phản ánh thứ tự clustering đã định; annotation không tự sửa schema CQL trên một bảng production đã tồn tại.
- **equals/hashCode** dùng đủ bốn thành phần và **không** phụ thuộc payload hoặc loại event. Một Java ID ghép phải có identity nhất quán khi lưu/tra cứu.
- Giữ **EventKey** có semantics không đổi sau khi gán cho entity; class có setter ở đây phục vụ ví dụ mapping thông dụng, nhưng application không nên tự ý đổi các thành phần khóa đã lưu rồi gọi save như thể UPDATE khóa.
- Nếu hai service tính **dayBucket** khác nhau, cùng event có thể rơi vào hai partition; điều này không thể sửa chỉ bằng annotation.

### 4.2. Entity ánh xạ bảng có khóa ghép

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_event_by_org_day")
public class CourseEventEntity {
    @PrimaryKey
    private EventKey key;

    @Column("course_id")
    private UUID courseId;

    @Column("event_type")
    private String eventType;

    @Column("payload")
    private String payload;

    public CourseEventEntity() {}

    public CourseEventEntity(
            EventKey key, UUID courseId,
            String eventType, String payload) {
        this.key = key;
        this.courseId = courseId;
        this.eventType = eventType;
        this.payload = payload;
    }

    public EventKey getKey() { return key; }
    public void setKey(EventKey key) { this.key = key; }

    public UUID getCourseId() { return courseId; }
    public void setCourseId(UUID courseId) {
        this.courseId = courseId;
    }

    public String getEventType() { return eventType; }
    public void setEventType(String eventType) {
        this.eventType = eventType;
    }

    public String getPayload() { return payload; }
    public void setPayload(String payload) {
        this.payload = payload;
    }
}
~~~

**EventKey** là một property Java duy nhất, nhưng nó ánh xạ tới **bốn cột CQL**, chứ không phải một cột tên **key** chứa JSON. Đây là khác biệt quan trọng giữa embedded composite key và một value object thông thường.

### 4.3. Tại sao không đặt @Id kiểu JPA?

JPA thường dùng **@EmbeddedId** hoặc **@IdClass** với annotation thuộc **jakarta.persistence**. Spring Data Cassandra sử dụng annotation thuộc namespace riêng. Trộn annotation của JPA vào entity Cassandra rồi mong CassandraRepository tự diễn giải có thể dẫn đến mapping sai.

Một dự án có cả Spring Data JPA và Spring Data Cassandra nên tách entity hoặc kiểm tra cấu hình repository scan để tránh nhận nhầm repository theo datastore.

## 5. So sánh khóa đơn, khóa ghép và composite partition key

| Thiết kế | CQL ví dụ | Khi phù hợp | Lưu ý |
| --- | --- | --- | --- |
| Khóa đơn | PRIMARY KEY (id) | Lookup theo ID | Không phục vụ tốt query theo tenant/thời gian nếu thiếu bảng khác |
| Partition + clustering | PRIMARY KEY (tenant_id, event_id) | List event theo một tenant | Partition có nguy cơ tăng không giới hạn |
| Composite partition key | PRIMARY KEY ((tenant_id, day_bucket), occurred_at, event_id) | List event theo tenant và ngày | Query cần đủ tenant và bucket |
| Partition key là (course_id, bucket) | PRIMARY KEY ((course_id, bucket), event_time) | Timeline của một course theo kỳ | Không đáp ứng trực tiếp timeline của cả tổ chức |

**Không chọn composite key chỉ vì object có nhiều trường.** Chọn nó vì request thường đọc theo cụm dữ liệu và thứ tự xác định. Mô hình theo truy vấn sẽ quyết định số table/projection cần duy trì.

### CQL không có một index tự động cho mọi field của entity

Ví dụ, một developer tạo method **findByEventType("COURSE_CREATED")** rồi kỳ vọng Spring Data tự quét/index toàn cluster hiệu quả. Trong bảng mẫu, **event_type** là cột thường và không nằm trong primary key. Truy vấn này không tương đương **findByKeyOrgIdAndKeyDayBucket(...)**. Cassandra có những loại index được hỗ trợ tùy phiên bản (bao gồm các lựa chọn như SAI trong một số triển khai), nhưng phải đánh giá riêng, không biến một method Java thành chỉ mục.

## 6. CassandraRepository: CRUD theo khóa của entity

Repository thường được khai báo:

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseByIdRepository
        extends CassandraRepository<CourseById, UUID> {
}
~~~

Với entity composite key:

~~~java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseEventRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {
}
~~~

Hai tham số generic lần lượt là **loại entity** và **loại khóa Java**. Đối với bảng khóa ghép, ID Java là **EventKey**, không phải chỉ **UUID eventId**.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;
import java.util.Optional;

EventKey key = new EventKey(
    orgId,
    LocalDate.of(2026, 11, 29),
    Instant.parse("2026-11-29T10:05:00Z"),
    eventId
);

Optional<CourseEventEntity> event =
    courseEventRepository.findById(key);
~~~

Đây là fragment đặt trong service có **orgId**, **eventId** và repository đã được inject. Nếu caller chỉ có eventId, không có orgId, dayBucket hoặc occurredAt, **findById** của bảng này không thể tự tìm theo một phần khóa. Cần truyền đủ key hoặc có bảng ánh xạ/lookup khác theo access pattern.

**CassandraRepository không phải một transaction manager SQL.** Các method **save**, **insert**, **delete** dựa trên CQL semantics. Không mặc nhiên coi toàn bộ object và nhiều lời gọi repository trong Java là một transaction có rollback.

## 7. Repository query method phải bám sát primary key

Spring Data có thể tạo query từ tên method. Với composite key được lưu ở property **key**, các đường property lồng nhau có thể được dùng trong derived query:

~~~java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseEventQueryRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    List<CourseEventEntity> findByKeyOrgIdAndKeyDayBucket(
        UUID orgId, LocalDate dayBucket);
}
~~~

Về mặt ý nghĩa, tên method trỏ đến **key.orgId** và **key.dayBucket**, hai thành phần **partition key**. Spring Data dựa vào mapping metadata để tạo tên cột CQL **org_id** và **day_bucket**.

**Điểm cần xác minh trong integration test:** phương thức suy diễn cụ thể phải được Spring Data Cassandra phiên bản dự án hỗ trợ, tạo được query đúng partition key và giới hạn kết quả phù hợp. Nếu query phức tạp hoặc mapping/nested property khó rõ ràng, có thể dùng **@Query** tường minh.

### 7.1. @Query khi muốn nhìn chính xác CQL

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseEventSearchRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    @Query("""
        SELECT * FROM course_event_by_org_day
        WHERE org_id = :orgId
          AND day_bucket = :dayBucket
          AND occurred_at >= :fromTime
        """)
    List<CourseEventEntity> findRecentInDay(
        @Param("orgId") UUID orgId,
        @Param("dayBucket") LocalDate dayBucket,
        @Param("fromTime") Instant fromTime
    );
}
~~~

Câu @Query này có hai điều kiện partition key và một điều kiện trên clustering column đứng đầu; nó **không** lọc tự do theo một cột thường. Truy vấn production vẫn cần **LIMIT/pageSize, deadline và kiểm soát số kết quả**. Một method trả **List** có thể khiến service vật hóa nhiều row trong heap nếu không có giới hạn.

### 7.2. Truy vấn suy diễn hợp lệ không đồng nghĩa query rẻ

Ngay cả khi đã cung cấp đúng partition key, một partition chứa một triệu row vẫn khiến **findByKeyOrgIdAndKeyDayBucket(...)** trả rất nhiều dữ liệu. Ngoài việc chọn khóa đúng, phải giới hạn:

- Số row cần trả theo mỗi lần gọi.
- Kích thước payload và projection.
- Kích thước partition theo bucket/tenant.
- Số partition cần đọc khi API truy vấn cả một khoảng thời gian.
- Số lượng request đồng thời và thời gian chờ trên driver.

Không gọi **repository.findAll()** để phục vụ một API nhỏ rồi lọc tenant trong Java. Đó vừa là sai access pattern, vừa có nguy cơ đọc dữ liệu tổ chức khác.

## 8. Phân trang Spring Data Cassandra: Slice và paging state

Trong relational database, nhiều API dùng **OFFSET** để lấy trang số N. Cassandra được tối ưu cho truy cập tuần tự qua **paging state**, không phải nhảy đến vị trí bất kỳ sau một OFFSET lớn. Spring Data Cassandra cung cấp các abstraction như **CassandraPageRequest** để quản lý trạng thái trang.

Ý tưởng:

~~~text
HTTP page 1 -> SELECT theo partition key -> 50 row + paging state
HTTP page 2 -> cùng query + paging state -> 50 row tiếp
HTTP page 3 -> cùng query + paging state -> ...
~~~

Với repository:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public interface PagedCourseEventRepository
        extends CassandraRepository<CourseEventEntity, EventKey> {

    Slice<CourseEventEntity> findByKeyOrgIdAndKeyDayBucket(
        UUID orgId, LocalDate dayBucket, Pageable pageable);
}
~~~

Sử dụng paging request:

~~~java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.query.CassandraPageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

public final class EventPageService {
    private final PagedCourseEventRepository repository;

    public EventPageService(PagedCourseEventRepository repository) {
        this.repository = repository;
    }

    public Slice<CourseEventEntity> firstPage(
            UUID orgId, LocalDate dayBucket) {
        Pageable pageable = CassandraPageRequest.first(50);
        return repository.findByKeyOrgIdAndKeyDayBucket(
            orgId, dayBucket, pageable);
    }
}
~~~

Đoạn code minh họa **trang đầu**. Trong cùng ứng dụng, để đọc trang kế, dùng **Slice.nextPageable()** hoặc trạng thái phân trang do API Spring Data Cassandra phiên bản đang sử dụng trả về, và kiểm tra **hasNext()**. Không tạo “trang thứ 20” bằng cách tăng số offset như SQL nếu driver không hỗ trợ semantics đó.

| Khái niệm | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| **CassandraPageRequest.first(50)** | Khởi tạo trang đầu, page size 50 | Không phải tổng số row tối đa của toàn kết quả |
| **Slice** | Có nội dung trang và thông tin còn trang kế | Không mặc định có tổng số row/toàn bộ trang như Page |
| **Paging state** | Dấu vị trí tiếp tục query theo engine/driver | Không phải business ID, không đảm bảo bền vững xuyên mọi thay đổi |
| **LIMIT 50** | Giới hạn tổng row của một query CQL | Khác với chỉ định fetch/page size 50 |
| **Keyset continuation** | Tiếp tục sau giá trị clustering key cuối cùng | Có thể phù hợp với API cần token nghiệp vụ ổn định |

### 8.1. Token phân trang HTTP không phải quyền truy cập

Không nhận một paging state do client gửi rồi bỏ qua tenantId hoặc filter. Token nên gắn với **orgId**, **dayBucket**, pageSize và dạng query/schema; hạn chế tampering bằng chữ ký hoặc lưu server-side nếu thích hợp.

Nếu không thể xác minh hoặc token không còn dùng được, trả lỗi phân trang hoặc khởi động lại từ trang đầu theo hợp đồng. Không tự suy rằng một paging state từ ngày A có thể chuyển sang ngày B.

**Paging state không tạo snapshot bất biến** khi có writer thêm/xóa dữ liệu. Nếu yêu cầu đọc mọi event đúng một lần cho một job quan trọng, cần checkpoint/idempotency hoặc phương án truy vấn có watermark ổn định.

## 9. Khi nào dùng CassandraTemplate/CassandraOperations?

Repository phù hợp với CRUD và các truy vấn phổ biến theo entity. Khi cần điều khiển chi tiết hơn query, insert, update, options hoặc sử dụng cùng mapping metadata mà không muốn tạo quá nhiều method, có thể dùng **CassandraOperations**/**CassandraTemplate**.

Ví dụ đọc theo composite key:

~~~java
import java.util.Optional;

import org.springframework.data.cassandra.core.CassandraOperations;

public final class EventLookupAdapter {
    private final CassandraOperations operations;

    public EventLookupAdapter(CassandraOperations operations) {
        this.operations = operations;
    }

    public Optional<CourseEventEntity> find(EventKey key) {
        return Optional.ofNullable(
            operations.selectOneById(key, CourseEventEntity.class));
    }
}
~~~

**CassandraOperations** là abstraction của Spring Data, khác với native driver CqlSession. Ưu điểm là nó hiểu mapping **@Table/@Column/@PrimaryKey**. Nhưng **nó không thể biến một query không có partition key thành truy vấn rẻ**.

### Phân biệt ba cấp độ API

| Cấp độ | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| **CassandraRepository** | findById, save, method suy diễn | CRUD/tìm kiếm phổ biến theo entity |
| **CassandraOperations/Template** | selectOneById, Query, InsertOptions | Cần kiểm soát query/options trong Spring Data mapping |
| **CqlSession + PreparedStatement** | CQL tường minh, bind, consistency, LWT, TTL | Cần dùng tính năng CQL/driver hoặc thao tác có điều kiện chi tiết |

Không phải project nào cũng cần cả ba cấp độ. Chọn API có trách nhiệm rõ ràng; nếu đã có custom CqlSession cho một đường ghi đặc biệt, vẫn có thể giữ repository cho đọc cơ bản.

## 10. Native CqlSession: PreparedStatement cho thao tác đặc biệt

Spring Data Cassandra dùng driver dưới tầng. Với các câu CQL cần điều khiển cụ thể, dùng **CqlSession** (Apache Cassandra Java Driver 4.x), chuẩn bị statement và tái sử dụng:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.UUID;

public final class NativeEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    public NativeEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO academy.course_event_by_org_day (
                org_id, day_bucket, occurred_at, event_id,
                course_id, event_type, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    public boolean createOnce(
            UUID orgId, UUID eventId, UUID courseId,
            Instant occurredAt, String eventType, String payload) {

        LocalDate bucket =
            LocalDate.ofInstant(occurredAt, ZoneOffset.UTC);

        ResultSet result = session.execute(insert.bind(
            orgId, bucket, occurredAt, eventId,
            courseId, eventType, payload
        ));
        return result.wasApplied();
    }
}
~~~

**IF NOT EXISTS** dùng cơ chế **lightweight transaction (LWT)** để xét điều kiện theo khóa row, có chi phí cao hơn ghi thông thường. Kết quả **wasApplied() = false** không có nghĩa kết nối lỗi; đó là một **kết quả điều kiện**. Với hệ thống có lưu lượng lớn, cần benchmark LWT, chọn đúng phạm vi unique và xem có thật sự cần “create if absent” cho mọi event hay không.

**Quan trọng về idempotency:** để lần retry tìm lại cùng row, caller phải giữ nguyên **orgId, eventId, occurredAt và dayBucket**. Nếu một attempt mới tính **Instant.now()** lại và tạo timestamp khác, cùng eventId có thể nằm ở một khóa ghép khác. LWT theo hàng mới sẽ không phát hiện trùng nghiệp vụ xuyên hai khóa khác nhau.

Nếu yêu cầu eventId duy nhất **trong toàn hệ thống**, unique theo khóa (orgId, dayBucket, occurredAt, eventId) **không đủ** để chứng minh eventId không trùng ở partition khác. Phải thiết kế thêm deduplication theo ID/operationId ở nguồn phù hợp.

### 10.1. Khi cần TTL từ CQL

~~~sql
INSERT INTO academy.course_event_by_org_day (
    org_id, day_bucket, occurred_at, event_id,
    event_type, payload
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL ?;
~~~

Có thể chuẩn bị query này bằng CqlSession và bind TTL theo giây nguyên. Cần hiểu:

- TTL trong Cassandra gắn với dữ liệu/cell được ghi, không giống Redis EXPIRE cho cả key.
- Row có thể chứa cell có tuổi thọ khác nhau khi cập nhật một số cột sau đó.
- Dữ liệu hết TTL có thể sinh tombstone, làm tăng chi phí compaction/đọc.
- Không đặt TTL cho event cần giữ theo yêu cầu audit nếu chưa xác định chính sách retention.

Không giả định Spring Data repository **save** sẽ dùng TTL bạn mong muốn nếu adapter không cấu hình rõ options/cơ chế ghi.

## 11. save không đồng nghĩa SQL UPDATE có bảo vệ lost update

Một cạm bẫy khi chuyển từ Spring Data JPA sang Cassandra:

~~~java
CourseEventEntity entity = repository.findById(key)
    .orElseThrow();
entity.setPayload("new-value");
repository.save(entity);
~~~

Ví dụ này có thể phù hợp với dữ liệu không tranh chấp; nhưng cần hiểu:

1. **Cassandra INSERT/UPDATE thường có upsert semantics**: ghi theo khóa có thể tạo row chưa tồn tại hoặc cập nhật row cũ.
2. **save** không tự bảo vệ optimistic concurrency giữa hai service đã đọc cùng phiên bản cũ.
3. Các mutation trên nhiều bảng/partition không tự được bao trùm bởi transaction rollback kiểu SQL.
4. Thứ tự ghi và xung đột được giải quyết theo semantics timestamp/consistency của Cassandra; không suy rằng response đến sau luôn mang giá trị “đúng nhất” theo nghiệp vụ.
5. **Null field**, TTL và partial update cần được xét theo API/converter/cấu hình, không dựa trên giả định JPA dirty checking.

Với một entity chỉ cần sửa trường **payload**, có thể chọn **UPDATE theo trường** với điều kiện version/LWT phù hợp thay vì ghi toàn object từ một state cũ. Nếu nghiệp vụ là append event bất biến, tốt hơn không cho sửa payload sau tạo; dùng một event mới hoặc bảng projection tương ứng.

### 11.1. @Version và optimistic locking

Spring Data có **@Version** trong một số đường ghi hỗ trợ optimistic locking trên Cassandra, sử dụng thao tác có điều kiện với semantics/chi phí riêng của engine. Ví dụ mô hình:

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("projection_by_id")
public class ProjectionEntity {
    @PrimaryKey
    private UUID id;

    private String state;

    @Version
    private Long version;

    // Constructor, getter/setter theo mapping của dự án.
}
~~~

Để sử dụng mô hình này thật, **bảng CQL phải có cột version** tương ứng, và mọi writer cần tôn trọng cơ chế điều kiện. Nếu một service dùng native UPDATE bỏ qua version, optimistic locking ở repository khác không còn bảo vệ đầy đủ.

Không đánh đồng **@Version** với distributed transaction toàn bộ workflow hoặc với transaction giữa Cassandra và Redis/MongoDB. Cần tích hợp/kiểm thử versioning theo **phiên bản Spring Data Cassandra và driver cụ thể**.

## 12. Multi-tenancy: key và truy vấn là một ranh giới dữ liệu

Trong bảng mẫu, **org_id** là một phần của partition key. Điều này thuận lợi cho phạm vi dữ liệu:

~~~text
HTTP đã xác thực
  -> Authorization kiểm tra quyền vào orgId
  -> EventPageService(orgId, dayBucket)
  -> repository query có org_id và day_bucket
  -> Cassandra partition đúng tổ chức/ngày
~~~

**Nhưng prefix/key không tự cấp quyền.** Nếu API cho caller tự truyền orgId của tổ chức khác mà không kiểm tra membership, repository vẫn truy vấn theo orgId đó và Cassandra không thể suy ra quyền của HTTP user.

Một đường đọc an toàn có thể được mô tả:

~~~java
public final class CourseEventService {
    private final PagedCourseEventRepository repository;
    private final OrganizationAuthorization authorization;

    public CourseEventService(
            PagedCourseEventRepository repository,
            OrganizationAuthorization authorization) {
        this.repository = repository;
        this.authorization = authorization;
    }

    public org.springframework.data.domain.Slice<CourseEventEntity>
            firstPage(
                String principalId, java.util.UUID orgId,
                java.time.LocalDate dayBucket) {

        authorization.requireAccess(principalId, orgId);
        return repository.findByKeyOrgIdAndKeyDayBucket(
            orgId, dayBucket,
            org.springframework.data.cassandra.core.query
                .CassandraPageRequest.first(50)
        );
    }
}
~~~

**OrganizationAuthorization** là abstraction nghiệp vụ cần được hiện thực và kiểm thử riêng, không phải class sẵn có của Spring Data. Ngoài quyền, validate **dayBucket** nằm trong phạm vi ngày được phép, pageSize không vượt trần và không log payload nhạy cảm.

### Tách partition có đủ để cách ly vật lý?

Không. Hai org khác nhau có partition key khác nhau, nhưng chúng vẫn có thể nằm trên cùng node/disk và dùng chung tài nguyên cluster. Nếu yêu cầu tách biệt pháp lý hoặc tải rất khác nhau, cần thiết kế phân quyền, keyspace/cluster riêng, quota hoặc giới hạn tải phù hợp; partition key không phải một sandbox bảo mật.

## 13. Consistency, replication và timeout trong repository

Kết quả của **repository.save** hoặc **findById** còn phụ thuộc cấu hình **consistency level**, số replica, timeout và trạng thái cluster. Một query hợp lệ không phải bảo đảm luôn thấy ghi mới nhất trong mọi topology.

| Mục tiêu | Điểm cần quyết định |
| --- | --- |
| Read-your-writes | Read/write consistency và cùng datacenter theo requirements |
| Khả năng chịu lỗi | Replication factor, số node còn sống, failure domain |
| Write confirmation | Write consistency và đường ghi/driver |
| Read latency | Replica availability, page size, kích thước partition, networking |
| Timeout | Per-request timeout, tổng deadline API/job và retry policy |
| Ghi chưa rõ kết quả | Idempotency/đối soát khi client mất phản hồi |

Ví dụ một read consistency yếu có thể thấy dữ liệu cũ từ replica; tăng consistency có thể tăng chi phí và vẫn cần xét concurrent write. Không giảm consistency tùy tiện khi hệ thống báo Unavailable chỉ để có response thành công nếu điều đó vi phạm hợp đồng nghiệp vụ.

**PreparedStatement** và driver có khả năng cấu hình execution profile, consistency, timeout theo request. Các thông số nên được xác định cùng repository/template để không có một đường native ghi với semantics khác hẳn đường Spring Data đọc mà không ai biết.

## 14. Lỗi và retry: phân biệt đọc an toàn với ghi không rõ kết quả

Một service Java có thể gặp:

| Kết quả/lỗi | Ý nghĩa xử lý |
| --- | --- |
| **No node available / All nodes failed** | Phụ thuộc không sẵn sàng; điều tra connectivity/topology, retry có giới hạn khi phù hợp |
| **Read timeout** | Query không hoàn tất theo deadline; có thể đọc lại nếu không vi phạm consistency |
| **Write timeout** | Một số replica hoặc coordinator có thể đã áp mutation; không suy rằng chưa ghi |
| **Unavailable** | Không đủ replica theo consistency yêu cầu; retry ngay liên tục thường vô ích |
| **Query validation / invalid CQL** | Lỗi schema/truy vấn/typing, retry không sửa được |
| **Mapping/codec failure** | Type Java không khớp cột CQL; sửa code/schema/data |
| **LWT wasApplied=false** | Điều kiện không khớp, là kết quả nghiệp vụ cần xử lý |
| **Timeout sau list append/counter** | Không retry mù do thao tác có thể được áp hai lần |

Với thao tác tạo event:

- Đặt **eventId và occurredAt một lần** trước mọi attempt; không tái sinh giá trị khi retry.
- Nếu cần exactly-once theo operationId, định nghĩa phạm vi uniqueness thực và nơi dedup (có thể không nằm cùng bảng timeline).
- Truyền deadline tổng; kiểm tra cơ chế retry built-in của Cassandra Java Driver, tránh nhiều tầng retry nhân số request.
- Dùng exponential backoff có trần và jitter cho lỗi được phân loại; không retry mapping error/invalid query.
- Theo dõi số lần thử thật ở driver và application, tránh gây retry storm khi cluster overload.

**Một câu CQL có tính idempotent về giá trị không luôn idempotent về mọi tác dụng.** Việc ghi lại cùng content với TTL mới, timestamp mới hoặc phát event ngoài DB có thể thay đổi deadline và kết quả nghiệp vụ.

## 15. Collection, UDT và kiểu Java trong entity

Ngoài các cột text/uuid/timestamp đơn giản, Cassandra có **set**, **list**, **map** và **UDT**. Spring Data Cassandra ánh xạ những kiểu này thông qua mapping context và codec/annotation tương ứng.

Ví dụ:

~~~sql
CREATE TYPE IF NOT EXISTS academy.contact_info (
    contact_name text,
    contact_email text
);

CREATE TABLE IF NOT EXISTS academy.course_metadata_by_id (
    course_id uuid PRIMARY KEY,
    tags set<text>,
    lesson_order list<text>,
    preferences map<text, text>,
    contact frozen<contact_info>
);
~~~

Java entity với collection:

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("course_metadata_by_id")
public class CourseMetadataEntity {
    @PrimaryKey("course_id")
    private UUID courseId;

    @Column("tags")
    private Set<String> tags;

    @Column("lesson_order")
    private List<String> lessonOrder;

    @Column("preferences")
    private Map<String, String> preferences;

    // Constructor/getter/setter theo quy tắc mapping.
}
~~~

Với field **contact frozen<contact_info>**, có thể dùng một Java class **@UserDefinedType** được ánh xạ phù hợp hoặc một converter/driver **UdtValue** trong adapter. Không tự mặc định mọi Java record được bind thành UDT mà không có metadata.

Lưu ý:

- **set** không có thứ tự nghiệp vụ, list có thứ tự và có thể trùng; map có key/value type rõ.
- Collection cần **giới hạn kích thước**, không dùng để chứa hàng triệu entity con chỉ vì Java có List.
- **frozen** ảnh hưởng khả năng cập nhật riêng thành phần, không phải một ràng buộc immutable trên domain.
- TTL của Cassandra gắn với cell/mutation, không giống Redis TTL trên cả key.
- Thay toàn collection có thể gây write amplification/tombstone; cần chú ý concurrency và compaction.

## 16. Schema migration: annotation không thay đổi bảng đang chạy

Trong quá trình phát triển, nhóm đổi Java property **eventType** thành **type** và xóa **@Column("event_type")**. Nếu mapping mặc định tạo tên cột khác, repository có thể truy vấn/ghi một field không có trong schema CQL hoặc không đọc được dữ liệu cũ.

**Đổi annotation không đồng nghĩa ALTER TABLE đã chạy.** Production cần quản lý schema CQL bằng migration có version/kiểm soát:

1. **Khảo sát schema hiện tại:** keyspace, table, partition/clustering columns, loại dữ liệu, index và kích thước partition.
2. **Chốt hợp đồng mới:** tên CQL cố định, kiểu dữ liệu, nullable, TTL, truy vấn và sự tương thích giữa các service.
3. **Triển khai migration tương thích trước:** tạo column/table mới, chuẩn bị index nếu thật sự cần và kiểm tra schema agreement trên cluster.
4. **Triển khai reader/writer mới có kiểm soát:** tránh hai phiên bản dùng kiểu khác nhau trên cùng column.
5. **Backfill nếu cần:** dữ liệu cũ không tự nhận giá trị cột mới; chạy theo partition/page có checkpoint và giới hạn tải.
6. **Đối soát và theo dõi:** row counts theo phạm vi truy vấn, lỗi codec, latency, tombstone, missing fields và data consistency.
7. **Kết thúc tương thích:** xóa đường đọc cũ chỉ sau khi không còn consumer phụ thuộc, có kế hoạch rollback/retention.

**Đổi thành phần PRIMARY KEY** thường không thể thực hiện bằng một ALTER TABLE đơn giản như đổi một cột thường. Khi muốn thay partition/clustering key, thường phải tạo **bảng mới**, chuyển dữ liệu và di chuyển reader/writer có kiểm soát.

Với Cassandra, đổi cách bucket một event từ theo ngày sang theo giờ cũng là **đổi identity/query topology**. Không sửa mỗi EventKey annotation rồi mong tất cả event cũ tự được chuyển sang partition mới.

### 16.1. Có nên bật schema auto-create trong ứng dụng?

Trong môi trường demo, framework có thể hỗ trợ tạo table/schema từ mapping khi cấu hình phù hợp. Nhưng ở production:

- CQL migration phải được review, có khả năng rollback và kiểm soát quyền.
- Type/partition order cần tương thích với dữ liệu đang sống.
- Auto-create không thay thế thiết kế replication, clustering order và index.
- Không chạy DDL trong mỗi HTTP request hoặc coi annotation là nguồn sự thật duy nhất của schema.

## 17. So sánh Spring Data Cassandra với các adapter NoSQL khác

| Tiêu chí | Spring Data Cassandra | Spring Data MongoDB | Spring Data Redis | Neo4j Java Driver / Spring Data Neo4j |
| --- | --- | --- | --- | --- |
| Đơn vị chính | Row trong partition CQL | Document trong collection | Key/Hash/String | Node/relationship |
| ID | Partition + clustering key | _id của document | Redis key do ứng dụng tạo | Node key/property hoặc graph identity |
| Mapping | @Table, @PrimaryKeyColumn, @Column | @Document, @Id, @Field | Serializer/hash mapping | Node/relationship mapping hoặc Cypher |
| Query | Phải hợp access pattern/khóa CQL | Filter/index linh hoạt hơn | Chủ yếu theo key; index tự xây nếu cần | Traversal/Cypher theo graph |
| Phân trang | Paging state/Slice, không offset tùy ý | Cursor/keyset/skip theo giới hạn | SCAN hoặc sorted set/logic ứng dụng | SKIP/LIMIT hoặc keyset tùy query |
| Ghi nhiều record | Cassandra BATCH/LWT có phạm vi riêng | Transaction theo topology/driver | MULTI/EXEC/script với giới hạn | Transaction trên graph |

Bảng nhằm chỉ ra **chiến lược truy cập khác nhau**, không có một abstraction repository chung nào tạo ra mọi bảo đảm giống nhau. Trong hệ dùng nhiều datastore, cần tách domain policy (tenant, ID, idempotency, deadline) khỏi adapter đặc thù.

## 18. Kiểm thử mapping và repository với Cassandra thật

Unit test mock repository chỉ kiểm tra service gọi phương thức nào; nó không chứng minh câu CQL được sinh đúng, mapping composite key hoạt động hay bảng thật có clustering order như annotation.

Các ca tích hợp nên chạy trên **Cassandra phù hợp với phiên bản Spring Data/Driver**, có thể dùng Testcontainers:

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Tạo bảng CQL và entity | @Table trỏ đúng table, field Java ánh xạ đúng CQL |
| EventKey có đủ bốn thành phần | **findById(key)** tìm đúng row, không nhầm org/ngày |
| Cùng event_id ở hai partition khác nhau | Hiểu phạm vi uniqueness của composite key |
| Cùng timestamp, hai event_id | Không ghi đè row; thứ tự clustering ổn định |
| Derived repository query | Sinh CQL với org_id và day_bucket, không ALLOW FILTERING |
| @Query theo khoảng thời gian | Cột clustering/range được hỗ trợ bởi schema |
| Slice/pageSize=50 | Trang tiếp không lặp/thiếu do xử lý paging state sai trong dữ liệu ổn định |
| Query có một partition rất lớn | Heap, latency, paging và tải cluster có giới hạn |
| Save vào khóa chưa tồn tại | Hiểu upsert/insert semantics, không suy UPDATE-only |
| IF NOT EXISTS | **wasApplied** false cho row đã có, không retry vô hạn |
| Write timeout sau mutation | Không sinh eventId/timestamp mới khi thử lại |
| @Version khi áp dụng | Có phát hiện stale write ở đường ghi được hỗ trợ |
| Timestamp/LocalDate | Day bucket tính theo UTC, không lệch múi giờ |
| Collections/UDT | Set/list/map và UDT đọc/ghi đúng codec, null/frozen |
| TTL ngắn | Giá trị hết hiệu lực; không suy bytes vật lý đã được dọn |
| Hai tenant trùng courseId/eventId | API vẫn kiểm tra quyền và không trả dữ liệu cross-tenant |
| Schema mixed-version | Reader cũ/mới không bị lỗi mapping khi rollout |

### 18.1. Unit test day bucket: không phụ thuộc timezone của máy

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.assertEquals;

Instant time = Instant.parse("2026-11-29T23:45:00Z");
LocalDate bucket = LocalDate.ofInstant(time, ZoneOffset.UTC);

assertEquals(LocalDate.of(2026, 11, 29), bucket);
~~~

Nếu một service sử dụng timezone Asia/Ho_Chi_Minh, timestamp trên có thể rơi vào ngày **2026-11-30** theo giờ địa phương. Cùng event không được đổi partition chỉ vì instance triển khai ở vùng khác. Vì vậy contract chọn UTC phải được áp dụng thống nhất.

### 18.2. Khung integration test Spring Data

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.cassandra.DataCassandraTest;

import static org.junit.jupiter.api.Assertions.*;

@DataCassandraTest
class CourseEventRepositoryTest {
    @Autowired CourseEventRepository repository;

    @Test
    void canFindEntityByCompositeKey() {
        UUID orgId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        Instant occurredAt =
            Instant.parse("2026-11-29T10:05:00Z");

        EventKey key = new EventKey(
            orgId,
            LocalDate.ofInstant(occurredAt, java.time.ZoneOffset.UTC),
            occurredAt,
            eventId
        );
        CourseEventEntity entity = new CourseEventEntity(
            key, UUID.randomUUID(), "COURSE_CREATED", "{}"
        );

        repository.save(entity);

        CourseEventEntity read = repository.findById(key)
            .orElseThrow();
        assertEquals(key, read.getKey());
        assertEquals("COURSE_CREATED", read.getEventType());
    }
}
~~~

**@DataCassandraTest không tự khởi động Cassandra ở mọi môi trường.** Cần cung cấp cluster/keyspace/schema test, ví dụ bằng Testcontainers và configuration tương thích. Sử dụng orgId/eventId ngẫu nhiên tránh đụng dữ liệu test khác; cleanup và deadline cho test vẫn cần được thiết kế. Mã này chứng minh mapping/CRUD khi chạy với Cassandra thật, không kiểm chứng toàn bộ consistency/replication của production.

### 18.3. Kiểm thử query/paging phải có nhiều row

Để kiểm chứng Slice, tạo hơn 50 event trong **cùng partition**, thời gian tăng khác nhau và event_id không trùng; đọc trang đầu/trang hai, xác nhận:

1. Mỗi trang có số phần tử không vượt pageSize.
2. Nếu hasNext() đúng, nextPageable chứa trạng thái cho trang tiếp.
3. Toàn bộ key trả ra không bị trùng khi dữ liệu test không thay đổi.
4. Các key theo đúng clustering order CQL.
5. Đổi orgId/dayBucket thì dữ liệu không được đọc lẫn.
6. Khi có ghi đồng thời, test làm rõ giới hạn snapshot của paging state, không tuyên bố exactly-once nếu chưa thiết kế checkpoint.

## 19. Những sai lầm thường gặp

**“@Table tạo một bảng giống JPA và tự join.”** Không. Cassandra không tự join các table theo relation Java; phải thiết kế bảng theo query.

**“Khóa ghép là nối bốn cột thành String rồi dùng @PrimaryKey.”** Không nhất thiết. Spring Data Cassandra có **@PrimaryKeyClass/@PrimaryKeyColumn** để biểu diễn đúng partition và clustering semantics.

**“Có org_id ở bảng thì Cassandra tự cô lập quyền tenant.”** Sai. Application phải kiểm tra authorization, không dùng orgId từ HTTP tùy ý.

**“Repository method nào cũng có thể query theo field bất kỳ.”** Sai. CQL bị ràng buộc bởi partition/clustering key và loại index, không phải repository tự tạo access path.

**“CassandraPageRequest.first(50) nghĩa là chỉ có 50 event trong query.”** Sai. Page size là cơ chế chia trang; tổng kết quả có thể lớn.

**“Spring Data save giống JPA save có dirty checking và transaction rollback.”** Sai. Phải xét mutation/upsert, concurrency, TTL và ngữ nghĩa ghi Cassandra.

**“Thêm @Version là đủ cho mọi writer.”** Sai. Đường native write bỏ qua version có thể phá kỳ vọng optimistic locking.

**“LWT IF NOT EXISTS bảo đảm eventId duy nhất toàn cluster dù nằm trong các partition khác nhau.”** Sai. Điều kiện áp vào khóa row tương ứng; muốn unique toàn hệ cần mô hình riêng.

**“Thay @PrimaryKeyColumn là bảng cũ tự phân vùng lại.”** Sai. Đổi primary key thường đòi bảng mới và migration.

**“Timeout ghi nghĩa là Cassandra chắc chắn chưa ghi.”** Sai. Client có thể không biết mutation đã được replica áp dụng đến đâu.

**“CQL BATCH biến nhiều thao tác thành SQL transaction.”** Sai. BATCH có phạm vi/semantics riêng, không tạo isolation tổng quát đa partition.

## 20. Bài tập tình huống

**Tình huống 1 — Khóa ghép.** API đọc event của org A theo ngày nhưng bảng chỉ có PRIMARY KEY(event_id). Vì sao CassandraRepository.findByOrgIdAndDayBucket không tự trở thành truy vấn hiệu quả?

**Tình huống 2 — Partition và clustering.** Bảng có PRIMARY KEY ((org_id, day_bucket), occurred_at, event_id). Hãy xác định partition key, clustering columns và ý nghĩa ordinal.

**Tình huống 3 — ID Java.** Với bảng sự kiện trên, nên dùng CassandraRepository<CourseEventEntity, UUID> hay CassandraRepository<CourseEventEntity, EventKey>? Tại sao?

**Tình huống 4 — Thiếu key.** Caller chỉ biết event_id và muốn gọi findById. Vì sao API không thể thực hiện lookup đúng nếu không có các thành phần khóa khác?

**Tình huống 5 — Bucket.** Service A dùng UTC, service B dùng múi giờ địa phương để tính dayBucket từ cùng timestamp 23:45Z. Rủi ro nào xuất hiện?

**Tình huống 6 — Derived method.** Developer viết findByEventType("COURSE_CREATED") trên bảng timeline. Tại sao việc method compile không bảo đảm query chạy/nhanh?

**Tình huống 7 — Trang 50.** Repository trả Slice 50 event. API muốn truy cập trực tiếp trang 100 bằng OFFSET 4.950. Tại sao cần thiết kế lại cách phân trang?

**Tình huống 8 — Upsert.** Service gọi save(entity) với khóa chưa có và coi đó là lỗi “record not found”. Nhận định này đúng không?

**Tình huống 9 — Concurrent update.** Hai worker đọc cùng payload, sửa khác nhau rồi save. Nguy cơ gì xuất hiện và cần áp cơ chế nào?

**Tình huống 10 — LWT.** Hai request cùng insert một EventKey với IF NOT EXISTS. Một request nhận wasApplied=false. Có nên retry vô hạn cùng statement không?

**Tình huống 11 — Uniqueness.** EventId giống nhau nhưng occurredAt khác nhau trong cùng org/day. IF NOT EXISTS theo composite key có ngăn hai row không?

**Tình huống 12 — Timeout.** Server đã nhận event mutation nhưng Java không nhận phản hồi. Một retry tạo UUID và Instant mới. Hậu quả?

**Tình huống 13 — TTL.** Repository ghi event có TTL 1 giờ rồi một service cập nhật payload với TTL khác. Có thể coi toàn row có một deadline thống nhất không?

**Tình huống 14 — Migration.** Muốn đổi partition key từ (org_id, day_bucket) sang (course_id, day_bucket). Có thể chỉ sửa annotation mà không đổi CQL table không?

**Tình huống 15 — Test.** Nhóm mock CassandraRepository.save rồi assert object trả về đúng, kết luận @PrimaryKeyColumn ordinal và clustering order đã đúng. Phần nào chưa được chứng minh?

**Tình huống 16 — Tenant isolation.** HTTP endpoint nhận orgId từ query string và dùng trực tiếp trong repository query. Nguy cơ gì, mặc dù WHERE đã có org_id?

### Gợi ý trả lời

1. Bảng theo event_id không phục vụ query theo org/ngày; repository không sinh index phù hợp. Cần bảng theo query như course_event_by_org_day.
2. Partition key gồm **org_id, day_bucket**; clustering columns gồm **occurred_at, event_id**. Ordinal xác định thứ tự thành phần trong mapping, tương ứng CQL.
3. Dùng **EventKey**, vì ID gồm toàn bộ partition key và clustering key.
4. Composite key cần đủ trường; nếu chỉ có eventId, phải lưu một bảng tra cứu theo eventId hoặc đưa thêm key vào API.
5. Event có thể bị ghi/đọc ở hai partition ngày khác nhau, tạo miss/duplicate. Dùng UTC ổn định.
6. event_type là cột thường, Cassandra không tự hỗ trợ truy vấn đó trên bảng không có index/table phù hợp. Derived query không thay thế data modeling.
7. Cassandra dùng paging state/đường đọc tuần tự, không nhảy offset tùy ý hiệu quả. Dùng Slice + continuation token hoặc keyset theo clustering.
8. Không đúng. Cassandra save/INSERT/UPDATE thường có upsert semantics; nếu cần create-only, dùng cơ chế IF NOT EXISTS/LWT phù hợp.
9. Có thể lost update. Dùng update có điều kiện/version/LWT hoặc thiết kế event bất biến.
10. Không. Đây là kết quả condition không khớp, cần trả conflict hoặc đọc/đối soát row đã tồn tại.
11. Không. Khác occurredAt nghĩa là khác full primary key; cần dedup theo eventId ở một nơi khác nếu eventId phải duy nhất.
12. Tạo row mới do khóa khác, sự kiện có thể lặp nghiệp vụ. Giữ nguyên operationId/EventKey qua mọi retry và đối soát.
13. Không. Cassandra TTL có thể khác theo cell/mutation; xét lại chính sách retention và tombstone.
14. Không. Phải thiết kế table mới/migration/backfill, chuyển reader/writer có kiểm soát.
15. Mock không thực thi CQL/codec; cần integration test với Cassandra thật và kiểm tra schema, query, clustering order, paging.
16. Có thể đọc dữ liệu org khác nếu user không có quyền. Authorization phải chạy trước repository query, orgId lấy từ context đã xác thực.

## Ghi nhớ

**Spring Data Cassandra cung cấp mapping và repository, không thay thế việc thiết kế bảng theo truy vấn.** Dùng **@Table/@Column** để ánh xạ cột, **@PrimaryKey** cho ID đơn hoặc property chứa key, **@PrimaryKeyClass/@PrimaryKeyColumn** cho khóa ghép với partition và clustering roles rõ ràng. **CassandraRepository** hỗ trợ CRUD và query theo key, nhưng derived method vẫn phải tạo CQL hợp lệ; **Slice/CassandraPageRequest** phù hợp với paging state hơn việc giả định offset SQL. Khi cần TTL, LWT hay options chi tiết, dùng **CassandraTemplate/CassandraOperations** hoặc **CqlSession + PreparedStatement** theo ranh giới rõ. Luôn xác minh bằng integration test: mapping, schema CQL, quyền tenant, tính nhất quán, concurrency, retry, tombstone và khả năng phân trang dưới tải thực.
