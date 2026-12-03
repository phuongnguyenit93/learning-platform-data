# Nhân số nguyên theo cách học ở trường và theo Karatsuba

Khi nhân hai số nguyên lớn, chi phí không thể được mô tả chính xác chỉ bằng cách đếm “một phép nhân”. Nếu mỗi toán hạng có hàng nghìn hoặc hàng triệu bit, phép nhân phải xử lý nhiều bit nhớ, bit tích riêng và kết quả trung gian. Phân tích độ phức tạp bit (*bit complexity*) đếm công việc theo độ dài biểu diễn nhị phân của các số.

Với hai số không âm có tối đa `b` bit, thuật toán nhân theo cách học ở trường thực hiện `Θ(b²)` công việc bit. Thuật toán Karatsuba giảm số phép nhân đệ quy từ bốn xuống ba bằng cách tách mỗi số thành hai nửa và dùng một phép nhân kết hợp. Truy hồi của nó là:

\[
T(b)=3T(b/2)+O(b),
\]

nên:

\[
\boxed{T(b)=\Theta(b^{\log_2 3})\approx\Theta(b^{1.585}).}
\]

Karatsuba nhanh hơn về mặt tiệm cận khi kích thước đủ lớn, dù hằng số và chi phí cấp phát khiến phép nhân học ở trường thường hiệu quả hơn ở kích thước nhỏ. Bài học này định nghĩa mô hình bit, phân tích phép nhân cổ điển, xây dựng công thức Karatsuba, giải truy hồi và so sánh các yếu tố thực tế khi triển khai.

## 1. Vì sao cần độ phức tạp bit?

Trong mô hình số học đơn giản, ta có thể xem cộng hoặc nhân hai số là một phép toán đơn vị. Cách đếm này phù hợp khi các số có kích thước cố định, nhưng không phù hợp khi số nguyên có độ dài tùy ý.

Ví dụ, hai số nguyên 8 bit và hai số nguyên 1.000.000 bit đều được tính là “một phép nhân” trong mô hình đơn vị. Trên máy tính thực tế, phép nhân thứ hai phải xử lý lượng dữ liệu lớn hơn rất nhiều.

Độ dài bit của số nguyên không âm `x` là:

\[
\ell(x)=\begin{cases}
1,&x=0,\\
\lfloor\log_2 x\rfloor+1,&x>0.
\end{cases}
\]

Nếu hai toán hạng có tối đa `b` bit, tích của chúng có tối đa `2b` bit:

\[
0\le xy<2^{2b}.
\]

Vì vậy, đầu ra cũng có kích thước tuyến tính theo `b`. Mọi thuật toán xuất tích tường minh phải ghi ít nhất `Ω(b)` bit trong trường hợp tổng quát.

## 2. Biểu diễn nhị phân và các thao tác cơ bản

Một số nguyên không âm có thể được biểu diễn dưới dạng:

\[
x=x_{b-1}2^{b-1}+\cdots+x_1 2+x_0,
\qquad x_i\in\{0,1\}.
\]

Ví dụ:

\[
13=(1101)_2=1\cdot2^3+1\cdot2^2+0\cdot2+1.
\]

Với hai số có tối đa `b` bit:

- Cộng hai số cần `O(b)` phép toán bit vì phải quét các vị trí và truyền bit nhớ.
- Trừ hai số có độ dài `b` cần `O(b)` phép toán bit.
- Dịch trái `k` bit tương đương nhân với `2^k`; nếu phải tạo biểu diễn mới, chi phí ghi/di chuyển bit là `O(b+k)`.
- So sánh hai số cần `O(b)` trong trường hợp tổng quát nếu phải kiểm tra độ dài và các bit.

Trong phân tích thuật toán nhân, các phép cộng, trừ và dịch có chi phí tuyến tính theo độ dài toán hạng. Đây là phần chi phí cần đưa vào truy hồi của Karatsuba.

## 3. Nhân số nguyên theo cách học ở trường

Thuật toán nhân thông thường nhân từng chữ số của số thứ nhất với từng chữ số của số thứ hai, rồi cộng các tích riêng theo vị trí.

Với biểu diễn nhị phân:

\[
x=\sum_{i=0}^{b-1}x_i2^i,
\qquad
y=\sum_{j=0}^{b-1}y_j2^j.
\]

Tích là:

\[
xy=\sum_{i=0}^{b-1}\sum_{j=0}^{b-1}x_i y_j2^{i+j}.
\]

Có `b²` cặp bit `(x_i,y_j)`. Mỗi cặp tạo ra một tích bit và đóng góp vào vị trí `i+j`; việc cộng các tích riêng xử lý các bit nhớ.

### 3.1. Mã giả

```text
SCHOOL-MULTIPLY(x, y):
    result = 0
    shift = 0

    while y > 0:
        if least_significant_bit(y) == 1:
            result = result + (x << shift)
        y = y >> 1
        shift = shift + 1

    return result
```

Mã giả trên minh họa nhân nhị phân bằng các tích riêng tương ứng với bit `1` của `y`. Khi cài đặt trực tiếp bằng các mảng bit, ta có thể tạo và cộng tối đa `b` tích riêng, mỗi tích có độ dài `O(b)`. Một cách đếm tương đương là xử lý `b²` cặp bit và các bit nhớ.

### 3.2. Phân tích thời gian

Có `b` vị trí bit trong mỗi toán hạng. Số cặp bit cần xử lý là:

\[
b\cdot b=b^2.
\]

Mỗi cặp cần số thao tác bit hằng số để tạo tích bit và cộng vào vùng kết quả; các bit nhớ cũng được xử lý trong tổng số bước bậc hai. Do đó:

\[
\boxed{T_{school}(b)=\Theta(b^2).}
\]

Nếu hai toán hạng có độ dài khác nhau `b_1` và `b_2`, phép nhân học ở trường có chi phí `Θ(b_1b_2)` trong mô hình bit thông thường.

### 3.3. Ví dụ nhân nhị phân

Xét:

\[
(1011)_2\times(0110)_2=11\times6=66=(1000010)_2.
\]

Các tích riêng theo bit của số thứ hai:

```text
             1011
          x  0110
          --------
             0000   (bit 0 bằng 0)
            1011    (bit 1 bằng 1, dịch 1)
           1011     (bit 2 bằng 1, dịch 2)
          0000      (bit 3 bằng 0, dịch 3)
          --------
          1000010
```

Ví dụ nhỏ này cho thấy cách tạo tích riêng. Khi số bit tăng, số cặp bit tăng theo bình phương.

## 4. Ý tưởng chia để trị của Karatsuba

Karatsuba giảm số phép nhân đệ quy bằng cách chia mỗi số thành hai nửa. Chọn `m` gần bằng một nửa số bit và viết:

\[
x=a2^m+b,
\qquad
y=c2^m+d,
\]

trong đó `a,c` chứa phần bit cao và `b,d` chứa phần bit thấp.

Khai triển trực tiếp:

\[
xy=ac\,2^{2m}+(ad+bc)2^m+bd.
\]

Nếu tính riêng `ac`, `ad`, `bc`, `bd`, ta cần bốn phép nhân kích thước khoảng `b/2`. Karatsuba nhận ra có thể tính tổng chéo `ad+bc` bằng một phép nhân bổ sung:

\[
(a+b)(c+d)=ac+ad+bc+bd.
\]

Đặt:

\[
z_2=ac,
\qquad z_0=bd,
\]

\[
z_1=(a+b)(c+d)-z_2-z_0.
\]

Khi đó:

\[
z_1=ad+bc.
\]

Tích cuối cùng là:

\[
\boxed{xy=z_2 2^{2m}+z_1 2^m+z_0.}
\]

Ta chỉ cần ba phép nhân đệ quy: `(a+b)(c+d)`, `ac` và `bd`. Các phép cộng, trừ và dịch còn lại có chi phí tuyến tính theo số bit.

## 5. Ví dụ Karatsuba bằng hệ cơ số 10

Để dễ nhìn phép tách, xét `12×34` trong cơ số 10. Chọn `m=1`:

\[
12=1\cdot10+2,
\qquad
34=3\cdot10+4.
\]

Tính ba tích:

\[
z_2=1\cdot3=3,
\]

\[
z_0=2\cdot4=8,
\]

\[
z_1=(1+2)(3+4)-3-8
=3\cdot7-11=10.
\]

Ghép lại:

\[
12\cdot34=3\cdot10^2+10\cdot10+8=408.
\]

Karatsuba dùng ba phép nhân một chữ số thay vì bốn phép nhân `1×1` trong công thức khai triển thông thường. Trên máy tính nhị phân, ta dùng `2^m` thay cho `10^m`; nguyên lý hoàn toàn tương tự.

## 6. Mã giả Karatsuba

Với hai số không âm, có thể mô tả thuật toán như sau:

```text
KARATSUBA(x, y):
    if x or y is small enough:
        return SCHOOL-MULTIPLY(x, y)

    b = max(bit_length(x), bit_length(y))
    m = floor(b / 2)

    a = x >> m
    low_x = x mod 2^m
    c = y >> m
    low_y = y mod 2^m

    z2 = KARATSUBA(a, c)
    z0 = KARATSUBA(low_x, low_y)
    z1 = KARATSUBA(a + low_x, c + low_y) - z2 - z0

    return (z2 << (2*m)) + (z1 << m) + z0
```

Các chi tiết triển khai cần chú ý:

- Nếu số bit lẻ, hai nửa có thể chênh nhau một bit; ta chọn `m=floor(b/2)` và xử lý các độ dài khác nhau.
- Tổng `a+low_x` hoặc `c+low_y` có thể cần thêm một bit, nhưng độ dài vẫn là `O(b/2)`.
- Khi một toán hạng đã nhỏ hơn ngưỡng cơ sở, dùng nhân học ở trường để tránh chi phí đệ quy.
- Với số nguyên có dấu, tách dấu khỏi trị tuyệt đối, nhân hai trị tuyệt đối rồi gán dấu cho tích.

## 7. Lập truy hồi cho Karatsuba

Giả sử hai toán hạng có khoảng `b` bit. Karatsuba thực hiện:

- Ba phép nhân đệ quy trên các số có khoảng `b/2` bit.
- Một số phép cộng và trừ các số có `O(b)` bit.
- Các phép dịch và ghép kết quả với tổng chi phí `O(b)` trong mô hình bit.

Vì vậy:

\[
\boxed{T(b)=3T(b/2)+O(b).}
\]

Điều kiện cơ sở là `T(b)=Θ(1)` khi `b` nhỏ hơn một ngưỡng cố định, hoặc `T(b)=Θ(b²)` nếu dùng nhân học ở trường cho các kích thước nhỏ. Điều kiện cơ sở không làm thay đổi bậc tiệm cận khi ngưỡng là hằng số.

## 8. Giải truy hồi bằng định lý Master

Truy hồi có dạng:

\[
T(b)=aT(b/c)+f(b)
\]

với:

\[
a=3,\qquad c=2,\qquad f(b)=\Theta(b).
\]

Ta tính:

\[
b^{\log_c a}=b^{\log_2 3}\approx b^{1.585}.
\]

Vì:

\[
f(b)=\Theta(b)
=O\left(b^{\log_2 3-\epsilon}\right)
\]

với một hằng số `ε>0`, trường hợp thứ nhất của định lý Master cho:

\[
\boxed{T(b)=\Theta(b^{\log_2 3}).}
\]

Giá trị số:

\[
\log_2 3\approx1.58496.
\]

Vì `1.585<2`, Karatsuba có bậc tăng chậm hơn nhân học ở trường `Θ(b²)` khi `b` đủ lớn.

## 9. So sánh số phép nhân đệ quy

Nếu chia mỗi toán hạng thành hai nửa:

| Phương pháp | Số phép nhân đệ quy ở mỗi mức | Truy hồi | Bậc thời gian bit |
|---|---:|---|---|
| Nhân khai triển bốn phần | `4` | `T(b)=4T(b/2)+O(b)` | `Θ(b²)` |
| Karatsuba | `3` | `T(b)=3T(b/2)+O(b)` | `Θ(b^1.585)` |

Giảm từ bốn xuống ba phép nhân đệ quy là thay đổi quyết định. Phần cộng/trừ chỉ tốn tuyến tính, nên không chi phối số mũ của truy hồi.

## 10. Cây đệ quy và trực giác về tốc độ

Ở mức đầu, Karatsuba xử lý một bài toán kích thước `b`. Mức kế tiếp có ba bài toán kích thước `b/2`; mức tiếp theo có chín bài toán kích thước `b/4`.

Ở mức `i`:

- Số bài toán con: `3^i`.
- Kích thước mỗi bài toán: `b/2^i`.
- Tổng chi phí cộng/trừ ở mức đó: xấp xỉ `3^i·O(b/2^i)=O(b(3/2)^i)`.

Độ sâu đệ quy là `log₂ b`. Số lá là:

\[
3^{\log_2 b}=b^{\log_2 3}.
\]

Các lá là các phép nhân kích thước nhỏ; tổng chi phí ở các mức cũng không vượt bậc `b^{log₂3}`. Điều này phù hợp với kết quả từ định lý Master.

## 11. Ví dụ so sánh theo độ dài bit

Giả sử mỗi toán hạng có `b=1024` bit.

Nhân học ở trường xử lý số lượng cặp bit ở bậc:

\[
1024^2=1,048,576.
\]

Karatsuba có số phép nhân cơ sở ở bậc:

\[
1024^{\log_2 3}\approx 3^{10}=59,049.
\]

Đây là so sánh số hạng tăng trưởng, không phải số phép toán máy chính xác. Karatsuba còn có các phép cộng, trừ, dịch, cấp phát và sao chép dữ liệu. Vì vậy, ở kích thước nhỏ, nó có thể chậm hơn nhân học ở trường dù có số mũ tốt hơn.

## 12. Ngưỡng chuyển thuật toán (crossover threshold)

Triển khai thực tế thường dùng chiến lược lai:

```text
MULTIPLY(x, y):
    if bit_length(x) <= threshold:
        return SCHOOL-MULTIPLY(x, y)
    else:
        return KARATSUBA(x, y)
```

Ngưỡng chuyển phụ thuộc vào:

- Chi phí cố định của lời gọi đệ quy.
- Tốc độ phép cộng và trừ số lớn.
- Cách lưu trữ mảng bit hoặc limb.
- Chi phí cấp phát và sao chép vùng nhớ trung gian.
- Bộ nhớ đệm CPU và kích thước từ máy.
- Tối ưu của trình biên dịch và thư viện số học.

Vì vậy không có một ngưỡng bit duy nhất phù hợp cho mọi ngôn ngữ hoặc phần cứng. Khi đo, nên thử nhiều kích thước và tìm vùng mà Karatsuba bắt đầu có lợi.

## 13. Độ dài hai toán hạng không bằng nhau

Phân tích `T(b)=3T(b/2)+O(b)` giả sử hai toán hạng có kích thước gần bằng nhau. Nếu độ dài lần lượt là `b_1` và `b_2`, với `b_1≫b_2`, chia đôi cả hai có thể không tận dụng tốt chênh lệch.

Một số lựa chọn:

- Dùng nhân học ở trường với chi phí `O(b_1b_2)`.
- Chia số dài thành các khối có kích thước gần bằng số ngắn rồi nhân và cộng các tích khối.
- Dùng các biến thể Karatsuba không cân bằng hoặc thuật toán chia khối.

Vì vậy, công thức `Θ(b^{1.585})` là cận cho trường hợp hai toán hạng có độ dài tương đương, không phải công thức duy nhất cho mọi cặp độ dài.

## 14. Chi phí bit, chi phí từ máy và mô hình số học

Một máy tính xử lý dữ liệu theo từ máy (*machine word*) có độ rộng cố định `w` bit. Một số nguyên `b` bit cần khoảng `b/w` từ máy.

Trong mô hình word-RAM, một phép toán trên một từ máy có thể được xem là hằng số. Nhưng một phép toán trên số nguyên `b` bit phải xử lý nhiều từ máy; chi phí của nó phụ thuộc `b`.

| Mô hình | Đơn vị chi phí | Cách nhìn phép nhân số lớn |
|---|---|---|
| Số học đơn vị | Một phép toán số học bất kể độ dài | Một phép nhân có chi phí `O(1)` theo giả định mô hình |
| Bit complexity | Phép toán trên bit | Nhân học `Θ(b²)`, Karatsuba `Θ(b^1.585)` |
| Word-RAM | Phép toán trên từ `w` bit | Cần tính số từ và thao tác giữa các từ |

Mô hình số học đơn vị hữu ích trong một số phân tích đại số, nhưng có thể đánh giá thấp chi phí khi số nguyên tăng độ dài. Với mật mã, số học chính xác, số nguyên lớn hoặc thuật toán dùng số rất lớn, bit complexity thường là mô hình cần thiết.

## 15. Bộ nhớ phụ và dữ liệu trung gian

Karatsuba cần lưu các phần cao/thấp, ba tích đệ quy và các tổng trung gian. Độ sâu đệ quy là `O(log b)`.

Mức dùng bộ nhớ phụ phụ thuộc cách triển khai:

- Nếu mỗi lời gọi tạo các mảng mới và giữ chúng đến khi các lời gọi con hoàn tất, tổng vùng nhớ sống có thể đạt `O(b log b)` theo cách cấp phát đơn giản.
- Nếu tái sử dụng bộ đệm, giải phóng trung gian sớm và tổ chức vùng nhớ theo đệ quy, có thể đạt `O(b)` bộ nhớ phụ.

Không nên suy ra bộ nhớ chỉ từ số lượng lời gọi đệ quy; cần xem những mảng trung gian nào còn sống đồng thời.

## 16. Số nguyên có dấu và độ chính xác

Karatsuba được trình bày với số không âm để làm rõ phép tách. Với số nguyên có dấu:

1. Ghi lại dấu của hai toán hạng.
2. Lấy trị tuyệt đối để thực hiện phép nhân.
3. Nhân bằng nhân học ở trường hoặc Karatsuba.
4. Gán dấu âm nếu hai dấu đầu vào khác nhau.

Phần xử lý dấu có chi phí `O(1)` ngoài việc đọc/chuẩn hóa biểu diễn; nó không làm thay đổi bậc thời gian theo `b`.

Các phép cộng và trừ trung gian phải dùng kiểu số đủ rộng để không tràn. Nếu cài đặt trên số nguyên máy cố định, cần cấp phát đủ số từ cho tích và các tổng tạm. Phân tích lý thuyết giả định số nguyên chính xác không giới hạn; cài đặt thực tế phải quản lý độ dài và cấp phát.

## 17. Khi nào Karatsuba phù hợp?

Karatsuba có lợi khi:

- Hai toán hạng có độ dài đủ lớn và tương đương.
- Chi phí cộng/trừ tuyến tính thấp hơn lợi ích từ việc giảm một phép nhân đệ quy.
- Bộ đệm và cấp phát được tổ chức hiệu quả.
- Ứng dụng thường xuyên nhân số nguyên lớn.

Nhân học ở trường có thể tốt hơn khi:

- Toán hạng ngắn.
- Một toán hạng ngắn hơn nhiều so với toán hạng kia.
- Chi phí gọi đệ quy và cấp phát chiếm tỷ lệ lớn.
- Cần một triển khai đơn giản, dễ kiểm chứng.

Các thư viện số học lớn thường kết hợp nhiều thuật toán: nhân học ở trường cho kích thước nhỏ, Karatsuba ở vùng trung bình và các thuật toán nhanh hơn cho số cực lớn. Việc chọn thuật toán dựa trên ngưỡng thực nghiệm và mô hình chi phí cụ thể.

## 18. Những lỗi thường gặp

- **Xem phép nhân số nguyên lớn là `O(1)`:** Điều đó chỉ đúng trong mô hình số học đơn vị hoặc khi độ dài toán hạng bị chặn.
- **Dùng giá trị số `N` thay cho độ dài bit `b`:** Độ dài biểu diễn là `Θ(log N)`.
- **Nghĩ Karatsuba dùng bốn phép nhân đệ quy:** Mấu chốt là tính tổng chéo bằng `(a+b)(c+d)-ac-bd`, chỉ cần ba phép nhân.
- **Bỏ qua chi phí cộng và trừ:** Chúng tạo thành `O(b)` ở mỗi lời gọi và phải có trong truy hồi.
- **Viết truy hồi `3T(b/2)+O(1)`:** Các phép cộng, trừ và ghép kết quả tốn thời gian tuyến tính theo số bit.
- **Nhầm số mũ `log₂3` với `1.5`:** Giá trị chính xác xấp xỉ `1.585`.
- **Áp dụng cận cân bằng cho hai toán hạng rất lệch kích thước:** Cần xét `b_1` và `b_2` riêng hoặc dùng chiến lược khối.
- **Cho rằng Karatsuba luôn nhanh hơn:** Hằng số, bộ nhớ và ngưỡng chuyển ảnh hưởng mạnh ở kích thước nhỏ.
- **Bỏ qua chi phí tạo đầu ra:** Tích có thể dài gần `2b` bit, nên cần ít nhất chi phí tuyến tính để ghi.
- **Không xét bộ nhớ trung gian:** Cách cấp phát có thể làm tăng bộ nhớ và thời gian thực tế.

## 19. Quy trình phân tích phép nhân số lớn

Khi phân tích hoặc lựa chọn thuật toán nhân, hãy làm theo:

1. Xác định độ dài bit `b_1`, `b_2` của hai toán hạng.
2. Chọn mô hình chi phí: bit, word-RAM hay số học đơn vị.
3. Xác định thuật toán: học ở trường, Karatsuba hoặc biến thể khác.
4. Đếm số phép nhân đệ quy và kích thước mỗi bài toán con.
5. Tính chi phí cộng, trừ, dịch, ghép và ghi kết quả.
6. Lập truy hồi từ số bài toán con và chi phí ngoài đệ quy.
7. Giải truy hồi bằng định lý Master hoặc cây đệ quy.
8. Kiểm tra trường hợp kích thước lẻ, toán hạng không cân bằng và dấu.
9. Đánh giá bộ nhớ trung gian và ngưỡng chuyển thuật toán.
10. Đo trên nhiều độ dài bit nếu cần chọn ngưỡng triển khai.

## 20. Kết luận

Nhân theo cách học ở trường tạo khoảng `b²` tích bit và có thời gian `Θ(b²)` với hai toán hạng `b` bit. Karatsuba tách mỗi số thành hai nửa, tính ba tích đệ quy và khôi phục tích bằng các phép cộng, trừ, dịch tuyến tính. Truy hồi `T(b)=3T(b/2)+O(b)` cho kết quả `Θ(b^{log₂3})`, xấp xỉ `Θ(b^{1.585})`.

Karatsuba cải thiện bậc tiệm cận so với nhân học ở trường, nhưng không nhất thiết nhanh hơn ở mọi kích thước. Phân tích đúng cần tính độ dài bit, chi phí thao tác trên số lớn, dữ liệu trung gian, độ dài hai toán hạng và ngưỡng chuyển. Khi số nguyên không còn có độ dài cố định, mô hình bit giúp đánh giá thời gian và bộ nhớ sát với công việc máy tính thực sự phải thực hiện.
