# Kiểm thử cache giữa nhiều phiên có cập nhật dữ liệu

Một test gọi Mapper hai lần trong cùng `SqlSession` chưa chứng minh second-level cache hoạt động. Một test cập nhật rồi đọc bằng cùng session cũng chưa chứng minh session khác nhìn thấy dữ liệu mới.

Cache MyBatis cần được kiểm tra cùng với vòng đời session, commit/rollback, namespace và cách dữ liệu được cập nhật. Kết quả đúng về giá trị chưa đủ để khẳng định cache hit; số truy vấn giảm cũng chưa đủ để chứng minh dữ liệu không bị cũ. Test cần kiểm chứng cả tính đúng của dữ liệu lẫn đường truy cập database.

## 1. Phân biệt hai tầng cache trước khi tạo kịch bản

| Khía cạnh | Local cache | Second-level cache |
|---|---|---|
| Phạm vi | Executor/session theo cấu hình | Cache được cấu hình cho namespace hoặc chia sẻ qua `cache-ref` |
| Kịch bản điển hình | Cùng session đọc lại cùng truy vấn | Session khác đọc một kết quả đã được công bố |
| Yếu tố quan trọng | `localCacheScope`, clear/commit/rollback, query key | `cacheEnabled`, `useCache`, `flushCache`, transaction cache, namespace |
| Test chỉ gọi hai lần trong một session | Có thể đã gặp local cache | Chưa chứng minh cache liên phiên |

`useCache=false` trên SELECT chủ yếu liên quan đến second-level cache; không tương đương loại bỏ mọi local cache. Một session dài vẫn có thể giữ kết quả ở local cache tùy cấu hình.

Second-level cache không tự theo dõi tất cả bảng xuất hiện trong SQL. Một UPDATE ở namespace khác hoặc một cập nhật ngoài MyBatis có thể không làm cache đọc bị vô hiệu hóa như ứng dụng mong muốn.

## 2. Xác định cấu hình và mô hình dữ liệu cho test

Ví dụ bảng:

```sql
CREATE TABLE price (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);
```

Dữ liệu ban đầu:

```text
tenant_id = 7
id        = 10
amount    = 100.00
version   = 0
```

Mapper:

```java
package com.example.price;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;

public interface PriceMapper {
    PriceRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    PriceRow findLocalOnly(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int setAmount(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("amount") BigDecimal amount
    );
}
```

XML:

```xml
<mapper namespace="com.example.price.PriceMapper">
  <cache eviction="LRU" size="128" readOnly="false"/>

  <resultMap id="price" type="com.example.price.PriceRow">
    <id property="tenantId" column="tenant_id"/>
    <id property="id" column="id"/>
    <result property="amount" column="amount"/>
    <result property="version" column="version"/>
  </resultMap>

  <sql id="findSql">
    SELECT tenant_id, id, amount, version
    FROM price
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </sql>

  <select id="findById" resultMap="price"
          useCache="true" flushCache="false">
    <include refid="findSql"/>
  </select>

  <select id="findLocalOnly" resultMap="price"
          useCache="false" flushCache="false">
    <include refid="findSql"/>
  </select>

  <update id="setAmount" flushCache="true">
    UPDATE price
    SET amount = #{amount, jdbcType=NUMERIC},
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </update>
</mapper>
```

`PriceRow` là JavaBean có các thuộc tính trên và triển khai `Serializable`, gồm dữ liệu bên trong có thể được serialize. Điều này phù hợp cache read/write được chọn bằng `readOnly="false"` trong ví dụ.

Nếu dùng `readOnly="true"`, cách chia sẻ object có hợp đồng khác; ứng dụng phải xử lý đúng khả năng dùng chung đối tượng. Không đổi cấu hình chỉ để né một lỗi serialize mà chưa đánh giá tính an toàn khi object bị sửa.

Cấu hình test đặt rõ `cacheEnabled=true`, `localCacheScope=SESSION`, không có expiration hay cache adapter ngoài làm thay đổi kỳ vọng. Các test được chạy trên fixture database độc lập và không có transaction Spring bên ngoài vô tình gộp các session.

## 3. Quan sát SQL thật thay vì suy ra từ giá trị

Nếu cả lần đọc database lẫn cache đều trả `100.00`, assertion giá trị không phân biệt được hai đường đó.

Cần một query probe ở tầng JDBC/datasource hoặc một cơ chế kiểm thử phù hợp để đếm số SELECT thật của truy vấn `price`. Probe này là công cụ test do dự án cấu hình, không phải một API đếm query có sẵn trong `SqlSession`.

Ví dụ các helper của fixture:

```java
private PriceRow readAndCommit(long tenantId, long id) {
    try (SqlSession session = factory.openSession(false)) {
        PriceRow row = session.getMapper(PriceMapper.class)
            .findById(tenantId, id);
        session.commit();
        return row;
    }
}
```

```java
private void clearPriceCache() {
    Cache cache = factory.getConfiguration()
        .getCache(PriceMapper.class.getName());
    if (cache == null) {
        throw new IllegalStateException("Price cache is not configured");
    }
    cache.clear();
}
```

Các helper dùng `org.apache.ibatis.session.SqlSession` và `org.apache.ibatis.cache.Cache`. Việc clear trực tiếp ở đây phục vụ cô lập fixture; không phải chiến lược invalidation production được đề xuất cho mọi request.

Trước mỗi kịch bản:

1. Không còn session cũ có thay đổi cache đang chờ công bố.
2. Đưa database về dữ liệu ban đầu và commit fixture.
3. Xóa cache namespace đang kiểm tra.
4. Reset probe sau các câu chuẩn bị dữ liệu.

Nếu các test chia sẻ cùng factory/cache và chạy song song, một test có thể xóa cache của test khác. Cần cô lập hoặc sắp xếp phạm vi chạy phù hợp.

## 4. Kịch bản đầu tiên: đọc liên phiên sau commit

```text
Session A: SELECT → database, nhận 100.00
Session A: commit
Session B: SELECT cùng statement và tham số → nhận 100.00 từ cache
```

Test minh họa, trong đó `probe` là fixture đếm SELECT JDBC:

```java
@Test
void sharesACommittedReadAcrossDifferentSessions() {
    clearPriceCache();
    probe.reset();

    PriceRow first = readAndCommit(7L, 10L);
    PriceRow second = readAndCommit(7L, 10L);

    assertEquals(
        0,
        new BigDecimal("100.00").compareTo(first.getAmount())
    );
    assertEquals(
        0,
        new BigDecimal("100.00").compareTo(second.getAmount())
    );
    assertEquals(1, probe.priceSelectCount());
}
```

Điều kiện để kết luận second-level cache được kiểm tra là A và B thực sự là hai session/connection theo cấu hình phù hợp, không chỉ hai biến tham chiếu đến cùng một session được Spring gắn vào transaction.

Không dùng `assertSame(first, second)` làm tiêu chí cache hit. Cache read/write có thể trả các bản sao được deserialize; cùng dữ liệu không có nghĩa cùng reference.

## 5. Công bố cache có ranh giới giao dịch

Với cơ chế transactional cache chuẩn, một kết quả mới đọc không đơn giản được đưa ngay vào cache chia sẻ tại mọi thời điểm. Kịch bản cần kiểm tra:

```text
A đọc 100.00 nhưng chưa hoàn tất.
B là session khác, đọc cùng truy vấn.
B vẫn cần SELECT nếu chưa có giá trị cache đã công bố từ nguồn khác.
A commit.
C đọc cùng truy vấn và có thể dùng giá trị đã được A công bố.
```

Để không làm nhiễu kịch bản, B có thể dùng `rollback(true)` nhằm hủy phần cache chờ công bố của chính B sau khi đã kiểm tra.

Điểm dễ gây kết luận sai là đóng session A trước khi quan sát B. Một session chỉ đọc có thể hoàn tất phần cache khi đóng bình thường theo cơ chế MyBatis. Vì vậy, “test không gọi commit” chưa tự chứng minh cache chưa được công bố nếu test đã gọi close.

Muốn kiểm tra ranh giới nào, cần giữ session mở và đặt các thao tác theo đúng thứ tự. Không dùng thời gian ngủ để đoán lúc cache đã được cập nhật.

## 6. UPDATE commit phải được kiểm tra từ session đọc mới

Luồng liên tiếp, không có reader cũ còn chờ công bố kết quả:

```mermaid
sequenceDiagram
    participant A as Session A đọc
    participant C as Cache namespace
    participant B as Session B ghi
    participant D as Session C đọc mới
    participant DB as Database
    A->>DB: SELECT 100.00
    A->>C: Commit kết quả đọc
    B->>DB: UPDATE 125.50, version + 1
    B->>C: Commit invalidation
    D->>C: Tra cứu sau khi B commit
    C-->>D: Miss
    D->>DB: SELECT 125.50
```

Trong sơ đồ, bước đọc cuối phải là session mới; không tái sử dụng local cache của session cũ.

Test:

```java
@Test
void refreshesTheNamespaceCacheAfterACommittedUpdate() {
    clearPriceCache();
    probe.reset();

    readAndCommit(7L, 10L); // Làm ấm cache: 100.00

    try (SqlSession writer = factory.openSession(false)) {
        int affected = writer.getMapper(PriceMapper.class)
            .setAmount(7L, 10L, new BigDecimal("125.50"));
        assertEquals(1, affected);
        writer.commit();
    }

    PriceRow fresh = readAndCommit(7L, 10L);
    PriceRow cachedAgain = readAndCommit(7L, 10L);

    assertEquals(0, new BigDecimal("125.50").compareTo(fresh.getAmount()));
    assertEquals(Long.valueOf(1L), fresh.getVersion());
    assertEquals(
        0,
        new BigDecimal("125.50").compareTo(cachedAgain.getAmount())
    );
    assertEquals(2, probe.priceSelectCount());
}
```

Probe chỉ đếm SELECT tương ứng, không tính UPDATE, commit hay các câu khởi tạo connection. Kịch bản chứng minh sau commit có lần đọc lại database, rồi kết quả mới có thể được cache tiếp.

Invalidation mặc định của namespace không phải invalidation theo từng hàng. Cập nhật một ID có thể làm mất các kết quả cache khác trong cùng phạm vi. Không đặt kỳ vọng tất cả key không liên quan vẫn hit nếu thiết kế hiện tại xóa cả cache namespace.

## 7. Rollback thao tác ghi không được công bố dữ liệu chưa commit

Kịch bản:

```text
A đọc và commit 100.00 vào cache.
B UPDATE thành 999.00 nhưng rollback.
C đọc bằng session mới.
```

C cần nhận giá trị đã commit là `100.00`, không phải `999.00`. Với cấu hình transactional cache trong ví dụ, invalidation đang chờ của B cũng được xử lý theo rollback; test có thể kiểm tra số SELECT để hiểu cache cũ có được giữ lại theo hợp đồng này hay không.

```java
try (SqlSession writer = factory.openSession(false)) {
    writer.getMapper(PriceMapper.class)
        .setAmount(7L, 10L, new BigDecimal("999.00"));
    writer.rollback(true);
}
```

Nên xác nhận dữ liệu thật trong database bằng một connection độc lập hoặc một đường đọc không bị cache che, bên cạnh kiểm tra giá trị do Mapper trả.

Nếu dùng BATCH, UPDATE có thể chưa được gửi JDBC tại điểm gọi mapper. Một test rollback batch cần xác định nó đang kiểm tra hủy lệnh chưa flush hay rollback lệnh đã flush; hai tình huống có giá trị nhưng khác nhau.

## 8. Rollback của session chỉ đọc cần được thiết kế rõ trong test

Không nên giả định mọi lời gọi `rollback()` không tham số sẽ luôn hủy phần cache chờ công bố của một session chỉ có SELECT trong mọi đường quản lý session.

Trong các đường thực thi MyBatis chuẩn, việc rollback bắt buộc còn liên quan tới trạng thái cần commit/rollback. Khi cần một kịch bản thuần MyBatis chắc chắn yêu cầu rollback, dùng API có cờ force phù hợp:

```java
try (SqlSession reader = factory.openSession(false)) {
    reader.getMapper(PriceMapper.class).findById(7L, 10L);
    reader.rollback(true);
}
```

Sau đó một session mới cần đọc lại database nếu không có nguồn khác đã làm ấm cache. Đây là cách kiểm tra phần pending read bị bỏ, khác với test rollback sau một UPDATE đã đánh dấu session có thay đổi.

Nếu session do Spring quản lý, không tùy tiện gọi commit/rollback thủ công trên một abstraction không cho phép điều đó. Hãy dùng các ranh giới transaction thật của tích hợp và kiểm tra kết quả tương ứng.

## 9. Cập nhật ngoài MyBatis không tự làm cache biết dữ liệu đã đổi

Kịch bản đáng kiểm tra:

```text
1. MyBatis đọc và commit 100.00 vào cache.
2. JDBC trực tiếp hoặc một ứng dụng khác đổi database thành 125.50, commit.
3. MyBatis mở session mới và đọc cùng key.
```

Với cache không có cơ chế invalidation bổ sung, bước 3 có thể vẫn trả `100.00`. Session mới không giải quyết second-level cache cũ.

Test có thể dùng kịch bản này để chỉ ra giới hạn của cấu hình hiện tại. Nếu yêu cầu nghiệp vụ là đọc được dữ liệu mới, cần một chiến lược phù hợp:

- Không cache kết quả ở vùng dữ liệu bị cập nhật bởi nhiều tác nhân mà không đồng bộ invalidation.
- Có cơ chế invalidation đáng tin cậy giữa các writer.
- Chọn độ trễ chấp nhận được và expiration phù hợp, rồi kiểm chứng hợp đồng đó.
- Dùng một thiết kế cache có version hoặc mô hình nhất quán thích hợp khi cần.

Xóa cache thủ công trong test rồi thấy giá trị mới chỉ chứng minh cache từng che dữ liệu; nó chưa chứng minh ứng dụng thật đã có invalidation đúng.

Cập nhật trực tiếp trong một test transaction chưa commit cũng chưa tạo được tình huống writer ngoài đã công bố dữ liệu. Cần kiểm soát commit của fixture hoặc writer độc lập.

## 10. Hai namespace cùng một bảng không mặc định chia sẻ invalidation

Ví dụ:

```text
PriceQueryMapper
    SELECT từ price, có cache.

PriceCommandMapper
    UPDATE price, namespace khác.
```

UPDATE của command mapper không tự được suy ra là phải xóa mọi cache có SELECT từ bảng `price`.

Một lựa chọn khi muốn cùng phạm vi cache là cấu hình ở namespace writer:

```xml
<cache-ref namespace="com.example.price.PriceQueryMapper"/>
```

và bảo đảm statement ghi có hợp đồng flush phù hợp. Một lựa chọn khác là không dùng second-level cache cho đường đọc đó hoặc quản lý invalidation qua cơ chế khác có chủ ý.

Test hồi quy cần:

1. Làm ấm cache bằng query mapper, commit.
2. Cập nhật bằng command mapper, commit.
3. Đọc bằng session mới và query mapper.
4. Kiểm tra giá trị mới và SQL miss/hit phù hợp.

Nếu thiếu bước 2 qua đúng command namespace thực tế, test trên một mapper đơn không phát hiện được lỗi tách namespace.

Chia sẻ cache cũng làm ranh giới invalidation rộng hơn; không thêm `cache-ref` cho mọi module chỉ để tránh tìm hiểu quyền sở hữu dữ liệu.

## 11. Local cache và isolation có thể giữ dữ liệu cũ theo cách khác

Để kiểm tra riêng local cache, có thể dùng `findLocalOnly` với `useCache=false`:

```text
A đọc bằng findLocalOnly và giữ session mở.
B cập nhật bằng session khác rồi commit.
A đọc lại cùng statement và tham số.
```

Với `localCacheScope=SESSION`, A có thể nhận kết quả local cũ mà không SELECT lại. Commit từ B không tự đi vào session A để xóa local cache của nó.

Sau `A.clearCache()`, A cần đi qua database khi đọc lại. Tuy nhiên, dữ liệu database trả còn phụ thuộc isolation: trong một transaction có snapshot lặp lại, query mới vẫn có thể nhìn snapshot cũ dù MyBatis đã miss cache.

Để phân biệt hai nguyên nhân, đặt rõ isolation của kịch bản, chẳng hạn READ COMMITTED khi đó là điều kiện muốn kiểm tra, và đếm SQL JDBC. Không kết luận cứ thấy giá trị cũ là cache invalidation sai.

`localCacheScope=STATEMENT` có thể giảm phạm vi giữ kết quả giữa các statement, nhưng không tự giải quyết second-level cache hoặc snapshot của database.

## 12. Kiểm thử một reader cũ công bố kết quả sau writer mới

Kịch bản liên tiếp ở phần UPDATE chưa bao phủ mọi thứ tự đồng thời. Cần xét một trường hợp quan trọng:

```text
A đọc 100.00 khi cache chưa có, nhưng chưa hoàn tất phần cache.
B cập nhật 125.50 và commit, làm invalidation theo cấu hình.
A hoàn tất sau B và công bố kết quả đã đọc trước đó.
C đọc từ một session mới.
```

Với cơ chế cache thông thường không có kiểm tra version cho kết quả đang chờ, dữ liệu cũ từ A có thể lại được đưa vào cache sau invalidation của B. Vì vậy, test đọc-sau-ghi theo thứ tự đơn giản không chứng minh cache có nhất quán mạnh trước mọi reader đồng thời.

Nên điều khiển thứ tự bằng các session và các điểm đồng bộ rõ ràng. Không dùng `Thread.sleep()` để hy vọng A hoặc B đã chạy tới một vị trí nào đó.

Kỳ vọng của test cần bắt nguồn từ yêu cầu sản phẩm:

- Nếu chấp nhận một độ trễ nhất quán, mô tả và kiểm chứng giới hạn đó.
- Nếu yêu cầu dữ liệu mới sau mọi commit theo một hợp đồng chặt, đánh giá liệu cache hiện tại có đáp ứng được không.
- Nếu cần thêm version, điều phối hoặc bỏ cache ở đường dữ liệu này, kiểm chứng lại thiết kế sau thay đổi.

Không coi MyBatis second-level cache là một cơ chế đồng bộ toàn bộ các transaction và writer trong hệ thống.

## 13. Cache key phải phân biệt ngữ cảnh ảnh hưởng kết quả

Bên cạnh cập nhật cùng một ID, cần có test cho:

- Hai tenant có cùng ID cục bộ.
- Hai bộ tham số lọc khác nhau.
- Hai trang hoặc hai kiểu sắp xếp nếu chúng thay đổi SQL/kết quả.
- Hai actor có phạm vi quyền khác nhau nếu query phụ thuộc quyền.
- Các SQL cuối khác nhau do plugin hoặc routing.

Ví dụ `tenantId` cần được thể hiện trong truy vấn và danh tính cache theo đúng đường xử lý. Tenant chỉ nằm trong `ThreadLocal` rồi được thêm quá muộn có thể không đủ.

Quyền bị thu hồi cũng là cập nhật dữ liệu có ảnh hưởng cache. Cùng actor/tenant/ID không có nghĩa quyết định quyền luôn còn hợp lệ. Kiểm tra invalidation hoặc chính sách không cache ở những đường có yêu cầu độ mới quyền tương ứng.

## 14. Spring test cần tạo các transaction thật sự độc lập

Một `@Transactional` bao ngoài test có thể khiến nhiều lời gọi qua `SqlSessionTemplate` dùng chung session/connection được gắn với transaction. Khi đó “reader A” và “reader B” trong code chưa chắc là hai phiên độc lập như test mô tả.

Có thể chọn:

- Test cơ chế MyBatis trực tiếp bằng factory với JDBC transaction và không có Spring transaction bao ngoài.
- Test tích hợp Spring bằng các ranh giới transaction riêng được cấu hình rõ, rồi xác nhận session/connection theo mục tiêu.
- Test đồng thời bằng các tác vụ và điểm đồng bộ kiểm soát được khi cần nhiều transaction sống cùng lúc.

Ngay cả khi tự mở hai `SqlSession`, hãy xem transaction factory và datasource có làm chúng chia sẻ một connection đã được Spring quản lý không. Tên biến khác nhau không phải bằng chứng về độc lập giao dịch.

Không để transaction rollback mặc định sau test che mất việc dữ liệu hoặc cache chưa từng được commit ở bước mà kịch bản tuyên bố đã commit.

## 15. Ma trận tối thiểu nên cân nhắc

| Kịch bản | Giá trị cần kiểm tra | Đường thực thi cần quan sát |
|---|---|---|
| Hai lần đọc cùng session | Dữ liệu đúng | Local hit theo cấu hình |
| Hai session đọc sau commit | Dữ liệu đúng | Second-level hit, giảm SELECT JDBC |
| Đọc chưa công bố | Session khác không dùng pending entry | SELECT thật khi cache trước đó rỗng |
| UPDATE commit | Reader mới nhận giá trị mới trong kịch bản tuần tự | Invalidation rồi miss/hit phù hợp |
| UPDATE rollback | Không lộ giá trị chưa commit | Cache/database theo hợp đồng rollback |
| Reader rollback bắt buộc | Pending read không trở thành entry chia sẻ | Reader sau phải SELECT nếu chưa có nguồn cache khác |
| Writer ngoài MyBatis | Độ mới theo chính sách đã thiết kế | Invalidation hoặc giới hạn cache được chứng minh |
| Namespace đọc/ghi tách | Không trả dữ liệu cũ ngoài hợp đồng | Cache-ref hoặc cơ chế tương ứng |
| Reader cũ hoàn tất muộn | Đúng yêu cầu nhất quán được công bố | Thứ tự công bố và invalidation |
| Tenant/quyền/trang khác | Không dùng nhầm kết quả | Cache key phân biệt đúng |

Không nhất thiết mọi module đều cần toàn bộ ma trận. Chọn theo cách dữ liệu được ghi, độ nhạy với dữ liệu cũ và cấu hình cache thực tế.

Một test cache tốt nêu rõ session, transaction, dữ liệu đã commit, phạm vi namespace và số SQL JDBC. Khi những yếu tố đó được kiểm soát, kết quả pass mới chứng minh được điều cụ thể về cache liên phiên, thay vì chỉ cho thấy hai lời gọi Mapper tình cờ trả cùng một giá trị.