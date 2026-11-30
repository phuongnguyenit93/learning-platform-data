# Số nguyên lớn, số thập phân và giới hạn độ chính xác

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — cách ứng dụng Java truy cập kho NoSQL dạng document, key-value, wide-column và graph; lựa chọn driver, thiết kế đọc/ghi, chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi với MongoDB, Redis, Cassandra, Neo4j.  
> **Chương:** Biểu diễn dữ liệu. Bài này tập trung vào việc giữ nguyên **giá trị**, **độ chính xác**, **quy mô** và **ý nghĩa nghiệp vụ** của số qua các lớp Java, API, driver và kho lưu trữ.

Khi một giá trị số được truyền qua nhiều hệ thống, lỗi thường không xuất hiện dưới dạng exception. Ví dụ, một số nguyên 19 chữ số được đưa qua kiểu `double` có thể bị đổi âm thầm vài đơn vị; hoặc `19.99` được xử lý bằng phép tính dấu phẩy động thành `19.989999...`. Nếu dữ liệu biểu diễn tiền, số lượng tồn, định danh, dư nợ hay đo lường khoa học, sai khác nhỏ có thể trở thành lỗi nghiệp vụ nghiêm trọng.

Câu hỏi chính của bài học: **Giá trị thuộc miền nào, cần chính xác tới đâu, lưu bằng kiểu nào và thao tác nào được phép làm tròn?**

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **số nguyên 32/64 bit**, `BigInteger`, `double`, `BigDecimal`, cùng khái niệm *precision* và *scale*.
2. Chỉ ra khi nào ép kiểu gây **tràn phạm vi**, **làm tròn** hoặc **mất chữ số có nghĩa**, ngay cả khi chương trình vẫn chạy.
3. Thiết kế hợp đồng chuyển đổi Java ↔ JSON ↔ MongoDB/Redis/Cassandra/Neo4j có kiểm tra giới hạn từng hệ.
4. Quy định cách tính và làm tròn số thập phân cho tiền tệ, thuế, số liệu đo lường; xác định rõ đơn vị, scale và rounding mode.
5. Chọn kiểu lưu trữ, chỉ mục và phép toán phù hợp cho số lớn; biết lúc nào phải lưu dạng chuỗi và hệ quả đối với so sánh/sắp xếp.
6. Kiểm thử các giá trị biên, dữ liệu sai định dạng và luồng đọc/ghi qua nhiều dịch vụ mà không làm thay đổi giá trị ngoài hợp đồng.

## 2. Bốn câu hỏi trước khi chọn kiểu số

Với mỗi trường số, viết rõ:

| Câu hỏi | Ví dụ hợp đồng | Tại sao cần biết |
| --- | --- | --- |
| **Miền giá trị?** | `quantity` là số nguyên không âm, tối đa `10^30` | `long` không chứa được toàn bộ miền này |
| **Đơn vị?** | `amount` tính bằng USD, `amountMinor` tính bằng cent | `100` có thể là 100 USD hoặc 100 cent |
| **Độ chính xác?** | `unitPrice` có tối đa 4 chữ số sau dấu thập phân, không được mất chữ số | Không nên lưu vào `double` |
| **Làm tròn ở đâu?** | Chỉ làm tròn tại bước xuất hóa đơn, theo `HALF_EVEN` và scale 2 | Mỗi service tự làm tròn có thể cho kết quả khác nhau |

Một tài liệu yêu cầu tốt hơn câu “lưu số tiền bằng decimal” là:

> Giá bán đầu vào là chuỗi số thập phân hữu hạn, tối đa 16 chữ số nguyên và 4 chữ số thập phân; hệ thống kiểm tra miền giá trị, không tự làm tròn ở bước tiếp nhận. Thuế tính bằng `BigDecimal` ở độ chính xác trung gian đã định nghĩa; chỉ tổng tiền cuối hóa đơn làm tròn đến 2 chữ số thập phân theo `HALF_EVEN`. API trả chuỗi decimal và mã tiền tệ.

Với định danh như số tài khoản hoặc mã vận đơn, dù chỉ có chữ số, **chưa chắc là một con số để tính toán**. Nếu cần giữ số 0 đầu, không cộng trừ, và độ dài cố định, dùng **chuỗi** ngay từ mô hình miền.

## 3. Java: chọn kiểu số theo ý nghĩa

| Kiểu Java | Phạm vi hoặc cách biểu diễn | Có thể biểu diễn chính xác điều gì? | Cảnh báo |
| --- | --- | --- | --- |
| `int` | Signed 32 bit: `-2^31` đến `2^31 - 1` | Số nguyên trong phạm vi | Tràn có thể tạo giá trị sai khi dùng phép toán thường |
| `long` | Signed 64 bit: `-2^63` đến `2^63 - 1` | Số nguyên trong phạm vi | Không đủ cho số nguyên tùy ý |
| `BigInteger` | Số nguyên với độ lớn được giới hạn bởi tài nguyên/triển khai | Số nguyên rất lớn | Driver/store đích có thể không hỗ trợ |
| `float` / `double` | IEEE 754 dấu phẩy động nhị phân; `double` thường có 53 bit độ chính xác phần trị | Một số nguyên/nhị phân hữu hạn trong giới hạn | Nhiều số thập phân như 0.1 không biểu diễn chính xác |
| `BigDecimal` | Số thập phân bằng **unscaled integer × 10^(-scale)** | Số thập phân hữu hạn với precision/scale do ứng dụng kiểm soát | Phép chia có thể cần rounding mode; lưu xuống store có thể bị giới hạn |
| `String` | Chuỗi ký tự | Giữ nguyên biểu diễn văn bản của số | Không có toán học, thứ tự từ điển khác thứ tự số |

### 3.1. Tràn số nguyên là vấn đề độc lập với độ chính xác thập phân

```java
long max = Long.MAX_VALUE;
long wrong = max + 1;             // Tràn: ra Long.MIN_VALUE

Math.addExact(max, 1);            // ArithmeticException
BigInteger exact = BigInteger.valueOf(max).add(BigInteger.ONE);

BigInteger huge = new BigInteger("9223372036854775808");
// huge.longValueExact();          // ArithmeticException: ngoài phạm vi long
long truncated = huge.longValue(); // Mất thông tin, không dùng khi cần exact
```

Đừng dùng `longValue()`, `intValue()`, `doubleValue()` như cách chuyển đổi mặc định nếu cần bảo toàn giá trị. Chọn `longValueExact()`, `intValueExact()` hoặc kiểm tra giới hạn/range trước khi chuyển. Các phép toán nguyên thủy cần phát hiện overflow có thể dùng `Math.addExact`, `subtractExact`, `multiplyExact`.

### 3.2. Số thập phân khác số nhị phân dấu phẩy động

```java
double a = 0.1 + 0.2;
System.out.println(a);            // 0.30000000000000004

BigDecimal b = new BigDecimal("0.1")
    .add(new BigDecimal("0.2"));
System.out.println(b);            // 0.3

BigDecimal risky = new BigDecimal(0.1);
// Phản ánh xấp xỉ nhị phân của 0.1 đã có trong double.
BigDecimal fromText = new BigDecimal("0.1"); // Chính xác theo chữ số đầu vào
```

`BigDecimal.valueOf(0.1)` thường tạo chuỗi dễ đọc hơn so với `new BigDecimal(0.1)`, nhưng **không phục hồi chữ số đã mất** nếu nguồn ban đầu bị chuyển qua `double`. Với tiền và dữ liệu cần exact decimal, nhận trực tiếp **chuỗi decimal**, `BigDecimal` hoặc số nguyên ở đơn vị nhỏ nhất.

### 3.3. Precision và scale không phải cùng một đại lượng

- **Precision:** Tổng số chữ số có nghĩa của hệ số thập phân.
- **Scale:** Số chữ số sau dấu thập phân trong biểu diễn `unscaled × 10^(-scale)`. Scale có thể âm với số dạng lũy thừa 10.
- `new BigDecimal("12.3400")` có **precision 6**, **scale 4**; giá trị bằng `12.34` nhưng biểu diễn giữ bốn chữ số phần thập phân.
- `new BigDecimal("1000").stripTrailingZeros()` có thể được biểu diễn dưới dạng khoa học với scale âm; đừng dùng `stripTrailingZeros()` nếu hợp đồng cần giữ cách ghi ban đầu.

```java
BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

boolean numericEqual = first.compareTo(second) == 0; // true
boolean sameRepresentation = first.equals(second);   // false

System.out.println(first.precision()); // 2
System.out.println(first.scale());     // 1
System.out.println(second.scale());    // 2
```

`equals` của `BigDecimal` xét cả scale. Nếu dùng làm khóa trong `Map`/`Set` hoặc so sánh snapshot, phải biết rõ **so sánh giá trị số** hay **so sánh biểu diễn**.

## 4. Quy tắc làm tròn và bảo toàn chữ số

### 4.1. Không để phép chia tự quyết định

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

// one.divide(three); // ArithmeticException: kết quả thập phân vô hạn
BigDecimal rounded = one.divide(
    three, 6, RoundingMode.HALF_EVEN
); // 0.333333
```

Quy tắc “làm tròn 2 chữ số” vẫn thiếu thông tin: *làm tròn khi nào*, *dùng chế độ nào*, *áp dụng trên từng dòng hay tổng*? Hai cách khác nhau cho kết quả khác nhau:

```java
BigDecimal line1 = new BigDecimal("0.005");
BigDecimal line2 = new BigDecimal("0.005");

BigDecimal roundEach = line1.setScale(2, RoundingMode.HALF_UP)
    .add(line2.setScale(2, RoundingMode.HALF_UP)); // 0.02

BigDecimal roundTotal = line1.add(line2)
    .setScale(2, RoundingMode.HALF_UP);            // 0.01
```

Hệ thống phải thống nhất cách tính theo yêu cầu nghiệp vụ/pháp lý, không mặc định hai cách tương đương.

### 4.2. Rounding mode thường gặp

| Chế độ | Ý nghĩa rút gọn | Khi sử dụng |
| --- | --- | --- |
| `UNNECESSARY` | Từ chối nếu cần làm tròn | Validate dữ liệu nhập không vượt scale cho phép |
| `HALF_UP` | Khi đúng nửa đơn vị, làm tròn ra xa 0 | Một số quy tắc giá và tính tiền |
| `HALF_EVEN` | Khi đúng nửa đơn vị, chọn chữ số cuối chẵn | Giảm thiên lệch tích lũy trong một số phép tính |
| `DOWN` | Bỏ phần dư theo hướng về 0 | Khi nghiệp vụ chỉ cho cắt phần lẻ |
| `CEILING` / `FLOOR` | Làm tròn hướng +∞ / -∞ | Phải phân biệt số âm, không nhầm với “lên/xuống” theo độ lớn |

Dùng `MathContext` khi hợp đồng quy định **số chữ số có nghĩa** cho phép toán; `setScale` khi quy định **số chữ số sau dấu thập phân**.

```java
BigDecimal source = new BigDecimal("1234.56789");
BigDecimal twoFractionDigits = source.setScale(
    2, RoundingMode.HALF_EVEN
); // 1234.57

BigDecimal fourSignificantDigits = source.round(
    new MathContext(4, RoundingMode.HALF_EVEN)
); // 1235
```

Hai kết quả trả lời hai yêu cầu khác nhau. `MathContext.DECIMAL128` sử dụng 34 chữ số có nghĩa cho các phép tính Java có chỉ định context; nó **không tự biến mọi `BigDecimal` thành BSON Decimal128** hay cho phép lưu giá trị vượt giới hạn Decimal128.

### 4.3. Đổi tiền sang đơn vị nhỏ nhất một cách kiểm soát

Ví dụ nghiệp vụ chỉ dùng USD với **2 chữ số sau dấu thập phân** và đảm bảo tổng số cent nằm trong `long`:

```java
static long toUsdCents(BigDecimal usd) {
    BigDecimal exact = usd.setScale(2, RoundingMode.UNNECESSARY);
    return exact.movePointRight(2).longValueExact();
}

static BigDecimal fromUsdCents(long cents) {
    return BigDecimal.valueOf(cents, 2);
}

long cents = toUsdCents(new BigDecimal("19.99")); // 1999
BigDecimal back = fromUsdCents(cents);           // 19.99

// toUsdCents(new BigDecimal("19.999")); // ArithmeticException
// toUsdCents(new BigDecimal("99999999999999999999.99"));
// -> ArithmeticException khi vượt miền long
```

Giá trị lớn hơn phạm vi `long` phải được mô hình hóa bằng `BigInteger` ở đơn vị nhỏ nhất, hoặc decimal native đủ rộng nếu kho dữ liệu hỗ trợ. **Không giả định mọi tiền tệ có 2 chữ số lẻ**: cần bảng quy tắc cho từng currency và loại nghiệp vụ.

## 5. Ranh giới truyền dữ liệu: JSON, JavaScript và API

JSON có cú pháp số nhưng **không quy định** tất cả thư viện phải lưu số bằng kiểu có độ chính xác vô hạn. JavaScript `Number` thường sử dụng dấu phẩy động nhị phân 64 bit: các số nguyên liên tiếp chỉ được biểu diễn chính xác trong vùng `-(2^53 - 1)` đến `2^53 - 1`. Một backend Java có thể trả JSON hợp lệ nhưng trình duyệt đã đổi giá trị khi parse.

Ví dụ dễ xảy ra:

```json
{
  "orderId": 9007199254740993,
  "quantity": 123456789012345678901234567890,
  "amount": 19.99
}
```

Client dùng JavaScript `JSON.parse` có thể không bảo toàn số nguyên lớn; `amount` cũng không trở thành decimal exact chỉ vì biểu diễn trên JSON có hai chữ số. Khi API cần exact, cân nhắc kiểu **chuỗi decimal trong hợp đồng**:

```json
{
  "orderId": "9007199254740993",
  "quantity": "123456789012345678901234567890",
  "unitPrice": "19.9900",
  "currency": "USD",
  "unitPriceScale": 4
}
```

Quy tắc triển khai:

1. Định nghĩa format canonical: dấu `-` nếu âm, dấu chấm `.` cho phần thập phân, không dấu phân cách hàng nghìn, không dựa locale. Có hay không chấp nhận exponent `e/E` phải rõ.
2. Định nghĩa giới hạn ký tự, số chữ số nguyên, chữ số phần lẻ, miền giá trị và độ chính xác. Tránh parse chuỗi có hàng triệu chữ số.
3. Nếu API xuất chuỗi, client **không chuyển sang `Number` để rồi chuyển lại**. Client cần thư viện decimal/integer arbitrary precision, hoặc giữ chuỗi khi chỉ hiển thị.
4. Nếu API xuất số JSON, phải có hợp đồng cho client: kiểu nào xử lý, số nguyên tối đa bao nhiêu, làm tròn ở đâu.
5. Không serialize số lớn thành notation khoa học một cách bất ngờ. `toPlainString()` phù hợp khi cần chuỗi thập phân không exponent, nhưng phải giới hạn scale để tránh chuỗi quá dài.
6. Khi tạo chữ ký request/idempotency hash, nhất quán cách chuẩn hóa `1.0`, `1.00`, `+1`, `01`; nếu scale có nghĩa nghiệp vụ, không tự loại các số 0 cuối.

Một định danh toàn số nên dùng string ngay cả khi hiện nằm trong phạm vi `long`. Nhu cầu giữ số 0 đầu, format hoặc mở rộng định danh có thể khiến phép toán số trở thành sai mô hình.

## 6. Ma trận khả năng biểu diễn trong NoSQL

| Nhu cầu | MongoDB (BSON) | Redis | Cassandra (CQL) | Neo4j (property) |
| --- | --- | --- | --- | --- |
| Số nguyên signed 32 bit | `Int32` | Chuỗi/giá trị integer do lệnh xử lý | `int` | `INTEGER` 64 bit |
| Số nguyên signed 64 bit | `Int64` | `INCRBY` và các lệnh số nguyên trong phạm vi signed 64 bit | `bigint` | `INTEGER` 64 bit |
| Số nguyên vượt 64 bit | Không có BSON BigInteger native; cân nhắc `Decimal128` nếu khớp hoặc chuỗi/schema riêng | Lưu chuỗi; phép toán số nguyên tiêu chuẩn không đủ | `varint`, Java `BigInteger` | Không có property BigInteger tùy ý native; lưu chuỗi hoặc mô hình riêng |
| Thập phân chính xác | BSON `Decimal128` với **34 chữ số có nghĩa** và dải số mũ hữu hạn | Chuỗi decimal hoặc integer scaled; không có decimal tùy ý native cho lệnh số học thông dụng | `decimal`, Java `BigDecimal` | Không có property BigDecimal native; dùng integer scaled/chuỗi |
| Số dấu phẩy động | `Double` | Lệnh số thực/ZSET score với semantics dấu phẩy động | `float`, `double` | `FLOAT` (double precision) |
| Sắp xếp/range theo giá trị số | Đúng khi dùng kiểu số tương thích và index phù hợp | ZSET score có giới hạn độ chính xác; chuỗi thì theo thứ tự từ điển | Kiểu native số trong clustering/index theo truy vấn thiết kế | `INTEGER`/`FLOAT` có so sánh số; chuỗi theo từ điển |

Đây là các **kiểu dữ liệu và giới hạn nguyên tắc**, không phải lời hứa mọi truy vấn đều nhanh. Khi chọn lưu số ở dạng chuỗi, các phép cộng, lọc range, sort và index theo thứ tự số có thể yêu cầu cấu trúc dữ liệu khác hoặc tiền xử lý.

## 7. MongoDB: Int64, Double và BSON Decimal128

### 7.1. Chọn đúng BSON type

MongoDB có các BSON numeric type thường gặp: `int32`, `int64`, `double`, `decimal128`.

- `Int32/Int64` chứa số nguyên đúng phạm vi; `Int64` không đủ cho mọi `BigInteger`.
- `Double` có giới hạn độ chính xác nhị phân; không dùng làm nguồn sự thật cho tiền cần decimal exact.
- `Decimal128` lưu decimal theo IEEE 754 decimal128 với **tối đa 34 chữ số có nghĩa**, phạm vi exponent hữu hạn. `BigDecimal` Java có thể có nhiều chữ số hơn và **không phải mọi giá trị `BigDecimal` đều biểu diễn chính xác bằng Decimal128**.
- Decimal128 có các giá trị đặc biệt như NaN/Infinity. Nếu nghiệp vụ chỉ chấp nhận tiền hữu hạn, cần validate và tránh đưa giá trị đặc biệt vào pipeline.

**Ví dụ Java MongoDB Sync Driver** (giả định `collection` là `MongoCollection<Document>`, import được lược bớt):

```java
import org.bson.Document;
import org.bson.types.Decimal128;
import java.math.BigDecimal;
import java.math.BigInteger;

BigDecimal price = new BigDecimal("12345678901234567890.1234");
Decimal128 storedPrice = new Decimal128(price); // Giá trị minh họa nằm trong giới hạn

// Long chỉ dùng sau khi kiểm tra giới hạn.
BigInteger suppliedCount = new BigInteger("9223372036854775807");
long count64 = suppliedCount.longValueExact();

Document invoice = new Document("_id", "inv-104")
    .append("priceExact", storedPrice)
    .append("count64", count64)
    .append("currency", "USD");

collection.insertOne(invoice);

Document saved = collection.find(
    new Document("_id", "inv-104")
).first();

BigDecimal recovered = saved
    .get("priceExact", Decimal128.class)
    .bigDecimalValue();

if (recovered.compareTo(price) != 0) {
    throw new IllegalStateException("Decimal value changed");
}
```

Giá trị vượt số chữ số có nghĩa/range mà Decimal128 chứa được phải **bị từ chối ở ranh giới chuyển kiểu** hoặc chuyển sang cách lưu khác được khai báo, không âm thầm giảm precision. `Decimal128.bigDecimalValue()` chỉ áp dụng cho giá trị có thể quy đổi thành `BigDecimal` hữu hạn theo semantics tương ứng.

MongoDB Extended JSON có cách biểu diễn kiểu rõ ràng, ví dụ:

```json
{
  "amount": { "$numberDecimal": "19.9900" },
  "maxSigned64": { "$numberLong": "9223372036854775807" }
}
```

Đây là dạng **Extended JSON** để bảo toàn metadata BSON khi truyền/hiển thị trong công cụ MongoDB; API HTTP thông thường không tự hiểu `$numberDecimal` nếu chưa có hợp đồng xử lý.

### 7.2. Chỉ mục, filter và update cần giữ cùng kiểu

Giả sử `amount` lưu bằng Decimal128. Ứng dụng nên gửi literal/bound parameter Decimal128 khi cần so sánh số ở trường đó. Tránh một phần dữ liệu lưu `Double`, phần khác `Decimal128` chỉ vì nguồn nhập khác nhau; kiểu không nhất quán khiến việc chẩn đoán, tổng hợp, round-trip và ứng dụng schema validation phức tạp.

Nếu tăng tiền bằng `$inc`, giá trị tăng phải có kiểu decimal thích hợp; ngoài ra cần tính rõ ranh giới nguyên tử và business transaction. Không lấy số từ JSON, parse thành `double` rồi convert lại Decimal128: chữ số đã mất không thể phục hồi.

**Quyết định thiết kế:** Cần hơn 34 chữ số có nghĩa hoặc exponent ngoài Decimal128? Có thể lưu canonical decimal string cùng trường metadata scale/unit, hoặc tách thành một mô hình chuyên biệt; khi đó index so sánh số và aggregation native không còn tự nhiên. Đừng đặt mục tiêu lưu được “vô hạn chữ số” rồi mặc định mọi truy vấn range vẫn làm việc như numeric native.

## 8. Redis: integer command, ZSET score và decimal string

Redis lưu giá trị key-value chủ yếu như byte/string và cung cấp một số lệnh số học trên nội dung có dạng số.

### 8.1. Các lệnh integer có giới hạn signed 64 bit

```redis
SET order:104:amountMinor 1999
INCRBY order:104:amountMinor 1
GET order:104:amountMinor
```

`INCR`/`INCRBY` và `HINCRBY` làm việc trên số nguyên trong phạm vi signed 64 bit. Nếu giá trị hoặc kết quả vượt phạm vi, server trả lỗi; không thể dùng những lệnh này để cộng `BigInteger` có hàng trăm chữ số.

Java với Lettuce (biến `connection` là `StatefulRedisConnection<String,String>`):

```java
long deltaMinor = 1999L;
String key = "orders:prod:balanceMinor:account-42";

Long newBalanceMinor = connection.sync().incrby(key, deltaMinor);
// Redis xử lý phép tăng trên một key như một thao tác nguyên tử.
// Exception có thể xảy ra nếu dữ liệu không phải số nguyên hợp lệ hoặc overflow.
```

Nếu số tiền nằm trong phạm vi signed 64 bit sau khi đổi thành đơn vị nhỏ nhất, **integer scaled** là lựa chọn dễ kiểm chứng. Nếu vượt, phải thiết kế phép toán với `BigInteger` ở ứng dụng, đồng bộ cạnh tranh bằng transaction/CAS hoặc chuyển nguồn sự thật sang store có kiểu phù hợp.

### 8.2. Decimal string không tự có phép toán decimal chính xác

```redis
SET invoice:104:taxAmount "0.0750"
GET invoice:104:taxAmount
```

Java có thể đọc chuỗi và gọi `new BigDecimal(value)`, nhưng nếu nhiều request cùng đọc–tính–ghi bằng `GET` rồi `SET` riêng lẻ, chúng có thể ghi đè nhau. Cần dùng `WATCH/MULTI/EXEC` và retry có giới hạn, hoặc tập trung thao tác vào một nguồn có transaction phù hợp.

`INCRBYFLOAT` và việc dùng số thực qua script Lua không phù hợp để cam kết **decimal exact** cho tiền. Redis Lua truyền thống dùng số kiểu dấu phẩy động trong các phép toán; `tonumber` với số nguyên rất lớn có thể mất chữ số. Nếu nghiệp vụ cần decimal có độ chính xác vô hạn, phải chủ động chọn thuật toán, giới hạn và cơ chế đồng thời chứ không gọi một lệnh float rồi mong kết quả exact.

### 8.3. Redis ZSET score không chứa chính xác mọi số lớn

Sorted Set dùng **score dạng floating point double precision**. Điều này hữu ích cho bảng xếp hạng, nhưng score không thể phân biệt mọi số nguyên liên tiếp ngoài vùng an toàn của `Number` 53 bit; cũng không chứa chính xác mọi decimal như `0.1`.

Ví dụ hai ID thứ tự có thể khác nhau:

```text
9007199254740992
9007199254740993
```

Chuyển trực tiếp hai số này sang ZSET score có thể khiến chúng không còn phân biệt theo kỳ vọng. Nếu giá trị lớn là ID, **lưu ID trong member** và chỉ dùng score cho một thuộc tính có miền/độ chính xác phù hợp. Nếu phải sort số nguyên tùy ý, cân nhắc mô hình khóa cố định bề rộng và mã hóa thứ tự được thiết kế/kiểm thử, hoặc sử dụng store hỗ trợ numeric native tương ứng. Sort chuỗi số bình thường theo từ điển sẽ cho `"10" < "2"`, khác thứ tự số.

## 9. Cassandra: CQL varint và decimal cho dữ liệu chính xác rộng

Cassandra có nhiều kiểu CQL: `int` (32 bit), `bigint` (signed 64 bit), `varint` (số nguyên độ chính xác tùy ý) và `decimal` (số thập phân độ chính xác tùy ý theo mô hình decimal). Với Cassandra Java Driver 4, `varint` ánh xạ thuận tiện sang `BigInteger` và `decimal` sang `BigDecimal`.

### 9.1. Schema theo kiểu số thực sự cần

```sql
CREATE TABLE metrics_by_id (
    id uuid PRIMARY KEY,
    exact_count varint,
    exact_rate decimal,
    recorded_at timestamp
);
```

Ở schema này, `exact_count` có thể chứa số nguyên lớn hơn `long`; `exact_rate` giữ decimal theo representation được lưu. Cassandra `decimal` không bị ràng buộc bởi giới hạn cố định **34 chữ số có nghĩa** giống BSON Decimal128. Tuy nhiên, dữ liệu quá dài vẫn tốn lưu trữ, băng thông và CPU; ứng dụng phải áp hạn mức theo domain.

### 9.2. Java Driver: bind trực tiếp BigInteger và BigDecimal

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.UUID;

BigInteger exactCount = new BigInteger(
    "1234567890123456789012345678901234567890"
);
BigDecimal exactRate = new BigDecimal(
    "0.0000000000000001234567890123456789"
);
UUID id = UUID.randomUUID();

PreparedStatement insert = session.prepare(
    "INSERT INTO metrics_by_id " +
    "(id, exact_count, exact_rate) VALUES (?, ?, ?)"
);
session.execute(insert.bind(id, exactCount, exactRate));

PreparedStatement select = session.prepare(
    "SELECT exact_count, exact_rate FROM metrics_by_id WHERE id = ?"
);
Row row = session.execute(select.bind(id)).one();

BigInteger storedCount = row.getBigInteger("exact_count");
BigDecimal storedRate = row.getBigDecimal("exact_rate");

if (!storedCount.equals(exactCount)
        || storedRate.compareTo(exactRate) != 0) {
    throw new IllegalStateException("Numeric round-trip mismatch");
}
```

`session` là `CqlSession` đang dùng lại, keyspace đã được chọn đúng và table đã được tạo trước. `getBigDecimal`/`getBigInteger` cần kiểm tra `null` nếu schema cho phép giá trị thiếu; ví dụ này giả định bản ghi tồn tại và hai trường có giá trị.

### 9.3. Độ chính xác không có nghĩa là không có giới hạn

Cassandra `decimal`/`varint` hỗ trợ miền giá trị rộng, nhưng vẫn có giới hạn vật lý về kích thước, số chữ số, băng thông, bộ nhớ, độ trễ và độ lớn của partition. **Tránh** nhận số với precision/scale tùy ý từ HTTP rồi ghi không kiểm soát.

Chỉ mục và mô hình truy vấn phải đi cùng schema: muốn lọc/sort theo numeric value trong Cassandra không có nghĩa tự động thêm `WHERE exact_rate > ?` trên mọi bảng; truy vấn phải tuân thủ partition/clustering key và cơ chế indexing hỗ trợ. Một cột decimal có thể chính xác về giá trị nhưng không thuận tiện cho một đường truy vấn không được thiết kế trước.

Cũng phân biệt `bigint` của Cassandra (64 bit) với `BigInteger` của Java: từ “big” trong tên không có nghĩa là precision vô hạn.

## 10. Neo4j: thuộc tính Integer, Float và giới hạn của số lớn

Neo4j property number chủ yếu gồm **`INTEGER` signed 64 bit** và **`FLOAT` dấu phẩy động double precision**. Không có property numeric native có semantics tương đương Java `BigInteger` hoặc `BigDecimal` tùy ý.

Khi lưu số tiền:

- Nếu miền giá trị phù hợp signed 64 bit và có scale cố định, ưu tiên lưu **integer ở đơn vị nhỏ nhất**, kèm currency/scale rõ ràng.
- Nếu số quá lớn, có thể lưu canonical string hoặc mô hình chuyên biệt, nhưng Cypher không tự cộng/trừ/sắp xếp chuỗi đó theo giá trị số.
- Không chuyển `BigDecimal` sang `double` rồi lưu `FLOAT` nếu nghiệp vụ yêu cầu decimal exact.

Ví dụ Java Neo4j Driver dùng integer scaled:

```java
BigDecimal usd = new BigDecimal("19.99");
long amountMinor = usd.setScale(2, RoundingMode.UNNECESSARY)
    .movePointRight(2)
    .longValueExact();

try (var session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {
    session.executeWrite(tx -> {
        tx.run(
            "MERGE (o:Order {id: $id}) " +
            "SET o.amountMinor = $amountMinor, o.currency = $currency",
            Map.of(
                "id", "ord-104",
                "amountMinor", amountMinor,
                "currency", "USD"
            )
        ).consume();
        return null;
    });
}
```

`neo4jDriver` được cấu hình từ trước; các import như `SessionConfig`, `Map`, `BigDecimal` được lược bớt. Trước khi lấy ra JSON/hiển thị, chuyển `amountMinor` thành `BigDecimal.valueOf(amountMinor, 2)`. Tên thuộc tính `amountMinor` giúp tránh hiểu nhầm rằng giá trị `1999` là USD.

**Một câu truy vấn Cypher** như `ORDER BY o.amountText` chỉ sắp xếp từ điển nếu trường được lưu bằng string; nó không có bảo đảm tương đương sort decimal. Nếu cần query theo khoảng tiền và aggregation, lựa chọn numeric storage nên xuất phát từ query contract chứ không chỉ từ việc “lưu được”.

## 11. Thiết kế dữ liệu xuyên nhiều store

Hãy xét ứng dụng Java với bốn mục tiêu:

| Dữ liệu | Nguồn sự thật được chọn | Bản sao/đích khác | Quy tắc chuyển đổi |
| --- | --- | --- | --- |
| Giá bán cần decimal chính xác | MongoDB `Decimal128` khi miền giá trị phù hợp | API JSON, sự kiện | Encode thành canonical decimal string, không đi qua `double` |
| Số lượng cực lớn | Cassandra `varint` | API, tính toán Java | `BigInteger` ↔ string; không ép sang `long` khi vượt phạm vi |
| Số dư tích lũy ở đơn vị nhỏ nhất | Redis integer hoặc store giao dịch bền vững theo nghiệp vụ | Dashboard Neo4j/Redis cache | Chỉ dùng `long` khi có bound; chuyển bằng `longValueExact` |
| Quan hệ đồ thị kèm tổng tiền | Neo4j `INTEGER` minor units nếu đủ phạm vi | Service báo cáo | Currency và scale là phần của hợp đồng; không hiểu tiền bằng float |

Mỗi lần đổi kiểu cần một **ranh giới được kiểm soát**:

```mermaid
flowchart LR
    A["Đầu vào: decimal string + unit"] --> B["Java: parse + validate"]
    B --> C["Domain: BigDecimal/BigInteger"]
    C --> D{"Kiểu đích có chứa chính xác?"}
    D -->|Có| E["Driver: encode native type"]
    D -->|Không| F["Từ chối hoặc chọn schema khác"]
    E --> G["NoSQL store"]
    G --> H["Driver: decode"]
    H --> I["Kiểm tra round-trip"]
    I --> J["API: serialize theo hợp đồng"]
```

Không nên có nhánh tự động “nếu quá lớn thì ép xuống double”. Khi số không nằm trong miền hỗ trợ, **fail fast** với lỗi validation/schema hợp lý sẽ dễ kiểm soát hơn việc âm thầm ghi sai.

### 11.1. Mẫu domain validation ở Java

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.RoundingMode;

record ExactQuantity(BigInteger value) {
    ExactQuantity {
        if (value == null || value.signum() < 0
                || value.toString().length() > 60) {
            throw new IllegalArgumentException("Invalid quantity");
        }
    }
}

record ExactPrice(String currency, BigDecimal amount) {
    ExactPrice {
        if (!"USD".equals(currency) || amount == null) {
            throw new IllegalArgumentException("Invalid currency/amount");
        }
        // Miền minh họa: 16 chữ số nguyên, tối đa 4 chữ số thập phân.
        if (amount.signum() < 0
                || amount.compareTo(
                    new BigDecimal("9999999999999999.9999")) > 0) {
            throw new IllegalArgumentException("Amount out of range");
        }
        amount = amount.setScale(4, RoundingMode.UNNECESSARY);
    }
}
```

Đây là một schema domain minh họa **cố ý giới hạn USD**. `ExactQuantity.value.toString().length()` là cách kiểm tra đơn giản cho số không âm đã parse; tại biên HTTP còn phải giới hạn chiều dài **trước khi gọi `new BigInteger(text)`** để chống input cực lớn. Với `BigDecimal`, giới hạn cả số chữ số, exponent và scale của chuỗi trước/sau parse; đừng chỉ kiểm tra giá trị sau khi một chuỗi exponent cực lớn đã được chấp nhận.

### 11.2. Bảo toàn đơn vị và scale trong event

Giả sử phát sự kiện tổng tiền từ MongoDB tới dịch vụ đồ thị:

```json
{
  "schemaVersion": 2,
  "eventId": "evt-104",
  "orderId": "ord-104",
  "amount": "19.9900",
  "currency": "USD",
  "amountScale": 4,
  "roundingPolicy": "NONE_AT_INGEST"
}
```

Nếu Neo4j lưu số tiền dưới dạng cent, consumer chỉ chuyển khi đã có quy tắc làm tròn xuống scale 2 hoặc xác nhận số lẻ cuối là 0. Với `19.9900`, chuyển ra cent là chính xác; với `19.9990`, phải làm tròn theo chính sách hoặc từ chối, không đơn giản cắt phần thập phân. Event nên có version để consumer biết ý nghĩa trường khi schema thay đổi.

## 12. Những sai lầm thường gặp

1. **Nhầm `bigint` với `BigInteger`:** CQL `bigint` và BSON Int64 là signed 64 bit, khác CQL `varint` và Java `BigInteger`.
2. **Dùng `double` cho tiền:** `0.1 + 0.2` không bằng `0.3` chính xác trong nhị phân floating point.
3. **Dùng `new BigDecimal(double)` sau khi giá trị đã qua `double`:** Không thể khôi phục chữ số đã mất.
4. **Gửi số nguyên lớn trong JSON dưới dạng number cho frontend JavaScript:** Mất khả năng phân biệt các ID liên tiếp ngoài vùng an toàn 53 bit.
5. **Chuyển BigInteger sang long bằng `longValue()`:** Có thể đổi giá trị âm thầm thay vì ném lỗi.
6. **Coi BSON Decimal128 là decimal vô hạn:** Nó giới hạn 34 chữ số có nghĩa và phạm vi exponent.
7. **Coi Redis ZSET score là số nguyên tùy ý:** Score là floating point và không giữ mọi integer lớn.
8. **Coi Neo4j FLOAT là decimal exact:** Cần integer scaled hoặc mô hình khác cho số tiền chính xác.
9. **Lưu số lớn dạng string rồi dùng ORDER BY/so sánh từ điển:** `"100"` có thể đứng trước `"20"` dù 100 lớn hơn 20.
10. **Để mỗi service tự quyết quy tắc rounding:** Tính tổng theo từng dòng và theo tổng có thể sai khác.
11. **Không khóa unit/currency/scale:** `1999` không cho biết đó là 1999 USD, 19.99 USD hay 1999 điểm.
12. **Không kiểm tra giá trị đặc biệt và input cực lớn:** NaN/Infinity của floating/Decimal128, số mũ cực đoan và hàng triệu chữ số có thể gây lỗi hoặc quá tải.

## 13. Kiểm thử precision, range và round-trip

Một bộ kiểm thử tối thiểu cần kiểm tra cả **giá trị** và **cách biểu diễn** theo hợp đồng.

| Test | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Overflow Java | `Long.MAX_VALUE + 1` | Dùng phép exact thì phát hiện lỗi |
| BigInteger vượt signed 64 bit | `9223372036854775808` | Cassandra `varint` giữ nguyên; Mongo Int64/Neo4j INTEGER/Redis INCRBY không nhận dưới dạng integer native |
| JSON JavaScript | `9007199254740993` | Gửi bằng string để client không làm mất chữ số |
| Decimal exact | `0.1 + 0.2` | `BigDecimal` từ chuỗi cho `0.3` |
| Scale | `1.0` và `1.00` | Giá trị bằng nhau qua `compareTo`, scale khác theo `equals` |
| Rounding half | `0.005` về scale 2 | `HALF_UP` và `HALF_EVEN` theo hợp đồng, không mặc định |
| Không cho làm tròn | `19.999` về scale 2 | `UNNECESSARY` ném lỗi |
| MongoDB Decimal128 | Decimal trong giới hạn 34 chữ số có nghĩa | Ghi/đọc và so sánh `BigDecimal` không đổi giá trị |
| MongoDB vượt Decimal128 | Một giá trị cần hơn 34 chữ số có nghĩa không làm tròn | Từ chối hoặc dùng schema thay thế được khai báo |
| Redis integer boundary | `INCRBY` từ `Long.MAX_VALUE` thêm 1 | Nhận lỗi overflow, dữ liệu không bị ép vòng |
| Redis ZSET score | Hai số nguyên liền nhau quanh `2^53` | Không dùng score để giả định nhận diện số nguyên chính xác |
| Cassandra varint/decimal | 40 chữ số nguyên và decimal precision cao | Round-trip bảo toàn giá trị theo codec |
| Neo4j amountMinor | `1999` cent, `USD` | Đọc lại thành `19.99` USD theo schema |
| So sánh string số | `"2"`, `"10"`, `"100"` | Phát hiện thứ tự từ điển khác số học |
| Đổi đơn vị | USD ↔ cent hoặc ms ↔ s | Có quy tắc scale và kiểm tra tràn/độ chính xác |
| Ràng buộc input | Chuỗi triệu chữ số hoặc exponent cực đoan | Bị từ chối theo giới hạn trước khi tiêu tốn tài nguyên quá mức |

### 13.1. Ví dụ kiểm tra round-trip trong Java

```java
static void assertExact(BigDecimal expected, BigDecimal actual) {
    if (expected.compareTo(actual) != 0) {
        throw new AssertionError(
            "Expected " + expected.toPlainString() +
            ", actual " + actual.toPlainString()
        );
    }
}

// Nếu scale là một phần của contract, kiểm tra thêm:
// if (expected.scale() != actual.scale()) throw new AssertionError(...);

static void assertExact(BigInteger expected, BigInteger actual) {
    if (!expected.equals(actual)) {
        throw new AssertionError("Integer value changed");
    }
}
```

So sánh `compareTo` là đủ khi chỉ quan tâm **giá trị số**; nếu yêu cầu giữ chính xác biểu diễn (ví dụ `19.9900` với scale 4), phải kiểm tra thêm `scale` và chuỗi canonical. Đây là quyết định nghiệp vụ, không có một phép so sánh mặc định đúng cho mọi tình huống.

### 13.2. Test hệ thống trước khi thay schema

Khi đổi một trường từ `long` sang `decimal` hoặc string, hãy chạy phép thử qua toàn bộ đường đi: HTTP request → DTO → domain → driver → store → event → consumer → HTTP response. Các nơi dễ sót gồm serializer JSON, mapping ORM/driver, aggregation, hash/idempotency key, cache, sort, report export và frontend.

Trước khi migrate dữ liệu, xác định xem các số đã lưu ở `double` có còn đủ nguồn gốc để phục hồi hay chưa. Đổi kiểu lưu từ double sang Decimal128 **không tự chữa** những chữ số đã mất.

## 14. Bài tập thiết kế

**Bối cảnh:** Một nền tảng thương mại điện tử Java dùng MongoDB cho đơn hàng, Redis cho cache và ranking, Cassandra cho chuỗi đo lường/đếm lớn, Neo4j cho quan hệ khách hàng và lịch sử tương tác. Dữ liệu sau cần trao đổi:

| Trường | Ví dụ | Yêu cầu |
| --- | --- | --- |
| `orderId` | `"00009223372036854775808"` | Giữ số 0 đầu, không dùng để cộng |
| `amount` | `"12345678901234567890.1234"` | Decimal exact, currency USD, tối đa 4 chữ số thập phân |
| `eventCount` | `"123456789012345678901234567890123456789"` | Số nguyên lớn, cần cộng chính xác |
| `rankScore` | `0.875` | Chấp nhận floating-point nếu chỉ dùng ranking |
| `invoiceTotal` | `"19.9950"` | Xuất hóa đơn đến 2 chữ số theo một rounding policy xác định |

**Yêu cầu thực hành:**

1. Chọn kiểu Java cho từng trường, giải thích tại sao `long`, `BigInteger`, `BigDecimal`, `String` hay `double` phù hợp hoặc không.
2. Chọn kiểu lưu của MongoDB, Redis, Cassandra và Neo4j khi dữ liệu đó cần tồn tại ở mỗi nơi. Nêu rõ trường nào **không thể** lưu bằng kiểu số native mà không mất giá trị.
3. Thiết kế JSON API với quy tắc canonical, validation, unit/scale và lỗi cho input ngoài giới hạn.
4. Viết ít nhất năm phép thử: overflow, JSON safe integer, Decimal128 giới hạn, Redis score 53 bit, làm tròn trước/sau cộng.
5. Phân biệt chính sách cho `rankScore` (có thể xấp xỉ) với `amount`/`eventCount` (cần exact). Nếu phải lọc range và sort numeric, thiết kế thêm index hoặc store phù hợp.

**Gợi ý lời giải:** `orderId` nên là string; `amount` và `invoiceTotal` dùng `BigDecimal` ở Java, MongoDB Decimal128 nếu nằm trong giới hạn; `eventCount` dùng `BigInteger` ở Java và Cassandra `varint`; Neo4j/Redis có thể lưu string nếu chỉ cần hiển thị, nhưng phép toán/sort sẽ cần giải pháp riêng. Với `rankScore`, double/ZSET score có thể đủ khi hợp đồng chấp nhận sai số. Không làm tròn `invoiceTotal` trước khi biết giai đoạn tính toán nào được phép.

## 15. Checklist đưa kiểu số vào production

- [ ] Trường có miền giá trị min/max, dấu âm, unit/currency và scale được tài liệu hóa.
- [ ] Chọn `BigInteger` hoặc `BigDecimal` khi cần exact; các chuyển đổi về primitive dùng API kiểm tra phạm vi.
- [ ] Rounding mode, thời điểm làm tròn và cấp độ precision trung gian được quy định.
- [ ] Biên HTTP kiểm tra định dạng, độ dài, precision, scale và exponent trước khi parse/tính toán.
- [ ] JSON hợp đồng bảo toàn số nguyên lớn, decimal exact và số 0 đầu nếu có.
- [ ] MongoDB lưu Decimal128 **chỉ khi** giá trị nằm trong 34 chữ số có nghĩa và dải hợp lệ.
- [ ] Redis integer commands không vượt signed 64 bit; ZSET score không bị dùng như integer arbitrary precision.
- [ ] Cassandra `varint`/`decimal` được áp giới hạn tài nguyên, schema và query phù hợp.
- [ ] Neo4j số tiền lưu bằng integer scaled khi đủ phạm vi, hoặc schema khác được nêu rõ.
- [ ] String numeric được phân biệt với native numeric về range filter, sort, index và aggregation.
- [ ] Có test round-trip từ request đến response qua các store và event consumer.
- [ ] Schema migration và client cũ không làm thay đổi ý nghĩa số khi mở rộng miền giá trị.

**Tiêu chí hoàn thành:** Với bất kỳ trường số nào, người thiết kế phải nói được **miền giá trị**, **độ chính xác yêu cầu**, **đơn vị và scale**, **chính sách làm tròn**, **kiểu Java/NoSQL** và **phép thử round-trip chứng minh không mất thông tin**. Viết rõ sáu điều này trước khi nối các driver giúp hệ thống tránh những sai số âm thầm và lựa chọn đúng mô hình dữ liệu ngay từ đầu.

