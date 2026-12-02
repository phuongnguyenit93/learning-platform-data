# Phân biệt metadata ánh xạ với chuyển đổi hoặc tuần tự hóa dữ liệu

Khi Spring Data KeyValue lưu một entity, có ba việc khác nhau thường bị nhầm lẫn: **metadata ánh xạ** mô tả cấu trúc và ý nghĩa của entity; **chuyển đổi dữ liệu** biến một giá trị hoặc kiểu Java sang dạng mà tầng lưu trữ có thể sử dụng; **tuần tự hóa** mã hóa dữ liệu thành định dạng truyền hoặc lưu trữ như JSON hay byte array. Ba việc này có thể phối hợp trong cùng một luồng, nhưng chúng giải quyết những vấn đề khác nhau.

Trong `SPRING_DATA_KEY_VALUE`, metadata giúp Spring Data nhận diện entity, ID và keyspace. Template và adapter phối hợp thực hiện thao tác lưu trữ. Cách chuyển đổi và tuần tự hóa cụ thể phụ thuộc vào converter, adapter và backend được cấu hình. Với `MapKeyValueAdapter`, value có thể được giữ trực tiếp dưới dạng đối tượng trong bộ nhớ nên không nhất thiết phải có bước mã hóa JSON hoặc byte array.

## 1. Ba khái niệm giải quyết ba câu hỏi khác nhau

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Metadata ánh xạ | Entity có cấu trúc gì? Thuộc tính nào là ID? Entity thuộc keyspace nào? Thuộc tính nào được persistence mapping quan tâm? | `@Id`, `@KeySpace`, metadata từ `MappingContext` |
| Chuyển đổi dữ liệu | Một giá trị hoặc kiểu Java được biểu diễn bằng kiểu khác như thế nào? | `Money` thành `BigDecimal`, `String` thành `UUID`, enum thành chuỗi |
| Tuần tự hóa | Dữ liệu được mã hóa thành định dạng nào để truyền hoặc lưu? | Object thành JSON string, JSON thành UTF-8 bytes, object thành BSON |

Metadata mô tả; converter chuyển đổi; serializer mã hóa. Một adapter có thể sử dụng một hoặc nhiều cơ chế trong số đó, tùy hợp đồng và backend.

## 2. Metadata ánh xạ mô tả entity

Spring Data sử dụng metadata để hiểu cấu trúc của lớp miền mà không cần mỗi repository tự viết quy tắc truy cập cho từng thuộc tính. Hạ tầng mapping có thể phân tích lớp, thuộc tính và annotation để tạo mô hình mô tả entity cùng các persistent property.

Ví dụ:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String customerId;
    private BigDecimal total;
    private String status;

    @Transient
    private String displayLabel;

    protected Order() {
    }

    public Order(UUID id, String customerId,
                 BigDecimal total, String status) {
        this.id = id;
        this.customerId = customerId;
        this.total = total;
        this.status = status;
    }
}
```

Từ mô hình này, metadata có thể cho biết:

- Kiểu entity là `Order`.
- Keyspace của entity được chỉ định là `orders`.
- Thuộc tính `id` được đánh dấu `@Id` và đóng vai trò định danh bản ghi.
- `customerId`, `total` và `status` là các thuộc tính dữ liệu của entity.
- `displayLabel` được đánh dấu `@Transient`, nên không thuộc dữ liệu persistence theo quy tắc mapping của Spring Data.

Metadata không tự biến `UUID` thành chuỗi, không tạo JSON và cũng không ghi dữ liệu xuống backend. Nó cung cấp thông tin để các thành phần mapping và lưu trữ biết cần xử lý entity ra sao.

### Metadata không đồng nghĩa với schema của cơ sở dữ liệu

Trong một số hệ quản trị, metadata có thể được dùng để tạo hoặc kiểm tra schema. Với mô hình KeyValue, không có một schema quan hệ chung mà Spring Data tự tạo cho mọi adapter. `@KeySpace("orders")` chỉ định keyspace theo quy tắc KeyValue; nó không tự tạo bảng SQL tên `orders`, index cho `customerId` hoặc ràng buộc khóa ngoại.

Tương tự, `@Id` xác định thuộc tính định danh entity trong mapping. Nó không có nghĩa backend nào cũng tự tạo một unique index vật lý theo cùng cách. Ý nghĩa lưu trữ cuối cùng phụ thuộc vào adapter và backend.

## 3. Chuyển đổi dữ liệu thay đổi cách biểu diễn giá trị

Chuyển đổi thường diễn ra giữa hai kiểu dữ liệu. Ví dụ, domain model có thể dùng kiểu `Money` để biểu diễn số tiền và đơn vị tiền tệ, trong khi tầng lưu trữ hoặc giao thức backend cần một kiểu đơn giản hơn.

```java
import java.math.BigDecimal;

public class Money {

    private final BigDecimal amount;
    private final String currency;

    public Money(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrency() {
        return currency;
    }
}
```

Một converter có thể chuyển `Money` thành chuỗi có quy ước rõ ràng:

```java
import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.WritingConverter;

@WritingConverter
public class MoneyToStringConverter
        implements Converter<Money, String> {

    @Override
    public String convert(Money source) {
        return source.getAmount().toPlainString()
                + " " + source.getCurrency();
    }
}
```

Converter theo chiều đọc có thể khôi phục kiểu miền:

```java
import java.math.BigDecimal;

import org.springframework.core.convert.converter.Converter;
import org.springframework.data.convert.ReadingConverter;

@ReadingConverter
public class StringToMoneyConverter
        implements Converter<String, Money> {

    @Override
    public Money convert(String source) {
        String[] parts = source.split(" ", 2);
        return new Money(new BigDecimal(parts[0]), parts[1]);
    }
}
```

`@WritingConverter` và `@ReadingConverter` mô tả chiều chuyển đổi khi được đăng ký trong cơ chế custom conversions mà mapping infrastructure sử dụng. Chỉ khai báo lớp converter chưa có nghĩa Spring tự động áp dụng nó; converter phải được đăng ký với cấu hình mapping/conversion phù hợp của adapter hoặc ứng dụng.

Chuyển đổi cần bảo toàn ý nghĩa dữ liệu. Ví dụ trên giả định chuỗi luôn có dạng `amount currency`. Trong ứng dụng thực tế, cần kiểm tra đầu vào, xử lý định dạng không hợp lệ và thống nhất quy ước số thập phân, mã tiền tệ cũng như phiên bản dữ liệu.

## 4. Tuần tự hóa mã hóa dữ liệu thành định dạng lưu trữ hoặc truyền tải

Tuần tự hóa thường biến một object hoặc cấu trúc dữ liệu thành chuỗi hay dãy byte. Ví dụ với Jackson:

```java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper objectMapper = new ObjectMapper();

byte[] payload = objectMapper.writeValueAsBytes(order);
Order restored = objectMapper.readValue(payload, Order.class);
```

Ở đây, `writeValueAsBytes` tạo payload JSON dưới dạng byte array; `readValue` giải mã payload và tạo object Java. Việc serializer dùng tên property nào, xử lý kiểu ngày giờ ra sao hoặc ghi thông tin kiểu đa hình thế nào phụ thuộc cấu hình serializer và module đi kèm.

Serializer không nhất thiết biết `Order` thuộc keyspace `orders` hay thuộc tính nào là key theo quy tắc Spring Data KeyValue. Các thông tin đó thuộc metadata và adapter. Ngược lại, metadata không quy định JSON phải có dấu ngoặc, tên field hay encoding UTF-8 nào.

Không phải mọi adapter đều cần tuần tự hóa. Nếu adapter lưu object trực tiếp trong Map ở cùng tiến trình, value có thể được giữ như một tham chiếu object và không cần tạo JSON bytes. Một backend giao tiếp qua mạng hoặc lưu byte có thể cần serializer/codec riêng. Cần kiểm tra ranh giới thực tế nơi adapter chuyển object thành định dạng backend yêu cầu.

## 5. Một luồng lưu trữ có thể kết hợp cả ba

Giả sử ứng dụng lưu một `Order` có ID là `UUID`, keyspace `orders`, và trường `total` có kiểu miền `Money`. Luồng khái niệm có thể diễn ra như sau:

```mermaid
flowchart TD
    A[Order domain object] --> B[Mapping metadata]
    B --> C[Nhận diện entity, keyspace, ID và persistent properties]
    C --> D[Conversion]
    D --> E[Chuyển Money hoặc kiểu đặc biệt sang kiểu lưu trữ]
    E --> F{Adapter/backend cần payload bytes?}
    F -->|Có| G[Serialization: JSON hoặc binary]
    F -->|Không| H[Giữ object hoặc cấu trúc giá trị]
    G --> I[Backend]
    H --> I
```

Các bước có thể được triển khai khác nhau tùy adapter. Sơ đồ giúp phân biệt mục đích từng bước, không phải cam kết rằng mọi `KeyValueTemplate` đều gọi một serializer cụ thể hoặc luôn chuyển entity thành JSON.

Ở chiều đọc, dữ liệu đi theo hướng ngược lại: adapter lấy value; nếu value là payload đã mã hóa thì serializer giải mã; mapping/conversion khôi phục các kiểu thuộc tính; metadata cho biết cách tạo entity, nhận diện kiểu và diễn giải ID/keyspace. Thứ tự chính xác và thành phần đảm nhiệm từng bước phụ thuộc triển khai.

## 6. So sánh qua một ví dụ cụ thể

Giả sử entity có dữ liệu:

```text
Order
  id = UUID("...")
  customerId = "C-100"
  total = Money(1250000, "VND")
  displayLabel = "Đơn hàng gần đây"
```

| Thành phần | Việc nó xác định hoặc tạo ra | Ví dụ kết quả |
|---|---|---|
| Metadata | Entity, keyspace, ID, persistent properties | `Order`, `orders`, `id`, bỏ qua `displayLabel` |
| Conversion | Biểu diễn kiểu thuộc tính theo dạng khác | `Money` thành `"1250000 VND"`; `UUID` thành `String` nếu converter được cấu hình |
| Serialization | Mã hóa cấu trúc đã chuẩn bị thành định dạng payload | JSON bytes chứa các trường đã được mapping/conversion xử lý |
| Adapter | Đưa value vào hoặc lấy value từ kho | Ghi vào key `id` trong keyspace `orders` theo hợp đồng adapter |

Không nên kết luận từ payload JSON rằng keyspace hoặc key được lấy từ JSON. Keyspace và key được xác định qua metadata cùng logic template/adapter; payload là biểu diễn nội dung value nếu backend sử dụng định dạng đó.

## 7. Lựa chọn đúng điểm mở rộng

Khi cần thay đổi hành vi lưu trữ, trước hết hãy xác định yêu cầu thuộc lớp nào:

| Nhu cầu | Điểm cần xem xét |
|---|---|
| Đổi keyspace của entity hoặc thuộc tính ID | Annotation/metadata và quy tắc mapping của entity |
| Bỏ qua một thuộc tính khỏi persistence mapping | Metadata, ví dụ `@Transient` |
| Chuyển một kiểu miền sang kiểu lưu trữ khác | Spring conversion/custom converters được mapping layer sử dụng |
| Đổi JSON sang binary hoặc đổi cách mã hóa | Serializer/codec ở ranh giới adapter/backend |
| Thay Map bằng backend khác | `KeyValueAdapter` và cấu hình template tương ứng |
| Đổi cấu trúc key, partition hoặc cách định vị value | Adapter/backend cùng quy tắc keyspace/key |

Ví dụ, nếu muốn lưu `Money` dưới dạng một object có hai trường `amount` và `currency`, đó có thể là quyết định của mapping converter. Nếu muốn nén JSON hoặc mã hóa payload trước khi gửi tới backend, đó là trách nhiệm của serializer/codec hoặc lớp tích hợp backend. Nếu muốn entity `Order` chuyển từ keyspace `orders` sang `purchase-orders`, hãy điều chỉnh metadata hoặc cấu hình keyspace thích hợp.

Tránh đưa logic tuần tự hóa vào entity chỉ để xử lý một backend cụ thể nếu điều đó làm domain model phụ thuộc vào giao thức lưu trữ. Tương tự, đừng dùng converter để che giấu một thay đổi về keyspace hoặc định danh mà metadata cần mô tả rõ ràng.

## 8. Các lỗi thường gặp khi nhầm lẫn ba khái niệm

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Dữ liệu nằm sai keyspace | Metadata hoặc quy tắc xác định keyspace không đúng | Kiểm tra `@KeySpace`, metadata entity và cấu hình adapter |
| Không tìm thấy entity theo ID | Thuộc tính `@Id`, kiểu ID hoặc cách chuyển ID không nhất quán | Kiểm tra ID khi ghi và đọc, cùng converter liên quan |
| Trường miền bị lưu sai kiểu | Converter thiếu hoặc chuyển đổi sai chiều | Kiểm tra custom conversions và quy tắc đọc/ghi |
| JSON không chứa trường mong đợi | Cấu hình serializer, annotation JSON hoặc mapping đã loại trường | Kiểm tra object sau mapping và cấu hình serializer |
| Đọc payload cũ thất bại sau khi đổi format | Serializer hoặc schema payload không tương thích ngược | Xác định phiên bản dữ liệu và chiến lược migration |
| Map adapter giữ trạng thái object khác với kỳ vọng | Hiểu nhầm rằng adapter luôn serialize/clone object | Kiểm tra adapter có giữ object trực tiếp và vòng đời Map |

Một thay đổi về metadata, converter hoặc serializer có thể ảnh hưởng dữ liệu đã ghi trước đó. Nếu đổi tên property, kiểu ID hoặc định dạng payload, cần đánh giá dữ liệu cũ và kế hoạch đọc tương thích hoặc migration. Việc đổi annotation không tự chuyển đổi những value đã tồn tại trong backend.

## 9. Kiểm thử từng lớp riêng biệt

Để xác định đúng nguyên nhân khi dữ liệu sai, có thể chia kiểm thử thành các nhóm:

1. **Kiểm thử metadata:** xác nhận entity được nhận diện đúng, keyspace và ID đúng, thuộc tính transient không tham gia persistence mapping.
2. **Kiểm thử converter:** kiểm tra cả chiều ghi và chiều đọc, bao gồm giá trị biên và dữ liệu sai định dạng.
3. **Kiểm thử serializer:** xác nhận payload có định dạng mong đợi, đọc lại được và xử lý được dữ liệu phiên bản trước nếu cần.
4. **Kiểm thử adapter/template:** lưu rồi đọc entity qua đúng template và adapter đang cấu hình; kiểm tra keyspace, key và value.
5. **Kiểm thử tích hợp:** khởi động ApplicationContext và xác nhận repository sử dụng đúng template, adapter và cấu hình mapping.

Với `MapKeyValueAdapter`, kiểm thử tích hợp có thể xác nhận đường đi của repository và thao tác trong bộ nhớ. Nó không xác minh serializer của một backend khác, cũng không chứng minh dữ liệu tồn tại sau khi tiến trình kết thúc.

## 10. Ghi nhớ

- Metadata ánh xạ mô tả entity, persistent properties, ID và keyspace; nó không phải payload dữ liệu.
- Chuyển đổi thay đổi biểu diễn hoặc kiểu của giá trị, ví dụ `Money` thành `String` hoặc `UUID` thành kiểu backend hỗ trợ.
- Tuần tự hóa mã hóa cấu trúc dữ liệu thành JSON, binary hoặc định dạng truyền/lưu khác; không phải adapter nào cũng cần bước này.
- `@Id`, `@KeySpace` và `@Transient` cung cấp thông tin mapping; custom converter xử lý chuyển đổi; serializer/codec xử lý encoding.
- `KeyValueTemplate` và `KeyValueAdapter` kết nối metadata/mapping với backend. Chi tiết converter và serializer phụ thuộc adapter được chọn.
- `MapKeyValueAdapter` có thể giữ object trực tiếp trong bộ nhớ. Không mặc định rằng thao tác lưu Map đồng nghĩa với JSON serialization hay lưu trữ bền vững.

