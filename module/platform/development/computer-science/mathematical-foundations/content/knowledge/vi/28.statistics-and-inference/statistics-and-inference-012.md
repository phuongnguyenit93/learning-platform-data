# Bootstrap, lấy mẫu lại và đánh giá độ bất định

Một mẫu dữ liệu cho một giá trị ước lượng, chẳng hạn trung bình thời gian xử lý, trung vị độ trễ hoặc chênh lệch tỷ lệ thành công giữa hai phương án. Nhưng nếu lấy một mẫu khác theo cùng cơ chế, giá trị đó sẽ thay đổi như thế nào?

**Bootstrap** dùng một mô hình được xây từ dữ liệu quan sát để tạo nhiều mẫu giả, tính lại thống kê trên mỗi mẫu và mô tả mức dao động của thống kê. Phương pháp này hữu ích khi công thức sai số chuẩn khó suy ra hoặc khi muốn kiểm tra trực tiếp ảnh hưởng của việc lấy mẫu.

Bootstrap không tạo thêm quan sát độc lập từ thế giới thực. Chất lượng suy luận phụ thuộc vào mẫu gốc, cơ chế lấy mẫu lại và tính phù hợp của phép xấp xỉ đối với thống kê cần nghiên cứu.

## 1. Phân phối lấy mẫu là đối tượng muốn tìm hiểu

Giả sử dữ liệu:

\[
X_1,\ldots,X_n
\]

được lấy độc lập cùng phân phối \(F\). Tham số mục tiêu là một đặc trưng \(\theta=t(F)\), và ước lượng là:

\[
\widehat\theta=T_n(X_1,\ldots,X_n).
\]

Ví dụ, nếu \(\theta\) là kỳ vọng của \(F\), ta có thể dùng trung bình mẫu.

Trước khi quan sát, \(\widehat\theta\) là biến ngẫu nhiên. **Phân phối lấy mẫu** của nó mô tả các giá trị có thể thu được nếu lặp lại quá trình lấy mẫu thật với cùng cỡ mẫu và mô hình.

Ta thường muốn biết:

- Sai số chuẩn của ước lượng.
- Độ chệch hoặc đặc điểm hình dạng của phân phối lấy mẫu.
- Một khoảng tin cậy cho tham số.

Khó khăn là \(F\) chưa biết, nên không thể trực tiếp tạo vô hạn mẫu mới từ đúng phân phối thật. Bootstrap thay \(F\) bằng một mô hình ước lượng từ dữ liệu để xấp xỉ bài toán đó.

## 2. Phân phối thực nghiệm: mô hình đặt khối xác suất lên dữ liệu

Sau khi quan sát \(x_1,\ldots,x_n\), định nghĩa CDF thực nghiệm:

\[
\widehat F_n(x)
=\frac1n\sum_{i=1}^{n}\mathbf1_{\{x_i\le x\}}.
\]

Phân phối thực nghiệm gán xác suất \(1/n\) cho mỗi **vị trí quan sát**. Nếu có giá trị trùng nhau, xác suất của giá trị đó là tổng khối xác suất của những vị trí mang cùng giá trị.

Ví dụ, dữ liệu:

\[
[2,4,4,10]
\]

cho phân phối thực nghiệm:

\[
P_{\widehat F_n}(X=2)=\frac14,
\quad
P_{\widehat F_n}(X=4)=\frac24,
\quad
P_{\widehat F_n}(X=10)=\frac14.
\]

Không được bỏ trùng rồi chọn đều từ \(\{2,4,10\}\). Cách đó đổi xác suất của giá trị 4 từ \(1/2\) thành \(1/3\), nên tạo một mô hình khác.

### 2.1. Vì sao gọi là bootstrap phi tham số?

Trong bootstrap phi tham số thông thường, ta không bắt đầu bằng một họ phân phối cụ thể như chuẩn hoặc mũ. Ta lấy mẫu từ phân phối thực nghiệm.

“Phi tham số” không có nghĩa không cần giả thiết. Phiên bản cơ bản vẫn dựa trên cơ chế các quan sát độc lập cùng phân phối và một phép xấp xỉ phù hợp cho thống kê đang xét.

## 3. Một mẫu bootstrap được tạo như thế nào?

Giữ dữ liệu gốc cố định. Chọn các chỉ số:

\[
J_1,\ldots,J_n
\]

độc lập, đều trên \(\{1,\ldots,n\}\). Đặt:

\[
X_i^*=x_{J_i}.
\]

Dãy:

\[
X_1^*,\ldots,X_n^*
\]

là một **mẫu bootstrap** kích thước \(n\), lấy **có hoàn lại** từ mẫu gốc. Thống kê bootstrap tương ứng là:

\[
\widehat\theta^*=T_n(X_1^*,\ldots,X_n^*).
\]

Dấu sao phân biệt dữ liệu và thống kê được sinh lại với dữ liệu quan sát ban đầu.

### 3.1. Vì sao phải có hoàn lại?

Một mẫu bootstrap có thể lặp một vị trí nhiều lần và bỏ qua một số vị trí khác. Điều này tạo ra dao động trong thành phần mẫu.

Nếu chọn không hoàn lại đúng \(n\) phần tử từ \(n\) phần tử gốc, chỉ có thể lấy lại toàn bộ mẫu dưới một thứ tự khác. Với thống kê không phụ thuộc thứ tự như trung bình, trung vị hoặc phương sai, mọi kết quả sẽ giống nhau.

Đảo thứ tự toàn bộ dữ liệu không phải cách tạo phân phối bootstrap của các thống kê đó.

### 3.2. Ví dụ lấy mẫu lại

Từ \([2,4,4,10]\), một số mẫu bootstrap hợp lệ là:

\[
[2,2,4,10],\qquad[4,4,4,4],\qquad[10,2,10,4].
\]

Trung bình tương ứng là \(4{,}5\), \(4\), \(6{,}5\), trong khi trung bình gốc bằng \(5\).

Các mẫu chỉ là những kết quả có thể xuất hiện, không phải danh sách đồng khả năng khi chỉ ghi giá trị đã gộp. Với \(n=4\), có \(4^4=256\) dãy chỉ số đồng khả năng. Các giá trị trùng nhau trong dữ liệu khiến nhiều dãy chỉ số tạo ra cùng dãy giá trị.

## 4. Hai lớp ngẫu nhiên phải được phân biệt

Có hai quá trình:

1. Mẫu gốc ngẫu nhiên được tạo từ \(F\), cho \(\widehat\theta\).
2. Sau khi giữ mẫu gốc cố định, các mẫu bootstrap được tạo từ \(\widehat F_n\), cho \(\widehat\theta^*\).

Ký hiệu \(P_*\), \(\mathbb E_*\), \(\operatorname{Var}_*\) thường chỉ xác suất và mômen **có điều kiện theo mẫu gốc**, tức chỉ xét sự ngẫu nhiên của bước lấy mẫu lại.

Ý tưởng xấp xỉ thường được viết:

\[
\mathcal L_*(\widehat\theta^*-\widehat\theta)
\approx
\mathcal L_F(\widehat\theta-\theta),
\]

với phép chuẩn hóa thích hợp nếu phương pháp yêu cầu. Ký hiệu \(\mathcal L\) chỉ phân phối.

Vế trái tính được từ mô hình thực nghiệm; vế phải là phân phối sai số mà ta muốn hiểu. Quan hệ xấp xỉ cần được biện minh cho mô hình, thống kê và chế độ cỡ mẫu đang xét. Nó không đúng tự động với mọi hàm của dữ liệu.

Trong các bài toán đều đặn, chẳng hạn trung bình của mẫu độc lập cùng phân phối có phương sai hữu hạn và dương, bootstrap thông thường có cơ sở tiệm cận cho phân phối sai số trung bình được chuẩn hóa phù hợp.

## 5. Từ một mẫu đến nhiều lần lặp

Tạo \(B\) mẫu bootstrap và tính:

\[
\widehat\theta_1^*,\ldots,\widehat\theta_B^*.
\]

Đây là một mẫu mô phỏng từ phân phối bootstrap của thống kê, có điều kiện theo dữ liệu gốc.

Quy trình cơ bản:

```text
Tính thống kê trên dữ liệu gốc.
Lặp B lần:
    Chọn n vị trí độc lập, có hoàn lại từ n vị trí gốc.
    Tạo mẫu bootstrap từ các vị trí đó.
    Chạy lại quy tắc tính thống kê trên mẫu bootstrap.
Tổng hợp các thống kê bootstrap để ước lượng độ bất định.
```

Mỗi mẫu giả phải chạy lại đúng phần tính toán mà mục tiêu suy luận yêu cầu. Nếu quy tắc ước lượng gồm một bước khớp mô hình hoặc chọn tham số từ dữ liệu, chỉ lấy mẫu lại ở bước cuối có thể bỏ qua một phần biến động của quy trình.

Tuy nhiên, việc lặp lại đầy đủ quy trình không tự bảo đảm bootstrap hợp lệ cho một thủ tục lựa chọn phức tạp. Còn phải xem tính ổn định và điều kiện của chính thủ tục đó.

## 6. Ước lượng sai số chuẩn và độ chệch

Đặt trung bình các thống kê bootstrap:

\[
\overline\theta^*
=\frac1B\sum_{b=1}^{B}\widehat\theta_b^*.
\]

Với \(B\ge2\), sai số chuẩn bootstrap được ước lượng bằng độ lệch chuẩn của các thống kê:

\[
\boxed{
\widehat{\operatorname{SE}}_{\mathrm{boot}}
=
\sqrt{\frac1{B-1}
\sum_{b=1}^{B}(\widehat\theta_b^*-\overline\theta^*)^2}.
}
\]

Công thức này đo độ phân tán của **ước lượng qua các mẫu giả**, không phải độ phân tán của từng quan sát trong dữ liệu gốc.

Ước lượng độ chệch bootstrap là:

\[
\boxed{
\widehat{\operatorname{Bias}}_{\mathrm{boot}}
=\overline\theta^*-\widehat\theta.
}
\]

Nó mô tả độ chệch trong mô hình thực nghiệm và được dùng để xấp xỉ độ chệch lấy mẫu thật khi phương pháp phù hợp. Không tự coi nó là độ chệch lý thuyết đã biết chính xác.

Một hiệu chỉnh hình thức là:

\[
\widehat\theta_{\mathrm{bc}}
=\widehat\theta-
\widehat{\operatorname{Bias}}_{\mathrm{boot}}.
\]

Hiệu chỉnh có thể làm thay đổi phương sai, MSE và miền giá trị đầu ra. Không có bảo đảm rằng trừ độ chệch bootstrap luôn cải thiện mọi ước lượng trong mẫu hữu hạn.

## 7. Ví dụ trung bình: có thể kiểm tra bootstrap bằng công thức

Với mẫu gốc cố định, đặt:

\[
\overline x=\frac1n\sum_i x_i,
\qquad
v_n=\frac1n\sum_i(x_i-\overline x)^2.
\]

Một quan sát bootstrap có kỳ vọng và phương sai trong phân phối thực nghiệm:

\[
\mathbb E_*[X_i^*]=\overline x,
\qquad
\operatorname{Var}_*(X_i^*)=v_n.
\]

Các lượt chọn trong một mẫu bootstrap độc lập theo cơ chế sinh, nên:

\[
\boxed{
\mathbb E_*[\overline X^*]=\overline x,
\qquad
\operatorname{Var}_*(\overline X^*)=\frac{v_n}{n}.
}
\]

Độ chệch bootstrap chính xác của trung bình bằng 0 trong mô hình thực nghiệm. Với \(B\) hữu hạn, trung bình mô phỏng \(\overline\theta^*\) có thể không đúng bằng \(\overline x\) vì sai số Monte Carlo.

### 7.1. Kiểm tra trên dữ liệu nhỏ

Với \([2,4,4,10]\):

\[
\overline x=5,
\]

\[
v_n=\frac{(2-5)^2+(4-5)^2+(4-5)^2+(10-5)^2}{4}=9.
\]

Do đó sai số chuẩn của trung bình trong phân phối bootstrap đầy đủ là:

\[
\sqrt{9/4}=1{,}5.
\]

Phương sai mẫu thường dùng để ước lượng phương sai quần thể là:

\[
s^2=\frac1{n-1}\sum_i(x_i-\overline x)^2=12.
\]

Công thức sai số chuẩn \(s/\sqrt n\) cho \(\sqrt3\approx1{,}732\), khác \(1{,}5\). Không có mâu thuẫn: bootstrap lấy mẫu từ phân phối thực nghiệm có phương sai \(v_n\), còn \(s^2\) dùng mẫu số \(n-1\).

Tổng quát:

\[
\operatorname{Var}_*(\overline X^*)
=\frac{n-1}{n}\frac{s^2}{n}.
\]

Khác biệt hữu hạn này đặc biệt rõ khi mẫu nhỏ. Tăng \(B\) không làm nó biến mất; tăng \(B\) chỉ giúp mô phỏng tiến gần đúng phân phối bootstrap đang dùng.

## 8. Khoảng tin cậy từ phân phối bootstrap

Gọi \(q_u^*\) là phân vị mức \(u\) của các giá trị \(\widehat\theta^*\), và \(\alpha\in(0,1)\).

### 8.1. Khoảng phân vị

Khoảng bootstrap phân vị có dạng:

\[
\boxed{[q_{\alpha/2}^*,q_{1-\alpha/2}^*].}
\]

Với mức danh nghĩa 95%, dùng hai phân vị 2,5% và 97,5% của các thống kê bootstrap.

Cách này dễ tính và giữ đầu mút trong miền các thống kê đã mô phỏng, nhưng có thể có độ bao phủ kém khi mẫu nhỏ, ước lượng chệch hoặc bài toán không đều đặn.

### 8.2. Khoảng cơ bản

Nếu dùng phân phối của sai số bootstrap \(\widehat\theta^*-\widehat\theta\) để xấp xỉ sai số thật, khoảng cơ bản có dạng:

\[
\boxed{
[2\widehat\theta-q_{1-\alpha/2}^*,
 2\widehat\theta-q_{\alpha/2}^*].
}
\]

Các phân vị được phản chiếu quanh ước lượng gốc. Khoảng này có thể vượt miền tham số, chẳng hạn cho đầu mút âm khi tham số không âm. Không tự cắt đầu mút rồi coi độ bao phủ đã giữ nguyên nếu chưa có phân tích cho phép biến đổi đó.

### 8.3. Những phương pháp khác

Có các phương pháp như bootstrap chuẩn hóa bằng sai số chuẩn, thường gọi là bootstrap-t, hoặc khoảng hiệu chỉnh độ chệch và độ gia tốc, gọi là BCa. Chúng cố gắng xử lý những đặc điểm của phân phối sai số mà khoảng đơn giản có thể bỏ qua.

Các phương pháp đó có công thức và điều kiện riêng, không phải một bước đổi tên của khoảng phân vị. Không có một biến thể luôn tốt nhất cho mọi thống kê và mọi cỡ mẫu.

### 8.4. Mức danh nghĩa không phải bảo đảm chính xác hữu hạn

Một khoảng bootstrap được gọi là mức 95% thường hướng tới độ bao phủ xấp xỉ 95% qua các mẫu gốc theo mô hình. Không suy ra mỗi mẫu hữu hạn đều có độ bao phủ chính xác đó.

Sau khi quan sát một khoảng cụ thể, tham số vẫn được xem là cố định trong diễn giải tần suất. Việc 95% các thống kê bootstrap nằm giữa hai phân vị là thuộc tính của phân phối lấy mẫu lại, chưa phải một chứng minh rằng tham số có xác suất 95% nằm trong khoảng đã quan sát.

Bootstrap phải xấp xỉ đúng bài toán lấy mẫu thì các phân vị của nó mới có cơ sở phục vụ suy luận.

## 9. Mã minh họa cho bootstrap trung bình

Đoạn mã dưới đây dành cho dữ liệu số hữu hạn, được mô hình hóa là mẫu độc lập cùng phân phối. Nó minh họa khoảng phân vị và khoảng cơ bản; các khoảng không được trình bày như bảo đảm chính xác cho mọi dữ liệu.

```python
import math
from random import Random
from statistics import mean, stdev


def interpolated_quantile(sorted_values, probability):
    # Quy ước phân vị: nội suy tuyến tính giữa các thứ hạng.
    position = (len(sorted_values) - 1) * probability
    left = math.floor(position)
    right = math.ceil(position)
    weight = position - left
    return (
        (1 - weight) * sorted_values[left]
        + weight * sorted_values[right]
    )


def bootstrap_mean(values, repetitions=2000, alpha=0.05, seed=2026):
    data = list(values)
    if len(data) < 2 or not all(math.isfinite(x) for x in data):
        raise ValueError("Cần ít nhất hai giá trị số hữu hạn")
    if not isinstance(repetitions, int) or repetitions < 2:
        raise ValueError("Số lần lặp phải là số nguyên ít nhất bằng 2")
    if not 0 < alpha < 1:
        raise ValueError("alpha phải nằm trong (0, 1)")

    rng = Random(seed)
    n = len(data)
    estimate = mean(data)
    replicates = []

    for _ in range(repetitions):
        resample = [data[rng.randrange(n)] for _ in range(n)]
        replicates.append(mean(resample))

    bootstrap_se = stdev(replicates)
    bootstrap_bias = mean(replicates) - estimate
    ordered = sorted(replicates)
    lower = interpolated_quantile(ordered, alpha / 2)
    upper = interpolated_quantile(ordered, 1 - alpha / 2)

    return {
        "estimate": estimate,
        "bootstrap_se": bootstrap_se,
        "bootstrap_bias": bootstrap_bias,
        "percentile_interval": (lower, upper),
        "basic_interval": (2 * estimate - upper, 2 * estimate - lower),
    }


result = bootstrap_mean([2, 4, 4, 10])
print(result)
```

Số lần lặp 2.000 và seed chỉ là lựa chọn minh họa. Với ví dụ này, kết quả mô phỏng của sai số chuẩn nên được đọc trong quan hệ với giá trị bootstrap chính xác 1,5 đã suy ra, thay vì kỳ vọng nó khớp tuyệt đối trong một lần chạy.

Các phần mềm có thể dùng quy ước phân vị hữu hạn khác nhau. Khi tái lập kết quả, cần ghi rõ cả phương pháp khoảng và quy tắc phân vị, không chỉ tên bootstrap.

Với thống kê trung bình tính trong \(O(n)\) thời gian, \(B\) lần lặp tốn \(O(Bn)\), cộng \(O(B\log B)\) cho bước sắp phân vị trong triển khai này. Bộ nhớ phụ là \(O(n+B)\), vì chỉ giữ một mẫu giả tại một thời điểm và dãy thống kê. Không cần lưu mọi bảng dữ liệu giả kích thước \(nB\).

## 10. Số lần lặp B khác cỡ mẫu thật n

Hai nguồn bất định cần tách biệt:

| Nguồn | Đại lượng liên quan | Tăng số nào giúp trực tiếp? |
|---|---|---|
| Bất định của ước lượng do dữ liệu gốc hữu hạn | Phân phối lấy mẫu thật của \(\widehat\theta\) | Tăng thông tin dữ liệu thật theo thiết kế phù hợp |
| Sai số mô phỏng phân phối bootstrap | Sai số Monte Carlo của các thống kê, phân vị bootstrap | Tăng số lần lặp \(B\) |

Với mẫu gốc giữ cố định, tăng \(B\) làm các kết quả mô phỏng ổn định hơn quanh đặc trưng của phân phối bootstrap. Nó không làm mẫu gốc đại diện hơn và không xóa sai khác giữa phân phối thực nghiệm với phân phối thật.

Độ chính xác của phân vị đuôi còn phụ thuộc hình dạng phân phối bootstrap và số lần lặp rơi gần đuôi. Không có một số \(B\) cố định bảo đảm mọi bài toán có cùng sai số.

Nếu hai lần chạy với seed khác cho đầu mút khác đáng kể so với độ chính xác báo cáo, đó là dấu hiệu cần xem lại sai số Monte Carlo. Nhưng ổn định theo seed chỉ xác nhận mô phỏng ổn định hơn, không chứng minh độ bao phủ suy luận đúng.

## 11. Mỗi mẫu bootstrap thường không chứa mọi quan sát gốc

Một vị trí gốc có xác suất không được chọn trong một lượt là \(1-1/n\). Qua \(n\) lượt độc lập:

\[
P_*(\text{vị trí đó bị bỏ qua})
=\left(1-\frac1n\right)^n.
\]

Số vị trí gốc khác nhau xuất hiện trong mẫu bootstrap có kỳ vọng:

\[
\boxed{
n\left[1-\left(1-\frac1n\right)^n\right].
}
\]

Khi \(n\) lớn, tỷ lệ kỳ vọng tiến tới:

\[
1-e^{-1}\approx0{,}632.
\]

Điều này không nói mẫu bootstrap chỉ có 63,2% số dòng. Nó vẫn có đúng \(n\) dòng, nhưng một số dòng dùng lại cùng vị trí gốc.

Con số cũng không nói lượng thông tin độc lập bằng chính xác 63,2% hoặc rằng mọi mẫu phải chứa đúng tỷ lệ đó. Đây là một kết quả kỳ vọng về số vị trí khác nhau dưới cơ chế lấy mẫu lại cơ bản.

## 12. Phải lấy mẫu lại đúng đơn vị và cấu trúc dữ liệu

Bootstrap từng dòng độc lập chỉ phù hợp khi từng dòng có thể được xem như đơn vị độc lập theo mô hình. Nhiều thiết kế cần quy tắc khác.

| Cấu trúc dữ liệu | Cách lấy mẫu lại cần xét |
|---|---|
| Các quan sát độc lập cùng phân phối | Lấy lại các đơn vị có hoàn lại |
| Số đo trước–sau trên cùng đối tượng | Lấy lại cả cặp, giữ quan hệ trong cặp |
| Nhiều yêu cầu trong cùng người dùng hoặc máy chủ | Lấy lại theo cụm nếu thiết kế và giả thiết dùng cụm làm đơn vị |
| Chuỗi thời gian có phụ thuộc | Xem phương pháp khối hoặc phương pháp phù hợp cấu trúc thời gian |
| Mẫu phân tầng | Giữ thiết kế và cách tổng hợp theo tầng thích hợp |
| Hai nhóm độc lập có cỡ mẫu đã định | Lấy lại trong từng nhóm theo cấu trúc thiết kế |

### 12.1. Dữ liệu ghép cặp

Nếu mỗi người dùng được đo dưới cả hai điều kiện, chênh lệch của người đó phụ thuộc cả hai số đo. Lấy lại độc lập cột trước và cột sau làm mất quan hệ ghép cặp, nên có thể ước lượng sai độ biến động của chênh lệch.

Có thể lấy lại các cặp hoàn chỉnh, hoặc lấy lại dãy chênh lệch khi đó là đơn vị phù hợp với thống kê cần tính.

### 12.2. Dữ liệu theo cụm và theo thời gian

Một nghìn yêu cầu từ một máy chủ trong cùng đợt sự cố không tự trở thành một nghìn đơn vị độc lập. Lấy lại từng yêu cầu có thể bỏ qua thành phần dao động chung và đánh giá độ bất định quá nhỏ.

Bootstrap cụm giữ các quan sát trong cùng cụm đi cùng nhau. Nó vẫn cần đủ cụm và giả thiết phù hợp về quan hệ giữa các cụm. Chỉ có rất ít cụm thì nhiều dòng trong cụm không tự khắc phục thiếu thông tin ở cấp cụm.

Bootstrap khối lấy lại các đoạn liên tiếp để giữ một phần phụ thuộc thời gian. Cách chọn khối và độ dài khối ảnh hưởng kết quả; không thay thế thiết kế này bằng việc trộn ngẫu nhiên mọi thời điểm.

### 12.3. Thiết kế hữu hạn không hoàn lại

Nếu mẫu thật được chọn không hoàn lại từ một tổng thể hữu hạn và tỷ lệ lấy mẫu đáng kể, phương sai lấy mẫu có hiệu chỉnh quần thể hữu hạn. Bootstrap có hoàn lại thông thường không tự giữ hiệu chỉnh đó.

Cần phương pháp lấy mẫu lại hoặc điều chỉnh phù hợp với thiết kế. Mục tiêu là tái hiện sự biến động của cơ chế thu thập thật, không chỉ lặp một thao tác thuận tiện trên bảng dữ liệu.

## 13. Những giới hạn quan trọng

### 13.1. Không sửa được thiếu bao phủ hoặc chọn mẫu lệch

Nếu dữ liệu chỉ gồm yêu cầu thành công, bootstrap từ dữ liệu đó sẽ tiếp tục chỉ sinh lại yêu cầu thành công. Nó không khôi phục những yêu cầu lỗi chưa được ghi nhận.

Nếu một nhóm người dùng có xác suất vào mẫu bằng 0, lấy mẫu lại những người đã có mặt không tạo ra thông tin về nhóm bị thiếu. Khoảng rất hẹp quanh một giá trị sai vẫn có thể xuất hiện.

### 13.2. Khó học về đuôi chưa được quan sát

Phân phối thực nghiệm chỉ đặt xác suất lên các giá trị đã có. Nếu những thời gian rất lớn hiếm gặp nhưng chưa xuất hiện, bootstrap phi tham số không tự sinh ra chúng.

Điều này đặc biệt quan trọng khi ước lượng các phân vị rất cao hoặc rủi ro cực hiếm. Nhiều lần lặp không thay thế được số quan sát có thông tin về phần đuôi thật.

### 13.3. Mẫu toàn cùng một giá trị có thể cho bootstrap suy biến

Nếu quan sát \(n\) biến Bernoulli đều bằng 0, mọi mẫu bootstrap cũng toàn 0. Bootstrap của tỷ lệ cho sai số chuẩn bằng 0 và khoảng phân vị \([0,0]\).

Điều đó không chứng minh tham số thật \(p=0\). Nếu \(p>0\), xác suất thấy mẫu toàn 0 vẫn bằng \((1-p)^n\). Đây là một tình huống mà bootstrap cơ bản không cung cấp đánh giá bất định thích hợp cho câu hỏi tham số chỉ bằng cách lấy mẫu lại.

### 13.4. Thống kê ở biên có thể làm bootstrap thông thường thất bại

Cho dữ liệu độc lập đều trên \([0,\theta]\), \(\theta>0\), cần ước lượng đầu mút trên. Cực đại mẫu:

\[
M_n=\max_iX_i
\]

luôn nhỏ hơn \(\theta\) với xác suất 1. Mọi cực đại bootstrap đều không vượt \(M_n\).

Vì vậy đầu mút trên của khoảng phân vị bootstrap cho cực đại không vượt \(M_n\), và khoảng này không thể chứa \(\theta\) với xác suất dương trong mô hình liên tục đó. Đây là một thất bại thực sự, không thể sửa bằng tăng \(B\).

Phải dùng một phương pháp phù hợp bài toán đầu mút hoặc một mô hình có căn cứ khác. Việc thống kê tính được bằng máy không đủ để bảo đảm bootstrap thông thường nhất quán cho phân phối sai số của nó.

### 13.5. Phương sai vô hạn và thống kê không ổn định

Một mẫu hữu hạn luôn tạo một phân phối thực nghiệm hữu hạn, nhưng điều đó không chứng minh phân phối nền có phương sai hữu hạn. Nếu phần đuôi thật rất nặng, các kết quả chuẩn cho trung bình và bootstrap sai số chuẩn có thể không áp dụng.

Trung vị, phân vị, thống kê có nhiều giá trị trùng hoặc các thủ tục lựa chọn mô hình cũng cần điều kiện riêng. Không dùng một khẳng định “bootstrap dùng được cho mọi thống kê” thay cho phân tích tính phù hợp.

## 14. Bootstrap tham số, hoán vị và chia dữ liệu có mục tiêu khác nhau

### 14.1. Bootstrap tham số

Chọn một họ phân phối \(F_\eta\), ước lượng tham số \(\widehat\eta\), rồi tạo mẫu giả từ \(F_{\widehat\eta}\) và tính lại thống kê.

Ví dụ, nếu mô hình thời gian thật sự được giả định là mũ, có thể ước lượng tốc độ rồi sinh lại các mẫu mũ. Mô hình có thể sinh giá trị chưa xuất hiện trong mẫu gốc, nhưng chất lượng suy luận phụ thuộc mức phù hợp của họ phân phối và quy trình ước lượng.

Đây là một đánh đổi mô hình, không phải cách mặc nhiên sửa mọi hạn chế của bootstrap phi tham số.

### 14.2. Kiểm định hoán vị

Hoán vị nhãn hoặc thứ tự theo một cơ chế được biện minh bởi giả thuyết không, tính trao đổi hoặc thiết kế ngẫu nhiên hóa. Mục tiêu thường là xây phân phối kiểm định dưới giả thuyết không.

Bootstrap lấy mẫu có hoàn lại từ một mô hình được khớp để nghiên cứu độ bất định lấy mẫu. Hai quy trình có mục tiêu và giả thiết khác nhau.

Không lấy tỷ lệ thống kê bootstrap nằm ở một phía của 0 rồi tự gọi đó là p-value của một kiểm định hợp lệ. Muốn kiểm định phải xác định đúng phân phối dưới giả thuyết không hoặc một phép hiệu chỉnh có cơ sở.

### 14.3. Chia huấn luyện–kiểm tra và đánh giá dự báo

Tách dữ liệu hoặc kiểm định chéo thường nhằm đánh giá khả năng dự báo trên dữ liệu chưa dùng để huấn luyện. Khoảng tin cậy cho một tham số và sai số dự báo của một quan sát mới là hai mục tiêu khác nhau.

Bootstrap có thể tham gia các quy trình dự báo, nhưng không nên dùng một khoảng bootstrap của trung bình làm khoảng dự báo cho từng yêu cầu tương lai.

## 15. Quy trình sử dụng có thể kiểm tra

1. Xác định tham số hoặc đặc trưng cần ước lượng và thống kê dùng để tính nó.
2. Mô tả đơn vị dữ liệu và cơ chế thu thập, gồm ghép cặp, cụm, thời gian hoặc phân tầng.
3. Chọn cơ chế lấy mẫu lại phản ánh đúng phần ngẫu nhiên cần nghiên cứu.
4. Xác định thống kê có thuộc bài toán mà phương pháp bootstrap đã chọn phù hợp không, đặc biệt ở biên hoặc phần đuôi.
5. Tính thống kê gốc, sinh các mẫu giả và chạy lại quy tắc ước lượng.
6. Ước lượng sai số chuẩn, độ chệch hoặc khoảng bằng phương pháp được ghi rõ.
7. Tách sai số mô phỏng do \(B\) khỏi bất định và sai lệch do mẫu gốc.
8. Báo cỡ mẫu, đơn vị lấy mẫu lại, số lần lặp, phương pháp khoảng và giới hạn giả thiết.

Nếu có công thức chính xác cho một trường hợp đơn giản như trung bình, dùng nó để hiểu cơ chế lấy mẫu lại và các khác biệt hữu hạn. Việc mô phỏng lặp lại một công thức không thay thế cho kiểm tra thiết kế dữ liệu.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách sửa |
|---|---|
| Bootstrap biến \(n\) dòng thành \(nB\) quan sát thật | Nó tạo các mẫu giả từ thông tin đã quan sát, không thu thêm dữ liệu thật |
| Lấy không hoàn lại đủ \(n\) phần tử rồi lặp | Với thống kê không phụ thuộc thứ tự, kết quả không đổi |
| Bỏ trùng rồi chọn đều các giá trị | Phải giữ xác suất theo vị trí quan sát hoặc đúng tần suất thực nghiệm |
| Tăng \(B\) chắc chắn làm khoảng phản ánh tham số tốt hơn | Nó giảm sai số mô phỏng, không sửa mẫu lệch hoặc phương pháp không hợp lệ |
| Độ lệch chuẩn của dữ liệu là sai số chuẩn bootstrap | Sai số chuẩn được tính trên dãy thống kê lấy mẫu lại |
| Khoảng phân vị 95% có độ bao phủ đúng 95% với mọi mẫu | Đây là phương pháp xấp xỉ cần điều kiện; độ bao phủ hữu hạn có thể khác |
| Bootstrap từng dòng luôn phù hợp | Phải giữ ghép cặp, cụm hoặc phụ thuộc thời gian theo thiết kế |
| Bootstrap chỉ sinh 0 nên tham số xác suất bằng 0 | Mẫu gốc có thể chưa quan sát biến cố hiếm |
| Mọi thống kê đều bootstrap được theo cùng một cách | Thống kê biên, cực trị và thủ tục không ổn định có thể cần phương pháp khác |
| Khoảng bootstrap của một tham số là khoảng dự báo cho quan sát mới | Phân phối lấy mẫu của ước lượng khác phân phối của dữ liệu tương lai |

## 17. Bài tập tự kiểm tra

### Bài 1: đọc phân phối thực nghiệm

Mẫu gốc là \([1,1,1,5]\). Trong một lượt chọn của bootstrap cơ bản, xác suất chọn giá trị 1 là bao nhiêu? Có được coi 1 và 5 đồng khả năng không?

**Gợi ý lời giải:** Xác suất chọn 1 bằng \(3/4\), chọn 5 bằng \(1/4\). Chọn đều hai giá trị sau khi bỏ trùng sẽ tạo một mô hình khác.

### Bài 2: số lần lặp và cỡ mẫu

Giữ nguyên mẫu gốc gồm 20 quan sát, tăng số mẫu bootstrap từ 1.000 lên 100.000. Điều gì được cải thiện trực tiếp? Có thu được thông tin tương đương 100.000 quan sát thật không?

**Gợi ý lời giải:** Sai số Monte Carlo của việc mô tả phân phối bootstrap có thể giảm. Thông tin về tổng thể vẫn dựa trên 20 quan sát gốc; không có thêm 100.000 quan sát thật.

### Bài 3: trung bình bootstrap

Mẫu có \(n=10\), phương sai thực nghiệm dùng mẫu số \(n\) bằng 25. Tính phương sai và sai số chuẩn của trung bình bootstrap theo phân phối lấy mẫu lại đầy đủ.

**Gợi ý lời giải:** Phương sai bằng \(25/10=2{,}5\), sai số chuẩn bằng \(\sqrt{2{,}5}\). Đây là đặc trưng có điều kiện theo mẫu gốc, không phải phương sai quần thể đã biết.

### Bài 4: ghép cặp

Mỗi người dùng được đo thời gian trước và sau thay đổi. Muốn bootstrap trung bình chênh lệch, vì sao không nên chọn lại độc lập hai cột?

**Gợi ý lời giải:** Hai cột có quan hệ trong cùng người dùng. Lấy riêng từng cột phá vỡ quan hệ đó và tạo cơ chế khác. Cần lấy lại cặp hoàn chỉnh hoặc các chênh lệch theo người dùng khi phù hợp mục tiêu.

### Bài 5: khoảng phân vị và khoảng cơ bản

Ước lượng gốc bằng 10, hai phân vị bootstrap cần dùng là 8 và 13. Viết khoảng phân vị và khoảng cơ bản.

**Gợi ý lời giải:** Khoảng phân vị là \([8,13]\). Khoảng cơ bản là \([20-13,20-8]=[7,12]\). Hai khoảng không có cùng công thức khi phân phối bootstrap không đối xứng quanh 10.

### Bài 6: mẫu không thấy lỗi

Quan sát 30 kết quả nhị phân đều bằng 0. Bootstrap tỷ lệ cho mọi thống kê bằng 0. Vì sao không được kết luận xác suất biến cố thật bằng 0?

**Gợi ý lời giải:** Nếu tham số \(p>0\), mẫu toàn 0 vẫn có xác suất \((1-p)^{30}>0\) khi \(p<1\). Bootstrap thực nghiệm không có khối xác suất cho kết quả chưa được quan sát, nên sự suy biến đó không chứng minh tham số thật bằng 0.

## 18. Những điều cần nắm vững

Bootstrap cơ bản lấy mẫu có hoàn lại từ phân phối thực nghiệm và dùng các thống kê lấy mẫu lại để xấp xỉ độ bất định của ước lượng. Sai số chuẩn được tính trên các thống kê, còn các phương pháp khoảng cần giả thiết và cách diễn giải riêng.

Đơn vị lấy mẫu lại phải phù hợp cơ chế dữ liệu. Tăng số lần lặp chỉ làm mô phỏng ổn định hơn; tính đại diện của mẫu, cấu trúc phụ thuộc và tính hợp lệ đối với thống kê vẫn quyết định khả năng suy luận.
