# Xây dựng mô hình xác suất từ giả thiết thay vì trực giác

Một câu trả lời xác suất chỉ có ý nghĩa khi gắn với một cơ chế tạo ra kết quả. Cùng một danh sách kết quả có thể dẫn đến những xác suất khác nhau nếu cách chọn mẫu khác nhau. Hai đại lượng đều có phân phối đồng đều cũng chưa chắc độc lập; một phép biến đổi tưởng như vô hại cũng có thể làm đầu ra lệch đi.

Vì vậy, trước khi tính toán, cần xây dựng mô hình từ các giả thiết rõ ràng: đang làm phép thử gì, kết quả cơ bản là gì, chọn chúng với xác suất nào và thông tin nào đã được biết.

Bài học hướng dẫn quá trình đó bằng các ví dụ hữu hạn gắn với lập trình, lấy mẫu và phân tích thuật toán. Mục tiêu là biến một câu hỏi bằng lời thành một mô hình có thể kiểm tra, rồi chỉ rút ra những kết luận mà giả thiết thực sự hỗ trợ.

## 1. Một mô hình xác suất gồm những gì?

Trong trường hợp hữu hạn, có thể xây dựng mô hình bằng ba thành phần:

1. Không gian mẫu \(\Omega\): tập các kết quả cơ bản.
2. Các biến cố: những tập con của \(\Omega\) cần quan tâm.
3. Phép gán xác suất \(p(\omega)\) cho từng kết quả, thỏa mãn

\[
p(\omega)\ge0,
\qquad
\sum_{\omega\in\Omega}p(\omega)=1.
\]

Xác suất của biến cố \(A\subseteq\Omega\) là

\[
P(A)=\sum_{\omega\in A}p(\omega).
\]

Nếu mọi kết quả cơ bản đồng khả năng, mới có công thức đặc biệt:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

Việc viết ra một tập kết quả chưa đủ để kết luận các kết quả có xác suất bằng nhau.

Ở mức tổng quát, mô hình thường được ký hiệu \((\Omega,\mathcal F,P)\), với \(\mathcal F\) là họ các biến cố. Trong các ví dụ hữu hạn ở đây, ta dùng toàn bộ tập con của \(\Omega\), nên có thể tập trung vào cách xây dựng \(\Omega\) và \(P\).

## 2. Bắt đầu từ cơ chế, không bắt đầu từ công thức

Một quy trình đáng tin cậy bắt đầu bằng các câu hỏi:

- Một lần thử là làm gì?
- Điều gì được giữ cố định, điều gì được chọn ngẫu nhiên?
- Có bao nhiêu bước chọn và mỗi bước dùng quy tắc nào?
- Có hoàn lại, có phụ thuộc kết quả trước, có loại bỏ hoặc sửa kết quả không?
- Ta quan sát toàn bộ kết quả hay chỉ nhận một thông báo về kết quả?

Sau khi trả lời, mới xác định những công thức như đếm đều, quy tắc nhân, xác suất có điều kiện hoặc công thức toàn phần.

### Ví dụ về phần cố định và phần ngẫu nhiên

Trong phân tích thuật toán có ít nhất hai mô hình khác nhau:

| Mô hình | Phần cố định | Phần ngẫu nhiên |
|---|---|---|
| Thuật toán ngẫu nhiên trên một đầu vào | Dữ liệu đầu vào | Những lựa chọn ngẫu nhiên của thuật toán |
| Thuật toán xác định trên đầu vào ngẫu nhiên | Quy tắc xử lý | Đầu vào được lấy từ một phân phối |

Hai mô hình có thể cùng nói về thời gian chạy, nhưng không dùng cùng không gian mẫu. Nếu cả đầu vào lẫn thuật toán đều ngẫu nhiên, cần mô tả phân phối chung của chúng.

Một phát biểu “xác suất thuật toán thất bại nhỏ” phải cho biết xác suất đó được tính theo sự ngẫu nhiên nào và có đúng cho mọi đầu vào hay chỉ theo một phân phối đầu vào cụ thể.

## 3. Ghi giả thiết thành những mệnh đề có thể dùng

Những từ như “ngẫu nhiên”, “bình thường”, “có vẻ công bằng” không đủ để thay thế một quy tắc chọn.

Một giả thiết rõ hơn có thể là:

\[
P(X=i)=\frac1n\qquad i\in\{1,\ldots,n\}.
\]

Nó nói \(X\) đồng đều trên \(n\) giá trị. Nếu có hai lựa chọn \(X,Y\), độc lập còn là một điều kiện riêng:

\[
P(X=i,Y=j)=P(X=i)P(Y=j).
\]

Không được suy ra điều kiện thứ hai chỉ từ việc từng biến riêng lẻ có phân phối đồng đều.

Một bảng ghi mô hình có thể gồm:

| Thành phần | Câu cần xác định |
|---|---|
| Đối tượng lấy mẫu | Một yêu cầu, một người dùng, một máy chủ hay một lần chạy? |
| Phạm vi | Toàn bộ dữ liệu hay một nhóm đã lọc? |
| Cơ chế chọn | Chọn đều, theo trọng số hay theo một quy trình nhiều bước? |
| Quan hệ giữa các bước | Độc lập, có hoàn lại hay phụ thuộc lịch sử? |
| Thông tin quan sát | Biết chính xác kết quả nào hay chỉ biết nó thuộc một nhóm? |
| Biến cố cần hỏi | Một tập kết quả được mô tả chính xác bằng điều kiện nào? |

Bảng này không nhằm thêm thủ tục. Nó ngăn một giả thiết ngầm đi vào phép tính mà người đọc không nhận ra.

## 4. Ví dụ: ba loại kết quả không có nghĩa xác suất bằng nhau

Gieo hai đồng xu công bằng, độc lập. Một không gian mẫu phù hợp là:

\[
\Omega=\{NN,NS,SN,SS\},
\]

với mỗi kết quả có xác suất \(1/4\). Vị trí đầu là đồng thứ nhất, vị trí sau là đồng thứ hai.

Nếu chỉ ghi nhận số mặt ngửa, ta có ba giá trị:

\[
K\in\{0,1,2\}.
\]

Nhưng:

\[
P(K=0)=\frac14,
\qquad
P(K=1)=\frac24=\frac12,
\qquad
P(K=2)=\frac14.
\]

Giá trị \(1\) có hai cách tạo ra, còn \(0\) và \(2\) mỗi giá trị chỉ có một cách.

Sai lầm “có ba khả năng nên mỗi khả năng bằng \(1/3\)” đã nhầm giữa:

- Danh sách các giá trị của một đại lượng được quan sát.
- Những kết quả cơ bản được cơ chế chọn tạo ra với cùng xác suất.

### Quy tắc khi gộp kết quả

Nếu \(g:\Omega\to S\) là phép biến đổi kết quả, thì:

\[
P(g(\omega)=s)
=\sum_{\omega:g(\omega)=s}p(\omega).
\]

Một đầu ra nhận nhiều kết quả đầu vào hơn có thể có xác suất cao hơn. Không được giữ giả thiết đồng đều sau một phép gộp nếu chưa kiểm tra.

## 5. Ví dụ lập trình: phép chia dư có thể tạo lệch

Giả sử một nguồn lý tưởng chọn đều số nguyên:

\[
X\in\{0,1,2,3,4,5,6,7\}.
\]

Muốn tạo một trong ba nhãn, ta đặt

\[
Y=X\bmod3.
\]

Tập các giá trị tạo ra từng nhãn:

| \(Y\) | Các giá trị \(X\) tương ứng | Xác suất |
|---|---|---:|
| 0 | 0, 3, 6 | \(3/8\) |
| 1 | 1, 4, 7 | \(3/8\) |
| 2 | 2, 5 | \(2/8\) |

Ba nhãn không đồng khả năng dù nguồn đầu vào đồng đều. Nguyên nhân là 8 không chia hết cho 3.

Một cách sửa trong mô hình lý tưởng là loại bỏ \(X=6,7\), rồi lấy phần dư của một giá trị được chấp nhận trong \(\{0,\ldots,5\}\). Mỗi nhãn khi đó có đúng hai giá trị đầu vào.

Nếu mỗi lần thử lại là một lần chọn mới độc lập và đồng đều, việc lặp cho tới khi được chấp nhận cho đầu ra đồng đều trên ba nhãn. Giả thiết về lần thử lại là một phần của mô hình, không phải hệ quả chỉ từ thao tác bỏ kết quả.

Bài học ở đây rộng hơn phép chia dư: một phép biến đổi xác định phải được phân tích qua các tập tiền ảnh để biết phân phối đầu ra.

## 6. Có hoàn lại hay không hoàn lại làm thay đổi không gian mẫu

Một hộp có ba thẻ phân biệt \(a,b,c\). Chọn lần lượt hai thẻ.

### 6.1. Có hoàn lại và hai lượt độc lập

Không gian mẫu có thứ tự:

\[
\Omega_1=\{a,b,c\}\times\{a,b,c\},
\]

gồm \(9\) cặp đồng khả năng nếu mỗi lượt chọn đều. Các cặp như \((a,a)\) được phép.

Xác suất hai thẻ giống nhau:

\[
P(\text{giống nhau})=\frac39=\frac13.
\]

### 6.2. Không hoàn lại

Nếu mỗi bước chọn đều trong các thẻ còn lại, không gian mẫu là:

\[
\Omega_2=\{(a,b),(a,c),(b,a),(b,c),(c,a),(c,b)\}.
\]

Mỗi cặp có xác suất \((1/3)(1/2)=1/6\). Xác suất hai thẻ giống nhau bằng \(0\), vì biến cố đó không chứa kết quả nào của mô hình.

### 6.3. Nếu bỏ thứ tự

Trong mô hình không hoàn lại, có ba cặp không thứ tự:

\[
\{a,b\},\quad\{a,c\},\quad\{b,c\}.
\]

Mỗi cặp tương ứng hai kết quả có thứ tự, nên xác suất bằng \(1/3\). Việc dùng không gian không thứ tự là hợp lệ vì ta đã tính cách các kết quả được gộp.

Không phải mọi phép bỏ thứ tự đều giữ đồng đều. Nếu có hoàn lại và gộp thành cặp không thứ tự, cặp \(\{a,a\}\) chỉ có một cách có thứ tự, còn \(\{a,b\}\) có hai cách. Chúng không có cùng xác suất.

## 7. “Sửa kết quả không hợp lệ” khác với chọn đều kết quả hợp lệ

Giả sử cần tạo cặp hai nhãn khác nhau từ \(\{0,1,2\}\). Ta chọn độc lập hai nhãn đều \(X,Y\), rồi dùng quy tắc:

- Nếu \(Y\ne X\), giữ nguyên.
- Nếu \(Y=X\), thay \(Y\) bằng \((X+1)\bmod3\).

Đầu ra luôn có hai nhãn khác nhau. Tuy nhiên, nó không đồng đều trên sáu cặp hợp lệ.

Với \(X=0\):

- Cặp đầu vào \((0,0)\) bị sửa thành \((0,1)\).
- Cặp \((0,1)\) được giữ nguyên.
- Cặp \((0,2)\) được giữ nguyên.

Do đó:

\[
P(\text{đầu ra }(0,1))=\frac29,
\]

\[
P(\text{đầu ra }(0,2))=\frac19.
\]

Hai xác suất khác nhau, trong khi một phép chọn đều sáu cặp hợp lệ phải gán mỗi cặp xác suất \(1/6\).

Một cách tạo đúng phân phối mong muốn là chọn \(X\) đều, rồi chọn \(Y\) đều trong hai nhãn còn lại. Khi ấy mỗi cặp có xác suất \((1/3)(1/2)=1/6\).

Một thuật toán bảo đảm điều kiện hợp lệ chưa chắc bảo đảm phân phối đồng đều. Tính hợp lệ và phân phối đầu ra là hai yêu cầu phải kiểm tra riêng.

## 8. Đồng đều riêng lẻ chưa đủ để có độc lập

Xét hai giá trị \(H_1,H_2\) trong \(\{0,\ldots,m-1\}\), với \(m\ge2\). Biến cố cần hỏi là va chạm:

\[
C=\{H_1=H_2\}.
\]

Có thể xây dựng ba mô hình mà từng \(H_i\) đều đồng đều:

### Mô hình A: hai lựa chọn độc lập

Có \(m^2\) cặp đồng khả năng, trong đó \(m\) cặp có hai thành phần bằng nhau. Vì vậy:

\[
P(C)=\frac{m}{m^2}=\frac1m.
\]

### Mô hình B: dùng lại cùng một giá trị

Chọn \(H_1\) đều rồi đặt \(H_2=H_1\). Cả hai phân phối riêng đều đồng đều, nhưng:

\[
P(C)=1.
\]

### Mô hình C: dịch đi một vị trí

Chọn \(H_1\) đều rồi đặt

\[
H_2=(H_1+1)\bmod m.
\]

Cả hai vẫn đồng đều, nhưng vì \(m\ge2\):

\[
P(C)=0.
\]

Cùng các phân phối riêng, xác suất va chạm có thể là \(1/m\), \(1\) hoặc \(0\). Muốn dùng kết quả \(1/m\), phải có giả thiết thích hợp về phân phối chung; không chỉ nói mỗi đầu ra “trông ngẫu nhiên”.

Trong phân tích hàm băm, cũng cần nêu rõ nguồn ngẫu nhiên: chọn khóa ngẫu nhiên, chọn một hàm từ họ hàm băm, hay một giả thiết lý tưởng hóa về đầu ra. Với hàm và khóa đều cố định, kết quả băm là xác định; xác suất chỉ xuất hiện khi mô hình chỉ ra đại lượng nào được lấy ngẫu nhiên.

## 9. Chọn đối tượng khác nhau cho xác suất khác nhau

Giả sử có hai máy chủ với tập bản ghi cố định:

| Máy chủ | Số yêu cầu | Số yêu cầu lỗi | Tỷ lệ lỗi trong máy |
|---|---:|---:|---:|
| A | 100 | 10 | \(0{,}10\) |
| B | 900 | 18 | \(0{,}02\) |

### 9.1. Chọn đều một yêu cầu trong toàn bộ bản ghi

Có 1.000 yêu cầu và 28 lỗi, nên:

\[
P(\text{lỗi})=\frac{28}{1000}=0{,}028.
\]

Cũng có thể chia theo máy:

\[
0{,}1\times0{,}10+0{,}9\times0{,}02=0{,}028.
\]

### 9.2. Chọn đều một máy, rồi chọn đều một yêu cầu trong máy đó

Mỗi máy được trọng số \(1/2\), nên:

\[
P(\text{lỗi})
=\frac12\times0{,}10+\frac12\times0{,}02
=0{,}06.
\]

Cả hai kết quả đều đúng cho cơ chế tương ứng. Không có mâu thuẫn: trong cách thứ hai, một yêu cầu của máy A có xác suất được chọn cao hơn một yêu cầu của máy B.

Nếu đề bài chỉ nói “chọn ngẫu nhiên” mà không xác định đối tượng chọn, cần làm rõ cơ chế trước khi tính. Nếu đang xây một mô hình minh họa, phải ghi rõ giả thiết lựa chọn thay vì trình bày một con số như đáp án duy nhất.

## 10. Thông tin được biết phụ thuộc cách quan sát

Trở lại hai đồng xu công bằng, độc lập, với bốn kết quả đồng khả năng.

### 10.1. Biết có ít nhất một đồng ngửa

Gọi \(A\) là biến cố có ít nhất một mặt ngửa:

\[
A=\{NN,NS,SN\}.
\]

Gọi \(B=\{NN\}\) là cả hai ngửa. Khi biết \(A\):

\[
P(B\mid A)=\frac{1/4}{3/4}=\frac13.
\]

### 10.2. Biết đồng thứ nhất ngửa

Thông tin mới là biến cố

\[
C=\{NN,NS\}.
\]

Khi đó:

\[
P(B\mid C)=\frac{1/4}{2/4}=\frac12.
\]

Hai thông báo đều đúng khi kết quả là \(NN\), nhưng chúng giữ lại những tập kết quả khác nhau. Vì thế xác suất sau khi biết thông tin khác nhau.

### 10.3. Cơ chế thông báo cũng có thể cần mô hình hóa

Nếu một người quan sát toàn bộ kết quả rồi chọn thông báo theo một quy tắc, ta phải biết quy tắc ấy. “Nghe một câu đúng về kết quả” không luôn tương đương với “được cho biết một biến cố xác định đã xảy ra”, nếu xác suất người đó chọn câu nói phụ thuộc vào kết quả.

Trong phần mềm, dữ liệu được ghi log, được chọn để kiểm tra hoặc được hiển thị trên bảng điều khiển có thể đã qua một cơ chế chọn lọc. Phải xác định phạm vi được quan sát trước khi diễn giải tỷ lệ trong dữ liệu.

## 11. Một mô hình lấy mẫu có thể viết bằng cây

Giả sử một thuật toán chọn nhánh nhanh với xác suất \(0{,}8\), nhánh dự phòng với xác suất \(0{,}2\). Trong nhánh nhanh, xác suất thất bại là \(0{,}03\); trong nhánh dự phòng, xác suất thất bại là \(0{,}1\).

Các nhánh được giả sử rời nhau và phủ hết mọi lần chạy. Cây mô hình:

```mermaid
graph LR
    O[Một lần chạy] -->|0,8| F[Nhánh nhanh]
    O -->|0,2| R[Nhánh dự phòng]
    F -->|0,03| FE[Thất bại]
    F -->|0,97| FS[Thành công]
    R -->|0,1| RE[Thất bại]
    R -->|0,9| RS[Thành công]
```

Xác suất thất bại tổng thể:

\[
P(E)=0{,}8\times0{,}03+0{,}2\times0{,}1=0{,}044.
\]

Cây làm rõ những giả thiết đang được dùng:

- Mỗi lần chạy chọn đúng một nhánh.
- Các xác suất tầng sau là xác suất có điều kiện trong nhánh.
- Các kết quả thành công và thất bại đã được định nghĩa để phủ hết đầu ra của mỗi nhánh.

Không cần giả sử thất bại độc lập với nhánh. Các xác suất thất bại khác nhau theo nhánh chính là một phần thông tin của mô hình.

Nếu nhánh dự phòng chỉ được chạy sau khi nhánh nhanh đã thất bại, cây trên không còn mô tả đúng quy trình. Phải vẽ lại trình tự và điều kiện kích hoạt trước khi dùng công thức.

## 12. Phân biệt giả thiết, dữ liệu và kết luận

Một lập luận xác suất nên phân biệt ba lớp thông tin:

| Lớp | Ví dụ | Vai trò |
|---|---|---|
| Giả thiết mô hình | Các lần chọn độc lập và đồng đều | Điều kiện được chấp nhận để suy luận |
| Dữ liệu quan sát | 28 lỗi trong 1.000 bản ghi | Thông tin hữu hạn về các kết quả đã quan sát |
| Kết luận suy ra | Theo mô hình, xác suất biến cố bằng một biểu thức | Hệ quả toán học của giả thiết và dữ kiện được dùng |

Nếu chọn đều một bản ghi trong tập cố định có 28 lỗi trên 1.000 bản ghi, xác suất chọn trúng lỗi đúng bằng \(28/1000\). Nếu muốn dùng tỷ lệ đó để nói về yêu cầu tiếp theo, cần thêm giả thiết về quá trình sinh dữ liệu và khả năng đại diện của mẫu.

Một kết quả đại số chính xác không tự xác nhận giả thiết thực tế. Ngược lại, một mô hình lý tưởng hóa vẫn có ích nếu phạm vi và điều kiện áp dụng được nêu rõ.

### 12.1. Khi dữ kiện chưa đủ

Nếu chỉ biết \(P(A)=p\), \(P(B)=q\), chưa biết quan hệ giữa chúng, thường không xác định duy nhất được xác suất giao. Tuy nhiên vẫn có:

\[
\max(0,p+q-1)
\le P(A\cap B)
\le\min(p,q).
\]

Thay vì tự bổ sung độc lập, có thể đưa ra khoảng giá trị hoặc nêu thêm giả thiết cho một kịch bản cụ thể. Cần tách rõ phần đã suy ra từ dữ kiện và phần được giả định thêm.

## 13. Kiểm tra mô hình trước khi tin con số

### 13.1. Kiểm tra tính đầy đủ của không gian mẫu

Mọi kết quả được cơ chế cho phép phải được biểu diễn. Ví dụ, nếu mô hình một yêu cầu chỉ có thành công hoặc lỗi máy chủ, nhưng quy trình còn có hết thời gian chờ, cần giải thích trường hợp đó thuộc đâu.

### 13.2. Kiểm tra xác suất chuẩn hóa

Với mô hình hữu hạn:

\[
p(\omega)\ge0,
\qquad
\sum_{\omega\in\Omega}p(\omega)=1.
\]

Trên cây, các nhánh đi ra từ cùng một nút phải có tổng bằng \(1\), nếu chúng rời nhau và mô tả hết khả năng tiếp theo tại nút đó.

### 13.3. Kiểm tra quan hệ giữa các biến cố

Nếu \(A\subseteq B\), phải có \(P(A)\le P(B)\). Giao không thể có xác suất lớn hơn từng biến cố; hợp không thể nhỏ hơn từng biến cố.

Nếu đề xuất \(P(A)=0{,}4\), \(P(B)=0{,}3\), \(P(A\cap B)=0{,}5\), mô hình số đó mâu thuẫn ngay vì giao lớn hơn cả hai xác suất riêng.

### 13.4. Kiểm tra các trường hợp biên

Thử số phần tử bằng 1, xác suất bằng 0 hoặc 1, hoặc giới hạn không còn lựa chọn hợp lệ. Một công thức xác suất va chạm cho \(m\) nhãn chẳng hạn phải được hiểu trong phạm vi \(m\) hợp lệ của mô hình.

### 13.5. Kiểm tra bằng cách đếm một mô hình nhỏ

Nếu đang suy ra công thức cho \(n\) lớn, hãy thử trường hợp nhỏ có thể liệt kê. Việc này giúp phát hiện đếm trùng, bỏ thứ tự sai hoặc giữ giả thiết đồng đều không hợp lệ.

Kiểm tra các trường hợp nhỏ cung cấp bằng chứng phát hiện lỗi; chứng minh tổng quát vẫn cần lập luận cho mọi giá trị trong phạm vi đã nêu.

## 14. Vai trò và giới hạn của mô phỏng

Mô phỏng cho phép tạo nhiều kết quả theo một cơ chế rồi đo tần suất. Nó có thể giúp:

- So sánh trực giác với hành vi của mô hình.
- Phát hiện một phép biến đổi đang tạo phân phối lệch.
- Kiểm tra một phép tính trên các ví dụ nhỏ hoặc nhiều tình huống.

Nhưng mô phỏng chỉ kiểm tra cơ chế đã được lập trình. Nếu chương trình sinh mẫu sai giả thiết, nhiều lần chạy không làm mô hình trở nên đúng.

Trong ví dụ sửa cặp nhãn không hợp lệ, một mô phỏng đủ lớn có thể cho thấy cặp \((0,1)\) xuất hiện thường xuyên hơn \((0,2)\). Lập luận bằng tiền ảnh giải thích chính xác vì sao: hai cặp đầu vào dẫn tới đầu ra thứ nhất, chỉ một cặp dẫn tới đầu ra thứ hai.

Không thấy một biến cố trong hữu hạn lần mô phỏng cũng không chứng minh xác suất của nó bằng không. Biến cố có thể chỉ rất hiếm trong mô hình đang xét.

## 15. Một mẫu trình bày lời giải

Khi giải một bài xác suất, có thể tổ chức lập luận theo thứ tự:

1. **Phép thử:** mô tả một lần thực hiện và đối tượng được chọn.
2. **Giả thiết:** ghi rõ đồng đều, độc lập, có hoàn lại hoặc điều kiện quan sát nếu có.
3. **Không gian mẫu:** xác định kết quả cơ bản và xác suất của chúng.
4. **Biến cố:** viết điều kiện cần tính thành tập hợp hoặc ký hiệu rõ ràng.
5. **Suy luận:** chọn phép đếm, quy tắc nhân, công thức hợp, phần đối hoặc chia trường hợp.
6. **Kiểm tra:** chuẩn hóa, quan hệ bao hàm, trường hợp biên và ý nghĩa kết quả.
7. **Phạm vi kết luận:** phát biểu đáp án theo đúng giả thiết đã dùng.

Ví dụ ngắn:

> Chọn độc lập hai nhãn đều từ \(m\) nhãn, với \(m\ge1\). Không gian mẫu gồm \(m^2\) cặp có thứ tự đồng khả năng. Biến cố trùng nhãn có \(m\) cặp đường chéo, nên xác suất bằng \(m/m^2=1/m\). Kết luận này dùng giả thiết độc lập và đồng đều của hai lượt chọn.

Mỗi câu trong lời giải có vai trò cụ thể. Không cần kể lại trực giác nếu các giả thiết và bước suy luận đã đủ rõ.

## 16. Những sai lầm thường gặp

| Sai lầm | Giả thiết bị bỏ sót hoặc thay đổi |
|---|---|
| Có \(k\) loại kết quả nên mỗi loại bằng \(1/k\) | Chưa chứng minh các loại đồng khả năng |
| Mỗi lượt đều nên các lượt độc lập | Phân phối riêng không xác định phân phối chung |
| Bỏ thứ tự rồi vẫn đếm đều mọi loại | Số kết quả có thứ tự gộp vào mỗi loại có thể khác nhau |
| Sửa kết quả sai thành hợp lệ nên đầu ra đều | Quy tắc sửa có thể gom nhiều đầu vào về một đầu ra |
| Chọn đều nhóm giống chọn đều phần tử | Các nhóm có thể có kích thước khác nhau |
| Chỉ nghe một thông báo đúng nên điều kiện hóa theo mọi kết quả thỏa câu đó | Cơ chế lựa chọn thông báo có thể ảnh hưởng phân phối |
| Dữ liệu không ghi nhận một khả năng nên xác suất bằng không | Hữu hạn quan sát không loại trừ biến cố hiếm |
| Công thức đúng thì giả thiết thực tế cũng đúng | Tính đúng của suy luận khác với tính phù hợp của mô hình |

## 17. Bài tập tự kiểm tra

### Bài 1: tổng của hai đồng xu

Gieo hai đồng xu công bằng và độc lập, chỉ ghi số mặt ngửa. Vì sao không được gán đều xác suất \(1/3\) cho các giá trị \(0,1,2\)?

**Gợi ý lời giải:** Giá trị 1 nhận hai kết quả cơ bản \(NS,SN\), còn 0 và 2 mỗi giá trị chỉ nhận một kết quả. Phân phối là \(1/4,1/2,1/4\).

### Bài 2: phép chia dư

Chọn đều \(X\in\{0,1,\ldots,9\}\), đặt \(Y=X\bmod4\). Tìm phân phối của \(Y\).

**Gợi ý lời giải:** Nhãn 0 nhận \(0,4,8\); nhãn 1 nhận \(1,5,9\); nhãn 2 nhận \(2,6\); nhãn 3 nhận \(3,7\). Xác suất lần lượt là \(3/10,3/10,2/10,2/10\).

### Bài 3: cùng phân phối riêng, khác xác suất giao

Chọn đều \(X\in\{0,1\}\). So sánh hai mô hình \(Y=X\) và \(Y=1-X\). Trong cả hai mô hình, \(Y\) có đều không? Xác suất \(X=Y\) là bao nhiêu?

**Gợi ý lời giải:** \(Y\) đều trong cả hai mô hình. Xác suất bằng nhau là 1 ở mô hình thứ nhất và 0 ở mô hình thứ hai. Hai biến không độc lập trong cả hai trường hợp.

### Bài 4: lấy mẫu theo nhóm

Nhóm A có 20 phần tử, nhóm B có 80 phần tử. Chọn đều một nhóm, rồi chọn đều một phần tử trong nhóm đó. Một phần tử cụ thể ở nhóm A và một phần tử cụ thể ở nhóm B có cùng xác suất được chọn không?

**Gợi ý lời giải:** Không. Xác suất tương ứng là \((1/2)(1/20)=1/40\) và \((1/2)(1/80)=1/160\). Muốn chọn đều cả 100 phần tử bằng quy trình hai bước, có thể chọn nhóm A với xác suất \(0{,}2\), nhóm B với xác suất \(0{,}8\), rồi chọn đều trong nhóm đã chọn.

### Bài 5: thông tin quan sát

Với hai đồng xu công bằng độc lập, so sánh xác suất cả hai ngửa khi biết “có ít nhất một đồng ngửa” và khi biết “đồng thứ hai ngửa”.

**Gợi ý lời giải:** Hai xác suất là \(1/3\) và \(1/2\). Hai điều kiện giữ lại các tập kết quả khác nhau.

### Bài 6: dữ kiện chưa đủ

Hai biến cố có xác suất riêng đều bằng \(1/2\). Một người kết luận xác suất cả hai xảy ra bằng \(1/4\). Cần thêm giả thiết gì để kết luận theo cách nhân hai xác suất riêng? Nếu không có giả thiết đó, giao có thể nằm trong khoảng nào?

**Gợi ý lời giải:** Cần độc lập của hai biến cố. Nếu chỉ có hai xác suất riêng, xác suất giao có thể nằm trong \([0,1/2]\).

## 18. Những điều cần nắm vững

Xây dựng mô hình xác suất là mô tả cơ chế tạo kết quả, không chỉ đặt tên các khả năng. Đồng đều, độc lập, có hoàn lại, phạm vi lấy mẫu và thông tin quan sát đều là giả thiết có tác động trực tiếp đến đáp án.

Một phép tính đáng tin cậy xác định rõ không gian mẫu, gán xác suất hợp lệ, diễn đạt biến cố chính xác và kiểm tra kết quả bằng cấu trúc của mô hình. Khi dữ kiện chưa đủ, giữ kết luận ở mức cận hoặc nêu giả thiết bổ sung sẽ chính xác hơn việc biến trực giác thành một điều kiện không được nói ra.
