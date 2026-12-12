# Precision, scale và overflow số

Giá trị số thường được dùng để quyết định tiền phải trả, số lượng được cấp, hạn mức được phép, kích thước bộ nhớ hoặc trạng thái của một giao dịch. Một input có thể là số hợp lệ về cú pháp nhưng vẫn làm sai phép tính nếu ứng dụng chọn kiểu dữ liệu không phù hợp, giới hạn precision hoặc scale không rõ ràng, làm tròn không nhất quán hay không kiểm soát overflow. Những lỗi này có thể dẫn đến mất tiền, vượt quota, cấp phát tài nguyên sai, bỏ qua kiểm tra giới hạn hoặc làm sai lệch dữ liệu giữa API và database.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học này giải thích cách biểu diễn và kiểm tra số an toàn từ lúc nhận input đến lúc tính toán, lưu trữ và trả dữ liệu. Trọng tâm là hiểu precision (độ chính xác/số chữ số có nghĩa), scale (số chữ số phần thập phân), overflow/underflow, cách chọn kiểu số và chính sách làm tròn. Mỗi lớp của ứng dụng phải thống nhất đơn vị, miền giá trị và quy tắc tính toán để dữ liệu số không bị diễn giải khác nhau ở các tầng.

## 1. Precision, scale và range là gì?

Ba khái niệm này thường bị nhầm lẫn:

- **Precision** là số chữ số có nghĩa mà kiểu dữ liệu hoặc phép biểu diễn có thể giữ. Với kiểu decimal trong database, precision thường là tổng số chữ số được khai báo.
- **Scale** là số chữ số ở bên phải dấu thập phân. Với DECIMAL(12, 2), precision là 12 và scale là 2.
- **Range** là khoảng giá trị nhỏ nhất và lớn nhất mà kiểu hoặc cột có thể biểu diễn.

Với DECIMAL(p, s), p là tổng số chữ số và s là số chữ số thập phân. Số chữ số nguyên tối đa là p - s. Ví dụ DECIMAL(12, 2) có tối đa 10 chữ số nguyên và 2 chữ số thập phân; giá trị dương lớn nhất là 9,999,999,999.99. Giá trị có nhiều chữ số nguyên hơn sẽ vượt precision; giá trị có nhiều chữ số thập phân hơn phải được xử lý theo quy tắc làm tròn hoặc từ chối của hệ thống.

| Khái niệm | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Precision | DECIMAL(12, 2) có 12 chữ số tổng cộng. | Có thể giữ được bao nhiêu chữ số? |
| Scale | DECIMAL(12, 2) có 2 chữ số sau dấu thập phân. | Cần giữ độ chi tiết phần lẻ đến đâu? |
| Integer range | Số nguyên 32-bit có miền biểu diễn hữu hạn. | Giá trị nhỏ nhất/lớn nhất là bao nhiêu? |
| Overflow | Phép cộng hoặc nhân vượt miền biểu diễn. | Hệ thống từ chối, báo lỗi, wrap hay cho kết quả sai? |
| Underflow | Giá trị quá nhỏ so với độ phân giải của kiểu. | Giá trị bị làm tròn về 0 hoặc mất độ chính xác không? |
| Rounding | 12.345 được lưu ở scale 2. | Quy tắc làm tròn nào được áp dụng và ở bước nào? |

Precision và scale không chỉ là lựa chọn lưu trữ. Chúng là một phần của hợp đồng nghiệp vụ. Ví dụ, số tiền, tỷ giá, phần trăm, số lượng vật tư và tọa độ có nhu cầu precision/scale khác nhau. Không thể chọn một kiểu decimal chung cho mọi đại lượng mà không xác định đơn vị và sai số chấp nhận được.

## 2. Các họ kiểu số và đặc tính an toàn

### 2.1. Số nguyên có độ rộng cố định

Kiểu số nguyên như signed 32-bit, signed 64-bit hoặc unsigned 64-bit có miền biểu diễn xác định. Ví dụ:

| Kiểu | Giá trị nhỏ nhất | Giá trị lớn nhất |
|---|---:|---:|
| Signed 8-bit | -128 | 127 |
| Signed 16-bit | -32,768 | 32,767 |
| Signed 32-bit | -2,147,483,648 | 2,147,483,647 |
| Signed 64-bit | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |
| Unsigned 32-bit | 0 | 4,294,967,295 |

Kiểu số nguyên phù hợp cho số đếm, ID dạng số, số lượng nguyên hoặc tiền được biểu diễn bằng đơn vị nhỏ nhất. Tuy nhiên, phải chọn độ rộng đủ cho toàn bộ vòng đời dữ liệu. Một cột database có thể chứa số 64-bit trong khi client JavaScript chỉ biểu diễn chính xác số nguyên đến 2^53 - 1. Việc serialize số lớn thành JSON number rồi parse bằng JavaScript có thể làm thay đổi giá trị dù database lưu chính xác.

Hành vi khi overflow phụ thuộc ngôn ngữ, kiểu và chế độ biên dịch. Một số môi trường wrap theo biểu diễn nhị phân; một số chế độ ném exception; một số ngôn ngữ có hành vi không xác định đối với signed overflow. Không dựa vào hành vi mặc định. Hãy kiểm tra trước phép toán hoặc dùng phép toán có kiểm tra overflow và từ chối khi vượt giới hạn.

### 2.2. Số dấu phẩy động nhị phân

Float và double thường dùng chuẩn IEEE 754. Chúng biểu diễn số bằng dấu, số mũ và phần định trị trong cơ số 2. Nhiều phân số thập phân phổ biến không có biểu diễn nhị phân hữu hạn, vì vậy kết quả chỉ là xấp xỉ. Ví dụ, phép cộng 0.1 + 0.2 có thể cho kết quả gần 0.30000000000000004 thay vì chính xác 0.3.

Kiểu dấu phẩy động hữu ích cho mô phỏng, đồ họa, đo lường và thuật toán khoa học chấp nhận sai số. Nó thường không phù hợp để lưu và tính tiền, số dư hoặc giá trị cần so sánh chính xác theo đơn vị tiền tệ. So sánh bằng dấu bằng tuyệt đối có thể thất bại do sai số tích lũy; so sánh theo epsilon chỉ phù hợp khi miền sai số được định nghĩa rõ, không phải giải pháp chung cho nghiệp vụ tiền tệ.

Float cũng có các giá trị đặc biệt như NaN, +Infinity, -Infinity và có thể có signed zero. Những giá trị này có thể phá vỡ giả định của validation và so sánh: NaN không bằng chính nó, còn Infinity có thể vượt qua một số phép kiểm tra kiểu nếu ứng dụng chỉ xác nhận “đây là number”. Cần kiểm tra tính hữu hạn trước khi dùng giá trị dấu phẩy động.

### 2.3. Decimal chính xác

Decimal lưu hoặc tính số theo cơ số 10, thường phù hợp hơn với tiền tệ, tỷ lệ và đại lượng có quy tắc thập phân. Database thường cung cấp NUMERIC hoặc DECIMAL với precision và scale cố định. Một số ngôn ngữ cung cấp kiểu decimal hoặc thư viện số thập phân độ chính xác tùy ý.

Decimal không tự động giải quyết mọi vấn đề. Ứng dụng vẫn phải chọn precision, scale, giới hạn, cách làm tròn và hành vi khi kết quả vượt miền. Một phép tính decimal có thể chính xác ở các bước trung gian nhưng bị làm tròn khi lưu vào cột scale thấp hơn. Nếu mỗi tầng tự chọn scale khác nhau, tổng cuối cùng vẫn có thể lệch.

### 2.4. Số nguyên lớn và BigInt

BigInt hoặc kiểu integer độ rộng tùy ý có thể biểu diễn số nguyên lớn mà không mất độ chính xác trong miền tài nguyên cho phép. Đây là lựa chọn hữu ích khi cần tính tiền bằng đơn vị nhỏ nhất hoặc xử lý counter lớn. Tuy nhiên:

- BigInt chỉ biểu diễn số nguyên; không thay thế decimal cho phân số cần scale.
- Không phải mọi API hoặc thư viện đều hỗ trợ BigInt trực tiếp.
- JavaScript JSON.stringify không serialize BigInt mặc định; cần chuyển sang chuỗi hoặc định dạng API đã quy định.
- Không trộn BigInt với Number trong phép toán; cần chuyển đổi có chủ đích và kiểm tra miền.
- Số nguyên lớn vẫn có thể gây cạn CPU/bộ nhớ nếu cho phép input có hàng triệu chữ số.

## 3. Chọn biểu diễn theo ý nghĩa nghiệp vụ

Không chọn kiểu số chỉ vì nó tiện trong ngôn ngữ lập trình. Bắt đầu từ đơn vị và quy tắc nghiệp vụ:

| Dữ liệu | Cách biểu diễn thường phù hợp | Điều cần xác định |
|---|---|---|
| Tiền trong một loại tiền tệ | Số nguyên theo đơn vị nhỏ nhất hoặc DECIMAL/NUMERIC | Số chữ số thập phân của tiền tệ, giới hạn giao dịch, quy tắc làm tròn. |
| Tỷ giá | DECIMAL/NUMERIC với scale đủ lớn | Độ chính xác nguồn, thời điểm áp dụng và cách làm tròn khi quy đổi. |
| Phần trăm / tỷ lệ | Decimal hoặc số nguyên theo basis point | Tỷ lệ được lưu dưới dạng 0.125, 12.5 hay 1250 basis point. |
| Số lượng vật tư | Integer nếu chỉ đếm đơn vị rời rạc; decimal nếu có phần lẻ | Đơn vị đo, độ chia nhỏ nhất và giới hạn tồn kho. |
| Thời lượng | Integer theo millisecond/microsecond hoặc decimal có quy ước | Đơn vị, độ phân giải và giới hạn thời gian. |
| Đo lường vật lý | Float/double hoặc decimal tùy yêu cầu sai số | Sai số cho phép, độ phân giải và cách so sánh. |
| ID / counter | Integer đủ rộng hoặc identifier không mang nghĩa số học | Không được tràn; không mất chính xác qua JSON và client. |

Với tiền tệ, không giả định mọi loại tiền đều có hai chữ số thập phân. Có loại không dùng phần lẻ ở đơn vị thanh toán thông thường và có loại dùng ba chữ số. Hãy lấy quy tắc từ cấu hình tiền tệ có thẩm quyền và xác định rõ đơn vị lưu trữ. Nếu dùng minor units, tên trường nên thể hiện đơn vị, chẳng hạn amountMinorUnits, thay vì chỉ ghi amount.

Nếu lưu tiền bằng số nguyên minor units, cần tính toán trong một kiểu đủ rộng. Ví dụ, giá một đơn vị nhân với số lượng có thể vượt giới hạn dù từng giá trị riêng lẻ đều hợp lệ. Nếu dùng DECIMAL, chọn precision đủ chứa giá trị tối đa và kết quả trung gian, không chỉ tổng của một dòng thông thường.

## 4. Kiểm soát overflow và underflow

Overflow xảy ra khi kết quả phép toán lớn hơn giá trị lớn nhất hoặc nhỏ hơn giá trị nhỏ nhất mà kiểu có thể biểu diễn. Underflow thường được dùng để chỉ giá trị quá nhỏ so với độ phân giải của kiểu, khiến nó bị làm tròn về 0 hoặc một giá trị gần 0. Với decimal scale cố định, giá trị có quá nhiều chữ số thập phân thường bị làm tròn, cắt bỏ hoặc bị từ chối tùy hệ thống.

### 4.1. Các phép toán có rủi ro

- **Cộng:** tổng của nhiều giá trị có thể vượt range dù từng giá trị hợp lệ.
- **Trừ:** kết quả có thể âm khi nghiệp vụ không cho phép, hoặc vượt giới hạn signed type.
- **Nhân:** giá nhân số lượng, tỷ lệ phần trăm nhân cơ sở tính hoặc kích thước nhân số phần tử có thể tăng rất nhanh.
- **Chia:** chia cho 0, mất phần dư, làm tròn và kết quả vô hạn/NaN ở kiểu dấu phẩy động.
- **Ép kiểu:** chuyển từ 64-bit sang 32-bit, decimal sang integer hoặc string sang number có thể làm mất chữ số, wrap hoặc ném lỗi.
- **Tích lũy:** tổng chạy qua nhiều bản ghi có thể vượt giới hạn dù mỗi hàng đều nằm trong range.

Ví dụ, nếu một API nhận quantity là số nguyên dương nhưng không đặt giới hạn trên, kẻ tấn công có thể gửi số rất lớn. Phép tính price × quantity có thể overflow, làm tổng thành số âm hoặc giá trị sai tùy kiểu và ngôn ngữ. Nếu hệ thống chỉ kiểm tra total <= limit mà không kiểm tra overflow, một kết quả đã wrap có thể vượt qua điều kiện.

### 4.2. Kiểm tra trước phép toán

Đối với số nguyên có giới hạn, cần kiểm tra miền trước khi cộng hoặc nhân. Với số nguyên dương a và b, có thể kiểm tra phép nhân theo điều kiện a <= MAX / b trước khi tính, đồng thời xử lý riêng trường hợp b = 0 và dấu âm. Với cộng số dương, kiểm tra a <= MAX - b. Các điều kiện phải được viết phù hợp với signed/unsigned và tránh chính phép kiểm tra bị overflow.

Ưu tiên API hoặc kiểu có phép toán checked/saturating theo chính sách. Saturating arithmetic tự giới hạn về MAX/MIN có thể hữu ích cho một số phép đo hoặc đồ họa, nhưng thường không phù hợp với tiền, hạn mức và quyền lợi vì nó che giấu lỗi. Trong nghiệp vụ, overflow thường phải làm thao tác thất bại rõ ràng.

### 4.3. Kiểm tra miền ở mọi ranh giới có ý nghĩa

Kiểm tra ở API không đủ nếu cùng use case có thể được gọi qua queue, import hoặc tác vụ nội bộ. Business layer phải giữ các bất biến; database nên có CHECK constraint, kiểu cột và giới hạn phù hợp để bảo vệ dữ liệu trước đường ghi khác hoặc lỗi lập trình. Mỗi lớp cần kiểm tra đúng phạm vi trách nhiệm của mình.

Không dùng database constraint như lớp duy nhất để kiểm soát input. Khi constraint thất bại, ứng dụng vẫn cần chuyển lỗi thành phản hồi an toàn và bảo đảm transaction không để lại thay đổi một phần. Kiểm tra sớm cũng giúp tránh thực hiện side effect trước khi phát hiện dữ liệu vượt range.

## 5. Scale và chính sách làm tròn

Scale xác định độ chi tiết của phần thập phân. Nếu một cột có scale 2, giá trị 12.345 không thể được lưu nguyên vẹn. Hệ thống phải quy định sẽ từ chối, làm tròn hay cắt bỏ. Cắt bỏ âm thầm có thể tạo sai lệch tài chính và gây khác biệt giữa các hệ thống.

### 5.1. Quy định rounding mode rõ ràng

Một số cách làm tròn thường gặp:

- **Half up:** phần lẻ đúng nửa đơn vị làm tròn ra xa 0 theo quy tắc được định nghĩa.
- **Half even (banker's rounding):** ở trường hợp đúng nửa, chọn chữ số cuối chẵn; cách này có thể giảm thiên lệch tích lũy trong một số phép tính.
- **Toward zero:** bỏ phần lẻ theo hướng về 0.
- **Floor / ceiling:** làm tròn xuống hoặc lên theo hướng toán học, cần chú ý với số âm.

Không có rounding mode đúng cho mọi nghiệp vụ. Quy tắc phải được thống nhất với hợp đồng, quy định kế toán, tiền tệ, nhà cung cấp thanh toán và yêu cầu pháp lý liên quan. Ghi rõ mode trong tài liệu và code; không phụ thuộc vào default của runtime hoặc database.

### 5.2. Xác định thời điểm làm tròn

Làm tròn ở mỗi dòng rồi cộng có thể cho kết quả khác với cộng các giá trị chính xác rồi làm tròn một lần. Ví dụ, ba khoản 0.005 khi làm tròn riêng đến hai chữ số có thể tạo tổng khác với việc cộng thành 0.015 rồi làm tròn tổng. Hóa đơn, thuế, hoa hồng và quy đổi tiền tệ phải quy định rõ làm tròn theo từng dòng, từng loại thuế, từng bước quy đổi hay ở tổng cuối cùng.

### 5.3. Ví dụ về decimal trong Java

Khi dùng BigDecimal, tạo giá trị từ chuỗi thập phân đã được kiểm tra để tránh đưa xấp xỉ nhị phân của double vào phép tính. Chọn scale và RoundingMode tại bước cần làm tròn:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal total = unitPrice.multiply(quantity);
BigDecimal payable = total.setScale(2, RoundingMode.HALF_EVEN);
~~~

Ví dụ trên minh họa phép nhân decimal và làm tròn đến scale 2. Trong nghiệp vụ thực tế, quantity có thể phải là kiểu số nguyên; cần kiểm tra giới hạn trước khi tạo hoặc tính. Không dùng new BigDecimal(0.1) cho dữ liệu tiền vì giá trị double đã là xấp xỉ nhị phân. Cũng cần kiểm tra precision/range trước khi ghi vào cột database.

### 5.4. Ví dụ về tiền bằng minor units

Nếu đơn vị tiền tệ có scale cố định trong use case, có thể lưu số tiền dưới dạng số nguyên minor units:

~~~ts
const unitPriceMinor = 1995n; // 19.95 theo đơn vị nhỏ nhất có 2 chữ số
const quantity = 3n;
const totalMinor = unitPriceMinor * quantity;

if (totalMinor > MAX_ORDER_TOTAL_MINOR) {
  throw new RangeError("Tổng tiền vượt giới hạn");
}

// JSON không serialize BigInt mặc định; API quy định chuỗi số nguyên.
const response = {
  totalMinorUnits: totalMinor.toString()
};
~~~

BigInt tránh mất chính xác số nguyên trong JavaScript, nhưng không tự giới hạn miền nghiệp vụ. MAX_ORDER_TOTAL_MINOR phải là hằng số có thẩm quyền, và giá trị đầu vào vẫn phải được parse theo cú pháp số nguyên nghiêm ngặt. Khi chuyển sang database, cần kiểm tra cột có đủ range. Nếu API trả về số nguyên lớn, chuỗi thập phân thường an toàn hơn JSON number đối với client JavaScript.

## 6. Nhận và parse input số an toàn

### 6.1. Không chỉ kiểm tra kiểu hoặc dùng parse lỏng

Kiểu number trong JavaScript có thể chứa NaN và Infinity. Một số hàm parse chấp nhận tiền tố hợp lệ rồi bỏ qua phần còn lại; ví dụ parseInt hoặc parseFloat có thể đọc một phần chuỗi thay vì từ chối toàn bộ. Number cũng có thể biến chuỗi rỗng hoặc chuỗi chỉ có khoảng trắng thành 0. Vì vậy, parse phải đi cùng kiểm tra cú pháp đầy đủ và miền giá trị.

Một quy trình nhận số nên:

1. Quy định rõ định dạng đầu vào: JSON number, chuỗi số nguyên, chuỗi decimal hay định dạng theo locale.
2. Từ chối ký tự thừa, dấu phân cách hàng nghìn không đúng quy tắc, exponent nếu hợp đồng không cho phép và chuỗi rỗng.
3. Parse bằng thư viện hoặc kiểu có độ chính xác phù hợp; không chuyển qua float nếu cần giữ decimal chính xác.
4. Kiểm tra finite, precision, scale, sign và range.
5. Kiểm tra quy tắc liên trường và ý nghĩa nghiệp vụ trước khi thực hiện phép tính.

### 6.2. Kiểm tra số trong JavaScript

Với số nguyên dùng Number, Number.isSafeInteger giúp xác định giá trị nguyên có thể được biểu diễn chính xác:

~~~js
function parseQuantity(value) {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw new TypeError("quantity phải là số nguyên an toàn");
  }
  if (value < 1 || value > 1000) {
    throw new RangeError("quantity nằm ngoài giới hạn");
  }
  return value;
}
~~~

Với các giá trị cần độ chính xác thập phân, hãy dùng decimal library phù hợp hoặc biểu diễn bằng integer minor units. Nếu nhận số lớn qua JSON, cần nhớ rằng JSON.parse đã chuyển JSON number thành Number và có thể mất chính xác trước khi validation chạy. Để giữ nguyên giá trị lớn, hợp đồng API nên truyền dưới dạng chuỗi số có định dạng rõ ràng rồi parse bằng kiểu phù hợp.

### 6.3. Giới hạn độ dài và độ phức tạp

Một chuỗi chứa hàng triệu chữ số có thể làm parser tốn CPU và bộ nhớ ngay cả khi cuối cùng bị từ chối. Đặt giới hạn độ dài trước khi parse, giới hạn số chữ số nguyên và thập phân, giới hạn exponent và giới hạn số phần tử trong mảng. Với API công khai, áp dụng cả rate limit và giới hạn payload phù hợp.

### 6.4. Không nhầm locale với định dạng máy

Người dùng có thể nhập 1.234,56 hoặc 1,234.56 tùy locale. Nếu server tự suy đoán dấu chấm/phẩy, cùng một chuỗi có thể được hiểu thành hai giá trị khác nhau. API máy-to-máy nên dùng định dạng invariant được quy định, thường là dấu chấm thập phân và không có dấu phân cách hàng nghìn. Giao diện có thể hiển thị theo locale nhưng phải chuyển thành giá trị chuẩn trước khi gửi. Không thay dấu phẩy bằng dấu chấm một cách mù quáng.

## 7. Lưu trữ và truyền số giữa các tầng

### 7.1. Database DECIMAL / NUMERIC

Khai báo precision và scale theo miền giá trị thực tế. Với cột DECIMAL(p, s), số chữ số nguyên tối đa là p - s. Cần tính đến giá trị lớn nhất có thể phát sinh trong phép cộng, nhân, thuế, tổng hóa đơn hoặc tích lũy dài hạn. Đừng chỉ chọn cột vừa với giá trị một đơn vị nếu các phép tính có thể tạo ra kết quả lớn hơn nhiều.

Tùy database và cấu hình, giá trị vượt precision hoặc scale có thể bị từ chối, làm tròn hoặc chuyển đổi. Hãy kiểm tra hành vi của engine, phiên bản và chế độ strict; không giả định mọi database xử lý giống nhau. Dùng parameterized query để truyền giá trị số và tránh tự nối chuỗi SQL. CHECK constraint có thể bảo vệ miền nghiệp vụ như amount >= 0, nhưng cần phối hợp với kiểm tra ở application layer.

Ví dụ schema minh họa:

~~~sql
CREATE TABLE invoice_line (
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(14, 4) NOT NULL CHECK (unit_price >= 0),
    line_total DECIMAL(18, 4) NOT NULL CHECK (line_total >= 0)
);
~~~

Precision và scale trong ví dụ chỉ để minh họa. Chúng phải được chọn từ giới hạn giá, số lượng, độ chính xác của phép tính và quy tắc nghiệp vụ. Nếu hệ thống cần lưu giá gốc với scale 4 nhưng số tiền thanh toán theo minor unit, hãy mô hình hóa hai khái niệm riêng thay vì ép cả hai vào một cột.

### 7.2. Kiểu số giữa database và ứng dụng

Một cột BIGINT có thể vượt giới hạn số nguyên an toàn của JavaScript. Nếu driver tự chuyển BIGINT sang Number, giá trị có thể bị làm tròn trước khi ứng dụng dùng nó. Cần cấu hình driver trả string/BigInt hoặc kiểu chính xác tương ứng và xác định hợp đồng API. Tương tự, DECIMAL có thể được driver trả thành string để tránh mất scale; không parse ngay thành Number nếu cần độ chính xác.

Không để một tầng âm thầm chuyển decimal thành float, integer thành 32-bit hoặc số lớn thành JSON number. Ghi rõ kiểu ở model, driver, serializer và API contract; kiểm thử round-trip với giá trị biên để phát hiện mất chữ số.

### 7.3. JSON và API

JSON có một kiểu number chung, không mang metadata precision/scale hoặc giới hạn số nguyên theo ngôn ngữ client. Các client có thể parse cùng một JSON number thành kiểu khác nhau. Nếu giá trị có thể vượt giới hạn chính xác của JavaScript Number hoặc cần scale cố định, cân nhắc truyền chuỗi decimal chuẩn hoặc cấu trúc gồm value và currency/unit. Hợp đồng phải quy định cú pháp, scale, dấu và range.

Khi trả số ra API, serialize bằng thư viện chuẩn; không định dạng số theo locale trong JSON. Nếu API trả chuỗi số, client cần biết đây là giá trị máy có định dạng invariant, không phải chuỗi hiển thị. Đối với tiền, trả cả currency code và giá trị theo đơn vị đã định nghĩa; không suy ra tiền tệ từ ký hiệu hiển thị.

## 8. Overflow trong các luồng bảo mật

Sai số học có thể trở thành vấn đề bảo mật khi kết quả ảnh hưởng đến quyền, tài nguyên hoặc tiền:

- **Vượt hạn mức:** tổng sử dụng bị wrap thành số nhỏ, khiến điều kiện quota cho phép thêm tài nguyên.
- **Bỏ qua thanh toán:** overflow trong tổng tiền hoặc chiết khấu làm giá trị phải trả sai.
- **Cấp phát bộ nhớ sai:** phép nhân số phần tử với kích thước phần tử overflow, tạo buffer nhỏ hơn dự kiến.
- **Vượt tồn kho:** số lượng hoặc phép cộng tồn kho bị overflow, làm hệ thống chấp nhận đơn hàng không thể đáp ứng.
- **Sai kiểm tra thời hạn:** chuyển đổi timestamp hoặc đơn vị thời gian bị overflow, làm hạn dùng bị tính sai.
- **Sai đối chiếu:** một tầng làm tròn hoặc cắt scale khác tầng khác, khiến số tiền đã thanh toán và số tiền ghi sổ lệch nhau.

Với phép tính liên quan đến kích thước buffer, offset hoặc index, hãy dùng kiểu phù hợp và kiểm tra trước phép nhân/cộng. Sau khi tính, xác nhận kết quả vẫn nằm trong giới hạn tài nguyên và miền được cấp. Không chỉ kiểm tra giá trị đầu vào riêng lẻ: cần kiểm tra kết quả trung gian và tổng cuối.

## 9. Kiểm thử precision, scale và overflow

Kiểm thử cần tập trung vào biên và chuỗi phép toán, không chỉ một vài giá trị bình thường. Với mỗi trường số, xác định MIN, MAX, precision, scale và rounding mode; sau đó tạo test cho các trường hợp ngay dưới, đúng tại và ngay trên biên.

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Range | MIN, MAX, MIN - 1, MAX + 1. | Giá trị ngoài miền bị từ chối rõ ràng; không wrap. |
| Precision | Số chữ số nguyên vượt p - s. | Từ chối hoặc xử lý theo chính sách được công bố; không mất chữ số âm thầm. |
| Scale | Giá trị có nhiều chữ số thập phân hơn scale. | Áp dụng rounding mode đã quy định hoặc từ chối; các tầng nhất quán. |
| Floating point | 0.1 + 0.2, NaN, Infinity, -0. | Không dùng kết quả xấp xỉ cho quyết định cần chính xác; giá trị đặc biệt bị xử lý theo chính sách. |
| Overflow | Cộng, nhân, tích lũy và ép kiểu tại giới hạn. | Phép toán được kiểm tra; thao tác thất bại an toàn khi vượt range. |
| Underflow | Giá trị nhỏ hơn độ phân giải hoặc gần 0. | Không biến thành 0 ngoài ý muốn; quy tắc scale rõ ràng. |
| Parsing | Chuỗi rỗng, khoảng trắng, dấu thập phân sai locale, ký tự thừa, exponent không hỗ trợ. | Parse toàn bộ hoặc từ chối; không chấp nhận một phần chuỗi. |
| Serialization | BIGINT lớn, DECIMAL nhiều chữ số, JSON round-trip. | Không mất precision/scale giữa database, server và client. |
| Concurrency | Nhiều cập nhật cùng tổng, số dư hoặc quota. | Bất biến vẫn được giữ sau transaction. |
| Resource limits | Chuỗi số rất dài hoặc mảng số rất lớn. | Bị giới hạn trước khi tiêu tốn tài nguyên quá mức. |

Kiểm thử làm tròn cần bao gồm giá trị ngay trước, đúng tại và ngay sau điểm giữa; cả số dương lẫn âm nếu miền cho phép. Kiểm thử chuỗi phép tính cần so sánh kết quả ở từng tầng: ứng dụng, database, API và client. Với nghiệp vụ tài chính, dùng các ví dụ được xác nhận theo chính sách kế toán/tiền tệ của sản phẩm.

## 10. Checklist thiết kế và review

1. Đại lượng này đại diện cho điều gì, đơn vị là gì và miền hợp lệ MIN/MAX ở đâu?
2. Kiểu số có đủ range và precision cho giá trị đầu vào, kết quả trung gian và tổng tích lũy không?
3. Scale cần thiết là bao nhiêu; có khác nhau giữa giá gốc, tỷ giá, thuế và số tiền thanh toán không?
4. Kiểu float có được dùng ở nơi cần chính xác thập phân không; có NaN hoặc Infinity lọt qua không?
5. Phép cộng, trừ, nhân, chia, chuyển kiểu và ép scale có thể overflow, underflow hoặc mất chữ số không?
6. Rounding mode và thời điểm làm tròn đã được quy định, ghi nhận và áp dụng nhất quán chưa?
7. Parser có kiểm tra toàn bộ chuỗi, giới hạn độ dài, định dạng locale và số chữ số không?
8. Database precision/scale, CHECK constraint và hành vi strict đã phù hợp chưa?
9. Driver, serializer JSON và client có giữ nguyên BIGINT/DECIMAL mà không chuyển thành kiểu mất chính xác không?
10. Giá trị số có được dùng để tính quyền, tiền, quota hoặc kích thước tài nguyên không; kết quả có được kiểm tra trước khi hành động không?
11. Kiểm thử có bao gồm giá trị biên, round-trip, concurrency và tác động phụ khi phép tính thất bại không?

Đối với dữ liệu số, an toàn bắt đầu từ việc hiểu đại lượng và đơn vị, sau đó chọn kiểu biểu diễn có đủ precision, scale và range. Mọi phép toán phải có chính sách overflow và rounding rõ ràng; mọi ranh giới truyền dữ liệu phải giữ nguyên ý nghĩa số. Khi những quy tắc này được thực thi nhất quán từ input đến business logic, database và API, một giá trị số hợp lệ về cú pháp mới có thể được sử dụng đáng tin cậy trong quyết định của ứng dụng.
