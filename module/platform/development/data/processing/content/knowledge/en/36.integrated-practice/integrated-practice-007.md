# Thiết kế công bố kết quả không bị lặp khi chạy lại

## 1. Bài toán thực tế: tính đúng rồi vẫn có thể ghi trùng

Trong hệ thống **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, loại trùng, join, gom nhóm và tổng hợp bằng Java Collections hoặc Stream API. Kết quả sau đó được công bố vào database, file, object storage, API hoặc message broker để hệ thống khác sử dụng. Dù logic tính toán đúng, **việc công bố** vẫn có thể làm kết quả sai nếu job chạy lại.

Giả sử batch tính tổng doanh thu ngày `2026-11-28`:

1. Job đọc các giao dịch và tính đúng doanh thu của khách hàng A là **1.500 cent**.
2. Job ghi kết quả vào bảng đích và database đã commit.
3. Kết nối đứt ngay trước khi client nhận thông báo thành công.
4. Bộ lập lịch không biết lần đầu đã ghi xong nên chạy lại.
5. Nếu mỗi lần chạy đều dùng `INSERT` với một khóa mới, khách hàng A xuất hiện hai hàng. Nếu cộng `+1.500` vào một bộ đếm tích lũy, tổng bị nhân đôi.

Chỉ thêm retry, checkpoint hoặc xử lý nhanh hơn không giải quyết được vấn đề. Để bảo đảm **kết quả có hiệu lực một lần**, thiết kế phải trả lời: *hai lần công bố nào thực chất là cùng một kết quả nghiệp vụ?* và *đích ghi phản ứng ra sao khi nhận lại kết quả đó?*

Sau bài thực hành, người học sẽ:

- Phân biệt bản ghi đầu vào trùng, việc tính toán lặp, lệnh ghi lặp và kết quả được người dùng nhìn thấy bị lặp.
- Đặt **khóa công bố ổn định** và **bất biến đầu ra** cho mỗi đơn vị công việc logic.
- Tổ chức tính toán, staging, commit và retry mà không tạo công bố trùng.
- Hiểu giới hạn của transaction trong một database và cách mở rộng qua nhiều hệ thống.
- Thiết kế kiểm thử cho crash, mất ACK, chạy song song, phát lại dữ liệu và kết quả thay đổi.

## 2. Xác định chính xác “không bị lặp”

Một pipeline có thể lặp ở nhiều tầng. Cần chọn đúng tầng mà hệ thống cam kết bảo vệ.

| Hiện tượng | Ví dụ | Cơ chế phù hợp |
|---|---|---|
| **Trùng input** | `eventId=e2` xuất hiện hai lần trong cùng batch | Dedup theo ID sự kiện và phạm vi thời gian |
| **Đọc lại input** | Consumer đọc lại cùng event sau restart | State dedup, xử lý idempotent hoặc transaction phù hợp |
| **Tính toán lại batch** | Scheduler chạy lại ngày đã xử lý | Cùng logical batch key và input snapshot |
| **Gọi lệnh ghi lại** | Gửi lại request sau timeout | Idempotency key ở phía sink và xử lý trùng |
| **Công bố hai phiên bản** | Kết quả cũ và kết quả đã hiệu chỉnh cùng hiển thị như bản mới | Revision/commit pointer, quy tắc “phiên bản hiện hành” |
| **Phát lại thông báo downstream** | Outbox hoặc broker gửi lại event công bố | Consumer dedup theo event/publication ID |

Hai khái niệm dễ nhầm:

- **At-least-once delivery:** hệ thống có thể giao hoặc xử lý cùng dữ liệu nhiều lần để tránh mất dữ liệu.
- **Exactly-once effect / effective-once publication:** mặc dù có thể có nhiều lần thử, trạng thái kết quả quan sát được vẫn tương đương với một lần công bố thành công cho **cùng đơn vị công việc logic**.

Một lời hứa “exactly once” cần nêu ranh giới: một bảng database, một topic và consumer trong cùng giao thức transaction, hay **toàn bộ** nguồn → xử lý → sink → downstream. Không suy ra bảo đảm end-to-end chỉ vì dùng một transaction trong database hoặc một tùy chọn exactly-once của framework.

**Bất biến cần đạt cho bài này:** Với cùng `publicationKey` và cùng nội dung đã xác định, gọi công bố một hay nhiều lần chỉ tạo **một bộ kết quả đã commit**. Nếu cùng khóa nhưng nội dung thay đổi, hệ thống phải báo xung đột để người vận hành quyết định tạo revision mới hoặc điều tra nguồn dữ liệu.

## 3. Bắt đầu từ hợp đồng công bố, không bắt đầu từ câu lệnh INSERT

Giả sử batch tạo một snapshot doanh thu theo khách hàng. Ta định nghĩa:

| Trường | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| `dataset` | Loại kết quả | `customer-revenue` |
| `tenant` | Phạm vi khách hàng/tổ chức | `tenant-a` |
| `businessPeriod` | Ngày/cửa sổ nguồn được tổng hợp | `2026-11-28` theo UTC |
| `inputSnapshotId` | Phiên bản dữ liệu nguồn bất biến | `orders-snapshot-42` |
| `logicVersion` | Phiên bản hợp đồng/thuật toán | `revenue-v1` |
| `revision` | Lần hiệu chỉnh được phép công bố | `r1` |
| `publicationKey` | Định danh ổn định của **kết quả logic** | `tenant-a/customer-revenue/2026-11-28/r1` |
| `contentFingerprint` | Dấu vân tay nội dung kết quả chuẩn hóa | SHA-256 trên các hàng đã sắp xếp |
| `attemptId` | Định danh **một lần thử** để truy vết | UUID mới cho mỗi retry |

Đặt `publicationKey` từ các chiều xác định **đơn vị công bố**, có ranh giới tenant, ngày/cửa sổ, revision và quy tắc version rõ ràng. Nếu thay đổi input snapshot hoặc logic mà làm kết quả khác, hãy phát hành qua một **revision mới** hoặc cơ chế cập nhật có hợp đồng; không lặng lẽ ghi đè nội dung của khóa cũ.

**Không dùng attempt ID, process ID, timestamp lúc chạy hoặc UUID ngẫu nhiên làm publication key**: retry sẽ tạo khóa khác và không còn khả năng nhận diện cùng một công việc. Cũng không dùng riêng `contentFingerprint` làm key: hai ngày có doanh thu tình cờ giống nhau vẫn là hai công bố nghiệp vụ khác nhau.

### Tách danh tính lần thử và danh tính kết quả

~~~text
Logical work: tenant-a / customer-revenue / 2026-11-28 / r1
    ├── attempt-001 → timeout sau commit
    ├── attempt-002 → nhận diện ALREADY_PUBLISHED
    └── attempt-003 → vẫn ALREADY_PUBLISHED

Publication key:  cố định ở cả ba attempts
Attempt ID:       thay đổi ở mỗi lần thực hiện
Output đã commit: một snapshot, không thêm hàng trùng
~~~

**Fingerprint** được tính từ output với một cách mã hóa xác định: sắp xếp theo khóa, dùng cùng charset và đơn vị đo, chọn quy tắc làm tròn, ghi độ dài trường, bỏ các metadata biến đổi theo thời gian chạy. Nếu cần so sánh trên nhiều ngôn ngữ, phải công bố rõ định dạng canonical bytes và phiên bản của thuật toán hash.

## 4. Thiết kế luồng công bố an toàn

Trong thực hành batch, ta tách **tính toán kết quả** khỏi **đánh dấu kết quả đã có hiệu lực**:

~~~mermaid
flowchart TD
    A["Nguồn bất biến / input snapshot"] --> B["Pipeline thực<br/>normalize, filter, dedup, aggregate"]
    B --> C["Tạo output + fingerprint"]
    C --> D["Publish(publicationKey, output)"]
    D --> E{"Khóa chưa tồn tại?"}
    E -- "Có" --> F["Transaction:<br/>ghi manifest + tất cả rows"]
    F --> G["COMMIT"]
    E -- "Không" --> H{"Fingerprint trùng?"}
    H -- "Có" --> I["ALREADY_PUBLISHED<br/>không ghi thêm"]
    H -- "Không" --> J["CONFLICT<br/>điều tra hoặc revision mới"]
    G --> K["PUBLISHED<br/>kết quả nhìn thấy"]
~~~

Thiết kế này tạo ba kết quả rõ ràng: **PUBLISHED** (lần đầu đã commit), **ALREADY_PUBLISHED** (lần thử lại cùng nội dung) và **CONFLICT** (cùng identity nhưng dữ liệu khác). Lỗi bất thường khác như mất kết nối, lỗi ghi hoặc lỗi validation phải được báo để retry có kiểm soát.

Mỗi lần retry nên **đọc lại trạng thái công bố từ nơi lưu bền vững** trước khi quyết định có phải ghi tiếp. Trạng thái trong bộ nhớ của worker không đủ, vì worker có thể crash sau commit hoặc các attempt chạy trên máy khác nhau.

### Ba nguyên tắc quan trọng

1. **Atomicity:** hàng kết quả và dấu hiệu “đã công bố” phải xuất hiện cùng nhau, hoặc cùng không xuất hiện. Nếu nằm trong một database transactional, đặt chúng trong **một transaction**.
2. **Uniqueness:** nơi lưu cần ràng buộc duy nhất trên publication key. Chỉ kiểm tra `SELECT` xem chưa tồn tại rồi `INSERT` mà thiếu unique constraint sẽ có race khi hai worker cùng chạy.
3. **Consistency:** lặp lại cùng publication key nhưng nội dung khác phải được nhận diện. `ON CONFLICT DO NOTHING` đơn thuần có thể che giấu một lỗi tạo kết quả không ổn định.

## 5. Bài toán dữ liệu và oracle cho ca thực hành

Giả sử input của batch là các sự kiện đơn hàng đã được chụp thành một snapshot bất biến. Quy tắc:

- Chỉ nhận đơn `PAID`; chuẩn hóa mã khách hàng bằng `trim` và `toUpperCase(Locale.ROOT)`.
- Một `eventId` PAID chỉ được tính một lần; bản phát lại có cùng payload được bỏ qua. Trùng ID nhưng nội dung khác phải báo lỗi.
- Cộng `amountCents` bằng số nguyên `long` với `Math.addExact` để phát hiện overflow.
- Nhóm theo mã khách hàng và sắp xếp kết quả theo khóa.
- Công bố **snapshot của đúng một logical batch**, không cộng tăng vào bảng kết quả đã công bố.

Fixture:

| Sự kiện | Customer | Cent | Trạng thái | Xử lý |
|---|---|---:|---|---|
| e1 | ` a ` | 1.000 | PAID | A +1.000 |
| e2 | A | 500 | PAID | A +500 |
| e2 (phát lại y hệt) | A | 500 | PAID | Bỏ do trùng eventId |
| e3 | ` b ` | 1.200 | PAID | B +1.200 |
| e4 | B | 5.000 | VOID | Không tính |
| e5 | B | 300 | PAID | B +300 |

Kết quả logic:

| customerCode | totalCents |
|---|---:|
| A | 1.500 |
| B | 1.500 |

**Oracle cho publication:** sau 1, 2 hoặc 10 lần gọi cùng `publicationKey` và cùng hai hàng trên, nơi lưu vẫn có đúng **2 hàng kết quả**, không thêm bản sao; metadata chỉ có **một** publication. Nếu lần gọi tiếp theo cố xuất `A=1.700` dưới cùng key thì phải nhận **CONFLICT**, chứ không âm thầm bỏ qua hay ghi chồng.

## 6. Hiện thực bằng PostgreSQL và Java 17

Ví dụ này chọn **một PostgreSQL database** làm sink vì database hỗ trợ transaction và unique constraint. Đây là lựa chọn kỹ thuật cho bài thực hành, không có nghĩa phải dùng PostgreSQL cho mọi pipeline.

### 6.1. Schema có khóa duy nhất và manifest

~~~sql
CREATE TABLE published_batch (
    publication_key TEXT PRIMARY KEY,
    content_sha256   BYTEA NOT NULL,
    row_count        INTEGER NOT NULL CHECK (row_count >= 0),
    committed_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE published_customer_total (
    publication_key TEXT NOT NULL
        REFERENCES published_batch(publication_key),
    customer_code   TEXT NOT NULL,
    total_cents     BIGINT NOT NULL,
    PRIMARY KEY (publication_key, customer_code)
);
~~~

Ràng buộc `PRIMARY KEY(publication_key)` trên manifest ngăn hai lần công bố cùng khóa. Ràng buộc `PRIMARY KEY(publication_key, customer_code)` ngăn lặp khách hàng trong cùng snapshot. Quan trọng nhất, **manifest và tất cả hàng kết quả được ghi trong cùng transaction**: nếu insert hàng thứ hai lỗi, transaction rollback cả manifest lẫn hàng đầu.

Lệnh đọc có thể lấy tất cả hàng của một publication đã commit:

~~~sql
SELECT customer_code, total_cents
FROM published_customer_total
WHERE publication_key = 'tenant-a/customer-revenue/2026-11-28/r1'
ORDER BY customer_code;
~~~

Manifest là **bằng chứng bền vững về một lần công bố đã hoàn tất** trong database này. Nó chưa phải chứng cứ downstream ngoài database đã nhận được dữ liệu.

### 6.2. Tạo dữ liệu tổng hợp bằng Java Collections và Stream API

Đoạn code sau là phần xử lý của `SalesAggregation.java`. Nó xác định output trước khi gọi sink; xử lý lặp event độc lập với xử lý lặp publication:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class SalesAggregation {
    record Order(String eventId, String customerCode,
                 long amountCents, String status) {}

    record CustomerTotal(String customerCode, long totalCents) {}

    static List<CustomerTotal> aggregate(List<Order> source) {
        Map<String, Order> uniquePaidEvents = new LinkedHashMap<>();
        for (Order order : source) {
            if (order == null || order.status() == null) {
                throw new IllegalArgumentException("Missing event or status");
            }
            if (!"PAID".equalsIgnoreCase(order.status().trim())) {
                continue;
            }
            if (order.eventId() == null || order.eventId().isBlank()
                    || order.customerCode() == null
                    || order.customerCode().isBlank()
                    || order.amountCents() < 0) {
                throw new IllegalArgumentException("Invalid paid event");
            }
            Order existing = uniquePaidEvents.putIfAbsent(
                    order.eventId(), order);
            if (existing != null && !existing.equals(order)) {
                throw new IllegalArgumentException(
                        "Same eventId with different payload");
            }
        }

        Map<String, Long> totals = uniquePaidEvents.values().stream()
                .collect(Collectors.toMap(
                        o -> o.customerCode().trim()
                                .toUpperCase(Locale.ROOT),
                        Order::amountCents,
                        Math::addExact,
                        TreeMap::new
                ));

        return totals.entrySet().stream()
                .map(e -> new CustomerTotal(e.getKey(), e.getValue()))
                .toList();
    }
}
~~~

Code dùng `LinkedHashMap.putIfAbsent` để giữ lần xuất hiện đầu tiên của sự kiện PAID. Trong ví dụ, quy tắc "payload giống nhau" là `record.equals()` trên dữ liệu thô; hệ thống thật phải định nghĩa rõ những khác biệt nào được xem là tương đương sau chuẩn hóa. Trường hợp trạng thái thay đổi hoặc sự kiện điều chỉnh giá trị cần **event version/correction policy** riêng, không coi tất cả message cùng ID là phát lại giống nhau.

Danh sách đầu ra được sắp theo `customerCode` nhờ `TreeMap` và không phụ thuộc thứ tự của `HashMap`. Kết quả này là đầu vào cho fingerprint và thao tác công bố.

### 6.3. Publisher: một transaction, hai trạng thái thành công

Ví dụ `IdempotentPublisher.java` dưới đây sử dụng JDBC và `DataSource` do ứng dụng cung cấp. Cần PostgreSQL JDBC driver và một database thử nghiệm có hai bảng ở trên.

~~~java
import javax.sql.DataSource;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public final class IdempotentPublisher {
    public record CustomerTotal(String customerCode, long totalCents) {}

    public enum PublishOutcome {
        PUBLISHED, ALREADY_PUBLISHED
    }

    public static PublishOutcome publish(
            DataSource dataSource, String publicationKey,
            List<CustomerTotal> output) throws SQLException {

        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(output, "output");
        if (publicationKey == null || publicationKey.isBlank()) {
            throw new IllegalArgumentException("Empty publication key");
        }
        List<CustomerTotal> rows = List.copyOf(output);
        Set<String> keys = new HashSet<>();
        for (CustomerTotal row : rows) {
            if (row == null || row.customerCode() == null
                    || row.customerCode().isBlank()
                    || !keys.add(row.customerCode())) {
                throw new IllegalArgumentException(
                        "Invalid or duplicate customer code");
            }
        }
        byte[] fingerprint = fingerprint(rows);

        // Kết nối thuộc riêng lời gọi này; không chia sẻ transaction
        // với hoạt động nào khác trong application.
        try (Connection connection = dataSource.getConnection()) {
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);
            try {
                int created;
                try (PreparedStatement statement =
                             connection.prepareStatement("""
                                 INSERT INTO published_batch
                                     (publication_key, content_sha256, row_count)
                                 VALUES (?, ?, ?)
                                 ON CONFLICT (publication_key) DO NOTHING
                                 """)) {
                    statement.setString(1, publicationKey);
                    statement.setBytes(2, fingerprint);
                    statement.setInt(3, rows.size());
                    created = statement.executeUpdate();
                }

                if (created == 1) {
                    try (PreparedStatement statement =
                                 connection.prepareStatement("""
                                     INSERT INTO published_customer_total
                                         (publication_key, customer_code,
                                          total_cents)
                                     VALUES (?, ?, ?)
                                     """)) {
                        for (CustomerTotal row : rows) {
                            statement.setString(1, publicationKey);
                            statement.setString(2, row.customerCode());
                            statement.setLong(3, row.totalCents());
                            statement.addBatch();
                        }
                        statement.executeBatch();
                    }
                    connection.commit();
                    return PublishOutcome.PUBLISHED;
                }

                // Trường hợp đã tồn tại: không ghi lại các hàng.
                // So sánh dấu vân tay để phát hiện cùng key, khác nội dung.
                try (PreparedStatement statement =
                             connection.prepareStatement("""
                                 SELECT content_sha256, row_count
                                 FROM published_batch
                                 WHERE publication_key = ?
                                 """)) {
                    statement.setString(1, publicationKey);
                    try (ResultSet result = statement.executeQuery()) {
                        if (!result.next()) {
                            throw new SQLException(
                                    "Missing manifest after key conflict");
                        }
                        boolean same = result.getInt("row_count")
                                == rows.size()
                                && MessageDigest.isEqual(
                                        result.getBytes("content_sha256"),
                                        fingerprint);
                        if (!same) {
                            throw new SQLException(
                                    "Publication key reused for new content");
                        }
                    }
                }

                connection.commit();
                return PublishOutcome.ALREADY_PUBLISHED;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static byte[] fingerprint(List<CustomerTotal> rows) {
        final MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                    "SHA-256 is unavailable", exception);
        }

        // Domain separator: thay đổi định dạng canonical cần version mới.
        digest.update("customer-total-v1\0"
                .getBytes(StandardCharsets.UTF_8));
        rows.stream()
                .sorted(Comparator.comparing(CustomerTotal::customerCode))
                .forEach(row -> {
                    byte[] key = row.customerCode()
                            .getBytes(StandardCharsets.UTF_8);
                    digest.update(ByteBuffer.allocate(Integer.BYTES)
                            .putInt(key.length).array());
                    digest.update(key);
                    digest.update(ByteBuffer.allocate(Long.BYTES)
                            .putLong(row.totalCents()).array());
                });
        return digest.digest();
    }
}
~~~

**Lưu ý về việc ghép hai đoạn Java:** hai class dùng record `CustomerTotal` riêng để có thể đọc độc lập. Ở ứng dụng thật nên có **một model chung** hoặc chuyển đổi tường minh output của `SalesAggregation` thành danh sách `IdempotentPublisher.CustomerTotal` trước khi gọi `publish(...)`.

**Vì sao cách này hoạt động trong PostgreSQL?** `ON CONFLICT DO NOTHING` dựa trên unique constraint để phân xử khi hai transaction cùng insert một publication key. Với isolation `READ COMMITTED`, transaction thứ hai có thể phải đợi transaction đầu hoàn tất; sau khi phát hiện conflict, câu `SELECT` tiếp theo sẽ đọc manifest đã commit để so sánh fingerprint. Nếu transaction đầu rollback, lần sau có thể trở thành người ghi đầu tiên. Tất cả thao tác manifest và hàng kết quả của một lần công bố nằm trong **một transaction**.

**Giới hạn của ví dụ:** code tập trung vào một database PostgreSQL với trạng thái manifest không bị sửa/xóa ngoài quy trình, một publisher làm chủ transaction, và mọi consumer đọc dữ liệu đã commit. Nó chưa bảo đảm transaction xuyên database và broker; không định nghĩa quota, thời hạn lưu metadata idempotency, quyền xóa hay concurrency limit của toàn hệ thống. Đối với workload lớn, có thể cần staging và lệnh công bố một phiên bản thay cho insert từng hàng trực tiếp.

### 6.4. Minh họa kết quả khi gọi lại

~~~text
Key = tenant-a/customer-revenue/2026-11-28/r1
Output = [(A, 1500), (B, 1500)]

Lần 1:  publish(key, output) → PUBLISHED
Lần 2:  publish(key, output) → ALREADY_PUBLISHED
Lần 3:  publish(key, output) → ALREADY_PUBLISHED

DB: published_batch         = 1 hàng cho key
DB: published_customer_total = 2 hàng cho key

Lần 4:  publish(key, [(A, 1700), (B, 1500)])
        → SQLException: Publication key reused for new content
        → Giữ nguyên hai hàng của snapshot đã commit
~~~

Đối với **timeout ngay sau commit**, caller có thể không biết lần đầu đã thành công. Retry cùng key và dữ liệu sẽ trả `ALREADY_PUBLISHED`. Đó là lý do trạng thái ghi phải được kiểm tra ở **sink**, chứ không kết luận dựa vào response của lần thử trước.

## 7. Điều gì xảy ra ở từng điểm lỗi?

| Điểm lỗi | Trạng thái có thể xảy ra | Hành động an toàn |
|---|---|---|
| Trước khi tính xong | Chưa gọi publisher | Chạy lại cùng input snapshot |
| Sau khi tính xong, trước transaction | Chưa ghi gì | Tính lại hoặc tái sử dụng output đã xác minh |
| Sau khi insert manifest, trước insert kết quả | Transaction chưa commit | Rollback; retry cùng key |
| Sau khi insert một phần kết quả, trước commit | Dữ liệu tạm trong transaction | Rollback toàn bộ; không để consumer đọc uncommitted |
| Sau commit, trước khi nhận ACK | Có thể đã công bố nhưng caller không biết | Retry và nhận `ALREADY_PUBLISHED` |
| Hai worker cùng công bố một key | Unique constraint phân xử | Một publisher thắng; publisher còn lại xác minh fingerprint |
| Cùng key nhưng output khác | Xung đột dữ liệu/hợp đồng | Chặn ghi, điều tra hoặc tạo revision được phê duyệt |
| Publisher chết và scheduler chạy lại | Worker cũ có thể đã commit | Worker mới dùng lại logical key |

Một lỗi cần tránh là **đánh dấu "DONE" ở bảng điều phối trước khi sink commit**: nếu job chết sau khi đánh dấu, scheduler có thể bỏ qua một kết quả chưa được công bố. Ngược lại, ghi sink xong rồi cập nhật bảng điều phối **khác database** tạo khoảng hở có thể dẫn đến retry; cần để sink tự nhận diện công bố trùng, hoặc dùng transactional outbox/state machine phù hợp.

## 8. Khi nào dùng INSERT, UPSERT, versioned snapshot hoặc outbox?

| Kiểu kết quả | Chiến lược thường phù hợp | Cạm bẫy |
|---|---|---|
| Snapshot bất biến theo ngày/batch/revision | Publish key + manifest + transaction | Cùng key bị thay nội dung phải báo conflict |
| Bảng trạng thái mới nhất theo business key | UPSERT với phiên bản/sequence tăng đơn điệu | Update đến trễ có thể ghi đè kết quả mới bằng kết quả cũ |
| Số đếm/tổng cộng dồn | Dedup event trước `total += delta` hoặc lưu kết quả tuyệt đối | Retry `UPDATE value = value + delta` gây cộng hai lần |
| File / object storage | Ghi vào path tạm versioned, xác minh rồi commit/pointer swap | Rename/copy không mặc định atomic trên mọi storage |
| Database → broker | Transactional outbox + relay + consumer idempotent | Relay có thể phát lại sau timeout |
| Streaming nhiều partition | Checkpoint/transaction của engine + key/sequence ở sink | Chỉ khôi phục offset không bảo đảm sink không ghi trùng |

### 8.1. Snapshot bất biến và late event

Giả sử kết quả cửa sổ `[10:00, 10:05)` được công bố với revision `r1`. Một sự kiện đến muộn hợp lệ làm tổng thay đổi. **Không được dùng lại cùng key r1 rồi âm thầm ghi đè**. Có hai lựa chọn rõ ràng:

1. **Versioned snapshot:** xuất `r2` với bộ hàng mới và thay `current_revision` bằng thao tác kiểm soát; consumer chỉ xem revision hiện hành.
2. **Materialized upsert:** dùng khóa nghiệp vụ như `(tenant, windowStart, customerCode)` và update với điều kiện `incomingRevision > storedRevision` hoặc một sequence có thứ tự được định nghĩa; bản cũ đến muộn bị bỏ qua.

Nếu downstream lấy tất cả các revision rồi `SUM` thì doanh thu vẫn có thể bị tính hai lần dù **mỗi revision được công bố đúng một lần**. Vì vậy hợp đồng downstream phải quy định đọc snapshot **hiện hành**, đọc changelog theo semantics update, hoặc dùng revision để phân biệt sự kiện hiệu chỉnh.

### 8.2. Transactional outbox khi công bố sang nhiều hệ thống

Giả sử batch ghi kết quả vào database rồi phải gửi event `RevenueSnapshotPublished` tới broker. Không có transaction chung, hai thao tác độc lập có thể thất bại ở khoảng giữa.

~~~mermaid
flowchart LR
    A["Pipeline"] --> B["DB transaction:<br/>result + outbox event"]
    B --> C["Commit DB"]
    C --> D["Outbox relay<br/>có thể retry"]
    D --> E["Message broker"]
    E --> F["Consumer:<br/>dedup theo eventId"]
    F --> G["Downstream result"]
~~~

Trong **một transaction database**, lưu cả snapshot và outbox row với `eventId` xác định (ví dụ dựa trên publication key và loại sự kiện). Relay đọc outbox và gửi ít nhất một lần. Nếu broker đã nhận nhưng relay chết trước khi đánh dấu gửi thành công, relay sẽ gửi lại; consumer cần ràng buộc duy nhất theo `eventId` hoặc một cách cập nhật idempotent.

Outbox giúp không mất thông báo do khoảng hở giữa việc ghi kết quả và tạo sự kiện, nhưng **không tự mang lại exactly-once delivery** qua broker và consumer. Dữ liệu kết quả và thông báo chỉ có cùng transaction nếu cùng nằm trong database ban đầu; những side effect downstream phải tự có cơ chế chống lặp.

### 8.3. Fencing khi chạy song song

Với nhiều worker, retry có thể gặp một worker cũ vẫn đang xử lý. Unique constraint bảo vệ đúng **một publication key** trong ví dụ PostgreSQL; nhưng nếu worker cũng ghi file tạm, cập nhật pointer hoặc gọi API bên ngoài, cần bảo vệ những side effect đó.

Một cơ chế **fencing token** cấp generation tăng dần cho worker có quyền ghi. Sink kiểm tra generation ngay trong ranh giới thao tác ghi; writer với generation cũ bị từ chối. Lease chỉ ở phía scheduler chưa đủ nếu request cũ vẫn có thể tới đích sau khi lease hết hạn.

## 9. Kết hợp với batch, streaming và xử lý phân tán

### Batch: chốt input, xử lý và công bố theo revision

Một lần chạy có thể chọn input snapshot `orders-snapshot-42`, lọc bản ghi lỗi, chuẩn hóa mã khách hàng, join bảng tỷ giá theo một phiên bản cố định, rồi tổng hợp. Muốn retry tạo output giống nhau, cần **cố định cả dữ liệu tham chiếu** và quy tắc làm tròn, múi giờ, thứ tự khi quy tắc có phụ thuộc thứ tự. Cùng ngày nhưng nguồn mới nhận thêm dữ liệu là **một revision logic khác** hoặc phải xử lý theo hợp đồng backfill.

Khi tính bằng Java Streams song song, phép gom nhóm phải sử dụng phép kết hợp phù hợp. Không nên dùng phép cộng `double` không kiểm soát cho tổng tiền; với dữ liệu nhạy cảm về số học, chọn `long` theo đơn vị nhỏ nhất cùng `Math.addExact` hoặc `BigDecimal` với chính sách scale/rounding nhất quán.

### Streaming: kết quả theo cửa sổ và lần cập nhật

Trong streaming, cùng một window có thể phát **nhiều bản cập nhật có chủ đích** trước và sau watermark, tùy allowed lateness và trigger. Publication key phải phân biệt:

- Window identity: `(tenant, key, windowStart, windowEnd)`.
- Thứ tự cập nhật: `revision`, sequence hoặc checkpoint generation theo hợp đồng.
- Tính duy nhất của output: key và revision, **không** dùng thời điểm worker gửi request.

Nếu dùng changelog, một bản cập nhật sau có thể **thay thế** bản trước, không cộng thêm như sự kiện bán hàng mới. State dedup phải giữ đủ lâu để tránh phát lại theo replay horizon; TTL quá ngắn có thể khiến event cũ bị tính lại. Watermark giải quyết tiến độ event time, không thay thế bảo đảm công bố idempotent ở sink.

### Phân tán: không suy từ “mỗi task chạy một lần”

Một partition có thể retry, rescale hoặc chuyển sang worker khác. Tham chiếu `taskAttemptId` chỉ định danh lần thực thi, không phải kết quả logic. Cần định danh đầu ra bằng partition/window/revision phù hợp, rồi dùng sink commit protocol, transaction hoặc manifest ở tầng công bố cuối.

Với sink viết file, thực hành thường là ghi mỗi attempt vào vùng staging riêng, validate, sau đó chỉ công bố **một manifest phiên bản** theo quy tắc commit của hệ lưu trữ. Không dựa vào tên file ngẫu nhiên hoặc mặc định thao tác `rename` trên mọi object store có tính nguyên tử giống hệ file POSIX.

## 10. Thiết kế kiểm thử: cố ý tạo retry và crash

Kiểm thử happy path chỉ chứng minh lần đầu hoạt động. Bảo đảm không trùng phải được kiểm tra khi có **lỗi và chạy lại**.

| Test | Cách thực hiện | Oracle |
|---|---|---|
| Công bố đầu tiên | Gọi `publish(key, rows)` trên database rỗng | `PUBLISHED`, 1 manifest và đúng N hàng |
| Retry tuần tự | Gọi lại cùng key và cùng rows nhiều lần | `ALREADY_PUBLISHED`, số hàng không đổi |
| Khác thứ tự hàng | Đảo thứ tự rows nhưng giữ nội dung | Hash canonical bằng nhau, không tạo publication mới |
| Cùng key khác nội dung | Thay một số tiền | `CONFLICT`, dữ liệu gốc không bị thay |
| Lỗi giữa transaction | Inject lỗi sau manifest hoặc giữa các insert | Rollback sạch; lần sau có thể publish |
| Mất ACK sau commit | Commit đã xảy ra nhưng caller giả lập timeout | Retry nhận diện đã công bố, không ghi thêm |
| Hai worker đồng thời | Hai connection gọi cùng key | Một lần commit; attempt còn lại nhận diện hoặc báo xung đột phù hợp |
| Input event trùng | e2 xuất hiện nhiều lần trong fixture | Tổng A/B đúng, không nhân đôi từ nguồn |
| Output rỗng | Batch hợp lệ nhưng không có hàng đủ điều kiện | Manifest có row_count 0 nếu hợp đồng cho phép |
| Recompute có thay đổi | Cùng logical batch nhưng snapshot nguồn hoặc logic đổi | Tạo revision hợp lệ mới; không giả làm retry |
| Streaming late event | Window có cập nhật r1 rồi r2 | Consumer nhìn bản hiện hành đúng, không cộng cả hai snapshot |
| Outbox relay retry | Relay phát cùng event nhiều lần | Consumer downstream xử lý hiệu lực một lần |

Với PostgreSQL, nên chạy các ca transaction và concurrency trên **database thử nghiệm thật** (chẳng hạn PostgreSQL trong Testcontainers) để kiểm chứng hành vi `ON CONFLICT`, isolation và rollback. Mock `DataSource` không thể chứng minh các bảo đảm đồng thời của database.

Có thể truy vấn hậu điều kiện:

~~~sql
SELECT COUNT(*) AS rows_published,
       SUM(total_cents) AS sum_cents
FROM published_customer_total
WHERE publication_key = 'tenant-a/customer-revenue/2026-11-28/r1';

-- Kỳ vọng fixture: rows_published = 2, sum_cents = 3000.
~~~

Sau lỗi, không chỉ kiểm tra bảng kết quả; kiểm tra **manifest, hàng đầu ra và thông báo downstream** nếu có. Dùng một `Clock` cố định và fixture bất biến giúp tái lập các tình huống chạy lại theo cửa sổ thời gian.

## 11. Quan sát vận hành và khắc phục khi có xung đột

Một pipeline có thể vẫn ở trạng thái RUNNING dù cứ liên tục gửi lại cùng kết quả hoặc âm thầm bỏ qua output mới. Theo dõi:

| Metric hoặc log có cấu trúc | Ý nghĩa |
|---|---|
| `publish_attempt_total` | Tổng số lần thử, bao gồm retry |
| `publish_first_commit_total` | Lần công bố mới đã commit |
| `publish_already_exists_total` | Retry đã được nhận diện |
| `publish_conflict_total` | Cùng key có nội dung khác |
| `publish_failure_total{reason}` | Lỗi database, timeout, validate, transaction |
| `publish_latency_seconds` | Thời gian từ yêu cầu tới kết quả được xác nhận |
| `pending_publications` | Số batch đủ điều kiện nhưng chưa được công bố |
| `outbox_pending / outbox_retry_total` | Tiến độ chuyển thông báo downstream |
| `duplicate_event_total` | Sự kiện input trùng được loại đúng chính sách |
| Kiểm kê theo `publicationKey`, revision và manifest | Đối chiếu phiên bản logic với output đã commit |

Nhãn metric nên có cardinality hữu hạn như tên pipeline, version và kết quả công bố; `publicationKey` hoặc `eventId` chi tiết phù hợp hơn với log/trace đã kiểm soát truy cập. Không ghi payload nhạy cảm vào log để giải thích vì sao fingerprint khác.

Khi gặp `CONFLICT`, vận hành cần xác định **input snapshot**, phiên bản thuật toán, bảng tham chiếu, cấu hình timezone/rounding và revision của hai lần chạy. Nếu đây là một lần hiệu chỉnh dữ liệu có chủ đích, tạo revision mới và cập nhật pointer/changelog theo hợp đồng. Nếu khác biệt ngoài ý muốn, khoanh vùng và sửa pipeline; không xóa manifest để “cho phép chạy lại” khi chưa đánh giá ảnh hưởng downstream.

## 12. Bài tập mở rộng

**Tình huống:** Một hệ thống bán hàng có batch tổng hợp theo ngày và streaming dashboard theo cửa sổ 5 phút. Event từ broker được giao ít nhất một lần; đơn hàng có thể đến muộn; một worker có thể chết giữa lúc gửi kết quả.

1. Định nghĩa `publicationKey` cho batch ngày và cho snapshot window streaming. Phân biệt attempt, input version và revision.
2. Dùng fixture ở mục 5 bổ sung một event PAID trùng ID nhưng có amount khác. Xác định quy tắc xử lý và assertion.
3. Thiết kế bảng manifest và kết quả cho hai tenant; chứng minh không có trùng key giữa tenant.
4. Vẽ transaction boundary cho ghi kết quả, cập nhật trạng thái “DONE” và gửi thông báo ra broker. Nếu không có transaction chung, bổ sung outbox.
5. Giả lập mất ACK sau commit rồi khởi chạy lại batch với cùng publication key. Kiểm tra bảng và trạng thái của lần retry.
6. Cho một late event làm thay đổi tổng của cửa sổ đã công bố. Thiết kế revision mới và truy vấn để dashboard chỉ nhìn bản hiện hành.
7. Nêu ranh giới “hiệu lực một lần” mà hệ thống thực sự bảo đảm; chỉ rõ những adapter hoặc consumer nào còn cần cơ chế dedup.

Một bài làm đạt yêu cầu phải có **bất biến nghiệp vụ**, cấu trúc key, sơ đồ commit/retry, test failure injection và truy vấn kiểm chứng số lượng kết quả cuối. Tài liệu hóa cả trường hợp công bố đã thành công nhưng người gọi không nhận được xác nhận.

## 13. Checklist trước khi đưa vào vận hành

- [ ] Đơn vị công bố logic được mô tả rõ theo tenant, dataset, thời gian, revision và phiên bản xử lý khi cần.
- [ ] Publication key ổn định qua retry; attempt ID chỉ dùng để truy vết.
- [ ] Nguồn và tham chiếu được cố định khi cần tái tạo kết quả; output có canonical fingerprint.
- [ ] Sink có unique constraint/commit protocol đủ mạnh; không chỉ dựa vào `SELECT` rồi `INSERT`.
- [ ] Manifest và kết quả có cùng transaction hoặc cơ chế công bố tương đương đã kiểm chứng.
- [ ] Retry sau timeout/commit không tạo thêm hàng hay tăng tổng.
- [ ] Cùng key khác fingerprint bị báo xung đột, không âm thầm ghi đè.
- [ ] Late event, correction và backfill có revision/sequence rõ ràng và consumer xử lý đúng phiên bản.
- [ ] Nguồn streaming, state dedup, checkpoint và sink có ranh giới bảo đảm được mô tả chính xác.
- [ ] Nếu có broker/downstream, outbox/consumer idempotency được kiểm thử dưới retry.
- [ ] Có test crash, lỗi giữa transaction, concurrent attempts và mất ACK sau commit.
- [ ] Metric phân biệt lần commit đầu, retry, conflict, failure và backlog; có runbook xử lý.

Một pipeline đúng cần bảo vệ **cả phép tính lẫn thao tác công bố**. Khi cùng công việc logic luôn có một khóa ổn định, sink ghi kết quả bằng transaction có ràng buộc duy nhất và retry kiểm tra trạng thái đã commit, hệ thống có thể chạy lại batch, khởi động lại consumer hoặc điều phối lại worker mà không khiến kết quả đã công bố bị nhân đôi. Với nhiều hệ thống và streaming cập nhật liên tục, giữ nguyên nguyên tắc này nhưng mở rộng hợp đồng bằng revision, state, commit protocol, outbox và consumer idempotency.
