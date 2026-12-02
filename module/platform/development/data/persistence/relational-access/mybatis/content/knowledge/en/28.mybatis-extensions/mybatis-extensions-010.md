# Phân biệt plugin tự viết với tiện ích phân trang của bên thứ ba

Một plugin tự viết và một thư viện phân trang MyBatis không phải hai cơ chế hoàn toàn tách biệt. Thư viện phân trang có thể sử dụng chính cơ chế interceptor của MyBatis để sửa SQL, bổ sung truy vấn đếm hoặc quản lý thông tin trang. Điểm khác nhau quan trọng nằm ở **phạm vi trách nhiệm, hợp đồng sử dụng và phần công việc mà nhóm phát triển phải tự duy trì**.

Trong ứng dụng Java chủ động viết SQL bằng MyBatis, không nên xem “có interceptor” là đã có một giải pháp phân trang hoàn chỉnh. Thay một câu SQL thành `... LIMIT ...` mới chỉ giải quyết một phần. Còn phải xác định thứ tự kết quả, cách tính tổng, sự tương thích với SQL động, cache, ánh xạ quan hệ, dialect và vòng đời của ngữ cảnh phân trang.

## 1. Bắt đầu từ ba khái niệm khác nhau

### 1.1. Plugin MyBatis là một cơ chế mở rộng

Một lớp triển khai `Interceptor` có thể can thiệp vào các phương thức được chọn trên `Executor`, `StatementHandler`, `ParameterHandler` hoặc `ResultSetHandler`. Plugin có thể dùng để đo thời gian, quan sát tham số, kiểm soát một quy tắc hoặc thay đổi cách xử lý.

Plugin không có ý nghĩa phân trang mặc định. Bạn phải tự định nghĩa nó làm gì và bằng cách nào.

```text
Plugin tự viết
    |
    +-- Chọn điểm can thiệp
    +-- Đọc hoặc thay đổi lời gọi
    +-- Gọi tiếp chuỗi xử lý
    +-- Tự chịu trách nhiệm về hành vi đã thêm
```

Một interceptor chỉ ghi thời gian `Executor.query` vẫn là plugin, nhưng không có khả năng phân trang.

### 1.2. Tiện ích phân trang là một giải pháp cho một bài toán cụ thể

Tiện ích phân trang thường cung cấp một số thành phần như:

- API nhận số trang, kích thước trang hoặc offset.
- Cách tạo SQL phân trang phù hợp với hệ quản trị cơ sở dữ liệu.
- Cơ chế truy vấn tổng số kết quả hoặc tùy chọn bỏ truy vấn đếm.
- Đối tượng kết quả chứa dữ liệu và metadata trang.
- Quy tắc tích hợp với lời gọi mapper, executor và cấu hình MyBatis.

PageHelper và khả năng phân trang trong MyBatis-Plus là những ví dụ về hướng tiếp cận này. Chúng có API và cách tích hợp riêng; không được coi tên lớp, cách kích hoạt hay hành vi của thư viện này là hợp đồng của thư viện khác. Cấu hình, dialect và giới hạn hỗ trợ phải được đối chiếu với đúng phiên bản dự án lựa chọn.

### 1.3. SQL phân trang viết trực tiếp là một lựa chọn riêng

Bạn cũng có thể viết rõ câu SQL phân trang trong mapper mà không cần plugin phân trang:

```sql
SELECT id, display_name, created_at
FROM app_user
WHERE tenant_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ? OFFSET ?
```

Ví dụ này dùng cú pháp `LIMIT ... OFFSET ...` theo một dialect hỗ trợ nó. Với hệ quản trị khác, cần dùng cú pháp phù hợp.

Vì vậy, lựa chọn thực tế không chỉ có “tự viết plugin” hoặc “thêm thư viện”. Nếu chỉ có vài truy vấn đặc thù, SQL tường minh có thể đơn giản hơn cả hai.

## 2. So sánh theo phần việc phải chịu trách nhiệm

| Khía cạnh | Plugin phân trang tự viết | Tiện ích phân trang bên thứ ba |
|---|---|---|
| Cơ chế mở rộng | Nhóm tự chọn và triển khai interceptor | Thư viện có thể đóng gói interceptor và các thành phần hỗ trợ |
| API nhận yêu cầu trang | Nhóm tự thiết kế | Theo hợp đồng của thư viện hoặc adapter của ứng dụng |
| Dialect | Tự hỗ trợ và kiểm thử | Phụ thuộc danh sách và cấu hình mà thư viện cung cấp |
| SQL đếm tổng | Tự viết hoặc tự biến đổi SQL | Có thể hỗ trợ tự tạo, tùy chỉnh hoặc bỏ count |
| SQL động và parameter mapping | Nhóm tự bảo toàn | Thư viện xử lý trong phạm vi được hỗ trợ; vẫn cần kiểm thử |
| Cache | Tự bảo đảm truy vấn trang có định danh cache đúng | Cần xác nhận với cấu hình cache và phiên bản tích hợp thực tế |
| SQL phức tạp | Nhóm phải hiểu và xử lý từng dạng | Không mặc nhiên đúng với mọi truy vấn và mọi dialect |
| Lỗi và nâng cấp MyBatis | Nhóm tự điều tra, sửa và duy trì | Theo dõi tương thích, bản sửa và thay đổi của thư viện |
| Quyền kiểm soát | Có thể rất cụ thể với hệ thống | Phụ thuộc điểm mở rộng mà thư viện cho phép |
| Chi phí lâu dài | Chi phí phát triển và bảo trì thuộc nhóm | Có chi phí tích hợp, kiểm thử, nâng cấp và phụ thuộc ngoài |

Thư viện giảm lượng mã hạ tầng phải tự viết, nhưng không thay thế việc hiểu ngữ nghĩa truy vấn. Plugin tự viết cho nhiều quyền kiểm soát, nhưng không làm các vấn đề SQL và cache biến mất.

## 3. Phân trang đầy đủ cần một hợp đồng rõ

Trước khi chọn công cụ, cần trả lời:

1. Đầu vào là số trang hay offset? Số trang bắt đầu từ 0 hay 1?
2. Kích thước tối đa là bao nhiêu? Giá trị không hợp lệ bị từ chối hay được chuẩn hóa?
3. Có bắt buộc trả tổng số kết quả và tổng số trang không?
4. Trang vượt quá cuối danh sách trả rỗng hay tự chuyển về một trang khác?
5. Thứ tự sắp xếp nào được phép và có ổn định không?
6. Đơn vị được phân trang là dòng SQL hay đối tượng nghiệp vụ sau ánh xạ?
7. Kết quả có yêu cầu tính nhất quán giữa truy vấn đếm và truy vấn dữ liệu không?

Ví dụ một hợp đồng có thể là:

```text
pageNumber: bắt đầu từ 1
pageSize: từ 1 đến 100
sort: chỉ nhận các lựa chọn đã định nghĩa
needTotal: do API xác định
vượt trang cuối: trả danh sách rỗng
đơn vị kết quả: một người dùng
```

Hợp đồng này tồn tại ở tầng ứng dụng. Thư viện hoặc plugin chỉ là cách thực hiện nó. Nếu để mỗi mapper tự hiểu khác nhau, đổi thư viện sẽ làm lộ các khác biệt ra API.

## 4. `RowBounds` không đồng nghĩa phân trang tại cơ sở dữ liệu

MyBatis có `RowBounds` với offset và limit. Tuy nhiên, truyền `RowBounds` vào lời gọi mapper không tự bảo đảm câu SQL được viết lại để cơ sở dữ liệu chỉ trả một trang.

Trong cơ chế xử lý kết quả thông thường, MyBatis có thể dùng `RowBounds` để bỏ qua và giới hạn kết quả ở tầng đọc/ánh xạ. Chi phí thực tế còn phụ thuộc driver và cách lấy dữ liệu. Không nên suy ra rằng `RowBounds(100000, 20)` tương đương một SQL đã được tối ưu ở database.

Một plugin phân trang có thể chọn diễn giải `RowBounds` thành SQL phân trang, nhưng đó là hành vi của plugin, không phải ý nghĩa mặc định của mọi cấu hình MyBatis. Một thư viện khác có thể yêu cầu API hoặc đối tượng trang riêng.

```text
Có RowBounds
    |
    +-- Không có cơ chế viết lại SQL phù hợp
    |       --> Giới hạn ở đường xử lý kết quả
    |
    +-- Có plugin hỗ trợ đúng hợp đồng
            --> Có thể chuyển thành phân trang trong SQL
```

Khi đánh giá giải pháp, kiểm tra SQL thực tế được thực thi và số dòng phải xử lý. Đừng chỉ nhìn danh sách Java trả về có đúng 20 phần tử hay không.

## 5. Tại sao tự thêm `LIMIT` chưa đủ?

Một ý tưởng ban đầu thường là intercept `StatementHandler.prepare`, lấy `BoundSql.getSql()` rồi nối thêm giới hạn. Cách đó có thể chạy với một truy vấn đơn giản, nhưng chưa trả lời các câu hỏi sau:

- SQL đã có phân trang chưa?
- Cú pháp hợp lệ khi có `FOR UPDATE`, CTE, `UNION`, comment hoặc dấu kết thúc câu lệnh là gì?
- Dialect có hỗ trợ bind tham số ở vị trí phân trang đang dùng không?
- Nếu thêm dấu `?`, ai cập nhật `ParameterMapping` và giá trị tương ứng?
- Additional parameter từ `<foreach>` hoặc `<bind>` có được giữ nguyên không?
- Cache key đã được tạo trước lúc sửa SQL chưa?
- `RowBounds` còn được áp dụng tiếp hay đã được chuyển thành giới hạn SQL?
- Có plugin khác sẽ tiếp tục sửa SQL sau đó không?

Chỉ đổi chuỗi SQL mà không giữ đồng bộ các thành phần còn lại có thể làm sai binding, trả sai trang hoặc gây lỗi chỉ xuất hiện ở một nhánh SQL động.

Đặc biệt, không sửa một đối tượng `MappedStatement` dùng chung theo dữ liệu của từng request. Các session và thread có thể cùng sử dụng cấu hình đó. Một thao tác mở rộng cần phân biệt metadata dùng chung với trạng thái của một lần thực thi.

## 6. Cache là một phần của tính đúng đắn

Hai yêu cầu sau khác nhau về kết quả:

```text
Bộ lọc A, trang 1, kích thước 20
Bộ lọc A, trang 2, kích thước 20
```

Nếu SQL hoặc thông tin trang bị thay đổi sau khi cache key đã được tính mà không được xử lý phù hợp, hai lần thực thi có nguy cơ dùng cùng định danh cache cho những dữ liệu khác nhau.

Không có quy tắc đơn giản rằng “sửa SQL ở một interface cụ thể thì luôn sai” hoặc “thư viện thì chắc chắn đúng”. Cần hiểu thứ tự tạo `BoundSql`, tạo cache key và áp dụng plugin trong đường thực thi đang dùng.

Khi tự viết, nhóm phải thiết kế việc này. Khi dùng thư viện, nhóm vẫn cần kiểm thử với cache thực tế của ứng dụng, chẳng hạn:

1. Đọc trang 1 và ghi lại các ID.
2. Đọc trang 2 với cùng bộ lọc trong cùng session.
3. Đọc lại trang 1.
4. Nếu có cache cấp hai, thực hiện tiếp qua các session và ranh giới transaction phù hợp.
5. Xác nhận dữ liệu không bị lẫn trang và thao tác ghi làm mất hiệu lực cache theo chính sách của mapper.

Một bài kiểm thử chỉ tắt mọi cache có thể bỏ qua một lỗi quan trọng của cơ chế phân trang.

## 7. Truy vấn đếm không chỉ là bọc thêm `COUNT(*)`

Cần phân biệt:

- Số dòng SQL khớp điều kiện.
- Số thực thể nghiệp vụ sau khi ánh xạ.
- Số nhóm sau `GROUP BY`.
- Số giá trị khác nhau sau `DISTINCT`.

Ví dụ:

```sql
SELECT customer_id, SUM(amount) AS total_amount
FROM purchase_order
WHERE status = ?
GROUP BY customer_id
HAVING SUM(amount) >= ?
```

Nếu trang hiển thị một dòng cho mỗi khách hàng đạt điều kiện, tổng cần đếm là số nhóm còn lại sau `HAVING`, không phải số đơn hàng trước khi gom nhóm.

Một dạng count theo ngữ nghĩa đó có thể là:

```sql
SELECT COUNT(*)
FROM (
    SELECT customer_id
    FROM purchase_order
    WHERE status = ?
    GROUP BY customer_id
    HAVING SUM(amount) >= ?
) grouped_customer
```

Cú pháp và kế hoạch thực thi vẫn cần được kiểm tra trên database mục tiêu.

Thư viện có thể tự tạo count hoặc cung cấp cơ chế count tùy chỉnh, nhưng kết quả cần được đối chiếu khi SQL có `DISTINCT`, `GROUP BY`, `HAVING`, `UNION` hoặc join làm nhân số dòng. Các phép tối ưu như bỏ join hay bỏ phần select chỉ đúng khi vẫn giữ nguyên tập kết quả cần đếm.

Nếu API không cần tổng, bỏ count thường là một lựa chọn tốt hơn việc cố tối ưu một truy vấn đếm đắt tiền. Một mô hình “còn trang tiếp theo hay không” có thể đọc `pageSize + 1` dòng rồi trả cờ, nếu hợp đồng API cho phép.

## 8. Phân trang dòng SQL và ánh xạ collection có thể xung đột

Giả sử mapper dùng join và `resultMap` để trả về người dùng cùng danh sách đơn hàng:

```sql
SELECT u.id AS user_id, o.id AS order_id
FROM app_user u
LEFT JOIN purchase_order o ON o.user_id = u.id
ORDER BY u.id, o.id
```

Một người dùng có ba đơn hàng có thể xuất hiện trên ba dòng SQL. Nếu giới hạn hai dòng trước khi ánh xạ:

```text
Dòng 1: user 10, order 101
Dòng 2: user 10, order 102
```

Kết quả Java có thể chỉ có một người dùng, và collection đơn hàng của người đó chưa đầy đủ. Plugin hoặc thư viện phân trang không tự biết đơn vị nghiệp vụ mong muốn là “hai người dùng” thay vì “hai dòng join”.

Một hướng xử lý thường dùng là:

1. Phân trang danh sách ID của thực thể cha bằng điều kiện và thứ tự phù hợp.
2. Truy vấn chi tiết cho tập ID của trang đó.
3. Ánh xạ collection và giữ lại đúng thứ tự thực thể cha.

Đây là quyết định thiết kế truy vấn. Không nên kỳ vọng việc đổi thư viện phân trang tự sửa một mô hình ánh xạ không phù hợp.

## 9. Ngữ cảnh phân trang phải có vòng đời rõ

Một số tiện ích dùng API có ý nghĩa “bật phân trang cho truy vấn tiếp theo”, thường thông qua ngữ cảnh gắn với thread. Một số giải pháp khác truyền đối tượng trang trực tiếp vào mapper hoặc executor. Hai cách này có hợp đồng khác nhau.

Với cách kích hoạt ngữ cảnh trước một lời gọi, cần chú ý:

```text
Bật ngữ cảnh trang
        |
        v
Một truy vấn kiểm tra quyền hoặc lấy cấu hình
        |
        v
Truy vấn danh sách chính
```

Nếu hợp đồng thư viện áp dụng cho truy vấn đủ điều kiện tiếp theo, truy vấn kiểm tra có thể tiêu thụ hoặc bị ảnh hưởng bởi ngữ cảnh trước truy vấn mà lập trình viên định phân trang.

Cũng cần xử lý trường hợp đã bật context nhưng sau đó rẽ nhánh không gọi mapper hoặc phát sinh exception trước khi truy vấn chạy. Không giữ trạng thái trang ngoài phạm vi cần thiết và không giả định thread pool tự xóa context sau mỗi request.

Mã giả sau chỉ diễn tả vòng đời mong muốn, không phải API của một thư viện cụ thể:

```java
PaginationScope scope = pagination.open(request);
try {
    return userMapper.search(filter);
} finally {
    scope.close();
}
```

Khi dùng thư viện thật, tuân theo cơ chế dọn context mà đúng phiên bản của nó cung cấp. Không tự truyền context gắn với thread sang tác vụ bất đồng bộ rồi kỳ vọng nó hoạt động như một tham số phương thức.

Nếu dùng đối tượng trang tường minh, vẫn cần xác định mapper nào đọc đối tượng đó, có truy vấn nào khác trong cùng lời gọi và metadata tổng được cập nhật ở đâu.

## 10. Ví dụ kiểm soát hợp đồng ở tầng ứng dụng

Có thể giữ yêu cầu và kết quả trang độc lập với lớp của thư viện. Ví dụ dưới đây dùng Java 17:

```java
public record PageRequest(int number, int size) {

    public PageRequest {
        if (number < 1) {
            throw new IllegalArgumentException("number must be >= 1");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be in [1, 100]");
        }
    }

    public long offset() {
        return ((long) number - 1L) * size;
    }
}
```

Phép ép kiểu sang `long` diễn ra trước phép nhân để tránh tràn `int` khi tính offset. Điều này chưa bảo đảm offset lớn được phép trong mọi driver hoặc API thư viện; adapter vẫn phải kiểm tra giới hạn của cơ chế thực thi.

Một kiểu kết quả ứng dụng có thể là:

```java
import java.util.List;

public record PageResult<T>(
    List<T> items,
    int pageNumber,
    int pageSize,
    long totalElements
) {
    public PageResult {
        items = List.copyOf(items);
    }
}
```

Ví dụ này giả định API cần tổng chính xác và `items` không chứa phần tử `null`. Nếu không truy vấn tổng, dùng một hợp đồng kết quả khác thể hiện rõ điều đó; không tự đặt `totalElements = 0` rồi để bên gọi hiểu là không có dữ liệu.

Tầng adapter có thể thực hiện một trong các cách:

```text
PageRequest của ứng dụng
        |
        +-- Mapper SQL phân trang tường minh
        |
        +-- Adapter gọi API thư viện
        |
        +-- Plugin riêng có hợp đồng được kiểm thử
        |
        v
PageResult của ứng dụng
```

Cách này giúp kiểm soát đầu vào và đầu ra. Nó không loại bỏ khác biệt ngữ nghĩa giữa các thư viện, nhưng tạo một nơi để chuyển đổi và kiểm thử các khác biệt đó.

## 11. Khi SQL tường minh là đủ

Giả sử dự án có một màn hình tìm người dùng, dùng một database hỗ trợ `LIMIT ... OFFSET ...` và cần count theo cùng bộ lọc tenant.

```xml
<sql id="userFilter">
    WHERE tenant_id = #{tenantId}
    <if test="status != null">
        AND status = #{status}
    </if>
</sql>

<select id="findPage" resultType="com.example.user.User">
    SELECT id, display_name, created_at
    FROM app_user
    <include refid="userFilter"/>
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="countMatching" resultType="long">
    SELECT COUNT(*)
    FROM app_user
    <include refid="userFilter"/>
</select>
```

Mapper có thể nhận tham số tường minh:

```java
List<User> findPage(
    @Param("tenantId") long tenantId,
    @Param("status") String status,
    @Param("limit") int limit,
    @Param("offset") long offset
);

long countMatching(
    @Param("tenantId") long tenantId,
    @Param("status") String status
);
```

`@Param` ở đây là `org.apache.ibatis.annotations.Param`; `List` là `java.util.List`. Tầng service kiểm tra `PageRequest`, gọi count và data theo hợp đồng API.

Ưu điểm của cách này là SQL và điều kiện count nhìn thấy rõ trong mapper. Nhược điểm là nhiều mapper có thể phải lặp lại mẫu phân trang và cần quản lý riêng khi hỗ trợ nhiều dialect.

Không áp dụng thêm một tiện ích phân trang khác lên chính SQL đã có giới hạn này trừ khi đã có thiết kế rõ. Hai cơ chế cùng thêm giới hạn dễ dẫn đến SQL không hợp lệ hoặc hành vi khó đoán.

## 12. Khi nên cân nhắc thư viện

Một tiện ích bên thứ ba thường đáng cân nhắc khi:

- Nhiều mapper có cùng nhu cầu phân trang thông thường.
- Nhóm cần một API và cách trả metadata trang nhất quán.
- Database và dạng SQL nằm trong phạm vi hỗ trợ đã được xác nhận.
- Có nhiều công việc hạ tầng lặp lại mà nhóm không muốn tự duy trì.
- Thư viện cho phép xử lý riêng những truy vấn count phức tạp.

Trước khi đưa vào ứng dụng, kiểm tra tối thiểu:

| Câu hỏi | Bằng chứng nên có |
|---|---|
| Tích hợp thế nào với MyBatis hiện có? | Cấu hình trên đúng `SqlSessionFactory` |
| Dialect nào đang dùng? | SQL sinh ra chạy trên database thật của dự án |
| Count được tạo như thế nào? | So sánh kết quả với count đã xác định ngữ nghĩa |
| Có hỗ trợ truy vấn đặc thù không? | Kiểm thử SQL có join, CTE, nhóm hoặc union đang dùng |
| Context có được dọn đúng không? | Kiểm thử exception, rẽ nhánh và tái sử dụng thread |
| Có tương tác với cache hoặc plugin khác không? | Kiểm thử cấu hình tích hợp thực tế |
| Nâng cấp có rủi ro gì? | Bộ kiểm thử hồi quy và phạm vi phiên bản tương thích |

Không suy ra rằng một thư viện hỗ trợ mọi chức năng chỉ vì nó được gọi là “pagination plugin”. Các tính năng như tự đếm, nhận `RowBounds`, tối ưu join hoặc xử lý nhiều dialect đều cần kiểm tra theo đúng sản phẩm và phiên bản.

## 13. Khi plugin riêng có lý do rõ ràng

Plugin tự viết có thể phù hợp khi nhóm có một yêu cầu cụ thể mà thư viện không đáp ứng, chẳng hạn:

- Quy tắc giới hạn đặc thù trên một tập statement đã biết.
- Dialect hoặc cơ chế truy vấn nội bộ không nằm trong phạm vi công cụ đang có.
- Một hợp đồng context và cách điều phối SQL đã được thiết kế riêng.
- Mục tiêu mở rộng chỉ là quan sát hành vi phân trang, không phải thay thế toàn bộ thư viện.

Trước khi chọn hướng này, cần mô tả phần công việc mà nhóm sẽ sở hữu: SQL rewrite, parameter mapping, count, cache, ordering, lỗi, đồng thời và tương thích khi nâng cấp.

Một plugin chỉ phục vụ một tập truy vấn đã giới hạn có thể dễ kiểm chứng hơn một plugin tuyên bố xử lý mọi SQL. Phạm vi hỗ trợ phải được viết rõ. Với SQL không được hỗ trợ, hành vi từ chối có thông báo rõ thường dễ quản lý hơn việc âm thầm viết lại một cách phỏng đoán.

Không cần viết plugin riêng chỉ để quy định `pageSize <= 100`; tầng nhận yêu cầu có thể kiểm tra quy tắc đó trước khi gọi mapper.

## 14. Offset lớn và thứ tự là bài toán SQL

Dù dùng công cụ nào, phân trang cần thứ tự ổn định. Ví dụ:

```sql
ORDER BY created_at DESC, id DESC
```

`id` đóng vai trò phân định khi nhiều dòng có cùng `created_at`. Nếu chỉ sắp theo một trường có nhiều giá trị trùng, trang có thể không ổn định ngay cả khi dữ liệu không thay đổi theo cách ứng dụng dự kiến.

Offset sâu vẫn có thể khiến database phải xử lý hoặc bỏ qua nhiều dòng. Thêm thư viện không tự thay đổi tính chất đó. Với luồng duyệt tuần tự và thứ tự phù hợp, có thể cân nhắc keyset pagination, ví dụ theo cặp `(created_at, id)` của dòng cuối trang trước.

Keyset là một hợp đồng khác với “nhảy tới trang số 5000”. Nó cần điều kiện so sánh nhất quán với `ORDER BY`, xử lý giá trị trùng và thiết kế cursor phù hợp. Không đổi sang keyset chỉ bằng cách thay một thuộc tính của plugin nếu API của ứng dụng vẫn yêu cầu truy cập ngẫu nhiên theo số trang.

Thứ tự ổn định cũng không tự giải quyết mọi thay đổi dữ liệu đồng thời. Khi bản ghi được thêm hoặc xóa giữa hai yêu cầu, offset có thể làm một số kết quả xuất hiện lại hoặc bị bỏ qua. Cần chọn mô hình phù hợp với nhu cầu trải nghiệm và tính nhất quán.

## 15. Count và dữ liệu có thể quan sát hai trạng thái khác nhau

Một tiện ích trả `total` thường phải thực hiện count và truy vấn dữ liệu riêng. Nếu có giao dịch khác thay đổi dữ liệu giữa hai câu lệnh, tổng và danh sách có thể không cùng phản ánh một trạng thái.

Không mặc định cho rằng gọi trong cùng một phương thức Java hoặc cùng một transaction luôn bảo đảm cùng snapshot. Kết quả còn phụ thuộc database và mức cô lập thực tế.

Cần xác định yêu cầu của API:

- Với danh sách thông thường, có thể chấp nhận tổng thay đổi trong thời gian người dùng duyệt.
- Với báo cáo cần nhất quán, phải thiết kế transaction và cách đọc phù hợp.
- Với luồng chỉ cần “còn dữ liệu tiếp không”, bỏ tổng có thể giảm cả chi phí lẫn một nguồn bất nhất.

Thư viện phân trang có thể điều phối câu lệnh; yêu cầu nhất quán vẫn thuộc thiết kế của ứng dụng và database.

## 16. Ma trận kiểm thử trước khi chọn hoặc thay công cụ

Chạy kiểm thử trên database và driver tương ứng với môi trường mục tiêu, đặc biệt khi mục tiêu là xác nhận dialect hoặc kế hoạch thực thi.

| Nhóm | Tình huống | Điều cần xác nhận |
|---|---|---|
| Đầu vào | Trang đầu, kích thước 1, giá trị không hợp lệ | Đúng hợp đồng API |
| Ranh giới | Không có dữ liệu, trang cuối, vượt trang cuối | Danh sách và metadata nhất quán |
| Thứ tự | Nhiều dòng trùng giá trị sort | Không đổi thứ tự ngoài quy tắc đã chọn |
| SQL động | Điều kiện bật/tắt, `<foreach>`, `<bind>` | SQL và binding vẫn đúng |
| SQL phức tạp | Join, distinct, group, having, union | Count và dữ liệu cùng ngữ nghĩa |
| Ánh xạ | Collection trong `resultMap` | Đúng đơn vị phân trang và không cắt collection |
| Cache | Đọc nhiều trang trong cùng và khác session | Không lấy nhầm dữ liệu trang |
| Context | Exception hoặc không gọi mapper sau khi kích hoạt | Không ảnh hưởng truy vấn sau |
| Plugin | Kết hợp các interceptor khác | SQL cuối cùng và count đúng |
| Hiệu năng | Offset sâu, count trên tập lớn | Có kế hoạch thực thi và thời gian chấp nhận được |
| Đồng thời | Thêm/xóa dữ liệu giữa count và data | Đáp ứng mức nhất quán được công bố |

Một kiểm thử “trang 1 trả 10 dòng” chưa đủ để kết luận giải pháp đúng. Các lỗi khó thường nằm ở count, ánh xạ nhiều dòng thành một đối tượng, cache và context bị giữ quá lâu.

## 17. Những nhầm lẫn thường gặp

**“Plugin tự viết luôn nhanh hơn thư viện.”**

Không có kết luận chung như vậy. Chi phí có thể đến từ SQL và count, parser, số dòng database xử lý hoặc các truy vấn phát sinh. Cần đo theo tình huống thực tế và so sánh cùng ngữ nghĩa.

**“Dùng thư viện thì không cần xem SQL.”**

Vẫn phải xem SQL phân trang và count trong môi trường kiểm thử, cùng kế hoạch thực thi khi có vấn đề hiệu năng. Việc quan sát cần tránh đưa dữ liệu nhạy cảm vào log vận hành.

**“Cứ intercept `prepare` rồi nối `LIMIT` là đủ.”**

Chưa đủ. Còn parameter mapping, cache key, dialect, SQL đã có giới hạn, `RowBounds` và tương tác plugin.

**“Thư viện tự đếm được nên tổng luôn đúng.”**

Tổng chỉ đúng khi câu count giữ đúng ngữ nghĩa kết quả mà ứng dụng muốn phân trang. SQL nhóm, distinct và join cần được xác nhận riêng.

**“Có thể bật hai plugin phân trang để dự phòng.”**

Hai cơ chế cùng viết lại SQL có thể thêm giới hạn hai lần, tạo hai count hoặc áp dụng quy tắc khác nhau. Chọn một cơ chế chịu trách nhiệm cho mỗi đường truy vấn.

## 18. Cách đưa ra quyết định

Có thể dùng trình tự sau:

```text
Xác định hợp đồng trang và đơn vị kết quả
                    |
                    v
Có ít truy vấn đặc thù, SQL tường minh dễ duy trì?
          |                         |
         Có                       Không
          |                         |
          v                         v
Viết SQL rõ trong mapper    Đánh giá tiện ích phù hợp
                                    |
                                    v
                        Có đáp ứng phạm vi đã kiểm thử?
                              |             |
                             Có           Không
                              |             |
                              v             v
                         Tích hợp       Giới hạn yêu cầu,
                         thư viện       tùy chỉnh SQL hoặc
                                        thiết kế plugin riêng
```

Với MyBatis, quyền chủ động viết SQL giúp bạn giữ rõ ngữ nghĩa truy vấn. Hãy chọn công cụ phân trang dựa trên phần việc cần thực hiện và chi phí duy trì: cơ chế plugin là điểm mở rộng; tiện ích phân trang là một cách đóng gói lời giải; còn tính đúng đắn cuối cùng phải được xác nhận trên SQL, ánh xạ, cache và hợp đồng của ứng dụng.