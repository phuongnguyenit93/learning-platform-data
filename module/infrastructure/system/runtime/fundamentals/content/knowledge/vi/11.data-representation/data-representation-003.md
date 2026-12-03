# Số dấu phẩy động, độ chính xác và các giá trị đặc biệt

## Mục tiêu học tập

Trong chương **Biểu diễn dữ liệu** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Giải thích cách số dấu phẩy động biểu diễn số thực bằng dấu, số mũ và phần trị.
2. Hiểu vì sao nhiều số thập phân không có biểu diễn nhị phân hữu hạn, và vì sao phép tính có thể tạo sai số làm tròn.
3. Phân biệt độ chính xác, độ phân giải, ULP, sai số tuyệt đối và sai số tương đối.
4. Nhận diện số chuẩn hóa, số dưới chuẩn, số 0 có dấu, vô cực và NaN.
5. Dự đoán ảnh hưởng của làm tròn, tràn, hụt dưới, triệt tiêu và thứ tự phép tính.
6. Chọn cách so sánh, tích lũy, truyền tải và kiểm thử số phù hợp với yêu cầu của chương trình.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Bài sử dụng IEEE 754 làm mô hình phổ biến để giải thích, nhưng không giả định mọi thiết bị, định dạng tệp, thư viện hay phép toán đều có cùng kiểu số hoặc cùng chế độ làm tròn.

## 1. Số dấu phẩy động giải quyết vấn đề gì?

Chương trình thường cần biểu diễn đại lượng có phần lẻ hoặc phạm vi rất rộng: khoảng cách, thời gian, tốc độ, nhiệt độ, xác suất, kết quả đo hoặc giá trị trung gian trong tính toán khoa học. Số nguyên có độ chính xác tuyệt đối trong phạm vi biểu diễn, nhưng không thể trực tiếp biểu diễn mọi phần lẻ. Một cách phổ biến là dùng **số dấu phẩy động (floating-point number)**.

Số dấu phẩy động lưu một số hữu hạn bit để xấp xỉ một tập giá trị rất rộng. Thay vì lưu từng chữ số thập phân, biểu diễn thường gồm:

- **Dấu (sign):** số dương hay âm.
- **Số mũ (exponent):** quy mô hoặc bậc của giá trị.
- **Phần trị (significand, còn gọi là coefficient/mantissa trong một số tài liệu):** các chữ số có nghĩa.

Ý tưởng gần với ký pháp khoa học:

~~~text
6.25 × 10^3
6.25 × 10^-3
~~~

Với biểu diễn nhị phân, cơ số thường là 2:

~~~text
1.101 × 2^4
1.101 × 2^-4
~~~

Số mũ cho phép một số bit phần trị đại diện cả số rất lớn lẫn rất nhỏ. Đổi lại, **các giá trị không nằm đúng trên lưới biểu diễn phải được làm tròn** về một giá trị có thể lưu.

## 2. Cấu trúc IEEE 754: dấu, số mũ và phần phân số

IEEE 754 định nghĩa nhiều định dạng dấu phẩy động và quy tắc cho các phép toán. Hai định dạng nhị phân thường gặp là binary32 và binary64:

| Định dạng | Tổng số bit | Bit dấu | Bit số mũ | Bit phần phân số lưu trữ | Độ chính xác phần trị của số chuẩn hóa |
| --- | ---: | ---: | ---: | ---: | ---: |
| **binary32** | 32 | 1 | 8 | 23 | 24 bit có nghĩa (có bit 1 ẩn) |
| **binary64** | 64 | 1 | 11 | 52 | 53 bit có nghĩa (có bit 1 ẩn) |

Trong số chuẩn hóa, bit đầu tiên của phần trị ở cơ số 2 luôn bằng 1 nên thường không cần lưu trực tiếp; nó được gọi là **bit ẩn (implicit leading bit)**. Vì vậy binary32 có 24 bit chính xác phần trị, dù trường fraction chỉ chiếm 23 bit.

### Cách tính giá trị số chuẩn hóa

Với định dạng nhị phân có số mũ lưu trữ khác toàn 0 và khác toàn 1:

\[
x = (-1)^s \times (1.f)_2 \times 2^{e-\text{bias}}
\]

Trong đó:

- \(s\) là bit dấu: 0 cho dương, 1 cho âm.
- \(f\) là trường phần phân số; \((1.f)_2\) là phần trị nhị phân có bit 1 đứng đầu.
- \(e\) là số mũ lưu trong bit.
- **bias** là độ lệch số mũ, dùng để lưu số mũ có thể âm trong trường bit không dấu.

Với binary32, bias là 127; với binary64, bias là 1023.

Ví dụ một số nhị phân chuẩn hóa:

~~~text
1.101₂ × 2³
= (1 + 1/2 + 0/4 + 1/8) × 8
= 1.625 × 8
= 13
~~~

Nếu đổi dấu, cùng phần trị và số mũ đó biểu diễn -13.

### Các mẫu bit đặc biệt

Không phải mọi mẫu bit đều dùng công thức số chuẩn hóa:

| Trường số mũ | Trường fraction | Loại giá trị |
| --- | --- | --- |
| Toàn bit 0 | Toàn bit 0 | +0 hoặc -0, tùy bit dấu |
| Toàn bit 0 | Khác 0 | Số dưới chuẩn (subnormal), hoặc denormal trong thuật ngữ cũ |
| Không phải toàn 0 hoặc toàn 1 | Bất kỳ | Số hữu hạn chuẩn hóa |
| Toàn bit 1 | Toàn bit 0 | +Infinity hoặc -Infinity, tùy bit dấu |
| Toàn bit 1 | Khác 0 | NaN (Not a Number) |

Những mẫu đặc biệt giúp định dạng biểu diễn được giá trị ngoài phạm vi hữu hạn và xử lý một số trường hợp biên mà không phải dùng thêm kiểu dữ liệu riêng.

## 3. Vì sao 0.1 không biểu diễn chính xác trong nhị phân?

Trong hệ thập phân, 0.1 có biểu diễn hữu hạn. Trong hệ nhị phân, phân số này là:

\[
0.1_{10} = 0.0001100110011\ldots_2
\]

Chuỗi bit lặp vô hạn nên định dạng có số bit hữu hạn không thể lưu chính xác. Giá trị được làm tròn đến số nhị phân biểu diễn được gần nhất theo chế độ làm tròn đang áp dụng.

Một phân số hữu tỉ tối giản có biểu diễn nhị phân hữu hạn **khi và chỉ khi mẫu số của nó là lũy thừa của 2**. Chẳng hạn:

| Giá trị thập phân | Biểu diễn nhị phân | Có hữu hạn? |
| --- | --- | --- |
| 0.5 | 0.1₂ | Có |
| 0.25 | 0.01₂ | Có |
| 0.125 | 0.001₂ | Có |
| 0.1 | 0.000110011...₂ | Không |
| 0.2 | 0.00110011...₂ | Không |
| 0.3 | 0.01001100...₂ | Không |

Do đó, phép tính dấu phẩy động 0.1 + 0.2 có thể cho kết quả gần 0.3, nhưng không nhất thiết bằng chính xác giá trị dấu phẩy động được tạo ra khi ghi giá trị 0.3. Đây là đặc tính của biểu diễn hữu hạn, không phải lỗi riêng của một ngôn ngữ.

### Giá trị lưu trữ và giá trị hiển thị

Một công cụ có thể hiển thị số ngắn như 0.1 dù bên trong lưu một giá trị nhị phân gần nó. Bộ định dạng thường chọn chuỗi thập phân ngắn nhất có thể chuyển ngược về đúng mẫu bit ban đầu. Vì thế:

- Chuỗi hiển thị không nhất thiết cho thấy toàn bộ bit thực tế.
- Hai số có biểu diễn khác nhau có thể được in thành chuỗi giống nhau nếu định dạng quá ít chữ số.
- In nhiều chữ số hơn có thể làm lộ sai số biểu diễn, nhưng không làm thay đổi giá trị đang lưu.
- Chuyển số sang văn bản rồi phân tích lại có thể làm mất độ chính xác nếu số chữ số hoặc định dạng không đủ.

## 4. Độ chính xác và độ phân giải không cố định trên toàn trục số

Số dấu phẩy động có **độ chính xác hữu hạn**. Với cùng một định dạng, số bit có nghĩa gần như cố định, nhưng khoảng cách giữa các giá trị biểu diễn được thay đổi theo độ lớn của số.

Ở vùng giá trị nhỏ, các số biểu diễn được nằm gần nhau. Ở vùng giá trị lớn, khoảng cách tăng lên. Điều này khác với số nguyên có bước tăng luôn là 1 trong phạm vi hợp lệ.

### Ví dụ về khoảng cách giữa các số liên tiếp

Với binary64:

- Từ 1 đến số biểu diễn kế tiếp phía trên có khoảng cách \(2^{-52}\).
- Quanh \(2^{52}\), khoảng cách giữa các số biểu diễn được là 1.
- Quanh \(2^{53}\), khoảng cách giữa các số biểu diễn được là 2.

Vì vậy, binary64 có thể biểu diễn chính xác mọi số nguyên trong đoạn \([-2^{53}, 2^{53}]\), nhưng không thể biểu diễn chính xác **mọi số nguyên** lớn hơn ngưỡng đó. Ví dụ, một số nguyên lẻ đủ lớn có thể bị làm tròn thành số chẵn gần nó.

Với binary32, giới hạn tương ứng cho mọi số nguyên liên tiếp là ±2^24.

## 5. ULP, sai số tuyệt đối và sai số tương đối

Ba khái niệm này giúp mô tả sai số chính xác hơn:

| Khái niệm | Ý nghĩa | Dùng để trả lời |
| --- | --- | --- |
| **ULP (unit in the last place)** | Khoảng cách giữa các giá trị biểu diễn liền kề tại vùng đang xét, theo quy ước đo ULP | Kết quả lệch bao nhiêu đơn vị ở chữ số có nghĩa cuối? |
| **Sai số tuyệt đối** | \(|x_{\text{gần đúng}} - x_{\text{tham chiếu}}|\) | Giá trị lệch bao nhiêu đơn vị đo? |
| **Sai số tương đối** | Sai số tuyệt đối chia cho độ lớn của giá trị tham chiếu, khi phép chia có ý nghĩa | Sai số lớn bao nhiêu so với quy mô giá trị? |

ULP thay đổi theo bậc của số; ở ranh giới lũy thừa của 2, khoảng cách phía dưới và phía trên có thể khác nhau. Cách đếm ULP giữa số âm, số dương và NaN còn cần quy ước thứ tự bit cụ thể.

### Ví dụ trực quan

Giả sử hai phép đo có cùng sai số tuyệt đối 0.001:

| Giá trị tham chiếu | Sai số tuyệt đối | Sai số tương đối |
| ---: | ---: | ---: |
| 1 | 0.001 | 0.1% |
| 1000 | 0.001 | 0.0001% |

Cùng một sai số tuyệt đối có thể rất đáng kể với đại lượng nhỏ nhưng không đáng kể với đại lượng lớn. Ngược lại, sai số tương đối trở nên khó diễn giải khi giá trị tham chiếu gần 0; khi đó cần một ngưỡng tuyệt đối hoặc một tiêu chí hỗn hợp.

### Chọn ngưỡng so sánh

Một phép so sánh gần đúng thường dùng cả ngưỡng tuyệt đối và tương đối:

\[
|a-b| \leq \max(\varepsilon_{\text{abs}},
\varepsilon_{\text{rel}}\times\max(|a|,|b|))
\]

Trong đó:

- \(\varepsilon_{\text{abs}}\) xử lý vùng gần 0.
- \(\varepsilon_{\text{rel}}\) xử lý sai số theo tỷ lệ với độ lớn.

Không có một epsilon phù hợp cho mọi bài toán. Ngưỡng cần dựa vào đơn vị đo, độ chính xác cảm biến, sai số tích lũy, quy mô giá trị và yêu cầu nghiệp vụ. Nếu cần so sánh chính xác cấu trúc bit, hãy dùng phép so sánh bit/đẳng thức phù hợp thay vì epsilon.

## 6. Làm tròn: kết quả phải chọn một giá trị biểu diễn được

Khi kết quả toán học nằm giữa hai giá trị dấu phẩy động có thể biểu diễn, hệ thống phải chọn một giá trị. Đây là **làm tròn (rounding)**.

IEEE 754 định nghĩa nhiều hướng làm tròn. Các chế độ thường được nhắc tới:

| Chế độ | Ý nghĩa khái quát |
| --- | --- |
| **Round to nearest, ties to even** | Chọn số gần nhất; nếu đúng giữa hai lựa chọn thì chọn số có chữ số cuối/phần trị chẵn |
| **Round toward zero** | Bỏ phần vượt ra khỏi độ chính xác theo hướng về 0 |
| **Round toward +∞** | Chọn kết quả theo hướng dương vô cực |
| **Round toward −∞** | Chọn kết quả theo hướng âm vô cực |

Nhiều phép toán thông thường dùng round-to-nearest, ties-to-even theo cấu hình mặc định của môi trường, nhưng không nên giả định mọi API, phần cứng hay chế độ xử lý đều giữ mặc định này. Một số phép toán đặc biệt, thư viện số thập phân hoặc chế độ hiệu năng có quy tắc riêng.

### Vì sao ties-to-even hữu ích?

Nếu mọi trường hợp đúng giữa đều làm tròn lên, sai lệch có thể tích lũy theo một hướng trong một số chuỗi tính toán. Chọn phía có phần trị chẵn giúp giảm thiên lệch hệ thống trong nhiều trường hợp thống kê. Nó **không loại bỏ sai số làm tròn** và không bảo đảm mọi kết quả tổng hợp chính xác.

### Làm tròn ở mỗi bước

Phép toán dấu phẩy động thường làm tròn kết quả trung gian về định dạng đích. Vì vậy:

~~~text
(a + b) + c
~~~

có thể khác:

~~~text
a + (b + c)
~~~

Phép cộng số thực toán học có tính kết hợp, nhưng phép cộng dấu phẩy động với độ chính xác hữu hạn **không luôn có tính kết hợp**. Thứ tự tính toán có thể làm thay đổi kết quả.

## 7. Sai số tích lũy và triệt tiêu số

### Sai số tích lũy

Khi lặp lại phép cộng hoặc phép nhân, sai số làm tròn ở từng bước có thể truyền sang kết quả tiếp theo. Mức độ ảnh hưởng phụ thuộc số bước, dữ liệu, thứ tự và tính ổn định của thuật toán.

Ví dụ cộng một số rất nhỏ vào một số rất lớn:

~~~text
x = 1e16
y = -1e16
z = 1

(x + y) + z
x + (y + z)
~~~

Trong binary64 với chế độ round-to-nearest, ties-to-even, phép tính x + y trước hết cho 0; sau đó cộng z cho 1. Ở cách nhóm còn lại, y + z nằm giữa hai giá trị binary64 kề nhau tại quy mô 10^16 và được làm tròn về -1e16; cộng x vì vậy cho 0. Hai kết quả là 1 và 0 dù đại số thực cho cùng một kết quả. Ví dụ này cho thấy thứ tự tính toán có thể làm thay đổi kết quả đáng kể.

Với tổng của nhiều số, các kỹ thuật như **pairwise summation** hoặc **compensated summation (Kahan)** có thể giảm sai số trong những trường hợp phù hợp. Chúng không biến phép tính thành chính xác tuyệt đối và có chi phí tính toán bổ sung.

### Triệt tiêu số (catastrophic cancellation)

Khi trừ hai số gần bằng nhau, các chữ số có nghĩa chung bị triệt tiêu. Sai số tuyệt đối nhỏ từ mỗi toán hạng có thể trở thành sai số tương đối lớn trong kết quả.

Ví dụ khái niệm:

~~~text
a = 1.23456789
b = 1.23456780
result = a - b
~~~

Kết quả nhỏ hơn nhiều so với từng toán hạng. Nếu a và b đã bị làm tròn trước đó, sai số tương đối của result có thể lớn. Trong thuật toán số, đôi khi cần biến đổi công thức để tránh trừ hai giá trị gần nhau.

## 8. Số chuẩn hóa và số dưới chuẩn

Số chuẩn hóa dùng bit 1 đứng đầu ngầm định trong phần trị nhị phân. Điều này tối đa hóa độ chính xác cho vùng giá trị bình thường.

Khi giá trị tiến gần 0 và không thể giữ dạng chuẩn hóa với số mũ nhỏ hơn giới hạn, định dạng IEEE 754 có thể dùng **số dưới chuẩn (subnormal)**:

\[
x = (-1)^s \times (0.f)_2 \times 2^{1-\text{bias}}
\]

Số dưới chuẩn không có bit 1 ẩn; phần trị bắt đầu bằng 0. Nó cho phép khoảng cách giữa các giá trị giảm dần khi tiến về 0, tạo ra **gradual underflow** thay vì đột ngột chuyển mọi giá trị nhỏ thành 0.

### Lợi ích và chi phí

- Cho phép biểu diễn các giá trị nhỏ hơn số chuẩn hóa dương nhỏ nhất.
- Giữ được một số thông tin khi kết quả tiến gần 0.
- Độ chính xác tương đối giảm khi giá trị nằm trong vùng subnormal.
- Một số phần cứng hoặc chế độ hiệu năng có thể xử lý subnormal chậm hơn hoặc bật chế độ flush-to-zero/denormals-are-zero; khi đó hành vi khác với xử lý gradual underflow đầy đủ.

Không nên mặc định mọi CPU/runtime luôn giữ subnormal hoặc luôn xử lý chúng với cùng chi phí. Nếu bài toán phụ thuộc vào giá trị rất nhỏ, hãy kiểm tra chế độ số học và phần cứng thực tế.

## 9. Tràn, hụt dưới và các giá trị vô cực

### Overflow — tràn

Tràn xảy ra khi kết quả vượt quá phạm vi hữu hạn của định dạng đích. Với các phép toán IEEE 754 và chế độ làm tròn mặc định thường gặp, kết quả có thể là +Infinity hoặc -Infinity. Với một số chế độ làm tròn khác, kết quả có thể là giá trị hữu hạn lớn nhất cùng dấu thay vì vô cực.

Ví dụ:

~~~text
số_hữu_hạn_rất_lớn * 2
    -> +Infinity   (trong trường hợp làm tròn phù hợp)
~~~

Vô cực có thể tiếp tục tham gia phép toán. Chẳng hạn số hữu hạn chia cho vô cực có thể cho 0; vô cực cộng với số hữu hạn vẫn là vô cực cùng dấu; vô cực trừ chính nó tạo NaN.

### Underflow — hụt dưới

Hụt dưới liên quan kết quả rất nhỏ, gần 0. Với gradual underflow, kết quả có thể trở thành subnormal trước khi cuối cùng làm tròn về 0. Cờ underflow trong IEEE 754 có điều kiện cụ thể liên quan đến kết quả quá nhỏ và không chính xác; không phải mọi kết quả subnormal đều nhất thiết đặt cờ underflow.

### Vô cực dương và âm

Hai giá trị vô cực biểu diễn giới hạn lớn dương và âm trong số học dấu phẩy động:

- +Infinity lớn hơn mọi số hữu hạn.
- -Infinity nhỏ hơn mọi số hữu hạn.
- +Infinity + (+Infinity) = +Infinity.
- +Infinity + (-Infinity) tạo NaN.
- Số hữu hạn khác 0 chia cho 0 có thể tạo vô cực và cờ chia cho 0, theo quy tắc IEEE 754.

Vô cực không phải là số hữu hạn cực lớn. Khi xuất hiện, cần xem nó có phải kết quả hợp lệ của mô hình toán học hay dấu hiệu dữ liệu hoặc phép tính đã vượt phạm vi.

## 10. NaN — Not a Number

**NaN** là giá trị đặc biệt đại diện cho kết quả không phải số theo quy tắc dấu phẩy động. Nó có thể xuất hiện từ các phép toán không có kết quả thực trong miền số học đó, ví dụ:

- 0/0.
- +Infinity - Infinity.
- 0 × Infinity.
- Căn bậc hai của một số âm trong phép toán dấu phẩy động thực.

IEEE 754 có **quiet NaN (qNaN)** và **signaling NaN (sNaN)**. qNaN thường lan truyền qua phép toán mà không gây trap; sNaN được thiết kế để báo hiệu khi được sử dụng trong một số phép toán và có thể tạo invalid-operation exception rồi trở thành qNaN. Hành vi cụ thể còn phụ thuộc phép toán và môi trường.

### NaN có tính chất khác số thông thường

- NaN không bằng chính nó theo phép so sánh số học thông thường.
- Phép so sánh <, >, <=, >= với NaN thường trả về false theo quy tắc ordered comparison.
- Kiểm tra “khác nhau” có thể trả về true vì NaN không bằng chính nó.
- Cần dùng phép kiểm tra isNaN được cung cấp bởi môi trường thay vì kiểm tra x != x trong mã tổng quát.
- NaN có thể mang payload bit để hỗ trợ chẩn đoán, nhưng payload có thể bị thay đổi hoặc mất qua phép toán/chuyển đổi.

Ví dụ logic:

~~~text
x = NaN
x == x       -> false
x < 10       -> false
x > 10       -> false
isNaN(x)     -> true
~~~

Nếu NaN đi vào một phép tính tổng hợp, nó có thể lan truyền và làm kết quả cuối cùng thành NaN. Vì thế, dữ liệu đầu vào cần được kiểm tra khi hợp đồng không cho phép giá trị đặc biệt.

## 11. Số 0 có dấu: +0 và -0

IEEE 754 có hai biểu diễn số 0: **positive zero (+0)** và **negative zero (-0)**. Chúng so sánh bằng nhau trong phép so sánh số học thông thường, nhưng có thể tạo kết quả khác nhau trong một số phép toán:

| Phép toán | Kết quả có thể quan sát |
| --- | --- |
| +0 = -0 | true trong so sánh số học |
| 1 / +0 | +Infinity, theo quy tắc IEEE 754 mặc định không trap |
| 1 / -0 | -Infinity |
| signbit(-0) | cho biết dấu âm nếu API hỗ trợ |
| abs(-0) | +0 |

Số 0 âm có thể xuất hiện từ làm tròn một giá trị âm rất nhỏ, phép toán với số âm hoặc phép đổi dấu. Nó hữu ích trong một số thuật toán giới hạn và hàm toán học, nơi hướng tiến về 0 mang thông tin.

Không nên tự ý thay mọi -0 bằng +0 nếu thuật toán phụ thuộc dấu. Ngược lại, khi hiển thị cho người dùng, có thể cần chuẩn hóa để tránh gây nhầm lẫn nếu dấu 0 không có ý nghĩa nghiệp vụ.

## 12. Các exception và cờ trạng thái trong IEEE 754

IEEE 754 định nghĩa một số điều kiện ngoại lệ thường được phản ánh qua cờ trạng thái:

| Điều kiện | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Invalid operation** | Phép toán không có kết quả số học hợp lệ theo định dạng | 0/0, Infinity - Infinity |
| **Division by zero** | Số hữu hạn khác 0 chia cho 0 | 1/0 |
| **Overflow** | Kết quả vượt phạm vi hữu hạn | Số rất lớn nhân với 2 |
| **Underflow** | Kết quả quá nhỏ và không chính xác theo điều kiện chuẩn | Giá trị nhỏ bị làm tròn về vùng subnormal/0 |
| **Inexact** | Kết quả phải làm tròn vì không thể biểu diễn chính xác | Nhiều phép cộng, chia hoặc chuyển đổi cơ số |

Trong nhiều môi trường phổ biến, phép toán trả về một giá trị (như vô cực hoặc NaN) và đặt cờ thay vì dừng chương trình. Một số API cho phép trap hoặc xử lý ngoại lệ theo cấu hình. **Không phải mọi ngôn ngữ hay runtime đều phơi bày các cờ và trap giống nhau.**

Nếu chương trình chỉ kiểm tra kết quả cuối, nó có thể bỏ lỡ phép toán đầu tiên gây overflow hoặc invalid. Trong phân tích số học, việc kiểm tra cờ sau các đoạn tính quan trọng hoặc kiểm tra tính hữu hạn của kết quả có thể hữu ích.

## 13. So sánh số dấu phẩy động đúng cách

### Không dùng đẳng thức chính xác cho mọi phép tính gần đúng

Nếu hai giá trị được tạo ra từ các chuỗi phép toán khác nhau, sai số làm tròn có thể khiến chúng lệch vài ULP. So sánh trực tiếp bằng phép bằng tuyệt đối có thể thất bại dù về mặt nghiệp vụ chúng được xem là tương đương.

Tuy nhiên, **không phải lúc nào cũng nên thay phép bằng chính xác bằng epsilon**:

- Nếu đang kiểm tra một sentinel hoặc giá trị được tạo chính xác (ví dụ 0, một giá trị bit pattern đã quy định), phép so sánh chính xác có thể là điều cần thiết.
- Nếu so sánh kết quả đo hoặc tính toán gần đúng, ngưỡng sai số phải dựa trên đơn vị và yêu cầu.
- Nếu so sánh hai số rất nhỏ, chỉ dùng sai số tương đối có thể không ổn định.
- Nếu dữ liệu chứa NaN hoặc vô cực, cần xử lý riêng trước khi so sánh gần đúng.

### Mẫu so sánh hỗn hợp

~~~text
gần_bằng(a, b, epsilon_tuyệt_đối, epsilon_tương_đối):
    nếu a hoặc b là NaN:
        trả_về false

    nếu a == b:
        trả_về true   // gồm cùng dấu vô cực và +0/-0

    nếu một giá trị là vô cực:
        trả_về false

    sai_số = abs(a - b)
    ngưỡng = max(
        epsilon_tuyệt_đối,
        epsilon_tương_đối * max(abs(a), abs(b))
    )
    trả_về sai_số <= ngưỡng
~~~

Đây là mã giả minh họa, không phải một hàm dùng được nguyên xi cho mọi kiểu số. Cần quyết định chính sách NaN, signed zero, vô cực, đơn vị, kiểu dữ liệu và ngưỡng theo bài toán.

## 14. Chuyển đổi giữa số nhị phân, số thập phân và văn bản

Một số dấu phẩy động có thể được:

- Phân tích từ chuỗi thập phân sang biểu diễn nhị phân.
- In từ biểu diễn nhị phân thành chuỗi thập phân.
- Chuyển sang định dạng có độ chính xác thấp hơn hoặc cao hơn.
- Lưu vào tệp hoặc truyền qua giao thức mạng.

Mỗi lần chuyển đổi có thể làm tròn. Nếu chuỗi không có đủ chữ số để khôi phục chính xác mẫu bit ban đầu, đọc lại có thể tạo một giá trị khác.

### Lưu trữ nhị phân

Lưu nguyên bit pattern của định dạng (binary32/binary64) có thể bảo toàn chính xác giá trị của định dạng đó, nếu:

- Định dạng và kích thước được xác định rõ.
- Byte order được xử lý đúng.
- Hai phía hiểu cùng quy tắc biểu diễn.
- Không có bước chuyển đổi hoặc chuẩn hóa làm thay đổi bit.

Đây là lựa chọn phù hợp khi cần trao đổi dữ liệu nhị phân giữa các hệ thống đã thống nhất giao thức.

### Lưu trữ dạng văn bản

Văn bản dễ đọc và dễ debug, nhưng cần chọn số chữ số đủ để khôi phục giá trị mong muốn. Các bộ định dạng số thường có chế độ **round-trip** để chuỗi được phân tích lại thành đúng mẫu bit của giá trị gốc.

Không nên tự cắt chuỗi còn 2 hoặc 3 chữ số thập phân nếu dữ liệu cần độ chính xác cao. Với định dạng trao đổi như JSON, chuẩn JSON không định nghĩa token NaN hay Infinity; ứng dụng cần quy ước riêng, ví dụ dùng null, chuỗi có nhãn, hoặc một cấu trúc có trường kind và value. Hai phía phải thống nhất cách xử lý.

### Số tiền và đại lượng cần chính xác theo đơn vị

Không nên dùng binary floating-point như lựa chọn mặc định cho mọi giá trị tiền tệ hoặc đại lượng rời rạc cần chính xác theo đơn vị. Có thể dùng:

- **Số nguyên theo đơn vị nhỏ nhất** (ví dụ cent/đồng nhỏ nhất mà nghiệp vụ cho phép).
- **Decimal/fixed-point** với số chữ số thập phân và quy tắc làm tròn xác định.
- Một biểu diễn phân số/rational khi bài toán cần giữ tử số và mẫu số chính xác.

Chọn cách biểu diễn theo quy tắc nghiệp vụ, không chỉ theo sự tiện lợi của kiểu dữ liệu có sẵn.

## 15. Tính tái lập giữa các nền tảng

Cùng một công thức không phải lúc nào cũng tạo cùng bit pattern trên mọi môi trường. Khác biệt có thể đến từ:

- Định dạng trung gian hoặc độ chính xác nội bộ khác nhau.
- Thứ tự cộng/nhân khác nhau do song song hóa.
- **Fused multiply-add (FMA):** phép nhân và cộng được thực hiện với một lần làm tròn thay vì hai lần, nên kết quả có thể khác.
- Chế độ làm tròn hoặc trạng thái môi trường dấu phẩy động khác.
- Tùy chọn flush-to-zero/denormals-are-zero.
- Thư viện toán học và thuật toán xấp xỉ khác nhau cho các hàm như sin, cos, exp hoặc log.
- Tối ưu hóa của compiler/runtime làm thay đổi thứ tự hoặc loại bỏ phép toán trung gian trong phạm vi cho phép.

Nếu yêu cầu **bitwise reproducibility**, cần kiểm soát định dạng, chế độ làm tròn, thứ tự phép toán, thuật toán thư viện, FMA, chế độ subnormal và cách song song hóa. Nếu chỉ cần kết quả nằm trong một dung sai, nên định nghĩa dung sai và kiểm tra theo sai số phù hợp thay vì đòi hỏi bit giống nhau.

## 16. Những nguyên tắc thực hành

1. **Chọn định dạng đủ chính xác:** binary32 có chi phí bộ nhớ thấp hơn nhưng ít bit có nghĩa hơn binary64; hãy xét phạm vi, độ phân giải và sai số cho phép.
2. **Không giả định số thập phân có biểu diễn nhị phân chính xác:** đặc biệt với phần lẻ như 0.1, 0.2 hoặc tỷ lệ.
3. **Tránh so sánh bằng tuyệt đối cho kết quả gần đúng:** chọn ngưỡng theo đơn vị và quy mô; xử lý NaN/vô cực riêng.
4. **Kiểm tra phạm vi:** xác định nguy cơ overflow, underflow và phép toán không hợp lệ.
5. **Chú ý thứ tự tích lũy:** với tổng dài hoặc dữ liệu có chênh lệch quy mô lớn, cân nhắc thuật toán cộng ổn định hơn.
6. **Không cắt chữ số tùy tiện:** dùng định dạng round-trip hoặc quy tắc chuyển đổi đã được đặc tả.
7. **Xác định quy ước cho giá trị đặc biệt:** NaN, Infinity và signed zero có được phép đi qua API, file hoặc giao thức không?
8. **Đo trên nền tảng thực tế:** kiểm tra kiểu số, chế độ subnormal, FMA và thư viện toán học của môi trường triển khai.

## 17. Bài tập tự kiểm tra

**Câu 1.** Vì sao binary64 không thể biểu diễn chính xác 0.1 dưới dạng nhị phân hữu hạn?

**Gợi ý trả lời:** Phân số 1/10 tối giản có mẫu số chứa thừa số 5, không phải lũy thừa của 2. Chuỗi bit nhị phân lặp vô hạn và phải được làm tròn.

**Câu 2.** Binary64 có 52 bit fraction. Vì sao nói số chuẩn hóa có 53 bit chính xác phần trị?

**Gợi ý trả lời:** Số chuẩn hóa có bit 1 đầu tiên được ngầm định, không lưu trong trường fraction. Vì vậy 52 bit lưu cộng một bit ẩn tạo thành 53 bit có nghĩa.

**Câu 3.** ULP có cố định cho mọi giá trị trong cùng một định dạng không?

**Gợi ý trả lời:** Không. Khoảng cách giữa các giá trị biểu diễn được thay đổi theo bậc của số; khi độ lớn tăng, khoảng cách thường tăng theo lũy thừa của 2.

**Câu 4.** Vì sao a + b + c có thể khác a + (b + c)?

**Gợi ý trả lời:** Phép cộng dấu phẩy động làm tròn ở các bước trung gian; thay đổi thứ tự làm tròn có thể thay đổi giá trị trung gian và kết quả cuối.

**Câu 5.** NaN có bằng chính nó không?

**Gợi ý trả lời:** Không theo phép so sánh số học thông thường. Dùng phép kiểm tra NaN chuyên biệt.

**Câu 6.** +0 và -0 có bằng nhau không? Có thể phân biệt chúng không?

**Gợi ý trả lời:** Chúng so sánh bằng nhau, nhưng có thể phân biệt qua bit dấu hoặc một số phép toán, chẳng hạn nghịch đảo cho dấu vô cực khác nhau.

**Câu 7.** Một kết quả rất nhỏ được biểu diễn dưới dạng subnormal có nhất thiết là lỗi không?

**Gợi ý trả lời:** Không. Subnormal là phần của định dạng để biểu diễn các giá trị gần 0. Tuy nhiên độ chính xác tương đối thấp hơn và hiệu năng có thể phụ thuộc phần cứng/chế độ xử lý.

**Câu 8.** Vì sao không nên dùng kiểu binary floating-point làm biểu diễn tiền tệ mặc định?

**Gợi ý trả lời:** Nhiều phân số thập phân không biểu diễn chính xác trong nhị phân; quy tắc làm tròn nghiệp vụ có thể cần fixed-point, số nguyên theo đơn vị nhỏ nhất hoặc decimal.

**Câu 9.** Cùng một phép tính trên hai máy cho kết quả lệch vài ULP có nhất thiết chứng minh một máy bị lỗi không?

**Gợi ý trả lời:** Không. Có thể khác thứ tự tính, FMA, thư viện toán học, chế độ làm tròn hoặc xử lý subnormal. Cần xác định yêu cầu là bitwise reproducibility hay dung sai số học.

## 18. Ghi nhớ

Số dấu phẩy động dùng một số bit hữu hạn để biểu diễn dấu, số mũ và phần trị. Nó cung cấp phạm vi giá trị rộng nhưng nhiều số thập phân phải được xấp xỉ; sai số làm tròn, ULP, thứ tự phép tính và phạm vi định dạng đều ảnh hưởng kết quả. IEEE 754 còn định nghĩa **subnormal, signed zero, infinity, NaN** và các điều kiện ngoại lệ để xử lý giá trị biên.

Khi làm việc với số dấu phẩy động, hãy chọn định dạng và dung sai theo bài toán, kiểm tra giá trị đặc biệt, tránh giả định phép toán có tính kết hợp và dùng biểu diễn thập phân/cố định khi nghiệp vụ yêu cầu chính xác theo đơn vị. **Giá trị được in ra đẹp không có nghĩa các phép tính bên trong là chính xác tuyệt đối.**
