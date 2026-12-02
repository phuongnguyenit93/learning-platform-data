# Tiền tệ, đơn vị đo và giá trị cần bộ chuyển đổi riêng

## 1. Vì sao dữ liệu “có kiểu” cần được biểu diễn có chủ đích?

Khi lưu một chuỗi hoặc số nguyên vào MongoDB, Redis, Cassandra hay Neo4j, ứng dụng Java thường có thể dùng trực tiếp kiểu do driver hỗ trợ. Nhưng nhiều giá trị nghiệp vụ **không chỉ là một con số**:

- `19.95 USD` là một **số tiền**, có đơn vị tiền tệ, quy tắc độ chính xác và làm tròn.
- `2.5 kg` là một **đại lượng đo**, có thứ nguyên và đơn vị; không thể cộng trực tiếp với `2.5 m`.
- `0.075` có thể là **tỷ lệ 7,5%** hoặc một hệ số khác; ý nghĩa phải do mô hình nghiệp vụ xác định.
- Một ID, mốc thời gian, tọa độ hoặc trạng thái có thể có quy tắc xác thực và định dạng đặc biệt.

Nếu adapter chỉ lưu `double`, `String` hoặc `Map<String, Object>` mà không ghi nhận ngữ nghĩa, dữ liệu dễ bị làm tròn sai, mất đơn vị, chuyển đổi không nhất quán hoặc không thể truy vấn chính xác sau khi đổi driver.

Bài này thuộc chương **Biểu diễn dữ liệu** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trọng tâm là cách ứng dụng Java tạo **value object** cho tiền tệ và đơn vị đo, sau đó chuyển đổi an toàn sang các mô hình document, key–value, wide-column và graph của MongoDB, Redis, Cassandra và Neo4j.

Mục tiêu sau bài học:

1. Giải thích vì sao `BigDecimal`, `long`, `Currency`, đơn vị đo và quy tắc làm tròn cần được chọn có ý thức.
2. Xây dựng value object chứa bất biến nghiệp vụ thay vì truyền số trần qua các tầng.
3. Phân biệt **chuyển đổi biểu diễn** (codec/mapper) với **chuyển đổi nghiệp vụ** (đổi tiền, đổi đơn vị, định giá).
4. Thiết kế representation tương ứng cho BSON/Decimal128, Redis JSON hoặc chuỗi, CQL `decimal` và thuộc tính Neo4j.
5. Kiểm thử chuyển đổi hai chiều, schema version, giới hạn độ chính xác và dữ liệu cũ.

## 2. Những lỗi phổ biến khi biểu diễn tiền hoặc đơn vị đo

### 2.1. Sai số số thực nhị phân

`double` và `float` dùng biểu diễn dấu chấm động nhị phân nên nhiều số thập phân không có biểu diễn chính xác tuyệt đối:

```java
double total = 0.1 + 0.2;
System.out.println(total); // Thường hiển thị 0.30000000000000004
```

Vấn đề không chỉ là cách in ra: khi tính giá, chiết khấu, thuế hoặc so sánh bằng số thực, phần sai số có thể ảnh hưởng đến kết quả cuối.

Trong Java, dùng `BigDecimal` từ **chuỗi thập phân** hoặc số nguyên:

```java
BigDecimal good = new BigDecimal("0.10");
BigDecimal alsoGood = BigDecimal.valueOf(10, 2); // 0.10

BigDecimal avoid = new BigDecimal(0.1); // Mang sai số nhị phân của double
```

`BigDecimal` lưu một số thập phân với hệ số và scale; nó giúp tính thập phân chính xác trong giới hạn cách dùng, nhưng **không tự quyết định** quy tắc làm tròn hoặc số chữ số lẻ mà nghiệp vụ cho phép.

### 2.2. Số tiền không có mã tiền tệ

Giá trị `1500` có thể là 1.500 VND, 1.500 JPY, 15,00 USD nếu lưu bằng cent, hoặc 1.500 “đơn vị nội bộ”. Khi mất metadata, người đọc không thể khôi phục chắc chắn ý nghĩa.

Nên mô hình hóa **lượng tiền + mã tiền tệ + quy tắc độ chính xác**. Nếu hệ chỉ giao dịch bằng một loại tiền, vẫn cần nêu rõ đó là giả định được kiểm soát; đừng để nó chỉ tồn tại trong suy đoán của người lập trình.

### 2.3. Mất đơn vị đo và thứ nguyên

Một bản ghi như:

```json
{
  "weight": 2.5,
  "length": 150
}
```

không cho biết khối lượng là kg hay g, chiều dài là m hay cm. Nếu ứng dụng cũ dùng g và ứng dụng mới dùng kg, dữ liệu có thể bị hiểu lệch một nghìn lần.

Biểu diễn tốt hơn khi đầu vào đa nguồn:

```json
{
  "weight": { "value": "2.5", "unit": "kg" },
  "length": { "value": "150", "unit": "cm" }
}
```

Ở tầng lưu trữ chuẩn hóa, có thể chọn một đơn vị cơ sở cố định và đặt tên trường rõ, ví dụ `weightGrams`, `lengthMillimeters`. Việc chọn dạng lưu **giá trị + unit** hay **đơn vị chuẩn cố định** phụ thuộc cách đọc, truy vấn và yêu cầu chuyển đổi.

### 2.4. Bộ chuyển đổi âm thầm làm mất thông tin

Các phép biến đổi như `BigDecimal -> double -> JSON -> BigDecimal`, hoặc `"1.2300" -> 1.23`, có thể làm mất độ chính xác hay scale trình bày. Tương tự, đổi mọi đơn vị sang số nguyên mà không kiểm tra phần thập phân có thể cắt mất dữ liệu.

Bộ chuyển đổi cần trả lời rõ: **giá trị có được khôi phục tương đương không, scale có ý nghĩa không, giới hạn nào gây lỗi và khi nào được phép làm tròn?**

## 3. Value object `Money` trong Java

Value object là kiểu đại diện cho **giá trị và quy tắc của nó**, thường bất biến và so sánh theo nội dung thay vì định danh. Với tiền tệ, kiểu `Money` nên cấm việc cộng hai đồng tiền khác nhau mà không qua nghiệp vụ chuyển đổi.

### 3.1. Định nghĩa một chính sách đơn giản

Ví dụ Java 17 dưới đây áp dụng chính sách: giá trị tiền được lưu ở số chữ số thập phân mặc định của `java.util.Currency`, **không tự làm tròn** khi tạo đối tượng.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                "Unsupported currency fraction digits: " + currency
            );
        }

        // Thất bại nếu amount có nhiều chữ số lẻ có ý nghĩa
        // hơn quy tắc lưu tiền đã chọn.
        amount = amount.setScale(digits, RoundingMode.UNNECESSARY);
    }

    public Money plus(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException(
                "Cannot add different currencies"
            );
        }
        return new Money(amount.add(other.amount()), currency);
    }

    public long toMinorUnitsExact() {
        int digits = currency.getDefaultFractionDigits();
        return amount.movePointRight(digits).longValueExact();
    }

    public static Money fromMinorUnits(
        long minorUnits, Currency currency
    ) {
        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException("Unsupported currency");
        }
        return new Money(BigDecimal.valueOf(minorUnits, digits), currency);
    }
}
```

Ví dụ dùng:

```java
Money first = new Money(
    new BigDecimal("12.35"), Currency.getInstance("USD")
);
Money second = new Money(
    new BigDecimal("7.65"), Currency.getInstance("USD")
);

Money total = first.plus(second); // 20.00 USD
long minor = total.toMinorUnitsExact(); // 2000
```

**Phạm vi của chính sách ví dụ:** `Currency.getDefaultFractionDigits()` phản ánh thông tin đơn vị tiền tệ trong môi trường Java, có thể trả số khác nhau theo từng mã và có thể không phù hợp với mọi quy tắc thị trường, tiền mặt, tỷ giá, giá theo đơn vị hay dữ liệu lịch sử. Số chữ số lẻ của USD, JPY và các đồng tiền có đơn vị nhỏ khác nhau không nên bị mã hóa cứng thành “luôn 2”. Nếu nghiệp vụ cần chính sách khác, hãy cung cấp một `MoneyPolicy` hay kiểu giá riêng và phiên bản hóa quy tắc.

Trong một số nghiệp vụ, số tiền âm là hợp lệ (hoàn tiền, bút toán điều chỉnh); trong nghiệp vụ khác, giá bán không được âm. **Đặt ràng buộc âm/dương ở kiểu đúng phạm vi**, chẳng hạn `NonNegativePrice`, thay vì cấm mọi `Money` âm.

### 3.2. So sánh `BigDecimal` và chuẩn hóa scale

`BigDecimal.equals` xét cả giá trị và scale, còn `compareTo` xét giá trị số học:

```java
BigDecimal a = new BigDecimal("1.0");
BigDecimal b = new BigDecimal("1.00");

System.out.println(a.equals(b));    // false
System.out.println(a.compareTo(b)); // 0
```

Một `Money` constructor chuẩn hóa scale giúp các giá trị cùng currency và cùng lượng tiền có representation ổn định trước khi đưa vào record. Nếu domain **cần giữ số chữ số lẻ nhập ban đầu** để hiển thị hoặc kiểm toán, nên lưu thêm thông tin đầu vào đó; không ép value object tài chính phải đồng thời làm kiểu trình bày.

### 3.3. Làm tròn ở ranh giới nghiệp vụ

Tính chiết khấu hoặc đổi tiền có thể tạo số chữ số lẻ vượt khả năng lưu thành số tiền cuối. Quy tắc phải được chỉ định:

```java
BigDecimal subtotal = new BigDecimal("19.99");
BigDecimal rate = new BigDecimal("0.075"); // 7,5%

BigDecimal rawDiscount = subtotal.multiply(rate); // 1.49925
BigDecimal discount = rawDiscount.setScale(
    2, RoundingMode.HALF_EVEN
); // 1.50 theo chính sách minh họa
```

Cần quyết định làm tròn **theo dòng hóa đơn** hay **ở tổng hóa đơn**, cách chia phần dư, thời điểm tính thuế, chính sách quy đổi tiền mặt. Hai quy tắc hợp lệ nhưng khác nhau có thể cho kết quả khác nhau; một codec không được tự thay đổi chính sách này.

### 3.4. Đổi tiền là nghiệp vụ, không phải codec

Đổi từ đồng A sang đồng B cần **tỷ giá, chiều tỷ giá, thời điểm hiệu lực và chính sách làm tròn**. Nó khác việc chuyển `Money` từ Java sang BSON.

Ví dụ giả định `rate` là “số đơn vị tiền đích nhận được từ một đơn vị tiền nguồn”:

```java
static Money exchange(
    Money source,
    Currency target,
    BigDecimal rate,
    RoundingMode rounding
) {
    if (rate.signum() <= 0) {
        throw new IllegalArgumentException("Rate must be positive");
    }
    int digits = target.getDefaultFractionDigits();
    if (digits < 0) {
        throw new IllegalArgumentException("Unsupported target currency");
    }

    BigDecimal converted = source.amount()
        .multiply(rate)
        .setScale(digits, rounding);

    return new Money(converted, target);
}
```

Mã chỉ minh họa công thức. Hệ thống thực tế cần biết nguồn tỷ giá, timestamp, cách tính phí, tỷ giá mua/bán, chính sách kiểm toán và xử lý việc tỷ giá thay đổi giữa các thao tác.

## 4. Hai chiến lược lưu tiền: decimal và integer minor units

Không có một biểu diễn duy nhất tốt nhất cho mọi kho và mọi nghiệp vụ.

| Biểu diễn | Ví dụ | Ưu điểm | Giới hạn / lưu ý |
| --- | --- | --- | --- |
| **Decimal số học chính xác** | `amount = 19.95`, `currency = USD` | Trực quan khi truy vấn số học; giữ giá trị thập phân | Kho phải hỗ trợ kiểu decimal với độ chính xác phù hợp |
| **Số nguyên đơn vị nhỏ** | `minor = 1995`, `currency = USD` | Dùng phép toán số nguyên chính xác; phù hợp nhiều driver | Phải biết số chữ số nhỏ của đồng tiền; có thể tràn `long` |
| **Chuỗi thập phân chuẩn hóa** | `"19.95"`, `"USD"` | Giữ chuỗi số chính xác qua JSON/Redis hoặc hệ không hỗ trợ decimal | Lọc/sắp xếp chuỗi không tương đương sắp xếp số; phải parse |
| **Binary/codec riêng** | Bytes có schema/version | Kiểm soát kích thước và định dạng trên wire | Khó debug, bắt buộc có kiểm thử/di trú schema |

Với integer minor units, **không suy ra số cent bằng cách nhân mọi loại tiền với 100**. Ví dụ:

```text
USD 19.95 -> 1995 đơn vị nhỏ (theo chính sách 2 chữ số)
JPY  150  ->  150 đơn vị nhỏ (theo chính sách 0 chữ số)
```

Đây là ví dụ minh họa quy tắc metadata theo đồng tiền; dữ liệu phải lưu cùng mã `currency` và chính sách scale tương ứng. Với một loại tiền có ba chữ số nhỏ hoặc một quy tắc scale nghiệp vụ khác, công thức phải thay đổi.

Đối với dữ liệu rất lớn, `longValueExact()` sẽ báo lỗi khi số nguyên vượt phạm vi `long`. Đây là **tín hiệu bảo vệ dữ liệu**, không nên bắt lỗi rồi cắt bớt chữ số.

## 5. Chuyển đổi Money sang MongoDB: BSON Decimal128

MongoDB BSON có kiểu `Decimal128` để lưu số thập phân với tối đa **34 chữ số có nghĩa** và phạm vi số mũ theo định dạng Decimal128. Nó phù hợp với nhiều số tiền, nhưng **không chứa được mọi giá trị `BigDecimal` tùy ý**.

### 5.1. Tài liệu có ý nghĩa đầy đủ

Ví dụ khái niệm về một tài liệu sản phẩm:

```json
{
  "_id": "P-104",
  "price": {
    "currency": "USD",
    "amount": { "$numberDecimal": "19.95" }
  }
}
```

`$numberDecimal` là cách **Extended JSON** biểu diễn BSON Decimal128 khi chuyển ra JSON; trong MongoDB, trường `amount` là kiểu BSON Decimal128. Nếu gửi JSON API cho frontend, không nên tự coi mọi đối tượng có `$numberDecimal` là schema của ứng dụng: API có thể trả riêng `amount` dạng chuỗi và `currency`.

### 5.2. Mapper thủ công tại storage adapter

Giả định `Money` từ phần 3:

```java
import org.bson.Document;
import org.bson.types.Decimal128;

static Document toBsonMoney(Money money) {
    return new Document("currency",
            money.currency().getCurrencyCode())
        .append("amount", new Decimal128(money.amount()));
}

static Money fromBsonMoney(Document doc) {
    if (doc == null) {
        throw new IllegalArgumentException("Missing money document");
    }
    Decimal128 raw = doc.get("amount", Decimal128.class);
    String code = doc.getString("currency");

    if (raw == null || code == null) {
        throw new IllegalArgumentException("Missing money fields");
    }
    return new Money(
        raw.bigDecimalValue(),
        Currency.getInstance(code)
    );
}
```

Đặt mapper trong adapter hoặc module serialization dùng chung có kiểm soát, **không** để domain import `Document` hay `Decimal128`. `new Decimal128(amount)` có thể thất bại nếu giá trị vượt giới hạn định dạng; phải phát hiện tại boundary, ghi log có ngữ cảnh an toàn và xử lý như lỗi lưu trữ/validation phù hợp, tránh đổi sang `double` để “lưu cho được”.

Không tự động làm tròn trong mapper: tiền đã được validate và làm tròn theo chính sách nghiệp vụ **trước khi** chuyển thành BSON.

### 5.3. Khi nào viết `Codec<Money>`?

Nếu nhiều POJO MongoDB chứa `Money`, có thể hiện thực `org.bson.codecs.Codec<Money>` và đăng ký vào `CodecRegistry`. Codec chịu trách nhiệm viết/đọc đúng hai trường và kiểm tra dữ liệu không hợp lệ.

Ví dụ lõi một codec (lược bỏ import):

```java
public final class MoneyCodec implements Codec<Money> {
    @Override
    public Class<Money> getEncoderClass() {
        return Money.class;
    }

    @Override
    public void encode(
        BsonWriter writer,
        Money money,
        EncoderContext context
    ) {
        writer.writeStartDocument();
        writer.writeString(
            "currency", money.currency().getCurrencyCode()
        );
        writer.writeDecimal128(
            "amount", new Decimal128(money.amount())
        );
        writer.writeEndDocument();
    }

    @Override
    public Money decode(
        BsonReader reader,
        DecoderContext context
    ) {
        String currencyCode = null;
        BigDecimal amount = null;

        reader.readStartDocument();
        while (reader.readBsonType() != BsonType.END_OF_DOCUMENT) {
            String field = reader.readName();
            switch (field) {
                case "currency" -> currencyCode = reader.readString();
                case "amount" ->
                    amount = reader.readDecimal128().bigDecimalValue();
                default -> reader.skipValue();
            }
        }
        reader.readEndDocument();

        if (currencyCode == null || amount == null) {
            throw new IllegalArgumentException("Invalid money BSON");
        }
        return new Money(
            amount, Currency.getInstance(currencyCode)
        );
    }
}
```

Cách dùng codec cần **đăng ký CodecRegistry tương thích** với POJO provider hoặc cách đọc/ghi hiện tại. Không mặc định viết codec là đủ để một `Document` lồng nhau tự biến thành `Money` trong mọi đường đi. Với hệ nhỏ, mapper tường minh dễ kiểm tra và migration hơn; dùng codec khi lợi ích tái sử dụng thực sự rõ.

### 5.4. Chỉ mục và truy vấn số tiền

Nếu thường lọc sản phẩm theo đồng tiền và khoảng giá, một đường truy vấn có thể cần chỉ mục ghép:

```javascript
db.products.createIndex({
  "price.currency": 1,
  "price.amount": 1
})
```

Chỉ mục giúp truy vấn phù hợp có cơ hội lọc/sắp xếp theo giá trị numeric Decimal128; vẫn cần xem `explain` và phân bố dữ liệu thật. Khi giá được lưu thành chuỗi, sắp xếp từ điển `"100"` và `"20"` sẽ cho thứ tự khác thứ tự số học. Khi lưu bằng minor units, query cũng cần biết scale và đồng tiền. **Không so sánh trực tiếp khoảng giá giữa USD và VND** nếu chưa chuyển đổi theo quy tắc nghiệp vụ.

## 6. Chuyển đổi Money sang Redis: xác định rõ serialization contract

Redis thường lưu dữ liệu cache theo khóa, ví dụ `product:P-104`. Dù Redis có nhiều kiểu dữ liệu, kết quả của thao tác GET chuỗi thông thường là byte/chuỗi; ứng dụng phải tự xác định định dạng của object.

Một JSON wire format dễ kiểm tra:

```json
{
  "schemaVersion": 1,
  "amount": "19.95",
  "currency": "USD"
}
```

Lưu `amount` dưới dạng **chuỗi thập phân chuẩn** là cách an toàn khi producer/consumer đi qua nhiều ngôn ngữ hoặc JSON parser có thể chuyển JSON number thành floating point.

Ví dụ Java với Jackson (phiên bản hỗ trợ Java records):

```java
public record MoneyWire(
    int schemaVersion,
    String amount,
    String currency
) {}

public final class MoneyJsonConverter {
    private final ObjectMapper mapper;

    public MoneyJsonConverter(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String encode(Money value)
            throws JsonProcessingException {
        MoneyWire wire = new MoneyWire(
            1,
            value.amount().toPlainString(),
            value.currency().getCurrencyCode()
        );
        return mapper.writeValueAsString(wire);
    }

    public Money decode(String json)
            throws JsonProcessingException {
        MoneyWire wire = mapper.readValue(json, MoneyWire.class);
        if (wire.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported money schema"
            );
        }
        return new Money(
            new BigDecimal(wire.amount()),
            Currency.getInstance(wire.currency())
        );
    }
}
```

Ở adapter Lettuce, có thể dùng:

```java
String key = "price:v1:" + productId;
String wire = converter.encode(price);

// TTL minh họa, phụ thuộc chính sách cache:
redis.setex(key, 60, wire);

String cached = redis.get(key);
Money restored = cached == null
        ? null
        : converter.decode(cached);
```

Cache miss khác với **parse lỗi**: không nên âm thầm coi mọi JSON hỏng là “không có cache” nếu lỗi đó cần phát hiện, vì nó có thể biểu hiện một producer đang ghi sai schema. Với cache không có quyền sở hữu dữ liệu, chính sách có thể xóa bản lỗi, ghi metric và lấy lại từ nguồn; nhưng cần theo dõi để tránh vòng lặp tái tạo giá trị sai.

### Redis Hash có tốt hơn chuỗi JSON?

Có thể lưu `amount` và `currency` thành hai field của Redis Hash. Tuy nhiên, nếu các field được cập nhật độc lập, người đọc có thể quan sát trạng thái tạm thời không nhất quán. Nên cập nhật bằng thao tác nhiều field phù hợp, Lua hoặc transaction khi yêu cầu; đặc biệt cần giữ **amount và currency đi cùng nhau**. JSON là một giá trị đơn giản cho tính nhất quán của một lần `SET`, đổi lại phải serialize toàn bộ object khi cập nhật.

Cũng cần namespace và schema version cho khóa, TTL, giới hạn kích thước, chiến lược invalidation và chống đọc giá cache cũ khi nghiệp vụ cần giá chính xác tức thời.

## 7. Chuyển đổi Money sang Cassandra: kiểu CQL `decimal`

Cassandra có kiểu CQL `decimal`, ánh xạ sang Java `BigDecimal` trong Java Driver. Một bảng minh họa:

```sql
CREATE TABLE product_prices_by_id (
    product_id text PRIMARY KEY,
    amount decimal,
    currency text
);
```

Adapter Java:

```java
PreparedStatement insert = session.prepare(
    "INSERT INTO product_prices_by_id " +
    "(product_id, amount, currency) VALUES (?, ?, ?)"
);

Money price = new Money(
    new BigDecimal("19.95"), Currency.getInstance("USD")
);

session.execute(insert.bind(
    "P-104",
    price.amount(),
    price.currency().getCurrencyCode()
));
```

Và chiều đọc:

```java
PreparedStatement select = session.prepare(
    "SELECT amount, currency " +
    "FROM product_prices_by_id WHERE product_id = ?"
);

Row row = session.execute(
    select.bind("P-104")
).one();

if (row != null) {
    BigDecimal amount = row.getBigDecimal("amount");
    String currencyCode = row.getString("currency");

    Money restored = new Money(
        amount, Currency.getInstance(currencyCode)
    );
}
```

Ví dụ giả định đã khởi tạo, chia sẻ `CqlSession` dài hạn, dùng keyspace phù hợp và các cột bắt buộc không null. `decimal` khác `double`: nó có thể biểu diễn thập phân chính xác theo mô hình CQL, nhưng một `BigDecimal` cực lớn vẫn có tác động đến dung lượng, băng thông và hiệu năng. Giới hạn nghiệp vụ về độ lớn và scale vẫn nên được validate.

**Chú ý thiết kế:** Cassandra tối ưu truy vấn theo partition key; không phải cứ có cột `amount` là có thể lọc/sắp xếp toàn bộ hàng theo giá như một công cụ tìm kiếm tổng quát. Để phục vụ “tất cả sản phẩm USD giá từ A đến B”, phải thiết kế một đường truy cập/bảng phù hợp hoặc cân nhắc hệ lưu trữ khác.

Nếu biểu diễn tiền có thể sử dụng `long` minor units, CQL `bigint` là lựa chọn; nhưng phải lưu mã tiền và quy tắc scale rõ ràng. Việc chuyển `decimal` sang `bigint` sau này cần kiểm tra tính chuyển đổi chính xác trước khi di trú.

## 8. Chuyển đổi Money sang Neo4j: tránh mặc định có Decimal128

Các kiểu thuộc tính được Neo4j Java Driver hỗ trợ **không đồng nhất** với các kiểu BSON và CQL. Không nên giả định có thể truyền trực tiếp một `BigDecimal` và được lưu như decimal có precision tùy ý.

Một lựa chọn khi tiền **nằm trong phạm vi `long` theo minor units**:

```cypher
MERGE (p:Product {id: $productId})
SET p.priceMinor = $priceMinor,
    p.priceCurrency = $currency
```

Mã Java tại adapter:

```java
Money price = new Money(
    new BigDecimal("19.95"),
    Currency.getInstance("USD")
);

try (Session neo4jSession = driver.session()) {
    neo4jSession.executeWrite(tx -> {
        tx.run(
            "MERGE (p:Product {id: $productId}) " +
            "SET p.priceMinor = $priceMinor, " +
            "    p.priceCurrency = $currency",
            Map.of(
                "productId", "P-104",
                "priceMinor", price.toMinorUnitsExact(),
                "currency", price.currency().getCurrencyCode()
            )
        ).consume();
        return null;
    });
}
```

Khi đọc:

```java
long minor = record.get("priceMinor").asLong();
String code = record.get("priceCurrency").asString();

Money restored = Money.fromMinorUnits(
    minor, Currency.getInstance(code)
);
```

Đây là biểu diễn đúng với **chính sách tiền và phạm vi `long` đã chọn**. Nếu giá trị vượt miền `long`, hoặc lưu tỷ giá/đơn giá có precision lớn hơn đơn vị tiền, không ép thành integer minor units một cách mất mát. Có thể cân nhắc chuỗi thập phân và tự parse, hoặc tránh sao chép tiền vào graph nếu graph chỉ cần mã sản phẩm/quan hệ; đổi lại truy vấn phạm vi tiền bằng chuỗi không tương đương truy vấn số.

Neo4j thường thích hợp để truy vấn mối quan hệ. Nếu MongoDB là nguồn giá chuẩn, giá trong Neo4j là một **projection có thể trễ**. Quyết định chốt tiền không nên dùng giá projection chưa được xác nhận từ nguồn nghiệp vụ.

## 9. Đại lượng đo: tách magnitude, unit và dimension

### 9.1. Ba ý niệm khác nhau

- **Magnitude (trị số):** `2.5`, `100`, `0.001`.
- **Unit (đơn vị):** `kg`, `g`, `m`, `cm`, `s`.
- **Dimension (thứ nguyên):** khối lượng, chiều dài, thời gian, nhiệt độ...

Chuyển `1 m` thành `100 cm` là hợp lệ vì chúng cùng thứ nguyên. Cộng `2 kg` với `3 m` là vô nghĩa. Tỷ lệ chuyển đổi có thể là nhân/chia với hằng số, nhưng không phải mọi đơn vị đều tuyến tính quanh số 0.

**Tránh dùng một enum duy nhất chứa cả `METER` và `KILOGRAM` rồi cho phép convert bất kỳ:** kiểu miền nên ngăn chuyển đổi giữa thứ nguyên khác nhau.

### 9.2. Value object `Length` dùng đơn vị chuẩn

Ví dụ Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

enum LengthUnit {
    METER(new BigDecimal("1")),
    CENTIMETER(new BigDecimal("0.01")),
    MILLIMETER(new BigDecimal("0.001")),
    KILOMETER(new BigDecimal("1000"));

    private final BigDecimal metersPerUnit;

    LengthUnit(BigDecimal metersPerUnit) {
        this.metersPerUnit = metersPerUnit;
    }

    public BigDecimal metersPerUnit() {
        return metersPerUnit;
    }
}

public record Length(BigDecimal meters) {
    public Length {
        Objects.requireNonNull(meters, "meters");
        if (meters.signum() < 0) {
            throw new IllegalArgumentException(
                "Length must not be negative"
            );
        }
    }

    public static Length of(
        BigDecimal magnitude,
        LengthUnit sourceUnit
    ) {
        Objects.requireNonNull(magnitude, "magnitude");
        Objects.requireNonNull(sourceUnit, "sourceUnit");
        return new Length(
            magnitude.multiply(sourceUnit.metersPerUnit())
        );
    }

    public BigDecimal in(
        LengthUnit targetUnit,
        int scale,
        RoundingMode rounding
    ) {
        return meters.divide(
            targetUnit.metersPerUnit(), scale, rounding
        );
    }
}
```

Sử dụng:

```java
Length length = Length.of(
    new BigDecimal("125"), LengthUnit.CENTIMETER
);
// Bên trong: 1.25 mét.

BigDecimal millimeters = length.in(
    LengthUnit.MILLIMETER, 0, RoundingMode.UNNECESSARY
); // 1250
```

Value object bên trong luôn dùng **mét**. Việc người dùng nhập centimet hay kilomet chỉ ảnh hưởng bước parse; việc hiển thị bằng đơn vị nào tùy use case. `in(...)` đòi hỏi scale và quy tắc làm tròn từ caller để tránh làm tròn bất ngờ. Khi đơn vị là bội số mười, những phép chuyển trong phạm vi thích hợp có thể chính xác; vẫn cần kiểm tra giới hạn scale/precision và trường hợp dữ liệu không phù hợp.

**Giới hạn ví dụ:** chỉ cho phép chiều dài không âm. Với tọa độ hoặc độ dời (*displacement*) có thể âm, nên dùng kiểu khác, không tái sử dụng bất biến “không âm” của `Length`.

### 9.3. Nhiệt độ là ví dụ conversion không thể chỉ nhân

Celsius và Fahrenheit có độ lệch gốc:

```text
°F = °C × 9 / 5 + 32
K  = °C + 273.15
```

Vì thế một generic converter chỉ có `factorToBase` sẽ sai với nhiệt độ tuyệt đối. Với các đại lượng có gốc lệch hoặc đơn vị phi tuyến, cần strategy riêng, cùng quy định precision và rounding.

### 9.4. Khối lượng, thể tích và dữ liệu từ thiết bị

Một kho nhận dữ liệu từ nhiều cảm biến có thể gửi `2500 g`, `2.5 kg`, `0.0025 t`. Có hai chiến lược hợp lệ:

1. **Chuẩn hóa ngay tại ingestion:** chuyển sang một đơn vị nội bộ (`massGrams` hoặc `massKg`) và lưu metadata nguồn riêng nếu cần kiểm toán.
2. **Lưu cả gốc và chuẩn hóa:** lưu `rawValue`, `rawUnit` và `canonicalValue`, `canonicalUnit`, có version của công thức chuyển đổi.

Chiến lược thứ hai hữu ích khi dữ liệu gốc phải được tái xử lý hoặc khi độ chính xác/độ phân giải của cảm biến có ý nghĩa. Ví dụ cảm biến báo `2.5 kg` với độ phân giải `0.1 kg` không tự nhiên trở thành phép đo chính xác đến microgram khi nhân sang số microgram.

## 10. Biểu diễn đại lượng đo trong các hệ NoSQL

| Kho | Dạng lưu đề xuất | Câu hỏi cần giải quyết |
| --- | --- | --- |
| **MongoDB** | Tài liệu lồng `{value: Decimal128, unit: "kg"}` hoặc trường chuẩn `massKg: Decimal128` | Chỉ mục số, lọc theo cùng đơn vị, schema evolution |
| **Redis** | JSON `{"value":"2.5","unit":"kg"}` hoặc chuỗi/binary có version | TTL, cache invalidation, codec tương thích |
| **Cassandra** | Cột `value decimal` + `unit text` hoặc một cột canonical theo thiết kế bảng | Partition key theo truy vấn; đơn vị có thống nhất trước khi tổng hợp? |
| **Neo4j** | Property `massGrams` kiểu integer khi đủ miền, hoặc chuỗi chính xác kèm unit | Có cần lọc numeric trên graph? Có thật sự cần sao chép đại lượng? |

### 10.1. Quy tắc quan trọng khi truy vấn và tổng hợp

Nếu một collection có cả `100 cm` và `1 m` thì truy vấn `length.value > 50` không có ý nghĩa chung khi không xét unit. Hãy:

- Chuẩn hóa về cùng đơn vị trước khi truy vấn, hoặc
- Thêm điều kiện theo unit và chuyển đổi kết quả có kiểm soát, hoặc
- Thiết kế chỉ mục/field canonical để truy vấn phạm vi hiệu quả.

Không so sánh giá trị đã chuyển đổi từ nhiều đơn vị bằng chuỗi text. Cũng không nên kết hợp phép lọc “khối lượng” vào cột đang chứa cả khối lượng và chiều dài chỉ vì cùng có kiểu dữ liệu số.

### 10.2. Ví dụ BSON cho chiều dài chuẩn

```java
static Document toBsonLength(Length value) {
    return new Document(
        "meters", new Decimal128(value.meters())
    ).append("schemaVersion", 1);
}

static Length fromBsonLength(Document doc) {
    if (doc.getInteger("schemaVersion") != 1) {
        throw new IllegalArgumentException(
            "Unsupported length schema"
        );
    }
    Decimal128 raw = doc.get("meters", Decimal128.class);
    if (raw == null) {
        throw new IllegalArgumentException("Missing meters");
    }
    return new Length(raw.bigDecimalValue());
}
```

Đây là mapper có quy tắc rõ ràng: dữ liệu trong kho luôn là **mét**, dù API có thể nhận centimet, kilomet hoặc millimet. `Decimal128` có giới hạn riêng; lỗi vượt phạm vi phải được xử lý trước khi ghi.

## 11. Đơn giá theo đơn vị khác với Money

Một giá bán **19.95 USD** cho cả sản phẩm là số tiền. Nhưng **1.235 USD/kg** là một **đơn giá**, có thể mang nhiều chữ số thập phân hơn đơn vị tiền nhỏ nhất vì khi nhân với lượng hàng mới tạo ra số tiền phải trả.

Không ép đơn giá trực tiếp vào `Money` nếu chính sách `Money` chỉ cho phép hai chữ số cho USD. Dùng kiểu riêng:

```java
public record UnitPricePerKg(
    BigDecimal amountPerKg,
    Currency currency
) {
    public UnitPricePerKg {
        Objects.requireNonNull(amountPerKg);
        Objects.requireNonNull(currency);
        if (amountPerKg.signum() < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }

    public Money chargeFor(
        BigDecimal kilograms,
        RoundingMode rounding
    ) {
        if (kilograms.signum() < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }

        int digits = currency.getDefaultFractionDigits();
        BigDecimal total = amountPerKg
            .multiply(kilograms)
            .setScale(digits, rounding);

        return new Money(total, currency);
    }
}
```

Ví dụ:

```text
Đơn giá:      1.235 USD/kg
Khối lượng:   0.5 kg
Thành tiền:   0.6175 USD
Làm tròn:     0.62 USD (ví dụ HALF_EVEN ở 2 chữ số)
```

Nếu làm tròn đơn giá `1.235` thành `1.24` trước khi nhân, kết quả có thể khác. Nơi áp dụng rounding nên do nghiệp vụ xác định và có kiểm thử; codec chỉ chuyển biểu diễn và **không tự làm tròn giá trị chưa được phép**.

Các kiểu cần phân biệt tương tự: `Percentage`, `TaxRate`, `ExchangeRate`, `Distance`, `Mass`, `Volume` và `Temperature`. Dù cùng dùng `BigDecimal`, chúng không cùng đơn vị hay ràng buộc.

## 12. Bộ chuyển đổi riêng nên nằm ở đâu trong kiến trúc Java?

Một cách tổ chức:

```text
domain/
  Money.java
  Length.java
  UnitPricePerKg.java

application/
  ProductPricingService.java
  port/ProductPriceRepository.java

adapter/out/mongo/
  MongoProductPriceRepository.java
  MoneyBsonMapper.java

adapter/out/redis/
  RedisProductPriceCache.java
  MoneyJsonConverter.java

adapter/out/cassandra/
  CassandraPriceProjection.java

adapter/out/neo4j/
  Neo4jPriceProjection.java
```

Domain sở hữu **ý nghĩa, quy tắc tính toán và bất biến**. Adapter sở hữu **cách ghi/đọc BSON, Redis wire, CQL, Cypher**. Application service điều phối nghiệp vụ và sử dụng domain value object, không tự parse JSON tiền tệ hay gọi `getDecimal128`.

Luồng chuyển đổi:

```mermaid
flowchart LR
    Raw["API input\namount + currency/unit"] --> Parse["Validate / parse input"]
    Parse --> Domain["Value object\nMoney / Length"]
    Domain --> Rule["Business rules\nrounding / conversion"]
    Rule --> Adapter["Storage adapter\nformat-specific mapper"]
    Adapter --> Store[("MongoDB / Redis / Cassandra / Neo4j")]
    Store --> Adapter
    Adapter --> Domain
```

Một quy tắc thực tế: **converter giữ nguyên ý nghĩa; service quyết định nghiệp vụ**. Ví dụ:

- `MoneyJsonConverter.decode` chuyển từ `"19.95"` và `"USD"` thành `Money`.
- `PricingService.applyDiscount` tính giảm giá và chọn rounding.
- `Length.of` đổi `cm` sang `m` theo thứ nguyên.
- `MongoMoneyMapper` lưu `Money` thành BSON decimal, không tự đổi USD sang EUR.

Nếu cần codec dùng chung cho nhiều adapter, chỉ nên tái sử dụng phần **biểu diễn trung gian không phụ thuộc driver** (ví dụ DTO `MoneyWire`) và tránh để một adapter nhập lớp BSON của adapter khác.

## 13. Lỗi dữ liệu phải được xử lý công khai

### 13.1. Phân biệt lỗi input, lỗi kho và lỗi converter

| Tình huống | Nguyên nhân | Hành vi phù hợp |
| --- | --- | --- |
| `"amount": "hello"` | Input không phải số thập phân | Báo lỗi validation, không ghi |
| `currency = "???"` | Mã tiền không hợp lệ | Báo lỗi mã tiền, không dùng mặc định ngầm |
| `19.999 USD` vào chính sách chỉ cho phép cent | Scale nghiệp vụ không phù hợp | Yêu cầu làm tròn rõ hoặc từ chối |
| Giá trị vượt `long` khi chuyển minor units | Overflow | Từ chối/đổi representation có chủ đích |
| `BigDecimal` vượt phạm vi Decimal128 | Giới hạn BSON | Không âm thầm chuyển sang double |
| Bản ghi thiếu `currency` | Schema cũ/hỏng | Migration hoặc xử lý version rõ |
| Tài liệu có `lengthUnit = "kg"` | Sai thứ nguyên | Từ chối, không gán trị số vào kiểu Length |
| JSON Redis bị lỗi | Cache hỏng/codec không tương thích | Metric + invalidation/fallback theo use case |
| Consumer nhận schemaVersion chưa hỗ trợ | Producer/consumer triển khai không tương thích | Giữ sự kiện, cảnh báo và nâng cấp/convert có kế hoạch |

Không trả `Optional.empty()` cho mọi lỗi parse: “không tồn tại” khác với “có dữ liệu nhưng không đọc được”.

### 13.2. Giới hạn kích thước và độ chính xác

`BigDecimal` có thể biểu diễn số với nhiều chữ số và scale lớn. Đầu vào không tin cậy chứa chuỗi thập phân cực dài có thể tiêu tốn bộ nhớ/CPU và làm lưu trữ thất bại.

Ở boundary cần đặt giới hạn hợp lý, chẳng hạn:

- Chiều dài tối đa của chuỗi số và giới hạn precision/scale theo nghiệp vụ.
- Miền giá trị: đơn giá không âm, lượng hàng trong phạm vi hợp lệ, tỷ lệ thuế trong giới hạn.
- Mã tiền và mã đơn vị nằm trong danh sách được hỗ trợ.
- Quy tắc hiển thị, làm tròn và bảo vệ dữ liệu không hợp lệ thống nhất giữa các API.

Các giới hạn này cần lấy từ yêu cầu thật, không dựa đơn thuần vào miền mà driver có thể lưu.

## 14. Thay đổi schema và tương thích dữ liệu cũ

Giả sử phiên bản 1 lưu:

```json
{
  "productId": "P-104",
  "price": 1995
}
```

Giả định trước đây `price` là số cent USD. Sang phiên bản 2, hệ thống hỗ trợ nhiều đồng tiền:

```json
{
  "productId": "P-104",
  "priceV2": {
    "amount": "19.95",
    "currency": "USD"
  }
}
```

Nếu chỉ đổi mapper rồi đọc `1995` như `1995 USD`, giá sẽ sai một trăm lần. Một kế hoạch di trú an toàn cần:

1. **Ghi nhận chính xác nghĩa schema cũ:** `1995` là cent, không phải USD; xác định nguồn xác thực giả định đó và các trường hợp ngoại lệ.
2. **Mở rộng reader:** hỗ trợ có kiểm soát `priceV1` và `priceV2`, hoặc dùng `schemaVersion`. Khi phát hiện cả hai, phải định nghĩa nguồn ưu tiên và kiểm tra nhất quán.
3. **Đổi writer:** ghi schema mới, hoặc dual-write tạm thời theo kế hoạch triển khai có khả năng rollback; không duy trì hai sự thật độc lập lâu dài.
4. **Backfill:** di trú dữ liệu cũ, kiểm tra số lượng bản ghi, tổng giá trị theo currency và lỗi converter.
5. **Thu hẹp reader:** chỉ bỏ hỗ trợ v1 sau khi các producer, consumer, cache, bản chiếu và dữ liệu tồn đọng đã tương thích.
6. **Quản lý replay:** event cũ có schema riêng; converter cần biết phiên bản để tránh tạo lại dữ liệu sai sau khi projection đã được nâng cấp.

Với nhiều kho, một giá trị có thể nằm trong MongoDB (nguồn), Redis (cache), Cassandra (bản ghi lịch sử) và Neo4j (projection). Chuyển schema nguồn **không** có nghĩa mọi bản sao chuyển cùng lúc. Nên phát event có schema/version rõ ràng và bảo đảm consumer có thể xử lý dữ liệu hợp lệ trong cửa sổ triển khai.

Thay đổi **chính sách tiền tệ** hoặc số chữ số nhỏ theo thời gian còn khó hơn thay đổi field. Nếu ý nghĩa của dữ liệu lịch sử phụ thuộc một policy cũ, phải lưu hoặc tái dựng chính xác policy có hiệu lực khi dữ liệu được ghi, thay vì âm thầm diễn giải mọi giao dịch cũ theo cấu hình hiện tại.

## 15. Kiểm thử round-trip và tính bất biến của converter

Một converter tốt thường cần thỏa mãn:

```text
decode(encode(value)) tương đương value
```

“Tương đương” nên dùng **quy tắc miền**, không chỉ so sánh byte hay `BigDecimal.equals` ở một scale bất kỳ. Với `Money` chuẩn hóa scale, có thể kiểm tra đối tượng sau vòng encode/decode bằng `equals`. Với `Length`, so sánh giá trị số học trong đơn vị chuẩn; nếu yêu cầu giữ nguyên cách nhập, phải kiểm tra metadata đầu vào.

### 15.1. Ma trận kiểm thử quan trọng

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| `12.35 USD` round-trip qua BSON/Redis/CQL/Neo4j | Giữ nguyên amount và currency trong representation đã chọn |
| Tiền có 0 chữ số lẻ | Không nhân/ngầm chia cho 100 |
| Tiền có 3 chữ số lẻ | Không cắt thành 2 chữ số |
| `0.1 + 0.2` bằng decimal | Không xuất hiện lỗi float nhị phân |
| Giá trị âm hợp lệ | Chính sách domain cho phép và converter giữ dấu |
| Đơn giá có nhiều chữ số lẻ | Không bị ép thành Money quá sớm |
| Giá trị vượt `long` hoặc Decimal128 | Báo lỗi rõ, không tràn/cắt ngầm |
| `125 cm -> m -> mm` | Giá trị canonical đúng và không mất độ chính xác được yêu cầu |
| `2 kg` sang `m` | Không cho phép đổi khác thứ nguyên |
| Celsius sang Fahrenheit | Có cả hệ số và offset |
| Dữ liệu cũ thiếu schemaVersion | Chỉ được đọc khi có quy tắc migration rõ |
| Redis JSON lỗi hoặc bản ghi sai currency | Không che mất lỗi quan trọng |

### 15.2. Ví dụ JUnit cho Money

```java
@Test
void moneyMinorUnitsRoundTrip() {
    Currency usd = Currency.getInstance("USD");
    Money original = new Money(
        new BigDecimal("19.95"), usd
    );

    long minor = original.toMinorUnitsExact();
    Money restored = Money.fromMinorUnits(minor, usd);

    assertEquals(original, restored);
}

@Test
void differentCurrenciesCannotBeAdded() {
    Money usd = new Money(
        new BigDecimal("1.00"), Currency.getInstance("USD")
    );
    Money eur = new Money(
        new BigDecimal("1.00"), Currency.getInstance("EUR")
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> usd.plus(eur)
    );
}

@Test
void excessiveFractionIsNotSilentlyRounded() {
    assertThrows(
        ArithmeticException.class,
        () -> new Money(
            new BigDecimal("1.234"),
            Currency.getInstance("USD")
        )
    );
}
```

Ví dụ sử dụng JUnit 5 và chính sách `Money` ở phần 3. Test round-trip nên được bổ sung với **driver/kho thật** trong integration tests cho BSON Decimal128, CQL decimal, Redis serialization và Neo4j property. Unit test chỉ chứng minh logic trong Java, chưa chứng minh schema/codec tương thích với dữ liệu thực.

### 15.3. Kiểm tra theo thuộc tính

Ngoài các giá trị mẫu, có thể tạo nhiều dữ liệu hợp lệ để kiểm tra:

- Với mọi `Money` hợp lệ trong miền `long`, `fromMinorUnits(toMinorUnits(m), currency)` trả cùng giá trị.
- Với mọi `Length` hợp lệ, đổi qua một đơn vị rồi quay lại bằng phép chia chính xác hoặc quy tắc rounding cho phép không vượt sai số quy định.
- Codec không làm đổi mã tiền/đơn vị.
- Parser luôn từ chối input sai mã, sai dimension hoặc vượt giới hạn.

Cần nêu **sai số chấp nhận** cho đo đạc khi rounding được phép, không cố đòi equality byte của hai cách biểu diễn thập phân có scale khác nhau.

## 16. Bài tập vận dụng: dữ liệu giá và kích thước sản phẩm đa kho

Hệ thống Java có các dữ liệu đầu vào:

```json
{
  "productId": "P-104",
  "price": { "amount": "19.95", "currency": "USD" },
  "shippingWeight": { "value": "2500", "unit": "g" },
  "boxLength": { "value": "125", "unit": "cm" }
}
```

Yêu cầu nghiệp vụ:

- Giá thanh toán phải chính xác và có mã tiền tệ.
- Trang sản phẩm đọc Redis cache, MongoDB lưu sản phẩm gốc.
- Cassandra ghi lại lịch sử cân nặng kiện hàng theo thiết bị/ngày.
- Neo4j chủ yếu lưu quan hệ giữa sản phẩm để gợi ý; nếu có bản sao giá, nó chỉ phục vụ hiển thị và có thể trễ.

**Nhiệm vụ:**

1. Phác thảo các value object Java cho `Money`, `Mass` và `Length`. Chỉ ra ranh giới cho phép rounding.
2. Chọn representation MongoDB cho ba giá trị. Chỉ ra trường nào nên dùng Decimal128, trường nào cần unit/schemaVersion.
3. Đề xuất Redis JSON schema có version, tránh biến giá thành `double`.
4. Nếu Cassandra nhận cân nặng từ nhiều đơn vị, hãy quyết định lưu giá trị gốc, giá trị canonical hay cả hai; giải thích cách truy vấn đúng.
5. Giải thích vì sao chỉ sao chép `priceMinor` sang Neo4j có thể đủ với một số truy vấn, nhưng không nên là nguồn xác nhận thanh toán.
6. Thiết kế một test chứng minh `2500 g = 2.5 kg` và một test đảm bảo `2.5 kg` không bị so với `2.5 m` như cùng đại lượng.
7. Giả sử dữ liệu cũ lưu `price=1995` với ý nghĩa cent. Viết các bước migration sang biểu diễn amount + currency mà không nhân sai giá.

**Gợi ý triển khai:**

- `Money` giữ `amount=19.95` và `currency=USD`; trong MongoDB lưu Decimal128 và mã currency, hoặc `minor=1995` với policy scale rõ.
- `Mass` chuẩn hóa `2500 g` thành `2.5 kg` hoặc `2500 g` theo một đơn vị thống nhất; `Length` chuẩn hóa `125 cm` thành `1.25 m`.
- Redis dùng `"amount":"19.95"`; chỉ cache các trường cần cho màn hình và có TTL/schemaVersion.
- Bản ghi Cassandra cần key theo truy vấn (thiết bị, ngày, thời gian...), không chỉ theo trường weight; nếu lưu giá trị canonical thì tên field/metadata thể hiện đơn vị.
- Neo4j không nên được ưu tiên lưu toàn bộ số tiền nếu graph chỉ dùng quan hệ. Nếu lưu, cần conversion rõ và đồng bộ từ nguồn.
- Bước migration đầu tiên là xác nhận `1995` mang nghĩa **minor units USD**, rồi mới chuyển sang `19.95 USD`.

## 17. Ghi nhớ

- **Tiền tệ không chỉ là một số.** Luôn diễn đạt lượng tiền, mã tiền và chính sách precision/rounding; không dùng `double` để tính giá có yêu cầu chính xác.
- **Đơn vị đo cần thứ nguyên.** Chuyển đổi length/mass/time theo đơn vị chuẩn; không trộn các đơn vị khác thứ nguyên và không giả định mọi phép đổi là nhân một hệ số.
- **Value object bảo vệ ngữ nghĩa ở Java.** `Money`, `Length`, `UnitPrice` giữ bất biến; codec/mapper chỉ chuyển sang dạng lưu trữ.
- **Mỗi NoSQL có giới hạn representation khác nhau.** MongoDB Decimal128, Redis wire/JSON, Cassandra `decimal` và Neo4j property integer/string cần converter tương ứng.
- **Không chuyển tiền như một thao tác serialization.** Tỷ giá, nguồn, thời điểm, làm tròn và phí là quy tắc nghiệp vụ riêng.
- **Lưu đủ metadata để đọc lại và truy vấn đúng:** currency code, unit, schemaVersion, precision policy nếu cần; tránh suy đoán từ một số trần.
- **Converter phải round-trip có kiểm soát**, phát hiện overflow, sai scale, dữ liệu hỏng và schema cũ; kiểm thử cả giá trị biên và môi trường driver thực.
