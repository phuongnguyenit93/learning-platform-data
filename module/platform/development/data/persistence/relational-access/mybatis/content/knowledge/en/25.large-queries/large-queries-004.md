# RowBounds và khác biệt với phân trang tại cơ sở dữ liệu

`RowBounds` là cách MyBatis biểu diễn offset và limit khi xử lý kết quả truy vấn. Trong MyBatis nguyên bản, đối tượng này **không tự sửa SQL** thành `LIMIT`, `OFFSET`, `TOP` hoặc `FETCH`. Cơ sở dữ liệu có thể vẫn nhận một câu SELECT không chứa thông tin phân trang.

Điều đó không có nghĩa MyBatis luôn ánh xạ toàn bộ kết quả thành đối tượng rồi mới cắt danh sách. Với result map đơn giản, MyBatis có thể bỏ qua các dòng đầu trên `ResultSet` và chỉ ánh xạ phần cần trả. Tuy nhiên, chi phí phía cơ sở dữ liệu, driver và việc đi qua offset vẫn khác với phân trang tường minh trong SQL.

## 1. API cơ bản của RowBounds

Ví dụ:

```java
org.apache.ibatis.session.RowBounds bounds =
    new org.apache.ibatis.session.RowBounds(100, 20);
```

Ý nghĩa:

- `offset = 100`: bỏ qua 100 dòng đầu theo kết quả truy vấn.
- `limit = 20`: lấy tối đa 20 kết quả theo cách xử lý phù hợp.

Trong trường hợp kết quả phẳng thông thường, đây là phần bắt đầu từ dòng thứ 101 và kéo dài tối đa 20 dòng.

Một số giá trị API:

| Thành phần | Ý nghĩa |
|---|---|
| `RowBounds.DEFAULT` | Không yêu cầu offset/limit tùy chỉnh |
| `NO_ROW_OFFSET` | Offset bằng 0 |
| `NO_ROW_LIMIT` | Giới hạn mặc định rất lớn, dùng để biểu diễn không giới hạn hữu hạn theo nhu cầu trang |

Constructor nhận các giá trị `int`. Không nên dựa vào constructor để xác thực offset âm, limit không hợp lệ hoặc kích thước trang quá lớn; ứng dụng cần kiểm tra trước.

## 2. Sử dụng với mapper interface

Mapper:

```java
package com.example.catalog.persistence;

import java.util.List;
import com.example.catalog.model.ProductRow;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.session.RowBounds;

public interface ProductMapper {
    List<ProductRow> findActive(@Param("categoryId") long categoryId,
                                RowBounds bounds);
}
```

XML:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="productMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findActive" resultMap="productMap">
        SELECT id, name, created_at
        FROM product
        WHERE category_id = #{categoryId}
        ORDER BY created_at DESC, id DESC
    </select>
</mapper>
```

`ProductRow` là DTO có các thuộc tính và accessor tương ứng. Lời gọi:

```java
List<ProductRow> rows = mapper.findActive(
    7L,
    new org.apache.ibatis.session.RowBounds(100, 20)
);
```

SQL trong XML vẫn không có LIMIT hoặc OFFSET. Sự xuất hiện của `RowBounds` trong chữ ký phương thức không tự làm MyBatis thêm chúng.

`RowBounds` được MyBatis nhận diện như một tham số đặc biệt, không phải tham số nghiệp vụ thông thường. Không mặc định XML có thể dùng `#{offset}` hoặc `#{limit}` chỉ vì mapper nhận một `RowBounds`. Muốn bind các giá trị đó vào SQL, hãy khai báo các tham số SQL tương ứng một cách tường minh.

## 3. Đường thực thi nguyên bản

Với một kết quả phẳng, có thể hình dung:

```mermaid
flowchart TD
    A[Gọi mapper với RowBounds] --> B[Gửi SQL gốc qua JDBC]
    B --> C[Nhận ResultSet]
    C --> D[Di chuyển qua phần offset]
    D --> E[Đọc và ánh xạ tối đa limit kết quả]
    E --> F[Trả List]
```

Khi `ResultSet` là forward-only, việc bỏ qua offset thường cần tiến qua các dòng bằng `next()`. Với result set hỗ trợ cuộn, MyBatis có thể dùng khả năng định vị như `absolute()` để đến vị trí thích hợp.

Nhưng khả năng định vị của JDBC không làm câu SQL trở thành một truy vấn có row-limiting clause. Driver vẫn có cơ chế buffer, fetch và xử lý riêng; một result set có thể cuộn không tự bảo đảm offset sâu là rẻ.

Cần phân biệt ba lớp công việc:

1. Cơ sở dữ liệu tạo kết quả theo SQL nhận được.
2. Driver chuyển hoặc giữ kết quả theo chế độ JDBC.
3. MyBatis quyết định các dòng nào được ánh xạ và trả về.

`RowBounds` nguyên bản tác động chủ yếu ở lớp thứ ba và cách đi qua `ResultSet`.

## 4. So sánh với SQL có LIMIT/OFFSET

Ví dụ PostgreSQL:

```sql
SELECT id, name, created_at
FROM product
WHERE category_id = #{categoryId}
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset}
```

Trong trường hợp này, cơ sở dữ liệu nhận được yêu cầu phân trang. Nó có thể chọn kế hoạch phù hợp với việc chỉ trả một phần kết quả, dù offset sâu hoặc sort phức tạp vẫn có thể tốn nhiều công việc.

| Khía cạnh | RowBounds nguyên bản | Phân trang tường minh trong SQL |
|---|---|---|
| SQL gửi DB | Không tự thêm điều kiện phân trang | Chứa row-limiting clause phù hợp dialect |
| Bỏ qua offset | Qua cơ chế xử lý ResultSet/driver | Được biểu đạt trong truy vấn DB |
| Số đối tượng ánh xạ cuối | Có thể được giới hạn | Có thể được giới hạn |
| Dữ liệu driver có thể buffer | Phụ thuộc driver và toàn bộ SQL gốc | Kết quả SQL đã được giới hạn |
| Cơ hội tối ưu theo số dòng yêu cầu | DB không thấy giới hạn chỉ từ RowBounds | DB thấy giới hạn trong SQL |
| Tính phụ thuộc dialect của SQL | Không cần viết cú pháp limit riêng trong XML | Cần cú pháp phù hợp DB hoặc cơ chế viết lại đã kiểm chứng |

Không nên dùng bảng này để suy ra SQL phân trang luôn chỉ đọc đúng `limit` dòng. DB vẫn có thể phải lọc, JOIN, sắp xếp hoặc bỏ qua nhiều dòng trước khi trả trang.

## 5. RowBounds khác với cắt List trong Java

Ba cách sau không có cùng chi phí:

```java
// A: Tải toàn bộ List rồi mới cắt.
List<ProductRow> all = mapper.findAllActive(categoryId);
List<ProductRow> page = all.subList(offset,
    Math.min(offset + limit, all.size()));
```

```java
// B: RowBounds nguyên bản.
List<ProductRow> page = mapper.findActive(
    categoryId,
    new org.apache.ibatis.session.RowBounds(offset, limit)
);
```

```java
// C: SQL có LIMIT/OFFSET qua tham số mapper.
List<ProductRow> page = mapper.findActivePage(categoryId, offset, limit);
```

Cách A đã tạo danh sách đầy đủ và còn phải xử lý kiểm tra chỉ số, tràn số hoặc offset vượt kích thước thực tế. Cách B có thể tránh ánh xạ phần không cần, nhưng SQL phía DB vẫn chưa được giới hạn. Cách C biểu đạt phân trang tại cơ sở dữ liệu.

Đây là lý do mô tả `RowBounds` là “luôn tải toàn bộ rồi subList” không chính xác. Điểm hạn chế cần nêu đúng là nó không tự tạo phân trang vật lý ở SQL và còn phụ thuộc hành vi ResultSet/driver.

## 6. fetchSize không thay thế được giới hạn SQL

Ví dụ:

```xml
<select id="findActive" resultMap="productMap" fetchSize="100">
    SELECT id, name, created_at
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY created_at DESC, id DESC
</select>
```

`fetchSize=100` là gợi ý về cách driver lấy kết quả theo đợt, không có nghĩa tổng kết quả chỉ gồm 100 dòng.

Kết hợp `RowBounds(1000, 20)` với fetch size 100 không bảo đảm chỉ truyền 20 dòng qua mạng. Driver có thể prefetch, buffer nhiều dòng hoặc yêu cầu chế độ cursor riêng. Trong một cấu hình streaming phù hợp, việc dừng tiêu thụ sớm có thể tránh đọc phần đuôi; trong một cấu hình buffer đầy đủ, dữ liệu có thể đã được nạp nhiều hơn.

Không có một kết luận chung “RowBounds luôn truyền toàn bộ dữ liệu” cho mọi driver, nhưng cũng không được giả định nó giới hạn dữ liệu truyền như SQL LIMIT. Phải đo và kiểm thử trên driver cùng cấu hình thực tế.

## 7. Offset sâu vẫn là vấn đề

So sánh:

```text
RowBounds(offset = 0, limit = 20)
RowBounds(offset = 1_000_000, limit = 20)
```

Với kết quả forward-only, trường hợp thứ hai có thể phải đi qua một triệu dòng trước khi bắt đầu ánh xạ trang cần trả. Số đối tượng cuối cùng vẫn chỉ là 20, nhưng thời gian, dữ liệu đã fetch và tài nguyên connection có thể rất lớn.

Phân trang OFFSET trong SQL cũng có thể đắt ở trang sâu, vì DB cần xác định hoặc bỏ qua phần trước đó. Chuyển RowBounds sang LIMIT/OFFSET là một cải thiện về việc biểu đạt truy vấn, không phải giải pháp cho mọi dạng phân trang sâu.

Với luồng duyệt tuần tự lớn, có thể cân nhắc keyset pagination theo một thứ tự có index phù hợp:

```sql
SELECT id, name, created_at
FROM product
WHERE category_id = #{categoryId}
  AND id > #{lastId}
ORDER BY id ASC
LIMIT #{limit}
```

Ví dụ keyset dùng ID tăng dần và cú pháp LIMIT; cần kiểm tra nó có đáp ứng thứ tự nghiệp vụ thực tế không. Nếu thứ tự gồm nhiều cột, cursor cũng cần đủ thông tin phân định.

## 8. ORDER BY là yêu cầu của cả hai cách

RowBounds không tạo một thứ tự mặc định. SQL sau vẫn không có nghĩa trang ổn định:

```sql
SELECT id, name FROM product WHERE category_id = #{categoryId}
```

Nên định nghĩa thứ tự rõ ràng và có khóa phân định duy nhất:

```sql
ORDER BY created_at DESC, id DESC
```

Nếu chỉ dùng `created_at`, các dòng cùng thời điểm có thể đổi chỗ tương đối. Khi phân trang, điều đó có thể tạo kết quả lặp hoặc thiếu giữa các lần đọc.

Một ORDER BY ổn định cũng không ngăn dữ liệu mới chen vào hoặc dữ liệu cũ bị sửa giữa hai trang. Chọn RowBounds, offset SQL hay keyset phải đi cùng yêu cầu về tính nhất quán của luồng duyệt.

## 9. Khi plugin biến RowBounds thành phân trang SQL

Một interceptor phân trang có thể nhận RowBounds, xác định dialect và viết lại SQL trước khi thực thi. Khi đó, cùng lời gọi Java có thể tạo SQL có LIMIT/OFFSET hoặc cú pháp tương đương.

Đây là hành vi của plugin, không phải cam kết mặc định của RowBounds.

Cần kiểm tra:

- Plugin có thật sự được đăng ký vào factory đang dùng không?
- Dialect được xác định đúng không?
- SQL thực tế có row limit không?
- Offset/limit có bị áp dụng lần nữa ở tầng ResultSet không?
- Cache key có phản ánh đúng trang sau khi viết lại không?
- Plugin có chạy thêm COUNT hoặc SQL phụ nào không?

Một plugin viết lại SQL nhưng vẫn để executor bỏ offset thêm lần nữa có thể trả trang sai hoặc rỗng. Việc sửa SQL và trạng thái RowBounds/cache phải được thực hiện đồng bộ theo thiết kế của plugin.

Không kết hợp hai plugin phân trang hoặc vừa có LIMIT trong XML vừa có cơ chế viết lại mà chưa biết chúng phối hợp thế nào. Phân trang hai lần có thể tạo câu SQL không hợp lệ hoặc thay đổi ý nghĩa.

## 10. RowBounds tham gia khóa cache

MyBatis có thể đưa offset và limit vào khóa cache cùng mapped statement, SQL và tham số. Vì vậy:

```java
mapper.findActive(7L, new RowBounds(0, 20));
mapper.findActive(7L, new RowBounds(20, 20));
```

là hai yêu cầu trang khác nhau, không nên dùng cùng mục cache chỉ vì SQL gốc giống nhau.

Điều này không làm RowBounds tự phân trang ở DB. Nó chỉ giúp phân biệt kết quả cache theo yêu cầu.

Khi đo số SQL hoặc thời gian, một lần đọc trang đã cache có thể không truy cập DB. Hãy kiểm soát local cache và cache cấp hai để không kết luận nhầm rằng RowBounds rất nhanh trên một trang sâu vốn đã được cache.

Plugin phân trang cũng phải bảo đảm khóa cache phù hợp với SQL/giới hạn đã sửa. Lỗi ở tầng này có thể làm hai trang nhận cùng dữ liệu dù SQL viết lại nhìn đúng trong một lần chạy riêng.

## 11. Cẩn thận với result map có collection và JOIN

Giả sử một câu JOIN trả nhiều dòng cho một sản phẩm vì mỗi sản phẩm có nhiều biến thể. Offset vật lý có thể bắt đầu ở giữa nhóm dòng của một sản phẩm; limit hoặc việc dừng xử lý có thể không còn tương ứng đơn giản với “N sản phẩm đầy đủ”.

MyBatis có logic riêng cho nested result maps, và các tùy chọn an toàn liên quan có thể từ chối RowBounds không mặc định trong những tình huống này. Không nên chỉ tắt kiểm tra để bỏ exception rồi coi dữ liệu collection đã đúng.

Cần xác định đơn vị phân trang:

| Đơn vị mong muốn | Hướng thiết kế |
|---|---|
| N dòng phẳng | Giới hạn trên câu SQL phẳng tương ứng |
| N đối tượng cha có đầy đủ con | Giới hạn tập cha trước, sau đó JOIN hoặc đọc con theo tập khóa |
| N phần tử con của một cha | Truy vấn/phân trang tập con riêng |

Một result map có `<id>` đúng giúp MyBatis nhận diện đối tượng, nhưng không tự sửa một truy vấn phân trang cắt sai ranh giới dữ liệu.

Ngay cả SQL LIMIT vật lý đặt trực tiếp lên JOIN cũng có thể gặp vấn đề tương tự. Cần sửa cấu trúc truy vấn, không chỉ đổi API truyền offset/limit.

## 12. Chuyển sang phân trang SQL tường minh

Định nghĩa mapper có tên rõ ràng:

```java
List<ProductRow> findActivePage(
    @org.apache.ibatis.annotations.Param("categoryId") long categoryId,
    @org.apache.ibatis.annotations.Param("offset") long offset,
    @org.apache.ibatis.annotations.Param("limit") int limit
);
```

SQL PostgreSQL:

```xml
<select id="findActivePage" resultMap="productMap">
    SELECT id, name, created_at
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
    OFFSET #{offset}
</select>
```

Không cần truyền thêm RowBounds cho phương thức này chỉ để lặp lại phân trang đã có trong SQL.

Service kiểm tra offset không âm và limit trong phạm vi cho phép. Nếu tính offset từ page index, dùng kiểu đủ lớn và phát hiện tràn số. RowBounds chỉ nhận `int`; đừng ép một offset `long` vượt phạm vi về `int` rồi kỳ vọng nó giữ nguyên giá trị.

Đặt tên phương thức khác nhau giữa truy vấn không phân trang và truy vấn phân trang giúp XML dễ đối chiếu. Tránh dựa vào overload Java để tạo nhiều mapped statement cùng ID mà không có chiến lược rõ ràng.

## 13. RowBounds không tự trả tổng số bản ghi

Một phương thức trả `List<ProductRow>` cùng RowBounds không tự biết tổng số dòng phù hợp. Nó cũng không tự chạy `COUNT(*)` để tạo page metadata.

Nếu API cần total, cần truy vấn count thích hợp hoặc một cơ chế phân trang đã được thiết kế để cung cấp nó. Câu count có thể tốn chi phí đáng kể và phải cùng điều kiện lọc với truy vấn danh sách theo đúng yêu cầu.

Nếu chỉ cần biết còn trang sau, một lựa chọn là lấy `pageSize + 1` dòng qua SQL đã giới hạn rồi loại dòng dư. Không cần total trong mọi API danh sách.

Với `limit=0`, đừng mặc định MyBatis sẽ bỏ qua hoàn toàn bước truy vấn cơ sở dữ liệu. Nếu hợp đồng ứng dụng muốn trả danh sách rỗng mà không truy cập DB, hãy xử lý điều đó rõ ràng trước khi gọi mapper.

## 14. Kiểm chứng khác biệt bằng tích hợp JDBC

Một phép thử có ý nghĩa cần dữ liệu nhiều hơn trang cần đọc và số đo tại JDBC:

1. Chạy một mapper có RowBounds nguyên bản, không có plugin phân trang.
2. Ghi nhận SQL thực tế và số đối tượng trả về.
3. Chạy mapper tương đương có LIMIT/OFFSET tường minh.
4. So sánh SQL, thời gian, dữ liệu fetch và bộ nhớ với cùng điều kiện.
5. Lặp lại ở offset nhỏ và offset sâu nếu đó là tình huống ứng dụng gặp.

Không chỉ dùng `list.size() == 20` để kết luận phân trang vật lý đã hoạt động. Cả RowBounds, cắt list và SQL LIMIT đều có thể tạo một list 20 phần tử.

Các yếu tố cần cố định hoặc ghi lại:

```text
Hệ quản trị và driver
Chế độ fetch/buffer
ResultSet type
Plugin đã đăng ký
localCacheScope và cache cấp hai
Số dòng dữ liệu và độ chọn lọc bộ lọc
ORDER BY và index
Offset/limit
```

Khi đo, tránh cache hit làm mất truy vấn cần quan sát. Với Spring, cũng cần biết các lời gọi có cùng session giao dịch hay không, vì local cache có thể làm thay đổi số SQL.

## 15. Chọn cách dùng theo mục tiêu

| Mục tiêu | Lựa chọn cần xem xét |
|---|---|
| API danh sách với trang hữu hạn | SQL phân trang phù hợp dialect hoặc plugin đã kiểm chứng |
| API tiện ích đã có plugin viết lại RowBounds | Có thể dùng RowBounds theo hợp đồng plugin và quan sát SQL thực tế |
| Tập nhỏ, có giới hạn nguồn dữ liệu rõ ràng | RowBounds nguyên bản có thể đủ, nhưng vẫn hiểu chi phí và phạm vi |
| Duyệt tuần tự rất nhiều trang | Keyset hoặc cách chia lô phù hợp |
| Xử lý toàn bộ kết quả mà không giữ List lớn | Cursor/ResultHandler cùng vòng đời tài nguyên và driver được cấu hình đúng |

RowBounds là một thông tin offset/limit cho MyBatis, không phải lời bảo đảm rằng cơ sở dữ liệu đã thực hiện phân trang. Muốn đánh giá đúng, hãy nhìn SQL gửi xuống DB, cách driver cung cấp ResultSet và đơn vị dữ liệu được mapper trả về. Khi các lớp đó khớp với hợp đồng ứng dụng, việc lựa chọn phân trang mới có thể dự đoán được cả kết quả lẫn chi phí.