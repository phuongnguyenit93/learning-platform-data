# Mệnh đề, định nghĩa, giả thiết, định lý và chứng minh

## 1. Năm thành phần của một lập luận có thể kiểm tra

Khi đọc một tài liệu thuật toán, bạn có thể gặp câu: “Với mảng đã sắp xếp tăng dần, thuật toán trả về đúng vị trí của phần tử cần tìm nếu phần tử đó tồn tại.” Để đánh giá câu này, cần biết “sắp xếp tăng dần” nghĩa là gì, đầu vào nào được chấp nhận, kết quả cụ thể phải thỏa điều gì và vì sao các bước xử lý bảo đảm kết quả đó.

Năm khái niệm trong bài giúp tách các vai trò ấy:

| Thành phần | Vai trò | Câu hỏi cần đặt |
| --- | --- | --- |
| Mệnh đề | Phát biểu có giá trị đúng hoặc sai trong ngữ cảnh xác định | Chính xác điều gì đang được khẳng định? |
| Định nghĩa | Quy định ý nghĩa của thuật ngữ hoặc ký hiệu | Từ này được dùng theo điều kiện nào? |
| Giả thiết | Điều kiện được chấp nhận khi xét một lập luận | Kết luận dựa vào những điều kiện gì? |
| Định lý | Khẳng định toán học đã được chứng minh trong một hệ giả thiết | Kết quả nào có thể sử dụng khi thỏa điều kiện? |
| Chứng minh | Chuỗi suy luận đưa từ giả thiết và kết quả đã biết đến kết luận | Từng bước suy ra từ đâu? |

Trong chương **Bản đồ nền tảng toán** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, các khái niệm này là công cụ đọc và viết những lập luận về dữ liệu, thuật toán và tính đúng đắn. Bạn sẽ dùng lại chúng khi học logic, tập hợp, quan hệ, hàm, quy nạp và toán rời rạc.

Mục tiêu của bài là giúp bạn đọc một phát biểu mà không trộn lẫn điều được quy ước với điều phải chứng minh, đồng thời tự viết được một lập luận ngắn có đủ miền xét, giả thiết và kết luận.

## 2. Mệnh đề: điều có thể đúng hoặc sai

### 2.1. Tính xác định quan trọng hơn việc ta đã biết đáp án

Một **mệnh đề** là phát biểu có giá trị chân lý xác định: đúng hoặc sai, khi ngữ cảnh và ý nghĩa của các thuật ngữ đã được cố định.

Ví dụ:

- “7 là số nguyên tố” là mệnh đề đúng.
- “8 là số nguyên tố” là mệnh đề sai.
- “Mảng `[2, 5, 5]` không giảm” là mệnh đề đúng nếu “không giảm” có định nghĩa thông thường.

Một phát biểu sai vẫn là mệnh đề. Từ “mệnh đề” không tự bảo đảm tính đúng.

Ngược lại:

- “Hãy sắp xếp mảng” là yêu cầu, không khẳng định điều đúng hay sai.
- “Thuật toán này rất tốt” chưa đủ chính xác nếu “tốt” chưa có tiêu chí.
- “\(n\) là số chẵn” chưa phải một mệnh đề đóng nếu chưa xác định \(n\), miền xét hoặc lượng từ áp dụng cho \(n\).

Một mệnh đề cũng có thể có giá trị chân lý mà người đọc chưa biết. Việc chưa biết cách chứng minh không làm phát biểu mất tư cách mệnh đề.

### 2.2. Phát biểu chứa biến thường là một vị từ

Ký hiệu:

\[
E(n): \text{“}\,n\text{ là số chẵn”}, \qquad n \in \mathbb{Z}.
\]

Đây là một vị từ theo \(n\). Ta có thể tạo mệnh đề bằng cách thay giá trị cụ thể:

\[
E(6) \quad \text{hoặc} \quad E(7),
\]

hoặc bằng cách dùng lượng từ:

\[
\forall n \in \mathbb{Z},\ E(n)
\]

là mệnh đề sai, còn:

\[
\exists n \in \mathbb{Z},\ E(n)
\]

là mệnh đề đúng.

Miền xét là một phần của phát biểu. Chẳng hạn “mọi \(x\) đều có \(x^2 \ge 0\)” là phát biểu quen thuộc khi \(x\) là số thực, nhưng không nên tự mang quan hệ thứ tự đó sang một miền chưa định nghĩa phép so sánh tương ứng.

### 2.3. Lượng từ có thể thay đổi toàn bộ nội dung

Hai câu sau đều nói về số nguyên nhưng có ý nghĩa khác nhau:

\[
\forall n \in \mathbb{Z},\ \exists m \in \mathbb{Z}: m>n.
\]

Với mỗi số nguyên \(n\), có thể chọn một số nguyên lớn hơn nó, chẳng hạn \(m=n+1\). Câu này đúng; giá trị \(m\) được phép phụ thuộc vào \(n\).

\[
\exists m \in \mathbb{Z},\ \forall n \in \mathbb{Z}: m>n.
\]

Câu này đòi một số nguyên duy nhất lớn hơn mọi số nguyên. Nó sai vì có thể chọn \(n=m+1\).

Khi đọc phát biểu về chương trình, cần phân biệt tương tự giữa “với mỗi đầu vào, có một kết quả phù hợp” và “có một kết quả dùng được cho mọi đầu vào”.

## 3. Định nghĩa: cố định ý nghĩa để có thể suy luận

### 3.1. Định nghĩa thường nêu điều kiện cần và đủ

Định nghĩa số chẵn trên số nguyên:

> Một số nguyên \(n\) được gọi là chẵn nếu và chỉ nếu tồn tại số nguyên \(k\) sao cho \(n=2k\).

Ký hiệu:

\[
\operatorname{Even}(n)
\iff
\exists k\in\mathbb{Z}:n=2k.
\]

Dấu \(\iff\) cho phép dùng định nghĩa theo hai chiều:

- Từ việc \(n\) chẵn, suy ra tồn tại một số nguyên \(k\) với \(n=2k\).
- Nếu tìm được một số nguyên \(k\) với \(n=2k\), kết luận \(n\) chẵn.

Định nghĩa không chỉ là mô tả gần đúng. Nó tạo ra tiêu chuẩn chính xác để áp dụng thuật ngữ.

### 3.2. Ví dụ và định nghĩa có vai trò khác nhau

Các số 0, 2, 4 và \(-6\) là những ví dụ về số chẵn. Danh sách này không thay thế định nghĩa vì không mô tả được tất cả số chẵn và không nói rõ cơ sở nhận biết.

Tương tự, đưa ba ví dụ về mảng đã sắp xếp không đủ để định nghĩa khái niệm đó. Với dãy \(a_0,\ldots,a_{n-1}\), có thể định nghĩa **không giảm** bằng:

\[
\forall i,j\in\mathbb{Z},\quad
0\le i<j<n \Rightarrow a_i\le a_j.
\]

Còn **tăng nghiêm ngặt** sử dụng \(a_i<a_j\). Theo hai định nghĩa này:

- `[2, 2, 5]` không giảm.
- `[2, 2, 5]` không tăng nghiêm ngặt.

Nếu tài liệu chỉ nói “tăng dần”, cần kiểm tra tác giả dùng theo nghĩa nào. Sự khác biệt này ảnh hưởng đến xử lý phần tử trùng, tiền điều kiện của thuật toán và ca kiểm thử.

### 3.3. Một định nghĩa hữu ích cần rõ miền và tránh vòng tròn

Định nghĩa “số chẵn là số không lẻ” chỉ hữu ích khi “lẻ” đã có nghĩa độc lập. Nếu tiếp tục định nghĩa “số lẻ là số không chẵn”, cả hai không cung cấp tiêu chuẩn để bắt đầu suy luận.

Khi gặp một định nghĩa, hãy kiểm tra:

1. Đối tượng thuộc miền nào?
2. Những thuật ngữ dùng trong định nghĩa đã được hiểu chưa?
3. Điều kiện có phân loại được các trường hợp biên không?
4. Các ví dụ đang được nêu là minh họa hay là điều kiện đầy đủ?

Một số ký hiệu có nhiều quy ước. Chẳng hạn có tài liệu dùng \(\mathbb{N}\) gồm cả 0, tài liệu khác bắt đầu từ 1. Bài này dùng \(\mathbb{N}_0=\{0,1,2,\ldots\}\) khi cần nói rõ các số nguyên không âm.

### 3.4. Không tùy ý đổi nghĩa trong khi chứng minh

Nếu bắt đầu bằng “mảng không giảm” rồi dùng bước “hai phần tử đứng ở hai vị trí khác nhau luôn có giá trị khác nhau”, ta đã đưa thêm tính chất không có trong định nghĩa. Mảng `[2, 2, 5]` cho thấy bước đó không hợp lệ.

Nhiều lỗi suy luận xuất hiện khi người viết dùng trực giác mạnh hơn điều mà định nghĩa thật sự cho phép.

## 4. Giả thiết: phạm vi mà kết luận dựa vào

### 4.1. Giả thiết không phải điều được chứng minh trong chính bước đó

Xét phát biểu:

> Nếu \(a,b\) là hai số nguyên chẵn thì \(a+b\) là số chẵn.

Giả thiết gồm:

- \(a,b \in \mathbb{Z}\).
- \(a\) chẵn.
- \(b\) chẵn.

Kết luận là \(a+b\) chẵn.

Trong chứng minh phát biểu này, ta được phép dùng các giả thiết, nhưng không được tự giả sử kết luận đúng để rồi khẳng định đã chứng minh nó.

Đặt \(P\) là toàn bộ giả thiết và \(Q\) là kết luận. Phát biểu có dạng:

\[
P \Rightarrow Q.
\]

Muốn áp dụng kết quả cho một trường hợp cụ thể, phải kiểm tra rằng trường hợp đó thỏa \(P\).

### 4.2. Giả thiết là phần nội dung của định lý

Định lý “mọi số thực dương đều có nghịch đảo dương” không áp dụng cho 0. Loại 0 khỏi miền không phải một chi tiết có thể bỏ qua.

Trong thuật toán, tiền điều kiện có vai trò tương tự. Ví dụ:

- Tìm phần tử nhỏ nhất theo cách khởi tạo từ phần tử đầu cần mảng không rỗng.
- Tìm kiếm nhị phân cần thứ tự dữ liệu phù hợp với phép so sánh đang dùng.
- Chia một đại lượng cho số lượng phần tử cần kiểm tra mẫu số khác 0.

Nếu thiếu tiền điều kiện, ta có thể cố chứng minh một khẳng định vốn sai trên một phần của miền đầu vào.

### 4.3. Điều kiện đủ, điều kiện cần và hai chiều

Với \(P\Rightarrow Q\):

- \(P\) là điều kiện đủ để có \(Q\).
- \(Q\) là điều kiện cần của \(P\).

Ví dụ, với số nguyên \(n\):

\[
4\mid n \Rightarrow 2\mid n.
\]

Chia hết cho 4 đủ để bảo đảm chia hết cho 2. Nhưng chiều ngược lại sai: \(n=6\) chia hết cho 2 mà không chia hết cho 4.

Khi viết \(P\iff Q\), cần chứng minh cả \(P\Rightarrow Q\) và \(Q\Rightarrow P\). Chứng minh một chiều chưa đủ.

### 4.4. Khi giả thiết không thỏa, định lý không đưa ra bảo đảm cho trường hợp đó

Nếu mảng đầu vào chưa sắp xếp, không thể dùng định lý về tính đúng đắn của tìm kiếm nhị phân trên mảng đã sắp xếp để bảo đảm kết quả. Tuy vậy, điều này không có nghĩa chương trình nhất thiết sai ở mọi mảng chưa sắp xếp. Nó có thể tình cờ trả đúng ở một số trường hợp.

Phân biệt “không được bảo đảm” với “chắc chắn sai” giúp đọc đúng phạm vi của một kết quả.

Về logic, một mệnh đề kéo theo \(P\Rightarrow Q\) chỉ sai khi \(P\) đúng và \(Q\) sai. Vì thế, muốn đưa phản ví dụ cho một định lý dạng kéo theo, phải tìm trường hợp thỏa giả thiết nhưng vi phạm kết luận.

## 5. Định lý: khẳng định đi kèm cơ sở chứng minh

### 5.1. Một định lý cần nói được đang xét điều gì

Một cách trình bày rõ ràng là:

> **Định lý.** Với mọi \(a,b\in\mathbb{Z}\), nếu \(a\) và \(b\) đều chẵn thì \(a+b\) chẵn.

Phát biểu này xác định miền, lượng từ, giả thiết và kết luận. Nó không chỉ nói “tổng số chẵn là chẵn” rồi để người đọc tự đoán có bao nhiêu số và đang xét phép cộng trong miền nào.

Trong ngữ cảnh này, định lý là một khẳng định đã được chứng minh từ các định nghĩa, giả thiết và kết quả được chấp nhận trước đó.

### 5.2. Mệnh đề, bổ đề và hệ quả trong cách tổ chức tài liệu

Ngoài nghĩa logic “phát biểu đúng hoặc sai”, từ **mệnh đề** cũng thường được dùng làm nhãn cho một kết quả toán học đã chứng minh. Cần dựa vào ngữ cảnh để phân biệt hai cách dùng.

| Nhãn | Cách dùng thường gặp |
| --- | --- |
| Định lý | Kết quả được nhấn mạnh trong cách tổ chức nội dung |
| Mệnh đề | Một kết quả toán học được phát biểu và chứng minh |
| Bổ đề | Kết quả hỗ trợ cho một chứng minh khác |
| Hệ quả | Kết quả suy ra tương đối trực tiếp từ kết quả đã có |

Các nhãn này diễn tả vai trò trình bày, không tạo ra những cấp độ đúng khác nhau. Một bổ đề được dùng trong chứng minh cũng phải có lập luận hợp lệ.

**Giả thuyết** là một điều khác: đó là khẳng định được đề xuất là đúng nhưng chưa được chứng minh trong bối cảnh đang xét. Không nên nhầm “giả thuyết” với “giả thiết”, vốn là điều kiện được đặt ra cho một lập luận.

## 6. Chứng minh: mỗi bước cần có lý do

### 6.1. Một chứng minh trực tiếp hoàn chỉnh

Ta chứng minh định lý về tổng hai số chẵn.

**Giả thiết:** \(a,b\in\mathbb{Z}\), \(a\) chẵn, \(b\) chẵn.

**Cần chứng minh:** \(a+b\) chẵn.

**Chứng minh:** Theo định nghĩa số chẵn, tồn tại \(r,s\in\mathbb{Z}\) sao cho:

\[
a=2r,\qquad b=2s.
\]

Do đó:

\[
a+b=2r+2s=2(r+s).
\]

Vì số nguyên đóng với phép cộng, \(r+s\in\mathbb{Z}\). Vậy \(a+b\) bằng hai lần một số nguyên, nên \(a+b\) chẵn theo định nghĩa. Kết thúc chứng minh.

Mỗi bước có một cơ sở:

| Bước | Cơ sở |
| --- | --- |
| Viết \(a=2r\), \(b=2s\) với \(r,s\) nguyên | Giả thiết và định nghĩa số chẵn |
| Biến đổi tổng thành \(2(r+s)\) | Tính chất đại số của số nguyên |
| Xác nhận \(r+s\) là số nguyên | Tính đóng của phép cộng trên số nguyên |
| Kết luận tổng chẵn | Định nghĩa số chẵn theo chiều ngược lại |

Việc dùng hai ký hiệu \(r\) và \(s\) là có chủ ý. Giả thiết không nói hai số chẵn phải có cùng một nửa. Nếu viết \(a=2k\) và \(b=2k\) mà không có căn cứ, ta đã vô tình thêm điều kiện \(a=b\).

### 6.2. Chứng minh tổng quát khác với kiểm tra ví dụ

Tính:

\[
2+4=6,\qquad 8+10=18
\]

cho hai ví dụ phù hợp với định lý. Chúng chưa bao phủ mọi cặp số nguyên chẵn.

Chứng minh ở trên dùng các số nguyên tùy ý \(r,s\), nên không phụ thuộc vào việc chọn một cặp cụ thể. Từ “tùy ý” không có nghĩa được thay đổi điều kiện; nó có nghĩa phần tử được chọn bất kỳ trong miền và vẫn thỏa các giả thiết đã nêu.

### 6.3. Chứng minh có thể dùng kết quả đã biết

Không cần chứng minh lại toàn bộ đại số từ đầu trong mỗi bài. Ta có thể dùng các tính chất đã được chấp nhận trong ngữ cảnh, chẳng hạn tính phân phối và tính đóng của số nguyên.

Tuy nhiên, nếu đang chứng minh một kết quả \(T\), không được sử dụng \(T\) hoặc một kết quả chỉ được chứng minh dựa vào \(T\) như thể chúng đã độc lập được thiết lập. Đó là suy luận vòng tròn.

## 7. Chọn phương pháp chứng minh phù hợp với dạng phát biểu

### 7.1. Chứng minh trực tiếp

Với \(P\Rightarrow Q\), bắt đầu từ \(P\), khai triển định nghĩa và dùng các kết quả đã biết để đi đến \(Q\). Chứng minh tổng hai số chẵn là một ví dụ.

Cách này thường phù hợp khi định nghĩa của giả thiết cung cấp ngay những đối tượng cần cho kết luận.

### 7.2. Chứng minh bằng phản đảo

Mệnh đề:

\[
P\Rightarrow Q
\]

tương đương với:

\[
\neg Q\Rightarrow\neg P.
\]

Ví dụ cần chứng minh: với \(n\in\mathbb{Z}\), nếu \(n^2\) chẵn thì \(n\) chẵn.

Ta chứng minh phản đảo: nếu \(n\) lẻ thì \(n^2\) lẻ. Viết \(n=2k+1\) với \(k\in\mathbb{Z}\):

\[
n^2=(2k+1)^2=4k^2+4k+1=2(2k^2+2k)+1.
\]

Vì \(2k^2+2k\) là số nguyên, \(n^2\) lẻ. Trên số nguyên, mỗi số hoặc chẵn hoặc lẻ, nên đây chính là phản đảo cần chứng minh.

Phản đảo không phải mệnh đề đảo. Từ \(P\Rightarrow Q\), không được tự suy ra \(Q\Rightarrow P\).

### 7.3. Chứng minh bằng phản chứng

Để chứng minh một khẳng định, giả sử nó sai rồi suy ra mâu thuẫn với giả thiết hoặc kết quả đã biết.

Ví dụ: không có số nguyên lớn nhất.

Giả sử tồn tại số nguyên lớn nhất \(M\). Vì \(M+1\) cũng là số nguyên và \(M+1>M\), điều này mâu thuẫn với tính lớn nhất của \(M\). Vậy giả sử ban đầu sai.

Khi dùng phản chứng, cần chỉ rõ mâu thuẫn là gì. Cảm giác “kết quả này có vẻ vô lý” chưa phải một bước chứng minh.

### 7.4. Chứng minh một phát biểu tồn tại

Để chứng minh \(\exists x\in D:P(x)\), có thể đưa ra một phần tử cụ thể của \(D\) và kiểm tra \(P\).

Ví dụ: tồn tại số nguyên chẵn lớn hơn 10. Chọn \(x=12\); vì \(12=2\cdot6\) và \(12>10\), ta có một nhân chứng hợp lệ.

Một số nguyên ngẫu nhiên không đủ. Phần tử được đưa ra phải thuộc đúng miền và thỏa toàn bộ điều kiện.

### 7.5. Bác bỏ một phát biểu phổ quát bằng phản ví dụ

Xét phát biểu sai:

> Với mọi \(a,b\in\mathbb{Z}\), nếu \(a+b\) chẵn thì \(a\) và \(b\) đều chẵn.

Chọn \(a=1\), \(b=3\). Khi đó \(a+b=4\) chẵn, nhưng cả hai số đều lẻ. Trường hợp này thỏa giả thiết và làm kết luận sai, nên là phản ví dụ.

Phản ví dụ bác bỏ phát biểu trên; nó không tự chứng minh một định lý thay thế. Nếu sửa kết luận thành “\(a,b\) cùng tính chẵn lẻ”, phát biểu mới vẫn cần chứng minh riêng.

### 7.6. Quy nạp khi phát biểu gắn với kích thước tự nhiên

Để chứng minh một tính chất \(P(n)\) với mọi \(n\in\mathbb{N}_0\), dạng quy nạp cơ bản gồm:

1. Chứng minh \(P(0)\).
2. Với \(k\in\mathbb{N}_0\) tùy ý, giả sử \(P(k)\) đúng và chứng minh \(P(k+1)\).
3. Kết luận \(P(n)\) đúng với mọi \(n\in\mathbb{N}_0\).

Giả thiết quy nạp là giả thiết tạm thời trong bước 2, không phải tự giả sử toàn bộ điều cần chứng minh. Cơ sở và bước chuyển kết hợp mới tạo thành chứng minh.

Ví dụ:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

Với \(n=0\), tổng rỗng bằng 0. Nếu công thức đúng với \(k\), thì:

\[
\sum_{i=1}^{k+1}i
=\frac{k(k+1)}{2}+(k+1)
=\frac{(k+1)(k+2)}{2}.
\]

Đây là công thức ở \(k+1\), nên quy nạp hoàn tất.

## 8. Áp dụng vào tính đúng đắn của một chương trình

### 8.1. Từ giả thiết và kết luận đến hợp đồng của thuật toán

Xét thuật toán cộng các số từ 1 đến \(n\). Ta làm việc với số nguyên toán học có độ chính xác tùy ý.

**Tiền điều kiện:** \(n\in\mathbb{N}_0\).

**Hậu điều kiện:** thuật toán trả về \(n(n+1)/2\).

```text
k ← 0
s ← 0
while k < n:
    k ← k + 1
    s ← s + k
return s
```

Đây là mã giả. Khi chuyển sang Java hoặc ngôn ngữ khác, còn phải kiểm tra kiểu số, giới hạn biểu diễn và hành vi khi tràn số.

### 8.2. Bất biến là mệnh đề đúng ở những điểm được xác định

Tại đầu mỗi lần kiểm tra điều kiện `while`, chọn bất biến:

\[
0\le k\le n
\quad\land\quad
s=\frac{k(k+1)}{2}.
\]

Để dùng bất biến, cần ba phần:

**Khởi tạo.** Ban đầu \(k=0\), \(s=0\). Vì \(n\ge0\), cả hai vế của bất biến đúng.

**Duy trì.** Giả sử bất biến đúng và \(k<n\). Gọi giá trị cũ của \(k\) là \(r\). Sau hai phép gán:

\[
k=r+1,
\qquad
s=\frac{r(r+1)}{2}+(r+1)
=\frac{(r+1)(r+2)}{2}.
\]

Đó là \(s=k(k+1)/2\) với giá trị mới của \(k\). Vì \(r,n\) nguyên và \(r<n\), ta cũng có \(r+1\le n\), nên bất biến được giữ.

**Khi thoát.** Điều kiện vòng lặp sai cho \(k\ge n\), trong khi bất biến cho \(k\le n\). Vậy \(k=n\), suy ra:

\[
s=\frac{n(n+1)}{2}.
\]

### 8.3. Kết quả đúng còn cần thuật toán dừng

Bất biến giúp chứng minh rằng nếu vòng lặp kết thúc thì kết quả đúng. Để bảo đảm thuật toán thực sự trả kết quả, xét đại lượng:

\[
V=n-k.
\]

Tại đầu mỗi lần lặp, \(V\) là số nguyên dương; sau một lần lặp, nó giảm một đơn vị. Nó không thể giảm mãi trong tập số nguyên không âm. Vì vậy vòng lặp dừng.

Phần “nếu kết thúc thì đúng” là tính đúng đắn bộ phận. Kết hợp với sự kết thúc, ta có tính đúng đắn toàn phần trong mô hình đã nêu.

Ở đây, các khái niệm của bài cùng xuất hiện:

- Định nghĩa và phép toán xác định ý nghĩa các ký hiệu.
- Giả thiết xác định miền đầu vào.
- Bất biến và hậu điều kiện là các mệnh đề về trạng thái.
- Chứng minh giải thích vì sao từng trạng thái dẫn tới kết quả đúng.
- Định lý về thuật toán là khẳng định tổng quát mà toàn bộ lập luận thiết lập.

## 9. Những lỗi khiến lập luận không còn hợp lệ

### 9.1. Đảo chiều kéo theo mà không chứng minh

“Tất cả số chia hết cho 4 đều chẵn; \(n\) chẵn; vậy \(n\) chia hết cho 4” là suy luận sai. Số 6 là phản ví dụ.

Tương tự, “lỗi X làm yêu cầu thất bại” không có nghĩa mọi yêu cầu thất bại đều do lỗi X.

### 9.2. Thêm điều kiện ngầm

Trong chứng minh tổng hai số chẵn, dùng cùng một \(k\) cho cả hai số có thể vô tình chỉ xét hai số bằng nhau. Trong thuật toán, giả định dữ liệu duy nhất khi đặc tả cho phép trùng cũng làm miền được chứng minh nhỏ hơn miền yêu cầu.

### 9.3. Bỏ qua trường hợp biên

Một chứng minh tổng quát cần bao phủ cả các trường hợp thuộc miền như \(n=0\), tập rỗng hoặc một phần tử. Nếu định lý chỉ áp dụng cho đầu vào không rỗng, phải nêu rõ thay vì âm thầm loại trường hợp đó trong chứng minh.

### 9.4. Dùng hình vẽ hoặc chạy thử thay cho bước suy luận

Hình vẽ và kết quả chạy thử có thể giúp dự đoán một định lý hoặc tìm phản ví dụ. Để kết luận cho toàn bộ miền, cần giải thích tính chất nào khiến kết quả không phụ thuộc vào những trường hợp đã vẽ hoặc chạy.

### 9.5. Chứng minh mô hình nhưng quên đối chiếu cài đặt

Công thức \(n(n+1)/2\) đúng trên số nguyên toán học. Một biểu thức chương trình tính `n * (n + 1) / 2` có thể tràn ở phép nhân trung gian, ngay cả khi ý tưởng toán học đúng.

Lập luận về mã cần kết nối giả thiết toán học với ngữ nghĩa thật của kiểu dữ liệu và phép toán được dùng.

## 10. Cách đọc và viết một lập luận ngắn

Khi đọc một kết quả, hãy đánh dấu theo trình tự:

1. **Miền:** đối tượng là số nguyên, số thực, tập hữu hạn hay mảng?
2. **Thuật ngữ:** định nghĩa nào đang được sử dụng?
3. **Phạm vi:** phát biểu cho mọi đối tượng hay chỉ khẳng định tồn tại?
4. **Giả thiết:** điều gì phải đúng trước khi áp dụng?
5. **Kết luận:** điều chính xác cần đạt là gì?
6. **Cơ sở suy luận:** từng bước dùng định nghĩa, giả thiết hoặc kết quả nào?
7. **Trường hợp biên:** có trường hợp thuộc miền chưa được bao phủ không?

Khi viết, có thể dùng mẫu:

> Xét đối tượng tùy ý thuộc miền … và thỏa các giả thiết … . Theo định nghĩa …, ta có … . Từ … suy ra … . Điều này chính là kết luận cần chứng minh.

Mẫu chỉ giúp tổ chức. Nếu một bước không có cơ sở hợp lệ, câu văn theo đúng mẫu cũng không biến nó thành chứng minh.

## 11. Tự kiểm tra

### Câu 1: Mệnh đề hay vị từ?

“\(x>5\)” có phải mệnh đề đóng không?

**Gợi ý trả lời:** Chưa, nếu \(x\) còn tự do và chưa có ngữ cảnh xác định. “\(7>5\)” hoặc “tồn tại số nguyên \(x>5\)” là các mệnh đề đóng.

### Câu 2: Tách giả thiết và kết luận

“Với mọi số nguyên \(n\), nếu \(n\) chia hết cho 6 thì \(n\) chia hết cho 3.” Hãy xác định từng thành phần và chứng minh.

**Gợi ý trả lời:** Miền là số nguyên, giả thiết là \(6\mid n\), kết luận là \(3\mid n\). Từ giả thiết, có \(k\in\mathbb{Z}\) sao cho \(n=6k=3(2k)\). Vì \(2k\) nguyên, \(3\mid n\).

### Câu 3: Phản ví dụ phải thỏa điều gì?

Một phát biểu có dạng “nếu mảng đã sắp xếp thì thuật toán trả đúng kết quả”. Đưa ra một mảng chưa sắp xếp mà thuật toán trả sai có bác bỏ phát biểu không?

**Gợi ý trả lời:** Không. Phản ví dụ phải thỏa giả thiết mảng đã sắp xếp nhưng làm kết luận sai.

### Câu 4: Điều kiện đủ có đồng thời là điều kiện cần không?

Với số nguyên \(n\), “\(n\) chia hết cho 6” là điều kiện đủ để “\(n\) chia hết cho 3”. Nó có là điều kiện cần không?

**Gợi ý trả lời:** Không. Chọn \(n=3\): chia hết cho 3 nhưng không chia hết cho 6.

### Câu 5: Tìm bước suy luận bị thiếu

Một người viết: “Thuật toán cho kết quả đúng với \(n=0\), \(n=1\), \(n=2\); vậy đúng với mọi \(n\ge0\).” Còn thiếu điều gì?

**Gợi ý trả lời:** Ba trường hợp chưa bao phủ mọi số nguyên không âm. Nếu dùng quy nạp, cần một bước chuyển tổng quát từ \(P(k)\) đến \(P(k+1)\), hoặc cần một lập luận khác bao phủ toàn bộ miền.

### Câu 6: Phân biệt giả thiết và giả thuyết

“Giả sử đầu vào không rỗng” và “Tôi cho rằng thuật toán này luôn tối ưu nhưng chưa chứng minh” có cùng vai trò không?

**Gợi ý trả lời:** Không. Câu đầu đặt một giả thiết cho lập luận. Câu sau đề xuất một giả thuyết cần được phát biểu chính xác rồi chứng minh hoặc bác bỏ.

Khi học các chủ đề tiếp theo, hãy luyện chuyển qua lại giữa câu chữ, ký hiệu và ví dụ. Một phát biểu rõ miền và điều kiện giúp bạn biết phải chứng minh điều gì; một chứng minh rõ từng bước giúp bạn biết kết luận thực sự có hiệu lực đến đâu.