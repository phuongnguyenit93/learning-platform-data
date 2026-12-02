# Xóa bản ghi có điều kiện và bảo vệ phạm vi tác động

## 1. Xóa dữ liệu là một hợp đồng có phạm vi

Trong module MYBATIS, lập trình viên chủ động viết SQL và MyBatis hỗ trợ ràng buộc tham số, thực thi cùng ánh xạ kết quả. Với lệnh xóa, trách nhiệm của câu SQL không dừng ở việc tìm đúng ID: ứng dụng còn có thể cần giới hạn workspace, chủ sở hữu, trạng thái được phép xóa và phiên bản mà người dùng đã nhìn thấy.

Ví dụ:

```sql
DELETE FROM workspace_document
WHERE workspace_id = ?
  AND owner_id = ?
  AND id = ?
  AND status = 'DRAFT'
  AND version = ?
```

Mỗi điều kiện thể hiện một phần hợp đồng. Bỏ `workspace_id` có thể làm lệnh vượt phạm vi dữ liệu; bỏ `status` có thể xóa tài liệu đã được xuất bản; bỏ `version` có thể xóa một phiên bản đã thay đổi sau khi bên gọi đọc dữ liệu.

Bài học thuộc chương **Câu lệnh CRUD**, tập trung vào lệnh `<delete>` của MyBatis, thiết kế điều kiện, số dòng tác động, giao dịch và các trường hợp SQL động có thể làm rộng phạm vi ngoài dự kiến.

Sau bài học, bạn có thể:

- Viết Mapper xóa với các điều kiện bắt buộc rõ ràng.
- Phân biệt ID, phạm vi truy cập, điều kiện trạng thái và phiên bản.
- Xử lý danh sách null/rỗng mà không bỏ mất điều kiện chọn bản ghi.
- Diễn giải số dòng tác động trước khi quyết định commit.
- Nhận biết giới hạn của truy vấn xem trước, cache, batch và cascade.

## 2. Xác định phạm vi trước khi viết SQL

Trước khi thiết kế phương thức Mapper, cần trả lời:

1. Xóa một bản ghi, một tập ID hay một tập dữ liệu theo tiêu chí?
2. Bản ghi thuộc workspace/tenant nào và người gọi có được thao tác không?
3. Trạng thái nào được phép xóa?
4. Có yêu cầu phát hiện dữ liệu đã thay đổi không?
5. Không có dòng phù hợp thì trả kết quả nào?
6. Nếu xóa một tập ID, chấp nhận kết quả một phần hay phải đủ toàn bộ?
7. Có dữ liệu liên quan, cascade, trigger hoặc audit cần xét không?

Những câu trả lời này quyết định chữ ký Mapper và mệnh đề WHERE, không nên để đến sau khi SQL đã được dùng rộng rãi mới bổ sung.

### Bốn nhóm điều kiện thường gặp

| Nhóm | Ví dụ | Mục đích |
| --- | --- | --- |
| Định danh | `id = #{documentId}` | Chọn bản ghi hoặc tập bản ghi |
| Phạm vi dữ liệu | `workspace_id = #{workspaceId}` | Giữ thao tác trong không gian dữ liệu đã xác định |
| Chủ sở hữu/quyền theo dữ liệu | `owner_id = #{ownerId}` | Áp dụng điều kiện sở hữu khi hợp đồng yêu cầu |
| Trạng thái và đồng thời | `status = 'DRAFT' AND version = #{expectedVersion}` | Chỉ xóa dữ liệu còn đáp ứng tiền điều kiện |

Không phải ứng dụng nào cũng cần cùng tập điều kiện. Ví dụ một thao tác quản trị có phạm vi khác thao tác của chủ sở hữu, nên có thể cần phương thức riêng với hợp đồng rõ ràng.

Workspace ID và user ID dùng để kiểm soát truy cập cần xuất phát từ ngữ cảnh ứng dụng đã xác minh. Chỉ thêm chúng vào Mapper không đủ nếu service tin tùy ý giá trị client gửi lên mà không kiểm tra quyền.

## 3. Cấu trúc cơ bản của delete trong MyBatis

Mapper interface:

```java
int deleteOwnedDraft(
        @Param("workspaceId") long workspaceId,
        @Param("ownerId") long ownerId,
        @Param("documentId") long documentId,
        @Param("expectedVersion") long expectedVersion);
```

Mapper XML:

```xml
<delete id="deleteOwnedDraft">
  DELETE FROM workspace_document
  WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND owner_id = #{ownerId,jdbcType=BIGINT}
    AND id = #{documentId,jdbcType=BIGINT}
    AND status = 'DRAFT'
    AND version = #{expectedVersion,jdbcType=BIGINT}
</delete>
```

`@Param` thuộc `org.apache.ibatis.annotations.Param`, tạo tên ổn định cho XML. `#{...}` ràng buộc giá trị qua cơ chế JDBC, không ghép thẳng dữ liệu vào chuỗi SQL.

Không truyền `tableName`, `whereClause` hoặc danh sách ID đã nối chuỗi từ request để chèn bằng `${...}`. Những giá trị điều kiện thông thường cần được binding; cấu trúc SQL phải do ứng dụng kiểm soát.

### Số dòng trả về

Trong chế độ thực thi cập nhật thông thường, phương thức `int` phản ánh số dòng tác động của lệnh theo JDBC:

- `1`: có một dòng đáp ứng điều kiện và đã bị tác động trong giao dịch hiện tại.
- `0`: không có dòng đáp ứng toàn bộ điều kiện.
- Lớn hơn `1`: không phù hợp kỳ vọng xóa một dòng; cần xem lại SQL, ràng buộc và dữ liệu.

`0` không tự cho biết nguyên nhân cụ thể. ID có thể không tồn tại, khác workspace, khác chủ sở hữu, không còn là DRAFT hoặc phiên bản đã thay đổi. Hợp đồng API cần quyết định mức thông tin sẽ công bố.

Giá trị `1` chưa có nghĩa toàn bộ giao dịch đã commit. Ranh giới commit/rollback vẫn thuộc session hoặc cơ chế giao dịch của framework.

## 4. Vì sao where động có thể làm rộng phạm vi?

### 4.1. Ví dụ cần tránh

```xml
<!-- Sai thiết kế cho thao tác xóa một tài liệu bắt buộc có ID. -->
<delete id="deleteDocument">
  DELETE FROM workspace_document
  <where>
    <if test="documentId != null">
      id = #{documentId,jdbcType=BIGINT}
    </if>
  </where>
</delete>
```

Nếu `documentId` là null, `<where>` không tạo mệnh đề WHERE vì không có nội dung bên trong. SQL có thể trở thành:

```sql
DELETE FROM workspace_document
```

`<where>` giúp xử lý cú pháp WHERE và các từ nối; nó không tự bảo đảm còn điều kiện giới hạn dữ liệu.

### 4.2. Điều kiện bắt buộc nên được viết cố định

Với thao tác xóa một bản ghi cụ thể, đưa workspace, chủ sở hữu và ID vào SQL như phần bắt buộc. Service từ chối đầu vào thiếu hoặc không hợp lệ trước khi gọi Mapper.

Không bọc tất cả điều kiện bảo vệ trong các `<if>` tùy chọn. Đổi một ID bắt buộc thành null không được mang nghĩa xóa mọi tài liệu còn lại trong workspace.

Nếu hợp đồng đầu vào thật sự cho phép thiếu tiêu chí nhưng cần trả không có tác động, có thể tạo nhánh SQL không khớp dòng nào, chẳng hạn `AND 1 = 0`. Tuy nhiên, đó là thiết kế chủ động cho một trường hợp cụ thể, không thay thế validation và quyền truy cập.

### 4.3. Parentheses cũng thuộc bảo vệ phạm vi

Hai biểu thức dưới có nghĩa khác nhau:

```sql
WHERE workspace_id = ?
  AND (id = ? OR id = ?)
```

```sql
WHERE workspace_id = ?
  AND id = ? OR id = ?
```

Ở biểu thức thứ hai, độ ưu tiên AND/OR có thể làm nhánh ID sau không còn bị ràng buộc bởi workspace như ý định. Khi ghép các nhánh OR động, phải giữ nhóm điều kiện rõ ràng hoặc dùng `IN` phù hợp.

## 5. Ví dụ tự chứa về schema và Mapper

Ví dụ dùng PostgreSQL và một khóa chính ghép để thể hiện ID tài liệu chỉ cần duy nhất trong một workspace. Các mã nguồn và SQL là nội dung cho ứng dụng thực hành riêng; để chạy cần MyBatis, JDBC driver cùng DataSource/factory phù hợp.

### 5.1. Bảng dữ liệu

```sql
CREATE TABLE workspace_document (
    workspace_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    owner_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    last_modified_at TIMESTAMP NOT NULL,
    PRIMARY KEY (workspace_id, id),
    CHECK (status IN ('DRAFT', 'PUBLISHED'))
);

INSERT INTO workspace_document
    (workspace_id, id, owner_id, title, status, version, last_modified_at)
VALUES
    (10, 101, 7, 'Bản nháp A', 'DRAFT', 2, TIMESTAMP '2026-01-10 09:00:00'),
    (10, 102, 7, 'Tài liệu B', 'PUBLISHED', 1, TIMESTAMP '2026-01-11 09:00:00'),
    (10, 103, 8, 'Bản nháp C', 'DRAFT', 0, TIMESTAMP '2026-01-12 09:00:00'),
    (20, 101, 7, 'Bản nháp D', 'DRAFT', 2, TIMESTAMP '2026-01-10 09:00:00');
```

ID `101` xuất hiện ở hai workspace. Chỉ dùng `WHERE id = 101` không thể hiện đủ định danh trong schema này và có thể tác động nhiều dòng.

Khóa chính ghép vừa bảo đảm tính duy nhất theo workspace vừa hỗ trợ mô hình định danh. Nếu ứng dụng dùng ID duy nhất toàn cục, điều kiện workspace vẫn có thể cần để ràng buộc phạm vi truy cập.

### 5.2. Mapper interface

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface DocumentDeleteMapper {
    int deleteOwnedDraft(
            @Param("workspaceId") long workspaceId,
            @Param("ownerId") long ownerId,
            @Param("documentId") long documentId,
            @Param("expectedVersion") long expectedVersion);

    int deleteOwnedDraftsByIds(
            @Param("workspaceId") long workspaceId,
            @Param("ownerId") long ownerId,
            @Param("documentIds") List<Long> documentIds);
}
```

Phương thức thứ nhất kiểm tra phiên bản của một tài liệu. Phương thức thứ hai có hợp đồng khác: xóa các ID được yêu cầu nếu chúng hiện là bản nháp của chủ sở hữu trong workspace, không kiểm tra từng expected version.

Không gọi hai phương thức là tương đương chỉ vì đều dùng DELETE. Nếu nghiệp vụ yêu cầu phiên bản cho từng phần tử, cần một hợp đồng đầu vào và điều kiện SQL đáp ứng yêu cầu đó.

### 5.3. Mapper XML đầy đủ

Đặt tài nguyên tại `mapper/DocumentDeleteMapper.xml` trên classpath:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.DocumentDeleteMapper">
  <delete id="deleteOwnedDraft">
    DELETE FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND owner_id = #{ownerId,jdbcType=BIGINT}
      AND id = #{documentId,jdbcType=BIGINT}
      AND status = 'DRAFT'
      AND version = #{expectedVersion,jdbcType=BIGINT}
  </delete>

  <delete id="deleteOwnedDraftsByIds">
    DELETE FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND owner_id = #{ownerId,jdbcType=BIGINT}
      AND status = 'DRAFT'
    <choose>
      <when test="documentIds != null and documentIds.size() > 0">
        AND id IN
        <foreach collection="documentIds" item="documentId"
                 open="(" separator="," close=")">
          #{documentId,jdbcType=BIGINT}
        </foreach>
      </when>
      <otherwise>
        AND 1 = 0
      </otherwise>
    </choose>
  </delete>
</mapper>
```

Không dùng `parameterType="long,long,long,long"` để mô tả nhiều đối số. `@Param` tạo cấu trúc tên cho parameter object; XML tham chiếu từng tên trong placeholder.

Các điều kiện workspace, chủ sở hữu và trạng thái luôn có mặt. Với danh sách null/rỗng, SQL có thêm `AND 1 = 0`, nên không chuyển thành xóa toàn bộ bản nháp trong workspace.

Trong cấu hình core đã có environment/DataSource, đăng ký tài nguyên:

```xml
<mappers>
  <mapper resource="mapper/DocumentDeleteMapper.xml"/>
</mappers>
```

Namespace phải khớp interface khi gọi qua Mapper proxy, còn ID phải khớp tên phương thức. Chỉ có XML trong resources chưa có nghĩa factory hiện tại đã nạp nó.

### 5.4. Service kiểm tra số dòng trước commit

```java
package example.mybatis;

import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class DocumentDeletionService {
    private final SqlSessionFactory factory;

    public DocumentDeletionService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void deleteOwnedDraft(
            long workspaceId,
            long authenticatedOwnerId,
            long documentId,
            long expectedVersion) {
        if (workspaceId <= 0 || authenticatedOwnerId <= 0
                || documentId <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Đầu vào xóa không hợp lệ");
        }

        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                DocumentDeleteMapper mapper =
                        session.getMapper(DocumentDeleteMapper.class);
                int changed = mapper.deleteOwnedDraft(
                        workspaceId,
                        authenticatedOwnerId,
                        documentId,
                        expectedVersion);

                if (changed == 0) {
                    throw new IllegalStateException(
                            "Không có tài liệu khớp toàn bộ tiền điều kiện");
                }
                if (changed != 1) {
                    throw new IllegalStateException(
                            "Số dòng xóa vượt kỳ vọng một tài liệu");
                }

                session.commit();
            } catch (RuntimeException failure) {
                session.rollback();
                throw failure;
            }
        }
    }
}
```

Service này giả định workspace và owner đã được xác định qua ngữ cảnh truy cập hợp lệ trước khi gọi. Kiểm tra số dương chỉ kiểm tra hình thức, không chứng minh quyền sở hữu hoặc quyền vào workspace.

Ví dụ dùng executor SIMPLE và auto-commit tắt để kiểm tra số dòng trước commit. Một SQL sai đã chạy ở chế độ auto-commit không thể được hoàn tác chỉ bằng việc phát hiện số dòng sau đó và gọi rollback.

Với dữ liệu ban đầu, lời gọi workspace `10`, owner `7`, document `101`, version `2` khớp một dòng. Dòng ID `101` trong workspace `20` vẫn tồn tại. Nếu version truyền là `1`, không có dòng khớp và service báo không áp dụng được yêu cầu.

### 5.5. Không diễn giải quá mức kết quả zero

Nếu cần API có tính lặp lại, có thể chọn hợp đồng rằng bản ghi đã không còn thì cũng xem yêu cầu đã đạt trạng thái mong muốn. Tuy nhiên, `0` trong SQL nhiều điều kiện còn bao gồm sai phạm vi, sai chủ sở hữu hoặc trạng thái không cho phép xóa.

Không gộp tất cả trường hợp thành “đã xóa thành công” mà không có quyết định API rõ ràng. Ngược lại, cũng không tự trả thông tin chi tiết về dữ liệu thuộc workspace khác chỉ để giải thích lý do không xóa được.

## 6. Xóa theo danh sách và hợp đồng kết quả một phần

### 6.1. Chặn sớm đầu vào không có ID

Ở service, chọn một trong hai hợp đồng:

- Null/rỗng là không có việc cần làm: trả `0` trước khi gọi Mapper.
- Null/rỗng là yêu cầu không hợp lệ: từ chối đầu vào.

SQL trong ví dụ còn có nhánh `AND 1 = 0` để giữ hành vi không tác động nếu đường gọi trực tiếp vẫn truyền danh sách rỗng. Đây là bổ sung cho hợp đồng service, không phải lý do bỏ validation.

Cần kiểm tra phần tử null, ID không hợp lệ, kích thước danh sách và ID trùng. Một giới hạn như 100 ID mỗi yêu cầu là quy ước có thể dùng cho bài thực hành; ứng dụng thật chọn mức phù hợp với database và chức năng.

### 6.2. ID trùng không tạo thêm dòng để xóa

Danh sách `[101, 101]` không làm database xóa hai lần cùng một dòng. Nếu hợp đồng yêu cầu xóa đủ toàn bộ ID, so sánh với số ID phân biệt sau khi đã kiểm tra đầu vào, không so với độ dài thô của danh sách có phần tử trùng.

Việc loại trùng nên được thực hiện có chủ đích và giữ ý nghĩa đối với bên gọi. Không dùng số dòng nhỏ hơn số phần tử thô để tự kết luận dữ liệu bị mất hoặc SQL bỏ sót.

### 6.3. Kết quả một phần có thể hợp lệ hoặc cần rollback

Với dữ liệu ban đầu:

```java
int changed = mapper.deleteOwnedDraftsByIds(
        10L, 7L, java.util.Arrays.asList(101L, 102L, 103L));
```

Chỉ `101` đáp ứng toàn bộ điều kiện. `102` đã PUBLISHED, `103` thuộc owner khác. Hai hợp đồng có thể được chọn:

| Hợp đồng | Khi changed nhỏ hơn số ID hợp lệ phân biệt |
| --- | --- |
| Xóa những bản nháp hiện đáp ứng điều kiện | Commit số dòng thực tế và trả kết quả phù hợp |
| Phải xóa được toàn bộ tập yêu cầu | Rollback và báo yêu cầu không được áp dụng toàn bộ |

Việc so sánh và quyết định phải nằm trong cùng giao dịch chứa lệnh xóa nếu muốn hoàn tác phần đã thực hiện. Không chia nhiều ID thành nhiều session tự commit rồi mới phát hiện tổng số không đạt kỳ vọng.

Ngay cả khi số dòng bằng kỳ vọng, vẫn phải có điều kiện phạm vi đúng. Số dòng không thay thế workspace/owner trong SQL.

### 6.4. Không nối ID thành chuỗi SQL

Không nhận `"101,102,103"` rồi đưa vào `${ids}`. Dùng collection đã có kiểu và `<foreach>` với `#{documentId}` để tạo placeholder cho từng phần tử.

Với danh sách rất lớn, cần xem giới hạn số tham số, kích thước SQL và thời gian giữ khóa. Chia lô là một thiết kế thực thi riêng và phải giữ nguyên điều kiện phạm vi ở từng lô.

## 7. Đồng thời: xem trước không thay điều kiện lúc xóa

### 7.1. Khoảng hở giữa đọc và xóa

Một quy trình có thể diễn ra như sau:

```text
A đọc tài liệu: DRAFT, version=2
B sửa hoặc xuất bản tài liệu
A gửi yêu cầu xóa dựa trên dữ liệu đã đọc
```

Nếu A chỉ xóa theo ID, dữ liệu hiện tại có thể không còn đáp ứng ý định ban đầu. Đưa trạng thái và phiên bản vào DELETE giúp database kiểm tra điều kiện tại thời điểm tác động.

Các thao tác sửa liên quan phải cập nhật version theo cùng quy ước. Nếu một đường ghi khác thay đổi nội dung nhưng không tăng version, kiểm tra phiên bản không tự phát hiện được thay đổi đó.

### 7.2. COUNT trước DELETE không phải bảo đảm nguyên tử

Có thể dùng SELECT/COUNT để hiển thị trước tập dự kiến hoặc hỗ trợ người dùng hiểu tác động. Tuy nhiên, dữ liệu có thể thay đổi giữa SELECT và DELETE.

Ngay cả khi cùng giao dịch, tính nhất quán còn phụ thuộc mức cô lập và cơ chế khóa. Không mặc định hai statement ở READ COMMITTED nhìn cùng một ảnh chụp dữ liệu hoặc giữ bản ghi không thay đổi.

Nếu cần khóa trước để điều phối một quy trình phức tạp, phải thiết kế chiến lược khóa và transaction riêng. Câu DELETE cuối cùng vẫn nên mang những điều kiện nghiệp vụ và phạm vi cần thiết, không tin mù quáng vào kết quả xem trước.

### 7.3. Retry cần có chính sách

Sau một lần xóa đã commit, lần gọi lại có thể trả zero. Nếu mất phản hồi khi commit, bên gọi cũng có thể không biết giao dịch đầu đã hoàn tất hay chưa.

Hợp đồng idempotency, cách trả kết quả và audit giúp xử lý những tình huống đó. Không tự động bỏ điều kiện version hoặc owner trong lần thử lại chỉ để làm số dòng đạt một.

## 8. Dữ liệu liên quan, cascade và trigger

### 8.1. Khóa ngoại có thể ngăn xóa hoặc mở rộng tác động

Nếu có bảng liên quan tham chiếu tài liệu, database có thể:

- Từ chối xóa khi ràng buộc không cho phép còn bản ghi con.
- Xóa dữ liệu con theo cấu hình cascade.
- Áp dụng một hành vi khác đã khai báo ở ràng buộc.

Với định danh ghép trong ví dụ, khóa ngoại liên quan phải giữ đủ workspace và document ID nếu đó là cách nhận diện bản ghi cha.

Ví dụ schema bổ sung:

```sql
CREATE TABLE document_revision (
    workspace_id BIGINT NOT NULL,
    document_id BIGINT NOT NULL,
    revision_number INTEGER NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (workspace_id, document_id, revision_number),
    FOREIGN KEY (workspace_id, document_id)
        REFERENCES workspace_document(workspace_id, id)
        ON DELETE CASCADE
);
```

Khi bật cascade, xóa một tài liệu có thể xóa nhiều revision. Không dùng `changed == 1` như bằng chứng toàn bộ database chỉ mất đúng một dòng. Giá trị JDBC của lệnh chính không phải báo cáo tổng hợp mọi bản ghi liên quan hoặc mọi tác dụng của trigger.

### 8.2. Trigger và audit thuộc hành vi thực tế

Trigger có thể kiểm tra điều kiện, ghi audit hoặc tác động dữ liệu khác. Cần xem các cơ chế đó khi đánh giá một thao tác xóa, thay vì chỉ đọc câu SQL trong Mapper.

Nếu audit bắt buộc phải nguyên tử với xóa, đặt việc ghi audit vào cùng transaction hoặc một cơ chế đảm bảo tương ứng. Thông báo ra hệ thống bên ngoài cần phối hợp với kết quả commit; gửi trước khi commit có thể công bố một thao tác sau đó bị rollback.

Rollback cũng không biến mọi tác dụng ngoại vi thành tự động hoàn tác. Hợp đồng thực tế phải xét thành phần nào nằm trong transaction của database và thành phần nào ở ngoài nó.

## 9. Xóa mềm là một hợp đồng khác

Nếu cần giữ dữ liệu để phục hồi hoặc tra cứu nội bộ, có thể dùng cờ hoặc thời điểm xóa thay cho DELETE. Ví dụ biến thể sau giả định schema đã có `deleted_at`; đây không phải cột trong bảng ban đầu:

```xml
<update id="markOwnedDraftDeleted">
  UPDATE workspace_document
  SET deleted_at = CURRENT_TIMESTAMP,
      version = version + 1
  WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND owner_id = #{ownerId,jdbcType=BIGINT}
    AND id = #{documentId,jdbcType=BIGINT}
    AND status = 'DRAFT'
    AND version = #{expectedVersion,jdbcType=BIGINT}
    AND deleted_at IS NULL
</update>
```

Xóa mềm vẫn là thay đổi dữ liệu có điều kiện, cần kiểm tra số dòng và giao dịch. Nó còn đặt ra các yêu cầu bổ sung:

- Truy vấn thông thường phải áp dụng đúng chính sách với bản ghi đã đánh dấu.
- Ràng buộc duy nhất và dữ liệu liên quan có thể cần thiết kế lại.
- Chức năng phục hồi phải có hợp đồng riêng.
- Nếu cần xóa vật lý sau đó, tác vụ vệ sinh vẫn phải giới hạn phạm vi.

Không tự đổi DELETE thành UPDATE trong một phương thức mà giữ tên/kết quả khiến bên gọi tưởng dữ liệu đã bị loại khỏi lưu trữ. Chọn hành vi theo yêu cầu của sản phẩm và thể hiện rõ trong hợp đồng.

## 10. Xóa dữ liệu cũ với phạm vi và kích thước lô rõ ràng

Một tác vụ vệ sinh có thể có quyền và hợp đồng khác thao tác xóa của chủ sở hữu. Ví dụ xóa các bản nháp cũ trong một workspace cần ít nhất workspace, trạng thái và cutoff cố định cho lần chạy.

Không dùng một timestamp được thay đổi tùy ý giữa các lô nếu điều đó làm phạm vi công việc khó xác định. Kiểu thời gian và múi giờ phải khớp thiết kế lưu trữ; bảng mẫu dùng TIMESTAMP không kèm múi giờ.

Với PostgreSQL, có thể tham khảo cấu trúc giới hạn tập ứng viên sau. Đây là một phương thức bổ sung minh họa, cần khai báo Mapper tương ứng và kiểm tra `batchSize` dương trước khi sử dụng:

```xml
<delete id="purgeDraftBatch">
  WITH candidates AS (
    SELECT id
    FROM workspace_document
    WHERE workspace_id = #{workspaceId,jdbcType=BIGINT}
      AND status = 'DRAFT'
      AND last_modified_at &lt; #{cutoff,jdbcType=TIMESTAMP}
    ORDER BY last_modified_at, id
    LIMIT #{batchSize,jdbcType=INTEGER}
  )
  DELETE FROM workspace_document AS d
  USING candidates AS c
  WHERE d.workspace_id = #{workspaceId,jdbcType=BIGINT}
    AND d.id = c.id
    AND d.status = 'DRAFT'
    AND d.last_modified_at &lt; #{cutoff,jdbcType=TIMESTAMP}
</delete>
```

Tập ứng viên được giới hạn, còn DELETE vẫn giữ workspace và điều kiện dữ liệu cũ. Đây là SQL theo dialect PostgreSQL, không phải cú pháp MyBatis bảo đảm chạy trên mọi database. Không thêm `LIMIT` tùy ý vào mọi DELETE mà bỏ qua cú pháp được hỗ trợ.

Chia lô làm nhỏ đơn vị tác động nhưng thay đổi ngữ nghĩa giao dịch: commit từng lô cho phép phần đã xóa được giữ lại khi lô sau thất bại. Nếu cần nguyên tử toàn bộ tập dữ liệu, phải đánh giá một thiết kế khác thay vì giả định chia lô và một transaction lớn là tương đương.

Khi có cập nhật đồng thời, số dòng của một lô và một lần xem trước không tự chứng minh toàn bộ công việc đã kết thúc. Tác vụ cần quy tắc tiến độ, dừng và thử lại phù hợp.

Có thể đánh giá index theo workspace, trạng thái, thời gian và khóa định danh tùy truy vấn. Chọn index bằng dữ liệu và kế hoạch thực thi thực tế; không coi một index được gợi ý là phù hợp với mọi khối lượng hoặc cách truy cập.

## 11. Batch, cache và tích hợp Spring Boot

### 11.1. Batch không bảo đảm số dòng ngay sau lời gọi

Với executor BATCH, phương thức Mapper có thể chỉ xếp lệnh vào batch. Giá trị trả ngay không được diễn giải như số dòng cuối cùng đã bị xóa ở database.

Ví dụ service kiểm tra `changed == 1` trong bài chọn SIMPLE để giữ hợp đồng đó. Nếu chuyển sang BATCH, cần xử lý kết quả ở thời điểm flush và vẫn nằm trong transaction có thể rollback theo yêu cầu.

Không dùng phương thức trả boolean rồi mặc định mọi executor đều cung cấp kết quả xóa ngay. Kiểu trả về không thay đổi lịch thực thi của batch.

### 11.2. Cache có thể ảnh hưởng kiểm tra sau xóa

Statement `<delete>` thông thường yêu cầu làm sạch cache theo cơ chế cập nhật của MyBatis. Local cache và cache cấp hai có phạm vi, thời điểm phối hợp với transaction riêng.

Nếu đọc và ghi nằm ở các namespace khác nhau mà bật cache cấp hai, phải đánh giá invalidation giữa chúng. Việc gọi DELETE qua một Mapper không tự bảo đảm mọi cache của namespace khác hoặc hệ thống bên ngoài được làm mới.

Khi kiểm tra dữ liệu sau commit, đọc bằng một session mới và kiểm soát cấu hình cache phù hợp giúp phân biệt dữ liệu database với kết quả có thể được phục vụ từ cache. Đừng dùng một đối tượng đã giữ trong bộ nhớ làm bằng chứng về trạng thái lưu trữ sau xóa.

### 11.3. Giao dịch do Spring quản lý

Trong Spring Boot tích hợp MyBatis, thường tiêm Mapper và đặt ranh giới giao dịch ở service bằng cơ chế Spring phù hợp. Các kiểm tra số dòng phải xảy ra trước khi transaction được commit; khi cần rollback, dùng cách phát tín hiệu lỗi được chính sách transaction xử lý.

Mapper phải dùng đúng factory/DataSource và transaction manager. Tự mở thêm một session Java thuần trong service không đồng nghĩa session đó tham gia giao dịch Spring hiện tại.

Với session/template được framework quản lý, không sao chép máy móc lệnh commit, rollback và close từ ví dụ Java thuần. Giữ đúng hợp đồng tài nguyên của cơ chế tích hợp đã chọn.

## 12. Kiểm thử phạm vi tác động

Không chỉ kiểm tra dòng mục tiêu đã mất. Cần xác minh những dòng ngoài phạm vi vẫn còn, vì đó mới là bằng chứng trực tiếp cho các điều kiện bảo vệ.

| Trường hợp | Kỳ vọng theo hợp đồng mẫu |
| --- | --- |
| Đúng workspace, owner, ID, DRAFT và version | Xóa đúng một dòng |
| Cùng ID ở workspace khác | Dòng đó vẫn còn |
| Khác chủ sở hữu | Không xóa |
| Trạng thái PUBLISHED | Không xóa |
| Sai expected version | Không xóa |
| Không tồn tại ID | Zero hoặc lỗi nghiệp vụ theo hợp đồng service |
| Danh sách null/rỗng | Không tác động dữ liệu |
| Danh sách có ID trùng | Không suy ra số dòng bằng số phần tử thô |
| Tập ID có phần không hợp lệ theo điều kiện | Partial hoặc rollback đúng hợp đồng đã chọn |
| Lỗi phát sinh sau DELETE nhưng trước commit | Giao dịch rollback theo thiết kế |
| Có cascade/trigger | Tác động liên quan được xác minh riêng |
| Có cập nhật đồng thời | Tiền điều kiện được kiểm tra tại thao tác xóa |

Thực hiện các tình huống trong database thử nghiệm có dữ liệu khởi tạo kiểm soát được. Nếu dùng rollback để cô lập kiểm thử, đồng thời cần có trường hợp xác minh hành vi commit theo đúng hợp đồng ứng dụng.

Mock Mapper có thể kiểm tra service xử lý kết quả zero/một, nhưng không chứng minh SQL giữ workspace hoặc điều kiện danh sách rỗng. Những thuộc tính đó cần kiểm tra qua metadata/SQL động và đường thực thi với database phù hợp.

Một phép đếm trước/sau toàn bảng có thể không đủ khi có giao dịch khác thay đổi dữ liệu. Ưu tiên kiểm tra các khóa và phạm vi cụ thể của dữ liệu kiểm thử.

## 13. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng ID không đủ định danh | Tác động nhiều workspace hoặc sai phạm vi | Giữ khóa và điều kiện phạm vi bắt buộc |
| Mọi điều kiện đều nằm trong if | SQL có thể mất WHERE hoặc mất bộ lọc quan trọng | Viết cố định điều kiện bắt buộc |
| Danh sách rỗng thì bỏ IN | Có thể xóa toàn bộ tập còn lại theo các điều kiện khác | Nhánh không khớp hoặc từ chối đầu vào |
| Nối chuỗi ID/WHERE bằng thay thế chuỗi | Mất hợp đồng tham số và nguy cơ chèn SQL | Collection có kiểu, foreach, binding giá trị |
| Không nhóm OR | Điều kiện phạm vi không áp dụng cho mọi nhánh | Dùng parentheses hoặc IN phù hợp |
| Xem trước đúng rồi DELETE chỉ theo ID | Dữ liệu thay đổi giữa hai thao tác | Giữ tiền điều kiện trong DELETE |
| Check số dòng sau auto-commit | Không còn cơ hội rollback lệnh đã commit | Giao dịch tường minh khi cần kiểm soát kết quả |
| So số dòng với độ dài danh sách có trùng | Báo thiếu sai hoặc rollback không đúng ý định | Xác định tập ID phân biệt và hợp đồng |
| Dùng kết quả tức thời của batch như số dòng cuối | Diễn giải sai thành công/thất bại | Xử lý flush result hoặc chọn executor phù hợp |
| Coi changed=1 là chỉ mất một dòng trong hệ thống | Bỏ sót cascade, trigger và tác động liên quan | Xác minh đồ thị dữ liệu và cơ chế database |

Các lớp bảo vệ bổ sung như quyền database hoặc interceptor chặn một số mẫu SQL cần được xem là thành phần đã cấu hình và kiểm chứng riêng. MyBatis core không tự hiểu toàn bộ phạm vi nghiệp vụ chỉ vì statement được khai báo bằng thẻ `<delete>`.

## 14. Bài tập thực hành

1. Áp dụng schema mẫu trong ứng dụng thử nghiệm. Xóa bản nháp `101` thuộc workspace `10`, owner `7`, version `2`; xác nhận bản `101` của workspace `20` vẫn còn.
2. Khởi tạo lại dữ liệu rồi thử sai owner, trạng thái PUBLISHED và version cũ. Phân biệt zero từ Mapper với kết quả/ngoại lệ mà service công bố.
3. Tạo `BoundSql` cho phương thức xóa nhiều ID với danh sách rỗng và null. Xác nhận SQL luôn có điều kiện không khớp, không chỉ dựa vào suy đoán từ XML.
4. Thử tập `[101, 102, 103]` và thiết kế hai biến thể service: chấp nhận partial hoặc yêu cầu toàn bộ. Xác định thời điểm kiểm tra số dòng và rollback.
5. Thiết kế một cập nhật nội dung làm tăng version, sau đó kiểm tra thao tác xóa dùng version cũ. Giải thích vì sao mọi đường ghi liên quan phải giữ cùng quy ước version.
6. Bổ sung bảng revision có cascade trong môi trường thử nghiệm. Đếm tài liệu và revision riêng để giải thích giới hạn của số dòng trả từ lệnh xóa chính.
7. Mô tả những thay đổi cần thiết nếu dùng soft delete, chia lô vệ sinh hoặc executor BATCH. Chỉ ra hợp đồng nào không còn giống thao tác xóa một bản nháp của chủ sở hữu.

Bài làm đạt yêu cầu khi bạn chứng minh được cả phần đã tác động và phần bắt buộc phải giữ nguyên, đồng thời chỉ ra nơi quyết định commit/rollback. Cách thiết kế đó làm phạm vi xóa trở thành một hợp đồng có thể kiểm tra thay vì phụ thuộc vào một tập điều kiện động khó dự đoán.