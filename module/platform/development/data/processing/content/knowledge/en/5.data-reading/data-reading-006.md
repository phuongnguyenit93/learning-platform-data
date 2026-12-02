# Chọn ảnh chụp dữ liệu nhất quán khi nguồn đang thay đổi

Trong một pipeline xử lý dữ liệu, đọc được từng bản ghi hợp lệ chưa bảo đảm **toàn bộ tập dữ liệu đã đọc đại diện cho một trạng thái có thật**. Một bước đọc bảng đơn hàng lúc 09:00, sau đó đọc bảng chi tiết lúc 09:03 có thể ghép đơn hàng cũ với chi tiết mới. Việc phân trang một bảng đang được cập nhật có thể bỏ sót hoặc đọc trùng dòng. Nếu dùng dữ liệu ấy để lọc, join, gom nhóm và tổng hợp, kết quả đôi khi vẫn chạy thành công nhưng không thể đối soát với bất kỳ thời điểm thực tế nào.

Trong chương **Đọc dữ liệu** của module **DATA_PROCESSING**, mục tiêu là chọn cách đọc tạo ra **ảnh chụp (snapshot) phù hợp với yêu cầu nhất quán** khi nguồn liên tục ghi, sửa hoặc xóa. Java Collections và Stream API giúp xử lý tập kết quả; JDBC và cơ chế lưu trữ của nguồn mới quyết định những phiên bản dữ liệu nào được phép nhìn thấy. Với streaming, CDC và xử lý phân tán, cần thêm ranh giới tiến độ, trạng thái, checkpoint và quy tắc đồng bộ giữa các nguồn.

## 1. “Ảnh chụp nhất quán” nghĩa là gì?

Hãy xét trạng thái dữ liệu ở từng thời điểm. Một **ảnh chụp nhất quán theo thời điểm** là tập các phiên bản bản ghi tương ứng với **một ranh giới quan sát đã định nghĩa**, ví dụ một database snapshot được tạo bởi MVCC ở thời điểm logic của giao dịch đọc. Một công đoạn có thể truy vấn nhiều trang hoặc nhiều bảng mà vẫn nhìn vào cùng ranh giới ấy.

Giả sử hệ thống có một đơn hàng, tổng tiền và hai dòng chi tiết:

| Thời điểm | Dữ liệu tại nguồn | Kết quả nếu đọc lệch thời điểm |
|---|---|---|
| T0 | `order.total=100`; chi tiết `40 + 60` | Dữ liệu khớp |
| T1 | Pipeline đọc bảng `orders`, lấy `total=100` | Đã giữ phần đầu của bản cũ |
| T2 | Giao dịch khác cập nhật nguyên tử cả đơn và chi tiết thành `total=150`, `90 + 60` | Trạng thái mới hợp lệ |
| T3 | Pipeline đọc `order_items`, lấy `90 + 60` | Ghép `100` với `150`, sai đối soát |

Hai câu lệnh đọc riêng lẻ đều có thể thành công; lỗi nằm ở việc **kết hợp hai phiên bản không thuộc cùng trạng thái**. Một snapshot phù hợp phải bảo đảm các câu lệnh đó thấy cùng một trạng thái dữ liệu, **trong phạm vi bảo đảm của nguồn**.

Không nên đồng nhất các khái niệm sau:

| Khái niệm | Ý nghĩa |
|---|---|
| **Nhất quán theo snapshot** | Các bản ghi được đọc theo cùng điểm nhìn hoặc phiên bản được nguồn xác nhận |
| **Đầy đủ (completeness)** | Không thiếu bản ghi thuộc phạm vi dữ liệu đã thỏa thuận |
| **Mới nhất (freshness)** | Khoảng trễ giữa thời điểm phản ánh và thời điểm người dùng nhận kết quả |
| **Đúng ngữ nghĩa nghiệp vụ** | Đúng mã trạng thái, đơn vị, tiền tệ, múi giờ, quy tắc join và thời điểm hiệu lực |
| **Có thể tái lập (reproducibility)** | Đọc lại được đúng phiên bản dữ liệu và quy tắc xử lý đã dùng |

Một snapshot có thể rất nhất quán nhưng đã cũ. Nó cũng có thể bỏ sót sự kiện đến muộn **theo phạm vi hoàn tất nghiệp vụ**, dù hệ thống đã chụp đúng trạng thái nguồn. Vì vậy cần định nghĩa cả ranh giới kỹ thuật lẫn ý nghĩa nghiệp vụ.

## 2. Điều gì có thể hỏng khi nguồn thay đổi giữa các lượt đọc?

### 2.1. Đọc lại thấy giá trị khác và tập bản ghi thay đổi

- **Non-repeatable read:** cùng một dòng được đọc hai lần nhưng giữa hai lần có giao dịch khác sửa rồi commit, khiến kết quả khác nhau.
- **Phantom:** truy vấn cùng điều kiện hai lần có thêm/bớt bản ghi vì giao dịch khác insert/delete/update thuộc điều kiện.
- **Read skew:** đọc những phần liên quan tại các thời điểm khác nhau, khiến phép đối soát không còn đúng như ví dụ đơn hàng.
- **Đọc trùng hoặc bỏ sót khi phân trang:** vị trí dòng trên các trang thay đổi do insert/delete hoặc cách sắp xếp thiếu ổn định.

Ví dụ truy vấn:

```sql
-- Lần 1
SELECT id, amount_cents FROM payments
ORDER BY created_at DESC LIMIT 100 OFFSET 0;

-- Lần 2, sau khi có payment mới được chèn lên đầu danh sách
SELECT id, amount_cents FROM payments
ORDER BY created_at DESC LIMIT 100 OFFSET 100;
```

Nếu có bản ghi mới trước trang đầu, vị trí các bản ghi cũ bị đẩy xuống: bản ghi ở cuối trang đầu có thể lặp lại ở trang hai. Nếu có xóa, có thể có khoảng trống. Ngoài ra, `ORDER BY created_at` không đủ xác định thứ tự duy nhất nếu nhiều bản ghi trùng thời gian. Một khóa sắp xếp ổn định như `(created_at, id)` giúp phân trang xác định, nhưng **không tự tạo snapshot**.

### 2.2. Đọc tập lớn bằng nhiều truy vấn không mặc nhiên tạo một snapshot

Các ví dụ sau **chưa đủ để cam kết cùng một điểm nhìn**:

- Gọi `SELECT` nhiều lần trong transaction `READ COMMITTED` nếu engine cho snapshot riêng ở từng statement.
- Mở nhiều kết nối JDBC, mỗi kết nối đọc một bảng, rồi gộp kết quả; transaction riêng không tự chia sẻ snapshot.
- Dùng `OFFSET/LIMIT` hoặc keyset pagination trong nhiều HTTP request mà API không có snapshot token.
- Đọc hai file “cập nhật gần cùng lúc” dựa vào tên file hoặc `lastModified`.
- Lấy offset cuối của mỗi Kafka partition rồi gọi đó là một ảnh chụp trạng thái nghiệp vụ liên bảng.
- Gọi `stream().toList()` và cho rằng Java đã chụp ảnh nhất quán của database đang thay đổi.

Điểm chung: **thao tác thu thập dữ liệu và bảo đảm chọn phiên bản dữ liệu là hai trách nhiệm khác nhau**.

## 3. Xác định hợp đồng snapshot trước khi chọn kỹ thuật

Một hợp đồng đọc nên trả lời những câu hỏi sau:

1. **Phạm vi:** một bảng, nhiều bảng trong cùng database, nhiều shard, hay nhiều hệ thống độc lập? Có cần gồm cả bảng tham chiếu giá, tỷ giá, danh mục?
2. **Điểm chốt:** snapshot theo transaction, commit sequence/LSN, phiên bản export, timestamp lịch sử được nguồn hỗ trợ, manifest hay một tập offset?
3. **Tập dữ liệu:** lọc theo khoảng ngày/event-time, trạng thái, tenant, khóa nghiệp vụ nào? Dữ liệu xóa có nằm trong phạm vi đối soát không?
4. **Tính nguyên tử:** cần cùng thấy các cập nhật của một transaction liên bảng hay chỉ cần dữ liệu chốt theo từng nguồn?
5. **Mức mới:** chấp nhận trễ bao lâu? Kết quả có được gắn `asOf` hoặc `snapshotId` để người dùng biết điểm nhìn không?
6. **Tài nguyên:** snapshot tồn tại bao lâu? Transaction dài có ảnh hưởng vacuum, log retention, bộ nhớ hoặc tốc độ ghi không?
7. **Khôi phục:** job hỏng giữa trang 17 sẽ đọc lại từ cùng snapshot hay khởi động lại bằng snapshot khác?
8. **Chuyển tiếp sang stream:** cần bắt những thay đổi xảy ra trong lúc backfill thế nào để không hở hoặc tính trùng?
9. **Dữ liệu tham chiếu:** schema, quy tắc đơn vị, khóa join và bảng tra cứu được cố định theo phiên bản nào?
10. **Bằng chứng:** cần lưu ID/phiên bản snapshot, số bản ghi, tổng kiểm soát và tiến độ đọc nào?

Hợp đồng có thể ghi rõ: “Đọc toàn bộ payment ở trạng thái `SETTLED`, các bản ghi phải thuộc một snapshot transaction của database PostgreSQL; báo cáo lưu mã lần đọc; tính tổng bằng `amount_cents`, chỉ công bố khi đã đọc đủ tất cả trang và commit kết quả ở sink”. Đây là một phát biểu có thể kiểm tra; câu “đọc bảng nhanh nhất có thể” thì không.

## 4. Chọn cơ chế theo loại nguồn dữ liệu

| Nguồn | Cơ chế thường dùng | Nhất quán có thể đạt | Giới hạn cần xác minh |
|---|---|---|---|
| **Database có MVCC** | Read transaction dùng mức cô lập có snapshot ổn định; snapshot export | Nhiều query trong cùng điểm nhìn thuộc phạm vi transaction/snapshot | Phụ thuộc engine, isolation, thời gian giữ transaction, phạm vi kết nối |
| **Database hỗ trợ time travel** | Truy vấn `AS OF` theo version/timestamp được hệ thống quản lý | Đọc lại trạng thái lịch sử theo chính sách retention | Mốc lịch sử còn tồn tại không, các bảng dùng cùng mốc không |
| **Kho dữ liệu có snapshot/transactional table** | Table version hoặc commit ID | Nhiều file của một table version nhất quán | Thay đổi schema/metadata, quy tắc đa bảng, retention |
| **File/object storage** | File bất biến + manifest liệt kê các object/version đã chốt | Tập file xác định, kiểm tra được sự đầy đủ | Manifest có được publish nguyên tử không; object có bị sửa/xóa không |
| **REST/GraphQL API** | Snapshot token, export job version, cursor gắn vào snapshot | Phân trang ổn định nếu API cam kết | Thời hạn token, quyền truy cập, trường hợp hết hạn giữa job |
| **Append-only log** | Vị trí đọc theo offset từng partition, commit boundary phù hợp | Phạm vi sự kiện trong log được định nghĩa | Offset theo partition không tự là trạng thái giao dịch đồng bộ nhiều nguồn |
| **Database + CDC** | Snapshot/backfill phối hợp với vị trí CDC theo cơ chế của nguồn | Cơ sở ban đầu nhất quán và tiếp tục nhận thay đổi | Cần chống hở/đếm trùng, áp dụng update/delete theo thứ tự |

**Không có một kỹ thuật đúng cho mọi nguồn.** Nếu chỉ chạy phép lọc từng bản ghi không phụ thuộc trạng thái khác, có thể không cần snapshot toàn cục. Nếu phải đối soát số dư hay join nhiều bảng để xuất báo cáo tài chính, ranh giới nhất quán mạnh thường là một yêu cầu thiết yếu.

## 5. Snapshot khi đọc database: transaction và MVCC

### 5.1. Mức cô lập và phạm vi cam kết

Nhiều database lưu các phiên bản hàng để người đọc và người ghi có thể cùng hoạt động. **MVCC (Multi-Version Concurrency Control)** cho phép query chọn phiên bản hàng thích hợp theo snapshot của mình; nhưng quy tắc tạo và giữ snapshot tùy mức cô lập cùng engine.

| Isolation | Ý nghĩa thường gặp đối với pipeline đọc | Lưu ý |
|---|---|---|
| `READ UNCOMMITTED` | Có thể đọc dữ liệu chưa commit ở hệ quản trị cho phép | Không dùng cho báo cáo cần dữ liệu đã xác nhận |
| `READ COMMITTED` | Tránh đọc dữ liệu chưa commit; mỗi statement có thể thấy phiên bản mới | Trên PostgreSQL, mỗi statement có snapshot mới; nhiều statement không cùng điểm nhìn |
| `REPEATABLE READ` | Giữ ổn định nhiều quan sát trong transaction tại một số engine | **Phải đọc tài liệu DB cụ thể**: ngữ nghĩa phantom/snapshot khác nhau giữa hệ |
| `SERIALIZABLE` | Mục tiêu là kết quả tương đương một thứ tự tuần tự hợp lệ của transaction | Có thể phải retry transaction khi serialization failure; không miễn trừ quy tắc nghiệp vụ |

Trong **PostgreSQL**, transaction `REPEATABLE READ` nhìn một snapshot nhất quán cho các truy vấn tiếp theo trong transaction, kể từ snapshot được thiết lập cho truy vấn phù hợp đầu tiên. Vì thế có thể đọc nhiều trang và nhiều bảng liên quan dưới cùng điểm nhìn. Không được suy rộng rằng tên mức cô lập `REPEATABLE READ` có bảo đảm hoàn toàn giống nhau trên mọi DBMS. Cũng không nên coi snapshot isolation là kiểm chứng mọi bất biến nghiệp vụ: khi **ghi**, một số thiết kế có thể gặp write skew và cần `SERIALIZABLE` hoặc khóa/constraint tương ứng.

### 5.2. Ví dụ Java 17 + JDBC: đọc nhiều trang trong một snapshot

Ví dụ này **giả định PostgreSQL**, schema `payments(id BIGINT PRIMARY KEY, customer_id TEXT, amount_cents BIGINT, status TEXT)`, `id > 0` và tất cả `amount_cents` đã được chuẩn hóa cùng một đồng tiền. Mục tiêu là tính tổng tiền của payment có `status='SETTLED'` theo khách hàng; kết quả phản ánh cùng một snapshot, ngay cả khi transaction khác tiếp tục insert/update/delete.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HashMap;
import java.util.Map;
import javax.sql.DataSource;

record SnapshotTotals(Map<String, Long> centsByCustomer, long rowCount) {}

class SnapshotPaymentReader {
    private static final int PAGE_SIZE = 500;

    static SnapshotTotals read(DataSource source) throws SQLException {
        try (Connection conn = source.getConnection()) {
            // Cấu hình phải được đặt trước truy vấn đầu tiên của transaction.
            conn.setReadOnly(true);
            conn.setTransactionIsolation(Connection.TRANSACTION_REPEATABLE_READ);
            conn.setAutoCommit(false);

            Map<String, Long> totals = new HashMap<>();
            long count = 0;
            long lastId = 0; // Hợp đồng nguồn bảo đảm id dương.
            String sql = """
                SELECT id, customer_id, amount_cents
                  FROM payments
                 WHERE status = 'SETTLED' AND id > ?
                 ORDER BY id
                 LIMIT ?
                """;

            try {
                try (PreparedStatement ps = conn.prepareStatement(sql)) {
                    while (true) {
                        ps.setLong(1, lastId);
                        ps.setInt(2, PAGE_SIZE);
                        int pageRows = 0;

                        try (ResultSet rs = ps.executeQuery()) {
                            while (rs.next()) {
                                long id = rs.getLong("id");
                                String customerId = rs.getString("customer_id");
                                long cents = rs.getLong("amount_cents");
                                if (customerId == null || customerId.isBlank()
                                        || rs.wasNull() || cents < 0) {
                                    throw new IllegalStateException(
                                        "Invalid canonical payment, id=" + id);
                                }
                                totals.merge(customerId, cents, Math::addExact);
                                count = Math.addExact(count, 1L);
                                lastId = id;
                                pageRows++;
                            }
                        }
                        if (pageRows < PAGE_SIZE) {
                            break;
                        }
                    }
                }
                conn.commit();
                return new SnapshotTotals(Map.copyOf(totals), count);
            } catch (SQLException | RuntimeException ex) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }
}
```

Giải thích vì sao ví dụ giữ được một điểm nhìn (theo giả định PostgreSQL):

1. Các truy vấn đọc page chạy trên **cùng một `Connection`** và cùng một read-only transaction với `REPEATABLE READ`; giao dịch khác commit sau khi snapshot được thiết lập không làm thay đổi tập nhìn thấy.
2. `id` là khóa duy nhất và tăng trong thứ tự sắp xếp; mỗi page dùng `id > lastId` nên không lặp lại ID đã đọc. Chỉ số `id` cần là khóa ổn định, không bị tái sử dụng theo cách phá hợp đồng.
3. `ORDER BY id` xác định thứ tự duy nhất; `LIMIT` chia dữ liệu để tránh phải tải tất cả bản ghi vào một `List`.
4. `Math.addExact` phát hiện tràn số; dữ liệu sai miền bị từ chối thay vì đi vào tổng. `Map.copyOf` giúp kết quả được trả về không bị sửa qua reference của map.
5. Chỉ xuất `SnapshotTotals` **sau khi đọc hết và commit**; lỗi ở page giữa khiến transaction rollback và không công bố tổng thiếu.

**Giới hạn của code:** đây là ví dụ dạy cách đọc nhất quán, không phải thư viện ingestion hoàn chỉnh. Nó giả định `id` dương và ổn định, dữ liệu đã được chuẩn hóa, một database PostgreSQL, một kết nối/transaction. Nó gom kết quả theo số khóa trong bộ nhớ, nên cần thiết kế spill hoặc tổng hợp phía DB cho số khóa rất lớn. Nếu cần đọc nhiều bảng, đặt **các truy vấn liên quan trong cùng transaction**. Một transaction `REPEATABLE READ` riêng trên một kết nối khác không mặc nhiên chia sẻ cùng snapshot.

Không nên giữ transaction đọc mở quá lâu: snapshot dài có thể giữ phiên bản hàng cũ, làm tăng áp lực vacuum/storage và ảnh hưởng vận hành. Khi tập rất lớn, cân nhắc **export snapshot** hoặc phương án nguồn hỗ trợ để tách việc đọc khỏi transaction dài; cơ chế chia snapshot cho nhiều kết nối và thời hạn hợp lệ phải dùng đúng API của nguồn. Cần cấu hình query timeout, theo dõi thời gian giữ transaction và thông lượng để quyết định ngưỡng phù hợp.

### 5.3. Keyset pagination giúp ổn định vị trí, nhưng không thay isolation

Trong ví dụ, trang sau dùng khóa `id > lastId` thay vì `OFFSET`. Cách đó tránh một lớp lỗi do vị trí thay đổi và thường hiệu quả hơn với index. Tuy nhiên, **nếu mỗi trang chạy ở một snapshot khác**, keyset vẫn có thể bỏ bản ghi vừa được cập nhật sang điều kiện lọc, hoặc đưa vào một bản ghi mới không thuộc điểm nhìn trang đầu. Do đó:

```text
Ảnh chụp nhất quán = bảo đảm phiên bản từ nguồn
Phân trang ổn định    = thứ tự duy nhất + cursor/khóa tiếp theo
Đọc đầy đủ           = tiêu chí hoàn tất + kiểm tra/đối soát
```

Ba thuộc tính hỗ trợ nhau nhưng **không thể thay thế nhau**.

## 6. Đọc file và object storage: manifest bất biến

Một pipeline batch có thể nhận 1.000 file Parquet/CSV trong một thư mục. Nếu writer vẫn đang sinh file, thao tác `list` có thể lấy một tập chưa hoàn chỉnh; nếu file cũ bị ghi đè trong lúc đọc, dữ liệu có thể thay đổi giữa các lượt mở.

Một thiết kế phổ biến là: ghi các file dữ liệu như **object bất biến**, kiểm tra hoàn tất, rồi **publish một manifest** tham chiếu chính xác tới phiên bản file được phép đọc.

```text
Writer:
  data/part-0001-<version>.parquet
  data/part-0002-<version>.parquet
  ...
  manifests/batch-20261129-v3.json   <- chứa danh sách object + version/checksum
  latest-manifest pointer            <- publish sau khi file hoàn tất

Reader:
  (1) đọc manifest version v3 đúng một lần
  (2) chỉ đọc object được manifest chỉ rõ
  (3) xác minh version/checksum/rowCount theo hợp đồng
  (4) tổng hợp và ghi kết quả kèm snapshotId=v3
```

Manifest minh họa:

```json
{
  "snapshotId": "batch-20261129-v3",
  "schemaVersion": 2,
  "businessDate": "2026-11-29",
  "objects": [
    {
      "path": "data/part-0001-v3.parquet",
      "version": "obj-version-a",
      "rows": 1000,
      "sha256": "checksum-calculated-at-publish"
    },
    {
      "path": "data/part-0002-v3.parquet",
      "version": "obj-version-b",
      "rows": 800,
      "sha256": "checksum-calculated-at-publish"
    }
  ],
  "totalRows": 1800
}
```

Các chuỗi `version` và `sha256` ở trên là **giá trị chỗ trống minh họa**, khi triển khai phải dùng định danh phiên bản và checksum thực. `totalRows` là số dòng trước các phép lọc nghiệp vụ nếu hợp đồng quy định như vậy.

**Điều kiện của mô hình này:** manifest phải được publish theo quy tắc nguyên tử phù hợp với nơi lưu; mỗi object được trỏ tới phải có thể đọc theo đúng phiên bản đã công bố; manifest không được sửa lặng lẽ. Nếu writer dùng tên cố định và ghi đè object không có versioning, manifest chứa mỗi đường dẫn là **chưa đủ** để bảo đảm dữ liệu bất biến. Một chiến lược đáng tin cậy là ghi phiên bản mới, kiểm chứng, rồi đổi pointer tới manifest mới bằng thao tác có điều kiện/atomic theo khả năng hệ thống.

Nếu job bị dừng sau file thứ 527, có thể khởi chạy lại **cùng snapshotId** với manifest không đổi, khôi phục checkpoint theo file, dòng hoặc row group. Nếu job tự list thư mục lại, một số file mới có thể xuất hiện và kết quả lần chạy lại không còn cùng snapshot.

## 7. API phân trang: snapshot token hay export job?

Một API trả `nextPageToken` chưa chắc token đó gắn vào một snapshot. Có hệ thống dùng token chỉ là vị trí hiện tại trong danh sách đang thay đổi. Cần đọc hợp đồng API trước khi xem các trang là một tập hoàn chỉnh.

Ví dụ API có snapshot token:

```http
POST /exports
Content-Type: application/json

{"resource":"payments","filters":{"status":"SETTLED"}}
```

API giả định trả lại `exportId`/`snapshotId` và `nextCursor`, sau đó client chỉ đọc:

```http
GET /exports/{exportId}/pages?cursor={nextCursor}
```

Đó là **thiết kế giao thức minh họa**, không phải endpoint của một dịch vụ cụ thể. Hợp đồng phải xác định:

- Export giữ dữ liệu cố định từ lúc nào? Có đọc nhất quán giữa các bảng liên quan không?
- `cursor` là vị trí trong tập bất biến hay chỉ là offset trong kết quả hiện hành?
- Token còn hiệu lực bao lâu, có thể dùng lại sau restart không, và cần xử lý gì khi hết hạn?
- Kết quả có trang cuối được đánh dấu hoàn tất, tổng số bản ghi, ID xuất và checksum không?
- Bản ghi xóa, cập nhật, quyền truy cập thay đổi hoặc giới hạn tốc độ ảnh hưởng ra sao?

Nếu API **không hỗ trợ snapshot**, có thể chấp nhận *eventual consistency* với phạm vi rõ ràng, chạy nhiều lượt đối soát, hoặc yêu cầu nguồn tạo export nhất quán. Đọc từ “từ `updatedAt <= now`” chỉ đáng tin nếu nguồn định nghĩa trường ấy, clock, việc cập nhật đồng thời, version và xóa; tự áp điều kiện timestamp không bảo đảm snapshot như transaction.

## 8. Từ snapshot sang CDC: xử lý thay đổi trong lúc backfill

Snapshot rất phù hợp để tạo **trạng thái ban đầu**, nhưng thường mất thời gian để đọc hết. Trong lúc backfill, nguồn tiếp tục thay đổi. Để chuyển sang streaming mà không hở dữ liệu, cần phối hợp snapshot với **Change Data Capture (CDC)** hoặc change log có vị trí đọc xác định.

```text
Database nguồn
  |                         |
  | trạng thái tại cut C     | log thay đổi theo commit order
  v                         v
[Snapshot/backfill C]   [CDC từ ranh giới liên hệ với C]
  |                         |
  +------------+------------+
               |
       [dedupe + apply changes]
               |
       [canonical current state]
               |
       [normalize -> filter -> group/join -> aggregate]
```

Hợp đồng phải chọn **cặp ranh giới snapshot/CDC do hệ thống nguồn hỗ trợ**. Nếu lấy snapshot tại thời điểm S rồi bắt CDC từ một offset bất kỳ sau S, có thể mất các cập nhật trong khoảng trống. Nếu bắt CDC trước snapshot, có thể có sự kiện trùng với dữ liệu snapshot, nên cần quy tắc gộp và chống ghi đè bằng version/commit position.

Một luồng triển khai khái niệm:

1. Thiết lập điểm bắt đầu CDC gắn với cơ chế snapshot của database/connector. Không tùy ý ghép timestamp của máy ứng dụng với offset của log.
2. Đọc trạng thái ban đầu tại ranh giới đã chọn; ghi nhận `snapshotId` và tiến độ.
3. Thu nhận và lưu những thay đổi diễn ra trong lúc backfill, theo thứ tự/commit metadata mà nguồn cung cấp.
4. Áp dụng `INSERT`, `UPDATE` và **`DELETE/tombstone`** theo khóa cùng thứ tự phiên bản, xử lý overlap và duplicate. Xóa là thay đổi trạng thái cần phản ánh, không thể chỉ xử lý các bản ghi còn tồn tại.
5. Khi trạng thái ban đầu và thay đổi nối liền không có khoảng trống, chuyển sang tiêu thụ CDC bình thường; checkpoint tiến độ nguồn cùng trạng thái xử lý theo mức bảo đảm đã cam kết.

Ví dụ: payment `P1` có `amountCents=1000` trong snapshot, sau đó CDC thông báo sửa thành `1500`. Nếu mục tiêu là tổng **trạng thái hiện tại**, cần cập nhật đóng góp từ 1000 sang 1500 (hoặc tái tính), **không được cộng thêm 1500** để thành 2500. Nếu mục tiêu là sổ giao dịch append-only, việc “sửa” có thể phải được mô hình thành bản điều chỉnh riêng; **ngữ nghĩa nguồn quyết định phép tổng**.

Các yếu tố phải đo: `source_lag`, thời hạn giữ CDC/WAL, số bản ghi backfill, số thay đổi đang chờ, duplicate/conflict, số tombstone áp dụng và thời gian đến khi bắt kịp nguồn. Nếu log đã bị cắt trước khi đọc hết, không thể giả định phần thiếu sẽ tự xuất hiện; cần quay lại từ snapshot thích hợp.

## 9. Append-only log và hệ thống phân tán: điểm cắt là một tập vị trí

Trong một log có nhiều partition, vị trí đọc thường được biểu diễn bằng **vector offset**, ví dụ:

```text
topic payments
  partition-0: [0, 1, 2, 3, ...]  cut=120
  partition-1: [0, 1, 2, 3, ...]  cut=205
  partition-2: [0, 1, 2, 3, ...]  cut=97

cut = {p0:120, p1:205, p2:97}
```

Phải xác định rõ offset là **vị trí cuối đã đọc** hay **vị trí tiếp theo sẽ đọc**. Trong Kafka, *committed consumer offset* thường chỉ **offset của bản ghi kế tiếp** sẽ xử lý. Vì vậy quy ước `cut` ở ví dụ chỉ minh họa ý tưởng, không tự là cú pháp API.

Ghi vector offset giúp job batch biết phạm vi log cần lấy và có thể cố định một lần đọc. Nhưng việc chốt offset tại các partition khác nhau **không mặc nhiên đại diện cho một trạng thái nghiệp vụ nguyên tử liên partition**. Nếu producer phát một giao dịch liên quan nhiều partition hoặc nhiều topic, cần cơ chế transaction/commit visibility phù hợp. Kafka `read_committed` có ngữ nghĩa riêng về việc chỉ trả những bản ghi giao dịch đã commit theo cơ chế Kafka; vẫn cần thiết kế phạm vi và quan hệ dữ liệu mà báo cáo cam kết.

Khi nhiều shard/database cùng thay đổi, muốn một snapshot toàn cục thực sự nhất quán cần nguồn hỗ trợ **distributed snapshot/global transaction timestamp/consistent cut**, hoặc một giao thức phối hợp của ứng dụng. Nếu chỉ chụp riêng từng shard vào những thời điểm khác nhau, phải gọi đúng là **tập ảnh chụp theo từng nguồn**, ghi các mốc và chấp nhận mức lệch đã định nghĩa; không được quảng bá là snapshot nguyên tử toàn hệ thống.

## 10. Chọn snapshot trong pipeline batch và streaming

| Bài toán | Cách đọc hợp lý | Khi nào cần nâng mức bảo đảm? |
|---|---|---|
| Chuẩn hóa từng dòng của file đã đóng và bất biến | Đọc theo manifest/phiên bản file | Khi kết quả còn join sang dữ liệu tham chiếu có thể đổi |
| Báo cáo tổng tiền theo khách trên một DB đang ghi | Transaction read snapshot trong phạm vi DB | Khi cần phối hợp nhiều DB/shard hoặc chạy lâu hơn retention |
| Import tập lớn rồi chuyển sang theo dõi cập nhật | Snapshot/backfill gắn với vị trí CDC | Khi có update/delete và cần trạng thái hiện tại không mất dữ liệu |
| Crawl API danh sách sản phẩm thay đổi liên tục | Export/snapshot token nếu API hỗ trợ | Khi cần số lượng đầy đủ, không trùng/thiếu giữa các trang |
| Tính thống kê theo event-time mỗi 5 phút | Stream + window + watermark/late-data policy | Khi đòi hỏi kết quả cuối có thể đối soát với snapshot lịch sử |
| Phân tích gần thời gian thực, chấp nhận trễ vài phút | Bounded staleness cùng nhãn `asOf` rõ ràng | Khi báo cáo cần đúng tuyệt đối tại một điểm chốt |

**Event-time window khác snapshot database.** Một cửa sổ `[10:00, 10:05)` gom sự kiện theo thời điểm xảy ra; watermark quyết định khi nào hệ thống tin có thể phát kết quả theo chính sách. Snapshot DB xác định những transaction/phiên bản bản ghi đã được nhìn thấy. Một snapshot tại 10:06 vẫn có thể chưa chứa sự kiện xảy ra lúc 10:04 nhưng được gửi từ thiết bị lúc 10:07. Vì vậy khi báo cáo theo event-time cần cả **quy tắc snapshot/đầu vào** và **quy tắc sự kiện đến muộn**.

Trong Java, lệnh `List.copyOf(source)` chỉ tạo **bản sao nông các tham chiếu** trong một tập đã có tại thời điểm copy; nó không đóng băng các đối tượng phần tử có thể thay đổi, không đồng bộ hóa một danh sách đang bị sửa đồng thời và càng không tạo snapshot ở database. Tương tự, một terminal operation trên `java.util.stream.Stream` xử lý dữ liệu theo nguồn/spliterator được cung cấp; nó **không tự cấp** transaction isolation, CDC checkpoint hay nhất quán giữa các nguồn.

## 11. Tái lập, đối soát và dấu vết của lần đọc

Nên phát một **read manifest/run metadata** cùng kết quả, ít nhất có:

| Trường | Mục đích |
|---|---|
| `runId` / `snapshotId` | Xác định lần đọc và ranh giới đã chốt |
| `sourceSystem` / `sourceVersion` | Xác định nguồn và phiên bản/schema đang dùng |
| `snapshotPosition` hoặc `asOf` | Transaction snapshot, table version, manifest hay offset vector tương ứng |
| `readStartedAt`, `readFinishedAt` | Theo dõi thời gian chạy; **không thay thế snapshot position** |
| `filters` và `businessZone` | Giải thích phạm vi dữ liệu và kỳ báo cáo |
| `inputRows`, `acceptedRows`, `rejectedRows` | Đối soát số lượng từng bước |
| `controlTotals` / checksum | Phát hiện thiếu file, thiếu trang, cộng nhầm |
| `referenceVersions` | Phiên bản mapping, bảng giá, tỷ giá hoặc hợp đồng chuyển đổi |
| `checkpoint` và trạng thái xuất bản | Khôi phục khi đọc/ghi lỗi, tránh công bố kết quả chưa hoàn tất |

Ví dụ báo cáo ghi `snapshotId=batch-20261129-v3`, `inputRows=1800`, `acceptedRows=1780`, `rejectedRows=20`. Nếu hợp đồng nói mỗi đầu vào được phân loại vào đúng một nhánh thì kiểm tra `1800 = 1780 + 20`. Trong streaming có replay/at-least-once, các counter này phải thống nhất đang đếm **lượt xử lý** hay **sự kiện duy nhất** trước khi đối soát.

Nếu cần tính lại một báo cáo tháng trước, phải giữ được **snapshot nguồn cùng phiên bản logic chuẩn hóa và dữ liệu tham chiếu**. Chỉ lưu file kết quả cuối hoặc thời gian job chạy không đủ chứng minh đầu vào nào đã được dùng.

## 12. Lỗi thường gặp và biện pháp

| Sai lầm | Hậu quả | Biện pháp phù hợp |
|---|---|---|
| `SELECT` nhiều lần ở `READ COMMITTED` rồi cho là cùng snapshot | Đọc lệch phiên bản giữa trang/bảng | Dùng mức isolation hoặc snapshot API của nguồn, kiểm chứng bảo đảm |
| Dùng `OFFSET` khi bảng đang insert/delete | Trùng, bỏ sót bản ghi | Keyset + snapshot ổn định, hoặc snapshot cursor của API |
| Coi `ORDER BY created_at` là thứ tự duy nhất | Phân trang không xác định khi trùng timestamp | Thêm khóa tie-break ổn định, ví dụ `(created_at,id)` |
| Gọi `new ArrayList<>(rows)` là ảnh chụp database | Chỉ copy dữ liệu đã có trong RAM | Chụp ở tầng nguồn; nếu cần đồng thời trong RAM phải có đồng bộ hóa |
| Snapshot file bằng cách list thư mục đang ghi | Thiếu file hoặc lấy cả file mới | Manifest bất biến, marker hoàn tất, version/checksum |
| Đọc trang API sau khi token hết hạn nhưng tiếp tục bằng token mới | Trộn hai snapshot | Restart theo chính sách, không nhập nhằng kết quả |
| Snapshot tại S, CDC bắt đầu sau S | Mất thay đổi giữa hai mốc | Phối hợp snapshot và commit position theo API hỗ trợ |
| Chỉ xử lý CDC insert/update | Bản ghi đã xóa vẫn tồn tại trong trạng thái phân tích | Xử lý delete/tombstone và đối soát |
| Chốt offset độc lập từng partition rồi tuyên bố toàn cục | Cắt ngang giao dịch/quan hệ liên partition | Định nghĩa consistent cut/global protocol hoặc hạn chế phạm vi cam kết |
| Không có ID snapshot khi ghi sink | Chạy lại khó phân biệt hai lần đọc | Lưu runId, version, snapshot position và idempotent output key |
| Giữ transaction đọc hàng giờ không giám sát | Áp lực lưu trữ phiên bản cũ, timeout | Giới hạn thời gian, export/time-travel nếu nguồn hỗ trợ |

## 13. Kiểm chứng ranh giới nhất quán

Một bài kiểm thử đúng cần **cho nguồn thay đổi ngay trong lúc reader hoạt động**. Kiểm thử chỉ trên file tĩnh dễ bỏ qua vấn đề chính.

| Thử nghiệm | Cách tạo tình huống | Điều cần chứng minh |
|---|---|---|
| Đọc hai bảng liên quan | Reader đọc header, writer commit cập nhật header + detail, reader đọc detail | Nếu yêu cầu snapshot nhất quán thì hai phía cùng phiên bản |
| Insert giữa hai page | Reader hoàn tất trang 1; writer thêm dòng; reader đọc trang 2 | Không có bản ghi trùng/thiếu so với snapshot đã chốt |
| Delete/update giữa page | Writer xóa/sửa dòng nằm sát ranh giới trang | Kết quả phản ánh đúng phiên bản nguồn được cam kết |
| Cùng `created_at` | Nhiều dòng có cùng timestamp | Thứ tự và phạm vi trang xác định bằng tie-break |
| Job bị gián đoạn | Dừng sau 3/10 file; restart | Tiếp tục hoặc đọc lại từ cùng snapshot, không phát kết quả thiếu |
| Manifest bị thiếu file | File trong manifest không đọc được hoặc checksum sai | Báo lỗi rõ; không công bố báo cáo hoàn tất |
| Snapshot + CDC overlap | Update xảy ra trong lúc backfill | Không mất thay đổi; không đếm hai lần |
| CDC delete | Bản ghi có trong snapshot bị xóa trong log sau điểm chốt | Trạng thái hiện tại loại đúng bản ghi; tổng được cập nhật |
| Nguồn trễ | Event-time cũ đến sau khi chốt snapshot | Kết quả theo đúng chính sách late-data và đối soát |
| Multi-source skew | Nguồn A chốt trước B, giao dịch liên quan cả hai | Không tự nhận là global atomic snapshot; xác định giới hạn nhất quán |
| Retention hết hạn | Snapshot token/log position không còn | Phát hiện và chọn quy trình khởi động lại có kiểm soát |

Ngoài sự đúng đắn, đo **thời gian giữ snapshot**, tốc độ đọc, tốc độ ghi nguồn, dung lượng các phiên bản lịch sử, số retry, độ trễ CDC, backlog, độ lệch giữa `readFinishedAt` và `asOf`. Nếu chi phí giữ snapshot vượt ngưỡng, cần đổi thiết kế (export bất biến hoặc thay đổi chiến lược backfill), không đơn giản hạ isolation mà bỏ qua yêu cầu nhất quán.

### Câu hỏi tự kiểm tra

1. Tại sao hai câu `SELECT` đều trả kết quả hợp lệ nhưng phép join giữa chúng vẫn có thể sai khi nguồn cập nhật liên tục?
2. Dùng keyset pagination có loại bỏ được mọi lỗi do dữ liệu thay đổi giữa các trang không? Vì sao cần phân biệt nó với snapshot?
3. Trong PostgreSQL, cần giữ điều gì để nhiều trang được đọc theo cùng một snapshot của transaction?
4. Một manifest chứa danh sách tên file nhưng các file có thể bị ghi đè. Vì sao đó chưa phải ảnh chụp đủ tin cậy?
5. Nếu backfill chốt trạng thái ở S còn CDC bắt đầu sau S, sự kiện trong khoảng trống sẽ đi đâu?
6. Làm sao cập nhật tổng hiện tại khi CDC báo một khoản tiền bị sửa hoặc một bản ghi bị xóa?
7. Vì sao tập offset của ba partition chưa chắc là trạng thái nguyên tử của giao dịch phân tán?
8. Timestamp của một event-time window có giải quyết cùng vấn đề với snapshot database không?
9. Cần lưu những metadata nào để một báo cáo có thể kiểm toán và tái tạo sau nhiều tháng?

**Nguyên tắc thiết kế:** trước khi đọc nguồn đang thay đổi, hãy xác định **tập phiên bản nào phải được nhìn thấy cùng nhau**, **bằng chứng nào chứng minh đã đọc đủ tập ấy**, và **cách nối những thay đổi phát sinh sau điểm chốt**. Chọn transaction snapshot, table version, manifest, snapshot token hay CDC theo đúng khả năng của nguồn và phạm vi nghiệp vụ; sau đó mới thực hiện phép lọc, join, gom nhóm và tổng hợp.
