# Mối liên hệ giữa thông tin, xác suất và lựa chọn biểu diễn

Cùng một kết quả có thể được lưu bằng một số nguyên, một chuỗi bit, một nhãn văn bản hoặc một bản ghi có nhiều trường. Các cách biểu diễn có kích thước khác nhau, nhưng không phải mọi khác biệt về số byte đều tương ứng một khác biệt về lượng thông tin.

Để phân tích rõ, cần tách ba lớp: **những kết quả được mô hình phân biệt, xác suất của chúng, và cách ánh xạ chúng thành dữ liệu**. Tập kết quả quyết định cần phân biệt điều gì; xác suất quyết định bất định trung bình; biểu diễn quyết định cách giữ, bỏ hoặc mã hóa những khác biệt đó.

## 1. Tập kết quả, phân phối và hàm biểu diễn

Cho biến ngẫu nhiên X nhận giá trị trong một tập hữu hạn \(\mathcal X\), với PMF:

\[
p(x)=P(X=x).
\]

Một lựa chọn biểu diễn có thể được mô tả bằng hàm:

\[
R=f(X).
\]

Cần trả lời ba câu hỏi riêng:

| Lớp của bài toán | Câu hỏi |
|---|---|
| Tập kết quả | Những giá trị nào được xem là khác nhau? |
| Phân phối | Mỗi giá trị xuất hiện với xác suất nào? |
| Hàm biểu diễn | Giá trị nào được giữ riêng, giá trị nào bị gộp? |

Ví dụ, nếu X là kết quả hai lần tung đồng xu có thứ tự, tập giá trị là \(\{NN,NS,SN,SS\}\). Nếu R chỉ ghi số lần ngửa, NS và SN được gộp cùng một giá trị. Nếu R gán bốn chuỗi một nhãn số riêng, không có sự gộp nào.

Sự khác biệt giữa hai cách biểu diễn này không chỉ là định dạng. Một cách giữ được toàn bộ X; cách kia bỏ mất một phần thứ tự của kết quả.

## 2. Đếm khả năng và số bit cố định

Một chuỗi nhị phân dài b có \(2^b\) giá trị. Nếu cần biểu diễn m đối tượng phân biệt bằng các chuỗi cùng độ dài, phải có:

\[
2^b\ge m.
\]

Do đó:

\[
\boxed{b\ge\lceil\log_2m\rceil.}
\]

Đây là cận đếm, có thể chứng minh bằng nguyên lý chuồng bồ câu: nếu số chuỗi ít hơn số đối tượng, ít nhất hai đối tượng nhận cùng một chuỗi, làm việc khôi phục chính xác bất khả.

Ví dụ:

| Số giá trị cần phân biệt | Số bit cố định ít nhất |
|---|---:|
| 2 | 1 |
| 3 | 2 |
| 8 | 3 |
| 10 | 4 |
| 256 | 8 |

Cận này chưa dùng xác suất. Dù một trong m giá trị rất hiếm, mã cố định vẫn phải dành đủ chuỗi để phân biệt tất cả những giá trị cần hỗ trợ.

Cũng cần biết đơn vị của đối tượng. Biểu diễn một ký hiệu trong bảng 256 phần tử và biểu diễn một thông điệp dài 256 ký hiệu là hai bài toán đếm khác nhau.

## 3. Xác suất chuyển số khả năng thành bất định trung bình

Lượng tự thông tin của một giá trị x có \(p(x)>0\) là:

\[
I(x)=-\log_2p(x).
\]

Một kết quả hiếm có lượng tự thông tin lớn hơn một kết quả thường gặp. Entropy là trung bình theo phân phối:

\[
\boxed{H(X)=-\sum_xp(x)\log_2p(x).}
\]

Dùng quy ước \(0\log_20=0\). Đơn vị là bit.

Nếu có m giá trị xác suất dương:

\[
0\le H(X)\le\log_2m.
\]

Cận trên đạt khi các giá trị đồng khả năng. Cùng một tập kết quả có thể có nhiều mức bất định tùy phân bố xác suất.

### 3.1. Ví dụ cùng bốn nhãn, khác phân phối

Xét hai nguồn trên \(\{A,B,C,D\}\):

\[
P_1=(1/4,1/4,1/4,1/4),
\]

\[
P_2=(1/2,1/4,1/8,1/8).
\]

Nguồn thứ nhất có entropy 2 bit; nguồn thứ hai có:

\[
H(P_2)=\frac12\cdot1+\frac14\cdot2
+\frac18\cdot3+\frac18\cdot3=1.75\text{ bit}.
\]

Cả hai vẫn cần ít nhất 2 bit nếu mã từng ký hiệu bằng độ dài cố định. Nhưng xác suất lệch của nguồn thứ hai cho phép tận dụng mã có độ dài thay đổi để giảm độ dài trung bình.

Entropy không bằng số byte mà một cấu trúc dữ liệu cụ thể đang chiếm. Nó là đặc trưng của phân phối trên những kết quả được phân biệt.

## 4. Biểu diễn mất mát và không mất mát

### 4.1. Hàm một-một giữ khả năng phân biệt

Nếu f một-một trên những giá trị X có xác suất dương, biết R bằng f(X) cho phép khôi phục X bằng hàm ngược trên ảnh của f. Ta gọi biểu diễn đó là không mất mát trong phạm vi mô hình.

Các xác suất chỉ được đổi nhãn, nên:

\[
\boxed{H(R)=H(X).}
\]

Ví dụ, thay A, B, C, D bằng các số 0, 1, 2, 3 là một đổi nhãn nếu bảng quy ước đã biết. Lưu các số ấy trong một kiểu dữ liệu nhiều byte không tự làm entropy của nguồn tăng.

Nếu muốn khôi phục cả những giá trị bị mô hình gán xác suất 0, cần yêu cầu một-một trên toàn bộ tập giá trị được phép theo đặc tả. Tính chất gần như chắc chắn trong mô hình và yêu cầu đúng cho mọi đầu vào của chương trình không nên bị đồng nhất.

### 4.2. Hàm nhiều-một gộp các kết quả

Nếu f gộp những giá trị X khác nhau, R có thể không đủ để khôi phục X. PMF của R là:

\[
P(R=r)=\sum_{x:f(x)=r}p(x).
\]

Một kết quả cơ bản là:

\[
\boxed{H(R)\le H(X).}
\]

Để thấy chính xác phần bất định mất đi, dùng entropy có điều kiện và quy tắc chuỗi. Vì R được xác định từ X:

\[
H(R\mid X)=0.
\]

Do đó:

\[
\boxed{H(X)=H(R)+H(X\mid R).}
\]

Phần \(H(X\mid R)\) là bất định còn lại về X khi chỉ biết biểu diễn R. Nếu nó dương, không thể suy ra toàn bộ X từ R trong mô hình.

Đây là kết quả cho biến rời rạc hữu hạn và hàm xác định. Nếu phép biểu diễn còn dùng một nguồn ngẫu nhiên riêng, phải đưa nguồn ấy vào mô hình; không được áp dụng nguyên lập luận \(H(R\mid X)=0\).

## 5. Ví dụ trung tâm: bỏ thứ tự hai lần tung đồng xu

Tung đồng xu cân bằng hai lần độc lập, ghi thứ tự:

\[
X\in\{NN,NS,SN,SS\},
\]

mỗi kết quả xác suất \(1/4\). Vì vậy:

\[
H(X)=2\text{ bit}.
\]

Đặt R là số lần ngửa:

| X | R |
|---|---:|
| NN | 2 |
| NS | 1 |
| SN | 1 |
| SS | 0 |

Phân phối của R là:

\[
P(R=0)=\frac14,\quad
P(R=1)=\frac12,\quad
P(R=2)=\frac14.
\]

Do đó:

\[
\boxed{H(R)=1.5\text{ bit}.}
\]

Biết R bằng 0 hoặc 2 xác định hoàn toàn X. Biết R bằng 1 vẫn còn hai kết quả NS, SN đồng khả năng, tạo 1 bit bất định trong nhóm ấy. Lấy trung bình:

\[
H(X\mid R)=\frac12\cdot1=0.5\text{ bit}.
\]

Quy tắc chuỗi cho:

\[
2=1.5+0.5.
\]

### 5.1. Giữ phần thứ tự còn thiếu bằng một trường bổ sung

Có thể biểu diễn R bằng mã tiền tố:

```text
R = 1 -> 0
R = 0 -> 10
R = 2 -> 11
```

Độ dài trung bình bằng 1.5 bit. Nếu R bằng 1, thêm một bit để phân biệt NS với SN; nếu R bằng 0 hoặc 2, không cần thêm bit thứ tự.

Bit bổ sung được dùng với xác suất \(1/2\), nên độ dài trung bình tăng 0.5 bit. Tổng trở lại 2 bit, đúng bằng entropy của kết quả có thứ tự.

Không có việc khôi phục miễn phí phần thông tin đã bỏ. Biểu diễn ngắn hơn do gộp kết quả chỉ phù hợp khi câu hỏi ứng dụng không còn cần phân biệt những kết quả ấy, hoặc khi phần còn thiếu được cung cấp từ nguồn khác.

## 6. Mã thay đổi độ dài theo xác suất

Với nguồn xác suất \(1/2,1/4,1/8,1/8\), chọn:

| Ký hiệu | Mã cố định | Mã tiền tố biến độ dài |
|---|---|---|
| A | `00` | `0` |
| B | `01` | `10` |
| C | `10` | `110` |
| D | `11` | `111` |

Cả hai bảng đều không mất mát khi quy tắc được biết. Mã cố định dùng 2 bit mỗi ký hiệu; mã tiền tố có trung bình 1.75 bit.

Một số ký hiệu hiếm phải dùng 3 bit, nhiều hơn mã cố định. Phần tiết kiệm trung bình đến từ ký hiệu thường gặp dùng từ ngắn. Không có yêu cầu mọi ký hiệu đều được nén ngắn hơn.

Với một mã nhị phân tiền tố, các độ dài \(\ell_i\) phải thỏa Kraft:

\[
\sum_i2^{-\ell_i}\le1.
\]

Điều kiện này ngăn việc gán quá nhiều từ ngắn khiến giải mã nhập nhằng. Xác suất nguồn xác định cách chọn và gán độ dài có lợi; cây mã xác định những độ dài nào cùng tồn tại được.

Với một nguồn hữu hạn có ít nhất hai ký hiệu xác suất dương, có thể chọn mã tiền tố với độ dài trung bình L thỏa:

\[
\boxed{H(X)\le L<H(X)+1.}
\]

Đây là một cận trung bình trong mô hình ký hiệu đã biết. Chi phí truyền bảng mã, thông tin độ dài thông điệp hoặc căn chỉnh byte là các phần khác của một định dạng thực tế.

## 7. Cùng dữ liệu, mô hình xác suất khác cho đánh giá khác

Lượng thông tin không chỉ phụ thuộc chuỗi bit nhìn thấy mà còn phụ thuộc mô hình dùng để gán xác suất.

Một chuỗi toàn bit 0 có thể rất bình thường với nguồn luôn phát 0, nhưng hiếm với nguồn bit cân bằng độc lập. Nếu chuỗi có n bit:

- Theo nguồn hằng 0, xác suất chuỗi bằng 1 và tự thông tin bằng 0.
- Theo nguồn cân bằng độc lập, xác suất bằng \(2^{-n}\) và tự thông tin bằng n bit.

Tự thông tin của một kết quả cụ thể khác entropy của nguồn. Một kết quả hiếm không tự làm entropy trung bình lớn nếu gần như toàn bộ xác suất vẫn tập trung ở những kết quả dễ dự đoán.

Khi dữ liệu thực theo P nhưng biểu diễn xác suất được thiết kế theo Q, mất mát logarit trung bình lý tưởng là:

\[
H(P,Q)=-\sum_xp(x)\log_2q(x).
\]

Trên bảng hữu hạn với Q dương nơi P dương:

\[
\boxed{H(P,Q)=H(P)+D_{\mathrm{KL}}(P\Vert Q).}
\]

Độ phân kỳ KL không âm mô tả phần tăng thêm do mô hình không khớp. Nếu Q gán 0 cho một kết quả P có thể tạo ra, phần mất mát lý tưởng trở thành vô hạn.

Do đó, lựa chọn một mã hoặc một mô hình dự đoán còn gắn với giả định xác suất. Cùng một cách mã hóa có thể hiệu quả cho một nguồn và kém hiệu quả cho nguồn khác.

## 8. Thông tin phụ làm thay đổi điều cần truyền

Giả sử người nhận đã biết Y. Bất định trung bình còn lại về X là entropy có điều kiện:

\[
H(X\mid Y).
\]

Ta có:

\[
H(X\mid Y)\le H(X).
\]

Phần giảm trung bình là thông tin tương hỗ:

\[
\boxed{I(X;Y)=H(X)-H(X\mid Y).}
\]

Nếu Y bằng X, người nhận đã có toàn bộ giá trị cần biết:

\[
H(X\mid Y)=0.
\]

Không cần truyền lại giá trị X chỉ để người nhận biết nó, trong mô hình bỏ qua các yêu cầu khác như xác nhận tính toàn vẹn. Nhưng nếu Y chưa được chia sẻ và phải truyền cả Y, chi phí của nó không biến mất:

\[
H(X,Y)=H(Y)+H(X\mid Y).
\]

### 8.1. Bảng từ điển và quy ước chung

Một nhãn ngắn có thể đại diện cho một đối tượng dài khi hai bên cùng biết bảng tra. Chỉ số 5 có thể xác định một cấu hình phức tạp trong bảng đã thống nhất.

Không nên chỉ đếm số bit của chỉ số rồi kết luận toàn bộ đối tượng đã được biểu diễn mà không cần chi phí quy ước. Câu hỏi là bảng đã có sẵn, được dùng lại bao nhiêu lần hay phải gửi cùng thông điệp.

Tương tự, nếu một chuỗi được tạo xác định từ seed và thuật toán đã biết, seed có thể đủ để tái tạo nó. Tuy nhiên, khi seed lấy từ một tập nhỏ, tập những chuỗi có thể sinh cũng bị giới hạn. Số bit đầu ra lớn không tự bảo đảm entropy bằng số bit đầu ra.

Bất định cần được xác định tương đối với thông tin mà bên nhận hoặc bên dự đoán đang có, không chỉ tương đối với độ dài bản ghi đang lưu.

## 9. Biểu diễn chuỗi cần giữ cấu trúc phụ thuộc

Một nguồn chọn bit đầu U cân bằng rồi phát chuỗi xen kẽ:

```text
U = 0: 0101010101...
U = 1: 1010101010...
```

Mỗi vị trí có phân phối 0/1 cân bằng và entropy riêng 1 bit. Nhưng toàn bộ đoạn dài n chỉ có hai khả năng, nên entropy chung bằng 1 bit.

Một mô hình chỉ dùng tần suất từng ký hiệu có thể bỏ qua cấu trúc này. Một biểu diễn biết quy tắc xen kẽ chỉ cần thông tin về pha đầu cùng độ dài đoạn nếu độ dài chưa được biết.

Tổng quát:

\[
\boxed{
H(X_1,\ldots,X_n)
=\sum_{i=1}^{n}H(X_i\mid X_1,\ldots,X_{i-1}).
}
\]

Nếu các ký hiệu độc lập, mỗi điều kiện lịch sử không làm đổi phân phối và entropy chung bằng tổng entropy riêng. Nếu có phụ thuộc, các điều kiện có thể làm bất định giảm.

Lựa chọn biểu diễn ngữ cảnh hoặc sai phân có thể làm cấu trúc đó dễ được một bộ mã sử dụng hơn. Nếu phép biến đổi là một-một và lưu đủ điều kiện ban đầu, nó không làm entropy chung tự giảm; nó sắp xếp thông tin theo cách thuận lợi hơn cho mô hình mã hóa đang dùng.

Ví dụ, biểu diễn một dãy số bằng giá trị đầu và các hiệu liên tiếp có thể không mất mát. Bỏ cả giá trị đầu mà chỉ lưu hiệu thì thường mất phần mức gốc của dãy. Điều kiện ban đầu là một phần của thông tin cần giữ.

## 10. Độ chính xác biểu diễn số thực là một quyết định mô hình

Một giá trị liên tục có thể nhận vô hạn không đếm được giá trị. Không thể gán cho từng số thực trong một khoảng một chuỗi bit hữu hạn khác nhau, vì tập mọi chuỗi bit hữu hạn chỉ đếm được.

Biểu diễn hữu hạn trong máy tính vì vậy thường giữ một mức chính xác, một tập giá trị đặc biệt hoặc một mô tả sinh giá trị, thay vì phân biệt chính xác mọi số thực tùy ý.

### 10.1. Lượng tử hóa một giá trị đều

Cho U đều trên \([0,1)\). Chia thành 256 khoảng bằng nhau và ghi:

\[
R=\lfloor256U\rfloor\in\{0,1,\ldots,255\}.
\]

Mỗi giá trị R có xác suất \(1/256\), nên:

\[
H(R)=8\text{ bit}.
\]

Nếu tái tạo bằng \(\widehat U=R/256\), sai số thỏa:

\[
0\le U-\widehat U<\frac1{256}.
\]

Biểu diễn này giữ nhãn của khoảng chứa U, không giữ vị trí chính xác bên trong khoảng. Chia mịn hơn giữ thêm khả năng phân biệt và thường đòi hỏi nhiều bit hơn.

Nếu chia thành \(2^b\) khoảng bằng nhau, ta có b bit entropy cho biến nhãn trong mô hình đều. Con số b gắn với độ phân giải đã chọn, không phải một entropy rời rạc cố hữu của số thực ban đầu.

### 10.2. Đổi đơn vị khác thay độ chính xác

Nếu U đo bằng giây và đổi V bằng \(1000U\) để dùng mili giây, đây là phép đổi đơn vị một-một. Nếu đổi cả ranh giới khoảng tương ứng, nhãn lượng tử hóa và xác suất không thay đổi.

Ngược lại, giữ nguyên con số độ rộng khoảng nhưng thay đơn vị từ giây sang mili giây làm thay đổi độ phân giải thực tế. Khi đó ta đang thay cách phân biệt kết quả, không chỉ đổi tên đơn vị.

Entropy vi phân của một mật độ liên tục có những quy tắc đổi thang khác entropy rời rạc. Không nên thay mật độ vào công thức của PMF rồi diễn giải ngay thành số bit lưu chính xác từng số thực.

## 11. Mất mát thông tin phải gắn với nhiệm vụ

Biểu diễn nhiều-một không nhất thiết là lựa chọn sai. Nếu nhiệm vụ chỉ cần biết một nhiệt độ có vượt ngưỡng hay không, lưu chỉ báo có thể phù hợp hơn lưu toàn bộ độ chính xác đo được.

Đặt:

\[
R=\mathbf 1_{\{X>c\}}.
\]

Biết R đủ trả lời câu hỏi vượt ngưỡng, nhưng không đủ trả lời X lớn hơn c bao nhiêu. Biểu diễn này giữ đúng một loại truy vấn và bỏ những khác biệt không được yêu cầu.

Điều cần nêu là:

- Những câu hỏi nào cần được trả lời sau khi lưu?
- Có cần khôi phục X hay chỉ một hàm của X?
- Sai lệch bao nhiêu được phép và theo thước đo nào?
- Các trường hợp biên hoặc giá trị hiếm có quan trọng không?

Hai phép gộp có cùng entropy chưa chắc có cùng giá trị cho nhiệm vụ. Một phép gộp có thể giữ đúng nhãn cần dự đoán, phép khác có thể làm mất nhãn đó nhưng giữ một chi tiết không cần thiết.

Trong nén mất mát, cần bổ sung một thước đo độ méo, chẳng hạn sai số tuyệt đối hoặc bình phương, rồi đánh giá đánh đổi giữa lượng dữ liệu và chất lượng tái tạo. Chỉ biết entropy của biểu diễn chưa mô tả chất lượng theo mọi nhiệm vụ.

Cũng không nên coi mất thông tin số học là mất ý nghĩa theo mọi cách hiểu. Lý thuyết thông tin đo khả năng phân biệt theo mô hình xác suất; ý nghĩa ứng dụng cần một đặc tả riêng.

## 12. Biểu diễn ít bit và tính toán nhanh là hai tiêu chí

Một cấu trúc dữ liệu có thể dùng nhiều bit hơn cận thông tin để hỗ trợ truy cập nhanh, cập nhật đơn giản hoặc giải mã cục bộ. Phần dư biểu diễn không nhất thiết là vô ích.

Ví dụ, một đồ thị vô hướng đơn trên n đỉnh có nhãn có:

\[
M=\binom n2
\]

cặp đỉnh có thể tạo cạnh. Có thể biểu diễn đồ thị bằng vectơ M bit, mỗi bit cho biết một cạnh có tồn tại không.

Nếu mọi tập cạnh đều đồng khả năng, có \(2^M\) đồ thị và entropy bằng M bit. Biểu diễn bit tương ứng khớp với cận đếm cho mô hình đó.

Nếu biết đồ thị có đúng k cạnh, số khả năng chỉ còn:

\[
\binom Mk.
\]

Trong mô hình đều trên những đồ thị ấy, entropy là:

\[
H(G)=\log_2\binom Mk.
\]

Thông tin “đúng k cạnh” làm thay đổi tập khả năng và cận biểu diễn. Một cách lưu danh sách các chỉ số cạnh có thể thuận lợi cho đồ thị thưa; một ma trận hoặc vectơ bit có thể thuận lợi cho truy vấn tồn tại cạnh. Sự khác biệt về tốc độ truy cập không được quyết định chỉ bởi entropy.

Để so sánh các cách lưu, cần tách:

| Tiêu chí | Nội dung |
|---|---|
| Tính đúng | Có giữ được những đồ thị cần biểu diễn không? |
| Dung lượng | Số bit thực tế, gồm chỉ mục và thông tin phụ |
| Hiệu quả xác suất | Độ dài trung bình theo phân phối đồ thị nào? |
| Chi phí thao tác | Truy vấn, cập nhật và giải mã mất bao lâu? |

Một phép mã hóa gần cận thông tin có thể tốn nhiều công để giải mã. Cận về dung lượng không tự tạo một thuật toán có thời gian tối ưu.

## 13. Lựa chọn có thể quan sát tạo cận dưới cho thuật toán

Thông tin còn liên hệ với mô hình quyết định của thuật toán. Một cây quyết định nhị phân sâu tối đa h có nhiều nhất \(2^h\) lá. Nếu thuật toán phải phân biệt m trường hợp có kết luận khác nhau, nó cần ít nhất m lá, nên:

\[
\boxed{h\ge\lceil\log_2m\rceil.}
\]

Ví dụ, trong mô hình sắp xếp bằng so sánh các khóa phân biệt, có \(n!\) thứ tự đầu vào cần xử lý. Mỗi phép so sánh có hai kết quả vì không có khóa bằng nhau. Một cây quyết định đúng phải phân biệt đủ các thứ tự, nên số so sánh trường hợp xấu nhất ít nhất:

\[
\lceil\log_2(n!)\rceil.
\]

Với n chẵn và đủ lớn:

\[
n!\ge\left(\frac n2\right)^{n/2},
\]

nên cận tăng ít nhất theo \(\Omega(n\log n)\). Các trường hợp n còn lại có cùng bậc tăng trưởng.

Đây là cận trong **mô hình so sánh**. Nó không tự áp dụng cho thuật toán sử dụng cấu trúc khác của khóa, như truy cập chữ số hoặc một miền số nguyên đã giới hạn, vì những thao tác đó có mô hình quan sát khác.

Nếu các trường hợp có xác suất khác nhau, độ sâu lá trung bình còn liên hệ với entropy của phân phối trường hợp. Một cây không nhất thiết nên cân bằng theo số lá khi mục tiêu là trung bình theo một phân bố lệch.

Cận thông tin vì vậy luôn cần nêu hai phần: phải phân biệt những khả năng nào, và mỗi thao tác được phép thu nhận loại kết quả nào.

## 14. Quy trình lựa chọn và đánh giá biểu diễn

Có thể thực hiện theo trình tự:

1. **Định nghĩa đối tượng:** ký hiệu, thông điệp, đồ thị, giá trị đo hay lịch sử thực hiện?
2. **Nêu phạm vi cần phân biệt:** những khác biệt nào ảnh hưởng câu hỏi sau này?
3. **Chọn mô hình xác suất:** đã biết, ước lượng từ dữ liệu hay chỉ có một cận đếm?
4. **Viết hàm biểu diễn:** một-một hay nhiều-một; có dùng ngẫu nhiên bổ sung không?
5. **Nêu thông tin chia sẻ:** bảng mã, seed, trạng thái trước, độ dài hoặc điều kiện ban đầu.
6. **Đánh giá dung lượng:** cố định, trung bình hay trường hợp xấu nhất; có tính chi phí mô tả quy tắc không?
7. **Đánh giá mất mát và thao tác:** khôi phục chính xác, sai số cho phép, truy vấn và cập nhật.
8. **Kiểm tra kết luận:** đang nói về bất định, kích thước lưu trữ, thời gian tính hay giá trị ứng dụng?

Nếu dùng tần suất dữ liệu để tính entropy hoặc chọn mô hình Q, cần phân biệt phân phối thực nghiệm với phân phối nguồn thật. Một giá trị chưa quan sát có thể vẫn có xác suất dương; các phụ thuộc theo thời gian có thể không xuất hiện trong bảng một ký hiệu.

Không nên chọn một con số entropy rồi dùng nó trả lời đồng thời mọi câu hỏi về nén, dự đoán, độ đúng và tốc độ. Mỗi kết luận cần được nối với đúng đối tượng và điều kiện.

## 15. Các lỗi thường gặp

| Lỗi | Vấn đề | Cách sửa |
|---|---|---|
| Đồng nhất số byte đang lưu với entropy | Cấu trúc có thể chứa quy ước, dư thừa hoặc hỗ trợ thao tác | Tách phân phối khỏi định dạng cụ thể |
| Chỉ đếm số giá trị rồi coi chúng đồng khả năng | Tập khả năng chưa xác định phân phối | Nêu trọng số xác suất riêng |
| Gộp kết quả rồi vẫn yêu cầu khôi phục đầy đủ | Hàm nhiều-một đã bỏ khả năng phân biệt | Giữ thông tin bổ sung hoặc đổi yêu cầu |
| Coi mã không mất mát có thể làm mọi từ đều ngắn hơn | Một số từ phải dài hơn để từ khác ngắn hơn | Xét trung bình và ràng buộc giải mã |
| Quên bảng từ điển hoặc seed là thông tin phụ | Chỉ số ngắn phụ thuộc quy ước đã biết | Nêu rõ chi phí đã chia sẻ hoặc phải truyền |
| Nhân entropy biên với độ dài chuỗi có phụ thuộc | Bỏ bất định có điều kiện theo lịch sử | Dùng entropy chung và quy tắc chuỗi |
| Nhầm đổi đơn vị với đổi độ phân giải | Thay ranh giới phân biệt kết quả | Đổi cả đơn vị và mức chính xác nhất quán |
| Coi entropy thấp là chất lượng nhiệm vụ cao | Mất thông tin có thể đúng hoặc sai mục tiêu | Định nghĩa truy vấn và mức méo cho phép |
| Coi ít bit luôn đồng nghĩa thao tác nhanh | Dung lượng và thời gian là hai tiêu chí | Phân tích cả cấu trúc truy cập và giải mã |
| Áp cận cây quyết định cho mọi thuật toán | Cận phụ thuộc mô hình thao tác | Nêu loại quan sát được phép của mỗi bước |

## 16. Bài tập tự kiểm tra

### Bài 1: Cận đếm

Cần biểu diễn 20 trạng thái bằng chuỗi nhị phân cùng độ dài. Số bit ít nhất là bao nhiêu? Biết một trạng thái rất thường gặp có tự làm cận này giảm không?

**Lời giải:** Cần \(\lceil\log_220\rceil=5\) bit. Với yêu cầu độ dài cố định và vẫn hỗ trợ đủ 20 trạng thái, xác suất lệch không làm cận đếm giảm.

### Bài 2: Đổi nhãn

X đều trên ba nhãn A, B, C. R thay chúng bằng 10, 20, 1000 theo ánh xạ một-một. Entropy có đổi không? Phương sai có phải đại lượng luôn được giữ không?

**Lời giải:** Entropy giữ nguyên \(\log_23\) bit vì chỉ đổi nhãn xác suất. Khoảng cách số học của nhãn có thể thay đổi, nên phương sai không phải tính chất được giữ bởi một phép đổi nhãn tùy ý.

### Bài 3: Bỏ thứ tự

Với hai lần tung đồng xu cân bằng độc lập, biểu diễn chỉ bằng số lần ngửa có đủ khôi phục NS hay SN không? Phần bất định trung bình còn lại là bao nhiêu?

**Lời giải:** Không phân biệt được khi số lần ngửa bằng 1. Phần còn lại là 1 bit trong nhóm xác suất \(1/2\), nên entropy có điều kiện bằng 0.5 bit.

### Bài 4: Mức chính xác

U đều trên \([0,1)\), R bằng \(\lfloor1024U\rfloor\). Tìm số giá trị, entropy của R và cận sai số khi tái tạo bằng \(R/1024\).

**Lời giải:** Có 1024 giá trị đồng khả năng, entropy 10 bit. Sai số không âm và nhỏ hơn \(1/1024\).

### Bài 5: Thông tin phụ

X là bit cân bằng, người nhận đã biết Y bằng X. Entropy của X trước khi biết Y và sau khi biết Y là bao nhiêu? Nếu phải gửi cả Y thì thông tin có biến mất không?

**Lời giải:** \(H(X)=1\) bit, \(H(X\mid Y)=0\). Nếu Y chưa được chia sẻ và phải gửi, entropy chung \(H(X,Y)=1\) bit; phần thông tin chỉ được cung cấp qua Y.

### Bài 6: Giới hạn mô hình thao tác

Một bài chứng minh mỗi phép so sánh chỉ có hai kết quả và thuật toán phải phân biệt m trường hợp, nên cần ít nhất \(\lceil\log_2m\rceil\) so sánh trong trường hợp xấu nhất. Có thể áp nguyên kết luận số bước cho một thuật toán được phép thực hiện thao tác khác trả về nhiều kết quả hơn không?

**Lời giải:** Không. Cây quyết định và lượng phân biệt của mỗi thao tác đã thay đổi. Phải xây lại cận theo mô hình thao tác thực sự được cho phép.

## 17. Các điểm cần ghi nhớ

Tập kết quả xác định những gì cần phân biệt; xác suất xác định mức bất định trung bình; biểu diễn xác định cách giữ hoặc bỏ các khác biệt ấy. Cận đếm cho mã cố định và entropy cho trung bình theo phân phối trả lời hai câu hỏi liên quan nhưng không đồng nhất.

Biểu diễn một-một giữ entropy của biến rời rạc, còn phép gộp xác định không làm entropy tăng. Thông tin phụ, cấu trúc phụ thuộc và độ chính xác được chọn đều có thể thay đổi phần dữ liệu cần truyền hoặc giữ lại.

Lựa chọn biểu diễn cần đồng thời xét tính khôi phục, dung lượng và chi phí thao tác. Một kết luận về số bit hoặc bất định chỉ có ý nghĩa khi mô hình xác suất, quy ước chia sẻ và nhiệm vụ cần thực hiện đã được nêu rõ.