# Xử lý BigDecimal và giữ độ chính xác giá trị

`BigDecimal` thường được dùng cho giá trị thập phân cần tính toán chính xác theo hệ cơ số 10, chẳng hạn đơn giá, tỷ lệ hoặc đại lượng đo có quy tắc làm tròn rõ ràng. Tuy nhiên, chỉ đổi kiểu thuộc tính Java thành `BigDecimal` chưa đủ để bảo đảm toàn bộ đường đi dữ liệu giữ được giá trị mong muốn.

Độ chính xác có thể bị mất trước khi MyBatis nhận tham số, khi ứng dụng làm tròn, khi cơ sở dữ liệu ép về scale của cột hoặc khi SQL tính toán bằng kiểu không phù hợp.

Trong chương **TypeHandler** của module **MYBATIS**, mục tiêu là hiểu cách handler chuẩn đưa `BigDecimal` qua JDBC và thiết kế một hợp đồng nhất quán giữa kiểu Java, phép tính, tham số SQL và schema.

## 1. BigDecimal bảo đảm điều gì?

Một `BigDecimal` biểu diễn giá trị theo công thức:

```text
giá trị = unscaledValue × 10^(-scale)
```

Ví dụ:

```java
BigDecimal amount = new BigDecimal("1234.50");
```

có thể được hiểu là:

```text
unscaledValue = 123450
scale = 2
precision = 6
```

Trong trường hợp thông thường có scale không âm:

- Scale cho biết số vị trí thập phân trong biểu diễn.
- Precision cho biết số chữ số của phần giá trị không scale.

BigDecimal cũng có thể có scale âm. Ví dụ `new BigDecimal("1E+3")` biểu diễn 1000 với scale -3. Vì vậy, “scale luôn là số chữ số đang in sau dấu chấm” không phải mô tả đầy đủ cho mọi giá trị.

BigDecimal cho phép số chữ số lớn trong giới hạn tài nguyên và cấu hình phép toán. Nó không làm mọi phép chia trở thành hữu hạn và không tự chọn chính sách làm tròn.

### Giá trị số và cách biểu diễn

```java
BigDecimal first = new BigDecimal("2.0");
BigDecimal second = new BigDecimal("2.00");
```

Hai đối tượng có cùng giá trị số nhưng scale khác nhau. Việc ứng dụng cần bảo toàn giá trị, bảo toàn scale hay cả hai phải được xác định rõ.

## 2. Không đưa sai số double vào BigDecimal

Cách dễ gây bất ngờ:

```java
BigDecimal value = new BigDecimal(0.1);
```

Literal `0.1` có kiểu `double`. Giá trị nhị phân của nó không phải đúng số thập phân 0,1, và constructor trên giữ lại biểu diễn chính xác của giá trị double đó.

Kết quả có thể thấy là:

```text
0.1000000000000000055511151231257827021181583404541015625
```

Nếu dữ liệu gốc là số thập phân, hãy tạo từ biểu diễn thập phân:

```java
BigDecimal value = new BigDecimal("0.1");
```

Hoặc, khi đã có một double và muốn dùng biểu diễn chuỗi chuẩn của nó:

```java
BigDecimal value = BigDecimal.valueOf(0.1);
```

Tuy nhiên, `valueOf` không khôi phục thông tin đã mất trong phép tính double:

```java
BigDecimal value = BigDecimal.valueOf(0.1 + 0.2);
// Biểu diễn giá trị double đã tính: 0.30000000000000004
```

Muốn phép cộng thập phân chính xác ngay từ đầu:

```java
BigDecimal total = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
// 0.3
```

MyBatis không thể nhận một giá trị đã bị sai lệch rồi tự biết số thập phân ban đầu mà người dùng muốn nhập.

## 3. Vai trò của BigDecimalTypeHandler

Với ánh xạ phù hợp, MyBatis có handler chuẩn cho `BigDecimal`. Ở hai chiều, hành vi cốt lõi tương ứng với:

```java
// Ghi tham số không null.
preparedStatement.setBigDecimal(index, value);

// Đọc kết quả.
BigDecimal value = resultSet.getBigDecimal(columnName);
```

Ngoài đọc theo tên cột, handler còn hỗ trợ các đường đọc JDBC khác như chỉ số cột và tham số đầu ra của `CallableStatement`.

Handler giúp giữ kiểu dữ liệu phù hợp tại ranh giới Java–JDBC. Nó không mặc định:

- Chuyển mọi giá trị về hai chữ số thập phân.
- Chọn HALF_UP hoặc HALF_EVEN.
- Kiểm tra giới hạn nghiệp vụ.
- Đổi một cột DOUBLE thành DECIMAL.
- Khôi phục chữ số đã mất từ đầu vào hoặc phép tính trước đó.

Để giữ độ chính xác, cần xét toàn bộ đường đi:

```text
Đầu vào
  -> BigDecimal trong Java
  -> Phép tính và chuẩn hóa
  -> MyBatis TypeHandler
  -> JDBC driver
  -> Cột DECIMAL/NUMERIC
  -> Biểu thức SQL
  -> TypeHandler đọc kết quả
  -> Giá trị Java và đầu ra
```

Một đoạn trong chuỗi sử dụng kiểu gần đúng hoặc làm tròn ngoài chủ định có thể làm sai kết quả dù các đoạn khác đều dùng BigDecimal.

## 4. Đồng bộ với DECIMAL và NUMERIC trong schema

Giả sử cột:

```sql
unit_price DECIMAL(12, 2)
```

Với mô hình precision/scale thông thường của kiểu này:

- Tổng cộng tối đa 12 chữ số.
- Có 2 vị trí thập phân.
- Có tối đa 10 chữ số phần nguyên.

Một giá trị biên dương là:

```text
9999999999.99
```

Giá trị:

```text
10000000000.00
```

cần 11 chữ số phần nguyên nên không vừa cột đó.

Khi ghi giá trị có quá nhiều chữ số thập phân hoặc vượt precision, cơ sở dữ liệu có thể làm tròn hoặc báo lỗi tùy hệ quản trị, kiểu cột và cấu hình. Không nên dựa vào một hành vi ép kiểu ngầm chưa được kiểm chứng.

### BigDecimal không làm cột gần đúng trở thành chính xác

Nếu cột là FLOAT hoặc DOUBLE, dữ liệu lưu trữ có thể là số gần đúng theo hệ nhị phân. Đọc nó bằng `getBigDecimal` không tự phục hồi số thập phân ban đầu.

Với dữ liệu cần hợp đồng thập phân chính xác, hãy chọn kiểu cột và kiểu biểu thức SQL tương ứng. Việc chỉ sửa kiểu kết quả ở Java là chưa đủ.

### Schema phải theo đại lượng thực tế

Không phải mọi giá trị thập phân đều cần scale 2. Đơn giá, tỷ lệ, khối lượng hoặc giá trị trung gian có thể cần các scale khác nhau.

Không nên áp dụng một handler toàn cục “mọi BigDecimal đều làm tròn hai chữ số” cho toàn hệ thống chỉ vì một cột giá dùng `DECIMAL(12,2)`.

## 5. Ánh xạ MyBatis rõ ràng

Giả sử đối tượng:

```java
public class ProductPrice {
    private Long productId;
    private BigDecimal unitPrice;

    // Getter và setter.
}
```

Mapper:

```java
public interface ProductPriceMapper {
    int updatePrice(
        @Param("productId") long productId,
        @Param("unitPrice") BigDecimal unitPrice
    );

    ProductPrice findById(
        @Param("productId") long productId
    );
}
```

XML:

```xml
<mapper namespace="com.example.product.ProductPriceMapper">

    <resultMap id="priceResult"
               type="com.example.product.ProductPrice">
        <id property="productId" column="product_id"/>

        <result property="unitPrice"
                column="unit_price"
                javaType="java.math.BigDecimal"
                jdbcType="DECIMAL"/>
    </resultMap>

    <update id="updatePrice">
        UPDATE product_prices
        SET unit_price = #{unitPrice,jdbcType=DECIMAL}
        WHERE product_id = #{productId}
    </update>

    <select id="findById"
            resultMap="priceResult">
        SELECT product_id, unit_price
        FROM product_prices
        WHERE product_id = #{productId}
    </select>

</mapper>
```

Với kiểu Java và metadata phù hợp, MyBatis có thể dùng handler BigDecimal chuẩn mà không cần viết một handler tùy chỉnh.

Ở đây:

- `javaType` mô tả giá trị Java cần tạo.
- `jdbcType` cung cấp thông tin JDBC.
- Schema `DECIMAL(12,2)` vẫn là ràng buộc riêng của cột.
- Service chịu trách nhiệm chuẩn bị giá trị hợp lệ trước khi gọi Mapper.

### jdbcType không phải lệnh làm tròn

```xml
#{unitPrice,jdbcType=DECIMAL}
```

không có nghĩa “hãy tự chuyển về scale 2”. JDBC type không mang toàn bộ hợp đồng precision/scale của cột.

Cũng không nên coi metadata như `numericScale` là cách thay thế phổ quát cho `setScale` của tham số IN. Với handler BigDecimal chuẩn, giá trị được truyền qua `setBigDecimal`; những quy tắc liên quan tham số OUT của CallableStatement có phạm vi khác.

Nếu cần chuẩn hóa dữ liệu trước khi ghi, hãy làm rõ việc đó trong code và kiểm chứng trên driver thực tế.

## 6. Chọn từ chối hay làm tròn trước khi ghi

Có hai chính sách khác nhau.

### Chính sách A: không chấp nhận mất chữ số

Nếu cột chỉ lưu scale 2 và ứng dụng yêu cầu giá trị phải biểu diễn chính xác ở scale đó:

```java
public static BigDecimal requireExactPrice(BigDecimal price) {
    if (price == null) {
        throw new IllegalArgumentException("price is required");
    }

    if (price.signum() < 0) {
        throw new IllegalArgumentException(
            "price must not be negative"
        );
    }

    final BigDecimal normalized;
    try {
        normalized = price.setScale(
            2,
            RoundingMode.UNNECESSARY
        );
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
            "price cannot be represented exactly at scale 2",
            ex
        );
    }

    if (normalized.precision() > 12) {
        throw new IllegalArgumentException(
            "price exceeds DECIMAL(12,2)"
        );
    }

    return normalized;
}
```

Ví dụ giả định giá không âm và cột là `DECIMAL(12,2)`. Kiểm tra precision được thực hiện sau khi đã chuẩn hóa về scale 2.

Các giá trị:

| Đầu vào | Kết quả |
| --- | --- |
| `12` | `12.00` |
| `12.3` | `12.30` |
| `12.3400` | `12.34`, không mất giá trị số. |
| `12.345` | Bị từ chối vì cần làm tròn. |
| `9999999999.99` | Vừa giới hạn cột. |
| `10000000000.00` | Bị từ chối vì vượt precision. |

`UNNECESSARY` không bắt buộc scale của đầu vào phải nhỏ hơn hoặc bằng 2. Nó cho phép bỏ các số 0 thừa nếu việc đó không thay đổi giá trị.

### Chính sách B: cho phép làm tròn có chủ định

Nếu nghiệp vụ quy định một chế độ làm tròn:

```java
BigDecimal normalized = input.setScale(
    2,
    RoundingMode.HALF_UP
);
```

hoặc:

```java
BigDecimal normalized = input.setScale(
    2,
    RoundingMode.HALF_EVEN
);
```

Hai chế độ không phải lúc nào cũng cho cùng kết quả. Chọn chế độ dựa trên hợp đồng nghiệp vụ, không dựa vào thói quen hoặc hành vi mặc định của cơ sở dữ liệu.

Sau khi làm tròn vẫn cần kiểm tra giới hạn cột. Việc làm tròn có thể làm tăng phần nguyên, chẳng hạn một giá trị rất gần giới hạn trên bị đẩy sang mức không còn vừa precision.

## 7. BigDecimal bất biến: phải dùng giá trị trả về

Cách sau không thay đổi `price`:

```java
price.setScale(2, RoundingMode.HALF_UP);
mapper.updatePrice(productId, price);
```

BigDecimal là bất biến. Cần giữ kết quả:

```java
BigDecimal normalized =
    price.setScale(2, RoundingMode.HALF_UP);

mapper.updatePrice(productId, normalized);
```

Điều tương tự áp dụng với `add`, `subtract`, `multiply`, `divide` và các phép biến đổi khác.

Nếu một bước chuẩn hóa đã được viết nhưng giá trị gốc vẫn được truyền vào Mapper, database sẽ nhận dữ liệu chưa được chuẩn hóa.

## 8. Phép tính phải giữ chính sách chính xác

### Cộng và nhân

```java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice.multiply(quantity);
// 59.85
```

Những phép tính không dùng MathContext giới hạn có thể giữ kết quả thập phân chính xác khi kết quả biểu diễn hữu hạn.

Nhưng scale của kết quả trung gian có thể lớn hơn scale của cột đích. Không nên ghi ngay mà bỏ qua hợp đồng lưu trữ.

### Chia

```java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3")
);
```

Kết quả không có biểu diễn thập phân hữu hạn. Nếu không cung cấp quy tắc phù hợp, phép chia có thể ném `ArithmeticException`.

Một lựa chọn được khai báo rõ:

```java
BigDecimal result = BigDecimal.ONE.divide(
    new BigDecimal("3"),
    4,
    RoundingMode.HALF_UP
);
// 0.3333
```

Scale 4 ở đây là quyết định về kết quả phép chia, không tự động phù hợp mọi cột đích.

### MathContext không đồng nghĩa scale

`MathContext` điều khiển precision, tức số chữ số có nghĩa của phép tính. Nó không đơn giản là “số chữ số sau dấu chấm”.

Nếu cần đúng hai vị trí thập phân ở ranh giới lưu trữ, hãy dùng chính sách scale rõ ràng. Nếu cần precision cho tính toán trung gian, thiết kế MathContext riêng theo yêu cầu.

### Thời điểm làm tròn ảnh hưởng tổng

Giả sử có ba giá trị đều là `0.005`, dùng HALF_UP và scale 2:

- Làm tròn từng giá trị thành `0.01`, rồi cộng: `0.03`.
- Cộng trước thành `0.015`, rồi làm tròn: `0.02`.

Không có một vị trí làm tròn đúng cho mọi nghiệp vụ. Cần quy định làm tròn ở dòng chi tiết, ở tổng hay ở một ranh giới khác, rồi dùng nhất quán.

TypeHandler không nên âm thầm thêm một lần làm tròn nữa mà người viết phép tính không nhìn thấy.

## 9. equals và compareTo trả lời hai câu hỏi khác nhau

```java
BigDecimal first = new BigDecimal("2.0");
BigDecimal second = new BigDecimal("2.00");

boolean sameObjectValue = first.equals(second);    // false
boolean sameNumber = first.compareTo(second) == 0; // true
```

`equals` xét cả giá trị biểu diễn và scale. `compareTo` so sánh theo giá trị số.

Điều đó ảnh hưởng:

- Assertion trong kiểm thử.
- So sánh giá trị trước và sau khi lưu.
- Dùng BigDecimal làm khóa trong Map hoặc phần tử Set.
- Phát hiện thay đổi trong ứng dụng.

Nếu hợp đồng chỉ yêu cầu cùng giá trị số, dùng so sánh phù hợp thay vì cho rằng đọc lại scale khác là mất độ chính xác.

Nếu hợp đồng yêu cầu scale 2, hãy kiểm tra riêng:

```java
if (expected.compareTo(actual) != 0) {
    throw new AssertionError("numeric value differs");
}

if (actual.scale() != 2) {
    throw new AssertionError("scale differs");
}
```

Chỉ áp dụng kiểm tra scale như trên khi đó là yêu cầu của lớp đang được kiểm chứng. Scale nhận từ driver và biểu thức SQL cần được xác nhận trong môi trường thực tế, không suy luận từ mọi trường hợp đơn giản.

## 10. SQL cũng có thể làm thay đổi độ chính xác

Ngay cả khi cột gốc là DECIMAL, biểu thức SQL có quy tắc kiểu riêng:

```sql
SELECT quantity * unit_price AS line_total
FROM order_items
```

Precision và scale của `line_total` phụ thuộc quy tắc tính kiểu của cơ sở dữ liệu.

Tương tự:

```sql
SELECT SUM(unit_price) AS total_price
FROM product_prices
```

và:

```sql
SELECT AVG(unit_price) AS average_price
FROM product_prices
```

có thể trả metadata và scale khác cột nguồn.

Cần chú ý:

- Phép chia số nguyên có thể mất phần thập phân trước khi kết quả được CAST.
- CAST về DECIMAL hẹp hơn có thể làm tròn hoặc gây lỗi.
- Trộn DECIMAL với một toán hạng gần đúng có thể thay đổi kiểu tính toán.
- SUM trên tập không có giá trị phù hợp có thể trả NULL.
- COALESCE hoặc literal số cũng tham gia quy tắc suy luận kiểu của hệ quản trị.

Đọc kết quả bằng BigDecimal giúp tránh một lần chuyển sang double ở Java, nhưng không đảo ngược những gì biểu thức SQL đã làm.

Nếu cần một scale đầu ra cố định từ phép tổng hợp, hãy thiết kế SQL và bước chuẩn hóa Java theo một hợp đồng rõ, rồi kiểm chứng với dialect thực tế.

## 11. Phân biệt NULL và 0

`BigDecimal.ZERO` là giá trị số 0. Java `null` và SQL NULL biểu diễn sự vắng mặt của giá trị theo mô hình ứng dụng.

Không nên tự đổi:

```text
NULL -> 0
```

chỉ để tránh kiểm tra null nếu hai trạng thái có ý nghĩa khác nhau.

Handler đọc bằng `getBigDecimal` có thể nhận `null` cho SQL NULL. Ứng dụng cần xử lý theo hợp đồng của cột hoặc biểu thức.

Ở chiều ghi:

```xml
#{unitPrice,jdbcType=DECIMAL}
```

cung cấp kiểu JDBC rõ ràng khi giá trị là `null`. Nhưng nếu cột không cho NULL hoặc nghiệp vụ yêu cầu giá, service vẫn phải từ chối đầu vào thiếu.

Đối với SUM hoặc AVG, việc mặc định kết quả vắng thành 0 cũng cần là quyết định nghiệp vụ, không phải một tác dụng phụ của handler.

## 12. Định dạng và truyền dữ liệu ra ngoài

Một giá trị BigDecimal có thể được hiển thị dưới dạng khoa học bởi cách biểu diễn chuỗi phù hợp:

```java
BigDecimal value = new BigDecimal("1E+3");

String first = value.toString();      // 1E+3
String second = value.toPlainString(); // 1000
```

Điều này không tự có nghĩa giá trị bị sai. Tuy nhiên, hệ thống nhận có thể có hợp đồng định dạng khác.

`stripTrailingZeros()` cũng có thể thay đổi scale và làm biểu diễn khoa học xuất hiện. Không dùng nó rồi giả định giá trị vẫn giữ một scale cố định để xuất báo cáo.

Nếu cần hiển thị `1000.00`, hãy áp dụng một quy tắc định dạng hoặc scale cụ thể ở lớp đầu ra. Định dạng hiển thị không nên thay đổi giá trị dùng cho tính toán ngoài chủ định.

### Cẩn thận với JSON và hệ thống dùng double

Nếu một giá trị đi qua một bên chỉ dùng số gần đúng, chữ số có thể bị mất trước khi tới Java hoặc sau khi rời Java.

Một hợp đồng API có thể dùng biểu diễn thập phân dạng chuỗi hoặc cấu hình xử lý số chính xác, tùy nhu cầu của các bên. Điều quan trọng là không có bước ngầm chuyển qua double trên đường đi rồi coi BigDecimal ở lớp lưu trữ là đủ bảo đảm.

Tương tự, khi đọc dữ liệu từ file hoặc hệ thống ngoài, cần quy định dấu thập phân, dấu phân nhóm và định dạng khoa học, thay vì thay ký tự tùy tiện.

## 13. Khi nào cần TypeHandler tùy chỉnh?

Với `BigDecimal` và cột DECIMAL thông thường, handler có sẵn thường đủ. Phần kiểm tra scale và giới hạn có thể đặt trong một bộ chuẩn hóa theo miền dữ liệu trước khi gọi Mapper.

Handler tùy chỉnh có thể phù hợp khi:

- Hệ thống cũ lưu một đại lượng dưới một biểu diễn khác.
- Có quy tắc chuyển đổi lưu trữ áp dụng nhất quán cho một kiểu giá trị riêng.
- Cần xử lý một kiểu JDBC đặc thù.

Nếu viết handler làm tròn, cần trả lời rõ:

1. Nó áp dụng cho cột nào?
2. Scale và rounding mode là gì?
3. Giá trị vượt giới hạn bị từ chối hay chuyển đổi?
4. Chiều đọc có thay đổi giá trị không?
5. Có ảnh hưởng các BigDecimal mang đại lượng khác không?

Một kiểu miền dữ liệu riêng có thể giúp khoanh phạm vi quy tắc tốt hơn việc thay đổi toàn cục mọi BigDecimal.

Không nên dùng handler để che lỗi schema, âm thầm cắt số hoặc biến dữ liệu không hợp lệ thành một giá trị mặc định.

## 14. Kiểm chứng toàn bộ đường đi giá trị

Các trường hợp nên bao phủ cho cột `DECIMAL(12,2)` và chính sách tương ứng:

| Nhóm | Giá trị hoặc tình huống |
| --- | --- |
| Giá trị đơn giản | `0`, `1.20`, `1234.56`. |
| Scale đầu vào khác nhau | `1`, `1.2`, `1.2000`. |
| Cần làm tròn | `1.234`, `1.235`, các điểm giữa theo rounding mode. |
| Biên precision | `9999999999.99` và giá trị vượt biên. |
| Âm | Được phép hay bị từ chối theo đại lượng. |
| Null | Phân biệt rõ với 0. |
| Tính toán | Chia không hữu hạn, tổng nhiều dòng, kết quả trung gian nhiều scale. |
| SQL | CAST, SUM, AVG và biểu thức có kiểu khác. |
| Đầu ra | Chuỗi thường, biểu diễn khoa học, dữ liệu qua API. |

Không chỉ làm round trip “ghi rồi đọc bằng cùng mapping”. Hãy kiểm tra độc lập:

- Giá trị Java ngay trước khi gọi Mapper.
- Kiểu và giá trị được bind.
- Giá trị thực tế trong cột.
- Giá trị đọc bằng handler.
- Quy tắc so sánh theo số và theo scale.
- Giá trị cuối khi trả ra hệ thống khác.

Nếu cả hai chiều cùng làm tròn sai giống nhau, round trip có thể không phát hiện việc dữ liệu ban đầu đã bị thay đổi.

Kiểm thử với cơ sở dữ liệu và JDBC driver thực tế cần thiết để xác nhận hành vi vượt scale, vượt precision, NULL và metadata kết quả.

## 15. Các nguyên tắc cần giữ

- Tạo BigDecimal từ nguồn thập phân chính xác, tránh đưa phép tính double vào giữa.
- Chọn DECIMAL hoặc NUMERIC phù hợp thay vì dựa vào cột gần đúng.
- Đồng bộ precision, scale và chính sách làm tròn theo từng đại lượng.
- Dùng kết quả trả về của các phép toán BigDecimal.
- Để handler chuẩn truyền giá trị qua JDBC, đồng thời xác thực ở ranh giới nghiệp vụ.
- Phân biệt giá trị số, scale và định dạng hiển thị.
- Kiểm chứng cả đầu vào, phép tính Java, SQL và dữ liệu đầu ra.

Giữ độ chính xác là một hợp đồng xuyên suốt. BigDecimal và TypeHandler phù hợp cung cấp nền tảng ở phía Java–JDBC; schema, phép tính và chính sách làm tròn rõ ràng mới giúp giá trị giữ đúng ý nghĩa từ đầu đến cuối.
