# Kiểu số, độ chính xác và biểu diễn giá trị tiền

## 1. Vì sao kiểu số là một phần quan trọng của hợp đồng HTTP?

Trong giao tiếp HTTP/JSON, các giá trị như số lượng sản phẩm, phần trăm thuế và số tiền có vẻ đều là “số”. Tuy nhiên, chúng mang những ràng buộc rất khác nhau. Số lượng hàng thường là số nguyên không âm; tỷ lệ có thể chứa nhiều chữ số thập phân; số tiền cần đơn vị tiền tệ, độ chính xác và quy tắc làm tròn nhất quán. Nếu consumer và provider hiểu khác nhau về các quy tắc này, cả hai phía vẫn có thể vượt qua unit test riêng nhưng tích hợp thực tế bị sai.

Ví dụ, `checkout-service` cần đọc báo giá do `pricing-service` cung cấp. Provider trả giá `19.99 USD`, consumer nhân với số lượng `3` để tính `59.97 USD`. Nếu một phía biểu diễn tiền dưới dạng số thực nhị phân, một phía coi số tiền là số nguyên cent, hoặc provider tự đổi trường `amount` từ JSON string sang JSON number, consumer có thể làm tròn sai, giải mã thất bại hoặc tính tiền lệch.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, phần **Hợp đồng HTTP** đặt trọng tâm vào cách biểu diễn các giá trị này trong request/response của Java/Spring, cách mô tả kỳ vọng bằng Pact hoặc Spring Cloud Contract, chuẩn bị provider state và phát hiện thay đổi phá vỡ tương thích qua CI/CD. Mục tiêu của bài là thiết kế một hợp đồng mà **kiểu dữ liệu, đơn vị, độ chính xác và ý nghĩa nghiệp vụ** đều rõ ràng.

## 2. JSON number không đồng nghĩa với một kiểu số Java cụ thể

JSON có kiểu `number`, nhưng không khai báo riêng `int`, `long`, `float`, `double` hay `BigDecimal`. Trong dữ liệu JSON, những biểu diễn sau đều là number hợp lệ:

~~~json
{
  "quantity": 3,
  "taxRate": 0.075,
  "unitPrice": 19.99,
  "sampleDecimal": 1.0,
  "scientificNotation": 1e3
}
~~~

Parser ở mỗi ngôn ngữ quyết định ánh xạ các token JSON này sang kiểu dữ liệu nội bộ. Ví dụ, Java có thể dùng `Integer`, `Long`, `Double` hoặc `BigDecimal` theo cấu hình và kiểu DTO; JavaScript thường đọc JSON number bằng kiểu `Number`, sử dụng số thực dấu phẩy động nhị phân. Vì vậy, việc hợp đồng ghi `unitPrice: 19.99` chưa tự chứng minh rằng tất cả consumer sẽ xử lý được giá trị tiền một cách chính xác.

| Khái niệm | Ý nghĩa | Nguy cơ nếu hợp đồng không rõ |
|---|---|---|
| Kiểu JSON | `number`, `string`, `null`, ... | Đổi `19.99` thành `"19.99"` khiến client giải mã sai kiểu |
| Kiểu trong ứng dụng | Java `int`, `long`, `BigDecimal`; JavaScript `Number` | Tràn số, mất chữ số hoặc thay đổi cách làm tròn |
| Giá trị toán học | Mười chín phẩy chín chín | Có thể khác biểu diễn trong bộ nhớ hoặc dữ liệu truyền |
| Độ chính xác (*precision*) | Số chữ số có nghĩa được lưu/biểu diễn | Vượt giới hạn DB hoặc kiểu số |
| Thang thập phân (*scale*) | Số chữ số sau dấu thập phân ở dạng thập phân | `19.9` và `19.90` có cùng giá trị nhưng khác biểu diễn/scale |
| Đơn vị | USD, VND, cent hoặc đơn vị nhỏ nhất khác | `1999` có thể bị hiểu thành 1.999 đơn vị tiền chính thay vì 19,99 |

Không nên thiết kế contract bằng mô tả chung chung “trường này là số”. Cần biết consumer dùng giá trị làm **số đếm**, **tỷ lệ**, **số tiền**, hay **mã định danh**. Một mã đơn hàng chỉ chứa chữ số vẫn có thể nên là string, vì không được phép cộng/trừ và có thể có số 0 đầu.

### Số nguyên và giới hạn biểu diễn

Với số lượng `quantity`, JSON number nguyên như `3` có thể phù hợp. Tuy nhiên, cần định nghĩa rõ miền giá trị: ví dụ `0 ≤ quantity ≤ 1_000_000` và liệu `0` có hợp lệ trong thao tác đang xét không. Đừng chỉ dùng matcher “số nguyên” mà bỏ qua giới hạn, vì nó vẫn có thể chấp nhận giá trị âm hoặc số quá lớn mà consumer không xử lý được.

Một lưu ý khi tích hợp đa ngôn ngữ: Java `long` có thể chứa các số nguyên vượt quá phạm vi biểu diễn chính xác của JavaScript `Number` (phạm vi số nguyên an toàn là từ `-(2^53 - 1)` đến `2^53 - 1`). Nếu một trường ID hoặc số tiền ở đơn vị nhỏ nhất có thể vượt phạm vi này, việc truyền dưới dạng JSON number rồi đọc bằng JavaScript có nguy cơ làm mất chữ số. Khi đó, nên thỏa thuận một biểu diễn khác, thường là string thập phân có kiểm tra định dạng.

## 3. Vì sao `double` và `float` không thích hợp cho tiền?

Các kiểu `float`/`double` thường biểu diễn số theo hệ nhị phân. Nhiều phân số thập phân quen thuộc như `0.1` hoặc `0.2` không có biểu diễn nhị phân hữu hạn. Kết quả tính toán có thể mang sai số biểu diễn:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b); // Thường in 0.30000000000000004
~~~

Sai số như vậy có thể bị che khuất khi hiển thị hai chữ số thập phân, nhưng nếu cộng nhiều khoản, so sánh tuyệt đối, phân bổ tiền hoặc nhân tỷ lệ, kết quả có thể không đáp ứng quy tắc kế toán đã thống nhất.

Với Java, `BigDecimal` cho phép tính toán số thập phân theo hệ cơ số 10 với độ chính xác tùy ý trong giới hạn tài nguyên và các phép tính/quy tắc làm tròn được chọn. Nên tạo từ string hoặc nguồn thập phân chính xác:

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal sum = a.add(b);

System.out.println(sum.toPlainString()); // 0.30

BigDecimal unitPrice = new BigDecimal("19.99");
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(3));
System.out.println(total.toPlainString()); // 59.97
~~~

Tránh `new BigDecimal(0.1)` khi muốn biểu diễn chính xác thập phân `0.1`: constructor nhận `double` giữ lại giá trị nhị phân đã xấp xỉ. Có thể dùng `new BigDecimal("0.1")` hoặc `BigDecimal.valueOf(0.1)` khi đầu vào chỉ có thể lấy từ `double` và cần biểu diễn theo chuỗi thập phân chuẩn của giá trị đó; với dữ liệu tiền, lựa chọn tốt hơn là tránh đi qua `double` ngay từ đầu.

### Precision, scale và phép so sánh

Trong Java:

~~~java
BigDecimal first  = new BigDecimal("19.90");
BigDecimal second = new BigDecimal("19.9");

System.out.println(first.scale());            // 2
System.out.println(second.scale());           // 1
System.out.println(first.compareTo(second));  // 0: cùng giá trị toán học
System.out.println(first.equals(second));     // false: khác scale
~~~

Vì vậy, cần tách biệt hai yêu cầu:

1. **Giá trị toán học bằng nhau:** `19.90` và `19.9` là cùng số tiền nếu đơn vị và quy tắc hiển thị giống nhau.
2. **Biểu diễn hợp đồng cố định:** nếu API cam kết string tiền có đúng hai chữ số thập phân, `"19.90"` hợp lệ còn `"19.9"` là sai định dạng, dù có cùng giá trị.

Trong cơ sở dữ liệu, kiểu như `DECIMAL(19, 4)` mô tả tối đa 19 chữ số tổng cộng và 4 chữ số sau dấu thập phân, theo cú pháp/giới hạn của hệ quản trị cụ thể. Đừng suy rằng cột `DECIMAL(19, 4)` tự quyết định API phải trả bốn chữ số phần lẻ: hợp đồng bên ngoài cần được định nghĩa độc lập với cách lưu dữ liệu nội bộ.

## 4. Ba cách biểu diễn giá trị tiền trong API

Không có một hình thức duy nhất phù hợp mọi hệ thống. Cần chọn một cách biểu diễn, công bố trong API và giữ ổn định giữa consumer với provider.

### Cách A: JSON number thập phân

~~~json
{
  "amount": 19.99,
  "currency": "USD"
}
~~~

Ưu điểm là gọn, có thể ánh xạ tự nhiên vào `BigDecimal` trong Java nếu parser/DTO được cấu hình phù hợp. Rủi ro là consumer dùng `double`/`Number` có thể gặp sai số nhị phân; bên nhận không nhất thiết giữ được cách ghi `19.90` hay `19.9`. JSON number không mang quy tắc scale cố định chỉ vì có dấu chấm trong ví dụ.

### Cách B: Chuỗi số thập phân có đơn vị tiền

~~~json
{
  "amount": "19.99",
  "currency": "USD"
}
~~~

Ưu điểm là biểu diễn các chữ số chính xác ở mức truyền tải, các ngôn ngữ có thể parse bằng thư viện decimal hoặc xử lý theo hợp đồng định dạng. Có thể yêu cầu định dạng canonical như hai chữ số thập phân, không dùng ký tự phân tách hàng nghìn và không dùng dấu phẩy làm dấu thập phân. Đổi lại, consumer phải kiểm tra định dạng rồi chuyển sang kiểu số chính xác; không được dùng cộng chuỗi hoặc ép sang `double` để tính tiền.

### Cách C: Số nguyên ở đơn vị tiền nhỏ nhất

~~~json
{
  "amountMinor": 1999,
  "currency": "USD"
}
~~~

Với quy ước USD dùng hai chữ số sau dấu thập phân, `1999` đơn vị nhỏ nhất là `19.99 USD`. Số nguyên tránh vấn đề phân số nhị phân cho phép cộng/trừ ở cùng đơn vị và trong phạm vi kiểu nguyên an toàn. Tuy nhiên, cần xác định **đơn vị nhỏ nhất và thang chuyển đổi theo từng currency**, tránh tràn số khi giá trị lớn, và cân nhắc giới hạn số nguyên an toàn của các consumer JavaScript.

| Phương án | Độ rõ ở mức truyền tải | Điều consumer phải bảo đảm | Rủi ro quan trọng |
|---|---|---|---|
| JSON number `19.99` | Kiểu number; không bảo đảm giữ biểu diễn chữ số | Dùng parser decimal chính xác, không đi qua floating point | Sai số do ép kiểu và khác biệt parser |
| JSON string `"19.99"` | Bảo toàn chuỗi chữ số và dấu thập phân | Validate định dạng, parse bằng decimal chính xác | Sai định dạng hoặc biến thành số thực |
| Số nguyên nhỏ nhất `1999` | Đơn vị số nguyên rõ nếu contract nói rõ exponent | Ánh xạ currency ↔ minor unit, kiểm tra phạm vi | Nhầm đơn vị, tràn số, sai khác giữa currency |

**Thay đổi giữa ba cách trên là thay đổi hợp đồng.** Provider đổi `amount: "19.99"` thành `amount: 19.99` có thể khiến consumer map vào `String` hoặc áp dụng regex không còn tương thích. Đổi `amount` thành `amountMinor` cũng là đổi tên và đơn vị, dù giá trị tiền thực tế giống nhau.

## 5. Tiền tệ là một phần của giá trị, không phải phần trang trí

`19.99` không đủ diễn tả “tiền” nếu không biết đơn vị. Một money object nên có `currency` hoặc hợp đồng phải quy định đơn vị rõ ở cấp cao hơn và bảo đảm không thể gây nhầm lẫn.

Ví dụ theo quy ước phổ biến của ISO 4217:

| Currency | Số chữ số thập phân thông dụng ở đơn vị tiền chính | Ví dụ string amount | Ví dụ minor units |
|---|---:|---|---:|
| USD | 2 | `"19.99"` | `1999` |
| JPY | 0 | `"1200"` | `1200` |
| VND | 0 | `"125000"` | `125000` |
| KWD | 3 | `"1.250"` | `1250` |

Các số trên minh họa cách chuyển đổi theo số chữ số tiền tệ được sử dụng thông dụng. Một số tổ chức thanh toán hoặc nghiệp vụ có quy tắc kỹ thuật khác số chữ số chuẩn, ví dụ đối với tỷ giá, chiết khấu, số liệu trung gian hoặc các nền tảng thanh toán nhất định. Hợp đồng phải nói rõ **quy tắc của hệ thống đang tích hợp**, không suy diễn rằng mọi nghiệp vụ liên quan đến USD luôn chỉ được có hai chữ số thập phân ở mọi bước tính toán.

Các điều kiện nên thống nhất:

- Mã tiền tệ được gửi bằng mã như `"USD"`, `"VND"`, `"JPY"`, thay vì ký hiệu `$` có thể gây mơ hồ.
- Một giá trị `"19.99"` với `"USD"` khác về ý nghĩa với `"19.99"` cùng chuỗi nhưng `"EUR"`. Không cộng các currency khác nhau nếu chưa quy đổi.
- Nếu API cho phép đa tiền tệ, consumer cần biết scale cho từng mã; không cố định mọi currency thành hai chữ số.
- Nếu hợp đồng chỉ hỗ trợ một currency, hãy nêu điều kiện rõ và kiểm tra hành vi khi nhận currency không được hỗ trợ.
- Nếu có tỷ giá, phải mô tả đơn vị, thời điểm áp dụng, độ chính xác trung gian, vị trí làm tròn và quy tắc xử lý giá trị sau quy đổi.

Nếu amount là string, có thể chọn biểu diễn canonical như `"0.00"` với USD. `"0"`, `"0.0"` và `"0.00"` có cùng giá trị toán học nhưng không giống định dạng. Việc có bắt buộc đúng hai chữ số hay không là **quyết định thiết kế hợp đồng**, không phải luật bắt buộc từ JSON.

## 6. Làm tròn: quy tắc nghiệp vụ phải có trong hợp đồng

Ngay cả khi cả consumer và provider dùng `BigDecimal`, kết quả vẫn có thể khác nhau nếu hai phía chọn **thời điểm làm tròn** hoặc **RoundingMode** khác nhau.

Ví dụ, khi làm tròn `2.345` về hai chữ số thập phân:

~~~java
BigDecimal value = new BigDecimal("2.345");

System.out.println(value.setScale(2, RoundingMode.HALF_UP));   // 2.35
System.out.println(value.setScale(2, RoundingMode.HALF_EVEN)); // 2.34
~~~

`HALF_UP` làm tròn nửa đơn vị theo hướng xa số 0; `HALF_EVEN` làm tròn các trường hợp đúng giữa về chữ số cuối chẵn. Hai phương pháp đều có ngữ cảnh sử dụng. Không thể suy ra phương pháp đúng chỉ từ tên trường `amount`.

Giả sử báo giá có đơn giá `19.99 USD`, số lượng `3` và thuế suất `0.075`. Consumer cần biết:

1. Nhân giá với số lượng trước hay sau khi áp dụng giảm giá?
2. Thuế được tính theo dòng hàng hay theo tổng hóa đơn?
3. Có làm tròn từng dòng trước khi cộng tổng, hay cộng các kết quả chưa làm tròn rồi làm tròn một lần?
4. Dùng `HALF_UP`, `HALF_EVEN` hay quy tắc khác?
5. Với tỷ giá hoặc tỷ lệ phần trăm, phần trung gian được lưu bao nhiêu chữ số?

Một mô hình hóa đơn có thể quy định rõ `unitPrice`, `lineSubtotal`, `taxAmount`, `totalAmount` đều là string decimal + currency. Nếu consumer chỉ hiển thị tổng do provider tính, hợp đồng cần bảo vệ **kiểu, currency và định dạng tổng**, và khi cần, kiểm tra các giá trị nghiệp vụ trong provider test. Nếu consumer tự tính lại tổng, hai phía phải thống nhất thuật toán và làm tròn ở mức có thể tái lập.

Đừng đưa quy tắc làm tròn mới vào bài test chỉ vì một lần quan sát response. Hãy xác nhận quy tắc nghiệp vụ với nhóm sở hữu API rồi mới đưa vào hợp đồng. Một contract test chỉ so khớp kiểu “string hai chữ số” không tự chứng minh tính đúng đắn của thuật toán tính thuế.

## 7. Thiết kế một API báo giá có quy tắc tiền rõ ràng

Trong ví dụ dưới đây, `checkout-service` dùng báo giá từ `pricing-service`. Hai bên thống nhất **amount là string decimal**, `currency` dùng mã `USD` và số lượng là số nguyên.

~~~http
GET /v1/quotes/Q-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "quoteId": "Q-42",
  "currency": "USD",
  "quantity": 3,
  "unitPrice": "19.99",
  "subtotal": "59.97"
}
~~~

Một đặc tả hợp đồng tối thiểu:

| Trường | Kiểu JSON | Quy tắc cần thống nhất | Lý do consumer phụ thuộc |
|---|---|---|---|
| `quoteId` | string | ID báo giá không rỗng theo định dạng API | Dùng đúng báo giá được lấy |
| `currency` | string | `"USD"` cho interaction này | Biết đơn vị khi hiển thị và xử lý |
| `quantity` | number với ngữ nghĩa số nguyên | `3` theo provider state, không âm | Xác định số lượng áp dụng |
| `unitPrice` | string | `"19.99"` hoặc matcher decimal string theo policy | Đọc được đơn giá chính xác |
| `subtotal` | string | `"59.97"` với provider state đã định nghĩa | Consumer hiển thị hoặc kiểm tra tổng |

Với tương tác có trạng thái provider được cố định là “Q-42 có giá 19.99 USD, số lượng 3”, provider verification nên kiểm tra giá trị quan trọng **đúng như đã thỏa thuận** nếu consumer dùng chúng để quyết định nghiệp vụ. Với một endpoint có giá thay đổi hợp lệ, có thể dùng matcher kiểu/định dạng cho các trường linh hoạt, còn phép tính tổng được kiểm tra riêng ở mức provider/component phù hợp.

### Không thể hiện “zero”, “null” và “thiếu trường” giống nhau

Ba response sau có ý nghĩa khác nhau:

~~~json
{"amount": "0.00", "currency": "USD"}
~~~

~~~json
{"amount": null, "currency": "USD"}
~~~

~~~json
{"currency": "USD"}
~~~

`"0.00"` có thể là giá hợp lệ cho sản phẩm miễn phí hoặc tổng sau chiết khấu, tùy nghiệp vụ. `null` có thể biểu thị giá chưa xác định nếu API cho phép; còn không có trường `amount` có thể là dữ liệu sai hợp đồng. Hợp đồng cần làm rõ tính bắt buộc, tính nullable và điều kiện cho phép bằng 0. Không nên âm thầm đổi mọi giá trị thiếu thành zero khi consumer đang xử lý thanh toán.

Tương tự, refund hoặc điều chỉnh công nợ có thể cần amount âm, trong khi một lệnh thanh toán mới có thể yêu cầu amount dương. Đừng dùng một regex hoặc một hàm validation chung cho mọi endpoint tiền nếu ngữ nghĩa nghiệp vụ khác nhau.

## 8. Ràng buộc định dạng decimal string và giới hạn giá trị

Với một endpoint **chỉ hỗ trợ USD, amount không âm, tối đa hai chữ số thập phân và bắt buộc đúng hai chữ số ở phần lẻ**, định dạng canonical có thể là:

~~~text
0.00
19.99
1250.50
~~~

Các biểu diễn không hợp lệ theo **hợp đồng minh họa này**:

~~~text
19,99      # dùng dấu phẩy
1,299.00   # có dấu phân tách hàng nghìn
19.9       # thiếu một chữ số phần lẻ
019.99     # số 0 đầu không đúng canonical
19.999     # thừa một chữ số phần lẻ
USD 19.99  # gộp đơn vị vào amount
~~~

Một regex minh họa cho chuỗi USD không âm có đúng hai chữ số phần lẻ:

~~~regex
^(0|[1-9][0-9]*)\.[0-9]{2}$
~~~

Regex này **chỉ kiểm tra hình thức**, không giới hạn độ lớn tối đa, không chứng minh phép tính đúng và không áp dụng nguyên vẹn cho JPY/KWD hay refund âm. Hợp đồng cần bổ sung miền giá trị (ví dụ giới hạn amount tối đa theo nghiệp vụ), quy tắc currency và ngữ nghĩa tương tác.

Nếu thay vào đó API dùng JSON number `19.99`, việc đòi đúng hai chữ số sau dấu thập phân ở mức văn bản có thể không ổn định sau vòng parse/serialize. Khi **định dạng chữ số là yêu cầu công khai**, biểu diễn string thường giúp kiểm tra trực tiếp hơn.

## 9. Biểu diễn tiền trong Java/Spring bằng `BigDecimal`

Ví dụ DTO khi hợp đồng chọn decimal string:

~~~java
record QuoteResponse(
    String quoteId,
    String currency,
    int quantity,
    String unitPrice,
    String subtotal
) {}
~~~

Trong lớp nghiệp vụ, parse và tính bằng `BigDecimal` thay vì `double`:

~~~java
BigDecimal parseUsdAmount(String raw) {
    if (raw == null || !raw.matches("^(0|[1-9][0-9]*)\\.[0-9]{2}$")) {
        throw new IllegalArgumentException("Invalid USD amount format");
    }

    BigDecimal value = new BigDecimal(raw);
    // Đây là giới hạn minh họa, cần định nghĩa theo nghiệp vụ thật.
    BigDecimal maximum = new BigDecimal("999999999.99");
    if (value.compareTo(maximum) > 0) {
        throw new IllegalArgumentException("Amount exceeds allowed range");
    }
    return value;
}

BigDecimal price = parseUsdAmount("19.99");
BigDecimal subtotal = price.multiply(BigDecimal.valueOf(3));
String serializedSubtotal = subtotal.setScale(2, RoundingMode.UNNECESSARY)
                                    .toPlainString(); // "59.97"
~~~

`RoundingMode.UNNECESSARY` yêu cầu phép đưa về scale đích không cần làm tròn; nếu dữ liệu có thêm các chữ số khác 0 ở phần bị loại bỏ, phép toán sẽ báo lỗi. Đây là lựa chọn phù hợp cho bước **xác minh kết quả đã được làm tròn đúng quy ước trước đó**, không phải phương pháp dùng cho mọi phép tính thuế.

Khi cần chuyển amount sang số nguyên đơn vị nhỏ nhất theo quy tắc USD hai chữ số:

~~~java
BigDecimal amount = new BigDecimal("19.99");
long cents = amount.movePointRight(2).longValueExact(); // 1999
~~~

`longValueExact()` phát hiện trường hợp giá trị không nguyên ở đơn vị đã chuyển hoặc vượt phạm vi `long`. Không dùng `longValue()` nếu việc âm thầm cắt phần lẻ hoặc vượt phạm vi có thể gây mất tiền. Đối với hệ thống hỗ trợ nhiều currency, exponent phải lấy từ quy tắc của currency/processor đã thỏa thuận, thay vì hard-code số 2 cho tất cả.

Nếu endpoint trả JSON number và ứng dụng dùng Jackson, có thể khai báo field DTO là `BigDecimal`. Tuy nhiên cần kiểm tra đường đi thực tế của dữ liệu: nếu response trước đó bị parse thành `double` hoặc chuyển qua một đối tượng kiểu floating point, việc tạo lại `BigDecimal` ở bước sau không khôi phục được các chữ số ban đầu. Đặc biệt nên kiểm tra cấu hình serializer/deserializer, scale và định dạng JSON mà provider công bố.

## 10. Mô tả hợp đồng bằng Pact

Với Pact, consumer mô tả interaction HTTP mình cần, chạy HTTP client thực tế trước Pact mock server, rồi công bố pact để provider xác minh. Ví dụ tương tác có báo giá **cố định theo provider state**:

~~~java
@Pact(consumer = "checkout-service")
RequestResponsePact quoteWithUsdAmount(PactDslWithProvider builder) {
    return builder
        .given("quote Q-42 has USD price 19.99 and quantity 3")
        .uponReceiving("a request for quote Q-42")
        .path("/v1/quotes/Q-42")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("quoteId", "Q-42")
            .stringValue("currency", "USD")
            .integerType("quantity", 3)
            .stringValue("unitPrice", "19.99")
            .stringValue("subtotal", "59.97"))
        .toPact();
}
~~~

Đây là đoạn khai báo interaction minh họa, cần đặt trong lớp test Pact/JUnit và dùng dependency đúng phiên bản dự án. Phần test đi kèm phải gọi **client thực tế của checkout-service** trỏ tới URL mock server, sau đó assert client parse `unitPrice`, `subtotal` và `currency` chính xác. Chỉ khai báo pact mà không gọi mã client không chứng minh consumer xử lý tiền đúng.

Trong DSL minh họa:

- `.integerType("quantity", 3)` kiểm tra kiểu số nguyên; nếu quy tắc nghiệp vụ yêu cầu **chính xác quantity = 3** trong response, cần dùng điều kiện so khớp giá trị cụ thể phù hợp thay vì matcher kiểu.
- `.stringValue("unitPrice", "19.99")` và `.stringValue("subtotal", "59.97")` thể hiện giá trị được mong đợi trong trạng thái đã định nghĩa.
- `.stringValue("currency", "USD")` giúp phát hiện đổi đơn vị tiền trong interaction đang được consumer sử dụng.
- `given(...)` đặt tên provider state cần chuẩn bị khi provider verification chạy, **không** phải dữ liệu gửi qua HTTP.

Nếu hợp đồng chỉ cần bảo vệ định dạng decimal string vì số tiền hợp lệ có thể thay đổi, một matcher có thể được khai báo theo hướng:

~~~java
// Minh họa một trường cho PactDslJsonBody theo phiên bản DSL hỗ trợ stringMatcher:
.stringMatcher("unitPrice",
    "^(0|[1-9][0-9]*)\\.[0-9]{2}$",
    "19.99")
~~~

Matcher regex kiểm tra **chuỗi có đúng định dạng**, không kiểm tra `unitPrice * quantity == subtotal`. Nếu tính đúng đắn của phép nhân là nghĩa vụ của provider, phải bổ sung component/provider test cho invariant đó hoặc các tương tác có kỳ vọng giá trị cụ thể. Không được làm lỏng matcher đến mức provider trả sai tiền mà verification vẫn xanh.

Pact Broker lưu các hợp đồng gắn với version/branch và kết quả verification, hỗ trợ kiểm tra tương thích khi triển khai. Broker không tự suy ra currency exponent, quy tắc làm tròn hoặc công thức thuế nếu chúng không được đưa thành quy ước và các bài kiểm tra tương ứng.

## 11. Tình huống tương ứng với Spring Cloud Contract

Với Spring Cloud Contract, hợp đồng YAML/DSL có thể được lưu cùng provider và dùng để sinh test provider và stub cho consumer. Ví dụ hợp đồng minh họa cho cùng báo giá:

~~~yaml
name: quote-q42-usd
request:
  method: GET
  url: /v1/quotes/Q-42
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    quoteId: Q-42
    currency: USD
    quantity: 3
    unitPrice: "19.99"
    subtotal: "59.97"
~~~

Trong ví dụ này:

- `quantity: 3` được khai báo là giá trị số trong YAML.
- `unitPrice: "19.99"` và `subtotal: "59.97"` được giữ ở dạng chuỗi.
- `currency: USD` xác định tiền tệ của các trường amount.

Khi đưa vào dự án thật, cần dùng cấu trúc thư mục hợp đồng, plugin, test base class và quy tắc matcher phù hợp với phiên bản Spring Cloud Contract đang sử dụng. Nên xác minh stub sinh ra giữ đúng kiểu JSON mà consumer đã thỏa thuận; **đừng cho phép một bước serialize trung gian biến string decimal thành JSON number**.

Spring Cloud Contract có thể sinh các bài kiểm thử request/response và stub, nhưng việc tính toán giá tiền, phân bổ thuế, làm tròn và kiểm tra tổng hóa đơn vẫn cần được kiểm tra ở cấp độ nghiệp vụ phù hợp. Consumer cũng cần bài test thật sự gọi stub bằng HTTP client của mình, thay vì chỉ xác nhận artifact stub được tạo.

## 12. Thiết kế các tình huống biên và lỗi dữ liệu tiền

Kiểm thử hợp đồng nên bao gồm các nhánh **có ý nghĩa đối với consumer**, không cần liệt kê toàn bộ mọi số ngẫu nhiên.

| Tình huống | Dữ liệu minh họa | Kỳ vọng consumer/provider cần thống nhất |
|---|---|---|
| Số tiền hợp lệ | `"19.99"` và `"USD"` | Consumer parse decimal chính xác, provider trả đúng kiểu |
| Giá trị bằng 0 | `"0.00"` | Hợp lệ hay lỗi tùy nghiệp vụ; phân biệt với null/missing |
| Sai số chữ số phần lẻ | `"19.999"` | Provider từ chối hoặc xử lý theo quy tắc được công bố; không âm thầm cắt chữ số |
| Sai dấu thập phân | `"19,99"` | Không tự diễn giải theo locale nếu hợp đồng dùng dấu chấm |
| Sai kiểu JSON | `19.99` thay cho `"19.99"` | Contract verification phát hiện nếu consumer yêu cầu string |
| Thiếu currency | `{"amount":"19.99"}` | Response/request thiếu field bắt buộc, lỗi theo quy ước |
| Currency không hỗ trợ | `"XXX"` khi endpoint chỉ chấp nhận USD | Lỗi có mã/response xác định nếu consumer xử lý |
| Giá trị âm | `"-1.00"` | Chấp nhận hay từ chối theo ý nghĩa: charge mới, refund, điều chỉnh |
| Quá giới hạn | Số có quá nhiều chữ số | Validation, tránh overflow ở DB/client |
| Số lượng không nguyên | `quantity: 1.5` | Từ chối nếu quantity phải là số nguyên |
| Số tiền minor units vượt ngưỡng | Số nguyên lớn hơn giới hạn consumer an toàn | Biểu diễn/giới hạn khác hoặc lỗi rõ ràng |

Ví dụ một endpoint `POST /v1/payments` chỉ nhận USD amount là string có đúng hai chữ số phần lẻ, lớn hơn zero. Request sai:

~~~http
POST /v1/payments HTTP/1.1
Content-Type: application/json

{
  "amount": "19.999",
  "currency": "USD"
}
~~~

Giả sử hai bên thống nhất phản hồi:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "INVALID_AMOUNT_PRECISION"
}
~~~

Mã `422` và `INVALID_AMOUNT_PRECISION` là **giao ước minh họa**, không phải mặc định áp dụng cho mọi API. Consumer có thể dùng mã lỗi này để yêu cầu người gọi sửa amount, còn một response lỗi `500` không được tự đồng nhất với đầu vào sai. Provider verification cần chạy với request lỗi cụ thể và xác nhận kết quả đã thống nhất.

### Provider state cho kiểm thử tiền

| Tương tác | Trạng thái cần dựng | Bằng chứng kỳ vọng |
|---|---|---|
| Báo giá thành công | Quote `Q-42` có đơn giá `19.99 USD`, số lượng 3 | `unitPrice="19.99"`, `subtotal="59.97"` |
| Đơn hàng có giảm giá toàn phần | Quote với tổng hợp lệ bằng 0 theo chính sách | Phân biệt `"0.00"` với null |
| Request amount có ba chữ số phần lẻ | Cho phép validation chạy trước khi ghi thanh toán | Trả mã lỗi độ chính xác đã thống nhất |
| Currency không hỗ trợ | Cấu hình danh sách currency thử nghiệm | Trả lỗi đúng quy tắc; không âm thầm đổi sang USD |
| Số tiền vượt giới hạn | Giá trị input được kiểm soát, không tạo transaction thật | Trả lỗi validation, không tràn số hoặc lưu sai |

Không nên dựa vào bảng giá của môi trường dùng chung vốn có thể thay đổi trong khi test chạy. Dùng fixture, repository setup hoặc Testcontainers cho ứng dụng Spring để trạng thái giá và currency tái lập được. Với Pact, `@State` handler chuẩn bị trạng thái tương ứng; với Spring Cloud Contract, base test/fixture hỗ trợ các test sinh ra.

## 13. Những thay đổi nào được xem là phá vỡ hợp đồng?

Giả sử phiên bản consumer đang chạy đọc:

~~~json
{"amount": "19.99", "currency": "USD"}
~~~

Các thay đổi dưới đây có tác động khác nhau:

| Provider thay đổi | Rủi ro tương thích | Cách kiểm tra |
|---|---|---|
| `"19.99"` → `19.99` | Đổi JSON string thành number; DTO consumer có thể không đọc được | Contract test kiểm tra kiểu |
| `"19.90"` → `"19.9"` | Cùng giá trị nhưng phá quy tắc chuỗi có hai chữ số nếu được cam kết | Matcher định dạng hoặc kỳ vọng chính xác |
| `"USD"` → `"EUR"` | Đổi đơn vị tiền; có thể làm sai giá trị nghiệp vụ | Điều kiện currency trong contract và test nghiệp vụ |
| `amount` → `amountMinor` | Đổi tên field và đơn vị | Contract test phát hiện field cũ thiếu |
| `"0.00"` → `null` | Thay giá trị hợp lệ thành không có giá trị | Kiểm tra nullable và nhánh tiêu dùng |
| `1999` cent → `1999` USD | Giữ kiểu số nhưng đổi ý nghĩa đơn vị cực kỳ nguy hiểm | Hợp đồng phải nêu đơn vị và invariant liên quan |
| `59.97` → `59.96` do cách làm tròn khác | Sai giá trị tiền dù kiểu JSON không đổi | Provider/component test tính toán và các interaction có giá trị cố định |

**Điểm cần phân biệt:** contract test xác minh các quy tắc đã được khai báo; nó không tự phát hiện một thay đổi ngữ nghĩa nếu hợp đồng chỉ nói “đây là number bất kỳ”. Nếu cần bảo vệ giá trị chính xác, giới hạn miền, currency hoặc cách tính tổng, phải đưa chúng thành điều kiện có thể kiểm tra ở lớp phù hợp. Dùng matcher quá rộng có thể tạo kết quả xanh giả.

Không nên cập nhật pact hoặc stub một cách máy móc cho khớp provider mới khi chưa đánh giá các consumer đang triển khai. Với thay đổi biểu diễn tiền, có thể cần version API mới, hỗ trợ đồng thời trường cũ/trường mới trong giai đoạn chuyển đổi, hoặc phối hợp thứ tự phát hành; sau đó xác minh tương thích theo phiên bản.

## 14. Đưa kiểm thử số tiền vào CI/CD và theo dõi phiên bản

Một quy trình Pact thường gồm:

1. **Consumer CI:** chạy unit test logic tiền, contract test với mock server để kiểm tra body là string decimal, currency đúng và mã lỗi có ý nghĩa. Publish pact kèm version/branch của bản dựng.
2. **Provider CI:** lấy các pact liên quan từ Pact Broker, dựng provider state với báo giá/tiền tệ xác định, chạy verification trên ứng dụng Spring thật và công bố kết quả.
3. **Trước triển khai:** đánh giá khả năng tương thích giữa phiên bản provider mới và các consumer có liên quan bằng dữ liệu verification và deployment trong Broker; nếu dùng `can-i-deploy`, cần cấu hình và ghi nhận version đầy đủ.
4. **Sau triển khai:** ghi nhận phiên bản triển khai để các quyết định tiếp theo dựa trên trạng thái thực tế.

Với Spring Cloud Contract, build provider sinh test và stub từ cùng contract DSL; consumer CI dùng đúng stub artifact/version để chạy client và logic tiền. Trong cả hai cách tiếp cận, test của provider về **tính đúng đắn phép tính** nên bổ sung cho test về **cấu trúc/kiểu hợp đồng**.

Sơ đồ luồng kiểm thử có thể diễn đạt như sau:

~~~mermaid
flowchart TD
    A[Consumer định nghĩa amount/currency] --> B[Consumer test với mock/stub]
    B --> C[Chia sẻ hợp đồng gắn version]
    C --> D[Provider tạo state giá và currency]
    D --> E[Provider verification]
    E --> F{Kiểu, định dạng, giá trị theo contract đúng?}
    F -->|Không| G[Chặn thay đổi và báo interaction lỗi]
    F -->|Có| H[Chạy test nghiệp vụ tính tiền/làm tròn]
    H --> I{Quy tắc nghiệp vụ đúng?}
    I -->|Không| G
    I -->|Có| J[Đánh giá khả năng triển khai]
~~~

Một provider verification xanh không bảo đảm mọi tổng tiền của mọi đơn hàng đều chính xác; một unit test tính tiền xanh cũng không bảo đảm API giữ nguyên kiểu JSON mà consumer đang dùng. Hai tín hiệu này cần được kết hợp trong chiến lược kiểm thử.

## 15. Những lỗi thiết kế thường gặp

**Dùng `double` cho giá tiền vì JSON field là number.** Điều này trộn kiểu truyền tải với kiểu tính toán và có thể tạo sai số không mong muốn. Dùng biểu diễn decimal chính xác hoặc minor units với giới hạn rõ.

**Chỉ khớp “number” mà bỏ qua đơn vị.** `1999` có thể là 1999 USD hoặc 1999 cent. Hợp đồng cần tên field và currency/đơn vị tường minh.

**Cho phép mọi số thập phân nhưng consumer chỉ đọc hai chữ số.** Nếu độ chính xác là yêu cầu, kiểm tra scale/định dạng và chính sách làm tròn.

**Cố định hai chữ số cho mọi currency.** USD, JPY và KWD có quy ước chữ số đơn vị nhỏ nhất khác nhau; nghiệp vụ trung gian còn có thể cần scale khác.

**Coi `0.00`, `null` và thiếu field là tương đương.** Có thể dẫn đến thanh toán zero ngoài ý muốn hoặc bỏ qua lỗi dữ liệu.

**Đặt phép làm tròn trong nhiều service mà không chia sẻ quy tắc.** Các kết quả lệch nhau có thể xảy ra dù hai phía đều dùng `BigDecimal`.

**Dùng matcher regex cho giá tiền rồi cho rằng đã xác minh đúng số tiền.** Regex chỉ đảm bảo hình thức; phép tính, currency và giới hạn nghiệp vụ cần test phù hợp.

**Thay đổi string thành number hoặc major units thành minor units mà không version hóa.** Điều này phá vỡ hợp đồng hoặc gây sai ngữ nghĩa cho phiên bản consumer cũ.

## 16. Bài tập áp dụng

Một hệ thống Java/Spring có `cart-service` gọi `pricing-service` để tính tổng giỏ hàng. API hiện trả:

~~~json
{
  "currency": "USD",
  "quantity": 2,
  "unitPrice": "12.35",
  "subtotal": "24.70"
}
~~~

Nhóm provider đề xuất đổi `unitPrice` và `subtotal` thành JSON number để “dễ tính toán hơn”; một nhóm khác đề xuất chuyển sang `unitPriceMinor=1235` và `subtotalMinor=2470`. Hãy:

1. Chỉ ra kiểu JSON, đơn vị, scale và điều kiện nghiệp vụ cho từng trường ở giao diện hiện tại.
2. Giải thích vì sao hai đề xuất đều cần xem là thay đổi hợp đồng, dù giữ nguyên giá trị tiền toán học.
3. Viết một interaction thành công với provider state cố định và một interaction lỗi cho amount có ba chữ số sau dấu thập phân nếu API thanh toán cấm điều đó.
4. Chọn matcher nào cần chính xác, matcher nào có thể linh hoạt, và bài kiểm thử nào sẽ kiểm tra `unitPrice × quantity = subtotal`.
5. Nêu cách kiểm tra một client Java dùng `BigDecimal` và một client JavaScript không làm mất chữ số ở ranh giới.
6. Đề xuất kế hoạch chuyển đổi có thể kiểm chứng với Pact Broker hoặc stub có version, để consumer cũ không bị phá vỡ đột ngột.

Không có một lựa chọn biểu diễn tiền “đúng cho mọi dự án”; câu trả lời tốt phải có **quy tắc đơn vị, kiểu dữ liệu, miền giá trị, cách làm tròn và bằng chứng tương thích** nhất quán.

## 17. Ghi nhớ

- JSON `number` là kiểu truyền tải; nó không mặc định có ngữ nghĩa `BigDecimal`, `long` hay một amount đã được làm tròn.
- Với tiền, tránh tính toán qua `float`/`double` khi yêu cầu độ chính xác thập phân; dùng `BigDecimal` hoặc minor units đã định nghĩa rõ.
- Ba biểu diễn phổ biến là JSON number, decimal string và số nguyên đơn vị nhỏ nhất. Chúng **không tương thích thay thế trực tiếp** nếu consumer đã phụ thuộc một biểu diễn.
- Giá trị tiền cần currency, giới hạn miền, scale và quy tắc rounding; không suy từ cách lưu DB hoặc cách hiển thị UI.
- `19.9` và `19.90` bằng nhau về toán học nhưng có thể khác hợp đồng định dạng; `0.00` không đồng nghĩa null/missing.
- Pact và Spring Cloud Contract giúp bảo vệ kiểu và response tại ranh giới; các phép tính, thuế và quy tắc làm tròn cần thêm kiểm thử nghiệp vụ.
- Dữ liệu provider state phải tái lập được; hợp đồng và kết quả verification phải được gắn đúng version để phát hiện thay đổi phá vỡ tích hợp trong CI/CD.

Thiết kế hợp đồng HTTP cho giá trị tiền không chỉ là quyết định dùng số hay chuỗi. Đó là việc thống nhất **giá trị được hiểu ra sao** giữa consumer và provider, từ đơn vị tiền, phạm vi số hợp lệ, độ chính xác, phép làm tròn đến cách biểu diễn và phát hành phiên bản. Khi các điều kiện đó có thể được kiểm tra tự động, hệ thống mới có cơ sở tin cậy rằng thay đổi API không âm thầm làm sai số tiền của người dùng.
