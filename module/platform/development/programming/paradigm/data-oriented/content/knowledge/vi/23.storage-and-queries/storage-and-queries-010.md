# Nạp dữ liệu vào bộ nhớ theo lô mà không phụ thuộc toàn bộ mô hình ORM

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **tải toàn bộ cây entity bằng ORM** thường không phải cách phù hợp để quét và biến đổi hàng triệu bản ghi.
- Phân biệt **lấy một trang dữ liệu**, **đọc bằng cursor/stream**, **fetch size của JDBC**, **batch xử lý** và **batch ghi**; những khái niệm này không tự đồng nghĩa.
- Chọn đúng **projection chỉ gồm những cột cần thiết**, thay vì tự động dựng entity, quan hệ, proxy và toàn bộ đồ thị đối tượng.
- Thiết kế pipeline **SQL/JDBC → buffer có giới hạn → SoA/primitive arrays → kernel xử lý → kết quả/sink**, với quyền sở hữu, lỗi và vòng đời được khai báo.
- Sử dụng một ví dụ **Java 17 JDBC** để đọc dữ liệu theo lô, kiểm tra null/kiểu/range, tái sử dụng buffer và giải phóng tài nguyên.
- Biết khi nào chọn **JPA DTO projection**, JDBC, keyset pagination, server cursor, CSV/Parquet streaming hoặc truy vấn aggregate trực tiếp tại database.
- Xử lý vấn đề **transaction isolation, snapshot, thứ tự ổn định, bản ghi đến muộn, resume checkpoint, backpressure và idempotency** khi chạy lâu.
- Đánh giá **heap, GC, network bytes, số row thực đọc, số query, thời gian đầu-cuối và độ trễ của database** bằng phép đo có đối chứng.

Bài thuộc chương **Lưu trữ và truy vấn** trong module **DATA_ORIENTED_PROGRAMMING**. Tư duy lập trình lấy dữ liệu làm trung tâm chú trọng hợp đồng minh bạch, hạn chế trạng thái biến đổi khó kiểm soát, tách xử lý khỏi mô hình dữ liệu, rồi mới tối ưu bố trí bộ nhớ, tính cục bộ, ECS, batch và SIMD. Trong ngữ cảnh này, **ORM vẫn có giá trị cho nghiệp vụ giao dịch**, nhưng không nhất thiết phải tham gia toàn bộ đường xử lý dữ liệu theo lô.

## 1. Bài toán: báo cáo chỉ cần ba cột nhưng ứng dụng tải cả mô hình ORM

Giả sử nền tảng học tập lưu hàng chục triệu bản ghi tiến độ:

~~~text
Enrollment:
  enrollmentId
  tenantId
  studentId
  courseId
  progressPercent
  updatedAt
  notes
  student -> Student entity
  course  -> Course entity
  events  -> List<ProgressEvent>
~~~

Một tác vụ phân tích cần:

> Đọc tiến độ học viên của tenant T-01, lọc các enrollment có tiến độ dưới 40% và tính thống kê theo từng khóa học.

Kernel thực tế chỉ cần **enrollmentId**, **courseId** và **progressPercent**. Nhưng nhóm phát triển viết:

~~~java
// Ví dụ phản diện: KHÔNG dùng trực tiếp cho tập lớn.
List<EnrollmentEntity> all =
    entityManager.createQuery(
        "SELECT e FROM EnrollmentEntity e WHERE e.tenantId = :tenant",
        EnrollmentEntity.class
    )
    .setParameter("tenant", tenantId)
    .getResultList();

for (EnrollmentEntity e : all) {
    process(e.getCourse().getId(), e.getProgressPercent());
}
~~~

Cách này có thể gây:

- **Tải quá nhiều hàng** vào một List tồn tại cùng lúc.
- Tạo nhiều **entity, wrapper, proxy**, các cấu trúc quản lý của persistence context và bộ nhớ phục vụ dirty checking.
- Gọi **e.getCourse()** có thể kích hoạt **lazy load**, làm số truy vấn tăng theo số entity (N+1), tùy mapping, cache và provider.
- Tải nhiều cột không dùng hoặc những quan hệ được cấu hình eager.
- Tăng allocation, GC, RSS hoặc độ trễ dù phép toán của kernel rất nhỏ.
- Khó quản lý điểm checkpoint nếu một job lớn lỗi ở giữa.

**Không phải mọi ORM đều luôn tạo ra N+1 hoặc tải toàn bộ quan hệ.** Fetch strategy, projection, batch fetch và cách provider tối ưu có thể làm kết quả khác. Vấn đề là đường phân tích đang phụ thuộc vào **toàn bộ hành vi của mô hình entity**, trong khi nhu cầu chỉ là quét vài trường.

### 1.1. Câu hỏi đúng hơn

Thay vì hỏi “Làm sao dùng ORM để lặp qua 10 triệu entity?”, hãy hỏi:

1. Truy vấn này **thực sự cần cột nào**?
2. Có thể **GROUP BY/AVG/COUNT ở database** để khỏi kéo từng row về Java không?
3. Nếu phải xử lý từng row trong Java, có thể đọc theo **lô có giới hạn** không?
4. Dữ liệu cần giữ ở dạng **entity**, **record DTO**, **primitive array** hay columnar chunk?
5. Ai sở hữu buffer, khi nào được ghi đè/tái sử dụng?
6. Nguồn đang thay đổi thì cần snapshot hay chấp nhận kết quả theo từng thời điểm?
7. Có thể tiếp tục từ checkpoint mà không bỏ sót hoặc áp dụng lại side effect không?

Đây là các quyết định về **hợp đồng và luồng dữ liệu**, không phải một cuộc tranh luận “ORM tốt hay xấu”.

## 2. Chọn đường đọc từ yêu cầu truy vấn, không từ loại entity

Một ứng dụng có thể dùng nhiều đường truy cập tới cùng dữ liệu:

| Nhu cầu | Đường đọc đáng thử | Lý do |
|---|---|---|
| Chỉnh sửa một enrollment có quy tắc nghiệp vụ và quan hệ | ORM entity/transaction | Mapping, change tracking và domain workflow có thể hữu ích |
| Lấy 20 record có vài cột để hiển thị | SQL projection hoặc DTO projection | Tránh nạp những field/quan hệ không dùng |
| Tính trung bình/đếm đơn giản trên hàng triệu row | SQL aggregate trực tiếp | Giảm byte truyền và object Java |
| Chạy thuật toán đặc thù theo từng row | JDBC cursor/batch reader | Quyết định số cột và kích thước buffer |
| Xử lý lịch sử hàng trăm triệu row | Keyset pages, file columnar, streaming/batch | Bounded memory, checkpoint và phân vùng |
| Tính toán số học lặp lại trên nhiều bản ghi | SoA/primitive arrays theo chunk | Locality, giảm wrapper, cơ hội SIMD |
| Tạo một báo cáo lặp đi lặp lại | Materialized projection có freshness SLA | Tránh quét nguồn mỗi request |

Điều quan trọng là **một mô hình logic có thể có nhiều projection vật lý**. Đường cập nhật giao dịch và đường phân tích không phải chia sẻ cùng một representation trong RAM.

### 2.1. Tách mô hình nguồn và dữ liệu dùng để tính

~~~text
Database / ORM source of truth
             |
             +--> API giao dịch: entity / domain logic
             |
             +--> Read projection:
                       SELECT các cột cần dùng
                                |
                                v
                         Bounded batches
                                |
                                v
                       Primitive SoA / DTO
                                |
                                v
                          Pure kernels
                                |
                                v
                         Result / sink
~~~

Đọc qua JDBC không có nghĩa bỏ transaction, validation, authorization hoặc định nghĩa schema. Nó chỉ thay thế **một cách hydrate object** bằng một đường nạp dữ liệu phù hợp phép xử lý.

## 3. ORM mang tới những chi phí nào và khi nào chúng có ích?

**Object–Relational Mapping (ORM)** ánh xạ row và quan hệ trong cơ sở dữ liệu thành object và quan hệ trong chương trình.

Với ứng dụng nghiệp vụ, những cơ chế như:

- Identity map: trong phạm vi persistence context, entity cùng định danh được quản lý nhất quán theo hợp đồng của provider.
- Dirty checking: phát hiện thuộc tính đã thay đổi để cập nhật database.
- Association mapping: quan hệ giữa Student, Course và Enrollment.
- Lazy/eager fetching: điều phối tải quan hệ.
- Lifecycle hooks, optimistic locking hoặc cache theo cấu hình.

có thể làm code giao dịch rõ và ngắn hơn.

Nhưng khi chỉ cần tính toán:

\[
\operatorname{total}=\sum_{i=1}^{N} progress_i,
\]

thì **một EnrollmentEntity đầy đủ và các proxy liên quan không phải dữ liệu đầu vào thiết yếu**.

### 3.1. Chi phí per-row bị nhân lên

Giả sử có N row và mỗi row tạo một object entity cùng metadata/quan hệ. Khi N lớn, chi phí sống trong heap và quá trình thu gom có thể lớn hơn nhiều so với:

~~~text
long[] enrollmentIds
long[] courseIds
int[] progressPercent
~~~

Lưu trữ SoA này vẫn có header mảng và byte dữ liệu; không phải “không cấp phát”. Nhưng nó tránh phải tồn tại **một entity object cho mỗi row trong buffer tính toán**.

Không thể kết luận chính xác mức tiết kiệm chỉ từ mã nguồn: Hibernate/JPA/provider, JVM, wrapper cache, driver, độ dài field và các cấu hình đều ảnh hưởng. Cần đo **bytes allocated** và **live heap**.

### 3.2. Persistence context có vòng đời

Trong nhiều mô hình JPA/Hibernate, nạp lượng lớn entity vào cùng persistence context có thể giữ tham chiếu và trạng thái quản lý lâu hơn vòng lặp.

Một số chiến lược dùng **clear/detach** để giảm footprint khi batch processing, nhưng nó phải được thiết kế với transaction và entity state. Nếu nhiệm vụ vốn chỉ đọc 3 scalar, **không hydrate entity từ đầu** thường là ứng viên đơn giản hơn.

### 3.3. Không đánh đồng DTO projection với entity hydration

JPA cũng có khả năng chọn chỉ những trường cần:

~~~java
// Ví dụ JPA: DTO projection, không chọn toàn bộ EnrollmentEntity.
List<ProgressRow> rows = entityManager.createQuery(
    "SELECT new com.example.ProgressRow(" +
    "e.id, e.courseId, e.progressPercent) " +
    "FROM EnrollmentEntity e WHERE e.tenantId = :tenant",
    ProgressRow.class
)
.setParameter("tenant", tenantId)
.setMaxResults(500)
.getResultList();
~~~

Giả sử **ProgressRow** có constructor tương thích và **courseId** là thuộc tính scalar đã được mapping. DTO projection này có thể tránh managed entity và những quan hệ không cần thiết. Nhưng:

- **getResultList()** vẫn tạo List và DTO cho những hàng được trả.
- **setMaxResults(500)** chỉ giới hạn một query; muốn duyệt toàn bộ cần paging/cursor phù hợp.
- Việc dùng offset ở các trang sau có thể gặp chi phí hoặc sai lệch nếu nguồn thay đổi.
- Cách join/SQL thực tế vẫn cần xem qua query plan.

**Bỏ phụ thuộc toàn bộ mô hình ORM** không nhất thiết là bỏ ORM 100%. Quan trọng là **chỉ đọc projection cần thiết và giới hạn lượng dữ liệu đang sống**.

## 4. Năm khái niệm về batch thường bị nhầm

| Khái niệm | Ý nghĩa | Có bảo đảm RAM bounded không? |
|---|---|---|
| **SQL LIMIT page** | Mỗi query trả tối đa một số row | Có thể, nếu xử lý và bỏ từng page; cần xét layer khác |
| **JDBC fetchSize** | Gợi ý số row driver lấy mỗi lần từ nguồn | Không tự bảo đảm; driver/DB có thể bỏ qua hoặc buffer toàn bộ |
| **Server-side cursor/stream** | Truy cập tuần tự kết quả không cần tải tất cả ngay | Thường giảm footprint client khi cấu hình đúng |
| **Processing chunk** | Số phần tử kernel xử lý trong một đợt | Do ứng dụng quyết định |
| **Batch INSERT/UPDATE** | Gom nhiều thay đổi vào một lần gửi/transaction | Liên quan đường ghi, không tương đương batch đọc |

### 4.1. Ba kích thước không nhất thiết bằng nhau

~~~text
Database/driver fetch window: 2.000 rows
Application batch buffer:       512 rows
Vector kernel:                    8 lanes / lượt
~~~

Các giá trị là ví dụ. Có thể:

- Fetch 2.000 row qua một round-trip.
- Lấp đầy 4 buffer xử lý, mỗi buffer 512 row.
- Với mỗi buffer, kernel có thể thao tác theo các vector lane và xử lý phần dư.

Không có yêu cầu “fetchSize = batch size = SIMD lane”. Chúng tối ưu những chi phí khác nhau.

### 4.2. Bounded memory là một điều kiện toàn pipeline

Ngay cả khi ứng dụng xử lý 512 row/lần, bộ nhớ vẫn có thể tăng vô hạn nếu:

- Driver tải trước toàn bộ ResultSet.
- Code lưu mọi batch vào một List lớn.
- Queue bất đồng bộ không giới hạn.
- Sink giữ mọi kết quả trước khi ghi.
- Persistence context hoặc cache vẫn tham chiếu đến tất cả entity.

**Bộ nhớ có giới hạn chỉ đúng khi mọi tầng thực tế có giới hạn và vòng đời rõ ràng.**

## 5. Mô hình pipeline row → batch → SoA

Thiết kế một pipeline:

~~~text
SQL projection
  enrollment_id, course_id, progress_percent
           |
           v
JDBC ResultSet (forward-only, fetch policy)
           |
           v
BatchReader: validate, decode
           |
           v
OwnedBatch (capacity B)
  enrollmentIds: long[B]
  courseIds:     long[B]
  progresses:    int[B]
  size:          0..B
           |
           v
Process batch
  filter / aggregate / transform
           |
           v
Publish/flush output, then reuse batch
~~~

### 5.1. Bốn bất biến của batch

1. **0 ≤ size ≤ capacity**.
2. Tại chỉ số i thuộc **[0, size)**, mọi cột mô tả **cùng row logic**.
3. Những giá trị từ **size** đến **capacity−1** không thuộc dữ liệu hợp lệ của batch hiện tại.
4. Buffer không được ghi đè hoặc trả về pool trước khi **mọi người đọc batch** đã hoàn tất.

Nếu một worker sắp xếp **progresses[]** riêng mà không áp cùng permutation cho courseIds và enrollmentIds, các cột trở nên lệch nhau dù tất cả index vẫn hợp lệ.

### 5.2. Vòng đời đơn giản nhất

~~~text
Allocate batch once
     |
     v
Fill B elements
     |
     v
Process synchronously
     |
     v
Reset logical size to zero
     |
     +--> Fill next batch
     |
     v
Close JDBC resources at end
~~~

**Reset size không xóa những byte cũ**. Vì vậy consumer chỉ được đọc **[0, size)**; nếu có yêu cầu xóa dữ liệu nhạy cảm khỏi bộ nhớ, cần chính sách clearing riêng.

### 5.3. Đọc dữ liệu nhiều cột theo SoA

Lưu liên tục mỗi cột có thể giúp:

- Kernel chỉ đọc progress khi điều kiện không cần ID.
- Giảm object per-row trong ứng dụng.
- Tận dụng locality và xử lý số liệu theo lô.
- Tách thông tin nóng khỏi dữ liệu lạnh như notes, avatar URL hoặc object relations.

**SoA không tự làm database query nhanh.** Vẫn phải tối ưu truy vấn nguồn, index, network round-trip và lượng byte được chuyển.

## 6. Ví dụ Java 17: đọc JDBC theo luồng và xử lý trong batch giới hạn

Ví dụ sau dùng **Java 17 + JDBC** với một **DataSource** đã được cấu hình bởi ứng dụng. Nó không yêu cầu tạo entity ORM. Runtime cần **JDBC driver tương thích** với database và thiết lập connection phù hợp.

Giả định dữ liệu:

~~~text
enrollments(
  tenant_id         VARCHAR/TEXT NOT NULL,
  enrollment_id     BIGINT NOT NULL,
  course_id         BIGINT NOT NULL,
  progress_percent  INTEGER/SMALLINT NOT NULL
)

Trong phạm vi tenant, enrollment_id là duy nhất.
progress_percent thuộc [0, 100].
~~~

Với yêu cầu thống kê học viên có tiến độ dưới 40%, ta chọn ba cột, **không SELECT \*** và không join Student/Course nếu chưa cần.

### 6.1. Một lớp chứa toàn bộ phần reader và batch

Tệp **EnrollmentBatchReader.java**:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class EnrollmentBatchReader {
    private static final int BATCH_SIZE = 2_048;

    private static final String SQL = """
        SELECT enrollment_id, course_id, progress_percent
        FROM enrollments
        WHERE tenant_id = ? AND enrollment_id > ?
        ORDER BY enrollment_id ASC
        """;

    private static final class Batch {
        final long[] enrollmentIds;
        final long[] courseIds;
        final int[] progresses;
        int size;

        Batch(int capacity) {
            enrollmentIds = new long[capacity];
            courseIds = new long[capacity];
            progresses = new int[capacity];
        }

        boolean isFull() {
            return size == progresses.length;
        }

        void add(long enrollmentId, long courseId, int progress) {
            if (isFull()) {
                throw new IllegalStateException("Batch đã đầy");
            }
            enrollmentIds[size] = enrollmentId;
            courseIds[size] = courseId;
            progresses[size] = progress;
            size++;
        }

        void reset() {
            size = 0;
        }
    }

    private static final class Accumulator {
        long rows;
        long sumProgress;
        long behindCount;

        void accept(Batch batch) {
            for (int i = 0; i < batch.size; i++) {
                int progress = batch.progresses[i];
                rows = Math.addExact(rows, 1L);
                sumProgress = Math.addExact(sumProgress, progress);
                if (progress < 40) {
                    behindCount = Math.addExact(behindCount, 1L);
                }
            }
        }
    }

    public record Summary(
        long rows,
        long sumProgress,
        long behindCount
    ) {
        public double average() {
            return rows == 0 ? Double.NaN : (double) sumProgress / rows;
        }
    }

    public static Summary summarize(
        DataSource dataSource,
        String tenantId,
        long afterIdExclusive
    ) throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId không hợp lệ");
        }

        Batch batch = new Batch(BATCH_SIZE);
        Accumulator accumulator = new Accumulator();
        long previousId = afterIdExclusive;

        try (Connection connection = dataSource.getConnection()) {
            // Với PostgreSQL JDBC, transaction + positive fetch size
            // là một điều kiện quan trọng để dùng cursor fetching.
            connection.setReadOnly(true);
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        SQL,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1, tenantId);
                    ps.setLong(2, afterIdExclusive);
                    ps.setFetchSize(BATCH_SIZE);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong(1);
                            if (rs.wasNull() || id <= previousId) {
                                throw new SQLException(
                                    "enrollment_id không hợp lệ/thứ tự sai"
                                );
                            }
                            long courseId = rs.getLong(2);
                            if (rs.wasNull()) {
                                throw new SQLException("course_id NULL");
                            }
                            int progress = rs.getInt(3);
                            if (rs.wasNull() ||
                                    progress < 0 || progress > 100) {
                                throw new SQLException(
                                    "progress_percent không hợp lệ"
                                );
                            }

                            batch.add(id, courseId, progress);
                            previousId = id;

                            if (batch.isFull()) {
                                accumulator.accept(batch);
                                batch.reset();
                            }
                        }
                    }
                }

                if (batch.size > 0) {
                    accumulator.accept(batch);
                    batch.reset();
                }

                connection.commit(); // Kết thúc read-only transaction.
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }

        return new Summary(
            accumulator.rows,
            accumulator.sumProgress,
            accumulator.behindCount
        );
    }
}
~~~

### 6.2. Ví dụ sử dụng

Ứng dụng truyền một **DataSource** đã được cấu hình:

~~~java
// dataSource do tầng cấu hình ứng dụng cung cấp.
EnrollmentBatchReader.Summary summary =
    EnrollmentBatchReader.summarize(
        dataSource, "T-01", 0L
    );

System.out.println("Rows: " + summary.rows());
System.out.println("Behind: " + summary.behindCount());
System.out.println("Average: " + summary.average());
~~~

Code này là **đoạn gọi tích hợp**, không phải một chương trình tự kết nối được database khi chưa có DataSource, driver, credentials và bảng nguồn. Lớp reader dùng API có trong Java 17, nhưng điều kiện sử dụng server-side cursor còn phụ thuộc **driver và database**.

### 6.3. Tại sao lại có ba mảng primitive?

**Batch** chỉ giữ:

~~~text
enrollmentIds[]  long[B]
courseIds[]      long[B]
progresses[]     int[B]
size             int
~~~

Không có **List<EnrollmentEntity>**, **Student proxy**, **Course proxy** hoặc một object riêng cho từng enrollment. Mỗi batch lấp đầy rồi được xử lý và reset.

Với **B = 2.048**, payload logic của ba cột khoảng:

\[
2048\times(8+8+4)=40\,960\ \text{byte}.
\]

Đây mới chỉ là tổng byte phần tử; còn có mảng header, alignment, các đối tượng JDBC và buffer của driver. **Không được suy từ 40.960 byte rằng toàn bộ tiến trình chỉ cần ngần ấy RAM**.

### 6.4. Kiểm tra null không được bỏ qua

JDBC **ResultSet.getInt/getLong** trả giá trị primitive; với SQL NULL, thường trả 0. Vì vậy sau mỗi lần lấy primitive, ví dụ gọi **rs.wasNull()** để phân biệt:

~~~text
progress_percent = 0     -> một tiến độ hợp lệ
progress_percent = NULL  -> vi phạm hợp đồng ví dụ
~~~

Với một column nullable, có thể dùng cột primitive **kèm validity bitmap** hoặc mô hình presence riêng. Không được để dữ liệu thiếu bị âm thầm biến thành 0.

### 6.5. Tại sao truy vấn có ORDER BY?

**ORDER BY enrollment_id ASC** tạo thứ tự cụ thể để:

- Dễ xác minh tiến độ và phát hiện ID lặp/không tăng trong một luồng trả kết quả.
- Cung cấp một khóa ổn định nếu sau này thiết kế checkpoint/keyset.
- Dễ đối soát giữa hai lần chạy trong cùng điều kiện dữ liệu.

Nếu không cần thứ tự, **ORDER BY có thể làm query đắt hơn**. Chỉ thêm khi nó phục vụ hợp đồng; hãy xem index và kế hoạch thực thi.

### 6.6. Ranh giới của ví dụ

Ví dụ cố ý chọn phép thống kê đơn giản để làm rõ vòng đời batch. Trong sản phẩm thật, **COUNT/AVG với filter** nên được thử đẩy xuống database:

~~~sql
SELECT COUNT(*) AS row_count,
       AVG(progress_percent) AS average_progress,
       COUNT(*) FILTER (WHERE progress_percent < 40) AS behind_count
FROM enrollments
WHERE tenant_id = ?;
~~~

Đây là cú pháp **PostgreSQL** do có **FILTER (WHERE ...)**. Database trả một row tổng hợp, thường giảm network và phần việc Java so với tải toàn bộ enrollment.

Chỉ cần nạp từng row vào Java khi có phép biến đổi đặc thù, mô hình xử lý độc lập, tích hợp nhiều dữ liệu hoặc yêu cầu mà pushdown không phục vụ tốt.

### 6.7. Tính toán nhiều course

Trong code, **courseIds[]** được nạp để minh họa dữ liệu phục vụ những kernel có phân nhóm; phép thống kê mẫu chưa dùng cột này. Ở production, nếu chỉ cần thống kê toàn tenant như code hiện tại, **nên bỏ course_id khỏi SELECT và khỏi Batch**. Nếu cần thống kê theo course, bổ sung một bước group/reduce theo course và đo số khóa nhóm còn sống.

Điều quan trọng là mỗi projection phải theo **truy vấn thật**, không tải “đề phòng” những cột chưa dùng.

## 7. JDBC fetchSize và server-side cursor: chính sách tùy driver

**PreparedStatement.setFetchSize(n)** là một hint về số row JDBC driver nên lấy mỗi lần tương tác với nguồn. Nó **không phải bảo đảm** rằng ResultSet luôn giữ tối đa n row trong RAM.

### 7.1. Với PostgreSQL JDBC

Trong cách dùng cursor fetching thông dụng với PostgreSQL JDBC, thường cần:

- Connection **không ở auto-commit mode**.
- ResultSet **TYPE_FORWARD_ONLY**.
- **fetchSize > 0**.
- Query và cách thực thi đáp ứng điều kiện driver cho cursor.

Ví dụ Java ở trên minh họa những điều kiện này. Driver có thể fetch theo từng nhóm trong khi vòng **rs.next()** cung cấp row một cách tuần tự.

**Chú ý:** giao dịch phải còn sống khi cursor được đọc. Giữ transaction dài có thể làm tốn tài nguyên DB và ảnh hưởng tới MVCC/vacuum trên PostgreSQL, đặc biệt nếu job chậm hoặc bị treo.

### 7.2. Không sao chép cấu hình sang mọi database

Driver JDBC của MySQL, Oracle, SQL Server hoặc các engine khác có cách stream/cursor, setting và hành vi mặc định khác nhau. Ví dụ một driver có thể cần property riêng hoặc mode cụ thể mới thực sự stream kết quả.

Để xác nhận:

1. Đọc tài liệu **đúng phiên bản JDBC driver** đang dùng.
2. Kiểm tra transaction/autocommit và fetch policy thực tế.
3. Đo **heap của client** trên tập lớn hơn RAM dự kiến.
4. Quan sát network round-trip và hoạt động server.
5. Kiểm tra xử lý cancel, timeout và close ResultSet.

Không ghi “fetchSize = 1000 nên ứng dụng không thể OOM” vào tài liệu thiết kế.

### 7.3. Cursor làm giảm tải RAM nhưng vẫn có chi phí

Server cursor có thể giữ tài nguyên/cursor state và một transaction đang mở. Nếu consumer Java xử lý một batch rất chậm, server có thể tiếp tục giữ tài nguyên cho một query dài.

Với tác vụ kéo dài hàng giờ hoặc cần checkpoint sau từng lô, **keyset paging với transaction ngắn** có thể vận hành tốt hơn cursor dài, dù phải gửi nhiều truy vấn.

### 7.4. setFetchSize không phải batch xử lý

~~~text
Driver fetches 1.000 rows
      |
      v
Ứng dụng gọi rs.next() từng row
      |
      v
BatchReader gom 256 row rồi gọi kernel
~~~

Một bên điều phối **I/O driver–DB**, bên kia điều phối **quyền sở hữu RAM và chi phí xử lý**. Tối ưu từng thông số riêng theo số đo.

## 8. Nạp theo trang: OFFSET và keyset khác nhau

Nếu muốn xử lý từng page và đóng transaction sau mỗi page, có hai cách quen thuộc.

### 8.1. LIMIT/OFFSET

~~~sql
SELECT enrollment_id, progress_percent
FROM enrollments
WHERE tenant_id = ?
ORDER BY enrollment_id
LIMIT 1000 OFFSET 200000;
~~~

Ưu điểm: dễ hiểu, dễ phân trang UI khi tập nhỏ. Nhược điểm:

- Engine có thể phải duyệt/bỏ qua một lượng lớn row trước offset, tùy plan.
- Khi dữ liệu bị thêm/xóa giữa các query, vị trí của row có thể dịch chuyển gây **trùng hoặc bỏ sót**.
- Offset không tự biểu diễn một checkpoint bền vững gắn với ID.

Không coi LIMIT/OFFSET là giải pháp mặc định cho backfill hàng chục triệu row.

### 8.2. Keyset/seek paging

Nếu **enrollment_id** là khóa ổn định và tăng theo thứ tự truy vấn:

~~~sql
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen_id
ORDER BY enrollment_id ASC
LIMIT :page_size;
~~~

Sau khi **đã xử lý và commit kết quả của page**, lưu **last_seen_id**. Page sau chỉ tìm row có ID lớn hơn.

Ưu điểm:

- Tránh phải quét/bỏ qua theo offset lớn khi có access path phù hợp.
- Dễ checkpoint theo khóa ổn định.
- Chia workload thành transaction ngắn hơn.

Nhưng **keyset không tự tạo snapshot nhất quán** nếu dữ liệu nguồn thay đổi giữa các page.

### 8.3. Thứ tự phải xác định hoàn toàn

Nếu sort theo một cột không duy nhất như **updated_at**, chỉ dùng:

~~~text
WHERE updated_at > :last_time
~~~

có thể bỏ sót nhiều row có cùng timestamp.

Có thể dùng khóa ghép:

~~~sql
SELECT enrollment_id, updated_at, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND (updated_at, enrollment_id) > (:last_time, :last_id)
ORDER BY updated_at ASC, enrollment_id ASC
LIMIT :page_size;
~~~

Đây là cú pháp tuple comparison được PostgreSQL hỗ trợ khi kiểu và toán tử phù hợp. Một index theo **(tenant_id, updated_at, enrollment_id)** là ứng viên cần xem plan.

Tuy nhiên, nếu **updated_at thay đổi giữa các page**, row có thể dịch chuyển qua cursor và gây lặp/bỏ sót. Khóa seek nên **bất biến trong phạm vi scan**, hoặc phải dùng snapshot/version có kiểm soát.

### 8.4. High-water mark không phải một snapshot đầy đủ

Một job có thể chụp **max(enrollment_id)** tại lúc bắt đầu, rồi chỉ duyệt:

~~~sql
WHERE enrollment_id > :last_id
  AND enrollment_id <= :upper_id
~~~

Cách này giới hạn dải khóa và tránh duyệt vô tận khi dữ liệu mới liên tục được thêm ở cuối. Nhưng nếu:

- Bản ghi mới có thể chèn ID thấp hơn upper_id.
- Một row trong dải bị xóa hoặc thay đổi.
- Một transaction ghi dữ liệu muộn nhưng dùng ID được cấp sớm.

thì high-water mark **không** đảm bảo ảnh chụp tại một thời điểm. Để cần snapshot nhất quán thực sự, phải sử dụng isolation/snapshot/CDC hoặc chiến lược version phù hợp.

### 8.5. Cursor và keyset: bảng lựa chọn

| Điều kiện | Cursor streaming | Keyset paging |
|---|---|---|
| Một query và một phạm vi đọc dài | Phù hợp nếu driver/DB hỗ trợ | Nhiều query riêng |
| RAM ứng dụng bounded | Có thể, nếu driver streaming thật | Có thể, nếu mỗi page được thả sau xử lý |
| Checkpoint sau từng nhóm | Khó hơn nếu giữ query/snapshot dài | Tự nhiên hơn theo khóa |
| Transaction ngắn | Không nếu cursor cần transaction mở lâu | Có thể dùng một transaction/page |
| Dữ liệu biến đổi giữa các page | Snapshot của một query tùy DB | Cần thiết kế chống lặp/bỏ sót |
| Dùng nhiều worker độc lập | Cần partition nguồn/cursor riêng | Có thể chia dải ID/key riêng |

**Chọn theo độ dài job, isolation, restartability và workload DB**, không chỉ theo API nào dễ viết nhất.

## 9. Độ phức tạp bộ nhớ của pipeline

Gọi:

- **N**: tổng số row nguồn.
- **B**: số row trong application batch.
- **F**: số row driver giữ trong cửa sổ fetch, nếu driver thực sự fetch theo cửa sổ.
- **P**: số batch được phép xử lý đồng thời.
- **R**: kích thước kết quả tổng hợp hoặc trạng thái sink còn sống.

Khi quản lý đúng, phần payload ứng dụng có thể xấp xỉ:

\[
M_{\mathrm{application\ buffers}}=O(P\times B\times\text{bytes/row}),
\]

cộng **R**, metadata và overhead thực tế. Driver có thể cần phần **O(F)** hoặc buffer riêng; không thể cam kết công thức đó nếu driver tải cả N row.

### 9.1. Bộ nhớ theo cột của ví dụ

Với 3 cột long, long, int và B = 2.048, payload logic khoảng 40 KiB. Nếu 8 worker đồng thời giữ mỗi người một batch, payload logic của các mảng ấy khoảng 320 KiB, **chưa kể tất cả overhead khác**.

Nếu mỗi worker lại giữ các object quan hệ hoặc ghi các batch vào danh sách vô hạn, giới hạn trên không còn ý nghĩa.

### 9.2. Không có bounded memory nếu kết quả tăng theo N

Một phép tính **trung bình** chỉ cần vài accumulator. Nhưng nếu yêu cầu:

~~~text
Trả tất cả enrollmentIds cho mọi row có progress < 40.
~~~

thì kết quả có thể lớn theo N. Nếu gom tất cả ID vào một List trước khi trả, bộ nhớ đích vẫn tăng theo số kết quả.

Giải pháp tùy hợp đồng:

- Stream kết quả ra file hoặc network có backpressure.
- Ghi vào database hoặc object storage theo chunk.
- Trả paging với cursor/keyset.
- Giới hạn top-k khi nghiệp vụ chỉ cần số ít.

Không thể “bảo đảm O(B)” cho toàn tác vụ khi chính hợp đồng đầu ra yêu cầu giữ O(N) kết quả trong RAM.

## 10. Pushdown: khi không nên nạp về Java chút nào

Các phép toán đơn giản trên dữ liệu quan hệ thường nên thử tính ở phía database.

### 10.1. Filter và projection

Không nên:

~~~sql
SELECT * FROM enrollments;
~~~

rồi tải tất cả về và kiểm tra tenantId tại Java. Nên thử:

~~~sql
SELECT enrollment_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND progress_percent < 40;
~~~

Lọc tenant trong SQL là yêu cầu đúng về phạm vi, nhưng **không thay thế authorization** của ứng dụng; phải kiểm tra người gọi được phép truy cập tenant đó.

### 10.2. Aggregate tại nguồn

Thay vì nạp một triệu giá trị chỉ để tính AVG:

~~~sql
SELECT course_id,
       COUNT(*) AS enrollment_count,
       AVG(progress_percent) AS average_progress
FROM enrollments
WHERE tenant_id = :tenant_id
GROUP BY course_id;
~~~

Database có thể tổ chức scan/index/aggregate hiệu quả hơn việc gửi toàn bộ row về ứng dụng, nhất là khi kết quả chỉ có vài course.

Không nhất thiết nhanh hơn trong mọi trường hợp: DB có thể đang chịu tải, có engine phân tích riêng hoặc có logic không thể biểu diễn bằng SQL. Cần benchmark.

### 10.3. Trường hợp Java kernel có lý do tồn tại

Ví dụ:

- Áp dụng mô hình dự đoán trên các cột số.
- Chuyển đổi định dạng dữ liệu đặc thù trước khi ghi file columnar.
- Dùng thư viện Java có thuật toán không có trong SQL.
- Tích hợp với nhiều nguồn ngoài database sau khi dữ liệu đã được chuẩn hóa.
- Xử lý batch theo luồng với yêu cầu backpressure riêng.

Khi đó, **projection + bounded batch + kernel** là đường đi rõ ràng hơn tải entity và thực thi domain method trên từng object.

## 11. Chọn cấu trúc dữ liệu của một lô

### 11.1. List của DTO immutable

~~~java
record ProgressRow(long enrollmentId, long courseId, int progress) {}

List<ProgressRow> batch = new ArrayList<>(2048);
~~~

Ưu điểm: hợp đồng rõ ràng, tên field, dễ kiểm thử và debug. Chi phí: tạo một DTO mỗi row và giữ các tham chiếu trong List. Với batch vừa phải, đây có thể là một lựa chọn **đủ tốt và dễ bảo trì**.

### 11.2. Primitive SoA

~~~java
final class ProgressBatch {
    final long[] enrollmentIds;
    final long[] courseIds;
    final int[] progresses;
    int size;

    ProgressBatch(int capacity) {
        enrollmentIds = new long[capacity];
        courseIds = new long[capacity];
        progresses = new int[capacity];
    }
}
~~~

Ưu điểm: dữ liệu số liên tục, ít object per-row, dễ đưa qua kernel lặp; có thể phù hợp xử lý batch/SIMD.

Đánh đổi:

- Cần tự giữ **size** và mapping từng cột.
- Thêm/xóa/hoán vị phải cập nhật mọi cột liên quan.
- Debug và code nghiệp vụ có thể khó hơn DTO.
- Một field nullable cần validity flag/bitmap hoặc biểu diễn riêng.

### 11.3. AoS với mảng record

~~~java
ProgressRow[] rows = new ProgressRow[2048];
~~~

Trong Java 17, mảng record vẫn chứa **tham chiếu tới record objects**, không phải một C struct array inline liên tiếp. Record làm mô hình rõ, nhưng **không tự biến thành SoA/primitive packed arrays**.

### 11.4. Dữ liệu chuỗi và metadata lạnh

Nếu một kernel chỉ xử lý progress, đừng đưa **displayName**, **notes**, **avatarUrl** vào batch. Thông tin hiển thị có thể được lookup theo ID khi cần, hoặc đặt trong projection lạnh riêng.

Một cột String lớn có thể làm tăng allocation, GC và băng thông; giá trị lợi ích phụ thuộc nhu cầu truy vấn thực tế.

### 11.5. Chọn bằng profiler

DTO projection thường là bước đầu đơn giản. Chỉ chuyển sang SoA tự quản lý khi:

- Tập đủ lớn và hot loop chạy thường xuyên.
- CPU profile cho thấy indirection/allocation đáng kể.
- Các kernel làm việc chủ yếu với vài cột primitive.
- Bài toán có các bất biến ID/size rõ và có bộ kiểm thử.

Không biến một báo cáo chạy mỗi tháng thành hệ thống buffer phức tạp nếu đường database mới là nút thắt.

## 12. Đồng thời và backpressure giữa reader với worker

Một pipeline có thể có một reader và nhiều worker:

~~~text
Database cursor / page reader
           |
           v
   Bounded queue, max Q batches
       /       |        \
      W0       W1        W2
       \       |        /
         durable sink
~~~

Nếu mỗi batch có B phần tử, queue cho phép Q batch và P worker mỗi người giữ một batch, số payload đang sống gần với **(Q+P) × B × bytesPerRow**, chưa tính driver/metadata/output.

### 12.1. Ai sở hữu batch?

Quy tắc có thể là:

1. Reader mượn một batch rỗng từ pool.
2. Reader ghi đúng **[0,size)**, kiểm tra hợp đồng.
3. Reader **chuyển quyền sử dụng** batch sang queue.
4. Worker nhận batch và trở thành borrower/owner tạm theo giao thức.
5. Worker công bố kết quả hoặc ghi sink.
6. Chỉ sau khi worker **hoàn tất thật** batch mới được trả về pool.

Reader **không được reset và ghi đè** ngay sau khi enqueue. Đó là lỗi use-after-return, có thể tạo kết quả ngẫu nhiên mà không có exception.

### 12.2. Backpressure

Nếu database reader tạo 10.000 row/giây nhưng sink chỉ tiêu thụ 4.000 row/giây, backlog tăng 6.000 row/giây nếu không điều tiết.

Giải pháp:

- Queue giới hạn số batch và tổng byte.
- Khi queue đầy, reader chờ hoặc giảm tốc, không tạo vô hạn batch mới.
- Với keyset, có thể tạm dừng giữa hai page và đóng transaction.
- Với server cursor, thời gian reader bị chặn có thể kéo dài transaction; cần đánh giá tác động DB.

### 12.3. Thứ tự và kết quả

Nếu worker chạy song song, batch sau có thể hoàn thành trước batch trước. Với phép cộng giao hoán trên số nguyên đủ độ rộng, điều đó có thể chấp nhận. Nhưng:

- Ghi file theo thứ tự row cần reorder/merge có thứ tự.
- Cập nhật cùng một account/student cần ownership theo khóa.
- Tính tổng dấu phẩy động theo thứ tự khác có thể làm thay đổi sai số.
- Checkpoint không được nhảy qua batch trước chưa commit.

**Tăng worker không thay thế hợp đồng thứ tự.**

### 12.4. Không đưa ResultSet sang thread khác tùy tiện

ResultSet, PreparedStatement và Connection có vòng đời và tính an toàn đa luồng riêng theo driver. Tránh để nhiều worker cùng gọi **rs.next()** hoặc đọc/đóng cùng một ResultSet mà không có hợp đồng hỗ trợ.

Thiết kế thường rõ hơn là **một reader sở hữu JDBC resources**, chuyển các batch dữ liệu đã copy sang worker. Thêm copy ở ranh giới có thể là đánh đổi tốt để có ownership minh bạch.

## 13. Transaction, snapshot và tính nhất quán

Đọc nhiều row không đồng nghĩa luôn đọc cùng một ảnh chụp dữ liệu.

### 13.1. Một query dài

Trong một số database MVCC, một SELECT có snapshot theo statement/transaction tùy isolation. Với cursor, cách mở và fetch có thể có quy tắc riêng của DB/driver.

Do vậy:

- Chọn isolation theo hợp đồng báo cáo.
- Hiểu query có thấy update vừa xảy ra không.
- Đo tác động của một transaction tồn tại lâu.
- Đảm bảo ResultSet/transaction được đóng ngay khi hoàn tất hoặc gặp lỗi.

**Không mô tả mọi database là có cùng ngữ nghĩa snapshot.**

### 13.2. Các page trong transaction riêng

Giả sử Page 1 đọc progress của S-01 ở 40%; giữa hai page S-01 được cập nhật thành 80%; Page 2 có thể nhìn phiên bản dữ liệu khác.

Với keyset theo ID bất biến, mỗi row có thể được duyệt đúng một lần trong các giả định phù hợp, nhưng **toàn báo cáo vẫn có thể phản ánh nhiều thời điểm**.

Nếu cần báo cáo tại một revision nhất quán:

- Dùng snapshot transaction có thể giữ được qua toàn tác vụ, cân nhắc ảnh hưởng DB.
- Sử dụng một immutable/exported snapshot hoặc analytical projection được công bố theo revision.
- Xác định cutoff/event sequence và đọc dữ liệu theo version.

Chọn giải pháp phù hợp SLA, không mặc định chấp nhận stale hoặc dùng transaction dài trong mọi trường hợp.

### 13.3. Đọc từ replica

Replica có thể có **replication lag**. Một báo cáo vừa ghi dữ liệu vào primary rồi đọc replica ngay có thể không thấy cập nhật.

Nếu yêu cầu read-your-writes hoặc tính nhất quán mạnh, phải chọn nguồn và cơ chế read phù hợp. Không để tính mới của dữ liệu là chi tiết ngầm định.

### 13.4. Kết quả từng batch chưa phải transaction toàn job

Giả sử đã ghi 100 batch ra nơi nhận nhưng batch 101 thất bại. Không có transaction tự động bao trùm cả job nếu sink đã commit từng batch.

Cần xác định:

- Cho phép partial success hay không?
- Kết quả được publish theo revision sau khi toàn bộ job hoàn tất không?
- Có thể replay batch mà không nhân đôi side effect không?
- Ai thu hồi bản kết quả dở hoặc mark nó FAILED?

Một **try-with-resources** giúp đóng JDBC resources, nhưng không tự rollback mọi side effect đã ghi ở hệ thống khác.

## 14. Checkpoint và khả năng tiếp tục sau lỗi

Đối với một job kéo dài, chỉ giới hạn RAM chưa đủ. Nếu chương trình bị dừng ở row thứ 8 triệu, hệ thống phải biết **đã commit điều gì** và **có thể bắt đầu lại từ đâu**.

### 14.1. Checkpoint phải gắn với kết quả đã bền vững

Giả sử một job xử lý các page theo enrollment ID:

~~~text
Page 1: IDs (0, 1000]       -> sink commit thành công
Page 2: IDs (1000, 2000]    -> sink commit thành công
Page 3: IDs (2000, 3000]    -> sink lỗi giữa chừng

Durable checkpoint = 2000
~~~

Không ghi checkpoint **3000** trước khi sink đã commit toàn bộ dữ liệu tương ứng. Nếu làm vậy, lần chạy lại có thể **bỏ qua những row chưa được xử lý xong**.

### 14.2. Quy tắc an toàn tối thiểu

Với một page:

1. Đọc các row trong phạm vi keyset.
2. Validate và biến đổi thành kết quả.
3. Ghi kết quả ra sink theo một khóa/idempotency policy ổn định.
4. Chờ xác nhận commit bền vững của sink.
5. **Chỉ sau đó** ghi checkpoint tới khóa cuối của page.

Nếu sink và checkpoint ở hai hệ thống khác nhau, vẫn có cửa sổ lỗi: sink commit xong nhưng checkpoint chưa kịp ghi. Khi retry, cùng page có thể được áp dụng lần nữa.

**Do đó checkpoint đúng không tự tạo exactly-once end-to-end.** Cần idempotent write, deduplication hoặc transaction/giao thức phù hợp.

### 14.3. Idempotency key

Một mẫu thiết kế:

~~~text
jobId + sourceVersion + enrollmentId
                     |
                     v
           unique output identity
~~~

Nếu job chạy lại với cùng idempotency key, sink có thể **upsert** hoặc phát hiện đã xử lý thay vì chèn một bản ghi thứ hai.

Tuy nhiên, cách này chỉ đúng khi dữ liệu đầu vào và phiên bản tính toán có ý nghĩa ổn định. Nếu progress đã đổi giữa hai lần chạy mà vẫn dùng cùng key, cần quyết định **giữ phiên bản cũ, cập nhật output hay tạo revision mới**.

### 14.4. Checkpoint theo thứ tự khi có nhiều worker

~~~text
Batch A: IDs 1–1000       [DONE]
Batch B: IDs 1001–2000    [RUNNING]
Batch C: IDs 2001–3000    [DONE]
~~~

Không được tự động đặt checkpoint = 3000 vì C hoàn thành. Nếu B lỗi, các row 1001–2000 sẽ bị bỏ qua ở lần resume. Với các batch có thứ tự, checkpoint phải là **ranh giới liên tiếp đã hoàn thành và commit**, hoặc hệ thống phải lưu trạng thái hoàn tất từng batch độc lập.

### 14.5. Nguồn thay đổi liên tục

Ngay cả khi checkpoint logic đúng, một page đọc sau có thể thấy dữ liệu mới hơn page trước. Nếu yêu cầu toàn bộ kết quả của **một snapshot**, phải xác định:

- Snapshot/cutoff/version đầu vào.
- Cơ chế đọc lại cùng snapshot khi retry.
- Vòng đời snapshot so với thời gian job.
- Cách giải quyết bản ghi được ghi trễ có ID nhỏ hơn checkpoint.

Với một nguồn thay đổi mạnh, **CDC, event sequence hoặc versioned snapshots** đôi khi phù hợp hơn việc cứ quét bảng và ghi max ID.

## 15. Bộ dữ liệu nạp vào RAM cần hợp đồng riêng

Một **ResultSet** chứa dữ liệu theo kiểu SQL, nhưng core xử lý cần những giá trị đã được chuẩn hóa.

### 15.1. Xác thực tại ranh giới nạp

Với từng row:

- ID có hợp lệ và duy nhất theo khóa nghiệp vụ không?
- Giá trị nullable được biểu diễn bằng gì?
- Progress có nằm trong 0–100 không?
- Timestamp thuộc timezone/unit nào?
- Số tiền có phải decimal cố định thay vì float không?
- Dữ liệu String có giới hạn độ dài hoặc nội dung hợp lệ không?

Sau khi nạp, kernel có thể giả định những **bất biến đã được kiểm tra**. Đừng lặp validation phức tạp giữa mỗi phép cộng nhỏ nếu một ranh giới tin cậy đã đảm bảo đủ.

### 15.2. Primitive và wrapper

~~~java
int[] progresses = new int[batchSize];
~~~

không cần một **Integer object cho mỗi phần tử**. Ngược lại:

~~~java
List<Integer> progresses = new ArrayList<>();
~~~

có thể lưu tham chiếu đến wrapper và phát sinh boxing/unboxing.

**Không được đồng nhất autoboxing với chắc chắn cấp phát object mới mỗi lần:** Integer cache và JIT escape analysis có thể thay đổi số cấp phát. Hãy đo allocation thực tế.

### 15.3. Mô hình nullable với validity bitmap

Nếu progress có thể thiếu, chỉ lưu **0** vào mảng int là sai khi 0 còn có nghĩa “chưa tiến bộ”.

Một cách biểu diễn:

~~~text
progress[]  int[B]       [0, 75, 0, 100, ...]
valid[]     boolean[B]   [T, T, F, T,   ...]
~~~

Giá trị ở vị trí 2 bị đánh dấu **không hợp lệ/chưa có**, trong khi vị trí 0 có progress 0 thật.

Có thể dùng **BitSet** để giảm byte validity ở tập lớn nếu điều đó có lợi. Bản thân BitSet vẫn là một đối tượng được cấp phát và có chi phí thao tác.

### 15.4. Đơn vị và schema evolution

Một trường có tên **duration** có thể được lưu bằng giây hoặc mili giây. Khi nạp vào batch, hãy chuẩn hóa về một đơn vị rõ:

~~~text
database duration_ms (BIGINT)
           |
           v
batch.durationMillis[] (long)
~~~

Nếu phiên bản schema cũ lưu giây, adapter cũ phải chuyển bằng quy tắc kiểm tra overflow; không để kernel tự đoán đơn vị theo giá trị.

### 15.5. Dữ liệu đầu vào bất biến trong pha

Khi một batch được chuyển cho kernel, reader không nên sửa nó cho đến khi kernel xong. Nếu kernel viết output:

~~~text
InputBatch (read-only trong pha)
              |
              v
        Transform kernel
              |
              v
OutputBatch (owner riêng, chỉ ghi các vùng được giao)
~~~

Cách này dễ kiểm thử hơn việc hai task cùng sửa một mảng mà chưa có quy tắc ownership.

## 16. Lựa chọn kết hợp ORM, JDBC và projection

Một nhóm không phải chọn “hoặc mọi thứ là JPA, hoặc toàn bộ code chuyển sang SQL thủ công”.

### 16.1. Ba tầng có thể cùng tồn tại

~~~text
Domain command path:
  JPA/Hibernate entities -> validate business rules -> transactional write

Read-model path:
  JPA DTO projections / JdbcTemplate -> API DTO

Data-processing path:
  JDBC cursor / keyset pages -> primitive batches -> pure kernels
~~~

Mỗi tầng có ranh giới riêng và chia sẻ **mô hình logic, ID và hợp đồng dữ liệu**, không bắt buộc chia sẻ representation vật lý.

### 16.2. Khi JPA DTO projection là đủ

Thường đáng thử khi:

- Dataset một lần đọc không quá lớn.
- Cần một số scalar và muốn giữ syntax JPQL.
- Đã có infrastructure JPA, query plan phù hợp.
- Việc tạo DTO không nằm trong hot path nặng.

Nên xác nhận SQL được generate, số query, managed-state behavior và batch/stream semantics thực tế.

### 16.3. Khi JDBC projection đáng thử

- Đọc một tập lớn và chỉ vài cột.
- Muốn kiểm soát chính xác SELECT, ORDER BY, fetchSize hoặc cursor.
- Muốn giải mã trực tiếp sang primitive arrays/columnar buffers.
- Không cần lifecycle hooks hoặc association mapping cho từng row.

Đánh đổi: phải tự quản lý SQL, mapping, null, transaction, error handling và migration compatibility.

### 16.4. JdbcTemplate và RowMapper

Trong dự án dùng Spring JDBC, **JdbcTemplate** có thể quản lý một phần vòng đời Connection/Statement và hỗ trợ mapping từng row. Nhưng:

- Nếu callback bỏ mọi row vào một **List** lớn, bộ nhớ vẫn tăng theo N.
- Nếu code gọi API trả một danh sách hoàn chỉnh, nó chưa chắc bounded.
- Cần xem chính sách fetch/driver/transaction như khi dùng JDBC trực tiếp.
- RowMapper tạo DTO từng row có chi phí cấp phát; có thể đủ tốt nếu batch vừa phải.

**Framework không thể tự bảo đảm bounded memory nếu hợp đồng kết quả yêu cầu giữ toàn bộ dataset.**

### 16.5. Khi giữ ORM entity là hợp lý

Ví dụ người dùng mở trang chỉnh sửa một enrollment, cần business invariant, optimistic locking, quan hệ Course và transaction nhỏ. ORM entity có thể giúp giảm code thủ công và giữ tính đúng đắn.

**Data-Oriented Programming không phải lệnh cấm ORM**, mà là lựa chọn biểu diễn theo phép xử lý.

## 17. Index và query plan phải hỗ trợ batch reader

Chỉ tối ưu Java không đủ nếu database phải quét hàng tỷ bản ghi để trả một page nhỏ.

### 17.1. Index theo access path

Query:

~~~sql
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen
ORDER BY enrollment_id
LIMIT :page_size;
~~~

Một index **(tenant_id, enrollment_id)** là ứng viên hợp lý để tìm các row trong một tenant theo khoảng ID. Nếu dùng PostgreSQL và workload phù hợp, có thể cân nhắc bao phủ cột chiếu bằng **INCLUDE**:

~~~sql
-- Ví dụ PostgreSQL, không phải DDL bắt buộc.
CREATE INDEX enrollments_tenant_id_seek_idx
ON enrollments (tenant_id, enrollment_id)
INCLUDE (course_id, progress_percent);
~~~

Nhưng một index mới phải được đánh giá với primary key/index hiện có. Nếu đã có index phù hợp, thêm index tương tự có thể lãng phí storage và tăng write amplification.

### 17.2. Kiểm tra kế hoạch thực thi

Với PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT enrollment_id, course_id, progress_percent
FROM enrollments
WHERE tenant_id = :tenant_id
  AND enrollment_id > :last_seen
ORDER BY enrollment_id
LIMIT 2048;
~~~

**EXPLAIN ANALYZE thực thi SELECT thật.** Khi đo câu lệnh có side effect, phải thận trọng vì EXPLAIN ANALYZE cũng có thể chạy hành động ghi.

Xem:

- Rows estimated vs actual.
- Index scan, sequential scan, sort, loops.
- Buffer hit/read và I/O nếu có.
- Thời gian lập kế hoạch và thực thi.
- Số row được filter, số row được trả.

### 17.3. Không index từng cột một cách máy móc

Một hệ thống có nhiều index sẽ tăng chi phí INSERT/UPDATE/DELETE. Khi batch reader chỉ chạy mỗi đêm nhưng OLTP cập nhật liên tục, một index lớn mới có thể làm write latency tăng nhiều hơn lợi ích báo cáo.

Có thể cân nhắc export/analytical projection riêng nếu workload phân tích rất khác workload giao dịch.

### 17.4. Lựa chọn sort theo khóa tăng

Nếu enrollment_id là BIGINT nhưng được tạo ngẫu nhiên, vẫn có thể keyset theo thứ tự số, nhưng locality và pattern chèn sẽ khác ID tuần tự. Nếu muốn tăng locality theo tenant/time, cần đo index/page behavior trên dữ liệu thực.

Không đổi định danh nghiệp vụ chỉ vì muốn một thứ tự vật lý đẹp. Có thể dùng một khóa scan phụ có ràng buộc/version phù hợp.

## 18. Xử lý dữ liệu theo lô từ file không có ORM

Nguồn dữ liệu không nhất thiết là database. Pipeline tương tự có thể đọc từ file:

~~~text
CSV/JSON Lines/Parquet/Arrow
             |
             v
       Reader/Decoder
             |
             v
      Bounded batches
             |
             v
  Validate -> SoA -> kernel -> sink
~~~

### 18.1. CSV/JSON Lines

Với CSV hay JSON Lines, có thể stream record thay vì đọc cả file vào RAM:

- Có giới hạn kích thước một row/document.
- Dùng parser có chính sách encoding/escaping rõ.
- Xác thực schema, null và data type.
- Đưa vào chunk rồi giải phóng dữ liệu sau khi xử lý.

Một line JSON bất thường dài hàng gigabyte vẫn có thể gây OOM nếu decoder tải nguyên line. **Bounded row count không thay thế bounded row bytes**.

### 18.2. Parquet

Parquet lưu trữ theo cột và row group. Một reader có thể chọn chỉ những cột cần và đọc theo row group/batch, tận dụng compression và một số metadata pruning.

Nhưng reader, schema evolution, dictionary, decompression buffer và lifetime cần được đo. File Parquet không tự tạo transaction hay snapshot nhất quán cho một tập file thay đổi đồng thời.

### 18.3. Arrow

Arrow có các layout cột hữu ích khi trao đổi batch giữa hệ thống phân tích. Dữ liệu primitive/validity buffer có thể phù hợp với kernel xử lý theo cột.

**Arrow không tự bảo đảm zero-copy cho mọi đường dữ liệu**. Serialization, compression, endian conversion hoặc JVM/native boundary vẫn có thể cần copy.

Nếu dùng bộ nhớ ngoài heap hoặc pooled buffers, phải quản lý **reference counting/close/lease** theo API thực tế. Trả buffer về pool khi consumer còn đọc vẫn là lỗi vòng đời.

### 18.4. Không giữ cả file dưới dạng ORM-like graph

Một parser không cần biến một file hàng trăm triệu record thành hàng trăm triệu object có quan hệ trong một List. Nếu chỉ cần kiểm tra/biến đổi/lưu sang dạng khác, batch streaming phù hợp hơn.

## 19. Tính cục bộ, ECS và SIMD sau khi đã nạp batch

### 19.1. AoS và SoA

Một collection record:

~~~text
Row0: [id0 | course0 | progress0]
Row1: [id1 | course1 | progress1]
Row2: [id2 | course2 | progress2]
~~~

có thể thích hợp khi một phép xử lý cần toàn bộ row.

SoA:

~~~text
ids[]        [id0 id1 id2 ...]
courses[]    [c0  c1  c2  ...]
progress[]   [p0  p1  p2  ...]
~~~

có thể thuận lợi khi kernel chỉ duyệt **progress[]**, filter theo course hoặc vector hóa một phép toán đồng nhất.

### 19.2. ECS: component là một phép chọn dữ liệu

Trong ECS, MovementSystem chỉ cần entity có Position và Velocity; DamageSystem có thể cần Health. Tương tự một SELECT chỉ những cột cần, system nên chọn đúng component/chunk.

~~~text
Archetype Position + Velocity
  Chunk 0: position[] + velocity[]
  Chunk 1: position[] + velocity[]
~~~

Nếu nạp chunk từ storage:

- Giữ mapping Entity ID → vị trí/chunk nhất quán.
- Không để thêm/xóa component làm view cũ bị sử dụng sai.
- System đọc/ghi phải có ownership theo pha.
- Chỉ công bố chunk khi tất cả cột đã được nạp và validate.

### 19.3. SIMD sau khi dữ liệu đã được chuẩn hóa

Một phép xử lý vector trên int[]/float[] có thể áp dụng cho nhiều lane, rồi xử lý tail theo scalar hoặc mask. Nhưng SIMD cần:

- Layout phù hợp, dữ liệu liên tục.
- Cùng phép toán có thể áp dụng độc lập.
- Bảo đảm phạm vi và dữ liệu hợp lệ.
- Runtime/JDK/CPU hỗ trợ đường vector thực tế.

**Không có nghĩa nạp dữ liệu qua JDBC sẽ tự động SIMD.** Phần nạp, parse và chuyển layout có thể tốn nhiều hơn kernel.

### 19.4. Không lưu mọi batch nếu phép tính chỉ cần một scalar

Nếu kernel có thể đưa dữ liệu vào accumulator rồi bỏ batch, peak memory có thể thấp. Với kết quả cần sắp xếp toàn bộ theo progress, có thể phải dùng:

- Top-k heap nếu chỉ cần k phần tử tốt nhất.
- External merge sort nếu cần sắp xếp toàn tập vượt RAM.
- SQL ORDER BY hoặc engine phân tích nếu phù hợp.

Chọn thuật toán theo **đầu ra và giới hạn dữ liệu**, không tự gom mọi row vào một List chỉ để sort.

## 20. Lỗi, timeout, cleanup và tài nguyên database

Một reader chạy hàng giờ có thể gặp:

- SQL timeout/network reset.
- Driver lỗi khi lấy page tiếp theo.
- Progress sai schema hoặc NULL bất ngờ.
- Sink hết dung lượng.
- Job bị hủy/shutdown.
- Database restart hoặc failover.
- Nguồn thay đổi trong lúc quét.

### 20.1. Try-with-resources

Trong Java, dùng:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    // Đọc rồi xử lý theo batch.
}
~~~

để đóng resources khi thoát scope, kể cả khi có exception. Với SQL có tham số, phải **bind parameters trước khi executeQuery**, như ví dụ đầy đủ ở phần 6; đoạn trên chỉ minh họa cấu trúc đóng resource cho query không có parameter.

### 20.2. Timeout

**Statement.setQueryTimeout(seconds)** có thể đặt giới hạn thời gian thực thi theo JDBC, nhưng cách driver/DB thực thi cancel/timeout có thể khác. Cần kiểm tra:

- Network/socket timeout.
- Transaction timeout.
- Giới hạn của database.
- Cancellation trên luồng đang xử lý.
- Cleanup connection/cursor khi timeout.

Đừng coi query timeout là bảo đảm sink đã rollback hoặc tất cả worker tự dừng.

### 20.3. Connection pool

Một cursor dài chiếm một connection trong pool. Nếu mở 50 job cursor nhưng pool chỉ có 20 connection, các API tương tác có thể bị chờ.

Cần **ngân sách connection** cho batch jobs, hạn mức đồng thời và giám sát. Với workload nhiều page có thể dùng transaction ngắn, nhưng phải cân nhắc chi phí tạo query và tính nhất quán giữa page.

### 20.4. Không mask exception gốc

Khi rollback/close cũng lỗi, nên giữ nguyên nguyên nhân ban đầu và ghi thêm lỗi cleanup ở dạng suppressed/log phù hợp. Trong code ở phần 6, rollback error được thêm bằng **addSuppressed**.

Với hệ thống thật, cần thêm logging có ngữ cảnh **job ID, tenant, page/cursor**, nhưng tránh ghi payload nhạy cảm hoặc credentials vào log.

### 20.5. Quản lý pool sau khi trả connection

Nếu dùng DataSource có connection pool, một connection **close()** thường trả lại pool chứ không nhất thiết đóng socket vật lý ngay. Pool có thể chịu trách nhiệm reset readOnly, autoCommit, isolation hoặc session state.

Phải hiểu hợp đồng của pool, không giả định mọi library tự khôi phục trạng thái chính xác nếu có thao tác session tùy chỉnh.

## 21. An toàn dữ liệu và quyền truy cập

Nạp dữ liệu theo batch thường chạm nhiều row hơn một API thông thường, nên sai sót về phạm vi có thể gây hậu quả lớn.

### 21.1. Tenant scoping

Một job cho tenant T-01 **không được** bỏ điều kiện tenant để “đọc nhanh hơn”, trừ khi là tác vụ toàn hệ thống có quyền riêng được kiểm soát.

Tách:

- **Authentication/authorization:** ai được phép đọc dữ liệu nào?
- **SQL filter:** giới hạn kết quả đúng phạm vi.
- **Audit:** ai đã chạy job, vào thời điểm nào, trên nguồn nào?

Không xem câu **WHERE tenant_id = ?** là thay thế toàn bộ authorization.

### 21.2. PreparedStatement và SQL injection

Giá trị tenantId, lastId hoặc các filter cần bind bằng parameter, thay vì nối chuỗi SQL từ input tùy ý.

Tên bảng/cột thường không thể bind như value parameter; nếu cần dynamic identifier, phải dùng allowlist và quoting đúng theo database.

### 21.3. Chỉ tải trường cần

Nếu báo cáo chỉ xử lý progress, tránh SELECT **name, email, notes, personal_metadata**. Ngoài hiệu năng, điều này giảm phạm vi dữ liệu nhạy cảm đi qua RAM, log, file tạm hoặc sink.

### 21.4. Buffer và dữ liệu nhạy cảm

**batch.reset()** thay size chứ không xóa nội dung cũ. Trong cùng JVM, bộ nhớ có thể được tái sử dụng. Nếu chính sách bảo mật yêu cầu làm sạch dữ liệu nhạy cảm, phải thiết kế clearing/zeroization phù hợp và hiểu giới hạn của JVM/GC.

Không dùng những lời hứa tuyệt đối như “zeroize mảng Java bảo đảm không còn bất kỳ bản sao nào trong process”; compiler, driver và serialization có thể đã tạo bản sao.

## 22. Kiểm thử tính đúng đắn của batch reader

Trước khi benchmark, nên có bộ kiểm thử theo ranh giới và bất biến.

### 22.1. Kích thước tập

- **0 row:** batch không được xử lý sai; Summary.rows = 0.
- **1 row:** kiểm tra ánh xạ ID và progress.
- **B−1 row:** xử lý phần dư khi cursor kết thúc.
- **B row:** xử lý đúng một batch đầy.
- **B+1 row:** một batch đầy và một batch dư.
- **2B row:** không bỏ sót khi chuyển batch.
- **N lớn:** bộ nhớ ứng dụng không tăng tuyến tính theo N nếu pipeline được cấu hình bounded.

### 22.2. Giá trị biên

- progress = **0** và **100** là hợp lệ.
- progress = **−1**, **101** phải bị từ chối theo hợp đồng ví dụ.
- SQL NULL ở primitive column phải được phát hiện bằng **wasNull**.
- ID hoặc course ID không hợp lệ phải dẫn đến lỗi rõ.
- Một row sai không được âm thầm biến thành progress 0.

### 22.3. Thứ tự và mapping

Giả sử row:

~~~text
id=10, course=2, progress=30
id=11, course=3, progress=90
~~~

Sau nạp:

~~~text
enrollmentIds[] = [10, 11]
courseIds[]     = [ 2,  3]
progresses[]    = [30, 90]
~~~

Kiểm tra rằng phần tử i ở mọi cột thuộc cùng row; xử lý batch kế tiếp không được đọc dữ liệu cũ ngoài **[0,size)**.

### 22.4. So kết quả với baseline

Một tập nhỏ nên có kết quả đã biết độc lập:

~~~text
progress: 0, 20, 39, 40, 100

rows = 5
sum = 199
behindCount (progress < 40) = 3
average = 39.8
~~~

Sau đó so Summary Java với một SQL aggregate tương ứng trên cùng snapshot. Nếu dữ liệu nguồn thay đổi giữa hai lần tính, so sánh có thể lệch vì thời điểm đọc, không chỉ vì bug thuật toán.

### 22.5. Lỗi và hủy job

Thử:

- SQL lỗi ở giữa ResultSet.
- Consumer ném exception sau batch đầu.
- Sink commit rồi checkpoint ghi thất bại.
- Timeout hoặc đóng connection khi đang fetch.
- Retry một page đã được sink xử lý.
- Hai worker hoàn thành batch đảo thứ tự.
- Nguồn cập nhật/xóa trong lúc keyset đang duyệt.

Kiểm tra tài nguyên đã được đóng và **không có checkpoint vượt quá phần kết quả đã commit**.

## 23. Benchmark: phân biệt cải thiện database, network và JVM

Một so sánh hợp lý có thể có bốn phương án:

| Phương án | Biểu diễn | Đường nạp | Điều đo |
|---|---|---|---|
| A | Managed ORM entities | Một query lớn hoặc cấu hình hiện tại | Baseline toàn hệ |
| B | JPA DTO projection | Chỉ những cột cần; paging/batch | Lợi ích bỏ entity hydration |
| C | JDBC DTO rows | Cursor/keyset, bounded | Lợi ích đường đọc trực tiếp |
| D | JDBC primitive SoA | Cursor/keyset, bounded + kernel | Lợi ích layout/ít per-row objects |

Nếu tác vụ chỉ yêu cầu aggregate mà database xử lý tốt, cần thêm:

| Phương án | Biểu diễn | Đường nạp | Điều đo |
|---|---|---|---|
| E | SQL aggregate | Một row hoặc số nhóm nhỏ | Giảm network và xử lý ứng dụng |

### 23.1. Một số chỉ số

| Chỉ số | Ý nghĩa |
|---|---|
| End-to-end duration | Bao gồm query, fetch, convert, kernel, sink, cleanup |
| Rows/s, bytes/s | Thông lượng thực tế theo workload |
| SQL queries/round-trips | Phát hiện N+1 hoặc fetch không tối ưu |
| Network bytes | Cột thừa và overhead serialization |
| Database CPU/I/O | Xem áp lực đẩy từ Java sang DB |
| Rows examined/returned | Chọn lọc/index có đúng không |
| Heap live / allocation rate | Áp lực object/GC của ứng dụng |
| GC pauses và p95/p99 | Ảnh hưởng tới độ trễ |
| Peak RSS/direct memory | Không bỏ qua bộ nhớ native/driver |
| Cursor/transaction age | Chi phí giữ tài nguyên lâu |
| Queue depth, batch age | Backpressure và tốc độ consumer |
| Sink lag/checkpoint | Khả năng phục hồi và freshness |

### 23.2. Giữ bài toán tương đương

Không được so một phương án đọc **toàn bộ entity và thực thi 10 nghiệp vụ** với phương án chỉ tính AVG rồi kết luận rằng “JDBC nhanh hơn ORM 100 lần”.

Muốn cô lập chi phí:

- Dùng cùng tập input và cùng điều kiện lọc.
- Cùng quy tắc null, range, snapshot và thứ tự nếu cần.
- Cùng cách công bố kết quả.
- Tách **nạp**, **biến đổi**, **ghi** nhưng vẫn đo tổng.
- Kiểm tra cache nóng/lạnh và trạng thái DB tương tự.

### 23.3. Warmup và phép đo JVM

JIT, GC, connection pool và DB buffer cache có thể làm lượt đầu khác lượt sau. Với microbenchmark có thể dùng **JMH**, nhưng benchmark JDBC cần cân nhắc load DB, transaction và network chứ không chỉ microbenchmark một phương thức Java.

Nếu thử nhiều batch size, không chỉ chọn thời gian trung bình nhỏ nhất; kiểm tra p95/p99, peak memory và độ dài transaction.

### 23.4. Lưới thử kích thước

Thử các giá trị minh họa:

~~~text
Application batch B: 256, 1.024, 4.096, 16.384 rows
JDBC fetchSize F:   256, 1.024, 4.096 rows
Concurrent workers: 1, 2, 4, 8
Dataset N:         10k, 1M, 20M rows
~~~

Không phải mọi tổ hợp đều hợp lệ hoặc đáng chạy; chọn theo RAM, CPU, DB và SLA. Các con số trên **không phải thông số tối ưu được khuyến nghị**, chỉ là ma trận thử nghiệm.

### 23.5. Đừng tối ưu quá mức trên số row

Một row có thể chứa 20 byte số hoặc 2 MiB JSON. Buffer 2.048 row trong hai trường hợp có nhu cầu bộ nhớ hoàn toàn khác nhau.

Giới hạn cả **row count** và **byte count** khi payload biến thiên. Với primitive batch cố định, kích thước payload dễ dự đoán hơn.

## 24. Bảng quyết định theo tình huống

| Tình huống | Cách nạp đáng thử | Lưu ý chính |
|---|---|---|
| API xem một enrollment | ORM entity hoặc DTO | Transaction, permission và domain logic |
| Danh sách 50 enrollment | DTO projection với LIMIT | Không tạo entity graph nếu không cần |
| 10 triệu row tính AVG | SQL aggregate | Đo DB load và độ mới |
| 10 triệu row dùng thuật toán Java đặc thù | JDBC cursor + bounded SoA | Fetch policy, transaction age, GC |
| Job chạy nhiều giờ cần resume | Keyset pages + durable checkpoint | Snapshot, idempotency, last committed key |
| Báo cáo theo tháng từ lịch sử lớn | Partitioned columnar files/analytical store | Schema evolution, late data và snapshots |
| Filter theo ID và update thường xuyên | Row-oriented/indexed OLTP source | Tránh giữ transaction phân tích quá lâu |
| Hot numeric kernel lặp nhiều lần | Primitive SoA/chunk, có thể SIMD | Không bỏ chi phí chuyển layout |
| Nhiều worker cùng đọc nguồn | Partition khóa/dải, bounded queues | Ownership, load skew, connection budget |
| Dữ liệu có null thật | Primitive + validity hoặc DTO nullable | Không dùng 0 thay null |
| Đầu ra rất lớn | Stream/paged sink | Không gom toàn bộ output trong RAM |
| Báo cáo cần snapshot nhất quán | Transaction snapshot hoặc immutable projection | Không dùng keyset rời rạc rồi tự nhận là cùng thời điểm |

## 25. Các sai lầm thường gặp

### 25.1. “setMaxResults(1000) nghĩa là đã xử lý được toàn bộ bảng”

Không. Nó giới hạn một query. Phải thiết kế paging/cursor và thứ tự ổn định để duyệt toàn tập.

### 25.2. “setFetchSize(1000) chắc chắn chỉ dùng 1000 row RAM”

Không. Đây là hint; driver và DB quyết định cách thực hiện. Cần kiểm tra behavior cụ thể và đo.

### 25.3. “Chỉ cần .stream() từ ORM là không giữ entity”

Không bảo đảm. Query result streaming và persistence context/driver buffer có thể giữ nhiều state tùy provider và cách dùng. Phải xác minh lifecycle và memory.

### 25.4. “Đổi ORM thành JDBC là tự nhanh”

Không. Query plan, network, index, schema, batch size và output vẫn quyết định tổng thời gian. JDBC thủ công có thể tốn công bảo trì mà không có lợi khi dataset nhỏ.

### 25.5. “Nạp tất cả row để tính tổng”

Không tối ưu khi database có thể dùng GROUP BY/AVG/COUNT hiệu quả. Thử pushdown trước.

### 25.6. “OFFSET lớn chỉ khác LIMIT một chút”

Không. OFFSET có thể phải bỏ qua nhiều row và gây kết quả trùng/bỏ sót khi dữ liệu thay đổi.

### 25.7. “Keyset tự bảo đảm ảnh chụp nhất quán”

Không. Nó cho phép seek theo khóa; giữa các page dữ liệu vẫn có thể bị cập nhật/xóa/chèn.

### 25.8. “Reset batch rồi worker vẫn có thể dùng bản cũ”

Không. Buffer được tái sử dụng sẽ ghi đè. Phải có completion/lease/copy và ownership rõ.

### 25.9. “ResultSet.getInt() = 0 nghĩa là row lưu 0”

Không nhất thiết. SQL NULL cũng có thể trả primitive 0; cần **wasNull()** để kiểm tra.

### 25.10. “Record DTO là packed struct”

Không trong Java 17. Mảng record chứa tham chiếu object; SoA primitive arrays là một layout khác.

### 25.11. “Batch size càng lớn càng tốt”

Không. Batch lớn tăng working set, độ trễ trước khi xử lý, memory peak và thời gian giữ tài nguyên. Batch quá nhỏ tăng round-trip và overhead.

### 25.12. “Nhiều worker là tăng tốc tuyến tính”

Không nếu DB, network, memory bandwidth hoặc sink đã bão hòa. Nhiều worker còn tăng số connection và contention.

### 25.13. “Checkpoint bằng last ID đã đọc là đủ”

Không. Phải căn cứ **ID cuối đã commit kết quả**, đặc biệt khi batch hoàn tất lệch thứ tự.

### 25.14. “Cột không dùng cũng nên SELECT đề phòng”

Không. Field thừa tăng I/O, network, parse và nguy cơ lộ dữ liệu. Chọn projection theo hợp đồng.

### 25.15. “Một lô xử lý thành công nghĩa là cả job nguyên tử”

Không. Các batch trước có thể đã ghi durable output. Cần chính sách partial success/transaction/idempotency.

## 26. Quy trình triển khai thực tế

1. **Ghi mục tiêu truy vấn:** filter, output, sort, join, aggregate và freshness/consistency.
2. **Xác định nguồn sự thật:** bảng/entity/file và ID logic ổn định.
3. **Thử pushdown:** tính toán được ở SQL hay analytical engine không?
4. **Xác định cột tối thiểu:** tránh SELECT * và quan hệ ORM không cần.
5. **Chọn access path:** index, partition, ORDER BY/keyset hoặc server cursor.
6. **Chọn strategy nạp:** DTO projection, JDBC streaming, keyset pages hay file columnar.
7. **Định nghĩa batch contract:** size/capacity, null flags, ID mapping, ownership, mutable scope.
8. **Chọn processing unit:** row, chunk, partition theo khóa hoặc toàn tập.
9. **Thiết kế memory budget:** batch bytes, fetch buffers, queue, workers, output.
10. **Thiết kế consistency:** transaction, snapshot/cutoff, replica lag, version.
11. **Thiết kế lỗi và resume:** checkpoint sau sink commit, idempotency, cleanup và rollback.
12. **Kiểm thử với tập nhỏ:** đúng số hàng, không trùng/bỏ sót, null/0, ranh giới B và keyset.
13. **Benchmark trên dữ liệu đại diện:** latency, throughput, DB load, network, heap, GC, RSS.
14. **Quan sát khi vận hành:** queue depth, batch age, query plan, transaction age, checkpoint lag.
15. **Giữ phương án đơn giản nhất đạt SLA:** đừng tạo tầng native/SoA phức tạp khi DTO projection đã đủ tốt.

Một kiến trúc bền vững thường giữ **ORM cho đường giao dịch cần domain behavior** và dùng **đường nạp dữ liệu chuyên biệt cho truy vấn/biến đổi khối lượng lớn**, với ranh giới rõ giữa hai bên.

## 27. Bài tập vận dụng

### Bài 1. Truy vấn thừa trường

Một job chỉ cần **student_id** và **progress_percent**, nhưng dùng SELECT * từ bảng có hơn 50 field.

**Câu hỏi:** Những chi phí không cần thiết nào có thể phát sinh?

**Gợi ý:** I/O, network bytes, deserialization, heap/GC và mở rộng phạm vi dữ liệu nhạy cảm.

### Bài 2. ORM hydration và lazy loading

Một vòng lặp tải 500.000 EnrollmentEntity rồi gọi **e.getCourse().getTitle()**.

**Câu hỏi:** Rủi ro gì nếu Course được lazy-load?

**Gợi ý:** Có thể xuất hiện N+1 truy vấn, tùy mapping/cache/provider. Cân nhắc projection/join chỉ cột cần hoặc batch fetch phù hợp.

### Bài 3. DTO có phải loại bỏ ORM hoàn toàn?

JPA query dùng constructor projection để trả ProgressRow thay vì EnrollmentEntity.

**Câu hỏi:** Nó loại bỏ được những chi phí nào, nhưng vẫn còn chi phí gì?

**Gợi ý:** Có thể tránh managed entity/association hydration, nhưng vẫn tạo DTO/List và chịu chi phí query, mapping, paging.

### Bài 4. Phân biệt fetchSize và batchSize

Driver fetch 1.024 row/lượt, Java kernel xử lý 256 row/lần.

**Câu hỏi:** Có phải thiết kế sai vì hai số khác nhau?

**Đáp án:** Không. Fetch size tối ưu I/O driver–DB, batch size tối ưu RAM/kernel. Phải đo hai tầng riêng.

### Bài 5. Tính payload buffer

Một batch 4.096 row, mỗi row có hai long và một int.

**Đáp án:** \(4096\times(8+8+4)=81.920\) byte payload logic, chưa tính header mảng, driver và metadata.

### Bài 6. Trường SQL NULL

Trong JDBC, **getInt("progress_percent")** trả 0.

**Câu hỏi:** Có chắc dữ liệu nguồn bằng 0 không?

**Đáp án:** Không. Kiểm tra **wasNull()** ngay sau khi getInt.

### Bài 7. Phần dư của batch

B = 1.024 và số row N = 2.050.

**Câu hỏi:** Có bao nhiêu batch và batch cuối size bao nhiêu?

**Đáp án:** Hai batch đầy (2.048 row) và một batch dư 2 row; tổng ba batch.

### Bài 8. Tại sao không đọc cả entity?

Một kernel chỉ cộng progress của mọi enrollment trong tenant.

**Câu hỏi:** Thử phương án nào trước khi viết JDBC loop?

**Gợi ý:** SQL SUM/COUNT/AVG pushdown, kiểm tra query plan và yêu cầu freshness.

### Bài 9. setFetchSize có bảo đảm không OOM?

Một ứng dụng gọi **setFetchSize(100)**, nhưng driver vẫn buffer toàn bộ kết quả.

**Câu hỏi:** Điều gì cần làm?

**Gợi ý:** Kiểm tra tài liệu driver/cấu hình cursor, memory profile, network và transaction; chuyển keyset paging nếu phù hợp.

### Bài 10. OFFSET và dữ liệu thay đổi

Page đầu đọc rows 1–100; một row mới được chèn ở đầu thứ tự trước khi page sau dùng OFFSET 100.

**Câu hỏi:** Có rủi ro gì?

**Gợi ý:** Row có thể dịch vị trí và bị đọc lại hoặc bỏ sót. Keyset theo khóa ổn định giảm một loại sai lệch nhưng không tự tạo snapshot.

### Bài 11. Khóa sort không duy nhất

Nhiều row có cùng **updated_at**. Job checkpoint chỉ timestamp.

**Câu hỏi:** Tại sao có thể mất row?

**Gợi ý:** Lần sau dùng updated_at > last_time bỏ những row còn lại cùng timestamp. Dùng khóa ghép và hiểu rủi ro khi updated_at thay đổi.

### Bài 12. High-water mark

Job lấy MAX(enrollment_id) lúc bắt đầu rồi keyset tới upper bound ấy.

**Câu hỏi:** Điều này có chứng minh các page là cùng snapshot không?

**Đáp án:** Không. Row cũ có thể được cập nhật/xóa và transaction có thể commit muộn với ID đã được cấp; cần snapshot/version nếu muốn ảnh chụp nhất quán.

### Bài 13. Bounded queue

Reader tạo 10.000 row/s, sink xử lý 4.000 row/s; queue không giới hạn.

**Câu hỏi:** Backlog tăng bao nhiêu trong 1 phút?

**Đáp án:** \( (10.000-4.000)\times60=360.000 \) row, giả sử tốc độ ổn định. Dùng bounded queue/backpressure.

### Bài 14. Use-after-return

Reader gửi một Batch tới worker, rồi gọi **batch.reset()** và ghi page kế tiếp ngay.

**Câu hỏi:** Lỗi gì?

**Gợi ý:** Worker có thể đọc byte đã bị ghi đè. Chuyển quyền sở hữu buffer, chờ completion, hoặc copy theo hợp đồng.

### Bài 15. Checkpoint vượt phần đã commit

Batch A (ID 1–1000) thành công, B (1001–2000) đang xử lý, C (2001–3000) thành công.

**Câu hỏi:** Có thể lưu checkpoint = 3000 không?

**Đáp án:** Không nếu resume theo một watermark liên tiếp. Chỉ tiến tới 1000 cho đến khi B commit; hoặc giữ trạng thái từng batch riêng.

### Bài 16. Exactly-once

Sink commit một page rồi process crash trước khi ghi checkpoint.

**Câu hỏi:** Điều gì xảy ra khi retry và cần cơ chế nào?

**Gợi ý:** Page có thể được áp dụng lần hai; dùng idempotency key, upsert/dedup hoặc giao thức transaction có bảo đảm phù hợp.

### Bài 17. SoA bị lệch

Một worker chỉ sort **progresses[]** nhưng không sort **enrollmentIds[]** và **courseIds[]** theo cùng permutation.

**Câu hỏi:** Bất biến nào bị phá vỡ?

**Gợi ý:** Những cột ở chỉ số i không còn mô tả cùng row.

### Bài 18. DTO hay SoA?

Một màn hình đọc 40 row để hiển thị đầy đủ. Một job xử lý 20 triệu số progress mỗi ngày.

**Câu hỏi:** Mỗi trường hợp đáng thử biểu diễn nào?

**Gợi ý:** Màn hình: DTO/ORM phù hợp; job lớn: aggregate tại DB hoặc bounded JDBC + primitive SoA nếu cần kernel Java.

### Bài 19. Connection pool

Ứng dụng có pool 16 connection nhưng chạy 16 cursor jobs kéo dài nhiều giờ.

**Câu hỏi:** Rủi ro vận hành?

**Gợi ý:** API tương tác không còn connection, transaction/DB resource giữ lâu. Giới hạn job concurrency hoặc cân nhắc keyset pages.

### Bài 20. Dữ liệu nhạy cảm

Một job chỉ tính tiến độ nhưng nạp **email**, **phone** và **notes** của mọi học viên.

**Câu hỏi:** Vì sao đây không chỉ là vấn đề hiệu năng?

**Gợi ý:** Mở rộng phạm vi dữ liệu nhạy cảm vào RAM/log/file tạm, tăng rủi ro quyền riêng tư. Chọn cột tối thiểu và kiểm soát tenant.

### Bài 21. Kiểm thử dữ liệu biên

Cho progress là 0, 20, 39, 40 và 100; behind được định nghĩa là **< 40**.

**Đáp án:** behindCount = 3, count = 5, sum = 199, average = 39,8.

### Bài 22. SQL aggregate và Java kernel

Một nhóm báo code JDBC nhanh hơn ORM 5 lần, nhưng chưa so với SQL GROUP BY.

**Câu hỏi:** Thiếu phép đo nào?

**Gợi ý:** So đường pushdown SQL aggregate với cùng hợp đồng, đồng thời đo DB load, transfer và tổng thời gian.

### Bài 23. Null bitmap

Một bảng có 15% progress là NULL, giá trị 0 là hợp lệ.

**Câu hỏi:** Cách biểu diễn primitive nào giữ được thông tin?

**Gợi ý:** int[] cùng boolean[]/BitSet validity, hoặc chọn DTO nullable khi số row nhỏ; xác định ngữ nghĩa thiếu.

### Bài 24. Snapshot vs freshness

Một báo cáo cần phản ánh chính xác dữ liệu tại thời điểm 00:00, nhưng job keyset lấy page từ 00:00 đến 01:00 khi nhiều row đang được sửa.

**Câu hỏi:** Tại sao khóa seek ổn định chưa đủ?

**Gợi ý:** Giá trị của row có thể đổi giữa các page; cần snapshot/version/cutoff phù hợp.

### Bài 25. Kế hoạch benchmark

Bạn chuyển từ **List<EnrollmentEntity>** sang **JDBC → SoA**, nhưng chỉ đo thời gian phép cộng trên mảng.

**Câu hỏi:** Còn phải đo gì?

**Gợi ý:** Query plan, number of statements/N+1, fetch/network, mapping, allocation, GC, transaction age, sink, checkpoint và end-to-end latency.

### Bài 26. Một nguồn sự thật

Job cập nhật một materialized report, nhưng một dịch vụ khác cũng sửa report bằng logic riêng.

**Câu hỏi:** Rủi ro và thiết kế phù hợp?

**Gợi ý:** Projection mâu thuẫn; chọn một source of truth, một quy tắc dẫn xuất, version/idempotency và khả năng rebuild.

## Tổng kết

**Nạp dữ liệu vào bộ nhớ theo lô mà không phụ thuộc toàn bộ mô hình ORM** nghĩa là giữ ranh giới rõ giữa **dữ liệu nguồn, đường truy vấn và biểu diễn dùng để tính toán**. ORM rất hữu ích cho nhiều nghiệp vụ giao dịch, nhưng quét lượng lớn dữ liệu thường chỉ cần một projection các cột liên quan, một đường đọc có giới hạn và những batch mà ứng dụng thật sự sở hữu.

Để pipeline đúng và ổn định, phải phân biệt **JDBC fetch size, server cursor, LIMIT/OFFSET, keyset pagination và processing batch**. Fetch size không tự bảo đảm bounded memory; keyset không tự tạo snapshot; nhiều worker không tự giữ thứ tự; checkpoint chỉ an toàn khi dựa trên kết quả đã commit và retry có idempotency phù hợp. Dữ liệu được nạp phải giữ bất biến về **ID, row alignment, null, range, ownership và thời điểm công bố**.

Trong **DATA_ORIENTED_PROGRAMMING**, hãy thử **lọc/aggregate tại nguồn** trước, sau đó dùng DTO hoặc SoA/primitive arrays theo chunk nếu cần xử lý riêng trong Java. Tách hot/cold data, batch, ECS và SIMD dựa trên workload, nhưng luôn đo cả truy vấn, network, chuyển layout, GC, sink và snapshot. **Chọn đường đọc nhỏ nhất đáp ứng đúng hợp đồng; xử lý từng lô có giới hạn, giải phóng đúng vòng đời và chỉ tối ưu khi dữ liệu đo trên hệ thống thật xác nhận lợi ích.**
