# Thêm, đổi tên, đổi kiểu hoặc loại bỏ trường theo từng giai đoạn

## 1. Tiến hóa dữ liệu là thay đổi hợp đồng giữa nhiều phiên bản ứng dụng

Trong hệ thống Java truy cập NoSQL, dữ liệu được lưu lâu hơn vòng đời của một phiên bản ứng dụng. Khi phát hành phiên bản mới, trong database vẫn có document, hash, row hoặc node theo cấu trúc cũ; đồng thời phiên bản cũ và mới có thể cùng chạy trong giai đoạn rolling deployment. Nếu đổi tên trường hoặc đổi kiểu dữ liệu trong một lần phát hành mà không có chiến lược tương thích, những bản ghi cũ có thể đọc sai và những bản ghi mới có thể khiến ứng dụng cũ thất bại.

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** nghiên cứu Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Dù nhiều hệ NoSQL linh hoạt về cấu trúc, **schema của ứng dụng vẫn tồn tại** dưới dạng hợp đồng API, DTO, query, index, khóa, kiểu dữ liệu và bất biến nghiệp vụ. “Schema-less” không có nghĩa là “không cần migration”.

Bài học tập trung vào bốn loại thay đổi:

1. **Thêm trường**: đưa thuộc tính mới vào mô hình dữ liệu, xử lý bản ghi chưa có trường.
2. **Đổi tên trường**: chuyển dần từ tên cũ sang tên mới mà vẫn hỗ trợ dữ liệu và ứng dụng cũ.
3. **Đổi kiểu trường**: chuyển biểu diễn và ý nghĩa dữ liệu, bảo đảm không làm mất độ chính xác hoặc đổi ngữ nghĩa.
4. **Loại bỏ trường**: dừng sử dụng, chấm dứt ghi rồi cuối cùng dọn dữ liệu/schema cũ sau khi đủ điều kiện.

Mục tiêu là triển khai có thể kiểm soát, chạy lại migration an toàn, quan sát được tiến độ và có phương án khôi phục khi có lỗi.

## 2. Vì sao không nên sửa hàng loạt dữ liệu trước khi cập nhật ứng dụng?

Giả sử tập dữ liệu người dùng có dạng:

```json
{
  "_id": "u-101",
  "name": "Nguyễn An",
  "age": 24,
  "priceText": "129.90"
}
```

Phiên bản mới muốn dùng:

```json
{
  "_id": "u-101",
  "displayName": "Nguyễn An",
  "age": 24,
  "priceAmount": { "$numberDecimal": "129.90" },
  "schemaVersion": 2
}
```

Nếu xóa `name` và `priceText` ngay trong database:

- Một Pod Java cũ vẫn chạy có thể đọc `name` thành `null`, gây lỗi hoặc hiển thị trống.
- Một job batch cũ có thể ghi lại `name` và làm xuất hiện dữ liệu hai phiên bản.
- Query filter/sort/index dùng tên cũ có thể không còn đúng hoặc mất hiệu năng.
- Trường `priceText` có giá trị không hợp lệ như `"N/A"`; ép kiểu toàn bộ không có bước kiểm tra sẽ làm migration lỗi giữa chừng.
- Ứng dụng mới có thể đọc `displayName` nhưng gặp document chưa được backfill.

Nguy cơ chính không nằm ở câu lệnh `$rename` hay `ALTER TABLE` mà ở **khoảng thời gian nhiều schema và nhiều phiên bản code cùng tồn tại**. Cần thiết kế rõ phiên bản nào đọc/ghi dạng nào.

## 3. Các kiểu thay đổi và mức độ tương thích

| Thay đổi | Cách triển khai an toàn thường gặp | Rủi ro nổi bật |
|---|---|---|
| Thêm trường tùy chọn | Reader chấp nhận thiếu; writer mới bắt đầu ghi; backfill nếu cần | Nhầm thiếu trường với giá trị null hoặc mặc định |
| Thêm trường bắt buộc | Tạm thời coi là tùy chọn; backfill; kiểm chứng; sau cùng mới siết validation | Dữ liệu cũ không thỏa điều kiện bắt buộc |
| Đổi tên `name → displayName` | Reader hỗ trợ cả hai; writer ghi hai trường trong giai đoạn chuyển tiếp; backfill; chuyển đọc; dừng ghi cũ | Hai trường mâu thuẫn giá trị |
| Đổi kiểu `"129.90" → Decimal128` | Tạo trường mới có tên rõ nghĩa; parser/validator; ghi hai định dạng; chuyển reader; backfill | Mất precision, lỗi parse, overflow, đổi đơn vị |
| Xóa trường không dùng | Xác minh mọi client và query đã ngừng phụ thuộc; dừng ghi; xóa dữ liệu theo đợt | Client cũ, index, report hoặc CDC còn đọc |
| Đổi partition/primary key hoặc mô hình quan hệ | Thiết kế bảng/key/collection hoặc graph mới; copy và cutover | Khác phân phối dữ liệu, query plan và consistency |

Có thể phân biệt ba kiểu tương thích:

- **Backward compatibility:** code mới đọc được dữ liệu và thông điệp do phiên bản cũ tạo.
- **Forward compatibility:** code cũ vẫn xử lý được dữ liệu hoặc thông điệp do phiên bản mới ghi, trong phạm vi hợp đồng cho phép.
- **Mixed-version compatibility:** hai phiên bản chạy cùng lúc và vẫn giữ đúng dữ liệu.

Ví dụ, reader mới dùng `displayName ?? name` hỗ trợ backward compatibility cho dữ liệu cũ. Nhưng writer mới chỉ ghi `displayName` có thể phá forward compatibility vì reader cũ vẫn chỉ biết `name`. Bởi vậy, **thứ tự triển khai reader/writer quan trọng không kém cấu trúc field**.

## 4. Mẫu triển khai expand → migrate → contract

Mẫu **expand–migrate–contract** chia thay đổi có rủi ro thành nhiều lần phát hành có thể kiểm chứng.

```mermaid
flowchart LR
    A[Hiện trạng: schema cũ] --> B[Expand: code hiểu cả cũ và mới]
    B --> C[Writer mới ghi dữ liệu tương thích]
    C --> D[Migrate: backfill dữ liệu cũ]
    D --> E[Verify: đo coverage, phát hiện xung đột]
    E --> F[Cutover: reader ưu tiên dạng mới]
    F --> G[Contract: ngừng ghi và xóa dạng cũ]
    G --> H[Dữ liệu chỉ còn dạng mới]
    E -->|Chưa đạt| D
```

### 4.1. Expand: mở rộng khả năng đọc trước khi xóa bất kỳ thứ gì

Phát hành ứng dụng có thể đọc cả hai biểu diễn. Với rename:

```text
Bản ghi cũ:      { name: "An" }
Bản ghi hỗn hợp:  { name: "An", displayName: "An" }
Bản ghi mới:      { displayName: "An" }

Reader chuyển tiếp:
  nếu displayName hợp lệ -> đọc displayName
  nếu displayName vắng mặt -> đọc name hợp lệ
  nếu cả hai đều có nhưng khác nhau -> ghi nhận xung đột và áp dụng policy rõ ràng
  nếu cả hai thiếu hoặc sai kiểu -> trả lỗi dữ liệu / giá trị mặc định theo hợp đồng
```

Ở pha này, giữ các query và index cũ nếu Pod/job cũ còn cần. Chạy test tương thích của reader mới trên đủ dạng dữ liệu.

### 4.2. Ghi hai biểu diễn trong cửa sổ chuyển tiếp

Sau khi code đọc mới đã có mặt, writer có thể ghi đồng thời trường cũ và mới:

```json
{
  "_id": "u-101",
  "name": "Nguyễn An",
  "displayName": "Nguyễn An"
}
```

**Dual write phải bảo đảm hai trường đại diện cùng một giá trị nghiệp vụ.** Với MongoDB trong một document, một `updateOne` dùng cùng đối tượng `$set` có thể cập nhật hai field nguyên tử ở cấp document. Với hai collection hoặc hai database khác nhau, hai lệnh ghi không tự động tạo giao dịch chung; cần cơ chế đồng bộ, retry idempotent và xử lý lỗi một phần.

Không nên giữ dual write vô hạn: mỗi nhánh hỗ trợ phiên bản cũ tăng độ phức tạp. Hãy đặt thời điểm kết thúc dựa trên bằng chứng sử dụng, không chỉ theo lịch phát hành dự kiến.

### 4.3. Migrate: backfill dữ liệu quá khứ

Backfill đọc các bản ghi cũ và điền trường mới, thường chạy thành nhiều batch có giới hạn. Job cần:

- **Idempotent:** chạy lại không làm hỏng dữ liệu hoặc nhân bản kết quả.
- **Có checkpoint:** ghi được ranh giới đã xử lý; resume sau lỗi mà không bỏ sót.
- **Không ghi đè dữ liệu mới hơn:** dùng điều kiện so khớp phiên bản/giá trị cũ, CAS hoặc transaction phù hợp.
- **Giới hạn tốc độ:** không làm query latency, compaction, replication lag hoặc GC tăng vượt ngân sách.
- **Có báo cáo lỗi từng bản ghi:** không bỏ qua giá trị không chuyển đổi được.
- **Có đối soát độc lập:** tỷ lệ hoàn thành không chỉ đo bằng số bản ghi đã quét.

### 4.4. Cutover và contract

Khi dữ liệu đã được backfill, quan sát thấy không còn writer cũ và các query/index mới đáp ứng SLO, reader chuyển sang sử dụng trường mới làm nguồn chuẩn. Sau giai đoạn quan sát:

1. Ngừng ghi trường cũ.
2. Xóa nhánh fallback chỉ đọc trường cũ khi không còn yêu cầu khôi phục về phiên bản cũ.
3. Gỡ query/index/constraint/DTO dùng trường cũ theo thứ tự an toàn.
4. Xóa trường cũ theo batch hoặc theo cơ chế engine phù hợp.
5. Đo và xác minh lại dữ liệu, độ trễ, dung lượng và khả năng rollback.

**Contract là pha phá tương thích**; thường phải thực hiện cuối cùng, sau khi đã xác nhận mọi client liên quan được nâng cấp.

## 5. Thiết kế ma trận phiên bản reader/writer

Trước khi phát hành, lập ma trận tương thích thay vì suy đoán “code mới vẫn chạy”.

| Định dạng bản ghi | Reader v1 chỉ biết `name` | Reader v2 biết cả hai | Reader v3 chỉ biết `displayName` |
|---|---|---|---|
| Chỉ `name` | Đọc được | Đọc được qua fallback | Không đọc được |
| Có cả `name` và `displayName` bằng nhau | Đọc được | Đọc được | Đọc được |
| Chỉ `displayName` | Không đọc được | Đọc được | Đọc được |
| Có cả hai nhưng khác nhau | Đọc cũ (có thể sai) | Phải phát hiện và xử lý | Đọc mới, nhưng vẫn cần xử lý xung đột |

Với writer, xét thêm:

| Writer | Ghi gì? | Hệ quả |
|---|---|---|
| v1 | Chỉ `name` | Backfill phải bắt kịp các ghi mới phát sinh |
| v2 | Cả `name` và `displayName` | Hỗ trợ rolling deploy và rollback về reader cũ |
| v3 | Chỉ `displayName` | Không tương thích với reader v1 |

Một lịch phát hành minh họa:

- **Release A:** đưa reader v2 vào mọi Pod và job đọc; writer vẫn ghi dạng cũ.
- **Release B:** writer v2 cập nhật cả hai field, bảo đảm mọi đường ghi đã chuyển.
- **Migration job:** backfill dữ liệu lịch sử và xử lý xung đột.
- **Release C:** reader ưu tiên dạng mới; theo dõi fallback, kiểm chứng dữ liệu.
- **Release D:** dừng ghi dạng cũ sau khi đạt điều kiện tương thích và thời hạn rollback.
- **Release E:** xóa dữ liệu/field cũ, bỏ index và nhánh code cũ.

Các bước có thể được tối ưu tùy kiến trúc, nhưng **không được chuyển sang writer v3 trong khi reader v1 vẫn là phiên bản có thể chạy hợp lệ**.

## 6. Thêm trường: missing, null và default không đồng nghĩa

NoSQL thường cho phép bản ghi có và không có thuộc tính mới cùng tồn tại. Cần tách rõ:

- **Missing:** field không tồn tại.
- **Null:** field tồn tại nhưng có giá trị null, hoặc biểu diễn null đặc thù.
- **Default:** giá trị ứng dụng tự suy ra khi field thiếu.
- **Invalid:** field tồn tại nhưng sai kiểu hoặc không đạt validation.
- **Legacy value:** giá trị theo hợp đồng cũ, có thể phải chuyển đổi.

Ví dụ thêm `marketingOptIn` vào document user:

```json
{ "userId": "u1", "email": "a@example.invalid" }
{ "userId": "u2", "email": "b@example.invalid", "marketingOptIn": false }
{ "userId": "u3", "email": "c@example.invalid", "marketingOptIn": null }
```

Nếu hệ thống quản lý đồng ý nhận thông tin marketing, **không thể tự diễn giải thiếu field là `true`**. Cần định nghĩa trạng thái hợp lệ theo nghiệp vụ, ví dụ thiếu/unknown không có nghĩa đã đồng ý.

Trong Java:

```java
record UserConsent(
    String userId,
    Boolean marketingOptIn // null nếu legacy/unknown
) {
    boolean canSendMarketingEmail() {
        return Boolean.TRUE.equals(marketingOptIn);
    }
}
```

Ở pha expand, DTO có thể cho phép nullable/optional. Sau khi backfill và có bằng chứng tất cả record hợp lệ, mới thêm ràng buộc bắt buộc tại API/validation/database nếu engine hỗ trợ. Với field có default mang ý nghĩa nghiệp vụ (ví dụ `currency`), phải quyết định dựa trên lịch sử dữ liệu, không tự áp giá trị mặc định không đúng cho bản ghi cũ.

**Thêm field không tự động cập nhật mọi record cũ.** Dù Cassandra cho phép `ALTER TABLE ADD`, những row hiện hữu thường không tự mang giá trị mới; dù MongoDB linh hoạt schema, query và aggregation vẫn phải xử lý record thiếu field.

## 7. Đổi tên trường: đọc tương thích và xử lý xung đột

Đổi `name` thành `displayName` không chỉ thay tên property trong Java. Các vị trí cần kiểm tra:

- Câu truy vấn `filter`, `sort`, projection, aggregation, secondary index.
- DTO, JSON serialization, cache key/value, message event và search index.
- Job batch, webhook, báo cáo, dashboard, CDC consumer.
- Quy tắc validation, unique constraint và quyền truy cập field.
- Ứng dụng mobile hoặc service chưa được nâng cấp.
- Backups và dữ liệu đã xuất từ trước.

### 7.1. Định nghĩa độ ưu tiên, không dùng fallback tùy tiện

Đoạn code sau dùng mô hình dữ liệu trong giai đoạn chuyển tiếp:

```java
record UserRaw(String name, String displayName) {}

static String readDisplayName(UserRaw raw) {
    String newer = raw.displayName();
    String older = raw.name();

    // Ví dụ: cả hai là giá trị hợp lệ, hoặc null khi không có field.
    if (newer != null && older != null && !newer.equals(older)) {
        throw new IllegalStateException(
            "Conflicting name fields; record requires reconciliation");
    }
    if (newer != null) return newer;
    if (older != null) return older;
    throw new IllegalStateException("Missing required display name");
}
```

Đây là **policy nghiêm ngặt cho bài toán minh họa**: gặp hai giá trị khác nhau thì cách xử lý là cảnh báo/đưa vào luồng đối soát thay vì âm thầm chọn một. Trong nghiệp vụ khác, có thể chọn field có version hoặc `updatedAt` đáng tin; nhưng phải xác định thông tin nào thực sự phản ánh bản cập nhật mới nhất, không chỉ dựa vào thời gian máy của client.

Nếu dữ liệu có thể chứa chuỗi trống hoặc whitespace, áp dụng validation thống nhất; `null` và chuỗi rỗng không nhất thiết có cùng ý nghĩa.

### 7.2. Dual write an toàn trong một document MongoDB

Ví dụ Java Sync Driver:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import org.bson.Document;

// collection đã được khởi tạo; id và value được validate.
collection.updateOne(
    eq("_id", id),
    combine(
        set("name", value),
        set("displayName", value)
    )
);
```

Với **một document**, hai phép `$set` nằm trong cùng update và được áp dụng nguyên tử ở mức document. Điều đó không có nghĩa có giao dịch nguyên tử cho mọi document hoặc các hệ khác. Nếu writer cũ còn ghi chỉ `name`, backfill có thể gặp trường `name` mới hơn `displayName`; khi phát hiện sự không đồng bộ, cần cơ chế sửa xung đột hoặc chuyển hết writer trước khi cutover.

## 8. Đổi kiểu trường: bảo toàn ngữ nghĩa và độ chính xác

Đổi kiểu không phải chỉ gọi `String.valueOf` hoặc ép kiểu. Hãy xác định:

1. **Kiểu cũ:** string, int, long, float, decimal, date, UUID, JSON object?
2. **Kiểu mới:** có giới hạn miền giá trị và biểu diễn đơn vị khác không?
3. **Đơn vị:** `129.90` là VNĐ, USD, tỷ giá hay số điểm?
4. **Độ chính xác:** có chấp nhận làm tròn? Theo quy tắc nào?
5. **Giá trị ngoại lệ:** `""`, `"N/A"`, `"1,299.00"`, `NaN`, quá lớn, âm?
6. **Khả năng rollback:** writer cũ có đọc được giá trị mới hoặc bản sao giá trị cũ không?

Ví dụ đổi `priceText: "129.90"` sang `priceAmount: Decimal128` trong MongoDB. Nếu nghiệp vụ quản lý tiền, Java nên dùng `BigDecimal` và kiểu BSON `Decimal128` khi phù hợp:

```java
import java.math.BigDecimal;
import org.bson.types.Decimal128;

static Decimal128 parseLegacyPrice(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("Missing price");
    }

    // Ví dụ hợp đồng cũ luôn dùng dấu chấm và đúng hai chữ số thập phân.
    if (!raw.matches("[0-9]+\\.[0-9]{2}")) {
        throw new IllegalArgumentException("Invalid price format");
    }

    BigDecimal amount = new BigDecimal(raw);
    return new Decimal128(amount);
}
```

Dùng `new BigDecimal(raw)` tránh chuyển qua `double`, vì số thực nhị phân có thể biểu diễn không chính xác giá trị thập phân. Việc chuyển sang `Decimal128` còn phải kiểm soát phạm vi và độ chính xác mà kiểu BSON hỗ trợ. Nếu chọn `long priceMinorUnits` (ví dụ cents), cần quy tắc chuyển đổi đơn vị, scale và overflow rõ ràng; không thể mặc định mọi tiền tệ có hai chữ số lẻ.

**Khuyến nghị khi thay đổi kiểu:** sử dụng **trường mới với tên mang ngữ nghĩa mới** trước, ví dụ `priceAmount`, thay vì thay kiểu ngay dưới cùng tên `price` khi còn nhiều reader cũ. Điều này giúp reader phân biệt các phiên bản và giảm trường hợp kiểu dữ liệu trộn lẫn.

### 8.1. Phân loại record khi backfill

| Loại dữ liệu | Hành động |
|---|---|
| Dữ liệu cũ đúng format | Chuyển đổi và ghi field mới |
| Dữ liệu cũ thiếu nhưng có nguồn chuẩn khác | Lấy từ nguồn được xác nhận, ghi dấu nguồn chuyển đổi |
| Chuỗi sai format | Đưa vào danh sách cần sửa; không suy đoán |
| Giá trị vượt precision/range | Báo lỗi; làm rõ policy rounding/overflow |
| Trường mới đã có và phù hợp | Bỏ qua, bảo đảm idempotent |
| Trường mới khác kết quả chuyển từ trường cũ | Đối soát, tránh ghi đè dữ liệu mới hơn |
| Bản ghi đã bị cập nhật giữa lúc đọc và ghi backfill | Dùng CAS/filter điều kiện; nếu conflict thì đọc lại |

Một migration được xem là hoàn tất khi **tất cả record nằm trong phạm vi đã chuyển đổi hợp lệ hoặc được phân loại xử lý rõ**, không chỉ khi job chạy đến cuối cursor.

## 9. Backfill idempotent và có điều kiện

### 9.1. Vì sao phải cho phép chạy lại?

Batch migration có thể dừng vì network timeout, restart Pod, failover, rate limit hoặc job bị hủy. Nếu lần chạy tiếp theo thêm lại bản ghi hoặc ghi đè giá trị mới, migration gây hại hơn lỗi ban đầu.

Mẫu nguyên tắc:

```text
Nếu newField vắng mặt và oldField vẫn khớp giá trị đã đọc:
    ghi newField = convert(oldField)
Ngược lại:
    bỏ qua hoặc phân loại xung đột
Lưu checkpoint đã hoàn thành; lần chạy sau có thể lặp lại an toàn
```

### 9.2. Ví dụ MongoDB Java: backfill tên có điều kiện

```java
import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.set;

import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

static boolean migrateOne(
        MongoCollection<Document> users,
        ObjectId id,
        String observedLegacyName) {

    // Ghi chỉ khi tên mới còn thiếu và tên cũ chưa thay đổi.
    var filter = and(
        eq("_id", id),
        exists("displayName", false),
        eq("name", observedLegacyName)
    );

    return users.updateOne(
        filter,
        set("displayName", observedLegacyName)
    ).getModifiedCount() == 1;
}
```

Điều kiện `exists("displayName", false)` giúp không ghi đè field mới đã được ghi. So khớp `name` ngăn job ghi một giá trị cũ sau khi bản ghi đã đổi tên. Nếu ghi thất bại vì không còn khớp, worker cần đọc lại và phân loại; không coi mọi lần `modifiedCount = 0` đều là lỗi.

Ở quy mô lớn:

- Duyệt bằng khóa ổn định, chia batch hợp lý, có limit tài nguyên.
- Ghi checkpoint với ranh giới đã hoàn thành; nếu còn writer cũ ghi mới, cần pha catch-up hoặc kiểm tra lại toàn tập.
- Đặt timeout, retry có ngân sách, rate limit, log batch ID.
- Chạy trên môi trường/test data đại diện trước khi rollout rộng.
- Đừng dùng một `updateMany` không điều kiện để đổi kiểu field cho hàng triệu document đang được cập nhật.

**Một pass hoàn tất không đồng nghĩa dữ liệu đã hội tụ.** Trong lúc backfill, writer cũ vẫn có thể tạo document thiếu field mới. Trước khi contract phải có tín hiệu rằng mọi writer đã ngừng tạo dạng cũ hoặc có cơ chế đồng bộ theo sau.

### 9.3. Cách xử lý xung đột khi ứng dụng đang ghi

Có hai chiến lược thường gặp:

- **Ngừng writer cũ trước backfill cuối:** dễ suy luận, nhưng yêu cầu triển khai đồng bộ và có thể giới hạn rollback.
- **Dùng version/CAS và catch-up:** giữ hệ thống online; mỗi record mang version hoặc timestamp tin cậy, backfill chỉ cập nhật nếu chưa thay đổi, sau đó tiếp tục quét phần thay đổi.

Nếu có CDC/change stream, có thể backfill snapshot rồi bắt kịp thay đổi bằng event cursor/resume token phù hợp. Phải kiểm soát duplicate, gap, event ordering và khả năng mất token. **Change stream không tự làm mọi biến đổi giữa các store trở thành atomic**.

## 10. MongoDB: document linh hoạt nhưng index/query phải đồng bộ

MongoDB cho phép nhiều document cùng collection có field khác nhau. Đây là thuận lợi cho expand–migrate–contract nhưng cũng khiến schema drift khó nhìn thấy nếu thiếu metrics và validator.

Các điểm triển khai:

1. **Thêm field:** writer mới ghi field, reader xử lý missing/null; có thể thêm collection validation có điều kiện sau khi dữ liệu được chuẩn hóa.
2. **Đổi tên:** tạo field mới hoặc dùng `$rename` theo kế hoạch; với hệ online nhiều phiên bản, thường ưu tiên reader tương thích + dual write + backfill.
3. **Đổi kiểu:** thêm field mới theo kiểu đích, dùng validation chuyển đổi; tránh trộn string và Decimal128 cùng tên nếu nhiều consumer không xử lý được.
4. **Xóa field:** dừng mọi writer cũ, xóa bằng `$unset` có kiểm soát; kiểm tra index/aggregation và export.
5. **Chuyển index:** tạo index cho query mới trước khi chuyển đọc; giữ index cũ đến khi query cũ không còn hoạt động.
6. **Thay đổi đường nested field:** đặc biệt chú ý projection, query path, array update và schema validation.

Ví dụ các phép cập nhật hỗ trợ migration:

```javascript
// Minh họa trên bản thử nghiệm, không áp dụng đại trà khi còn writer cũ.
db.users.updateMany(
  { displayName: { $exists: false }, name: { $type: "string" } },
  [ { $set: { displayName: "$name" } } ]
);

// Sau khi toàn bộ reader/writer đã chuyển và xác minh:
db.users.updateMany(
  { name: { $exists: true } },
  { $unset: { name: "" } }
);
```

Đoạn pipeline trong ví dụ đầu đọc giá trị `name` tại thời điểm cập nhật **từng document**, nhưng các document không tạo thành một transaction toàn collection. Phải đánh giá tài nguyên và đặt nhịp chạy batch thích hợp; câu lệnh bulk trên collection rất lớn có thể ảnh hưởng đến latency/replication.

Để kiểm tra coverage:

```javascript
db.users.countDocuments({ displayName: { $exists: false } });

db.users.countDocuments({
  name: { $exists: true },
  displayName: { $exists: true },
  $expr: { $ne: ["$name", "$displayName"] }
});
```

Hai phép đếm chỉ là ví dụ, có thể tốn tài nguyên ở dataset lớn. Các trạng thái `missing`, `null`, `wrong type` và `conflict` cần được thống kê theo nhóm, cùng kế hoạch index hoặc sampling phù hợp. Nếu `displayName` có thể hợp lệ bằng null theo nghiệp vụ, không đánh đồng `$exists: true` với “đã migrate đúng”.

## 11. Redis: thay đổi cấu trúc hash, key và cache value

Redis thường được dùng làm cache hoặc key-value store. Khi tiến hóa dữ liệu phải phân biệt **field bên trong hash** và **format của toàn value**.

### 11.1. Redis hash: thêm hoặc đổi tên field

Giả sử:

```text
HGETALL user:101
name "Nguyễn An"
age 24
```

Pha dual write có thể dùng cùng lệnh cập nhật hash:

```redis
HSET user:101 name "Nguyễn An" displayName "Nguyễn An"
HMGET user:101 name displayName
```

`HSET` với nhiều cặp field–value là một lệnh nguyên tử trên một key. Sau khi mọi reader và writer đã chuyển, có thể xóa field cũ:

```redis
HDEL user:101 name
```

Nhưng trên hàng triệu key cần quét theo batch với `SCAN` và xử lý key bị tạo/xóa đồng thời; `SCAN` không cho ảnh chụp cố định và có thể trả key trùng trong điều kiện biến động. Trước khi xóa, phải chắc rằng mọi consumer không còn dùng field cũ và các key mới tạo không tiếp tục mang schema cũ.

### 11.2. Key chứa JSON hoặc binary

Nếu value là chuỗi JSON, lệnh `GET` lấy cả value; muốn đổi field bên trong phải đọc, parse, ghi lại toàn bộ value, có thể ghi đè thay đổi do concurrent writer. Dùng transaction với `WATCH/MULTI/EXEC`, script Lua có giới hạn hoặc lệnh JSON path của RedisJSON (nếu dùng module đó) theo nhu cầu. Nếu dùng `SET` không có điều kiện, cần cẩn trọng vì **TTL hiện có có thể bị xóa** trừ khi chọn option bảo toàn thời hạn hợp lệ, ví dụ `KEEPTTL` trong phiên bản hỗ trợ.

### 11.3. Đổi tên key

Đổi namespace `user:101` thành `account:101` tác động đến mọi reader/writer và có thể thay đổi **hash slot** trong Redis Cluster. Lệnh `RENAME` không phải chiến lược di chuyển chung qua slot, qua cluster hay không gian khóa có traffic cao. Cần lập kế hoạch chuyển key theo batch, giữ TTL, kiểm tra duplicate/overwrite và chỉ xóa key cũ khi reader đã chuyển.

Nếu Redis chỉ là cache được tái tạo từ nguồn chuẩn, đôi khi cách an toàn hơn là **đổi prefix thành `v2:`, dual-read có thời hạn và warm cache mới**, rồi cho key cũ hết hạn. Phải đo tỷ lệ cache miss và tải lên database nguồn.

## 12. Cassandra: thay đổi schema có ràng buộc về partition và kiểu

Cassandra dùng schema CQL rõ ràng. Khả năng thêm/loại cột không đồng nghĩa có thể đổi tùy ý kiểu hoặc khóa chính.

Ví dụ bảng ban đầu:

```sql
CREATE TABLE users_by_id (
    user_id uuid PRIMARY KEY,
    name text,
    price_text text
);
```

Pha expand có thể thêm cột mới:

```sql
ALTER TABLE users_by_id ADD display_name text;
ALTER TABLE users_by_id ADD price_amount decimal;
```

Sau khi schema được cập nhật và driver/session thấy phiên bản schema phù hợp, Java reader cần xử lý hàng cũ chưa có dữ liệu cột mới. Backfill theo partition key với write request có giới hạn, sử dụng consistency level phù hợp và chú ý timestamp ghi.

**Không giả định có thể `ALTER TABLE ... TYPE` hoặc `RENAME` bất kỳ cột nào như cơ sở dữ liệu quan hệ.** Hỗ trợ phụ thuộc phiên bản/cột và còn ràng buộc primary key, clustering key, UDT; đổi mô hình truy vấn hoặc partition key thường cần **bảng mới** rồi copy/backfill và chuyển query. Đối với migration khó, tạo bảng `users_by_id_v2` là một phương án rõ ràng hơn sửa mô hình cũ giữa lưu lượng đang chạy.

### 12.1. Timestamp, TTL và tombstone

Ở Cassandra, chiến lược ghi là một phần ngữ nghĩa dữ liệu:

- Timestamp của cell có thể ảnh hưởng khi có hai bản cập nhật cạnh tranh; backfill với timestamp không phù hợp có thể ghi đè dữ liệu mới hơn, ngay cả khi job chạy sau.
- TTL được gắn với giá trị/cell; ghi field mới không tự sao chép TTL của cột cũ. Nếu hợp đồng yêu cầu cùng ngày hết hạn, phải tính TTL đúng.
- Xóa cột/bảng hoặc dữ liệu có thể tạo tombstone và chi phí compaction, không được xem là thao tác miễn phí.
- Các replication consistency level và eventual consistency có thể khiến kết quả đọc khác nhau giữa các node trong quá trình migration.
- Schema change có thể cần thời gian lan truyền trong cluster; không rollout code cần cột mới khi schema vẫn chưa sẵn sàng.

Ví dụ pha dual write ở Java theo một bản ghi:

```java
// PreparedStatement được tạo sẵn với câu CQL:
// UPDATE users_by_id SET name = ?, display_name = ? WHERE user_id = ?
var bound = updateUserName.bind(newName, newName, userId);
session.execute(bound);
```

Cập nhật nhiều cột trong cùng một partition có bảo đảm của Cassandra khác với transaction nhiều hệ thống. **Không mở rộng suy luận sang hai bảng hoặc hai partition** nếu chưa kiểm tra tính atomicity/isolation cụ thể.

### 12.2. Đổi kiểu không làm mất dữ liệu

Nếu `price_text` chứa chuỗi không đồng nhất, backfill `price_amount decimal` bằng Java sau khi parse. Chuẩn bị báo cáo invalid/missing và giữ cột cũ trong cửa sổ rollback. Không giả định ghi một giá trị mới tự xóa giá trị cũ; trong Cassandra tồn tại đồng thời hai cột cho đến khi dọn schema/data theo kế hoạch.

## 13. Neo4j: property linh hoạt, nhưng quan hệ và constraint cần kiểm soát

Neo4j cho phép node và relationship có tập property khác nhau. Có thể đổi `p.name` sang `p.displayName` bằng cách gắn property mới rồi sau đó xóa cũ, nhưng query, index, constraint và ứng dụng vẫn phụ thuộc vào tên property.

Ví dụ migrate theo batch:

```cypher
MATCH (p:Person)
WHERE p.displayName IS NULL AND p.name IS NOT NULL
WITH p
LIMIT $batchSize
SET p.displayName = p.name
RETURN count(p) AS migrated
```

Query này cập nhật số node giới hạn trong **một lần chạy**, có thể lặp lại đến khi không còn node hợp lệ cần migrate. Nó minh họa dữ liệu không có `displayName`; cần theo dõi trường hợp `displayName` đã có nhưng mâu thuẫn. Trong Cypher, property không tồn tại và `null` thường được xử lý cùng điều kiện `IS NULL`; vì vậy phải xem xét hợp đồng dữ liệu nếu cần phân biệt trạng thái thiếu.

Đối với property bắt buộc mới, cân nhắc index và constraint phù hợp trước/đúng thời điểm cutover. Ví dụ index thuộc tính:

```cypher
CREATE INDEX person_display_name IF NOT EXISTS
FOR (p:Person) ON (p.displayName);
```

Chỉ xóa property cũ sau khi mọi truy vấn đã chuyển:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
WITH p LIMIT $batchSize
REMOVE p.name
RETURN count(p) AS cleaned
```

Lưu ý truy vấn cập nhật theo batch cần theo dõi retry, tập node thay đổi và tác động concurrent write. Nếu đổi **kiểu property** như chuỗi sang số, không dựa vào `toInteger`/`toFloat` với đầu vào bất kỳ; phải xác định giá trị lỗi, làm tròn và ý nghĩa kiểu mới. Với thuộc tính mô hình graph, thay đổi tên relationship type hoặc cấu trúc quan hệ thường cần tạo relationship mới và chuyển truy vấn theo pha, không thể coi là đổi tên một field đơn giản.

## 14. Tác động đến index, query, schema validation và CDC

Trong cả bốn hệ, migration không kết thúc khi dữ liệu đã có field mới.

| Phần phụ thuộc | Rủi ro khi đổi field | Cần làm |
|---|---|---|
| Filter/sort/projection | Query vẫn đọc tên cũ hoặc sai kiểu | Tìm và chuyển tất cả query/caller, test dữ liệu hỗn hợp |
| Index | Query mới chậm hoặc index cũ chiếm dung lượng | Xây index mới trước cutover; đo plan; xóa cũ sau |
| Constraint/validator | Dữ liệu cũ không đạt ràng buộc mới | Expand validator, backfill, rồi siết theo giai đoạn |
| Serializer/deserializer | JSON/DTO cũ bỏ field mới hoặc lỗi parse | Contract test các phiên bản client |
| Cache | Key/value cache có schema cũ được trả về sau deploy | Thêm version/prefix, TTL, invalidation, warm-up |
| Change Data Capture | Consumer không hiểu event mới; reprocess sai | Version event, xử lý idempotent và checkpoint |
| Search/read model | Chỉ cập nhật nguồn gốc, index phái sinh vẫn cũ | Rebuild/replay hoặc dual update có đối soát |
| Backup/restore | Backup cũ chứa schema cũ, restore xong code mới lỗi | Test restore dữ liệu cũ qua reader mới và chạy migration |
| Report/export | SQL/CQL/Cypher query hoặc field map bị lệch | Đối chiếu báo cáo và file xuất từng phiên bản |
| Quyền truy cập | Field mới chứa dữ liệu nhạy cảm chưa được kiểm soát | Xem lại mask/log/projection/ACL |

Một vấn đề thường gặp là **sai lệch giữa source of truth và read model**. Ví dụ MongoDB giữ `displayName` mới nhưng Redis vẫn có JSON cũ; nếu reader lấy cache trước rồi không xử lý schema cũ, một số người dùng thấy tên không nhất quán. Cần có phiên bản cache hoặc cơ chế làm mới đồng bộ với kế hoạch migration.

## 15. Quan sát và điều khiển tiến độ migration

Một job thành công về mặt kỹ thuật cần chỉ số để quyết định có thể chuyển pha tiếp theo hay chưa.

| Chỉ số | Ý nghĩa |
|---|---|
| `legacy_records_total` | Record trong phạm vi còn chỉ có schema cũ |
| `new_field_coverage_ratio` | Tỷ lệ record có field mới **hợp lệ** theo validator |
| `migrate_attempts_total{outcome}` | Số lượt thành công, bị bỏ qua, conflict và lỗi |
| `legacy_new_conflict_total` | Số record có hai biểu diễn khác nhau |
| `migration_checkpoint_age_seconds` | Độ trễ xử lý so với dữ liệu thay đổi |
| `legacy_read_fallback_total` | Số lượt reader phải dùng field cũ |
| `old_writer_requests_total` | Lượng ghi từ phiên bản cũ còn tồn tại |
| `migration_db_latency_p95` | Tác động tới database dưới tải thật |
| `replication_lag / compaction / pool_wait` | Tác động phụ của backfill theo engine |
| `read_errors_by_schema_version` | Lỗi parse/validation do dữ liệu cũ, mới hoặc xung đột |

Không đưa raw user ID, key hay schema string có cardinality vô hạn vào nhãn metric. Log/tracing có thể giữ ID đã được kiểm soát để điều tra record lỗi; mask dữ liệu nhạy cảm.

### 15.1. Điều kiện chuyển pha dựa trên tín hiệu

Một bộ tiêu chí minh họa:

- Writer cũ đã ngừng phát sinh dữ liệu dạng cũ trong cửa sổ quan sát đủ dài.
- 100% record thuộc phạm vi có trường mới hợp lệ hoặc nằm trong danh sách ngoại lệ đã xử lý.
- Số conflict chưa xử lý bằng 0 theo tiêu chí nghiệp vụ.
- Fallback đọc trường cũ giảm về 0 hoặc chỉ còn nguồn đã được loại khỏi phạm vi.
- Query mới đáp ứng latency/error SLO, index mới đã sẵn sàng.
- Có backup và restore thử tương ứng, cùng phương án rollback code trước khi xóa dữ liệu.
- Người sở hữu dịch vụ downstream xác nhận đã nâng cấp parser/consumer.

Con số 100% là mục tiêu hợp đồng trong ví dụ; với dữ liệu legacy được lưu trữ theo chính sách retention hoặc trường optional, có thể dùng tiêu chí khác nhưng phải nêu rõ tập dữ liệu được tính mẫu số.

## 16. Test cho dữ liệu và ứng dụng đang ở nhiều phiên bản

### 16.1. Test ma trận trạng thái dữ liệu

Tối thiểu cần các trường hợp:

| Dữ liệu | Kỳ vọng của reader chuyển tiếp |
|---|---|
| Chỉ `name` | Đọc thành công theo fallback |
| Chỉ `displayName` | Đọc thành công từ field mới |
| Cả hai trùng nhau | Đọc thành công |
| Cả hai khác nhau | Phát hiện conflict, không âm thầm bỏ qua |
| Cả hai thiếu | Trả lỗi/mặc định theo hợp đồng |
| `displayName` sai kiểu | Phân loại dữ liệu lỗi, không tin là đã migrate |
| `priceText` hợp lệ | Chuyển sang Decimal128 không mất precision |
| `priceText` sai format | Đưa vào error bucket, không thay bằng 0 |
| Writer cũ ghi khi backfill đang chạy | Không mất update; bị phát hiện/catch-up |
| Backfill chạy lại cùng một record | Không nhân bản hoặc ghi đè field mới |

### 16.2. Ví dụ JUnit 5 cho reader rename

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class UserMigrationReaderTest {

    @Test
    void readsLegacyValueWhenNewFieldIsMissing() {
        assertEquals(
            "An",
            readDisplayName(new UserRaw("An", null))
        );
    }

    @Test
    void readsNewValueWhenLegacyIsMissing() {
        assertEquals(
            "An",
            readDisplayName(new UserRaw(null, "An"))
        );
    }

    @Test
    void rejectsConflictInsteadOfHidingIt() {
        assertThrows(
            IllegalStateException.class,
            () -> readDisplayName(new UserRaw("An", "Bình"))
        );
    }
}
```

Test này giả định `UserRaw` và hàm `readDisplayName` từ mục 7 nằm trong phạm vi truy cập của lớp test. Với integration test, dùng database/container thật để kiểm tra chính xác các dạng `missing/null/wrong type` và hành vi update có điều kiện.

### 16.3. Test chạy đồng thời

Thiết kế điểm đồng bộ để tái lập race condition:

```mermaid
sequenceDiagram
    participant T as Test
    participant M as Migrator
    participant W as Writer
    participant DB as NoSQL
    T->>M: Đọc name cũ
    M->>DB: Query record
    DB-->>M: name = "An"
    T->>W: Cho phép update
    W->>DB: Ghi name = "Bình" và displayName = "Bình"
    DB-->>W: Thành công
    T->>M: Tiếp tục backfill
    M->>DB: CAS nếu name vẫn bằng "An" và displayName thiếu
    DB-->>M: Không khớp; bỏ qua và đối soát
    M-->>T: Không ghi đè "Bình"
```

Không sử dụng thread chạy ngẫu nhiên và `Thread.sleep` để hy vọng tái hiện lỗi. Dùng barrier/latch hoặc kịch bản tách pha có kiểm soát. Cũng cần test mất kết nối giữa update và ACK, vì migration job có thể không biết một update đã thành công; điều kiện idempotent giúp xử lý trường hợp thử lại.

### 16.4. Kiểm thử rolling deploy và rollback

Chạy hỗn hợp Pod cũ/mới trên dataset bao gồm bản ghi cũ và mới:

1. Deploy reader tương thích, writer cũ vẫn tồn tại.
2. Phát hành writer dual write; đọc/ghi qua cả client v1/v2.
3. Backfill; tạo ghi đồng thời; đo conflict và coverage.
4. Rollback code về phiên bản tương thích đã xác nhận và kiểm tra hoạt động đọc/ghi.
5. Chuyển writer v3 chỉ ghi field mới sau điều kiện cho phép, xác nhận reader cũ đã biến mất.
6. Sau contract, thử restore backup cũ và quy trình migration bắt buộc trước khi dùng.

Không giả định rollback luôn là `kubectl rollout undo`: nếu dữ liệu đã bị xóa hoặc đổi kiểu phá tương thích, quay lại code cũ **không phục hồi được trường cũ**.

## 17. Rollback, backup và khả năng dừng migration

Mỗi pha nên có nút dừng rõ ràng và hậu quả khi dừng.

| Pha | Có thể rollback code? | Có thể rollback dữ liệu? | Quyết định cần ghi |
|---|---|---|---|
| Expand reader | Thường có | Chưa cần | Theo dõi lỗi parser và thời gian duy trì |
| Dual write | Có nếu writer còn giữ field cũ | Dữ liệu có thêm field, thường không cần xóa ngay | Sự tương thích của client cũ |
| Backfill | Thường có | Có thể ngừng và chạy tiếp, nếu idempotent | Checkpoint, đối soát và conflict |
| Cutover đọc mới | Có nếu field cũ vẫn được duy trì đầy đủ | Thường không cần rollback dữ liệu | Điều kiện bật lại fallback |
| Dừng ghi cũ | Chỉ về code cũ nếu dữ liệu vẫn bảo đảm tương thích | Không tự động | Kế hoạch quay về writer cũ |
| Xóa field/schema cũ | Có thể **không** an toàn | Cần backup/restore hoặc tái tạo có kiểm chứng | Quyết định phá tương thích, thời hạn retention |

Trước pha contract, cần backup hoặc phương án khôi phục được kiểm tra thật; ghi rõ **điểm có thể quay đầu**. Không nên xóa field cũ chỉ vì migration chạy thành công một lần. Nếu đã có dữ liệu mới ghi chỉ với định dạng mới, phục hồi nguyên trạng backup cũ có thể làm **mất các ghi phát sinh sau đó**; đây không phải rollback an toàn nếu không có cơ chế replay/reconcile.

## 18. Tình huống thực hành: hệ thống Java quản lý sản phẩm

**Bối cảnh:** API sản phẩm có các trường:

```json
{
  "productId": "p-1001",
  "name": "Bàn phím",
  "priceText": "129.90",
  "currency": "USD",
  "schemaVersion": 1
}
```

Mô hình mới:

```json
{
  "productId": "p-1001",
  "displayName": "Bàn phím",
  "priceAmount": { "$numberDecimal": "129.90" },
  "currency": "USD",
  "schemaVersion": 2
}
```

MongoDB là nguồn chuẩn, Redis cache product summary, Cassandra lưu event thay đổi giá và Neo4j lưu quan hệ gợi ý `(:Product)-[:RELATED_TO]->(:Product)`. Các service Java được rolling deploy nên nhiều phiên bản tồn tại đồng thời.

### 18.1. Thiết kế migration theo giai đoạn

**Giai đoạn A – Expand:**

- Reader xử lý `name/displayName` và `priceText/priceAmount`, với validation rõ.
- API output giữ hợp đồng với client cũ; không tự đổi response field nếu đó là breaking change.
- Thêm field mới tại data model; tạo index/query nếu cần và kiểm tra cả record cũ lẫn mới.
- Cache Redis dùng version field hoặc prefix; consumer Cassandra/Neo4j hiểu event schema mới trước khi producer đổi format.

**Giai đoạn B – Dual write:**

- Mỗi update sản phẩm trong MongoDB ghi cả hai phiên bản cùng giá trị.
- Định dạng mới dùng BigDecimal/Decimal128; định dạng cũ chỉ giữ để tương thích.
- Event có schema version hoặc payload tương thích; producer không phát event chỉ đọc được bởi consumer mới khi consumer cũ vẫn hoạt động.

**Giai đoạn C – Backfill:**

- Quét document theo `productId` hoặc khóa ổn định.
- Với tên: ghi `displayName` có điều kiện, không ghi đè thay đổi mới.
- Với giá: parse string theo hợp đồng cũ, phân loại invalid; ghi `priceAmount` có điều kiện, không làm tròn tùy tiện.
- Cập nhật Redis cache theo version mới hoặc để key cũ hết TTL và làm nóng cache mới.
- Đối soát graph/event dựa trên `productId` bất biến, không dựa vào internal ID của database.

**Giai đoạn D – Cutover và contract:**

- Kiểm tra coverage, số conflict, fallback read, lỗi parser, consumer lag và p95 latency.
- Chuyển các reader sang trường mới, xác nhận không còn Pod/job cũ.
- Ngừng ghi trường cũ trước; quan sát qua chu kỳ traffic thực tế.
- Xóa field, query/index và code cũ sau khi chứng minh không còn phụ thuộc và đã có backup/rollback plan.

### 18.2. Bài tập cần thực hiện

1. Vẽ ma trận reader v1/v2/v3 với record cũ, hỗn hợp, mới và record lỗi.
2. Viết JUnit 5 tests cho `parseLegacyPrice` với các giá trị `"0.00"`, `"129.90"`, `"1,299.00"`, `"N/A"`, số âm và giá trị quá lớn. Ghi rõ kết quả hợp đồng cho từng trường hợp.
3. Viết lệnh/driver MongoDB backfill có điều kiện; tạo test trong đó writer sửa giá khi job đã đọc nhưng chưa ghi.
4. Giả lập 10.000 document, trong đó 100 document sai format; báo thống kê được migrate, bị bỏ qua và cần xử lý thủ công.
5. Thử chuyển Redis cache v1 → v2, đo cache hit/miss và đảm bảo không làm DB nguồn quá tải.
6. Xác nhận consumer Cassandra và truy vấn Neo4j dùng đúng field/schema event mới.
7. Trình bày kế hoạch rollback khi đang dual write và khi field cũ đã bị xóa.

### 18.3. Tiêu chí nghiệm thu

- Mọi bản ghi hợp lệ được đọc đúng trong các giai đoạn hỗn hợp.
- Không có mất độ chính xác khi chuyển tiền sang kiểu mới.
- Backfill idempotent, không ghi đè giá trị mới, có checkpoint và báo cáo record lỗi.
- Không có consumer hoặc writer cũ còn phụ thuộc field bị xóa tại thời điểm contract.
- Dữ liệu gốc, Redis cache, Cassandra event và Neo4j graph được đối soát theo ID nghiệp vụ.
- Có bằng chứng về hiệu năng, độ đúng, thời gian hoàn tất và khả năng khôi phục nếu migration bị gián đoạn.

## 19. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Xóa tên cũ khi code v1 còn chạy | Null/error hoặc ghi lại field cũ | Expand reader, dual write, xác nhận hết client v1 |
| Dùng `newField ?? oldField` mà không kiểm tra conflict | Hai phiên bản khác nhau bị che giấu | Định nghĩa source of truth và conflict policy |
| Đổi kiểu ngay dưới cùng một field | Java parser không chịu được dữ liệu trộn kiểu | Dùng field mới và bước chuyển đổi rõ |
| Chuyển tiền qua `double` | Sai precision/rounding | BigDecimal/Decimal128 hoặc minor units có quy tắc |
| Backfill không điều kiện | Ghi đè thay đổi từ writer mới | CAS/conditional update và retry có kiểm soát |
| Coi quét xong là thành công | Writer cũ vẫn tạo record legacy | Theo dõi old writer và chạy catch-up |
| Xóa cột Cassandra ngay | Ảnh hưởng schema, tombstone, read compatibility | Chuyển đọc/ghi trước, dọn cuối cùng |
| Dùng Redis SCAN như snapshot cố định | Bỏ sót/đếm sai key đang thay đổi | Duyệt có kiểm chứng và cơ chế catch-up |
| Chỉ đo số record đã cập nhật | Bỏ qua dữ liệu parse lỗi/xung đột | Coverage hợp lệ, error bucket và reconciliation |
| Không chuyển index trước reader | Query mới chậm, timeout | Xây index và kiểm tra plan trước cutover |
| Rollback code sau khi đã xóa dữ liệu cũ | Code cũ không đọc được | Xác định điểm phá tương thích và kế hoạch restore |
| Quên CDC, cache, batch jobs | Dữ liệu hai thế hệ tồn tại kéo dài | Liệt kê toàn bộ consumer, version event/cache |

## 20. Checklist trước khi kết thúc migration

- [ ] Đã phân loại thay đổi: thêm, đổi tên, đổi kiểu hay loại bỏ, cùng tác động nghiệp vụ.
- [ ] Có ma trận tương thích reader/writer, dữ liệu cũ/mới và chiến lược rolling deploy.
- [ ] Reader mới đã xử lý missing/null/invalid và conflict rõ ràng.
- [ ] Writer chuyển tiếp giữ được hợp đồng của client cũ trong cửa sổ cần thiết.
- [ ] Có chiến lược backfill idempotent, CAS/checkpoint, rate limit và khả năng resume.
- [ ] Kiểu mới được kiểm chứng về precision, range, đơn vị và timestamp/TTL nếu có.
- [ ] Index, query, validation, CDC, cache, event và read model đã được kiểm kê.
- [ ] Có số đo coverage **hợp lệ**, conflict, fallback read, old writer và latency.
- [ ] Các test với concurrent write, lỗi mạng, retry và rolling deploy đã được kiểm tra.
- [ ] Đã đối chiếu dữ liệu trên MongoDB, Redis, Cassandra và Neo4j theo vai trò thực tế.
- [ ] Có phương án rollback ở từng pha và backup/restore đã được thử trước contract.
- [ ] Chỉ xóa field cũ khi đã chứng minh mọi consumer không còn phụ thuộc.

## 21. Ghi nhớ

Tiến hóa dữ liệu NoSQL phải bắt đầu từ **hợp đồng tương thích**, sau đó mới đến lệnh cập nhật field. Thêm field cần giải quyết bản ghi thiếu dữ liệu; đổi tên cần hỗ trợ nhiều phiên bản reader/writer; đổi kiểu cần bảo toàn ý nghĩa và độ chính xác; xóa field phải diễn ra sau khi mọi phụ thuộc cũ được dỡ bỏ.

Với Java truy cập MongoDB, Redis, Cassandra và Neo4j, quy trình expand → migrate → verify → contract giúp triển khai dần, kiểm tra được và có điểm dừng an toàn. Một migration chỉ hoàn tất khi dữ liệu, code, index, event và các hệ đọc phụ đều thống nhất theo hợp đồng mới, có bằng chứng từ kiểm thử và quan sát vận hành.
