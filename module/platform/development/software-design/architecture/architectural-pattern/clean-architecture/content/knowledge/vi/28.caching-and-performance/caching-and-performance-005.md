# Tối ưu projection, truy vấn theo lô và phân trang mà vẫn giữ ranh giới rõ ràng

## 1. Bài toán đọc dữ liệu trong ứng dụng nhiều tầng

Một màn hình tiến độ học tập cần hiển thị tên khóa học, trạng thái, ngày cập nhật và lần đánh giá gần nhất. Mỗi học viên có thể có hàng nghìn bản ghi. Nếu use case tải toàn bộ entity rồi mới lọc, sắp xếp và cắt trang trong bộ nhớ, ứng dụng đọc quá nhiều dữ liệu. Nếu adapter gọi repository riêng cho từng dòng để lấy lần đánh giá, số truy vấn tăng theo số bản ghi (N+1). Nếu trả thẳng JPA entity hoặc kiểu phân trang của framework ra API, ranh giới Clean Architecture bị rò rỉ.

Ba kỹ thuật thường phối hợp:

- **Projection:** chỉ đọc những trường cần cho một màn hình hoặc báo cáo.
- **Batch query:** tải dữ liệu liên quan cho một nhóm ID trong một vài truy vấn thay vì một truy vấn cho mỗi dòng.
- **Pagination:** giới hạn số bản ghi trả về và xác định vị trí đọc tiếp theo.

Tối ưu hiệu năng không có nghĩa đưa SQL hoặc ORM vào use case. Application định nghĩa dữ liệu và hành vi đọc mà sản phẩm cần; persistence adapter chọn projection, join, batch, index và chiến lược phân trang phù hợp.

## 2. Giữ ranh giới đọc theo Dependency Rule

Một luồng đọc có thể đi như sau:

```mermaid
flowchart LR
    UI["UI / HTTP request"] --> H["HTTP adapter"]
    H --> IP["SearchProgress input port"]
    IP --> UC["SearchProgress use case"]
    UC --> OP["ProgressReader output port"]
    OP --> DB["SQL / ORM adapter"]
    DB --> OP
    OP --> UC
    UC --> H
    H --> UI
```

Application sở hữu input port, output port, query model và result model. Adapter bên ngoài hiện thực output port bằng JDBC, JPA, document store hoặc dịch vụ tìm kiếm. HTTP adapter chuyển query parameters thành kiểu application và chuyển result thành response DTO.

Use case không nên nhận:

- JPA entity, Hibernate proxy hoặc lazy collection.
- Spring Data Page, Pageable, Sort hay Specification.
- HttpServletRequest, framework response hoặc query parameter map.
- SQL string, tên cột tùy ý hoặc đối tượng connection.

Các kiểu đó mô tả công nghệ triển khai. Hợp đồng application phải mô tả ý nghĩa truy vấn độc lập với công nghệ.

## 3. Projection là read model có chủ đích

Projection là một cấu trúc chỉ chứa dữ liệu cần cho một nhu cầu đọc. Nó không nhất thiết là domain entity và không nên được dùng như aggregate để cập nhật.

Một projection chuyên biệt cho màn hình không đồng nghĩa phải triển khai toàn bộ CQRS hoặc event sourcing. Có thể giữ một domain model ghi và một vài read projection tối ưu trong cùng ứng dụng; chỉ tách read store khi quy mô và yêu cầu vận hành chứng minh lợi ích.

Ví dụ màn hình danh sách chỉ cần:

| Trường | Nguồn | Dùng để |
| --- | --- | --- |
| progressId | StudyProgress | Định danh dòng và tie-breaker |
| courseTitle | Course | Hiển thị tên khóa học |
| status | StudyProgress | Hiển thị trạng thái |
| updatedAt | StudyProgress | Hiển thị thời điểm cập nhật |
| latestScore | AssessmentAttempt | Hiển thị kết quả gần nhất |

Không cần tải toàn bộ Course, Learner, mọi AssessmentAttempt hoặc lịch sử sự kiện nếu màn hình không dùng chúng. Giảm cột và quan hệ được tải giúp giảm I/O, cấp phát object và nguy cơ kích hoạt lazy loading ngoài ý muốn.

### 3.1. Query model và projection do application sở hữu

```java
// application/progress/ProgressSummary.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Optional;

public record ProgressSummary(
        String progressId,
        String courseId,
        String courseTitle,
        ProgressStatus status,
        Instant updatedAt,
        Optional<BigDecimal> latestScore) {
    public ProgressSummary {
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);
        latestScore = latestScore == null ? Optional.empty() : latestScore;
    }
}
```

```java
// application/progress/ProgressStatus.java
package vn.edu.learning.progress.application;

public enum ProgressStatus {
    NOT_STARTED,
    IN_PROGRESS,
    COMPLETED
}
```

```java
// application/progress/ProgressSearchQuery.java
package vn.edu.learning.progress.application;

import java.util.Optional;

public record ProgressSearchQuery(
        String learnerId,
        Optional<String> courseId,
        Optional<ProgressStatus> status,
        int pageIndex,
        int pageSize,
        ProgressSort sort) {
    public ProgressSearchQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        courseId = courseId == null ? Optional.empty() : courseId;
        status = status == null ? Optional.empty() : status;
        if (pageIndex < 0) {
            throw new IllegalArgumentException("pageIndex must be >= 0");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
        if (sort == null) {
            sort = ProgressSort.UPDATED_DESC;
        }
    }
}
```

```java
// application/progress/ProgressSort.java
package vn.edu.learning.progress.application;

public enum ProgressSort {
    UPDATED_DESC,
    UPDATED_ASC,
    COURSE_TITLE_ASC
}
```

Query model chỉ cho phép các cách sắp xếp đã được hỗ trợ. Không nhận tên cột hoặc biểu thức SQL từ client. Projection có thể thay đổi theo nhu cầu màn hình mà không buộc domain entity phải chứa mọi trường trình bày.

### 3.2. Input port, output port và result

```java
// application/progress/PageResult.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.OptionalLong;

public record PageResult<T>(
        List<T> items,
        int pageIndex,
        int pageSize,
        boolean hasNext,
        OptionalLong totalElements) {
    public PageResult {
        items = List.copyOf(items);
        totalElements = totalElements == null
                ? OptionalLong.empty() : totalElements;
        if (pageIndex < 0 || pageSize < 1 || items.size() > pageSize) {
            throw new IllegalArgumentException("Invalid page result");
        }
        if (totalElements.isPresent() && totalElements.getAsLong() < 0) {
            throw new IllegalArgumentException("Negative total");
        }
    }
}
```

```java
// application/progress/SearchProgress.java
package vn.edu.learning.progress.application;

public interface SearchProgress {
    PageResult<ProgressSummary> execute(ProgressSearchQuery query);
}
```

```java
// application/progress/ProgressReader.java
package vn.edu.learning.progress.application;

public interface ProgressReader {
    PageResult<ProgressSummary> search(ProgressSearchQuery query);
}
```

Input port là điểm gọi từ controller; output port là hợp đồng dữ liệu mà use case cần. Persistence adapter hiện thực ProgressReader và trả projection, không trả entity ORM. totalElements là tùy chọn vì COUNT chính xác có thể tốn kém; hasNext có thể được xác định bằng cách lấy dư một dòng.

Interactor chỉ điều phối hợp đồng:

```java
// application/progress/DefaultSearchProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class DefaultSearchProgress implements SearchProgress {
    private final ProgressReader reader;

    public DefaultSearchProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public PageResult<ProgressSummary> execute(ProgressSearchQuery query) {
        Objects.requireNonNull(query);
        return reader.search(query);
    }
}
```

Composition root nối DefaultSearchProgress với adapter thực hiện ProgressReader. Interactor không tạo EntityManager, repository Spring hay SQL connection.

## 4. Đọc projection trực tiếp tại persistence adapter

Với danh sách tiến độ, SQL chỉ chọn cột cần thiết và giới hạn ngay tại database:

```sql
SELECT
    p.progress_id,
    p.course_id,
    c.title AS course_title,
    p.status,
    p.updated_at
FROM study_progress p
JOIN course c ON c.course_id = p.course_id
WHERE p.learner_id = :learnerId
  AND (:courseId IS NULL OR p.course_id = :courseId)
  AND (:status IS NULL OR p.status = :status)
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT :fetchLimit
OFFSET :offset;
```

Đây là SQL minh họa; cách biểu diễn filter tùy chọn phụ thuộc database và query planner. Adapter phải bind giá trị bằng prepared statement. Với sort động, map enum ProgressSort sang các mảnh ORDER BY cố định trong code. Không nối raw sort string từ request vào SQL.

Trong một số database, biểu thức kiểu (:courseId IS NULL OR ...) làm query planner khó tận dụng index. Adapter có thể xây predicate động từ các filter đã được kiểm tra, nhưng mọi giá trị vẫn phải bind parameter. Offset được tính trong adapter bằng số nguyên đủ rộng: (long) pageIndex * pageSize.

Ví dụ allowlist:

```java
private static String orderBy(ProgressSort sort) {
    return switch (sort) {
        case UPDATED_DESC ->
                "p.updated_at DESC, p.progress_id ASC";
        case UPDATED_ASC ->
                "p.updated_at ASC, p.progress_id ASC";
        case COURSE_TITLE_ASC ->
                "c.title ASC, p.progress_id ASC";
    };
}
```

Các chuỗi SQL trên là hằng số do adapter kiểm soát. Nếu query builder dùng tham số, bind learnerId/courseId/status như value; chỉ chọn identifier/order expression từ allowlist.

Đừng chọn SELECT * khi màn hình chỉ cần năm trường. Cũng đừng tải entity đầy đủ rồi chuyển thành projection sau khi đã đọc tất cả quan hệ; khi đó phần chi phí lớn đã phát sinh.

### 4.1. Tính hasNext mà không cần COUNT

Với pageSize = 20, adapter lấy tối đa 21 dòng:

1. Nếu trả 21 dòng, có trang tiếp theo; bỏ dòng thứ 21 trước khi trả result.
2. Nếu trả tối đa 20 dòng, không còn trang tiếp theo theo snapshot của truy vấn đó.
3. Chỉ chạy COUNT nếu giao diện hoặc nghiệp vụ thật sự cần tổng số.

Nếu cần COUNT, dùng cùng learner/tenant scope và cùng filter với truy vấn lấy trang. Khi count và page query chạy ở snapshot khác nhau, total có thể thay đổi giữa hai lần đọc; chỉ hứa hẹn tính nhất quán nếu transaction/isolation thực sự bảo đảm điều đó.

Không dùng totalElements = 0 để biểu diễn “chưa tính tổng”. Không có total và tổng bằng 0 là hai trạng thái khác nhau.

### 4.2. Thứ tự phải ổn định

Sắp xếp chỉ theo updated_at có thể không xác định thứ tự giữa các bản ghi cùng timestamp. Thêm khóa duy nhất làm tie-breaker:

```sql
ORDER BY p.updated_at DESC, p.progress_id ASC
```

Nếu sort theo course title, cũng cần tie-breaker:

```sql
ORDER BY c.title ASC, p.progress_id ASC
```

Thứ tự toàn phần giúp ranh giới trang có thể dự đoán. Adapter không được bỏ tie-breaker khi client chọn sort khác.

## 5. Batch query để tránh N+1

Giả sử một trang có 20 tiến độ và mỗi dòng cần điểm đánh giá gần nhất. Cách N+1 thường gặp:

1. Một query lấy 20 tiến độ.
2. Với mỗi tiến độ, một query riêng lấy lần đánh giá mới nhất.

Tổng cộng 21 query cho một trang. Khi kích thước trang tăng, số round-trip tăng tuyến tính.

Thay vào đó, lấy trang cha trước, sau đó truy vấn dữ liệu liên quan cho toàn bộ ID trong trang bằng một batch:

```sql
SELECT progress_id, score, submitted_at
FROM (
    SELECT
        a.progress_id,
        a.score,
        a.submitted_at,
        ROW_NUMBER() OVER (
            PARTITION BY a.progress_id
            ORDER BY a.submitted_at DESC, a.attempt_id DESC
        ) AS row_number
    FROM assessment_attempt a
    WHERE a.progress_id IN (:progressIds)
) ranked
WHERE row_number = 1;
```

Query này lấy lần đánh giá mới nhất cho mỗi progress trong danh sách ID của trang. Điều kiện sắp xếp có attempt_id làm tie-breaker nếu nhiều lần đánh giá cùng submitted_at.

Tên tham số danh sách :progressIds là cú pháp thường gặp ở ORM/query framework hỗ trợ collection binding. Với JDBC thuần, adapter tạo đúng số placeholder cho chunk hiện tại và bind từng ID; không nối giá trị ID vào SQL.

### 5.1. Ghép batch result vào projection

Pseudocode Java:

```java
List<ProgressBaseRow> pageRows = progressDao.findPage(query);
List<String> ids = pageRows.stream()
        .map(ProgressBaseRow::progressId)
        .toList();

Map<String, BigDecimal> latestScores = ids.isEmpty()
        ? Map.of()
        : attemptDao.findLatestScores(ids);

List<ProgressSummary> summaries = pageRows.stream()
        .map(row -> new ProgressSummary(
                row.progressId(),
                row.courseId(),
                row.courseTitle(),
                row.status(),
                row.updatedAt(),
                Optional.ofNullable(latestScores.get(row.progressId()))))
        .toList();
```

Adapter giữ thứ tự của pageRows khi ghép dữ liệu. Map lookup không được làm thay đổi thứ tự trang. Nếu trang rỗng, bỏ qua truy vấn batch thứ hai.

ProgressBaseRow và attemptDao trong ví dụ là kiểu/DAO riêng của persistence adapter. Chúng không đi qua output port; adapter ánh xạ chúng thành ProgressSummary trước khi trả về application.

### 5.2. Batch không có nghĩa là tải vô hạn

- Chỉ lấy dữ liệu liên quan cho các ID trong trang hiện tại.
- Nếu danh sách ID lớn hơn giới hạn bind parameter của database, chia thành các chunk có kích thước cấu hình.
- Chỉ chọn cột cần thiết; không lấy toàn bộ lịch sử attempt nếu chỉ cần điểm gần nhất.
- Với quan hệ một-nhiều, tránh join trực tiếp rồi LIMIT trên tập row đã nhân bản; điều đó có thể làm một parent chiếm nhiều vị trí và trang thiếu parent.
- Nếu cần top N child cho mỗi parent, dùng window function, lateral join hoặc truy vấn batch phù hợp với database.

Batch query giảm round-trip, nhưng không tự động giảm lượng dữ liệu. Cần giới hạn số child và cột được tải.

## 6. Vì sao phải phân trang trước khi nạp quan hệ một-nhiều?

Giả sử một học viên có 10 tiến độ và mỗi tiến độ có 5 lần đánh giá. Join trực tiếp progress với attempt tạo ra 50 dòng. Nếu LIMIT 20 trên kết quả join, có thể chỉ nhận được dữ liệu của vài progress đầu tiên; trang không còn đại diện cho 20 progress.

Chiến lược phù hợp:

1. Truy vấn trang các progress với thứ tự ổn định.
2. Lấy ID của các progress trong trang.
3. Batch query các dữ liệu liên quan theo danh sách ID.
4. Nhóm/ghép kết quả thành projection.

Nếu filter cần dựa trên child table, dùng EXISTS hoặc subquery để lọc parent trước khi phân trang; không để phép join nhân bản parent làm sai LIMIT/OFFSET. Nếu dùng DISTINCT, phải xác minh query plan và COUNT tương ứng.

## 7. Offset và keyset pagination

| Tiêu chí | Offset | Keyset/cursor |
| --- | --- | --- |
| Nhảy đến trang bất kỳ | Thuận tiện | Thường không hỗ trợ trực tiếp |
| Trang sâu | OFFSET lớn có thể tốn kém | Thường hiệu quả hơn với index phù hợp |
| Insert/delete phía trước vị trí đọc | Có thể lặp hoặc bỏ sót dòng | Ít bị dịch chuyển do offset |
| Tổng số trang | Có thể dùng COUNT | Thường không cần |
| Hợp với | Bảng quản trị, dữ liệu vừa phải | Feed, lịch sử lớn, tải tiếp tuần tự |

### 7.1. Offset pagination

Với pageIndex = 4 và pageSize = 20, offset là 80. Database bỏ qua 80 dòng rồi trả 20 dòng. Cách này dễ hiểu và phù hợp khi cần nhảy trang, nhưng trang sâu có thể tốn chi phí tùy index và query plan.

Nếu có dòng mới được chèn trước offset giữa hai request, trang sau có thể lặp dòng; nếu dòng bị xóa, một dòng có thể bị bỏ qua. Thứ tự ổn định giúp xác định kết quả trong mỗi truy vấn nhưng không tạo snapshot xuyên suốt nhiều request.

### 7.2. Keyset pagination

Với sort updated_at DESC, progress_id ASC, trang hiện tại kết thúc tại cặp:

```text
lastUpdatedAt = 2026-11-20T10:30:00Z
lastProgressId = progress-88
```

Trang kế tiếp lấy các dòng đứng sau cặp đó:

```sql
SELECT progress_id, course_id, status, updated_at
FROM study_progress
WHERE learner_id = :learnerId
  AND (
       updated_at < :lastUpdatedAt
       OR (updated_at = :lastUpdatedAt
           AND progress_id > :lastProgressId)
  )
ORDER BY updated_at DESC, progress_id ASC
LIMIT :fetchLimit;
```

Predicate phải khớp thứ tự sort. Với nhiều trường, điều kiện so sánh theo thứ tự từ điển và phải xử lý nhất quán NULL ordering/collation. Cursor cần chứa mọi sort key và tie-breaker; không tái sử dụng cursor timestamp/ID cho sort khác.

Cursor gửi cho client nên là token opaque có integrity protection nếu client có thể sửa. Token phải gắn với filter, sort, tenant/user scope và phiên bản schema. Mỗi request vẫn phải kiểm tra authorization; cursor không phải bằng chứng quyền truy cập.

Keyset giảm chi phí bỏ qua nhiều dòng, nhưng không tự tạo snapshot. Nếu một bản ghi thay đổi sort key giữa các trang, nó vẫn có thể di chuyển qua cursor. Chọn semantics live hoặc snapshot/cutoff theo nhu cầu.

## 8. HTTP adapter và presenter giữ contract riêng

Ví dụ request:

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

HTTP adapter:

- Parse page/size và kiểm tra giới hạn giao thức.
- Map sort name sang enum allowlist.
- Lấy learnerId/tenantId từ principal đã xác thực, không tin query parameter do client tự chọn.
- Tạo ProgressSearchQuery rồi gọi input port.

Presenter trả API DTO, không serialize JPA entity hoặc Spring Page:

```json
{
  "items": [
    {
      "progressId": "p-100",
      "courseId": "clean-architecture",
      "courseTitle": "Clean Architecture",
      "status": "IN_PROGRESS",
      "updatedAt": "2026-11-20T10:30:00Z",
      "latestScore": 87.5
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true
}
```

API DTO có thể được version độc lập với application projection. Không đưa framework metadata, lazy relation hoặc trường nội bộ không cần thiết ra ngoài.

## 9. Hiệu năng: index, đo lường và giới hạn

Projection và batch query giảm dữ liệu/round-trip; index và query plan quyết định database có tìm được dữ liệu hiệu quả hay không.

Với truy vấn lọc theo learner, status và sắp xếp theo updated_at, một index ứng viên có thể là:

```sql
CREATE INDEX idx_progress_learner_status_updated
ON study_progress (learner_id, status, updated_at DESC, progress_id ASC);
```

Đây chỉ là ví dụ, không phải index mặc định. Nếu status là filter tùy chọn, index có status ở giữa có thể không phục vụ tốt truy vấn chỉ lọc learner rồi sort updated_at trên một số hệ quản trị. Hãy kiểm tra EXPLAIN/EXPLAIN ANALYZE với dữ liệu và tần suất truy vấn thực tế. Index làm tăng chi phí ghi và dung lượng, nên chỉ giữ index có ích.

Theo dõi:

- Số query và round-trip trên mỗi request.
- Rows scanned/returned, thời gian DB và thời gian mapping.
- Kích thước payload, số child được batch.
- Tần suất query count và độ trễ ở trang sâu.
- Cache hit/miss nếu có cache ở read adapter.

Không tối ưu dựa trên cảm giác. So sánh trước/sau với dataset gần production, phân bố filter thực tế và concurrency phù hợp.

## 10. Kiểm thử để giữ cả hiệu năng lẫn ranh giới

| Loại test | Điều cần xác minh |
| --- | --- |
| Application unit test | Query model có giới hạn; use case gọi output port với đúng filter, scope và page |
| Projection mapping test | Cột SQL được map đúng sang projection; null/optional xử lý đúng |
| Batch adapter test | Dữ liệu child được tải theo nhóm ID, không gọi một lần cho mỗi parent |
| Pagination test | Trang đúng kích thước, hasNext chính xác, sort có tie-breaker |
| Query-count test | Số truy vấn không tăng tuyến tính theo số parent trong trang |
| Authorization test | Learner/tenant scope lấy từ principal và được áp dụng trong SQL |
| Integration test | Filter, join, count và query plan đúng với database thật |
| Cursor test | Cursor sai filter/sort hoặc scope bị từ chối |

Ví dụ kiểm thử use case bằng fake output port:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Optional;
import java.util.OptionalLong;
import org.junit.jupiter.api.Test;

@Test
void forwardsBoundedQueryToReader() {
    var reader = new RecordingProgressReader();
    var useCase = new DefaultSearchProgress(reader);
    var query = new ProgressSearchQuery(
            "learner-7",
            Optional.of("course-2"),
            Optional.of(ProgressStatus.IN_PROGRESS),
            0,
            20,
            ProgressSort.UPDATED_DESC);

    useCase.execute(query);

    assertEquals(query, reader.lastQuery());
}
```

Fixture tối thiểu:

```java
final class RecordingProgressReader implements ProgressReader {
    private ProgressSearchQuery last;

    @Override
    public PageResult<ProgressSummary> search(ProgressSearchQuery query) {
        last = query;
        return new PageResult<>(
                List.of(), query.pageIndex(), query.pageSize(),
                false, OptionalLong.empty());
    }

    ProgressSearchQuery lastQuery() {
        return last;
    }
}
```

Test này chứng minh application không cần Spring/JPA để điều phối truy vấn. Adapter integration test riêng phải kiểm tra SQL và mapping thực tế.

Ví dụ kiểm tra số truy vấn: với page 10 và page 50, số query đọc parent/child nên vẫn là một số cố định theo thiết kế (ví dụ hai query), không phải 11 rồi 51. Nếu batch phải chia chunk, số query tăng theo số chunk đã giới hạn, không tăng một query cho từng parent.

## 11. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tải toàn bộ entity rồi lọc trong Java | Đọc thừa, tốn bộ nhớ | Projection và filter tại database |
| Trả JPA entity ra controller | Lộ ORM, lazy loading và schema persistence | Application projection + API DTO |
| Một query child cho mỗi parent | N+1 round-trip | Batch theo ID của trang |
| Join quan hệ một-nhiều rồi LIMIT trực tiếp | Trang bị nhân bản/thiếu parent | Page parent trước, batch child sau |
| OFFSET sâu cho feed rất lớn | Chi phí bỏ qua cao | Keyset khi phù hợp |
| Sort không có tie-breaker | Thứ tự không ổn định | Thêm khóa duy nhất |
| Nhận raw sort/column từ client | SQL injection và query ngoài dự kiến | Enum allowlist |
| COUNT mọi request | Tốn chi phí không cần thiết | hasNext hoặc total tùy chọn |
| Batch IN không giới hạn | Vượt giới hạn bind parameter, payload lớn | Chunk và giới hạn số ID |
| Chỉ đo thời gian tổng request | Khó biết bottleneck | Đo DB, round-trip, mapping và payload riêng |

## 12. Quy trình triển khai

1. Xác định màn hình/use case cần những trường nào và phạm vi dữ liệu nào.
2. Định nghĩa projection, query model và result model trong application.
3. Đặt input/output port; giữ framework và SQL ở adapter.
4. Viết truy vấn projection có filter, sort allowlist và pagination tại database.
5. Đọc trang parent trước; nạp child data bằng batch cho ID của trang.
6. Chọn offset hoặc keyset theo điều hướng và quy mô dữ liệu.
7. Bảo đảm total order, tie-breaker và authorization scope.
8. Kiểm tra index/query plan với dữ liệu thực tế.
9. Test mapping, query count, pagination, authorization và cursor.
10. Đo trước/sau để xác nhận cải thiện mà không đổi semantics nghiệp vụ.

## 13. Kết luận

Projection giảm số cột và object cần đọc; batch query giảm round-trip và tránh N+1; pagination giới hạn dữ liệu mỗi lần tải. Để giữ Clean Architecture, application định nghĩa query/result model và các port theo ngôn ngữ nghiệp vụ; persistence adapter quyết định SQL, join, batch, index và offset/keyset; HTTP adapter/presenter chuyển thành API contract riêng.

Hãy phân trang tập parent trước khi nạp quan hệ một-nhiều, ghép dữ liệu child theo ID của trang, dùng sort ổn định với tie-breaker và kiểm tra authorization ở mọi truy vấn. Tối ưu chỉ có ý nghĩa khi đo được query count, dữ liệu đọc, độ trễ và giữ nguyên semantics của use case.

**Câu hỏi tự đánh giá:** Nếu thay JPA bằng JDBC hoặc một read store khác, use case có còn nhận cùng query có ý nghĩa và trả cùng projection/result, trong khi adapter vẫn có thể tối ưu truy vấn theo công nghệ riêng không? Nếu có, hiệu năng được cải thiện mà ranh giới kiến trúc vẫn rõ.
