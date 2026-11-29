# Kiểm soát chi phí đếm tổng số kết quả

Một API chỉ trả 50 dòng vẫn có thể chạy chậm vì truy vấn đếm tổng số phải xét một tập dữ liệu rất lớn. Trong nhiều màn hình phân trang, câu `COUNT(*)` là một truy vấn riêng với kế hoạch và chi phí riêng; giới hạn của truy vấn danh sách không tự làm truy vấn đếm trở nên rẻ.

Kiểm soát chi phí đếm bắt đầu từ yêu cầu sản phẩm: cần tổng số chính xác, chỉ cần biết còn trang sau, hay chấp nhận một con số ước lượng? Sau đó mới chọn SQL, cache và cách tổ chức lời gọi MyBatis phù hợp.

## 1. Phân biệt ba loại thông tin

| Thông tin cần trả | Câu hỏi thực sự | Cách tính có thể dùng |
|---|---|---|
| Tổng số chính xác | Có bao nhiêu kết quả theo đúng bộ lọc và đơn vị đã định nghĩa? | Truy vấn count chính xác hoặc một nguồn đếm được duy trì đúng |
| `hasNext` | Có ít nhất một kết quả nữa sau trang hiện tại không? | Lấy thêm một dòng |
| Tổng số ước lượng | Quy mô gần đúng của tập dữ liệu là bao nhiêu? | Thống kê hoặc cơ chế ước lượng phù hợp |

Không dùng một số ước lượng rồi đặt vào trường API được hiểu là chính xác mà không giải thích. Cũng không chạy count chính xác chỉ vì DTO phân trang có sẵn trường `total`, trong khi giao diện thực tế chỉ cần nút “Tải thêm”.

Một count trả về nhanh nhờ cache vẫn có thể là count cũ. Tốc độ và tính chính xác theo thời điểm là hai tiêu chí riêng.

## 2. Vì sao trang nhỏ nhưng COUNT có thể lớn?

Truy vấn danh sách:

```sql
SELECT id, name, created_at
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

Truy vấn tổng:

```sql
SELECT COUNT(*)
FROM product
WHERE active = TRUE;
```

Với kế hoạch và index phù hợp, truy vấn đầu có thể tìm được 50 dòng rồi dừng sớm. Truy vấn thứ hai cần xác định tổng số dòng thỏa điều kiện theo ngữ nghĩa của cơ sở dữ liệu; nó không được dừng chỉ vì đã đếm được 50.

Chi phí có thể chịu ảnh hưởng bởi:

- Số dòng và độ chọn lọc của bộ lọc.
- Index và khả năng thực hiện count qua index.
- Điều kiện JOIN hoặc kiểm tra tồn tại.
- `DISTINCT`, `GROUP BY`, window function và subquery.
- Cơ chế visibility/isolation của cơ sở dữ liệu.
- Tần suất gọi và số yêu cầu count đồng thời.

Không có quy tắc chung rằng `COUNT(*)` luôn là phép đọc metadata tức thời. Cũng không có một thay đổi tên biểu thức count bảo đảm mọi hệ quản trị sẽ nhanh hơn.

## 3. Xác định đơn vị được đếm trước khi tối ưu

“Tổng kết quả” có thể là:

```text
Số dòng SQL
Số sản phẩm duy nhất
Số đơn hàng
Số nhóm theo danh mục
Số đối tượng cha sau resultMap
Số kết quả còn lại sau một cursor phân trang
```

Các đơn vị này không luôn giống nhau.

Ví dụ một sản phẩm có ba tag. Truy vấn JOIN sản phẩm với tag có thể trả ba dòng cho cùng một sản phẩm. Nếu giao diện hiển thị một sản phẩm, count ba dòng JOIN là sai về nghiệp vụ dù SQL chạy đúng.

Hãy mô tả rõ tổng số là tổng trước phân trang hay tổng còn lại sau cursor. Với keyset pagination, việc thêm điều kiện `id > lastId` vào count sẽ tạo số còn lại sau cursor, không phải tổng toàn bộ bộ lọc gốc.

## 4. Dùng chung điều kiện lọc giữa SELECT và COUNT

Mapper interface:

```java
public interface ProductSearchMapper {
    List<ProductSummary> findPage(
        @org.apache.ibatis.annotations.Param("filter") ProductFilter filter,
        @org.apache.ibatis.annotations.Param("offset") long offset,
        @org.apache.ibatis.annotations.Param("limit") int limit
    );

    long countExact(
        @org.apache.ibatis.annotations.Param("filter") ProductFilter filter
    );
}
```

`ProductFilter` trong ví dụ có các thuộc tính `categoryId` và `minPrice` với accessor thích hợp. `ProductSummary` ánh xạ các cột được chọn. SQL dùng cú pháp LIMIT phù hợp PostgreSQL:

```xml
<mapper namespace="com.example.search.ProductSearchMapper">
    <sql id="productConditions">
        <where>
            p.active = TRUE
            <if test="filter.categoryId != null">
                AND p.category_id = #{filter.categoryId}
            </if>
            <if test="filter.minPrice != null">
                AND p.price &gt;= #{filter.minPrice}
            </if>
        </where>
    </sql>

    <select id="findPage"
            resultType="com.example.search.ProductSummary">
        SELECT p.id, p.name, p.price
        FROM product p
        <include refid="productConditions"/>
        ORDER BY p.created_at DESC, p.id DESC
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countExact" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM product p
        <include refid="productConditions"/>
    </select>
</mapper>
```

Ứng dụng cần bảo đảm `filter` không null hoặc có chính sách xử lý null rõ ràng. Fragment dùng cùng alias `p` trong cả hai truy vấn.

Tái sử dụng phần điều kiện giúp giảm nguy cơ count thiếu một bộ lọc. Trong hệ thống thật, các điều kiện tenant, soft-delete, quyền nhìn dữ liệu và trạng thái nghiệp vụ cũng phải được áp dụng thống nhất.

Không tái sử dụng cả ORDER BY, LIMIT và OFFSET chỉ vì muốn SQL giống nhau. Truy vấn tổng thường cần cùng tập lọc, nhưng không cần cách trình bày trang.

## 5. Hiểu đúng COUNT(*) và COUNT(column)

| Biểu thức | Ý nghĩa cơ bản |
|---|---|
| `COUNT(*)` | Đếm số dòng trong tập đang xét |
| `COUNT(column)` | Đếm các dòng có giá trị column không null |
| `COUNT(DISTINCT column)` | Đếm số giá trị khác nhau không null của column |

Nếu `id` là khóa chính không null, `COUNT(id)` có thể cho cùng kết quả với `COUNT(*)`. Điều đó không chứng minh nó luôn nhanh hơn.

Đổi sang một cột có thể null chỉ để “tối ưu” có thể làm count nhỏ hơn số kết quả thật. Chọn biểu thức trước hết theo ngữ nghĩa, sau đó đo kế hoạch trên DB mục tiêu.

Kiểu trả về Java cũng cần đủ lớn cho số liệu. Dùng `long` thay vì `int` cho các tổng có thể lớn, đồng thời kiểm tra kiểu và giới hạn mà hàm count của hệ quản trị trả về. Một kiểu Java lớn không tự thay đổi giới hạn tính toán bên trong SQL của DB.

## 6. Tránh đếm trùng vì JOIN

Ví dụ một sản phẩm có nhiều tag:

```sql
SELECT COUNT(*)
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
WHERE pt.tag_id IN (...);
```

Một sản phẩm khớp nhiều tag có thể được đếm nhiều lần. Nếu mục tiêu là số sản phẩm, có thể cần:

```sql
SELECT COUNT(DISTINCT p.id)
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
WHERE pt.tag_id IN (...);
```

Nhưng `DISTINCT` có thể cần thêm xử lý sort/hash hoặc các cơ chế khác theo kế hoạch. Khi JOIN chỉ nhằm kiểm tra có bản ghi liên quan, có thể biểu đạt bằng `EXISTS`:

```sql
SELECT COUNT(*)
FROM product p
WHERE EXISTS (
    SELECT 1
    FROM product_tag pt
    WHERE pt.product_id = p.id
      AND pt.tag_id = #{tagId}
);
```

Cách viết này tránh nhân dòng ở cấp truy vấn ngoài trong tình huống minh họa. Nó không có lời bảo đảm luôn nhanh hơn mọi JOIN; cần đo trên schema, index và dữ liệu thực tế.

Không bỏ JOIN khỏi count nếu JOIN đó quyết định sản phẩm có được xuất hiện hay không. “Count không cần lấy cột bảng con” không đồng nghĩa “count không cần điều kiện bảng con”.

## 7. GROUP BY và tổng số nhóm

Truy vấn sau trả một count cho mỗi danh mục:

```sql
SELECT category_id, COUNT(*)
FROM product
GROUP BY category_id;
```

Nó không trả một giá trị tổng số nhóm duy nhất. Ánh xạ nguyên truy vấn này vào một mapper `long countExact(...)` có thể không đúng hợp đồng và có thể gây lỗi do nhiều dòng kết quả.

Nếu giao diện phân trang theo nhóm danh mục và cần số nhóm, có thể đếm tập nhóm:

```sql
SELECT COUNT(*)
FROM (
    SELECT category_id
    FROM product
    WHERE active = TRUE
    GROUP BY category_id
) grouped_categories;
```

Nếu có `HAVING`, nó phải được giữ trong phần xác định nhóm được hiển thị. Thay toàn bộ truy vấn bằng `COUNT(*) FROM product` làm mất ý nghĩa đó.

Truy vấn có `UNION`, `DISTINCT` hoặc các biến đổi khác cũng cần xác định tập kết quả trước khi viết count tương đương. Không thay chuỗi `SELECT ...` bằng `SELECT COUNT(*)` một cách cơ học cho mọi SQL.

## 8. Không cần total thì lấy thêm một dòng

Nếu API chỉ cần `hasNext`, có thể lấy `pageSize + 1` dòng:

```java
public record Slice<T>(List<T> items, boolean hasNext) {
}
```

Ví dụ Java có hỗ trợ record:

```java
public Slice<ProductSummary> searchSlice(
        ProductFilter filter, long offset, int pageSize) {
    if (offset < 0 || pageSize < 1 || pageSize > 200) {
        throw new IllegalArgumentException("Phân trang không hợp lệ");
    }

    List<ProductSummary> rows = mapper.findPage(
        filter, offset, pageSize + 1
    );

    boolean hasNext = rows.size() > pageSize;
    List<ProductSummary> items = hasNext
        ? List.copyOf(rows.subList(0, pageSize))
        : List.copyOf(rows);

    return new Slice<>(items, hasNext);
}
```

Giới hạn trên 200 là ví dụ của hợp đồng ứng dụng. Truy vấn SQL cần thực sự áp dụng limit; không tải toàn bộ rồi lấy N+1 ở Java.

Cách này tránh count, nhưng không khắc phục mọi chi phí offset sâu. Nếu luồng duyệt lớn, có thể kết hợp N+1 với keyset pagination.

Trong response không có total, hãy biểu đạt là không cung cấp hoặc không yêu cầu. Không gán `total=0` để đại diện cho “chưa đếm”, vì người dùng có thể hiểu đó là không có kết quả.

## 9. Cho phép yêu cầu total một cách có chủ đích

Một API có thể cho bên gọi chọn `includeTotal`, hoặc có endpoint thống kê riêng. Khi không cần total, không gọi mapper count.

Điều cần thiết kế:

- Total là chính xác hay ước lượng?
- Nó áp dụng cho bộ lọc nào?
- Nó được tính ở thời điểm nào?
- Nếu count thất bại thì toàn bộ response thất bại hay chỉ thiếu total?
- Có giới hạn tần suất hoặc thời gian cho phép không?

Một lựa chọn khác là chỉ đếm ở lần tìm kiếm đầu rồi tái sử dụng theo chính sách. Nhưng sau khi dữ liệu thay đổi, total đó có thể cũ; cần chấp nhận và biểu đạt điều này thay vì coi nó mãi chính xác.

Một trang đầu ngắn hơn kích thước yêu cầu đôi khi cho phép suy ra total từ kết quả, nếu SQL và dữ liệu trong ngữ cảnh đọc đáp ứng điều kiện cần. Không tổng quát hóa thành `total = offset + rows.size()` cho mọi trường hợp: trang rỗng ở offset rất lớn không cho biết tổng thật là bao nhiêu, và thay đổi dữ liệu giữa các lần đọc có thể phá giả định.

## 10. COUNT(*) OVER() không làm chi phí đếm biến mất

Có thể đưa tổng vào cùng truy vấn bằng window function:

```sql
SELECT id,
       name,
       COUNT(*) OVER () AS total_count
FROM product
WHERE active = TRUE
ORDER BY created_at DESC, id DESC
LIMIT #{limit}
OFFSET #{offset};
```

Lợi ích có thể có là giảm một lượt round trip và tính danh sách/tổng trong cùng statement theo ngữ nghĩa truy vấn. Tuy nhiên, cơ sở dữ liệu vẫn phải thực hiện công việc để biết tổng của tập phù hợp. LIMIT cuối không tự làm phần window count chỉ xét N dòng.

Cần xem kế hoạch, latency và bộ nhớ của DB thay vì mặc định “một câu SQL luôn nhanh hơn hai câu”.

Một giới hạn API khác: nếu trang không có dòng nào, không có dòng kết quả để mang `total_count`. Trường hợp offset vượt cuối tập dữ liệu cần chính sách riêng, không mặc định total bằng 0.

## 11. Dữ liệu trang và total có thể lệch theo thời điểm

Giả sử:

```text
Lần 1: COUNT cho kết quả 1.000
Một giao dịch khác chèn hoặc xóa dữ liệu
Lần 2: SELECT lấy trang
```

Total và trang có thể phản ánh hai trạng thái khác nhau.

Đặt hai SELECT vào cùng transaction không tự bảo đảm cùng snapshot trong mọi cơ sở dữ liệu và mọi isolation. Với một số chế độ đọc, mỗi statement có thể quan sát dữ liệu đã commit ở một thời điểm khác.

Cần chọn mức bảo đảm phù hợp:

| Yêu cầu | Điều cần xem xét |
|---|---|
| Giao diện chấp nhận thay đổi nhẹ | Có thể trả total theo thời điểm, tránh hứa snapshot tuyệt đối |
| Cần trang và tổng nhất quán trong một snapshot | Cơ chế transaction/isolation hoặc một statement có ngữ nghĩa phù hợp |
| Total lấy từ cache hoặc tác vụ nền | Ghi rõ mức mới và phạm vi dữ liệu |

Không dùng cache hoặc `@Transactional(readOnly=true)` như một lời bảo đảm chung rằng total và danh sách luôn tương ứng hoàn hảo.

## 12. Cache total cần cùng chính sách invalidation

Tổng số thường chỉ là một số nhỏ, nhưng dữ liệu để tính nó có thể lớn nên dễ tạo động lực cache. Vấn đề chính không phải kích thước giá trị mà là khi nào nó hết đúng.

Khóa cache cần phản ánh đầy đủ bộ lọc, chẳng hạn category, trạng thái, phạm vi tenant và điều kiện thời gian. Hai yêu cầu khác nhau không được chia sẻ một total chỉ vì dùng cùng phương thức mapper.

Cache count cũng cần được vô hiệu hóa khi có thay đổi ảnh hưởng tập kết quả. Nếu update nằm ở namespace khác, datasource khác hoặc dịch vụ khác, cache MyBatis mặc định không tự suy ra mọi phụ thuộc đó.

`useCache=false` giúp count không tham gia cache cấp hai, nhưng không tự tắt local cache của session. Nếu cùng session lặp lại count sau một thay đổi ngoài đường MyBatis của session đó, vẫn cần xét local cache và transaction isolation.

Một TTL giới hạn tuổi cache theo chính sách, không làm total trở thành chính xác ở mọi thời điểm. Hãy mô tả total cached là giá trị có độ trễ nếu đó là điều hệ thống chấp nhận.

## 13. Ước lượng và bộ đếm được duy trì sẵn

Với các màn hình không cần số chính xác tức thời, có thể dùng:

- Thống kê hoặc ước lượng từ hệ quản trị.
- Một bảng tổng hợp được cập nhật theo lịch hoặc theo sự kiện.
- Một bộ đếm được duy trì cùng các thay đổi nghiệp vụ.

Mỗi cách có giới hạn riêng. Thống kê bảng không tự cho count chính xác của một bộ lọc tùy ý. Bảng tổng hợp cần biết đang phản ánh dữ liệu đến thời điểm nào. Bộ đếm ghi đồng bộ có thể tạo cạnh tranh hoặc cần xử lý nhiều loại cập nhật.

Nếu dùng một bộ đếm chính xác được duy trì, phải kiểm tra các đường insert, delete và update làm bản ghi đi vào/ra tập được đếm, kể cả rollback và chạy lại. Một bộ đếm nhanh nhưng mất đồng bộ là một lỗi dữ liệu, không chỉ một tối ưu hiệu năng chưa hoàn hảo.

Trên giao diện, nên phân biệt “khoảng N kết quả” hoặc “tổng được cập nhật lúc ...” với tổng chính xác tại thời điểm truy vấn.

## 14. Kiểm tra SQL count mà plugin thực sự tạo

Nếu ứng dụng dùng plugin phân trang, plugin có thể tự sinh count. Cần quan sát SQL cuối cùng thay vì chỉ xem XML truy vấn danh sách.

Những tình huống cần kiểm tra:

- JOIN làm nhân dòng.
- `DISTINCT` hoặc `GROUP BY`.
- Điều kiện quyền truy cập, tenant và soft-delete.
- Subquery có ORDER BY/LIMIT mang ý nghĩa riêng.
- `UNION` và các cấu trúc SQL đặc biệt.
- Plugin loại bỏ JOIN hoặc cột theo quy tắc tối ưu.

Một phép bỏ JOIN có thể đúng với một truy vấn đơn giản nhưng sai khi bảng con quyết định điều kiện tồn tại hoặc lọc. Nếu plugin cho phép count tùy chỉnh, dùng nó ở những truy vấn mà việc tự suy diễn không đáp ứng ngữ nghĩa.

Không thêm một mapper count thủ công rồi vẫn để plugin đếm thêm lần nữa mà không biết. Một trang có thể vô tình chạy hai count và một SELECT.

## 15. Timeout và phản hồi khi count quá đắt

Có thể đặt timeout riêng cho statement count:

```xml
<select id="countExact"
        resultType="long"
        useCache="false"
        timeout="5">
    SELECT COUNT(*)
    FROM product p
    <include refid="productConditions"/>
</select>
```

Số 5 chỉ minh họa timeout theo giây; khả năng thực thi timeout phụ thuộc driver và DB. Timeout là một giới hạn vận hành, không phải phương pháp làm truy vấn nhanh hơn.

Nếu total là tùy chọn, API có thể có chính sách trả trang mà không có total khi phép đếm không hoàn tất. Nhưng không chỉ bắt lỗi rồi tiếp tục dùng cùng transaction một cách mù quáng: một số lỗi DB có thể làm transaction không còn hợp lệ hoặc đã bị đánh dấu rollback.

Muốn count best-effort độc lập, cần thiết kế phạm vi transaction và hợp đồng dữ liệu rõ ràng. Một count chạy riêng cũng có thể khác snapshot của trang, nên không nên đồng thời hứa tính nhất quán tuyệt đối.

## 16. Đo chi phí count như một truy vấn độc lập

Nên ghi nhận tách biệt:

```text
Thời gian SELECT trang
Thời gian COUNT
Số dòng/nhóm được đếm theo ngữ nghĩa
Số lần count trên mỗi yêu cầu
Cache hit và mức mới của total
Bộ lọc, phạm vi dữ liệu và phiên bản truy vấn
```

Dùng công cụ phân tích kế hoạch trên môi trường thử nghiệm phù hợp với dữ liệu thực tế. Những công cụ có chế độ thực thi truy vấn để đo sẽ thật sự chạy count; cần tính đến khối lượng đó khi thiết kế phép đo.

Các ca kiểm thử nên bao gồm:

| Ca | Mục tiêu |
|---|---|
| Không có kết quả | Tổng bằng 0, không nhầm với “chưa đếm” |
| Nhiều hơn một trang | Tổng không bị giới hạn theo page size |
| JOIN có nhiều dòng con | Không đếm trùng đơn vị nghiệp vụ |
| GROUP BY/HAVING | Đếm đúng số nhóm được hiển thị |
| Trang vượt cuối | Không suy ra tổng bằng offset hoặc 0 một cách sai |
| Thay đổi dữ liệu giữa count và list | Hợp đồng nhất quán được hiểu và đáp ứng |
| Cache total | Invalidation và độ trễ đáp ứng chính sách |
| Không yêu cầu total | Không phát sinh count ngoài dự kiến |

Kiểm soát chi phí đếm là chọn đúng lượng thông tin cần cung cấp, rồi tính nó bằng SQL đúng ngữ nghĩa. Khi `hasNext` đủ dùng, không cần trả giá cho total chính xác; khi total thật sự bắt buộc, hãy đo và tối ưu nó như một truy vấn quan trọng của hệ thống.