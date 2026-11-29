# Đối chiếu tên, thứ tự và kiểu đối số constructor

## 1. Vì sao cần kiểm tra cả ba yếu tố

Một đối tượng bất biến thường nhận dữ liệu ban đầu qua constructor và không cung cấp setter. Khi đọc dữ liệu bằng MyBatis, ánh xạ constructor phải trả lời chính xác ba câu hỏi: lấy giá trị từ cột nào, đặt giá trị vào đối số nào, và dùng kiểu Java nào để gọi constructor.

Một truy vấn chạy thành công chưa chứng minh đối tượng được tạo đúng. Nếu hai đối số cùng kiểu bị đảo chỗ, Java vẫn có thể tạo đối tượng, nhưng ý nghĩa nghiệp vụ đã sai. Ví dụ, mã kho nguồn và mã kho đích đều là `String`; hoán đổi chúng không gây lỗi kiểu dữ liệu.

Bài học này tập trung vào `<constructor>` tường minh trong `resultMap`. Mục tiêu là đọc một chữ ký constructor và viết được bảng đối chiếu giữa kết quả SQL, khai báo XML và đối số Java trước khi tìm lỗi ở những phần khác của Mapper.

## 2. Ba loại tên có nhiệm vụ khác nhau

Xét mô hình đọc tồn kho sau:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public final class StockSummary {
    private final Long warehouseId;
    private final String sku;
    private final Integer availableQty;

    public StockSummary(
            @Param("warehouseId") Long warehouseId,
            @Param("sku") String sku,
            @Param("availableQty") Integer availableQty) {
        this.warehouseId = warehouseId;
        this.sku = sku;
        this.availableQty = availableQty;
    }

    public Long getWarehouseId() {
        return warehouseId;
    }

    public String getSku() {
        return sku;
    }

    public Integer getAvailableQty() {
        return availableQty;
    }
}
```

Giả sử kết quả SQL có một hàng:

| warehouse_id | sku | available_qty |
| --- | --- | --- |
| 71 | BOOK-JAVA | 18 |

Bảng đối chiếu cần có là:

| Vị trí trong constructor | Tên đối số | Kiểu Java | Nhãn cột kết quả | Giá trị ví dụ |
| --- | --- | --- | --- | --- |
| 1 | `warehouseId` | `Long` | `warehouse_id` | `71L` |
| 2 | `sku` | `String` | `sku` | `"BOOK-JAVA"` |
| 3 | `availableQty` | `Integer` | `available_qty` | `18` |

`column` trong XML xác định cột hoặc nhãn cột của kết quả truy vấn. `name` xác định tên tham số constructor khi sử dụng ánh xạ theo tên. `javaType` xác định kiểu Java của đối số. Tên field, tên tham số và tên cột có thể khác nhau; người viết Mapper cần nối chúng có chủ đích. [Tài liệu MyBatis về constructor](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Trong ví dụ, `@Param` được đặt trên tham số **constructor**. Annotation này không phải annotation trên phương thức Mapper để đặt tên dữ liệu đầu vào truy vấn; vị trí đặt annotation quyết định nó mô tả đối tượng nào.

## 3. Ánh xạ theo vị trí

Khi không khai báo `name`, giữ thứ tự các phần tử constructor tương ứng với chữ ký Java:

```xml
<resultMap id="stockSummaryByPosition"
           type="example.inventory.StockSummary"
           autoMapping="false">
  <constructor>
    <idArg column="warehouse_id" javaType="java.lang.Long"/>
    <arg column="sku" javaType="java.lang.String"/>
    <arg column="available_qty" javaType="java.lang.Integer"/>
  </constructor>
</resultMap>

<select id="findSummaryByPosition"
        resultMap="stockSummaryByPosition">
  SELECT available_qty, sku, warehouse_id
  FROM inventory_stock
  WHERE warehouse_id = #{warehouseId}
    AND sku = #{sku}
</select>
```

Chuỗi kiểu đối số ở đây là `(Long, String, Integer)`. Các phần tử XML được viết theo thứ tự đó để khớp với constructor đã khai báo. `idArg` vẫn chiếm một vị trí đối số; nó đồng thời đánh dấu thành phần định danh trong ánh xạ kết quả.

Lưu ý thứ tự cột trong `SELECT` đang là `available_qty`, `sku`, `warehouse_id`. Mapping tường minh ở trên vẫn nối từng giá trị thông qua `column`; thứ tự cột SQL không phải thứ tự các đối số constructor trong ví dụ này. Không cần đổi vị trí cột SQL chỉ để mô phỏng chữ ký Java.

Ngược lại, nếu giữ `idArg` đầu tiên nhưng đảo hai `arg` thành `available_qty`, `sku` mà không có tên đối số, chuỗi kiểu trở thành `(Long, Integer, String)`. Nó không còn mô tả constructor của `StockSummary`. Việc một giá trị số có thể được gán hoặc chuyển đổi trong một biểu thức Java thông thường không phải bằng chứng rằng MyBatis đã tìm được đúng chữ ký constructor bằng reflection.

## 4. Ánh xạ theo tên đối số

Với tên tham số constructor khả dụng, có thể ghi rõ `name` cho mọi đối số:

```xml
<resultMap id="stockSummaryByName"
           type="example.inventory.StockSummary"
           autoMapping="false">
  <constructor>
    <idArg name="warehouseId"
           column="warehouse_id"
           javaType="java.lang.Long"/>
    <arg name="availableQty"
         column="available_qty"
         javaType="java.lang.Integer"/>
    <arg name="sku"
         column="sku"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Thứ tự XML được cố ý viết khác thứ tự constructor. Các tên `availableQty`, `warehouseId`, `sku` là những tên đã đặt bằng `@Param` trong lớp Java. MyBatis hỗ trợ đối chiếu tên để sắp xếp các mapping theo constructor tương ứng; phần xây dựng `ResultMap` cũng kiểm tra sự phù hợp của tên và kiểu đối số. [Mã nguồn chính thức của ResultMap](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/mapping/ResultMap.html).

Đối chiếu theo tên vẫn cần đúng kiểu. `name="warehouseId"` đi cùng `javaType="java.lang.String"` không mô tả tham số `Long warehouseId` trong ví dụ. Tên đúng không bù cho kiểu sai.

Có hai cách cung cấp tên mà MyBatis có thể dùng cho trường hợp này: đặt `@Param` trên tham số constructor, hoặc giữ tên tham số thực khi biên dịch bằng `-parameters` và bật `useActualParamName`. Ví dụ trong bài chọn `@Param` để mối liên hệ được nhìn thấy ngay trong mã nguồn. [Hướng dẫn ánh xạ constructor theo tên](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Nếu chọn tên thực từ bytecode, cần bảo đảm cấu hình biên dịch được áp dụng trong bản build đang chạy. Việc IDE hiển thị tên `warehouseId` trong mã nguồn không chứng minh reflection nhận được tên đó trong artifact đã triển khai. Ảnh hưởng của thông tin tên tham số khi biên dịch cần được kiểm tra riêng khi dùng lựa chọn này.

## 5. Không đồng nhất kiểu Java và kiểu JDBC

Ba lớp thông tin sau xuất hiện cùng nhau nhưng giải quyết những câu hỏi khác nhau:

| Thông tin | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Kiểu hoặc nhãn cột SQL | Giá trị nào được truy vấn trả về? | `available_qty` |
| Kiểu JDBC | Driver biểu diễn cột theo loại dữ liệu nào? | `INTEGER` |
| Kiểu đối số Java | Constructor cần nhận đối tượng hoặc giá trị kiểu gì? | `java.lang.Integer` |

Trong `javaType`, dùng tên lớp đầy đủ khi muốn tránh nhầm alias:

```xml
<arg column="available_qty" javaType="java.lang.Integer"/>
```

Với constructor nhận primitive `int`, có thể biểu diễn kiểu primitive bằng alias `_int`:

```xml
<arg column="available_qty" javaType="_int"/>
```

Trong hệ alias có sẵn của MyBatis, `int` ánh xạ tới `Integer`, còn `_int` ánh xạ tới primitive `int`; tương tự cần phân biệt `long` và `_long`. Vì vậy không nên đọc `javaType="int"` theo trực giác rằng đây chắc chắn là primitive Java. [Bảng type alias của MyBatis](https://mybatis.org/mybatis-3/configuration.html#typeAliases).

Ví dụ constructor sau khác chữ ký ban đầu:

```java
public StockSummary(Long warehouseId, String sku, int availableQty) {
    // ...
}
```

Khi sửa lớp sang chữ ký này, phải kiểm tra lại mapping, trường hợp `SQL NULL`, và quy tắc nghiệp vụ của số lượng tồn kho. Primitive không biểu diễn được `null`; wrapper cho phép biểu diễn sự vắng mặt nhưng ứng dụng vẫn cần quyết định sự vắng mặt có hợp lệ hay không. Không đổi `null` thành `0` chỉ để tránh lỗi nếu hai giá trị mang ý nghĩa khác nhau.

`TypeHandler` chịu trách nhiệm đọc giá trị JDBC sang kiểu Java phù hợp. Nếu cần kiểu nghiệp vụ riêng như `Sku`, khai báo handler và constructor cho chính kiểu đó; chỉ đổi chuỗi `javaType` không tự tạo được cách chuyển một cột `VARCHAR` thành đối tượng nghiệp vụ.

## 6. Lỗi đảo đối số cùng kiểu khó phát hiện hơn lỗi constructor

Xét một mô hình hiển thị tuyến vận chuyển:

```java
package example.shipping;

import org.apache.ibatis.annotations.Param;

public final class RouteLabel {
    private final String originCode;
    private final String destinationCode;

    public RouteLabel(
            @Param("originCode") String originCode,
            @Param("destinationCode") String destinationCode) {
        this.originCode = originCode;
        this.destinationCode = destinationCode;
    }

    public String getOriginCode() {
        return originCode;
    }

    public String getDestinationCode() {
        return destinationCode;
    }
}
```

Mapping theo vị trí bị viết nhầm:

```xml
<resultMap id="wrongRoute" type="example.shipping.RouteLabel">
  <constructor>
    <arg column="destination_code" javaType="java.lang.String"/>
    <arg column="origin_code" javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Giả sử dữ liệu là `origin_code='SGN'`, `destination_code='HAN'`. Chuỗi kiểu vẫn là `(String, String)`, nên chữ ký constructor không giúp phát hiện sự hoán đổi ý nghĩa. Đối tượng có thể mang `originCode="HAN"` và `destinationCode="SGN"`.

Một mapping thể hiện ý định rõ hơn là:

```xml
<resultMap id="routeLabel" type="example.shipping.RouteLabel"
           autoMapping="false">
  <constructor>
    <arg name="originCode" column="origin_code"
         javaType="java.lang.String"/>
    <arg name="destinationCode" column="destination_code"
         javaType="java.lang.String"/>
  </constructor>
</resultMap>
```

Tuy nhiên, khai báo tên không thay việc đối chiếu nghiệp vụ. Nếu người viết gắn `name="originCode"` với `column="destination_code"`, mapping vẫn diễn đạt sai ý định. Cần kiểm tra cả liên kết `column → name`, không chỉ kiểm tra XML có đủ thuộc tính hay không.

## 7. Phân biệt ánh xạ constructor tường minh và tự động

Ví dụ trong bài đều dùng `<constructor>` với từng `arg` hoặc `idArg`. Khi truy vấn sử dụng `resultType` và dựa vào tự động ánh xạ constructor, cơ chế lựa chọn constructor, nhận diện tên và đối chiếu cột còn phụ thuộc cấu hình tương ứng.

`argNameBasedConstructorAutoMapping` là một setting dành cho tự động ánh xạ constructor theo tên. Không nên dùng setting này để suy ra rằng mọi lỗi trong một `<constructor>` tường minh đã được xử lý. Tương tự, `useActualParamName` mô tả khả năng dùng tên thực của tham số; nó không sửa một `name` viết sai trong XML. [Danh sách settings của MyBatis](https://mybatis.org/mybatis-3/configuration.html#settings).

Với một mô hình đọc bất biến cần hợp đồng rõ ràng giữa SQL và Java, bảng đối chiếu cùng `resultMap` tường minh là điểm bắt đầu dễ kiểm tra. Sau khi hợp đồng đã đúng, mới cân nhắc giảm khai báo bằng cơ chế tự động trong những truy vấn phù hợp.

## 8. Cách khoanh vùng khi ánh xạ gặp lỗi

Đọc lỗi cùng tên mapped statement và `resultMap` đang dùng, sau đó kiểm tra theo thứ tự dữ liệu đi qua:

1. **Xác nhận lớp kết quả.** `type` phải trỏ tới lớp đang được triển khai, kể cả package và phiên bản artifact.
2. **Ghi lại chữ ký constructor.** Liệt kê số lượng đối số, thứ tự, tên và kiểu thực; chú ý wrapper, primitive và overload.
3. **Đối chiếu kết quả SQL.** Mỗi `column` phải tồn tại dưới nhãn được trả về; truy vấn JOIN nên đặt alias rõ ràng để tránh nhãn trùng.
4. **Đối chiếu mapping.** Không có `name` thì kiểm tra thứ tự XML. Có `name` thì kiểm tra tên khả dụng, tên chính xác và kiểu đi kèm.
5. **Kiểm tra giá trị thực.** Một hàng có `NULL`, giá trị vượt miền kiểu số, hay mã nghiệp vụ không hợp lệ có thể làm việc tạo đối tượng thất bại dù chữ ký đúng.
6. **Kiểm tra constructor.** Nếu constructor chủ động ném ngoại lệ khi dữ liệu vi phạm bất biến, đọc nguyên nhân gốc thay vì kết luận MyBatis không tìm được constructor.

| Dấu hiệu quan sát được | Điểm cần kiểm tra trước |
| --- | --- |
| Không tìm được constructor phù hợp | Số đối số, chuỗi kiểu, wrapper/primitive, overload |
| Báo không tìm được tên đối số | `name`, `@Param`, thông tin tên trong bản build |
| Đối tượng được tạo nhưng hai giá trị bị hoán đổi | Liên kết `column → đối số`, nhất là các đối số cùng kiểu |
| Chỉ lỗi với một số bản ghi | `NULL`, miền giá trị, handler và kiểm tra trong constructor |
| Chạy trong IDE nhưng lỗi ở môi trường triển khai | Artifact, classpath và cấu hình giữ tên tham số |

## 9. Thiết kế dữ liệu kiểm chứng có thể phát hiện hoán đổi

Khi chuẩn bị kiểm thử tích hợp cho Mapper, chọn dữ liệu có thể phân biệt từng vai trò. Hai mã kho đều là `"A"` sẽ che lỗi đảo vị trí; `"SGN"` và `"HAN"` cho phép kiểm tra từng trường một cách rõ ràng.

Với `StockSummary`, một bộ kỳ vọng có thể được mô tả như sau:

```java
StockSummary summary = mapper.findSummaryByPosition(71L, "BOOK-JAVA");

// Các kiểm tra minh họa cần thực hiện trong bộ kiểm thử của ứng dụng:
assertEquals(Long.valueOf(71L), summary.getWarehouseId());
assertEquals("BOOK-JAVA", summary.getSku());
assertEquals(Integer.valueOf(18), summary.getAvailableQty());
```

Chỉ kiểm tra `summary != null` không xác nhận được bảng đối chiếu. Ngoài hàng thông thường, cần lựa chọn tình huống `NULL` phù hợp schema, chuỗi khác nhau ở các đối số cùng kiểu, và giá trị biên của kiểu số. Mỗi tình huống nhằm xác nhận một phần của hợp đồng SQL–constructor, không chỉ xác nhận câu truy vấn trả về hàng.

## 10. Checklist khi sửa constructor hoặc Mapper

- Mỗi đối số constructor có nguồn giá trị rõ ràng từ kết quả truy vấn.
- `column` đúng nhãn cột; `name` đúng tham số Java khi dùng đối chiếu tên.
- Mapping theo vị trí giữ đúng thứ tự đối số của chữ ký constructor.
- Mapping theo tên cung cấp tên khả dụng và kiểu phù hợp cho từng đối số.
- `javaType` phân biệt chính xác primitive, wrapper và kiểu nghiệp vụ.
- Dữ liệu có `NULL` phù hợp với mô hình Java và bất biến của đối tượng.
- Các đối số cùng kiểu được kiểm chứng bằng những giá trị có thể phân biệt.
- Khi thay constructor, xem XML, handler và dữ liệu kỳ vọng như các phần của cùng một hợp đồng truy cập dữ liệu.
