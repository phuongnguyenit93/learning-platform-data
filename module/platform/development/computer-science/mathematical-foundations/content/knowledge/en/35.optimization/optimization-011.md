# Hạ gradient, lựa chọn bước và tiêu chí dừng

Hạ gradient cập nhật nghiệm theo hướng ngược gradient của hàm mục tiêu. Công thức ngắn gọn, nhưng chất lượng kết quả phụ thuộc nhiều vào độ dài bước, thang đo các biến và cách xác định thuật toán đã đạt yêu cầu hay chỉ đang chững lại.

Trong chương **Tối ưu hóa** của nền tảng toán học cho khoa học máy tính, bài này trình bày hạ gradient như một phương pháp có giả thiết và tiêu chí kiểm tra rõ ràng. Ta sẽ dùng một hàm bậc hai để thấy bước quá nhỏ, quá lớn và bước phù hợp tạo hành vi khác nhau; sau đó xây dựng quy tắc tìm bước và phân biệt điểm dừng với nghiệm tối ưu.

## 1. Bài toán và phạm vi áp dụng

Xét bài toán không ràng buộc:

\[
\min_{x\in\mathbb R^d} f(x),
\]

trong đó \(f\) khả vi và \(x=(x_1,\ldots,x_d)\). Gradient là véc-tơ:

\[
\nabla f(x)=
\left(
\frac{\partial f}{\partial x_1},\ldots,
\frac{\partial f}{\partial x_d}
\right).
\]

Trong bài này, chuẩn \(\|\cdot\|\) là chuẩn Euclid và gradient được xem là xác định, không phải một ước lượng ngẫu nhiên từ từng lô dữ liệu.

Nếu miền có ràng buộc hoặc hàm không khả vi, cần điều chỉnh phương pháp và điều kiện tối ưu. Chẳng hạn, tối thiểu hóa \(f(x)=x\) trên \([0,\infty)\) có nghiệm 0 dù đạo hàm bằng 1; tiêu chí gradient bằng 0 của bài toán không ràng buộc không áp dụng nguyên dạng ở biên đó.

## 2. Vì sao đi ngược gradient?

Với một thay đổi nhỏ \(s\), xấp xỉ bậc nhất cho:

\[
f(x+s)\approx f(x)+\nabla f(x)^Ts.
\]

Nếu chỉ chọn hướng đơn vị \(v\), ta muốn làm \(\nabla f(x)^Tv\) nhỏ nhất. Từ bất đẳng thức Cauchy–Schwarz:

\[
\nabla f(x)^Tv\geq-\|\nabla f(x)\|,
\qquad \|v\|=1.
\]

Khi gradient khác 0, đạt dấu bằng với:

\[
v=-\frac{\nabla f(x)}{\|\nabla f(x)\|}.
\]

Vì vậy, ngược gradient là hướng giảm nhanh nhất theo mô hình tuyến tính và cách đo khoảng cách Euclid đang dùng. Hạ gradient thường viết:

\[
x_{k+1}=x_k-\alpha_k\nabla f(x_k),
\qquad \alpha_k>0.
\]

\(\alpha_k\) gọi là độ dài bước hoặc learning rate. Độ dài dịch chuyển thực tế là \(\alpha_k\|\nabla f(x_k)\|\), không chỉ riêng \(\alpha_k\).

Lập luận bậc nhất có tính cục bộ. Một hướng giảm không có nghĩa mọi bước dài theo hướng đó đều làm hàm giảm.

## 3. Ví dụ: một hướng có độ cong lớn hơn hướng còn lại

Xét:

\[
f(x,y)=\frac12(x^2+100y^2).
\]

Nghiệm tối ưu duy nhất là \((0,0)\), và:

\[
\nabla f(x,y)=(x,100y).
\]

Với bước cố định \(\alpha\), cập nhật là:

\[
x_{k+1}=(1-\alpha)x_k,
\qquad
y_{k+1}=(1-100\alpha)y_k.
\]

Để cả hai thành phần tiến về 0 từ điểm khởi tạo tổng quát, cần:

\[
|1-\alpha|<1,
\qquad
|1-100\alpha|<1.
\]

Hai điều kiện cùng cho:

\[
0<\alpha<0{,}02.
\]

| \(\alpha\) | Hệ số của \(x_k\) | Hệ số của \(y_k\) | Hành vi |
|---:|---:|---:|---|
| 0,005 | 0,995 | 0,5 | \(y\) giảm nhanh hơn \(x\) |
| 0,01 | 0,99 | 0 | \(y\) về 0 sau một bước trong số học chính xác; \(x\) vẫn giảm chậm |
| 0,019 | 0,981 | −0,9 | \(y\) đổi dấu, độ lớn giảm dần |
| 0,02 | 0,98 | −1 | \(y\) đổi dấu nhưng không giảm độ lớn |
| 0,03 | 0,97 | −2 | Nếu \(y_0\neq0\), độ lớn \(y\) tăng gấp đôi mỗi bước |

Bước quá lớn có thể làm thuật toán phân kỳ dù hàm rất đơn giản và có nghiệm tối ưu duy nhất. Bước an toàn nhưng rất nhỏ có thể làm tiến triển chậm theo hướng có độ cong thấp.

Đổi dấu giữa các bước không tự có nghĩa phân kỳ: hệ số −0,9 vẫn cho độ lớn giảm. Cần xem cả độ lớn, giá trị mục tiêu và điều kiện tối ưu.

### Minh họa bằng Java

```java
double x = 1.0;
double y = 1.0;
double alpha = 0.03; // Try 0.01 or 0.019 as well.

for (int k = 0; k < 6; k++) {
    double objective = 0.5 * (x * x + 100.0 * y * y);
    System.out.printf(java.util.Locale.ROOT,
            "k=%d, x=%.6f, y=%.6f, f=%.6f%n",
            k, x, y, objective);

    double nextX = x - alpha * x;
    double nextY = y - alpha * 100.0 * y;
    x = nextX;
    y = nextY;
}
```

Đây là ví dụ quan sát ảnh hưởng của bước với số vòng cố định. Nó chưa phải một bộ tối ưu tổng quát có tiêu chí dừng và xử lý mọi lỗi số học.

## 4. Độ trơn cho một điều kiện chọn bước

### 4.1. Gradient Lipschitz

Giả sử gradient thỏa:

\[
\|\nabla f(x)-\nabla f(y)\|
\leq L\|x-y\|
\]

trên miền cần phân tích, với \(L>0\). Điều này giới hạn tốc độ thay đổi của gradient. Ta gọi \(f\) là \(L\)-trơn theo nghĩa này.

Một hệ quả quan trọng là:

\[
f(x+s)\leq f(x)+\nabla f(x)^Ts+\frac L2\|s\|^2.
\]

Thay \(s=-\alpha\nabla f(x)\):

\[
f(x-\alpha\nabla f(x))
\leq f(x)
-\alpha\left(1-\frac{L\alpha}{2}\right)
\|\nabla f(x)\|^2.
\]

Nếu \(0<\alpha<2/L\), vế phải nhỏ hơn \(f(x)\) khi gradient khác 0. Nếu chọn \(0<\alpha\leq1/L\), ta có giới hạn dễ dùng hơn:

\[
f(x_{k+1})
\leq f(x_k)-\frac{\alpha}{2}\|\nabla f(x_k)\|^2.
\]

Đây là điều kiện đủ để giảm mục tiêu dưới giả thiết đã nêu, không phải lời hứa rằng mọi hàm khả vi có chung một bước an toàn.

### 4.2. Đối chiếu ví dụ bậc hai

Với \(f(x,y)=\tfrac12(x^2+100y^2)\), có thể dùng \(L=100\). Điều kiện \(\alpha<2/L\) cho \(\alpha<0{,}02\), đúng với phân tích từng thành phần.

Chọn \(\alpha=1/L=0{,}01\) là một lựa chọn có bảo đảm giảm theo bất đẳng thức trên. Nhưng độ cong giữa hai hướng khác nhau lớn, nên hướng \(x\) có thể vẫn cần nhiều bước.

Thông tin độ trơn cũng phải có phạm vi. Một giới hạn \(L\) chỉ đúng ở vùng ban đầu chưa đủ nếu bước nhảy ra ngoài vùng đó.

## 5. Tìm bước lùi bằng điều kiện Armijo

### 5.1. Đòi hỏi giảm đủ, thay vì chỉ giảm một chút

Khi chưa biết một \(L\) hữu ích, có thể thử bước rồi giảm dần. Với \(g_k=\nabla f(x_k)\), chọn tham số \(c\in(0,1)\) và yêu cầu:

\[
f(x_k-\alpha g_k)
\leq f(x_k)-c\alpha\|g_k\|^2.
\]

Đây là điều kiện Armijo cho hướng ngược gradient. Vế phải yêu cầu một phần của mức giảm dự đoán từ mô hình bậc nhất.

Quy trình tìm bước lùi:

1. Chọn bước thử ban đầu \(\alpha_0>0\).
2. Tính ứng viên \(x_k-\alpha g_k\).
3. Nếu đạt Armijo, nhận bước.
4. Nếu chưa đạt, thay \(\alpha\leftarrow\rho\alpha\), với \(0<\rho<1\), rồi thử lại.

Ví dụ tham số minh họa là \(c=10^{-4}\), \(\rho=1/2\). Chúng không phải lựa chọn duy nhất hoặc tối ưu cho mọi bài toán.

Nếu gradient khác 0 và hàm đủ trơn quanh điểm đang xét, bước đủ nhỏ sẽ đạt điều kiện trong số học chính xác. Cài đặt vẫn cần giới hạn số lần thử và xử lý giá trị không hữu hạn hoặc bước không còn làm thay đổi điểm.

### 5.2. Chi phí và giới hạn

Một vòng hạ gradient thường cần tính gradient; tìm bước có thể cần thêm nhiều lần tính hàm mục tiêu. Nếu tính \(f\) đắt, lựa chọn bước ban đầu và tái sử dụng thông tin trở nên quan trọng.

Tìm bước lùi không giải quyết mọi vấn đề:

- Gradient sai có thể không cho hướng giảm thật.
- Hàm đánh giá có nhiễu có thể làm phép so sánh thiếu tin cậy.
- Thang biến kém có thể khiến các bước nhận được rất nhỏ.
- Trong bài toán không lồi, giảm mục tiêu chưa bảo đảm đến cực tiểu toàn cục.

Với gradient theo lô ngẫu nhiên, không được tự động áp dụng mọi bảo đảm của quy trình xác định này mà không xét thêm cách lấy mẫu và tiêu chí so sánh.

## 6. Bước giảm dần cũng cần điều kiện

Giảm \(\alpha_k\) theo số vòng có thể giúp điều chỉnh tiến trình, nhưng “bước tiến về 0” chưa đủ bảo đảm đạt nghiệm.

Xét hàm một biến:

\[
f(x)=\frac12x^2,
\qquad x_0>0,
\]

và chọn:

\[
\alpha_k=2^{-(k+2)}.
\]

Khi đó:

\[
x_{k+1}=(1-\alpha_k)x_k,
\qquad
x_n=x_0\prod_{k=0}^{n-1}(1-\alpha_k).
\]

Vì \(0\leq\alpha_k\leq1\), tích hữu hạn thỏa:

\[
\prod_{k=0}^{n-1}(1-\alpha_k)
\geq1-\sum_{k=0}^{n-1}\alpha_k
>\frac12.
\]

Do đó \(x_n>x_0/2\) ở mọi bước, dù các bước nhỏ dần và mục tiêu giảm. Dãy không tiến đến nghiệm 0.

Ví dụ này cho thấy lịch bước cần được phân tích cùng phương pháp và lớp bài toán. Chỉ làm bước nhỏ đi không thay thế điều kiện hội tụ.

## 7. Thang đo biến ảnh hưởng trực tiếp đến bước

Trong ví dụ bậc hai, đặt \(z=10y\). Hàm trở thành:

\[
f(x,z)=\frac12(x^2+z^2).
\]

Trong hệ tọa độ \((x,z)\), gradient là \((x,z)\); bước \(\alpha=1\) đưa cả hai tọa độ về 0 sau một bước trong số học chính xác.

Điều này không có nghĩa bước 1 dùng trực tiếp được cho gradient ban đầu \((x,100y)\). Đổi tọa độ đã thay cách đo độ dài và hướng cập nhật khi chuyển về biến gốc.

Trong mô hình thực tế, các biến có thể mang đơn vị hoặc thang giá trị rất khác nhau. Chuẩn hóa hợp lý hoặc dùng một phép đổi thang phù hợp có thể cải thiện hình dạng bài toán. Tuy nhiên, cần giữ đúng ý nghĩa của biến và biến đổi gradient tương ứng.

Ngưỡng dừng theo chuẩn gradient cũng chịu ảnh hưởng của thang đo. Nhân mục tiêu với một hằng số rất nhỏ làm gradient nhỏ theo, nhưng không tự làm điểm hiện tại gần nghiệm hơn.

## 8. Gradient nhỏ nói điều gì?

### 8.1. Điểm dừng chưa chắc là cực tiểu

Trong bài toán khả vi không ràng buộc, một cực tiểu nằm trong miền thường phải thỏa:

\[
\nabla f(x^*)=0.
\]

Chiều ngược lại không đúng nói chung. Với:

\[
f(x,y)=x^2-y^2,
\]

gradient tại \((0,0)\) bằng 0, nhưng đi theo hướng \(y\) làm hàm giảm và theo hướng \(x\) làm hàm tăng. Đây là điểm yên ngựa, không phải cực tiểu.

Nếu \(f\) lồi và khả vi trên \(\mathbb R^d\), một điểm có gradient bằng 0 là cực tiểu toàn cục. Tuy nhiên, gradient **gần** 0 muốn chuyển thành giới hạn chất lượng còn cần thêm thông tin định lượng.

### 8.2. Khi biết tính lồi mạnh

Giả sử \(f\) lồi mạnh với hằng số \(\mu>0\), nghĩa là:

\[
f(y)\geq f(x)+\nabla f(x)^T(y-x)
+\frac\mu2\|y-x\|^2.
\]

Nếu có nghiệm tối ưu \(x^*\), có thể suy ra:

\[
f(x)-f(x^*)\leq\frac{\|\nabla f(x)\|^2}{2\mu},
\]

và:

\[
\|x-x^*\|\leq\frac{\|\nabla f(x)\|}{\mu}.
\]

Những giới hạn này biến chuẩn gradient thành bằng chứng về khoảng cách và độ lệch mục tiêu. Chúng cần một \(\mu\) hợp lệ; không được tự gán \(\mu=1\) chỉ vì muốn có giới hạn đẹp.

Nếu chưa biết thông tin đó, báo “gradient nhỏ theo ngưỡng đã chọn” chính xác hơn việc tự kết luận “đã tìm được nghiệm tối ưu toàn cục”.

## 9. Xây dựng tiêu chí dừng

### 9.1. Chuẩn gradient

Một tiêu chí cơ bản là:

\[
\|\nabla f(x_k)\|\leq\varepsilon_g.
\]

Ngưỡng \(\varepsilon_g\) cần theo thang biến và mục tiêu. Có thể bổ sung thành phần tương đối theo một thang gradient đã xác định, chẳng hạn chuẩn gradient ban đầu, nhưng phải ghi rõ quy ước.

Nếu gradient chỉ được tính gần đúng \(\widetilde g\) và biết \(\|\widetilde g-\nabla f\|\leq\eta\), thì:

\[
\|\nabla f\|\leq\|\widetilde g\|+\eta.
\]

Không thể suy ra gradient thật rất nhỏ chỉ từ một giá trị ước lượng nhỏ hơn nhiều sai số đánh giá của nó.

### 9.2. Độ dài bước

Theo dõi:

\[
\|x_{k+1}-x_k\|
\leq x_{\text{atol}}+x_{\text{rtol}}\|x_k\|.
\]

Bước nhỏ có thể do gần điểm dừng, nhưng cũng có thể do \(\alpha_k\) quá nhỏ. Nếu bước nhỏ mà gradient vẫn lớn theo thang phù hợp, nên xem là tiến triển không đủ hoặc chững, chưa phải một chứng nhận tối ưu.

Khi các tọa độ không thay đổi sau cập nhật trong số dấu phẩy động, tiếp tục giảm bước thường không khôi phục tiến triển. Cần báo trạng thái và xem lại thang số, độ chính xác hoặc cách chọn hướng.

### 9.3. Mức cải thiện mục tiêu

Một phép theo dõi khác là:

\[
|f(x_{k+1})-f(x_k)|
\leq f_{\text{atol}}
+f_{\text{rtol}}\max(|f(x_k)|,|f(x_{k+1})|).
\]

Giá trị mục tiêu thay đổi ít không chứng minh gradient nhỏ. Tiêu chí tương đối còn bị ảnh hưởng nếu cộng một hằng số rất lớn vào mục tiêu: bài toán tối ưu không đổi nhưng thang giá trị hàm thay đổi. Cần chọn phép đo tiến triển phù hợp, tránh dùng một ngưỡng máy móc.

### 9.4. Giới hạn tài nguyên và lỗi số học

Cần giới hạn số vòng, số lần tính hàm và số lần thử bước. Đồng thời kiểm tra `NaN`, vô cực, tràn và bước cập nhật không biểu diễn được.

Các lý do dừng nên được phân biệt:

| Lý do | Mức kết luận |
|---|---|
| Chuẩn gradient đạt ngưỡng | Gần điểm dừng theo tiêu chí và độ chính xác gradient |
| Bước hoặc cải thiện quá nhỏ | Có dấu hiệu chững; cần đối chiếu gradient |
| Không tìm được bước trong ngân sách | Tìm bước thất bại theo giới hạn đã đặt |
| Hết số vòng | Chưa có kết luận đạt yêu cầu nếu chưa qua tiêu chí |
| Giá trị không hữu hạn | Cần xử lý lỗi miền hoặc số học |

Không nên gộp mọi lý do thành một cờ “đã hội tụ”.

## 10. Khung thuật toán có tìm bước và báo trạng thái

```text
Đầu vào: f, gradient, điểm x, bước thử ban đầu
         c trong (0, 1), rho trong (0, 1)
         dung sai gradient và các ngân sách

Trong ngân sách vòng ngoài:
    Tính fx = f(x), g = gradient(x)
    Nếu dữ liệu đánh giá không hữu hạn: trả LỖI ĐÁNH GIÁ
    Nếu chuẩn g đạt ngưỡng: trả ĐẠT TIÊU CHÍ GRADIENT

    alpha = bước thử ban đầu
    accepted = false

    Trong ngân sách tìm bước:
        trial = x - alpha * g
        Nếu trial trùng x: trả CHỮNG SỐ HỌC
        Tính ftrial nếu trial thuộc miền đánh giá
        Nếu ftrial hữu hạn và ftrial <= fx - c * alpha * ||g||^2:
            accepted = true
            thoát vòng tìm bước
        alpha = rho * alpha

    Nếu chưa accepted: trả KHÔNG TÌM ĐƯỢC BƯỚC

    Lưu độ dài bước, độ giảm mục tiêu, alpha đã nhận
    x = trial

Trả điểm hiện tại và trạng thái HẾT NGÂN SÁCH
```

Khung này trả trạng thái đạt tiêu chí gradient, chưa tự đặt tên đó là “tối ưu toàn cục”. Nếu muốn dừng thêm theo tiến triển nhỏ, cần đánh giá gradient ở điểm mới và phân loại trạng thái phù hợp.

Trong cài đặt, phép tính \(\|g\|^2\) hoặc vế phải Armijo cũng có thể tràn ở thang số cực đoan. Việc dùng công thức toán học đúng chưa thay thế xử lý miền biểu diễn. Tương tự, khi chênh lệch mục tiêu nhỏ hơn độ phân giải của phép đánh giá, so sánh giảm đủ có thể mất độ tin cậy.

## 11. Nên ghi lại thông tin gì để hiểu một lần chạy?

Mỗi lần chạy nên có các thông tin đủ để đánh giá:

- Giá trị mục tiêu và chuẩn gradient cuối.
- Số vòng ngoài, số lần tính hàm và gradient.
- Bước được nhận qua các vòng và số lần giảm bước.
- Độ dài cập nhật, mức cải thiện và lý do dừng.
- Giả thiết nào cho phép suy ra kết luận mạnh hơn, như tính lồi hoặc lồi mạnh.

Những dấu hiệu có thể định hướng kiểm tra:

| Quan sát | Khả năng cần xem lại |
|---|---|
| Mục tiêu tăng mạnh với bước cố định | Bước quá lớn, gradient sai hoặc lỗi đánh giá |
| Mục tiêu giảm rất chậm, gradient còn lớn | Bước quá nhỏ hoặc thang biến chưa phù hợp |
| Nhiều lần tìm bước lùi liên tiếp | Bước thử chưa phù hợp hoặc độ cong thay đổi |
| Bước gần 0 nhưng gradient không nhỏ | Chững số học hoặc quy tắc bước không hiệu quả |
| Gradient nhỏ ở hàm không lồi | Cần phân biệt cực tiểu, cực đại và điểm yên ngựa |

Đây là các dấu hiệu chẩn đoán, không phải kết luận chắc chắn từ một dòng log. Cần đối chiếu công thức gradient, miền và dữ liệu cụ thể.

## 12. Bài tập tự thực hành

### Bài 1: Tìm miền bước hội tụ

Với \(f(x)=\tfrac12ax^2\), \(a>0\), hãy viết cập nhật hạ gradient với bước cố định và xác định điều kiện để \(x_k\to0\) từ mọi điểm bắt đầu.

**Gợi ý:** \(x_{k+1}=(1-\alpha a)x_k\). Cần \(|1-\alpha a|<1\), tương đương \(0<\alpha<2/a\).

### Bài 2: Kiểm tra một bước Armijo

Với \(f(x)=x^2/2\), \(x=2\), gradient bằng 2 và \(c=0{,}1\), kiểm tra bước \(\alpha=1\) và \(\alpha=3\).

**Gợi ý:** bước 1 đưa đến 0, có \(f=0\leq2-0{,}1\times1\times4=1{,}6\), nên đạt. Bước 3 đưa đến −4, có \(f=8\), không đạt vế phải 0,8.

### Bài 3: Chuyển chuẩn gradient thành giới hạn

Giả sử có hằng số lồi mạnh hợp lệ \(\mu=2\) và chuẩn gradient tại ứng viên không quá \(10^{-3}\). Hãy cho giới hạn độ lệch mục tiêu và khoảng cách đến nghiệm tối ưu.

**Gợi ý:** độ lệch mục tiêu không quá \(10^{-6}/4=2{,}5\times10^{-7}\); khoảng cách không quá \(10^{-3}/2=5\times10^{-4}\), theo các giả thiết đã nêu.

### Bài 4: Phân loại kết quả dừng

Một lần chạy có bước cập nhật rất nhỏ nhưng chuẩn gradient vẫn lớn; một lần khác có gradient nhỏ tại gốc của \(x^2-y^2\). Có thể gọi cả hai là đã tìm được cực tiểu toàn cục không?

**Gợi ý:** trường hợp đầu có thể đang chững hoặc dùng bước quá nhỏ; trường hợp sau là điểm yên ngựa. Cần báo đúng tiêu chí đạt được và giới hạn của kết luận.

Hạ gradient có ích khi hướng, bước và tiêu chí dừng được xem như một thiết kế thống nhất. Một kết quả đáng tin cậy cần nêu điểm đã tìm, mức thỏa điều kiện tối ưu và bằng chứng cho phạm vi kết luận đó.
