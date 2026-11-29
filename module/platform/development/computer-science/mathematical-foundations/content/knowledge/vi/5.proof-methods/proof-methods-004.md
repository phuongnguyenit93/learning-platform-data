# Chứng minh bằng phản chứng

Chứng minh bằng phản chứng bắt đầu bằng việc giả sử điều cần chứng minh là sai. Nếu giả sử ấy, kết hợp với những dữ kiện hợp lệ, dẫn đến một điều không thể xảy ra, ta loại bỏ giả sử và kết luận phát biểu ban đầu đúng.

Ví dụ, muốn chứng minh không tồn tại số thực dương nhỏ nhất, ta có thể giả sử có một số như vậy, gọi là \(a\). Nhưng \(a/2\) vẫn dương và nhỏ hơn \(a\), trái với tính nhỏ nhất. Mâu thuẫn không nằm ở phép chia; nó nằm ở việc giả sử có một phần tử nhỏ nhất trong tập các số thực dương.

Trong chương **Phương pháp chứng minh**, phản chứng giúp xử lý các khẳng định về sự không tồn tại, tính vô hạn, tính duy nhất và giới hạn của thuật toán. Đây là một công cụ quan trọng để lập luận chặt chẽ về cấu trúc toán học và tính đúng đắn trong khoa học máy tính.

## 1. Khuôn logic của phản chứng

Gọi \(T\) là phát biểu cần chứng minh. Trong logic cổ điển, khuôn phản chứng là:

\[
\begin{array}{l}
\text{Giả sử }\neg T.\\
\text{Từ giả thiết đó và các dữ kiện hợp lệ, suy ra mâu thuẫn }\bot.\\
\text{Vậy }T\text{ đúng.}
\end{array}
\]

Ký hiệu \(\bot\) biểu thị một điều không thể đúng. Chẳng hạn, ta suy ra đồng thời \(A\) và \(\neg A\), suy ra \(0=1\), hoặc suy ra \(x<x\) trong một miền có thứ tự nghiêm ngặt.

Có thể tóm tắt nguyên tắc bằng:

\[
(\neg T\rightarrow\bot)\rightarrow T.
\]

Điểm quyết định là **mâu thuẫn phải được suy ra hợp lệ**. Một phép biến đổi sai cũng có thể tạo ra điều vô lý, nhưng điều đó chỉ cho thấy lập luận có lỗi, không chứng minh được \(T\).

Trong một số hệ logic khác, bước từ phủ định kép sang khẳng định cần được xem xét riêng. Bài này sử dụng logic cổ điển, là phạm vi thông thường của các chứng minh toán học nhập môn đang xét.

## 2. Với mệnh đề điều kiện, phải giữ giả thiết và phủ định kết luận

Giả sử mục tiêu là:

\[
P\rightarrow Q.
\]

Phủ định của toàn bộ phát biểu là:

\[
\neg(P\rightarrow Q)\equiv P\land\neg Q.
\]

Vì thế, để phản chứng, ta giả sử đồng thời:

- \(P\) đúng: giữ lại điều kiện của đề bài.
- \(Q\) sai: phủ định điều cần suy ra.

Rồi từ hai điều đó suy ra mâu thuẫn.

Ví dụ, để chứng minh “Nếu \(n\) là số nguyên chẵn thì \(n^2\) chẵn”, giả sử \(n\) chẵn nhưng \(n^2\) không chẵn. Từ \(n=2k\) với \(k\in\mathbb Z\), suy ra \(n^2=2(2k^2)\), nên \(n^2\) chẵn. Điều này mâu thuẫn với giả sử \(n^2\) không chẵn.

Không nên bắt đầu bằng việc giả sử “\(n\) không chẵn” rồi xem đó là phủ định của cả mệnh đề điều kiện. Đầu vào không thỏa tiền đề không phải trường hợp vi phạm một khẳng định dạng “nếu… thì…”.

## 3. Phủ định đúng phát biểu có lượng từ

Một phản chứng có thể đi sai ngay từ câu mở đầu nếu phủ định sai mục tiêu.

| Điều cần chứng minh | Giả sử dùng để phản chứng |
|---|---|
| \(\forall x\in D,\ P(x)\) | Có \(a\in D\) sao cho \(\neg P(a)\) |
| \(\exists x\in D,\ P(x)\) | \(\forall x\in D,\ \neg P(x)\) |
| Không tồn tại \(x\in D\) thỏa \(P(x)\) | Tồn tại \(a\in D\) thỏa \(P(a)\) |
| \(\forall x\in A,\exists y\in B,\ R(x,y)\) | Có \(a\in A\) sao cho mọi \(y\in B\) đều không thỏa \(R(a,y)\) |
| Có nhiều nhất một đối tượng thỏa \(P\) | Có hai đối tượng khác nhau cùng thỏa \(P\) |

Hai quy tắc cơ bản là:

\[
\neg(\forall x\in D,\ P(x))
\equiv
\exists x\in D,\ \neg P(x),
\]

\[
\neg(\exists x\in D,\ P(x))
\equiv
\forall x\in D,\ \neg P(x).
\]

Thứ tự các lượng từ được giữ nguyên khi đưa phủ định vào trong; mỗi lượng từ đổi loại. Ví dụ:

\[
\neg\bigl(\forall x\in A,\exists y\in B,\ R(x,y)\bigr)
\equiv
\exists x\in A,\forall y\in B,\neg R(x,y).
\]

Với phát biểu “có đúng một”, phủ định có hai khả năng: không có đối tượng nào, hoặc có ít nhất hai đối tượng khác nhau. Vì vậy, nếu muốn chứng minh đúng một, thường nên tách phần tồn tại và phần duy nhất; phản chứng có thể được dùng riêng cho phần duy nhất.

## 4. Một quy trình thực hành

Có thể tổ chức phản chứng theo năm bước.

1. **Viết rõ mục tiêu và miền xét.** Xác định điều kiện nào là giả thiết cố định của bài.
2. **Phủ định đúng mục tiêu.** Với một mệnh đề điều kiện, giữ tiền đề và phủ định hậu quả.
3. **Khai triển giả sử thành dữ kiện dùng được.** Đặt tên nhân chứng, viết định nghĩa, ghi các giới hạn của đối tượng.
4. **Suy luận đến một mâu thuẫn cụ thể.** Nêu rõ hai điều không thể đồng thời đúng.
5. **Đóng giả sử tạm thời.** Kết luận rằng phủ định bị loại bỏ, nên mục tiêu ban đầu đúng.

Khi tìm hướng giải, có thể làm việc nháp từ nhiều phía. Trong bản chứng minh cuối, cần thể hiện rõ dữ kiện nào đã được phép dùng và mâu thuẫn được suy ra bằng cách nào.

## 5. Ví dụ 1: Không có số thực dương nhỏ nhất

**Mệnh đề.** Tập số thực dương không có phần tử nhỏ nhất.

**Chứng minh.** Giả sử ngược lại rằng có một số thực dương nhỏ nhất, gọi là \(a\). Khi đó:

\[
a>0
\quad\text{và}\quad
\forall x\in\mathbb R,\ x>0\rightarrow a\le x.
\]

Xét \(b=a/2\). Vì \(a>0\), ta có:

\[
0<b<a.
\]

Do \(b\) là số thực dương, tính nhỏ nhất của \(a\) đòi hỏi \(a\le b\). Nhưng ta vừa có \(b<a\), mâu thuẫn.

Vậy không tồn tại số thực dương nhỏ nhất. \(\square\)

### Vì sao miền quan trọng?

Chứng minh này không áp dụng nguyên vẹn cho tập số nguyên dương. Nếu \(a=1\), số \(a/2\) không phải số nguyên dương, nên không nằm trong miền để phản bác tính nhỏ nhất. Tập số nguyên dương thực sự có phần tử nhỏ nhất là 1.

Đối tượng tạo ra trong phản chứng phải thuộc đúng miền. Việc tìm một giá trị nhỏ hơn nhưng nằm ngoài miền chưa tạo thành mâu thuẫn.

## 6. Ví dụ 2: Căn bậc hai của 2 là số vô tỉ

**Mệnh đề.** \(\sqrt2\notin\mathbb Q\).

Một số hữu tỉ có thể viết dưới dạng \(p/q\), trong đó \(p,q\in\mathbb Z\), \(q\ne0\). Có thể rút gọn để tử và mẫu không có ước chung lớn hơn 1; chọn thêm \(q>0\).

### 6.1. Bổ đề về tính chẵn

Nếu bình phương của một số nguyên là chẵn thì số nguyên đó chẵn.

Để thấy điều này, nếu một số nguyên \(r\) lẻ thì \(r=2k+1\) với \(k\in\mathbb Z\), và:

\[
r^2=(2k+1)^2=4k^2+4k+1=2(2k^2+2k)+1,
\]

nên \(r^2\) lẻ. Do mỗi số nguyên hoặc chẵn hoặc lẻ, \(r^2\) chẵn không thể xảy ra khi \(r\) lẻ. Vậy \(r\) chẵn.

Bổ đề này được giải thích trước để tránh dùng một tính chất chưa có căn cứ trong chứng minh chính.

### 6.2. Chứng minh chính

Giả sử ngược lại rằng \(\sqrt2\) là số hữu tỉ. Khi đó có thể viết:

\[
\sqrt2=\frac pq,
\qquad p,q\in\mathbb Z,
\qquad q>0,
\qquad \gcd(p,q)=1.
\]

Bình phương hai vế rồi nhân với \(q^2\), ta được:

\[
p^2=2q^2.
\]

Do đó \(p^2\) chẵn, nên theo bổ đề, \(p\) chẵn. Viết \(p=2k\) với \(k\in\mathbb Z\). Thay vào đẳng thức:

\[
4k^2=2q^2,
\]

suy ra:

\[
q^2=2k^2.
\]

Vậy \(q^2\) chẵn và \(q\) chẵn. Cả \(p\) và \(q\) đều chia hết cho 2, trái với \(\gcd(p,q)=1\).

Giả sử \(\sqrt2\in\mathbb Q\) dẫn đến mâu thuẫn, nên \(\sqrt2\) là số vô tỉ. \(\square\)

### 6.3. Điểm làm chứng minh khép kín

Không phải việc “tử và mẫu đều chẵn” tự nó luôn vô lý. Chẳng hạn, phân số \(2/4\) có cả tử và mẫu chẵn hoàn toàn hợp lệ. Mâu thuẫn chỉ xuất hiện vì ta đã chọn biểu diễn **tối giản** ngay từ đầu.

Ngoài ra, bổ đề về tính chẵn được áp dụng cho các số nguyên \(p,q\), đúng miền của bổ đề. Từng điều kiện ban đầu đều có vai trò trong chuỗi suy luận.

## 7. Ví dụ 3: Có vô hạn số nguyên tố

**Mệnh đề.** Tập các số nguyên tố là vô hạn.

Ta dùng tính chất: mọi số nguyên \(N>1\) có ít nhất một ước nguyên tố. Có thể giải thích ngắn gọn bằng cách chọn ước nhỏ nhất \(d>1\) của \(N\). Nếu \(d\) hợp số, nó có một ước nằm nghiêm ngặt giữa 1 và \(d\), cũng là ước của \(N\), trái với cách chọn \(d\). Do đó \(d\) nguyên tố.

**Chứng minh.** Giả sử chỉ có hữu hạn số nguyên tố, liệt kê đầy đủ là:

\[
p_1,p_2,\ldots,p_k.
\]

Vì 2 là số nguyên tố, danh sách không rỗng. Xét số nguyên:

\[
N=p_1p_2\cdots p_k+1.
\]

Ta có \(N>1\), nên \(N\) có một ước nguyên tố \(q\). Theo giả sử danh sách đã đầy đủ, \(q\) phải bằng một \(p_i\) nào đó. Khi ấy \(q\) chia hết tích \(p_1p_2\cdots p_k\), đồng thời chia hết \(N\). Vì vậy \(q\) phải chia hết hiệu:

\[
N-p_1p_2\cdots p_k=1.
\]

Điều này không thể xảy ra vì số nguyên tố \(q\ge2\) không chia hết 1. Mâu thuẫn với giả sử có một danh sách hữu hạn chứa mọi số nguyên tố.

Vậy có vô hạn số nguyên tố. \(\square\)

### Không cần khẳng định N nguyên tố

Số \(N\) có thể là nguyên tố hoặc hợp số. Chứng minh chỉ cần một ước nguyên tố của \(N\), và chứng minh rằng ước đó không thể nằm trong danh sách ban đầu.

Đổi bước này thành “\(N\) chắc chắn nguyên tố” là thêm một khẳng định không được bảo đảm. Tính đúng của một chứng minh phụ thuộc vào điều nó thực sự cần và đã lập luận được, không phụ thuộc vào việc kết quả cuối cùng vốn là một định lý đúng.

## 8. Ví dụ 4: Không thể gán mã khác nhau khi thiếu mã

Giả sử có \(n+1\) đối tượng cần được gán mã, nhưng chỉ có \(n\) mã, với \(n\) là số nguyên không âm. Mỗi đối tượng phải nhận đúng một mã.

**Mệnh đề.** Không thể gán sao cho mọi đối tượng đều có mã khác nhau.

Đây là một dạng của nguyên lý Dirichlet, còn gọi là nguyên lý chuồng bồ câu.

**Chứng minh.** Giả sử có cách gán mã mà không có hai đối tượng khác nhau nhận cùng mã. Khi đó mỗi mã được dùng cho nhiều nhất một đối tượng. Vì có \(n\) mã, tổng số đối tượng được gán mã nhiều nhất là \(n\).

Nhưng giả thiết yêu cầu gán mã cho toàn bộ \(n+1\) đối tượng, nên phải có:

\[
n+1\le n,
\]

mâu thuẫn. Vậy phải có hai đối tượng khác nhau nhận cùng mã, hoặc không thể hoàn thành việc gán theo yêu cầu. \(\square\)

Trong phần mềm, lập luận này giúp nhận diện giới hạn của không gian định danh, số trạng thái hoặc số ô lưu trữ. Điều kiện “mỗi đối tượng nhận đúng một mã” và “chỉ có \(n\) mã” phải được giữ rõ; thay đổi một trong hai sẽ thay đổi kết luận.

Với \(n=0\), không có mã để gán cho một đối tượng, nên yêu cầu đã không thể thực hiện. Trường hợp này phù hợp với kết luận, dù không có một phép gán hoàn chỉnh nào để xét va chạm.

## 9. Dùng phản chứng để chứng minh một bước của thuật toán

Xét tìm kiếm nhị phân trên mảng số nguyên được sắp xếp không giảm:

\[
a[0]\le a[1]\le\cdots\le a[n-1].
\]

Giả sử khoảng đang xét là \([L,R]\), chọn chỉ số giữa \(m\) với \(L\le m\le R\), và thấy:

\[
a[m]<target.
\]

Thuật toán loại các vị trí từ \(L\) đến \(m\). Vì sao việc loại này an toàn?

**Lập luận phản chứng.** Giả sử có một chỉ số \(j\) với \(L\le j\le m\) và \(a[j]=target\). Do mảng sắp xếp không giảm và \(j\le m\), ta có:

\[
a[j]\le a[m]<target.
\]

Nhưng \(a[j]=target\), nên suy ra \(target<target\), mâu thuẫn. Vậy không có vị trí nào trong đoạn bị loại chứa giá trị cần tìm.

Nhánh \(a[m]>target\) được lập luận tương tự cho đoạn từ \(m\) đến \(R\).

Phản chứng ở đây hoàn thành một nghĩa vụ: chứng minh việc loại một đoạn không bỏ sót nghiệm. Để chứng minh toàn bộ tìm kiếm nhị phân, còn phải kiểm tra bất biến của khoảng tìm kiếm, chỉ số hợp lệ, các đường trả về và sự kết thúc. Một bước loại đoạn đúng chưa tự bao trùm toàn bộ thuật toán.

Nếu bỏ giả thiết mảng đã sắp xếp, bất đẳng thức \(a[j]\le a[m]\) không còn được bảo đảm. Khi đó chứng minh không dùng được và việc loại đoạn có thể sai.

## 10. Dùng phản chứng để lập luận về giới hạn thuật toán

Phản chứng không chỉ chứng minh một chương trình đúng; nó còn có thể chứng minh một công việc không thể được bảo đảm với quá ít thông tin.

### 10.1. Mô hình bài toán

Xét một thuật toán xác định có nhiệm vụ trả lời liệu mảng độ dài \(n\ge1\) có chứa số 0 hay không. Giả sử:

- Mảng không có thông tin thứ tự hoặc tóm tắt bổ sung.
- Các phần tử có thể là 0 hoặc 1.
- Thuật toán chỉ biết giá trị phần tử bằng cách đọc vị trí đó.
- Thuật toán phải trả lời đúng với mọi mảng trong miền.

Cần chứng minh: trong trường hợp xấu nhất, thuật toán phải đọc ít nhất \(n\) vị trí. Điều đó tạo một cận dưới tuyến tính theo số lần đọc phần tử.

### 10.2. Giả sử có cách tránh đọc một vị trí

Chạy thuật toán trên mảng toàn số 1. Vì thuật toán đúng, nó phải kết luận không có số 0.

Giả sử thuật toán kết luận như vậy mà chưa đọc hết \(n\) vị trí. Chọn một vị trí chưa đọc, gọi là \(j\). Tạo mảng khác giống mảng ban đầu ở mọi vị trí, trừ:

\[
a[j]=0.
\]

Trên mảng mới, mọi giá trị thuật toán đã đọc trong lần chạy trước vẫn là 1. Vì thuật toán xác định và nhận cùng thông tin qua từng bước, nó thực hiện cùng các lựa chọn đọc và trả về cùng kết quả như trước. Đặc biệt, nó vẫn không đọc vị trí \(j\).

Nhưng mảng mới có số 0. Kết quả “không có số 0” sai, mâu thuẫn với yêu cầu thuật toán đúng trên mọi mảng.

Vậy trên mảng toàn số 1, thuật toán phải đọc mọi vị trí trước khi kết luận. Do đó trường hợp xấu nhất cần ít nhất \(n\) lần đọc vị trí khác nhau. \(\square\)

### 10.3. Điều gì tạo ra mâu thuẫn?

Hai đầu vào khác nhau về đáp án đúng nhưng không khác nhau về những gì thuật toán đã quan sát. Nếu thuật toán dừng quá sớm, nó không có đủ thông tin để phân biệt hai đầu vào và sẽ sai ở ít nhất một đầu vào.

Kết luận phụ thuộc vào mô hình. Nếu có chỉ mục, dữ liệu tóm tắt đã được tính trước hoặc một điều kiện đặc biệt về đầu vào, có thể xuất hiện cách giải khác. Lập luận không được tự mở rộng sang các bài toán có nguồn thông tin bổ sung.

## 11. Phản chứng, phản đảo và phản ví dụ khác nhau thế nào?

### 11.1. Phản chứng

Để chứng minh \(P\rightarrow Q\), giả sử \(P\land\neg Q\), rồi suy ra mâu thuẫn.

Điểm cuối của lập luận là một cặp dữ kiện không thể cùng đúng hoặc một điều bất khả khác.

### 11.2. Phản đảo

Để chứng minh \(P\rightarrow Q\), có thể chứng minh mệnh đề tương đương:

\[
\neg Q\rightarrow\neg P.
\]

Ta bắt đầu từ \(\neg Q\) và đi đến \(\neg P\). Không nhất thiết phải thêm giả thiết \(P\) và trình bày một mâu thuẫn riêng.

Ví dụ, để chứng minh “\(n^2\) chẵn thì \(n\) chẵn”, có thể chứng minh “\(n\) lẻ thì \(n^2\) lẻ”. Đây là phản đảo. Cũng có thể trình bày bằng phản chứng: giả sử \(n^2\) chẵn và \(n\) lẻ, rồi suy ra \(n^2\) vừa chẵn vừa lẻ.

Hai phương pháp có thể dùng chung phép biến đổi, nhưng cách tổ chức giả thiết và mục tiêu khác nhau.

### 11.3. Phản ví dụ

Để bác bỏ \(\forall x\in D,\ P(x)\), chỉ cần chỉ ra một \(a\in D\) làm \(P(a)\) sai. Đây là chứng minh rằng khẳng định phổ quát sai, không phải chứng minh nó đúng bằng phản chứng.

Ví dụ, câu “mọi số nguyên tố đều lẻ” bị bác bỏ bởi số 2. Không cần giả sử ngược lại để chứng minh một định lý đúng ở đây; chính câu đã cho là sai.

### 11.4. Chứng minh một phủ định

Muốn chứng minh \(\neg P\), ta có thể giả sử \(P\) rồi suy ra mâu thuẫn. Cấu trúc này thường được gọi là phản chứng trong trình bày nhập môn. Về mặt logic, nó cũng trực tiếp thể hiện nội dung “\(P\) dẫn đến điều không thể xảy ra”.

Nhận biết mục tiêu cụ thể giúp tránh nhầm việc “giả sử \(P\)” đang phục vụ chứng minh \(P\), \(\neg P\) hay một mệnh đề điều kiện.

## 12. Thế nào là một mâu thuẫn đủ rõ?

Các dạng thường gặp gồm:

| Dữ kiện đang có | Kết quả suy ra | Mâu thuẫn |
|---|---|---|
| \(x>0\) | \(x\le0\) | Hai điều kiện loại trừ nhau |
| \(a\) nhỏ nhất trong \(D\) | Có \(b\in D\), \(b<a\) | Vi phạm định nghĩa nhỏ nhất |
| \(p/q\) tối giản | \(p,q\) cùng chia hết cho 2 | Vi phạm tính tối giản |
| Danh sách chứa mọi phần tử cần xét | Tạo được phần tử cần xét nằm ngoài danh sách | Vi phạm tính đầy đủ |
| Thuật toán đúng trên mọi đầu vào | Có đầu vào hợp lệ mà thuật toán trả lời sai | Vi phạm giả thiết đúng đắn |

“Không hợp lý”, “khó tin” hoặc “không tìm được ví dụ” chưa phải mâu thuẫn toán học. Cần chỉ ra chính xác điều kiện nào không thể đồng thời được thỏa mãn.

Trong một miền khác, cùng một ký hiệu có thể có quy tắc khác. Chẳng hạn, suy luận dùng thứ tự của số thực cần được thực hiện trong miền có thứ tự thích hợp. Không nên dựa vào trực giác ngoài mô hình đã chọn.

## 13. Những lỗi thường gặp

### 13.1. Phủ định quá mạnh

Phủ định của “mọi phần tử có tính chất \(P\)” là “có ít nhất một phần tử không có \(P\)”, không phải “mọi phần tử đều không có \(P\)”. Nếu giả sử điều mạnh hơn mức phủ định thật sự, mâu thuẫn thu được có thể chỉ bác bỏ giả sử mạnh ấy.

### 13.2. Dùng kết luận cần chứng minh làm dữ kiện

Trong chứng minh \(\sqrt2\) vô tỉ, không được dùng ngay câu “\(\sqrt2\) không thể viết thành phân số” để tạo mâu thuẫn với giả sử hữu tỉ. Đó chính là điều cần chứng minh, nên lập luận sẽ vòng tròn.

Cần suy ra mâu thuẫn từ tính nguyên, phương trình, tính chẵn và điều kiện tối giản như ở chứng minh đầy đủ.

### 13.3. Tạo mâu thuẫn bằng phép biến đổi không hợp lệ

Chia cho 0, khử một biểu thức chưa biết khác 0 hoặc đảo chiều bất đẳng thức sai có thể tạo ra \(0=1\). Mâu thuẫn đó không có giá trị vì chuỗi suy luận đã hỏng trước khi đến đích.

### 13.4. Quên một giả thiết cần thiết

Trong ví dụ căn bậc hai của 2, nếu không chọn phân số tối giản, việc tử và mẫu cùng chẵn không gây mâu thuẫn. Trong ví dụ tìm kiếm nhị phân, nếu không có thứ tự mảng, không thể so sánh phần tử ở bên trái với phần tử giữa.

Một giả thiết cần được nêu trước khi sử dụng, không bổ sung sau khi đã thấy chứng minh thiếu căn cứ.

### 13.5. Chưa tìm được mâu thuẫn nhưng vẫn kết luận

Nếu giả sử phủ định rồi suy luận một lúc mà không thấy vô lý, chưa thể kết luận phát biểu đúng hoặc sai. Có thể cần một ý tưởng khác, cần bổ đề, hoặc phát biểu ban đầu thực sự sai.

Phản chứng là một nghĩa vụ suy luận, không phải một nghi thức chỉ cần mở đầu bằng “giả sử ngược lại”.

### 13.6. Không xác định giả sử nào bị bác bỏ

Khi mâu thuẫn được suy ra từ giả thiết bài toán, các định lý hợp lệ và giả sử tạm thời \(\neg T\), ta loại bỏ \(\neg T\). Nếu còn đưa vào một giả sử tùy tiện không được bảo đảm, mâu thuẫn chưa nhất thiết bác bỏ \(\neg T\) riêng lẻ.

Ví dụ, từ “\(x>0\)” và giả sử thêm “\(x<0\)” ta dễ suy ra mâu thuẫn, nhưng điều đó chỉ cho thấy hai giả sử không thể cùng đúng. Không thể dùng một giả sử thêm tùy ý để chứng minh bất kỳ mục tiêu nào mình muốn.

## 14. Khi nào nên thử phản chứng?

Phản chứng thường thuận lợi khi:

- Phủ định của kết luận cung cấp một đối tượng cụ thể để phân tích, như một phản ví dụ, một phần tử nhỏ nhất hoặc một danh sách hữu hạn.
- Có một tính chất cực trị hoặc tối giản dễ bị phá vỡ bằng cách tạo một đối tượng tốt hơn.
- Cần chứng minh không thể tồn tại một cấu hình thỏa tất cả điều kiện.
- Cần chứng minh một thuật toán không thể luôn đúng nếu dùng quá ít thông tin.
- Lập luận trực tiếp khó bắt đầu, nhưng giả sử thất bại làm xuất hiện các ràng buộc mạnh.

Nếu đã có một lập luận trực tiếp ngắn, rõ và đầy đủ, có thể dùng lập luận đó. Chẳng hạn, tính chẵn của tổng hai số chẵn đi ngay từ định nghĩa; bọc thêm một giả sử phản chứng không tạo thêm nội dung cần thiết.

## 15. Bài tập có lời giải

### Bài 1: Không có số nguyên lớn nhất

Chứng minh tập số nguyên không có phần tử lớn nhất bằng phản chứng.

**Lời giải:** Giả sử có số nguyên lớn nhất \(M\). Khi đó \(M+1\in\mathbb Z\) và \(M+1>M\), trái với tính lớn nhất của \(M\). Vậy không có số nguyên lớn nhất.

### Bài 2: Tính duy nhất

Cho \(a\in\mathbb R\) và \(a\ne0\). Chứng minh phương trình \(ax=b\) có nhiều nhất một nghiệm thực bằng phản chứng.

**Lời giải:** Giả sử có hai nghiệm thực khác nhau \(x,y\). Khi đó \(ax=b=ay\), nên \(a(x-y)=0\). Do \(a\ne0\), suy ra \(x-y=0\), tức \(x=y\), mâu thuẫn. Vậy có nhiều nhất một nghiệm.

Lời giải này chỉ chứng minh duy nhất theo nghĩa nhiều nhất một. Nếu cần đúng một nghiệm, phải thêm tồn tại, chẳng hạn chọn \(x=b/a\) và kiểm tra.

### Bài 3: Phủ định mệnh đề phổ quát

Muốn chứng minh “mọi phần tử của tập \(D\) đều có tính chất \(P\)” bằng phản chứng, một người giả sử “không phần tử nào của \(D\) có \(P\)”. Cách mở đầu đó có đúng không?

**Lời giải:** Không phải phủ định chính xác. Cần giả sử tồn tại ít nhất một \(a\in D\) sao cho \(\neg P(a)\). Giả sử không phần tử nào có \(P\) mạnh hơn trong nhiều trường hợp; bác bỏ nó chưa loại được khả năng chỉ một số phần tử không có \(P\).

### Bài 4: Tạo một đối tượng cùng miền

Một người muốn chứng minh “không có số nguyên dương nhỏ nhất” bằng cách giả sử \(m\) nhỏ nhất rồi lấy \(m/2\). Sai sót ở đâu?

**Lời giải:** \(m/2\) không nhất thiết là số nguyên. Với \(m=1\), giá trị \(1/2\) nằm ngoài miền số nguyên dương. Không có phản bác hợp lệ nào đối với tính nhỏ nhất của 1; phát biểu cần chứng minh thực tế sai.

### Bài 5: Kiểm tra số nguyên tố

Trong chứng minh có vô hạn số nguyên tố, có cần chứng minh \(p_1p_2\cdots p_k+1\) là số nguyên tố không?

**Lời giải:** Không. Chỉ cần số đó lớn hơn 1 nên có một ước nguyên tố. Ước ấy không thể nằm trong danh sách, vì nếu có thì nó chia cả tích lẫn tích cộng 1, nên chia 1, điều không thể xảy ra.

### Bài 6: Phát hiện thiếu giả thiết thuật toán

Một người nói: “Nếu phần tử giữa nhỏ hơn `target`, mọi phần tử bên trái cũng nhỏ hơn `target`”. Lập luận này cần giả thiết nào?

**Lời giải:** Cần mảng sắp xếp không giảm theo chỉ số, hoặc một điều kiện tương đương bảo đảm phần tử bên trái không lớn hơn phần tử giữa. Không có giả thiết đó, một phần tử bằng `target` vẫn có thể nằm bên trái.

## 16. Kiểm tra một chứng minh phản chứng trước khi kết thúc

Trước khi đặt dấu kết thúc, cần xác định được:

- Phát biểu gốc và phủ định được giả sử có đúng là hai mặt đối lập logic không?
- Những đối tượng được tạo ra có nằm trong miền và thỏa các điều kiện cần dùng không?
- Các định lý, phép chia và phép biến đổi đã đủ điều kiện áp dụng chưa?
- Mâu thuẫn cụ thể là gì, và nó đối lập với giả thiết nào?
- Có giả sử phụ tùy tiện hoặc việc dùng trước kết luận cần chứng minh không?
- Sau khi loại bỏ giả sử tạm thời, kết luận có khớp toàn bộ mục tiêu không?

Một phản chứng hoàn chỉnh cho thấy một tình huống giả định không thể tồn tại trong mô hình đang xét. Sức thuyết phục nằm ở phủ định đúng, chuỗi suy luận hợp lệ và mâu thuẫn được chỉ rõ.