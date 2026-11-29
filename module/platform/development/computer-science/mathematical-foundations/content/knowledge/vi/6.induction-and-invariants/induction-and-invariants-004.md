# Nguyên lý thứ tự tốt của số tự nhiên

Một tập vô hạn vẫn có thể có phần tử nhỏ nhất. Chẳng hạn, tập các số nguyên dương chẵn \(\{2,4,6,\ldots\}\) có phần tử nhỏ nhất là 2, dù không có phần tử lớn nhất.

Nguyên lý thứ tự tốt khẳng định một tính chất mạnh hơn: **mọi tập con không rỗng của số tự nhiên đều có phần tử nhỏ nhất**. Tính chất này cho phép chọn một phản ví dụ nhỏ nhất, tạo đối tượng tối giản và chứng minh quá trình giảm trên số tự nhiên không thể tiếp tục vô hạn.

Trong chương **Quy nạp và bất biến**, nguyên lý thứ tự tốt nối lập luận quy nạp với các chứng minh về sự tồn tại và kết thúc thuật toán. Nó giúp giải thích vì sao việc tìm “trường hợp sai đầu tiên” hoặc “trạng thái nhỏ nhất” có thể tạo một mâu thuẫn quyết định.

## 1. Phát biểu chính xác

Trong bài này, quy ước:

\[
\mathbb N=\{0,1,2,\ldots\}.
\]

**Nguyên lý thứ tự tốt của số tự nhiên:** nếu \(S\subseteq\mathbb N\) và \(S\ne\varnothing\), thì tồn tại \(m\in S\) sao cho:

\[
\forall s\in S,\ m\le s.
\]

Phần tử \(m\) được gọi là **phần tử nhỏ nhất** của \(S\), ký hiệu \(m=\min S\).

Phát biểu có hai điều kiện không được bỏ qua:

- \(S\) phải là tập con của \(\mathbb N\), hoặc đã được đưa về một tập có cấu trúc tương ứng.
- \(S\) phải không rỗng.

Kết luận cũng có hai phần:

- \(m\) thực sự thuộc \(S\).
- \(m\) không lớn hơn bất kỳ phần tử nào của \(S\).

Tập rỗng không có phần tử nhỏ nhất vì không có đối tượng nào để chọn. Một số nằm dưới mọi phần tử của tập nhưng không thuộc tập chưa phải phần tử nhỏ nhất.

### Tính duy nhất

Nếu \(m\) và \(m'\) đều là phần tử nhỏ nhất của \(S\), thì \(m\le m'\) và \(m'\le m\). Tính phản đối xứng của thứ tự suy ra \(m=m'\). Vì vậy phần tử nhỏ nhất, khi tồn tại, là duy nhất.

## 2. Một số ví dụ cơ bản

| Tập con không rỗng của N | Phần tử nhỏ nhất |
|---|---|
| \(\mathbb N\) | 0 |
| \(\{1,2,3,\ldots\}\) | 1 |
| \(\{2,4,6,\ldots\}\) | 2 |
| \(\{n\in\mathbb N:n^2\ge20\}\) | 5 |
| \(\{7\}\) | 7 |

Tập không cần hữu hạn, liên tiếp hoặc có một công thức liệt kê đơn giản. Chỉ cần nó là tập con không rỗng của \(\mathbb N\), nguyên lý bảo đảm phần tử nhỏ nhất tồn tại.

Nguyên lý không tự cho biết phần tử nhỏ nhất bằng bao nhiêu hoặc cách tìm nhanh nó. Trong ví dụ \(n^2\ge20\), ta còn cần lập luận hoặc tính toán để xác định giá trị 5.

Một tập có thể không có phần tử lớn nhất nhưng vẫn có phần tử nhỏ nhất. “Vô hạn” không đồng nghĩa với “không có giá trị nhỏ nhất”.

## 3. Phần tử nhỏ nhất, cận dưới và miền xét

### 3.1. Cận dưới chưa chắc thuộc tập

Một số \(L\) là cận dưới của \(S\) nếu:

\[
\forall s\in S,\ L\le s.
\]

Điều đó chưa đòi hỏi \(L\in S\). Nếu \(L\in S\), nó mới đồng thời là phần tử nhỏ nhất.

Ví dụ, tập số thực dương:

\[
S=\{x\in\mathbb R:x>0\}
\]

có cận dưới 0 nhưng không có phần tử nhỏ nhất. Với bất kỳ \(a\in S\), số \(a/2\) cũng thuộc \(S\) và nhỏ hơn \(a\).

Trong ngôn ngữ giải tích, 0 là cận dưới đúng, hay infimum, của tập này. Nhưng \(0\notin S\), nên không phải minimum. Hai khái niệm cần được giữ riêng.

### 3.2. Toàn bộ số nguyên không có tính chất này với thứ tự thông thường

Tập \(\mathbb Z\) không có phần tử nhỏ nhất. Nếu chọn một số nguyên \(a\), số \(a-1\) lại nhỏ hơn.

Vì vậy không thể áp dụng trực tiếp nguyên lý thứ tự tốt của \(\mathbb N\) cho một tập số nguyên bất kỳ. Cần một điều kiện bổ sung, chẳng hạn tập bị chặn dưới.

### 3.3. Tập số nguyên bị chặn dưới

Nếu \(S\subseteq\mathbb Z\) không rỗng và có một cận dưới nguyên \(L\), đặt:

\[
T=\{s-L:s\in S\}.
\]

Ta có \(T\subseteq\mathbb N\) và \(T\ne\varnothing\). Theo nguyên lý thứ tự tốt, \(T\) có phần tử nhỏ nhất \(t_0\). Khi đó \(L+t_0\) là phần tử nhỏ nhất của \(S\).

Đây là cách chuyển một bài toán trên số nguyên sang miền số tự nhiên trước khi dùng nguyên lý.

### 3.4. Một tập con của số thực có thể có minimum

Tập \([0,1]\) có phần tử nhỏ nhất là 0, còn \((0,1)\) không có phần tử nhỏ nhất. Điều khác biệt với \(\mathbb N\) là không phải mọi tập con không rỗng của \(\mathbb R\) đều có minimum dưới thứ tự thông thường.

Khi nói “một tập được sắp thứ tự tốt”, ta đang nói về cả tập lẫn quan hệ thứ tự đang dùng. Bài này sử dụng thứ tự thông thường trên số tự nhiên, không xét việc trang bị các thứ tự khác cho những tập số khác.

## 4. Khuôn chọn phản ví dụ nhỏ nhất

Muốn chứng minh:

\[
\forall n\in\mathbb N,\ P(n),
\]

có thể làm như sau:

1. Giả sử có chỉ số làm \(P\) sai.
2. Đặt tập các chỉ số sai:
   \[
   B=\{n\in\mathbb N:\neg P(n)\}.
   \]
3. Vì \(B\) không rỗng, chọn \(m=\min B\).
4. Dùng tính nhỏ nhất: mọi chỉ số tự nhiên nhỏ hơn \(m\) đều không thuộc \(B\), nên đều thỏa \(P\).
5. Từ đó chứng minh \(P(m)\) cũng đúng hoặc tạo một phản ví dụ nhỏ hơn \(m\).
6. Kết luận mâu thuẫn, nên \(B\) rỗng.

Có hai cách thường gặp để tạo mâu thuẫn:

- Chứng minh đối tượng được chọn là “sai nhỏ nhất” thực ra không sai.
- Từ nó tạo một đối tượng sai khác có chỉ số nhỏ hơn.

Trong cả hai cách, tính nhỏ nhất cung cấp thông tin về **mọi trường hợp nhỏ hơn**, không chỉ trường hợp ngay trước đó.

## 5. Từ thứ tự tốt suy ra nguyên lý quy nạp

Giả sử:

\[
P(0)
\]

và:

\[
\forall k\in\mathbb N,\ P(k)\rightarrow P(k+1).
\]

Cần chứng minh mọi \(P(n)\) đều đúng.

Giả sử ngược lại có chỉ số sai, và chọn \(m\) là chỉ số sai nhỏ nhất.

Do \(P(0)\) đúng, \(m\ne0\). Vì \(m\in\mathbb N\), suy ra \(m\ge1\), nên \(m-1\in\mathbb N\).

Tính nhỏ nhất của \(m\) cho biết \(P(m-1)\) đúng. Bước quy nạp suy ra \(P(m)\) đúng, trái với việc \(m\) là chỉ số sai.

Vậy không có chỉ số sai và:

\[
\forall n\in\mathbb N,\ P(n).
\]

Cơ sở bảo đảm phản ví dụ nhỏ nhất không nằm ở điểm bắt đầu. Bước quy nạp bảo đảm nó cũng không thể xuất hiện sau một trường hợp đúng. Vì thế, không có chỗ nào để một phản ví dụ đầu tiên tồn tại.

## 6. Từ quy nạp suy ra thứ tự tốt

Chiều ngược lại cũng có thể được thiết lập trong khuôn số tự nhiên đang xét.

Giả sử \(S\subseteq\mathbb N\) không rỗng nhưng không có phần tử nhỏ nhất. Ta sẽ dùng quy nạp để chứng minh không số tự nhiên nào thuộc \(S\), tạo mâu thuẫn.

Đặt:

\[
Q(n):\quad S\cap\{0,1,\ldots,n\}=\varnothing.
\]

**Cơ sở.** Nếu \(0\in S\), số 0 là phần tử nhỏ nhất của \(S\), trái với giả sử. Vậy \(0\notin S\), tức \(Q(0)\) đúng.

**Bước quy nạp.** Giả sử \(Q(k)\) đúng. Nếu \(k+1\in S\), thì mọi số tự nhiên nhỏ hơn \(k+1\) đều không thuộc \(S\). Do đó \(k+1\) là phần tử nhỏ nhất của \(S\), trái với giả sử. Vậy \(k+1\notin S\), và \(Q(k+1)\) đúng.

Theo quy nạp, mọi \(Q(n)\) đúng. Đặc biệt, với bất kỳ \(n\in\mathbb N\), ta có \(n\notin S\). Suy ra \(S\) rỗng, mâu thuẫn.

Vậy mọi tập con không rỗng của \(\mathbb N\) đều có phần tử nhỏ nhất.

Trong khuôn nền tảng phù hợp của số tự nhiên, quy nạp và nguyên lý thứ tự tốt có thể suy ra lẫn nhau. Khi xây dựng lý thuyết từ đầu, cần biết nguyên lý nào đang được chọn làm nền để không tạo một vòng lập luận khi chứng minh cả hai.

## 7. Ứng dụng: Sự tồn tại của thương và số dư

**Mệnh đề.** Với \(a\in\mathbb Z\) và số nguyên \(b>0\), tồn tại \(q,r\in\mathbb Z\) sao cho:

\[
a=bq+r,
\qquad 0\le r<b.
\]

Ý tưởng là xét các giá trị không âm có thể nhận được khi trừ một bội của \(b\), rồi chọn giá trị nhỏ nhất.

### 7.1. Lập tập ứng viên và chứng minh không rỗng

Đặt:

\[
T=\{a-bq:q\in\mathbb Z,\ a-bq\ge0\}.
\]

Rõ ràng \(T\subseteq\mathbb N\). Để kiểm tra \(T\ne\varnothing\), chọn \(q_0=-|a|\). Vì \(b\ge1\):

\[
a-bq_0=a+b|a|\ge a+|a|\ge0.
\]

Vậy có ít nhất một ứng viên.

### 7.2. Chọn ứng viên nhỏ nhất

Theo nguyên lý thứ tự tốt, \(T\) có phần tử nhỏ nhất \(r\). Theo định nghĩa của \(T\), có \(q\in\mathbb Z\) sao cho:

\[
r=a-bq\ge0.
\]

Nếu \(r\ge b\), thì:

\[
r-b=a-b(q+1)\ge0,
\]

nên \(r-b\in T\). Nhưng \(b>0\) cho \(r-b<r\), trái với tính nhỏ nhất của \(r\).

Do đó \(r<b\). Kết hợp các điều kiện, ta được:

\[
a=bq+r,\qquad 0\le r<b.
\]

Điều phải chứng minh. \(\square\)

### 7.3. Phần duy nhất là một nghĩa vụ riêng

Nếu có hai biểu diễn:

\[
a=bq+r=bq'+r',
\qquad 0\le r,r'<b,
\]

thì:

\[
b(q-q')=r'-r.
\]

Nếu \(q\ne q'\), do \(q-q'\) nguyên, giá trị tuyệt đối của vế trái ít nhất là \(b\). Nhưng \(|r'-r|<b\), mâu thuẫn. Vậy \(q=q'\), rồi \(r=r'\).

Nguyên lý thứ tự tốt cung cấp cách chứng minh tồn tại; tính duy nhất được giải quyết bằng ràng buộc số dư và đại số.

Ví dụ, với \(a=-17,b=5\):

\[
-17=5(-4)+3.
\]

Đây là số dư không âm theo định lý toán học. Khi dùng toán tử lấy dư của một ngôn ngữ lập trình, phải kiểm tra quy ước của ngôn ngữ, đặc biệt với số âm, trước khi chuyển nguyên vẹn các bất đẳng thức về số dư vào chứng minh code.

## 8. Ứng dụng: Mọi số nguyên lớn hơn 1 có một ước nguyên tố

**Mệnh đề.** Nếu \(N\in\mathbb Z\) và \(N>1\), thì có số nguyên tố \(p\) chia hết \(N\).

Xét tập các ước lớn hơn 1:

\[
S=\{d\in\mathbb N:d>1\land d\mid N\}.
\]

Tập không rỗng vì \(N\in S\). Chọn \(p=\min S\).

Ta sẽ chứng minh \(p\) nguyên tố. Nếu không, \(p\) là hợp số, nên có thể viết:

\[
p=uv,\qquad 1<u<p,
\]

với \(u,v\) là các số nguyên dương lớn hơn 1. Vì \(u\mid p\) và \(p\mid N\), suy ra \(u\mid N\). Do \(u>1\), ta có \(u\in S\), nhưng \(u<p\), trái với cách chọn \(p\).

Vậy \(p\) là số nguyên tố và chia hết \(N\). \(\square\)

Lập luận không cần thử lần lượt các ước trong bản chứng minh. Nó chọn một đối tượng tối giản và cho thấy nếu đối tượng đó chưa có tính chất cần tìm, ta có thể tạo một ứng viên nhỏ hơn, gây mâu thuẫn.

## 9. Ứng dụng: Phân tích thành tích các số nguyên tố

**Mệnh đề.** Mọi số nguyên \(n\ge2\) đều biểu diễn được thành một tích hữu hạn các số nguyên tố.

Một số nguyên tố được xem là tích chỉ có một thừa số.

**Chứng minh bằng phản ví dụ nhỏ nhất.** Giả sử có số nguyên \(n\ge2\) không có biểu diễn như vậy. Tập các số này là tập con không rỗng của \(\mathbb N\), nên có phần tử nhỏ nhất \(m\).

Nếu \(m\) nguyên tố, nó đã là một tích gồm một số nguyên tố, trái với việc là phản ví dụ.

Nếu \(m\) hợp số, viết:

\[
m=ab,\qquad 2\le a<m,\qquad 2\le b<m.
\]

Do \(m\) là phản ví dụ nhỏ nhất, cả \(a\) và \(b\) đều có thể viết thành tích hữu hạn các số nguyên tố. Ghép hai tích đó, ta thu được một biểu diễn của \(m\) thành tích hữu hạn các số nguyên tố, tiếp tục mâu thuẫn.

Cả hai khả năng đều không cho một phản ví dụ. Vậy mệnh đề đúng. \(\square\)

Chứng minh này thiết lập sự tồn tại của phân tích. Tính duy nhất của phân tích là một kết quả khác, cần những nghĩa vụ riêng.

Tính nhỏ nhất cho phép dùng kết quả đối với cả \(a\) lẫn \(b\), dù chúng không nhất thiết bằng \(m-1\). Đây là mối liên hệ tự nhiên với quy nạp mạnh.

## 10. Không có dãy số tự nhiên giảm nghiêm ngặt vô hạn

Giả sử có một dãy:

\[
a_0>a_1>a_2>\cdots,
\qquad a_i\in\mathbb N.
\]

Tập các giá trị xuất hiện trong dãy không rỗng và là tập con của \(\mathbb N\), nên có phần tử nhỏ nhất \(a_j\). Nhưng dãy còn phần tử tiếp theo \(a_{j+1}<a_j\), trái với tính nhỏ nhất.

Vậy không có một dãy như vậy.

Có thể nhìn trực tiếp qua độ giảm: vì các giá trị là số nguyên, mỗi bước giảm nghiêm ngặt làm giá trị giảm ít nhất 1. Từ giá trị ban đầu \(a_0\), không thể thực hiện hơn \(a_0\) bước giảm mà vẫn ở trong \(\mathbb N\).

Điều này không cấm một dãy số tự nhiên vô hạn có các đoạn bằng nhau. Dãy \(1,1,1,\ldots\) không giảm nghiêm ngặt, nên không mâu thuẫn với kết quả.

## 11. Dùng đại lượng giảm để chứng minh chương trình kết thúc

Giả sử gán cho mỗi trạng thái của một vòng lặp một giá trị \(V\in\mathbb N\), và chứng minh rằng mỗi lần vòng lặp tiếp tục:

\[
V_{\text{sau}}<V_{\text{trước}}.
\]

Nếu vòng lặp chạy vô hạn, các giá trị \(V\) tạo một dãy số tự nhiên giảm nghiêm ngặt vô hạn. Điều đó không thể xảy ra, nên vòng lặp không thể tiếp tục vô hạn.

Ngoài đại lượng giảm, còn cần bảo đảm mỗi lần thực hiện thân vòng lặp thực sự kết thúc. Một thao tác con có thể không kết thúc sẽ không được giải quyết chỉ bằng việc đo các trạng thái giữa các lần lặp.

### Ví dụ chia đôi số nguyên không âm

```java
static void halveUntilZero(int n) {
    while (n > 0) {
        n = n / 2;
    }
}
```

Với tiền điều kiện \(n\ge0\), dùng \(V=n\). Khi điều kiện lặp đúng, \(n\ge1\), và phép chia số nguyên cho 2 cho:

\[
0\le\left\lfloor\frac n2\right\rfloor<n.
\]

Giá trị mới vẫn thuộc \(\mathbb N\) và nhỏ hơn giá trị cũ. Thân lặp chỉ có phép chia và gán kết thúc, nên hàm kết thúc.

Chứng minh này bảo đảm sự kết thúc. Muốn biết chính xác hoặc chặn tốt số lần lặp theo kích thước đầu vào, cần phân tích thêm mức độ giảm.

### Vì sao giảm trên số thực dương chưa đủ?

Trong mô hình số thực chính xác, quá trình:

\[
1,\frac12,\frac14,\frac18,\ldots
\]

giảm nghiêm ngặt nhưng mọi giá trị vẫn dương. Một vòng lặp dừng khi giá trị bằng 0 không được bảo đảm kết thúc chỉ từ lập luận “mỗi bước chia đôi”.

Đại lượng giảm cần thuộc một miền có tính chất không cho phép chuỗi giảm vô hạn phù hợp. Với đại lượng tự nhiên, nguyên lý thứ tự tốt cung cấp điều đó; với số thực dương, kết luận tương tự không đúng.

## 12. Các lỗi thường gặp

### 12.1. Áp dụng cho một tập chưa chứng minh không rỗng

Câu “chọn phần tử nhỏ nhất của \(S\)” cần căn cứ \(S\ne\varnothing\). Trong phản chứng, giả sử có phản ví dụ chính là căn cứ cho tập phản ví dụ không rỗng. Trong chứng minh chia có dư, phải tạo một phần dư ứng viên không âm trước khi chọn minimum.

### 12.2. Dùng sai miền

Một tập số thực dương hoặc một tập số nguyên không bị chặn dưới có thể không có phần tử nhỏ nhất. Nếu muốn dùng nguyên lý, phải đưa tập ứng viên về \(\mathbb N\) hoặc chứng minh điều kiện cấu trúc cần thiết bằng một lập luận riêng.

### 12.3. Tạo đối tượng nhỏ hơn nhưng nằm ngoài tập

Để mâu thuẫn với \(m=\min S\), cần có \(s\in S\) và \(s<m\). Chỉ đưa ra một số nhỏ hơn \(m\) chưa đủ. Nó phải giữ toàn bộ điều kiện định nghĩa tập ứng viên.

Trong chứng minh chia có dư, \(r-b\) phải vừa không âm vừa có dạng \(a-bq'\). Cả hai điều kiện đều đã được kiểm tra.

### 12.4. Nhầm nhỏ nhất với nhỏ tùy ý

Một đối tượng “khá nhỏ” không có tính chất của minimum. Nếu cần dùng mọi trường hợp nhỏ hơn đều đúng, phải chọn phản ví dụ nhỏ nhất bằng nguyên lý, không chỉ chọn một phản ví dụ bất kỳ.

### 12.5. Có đại lượng không tăng nhưng chưa giảm nghiêm ngặt

Nếu mỗi bước chỉ bảo đảm \(V_{\text{sau}}\le V_{\text{trước}}\), vòng lặp có thể giữ nguyên \(V\) mãi. Cần giảm nghiêm ngặt ở mỗi bước tiếp tục, hoặc một lập luận tiến triển khác đủ mạnh để loại bỏ sự trì hoãn vô hạn.

### 12.6. Chứng minh hai nguyên lý bằng nhau mà không có nền

Có thể suy quy nạp từ thứ tự tốt và suy thứ tự tốt từ quy nạp để thể hiện sự tương đương. Nhưng nếu đang xây dựng cả hai từ đầu, không thể coi việc mỗi nguyên lý dựa duy nhất vào nguyên lý kia là một nền tảng độc lập. Phải có nguyên lý hoặc hệ tiên đề đã được chấp nhận làm điểm bắt đầu.

## 13. Bài tập có lời giải

### Bài 1: Xác định phần tử nhỏ nhất

Cho \(S=\{3n+2:n\in\mathbb N\}\). Tìm \(\min S\).

**Lời giải:** Vì \(n\ge0\), mọi phần tử của \(S\) đều ít nhất bằng 2. Khi \(n=0\), ta được 2 thuộc \(S\). Vậy \(\min S=2\). Cần cả điều kiện cận dưới và điều kiện thuộc tập.

### Bài 2: Một tập không có minimum

Tập \(T=\{1/n:n\in\mathbb Z_{>0}\}\) có phần tử nhỏ nhất không?

**Lời giải:** Không. Với mỗi \(1/n\in T\), có \(1/(n+1)\in T\) nhỏ hơn. Tập này không phải tập con của \(\mathbb N\), nên không mâu thuẫn với nguyên lý thứ tự tốt của số tự nhiên.

### Bài 3: Đưa số nguyên về số tự nhiên

Nếu \(S\subseteq\mathbb Z\) không rỗng và mọi \(s\in S\) đều thỏa \(s\ge-5\), có thể chọn phần tử nhỏ nhất không?

**Lời giải:** Có. Tập \(\{s+5:s\in S\}\) là tập con không rỗng của \(\mathbb N\), nên có minimum. Trừ 5 khỏi minimum đó cho minimum của \(S\).

### Bài 4: Bất đẳng thức bằng phản ví dụ nhỏ nhất

Dùng nguyên lý thứ tự tốt để chứng minh \(2^n\ge n+1\) với mọi \(n\in\mathbb N\).

**Lời giải:** Giả sử có chỉ số sai và chọn chỉ số sai nhỏ nhất \(m\). Tại 0, bất đẳng thức đúng, nên \(m\ge1\). Do \(m-1<m\), ta có \(2^{m-1}\ge m\). Suy ra:

\[
2^m\ge2m\ge m+1,
\]

vì \(m\ge1\). Điều này trái với việc \(m\) là chỉ số sai. Vậy không có phản ví dụ.

### Bài 5: Kiểm tra đại lượng giảm

Một vòng lặp có đại lượng nguyên \(V\), mỗi bước giảm 1, nhưng không biết \(V\) có bị chặn dưới không. Có thể kết luận kết thúc chỉ từ đó không?

**Lời giải:** Không. Dãy \(0,-1,-2,\ldots\) giảm mãi trên \(\mathbb Z\). Cần chứng minh \(V\) ở trong \(\mathbb N\), hoặc có một cận dưới cố định để chuyển về số tự nhiên, cùng những điều kiện thực thi cần thiết.

### Bài 6: Kiểm tra đối tượng nhỏ hơn

Trong một chứng minh, đã chọn \(m=\min S\). Một người tìm được \(t<m\) nhưng chưa biết \(t\in S\), rồi kết luận mâu thuẫn. Lập luận thiếu gì?

**Lời giải:** Thiếu việc chứng minh \(t\) thuộc chính tập \(S\). Tính nhỏ nhất chỉ so sánh \(m\) với các phần tử của \(S\), không với mọi số trong miền rộng hơn.

## 14. Cách nhận ra nơi nên dùng nguyên lý thứ tự tốt

Nguyên lý này thường phù hợp khi đối tượng có một kích thước nguyên không âm và một đối tượng tối giản sẽ dễ phân tích hơn. Một phản ví dụ nhỏ nhất có thể không phân rã tiếp được; một phần dư nhỏ nhất có thể buộc phải nằm dưới số chia; một trạng thái có độ đo nhỏ nhất không thể có bước tiếp tục làm độ đo giảm.

Khi sử dụng, hãy viết rõ tập ứng viên, chứng minh nó không rỗng, chọn phần tử nhỏ nhất và kiểm tra mọi đối tượng nhỏ hơn được tạo ra vẫn thuộc tập. Bốn việc đó biến trực giác “chọn cái nhỏ nhất” thành một lập luận có căn cứ và dùng được trong chứng minh toán học cũng như phân tích sự kết thúc của chương trình.