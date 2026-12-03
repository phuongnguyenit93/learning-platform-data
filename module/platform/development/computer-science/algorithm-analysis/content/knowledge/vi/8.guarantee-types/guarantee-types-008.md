# Cận kỳ vọng khác với cận có xác suất cao

Khi phân tích một thuật toán ngẫu nhiên, ta thường gặp hai phát biểu:

- Thời gian chạy kỳ vọng là \(O(g(n))\).
- Thời gian chạy không vượt quá \(O(g(n))\) với xác suất cao.

Hai phát biểu đều dùng xác suất, nhưng chúng diễn tả những bảo đảm khác nhau. **Cận kỳ vọng** giới hạn giá trị trung bình của chi phí. **Cận có xác suất cao** giới hạn xác suất chi phí vượt một ngưỡng cụ thể. Một kỳ vọng nhỏ không tự động loại trừ những lần chạy rất tốn kém; ngược lại, một cận đúng với xác suất cao vẫn có thể bỏ sót những trường hợp hiếm nhưng có chi phí cực lớn.

Để đọc đúng kết quả phân tích, cần xác định biến ngẫu nhiên đang đo, nguồn tạo ra ngẫu nhiên, ngưỡng chi phí và xác suất thất bại. Bài học này xây dựng hai loại cận, chỉ ra quan hệ giữa chúng bằng bất đẳng thức Markov, rồi giải thích cách dùng cận đuôi và hợp các biến cố để đưa ra bảo đảm xác suất.

## 1. Mô hình hóa chi phí bằng biến ngẫu nhiên

Gọi \(A\) là một thuật toán và \(x\) là đầu vào có kích thước \(n\). Nếu thuật toán có lựa chọn ngẫu nhiên, chi phí có thể phụ thuộc vào kết quả ngẫu nhiên \(R\). Ta ký hiệu:

\[
X_{A,x}=C_A(x,R),
\]

trong đó \(X_{A,x}\) là biến ngẫu nhiên biểu diễn chi phí chạy thuật toán trên đầu vào \(x\). Chi phí có thể là thời gian, số phép so sánh, số phép toán, số lần truy cập bộ nhớ hoặc một tài nguyên khác.

Vì chi phí không âm, ta có:

\[
X_{A,x}\ge0.
\]

Phân phối của \(X_{A,x}\) mô tả những giá trị chi phí có thể xuất hiện và xác suất tương ứng. Hai cách tóm tắt phân phối thường gặp là:

- **Kỳ vọng** \(\mathbb{E}[X]\): mức chi phí trung bình theo phân phối.
- **Xác suất đuôi** \(\Pr[X>t]\): xác suất chi phí vượt ngưỡng \(t\).

Kỳ vọng là một con số; xác suất đuôi là một hàm theo ngưỡng. Chỉ biết kỳ vọng thường chưa mô tả đầy đủ phần đuôi của phân phối.

## 2. Cận kỳ vọng nói điều gì?

Ta nói chi phí có cận kỳ vọng \(O(g(n))\) nếu tồn tại hằng số \(C>0\) và \(n_0\) sao cho:

\[
\mathbb{E}[X_n]\le Cg(n)
\qquad\text{với mọi }n\ge n_0.
\]

Nếu thuật toán ngẫu nhiên phải có bảo đảm trên mọi đầu vào kích thước \(n\), phát biểu chặt chẽ thường là:

\[
\max_{|x|=n}
\mathbb{E}_{R}[C_A(x,R)]
=O(g(n)).
\]

Nghĩa là với từng đầu vào cố định, lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán; sau đó xét đầu vào có kỳ vọng lớn nhất.

Một phát biểu khác là kỳ vọng theo phân phối đầu vào \(D_n\):

\[
\mathbb{E}_{x\sim D_n}[C_A(x)]
=O(g(n)).
\]

Đây là phân tích trung bình theo dữ liệu. Nó phụ thuộc vào phân phối \(D_n\), và không nhất thiết bảo đảm cho mọi đầu vào riêng lẻ.

Vì vậy, khi đọc “thời gian kỳ vọng \(O(g(n))\)”, cần hỏi kỳ vọng được lấy theo:

- Các lựa chọn ngẫu nhiên bên trong thuật toán.
- Phân phối đầu vào.
- Cả đầu vào lẫn lựa chọn ngẫu nhiên.

Cận kỳ vọng hữu ích để dự báo chi phí trung bình qua nhiều lần chạy theo mô hình xác suất đã chọn. Nó không trực tiếp cho biết xác suất một lần chạy vượt một ngưỡng cụ thể.

## 3. Cận có xác suất cao nói điều gì?

Một phát biểu cận có xác suất cao (with high probability — w.h.p.) thường có dạng:

\[
\Pr[X_n\le Cg(n)]
\ge 1-\delta(n),
\]

trong đó \(C\) là hằng số và \(\delta(n)\) tiến về 0 khi \(n\) tăng.

Một quy ước phổ biến trong phân tích thuật toán là gọi một sự kiện xảy ra với xác suất cao nếu tồn tại \(c>0\) sao cho:

\[
\Pr[\text{sự kiện}]\ge1-\frac1{n^c}
\]

khi \(n\) đủ lớn. Một số tài liệu dùng mức mạnh hơn như \(1-\exp(-\Omega(n))\). Vì vậy, nên ghi rõ xác suất thất bại thay vì chỉ viết “với xác suất cao”.

Nếu phát biểu là:

\[
\Pr[X_n\le Cn\log n]\ge1-\frac1{n^3},
\]

thì với xác suất ít nhất \(1-1/n^3\), chi phí không vượt quá \(Cn\log n\). Vẫn có một xác suất nhỏ thuật toán vượt ngưỡng đó. Cận không nói rằng mọi lần chạy đều nằm dưới ngưỡng.

Cận xác suất cao thường hữu ích khi cần kiểm soát rủi ro của một lần chạy, đặt ngân sách tài nguyên hoặc chứng minh nhiều sự kiện cùng đúng đồng thời.

## 4. Quan hệ từ kỳ vọng đến xác suất: bất đẳng thức Markov

Với biến ngẫu nhiên không âm \(X\) và mọi \(t>0\), bất đẳng thức Markov cho:

\[
\Pr[X\ge t]\le\frac{\mathbb{E}[X]}{t}.
\]

Giả sử:

\[
\mathbb{E}[X_n]\le Cg(n).
\]

Chọn ngưỡng \(t=Cg(n)/\delta\), ta được:

\[
\begin{aligned}
\Pr\left[X_n\ge\frac{Cg(n)}{\delta}\right]
&\le
\frac{\mathbb{E}[X_n]}{Cg(n)/\delta}\\
&\le\delta.
\end{aligned}
\]

Tương đương:

\[
\boxed{
\Pr\left[X_n<\frac{Cg(n)}{\delta}\right]
\ge1-\delta.
}
\]

Như vậy, cận kỳ vọng có thể suy ra một cận xác suất, nhưng ngưỡng chi phí tăng thêm hệ số \(1/\delta\).

Ví dụ, nếu \(\mathbb{E}[X_n]\le 10n\), thì:

- Với xác suất ít nhất \(0{,}9\), \(X_n<100n\).
- Với xác suất ít nhất \(0{,}99\), \(X_n<1000n\).
- Với xác suất ít nhất \(1-1/n^2\), \(X_n<10n^3\).

Đây là hệ quả tổng quát, không cần giả định các lần chạy độc lập. Tuy nhiên, Markov thường không sắc: nếu biết thêm phương sai, tính độc lập hoặc cấu trúc của thuật toán, ta có thể chứng minh cận đuôi tốt hơn.

## 5. Vì sao kỳ vọng \(O(g(n))\) không bảo đảm cùng ngưỡng \(O(g(n))\) với xác suất cao?

Xét biến ngẫu nhiên:

\[
X_n=
\begin{cases}
n\log n,&\text{với xác suất }1/\log n,\\
0,&\text{với xác suất }1-1/\log n,
\end{cases}
\]

với \(n\) đủ lớn để \(\log n>0\). Khi đó:

\[
\mathbb{E}[X_n]
=\frac1{\log n}\cdot n\log n
=n.
\]

Do đó:

\[
\mathbb{E}[X_n]=O(n).
\]

Nhưng với mọi hằng số \(C>0\), khi \(n\) đủ lớn để \(\log n>C\):

\[
\Pr[X_n>Cn]=\frac1{\log n}.
\]

Xác suất vượt \(Cn\) chỉ giảm theo \(1/\log n\), không giảm theo \(1/n^c\) với bất kỳ \(c>0\) cố định. Vì vậy, từ kỳ vọng \(O(n)\) không thể kết luận rằng \(X_n=O(n)\) với xác suất cao theo quy ước đa thức.

Markov vẫn cho một bảo đảm, nhưng phải nâng ngưỡng lên \(Cn/\delta(n)\). Ví dụ để xác suất thất bại không quá \(1/n^2\), ngưỡng tổng quát có thể lên đến \(O(n^3)\).

Điều này minh họa sự khác biệt giữa “trung bình nhỏ” và “hầu hết lần chạy đều nằm trong một ngưỡng chặt”.

## 6. Chiều ngược lại cũng không tự động đúng

Một cận có xác suất cao ở ngưỡng \(g(n)\) chưa đủ để suy ra kỳ vọng \(O(g(n))\). Lý do là phần xác suất rất nhỏ bên ngoài ngưỡng có thể mang chi phí cực lớn.

Xét:

\[
X_n=
\begin{cases}
n,&\text{với xác suất }1-\frac1{n^2},\\
n^5,&\text{với xác suất }\frac1{n^2}.
\end{cases}
\]

Với xác suất \(1-1/n^2\), ta có \(X_n=n\). Do đó:

\[
\Pr[X_n\le n]=1-\frac1{n^2}.
\]

Đây là cận \(O(n)\) với xác suất cao. Nhưng kỳ vọng là:

\[
\begin{aligned}
\mathbb{E}[X_n]
&=n\left(1-\frac1{n^2}\right)
+n^5\frac1{n^2}\\
&=n-\frac1n+n^3\\
&=\Theta(n^3).
\end{aligned}
\]

Một xác suất thất bại nhỏ không đủ để kiểm soát kỳ vọng nếu chi phí khi thất bại quá lớn.

Muốn suy ra cận kỳ vọng từ cận xác suất cao, cần thêm thông tin về phần đuôi, chẳng hạn một cận trên tuyệt đối cho chi phí, hoặc một họ cận đuôi đủ mạnh để tổng hợp phần kỳ vọng ngoài ngưỡng.

## 7. Cận đuôi mô tả rủi ro chi tiết hơn

Thay vì chỉ biết kỳ vọng hoặc một ngưỡng xác suất duy nhất, ta có thể nghiên cứu hàm đuôi:

\[
\overline F_X(t)=\Pr[X>t].
\]

Hàm này cho biết xác suất chi phí vượt từng mức \(t\). Hai biến ngẫu nhiên có cùng kỳ vọng vẫn có thể có hàm đuôi rất khác nhau.

Ví dụ, một biến có chi phí gần như ổn định quanh \(n\), còn biến khác thường bằng 0 nhưng thỉnh thoảng tăng rất lớn. Cả hai có thể có cùng kỳ vọng, nhưng mức rủi ro cho một lần chạy khác nhau đáng kể.

Một cận đuôi có dạng:

\[
\Pr[X_n>\mu(n)+t]\le q(n,t).
\]

Nếu \(q(n,t)\) giảm nhanh theo \(t\), ta có thể chọn ngưỡng sao cho xác suất vượt ngưỡng rất nhỏ. Cận đuôi vì thế hữu ích khi phân tích độ ổn định, độ trễ đuôi (tail latency) và xác suất vượt ngân sách.

## 8. Các bất đẳng thức thường dùng để chứng minh cận xác suất

Markov là công cụ cơ bản, nhưng không phải công cụ duy nhất.

### Markov

Với \(X\ge0\):

\[
\Pr[X\ge t]\le\frac{\mathbb{E}[X]}{t}.
\]

Chỉ cần biết kỳ vọng hữu hạn. Cận tổng quát nhưng thường lỏng.

### Chebyshev

Nếu \(X\) có kỳ vọng \(\mu\) và phương sai hữu hạn \(\sigma^2\), thì:

\[
\Pr[|X-\mu|\ge t]
\le\frac{\sigma^2}{t^2}.
\]

Chebyshev dùng thêm thông tin phương sai để kiểm soát độ lệch khỏi kỳ vọng. Nó không yêu cầu phân phối chuẩn hoặc các biến thành phần độc lập.

### Chernoff

Với tổng các biến Bernoulli độc lập \(X=\sum_i X_i\), kỳ vọng \(\mu=\mathbb{E}[X]\), một dạng cận Chernoff là:

\[
\Pr[X\ge(1+\varepsilon)\mu]
\le
\left(
\frac{e^\varepsilon}
{(1+\varepsilon)^{1+\varepsilon}}
\right)^\mu
\]

với \(\varepsilon>0\).

Cận này giảm theo hàm mũ của \(\mu\) khi \(\varepsilon\) cố định. Nó mạnh hơn Markov trong nhiều bài toán đếm độc lập, nhưng cần thỏa giả định về các biến thành phần. Không được áp dụng Chernoff cho mọi biến ngẫu nhiên chỉ vì tổng có dạng phép cộng.

## 9. Ví dụ: tổng nhiều quyết định ngẫu nhiên

Giả sử một thuật toán thực hiện \(n\) bước. Mỗi bước luôn tốn một đơn vị công việc và có thêm một đơn vị nếu một phép thử Bernoulli độc lập thành công với xác suất \(1/2\).

Gọi \(X_i\) là biến chỉ báo cho phép thử ở bước \(i\):

\[
X_i=
\begin{cases}
1,&\text{nếu phép thử thành công},\\
0,&\text{nếu thất bại}.
\end{cases}
\]

Tổng chi phí:

\[
T_n=n+\sum_{i=1}^{n}X_i.
\]

Vì \(\mathbb{E}[X_i]=1/2\), tuyến tính kỳ vọng cho:

\[
\mathbb{E}[T_n]
=n+\frac n2
=\frac{3n}{2}
=\Theta(n).
\]

Để có cận xác suất cao, đặt \(Y_n=\sum_i X_i\), có kỳ vọng \(\mu=n/2\). Bất đẳng thức Chernoff cho mọi \(\varepsilon>0\):

\[
\Pr[Y_n\ge(1+\varepsilon)n/2]
\le
\left(
\frac{e^\varepsilon}
{(1+\varepsilon)^{1+\varepsilon}}
\right)^{n/2}.
\]

Với \(\varepsilon\) cố định, vế phải giảm theo \(\exp(-\Omega(n))\). Vì vậy, tổng chi phí \(T_n\) không vượt quá một hằng số nhân \(n\) với xác suất ít nhất \(1-\exp(-\Omega(n))\).

Trong ví dụ này, tính độc lập của các phép thử cho phép dùng Chernoff để có cận mạnh. Nếu chỉ biết \(\mathbb{E}[T_n]=\Theta(n)\) mà không biết cấu trúc các biến thành phần, ta không thể tự động đưa ra cận đuôi mạnh tương tự.

## 10. Xác suất thất bại khi kết hợp nhiều sự kiện

Một thuật toán có thể cần nhiều bảo đảm cùng đúng: nhiều truy vấn, nhiều bước ngẫu nhiên hoặc nhiều thành phần của hệ thống. Nếu mỗi sự kiện \(A_i\) có xác suất thất bại không quá \(\delta_i\), bất đẳng thức hợp (union bound) cho:

\[
\Pr\left[\bigcup_{i=1}^{m}A_i\right]
\le\sum_{i=1}^{m}\Pr[A_i]
\le\sum_{i=1}^{m}\delta_i.
\]

Không cần giả định các sự kiện độc lập.

Nếu có \(m\) sự kiện và muốn xác suất bất kỳ sự kiện nào thất bại không quá \(\delta\), có thể phân bổ ngân sách:

\[
\delta_i=\frac{\delta}{m}.
\]

Khi đó:

\[
\Pr[\text{ít nhất một sự kiện thất bại}]
\le\delta.
\]

Ví dụ, nếu một hệ thống thực hiện \(m\) truy vấn và mỗi truy vấn có xác suất vượt ngân sách không quá \(\delta/m\), union bound bảo đảm xác suất có ít nhất một truy vấn vượt ngân sách không quá \(\delta\).

Cách phân bổ đều là đơn giản, nhưng không bắt buộc. Nếu các sự kiện có mức rủi ro khác nhau, có thể chọn các \(\delta_i\) khác nhau miễn tổng không vượt ngân sách xác suất cho phép.

## 11. Kỳ vọng trên đầu vào khác với xác suất theo lựa chọn ngẫu nhiên

Có hai nguồn ngẫu nhiên thường xuất hiện trong phân tích thuật toán:

**Đầu vào ngẫu nhiên:** thuật toán có thể xác định, nhưng đầu vào được lấy theo một phân phối \(D_n\). Khi đó, chi phí là biến ngẫu nhiên theo \(x\sim D_n\).

**Thuật toán ngẫu nhiên:** đầu vào \(x\) được cố định, nhưng thuật toán dùng các bit ngẫu nhiên \(R\). Khi đó, chi phí là biến ngẫu nhiên theo \(R\).

Hai câu hỏi khác nhau:

\[
\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

là chi phí trung bình theo phân phối đầu vào, còn:

\[
\mathbb{E}_{R}[C_A(x,R)]
\]

là chi phí kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán trên đầu vào cố định.

Một bảo đảm xác suất cao cũng cần nêu rõ xác suất lấy theo nguồn nào. Chẳng hạn:

\[
\Pr_R[C_A(x,R)\le Cg(n)]\ge1-\delta(n)
\]

có thể là bảo đảm cho từng đầu vào cố định \(x\). Nếu chỉ có:

\[
\Pr_{x\sim D_n}[C_A(x)\le Cg(n)]\ge1-\delta(n),
\]

thì bảo đảm chỉ đúng theo phân phối đầu vào đã chọn, không nhất thiết cho mọi đầu vào.

Đối với thuật toán ngẫu nhiên, nên ghi rõ liệu cận áp dụng cho mọi đầu vào cố định hay chỉ trung bình trên phân phối đầu vào.

## 12. Phân biệt rủi ro thời gian với xác suất sai kết quả

Một thuật toán ngẫu nhiên có thể có hai loại bảo đảm xác suất riêng:

- **Bảo đảm hiệu năng:** xác suất thời gian chạy hoặc số phép toán vượt ngưỡng.
- **Bảo đảm tính đúng:** xác suất thuật toán trả về kết quả sai.

Hai xác suất này không đồng nghĩa. Một thuật toán có thể luôn trả lời đúng nhưng thời gian chạy biến động (ví dụ thuật toán kiểu Las Vegas). Một thuật toán khác có thể có thời gian chạy được chặn chặt nhưng có xác suất nhỏ trả lời sai (ví dụ thuật toán kiểu Monte Carlo).

Khi trình bày kết quả, cần ghi rõ biến cố đang xét. Ví dụ:

\[
\Pr[T(n)\le Cn\log n]\ge1-\delta(n)
\]

là bảo đảm thời gian. Còn:

\[
\Pr[\text{đầu ra sai}]\le\delta(n)
\]

là bảo đảm độ chính xác. Không được dùng một phát biểu để thay thế cho phát biểu còn lại.

## 13. Cách đọc và xây dựng một bảo đảm xác suất

Khi đọc một kết luận như “thuật toán chạy \(O(n\log n)\) với xác suất cao”, hãy kiểm tra:

1. **Biến ngẫu nhiên:** đang đo thời gian, số phép so sánh, bộ nhớ hay số lỗi?
2. **Nguồn ngẫu nhiên:** lựa chọn nội bộ, đầu vào theo phân phối hay cả hai?
3. **Ngưỡng chi phí:** có hằng số \(C\) cụ thể trong \(Cg(n)\) không?
4. **Xác suất thất bại:** là \(1/n\), \(1/n^3\), \(\exp(-cn)\) hay một mức cố định?
5. **Phạm vi đầu vào:** bảo đảm cho mọi đầu vào kích thước \(n\) hay trung bình theo một phân phối?
6. **Giả định phụ:** có cần độc lập, phương sai hữu hạn hoặc điều kiện về phân phối không?
7. **Loại bảo đảm:** là cận kỳ vọng, cận xác suất cao hay xác suất trả lời sai?

Một phát biểu đủ rõ có thể viết:

> Với mọi đầu vào cố định kích thước \(n\), xác suất theo các lựa chọn ngẫu nhiên của thuật toán để số phép so sánh không vượt quá \(C n\log n\) ít nhất là \(1-1/n^2\), khi \(n\) đủ lớn.

Cách viết này cho biết tài nguyên được đo, nguồn xác suất, ngưỡng và mức thất bại.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Kỳ vọng \(O(g(n))\) nghĩa là hầu hết lần chạy đều có chi phí \(O(g(n))\). | Kỳ vọng có thể bị ảnh hưởng bởi một số lần chạy rất lớn; cần cận đuôi để kiểm soát xác suất vượt ngưỡng. |
| Cận xác suất cao \(O(g(n))\) luôn kéo theo kỳ vọng \(O(g(n))\). | Phần xác suất nhỏ ngoài ngưỡng có thể có chi phí rất lớn và làm kỳ vọng tăng mạnh. |
| Markov cho cùng ngưỡng \(g(n)\) với xác suất tùy ý gần 1. | Muốn xác suất thất bại \(\delta\), ngưỡng tổng quát tăng thành \(O(g(n)/\delta)\). |
| Xác suất cao luôn có nghĩa xác suất 99%. | Trong phân tích tiệm cận, thường cần xác suất tiến đến 1 theo tốc độ được nêu rõ, chẳng hạn \(1-1/n^c\). |
| Kỳ vọng trung bình theo dữ liệu giống kỳ vọng theo bit ngẫu nhiên. | Hai phép lấy kỳ vọng theo hai nguồn ngẫu nhiên khác nhau. |
| Chernoff áp dụng cho mọi tổng biến ngẫu nhiên. | Cần điều kiện thích hợp, thường là các biến Bernoulli độc lập hoặc giả định tương đương được định lý cho phép. |
| Xác suất chạy chậm là xác suất trả lời sai. | Đây là hai biến cố khác nhau và cần hai phân tích riêng. |
| Các xác suất thất bại của nhiều bước có thể bỏ qua khi ghép lại. | Phải cộng ngân sách thất bại, chẳng hạn bằng union bound. |

Cận kỳ vọng mô tả mức chi phí trung bình; cận có xác suất cao mô tả mức chi phí mà một lần chạy thường không vượt qua, cùng xác suất thất bại cụ thể. Markov nối hai loại cận nhưng thường phải tăng ngưỡng theo \(1/\delta\). Muốn có bảo đảm xác suất mạnh ở cùng bậc chi phí, cần thêm cấu trúc phân phối hoặc công cụ như Chebyshev, Chernoff và union bound. Khi báo cáo độ phức tạp của thuật toán ngẫu nhiên, hãy nêu rõ biến ngẫu nhiên, nguồn ngẫu nhiên, ngưỡng chi phí và xác suất thất bại để người đọc hiểu đúng mức bảo đảm.
