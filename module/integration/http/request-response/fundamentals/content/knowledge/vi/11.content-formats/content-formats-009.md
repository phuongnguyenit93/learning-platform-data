# Độ chính xác số, ngày giờ và múi giờ trong hợp đồng dữ liệu

Một API có thể trả `200 OK`, body là JSON hợp lệ, nhưng hệ thống nhận vẫn tính **sai số tiền** hoặc ghi một cuộc hẹn **lệch giờ**. Nguyên nhân thường không nằm ở kết nối HTTP: nó nằm ở cách client và server thống nhất **ý nghĩa của số, đơn vị, độ chính xác, thời điểm và múi giờ** trên đường truyền.

Bài học thuộc chương **Nội dung và định dạng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, chúng ta sẽ học cách định nghĩa hợp đồng dữ liệu có thể trao đổi đúng giữa Java, JavaScript và các hệ thống khác. Nội dung tập trung vào JSON number, số thập phân, đơn vị tiền, làm tròn, ngày giờ theo ISO 8601/RFC 3339, offset, múi giờ IANA, quy tắc đổi giờ và xử lý lỗi tích hợp.

## 1. HTTP truyền byte; ý nghĩa số và thời gian do hợp đồng quyết định

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "price": 19.99,
  "currency": "USD",
  "createdAt": "2026-11-29T09:00:00Z",
  "deliveryDate": "2026-12-01"
}
```

HTTP xác định status, header và cách chuyển byte của body tới client. `Content-Type: application/json` nói body sử dụng cú pháp JSON. Nhưng **HTTP và JSON không tự quyết định**:

- `price` là giá một sản phẩm hay tổng đơn hàng? Bao gồm thuế chưa? Được phép chính xác mấy chữ số sau dấu thập phân?
- `currency` theo mã tiền tệ nào? Giá là **USD** chứ không phải **VND** được thể hiện ở trường nào?
- `createdAt` là một **thời điểm tuyệt đối**, còn `deliveryDate` là **ngày theo lịch** ở múi giờ nào?
- Nếu dùng số nguyên, đơn vị là **đồng**, **xu**, **mili giây** hay **giây**?
- Nếu hệ thống làm tròn hay chuyển đổi múi giờ, quy tắc nào được phép áp dụng?

Cùng một chuỗi JSON có thể được Java parse thành `BigDecimal`, JavaScript parse thành `Number` và hệ thống khác parse thành kiểu số khác. **Parse thành công chưa chứng minh giá trị nghiệp vụ được giữ nguyên.**

| Lớp xử lý | Ví dụ | Điều lớp đó bảo đảm |
|---|---|---|
| HTTP | `200 OK`, `Content-Type: application/json` | Kết quả trao đổi và media type của body |
| JSON syntax | `19.99`, `"2026-11-29T09:00:00Z"` | Số JSON và string JSON có cú pháp hợp lệ |
| Kiểu dữ liệu bên nhận | Java `BigDecimal`, JS `Number`, Java `Instant` | Cách chương trình biểu diễn và thao tác giá trị |
| **Hợp đồng API** | Đơn vị USD, độ chính xác 2 chữ số, UTC offset | **Ý nghĩa nghiệp vụ** mà hai bên phải giữ nhất quán |

## 2. JSON number không tự bảo đảm số thập phân chính xác

JSON có cú pháp **number**, ví dụ:

```json
{
  "count": 3,
  "price": 19.99,
  "rate": 0.075,
  "largeId": 9007199254740993,
  "scientific": 1.25e3
}
```

Theo RFC 8259, cú pháp JSON hỗ trợ dấu âm, phần thập phân và số mũ. Tuy nhiên, định dạng JSON **không quy định mọi ứng dụng phải dùng cùng kiểu số trong bộ nhớ**. Một số thư viện lưu number dưới dạng decimal chính xác; nhiều ngôn ngữ mặc định chuyển sang số thực nhị phân.

### Vì sao `0.1 + 0.2` có thể khác `0.3`?

JavaScript `Number` thường dùng IEEE 754 binary64. Nhiều phân số thập phân, ví dụ `0.1` và `0.2`, không thể biểu diễn chính xác bằng hữu hạn chữ số nhị phân.

```javascript
console.log(0.1 + 0.2);        // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3); // false
```

Đây là hạn chế của **kiểu số trong chương trình**, không phải “JSON làm thay đổi phép cộng” và cũng không phải HTTP đã gửi sai byte. JSON body `{"price":0.3}` có các ký tự rõ ràng, nhưng cách parse và tính toán tiếp theo quyết định độ chính xác.

Không dùng phép cộng bằng `double`/`Number` rồi kiểm tra bằng `===` hoặc `==` để quyết định những nghiệp vụ cần đúng tuyệt đối từng đơn vị tiền.

### Số nguyên lớn có thể bị biến đổi khi deserialize

Phạm vi số nguyên **có thể biểu diễn chính xác trong JavaScript Number** là từ `-(2^53 - 1)` đến `2^53 - 1`, tương đương `-9007199254740991` đến `9007199254740991`.

```javascript
console.log(Number.MAX_SAFE_INTEGER); // 9007199254740991
console.log(9007199254740992 === 9007199254740993); // true
```

Hai literal trong so sánh có thể trở thành **cùng một giá trị Number** vì làm tròn nhị phân. Nếu server gửi ID dạng JSON number nằm ngoài phạm vi an toàn, client JavaScript có thể nhận ID sai ngay từ bước parse.

**Lựa chọn phổ biến:** nếu ID cần giữ nguyên nhưng có thể rất lớn, dùng **JSON string** với quy tắc định dạng rõ:

```json
{"orderId":"9007199254740993"}
```

ID thường là **định danh**, không phải đại lượng để làm phép cộng. Dùng string còn giúp tránh làm mất số 0 ở đầu nếu hệ thống định nghĩa ID như `"000123"`.

### Những giá trị không thuộc cú pháp JSON

`NaN`, `Infinity` và `-Infinity` **không phải JSON number hợp lệ**. Nếu cần truyền giá trị “không xác định”, phải chọn representation được hợp đồng hỗ trợ (ví dụ `null` với ngữ nghĩa công bố, hoặc trường trạng thái riêng).

```javascript
JSON.stringify({ value: Number.NaN }); // '{"value":null}'
JSON.stringify({ value: Infinity });   // '{"value":null}'
```

JavaScript có thể biến các giá trị số không hữu hạn thành JSON `null` khi stringify một property. Nếu dữ liệu nguồn thật sự bất thường, thay đổi này dễ che khuất lỗi. Hãy validate trước khi serialize.

## 3. Ba cách biểu diễn số thập phân chính xác qua API

Giả sử giá cần trao đổi là **19,99 USD**.

### Cách A: JSON number

```json
{"amount":19.99,"currency":"USD"}
```

Thuận tiện với một số API. Tuy nhiên, client dùng binary floating-point có thể không thực hiện phép tính thập phân chính xác nếu không dùng thư viện decimal. Bản thân schema `type: number` không bảo đảm cơ chế tính toán số học chính xác ở mọi ngôn ngữ.

### Cách B: Số nguyên ở đơn vị nhỏ nhất

```json
{"amountMinor":1999,"currency":"USD"}
```

Ở ví dụ này, hợp đồng quy định `amountMinor` tính bằng **cent**, nên `1999` đại diện `19.99 USD`. Tính toán trên **số nguyên** tránh một nhóm lỗi biểu diễn thập phân, với điều kiện vẫn kiểm tra tràn số và phạm vi số nguyên an toàn ở mỗi client.

Cần ghi rõ **đơn vị nhỏ nhất** theo loại tiền và nghiệp vụ. Không phải mọi đồng tiền đều có hai chữ số phần lẻ: ví dụ **VND** thường giao dịch không có phần lẻ thập phân như USD. Không tự dùng `*100` cho mọi currency.

### Cách C: Decimal dưới dạng JSON string

```json
{"amount":"19.99","currency":"USD"}
```

Bên nhận parse string bằng decimal library như Java `BigDecimal`, hoặc một cơ chế decimal chính xác phù hợp. Hợp đồng cần mô tả cú pháp được chấp nhận (dấu chấm, số chữ số sau dấu chấm, dấu âm, số mũ có cho phép không), giới hạn và quy tắc làm tròn.

| Phương án | Điểm mạnh | Điều cần kiểm soát |
|---|---|---|
| JSON number | Dễ đọc, cú pháp tự nhiên cho số | Binary floating-point, precision, range |
| Integer minor units | Chính xác theo đơn vị nhỏ nhất nếu không tràn | Currency scale, miền số nguyên, đổi đơn vị |
| Decimal string | Giữ nguyên các chữ số thập phân đã quy ước | Parser decimal, validation và scale |
 
Không có một lựa chọn duy nhất cho mọi API. Hãy chọn và **công bố ổn định trong hợp đồng**; đổi từ number thành string là **breaking change** đối với nhiều client.

## 4. Tiền tệ, thuế và quy tắc làm tròn là phần của hợp đồng

Ví dụ một đơn hàng:

```json
{
  "unitPriceMinor": 1999,
  "quantity": 3,
  "currency": "USD",
  "taxRate": "0.075"
}
```

Để hai hệ thống tính cùng kết quả, chỉ có giá và rate là chưa đủ. Cần quy định:

1. `unitPriceMinor` có đơn vị nào? Trong ví dụ là **cent USD**, tức 1999 cent = 19.99 USD.
2. `taxRate` là **0.075 dưới dạng tỷ lệ** (7,5%), không phải “7,5 điểm phần trăm” theo một cách hiểu khác.
3. Tính thuế trên **từng đơn vị**, **từng dòng** hay **toàn đơn hàng**?
4. Làm tròn tại bước nào: trước hay sau khi cộng tổng?
5. Quy tắc làm tròn là `HALF_UP`, `HALF_EVEN`, làm tròn xuống hay một quy tắc pháp lý/ngành cụ thể?
6. Với giá trị âm (hoàn tiền), quy tắc làm tròn đối xứng và quy tắc tính thuế có thay đổi không?

Hai cách tính có thể cho số cent khác nhau nếu làm tròn ở những thời điểm khác. Bên gửi và bên nhận nên thống nhất **nguồn sự thật** đối với tổng tiền: tự tính lại từ line item hay tin trường `totalMinor` của server; nếu cần kiểm tra, phải dùng **cùng thuật toán được mô tả**.

### Vì sao scale cũng quan trọng?

Các chuỗi `"19.9"` và `"19.90"` có cùng giá trị toán học, nhưng có **scale** khác nhau: một chữ số và hai chữ số sau dấu thập phân. Nếu hợp đồng yêu cầu đúng hai chữ số, parser cần validate scale thay vì mặc định mọi giá trị tương đương đều hợp lệ.

Tránh dùng “cứ làm tròn hai chữ số” như quy tắc chung. Với giá hàng hóa, số lượng đo lường, lãi suất, ngoại hối hoặc đơn vị tiền khác nhau, **precision và scale** phải được xác định riêng.

## 5. Java: dùng `BigDecimal` đúng cách

Java có `BigDecimal` cho các phép tính thập phân cần kiểm soát precision và rounding. Ví dụ:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalExample {
    public static void main(String[] args) {
        BigDecimal a = new BigDecimal("0.1");
        BigDecimal b = new BigDecimal("0.2");

        BigDecimal sum = a.add(b);
        System.out.println(sum.toPlainString()); // 0.3

        BigDecimal unitPrice = new BigDecimal("19.99");
        BigDecimal quantity = new BigDecimal("3");
        BigDecimal subtotal = unitPrice.multiply(quantity);
        System.out.println(subtotal.toPlainString()); // 59.97

        BigDecimal taxRate = new BigDecimal("0.075");
        BigDecimal tax = subtotal.multiply(taxRate)
            .setScale(2, RoundingMode.HALF_UP);
        System.out.println(tax.toPlainString()); // 4.50

        BigDecimal total = subtotal.add(tax);
        System.out.println(total.toPlainString()); // 64.47
    }
}
```

Kết quả được tính theo **quy ước minh họa**: tính thuế trên subtotal và làm tròn hai chữ số theo `HALF_UP`. Đừng coi đó là quy tắc thuế của mọi quốc gia hay mọi nghiệp vụ.

### Những lỗi Java thường gặp

```java
// Nên dùng giá trị thập phân từ String khi cần biểu diễn chính xác:
BigDecimal good = new BigDecimal("0.1");

// Tránh tạo trực tiếp từ literal double nếu muốn đúng 0.1 thập phân:
BigDecimal fromDouble = new BigDecimal(0.1);
System.out.println(fromDouble.toPlainString());
// Giá trị biểu diễn thập phân chính xác của double gần 0.1,
// không phải chính xác 0.1.
```

Một số API như `BigDecimal.valueOf(double)` dùng chuỗi biểu diễn của double và có thể phù hợp một số trường hợp, nhưng khi nhận dữ liệu tiền tệ từ hợp đồng **decimal string** thì hãy parse chính chuỗi nguồn, không cho nó đi qua `double` trước.

Với phép chia không có biểu diễn thập phân hữu hạn, phải chỉ rõ rounding:

```java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = new BigDecimal("3");

BigDecimal result = one.divide(
    three, 4, RoundingMode.HALF_EVEN
);
System.out.println(result.toPlainString()); // 0.3333
```

`BigDecimal.equals` xét cả scale (`2.0` khác `2.00` theo `equals`), còn `compareTo` so sánh giá trị số:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));         // false
System.out.println(x.compareTo(y) == 0); // true
```

### JSON và Jackson

Nếu dùng Jackson, chọn DTO mà field decimal được khai báo kiểu `BigDecimal` hoặc kiểu string theo hợp đồng:

```java
import java.math.BigDecimal;

public record PaymentRequest(
    String currency,
    BigDecimal amount
) {}
```

DTO trên phù hợp nếu hợp đồng dùng **JSON number** và mapper được cấu hình/ánh xạ vào `BigDecimal` trực tiếp. Nếu hợp đồng dùng **JSON string** cho decimal, cần xác định chính sách mapping và validation tương ứng. Khi payload đã bị một tầng trung gian parse thành `double` rồi stringify lại, **BigDecimal ở bước cuối không khôi phục được những chữ số đã mất**.

## 6. JavaScript: tránh mất chính xác ở phía client

Một API gửi số nguyên lớn có thể khiến JavaScript `Number` thay đổi giá trị:

```javascript
const value = JSON.parse('{"id":9007199254740993}');
console.log(value.id);
// Có thể hiển thị 9007199254740992 do làm tròn IEEE 754.

console.log(Number.isSafeInteger(value.id)); // false
```

Nếu ID được công bố dưới dạng **string**, client có thể giữ nguyên:

```javascript
const data = JSON.parse('{"id":"9007199254740993"}');
console.log(data.id); // "9007199254740993"

const idAsBigInt = BigInt(data.id);
console.log(idAsBigInt > BigInt(Number.MAX_SAFE_INTEGER)); // true
```

**`BigInt` không được JSON.stringify trực tiếp** nếu không có chuyển đổi tùy chỉnh:

```javascript
const id = 9007199254740993n;

// JSON.stringify({ id }); // TypeError với BigInt chưa chuyển đổi.
const json = JSON.stringify({ id: id.toString() });
console.log(json); // '{"id":"9007199254740993"}'
```

### Ví dụ chuyển decimal string USD thành cent bằng BigInt

Đây là ví dụ **cố định hai chữ số thập phân** theo một hợp đồng mẫu, không áp dụng chung cho mọi currency:

```javascript
function usdToCents(decimal) {
  const match = /^(0|[1-9]\d*)(?:\.(\d{1,2}))?$/.exec(decimal);
  if (!match) {
    throw new Error("Định dạng tiền không hợp lệ");
  }

  const whole = BigInt(match[1]);
  const fraction = (match[2] ?? "").padEnd(2, "0");
  return whole * 100n + BigInt(fraction);
}

console.log(usdToCents("19.99").toString()); // "1999"
console.log(usdToCents("19.9").toString());  // "1990"
console.log(usdToCents("0").toString());     // "0"
```

Hàm này từ chối giá trị âm, dấu phẩy, số mũ và nhiều hơn hai chữ số thập phân **theo chủ đích của hợp đồng ví dụ**. Khi cần hoàn tiền hoặc nhiều loại tiền, phải mở rộng quy tắc cho đúng nghiệp vụ; không âm thầm cắt chữ số vượt quá giới hạn.

## 7. Đơn vị đo và giới hạn miền giá trị

Số không chỉ có vấn đề precision; **đơn vị** cũng dễ gây sai dữ liệu. Ví dụ:

```json
{
  "distanceMeters": 1500,
  "durationMs": 2500,
  "temperatureCelsius": "36.5"
}
```

Nếu server gửi `durationMs: 2500` nhưng client coi là **giây** thay vì **mili giây**, kết quả lệch một nghìn lần. Tương tự, `temperatureCelsius` không thể tự đổi sang Fahrenheit chỉ vì cùng là JSON number/string.

Hợp đồng nên ghi rõ:

| Trường | Đơn vị và quy ước mẫu |
|---|---|
| `amountMinor` | Đơn vị tiền nhỏ nhất theo currency được công bố |
| `weightGrams` | Gram, miền số không âm phù hợp |
| `durationMs` | Mili giây, không phải giây |
| `timestampEpochMs` | Mili giây tính từ Unix epoch |
| `interestRate` | Tỷ lệ 0–1 hay phần trăm 0–100, phải nói rõ |
| `temperatureCelsius` | Độ C; quy tắc đổi đơn vị riêng |

Cần kiểm tra **giới hạn tối thiểu/tối đa, độ chính xác và overflow** ở từng ngôn ngữ. Nếu đổi kiểu số từ Java `long` sang JavaScript `Number`, phải xét phạm vi số nguyên an toàn, không chỉ phạm vi `long`.

## 8. Bốn khái niệm thời gian: ngày, giờ địa phương, offset và múi giờ

Một hợp đồng dữ liệu cần phân biệt ít nhất bốn khái niệm:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| **Ngày theo lịch** | `2026-12-01` | Ngày 1/12/2026, chưa gắn thời điểm tuyệt đối |
| **Giờ đồng hồ** | `09:30:00` | Thời gian trong ngày, chưa có ngày và múi giờ |
| **Thời điểm (instant)** | `2026-11-29T09:00:00Z` | Một thời điểm tuyệt đối trên dòng thời gian |
| **Ngày giờ gắn offset** | `2026-11-29T16:00:00+07:00` | Cùng thời điểm tuyệt đối như 09:00 UTC |
| **Múi giờ vùng** | `Asia/Ho_Chi_Minh`, `America/New_York` | Bộ quy tắc lịch sử/tương lai để xác định offset |

Một ví dụ chuyển đổi:

```text
2026-11-29T09:00:00Z
          = cùng thời điểm với
2026-11-29T16:00:00+07:00
```

Ở đây `Z` chỉ offset UTC `+00:00`, còn `+07:00` chỉ thời gian địa phương **sớm hơn UTC 7 giờ**. Hai chuỗi khác nhau trên mặt chữ nhưng cùng một instant.

### Offset không phải timezone

`+07:00` là một **độ lệch cụ thể** so với UTC. `Asia/Ho_Chi_Minh` là **tên vùng thời gian** trong cơ sở dữ liệu IANA; quy tắc vùng có thể thay đổi theo lịch sử hoặc cập nhật chính sách.

`-05:00` cũng không đồng nghĩa với `America/New_York`: New York có thời kỳ dùng `-05:00` và thời kỳ dùng `-04:00` do daylight saving time (DST). Chỉ lưu offset hiện tại **không đủ** để xác định offset của một cuộc hẹn định kỳ trong các tháng tiếp theo.

### “Giờ địa phương” có thể không xác định duy nhất instant

Chuỗi:

```text
2026-11-29T16:00:00
```

chứa ngày và giờ nhưng **không có offset hay timezone**. Nó không chỉ một instant duy nhất trên toàn cầu. Nếu server ở Việt Nam và client ở Mỹ diễn giải theo timezone máy mình, hai bên có thể hiểu thành các thời điểm khác nhau.

Với timestamp cho log, sự kiện đã xảy ra, thời điểm tạo đơn hoặc hết hạn token, nên trao đổi **instant UTC hoặc timestamp có offset rõ ràng**.

## 9. ISO 8601 và RFC 3339 trong JSON API

JSON không có kiểu date/time nguyên thủy: ngày giờ thường được truyền bằng **JSON string**. API nên quy định cú pháp cụ thể, thường dùng profile ISO 8601 như **RFC 3339** cho timestamp.

Ví dụ:

```json
{
  "createdAt": "2026-11-29T09:00:00Z",
  "updatedAt": "2026-11-29T16:00:00+07:00",
  "bookingDate": "2026-12-01"
}
```

- `createdAt` và `updatedAt` trên đây biểu diễn cùng một instant.
- `bookingDate` là **ngày theo lịch**; không phải timestamp. Chuyển nó thành “nửa đêm UTC” mà không có quy tắc nghiệp vụ có thể làm sai ngày ở một số timezone.
- `T` phân cách ngày và giờ, `Z` nghĩa là UTC, `+07:00` là offset.
- Nếu cần phần thập phân của giây, có thể dùng `2026-11-29T09:00:00.123Z` với **mili giây** (3 chữ số) hoặc độ chính xác khác được hợp đồng quy định.

### Những chuỗi cần tránh khi biểu diễn instant

| Chuỗi | Vấn đề |
|---|---|
| `2026-11-29 16:00:00` | Không offset, không rõ timezone; không theo mẫu RFC 3339 date-time có `T` |
| `29/11/2026 16:00` | Phụ thuộc quy tắc đọc ngày/tháng và locale |
| `2026-11-29T16:00:00` | Local datetime, không có instant duy nhất |
| `2026-11-29T16:00:00+07:00` | Có thể xác định instant; không nói vùng quy tắc IANA |
| `2026-11-29T09:00:00Z` | Instant UTC rõ ràng |

**RFC 3339 có nhiều chi tiết về cú pháp hơn các ví dụ thường gặp**, bao gồm cách biểu diễn offset, phân số giây và trường hợp leap second. Khi cần interoperable, hãy dùng parser thời gian chuẩn và công bố profile chấp nhận, thay vì tự cắt chuỗi theo vị trí hoặc tự kiểm tra bằng một regex sơ sài.

### Tránh lẫn locale với timestamp

Chuỗi `01/02/2026` có thể bị hiểu là **ngày 1 tháng 2** hoặc **ngày 2 tháng 1**. Locale chỉ nên quyết định **cách hiển thị** cho người dùng, còn dữ liệu trao đổi nên có cú pháp ít mơ hồ, ví dụ `2026-02-01` cho calendar date.

## 10. Múi giờ IANA và daylight saving time: khoảng trống và giờ lặp

Khi một nơi áp dụng DST, có những thời điểm theo đồng hồ địa phương **không tồn tại** hoặc **lặp hai lần**.

Ví dụ vùng `America/New_York` trong năm 2026:

- **Ngày 8/3/2026**, đồng hồ chuyển từ khoảng `01:59:59` sang `03:00:00`. Local datetime `2026-03-08T02:30:00` **không tồn tại** trong vùng này.
- **Ngày 1/11/2026**, đồng hồ chuyển ngược từ khoảng `01:59:59` về `01:00:00`. Local datetime `2026-11-01T01:30:00` xảy ra **hai lần**, với offset khác nhau.

Một cuộc hẹn ghi “1:30 sáng ngày 1/11 ở New York” **chưa đủ để xác định duy nhất một instant**. Hợp đồng cần cho biết xử lý giờ bị lặp: chọn occurrence đầu hay sau, yêu cầu offset tường minh, hoặc từ chối giá trị mơ hồ.

Ngược lại, nếu client gửi **instant UTC**, server có thể hiển thị giờ địa phương theo timezone chọn trước. Nhưng với **lịch lặp** như “9:00 sáng mỗi thứ Hai tại New York”, chỉ lưu một offset `-05:00` là sai khi DST thay đổi; phải lưu **giờ địa phương + timezone ID + quy tắc xử lý DST**.

### Chọn kiểu dữ liệu theo nghiệp vụ

| Nhu cầu | Nên mô hình hóa |
|---|---|
| Thời điểm một khoản thanh toán đã xảy ra | Instant/UTC timestamp |
| Ngày sinh, ngày đáo hạn theo lịch | LocalDate/calendar date |
| Giờ mở cửa “09:00” tại một địa điểm | LocalTime + ZoneId (và ngày/quy tắc) |
| Cuộc hẹn một lần ở địa phương | Local datetime + ZoneId + chính sách gap/overlap hoặc instant cụ thể |
| Sự kiện lặp “mỗi thứ Hai lúc 09:00” | Quy tắc lịch + ZoneId; tính instant cho từng lần |
| TTL, timeout | Duration theo đơn vị chính xác, không phải ngày lịch |
| Cộng “một tháng” | Calendar period theo quy tắc lịch, không phải mặc định 30 ngày |

**Một ngày theo lịch không phải luôn 24 giờ** khi quy đổi qua timezone có DST. Cộng `24 giờ` vào một instant và cộng `1 ngày theo lịch` tại vùng thời gian có thể cho kết quả giờ địa phương khác nhau.

## 11. Java: dùng `java.time` thay cho chuỗi ngày giờ mơ hồ

Java cung cấp các kiểu quan trọng trong package `java.time`:

| Java type | Dùng khi |
|---|---|
| `LocalDate` | Chỉ có ngày theo lịch |
| `LocalTime` | Chỉ có giờ trong ngày |
| `LocalDateTime` | Ngày giờ địa phương, **không có timezone/offset** |
| `OffsetDateTime` | Ngày giờ gắn offset cụ thể |
| `ZonedDateTime` | Ngày giờ gắn ZoneId và quy tắc vùng |
| `Instant` | Thời điểm tuyệt đối |
| `Duration` | Khoảng thời gian tính theo giây/nano |
| `Period` | Khoảng theo ngày/tháng/năm lịch |

### Chuyển offset thành Instant

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

public class TimeConversionExample {
    public static void main(String[] args) {
        OffsetDateTime vietnam = OffsetDateTime.parse(
            "2026-11-29T16:00:00+07:00"
        );

        Instant instant = vietnam.toInstant();
        System.out.println(instant); // 2026-11-29T09:00:00Z

        ZonedDateTime inNewYork = instant.atZone(
            ZoneId.of("America/New_York")
        );
        System.out.println(inNewYork.toOffsetDateTime());
        // Thời gian New York theo quy tắc vùng ứng với instant đó.
    }
}
```

`Instant` giúp so sánh hai thời điểm thật, còn `ZonedDateTime` giúp hiển thị hoặc lên lịch theo một vùng. **Không dùng timezone mặc định của server** một cách ngầm định cho timestamp từ API.

### Phát hiện local datetime không tồn tại hoặc bị lặp

```java
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

public class DstExample {
    public static void main(String[] args) {
        ZoneId zone = ZoneId.of("America/New_York");

        LocalDateTime gap = LocalDateTime.parse(
            "2026-03-08T02:30:00"
        );
        List<ZoneOffset> gapOffsets =
            zone.getRules().getValidOffsets(gap);
        System.out.println(gapOffsets.size()); // 0: không tồn tại

        LocalDateTime overlap = LocalDateTime.parse(
            "2026-11-01T01:30:00"
        );
        List<ZoneOffset> overlapOffsets =
            zone.getRules().getValidOffsets(overlap);
        System.out.println(overlapOffsets.size()); // 2: hai offset hợp lệ
    }
}
```

Với timezone rules của New York năm 2026, đầu ra kỳ vọng là 0 và 2. Quy tắc timezone có thể được cập nhật theo phiên bản **tzdb** của runtime; hệ thống cần cập nhật dữ liệu timezone và có chính sách rõ ràng nếu dữ liệu về các quy tắc tương lai thay đổi.

`LocalDateTime.atZone(zone)` có hành vi xử lý gap/overlap mặc định của Java. Trong nghiệp vụ cần độ chính xác lịch hẹn, **không nên âm thầm chấp nhận cách chọn mặc định**; kiểm tra số offset hợp lệ và quyết định theo hợp đồng.

## 12. Chuyển đổi epoch timestamp: giây hay mili giây?

Unix timestamp thường tính số **giây từ 1970-01-01T00:00:00Z** (Unix epoch). Nhiều API lại dùng **mili giây**, vì vậy chỉ có số nguyên không đủ để xác định đơn vị.

```java
import java.time.Instant;

public class EpochExample {
    public static void main(String[] args) {
        Instant instant = Instant.parse("2026-11-29T09:00:00Z");

        long epochSeconds = instant.getEpochSecond();
        long epochMillis = instant.toEpochMilli();

        System.out.println(epochSeconds);
        System.out.println(epochMillis);

        // Hai cách tái tạo cùng một instant:
        Instant a = Instant.ofEpochSecond(epochSeconds);
        Instant b = Instant.ofEpochMilli(epochMillis);
        System.out.println(a.equals(b)); // true cho ví dụ tại giây nguyên
    }
}
```

Hãy đặt tên rõ như `createdAtEpochSeconds` hoặc `createdAtEpochMillis` thay vì `timestamp` mơ hồ. Nếu trao đổi số nguyên mili giây lớn, kiểm tra phạm vi kiểu số và cách JS parse/serialize. Timestamp có độ chính xác nano hoặc micro giây càng cần quy ước cụ thể về **precision**, đơn vị và rounding khi chuyển đổi.

Trong JavaScript:

```javascript
const epochMs = Date.parse("2026-11-29T09:00:00Z");
console.log(new Date(epochMs).toISOString());
// "2026-11-29T09:00:00.000Z"
```

Đối tượng `Date` của JavaScript lưu thời điểm với độ chính xác mili giây. Nếu API gửi nano giây hoặc muốn giữ chính xác mọi chữ số thập phân giây, `Date` có thể **không phù hợp để bảo toàn toàn bộ precision**; hãy giữ string gốc hoặc dùng kiểu/thư viện hỗ trợ thích hợp.

## 13. HTTP-Date trong header khác timestamp JSON body

HTTP có định dạng riêng cho một số header ngày giờ, thường gọi là **HTTP-date** (IMF-fixdate), ví dụ:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sat, 28 Nov 2026 12:00:00 GMT
Content-Type: application/json

{"createdAt":"2026-11-29T09:00:00Z"}
```

Đọc đúng từng thành phần:

- `Date` là metadata về thời gian phát sinh thông điệp HTTP theo quy tắc giao thức.
- `Last-Modified` là metadata của representation, thường dùng cùng conditional request/cache.
- `createdAt` **trong JSON body** là trường nghiệp vụ do API định nghĩa; có thể là thời điểm tạo bản ghi, không bắt buộc bằng `Date` hoặc `Last-Modified`.
- `GMT` trong HTTP-date là ký hiệu dùng theo cú pháp HTTP; nó không phải `ZoneId` IANA cho lịch hẹn.

**Không đặt timestamp RFC 3339 trực tiếp vào HTTP header `Date`** rồi kỳ vọng mọi client hiểu: header HTTP-Date có cú pháp riêng. Ngược lại, không bắt API phải ghi `"Sun, 29 Nov 2026 09:00:00 GMT"` trong JSON nếu hợp đồng đã chọn RFC 3339.

### `If-Modified-Since` và độ chính xác cache

Ví dụ:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
If-Modified-Since: Sat, 28 Nov 2026 12:00:00 GMT
Accept: application/json
```

Server có thể phản hồi `304 Not Modified` khi điều kiện áp dụng và đúng quy tắc HTTP. `304` không có response body; client/cache dùng representation đã lưu nếu hợp lệ. HTTP-date có độ chính xác theo giây, vì vậy với dữ liệu thay đổi nhiều lần trong một giây, **`ETag` thường giúp xác thực phiên bản representation chính xác hơn**, tùy cách server tạo validator.

Không nhầm `Last-Modified` với thời điểm tạo nghiệp vụ, cũng không coi `ETag` mặc định là hash bảo mật hoặc timestamp.

## 14. Content negotiation, locale, timezone và cache

`Accept: application/json` mô tả client muốn response thuộc media type nào, **không tự yêu cầu server đổi số sang định dạng địa phương hay đổi timezone**. `Accept-Language: vi` liên quan đến ưu tiên ngôn ngữ tự nhiên; không phải một cách yêu cầu tất cả instant trong JSON đổi thành giờ Việt Nam.

Ví dụ một API có thể cố ý trả mọi instant ở UTC:

```http
GET /events/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"startsAt":"2026-11-29T09:00:00Z"}
```

Client tự hiển thị `16:00` tại `Asia/Ho_Chi_Minh` nếu phù hợp ngữ cảnh. Dữ liệu được trao đổi vẫn thống nhất UTC, không lệ thuộc locale của máy gọi.

Một API khác có thể thực sự dùng request header (ví dụ một header timezone tùy biến) để tạo response khác nhau. Nếu response **có thể cache** và cùng URL trả biến thể dựa trên header ấy, server cần quản lý cache key/Vary tương ứng; không để client timezone này nhận nhầm phiên bản của client timezone khác. Dữ liệu cá nhân cũng cần chính sách cache riêng.

Khi truyền giá trị số phục vụ máy đọc, dùng cú pháp được hợp đồng quy định (ví dụ dấu chấm thập phân trong JSON), **không gửi `"19,99"` chỉ vì locale `vi`**, trừ khi đó chính là format string mà API đã công bố. Format hiển thị cho người dùng là một lớp tách biệt.

## 15. Validation: chặn lỗi trước và sau deserialization

Với request:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "amount": "19.99",
  "currency": "USD",
  "scheduledAt": "2026-11-29T09:00:00Z"
}
```

Server nên kiểm tra từng lớp:

1. **HTTP:** route, method, authentication, `Content-Type` và kích thước body.
2. **JSON syntax:** body là một JSON document hợp lệ, chưa bị cắt và dùng encoding đúng.
3. **Schema:** `amount` và `currency` có kiểu string; `scheduledAt` có format timestamp đã thỏa thuận; field bắt buộc không thiếu.
4. **Decimal:** `amount` parse được theo cú pháp và scale hợp đồng; không nằm ngoài giới hạn, không dùng giá trị NaN/Infinity.
5. **Currency và đơn vị:** currency được hỗ trợ; cách tính minor units và rounding nhất quán.
6. **Thời gian:** timestamp có offset/instant rõ; nếu tạo lịch địa phương thì zone ID hợp lệ và xử lý gap/overlap theo chính sách.
7. **Nghiệp vụ và quyền:** người gọi có quyền tạo payment; ngày giờ và số tiền thỏa quy tắc.
8. **Response:** trả status, `Content-Type` và payload phản ánh kết quả thật; không để lỗi validation bị che thành dữ liệu thành công.

Một JSON parser thành công vẫn có thể tạo `amount="-1"` hoặc một ngày không cho phép. Deserialization **không thay thế validation**.

### Trường hợp null, thiếu field và giá trị 0

```json
{}
```

```json
{"amount":null}
```

```json
{"amount":"0.00"}
```

Ba request mang ý nghĩa khác nhau: **field vắng mặt**, **null** và **giá trị số không**. Khi dùng PATCH, semantics phụ thuộc media type và hợp đồng, ví dụ JSON Merge Patch có cách hiểu null khác JSON thường. Đừng chuyển mọi trường hợp này về cùng một giá trị Java mặc định rồi xử lý nghiệp vụ.

## 16. Mã lỗi HTTP và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Tổng tiền lệch vài cent | Binary floating-point, làm tròn khác bước | Đối chiếu decimal/minor units, scale, rounding |
| ID lớn thay đổi khi qua JavaScript | Number vượt phạm vi số nguyên an toàn | Chuyển ID sang string hoặc kiểu hỗ trợ đúng |
| Thời điểm lệch 7 giờ | Diễn giải local time như UTC hoặc ngược lại | Xem offset, instant, ZoneId và timezone mặc định |
| Lịch hẹn lệch 1 giờ theo mùa | Lưu offset cố định thay vì timezone vùng | Kiểm tra IANA ZoneId, DST và quy tắc lịch |
| Timestamp sai lệch ~1000 lần | Nhầm epoch seconds với milliseconds | Xác minh đơn vị trường và chuyển đổi |
| `400 Bad Request` | JSON sai cú pháp, timestamp sai định dạng, body thiếu | Xem `Content-Type`, byte body và parse error |
| `422 Unprocessable Content` | Dữ liệu hợp cú pháp nhưng vi phạm ràng buộc nghiệp vụ theo API | Xem schema, giới hạn tiền/timestamp, quyền |
| `415 Unsupported Media Type` | Endpoint không hỗ trợ định dạng request, ví dụ form thay JSON | Xem `Content-Type` request và contract |
| `406 Not Acceptable` | Server chọn từ chối do `Accept` không phù hợp | Xem media type response hỗ trợ |
| JSON parser báo HTML | Proxy/redirect trả login hoặc trang lỗi | Xem status, URL cuối, `Content-Type` thực tế |
| `304 Not Modified` không có JSON body | Conditional request/cache validator | Dùng representation cache theo quy tắc |
| Lỗi parser khi đang tải response | Body bị cắt bởi network/timeout | Kiểm tra framing, stream, Content-Length và log |

`400` và `422` không có ranh giới cố định cho mọi framework: API cần công bố cách phân loại lỗi. Một body lỗi có thể là `application/problem+json`, nhưng server/proxy cũng có thể trả `text/html`. Client phải dựa vào **response thực tế** và status thay vì cứ thấy `Accept: application/json` là gọi JSON parser ngay.

Nếu response `204 No Content` hoặc `304 Not Modified`, không có message body để deserialize. Một con số hoặc timestamp trong cached representation không được tự hiểu là giá trị mới chỉ vì response `304` đã đến.

## 17. Thử request bằng curl và kiểm tra hợp đồng

Ví dụ tạo thanh toán với amount là decimal string và timestamp UTC:

```bash
curl -i 'https://api.example.test/payments' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"amount":"19.99","currency":"USD","scheduledAt":"2026-11-29T09:00:00Z"}'
```

`--data-binary` gửi byte JSON được cung cấp, **không tự kiểm tra** rằng amount string có cú pháp decimal đúng hoặc scheduledAt được cho phép. `Content-Type` mô tả request body; `Accept` nêu response mong muốn.

Khi debug trên hệ thống thật:

1. Xem **status code** và redirect nếu có.
2. Đọc `Content-Type` response, không suy đoán JSON chỉ từ `Accept`.
3. Kiểm tra **JSON raw** và kiểu giá trị: `"19.99"` khác `19.99`; `"9007199254740993"` khác number có cùng chữ số.
4. Kiểm tra offset của timestamp và timezone mà chương trình dùng để hiển thị.
5. Đối chiếu làm tròn, đơn vị và quy tắc chuyển đổi bằng **dữ liệu ví dụ thống nhất** ở cả client và server.
6. Kiểm tra `Date`, `Last-Modified` và `ETag` riêng nếu đang điều tra cache; chúng có mục đích khác trường thời gian nghiệp vụ.
7. Nếu body bị thiếu hoặc sai, kiểm tra quá trình truyền, content coding và lỗi parser trước khi kết luận số/thời gian bị serialize sai.

Host `api.example.test` trong bài chỉ là địa chỉ minh họa, không phải API để gọi thực tế.

## 18. Một hợp đồng API mẫu cho số và thời gian

Ví dụ một response đơn hàng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "9007199254740993",
  "currency": "USD",
  "amountMinor": 1999,
  "createdAt": "2026-11-29T09:00:00Z",
  "deliveryDate": "2026-12-01",
  "storeTimeZone": "Asia/Ho_Chi_Minh"
}
```

Hợp đồng cần ghi:

| Field | Kiểu trên wire | Quy tắc bắt buộc |
|---|---|---|
| `orderId` | JSON string | Định danh; không tự parse thành floating-point |
| `currency` | JSON string | Mã tiền được API hỗ trợ |
| `amountMinor` | JSON integer | Đơn vị nhỏ nhất của currency, giới hạn miền giá trị |
| `createdAt` | RFC 3339 date-time string | Instant UTC, `Z`; độ chính xác giây theo ví dụ |
| `deliveryDate` | ISO calendar-date string | Ngày theo lịch; không tự đổi thành UTC midnight |
| `storeTimeZone` | JSON string | IANA zone ID; dùng khi áp dụng quy tắc giờ địa phương |

Nếu client cần hiển thị giá dạng `$19.99` hoặc giờ Việt Nam `16:00`, nó có thể định dạng theo locale/ZoneId **ở lớp giao diện**, giữ nguyên giá trị wire phục vụ tính toán và đối chiếu.

Không nên suy luận rằng vì `storeTimeZone` là `Asia/Ho_Chi_Minh` nên `createdAt` đã tự chuyển về giờ địa phương. `createdAt` vẫn là UTC instant, còn `storeTimeZone` mô tả ngữ cảnh vùng của cửa hàng theo hợp đồng.

### Quản lý thay đổi hợp đồng

Các thay đổi sau có thể ảnh hưởng client cũ:

- Đổi `amountMinor` sang `amount` nhưng không chỉ đơn vị.
- Đổi `"19.99"` thành JSON number `19.99`.
- Đổi timestamp có `Z` thành local datetime không offset.
- Đổi từ epoch seconds sang epoch milliseconds nhưng giữ nguyên tên field.
- Tăng precision từ mili giây lên nano giây khi client chỉ lưu được mili giây.
- Đổi timezone vùng thành offset hiện tại, làm mất khả năng lên lịch khi DST thay đổi.

Hãy phiên bản hóa hoặc điều phối thay đổi theo quy tắc tương thích của API; không dựa vào “vẫn là JSON nên chắc không sao”.

## 19. Tình huống tự kiểm tra

**Câu 1.** Hai client nhận `{"amount":0.1}`. Một client dùng Java `BigDecimal`, client kia dùng JavaScript `Number`. Chúng có bắt buộc tính mọi phép toán thập phân chính xác giống nhau không?

**Đáp án:** Không. Cùng cú pháp JSON không bảo đảm cùng kiểu số và độ chính xác trong chương trình. Với tiền, cần thống nhất decimal hoặc minor units và rounding.

**Câu 2.** Vì sao ID `9007199254740993` gửi dưới dạng JSON number có rủi ro khi client là JavaScript?

**Đáp án:** Giá trị vượt `Number.MAX_SAFE_INTEGER`, nên có thể bị làm tròn. Một JSON string giữ nguyên chữ số là phương án hợp đồng thích hợp cho ID lớn.

**Câu 3.** `{"amountMinor":1999,"currency":"USD"}` có nghĩa 1999 USD không?

**Đáp án:** Không nếu hợp đồng định nghĩa amountMinor là cent USD. Giá trị là 19.99 USD. Đơn vị phải ghi rõ trong tài liệu API.

**Câu 4.** `2026-11-29T09:00:00Z` và `2026-11-29T16:00:00+07:00` có bằng nhau không?

**Đáp án:** Có, xét theo **instant**. Chúng biểu diễn cùng thời điểm, nhưng chuỗi và giờ địa phương khác nhau.

**Câu 5.** `2026-11-29T16:00:00` có xác định instant toàn cầu không?

**Đáp án:** Chưa. Nó thiếu offset/zone; cần thêm thông tin để ánh xạ local datetime thành một instant.

**Câu 6.** Một lịch hẹn lặp lại lúc 09:00 ở New York có thể chỉ lưu offset `-05:00` không?

**Đáp án:** Không an toàn qua các mùa, vì New York có các kỳ thay đổi offset do DST. Cần ZoneId và quy tắc lịch.

**Câu 7.** Java `new BigDecimal(0.1)` có giống `new BigDecimal("0.1")` không?

**Đáp án:** Không. Cách thứ nhất nhận giá trị binary floating-point đã xấp xỉ; cách thứ hai parse thẳng chuỗi decimal mong muốn.

**Câu 8.** `Date: Sun, 29 Nov 2026 09:00:00 GMT` có bắt buộc bằng JSON `createdAt` không?

**Đáp án:** Không. `Date` là metadata HTTP; `createdAt` là trường nghiệp vụ do API định nghĩa.

**Câu 9.** Vì sao cần phân biệt epoch seconds và epoch milliseconds?

**Đáp án:** Cùng số nguyên có thể được diễn giải thành hai thời điểm khác nhau rất xa; tên field/contract phải ghi rõ đơn vị.

**Câu 10.** API trả `304 Not Modified`. Có thể đọc timestamp mới từ body `304` không?

**Đáp án:** Không. `304` không có response body. Client/cache xử lý validator và representation đã lưu theo quy tắc HTTP caching.

## Ghi nhớ

- **HTTP gửi byte và JSON có cú pháp number/string**; độ chính xác, đơn vị, scale và cách làm tròn là **hợp đồng giữa các hệ thống**.
- Khi cần số tiền chính xác, cân nhắc **integer minor units** hoặc **decimal string/BigDecimal**. Kiểm tra phạm vi `Number.MAX_SAFE_INTEGER` của JavaScript với số nguyên lớn.
- **Instant, local date, local datetime, offset và IANA timezone là những khái niệm khác nhau.** Timestamp sự kiện nên có UTC/offset rõ ràng; lịch địa phương và lịch lặp cần ZoneId cùng quy tắc DST.
- **HTTP-Date** trong `Date`/`Last-Modified` khác **timestamp JSON**. Validator/cache không thay thế dữ liệu thời gian nghiệp vụ.
- Khi gặp sai số hoặc lệch giờ, kiểm tra **representation thực tế, parser, đơn vị, precision, timezone, DST, trạng thái HTTP và truyền tải** theo từng lớp; không chỉ sửa format hiển thị.

### Tài liệu tham khảo

- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 3339 — Date and Time on the Internet: Timestamps](https://www.rfc-editor.org/rfc/rfc3339.html)
- [RFC 9110 — HTTP Semantics: Date, Last-Modified, Content-Type và status](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators và conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [IANA Time Zone Database](https://www.iana.org/time-zones)
- [Java SE — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE — java.time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html)
- [MDN — Number.MAX_SAFE_INTEGER](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/MAX_SAFE_INTEGER)
- [MDN — Date](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date)
