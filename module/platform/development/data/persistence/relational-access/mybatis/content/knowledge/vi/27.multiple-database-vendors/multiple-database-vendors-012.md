# Xây bộ kiểm thử tương thích trên từng hệ quản trị được hỗ trợ

Một mapper chạy được trên một hệ quản trị chưa chứng minh ứng dụng hỗ trợ các hệ quản trị khác. Khác biệt có thể nằm ở cú pháp SQL, kiểu dữ liệu, generated keys, locking, trạng thái transaction sau lỗi hoặc cách driver xử lý callable/cursor.

Bộ kiểm thử tương thích nên dùng cùng một hợp đồng nghiệp vụ cho các vendor được hỗ trợ, nhưng chạy trên database và JDBC driver thực tế của từng vendor. Mục tiêu là chứng minh những hành vi đã cam kết, đồng thời phát hiện rõ phần khác biệt cần được tách theo dialect.

## 1. Định nghĩa “được hỗ trợ” bằng một ma trận cụ thể

Không chỉ ghi “hỗ trợ PostgreSQL, MySQL, Oracle, SQL Server” rồi chạy một test trên một phiên bản bất kỳ.

Một dòng ma trận cần xác định:

```text
Vendor và phiên bản database
JDBC driver và phiên bản
JDK runtime test
Dòng MyBatis/MyBatis-Spring/starter
Migration/schema áp dụng
Timezone/collation hoặc cấu hình ảnh hưởng semantics
Những tính năng được tuyên bố hỗ trợ
```

Bảng kế hoạch minh họa, không thay thế phiên bản cần lựa chọn cho dự án:

| Target | Database version đã chọn | Driver đã chọn | Phạm vi tính năng |
|---|---|---|---|
| postgres-min | Phiên bản thấp nhất dự án hỗ trợ | Bộ driver đã xác minh | Hợp đồng chung và nhánh PostgreSQL |
| postgres-current | Một phiên bản triển khai mục tiêu khác | Bộ driver đã xác minh | Các đường ứng dụng dùng |
| mysql-target | Phiên bản mục tiêu | Bộ driver đã xác minh | Hợp đồng chung và nhánh MySQL |
| oracle-target | Phiên bản mục tiêu | Bộ driver đã xác minh | Các tính năng Oracle được hỗ trợ |
| sqlserver-target | Phiên bản mục tiêu | Bộ driver đã xác minh | Các tính năng SQL Server được hỗ trợ |

Chỉ đưa vendor thực sự cần hỗ trợ vào ma trận. Nếu không kiểm thử một tính năng trên một target, đừng dùng một nhãn “đa DB” quá rộng để ngầm hứa tính năng đó hoạt động.

## 2. Kiểm thử hợp đồng chung và kiểm thử đặc thù

```mermaid
flowchart TD
    C[Hợp đồng mapper/service dùng chung] --> P[Fixture PostgreSQL]
    C --> M[Fixture MySQL]
    C --> O[Fixture Oracle]
    C --> S[Fixture SQL Server]
    P --> PC[Kiểm thử đặc thù PostgreSQL]
    M --> MC[Kiểm thử đặc thù MySQL]
    O --> OC[Kiểm thử đặc thù Oracle]
    S --> SC[Kiểm thử đặc thù SQL Server]
```

Hợp đồng chung có thể là:

- Ghi rồi đọc lại giữ đúng giá trị nghiệp vụ.
- Tìm theo khóa không tồn tại trả đúng kết quả.
- Unique constraint bảo vệ khóa nghiệp vụ.
- Transaction rollback mọi thay đổi thuộc cùng đơn vị.
- Phân trang không vượt giới hạn và giữ thứ tự đã quy định.

Phần đặc thù có thể là cú pháp `SKIP LOCKED`, thủ tục có OUT cursor hoặc một loại generated key. Không ép một test đặc thù chạy như hợp đồng chung nếu ứng dụng không cam kết tính năng tương đương trên mọi DB.

Ngược lại, không bỏ qua mọi test thất bại bằng điều kiện “vendor này khác”. Cần phân biệt khác biệt đã được thiết kế với lỗi chưa được xử lý.

## 3. Dùng DB thật cho kiểm chứng vendor

Có thể cấp database thử nghiệm bằng container, instance tạm hoặc một môi trường kiểm thử chuyên dụng. Cách cấp tài nguyên phụ thuộc hạ tầng; điều quan trọng là nó dùng đúng engine và cấu hình cần kiểm tra.

Một database nhúng có thể hữu ích cho test nhanh, nhưng chế độ mô phỏng cú pháp không tái hiện đầy đủ:

- Locking và deadlock.
- Transaction isolation.
- Trạng thái transaction sau lỗi SQL.
- Kiểu ngày giờ và timezone.
- Generated keys.
- Metadata JDBC.
- Stored procedure và streaming.

Không dùng kết quả pass trên một chế độ “compatibility” của DB khác làm bằng chứng duy nhất cho vendor được tuyên bố hỗ trợ.

Các database thử nghiệm cần được cô lập khỏi dữ liệu vận hành. Credential được cấp từ môi trường/secret của CI, không commit mật khẩu đang dùng vào source của test.

## 4. Fixture phải tạo cùng mô hình logic

DDL có thể khác giữa vendor, nhưng schema thử nghiệm cần biểu đạt cùng bất biến.

Ví dụ mô hình:

```text
catalog_item
  id: định danh không null
  sku: khóa nghiệp vụ duy nhất
  amount: số thập phân có precision/scale đã quy định
  enabled: boolean nullable theo hợp đồng
  created_at: kiểu thời gian có ý nghĩa đã xác định
```

Migration từng vendor có thể dùng các kiểu khác nhau, nhưng phải có cùng quy tắc về null, uniqueness và phạm vi giá trị.

Cần kiểm tra migration hoàn tất trước khi chạy mapper test. Một test thất bại vì thiếu bảng không nên bị báo như một lỗi ánh xạ BigDecimal; phân loại lỗi setup riêng giúp chẩn đoán đúng.

Không tạo schema bằng một cơ chế cho test rồi dùng migration hoàn toàn khác ở triển khai mà không có kiểm chứng bổ sung. Test cần phản ánh đường tạo/nâng schema thực tế đủ gần để có ý nghĩa.

## 5. Ghi nhận đúng vendor mà factory đang dùng

Trước các assertion nghiệp vụ, xác minh hạ tầng mục tiêu:

```java
String databaseId = sqlSessionFactory.getConfiguration().getDatabaseId();
```

Đối chiếu với ID dự kiến của target, ví dụ `postgres`, `mysql`, `oracle` hoặc `sqlserver` theo mapping của dự án.

Có thể ghi nhận product name/product version từ JDBC metadata để báo cáo test. Không log URL có credential, password hoặc toàn bộ cấu hình datasource.

Việc này phát hiện các lỗi như:

- Profile target không được kích hoạt.
- Test bị thay datasource bằng một DB nhúng ngoài ý muốn.
- Provider bean chưa được áp dụng cho factory tự tạo.
- Mapping tên vendor không khớp metadata.
- Mapper đang trỏ nhầm factory khi có nhiều datasource.

Có đúng `_databaseId` là điều kiện đầu vào, chưa phải bằng chứng toàn bộ SQL của vendor đã chạy đúng.

## 6. Một hợp đồng JUnit dùng lại cho nhiều profile

Ví dụ kiến trúc test cho ứng dụng Spring Boot có một factory/transaction manager trong mỗi target:

```java
@org.springframework.boot.test.context.SpringBootTest
public abstract class CatalogMapperContract {
    @org.springframework.beans.factory.annotation.Autowired
    protected CatalogItemMapper mapper;

    @org.springframework.beans.factory.annotation.Autowired
    protected org.springframework.transaction.PlatformTransactionManager manager;

    @org.springframework.beans.factory.annotation.Autowired
    protected org.apache.ibatis.session.SqlSessionFactory factory;

    protected abstract String expectedDatabaseId();

    protected org.springframework.transaction.support.TransactionTemplate tx() {
        return new org.springframework.transaction.support.TransactionTemplate(
            manager
        );
    }

    @org.junit.jupiter.api.Test
    void usesExpectedVendor() {
        org.junit.jupiter.api.Assertions.assertEquals(
            expectedDatabaseId(),
            factory.getConfiguration().getDatabaseId()
        );
    }
}
```

Các lớp target:

```java
@org.springframework.test.context.ActiveProfiles("compat-postgres")
class PostgresCatalogContract extends CatalogMapperContract {
    @Override
    protected String expectedDatabaseId() { return "postgres"; }
}
```

```java
@org.springframework.test.context.ActiveProfiles("compat-mysql")
class MySqlCatalogContract extends CatalogMapperContract {
    @Override
    protected String expectedDatabaseId() { return "mysql"; }
}
```

Các profile cần được cấu hình với datasource/migration tương ứng. Tên profile trong ví dụ không tự khởi tạo container hoặc database; fixture của dự án chịu trách nhiệm cấp tài nguyên và truyền thuộc tính kết nối.

Có thể dùng parameterized test hoặc một test harness khác nếu phù hợp. Điều cần giữ là cùng hợp đồng được thực thi trên từng target, không phải một bản test bị sao chép rồi dần khác nhau.

## 7. Test round-trip qua commit và session mới

Giả định mapper hợp đồng có các thao tác:

```java
int insert(String sku, java.math.BigDecimal amount, Boolean enabled);
CatalogRow findBySku(String sku);
int deleteBySku(String sku);
long countBySku(String sku);
```

Trong mã thật, khai báo `@Param` và result mapping phù hợp. `CatalogRow` có accessor cho dữ liệu cần kiểm tra. Đường đọc kiểm thử cần kiểm soát cache để thực sự quan sát giá trị qua JDBC.

Một test thêm vào lớp hợp đồng:

```java
@org.junit.jupiter.api.Test
void roundTripsDecimalAndBoolean() {
    String sku = "ct-" + java.util.UUID.randomUUID();
    var amount = new java.math.BigDecimal("1234.50");

    try {
        tx().executeWithoutResult(status -> {
            mapper.insert(sku, amount, Boolean.TRUE);
        });

        CatalogRow actual = tx().execute(status -> mapper.findBySku(sku));

        org.junit.jupiter.api.Assertions.assertNotNull(actual);
        org.junit.jupiter.api.Assertions.assertEquals(
            0, amount.compareTo(actual.getAmount())
        );
        org.junit.jupiter.api.Assertions.assertEquals(
            Boolean.TRUE, actual.getEnabled()
        );
    } finally {
        tx().executeWithoutResult(status -> mapper.deleteBySku(sku));
    }
}
```

Test không có transaction bao ngoài, nên hai callback tạo các ranh giới độc lập theo cấu hình thông thường. Lần ghi đã hoàn tất trước lần đọc, giúp kiểm tra chuyển đổi thực tế thay vì chỉ lấy một đối tượng còn trong local cache của lần ghi.

So sánh `BigDecimal.compareTo` trong ví dụ kiểm tra giá trị số. Nếu scale là một phần hợp đồng, thêm assertion scale riêng thay vì bỏ qua khác biệt đó.

Với cache cấp hai, dùng statement đọc bỏ cache hoặc fixture có cache được kiểm soát. Một test round-trip không nên pass chỉ nhờ nhận lại dữ liệu Java đã được cache mà chưa chứng minh biểu diễn DB.

## 8. Kiểm tra rollback bằng transaction manager thật

Một test rollback có thể dùng exception chủ đích:

```java
@org.junit.jupiter.api.Test
void rollsBackInsertWhenAttemptFails() {
    String sku = "rb-" + java.util.UUID.randomUUID();

    org.junit.jupiter.api.Assertions.assertThrows(
        DeliberateFailure.class,
        () -> tx().executeWithoutResult(status -> {
            mapper.insert(sku, new java.math.BigDecimal("10.00"), Boolean.FALSE);
            throw new DeliberateFailure();
        })
    );

    Long remaining = tx().execute(status -> mapper.countBySku(sku));
    org.junit.jupiter.api.Assertions.assertEquals(Long.valueOf(0L), remaining);
}

static class DeliberateFailure extends RuntimeException {
}
```

Sử dụng `TransactionTemplate` giúp test sở hữu rõ transaction. Khi dùng factory với `SpringManagedTransactionFactory`, không nên mở raw session rồi mặc định `openSession(false)` luôn thiết lập đúng một transaction thủ công độc lập với mọi cấu hình datasource.

Ngoài test transaction cấp mapper, cần test service qua proxy nếu muốn kiểm chứng `@Transactional`, self-invocation, propagation và transaction manager mà service chọn. Hai mức test có mục tiêu khác nhau.

## 9. Ma trận dữ liệu biên theo kiểu

| Nhóm | Ca kiểm tra quan trọng |
|---|---|
| Boolean | true, false, null nếu cho phép; mã 0/1 hoặc Y/N sai nếu schema dùng encoding |
| Chuỗi | Rỗng, null, Unicode, độ dài biên, quy tắc so sánh hoa/thường theo hợp đồng |
| Số chính xác | Precision/scale biên, giá trị vượt phạm vi, làm tròn hoặc từ chối đúng chính sách |
| Ngày | Ngày cuối tháng, năm nhuận, không đổi ngày ngoài ý muốn |
| Timestamp/offset | Cùng instant qua timezone khác nhau; precision đã khai báo |
| Generated keys | ID được gán đúng sau insert/flush theo chiến lược hỗ trợ |
| Null JDBC | Bind/read null đúng kiểu, không đổi thành 0/false trái hợp đồng |

Đừng chỉ dùng một bản ghi toàn giá trị đơn giản như 1, true và một ngày không có phần lẻ. Những giá trị đó có thể không làm lộ khác biệt driver hoặc schema.

Các assertion cần kiểm tra ý nghĩa đã cam kết. Ví dụ nếu DB không lưu offset gốc, không bắt nó giữ nguyên offset chỉ vì đối tượng đầu vào có offset; hãy kiểm tra instant và dữ liệu vùng riêng nếu đó là thiết kế.

## 10. Kiểm tra SQL động và statement theo databaseId

Mỗi target cần chạy ít nhất những statement có nhánh vendor. Chỉ xác minh factory có database ID đúng không chứng minh nhánh SQL tạo ra hợp lệ.

Có thể kết hợp:

1. Kiểm tra statement ID được đăng ký.
2. Xem BoundSql hoặc dấu vết JDBC để xác nhận nhánh được chọn.
3. Thực thi trên DB thật với dữ liệu có thể kiểm tra.

Các vùng thường cần case riêng:

```text
LIMIT/OFFSET/FETCH/TOP
Upsert và insert-if-absent
Sequence/identity/generated keys
Boolean literal và phép toán ngày giờ
Locking clauses
Stored procedure/callable parameters
```

Không thay `Configuration.databaseId` trên cùng factory dùng chung giữa các test chạy đồng thời. Các định nghĩa statement đặc thù có thể đã được chọn lúc nạp; một factory test độc lập cho từng target dễ kiểm soát hơn.

## 11. Kiểm tra lỗi và trạng thái transaction sau lỗi

Một bộ tương thích cần kiểm tra cả đường thất bại:

- Duplicate key có được phân loại đúng không?
- Foreign key/NOT NULL có bị nhầm thành duplicate không?
- Sau lỗi, transaction có cần rollback trước khi dùng tiếp không?
- Deadlock hoặc serialization failure có mã lỗi mà retry policy nhận biết không?
- Lỗi OUT parameter, kiểu không phù hợp hoặc cursor đóng sớm được báo thế nào?

Không bắt mọi exception rồi chỉ assert “có lỗi”. Nếu service cần phân biệt một loại xung đột cụ thể, test phải kiểm tra đủ thông tin để bảo đảm cách phân loại đó hoạt động.

Cũng không phụ thuộc một chuỗi thông báo tiếng Anh của driver nếu hợp đồng có thể dùng mã lỗi, SQLState hoặc kiểu exception được dịch phù hợp. Thông báo có thể khác theo driver/cấu hình.

## 12. Kiểm tra đồng thời bằng transaction thật

Những hợp đồng về khóa, version hoặc quota cần ít nhất hai transaction độc lập, với thứ tự được điều phối bằng latch/barrier và timeout hữu hạn.

Ví dụ:

```text
A lấy khóa hàng X
B thử cập nhật/khóa X
Xác nhận B chờ hoặc thất bại theo chính sách
A hoàn tất
B tiếp tục hoặc được retry
Kiểm tra bất biến cuối
```

Mỗi luồng phải có session/transaction phù hợp của riêng nó. Không chia sẻ `SqlSession` thủ công để tạo ra một phép thử “hai luồng” nhưng chỉ có một tài nguyên không thread-safe.

Các test concurrency thường nên chạy trên từng vendor vì isolation, gap/range lock và trạng thái lỗi có thể khác nhau. Dùng `sleep` để hy vọng hai transaction xen kẽ đúng lúc dễ tạo test không ổn định.

## 13. Kiểm tra batch, procedure và streaming theo năng lực đã khai báo

Không đưa mọi tính năng vào một test tổng hợp khó chẩn đoán. Chia thành các nhóm:

| Nhóm | Bằng chứng cần có |
|---|---|
| Batch | Flush đúng, lỗi một phần được rollback theo ranh giới, generated keys đúng nếu dùng |
| Procedure | IN/OUT/INOUT, kiểu null, result set/update count và transaction |
| Cursor/handler | Tiêu thụ trong vòng đời đúng, đóng khi lỗi/dừng, fetch phù hợp driver |
| Cache | Tách local cache/cấp hai, invalidation sau commit và giới hạn liên tiến trình |

Nếu một vendor không được hỗ trợ một capability, hãy biểu đạt điều đó trong ma trận và API. Không tự đánh dấu pass khi driver ném unsupported; đó chỉ là một pass nếu hợp đồng thật sự yêu cầu từ chối tính năng theo cách được kiểm tra.

## 14. Cô lập fixture khi chạy song song

Để test không ảnh hưởng nhau:

- Dùng database/schema hoặc vùng dữ liệu riêng theo worker/target.
- Dùng khóa dữ liệu có định danh lần chạy.
- Cleanup những dữ liệu đã commit theo phạm vi sở hữu của test.
- Không để test này drop/reset schema mà test khác đang dùng.
- Kiểm soát cache của factory hoặc dùng context độc lập khi cần.

Các thao tác DDL có semantics transaction khác nhau giữa DB; không mặc định rollback test sẽ xóa mọi thay đổi schema. Để fixture provisioning/migration quản lý schema rõ ràng.

Spring có thể tái sử dụng application context giữa các test. Profile/properties và tài nguyên target cần được tổ chức sao cho context không tiếp tục dùng datasource cũ khi test tưởng đã đổi DB. Không cần tắt toàn bộ context cache nếu không có lý do; hãy kiểm soát đúng ranh giới fixture.

Số database/container và số test song song phải phù hợp tài nguyên CI. Quá nhiều target cùng tranh CPU/IO có thể tạo timeout do môi trường thay vì lỗi logic, nhưng không nên bỏ qua timeout mà chưa xác định nguyên nhân.

## 15. Phân tầng CI theo rủi ro và chi phí

Một cấu trúc có thể là:

```text
Mỗi thay đổi:
  kiểm tra nhanh + target chính cho các mapper liên quan

Trước khi chấp nhận thay đổi ảnh hưởng đa vendor:
  toàn bộ hợp đồng trên các target được hỗ trợ

Khi đổi driver/JDK/Boot/MyBatis hoặc migration:
  nhóm tương thích bị ảnh hưởng + các capability quan trọng
```

Phân tầng giúp phản hồi nhanh nhưng không được biến thành chỉ chạy vendor phụ vào một thời điểm không ai xem. Trước khi tuyên bố một bản phát hành vẫn hỗ trợ một target, phải có bằng chứng kiểm thử phù hợp.

Kết quả nên ghi:

```text
Commit/artifact kiểm tra
Database và version thực tế
Driver/JDK/bộ thư viện thực tế
Migration áp dụng
Nhóm test đã chạy, pass/fail/skipped và lý do
Thời gian và thông tin chẩn đoán không chứa bí mật
```

Không dùng một nhãn xanh chung che việc một target không được chạy hoặc bị skip toàn bộ.

## 16. Phân loại thất bại để sửa đúng nơi

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Hạ tầng fixture | DB chưa sẵn sàng, thiếu quyền tạo schema | Sửa provisioning/readiness/quyền test |
| Migration | Kiểu/constraint sai hoặc thiếu bảng | Sửa migration của target |
| Wiring | Factory/provider/mapper scan sai | Sửa cấu hình Spring/MyBatis |
| SQL dialect | Cú pháp hoặc hàm không hỗ trợ | Tách/chỉnh statement vendor |
| Mapping/JDBC | Null, precision, timezone, generated keys sai | Sửa kiểu/TypeHandler/hợp đồng driver |
| Transaction/concurrency | Không rollback, khóa khác kỳ vọng | Sửa ranh giới và giao thức theo DB |
| Kỳ vọng test sai | Assert offset gốc trong kiểu chỉ giữ instant | Làm rõ hợp đồng, không che lỗi dữ liệu thật |

Một bộ test tương thích có giá trị khi nó nói rõ phần nào của hợp đồng hoạt động trên target nào và cung cấp bằng chứng đủ để chẩn đoán khi không hoạt động. Giữ test chung theo ý nghĩa nghiệp vụ, fixture theo vendor và quan sát tài nguyên thật giúp ứng dụng MyBatis duy trì hỗ trợ đa hệ quản trị một cách có thể kiểm chứng.