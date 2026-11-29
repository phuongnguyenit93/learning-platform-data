# Tích phân số và sự cân bằng giữa bước lưới với sai số

Tích phân số thay một đại lượng liên tục bằng tổng hữu hạn các giá trị hàm. Khi chia lưới mịn hơn, ta thường mô tả đường cong tốt hơn, nhưng đồng thời phải tính nhiều giá trị và thực hiện nhiều phép cộng trên số có độ chính xác hữu hạn. Vì vậy, “bước lưới càng nhỏ thì kết quả luôn càng tốt” không phải một bảo đảm chung.

Trong chương **Tính toán số** của nền tảng toán học cho khoa học máy tính, bài này kết nối tổng hữu hạn, đạo hàm, xấp xỉ và phân tích sai số. Mục tiêu là hiểu bước lưới ảnh hưởng đến độ chính xác và chi phí như thế nào, biết dùng giảm đôi bước lưới để đối chiếu, và nhận ra lúc nào cần thay đổi phương pháp thay vì tiếp tục tăng số phép tính.

## 1. Từ tích phân đến một bài toán hữu hạn

Ta cần xấp xỉ:

\[
I=\int_a^b f(x)\,dx,
\qquad a<b.
\]

Chọn số khoảng chia \(N\in\mathbb Z_{>0}\), bước lưới:

\[
h=\frac{b-a}{N},
\]

và các nút:

\[
x_i=a+ih,\qquad i=0,1,\ldots,N.
\]

Một công thức tích phân số tính giá trị:

\[
Q_N=\sum_{i=0}^{N}w_i f(x_i),
\]

với trọng số \(w_i\) tùy phương pháp. Một số phương pháp lấy giá trị ở trung điểm thay vì hai đầu khoảng; cấu trúc vẫn là tổng có trọng số của hữu hạn mẫu hàm.

Nếu \(x\) đo bằng giây và \(f(x)\) đo bằng byte/giây, thì \(I\) và \(Q_N\) có đơn vị byte. Bước lưới có đơn vị của \(x\), nên không được cộng các mẫu \(f(x_i)\) rồi coi tổng đó đã là tích phân nếu chưa tính trọng số phù hợp.

Cần phân biệt:

- \(I\): tích phân của hàm đang được mô hình hóa.
- \(Q_N\): công thức xấp xỉ trong số học chính xác.
- \(\widehat Q_N\): kết quả máy tính thực sự trả về.

Ngay cả khi công thức \(Q_N\) hội tụ đến \(I\), kết quả \(\widehat Q_N\) còn chịu ảnh hưởng của cách tính hàm và số học hữu hạn.

## 2. Quy tắc hình thang ghép

### 2.1. Xấp xỉ trên từng khoảng nhỏ

Trên khoảng \([x_i,x_{i+1}]\), thay đường cong bằng đoạn thẳng nối hai giá trị đầu mút. Diện tích có dấu của hình thang là:

\[
\frac h2\bigl(f(x_i)+f(x_{i+1})\bigr).
\]

Cộng \(N\) hình thang:

\[
T_N=h\left(
\frac{f(a)}2
+\sum_{i=1}^{N-1}f(a+ih)
+\frac{f(b)}2
\right).
\]

Các nút bên trong được dùng ở hai hình thang kề nhau, nên trọng số tổng của chúng là \(h\); hai đầu mút chỉ có trọng số \(h/2\).

Nếu \(f\) là hàm hằng hoặc hàm bậc nhất, quy tắc hình thang cho kết quả đúng trong số học chính xác. Với hàm cong, sai số phụ thuộc cả độ cong lẫn bước lưới.

### 2.2. Giới hạn sai số khi hàm đủ trơn

Nếu \(f\) có đạo hàm cấp hai liên tục trên \([a,b]\), đặt:

\[
M_2=\max_{x\in[a,b]}|f''(x)|.
\]

Ta có giới hạn:

\[
|I-T_N|\leq\frac{b-a}{12}h^2M_2
=\frac{(b-a)^3M_2}{12N^2}.
\]

Với một khoảng cố định và một hàm cố định đủ trơn, sai số rời rạc hóa của hình thang là \(O(h^2)\), tương đương \(O(N^{-2})\).

Giảm \(h\) còn một nửa làm **giới hạn sai số này** giảm bốn lần. Sai số thực tế có thể nhỏ hơn giới hạn, và không phải mọi hàm đều cho tỷ lệ chính xác bằng bốn ở mọi mức lưới.

Điều kiện về đạo hàm là phần của kết luận. Nếu \(f''\) không bị chặn hoặc không tồn tại tại một điểm quan trọng, không được dùng nguyên giới hạn trên mà không phân tích thêm.

## 3. Một ví dụ có thể tính sai số chính xác

Xét:

\[
I=\int_0^1x^2\,dx=\frac13.
\]

Với quy tắc hình thang và lưới đều:

\[
T_N=\frac13+\frac{1}{6N^2}.
\]

Do đó:

\[
T_N-I=\frac{h^2}{6}.
\]

| \(N\) | \(h\) | \(T_N\) | Sai số tuyệt đối |
|---:|---:|---:|---:|
| 1 | 1 | 0,5 | 0,1666667 |
| 2 | 0,5 | 0,375 | 0,0416667 |
| 4 | 0,25 | 0,34375 | 0,0104167 |
| 8 | 0,125 | 0,3359375 | 0,0026042 |
| 16 | 0,0625 | 0,333984375 | 0,0006510 |

Mỗi lần nhân đôi \(N\), sai số rời rạc hóa giảm đúng bốn lần trong ví dụ này. Vì \(f''(x)=2\), giới hạn ở phần trước cũng bằng \(h^2/6\), trùng với sai số thực.

Ví dụ có nghiệm chính xác hữu ích để kiểm tra công thức và cài đặt. Tuy nhiên, không nên suy rằng mọi tích phân đều có cùng hệ số sai số hoặc cùng hành vi đẹp như \(x^2\).

## 4. Bậc phương pháp và chi phí tính toán

Một vài phương pháp ghép trên lưới đều:

| Phương pháp | Ý tưởng | Bậc sai số rời rạc hóa điển hình dưới điều kiện đủ trơn |
|---|---|---|
| Hình chữ nhật trái | Dùng giá trị đầu trái mỗi khoảng | \(O(h)\) |
| Trung điểm | Dùng giá trị ở giữa mỗi khoảng | \(O(h^2)\) |
| Hình thang | Nội suy tuyến tính giữa hai đầu | \(O(h^2)\) |
| Simpson ghép | Ghép các cặp khoảng bằng nội suy bậc hai | \(O(h^4)\) |

Với trung điểm, nếu \(f''\) liên tục:

\[
|I-M_N|\leq\frac{b-a}{24}h^2M_2.
\]

Với Simpson ghép, \(N\) phải chẵn. Nếu \(f\) có đạo hàm cấp bốn liên tục và \(M_4=\max|f^{(4)}(x)|\), thì:

\[
|I-S_N|\leq\frac{b-a}{180}h^4M_4.
\]

Bậc cao cho lợi ích rõ khi hàm đáp ứng điều kiện và lưới đã đủ phân giải. Nó không tự động thắng trên dữ liệu nhiễu, điểm gián đoạn hoặc hàm chưa được lấy mẫu đúng cấu trúc.

Với hình thang, cần \(N+1\) lần đánh giá hàm nếu chưa có mẫu sẵn. Khi mỗi lần tính \(f\) tốn kém, chi phí đánh giá hàm có thể quan trọng hơn phép cộng. Vì vậy quyết định bước lưới phải xét cả thời gian, bộ nhớ và độ chính xác cần đạt.

## 5. Tổng sai số có nhiều thành phần

Ta có thể thêm rồi bớt \(Q_N\):

\[
\widehat Q_N-I
=(Q_N-I)+(\widehat Q_N-Q_N).
\]

Suy ra:

\[
|\widehat Q_N-I|
\leq|Q_N-I|+|\widehat Q_N-Q_N|.
\]

- Thành phần đầu là sai số rời rạc hóa của công thức trong số học chính xác.
- Thành phần sau có thể gồm sai số biểu diễn nút, sai số tính \(f\), tính trọng số và cộng tổng.

Nếu hàm \(f\) chỉ là mô hình cho dữ liệu thực tế, còn có sai lệch giữa tích phân của \(f\) và đại lượng thực cần biết. Chia lưới mịn hơn không tự sửa sai lệch mô hình đó.

### 5.1. Sai số của từng mẫu không nhất thiết tích lũy theo \(1/h\)

Giả sử trên các nút đã chọn, giá trị hàm có sai số tuyệt đối không quá \(\delta\):

\[
|\widetilde f(x_i)-f(x_i)|\leq\delta.
\]

Với quy tắc hình thang, các trọng số không âm và tổng trọng số bằng \(b-a\). Vì vậy phần sai số do các mẫu này, khi tính tổng chính xác, được chặn bởi:

\[
\sum_i w_i\delta=(b-a)\delta.
\]

Giới hạn không giảm chỉ vì thêm nút, nhưng cũng không tăng tuyến tính theo số nút: các trọng số đồng thời nhỏ đi. Không nên gom mọi nguồn sai số vào một quy luật duy nhất.

### 5.2. Sai số cộng trên số dấu phẩy động

Với cộng tuần tự các số hạng đã được biểu diễn \(z_1,\ldots,z_M\), một giới hạn sai số tiêu chuẩn trong mô hình làm tròn, khi không có tràn hay các tình huống ngoài giả định, là:

\[
\left|\operatorname{fl}\left(\sum_{i=1}^M z_i\right)
-\sum_{i=1}^M z_i\right|
\leq\gamma_{M-1}\sum_{i=1}^M|z_i|,
\]

\[
\gamma_k=\frac{ku}{1-ku},\qquad ku<1,
\]

trong đó \(u\) là sai số làm tròn đơn vị của kiểu số theo mô hình đang dùng. Với binary64 làm tròn gần nhất trong miền thông thường, \(u\) xấp xỉ \(1{,}11\times10^{-16}\).

Khi \(Mu\) còn nhỏ, \(\gamma_{M-1}\) gần \((M-1)u\). Giới hạn của phần cộng có thể tăng khi thêm số hạng. Đây là giới hạn bất lợi, không khẳng định sai số thực tế sẽ tăng đều ở mọi lần tinh chỉnh lưới.

Nếu các số hạng có dấu trái nhau và tổng thật rất nhỏ so với tổng độ lớn, sai số tương đối có thể lớn. Khi tích phân gần 0 do triệt tiêu, tiêu chí sai số tuyệt đối đặc biệt quan trọng.

## 6. Vì sao tồn tại sự cân bằng về bước lưới?

Để minh họa, giả sử sai số rời rạc hóa có độ lớn khoảng \(Ch^p\), còn một mô hình bảo thủ cho thành phần cộng tuần tự có dạng \(Du/h\), với \(C,D>0\) phù hợp với hàm, khoảng tích phân và thang đo. Khi đó:

\[
E(h)\approx Ch^p+\frac{Du}{h}.
\]

Hai thành phần có xu hướng ngược nhau:

- Giảm \(h\) làm \(Ch^p\) giảm.
- Nhưng tăng số nút có thể làm thành phần \(Du/h\) tăng.

Trong mô hình minh họa này, cực tiểu thỏa:

\[
pCh^{p-1}-\frac{Du}{h^2}=0,
\]

nên:

\[
h_* = \left(\frac{Du}{pC}\right)^{1/(p+1)}.
\]

Với hình thang, \(p=2\), ta được:

\[
h_*=\left(\frac{Du}{2C}\right)^{1/3}.
\]

Đây là cách giải thích một sự cân bằng, không phải công thức chọn bước dùng được cho mọi tích phân. Các hằng số thường chưa biết; sai số cộng thực tế có thể nhỏ hơn nhiều giới hạn; phương pháp cộng tốt hơn làm mô hình thay đổi; sai số tính hàm hoặc dữ liệu có thể chiếm ưu thế.

Trong thực hành, có thể thấy ba vùng:

| Vùng lưới | Hành vi thường cần chú ý | Hành động |
|---|---|---|
| Còn thô | Chưa phân giải đủ cấu trúc hàm | Tinh chỉnh hoặc chia khoảng hợp lý |
| Sai số rời rạc hóa chi phối | Kết quả thay đổi theo bậc dự kiến | Tiếp tục đến độ chính xác cần thiết |
| Sai số khác chi phối | Kết quả chững lại, dao động hoặc mất quy luật hội tụ | Xem lại cách cộng, tính hàm, độ chính xác và mô hình |

Không phải bài toán nào cũng có đường sai số hình chữ U rõ ràng. Kết quả có thể chững ở một mức, giảm không đều hoặc gặp vấn đề lấy mẫu trước khi sai số làm tròn trở nên đáng kể.

## 7. Đối chiếu bằng cách giảm đôi bước lưới

### 7.1. Ước lượng từ hai mức lưới

Giả sử trong vùng đang xét:

\[
Q_N=I+Ch^p+o(h^p),
\]

và cùng hệ số dẫn đầu còn áp dụng khi giảm bước còn \(h/2\). Khi đó:

\[
Q_{2N}\approx I+C\frac{h^p}{2^p}.
\]

Lấy hiệu và giải theo sai số của giá trị mịn hơn:

\[
|Q_{2N}-I|
\approx\frac{|Q_{2N}-Q_N|}{2^p-1}.
\]

Với hình thang \(p=2\), mẫu số là 3. Với Simpson trong vùng hội tụ bậc bốn, mẫu số là 15.

Trong ví dụ \(f(x)=x^2\):

\[
T_4=0{,}34375,\qquad
T_8=0{,}3359375,
\]

\[
\frac{|T_8-T_4|}{3}
=\frac{0{,}0078125}{3}
\approx0{,}00260417.
\]

Giá trị này trùng sai số thật của \(T_8\) trong số học chính xác vì ví dụ có đúng dạng sai số bậc hai đó.

### 7.2. Dùng ba mức để quan sát bậc

Nếu các hiệu khác 0 và chưa bị sai số khác chi phối:

\[
\frac{|Q_N-Q_{2N}|}{|Q_{2N}-Q_{4N}|}\approx2^p.
\]

Tỷ số gần 4 phù hợp bậc hai; gần 16 phù hợp bậc bốn. Đây là bằng chứng thực nghiệm về vùng hội tụ, không thay thế điều kiện toán học của phương pháp.

Nếu các hiệu gần độ chính xác hữu hạn hoặc bằng 0, việc chia để suy ra bậc có thể vô nghĩa. Cũng không nên ép tỷ số phải đúng 4 nếu hệ số bậc hai tình cờ bằng 0 và sai số đang do một bậc cao hơn quyết định.

### 7.3. Ngoại suy Richardson

Từ cùng giả thiết, có thể khử thành phần \(Ch^p\):

\[
R=\frac{2^pQ_{2N}-Q_N}{2^p-1}.
\]

Với hình thang:

\[
R=\frac{4T_{2N}-T_N}{3}.
\]

Ngoại suy giúp tăng độ chính xác khi khai triển sai số phù hợp. Nó không khôi phục được thông tin mà cả hai lưới đều bỏ lỡ, cũng không tự loại bỏ sai số của hàm đầu vào.

## 8. Hai kết quả gần nhau chưa đủ chứng minh đã chính xác

Xét hàm trơn:

\[
f(x)=\sin^2(2\pi r x),\qquad x\in[0,1],
\]

với \(r\) là số nguyên dương. Tích phân thật là:

\[
\int_0^1f(x)\,dx=\frac12.
\]

Nếu chọn \(N=r\), mọi nút đều có dạng \(x_i=i/r\), nên \(f(x_i)=\sin^2(2\pi i)=0\). Quy tắc hình thang cho 0 trong số học chính xác.

Nếu nhân đôi lên \(N=2r\), các nút cho \(f(x_i)=\sin^2(\pi i)=0\), nên kết quả vẫn bằng 0. Hai mức lưới trùng nhau dù cả hai đều sai 0,5.

Trong tính toán dấu phẩy động, các giá trị tại nút có thể chỉ gần 0; kết luận vẫn nguy hiểm vì hai tổng có thể rất nhỏ và gần nhau.

Đây là hiện tượng lấy mẫu bỏ lỡ dao động. Cần hiểu thang biến thiên của hàm, thử những cách chia có khả năng phát hiện cấu trúc hoặc dùng phương pháp thích hợp với bài toán dao động. Chỉ tăng từ \(N\) lên \(2N\) một lần không tạo bảo đảm chung.

Tương tự, một đỉnh rất hẹp có thể nằm giữa các nút. Sai khác nhỏ giữa hai lưới không có giá trị bảo đảm nếu cả hai chưa nhìn thấy đỉnh đó.

## 9. Cài đặt hình thang và cộng bù trong Java

Đoạn mã dưới đây dùng quy tắc hình thang và cộng bù kiểu Kahan cho các mẫu bên trong. Mục đích là giảm mất mát trong phép cộng, đồng thời giữ rõ các điều kiện đầu vào.

```java
static double trapezoid(
        java.util.function.DoubleUnaryOperator f,
        double a, double b, int n) {
    if (f == null || n <= 0
            || !Double.isFinite(a) || !Double.isFinite(b) || b < a) {
        throw new IllegalArgumentException("Invalid interval or grid");
    }
    if (a == b) {
        return 0.0;
    }

    double h = (b - a) / n;
    if (!Double.isFinite(h) || h <= 0.0) {
        throw new IllegalArgumentException("Step is not representable");
    }

    double fa = f.applyAsDouble(a);
    double fb = f.applyAsDouble(b);
    if (!Double.isFinite(fa) || !Double.isFinite(fb)) {
        throw new ArithmeticException("Non-finite endpoint value");
    }

    double sum = 0.5 * fa + 0.5 * fb;
    double correction = 0.0;
    double previous = a;

    for (int i = 1; i < n; i++) {
        double x = a + i * h;
        if (!(x > previous && x < b)) {
            throw new ArithmeticException("Grid points are not distinct");
        }
        previous = x;

        double value = f.applyAsDouble(x);
        if (!Double.isFinite(value)) {
            throw new ArithmeticException("Non-finite function value");
        }

        double adjusted = value - correction;
        double next = sum + adjusted;
        correction = (next - sum) - adjusted;
        sum = next;
        if (!Double.isFinite(sum) || !Double.isFinite(correction)) {
            throw new ArithmeticException("Intermediate sum overflow");
        }
    }

    double result = h * sum;
    if (!Double.isFinite(result)) {
        throw new ArithmeticException("Non-finite integral estimate");
    }
    return result;
}
```

Ví dụ đối chiếu công thức:

```java
trapezoid(x -> x * x, 0.0, 1.0, 4); // 0.34375
trapezoid(x -> x * x, 0.0, 1.0, 8); // 0.3359375
```

Các lựa chọn cài đặt đáng chú ý:

- Tính nút từ \(a+ih\), tránh việc cập nhật `x += h` liên tiếp làm sai số vị trí tích lũy theo một đường khác.
- Đánh giá hai đầu tại chính `a` và `b` thay vì dựng lại `b` bằng nhiều bước cộng.
- Viết `0.5 * fa + 0.5 * fb` để tránh tính `fa + fb` trước khi chia đôi.
- Kiểm tra nút bên trong có thật sự phân biệt và nằm trong khoảng; một bước quá nhỏ so với độ phân giải tại \(a\) có thể không tạo được số dấu phẩy động mới.
- Cộng bù nhằm cải thiện phép cộng; nó không làm sai số rời rạc hóa biến mất.

Đây là cài đặt minh họa trên khoảng hữu hạn, có giá trị hàm hữu hạn tại các nút. Nó vẫn có thể từ chối một bài toán có tích phân hữu hạn nếu tổng trung gian quá lớn. Khi thang số quá cực đoan, cần đổi biến, đổi thang hoặc tổ chức phép tính khác. Kiểm tra kết quả hữu hạn cũng không bảo đảm rằng kết quả đã đủ chính xác.

## 10. Chọn tiêu chí dừng theo độ chính xác cần thiết

Một tiêu chí thông dụng cho ước lượng sai số là:

\[
E_{\text{ước lượng}}
\leq\text{atol}+\text{rtol}\,|Q|,
\]

trong đó:

- `atol` là dung sai tuyệt đối, cùng đơn vị với tích phân.
- `rtol` là dung sai tương đối, không thứ nguyên.
- \(Q\) là giá trị xấp xỉ được chọn làm thang so sánh.

Với hai mức lưới, có thể dùng \(\max(|Q_N|,|Q_{2N}|)\) làm thang thay vì chỉ một giá trị. Khi tích phân gần 0, thành phần tuyệt đối giúp tiêu chí không yêu cầu độ chính xác tương đối không thực tế.

Một vòng tinh chỉnh có thể thực hiện:

1. Chọn lưới ban đầu có căn cứ từ cấu trúc hàm.
2. Tính \(Q_N\), rồi \(Q_{2N}\).
3. Kiểm tra giá trị bất thường và xem liệu giả thiết về bậc sai số có phù hợp không.
4. Ước lượng sai số từ hiệu hai mức nếu có đủ cơ sở.
5. Dừng khi đáp ứng dung sai, hoặc báo chưa đạt nếu hết ngân sách hay kết quả chững lại.
6. Khi còn nghi ngờ lấy mẫu bỏ sót cấu trúc, bổ sung cách kiểm tra thích hợp thay vì chỉ tin vào hiệu nhỏ.

Cần giới hạn số lần đánh giá hàm và số khoảng chia. “Đã hết số vòng lặp” không đồng nghĩa “đã đạt độ chính xác”. Đầu ra của một bộ tích phân nên phân biệt kết quả đạt tiêu chí, hết ngân sách và gặp lỗi số học.

### Tái sử dụng mẫu khi giảm đôi bước

Với hình thang, các nút cũ nằm trên lưới mới. Nếu \(h=(b-a)/N\), có thể tính:

\[
T_{2N}=\frac{T_N}{2}
+\frac h2\sum_{i=0}^{N-1}
f\left(a+\left(i+\frac12\right)h\right).
\]

Chỉ cần thêm \(N\) mẫu ở các trung điểm. Việc tái sử dụng giúp tránh tính lại những giá trị cũ khi đánh giá hàm tốn kém. Nó không thay đổi các giả thiết về sai số hay giới hạn của độ phân giải lưới.

## 11. Khi nên thay cách chia lưới hoặc cách biểu diễn

### 11.1. Hàm có điểm không trơn

Nếu biết vị trí gián đoạn hoặc nơi công thức thay đổi, có thể chia tích phân thành các đoạn tại đó rồi xử lý từng đoạn. Không nên giả định một giới hạn đạo hàm toàn khoảng vẫn đúng khi đi qua điểm không trơn.

Ví dụ, với \(f(x)=\sqrt x\) trên \([0,1]\), tích phân tồn tại nhưng \(f''\) không bị chặn gần 0. Vì thế giới hạn hình thang dựa trên một \(M_2\) hữu hạn không áp dụng trực tiếp.

### 11.2. Biến thiên tập trung trong một vùng nhỏ

Lưới đều phải mịn trên cả khoảng để giải quyết một vùng hẹp. Chia thích nghi dùng lưới mịn hơn ở nơi cần thiết có thể tiết kiệm đánh giá hàm. Tuy nhiên, cơ chế ước lượng cục bộ vẫn cần tránh bỏ sót cấu trúc chưa được lấy mẫu.

### 11.3. Chỉ có dữ liệu đo tại một số thời điểm

Nếu các mẫu ban đầu đã cố định, nội suy thêm nhiều điểm không tạo thêm quan sát thật. Tích phân của hàm nội suy có thể được tính rất chính xác nhưng vẫn chịu sai số đo và sai lệch nội suy.

Cần phân biệt “giảm bước khi có thể đánh giá hàm thật tại nút mới” với “vẽ thêm điểm từ dữ liệu cũ”. Hai việc không cung cấp cùng lượng thông tin.

### 11.4. Công thức tính hàm không ổn định

Nếu \(f(x)\) được tính bằng một biểu thức mất chữ số có nghĩa, dùng nhiều nút hơn chỉ gọi biểu thức đó nhiều lần. Có thể cần biến đổi đại số, đổi biến hoặc tăng độ chính xác trước khi tinh chỉnh lưới có ích.

## 12. Bài tập tự thực hành

### Bài 1: Tính trước số khoảng chia

Với \(f(x)=x^2\) trên \([0,1]\), muốn sai số rời rạc hóa của hình thang không quá \(10^{-4}\), số khoảng tối thiểu theo công thức sai số chính xác là bao nhiêu?

**Gợi ý:** cần \(1/(6N^2)\leq10^{-4}\), nên \(N\geq\sqrt{1/(6\times10^{-4})}\). Số nguyên nhỏ nhất đáp ứng là 41. Kết luận này nói về sai số công thức trong số học chính xác.

### Bài 2: Ước lượng từ hai mức lưới

Một phép tích phân hình thang cho \(T_N=1{,}2508\) và \(T_{2N}=1{,}2502\). Nếu đang ở vùng sai số bậc hai chi phối, hãy ước lượng sai số của \(T_{2N}\) và tính ngoại suy Richardson.

**Gợi ý:** sai số ước lượng là \(0{,}0006/3=0{,}0002\); ngoại suy là \((4\times1{,}2502-1{,}2508)/3=1{,}2500\). Đây là suy luận có điều kiện theo giả thiết bậc sai số.

### Bài 3: Phân biệt sai số lấy mẫu với sai số làm tròn

Nếu hai mức lưới đều cho gần 0 khi tích phân hàm \(\sin^2(16\pi x)\) trên \([0,1]\), vì sao không thể lập tức kết luận kết quả đúng hoặc do số dấu phẩy động kém chính xác?

**Gợi ý:** với \(N=8\) và \(N=16\), các nút bỏ lỡ dao động ngay cả trong số học chính xác. Tích phân thật bằng 0,5; vấn đề nằm ở thông tin lấy mẫu của hai lưới này.

### Bài 4: Chọn cách cải thiện

Một phép tính đã dùng rất nhiều khoảng nhưng kết quả không thay đổi đáng tin cậy khi tiếp tục giảm \(h\). Hãy nêu những điều cần kiểm tra trước khi tăng \(N\) thêm một trăm lần.

**Gợi ý:** xem độ ổn định của công thức tính \(f\), cách cộng, độ phân biệt của các nút, mức nhiễu đầu vào, điểm không trơn, dao động bị bỏ sót và dung sai thực sự cần đạt. Không có một nguyên nhân duy nhất cho hiện tượng chững kết quả.

Chọn bước lưới là quyết định về cả mô hình xấp xỉ, phép lấy mẫu và số học máy tính. Một kết quả tích phân đáng tin cậy cần đi cùng điều kiện áp dụng, cách ước lượng sai số và lý do dừng ở mức lưới đã chọn.
