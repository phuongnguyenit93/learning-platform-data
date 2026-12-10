# Kiểm tra độ chính xác số và dung sai với BigDecimal

## Mục tiêu học tập

Trong chương **Triển khai với Java** của dịch vụ **DATA_QUALITY**, người học thực hành đánh giá dữ liệu theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra định dạng. Bài này tập trung vào phép đo **accuracy của giá trị số** khi đối chiếu một nguồn với dữ liệu tham chiếu, đồng thời làm rõ các rủi ro precision/scale/rounding và quyết định chấp nhận sai lệch.

Sau bài, người học có thể:

1. Giải thích tại sao `double`/`float` không thích hợp làm nguồn chân lý cho số tiền cần đối soát chính xác.
2. Tạo `BigDecimal` từ chuỗi thập phân chuẩn, tránh chuyển dữ liệu qua `double` rồi mới tạo `BigDecimal`.
3. Phân biệt `BigDecimal.equals` với `compareTo`, **precision**, **scale**, unscaled value và hiển thị chuẩn.
4. Kiểm tra định dạng, chữ số thập phân, phạm vi, loại tiền và metadata **trước** khi so số.
5. Dùng `setScale(2, RoundingMode.UNNECESSARY)` để xác thực một số có thể biểu diễn chính xác ở hai chữ số lẻ, không âm thầm làm tròn đầu vào lỗi.
6. Tính `signedDelta, absoluteDelta` và dung sai tuyệt đối/tương đối bằng phép tính thập phân chính xác.
7. Dùng chính sách mẫu: **PREVIEW** cho phép \(\max(0.01,|expected|\times 0.001)\) USD, còn **SETTLEMENT** yêu cầu khớp tuyệt đối; hiểu rằng ngưỡng chỉ là dữ liệu mô phỏng.
8. Áp điều kiện so sánh \(\lvert actual-expected\rvert\le tolerance\) **bao gồm ranh giới**, không làm tròn sai lệch trước khi quyết định.
9. Phân biệt **PASS_EXACT**, **PASS_WITHIN_TOLERANCE**, **FAIL_OUTSIDE_TOLERANCE**, trường hợp invalid input, thiếu nguồn đối chiếu và evidence chưa FINAL.
10. Xử lý số âm, số 0, số rất lớn, số nhiều chữ số 0 ở đuôi, NaN, exponent, dấu phẩy thập phân và tiền tệ không cùng đơn vị.
11. Viết chương trình **Java 17 độc lập** và truy vấn **PostgreSQL NUMERIC** sử dụng cùng bộ **40 fixtures** và cùng thứ tự áp quy tắc, có **golden assertions**.
12. Xây metric/runbook/gates, data profiling và kiểm thử ranh giới để không biến tính sai của hệ thống kiểm tra thành dữ liệu đạt chất lượng.

## 1. Vì sao số học là vấn đề dữ liệu chất lượng?

Một giá trị đã parse thành số **chưa chắc chính xác**. Trong dữ liệu tài chính, số lượng hàng hóa, tỷ giá và kết quả tổng hợp, một thay đổi nhỏ có thể làm sai báo cáo, vượt hạn mức hoặc gây lỗi đối soát:

- Một đơn hàng gốc là `100.00 USD` nhưng hệ thống nhận `100.11 USD`.
- Một producer gửi `"1.009"` cho trường amount chỉ được phép có hai chữ số thập phân.
- Hai nguồn cùng ghi `100.00` nhưng đơn vị một bên USD và bên kia EUR.
- Bảng customer/report reference chưa hoàn tất; không có giá trị đối chiếu đúng thời điểm.
- Nhà phát triển tính `0.1 + 0.2` bằng số chấm động nhị phân, rồi thấy `0.30000000000000004`.
- Kỹ sư làm tròn input đến hai chữ số, khiến một lỗi thật `1.009` bị biến thành `1.01` rồi được đánh dấu hợp lệ.

**Quy tắc cốt lõi:** accuracy không chỉ là phép `abs(a-b)`. Nó đòi hỏi **cùng đại lượng, đơn vị, grain, thời điểm và phiên bản nguồn tham chiếu**, sau đó mới áp một chính sách dung sai đã được phê duyệt.

### 1.1. Bốn lớp không được đánh đồng

| Lớp | Câu hỏi | Kết quả |
|---|---|---|
| **Parse/validity** | Chuỗi thập phân có hợp lệ, đúng scale/precision? | VALID hoặc INVALID_DECIMAL/SCALE/RANGE |
| **Reference completeness/finality** | Có snapshot/ledger đúng thời điểm và đã FINAL? | FINAL, PENDING, UNAVAILABLE |
| **Numerical accuracy** | Chênh lệch có nằm trong ngưỡng theo purpose? | EXACT, WITHIN_TOLERANCE, OUTSIDE_TOLERANCE |
| **Publication/risk gate** | Consumer được dùng bản ghi dù chỉ “within tolerance” không? | ALLOW, HOLD, REVIEW theo policy |

Một bản ghi **PASS_WITHIN_TOLERANCE vẫn khác chính xác tuyệt đối**. Không sửa raw value, không ghi lại expected thành actual, không đưa nó vào bảng “hoàn toàn bằng nhau” và không suy tự động được phép công bố cho mọi consumer.

### 1.2. Sáu chiều DATA_QUALITY liên quan thế nào?

| Chiều | Ví dụ khi đối soát số |
|---|---|
| Đầy đủ | Có actual amount? Có expected/source reference? |
| Hợp lệ | Đúng decimal format, precision/scale, currency code? |
| Chính xác | Expected và actual khớp hoặc sai lệch trong ngưỡng có căn cứ? |
| Nhất quán | Cùng currency, unit, sign convention và business status? |
| Duy nhất | Không đếm đôi cùng invoice/payment event/revision? |
| Kịp thời | Source ledger đã FINAL tại cutoff hay chưa; late corrections? |

Ngay cả khi `PASS_EXACT` về số ở một snapshot, không có nghĩa những chiều còn lại đều PASS. Ví dụ một payment duplicate xuất hiện hai lần có thể mỗi dòng amount đúng nhưng tổng thu sai.

## 2. Vấn đề của float/double trong đối soát tiền

### 2.1. Biểu diễn nhị phân không chính xác với nhiều thập phân

IEEE 754 binary floating point không thể biểu diễn chính xác nhiều phân số thập phân như 0,1. Phép tính:

~~~java
double x = 0.1 + 0.2;
System.out.println(x); // thường in: 0.30000000000000004
System.out.println(x == 0.3); // false
~~~

không chứng minh một giao dịch tiền thực tế bị sai 0,00000000000000004 USD; nó chứng minh **cơ chế biểu diễn** đã làm phát sinh một sai biệt biểu diễn khi tính bằng `double`.

Một so sánh ngưỡng dựa trên `double` có thể sai ở **đúng ranh giới tolerance**, nơi chỉ một epsilon rất nhỏ cũng ảnh hưởng trạng thái.

### 2.2. BigDecimal được tạo từ đâu?

~~~java
import java.math.BigDecimal;

BigDecimal good = new BigDecimal("0.1");
BigDecimal alsoGood = BigDecimal.valueOf(0.1);
BigDecimal bad = new BigDecimal(0.1);

System.out.println(good.toPlainString());   // 0.1
System.out.println(alsoGood.toPlainString());// 0.1
System.out.println(bad.toPlainString());    // dài hơn 0.1
~~~

- `new BigDecimal("0.1")` giữ **đúng decimal text**.
- `BigDecimal.valueOf(0.1)` dùng biểu diễn chuỗi của `double` nhận được, nên thường ra 0.1; **không khôi phục** giá trị gốc nếu trước đó đã tính toán/làm tròn sai bằng double.
- `new BigDecimal(0.1)` biểu diễn chính xác giá trị binary `double` đang có, **không** phải decimal 0.1 mong muốn.
- Với nguồn tài chính, ưu tiên đọc **string từ JSON/CSV/SQL DECIMAL**, hoặc integer minor units có schema/version; tránh đi qua float.
- Nếu producer đã gửi sai số dạng double, chuyển nó sang BigDecimal **không thể tự sửa lại provenance**. Cần đối soát với source-of-truth.

### 2.3. BigDecimal không tự bảo đảm dữ liệu chính xác

`BigDecimal` là công cụ số học thập phân. Nó không tự biết:
- USD có thang scale hai decimal trong policy của bài;
- expected ledger còn hiệu lực hay không;
- field `amount` thực chất là discount/rate/quantity;
- dấu âm có hợp đồng refund/reversal đúng hay không;
- dung sai nào được phép cho từng consumer.

Cần contract, parser, policy version, event ID, reference snapshot và quality gates bên ngoài phép toán.

## 3. BigDecimal: unscaled value, scale, precision, equality

### 3.1. Mô hình thập phân chính xác

Một `BigDecimal` biểu diễn:

\[
value=unscaledValue\times10^{-scale}.
\]

Ví dụ:
- `"123.45"` có unscaled=12345, scale=2, precision=5.
- `"123.450"` có unscaled=123450, scale=3, precision=6.
- Hai số đó có **cùng giá trị toán học** nhưng **khác scale**.

Precision là số chữ số có nghĩa trong unscaled representation, **không** phải số chữ số được phép sau dấu phẩy. Trong schema, cần tách:
- `scale` hợp đồng (ví dụ USD amount = 2);
- `integer digit / magnitude range`;
- `precision` storage/database;
- quyền có trailing zeros và leading plus theo lexical grammar.

### 3.2. equals khác compareTo

~~~java
BigDecimal a = new BigDecimal("2.0");
BigDecimal b = new BigDecimal("2.00");

System.out.println(a.equals(b));          // false
System.out.println(a.compareTo(b) == 0);  // true
~~~

`equals` xét cả giá trị và scale; `compareTo` xét thứ tự/giá trị số. Với so sánh accuracy về **numeric value**, dùng `compareTo` hoặc `subtract`, không dùng `equals` để kết luận hai số khác nhau chỉ vì scale.

**Lưu ý Java collections:** `HashSet<BigDecimal>` dùng `equals/hashCode`, trong khi `TreeSet<BigDecimal>` dùng natural ordering/`compareTo`. Hai set có thể đánh giá “duplicate” khác nhau nếu BigDecimal scales chưa được chuẩn hóa. Không dùng trực tiếp BigDecimal làm business key mà không có canonicalization và key contract.

### 3.3. setScale không đồng nghĩa rounding

~~~java
import java.math.RoundingMode;

BigDecimal x = new BigDecimal("2.000");
BigDecimal canonical =
    x.setScale(2, RoundingMode.UNNECESSARY);
System.out.println(canonical.toPlainString()); // 2.00

new BigDecimal("2.005").setScale(
    2, RoundingMode.UNNECESSARY); // throws ArithmeticException
~~~

Khi dùng `UNNECESSARY`:
- `2.000 → 2.00` là **biểu diễn lại không mất thông tin**.
- `2.005` **không thể** thu về hai chữ số lẻ mà vẫn giữ cùng giá trị; phải báo **INVALID_SCALE**.
- Nếu upstream cho phép amount tính toán có nhiều chữ số nhưng chỉ output rounded amount là hợp đồng, hãy dùng **hai field khác nhau** và ghi rõ rounding stage. Không áp chính sách của amount đã ghi sổ lên quantity/FX rate.

### 3.4. stripTrailingZeros và toPlainString

`stripTrailingZeros()` loại các zero thừa, nhưng có thể đưa số sang scale âm và `toString()` dạng khoa học. Với tiền đã normalize về scale=2, lưu/display nhất quán:

~~~java
BigDecimal normalized =
    new BigDecimal("1000.0")
        .setScale(2, RoundingMode.UNNECESSARY);
System.out.println(normalized.toPlainString()); // 1000.00
~~~

Không dùng `toString` và `stripTrailingZeros` tự động làm tiêu chuẩn lexical serialization nếu downstream đòi canonical plain 2 decimals.

## 4. Các loại sai lệch số và định nghĩa dung sai

### 4.1. Signed delta và absolute delta

Với expected \(e\), observed \(a\):

\[
\Delta=a-e,
\qquad
d=|\Delta|.
\]

`signedDelta` giữ hướng thiếu/thừa, dùng cho root-cause. `absoluteDelta` dùng cho so ngưỡng. Không chỉ cộng signed deltas của các records rồi cho qua: một sai lệch +0.11 và một sai lệch −0.11 có thể **triệt tiêu trong tổng** dù cả hai vượt threshold theo từng record.

### 4.2. Dung sai tuyệt đối

Cho ngưỡng \(T_\mathrm{abs}\ge0\):

\[
d\le T_{\mathrm{abs}}.
\]

Ví dụ \(T_\mathrm{abs}=0.01\) USD:
- e=0.00, a=0.01 → d=0.01, đạt ranh giới.
- e=0.00, a=0.02 → d=0.02, vượt.
- e=1000.00, a=1000.50 → d=0.50, vượt ngưỡng tuyệt đối dù tỷ lệ chỉ 0.05%.

Absolute tolerance dễ hiểu theo đơn vị, bảo vệ trường hợp expected gần 0; nhưng có thể quá nghiêm cho phép đo có độ lớn thay đổi rất rộng.

### 4.3. Dung sai tương đối

Cho tỷ lệ \(r\ge0\), có thể đặt:

\[
T_{\mathrm{rel}}=r\,|e|.
\]

Ví dụ \(r=0.001=0.1\%\):
- e=100.00 → Trel=0.10 USD.
- e=1000.00 → Trel=1.00 USD.
- e=−100.00 → Trel=0.10 USD vì dùng \(|e|\).
- e=0 → Trel=0, không được chia cho expected=0 để báo percentage error.

**Không** lấy `absDelta/expected` trực tiếp làm ngưỡng so sánh: dấu âm hoặc 0 có thể tạo sai semantics/ZeroDivision; dùng nhân \(|expected|\) và so trực tiếp BigDecimal để không cần divide/round trước quyết định.

### 4.4. Dung sai kết hợp và các biến thể

Có nhiều cách thiết kế policy:

- **ANY / max threshold:** \(d\le\max(T_\mathrm{abs},r|e|)\). Đây là chính sách **thoáng hơn**, cho phép đạt nếu đạt ít nhất một ngưỡng.
- **ALL / min threshold:** \(d\le\min(T_\mathrm{abs},r|e|)\). Chặt hơn; với expected=0 và r>0, ngưỡng trở thành0.
- **Hai ràng buộc độc lập** cũng tương đương ALL khi cùng d, nhưng cần giải thích ngưỡng 0 rõ.
- **Exact:** \(d=0\), không có dung sai.
- **Asymmetric:** excess/shortage có ngưỡng khác nhau nếu nghiệp vụ quy định.
- **Unit-specific:** tolerance cho số lượng, tỷ giá, nhiệt độ hay tiền có **đơn vị khác nhau**, không được dùng chung tùy tiện.

Trong bài này chọn max-threshold cho mục đích **PREVIEW** nhằm minh họa ranh giới; nó **không là khuyến nghị chính sách cho giao dịch thanh toán thật**. **SETTLEMENT** sử dụng strict exact để minh họa hard gate.

### 4.5. So sánh ranh giới inclusive

Khi ngưỡng là0.10:
- d=0.10 → `compareTo(tolerance)<=0`, **PASS_WITHIN_TOLERANCE**.
- d=0.11 → **FAIL_OUTSIDE_TOLERANCE**.

Không dùng tolerance sau khi `setScale(2, HALF_UP)` để quyết định, vì Trel có thể mang 3, 4 hoặc nhiều chữ số có nghĩa. Ví dụ e=15.00, r=0.001 → Trel=0.015; nếu làm tròn thành0.02 trước khi so, ta có thể chấp nhận d=0.02 dù **d > 0.015**. Chính sách phải so **ngưỡng chưa làm tròn**, và chỉ làm tròn các trường hiển thị nếu cần.

## 5. Chính sách minh họa và ranh giới trách nhiệm

### 5.1. Policy version và thông số

| Purpose | Currency | Contract scale | Absolute tolerance | Relative rate | Cách kết hợp | Business gate |
|---|---|---:|---:|---:|---|---|
| **PREVIEW** | USD | 2 | 0.01 USD | 0.001 = 0.1% | max(abs, relative) | Chỉ tham khảo trong bài |
| **SETTLEMENT** | USD | 2 | 0.00 USD | 0 | exact | Không miễn tiền chênh |

- Phiên bản fixture: `dq-numeric-policy-v1`, mọi quyết định phải gắn version.
- Hợp đồng số lượng chính: số tiền USD hữu hạn, độ lớn tuyệt đối **nhỏ hơn 10^18 USD**, có thể biểu diễn **chính xác** ở scale=2.
- Raw field có lexical grammar ASCII decimal không group separators, dấu `+`/`-` tùy chọn, một số 0 đứng đầu duy nhất, dấu chấm nếu có thì theo sau ít nhất một chữ số.
- Có thể chấp nhận trailing zeros hơn hai chữ số **chỉ khi chuẩn hóa không làm tròn**, ví dụ `2.000`; `1.009` không hợp lệ.
- Các purpose/currency không được khai báo phải trả **UNSUPPORTED_CURRENCY/PURPOSE_UNKNOWN**, không tự áp USD PREVIEW cho VND/EUR.
- USD/VND currency code là **đơn vị**, không chỉ là nhãn. Nếu có FX phải có reference rate as-of, rounding stage và được duyệt; bài không tự quy đổi.
- `evidence_state` chỉ chấp nhận FINAL để kết luận số học, PENDING/ERROR/UNKNOWN chưa thể coi PASS.

### 5.2. Thứ tự quyết định fail-closed

Với mỗi bản ghi:
1. Nếu evidence không FINAL → **EVIDENCE_NOT_FINAL**.
2. Nếu actual missing (NULL) → **MISSING_OBSERVED**.
3. Nếu expected currency khác observed currency → **CURRENCY_MISMATCH**.
4. Nếu currency không được policy hỗ trợ → **UNSUPPORTED_CURRENCY**.
5. Nếu purpose không có policy → **PURPOSE_UNKNOWN**.
6. Kiểm expected: missing, lexical invalid, invalid scale, out-of-range → **REFERENCE_...** tương ứng.
7. Kiểm observed: lexical invalid, invalid scale, out-of-range → **OBSERVED_...** tương ứng.
8. Tính signed/absolute delta và tolerance **không làm tròn**, rồi:
   - d=0 → **PASS_EXACT**;
   - 0<d≤T → **PASS_WITHIN_TOLERANCE**;
   - d>T → **FAIL_OUTSIDE_TOLERANCE**.

Đây là **priority of reason** để mỗi record có một disposition chính. Production có thể lưu **nhiều lỗi đồng thời** trong evidence ledger (ví dụ currency mismatch và thiếu reference) nhưng một output decision phải ổn định, có rule version và không dùng các lỗi khác để tự cho PASS.

### 5.3. Evidence và quyền quyết định

Một source cần có: `event_id, revision, reference_id, source_snapshot_id, reference_snapshot_id, currency, unit, business status, event time/cutoff, policy_version` và checksum/manifest. Nếu nguồn reference chưa FINAL hoặc reference timestamp không tương thích, numeric equality có thể là **đúng với snapshot sai**, nên không đủ để cho dùng dữ liệu.

Hard gate cho SETTLEMENT là **không cho sai lệch** trong fixture. Không có ý nói mọi giao dịch thực tế đều bắt buộc bằng nhau ngay khi vẫn đang pending payment; business contract quyết định kỳ hạn, trạng thái và phạm vi so sánh.

## 6. Parser thập phân an toàn và ranh giới lexical

### 6.1. Đọc từ string chuẩn, không “cố đoán” theo Locale

Một số nguồn dùng:
- `1,234.56` theo kiểu tiếng Anh;
- `1.234,56` ở một số Locale châu Âu;
- `1 234,56` hoặc space grouping;
- `1.23456E+3` dạng số khoa học.

Không tự thay dấu phẩy/dấu chấm trước khi kiểm currency/source contract. Input khác locale phải được **chuẩn hóa ở một bước riêng có source metadata và audit**; parser học tập này nhận chính xác dạng plain ASCII với dấu chấm.

Regex:

~~~text
^[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$
~~~

- Có thể có dấu `+` hoặc `-`.
- Phần nguyên bắt đầu bằng 0 **chỉ khi bằng 0**, không cho `05.00`.
- `0`, `0.00`, `-0.00`, `+5.00` hợp lệ.
- `NaN`, `Infinity`, `2e0`, `20,01`, whitespace hoặc chuỗi rỗng **không hợp lệ**.
- Giới hạn raw length tối đa **48 ký tự** trong demo để tránh parse một chuỗi số không giới hạn do input độc hại.
- Regex dùng **ASCII [0-9]** và dấu chấm, không thay decimal separator theo cấu hình hệ điều hành.

### 6.2. Kiểm scale bằng phép biến đổi không mất dữ liệu

Quy trình:
1. Kiểm lexical grammar.
2. Parse thành `BigDecimal` từ raw string.
3. `setScale(2, UNNECESSARY)`: nếu cần rounding để giữ đúng giá trị → INVALID_SCALE.
4. Kiểm `abs(value) < 1000000000000000000`; nếu vượt → OUT_OF_RANGE.
5. Chỉ khi các bước đều đạt mới dùng vào phép đối soát.

Không cho `BigDecimal("1.009").setScale(2, HALF_UP)` chạy ngầm ở bước validation. Nếu business muốn chấp nhận rounding, phải có **rule tính toán riêng** với `RoundingMode` được phiên bản hóa và lưu cả raw/calculated/rounded values.

### 6.3. NaN/Infinity, SQL NUMERIC và JSON

- Java `BigDecimal` không biểu diễn NaN/Infinity như `Double`; parser chuỗi nên trả INVALID_DECIMAL.
- PostgreSQL `NUMERIC` có những biểu diễn đặc biệt tùy chức năng/version; kiểm lexical **trước khi cast** để demo không nhận `NaN`.
- JSON numbers có thể bị deserializer tự ép sang double gây mất precision; cấu hình parser dùng decimal text/BigDecimal node hoặc nguồn integer minor units.
- Missing field (NULL) khác chuỗi `"null"`, chuỗi rỗng và dấu cách.
- Lưu giá trị gốc đã được mã hóa/ẩn thông tin đúng policy, kèm reason và provenance; không sửa raw để phù hợp với parser.

## 7. Quy tắc tính chênh lệch với BigDecimal

### 7.1. Công thức hoàn chỉnh

Với expected e, observed a, purpose PREVIEW:

\[
T(e)=\max(0.01,0.001\times|e|).
\]

\[
\Delta=a-e,\quad d=|\Delta|.
\]

Kết luận:
- `d==0` theo giá trị số: PASS_EXACT;
- `0<d<=T`: PASS_WITHIN_TOLERANCE;
- `d>T`: FAIL_OUTSIDE_TOLERANCE.

SETTLEMENT có T=0, mọi d>0 là FAIL_OUTSIDE_TOLERANCE.

Trong Java:

~~~java
BigDecimal expected = new BigDecimal("100.00");
BigDecimal actual = new BigDecimal("100.10");

BigDecimal absoluteDelta =
    actual.subtract(expected).abs();
BigDecimal tolerance =
    new BigDecimal("0.01").max(
        expected.abs().multiply(new BigDecimal("0.001"))
    );

boolean within = absoluteDelta.compareTo(tolerance) <= 0;
// true: 0.10 <= 0.10, không làm tròn.
~~~

### 7.2. Khi expected bằng 0

Với e=0:
- Relative threshold r×|e|=0.
- Kết hợp max cho PREVIEW tạo tolerance0.01.
- Không tính `absDelta.divide(absExpected)` vì chia cho0.
- Report `relative_error=NOT_APPLICABLE`, có absolute delta và policy.
- Nếu business tuyệt đối không cho chênh khi e=0 thì phải chọn policy khác; **đừng dùng cùng PREVIEW sample policy**.

### 7.3. Khi expected âm

Dùng `abs(expected)` cho relative threshold. Với e=−100, actual=−100.10 → d=0.10 và T=0.10. Nếu quên abs ở mẫu số, relative tolerance âm gây quyết định vô nghĩa.

Trong báo cáo vẫn giữ `signedDelta =−0.10` để biết actual thấp hơn expected; `absoluteDelta =0.10` để so ngưỡng. Hai record có signed deltas +0.11 và −0.11 có net=0 nhưng mỗi record đều FAIL trong policy PREVIEW e=100.

### 7.4. So trước, format sau

Không làm:

~~~java
// Anti-pattern: thay đổi ngưỡng trước khi so.
BigDecimal allowed = expected.abs()
    .multiply(new BigDecimal("0.001"))
    .setScale(2, java.math.RoundingMode.HALF_UP);
~~~

Nếu Trel=0.015, làm tròn HALF_UP thành0.02 sẽ **mở rộng ngưỡng** không được phê duyệt. Cách đúng: so raw `BigDecimal`; chỉ làm tròn để display metric với nhãn “rounded view”, giữ trị gốc/audit.

## 8. RoundingMode và MathContext: dùng có chủ đích

### 8.1. HALF_UP, HALF_EVEN và UNNECESSARY

| Input | Lệnh `setScale(2, mode)` | Kết quả |
|---|---|---|
| 2.005 | HALF_UP | 2.01 |
| 2.005 | HALF_EVEN | 2.00 |
| 2.015 | HALF_EVEN | 2.02 |
| −2.005 | HALF_UP | −2.01 |
| −2.005 | HALF_EVEN | −2.00 |
| 2.000 | UNNECESSARY | 2.00 |
| 2.005 | UNNECESSARY | **ArithmeticException** |

Các giá trị trên dùng BigDecimal khởi tạo từ chuỗi. HALF_EVEN dùng quy tắc ties-to-even ở vị trí chữ số cuối được giữ; HALF_UP làm tròn half away from zero. Không có một `RoundingMode` đúng cho mọi business; nó phải được định nghĩa ở **bước tính tiền thuế/chiết khấu/FX** với owner và audit.

### 8.2. Rounding mỗi dòng khác rounding tổng

Hai kết quả thuế chưa làm tròn đều bằng0.005 USD:

- Rounding HALF_UP **mỗi dòng**: 0.01+0.01=**0.02**.
- Cộng trước: 0.005+0.005=0.010, rounding HALF_UP **tổng**: **0.01**.

Đây không phải bug của BigDecimal; là **hai business rules khác nhau**. Khi đối chiếu, phải biết expected được tính theo line-level hay invoice-level. Không dùng tolerance để “che” sự bất đồng do stage rounding khác hợp đồng.

### 8.3. MathContext precision không phải scale

`MathContext(precision,RoundingMode)` giới hạn **số chữ số có nghĩa trong các phép toán**, còn `setScale` đặt số chữ số sau dấu chấm. Không dùng một `MathContext(2)` cho mọi phép trừ nếu muốn đối soát số tiền có độ lớn lớn: nó có thể làm tròn cả phần nguyên, khiến delta sai.

Trong bài:
- `add/subtract/abs/multiply/max/compareTo` dùng BigDecimal **không cấp MathContext**, để giữ kết quả chính xác cho giá trị hữu hạn.
- Chỉ khi tính **tỷ lệ để hiển thị** (có chia) mới chọn scale/RoundingMode rõ, và tỷ lệ hiển thị **không** dùng để quyết định PASS.
- Không dùng `doubleValue()` hoặc `longValue()` để tính số tiền nếu ngoài phạm vi; `longValueExact()` chỉ dành cho minor-unit conversion sau khi đã kiểm range/scale.

## 9. Bộ dữ liệu vàng: 40 trường hợp minh họa

### 9.1. Định nghĩa bảng và những gì **không** có trong fixture

40 bản ghi `T01..T40` là **synthetic reconciliation candidates**, mỗi bản có:
- ID riêng, expected_text, observed_text;
- expected/observed currency;
- purpose PREVIEW/SETTLEMENT/UNKNOWN;
- evidence_state FINAL/PENDING;
- expected disposition.

Không có PII, tên khách hàng hoặc số thẻ. Fixture là phép đo **accuracy/validity của số**, không kiểm expected invoice key coverage hay uniqueness cross-dataset; các chiều không có dữ liệu tương ứng **NOT_ASSESSED**, không tự cho PASS.

Trong policy học tập:
- Chỉ hỗ trợ **USD** với scale=2.
- Mọi bản FINAL và đã chuẩn hóa đúng mới được so d.
- Giá trị magnitude hợp lệ phải nhỏ hơn \(10^{18}\) USD; không tự cast sang `double`/SQL fixed precision khiến tràn.
- Không có FX, capture/refund timestamps, source ledger revisions hay unit conversions thật: production cần bổ sung đầy đủ.

### 9.2. Golden fixture T01–T40

| ID | Expected text | Observed text | Currency ref/obs | Purpose | Evidence | Disposition đúng |
|---|---|---|---|---|---|---|
| T01 | `100.00` | `100.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T02 | `100.00` | `100.10` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T03 | `100.00` | `100.11` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T04 | `10.00` | `10.01` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T05 | `10.00` | `9.98` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T06 | `0.00` | `0.01` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T07 | `0.00` | `0.02` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T08 | `-100.00` | `-100.10` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T09 | `-100.00` | `-99.89` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T10 | `1000.00` | `1001.00` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T11 | `1000.00` | `1001.01` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T12 | `1.00` | `1.009` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_SCALE` |
| T13 | `20.00` | `NaN` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T14 | `30.00` | `NULL` | USD/USD | PREVIEW | FINAL | `MISSING_OBSERVED` |
| T15 | `40.00` | `40.00` | USD/EUR | PREVIEW | FINAL | `CURRENCY_MISMATCH` |
| T16 | `50.00` | `50.00` | USD/USD | PREVIEW | PENDING | `EVIDENCE_NOT_FINAL` |
| T17 | `10.00` | `10.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T18 | `0.00` | `-0.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T19 | `2.00` | `2.000` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T20 | `20.00` | `20,01` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T21 | `12.34` | `12.340` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T22 | `100.00` | `100.01` | USD/USD | SETTLEMENT | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T23 | `100.00` | `100.00` | USD/USD | SETTLEMENT | FINAL | `PASS_EXACT` |
| T24 | `100000000000000000.00` | `100000000000000000.01` | USD/USD | SETTLEMENT | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T25 | `1000000000000000000.00` | `1000000000000000000.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_OUT_OF_RANGE` |
| T26 | `20.00` | `" " (1 dấu cách) | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T27 | `5.00` | `+5.00` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T28 | `5.00` | `05.00` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T29 | `2.00` | `2e0` | USD/USD | PREVIEW | FINAL | `OBSERVED_INVALID_DECIMAL` |
| T30 | `2.00` | `2.00` | VND/VND | PREVIEW | FINAL | `UNSUPPORTED_CURRENCY` |
| T31 | `-0.10` | `-0.00` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T32 | `4.00` | `4.0000000000` | USD/USD | PREVIEW | FINAL | `PASS_EXACT` |
| T33 | `0.001` | `0.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_INVALID_SCALE` |
| T34 | `300.00` | `299.70` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T35 | `300.00` | `299.69` | USD/USD | PREVIEW | FINAL | `FAIL_OUTSIDE_TOLERANCE` |
| T36 | `100.00` | `99.90` | USD/USD | PREVIEW | FINAL | `PASS_WITHIN_TOLERANCE` |
| T37 | `NULL` | `10.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_MISSING` |
| T38 | `abc` | `10.00` | USD/USD | PREVIEW | FINAL | `REFERENCE_INVALID_DECIMAL` |
| T39 | `5.00` | `1000000000000000000.00` | USD/USD | PREVIEW | FINAL | `OBSERVED_OUT_OF_RANGE` |
| T40 | `1.00` | `1.00` | USD/USD | UNKNOWN | FINAL | `PURPOSE_UNKNOWN` |

Một số nhóm:
- **T01/T17/T18/T19/T21/T23/T27/T32:** PASS_EXACT, gồm negative zero, plus sign và trailing zero scale.
- **T02/T04/T06/T08/T10/T34/T36:** PASS_WITHIN_TOLERANCE đúng tại ranh giới.
- **T03/T05/T07/T09/T11/T22/T24/T31/T35:** FAIL_OUTSIDE_TOLERANCE.
- **T12/T13/T14/T15/T16/T20/T25/T26/T28/T29/T30/T33/T37/T38/T39/T40:** lỗi tiền đề hoặc chưa thể đánh giá; không gộp thành “value mismatch”.

### 9.3. Kết quả vàng theo ba nhóm quyết định

| Nhóm | Số record | Phân loại |
|---|---:|---|
| **PASS_EXACT** | **8** | So số bằng nhau chính xác |
| **PASS_WITHIN_TOLERANCE** | **7** | Không bằng nhưng nằm trong policy PREVIEW |
| **FAIL_OUTSIDE_TOLERANCE** | **9** | Chênh lệch vượt ngưỡng tương ứng |
| **Còn lại** | **16** | Invalid input, missing, mismatch currency, unsupported policy, PENDING/invalid reference |
| **Tổng** | **40** | 24 record so sánh số được, 16 không đủ điều kiện |

Kết quả **15/40 accepted** là số records được policy mẫu chấp nhận, **không** là “accuracy của toàn data product” hay 100% coverage. Nếu tính pass rate **chỉ trên comparable records** thì 15/24=**62,5%**, nhưng phải báo đồng thời **comparable coverage=24/40=60%**; không bỏ 16 records không đánh giá khỏi dashboard.

### 9.4. Chi tiết điểm ranh giới dễ sai

| Case | e | a | d | T | Expected |
|---|---:|---:|---:|---:|---|
| T02 | 100.00 | 100.10 | 0.10 | 0.10 | WITHIN |
| T03 | 100.00 | 100.11 | 0.11 | 0.10 | OUTSIDE |
| T04 | 10.00 | 10.01 | 0.01 | 0.01 | WITHIN |
| T06 | 0.00 | 0.01 | 0.01 | 0.01 | WITHIN |
| T07 | 0.00 | 0.02 | 0.02 | 0.01 | OUTSIDE |
| T08 | −100.00 | −100.10 | 0.10 | 0.10 | WITHIN |
| T10 | 1000.00 | 1001.00 | 1.00 | 1.00 | WITHIN |
| T11 | 1000.00 | 1001.01 | 1.01 | 1.00 | OUTSIDE |
| T22 | 100.00 | 100.01 | 0.01 | **0.00** | OUTSIDE (SETTLEMENT) |
| T34 | 300.00 | 299.70 | 0.30 | 0.30 | WITHIN |
| T35 | 300.00 | 299.69 | 0.31 | 0.30 | OUTSIDE |
| T36 | 100.00 | 99.90 | 0.10 | 0.10 | WITHIN |

T24 có expected=100000000000000000.00, observed cao hơn0.01, SETTLEMENT → FAIL, dù relative PREVIEW threshold nếu áp nhầm sẽ rất lớn. Điều này minh họa **chính sách purpose phải được match trước so số**, không đưa mọi kết quả qua “global tolerance”.

## 10. Java 17: bộ kiểm tra không làm tròn trước khi so sánh

### 10.1. Hợp đồng

Class Java 17 bên dưới dùng **đúng 40 fixtures T01–T40** từ bảng 9.2. Nó kiểm lexicon ASCII, scale, range, currency, purpose và evidence finality **theo thứ tự ưu tiên**, rồi mới tính delta và tolerance bằng BigDecimal. Không dùng double, không biến input sai `1.009` thành1.01, không áp PREVIEW cho SETTLEMENT, không gộp trường hợp chưa so sánh được vào OUTSIDE_TOLERANCE.

### 10.2. Mã Java 17 độc lập

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class BigDecimalQualityToleranceDemo {
    static final String POLICY = "dq-numeric-policy-v1";
    static final Pattern DECIMAL = Pattern.compile(
        "^[+-]?(?:0|[1-9][0-9]*)(?:[.][0-9]+)?$");
    static final BigDecimal LIMIT =
        new BigDecimal("1000000000000000000");
    static final BigDecimal ABS_TOL = new BigDecimal("0.01");
    static final BigDecimal REL = new BigDecimal("0.001");

    record CaseRow(
        String id,String expectedText,String observedText,
        String expectedCurrency,String observedCurrency,
        String purpose,String evidence,String golden
    ) {}

    record Parsed(BigDecimal number,String reason) {
        boolean ok() { return reason==null; }
    }

    record Decision(
        String id,String reason,
        BigDecimal expected,BigDecimal observed,
        BigDecimal signedDelta,BigDecimal absDelta,
        BigDecimal tolerance,String policyVersion
    ) {
        boolean comparable() {
            return reason.equals("PASS_EXACT")
                || reason.equals("PASS_WITHIN_TOLERANCE")
                || reason.equals("FAIL_OUTSIDE_TOLERANCE");
        }
        boolean accepted() {
            return reason.equals("PASS_EXACT")
                || reason.equals("PASS_WITHIN_TOLERANCE");
        }
    }

    static void require(boolean yes,String reason) {
        if (!yes) throw new IllegalStateException(reason);
    }

    static Decision notCompared(CaseRow c,String reason) {
        return new Decision(c.id(),reason,null,null,
            null,null,null,POLICY);
    }

    static Parsed parse(String text,boolean reference) {
        String pre=reference?"REFERENCE_":"OBSERVED_";
        if (text==null) {
            return new Parsed(null,reference
                ?"REFERENCE_MISSING":"MISSING_OBSERVED");
        }
        if (text.length()>48
            || !DECIMAL.matcher(text).matches()) {
            return new Parsed(null,pre+"INVALID_DECIMAL");
        }
        final BigDecimal raw;
        try {
            raw=new BigDecimal(text);
        } catch (NumberFormatException ex) {
            return new Parsed(null,pre+"INVALID_DECIMAL");
        }
        final BigDecimal canonical;
        try {
            canonical=raw.setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException ex) {
            return new Parsed(null,pre+"INVALID_SCALE");
        }
        if (canonical.abs().compareTo(LIMIT)>=0) {
            return new Parsed(null,pre+"OUT_OF_RANGE");
        }
        return new Parsed(canonical,null);
    }

    static BigDecimal allowed(
        String purpose,BigDecimal expected
    ) {
        if (purpose.equals("SETTLEMENT")) {
            return BigDecimal.ZERO;
        }
        if (purpose.equals("PREVIEW")) {
            return ABS_TOL.max(expected.abs().multiply(REL));
        }
        throw new IllegalArgumentException(
            "Unknown tolerance policy");
    }

    static Decision decide(CaseRow c) {
        if (!"FINAL".equals(c.evidence())) {
            return notCompared(c,"EVIDENCE_NOT_FINAL");
        }
        if (c.observedText()==null) {
            return notCompared(c,"MISSING_OBSERVED");
        }
        if (!Objects.equals(
            c.expectedCurrency(),c.observedCurrency())) {
            return notCompared(c,"CURRENCY_MISMATCH");
        }
        if (!"USD".equals(c.expectedCurrency())) {
            return notCompared(c,"UNSUPPORTED_CURRENCY");
        }
        if (!"PREVIEW".equals(c.purpose())
            && !"SETTLEMENT".equals(c.purpose())) {
            return notCompared(c,"PURPOSE_UNKNOWN");
        }
        Parsed exp=parse(c.expectedText(),true);
        if (!exp.ok()) return notCompared(c,exp.reason());
        Parsed obs=parse(c.observedText(),false);
        if (!obs.ok()) return notCompared(c,obs.reason());

        BigDecimal signed=obs.number().subtract(exp.number());
        BigDecimal absolute=signed.abs();
        BigDecimal tol=allowed(c.purpose(),exp.number());
        String reason;
        if (absolute.compareTo(BigDecimal.ZERO)==0) {
            reason="PASS_EXACT";
        } else if (absolute.compareTo(tol)<=0) {
            reason="PASS_WITHIN_TOLERANCE";
        } else {
            reason="FAIL_OUTSIDE_TOLERANCE";
        }
        return new Decision(
            c.id(),reason,exp.number(),obs.number(),
            signed,absolute,tol,POLICY);
    }

    static List<CaseRow> fixtures() {
        return List.of(
            new CaseRow("T01","100.00","100.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T02","100.00","100.10","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T03","100.00","100.11","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T04","10.00","10.01","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T05","10.00","9.98","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T06","0.00","0.01","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T07","0.00","0.02","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T08","-100.00","-100.10","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T09","-100.00","-99.89","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T10","1000.00","1001.00","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T11","1000.00","1001.01","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T12","1.00","1.009","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_SCALE"),
            new CaseRow("T13","20.00","NaN","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T14","30.00",null,"USD","USD","PREVIEW","FINAL","MISSING_OBSERVED"),
            new CaseRow("T15","40.00","40.00","USD","EUR","PREVIEW","FINAL","CURRENCY_MISMATCH"),
            new CaseRow("T16","50.00","50.00","USD","USD","PREVIEW","PENDING","EVIDENCE_NOT_FINAL"),
            new CaseRow("T17","10.00","10.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T18","0.00","-0.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T19","2.00","2.000","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T20","20.00","20,01","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T21","12.34","12.340","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T22","100.00","100.01","USD","USD","SETTLEMENT","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T23","100.00","100.00","USD","USD","SETTLEMENT","FINAL","PASS_EXACT"),
            new CaseRow("T24","100000000000000000.00","100000000000000000.01","USD","USD","SETTLEMENT","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T25","1000000000000000000.00","1000000000000000000.00","USD","USD","PREVIEW","FINAL","REFERENCE_OUT_OF_RANGE"),
            new CaseRow("T26","20.00"," ","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T27","5.00","+5.00","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T28","5.00","05.00","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T29","2.00","2e0","USD","USD","PREVIEW","FINAL","OBSERVED_INVALID_DECIMAL"),
            new CaseRow("T30","2.00","2.00","VND","VND","PREVIEW","FINAL","UNSUPPORTED_CURRENCY"),
            new CaseRow("T31","-0.10","-0.00","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T32","4.00","4.0000000000","USD","USD","PREVIEW","FINAL","PASS_EXACT"),
            new CaseRow("T33","0.001","0.00","USD","USD","PREVIEW","FINAL","REFERENCE_INVALID_SCALE"),
            new CaseRow("T34","300.00","299.70","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T35","300.00","299.69","USD","USD","PREVIEW","FINAL","FAIL_OUTSIDE_TOLERANCE"),
            new CaseRow("T36","100.00","99.90","USD","USD","PREVIEW","FINAL","PASS_WITHIN_TOLERANCE"),
            new CaseRow("T37",null,"10.00","USD","USD","PREVIEW","FINAL","REFERENCE_MISSING"),
            new CaseRow("T38","abc","10.00","USD","USD","PREVIEW","FINAL","REFERENCE_INVALID_DECIMAL"),
            new CaseRow("T39","5.00","1000000000000000000.00","USD","USD","PREVIEW","FINAL","OBSERVED_OUT_OF_RANGE"),
            new CaseRow("T40","1.00","1.00","USD","USD","UNKNOWN","FINAL","PURPOSE_UNKNOWN")
        );
    }

    static void equalsNumber(
        BigDecimal actual,String expected,String check
    ) {
        require(actual!=null
            && actual.compareTo(new BigDecimal(expected))==0,
            check+": "+actual);
    }

    static Decision find(List<Decision> rows,String id) {
        return rows.stream()
            .filter(d -> d.id().equals(id))
            .findFirst().orElseThrow();
    }

    static void extraProperties(List<Decision> rows) {
        BigDecimal a=new BigDecimal("2.0");
        BigDecimal b=new BigDecimal("2.00");
        require(!a.equals(b) && a.compareTo(b)==0,
            "equals vs compareTo");

        require(new BigDecimal(0.1).compareTo(
            new BigDecimal("0.1"))!=0,
            "double constructor does not mean decimal 0.1");
        require(BigDecimal.valueOf(0.1).compareTo(
            new BigDecimal("0.1"))==0,
            "valueOf uses double string representation");

        equalsNumber(new BigDecimal("0.1")
            .add(new BigDecimal("0.2")),"0.3",
            "Exact decimal arithmetic");
        equalsNumber(parse("2.000",false).number(),
            "2.00","Exact scale reduction");
        require("OBSERVED_INVALID_SCALE".equals(
            parse("1.009",false).reason()),
            "Invalid third fractional digit");

        equalsNumber(
            new BigDecimal("2.005").setScale(
                2,RoundingMode.HALF_UP),
            "2.01","HALF_UP");
        equalsNumber(
            new BigDecimal("2.005").setScale(
                2,RoundingMode.HALF_EVEN),
            "2.00","HALF_EVEN");
        equalsNumber(
            new BigDecimal("-2.005").setScale(
                2,RoundingMode.HALF_UP),
            "-2.01","Negative HALF_UP");

        boolean threw=false;
        try {
            new BigDecimal("2.005").setScale(
                2,RoundingMode.UNNECESSARY);
        } catch (ArithmeticException expected) {
            threw=true;
        }
        require(threw,"UNNECESSARY must reject rounding");

        equalsNumber(find(rows,"T02").absDelta(),
            "0.10","T02 boundary");
        equalsNumber(find(rows,"T02").tolerance(),
            "0.10","T02 tolerance");
        equalsNumber(find(rows,"T03").absDelta(),
            "0.11","T03 exceeds");
        equalsNumber(find(rows,"T06").tolerance(),
            "0.01","Zero expected fallback");
        equalsNumber(find(rows,"T08").tolerance(),
            "0.10","Negative expected uses abs");
        equalsNumber(find(rows,"T24").absDelta(),
            "0.01","High precision cents");
        equalsNumber(find(rows,"T24").tolerance(),
            "0","Settlement no tolerance");

        require(!find(rows,"T16").comparable()
            && !find(rows,"T25").comparable(),
            "Invalid evidence/reference is not numeric FAIL");
    }

    static void golden() {
        List<CaseRow> cases=fixtures();
        require(cases.size()==40,"Expected 40 rows");
        Set<String> seen=new HashSet<>();
        List<Decision> results=new ArrayList<>();
        Map<String,Integer> counts=new HashMap<>();
        for (CaseRow c:cases) {
            require(seen.add(c.id()),"Duplicate case");
            Decision d=decide(c);
            require(c.golden().equals(d.reason()),
                "Mismatch "+c.id()+" expected="+c.golden()
                    +" actual="+d.reason());
            require(d.policyVersion().equals(POLICY),
                "Missing policy version");
            counts.merge(d.reason(),1,Integer::sum);
            results.add(d);
        }

        int exact=counts.getOrDefault("PASS_EXACT",0);
        int within=counts.getOrDefault(
            "PASS_WITHIN_TOLERANCE",0);
        int outside=counts.getOrDefault(
            "FAIL_OUTSIDE_TOLERANCE",0);
        int notCompared=cases.size()-exact-within-outside;
        require(exact==8 && within==7
                && outside==9 && notCompared==16,
            "Golden counts 8/7/9/16");
        int accepted=0,comparable=0;
        for (Decision d:results) {
            if (d.accepted()) accepted++;
            if (d.comparable()) comparable++;
        }
        require(accepted==15 && comparable==24,
            "Expected accepted15/comparable24");
        extraProperties(results);

        List<CaseRow> reversed=new ArrayList<>(cases);
        Collections.reverse(reversed);
        for (CaseRow c:reversed) {
            require(decide(c).reason().equals(c.golden()),
                "Order-dependent decision "+c.id());
        }

        System.out.printf(
            "cases=%d exact=%d within=%d outside=%d "
              +"not_comparable=%d%n",
            cases.size(),exact,within,outside,notCompared);
        System.out.printf(
            "accepted=%d comparable=%d coverage=24/40 "
              +"acceptance_among_comparable=15/24%n",
            accepted,comparable);
        System.out.println("Golden assertions PASS");
    }

    public static void main(String[] args) {
        golden();
    }
}
~~~

### 10.3. Output mong đợi

~~~text
cases=40 exact=8 within=7 outside=9 not_comparable=16
accepted=15 comparable=24 coverage=24/40 acceptance_among_comparable=15/24
Golden assertions PASS
~~~

Đây là output **kỳ vọng qua phân tích fixture**, không phải bằng chứng compiler hoặc test suite đã chạy. Người học có thể lưu class thành `BigDecimalQualityToleranceDemo.java` và chạy trên Java 17; production cần bổ sung adapters, ledger, checkpoint và full reference metadata.

### 10.4. Giới hạn

- Java fixture không có Kafka/REST/database, quyền truy cập, source snapshot thực hoặc FX.
- Không kiểm global uniqueness, tính kịp thời và full expected-key coverage; những chiều đó **NOT_ASSESSED**.
- Không dùng PREVIEW trong SETTLEMENT và không cho publish chỉ vì within-tolerance.
- Không rewrite raw input khi parse invalid.
- Nếu scale, currency hay tolerance policy thay đổi, phải tạo policy version mới và re-evaluate.
- Nếu error volume lớn, dùng counters/durable error ledger/bounded diagnostic samples, không giữ mọi lỗi trong List.

## 11. PostgreSQL: bộ dữ liệu cùng giá trị với Java

### 11.1. Hợp đồng

PostgreSQL 14+ được dùng để kiểm tra chéo những gì Java tính. **Các 40 hàng INSERT dưới đây được sinh từ đúng 40 `new CaseRow` trong class Java ở mục 10**, không chọn tập khác. Truy vấn dùng `NUMERIC` với input text strict để tránh lỗi binary floating point; không cast tiền sang `REAL/DOUBLE PRECISION`.

Các bảng và views là **TEMP trong cùng một session**. Không tác động bảng production, không dùng SQL để tự sửa raw records. SQL code minh họa không phải bằng chứng đã chạy trên database.

### 11.2. Dựng fixture table

~~~sql
CREATE TEMP TABLE dq_num_fixture (
    case_id TEXT PRIMARY KEY,
    expected_text TEXT,
    observed_text TEXT,
    expected_currency TEXT NOT NULL,
    observed_currency TEXT NOT NULL,
    purpose TEXT NOT NULL,
    evidence_state TEXT NOT NULL,
    expected_status TEXT NOT NULL
);

INSERT INTO dq_num_fixture (
    case_id,expected_text,observed_text,
    expected_currency,observed_currency,
    purpose,evidence_state,expected_status
)
VALUES
  ('T01', '100.00', '100.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T02', '100.00', '100.10', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T03', '100.00', '100.11', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T04', '10.00', '10.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T05', '10.00', '9.98', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T06', '0.00', '0.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T07', '0.00', '0.02', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T08', '-100.00', '-100.10', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T09', '-100.00', '-99.89', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T10', '1000.00', '1001.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T11', '1000.00', '1001.01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T12', '1.00', '1.009', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_SCALE'),
  ('T13', '20.00', 'NaN', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T14', '30.00', NULL, 'USD', 'USD', 'PREVIEW', 'FINAL', 'MISSING_OBSERVED'),
  ('T15', '40.00', '40.00', 'USD', 'EUR', 'PREVIEW', 'FINAL', 'CURRENCY_MISMATCH'),
  ('T16', '50.00', '50.00', 'USD', 'USD', 'PREVIEW', 'PENDING', 'EVIDENCE_NOT_FINAL'),
  ('T17', '10.00', '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T18', '0.00', '-0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T19', '2.00', '2.000', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T20', '20.00', '20,01', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T21', '12.34', '12.340', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T22', '100.00', '100.01', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T23', '100.00', '100.00', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'PASS_EXACT'),
  ('T24', '100000000000000000.00', '100000000000000000.01', 'USD', 'USD', 'SETTLEMENT', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T25', '1000000000000000000.00', '1000000000000000000.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_OUT_OF_RANGE'),
  ('T26', '20.00', ' ', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T27', '5.00', '+5.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T28', '5.00', '05.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T29', '2.00', '2e0', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_INVALID_DECIMAL'),
  ('T30', '2.00', '2.00', 'VND', 'VND', 'PREVIEW', 'FINAL', 'UNSUPPORTED_CURRENCY'),
  ('T31', '-0.10', '-0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T32', '4.00', '4.0000000000', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_EXACT'),
  ('T33', '0.001', '0.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_INVALID_SCALE'),
  ('T34', '300.00', '299.70', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T35', '300.00', '299.69', 'USD', 'USD', 'PREVIEW', 'FINAL', 'FAIL_OUTSIDE_TOLERANCE'),
  ('T36', '100.00', '99.90', 'USD', 'USD', 'PREVIEW', 'FINAL', 'PASS_WITHIN_TOLERANCE'),
  ('T37', NULL, '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_MISSING'),
  ('T38', 'abc', '10.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'REFERENCE_INVALID_DECIMAL'),
  ('T39', '5.00', '1000000000000000000.00', 'USD', 'USD', 'PREVIEW', 'FINAL', 'OBSERVED_OUT_OF_RANGE'),
  ('T40', '1.00', '1.00', 'USD', 'USD', 'UNKNOWN', 'FINAL', 'PURPOSE_UNKNOWN');
~~~

Không dùng `NUMERIC(20,2)` ở **đầu vào** để kiểm INVALID_SCALE. PostgreSQL có thể làm tròn khi cast một số như1.009 sang fixed-scale DECIMAL trước khi bước kiểm định kịp phát hiện. Hãy giữ raw text, parse strict sang `NUMERIC` không ép scale, **kiểm scale** rồi mới normalize output.

## 12. PostgreSQL: lexical guard và so sánh không mất precision

### 12.1. Parse qua CASE để bảo vệ input invalid

~~~sql
CREATE TEMP VIEW dq_num_lexical AS
SELECT
    f.*,
    (
      f.expected_text IS NOT NULL
      AND char_length(f.expected_text)<=48
      AND f.expected_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS expected_lexically_valid,
    (
      f.observed_text IS NOT NULL
      AND char_length(f.observed_text)<=48
      AND f.observed_text ~
        '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
    ) AS observed_lexically_valid,
    CASE
      WHEN f.expected_text IS NOT NULL
       AND char_length(f.expected_text)<=48
       AND f.expected_text ~
         '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN f.expected_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS expected_numeric,
    CASE
      WHEN f.observed_text IS NOT NULL
       AND char_length(f.observed_text)<=48
       AND f.observed_text ~
         '^[+-]?(0|[1-9][0-9]*)([.][0-9]+)?$'
      THEN f.observed_text::NUMERIC
      ELSE NULL::NUMERIC
    END AS observed_numeric
FROM dq_num_fixture AS f;
~~~

Một `CASE WHEN` có cast trong **nhánh thỏa regex** giúp không gọi parse cho `NaN, 20,01, 2e0, whitespace`. Trên input text từ hệ thống thật, còn cần max payload bytes, trust boundary và locale/source normalization contract.

### 12.2. Tính delta và tolerance chỉ từ NUMERIC

~~~sql
CREATE TEMP VIEW dq_num_scored AS
SELECT
    l.*,
    l.observed_numeric-l.expected_numeric
      AS signed_delta,
    ABS(l.observed_numeric-l.expected_numeric)
      AS abs_delta,
    CASE
      WHEN l.purpose='SETTLEMENT'
        THEN 0::NUMERIC
      WHEN l.purpose='PREVIEW'
        THEN GREATEST(
           0.01::NUMERIC,
           ABS(l.expected_numeric)*0.001::NUMERIC
        )
      ELSE NULL::NUMERIC
    END AS tolerance
FROM dq_num_lexical AS l;
~~~

- `ABS` của expected hỗ trợ số âm.
- PREVIEW theo `GREATEST` là quy tắc **OR/max**, có thể thoáng hơn giới hạn tuyệt đối.
- Không dùng `ROUND(tolerance,2)` trong phép so.
- Không cần `absDelta / expected` để quyết định nên không chia cho 0.
- Chênh lệch vẫn có thể được tính tạm cho input sai scale trong biểu thức SQL, nhưng quyết định dưới đây **chặn lỗi validation trước**. Không export scored delta của record invalid như một metric accuracy được chứng minh.

### 12.3. Trả disposition theo cùng priority với Java

~~~sql
CREATE TEMP VIEW dq_num_decisions AS
SELECT
    s.case_id,
    s.expected_status,
    'dq-numeric-policy-v1'::TEXT AS policy_version,
    s.expected_text,
    s.observed_text,
    s.expected_currency,
    s.observed_currency,
    s.purpose,
    s.evidence_state,
    CASE
      WHEN s.evidence_state<>'FINAL'
        THEN 'EVIDENCE_NOT_FINAL'
      WHEN s.observed_text IS NULL
        THEN 'MISSING_OBSERVED'
      WHEN s.expected_currency
          IS DISTINCT FROM s.observed_currency
        THEN 'CURRENCY_MISMATCH'
      WHEN s.expected_currency<>'USD'
        THEN 'UNSUPPORTED_CURRENCY'
      WHEN s.purpose NOT IN ('PREVIEW','SETTLEMENT')
        THEN 'PURPOSE_UNKNOWN'
      WHEN s.expected_text IS NULL
        THEN 'REFERENCE_MISSING'
      WHEN NOT COALESCE(
          s.expected_lexically_valid,FALSE)
        THEN 'REFERENCE_INVALID_DECIMAL'
      WHEN s.expected_numeric<>
          TRUNC(s.expected_numeric,2)
        THEN 'REFERENCE_INVALID_SCALE'
      WHEN ABS(s.expected_numeric)>=
          1000000000000000000::NUMERIC
        THEN 'REFERENCE_OUT_OF_RANGE'
      WHEN NOT COALESCE(
          s.observed_lexically_valid,FALSE)
        THEN 'OBSERVED_INVALID_DECIMAL'
      WHEN s.observed_numeric<>
          TRUNC(s.observed_numeric,2)
        THEN 'OBSERVED_INVALID_SCALE'
      WHEN ABS(s.observed_numeric)>=
          1000000000000000000::NUMERIC
        THEN 'OBSERVED_OUT_OF_RANGE'
      WHEN s.abs_delta=0
        THEN 'PASS_EXACT'
      WHEN s.abs_delta<=s.tolerance
        THEN 'PASS_WITHIN_TOLERANCE'
      ELSE 'FAIL_OUTSIDE_TOLERANCE'
    END AS actual_status,
    s.signed_delta,
    s.abs_delta,
    s.tolerance
FROM dq_num_scored AS s;
~~~

Lưu ý: độ lớn kiểm trong bài là \(|x|<10^{18}\), không phải giới hạn arbitrary number của PostgreSQL NUMERIC. Đây là **application contract**, áp giống Java. Không để hai runtime dùng độ dài/trần/range khác nhau rồi mong golden parity.

### 12.4. So expected với actual từng case

~~~sql
SELECT
    case_id,
    expected_status,
    actual_status,
    signed_delta,
    abs_delta,
    tolerance
FROM dq_num_decisions
WHERE actual_status IS DISTINCT FROM expected_status
ORDER BY case_id;
~~~

Kỳ vọng **0 rows**. Nếu có sai khác, giữ nguyên golden fixture và xem lại parse grammar, reason precedence, exact range/scale và tolerance; **không** sửa expected_status theo code để làm xanh.

### 12.5. Tổng hợp trạng thái

~~~sql
WITH totals AS (
  SELECT
      COUNT(*) AS cases,
      COUNT(*) FILTER (
        WHERE actual_status='PASS_EXACT'
      ) AS exact,
      COUNT(*) FILTER (
        WHERE actual_status='PASS_WITHIN_TOLERANCE'
      ) AS within_tolerance,
      COUNT(*) FILTER (
        WHERE actual_status='FAIL_OUTSIDE_TOLERANCE'
      ) AS outside_tolerance
  FROM dq_num_decisions
)
SELECT
    cases,
    exact,
    within_tolerance,
    outside_tolerance,
    cases-exact-within_tolerance-outside_tolerance
      AS not_comparable,
    (cases=40 AND exact=8 AND within_tolerance=7
      AND outside_tolerance=9
      AND cases-exact-within_tolerance-outside_tolerance=16
    ) AS golden_pass
FROM totals;
~~~

Kỳ vọng `cases=40, exact=8, within_tolerance=7, outside_tolerance=9, not_comparable=16, golden_pass=TRUE`.

### 12.6. Tính coverage và acceptance đúng mẫu số

~~~sql
WITH c AS (
  SELECT
    COUNT(*) AS total,
    COUNT(*) FILTER (
      WHERE actual_status IN (
        'PASS_EXACT',
        'PASS_WITHIN_TOLERANCE',
        'FAIL_OUTSIDE_TOLERANCE'
      )
    ) AS comparable,
    COUNT(*) FILTER (
      WHERE actual_status IN (
        'PASS_EXACT','PASS_WITHIN_TOLERANCE'
      )
    ) AS accepted
  FROM dq_num_decisions
)
SELECT
    total,comparable,accepted,
    (comparable::NUMERIC/NULLIF(total,0))
      AS comparable_coverage,
    (accepted::NUMERIC/NULLIF(comparable,0))
      AS acceptance_among_comparable
FROM c;
~~~

Kỳ vọng comparable coverage `24/40=0.6` và acceptance among comparable `15/24=0.625`. Nếu denominator=0, trả NULL/NOT_APPLICABLE; không tạo ra 0% hay 100% giả.

## 13. SQL/Java parity: cùng ngữ nghĩa chứ không chỉ cùng tên API

### 13.1. Bảng đối chiếu

| Java 17 | PostgreSQL | Lưu ý |
|---|---|---|
| `new BigDecimal(rawString)` sau regex | `raw_text::NUMERIC` sau regex | Không double/float |
| `setScale(2,UNNECESSARY)` | `x=TRUNC(x,2)` | Kiểm convert exact trước khi cast fixed-scale |
| `abs().compareTo(LIMIT)<0` | `ABS(x)<LIMIT` | Range contract thống nhất |
| `subtract,abs` | `a-e,ABS(a-e)` | Signed và absolute deltas |
| `BigDecimal.max` | `GREATEST(NUMERIC,NUMERIC)` | PREVIEW max-threshold |
| `compareTo(tol)<=0` | `abs_delta<=tolerance` | Inclusive threshold |
| `compareTo(ZERO)==0` | `abs_delta=0` | Equal value, not same lexical text |
| `String.equals currency` / Objects.equals | `IS DISTINCT FROM` | Null semantics cần policy rõ |
| `String.equals("FINAL")` | `evidence_state='FINAL'` | Nếu evidence NULL, SQL cần COALESCE hoặc constraint |
| `String.equals purpose` | `purpose IN (...)` | Unknown purpose không fallback |

Trong demo, `expected_currency, observed_currency, purpose, evidence_state` ở SQL khai báo NOT NULL. Vì vậy `evidence_state<>'FINAL'` đánh đúng khác FINAL. Production với cột metadata nullable phải dùng `IS DISTINCT FROM 'FINAL'` hoặc check constraints phù hợp, tránh SQL UNKNOWN rơi qua các branches.

### 13.2. Vì sao dùng TRUNC để kiểm scale?

Nếu x=1.009:
- `TRUNC(1.009,2)=1.00`;
- x≠TRUNC ⇒ INVALID_SCALE.

Nếu x=2.000:
- `TRUNC(2.000,2)=2.00` về giá trị;
- x=TRUNC ⇒ được chấp nhận, giống Java setScale(2,UNNECESSARY).

**Không** dùng `ROUND(x,2)=...?` để kiểm: round có thể tạo một giá trị khác mà code vô tình coi là hợp lệ. Khi lưu sau validation có thể normalize về numeric scale2, nhưng phải giữ thông tin nguồn/lineage tùy contract.

### 13.3. Những trường hợp test chéo không được bỏ

- T02 và T36: chạm đúng ranh giới 0.10 theo hai hướng.
- T06/T07: reference0, fallback absolute; không chia0.
- T08/T09: negative reference, dùng `abs(expected)`.
- T12 vs T19: extra non-zero digit invalid, extra trailing zeros valid.
- T15/T30: currency mismatch khác currency chưa được hỗ trợ.
- T16: source evidence PENDING, không numeric PASS.
- T22/T24: SETTLEMENT strict even at tiny delta and high magnitude.
- T25/T39: reference vs observed out-of-range.
- T33/T37/T38: lỗi nguồn tham chiếu.
- T14/T26: missing NULL khác một dấu cách.
- T28/T29: leading-zero/exponent lexical invalid theo policy.
- T40: purpose UNKNOWN, không fallback sang PREVIEW.

## 14. Rounding ở nơi tính toán, không ở nơi kiểm tính hợp lệ

### 14.1. Phân biệt raw, computed và booked amount

Ví dụ tính thuế:
- `quantity=3`, `unit_price=2.005`, `raw_total=6.015` có thể là một **giá trị trung gian** hợp lệ nếu contract unit price cho scale3.
- Khi tạo invoice currency amount, policy có thể yêu cầu `raw_total.setScale(2,HALF_EVEN)` hoặc HALF_UP.
- Khi so với ledger, phải so **booked amount đã làm tròn theo đúng stage**.
- Nếu CSV booked_amount được quy định 2 decimal mà chứa6.015, đó là `INVALID_SCALE`, không được tự tạo6.02 rồi tuyên bố input vẫn nguyên bản.

Không sử dụng cùng regex/scale validator cho mọi intermediate rate/quantity. Schema và units định nghĩa precision/scale phù hợp.

### 14.2. Ví dụ per-line vs aggregate rounding

~~~java
BigDecimal line1 = new BigDecimal("0.005");
BigDecimal line2 = new BigDecimal("0.005");

BigDecimal perLine = line1.setScale(
    2,RoundingMode.HALF_UP).add(
    line2.setScale(2,RoundingMode.HALF_UP));

BigDecimal aggregateThenRound =
    line1.add(line2).setScale(
        2,RoundingMode.HALF_UP);

// perLine=0.02; aggregateThenRound=0.01
~~~

Nếu source và reference dùng hai chính sách khác nhau, chênh lệch 0.01 là một **policy incompatibility/root cause** cần sửa. Không tự tăng tolerance cho cả hệ thống để bỏ qua khác biệt quy tắc thuế.

### 14.3. HALF_EVEN không phải HALF_UP

- `2.005` → HALF_EVEN2.00, HALF_UP2.01.
- `2.015` → HALF_EVEN2.02, HALF_UP2.02.
- `−2.005` → HALF_EVEN−2.00, HALF_UP−2.01.

Chính sách rounding phải ghi `stage, input_precision, output_scale, rounding_mode, source_version`, và được kiểm bằng golden vectors. Không đổi RoundingMode mà không versioning và restatement.

## 15. Đa tiền tệ, scale và time as-of

### 15.1. Không so 100 USD với 100 EUR chỉ vì numeric bằng nhau

T15 có expectedCurrency USD, observedCurrency EUR: trả **CURRENCY_MISMATCH**, không tính delta=0 như được so chung unit. Nếu muốn quy đổi, cần:
1. Xác nhận event/payment time và FX rate reference snapshot.
2. Chọn bid/ask/mid rate theo hợp đồng.
3. Tính multiplication có precision đủ, tránh rounding sớm.
4. Quy định currency conversion output scale/rule.
5. Đối soát converted amount với target currency/reference.
6. Giữ rate source, as-of, version, rounding, actor và lineage.
7. Khi rate unavailable/not FINAL, trả UNKNOWN/ERROR, không coi mismatch trực tiếp.

### 15.2. VND và các đại lượng khác

T30 VND/VND trả UNSUPPORTED_CURRENCY trong demo, **không phải dữ liệu 2 VND sai**. Production phải có policy resolver cho VND (thường có quy ước scale0 theo nghiệp vụ), USD scale2, FX rate nhiều decimals, quantity các step sizes và different units. Một policy quản trị tốt gồm **currency, amount_type, purpose, effective_time, precision/scale, tolerance và risk classification**.

### 15.3. Timeliness làm accuracy khó kết luận

Hai nguồn có thể cùng giá trị số nhưng:
- Expected ledger chưa FINAL;
- observed là giao dịch trước correction;
- exchange-rate snapshot không đúng as-of;
- payment vẫn PARTIAL/REVERSED;
- batch/cutoff khác nhau.

Khi đó vấn đề không phải một số floating error mà là **reference completeness/timeliness/context**. Không dùng BigDecimal làm lý do để bỏ qua metadata.

## 16. Tính accuracy rate đúng: mẫu số, phạm vi và trạng thái chưa đánh giá

### 16.1. Ba mẫu số khác nhau trong dashboard

Từ 40 fixtures:

| Chỉ số | Phép tính | Giá trị | Cách hiểu |
|---|---|---:|---|
| `total_records` | Số candidate keys | **40** | Tổng expected evaluations trong fixture |
| `comparable_records` | EXACT + WITHIN + OUTSIDE | **24** | Đã có evidence và số hợp lệ để so |
| `noncomparable_records` | Total−comparable | **16** | Không được coi PASS hoặc numerical mismatch |
| `exact_match_count` | Chỉ PASS_EXACT | **8** | Bằng nhau về numerical value |
| `tolerance_accept_count` | PASS_WITHIN_TOLERANCE | **7** | Chưa bằng nhau, được PREVIEW chấp nhận |
| `numeric_fail_count` | FAIL_OUTSIDE_TOLERANCE | **9** | Sai ngoài chính sách |
| `accepted_count` | EXACT + WITHIN | **15** | Tạm gọi accepted **trong fixture** |
| `comparable_coverage` | 24/40 | **60%** | Tỷ lệ có đủ điều kiện đo |
| `exact_among_comparable` | 8/24 | **33,333…%** | Tỷ lệ khớp tuyệt đối trong nhóm đã đo |
| `accepted_among_comparable` | 15/24 | **62,5%** | Chấp nhận theo các policy khác nhau trong fixture |

**Không** gọi 62,5% là "accuracy tổng công ty" vì:
- Bài trộn purpose PREVIEW và SETTLEMENT với ngưỡng khác nhau.
- 16 rows không thể so sánh số.
- Các source/time windows/customer populations có thể có trọng số nghiệp vụ khác.
- Fixture không kiểm source event completeness hoặc duplicate transactions.
- Người dùng có thể cần strict exact pass rate riêng cho critical CDE.
- Một hồ sơ reference sai có thể ảnh hưởng nhiều observations thật ngoài tập này.

Đối với một SLO, định nghĩa population, grain, expected/reference finality, phiên bản quy tắc, currency, purpose và hướng xử lý UNKNOWN/NOT_APPLICABLE trước khi chọn target.

### 16.2. Trạng thái PENDING không phải 0 lỗi

T16 có expected và observed cùng50.00 nhưng evidence=PENDING. Kết quả **EVIDENCE_NOT_FINAL**, không được tính vào PASS_EXACT. Nếu job chỉ đếm numeric mismatches đã được so, T16 có thể không có mismatch record; điều đó **không** có nghĩa quality evaluation PASS.

Sự vắng mặt một record trong bảng result thường mang hai cách hiểu trái ngược:
- Source thực sự không có expected event/cần kiểm missing;
- Evaluator không xử lý được vì lag/timeout/partial input.

Phải có manifest/window/evaluation coverage để phân biệt. Quy tắc accuracy chỉ đánh giá được khi source và reference đủ dữ liệu ở cùng cutoff.

### 16.3. Phân biệt record-level và aggregate-level accuracy

Hai records e=100, a=100.11 và e=100, a=99.89:
- Signed deltas: +0.11 và −0.11.
- Tổng signed delta=0.
- Mỗi record có absolute delta=0.11 >0.10 → cả hai FAIL theo PREVIEW.

Nếu chỉ so tổng source và tổng observed, phép bù trừ có thể tạo **false PASS**. Ngược lại, có nghiệp vụ yêu cầu cả **record accuracy** và **aggregate reconciliation**, hai loại kiểm soát riêng:
1. Per-record rate, mismatch count, affected amount.
2. Aggregate sum/counter reconciliation trên cùng eligible population.
3. Duplicate-aware idempotency/total matched keys.
4. Reference/version finality.
5. Criticality và publication gate.

### 16.4. Tỷ lệ tương đối cho report, không làm input quyết định

Một field báo cáo tương đối có thể định nghĩa:
\[
relative\_error =
\begin{cases}
d/|e|, & |e|>0\\
\mathrm{NOT\_APPLICABLE}, & e=0.
\end{cases}
\]

Khi cần chia, Java:
~~~java
BigDecimal relError = expected.signum()==0
    ? null
    : absoluteDelta.divide(
        expected.abs(),6,RoundingMode.HALF_EVEN);
// relError chỉ để report; decision dùng compareTo tolerance.
~~~

Không chia với scale ít rồi lấy tỷ lệ đã ROUND để kết luận. Dùng `BigDecimal.divide` không có RoundingMode với một tỷ lệ vô hạn như1/3 có thể ném `ArithmeticException`; phép chia/report phải quy định precision/rounding, còn so ngưỡng nên giữ biểu thức multiplication chính xác.

## 17. Reference quality, provenance và kiểm soát đổi chính sách

### 17.1. Reference không phải lúc nào cũng là "sự thật tuyệt đối"

Một bảng ledger hoặc source-of-truth cũng có thể:
- Thiếu bản ghi do ingestion lag.
- Có revision/correction mới chưa đồng bộ.
- Có duplicate event IDs.
- Chứa amount lexical/scale invalid.
- Dùng currency hoặc fee convention khác.
- Có as-of time khác với transaction đang kiểm.
- Được tạo theo rounding mode khác so với nguồn producer.
- Đang trong PENDING batch chưa qua completeness/control gates.

T33/T37/T38 minh họa lỗi **nguồn tham chiếu**, không kết luận observed đã sai số. Nếu expected itself invalid, phải phát incident tới reference owner và giữ cả raw expected/observed pointers, không tự đổi expected thành observed để làm xanh dashboard.

### 17.2. Bộ thông tin cần lưu trong decision/evidence

| Field | Vai trò |
|---|---|
| `source_event_id, revision, record_key` | Khóa identity và idempotent replay |
| `reference_id, reference_revision` | Nguồn expected thực sự |
| `source_snapshot_id, reference_snapshot_id` | Tái lập as-was-known |
| `source_cutoff, reference_cutoff, finalized_at` | Kiểm finality |
| `expected_text, observed_text` hoặc immutable secured pointers | Giá trị nguồn, trước normalization |
| `expected_currency, observed_currency, unit` | Không so khác đại lượng |
| `expected_decimal, observed_decimal` | Giá trị sau validate (không làm tròn sai) |
| `contract_scale, magnitude_limit, lexical_policy_version` | Căn cứ parse/validity |
| `business_purpose, tolerance_policy_version` | Căn cứ ngưỡng |
| `signed_delta, abs_delta, tolerance_raw` | Bằng chứng numeric decision |
| `disposition, reason_priority, evaluation_at` | Kết quả có thể giải thích |
| `error_ledger_id, owner, incident_id` | Điều tra và remediation |
| `publication_policy_decision` | Có được dùng trong consumer hay không |

Metadata nhạy cảm phải được lưu theo data-minimization/privacy policy. Không đưa raw payment identifiers vào public dashboards; nếu cần stable correlation token, dùng cơ chế tokenization có khóa/permission và audit.

### 17.3. Thay policy cần versioning và restatement

Giả sử thay PREVIEW từ relative=0.001 sang0.0005:
- T02 e100 delta0.10 có threshold mới max(0.01,0.05)=0.05 → từ WITHIN thành FAIL.
- T34 e300 delta0.30 có threshold mới0.15 → từ WITHIN thành FAIL.
- Các quyết định cũ vẫn phải giữ policy version cũ để tái lập; nếu cần báo cáo theo policy mới, tạo **một phép re-evaluation versioned**.
- Không overwrite lịch sử để giả mọi lần trước đã dùng ngưỡng mới.
- Với SETTLEMENT hard gate, người dùng không được tự thay sang PREVIEW để hợp thức hóa chênh lệch; cần approval/risk workflow nếu có ngoại lệ riêng.

**Rule version** và **source reference version** là hai trục khác nhau. Một metric chỉ so sánh được khi cả hai tương thích.

## 18. Pipeline triển khai, sơ đồ và xử lý lỗi

### 18.1. Luồng ra quyết định

~~~mermaid
flowchart TD
    A["Source candidate + reference pointer"] --> B{"Snapshot/manifest FINAL?"}
    B -->|No| X["EVIDENCE_NOT_FINAL / HOLD"]
    B -->|Yes| C{"Observed present?"}
    C -->|No| Y["MISSING_OBSERVED"]
    C -->|Yes| D{"Currency and purpose match policy?"}
    D -->|No| Z["CURRENCY_MISMATCH / UNSUPPORTED / UNKNOWN PURPOSE"]
    D -->|Yes| E["Parse expected decimal + scale/range"]
    E -->|Bad| R["REFERENCE_* / owner investigation"]
    E -->|Valid| F["Parse observed decimal + scale/range"]
    F -->|Bad| O["OBSERVED_* / source investigation"]
    F -->|Valid| G["Compute signed delta, abs delta, exact tolerance"]
    G --> H{"abs delta == 0?"}
    H -->|Yes| I["PASS_EXACT"]
    H -->|No| J{"abs delta <= tolerance?"}
    J -->|Yes| K["PASS_WITHIN_TOLERANCE"]
    J -->|No| L["FAIL_OUTSIDE_TOLERANCE"]
    I --> M["Metrics + evidence + publication policy"]
    K --> M
    L --> M
    R --> M
    O --> M
    X --> M
    Y --> M
    Z --> M
~~~

**Không** có bước "nếu so thất bại thì tự round giá trị cho vừa threshold". Lỗi input, lỗi tham chiếu và lỗi business amount phải được xử lý bằng paths khác nhau.

### 18.2. Ba đầu ra có trách nhiệm khác nhau

- **Evaluation metric:** counters/denominators by dataset/rule/window/purpose/currency, đủ cả failed và not comparable.
- **Durable evidence/error ledger:** source pointer, reason, version, raw secured references; yêu cầu audit được bảo toàn khi sampler đầy.
- **Bounded diagnostic samples:** vài record đã redact cho RCA, có quota/TTL/access. Sample size không được dùng làm số lượng lỗi.
- **Publication decision:** dựa vào raw DQ result, finality, criticality và consumer purpose; có thể HOLD dù preview within tolerance.

### 18.3. Trạng thái khi evaluator không đủ tài nguyên

Nếu:
- JSON parser OOM;
- reference lookup timeout;
- numeric validator exception;
- database write fail;
- checkpoint/manifest không khớp;

thì pipeline phải ghi **ERROR_EVALUATING/UNKNOWN** theo contract và không bỏ qua cửa sổ để báo pass=0 failures. Một job Java dùng BigDecimal đúng vẫn có thể là hệ thống DQ tồi nếu **mất events, đếm đôi sau replay hoặc lỡ source coverage**.

## 19. Hiệu năng Java và độ lớn dữ liệu

### 19.1. BigDecimal có chi phí nhưng rẻ hơn sự không chính xác

So với primitive `double`, `BigDecimal` tạo objects/allocations, thực hiện số học decimal/arbitrary precision chậm hơn. Tuy nhiên, trong reconciliation tiền cần exact digits, sai khác nhỏ có thể làm sai business state; không tối ưu bằng cách âm thầm đổi về double.

Tối ưu hợp lệ:
1. Parse text đúng **một lần** ở trust boundary, giữ `BigDecimal` canonical trong pipeline.
2. Dùng `BigDecimal.ZERO`/static immutable policy constants, không tạo `new BigDecimal("0.01")` cho mỗi record.
3. Tránh `toPlainString()` trong mỗi hot-path logging call.
4. Không tính `relative_error=divide(...)` trừ khi dashboard cần; compare dựa trên multiplication.
5. Giới hạn input length, precision/scale và record size **trước** khi parse.
6. Xử lý source theo stream/batch/chunk thay vì giữ mọi record.
7. Dùng immutable policy snapshot/cache có TTL/version, tránh lookup config mỗi record nhưng có invalidation khi revoke/version change.
8. Track allocation rate, GC, p95 latency, source lag và throughput.
9. Nếu business data bắt buộc là integer minor units, có thể dùng `longValueExact()` sau kiểm magnitude/scale và bảo vệ overflow khi cộng; không phải mọi USD amount hợp lệ trong demo đều fit long cents.
10. Nếu consumer dùng JDBC, ưu tiên `ResultSet.getBigDecimal` trên SQL NUMERIC/DECIMAL; không lấy `getDouble` rồi dựng lại BigDecimal.

### 19.2. Độ lớn và overflow

Một `BigDecimal` có thể biểu diễn số rất lớn; **đó không phải lý do tin mọi input có 10 triệu chữ số**. Enforce lexical max length + application magnitude contract để tránh CPU/memory exhaustion. Khi chuyển:
- `longValue()` có thể bỏ phần fractional/vượt range mà không báo.
- `longValueExact()` phải kiểm integer và range.
- Chuyển USD amount sang cents: `amount.movePointRight(2).longValueExact()` chỉ khi nằm trong signed long cents.
- T24=100000000000000000.00 USD tương ứng10^19 cents, **vượt signed long** dù BigDecimal vẫn xử lý chính xác.
- SQL `NUMERIC` ở reference có thể nhận giá trị lớn hơn Java `long`; cần cùng range contract ở hai phía.

### 19.3. Tránh performance regression với policy khó

Nếu số bản ghi/giây tăng rất lớn:
- Benchmark phân phối scale/precision thực; không chỉ test số nhỏ.
- Test strings invalid dài, NaN, infinity, exponent, Unicode, data skew.
- Test 0%, 1%, 100% malformed amounts.
- Kiểm validation throughput, memory, retry pressure, writer queue.
- Kiểm exact-number correctness trên 40 golden fixtures và regression tập lớn.
- Không làm `RoundingMode.HALF_UP` thay `UNNECESSARY` vì "nhanh hơn" để tránh throwing.
- Không chặn toàn pipeline vì diagnostic sample writer nghẽn nếu policy cho phép drop **chỉ mẫu chẩn đoán**; essential counters/evidence phải bền.

## 20. Replay, checkpoint và consistency với SQL source

### 20.1. Event identity và revision

Dữ liệu có thể có:
- cùng `source_event_id` được gửi lại y hệt (network retry);
- một correction revision hợp lệ có amount khác;
- cùng invoice ID nhưng nhiều line items khác nhau;
- reference ledger điều chỉnh sau settlement;
- business status CHARGED/REFUNDED/REVERSED.

Nếu cứ SUM toàn bộ arrivals, amount reconciliation có thể đếm đôi. Cần identity như:
`source|partition|event_id|revision|business_line_id` và quy tắc **chọn revision có thẩm quyền**. Dữ liệu lặp kỹ thuật khác với một số tiền sai sau khi so.

### 20.2. Checkpoint hợp đồng dữ liệu

Một checkpoint quan trọng gồm:
- source/partition offset hoặc snapshot high watermark;
- source event/revision identity ledger;
- rule version, tolerance policy version;
- currency/amount contract version;
- expected reference snapshot/cutoff và completeness manifest;
- counters exact/within/outside/noncomparable;
- error ledger output transaction ID và record-based idempotency;
- sample selection state nếu cần diagnostic reproducibility;
- last finalization time và publication gate status.

Nếu source offsets commit **trước** metrics, crash có thể làm thiếu lỗi; metrics commit trước offsets mà không idempotent có thể đếm đôi. Phải thiết kế transaction/outbox/checkpoint coordination theo công nghệ thực, không chỉ nói "Java chạy BigDecimal nên exactly once".

### 20.3. Xử lý nguồn late/restatement

Một reference delayed hoặc correction mới có thể làm T16 từ EVIDENCE_NOT_FINAL chuyển sang một disposition numeric **trong re-evaluation mới**. Nhưng không được sửa lịch sử T16 để giả rằng hệ thống biết kết quả từ trước cutoff. Lưu:
- thời điểm biết dữ liệu (processing/ingestion time);
- thời điểm nghiệp vụ (event/effective time);
- evidence snapshot/version;
- assessment as-of and run ID;
- correction/restate relationship.

Nhiều consumer có thể dùng bản earlier decision; khi re-evaluation thay đổi, cần downstream notification theo SLA/risk policy.

## 21. Sai lầm thường gặp khi kiểm tra số với Java/SQL

| Anti-pattern | Lỗi chất lượng hoặc rủi ro | Cách xử lý |
|---|---|---|
| `new BigDecimal(0.1)` cho số tiền | Giá trị binary xấp xỉ | Từ decimal text/integer minor units |
| Parse JSON numeric sang double rồi BigDecimal | Precision đã mất | Preserve decimal representation |
| `a.equals(b)` để so numeric equality | Scale khác tạo false mismatch | `compareTo==0` |
| Dùng `HashSet<BigDecimal>` không canonical | 2.0 và2.00 khác key | setScale + business key contract |
| Ước lượng tolerance bằng double epsilon | Boundary không ổn định | BigDecimal thresholds |
| Làm tròn actual rồi so | Hợp thức hóa malformed input | Scale UNNECESSARY |
| Làm tròn tolerance xuống2 chữ số | Có thể false reject/accept | Compare exact tolerance |
| Set MathContext precision2 cho số tiền lớn | Làm tròn cả phần nguyên | Không giới hạn precision trong add/subtract |
| `absDelta.divide(expected)` khi expected=0 | Division by zero | Absolute fallback, ratio N/A |
| Bỏ `abs(expected)` cho số âm | Tolerance âm | Dùng magnitude |
| Dùng `<=` hay `<` không thống nhất | Off-by-boundary | Inclusive contract và golden tests |
| Dùng tolerance toàn company cho mọi purpose | Chấp nhận sai ledger | Purpose-specific policy |
| SETTLEMENT fallback sang PREVIEW | Bỏ hard gate | Fail closed policy resolver |
| Currency USD/EUR numeric bằng nhau | Unit mismatch | Currency check trước compare |
| VND bị parse như USD scale2 | Sai policy | Currency-specific scale |
| Thiếu reference thành zero | Sai tiền và denominator | REFERENCE_MISSING/UNKNOWN |
| Evidence=PENDING nhưng so và PASS | False confidence | Finality gate |
| `"NaN"` hoặc exponent được cast nhầm | Lexical contract bị phá | Strict regex trước parse |
| Dùng `trim` trước khi kiểm đầu vào | Che whitespace error | Explicit normalization stage/version |
| Dùng replace comma/dot mù | Sai locale/currency | Locale-aware source contract |
| Trailing zero bị coi invalid mặc định | False invalid cho 2.000 | UNNECESSARY exact normalization |
| 1.009 được ghi thành1.01 rồi pass | Hidden input corruption | INVALID_SCALE |
| Raw amount cực lớn được ép long | Truncation/overflow | Magnitude guard/longValueExact |
| `getDouble` từ JDBC NUMERIC | Mất exact representation | `getBigDecimal` |
| SUM signed deltas rồi kết luận accuracy | Sai lệch bù trừ | Per-record abs delta |
| Chỉ báo accepted/compared, bỏ unknown | Thổi phồng coverage | Báo 16 not-comparable |
| Chỉ đếm failed samples đã lưu | Lỗi bị giảm giả | Count all violations |
| Dùng reference sai phiên bản | Accuracy giả | As-of snapshot/revision |
| Dùng rounding per line khi policy tổng | Amount delta không nhất quán | Defined rounding stage |
| Đổi RoundingMode không version | Historical decisions đổi | Policy version/restatement |
| Bật tolerance để xử lý producer bug | Workaround kéo dài | Incident/root-cause/remediation |
| Log raw amount/payment ID khắp nơi | Privacy/security | Safe pointer, redaction |
| Monitoring labels theo event_id | Cardinality explosion | Bounded labels |
| Cache policy không invalidate khi revoke | Stale acceptance | Policy ETag/version and fail-closed |
| Evaluator OOM thì để thiếu row và coi 0 lỗi | False PASS | ERROR_EVALUATING & coverage |
| Dùng floating average để audit tiền | Precision drift | BigDecimal sums with contract |
| So total across mixed currencies | Phép cộng sai đơn vị | Partition by currency |
| Tự chấp nhận rule exception vì rounding diff nhỏ | Vượt governance | Authorized risk approval |

## 22. Runbook điều tra lệch số và dung sai

### 22.1. Bước 1–5: bảo toàn bằng chứng trước khi sửa

1. Ghi nhận run/source ID, timeframe, rule/tolerance policy version, source owner.
2. Xác minh input/reference snapshots FINAL và cùng cutoff; chưa FINAL → EVIDENCE_NOT_FINAL.
3. Lấy original decimal text/units ở secure evidence store, không dùng UI đã format/round.
4. Kiểm source identity, event revision, duplicate/retry, amount_type và business status.
5. Kiểm lexical/scale/range, currency, expected/ref validity; gắn đúng reason.

### 22.2. Bước 6–10: xác định chênh lệch có phải số học hay ngữ nghĩa

6. Parse decimal chính xác bằng BigDecimal và kiểm compareTo, không qua double.
7. Tính signedDelta, absDelta, tolerance exact theo purpose; kiểm inclusive boundary.
8. Nếu sai lệch do rounding stage, xác minh HALF_UP/HALF_EVEN, per-line/per-total và nguồn công thức.
9. Nếu sai lệch do FX, xác minh rate source/as-of, currency pair, units, precision, conversion order.
10. Nếu số đúng nhưng bản ghi chưa hợp lệ vì reference incomplete, phân loại UNKNOWN/REFERENCE_*; không sửa raw observed.

### 22.3. Bước 11–15: khắc phục, đối soát lại và đóng

11. Ghi error ledger/incident với owner và cách xử lý: producer correction, ledger restatement, schema fix hoặc business policy update.
12. Rà hard gates, publication/consumer impact; nếu SETTLEMENT outside tolerance thì HOLD/ESCALATE theo quy trình.
13. Xử lý correction có revision mới và lineage, tránh overwrite raw/history; đối soát lại trên snapshot có authority.
14. Chạy regression/golden ở cùng policy and source/reference snapshots, kiểm missing/pending errors và metrics coverage.
15. Thông báo downstream nếu đã công bố kết quả sai; đóng incident sau verified correction, audit sign-off và monitoring ổn định.

### 22.4. Ma trận xử lý theo reason

| Reason | Owner chính | Hành động |
|---|---|---|
| `OBSERVED_INVALID_DECIMAL` | Producer/schema owner | Sửa serialization/localization |
| `OBSERVED_INVALID_SCALE` | Producer/business calculation owner | Xác minh scale/rounding stage |
| `OBSERVED_OUT_OF_RANGE` | Source owner/platform | Kiểm giá trị, overflow/guard |
| `REFERENCE_INVALID_*` | Reference/ledger owner | Xác minh source-of-truth |
| `REFERENCE_MISSING` | Manifest/reference owner | Reconcile population/key coverage |
| `EVIDENCE_NOT_FINAL` | Pipeline/SRE | Hoàn tất source snapshot/cutoff |
| `CURRENCY_MISMATCH` | Source + finance data owner | Unit/FX contract |
| `UNSUPPORTED_CURRENCY` | Policy governance | Xây policy đúng đơn vị; không fallback |
| `PURPOSE_UNKNOWN` | Risk/business owner | Xác định và phê duyệt purpose |
| `FAIL_OUTSIDE_TOLERANCE` | Data/business owner | Root cause, correction, hold policy |
| `PASS_WITHIN_TOLERANCE` | Governance/consumer owner | Đánh dấu acceptance scope/version |
| `PASS_EXACT` | Data product owner | Chỉ pass numerical value, kiểm các chiều còn lại |

## 23. Bài tập thực hành A–AD có lời giải

### Bài tập A — Vì sao 0.1+0.2 có thể không bằng0.3?

Một chương trình Java sử dụng `double x=0.1+0.2` và toán tử `x==0.3`.

**Lời giải:** Biểu diễn nhị phân không lưu chính xác nhiều phân số thập phân; phép cộng thường biểu diễn thành0.30000000000000004. Dữ liệu tiền nên parse từ decimal text thành `BigDecimal("0.1")` và cộng `BigDecimal("0.2")` để có giá trị thập phân đúng0.3. Không dùng epsilon double tùy ý thay approved numeric tolerance.

### Bài tập B — BigDecimal.valueOf hay new BigDecimal(double)?

So `new BigDecimal("0.1")`, `BigDecimal.valueOf(0.1)`, `new BigDecimal(0.1)`.

**Lời giải:** Constructor chuỗi giữ exact0.1. `valueOf(0.1)` dùng chuỗi biểu diễn của double, thường tạo0.1. `new BigDecimal(0.1)` chứa chính xác giá trị nhị phân xấp xỉ0.1, thường dài hơn. Nếu upstream đã tính sai bằng double rồi mới valueOf, giá trị gốc đã mất; cần source decimal hoặc minor units đáng tin.

### Bài tập C — equals và compareTo

`a=new BigDecimal("2.0")` và `b=new BigDecimal("2.00")`.

**Lời giải:** `a.equals(b)` là **false** vì scale khác. `a.compareTo(b)==0` là **true** vì numeric value bằng nhau. Accuracy numeric dùng compareTo; nếu muốn kiểm lexical scale thì đó là rule validity khác.

### Bài tập D — Chuỗi có ba chữ số thập phân đều 0

T19 expected2.00, actual2.000.

**Lời giải:** `setScale(2,UNNECESSARY)` cho actual2.00 không mất giá trị, nên **PASS_EXACT**. Không từ chối chỉ vì raw có thêm trailing zero nếu policy của bài cho phép.

### Bài tập E — Chuỗi có chữ số lẻ thứ ba khác 0

T12 expected1.00, observed1.009.

**Lời giải:** **OBSERVED_INVALID_SCALE** vì muốn thành1.01 hoặc1.00 đều phải thay giá trị. Không dùng HALF_UP để hợp thức hóa 1.009 rồi đánh giá accuracy.

### Bài tập F — Ngưỡng PREVIEW ở 100 USD

T02 expected100.00, observed100.10.

**Lời giải:** d=0.10; max(0.01,100×0.001)=0.10; so sánh inclusive nên **PASS_WITHIN_TOLERANCE**. Đây không phải PASS_EXACT.

### Bài tập G — Vượt một cent so với ngưỡng

T03 expected100.00, actual100.11.

**Lời giải:** d=0.11>0.10 → **FAIL_OUTSIDE_TOLERANCE**. Không được ROUND delta về0.10 trước khi so.

### Bài tập H — Absolute/relative cùng bằng một cent

T04 expected10.00, observed10.01.

**Lời giải:** T_abs=0.01, T_rel=10×0.001=0.01; T=0.01. d=0.01 → **PASS_WITHIN_TOLERANCE**.

### Bài tập I — Expected bằng0

T06 expected0.00, observed0.01.

**Lời giải:** T_rel=0, T_abs=0.01, T=0.01; d=0.01 → **PASS_WITHIN_TOLERANCE**. Relative error `d/|expected|` không có nghĩa; báo NOT_APPLICABLE, không chia0.

### Bài tập J — Expected bằng0 và vượt ngưỡng

T07 expected0.00, observed0.02.

**Lời giải:** d=0.02>T=0.01 → **FAIL_OUTSIDE_TOLERANCE**. Không nhầm near-zero tolerance với "bất kỳ chênh lệch nào cũng được".

### Bài tập K — Negative reference và abs

T08 expected−100.00, actual−100.10.

**Lời giải:** signed delta=−0.10, absolute delta=0.10. T_rel=0.001×|−100|=0.10 → **PASS_WITHIN_TOLERANCE**. Nếu bỏ abs(expected), có thể ra ngưỡng âm vô nghĩa.

### Bài tập L — Negative reference gần ranh giới

T09 expected−100.00, observed−99.89.

**Lời giải:** signed delta=+0.11; d=0.11>0.10 → **FAIL_OUTSIDE_TOLERANCE**. Dấu của chênh lệch mô tả hướng nhưng không đổi cách tính absolute threshold.

### Bài tập M — Số lớn và dung sai tương đối

T10 expected1000.00, actual1001.00.

**Lời giải:** T_rel=1.00, lớn hơn T_abs0.01; d=1.00 nên **PASS_WITHIN_TOLERANCE** trong PREVIEW mô phỏng. Đừng mang kết quả sang SETTLEMENT.

### Bài tập N — Thêm một cent ở số lớn

T11 expected1000.00, actual1001.01.

**Lời giải:** T=1.00, d=1.01 → **FAIL_OUTSIDE_TOLERANCE**. So BigDecimal trực tiếp, không tính tỷ lệ đã làm tròn.

### Bài tập O — PENDING dù hai chuỗi bằng nhau

T16 expected50.00, observed50.00 nhưng evidence=PENDING.

**Lời giải:** **EVIDENCE_NOT_FINAL**; chưa xác minh source reference tại cutoff, không PASS_EXACT. Cần manifest/reference finality và run/re-evaluation mới.

### Bài tập P — NULL khác whitespace

T14 observed=NULL, T26 observed chỉ một dấu cách.

**Lời giải:** T14 **MISSING_OBSERVED**; T26 **OBSERVED_INVALID_DECIMAL**. Missing field và malformed field là hai failure modes, cần metric riêng.

### Bài tập Q — Cùng số nhưng currency khác

T15 expected40.00 USD, observed40.00 EUR.

**Lời giải:** **CURRENCY_MISMATCH** trước khi so số. Không coi 40 bằng40 về mặt business currency, không tự FX convert khi thiếu policy và tỷ giá.

### Bài tập R — Currency có tên hợp lệ nhưng chưa có policy

T30 expected/actual đều2.00 VND; policy mẫu chỉ có USD.

**Lời giải:** **UNSUPPORTED_CURRENCY**, không phải observed sai. Cần định nghĩa VND scale/tolerance theo business authority và version mới; không fallback sang USD.

### Bài tập S — Purpose SETTLEMENT không có dung sai

T22 expected100.00, actual100.01, purpose SETTLEMENT.

**Lời giải:** T=0, d=0.01 → **FAIL_OUTSIDE_TOLERANCE**. T02 với cùng expected và d lớn hơn vẫn được PREVIEW nhận; đây là khác biệt scope/purpose.

### Bài tập T — BigDecimal lớn vẫn trừ được một cent

T24 expected100000000000000000.00, actual100000000000000000.01, SETTLEMENT.

**Lời giải:** d chính xác=0.01; T=0 → **FAIL_OUTSIDE_TOLERANCE**. Không chuyển sang `double` hoặc long cents, có thể mất precision/overflow.

### Bài tập U — Số ở đúng giới hạn loại trừ

T25 expected1000000000000000000.00, giới hạn \(|x|<10^{18}\).

**Lời giải:** Bằng limit nên **REFERENCE_OUT_OF_RANGE**, dù actual có cùng text. Input reference chưa hợp contract, không có numeric comparison hợp lệ.

### Bài tập V — Reference có scale sai

T33 expected0.001, observed0.00.

**Lời giải:** **REFERENCE_INVALID_SCALE**. Đây là vấn đề dữ liệu tham chiếu (hoặc contract scale), không chứng minh observed accuracy sai. Phải sửa root cause, không round expected về0.00 và cho PASS.

### Bài tập W — Không có reference

T37 expected=NULL, observed10.00.

**Lời giải:** **REFERENCE_MISSING**; không có expected value để tính d. Nếu reference đang PENDING, cần finality policy trước khi quy lỗi thiếu nguồn.

### Bài tập X — Decimal comma và exponent

T20 observed20,01; T29 observed2e0.

**Lời giải:** Cả hai **OBSERVED_INVALID_DECIMAL** theo lexical policy plain ASCII dot, dù một parser có Locale khác có thể hiểu. Nếu tổ chức chấp nhận Locale/exponent phải có normalization/version/audit riêng.

### Bài tập Y — Negative zero

T18 expected0.00, observed−0.00.

**Lời giải:** Numeric value của BigDecimal bằng nhau → **PASS_EXACT**. Nếu dấu âm có nghĩa reversal/credit, đó là rule business status riêng, không dùng numeric comparison để suy.

### Bài tập Z — HALF_UP khác HALF_EVEN

Tính `new BigDecimal("2.005").setScale(2,mode)`.

**Lời giải:** HALF_UP=**2.01**, HALF_EVEN=**2.00**; UNNECESSARY ném ArithmeticException. Không có một mode mặc định đúng cho mọi nghiệp vụ; phải xác định step và version.

### Bài tập AA — Rounding từng dòng khác rounding tổng

Hai line-tax raw amounts đều0.005; HALF_UP scale2.

**Lời giải:** Mỗi dòng 0.01+0.01=**0.02**; cộng raw trước0.010 rồi round=**0.01**. Sự khác biệt là **rounding stage contract**, không phải lỗi BigDecimal.

### Bài tập AB — Hai ranh giới 300 USD

T34 expected300.00, observed299.70; T35 observed299.69.

**Lời giải:** T=0.30. T34 d=0.30 → **PASS_WITHIN_TOLERANCE**; T35 d=0.31 → **FAIL_OUTSIDE_TOLERANCE**. Giá trị observed nhỏ hơn expected không làm điều kiện so khác.

### Bài tập AC — Báo cáo coverage và accepted

Có40 candidates; 8 exact,7 within,9 outside,16 not comparable.

**Lời giải:** comparable=8+7+9=**24**, accepted=8+7=**15**; coverage=24/40=**60%** và accepted/comparable=15/24=**62,5%**. Nếu chỉ hiển thị 62,5% mà bỏ 16 not comparable sẽ gây hiểu nhầm.

### Bài tập AD — Sai lệch bù trừ trong tổng

Hai invoices expected100 mỗi bản, actual100.11 và99.89, cùng PREVIEW.

**Lời giải:** Signed deltas +0.11 và−0.11 → tổng0, nhưng **cả hai FAIL ở record grain** vì d=0.11>0.10. Đo aggregate sum đúng không thay per-record accuracy; cần cả hai gates và lập incident khi vượt tolerance.

## 24. Golden tests G01–G50: kiểm đúng từng bản ghi và mẫu số

### 24.1. Ma trận test 50 điều kiện

Ma trận dưới buộc Java và PostgreSQL giữ **cùng status từng case**. Nó không chỉ kiểm tổng 8/7/9/16, vì một thuật toán có thể tráo hai reason và vẫn giữ tổng giống.

| ID | Điều kiện | Expected |
|---|---|---|
| G01 | T01: Hai chuỗi 100.00 bằng nhau | `PASS_EXACT` |
| G02 | T02: 100.10 chạm ngưỡng 0.10 | `PASS_WITHIN_TOLERANCE` |
| G03 | T03: 100.11 vượt ngưỡng | `FAIL_OUTSIDE_TOLERANCE` |
| G04 | T04: 10.01 chạm ngưỡng 0.01 | `PASS_WITHIN_TOLERANCE` |
| G05 | T05: 9.98 lệch 0.02 | `FAIL_OUTSIDE_TOLERANCE` |
| G06 | T06: Expected 0, observed 0.01 | `PASS_WITHIN_TOLERANCE` |
| G07 | T07: Expected 0, observed 0.02 | `FAIL_OUTSIDE_TOLERANCE` |
| G08 | T08: Reference âm, lệch 0.10 | `PASS_WITHIN_TOLERANCE` |
| G09 | T09: Reference âm, lệch 0.11 | `FAIL_OUTSIDE_TOLERANCE` |
| G10 | T10: 1.000 USD lệch 1.00 đúng biên | `PASS_WITHIN_TOLERANCE` |
| G11 | T11: 1.000 USD lệch 1.01 vượt | `FAIL_OUTSIDE_TOLERANCE` |
| G12 | T12: Observed 1.009 sai scale | `OBSERVED_INVALID_SCALE` |
| G13 | T13: Observed NaN sai decimal | `OBSERVED_INVALID_DECIMAL` |
| G14 | T14: Observed NULL | `MISSING_OBSERVED` |
| G15 | T15: USD so EUR | `CURRENCY_MISMATCH` |
| G16 | T16: Evidence PENDING | `EVIDENCE_NOT_FINAL` |
| G17 | T17: 10.00 chính xác | `PASS_EXACT` |
| G18 | T18: Negative zero | `PASS_EXACT` |
| G19 | T19: 2.000 trailing zeros | `PASS_EXACT` |
| G20 | T20: 20,01 decimal comma | `OBSERVED_INVALID_DECIMAL` |
| G21 | T21: 12.340 trailing zeros | `PASS_EXACT` |
| G22 | T22: SETTLEMENT lệch 0.01 | `FAIL_OUTSIDE_TOLERANCE` |
| G23 | T23: SETTLEMENT bằng nhau | `PASS_EXACT` |
| G24 | T24: Số lớn SETTLEMENT lệch 0.01 | `FAIL_OUTSIDE_TOLERANCE` |
| G25 | T25: Reference bằng giới hạn loại trừ | `REFERENCE_OUT_OF_RANGE` |
| G26 | T26: Observed một dấu cách | `OBSERVED_INVALID_DECIMAL` |
| G27 | T27: Observed có dấu cộng | `PASS_EXACT` |
| G28 | T28: Observed leading zero | `OBSERVED_INVALID_DECIMAL` |
| G29 | T29: Observed scientific notation | `OBSERVED_INVALID_DECIMAL` |
| G30 | T30: VND không có policy | `UNSUPPORTED_CURRENCY` |
| G31 | T31: Reference âm gần 0, lệch0.10 | `FAIL_OUTSIDE_TOLERANCE` |
| G32 | T32: 4.0000000000 normalize exact | `PASS_EXACT` |
| G33 | T33: Reference 0.001 sai scale | `REFERENCE_INVALID_SCALE` |
| G34 | T34: 300.00 và 299.70 đúng biên | `PASS_WITHIN_TOLERANCE` |
| G35 | T35: 300.00 và299.69 vượt biên | `FAIL_OUTSIDE_TOLERANCE` |
| G36 | T36: 100.00 và99.90 đúng biên | `PASS_WITHIN_TOLERANCE` |
| G37 | T37: Expected NULL | `REFERENCE_MISSING` |
| G38 | T38: Expected abc | `REFERENCE_INVALID_DECIMAL` |
| G39 | T39: Observed vượt magnitude limit | `OBSERVED_OUT_OF_RANGE` |
| G40 | T40: Business purpose UNKNOWN | `PURPOSE_UNKNOWN` |
| G41 | Số fixture rows | 40 |
| G42 | PASS_EXACT count | 8 |
| G43 | PASS_WITHIN_TOLERANCE count | 7 |
| G44 | FAIL_OUTSIDE_TOLERANCE count | 9 |
| G45 | Non-comparable count | 16 |
| G46 | Accepted count | 15 |
| G47 | Comparable count | 24 |
| G48 | Comparable coverage | 24/40 = 60% |
| G49 | Accepted/comparable rate | 15/24 = 62,5% |
| G50 | Java/SQL fixture parity | 40 identical source rows and by-ID statuses |

### 24.2. SQL kiểm từng ID và expected status

~~~sql
SELECT
    case_id,expected_status,actual_status
FROM dq_num_decisions
WHERE expected_status IS DISTINCT FROM actual_status
ORDER BY case_id;
~~~

Kỳ vọng **0 rows**. Nếu query trả hàng, phải điều tra **raw text, lexical grammar, scale, currency, purpose, finality, tolerance** trước khi sửa code; không đổi golden expected cho trùng output thiếu căn cứ.

### 24.3. SQL kiểm count và không so số khi invalid

~~~sql
WITH c AS (
 SELECT
   COUNT(*) AS total,
   COUNT(*) FILTER (
     WHERE actual_status='PASS_EXACT'
   ) AS exact_count,
   COUNT(*) FILTER (
     WHERE actual_status='PASS_WITHIN_TOLERANCE'
   ) AS within_count,
   COUNT(*) FILTER (
     WHERE actual_status='FAIL_OUTSIDE_TOLERANCE'
   ) AS outside_count,
   COUNT(*) FILTER (
     WHERE actual_status NOT IN (
       'PASS_EXACT','PASS_WITHIN_TOLERANCE',
       'FAIL_OUTSIDE_TOLERANCE'
     )
   ) AS not_comparable
 FROM dq_num_decisions
)
SELECT *,
  (total=40 AND exact_count=8 AND within_count=7
    AND outside_count=9 AND not_comparable=16)
      AS all_counts_correct
FROM c;
~~~

Kỳ vọng `all_counts_correct=TRUE`. Đây không phải kết quả đã chạy thực tế: người học phải thực thi trên database test nếu muốn xác nhận runtime.

### 24.4. Test bổ sung: độ chặt của policy và ranh giới số

| Negative/boundary case | Kỳ vọng |
|---|---|
| Exact numeric 2.0 vs2.00 | `compareTo==0`, `equals==false` |
| new BigDecimal(0.1) vs decimal0.1 | Không bằng nhau về numeric |
| `valueOf(0.1)` vs chuỗi decimal0.1 | Bằng trong ví dụ0.1 |
| `setScale(2,UNNECESSARY)` cho2.000 | Không throw, trả2.00 |
| `setScale(2,UNNECESSARY)` cho1.009 | Throw/INVALID_SCALE |
| HALF_UP cho2.005 | 2.01 |
| HALF_EVEN cho2.005 | 2.00 |
| HALF_UP cho−2.005 | −2.01 |
| Two raw 0.005 lines rounding per line | 0.02 |
| Sum raw trước rounding | 0.01 |
| e=0, d=0.01 | Relative report N/A, absolute fallback |
| e<0, d=0.10, e=−100 | Threshold0.10 |
| Chính xác tại ngưỡng | Chấp nhận inclusive |
| Cao hơn ngưỡng một cent | FAIL |
| e=15.00, Trel=0.015 | Không làm tròn0.02 trước so |
| Big number 10^17 +0.01 | BigDecimal delta0.01 exact |
| Magnitude đúng10^18 | OUT_OF_RANGE |
| PENDING evidence và amount equal | EVIDENCE_NOT_FINAL |
| Missing reference và observed hợp lệ | REFERENCE_MISSING, không numeric FAIL |
| Unsupported currency có cùng số | UNSUPPORTED_CURRENCY |
| Unknown policy | Không fallback sang PREVIEW |
| SQL numeric input bị cast sang numeric(20,2) trước validation | Không được bỏ sót invalid scale |
| Java DECIMAL parser nhận exponent theo mặc định | Không được bỏ strict lexical rule |
| Dùng BigDecimal.divide không rounding cho 1/3 | Có thể throw; ratio diagnostic phải cấu hình |
| Stream replay cùng event/revision | Không double count |
| Nguồn reference đổi snapshot | Versioned re-evaluation |
| Publication dùng PREVIEW status cho settlement | Fail-closed policy |
| Parser timeout/monitor OOM | ERROR_EVALUATING, không PASS |

### 24.5. Những điều golden fixture **chưa chứng minh**

- Không có data source/ledger thật được đọc; tất cả là synthetic string values.
- Không chứng minh source manifest đầy đủ, accuracy source-of-truth hay uniqueness.
- Không chứng minh FX conversion đúng hoặc các chính sách thuế/phí.
- Không cung cấp chữ ký số, tenant permissions hay regulatory risk approval.
- Không chạy Java compiler, PostgreSQL SQL hoặc STEP 6 academic Content QA ở bước viết bài này.
- Không đưa ra SLO latency/throughput/RSS cho dữ liệu production.
- Không đồng nhất `PASS_WITHIN_TOLERANCE` với quality score100% hoặc publication ALLOW.

## 25. Checklist triển khai hệ thống kiểm số bằng BigDecimal

- [ ] Xác định dataset, record grain, source event ID/revision và expected-key manifest.
- [ ] Chọn authoritative reference/source-of-truth, snapshot và cutoff FINAL.
- [ ] Không dùng `double/float` làm phép đo exact monetary reconciliation.
- [ ] Input JSON/CSV/DB được giữ decimal text hoặc exact minor units đến parser.
- [ ] Kiểm strict lexical, input length và byte/decompression limits.
- [ ] Phân biệt NULL, empty, whitespace, NaN, infinity, comma và exponent.
- [ ] Có version cho source locale normalization nếu có.
- [ ] Currency/unit và business purpose match trước numerical comparison.
- [ ] Unsupported currency/purpose fail closed, không dùng tolerance mặc định.
- [ ] Raw expected/reference validity được kiểm tách observed validity.
- [ ] Dùng `setScale(2,UNNECESSARY)` cho contract scale2 để phát hiện nonzero extra fraction.
- [ ] Không round input sai để làm nó “valid”.
- [ ] Kiểm magnitude/precision, chống overflow khi chuyển long cents.
- [ ] Dùng `compareTo` cho numeric value equality, không bị scale làm sai.
- [ ] Biết `equals/hashCode` có thể khác compareTo khi dùng BigDecimal as key.
- [ ] Tính signedDelta và absoluteDelta bằng exact BigDecimal.
- [ ] Dung sai tương đối dùng `abs(expected)`, không tạo threshold âm.
- [ ] Expected bằng0 không gây division by zero.
- [ ] Ngưỡng dung sai absolute/relative/combined/exact có owner, unit, purpose.
- [ ] So delta với ngưỡng **chưa làm tròn**, inclusive/exclusive theo contract.
- [ ] PREVIEW và SETTLEMENT có policy riêng, không tự chuyển qua lại.
- [ ] RoundingMode được xác định ở đúng calculation stage và version hóa.
- [ ] Per-line vs invoice-level rounding được đối chiếu riêng.
- [ ] Trước khi dùng SQL NUMERIC, parse lexical guard từ text.
- [ ] SQL không cast fixed-scale trước khi kiểm input scale.
- [ ] Java và SQL cùng regex, range, scale, reason priority và policy version.
- [ ] DQ source FAIL khác evaluator ERROR và reference PENDING.
- [ ] Không lấy exact equality trong một chiều làm toàn bộ sáu chiều PASS.
- [ ] Dashboard hiện exact8, within7, outside9, not-comparable16.
- [ ] Dashboard báo coverage24/40 và acceptance15/24 với mẫu số rõ.
- [ ] Metrics không dùng eventId/raw amount/PII làm labels.
- [ ] Error ledger/evidence bảo toàn mọi lỗi dù diagnostic sample bị giới hạn.
- [ ] Writer queues/retries/checkpoints có bounded memory và idempotency.
- [ ] Late source revision tạo versioned re-evaluation/restatement.
- [ ] Hard financial gates không được miễn bởi tolerance PREVIEW.
- [ ] Privacy: raw sensitive values ở store kiểm quyền, mẫu chẩn đoán redact/TTL.
- [ ] Regression gồm đủ 40 fixture IDs và 50 golden checks G01–G50.
- [ ] Stress bench có invalid/extreme data, không chỉ happy path.
- [ ] Khi monitor timeout/OOM/reference missing, result UNKNOWN/HOLD chứ không PASS.
- [ ] Owner/approver được phân công và có runbook sửa sai lệch.
- [ ] Chỉ gọi “đã chạy QA” khi có execution evidence; STEP 6 học thuật thực hiện ở bước khác.

## 26. Thiết kế một control hoàn chỉnh cho production

### 26.1. Một rule accuracy nên gồm những trường nào?

Ví dụ rule metadata (mang tính sơ đồ):

~~~yaml
rule_id: usd_amount_accuracy
version: dq-numeric-policy-v1
dimension: accuracy
dataset: payment_events
grain: source_event_id+revision
reference: finalized_ledger_snapshot
input_decimal_format: plain_ascii_decimal
currency: USD
amount_type: booked_amount
scale: 2
magnitude_absolute_exclusive: "1000000000000000000"
purposes:
  PREVIEW:
    absolute_tolerance: "0.01"
    relative_tolerance: "0.001"
    mode: MAX
  SETTLEMENT:
    absolute_tolerance: "0.00"
    relative_tolerance: "0"
    mode: EXACT
tolerance_boundary: INCLUSIVE
reference_finality_required: true
invalid_reference_behavior: ERROR_EVALUATING
publication_gate: depends_on_consumer_and_criticality
evidence:
  source_snapshot: required
  reference_snapshot: required
  rule_version: required
  raw_decimal_pointer: restricted
~~~

Đây không phải YAML status/metadata bài học; chỉ là **ví dụ nội dung** để người học thiết kế rule. Việc dùng "payment_events" không hàm ý tổ chức đang triển khai policy thật.

### 26.2. Ví dụ output có tính giải thích, không che dữ liệu lỗi

~~~json
{
  "record_id": "T02",
  "source_snapshot": "synthetic-source-v1",
  "reference_snapshot": "synthetic-ledger-v1",
  "policy_version": "dq-numeric-policy-v1",
  "purpose": "PREVIEW",
  "currency": "USD",
  "reference_text": "100.00",
  "observed_text": "100.10",
  "expected_decimal": "100.00",
  "observed_decimal": "100.10",
  "signed_delta": "0.10",
  "absolute_delta": "0.10",
  "unrounded_tolerance": "0.10000",
  "status": "PASS_WITHIN_TOLERANCE",
  "numerically_equal": false,
  "publication_state": "REQUIRES_CONSUMER_POLICY"
}
~~~

Một consumer không được chỉ nhìn `status` rồi phát hành bản dữ liệu nếu publish policy còn hạn chế, source manifest chưa FINAL, dữ liệu có duplicate IDs hoặc business value bị điều chỉnh.

### 26.3. Điều gì xảy ra nếu policy đổi?

Khi thay PREVIEW threshold:
- Tạo **policy version mới**.
- Lưu query/code hash, approved owner, effective time và change reason.
- Chạy lại golden fixtures trong cả Java/SQL.
- Kiểm các changed decisions (ví dụ T02, T34 dưới relative0.0005).
- Giữ lịch sử old decision, source snapshot và publication/consumer usage.
- Cập nhật dashboard/alert baselines nếu mục tiêu đo khác.
- Không overwrite raw expected/observed hoặc decision as-of cũ.

### 26.4. Kết hợp nhiều chiều chất lượng

Numerical accuracy chỉ là một phần:
- **Completeness:** expected key coverage, missing actual/reference.
- **Validity:** decimal parsing, allowed scale/range, currency.
- **Accuracy:** exact/delta vs reference/tolerance.
- **Consistency:** amount across ledger, invoice, payment state, FX conventions.
- **Uniqueness:** không double count same event/revision.
- **Timeliness:** reference cutoff, late corrections, event vs processing/availability lag.

Điểm số tổng nếu có cần weighting theo business use case, policy criticality và cách xử lý UNKNOWN. Không lấy một tỷ lệ accepted vì tolerance làm “thẻ xanh” chung cho data product.

## 27. Tổng kết

1. **BigDecimal giữ đúng số thập phân** khi được xây từ nguồn decimal text hợp lệ; nó không tự sửa input binary float đã mất thông tin hay reference sai.
2. **Parse/scale/currency/finality là điều kiện tiên quyết** của numeric accuracy. NULL, NaN, extra digits, unsupported currency hay PENDING đều không là lỗi outside-tolerance theo nghĩa đã so được.
3. **equals khác compareTo**; canonicalize bằng `setScale(2,UNNECESSARY)` trước khi so giá trị, không làm tròn một input không hợp contract.
4. Dung sai cần **policy có purpose**. PREVIEW trong ví dụ dùng \(\max(0.01,0.001|expected|)\) và SETTLEMENT dùng T=0; mỗi lựa chọn có ý nghĩa rủi ro khác nhau.
5. **So tolerance ở giá trị chưa làm tròn** bằng `compareTo`, xử lý expected=0 và âm đúng, giữ signed/absolute delta cho evidence.
6. **RoundingMode thuộc giai đoạn tính toán**. HALF_UP/HALF_EVEN, per-line/total có thể tạo kết quả khác nhau và phải có contract/version.
7. **Không trộn units/currency/FX/as-of**: giá trị số bằng nhau chưa chứng minh đúng business amount.
8. Bộ 40 cases cho **8 PASS_EXACT, 7 PASS_WITHIN_TOLERANCE, 9 FAIL_OUTSIDE_TOLERANCE và 16 không thể so sánh**. Comparable coverage **60%** và accepted among comparable **62,5%**, hai chỉ số phải hiển thị cùng nhau.
9. Java 17 và PostgreSQL NUMERIC minh họa cùng fixture/reason priority; cần run regression, checkpoint, audit, permission và source finality thực trước khi đưa vào production.
10. Dịch vụ **DATA_QUALITY** hướng tới dữ liệu **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Kiểm tra số tốt phải **chính xác về phép toán lẫn minh bạch về điều kiện đo**, chứ không chỉ tạo một kết quả PASS trông đẹp.









