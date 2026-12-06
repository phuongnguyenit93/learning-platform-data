# Mô hình hóa lựa chọn lặp bằng tích các hàm sinh

Nhiều bài toán tổ hợp yêu cầu chọn các đối tượng từ nhiều loại khác nhau, trong đó mỗi loại có thể được chọn nhiều lần. Ta cần đếm số cách chọn sao cho tổng trọng lượng, chi phí hoặc một đại lượng khác đạt đúng mục tiêu. Nếu liệt kê trực tiếp mọi khả năng, số trường hợp có thể tăng rất nhanh.

Hàm sinh biến bài toán đếm thành bài toán tìm hệ số của một tích đa thức hoặc chuỗi lũy thừa. Mỗi thừa số mô tả các lựa chọn có thể thực hiện đối với một loại đối tượng; phép nhân các thừa số kết hợp những lựa chọn độc lập của các loại. Kỹ thuật này là một công cụ quan trọng của tổ hợp, đồng thời hỗ trợ mô hình hóa và phân tích thuật toán trong khoa học máy tính.

## 1. Ý tưởng cơ bản

Giả sử có \(m\) loại đối tượng. Mỗi đối tượng thuộc loại \(i\) đóng góp trọng số \(w_i\), và ta được chọn loại đó \(k_i\) lần. Tổng trọng số của lựa chọn là:

\[
N=w_1k_1+w_2k_2+\cdots+w_mk_m.
\]

Nếu mỗi loại có thể được chọn không giới hạn số lần, các biến \(k_i\) là số nguyên không âm. Bài toán đếm số cách chọn để tổng trọng số bằng \(N\) tương đương với đếm số nghiệm nguyên không âm của:

\[
w_1k_1+w_2k_2+\cdots+w_mk_m=N.
\]

Với một loại có trọng số \(w_i\), các lựa chọn đóng góp lần lượt:

\[
1,\ x^{w_i},\ x^{2w_i},\ x^{3w_i},\ldots
\]

Số mũ cho biết tổng trọng số đóng góp, còn hệ số cho biết số cách tạo ra trọng số đó. Tổng các khả năng của loại này là:

\[
1+x^{w_i}+x^{2w_i}+\cdots
=\frac{1}{1-x^{w_i}}.
\]

Do các loại được lựa chọn độc lập, ta nhân các hàm sinh của chúng:

\[
\boxed{
G(x)=\prod_{i=1}^{m}\frac{1}{1-x^{w_i}}
}.
\]

Hệ số của \(x^N\) trong \(G(x)\), ký hiệu \([x^N]G(x)\), là số cách chọn có tổng trọng số bằng \(N\):

\[
\boxed{\text{Số cách}=[x^N]G(x)}.
\]

Ở đây, mỗi cách được xác định bởi số lượng chọn từ từng loại. Thứ tự lấy các đối tượng không được tính là một lựa chọn mới.

## 2. Vì sao phép nhân các hàm sinh thực hiện được việc kết hợp lựa chọn?

Xét hai loại đối tượng có hàm sinh:

\[
A(x)=\sum_{a\geq0}a_ax^a,\qquad
B(x)=\sum_{b\geq0}b_bx^b.
\]

Khi chọn một phương án từ loại thứ nhất và một phương án từ loại thứ hai, tổng trọng số là \(a+b\). Hàm sinh cho các cặp lựa chọn là:

\[
\begin{aligned}
A(x)B(x)
&=\left(\sum_{a\geq0}a_ax^a\right)
  \left(\sum_{b\geq0}b_bx^b\right)\\
&=\sum_{n\geq0}
  \left(\sum_{a=0}^{n}a_a b_{n-a}\right)x^n.
\end{aligned}
\]

Vì thế hệ số của \(x^n\) là tổng số cách chia trọng số \(n\) thành phần đóng góp từ hai loại. Đây chính là phép chập (convolution) của hai dãy hệ số.

Với nhiều loại, phép nhân được áp dụng lặp lại. Mỗi tích chọn một số hạng từ từng thừa số, và số mũ của tích bằng tổng trọng số của các lựa chọn. Do đó, hệ số của \(x^N\) đếm tất cả tổ hợp lựa chọn có tổng đúng bằng \(N\).

## 3. Chọn không giới hạn, có giới hạn và chọn tối đa một lần

Thừa số của hàm sinh phụ thuộc vào quy tắc lựa chọn của từng loại.

### Được chọn không giới hạn số lần

Nếu một loại có trọng số \(w\) và có thể chọn \(0,1,2,\ldots\) lần, thừa số là:

\[
1+x^w+x^{2w}+\cdots=\frac{1}{1-x^w}.
\]

Đây là mô hình lựa chọn lặp không giới hạn.

### Được chọn tối đa \(c\) lần

Nếu số lượng được chọn thuộc loại đó không vượt quá \(c\), thừa số trở thành đa thức hữu hạn:

\[
1+x^w+x^{2w}+\cdots+x^{cw}
=\frac{1-x^{(c+1)w}}{1-x^w}.
\]

### Chỉ được chọn hoặc không chọn

Đây là trường hợp \(c=1\), với thừa số:

\[
1+x^w.
\]

Nếu có \(q\) đối tượng riêng biệt, cùng trọng số \(w\), và mỗi đối tượng chỉ được chọn tối đa một lần, thừa số là:

\[
(1+x^w)^q.
\]

Hệ số \(\binom{q}{j}\) của \(x^{jw}\) ghi nhận có \(\binom{q}{j}\) cách chọn \(j\) đối tượng riêng biệt trong \(q\) đối tượng đó.

### Công thức tổng quát với giới hạn riêng

Nếu loại \(i\) có thể được chọn từ 0 đến \(c_i\) lần, hàm sinh là:

\[
\boxed{
G(x)=\prod_{i=1}^{m}
  \left(1+x^{w_i}+x^{2w_i}+\cdots+x^{c_iw_i}\right)
}.
\]

Nếu loại \(i\) không có giới hạn, thay thừa số tương ứng bằng \(1/(1-x^{w_i})\). Ta có thể kết hợp các loại có giới hạn và không giới hạn trong cùng một tích.

## 4. Ví dụ 1: Đổi tiền với số lượng xu không giới hạn

Giả sử có các mệnh giá 1, 2 và 5 đơn vị. Các đồng xu cùng mệnh giá được xem là giống nhau, và ta cần đếm số cách chọn xu để tổng giá trị bằng 10.

Ba hàm sinh thành phần là:

\[
\frac{1}{1-x},\qquad
\frac{1}{1-x^2},\qquad
\frac{1}{1-x^5}.
\]

Hàm sinh tổng thể:

\[
G(x)=\frac{1}{(1-x)(1-x^2)(1-x^5)}.
\]

Số cách cần tìm là:

\[
[x^{10}]G(x)
=\#\{(a,b,c)\in\mathbb{Z}_{\geq0}:a+2b+5c=10\}.
\]

Ta có thể xét số xu mệnh giá 5:

- \(c=0\): \(a+2b=10\), có 6 nghiệm với \(b=0,1,\ldots,5\).
- \(c=1\): \(a+2b=5\), có 3 nghiệm với \(b=0,1,2\).
- \(c=2\): \(a+2b=0\), có 1 nghiệm.

Tổng cộng:

\[
[x^{10}]G(x)=6+3+1=\boxed{10}.
\]

Mười cách tương ứng với các bộ số lượng xu:

| Số xu mệnh giá 1 | Số xu mệnh giá 2 | Số xu mệnh giá 5 |
|---:|---:|---:|
| 10 | 0 | 0 |
| 8 | 1 | 0 |
| 6 | 2 | 0 |
| 4 | 3 | 0 |
| 2 | 4 | 0 |
| 0 | 5 | 0 |
| 5 | 0 | 1 |
| 3 | 1 | 1 |
| 1 | 2 | 1 |
| 0 | 0 | 2 |

Ta không nhân thêm với số cách sắp thứ tự các đồng xu, vì hai cách lấy cùng số lượng mỗi mệnh giá được xem là một cách đổi tiền.

## 5. Ví dụ 2: Lựa chọn có giới hạn số lượng

Một kho có ba loại vật phẩm. Mỗi vật phẩm loại đỏ có trọng số 2 và có tối đa 2 vật phẩm; loại xanh có trọng số 3 và có tối đa 1 vật phẩm; loại xanh lá có trọng số 1 và có tối đa 3 vật phẩm. Cần chọn vật phẩm có tổng trọng số bằng 5.

Hàm sinh của từng loại là:

\[
\begin{aligned}
R(x)&=1+x^2+x^4,\\
B(x)&=1+x^3,\\
L(x)&=1+x+x^2+x^3.
\end{aligned}
\]

Hàm sinh tổng thể:

\[
G(x)=(1+x^2+x^4)(1+x^3)(1+x+x^2+x^3).
\]

Ta cần tính \([x^5]G(x)\). Có bốn cách:

| Số vật phẩm đỏ | Số vật phẩm xanh | Số vật phẩm xanh lá | Tổng trọng số |
|---:|---:|---:|---:|
| 0 | 1 | 2 | 5 |
| 1 | 0 | 3 | 5 |
| 1 | 1 | 0 | 5 |
| 2 | 0 | 1 | 5 |

Vì vậy:

\[
[x^5]G(x)=\boxed{4}.
\]

Ví dụ này cho thấy giới hạn số lượng được mã hóa trực tiếp bằng số hạng cuối cùng của từng thừa số.

## 6. Theo dõi số lượng vật phẩm được chọn bằng biến phụ

Đôi khi tổng trọng số chưa đủ để mô tả điều kiện. Ta còn cần biết tổng số vật phẩm đã chọn. Dùng biến \(y\) để đánh dấu mỗi vật phẩm được chọn thêm một lần.

Nếu loại \(i\) có thể chọn không giới hạn, mỗi lần chọn đóng góp \(x^{w_i}y\). Hàm sinh của loại đó là:

\[
1+yx^{w_i}+y^2x^{2w_i}+\cdots
=\frac{1}{1-yx^{w_i}}.
\]

Với \(m\) loại, ta có:

\[
G(x,y)=\prod_{i=1}^{m}\frac{1}{1-yx^{w_i}}.
\]

Hệ số:

\[
[x^N y^K]G(x,y)
\]

đếm số cách có tổng trọng số \(N\) và sử dụng đúng \(K\) vật phẩm.

Ví dụ, dùng các trọng số 1, 2 và 3, cần chọn đúng 3 vật phẩm có tổng trọng số 6. Hàm sinh là:

\[
G(x,y)=\frac{1}{(1-yx)(1-yx^2)(1-yx^3)}.
\]

Ta tìm \([x^6y^3]G(x,y)\), tương đương giải:

\[
\begin{cases}
a+2b+3c=6,\\
a+b+c=3,\\
a,b,c\geq0.
\end{cases}
\]

Hai nghiệm là \((a,b,c)=(0,3,0)\) và \((1,1,1)\). Do đó có 2 cách.

Nếu số lượng loại \(i\) bị giới hạn bởi \(c_i\), thừa số hai biến tương ứng là:

\[
1+yx^{w_i}+y^2x^{2w_i}+\cdots+y^{c_i}x^{c_iw_i}.
\]

Có thể thêm nhiều biến phụ để theo dõi nhiều đại lượng, chẳng hạn số vật phẩm của từng nhóm, tổng chi phí hoặc số lần sử dụng một tài nguyên cụ thể.

## 7. Mô hình hóa nhiều ràng buộc bằng nhiều biến

Giả sử mỗi lựa chọn loại \(i\) tiêu tốn \(w_i\) đơn vị tài nguyên thứ nhất và \(v_i\) đơn vị tài nguyên thứ hai. Một lần chọn đóng góp \(x^{w_i}z^{v_i}\). Nếu được chọn không giới hạn, thừa số là:

\[
\frac{1}{1-x^{w_i}z^{v_i}}.
\]

Với nhiều loại độc lập:

\[
G(x,z)=\prod_{i=1}^{m}
\frac{1}{1-x^{w_i}z^{v_i}}.
\]

Hệ số \([x^N z^M]G(x,z)\) đếm số cách sử dụng đúng \(N\) đơn vị tài nguyên thứ nhất và \(M\) đơn vị tài nguyên thứ hai.

Ví dụ, một hệ thống có thể chọn các tác vụ với chi phí CPU và bộ nhớ khác nhau. Ta dùng một biến đánh dấu CPU, một biến đánh dấu bộ nhớ; hệ số của đơn thức ứng với ngân sách cần đạt cho biết số cấu hình lựa chọn phù hợp. Nếu một tác vụ có giới hạn số lần chạy, thay chuỗi hình học bằng tổng hữu hạn.

## 8. Tính hệ số bằng quy hoạch động

Khi \(N\) vừa phải, ta thường không khai triển toàn bộ tích đa thức. Thay vào đó, quy hoạch động tính trực tiếp các hệ số.

Đặt *dp[s]* là số cách đạt tổng \(s\) sau khi đã xét một số loại đối tượng. Khởi tạo *dp[0] = 1*, vì có đúng một cách đạt tổng 0: không chọn gì.

Với một loại có trọng số \(w\), được chọn không giới hạn số lần, cập nhật tổng theo chiều tăng dần:

~~~python
def count_unbounded_choices(weights, target):
    if target < 0 or any(weight <= 0 for weight in weights):
        raise ValueError("Weights must be positive and target non-negative")

    dp = [0] * (target + 1)
    dp[0] = 1

    for weight in weights:
        for total in range(weight, target + 1):
            dp[total] += dp[total - weight]

    return dp[target]


print(count_unbounded_choices([1, 2, 5], 10))  # 10
~~~

Vòng lặp theo *weight* ở bên ngoài cố định thứ tự xét các loại. Vòng lặp *total* tăng dần cho phép sử dụng loại hiện tại nhiều lần. Cách cập nhật này đếm các bộ số lượng theo loại, nên không đếm những thứ tự lấy xu khác nhau như các kết quả mới.

Nếu mỗi loại chỉ được chọn tối đa một lần, cần duyệt tổng theo chiều giảm dần:

~~~python
def count_single_use_choices(weights, target):
    dp = [0] * (target + 1)
    dp[0] = 1

    for weight in weights:
        for total in range(target, weight - 1, -1):
            dp[total] += dp[total - weight]

    return dp[target]


print(count_single_use_choices([2, 3, 4], 5))  # 1
~~~

Khi duyệt giảm dần, *dp[total - weight]* vẫn là kết quả trước khi xét đối tượng hiện tại, nên đối tượng đó không bị sử dụng lại trong cùng lượt.

Với \(m\) loại và mục tiêu \(N\), cách cập nhật không giới hạn cần \(O(mN)\) thời gian và \(O(N)\) bộ nhớ. Nếu có giới hạn số lượng riêng, có thể duyệt số lượng được chọn trong phạm vi cho phép, hoặc dùng kỹ thuật tối ưu hóa quy hoạch động phù hợp với giới hạn lớn.

## 9. Điều kiện để mô hình đúng

Khi xây dựng tích hàm sinh, cần xác định rõ các giả thiết:

1. **Trọng số phải phù hợp với biến:** số mũ của \(x\) ghi nhận đúng đại lượng cần cộng, chẳng hạn giá trị tiền hoặc khối lượng.
2. **Các lựa chọn được kết hợp độc lập:** mỗi thừa số mô tả số lượng được chọn của một loại và tích kết hợp một lựa chọn từ mỗi loại.
3. **Thứ tự có được phân biệt hay không:** tích các thừa số theo loại thường đếm bộ số lượng, không đếm thứ tự thực hiện lựa chọn.
4. **Giới hạn số lượng phải được phản ánh:** dùng chuỗi hình học cho số lần không giới hạn và đa thức hữu hạn cho số lần có giới hạn.
5. **Trọng số dương để hệ số hữu hạn:** trong mô hình cơ bản, \(w_i\) là số nguyên dương. Khi đó, với một tổng mục tiêu \(N\), chỉ có hữu hạn bộ số lượng có thể đạt tổng đó. Nếu cho phép một lựa chọn có trọng số 0 và có thể lặp vô hạn, hệ số có thể trở thành vô hạn; cần giới hạn số lần hoặc mô hình hóa riêng.

Nếu hai loại khác nhau có cùng trọng số, chúng vẫn cần hai thừa số riêng khi bản chất loại được phân biệt. Ví dụ hai loại vật phẩm khác nhau đều có trọng số 2 sẽ tạo ra:

\[
\frac{1}{1-x^2}\cdot\frac{1}{1-x^2}
=\frac{1}{(1-x^2)^2},
\]

chứ không phải chỉ một thừa số \(1/(1-x^2)\). Ngược lại, nếu chúng thực sự là cùng một loại không phân biệt, chỉ dùng một thừa số.

## 10. Các lỗi thường gặp

- **Dùng \(1/(1-x^w)\) cho vật phẩm chỉ được chọn một lần:** trường hợp này phải dùng \(1+x^w\).
- **Bỏ qua giới hạn số lượng:** giới hạn tối đa \(c\) lần yêu cầu thừa số có \(c+1\) số hạng.
- **Nhầm thứ tự lựa chọn với số lượng:** tích các hàm sinh theo loại đếm số lượng mỗi loại. Nếu thứ tự của dãy được tính là một phần của kết quả, cần mô hình hóa bằng cấu trúc khác.
- **Gộp các loại chỉ vì cùng trọng số:** hai loại khác nhau vẫn có thể là hai lựa chọn độc lập.
- **Đọc sai hệ số:** \([x^N]G(x)\) là hệ số của \(x^N\), không phải giá trị \(G(N)\).
- **Khởi tạo sai quy hoạch động:** phải có *dp[0] = 1*; các tổng dương ban đầu có 0 cách.
- **Chọn sai chiều cập nhật:** duyệt tăng dần cho lựa chọn không giới hạn; duyệt giảm dần cho từng vật phẩm chỉ được dùng một lần.

## 11. Bài tập tự kiểm tra

**Bài 1.** Có các mệnh giá 1 và 3, số lượng xu không giới hạn. Có bao nhiêu cách tạo tổng 7?

**Đáp án:** Hàm sinh là:

\[
G(x)=\frac{1}{(1-x)(1-x^3)}.
\]

Ta cần giải \(a+3b=7\), với \(a,b\geq0\). Các giá trị \(b=0,1,2\) cho 3 nghiệm, nên \([x^7]G(x)=3\).

**Bài 2.** Có 2 vật phẩm loại A, mỗi vật phẩm có trọng số 2, và 1 vật phẩm loại B có trọng số 3. Mỗi vật phẩm chỉ được chọn một lần. Có bao nhiêu cách chọn tổng trọng số bằng 4?

**Đáp án:** Hàm sinh là:

\[
G(x)=(1+x^2)^2(1+x^3).
\]

Hệ số của \(x^4\) là 1, ứng với việc chọn cả hai vật phẩm A.

**Bài 3.** Có hai loại lựa chọn không giới hạn, trọng số lần lượt là 2 và 4. Có bao nhiêu cách đạt tổng 8?

**Đáp án:**

\[
G(x)=\frac{1}{(1-x^2)(1-x^4)}.
\]

Ta cần giải \(2a+4b=8\), tương đương \(a+2b=4\). Có 3 nghiệm không âm, nên số cách là 3.

**Bài 4.** Dùng các trọng số 1, 2 và 3, có bao nhiêu cách chọn đúng 2 vật phẩm để tổng trọng số bằng 4?

**Đáp án:** Dùng biến \(y\):

\[
G(x,y)=\frac{1}{(1-yx)(1-yx^2)(1-yx^3)}.
\]

Ta cần \([x^4y^2]G(x,y)\). Các cặp trọng số là \(1+3\) và \(2+2\), nên có 2 cách.

**Bài 5.** Một loại vật phẩm có trọng số 3 và được chọn tối đa 2 lần. Hãy viết hàm sinh mô tả lựa chọn của loại đó.

**Đáp án:**

\[
1+x^3+x^6.
\]

Khi giải bài toán lựa chọn lặp, hãy chuyển mỗi loại thành một thừa số mô tả đầy đủ số lượng có thể chọn, nhân các thừa số độc lập và lấy hệ số ứng với mục tiêu. Cách làm này biến yêu cầu đếm tổ hợp thành phép tính trên các hàm sinh.
