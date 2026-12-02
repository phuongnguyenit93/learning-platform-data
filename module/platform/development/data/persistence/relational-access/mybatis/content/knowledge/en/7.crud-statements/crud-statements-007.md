# Đọc số hàng bị ảnh hưởng để phát hiện xung đột

## Mục tiêu bài học

Một câu UPDATE có thể chạy hợp lệ, không ném ngoại lệ nhưng không cập nhật dòng nào. Nếu ứng dụng bỏ qua kết quả này, người dùng có thể nhận thông báo thành công dù dữ liệu không được sửa. Ngược lại, một câu lệnh dự kiến chỉ sửa một bản ghi nhưng tác động nhiều dòng cũng cần được phát hiện.

Trong chương **Câu lệnh CRUD** của module **MYBATIS**, bài này hướng dẫn dùng số hàng bị ảnh hưởng như một phần của hợp đồng ghi dữ liệu. Bạn sẽ chủ động thiết kế SQL, đọc kết quả cập nhật và phối hợp giao dịch để phát hiện điều kiện không còn đúng, đặc biệt với khóa lạc quan theo phiên bản. Kiến thức này kết nối Mapper, `SqlSession`, tham số, `resultMap`, giao dịch, batch, cache, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Đọc số dòng từ phương thức Mapper insert/update/delete.
- Phân biệt không có dòng khớp, xung đột điều kiện và lỗi thực thi SQL.
- Viết cập nhật có điều kiện theo ID, phạm vi dữ liệu và version.
- Xử lý đúng kết quả `0`, `1` và lớn hơn `1` theo hợp đồng.
- Phân biệt kết quả cập nhật thực thi ngay với kết quả batch.
- Kiểm thử hai giao dịch cạnh tranh mà không chỉ dựa vào log thành công.

## 1. Không có ngoại lệ chưa đủ để kết luận thành công nghiệp vụ

Xét câu lệnh:

```sql
UPDATE document_record
SET title = ?
WHERE id = ?;
```

Nếu ID không tồn tại, DB có thể thực thi hợp lệ và trả về số dòng tác động bằng 0. Cú pháp đúng và connection hoạt động, nhưng yêu cầu “đổi tên tài liệu đang tồn tại” chưa hoàn thành.

Một phương thức Mapper phù hợp để nhận kết quả là:

```java
int rename(@Param("id") long id, @Param("title") String title);
```

Tầng gọi cần kiểm tra:

```java
int affected = mapper.rename(id, title);
if (affected != 1) {
    // Diễn giải theo hợp đồng của chức năng.
}
```

Số dòng chỉ có ý nghĩa khi đi cùng câu SQL và hợp đồng. `affected=0` của thao tác xóa lặp lại có thể được chấp nhận, còn `affected=0` khi trừ tồn kho bắt buộc có thể phải làm thất bại cả nghiệp vụ.

## 2. Số dòng cho biết điều gì và không cho biết điều gì?

Với câu lệnh dự kiến tác động đúng một bản ghi:

| Kết quả thực tế | Diễn giải xuất phát | Hành động thường cần |
| --- | --- | --- |
| `1` | Một dòng đáp ứng điều kiện và được báo là đã tác động | Tiếp tục kiểm tra/nghiệp vụ rồi commit đúng ranh giới |
| `0` | Không xác nhận được một dòng cập nhật theo điều kiện đã viết | Xử lý tiền điều kiện không còn đúng hoặc trạng thái được phép không có |
| `> 1` | Phạm vi câu lệnh rộng hơn hợp đồng một dòng | Báo lỗi bất biến và rollback nếu còn trong giao dịch |
| Ngoại lệ | Thực thi hoặc hoàn tất giao dịch gặp lỗi | Phân loại nguyên nhân, rollback/xử lý theo cơ chế giao dịch |

`1` không tự chứng minh giao dịch đã commit. Nó cũng không chứng minh mọi quy tắc nghiệp vụ đã đúng nếu SQL còn thiếu điều kiện.

`0` không tự chứng minh có một người dùng khác vừa sửa dữ liệu. Có thể ID sai, bản ghi đã bị xóa, tenant không khớp, version cũ hoặc trạng thái không thỏa điều kiện.

Các DB/driver có thể có khác biệt về cách báo số dòng khớp và số dòng thực sự thay đổi, nhất là khi gán lại cùng giá trị. Vì vậy, phải kiểm thử hành vi đích và tránh dùng một kết quả đếm mơ hồ làm bằng chứng duy nhất cho xung đột.

## 3. Kiểu trả về Mapper nên giữ được thông tin cần thiết

```java
int updateTitle(...);
```

Với thao tác ghi thông thường của MyBatis, kiểu int cho phép kiểm tra trực tiếp số dòng. Một số hợp đồng Mapper cũng có thể dùng long, boolean hoặc void, nhưng thông tin tầng gọi giữ được sẽ khác nhau:

| Kiểu trả về | Khả năng kiểm tra tại tầng gọi |
| --- | --- |
| `int` | Phân biệt trực tiếp `0`, `1`, nhiều dòng |
| `long` | Cũng biểu diễn kết quả đếm mà đường thực thi cung cấp |
| `boolean` | Thường chỉ còn phân biệt có số dòng dương hay không |
| `void` | Không nhận kết quả đếm để kiểm tra trực tiếp |

Nếu hợp đồng yêu cầu đúng một dòng, boolean có thể làm mất khả năng phân biệt một dòng với nhiều dòng. Void dễ dẫn đến bỏ qua một cập nhật không có hiệu lực.

Ví dụ trong bài dùng `int` và chiến lược thực thi ngay như `SIMPLE`. Không áp dụng nguyên cách đọc kết quả tức thời này cho Mapper đang dùng `BATCH`.

## 4. Vì sao cần đưa điều kiện xung đột vào SQL?

### 4.1. Đọc rồi ghi không có version có thể mất cập nhật

Hai người dùng cùng đọc tiêu đề tài liệu ở version 3. Người A sửa, sau đó người B gửi nội dung dựa trên bản cũ.

```text
A đọc: title = Bản nháp, version = 3
B đọc: title = Bản nháp, version = 3
A ghi: title = Bản đã rà soát
B ghi: title = Bản gửi khách
```

Nếu cả hai UPDATE chỉ có `WHERE id = ?`, cả hai có thể tác động một dòng. Việc kiểm tra `affected == 1` khi đó không phát hiện dữ liệu B dùng đã cũ. Câu SQL chưa chứa điều kiện cần để nhận diện xung đột.

### 4.2. So sánh và tăng version trong cùng câu lệnh

Một cách dùng khóa lạc quan là:

```sql
UPDATE document_record
SET title = ?,
    version = version + 1
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

Ứng dụng truyền version mà người dùng đã đọc. DB chỉ cập nhật khi version hiện tại vẫn khớp, đồng thời tăng version trong cùng thao tác.

Đưa việc so sánh vào UPDATE tránh khoảng hở của cách “SELECT kiểm tra version, rồi UPDATE chỉ theo ID”. Một SELECT trước đó không bảo đảm version sẽ còn nguyên đến lúc ghi.

Việc tăng version cũng làm mỗi cập nhật được chấp nhận có một thay đổi dữ liệu thực sự, kể cả tiêu đề mới trùng tiêu đề cũ. Điều này giúp hợp đồng đếm của thao tác rõ ràng hơn trên DB/driver đã kiểm thử.

## 5. Ví dụ đầy đủ: đổi tiêu đề theo phiên bản

### 5.1. Schema và dữ liệu mẫu

Ví dụ dùng PostgreSQL và ID do ứng dụng cấp:

```sql
CREATE TABLE document_record (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(200) NOT NULL,
    version BIGINT NOT NULL CHECK (version >= 0)
);

INSERT INTO document_record (id, tenant_id, title, version)
VALUES (101, 7, 'Ban nhap', 3);
```

Khóa chính bảo đảm một ID chỉ có một dòng. `tenant_id` giới hạn phạm vi nghiệp vụ; giá trị đó phải đến từ ngữ cảnh được phép, không chỉ từ đầu vào người dùng chưa được xác thực.

Version là số phiên bản dữ liệu, không phải thời gian cập nhật. Những đường ghi có thể thay đổi dữ liệu liên quan phải tuân thủ cùng chính sách phiên bản nếu muốn bảo vệ khỏi ghi đè ngoài dự định.

### 5.2. JavaBean nhận bản chụp dữ liệu

```java
package vn.example.document;

public class DocumentSnapshot {
    private Long id;
    private Long tenantId;
    private String title;
    private Long version;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public void setTenantId(Long tenantId) {
        this.tenantId = tenantId;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public Long getVersion() {
        return version;
    }

    public void setVersion(Long version) {
        this.version = version;
    }
}
```

### 5.3. Interface Mapper

```java
package vn.example.document;

import org.apache.ibatis.annotations.Param;

public interface DocumentMapper {
    DocumentSnapshot findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );

    int renameIfVersionMatches(
        @Param("tenantId") long tenantId,
        @Param("id") long id,
        @Param("expectedVersion") long expectedVersion,
        @Param("newTitle") String newTitle
    );
}
```

Tên phương thức nêu rõ đây là cập nhật có điều kiện, không phải ghi đè vô điều kiện. `expectedVersion` là phiên bản mà yêu cầu đang dựa trên.

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.document.DocumentMapper">
    <resultMap id="documentResult"
               type="vn.example.document.DocumentSnapshot">
        <id property="id" column="id" />
        <result property="tenantId" column="tenant_id" />
        <result property="title" column="title" />
        <result property="version" column="version" />
    </resultMap>

    <select id="findById" resultMap="documentResult">
        SELECT id, tenant_id, title, version
        FROM document_record
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
          AND id = #{id,jdbcType=BIGINT}
    </select>

    <update id="renameIfVersionMatches">
        UPDATE document_record
        SET title = #{newTitle,jdbcType=VARCHAR},
            version = version + 1
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
          AND id = #{id,jdbcType=BIGINT}
          AND version = #{expectedVersion,jdbcType=BIGINT}
    </update>
</mapper>
```

Các giá trị được bind qua `#{...}`. Không cần tự nối version, ID hoặc tiêu đề vào SQL. Hình dạng điều kiện do ứng dụng kiểm soát, còn DB thực hiện kiểm tra và cập nhật trong cùng câu lệnh.

Factory cần được cấu hình nguồn dữ liệu, giao dịch và nạp Mapper này trước khi sử dụng. Bài tập trung vào hợp đồng cập nhật, không lặp lại toàn bộ bootstrap.

## 6. Diễn giải kết quả trong service và giao dịch

### 6.1. Ngoại lệ biểu diễn tiền điều kiện không còn đúng

Một ngoại lệ ứng dụng có thể được định nghĩa:

```java
package vn.example.document;

public class WriteConflictException extends RuntimeException {
    public WriteConflictException(String message) {
        super(message);
    }
}
```

Tên ngoại lệ trong ví dụ không khẳng định đã xác định được người dùng hoặc giao dịch nào gây thay đổi. Nó diễn đạt rằng yêu cầu ghi không còn thỏa tiền điều kiện đã chọn.

### 6.2. MyBatis trực tiếp với SIMPLE

Phương thức sau đặt trong service sử dụng MyBatis trực tiếp:

```java
public void renameDocument(
        SqlSessionFactory factory,
        long tenantId,
        long documentId,
        long expectedVersion,
        String newTitle) {
    if (tenantId <= 0 || documentId <= 0 || expectedVersion < 0) {
        throw new IllegalArgumentException("Định danh hoặc version không hợp lệ");
    }
    if (newTitle == null || newTitle.trim().isEmpty()) {
        throw new IllegalArgumentException("Tiêu đề không được rỗng");
    }
    if (newTitle.length() > 200) {
        throw new IllegalArgumentException("Tiêu đề vượt độ dài cho phép");
    }

    try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
        try {
            DocumentMapper mapper = session.getMapper(DocumentMapper.class);
            int affected = mapper.renameIfVersionMatches(
                tenantId, documentId, expectedVersion, newTitle
            );

            if (affected == 0) {
                throw new WriteConflictException(
                    "Tài liệu không còn khớp điều kiện cập nhật"
                );
            }
            if (affected != 1) {
                throw new IllegalStateException(
                    "Cập nhật tài liệu phải tác động đúng một dòng"
                );
            }

            // Các thao tác ghi liên quan phải dùng cùng giao dịch này.
            session.commit();
        } catch (RuntimeException ex) {
            session.rollback();
            throw ex;
        }
    }
}
```

Các kiểu session được import từ `org.apache.ibatis.session`; Mapper và ngoại lệ thuộc package ví dụ. Quy tắc độ dài ở Java cần được thống nhất với chính sách ký tự và DB trong ứng dụng thực tế.

`false` ở `openSession` chọn không auto-commit. Nếu kết quả không đúng hợp đồng, ngoại lệ dẫn tới rollback thay vì hoàn tất những thay đổi trước đó trong cùng nghiệp vụ.

Trong mã hạ tầng hoàn chỉnh, nếu rollback cũng lỗi, cần giữ nguyên nhân ban đầu và thông tin lỗi rollback. Không che lỗi cập nhật bằng một thông báo thành công từ tầng ngoài.

### 6.3. Không trả thành công trước khi commit

Khi affected bằng 1, DB đã chấp nhận thao tác ở bước thực thi đó. Commit vẫn có thể thất bại hoặc trạng thái hoàn tất có thể cần được xác minh khi mất kết nối.

Vì vậy, thông báo hoàn thành nghiệp vụ phải theo ranh giới giao dịch thực tế. Không gửi email, công bố sự kiện ra hệ thống ngoài hoặc trả kết quả chắc chắn chỉ dựa vào số dòng nếu còn bước hoàn tất bắt buộc chưa diễn ra.

Một giao dịch DB cục bộ cũng không tự bao phủ mọi tác động bên ngoài. Nếu nghiệp vụ có sự kiện hoặc lời gọi hệ thống khác, cần cơ chế phối hợp thích hợp.

## 7. Hai yêu cầu dùng cùng một version

Giả sử cả A và B đều đã đọc version 3:

| Bước | Yêu cầu A | Yêu cầu B | Trạng thái DB |
| --- | --- | --- | --- |
| 1 | Đọc version 3 | | Version 3 |
| 2 | | Đọc version 3 | Version 3 |
| 3 | UPDATE với expectedVersion 3, nhận 1 | | Thay đổi của A đang trong giao dịch |
| 4 | Commit | | Version 4, tiêu đề của A |
| 5 | | UPDATE với expectedVersion 3 | Không còn khớp version |
| 6 | | Nhận 0 và xử lý xung đột theo luồng này | Version 4 được giữ nguyên |

Bảng mô tả lịch đơn giản trên PostgreSQL với mức cô lập và thao tác phù hợp, chẳng hạn tình huống cập nhật sau khi A đã commit. Nếu hai UPDATE thực sự chồng lấn, DB có thể phải chờ khóa; ở mức cô lập khác hoặc trong tình huống xung đột khác, lỗi đồng thời có thể được báo bằng ngoại lệ thay vì chỉ kết quả 0.

Điều cần kiểm tra là B không ghi đè dữ liệu mới dựa trên version cũ. Cả đường số dòng và đường ngoại lệ DB đều phải được xử lý đúng.

Khóa lạc quan không có nghĩa DB hoàn toàn không dùng khóa trong lúc UPDATE. Nó có nghĩa ứng dụng phát hiện thay đổi bằng tiền điều kiện phiên bản thay vì bắt buộc giữ khóa từ thời điểm đọc cho đến khi người dùng quyết định ghi.

## 8. Kết quả 0 có nhiều nguyên nhân

Với WHERE trong ví dụ, 0 có thể do:

- ID không tồn tại.
- Tài liệu đã bị xóa.
- Tenant không khớp phạm vi được phép.
- Version đã tăng bởi một cập nhật trước đó.
- Đầu vào chứa một version chưa từng đúng cho bản ghi đó.

Không đủ dữ liệu để kết luận cụ thể chỉ từ con số 0. Nếu giao diện cần phân biệt, có thể thực hiện truy vấn chẩn đoán trong phạm vi được phép, nhưng phải hiểu giới hạn của truy vấn đó.

Một SELECT sau UPDATE thất bại có thể quan sát trạng thái đã thay đổi tiếp bởi giao dịch khác. Nó không phải bằng chứng nguyên tử về nguyên nhân tại đúng thời điểm UPDATE. Nó cũng không được dùng để tiết lộ sự tồn tại của dữ liệu ngoài phạm vi tenant hoặc quyền truy cập.

Một phản hồi “dữ liệu không còn phù hợp, hãy tải lại” có thể đủ cho hợp đồng cập nhật lạc quan. Chỉ phân biệt chi tiết khi nghiệp vụ thực sự cần và đã có thiết kế nhất quán.

## 9. Các dạng điều kiện khác cũng dùng số dòng

### 9.1. Trừ tồn kho khi còn đủ hàng

```sql
UPDATE product
SET stock = stock - ?
WHERE id = ?
  AND stock >= ?;
```

Nếu số lượng cần trừ dương và statement dự kiến cập nhật một sản phẩm, affected bằng 1 xác nhận có dòng đáp ứng điều kiện tại lúc cập nhật. Affected bằng 0 có thể do thiếu hàng hoặc không có sản phẩm, không chỉ do xung đột version.

Phải kiểm tra số lượng dương trước khi chạy. Số âm có thể làm phép trừ tăng tồn kho trái ý định. Các câu ghi đơn hàng liên quan vẫn cần chung giao dịch phù hợp.

### 9.2. Chuyển trạng thái có tiền điều kiện

```sql
UPDATE sales_order
SET status = 'CANCELLED'
WHERE id = ?
  AND status = 'NEW';
```

Kết quả 0 nghĩa không chuyển được từ trạng thái NEW theo điều kiện này. Có thể đơn đã hủy, đã thanh toán hoặc không tồn tại.

Nếu chức năng hủy được thiết kế idempotent, yêu cầu lặp lại trên đơn đã hủy có thể được coi là hoàn thành. Nhưng cần diễn giải theo trạng thái nghiệp vụ và phạm vi được phép; không mặc nhiên biến mọi số 0 thành thành công.

### 9.3. Xóa theo version

```sql
DELETE FROM document_record
WHERE tenant_id = ?
  AND id = ?
  AND version = ?;
```

Điều kiện version giúp tránh xóa một tài liệu đã được sửa sau lúc người dùng đọc. Khi 0 dòng, ứng dụng chọn báo tiền điều kiện không còn đúng hoặc xử lý theo hợp đồng khác đã xác định.

### 9.4. Cập nhật nhiều dòng có hợp đồng riêng

Với tác vụ cố ý xử lý hàng trăm bản ghi, kết quả lớn hơn 1 là bình thường. Không đem quy tắc “phải bằng 1” áp dụng cho mọi statement.

Cần mô tả số lượng mong đợi: chính xác một dòng, ít nhất một dòng, tối đa N dòng hoặc tổng số theo tập ID đã kiểm tra. Chỉ so sánh với số lượng đầu vào khi những điều kiện như ID trùng, bản ghi không tồn tại và lọc bổ sung đã được tính đến.

## 10. Batch: lấy số dòng ở đúng thời điểm

### 10.1. Giá trị update trả ngay chưa phải kết quả thực tế

Với `ExecutorType.BATCH`, một lời gọi update có thể mới bind và xếp lệnh chờ. Không dùng:

```java
int affected = mapper.renameIfVersionMatches(tenantId, id, version, title);
if (affected != 1) {
    // Không dùng cách kiểm tra tức thời này khi đang xếp batch.
}
```

như mẫu phát hiện xung đột cho batch. Kết quả cần lấy sau flush hoặc tại bước thực thi batch thích hợp.

### 10.2. Đọc BatchResult và update counts

```java
List<BatchResult> results = session.flushStatements();

for (BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    if (counts == null
            || counts.length != result.getParameterObjects().size()) {
        throw new IllegalStateException("Thiếu thông tin xác nhận từng lệnh");
    }

    for (int count : counts) {
        if (count == Statement.SUCCESS_NO_INFO) {
            throw new IllegalStateException(
                "Driver không cung cấp số dòng để kiểm tra tiền điều kiện"
            );
        }
        if (count == Statement.EXECUTE_FAILED) {
            throw new IllegalStateException("Có lệnh batch thực thi thất bại");
        }
        if (count == 0) {
            throw new WriteConflictException("Có lệnh không khớp điều kiện ghi");
        }
        if (count != 1) {
            throw new IllegalStateException("Số dòng không đúng hợp đồng một dòng");
        }
    }
}
```

Đoạn này dành cho batch mà **mọi lệnh đều phải tác động đúng một dòng**, dùng các import `java.util.List`, `java.sql.Statement` và `org.apache.ibatis.executor.BatchResult`. Nó phải nằm trong luồng quản lý giao dịch có rollback khi kiểm tra thất bại.

`SUCCESS_NO_INFO` có nghĩa thực thi thành công nhưng driver không báo số dòng; nó không bằng 1 và không đủ để chứng minh điều kiện phiên bản đã thỏa. Ví dụ chọn từ chối kết quả không xác minh được, không gán nhãn nó thành xung đột đã biết.

Batch cũng có thể ném ngoại lệ tại flush, kèm thông tin thực thi từng phần. Một số lệnh có thể đã chạy trước lỗi. Muốn tất cả cùng thành công cần giao dịch hỗ trợ rollback những thay đổi đó.

### 10.3. Không kiểm tra bằng tổng số dòng đơn thuần

Nếu hai lệnh yêu cầu mỗi lệnh đúng một dòng, tổng bằng 2 chưa đủ: một lệnh tác động 2 và một lệnh tác động 0 vẫn có tổng bằng 2.

Kiểm tra từng kết quả theo nhóm và theo hợp đồng. Đồng thời giữ cách liên hệ kết quả với yêu cầu đầu vào khi cần thông báo; `BatchResult` có thể gom nhiều lời gọi, không phải mỗi đối tượng kết quả luôn ứng với một Mapper call.

Flush chỉ thực thi lệnh chờ, không tự commit. Nếu sau flush phát hiện một count không hợp lệ, phải rollback trước khi công bố nghiệp vụ hoàn thành.

## 11. Xung đột dữ liệu, lỗi DB và chính sách thử lại

Ba tình huống cần tách bạch:

| Tình huống | Ví dụ | Cách suy nghĩ |
| --- | --- | --- |
| Tiền điều kiện không khớp | Version cũ, stock không đủ | Cần tải lại/đánh giá lại nghiệp vụ, không ghi đè mù |
| Lỗi thực thi hoặc tranh chấp ở DB | Deadlock, lỗi serialization, vi phạm ràng buộc | Phân loại lỗi và xử lý giao dịch theo chính sách |
| Không rõ giao dịch đã hoàn tất chưa | Mất kết nối trong giai đoạn commit | Cần chiến lược xác minh hoặc idempotency phù hợp |

Không tự thử lại cùng một yêu cầu với version mới nhất mà bỏ qua nội dung người dùng đã đọc. Điều đó có thể biến cơ chế bảo vệ khỏi ghi đè thành ghi đè có chủ ý nhưng không được người dùng chấp thuận.

Nếu nghiệp vụ cho phép retry tự động, cần đọc trạng thái phù hợp, tính lại quyết định và giới hạn số lần thử. Những tác động ngoài DB phải tránh bị lặp ngoài ý muốn.

Một lần gọi lại với version cũ nhận 0 cũng có thể xảy ra sau khi yêu cầu trước đã commit nhưng phản hồi bị mất. Con số 0 khi đó không tự phân biệt “người khác đã sửa” với “chính yêu cầu trước đã thành công”. Thiết kế idempotency hoặc nhật ký yêu cầu có thể cần thiết cho nghiệp vụ tương ứng.

## 12. Tích hợp Spring và phạm vi rollback

Khi dùng MyBatis với Spring, Mapper thường hoạt động trong giao dịch do Spring quản lý. Kiểm tra số dòng nên nằm trong service và làm thất bại giao dịch khi tiền điều kiện không thỏa.

Ví dụ ý tưởng:

```java
@Transactional
public void rename(long tenantId, long id, long version, String title) {
    int affected = documentMapper.renameIfVersionMatches(
        tenantId, id, version, title
    );
    if (affected == 0) {
        throw new WriteConflictException("Tài liệu không còn khớp điều kiện");
    }
    if (affected != 1) {
        throw new IllegalStateException("Phải cập nhật đúng một tài liệu");
    }
}
```

Đây là đoạn service giả định đầu vào đã được kiểm tra, Mapper được inject, chiến lược thực thi cho số dòng ngay và lời gọi thực sự tham gia cơ chế giao dịch Spring. Annotation thuộc cơ chế giao dịch của Spring.

Không bắt ngoại lệ xung đột rồi trả về bình thường trong cùng giao dịch nếu việc đó làm các thao tác ghi trước đó vẫn được commit ngoài ý định. Với ngoại lệ checked hoặc quy tắc rollback tùy chỉnh, phải cấu hình đúng chính sách của dự án.

Không tự gọi `session.commit()` bên trong Mapper do Spring đang quản lý để “chắc chắn lưu”. Ranh giới giao dịch và cách hoàn tất phải nhất quán với bộ tích hợp.

## 13. Kiểm thử phát hiện xung đột

### 13.1. Kiểm tra các kết quả cơ bản

| Dữ liệu đầu vào | Kết quả mong đợi theo ví dụ |
| --- | --- |
| Đúng tenant, ID và version | Một dòng; title đổi, version tăng 1 sau commit |
| Version cũ | Không chấp nhận ghi đè; trong luồng đơn giản nhận 0 |
| ID không tồn tại | Nhận 0, không tạo bản ghi mới |
| Tenant không khớp | Nhận 0, dữ liệu ngoài phạm vi không đổi |
| Title vi phạm ràng buộc | Báo lỗi/validation, không coi là thành công |
| Hai update liên tiếp dùng cùng expectedVersion | Lần sau không tiếp tục hợp lệ sau khi version đã tăng |

### 13.2. Kiểm thử hai giao dịch độc lập

Một kiểm thử đồng thời có ý nghĩa cần hai session/connection giao dịch riêng:

1. Tạo bản ghi version 3.
2. Cho cả A và B đọc version 3 trước khi cho phép thao tác ghi tiến lên.
3. Cho A cập nhật và commit.
4. Cho B cập nhật với version 3.
5. Xác nhận B không ghi đè tiêu đề A đã lưu.
6. Đọc lại bằng giao dịch độc lập để xác nhận version và dữ liệu cuối.

Dùng cơ chế đồng bộ trong kiểm thử để kiểm soát lịch chạy, thay vì chờ bằng khoảng sleep tùy ý. Với kiểm thử UPDATE thực sự chồng lấn, chấp nhận và xác minh đường lỗi đồng thời thích hợp với mức cô lập đã chọn.

Không chia sẻ một `SqlSession` thông thường giữa hai thread để giả lập hai giao dịch. Điều đó sai phạm vi sử dụng và không tạo ra mô hình cạnh tranh DB mong muốn.

### 13.3. Kiểm tra rollback của cả nghiệp vụ

Nếu trước cập nhật tài liệu có một câu ghi liên quan, chủ động làm version không khớp rồi xác nhận cả giao dịch bị hủy theo thiết kế. Chỉ kiểm tra ngoại lệ được ném chưa chứng minh các thay đổi trước đó đã rollback.

Với batch, bổ sung trường hợp có count 0, driver không cung cấp count chính xác và ngoại lệ sau một phần thực thi. Những khác biệt đó cần được kiểm tra trên driver/DB đích.

## 14. Những lỗi diễn giải thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| Không có exception là cập nhật thành công | Cần kiểm tra số dòng và hoàn tất giao dịch |
| Mọi số 0 đều do người khác sửa | Có nhiều điều kiện có thể không khớp |
| Chỉ WHERE theo ID và check 1 là đủ khóa lạc quan | Phải đưa version hoặc tiền điều kiện cần kiểm tra vào SQL |
| Affected bằng 1 nghĩa đã commit | Thực thi và commit là hai bước khác nhau |
| Tổng count đúng nghĩa từng lệnh đúng | Có thể che lệnh tác động quá nhiều và lệnh không tác động |
| SUCCESS_NO_INFO là một dòng | Thành công nhưng chưa biết số dòng |
| Đổi thành boolean vẫn kiểm tra được đúng một dòng | Boolean thường không phân biệt 1 với nhiều dòng |
| Retry bằng cách tự lấy version mới luôn an toàn | Cần đánh giá lại ý nghĩa nghiệp vụ và tránh ghi đè mù |
| MyBatis tự tăng version khi có field version | SQL hoặc cơ chế được cấu hình phải thực sự thực hiện việc đó |

## 15. Bài tập tự kiểm tra

### Bài 1 — Bổ sung điều kiện chống ghi đè

Một câu UPDATE chỉ có `WHERE id = #{id}` và service kiểm tra affected bằng 1. Hãy bổ sung khóa lạc quan để phát hiện yêu cầu dựa trên bản cũ.

**Hướng trả lời:** thêm `AND version = #{expectedVersion}` và tăng `version = version + 1` trong cùng UPDATE; bảo đảm các đường ghi liên quan tuân thủ chính sách phiên bản.

### Bài 2 — Diễn giải số 0

UPDATE có điều kiện tenant, ID và version trả 0. Có đủ cơ sở để thông báo chắc chắn “người dùng khác vừa sửa tài liệu” không?

**Hướng trả lời:** không. Bản ghi có thể không tồn tại, tenant không khớp hoặc version sai vì nhiều nguyên nhân. Phản hồi phải phản ánh mức thông tin thực sự biết.

### Bài 3 — Phân tích batch

Hai lệnh yêu cầu mỗi lệnh đúng một dòng, counts lần lượt là 2 và 0. Tổng là 2. Có đạt hợp đồng không?

**Hướng trả lời:** không. Phải kiểm tra từng count; một lệnh tác động quá rộng và một lệnh không thỏa điều kiện.

### Bài 4 — Phân biệt thực thi và hoàn tất

UPDATE trả 1 nhưng commit gặp lỗi kết nối. Vì sao không nên trả thành công chỉ vì đã thấy con số 1?

**Hướng trả lời:** số dòng mô tả bước thực thi, chưa xác nhận kết quả hoàn tất giao dịch. Cần xử lý trạng thái commit theo cơ chế giao dịch và chính sách xác minh của ứng dụng.

## 16. Điểm cần ghi nhớ

Số hàng bị ảnh hưởng là một tín hiệu của câu lệnh, không phải lời giải thích tự động cho mọi thất bại nghiệp vụ. Muốn phát hiện xung đột, SQL phải chứa đúng tiền điều kiện và tầng gọi phải diễn giải kết quả theo hợp đồng.

Hãy nối bốn yếu tố: **điều kiện WHERE, số dòng mong đợi, thời điểm thực thi và ranh giới commit/rollback**. Với khóa lạc quan, so sánh và tăng version trong cùng câu lệnh giúp ngăn việc ghi đè dựa trên dữ liệu cũ khi những đường ghi cùng tuân thủ chính sách đó.
