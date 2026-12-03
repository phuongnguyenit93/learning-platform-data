# Điều kiện cơ sở và ảnh hưởng đến nghiệm truy hồi

Một hệ thức truy hồi mô tả giá trị của một hàm hoặc chi phí của một thuật toán thông qua những trường hợp có kích thước nhỏ hơn. Tuy nhiên, chỉ có quy tắc truy hồi thường chưa đủ để xác định duy nhất một dãy giá trị. Ta còn cần biết giá trị ở một số trường hợp ban đầu. Những giá trị này là **điều kiện cơ sở** (*base cases*) hoặc **điều kiện đầu** (*initial conditions*).

Điều kiện cơ sở có hai vai trò gắn liền với nhau. Trong chương trình đệ quy, nó xác định lúc nào dừng gọi hàm và trả lời trực tiếp. Trong mô hình toán học, nó cung cấp giá trị ban đầu để chọn một nghiệm cụ thể của hệ thức truy hồi. Khi phân tích thuật toán, điều kiện cơ sở ảnh hưởng đến giá trị chính xác, hằng số và đôi khi cả bậc tăng trưởng của nghiệm, tùy cấu trúc truy hồi và các giá trị được gán.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta dùng hệ thức truy hồi để biểu diễn thời gian chạy của thuật toán chia để trị, đệ quy tuyến tính và nhiều quy trình lặp lại. Bài học này giải thích cách điều kiện cơ sở xác định nghiệm, khi nào thay đổi điều kiện cơ sở chỉ làm thay đổi hằng số và khi nào nó có thể làm thay đổi tốc độ tăng trưởng.

## 1. Hệ thức truy hồi cần điều kiện cơ sở

Một hệ thức truy hồi định nghĩa một giá trị dựa trên các giá trị trước đó. Ví dụ:

\[
T(n)=T(n-1)+1,\qquad n\ge1.
\]

Quy tắc này nói rằng mỗi khi tăng kích thước đầu vào thêm một đơn vị, giá trị `T` tăng thêm `1`. Nhưng nó chưa cho biết `T(0)` bằng bao nhiêu. Nếu chọn `T(0)=0`, ta nhận được:

\[
T(n)=n.
\]

Nếu chọn `T(0)=7`, ta nhận được:

\[
T(n)=n+7.
\]

Hai dãy đều tuân theo cùng một quy tắc truy hồi nhưng có giá trị khác nhau. Vì vậy, một hệ thức truy hồi cùng với các điều kiện cơ sở mới xác định bài toán đầy đủ.

Với một truy hồi bậc `k` cần các giá trị trước đó `k` bước, thông thường phải cung cấp đủ `k` giá trị ban đầu để xác định duy nhất nghiệm. Ví dụ, truy hồi Fibonacci cần hai điều kiện đầu vì mỗi giá trị phụ thuộc hai giá trị đứng trước.

## 2. Điều kiện cơ sở trong thuật toán đệ quy

Một thuật toán đệ quy thường có cấu trúc:

```text
SOLVE(problem):
    if BASE_CASE(problem):
        return DIRECT_ANSWER(problem)

    smaller = REDUCE(problem)
    result = SOLVE(smaller)
    return COMBINE(problem, result)
```

Điều kiện cơ sở phải đáp ứng hai yêu cầu:

1. **Đúng theo đặc tả:** Kết quả trả về cho trường hợp cơ sở phải là đáp án đúng của bài toán đó.
2. **Có thể đạt tới:** Mỗi chuỗi lời gọi đệ quy từ đầu vào hợp lệ phải tiến triển đến một trường hợp cơ sở.

Nếu cơ sở trả kết quả sai, thuật toán có thể dừng nhưng vẫn sai. Nếu không có cơ sở phù hợp hoặc phép giảm không đưa đầu vào đến cơ sở, thuật toán có thể gọi vô hạn hoặc tràn ngăn xếp.

### 2.1. Kích thước cơ sở và miền đầu vào

Điều kiện cơ sở thường được mô tả theo kích thước `n`, chẳng hạn `n=0`, `n=1` hoặc `n≤n₀`. Cần xác định rõ miền đầu vào. Một hàm tính giai thừa trên số nguyên không âm có thể dùng cơ sở `n=0`; nếu hàm nhận số âm mà không định nghĩa cách xử lý, lập luận kết thúc không còn hợp lệ.

Với thuật toán chia để trị, ta thường chọn một ngưỡng nhỏ `n₀` và giải trực tiếp mọi bài toán có kích thước không vượt quá ngưỡng đó. Khi `n>n₀`, thuật toán chia thành các bài toán con. Khi đó, hệ thức truy hồi chỉ áp dụng trên miền `n>n₀`, còn các giá trị `T(0), T(1), ..., T(n₀)` được xác định trực tiếp.

## 3. Điều kiện cơ sở chọn nghiệm cụ thể như thế nào?

Một hệ thức truy hồi có thể có cả một họ nghiệm. Điều kiện cơ sở xác định thành viên nào trong họ nghiệm tương ứng với dãy cần mô tả.

### 3.1. Truy hồi cộng một hằng số

Xét:

\[
T(n)=T(n-1)+c,\qquad n\ge1,
\]

với `c` là hằng số và điều kiện cơ sở `T(0)=d`. Khai triển:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+2c\\
&=\cdots\\
&=T(0)+nc\\
&=d+nc.
\end{aligned}
\]

Do đó:

\[
T(n)=d+cn.
\]

Nếu `c>0`, nghiệm có bậc `Θ(n)` với mọi `d` cố định. Thay đổi điều kiện cơ sở `d` làm thay đổi giá trị và số hạng hằng, nhưng không đổi bậc tiệm cận.

### 3.2. Truy hồi cộng kích thước hiện tại

Xét:

\[
T(n)=T(n-1)+n,\qquad n\ge1,
\]

và `T(0)=d`. Khai triển:

\[
T(n)=d+1+2+\cdots+n
=d+\frac{n(n+1)}2.
\]

Vì vậy:

\[
T(n)=\Theta(n^2).
\]

Giá trị cơ sở `d` chỉ cộng thêm một hằng số. Bậc hai đến từ tổng các chi phí `1+2+...+n`, không phải từ giá trị cơ sở.

## 4. Điều kiện cơ sở trong truy hồi chia để trị

Với thuật toán chia để trị, số lượng bài toán con và kích thước của chúng quyết định cấu trúc truy hồi. Điều kiện cơ sở xác định chi phí ở các lá của cây đệ quy.

### 4.1. Hai bài toán con, không có chi phí kết hợp đáng kể

Xét:

\[
T(n)=2T(n/2),\qquad T(1)=d,
\]

giả sử `n` là lũy thừa của `2`. Đặt `n=2^k`. Sau `k=log₂ n` lần chia đôi, ta có `n` bài toán cơ sở kích thước `1`. Mỗi lá tốn `d`, nên:

\[
T(n)=n d.
\]

Nếu `d>0` là hằng số, `T(n)=Θ(n)`. Thay `d=1` thành `d=10` làm chi phí tăng gấp mười trong mô hình này, nhưng không đổi lớp `Θ(n)`.

### 4.2. Hai bài toán con và chi phí tuyến tính để kết hợp

Xét truy hồi của một dạng chia để trị:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d,
\]

với `n=2^k`. Ở mỗi mức trước mức lá, tổng chi phí kết hợp là `n`: có nhiều lời gọi nhưng tổng kích thước dữ liệu được xử lý ở mức đó vẫn là `n`. Có `log₂ n` mức như vậy. Ở mức lá có `n` lời gọi, mỗi lời gọi tốn `d`. Do đó:

\[
T(n)=n\log_2 n+dn.
\]

Với `d` cố định:

\[
T(n)=\Theta(n\log n).
\]

Điều kiện cơ sở ảnh hưởng đến số hạng `dn`, nhưng số hạng `n log n` chi phối khi `n` đủ lớn. Đây là lý do nhiều thay đổi nhỏ trong chi phí xử lý một trường hợp cơ sở không làm thay đổi bậc tiệm cận của thuật toán chia để trị.

### 4.3. Chi phí cơ sở không phải lúc nào cũng là hằng số

Một phân tích thường giả định mọi bài toán có kích thước dưới ngưỡng `n₀` được giải trong thời gian hằng số, vì `n₀` là hằng số cố định. Nếu ngưỡng cơ sở hoặc cách giải trực tiếp phụ thuộc vào `n`, chi phí lá có thể không còn là hằng số.

Ví dụ, gọi `N` là kích thước đầu vào ban đầu. Một thuật toán có thể tiếp tục chia đôi các đoạn cho đến khi mỗi đoạn có kích thước không vượt quá `√N`. Nếu xử lý trực tiếp từng đoạn bằng một thuật toán tuyến tính, chi phí ở mỗi lá có thể là `Θ(√N)`, không phải `Θ(1)`. Khi lập truy hồi theo `N`, phải giữ chi phí lá và số lá tương ứng; không thể thay chúng bằng điều kiện `T(1)=Θ(1)` như trường hợp ngưỡng cơ sở cố định.

## 5. Số lượng điều kiện cơ sở phải phù hợp với truy hồi

Số điều kiện cơ sở cần có phụ thuộc vào số giá trị trước mà công thức truy hồi sử dụng.

### 5.1. Truy hồi bậc một

Với:

\[
T(n)=T(n-1)+f(n),
\]

ta cần một giá trị ban đầu, chẳng hạn `T(0)`. Khi khai triển, mọi giá trị tiếp theo được xác định từ giá trị trước đó.

### 5.2. Truy hồi bậc hai

Với:

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2,
\]

ta cần hai điều kiện đầu, ví dụ:

\[
F(0)=0,\qquad F(1)=1.
\]

Khi đó dãy bắt đầu `0, 1, 1, 2, 3, 5, 8, ...`. Nếu chỉ cung cấp `F(0)` mà không cung cấp `F(1)`, giá trị `F(2)` chưa xác định duy nhất.

### 5.3. Truy hồi với nhiều nhánh kích thước khác nhau

Một công thức như:

\[
T(n)=T(n-1)+T(n-2)+1
\]

cần đủ điều kiện cho các trường hợp nhỏ nhất có thể được truy cập, chẳng hạn `T(0)` và `T(1)`. Nếu thuật toán có nhiều nhánh và kích thước bài toán con có thể giảm theo các mức khác nhau, hãy xác định toàn bộ miền cơ sở để mọi nhánh đều được xử lý.

## 6. Điều kiện cơ sở có thể làm thay đổi bậc tăng trưởng không?

Trong phân tích thuật toán, điều kiện cơ sở thường là các giá trị hữu hạn và cố định. Khi thay đổi chúng bằng các hằng số hữu hạn, dương, nghiệm thường chỉ thay đổi hằng số hoặc số hạng bậc thấp, nên lớp `Θ` không đổi. Tuy nhiên, đây không phải quy tắc đúng cho mọi hệ thức truy hồi và mọi điều kiện đầu.

### 6.1. Trường hợp thường gặp: chi phí cơ sở dương và cố định

Với truy hồi chia để trị có hệ số dương, chẳng hạn:

\[
T(n)=2T(n/2)+n,
\]

và `T(1)=d` với `d>0` cố định, ta có `T(n)=n log₂ n+dn=Θ(n log n)`. Mọi giá trị `d` dương cố định đều cho cùng bậc tiệm cận.

Điều này giải thích vì sao trong nhiều bài phân tích, ta chỉ cần biết chi phí cơ sở là `Θ(1)` mà không cần giá trị chính xác.

### 6.2. Trường hợp suy biến: điều kiện đầu bằng không

Xét:

\[
T(n)=2T(n/2),\qquad T(1)=0.
\]

Khi đó mọi giá trị `T(n)` đều bằng `0`. Không thể kết luận `T(n)=Θ(n)` như khi `T(1)>0`. Trong mô hình đếm thời gian thực tế, một thuật toán thường có ít nhất chi phí điều khiển hoặc chi phí cơ sở dương; nhưng nếu công thức toán học cho phép chi phí bằng không, phải giải đúng truy hồi thay vì mặc định điều kiện cơ sở là dương.

### 6.3. Truy hồi tuyến tính có thể triệt tiêu nghiệm tăng nhanh

Với truy hồi tuyến tính, điều kiện đầu quyết định hệ số của từng nghiệm đặc trưng. Xét:

\[
X(n)=X(n-1)+X(n-2).
\]

Phương trình đặc trưng là:

\[
r^2-r-1=0,
\]

có hai nghiệm:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}=-\frac1\varphi.
\]

Nghiệm tổng quát có dạng:

\[
X(n)=A\varphi^n+B\psi^n.
\]

Với điều kiện Fibonacci `X(0)=0`, `X(1)=1`, hệ số `A` khác `0`, nên thành phần `\varphi^n` chi phối và `X(n)=Θ(\varphi^n)`. Nhưng nếu chọn `X(0)=1`, `X(1)=\psi`, ta có nghiệm `X(n)=\psi^n`; vì `|\psi|<1`, dãy giảm về `0` theo trị tuyệt đối. Cùng một quy tắc truy hồi nhưng điều kiện đầu khác nhau đã chọn những thành phần nghiệm khác nhau và tạo tốc độ tăng trưởng khác nhau.

Điều kiện đầu có giá trị âm hoặc không phản ánh chi phí thực tế có thể tạo ra sự triệt tiêu như vậy. Với truy hồi mô tả số phép toán, các chi phí thường không âm; do đó cần xét tính chất của bài toán trước khi áp dụng kết luận từ ví dụ truy hồi tổng quát.

## 7. Ngưỡng cơ sở và cách chia bài toán ảnh hưởng đến nghiệm

Một thuật toán có thể dùng nhiều ngưỡng cơ sở khác nhau. Ví dụ, thay vì đệ quy đến `n=1`, thuật toán dừng khi `n≤k` và dùng thuật toán trực tiếp để xử lý đoạn nhỏ.

Nếu `k` là hằng số độc lập với `n`, thay đổi `k` thường làm thay đổi:

- Số mức đệ quy.
- Số lượng bài toán con ở mức lá.
- Chi phí xử lý trực tiếp tại lá.
- Hằng số ẩn trong thời gian và bộ nhớ.

Với một thuật toán chia để trị có cấu trúc không đổi khi `n>k`, các thay đổi ngưỡng cố định thường không đổi bậc tiệm cận. Tuy nhiên, chúng có thể ảnh hưởng đáng kể đến hiệu năng thực tế và điểm chuyển giữa hai chiến lược xử lý.

Ví dụ, một thuật toán sắp xếp có thể dùng insertion sort cho các đoạn có kích thước không vượt quá `k`, rồi dùng merge sort cho đoạn lớn. Nếu `k` là hằng số, phần xử lý trực tiếp ở lá có chi phí bị chặn bởi hằng số trên mỗi lá; thời gian tổng thể vẫn có thể là `Θ(n log n)`. Việc chọn `k` hợp lý có thể giảm chi phí thực nghiệm dù không đổi lớp tiệm cận.

Nếu `k` phụ thuộc vào `n`, chẳng hạn `k=√n`, cấu trúc cây đệ quy và chi phí lá có thể thay đổi theo `n`. Khi đó phải lập lại hệ thức và phân tích, không được dùng kết luận dành cho ngưỡng cố định.

## 8. Từ mã đệ quy đến hệ thức thời gian

Khi chuyển một thuật toán đệ quy thành hệ thức truy hồi thời gian, cần xác định ba thành phần:

1. **Chi phí ngoài lời gọi con:** So sánh, chia dữ liệu, tạo chỉ số, kết hợp kết quả hoặc sao chép.
2. **Các lời gọi con:** Số lượng và kích thước của từng bài toán con.
3. **Điều kiện cơ sở:** Chi phí khi kích thước đạt ngưỡng dừng.

Ví dụ tìm kiếm nhị phân trên mảng đã sắp xếp có thể được mô tả bằng:

\[
T(n)=T(\lfloor n/2\rfloor)+c,\qquad n>1,
\]

với `T(1)=d` và `c,d` là các hằng số. Mỗi bước chỉ tạo một lời gọi trên khoảng một nửa kích thước và thực hiện một số thao tác hằng số. Độ sâu là `Θ(log n)`, nên:

\[
T(n)=\Theta(\log n).
\]

Giá trị `d` ảnh hưởng thời gian ở lá nhưng không đổi số mức chia đôi và không đổi bậc tăng trưởng.

### 8.1. Không được bỏ qua chi phí cơ sở khi cần nghiệm chính xác

Nếu chỉ cần bậc tiệm cận, ta thường viết `T(1)=Θ(1)`. Nhưng nếu cần nghiệm chính xác hoặc so sánh hằng số, phải giữ giá trị cơ sở cụ thể và chi phí ở từng bước. Chẳng hạn `T(n)=2T(n/2)+n` có nghiệm `n log₂ n+dn` với `T(1)=d`; nếu bỏ `d`, ta chỉ giữ được số hạng chi phối chứ không còn nghiệm chính xác.

### 8.2. Trường hợp cơ sở trong truy hồi nhiều biến

Một số thuật toán đệ quy có nhiều tham số, ví dụ `T(n,m)`. Khi đó, cơ sở có thể là `n=0`, `m=0` hoặc một miền biên như `n≤1` và `m≤1`. Cần chỉ rõ kết quả trên mọi phần biên mà công thức truy hồi có thể đi tới.

Ví dụ, bảng quy hoạch động hoặc truy hồi trên hai chuỗi thường có điều kiện:

\[
D(i,0)=i,\qquad D(0,j)=j.
\]

Hai biên này xác định kết quả khi một chuỗi rỗng. Nếu chỉ có một biên, các trạng thái trên biên còn lại có thể không được xác định, khiến truy hồi không đủ để tính các trạng thái bên trong.

## 9. Quan hệ giữa điều kiện cơ sở, tính đúng và tính kết thúc

Điều kiện cơ sở không chỉ phục vụ việc giải hệ thức. Nó là một phần của chứng minh thuật toán đệ quy.

### 9.1. Chứng minh tính đúng

Ta thường dùng quy nạp trên kích thước đầu vào:

- **Bước cơ sở:** Chứng minh thuật toán trả về kết quả đúng cho mọi đầu vào thuộc miền cơ sở.
- **Bước quy nạp:** Giả sử lời gọi trên các bài toán con nhỏ hơn trả kết quả đúng; chứng minh bước kết hợp tạo ra kết quả đúng cho bài toán hiện tại.

Nếu điều kiện cơ sở không bao phủ mọi trường hợp nhỏ nhất có thể xảy ra, chứng minh quy nạp có thể bị hở. Nếu kết quả cơ sở sai, bước quy nạp không thể sửa lỗi nền tảng đó.

### 9.2. Chứng minh kết thúc

Để chứng minh thuật toán dừng, cần chọn một thước đo như kích thước `n` và chứng minh mỗi lời gọi ngoài cơ sở làm thước đo giảm nghiêm ngặt trong tập có thứ tự tốt, chẳng hạn các số nguyên không âm.

Điều kiện cơ sở chỉ hữu ích nếu quá trình thu nhỏ có thể đạt đến nó. Một thuật toán kiểm tra `n=0` nhưng gọi lại với `n+1` sẽ không tiến gần cơ sở khi bắt đầu từ `n≥0`. Một thuật toán giảm `n` đi `1` nhưng cho phép `n` âm mà không có nhánh xử lý cũng không được bảo đảm dừng.

### 9.3. Tính đúng từng phần và đúng toàn phần

Chứng minh rằng nếu hàm trả về thì kết quả đúng là tính đúng từng phần. Để có tính đúng toàn phần, còn phải chứng minh hàm luôn kết thúc. Điều kiện cơ sở đúng và phép giảm hợp lệ hỗ trợ cả hai nghĩa vụ: cơ sở xử lý đúng trường hợp nhỏ nhất, còn thước đo giảm bảo đảm cuối cùng chạm cơ sở.

## 10. Những lỗi thường gặp

- **Chỉ viết truy hồi mà không nêu điều kiện đầu:** Có thể tồn tại nhiều nghiệm phù hợp với cùng công thức.
- **Thiếu số điều kiện cơ sở:** Truy hồi bậc `k` thường cần đủ `k` giá trị ban đầu.
- **Cơ sở không khớp miền đầu vào:** Một số đầu vào có thể không bao giờ đạt đến trường hợp dừng.
- **Cơ sở trả kết quả sai:** Thuật toán dừng nhưng vi phạm đặc tả.
- **Mặc định mọi giá trị cơ sở đều không ảnh hưởng nghiệm:** Điều này thường đúng về bậc với truy hồi chi phí chuẩn có điều kiện cơ sở dương cố định, nhưng không đúng với mọi truy hồi tuyến tính hoặc điều kiện đầu suy biến.
- **Dùng `Θ(1)` khi ngưỡng cơ sở phụ thuộc vào `n`:** Chi phí xử lý trực tiếp có thể tăng theo đầu vào.
- **Bỏ điều kiện cơ sở khi cần nghiệm chính xác:** Hằng số và số hạng bậc thấp có thể bị mất.
- **Nhầm tổng số lời gọi với độ sâu:** Điều kiện cơ sở xác định lá, còn cấu trúc phân nhánh xác định tổng số lá và độ sâu.
- **Dùng điều kiện cơ sở để thay cho chứng minh tiến triển:** Có nhánh dừng không đồng nghĩa mọi nhánh đều đến được nhánh dừng.

## 11. Quy trình thiết lập và kiểm tra hệ thức truy hồi

Khi phân tích một thuật toán đệ quy, hãy làm theo trình tự:

1. Xác định kích thước đầu vào và miền giá trị hợp lệ.
2. Viết điều kiện cơ sở và chi phí chính xác hoặc cận chi phí ở mỗi trường hợp cơ sở.
3. Mô tả phép thu nhỏ và xác định kích thước từng bài toán con.
4. Đếm số lời gọi con và chi phí thực hiện ngoài các lời gọi.
5. Viết hệ thức truy hồi chỉ trên miền kích thước mà bước đệ quy được dùng.
6. Kiểm tra mọi lời gọi con có tiến gần miền cơ sở và cuối cùng đạt miền đó không.
7. Giải hoặc chặn hệ thức, giữ điều kiện đầu nếu cần nghiệm chính xác.
8. Khi kết luận `O`, `Ω` hoặc `Θ`, nêu rõ giả định về chi phí cơ sở và trường hợp phân tích.

Một bản mô tả đầy đủ thường có dạng:

\[
\begin{cases}
T(n)=\text{chi phí trực tiếp}, & 0\le n\le n_0,\\
T(n)=\sum_{i=1}^{k}T(n_i)+f(n), & n>n_0,
\end{cases}
\]

trong đó `n_i<n` là kích thước các bài toán con, `f(n)` là chi phí ngoài lời gọi con và `n₀` là ngưỡng cơ sở cố định.

## 12. Kết luận

Hệ thức truy hồi mô tả quan hệ giữa các trường hợp có kích thước khác nhau, còn điều kiện cơ sở xác định những giá trị ban đầu cần thiết để chọn nghiệm cụ thể. Với nhiều truy hồi chi phí thường gặp, thay đổi một chi phí cơ sở dương cố định chỉ làm thay đổi hằng số hoặc số hạng bậc thấp, nên không đổi lớp `Θ`. Nhưng với truy hồi tổng quát, đặc biệt truy hồi tuyến tính có thể có triệt tiêu giữa các nghiệm đặc trưng, điều kiện đầu có thể làm thay đổi thành phần chi phối và tốc độ tăng trưởng.

Khi phân tích thuật toán, hãy nêu đủ miền cơ sở, số lượng điều kiện đầu và chi phí tại cơ sở; sau đó mô tả chính xác các lời gọi con và chi phí kết hợp. Cách làm này vừa giúp giải hệ thức đúng, vừa hỗ trợ chứng minh thuật toán trả kết quả đúng và kết thúc.
