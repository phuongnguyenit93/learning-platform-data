# Phép hội, tuyển, phủ định và nguyên lý đối ngẫu

Hội, tuyển và phủ định là các phép toán nền tảng để ghép các điều kiện logic. Chúng cũng xuất hiện dưới dạng giao, hợp và phần bù của tập hợp. Các luật giữa ba phép toán giúp biến đổi biểu thức mà không đổi ý nghĩa, còn nguyên lý đối ngẫu cho phép tạo ra một đẳng thức đúng mới từ một đẳng thức đã biết.

Bài học phân biệt rõ ba thao tác dễ bị nhầm: phủ định một biểu thức, tạo biểu thức đối ngẫu và biến đổi sang một biểu thức tương đương. Chúng có quan hệ với nhau nhưng không phải cùng một việc.

## 1. Hai giá trị Boolean và các ký hiệu

Trong đại số Boolean hai phần tử, tập giá trị là:

\[
\mathbb B=\{0,1\}.
\]

Ta hiểu 0 là sai và 1 là đúng. Một biến Boolean như \(p\) nhận một trong hai giá trị này.

Ba phép toán chính:

| Phép toán | Ký hiệu | Cách đọc |
|---|---|---|
| Hội | \(p\land q\) | \(p\) và \(q\) |
| Tuyển | \(p\lor q\) | \(p\) hoặc \(q\), theo nghĩa bao hàm |
| Phủ định | \(\neg p\) | Không phải \(p\) |

Trong một số tài liệu, hội viết là \(pq\) hoặc \(p\cdot q\), tuyển viết là \(p+q\), phủ định viết bằng dấu gạch trên. Nếu dùng ký hiệu \(+\) cho tuyển, phải nhớ đây không phải cộng số nguyên: trong Boolean, \(1\lor1=1\), không phải 2.

Bảng chân trị:

| \(p\) | \(q\) | \(p\land q\) | \(p\lor q\) | \(\neg p\) | \(\neg q\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 1 | 1 |
| 0 | 1 | 0 | 1 | 1 | 0 |
| 1 | 0 | 0 | 1 | 0 | 1 |
| 1 | 1 | 1 | 1 | 0 | 0 |

Mỗi phép hội hoặc tuyển là phép toán hai ngôi trên \(\mathbb B\); phủ định là phép toán một ngôi.

## 2. Phép hội: cả hai điều kiện phải đúng

\(p\land q\) đúng khi và chỉ khi cả \(p\) và \(q\) đều đúng.

Ví dụ:

- \(p\): có dữ liệu đầu vào.
- \(q\): cấu hình đã hợp lệ.
- \(p\land q\): có dữ liệu và cấu hình hợp lệ.

Nếu một điều kiện sai, toàn bộ hội sai.

Hai tính chất với hằng:

\[
\boxed{p\land1=p},
\qquad
\boxed{p\land0=0}.
\]

Đối với hội, 1 là phần tử đơn vị, còn 0 là phần tử hấp thụ.

Hội không phải một phép đếm số điều kiện đúng. Khi cả hai đúng, kết quả vẫn là một giá trị Boolean đúng.

## 3. Phép tuyển: ít nhất một điều kiện đúng

\(p\lor q\) đúng khi có ít nhất một trong hai điều kiện đúng, bao gồm trường hợp cả hai cùng đúng.

Ví dụ:

- \(p\): yêu cầu đến từ hàng đợi tự động.
- \(q\): yêu cầu được nhập thủ công.
- \(p\lor q\): có ít nhất một nguồn tạo yêu cầu.

Hai tính chất với hằng:

\[
\boxed{p\lor0=p},
\qquad
\boxed{p\lor1=1}.
\]

Đối với tuyển, 0 là đơn vị và 1 là hấp thụ.

### Tuyển bao hàm khác tuyển loại trừ

Tuyển loại trừ, hay XOR, chỉ đúng khi đúng **chính xác một** trong hai điều kiện. Vì vậy:

\[
1\lor1=1,
\qquad
1\mathbin{\mathrm{XOR}}1=0.
\]

Có thể biểu diễn XOR bằng các phép cơ bản:

\[
p\mathbin{\mathrm{XOR}}q
=(p\land\neg q)\lor(\neg p\land q).
\]

Trong bài, ký hiệu \(\lor\) luôn là tuyển bao hàm. Không được tự diễn giải chữ “hoặc” thành “chỉ được chọn một” nếu mô hình không nêu yêu cầu đó.

## 4. Phép phủ định

Phủ định đảo giá trị Boolean:

\[
\neg0=1,\qquad\neg1=0.
\]

Phủ định hai lần trả lại ban đầu:

\[
\boxed{\neg\neg p=p}.
\]

Các luật phần bù:

\[
\boxed{p\land\neg p=0},
\]

\[
\boxed{p\lor\neg p=1}.
\]

Một điều kiện và phủ định của nó không thể cùng đúng trong mô hình Boolean hai giá trị; ít nhất một trong hai luôn đúng.

### Phạm vi của dấu phủ định

Hai biểu thức:

\[
\neg(p\land q)
\quad\text{và}\quad
(\neg p)\land q
\]

khác nhau. Biểu thức đầu phủ định toàn bộ hội; biểu thức sau chỉ phủ định \(p\).

Với \(p=1,q=0\), biểu thức đầu bằng 1, biểu thức sau bằng 0. Dấu ngoặc là một phần của ý nghĩa, không chỉ để trình bày.

Một quy ước thường dùng là \(\neg\) ưu tiên cao hơn \(\land\), và \(\land\) ưu tiên cao hơn \(\lor\). Khi diễn đạt điều kiện quan trọng hoặc có nhiều tầng, viết ngoặc rõ ràng vẫn giúp tránh nhầm.

## 5. Các luật biến đổi cơ bản

### 5.1. Giao hoán và kết hợp

\[
p\land q=q\land p,
\qquad
p\lor q=q\lor p,
\]

\[
(p\land q)\land r=p\land(q\land r),
\]

\[
(p\lor q)\lor r=p\lor(q\lor r).
\]

Các luật này cho phép đổi thứ tự và đổi cách đặt ngoặc trong một chuỗi toàn hội hoặc toàn tuyển ở mức giá trị Boolean.

### 5.2. Lũy đẳng

\[
\boxed{p\land p=p},
\qquad
\boxed{p\lor p=p}.
\]

Một điều kiện xuất hiện hai lần trong cùng phép hội hoặc tuyển không làm đổi giá trị logic.

### 5.3. Phân phối hai chiều

\[
\boxed{p\land(q\lor r)
=(p\land q)\lor(p\land r)},
\]

\[
\boxed{p\lor(q\land r)
=(p\lor q)\land(p\lor r)}.
\]

Đại số Boolean có cả hai luật phân phối này. Không nên chỉ nhớ phép hội phân phối đối với tuyển theo sự tương tự với nhân phân phối đối với cộng số học.

### 5.4. Hấp thụ

\[
\boxed{p\lor(p\land q)=p},
\]

\[
\boxed{p\land(p\lor q)=p}.
\]

Ví dụ, “\(p\) hoặc đồng thời \(p\) và \(q\)” không mở rộng điều kiện so với \(p\). Luật hấp thụ thường giúp loại những nhánh thừa trong biểu thức.

Phần tử hấp thụ như 0 đối với hội và **luật hấp thụ** giữa hai phép toán là những khái niệm liên quan tên gọi nhưng có phát biểu khác nhau.

## 6. Luật De Morgan: phủ định một biểu thức ghép

Hai luật De Morgan là:

\[
\boxed{\neg(p\land q)=\neg p\lor\neg q},
\]

\[
\boxed{\neg(p\lor q)=\neg p\land\neg q}.
\]

Phủ định “cả hai đều đúng” là “ít nhất một điều kiện sai”. Phủ định “ít nhất một đúng” là “cả hai đều sai”.

Có thể kiểm tra cả hai luật bằng bảng:

| \(p\) | \(q\) | \(\neg(p\land q)\) | \(\neg p\lor\neg q\) | \(\neg(p\lor q)\) | \(\neg p\land\neg q\) |
|---:|---:|---:|---:|---:|---:|
| 0 | 0 | 1 | 1 | 1 | 1 |
| 0 | 1 | 1 | 1 | 0 | 0 |
| 1 | 0 | 1 | 1 | 0 | 0 |
| 1 | 1 | 0 | 0 | 0 | 0 |

Khi đẩy phủ định vào trong ngoặc, phải đồng thời:

1. Đổi hội thành tuyển hoặc tuyển thành hội.
2. Phủ định từng toán hạng.

Chỉ đổi phép toán hoặc chỉ phủ định toán hạng đều có thể sai.

### Ví dụ nhiều tầng

Cho:

\[
E=(p\lor q)\land r.
\]

Khi đó:

\[
\begin{aligned}
\neg E
&=\neg(p\lor q)\lor\neg r\\
&=(\neg p\land\neg q)\lor\neg r.
\end{aligned}
\]

Đây là biểu thức tương đương với **phủ định của \(E\)**, không phải biểu thức tương đương với chính \(E\).

## 7. Nguyên lý đối ngẫu

Trong một biểu thức Boolean, phép tạo **đối ngẫu** thực hiện đồng thời:

\[
\boxed{\land\leftrightarrow\lor},
\qquad
\boxed{0\leftrightarrow1}.
\]

Các biến được giữ nguyên; dấu phủ định vẫn được giữ nguyên tại vị trí tương ứng.

Ký hiệu biểu thức đối ngẫu của \(E\) là \(D(E)\). Quy tắc đệ quy:

\[
D(p)=p,\qquad D(0)=1,\qquad D(1)=0,
\]

\[
D(\neg E)=\neg D(E),
\]

\[
D(E\land F)=D(E)\lor D(F),
\]

\[
D(E\lor F)=D(E)\land D(F).
\]

Nguyên lý đối ngẫu phát biểu:

> Nếu một đẳng thức đại số Boolean đúng, thì đẳng thức thu được bằng cách lấy đối ngẫu cả hai vế cũng đúng.

Phải đổi cả phép toán lẫn hai hằng, và phải áp dụng cho toàn bộ đẳng thức.

### Ví dụ các cặp đối ngẫu

| Đẳng thức | Đẳng thức đối ngẫu |
|---|---|
| \(p\land1=p\) | \(p\lor0=p\) |
| \(p\land0=0\) | \(p\lor1=1\) |
| \(p\land p=p\) | \(p\lor p=p\) |
| \(p\lor(p\land q)=p\) | \(p\land(p\lor q)=p\) |
| \(p\land\neg p=0\) | \(p\lor\neg p=1\) |
| \(\neg(p\land q)=\neg p\lor\neg q\) | \(\neg(p\lor q)=\neg p\land\neg q\) |

Hai luật phân phối cũng tạo thành một cặp đối ngẫu. Vì vậy nhiều định luật xuất hiện theo cặp một cách có hệ thống.

## 8. Đối ngẫu không đồng nghĩa cùng giá trị hoặc phủ định

### 8.1. Biểu thức và đối ngẫu không nhất thiết tương đương

Nếu:

\[
E=p\land q,
\]

thì:

\[
D(E)=p\lor q.
\]

Với \(p=1,q=0\), \(E=0\) còn \(D(E)=1\). Nguyên lý đối ngẫu không nói rằng \(E=D(E)\).

Nó nói một **đẳng thức đúng** được biến thành một **đẳng thức đúng khác** khi cả hai vế được đổi nhất quán.

### 8.2. Đối ngẫu không phải phủ định

Với \(E=p\land q\):

\[
D(E)=p\lor q,
\]

trong khi:

\[
\neg E=\neg p\lor\neg q.
\]

Đối ngẫu giữ biến, còn đẩy phủ định bằng De Morgan làm phủ định các toán hạng.

Với:

\[
E=(p\land\neg q)\lor0,
\]

ta có:

\[
D(E)=(p\lor\neg q)\land1.
\]

Dấu phủ định trên \(q\) vẫn tồn tại; không tự đổi thành \(q\).

### 8.3. Một hằng đúng có thể biến thành một hằng sai

Biểu thức \(p\lor\neg p\) luôn bằng 1. Đối ngẫu của nó là \(p\land\neg p\), luôn bằng 0.

Đẳng thức đúng:

\[
p\lor\neg p=1
\]

được biến thành đẳng thức đúng:

\[
p\land\neg p=0.
\]

Nếu chỉ đổi biểu thức mà quên đổi vế hằng 1 thành 0, ta sẽ hiểu sai nguyên lý.

### 8.4. Lấy đối ngẫu hai lần

Mỗi lần đổi \(\land\) với \(\lor\) và 0 với 1; đổi hai lần trả lại ký hiệu ban đầu. Vì vậy:

\[
D(D(E))=E.
\]

Đối ngẫu là một phép biến đổi có thể đảo lại bằng chính nó.

## 9. Vì sao nguyên lý đối ngẫu đúng?

Trong Boolean hai giá trị, có một công thức liên hệ đối ngẫu với phủ định:

\[
\boxed{
D(E)(p_1,\ldots,p_n)
=\neg E(\neg p_1,\ldots,\neg p_n).
}
\]

Nghĩa là: để lấy giá trị đối ngẫu, có thể phủ định mọi đầu vào, tính biểu thức gốc, rồi phủ định đầu ra.

Công thức được chứng minh bằng quy nạp theo cấu trúc biểu thức:

- Với một biến \(p\), vế phải là \(\neg\neg p=p\).
- Với hằng 0 hoặc 1, phủ định đầu ra đổi chúng cho nhau.
- Với một phép hội, De Morgan đổi phủ định của hội thành tuyển của các phủ định, đúng với quy tắc đối ngẫu.
- Với một phép tuyển, lập luận đối ngẫu tương tự.
- Với phủ định, dùng luật phủ định hai lần và giả thiết quy nạp.

Giả sử \(E=F\) đúng với mọi bộ đầu vào. Nó cũng đúng tại bộ đầu vào đã phủ định:

\[
E(\neg p_1,\ldots,\neg p_n)
=F(\neg p_1,\ldots,\neg p_n).
\]

Phủ định hai vế rồi dùng công thức trên suy ra \(D(E)=D(F)\) với mọi bộ đầu vào. Đó là nguyên lý đối ngẫu cho các đẳng thức trên Boolean hai giá trị.

Trong đại số Boolean tổng quát, các tiên đề và các luật về hội, tuyển, phần bù, đáy và đỉnh cũng ổn định khi đổi theo cặp đối ngẫu. Vì vậy cùng nguyên lý được dùng ở mức cấu trúc đại số, không chỉ như một mẹo đọc bảng chân trị.

## 10. Mô hình bằng tập hợp

Cho một tập nền \(U\). Trên \(\mathcal P(U)\), diễn giải:

\[
\land\ \leftrightarrow\ \cap,
\qquad
\lor\ \leftrightarrow\ \cup,
\]

\[
\neg A\ \leftrightarrow\ U\setminus A,
\qquad
0\ \leftrightarrow\ \varnothing,
\qquad
1\ \leftrightarrow\ U.
\]

Đây là một đại số Boolean có thể có nhiều hơn hai phần tử. Hai giá trị 0,1 trong mô hình trừu tượng là đáy và đỉnh; chúng không nhất thiết là các số nguyên.

Các luật De Morgan trở thành:

\[
U\setminus(A\cap B)
=(U\setminus A)\cup(U\setminus B),
\]

\[
U\setminus(A\cup B)
=(U\setminus A)\cap(U\setminus B).
\]

Nguyên lý đối ngẫu đổi giao với hợp, tập rỗng với tập nền, giữ phép lấy phần bù.

Ví dụ:

\[
A\cap U=A
\]

có đối ngẫu:

\[
A\cup\varnothing=A.
\]

Cần cố định tập nền khi nói phần bù. Phần bù của \(A\) trong \(U\) có thể khác phần bù của nó trong một tập nền lớn hơn.

## 11. Nhìn đối ngẫu qua quan hệ thứ tự

Trong một đại số Boolean, có thể định nghĩa:

\[
a\le b\iff a\land b=a.
\]

Điều này tương đương:

\[
a\lor b=b.
\]

Ở mô hình tập hợp, đó chính là \(A\subseteq B\). Hội là cận dưới đúng, tuyển là cận trên đúng, 0 là đáy và 1 là đỉnh.

Đổi thứ tự “trên” và “dưới” khiến cận dưới đúng trở thành cận trên đúng và đáy thành đỉnh. Đây là ý nghĩa cấu trúc của việc đổi \(\land\leftrightarrow\lor\), \(0\leftrightarrow1\).

Phủ định cũng đảo chiều thứ tự:

\[
a\le b\quad\Longrightarrow\quad\neg b\le\neg a.
\]

Với tập hợp, nếu \(A\subseteq B\), những phần tử nằm ngoài \(B\) chắc chắn nằm ngoài \(A\), nên:

\[
U\setminus B\subseteq U\setminus A.
\]

Cách nhìn này giúp nối đại số Boolean với tập hợp và các cấu trúc thứ tự, thay vì xem ba phép toán như những bảng rời rạc.

## 12. Ví dụ rút gọn và kiểm tra đối ngẫu

Xét:

\[
E=(p\land q)\lor(p\land\neg q).
\]

Dùng phân phối:

\[
E=p\land(q\lor\neg q)=p\land1=p.
\]

Đẳng thức đúng là:

\[
(p\land q)\lor(p\land\neg q)=p.
\]

Đối ngẫu của toàn đẳng thức:

\[
(p\lor q)\land(p\lor\neg q)=p.
\]

Có thể kiểm tra lại bằng phân phối đối ngẫu:

\[
(p\lor q)\land(p\lor\neg q)
=p\lor(q\land\neg q)=p\lor0=p.
\]

Hai biểu thức ở vế trái khác hình thức nhưng đều rút gọn về \(p\). Đây là một trường hợp cụ thể, không phải kết luận rằng mọi biểu thức bằng đối ngẫu của nó.

Một chiến lược hữu ích là chứng minh một luật, lấy đối ngẫu để có luật đi cặp, rồi kiểm tra rằng các hằng và dấu phủ định đã được xử lý đúng.

## 13. Áp dụng cho điều kiện và mạch logic

Giả sử:

- \(p\): có dữ liệu.
- \(q\): có yêu cầu chạy thủ công.
- \(r\): hệ thống sẵn sàng.

Điều kiện thực hiện:

\[
E=(p\lor q)\land r.
\]

Phủ định điều kiện là:

\[
\neg E=(\neg p\land\neg q)\lor\neg r.
\]

Nó diễn tả: không có cả hai nguồn yêu cầu, hoặc hệ thống chưa sẵn sàng.

Biểu thức đối ngẫu lại là:

\[
D(E)=(p\land q)\lor r.
\]

Nó mô tả một điều kiện khác. Không được thay điều kiện gốc bằng đối ngẫu với mục đích giữ nguyên hành vi.

Trong mô hình mạch tổ hợp lý tưởng, hội, tuyển và phủ định tương ứng với AND, OR và NOT. Tạo mạch đối ngẫu bằng cách đổi AND với OR và hằng 0 với hằng 1, giữ các NOT, tạo ra hàm đối ngẫu. Muốn mô tả phủ định đầu ra, phải dùng đúng các luật De Morgan và xử lý các tín hiệu đầu vào tương ứng.

## 14. Khi chuyển sang Java

Với các giá trị `boolean`, những ký hiệu thường gặp là:

| Toán học | Java |
|---|---|
| \(p\land q\) | `p && q` |
| \(p\lor q\) | `p || q` |
| \(\neg p\) | `!p` |
| XOR | `p ^ q` |
| 0, 1 theo nghĩa giá trị logic | `false`, `true` |

Ví dụ:

```java
boolean eligible = (hasData || isManual) && isReady;
boolean ineligible = (!hasData && !isManual) || !isReady;
```

Khi ba biến là các giá trị Boolean đã xác định, `ineligible` là phủ định của `eligible`.

### Giá trị logic và thứ tự đánh giá

Java `&&` và `||` có tính đoản mạch: có thể không đánh giá toán hạng thứ hai. Đẳng thức Boolean mô tả giá trị chân trị; nó không tự bảo đảm giữ nguyên số lần gọi hàm, tác dụng phụ hoặc ngoại lệ của mã.

Ví dụ:

```java
x != 0 && 10 / x > 2
```

dùng điều kiện bên trái để tránh chia cho 0. Đổi chỗ hai biểu thức có thể gây ngoại lệ, dù hội của hai giá trị Boolean đã xác định có tính giao hoán.

Vì vậy cần xác nhận các điều kiện được mô hình hóa như những giá trị xác định, hoặc xét riêng ngữ nghĩa đánh giá của chương trình, trước khi đổi thứ tự mã.

### Phủ định logic khác phủ định bit

Trong Java, `!` phủ định `boolean`; `~` đảo từng bit của số nguyên. Giá trị `~0` của kiểu số nguyên không phải số 1 biểu diễn Boolean. Khi mô hình hóa tập bit, cần xác định độ rộng và miền bit đang xét để phép phần bù tương ứng với đúng tập nền.

## 15. Hội, tuyển hữu hạn và trường hợp rỗng

Với một họ hữu hạn các điều kiện, có thể viết:

\[
\bigwedge_{i=1}^n p_i,
\qquad
\bigvee_{i=1}^n p_i.
\]

Tính kết hợp giúp bỏ dấu ngoặc. Các luật De Morgan mở rộng thành:

\[
\neg\left(\bigwedge_{i=1}^n p_i\right)
=\bigvee_{i=1}^n\neg p_i,
\]

\[
\neg\left(\bigvee_{i=1}^n p_i\right)
=\bigwedge_{i=1}^n\neg p_i.
\]

Để xử lý nhất quán họ rỗng, đặt:

\[
\boxed{\bigwedge\varnothing=1},
\qquad
\boxed{\bigvee\varnothing=0}.
\]

Đây là các phần tử đơn vị của phép gộp tương ứng. Hai quy ước đổi cho nhau theo đối ngẫu và cũng làm các luật De Morgan đúng ở trường hợp rỗng.

Phần này nói về các phép gộp hữu hạn. Một đại số Boolean tổng quát không tự bảo đảm có hội hoặc tuyển của mọi họ vô hạn; muốn dùng các phép đó trong cấu trúc trừu tượng phải có thêm tính đầy đủ phù hợp.

## 16. Những lỗi thường gặp

| Lỗi | Cách kiểm tra đúng |
|---|---|
| Hiểu \(p\lor q\) là chỉ một điều kiện được đúng | Tuyển bao hàm cho phép cả hai cùng đúng. |
| Dùng cộng số nguyên cho tuyển Boolean | \(1\lor1=1\); XOR và cộng số học có quy tắc khác. |
| Viết \(\neg(p\land q)=\neg p\land\neg q\) | De Morgan phải đổi hội thành tuyển. |
| Tạo đối ngẫu bằng cách phủ định từng biến | Đối ngẫu giữ biến, đổi phép toán và hằng. |
| Chỉ đổi \(\land\) với \(\lor\), giữ nguyên 0 và 1 | Đổi đồng thời cả hai cặp. |
| Cho rằng biểu thức bằng đối ngẫu của nó | Nguyên lý bảo toàn đẳng thức đúng khi đổi cả hai vế. |
| Đối ngẫu một hằng đúng rồi vẫn gọi nó hằng đúng | Phải đổi cả vế 1 thành 0; hằng đúng có thể thành hằng sai. |
| Áp dụng giao hoán cho mã có ngoại lệ hoặc tác dụng phụ mà không xét thứ tự đánh giá | Tách giá trị logic khỏi hành vi thực thi. |
| Lấy phần bù tập hợp mà không nêu tập nền | Cố định \(U\) trước khi dùng \(U\setminus A\). |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Phân biệt OR và XOR

Với \(p=q=1\), tính \(p\lor q\), \(p\land q\), \(p\mathbin{\mathrm{XOR}}q\).

**Hướng dẫn:** Các kết quả lần lượt là 1, 1, 0.

### Bài 2: Đẩy phủ định vào trong

Rút gọn \(\neg((p\land q)\lor\neg r)\).

**Hướng dẫn:**

\[
\neg((p\land q)\lor\neg r)
=\neg(p\land q)\land r
=(\neg p\lor\neg q)\land r.
\]

### Bài 3: Tạo biểu thức đối ngẫu

Tìm đối ngẫu của \((p\lor0)\land\neg q\).

**Hướng dẫn:** Đổi tuyển thành hội, 0 thành 1 và hội ngoài thành tuyển:

\[
(p\land1)\lor\neg q.
\]

Biến và dấu phủ định trên \(q\) được giữ nguyên.

### Bài 4: Đối ngẫu của một luật

Từ \(p\land(p\lor q)=p\), viết luật đối ngẫu.

**Hướng dẫn:** \(p\lor(p\land q)=p\). Cả hai vế đều được lấy đối ngẫu; vế phải là biến nên không đổi.

### Bài 5: Rút gọn biểu thức

Rút gọn \((p\lor q)\land(p\lor\neg q)\).

**Hướng dẫn:** Phân phối cho \(p\lor(q\land\neg q)=p\lor0=p\).

### Bài 6: Phần bù tập hợp

Cho \(U=\{1,2,3,4\}\), \(A=\{1,2\}\), \(B=\{2,3\}\). Kiểm tra De Morgan cho phần bù của \(A\cup B\).

**Hướng dẫn:** \(U\setminus(A\cup B)=\{4\}\). Mặt khác \(U\setminus A=\{3,4\}\), \(U\setminus B=\{1,4\}\); giao hai tập phần bù cũng là \(\{4\}\).

### Bài 7: Có phải cùng một phép biến đổi?

Với \(E=p\lor q\), so sánh \(D(E)\) và \(\neg E\).

**Hướng dẫn:** \(D(E)=p\land q\); \(\neg E=\neg p\land\neg q\). Chúng không tương đương nói chung. Với \(p=q=1\), đối ngẫu bằng 1 còn phủ định bằng 0.

### Bài 8: Họ rỗng

Giải thích vì sao hội rỗng bằng 1 và tuyển rỗng bằng 0 phù hợp với phần tử đơn vị.

**Hướng dẫn:** Gộp thêm một họ rỗng phải giữ nguyên kết quả. Với hội cần \(p\land1=p\); với tuyển cần \(p\lor0=p\). Đối ngẫu đổi hai tình huống cho nhau.

### Bài 9: Giá trị và thực thi

Có thể dùng luật giao hoán để luôn đổi `safe() && risky()` thành `risky() && safe()` trong Java không?

**Hướng dẫn:** Không thể kết luận chỉ từ đại số Boolean. Phải xét việc hai hàm có tác dụng phụ, ngoại lệ hoặc phụ thuộc thứ tự không; toán tử đoản mạch có thể khiến các lời gọi thực sự được thực hiện khác nhau.

Ba phép toán cơ bản tạo ra ngôn ngữ để mô tả điều kiện và biến đổi chúng bằng chứng minh. Nguyên lý đối ngẫu bổ sung một cách tổ chức các luật theo cặp, còn De Morgan giải thích cách phủ định những điều kiện ghép. Giữ rõ vai trò từng phép biến đổi giúp tránh việc thay đổi ý nghĩa khi rút gọn biểu thức hoặc chuyển chúng thành mã.