# Phân biệt hội tụ gần chắc chắn, theo xác suất và theo phân phối

Khi số lần thử tăng, một đại lượng ngẫu nhiên có thể tiến gần một giá trị theo nhiều nghĩa khác nhau. Ta có thể muốn kiểm soát cả lịch sử quan sát, xác suất sai số tại từng cỡ mẫu, hoặc chỉ hình dạng phân phối của đại lượng. Ba mục tiêu này dẫn đến ba khái niệm hội tụ khác nhau.

**Hội tụ gần chắc chắn**, **hội tụ theo xác suất** và **hội tụ theo phân phối** có quan hệ kéo theo nhưng không thể dùng thay thế tùy ý. Hiểu đúng định nghĩa giúp đọc luật số lớn, định lý giới hạn trung tâm và các bảo đảm xác suất trong phân tích thuật toán.

## 1. Một dãy biến ngẫu nhiên có hai cách nhìn

Xét dãy \(X_1,X_2,\ldots\) và một biến ngẫu nhiên mục tiêu X. Khi cùng xác định trên một không gian xác suất, ta có hai cách quan sát:

- Giữ n cố định và xem phân phối của \(X_n\) qua các kết quả ngẫu nhiên khác nhau.
- Giữ một kết quả sơ cấp \(\omega\) cố định và xem dãy số \(X_1(\omega),X_2(\omega),\ldots\).

Cách thứ hai mô tả một **lịch sử** hay một đường đi của dãy. Một định lý có thể kiểm soát từng cỡ mẫu theo xác suất mà chưa kiểm soát cả lịch sử với cùng mức độ.

Hội tụ gần chắc chắn và theo xác suất cần một mô hình chung để so sánh \(X_n\) với X trên cùng kết quả \(\omega\). Hội tụ theo phân phối chỉ so sánh các phân bố, nên có thể được phát biểu ngay cả khi những biến đang xét không được xây dựng trên cùng một không gian xác suất.

## 2. Hội tụ gần chắc chắn

Ta nói \(X_n\) hội tụ gần chắc chắn về X, ký hiệu:

\[
X_n\xrightarrow{a.s.}X,
\]

nếu:

\[
\boxed{
P\left(\left\{\omega:
\lim_{n\to\infty}X_n(\omega)=X(\omega)
\right\}\right)=1.
}
\]

Ký hiệu a.s. viết tắt của *almost surely*. Khái niệm này cũng được gọi là hội tụ gần như chắc chắn.

Trên một tập kết quả có xác suất 1, dãy số theo từng lịch sử hội tụ theo nghĩa giải tích thông thường. Nghĩa là với mỗi \(\varepsilon>0\), có một chỉ số N sao cho mọi \(n\ge N\) đều thỏa:

\[
|X_n(\omega)-X(\omega)|<\varepsilon.
\]

N có thể phụ thuộc \(\omega\) và \(\varepsilon\). Không bắt buộc có một N chung áp dụng cho mọi lịch sử.

### 2.1. Ví dụ những sai lệch co về một vùng xác suất 0

Cho U đều trên \([0,1]\), đặt:

\[
X_n=\mathbf 1_{\{U<1/n\}}.
\]

Với mọi \(u>0\), khi n đủ lớn thì \(1/n<u\), nên \(X_n(u)=0\) mãi từ đó về sau. Chỉ tại \(u=0\), dãy luôn bằng 1, nhưng \(P(U=0)=0\).

Do đó:

\[
X_n\xrightarrow{a.s.}0.
\]

Hội tụ gần chắc chắn cho phép một tập ngoại lệ có xác suất 0; nó không có nghĩa phải hội tụ tại mọi điểm của không gian mẫu.

## 3. Hội tụ theo xác suất

Ta nói \(X_n\) hội tụ theo xác suất về X, ký hiệu:

\[
X_n\xrightarrow{P}X,
\]

nếu với mọi \(\varepsilon>0\):

\[
\boxed{
\lim_{n\to\infty}P(|X_n-X|>\varepsilon)=0.
}
\]

Mỗi sai số cố định \(\varepsilon\) trở nên ít có khả năng bị vượt khi n tăng. Không yêu cầu cùng những lịch sử bị sai lệch ở mọi n.

Dùng dấu \(\ge\varepsilon\) thay cho \(>\varepsilon\) trong định nghĩa cho một khái niệm tương đương khi yêu cầu đúng với mọi \(\varepsilon>0\). Nhưng trong phép tính tại một ngưỡng cụ thể, hai biến cố vẫn có thể khác nhau.

### 3.1. Ví dụ trung bình mẫu

Nếu \(X_1,\ldots,X_n\) là các quan sát độc lập, cùng kỳ vọng \(\mu\), cùng phương sai hữu hạn \(\sigma^2\), thì:

\[
P(|\bar X_n-\mu|>\varepsilon)
\le\frac{\sigma^2}{n\varepsilon^2}\to0.
\]

Vì thế:

\[
\bar X_n\xrightarrow{P}\mu.
\]

Đây là dạng kết luận của luật số lớn yếu. Một cận xác suất tại từng n như trên chứng minh hội tụ theo xác suất; để kết luận gần chắc chắn cần một lập luận hoặc định lý phù hợp khác.

## 4. Hội tụ theo phân phối

Gọi:

\[
F_n(t)=P(X_n\le t),
\qquad F(t)=P(X\le t).
\]

Ta nói \(X_n\) hội tụ theo phân phối về X, ký hiệu:

\[
X_n\xrightarrow{d}X,
\]

nếu:

\[
\boxed{F_n(t)\longrightarrow F(t)}
\]

ở mọi điểm t mà F liên tục. Ký hiệu d viết tắt của *distribution*.

Định nghĩa nói rằng phân phối của \(X_n\) tiến gần phân phối của X. Nó không nói giá trị \(X_n(\omega)\) gần \(X(\omega)\) trên cùng một lịch sử.

### 4.1. Vì sao chỉ yêu cầu tại điểm liên tục của F?

Xét dãy hằng \(X_n=1/n\) và giới hạn hằng X bằng 0. Rõ ràng \(X_n\to0\) theo nghĩa số học, do đó cũng gần chắc chắn.

Nhưng tại t bằng 0:

\[
F_n(0)=0,
\qquad F(0)=1.
\]

CDF của giới hạn nhảy tại 0, nên không thể yêu cầu hội tụ CDF ở điểm đó. Tại mọi t khác 0:

- Nếu \(t<0\), cả hai CDF bằng 0.
- Nếu \(t>0\), \(F_n(t)=1\) khi n đủ lớn, bằng F(t).

Dãy vẫn hội tụ theo phân phối về 0. Điều kiện “tại điểm liên tục” bảo đảm định nghĩa xử lý đúng những khối xác suất đang tiến về một vị trí.

### 4.2. Phân phối giới hạn không phải một lịch sử giới hạn

Định lý giới hạn trung tâm thường có dạng:

\[
\frac{\sqrt n(\bar X_n-\mu)}\sigma
\xrightarrow{d}\mathcal N(0,1).
\]

Ký hiệu này nói các phân phối của sai số chuẩn hóa tiến tới phân phối chuẩn tắc. Nó không tự khẳng định những sai số trên một lịch sử cùng tiến đến một giá trị ngẫu nhiên chuẩn cụ thể đã được ghép với chúng.

## 5. Quan hệ kéo theo

Ba kiểu hội tụ thỏa:

\[
\boxed{
X_n\xrightarrow{a.s.}X
\Longrightarrow
X_n\xrightarrow{P}X
\Longrightarrow
X_n\xrightarrow{d}X.
}
\]

```mermaid
flowchart LR
    A["Gần chắc chắn"] --> B["Theo xác suất"]
    B --> C["Theo phân phối"]
```

Những mũi tên là các định lý, không phải các tương đương. Các chiều ngược lại không đúng nói chung.

### 5.1. Vì sao gần chắc chắn kéo theo theo xác suất?

Với \(\varepsilon>0\), đặt:

\[
A_n=\{|X_n-X|>\varepsilon\},
\qquad B_N=\bigcup_{n\ge N}A_n.
\]

\(B_N\) là biến cố “còn ít nhất một sai lệch lớn từ thời điểm N trở đi”. Các \(B_N\) giảm dần theo N.

Nếu hội tụ gần chắc chắn, xác suất sai lệch lớn xảy ra vô hạn lần bằng 0. Vì vậy:

\[
P\left(\bigcap_{N=1}^{\infty}B_N\right)=0.
\]

Tính liên tục từ trên của xác suất cho \(P(B_N)\to0\). Do \(A_N\subseteq B_N\):

\[
P(A_N)\le P(B_N)\to0.
\]

Đó là hội tụ theo xác suất.

### 5.2. Vì sao theo xác suất kéo theo theo phân phối?

Với mọi \(\varepsilon>0\):

\[
F(t-\varepsilon)-P(|X_n-X|>\varepsilon)
\le F_n(t)
\]

và:

\[
F_n(t)\le F(t+\varepsilon)+P(|X_n-X|>\varepsilon).
\]

Chẳng hạn, nếu \(X_n\le t\) và sai số không vượt \(\varepsilon\), thì \(X\le t+\varepsilon\), giải thích cận trên.

Cho n tăng, hai xác suất sai số tiến về 0. Sau đó cho \(\varepsilon\) giảm về 0. Nếu F liên tục tại t, hai cận tiến về cùng F(t), nên \(F_n(t)\to F(t)\).

## 6. Phản ví dụ: theo phân phối nhưng không theo xác suất

Cho X nhận \(-1\) và 1 với xác suất bằng nhau. Đặt:

\[
X_n=-X\qquad\text{với mọi }n.
\]

Mỗi \(X_n\) có đúng cùng phân phối với X, nên hiển nhiên:

\[
X_n\xrightarrow{d}X.
\]

Nhưng:

\[
|X_n-X|=2
\]

với xác suất 1. Do đó:

\[
P(|X_n-X|>1)=1
\]

ở mọi n. Dãy không hội tụ theo xác suất về X.

Dãy này thực ra hội tụ gần chắc chắn về \(-X\), vì nó hằng theo n. Điều không đúng là kết luận nó hội tụ theo xác suất về **X đã được chỉ định làm mục tiêu**.

Ví dụ cho thấy phân phối chỉ mô tả tần suất các giá trị, không ghi cách X và \(X_n\) được ghép với nhau trên cùng kết quả. Hai biến có cùng phân phối không bắt buộc bằng nhau hoặc gần nhau.

## 7. Phản ví dụ: theo xác suất nhưng không gần chắc chắn

Cho U đều trên \([0,1)\). Xây dãy các khoảng theo từng khối:

| Khối | Các khoảng được xét liên tiếp |
|---|---|
| Độ dài 1 | \([0,1)\) |
| Độ dài \(1/2\) | \([0,1/2),[1/2,1)\) |
| Độ dài \(1/4\) | \([0,1/4),[1/4,1/2),[1/2,3/4),[3/4,1)\) |
| Độ dài \(1/8\) | Tám khoảng liên tiếp phủ \([0,1)\) |
| ... | ... |

Mỗi \(X_n\) là chỉ báo U nằm trong khoảng đang được xét ở vị trí n. Chính xác, với:

\[
n=2^m+j,\qquad m=0,1,2,\ldots,
\quad j=0,\ldots,2^m-1,
\]

đặt:

\[
X_n=\mathbf 1_{\{j/2^m\le U<(j+1)/2^m\}}.
\]

### 7.1. Có hội tụ theo xác suất về 0

Trong khối m, mỗi khoảng có độ dài \(2^{-m}\), nên:

\[
P(X_n=1)=2^{-m}.
\]

Khi n tăng, m cũng tăng và xác suất này tiến về 0. Vì \(X_n\) chỉ nhận 0 và 1:

\[
X_n\xrightarrow{P}0.
\]

### 7.2. Không hội tụ gần chắc chắn về 0

Giữ một giá trị \(u\in[0,1)\). Trong **mỗi khối**, u nằm trong đúng một khoảng, nên có một vị trí cho \(X_n(u)=1\). Vì có vô hạn khối, dãy nhận 1 vô hạn lần.

Trong mỗi khối từ m bằng 1 trở đi, cũng có những khoảng không chứa u, nên dãy nhận 0 vô hạn lần. Do đó:

\[
\limsup_nX_n(u)=1,
\qquad\liminf_nX_n(u)=0.
\]

Dãy không hội tụ tại bất kỳ u nào trong không gian này. Xác suất tập lịch sử hội tụ về 0 bằng 0, dù xác suất sai lệch tại từng n lại tiến về 0.

Ví dụ thể hiện khác biệt về lượng từ: mỗi thời điểm có ít lịch sử sai lệch không có nghĩa một lịch sử cụ thể chỉ sai lệch hữu hạn lần. Những vùng sai lệch có thể di chuyển qua toàn không gian.

## 8. Trường hợp đặc biệt: giới hạn là một hằng số

Nếu c là hằng số, ta có:

\[
\boxed{X_n\xrightarrow{d}c
\iff X_n\xrightarrow{P}c.}
\]

Chiều theo xác suất kéo theo theo phân phối đã biết. Với chiều còn lại, CDF của c bằng 0 bên trái c và bằng 1 từ c trở đi.

Với mọi \(\varepsilon>0\), các điểm \(c-\varepsilon\), \(c+\varepsilon\) là điểm liên tục của CDF giới hạn. Do hội tụ theo phân phối:

\[
F_n(c-\varepsilon)\to0,
\qquad F_n(c+\varepsilon)\to1.
\]

Mặt khác:

\[
P(|X_n-c|>\varepsilon)
\le F_n(c-\varepsilon)+1-F_n(c+\varepsilon)\to0.
\]

Vì vậy có hội tụ theo xác suất.

Trường hợp hằng số là một ngoại lệ quan trọng đối với việc đảo mũi tên. Tuy nhiên, từ hội tụ theo xác suất về c vẫn không được suy ra gần chắc chắn, như phản ví dụ các khoảng di chuyển ở phần trước.

## 9. Hội tụ của biến không tự bảo đảm hội tụ kỳ vọng

Cho U đều trên \([0,1]\), đặt:

\[
Y_n=n\mathbf 1_{\{U<1/n\}}.
\]

Với mọi \(u>0\), Y_n bằng 0 khi n đủ lớn. Vì \(P(U=0)=0\):

\[
Y_n\xrightarrow{a.s.}0.
\]

Do đó cũng hội tụ theo xác suất và theo phân phối về 0. Nhưng:

\[
\mathbb E[Y_n]=n\cdot\frac1n=1
\]

với mọi n, không tiến về \(\mathbb E[0]=0\).

Những giá trị khác 0 ngày càng hiếm, nhưng độ lớn của chúng tăng đúng mức để giữ đóng góp kỳ vọng bằng 1. Kể cả kiểu hội tụ mạnh nhất trong ba kiểu đang xét cũng chưa tự loại được hiện tượng này.

Muốn chuyển giới hạn qua kỳ vọng, cần giả thiết bổ sung. Ví dụ, định lý hội tụ bị chặn theo một biến khả tích bảo đảm:

- \(Y_n\to Y\) gần chắc chắn.
- Có biến không âm Z với \(\mathbb E[Z]<\infty\) và \(|Y_n|\le Z\) gần như chắc chắn cho mọi n.

Khi đó \(\mathbb E[Y_n]\to\mathbb E[Y]\). Đây là một định lý về điều kiện bổ sung, không phải hệ quả vô điều kiện của ký hiệu hội tụ.

Trong phân tích thuật toán, việc xác suất của một trường hợp tốn kém tiến về 0 chưa đủ bảo đảm chi phí kỳ vọng tiến về 0. Cần xét cả xác suất lẫn độ lớn của chi phí.

## 10. Phép biến đổi liên tục giữ kiểu hội tụ

Nếu g là hàm liên tục, những dạng hội tụ sau được bảo toàn:

\[
X_n\xrightarrow{a.s.}X
\Longrightarrow g(X_n)\xrightarrow{a.s.}g(X),
\]

\[
X_n\xrightarrow{P}X
\Longrightarrow g(X_n)\xrightarrow{P}g(X),
\]

\[
X_n\xrightarrow{d}X
\Longrightarrow g(X_n)\xrightarrow{d}g(X).
\]

Một phiên bản tổng quát chỉ cần g liên tục tại X với xác suất 1. Điều kiện về tính liên tục có ý nghĩa thực sự.

Ví dụ, \(X_n=1/n\to0\) gần chắc chắn, nhưng với:

\[
g(x)=\mathbf 1_{\{x>0\}},
\]

ta có \(g(X_n)=1\) ở mọi n, còn \(g(0)=0\). Hàm g gián đoạn tại giá trị giới hạn, nên không được áp dụng nguyên quy tắc trên.

Các phép phân loại bằng ngưỡng thường dùng hàm chỉ báo gián đoạn. Khi suy ra hội tụ của xác suất vượt ngưỡng từ hội tụ theo phân phối, cần kiểm tra giới hạn không có khối xác suất ở ngưỡng tương ứng.

## 11. Các phân phối biên hội tụ chưa đủ cho phép cộng tùy ý

Nếu \(X_n\to X\) và \(Y_n\to Y\) theo xác suất trên cùng không gian, thì:

\[
X_n+Y_n\xrightarrow{P}X+Y.
\]

Có thể chứng minh bằng bất đẳng thức tam giác và cận hợp cho hai sai số.

Nếu chỉ biết từng dãy hội tụ theo phân phối, ta còn thiếu thông tin về quan hệ giữa hai thành phần. Các phân phối biên không xác định phân phối tổng.

Ví dụ, cho X nhận \(-1\), 1 đều nhau, đặt \(Y_n=(-1)^nX\). Dãy X hằng theo n có cùng phân phối ở mọi thời điểm; Y_n cũng có cùng phân phối với X ở mọi n. Nhưng:

\[
X+Y_n=
\begin{cases}
2X,&n\text{ chẵn},\\
0,&n\text{ lẻ}.
\end{cases}
\]

Phân phối của tổng luân phiên giữa hai phân phối khác nhau, nên không hội tụ theo phân phối. Muốn cộng các giới hạn phân phối theo cách tổng quát, phải kiểm soát phân phối chung hoặc có điều kiện bổ sung thích hợp.

## 12. Nhận diện kiểu hội tụ trong bài toán khoa học máy tính

| Câu hỏi hoặc kết quả | Kiểu hội tụ phù hợp để đọc |
|---|---|
| Sai số của một ước lượng vượt \(\varepsilon\) với xác suất tiến về 0 | Theo xác suất |
| Với xác suất 1, trung bình dọc cả lịch sử tiến về kỳ vọng | Gần chắc chắn |
| Sai số đã chuẩn hóa có phân phối xấp xỉ chuẩn khi kích thước tăng | Theo phân phối |
| Các biểu đồ đầu ra gần nhau về phân bố | Chưa đủ để suy ra theo xác suất trên cùng lịch sử |
| Chi phí kỳ vọng tiến về một giới hạn | Cần điều kiện về kỳ vọng riêng, không chỉ ba kiểu hội tụ trên |

Trong mô phỏng, việc so sánh đường đi giữa các kích thước còn phụ thuộc cách dùng chung nguồn ngẫu nhiên. Hai cách ghép có thể tạo cùng phân phối ở mỗi kích thước nhưng quan hệ giữa các đường đi khác nhau.

Với một thuật toán được tinh chỉnh theo n, phát biểu “đầu ra hội tụ” nên đi kèm:

1. Đại lượng \(X_n\) và giới hạn X là gì.
2. Kiểu hội tụ nào được khẳng định.
3. Giả thiết về không gian xác suất chung hoặc phân phối của từng biến.
4. Chứng minh hoặc định lý nào cho kết luận đó.
5. Có đang suy ra thêm điều gì về kỳ vọng, phần đuôi hoặc biến đổi của đầu ra không.

Ghi đủ những yếu tố này giúp tránh dùng một kết luận về hình dạng phân phối như thể nó là một bảo đảm trên từng lần chạy.

## 13. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đảo mọi mũi tên giữa ba kiểu hội tụ | Các chiều đảo có phản ví dụ | Chỉ dùng chiều kéo theo đã chứng minh |
| Coi cùng phân phối là gần nhau trên cùng lịch sử | Phân phối không chứa cách ghép hai biến | Xét xác suất của chính sai số \(|X_n-X|\) |
| Yêu cầu CDF hội tụ tại mọi điểm | Giới hạn có thể có điểm nhảy | Chỉ yêu cầu tại điểm liên tục của CDF giới hạn |
| Coi xác suất sai lệch nhỏ là sai lệch hữu hạn lần | Vùng sai lệch có thể di chuyển theo n | Phân biệt kiểm soát từng n với cả lịch sử |
| Coi gần chắc chắn là đúng tại mọi kết quả | Có thể có tập ngoại lệ xác suất 0 | Đọc đúng nghĩa của từ gần |
| Coi hội tụ gần chắc chắn tự cho hội tụ kỳ vọng | Các giá trị hiếm có thể tăng rất lớn | Kiểm tra điều kiện khả tích bổ sung |
| Áp dụng hàm gián đoạn mà bỏ qua giá trị giới hạn | Phép biến đổi có thể phá hội tụ | Kiểm tra tính liên tục tại giới hạn |
| Cộng các giới hạn phân phối chỉ từ hai biên | Thiếu quan hệ phụ thuộc chung | Xét hội tụ chung hoặc giả định đủ |
| Coi một mô phỏng hữu hạn chứng minh hội tụ | Định nghĩa là phát biểu khi n tăng vô hạn | Dùng mô phỏng minh họa, chứng minh bằng định lý phù hợp |

## 14. Bài tập tự kiểm tra

### Bài 1: Suy ra các kiểu yếu hơn

Biết \(X_n\xrightarrow{a.s.}X\). Có thể kết luận những kiểu hội tụ nào khác trong bài?

**Lời giải:** Có hội tụ theo xác suất và theo phân phối về X. Chưa tự kết luận hội tụ kỳ vọng.

### Bài 2: CDF tại điểm nhảy

Cho \(X_n=1/n\), X bằng 0. Vì \(F_n(0)=0\) còn \(F(0)=1\), có thể kết luận không hội tụ theo phân phối không?

**Lời giải:** Không. Điểm 0 là điểm gián đoạn của CDF giới hạn. CDF hội tụ tại mọi điểm liên tục, nên có hội tụ theo phân phối.

### Bài 3: Giới hạn hằng

Biết \(X_n\xrightarrow{d}5\). Có thể kết luận hội tụ theo xác suất về 5 không? Có thể tự kết luận gần chắc chắn không?

**Lời giải:** Có hội tụ theo xác suất vì giới hạn là hằng. Không tự kết luận gần chắc chắn.

### Bài 4: Hai biến cùng phân phối

X nhận \(-1\) và 1 đều nhau, \(X_n=-X\). Dãy có hội tụ theo phân phối về X không? Theo xác suất về X thì sao?

**Lời giải:** Có theo phân phối vì mọi \(X_n\) cùng phân phối với X. Không theo xác suất vì \(|X_n-X|=2\) với xác suất 1.

### Bài 5: Giá trị hiếm và kỳ vọng

U đều trên \([0,1]\), \(Y_n=n\mathbf 1_{\{U<1/n\}}\). Dãy hội tụ gần chắc chắn về 0 nhưng kỳ vọng mỗi biến là 1. Điều này mâu thuẫn với định nghĩa hội tụ không?

**Lời giải:** Không. Hội tụ gần chắc chắn kiểm soát giới hạn theo lịch sử, không tự bảo đảm chuyển giới hạn qua kỳ vọng. Độ lớn trên vùng hiếm tăng đủ để giữ kỳ vọng bằng 1.

### Bài 6: Phép biến đổi gián đoạn

Nếu \(X_n=1/n\to0\), dãy \(\mathbf 1_{\{X_n>0\}}\) có hội tụ về \(\mathbf 1_{\{0>0\}}\) không?

**Lời giải:** Không. Vế dãy luôn bằng 1, còn mục tiêu bằng 0. Hàm chỉ báo điều kiện lớn hơn 0 gián đoạn tại giới hạn.

## 15. Các điểm cần ghi nhớ

Hội tụ gần chắc chắn kiểm soát dãy theo từng lịch sử trên một tập xác suất 1. Hội tụ theo xác suất kiểm soát xác suất sai số tại từng cỡ mẫu. Hội tụ theo phân phối chỉ kiểm soát sự tiến gần của các phân bố qua CDF tại điểm liên tục.

Ta luôn có gần chắc chắn kéo theo theo xác suất, rồi kéo theo theo phân phối. Các chiều đảo không đúng nói chung; riêng hội tụ theo phân phối về một hằng số tương đương với hội tụ theo xác suất về hằng số đó.

Những ký hiệu hội tụ không tự cho phép chuyển giới hạn qua kỳ vọng, áp dụng mọi hàm gián đoạn hoặc ghép các giới hạn biên. Mỗi bước suy luận tiếp theo cần giữ đúng điều kiện để kết luận phản ánh chính xác hành vi của đại lượng ngẫu nhiên đang nghiên cứu.