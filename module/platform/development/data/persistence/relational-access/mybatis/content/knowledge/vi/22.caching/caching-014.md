# Kiểm chứng cache khi nhiều phiên hoặc nhiều tiến trình cùng truy cập

Một truy vấn trả về nhanh hoặc không xuất hiện SQL trong lần gọi thứ hai chưa đủ để kết luận cache cấp hai của MyBatis hoạt động đúng. Hai lời gọi có thể đang dùng cùng `SqlSession`, dữ liệu có thể đến từ local cache, hoặc test chưa thực sự commit giao dịch làm nóng cache.

Khi có nhiều phiên hoặc nhiều tiến trình, cần kiểm chứng cả hai mặt: cache có giảm số lần truy cập cơ sở dữ liệu như dự kiến không, và dữ liệu sau cập nhật có đúng với chính sách nhất quán đã chọn không. Một bộ kiểm tra đáng tin cậy phải quan sát đồng thời ranh giới session, số lần JDBC thực thi, thời điểm commit và phiên bản dữ liệu trả về.

## 1. Xác định chính xác các phạm vi cần kiểm tra

| Phạm vi | Điều có thể chia sẻ trong cấu hình chuẩn | Điều không nên mặc định |
|---|---|---|
| Hai lần gọi trong cùng `SqlSession` | Local cache; có thể có cache cấp hai phía ngoài | Không mặc định rằng lần hai là hit cache cấp hai |
| Hai `SqlSession` từ cùng factory | Có thể dùng cache cấp hai của namespace | Không dùng chung local cache |
| Hai `SqlSessionFactory` độc lập | Thường có các cache riêng theo cấu hình của từng factory | Không mặc định dùng chung cache chỉ vì cùng JVM |
| Hai tiến trình ứng dụng | Cùng cơ sở dữ liệu nếu cấu hình như vậy | Cache cấp hai mặc định không tự trở thành cache phân tán |
| Hai máy hoặc hai container | Có thể cùng truy cập cơ sở dữ liệu | Không có invalidation liên máy chỉ nhờ khai báo `<cache/>` |

Với cache chuẩn lưu trong bộ nhớ của MyBatis, phạm vi thực tế thường gắn với đối tượng cache được tạo trong cấu hình của một factory. Hai session trong cùng ứng dụng có thể chia sẻ nó, nhưng một JVM khác không nhìn thấy map trong bộ nhớ đó.

Một cache tùy chỉnh hoặc tích hợp hệ thống cache ngoài có thể thay đổi phạm vi. Khi đó, bài kiểm chứng phải dựa trên triển khai thực tế chứ không suy ra từ tên “cache cấp hai”.

## 2. Thiết kế một bộ dữ liệu dễ phát hiện dữ liệu cũ

Chỉ so sánh thời gian truy vấn dễ bị nhiễu bởi connection pool, driver, kế hoạch thực thi hoặc cache của hệ quản trị cơ sở dữ liệu. Nên dùng một bản ghi có trường phiên bản tăng rõ ràng.

Schema minh họa:

```sql
CREATE TABLE cache_probe (
    id BIGINT PRIMARY KEY,
    label VARCHAR(100) NOT NULL,
    version BIGINT NOT NULL
);

INSERT INTO cache_probe (id, label, version)
VALUES (91001, 'initial', 1);
```

Mỗi lần test nên dùng một `id` riêng hoặc một bộ fixture được cô lập. Khi cập nhật, đổi cả `label` và `version`:

```sql
UPDATE cache_probe
SET label = 'updated', version = version + 1
WHERE id = 91001;
```

Trường `version` giúp phân biệt:

- Kết quả đã được cache ở phiên bản 1.
- Dữ liệu đã commit ở phiên bản 2.
- Một lần đọc mới có thực sự quan sát phiên bản 2 hay không.

Không dùng timestamp có độ phân giải thấp làm bằng chứng duy nhất, vì hai thao tác có thể nhận cùng giá trị thời gian.

## 3. Tạo hai đường đọc để đối chiếu

Mapper kiểm tra nên có một statement được phép dùng cache cấp hai và một statement bỏ qua cache cấp hai:

```java
public interface CacheProbeMapper {
    ProbeRow findCached(long id);
    ProbeRow findDb(long id);

    int update(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("label") String label);
}
```

`ProbeRow` là DTO ánh xạ được các trường `id`, `label`, `version` và triển khai `Serializable` khi dùng cache read/write mặc định.

```xml
<mapper namespace="com.example.persistence.CacheProbeMapper">
    <cache readOnly="false"/>

    <select id="findCached"
            resultType="com.example.model.ProbeRow"
            useCache="true"
            flushCache="false">
        SELECT id, label, version
        FROM cache_probe
        WHERE id = #{id}
    </select>

    <select id="findDb"
            resultType="com.example.model.ProbeRow"
            useCache="false"
            flushCache="false">
        SELECT id, label, version
        FROM cache_probe
        WHERE id = #{id}
    </select>

    <update id="update" flushCache="true">
        UPDATE cache_probe
        SET label = #{label}, version = version + 1
        WHERE id = #{id}
    </update>
</mapper>
```

`findDb` chưa bảo đảm mọi lần gọi đều xuống cơ sở dữ liệu, vì `useCache=false` không tắt local cache. Để dùng nó làm đường đối chiếu, hãy gọi đúng một lần trong **session mới**, hoặc xóa local cache trước khi gọi.

Hai statement có ID khác nhau nên có khóa cache khác nhau. Điều này cần được tính đến khi diễn giải kết quả: gọi `findCached` rồi `findDb` không phải lặp lại chính cùng một khóa local cache.

## 4. Đo việc thực thi JDBC, không chỉ đếm lời gọi mapper

Nên có ít nhất ba nguồn quan sát:

| Nguồn | Chứng minh được điều gì? |
|---|---|
| Bộ đếm thực thi SQL tại JDBC hoặc datasource proxy | Có bao nhiêu lần SELECT/UPDATE thực sự được gửi thực thi |
| Giá trị `version` trả về | Đang quan sát phiên bản dữ liệu nào |
| Dấu vết session, transaction, tiến trình | Các thao tác có thật sự tách phiên và đúng thứ tự không |

Đếm lời gọi phương thức mapper không chứng minh SQL đã thực thi: mapper vẫn được gọi khi MyBatis lấy kết quả từ cache.

Tương tự, chỉ đếm `prepareStatement()` có thể không phản ánh đúng số lần thực thi vì statement có thể được tái sử dụng. Bộ đếm nên quan sát các lời gọi JDBC thực thi phù hợp, như `executeQuery()` hoặc `execute()`, và phân biệt SELECT của bài test với các câu lệnh khởi tạo, kiểm tra connection hay truy vấn nền khác.

Có thể dùng log SQL kết hợp một lớp quan sát datasource trong kiểm thử tích hợp. Nếu dùng thống kê hit của cache, cần hiểu thống kê đó đang đo tầng cache nào và thời điểm nào; một tỷ lệ hit cao không tự chứng minh dữ liệu còn mới.

Để kết quả dễ đọc, mỗi sự kiện nên gắn các thông tin:

```text
runId, processId, factoryId, sessionLabel, stage,
statementId, rowId, observedVersion, jdbcSelectCount
```

Nhãn session do test đặt cần tương ứng với các lần `openSession()` thực sự, không chỉ là tên biến hoặc tên phương thức service.

## 5. Kiểm tra local cache trước khi kiểm tra cache cấp hai

Dùng statement `findDb` có `useCache=false`, cùng một session và cùng tham số:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    CacheProbeMapper mapper = session.getMapper(CacheProbeMapper.class);

    ProbeRow first = mapper.findDb(91001L);
    ProbeRow second = mapper.findDb(91001L);

    session.commit();
}
```

Với `localCacheScope=SESSION`, không có thao tác xóa cache xen giữa và không có plugin thay đổi hành vi, hai lời gọi có thể chỉ tạo một lần SELECT JDBC.

Tiếp tục kiểm tra:

```java
try (org.apache.ibatis.session.SqlSession session =
         factory.openSession(false)) {
    CacheProbeMapper mapper = session.getMapper(CacheProbeMapper.class);

    ProbeRow first = mapper.findDb(91001L);
    session.clearCache();
    ProbeRow second = mapper.findDb(91001L);

    session.commit();
}
```

Lần đọc sau `clearCache()` không được dùng mục local cache cũ, nên với đường đọc này nó phải thực thi lại SQL. Giá trị dữ liệu có thể vẫn giống nhau vì cơ sở dữ liệu chưa đổi hoặc vì isolation, nhưng số lần JDBC thực thi cho biết cache local đã được bỏ qua.

Nếu bước nền tảng này chưa rõ, việc kiểm tra nhiều session rất dễ gán nhầm một hit local thành hit cấp hai.

## 6. Chứng minh cache cấp hai qua hai session riêng biệt

Một test tối thiểu cần đóng session A trước khi đọc bằng session B, đồng thời hoàn tất A theo cách công bố kết quả cache rõ ràng.

```java
try (org.apache.ibatis.session.SqlSession sessionA =
         factory.openSession(false)) {
    ProbeRow row = sessionA.getMapper(CacheProbeMapper.class)
                           .findCached(91001L);
    sessionA.commit();
}

try (org.apache.ibatis.session.SqlSession sessionB =
         factory.openSession(false)) {
    ProbeRow row = sessionB.getMapper(CacheProbeMapper.class)
                           .findCached(91001L);
    sessionB.commit();
}
```

Kỳ vọng khi cache ban đầu chưa có khóa cần đọc:

| Bước | Số SELECT JDBC tăng thêm | Phiên bản kỳ vọng |
|---|---:|---:|
| A đọc, commit và đóng | 1 | 1 |
| B đọc cùng statement và tham số | 0 | 1 |

Nếu B không thực thi SELECT và không dùng lại session A, đây là bằng chứng mạnh hơn cho một hit cache cấp hai.

Nếu B vẫn thực thi SQL, kiểm tra lần lượt:

- Namespace có cache hay chỉ có `useCache=true`?
- Cơ chế cache có bị tắt ở cấu hình toàn cục không?
- Hai session có dùng cùng factory và cấu hình cache không?
- Statement, SQL thực tế, tham số và phân trang có giống nhau không?
- A đã thực sự hoàn tất transaction/session phù hợp chưa?
- Có statement `flushCache=true`, hết hạn hoặc eviction xen giữa không?
- DTO có bị lỗi serialization khi công bố cache không?

Không mở rộng test sang nhiều tiến trình trước khi xác nhận trường hợp hai session này.

## 7. Kiểm chứng invalidation sau UPDATE trong cùng factory

Sau khi đã làm nóng cache ở phiên bản 1:

```java
try (org.apache.ibatis.session.SqlSession writer =
         factory.openSession(false)) {
    int changed = writer.getMapper(CacheProbeMapper.class)
                        .update(91001L, "updated-by-writer");
    if (changed != 1) {
        throw new IllegalStateException("Fixture không còn đúng");
    }
    writer.commit();
}

try (org.apache.ibatis.session.SqlSession reader =
         factory.openSession(false)) {
    ProbeRow row = reader.getMapper(CacheProbeMapper.class)
                         .findCached(91001L);
    // Kiểm tra row.getVersion() == 2L.
    reader.commit();
}
```

Kỳ vọng của cấu hình ví dụ:

1. DML đi qua mapper cùng cache namespace và yêu cầu flush cache.
2. Writer commit dữ liệu và áp dụng invalidation theo cơ chế giao dịch.
3. Reader mới không nhận mục cache cũ ở phiên bản 1.
4. Reader thực thi SELECT để lấy phiên bản 2 nếu không có tác nhân khác đã làm nóng lại cache bằng dữ liệu phù hợp.

Cần giữ môi trường kiểm tra cô lập để khẳng định chính xác số SELECT. Nếu một worker khác đã đọc và đưa phiên bản 2 vào cache trước reader, reader có thể đúng dữ liệu mà không tự gửi SQL.

Một test bổ sung nên thực hiện update rồi rollback, sau đó kiểm tra dữ liệu từ session mới. Điều đó giúp tránh suy luận rằng mọi lời gọi mapper ghi đều đã commit hoặc đã công bố invalidation toàn cục ngay khi phương thức trả về.

## 8. Session đang sống có thể giữ local cache dù session khác đã ghi

Đây là một trường hợp khác với reader mới ở phần trước.

```text
A: mở session, findDb(id) -> version 1
B: mở session khác, UPDATE -> COMMIT version 2
A: findDb(id) lần nữa -> có thể vẫn version 1 từ local cache
```

Ở đây dùng `findDb` để bỏ qua cache cấp hai. Session A không tự nhận yêu cầu xóa local cache từ B.

Để kiểm chứng, giữ A mở, cho B cập nhật và commit, rồi quan sát:

| Hành động của A | SQL mới có thể được gửi không? | Có chắc thấy version 2 không? |
|---|---|---|
| Gọi lặp cùng truy vấn khi local cache còn | Có thể không | Không |
| Gọi `clearCache()` rồi truy vấn | Có, với đường đọc bỏ cache cấp hai | Còn phụ thuộc isolation |
| Đóng A, mở transaction/session mới rồi đọc bỏ cache cấp hai | Có | Theo khả năng quan sát của giao dịch mới và đường kết nối đang dùng |

Nếu muốn assertion “sau clear phải thấy version 2”, bài test cần chọn isolation có hành vi đọc phù hợp, chẳng hạn kiểm soát `READ_COMMITTED` theo cơ sở dữ liệu thử nghiệm, và bảo đảm B đã commit trước khi A đọc lại.

Không áp đặt cùng kỳ vọng cho một giao dịch đang dùng snapshot ổn định. Khi đó, dù SELECT đã thực thi lại, cơ sở dữ liệu vẫn có thể trả phiên bản cũ theo isolation. Đây không phải bằng chứng local cache không bị xóa.

## 9. Cùng JVM nhưng khác factory cũng cần kiểm tra riêng

Một ứng dụng có thể vô tình tạo hai `SqlSessionFactory`, ví dụ do cấu hình nhiều datasource hoặc khởi tạo hạ tầng ở hai context.

Thử nghiệm:

```text
Factory F1: session A đọc và làm nóng cache version 1
Factory F2: session B cập nhật và commit version 2
Factory F1: session C mới đọc cùng khóa
```

Nếu F1 và F2 tạo các cache chuẩn độc lập, invalidation trong F2 không làm map cache của F1 bị xóa. Session C có thể nhận version 1 từ cache của F1.

Kết quả này cho thấy “cùng tiến trình” chưa đủ; phải biết chúng có dùng chung đúng đối tượng cache hay không. Không giải quyết bằng cách chỉ so sánh URL JDBC, vì URL nói về nơi lưu dữ liệu chứ không chứng minh cache trong bộ nhớ được chia sẻ.

Nếu hệ thống chủ đích dùng nhiều factory, phải kiểm chứng tính nhất quán theo cấu trúc đó trước khi bật cache cho dữ liệu có thể cập nhật chéo.

## 10. Kịch bản hai tiến trình với cache mặc định

Giả sử P và Q là hai JVM, dùng cùng database/schema và cùng mapper XML có `<cache/>`, nhưng không có cache ngoài hay cơ chế invalidation liên tiến trình.

```mermaid
sequenceDiagram
    participant P as Tiến trình P
    participant PC as Cache trong P
    participant DB as Database
    participant Q as Tiến trình Q
    P->>DB: SELECT version 1
    P->>PC: công bố cache version 1
    Q->>DB: UPDATE và COMMIT version 2
    Note over PC: Q không trực tiếp xóa map cache của P
    P->>PC: session mới đọc cùng khóa
    PC-->>P: version 1 có thể vẫn còn
    P->>DB: session mới đọc bằng đường bỏ cache
    DB-->>P: version 2
```

Kịch bản cần thực hiện có kiểm soát:

1. Chuẩn bị dữ liệu version 1 và khởi động P/Q với cache ban đầu xác định.
2. P đọc `findCached`, commit và xác nhận đã làm nóng cache.
3. Q cập nhật cùng bản ghi, commit và thông báo đã hoàn tất.
4. P mở **session mới**, gọi `findCached` và ghi lại giá trị cùng số SELECT JDBC.
5. P mở một session mới khác, gọi `findDb` một lần để đối chiếu trực tiếp.

Với cache chuẩn còn giữ mục cũ, một kết quả minh họa:

| Tiến trình | Giai đoạn | Version quan sát | SELECT JDBC tăng thêm |
|---|---|---:|---:|
| P | Làm nóng cache | 1 | 1 |
| Q | Commit cập nhật | 2 trong DB | 0 SELECT cho bản thân UPDATE |
| P | Đọc cached bằng session mới | 1 | 0 |
| P | Đọc đối chiếu bỏ cache bằng session mới | 2 | 1 |

Trường hợp này chứng minh cache của P chưa được đồng bộ, không phải local cache của session cũ, vì bước đọc lại đã dùng session mới.

Khởi động lại P có thể làm cache trong bộ nhớ trống và khiến lần đọc sau nhận version 2. Đây chỉ là một phép đối chiếu chẩn đoán, không phải chính sách invalidation phù hợp cho vận hành.

## 11. Điều phối thứ tự bằng tín hiệu, tránh dựa vào ngủ chờ

Một test cạnh tranh cần tạo quan hệ thứ tự rõ ràng:

```text
P đã commit lần đọc làm nóng
    -> Q được phép cập nhật
Q đã commit cập nhật
    -> P được phép đọc lại
```

Trong một JVM, có thể dùng `CountDownLatch`, barrier hoặc future để điều phối. Mỗi tác vụ phải tự mở session của nó:

```java
var warmed = new java.util.concurrent.CountDownLatch(1);
var updated = new java.util.concurrent.CountDownLatch(1);

// Reader task:
// 1. Mở session riêng, đọc, commit, đóng.
// 2. warmed.countDown().
// 3. Chờ updated với timeout hữu hạn.
// 4. Mở session mới, đọc lại và ghi nhận kết quả.

// Writer task:
// 1. Chờ warmed với timeout hữu hạn.
// 2. Mở session riêng, update, commit, đóng.
// 3. updated.countDown().
```

Mã trên là phác thảo điều phối, không phải bộ test đầy đủ. Test thực tế cần chuyển lỗi từ các task về luồng test, đặt timeout và giải phóng tài nguyên khi một task thất bại để tránh chờ vô hạn.

Giữa hai tiến trình, có thể dùng bộ điều phối test qua đầu vào/đầu ra của tiến trình hoặc một kênh tín hiệu riêng. Điều kiện là tín hiệu “updated” chỉ được phát sau khi lời gọi commit đã hoàn tất thành công.

Không dùng một khoảng `sleep` cố định để giả định giao dịch khác đã xong. Nó vừa có thể làm test chậm, vừa khiến kết quả không ổn định khi máy bận.

Không chia sẻ một `SqlSession` thủ công cho nhiều luồng. `SqlSessionTemplate` có thể dùng chung như một bean, nhưng nó quản lý session theo ngữ cảnh Spring; điều đó không làm các luồng tự dùng chung một session hoặc một transaction.

## 12. Kiểm tra cache dùng chung bên ngoài bằng cùng các tiêu chí

Nếu ứng dụng dùng cache tùy chỉnh hoặc cache phân tán, hãy lặp lại kịch bản P/Q thay vì giả định dùng chung backend là đã đủ nhất quán.

Cần kiểm chứng:

- P và Q có thực sự dùng cùng vùng key/cache namespace không?
- UPDATE của Q có phát sinh invalidation cho đúng vùng dữ liệu P đang đọc không?
- Invalidation được áp dụng trước hay sau commit, và hành vi khi rollback là gì?
- Có cache cục bộ phía trước cache chung làm P tiếp tục giữ dữ liệu cũ không?
- Khi tiến trình bị dừng giữa commit dữ liệu và đồng bộ cache, hệ thống phục hồi thế nào?
- Khi hai giao dịch đọc/ghi chồng nhau, dữ liệu cũ có thể được nạp lại vào cache sau invalidation không?
- Các instance dùng phiên bản DTO hoặc định dạng serialization khác nhau có đọc được giá trị không?

TTL có thể giới hạn thời gian tồn tại của mục cũ theo cấu hình, nhưng không tự tạo bảo đảm đọc ngay giá trị mới sau commit. Nếu hệ thống chấp nhận một khoảng trễ dữ liệu, hãy biểu đạt khoảng trễ đó thành tiêu chí kiểm tra có thể đo.

Một backend dùng chung cũng không tự làm MyBatis hiểu quan hệ giữa các bảng. Mapper ghi và mapper đọc vẫn cần gắn với đúng chính sách invalidation; `cache-ref` chỉ có ý nghĩa trong cấu trúc cache được cấu hình, không phải công cụ phân tích mọi phụ thuộc SQL.

## 13. Kiểm tra các nguồn gây dữ liệu cũ ngoài cache MyBatis

Khi kết quả không đúng dự kiến, cần tách từng nguyên nhân:

| Quan sát | Hướng kiểm tra |
|---|---|
| Không có SQL JDBC ở lần đọc sau | Local cache, cache cấp hai hoặc cache ứng dụng bên ngoài |
| Có SQL nhưng vẫn thấy giá trị cũ trong transaction đang sống | Isolation, snapshot, thời điểm commit của writer |
| Session mới bỏ cache vẫn thấy cũ | Writer chưa commit, nhầm database/schema, read replica bị trễ, routing datasource |
| Chỉ một instance thấy cũ | Cache riêng instance hoặc cấu hình khác nhau giữa các tiến trình |
| Update đúng DB nhưng namespace đọc không bị invalidation | Cache của mapper khác, DML `flushCache=false`, ghi ngoài MyBatis |
| Sửa DTO ở một request làm request khác đổi dù DB không đổi | Tham chiếu dùng chung trong cache `readOnly=true` hoặc cache khác |
| Test lúc pass lúc fail | Thiếu thứ tự commit rõ ràng, fixture dùng chung, task nền hoặc timeout không hợp lý |

Nên đối chiếu database/schema, tài nguyên datasource và vai trò đọc/ghi thực tế của từng tiến trình. Hai cấu hình có tên giống nhau không chứng minh chúng truy cập cùng dữ liệu.

## 14. Đặc thù khi kiểm tra trong Spring

Trong giao dịch Spring, nhiều lần gọi mapper cùng factory có thể tái sử dụng một session gắn với giao dịch. Vì vậy:

```java
@org.springframework.transaction.annotation.Transactional
public void verify() {
    readerA.read(id);
    readerB.read(id);
}
```

Hai service khác nhau không tự bảo đảm có hai session khác nhau. Nếu các phương thức bên trong đều dùng `REQUIRED`, chúng có thể cùng tham gia giao dịch ngoài.

Khi kiểm tra nhiều transaction:

- Gọi các bean giao dịch qua proxy phù hợp.
- Tránh self-invocation làm mất ranh giới transaction dự kiến.
- Để lời gọi thứ nhất hoàn tất thật trước khi gọi lần đọc ở transaction mới.
- Nếu dùng `REQUIRES_NEW`, hiểu rằng nó tạo transaction độc lập và có nhu cầu connection riêng khi transaction ngoài bị đình chỉ.
- Không dựa vào `@Async` để truyền transaction từ luồng gọi.

Một test gắn `@Transactional` thường có giao dịch bao ngoài và tự rollback. Điều này có thể làm lần đọc “làm nóng cache” chưa commit như tưởng tượng hoặc khiến các service chia sẻ session. Để kiểm chứng cache cấp hai, có thể dùng test không có transaction bao ngoài và gọi các service có ranh giới giao dịch rõ ràng, hoặc dùng hạ tầng test để chủ động kết thúc transaction.

Không tự gọi `commit()`, `rollback()` hay `close()` trên `SqlSessionTemplate`. Đó là trách nhiệm của cơ chế tích hợp Spring.

## 15. Một ma trận kiểm chứng nên lưu cùng cấu hình

| Ca kiểm tra | Phạm vi | Kỳ vọng cần xác định trước |
|---|---|---|
| Hai SELECT giống nhau trong một session | Local cache | Có hay không tái sử dụng theo `localCacheScope` |
| Session A làm nóng, B đọc | Cache cấp hai cùng factory | B có hit cache và nhận đúng version không? |
| Writer commit, reader mới đọc | Invalidation cùng factory | Không nhận mục cũ nếu cấu hình yêu cầu nhất quán sau ghi |
| Writer rollback, reader mới đọc | Transaction/cache | Dữ liệu chưa commit không bị công bố như dữ liệu bền vững |
| Session A giữ lâu, B ghi | Local cache và isolation | Phân biệt tái sử dụng kết quả với snapshot DB |
| Hai factory trong một JVM | Phạm vi cache | Có độc lập hay được tích hợp dùng chung theo thiết kế? |
| Hai JVM/container | Phạm vi tiến trình | Mức trễ và chính sách invalidation có đáp ứng yêu cầu? |
| Ghi bằng JDBC hoặc dịch vụ khác | Đường ghi ngoài MyBatis | Cơ chế nào làm cache đọc được cập nhật hoặc hết hạn? |
| Reader cũ hoàn tất sau writer | Cạnh tranh | Có nguy cơ công bố lại dữ liệu cũ theo cơ chế thực tế không? |

Với mỗi ca, ghi lại cấu hình cache, factory, datasource, isolation, thứ tự thao tác, số SQL và version quan sát. Một kết quả “PASS” chỉ có ý nghĩa đối với điều kiện đã kiểm tra, không thay thế bảo đảm cho mọi thứ tự cạnh tranh.

Kiểm chứng cache nhiều phiên và nhiều tiến trình bắt đầu từ việc chứng minh chúng thực sự là các phiên hoặc tiến trình độc lập. Sau đó, dùng dấu vết JDBC và phiên bản dữ liệu để xác định kết quả đến từ đâu, rồi đối chiếu với chính sách nhất quán mà ứng dụng cần cung cấp.