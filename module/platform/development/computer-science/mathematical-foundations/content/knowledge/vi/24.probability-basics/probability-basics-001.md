# Phép thử ngẫu nhiên, không gian mẫu và biến cố

Khi gieo một con xúc xắc, ta biết các mặt có thể xuất hiện nhưng chưa biết mặt của lần gieo sắp tới. Khi gửi một yêu cầu qua mạng, ta có thể phân loại kết quả thành thành công, hết thời gian chờ hoặc một loại lỗi khác, nhưng chưa biết yêu cầu cụ thể sẽ rơi vào trường hợp nào.

Trước khi tính bất kỳ xác suất nào, cần trả lời ba câu hỏi: **ta đang thực hiện phép thử gì, một kết quả được ghi nhận như thế nào, và điều kiện nào được coi là đã xảy ra?** Ba đối tượng tương ứng là phép thử ngẫu nhiên, không gian mẫu và biến cố.

Bài học dùng ngôn ngữ tập hợp, bộ có thứ tự và mệnh đề để xây dựng mô hình xác suất. Đây cũng là bước đầu để mô hình hóa thuật toán ngẫu nhiên, thử nghiệm phần mềm và những hệ thống có kết quả chưa biết trước.

## 1. Phép thử ngẫu nhiên là gì?

Một **phép thử ngẫu nhiên** là một quy trình được mô tả đủ rõ để xác định những kết quả có thể ghi nhận, trong khi kết quả của một lần thực hiện chưa được khẳng định trước trong mô hình.

Mô tả phép thử thường cần chỉ rõ:

- Đối tượng và điều kiện thực hiện.
- Thao tác nào được làm, theo thứ tự nào.
- Thông tin nào được ghi lại làm kết quả.
- Khi nào phép thử kết thúc.

Ví dụ, “lấy hai phần tử” còn thiếu thông tin. Lấy từ tập nào? Có hoàn lại phần tử đầu trước khi lấy phần tử thứ hai không? Có ghi thứ tự không? Các lựa chọn này dẫn đến những không gian mẫu khác nhau.

### 1.1. Phân biệt quy trình và kết quả

| Phép thử | Một kết quả cụ thể |
|---|---|
| Gieo một xúc xắc và ghi số chấm mặt trên | 4 |
| Tung đồng xu hai lần và ghi theo thứ tự | Ngửa rồi sấp |
| Chọn một máy chủ từ ba máy A, B, C | B |
| Thử gửi yêu cầu tối đa ba lần, dừng khi thành công | Lỗi, lỗi, thành công |

Phép thử là quy trình có thể thực hiện. Kết quả là điều quan sát được sau một lần thực hiện quy trình đó.

Một phép tính đã biết đầy đủ đầu vào, chẳng hạn \(2+3\), không có nhiều kết quả theo mô hình thông thường. Tuy nhiên, nếu một phần đầu vào chưa biết và được mô hình hóa bằng một cơ chế ngẫu nhiên, ta có thể nghiên cứu xác suất của đầu ra. Vì thế, mô hình phải nói rõ sự chưa biết hoặc cơ chế chọn ngẫu nhiên nằm ở đâu.

### 1.2. Mô tả “ngẫu nhiên” chưa đồng nghĩa với “đều”

Một đồng xu có thể lệch. Một máy chủ có thể được bộ cân bằng tải chọn nhiều hơn máy khác. Việc có nhiều kết quả có thể xảy ra không làm cho các kết quả đó tự động có xác suất bằng nhau.

Tương tự, một bộ sinh số giả ngẫu nhiên trong chương trình thường tạo ra chuỗi xác định khi đã cố định thuật toán và seed. Khi dùng mô hình xác suất, cần nói rõ ta xem seed, trạng thái hay đầu vào nào là ngẫu nhiên. Chỉ có lời gọi một hàm sinh số chưa đủ để chứng minh mọi kết quả đồng khả năng.

## 2. Kết quả sơ cấp và không gian mẫu

Một **kết quả sơ cấp** là một kết quả hoàn chỉnh ở mức chi tiết mà mô hình đã chọn. Thường ký hiệu kết quả sơ cấp bằng \(\omega\).

**Không gian mẫu**, ký hiệu \(\Omega\), là tập tất cả các kết quả sơ cấp của phép thử. Với một lần thực hiện hoàn tất trong mô hình, kết quả ghi nhận thuộc \(\Omega\).

Các kết quả sơ cấp phải đáp ứng hai yêu cầu:

1. **Bao quát:** mọi kết quả có thể ghi nhận theo mô tả đều được đưa vào.
2. **Phân biệt:** một lần thực hiện được biểu diễn bằng một phần tử xác định của không gian mẫu.

Ví dụ, nếu gieo một xúc xắc sáu mặt và ghi số chấm:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Nếu chỉ ghi mặt chẵn hay lẻ, có thể dùng một mô hình ít chi tiết hơn:

\[
\Omega'=\{\text{chẵn},\text{lẻ}\}.
\]

Cả hai đều hợp lệ cho những cách ghi nhận khác nhau. Tuy nhiên, mô hình thứ hai không còn trả lời được câu hỏi “mặt xuất hiện có phải là 6 không?”. Chọn mức chi tiết là quyết định mô hình hóa, không chỉ là đổi ký hiệu.

### 2.1. Kết quả của nhiều bước thường là bộ có thứ tự

Tung đồng xu hai lần. Ký hiệu N là ngửa, S là sấp. Nếu ghi thứ tự hai lần tung:

\[
\Omega=\{(N,N),(N,S),(S,N),(S,S)\}.
\]

Có thể viết ngắn thành:

\[
\Omega=\{NN,NS,SN,SS\}.
\]

`NS` và `SN` là hai kết quả khác nhau: lần tung đầu khác nhau. Nếu không ghi thứ tự mà chỉ ghi số lần ngửa, không gian kết quả được ghi lại là:

\[
\Omega'=\{0,1,2\}.
\]

Hai không gian này liên hệ qua bảng:

| Kết quả có thứ tự | Số lần ngửa |
|---|---:|
| NN | 2 |
| NS | 1 |
| SN | 1 |
| SS | 0 |

Một giá trị ở không gian ít chi tiết hơn có thể gộp nhiều kết quả của không gian ban đầu. Đây là nguyên nhân quan trọng khiến việc đếm số giá trị có thể nhận chưa đủ để kết luận xác suất.

### 2.2. Không gian mẫu không phải tập dữ liệu đã quan sát

Nếu tung xúc xắc mười lần mà chỉ thấy 1, 2 và 5, không gian mẫu của một lần gieo vẫn có thể là \(\{1,2,3,4,5,6\}\). Các mặt chưa xuất hiện trong dữ liệu không tự động bị loại khỏi mô hình.

Cần phân biệt:

- Không gian mẫu mô tả những kết quả được mô hình cho phép.
- Dữ liệu quan sát ghi lại những kết quả đã xảy ra trong các lần thực hiện cụ thể.

Từ “mẫu” trong “không gian mẫu” cũng khác với “mẫu dữ liệu” trong thống kê.

## 3. Biến cố là một tập các kết quả

Trong mô hình hữu hạn, một **biến cố** là một tập con \(A\subseteq\Omega\). Biến cố mô tả điều kiện mà ta quan tâm.

Nếu kết quả thực tế là \(\omega\), ta nói biến cố A xảy ra khi và chỉ khi:

\[
\omega\in A.
\]

Với xúc xắc:

\[
\Omega=\{1,2,3,4,5,6\},
\]

các biến cố có thể là:

| Phát biểu | Tập kết quả tương ứng |
|---|---|
| A: xuất hiện mặt chẵn | \(A=\{2,4,6\}\) |
| B: xuất hiện số lớn hơn 4 | \(B=\{5,6\}\) |
| C: xuất hiện mặt 3 | \(C=\{3\}\) |

Nếu gieo được 6, cả A và B cùng xảy ra, còn C không xảy ra. Một lần thực hiện chỉ có một kết quả sơ cấp theo mô hình, nhưng có thể làm nhiều biến cố cùng đúng.

### 3.1. Kết quả và biến cố một phần tử

Số \(3\) là một kết quả sơ cấp. Tập \(\{3\}\) là biến cố “kết quả bằng 3”. Hai đối tượng có liên hệ nhưng không đồng nhất về mặt tập hợp:

\[
3\in\Omega,
\qquad
\{3\}\subseteq\Omega.
\]

Sự phân biệt này hữu ích khi viết các phép toán và công thức xác suất chính xác.

### 3.2. Biến cố chắc chắn và biến cố bất khả

- \(\Omega\) là **biến cố chắc chắn**: mọi kết quả trong mô hình đều thuộc nó.
- \(\varnothing\) là **biến cố bất khả**: không kết quả nào thuộc nó.

Với xúc xắc sáu mặt, “ra số từ 1 đến 6” là \(\Omega\), còn “ra số 9” là \(\varnothing\).

Các tên gọi này phụ thuộc vào mô hình. Nếu cho phép xúc xắc dừng ở cạnh và ghi nhận đó là một kết quả riêng, không gian mẫu phải có thêm kết quả này; khi ấy “ra một số từ 1 đến 6” không còn bao quát toàn bộ không gian mẫu mở rộng.

### 3.3. Quan hệ bao hàm giữa biến cố

Nếu \(A\subseteq B\), mọi kết quả làm A xảy ra đều làm B xảy ra. Ta có thể diễn đạt:

\[
A\text{ xảy ra}\Longrightarrow B\text{ xảy ra}.
\]

Ví dụ:

\[
\{6\}\subseteq\{2,4,6\}.
\]

Ra mặt 6 kéo theo ra mặt chẵn; chiều ngược lại không đúng.

Hai biến cố bằng nhau nếu chúng chứa đúng cùng các kết quả, dù cách phát biểu bằng lời khác nhau. Chẳng hạn, với xúc xắc sáu mặt, “ra số chẵn lớn hơn 4” và “ra mặt 6” cùng biểu diễn tập \(\{6\}\).

## 4. Phép toán biến cố là phép toán tập hợp

Với:

\[
A=\{2,4,6\},\qquad B=\{5,6\},
\]

ta có những phép toán cơ bản sau.

| Phép toán | Ký hiệu | Điều kiện xảy ra | Kết quả trong ví dụ |
|---|---|---|---|
| Hợp | \(A\cup B\) | A hoặc B, kể cả cùng xảy ra | \(\{2,4,5,6\}\) |
| Giao | \(A\cap B\) | Cả A và B cùng xảy ra | \(\{6\}\) |
| Phần bù | \(A^c=\Omega\setminus A\) | A không xảy ra | \(\{1,3,5\}\) |
| Hiệu | \(A\setminus B\) | A xảy ra nhưng B không xảy ra | \(\{2,4\}\) |

Trong ngôn ngữ xác suất, “A hoặc B” thường là **hoặc bao hàm**, nên có chứa trường hợp cả hai cùng xảy ra. Nếu muốn nói đúng một trong hai xảy ra, dùng hiệu đối xứng:

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Trong ví dụ:

\[
A\triangle B=\{2,4,5\}.
\]

### 4.1. Biến cố xung khắc

Hai biến cố xung khắc, hay rời nhau, nếu:

\[
A\cap B=\varnothing.
\]

Chúng không thể cùng xảy ra trong một lần thực hiện. Ví dụ, “ra mặt chẵn” và “ra mặt lẻ” xung khắc trong phép gieo xúc xắc.

“Xung khắc” không đồng nghĩa với “độc lập”. Xung khắc mô tả giao của hai tập kết quả; độc lập là một quan hệ về xác suất, cần được xét bằng định nghĩa riêng. Chưa gán xác suất vẫn có thể kiểm tra hai biến cố có xung khắc hay không.

### 4.2. Phần bù phụ thuộc vào không gian mẫu

Nếu \(A=\{2,4\}\), biết riêng A chưa đủ để tính \(A^c\):

- Trong \(\Omega_1=\{1,2,3,4\}\), phần bù là \(\{1,3\}\).
- Trong \(\Omega_2=\{1,2,3,4,5,6\}\), phần bù là \(\{1,3,5,6\}\).

Vì vậy, khi đổi mô hình hoặc đổi phạm vi kết quả, phải kiểm tra lại các biến cố được định nghĩa bằng phép phủ định.

### 4.3. Định luật De Morgan và cách đọc điều kiện

\[
(A\cup B)^c=A^c\cap B^c,
\]

\[
(A\cap B)^c=A^c\cup B^c.
\]

“Không có lỗi ở bước 1 hoặc bước 2” có thể gây hiểu nhầm nếu viết bằng lời không rõ. Hãy đặt \(E_1\), \(E_2\) là biến cố có lỗi ở từng bước:

- Không bước nào có lỗi: \((E_1\cup E_2)^c=E_1^c\cap E_2^c\).
- Không phải cả hai bước đều có lỗi: \((E_1\cap E_2)^c=E_1^c\cup E_2^c\).

Hai điều kiện khác nhau. Điều kiện thứ hai vẫn chấp nhận một bước có lỗi.

## 5. Chuyển một quy trình nhiều bước thành không gian mẫu

Việc dùng tích Descartes giúp mô tả các kết quả có thứ tự. Nhưng không phải quy trình nào cũng có số bước cố định, và không phải mọi bộ đều hợp lệ.

### 5.1. Hai lần gieo xúc xắc

Nếu gieo một xúc xắc hai lần và ghi theo thứ tự:

\[
\Omega=\{1,2,3,4,5,6\}\times\{1,2,3,4,5,6\}.
\]

Kết quả \((i,j)\) nghĩa là lần đầu ra i, lần sau ra j. Có:

\[
|\Omega|=6\cdot6=36.
\]

Biến cố tổng bằng 7 là:

\[
A=\{(1,6),(2,5),(3,4),(4,3),(5,2),(6,1)\}.
\]

Có 36 kết quả có thứ tự, nhưng các tổng chỉ có 11 giá trị từ 2 đến 12. Không thể coi các tổng là đồng khả năng chỉ vì đã liệt kê được chúng.

### 5.2. Lấy có hoàn lại và không hoàn lại

Cho ba phần tử phân biệt A, B, C. Lấy hai lần và ghi thứ tự:

- **Có hoàn lại:** phần tử lấy lần đầu được trả lại trước lần hai. Không gian mẫu có \(3^2=9\) phần tử, gồm cả \((A,A)\), \((B,B)\), \((C,C)\).
- **Không hoàn lại:** không được lấy lại phần tử đầu. Không gian mẫu là:

\[
\Omega=\{(A,B),(A,C),(B,A),(B,C),(C,A),(C,B)\},
\]

có \(3\cdot2=6\) phần tử.

Nếu lấy không hoàn lại nhưng chỉ ghi tập hai phần tử được lấy, ta có mô hình:

\[
\Omega'=\{\{A,B\},\{A,C\},\{B,C\}\}.
\]

Việc bỏ thứ tự làm thay đổi cách biểu diễn kết quả. Phải xác định điều này trước khi dùng quy tắc đếm.

### 5.3. Quy trình dừng sớm

Một hệ thống gửi yêu cầu tối đa ba lần và dừng ngay khi thành công. Ký hiệu S là thành công, F là thất bại. Nếu kết quả ghi lại toàn bộ lịch sử thực sự đã thực hiện:

\[
\Omega=\{S,FS,FFS,FFF\}.
\]

Không dùng toàn bộ \(\{S,F\}^3\) cho cách ghi nhận này, vì hệ thống không thực hiện các lần thử sau khi đã thành công. Chuỗi `SSF`, chẳng hạn, không phải một lịch sử hợp lệ của quy trình dừng sớm.

Có thể xây dựng một mô hình khác ghi trước kết quả tiềm năng của cả ba lần, rồi chỉ quan sát tiền tố cho tới thành công. Mô hình đó có mức thông tin khác và cần được nêu rõ; không nên trộn hai cách ghi nhận trong cùng một phép đếm.

## 6. Ví dụ hoàn chỉnh: các biến cố trong cơ chế retry

Tiếp tục dùng:

\[
\Omega=\{S,FS,FFS,FFF\}.
\]

Đặt:

\[
A=\{FFS,FFF\}
\]

là biến cố “cần thực hiện lần thử thứ ba”, và:

\[
B=\{S,FS,FFS\}
\]

là biến cố “thành công trong tối đa ba lần”.

Ta suy ra:

| Biểu thức | Tập kết quả | Ý nghĩa |
|---|---|---|
| \(A\cap B\) | \(\{FFS\}\) | Thành công đúng ở lần thứ ba |
| \(A\setminus B\) | \(\{FFF\}\) | Đã dùng ba lần nhưng vẫn thất bại |
| \(A^c\) | \(\{S,FS\}\) | Dừng trước lần thử thứ ba |
| \(B^c\) | \(\{FFF\}\) | Không thành công sau ba lần |
| \(A\cup B\) | \(\Omega\) | Hoặc dùng lần ba, hoặc đã thành công |

Tại sao \(A\cup B=\Omega\)? Nếu không thành công, lịch sử duy nhất là `FFF`, thuộc A. Mọi lịch sử còn lại đều thuộc B. Đây là lập luận bằng phân trường hợp trên toàn bộ không gian mẫu.

Ta chưa cần biết khả năng thành công của từng lần để thực hiện các phép toán này. Tuy nhiên, để tính xác suất, chỉ biết bốn lịch sử trong \(\Omega\) là chưa đủ; không có lý do tự động gán mỗi lịch sử xác suất \(1/4\).

Ví dụ, `S` đòi hỏi một lần thành công, còn `FFS` đòi hỏi chuỗi hai lần thất bại rồi mới thành công. Các lịch sử có cấu trúc khác nhau và có thể có xác suất khác nhau.

## 7. Không gian mẫu hữu hạn, đếm được và liên tục

Không gian mẫu không luôn là một danh sách hữu hạn.

### 7.1. Không gian hữu hạn

Ví dụ: một lần gieo xúc xắc, hai lần tung đồng xu, lựa chọn một máy chủ từ một danh sách hữu hạn. Số kết quả hữu hạn cho phép liệt kê hoặc đếm bằng các quy tắc tổ hợp.

### 7.2. Không gian vô hạn đếm được

Giả sử tung đồng xu liên tiếp cho đến lần ngửa đầu tiên, không đặt giới hạn số lần. Nếu ghi số lần tung, một mô hình bao quát cả trường hợp không bao giờ có ngửa là:

\[
\Omega=\{1,2,3,\ldots\}\cup\{\infty\}.
\]

Ký hiệu \(\infty\) ở đây là nhãn cho trường hợp phép thử không kết thúc bằng một lần ngửa, không phải một số lần tung hữu hạn. Không được lặng lẽ bỏ trường hợp này chỉ vì một thí nghiệm thực tế chưa từng quan sát thấy nó.

Tùy giả định xác suất, một trường hợp không kết thúc có thể có xác suất 0 mà vẫn là một kết quả trong mô hình. Điều này khác với biến cố rỗng.

### 7.3. Không gian liên tục

Nếu mô hình hóa một giá trị được chọn trong khoảng \([0,1]\), có thể dùng:

\[
\Omega=[0,1].
\]

Một biến cố tự nhiên là:

\[
A=[0.2,0.5],
\]

nghĩa là kết quả nằm trong khoảng đó. Không thể dùng công thức “số kết quả thuận lợi chia tổng số kết quả” bằng cách đếm điểm như trong tập hữu hạn.

Ở mức tổng quát, mô hình xác suất còn chỉ định một họ \(\mathcal F\) những tập con được phép xét làm biến cố. Với không gian hữu hạn, có thể lấy \(\mathcal F=2^\Omega\), tức mọi tập con. Trong không gian liên tục, không nên mặc định mọi tập con đều được gán xác suất; các khoảng và những biến cố thông dụng được xây dựng từ chúng thuộc phạm vi quen thuộc. Bài này tập trung vào mô hình hữu hạn và các biến cố có mô tả trực tiếp.

## 8. Từ biến cố đến xác suất: cần thêm giả định phân bố

Không gian mẫu trả lời “có thể ghi nhận những kết quả nào”. Biến cố trả lời “ta quan tâm những kết quả nào”. **Xác suất** bổ sung mức độ khả năng của các biến cố đó.

Trong không gian mẫu hữu hạn, có thể gán trọng số \(p(\omega)\ge0\) cho từng kết quả sao cho:

\[
\sum_{\omega\in\Omega}p(\omega)=1.
\]

Khi đó:

\[
P(A)=\sum_{\omega\in A}p(\omega).
\]

Nếu tất cả \(n=|\Omega|\) kết quả đồng khả năng, mỗi kết quả có trọng số \(1/n\), và công thức rút gọn thành:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

Điều kiện **đồng khả năng** là bắt buộc cho công thức đếm này.

### 8.1. Cùng một không gian mẫu, nhiều phân bố

Với \(\Omega=\{N,S\}\), đồng xu cân bằng có thể được mô hình hóa bằng:

\[
p(N)=p(S)=\frac12.
\]

Một đồng xu lệch có thể được mô hình hóa bằng:

\[
p(N)=0.7,\qquad p(S)=0.3.
\]

Không gian mẫu giống nhau, nhưng xác suất biến cố \(\{N\}\) khác nhau. Mô tả các kết quả có thể xảy ra chưa xác định toàn bộ mô hình xác suất.

### 8.2. Gộp kết quả không giữ tính đồng khả năng

Với hai lần tung đồng xu cân bằng và độc lập, bốn kết quả có thứ tự `NN`, `NS`, `SN`, `SS` đều có xác suất \(1/4\). Nếu chỉ ghi số lần ngửa:

| Số lần ngửa | Các kết quả được gộp | Xác suất |
|---|---|---:|
| 0 | SS | \(1/4\) |
| 1 | NS, SN | \(1/2\) |
| 2 | NN | \(1/4\) |

Không gian \(\{0,1,2\}\) có ba phần tử nhưng không có phân bố đều. Việc gộp hai kết quả vào cùng giá trị 1 làm giá trị đó có xác suất lớn hơn hai giá trị còn lại.

### 8.3. Xác suất 0 và biến cố bất khả

Biến cố bất khả là tập rỗng và luôn có xác suất 0. Chiều ngược lại không đúng trong mọi mô hình: xác suất 0 chưa chắc đồng nghĩa với tập rỗng.

Ví dụ, trong mô hình liên tục đều trên \([0,1]\), một điểm riêng lẻ như \(\{0.5\}\) có xác suất 0 nhưng vẫn là tập không rỗng. Vì thế, nên giữ riêng hai phát biểu “không có kết quả nào thỏa điều kiện” và “biến cố có xác suất bằng 0”.

## 9. Quy trình xây dựng mô hình trước khi tính toán

Có thể thực hiện theo năm bước:

1. **Mô tả phép thử:** thao tác, số bước hoặc điều kiện dừng, đối tượng được chọn.
2. **Chọn cách ghi nhận:** có ghi thứ tự không, có phân biệt từng phần tử không, có giữ loại lỗi không.
3. **Xây dựng \(\Omega\):** kiểm tra không bỏ sót kết quả và không đưa vào lịch sử trái với quy trình.
4. **Viết biến cố thành tập hoặc điều kiện thành viên:** xác định rõ khi nào \(\omega\in A\).
5. **Nêu giả định xác suất khi cần tính:** đồng khả năng, tính cân bằng, cơ chế chọn, hoặc phân bố khác.

Trong một bài toán băm vào m ô, chẳng hạn, việc đặt \(\Omega=\{0,1,\ldots,m-1\}\) chỉ nói đầu ra là chỉ số ô. Muốn dùng xác suất \(1/m\) cho từng ô, phải có thêm giả định hoặc lập luận về phân bố đầu ra của hàm băm đối với nguồn khóa đang xét.

Nếu phát hiện một câu hỏi không thể biểu diễn từ thông tin đã ghi, cần tăng độ chi tiết của mô hình. Chỉ ghi “thành công/thất bại” sẽ không trả lời được “thất bại do timeout hay do xác thực?”.

## 10. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Bỏ qua thứ tự dù phép thử ghi thứ tự | Gộp những kết quả cần phân biệt | Dùng bộ có thứ tự |
| Đếm mọi chuỗi độ dài cố định cho quy trình dừng sớm | Thêm các lịch sử không thực sự được thực hiện | Viết rõ quy tắc dừng |
| Coi các kết quả đều có xác suất bằng nhau | Không gian mẫu chưa quyết định phân bố | Nêu giả định đồng khả năng riêng |
| Dùng tập kết quả đã quan sát làm \(\Omega\) | Loại nhầm các khả năng chưa xuất hiện trong dữ liệu | Xây dựng \(\Omega\) từ mô hình phép thử |
| Hiểu “hoặc” là chỉ đúng một trường hợp | Bỏ phần giao của hai biến cố | Dùng hợp hoặc hiệu đối xứng theo đúng ý nghĩa |
| Tính phần bù mà không xác định \(\Omega\) | Không biết phạm vi của phép phủ định | Ghi không gian mẫu trước |
| Đồng nhất xung khắc với độc lập | Trộn quan hệ tập hợp với quan hệ xác suất | Kiểm tra từng khái niệm bằng định nghĩa riêng |
| Gọi mọi biến cố xác suất 0 là bất khả | Sai trong mô hình liên tục và một số mô hình khác | Phân biệt tập rỗng với tập có xác suất 0 |

## 11. Bài tập tự kiểm tra

### Bài 1: Viết không gian mẫu

Chọn hai ký tự liên tiếp từ tập \(\{A,B\}\), mỗi lần đều có thể chọn lại ký tự trước. Ghi thứ tự. Hãy viết \(\Omega\) và biến cố hai ký tự khác nhau.

**Lời giải:**

\[
\Omega=\{AA,AB,BA,BB\},\qquad D=\{AB,BA\}.
\]

Chưa thể kết luận \(P(D)=1/2\) nếu chưa biết cơ chế chọn. Kết quả \(1/2\) đúng khi bốn chuỗi đồng khả năng, chẳng hạn mỗi lần chọn đều và độc lập.

### Bài 2: Tính các phép toán biến cố

Gieo một xúc xắc, đặt \(A=\{1,2,3\}\), \(B=\{3,4,5\}\). Tìm \(A\cup B\), \(A\cap B\), \(A\setminus B\) và \(B^c\).

**Lời giải:**

\[
A\cup B=\{1,2,3,4,5\},\quad A\cap B=\{3\},
\]

\[
A\setminus B=\{1,2\},\qquad B^c=\{1,2,6\}.
\]

### Bài 3: Dịch điều kiện bằng lời

Tung đồng xu ba lần. Viết biến cố “có ít nhất một lần ngửa” và phần bù của nó mà không liệt kê toàn bộ tám kết quả.

**Lời giải:** Dùng \(\Omega=\{N,S\}^3\). Nếu A là biến cố có ít nhất một lần ngửa thì:

\[
A^c=\{SSS\},\qquad A=\Omega\setminus\{SSS\}.
\]

“At least one” được biểu diễn thuận tiện bằng phần bù của “không có lần nào”.

### Bài 4: Kiểm tra mô hình đếm

Tung đồng xu hai lần, chỉ ghi số lần ngửa. Một người nói “có ba kết quả 0, 1, 2 nên mỗi kết quả có xác suất \(1/3\)”. Lập luận thiếu điều gì?

**Lời giải:** Thiếu giả định hoặc chứng minh ba giá trị đồng khả năng. Nếu hai lần tung cân bằng và độc lập, giá trị 1 gộp hai kết quả `NS`, `SN`, còn 0 và 2 mỗi giá trị chỉ gộp một kết quả. Xác suất tương ứng là \(1/4,1/2,1/4\).

### Bài 5: Quy trình thử lại

Với \(\Omega=\{S,FS,FFS,FFF\}\), hãy viết biến cố “thực hiện ít nhất hai lần” và biến cố “thành công trước lần ba”. Hai biến cố này có xung khắc không?

**Lời giải:**

\[
C=\{FS,FFS,FFF\},\qquad D=\{S,FS\}.
\]

Không xung khắc vì \(C\cap D=\{FS\}\). Lịch sử `FS` vừa dùng hai lần, vừa thành công trước lần ba.

### Bài 6: Mức chi tiết của kết quả

Một chương trình chỉ lưu số lần thử trước khi dừng trong cơ chế retry tối đa ba lần. Từ dữ liệu “đã thực hiện ba lần”, có biết yêu cầu cuối cùng thành công hay thất bại không?

**Lời giải:** Không. Hai lịch sử `FFS` và `FFF` đều được gộp thành số lần thử bằng 3. Muốn trả lời câu hỏi về thành công, cần ghi thêm trạng thái cuối hoặc giữ toàn bộ lịch sử.

## 12. Các điểm cần ghi nhớ

Phép thử mô tả quy trình; kết quả sơ cấp mô tả một đầu ra hoàn chỉnh ở mức chi tiết đã chọn; không gian mẫu chứa mọi kết quả của mô hình. Biến cố là điều kiện được biểu diễn bằng một tập kết quả, và nó xảy ra khi kết quả thực tế thuộc tập đó.

Hợp, giao, phần bù và hiệu của biến cố chính là những phép toán tập hợp. Nhờ đó, phát biểu bằng lời có thể được chuyển thành ký hiệu để kiểm tra chính xác, đặc biệt với các điều kiện “hoặc”, “và”, “ít nhất một” và “không xảy ra”.

Xây dựng được không gian mẫu chưa đồng nghĩa với biết xác suất. Trước khi dùng phép đếm để tính tỉ lệ, cần xác định cơ chế ngẫu nhiên và kiểm tra giả định đồng khả năng. Một mô hình rõ ràng là điều kiện để những tính toán xác suất về sau có ý nghĩa.