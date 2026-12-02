# Khả năng tuần tự hóa và hợp đồng của giá trị cache

Một truy vấn MyBatis có thể ánh xạ đúng SQL thành đối tượng Java nhưng vẫn gặp lỗi khi kết quả được đưa vào cache cấp hai. Nguyên nhân thường nằm ở một thuộc tính con không thể tuần tự hóa hoặc ở giả định sai rằng cache luôn trả đúng đối tượng Java ban đầu.

Khi thiết kế giá trị cache, cần xác định hai điều: toàn bộ dữ liệu được lưu có thể đi qua cơ chế lưu trữ của cache hay không, và kết quả lấy từ cache có giữ đúng ý nghĩa của kết quả truy vấn ban đầu hay không. Đây là một phần của hợp đồng dữ liệu giữa Mapper, tầng cache và mã nghiệp vụ sử dụng kết quả.

## 1. Khi nào MyBatis cần Serializable?

Phải phân biệt các cơ chế cache:

| Cơ chế | Cách hiểu về giá trị được giữ |
|---|---|
| Local cache của `SqlSession` | Thường giữ tham chiếu kết quả trong bộ nhớ của phiên; không mặc nhiên yêu cầu entity triển khai `Serializable` |
| Cache cấp hai tích hợp, XML `readOnly="false"` | Dùng cơ chế sao chép qua Java serialization; đồ thị giá trị cache phải phù hợp |
| Cache cấp hai tích hợp, XML `readOnly="true"` | Có thể trả cùng tham chiếu; yêu cầu chính là không sửa dữ liệu dùng chung |
| Cache tùy chỉnh hoặc tích hợp bên ngoài | Tuân theo cơ chế lưu trữ, mã hóa và sao chép của triển khai đó |

Với khai báo thông thường:

```xml
<cache/>
```

`readOnly` mặc định là `false`. Một tầng trang trí cache thực hiện serialization khi lưu và deserialization khi lấy để cung cấp bản sao kết quả.

Không nên suy luận rằng “truy vấn chạy được trong một phiên” nghĩa là “giá trị đã đáp ứng hợp đồng của cache cấp hai”. Lỗi có thể chỉ xuất hiện khi vùng thay đổi cache đang chờ được công bố ở cuối giao dịch hoặc cuối phiên.

## 2. Serializable áp dụng cho cả đồ thị đối tượng

Xét một model kết quả:

```text
Danh sách kết quả
    |
    +-- ProductView
            +-- Long id
            +-- String name
            +-- BigDecimal price
            +-- CategoryView category
                    +-- Long id
                    +-- String name
```

Nếu `ProductView` triển khai `Serializable` nhưng `CategoryView` không triển khai, serialization vẫn có thể thất bại khi gặp một `category` khác `null`.

Java serialization đi theo các trường instance không bị loại khỏi quá trình tuần tự hóa. Các phần tử trong collection, giá trị trong map và những đối tượng con tiếp tục được tham chiếu cũng là một phần của đồ thị cần kiểm tra.

Các kiểu dữ liệu thông dụng như `String`, các wrapper số và `BigDecimal` hỗ trợ serialization. Tuy nhiên, một thuộc tính tự định nghĩa, một đối tượng quản lý tài nguyên hoặc một collection chứa phần tử không phù hợp vẫn có thể làm cả giá trị cache thất bại.

### 2.1. Một model phù hợp cho ví dụ đọc dữ liệu

```java
package example.catalog;

import java.io.Serializable;
import java.math.BigDecimal;

public class ProductView implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;
    private CategoryView category;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

```java
package example.catalog;

import java.io.Serializable;

public class CategoryView implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Hai lớp đều có constructor không tham số ngầm định và các accessor để dùng với cách ánh xạ JavaBean thông thường của MyBatis. `serialVersionUID` thể hiện phiên bản serialization được khai báo của mỗi lớp; nó không biến các trường con không phù hợp thành có thể tuần tự hóa.

### 2.2. Mảng, collection và map không che được lỗi ở phần tử

Ví dụ một `ArrayList` là đối tượng có thể tuần tự hóa, nhưng không bảo đảm mọi thứ nằm trong nó cũng vậy:

```java
List<Object> values = new ArrayList<>();
values.add("Tên sản phẩm");
values.add(new Object()); // Đối tượng này không triển khai Serializable.
```

Khi serialization đi tới phần tử thứ hai, quá trình có thể ném `NotSerializableException`. Tương tự, `Map<String, Object>` cho phép đưa nhiều kiểu dữ liệu vào nhưng không cung cấp một hợp đồng serialization chặt chẽ.

Với dữ liệu cache quan trọng, model có kiểu rõ ràng thường dễ kiểm soát hơn một đồ thị `Map<String, Object>` được mở rộng tùy ý.

## 3. Cache thường giữ kết quả ánh xạ, không chỉ kiểu trả về bề ngoài của Mapper

Khi phân tích một phương thức Mapper, cần xem dữ liệu thực sự được Executor đưa vào cache. Với truy vấn thông thường, đó thường là danh sách các đối tượng đã được ánh xạ, ngay cả khi API của Mapper trả một đối tượng đơn.

```java
ProductView findById(@Param("id") long id);
```

Việc chữ ký trả về một `ProductView` không có nghĩa chỉ cần kiểm tra tên lớp đó. Phải kiểm tra mọi giá trị trong kết quả ánh xạ và toàn bộ đối tượng con có thể được tạo bởi `resultMap`.

Điều này đặc biệt quan trọng khi có `<association>`, `<collection>`, các cột dùng `TypeHandler` tùy chỉnh hoặc model có thuộc tính kiểu giao diện. Kiểu khai báo có thể trông đơn giản nhưng giá trị runtime lại là một kiểu triển khai khác.

Ví dụ một `TypeHandler` trả về một đối tượng tiền tệ tự định nghĩa: ánh xạ JDBC thành công không tự bảo đảm đối tượng đó phù hợp để lưu vào cache đọc/ghi.

## 4. Hợp đồng mạnh hơn việc “không ném exception”

Một giá trị cache tốt cần giữ được ý nghĩa dữ liệu sau một vòng lưu và lấy lại:

```text
Kết quả Mapper
    --> serialize
    --> lưu trong cache
    --> deserialize
    --> kết quả sử dụng được với cùng ý nghĩa nghiệp vụ
```

Những thuộc tính nên được kiểm tra gồm:

- Các trường dữ liệu cần cho nghiệp vụ được bảo toàn.
- Quan hệ lồng nhau và collection vẫn có nội dung đúng.
- Kiểu dữ liệu số, thời gian và các giá trị đặc biệt vẫn được diễn giải nhất quán.
- Mã nghiệp vụ không dựa vào việc nhận cùng một instance Java sau mỗi lần đọc.
- Kết quả không phụ thuộc một kết nối, phiên, request hoặc tài nguyên đã đóng.

Một cache hit nên mang lại dữ liệu tương đương theo hợp đồng nghiệp vụ với một cache miss trong cùng điều kiện dữ liệu. Nếu hai đường trả về những trường khác nhau chỉ vì cách serialize, ứng dụng đã có một lỗi hợp đồng dù không hề có exception.

## 5. Vì sao transient không phải cách sửa mặc định?

Giả sử thêm một trường khó serialize rồi đánh dấu nó là `transient`:

```java
public class ProductView implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private transient String displayLabel;
}
```

`displayLabel` không được Java serialization thông thường lưu như một phần trạng thái đối tượng. Sau khi deserialize, trường này có thể trở về giá trị mặc định thay vì nhãn đã có ở kết quả ban đầu.

Nếu mã nghiệp vụ hoặc giao diện cần `displayLabel`, đường cache miss và cache hit có thể cho hành vi khác nhau. Thêm `transient` chỉ để hết lỗi không giải quyết được yêu cầu dữ liệu.

`transient` phù hợp khi trường thực sự là trạng thái phụ có thể bỏ đi và đã có quy tắc tái tạo nhất quán. Những tài nguyên như kết nối JDBC, session, stream hoặc service của Spring thường nên nằm ngoài model kết quả cache, thay vì được nhét vào entity rồi loại bỏ một phần bằng `transient`.

Trường `static` cũng không phải trạng thái của từng đối tượng được lưu theo cách thông thường. Không dùng nó để mang dữ liệu truy vấn cần đi cùng từng kết quả.

## 6. readOnly và readWrite là hai hợp đồng sử dụng khác nhau

### 6.1. XML `readOnly="false"`: sao chép ở cache cấp hai

```xml
<cache readOnly="false"/>
```

Với cache tích hợp, cơ chế serialization giúp các lần lấy từ cache cấp hai không đơn giản chia sẻ một đối tượng mutable duy nhất. Hai phiên khác nhau có thể nhận hai đối tượng Java khác nhau nhưng có cùng nội dung.

Không nên dùng phép so sánh `==` để kiểm tra dữ liệu cache có đúng hay không. Hãy so sánh những thuộc tính có ý nghĩa hoặc dùng hợp đồng `equals` phù hợp của model.

Cũng không nên suy ra rằng mọi lần gọi Mapper đều nhận một bản sao độc lập. Local cache vẫn có thể trả cùng tham chiếu trong một `SqlSession`, và lần truy vấn đầu tiên có thể trả kết quả gốc trước khi nó được công bố vào cache cấp hai.

### 6.2. XML `readOnly="true"`: ứng dụng phải giữ dữ liệu bất biến

```xml
<cache readOnly="true"/>
```

Chế độ này có thể trả cùng tham chiếu cho nhiều người đọc. Lợi ích là tránh chi phí sao chép qua serialization trong cơ chế mặc định, nhưng trách nhiệm giữ nguyên dữ liệu thuộc về mã ứng dụng.

```java
ProductView product = mapper.findById(10L);
product.setName("Tên tạm để hiển thị");
```

Nếu đối tượng này đến từ vùng cache chỉ đọc dùng chung, việc sửa nó có thể ảnh hưởng những người đọc khác mà không có SQL `UPDATE` nào.

Bất biến cần xét sâu đến các đối tượng con. Một model không có setter nhưng trả trực tiếp `List` có thể sửa vẫn chưa tạo ra hợp đồng bất biến đầy đủ. Một danh sách không sửa được ở lớp ngoài cũng không làm các phần tử mutable bên trong trở thành bất biến.

### 6.3. Tên thuộc tính của annotation có chiều ngược lại

Khi dùng annotation:

```java
@CacheNamespace(readWrite = true)
public interface ProductMapper {
    // Các mapped statement.
}
```

`readWrite=true` thể hiện chế độ đọc/ghi; trong XML, ý định tương ứng là `readOnly=false`. Cần đọc đúng tên thuộc tính thay vì sao chép cùng một giá trị boolean giữa hai hình thức cấu hình.

Không chuyển sang cache chỉ đọc chỉ để tránh `NotSerializableException` nếu chưa kiểm soát việc sửa kết quả ở toàn bộ mã gọi.

## 7. Giá trị có thể thay đổi trước khi được công bố

Cache cấp hai được phối hợp với vòng đời giao dịch. Một kết quả vừa đọc có thể được giữ ở vùng chờ trước khi được lưu vào cache dùng chung.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    ProductView product = mapper.findById(10L);
    product.setName("Nhãn cho riêng màn hình này");

    session.commit();
}
```

Đoạn mã không có câu lệnh cập nhật tên trong cơ sở dữ liệu. Tuy nhiên, nếu đối tượng kết quả đang được giữ để công bố cache bị sửa trước thời điểm đó, giá trị được đưa vào cache có thể chứa dữ liệu đã bị biến đổi trong Java.

Serialization không tự kiểm tra xem từng trường còn đúng với SQL đã chạy hay không. Một model hoàn toàn `Serializable` vẫn có thể chứa dữ liệu sai về nghiệp vụ.

Nên tách DTO phục vụ hiển thị hoặc tính toán khỏi kết quả Mapper khi cần thêm nhãn, dịch tên, che dữ liệu hoặc sửa giá trị theo từng người dùng. Dữ liệu dùng chung trong cache cần có ngữ nghĩa rõ ràng và ổn định.

## 8. Lazy loading, proxy và đồ thị đối tượng

Một kết quả có lazy loading có thể mang proxy hoặc trạng thái tải dữ liệu do MyBatis quản lý. Không nên mặc định rằng mọi proxy đều không serialize được, cũng không nên mặc định rằng serialize thành công nghĩa là mọi truy cập thuộc tính sau đó đều hoạt động như trước.

Cần kiểm chứng những tình huống thực tế:

- Đối tượng được cache trước hay sau khi thuộc tính lazy được tải.
- Kết quả được lấy lại trong một phiên khác hoặc sau khi phiên ban đầu đã đóng.
- Truy cập thuộc tính có phát sinh SQL bổ sung hay yêu cầu cấu hình khôi phục phù hợp không.
- Những lớp proxy và giá trị con thực sự có trong đồ thị runtime.

Khi mục tiêu là cache dữ liệu tra cứu ổn định, một DTO đã tải đủ những trường cần thiết thường tạo hợp đồng dễ hiểu hơn một đồ thị có khả năng phát sinh truy vấn về sau.

Không vì muốn cache mà tải toàn bộ quan hệ của một mô hình lớn. Cần xác định tập dữ liệu đủ dùng rồi thiết kế SQL và `resultMap` tương ứng.

## 9. serialVersionUID và thay đổi model

Khai báo:

```java
private static final long serialVersionUID = 1L;
```

giúp thể hiện rõ phiên bản serialization của lớp. Nếu không khai báo, Java có thể tính UID từ đặc điểm của lớp; một số thay đổi mã có thể làm việc đọc dữ liệu đã serialize trước đó không còn tương thích.

Tuy nhiên, giữ UID bằng 1 không bảo đảm mọi thay đổi model đều an toàn. Thêm hoặc bỏ trường, đổi kiểu dữ liệu và đổi ý nghĩa nghiệp vụ có thể khiến dữ liệu cũ không còn phù hợp, ngay cả khi quá trình đọc không báo lỗi.

Với cache mặc định nằm trong bộ nhớ tiến trình, dữ liệu thường không tồn tại qua lần khởi động lại tiến trình đó. Nhưng nếu dùng cache bên ngoài hoặc cơ chế lưu trữ lâu hơn một lần triển khai, cần xét cả tương thích dữ liệu giữa các phiên bản ứng dụng.

Một chiến lược triển khai có thể cần làm sạch vùng cache hoặc đổi phiên bản vùng/key khi hợp đồng giá trị thay đổi. Không coi `serialVersionUID` là một cơ chế di trú dữ liệu cache hoàn chỉnh.

## 10. Kiểm tra round-trip trước khi kiểm tra MyBatis

Có thể kiểm tra một đồ thị mẫu bằng Java serialization thuần để tìm lỗi ở model trước:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

public final class SerializationProbe {
    private SerializationProbe() {
    }

    public static Object roundTrip(Object value)
            throws IOException, ClassNotFoundException {
        byte[] bytes;

        try (ByteArrayOutputStream buffer = new ByteArrayOutputStream();
             ObjectOutputStream output = new ObjectOutputStream(buffer)) {
            output.writeObject(value);
            output.flush();
            bytes = buffer.toByteArray();
        }

        try (ObjectInputStream input = new ObjectInputStream(
                new ByteArrayInputStream(bytes))) {
            return input.readObject();
        }
    }
}
```

Chuẩn bị một `ProductView` có đủ `category`, các trường tùy chọn và collection thực tế rồi đưa cả danh sách kết quả mẫu qua `roundTrip`. Sau đó kiểm tra nội dung bản đọc lại, không chỉ việc phương thức có ném exception hay không.

Một mẫu dữ liệu có mọi thuộc tính con bằng `null` có thể bỏ sót lỗi. Nên có dữ liệu đại diện cho các nhánh ánh xạ, phần tử collection, giá trị từ `TypeHandler` và trường có thể bị loại bằng `transient`.

Thử nghiệm thuần Java này chỉ kiểm tra cơ chế serialization của đồ thị mẫu. Nó chưa chứng minh Mapper, cấu hình cache và vòng đời giao dịch MyBatis đã đúng.

## 11. Kiểm chứng cache hit bằng phiên mới

Sau khi kiểm tra model, cần một thử nghiệm tích hợp với Mapper thật:

1. Dùng namespace có `<cache readOnly="false"/>`, cấu hình cache được bật và statement cho phép cache cấp hai.
2. Đọc một kết quả đầy đủ trong phiên A, sau đó hoàn tất thành công để công bố entry đang chờ.
3. Mở phiên B độc lập và đọc cùng statement, SQL, tham số tương đương.
4. Xác nhận B có thể nhận từ cache cấp hai bằng quan sát thực thi SQL.
5. Kiểm tra các trường cần thiết, quan hệ con và collection của kết quả B.

Ví dụ ranh giới phiên khi dùng MyBatis trực tiếp:

```java
try (SqlSession sessionA = sqlSessionFactory.openSession()) {
    ProductMapper mapperA = sessionA.getMapper(ProductMapper.class);
    ProductView loaded = mapperA.findById(10L);
    sessionA.commit();
}

try (SqlSession sessionB = sqlSessionFactory.openSession()) {
    ProductMapper mapperB = sessionB.getMapper(ProductMapper.class);
    ProductView cached = mapperB.findById(10L);

    System.out.println(cached.getCategory().getName());
    sessionB.commit();
}
```

Ví dụ giả định sản phẩm có `category` khác `null`. Trong Spring Boot, tạo các ranh giới giao dịch tương đương để tránh thử nghiệm vô tình chỉ dùng cùng local cache của một phiên.

Cũng nên kiểm tra rằng thay đổi trên kết quả nhận từ một lần đọc cấp hai không làm thay đổi kết quả của phiên đọc khác khi dùng chế độ đọc/ghi tích hợp. Phép thử này cần các phiên thực sự độc lập; hai lần gọi trong cùng phiên vẫn có thể dùng cùng tham chiếu cấp một.

## 12. Chẩn đoán các lỗi và dấu hiệu thường gặp

| Dấu hiệu | Điểm cần kiểm tra |
|---|---|
| `NotSerializableException` khi hoàn tất giao dịch | Lớp được nhắc trong nguyên nhân gốc, các phần tử và đối tượng con trong đồ thị kết quả |
| Chỉ một số bản ghi gây lỗi | Những quan hệ hoặc thuộc tính runtime chỉ xuất hiện ở các bản ghi đó |
| Cache hit thiếu một trường mà cache miss có | Trường `transient`, cơ chế serialize tùy chỉnh hoặc trạng thái bị tái tạo khác nhau |
| Đọc từ hai phiên có cùng nội dung nhưng `==` là `false` | Có thể là hành vi sao chép bình thường của cache đọc/ghi |
| Một người đọc sửa kết quả và người khác thấy thay đổi | Cache chỉ đọc dùng chung tham chiếu hoặc mã đang giữ chung đối tượng ở tầng khác |
| Sau triển khai, dữ liệu cache cũ không đọc được | Tương thích lớp, UID, classloader và thời gian sống của cache bên ngoài |
| Lỗi chỉ xuất hiện khi truy cập thuộc tính con | Lazy loading, proxy hoặc giá trị con chưa được kiểm tra trong round-trip |

MyBatis có thể bọc lỗi serialization bên trong một exception của cache hoặc luồng hoàn tất phiên. Cần đọc chuỗi nguyên nhân đến lớp gây lỗi thực sự, thay vì chỉ sửa phương thức Mapper xuất hiện ở đầu stack trace.

## 13. Một hợp đồng giá trị cache dễ duy trì

Một model cache dễ duy trì là model chỉ chứa dữ liệu cần cho truy vấn, có kiểu rõ ràng, không phụ thuộc tài nguyên sống và có quy tắc sử dụng nhất quán. Nếu dùng cache đọc/ghi, toàn bộ đồ thị cần hỗ trợ cơ chế sao chép thực tế; nếu dùng cache chỉ đọc, mã phải giữ tính bất biến sâu của dữ liệu dùng chung.

Khi model hoặc `resultMap` thay đổi, hãy xem lại dữ liệu nào đi vào cache và so sánh hành vi cache miss với cache hit. Kiểm chứng cả tính tuần tự hóa lẫn ý nghĩa nghiệp vụ của kết quả giúp tránh tình trạng truy vấn đúng nhưng dữ liệu lấy lại từ cache lại thiếu, khác hoặc bị biến đổi ngoài ý muốn.
