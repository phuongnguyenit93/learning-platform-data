# Giới hạn kết quả tại câu lệnh SQL

Khi một màn hình hoặc tác vụ chỉ cần một số lượng bản ghi hữu hạn, giới hạn nên xuất hiện ngay trong câu SQL gửi đến cơ sở dữ liệu. Việc lấy toàn bộ kết quả bằng MyBatis rồi cắt danh sách trong Java vẫn trả giá bằng thời gian truy vấn, truyền dữ liệu, ánh xạ đối tượng và bộ nhớ cho phần không sử dụng.

Giới hạn tại SQL giúp cơ sở dữ liệu biết rõ số dòng đầu ra cần cung cấp và có cơ hội chọn kế hoạch thực thi phù hợp. Tuy nhiên, giới hạn số dòng trả về không đồng nghĩa mọi truy vấn đều chỉ đọc đúng số dòng đó hoặc luôn hoàn thành nhanh; bộ lọc, sắp xếp, JOIN và index vẫn quyết định khối lượng xử lý.

## 1. Lỗi phổ biến: giới hạn sau khi đã tải dữ liệu

Ví dụ cần hiển thị 50 sản phẩm gần nhất:

```java
List<ProductSummary> all = mapper.findAllActiveProducts();
List<ProductSummary> first50 = all.subList(0, Math.min(50, all.size()));
```

Nếu mapper trả 500.000 dòng, MyBatis đã phải nhận và ánh xạ toàn bộ danh sách trước khi `subList` chạy. Danh sách con còn có thể giữ tham chiếu đến cấu trúc danh sách gốc, làm phần dữ liệu lớn tiếp tục được giữ trong bộ nhớ.

Mẫu sau cũng có cùng vấn đề nếu `findAllActiveProducts()` đã trả về một `List` đầy đủ:

```java
mapper.findAllActiveProducts().stream().limit(50).toList();
```

Cách thích hợp là để SQL chỉ trả số dòng cần thiết:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

SQL trên dùng cú pháp phù hợp với PostgreSQL; các hệ quản trị khác có thể dùng cú pháp giới hạn khác.

## 2. Điều gì được giảm khi giới hạn ở SQL?

| Khía cạnh | Lợi ích có thể đạt |
|---|---|
| Dữ liệu truyền về ứng dụng | Ít dòng và ít byte hơn nếu projection phù hợp |
| Ánh xạ MyBatis | Ít đối tượng kết quả cần tạo |
| Bộ nhớ ứng dụng | Danh sách trả về có kích thước được kiểm soát hơn |
| Chi phí xử lý tiếp | Ít phần tử cần chuyển đổi, serialize hoặc hiển thị |
| Kế hoạch truy vấn | Cơ sở dữ liệu có thể tận dụng top-N, index và dừng sớm khi phù hợp |

Nhưng `LIMIT 50` không bảo đảm cơ sở dữ liệu chỉ đọc 50 dòng. Nếu phải tìm trong hàng triệu dòng, JOIN nhiều bảng hoặc sắp xếp một tập lớn không có index phù hợp, phần xử lý phía máy chủ vẫn có thể đáng kể.

Do đó, có hai mục tiêu riêng:

1. Kiểm soát lượng dữ liệu trả về và tài nguyên ứng dụng.
2. Tối ưu lượng công việc mà cơ sở dữ liệu phải thực hiện.

Giới hạn SQL giải quyết trực tiếp mục tiêu thứ nhất và có thể hỗ trợ mục tiêu thứ hai, nhưng không thay thế việc xem kế hoạch thực thi.

## 3. Luôn xác định thứ tự khi lấy một phần kết quả

Câu lệnh:

```sql
SELECT id, name FROM product LIMIT 50;
```

không biểu đạt “50 sản phẩm mới nhất”, “50 sản phẩm có ID nhỏ nhất” hoặc bất kỳ thứ tự nghiệp vụ nào. Nếu không có `ORDER BY`, tập dòng được trả có thể thay đổi theo kế hoạch thực thi và trạng thái dữ liệu.

Ngay cả sắp xếp theo một cột không duy nhất cũng chưa đủ ổn định:

```sql
ORDER BY created_at DESC
```

Nhiều bản ghi có thể có cùng `created_at`. Nên thêm khóa phân định duy nhất:

```sql
ORDER BY created_at DESC, id DESC
```

Điều này đặc biệt quan trọng với phân trang: nếu thứ tự giữa các dòng bằng nhau không được xác định, một dòng có thể xuất hiện ở nhiều trang hoặc bị bỏ sót khi kế hoạch truy vấn thay đổi.

Thứ tự ổn định không tự tạo snapshot bất biến giữa nhiều lần gọi API. Nếu dữ liệu được thêm hoặc sửa giữa các trang, vẫn cần chọn chiến lược phân trang và yêu cầu nhất quán phù hợp.

## 4. Bind giới hạn như một tham số có kiểu

Mapper interface:

```java
package com.example.catalog.persistence;

import java.util.List;
import com.example.catalog.model.ProductSummary;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductSummary> findRecent(@Param("limit") int limit);
}
```

XML cho PostgreSQL:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="summaryMap"
               type="com.example.catalog.model.ProductSummary">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findRecent" resultMap="summaryMap">
        SELECT id, name, created_at
        FROM product
        WHERE active = TRUE
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit}
    </select>
</mapper>
```

`ProductSummary` là bean có các thuộc tính `id`, `name`, `createdAt` cùng accessor phù hợp. Kiểu thời gian cần khớp schema và TypeHandler mà ứng dụng sử dụng.

Ở đây, `#{limit}` được bind qua JDBC. Không ghép một giá trị request bằng `${limit}` chỉ để viết SQL động:

```xml
<!-- Không dùng nội suy chuỗi cho giới hạn lấy trực tiếp từ đầu vào. -->
LIMIT ${limit}
```

MyBatis không tự thêm giới hạn vào một mapper chỉ vì phương thức trả `List` hoặc tham số có tên `limit`. SQL hoặc thành phần phân trang đã được cấu hình phải thực sự sử dụng tham số đó.

## 5. Kiểm tra giới hạn ở ranh giới service

Một API cần có giới hạn trên do máy chủ quyết định, không chỉ chấp nhận bất kỳ số nào bên gọi gửi lên.

```java
@org.springframework.stereotype.Service
public class ProductQueryService {
    private static final int DEFAULT_LIMIT = 50;
    private static final int MAX_LIMIT = 200;

    private final ProductMapper mapper;

    public ProductQueryService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    public List<ProductSummary> recent(Integer requestedLimit) {
        int limit = requestedLimit == null ? DEFAULT_LIMIT : requestedLimit;
        if (limit < 1 || limit > MAX_LIMIT) {
            throw new IllegalArgumentException(
                "limit phải nằm trong khoảng 1 đến " + MAX_LIMIT
            );
        }
        return mapper.findRecent(limit);
    }
}
```

Các import được bổ sung theo package dự án. Giá trị 50 và 200 là lựa chọn minh họa cho hợp đồng API, không phải mức tối ưu chung.

Cần thống nhất chính sách với bên gọi: từ chối giá trị vượt mức hoặc giảm về mức tối đa. Ví dụ dùng cách từ chối để không âm thầm thay đổi yêu cầu.

Phải kiểm tra cả số âm, số 0 và trường hợp không truyền. Hành vi của SQL với giới hạn không hợp lệ có thể khác nhau giữa các hệ quản trị; service không nên dùng các khác biệt đó làm hợp đồng API.

Các đường gọi nội bộ cũng cần tuân thủ giới hạn nếu mục tiêu là bảo vệ tài nguyên cho toàn bộ ứng dụng. Một controller có validation không ngăn một batch job gọi thẳng mapper với giới hạn rất lớn.

## 6. Chọn cú pháp theo hệ quản trị

Các mẫu sau minh họa cách giới hạn số dòng; cần kiểm tra cú pháp và khả năng bind theo phiên bản cơ sở dữ liệu/driver mà dự án dùng.

| Hệ quản trị hoặc kiểu cú pháp | Mẫu thông dụng |
|---|---|
| PostgreSQL | `ORDER BY ... LIMIT #{limit}` |
| MySQL | `ORDER BY ... LIMIT #{limit}` |
| SQL Server | `SELECT TOP (#{limit}) ... ORDER BY ...` |
| SQL Server với offset/fetch | `ORDER BY ... OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY` |
| Oracle có hỗ trợ row-limiting clause | `ORDER BY ... FETCH FIRST #{limit} ROWS ONLY` |

Không thêm `LIMIT` vào mọi SQL rồi coi đó là cú pháp MyBatis. MyBatis ánh xạ và thực thi SQL; nó không mặc định chuyển cú pháp giới hạn của một hệ quản trị thành cú pháp của hệ khác.

Nếu dự án hỗ trợ nhiều hệ quản trị, có thể dùng statement theo `databaseId` hoặc một giải pháp dialect được thiết kế rõ ràng. Cần kiểm thử trên các hệ quản trị được tuyên bố hỗ trợ, không chỉ trên một cơ sở dữ liệu nhúng.

Các biến thể như `WITH TIES` có thể trả thêm những dòng bằng nhau tại ranh giới sắp xếp. Nếu hợp đồng yêu cầu không quá N dòng, đừng dùng một biến thể có thể vượt N mà không điều chỉnh kỳ vọng.

## 7. SQL giới hạn khác với RowBounds, fetchSize và maxRows

| Cơ chế | Vai trò chính | Có thể coi là giới hạn trực tiếp trong SQL không? |
|---|---|---|
| `LIMIT`, `TOP`, `FETCH FIRST/NEXT` | Giới hạn theo ngữ nghĩa SQL phía cơ sở dữ liệu | Có |
| `RowBounds` nguyên bản | Offset/limit ở tầng xử lý kết quả MyBatis | Không tự viết lại SQL thành phân trang vật lý |
| `fetchSize` | Gợi ý driver về cách lấy dữ liệu theo đợt | Không |
| `Statement.setMaxRows()` | API JDBC giới hạn kết quả theo khả năng driver | Không đồng nghĩa cơ chế tối ưu của một SQL có row limit |
| Cắt `List` trong Java | Giảm phần dữ liệu dùng sau khi đã tạo list | Không |

### 7.1. RowBounds không mặc định thêm LIMIT

```java
sqlSession.selectList(
    "com.example.catalog.persistence.ProductMapper.findAllActive",
    null,
    new org.apache.ibatis.session.RowBounds(0, 50)
);
```

Nếu không có plugin viết lại SQL, cơ sở dữ liệu có thể vẫn nhận một câu SELECT không có row-limiting clause. MyBatis xử lý offset/limit khi lấy kết quả, và driver có thể đã buffer nhiều dữ liệu hơn số đối tượng cuối cùng được trả.

Điều này không có nghĩa MyBatis luôn ánh xạ toàn bộ dòng trong mọi trường hợp. Ý chính là SQL phía cơ sở dữ liệu chưa được cung cấp giới hạn, nên không có cùng khả năng tối ưu và kiểm soát với giới hạn tường minh tại SQL.

### 7.2. fetchSize không phải kích thước trang

```xml
<select id="scanProducts" resultMap="summaryMap" fetchSize="100">
    SELECT id, name, created_at FROM product
</select>
```

Cấu hình trên không có nghĩa chỉ trả 100 sản phẩm. Driver có thể dùng fetch size để lấy theo đợt, còn tổng số dòng vẫn phụ thuộc SQL và cách tiêu thụ kết quả.

Có thể kết hợp `fetchSize` với giới hạn SQL khi có lý do, nhưng cần hiểu mỗi cơ chế điều khiển một khía cạnh khác nhau.

## 8. Khi cần trang tiếp theo: offset có giới hạn riêng

Ví dụ PostgreSQL:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset}
```

`LIMIT` kiểm soát số dòng trả về, nhưng offset rất lớn có thể buộc cơ sở dữ liệu xử lý nhiều dòng trước khi đến vị trí cần lấy. Vì vậy, trang 10.000 không có cùng chi phí với trang đầu dù cùng trả 50 dòng.

Ở tầng Java, kiểm tra offset không âm và tránh tràn số khi tính từ chỉ số trang. Nếu dùng phép nhân, hãy dùng kiểu đủ lớn và cơ chế phát hiện tràn phù hợp, thay vì nhân hai `int` rồi mới ép sang `long`.

Không dùng một giới hạn trang lớn để biến API danh sách thành chức năng xuất toàn bộ dữ liệu. Tác vụ xuất có thể cần một quy trình riêng như keyset theo lô hoặc cursor, với chính sách tài nguyên rõ ràng.

## 9. Keyset pagination vẫn cần LIMIT

Với thứ tự `created_at DESC, id DESC`, trang tiếp theo có thể sử dụng khóa của dòng cuối trang trước:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
  AND (
      created_at < #{cursorCreatedAt}
      OR (created_at = #{cursorCreatedAt} AND id < #{cursorId})
  )
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
```

Ở ví dụ, cột sắp xếp được giả định không null. Nếu schema cho phép null, cần định nghĩa thứ tự và điều kiện cursor phù hợp.

Keyset tránh chi phí bỏ qua một offset sâu trong nhiều trường hợp có index phù hợp. `LIMIT` vẫn cần để giới hạn số dòng của từng lần lấy.

Cursor phải chứa đủ thành phần của thứ tự phân định, không chỉ `created_at` nếu timestamp có thể trùng. Nếu cột sắp xếp thay đổi giữa các trang, vẫn cần xét ảnh hưởng đến việc lặp hoặc bỏ sót dữ liệu.

## 10. Dùng N+1 dòng để biết còn trang sau

Nếu chỉ cần `hasNext` thay vì tổng số bản ghi, có thể lấy tối đa `pageSize + 1` dòng:

```text
Người dùng yêu cầu trang 50 dòng
    -> SQL lấy tối đa 51 dòng
    -> Có 51 dòng: hasNext = true, trả 50 dòng đầu
    -> Có không quá 50 dòng: hasNext = false
```

Cách này có thể tránh một truy vấn `COUNT(*)` riêng. Tuy nhiên, cần tính mức tối đa nội bộ cả dòng dư và bảo đảm không tràn số khi cộng.

Một truy vấn count vẫn có chi phí riêng dù truy vấn danh sách có LIMIT. Nếu hệ thống không cần tổng số chính xác, đừng vô tình thêm count cho mọi lần đọc chỉ vì cấu trúc response có một trường total.

## 11. Giới hạn dòng JOIN không đồng nghĩa giới hạn số đối tượng cha

Giả sử mỗi sản phẩm có nhiều biến thể:

```sql
SELECT p.id, p.name, v.id AS variant_id, v.sku
FROM product p
LEFT JOIN product_variant v ON v.product_id = p.id
ORDER BY p.id, v.id
LIMIT 20;
```

SQL giới hạn 20 **dòng kết quả JOIN**, không phải 20 sản phẩm. Nếu một sản phẩm có 20 biến thể, kết quả có thể chỉ chứa một sản phẩm. Nếu ranh giới cắt giữa các dòng con, collection biến thể của sản phẩm cuối còn có thể không đầy đủ.

Khi mục tiêu là lấy N sản phẩm cùng các biến thể, cần giới hạn tập cha trước rồi JOIN, ví dụ PostgreSQL:

```sql
WITH chosen_products AS (
    SELECT id, name, created_at
    FROM product
    WHERE active = TRUE
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
)
SELECT p.id,
       p.name,
       p.created_at,
       v.id AS variant_id,
       v.sku AS variant_sku
FROM chosen_products p
LEFT JOIN product_variant v ON v.product_id = p.id
ORDER BY p.created_at DESC, p.id DESC, v.id ASC;
```

Result map cần có khóa định danh cha/con đúng để MyBatis gộp các dòng thành object graph mong muốn.

Tuy nhiên, giới hạn N cha vẫn có thể trả nhiều dòng con. Nếu mỗi cha có collection rất lớn, cần một hợp đồng khác cho dữ liệu con hoặc truy vấn riêng có giới hạn. Giới hạn parent không phải giới hạn tuyệt đối tổng số dòng và số byte.

## 12. Giới hạn sau GROUP BY không loại bỏ chi phí tổng hợp

Ví dụ:

```sql
SELECT category_id, COUNT(*) AS product_count
FROM product
GROUP BY category_id
ORDER BY product_count DESC, category_id ASC
LIMIT 10;
```

Cơ sở dữ liệu vẫn có thể cần xử lý lượng lớn dữ liệu để tính tổng hợp và xếp hạng trước khi biết 10 nhóm đầu. LIMIT giảm số nhóm trả về, không đảm bảo chỉ đọc dữ liệu của 10 nhóm.

Tương tự, `DISTINCT`, window function và phép sắp xếp phức tạp có thể tạo công việc đáng kể trước khi áp dụng row limit theo kế hoạch thực thi.

Hãy xem kế hoạch trên dữ liệu gần thực tế, đặc biệt khi bộ lọc có độ chọn lọc thấp hoặc thứ tự không được index hỗ trợ.

## 13. Giới hạn dòng cần đi cùng projection hợp lý

Câu lệnh:

```sql
SELECT * FROM document ORDER BY id LIMIT 50;
```

vẫn có thể trả nhiều dữ liệu nếu mỗi hàng chứa một BLOB, nội dung văn bản lớn hoặc nhiều cột không sử dụng.

Một màn hình danh sách nên chọn các cột tóm tắt:

```sql
SELECT id, title, updated_at
FROM document
ORDER BY updated_at DESC, id DESC
LIMIT #{limit};
```

Khi cần nội dung đầy đủ, có thể lấy bằng một truy vấn chi tiết riêng. Giới hạn số dòng và giới hạn kích thước từng dòng là hai phần của cùng mục tiêu kiểm soát payload.

Nếu result map có nested select, N dòng cha còn có thể phát sinh thêm các truy vấn con. LIMIT của câu cha không tự giới hạn số SQL phụ. Cần đo số truy vấn và xem lại chiến lược ánh xạ khi xuất hiện N+1.

## 14. Kiểm thử giới hạn tại đúng tầng

Một bộ kiểm thử có ý nghĩa nên bao gồm:

| Ca kiểm tra | Điều cần xác minh |
|---|---|
| Dữ liệu nhiều hơn giới hạn | Số dòng trả không vượt mức đã yêu cầu |
| Dữ liệu ít hơn giới hạn | Trả đủ dữ liệu thực tế, không giả định luôn có N dòng |
| Nhiều bản ghi trùng cột sắp xếp | Thứ tự được phân định ổn định bằng khóa bổ sung |
| Limit ngoài phạm vi | Service từ chối hoặc áp dụng đúng chính sách cap |
| Các dialect được hỗ trợ | Cú pháp, binding và kết quả chạy được trên DB tương ứng |
| JOIN có collection | Không cắt sai tập đối tượng cha/con theo hợp đồng |
| Phân trang sâu hoặc keyset | Chi phí và tính đúng đắn đáp ứng yêu cầu |

Cần quan sát SQL thực tế gửi qua JDBC để xác nhận row limit có trong câu lệnh. Một assertion `list.size() <= 50` chưa chứng minh giới hạn nằm ở SQL; nó cũng có thể đúng vì dữ liệu đã bị cắt ở Java hoặc RowBounds.

Với cache MyBatis, dùng dữ liệu/session được kiểm soát để không nhầm một cache hit thành phép đo truy vấn mới. Khi đánh giá hiệu năng, đo riêng truy vấn và các phần xử lý sau truy vấn.

## 15. Cách áp dụng nhất quán

Đối với các API trả danh sách hữu hạn, hãy khai báo giới hạn ngay trong SQL hoặc dùng một cơ chế phân trang đã được kiểm chứng là viết lại SQL đúng. Bind kích thước bằng tham số, kiểm tra mức tối đa ở ranh giới ứng dụng và xác định `ORDER BY` phù hợp.

Sau đó, xem giới hạn đang áp dụng lên đơn vị nào: dòng SQL, nhóm tổng hợp hay đối tượng cha sau ánh xạ. Khi đơn vị đó khớp với hợp đồng nghiệp vụ, giới hạn SQL mới thực sự kiểm soát đúng lượng dữ liệu mà ứng dụng cần xử lý.