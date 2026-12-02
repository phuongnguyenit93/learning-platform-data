# Chuỗi số và các tiêu chuẩn hội tụ cơ bản

Một chuỗi số mô tả việc cộng ngày càng nhiều số hạng. Để phép cộng vô hạn có một giá trị xác định, ta không cộng “đến vô cùng” như một thao tác hữu hạn; ta xét giới hạn của các tổng hữu hạn.

Trong khoa học máy tính, ý tưởng này xuất hiện khi đánh giá tổng chi phí qua nhiều mức xử lý, cộng các hiệu chỉnh trong một phép xấp xỉ hoặc quyết định có thể dừng tính sau bao nhiêu số hạng. Cần phân biệt ba câu hỏi: chuỗi có hội tụ không, tổng bằng bao nhiêu và sai số khi chỉ cộng một phần được chặn thế nào.

## 1. Chuỗi là giới hạn của dãy tổng riêng

Cho một dãy số thực \((a_n)_{n\ge1}\). Ký hiệu

\[
\sum_{n=1}^{\infty}a_n
\]

là chuỗi có số hạng tổng quát \(a_n\). Tổng riêng thứ \(N\) là

\[
S_N=\sum_{n=1}^{N}a_n.
\]

Chuỗi **hội tụ** đến tổng \(S\) nếu dãy tổng riêng có giới hạn hữu hạn:

\[
\boxed{\lim_{N\to\infty}S_N=S\in\mathbb R.}
\]

Nếu không có giới hạn hữu hạn, chuỗi **phân kỳ**. Phân kỳ không chỉ có nghĩa tổng riêng tăng đến \(+\infty\); nó còn có thể dao động hoặc có hành vi không hội tụ khác.

Khi chuỗi hội tụ, **phần dư** sau \(N\) số hạng là

\[
R_N=S-S_N=\sum_{n=N+1}^{\infty}a_n.
\]

Phần dư đo sai số cắt chuỗi trong mô hình số học chính xác. Sai số làm tròn khi cộng trên máy là một vấn đề bổ sung.

Cần phân biệt dãy số hạng \((a_n)\) với dãy tổng riêng \((S_N)\). Giới hạn của chúng trả lời hai câu hỏi khác nhau.

## 2. Điều kiện cần: số hạng phải tiến về không

Nếu \(\sum a_n\) hội tụ, thì

\[
\boxed{a_n\to0.}
\]

Thật vậy,

\[
a_n=S_n-S_{n-1},
\]

và cả \(S_n,S_{n-1}\) cùng tiến về tổng \(S\), nên hiệu tiến về không.

Vì vậy, nếu \(a_n\) không tiến về không hoặc không có giới hạn, chuỗi phân kỳ. Đây thường là bước kiểm tra đầu tiên.

Ví dụ,

\[
\sum_{n=1}^{\infty}\frac{n}{n+1}
\]

phân kỳ vì số hạng tiến về \(1\). Chuỗi \(\sum(-1)^n\) cũng phân kỳ vì số hạng không tiến về không.

**Chiều ngược không đúng.** Số hạng tiến về không chưa đủ để chuỗi hội tụ. Chuỗi điều hòa

\[
\sum_{n=1}^{\infty}\frac1n
\]

là phản ví dụ quan trọng.

### Vì sao chuỗi điều hòa phân kỳ?

Nhóm các số hạng từ \(n=2^j+1\) đến \(n=2^{j+1}\). Có \(2^j\) số hạng, mỗi số ít nhất bằng \(1/2^{j+1}\), nên tổng của nhóm ít nhất bằng \(1/2\).

Có vô hạn nhóm như vậy. Các tổng riêng qua cuối nhóm tăng ít nhất \(1/2\) mỗi lần, nên không bị chặn. Việc từng số hạng nhỏ dần không ngăn được tổng tích lũy tăng vô hạn.

## 3. Hai họ chuỗi có thể tính tổng trực tiếp

### 3.1. Chuỗi hình học

Xét

\[
\sum_{n=1}^{\infty}r^{n-1}.
\]

Với \(r\ne1\), tổng riêng là

\[
S_N=\frac{1-r^N}{1-r}.
\]

Do đó:

\[
\boxed{|r|<1\implies
\sum_{n=1}^{\infty}r^{n-1}=\frac1{1-r}.}
\]

Nếu \(|r|\ge1\), số hạng không tiến về không, nên chuỗi phân kỳ.

Ví dụ,

\[
\sum_{n=1}^{\infty}\frac1{2^n}=1,
\qquad
S_N=1-2^{-N},
\qquad
R_N=2^{-N}.
\]

Để sai số cắt chuỗi không vượt quá \(\varepsilon\), với \(0<\varepsilon<1\), đủ chọn

\[
N\ge\left\lceil\log_2\frac1\varepsilon\right\rceil.
\]

### 3.2. Chuỗi rút gọn liên tiếp

Ta có

\[
\frac1{n(n+1)}=\frac1n-\frac1{n+1}.
\]

Vì vậy,

\[
S_N=\sum_{n=1}^{N}\frac1{n(n+1)}
=1-\frac1{N+1}.
\]

Suy ra

\[
\boxed{\sum_{n=1}^{\infty}\frac1{n(n+1)}=1,}
\qquad R_N=\frac1{N+1}.
\]

Việc triệt tiêu phải được thực hiện trên tổng hữu hạn rồi mới lấy giới hạn. Không được tách nó thành hiệu của hai tổng vô hạn đều phân kỳ rồi coi là phép trừ hai số hữu hạn.

## 4. Một số nguyên tắc chung

Thay đổi hữu hạn số hạng đầu không làm đổi tính hội tụ hay phân kỳ, dù có thể làm đổi tổng. Bỏ đi hữu hạn số hạng đầu cũng không làm thay đổi tính hội tụ.

Nếu \(\sum a_n\) và \(\sum b_n\) đều hội tụ, thì

\[
\sum(\alpha a_n+\beta b_n)
=\alpha\sum a_n+\beta\sum b_n.
\]

Phải có các tổng hữu hạn trước khi dùng quy tắc này để trừ hai chuỗi theo cách thông thường.

Một tiêu chuẩn nền tảng là điều kiện Cauchy: chuỗi hội tụ khi và chỉ khi

\[
\forall\varepsilon>0,\ \exists N,
\quad m>n\ge N
\implies
\left|\sum_{k=n+1}^{m}a_k\right|<\varepsilon.
\]

Nói cách khác, mọi khối tổng đủ xa về sau đều có thể làm nhỏ tùy ý. Tiêu chuẩn này giải thích vì sao cần kiểm soát tổng của cả đuôi, chứ không chỉ nhìn một số hạng riêng lẻ.

## 5. Chuỗi số hạng không âm và tính bị chặn

Nếu \(a_n\ge0\), các tổng riêng thỏa

\[
S_{N+1}=S_N+a_{N+1}\ge S_N.
\]

Dãy tổng riêng không giảm. Do đó,

\[
\boxed{\sum a_n\text{ hội tụ}
\iff (S_N)\text{ bị chặn trên}.}
\]

Nếu không bị chặn trên, tổng riêng tiến về \(+\infty\).

Tính không âm là cơ sở cho các tiêu chuẩn so sánh và tích phân. Với chuỗi đổi dấu, sự bù trừ có thể làm tổng hội tụ ngay cả khi tổng độ lớn phân kỳ, nên cần cách phân tích khác.

## 6. Tiêu chuẩn so sánh trực tiếp

Giả sử từ một chỉ số đủ lớn trở đi,

\[
0\le a_n\le b_n.
\]

Khi đó:

- Nếu \(\sum b_n\) hội tụ, thì \(\sum a_n\) hội tụ.
- Nếu \(\sum a_n\) phân kỳ, thì \(\sum b_n\) phân kỳ.

Chiều so sánh phải phù hợp với mục tiêu. Để chứng minh hội tụ, tìm một chuỗi **lớn hơn đã hội tụ**. Để chứng minh phân kỳ cho chuỗi không âm, tìm một chuỗi **nhỏ hơn đã phân kỳ**.

Ví dụ,

\[
0<\frac1{n^2+1}\le\frac1{n^2}.
\]

Khi đã biết \(\sum1/n^2\) hội tụ, suy ra \(\sum1/(n^2+1)\) hội tụ.

Ngược lại,

\[
\frac1{\sqrt n}\ge\frac1n,
\]

nên \(\sum1/\sqrt n\) phân kỳ vì chuỗi điều hòa phân kỳ.

Việc nhỏ hơn một chuỗi phân kỳ không cho kết luận. Chẳng hạn \(1/n^2\le1/n\), nhưng chuỗi bên trái hội tụ còn chuỗi bên phải phân kỳ.

## 7. Tiêu chuẩn tích phân và chuỗi p

Giả sử \(f\) liên tục, không âm và không tăng trên \([N_0,+\infty)\), với \(a_n=f(n)\). Khi đó,

\[
\boxed{\sum_{n=N_0}^{\infty}a_n
\text{ hội tụ}
\iff\int_{N_0}^{\infty}f(x)\,dx\text{ hội tụ}.}
\]

Ý tưởng là đặt các hình chữ nhật ở hai phía đồ thị của hàm giảm để chặn tổng bằng tích phân. Điều kiện không tăng và không âm giúp giữ đúng hướng so sánh.

### Chuỗi p

Xét

\[
\sum_{n=1}^{\infty}\frac1{n^p},\qquad p\in\mathbb R.
\]

Với \(p>0\), áp dụng tiêu chuẩn tích phân cho \(f(x)=x^{-p}\). Nếu \(p\ne1\),

\[
\int_1^R x^{-p}\,dx=\frac{R^{1-p}-1}{1-p}.
\]

Tích phân có giới hạn hữu hạn khi \(p>1\), và tăng vô hạn khi \(0<p<1\). Với \(p=1\), tích phân là \(\ln R\), cũng phân kỳ. Với \(p\le0\), số hạng đã không tiến về không.

Vì vậy,

\[
\boxed{\sum_{n=1}^{\infty}\frac1{n^p}
\text{ hội tụ khi và chỉ khi }p>1.}
\]

Đây là một họ chuẩn để so sánh nhiều chuỗi khác.

### Chặn phần dư bằng tích phân

Nếu chuỗi hội tụ và các điều kiện của tiêu chuẩn tích phân được thỏa mãn ở phần đuôi, thì với \(N\) đủ lớn,

\[
\boxed{
\int_{N+1}^{\infty}f(x)\,dx
\le R_N\le
\int_N^{\infty}f(x)\,dx.}
\]

Ví dụ, với \(a_n=1/n^2\),

\[
\frac1{N+1}\le R_N\le\frac1N.
\]

Muốn bảo đảm \(R_N\le\varepsilon\), đủ chọn \(N\ge1/\varepsilon\). Chặn này có thể chưa tối ưu, nhưng cho một quy tắc dừng có cơ sở.

## 8. Tiêu chuẩn so sánh giới hạn

Giả sử \(a_n,b_n>0\) từ một chỉ số trở đi và

\[
\lim_{n\to\infty}\frac{a_n}{b_n}=L,
\qquad 0<L<+\infty.
\]

Khi đó,

\[
\boxed{\sum a_n\text{ và }\sum b_n
\text{ cùng hội tụ hoặc cùng phân kỳ}.}
\]

Do tỷ số gần một hằng số dương hữu hạn, hai dãy được chặn qua lại bằng các bội dương ở phần đuôi. Kết luận theo từ so sánh trực tiếp.

Ví dụ,

\[
a_n=\frac{3n+1}{n^3+2},
\qquad b_n=\frac1{n^2}.
\]

Ta có

\[
\frac{a_n}{b_n}=\frac{3n^3+n^2}{n^3+2}\to3.
\]

Chuỗi \(\sum b_n\) hội tụ, nên \(\sum a_n\) hội tụ.

Với

\[
a_n=\frac{n+1}{n^2+1},\qquad b_n=\frac1n,
\]

tỷ số tiến về \(1\), nên chuỗi phân kỳ như chuỗi điều hòa.

Nếu giới hạn bằng \(0\), bằng \(+\infty\) hoặc không tồn tại, không được dùng nguyên kết luận hai chuỗi cùng tính chất của phiên bản trên. Có thể vẫn suy ra điều gì đó bằng so sánh một phía, nhưng phải lập luận đúng chiều.

## 9. Tiêu chuẩn tỷ số

Giả sử các số hạng khác không từ một chỉ số trở đi và giới hạn

\[
L=\lim_{n\to\infty}\left|\frac{a_{n+1}}{a_n}\right|
\]

tồn tại. Khi đó:

| Giá trị \(L\) | Kết luận |
|---|---|
| \(L<1\) | Chuỗi hội tụ tuyệt đối |
| \(L>1\), kể cả giới hạn vô hạn | Chuỗi phân kỳ vì số hạng không tiến về không |
| \(L=1\) | Chưa có kết luận |

Khi \(L<1\), có thể chọn \(q\) với \(L<q<1\). Từ một chỉ số trở đi, \(|a_{n+1}|\le q|a_n|\), nên đuôi độ lớn được chặn bởi một chuỗi hình học.

Ví dụ,

\[
a_n=\frac{2^n}{n!}
\]

cho

\[
\left|\frac{a_{n+1}}{a_n}\right|=\frac2{n+1}\to0,
\]

nên chuỗi hội tụ tuyệt đối.

Tiêu chuẩn tỷ số thường thuận tiện khi có giai thừa hoặc tích liên tiếp, vì nhiều thừa số triệt tiêu khi chia hai số hạng kề nhau.

Phải lấy trị tuyệt đối. Nếu dùng trực tiếp tỷ số âm, có thể mắc lỗi như cho rằng tỷ số \(-2\) “nhỏ hơn \(1\)” nên \(\sum(-2)^n\) hội tụ; thực tế độ lớn số hạng tăng.

## 10. Tiêu chuẩn căn

Giả sử giới hạn

\[
L=\lim_{n\to\infty}\sqrt[n]{|a_n|}
\]

tồn tại. Khi đó:

- Nếu \(L<1\), chuỗi hội tụ tuyệt đối.
- Nếu \(L>1\), chuỗi phân kỳ.
- Nếu \(L=1\), chưa có kết luận.

Nếu \(L<1\), chọn \(q\) với \(L<q<1\); với \(n\) đủ lớn, \(|a_n|\le q^n\). Ta lại so sánh với một chuỗi hình học.

Ví dụ,

\[
a_n=\left(\frac{2n+1}{3n+4}\right)^n
\]

cho

\[
\sqrt[n]{|a_n|}=\frac{2n+1}{3n+4}\to\frac23<1.
\]

Chuỗi hội tụ tuyệt đối. Tiêu chuẩn căn thường tiện khi toàn bộ biểu thức được nâng lên lũy thừa \(n\).

### Vì sao kết quả bằng 1 không quyết định được?

Với các chuỗi \(\sum1/n\) và \(\sum1/n^2\), cả giới hạn tỷ số lẫn giới hạn căn đều bằng \(1\). Nhưng chuỗi đầu phân kỳ, chuỗi sau hội tụ. Kết quả bằng \(1\) cho biết tiêu chuẩn này chưa phân biệt được hai tốc độ giảm, không phải một kết luận hội tụ hay phân kỳ.

Nếu giới hạn trong một tiêu chuẩn không tồn tại, phiên bản được phát biểu bằng giới hạn ở đây không áp dụng; cần một tiêu chuẩn khác hoặc một dạng tổng quát hơn có điều kiện riêng.

## 11. Hội tụ tuyệt đối và hội tụ có điều kiện

Chuỗi \(\sum a_n\) **hội tụ tuyệt đối** nếu

\[
\sum_{n=1}^{\infty}|a_n|
\]

hội tụ.

Hội tụ tuyệt đối kéo theo hội tụ thông thường. Có thể thấy qua điều kiện Cauchy:

\[
\left|\sum_{k=n+1}^{m}a_k\right|
\le\sum_{k=n+1}^{m}|a_k|.
\]

Nếu mọi tổng đuôi của độ lớn đều nhỏ, tổng đuôi có dấu cũng nhỏ.

Chuỗi **hội tụ có điều kiện** nếu \(\sum a_n\) hội tụ nhưng \(\sum|a_n|\) phân kỳ. Sự hội tụ khi ấy phụ thuộc vào sự bù trừ giữa các dấu.

Ví dụ,

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}{n^2}
\]

hội tụ tuyệt đối vì \(\sum1/n^2\) hội tụ. Trong khi đó, chuỗi điều hòa đan dấu

\[
\sum_{n=1}^{\infty}\frac{(-1)^{n-1}}n
\]

hội tụ có điều kiện theo tiêu chuẩn ở mục tiếp theo, vì tổng độ lớn chính là chuỗi điều hòa phân kỳ.

Không được suy rằng một chuỗi phân kỳ chỉ vì chuỗi trị tuyệt đối của nó phân kỳ. Kết luận khi đó chỉ là chuỗi không hội tụ tuyệt đối; vẫn cần xét khả năng hội tụ có điều kiện.

## 12. Tiêu chuẩn Leibniz cho chuỗi đan dấu

Xét

\[
\sum_{n=1}^{\infty}(-1)^{n-1}b_n,
\]

với

\[
b_n\ge0,\qquad b_{n+1}\le b_n,\qquad b_n\to0.
\]

Khi đó chuỗi hội tụ. Đây là tiêu chuẩn Leibniz.

Ý tưởng là các tổng riêng chẵn tạo một dãy không giảm, các tổng riêng lẻ tạo một dãy không tăng, hai dãy kẹp nhau. Khoảng cách giữa một tổng lẻ và tổng chẵn kề nó bằng một số hạng \(b_n\to0\), nên chúng tiến đến cùng một giới hạn.

Điều kiện chỉ cần đúng từ một chỉ số đủ lớn để kết luận hội tụ, vì hữu hạn số hạng đầu không ảnh hưởng. Khi dùng chặn phần dư dưới đây, phải chọn \(N\) đã nằm trong vùng có tính đan dấu và giảm như yêu cầu.

### Chặn sai số Leibniz

Trong trường hợp các điều kiện đúng từ đầu,

\[
\boxed{|R_N|\le b_{N+1}.}
\]

Tổng \(S\) nằm giữa hai tổng riêng kề nhau \(S_N,S_{N+1}\). Phần dư có cùng dấu với số hạng đầu tiên bị bỏ nếu phần dư khác không.

Với chuỗi điều hòa đan dấu,

\[
|R_N|\le\frac1{N+1}.
\]

Muốn sai số không vượt quá \(10^{-3}\), đủ chọn \(N+1\ge1000\).

### Đan dấu và số hạng tiến về không vẫn chưa đủ

Nếu bỏ điều kiện giảm của độ lớn, có thể mất kết luận. Đặt

\[
a_{2k-1}=\frac1k,
\qquad a_{2k}=-\frac1{k^2}.
\]

Dấu luân phiên và mọi số hạng tiến về không. Nhưng

\[
S_{2N}=\sum_{k=1}^{N}\frac1k-
\sum_{k=1}^{N}\frac1{k^2}\to+\infty.
\]

Chuỗi phân kỳ. Tiêu chuẩn Leibniz là một bộ giả thiết cụ thể, không chỉ là nhận diện dấu cộng trừ xen kẽ.

## 13. Thứ tự cộng và việc nhóm số hạng

Với chuỗi hội tụ tuyệt đối, thay đổi thứ tự các số hạng vẫn giữ tổng. Với chuỗi chỉ hội tụ có điều kiện, đổi thứ tự có thể làm đổi tổng hoặc phá tính hội tụ. Vì vậy, một phép biến đổi trông giống đại số hữu hạn có thể cần thêm giả thiết khi chuyển sang vô hạn.

Nếu chuỗi đã hội tụ, nhóm các số hạng liên tiếp thành những khối hữu hạn, không đổi thứ tự, vẫn giữ tổng: các tổng riêng theo cuối khối là một dãy con của dãy tổng riêng hội tụ.

Chiều ngược không đúng. Chuỗi

\[
1-1+1-1+\cdots
\]

có tổng riêng luân phiên \(1,0\), nên phân kỳ. Việc đặt ngoặc

\[
(1-1)+(1-1)+\cdots
\]

chỉ giữ các tổng riêng chẵn, đều bằng không; nó không làm dãy tổng riêng ban đầu hội tụ.

Trong một chương trình cộng hữu hạn, thay thứ tự phép cộng dấu phẩy động còn có thể làm đổi sai số làm tròn ngay cả khi chuỗi toán học hội tụ tuyệt đối. Tính chất của chuỗi vô hạn và tính ổn định của một cách cộng hữu hạn là hai vấn đề liên quan nhưng khác nhau.

## 14. Chọn tiêu chuẩn theo cấu trúc số hạng

Có thể dùng một luồng lựa chọn sau, không cần áp mọi tiêu chuẩn cho mọi bài:

```mermaid
flowchart TD
    A["Xét số hạng aₙ"] --> B["aₙ có tiến về 0 không?"]
    B -->|"Không"| D["Chuỗi phân kỳ"]
    B -->|"Có"| C["Nhận dạng cấu trúc"]
    C --> G["Hình học hoặc triệt tiêu: tìm tổng riêng"]
    C --> P["Dương, gần lũy thừa n: so sánh hoặc tích phân"]
    C --> F["Giai thừa: thử tỷ số"]
    C --> R["Lũy thừa n: thử căn"]
    C --> S["Đổi dấu: xét tuyệt đối, rồi Leibniz nếu phù hợp"]
```

Một số mẫu thường gặp:

| Dạng số hạng | Công cụ thường thuận tiện |
|---|---|
| \(r^n\) | Chuỗi hình học |
| Hiệu \(b_n-b_{n+1}\) | Tổng riêng rút gọn |
| Phân thức theo \(n\) | So sánh giới hạn với chuỗi \(p\) |
| \(c^n/n!\) | Tỷ số |
| \((u_n)^n\) | Căn |
| \((-1)^{n-1}b_n\) | Xét tuyệt đối hoặc Leibniz |
| Hàm dương giảm có nguyên hàm dễ xét | Tiêu chuẩn tích phân |

Đây là gợi ý lựa chọn, không thay thế kiểm tra giả thiết. Nếu tỷ số cho \(L=1\), nên chuyển công cụ thay vì cố biến kết quả đó thành một kết luận.

## 15. Từ hội tụ đến một phép tính hữu hạn có kiểm soát

Biết chuỗi hội tụ chưa đủ để quyết định số số hạng cần cộng. Cần một chặn phần dư thích hợp:

| Cấu trúc | Chặn hoặc công thức phần dư |
|---|---|
| \(\sum_{n=1}^{\infty}2^{-n}\) | \(R_N=2^{-N}\) |
| \(\sum_{n=1}^{\infty}1/(n(n+1))\) | \(R_N=1/(N+1)\) |
| Chuỗi dương theo tiêu chuẩn tích phân | \(R_N\le\int_N^{\infty}f(x)\,dx\) |
| Chuỗi đan dấu thỏa Leibniz | \(|R_N|\le b_{N+1}\) |

Nếu biết từ chỉ số \(N\) trở đi,

\[
|a_{n+1}|\le q|a_n|,\qquad 0\le q<1,
\]

thì có thể chặn đuôi bằng một chuỗi hình học:

\[
\boxed{|R_N|\le\sum_{n=N+1}^{\infty}|a_n|
\le\frac{|a_{N+1}|}{1-q}.}
\]

Điều kiện phải áp dụng cho toàn phần đuôi, không chỉ là một tỷ số quan sát được ở một bước.

Trong phân tích chi phí, một quá trình chỉ giữ **một** bài toán con có kích thước giảm một nửa và chi phí ở mỗi bước tỷ lệ với kích thước có tổng được chặn bởi

\[
cn+c\frac n2+c\frac n4+\cdots\le2cn.
\]

Tổng hình học giải thích vì sao nhiều mức xử lý trong tình huống này vẫn cho tổng bậc \(n\). Nếu mỗi bước sinh nhiều bài toán con, số lượng phần việc ở mỗi mức thay đổi và phải lập lại tổng chi phí đúng theo cấu trúc đó.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| \(a_n\to0\) thì chuỗi hội tụ | Đây chỉ là điều kiện cần |
| Chuỗi phân kỳ nghĩa là tổng tiến về \(+\infty\) | Có thể dao động hoặc không có giới hạn theo cách khác |
| Nhỏ hơn một chuỗi phân kỳ thì cũng phân kỳ | Cần đúng chiều so sánh để suy kết luận |
| Tỷ số hoặc căn bằng \(1\) nghĩa là phân kỳ | Hai tiêu chuẩn chưa cho kết luận tại biên này |
| Dùng tỷ số có dấu thay cho trị tuyệt đối | Độ lớn mới là đại lượng dùng trong tiêu chuẩn tỷ số |
| Đan dấu và tiến về không là đủ | Cần thêm giả thiết như độ lớn không tăng trong Leibniz |
| Chuỗi trị tuyệt đối phân kỳ thì chuỗi gốc phân kỳ | Chuỗi gốc có thể hội tụ có điều kiện |
| Tiêu chuẩn hội tụ luôn cho biết tổng | Nhiều tiêu chuẩn chỉ xác định tồn tại giới hạn hữu hạn |
| Số hạng tiếp theo nhỏ luôn chặn được sai số | Chặn một số hạng áp dụng cho Leibniz dưới các giả thiết cụ thể |
| Có thể đổi thứ tự mọi chuỗi như tổng hữu hạn | Chuỗi hội tụ có điều kiện có thể thay đổi kết quả khi sắp lại |
| Cộng nhiều số hạng luôn đủ để bảo đảm sai số nhỏ | Cần chặn phần dư và xét thêm sai số số học |

## 17. Bài tập tự kiểm tra

### Bài 1: Điều kiện số hạng

Xét tính hội tụ của \(\sum_{n=1}^{\infty}(n+2)/(2n+1)\).

**Lời giải:** Số hạng tiến về \(1/2\ne0\), nên chuỗi phân kỳ. Không cần dùng tiêu chuẩn phức tạp hơn.

### Bài 2: Chuỗi hình học và phần dư

Tính tổng \(\sum_{n=1}^{\infty}(1/3)^{n-1}\) và phần dư sau \(N\) số hạng.

**Lời giải:** Tổng bằng \(1/(1-1/3)=3/2\). Vì \(S_N=(3/2)(1-3^{-N})\), nên \(R_N=(3/2)3^{-N}\).

### Bài 3: So sánh giới hạn

Xét \(\sum_{n=1}^{\infty}(5n^2+1)/(n^4+3)\).

**Lời giải:** So với \(b_n=1/n^2\), tỷ số tiến về \(5\), một số dương hữu hạn. Chuỗi hội tụ như chuỗi \(p\) với \(p=2\).

### Bài 4: Tiêu chuẩn tỷ số

Xét \(\sum_{n=1}^{\infty}3^n/n!\).

**Lời giải:** Tỷ số độ lớn hai số hạng kề nhau bằng \(3/(n+1)\to0<1\), nên hội tụ tuyệt đối.

### Bài 5: Kết quả biên không quyết định

Vì sao giới hạn tỷ số bằng \(1\) của \(a_n=1/n^3\) không chứng minh chuỗi phân kỳ?

**Lời giải:** Tiêu chuẩn tỷ số không kết luận khi giới hạn bằng \(1\). Dùng tiêu chuẩn chuỗi \(p\), ta có \(p=3>1\), nên chuỗi hội tụ.

### Bài 6: Hội tụ có điều kiện

Xét \(\sum_{n=1}^{\infty}(-1)^{n-1}/\sqrt n\).

**Lời giải:** Độ lớn \(1/\sqrt n\) giảm về không, nên Leibniz cho hội tụ. Chuỗi độ lớn là chuỗi \(p\) với \(p=1/2\), phân kỳ. Vì vậy chuỗi hội tụ có điều kiện.

### Bài 7: Chặn phần dư bằng tích phân

Với \(\sum_{n=1}^{\infty}1/n^3\), tìm một điều kiện đủ trên \(N\) để phần dư không vượt quá \(10^{-4}\).

**Lời giải:**

\[
R_N\le\int_N^{\infty}x^{-3}\,dx=\frac1{2N^2}.
\]

Cần \(N^2\ge5000\). Có thể chọn \(N=71\), vì \(71^2=5041\).

### Bài 8: Sai số đan dấu

Một chuỗi đan dấu có độ lớn giảm về không và \(b_{N+1}\le10^{-5}\). Có thể kết luận gì về tổng riêng \(S_N\)?

**Lời giải:** Theo chặn Leibniz, \(|S-S_N|\le10^{-5}\), với điều kiện \(N\) đã ở vùng mà các giả thiết đan dấu và giảm đều đúng. Đây là chặn sai số cắt chuỗi.

## 18. Những điểm cần ghi nhớ

Hội tụ của chuỗi là hội tụ của dãy tổng riêng. Số hạng tiến về không là kiểm tra cần đầu tiên, nhưng không đủ. Với chuỗi không âm, so sánh và tích phân thường là công cụ chính; giai thừa và lũy thừa theo \(n\) thường phù hợp với tỷ số và căn.

Với chuỗi đổi dấu, cần phân biệt hội tụ tuyệt đối với hội tụ có điều kiện. Tiêu chuẩn Leibniz cho một bộ giả thiết đủ và một chặn phần dư đơn giản, nhưng không áp dụng cho mọi chuỗi có dấu xen kẽ.

Khi dùng chuỗi trong tính toán, cần đi tiếp từ kết luận hội tụ đến chặn phần dư. Chỉ khi biết phần bị bỏ nhỏ đến mức nào, tổng hữu hạn mới đi kèm một bảo đảm sai số rõ ràng.