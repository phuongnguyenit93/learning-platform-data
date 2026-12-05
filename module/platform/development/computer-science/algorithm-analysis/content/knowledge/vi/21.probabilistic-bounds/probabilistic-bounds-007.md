# Chặn thời gian cho một thao tác khác với cho toàn bộ chuỗi

Trong phân tích thuật toán ngẫu nhiên, một thao tác riêng lẻ có thể chạy nhanh với xác suất rất cao, nhưng điều đó chưa đủ để kết luận mọi thao tác trong một chuỗi đều chạy nhanh với cùng xác suất. Khi số thao tác tăng, cơ hội xuất hiện ít nhất một trường hợp hiếm cũng tăng. Vì vậy, phải phân biệt **cận xác suất cho một thao tác** với **bảo đảm xác suất đồng thời cho toàn bộ chuỗi**.

Giả sử thao tác thứ \(i\) có chi phí ngẫu nhiên \(C_i\). Nếu:

\[
\Pr(C_i>b_i)\leq\delta_i,
\]

thì thao tác \(i\) vượt ngưỡng \(b_i\) với xác suất không quá \(\delta_i\). Với chuỗi \(m\) thao tác, bất đẳng thức hợp (union bound) cho:

\[
\boxed{
\Pr(\exists i\leq m:C_i>b_i)
\leq\sum_{i=1}^{m}\delta_i.
}
\]

Do đó, muốn bảo đảm mọi thao tác đều nằm trong ngưỡng với xác suất ít nhất \(1-\delta\), cần phân bổ ngân sách lỗi sao cho tổng các \(\delta_i\) không vượt \(\delta\). Nếu dùng cùng một ngân sách cho mọi thao tác, lựa chọn đơn giản là \(\delta_i=\delta/m\).

Phân tích tổng thời gian còn có một khía cạnh khác: kỳ vọng của tổng bằng tổng các kỳ vọng mà không cần giả định độc lập. Nhưng để có cận tập trung mạnh cho tổng, thường cần thêm thông tin về tính độc lập, giới hạn hoặc cấu trúc phụ thuộc. Bài học này trình bày cách tách các mức bảo đảm, cộng xác suất lỗi đúng cách và áp dụng chúng cho chuỗi thao tác cố định, thích nghi hoặc có số bước ngẫu nhiên.

Bài học thuộc chương **Cận xác suất** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Trọng tâm ở đây là sự khác nhau giữa một phát biểu xác suất cục bộ và một bảo đảm toàn cục cho cả chuỗi thực thi.

## 1. Mô hình chi phí của một chuỗi thao tác

Xét thuật toán thực hiện tối đa \(m\) thao tác:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Gọi \(C_i\) là chi phí thực tế của thao tác thứ \(i\). Chi phí có thể đo bằng:

- Số phép so sánh hoặc phép gán.
- Số lần truy cập cấu trúc dữ liệu.
- Số bước xử lý CPU.
- Số lần đọc/ghi khối dữ liệu.
- Thời gian chạy trong một mô hình thực nghiệm.

Tổng chi phí của chuỗi là:

\[
T_m=\sum_{i=1}^{m}C_i.
\]

Chi phí lớn nhất của một thao tác trong chuỗi là:

\[
M_m=\max_{1\leq i\leq m}C_i.
\]

Hai đại lượng trả lời hai câu hỏi khác nhau:

- \(M_m\) cho biết thao tác đắt nhất trong chuỗi.
- \(T_m\) cho biết toàn bộ chuỗi đã tiêu tốn bao nhiêu công việc.

Nếu mỗi thao tác đều có chi phí không vượt quá \(b\), thì:

\[
T_m\leq mb.
\]

Nhưng nếu chỉ biết chi phí kỳ vọng của mỗi thao tác, không thể tự động suy ra một cận chắc chắn cho từng lần chạy. Cần dùng công cụ xác suất phù hợp.

## 2. Cận cho một thao tác

Một phát biểu xác suất cho một thao tác có dạng:

\[
\Pr(C_i\leq b_i)\geq1-\delta_i.
\]

Tương đương:

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

Ở đây:

- \(b_i\) là ngưỡng chi phí.
- \(\delta_i\) là xác suất thao tác vượt ngưỡng.
- \(1-\delta_i\) là xác suất thao tác nằm trong ngưỡng.

Nếu \(b_i=O(f(n))\) và \(\delta_i=n^{-c}\), ta có thể nói thao tác thứ \(i\) có chi phí \(O(f(n))\) với xác suất ít nhất \(1-n^{-c}\), theo cách dùng thuật ngữ “với xác suất cao” (with high probability).

Phát biểu này chỉ nói về thao tác đang xét. Nó không tự động nói rằng mọi thao tác khác trong chương trình cũng thỏa cùng giới hạn.

Nếu các thao tác có phân phối khác nhau, mỗi thao tác có thể cần ngưỡng \(b_i\) và ngân sách lỗi \(\delta_i\) riêng.

## 3. Cận cho toàn bộ chuỗi là một phát biểu đồng thời

Với \(m\) thao tác, phát biểu “mọi thao tác đều nhanh” có dạng:

\[
\Pr\left(
\forall i\in\{1,\ldots,m\},\ C_i\leq b_i
\right)\geq1-\delta.
\]

Đây là bảo đảm đồng thời (simultaneous guarantee). Nó mạnh hơn phát biểu riêng lẻ:

\[
\Pr(C_i\leq b_i)\geq1-\delta
\]

cho từng \(i\), bởi phát biểu đồng thời yêu cầu tất cả điều kiện đúng trong cùng một lần chạy.

Biến cố xấu của thao tác \(i\) là:

\[
E_i=\{C_i>b_i\}.
\]

Biến cố có ít nhất một thao tác vượt ngưỡng là:

\[
E=\bigcup_{i=1}^{m}E_i.
\]

Do đó:

\[
\Pr(\text{mọi thao tác đều đạt ngưỡng})
=1-\Pr(E).
\]

Muốn chặn xác suất của \(E\), ta cần xét tất cả thao tác trong chuỗi.

## 4. Bất đẳng thức hợp (union bound)

Với mọi biến cố \(E_1,\ldots,E_m\), bất đẳng thức hợp cho:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{m}E_i\right)
\leq\sum_{i=1}^{m}\Pr(E_i).
}
\]

Không cần các biến cố độc lập. Chúng có thể phụ thuộc hoàn toàn vào nhau.

Áp dụng cho các biến cố thao tác vượt ngưỡng:

\[
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\Pr(C_i>b_i).
\]

Nếu mỗi thao tác có cận lỗi \(\delta_i\):

\[
\boxed{
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\delta_i.
}
\]

Suy ra:

\[
\boxed{
\Pr(\forall i:C_i\leq b_i)
\geq1-\sum_{i=1}^{m}\delta_i.
}
\]

Đây là cách chuyển một tập hợp các cận cục bộ thành bảo đảm toàn cục.

## 5. Vì sao cận cho từng thao tác có thể không đủ?

Giả sử có \(m=100\) thao tác. Mỗi thao tác riêng lẻ vượt ngưỡng với xác suất không quá:

\[
\delta_i=0.01.
\]

Mỗi thao tác đạt ngưỡng với xác suất ít nhất 99%. Nhưng union bound chỉ cho:

\[
\Pr(\text{có ít nhất một thao tác vượt ngưỡng})
\leq100\cdot0.01=1.
\]

Cận này không đưa ra bảo đảm dương cho xác suất mọi thao tác đều đạt ngưỡng.

Nếu các biến cố xấu độc lập và có xác suất đúng bằng 0.01, xác suất mọi thao tác đều tốt là:

\[
(1-0.01)^{100}\approx0.366.
\]

Vậy dù mỗi thao tác có xác suất tốt 99%, xác suất cả 100 thao tác đều tốt chỉ khoảng 36.6% trong ví dụ độc lập này.

Sự khác biệt xuất hiện vì có nhiều cơ hội để một biến cố hiếm xảy ra. Khi số thao tác tăng, cần giảm ngân sách lỗi cho từng thao tác hoặc dùng thêm cấu trúc xác suất để phân tích toàn chuỗi.

## 6. Phân bổ ngân sách lỗi

Giả sử mục tiêu là:

\[
\Pr(\exists i:C_i>b_i)\leq\delta.
\]

Một cách đơn giản là chia đều ngân sách:

\[
\delta_i=\frac{\delta}{m}.
\]

Nếu mỗi thao tác thỏa:

\[
\Pr(C_i>b_i)\leq\frac{\delta}{m},
\]

thì:

\[
\Pr(\exists i:C_i>b_i)
\leq\sum_{i=1}^{m}\frac{\delta}{m}
=\delta.
\]

Vì vậy:

\[
\boxed{
\Pr(\forall i:C_i\leq b_i)\geq1-\delta.
}
\]

Đây là quy tắc phân bổ lỗi thường gặp trong chứng minh thuật toán ngẫu nhiên.

Không bắt buộc phải chia đều. Ta có thể chọn các \(\delta_i\) khác nhau miễn là:

\[
\sum_{i=1}^{m}\delta_i\leq\delta.
\]

Chẳng hạn, thao tác quan trọng hoặc có chi phí lớn có thể được cấp ngân sách lỗi nhỏ hơn. Thao tác rẻ hoặc ít ảnh hưởng có thể được cấp ngân sách lớn hơn, tùy mục tiêu thiết kế.

## 7. Phân bổ lỗi khi số thao tác phụ thuộc kích thước đầu vào

Trong phân tích tiệm cận, số thao tác thường là hàm của kích thước đầu vào:

\[
m=m(n).
\]

Giả sử:

\[
m(n)\leq n^d
\]

với hằng số \(d>0\). Ta muốn toàn chuỗi có xác suất lỗi không quá:

\[
\delta(n)=n^{-c}.
\]

Chia đều ngân sách cho tối đa \(n^d\) thao tác:

\[
\delta_i=n^{-(c+d)}.
\]

Khi đó:

\[
\sum_{i=1}^{m(n)}\delta_i
\leq n^d n^{-(c+d)}
=n^{-c}.
\]

Vì vậy, nếu từng thao tác có cận lỗi \(n^{-(c+d)}\), toàn bộ chuỗi có cận lỗi \(n^{-c}\).

### Ví dụ

Giả sử thuật toán thực hiện tối đa \(n^3\) thao tác và muốn xác suất có bất kỳ thao tác nào vượt ngưỡng không quá \(n^{-2}\). Có thể yêu cầu mỗi thao tác có xác suất vượt ngưỡng không quá:

\[
\delta_i=n^{-5}.
\]

Khi đó:

\[
\Pr(\text{có thao tác vượt ngưỡng})
\leq n^3\cdot n^{-5}
=n^{-2}.
\]

Nếu chỉ chứng minh mỗi thao tác có xác suất lỗi \(n^{-2}\), ta chỉ thu được cận tổng quát \(n\), hoàn toàn không đủ cho mục tiêu toàn cục.

## 8. Cận xác suất cao cho một thao tác và cho toàn chuỗi

Trong thuật toán, cụm từ “với xác suất cao” thường có nghĩa xác suất thất bại giảm đa thức theo kích thước đầu vào:

\[
\Pr(\text{phát biểu không đúng})\leq n^{-c}
\]

với một hằng số \(c>0\).

Nếu một thao tác có:

\[
\Pr(C_i>af(n))\leq n^{-c},
\]

thì thao tác đó có chi phí \(O(f(n))\) với xác suất cao.

Nếu có \(m(n)\leq n^d\) thao tác và ta muốn cả chuỗi đạt cận với xác suất \(1-n^{-c_0}\), một cách đủ là chứng minh:

\[
\Pr(C_i>af(n))
\leq n^{-(c_0+d)}
\]

cho mọi \(i\).

Khi đó:

\[
\Pr(\exists i:C_i>af(n))
\leq n^{-c_0}.
\]

Nếu mọi thao tác đều không vượt \(af(n)\), tổng thời gian không vượt:

\[
T_m\leq ma f(n).
\]

Với \(m(n)\leq n^d\), ta được:

\[
\boxed{
T_m=O(n^d f(n))
\quad\text{với xác suất ít nhất }1-n^{-c_0}.
}
\]

Đây là một cách suy ra cận tổng thời gian từ các cận từng thao tác.

## 9. Phân biệt cận cho từng thao tác, cực đại và tổng

Ba đại lượng thường bị nhầm lẫn:

**Cận từng thao tác**

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

**Cận cho thao tác đắt nhất**

\[
\Pr\left(\max_i C_i>\max_i b_i\right)
\leq\sum_i\delta_i.
\]

Nếu các ngưỡng bằng nhau \(b_i=b\), biểu thức đơn giản thành:

\[
\Pr(M_m>b)\leq\sum_i\delta_i.
\]

**Cận cho tổng chi phí**

\[
T_m=\sum_i C_i.
\]

Nếu tất cả \(C_i\leq b_i\), thì:

\[
T_m\leq\sum_i b_i.
\]

Do đó, cùng một union bound cho phép chặn tổng bằng cách chặn đồng thời từng thành phần. Nhưng cận tổng có thể được cải thiện nếu biết thêm về kỳ vọng, phương sai hoặc tính độc lập giữa các chi phí.

## 10. Kỳ vọng của tổng không cần độc lập

Giả sử mỗi chi phí \(C_i\) có kỳ vọng hữu hạn. Tổng thời gian:

\[
T_m=\sum_{i=1}^{m}C_i.
\]

Tính tuyến tính của kỳ vọng cho:

\[
\boxed{
\mathbb E[T_m]
=\sum_{i=1}^{m}\mathbb E[C_i].
}
\]

Đẳng thức này đúng dù các \(C_i\) phụ thuộc nhau.

Nếu:

\[
\mathbb E[C_i]\leq\mu_i,
\]

thì:

\[
\mathbb E[T_m]\leq\sum_{i=1}^{m}\mu_i.
\]

Nếu mọi thao tác có kỳ vọng không quá \(\mu\):

\[
\mathbb E[T_m]\leq m\mu.
\]

Điều này khác với cận xác suất cao. Một cận kỳ vọng không tự động nói rằng tổng thời gian luôn gần giá trị kỳ vọng trong từng lần chạy.

## 11. Dùng Markov để chuyển cận kỳ vọng thành cận xác suất

Với biến ngẫu nhiên không âm \(X\), bất đẳng thức Markov cho:

\[
\Pr(X\geq a)\leq\frac{\mathbb E[X]}a
\]

với \(a>0\).

Áp dụng cho tổng thời gian \(T_m\):

\[
\Pr\left(
T_m\geq\frac{\mathbb E[T_m]}{\delta}
\right)\leq\delta.
\]

Nếu:

\[
\mathbb E[T_m]\leq M,
\]

thì:

\[
\boxed{
\Pr(T_m\geq M/\delta)\leq\delta.
}
\]

Markov không cần độc lập giữa các thao tác. Tuy nhiên, cận thường khá lỏng. Nếu \(\delta=n^{-c}\), ngưỡng có thể lớn hơn kỳ vọng một hệ số \(n^c\).

Vì vậy, Markov là công cụ tổng quát để có một cận xác suất từ kỳ vọng; muốn có cận tập trung mạnh hơn, cần thêm giả định hoặc thông tin về phân phối.

## 12. Ví dụ: kỳ vọng tổng và cận Markov

Giả sử thuật toán có \(m=n^2\) thao tác và:

\[
\mathbb E[C_i]\leq5.
\]

Không cần độc lập, ta có:

\[
\mathbb E[T_m]\leq5n^2.
\]

Muốn xác suất tổng thời gian vượt ngưỡng không quá \(0.01\), Markov cho:

\[
\Pr(T_m\geq500n^2)\leq0.01.
\]

Kết luận: tổng thời gian không vượt \(500n^2\) với xác suất ít nhất 99%, theo cận Markov.

Đây là một cận hợp lệ nhưng có hệ số khá lớn. Nếu các chi phí độc lập, có phương sai nhỏ hoặc bị chặn, các bất đẳng thức tập trung có thể cho cận sát hơn.

## 13. Khi nào cần tính độc lập?

Union bound không cần độc lập. Tính tuyến tính của kỳ vọng cũng không cần độc lập.

Độc lập thường được dùng để chứng minh các cận tập trung cho tổng, chẳng hạn Chernoff hoặc Hoeffding. Những công cụ này khai thác việc các biến ngẫu nhiên không phối hợp theo cách làm tổng biến động quá lớn.

Với các biến cố xấu \(E_i\):

- Nếu độc lập, xác suất tất cả đều tốt có thể tính bằng tích xác suất tốt.
- Nếu phụ thuộc, tích đó nói chung sai.
- Dù phụ thuộc thế nào, union bound vẫn đúng.

Không nên thêm giả định độc lập chỉ vì muốn dùng một công thức quen thuộc. Phải chứng minh giả định đó từ cách thuật toán sinh ngẫu nhiên và cập nhật trạng thái.

## 14. So sánh union bound với xác suất chính xác khi độc lập

Giả sử các biến cố xấu độc lập và:

\[
\Pr(E_i)=\delta_i.
\]

Khi đó xác suất không có lỗi:

\[
\Pr\left(\bigcap_i E_i^c\right)
=\prod_{i=1}^{m}(1-\delta_i).
\]

Xác suất có ít nhất một lỗi:

\[
\boxed{
\Pr\left(\bigcup_iE_i\right)
=1-\prod_{i=1}^{m}(1-\delta_i).
}
\]

Union bound cho:

\[
1-\prod_i(1-\delta_i)\leq\sum_i\delta_i.
\]

Đây là cận trên đơn giản, có thể không chặt.

Nếu mọi \(\delta_i=\delta_0\), xác suất có ít nhất một lỗi là:

\[
1-(1-\delta_0)^m.
\]

Với \(\delta_0\) nhỏ và \(m\delta_0\) vừa phải:

\[
1-(1-\delta_0)^m\approx m\delta_0.
\]

Xấp xỉ này giải thích trực giác rằng ngân sách lỗi tổng tăng gần tuyến tính theo số thao tác khi xác suất lỗi mỗi thao tác nhỏ.

## 15. Phụ thuộc có thể làm union bound lỏng hoặc chặt

Xét hai trường hợp:

**Trường hợp các lỗi trùng nhau hoàn toàn.** Nếu:

\[
E_1=E_2=\cdots=E_m
\]

và mỗi biến cố có xác suất \(\delta\), thì xác suất có ít nhất một lỗi chỉ là \(\delta\), không phải \(m\delta\). Union bound vẫn đúng nhưng có thể lỏng.

**Trường hợp các lỗi gần như rời nhau.** Nếu các biến cố hiếm ít chồng lấp, xác suất hợp có thể gần tổng xác suất riêng lẻ. Khi đó union bound có thể khá sát.

Vì thế, phụ thuộc không làm union bound mất hiệu lực. Nó chỉ ảnh hưởng độ chặt của cận. Nếu biết cấu trúc phụ thuộc, có thể dùng thêm các công cụ như bất đẳng thức Bonferroni, phân hoạch biến cố hoặc martingale.

## 16. Thao tác thích nghi theo lịch sử

Trong nhiều thuật toán, thao tác tiếp theo phụ thuộc vào kết quả ngẫu nhiên trước đó. Ví dụ:

- Một phép tìm kiếm chọn nhánh tiếp theo theo dữ liệu đã quan sát.
- Một thuật toán thử lại loại bỏ ứng viên thất bại.
- Một bộ lập lịch chọn công việc dựa trên trạng thái hàng đợi.
- Một cấu trúc băm thay đổi vị trí hoặc kích thước sau xung đột.

Khi đó \(C_i\) có thể phụ thuộc vào toàn bộ lịch sử trước thao tác \(i\). Không nên giả định các chi phí độc lập.

Ta có thể định nghĩa \(H_{i-1}\) là lịch sử ngẫu nhiên trước thao tác thứ \(i\). Nếu chứng minh được cận có điều kiện:

\[
\Pr(C_i>b_i\mid H_{i-1})\leq\delta_i
\]

với mọi lịch sử hợp lệ (hoặc gần như chắc chắn), thì lấy kỳ vọng hai vế cho:

\[
\Pr(C_i>b_i)\leq\delta_i.
\]

Sau đó áp dụng union bound:

\[
\Pr(\exists i:C_i>b_i)\leq\sum_i\delta_i.
\]

Đây là cách xử lý thao tác thích nghi mà không cần giả định độc lập.

## 17. Cận có điều kiện phải đúng sau mọi lịch sử liên quan

Một phát biểu như:

\[
\Pr(C_i>b_i)\leq\delta_i
\]

chỉ là cận biên (marginal bound). Nó đủ cho union bound nếu đã chứng minh đúng dưới phân phối thực tế của toàn bộ thuật toán.

Nhưng nếu ta muốn dùng một lập luận lặp lại sau mỗi trạng thái, cận có điều kiện thường mạnh hơn và an toàn hơn:

\[
\Pr(C_i>b_i\mid H_{i-1})\leq\delta_i.
\]

Điều kiện này phải đúng cho mọi lịch sử có thể xảy ra, không chỉ cho một lịch sử trung bình hoặc một trạng thái thuận lợi.

Ví dụ, xác suất va chạm của một phép băm có thể nhỏ khi bảng còn thưa, nhưng tăng mạnh khi bảng gần đầy. Cận được tính ở trạng thái ban đầu không nhất thiết còn đúng sau nhiều lần chèn.

## 18. Số thao tác ngẫu nhiên

Không phải thuật toán nào cũng thực hiện đúng \(m\) thao tác. Số thao tác có thể là biến ngẫu nhiên \(N_{\mathrm{ops}}\), chẳng hạn thuật toán dừng khi tìm được lời giải.

Nếu biết chắc:

\[
N_{\mathrm{ops}}\leq M,
\]

ta có thể áp dụng union bound cho tối đa \(M\) vị trí thao tác, coi biến cố ở vị trí không được thực hiện là rỗng.

Nếu không có cận cứng nhưng số thao tác là một thời điểm dừng, cần xử lý cẩn thận việc thao tác thứ \(i\) có được thực hiện hay không.

Giả sử trước mỗi bước ta biết liệu bước đó có được bắt đầu hay không, và với mọi lịch sử trước bước \(i\):

\[
\Pr(\text{bước }i\text{ xấu}\mid H_{i-1},
\text{ bước }i\text{ được thực hiện})
\leq\delta.
\]

Khi đó:

\[
\Pr(\text{bước }i\text{ được thực hiện và xấu})
\leq\delta\Pr(N_{\mathrm{ops}}\geq i).
\]

Cộng trên \(i\):

\[
\Pr(\text{có ít nhất một bước xấu})
\leq
\delta\sum_{i\geq1}\Pr(N_{\mathrm{ops}}\geq i).
\]

Với số bước nguyên không âm:

\[
\sum_{i\geq1}\Pr(N_{\mathrm{ops}}\geq i)
=\mathbb E[N_{\mathrm{ops}}].
\]

Do đó, dưới điều kiện khả đoán trước nêu trên:

\[
\boxed{
\Pr(\text{có bước xấu})
\leq\delta\,\mathbb E[N_{\mathrm{ops}}].
}
\]

Nếu số thao tác không có kỳ vọng hữu hạn, cận này không hữu ích. Trong thực tế, có thể đặt giới hạn \(M\) rồi dùng \(M\delta\), hoặc chứng minh một cận khác cho số bước.

## 19. Ví dụ: vòng lặp thử lại

Giả sử một thuật toán thực hiện tối đa \(m\) lần thử. Mỗi lần thử có thể có một chi phí bất thường, chẳng hạn vượt \(b\), với xác suất có điều kiện không quá \(\delta_0\) sau mọi lịch sử trước đó.

Ta không cần giả định các lần thử độc lập. Với mỗi \(i\):

\[
\Pr(E_i)\leq\delta_0.
\]

Union bound cho:

\[
\Pr(\text{có lần thử vượt }b)
\leq m\delta_0.
\]

Nếu muốn xác suất có bất kỳ lần thử vượt ngưỡng không quá \(\delta\), hãy chọn:

\[
\delta_0\leq\frac{\delta}{m}.
\]

Nếu các lần thử có xác suất lỗi thay đổi theo lịch sử, dùng \(\delta_i\) riêng cho từng bước và yêu cầu:

\[
\sum_{i=1}^{m}\delta_i\leq\delta.
\]

## 20. Ví dụ: thao tác ngẫu nhiên trên bảng băm

Giả sử một thuật toán thực hiện \(m\) lần chèn vào bảng băm. Mỗi lần chèn có chi phí \(C_i\), phụ thuộc vào số lần thăm ô hoặc số phép so sánh.

Nếu với mọi trạng thái trước thao tác \(i\), ta chứng minh:

\[
\Pr(C_i>c\log n\mid H_{i-1})
\leq n^{-5},
\]

và số thao tác không vượt \(n^3\), thì:

\[
\Pr(\exists i:C_i>c\log n)
\leq n^3n^{-5}
=n^{-2}.
\]

Vậy với xác suất ít nhất \(1-n^{-2}\), mọi lần chèn đều có chi phí không vượt \(c\log n\). Tổng chi phí của \(n^3\) lần chèn khi đó không vượt:

\[
O(n^3\log n).
\]

Điều kiện quan trọng là cận có điều kiện phải còn đúng khi bảng thay đổi sau mỗi lần chèn. Nếu nó chỉ được chứng minh cho một bảng ban đầu ngẫu nhiên, ta chưa có bảo đảm cho toàn bộ chuỗi cập nhật.

## 21. Dùng Markov cho từng thao tác rồi hợp nhất

Giả sử mỗi thao tác có chi phí không âm và:

\[
\mathbb E[C_i]\leq\mu_i.
\]

Markov cho:

\[
\Pr(C_i>\mu_i/\delta_i)\leq\delta_i.
\]

Nếu phân bổ:

\[
\sum_i\delta_i\leq\delta,
\]

thì với xác suất ít nhất \(1-\delta\), đồng thời:

\[
C_i\leq\frac{\mu_i}{\delta_i}
\quad\text{cho mọi }i.
\]

Do đó:

\[
\boxed{
T_m\leq\sum_{i=1}^{m}\frac{\mu_i}{\delta_i}
\quad\text{với xác suất ít nhất }1-\delta.
}
\]

Nếu chia đều \(\delta_i=\delta/m\), ta được:

\[
T_m\leq\frac m\delta\sum_i\mu_i
\]

với xác suất ít nhất \(1-\delta\). Cận này thường yếu hơn việc áp dụng Markov trực tiếp cho tổng:

\[
\Pr\left(T_m>\frac{\sum_i\mu_i}{\delta}\right)
\leq\delta.
\]

Lý do là Markov trực tiếp chỉ cần chặn kỳ vọng tổng, trong khi Markov từng thao tác rồi union bound áp đặt một ngưỡng riêng cho mỗi thành phần.

## 22. Dùng Chernoff cho tổng biến Bernoulli độc lập

Trong một số thuật toán, chi phí có thể được biểu diễn bằng số biến cố xảy ra, chẳng hạn số lần va chạm, số lần thử lại hoặc số lần một phần tử được chọn.

Giả sử \(X_1,\ldots,X_m\) là các biến Bernoulli độc lập, với:

\[
\Pr(X_i=1)=p_i.
\]

Đặt:

\[
X=\sum_{i=1}^{m}X_i,
\qquad
\mu=\mathbb E[X]=\sum_i p_i.
\]

Với \(\varepsilon>0\), một dạng cận Chernoff là:

\[
\Pr(X\geq(1+\varepsilon)\mu)
\leq
\left(
\frac{e^\varepsilon}{(1+\varepsilon)^{1+\varepsilon}}
\right)^\mu.
\]

Với \(0<\varepsilon\leq1\), có cận đơn giản:

\[
\boxed{
\Pr(X\geq(1+\varepsilon)\mu)
\leq e^{-\varepsilon^2\mu/3}.
}
\]

Chernoff có thể cho cận tổng tốt hơn union bound nếu các biến Bernoulli độc lập và ta quan tâm số lỗi tổng, thay vì yêu cầu từng thao tác đều tốt.

Không được dùng công thức này cho các biến phụ thuộc tùy ý. Khi thao tác thích nghi, có thể cần một dạng Chernoff cho martingale hoặc công cụ khác có điều kiện tương ứng.

## 23. Dùng Hoeffding cho tổng các chi phí bị chặn độc lập

Giả sử \(C_1,\ldots,C_m\) độc lập và:

\[
a_i\leq C_i\leq b_i.
\]

Đặt:

\[
T_m=\sum_i C_i.
\]

Bất đẳng thức Hoeffding cho:

\[
\boxed{
\Pr(T_m-\mathbb E[T_m]\geq t)
\leq
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
}
\]

Cận này kiểm soát tổng trực tiếp. Nó không yêu cầu phải phân tích từng thao tác vượt một ngưỡng riêng.

Nếu các thao tác có cùng khoảng giá trị \([0,B]\), thì:

\[
\Pr(T_m-\mathbb E[T_m]\geq t)
\leq
\exp\left(-\frac{2t^2}{mB^2}\right).
\]

Muốn xác suất lệch không quá \(\delta\), có thể chọn:

\[
t\geq B\sqrt{\frac m2\ln\frac1\delta}.
\]

Điều kiện độc lập và giới hạn giá trị là thiết yếu. Nếu chi phí có đuôi dài hoặc phụ thuộc mạnh, cần chọn bất đẳng thức khác.

## 24. Cận từng thao tác không luôn cho cận tốt nhất của tổng

Union bound là cách tổng quát để bảo đảm tất cả thao tác đạt ngưỡng. Nhưng đôi khi mục tiêu chỉ là tổng thời gian, không cần mọi thao tác đều nhanh.

Ví dụ, một số ít thao tác có thể rất đắt nhưng tổng vẫn được kiểm soát bởi một cận tập trung. Khi đó việc bắt buộc từng thao tác đều dưới cùng ngưỡng có thể quá mạnh.

Ta nên phân biệt:

- Nếu cần giới hạn độ trễ của từng yêu cầu, phân tích cực đại hoặc union bound phù hợp.
- Nếu cần tổng thông lượng hoặc tổng thời gian của cả lô, phân tích tổng có thể phù hợp hơn.
- Nếu cần giới hạn xác suất bất kỳ thao tác nào vượt ngưỡng, dùng union bound hoặc phân tích cực đại trực tiếp.

Chọn đại lượng cần bảo đảm trước khi chọn công cụ xác suất.

## 25. Một ví dụ so sánh ba cách chứng minh

Giả sử có \(m\) thao tác và:

\[
\mathbb E[C_i]\leq1.
\]

**Cách 1: chỉ dùng kỳ vọng từng thao tác.**

\[
\mathbb E[T_m]\leq m.
\]

Đây là cận kỳ vọng cho tổng, không phải xác suất mọi thao tác đều nhỏ.

**Cách 2: dùng Markov cho tổng.**

\[
\Pr(T_m\geq m/\delta)\leq\delta.
\]

Ta có một cận xác suất cho tổng nhưng ngưỡng tăng theo \(1/\delta\).

**Cách 3: dùng Markov cho từng thao tác.**

Chọn \(\delta_i=\delta/m\):

\[
\Pr(C_i>m/\delta)\leq\delta/m.
\]

Union bound cho xác suất mọi thao tác đều không vượt \(m/\delta\) ít nhất \(1-\delta\). Khi đó:

\[
T_m\leq m^2/\delta.
\]

Cách 3 yếu hơn nhiều cho tổng, dù nó cũng cho cận cực đại của từng thao tác. Nếu mục tiêu chỉ là tổng, nên dùng cách 2 hoặc một cận tập trung mạnh hơn.

## 26. Cận cho thao tác cực đại bằng phân phối đuôi

Nếu biết một cận đuôi chung:

\[
\Pr(C_i>t)\leq g(t)
\]

cho mọi \(i\), union bound cho:

\[
\boxed{
\Pr(M_m>t)\leq m g(t).
}
\]

Muốn xác suất cực đại vượt \(t\) không quá \(\delta\), đủ để chọn \(t\) sao cho:

\[
g(t)\leq\frac{\delta}{m}.
\]

Ví dụ, nếu:

\[
g(t)\leq e^{-\lambda t},
\]

thì chọn:

\[
t\geq\frac1\lambda\ln\frac m\delta.
\]

Khi đó:

\[
\Pr(M_m>t)\leq\delta.
\]

Số hạng \(\ln m\) xuất hiện do phải bảo đảm cho \(m\) thao tác cùng lúc. Đây là một dạng hiệu chỉnh do số lượng cơ hội xảy ra biến cố xấu.

## 27. Sự khác nhau giữa xác suất trung bình và bảo đảm cho mọi đầu vào

Một thuật toán ngẫu nhiên có thể có cận:

\[
\Pr(C_i>b)\leq\delta
\]

trung bình trên lựa chọn ngẫu nhiên của thuật toán với một đầu vào cố định.

Đó là bảo đảm theo ngẫu nhiên nội bộ (randomness) của thuật toán.

Nếu đầu vào cũng được lấy từ phân phối \(\mathcal D\), ta có thể đang xét:

\[
\Pr_{x\sim\mathcal D,\,R}(C_i(x,R)>b)\leq\delta.
\]

Phát biểu này trung bình cả trên đầu vào và ngẫu nhiên. Nó không nhất thiết bảo đảm:

\[
\Pr_R(C_i(x,R)>b)\leq\delta
\]

cho mọi đầu vào \(x\).

Khi phân tích toàn bộ chuỗi, phải xác định xác suất đang lấy trên nguồn ngẫu nhiên nào và cận đúng cho từng đầu vào hay chỉ trung bình theo phân phối đầu vào.

## 28. Khi đầu vào thích nghi với thuật toán

Trong một số mô hình, đầu vào hoặc truy vấn tiếp theo được chọn sau khi quan sát kết quả ngẫu nhiên trước đó. Đây là môi trường mạnh hơn đầu vào cố định.

Một cận xác suất được chứng minh cho đầu vào cố định không tự động áp dụng cho đầu vào thích nghi. Ví dụ, nếu một đối thủ quan sát vị trí băm hoặc kết quả pivot trước đó rồi chọn khóa tiếp theo, phân phối các lần thao tác có thể bị thay đổi.

Để có bảo đảm cho môi trường thích nghi, cần chứng minh cận có điều kiện theo lịch sử:

\[
\Pr(E_i\mid H_{i-1})\leq\delta_i
\]

cho mọi lịch sử mà đối thủ có thể tạo ra, hoặc dùng một mô hình đối thủ và chứng minh tương ứng.

Sau đó union bound vẫn chuyển các cận có điều kiện thành cận toàn chuỗi. Bước khó nằm ở việc chứng minh cận cục bộ còn đúng sau mọi lịch sử, không nằm ở bất đẳng thức hợp.

## 29. Dùng martingale khi phụ thuộc có cấu trúc

Một chuỗi biến ngẫu nhiên có thể phụ thuộc nhưng vẫn có cấu trúc kiểm soát qua kỳ vọng có điều kiện.

Martingale là dãy \(Z_0,Z_1,\ldots,Z_m\) thỏa:

\[
\mathbb E[Z_i\mid H_{i-1}]=Z_{i-1}.
\]

Các bất đẳng thức như Azuma-Hoeffding có thể chặn xác suất martingale lệch khỏi giá trị ban đầu nếu các bước tăng bị chặn.

Trong phân tích thuật toán:

- \(Z_i\) có thể là tổng chi phí đã chuẩn hóa hoặc một đại lượng tiến triển.
- Hiệu \(Z_i-Z_{i-1}\) thể hiện biến động ở bước \(i\).
- Nếu các hiệu có cận phù hợp, ta có thể suy ra cận đuôi cho tổng dù các bước không độc lập.

Không phải mọi chuỗi thao tác phụ thuộc đều tạo thành martingale. Phải xác định bộ lọc lịch sử và chứng minh đẳng thức kỳ vọng có điều kiện trước khi áp dụng định lý.

## 30. Cận xác suất cho một thao tác không đồng nghĩa với thời gian khấu hao

Phân tích khấu hao và phân tích xác suất có thể cùng xuất hiện nhưng đo các điều khác nhau.

Phân tích khấu hao thường cho:

\[
\sum_i c_i\leq\sum_i\widehat c_i+\Phi(D_0)-\Phi(D_m).
\]

Đây là một quan hệ cho tổng chi phí trên mọi chuỗi thao tác hợp lệ, nếu các điều kiện thế năng được thỏa.

Phân tích xác suất thường cho:

\[
\Pr(T_m>b)\leq\delta.
\]

Đây là một bảo đảm xác suất trên các lựa chọn ngẫu nhiên.

Nếu chi phí của từng thao tác vừa ngẫu nhiên vừa có thể được hạch toán khấu hao, ta cần nêu rõ đang lấy xác suất của đại lượng nào và chứng minh cận thế năng có đúng cho mọi kết quả ngẫu nhiên hay chỉ trong kỳ vọng.

Không được gọi một cận kỳ vọng là cận với xác suất cao, hoặc dùng một chứng minh khấu hao xác định để bỏ qua biến cố ngẫu nhiên chưa được kiểm soát.

## 31. Mã giả kiểm soát ngân sách lỗi

~~~text
RUN-SEQUENCE(m, delta):
    for i = 1 to m:
        delta_i = delta / m
        result = RUN-OPERATION(i, delta_i)
        if result violates its allocated bound:
            report exceptional execution

    return results
~~~

Đoạn mã chỉ minh họa cách phân bổ ngân sách lỗi trong chứng minh. Một thuật toán thực tế không phải lúc nào cũng có thể yêu cầu thao tác nhận tham số \(\delta_i\); có thể phải thay đổi số vòng lặp, ngưỡng, kích thước mẫu hoặc mức lặp bên trong để đạt cận lỗi được cấp.

Nếu thao tác thứ \(i\) cần cận:

\[
\Pr(C_i>b_i(\delta_i))\leq\delta_i,
\]

thì việc chọn \(\delta_i\) ảnh hưởng đến ngưỡng \(b_i\). Phải cộng các ngưỡng tương ứng để có cận tổng:

\[
T_m\leq\sum_i b_i(\delta_i)
\]

trên biến cố mọi thao tác đều đạt ngưỡng.

## 32. Chọn cách phân bổ ngân sách tối ưu hơn chia đều

Chia đều \(\delta_i=\delta/m\) dễ áp dụng, nhưng không phải lúc nào cũng tối ưu.

Giả sử cận thao tác có dạng:

\[
\Pr(C_i>b_i)\leq g_i(b_i),
\]

trong đó \(g_i\) giảm khi \(b_i\) tăng. Ta muốn chọn các \(b_i\) sao cho:

\[
\sum_i g_i(b_i)\leq\delta
\]

và tổng ngưỡng:

\[
\sum_i b_i
\]

nhỏ nhất.

Đây là một bài toán phân bổ ngân sách lỗi. Thao tác có đuôi phân phối nặng có thể cần ngưỡng lớn hơn hoặc ngân sách lỗi khác. Thao tác rẻ và tập trung tốt có thể được cấp ngưỡng nhỏ hơn.

Nếu chi phí phân tích của các thao tác giống nhau, chia đều là một lựa chọn đơn giản. Nếu chúng khác nhau đáng kể, có thể tối ưu theo các hàm đuôi \(g_i\).

## 33. Ví dụ phân bổ lỗi không đều

Giả sử chuỗi có hai nhóm:

- 10 thao tác nặng.
- 990 thao tác nhẹ.

Mục tiêu tổng xác suất lỗi là \(\delta=0.01\).

Một phân bổ có thể là:

\[
\delta_i=0.0005
\]

cho mỗi thao tác nặng và:

\[
\delta_i=\frac{0.005}{990}
\]

cho mỗi thao tác nhẹ.

Tổng ngân sách:

\[
10(0.0005)+990\left(\frac{0.005}{990}\right)
=0.005+0.005=0.01.
\]

Phân bổ này chỉ hữu ích nếu các ngưỡng \(b_i(\delta_i)\) được tính tương ứng. Ta không thể chỉ thay đổi ký hiệu \(\delta_i\) mà không chứng minh cận đuôi của từng thao tác.

## 34. Cận cho một thao tác lặp nhiều lần bên trong

Một thao tác cấp cao có thể gồm nhiều vòng thử nhỏ. Nếu thao tác cấp cao thứ \(i\) có tối đa \(r_i\) vòng thử và mỗi vòng có xác suất lỗi \(\epsilon_{ij}\), xác suất có ít nhất một vòng lỗi không vượt:

\[
\sum_{j=1}^{r_i}\epsilon_{ij}.
\]

Đây là union bound bên trong một thao tác. Sau đó, nếu có \(m\) thao tác cấp cao, ta có thể áp dụng union bound lần nữa:

\[
\Pr(\text{có lỗi ở bất kỳ vòng nào})
\leq
\sum_{i=1}^{m}\sum_{j=1}^{r_i}\epsilon_{ij}.
\]

Có thể gộp tất cả các vòng thành một danh sách biến cố duy nhất. Cách phân tầng chỉ giúp tổ chức chứng minh và phân bổ ngân sách theo module.

## 35. Thời gian kỳ vọng của toàn chuỗi và thời gian với xác suất cao

Hai kết luận:

\[
\mathbb E[T_m]=O(f(n))
\]

và:

\[
\Pr(T_m=O(f(n)))\geq1-n^{-c}
\]

không tương đương.

Một biến ngẫu nhiên có thể có kỳ vọng nhỏ nhưng có xác suất rất thấp nhận giá trị cực lớn. Ngược lại, một cận với xác suất cao có thể bỏ qua một biến cố hiếm có chi phí rất lớn, khiến kỳ vọng tăng mạnh.

Ví dụ, biến ngẫu nhiên \(X\) bằng 1 với xác suất \(1-1/n\) và bằng \(n^3\) với xác suất \(1/n\). Khi đó:

\[
\Pr(X=1)=1-\frac1n,
\]

nhưng:

\[
\mathbb E[X]
=1-\frac1n+n^2.
\]

Với xác suất cao \(X=1\), nhưng kỳ vọng có bậc \(n^2\). Đây là lý do cần nêu rõ loại bảo đảm đang chứng minh.

## 36. Quy trình phân tích cận cho một thao tác và cả chuỗi

Khi đọc hoặc thiết kế một chứng minh:

1. **Xác định đơn vị thao tác:** thao tác là một truy vấn, một vòng lặp, một lần thử hay một bước cập nhật?
2. **Định nghĩa biến ngẫu nhiên:** \(C_i\) đo chính xác chi phí nào?
3. **Xác định ngưỡng:** cần chặn từng \(C_i\), cực đại \(M_m\), hay tổng \(T_m\)?
4. **Nêu xác suất lỗi cục bộ:** chứng minh \(\Pr(C_i>b_i)\leq\delta_i\).
5. **Kiểm tra tính đồng đều:** cận có đúng cho mọi chỉ số và mọi lịch sử trước đó không?
6. **Đếm số thao tác:** xác định \(m\) cố định, bị chặn hay ngẫu nhiên.
7. **Phân bổ ngân sách:** chọn \(\delta_i\) sao cho tổng không vượt \(\delta\).
8. **Áp dụng union bound:** suy ra xác suất có bất kỳ thao tác xấu nào.
9. **Chuyển sang tổng:** trên biến cố mọi thao tác tốt, cộng các ngưỡng \(b_i\).
10. **Xét kỳ vọng riêng:** dùng tính tuyến tính nếu mục tiêu là \(\mathbb E[T_m]\).
11. **Xem công cụ tập trung:** nếu có độc lập, giới hạn hoặc martingale, cân nhắc Chernoff, Hoeffding, Azuma.
12. **Tính trạng thái thích nghi:** nếu bước sau phụ thuộc bước trước, dùng cận có điều kiện.
13. **Giữ xác suất đầu vào rõ ràng:** phân biệt ngẫu nhiên nội bộ và phân phối đầu vào.
14. **Kiểm tra chi phí phụ:** bộ nhớ, I/O, xác minh và đồng bộ cũng có thể có biến cố xấu.

## 37. Những lỗi thường gặp

- **Suy từ từng thao tác sang toàn chuỗi mà không cộng xác suất lỗi:** cần union bound hoặc một chứng minh toàn cục khác.
- **Dùng cùng \(\delta\) cho mọi thao tác:** nếu có \(m\) thao tác, tổng lỗi có thể lên đến \(m\delta\).
- **Cho rằng union bound cần độc lập:** bất đẳng thức hợp đúng cho cả các biến cố phụ thuộc.
- **Dùng tích xác suất tốt khi các thao tác phụ thuộc:** công thức tích yêu cầu độc lập thích hợp.
- **Nhầm cận cực đại với cận tổng:** chặn \(M_m\) bằng \(b\) cho tổng \(mb\), không phải \(b\).
- **Nhầm kỳ vọng với xác suất cao:** \(\mathbb E[T]\) không phải cận cho từng lần chạy.
- **Dùng Markov từng thao tác rồi cộng ngưỡng quá lớn:** nếu chỉ cần tổng, Markov trực tiếp trên tổng có thể tốt hơn.
- **Áp dụng Chernoff cho biến phụ thuộc tùy ý:** cần độc lập hoặc một định lý cho cấu trúc phụ thuộc tương ứng.
- **Bỏ số thao tác tăng theo \(n\):** nếu \(m(n)\) đa thức, phải tăng số mũ của ngân sách lỗi cục bộ.
- **Chỉ chứng minh cận trên ở trạng thái ban đầu:** thao tác thích nghi cần cận có điều kiện sau các lịch sử hợp lệ.
- **Quên số thao tác ngẫu nhiên:** cần cận cứng hoặc xử lý thời điểm dừng và kỳ vọng số bước.
- **Không phân biệt xác suất theo đầu vào và xác suất trung bình:** cận trung bình trên phân phối đầu vào không phải cận cho mọi đầu vào.
- **Bỏ qua chi phí hiếm nhưng rất lớn:** xác suất nhỏ không đồng nghĩa đóng góp kỳ vọng nhỏ.
- **Cộng ngân sách lỗi vượt mục tiêu:** phải kiểm tra \(\sum_i\delta_i\leq\delta\).

## 38. Tự kiểm tra

**Câu 1.** Cận xác suất cho một thao tác có dạng nào?

**Đáp án:** \(\Pr(C_i>b_i)\leq\delta_i\), tương đương thao tác đạt ngưỡng với xác suất ít nhất \(1-\delta_i\).

**Câu 2.** Muốn mọi thao tác trong \(m\) thao tác đều đạt ngưỡng với xác suất ít nhất \(1-\delta\), điều kiện đủ theo union bound là gì?

**Đáp án:** \(\sum_{i=1}^{m}\delta_i\leq\delta\).

**Câu 3.** Nếu chia đều ngân sách lỗi cho \(m\) thao tác, mỗi thao tác cần có xác suất lỗi không quá bao nhiêu?

**Đáp án:** \(\delta/m\).

**Câu 4.** Union bound có cần các biến cố lỗi độc lập không?

**Đáp án:** Không. Nó đúng với mọi cấu trúc phụ thuộc.

**Câu 5.** Có cần độc lập để có \(\mathbb E[\sum_i C_i]=\sum_i\mathbb E[C_i]\) không?

**Đáp án:** Không. Tính tuyến tính của kỳ vọng không yêu cầu độc lập.

**Câu 6.** Khi nào Chernoff thường được dùng để chặn tổng?

**Đáp án:** Khi tổng gồm các biến ngẫu nhiên độc lập thích hợp, thường là biến Bernoulli hoặc biến có điều kiện về miền giá trị.

**Câu 7.** Nếu mỗi thao tác có xác suất lỗi \(n^{-5}\) và có tối đa \(n^3\) thao tác, xác suất có ít nhất một lỗi không vượt quá bao nhiêu theo union bound?

**Đáp án:** \(n^3n^{-5}=n^{-2}\).

**Câu 8.** Vì sao cận có điều kiện hữu ích cho thuật toán thích nghi?

**Đáp án:** Nó bảo đảm cận xác suất vẫn đúng sau mọi lịch sử trước đó, nên có thể áp dụng cho thao tác phụ thuộc vào kết quả ngẫu nhiên trước mà không giả định độc lập.

## Kết luận

Cận xác suất cho một thao tác và bảo đảm cho toàn bộ chuỗi là hai phát biểu khác nhau. Nếu thao tác \(i\) vượt ngưỡng với xác suất \(\delta_i\), union bound cho xác suất có ít nhất một thao tác xấu không vượt \(\sum_i\delta_i\), bất kể các thao tác độc lập hay phụ thuộc. Vì vậy, muốn toàn chuỗi có xác suất lỗi không quá \(\delta\), cần phân bổ tổng ngân sách lỗi không vượt \(\delta\), thường dùng \(\delta/m\) cho mỗi thao tác. Kỳ vọng của tổng luôn bằng tổng kỳ vọng khi các kỳ vọng hữu hạn, không cần độc lập; còn cận tập trung mạnh như Chernoff và Hoeffding cần điều kiện bổ sung. Với thao tác thích nghi, cận có điều kiện theo lịch sử giúp giữ bảo đảm qua từng bước. Phân tích đúng phải xác định rõ đang chặn một thao tác, thao tác cực đại hay tổng chi phí, đồng thời phân biệt kỳ vọng với xác suất cao và xác suất theo đầu vào với xác suất trung bình.
