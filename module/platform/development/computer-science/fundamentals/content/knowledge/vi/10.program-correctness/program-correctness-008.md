# Độ đúng số học khi có tràn số, làm tròn hoặc mất độ chính xác

Một chương trình cộng hai số nguyên có thể trả về một số âm dù cả hai số đầu vào đều dương. Một ứng dụng tính tiền có thể xuất hiện khoản chênh một đồng sau nhiều lần tính và làm tròn. Một điều kiện tưởng như đơn giản, `0.1 + 0.2 == 0.3`, có thể cho kết quả sai trong số học dấu phẩy động thông dụng.

Đây không nhất thiết là lỗi cú pháp. Vấn đề là **số học toán học** và **phép toán thực thi trên biểu diễn hữu hạn của máy tính** không luôn tương đương. Một chứng minh thuật toán đúng trên tập số nguyên vô hạn hoặc số thực chính xác có thể không còn áp dụng nguyên vẹn khi chương trình dùng kiểu nguyên 32 bit, số thực nhị phân, quy tắc làm tròn hoặc phép tính bị tràn.

Trong chương *Độ đúng chương trình* của nền tảng khoa học máy tính, bài này kết nối logic tiền/hậu điều kiện, biểu diễn dữ liệu, thuật toán, độ phức tạp, hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu là nhận diện khi nào kết quả số **đáng tin theo đặc tả**, cách thiết kế phép tính để giảm sai lệch và cách kiểm thử những trường hợp mà các ví dụ thông thường thường bỏ sót.

## 1. Ba tầng cần phân biệt khi nói một kết quả là “đúng”

Xét yêu cầu: “Tính tổng doanh thu của các đơn hàng”. Có ít nhất ba tầng:

1. **Mô hình toán học:** doanh thu được định nghĩa bằng tổng những số nào? Đơn vị là đồng hay xu? Có cần loại đơn bị hủy hoặc hoàn tiền không?
2. **Mô hình biểu diễn:** giá trị được lưu thành `int32`, `int64`, `float64`, số thập phân chính xác hay số nguyên theo đơn vị tiền nhỏ nhất?
3. **Mô hình thực thi:** khi cộng có thể tràn không? Làm tròn ở mỗi dòng hay cuối kỳ? Dữ liệu từ các dịch vụ khác nhau có cùng đơn vị và cách làm tròn không?

Một chương trình có thể đúng cú pháp và đúng công thức nghiệp vụ nhưng vẫn sai kết quả vì giá trị trung gian nằm ngoài miền biểu diễn hoặc vì hai phép tính được làm tròn theo cách khác nhau.

| Rủi ro | Ví dụ | Điều phải xác định trong đặc tả |
| --- | --- | --- |
| **Tràn số (overflow)** | Tích số lượng và đơn giá vượt kiểu nguyên | Miền đầu vào, kiểu chứa kết quả và xử lý khi vượt phạm vi |
| **Làm tròn (rounding)** | Thuế 0,5 xu được làm tròn lên hoặc về số chẵn | Độ chính xác đích, quy tắc làm tròn và thời điểm áp dụng |
| **Mất độ chính xác (loss of precision)** | Cộng số rất nhỏ vào số rất lớn rồi lấy hiệu | Mức sai số được phép và cách đánh giá kết quả |
| **Mất thông tin khi chuyển kiểu** | Chuyển số nguyên lớn sang `float` | Kiểu đầu vào/đầu ra, phép đổi có chính xác không |
| **Sai khác do thứ tự phép tính** | Cộng dồn một triệu số thực theo thứ tự khác | Yêu cầu tái lập kết quả, độ ổn định số |

### Đúng chính xác hay đúng trong dung sai?

Với chỉ số mảng, mã người dùng, số đơn hàng hoặc số tiền được quy định theo đơn vị nguyên, thường cần **kết quả chính xác tuyệt đối**: không được lệch một đơn vị.

Với mô phỏng, cảm biến hoặc các phép tính số thực, có thể chấp nhận kết quả gần giá trị lý tưởng theo **dung sai đã công bố**. Khi đó, “đúng” không có nghĩa mọi bit của kết quả trùng với một số thực toán học; nó có nghĩa **sai số nằm trong giới hạn phục vụ bài toán**.

Không nên quyết định dung sai tùy tiện sau khi thấy chương trình thất bại. Một hợp đồng đáng tin xác định **mục tiêu sai số và miền đầu vào trước** khi lựa chọn thuật toán.

## 2. Số nguyên hữu hạn và tràn số

Một kiểu số nguyên dùng đúng \(w\) bit chỉ có thể biểu diễn hữu hạn các mẫu bit. Hai cách giải nghĩa phổ biến:

| Biểu diễn | Miền giá trị với \(w\) bit | Ví dụ \(w=8\) |
| --- | --- | --- |
| **Unsigned** (không dấu) | \(0,\ldots,2^w-1\) | 0 đến 255 |
| **Signed two's complement** (có dấu, bù hai) | \(-2^{w-1},\ldots,2^{w-1}-1\) | −128 đến 127 |

Giả sử kiểu nguyên có dấu 8 bit và phép cộng được định nghĩa **quay vòng theo modulo \(2^8\)**:

\[
120+10=130,\qquad130-256=-126.
\]

Kết quả máy có thể thành **−126** trong mô hình quay vòng đó, dù tổng toán học là 130. **Không được mặc định tất cả ngôn ngữ đều xử lý tràn theo kiểu quay vòng**.

### Tràn số phụ thuộc ngôn ngữ và phép toán

- **Java:** phép cộng `int` 32 bit thông thường có kết quả bù hai bị quay vòng khi tràn; `Math.addExact` có thể ném `ArithmeticException` nếu không biểu diễn được kết quả.
- **C/C++:** phép cộng số nguyên **unsigned** được xác định modulo \(2^w\); nhưng tràn số nguyên **signed** trong các phép toán thông thường là **undefined behavior**, không được dựa vào để giả định quay vòng.
- **Python `int`:** có độ chính xác tùy ý trong giới hạn tài nguyên; `int` không tràn tại ranh giới 32/64 bit như các kiểu cố định, nhưng phép tính rất lớn có thể tiêu tốn bộ nhớ hoặc thời gian.
- **JavaScript `Number`:** thường là số thực nhị phân 64 bit; số nguyên chỉ được bảo đảm biểu diễn chính xác trong miền **safe integer** từ \(-(2^{53}-1)\) đến \(2^{53}-1\). `BigInt` hỗ trợ số nguyên lớn theo quy tắc riêng.

Ví dụ Java:

```java
int max = Integer.MAX_VALUE;              // 2_147_483_647
int wrong = max + 1;                      // -2_147_483_648

try {
    int checked = Math.addExact(max, 1);  // Ném ArithmeticException
} catch (ArithmeticException e) {
    System.out.println("Tràn int");
}
```

Khi làm việc với số nguyên lớn, **chọn kiểu dữ liệu, phép toán và cơ chế phát hiện lỗi** phải dựa trên ngôn ngữ thực tế, không chỉ công thức trong sách toán.

### Tràn ở kết quả trung gian, dù đáp án cuối có thể nhỏ

Xét trung bình hai số dương:

\[
\text{average}=\frac{a+b}{2}.
\]

Nếu `a` và `b` đều gần giá trị lớn nhất của kiểu, biểu thức `a+b` có thể tràn **trước** khi chia 2. Chương trình không được bảo vệ bởi việc đáp án trung bình vẫn nằm trong phạm vi.

Trong miền số học nguyên chính xác, có thể biến đổi biểu thức thành:

\[
a+\frac{b-a}{2}
\]

nhưng khi dùng phép chia nguyên phải xác định **quy tắc làm tròn kết quả**; với số nguyên âm hoặc độ chênh lệch lẻ, nó không tự bảo toàn mọi quy ước làm tròn của biểu thức ban đầu. Ngoài ra, `b-a` có thể tràn nếu cả hai số thuộc miền có dấu bất kỳ. Mọi cách biến đổi để tránh tràn đều cần **chứng minh trên miền đầu vào cụ thể**.

## 3. Kiểm tra tràn trước khi thực hiện phép tính

Trong một ứng dụng mà đơn giá và số lượng là số nguyên **không âm**, ta có thể phát biểu:

\[
0\le a,\quad 0\le b,\quad 0\le \text{result}\le MAX.
\]

Khi đó một cách kiểm tra an toàn trước phép cộng, với `a,b` đã nằm trong miền kiểu, là:

\[
a+b\le MAX \iff a\le MAX-b.
\]

Thay vì cộng rồi mới kiểm tra kết quả, hãy kiểm tra `a <= MAX - b` **trước khi cộng**. Với \(a,b\ge0\), phép `MAX-b` vẫn không âm và nằm trong phạm vi.

Tương tự, với phép nhân hai số nguyên không âm, nếu `b>0`:

\[
a\cdot b\le MAX\iff a\le \left\lfloor\frac{MAX}{b}\right\rfloor.
\]

Nếu `b=0` thì tích bằng 0, không gây tràn trong miền vừa nêu.

### Mã minh họa kiểm tra tràn 64 bit bằng Python

Python không tràn `int` 64 bit, nên đoạn này mô phỏng hợp đồng cho kiểu số nguyên có dấu 64 bit:

```python
INT64_MAX = (1 << 63) - 1


def add_nonnegative_int64(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Cần hai số nguyên")
    if not (0 <= a <= INT64_MAX and 0 <= b <= INT64_MAX):
        raise ValueError("Đầu vào ngoài miền int64 không âm")
    if a > INT64_MAX - b:
        raise OverflowError("Tổng vượt int64")
    return a + b


def multiply_nonnegative_int64(a: int, b: int) -> int:
    if type(a) is not int or type(b) is not int:
        raise TypeError("Cần hai số nguyên")
    if not (0 <= a <= INT64_MAX and 0 <= b <= INT64_MAX):
        raise ValueError("Đầu vào ngoài miền int64 không âm")
    if b != 0 and a > INT64_MAX // b:
        raise OverflowError("Tích vượt int64")
    return a * b
```

Với **số âm**, phải xét cả cận dưới `MIN`, các dấu của toán hạng và những trường hợp đặc biệt. Ví dụ trên cố ý giới hạn đầu vào ở số không âm để công thức kiểm tra đơn giản và đúng theo hợp đồng. Khi thực hiện bằng C/C++ hoặc các kiểu số cố định khác, có thể ưu tiên phép cộng/nhân có kiểm tra của thư viện, kiểu số rộng hơn hoặc công cụ phát hiện tràn có hỗ trợ.

### Một số bẫy khác của phép nguyên

- **Giá trị âm nhỏ nhất:** trong biểu diễn có dấu \(w\) bit, \(-2^{w-1}\) có độ lớn \(2^{w-1}\), không nằm trong miền số dương có cùng kiểu. Do đó `abs(MIN)` có thể không biểu diễn được trong kiểu ấy.
- **Đổi kiểu trước hay sau phép toán:** nếu `a` và `b` là kiểu 32 bit, tính `a*b` trước rồi mới chuyển kết quả sang 64 bit có thể quá muộn; phải mở rộng toán hạng trước phép nhân, theo quy tắc của ngôn ngữ.
- **Chia nguyên:** `7 // 2` và `7 / 2` trong Python cho các dạng kết quả khác nhau; với số âm, quy tắc lấy sàn khác phép chia cắt về 0 của một số ngôn ngữ.
- **Đếm kích thước lớn:** chỉ số, tổng số byte, `count*item_size` và `offset+length` cũng có nguy cơ tràn, gây lỗi truy cập bộ nhớ hoặc kiểm tra giới hạn sai.

Những trường hợp này thường xuất hiện trong mã xử lý tệp, bảng dữ liệu, bộ đệm và thuật toán chỉ mục, ngay cả khi chương trình không làm “toán nâng cao”.

## 4. Thiết kế chỉ số và giới hạn an toàn

Tìm kiếm nhị phân là ví dụ kinh điển về một công thức toán học đúng nhưng có thể gây lỗi trong kiểu nguyên hữu hạn.

Với hai ranh giới `left` và `right`:

```text
mid = (left + right) / 2
```

Trong số học nguyên toán học, đây là trung điểm. Nhưng `left+right` có thể vượt giới hạn kiểu số dù cả hai chỉ số ban đầu hợp lệ.

Với bất biến `0 <= left <= right <= MAX`, có thể dùng:

```text
mid = left + (right - left) / 2
```

trong đó phép chia lấy phần nguyên xuống theo quy ước đã xác định. Vì `right-left` không âm và không lớn hơn `MAX`, dạng này tránh tràn ở **phép cộng hai chỉ số lớn** trên miền đã nêu. Nó không cứu được các lỗi khác như `right` vốn đã không hợp lệ, tính sai điều kiện biên hoặc chuyển kiểu không an toàn.

### Cần xét cả phép nhân tính kích thước

Nếu ứng dụng muốn cấp phát `rows*columns*bytes_per_element` byte, phải đảm bảo **mỗi phép nhân trung gian** phù hợp với kiểu chứa kích thước. Không thể chỉ kiểm tra kích thước cuối sau khi đã tràn.

Một cách tư duy:

1. Kiểm tra tất cả kích thước không âm và thuộc giới hạn hợp lệ.
2. Tính tích bằng kiểu đủ rộng hoặc dùng phép nhân có kiểm tra.
3. Kiểm tra kết quả so với giới hạn bộ nhớ/tệp và quy định của API.
4. Chỉ sau đó mới cấp phát, đọc hoặc ghi dữ liệu.

Đây là ví dụ kết hợp **logic tiền điều kiện, biểu diễn số nguyên và an toàn cấu trúc dữ liệu**.

## 5. Số dấu phẩy động không phải số thực vô hạn độ chính xác

Đối với số thực, máy tính thường dùng **dấu phẩy động nhị phân (binary floating-point)**. Một cách hình dung số hữu hạn khác 0 là:

\[
x=(-1)^s\cdot M\cdot2^e,
\]

trong đó `s` là dấu, `M` là phần trị (significand) có độ dài hữu hạn và `e` là số mũ. Các định dạng IEEE 754 còn quy định cách biểu diễn số 0, số dưới chuẩn, vô cực và NaN.

Với định dạng **binary64**, thường được gọi là “double precision”, có 64 bit lưu trữ, gồm 1 bit dấu, 11 bit trường số mũ và 52 bit trường phân số. Số bình thường (normal) có **53 bit độ chính xác nhị phân có hiệu lực** nhờ bit dẫn đầu ngầm định.

Số chữ số thập phân có thể giữ chính xác ở mức khoảng 15–17 chữ số có nghĩa, tùy cách diễn giải và chuyển đổi. Điều đó **không** có nghĩa mọi số thập phân có 15 chữ số đều được lưu đúng tuyệt đối.

### Vì sao 0,1 thường không biểu diễn đúng bằng nhị phân?

Tương tự phân số `1/3` có biểu diễn thập phân vô hạn `0,3333...`, một số phân số thập phân hữu hạn lại có biểu diễn **nhị phân vô hạn**. Ví dụ \(0{,}1=1/10\) không biểu diễn hữu hạn chính xác trong nhị phân.

Khi ép giá trị ấy vào định dạng binary64, máy phải lưu một giá trị gần nhất theo quy tắc làm tròn tương ứng. Vì vậy:

```python
print(0.1 + 0.2)            # 0.30000000000000004
print(0.1 + 0.2 == 0.3)     # False
print(0.1 + 0.2 - 0.3)      # Một sai số dương rất nhỏ
```

Đây là hệ quả của **biểu diễn và làm tròn hữu hạn**, không chứng minh rằng phép cộng số học sai. Biểu thức `0.1` trong mã đã là một xấp xỉ nhị phân của một phân số thập phân chính xác.

### Các trường hợp đặc biệt của IEEE 754

| Dạng giá trị | Ý nghĩa và lưu ý |
| --- | --- |
| **Số bình thường (normal)** | Có phần trị hữu hạn với độ chính xác tương đối được kiểm soát trong dải phù hợp. |
| **Số dưới chuẩn (subnormal)** | Cho phép biểu diễn những số rất gần 0 với độ chính xác tương đối giảm dần. |
| **\(+\infty\), \(-\infty\)** | Có thể phát sinh trong những phép tính/vượt dải của mô hình IEEE 754; cách một ngôn ngữ báo lỗi còn tùy API và chế độ thực thi. |
| **NaN** (*Not a Number*) | Biểu thị kết quả không phải số hợp lệ cho một số phép tính; có quy tắc so sánh đặc biệt. |
| **\(+0\), \(-0\)** | Hai mẫu biểu diễn số 0 khác dấu; thường so sánh bằng nhau nhưng có thể ảnh hưởng một số phép toán và kết quả đặc biệt. |

Trong Python:

```python
import math

bad = float("nan")
print(bad == bad)        # False
print(math.isnan(bad))   # True

positive_inf = float("inf")
print(math.isfinite(positive_inf))  # False
```

Không nên dùng `x == float("nan")` để phát hiện NaN: ngay cả NaN so sánh với chính nó cũng không bằng. Trước khi lưu kết quả đo, xếp hạng hoặc tính trung bình, API có thể cần chính sách rõ đối với NaN và vô cực.

**Lưu ý ngôn ngữ:** Python sẽ ném `ZeroDivisionError` khi thực hiện phép chia `1.0 / 0.0` bằng toán tử thông thường; không nên suy rằng mọi chương trình dùng IEEE 754 đều tự trả về vô cực mà không có ngoại lệ.

## 6. Độ chính xác phụ thuộc cả độ lớn giá trị

Trong biểu diễn dấu phẩy động, **khoảng cách giữa hai số biểu diễn được gần nhau** thay đổi theo độ lớn số. Số càng lớn, khoảng cách tuyệt đối giữa các giá trị biểu diễn lân cận thường càng lớn.

Với binary64, khoảng cách giữa `1.0` và số biểu diễn được tiếp theo lớn hơn nó là:

\[
2^{-52}\approx2{,}22\times10^{-16}.
\]

Đại lượng này thường được gọi là **machine epsilon** theo quy ước phổ biến. Nó không phải sai số tuyệt đối cố định cho mọi phép toán và mọi độ lớn số.

### Cộng một đơn vị vào số rất lớn

```python
large = 1e16
print(large + 1.0 == large)  # True trên binary64 thông dụng
print(large + 2.0 == large)  # False
```

Ở vùng gần \(10^{16}\), khoảng cách giữa những số binary64 biểu diễn được là 2. Do đó, \(10^{16}+1\) nằm giữa hai giá trị biểu diễn lân cận và được làm tròn, khiến phép cộng “mất” một đơn vị.

Điều tương tự có thể xảy ra khi tổng hợp số lượt truy cập, đọc thời gian rất lớn với độ phân giải rất nhỏ, hoặc cộng giá trị cảm biến bé vào một tổng lớn.

### Tràn và hụt dải ở số thực

- **Floating-point overflow:** giá trị toán học vượt phạm vi hữu hạn của định dạng, có thể dẫn tới vô cực hoặc lỗi tùy ngữ cảnh.
- **Underflow:** giá trị có độ lớn quá nhỏ so với dải biểu diễn bình thường, có thể thành số dưới chuẩn hoặc làm tròn về 0.
- **Mất chữ số có nghĩa:** số vẫn hữu hạn nhưng không giữ được tất cả các chi tiết sau phép tính.

Đây là ba hiện tượng liên quan nhưng khác nhau. Dữ liệu vẫn mang kiểu `float` **không bảo đảm** mọi phép toán đã giữ được độ chính xác cần thiết.

## 7. Phân loại sai số và sự khuếch đại sai số

Có thể phân biệt:

1. **Sai số đầu vào/đo lường:** giá trị gốc đã không hoàn toàn chính xác, ví dụ cảm biến nhiệt độ có sai lệch hiệu chuẩn.
2. **Sai số biểu diễn:** chuyển số thập phân hoặc số thực lý tưởng vào kiểu số hữu hạn.
3. **Sai số làm tròn phép toán:** phép cộng, nhân, chia hoặc căn tạo kết quả không biểu diễn chính xác nên phải làm tròn.
4. **Sai số thuật toán:** cách biến đổi biểu thức làm sai số nhỏ bị khuếch đại hoặc tích lũy.
5. **Sai số mô hình:** công thức giải bài toán không mô tả đúng hiện tượng hay quy tắc nghiệp vụ.

Việc tăng số bit chỉ giải quyết được **một phần** những vấn đề này. Nếu mô hình tính sai thuế hoặc cảm biến sai lệch lớn, dùng `float128` (khi môi trường có hỗ trợ) không tự chữa được lỗi nghiệp vụ.

### Sai số tuyệt đối và tương đối

Với kết quả tham chiếu \(x\) và kết quả tính được \(\hat x\):

\[
E_{\text{abs}}=|\hat x-x|.
\]

Khi \(x\ne0\), sai số tương đối là:

\[
E_{\text{rel}}=\frac{|\hat x-x|}{|x|}.
\]

Ví dụ, với kết quả thực 1000 và giá trị tính 999,99:

\[
E_{\text{abs}}=0{,}01,\qquad E_{\text{rel}}=10^{-5}.
\]

Cùng sai số tuyệt đối 0,01 sẽ rất lớn nếu kết quả thực chỉ là 0,001. Khi \(x=0\), công thức sai số tương đối trên không xác định; phải xét sai số tuyệt đối hoặc tiêu chí thích hợp khác.

### Sai số của phép toán và độ nhạy của bài toán

Một bài toán **nhạy với nhiễu (ill-conditioned)** có thể khuếch đại thay đổi nhỏ của đầu vào thành thay đổi lớn của kết quả. Trong khi đó, một thuật toán có thể **không ổn định số** dù bản thân bài toán không quá nhạy, vì cách thực hiện làm mất chữ số có nghĩa.

Hai khái niệm cần phân biệt:

- **Conditioning:** mức độ lời giải toán học nhạy với thay đổi nhỏ ở đầu vào.
- **Numerical stability:** mức độ thuật toán kiểm soát sai số khi tính với số hữu hạn.

Không thể chỉ dùng nhiều bit hơn để giải quyết mọi bài toán vốn nhạy với dữ liệu; đôi khi cần thay đổi cách mô hình hóa, thang đo, thuật toán hoặc yêu cầu độ chính xác.

## 8. Mất chữ số có nghĩa khi trừ hai số gần nhau

**Catastrophic cancellation** là hiện tượng phép trừ hai giá trị gần bằng nhau làm mất nhiều chữ số có nghĩa, khiến sai số đã có trong từng toán hạng trở nên lớn so với kết quả nhỏ cần tìm.

Xét:

\[
f(x)=\sqrt{x^2+1}-x,\qquad x>0.
\]

Với \(x\) lớn, \(\sqrt{x^2+1}\) rất gần \(x\). Nếu tính trực tiếp bằng binary64, hai số có thể bị làm tròn thành cùng một giá trị rồi phép trừ trả **0**, dù đáp án toán học dương.

Ta có thể nhân tử và mẫu với liên hợp:

\[
\begin{aligned}
f(x)&=\frac{(\sqrt{x^2+1}-x)(\sqrt{x^2+1}+x)}
{\sqrt{x^2+1}+x}\\
&=\boxed{\frac{1}{\sqrt{x^2+1}+x}}.
\end{aligned}
\]

Hai biểu thức **tương đương về toán học** với \(x>0\), nhưng có thể rất khác về độ ổn định số khi triển khai.

```python
import math

x = 1e8
direct = math.sqrt(x * x + 1.0) - x
stable = 1.0 / (math.hypot(x, 1.0) + x)

print(direct)   # Có thể bằng 0.0
print(stable)   # Xấp xỉ 5e-9
```

`math.hypot(x, 1.0)` được dùng để tính độ dài tương ứng theo cách giảm nguy cơ tràn/hụt dải khi lấy tổng bình phương. Biến đổi liên hợp làm tránh phép **trừ hai số gần bằng nhau**. Với những miền đầu vào khác, vẫn phải xét tràn, cực trị và giả định cụ thể trước khi tuyên bố một công thức ổn định hơn trong mọi trường hợp.

### Một sai lầm thường gặp

Thay công thức bằng một công thức nhìn có vẻ “gọn hơn” chưa chắc làm chương trình chạy chính xác hơn. **Phép biến đổi đại số bảo toàn giá trị thực**, nhưng không tự bảo toàn đường đi sai số trên biểu diễn hữu hạn.

Khi kết quả mong đợi rất nhỏ so với các số trung gian, hãy kiểm tra nguy cơ **trừ các giá trị gần bằng nhau** hoặc làm tròn mất chi tiết trước khi tiếp tục phép tính.

## 9. Làm tròn phải có quy tắc và thời điểm rõ ràng

Khi một số có nhiều chữ số hơn độ chính xác đích, ta phải **làm tròn (rounding)** hoặc cắt bớt thông tin. Những quy tắc thường gặp:

| Quy tắc | Ý tưởng | Trường hợp ví dụ |
| --- | --- | --- |
| **Cắt về 0 (truncate toward zero)** | Bỏ phần phân số theo hướng 0 | 2,9 → 2; −2,9 → −2 |
| **Lấy sàn (floor)** | Số nguyên lớn nhất không vượt giá trị gốc | 2,9 → 2; −2,1 → −3 |
| **Lấy trần (ceiling)** | Số nguyên nhỏ nhất không nhỏ hơn giá trị gốc | 2,1 → 3; −2,9 → −2 |
| **Gần nhất, hòa chọn số chẵn (half-even)** | Khi nằm đúng giữa hai mức, chọn mức có chữ số cuối giữ lại chẵn | 2,5 → 2; 3,5 → 4 khi làm tròn số nguyên |
| **Gần nhất, hòa ra xa 0 (half-away-from-zero)** | Khi đúng giữa, chọn mức có độ lớn lớn hơn | 2,5 → 3; −2,5 → −3 |
| **Gần nhất, hòa hướng \(+\infty\)** | Khi đúng giữa, chọn mức lớn hơn về trị số | 2,5 → 3; −2,5 → −2 |

Các chế độ có thể mang tên khác nhau giữa ngôn ngữ, thư viện và tiêu chuẩn nghiệp vụ. Ví dụ, “ROUND_HALF_UP” trong thư viện `decimal` của Python khi số chính xác bằng nửa bước sẽ làm tròn **ra xa 0** theo quy tắc của thư viện, không nên suy ra cách xử lý mọi số âm từ cụm “up” theo ngôn ngữ tự nhiên.

### Vì sao quy tắc “.5 thì làm tròn lên” chưa đủ?

Với số âm, “lên” có thể hiểu là **tiến về dương vô cực** hoặc **ra xa số 0**. Hai cách cho kết quả khác với −2,5. Ngoài ra, dữ liệu đang lưu bằng binary64 có thể **không bằng đúng số thập phân ghi trên màn hình**, nên không thực sự nằm tại điểm hòa.

```python
print(round(2.5))       # 2 trong Python: hòa chọn số chẵn
print(round(3.5))       # 4
print(round(2.675, 2))  # Thường là 2.67 do biểu diễn nhị phân
```

Không thể suy ra rằng mọi phần mềm đều làm tròn giống Python. API tài chính, hệ thống phân tích dữ liệu và ngôn ngữ SQL có thể dùng quy tắc riêng.

### Làm tròn sớm và làm tròn muộn có thể khác kết quả

Giả sử ba khoản thuế chính xác đều bằng **0,005 đồng theo một đơn vị tiền giả định có hai chữ số thập phân đích**, và ta dùng làm tròn **half-up** tới 0,01:

- **Làm tròn từng dòng:** 0,005 → 0,01; ba dòng thành 0,03.
- **Cộng trước rồi làm tròn:** 0,005 × 3 = 0,015; làm tròn một lần thành 0,02.

Hai kết quả khác nhau dù cùng một quy tắc làm tròn. Ví dụ này nhằm minh họa sự khác biệt giữa **thời điểm làm tròn**, không đưa ra quy tắc thuế hoặc kế toán áp dụng cho một quốc gia cụ thể.

Vì vậy, hợp đồng tính toán phải nêu rõ:

1. **Đơn vị và số chữ số thập phân được giữ**.
2. **Chế độ làm tròn** khi đúng ở điểm hòa.
3. **Bước nào làm tròn**: từng mục, từng nhóm hay tổng cuối.
4. **Cách xử lý số âm**, hoàn tiền, khoản điều chỉnh.
5. **Yêu cầu đối soát**: tổng các dòng sau làm tròn có bắt buộc bằng số tổng hay không.

## 10. Tính tiền: số nguyên đơn vị nhỏ nhất hay số thập phân?

Tiền tệ là ví dụ điển hình cần **sự chính xác theo quy tắc nghiệp vụ**, không thể chấp nhận sai lệch mơ hồ do biểu diễn nhị phân.

### Cách A — số nguyên ở đơn vị tiền nhỏ nhất

Khi nghiệp vụ quy định giá trị chỉ có hai chữ số thập phân, có thể lưu **số nguyên của đơn vị 1/100** thay vì số thực. Ví dụ 12,34 đơn vị tiền được lưu là 1234 “đơn vị nhỏ”.

```python
def total_minor_units(unit_price_minor: int, quantity: int) -> int:
    if unit_price_minor < 0 or quantity < 0:
        raise ValueError("Giá và số lượng không được âm")
    return unit_price_minor * quantity


print(total_minor_units(1234, 3))  # 3702 đơn vị nhỏ = 37,02 đơn vị lớn
```

Ưu điểm: cộng/trừ và kiểm tra bằng nhau trên các giá trị nguyên **chính xác** nếu không tràn kiểu và nếu mọi thành phần cùng đơn vị. Hạn chế: phép chia, phần trăm thuế hoặc tỷ giá có thể tạo ra **phần nhỏ hơn đơn vị đang lưu**, nên vẫn phải có quy tắc làm tròn. Ngoài ra, số chữ số phụ thuộc đồng tiền và hợp đồng sản phẩm; không được tự mặc định mọi loại tiền có đúng hai chữ số thập phân.

### Cách B — số thập phân với ngữ nghĩa xác định

Python có lớp `Decimal` biểu diễn các số thập phân theo hệ cơ số 10, phù hợp khi cần giữ chính xác những giá trị đầu vào như `"0.1"` và điều khiển việc làm tròn:

```python
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN

cent = Decimal("0.01")

value = Decimal("2.665")
print(value.quantize(cent, rounding=ROUND_HALF_UP))   # 2.67
print(value.quantize(cent, rounding=ROUND_HALF_EVEN)) # 2.66

amount = Decimal("0.1") + Decimal("0.2")
print(amount == Decimal("0.3"))  # True
```

**Nên tạo `Decimal` từ chuỗi thập phân hoặc dữ liệu nguồn đã có ngữ nghĩa thập phân**, không tạo từ `float` rồi mặc định mất mát trước đó đã được khôi phục:

```python
print(Decimal("0.1"))  # Chính xác là 0.1 trong biểu diễn thập phân
print(Decimal(0.1))    # Mang giá trị xấp xỉ binary64 của 0.1
```

`Decimal` cũng chịu **ngữ cảnh độ chính xác và quy tắc làm tròn** của các phép toán, không biến mọi phép chia thành số thập phân hữu hạn chính xác. Ví dụ \(1/3\) vẫn cần độ chính xác hữu hạn để biểu diễn thập phân.

### Cách C — phân số chính xác khi phù hợp

Với tỉ lệ hoặc hệ số toán học hữu tỉ, có thể dùng cặp tử/mẫu hoặc lớp `Fraction` để giữ giá trị chính xác:

```python
from fractions import Fraction

ratio = Fraction(1, 3)
value = ratio * 6
print(value)  # 2
```

Nhưng tử số, mẫu số có thể tăng rất lớn và chi phí thao tác không hằng số; khi xuất ra giao diện hoặc chuyển sang đơn vị tiền, vẫn cần quy tắc làm tròn.

**Nguyên tắc thiết kế:** không có kiểu số nào luôn tối ưu. Số nguyên theo đơn vị nhỏ giúp đúng và đơn giản khi đơn vị cố định; `Decimal` hỗ trợ ngữ nghĩa thập phân và làm tròn rõ ràng; `Fraction` phù hợp tính toán hữu tỉ chính xác; `float` phù hợp nhiều phép tính khoa học và thống kê có dung sai.

## 11. Sai số tích lũy khi tính tổng nhiều số thực

Một phép cộng số thực đã có thể làm tròn. Khi cộng **rất nhiều** giá trị, sai số có thể tích lũy hoặc bị khuếch đại bởi thứ tự phép cộng.

Xét ba giá trị:

\[
10^{16},\quad1,\quad-10^{16}.
\]

Tổng toán học chính xác là **1**. Nhưng cộng từ trái sang phải trong binary64 có thể xảy ra:

\[
\operatorname{fl}(10^{16}+1)=10^{16},
\]

sau đó:

\[
\operatorname{fl}(10^{16}-10^{16})=0.
\]

Kết quả thành **0**, không phải 1.

```python
import math

values = [1e16, 1.0, -1e16]
print(sum(values))        # 0.0 với binary64 thông dụng
print(math.fsum(values))  # 1.0
```

`math.fsum` sử dụng một phương pháp cộng tổng có độ chính xác cao hơn so với phép cộng tuần tự thông thường; nó thường cho kết quả gần tổng toán học hơn. Nhưng không nên nhầm nó với **số học chính xác tùy ý** đối với mọi kiểu dữ liệu và mọi giới hạn dải biểu diễn.

### Những cách giảm sai số khi tổng hợp

- **Cộng bù (compensated summation):** các phương pháp như Kahan hoặc Neumaier dùng biến phụ để bù phần nhỏ bị mất khi làm tròn.
- **Cộng theo nhóm/đôi (pairwise summation):** giảm chiều dài chuỗi cộng lệch quy mô, thường có kết quả tốt hơn trong nhiều trường hợp.
- **Sắp xếp hoặc nhóm theo độ lớn:** đôi khi giúp giảm mất mát, nhưng tác dụng phụ thuộc dữ liệu, dấu và thuật toán; không có thứ tự đơn giản luôn tối ưu.
- **Sử dụng kiểu số phù hợp:** cộng chính xác bằng số nguyên hoặc số thập phân có đủ độ chính xác nếu nghiệp vụ yêu cầu.
- **Theo dõi quy mô dữ liệu:** số phần tử, giá trị cực đại và số bit cần thiết cho tổng.

### Không được giả định phép cộng dấu phẩy động có tính kết hợp

Trong số học thực:

\[
(a+b)+c=a+(b+c).
\]

Nhưng với số thực máy:

\[
\operatorname{fl}(\operatorname{fl}(a+b)+c)
\]

không nhất thiết bằng:

\[
\operatorname{fl}(a+\operatorname{fl}(b+c)).
\]

Điều này ảnh hưởng **phép tổng hợp song song**, nơi thứ tự các bước cộng có thể thay đổi theo cách chia dữ liệu hoặc thời điểm các tác vụ hoàn thành. Hai lần tính có thể khác ở vài bit cuối dù dùng cùng đầu vào. Nếu ứng dụng yêu cầu **tái lập chính xác từng bit**, cần quy định thứ tự gom nhóm, thuật toán và môi trường thực thi rõ ràng.

## 12. So sánh số thực bằng dung sai thay vì bằng tuyệt đối

Với số thực nhị phân, kiểm tra `x == y` có thể không phù hợp khi `x` và `y` được tính qua những chuỗi phép toán khác nhau. Tuy vậy, **không phải lúc nào cũng nên thay mọi phép so sánh bằng dung sai**.

Ví dụ, kiểm tra một giá trị tính toán gần `0.3`:

```python
import math

x = 0.1 + 0.2
print(x == 0.3)                 # False
print(math.isclose(x, 0.3))     # True với dung sai mặc định của Python
```

Một tiêu chí phổ biến dùng cả dung sai tương đối và tuyệt đối:

\[
|a-b|\le\max\left(
\mathrm{relTol}\cdot\max(|a|,|b|),\,
\mathrm{absTol}
\right).
\]

Trong Python, `math.isclose(a, b, rel_tol=..., abs_tol=...)` sử dụng dạng tiêu chí này đối với số hữu hạn, với các quy tắc riêng cho vô cực và NaN.

### Vì sao cần cả hai loại dung sai?

- **Dung sai tương đối** phù hợp khi sai số được phép tăng theo độ lớn của kết quả.
- **Dung sai tuyệt đối** quan trọng khi kết quả gần 0, vì sai số tương đối tại 0 không xác định.

Ví dụ, nếu một cảm biến có độ chính xác được đặc tả là khoảng ±0,01 đơn vị đo, ta có thể cần `abs_tol=0.01` cho một kiểm tra tương ứng, sau khi làm rõ đây là giới hạn nào và mức tin cậy ra sao. Không nên sao chép `1e-9` hoặc một giá trị bất kỳ vào mọi lĩnh vực.

### Khi nào so sánh chính xác là cần thiết?

Với:

- số lượng phần tử;
- mã định danh;
- số tiền ở đơn vị nhỏ được lưu bằng số nguyên;
- giá trị Boolean;
- các trạng thái rời rạc theo đặc tả,

phép bằng chính xác thường **đúng và cần thiết**. Nếu dùng dung sai cho chỉ số hoặc số dư nguyên, chương trình có thể chấp nhận kết quả **sai một đơn vị**.

### Dung sai không tự khắc phục lỗi thuật toán

Nếu kết quả đúng là 100 nhưng chương trình trả 90, tăng `abs_tol` lên 10 chỉ làm bài kiểm thử qua, chứ không sửa lỗi. Dung sai phải được chọn theo **độ nhạy, sai số đầu vào, đặc tả và mục tiêu sử dụng**, không phải theo mức thuận tiện để các bài test đều thành công.

## 13. Phép biến đổi đại số và độ ổn định của thuật toán

Trong toán học, hai công thức tương đương có thể cho cùng đáp án. Nhưng khi tính trên máy, chúng có thể khác **độ nhạy với sai số trung gian**.

### Ví dụ: nghiệm của phương trình bậc hai

Với:

\[
ax^2+bx+c=0,\qquad a\ne0,
\]

biệt thức:

\[
D=b^2-4ac.
\]

Khi \(D\ge0\), công thức nghiệm thực thông thường:

\[
x_{1,2}=\frac{-b\pm\sqrt D}{2a}.
\]

Nếu `b` có độ lớn rất lớn, một trong các tử số `-b ± sqrt(D)` có thể là **hiệu của hai số gần bằng nhau**, gây mất chữ số có nghĩa. Một cách triển khai ổn định hơn trên nhiều trường hợp dùng:

\[
q=-\frac12\left(b+\operatorname{sign}(b)\sqrt D\right),
\]

với `sign(b)` chọn 1 khi `b>=0` và −1 khi `b<0`. Sau đó:

\[
x_1=\frac qa,\qquad x_2=\frac cq,
\]

trong trường hợp `q != 0`. Phép tính `x_2=c/q` dựa trên tích hai nghiệm bằng `c/a` theo hệ thức Viète.

Mục tiêu của công thức này là tránh trừ hai số gần nhau trong một nhánh. Nhưng nó vẫn cần xử lý **biệt thức âm, \(c=0\), \(q=0\), nguy cơ tràn \(b^2\) hoặc \(4ac\)** và các trường hợp cực trị. Một “công thức ổn định” **không đồng nghĩa** đã đủ là một thư viện giải phương trình robust cho mọi giá trị đầu vào.

### Khi nào nên đổi cách giải?

Một số hướng thiết kế:

1. **Biến đổi đại số** để tránh phép trừ hai số gần nhau.
2. **Đổi thang đo (scaling)** khi giá trị trung gian quá lớn hoặc quá nhỏ.
3. **Thay thứ tự phép tính** hoặc dùng tổng chính xác hơn.
4. **Đổi loại số** sang số nguyên, thập phân hoặc số có độ chính xác cao hơn khi yêu cầu.
5. **Chấp nhận kết quả xấp xỉ có dung sai**, nhưng phải định nghĩa rõ tiêu chí kiểm tra.

Việc thay đổi thuật toán phải dựa trên **phân tích lỗi có thể xuất hiện**, chứ không phải cứ dùng nhiều phép toán hơn thì kết quả tự chính xác hơn.

## 14. Sai số số học trong cơ sở dữ liệu, mạng và hệ điều hành

Độ đúng số học của một hàm có thể bị phá vỡ khi dữ liệu đi qua các **ranh giới kiểu và giao thức**.

### 14.1. Cơ sở dữ liệu: kiểu số và tổng hợp

Một hệ quản trị cơ sở dữ liệu thường cung cấp các kiểu như:

- kiểu nguyên với độ rộng giới hạn;
- kiểu số thập phân chính xác có khai báo **precision/scale**;
- kiểu số thực gần đúng;
- các kiểu thời gian và khoảng thời gian.

Ví dụ, một cột `DECIMAL(12,2)` thường được hiểu là tối đa 12 chữ số thập phân tổng cộng, trong đó 2 chữ số sau dấu thập phân, nhưng **quy tắc làm tròn, kiểm tra tràn và trả lỗi** phụ thuộc hệ quản trị và cấu hình cụ thể.

Khi cộng dữ liệu bằng `SUM`, phải xem kiểu dữ liệu **của phép tổng hợp**, không chỉ kiểu của từng dòng. Một triệu dòng có số lượng nhỏ vẫn có thể tạo tổng lớn hơn kiểu chứa đầu vào. Nếu một cột giá được lưu dưới dạng gần đúng, phép cộng tổng có thể chịu sai số dấu phẩy động; nếu dùng số thập phân chính xác thì cần xét cách mở rộng precision/scale khi tổng hợp.

**Không nên mặc định** kết quả từ `SUM(price)` ở cơ sở dữ liệu có cùng kiểu và quy tắc làm tròn như kết quả cộng từng giá trong ứng dụng. Muốn đối soát, phải thống nhất đơn vị, định dạng, giai đoạn làm tròn và kiểu nhận kết quả.

### 14.2. API và truyền JSON

Giả sử một dịch vụ gửi mã giao dịch số nguyên 64 bit bằng JSON:

```json
{
  "transaction_id": 9007199254740993,
  "amount_minor": 1250
}
```

Giá trị `9007199254740993` **lớn hơn số nguyên an toàn lớn nhất** của JavaScript `Number` là `9007199254740991`. Nếu khách JavaScript phân tích nó thành `Number`, nó có thể bị làm tròn thành **9007199254740992**, khiến mã giao dịch không còn chính xác.

Để bảo toàn định danh lớn qua nhiều nền tảng, một hợp đồng API có thể gửi mã dưới dạng **chuỗi ký tự thập phân** rồi kiểm tra/chuyển sang kiểu nguyên phù hợp ở nơi nhận:

```json
{
  "transaction_id": "9007199254740993",
  "amount_minor": 1250
}
```

Đây là một lựa chọn thiết kế giao thức, không phải quy tắc rằng mọi số lớn trong JSON đều phải là chuỗi. Điều quan trọng là **cả người gửi và người nhận cùng cam kết ngữ nghĩa và miền giá trị**.

### 14.3. Thời gian và dấu thời gian

Một mốc thời gian rất lớn được lưu bằng số thực rồi cộng thêm lượng thời gian cực nhỏ có thể làm mất phần tăng vì **độ phân giải của số thực giảm ở trị tuyệt đối lớn**. Khi cần tính khoảng thời gian chính xác theo microsecond hoặc nanosecond, hệ thống có thể dùng:

- số nguyên đếm đơn vị thời gian từ một mốc rõ ràng;
- cặp giây và phần nhỏ;
- kiểu thời gian chuyên dụng được xác định trong thư viện.

Nhưng số nguyên đếm nanosecond cũng có giới hạn dải thời gian và có thể tràn; phải xác định **epoch, đơn vị, phạm vi và cách chuyển đổi**.

### 14.4. Thứ tự thực thi và tính tái lập

Hệ điều hành và môi trường song song có thể làm các tác vụ hoàn thành theo thứ tự khác nhau. Nếu mỗi tác vụ đóng góp một số thực vào tổng, **thứ tự gộp kết quả** có thể làm khác những bit cuối của tổng.

Các môi trường cũng có thể sử dụng những chế độ làm tròn, phép nhân-cộng hợp nhất (FMA) hoặc thư viện toán học khác nhau. Nếu hệ thống cần tái lập chính xác từng bit (ví dụ đối chiếu mô phỏng, kiểm toán quy trình tính), phải xác định rõ:

1. Kiểu và định dạng số.
2. Cách ghép thứ tự các phép toán.
3. Chế độ làm tròn.
4. Phiên bản/môi trường thư viện và những tối ưu hóa có thể thay đổi phép tính.

Không phải mọi chương trình đều cần mức kiểm soát này. Với phân tích thống kê cho phép sai số, **kiểm tra tính tương đương theo dung sai** có thể phù hợp hơn yêu cầu từng bit trùng nhau.

## 15. Đặc tả và kiểm thử độ đúng số học

Một đặc tả tốt không chỉ ghi công thức toán học mà còn ghi **miền biểu diễn và hợp đồng lỗi**.

### Ví dụ hợp đồng: tính tổng tiền theo đơn vị nguyên

Giả sử cần tính tổng \(n\) khoản tiền `amounts`, từng khoản là số nguyên không âm, kết quả phải nằm trong kiểu có dấu 64 bit:

**Tiền điều kiện:**

\[
\forall a_i\in amounts:\quad 0\le a_i\le 2^{63}-1.
\]

**Hậu điều kiện trên nhánh thành công:**

\[
\text{result}=\sum_{i=1}^{n}a_i,\qquad
0\le\text{result}\le2^{63}-1.
\]

**Nhánh thất bại:** nếu tổng toán học vượt cận trên, trả lỗi tràn **trước khi lưu giá trị sai**. Không thay đổi đầu vào.

```python
INT64_MAX = (1 << 63) - 1


def sum_nonnegative_int64(amounts: list[int]) -> int:
    total = 0
    for amount in amounts:
        if type(amount) is not int or not (0 <= amount <= INT64_MAX):
            raise ValueError("Khoản tiền không hợp lệ")
        if total > INT64_MAX - amount:
            raise OverflowError("Tổng vượt int64")
        total += amount
    return total


print(sum_nonnegative_int64([]))              # 0
print(sum_nonnegative_int64([100, 200, 300])) # 600
```

**Bất biến vòng lặp:** sau khi đã xử lý \(k\) khoản, `total` bằng tổng toán học của đúng \(k\) khoản đầu và còn nằm trong \([0,INT64\_MAX]\). Mỗi lượt kiểm tra phép cộng trước khi thay đổi trạng thái, nên tính chất được duy trì.

Nếu phải **cập nhật cơ sở dữ liệu** sau mỗi khoản thay vì chỉ trả một giá trị trong bộ nhớ, hợp đồng còn cần quy định các tác dụng phụ khi gặp lỗi ở giữa. Chẳng hạn, nếu yêu cầu “hoặc lưu tất cả, hoặc không lưu gì”, phải xét cơ chế transaction.

### Ma trận kiểm thử các nhóm lỗi số học

| Nhóm | Dữ liệu thử | Điều kỳ vọng |
| --- | --- | --- |
| Biên số nguyên | `MAX`, `MAX+1`, `MIN`, `MIN-1` nếu biểu diễn được ở đầu vào | Không chuyển sai hoặc tràn âm thầm |
| Cộng/nhân trung gian | Hai số gần `MAX` | Chặn tràn **trước** phép tính |
| Rỗng và số 0 | Mảng rỗng, chia cho 0, nhân với 0 | Có quy tắc cơ sở/lỗi rõ ràng |
| Số âm | Giá trị âm, `MIN`, cách làm tròn giá trị âm | Không suy diễn quy tắc của số dương |
| Dấu phẩy động | `0.1+0.2`, `1e16+1` | Không dùng so sánh/kiểu sai |
| Hủy chữ số có nghĩa | `sqrt(x²+1)-x` với `x` lớn | Nhận diện sai số quá lớn |
| Tích lũy | `[1e16,1,-1e16]` | Kiểm tra tổng ổn định hoặc tham chiếu |
| NaN / vô cực | Giá trị không hữu hạn | Từ chối hoặc định nghĩa chính sách xử lý |
| Làm tròn tại điểm hòa | `2.665` khi làm tròn hai chữ số | Đúng chế độ và thời điểm làm tròn |
| Giao thức | Số nguyên lớn hơn \(2^{53}-1\) đi qua JavaScript | Định danh không bị thay đổi |

### Kiểm thử với lời giải tham chiếu

Khi kiểm tra thuật toán số, có thể dùng:

- **Số nguyên tùy ý** để tạo kết quả tham chiếu chính xác trước khi ép vào kiểu 32/64 bit.
- **`Decimal` hoặc `Fraction`** từ dữ liệu chính xác để tính các trường hợp mà số thực nhị phân gây sai khác.
- **Bài kiểm thử thuộc tính**: ví dụ một hàm cộng checked phải trả tổng toán học khi nằm trong miền, và phải báo lỗi khi vượt cận.
- **Phản ví dụ thu nhỏ**: khi test thất bại với một bộ dữ liệu dài, giảm còn vài giá trị làm lộ nguyên nhân như `MAX+1` hoặc `[1e16,1,-1e16]`.

Khi dùng tham chiếu, cũng phải kiểm tra **tính độc lập và độ tin cậy của oracle**. Nếu lời giải tham chiếu dùng cùng lỗi kiểu dữ liệu như mã đang kiểm thử, hai chương trình có thể đồng ý với một kết quả sai.

### Kiểm chứng số học và điều kiện máy

Bộ ba Hoare quen thuộc:

\[
\{P\}\ C\ \{Q\}
\]

có ý nghĩa khi \(P\) và \(Q\) được diễn giải theo **mô hình thực thi đang dùng**. Ví dụ, chứng minh tổng số nguyên không âm tăng đơn điệu chỉ đúng khi phép cộng không quay vòng/tràn âm trong miền đang xét.

Trong ngôn ngữ có tràn số nguyên signed không xác định, việc chứng minh dựa trên “sau khi tràn sẽ âm” không hợp lệ. Trong kiểu số thực, các biến đổi đại số như \( (a+b)+c=a+(b+c) \) có thể không được phép dùng như đẳng thức máy để thay đổi thứ tự tính nếu độ đúng yêu cầu kết quả từng bit.

**Điều kiện máy phải được đưa vào luận chứng tính đúng**, không chỉ vào phần tối ưu hiệu năng.

## 16. Những ngộ nhận thường dẫn đến lỗi

### Ngộ nhận 1: “Kiểu số có đủ bit cho đầu vào thì kết quả sẽ an toàn”

Sai. Hai số đều nằm trong `int32` vẫn có thể cho tổng hoặc tích nằm ngoài `int32`. Phải xét **tất cả giá trị trung gian và đầu ra**, kể cả biểu thức tính chỉ số, số byte và tổng nhóm.

### Ngộ nhận 2: “Tràn số nguyên sẽ luôn quay vòng”

Không đúng cho mọi ngôn ngữ. Java `int` có quy tắc quay vòng, số nguyên unsigned trong C/C++ có modulo, còn signed overflow thông thường trong C/C++ là undefined behavior. Kiểu Python `int` lại không có giới hạn cố định 32/64 bit như vậy.

### Ngộ nhận 3: “Số `double` có khoảng 15 chữ số, nên 0,1 được lưu chính xác”

Không phải mọi số thập phân ngắn đều là phân số nhị phân hữu hạn. `0.1` không biểu diễn chính xác bằng binary64; số chữ số có nghĩa là một **giới hạn độ chính xác**, không phải bảo đảm bảo toàn tất cả các phân số thập phân.

### Ngộ nhận 4: “Làm tròn đúng từng bước thì tổng tự đúng”

Nếu nghiệp vụ yêu cầu **làm tròn sau khi cộng**, việc làm tròn từng dòng có thể cho tổng khác. Ngược lại, nếu nghiệp vụ yêu cầu làm tròn từng dòng, chỉ làm tròn tổng có thể sai. Không thể tự chọn thời điểm làm tròn theo sở thích triển khai.

### Ngộ nhận 5: “Dùng `math.isclose` cho mọi phép bằng là an toàn”

Không đúng với số lượng hàng hóa, mã định danh, chỉ số hay số tiền nguyên. Dung sai quá rộng có thể cho phép sai sót đáng lẽ phải bị từ chối. Chỉ dùng so sánh gần đúng khi **đầu ra thực sự là đại lượng xấp xỉ** và đã có tiêu chí sai số.

### Ngộ nhận 6: “NaN là một số như mọi số khác”

NaN có ngữ nghĩa so sánh đặc biệt: nó không bằng chính nó. Cần quy định NaN và vô cực được chấp nhận, bỏ qua, lan truyền hay làm thất bại phép xử lý. Không nên mặc định sắp xếp, so sánh biên và tính trung bình vẫn có ý nghĩa bình thường.

### Ngộ nhận 7: “Hai công thức tương đương về đại số sẽ luôn cho cùng kết quả máy”

Không phải khi phép toán làm tròn ở các bước trung gian. Thứ tự cộng, trừ hai số gần nhau, phép nhân tạo giá trị quá lớn và chuyển kiểu có thể thay đổi kết quả. **Tương đương toán học** khác **tương đương thực thi hữu hạn**.

### Ngộ nhận 8: “Kết quả ứng dụng đúng thì khi truyền qua mạng vẫn đúng”

Một `int64` chính xác có thể bị chuyển thành `Number` không an toàn ở ứng dụng JavaScript. Một giá trị thập phân có thể bị chuyển thành nhị phân gần đúng, hoặc đơn vị tiền bị hiểu khác nhau. Độ đúng số học cần được bảo toàn **xuyên qua mọi ranh giới dữ liệu**.

## 17. Bài tập tự luyện

Trước khi xem đáp án, hãy ghi rõ **kiểu dữ liệu**, **miền giá trị**, **quy tắc làm tròn** và liệu phép tính đang xét là chính xác hay xấp xỉ.

**Bài 1 — Tràn số nguyên.** Một kiểu số nguyên bù hai có dấu 8 bit được định nghĩa quay vòng modulo \(2^8\) khi cộng. Tính kết quả máy của phép `120 + 10` và so sánh với tổng toán học.

**Bài 2 — Kiểm tra tràn trước phép nhân.** Với số nguyên không âm tối đa bằng \(2^{63}-1\), hãy nêu điều kiện kiểm tra trước khi tính `a*b`. Vì sao phải xử lý riêng `b=0`?

**Bài 3 — Tràn ở giá trị trung gian.** Một hàm tính trung bình hai số nguyên gần giá trị lớn nhất bằng `(a+b)//2`. Tại sao kết quả có thể sai dù trung bình toán học nằm trong miền biểu diễn?

**Bài 4 — Biểu diễn thập phân.** Giải thích vì sao `0.1 + 0.2 == 0.3` có thể sai với binary64. Nêu một lựa chọn kiểu dữ liệu phù hợp nếu cần phép cộng thập phân chính xác của những giá trị đầu vào như `"0.1"` và `"0.2"`.

**Bài 5 — Làm tròn theo quy tắc.** Với số thập phân chính xác `2.665`, làm tròn tới hai chữ số sau dấu thập phân theo `half-up` và `half-even` cho các kết quả nào?

**Bài 6 — Thời điểm làm tròn.** Có ba khoản chính xác bằng `0.005` đơn vị, cần làm tròn tới `0.01` theo `half-up`. Tính tổng nếu làm tròn từng dòng rồi cộng, và nếu cộng trước rồi làm tròn một lần.

**Bài 7 — Mất độ chính xác trong phép cộng.** Tại sao cộng lần lượt `[1e16, 1.0, -1e16]` bằng binary64 có thể trả 0 dù tổng toán học là 1? Đề xuất cách cải thiện.

**Bài 8 — Hủy chữ số có nghĩa.** Với \(x=10^8\), giải thích vì sao tính `sqrt(x*x+1)-x` có thể trả gần 0 không chính xác. Viết công thức toán học tương đương giúp tránh phép trừ gần bằng nhau.

**Bài 9 — Dung sai gần 0.** Khi kết quả kỳ vọng là 0, chỉ dùng kiểm tra sai số tương đối `abs(error)/abs(expected)` có vấn đề gì? Nên dùng loại dung sai nào?

**Bài 10 — Mã định danh qua mạng.** Một `transaction_id` mang giá trị `9007199254740993`. Giải thích vì sao khách dùng JavaScript `Number` có thể không giữ được giá trị và nêu một cách định dạng API khắc phục.

**Bài 11 — Kiểu dữ liệu của kết quả.** Dữ liệu là một triệu bản ghi, mỗi bản ghi có giá trị 10.000.000. Tính tổng toán học. Kiểu số nguyên có dấu 32 bit có đủ không? Cần lưu ý điều gì nếu dùng cơ sở dữ liệu?

**Bài 12 — Chứng minh bất biến khi cộng có kiểm tra.** Với hàm `sum_nonnegative_int64`, hãy phát biểu một bất biến và giải thích vì sao phép kiểm tra `total > INT64_MAX - amount` phải chạy trước `total += amount`.

**Bài 13 — Sai khác khi xử lý song song.** Vì sao một phép tính tổng số thực song song có thể cho kết quả khác vài bit cuối ở những lần chạy khác nhau? Khi nào yêu cầu “trùng từng bit” là hợp lý hơn kiểm tra dung sai?

**Bài 14 — Đầu vào ngoại lệ.** Một thuật toán tính trung bình trên mảng số thực nhận các giá trị `NaN`, `+Infinity` và mảng rỗng. Hãy đề xuất ba quy tắc xử lý cần ghi vào đặc tả, thay vì để ngôn ngữ tự quyết định ngầm.

### Đáp án và gợi ý đối chiếu

**Bài 1.** Miền signed 8 bit là \([-128,127]\). Tổng toán học `120+10=130` vượt cận; theo quy tắc quay vòng đã cho, `130-256=-126`. Kết quả máy là **−126**, không phải 130.

**Bài 2.** Với `b>0`, chỉ nhân khi `a <= INT64_MAX // b`. Nếu `b=0`, tích bằng 0, và không được tính `INT64_MAX // b` vì chia cho 0.

**Bài 3.** Phép cộng `a+b` có thể tràn **trước** khi chia 2. Cần phép toán/kiểu đủ rộng, công thức biến đổi có chứng minh trên miền đầu vào hoặc thư viện tính trung bình an toàn theo ngôn ngữ.

**Bài 4.** Phân số thập phân 0,1 và 0,2 không biểu diễn hữu hạn chính xác trong nhị phân, nên đầu vào và kết quả trung gian được làm tròn. Có thể dùng `Decimal("0.1") + Decimal("0.2")` để giữ chính xác phép cộng thập phân của các giá trị này.

**Bài 5.** Theo `half-up`: **2.67**. Theo `half-even`: **2.66**, vì chữ số cuối giữ lại là 6 chẵn ở điểm hòa.

**Bài 6.** Làm tròn từng dòng: `0.01+0.01+0.01=0.03`. Cộng trước: `0.005*3=0.015`, làm tròn một lần thành **0.02**.

**Bài 7.** `1e16+1.0` được làm tròn về `1e16`, sau đó trừ `1e16` được 0. Có thể dùng tổng độ chính xác cao hơn như `math.fsum`, cộng bù hoặc biểu diễn chính xác phù hợp.

**Bài 8.** `sqrt(x²+1)` gần bằng `x`, phép trừ làm mất chữ số có nghĩa. Biến đổi:

\[
\sqrt{x^2+1}-x=\frac{1}{\sqrt{x^2+1}+x}.
\]

Với \(x=10^8\), giá trị gần \(5\times10^{-9}\). Có thể dùng `math.hypot(x, 1.0)` trong mẫu số để giảm rủi ro khi tính tổng bình phương.

**Bài 9.** Sai số tương đối theo `abs(expected)` không xác định khi `expected=0`. Cần dùng **dung sai tuyệt đối** hoặc tiêu chí được xác định riêng quanh 0, có xét đơn vị và độ chính xác yêu cầu.

**Bài 10.** `Number` có miền số nguyên an toàn giới hạn ở \(2^{53}-1\). Giá trị đã cho nằm ngoài miền nên có thể bị làm tròn. Một cách bảo toàn định danh là truyền **chuỗi thập phân**, sau đó phân tích bằng kiểu nguyên thích hợp, chẳng hạn `BigInt` trong JavaScript nếu cần số học nguyên.

**Bài 11.** Tổng là \(1.000.000\times10.000.000=10^{13}\), lớn hơn cận trên signed 32 bit \(2.147.483.647\). Cần kiểu chứa tổng phù hợp như signed 64 bit nếu mọi thao tác trung gian vẫn nằm trong miền. Với cơ sở dữ liệu, phải kiểm tra cả **kiểu của `SUM` và kiểu nhận dữ liệu** ở ứng dụng.

**Bài 12.** Sau \(k\) lượt, `total` bằng tổng chính xác của \(k\) khoản đã xét và thuộc \([0,INT64\_MAX]\). Kiểm tra trước để không thực hiện phép cộng vượt phạm vi kiểu; nếu vượt, phát hiện lỗi mà chưa phá bất biến.

**Bài 13.** Phép cộng float không có tính kết hợp chính xác; các lịch xử lý song song tạo thứ tự gom nhóm khác. Yêu cầu từng bit hợp lý khi cần tái lập, đối soát hoặc kiểm chứng chính xác; với một số ứng dụng khoa học, dung sai có cơ sở có thể phù hợp hơn.

**Bài 14.** Có thể quy định: **từ chối NaN/vô cực** hoặc xử lý theo chính sách được công bố; **không tính trung bình mảng rỗng** mà trả lỗi/`None`; **nêu rõ đơn vị, kiểu và phạm vi đầu vào**. Nếu quyết định bỏ qua giá trị thiếu, phải phân biệt `NaN` với bản ghi không có dữ liệu và nêu cách đếm mẫu.

## 18. Quy trình thực hành và danh sách tự kiểm

Khi thiết kế bất kỳ phép tính số nào trong chương trình, hãy dùng quy trình sau:

1. **Làm rõ đại lượng:** đang đếm, tính tiền, xử lý cảm biến, mô phỏng hay quản lý chỉ số?
2. **Định nghĩa miền và đơn vị:** đầu vào âm được không, khoảng giá trị bao nhiêu, kết quả cần độ phân giải nào?
3. **Chọn kiểu biểu diễn:** nguyên cố định, nguyên tùy ý, thập phân, phân số hay số thực nhị phân?
4. **Ước lượng giá trị lớn nhất của từng phép toán trung gian:** cộng, nhân, tính kích thước, đổi đơn vị và tổng nhóm có vượt kiểu không?
5. **Quy định xử lý tràn:** từ chối, nâng kiểu, dùng checked arithmetic hay phép tính modulo khi thực sự có ý nghĩa?
6. **Quy định làm tròn:** chế độ, chữ số/đơn vị đích, bước áp dụng và cách xử lý số âm.
7. **Đánh giá ổn định số:** có trừ hai số gần nhau, cộng giá trị rất chênh lệch hay tính với dải cực lớn không?
8. **Phát biểu tiêu chí đúng:** bằng chính xác hay sai số trong dung sai; nếu dung sai, cơ sở lựa chọn là gì?
9. **Kiểm tra đường truyền dữ liệu:** kiểu SQL, JSON, JavaScript, dữ liệu từ cảm biến và đơn vị có nhất quán không?
10. **Thử trường hợp biên:** \(MIN,MAX\), 0, mảng rỗng, điểm hòa làm tròn, số dưới chuẩn, NaN và vô cực.
11. **Đối chiếu với tham chiếu:** dùng kiểu có độ chính xác cao hơn hoặc cách giải độc lập nếu có thể.
12. **Ghi chú điều kiện thực thi:** phiên bản thư viện, thứ tự song song, môi trường máy và cơ chế báo lỗi khi chúng ảnh hưởng kết quả.

**Độ đúng số học** không chỉ nằm trong một công thức. Nó phụ thuộc vào **đặc tả bài toán, miền biểu diễn, thứ tự tính toán, quy tắc làm tròn và môi trường thực thi**. Với số nguyên, hãy kiểm tra tràn và miền của từng phép trung gian; với số thực, hãy phân biệt giá trị lý tưởng với xấp xỉ, chú ý mất chữ số có nghĩa và chọn tiêu chí sai số hợp lý. Khi đi qua cơ sở dữ liệu, mạng hoặc các ngôn ngữ khác nhau, phải giữ nguyên những cam kết ấy. Một chương trình thực sự đúng là chương trình **đúng theo hợp đồng số học đã công bố**, không phải chương trình chỉ tình cờ cho vài kết quả quen thuộc.
