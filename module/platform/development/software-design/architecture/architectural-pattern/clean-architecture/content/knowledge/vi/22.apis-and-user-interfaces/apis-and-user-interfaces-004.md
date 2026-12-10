# Thiết kế phân trang, lọc và sắp xếp không làm lộ kiểu dữ liệu framework

## 1. Vì sao phân trang cũng là một quyết định kiến trúc?

Một trang quản lý tiến độ có thể chứa hàng chục nghìn lượt học. API cần cho người dùng tìm theo khóa học, lọc trạng thái, sắp xếp theo ngày cập nhật và chỉ tải một phần dữ liệu mỗi lần. Nếu controller truyền thẳng **Pageable**, **Sort** hoặc **Specification** của Spring Data vào use case, application sẽ phụ thuộc framework dù đây chỉ là một truy vấn.

Khi chuyển từ Spring Data sang JDBC, một API khác hoặc một job chạy nền, các type framework lan qua boundary khiến nhiều thành phần phải sửa cùng lúc. Nếu application định nghĩa **query model và result model trung lập**, HTTP adapter chuyển query parameters thành input; persistence adapter chuyển model đó thành SQL/JPA/remote query; UI nhận kết quả có nghĩa mà không biết database đang dùng gì.

Trong Clean Architecture, phân trang, lọc và sắp xếp thường là **application query concern** được triển khai qua output port. Chúng không nhất thiết là quy tắc domain, nhưng vẫn cần hợp đồng rõ vì ảnh hưởng dữ liệu được đọc, thứ tự kết quả, hiệu năng và trải nghiệm người dùng.

> **Mục tiêu:** Thiết kế hợp đồng truy vấn có kiểu rõ ràng, kiểm soát trường lọc/sắp xếp và kích thước trang; giữ framework/database ở adapter; chọn offset hay cursor theo nhu cầu; bảo đảm thứ tự ổn định và kiểm thử được hành vi khi dữ liệu thay đổi đồng thời.

## 2. Phân biệt input, application query và database query

Một request từ trình duyệt có thể là:

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

Nó đi qua ba cách biểu diễn:

| Lớp | Biểu diễn | Trách nhiệm |
| --- | --- | --- |
| HTTP adapter | Query string, header, authenticated principal | Parse, validate cú pháp và chuyển giao thức |
| Application | **ProgressSearchQuery**, **PageRequest**, **SortOrder** | Xác định ý nghĩa truy vấn, giới hạn và quyền truy cập |
| Persistence adapter | SQL parameters, ORDER BY, LIMIT, OFFSET hoặc ORM API | Thực thi trên nguồn dữ liệu cụ thể |

Không nên để application nhận trực tiếp:

- **org.springframework.data.domain.Pageable**, **Page<T>**, **Sort**.
- **JpaSpecificationExecutor**, Hibernate **CriteriaQuery** hoặc JPA entity.
- **HttpServletRequest**, query parameter map hay framework response.
- SQL string, tên bảng/cột hoặc biểu thức ORDER BY do client gửi.

Đây là chi tiết của adapter. Application cần biết **trang nào, giới hạn bao nhiêu, lọc theo tiêu chí nào và sắp xếp theo trường nghiệp vụ nào**.

### 2.1. Một query model trung lập không phải bản sao của framework

Đừng tạo class tên **FrameworkFreePageable** với đủ mọi method của Spring **Pageable** chỉ để đổi package. Hãy bắt đầu từ use case:

- Người học cần xem tiến độ của chính họ.
- Có thể lọc theo khóa học, trạng thái và khoảng thời gian.
- Có thể sắp xếp theo ngày cập nhật hoặc tiêu đề khóa học.
- Mỗi lần đọc tối đa một số lượng bản ghi đã giới hạn.
- Kết quả cho biết còn trang tiếp theo hay không; tổng số có thể tùy chọn vì đếm toàn bộ đôi khi tốn kém.

Hợp đồng chỉ nên chứa những khả năng cần cho truy vấn đó.

## 3. Định nghĩa query model và result model bằng Java

Ví dụ dùng Java 17 records. Mỗi top-level public type đặt trong file riêng theo quy tắc Java.

### 3.1. Filter có kiểu, không nhận map tùy ý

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
// application/progress/ProgressFilter.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.util.Optional;

public record ProgressFilter(
        Optional<String> courseId,
        Optional<ProgressStatus> status,
        Optional<Instant> updatedFrom,
        Optional<Instant> updatedTo) {

    public ProgressFilter {
        courseId = courseId == null ? Optional.empty() : courseId;
        status = status == null ? Optional.empty() : status;
        updatedFrom = updatedFrom == null ? Optional.empty() : updatedFrom;
        updatedTo = updatedTo == null ? Optional.empty() : updatedTo;
        if (updatedFrom.isPresent() && updatedTo.isPresent()
                && updatedFrom.get().isAfter(updatedTo.get())) {
            throw new IllegalArgumentException("Invalid update interval");
        }
    }
}
```

ProgressFilter mô tả **ý nghĩa lọc** chứ không mô tả SQL. Ví dụ dùng **Instant** để biểu diễn mốc thời gian tuyệt đối; adapter HTTP parse định dạng ISO-8601 và từ chối giá trị không hợp lệ. Nếu nghiệp vụ cần lọc theo ngày lịch tại múi giờ người học, phải xác định timezone và quy tắc biên ngày rõ ràng, không tự coi ngày địa phương là UTC.

### 3.2. Sort key là allowlist

```java
// application/progress/ProgressSortField.java
package vn.edu.learning.progress.application;

public enum ProgressSortField {
    UPDATED_AT,
    COURSE_TITLE,
    STATUS
}
```

```java
// application/progress/SortDirection.java
package vn.edu.learning.progress.application;

public enum SortDirection {
    ASC,
    DESC
}
```

```java
// application/progress/SortOrder.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public record SortOrder(
        ProgressSortField field,
        SortDirection direction) {
    public SortOrder {
        Objects.requireNonNull(field);
        Objects.requireNonNull(direction);
    }
}
```

Client không được gửi trực tiếp tên cột database. Adapter chỉ ánh xạ enum đã được cho phép sang cột cố định. Đây là allowlist vừa giúp hợp đồng API rõ ràng, vừa tránh SQL injection ở vị trí identifier.

### 3.3. Offset page request có giới hạn

```java
// application/progress/PageRequest.java
package vn.edu.learning.progress.application;

public record PageRequest(int pageIndex, int pageSize) {
    public PageRequest {
        if (pageIndex < 0) {
            throw new IllegalArgumentException("pageIndex must be >= 0");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("pageSize must be 1..100");
        }
        // Chặn overflow khi adapter tính offset = pageIndex * pageSize.
        Math.multiplyExact((long) pageIndex, (long) pageSize);
    }

    public long offset() {
        return (long) pageIndex * pageSize;
    }
}
```

pageIndex trong application được quy ước **zero-based**. Nếu API công khai dùng page bắt đầu từ 1, HTTP adapter chuyển page=1 thành pageIndex=0; không để hai cách đánh số lẫn lộn giữa các lớp.

Giới hạn 100 là chính sách ví dụ. Sản phẩm cần chọn giới hạn theo tải, độ rộng bản ghi và SLO; không để client yêu cầu một triệu dòng chỉ vì kiểu dữ liệu cho phép.

### 3.4. Hợp đồng tìm kiếm và kết quả trang

```java
// application/progress/ProgressSearchQuery.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Objects;

public record ProgressSearchQuery(
        String learnerId,
        ProgressFilter filter,
        List<SortOrder> sort,
        PageRequest page) {
    public ProgressSearchQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        Objects.requireNonNull(filter);
        Objects.requireNonNull(page);
        sort = sort == null || sort.isEmpty()
                ? List.of(new SortOrder(
                        ProgressSortField.UPDATED_AT, SortDirection.DESC))
                : List.copyOf(sort);
        if (sort.size() > 3) {
            throw new IllegalArgumentException("At most 3 sort fields");
        }
    }
}
```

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

PageResult<T> là application result, không phải Spring Page<T>. Nó trả **hasNext** và tổng số nếu được yêu cầu/tính được. UI không nên giả định tổng số luôn tồn tại hoặc luôn rẻ để tính.

### 3.5. Input port và output port

```java
// application/progress/ProgressRow.java
package vn.edu.learning.progress.application;

import java.time.Instant;

public record ProgressRow(
        String progressId,
        String courseId,
        String courseTitle,
        ProgressStatus status,
        Instant updatedAt) {}
```

```java
// application/progress/SearchProgress.java
package vn.edu.learning.progress.application;

public interface SearchProgress {
    PageResult<ProgressRow> execute(ProgressSearchQuery query);
}
```

```java
// application/progress/ProgressReader.java
package vn.edu.learning.progress.application;

public interface ProgressReader {
    PageResult<ProgressRow> search(ProgressSearchQuery query);
}
```

SearchProgress là input port cho controller hoặc adapter khác. ProgressReader là output port để interactor yêu cầu dữ liệu. Hai interface do application sở hữu; persistence adapter hiện thực ProgressReader. Nếu truy vấn cần streaming, async hoặc cursor, hãy thể hiện đúng semantics trong contract thay vì ép mọi thứ vào một Pageable giả.

## 4. Validation và quyền truy cập ở đúng boundary

HTTP adapter kiểm tra cú pháp: page là số nguyên, size nằm trong giới hạn giao thức, sort có định dạng hợp lệ, timestamp parse được. Application tiếp tục kiểm tra **giới hạn use case**: số sort field tối đa, filter nào được hỗ trợ và scope dữ liệu được phép truy vấn.

**Không nhận learnerId từ query string để quyết định người dùng nào được xem.** ID của caller phải đến từ principal đã xác thực. Nếu quản trị viên được xem tiến độ của người khác, use case cần một command/permission rõ ràng và authorization policy tương ứng; không âm thầm mở filter learnerId cho mọi caller.

### 4.1. Use case giữ giới hạn truy vấn

```java
// application/progress/DefaultSearchProgress.java
package vn.edu.learning.progress.application;

import java.util.Objects;

final class DefaultSearchProgress implements SearchProgress {
    private final ProgressReader reader;

    DefaultSearchProgress(ProgressReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    @Override
    public PageResult<ProgressRow> execute(ProgressSearchQuery query) {
        Objects.requireNonNull(query);
        if (query.sort().stream().map(SortOrder::field).distinct().count()
                != query.sort().size()) {
            throw new IllegalArgumentException("Duplicate sort field");
        }
        return reader.search(query);
    }
}
```

Đây là phần application tối giản. Trong hệ thống thật, nên trả lỗi validation có cấu trúc thay vì ném IllegalArgumentException xuyên API; controller/presenter ánh xạ lỗi đó thành response phù hợp. Authorization cũng phải được kiểm ở use case hoặc policy boundary được gọi rõ ràng, không dựa vào việc client không gửi ID khác.

Concrete interactor có thể package-private; một factory công khai giúp composition root tạo input port mà không phụ thuộc class triển khai:

```java
// application/progress/ProgressUseCases.java
package vn.edu.learning.progress.application;

import java.util.Objects;

public final class ProgressUseCases {
    private ProgressUseCases() {}

    public static SearchProgress searchProgress(ProgressReader reader) {
        return new DefaultSearchProgress(Objects.requireNonNull(reader));
    }
}
```

Bootstrap nối factory này với JDBC/remote adapter. Application không tự khởi tạo DataSource, framework router hoặc container.

## 5. HTTP adapter: parse giao thức thành query trung lập

Một HTTP controller chuyển query parameters thành model ứng dụng. Tên tham số bên ngoài có thể giữ tương thích API ngay cả khi cấu trúc application thay đổi.

```http
GET /api/progress?courseId=clean-architecture&status=IN_PROGRESS&page=0&size=20&sort=updatedAt,desc
```

Ví dụ mapping:

| HTTP parameter | Application field | Quy tắc |
| --- | --- | --- |
| courseId | filter.courseId | Chuỗi hợp lệ, giới hạn độ dài |
| status | filter.status | Parse enum allowlist |
| updatedFrom, updatedTo | Instant filter | ISO-8601; khoảng thời gian hợp lệ |
| page | pageIndex | Zero-based theo API contract |
| size | pageSize | 1..100 theo chính sách ví dụ |
| sort=updatedAt,desc | SortOrder(UPDATED_AT, DESC) | Tên ngoài ánh xạ allowlist |

### 5.1. Mapping sort không dựa vào chuỗi SQL của client

```java
// adapters/http/ProgressQueryParser.java
package vn.edu.learning.progress.adapters.http;

import vn.edu.learning.progress.application.*;
import java.util.Locale;

final class ProgressQueryParser {
    private ProgressQueryParser() {}

    static SortOrder parseSort(String raw) {
        String[] parts = raw.split(",", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid sort format");
        }
        ProgressSortField field = switch (parts[0]) {
            case "updatedAt" -> ProgressSortField.UPDATED_AT;
            case "courseTitle" -> ProgressSortField.COURSE_TITLE;
            case "status" -> ProgressSortField.STATUS;
            default -> throw new IllegalArgumentException("Unsupported sort");
        };
        SortDirection direction = switch (
                parts[1].toLowerCase(Locale.ROOT)) {
            case "asc" -> SortDirection.ASC;
            case "desc" -> SortDirection.DESC;
            default -> throw new IllegalArgumentException("Invalid direction");
        };
        return new SortOrder(field, direction);
    }
}
```

Không nối raw vào ORDER BY. Tên cột/identifier thường không thể bind như value parameter; adapter phải chọn từ **bảng ánh xạ cố định**. Các giá trị filter như course ID và timestamp vẫn bind bằng prepared statement.

### 5.2. HTTP controller không trả framework pagination type

Response API có thể là:

```json
{
  "items": [
    {
      "courseId": "clean-architecture",
      "courseTitle": "Clean Architecture",
      "status": "IN_PROGRESS",
      "updatedAt": "2026-11-20T10:30:00Z"
    }
  ],
  "page": 0,
  "size": 20,
  "hasNext": true,
  "totalElements": 84
}
```

Nếu không tính total, có thể bỏ totalElements hoặc trả metadata thể hiện rõ không có tổng số; đừng trả 0 vì “chưa tính”. Response public cần được version/contract test độc lập với PageResult.

## 6. Persistence adapter: dịch query model sang SQL an toàn

Adapter là nơi chuyển enum và filter thành SQL. Ví dụ:

```java
private static String columnFor(ProgressSortField field) {
    return switch (field) {
        case UPDATED_AT -> "p.updated_at";
        case COURSE_TITLE -> "c.title";
        case STATUS -> "p.status";
    };
}

private static String directionFor(SortDirection direction) {
    return direction == SortDirection.ASC ? "ASC" : "DESC";
}
```

columnFor và directionFor chỉ trả các literal do code kiểm soát. Giá trị từ request không được đưa thẳng vào SQL identifier.

### 6.1. Truy vấn offset pagination

```sql
SELECT
    p.course_id,
    c.title AS course_title,
    p.status,
    p.updated_at
FROM study_progress p
JOIN courses c ON c.course_id = p.course_id
WHERE p.learner_id = ?
  AND (? IS NULL OR p.course_id = ?)
  AND (? IS NULL OR p.status = ?)
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT ? OFFSET ?;
```

SQL chỉ minh họa cấu trúc; adapter thật nên sinh predicate động khi phù hợp, bind đúng kiểu, xử lý null rõ và chọn index theo workload. Thêm progress_id làm tie-breaker để thứ tự ổn định khi nhiều bản ghi có cùng updated_at.

ORDER BY p.updated_at DESC một mình không đủ deterministic: nhiều row cùng timestamp có thể đổi thứ tự giữa các request, làm UI thấy trùng hoặc bỏ sót phần tử ở ranh giới trang.

### 6.2. Không dùng ORDER BY từ input thô

Phản ví dụ nguy hiểm:

```java
// KHÔNG làm: rawSort đến từ query string.
String sql = "SELECT ... ORDER BY " + rawSort;
```

Ngay cả khi không thể bind tên cột, **allowlist enum → literal** vẫn an toàn. Không chỉ loại bỏ dấu cách hoặc dấu chấm bằng regex: tên cột hợp lệ phải được chọn từ danh sách do adapter định nghĩa.

### 6.3. Tính total và lấy trang tiếp theo

Có hai cách phổ biến:

- Chạy thêm COUNT(*) với **cùng predicate và cùng authorization scope** để trả tổng số.
- Lấy pageSize + 1 dòng; nếu có dòng dư thì hasNext = true, bỏ dòng dư khỏi kết quả.

Cách thứ hai tránh count chính xác nhưng không cung cấp total. Nếu chạy COUNT và SELECT trong hai transaction/snapshot khác nhau, dữ liệu có thể thay đổi giữa hai lần đọc; total và items không nhất thiết mô tả cùng một thời điểm. Nếu UI yêu cầu snapshot nhất quán, cần isolation/snapshot semantics phù hợp và phải đánh giá chi phí.

## 7. Offset pagination và cursor/keyset pagination

Không có chiến lược phân trang tốt nhất cho mọi màn hình.

| Tiêu chí | Offset/page-number | Cursor/keyset |
| --- | --- | --- |
| Điều hướng tới trang bất kỳ | Dễ, có thể nhảy trang 1/2/3 | Thường chỉ tiến/lùi từ cursor đã có |
| Truy vấn trang sâu | OFFSET lớn có thể tốn kém | Thường hiệu quả hơn khi có index phù hợp |
| Dữ liệu thêm/xóa phía trước | Có thể gây trùng hoặc bỏ sót giữa các trang | Ít bị dịch chuyển do offset, nhưng vẫn phụ thuộc sort key và snapshot |
| Tổng số trang | Có thể dùng total/count | Thường không cần total |
| Hợp với | Bảng quản trị, dữ liệu vừa phải, cần nhảy trang | Feed, lịch sử lớn, truy vấn tuần tự |
| Độ phức tạp | Dễ hiểu và triển khai | Cần cursor schema, tie-breaker, validation và token lifecycle |

### 7.1. Offset pagination

Với pageIndex = 3, pageSize = 20, offset là 60. Database phải bỏ qua 60 row trước khi trả 20 row. Ở trang sâu, chi phí có thể tăng vì engine vẫn phải tìm/đọc phần bị bỏ qua, tùy index và query plan.

Offset tiện cho giao diện có số trang và nhảy tới trang bất kỳ. Tuy nhiên, nếu có row mới được chèn trước vị trí offset giữa hai request, trang sau có thể lặp một row; nếu row bị xóa, một row có thể bị bỏ qua.

### 7.2. Keyset pagination dùng giá trị sort cuối cùng

Giả sử sort theo updated_at DESC, progress_id ASC. Sau khi trang hiện tại kết thúc ở:

```text
lastUpdatedAt = 2026-11-20T10:30:00Z
lastProgressId = progress-88
```

Trang tiếp theo chỉ lấy row **đứng sau cặp khóa đó** trong thứ tự đã định:

```sql
SELECT p.progress_id, p.course_id, p.updated_at
FROM study_progress p
WHERE p.learner_id = ?
  AND (
       p.updated_at < ?
       OR (p.updated_at = ? AND p.progress_id > ?)
  )
ORDER BY p.updated_at DESC, p.progress_id ASC
LIMIT ?;
```

Điều kiện phải khớp chính xác thứ tự sort. Với nhiều trường, mỗi trường bổ sung một nhánh so sánh theo thứ tự từ điển (lexicographic). Khi sort có NULL, collation hoặc biểu thức tính toán, phải định nghĩa NULLS FIRST/LAST, collation và biểu thức cursor nhất quán ở cả ORDER BY lẫn predicate.

Keyset tránh chi phí bỏ qua nhiều row và giảm dịch chuyển do insert ở đầu danh sách, nhưng **không tự tạo snapshot bất biến**. Nếu một row thay đổi sort key giữa các trang, nó vẫn có thể di chuyển qua cursor. Cần cân nhắc snapshot/version/cutoff hoặc chấp nhận semantics feed thay đổi.

### 7.3. Cursor là token API, không phải kiểu database

Ví dụ query model cursor cho thứ tự UPDATED_AT DESC, progressId ASC:

```java
// application/progress/ProgressCursor.java
package vn.edu.learning.progress.application;

import java.time.Instant;
import java.util.Objects;

public record ProgressCursor(Instant updatedAt, String progressId) {
    public ProgressCursor {
        Objects.requireNonNull(updatedAt);
        if (progressId == null || progressId.isBlank()) {
            throw new IllegalArgumentException("progressId is required");
        }
    }
}
```

```java
// application/progress/CursorProgressQuery.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Optional;

public record CursorProgressQuery(
        String learnerId,
        ProgressFilter filter,
        List<SortOrder> sort,
        Optional<ProgressCursor> after,
        int limit) {
    public CursorProgressQuery {
        if (learnerId == null || learnerId.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
        sort = sort == null || sort.isEmpty()
                ? List.of(new SortOrder(
                        ProgressSortField.UPDATED_AT, SortDirection.DESC))
                : List.copyOf(sort);
        after = after == null ? Optional.empty() : after;
        if (!sort.equals(List.of(
                new SortOrder(ProgressSortField.UPDATED_AT, SortDirection.DESC)))) {
            throw new IllegalArgumentException(
                    "This cursor contract supports updatedAt DESC only");
        }
    }
}
```

Đây là contract hẹp cho một kiểu cursor cụ thể. Nếu hỗ trợ sort khác, cursor position phải chứa đủ sort keys và tie-breaker tương ứng; không tái sử dụng tuple timestamp/ID cho mọi sort. HTTP adapter có thể dùng CursorTokenCodec riêng để xác thực chữ ký, kiểm expiry/fingerprint và chuyển token thành ProgressCursor. Codec là chi tiết của API adapter; use case chỉ nhận typed position.

Result cursor cũng có kiểu riêng, không dùng PageResult có pageIndex:

```java
// application/progress/CursorPageResult.java
package vn.edu.learning.progress.application;

import java.util.List;
import java.util.Optional;

public record CursorPageResult<T>(
        List<T> items,
        Optional<ProgressCursor> nextPosition) {
    public CursorPageResult {
        items = List.copyOf(items);
        nextPosition = nextPosition == null
                ? Optional.empty() : nextPosition;
    }
}
```

```java
// application/progress/SearchProgressByCursor.java
package vn.edu.learning.progress.application;

public interface SearchProgressByCursor {
    CursorPageResult<ProgressRow> execute(CursorProgressQuery query);
}
```

Output port tương ứng có thể nhận CursorProgressQuery và trả CursorPageResult. HTTP adapter chỉ mã hóa nextPosition thành token opaque trong response; token không đi vào SQL như một chuỗi tùy ý.

Client nên nhận một token opaque:

```json
{
  "items": [ ... ],
  "nextCursor": "eyJ...opaque-token..."
}
```

Token có thể mã hóa position gồm timestamp và ID, cùng filter/sort fingerprint và version của cursor schema. HTTP adapter tạo/giải mã token; application nhận một ProgressCursor có kiểu, không nhận Pageable hoặc SQL offset.

Nếu token có thể bị client sửa, cần chữ ký/MAC hoặc cơ chế integrity phù hợp. Base64 chỉ là encoding, **không** bảo vệ tính toàn vẹn hay bí mật. Token đã ký cũng không thay authorization; mỗi request tiếp theo vẫn phải xác minh caller có quyền xem tập dữ liệu đó.

### 7.4. Cursor phải gắn với filter và sort

Không nên dùng cursor tạo từ updatedAt DESC cho request mới đổi sang courseTitle ASC. Cursor nên được ràng buộc với:

- Filter đã chuẩn hóa (ví dụ course ID, status, khoảng thời gian).
- Thứ tự sort và tie-breaker.
- Phiên bản schema token.
- Có thể có thời điểm snapshot/cutoff và expiry theo contract.

Nếu fingerprint không khớp, từ chối cursor và yêu cầu client tải trang đầu. Không âm thầm dùng cursor cũ với filter mới.

## 8. Tính ổn định và nhất quán khi dữ liệu thay đổi

Pagination là một chuỗi request riêng biệt; nếu không quy định semantics, mỗi trang có thể phản ánh một trạng thái dữ liệu khác nhau.

### 8.1. Luôn có thứ tự toàn phần (total order)

Một sort field không duy nhất phải có tie-breaker duy nhất:

```sql
ORDER BY updated_at DESC, progress_id ASC
```

Nếu không có tie-breaker, database có thể trả các row cùng timestamp theo thứ tự bất kỳ. Sort nhiều trường cần giữ đúng thứ tự ưu tiên; adapter không được tự bỏ một trường sort đã được hợp đồng cho phép.

### 8.2. Dữ liệu thay đổi giữa các trang

Ví dụ người dùng đang xem offset page 0, rồi một bản ghi mới được thêm lên đầu. Khi request page 1 với offset 20, một bản ghi cuối trang trước có thể dịch sang trang 1, tạo duplicate. Ngược lại, delete có thể làm row bị skip.

Các lựa chọn:

- Chấp nhận dữ liệu live và UI có thể refresh danh sách khi cần.
- Dùng cursor/keyset để giảm tác động của insert trước vị trí đang đọc.
- Dùng snapshot/version/cutoff khi cần xem một tập kết quả nhất quán qua nhiều trang; phải cân nhắc chi phí lưu snapshot và thời hạn.

Không tuyên bố cursor đảm bảo không trùng/không mất nếu sort key có thể sửa hoặc không có snapshot semantics.

### 8.3. Phân biệt consistency của trang và consistency của total

hasNext dựa trên pageSize + 1 có thể phản ánh đúng lúc truy vấn. totalElements tính ở thời điểm khác có thể lệch. API nên mô tả total là chính xác tại snapshot nào, hoặc bỏ total nếu không cần. UI không nên dùng một total cũ làm bằng chứng rằng trang cuối chắc chắn còn dữ liệu.

## 9. UI: giữ trạng thái truy vấn rõ ràng

UI không nên tự lắp SQL semantics. Nó quản lý **trạng thái hiển thị** và gửi filter/sort/page theo API contract.

### 9.1. Những hành vi nên thống nhất

- Khi đổi filter hoặc sort, quay về trang đầu hoặc bỏ cursor cũ.
- Khi đổi page size, tính lại trang theo contract; tránh giữ page index không còn hợp lệ.
- Debounce tìm kiếm văn bản nếu gọi API theo từng phím; hủy request cũ hoặc bỏ qua response về muộn.
- Hiển thị loading, empty, error và kết quả riêng biệt.
- Giữ filter/sort/page trong URL nếu người dùng cần bookmark hoặc chia sẻ trạng thái.
- Với cursor feed, cung cấp “Tải thêm” hoặc điều hướng tiếp/lùi theo token; không giả lập số trang nếu server không hỗ trợ.
- Bảo đảm tiêu đề cột sort có trạng thái truy cập được; không chỉ đổi icon.

### 9.2. Ví dụ state model ở giao diện

```ts
type ProgressListState = {
  filters: {
    courseId?: string;
    status?: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED";
  };
  sort: {
    field: "updatedAt" | "courseTitle" | "status";
    direction: "asc" | "desc";
  }[];
  page: number;
  size: number;
  status: "idle" | "loading" | "ready" | "empty" | "error";
};

function changeStatus(
  state: ProgressListState,
  status: ProgressListState["filters"]["status"]
): ProgressListState {
  return {
    ...state,
    filters: { ...state.filters, status },
    page: 0,
    status: "idle"
  };
}
```

Đây là state của UI, không phải application query model Java. API client chuyển nó thành query string; backend parse và kiểm tra lại mọi giới hạn. **Không tin validation phía trình duyệt** để bảo vệ dữ liệu hoặc database.

### 9.3. Xử lý response đến sai thứ tự

Người dùng chọn IN_PROGRESS, rồi nhanh chóng chọn COMPLETED. Request thứ hai có thể hoàn tất trước request thứ nhất. UI cần dùng request sequence/cancellation để không cho response cũ ghi đè danh sách mới. Đây là vấn đề lifecycle của UI adapter, không phải lý do đưa framework state object vào use case.

## 10. Kiểm thử hợp đồng và các trường hợp biên

### 10.1. Application tests

- Page index âm hoặc page size ngoài giới hạn bị từ chối.
- Sort field trùng hoặc không hỗ trợ bị từ chối theo contract.
- Learner scope đến từ principal/use case, không lấy từ query param tùy ý.
- Filter khoảng thời gian ngược bị từ chối.
- Result không có quá pageSize item và hasNext được xác định đúng.

### 10.2. Persistence adapter tests

- Filter kết hợp tạo đúng predicate và bind đúng kiểu.
- Sort enum chỉ map tới các column allowlist.
- Sort luôn thêm tie-breaker duy nhất.
- NULL ordering/collation đúng với contract.
- Query page sâu có index/query plan phù hợp với workload.
- Count và page items có semantics consistency được mô tả.
- Keyset predicate khớp nhiều sort fields, cả ASC/DESC và tie-breaker.

### 10.3. HTTP contract tests

- Tham số thiếu/sai định dạng trả lỗi 400 theo contract.
- Giá trị sort lạ không đi vào SQL.
- Page size vượt max bị từ chối hoặc chuẩn hóa theo quy định công khai.
- page zero-based/one-based không bị lệch.
- Response JSON không lộ Spring Page, JPA entity hay database column.
- Cursor sai chữ ký, hết hạn hoặc không khớp filter/sort bị từ chối.

### 10.4. UI tests

- Đổi filter/sort reset page/cursor.
- Empty khác error và loading.
- Response cũ đến muộn không ghi đè state mới.
- Nút next/previous hoặc load more bị disable đúng lúc.
- Sort indicator và tên cột có trạng thái accessible.

## 11. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đưa Pageable vào use case | Application phụ thuộc Spring Data | Query model riêng |
| Trả Page<Entity> ra API | Lộ ORM model và framework metadata | Application result + API DTO |
| Dùng map filter tùy ý | Không rõ semantics, khó validate | Typed filters/allowlist |
| Nối sort string vào SQL | SQL injection qua identifier | Enum → fixed column mapping |
| Sort không có tie-breaker | Duplicate/skip ở ranh giới trang | Thêm unique key cuối |
| Mặc định total luôn rẻ | Query count nặng trên dataset lớn | hasNext, total tùy chọn |
| Cursor chỉ Base64 | Client có thể sửa position/filter | Token integrity và validation |
| Dùng cursor cũ sau khi đổi filter | Truy vấn sai vùng dữ liệu | Bind cursor với filter/sort |
| Dùng offset cho feed cực lớn | Page sâu chậm, dữ liệu dịch chuyển | Keyset/cursor khi phù hợp |
| Nghĩ cursor tạo snapshot | Sort key thay đổi vẫn làm row di chuyển | Snapshot/cutoff hoặc live semantics rõ |
| Chỉ validate ở UI | Request trực tiếp có thể vượt giới hạn | Validate lại ở HTTP và application |
| Client truyền learnerId để chọn dữ liệu | Rủi ro truy cập chéo người dùng | Scope từ principal/policy |

## 12. Quy trình thiết kế từ use case đến giao diện

1. **Xác định nhu cầu người dùng:** có cần nhảy trang, tổng số, infinite scroll hay chỉ next/previous?
2. **Chốt filter và sort có ý nghĩa:** chỉ đưa vào contract các tiêu chí được sản phẩm hỗ trợ.
3. **Thiết kế application models:** typed filter, sort allowlist, page/cursor request và result trung lập.
4. **Đặt giới hạn:** page size tối đa, số sort field, độ dài filter, khoảng thời gian và quyền truy vấn.
5. **Chọn chiến lược:** offset cho điều hướng trang; keyset/cursor cho tập lớn/đọc tuần tự khi có index phù hợp.
6. **Định nghĩa stability:** total order, tie-breaker, null ordering, consistency giữa các request.
7. **Triển khai adapter:** map model sang SQL/ORM/remote query, bind values và whitelist identifiers.
8. **Thiết kế API response:** page metadata hoặc opaque cursor, không trả framework types.
9. **Thiết kế UI state:** reset page khi filter đổi, loading/error/empty và xử lý response cũ.
10. **Kiểm thử theo boundary:** application, persistence, HTTP contract và UI; đo hiệu năng với dữ liệu gần thực tế.

## 13. Kết luận

Phân trang, lọc và sắp xếp là hợp đồng truy vấn giữa người dùng, application và nguồn dữ liệu. Để giữ Clean Architecture, hãy biểu diễn chúng bằng **query/result models có kiểu và ngữ nghĩa rõ ràng**, không dùng Pageable, Sort, JPA Specification hay HTTP request object làm kiểu của use case. HTTP adapter parse tham số; application xác định giới hạn và scope; persistence adapter ánh xạ filter/sort sang câu truy vấn an toàn; UI tiêu thụ response contract.

Offset pagination phù hợp khi cần số trang và nhảy trang; cursor/keyset thường phù hợp với feed lớn và truy vấn tuần tự. Cả hai đều cần thứ tự ổn định, tie-breaker duy nhất và semantics nhất quán khi dữ liệu thay đổi. Cursor phải được kiểm tra integrity và gắn với filter/sort; nó không thay authorization hoặc tạo snapshot tự động.

**Câu hỏi tự đánh giá:** “Nếu thay Spring Data bằng JDBC hoặc một nguồn dữ liệu khác, use case có còn nhận cùng một truy vấn có ý nghĩa và trả cùng một hợp đồng kết quả, trong khi adapter chịu trách nhiệm về cú pháp, index và tối ưu riêng của nguồn dữ liệu không?” Nếu có, ranh giới phân trang/lọc/sắp xếp đang được đặt đúng chỗ.
