# Khóa lạc quan bằng cột phiên bản trong SQL

Khóa lạc quan cho phép ứng dụng đọc dữ liệu mà không giữ khóa độc quyền trong suốt thời gian người dùng hoặc code xử lý. Khi ghi, ứng dụng yêu cầu cơ sở dữ liệu chỉ cập nhật nếu phiên bản hiện tại vẫn bằng phiên bản đã đọc.

Với MyBatis, cơ chế này thường được viết trực tiếp trong SQL: thêm điều kiện `version = expectedVersion`, đồng thời tăng version khi cập nhật thành công. Sau đó code bắt buộc kiểm tra số hàng bị tác động. Một trường `version` trong JavaBean không tự làm MyBatis tạo cơ chế bảo vệ này.

## 1. Vấn đề cần giải quyết: ghi đè từ một bản đọc cũ

Giả sử một bài viết đang ở version 7:

| Bước | Người dùng A | Người dùng B |
|---|---|---|
| 1 | Đọc bài viết version 7 | |
| 2 | | Đọc bài viết version 7 |
| 3 | Sửa tiêu đề và lưu | |
| 4 | | Gửi lại dữ liệu dựa trên version 7 |

Nếu cả hai đều dùng:

```sql
UPDATE article
SET title = #{title}, body = #{body}
WHERE id = #{id};
```

lần ghi của B có thể đè lên thay đổi của A. Giao dịch của mỗi người có thể hoàn toàn hợp lệ và đều commit, nhưng ý định “chỉ lưu nếu dữ liệu chưa thay đổi từ lần tôi đọc” chưa được bảo vệ.

Cột phiên bản biến ý định đó thành một điều kiện trong chính lệnh ghi.

## 2. Phép cập nhật có kiểm tra phiên bản

SQL cốt lõi:

```sql
UPDATE article
SET title = #{title},
    body = #{body},
    version = version + 1
WHERE id = #{id}
  AND version = #{expectedVersion};
```

Ý nghĩa:

- Nếu version vẫn là giá trị client đã đọc, cập nhật được thực hiện và version tăng.
- Nếu đã có thay đổi làm version khác đi, điều kiện không còn khớp và statement thông thường tác động 0 hàng.
- Việc kiểm tra và thay đổi nằm trong một statement, không có khoảng tách giữa “kiểm tra đúng version” và “ghi dữ liệu”.

```text
Đọc version 7
      |
      v
UPDATE ... WHERE version = 7
      |
      +-- Khớp ----> lưu dữ liệu, version thành 8
      |
      +-- Không ---> 0 hàng, code xử lý xung đột/không còn dữ liệu
```

Trong một số mức cô lập hoặc điều kiện cạnh tranh, cơ sở dữ liệu có thể báo lỗi serialization/deadlock thay vì chỉ trả 0 hàng. Ứng dụng vẫn cần quy tắc xử lý lỗi giao dịch tương ứng; không phải mọi xung đột đều có cùng hình thức.

## 3. Schema và hợp đồng của version

Ví dụ:

```sql
CREATE TABLE article (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Một version hữu ích cần được quản lý nhất quán:

- Không null và có giá trị khởi đầu rõ ràng.
- Tăng theo những thay đổi mà ứng dụng muốn phát hiện.
- Không bị reset tùy tiện bởi script hoặc tác vụ nhập dữ liệu.
- Mọi đường ghi liên quan phải tôn trọng hợp đồng.

`updated_at` phục vụ thời điểm cập nhật, nhưng không mặc định thay thế một bộ đếm phiên bản. Timestamp có thể có độ chính xác hữu hạn, bị làm tròn khi truyền hoặc được tạo từ các đồng hồ khác nhau.

Cột phiên bản cũng không phải thời gian, số lần người dùng mở màn hình hoặc mã định danh yêu cầu. Nó biểu đạt trạng thái của bản ghi theo hợp đồng cập nhật đã chọn.

## 4. Đọc và giữ version cùng dữ liệu

Bean ví dụ:

```java
package example.article;

public class ArticleSnapshot {
    private long id;
    private String title;
    private String body;
    private long version;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getBody() {
        return body;
    }

    public void setBody(String body) {
        this.body = body;
    }

    public long getVersion() {
        return version;
    }

    public void setVersion(long version) {
        this.version = version;
    }
}
```

Kết quả API có thể chứa:

```json
{
  "id": 10,
  "title": "Tieu de ban dau",
  "body": "Noi dung",
  "version": 7
}
```

Lần lưu cần gửi lại version của chính bản dữ liệu mà người dùng đã chỉnh sửa:

```json
{
  "title": "Tieu de da sua",
  "body": "Noi dung",
  "expectedVersion": 7
}
```

Không âm thầm đọc version mới nhất ngay trước lệnh ghi rồi thay vào `expectedVersion` của request. Cách đó có thể làm lệnh ghi thành công nhưng bỏ qua việc người dùng đang lưu dựa trên một bản cũ.

Ở tầng nhận request, version là trường bắt buộc cần được kiểm tra. Nếu một giá trị mặc định như 0 làm cho việc thiếu trường không phân biệt được với version thật 0, cần thiết kế DTO/validation để nhận diện trường hợp thiếu.

## 5. Mapper MyBatis đầy đủ

Interface:

```java
package example.article;

import org.apache.ibatis.annotations.Param;

public interface ArticleMapper {
    ArticleSnapshot findById(@Param("tenantId") long tenantId,
                             @Param("id") long id);

    int updateIfVersionMatches(
            @Param("tenantId") long tenantId,
            @Param("id") long id,
            @Param("expectedVersion") long expectedVersion,
            @Param("title") String title,
            @Param("body") String body);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.article.ArticleMapper">
    <resultMap id="articleSnapshot" type="example.article.ArticleSnapshot">
        <id property="id" column="id"/>
        <result property="title" column="title"/>
        <result property="body" column="body"/>
        <result property="version" column="version"/>
    </resultMap>

    <select id="findById"
            resultMap="articleSnapshot"
            useCache="false">
        SELECT id, title, body, version
        FROM article
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
    </select>

    <update id="updateIfVersionMatches">
        UPDATE article
        SET title = #{title},
            body = #{body},
            version = version + 1,
            updated_at = CURRENT_TIMESTAMP
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

Điều kiện tenant vẫn cần thiết cho phạm vi dữ liệu của ứng dụng. Giá trị tenant phải đến từ ngữ cảnh đã được kiểm tra phù hợp; version không phải cơ chế cấp quyền.

`useCache=false` ở truy vấn đọc bỏ qua cache cấp hai cho statement đó. Nó không tắt cache cục bộ, và cũng không phải thành phần bắt buộc tạo ra tính nguyên tử của lệnh `UPDATE`; điều kiện version trong SQL ghi mới là cơ chế chống ghi từ phiên bản cũ.

## 6. Kiểm tra số hàng ở service

```java
package example.article;

import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ArticleService {
    private final ArticleMapper articleMapper;

    public ArticleService(ArticleMapper articleMapper) {
        this.articleMapper = articleMapper;
    }

    @Transactional
    public long save(long tenantId, long id, long expectedVersion,
                     String title, String body) {
        if (expectedVersion < 0) {
            throw new IllegalArgumentException("Phiên bản không hợp lệ");
        }
        if (title == null || title.isBlank() || body == null) {
            throw new IllegalArgumentException("Nội dung bài viết không hợp lệ");
        }

        long nextVersion = Math.addExact(expectedVersion, 1L);

        int affectedRows = articleMapper.updateIfVersionMatches(
                tenantId, id, expectedVersion, title, body);

        if (affectedRows == 0) {
            throw new OptimisticLockingFailureException(
                    "Không thể lưu bài viết ở phiên bản được yêu cầu");
        }
        if (affectedRows != 1) {
            throw new IllegalStateException("Cập nhật không đúng một bài viết");
        }

        return nextVersion;
    }
}
```

Ví dụ dùng executor thông thường như `SIMPLE`, để số hàng có ý nghĩa ngay sau lời gọi. `Math.addExact` tránh trả về một số bị tràn khi tính phiên bản tiếp theo trong Java.

MyBatis không tự ném optimistic locking exception chỉ vì câu update trả 0. Code kiểm tra kết quả và quyết định ngữ nghĩa lỗi.

`OptimisticLockingFailureException` là runtime exception thuộc Spring DAO, nên theo quy tắc rollback mặc định có thể làm giao dịch rollback. Nếu cùng giao dịch còn có những thay đổi SQL khác, chúng cũng phải được xử lý theo ranh giới nghiệp vụ.

Service trả version tiếp theo theo hợp đồng tăng đúng một đơn vị. Nếu trigger hoặc cơ chế khác cũng thay version, cách tính này không còn đúng; phải thống nhất một nơi chịu trách nhiệm hoặc lấy kết quả thực tế bằng cơ chế phù hợp.

Nếu phương thức tham gia một giao dịch ngoài đang tồn tại, việc nó trả về chưa có nghĩa toàn bộ giao dịch ngoài đã commit. Caller cần hiểu ranh giới commit thực sự.

## 7. 0 hàng không luôn chứng minh có người khác vừa sửa

Điều kiện `WHERE` của ví dụ có ID, tenant và version. 0 hàng có thể nghĩa là:

- Version không còn khớp.
- Bản ghi đã bị xóa.
- ID không tồn tại trong phạm vi tenant được phép.

Nếu thêm điều kiện trạng thái hoặc xóa mềm, 0 hàng còn có thể do điều kiện nghiệp vụ đó không còn đúng.

Ứng dụng có thể trả một thông báo chung hoặc đọc kiểm tra thêm để phân biệt theo yêu cầu. Tuy nhiên, lần đọc bổ sung cũng là một quan sát mới trong môi trường đồng thời; nó không tái tạo hoàn hảo thời điểm statement trước đã chạy.

Không loại bỏ điều kiện tenant hoặc trả thông tin về bản ghi ngoài quyền truy cập chỉ để đưa ra một thông báo xung đột chi tiết hơn.

## 8. Ba cách viết SQL làm mất cơ chế bảo vệ

### 8.1. Tăng version nhưng không kiểm tra version cũ

```sql
UPDATE article
SET title = #{title}, version = version + 1
WHERE id = #{id};
```

Version vẫn tăng, nhưng một request cũ vẫn có thể ghi đè dữ liệu mới. Bộ đếm thay đổi không tự đồng nghĩa phát hiện stale write.

### 8.2. Kiểm tra version nhưng không tăng sau khi ghi

```sql
UPDATE article
SET title = #{title}
WHERE id = #{id}
  AND version = #{expectedVersion};
```

Nếu version cứ giữ nguyên, nhiều request cùng phiên bản có thể lần lượt ghi thành công. Một lần lưu không làm các bản đọc cũ mất hiệu lực.

### 8.3. SELECT version rồi UPDATE chỉ theo ID

```text
Đọc version, thấy khớp
       |
Giao dịch khác cập nhật
       |
Ghi theo ID, không còn điều kiện version
```

Đây là khoảng tách giữa kiểm tra và sử dụng. Phải giữ phép so sánh ngay trong statement ghi hoặc dùng cơ chế khóa phù hợp bảo vệ toàn bộ khoảng đó.

## 9. Khóa lạc quan vẫn có khóa ghi

Tên gọi “lạc quan” không có nghĩa cơ sở dữ liệu tuyệt đối không lấy khóa. Nó thường có nghĩa ứng dụng không giữ một khóa đọc độc quyền trong suốt thời gian xử lý trước khi ghi.

Lúc cập nhật, cơ sở dữ liệu vẫn phải điều phối các lệnh ghi trên cùng hàng. Một giao dịch có thể chờ giao dịch khác; sau đó điều kiện version không còn khớp hoặc có lỗi theo mức cô lập.

Với PostgreSQL ở `READ COMMITTED`, một kịch bản thường gặp là A cập nhật từ 7 lên 8 rồi commit, B cập nhật với điều kiện 7 và nhận 0 hàng. Ở mức cô lập khác, cần kiểm thử hành vi xung đột thực tế thay vì mặc định luôn nhận cùng kết quả đó.

Khóa lạc quan thường phù hợp khi đọc nhiều, thời gian chỉnh sửa có thể dài và xung đột đủ ít để xử lý bằng từ chối/thử lại có chủ đích. Nếu xung đột liên tục, cần xem lại độ hạt dữ liệu và thuật toán, không chỉ tăng số lần retry.

## 10. Mọi đường ghi phải cùng tuân thủ version

Một mapper đã dùng điều kiện version không bảo vệ được trước một đường ghi khác tùy tiện sửa dữ liệu nhưng giữ nguyên version.

Ví dụ:

```sql
UPDATE article
SET body = 'Du lieu nhap tu tac vu nen'
WHERE id = 10;
```

Nếu version vẫn là 7, một client giữ bản đọc 7 có thể tiếp tục cập nhật thành công và ghi đè thay đổi của tác vụ nền mà không phát hiện.

Cần rà soát:

- Các mapper cập nhật từng trường.
- Các tác vụ nền và script quản trị.
- Luồng nhập dữ liệu hàng loạt.
- Trigger và thủ tục trong cơ sở dữ liệu.
- Ứng dụng khác cùng ghi bảng.

Một tác vụ có quyền ghi đè có chủ đích vẫn nên cập nhật version theo hợp đồng để các bản đọc trước đó biết dữ liệu đã thay đổi. Việc bỏ kiểm tra phiên bản ở một đường ghi đặc biệt phải là quyết định nghiệp vụ rõ ràng, không phải sơ suất.

## 11. Xử lý xung đột: từ chối, tải lại hoặc hợp nhất

Với chỉnh sửa tài liệu của người dùng, một phản hồi xung đột nên cho phép họ biết dữ liệu nền đã thay đổi và quyết định cách tiếp tục. Có thể tải lại, hiển thị khác biệt hoặc hợp nhất theo quy tắc nghiệp vụ.

Không tự động đổi `expectedVersion` sang giá trị mới nhất rồi lưu lại nguyên payload cũ. Cách đó có thể biến khóa lạc quan thành một bước trì hoãn trước khi vẫn ghi đè thay đổi khác.

Một số thao tác có thể retry an toàn hơn, chẳng hạn một command được định nghĩa là “tăng một lượng” thay vì “đặt toàn bộ trạng thái theo bản cũ”. Nhưng mỗi lần thử vẫn cần đọc/kiểm tra lại điều kiện phù hợp và có giới hạn retry.

Nếu giao dịch đã lỗi hoặc rollback-only, thử lại trong một giao dịch mới hợp lệ. Giữ nguyên session/giao dịch lỗi rồi lặp câu SQL không tự khôi phục trạng thái.

Tác động bên ngoài như gửi thông báo cần được phối hợp để tránh lặp khi retry.

## 12. Version không thay idempotency

Giả sử server cập nhật thành công từ 7 lên 8 nhưng client không nhận được response vì lỗi mạng. Client gửi lại request với version 7 và nhận xung đột.

Chỉ từ kết quả này, client không mặc định biết request trước đã thành công hay dữ liệu do một thao tác khác thay đổi. Nếu nghiệp vụ cần nhận diện yêu cầu lặp và trả lại kết quả cũ, cần một cơ chế idempotency phù hợp, thường gắn với mã yêu cầu và dữ liệu kết quả được quản lý nhất quán.

Version phát hiện trạng thái không còn như bản đọc; nó không tự định danh một lần thực thi nghiệp vụ duy nhất.

## 13. Cập nhật collection hoặc nhiều bảng

Nếu bài viết có các bảng con như tag hoặc bản dịch, version của hàng gốc chỉ bảo vệ toàn bộ aggregate khi mọi thay đổi liên quan đều phối hợp với version đó.

Một thiết kế có thể là:

1. Cập nhật/kiểm tra version ở hàng gốc.
2. Thay đổi các bảng con cần thiết.
3. Commit tất cả trong cùng giao dịch.

Nếu bước sau lỗi, rollback phải hủy cả thay đổi version lẫn các dữ liệu đã ghi. Thứ tự lấy khóa và cập nhật giữa nhiều thao tác nên nhất quán để giảm deadlock.

Nếu một mapper sửa tag nhưng không đổi version gốc, client giữ snapshot cũ có thể không phát hiện thay đổi đó. Cần quyết định version đại diện cho riêng hàng article hay cả nhóm dữ liệu, rồi làm các đường ghi tuân thủ đúng quyết định đó.

## 14. Delete, rollback và trạng thái trong bộ nhớ

### 14.1. Xóa có kiểm tra phiên bản

Có thể dùng:

```sql
DELETE FROM article
WHERE tenant_id = #{tenantId}
  AND id = #{id}
  AND version = #{expectedVersion};
```

Khi xóa thành công, không cần tăng version của một hàng không còn tồn tại. Vẫn kiểm tra số hàng và xử lý 0 hàng theo hợp đồng.

Nếu hệ thống tái sử dụng cùng ID rồi khởi tạo lại version từ 0, một bản đọc cũ có thể vô tình khớp với một thực thể mới. Tránh tái sử dụng ID theo cách phá định danh, hoặc có thêm dấu nhận diện vòng đời phù hợp.

### 14.2. Rollback dữ liệu không hoàn nguyên JavaBean

Version tăng trong SQL cũng là thay đổi của giao dịch. Nếu giao dịch rollback, việc tăng đó không được commit.

Nhưng nếu code đã tự sửa `snapshot.setVersion(...)` hoặc nội dung bean trong Java, rollback JDBC không chạy ngược các setter. Đừng dùng trạng thái bean còn giữ trong bộ nhớ làm bằng chứng commit.

Ưu tiên trả kết quả theo ranh giới rõ ràng hoặc tải lại khi cần, thay vì sửa một đối tượng đầu vào dùng chung rồi kỳ vọng rollback khôi phục nó.

## 15. Cache và batch cần được đánh giá riêng

### 15.1. Cache có thể làm tăng xung đột, không được bỏ kiểm tra để né lỗi

Một bản đọc cũ từ cache có thể mang version cũ. Điều kiện ghi làm request thất bại thay vì ghi đè dữ liệu mới; đó là tác dụng bảo vệ cần giữ.

Nếu sau xung đột cần đọc lại, bảo đảm đường đọc mới có mức độ mới phù hợp. `clearCache()` chỉ xóa cache cục bộ của session được gọi; không phải lệnh xóa mọi cache cấp hai hoặc snapshot giao dịch.

Không sửa lỗi “xung đột quá nhiều do cache cũ” bằng cách bỏ điều kiện version. Cần xử lý nguồn dữ liệu cũ hoặc lựa chọn cache của truy vấn.

### 15.2. BATCH không trả số hàng thực ngay ở mọi lời gọi

Với executor `BATCH`, giá trị trả về tức thời của phương thức update không phải số hàng cập nhật cuối cùng như ở executor thông thường. Phải kiểm tra kết quả sau flush theo khả năng driver/MyBatis hỗ trợ.

JDBC có thể trả trạng thái thành công nhưng không có số lượng cụ thể cho một phần tử batch. Trạng thái đó không đủ để chứng minh từng lệnh optimistic update đã tác động đúng một hàng.

Nếu không thể xác định kết quả từng lệnh theo hợp đồng cần có, chọn cách thực thi khác hoặc cơ chế SQL phù hợp. Không coi mọi phần tử batch không ném lỗi là đã vượt qua kiểm tra version.

## 16. Kiểm thử hai bản đọc cùng phiên bản

Một phép thử xác định có thể dùng hai session/giao dịch riêng trên PostgreSQL ở `READ COMMITTED`. Chuẩn bị bài viết ID 10, tenant 1, version 7, cache cấp hai không tham gia truy vấn đọc như XML trong bài.

```java
try (SqlSession sessionA = sqlSessionFactory.openSession(
             TransactionIsolationLevel.READ_COMMITTED);
     SqlSession sessionB = sqlSessionFactory.openSession(
             TransactionIsolationLevel.READ_COMMITTED)) {

    ArticleMapper mapperA = sessionA.getMapper(ArticleMapper.class);
    ArticleMapper mapperB = sessionB.getMapper(ArticleMapper.class);

    ArticleSnapshot snapshotA = mapperA.findById(1L, 10L);
    ArticleSnapshot snapshotB = mapperB.findById(1L, 10L);

    assertEquals(7L, snapshotA.getVersion());
    assertEquals(7L, snapshotB.getVersion());

    int changedA = mapperA.updateIfVersionMatches(
            1L, 10L, snapshotA.getVersion(), "Tieu de A", "Noi dung A");
    assertEquals(1, changedA);
    sessionA.commit();

    int changedB = mapperB.updateIfVersionMatches(
            1L, 10L, snapshotB.getVersion(), "Tieu de B", "Noi dung B");
    assertEquals(0, changedB);
    sessionB.rollback();
}
```

Đoạn này dùng MyBatis thuần với transaction JDBC phù hợp; `SqlSession` và `TransactionIsolationLevel` thuộc MyBatis, assertion thuộc JUnit Jupiter. Không dùng các lệnh commit thủ công này trên session/template do Spring quản lý.

Sau đó đọc lại độc lập để xác nhận nội dung A và version 8 đã được lưu, nội dung B không ghi đè. Hai bản đọc cùng version là điều kiện quan trọng; không cần dựa vào một `sleep` ngẫu nhiên để tạo stale snapshot.

Với kiểm thử nhiều thread qua Spring service, mỗi worker cần giao dịch riêng và dữ liệu fixture đã được chuẩn bị/commit phù hợp. Đợi cả commit/rollback hoàn tất trước khi đọc trạng thái cuối.

## 17. Ma trận kiểm tra bổ sung

| Tình huống | Kỳ vọng |
|---|---|
| Lưu đúng version | Một hàng thay đổi và version tăng một |
| Lưu từ version cũ | Không ghi đè dữ liệu mới; có kết quả xung đột phù hợp |
| Bản ghi bị xóa | 0 hàng được xử lý rõ |
| Tenant không khớp | Không cập nhật dữ liệu ngoài phạm vi |
| Bước SQL sau update bị lỗi | Nội dung và version cùng rollback |
| Checked exception nghiệp vụ | Quy tắc rollback đúng thiết kế |
| Đường ghi nền | Version được quản lý nhất quán |
| Request mất response rồi gửi lại | Không nhầm version với idempotency |
| Batch | Kiểm tra được kết quả từng update theo yêu cầu |
| Mức cô lập khác | Xử lý được hình thức xung đột thực tế của hệ quản trị |

Về chỉ mục, khóa chính thường đã giúp tìm hàng theo ID rồi kiểm tra version. Không mặc định cần một chỉ mục riêng chỉ chứa `version`; nó thường không khớp cách tìm một bản ghi cụ thể và còn làm tăng chi phí ghi. Hãy xem kế hoạch theo khóa thực tế, đặc biệt nếu định danh là khóa ghép tenant/ID.

## 18. Nguyên tắc áp dụng

Giữ version từ cùng bản dữ liệu đã đọc, so sánh version và tăng nó ngay trong một statement ghi, rồi xử lý số hàng bị tác động. Các đường ghi khác phải tôn trọng cùng hợp đồng để cơ chế phát hiện thay đổi không có lỗ hổng.

Khóa lạc quan cần đi cùng ranh giới giao dịch, quy tắc xung đột và trải nghiệm tải lại/hợp nhất phù hợp. Khi các phần đó rõ ràng, MyBatis có thể thực hiện cơ chế chống ghi đè bằng SQL tường minh, dễ đọc và dễ kiểm chứng qua nhiều giao dịch.