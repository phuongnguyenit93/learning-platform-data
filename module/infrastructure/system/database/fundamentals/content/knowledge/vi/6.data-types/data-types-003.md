# Số thập phân chính xác và số dấu phẩy động

Giả sử hệ thống bán hàng lưu đơn giá là **19,99** và số lượng mua là **3**. Khi tính tiền, ứng dụng cần biết chính xác kết quả **59,97** theo quy tắc làm tròn đã thống nhất. Trong khi đó, hệ thống đo nhiệt độ có thể ghi nhận **23,687514°C** từ cảm biến và chấp nhận sai số đo nhất định. Hai bài toán cùng sử dụng “số có phần thập phân”, nhưng yêu cầu biểu diễn và tính toán rất khác nhau.

Trong cơ sở dữ liệu, lựa chọn thường gặp là:

- **Số thập phân chính xác (exact decimal):** các kiểu `DECIMAL` hoặc `NUMERIC`; phù hợp với giá tiền, thuế, đơn giá, số lượng có độ chia cố định và các đại lượng cần quy tắc làm tròn rõ ràng.
- **Số dấu phẩy động (floating-point):** các kiểu như `REAL`, `DOUBLE PRECISION` hoặc `FLOAT` tùy DBMS; phù hợp hơn với số đo, mô phỏng, kết quả tính toán khoa học và đại lượng có khoảng biến thiên lớn, chấp nhận sai số biểu diễn.

Bài học thuộc chương **Kiểu dữ liệu** trong học phần **DATABASE_FUNDAMENTALS**. Việc chọn đúng kiểu số là nền tảng để thiết kế bảng và ràng buộc toàn vẹn, viết SQL đáng tin cậy, xử lý giao dịch và tránh sai lệch khi tổng hợp dữ liệu trong hệ thống vận hành hoặc kho dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa biểu diễn **thập phân chính xác** và **nhị phân dấu phẩy động**.
2. Đọc đúng hai tham số **độ chính xác (precision)** và **số chữ số thập phân (scale)** của `DECIMAL(p, s)` / `NUMERIC(p, s)`.
3. Hiểu vì sao `0.1 + 0.2` có thể không bằng `0.3` khi tính bằng floating-point.
4. Chọn kiểu dữ liệu thích hợp cho tiền tệ, số lượng, số đo, tỷ giá và dữ liệu phân tích.
5. Nhận diện các lỗi thường gặp về so sánh số, làm tròn, chuyển kiểu và truyền dữ liệu giữa ứng dụng với DBMS.
6. Viết truy vấn SQL minh họa các hành vi nói trên và giải thích kết quả.

## 2. “Có phần thập phân” không đồng nghĩa với “được lưu chính xác”

Trong hệ thập phân, ta viết:

\[
0{,}1 = \frac{1}{10},\qquad
0{,}2 = \frac{2}{10},\qquad
0{,}1+0{,}2=0{,}3.
\]

Máy tính lưu số bằng một lượng bit hoặc chữ số hữu hạn. Điểm khác biệt nằm ở **cơ số** và **cách phân bổ độ chính xác**:

- **Số thập phân chính xác:** lưu số dựa trên chữ số thập phân hoặc một biểu diễn tương đương, nhờ đó các giá trị hữu hạn trong hệ thập phân như `0.1`, `19.99` có thể được biểu diễn chính xác trong phạm vi kiểu.
- **Số dấu phẩy động nhị phân:** dùng bit của phần trị (*significand/mantissa*) và số mũ để xấp xỉ một số thực. Nhiều phân số thập phân phổ biến không thể biểu diễn chính xác bằng tổng hữu hạn các lũy thừa của `1/2`.

Chẳng hạn, `0.125 = 1/8` có biểu diễn nhị phân hữu hạn là `0.001₂`. Nhưng `0.1 = 1/10` có biểu diễn nhị phân lặp vô hạn; một số dấu phẩy động có số bit hữu hạn phải **làm tròn tới một giá trị gần đúng**.

Điều này không có nghĩa số dấu phẩy động là “sai” hoặc vô dụng. Đây là một cách biểu diễn rất hiệu quả khi sai số nhỏ ở mức chấp nhận được và cần xử lý nhanh nhiều phép toán với dải giá trị rộng.

## 3. Số thập phân chính xác: DECIMAL và NUMERIC

### 3.1. Cấu trúc `DECIMAL(p, s)`

Trong nhiều hệ quản trị SQL, hai kiểu `DECIMAL` và `NUMERIC` được sử dụng cho dữ liệu thập phân chính xác. Cách khai báo phổ biến:

~~~sql
amount NUMERIC(12, 2)
-- hoặc
amount DECIMAL(12, 2)
~~~

Trong đó:

- **`p` – precision:** tổng số chữ số thập phân có nghĩa được phép lưu, ở cả hai phía của dấu thập phân.
- **`s` – scale:** số chữ số nằm sau dấu thập phân theo khai báo kiểu.
- Khi `0 <= s <= p`, số chữ số phía trước dấu thập phân tối đa thường là **`p - s`**.

Ví dụ, `NUMERIC(12, 2)` có tối đa **12 chữ số**, gồm tối đa **10 chữ số phần nguyên** và **2 chữ số phần thập phân**. Giá trị dương lớn nhất có thể biểu diễn là `9,999,999,999.99`, không phải `999,999,999,999.99`.

| Khai báo | Tối đa chữ số phần nguyên | Số chữ số phần thập phân khai báo | Giá trị hợp lệ minh họa |
|---|---:|---:|---|
| `NUMERIC(5, 2)` | 3 | 2 | `999.99`, `-12.34` |
| `DECIMAL(12, 2)` | 10 | 2 | `199999.99`, `0.01` |
| `NUMERIC(14, 4)` | 10 | 4 | `19.9950`, `0.0001` |
| `NUMERIC(7, 6)` | 1 | 6 | `0.075000`, `1.000000` |

**Precision không phải số chữ số đứng trước dấu thập phân.** Ví dụ `NUMERIC(7, 6)` thường phù hợp khi lưu tỷ lệ có tối đa sáu chữ số sau dấu thập phân, nhưng vẫn cần `CHECK` nếu tỷ lệ phải thuộc khoảng `[0, 1]`.

### 3.2. Chính xác trong phạm vi nào?

“Chính xác” ở đây có nghĩa là **các giá trị thập phân hữu hạn nằm trong phạm vi biểu diễn được lưu đúng theo hệ thập phân**, không tự mang sai số chuyển đổi nhị phân như số float thông thường.

Ví dụ, với `NUMERIC(12,2)`:

- `19.99` được biểu diễn chính xác theo hai chữ số phần thập phân.
- `19.99 + 0.01 = 20.00` có thể tính theo số học thập phân chính xác.
- `19.999` có nhiều chữ số phần thập phân hơn scale khai báo nên có thể **bị làm tròn khi ghi** theo chính sách của DBMS.
- Một giá trị có quá nhiều chữ số phần nguyên so với `p - s` sẽ **vượt phạm vi**, gây lỗi thay vì lưu đúng số gốc.

Ngay cả phép chia giữa hai số chính xác cũng có thể cho kết quả thập phân vô hạn:

\[
\frac{1}{3}=0{,}333333\ldots
\]

DBMS không thể lưu vô hạn chữ số; kết quả phải được giới hạn hoặc làm tròn theo độ chính xác triển khai và quy tắc tính toán. Vì vậy, **“số thập phân chính xác” không đồng nghĩa “mọi phép toán đều có kết quả vô hạn chính xác”**.

### 3.3. Kiểm tra hành vi bằng PostgreSQL

Các ví dụ SQL trong bài dùng **PostgreSQL**. Cú pháp và quy tắc làm tròn, giới hạn `precision/scale` có thể khác trong MySQL, SQL Server, SQLite hoặc hệ quản trị khác.

~~~sql
-- Phép cộng theo kiểu thập phân chính xác.
SELECT
    0.1::NUMERIC + 0.2::NUMERIC AS exact_sum,
    (0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC) AS equal_to_03;
~~~

Trong PostgreSQL, `exact_sum` là `0.3` và `equal_to_03` là `true`.

~~~sql
-- Ép về scale 2 có thể làm tròn giá trị.
SELECT
    12.345::NUMERIC(6, 2) AS rounded_positive,
    (-12.345)::NUMERIC(6, 2) AS rounded_negative;
~~~

Trong PostgreSQL, các kết quả tương ứng là `12.35` và `-12.35`. Khi có đúng trường hợp nửa đơn vị ở chữ số bị bỏ, kiểu `NUMERIC` của PostgreSQL thường làm tròn **ra xa số 0**. Cách xử lý các trường hợp hòa này cần được kiểm tra theo DBMS và quy tắc nghiệp vụ thực tế.

Một giá trị có thể vượt phạm vi **sau khi làm tròn**:

~~~sql
-- Ví dụ lỗi: NUMERIC(5, 2) chỉ chứa tối đa 999.99.
SELECT 999.995::NUMERIC(5, 2);
~~~

PostgreSQL cố làm tròn về hai chữ số thành `1000.00`, nhưng kết quả cần bốn chữ số phần nguyên, vượt giới hạn ba chữ số; câu lệnh này phát sinh lỗi tràn giá trị số.

### 3.4. Dung lượng và hiệu năng

Kiểu `NUMERIC/DECIMAL` có thể cần nhiều dung lượng và phép toán tốn chi phí hơn số dấu phẩy động cố định độ dài. Đổi lại, nó cung cấp ngữ nghĩa thập phân rất hữu ích cho số tiền, thuế, đơn giá hoặc đại lượng có quy tắc lượng tử hóa cố định.

Không nên chọn kiểu chỉ dựa trên kết luận “kiểu nào nhanh hơn”. Đối với dữ liệu quan trọng, **độ đúng của kết quả, quy tắc làm tròn và kiểm tra toàn vẹn** cần được xác định trước; hiệu năng mới được đánh giá theo khối lượng và truy vấn thực tế.

## 4. Số dấu phẩy động: REAL, FLOAT và DOUBLE PRECISION

### 4.1. Cơ chế biểu diễn

Số dấu phẩy động nhị phân có thể hình dung gần đúng dưới dạng:

\[
x=(-1)^{\text{sign}}\times \text{significand}\times 2^{\text{exponent}}
\]

Một phần bit biểu diễn dấu, một phần cho **số mũ** và phần còn lại cho **độ chính xác phần trị**. Do số bit hữu hạn, máy tính chỉ lưu được một tập các giá trị rời rạc; giá trị nằm giữa hai số biểu diễn được sẽ được làm tròn.

Những kiểu thường gặp:

| Kiểu SQL thường gặp | Biểu diễn thông dụng | Độ chính xác gần đúng | Nhận xét |
|---|---|---|---|
| `REAL` | IEEE 754 binary32 (32 bit) | Khoảng 6–7 chữ số thập phân có nghĩa | Ít dung lượng hơn, sai số biểu diễn tương đối lớn hơn. |
| `DOUBLE PRECISION` | IEEE 754 binary64 (64 bit) | Khoảng 15–17 chữ số thập phân có nghĩa | Thường được ưu tiên cho số đo/tính toán cần độ chính xác cao hơn `REAL`. |
| `FLOAT(p)` | Tùy DBMS và cách hiểu `p` | Phụ thuộc cấu hình/triển khai | **Không** mặc định `FLOAT` là số thập phân chính xác hay luôn cùng kích thước giữa các hệ. |

Các con số trên mô tả cách triển khai **phổ biến** theo chuẩn IEEE 754; cần tra kiểu và khả năng cụ thể của hệ quản trị đang dùng. Độ chính xác “15–17 chữ số” cũng không có nghĩa mọi số thập phân có 15 chữ số đều được biểu diễn chính xác.

### 4.2. Tại sao `0.1 + 0.2 = 0.3` có thể cho false?

Hãy buộc PostgreSQL thực hiện phép tính bằng `DOUBLE PRECISION`:

~~~sql
SELECT
    0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
        AS approximate_sum,
    (
      0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
      = 0.3::DOUBLE PRECISION
    ) AS exact_float_comparison;
~~~

Với số dấu phẩy động nhị phân 64 bit thông dụng, phép cộng cho giá trị gần `0.30000000000000004` và phép so sánh chính xác với biểu diễn float của `0.3` cho **false**. Cách DBMS *hiển thị* số có thể làm tròn bớt chữ số, nên một cột được in thành `0.3` chưa chứng minh hai giá trị có cùng bit.

Lưu ý: trong PostgreSQL, các literal như `0.1` thường bắt đầu theo đường xử lý số thập phân `numeric`; phải chỉ rõ `::DOUBLE PRECISION` để minh họa phép toán dấu phẩy động. Ngược lại:

~~~sql
SELECT
    0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC
        AS exact_decimal_comparison;
~~~

cho `true` trong ví dụ.

**Bài học không phải là “float luôn tính sai”**. Float thực hiện phép toán trên các giá trị **gần đúng có thể biểu diễn**, tuân theo quy tắc làm tròn của nó. Với số đo có sai số đầu vào, một chênh lệch rất nhỏ do biểu diễn có thể không ảnh hưởng đến kết luận thực tế.

### 4.3. Độ chính xác tương đối và khoảng giá trị

Khi giá trị có độ lớn rất khác nhau, khoảng cách giữa hai số float biểu diễn được ở vùng gần chúng cũng thay đổi. Dưới cùng một độ chính xác phần trị, các số lớn thường có **bước phân giải tuyệt đối** lớn hơn.

Ví dụ với kiểu `DOUBLE PRECISION` thông dụng:

~~~sql
SELECT
    10000000000000000::DOUBLE PRECISION
      + 1::DOUBLE PRECISION AS result_with_one;
~~~

Giá trị trả về có thể vẫn là `10000000000000000`: thêm một đơn vị vào một số đủ lớn **không tạo khác biệt biểu diễn được** ở độ chính xác binary64.

Điều này khác với `NUMERIC` nếu số có đủ độ chính xác và không tràn:

~~~sql
SELECT 10000000000000000::NUMERIC + 1::NUMERIC
    AS exact_result;
~~~

Kết quả thập phân chính xác là `10000000000000001`.

### 4.4. Thứ tự phép toán có thể làm thay đổi kết quả

Với số thực toán học:

\[
(a+b)+c=a+(b+c)
\]

Nhưng phép toán float có làm tròn sau từng bước, vì vậy phép cộng **không nhất thiết có tính kết hợp** trong thực tế:

~~~sql
SELECT
    (
      (1e16::DOUBLE PRECISION + (-1e16)::DOUBLE PRECISION)
        + 1::DOUBLE PRECISION
    ) AS left_grouping,
    (
      1e16::DOUBLE PRECISION
        + ((-1e16)::DOUBLE PRECISION + 1::DOUBLE PRECISION)
    ) AS right_grouping;
~~~

Trên biểu diễn binary64 thông dụng, `left_grouping` cho `1` còn `right_grouping` cho `0`. Vì vậy, việc thay đổi kế hoạch chạy, thứ tự cộng, tổng hợp song song hoặc phép tính trung gian có thể làm **kết quả float thay đổi đôi chút**, nhất là khi cộng rất nhiều số lớn và nhỏ hoặc các số gần triệt tiêu nhau.

### 4.5. So sánh float theo dung sai

Khi muốn kiểm tra hai kết quả **gần nhau về số học**, dùng quy tắc dung sai được chọn cho bài toán thay vì so sánh `=` tuyệt đối:

\[
|a-b|\ \leq\ \max\left(
\varepsilon_{\mathrm{abs}},
\varepsilon_{\mathrm{rel}}\times\max(|a|,|b|)
\right)
\]

Trong đó:

- `ε_abs` (*absolute tolerance*) xử lý các giá trị gần 0.
- `ε_rel` (*relative tolerance*) giới hạn sai số theo độ lớn của các giá trị.
- Các ngưỡng phải được chọn theo **đơn vị, độ phân giải cảm biến và yêu cầu nghiệp vụ**, không có một epsilon đúng cho mọi hệ thống.

Ví dụ minh họa với dung sai tuyệt đối rất nhỏ:

~~~sql
SELECT ABS(
         (0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION)
           - 0.3::DOUBLE PRECISION
       ) < 1e-12::DOUBLE PRECISION AS close_enough;
~~~

Kết quả thường là `true`. Tuy nhiên, **dung sai không phù hợp để làm khóa chính, xác nhận hai mã định danh bằng nhau, hay sửa sai cho phép tính tiền**; ở các bài toán đó cần kiểu số và quy tắc so sánh chính xác theo nghiệp vụ.

### 4.6. Một số giới hạn khác

- **Tràn số (overflow):** kết quả có độ lớn vượt khả năng biểu diễn; hành vi có thể là lỗi hoặc giá trị vô cực tùy DBMS và phép toán.
- **Số rất nhỏ (underflow):** kết quả rất gần 0 có thể mất độ chính xác hoặc bị làm tròn về 0.
- **`NaN` và vô cực:** một số triển khai floating-point hỗ trợ các giá trị đặc biệt; quy tắc so sánh, sắp xếp và lưu vào DBMS không hoàn toàn đồng nhất giữa các sản phẩm.
- **Chuyển sang kiểu chính xác sau phép tính:** ép một kết quả float đã sai lệch sang `NUMERIC` không tự khôi phục được phần thông tin ban đầu đã mất. Cần chuyển từ **nguồn dữ liệu thập phân gốc** nếu yêu cầu lưu chính xác.

## 5. So sánh tổng hợp

| Tiêu chí | `DECIMAL` / `NUMERIC` | `REAL` / `DOUBLE PRECISION` |
|---|---|---|
| **Mục tiêu** | Biểu diễn số thập phân hữu hạn chính xác trong giới hạn kiểu | Biểu diễn xấp xỉ các giá trị trên dải độ lớn rộng |
| **Cơ chế phổ biến** | Số học thập phân có độ chính xác/scale khai báo hoặc giới hạn triển khai | Số học dấu phẩy động nhị phân, độ chính xác phần trị hữu hạn |
| **Giá trị `0.1`** | Có thể lưu chính xác | Thường phải lưu giá trị nhị phân gần đúng |
| **`p, s`** | Có ý nghĩa với cách khai báo độ chính xác/scale | Không có cùng ý nghĩa; precision float thường theo bit |
| **Kết quả phép tính** | Cộng/trừ/nhân hữu hạn có thể chính xác trong phạm vi; chia có thể cần làm tròn | Có thể có sai số làm tròn và phụ thuộc thứ tự tính |
| **So sánh bằng** | Phù hợp khi hai giá trị được chuẩn hóa về cùng quy ước thập phân | Không nên giả định hai kết quả tính toán gần nhau sẽ `=` |
| **Lưu trữ & hiệu năng** | Thường linh hoạt, có thể tốn tài nguyên hơn | Kích thước cố định thông dụng, hiệu quả cho nhiều phép toán số |
| **Phù hợp** | Giá, tiền, thuế, tỷ lệ cần số chữ số thập phân rõ | Nhiệt độ, tọa độ, mô phỏng, đo lường, phân tích khoa học |
| **Nguy cơ nổi bật** | Chọn sai `p,s`, tràn sau làm tròn, quy tắc rounding thiếu thống nhất | Sai số nhị phân, mất chữ số có nghĩa, so sánh tuyệt đối, thứ tự tổng hợp |

## 6. Chọn kiểu dữ liệu theo nghiệp vụ

Không phải cứ thấy dấu thập phân là chọn `FLOAT`, cũng không phải mọi giá trị đều cần `NUMERIC`. Cần xem giá trị **được tạo ra từ đâu, chấp nhận sai số nào và được dùng để làm gì**.

| Trường dữ liệu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Đơn giá sản phẩm | `NUMERIC(14, 4)` hoặc scale được nghiệp vụ quy định | Giá và mức chia nhỏ có ý nghĩa thập phân; có thể cần giữ nhiều hơn hai chữ số trước khi làm tròn hóa đơn. |
| Tổng tiền giao dịch | `NUMERIC(18, 2)` nếu tiền tệ và quy tắc làm tròn cho phép 2 chữ số | Cần khả năng cộng, kiểm soát và đối soát chính xác trong phạm vi định nghĩa. |
| Số tiền ở đơn vị nhỏ nhất | `BIGINT` khi đơn vị cố định và có giới hạn rõ | Một lựa chọn chính xác khác; ví dụ lưu số **đồng** hoặc số **cent**, nhưng phải lưu/biết loại tiền. |
| Tỷ lệ thuế/chiết khấu | `NUMERIC(9, 6)` hoặc scale phù hợp | Hạn chế sai số trước bước làm tròn số tiền; cần thêm kiểm tra khoảng giá trị. |
| Tỷ giá ngoại tệ | `NUMERIC(p, s)` với scale đủ cho quy trình | Tính toán trung gian thường cần nhiều chữ số hơn số tiền hiển thị. |
| Nhiệt độ từ cảm biến | `DOUBLE PRECISION` hoặc `REAL` tùy yêu cầu | Giá trị đo vốn có sai số; cần cân đối độ phân giải, dung lượng và tốc độ. |
| Tọa độ, mô phỏng, tính toán số | `DOUBLE PRECISION` trong nhiều ứng dụng | Dải giá trị và phép toán số quan trọng; phải thiết lập ngưỡng sai số. |
| Mã đơn, số đếm bản ghi | `INTEGER` / `BIGINT` | Đây là số nguyên hoặc định danh; không nên dùng float gây mất độ chính xác với giá trị lớn. |

### 6.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Giá trị cần lưu"] --> B{"Có phải định danh<br/>hoặc số đếm nguyên?"}
    B -->|Có| C["INTEGER / BIGINT<br/>với ràng buộc phù hợp"]
    B -->|Không| D{"Cần chính xác theo<br/>bước thập phân / đối soát?"}
    D -->|Có| E["DECIMAL / NUMERIC<br/>chọn p, s và quy tắc làm tròn"]
    D -->|Không| F{"Là số đo / tính toán<br/>chấp nhận sai số?"}
    F -->|Có| G["REAL / DOUBLE PRECISION<br/>đánh giá độ chính xác"]
    F -->|Chưa rõ| H["Làm rõ đơn vị, phạm vi,<br/>sai số và cách sử dụng"]
~~~

**Không chọn kiểu trước khi biết đơn vị.** Ví dụ “tổng tiền = 1500” không cho biết đó là 1.500 đồng, 1.500 cent hay 1.500 đơn vị tiền khác. Nếu hệ thống hỗ trợ nhiều tiền tệ, nên lưu **mã tiền tệ** và quy tắc quy đổi/làm tròn phù hợp.

## 7. Ví dụ thực hành: hóa đơn và cảm biến

### 7.1. Thiết kế bảng hóa đơn bằng NUMERIC

Giả sử một dòng hóa đơn có số lượng cho phép ba chữ số thập phân, đơn giá cần bốn chữ số và thuế suất được lưu theo tỷ lệ từ 0 đến 1.

~~~sql
CREATE TABLE invoice_lines (
    line_id    BIGINT PRIMARY KEY,
    quantity   NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 4) NOT NULL CHECK (unit_price >= 0),
    tax_rate   NUMERIC(7, 6) NOT NULL
               CHECK (tax_rate BETWEEN 0 AND 1)
);

INSERT INTO invoice_lines (line_id, quantity, unit_price, tax_rate)
VALUES
    (1, 3.000, 19.9950, 0.080000),
    (2, 2.000, 10.1000, 0.100000);
~~~

Tính tổng của mỗi dòng, làm tròn ở bước cuối theo **quy ước minh họa** là hai chữ số thập phân:

~~~sql
SELECT
    line_id,
    quantity,
    unit_price,
    tax_rate,
    quantity * unit_price AS subtotal_before_tax,
    ROUND(quantity * unit_price * (1 + tax_rate), 2)
        AS total_with_tax
FROM invoice_lines
ORDER BY line_id;
~~~

Với dòng 1:

\[
\text{Tạm tính}=3{,}000 \times 19{,}9950=59{,}9850
\]

\[
\text{Sau thuế}=59{,}9850 \times 1{,}080000
=64{,}7838 \xrightarrow{\text{làm tròn 2 chữ số}} 64{,}78
\]

Ví dụ làm rõ lý do **không nên làm tròn đơn giá quá sớm**. Nếu đổi `19.9950` thành `20.00` trước khi nhân số lượng, kết quả sẽ khác. Trong hệ thống thật, việc làm tròn thuế theo dòng hay theo tổng hóa đơn, thời điểm tính giảm giá và đơn vị tiền tệ phải theo **quy tắc kế toán/pháp lý và hợp đồng nghiệp vụ**; ví dụ chỉ minh họa một cách tính.

### 7.2. Bảng số đo bằng DOUBLE PRECISION

~~~sql
CREATE TABLE sensor_readings (
    reading_id    BIGINT PRIMARY KEY,
    measured_at   TIMESTAMPTZ NOT NULL,
    temperature_c DOUBLE PRECISION NOT NULL
);

INSERT INTO sensor_readings (reading_id, measured_at, temperature_c)
VALUES
    (1, '2026-12-01 08:00:00+07', 23.687514),
    (2, '2026-12-01 08:01:00+07', 23.687519),
    (3, '2026-12-01 08:02:00+07', 23.687510);

SELECT
    COUNT(*) AS readings_count,
    AVG(temperature_c) AS avg_temperature,
    MIN(temperature_c) AS min_temperature,
    MAX(temperature_c) AS max_temperature
FROM sensor_readings;
~~~

Số đo có thể đã chịu sai số cảm biến từ trước khi nhập DBMS. Vì vậy, `DOUBLE PRECISION` thường phù hợp, nhưng **số chữ số được lưu không chứng minh độ chính xác thiết bị**. Khi hiển thị trung bình đến `0.1°C`, có thể áp dụng làm tròn ở tầng trình bày theo yêu cầu.

### 7.3. Không ép kiểu một cách tùy tiện

~~~sql
-- Giữ phép tính ở miền thập phân trước khi định dạng kết quả.
SELECT ROUND(
    (19.9950::NUMERIC * 3::NUMERIC) * 1.08::NUMERIC,
    2
) AS total_decimal;

-- Khi chuyển trung gian sang DOUBLE PRECISION,
-- phép tính bắt đầu chịu sai số biểu diễn kiểu float.
SELECT (
    19.9950::DOUBLE PRECISION * 3::DOUBLE PRECISION
) * 1.08::DOUBLE PRECISION AS total_float;
~~~

Hai truy vấn có thể cho cách hiển thị trông rất giống nhau, nhưng **không có cùng bảo đảm biểu diễn**. Không nên sử dụng kết quả `total_float` để đối soát như một giá trị tiền chính xác.

## 8. Các lỗi thiết kế và truy vấn thường gặp

### 8.1. Dùng phép so sánh tuyệt đối với float

~~~sql
-- Dễ bất ngờ vì sai số biểu diễn nhị phân.
SELECT 0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
       = 0.3::DOUBLE PRECISION AS exactly_equal;
~~~

Với phép đo, chọn dung sai phù hợp. Với tiền, chuyển sang kiểu biểu diễn thập phân hoặc số nguyên đơn vị nhỏ nhất **ngay từ đầu**, không chữa bằng cách tùy tiện đặt epsilon.

### 8.2. Hiểu nhầm `NUMERIC(p, s)` là “lưu đủ mọi giá trị”

`NUMERIC(6, 2)` không thể chứa vô hạn chữ số phần nguyên; nó chỉ có tối đa bốn chữ số trước dấu thập phân. Hơn nữa, giá trị nhiều chữ số phần thập phân có thể bị làm tròn. Phải ước lượng **giá trị lớn nhất, nhỏ nhất, số chữ số phần thập phân và kết quả trung gian**.

### 8.3. Làm tròn không nhất quán giữa các tầng

Ứng dụng có thể tính tiền trước khi ghi DBMS, DBMS có thể tính lại khi tổng hợp, còn hệ thống báo cáo có thể tiếp tục làm tròn. Nếu mỗi nơi áp dụng một quy tắc, sẽ phát sinh chênh lệch.

Nên xác định rõ:

1. **Đơn vị lưu trữ:** đồng, cent, đơn vị đo hoặc tỷ lệ.
2. **Độ chính xác trung gian:** bao nhiêu chữ số được giữ khi nhân/chia.
3. **Điểm làm tròn:** theo dòng hóa đơn, theo khoản thuế, theo tổng đơn hay khi hiển thị.
4. **Quy tắc làm tròn:** làm tròn nửa ra xa 0, nửa về số chẵn, làm tròn xuống hoặc chính sách khác.
5. **Quy tắc đối soát:** hai hệ thống phải so sánh cùng đơn vị và cùng bước tính.

### 8.4. Truyền dữ liệu qua API làm mất ý nghĩa kiểu

Một ứng dụng dùng số dấu phẩy động nhị phân để đọc tiền từ JSON có thể **đưa sai số vào dữ liệu trước khi ghi** `NUMERIC`. Ví dụ trong JavaScript, kiểu `Number` thông thường dùng binary64, không phải decimal chính xác.

Các lựa chọn thường dùng là:

- Truyền số tiền bằng **số nguyên đơn vị nhỏ nhất** kèm mã tiền và quy ước đơn vị.
- Truyền giá trị thập phân dưới dạng **chuỗi có hợp đồng định dạng rõ** (ví dụ `"19.99"`), sau đó dùng thư viện decimal hoặc parser chính xác ở bên nhận.
- Sử dụng cơ chế serializing/driver hỗ trợ kiểu decimal, không âm thầm ép thành float.

Không có phương án nào tự bảo đảm đầy đủ ràng buộc nghiệp vụ. Cần kiểm tra thêm phạm vi, dấu, mã tiền tệ và độ chính xác.

### 8.5. Dùng FLOAT cho khóa, đếm hoặc điều kiện UNIQUE

Định danh và số lượng bản ghi nên dùng kiểu nguyên như `BIGINT` khi phù hợp. Float có thể không phân biệt được hai số nguyên lớn khác nhau; việc dùng float làm khóa hoặc đếm có thể gây lỗi tìm kiếm và đối soát.

### 8.6. Cho rằng mọi DBMS xử lý DECIMAL giống PostgreSQL

Các hệ quản trị có thể khác nhau về giới hạn `p,s`, chế độ làm tròn, cú pháp cast, phép chia, phép toán với literal và kiểu dữ liệu trả về của `SUM/AVG`. Ví dụ, SQLite có cơ chế *type affinity* nên việc viết tên kiểu `DECIMAL(10,2)` không tự đem lại cùng bảo đảm fixed-decimal như PostgreSQL hoặc một DBMS có kiểu DECIMAL thực sự.

Khi cần chuyển hệ quản trị, kiểm tra **kiểu cột thực tế, ràng buộc, driver, truy vấn và kết quả phép toán biên**, thay vì chỉ giữ nguyên văn bản khai báo kiểu.

## 9. Quy trình kiểm tra trước khi đưa vào vận hành

Trước khi quyết định kiểu dữ liệu cho một thuộc tính số:

| Câu hỏi kiểm tra | Vì sao cần hỏi |
|---|---|
| Giá trị biểu diễn **đại lượng gì**, theo **đơn vị** nào? | Tránh nhập tiền, phần trăm hay số đo như các con số không có ngữ nghĩa. |
| Khoảng giá trị nhỏ nhất, lớn nhất là bao nhiêu? | Chọn giới hạn kiểu và `precision` đủ lớn, tránh overflow. |
| Cần bao nhiêu chữ số sau dấu thập phân? | Chọn `scale` hoặc độ phân giải float phù hợp. |
| Có phải **đối soát chính xác** hay chấp nhận sai số? | Quyết định giữa decimal, số nguyên đơn vị nhỏ nhất và float. |
| Phép tính nào diễn ra **trước khi lưu** và **trước khi hiển thị**? | Tránh mất độ chính xác và làm tròn quá sớm. |
| Dữ liệu đi qua ngôn ngữ lập trình/API/driver nào? | Kiểm tra chuyển kiểu và serialization ở mỗi ranh giới. |
| Cần lọc, nhóm, JOIN hay đặt UNIQUE theo giá trị số không? | Đánh giá cách so sánh, tính nhất quán và chỉ mục. |
| Có thay đổi DBMS hoặc chạy tổng hợp song song không? | Kiểm tra tính di động của phép toán và sai số float. |

### Các ca thử SQL gợi ý

~~~sql
-- 1. Decimal chính xác
SELECT 0.1::NUMERIC + 0.2::NUMERIC = 0.3::NUMERIC AS decimal_ok;

-- 2. Float nhị phân gần đúng
SELECT 0.1::DOUBLE PRECISION + 0.2::DOUBLE PRECISION
       = 0.3::DOUBLE PRECISION AS float_equal;

-- 3. Làm tròn scale
SELECT 12.345::NUMERIC(6, 2) AS scaled_value;

-- 4. Mất bước phân giải tuyệt đối khi số lớn
SELECT 10000000000000000::DOUBLE PRECISION
       + 1::DOUBLE PRECISION AS large_plus_one;

-- 5. Kiểm tra kiểu trả về của literal trong PostgreSQL
SELECT pg_typeof(0.1) AS literal_type;
~~~

Với PostgreSQL thông dụng, kết quả dự kiến lần lượt là `true`, `false`, `12.35`, số float gần `10000000000000000` và kiểu `numeric`. Hãy chạy trên hệ quản trị đang sử dụng để nhận diện khác biệt thay vì mặc định mọi sản phẩm giống nhau.

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Một trường `unit_price NUMERIC(10, 2)` có tối đa bao nhiêu chữ số phần nguyên? Giá trị `123456789.99` có lưu vừa không?

**Đáp án:** tối đa **8** chữ số phần nguyên; `123456789.99` có **9** chữ số phần nguyên nên vượt phạm vi.

**Câu 2.** Vì sao `0.1` có thể được lưu chính xác trong `NUMERIC` nhưng lại thường gần đúng trong `DOUBLE PRECISION`?

**Đáp án:** `0.1` là phân số thập phân hữu hạn nhưng là phân số nhị phân vô hạn tuần hoàn. Float hữu hạn bit phải lấy giá trị gần nhất có thể biểu diễn.

**Câu 3.** Nên chọn kiểu gì để lưu tổng tiền hóa đơn và số đo nhiệt độ từ cảm biến? Giải thích.

**Gợi ý:** tổng tiền thường dùng `NUMERIC/DECIMAL` hoặc số nguyên đơn vị nhỏ nhất với quy tắc làm tròn rõ ràng; số đo thường có thể dùng `REAL/DOUBLE PRECISION` theo yêu cầu độ phân giải và sai số.

**Câu 4.** Dùng `ROUND(x, 2)` có đủ bảo đảm phép tính tiền đúng trong mọi trường hợp không?

**Đáp án:** không. Còn phải chọn kiểu biểu diễn đúng, định nghĩa đơn vị, thời điểm làm tròn, quy tắc làm tròn, thuế, chiết khấu và cách truyền dữ liệu.

**Câu 5.** Hai tổng hợp `SUM` trên cùng dữ liệu float chạy theo hai thứ tự khác nhau có thể chênh lệch ít chữ số cuối không?

**Đáp án:** có. Phép cộng float có làm tròn ở từng bước và không nhất thiết kết hợp tuyệt đối; thứ tự thực hiện có thể ảnh hưởng kết quả.

**Câu 6.** Một API gửi `"19.995"` để tính giá tiền cuối. Có nên ép ngay thành float rồi làm tròn hai chữ số không?

**Gợi ý:** nên giữ biểu diễn thập phân chính xác nếu tiền tệ/đơn giá yêu cầu vậy; dùng parser decimal và áp dụng quy tắc làm tròn tại bước đã thống nhất. Việc dùng float có thể đưa thêm sai số nhị phân.

## 11. Ghi nhớ

1. **DECIMAL/NUMERIC** biểu diễn các giá trị thập phân hữu hạn chính xác **trong phạm vi kiểu**; phải chọn đúng `precision`, `scale`, đơn vị và quy tắc làm tròn.
2. **REAL/DOUBLE PRECISION** biểu diễn gần đúng nhiều số thực bằng dấu phẩy động nhị phân; rất hữu ích cho đo lường và tính toán nhưng không phù hợp để đối soát tiền như số thập phân chính xác.
3. **0.1 + 0.2** có thể khác 0.3 theo so sánh float tuyệt đối; phép cộng nhiều số float có thể phụ thuộc thứ tự tính.
4. Với dữ liệu tài chính, tính nhất quán cần được bảo đảm **từ đầu vào, API, ứng dụng, DBMS đến báo cáo**, không chỉ nhờ khai báo kiểu cột.
5. Chọn kiểu theo **ngữ nghĩa và độ chính xác cần thiết**: số nguyên cho mã/số đếm, decimal hoặc số nguyên đơn vị nhỏ nhất cho tiền, float cho số đo chấp nhận sai số.
