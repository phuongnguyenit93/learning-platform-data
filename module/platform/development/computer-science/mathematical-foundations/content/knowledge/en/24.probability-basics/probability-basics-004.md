# Mô hình hữu hạn đồng khả năng và phép đếm

Khi một chương trình sinh mã ngẫu nhiên, chọn phần tử từ danh sách hoặc lấy mẫu để kiểm thử, câu hỏi xác suất thường trở thành câu hỏi đếm: có bao nhiêu kết quả có thể xảy ra, và bao nhiêu kết quả thỏa điều kiện cần xét?

Công thức “số trường hợp thuận lợi chia số trường hợp có thể” chỉ đúng khi các kết quả đang đếm **đồng khả năng**. Nếu mô hình hoặc đơn vị đếm sai, một phép chia rất chính xác vẫn cho kết luận sai.

Trong chương **Xác suất cơ sở**, bài học này xây dựng mô hình hữu hạn đồng khả năng, kết nối nó với tập hợp, quy tắc cộng, quy tắc nhân, hoán vị và tổ hợp. Trọng tâm là lựa chọn đúng không gian mẫu và lập luận vì sao các phép đếm không bỏ sót hoặc đếm trùng.

## 1. Từ thí nghiệm ngẫu nhiên đến không gian mẫu

Một **thí nghiệm ngẫu nhiên** là một quá trình mà kết quả cụ thể chưa biết trước trong mô hình đang xét. Ta cần xác định:

- Quá trình nào được thực hiện?
- Một kết quả được ghi lại gồm những thông tin nào?
- Kết quả nào được coi là khác nhau?
- Cơ chế chọn kết quả có đặc điểm gì?

**Không gian mẫu** \(\Omega\) là tập tất cả kết quả có thể của thí nghiệm. Trong bài này, \(\Omega\) hữu hạn và không rỗng.

Một **biến cố** là tập con \(A\subseteq\Omega\). Biến cố \(A\) xảy ra khi kết quả nhận được thuộc tập đó.

Ví dụ, gieo một xúc xắc sáu mặt và ghi số xuất hiện:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Biến cố nhận số chẵn là:

\[
A=\{2,4,6\}.
\]

Đối với một dãy hai lần gieo, kết quả cần ghi cả hai vị trí:

\[
\Omega=\{1,2,3,4,5,6\}^2.
\]

Khi đó \((1,5)\) và \((5,1)\) là hai kết quả khác nhau vì lần gieo thứ nhất khác nhau.

## 2. Giả thiết đồng khả năng và công thức xác suất

Một mô hình hữu hạn là **đồng khả năng** nếu mọi kết quả sơ cấp \(\omega\in\Omega\) có cùng xác suất.

Nếu \(|\Omega|=N\), do tổng xác suất bằng 1:

\[
P(\{\omega\})=\frac{1}{N}
\qquad\text{với mọi }\omega\in\Omega.
\]

Với biến cố \(A\), cộng xác suất của các kết quả phân biệt trong \(A\) cho:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Đây là cơ sở của phương pháp đếm xác suất.

### 2.1. Điều gì làm các kết quả đồng khả năng?

Cần có giả thiết về cơ chế, chẳng hạn:

- Một xúc xắc lý tưởng có sáu mặt cân bằng.
- Chọn đều một phần tử từ danh sách gồm các phần tử phân biệt.
- Sinh từng bit độc lập, mỗi bit nhận 0 hoặc 1 với xác suất \(1/2\).
- Lấy ngẫu nhiên một tập con có kích thước cố định, với cơ chế chọn đều giữa các tập như vậy.

Việc “chưa biết kết quả nào xảy ra” không đủ để suy ra đồng khả năng. Một cơ chế có thể thiên lệch dù ta không biết sự thiên lệch đó.

### 2.2. Không gian đều, biến cố không nhất thiết có xác suất bằng nhau

Gieo hai xúc xắc độc lập và cân bằng. Có 36 cặp có thứ tự, mỗi cặp có xác suất \(1/36\).

Nếu chỉ ghi **tổng**, các giá trị có thể là \(2,3,\ldots,12\), nhưng chúng không đồng khả năng:

- Tổng 2 chỉ ứng với \((1,1)\).
- Tổng 7 ứng với sáu cặp \((1,6),(2,5),\ldots,(6,1)\).

Do đó:

\[
P(\text{tổng}=2)=\frac1{36},
\qquad
P(\text{tổng}=7)=\frac6{36}.
\]

Không được lấy mẫu số 11 rồi cho rằng mỗi tổng có xác suất \(1/11\).

## 3. Một quy trình mô hình hóa trước khi đếm

Trước mỗi bài toán, hãy trả lời tuần tự:

1. **Kết quả sơ cấp là gì?** Một phần tử, một dãy có thứ tự, một tập hay một cách phân chia?
2. **Có xét thứ tự không?** Hai lần chọn đổi chỗ có tạo kết quả mới không?
3. **Có hoàn lại không?** Đối tượng đã chọn có thể được chọn lại không?
4. **Có cho phép lặp không?** Câu hỏi này cần được trả lời trên đúng loại đối tượng đang đếm.
5. **Vì sao các kết quả sơ cấp đồng khả năng?** Cơ chế nào bảo đảm điều đó?
6. **Biến cố cần xét là tập con nào?** Nêu điều kiện chính xác trước khi đếm.

Ví dụ, “chọn hai người trong năm người” chưa đủ rõ nếu chưa biết đang chọn một nhóm không phân vai hay chọn một trưởng nhóm và một thư ký. Hai bài toán có số kết quả khác nhau.

## 4. Quy tắc cộng và đếm theo trường hợp

Nếu một tập được tách thành các phần đôi một rời nhau:

\[
A=A_1\mathbin{\dot\cup}A_2\mathbin{\dot\cup}\cdots\mathbin{\dot\cup}A_k,
\]

thì:

\[
|A|=|A_1|+|A_2|+\cdots+|A_k|.
\]

Ví dụ, một mã gồm đúng một chữ cái trong \(\{A,B,C\}\) hoặc đúng một chữ số trong \(\{0,1,\ldots,9\}\). Hai nhóm ký hiệu rời nhau nên có \(3+10=13\) mã.

### 4.1. Nếu các trường hợp chồng nhau

Với hai tập bất kỳ:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Phần giao được trừ một lần vì nó bị đếm hai lần trong tổng ban đầu.

Chọn đều một số nguyên từ 1 đến 30. Có:

- 15 số chia hết cho 2.
- 10 số chia hết cho 3.
- 5 số chia hết cho cả 2 và 3, tức chia hết cho 6.

Số chia hết cho 2 **hoặc** 3 là:

\[
15+10-5=20.
\]

Vậy xác suất cần tìm bằng \(20/30=2/3\).

Từ “hoặc” ở đây mang nghĩa ít nhất một điều kiện đúng, bao gồm cả trường hợp hai điều kiện cùng đúng.

## 5. Quy tắc nhân và lựa chọn nhiều giai đoạn

Nếu một quá trình gồm \(k\) giai đoạn, và tại giai đoạn \(i\) có đúng \(n_i\) lựa chọn cho **mỗi** tiền tố hợp lệ trước đó, thì số kết quả là:

\[
\boxed{n_1n_2\cdots n_k.}
\]

Ví dụ, mã gồm hai chữ cái trong một bảng 26 chữ, tiếp theo là ba chữ số, cho phép lặp, có:

\[
26^2\cdot10^3
\]

khả năng.

Đây là quy tắc đếm, chưa phải khẳng định xác suất. Để các mã đồng khả năng bằng cách sinh tuần tự, ta còn cần mỗi bước chọn đều và cơ chế chọn phù hợp với giả thiết độc lập hoặc xác suất có điều kiện đã nêu.

### 5.1. Số lựa chọn thay đổi theo bước

Lập một dãy ba người khác nhau từ năm người:

- Vị trí thứ nhất: 5 lựa chọn.
- Vị trí thứ hai: 4 lựa chọn, vì một người đã dùng.
- Vị trí thứ ba: 3 lựa chọn.

Tổng cộng \(5\cdot4\cdot3=60\) dãy.

Ta không cần các lựa chọn ở các bước độc lập để áp dụng quy tắc nhân về **số lượng**. Chỉ cần số cách tiếp tục ở mỗi bước đúng với mô hình.

### 5.2. Khi không thể lấy một tích đơn giản

Nếu số cách tiếp tục phụ thuộc vào nhánh trước và không bằng nhau giữa các nhánh, cần chia trường hợp hoặc cộng số lá của cây lựa chọn.

Ví dụ, một ký hiệu đầu tiên là \(A\) hoặc \(B\). Sau \(A\) chỉ được chọn một chữ số; sau \(B\) được chọn một chữ cái trong bảng 26 chữ. Tổng số dãy là \(10+26=36\), không phải \(2\cdot10\) hay \(2\cdot26\).

## 6. Bốn mô hình chọn cơ bản

Giả sử có \(n\) đối tượng phân biệt và chọn \(k\) đối tượng, với \(0\le k\le n\) trong các mô hình không lặp.

| Mô hình | Thứ tự có ý nghĩa? | Có lặp? | Số kết quả |
|---|---|---|---|
| Dãy chọn có hoàn lại | Có | Có | \(n^k\) |
| Dãy chọn không hoàn lại | Có | Không | \(\dfrac{n!}{(n-k)!}\) |
| Tập con kích thước \(k\) | Không | Không | \(\binom nk\) |
| Đa tập kích thước \(k\) | Không | Có | \(\binom{n+k-1}{k}\), với \(n\ge1\) |

Các công thức đếm đúng loại kết quả tương ứng. Tuy nhiên, một cơ chế lấy mẫu tự nhiên không nhất thiết làm mọi loại kết quả trong bảng đồng khả năng.

### 6.1. Dãy có lặp

Mỗi vị trí trong \(k\) vị trí có \(n\) lựa chọn, nên có \(n^k\) dãy.

Với chuỗi nhị phân độ dài \(k\), số chuỗi là \(2^k\). Nếu các bit được sinh độc lập và cân bằng, mỗi chuỗi có xác suất \(2^{-k}\).

### 6.2. Dãy không lặp và hoán vị

Số dãy \(k\) phần tử khác nhau lấy từ \(n\) phần tử là:

\[
n(n-1)\cdots(n-k+1)=\frac{n!}{(n-k)!}.
\]

Nếu chọn toàn bộ \(n\) phần tử và sắp thứ tự, ta có \(n!\) hoán vị. Quy ước \(0!=1\) làm cho công thức đúng cả khi chọn dãy rỗng.

### 6.3. Tổ hợp: bỏ thứ tự với số lần đếm trùng cố định

Mỗi tập con \(k\) phần tử có đúng \(k!\) cách sắp thứ tự. Vì vậy:

\[
\binom nk=
\frac{n!}{k!(n-k)!}.
\]

Phép chia cho \(k!\) hợp lệ vì **mọi** tập con đều bị đếm đúng \(k!\) lần, không phải chỉ vì bài toán có cụm từ “không xét thứ tự”.

Ví dụ, chọn một nhóm ba người từ tám người có \(\binom83=56\) cách. Chọn ba người cho ba vai trò khác nhau có \(8\cdot7\cdot6=336\) cách.

### 6.4. Đa tập và một cảnh báo quan trọng

Nếu cho phép lặp nhưng không xét thứ tự, một kết quả có thể được biểu diễn bằng số lần xuất hiện của từng loại:

\[
x_1+\cdots+x_n=k,\qquad x_i\ge0.
\]

Số nghiệm nguyên không âm là \(\binom{n+k-1}{k}\), theo lập luận dấu sao và vạch ngăn.

Nhưng nếu lấy tuần tự \(k\) lần độc lập, mỗi lần chọn đều một trong \(n\) loại, các đa tập thu được thường **không** đồng khả năng.

Ví dụ, lấy hai lần từ \(\{A,B\}\) có hoàn lại:

- Dãy \(AA,AB,BA,BB\) đồng khả năng.
- Đa tập \(\{A,A\}\) ứng với một dãy.
- Đa tập \(\{A,B\}\) ứng với hai dãy.
- Đa tập \(\{B,B\}\) ứng với một dãy.

Ba đa tập có xác suất lần lượt \(1/4,1/2,1/4\), không phải cùng bằng \(1/3\).

## 7. Vì sao bỏ thứ tự có lúc giữ được đồng khả năng?

Xét một ánh xạ \(f:\Omega\to Y\), trong đó \(\Omega\) là không gian mẫu đều. Ta chỉ ghi lại \(f(\omega)\), chẳng hạn bỏ thứ tự hoặc chỉ ghi màu.

Với kết quả \(y\in Y\):

\[
P(f(\omega)=y)=\frac{|f^{-1}(\{y\})|}{|\Omega|}.
\]

Tập \(f^{-1}(\{y\})\) gồm những kết quả sơ cấp được gộp thành cùng một kết quả ghi nhận.

Các kết quả sau khi gộp đồng khả năng **khi và chỉ khi** chúng có cùng số tiền ảnh.

- Chọn \(k\) phần tử phân biệt không hoàn lại rồi bỏ thứ tự: mỗi tập có \(k!\) tiền ảnh, nên vẫn đều.
- Lấy hai lần có hoàn lại từ \(\{A,B\}\) rồi bỏ thứ tự: các đa tập có 1, 2, 1 tiền ảnh, nên không đều.
- Gieo hai xúc xắc rồi chỉ ghi tổng: số cặp cho từng tổng khác nhau, nên tổng không đều.

Nguyên lý này giải thích cả việc chia để sửa đếm trùng lẫn việc một phép gộp làm mất tính đồng khả năng.

## 8. Ví dụ: mã số và xác suất xuất hiện lặp

Một mã có đúng bốn vị trí, mỗi vị trí là chữ số từ 0 đến 9. Cho phép chữ số đầu bằng 0. Các chữ số được sinh độc lập và đều.

Không gian mẫu là tập dãy độ dài bốn:

\[
|\Omega|=10^4=10000.
\]

Mã \(0047\) là một kết quả hợp lệ. Nếu bài toán nói “số nguyên có bốn chữ số” thì chữ số đầu phải khác 0 và mẫu số sẽ là \(9\cdot10^3\), nên cần phân biệt hai mô hình.

### 8.1. Bốn chữ số đều khác nhau

Có:

\[
10\cdot9\cdot8\cdot7=5040
\]

mã không lặp chữ số. Vì vậy:

\[
P(\text{không lặp})=\frac{5040}{10000}=0{,}504.
\]

Dùng biến cố bù:

\[
P(\text{có ít nhất một chữ số lặp})
=1-0{,}504=0{,}496.
\]

Biến cố bù giúp tránh phải chia thành nhiều kiểu như một cặp, hai cặp, ba chữ số giống nhau hoặc cả bốn giống nhau.

### 8.2. Đúng một cặp bằng nhau

Yêu cầu là một chữ số xuất hiện đúng hai lần, còn hai chữ số khác nhau và khác chữ số lặp.

Đếm theo các lựa chọn:

1. Chọn chữ số lặp: 10 cách.
2. Chọn hai vị trí của nó: \(\binom42=6\) cách.
3. Điền hai vị trí còn lại bằng hai chữ số phân biệt trong chín chữ số khác: \(9\cdot8\) cách.

Số mã là:

\[
10\binom42\cdot9\cdot8=4320.
\]

Do đó:

\[
P(\text{đúng một cặp})=\frac{4320}{10000}=0{,}432.
\]

Mỗi mã hợp lệ xác định duy nhất chữ số lặp và cặp vị trí của nó, nên phép đếm không đếm trùng. Điều kiện “đúng một cặp” khác “có ít nhất một cặp”: mã \(1112\) thuộc biến cố có lặp nhưng không thuộc biến cố vừa đếm.

## 9. Ví dụ: lấy mẫu không hoàn lại

Một hộp chứa năm thẻ đỏ và ba thẻ xanh. Tám thẻ đều phân biệt về mặt vật lý. Chọn đều một tập ba thẻ, không hoàn lại. Tính xác suất có đúng hai thẻ đỏ.

### 9.1. Không gian mẫu theo tập con

Có:

\[
|\Omega|=\binom83=56
\]

tập ba thẻ. Các tập này đồng khả năng theo giả thiết chọn đều. Nếu lấy tuần tự từng thẻ và mỗi lần chọn đều trong các thẻ còn lại, bỏ thứ tự cũng cho đúng mô hình này vì mỗi tập có \(3!\) thứ tự.

Để có đúng hai thẻ đỏ:

- Chọn hai trong năm thẻ đỏ: \(\binom52\) cách.
- Chọn một trong ba thẻ xanh: \(\binom31\) cách.

Số trường hợp thuận lợi là:

\[
\binom52\binom31=10\cdot3=30.
\]

Vậy:

\[
P(\text{đúng hai đỏ})=\frac{30}{56}=\frac{15}{28}.
\]

### 9.2. Đếm theo thứ tự cho cùng kết quả

Nếu ghi thứ tự lấy thẻ, mẫu số là:

\[
8\cdot7\cdot6=336.
\]

Chọn vị trí thẻ xanh có ba cách. Với mỗi vị trí đó, có \(5\cdot4\) cách chọn thứ tự hai thẻ đỏ và 3 cách chọn thẻ xanh. Tử số bằng:

\[
3\cdot5\cdot4\cdot3=180.
\]

Do đó \(180/336=15/28\), trùng kết quả theo tập con.

Hai mô hình đều đúng; điều quan trọng là tử số và mẫu số cùng dùng một loại kết quả sơ cấp. Không được lấy tử số 30 theo tập con rồi chia mẫu số 336 theo dãy.

### 9.3. Dạng tổng quát

Trong \(N\) đối tượng có \(K\) đối tượng thuộc loại quan tâm. Chọn đều \(k\) đối tượng không hoàn lại. Xác suất có đúng \(r\) đối tượng thuộc loại đó là:

\[
P=\frac{\binom Kr\binom{N-K}{k-r}}{\binom Nk},
\]

khi các số lượng hợp lệ. Có thể dùng quy ước \(\binom ab=0\) khi \(b<0\) hoặc \(b>a\) để biểu diễn các trường hợp bất khả thi.

Công thức xuất phát trực tiếp từ việc chọn hai nhóm đối tượng, không cần coi các lần lấy là độc lập. Thực tế, lấy không hoàn lại làm thành phần hộp thay đổi sau mỗi lần lấy.

## 10. Ví dụ: va chạm khi gán ngẫu nhiên

Giả sử \(q\) tác vụ được gán độc lập và đều vào \(m\) máy. Một kết quả sơ cấp là dãy \(q\) chỉ số máy, nên:

\[
|\Omega|=m^q.
\]

Nếu \(q\le m\), số cách không có hai tác vụ cùng máy là:

\[
m(m-1)\cdots(m-q+1).
\]

Vì thế:

\[
P(\text{không va chạm})
=\frac{m(m-1)\cdots(m-q+1)}{m^q}
=\prod_{i=0}^{q-1}\left(1-\frac{i}{m}\right).
\]

Suy ra:

\[
\boxed{P(\text{có va chạm})
=1-\prod_{i=0}^{q-1}\left(1-\frac{i}{m}\right).}
\]

Nếu \(q>m\), nguyên lý Dirichlet bảo đảm có va chạm, nên xác suất bằng 1.

Ví dụ \(q=3,m=5\):

\[
P(\text{không va chạm})=\frac{5\cdot4\cdot3}{5^3}=\frac{60}{125},
\]

nên xác suất có va chạm là \(65/125=0{,}52\).

Mô hình này cũng mô tả các giá trị băm lý tưởng được gán độc lập vào một không gian hữu hạn. Trong một hệ thống thực tế, phải kiểm tra giả thiết phân bố đều và độc lập thay vì mặc nhiên áp dụng công thức.

## 11. Đồng khả năng không đồng nghĩa với độc lập

Hai khái niệm trả lời hai câu hỏi khác nhau:

- **Đồng khả năng:** các kết quả sơ cấp trong không gian mẫu có cùng xác suất không?
- **Độc lập:** thông tin về một lựa chọn hoặc biến cố có làm thay đổi xác suất của lựa chọn hoặc biến cố khác không?

Ví dụ, rút hai thẻ liên tiếp không hoàn lại từ \(n\) thẻ phân biệt, mỗi bước chọn đều. Mọi cặp có thứ tự gồm hai thẻ khác nhau đều có xác suất:

\[
\frac1n\cdot\frac1{n-1}=\frac1{n(n-1)}.
\]

Không gian các cặp hợp lệ là đều, nhưng hai lần rút phụ thuộc nhau: biết thẻ đầu tiên đã rút thì thẻ đó không thể xuất hiện ở lần thứ hai.

Ngược lại, hai bit đều có xác suất nhận 0 hoặc 1 bằng nhau vẫn có thể không tạo bốn dãy đồng khả năng. Nếu luôn sao chép bit thứ nhất sang bit thứ hai, chỉ \(00\) và \(11\) xuất hiện, mỗi dãy có xác suất \(1/2\); \(01\) và \(10\) có xác suất 0.

Do đó, việc mỗi vị trí riêng lẻ có phân bố đều chưa đủ để kết luận toàn bộ dãy đều.

## 12. Liên hệ với thuật toán sinh ngẫu nhiên

Khi chương trình tuyên bố chọn đều, cần xem các nhánh lựa chọn ánh xạ tới kết quả như thế nào.

### 12.1. Một phép xáo trộn có vẻ hợp lý vẫn có thể lệch

Xét ba phần tử phân biệt. Một thuật toán thực hiện ba bước; ở mỗi bước, chọn độc lập một trong ba vị trí rồi đổi chỗ với vị trí hiện tại.

Có \(3^3=27\) dãy lựa chọn ngẫu nhiên đồng khả năng. Đầu ra có \(3!=6\) hoán vị.

Nếu sáu hoán vị đồng khả năng, mỗi hoán vị phải nhận cùng số dãy lựa chọn. Nhưng 27 không chia hết cho 6, nên điều này bất khả thi. Chỉ cần phép đếm đã chứng minh thuật toán không sinh đều mọi hoán vị, không cần mô phỏng.

### 12.2. Xây cơ chế có số lựa chọn phù hợp

Trong xáo trộn Fisher–Yates, lần lượt từ vị trí cuối về đầu, chọn đều một vị trí trong phần chưa cố định rồi đổi chỗ.

Số lựa chọn ở các bước là:

\[
n,(n-1),\ldots,2.
\]

Mỗi hoán vị đầu ra tương ứng đúng một dãy lựa chọn, và mỗi dãy có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac12=\frac1{n!}.
\]

Vì vậy đầu ra đồng khả năng nếu bộ chọn chỉ số ở mỗi bước thực sự đều và các lựa chọn ngẫu nhiên đáp ứng giả thiết của thuật toán.

Ví dụ này cho thấy phép đếm không chỉ dùng sau khi có một mô hình xác suất. Nó còn giúp thiết kế và chứng minh tính đúng đắn của cơ chế lấy mẫu.

## 13. Kiểm tra một lời giải đếm xác suất

Một lời giải đáng tin cậy nên có bốn phần:

1. **Nêu không gian mẫu:** mô tả rõ một phần tử của \(\Omega\).
2. **Giải thích tính đều:** dựa vào cơ chế hoặc giả thiết nào?
3. **Đếm tử và mẫu:** cùng thứ tự, cùng quy tắc lặp, cùng nhãn đối tượng.
4. **Kiểm tra kết quả:** xác suất phải nằm trong \([0,1]\), các trường hợp biên phải hợp lý.

Các phép kiểm tra hữu ích gồm:

- Một biến cố bất khả thi phải cho tử số 0.
- Một biến cố chắc chắn phải có tử số bằng mẫu số.
- Tổng số trường hợp trong một phân hoạch phải bằng \(|\Omega|\).
- Nếu đếm theo cả dãy và tập, hai xác suất phải trùng nhau sau khi sửa số lần đếm trùng.
- Nếu áp dụng biến cố bù, tổng hai xác suất phải bằng 1.

Khi cài đặt công thức, giai thừa có thể vượt giới hạn kiểu số nguyên rất nhanh. Nên dùng số nguyên có độ chính xác tùy ý hoặc tính bằng tích và rút gọn thích hợp. Đây là vấn đề biểu diễn số của chương trình, tách biệt với tính đúng của lập luận tổ hợp.

## 14. Các lỗi thường gặp

| Lỗi | Vì sao sai hoặc cần sửa |
|---|---|
| Chia cho số nhãn kết quả mà không kiểm tra tính đều | Các nhãn có thể gộp số kết quả sơ cấp khác nhau. |
| Tử số đếm không thứ tự, mẫu số đếm có thứ tự | Hai số đang đếm hai loại đối tượng khác nhau. |
| Dùng \(n^k\) khi chọn không hoàn lại | Số lựa chọn giảm sau mỗi lần chọn. |
| Dùng tổ hợp cho các vị trí có vai trò khác nhau | Đổi vị trí tạo một kết quả mới, nên cần đếm dãy hoặc phân vai. |
| Cộng các trường hợp có giao nhau | Một kết quả có thể bị đếm nhiều lần; cần phân hoạch hoặc bao hàm–loại trừ. |
| Chia cho một hệ số “đếm trùng” không cố định | Các kết quả cuối có thể được biểu diễn bằng số cách khác nhau. |
| Coi mọi mẫu màu đồng khả năng | Những màu có nhiều đối tượng vật lý hơn thường có nhiều cách xuất hiện hơn. |
| Đồng nhất có hoàn lại với độc lập trong mọi cơ chế | Hoàn lại chỉ khôi phục đối tượng; cách chọn ở các bước vẫn có thể bị phụ thuộc hoặc thiên lệch. |

## 15. Bài tập tự kiểm tra

### Bài 1: Tổng hai xúc xắc

Gieo hai xúc xắc độc lập, cân bằng. Tính xác suất tổng bằng 8.

**Gợi ý đối chiếu:** Các cặp thuận lợi là \((2,6),(3,5),(4,4),(5,3),(6,2)\), nên xác suất bằng \(5/36\).

### Bài 2: Chuỗi nhị phân có đúng hai bit 1

Sinh độc lập sáu bit cân bằng. Tính xác suất có đúng hai bit 1.

**Gợi ý đối chiếu:** Chọn hai trong sáu vị trí để đặt 1, các vị trí còn lại bắt buộc là 0. Có \(\binom62=15\) chuỗi thuận lợi trên \(2^6=64\) chuỗi, nên xác suất bằng \(15/64\).

### Bài 3: Chọn nhóm hay chọn vai trò?

Có bảy người. So sánh số cách chọn hai người làm một nhóm với số cách chọn một trưởng nhóm và một thư ký khác nhau.

**Gợi ý đối chiếu:** Nhóm có \(\binom72=21\) cách; hai vai trò có \(7\cdot6=42\) cách. Mỗi nhóm hai người có đúng hai cách phân vai.

### Bài 4: Hai màu không đồng nghĩa hai xác suất bằng nhau

Hộp có ba thẻ đỏ và một thẻ xanh. Chọn đều một thẻ vật lý. Nếu không gian ghi nhận chỉ gồm \(\{\text{đỏ},\text{xanh}\}\), có được tính mỗi màu xác suất \(1/2\) không?

**Gợi ý đối chiếu:** Không. Không gian đều có thể dùng bốn thẻ phân biệt. Xác suất đỏ là \(3/4\), xanh là \(1/4\).

### Bài 5: Ít nhất một chữ A

Sinh chuỗi bốn ký tự, mỗi vị trí chọn độc lập và đều từ \(\{A,B,C\}\). Tính xác suất có ít nhất một chữ \(A\).

**Gợi ý đối chiếu:** Có \(3^4=81\) chuỗi. Không có \(A\) thì mỗi vị trí chỉ còn hai lựa chọn, có \(2^4=16\) chuỗi. Xác suất cần tìm là \(1-16/81=65/81\).

### Bài 6: Bỏ thứ tự sau khi lấy có hoàn lại

Lấy hai lần độc lập và đều từ ba nhãn \(A,B,C\), có hoàn lại. Sau đó bỏ thứ tự. Đa tập \(\{A,B\}\) và \(\{A,A\}\) có cùng xác suất không?

**Gợi ý đối chiếu:** Không. \(\{A,B\}\) có hai tiền ảnh \(AB,BA\), nên xác suất \(2/9\). \(\{A,A\}\) có một tiền ảnh, nên xác suất \(1/9\).

## 16. Những điều cần nắm vững

Trong mô hình hữu hạn đồng khả năng, xác suất bằng số kết quả thuận lợi chia tổng số kết quả. Phần quyết định độ đúng của lời giải là chọn kết quả sơ cấp và giải thích vì sao chúng có cùng xác suất.

Quy tắc cộng dùng cho các trường hợp rời nhau; quy tắc nhân dùng cho quá trình nhiều giai đoạn; hoán vị, dãy chọn và tổ hợp phân biệt việc có xét thứ tự và có cho phép lặp. Phép chia để bỏ thứ tự chỉ hợp lệ khi mọi kết quả bị đếm trùng cùng số lần.

Khi mô hình đã rõ, biến cố bù và cách chia trường hợp có thể làm bài toán đơn giản hơn nhiều. Những lập luận này cũng là công cụ để kiểm tra thuật toán lấy mẫu, nhận diện phân bố thiên lệch và phân tích các hiện tượng như lặp mã hoặc va chạm trong một không gian hữu hạn.