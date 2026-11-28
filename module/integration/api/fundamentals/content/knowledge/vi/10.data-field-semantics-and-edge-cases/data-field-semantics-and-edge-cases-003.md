# Thiết kế số thập phân, tiền tệ, đơn vị đo và quy tắc làm tròn

> **Chương:** Ngữ nghĩa của trường dữ liệu và các trường hợp biên  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Trong một API tích hợp, trường `amount: 12.5` trông có vẻ đơn giản nhưng có thể gây ra nhiều cách hiểu: 12,5 đơn vị tiền gì, giá đã gồm thuế hay chưa, số đó là kết quả làm tròn hay giá trị trung gian, và consumer phải cộng hoặc chuyển đổi ra sao? Tương tự, trường `weight: 2.5` có thể là kilogram, gram hay pound. Một sai lệch nhỏ về số thập phân hoặc đơn vị có thể thành lỗi thu tiền, báo cáo, cước vận chuyển, kiểm kê hay đối soát giữa các hệ thống.

API trong học phần `INTEGRATION_API_FUNDAMENTALS` được hiểu là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP cho đến lỗi, phiên bản và khả năng tương thích. Với số thập phân, hợp đồng không chỉ nêu **kiểu dữ liệu** mà phải nêu **ý nghĩa đại lượng**, **đơn vị**, **độ chính xác**, **thời điểm lượng tử hóa/làm tròn**, **quy tắc cộng tổng**, **giá trị biên** và **hành vi khi không thể biểu diễn kết quả chính xác**.

Sau bài này, bạn có thể:

1. Giải thích vì sao biểu diễn số thập phân trong phép tính tài chính và đo lường cần được thiết kế thận trọng, đặc biệt khi client dùng dấu phẩy động nhị phân.
2. Phân biệt **precision**, **scale**, số chữ số thập phân được phép, **độ phân giải** của đơn vị và cách **hiển thị** giá trị.
3. Chọn mô hình API cho tiền tệ (`amount + currency` hoặc số nguyên đơn vị nhỏ nhất theo hợp đồng) và cho số đo (`value + unit`).
4. Xác định cách quy đổi đơn vị, tỷ giá, thuế, phí và thời điểm làm tròn theo quy tắc nghiệp vụ.
5. Phân biệt các cách làm tròn như `HALF_UP`, `HALF_EVEN`, `DOWN` và `FLOOR`; thấy được khác biệt giữa làm tròn từng dòng và làm tròn tổng.
6. Thiết kế schema, validation, mã lỗi, metadata và bài kiểm thử cho các trường hợp biên.
7. Nêu tác động đến bảo mật, độ tin cậy, hiệu năng và tương thích khi thay đổi ngữ nghĩa trường số.

## 1. Một con số không có đủ ngữ nghĩa để tích hợp

So sánh ba payload:

```json
{ "price": 12.5 }
```

```json
{
  "unitPrice": {
    "amount": "12.50",
    "currency": "USD"
  }
}
```

```json
{
  "packageWeight": {
    "value": "2.500",
    "unit": "kg"
  }
}
```

Payload đầu tiên không cho biết đây là tiền hay số đo, sử dụng tiền tệ/đơn vị nào và có thể làm tròn hay không. Hai payload sau diễn đạt rõ hơn một phần hợp đồng: `unitPrice` thuộc loại tiền, `packageWeight` thuộc loại khối lượng. **Dù vậy chúng vẫn chưa đủ**: tiền có bao gồm thuế không, số đo được cân với độ phân giải nào, và phép tính nào được phép tiếp tục giữ nhiều chữ số hơn trước khi chốt kết quả?

### 1.1. Phân loại đại lượng trước khi chọn kiểu dữ liệu

| Đại lượng | Ví dụ | Cần xác định |
| --- | --- | --- |
| **Tiền tệ** | Giá sản phẩm, phí giao hàng, số tiền hoàn | Mã tiền, đơn vị nhỏ nhất, cách làm tròn, dấu âm, thành phần thuế/phí. |
| **Số lượng vật lý** | Khối lượng, chiều dài, thể tích | Đơn vị chuẩn, độ chính xác đo, đơn vị chuyển đổi, giá trị hợp lệ. |
| **Tỷ lệ** | Thuế suất, chiết khấu, lãi suất | Biểu diễn `0.075` hay `7.5`, base rate, giới hạn, độ chính xác. |
| **Tỷ giá** | Giá của một đơn vị tiền này tính bằng tiền khác | Cặp tiền, chiều quy đổi, thời điểm áp dụng, độ chính xác và chính sách làm tròn. |
| **Đại lượng không có thứ nguyên** | Hệ số, xác suất, tỷ lệ thành công | Khoảng giá trị, có cho phép âm/giá trị lớn hơn 1, độ chính xác. |
| **Số đếm** | Số kiện hàng, số sản phẩm nguyên | Số nguyên hay cho phép phần lẻ, phạm vi, số lớn nhất. |

Không nên dùng chung một trường `number` cho mọi đại lượng chỉ vì JSON có kiểu number.

### 1.2. Định nghĩa trường phải bao gồm cả ranh giới nghiệp vụ

Ví dụ một bản mô tả tốt cho `packageWeight.value`:

> Khối lượng tịnh của kiện hàng, đơn vị `kg`, nhập bằng chuỗi thập phân dạng chuẩn có tối đa 3 chữ số sau dấu chấm; giá trị phải lớn hơn 0 và nằm trong giới hạn đã công bố. API không tự suy ra đơn vị và không làm tròn âm thầm khi đầu vào vượt độ chính xác cho phép.

Còn `shippingFee.amount` có thể là:

> Số tiền tính cước bằng mã tiền ISO 4217 `currency` của đơn vận chuyển, không âm đối với phí phát sinh, biểu diễn bằng chuỗi thập phân; quy tắc chốt số chữ số và làm tròn theo chính sách `shipping-fee-v2`.

Hai ví dụ trên là **hợp đồng minh họa**, không phải quy định áp dụng cho mọi hệ thống. Quan trọng là mọi consumer có thể diễn giải **cùng một ý nghĩa**.

## 2. Vì sao số dấu phẩy động nhị phân có thể gây sai lệch?

Nhiều môi trường lập trình sử dụng **binary floating point** như IEEE 754 `float`/`double` hoặc kiểu `Number` của JavaScript. Phần lớn phân số thập phân, chẳng hạn 0,1 hoặc 0,2, **không được biểu diễn chính xác bằng một số hữu hạn chữ số nhị phân**.

Ví dụ trong JavaScript:

```js
const sum = 0.1 + 0.2;
console.log(sum);               // 0.30000000000000004
console.log(sum === 0.3);       // false
```

Điều này không có nghĩa mọi phép tính dùng `double` đều sai hay mọi số JSON đều mất chính xác. **JSON number là một chuỗi biểu diễn số trong dữ liệu trao đổi; độ chính xác thực tế phụ thuộc parser và kiểu dữ liệu phía nhận.** Một consumer parse vào kiểu dấu phẩy động nhị phân có thể làm mất tính chính xác thập phân hoặc chữ số lớn.

### 2.1. Sai số có thể ảnh hưởng phép so sánh và quyết định

Nếu một hệ thống so sánh chính xác bằng `===`, cộng nhiều khoản tiền rồi đối chiếu tổng hoặc chuyển đổi qua nhiều dịch vụ, sai số có thể hiện ra ở:

- Kết quả làm tròn sát mốc nửa đơn vị nhỏ nhất.
- Tổng tiền chi tiết và tổng hóa đơn chênh nhau.
- Phép so sánh ngưỡng miễn phí vận chuyển hoặc chiết khấu.
- Kiểm tra giá trị gửi lại có trùng với giá trị đã ký/đã đối soát không.
- Đồng bộ dữ liệu giữa Java/JavaScript/Python/DB sử dụng kiểu số khác nhau.

Nếu dữ liệu là **tiền, tỷ giá, phép tính đối soát hoặc số thập phân cần độ chính xác xác định**, thường nên sử dụng **decimal chính xác** (ví dụ `BigDecimal`) hoặc số nguyên theo đơn vị/độ phân giải được định nghĩa, thay vì dựa vào phép cộng/trừ trực tiếp của binary floating point.

### 2.2. Hai cách biểu diễn có chủ đích

**Cách A – chuỗi số thập phân chuẩn:**

```json
{
  "amount": "1250.75",
  "currency": "USD"
}
```

Provider và consumer parse `amount` bằng thư viện decimal chính xác. Cách này giữ nguyên giá trị thập phân trên đường truyền, kể cả khi client là JavaScript; đổi lại cần validation và không thể cộng trực tiếp như JSON number.

**Cách B – số nguyên theo đơn vị nhỏ nhất được định nghĩa:**

```json
{
  "amountMinor": "125075",
  "currency": "USD",
  "minorUnitScale": 2
}
```

Trong ví dụ, `125075 × 10^-2 = 1250.75 USD`. Trường `amountMinor` dùng **chuỗi chứa số nguyên** để bảo toàn các số lớn khi qua JavaScript; cũng có thể dùng JSON integer **nếu** hợp đồng giới hạn giá trị và mọi consumer giữ được số nguyên chính xác. Cách B phù hợp khi có độ phân giải tiền tệ rõ và chỉ lưu giá trị ở đơn vị đó; nó không thích hợp cho mọi giá trung gian, tỷ giá hay đơn giá có độ chính xác nhiều hơn đơn vị tiền thanh toán.

**Không gửi đồng thời `amount` và `amountMinor` rồi cho phép chúng bất nhất.** Nếu cần cả hai, hợp đồng phải chỉ rõ nguồn có thẩm quyền và ràng buộc kiểm tra tính tương đương.

## 3. Precision, scale, đơn vị nhỏ nhất và cách hiển thị

Bốn khái niệm dễ bị dùng lẫn:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Precision** | Số chữ số có nghĩa trong biểu diễn decimal (tùy hệ quản trị có quy ước riêng). | `123.450` có 6 chữ số trong hệ biểu diễn decimal giữ scale. |
| **Scale** | Số chữ số nằm sau dấu thập phân theo biểu diễn decimal. | `123.450` có scale 3; `123.45` có scale 2. |
| **Độ phân giải nghiệp vụ** | Bước giá trị nhỏ nhất hệ thống cho phép ghi/chốt. | Một trường khối lượng có thể cho bước `0.001 kg`. |
| **Định dạng hiển thị** | Cách trình bày cho người dùng theo locale. | `1,234.50` ở một locale; `1.234,50` ở locale khác. |

**Scale không phải precision.** Cũng không phải cứ viết `12.500` thì thiết bị đã đo chính xác đến 0,001 đơn vị. Độ chính xác đo và sai số đo là vấn đề khác với số chữ số được lưu.

### 3.1. Số 12.50 có bằng 12.5 không?

Về giá trị toán học, `12.50 = 12.5`. Nhưng biểu diễn văn bản khác nhau có thể mang ý nghĩa về **cách báo giá, độ phân giải hoặc format** theo hợp đồng. Một số thư viện decimal cũng phân biệt scale cho những phép so sánh cấu trúc nhất định. Do đó cần nói rõ:

- So sánh **giá trị số học** hay so sánh chuỗi/biểu diễn?
- Có cho phép `12.5` và `12.50` cùng đại diện một giá trị không?
- Response có luôn chuẩn hóa về 2 chữ số không?
- Tính chữ ký request, idempotency hoặc audit có dựa trên **raw bytes** hay giá trị đã chuẩn hóa?

**Không tự chuẩn hóa rồi thay đổi chữ ký số hoặc idempotency key** nếu hợp đồng không định nghĩa cách chuẩn hóa đó.

### 3.2. Không dùng định dạng locale làm giao thức

Trên wire, nên dùng dạng thập phân chuẩn, chẳng hạn dấu chấm `.`, không có dấu nhóm hàng nghìn, và quy tắc dấu âm rõ ràng:

```text
Hợp lệ theo hợp đồng minh họa: "1234.50", "0.125", "-12.75"
Không hợp lệ theo hợp đồng đó: "1,234.50", "1.234,50", "12 345,00", "₫1000"
```

Phần giao diện người dùng có thể hiển thị theo ngôn ngữ/khu vực, nhưng API phải có **một định dạng trao đổi được thống nhất**, không đoán locale từ chuỗi.

## 4. Thiết kế Money: giá trị và tiền tệ phải đi cùng nhau

Một số tiền không chỉ là một scalar. **Money** thường gồm ít nhất một giá trị và một mã tiền:

```json
{
  "total": {
    "amount": "249.90",
    "currency": "USD"
  }
}
```

Phải định nghĩa:

1. `currency` sử dụng mã chuẩn nào, có phân biệt chữ hoa/chữ thường không?
2. `amount` là decimal string hay integer minor units?
3. Trường hợp âm, bằng không hoặc null có hợp lệ không?
4. Giá có gồm thuế, phí và chiết khấu hay chưa?
5. Chốt số chữ số bằng chính sách nào, ở bước nào?
6. Có cho phép số tiền trung gian có nhiều chữ số hơn số tiền thanh toán không?
7. Nếu chuyển tiền tệ, dùng tỷ giá nào, chiều nào và thời điểm nào?

### 4.1. Không giả định mọi tiền tệ có hai chữ số thập phân

Đơn vị nhỏ nhất theo quy ước tiền tệ **không đồng nhất** giữa các mã. Ví dụ thường gặp: `USD` có 2 chữ số đơn vị nhỏ nhất, `JPY` có 0, `KWD` có 3 theo thông tin đơn vị nhỏ nhất chuẩn tương ứng. **Không viết cố định “tiền luôn có 2 chữ số”** nếu API hỗ trợ nhiều tiền tệ.

Bảng minh họa cách hiểu số nguyên theo minor units:

| Tiền tệ | Scale minh họa theo đơn vị nhỏ nhất | `amountMinor = 1500` có giá trị |
| --- | ---: | ---: |
| `USD` | 2 | `15.00 USD` |
| `JPY` | 0 | `1500 JPY` |
| `KWD` | 3 | `1.500 KWD` |

Hệ thống cần duy trì metadata tiền tệ đáng tin cậy và chính sách cập nhật. **Đơn vị nhỏ nhất theo chuẩn, quy tắc tiền mặt, quy tắc thanh toán và độ chính xác đơn giá có thể khác nhau**. Ví dụ một phương thức thanh toán có bước làm tròn tiền mặt riêng; không nên dùng bảng currency scale để suy ra mọi quy tắc giao dịch hoặc pháp luật ở mọi quốc gia.

### 4.2. Money trung gian khác Money được chốt thanh toán

Một đơn giá có thể có nhiều hơn 2 chữ số thập phân dù tổng thanh toán bằng USD cần chốt tại bước được quy định. Ví dụ:

```json
{
  "unitPrice": {
    "amount": "0.335",
    "currency": "USD"
  },
  "quantity": {
    "value": "3",
    "unit": "item"
  }
}
```

Nếu làm tròn **đơn giá** trước rồi nhân: `0.335 → 0.34` (HALF_UP), `0.34 × 3 = 1.02 USD`.

Nếu **nhân trước rồi làm tròn tổng dòng**: `0.335 × 3 = 1.005`, với HALF_UP ở 2 chữ số sẽ thành `1.01 USD`.

Hai kết quả khác nhau **đều có thể theo một chính sách nào đó**, nhưng hệ thống không được tự chọn khác nhau ở từng nơi. Hợp đồng phải nói rõ **bước làm tròn** và **chế độ làm tròn**.

### 4.3. Đồng tiền gốc, đồng tiền báo giá và đồng tiền thanh toán

Một hệ thống có thể lưu giá sản phẩm bằng USD, báo giá cho khách bằng VND và thanh toán bằng một đồng tiền khác. Không đủ chỉ có một trường `currency` chung cho mọi giá trị.

Mẫu thiết kế:

```json
{
  "basePrice": {
    "amount": "12.34",
    "currency": "USD"
  },
  "displayPrice": {
    "amount": "308503",
    "currency": "VND"
  },
  "conversion": {
    "rate": "25000.25",
    "baseCurrency": "USD",
    "quoteCurrency": "VND",
    "rateId": "fx-20261127-01",
    "roundingPolicyId": "money-v2"
  }
}
```

Đây là ví dụ tỷ giá **giả định**, không phải tỷ giá thị trường. Khi dùng `rate = 25000.25 VND cho 1 USD`, phép nhân `12.34 × 25000.25 = 308503.085 VND`; làm tròn đến đơn vị VND bằng HALF_UP cho `308503 VND`. Thực tế cần xác định nguồn tỷ giá, thời điểm hiệu lực, phí, spread, chiều đổi và chính sách làm tròn theo hợp đồng.

## 5. Làm tròn là một quyết định nghiệp vụ có thể kiểm thử

Làm tròn là việc chuyển một giá trị chính xác hơn về một **bước giá trị/scale đích**. Cần phân biệt **rounding mode** và **rounding point**:

- **Rounding mode:** khi có phần bị loại bỏ, chọn giá trị nào?
- **Rounding point:** thực hiện ở đơn giá, tổng từng dòng, từng loại thuế, tổng hóa đơn, sau đổi tiền hay trước khi hiển thị?
- **Rounding increment:** làm tròn đến 0,01; đến số nguyên; hoặc một bước khác như 0,05 khi nghiệp vụ yêu cầu.
- **Mức chính xác trung gian:** giữ bao nhiêu chữ số trước bước chốt?

### 5.1. Các rounding mode thường gặp

Các tên dưới đây tương ứng với cách đặt tên trong một số thư viện decimal (chẳng hạn Java `RoundingMode`); cần ghi rõ quy tắc chứ không dựa hoàn toàn vào tên dịch thuật.

| Mode | Quy tắc cơ bản | Ví dụ làm tròn `2.345` về 2 chữ số |
| --- | --- | --- |
| `HALF_UP` | Tại đúng nửa bước thì làm tròn **ra xa số 0**. | `2.35` |
| `HALF_EVEN` | Tại đúng nửa bước thì chọn chữ số được giữ cuối cùng **chẵn**. | `2.34` |
| `UP` | Khi có phần bị bỏ, làm tròn **ra xa 0**. | `2.35` |
| `DOWN` | Khi có phần bị bỏ, làm tròn **về 0**. | `2.34` |
| `CEILING` | Làm tròn hướng về `+∞`. | `2.35` |
| `FLOOR` | Làm tròn hướng về `-∞`. | `2.34` |
| `UNNECESSARY` | Không cho phép mất độ chính xác; báo lỗi nếu phải làm tròn. | Lỗi với `2.345` ở scale 2. |

Điểm dễ nhầm: `HALF_EVEN` có thể cho `2.345 → 2.34`, nhưng `2.355 → 2.36`; cả hai đều ở đúng nửa bước, kết quả phụ thuộc chữ số cuối được giữ là chẵn hay lẻ. Trong khi `HALF_UP` cho `2.345 → 2.35` và `2.355 → 2.36`.

### 5.2. Số âm là trường hợp kiểm thử bắt buộc

Ví dụ làm tròn `-2.345` về 2 chữ số:

| Mode | Kết quả |
| --- | --- |
| `DOWN` (về 0) | `-2.34` |
| `UP` (xa 0) | `-2.35` |
| `CEILING` (về `+∞`) | `-2.34` |
| `FLOOR` (về `-∞`) | `-2.35` |
| `HALF_UP` | `-2.35` |
| `HALF_EVEN` | `-2.34` |

Vì vậy “làm tròn xuống” là mô tả **mơ hồ**: một nhóm có thể hiểu là về 0, nhóm khác hiểu là về `-∞`. Với hoàn tiền, điều chỉnh âm hoặc khoản khấu trừ, sự khác biệt này có thể gây chênh lệch kế toán.

### 5.3. Làm tròn để hiển thị khác làm tròn để ghi nhận

Nếu hệ thống tính ra `10.005` rồi UI hiển thị `10.01`, điều đó chưa tự chứng minh số tiền được lưu/thu cũng là `10.01`. Cần phân biệt:

- **Giá trị tính toán nội bộ:** có thể giữ nhiều chữ số.
- **Giá trị đã chốt nghiệp vụ:** sau bước lượng tử hóa theo chính sách.
- **Biểu diễn giao diện:** số chữ số và ký hiệu tiền theo locale.

Không nên dùng việc format chuỗi trên UI làm bước chốt nghiệp vụ nếu phần backend tiếp tục tính trên giá trị khác.

## 6. Thứ tự làm tròn làm thay đổi tổng tiền

### 6.1. Làm tròn từng đơn giá hay từng dòng?

Ví dụ đơn giá `0.335 USD`, số lượng 3:

| Chính sách | Phép tính | Tổng |
| --- | --- | ---: |
| Làm tròn đơn giá HALF_UP ở 2 chữ số rồi nhân | `0.34 × 3` | `1.02 USD` |
| Nhân trước, làm tròn tổng dòng HALF_UP ở 2 chữ số | `0.335 × 3 = 1.005 → 1.01` | `1.01 USD` |
| Nhân trước, làm tròn tổng dòng HALF_EVEN ở 2 chữ số | `0.335 × 3 = 1.005 → 1.00` | `1.00 USD` |

Một trường `roundingMode: "HALF_UP"` **vẫn chưa đủ**, vì thiếu thời điểm áp dụng. Phải có phát biểu như: “Tính `unitPrice × quantity` chính xác, lượng tử hóa mỗi `lineAmount` về scale của tiền tệ bằng HALF_UP; `totalAmount` bằng tổng các `lineAmount` đã chốt”.

### 6.2. Làm tròn thuế từng dòng hay trên tổng

Ví dụ **chỉ minh họa phép tính**, không phải quy tắc thuế của một quốc gia:

- Hai dòng, mỗi dòng có giá trị chịu thuế `0.05 USD`.
- Thuế suất là `10% = 0.10`.
- Thuế chính xác cho mỗi dòng là `0.005 USD`.

| Chính sách giả định | Phép tính | Thuế phải hiển thị |
| --- | --- | ---: |
| HALF_UP từng dòng rồi cộng | `0.005 → 0.01` mỗi dòng; `0.01 + 0.01` | `0.02 USD` |
| Cộng thuế chính xác rồi HALF_UP một lần | `0.005 + 0.005 = 0.010 → 0.01` | `0.01 USD` |

**Không thể chọn một cách chỉ vì kết quả “có vẻ đúng”.** Pháp luật, nhà cung cấp thanh toán, chính sách thuế và quy tắc kế toán áp dụng có thể yêu cầu trình tự cụ thể. Khi xây API tích hợp, các bên phải thống nhất hoặc viện dẫn quy định có hiệu lực, không tự suy ra từ kiểu dữ liệu.

### 6.3. Khi các thành phần đã chốt không cộng khớp tổng

Có trường hợp quy tắc nghiệp vụ yêu cầu làm tròn tổng sau khi cộng giá trị chính xác, còn các dòng được hiển thị đã làm tròn. Khi đó tổng hiển thị có thể **không bằng** phép cộng trực tiếp các dòng đã hiển thị. Không nên lặng lẽ sửa số tiền ở một dòng để “cho khớp”.

Hợp đồng có thể chọn một trong các giải pháp rõ ràng:

1. Quy định `total` bằng tổng các dòng đã chốt.
2. Quy định `total` chốt độc lập từ các giá trị chính xác, đồng thời trả trường `roundingAdjustment` để đối chiếu.
3. Quy định thuật toán **phân bổ phần dư** cho từng dòng theo tiêu chí ổn định và công bố được.

Ví dụ nếu dùng điều chỉnh làm tròn, cần xác định đơn vị, dấu, phạm vi và lý do của nó. Phương án nào cũng phải có **bất biến đối soát** để các hệ thống không tự diễn giải khác.

## 7. Phép tính số thập phân trong code

Với Java, `BigDecimal` cho phép biểu diễn giá trị thập phân chính xác khi được khởi tạo từ **chuỗi**:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal unitPrice = new BigDecimal("0.335");
BigDecimal quantity = new BigDecimal("3");

// Nhân chính xác trước, làm tròn ở mốc nghiệp vụ đã định:
BigDecimal rawLineAmount = unitPrice.multiply(quantity); // 1.005
BigDecimal settledLine = rawLineAmount.setScale(2, RoundingMode.HALF_UP);
System.out.println(settledLine); // 1.01

// HALF_EVEN ở cùng scale và cùng mốc:
System.out.println(rawLineAmount.setScale(2, RoundingMode.HALF_EVEN)); // 1.00

// Không dùng new BigDecimal(0.1) nếu muốn giá trị thập phân 0.1 chính xác:
BigDecimal exact = new BigDecimal("0.1");
```

Trong một số trường hợp `BigDecimal.valueOf(double)` đi qua biểu diễn chuỗi của `double` và có hành vi ít bất ngờ hơn constructor trực tiếp nhận `double`, nhưng **đầu vào đã bị làm tròn bằng binary floating point trước đó có thể không còn khôi phục được giá trị nguồn**. Với tiền, tốt nhất parse từ **chuỗi gốc được kiểm tra hợp lệ** hoặc từ biểu diễn số nguyên được định nghĩa.

### 7.1. Chia có thể không cho kết quả thập phân hữu hạn

`1 ÷ 3` không thể biểu diễn bằng một chuỗi decimal hữu hạn. Với Java `BigDecimal.divide`, một số phép chia không có kết quả thập phân hữu hạn sẽ cần chỉ định scale/precision và rounding mode.

```java
BigDecimal one = new BigDecimal("1");
BigDecimal three = new BigDecimal("3");

// Chốt một điểm làm tròn cụ thể:
BigDecimal quotient = one.divide(three, 6, RoundingMode.HALF_EVEN);
System.out.println(quotient); // 0.333333
```

Không thể có quy tắc “không bao giờ làm tròn bất kỳ phép tính nào” nếu API có chia, FX hoặc phân bổ theo tỷ lệ. Cần giữ độ chính xác đủ cao ở bước trung gian và **định nghĩa nơi bắt buộc lượng tử hóa**.

### 7.2. Decimal không miễn kiểm tra tràn số hoặc tài nguyên

Một thư viện arbitrary-precision vẫn có giới hạn bộ nhớ và CPU. Một chuỗi `amount` dài hàng triệu chữ số, exponent khổng lồ hoặc một phép chia không có giới hạn precision có thể gây tiêu tốn tài nguyên. Hợp đồng cần giới hạn **độ dài đầu vào, chữ số có nghĩa, scale, khoảng giá trị** và khối lượng phép tính.

Với DB, kiểu như `DECIMAL(p,s)` có giới hạn precision/scale cụ thể. Cần kiểm tra hành vi làm tròn hoặc từ chối của DB/driver khi ghi giá trị vượt scale; không để DB âm thầm quyết định thay cho chính sách nghiệp vụ.

## 8. Mô hình số đo: Quantity = giá trị + đơn vị + ngữ nghĩa

Một khối lượng `2.5` chưa thể tính phí vận chuyển nếu không biết đơn vị. Có thể thiết kế:

```json
{
  "grossWeight": {
    "value": "2.500",
    "unit": "kg"
  },
  "boxDimensions": {
    "length": "40.0",
    "width": "30.0",
    "height": "20.0",
    "unit": "cm"
  }
}
```

Hợp đồng cần định nghĩa rõ:

- `grossWeight` là khối lượng toàn kiện có bao bì, không phải khối lượng tịnh.
- `unit` chấp nhận những mã nào (ví dụ danh sách chuẩn theo hợp đồng: `kg`, `g`).
- Đơn vị mặc định có tồn tại không; nếu thiếu đơn vị thì lỗi hay tự suy ra?
- Khoảng giá trị hợp lệ và độ phân giải: ví dụ khối lượng > 0, tối đa 3 chữ số thập phân khi đo bằng kg.
- Kích thước là **chiều dài thực đo**, chiều dài đã làm tròn cước hay kích thước danh định?
- Nếu cần quy đổi, dùng hệ số nào và làm tròn tại mốc nào?

### 8.1. Chuẩn hóa đơn vị nhưng giữ nguyên ý nghĩa

Ví dụ:

\[
1\ \mathrm{kg}=1000\ \mathrm{g},\qquad
1\ \mathrm{m}=100\ \mathrm{cm}=1000\ \mathrm{mm}
\]

Nếu nguồn gửi `2500 g`, consumer có thể quy đổi **chính xác** thành `2.5 kg` bằng decimal. Không cần làm tròn khi phép chia 1000 có biểu diễn hữu hạn và hợp đồng cho phép độ chính xác tương ứng.

Một số chuyển đổi có hệ số không hữu hạn theo độ phân giải đích hoặc hệ số làm tròn đã được công bố. Khi đó cần lưu **đơn vị nguồn**, phương pháp quy đổi và mốc làm tròn, không lấy kết quả hiển thị đã làm tròn để lặp đi lặp lại chuyển đổi qua lại.

### 8.2. Cẩn thận khi đại lượng có offset hoặc ngữ nghĩa khác

Không phải mọi đổi đơn vị đều chỉ là phép nhân hệ số. Ví dụ chuyển nhiệt độ:

\[
T_{\mathrm{K}} = T_{{}^\circ\mathrm{C}} + 273.15
\]

Từ 0°C sang Kelvin cần cộng offset, không chỉ nhân một hệ số. Tương tự, có sự khác biệt giữa **nhiệt độ tuyệt đối** và **chênh lệch nhiệt độ**. Với quãng thời gian, cần phân biệt **duration** (ví dụ giây) và **timestamp** (thời điểm) vì chúng có quy tắc khác.

Bài học tổng quát: trường `unit` phải gắn với **đại lượng có ý nghĩa xác định**, không chỉ chuỗi nhãn.

### 8.3. Thiết kế mã đơn vị nhất quán

Có thể chọn mã đơn vị theo một chuẩn như **UCUM** hoặc danh sách quy ước công khai của API, miễn có bảng mã, giới hạn và quy tắc tương thích rõ. Đừng để `kg`, `KG`, `kgs`, `kilogram` và `公斤` cùng xuất hiện không kiểm soát nếu consumer phải đối soát tự động.

Nếu một API buộc chỉ dùng `kg` trong mọi request, vẫn cần **ghi rõ** thay vì tự đoán theo tên trường `weight`. Nếu hỗ trợ nhiều đơn vị, hãy quy định đơn vị chuẩn bên trong, đơn vị được trả về và cách quy đổi.

## 9. Phí theo số đo và sai số làm tròn qua nhiều bước

Một dịch vụ vận chuyển có thể tính **khối lượng quy đổi** từ thể tích và so với khối lượng thực. Ví dụ minh họa (hệ số không phải quy định của mọi hãng):

\[
W_{\mathrm{volumetric}}=\frac{L_{\mathrm{cm}}\times W_{\mathrm{cm}}\times H_{\mathrm{cm}}}{5000}\ \mathrm{kg}
\]

Giả sử kiện hàng dài `40 cm`, rộng `30 cm`, cao `20 cm`:

\[
W_{\mathrm{volumetric}}=\frac{40\times30\times20}{5000}=4.8\ \mathrm{kg}
\]

Nếu khối lượng thực là `3.25 kg`, chính sách giả định chọn **giá trị lớn hơn** là `4.8 kg`. Nếu bảng giá tính theo mỗi `0.5 kg` **làm tròn lên**, khối lượng tính cước có thể là `5.0 kg`. Nhưng điều này phải được ghi rõ: làm tròn lên theo bước 0,5 kg khác làm tròn 2 chữ số thập phân.

Ví dụ schema phản ánh các mốc:

```json
{
  "measuredWeight": { "value": "3.25", "unit": "kg" },
  "volumetricWeight": { "value": "4.8", "unit": "kg" },
  "billableWeight": { "value": "5.0", "unit": "kg" },
  "billableIncrement": { "value": "0.5", "unit": "kg" },
  "calculationPolicyId": "shipping-weight-v2"
}
```

Nếu chỉ trả `weight: 5`, consumer có thể tưởng đó là khối lượng đo thực tế và phát sinh tranh chấp. Vì vậy **tên trường và vai trò nghiệp vụ** quan trọng không kém đơn vị.

### 9.1. Tránh “chuyển đổi qua lại” gây trôi dữ liệu

Giả sử hệ thống A gửi khối lượng bằng pound và hệ thống B lưu theo kg, sau đó B lại gửi kg đã làm tròn cho A. Nếu A dùng con số mới làm nguồn sự thật, qua nhiều vòng có thể gây trôi số.

Nên giữ **giá trị nguồn có thẩm quyền** và chỉ chuyển đổi tại ranh giới cần thiết, có quy tắc xác định. Nếu business flow yêu cầu con số đã chốt, trả cả metadata như `sourceUnit`, `conversionPolicyId` hoặc `measurementPrecision` theo hợp đồng.

## 10. Mô hình tỷ lệ và phần trăm để không nhầm 0.15 với 15

Một API có thể gửi:

```json
{
  "discountRate": "0.15",
  "taxRate": "0.10"
}
```

Hợp đồng cần ghi rõ `rate` là **tỷ lệ thập phân**: `0.15 = 15%`, `0.10 = 10%`. Nếu một hệ thống khác gửi `15` để chỉ 15%, hai bên sẽ sai một hệ số 100.

Các lựa chọn biểu diễn khác:

| Biểu diễn | Ý nghĩa nếu được công bố |
| --- | --- |
| `"0.15"` | Tỷ lệ đơn vị: `15%`. |
| `"15"` kèm `unit: "percent"` | 15 phần trăm. |
| `1500` kèm `unit: "basis_point"` | 1500 basis points = 15%. |

Không có lựa chọn tối ưu cho mọi sản phẩm, nhưng **không trộn lẫn** các cách biểu diễn nếu không có dấu hiệu nhận biết. Phải xác định khoảng hợp lệ: xác suất thường trong `[0,1]`, nhưng mức chiết khấu hoặc tỷ suất tăng trưởng có thể cho phép ngoài khoảng đó tùy nghiệp vụ.

### 10.1. Không dùng mặc định 100% khi trường vắng mặt

Thiếu `discountRate` không đồng nghĩa `0`, `null` không đồng nghĩa “không áp dụng” trong mọi trường hợp. API phải mô tả rõ:
- Trường **không có**: chưa được cung cấp hoặc giữ giá trị cũ?
- Trường `null`: xóa giá trị, không biết hay không áp dụng?
- Trường `"0"`: có một tỷ lệ được xác định bằng không?

Đặc biệt với `PATCH`, sự khác biệt này có thể dẫn tới việc reset giá trị ngoài ý muốn.

## 11. Tỷ giá và phép chia: bảo toàn cặp tiền, chiều và thời điểm

Một tỷ giá không chỉ là một số; nó cần **cặp tiền**, **chiều báo giá**, **nguồn**, **thời điểm có hiệu lực** và **độ chính xác**. Ví dụ:

```json
{
  "fxRate": {
    "baseCurrency": "USD",
    "quoteCurrency": "VND",
    "quotePerBase": "25000.25",
    "effectiveAt": "2026-11-27T00:00:00Z",
    "sourceId": "fx-provider-a",
    "rateId": "fx-20261127-01"
  }
}
```

`quotePerBase: "25000.25"` được định nghĩa là **1 USD = 25000.25 VND**. Nếu muốn VND sang USD, không chỉ đổi nhãn tiền mà phải **đảo chiều phép tính** và quyết định precision/rounding của phép chia.

Ví dụ:

\[
A_{\mathrm{VND}}=A_{\mathrm{USD}}\times R_{\mathrm{VND/USD}}
\]

Các điểm cần chốt:

1. Tỷ giá áp dụng cho lúc đặt hàng, lúc thanh toán hay lúc hoàn tiền?
2. Có phí chuyển đổi, spread hoặc rate buying/selling khác nhau không?
3. Tính trên giá trị chưa làm tròn hay số tiền đã chốt ở tiền nguồn?
4. Làm tròn ở từng dòng hay sau khi cộng tổng?
5. Có lưu `rateId` và snapshot tỷ giá để đối soát về sau không?
6. Nếu tiền tệ không có minor unit theo bảng chuẩn hoặc thanh toán có bước tiền mặt riêng, làm tròn thế nào?

**Không nên dùng tỷ giá “hiện tại” để tái tính một giao dịch đã chốt trong quá khứ** trừ khi nghiệp vụ chủ động yêu cầu điều chỉnh theo một quy tắc công bố.

## 12. Thiết kế hợp đồng HTTP/JSON cho số tiền và số đo

Giả sử nền tảng bán hàng gọi API để tính phí vận chuyển. Hợp đồng giả định nhận **khối lượng**, **kích thước**, **giá trị khai báo** và tiền tệ. Request:

```http
POST /v1/shipping-quotes HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: quote-order-8245-v1

{
  "package": {
    "weight": { "value": "2.500", "unit": "kg" },
    "dimensions": {
      "length": "40.0",
      "width": "30.0",
      "height": "20.0",
      "unit": "cm"
    }
  },
  "declaredValue": {
    "amount": "150.00",
    "currency": "USD"
  },
  "quoteCurrency": "USD"
}
```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-8245-01

{
  "quoteId": "qt_8245",
  "billableWeight": { "value": "5.0", "unit": "kg" },
  "price": {
    "baseFee": { "amount": "8.25", "currency": "USD" },
    "surcharge": { "amount": "0.35", "currency": "USD" },
    "total": { "amount": "8.60", "currency": "USD" }
  },
  "calculationPolicyId": "shipping-price-v3",
  "roundingPolicyId": "money-half-even-v2"
}
```

Các số tiền hoàn toàn **giả định**. Chúng minh họa việc tách từng thành phần và tổng, giữ mã tiền, cung cấp đơn vị của khối lượng tính cước và mã chính sách dùng để truy vết.

### 12.1. Số tiền và số đo có phải dùng một schema không?

Không bắt buộc. Có thể có hai kiểu khái niệm:

- **Money**: `amount`, `currency`; thêm thành phần tính toán và metadata cần thiết.
- **Quantity**: `value`, `unit`; có thể thêm độ phân giải hoặc ngữ nghĩa đo.
  
Một trường `Money` không cho phép tự cộng các đồng tiền khác nhau. Một trường `Quantity` không cho phép cộng `kg` và `m`. Những bất biến này cần được thực thi ở domain layer, không chỉ ở validator JSON.

## 13. Validation dữ liệu: syntax trước, ngữ nghĩa sau

Một schema có thể kiểm tra **dạng** số thập phân, nhưng **tính đúng nghiệp vụ** cần thêm điều kiện.

Ví dụ OpenAPI 3.1/JSON Schema cho một decimal string không dấu `+`, không số mũ, không số 0 đầu (trừ số 0), cho phép dấu âm:

```yaml
type: object
required: [amount, currency]
properties:
  amount:
    type: string
    pattern: '^-?(0|[1-9][0-9]*)(\.[0-9]+)?$'
    maxLength: 40
    description: "Decimal string theo dạng chuẩn; giới hạn scale và range được kiểm tra theo currency và mục đích."
  currency:
    type: string
    pattern: '^[A-Z]{3}$'
    description: "Mã tiền được API hỗ trợ; không phải mọi mã ba chữ cái đều hợp lệ."
additionalProperties: false
```

**Giới hạn của schema này:** pattern chỉ kiểm tra cú pháp, không kiểm tra mã tiền đang được hỗ trợ, precision/scale riêng cho từng đồng tiền, khoảng giá trị hay quan hệ giữa các trường. `-0` có thể khớp regex trên nhưng cần được chuẩn hóa hoặc từ chối theo hợp đồng. Nếu muốn cho số mũ như `1e-3` hoặc dấu `+`, phải công bố quy tắc khác và kiểm thử parser của mọi consumer.

### 13.1. Validation ở từng tầng

| Tầng | Ví dụ kiểm tra | Phản ứng phù hợp |
| --- | --- | --- |
| **Cú pháp JSON** | JSON hỏng, kiểu object/array sai. | `400 Bad Request` khi không thể hiểu request theo hợp đồng. |
| **Dạng decimal string** | `"1,25"`, `"NaN"`, `"Infinity"`, rỗng. | Lỗi validation rõ trường và dạng mong đợi. |
| **Giới hạn số học** | Quá nhiều chữ số, quá lớn, scale không hỗ trợ. | Từ chối hoặc áp quy tắc làm tròn **chỉ khi có thỏa thuận rõ**. |
| **Tiền tệ / đơn vị** | `currency: "ZZZ"` không được hỗ trợ, `unit: "stone"` ngoài tập cho phép. | Lỗi mã tiền/đơn vị, không tự đoán. |
| **Quan hệ nghiệp vụ** | Tổng không khớp các dòng theo policy, hoàn tiền vượt số đã thanh toán. | Lỗi nghiệp vụ/xung đột phù hợp. |
| **Trạng thái / quyền** | Không có quyền sửa số tiền giao dịch đã chốt. | `403`, `409` hoặc phản hồi thích hợp theo loại lỗi. |

Với payload hợp cú pháp nhưng giá trị không hợp lệ về ngữ nghĩa, API có thể chọn `422 Unprocessable Content` nếu phù hợp. Không có ánh xạ duy nhất cho mọi trường hợp; cần mô tả mã lỗi ứng dụng ổn định, vị trí trường và cách consumer khắc phục.

### 13.2. Ví dụ lỗi không chấp nhận số thập phân vượt scale

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://shipping.example.test/problems/decimal-scale",
  "title": "Invalid decimal precision",
  "status": 422,
  "code": "AMOUNT_SCALE_EXCEEDED",
  "errors": [
    {
      "field": "declaredValue.amount",
      "reason": "Giá trị vượt số chữ số thập phân được hợp đồng cho phép."
    }
  ]
}
```

Response là ví dụ của một ứng dụng dùng dạng Problem Details và extension `code`, `errors`; không phải mọi API đều bắt buộc có các trường mở rộng ấy. **Không âm thầm cắt số** khi input chính xác hơn scale cho phép, trừ khi hợp đồng định nghĩa chính xác cách lượng tử hóa.

## 14. Những trường hợp biên bắt buộc tính trước

| Trường hợp | Rủi ro | Hành vi cần chốt |
| --- | --- | --- |
| **`0` hoặc `0.00`** | Không biết đây là miễn phí, dữ liệu thiếu hay giá trị đo không hợp lệ. | Quy tắc riêng cho `price`, `weight`, `refund`. |
| **Số âm** | Có thể hợp lệ cho hoàn tiền/điều chỉnh, sai cho phí phát sinh. | Phạm vi dấu âm và rounding với số âm. |
| **`-0` / `-0.00`** | Các kiểu số/string có thể coi khác về biểu diễn. | Chuẩn hóa hoặc từ chối dạng âm của 0. |
| **Giá trị cực lớn** | Tràn integer, DECIMAL(p,s), mất chữ số trong JavaScript. | Giới hạn digits/range, dùng string khi cần. |
| **Scale quá dài** | Tăng CPU/bộ nhớ hoặc bị DB làm tròn ngầm. | Giới hạn scale và hành vi khi vượt. |
| **Số cực nhỏ** | Làm tròn sớm về 0 làm mất số tiền/khối lượng có ý nghĩa. | Precision trung gian và ngưỡng nghiệp vụ. |
| **Mốc nửa bước** | HALF_UP và HALF_EVEN cho kết quả khác. | Kiểm thử x.005, số âm và giá trị ở hai phía mốc. |
| **Nhiều dòng nhỏ** | Làm tròn từng dòng khác tổng. | Chốt stage, policy phân bổ chênh lệch. |
| **Sai đồng tiền** | Cộng USD và VND như cùng đơn vị. | Từ chối hoặc chuyển đổi với rate được xác định. |
| **Sai đơn vị đo** | Nhầm `g` với `kg`, `cm` với `mm`. | Tên trường, đơn vị và factor được chuẩn hóa. |
| **Thời điểm tỷ giá** | Đối soát giao dịch quá khứ bằng rate mới. | Giữ rateId/snapshot và effective time. |
| **Missing vs null vs zero** | Reset dữ liệu hoặc dùng giá trị mặc định sai. | Định nghĩa rõ cho POST/PUT/PATCH. |
| **NaN / Infinity** | Không phải số tiền/số đo hữu hạn hợp lệ; JSON chuẩn không có literal này. | Từ chối dạng không hữu hạn. |
| **Chuỗi có dấu phân nhóm** | Parse khác theo locale. | Dạng decimal canonical trên wire. |
| **Precision thay đổi giữa phiên bản** | Consumer/DB cũ không nhận được giá trị mới. | Chính sách tương thích, versioning và test. |

### 14.1. Số không có thể mang nghĩa quan trọng

- `shippingFee.amount = "0.00"` có thể nghĩa là miễn phí vận chuyển theo chương trình.
- `refundAmount.amount = "0.00"` có thể nghĩa là yêu cầu hoàn tiền có tổng hoàn bằng 0, cần kiểm tra xem nghiệp vụ có cho phép không.
- `packageWeight.value = "0"` thường không hợp lệ cho kiện hàng vật lý.
- `discountRate = "0"` có thể là mức chiết khấu bằng 0 được người dùng xác nhận.

Một quy tắc validation duy nhất “tất cả các số phải lớn hơn 0” sẽ sai với nhiều trường hợp.

### 14.2. Missing, null và zero trong PATCH

Giả sử tài nguyên có `discountRate = "0.10"`. Nếu PATCH gửi:

```json
{}
```

có thể nghĩa là **không thay đổi**. Nếu gửi:

```json
{ "discountRate": null }
```

có thể nghĩa là **xóa giá trị** hoặc “không áp dụng”, tùy media type và hợp đồng. Nếu gửi:

```json
{ "discountRate": "0" }
```

thường nghĩa là **đặt tỷ lệ bằng 0**. Ví dụ này phụ thuộc ngữ nghĩa PATCH của API; không áp dụng một cách tự động cho mọi định dạng patch.

## 15. Độ tin cậy, đồng thời và đối soát số tiền

Số tiền đúng ở một request chưa đủ khi một giao dịch đi qua nhiều hệ thống. Cần xác định nơi nào là **nguồn có thẩm quyền** đối với tổng tiền đã chốt, tỷ giá, số đo nguồn và trạng thái hoàn/hủy.

### 15.1. Không cho consumer tự tính lại tổng từ quy tắc chưa được chốt

Nếu hệ thống bán hàng và cổng thanh toán cùng tính tổng, cả hai phải dùng chính sách giống nhau: thứ tự chiết khấu/thuế/phí, độ chính xác trung gian, stage và rounding mode. Nếu không, hệ thống thanh toán có thể nhận `100.01` trong khi hệ thống bán hàng cho rằng `100.00`.

Một thiết kế thường hữu ích là provider có thẩm quyền trả **các thành phần đã chốt và tổng đã chốt**, cùng `calculationPolicyId`/`roundingPolicyId`. Consumer có thể đối soát nhưng không nên tự ghi đè tổng bằng một phép tính với chính sách khác.

### 15.2. Idempotency và biểu diễn decimal

Hai payload:

```json
{ "amount": "12.5", "currency": "USD" }
```

```json
{ "amount": "12.50", "currency": "USD" }
```

có thể bằng nhau về giá trị toán học. Nhưng với một API kiểm tra **payload giống hệt** theo idempotency key, việc gửi lại một payload có biểu diễn khác có thể bị từ chối vì không khớp dữ liệu ban đầu. Hợp đồng phải cho biết so sánh trên raw bytes, JSON canonical form hay giá trị decimal đã chuẩn hóa. Không được tự giả định.

### 15.3. Thay đổi chính sách tính toán phải có phiên bản

Nếu API đổi từ làm tròn từng dòng sang làm tròn tổng, hoặc đổi `HALF_UP` sang `HALF_EVEN`, **JSON vẫn có thể y hệt cấu trúc** nhưng số tiền thay đổi. Đây là thay đổi **ngữ nghĩa hợp đồng** cần quản lý phiên bản/chính sách, kế hoạch chuyển đổi consumer và hồ sơ giao dịch cũ.

Có thể ghi các metadata như:

```json
{
  "quoteId": "qt_8245",
  "total": { "amount": "8.60", "currency": "USD" },
  "calculationPolicyId": "shipping-price-v3",
  "roundingPolicyId": "money-half-even-v2",
  "calculatedAt": "2026-11-27T03:00:00Z"
}
```

Không dùng `calculatedAt` thay thế `rateId` hoặc các tham số tính toán khi tỷ giá là yếu tố quyết định. Muốn tái tính và audit, cần biết **đúng input/policy/version** được áp dụng, không chỉ timestamp.

## 16. Hiệu năng và bảo mật khi xử lý số chính xác

Tính toán decimal thường tốn chi phí khác binary floating point. Nhưng trong những nghiệp vụ cần độ chính xác, **tối ưu sai phép tính không phải tối ưu hợp lệ**.

Các điểm cần quan tâm:

- **Giới hạn kích thước payload** và số chữ số của decimal string để tránh yêu cầu xử lý cực lớn.
- **Kiểm tra range** trước khi nhân số lớn, quy đổi đơn vị hoặc tính tổng danh sách dài.
- **Chọn precision ở DB và thư viện** đủ cho dữ liệu đầu vào và kết quả trung gian, không chỉ scale của giá trị chốt.
- **Tránh parse/format nhiều lần** làm mất thông tin hoặc chiếm CPU; thống nhất kiểu decimal ở domain layer.
- **Không ghi dữ liệu thanh toán hoặc thông tin khách hàng nhạy cảm** vào log chỉ để điều tra sai số; dùng ID, currency, policy và sai lệch có kiểm soát.
- **Xác thực/phân quyền** các API định giá, hoàn tiền, đổi tỷ giá; không cho client tự thay tỷ giá hoặc policy chốt tiền nếu không được phép.
- **Phòng chống sửa payload** trên đường truyền qua TLS và các cơ chế xác thực/chữ ký theo hợp đồng nếu có.
- **Kiểm soát cạnh tranh** khi nhiều request cùng tính/ghi trên số dư hay hạn mức, để tránh kết quả đúng về số nhưng sai vì race condition.

Một ID giao dịch cộng với `total` chính xác **không đủ** nếu hai luồng đồng thời cùng chi tiêu một số dư; cần bảo vệ bất biến nghiệp vụ tại nguồn có thẩm quyền, sử dụng transaction/locking/conditional update phù hợp.

## 17. Kiểm thử số thập phân bằng bảng ví dụ chuẩn

Một bộ kiểm thử tốt cần có **giá trị kỳ vọng tính độc lập**, không chỉ so hai hệ thống đều đang dùng cùng một hàm có thể sai.

| Trường hợp | Input | Quy tắc | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Cộng số thập phân | `0.1 + 0.2` | Decimal chính xác | `0.3` |
| HALF_UP tại mốc nửa | `2.345` | Scale 2 | `2.35` |
| HALF_EVEN tại mốc nửa | `2.345` | Scale 2 | `2.34` |
| HALF_EVEN với chữ số giữ là lẻ | `2.355` | Scale 2 | `2.36` |
| DOWN với số âm | `-2.345` | Scale 2 | `-2.34` |
| FLOOR với số âm | `-2.345` | Scale 2 | `-2.35` |
| Nhân rồi HALF_UP | `0.335 × 3` | Scale 2 ở tổng dòng | `1.01` |
| Đơn giá HALF_UP rồi nhân | `0.335 × 3` | Scale 2 ở đơn giá trước | `1.02` |
| Thuế HALF_UP từng dòng | 2 dòng `0.05`, thuế `0.10` | Scale 2 mỗi dòng | `0.02` |
| Thuế HALF_UP trên tổng | 2 dòng `0.05`, thuế `0.10` | Scale 2 sau cộng | `0.01` |
| Quy đổi khối lượng | `2500 g` | `1000 g = 1 kg` | `2.5 kg` |
| Quy đổi VND minh họa | `12.34 USD × 25000.25` | HALF_UP scale 0 | `308503 VND` |

Các kết quả là **phép tính theo quy tắc được nêu trong bảng**, không phải định mức thuế/phí/FX áp dụng thực tế.

### 17.1. Phải kiểm thử cả “vừa dưới, đúng, vừa trên” điểm làm tròn

Ví dụ với bước `0.01`, kiểm thử `1.004`, `1.005`, `1.006`; kiểm thử thêm số âm tương ứng. Với số lượng vật lý, kiểm thử giá trị ngay dưới và ngay trên bước tính cước `0.5 kg`. Không chỉ kiểm thử số đẹp như `1.00` hoặc `2.50`.

### 17.2. Kiểm thử xuyên ngôn ngữ

Nếu backend dùng Java `BigDecimal` nhưng client dùng JavaScript `Number`, phép kiểm thử cần đối chiếu giá trị **trước và sau serialize/parse**. Cũng cần kiểm thử chuỗi integer rất lớn (vượt giới hạn integer chính xác của JavaScript), số có scale cao, số âm và định dạng locale. Thông điệp trong event, webhook và HTTP response phải có cùng ngữ nghĩa trường dù truyền bằng kênh khác.

## 18. Tiêu chí chấp nhận Given–When–Then

### AC-01 — Decimal giữ đúng giá trị trên đường truyền

```gherkin
Given API công bố amount là decimal string theo dạng chuẩn
When consumer gửi amount "0.30" và currency "USD"
Then server parse giá trị bằng decimal chính xác
And không tính toán trên một giá trị binary float bị làm tròn ngoài ý muốn
And các phép đối soát theo giá trị số học cho kết quả đúng theo hợp đồng
```

### AC-02 — Không tự làm tròn input vượt scale

```gherkin
Given declaredValue.amount chỉ cho phép tối đa 2 chữ số thập phân
And hợp đồng quy định từ chối input vượt scale
When client gửi amount "12.345"
Then API trả lỗi validation theo schema đã công bố
And không âm thầm chuyển giá trị thành "12.34" hoặc "12.35"
```

### AC-03 — Làm tròn đúng tại tổng dòng

```gherkin
Given đơn giá là 0.335 USD và số lượng là 3
And chính sách nhân trước, làm tròn tổng dòng HALF_UP tại scale 2
When hệ thống tính lineAmount
Then lineAmount là 1.01 USD
And không lấy 1.02 USD từ việc làm tròn đơn giá trước
```

### AC-04 — Các tiền tệ có đơn vị nhỏ nhất khác nhau

```gherkin
Given API hỗ trợ USD với minorUnitScale 2 và JPY với minorUnitScale 0
When provider chuyển amountMinor "1500" thành số tiền
Then USD được hiểu là 15.00 USD
And JPY được hiểu là 1500 JPY
And consumer không mặc định mọi currency đều có scale 2
```

### AC-05 — Sai đơn vị không được suy đoán

```gherkin
Given endpoint nhận packageWeight có unit thuộc tập đã công bố
When client gửi value "2.5" nhưng thiếu unit
And hợp đồng không có đơn vị mặc định
Then API trả lỗi validation
And không tự đoán "kg" hoặc "g"
```

### AC-06 — Số âm và mốc nửa làm tròn được kiểm soát

```gherkin
Given chính sách sử dụng RoundingMode.HALF_EVEN ở scale 2
When hệ thống làm tròn 2.345 và -2.345
Then kết quả lần lượt là 2.34 và -2.34
And hệ thống không thay đổi mode theo dấu âm
```

### AC-07 — Không cộng số tiền khác currency

```gherkin
Given tổng tiền đơn hàng có currency USD
When consumer yêu cầu cộng trực tiếp một khoản VND vào tổng USD
Then domain layer từ chối phép cộng không hợp lệ
And chỉ cho phép nếu có bước quy đổi theo rate/cặp tiền/chính sách đã chốt
```

### AC-08 — Policy thay đổi nhưng giao dịch cũ đối soát được

```gherkin
Given báo giá cũ được chốt bằng calculationPolicyId shipping-price-v2
And hệ thống hiện đã dùng chính sách shipping-price-v3
When bộ phận vận hành tra cứu giao dịch cũ
Then dữ liệu vẫn chỉ rõ chính sách đã dùng tại thời điểm chốt
And không tự tính lại tổng cũ bằng chính sách mới nếu không có quy trình điều chỉnh
```

### AC-09 — Giá trị lớn không bị làm mất chữ số

```gherkin
Given API cho phép amountMinor là chuỗi số nguyên dài hơn giới hạn số nguyên chính xác của JavaScript
When consumer nhận và gửi lại giá trị đó
Then consumer không chuyển qua Number làm mất chữ số
And API giữ nguyên giá trị hoặc trả lỗi nếu vượt giới hạn nghiệp vụ đã công bố
```

## 19. Bài thực hành: tính tiền cho một đơn hàng đa tiền tệ

**Bối cảnh:** Nền tảng thương mại gửi API tính phí vận chuyển. Đơn hàng gồm nhiều mặt hàng có đơn giá USD, số lượng có thể là số thập phân cho sản phẩm bán theo kg, phí vận chuyển tính theo khối lượng tính cước và khách muốn xem tổng bằng VND. Hệ thống thanh toán cần lưu khoản đã chốt, bộ phận CSKH cần giải thích vì sao tổng dòng và tổng hóa đơn đôi khi khác sau làm tròn.

**Nhiệm vụ:**

1. Đề xuất schema cho `unitPrice`, `quantity`, `lineAmount`, `shippingFee`, `total` và `fxRate`; chỉ rõ đâu là Money, đâu là Quantity.
2. Chốt một quy tắc công bố cho scale của đơn giá trung gian, lineAmount và tổng thanh toán. Giải thích tại sao không được dùng cùng một quy tắc cho mọi đại lượng.
3. Với `unitPrice = 0.335 USD`, `quantity = 3`, tính kết quả theo HALF_UP và HALF_EVEN khi chốt sau phép nhân.
4. Với hai dòng chịu thuế `0.05 USD` và thuế suất 10%, tính cả phương án làm tròn từng dòng và tổng, rồi chọn **một chính sách giả định** để ghi vào hợp đồng.
5. Tính `12.34 USD` sang VND với tỷ giá ví dụ `25000.25 VND/USD` và HALF_UP scale 0; ghi `rateId`, `effectiveAt` trong response.
6. Đề xuất cách trả `roundingAdjustment` hoặc phân bổ phần dư khi tổng các dòng đã hiển thị không khớp tổng đã chốt.
7. Viết bảng validation cho `amount = "-0.00"`, `"NaN"`, `"1,234.50"`, `"0.00001"`, `null` và thiếu trường, theo một hợp đồng bạn chọn.
8. Viết ít nhất ba tiêu chí chấp nhận cho sai đơn vị, sai currency và retry một yêu cầu báo giá với định dạng amount khác nhưng cùng giá trị toán học.

### 19.1. Gợi ý lời giải

Một phương án có thể dùng:

```json
{
  "items": [
    {
      "unitPrice": { "amount": "0.335", "currency": "USD" },
      "quantity": { "value": "3", "unit": "item" },
      "lineAmount": { "amount": "1.01", "currency": "USD" }
    }
  ],
  "summary": {
    "roundingPolicyId": "half-up-line-total-v1",
    "sourceTotal": { "amount": "12.34", "currency": "USD" },
    "settlementTotal": { "amount": "308503", "currency": "VND" },
    "fx": {
      "baseCurrency": "USD",
      "quoteCurrency": "VND",
      "quotePerBase": "25000.25",
      "rateId": "fx-20261127-01"
    }
  }
}
```

**Dữ liệu chỉ để minh họa định dạng**, không phải một hóa đơn có tất cả thành phần khớp nhau: `sourceTotal = 12.34 USD` không được suy ra từ dòng ví dụ `1.01 USD` vì bài tập chưa cung cấp các dòng còn lại. Khi triển khai thực tế, API phải trả **đầy đủ thành phần có thể đối soát** hoặc nêu rõ các phần chưa có để tránh response tự mâu thuẫn.

Gợi ý kết quả tính:

- `0.335 × 3 = 1.005 USD`; HALF_UP scale 2 → `1.01 USD`; HALF_EVEN scale 2 → `1.00 USD`.
- Thuế 10% trên hai dòng `0.05`: HALF_UP từng dòng → `0.02 USD`; cộng thuế chính xác rồi HALF_UP → `0.01 USD`.
- `12.34 × 25000.25 = 308503.085 VND`; HALF_UP scale 0 → `308503 VND`.

Các kết quả chỉ có ý nghĩa khi **thứ tự tính, thời điểm làm tròn, tỷ giá và chính sách đã được xác định**.

## 20. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “JSON number luôn giữ chính xác mọi decimal.” | Client binary float có thể làm sai giá trị. | Chọn decimal string hoặc integer units theo contract. |
| “Dùng `double` rồi format 2 chữ số là đủ.” | Sai số có thể xảy ra trước bước format. | Tính bằng decimal chính xác và chốt theo policy. |
| “Mọi currency đều có 2 chữ số thập phân.” | Sai với nhiều mã tiền và các quy tắc thanh toán khác nhau. | Quản lý currency metadata và chính sách làm tròn. |
| “Đã có rounding mode thì không cần nói bước làm tròn.” | Tổng dòng và tổng hóa đơn lệch nhau. | Công bố **rounding mode + rounding point + increment**. |
| “Làm tròn xuống luôn nghĩa về 0.” | Với số âm, FLOOR và DOWN khác nhau. | Dùng tên mode và định nghĩa toán học rõ. |
| “Giá trị hiển thị là giá trị tính toán có thẩm quyền.” | UI và backend đối soát khác nhau. | Tách giá trị trung gian, đã chốt và cách trình bày. |
| “`2500` chỉ là một số đo, không cần unit.” | Nhầm g và kg hoặc VND và USD. | Dùng Money/Quantity có đơn vị. |
| “Thêm `currency` ở cấp đơn là đủ cho mọi khoản.” | Dòng tiền gốc và khoản FX/hoàn có thể khác currency. | Đặt currency ở đúng trường Money và quy định quan hệ. |
| “Tỷ giá chỉ cần một con số.” | Đổi sai chiều hoặc áp rate sai thời điểm. | Công bố base/quote, effectiveAt, source và rateId. |
| “Scale chính là độ chính xác phép đo.” | Báo giá trị đo với độ tin cậy không có thật. | Phân biệt độ phân giải dữ liệu với độ chính xác đo. |
| “Gửi `null` giống gửi `0`.” | Xóa hoặc ghi sai dữ liệu. | Quy định missing/null/zero cho từng thao tác. |
| “DB tự làm tròn là được.” | Driver/DB có thể chốt khác backend. | Validation và lượng tử hóa có chủ đích trước lưu. |
| “Đổi HALF_UP sang HALF_EVEN không đổi hợp đồng JSON.” | Số tiền khác dù schema giống. | Version chính sách và lưu dấu vết giao dịch cũ. |
| “Idempotency so giá trị số là mặc nhiên.” | `"12.5"` và `"12.50"` có thể bị coi khác payload. | Công bố cách so sánh và canonical hóa. |
| “Cho người dùng gửi tỷ giá nào cũng được.” | Dễ bị thao túng số tiền. | Phân quyền nguồn tỷ giá và dữ liệu có thẩm quyền. |

## 21. Checklist trước khi công bố hợp đồng số liệu

- [ ] Mỗi trường số có ý nghĩa nghiệp vụ, phạm vi và nguồn có thẩm quyền rõ ràng.
- [ ] Tiền tệ dùng Money với giá trị và mã tiền; đại lượng đo dùng Quantity với đơn vị.
- [ ] Đã lựa chọn decimal string, integer units hoặc kiểu số khác theo độ chính xác cần thiết và khả năng consumer.
- [ ] Phân biệt precision, scale, độ phân giải, sai số đo và định dạng UI.
- [ ] Không giả định mọi tiền tệ có scale 2; currency metadata được quản lý đúng phạm vi.
- [ ] Có chính sách rounding mode, rounding point, increment và độ chính xác phép tính trung gian.
- [ ] Quy định cộng tổng dòng, thuế, phí, hoàn tiền, phân bổ phần dư hoặc rounding adjustment.
- [ ] Tỷ giá có base/quote, chiều, nguồn, thời điểm áp dụng, policy và cách đối soát.
- [ ] Đơn vị đo có bảng mã, hệ số/chuyển đổi có offset khi cần và mốc chốt kết quả.
- [ ] Schema mô tả cú pháp, range, length, scale; validation nghiệp vụ kiểm tra bổ sung.
- [ ] Giá trị 0, số âm, `-0`, null, missing và cực trị được định nghĩa rõ.
- [ ] Không chấp nhận NaN/Infinity hoặc định dạng locale ngoài hợp đồng.
- [ ] Có giới hạn đầu vào để tránh tràn số và tiêu tốn tài nguyên tính toán.
- [ ] Kiểm thử các điểm nửa bước làm tròn, số âm, nhiều dòng nhỏ, FX và conversion.
- [ ] Kiểm thử serialize/parse xuyên JavaScript, Java, DB và kênh event/webhook.
- [ ] Response trả thành phần và tổng có thể đối soát, hoặc nêu metadata điều chỉnh.
- [ ] Rounding/calculation policy được version và có khả năng truy vết giao dịch cũ.
- [ ] Phân quyền thao tác giá tiền, hoàn tiền, nguồn tỷ giá và bảo vệ log/dữ liệu nhạy cảm.
- [ ] Khi thay đổi cách chốt số, đã đánh giá ảnh hưởng đến consumer và khả năng tương thích.

**Ghi nhớ:** số thập phân trong API **không chỉ là kiểu `number`**. Một hợp đồng đáng tin cậy phải mô tả **giá trị gì, theo đơn vị nào, giữ chính xác đến đâu, được làm tròn ở bước nào, bằng quy tắc nào, và cách các hệ thống đối soát cùng một kết quả**. Thiết kế rõ Money, Quantity, tỷ giá, validation và chính sách phiên bản giúp tránh sai lệch tích lũy, xử lý đúng các trường hợp biên, đồng thời duy trì bảo mật, độ tin cậy, hiệu năng và khả năng tương thích của hệ thống tích hợp.
