# Cấu trúc một chứng minh và nghĩa vụ cần hoàn thành

Một chứng minh toán học là một chuỗi lập luận có căn cứ, cho thấy kết luận cần chứng minh thực sự suy ra từ các giả thiết đã nêu. Để một chứng minh đầy đủ, người viết phải làm rõ đối tượng đang xét, điều kiện áp dụng, kết luận cần đạt và lý do cho từng bước suy luận. Mỗi điều kiện hoặc kết luận trung gian mà ta phải xác lập được gọi là một **nghĩa vụ chứng minh** (proof obligation).

Trong khoa học máy tính, cách tổ chức này giúp kiểm tra tính đúng đắn của thuật toán, cấu trúc dữ liệu và đặc tả phần mềm. Thay vì chỉ nói một chương trình “có vẻ đúng”, ta phân rã yêu cầu thành các mệnh đề nhỏ, xác định bằng chứng cần có cho từng mệnh đề và kiểm tra xem mọi nghĩa vụ đã được hoàn thành hay chưa.

## 1. Định lý, giả thiết và kết luận

Một phát biểu cần chứng minh thường có dạng:

\[
H_1 \land H_2 \land \cdots \land H_n \rightarrow C
\]

Trong đó:

- \(H_1,\ldots,H_n\) là các giả thiết (hypotheses), tức những điều được phép sử dụng trong chứng minh.
- \(C\) là kết luận (conclusion), tức điều phải được suy ra.
- Mũi tên \(\rightarrow\) diễn tả rằng khi tất cả giả thiết đều đúng thì kết luận phải đúng.

Ví dụ, phát biểu:

> Tổng của hai số nguyên chẵn là một số nguyên chẵn.

Có thể viết:

\[
\forall a,b\in\mathbb{Z}\;
((Even(a)\land Even(b))\rightarrow Even(a+b))
\]

Để chứng minh phát biểu này, ta cần sử dụng định nghĩa số chẵn và cho thấy kết quả \(a+b\) cũng có dạng gấp đôi một số nguyên.

Một chứng minh có cấu trúc thường làm rõ các thành phần sau:

1. **Phạm vi:** đang xét đối tượng thuộc miền nào, chẳng hạn số nguyên, số thực, tập hữu hạn hoặc đồ thị.
2. **Giả thiết:** điều gì được cho trước hoặc được phép giả định.
3. **Mục tiêu:** chính xác mệnh đề nào cần chứng minh.
4. **Lập luận:** các định nghĩa, định lý đã biết và quy tắc suy luận được dùng để đi từ giả thiết đến mục tiêu.
5. **Kết luận:** xác nhận mục tiêu đã được chứng minh trong đúng phạm vi giả thiết.

Nếu thiếu phạm vi hoặc giả thiết, một phát biểu có thể bị hiểu rộng hơn điều ta thực sự chứng minh. Nếu không nêu rõ mục tiêu, người đọc khó xác định chứng minh đã hoàn tất hay chưa.

## 2. Cấu trúc chuẩn của một chứng minh

Có thể trình bày một chứng minh theo khuôn mẫu:

**Mệnh đề cần chứng minh.** Viết phát biểu đầy đủ, gồm lượng từ, miền xác định và điều kiện.

**Chứng minh.**

- Giả sử các điều kiện trong giả thiết đúng.
- Nêu định nghĩa hoặc kết quả đã biết có liên quan.
- Xây dựng chuỗi suy luận, trong đó mỗi bước có căn cứ.
- Suy ra kết luận cần chứng minh.
- Kết thúc bằng việc xác nhận mệnh đề đã được chứng minh.

Ví dụ tổng quát:

\[
\text{Giả thiết }H_1,\ldots,H_n
\quad\Longrightarrow\quad
\text{Kết luận }C
\]

Một đoạn chứng minh không nhất thiết phải liệt kê tất cả phép biến đổi nhỏ, nhưng phải cung cấp đủ lý do để người đọc kiểm tra được tính hợp lệ của lập luận. Cụm từ “hiển nhiên” không thay thế được lập luận nếu bước đó chứa một ý quan trọng hoặc có thể gây tranh cãi.

### 2.1. Phân biệt điều được giả sử và điều phải chứng minh

Khi chứng minh mệnh đề kéo theo \(P\rightarrow Q\), một cách làm phổ biến là giả sử \(P\) đúng rồi chứng minh \(Q\). Ta không được đưa \(Q\) vào danh sách giả thiết, vì như vậy lập luận sẽ vòng tròn.

Ví dụ, để chứng minh “nếu \(n\) chia hết cho 4 thì \(n\) chẵn”:

- Giả thiết: \(n\in\mathbb{Z}\) và \(4\mid n\).
- Mục tiêu: chứng minh \(2\mid n\).
- Theo định nghĩa chia hết, tồn tại \(k\in\mathbb{Z}\) sao cho \(n=4k\).
- Suy ra \(n=2(2k)\), trong đó \(2k\in\mathbb{Z}\).
- Do đó \(2\mid n\), tức \(n\) chẵn.

Kết luận được suy ra từ giả thiết và định nghĩa, không được dùng như một điều đã biết.

## 3. Nghĩa vụ chứng minh là gì?

Một **nghĩa vụ chứng minh** là một mục tiêu cục bộ cần được xác lập để hoàn thành chứng minh lớn. Mỗi nghĩa vụ có thể được xem như một câu hỏi cụ thể:

- Đối tượng có thuộc miền được yêu cầu không?
- Biểu thức có được xác định hay không?
- Điều kiện đầu vào có đủ để áp dụng định lý không?
- Kết quả trung gian có thỏa mãn tính chất cần thiết không?
- Các trường hợp đã xét có bao phủ toàn bộ miền không?
- Kết luận cuối có thực sự theo sau từ các bước trước không?

Một chứng minh phức tạp thường được chia thành nhiều nghĩa vụ nhỏ. Ta hoàn thành từng nghĩa vụ bằng định nghĩa, bổ đề, định lý, phép biến đổi đại số hoặc lập luận phù hợp.

Ví dụ, muốn chứng minh một hàm \(f:A\rightarrow B\) là song ánh, cần hoàn thành hai nghĩa vụ độc lập:

1. **Đơn ánh:** nếu \(f(x_1)=f(x_2)\) thì \(x_1=x_2\).
2. **Toàn ánh:** với mọi \(y\in B\), tồn tại \(x\in A\) sao cho \(f(x)=y\).

Chỉ chứng minh đơn ánh chưa đủ để kết luận song ánh; chỉ chứng minh toàn ánh cũng chưa đủ. Cả hai nghĩa vụ đều phải được hoàn thành.

### 3.1. Phân rã mục tiêu thành các nghĩa vụ con

Giả sử cần chứng minh:

\[
A\land B\rightarrow C\land D
\]

Có thể tổ chức chứng minh thành hai nghĩa vụ:

- Từ \(A\) và \(B\), chứng minh \(C\).
- Từ \(A\) và \(B\), chứng minh \(D\).

Khi cả hai nghĩa vụ đều hoàn thành, ta có \(C\land D\), do đó kết luận ban đầu được chứng minh.

Tương tự, để chứng minh:

\[
A\rightarrow(B\land C)
\]

ta phải chứng minh riêng \(B\) và \(C\) dưới giả thiết \(A\).

Với kết luận dạng tuyển:

\[
A\rightarrow(B\lor C)
\]

ta cần chứng minh ít nhất một trong hai mệnh đề \(B\) hoặc \(C\) đúng. Có thể làm điều đó bằng cách chứng minh trực tiếp một vế, hoặc phân tích các trường hợp để chỉ ra rằng ở mọi trường hợp đều có ít nhất một vế đúng.

### 3.2. Bảng theo dõi nghĩa vụ

Trong một chứng minh nhiều bước, bảng theo dõi giúp tránh bỏ sót:

| Nghĩa vụ | Bằng chứng cần có | Trạng thái |
|---|---|---|
| Xác định miền của biến | Nêu rõ biến thuộc tập nào | Chưa hoàn thành |
| Xác lập điều kiện đầu vào | Chứng minh giả thiết áp dụng được | Chưa hoàn thành |
| Chứng minh tính chất trung gian | Lập luận từ định nghĩa hoặc bổ đề | Chưa hoàn thành |
| Suy ra kết luận | Nối các kết quả trung gian với mục tiêu | Chưa hoàn thành |

Đây là mẫu bảng ở thời điểm bắt đầu; khi áp dụng, cập nhật trạng thái sau khi đã có bằng chứng cụ thể cho từng nghĩa vụ. Việc một nghĩa vụ “có vẻ đúng” hoặc đã được kiểm tra bằng vài ví dụ không thay thế cho chứng minh tổng quát.

## 4. Các nghĩa vụ thường gặp trong chứng minh toán học

Tùy loại mệnh đề, những nghĩa vụ cần hoàn thành sẽ khác nhau.

### 4.1. Nghĩa vụ về miền xác định và tính hợp lệ

Trước khi thao tác với một biểu thức, cần bảo đảm biểu thức có nghĩa trong miền đang xét.

Ví dụ, khi chứng minh:

\[
\frac{x^2-1}{x-1}=x+1
\]

ta phải nêu điều kiện \(x\ne1\), vì vế trái không xác định tại \(x=1\). Phép phân tích:

\[
x^2-1=(x-1)(x+1)
\]

cho phép rút gọn \(x-1\) chỉ khi \(x-1\ne0\). Nếu bỏ qua điều kiện này, chứng minh đã sử dụng một phép biến đổi không hợp lệ tại một điểm thuộc miền ban đầu.

Trong khoa học máy tính, nghĩa vụ tương tự xuất hiện khi kiểm tra chỉ số mảng có hợp lệ, phép chia có mẫu khác 0, tham chiếu có tồn tại hoặc một hàm được gọi với đầu vào đúng kiểu.

### 4.2. Nghĩa vụ về tồn tại

Để chứng minh một đối tượng tồn tại, cần đưa ra một đối tượng cụ thể hoặc một lập luận bảo đảm có ít nhất một đối tượng thỏa mãn.

Ví dụ, mệnh đề:

\[
\exists x\in\mathbb{Z}\;(x^2=9)
\]

được chứng minh bằng cách chọn \(x=3\). Ta kiểm tra \(3\in\mathbb{Z}\) và \(3^2=9\), nên đối tượng được chọn đáp ứng yêu cầu.

Chỉ nêu “có một số như vậy” mà không chỉ ra đối tượng hoặc lý do tồn tại thì chưa hoàn thành nghĩa vụ.

### 4.3. Nghĩa vụ về tính duy nhất

Để chứng minh một đối tượng tồn tại duy nhất, thường dùng ký hiệu \(\exists!x\). Cần chứng minh cả hai phần:

1. **Tồn tại:** có ít nhất một đối tượng thỏa mãn.
2. **Duy nhất:** mọi đối tượng thỏa mãn đều bằng nhau.

Ví dụ, phương trình \(x+5=8\) có nghiệm duy nhất trong \(\mathbb{Z}\). Tồn tại vì \(x=3\) thỏa mãn. Duy nhất vì nếu \(x+5=8\) và \(y+5=8\), thì \(x=3=y\), do đó \(x=y\).

Một nghiệm tìm được mới chỉ chứng minh tồn tại; chưa chứng minh rằng không có nghiệm khác.

### 4.4. Nghĩa vụ về tính bao phủ của các trường hợp

Khi chứng minh bằng phân tích trường hợp, cần bảo đảm mọi khả năng đều được xét. Nếu các trường hợp không bao phủ toàn bộ miền, chứng minh có thể bỏ sót một đầu vào.

Ví dụ, với số nguyên \(n\), mọi số nguyên thuộc một trong hai trường hợp:

- \(n\) chẵn.
- \(n\) lẻ.

Hai trường hợp này bao phủ toàn bộ \(\mathbb{Z}\) và không giao nhau. Vì vậy, nếu một mệnh đề được chứng minh đúng trong cả hai trường hợp, ta có thể kết luận nó đúng với mọi số nguyên.

Khi phân tích trường hợp, cần kiểm tra:

- **Đầy đủ:** mọi phần tử trong miền đều thuộc ít nhất một trường hợp.
- **Nhất quán:** mỗi trường hợp được xử lý theo đúng giả thiết của nó.
- **Kết luận:** tất cả trường hợp đều dẫn đến mục tiêu chung.

Các trường hợp không nhất thiết luôn phải rời nhau, nhưng phải bao phủ miền và lập luận ở mỗi trường hợp phải hợp lệ.

## 5. Ví dụ đầy đủ: chứng minh tổng hai số chẵn là số chẵn

**Mệnh đề.** Với mọi \(a,b\in\mathbb{Z}\), nếu \(a\) và \(b\) đều chẵn thì \(a+b\) chẵn.

**Chứng minh.**

Giả sử \(a,b\in\mathbb{Z}\) và \(a,b\) đều chẵn.

Theo định nghĩa số chẵn, tồn tại \(m,n\in\mathbb{Z}\) sao cho:

\[
a=2m,\qquad b=2n
\]

Khi đó:

\[
a+b=2m+2n=2(m+n)
\]

Vì \(m,n\in\mathbb{Z}\) và số nguyên đóng dưới phép cộng, nên \(m+n\in\mathbb{Z}\). Đặt \(k=m+n\), ta có \(k\in\mathbb{Z}\) và:

\[
a+b=2k
\]

Theo định nghĩa số chẵn, \(a+b\) là số chẵn. Mệnh đề được chứng minh.

**Các nghĩa vụ đã hoàn thành:**

| Nghĩa vụ | Cách hoàn thành |
|---|---|
| Xác định miền | \(a,b,m,n,k\) đều thuộc \(\mathbb{Z}\) |
| Chuyển giả thiết thành dạng định nghĩa | Viết \(a=2m\), \(b=2n\) |
| Biến đổi đại số | Đưa tổng về \(2(m+n)\) |
| Kiểm tra miền của hệ số | Dùng tính đóng của \(\mathbb{Z}\) dưới phép cộng |
| Khớp với kết luận | Có \(k\in\mathbb{Z}\) sao cho \(a+b=2k\) |

Ví dụ này cho thấy một chứng minh ngắn vẫn cần đủ các căn cứ. Nếu bỏ qua việc \(m+n\) là số nguyên, ta chưa hoàn tất phần đối chiếu với định nghĩa số chẵn.

## 6. Nghĩa vụ trong các phương pháp chứng minh phổ biến

Các phương pháp chứng minh khác nhau có cách tổ chức nghĩa vụ khác nhau. Chọn phương pháp phù hợp giúp làm rõ mục tiêu và giảm các bước suy luận không cần thiết.

### 6.1. Chứng minh trực tiếp

Để chứng minh \(P\rightarrow Q\), giả sử \(P\) đúng và suy ra \(Q\) bằng các định nghĩa hoặc kết quả đã biết.

Nghĩa vụ chính:

1. Nêu đúng giả thiết \(P\).
2. Chỉ dùng các giả thiết và kết quả hợp lệ.
3. Suy ra chính xác \(Q\).

Ví dụ, nếu \(a,b\) là số nguyên và \(a\mid b\), ta cần dùng định nghĩa chia hết: tồn tại \(k\in\mathbb{Z}\) sao cho \(b=ak\). Từ đó mới suy ra các tính chất tiếp theo.

### 6.2. Chứng minh phản đảo

Mệnh đề \(P\rightarrow Q\) tương đương logic với phản đảo \(\neg Q\rightarrow\neg P\). Vì vậy, có thể chứng minh phản đảo nếu cách đó thuận tiện hơn.

Nghĩa vụ là:

1. Xác định chính xác phủ định của kết luận \(Q\).
2. Giả sử \(\neg Q\).
3. Suy ra \(\neg P\).

Ví dụ, để chứng minh “nếu \(n^2\) chẵn thì \(n\) chẵn” với \(n\in\mathbb{Z}\), ta có thể chứng minh phản đảo: nếu \(n\) lẻ thì \(n^2\) lẻ. Viết \(n=2k+1\), ta được:

\[
n^2=(2k+1)^2=2(2k^2+2k)+1
\]

Vậy \(n^2\) lẻ. Do đó, nếu \(n^2\) chẵn thì \(n\) không thể lẻ, tức \(n\) chẵn.

### 6.3. Chứng minh phản chứng

Để chứng minh \(Q\), ta giả sử \(\neg Q\) cùng với các giả thiết rồi dẫn đến mâu thuẫn.

Nghĩa vụ chính:

1. Viết đúng phủ định của kết luận.
2. Kết hợp phủ định đó với giả thiết.
3. Chỉ ra một mâu thuẫn thực sự, chẳng hạn \(A\land\neg A\), hoặc vi phạm một định lý đã được xác lập.
4. Kết luận giả sử phủ định là sai, nên \(Q\) đúng.

Không thể kết thúc bằng câu “điều này vô lý” nếu chưa nêu rõ mâu thuẫn nằm ở đâu.

### 6.4. Chứng minh bằng phân tích trường hợp

Ta chia miền thành các trường hợp và chứng minh kết luận trong từng trường hợp.

Nghĩa vụ chính là chứng minh các trường hợp bao phủ toàn bộ miền. Ví dụ, để chứng minh \(|n|=n\) khi \(n\ge0\) và \(|n|=-n\) khi \(n<0\), hai điều kiện \(n\ge0\) và \(n<0\) bao phủ mọi số thực và không thể đồng thời đúng.

### 6.5. Chứng minh tồn tại và duy nhất

Với kết luận “tồn tại duy nhất”, cần tách nghĩa vụ tồn tại khỏi nghĩa vụ duy nhất như đã trình bày. Không được dùng lập luận duy nhất để thay thế cho việc tìm hoặc chứng minh có đối tượng.

### 6.6. Chứng minh quy nạp

Để chứng minh mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\), quy nạp toán học thường yêu cầu:

1. **Cơ sở quy nạp:** chứng minh \(P(n_0)\) đúng.
2. **Bước quy nạp:** giả sử \(P(k)\) đúng với một \(k\ge n_0\), rồi chứng minh \(P(k+1)\) đúng.
3. **Kết luận:** theo nguyên lý quy nạp, \(P(n)\) đúng với mọi \(n\ge n_0\).

Nếu thiếu cơ sở, chuỗi suy luận không có điểm bắt đầu. Nếu chỉ kiểm tra cơ sở mà không chứng minh bước quy nạp, ta mới kiểm tra một trường hợp chứ chưa chứng minh cả dãy.

## 7. Nghĩa vụ chứng minh tính đúng đắn của thuật toán

Trong khoa học máy tính, một thuật toán thường được mô tả bằng đầu vào, đầu ra, tiền điều kiện và hậu điều kiện. Một cách biểu diễn là bộ ba Hoare:

\[
\{P\}\;C\;\{Q\}
\]

Trong đó:

- \(P\) là tiền điều kiện: điều phải đúng trước khi lệnh hoặc chương trình \(C\) chạy.
- \(C\) là chương trình hoặc đoạn lệnh.
- \(Q\) là hậu điều kiện: điều phải đúng khi \(C\) kết thúc bình thường.

Để chứng minh bộ ba này theo nghĩa đúng đắn từng phần (partial correctness), cần chỉ ra rằng nếu \(P\) đúng và \(C\) kết thúc bình thường, thì \(Q\) đúng. Điều đó chưa tự chứng minh chương trình chắc chắn kết thúc.

### 7.1. Ví dụ: cộng các số từ 1 đến n

Xét thuật toán:

~~~text
sum = 0
i = 1
while i <= n:
    sum = sum + i
    i = i + 1
return sum
~~~

Giả sử tiền điều kiện là \(n\in\mathbb{Z}\) và \(n\ge0\). Hậu điều kiện mong muốn:

\[
sum=\frac{n(n+1)}{2}
\]

Ta có thể dùng bất biến vòng lặp:

\[
I:\quad sum=\frac{(i-1)i}{2}
\quad\land\quad 1\le i\le n+1
\quad\land\quad i\in\mathbb{Z}
\]

Bất biến mô tả mối quan hệ phải được duy trì sau mỗi lần lặp. Để chứng minh thuật toán đúng, cần hoàn thành các nghĩa vụ sau:

**Nghĩa vụ 1 — Khởi tạo.** Trước lần kiểm tra đầu tiên, \(sum=0\) và \(i=1\). Vì \(1\in\mathbb{Z}\), điều kiện kiểu số nguyên của \(i\) đúng. Khi đó:

\[
\frac{(1-1)\cdot1}{2}=0=sum
\]

và \(1\le i\le n+1\) vì \(n\ge0\). Do đó bất biến đúng ban đầu.

**Nghĩa vụ 2 — Bảo toàn.** Giả sử bất biến đúng và điều kiện vòng lặp \(i\le n\) đúng. Sau thân vòng lặp:

\[
sum'=sum+i
=\frac{(i-1)i}{2}+i
=\frac{i(i+1)}{2}
\]

Đồng thời \(i'=i+1\). Vì vậy:

\[
sum'=\frac{(i'-1)i'}{2}
\]

Điều kiện \(1\le i'\le n+1\) cũng được duy trì vì \(1\le i\le n\); đồng thời \(i'=i+1\in\mathbb{Z}\). Bất biến vẫn đúng sau lần lặp.

**Nghĩa vụ 3 — Suy ra hậu điều kiện.** Khi vòng lặp kết thúc, điều kiện \(i\le n\) sai, tức \(i>n\). Kết hợp với bất biến \(i\le n+1\), ta có \(i=n+1\). Thay vào bất biến:

\[
sum=\frac{(n+1-1)(n+1)}{2}
=\frac{n(n+1)}{2}
\]

Hậu điều kiện được thỏa mãn.

**Nghĩa vụ 4 — Kết thúc.** Khi điều kiện vòng lặp \(i\le n\) còn đúng, xét đại lượng \(V=n-i+1\). Từ \(i\le n\), ta có \(V\ge1\); do \(n,i\) là số nguyên nên \(V\) là số nguyên dương. Mỗi lần lặp làm \(i\) tăng 1, vì vậy \(V\) giảm đúng 1. Một số nguyên dương không thể giảm mãi mà vẫn dương, nên vòng lặp phải kết thúc. Khi điều kiện không còn đúng, nghĩa vụ suy ra hậu điều kiện ở trên được áp dụng.

Ví dụ này cho thấy chứng minh tính đúng đắn của thuật toán cần nhiều hơn việc kiểm tra kết quả ở một đầu vào. Ta phải chứng minh bất biến được thiết lập, được bảo toàn, đủ để suy ra hậu điều kiện và thuật toán kết thúc.

### 7.2. Đúng đắn từng phần và đúng đắn toàn phần

Cần phân biệt hai mục tiêu:

- **Đúng đắn từng phần:** nếu chương trình kết thúc bình thường khi tiền điều kiện đúng, hậu điều kiện sẽ đúng.
- **Đúng đắn toàn phần:** chương trình đúng đắn từng phần và chắc chắn kết thúc với mọi đầu vào thỏa mãn tiền điều kiện.

Một vòng lặp có thể giữ bất biến rất tốt nhưng chạy mãi không dừng. Vì vậy, chứng minh bất biến không tự động hoàn thành nghĩa vụ chứng minh kết thúc. Để chứng minh kết thúc, thường cần một đại lượng giảm nghiêm ngặt theo mỗi vòng lặp và không thể giảm vô hạn trong miền đang xét, chẳng hạn số nguyên không âm.

## 8. Kiểm tra tính hợp lệ của chuỗi suy luận

Một chứng minh hoàn chỉnh không chỉ có giả thiết và kết luận đúng; các bước nối giữa chúng cũng phải hợp lệ.

Với mỗi bước, hãy tự hỏi:

- Bước này dựa vào định nghĩa nào?
- Có đang sử dụng một định lý mà điều kiện áp dụng chưa được thỏa mãn không?
- Phép biến đổi có bảo toàn tương đương hay chỉ suy ra một chiều?
- Có chia cho một biểu thức có thể bằng 0 không?
- Có thay một biến tự do bằng một giá trị mà không xét miền hay phạm vi không?
- Có dùng chính điều cần chứng minh làm giả thiết không?

Ví dụ, từ \(x^2=y^2\) suy ra \(x=y\) là không hợp lệ trong số thực, vì \(x=-y\) cũng có thể xảy ra. Kết luận đúng phải là:

\[
x^2=y^2\Rightarrow (x=y\lor x=-y)
\]

Nếu đề bài có thêm giả thiết \(x,y\ge0\), ta mới có thể suy ra \(x=y\).

Một lỗi khác là suy từ \(A\rightarrow B\) thành \(B\rightarrow A\). Hai mệnh đề này không tương đương nói chung. Muốn chứng minh chiều ngược lại, phải có một lập luận riêng.

## 9. Những lỗi thường gặp khi tổ chức chứng minh

1. **Mục tiêu không rõ:** phát biểu không nêu miền, lượng từ hoặc điều kiện nên người đọc không biết phạm vi kết luận.
2. **Bỏ sót giả thiết:** sử dụng một tính chất mà đối tượng không được bảo đảm có.
3. **Lặp lại kết luận:** dùng điều cần chứng minh như một giả thiết hoặc bước trung gian mà không có căn cứ độc lập.
4. **Nhảy bước quan trọng:** bỏ qua điều kiện như mẫu số khác 0, tính đóng của miền hoặc sự tồn tại của đối tượng.
5. **Chứng minh một chiều nhưng kết luận hai chiều:** chỉ chứng minh \(P\rightarrow Q\) rồi tuyên bố \(P\leftrightarrow Q\).
6. **Phân tích trường hợp không đầy đủ:** bỏ sót một phần miền hoặc một trường hợp biên.
7. **Chứng minh tồn tại nhưng kết luận duy nhất:** đưa ra một nghiệm mà không loại trừ các nghiệm khác.
8. **Nhầm kiểm thử với chứng minh:** nhiều ví dụ đúng không bảo đảm mệnh đề đúng với mọi đầu vào.
9. **Bỏ qua kết thúc thuật toán:** chứng minh hậu điều kiện có điều kiện khi kết thúc nhưng không chứng minh chương trình sẽ kết thúc.

## 10. Quy trình lập một chứng minh có thể kiểm tra

Khi bắt đầu một bài chứng minh, có thể dùng quy trình sau:

1. **Viết chính xác mệnh đề:** nêu lượng từ, miền xác định và các điều kiện.
2. **Tách giả thiết và kết luận:** đánh dấu điều được phép dùng và điều phải chứng minh.
3. **Phân rã kết luận:** nếu kết luận là hội, song ánh, tồn tại duy nhất hoặc tính đúng đắn thuật toán, tách thành các nghĩa vụ tương ứng.
4. **Chọn phương pháp:** trực tiếp, phản đảo, phản chứng, phân tích trường hợp, quy nạp hoặc bất biến vòng lặp.
5. **Ghi căn cứ từng bước:** định nghĩa, tiên đề, định lý, bổ đề hoặc kết quả đã chứng minh trước đó.
6. **Kiểm tra miền và điều kiện áp dụng:** đặc biệt với phép chia, căn, lượng từ, chỉ số và phép biến đổi tương đương.
7. **Đối chiếu nghĩa vụ:** xác nhận mọi mục tiêu con đều đã được chứng minh.
8. **Kết thúc đúng phạm vi:** nêu kết luận theo đúng lượng từ và giả thiết ban đầu.

Có thể dùng một bảng kiểm ngắn trước khi kết thúc:

| Câu hỏi kiểm tra | Đạt khi |
|---|---|
| Mệnh đề đã rõ chưa? | Có miền, giả thiết và kết luận |
| Mỗi bước có căn cứ chưa? | Không có bước suy luận tùy tiện |
| Các trường hợp đã đầy đủ chưa? | Không bỏ sót miền đầu vào |
| Các nghĩa vụ con đã xong chưa? | Mỗi mục tiêu con có bằng chứng |
| Có điều kiện áp dụng bị bỏ quên không? | Các phép biến đổi đều hợp lệ |
| Nếu là thuật toán, đã chứng minh kết thúc chưa? | Có lập luận kết thúc riêng khi cần |

## Kết luận

Một chứng minh có cấu trúc bắt đầu bằng phát biểu rõ ràng về miền, giả thiết và kết luận; phần lập luận sau đó nối các dữ kiện với mục tiêu bằng những bước có căn cứ. Nghĩa vụ chứng minh là các mục tiêu con cần hoàn thành để bảo đảm không có phần quan trọng nào bị bỏ sót, chẳng hạn tính hợp lệ, tồn tại, duy nhất, bao phủ trường hợp, tính đúng đắn và kết thúc.

Trong khoa học máy tính, tư duy phân rã nghĩa vụ giúp chứng minh đặc tả và thuật toán một cách có hệ thống. Khi biết rõ điều gì đã được giả sử, điều gì còn phải chứng minh và bằng chứng nào đáp ứng từng mục tiêu, ta có thể đánh giá lời giải chính xác hơn và phát hiện các khoảng trống trong lập luận.
