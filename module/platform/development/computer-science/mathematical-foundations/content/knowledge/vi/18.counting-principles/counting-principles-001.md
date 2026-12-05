# Xác định đối tượng cần đếm và điều kiện hợp lệ

Trong **Computer Science Mathematical Foundations**, nguyên lý đếm giúp trả lời những câu hỏi như có bao nhiêu mật khẩu thỏa quy tắc, bao nhiêu cách phân công công việc, bao nhiêu đầu vào có cấu trúc nhất định hoặc bao nhiêu trạng thái mà một chương trình có thể đạt tới. Trước khi áp dụng quy tắc cộng, quy tắc nhân hay tổ hợp, ta phải xác định chính xác **đối tượng nào được tính** và **điều kiện nào khiến một đối tượng được xem là hợp lệ**.

Một bài toán đếm thường bắt đầu từ một tập các khả năng ban đầu, sau đó loại bỏ những khả năng không đáp ứng yêu cầu. Nếu mô tả đối tượng mơ hồ, ta có thể đếm nhầm thứ tự, tính trùng một kết quả hoặc bỏ sót trường hợp. Bài học này xây dựng cách mô hình hóa đối tượng bằng tập hợp, vị từ hợp lệ và biểu diễn phù hợp; sau đó áp dụng vào mã định danh, mật khẩu, chuỗi, lựa chọn và phân công trong các bài toán khoa học máy tính.

## 1. Đếm cái gì? Xác định đối tượng trước khi tính

Câu hỏi đầu tiên không phải là “dùng công thức nào?” mà là “mỗi kết quả được tính là một đối tượng như thế nào?”.

Ví dụ, câu “chọn ba người từ một nhóm” có thể mô tả ít nhất hai bài toán khác nhau:

- Chọn một nhóm gồm ba người, không phân biệt thứ tự.
- Chọn ba người vào ba vai trò khác nhau, chẳng hạn trưởng nhóm, thư ký và người kiểm thử.

Nếu nhóm được chọn là Lan, Minh và An, thì việc viết theo thứ tự Lan–Minh–An hay An–Lan–Minh vẫn là cùng một nhóm trong trường hợp thứ nhất. Nhưng trong trường hợp thứ hai, người giữ từng vai trò khác nhau tạo thành các kết quả khác nhau.

Vì vậy, cần xác định:

1. Một kết quả hoàn chỉnh gồm những thành phần nào?
2. Thứ tự các thành phần có ý nghĩa không?
3. Các thành phần có được phép lặp lại không?
4. Hai cách biểu diễn khác nhau có thể chỉ cùng một kết quả không?
5. Điều kiện nào bắt buộc phải thỏa?

Chỉ sau khi trả lời được những câu hỏi này, ta mới chọn được mô hình đếm.

## 2. Mô hình hóa bằng tập vũ trụ và vị từ hợp lệ

Giả sử \(U\) là tập hữu hạn chứa tất cả đối tượng có thể xem xét trước khi áp dụng các điều kiện. Ta gọi \(U\) là **tập vũ trụ** (universe of candidates).

Một vị từ \(P(x)\) mô tả điều kiện mà đối tượng \(x\) phải thỏa. Vị từ nhận giá trị đúng hoặc sai. Tập các đối tượng hợp lệ là:

\[
V=\{x\in U\mid P(x)\text{ đúng}\}.
\]

Bài toán đếm cần tìm:

\[
\boxed{|V|}.
\]

Cách viết này tách rõ ba phần:

- \(U\): phạm vi các khả năng được xét.
- \(P\): quy tắc quyết định một khả năng có hợp lệ hay không.
- \(V\): tập con gồm các khả năng thực sự được tính.

### Ví dụ: mã PIN gồm bốn chữ số

Giả sử mã PIN có đúng bốn vị trí, mỗi vị trí là một chữ số từ 0 đến 9. Chữ số có thể lặp và số 0 được phép đứng đầu.

Ta mô hình hóa mỗi mã là một bộ có thứ tự:

\[
x=(d_1,d_2,d_3,d_4),
\qquad d_i\in\{0,1,\ldots,9\}.
\]

Tập vũ trụ gồm tất cả bộ bốn chữ số. Điều kiện hợp lệ là:

- Có đúng bốn vị trí.
- Mỗi vị trí là một chữ số từ 0 đến 9.
- Không có điều kiện cấm chữ số lặp.
- Vị trí đầu được phép là 0.

Có 10 lựa chọn độc lập cho mỗi vị trí, nên số mã PIN là:

\[
|V|=10\cdot10\cdot10\cdot10
=\boxed{10^4=10000}.
\]

Nếu đề bài đổi thành “số tự nhiên có bốn chữ số”, điều kiện vị trí đầu thay đổi: \(d_1\ne0\). Khi đó có 9 lựa chọn cho vị trí đầu và 10 lựa chọn cho mỗi vị trí còn lại:

\[
9\cdot10^3=9000.
\]

Hai bài toán dùng cùng các chữ số nhưng có tập đối tượng hợp lệ khác nhau. Phân biệt mã PIN và số tự nhiên bốn chữ số giúp tránh loại nhầm các mã bắt đầu bằng 0.

## 3. Phân biệt đối tượng với cách biểu diễn

Một kết quả có thể được viết theo nhiều cách. Khi đếm, ta cần biết đang đếm các biểu diễn hay các đối tượng thực sự.

Ví dụ, tập hợp \(\{A,B,C\}\) có thể được liệt kê thành:

\[
\{A,B,C\},\quad \{B,C,A\},\quad \{C,A,B\}.
\]

Đây là ba cách viết cùng một tập hợp, không phải ba tập hợp khác nhau. Nếu bài toán đếm tập con, thứ tự liệt kê không tạo ra đối tượng mới.

Ngược lại, chuỗi `ABC` và chuỗi `BAC` là hai chuỗi khác nhau vì vị trí ký tự là một phần của đối tượng.

Một cách mô hình hóa hữu ích:

| Loại đối tượng | Biểu diễn thường dùng | Thứ tự có ý nghĩa? |
|---|---|---|
| Mã PIN, chuỗi ký tự | Bộ có thứ tự hoặc chuỗi | Có |
| Lịch phân công theo ngày | Hàm từ ngày sang người | Có, theo ngày |
| Nhóm người | Tập hợp | Không |
| Danh sách công việc | Dãy hoặc danh sách | Có |
| Chọn \(k\) phần tử | Tập con kích thước \(k\) | Không |
| Phân công \(k\) vai trò | Bộ có thứ tự theo vai trò | Có |

Nếu một đối tượng có nhiều biểu diễn, có thể dùng quan hệ tương đương để nhóm các biểu diễn cùng mô tả một kết quả. Khi đó, phải đếm các lớp tương đương hoặc chọn một biểu diễn chuẩn, thay vì đếm tất cả cách viết.

## 4. Điều kiện hợp lệ cần được viết rõ

Điều kiện hợp lệ thường gồm nhiều ràng buộc. Có thể kết hợp chúng bằng phép logic.

Ví dụ, một tên người dùng có thể hợp lệ khi đồng thời thỏa:

\[
P(x)=P_1(x)\land P_2(x)\land P_3(x),
\]

trong đó:

- \(P_1(x)\): độ dài nằm trong khoảng cho phép.
- \(P_2(x)\): chỉ chứa ký tự thuộc bảng chữ cái được chấp nhận.
- \(P_3(x)\): ký tự đầu không phải dấu gạch dưới.

Dùng phép hội \(\land\) có nghĩa mọi điều kiện thành phần đều phải đúng.

Nếu bài toán cho phép một trong nhiều loại đối tượng, ta có thể dùng phép tuyển \(\lor\). Ví dụ, một tệp được chấp nhận nếu là tệp ảnh PNG hoặc JPEG:

\[
P(x)=P_{\mathrm{PNG}}(x)\lor P_{\mathrm{JPEG}}(x).
\]

Khi đếm theo các trường hợp, cần kiểm tra hai trường hợp có giao nhau hay không. Nếu một đối tượng có thể đồng thời thỏa cả hai nhánh, cộng số lượng của hai nhánh sẽ đếm đối tượng đó hai lần.

### Điều kiện cục bộ và điều kiện toàn cục

- **Điều kiện cục bộ** kiểm tra từng thành phần riêng, chẳng hạn mỗi ký tự phải là chữ số.
- **Điều kiện toàn cục** kiểm tra quan hệ giữa nhiều thành phần, chẳng hạn không có hai ký tự liên tiếp giống nhau hoặc tổng các chữ số phải chẵn.

Ví dụ, điều kiện “mỗi chữ số thuộc 0–9” là cục bộ. Điều kiện “các chữ số đôi một khác nhau” là toàn cục vì phải so sánh các vị trí với nhau.

Không nên giả định các lựa chọn độc lập nếu điều kiện toàn cục làm số lựa chọn ở bước sau phụ thuộc vào các bước trước.

## 5. Chọn biểu diễn phù hợp: chuỗi, bộ, tập hợp hay hàm

Biểu diễn toán học quyết định cách đếm.

### Chuỗi hoặc bộ có thứ tự

Dùng khi vị trí mang ý nghĩa. Ví dụ, mật khẩu sáu ký tự là:

\[
x=(c_1,c_2,c_3,c_4,c_5,c_6).
\]

Đổi chỗ \(c_1\) và \(c_2\) thường tạo một mật khẩu khác.

### Tập hợp

Dùng khi chỉ quan tâm phần tử nào được chọn, không quan tâm thứ tự. Ví dụ, chọn ba môn học từ một danh sách mười môn được mô hình hóa bằng tập con có ba phần tử.

### Hàm

Dùng khi mỗi phần tử của một miền được gán đúng một giá trị. Ví dụ, lịch trực gán mỗi ngày trong tuần cho một nhân viên:

\[
f:\{\text{Thứ Hai},\ldots,\text{Chủ Nhật}\}
\rightarrow
\{\text{An},\text{Bình},\text{Chi}\}.
\]

Hai lịch khác nhau nếu có ít nhất một ngày được gán cho người khác.

### Quan hệ hoặc đồ thị

Dùng khi đối tượng là một cấu trúc gồm các cặp liên kết. Ví dụ, mạng kết nối giữa máy chủ có thể được biểu diễn bằng tập đỉnh và tập cạnh. Cần xác định cạnh có hướng hay vô hướng, có cho phép khuyên hoặc cạnh song song không.

Chọn đúng biểu diễn giúp ta biết chính xác điều gì làm hai kết quả khác nhau.

## 6. Quy tắc nhân: đếm đối tượng được xây dựng qua nhiều bước

Nếu một đối tượng được tạo thành từ nhiều lựa chọn liên tiếp, ta có thể dùng **quy tắc nhân** (multiplication principle).

Nếu bước thứ nhất có \(m_1\) cách, và với mỗi kết quả của bước đó bước thứ hai có đúng \(m_2\) cách, thì có:

\[
m_1m_2
\]

cách kết hợp hai bước.

Tổng quát, nếu các bước có lần lượt \(m_1,m_2,\ldots,m_k\) lựa chọn độc lập theo nghĩa số lựa chọn ở mỗi bước không phụ thuộc vào kết quả trước, số đối tượng hoàn chỉnh là:

\[
\boxed{m_1m_2\cdots m_k}.
\]

### Ví dụ: mã gồm hai chữ cái và ba chữ số

Giả sử mã có dạng:

- Hai chữ cái in hoa từ A đến Z.
- Ba chữ số từ 0 đến 9.
- Ký tự được phép lặp.

Mỗi mã là một bộ có thứ tự gồm năm vị trí. Số lựa chọn lần lượt là 26, 26, 10, 10, 10:

\[
26^2\cdot10^3.
\]

Nếu hai chữ cái phải khác nhau, số lựa chọn cho chữ cái thứ hai còn 25:

\[
26\cdot25\cdot10^3.
\]

Điều kiện “khác nhau” làm số lựa chọn của bước thứ hai phụ thuộc vào ký tự đã chọn ở bước đầu. Ta vẫn dùng quy tắc nhân, nhưng phải đếm đúng số lựa chọn ở từng bước.

## 7. Quy tắc cộng: chia thành các trường hợp không giao nhau

Nếu một đối tượng hợp lệ thuộc đúng một trong các trường hợp rời nhau, tổng số đối tượng bằng tổng số lượng của từng trường hợp.

Với các tập hợp đôi một không giao nhau \(V_1,\ldots,V_k\):

\[
|V_1\cup\cdots\cup V_k|
=|V_1|+\cdots+|V_k|.
\]

Điều kiện “không giao nhau” rất quan trọng. Nếu một đối tượng thuộc nhiều trường hợp, cộng trực tiếp sẽ đếm trùng.

### Ví dụ: mã có tiền tố là chữ hoặc chữ số

Giả sử mã có đúng ba ký tự. Ký tự đầu tiên phải là một chữ cái in hoa hoặc một chữ số; hai ký tự sau là chữ số. Các vị trí được phép lặp.

Hai trường hợp đầu tiên rời nhau:

- Ký tự đầu là chữ: \(26\cdot10^2\) mã.
- Ký tự đầu là chữ số: \(10\cdot10^2\) mã.

Tổng số mã:

\[
26\cdot10^2+10\cdot10^2
=(26+10)10^2=3600.
\]

Ở đây, ký tự đầu không thể đồng thời là chữ và chữ số, nên hai trường hợp không giao nhau.

## 8. Điều kiện “ít nhất một”: đếm phần bù

Một điều kiện như “có ít nhất một ký tự A” đôi khi khó đếm trực tiếp vì phải xét nhiều vị trí mà A có thể xuất hiện. Ta có thể đếm tất cả đối tượng rồi trừ những đối tượng không thỏa.

Nếu \(U\) là tập tất cả ứng viên và \(B\) là tập đối tượng vi phạm điều kiện, thì:

\[
|V|=|U|-|B|.
\]

### Ví dụ: chuỗi độ dài năm có ít nhất một chữ A

Bảng ký tự gồm ba chữ:

\[
\Sigma=\{A,B,C\}.
\]

Mỗi vị trí được chọn độc lập, nên có:

\[
|U|=3^5
\]

chuỗi độ dài năm.

Các chuỗi không có chữ A chỉ dùng B hoặc C, nên có:

\[
|B|=2^5.
\]

Vậy số chuỗi có ít nhất một chữ A là:

\[
\boxed{3^5-2^5=211}.
\]

Cách đếm phần bù tránh phải tách thành các trường hợp “A ở vị trí 1”, “A ở vị trí 2”, ... vốn có thể giao nhau.

## 9. Điều kiện có nhiều loại bắt buộc: nguyên lý bao hàm – loại trừ

Khi một đối tượng phải chứa ít nhất một phần tử thuộc mỗi nhóm, ta thường cần xử lý giao của các tập vi phạm.

Ví dụ, mật khẩu có sáu ký tự, mỗi ký tự thuộc một trong ba nhóm rời nhau:

- 26 chữ cái in hoa.
- 26 chữ cái thường.
- 10 chữ số.

Cho phép lặp ký tự. Yêu cầu mật khẩu có ít nhất một chữ in hoa và ít nhất một chữ số.

Tổng số chuỗi ứng viên:

\[
|U|=62^6.
\]

Đặt:

- \(A\): mật khẩu không có chữ in hoa.
- \(D\): mật khẩu không có chữ số.

Mật khẩu không có chữ in hoa chỉ dùng chữ thường và chữ số:

\[
|A|=36^6.
\]

Mật khẩu không có chữ số chỉ dùng chữ in hoa và chữ thường:

\[
|D|=52^6.
\]

Mật khẩu không có cả chữ in hoa lẫn chữ số chỉ dùng chữ thường:

\[
|A\cap D|=26^6.
\]

Dùng nguyên lý bao hàm – loại trừ:

\[
|A\cup D|=|A|+|D|-|A\cap D|.
\]

Số mật khẩu thỏa yêu cầu là phần bù của \(A\cup D\):

\[
\boxed{62^6-36^6-52^6+26^6}.
\]

Số hạng \(+26^6\) được cộng lại vì các mật khẩu chỉ có chữ thường đã bị trừ hai lần khi trừ cả \(A\) và \(D\).

## 10. Đếm có thứ tự và không có thứ tự

Đây là một trong những điểm cần xác định sớm nhất.

### Chọn có thứ tự

Nếu chọn \(k\) phần tử khác nhau từ \(n\) phần tử và vị trí có ý nghĩa, số cách là:

\[
P(n,k)=n(n-1)\cdots(n-k+1)
=\frac{n!}{(n-k)!}.
\]

Ví dụ, chọn trưởng nhóm, thư ký và người kiểm thử từ 10 người, mỗi người chỉ giữ một vai trò:

\[
10\cdot9\cdot8=720.
\]

### Chọn không có thứ tự

Nếu chỉ chọn một nhóm gồm \(k\) phần tử và thứ tự không có ý nghĩa, số cách là:

\[
\binom nk=\frac{n!}{k!(n-k)!}.
\]

Ví dụ, chọn một nhóm ba người từ 10 người:

\[
\binom{10}{3}=120.
\]

Một nhóm ba người có \(3!\) cách sắp xếp, nhưng tất cả đều là cùng một nhóm. Vì vậy:

\[
\frac{10\cdot9\cdot8}{3!}=120.
\]

Trước khi dùng hoán vị hoặc tổ hợp, hãy tự hỏi: nếu đổi thứ tự hai phần tử, kết quả có được xem là mới không?

## 11. Điều kiện không lặp và lặp được

Điều kiện lặp lại ảnh hưởng trực tiếp đến số lựa chọn ở mỗi bước.

### Cho phép lặp

Tạo chuỗi độ dài \(k\) từ bảng chữ có \(m\) ký tự, mỗi vị trí chọn độc lập:

\[
m^k.
\]

Ví dụ, mã PIN bốn chữ số cho phép lặp có \(10^4\) khả năng.

### Không cho phép lặp

Nếu các ký tự phải đôi một khác nhau:

\[
m(m-1)\cdots(m-k+1).
\]

Ví dụ, mã gồm ba chữ số khác nhau từ 0 đến 9, cho phép chữ số đầu là 0:

\[
10\cdot9\cdot8=720.
\]

Nếu mã phải là số tự nhiên có ba chữ số và các chữ số khác nhau, chữ số đầu không thể bằng 0:

\[
9\cdot9\cdot8=648.
\]

Số lựa chọn đầu tiên là 9; sau đó còn 9 chữ số có thể chọn cho vị trí thứ hai vì chữ số đầu đã dùng một chữ số khác 0; vị trí thứ ba còn 8 lựa chọn.

## 12. Đếm theo vị trí được chọn: ví dụ chuỗi nhị phân

Một chuỗi nhị phân độ dài \(n\) là dãy gồm \(n\) vị trí, mỗi vị trí là 0 hoặc 1. Tổng số chuỗi là:

\[
2^n.
\]

Nếu cần chuỗi có đúng \(r\) bit bằng 1, ta chỉ cần chọn \(r\) vị trí đặt bit 1. Các vị trí còn lại bắt buộc là 0. Do đó:

\[
\boxed{\binom nr}.
\]

### Ví dụ: chuỗi tám bit có đúng ba bit 1

Chọn ba trong tám vị trí để đặt bit 1:

\[
\binom83=\frac{8!}{3!5!}=56.
\]

Mỗi lựa chọn vị trí xác định duy nhất một chuỗi, nên không có đếm trùng.

### Ứng dụng

Cách đếm này xuất hiện trong:

- Số mặt nạ bit có đúng \(r\) bit được bật.
- Số tập con có kích thước \(r\).
- Số cách chọn các vị trí đánh dấu trong một mảng.
- Số trạng thái nhị phân có đúng \(r\) thành phần hoạt động.

## 13. Kiểm tra đếm trùng bằng song ánh

Một cách chứng minh hai tập hữu hạn có cùng số phần tử là xây dựng **song ánh** (bijection) giữa chúng. Song ánh là hàm vừa đơn ánh vừa toàn ánh: mỗi đối tượng ở tập này tương ứng với đúng một đối tượng ở tập kia và ngược lại.

Trong bài toán đếm, song ánh giúp xác nhận rằng một quy trình biểu diễn không bỏ sót hoặc đếm lặp đối tượng.

### Ví dụ: tập con và chuỗi nhị phân

Cho tập \(S=\{s_1,s_2,\ldots,s_n\}\). Mỗi tập con \(T\subseteq S\) tương ứng với chuỗi nhị phân độ dài \(n\):

- Bit thứ \(i\) là 1 nếu \(s_i\in T\).
- Bit thứ \(i\) là 0 nếu \(s_i\notin T\).

Mỗi tập con tạo ra đúng một chuỗi nhị phân và mỗi chuỗi nhị phân xác định đúng một tập con. Vì có \(2^n\) chuỗi nhị phân, tập \(S\) có:

\[
\boxed{2^n}
\]

tập con.

Song ánh cũng hữu ích khi một đối tượng phức tạp có thể mã hóa thành một cấu trúc quen thuộc hơn mà số lượng đã biết.

## 14. Đếm bằng cách chia trường hợp có hệ thống

Khi điều kiện phức tạp, hãy chia tập hợp thành các trường hợp nhỏ dễ đếm. Một phép chia tốt cần đáp ứng hai yêu cầu:

- **Đầy đủ:** mọi đối tượng hợp lệ nằm trong ít nhất một trường hợp.
- **Không giao nhau:** mỗi đối tượng hợp lệ nằm trong đúng một trường hợp.

Ví dụ, số nguyên dương có ba chữ số và tổng chữ số chẵn có thể được chia theo chữ số hàng đơn vị chẵn hoặc lẻ, rồi xét điều kiện tổng của hai chữ số còn lại. Cần định nghĩa các trường hợp sao cho không một số nào bị tính ở cả hai nhánh.

Nếu các trường hợp không rời nhau, ta phải dùng bao hàm – loại trừ hoặc điều chỉnh cách chia.

### Cây lựa chọn

Với các đối tượng được xây dựng từng bước, cây lựa chọn giúp liệt kê các nhánh:

```mermaid
flowchart TD
    A["Bắt đầu tạo đối tượng"] --> B["Chọn loại ký tự đầu"]
    B --> C["Chọn thành phần tiếp theo"]
    B --> D["Nhánh khác"]
    C --> E["Kiểm tra điều kiện"]
    D --> F["Kiểm tra điều kiện"]
    E --> G["Giữ nếu hợp lệ"]
    E --> H["Loại nếu không hợp lệ"]
    F --> I["Giữ nếu hợp lệ"]
    F --> J["Loại nếu không hợp lệ"]
```

Mỗi lá biểu diễn một kết quả hoàn chỉnh hoặc một nhóm kết quả. Cây giúp nhìn ra nhánh bị thiếu, nhánh trùng và điều kiện cần kiểm tra ở từng bước.

## 15. Dùng hàm chỉ thị để đếm điều kiện

Với một điều kiện \(P(x)\), định nghĩa hàm chỉ thị:

\[
\mathbf{1}_{P(x)}=
\begin{cases}
1,&P(x)\text{ đúng},\\
0,&P(x)\text{ sai}.
\end{cases}
\]

Khi đó số đối tượng thỏa điều kiện có thể viết:

\[
\boxed{|V|=\sum_{x\in U}\mathbf{1}_{P(x)}}.
\]

Mỗi ứng viên hợp lệ đóng góp 1 vào tổng; mỗi ứng viên không hợp lệ đóng góp 0.

Nếu cần hai điều kiện \(P\) và \(Q\) cùng đúng, ta có:

\[
|V|=\sum_{x\in U}\mathbf{1}_{P(x)}\mathbf{1}_{Q(x)}.
\]

Tích bằng 1 chỉ khi cả hai điều kiện đều đúng.

Cách viết này rất hữu ích trong xác suất rời rạc, phân tích thuật toán và chứng minh các công thức đếm. Nó cũng làm rõ rằng đếm là cộng đóng góp của từng ứng viên, không phải đếm số lần một ứng viên được mô tả.

## 16. Mô hình hóa điều kiện hợp lệ trong chương trình

Một chương trình đếm thường có hai phần riêng:

1. Sinh hoặc mô tả miền ứng viên.
2. Kiểm tra điều kiện để quyết định có tính ứng viên hay không.

Ví dụ, đếm chuỗi nhị phân độ dài 8 có đúng ba bit 1:

```python
from itertools import product

def is_valid(bits):
    return len(bits) == 8 and sum(bits) == 3

count = 0

for bits in product((0, 1), repeat=8):
    if is_valid(bits):
        count += 1

print(count)  # 56
```

Cách duyệt trực tiếp dễ hiểu và phù hợp để kiểm chứng ví dụ nhỏ. Nó sinh \(2^8\) chuỗi rồi kiểm tra từng chuỗi. Với \(n\) lớn, việc duyệt toàn bộ \(2^n\) ứng viên có thể quá tốn kém; công thức tổ hợp \(\binom n3\) tính kết quả trực tiếp.

Ví dụ này cho thấy cần phân biệt:

- Số đối tượng trong tập vũ trụ.
- Số đối tượng vượt qua bộ kiểm tra.
- Chi phí thuật toán để sinh và kiểm tra các đối tượng.

Một thuật toán đếm đúng nhưng duyệt quá nhiều ứng viên vẫn có thể không phù hợp về hiệu năng.

## 17. Quy trình giải một bài toán đếm

Có thể sử dụng quy trình sau trước khi áp dụng công thức:

1. **Nêu đối tượng:** viết rõ một kết quả gồm những thành phần nào.
2. **Xác định tập vũ trụ:** liệt kê mọi ứng viên có thể có trước khi lọc điều kiện.
3. **Viết điều kiện hợp lệ:** chuyển từng yêu cầu thành điều kiện rõ ràng; phân biệt điều kiện cục bộ và toàn cục.
4. **Xác định thứ tự:** đổi chỗ các thành phần có tạo thành kết quả mới không?
5. **Xác định khả năng lặp:** một phần tử có thể xuất hiện nhiều lần không?
6. **Chọn chiến lược:** dùng quy tắc nhân, quy tắc cộng, phần bù, bao hàm – loại trừ, hoán vị, tổ hợp hoặc song ánh.
7. **Kiểm tra đếm trùng và bỏ sót:** xác nhận các trường hợp có đầy đủ và rời nhau, hoặc đã hiệu chỉnh giao của chúng.
8. **Kiểm tra bằng ví dụ nhỏ:** liệt kê thủ công một miền nhỏ hoặc viết chương trình duyệt để so sánh.
9. **Nêu rõ kết quả đang đếm:** giải thích mỗi đơn vị trong đáp số tương ứng với một đối tượng hợp lệ nào.

## 18. Những lỗi thường gặp

| Lỗi | Cách khắc phục |
|---|---|
| Không xác định đối tượng trước khi đếm | Viết rõ một kết quả gồm những thành phần nào. |
| Nhầm mã PIN với số có chữ số đầu khác 0 | Đọc kỹ điều kiện vị trí đầu và cho phép số 0 nếu đề bài cho phép. |
| Đếm hoán vị khi thứ tự không có ý nghĩa | Dùng tập hợp hoặc tổ hợp cho nhóm không phân biệt thứ tự. |
| Dùng tổ hợp khi vai trò khác nhau | Dùng bộ có thứ tự hoặc hoán vị nếu vị trí/vai trò tạo kết quả khác. |
| Giả định các lựa chọn độc lập | Kiểm tra xem số lựa chọn ở bước sau có phụ thuộc các bước trước không. |
| Cộng các trường hợp có giao nhau | Chia lại thành trường hợp rời nhau hoặc dùng bao hàm – loại trừ. |
| Đếm trực tiếp điều kiện “ít nhất một” mà bỏ sót giao | Cân nhắc đếm phần bù. |
| Đếm cách biểu diễn thay vì đối tượng | Xác định hai biểu diễn có phải cùng một kết quả hay không. |
| Bỏ qua điều kiện toàn cục | Kiểm tra quan hệ giữa các thành phần, chẳng hạn tính khác nhau hoặc tổng chẵn lẻ. |
| Tin rằng chương trình duyệt nhỏ chứng minh công thức tổng quát | Dùng duyệt để kiểm tra ví dụ; dùng lập luận toán học để chứng minh công thức. |

## 19. Tự kiểm tra

**Câu 1.** Một mã PIN gồm bốn chữ số, cho phép lặp và cho phép số 0 ở đầu. Có bao nhiêu mã?

**Gợi ý:** Mỗi vị trí có 10 lựa chọn, nên có \(10^4\) mã.

**Câu 2.** Có bao nhiêu số tự nhiên có bốn chữ số?

**Gợi ý:** Chữ số đầu có 9 lựa chọn; ba chữ số còn lại mỗi vị trí có 10 lựa chọn. Kết quả là \(9\cdot10^3\).

**Câu 3.** Chọn ba người từ tám người để lập một nhóm không có vai trò riêng. Có bao nhiêu cách?

**Gợi ý:** Thứ tự không quan trọng, nên dùng \(\binom83=56\).

**Câu 4.** Chọn trưởng nhóm, thư ký và người kiểm thử từ tám người, mỗi người giữ một vai trò. Có bao nhiêu cách?

**Gợi ý:** Vai trò phân biệt và không lặp người, nên có \(8\cdot7\cdot6=336\) cách.

**Câu 5.** Có bao nhiêu chuỗi độ dài sáu trên bảng chữ \(\{A,B\}\) chứa ít nhất một chữ A?

**Gợi ý:** Lấy tổng \(2^6\) trừ chuỗi không có A, chỉ gồm toàn chữ B: \(2^6-1=63\).

**Câu 6.** Vì sao khi cộng số chuỗi có ít nhất một chữ hoa với số chuỗi có ít nhất một chữ số, ta có thể đếm trùng?

**Gợi ý:** Một chuỗi có cả chữ hoa và chữ số thuộc đồng thời hai tập. Cần trừ phần giao hoặc dùng bao hàm – loại trừ.

**Câu 7.** Một tập có \(n\) phần tử có bao nhiêu tập con?

**Gợi ý:** Mỗi phần tử có hai quyết định độc lập: được chọn hoặc không được chọn. Có \(2^n\) tập con.

## 20. Kết nối với các chủ đề tiếp theo

Mọi công thức đếm đều dựa trên một mô hình đối tượng và một tập điều kiện hợp lệ. Quy tắc cộng yêu cầu các trường hợp rời nhau; quy tắc nhân dựa trên cách xây dựng đối tượng qua các bước; tổ hợp và hoán vị phụ thuộc việc thứ tự có ý nghĩa hay không; còn phần bù và bao hàm – loại trừ xử lý những điều kiện khó đếm trực tiếp.

Trong khoa học máy tính, việc xác định đúng đối tượng giúp đếm không gian đầu vào, cấu hình, trạng thái, lịch phân công, chuỗi và cấu trúc dữ liệu. Hãy mô tả đối tượng trước, viết điều kiện hợp lệ rõ ràng, rồi mới chọn công cụ đếm. Khi mô hình chính xác, công thức vừa dễ giải thích vừa có thể kiểm chứng bằng lập luận hoặc chương trình.