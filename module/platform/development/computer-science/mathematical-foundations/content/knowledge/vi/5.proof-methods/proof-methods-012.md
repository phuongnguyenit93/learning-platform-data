# Phân biệt kiểm tra nhiều ví dụ với chứng minh tổng quát

Khi gặp một nhận định toán học, ta thường thử thay một vài giá trị cụ thể để xem nhận định có vẻ đúng hay không. Cách làm này hữu ích để khám phá quy luật và phát hiện lỗi, nhưng nhiều ví dụ đúng vẫn chưa đủ để chứng minh một khẳng định áp dụng cho mọi trường hợp. Muốn có kết luận tổng quát, cần một lập luận bao quát toàn bộ miền xét.

Trong nền tảng toán học cho khoa học máy tính, sự phân biệt này rất quan trọng. Kiểm thử chương trình trên nhiều đầu vào có thể phát hiện lỗi, còn chứng minh tính đúng đắn cần giải thích vì sao chương trình đáp ứng đặc tả với mọi đầu vào hợp lệ. Bài học trình bày vai trò và giới hạn của việc kiểm tra ví dụ, cách dùng phản ví dụ, khi nào có thể kiểm tra vét cạn, và cách xây dựng chứng minh tổng quát.

## 1. Ví dụ cụ thể và khẳng định tổng quát

Một **ví dụ cụ thể** là một trường hợp được chọn từ miền xét. Ta thay biến bằng giá trị cụ thể rồi kiểm tra xem điều kiện hoặc kết luận có đúng trong trường hợp đó hay không.

Một **khẳng định tổng quát** nói về toàn bộ phần tử trong miền đã nêu. Chẳng hạn:

\[
\forall n\in\mathbb{Z},\quad n^2+n\text{ là số chẵn}
\]

Phát biểu này yêu cầu tính chẵn đúng với mọi số nguyên \(n\), không chỉ với một số giá trị được thử.

Nếu thử \(n=1,2,3,4\), ta có:

| \(n\) | \(n^2+n\) | Kết quả |
|---:|---:|---|
| 1 | 2 | Chẵn |
| 2 | 6 | Chẵn |
| 3 | 12 | Chẵn |
| 4 | 20 | Chẵn |

Các kết quả phù hợp với nhận định và giúp ta đoán rằng quy luật có thể đúng. Tuy nhiên, chúng chỉ xác nhận bốn trường hợp. Vẫn còn vô số số nguyên khác chưa được xét.

**Chứng minh tổng quát** phải chỉ ra vì sao kết luận đúng với một phần tử bất kỳ trong miền xét. Ta không được dựa vào việc đã thử nhiều giá trị rồi suy ra rằng mọi giá trị còn lại cũng có cùng tính chất.

## 2. Kiểm tra ví dụ có thể cho biết điều gì?

Việc thử ví dụ có nhiều ích lợi:

- Giúp hiểu ý nghĩa của phát biểu bằng những trường hợp dễ tính.
- Giúp phát hiện lỗi tính toán hoặc hiểu sai đề bài.
- Gợi ý quy luật, cấu trúc hoặc cách chứng minh.
- Giúp tìm trường hợp biên như 0, 1, số âm, giá trị lớn nhất hoặc tập rỗng.
- Giúp tìm phản ví dụ để bác bỏ một khẳng định tổng quát.

Nhưng cần phân biệt **bằng chứng hỗ trợ** với **chứng minh**. Một tập ví dụ hữu hạn có thể làm ta tin hơn vào một giả thuyết, nhưng không loại trừ mọi trường hợp chưa thử.

### Ví dụ đúng không chứng minh được mệnh đề với mọi

Xét nhận định:

\[
n^2+n+11\text{ là số nguyên tố với mọi }n\in\mathbb{Z}_{>0}
\]

Thử các giá trị đầu:

| \(n\) | \(n^2+n+11\) | Kết quả |
|---:|---:|---|
| 1 | 13 | Nguyên tố |
| 2 | 17 | Nguyên tố |
| 3 | 23 | Nguyên tố |
| 4 | 31 | Nguyên tố |
| 5 | 41 | Nguyên tố |
| 6 | 53 | Nguyên tố |
| 7 | 67 | Nguyên tố |
| 8 | 83 | Nguyên tố |
| 9 | 101 | Nguyên tố |

Chín trường hợp đầu đều đúng, nhưng nhận định vẫn sai. Với \(n=10\):

\[
10^2+10+11=121=11^2
\]

Kết quả là hợp số. Chỉ một trường hợp này đủ bác bỏ khẳng định “với mọi số nguyên dương \(n\)”.

Ví dụ cho thấy một dãy dài các trường hợp đúng vẫn có thể bị phá vỡ bởi một giá trị chưa kiểm tra.

## 3. Phản ví dụ và vai trò của lượng từ

Một **phản ví dụ** là một trường hợp thuộc miền xét nhưng làm cho khẳng định cần kiểm tra trở thành sai.

Với mệnh đề phổ quát:

\[
\forall x\in A,\quad P(x)
\]

chỉ cần tìm một \(a\in A\) sao cho \(P(a)\) sai là đủ kết luận mệnh đề phổ quát sai.

Ví dụ, để bác bỏ “mọi số nguyên tố đều là số lẻ”, ta chọn số 2. Số 2 là số nguyên tố nhưng không phải số lẻ, nên 2 là phản ví dụ.

Vai trò của ví dụ và phản ví dụ phụ thuộc vào lượng từ:

| Dạng phát biểu | Muốn chứng minh | Muốn bác bỏ |
|---|---|---|
| \(\forall x\in A,\ P(x)\) | Chứng minh \(P(x)\) đúng với \(x\) bất kỳ trong \(A\) | Tìm một \(a\in A\) sao cho \(P(a)\) sai |
| \(\exists x\in A,\ P(x)\) | Đưa ra một phần tử \(a\in A\) thỏa \(P(a)\) | Chứng minh mọi \(x\in A\) đều không thỏa \(P(x)\) |

Do đó:

- Một ví dụ thỏa mãn có thể chứng minh một khẳng định tồn tại.
- Một phản ví dụ có thể bác bỏ một khẳng định phổ quát.
- Nhiều ví dụ thỏa mãn vẫn không đủ để chứng minh một khẳng định phổ quát trên miền vô hạn.

Khi tìm phản ví dụ, phải kiểm tra nó có thật sự thuộc miền xét hay không. Một giá trị nằm ngoài miền không thể bác bỏ phát biểu.

## 4. Từ quan sát đến chứng minh tổng quát

Ví dụ có thể giúp hình thành giả thuyết. Sau đó, ta cần chuyển từ việc quan sát một số trường hợp sang lập luận cho một biến bất kỳ.

Xét khẳng định:

\[
\forall n\in\mathbb{Z},\quad n^2+n\text{ là số chẵn}
\]

Ta có thể chứng minh như sau.

**Cách 1: Dùng hai số nguyên liên tiếp**

Ta phân tích:

\[
n^2+n=n(n+1)
\]

Hai số nguyên liên tiếp \(n\) và \(n+1\) luôn có một số chẵn. Tích của chúng vì vậy chia hết cho 2. Suy ra \(n^2+n\) là số chẵn với mọi số nguyên \(n\).

**Cách 2: Xét hai trường hợp chẵn và lẻ**

Với mọi số nguyên \(n\), có đúng một trong hai trường hợp:

- Nếu \(n\) chẵn thì tồn tại \(k\in\mathbb{Z}\) sao cho \(n=2k\). Khi đó:

  \[
  n^2+n=4k^2+2k=2(2k^2+k)
  \]

  nên biểu thức chẵn.

- Nếu \(n\) lẻ thì tồn tại \(k\in\mathbb{Z}\) sao cho \(n=2k+1\). Khi đó:

  \[
  n^2+n=(2k+1)^2+(2k+1)
  =2(2k^2+3k+1)
  \]

  nên biểu thức cũng chẵn.

Hai trường hợp bao quát mọi số nguyên, vì số nguyên nào cũng chẵn hoặc lẻ. Do đó khẳng định được chứng minh.

Điểm quyết định không phải là số lượng ví dụ đã thử, mà là lập luận đã bao quát mọi khả năng trong miền xét.

## 5. Các cách xây dựng chứng minh tổng quát

Tùy cấu trúc của khẳng định, ta có thể chọn một phương pháp chứng minh phù hợp.

### Chứng minh trực tiếp

Với phát biểu dạng \(P\Rightarrow Q\), giả sử \(P\) đúng rồi dùng định nghĩa, tính chất hoặc kết quả đã biết để suy ra \(Q\).

Ví dụ: nếu \(a\) và \(b\) là số chẵn thì tồn tại \(m,n\in\mathbb{Z}\) sao cho \(a=2m\), \(b=2n\). Khi đó:

\[
a+b=2m+2n=2(m+n)
\]

Vì \(m+n\) là số nguyên, \(a+b\) chẵn.

### Chứng minh bằng phân trường hợp

Chia miền xét thành những trường hợp bao quát và xử lý từng trường hợp. Ví dụ, một số nguyên là chẵn hoặc lẻ; một số thực không âm hoặc âm.

Phương pháp này chỉ đầy đủ khi các trường hợp không bỏ sót khả năng nào. Nếu hai trường hợp có thể giao nhau thì vẫn có thể dùng, nhưng cần bảo đảm mỗi trường hợp đều được chứng minh và hợp của chúng bao phủ miền xét.

### Chứng minh phản đảo

Để chứng minh \(P\Rightarrow Q\), ta có thể chứng minh mệnh đề tương đương:

\[
\neg Q\Rightarrow\neg P
\]

Ví dụ, để chứng minh nếu \(n^2\) lẻ thì \(n\) lẻ, ta chứng minh phản đảo: nếu \(n\) chẵn thì \(n^2\) chẵn. Đặt \(n=2k\), ta có \(n^2=4k^2=2(2k^2)\), nên \(n^2\) chẵn. Vì vậy phản đảo đúng và phát biểu ban đầu đúng.

### Chứng minh phản chứng

Ta giả sử điều cần chứng minh là sai, rồi suy ra mâu thuẫn với giả thiết hoặc một kết quả đã biết.

Ví dụ, chứng minh không có số nguyên lớn nhất. Giả sử tồn tại số nguyên lớn nhất \(m\). Nhưng \(m+1\) cũng là số nguyên và \(m+1>m\), mâu thuẫn với giả sử \(m\) lớn nhất. Vậy không có số nguyên lớn nhất.

### Chứng minh bằng quy nạp toán học

Quy nạp thường dùng cho phát biểu phụ thuộc vào số tự nhiên \(n\). Để chứng minh \(P(n)\) đúng với mọi \(n\ge n_0\), ta:

1. Chứng minh cơ sở \(P(n_0)\) đúng.
2. Giả sử \(P(k)\) đúng với một \(k\ge n_0\).
3. Từ giả thiết quy nạp, chứng minh \(P(k+1)\) đúng.
4. Kết luận \(P(n)\) đúng với mọi \(n\ge n_0\).

Quy nạp là một chứng minh tổng quát dựa trên cơ sở và bước chuyển tiếp. Nó khác với việc kiểm tra lần lượt \(P(n_0),P(n_0+1),P(n_0+2),\ldots\) mà không có lập luận nối từ trường hợp này sang trường hợp kế tiếp.

## 6. Khi nào kiểm tra vét cạn có thể là chứng minh?

Không phải mọi việc kiểm tra bằng máy tính đều chỉ là thử ví dụ. Nếu miền xét hữu hạn và ta kiểm tra đầy đủ mọi phần tử trong miền, kết quả có thể chứng minh phát biểu trên chính miền hữu hạn đó.

Ví dụ, muốn xác nhận một hàm phân loại đúng cho tất cả đầu vào 2 bit, ta có thể liệt kê đủ bốn đầu vào:

\[
\{00,01,10,11\}
\]

Nếu mỗi trường hợp được đánh giá đúng theo đặc tả và không bỏ sót đầu vào nào, ta đã kiểm tra toàn bộ miền.

Cần phân biệt:

- **Lấy mẫu:** kiểm tra một phần các trường hợp trong miền; không chứng minh tính đúng cho toàn bộ miền.
- **Vét cạn:** kiểm tra mọi trường hợp thuộc một miền hữu hạn đã xác định; có thể chứng minh tính đúng trên miền đó.
- **Chứng minh tổng quát:** lập luận cho mọi phần tử của miền, kể cả khi miền vô hạn.

Trong thực tế, miền hữu hạn có thể quá lớn để vét cạn. Một chương trình có nhiều biến đầu vào, mỗi biến có hàng triệu giá trị, sẽ tạo ra không gian trường hợp rất lớn. Khi đó, cần kết hợp phân tích, chứng minh và công cụ kiểm tra phù hợp.

Nếu chỉ vét cạn các đầu vào có kích thước không quá \(k\), kết quả chỉ áp dụng cho miền bị giới hạn đó. Không thể tự suy rộng sang mọi kích thước lớn hơn.

## 7. Kiểm thử phần mềm và chứng minh tính đúng đắn

Trong phát triển phần mềm, kiểm thử và chứng minh có vai trò bổ sung cho nhau.

### Kiểm thử bằng nhiều đầu vào

Một bộ kiểm thử có thể chứa:

- Trường hợp thông thường.
- Trường hợp biên như mảng rỗng, một phần tử, giá trị âm hoặc giá trị cực đại.
- Trường hợp bất thường hoặc dữ liệu không hợp lệ.
- Trường hợp ngẫu nhiên hoặc được sinh tự động.

Các bài kiểm thử giúp phát hiện lỗi trong những đường đi đã thực thi. Kiểm thử dựa trên thuộc tính (property-based testing) còn có thể sinh nhiều đầu vào và kiểm tra các tính chất chung của kết quả. Tuy nhiên, nếu không bao phủ toàn bộ miền hoặc không có chứng minh cho các trường hợp còn lại, chúng vẫn không chứng minh chương trình đúng với mọi đầu vào.

### Chứng minh dựa trên đặc tả

Giả sử cần chứng minh hàm tìm phần tử lớn nhất trong mảng không rỗng. Đặc tả kết quả \(m\) là:

\[
\exists i,\ 0\le i<|A|\land m=A[i]
\]

và:

\[
\forall j,\ 0\le j<|A|\Rightarrow A[j]\le m
\]

Kiểm thử vài mảng có thể cho thấy hàm trả về đúng trong những trường hợp đó. Chứng minh cần giải thích rằng với mọi mảng hợp lệ, thuật toán luôn chọn một phần tử của mảng và không bỏ qua phần tử nào có giá trị lớn hơn kết quả.

Với thuật toán duyệt mảng, ta thường dùng bất biến vòng lặp: sau khi xử lý \(i\) phần tử đầu tiên, biến lưu giá trị lớn nhất của đoạn đã xử lý. Ta chứng minh bất biến đúng trước vòng lặp, được bảo toàn sau mỗi lần lặp, và khi vòng lặp kết thúc thì nó kéo theo hậu điều kiện.

### Công cụ kiểm tra hình thức

Một số công cụ có thể duyệt trạng thái hoặc kiểm tra công thức trên một mô hình hữu hạn. Kết quả vét cạn có giá trị đối với mô hình, giới hạn và giả thiết đã đưa vào. Cần nêu rõ phạm vi đó; một kết quả kiểm tra mô hình hữu hạn không tự động chứng minh mọi hành vi của hệ thống thực tế.

## 8. Quy trình từ giả thuyết đến kết luận

Khi cần đánh giá một nhận định, có thể làm theo trình tự:

1. **Đọc chính xác miền xét và lượng từ.** Xác định phát biểu nói về mọi phần tử, tồn tại một phần tử hay một tập hữu hạn.
2. **Thử một số ví dụ nhỏ.** Dùng giá trị dễ tính để hiểu cấu trúc và kiểm tra cách diễn giải.
3. **Thử trường hợp biên.** Xem xét 0, 1, số âm, giá trị cực trị hoặc trường hợp rỗng nếu chúng thuộc miền xét.
4. **Tìm phản ví dụ nếu nghi ngờ.** Một trường hợp hợp lệ làm phát biểu sai đủ để bác bỏ mệnh đề phổ quát.
5. **Tìm cấu trúc tổng quát.** Dùng định nghĩa, phân tích đại số, phân trường hợp hoặc một bất biến để giải thích vì sao quy luật đúng.
6. **Chọn phương pháp chứng minh.** Dùng chứng minh trực tiếp, phản đảo, phản chứng, quy nạp hoặc vét cạn nếu miền hữu hạn và đã kiểm tra đầy đủ.
7. **Kiểm tra phạm vi kết luận.** Bảo đảm kết luận chỉ áp dụng cho đúng miền và điều kiện đã chứng minh.

Ví dụ nên được dùng để khám phá và kiểm tra lập luận, còn phần chứng minh phải giải thích được vì sao mọi trường hợp thuộc miền xét đều được bao quát.

## 9. Những nhầm lẫn thường gặp

- **Thấy nhiều ví dụ đúng rồi kết luận đúng với mọi:** các ví dụ hữu hạn không bao quát miền vô hạn.
- **Không nêu miền xét:** một phản ví dụ chỉ có giá trị khi nó thuộc miền mà phát biểu đề cập.
- **Nhầm một ví dụ với phản ví dụ:** ví dụ thỏa mệnh đề không bác bỏ mệnh đề phổ quát; phản ví dụ phải làm mệnh đề sai.
- **Quên lượng từ tồn tại:** một nhân chứng cụ thể có thể đủ để chứng minh phát biểu tồn tại.
- **Gọi lấy mẫu là vét cạn:** chỉ kiểm tra mọi trường hợp trong miền đã giới hạn mới là vét cạn trên miền đó.
- **Nhầm quy nạp với thử lần lượt:** quy nạp có bước chứng minh chuyển từ \(k\) sang \(k+1\), không chỉ kiểm tra các giá trị đầu.
- **Cho rằng kiểm thử không có lỗi đồng nghĩa không có lỗi:** kiểm thử chỉ nói về các đầu vào và đường đi đã được thực thi.
- **Khái quát vượt quá giả thiết:** chứng minh trên số nguyên không tự động chứng minh cùng phát biểu trên số thực.

## 10. Tự kiểm tra

**Bài 1.** Đã thử \(n=1,2,3,4,5\) và thấy \(n^2+n\) luôn chẵn. Điều đó có chứng minh biểu thức chẵn với mọi số nguyên không?

Không. Năm trường hợp chỉ là ví dụ. Muốn chứng minh tổng quát, ta viết \(n^2+n=n(n+1)\) và nhận thấy hai số nguyên liên tiếp luôn có một số chẵn.

**Bài 2.** Bác bỏ nhận định “mọi số nguyên tố đều là số lẻ”.

Chọn \(2\). Số 2 là số nguyên tố nhưng là số chẵn, nên đây là phản ví dụ.

**Bài 3.** Muốn chứng minh “tồn tại một số nguyên \(n\) sao cho \(n^2=16\)”, có cần kiểm tra mọi số nguyên không?

Không. Chỉ cần đưa ra một nhân chứng, chẳng hạn \(n=4\), rồi xác nhận \(4^2=16\).

**Bài 4.** Một chương trình được kiểm tra với tất cả đầu vào 8 bit. Kết quả đó có chứng minh chương trình đúng với mọi chuỗi bit có độ dài tùy ý không?

Không. Việc vét cạn chỉ bao phủ các chuỗi có đúng 8 bit. Các chuỗi có độ dài khác nằm ngoài miền đã kiểm tra.

**Bài 5.** Nêu điểm khác nhau giữa kiểm tra các giá trị \(P(1),P(2),\ldots,P(100)\) và chứng minh quy nạp \(P(n)\) với mọi \(n\ge 1\).

Kiểm tra 100 giá trị chỉ xác nhận 100 trường hợp. Chứng minh quy nạp xác nhận cơ sở \(P(1)\) và chứng minh với mọi \(k\ge1\), \(P(k)\Rightarrow P(k+1)\); từ đó kết luận \(P(n)\) đúng với mọi số nguyên \(n\ge1\).

Biết cách phân biệt quan sát, kiểm thử, vét cạn và chứng minh giúp ta đánh giá đúng sức mạnh của bằng chứng. Trong toán học cũng như khoa học máy tính, một kết luận tổng quát cần được bảo đảm bởi lập luận bao quát miền xét hoặc bởi việc kiểm tra đầy đủ một miền hữu hạn đã xác định.
