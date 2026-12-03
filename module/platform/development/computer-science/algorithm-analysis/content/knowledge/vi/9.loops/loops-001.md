# Đếm số lần thực hiện từ phạm vi chỉ số

Để phân tích thời gian chạy của vòng lặp, trước hết cần xác định chính xác thân vòng lặp được thực hiện bao nhiêu lần. Số lượt này phụ thuộc vào giá trị khởi tạo của chỉ số, cận dừng, bước nhảy và việc điều kiện có bao gồm điểm cuối hay không. Chỉ khác một ký tự giữa toán tử nhỏ hơn và nhỏ hơn hoặc bằng cũng có thể làm số lượt thay đổi một đơn vị.

Khi vòng lặp lồng nhau, số lượt của vòng trong có thể phụ thuộc vào chỉ số vòng ngoài. Khi đó, không thể luôn lấy số lượt của các vòng nhân với nhau; cần cộng số lượt bên trong theo từng giá trị của chỉ số ngoài. Đếm chính xác giúp lập hàm chi phí trước khi rút gọn về ký pháp tiệm cận.

## 1. Phân biệt số lượt lặp và số lần kiểm tra điều kiện

Một vòng lặp thường có ba hoạt động:

1. Khởi tạo chỉ số.
2. Kiểm tra điều kiện để quyết định có vào thân vòng lặp hay không.
3. Thực hiện thân vòng lặp và cập nhật chỉ số.

Khi nói **số lượt lặp**, ta thường đếm số lần chương trình đi vào thân vòng lặp. Số lần kiểm tra điều kiện có thể nhiều hơn một. Nếu vòng lặp kết thúc tự nhiên bằng một lần kiểm tra sai cuối cùng, điều kiện thường được kiểm tra \(N+1\) lần khi thân đã chạy \(N\) lần.

Ví dụ:

    for (int i = 0; i < 5; i++) {
        process(i);
    }

Thân vòng lặp chạy với các giá trị \(i=0,1,2,3,4\), tức 5 lượt. Điều kiện nhỏ hơn 5 được kiểm tra 6 lần: 5 lần đúng và một lần sai khi \(i=5\). Nếu chỉ đếm số lần gọi process, kết quả là 5; nếu đếm cả lần kiểm tra cuối, kết quả là 6.

Trong phân tích tiệm cận, chênh lệch một lần kiểm tra không làm thay đổi bậc tăng trưởng, nhưng việc phân biệt hai đại lượng giúp tránh sai khi cần đếm chính xác.

## 2. Vòng lặp tăng với bước nhảy cố định

Xét vòng lặp có dạng:

    for (i = L; i <= U; i += s)
        body();

Trong đó \(L,U,s\) là số nguyên và \(s>0\). Các giá trị của chỉ số là:

\[
L,\ L+s,\ L+2s,\ \ldots
\]

Giá trị ở lượt thứ \(k\), bắt đầu đếm từ \(k=0\), là:

\[
i_k=L+ks.
\]

Nếu \(L\le U\), vòng lặp tiếp tục khi \(L+ks\le U\), và số nguyên \(k\) lớn nhất thỏa điều kiện là:

\[
k_{\max}=\left\lfloor\frac{U-L}{s}\right\rfloor.
\]

Vì \(k\) chạy từ 0 đến \(k_{\max}\), số lượt thân vòng lặp là:

\[
\boxed{
N=\max\left(0,\left\lfloor\frac{U-L}{s}\right\rfloor+1\right).
}
\]

Phép lấy \(\max(0,\cdot)\) xử lý trường hợp phạm vi rỗng, chẳng hạn \(L>U\).

### Ví dụ

    for (int i = 2; i <= 14; i += 3)
        process(i);

Chỉ số nhận các giá trị:

\[
2,\ 5,\ 8,\ 11,\ 14.
\]

Do đó:

\[
N=\left\lfloor\frac{14-2}{3}\right\rfloor+1
=4+1=5.
\]

Nếu đổi cận thành i nhỏ hơn 14, các giá trị là \(2,5,8,11\), nên chỉ có 4 lượt.

## 3. Cận đóng và cận mở

Với bước nhảy nguyên dương \(s\), có hai dạng thường gặp:

**Cận đóng:**

    for (i = L; i <= U; i += s)
        body();

Số lượt:

\[
N=\max\left(0,\left\lfloor\frac{U-L}{s}\right\rfloor+1\right).
\]

**Cận mở:**

    for (i = L; i < U; i += s)
        body();

Vì \(i\) chỉ nhận giá trị nguyên, số lượt là:

\[
N=\max\left(0,\left\lceil\frac{U-L}{s}\right\rceil\right).
\]

Nếu \(L,U\) là số nguyên và \(L<U\), có thể viết tương đương:

\[
N=\left\lfloor\frac{U-L-1}{s}\right\rfloor+1.
\]

Ví dụ với \(L=1\), \(U=10\), \(s=3\):

- Điều kiện i nhỏ hơn hoặc bằng 10: các giá trị 1, 4, 7, 10 — 4 lượt.
- Điều kiện i nhỏ hơn 10: các giá trị 1, 4, 7 — 3 lượt.

Điểm cần nhớ là cận trên chỉ được tính vào dãy nếu điều kiện cho phép và bước nhảy thực sự đi qua đúng giá trị đó.

## 4. Vòng lặp giảm với bước nhảy cố định

Với vòng lặp giảm:

    for (i = L; i >= U; i -= d)
        body();

trong đó \(d>0\), các giá trị chỉ số là:

\[
L,\ L-d,\ L-2d,\ \ldots
\]

Số lượt với điều kiện cận đóng i lớn hơn hoặc bằng U là:

\[
\boxed{
N=\max\left(0,\left\lfloor\frac{L-U}{d}\right\rfloor+1\right).
}
\]

Nếu điều kiện là i lớn hơn U, số lượt là:

\[
N=\max\left(0,\left\lceil\frac{L-U}{d}\right\rceil\right).
\]

Ví dụ:

    for (int i = 10; i >= 1; i -= 3)
        process(i);

Chỉ số nhận các giá trị \(10,7,4,1\), nên:

\[
N=\left\lfloor\frac{10-1}{3}\right\rfloor+1
=3+1=4.
\]

Nếu điều kiện đổi thành i lớn hơn 1, vòng lặp chỉ chạy ở \(10,7,4\), tức 3 lượt.

## 5. Quy tắc chung cho phạm vi nửa mở

Nhiều ngôn ngữ và thư viện dùng phạm vi nửa mở: bắt đầu được lấy, điểm dừng không được lấy. Python range(start, stop, step) là ví dụ.

Nếu step dương, các giá trị bắt đầu từ start và nhỏ hơn stop. Số lượt là:

\[
N=
\max\left(0,
\left\lceil\frac{\text{stop}-\text{start}}{\text{step}}\right\rceil
\right).
\]

Nếu step âm, các giá trị bắt đầu từ start và lớn hơn stop. Số lượt là:

\[
N=
\max\left(0,
\left\lceil\frac{\text{start}-\text{stop}}{-\text{step}}\right\rceil
\right).
\]

Ví dụ:

    list(range(2, 11, 3))   # [2, 5, 8]
    list(range(10, 1, -3)) # [10, 7, 4]

Cả hai trường hợp đều có 3 lượt. Nếu step bằng 0, phạm vi không xác định và Python phát sinh lỗi; trong một vòng lặp tự viết, cập nhật chỉ số không đổi có thể khiến vòng lặp chạy vô hạn nếu điều kiện vẫn đúng.

## 6. Từ số lượt đến thời gian chạy

Nếu thân vòng lặp thực hiện một lượng công việc có chi phí hằng số \(c\), tổng chi phí của vòng lặp là:

\[
T(n)=cN+c_0,
\]

trong đó \(c_0\) là chi phí khởi tạo và phần điều khiển cố định. Nếu \(N\) tăng theo \(n\), ta rút gọn theo bậc tăng trưởng của \(N\).

Ví dụ:

    for (int i = 0; i < n; i++)
        process(i);

Có \(N=n\) lượt, mỗi lượt tốn \(\Theta(1)\), nên:

\[
T(n)\in\Theta(n).
\]

Nếu chỉ số tăng 2 đơn vị:

    for (int i = 0; i < n; i += 2)
        process(i);

số lượt là \(\lceil n/2\rceil\), vẫn thuộc \(\Theta(n)\). Bước nhảy làm thay đổi hệ số nhưng không đổi bậc tiệm cận.

## 7. Đếm vòng lặp lồng nhau có phạm vi độc lập

Nếu vòng trong chạy cùng một số lượt với mọi giá trị của chỉ số vòng ngoài, tổng số lần thực hiện thân trong cùng bằng tích số lượt của các vòng.

    for (int i = 0; i < n; i++)
        for (int j = 0; j < m; j++)
            process(i, j);

Vòng ngoài chạy \(n\) lượt; với mỗi lượt ngoài, vòng trong chạy \(m\) lượt. Tổng số lần gọi process là:

\[
N_{\mathrm{total}}=n\cdot m.
\]

Nếu \(n=m\), số lượt là \(n^2\) và thời gian là \(\Theta(n^2)\). Nếu \(n,m\) là hai kích thước độc lập, nên giữ kết quả \(\Theta(nm)\) thay vì tự thay cả hai bằng một biến.

## 8. Đếm vòng lặp lồng nhau có phạm vi phụ thuộc

Khi cận vòng trong phụ thuộc chỉ số vòng ngoài, cần cộng số lượt của vòng trong qua từng lượt ngoài.

Xét:

    for (int i = 1; i <= n; i++)
        for (int j = 1; j <= i; j++)
            process(i, j);

Với một giá trị \(i\), vòng trong chạy \(i\) lượt. Tổng số lượt là:

\[
\begin{aligned}
N_{\mathrm{total}}
&=\sum_{i=1}^{n}i\\
&=1+2+\cdots+n\\
&=\frac{n(n+1)}{2}.
\end{aligned}
\]

Vì vậy:

\[
T(n)\in\Theta(n^2).
\]

Một biến thể khác:

    for (int i = 1; i <= n; i++)
        for (int j = i; j <= n; j++)
            process(i, j);

Với mỗi \(i\), vòng trong chạy \(n-i+1\) lượt. Tổng:

\[
\begin{aligned}
N_{\mathrm{total}}
&=\sum_{i=1}^{n}(n-i+1)\\
&=n+(n-1)+\cdots+1\\
&=\frac{n(n+1)}2.
\end{aligned}
\]

Hai đoạn mã có hướng duyệt khác nhau nhưng cùng số cặp chỉ số và cùng số lượt tổng cộng.

## 9. Phạm vi phụ thuộc theo một biểu thức khác

Không phải mọi tổng lồng nhau đều là cấp số cộng. Hãy viết số lượt vòng trong dưới dạng hàm của chỉ số ngoài trước, rồi lập tổng.

Ví dụ:

    for (int i = 1; i <= n; i++)
        for (int j = 1; j <= 2 * i; j++)
            process(i, j);

Vòng trong chạy \(2i\) lượt ở lượt ngoài thứ \(i\). Do đó:

\[
N_{\mathrm{total}}
=\sum_{i=1}^{n}2i
=n(n+1)
\in\Theta(n^2).
\]

Nếu cận trong là \(i^2\):

    for (int i = 1; i <= n; i++)
        for (int j = 1; j <= i * i; j++)
            process(i, j);

thì:

\[
N_{\mathrm{total}}
=\sum_{i=1}^{n}i^2
=\frac{n(n+1)(2n+1)}6
\in\Theta(n^3).
\]

Như vậy, bậc tăng trưởng của vòng lặp lồng nhau phụ thuộc vào hàm mô tả số lượt vòng trong, chứ không chỉ phụ thuộc số tầng vòng lặp.

## 10. Vòng lặp tăng theo cấp số nhân

Một số vòng lặp không tăng chỉ số bằng cách cộng một hằng số mà nhân chỉ số với một hệ số:

    for (int i = 1; i < n; i *= 2)
        process(i);

Các giá trị được xử lý là:

\[
1,\ 2,\ 4,\ 8,\ \ldots,\ 2^k<n.
\]

Điều kiện dừng đầu tiên xảy ra khi \(2^k\ge n\). Vì thế số lượt là:

\[
N=\lceil\log_2 n\rceil
\qquad(n>1).
\]

Nếu điều kiện là i nhỏ hơn hoặc bằng n, số lượt trở thành:

\[
N=\lfloor\log_2 n\rfloor+1.
\]

Cả hai đều thuộc \(\Theta(\log n)\). Với vòng lặp giảm một nửa:

    for (int i = n; i > 0; i /= 2)
        process(i);

chỉ số lần lượt xấp xỉ \(n,n/2,n/4,\ldots\), nên số lượt cũng là \(\Theta(\log n)\). Cần xác định chính xác điều kiện và cách làm tròn nếu muốn đếm số lượt cụ thể.

## 11. Khi nào công thức phạm vi không còn đủ?

Các công thức trên giả sử chỉ số thay đổi đều theo bước nhảy đã cho và vòng lặp kết thúc tự nhiên. Một số cấu trúc làm số lượt thực tế khác đi:

- **break:** dừng vòng lặp sớm; số lượt thực tế phụ thuộc thời điểm điều kiện dừng được kích hoạt.
- **return:** thoát khỏi hàm, nên có thể kết thúc cả các vòng lặp bên ngoài.
- **continue:** bỏ qua phần còn lại của thân hiện tại nhưng vẫn chuyển sang lượt tiếp theo; số lượt vào thân không đổi.
- **Cập nhật phụ thuộc dữ liệu:** nếu bước nhảy thay đổi theo nội dung đầu vào, cần mô hình hóa chuỗi giá trị chỉ số thực tế.
- **Điều kiện phức hợp:** nếu điều kiện có nhiều biểu thức, số lần đánh giá từng biểu thức có thể khác nhau do đánh giá ngắn mạch.
- **Tràn số nguyên:** phép cộng hoặc nhân chỉ số có thể tràn và làm vòng lặp hoạt động khác với mô hình số nguyên toán học.

Ví dụ, vòng lặp tìm kiếm có break khi tìm thấy phần tử có số lượt tốt nhất nhỏ hơn số lượt xấu nhất. Khi phân tích, có thể dùng phạm vi chỉ số để tìm cận trên, sau đó xét vị trí xuất hiện của phần tử để tính số lượt cụ thể.

## 12. Quy trình đếm số lần thực hiện

Với một đoạn mã có vòng lặp, hãy làm theo trình tự:

1. Xác định giá trị khởi tạo của từng chỉ số.
2. Xác định điều kiện tiếp tục, chú ý các toán tử nhỏ hơn, nhỏ hơn hoặc bằng, lớn hơn hay lớn hơn hoặc bằng.
3. Xác định bước cập nhật và hướng tăng hoặc giảm.
4. Viết dãy giá trị chỉ số ở một vài lượt đầu để kiểm tra cách hiểu.
5. Giải bất đẳng thức điều kiện theo số thứ tự lượt \(k\).
6. Tính số lượt thân vòng lặp, xử lý riêng phạm vi rỗng.
7. Với vòng lặp lồng nhau, viết số lượt vòng trong theo chỉ số ngoài rồi lấy tổng.
8. Nhân số lượt với chi phí mỗi lượt; cộng chi phí điều khiển nếu cần đếm chính xác.
9. Rút gọn biểu thức để kết luận \(O\), \(\Omega\) hoặc \(\Theta\).

Ví dụ tổng hợp:

    for (int i = 2; i <= n; i += 2)
        for (int j = 0; j < i; j++)
            process(i, j);

Vòng ngoài nhận các giá trị \(2,4,6,\ldots,2\lfloor n/2\rfloor\). Đặt \(r=\lfloor n/2\rfloor\), tổng số lượt của vòng trong là:

\[
N_{\mathrm{total}}
=2+4+\cdots+2r
=2\frac{r(r+1)}2
=r(r+1).
\]

Vì \(r=\Theta(n)\), tổng số lượt là \(\Theta(n^2)\).

## 13. Những lỗi thường gặp

- **Đếm cả hai đầu mút khi điều kiện dùng cận mở:** cận mở không bao gồm giá trị bằng cận dừng.
- **Quên cộng 1 với cận đóng:** từ \(L\) đến \(U\) theo bước 1 có \(U-L+1\) giá trị, không phải \(U-L\).
- **Bỏ qua bước nhảy:** vòng lặp tăng 3 đơn vị không có số lượt giống vòng lặp tăng 1 đơn vị.
- **Nhầm số lượt thân với số lần kiểm tra điều kiện:** kết thúc tự nhiên thường có thêm một lần kiểm tra sai.
- **Nhân số lượt của vòng lặp phụ thuộc:** cần cộng số lượt vòng trong qua từng giá trị của vòng ngoài.
- **Bỏ qua phạm vi rỗng:** nếu điều kiện ban đầu sai, thân vòng lặp chạy 0 lượt.
- **Áp dụng công thức số học cho cập nhật phi tuyến:** tăng gấp đôi hoặc giảm một nửa cần giải bất đẳng thức logarit.
- **Không xét break hoặc return:** phạm vi chỉ số có thể chỉ cho cận trên, không phải số lượt thực tế.
- **Không xác định biến kích thước:** với hai cận độc lập \(n,m\), kết quả có thể là \(\Theta(nm)\), không nhất thiết là \(\Theta(n^2)\).

Đếm lượt từ phạm vi chỉ số là bước đầu để phân tích vòng lặp. Khi viết được dãy chỉ số, giải đúng điều kiện dừng và cộng chính xác các lượt trong vòng lặp phụ thuộc, ta có thể chuyển đoạn mã thành một tổng chi phí rõ ràng và suy ra tốc độ tăng trưởng của thuật toán.
