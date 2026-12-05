# Kích thước đầu ra và giới hạn khi phải liệt kê nhiều kết quả

Khi phân tích một thuật toán, ta thường tập trung vào kích thước đầu vào. Tuy nhiên, có những bài toán yêu cầu thuật toán tạo ra rất nhiều kết quả: liệt kê mọi tập con, mọi hoán vị, mọi đường đi thỏa điều kiện hoặc mọi nghiệm hợp lệ. Trong các trường hợp này, chính kích thước đầu ra có thể chi phối thời gian chạy và bộ nhớ.

Nếu đề bài yêu cầu ghi từng kết quả một cách tường minh, thuật toán phải dành ít nhất đủ thời gian để xuất các ký tự, bit hoặc bản ghi đó. Vì vậy, một bài toán có đầu vào ngắn vẫn có thể buộc thuật toán tạo ra đầu ra rất lớn. Muốn đánh giá đúng giới hạn này, cần phân biệt số lượng kết quả, độ dài biểu diễn của mỗi kết quả, tổng kích thước đầu ra và chi phí tạo ra kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt kích thước đầu vào, số lượng kết quả và tổng kích thước đầu ra.
- Giải thích vì sao việc xuất tường minh \(L\) đơn vị dữ liệu cần ít nhất \(\Omega(L)\) thời gian trong mô hình xuất tuần tự.
- Viết độ phức tạp theo kích thước đầu ra và nhận diện thuật toán có thời gian đa thức theo đầu ra.
- Phân tích các bài toán liệt kê có số lượng kết quả tăng theo hàm mũ hoặc giai thừa.
- Phân biệt bài toán quyết định, đếm, tìm một nghiệm và liệt kê tất cả nghiệm.
- Hiểu các khái niệm thời gian trễ (delay), thời gian trước kết quả đầu tiên và thời gian kết thúc sau kết quả cuối.
- Phân biệt bộ nhớ làm việc với bộ nhớ dùng để lưu toàn bộ đầu ra.
- Chọn cách xuất tuần tự, nén hoặc biểu diễn ngầm phù hợp với yêu cầu của bài toán.
- Trình bày giới hạn do đầu ra áp đặt và các giả định về cách mã hóa kết quả.

## 2. Ba đại lượng cần tách biệt

Gọi:

- \(n\) là kích thước đầu vào theo một cách đo đã nêu, chẳng hạn số bit hoặc số phần tử.
- \(K\) là số kết quả hợp lệ mà thuật toán phải xuất.
- \(\ell_i\) là độ dài biểu diễn của kết quả thứ \(i\).
- \(L\) là tổng độ dài đầu ra, bao gồm nội dung các kết quả và phần phân cách cần thiết.

Ta có thể viết:

\[
L=\sum_{i=1}^{K}\ell_i + D,
\]

trong đó \(D\) là tổng số đơn vị dùng cho dấu phân cách, nhãn, độ dài bản ghi hoặc cấu trúc định dạng khác.

Ba đại lượng \(n\), \(K\) và \(L\) trả lời ba câu hỏi khác nhau:

| Đại lượng | Ý nghĩa | Điều cần biết |
|---|---|---|
| \(n\) | Kích thước đầu vào | Thuật toán phải đọc và xử lý dữ liệu ban đầu đến mức nào? |
| \(K\) | Số lượng kết quả | Có bao nhiêu nghiệm hoặc bản ghi cần xuất? |
| \(L\) | Tổng kích thước biểu diễn đầu ra | Phải ghi bao nhiêu bit, ký tự, byte hoặc đơn vị dữ liệu? |

Nếu mọi kết quả đều có độ dài bị chặn bởi một hằng số, \(L\) thường tỷ lệ với \(K\). Nhưng nếu kết quả dài khác nhau, chỉ biết \(K\) chưa đủ để ước lượng chi phí xuất.

Ví dụ, một thuật toán có thể tạo 100 đường đi, mỗi đường đi chỉ chứa 2 đỉnh; thuật toán khác cũng tạo 100 đường đi nhưng mỗi đường có hàng triệu đỉnh. Số lượng kết quả bằng nhau nhưng tổng kích thước đầu ra rất khác nhau.

Trong bài học này, khi nói \(L\), ta đo theo đơn vị mà mô hình xuất quy định: bit, byte, ký tự, từ máy hoặc bản ghi. Nếu dữ liệu dùng mã hóa biến độ dài, cần nói rõ đang đếm ký tự hay byte.

## 3. Cận dưới do việc xuất đầu ra áp đặt

Giả sử đầu ra phải được ghi tường minh qua một kênh tuần tự và mỗi bước chỉ có thể ghi một số hằng đơn vị dữ liệu. Nếu đầu ra có độ dài \(L\), thuật toán cần ít nhất một lượng thao tác tỷ lệ với \(L\):

\[
\boxed{T(n,L)=\Omega(L)}
\]

Đây là cận dưới xuất phát từ yêu cầu đầu ra, không phụ thuộc thuật toán tìm nghiệm cụ thể. Dù thuật toán tính được đáp án bằng một công thức rất nhanh, nếu đề bài yêu cầu in toàn bộ \(L\) ký tự thì nó vẫn phải ghi đủ lượng dữ liệu đó.

Nếu mỗi lần truyền có thể ghi một khối \(B\) đơn vị và mô hình đo số lần truyền khối, cận tương ứng là \(\Omega(L/B)\) lần truyền, với giả định mỗi khối có thể được ghi đầy đủ. Nếu mô hình đếm từng ký tự hoặc bit được xuất, cận tự nhiên là \(\Omega(L)\).

### 3.1. Ví dụ: in một chuỗi dài

Nếu thuật toán đã có sẵn một chuỗi gồm \(L\) ký tự và cần ghi toàn bộ chuỗi ra đầu ra, thao tác ghi từng ký tự cần \(O(L)\) thời gian và cũng phải mất ít nhất \(\Omega(L)\) thời gian trong mô hình xuất tuần tự. Do đó, chi phí xuất là \(\Theta(L)\).

Không thể gọi thao tác xuất chuỗi là \(O(1)\) chỉ vì lời gọi hàm xuất hiện một lần trong mã nguồn. Một lệnh ghi văn bản có thể thực hiện công việc tỷ lệ với độ dài nội dung.

### 3.2. Cận dưới không đồng nghĩa với tổng thời gian

Cận \(\Omega(L)\) chỉ cho biết phần xuất không thể nhanh hơn mức đó. Thuật toán còn có thể phải tìm nghiệm, kiểm tra điều kiện, sắp xếp kết quả hoặc loại bỏ trùng lặp.

Một cách mô tả tổng quát là:

\[
T(n,L)=T_{\mathrm{compute}}(n,L)+T_{\mathrm{write}}(L),
\]

với \(T_{\mathrm{write}}(L)=\Omega(L)\) trong mô hình xuất tuần tự. Tùy thuật toán, phần tính toán có thể lớn hơn phần xuất, hoặc phần xuất có thể là chi phí chi phối.

Khi có cận trên cho cả hai phần, ta có thể cộng chúng để thu được cận trên tổng thời gian. Không được chỉ cộng các bậc tiệm cận khi các phần có sự phụ thuộc phức tạp vào nhau; hãy dùng một biểu thức đủ rõ trước khi rút gọn.

## 4. Ví dụ về đầu ra có kích thước lớn

### 4.1. Liệt kê tất cả tập con

Cho tập \(S\) có \(n\) phần tử. Số tập con của \(S\) là:

\[
K=2^n.
\]

Nếu biểu diễn mỗi tập con bằng một chuỗi bit độ dài \(n\), trong đó bit thứ \(i\) cho biết phần tử thứ \(i\) có thuộc tập con hay không, thì mỗi kết quả cần \(n\) bit. Tổng kích thước đầu ra là:

\[
L=n2^n
\]

bit, chưa tính dấu phân cách hoặc nhãn.

Vì thế, bất kỳ thuật toán nào phải in tường minh tất cả các tập con theo cách mã hóa này đều cần ít nhất:

\[
\Omega(n2^n)
\]

thao tác xuất bit. Ngay cả khi có thể xác định tập con tiếp theo bằng một số thao tác hằng số, việc ghi chuỗi bit của nó vẫn tốn thời gian tỷ lệ với \(n\).

Một vòng lặp duyệt các mặt nạ bit có thể có dạng:

~~~text
ENUMERATE-SUBSETS(n):
    for mask = 0 to 2^n - 1:
        for i = 0 to n - 1:
            output bit i of mask
        output separator
~~~

Vòng ngoài có \(2^n\) lần lặp, vòng trong ghi \(n\) bit. Thời gian xuất là \(\Theta(n2^n)\) theo mô hình này.

### 4.2. Liệt kê tất cả hoán vị

Với \(n\) phần tử phân biệt, số hoán vị là:

\[
K=n!.
\]

Mỗi hoán vị chứa \(n\) phần tử. Nếu mỗi phần tử được biểu diễn bằng một mã có độ dài hằng số, đầu ra có kích thước \(\Theta(n\cdot n!)\) đơn vị, chưa tính dấu phân cách. Nếu mỗi phần tử cần \(\Theta(\log n)\) bit để biểu diễn chỉ số, tổng kích thước bit là:

\[
L=\Theta(n!\,n\log n).
\]

Vì vậy, việc liệt kê mọi hoán vị có cận dưới thời gian do đầu ra áp đặt tương ứng với \(L\). Một thuật toán chạy theo thời gian đa thức của \(n\) không thể xuất tường minh tất cả hoán vị khi \(n\) tăng không giới hạn, vì riêng đầu ra đã có kích thước giai thừa.

### 4.3. Liệt kê các đường đi trong đồ thị

Một đồ thị có thể có số lượng đường đi đơn (không lặp đỉnh) rất lớn. Với một số họ đồ thị, số đường đi có thể tăng theo hàm mũ của số đỉnh.

Khi liệt kê đường đi, độ dài mỗi kết quả phụ thuộc số đỉnh trên đường đi. Nếu \(P_i\) là đường đi thứ \(i\), tổng số đỉnh phải ghi là:

\[
L_{\mathrm{vertices}}=\sum_{i=1}^{K}|P_i|.
\]

Nếu cần ghi cả nhãn cạnh, dấu phân cách hoặc trọng số, các phần đó cũng phải được tính vào kích thước đầu ra. Chỉ báo cáo \(O(K)\) có thể đánh giá thấp chi phí khi các đường đi dài.

### 4.4. In các số từ 1 đến \(N\)

Giả sử đầu vào chỉ là số nguyên \(N\), được mã hóa nhị phân. Độ dài đầu vào là:

\[
m=\Theta(\log N).
\]

Nếu đề bài yêu cầu in tất cả các số từ \(1\) đến \(N\), mỗi số ở dạng nhị phân, tổng số bit được ghi có bậc:

\[
L=\Theta(N\log N).
\]

Vì \(N\) có thể xấp xỉ \(2^m\), kích thước đầu ra có thể là hàm mũ theo độ dài mã hóa đầu vào \(m\). Thuật toán có thời gian tuyến tính theo \(N\) vẫn có thể là thời gian mũ theo \(m\).

Nếu \(N\) được mã hóa ở dạng một chuỗi gồm \(N\) ký hiệu đơn vị (mã hóa đơn phân), kích thước đầu vào đã là \(\Theta(N)\). Cùng một nhiệm vụ khi đó có thể có thời gian đa thức theo kích thước đầu vào. Ví dụ này cho thấy cách mã hóa đầu vào cũng ảnh hưởng đến ý nghĩa của “đa thức”.

## 5. Quy mô đầu ra có thể lớn hơn đầu vào rất nhiều

Một thuật toán có thể nhận đầu vào kích thước \(n\) nhưng tạo ra \(2^n\), \(n!\) hoặc nhiều kết quả hơn theo một hàm tăng nhanh khác. Điều này không nhất thiết là lỗi của thuật toán. Có thể chính yêu cầu bài toán đòi hỏi liệt kê tất cả kết quả.

Cần phân biệt hai nhận định:

- “Thuật toán không hiệu quả” có thể là nhận định về cách nó tìm hoặc tạo kết quả.
- “Đầu ra quá lớn để có thể xuất trong thời gian đa thức theo \(n\)” có thể là giới hạn tất yếu do yêu cầu liệt kê tường minh.

Nếu mọi kết quả đều phải được ghi ra, không có thuật toán nào tránh được cận dưới do độ dài đầu ra áp đặt. Tối ưu hóa có thể giảm công việc ngoài phần xuất, giảm hằng số, giảm dữ liệu lặp hoặc thay đổi cách biểu diễn nếu đề bài cho phép; nó không thể loại bỏ lượng thông tin mà yêu cầu đầu ra bắt buộc phải cung cấp.

## 6. Độ phức tạp nhạy theo đầu ra

Khi đầu ra thay đổi theo đầu vào, chỉ viết thời gian theo \(n\) có thể che mất bản chất. Ta có thể biểu diễn thời gian bằng:

\[
T(n,L),
\]

trong đó \(n\) là kích thước đầu vào và \(L\) là kích thước đầu ra. Cách phân tích này gọi là **độ phức tạp nhạy theo đầu ra** (output-sensitive complexity).

Một thuật toán có thời gian:

\[
T(n,L)=O(p(n)+L)
\]

với \(p(n)\) là một đa thức theo \(n\), có phần chi phí tính toán đa thức theo đầu vào và phần xuất tuyến tính theo đầu ra. Đây là một dạng hiệu quả thường mong muốn trong bài toán liệt kê.

Nếu mỗi kết quả có độ dài hằng số, ta có thể thay \(L\) bằng \(K\) trong biểu thức. Nếu độ dài kết quả không cố định, nên giữ \(L\) hoặc mô tả cả \(K\) lẫn độ dài các bản ghi.

### 6.1. Thời gian đa thức theo đầu ra

Một thuật toán có thời gian đa thức theo đầu ra (output-polynomial) nếu tổng thời gian được chặn bởi một đa thức theo kích thước đầu vào và kích thước đầu ra, ví dụ:

\[
T(n,L)=O((n+L)^c)
\]

với một hằng số \(c\) không phụ thuộc đầu vào.

Điều này không có nghĩa thuật toán chạy trong thời gian đa thức theo riêng \(n\). Nếu \(L\) tăng theo hàm mũ của \(n\), tổng thời gian vẫn có thể tăng theo hàm mũ của \(n\), nhưng nó chỉ lớn hơn kích thước dữ liệu bắt buộc phải xuất một lượng đa thức.

Cách đánh giá này phù hợp với bài toán liệt kê, vì một thuật toán không thể được xem là không hiệu quả chỉ vì nó cần thời gian tương ứng với lượng kết quả mà đề bài bắt buộc phải ghi.

### 6.2. Ví dụ: tìm mọi giao điểm

Trong hình học tính toán, một thuật toán có thể nhận \(n\) đoạn thẳng và phải liệt kê tất cả giao điểm của chúng. Gọi \(K\) là số giao điểm. Một thuật toán output-sensitive có thể có thời gian phụ thuộc cả \(n\) và \(K\), thay vì chỉ phụ thuộc \(n\).

Nếu không có giao điểm, \(K=0\), thuật toán tốt có thể hoàn thành nhanh hơn nhiều so với trường hợp có rất nhiều giao điểm. Nếu có \(K\) giao điểm, việc xuất chúng vẫn cần ít nhất \(\Omega(K)\) bản ghi hoặc \(\Omega(L)\) đơn vị dữ liệu, tùy cách biểu diễn.

Đây là lý do biểu thức như \(O(n\log n+K)\) có thể diễn đạt tốt hơn \(O(n^2)\) khi thuật toán thực sự chỉ làm công việc tỷ lệ với số giao điểm được tìm thấy.

## 7. Phân biệt quyết định, đếm, tìm và liệt kê

Các bài toán có cùng đối tượng toán học nhưng yêu cầu đầu ra khác nhau có thể có độ phức tạp rất khác.

| Loại bài toán | Đầu ra yêu cầu | Chi phí cần phân tích |
|---|---|---|
| Quyết định (decision) | Có hay không có nghiệm | Chi phí tìm đủ thông tin để trả lời đúng |
| Tìm một nghiệm (search) | Một nghiệm hợp lệ nếu tồn tại | Chi phí tìm và xuất một nghiệm |
| Đếm (counting) | Số lượng nghiệm | Chi phí tính số đếm và biểu diễn số đếm |
| Liệt kê (enumeration) | Tất cả nghiệm | Chi phí tìm, duy trì trạng thái và xuất mọi nghiệm |

Ví dụ, với bài toán tập con có tổng bằng một giá trị mục tiêu:

- Bài toán quyết định hỏi có tập con nào thỏa điều kiện không.
- Bài toán tìm yêu cầu đưa ra một tập con thỏa điều kiện.
- Bài toán đếm yêu cầu trả về số tập con thỏa điều kiện.
- Bài toán liệt kê yêu cầu ghi ra mọi tập con thỏa điều kiện.

Nếu có \(K\) nghiệm, đầu ra của bài toán liệt kê có thể lớn theo \(K\) và tổng độ dài các nghiệm. Bài toán đếm chỉ cần ghi một số nguyên, có thể cần \(\Theta(\log(K+1))\) bit để biểu diễn số lượng, dù việc tính số lượng vẫn có thể khó.

Không thể suy luận rằng bài toán đếm dễ chỉ vì đầu ra ngắn; việc tính số lượng có thể cần rất nhiều công việc. Ngược lại, bài toán liệt kê có thể cần thời gian ít nhất tỷ lệ với đầu ra ngay cả khi việc tìm nghiệm tiếp theo rất dễ.

## 8. Thời gian trễ trong thuật toán liệt kê

Với bài toán liệt kê, tổng thời gian không phải thước đo duy nhất. Người dùng có thể muốn biết thuật toán có đưa ra kết quả đầu tiên nhanh không, có bị ngừng lâu giữa hai kết quả không và có kết thúc nhanh sau kết quả cuối không.

**Thời gian trễ (delay)** là thời gian giữa hai lần xuất liên tiếp, thường được tính cả:

- Thời gian từ lúc bắt đầu đến kết quả đầu tiên.
- Thời gian giữa hai kết quả liên tiếp.
- Thời gian từ kết quả cuối cùng đến khi thuật toán xác nhận đã hết kết quả.

Một thuật toán có **độ trễ đa thức** (polynomial delay) nếu mọi khoảng thời gian nói trên đều bị chặn bởi một đa thức theo kích thước đầu vào \(n\), không phụ thuộc số thứ tự của kết quả.

### 8.1. Vì sao delay hữu ích?

Giả sử một bài toán có hàng tỷ kết quả. Người dùng có thể không cần chờ toàn bộ danh sách hoàn tất; họ muốn nhận kết quả đầu tiên và tiếp tục nhận kết quả đều đặn.

Hai thuật toán có cùng tổng thời gian nhưng trải nghiệm khác nhau:

- Thuật toán A mất rất lâu để tìm kết quả đầu tiên rồi xuất nhanh phần còn lại.
- Thuật toán B tìm kết quả đầu tiên nhanh và tiếp tục xuất từng kết quả với khoảng cách thời gian được giới hạn.

Đối với hệ thống tương tác, B có thể hữu ích hơn dù tổng thời gian hai thuật toán tương tự nhau.

### 8.2. Delay và output-polynomial

Độ trễ đa thức là một bảo đảm mạnh về tiến độ xuất từng kết quả. Nếu mỗi kết quả có biểu diễn không rỗng và phần xuất được tính vào delay, một thuật toán có delay đa thức thường có tổng thời gian đa thức theo \(n\) và số lượng kết quả \(K\). Vì \(K\) không vượt quá kích thước đầu ra \(L\) theo đơn vị bản ghi có dấu phân cách, tổng thời gian cũng có thể được chặn đa thức theo \(n+L\).

Chiều ngược lại không luôn đúng. Một thuật toán có tổng thời gian đa thức theo \(n+L\) vẫn có thể dành một khoảng rất dài trước khi xuất kết quả đầu tiên rồi mới ghi phần lớn đầu ra. Tổng thời gian tốt theo kích thước đầu ra không tự động bảo đảm delay nhỏ theo kích thước đầu vào.

Khi đọc một kết quả nghiên cứu về thuật toán liệt kê, hãy kiểm tra tác giả đang chứng minh tổng thời gian, thời gian trung bình giữa các kết quả hay delay tối đa.

## 9. Bộ nhớ khi liệt kê nhiều kết quả

Đầu ra lớn tạo ra một câu hỏi khác: thuật toán có cần giữ toàn bộ kết quả trong bộ nhớ trước khi trả về không?

### 9.1. Lưu toàn bộ kết quả

Nếu chương trình tạo một danh sách chứa tất cả \(K\) kết quả, bộ nhớ dành cho đầu ra có thể cần \(\Theta(L)\) đơn vị. Nếu \(L\) tăng theo hàm mũ, việc lưu toàn bộ đầu ra có thể vượt quá bộ nhớ khả dụng dù thuật toán có thể tạo từng kết quả một cách nhanh chóng.

Một API trả về một mảng dữ liệu chứa tất cả kết quả thường phải giữ cấu trúc đầu ra cho đến khi hoàn tất việc tạo dữ liệu hoặc chuyển giao nó cho tầng tiếp theo. Khi đánh giá bộ nhớ, phải tính cả phần dữ liệu này nếu nó tồn tại đồng thời.

### 9.2. Xuất tuần tự (streaming)

Nếu giao diện cho phép ghi từng kết quả ngay khi tìm thấy, thuật toán có thể dùng cách xuất tuần tự:

1. Tìm kết quả tiếp theo.
2. Ghi kết quả đó ra đầu ra.
3. Giải phóng hoặc tái sử dụng bộ đệm của kết quả vừa ghi.
4. Tiếp tục tìm kết quả tiếp theo.

Cách này có thể giảm bộ nhớ đầu ra đang giữ từ \(O(L)\) xuống còn \(O(\ell_{\max})\), trong đó \(\ell_{\max}\) là kích thước bản ghi lớn nhất đang được tạo, cộng với bộ nhớ trạng thái của thuật toán và bộ đệm I/O.

Streaming không tự làm giảm tổng số bit phải xuất hoặc tổng thời gian xuất. Nó chủ yếu giảm nhu cầu giữ toàn bộ danh sách và cho phép người dùng nhận kết quả sớm.

### 9.3. Bộ nhớ làm việc và bộ nhớ đầu ra

Khi báo cáo không gian, cần tách:

- **Bộ nhớ làm việc:** dữ liệu và trạng thái thuật toán cần để tiếp tục tính toán.
- **Bộ nhớ đệm đầu ra:** vùng tạm để định dạng hoặc gom dữ liệu trước khi ghi.
- **Bộ nhớ lưu kết quả:** vùng giữ những kết quả đã tạo nhưng chưa chuyển đi.
- **Bộ nhớ đầu vào:** dữ liệu ban đầu.

Một thuật toán có thể dùng \(O(n)\) bộ nhớ làm việc và streaming các kết quả, trong khi một phiên bản khác dùng \(O(L)\) bộ nhớ để lưu tất cả. Không nên gộp các phần này nếu mục tiêu là đánh giá khả năng xử lý đầu ra lớn.

## 10. Nén và biểu diễn ngầm kết quả

Cận dưới \(\Omega(L)\) áp dụng khi yêu cầu phải xuất đầu ra tường minh có độ dài \(L\) trong mô hình xuất đã chọn. Nếu đề bài cho phép một biểu diễn nén hoặc mô tả ngầm, kích thước dữ liệu phải xuất có thể nhỏ hơn nhiều.

Ví dụ, tập tất cả chuỗi nhị phân độ dài \(n\) có \(2^n\) phần tử. Nếu yêu cầu ghi từng chuỗi, đầu ra có ít nhất \(n2^n\) bit, chưa kể dấu phân cách. Nhưng nếu được phép trả về mô tả “mọi chuỗi nhị phân có độ dài \(n\)”, mô tả đó có kích thước chỉ tỷ lệ với \(\log n\) hoặc kích thước tham số cần mã hóa, tùy định dạng.

Hai kết quả này không giải cùng một hợp đồng đầu ra:

- Danh sách tường minh cho phép người nhận truy cập từng chuỗi ngay mà không cần tự sinh.
- Mô tả ngầm yêu cầu người nhận hiểu quy tắc và có thể phải tự sinh các phần tử khi cần.

Khi dùng nén, cần công bố:

- Định dạng nén và kích thước biểu diễn.
- Thời gian tạo biểu diễn.
- Thời gian giải nén hoặc sinh một kết quả.
- Bộ nhớ cần cho giải nén.
- Người nhận có chấp nhận biểu diễn ngầm hay bắt buộc nhận danh sách tường minh.

Không được dùng kích thước mô tả nén để báo cáo chi phí của nhiệm vụ yêu cầu xuất từng kết quả nếu người nhận vẫn phải giải nén toàn bộ danh sách.

## 11. Thứ tự kết quả, trùng lặp và định dạng

Yêu cầu đầu ra có thể làm thay đổi đáng kể chi phí ngoài việc ghi nội dung.

### 11.1. Có yêu cầu thứ tự không?

Nếu kết quả có thể được xuất theo bất kỳ thứ tự nào, thuật toán có thể tạo chúng theo thứ tự tự nhiên của quá trình tìm kiếm. Nếu đề bài yêu cầu sắp xếp kết quả theo một khóa, thuật toán có thể phải lưu hoặc sắp xếp chúng.

Nếu có \(K\) kết quả và mỗi kết quả được xem là một bản ghi có khóa so sánh, việc sắp xếp có thể cần \(O(K\log K)\) phép so sánh trong mô hình so sánh, ngoài chi phí xuất \(L\). Nếu khóa hoặc bản ghi có độ dài biến đổi, chi phí so sánh cũng có thể phụ thuộc độ dài dữ liệu.

### 11.2. Có thể có kết quả trùng lặp không?

Một quá trình tìm kiếm có thể tạo cùng một nghiệm qua nhiều nhánh. Nếu đầu ra yêu cầu mỗi nghiệm chỉ xuất một lần, thuật toán cần tránh hoặc loại bỏ trùng lặp.

Một tập đã thăm, bảng băm hoặc cấu trúc sắp xếp có thể giúp loại trùng, nhưng chúng cần thời gian và bộ nhớ. Nếu đầu ra cho phép trùng lặp, chi phí và tính đúng đắn của thuật toán được định nghĩa khác.

### 11.3. Định dạng cũng là đầu ra

Nếu mỗi bản ghi cần nhãn, dấu ngoặc, dấu phẩy, dấu xuống dòng hoặc mã hóa Unicode, các thành phần đó đều đóng góp vào \(L\). Chuyển số nguyên sang chuỗi thập phân có chi phí phụ thuộc số chữ số. Mã hóa ký tự Unicode sang UTF-8 có thể cần số byte khác số ký tự.

Vì vậy, khi ước lượng kích thước đầu ra, không nên chỉ đếm số giá trị logic. Hãy tính cả định dạng mà hệ thống thực sự phải ghi hoặc truyền.

## 12. Quy trình phân tích bài toán liệt kê

Có thể dùng trình tự sau khi đánh giá một thuật toán phải tạo nhiều kết quả:

1. **Xác định hợp đồng đầu ra.** Cần một kết quả, số lượng kết quả hay tất cả kết quả? Có yêu cầu thứ tự và loại bỏ trùng lặp không?
2. **Xác định cách mã hóa.** Mỗi kết quả được biểu diễn bằng bit, byte, ký tự, chỉ số, danh sách hay cấu trúc nén?
3. **Tính số lượng kết quả \(K\).** Tìm một công thức hoặc cận trên phù hợp theo đầu vào.
4. **Tính độ dài từng kết quả.** Nếu độ dài thay đổi, xác định tổng \(L=\sum_i\ell_i+D\).
5. **Áp dụng cận dưới xuất.** Với đầu ra tường minh và xuất tuần tự, tổng thời gian ít nhất là \(\Omega(L)\).
6. **Phân tích phần tìm kiếm.** Đếm chi phí để tìm nghiệm, kiểm tra, loại trùng và duy trì trạng thái.
7. **Phân tích delay.** Xác định thời gian trước kết quả đầu tiên, giữa các kết quả và sau kết quả cuối.
8. **Phân tích bộ nhớ.** Tách bộ nhớ làm việc, bộ đệm, đầu vào và vùng lưu kết quả.
9. **Kiểm tra khả năng streaming hoặc nén.** Chỉ dùng khi hợp đồng đầu ra cho phép.
10. **Báo cáo theo đầu vào và đầu ra.** Dùng \(T(n,L)\), \(T(n,K)\) hoặc biểu thức tương đương phù hợp với độ dài bản ghi.

## 13. Ví dụ tổng hợp: liệt kê các nghiệm thỏa điều kiện

Giả sử một bài toán có đầu vào kích thước \(n\) và có \(K\) nghiệm. Mỗi nghiệm \(i\) có độ dài \(\ell_i\), tổng độ dài là \(L\). Một thuật toán liệt kê có thể gồm:

- Tiền xử lý đầu vào với chi phí \(P(n)\).
- Tìm hoặc cập nhật trạng thái để tạo nghiệm kế tiếp.
- Định dạng và ghi nghiệm.
- Kết thúc khi không còn nghiệm.

Nếu thuật toán có delay tối đa \(d(n)\) cho mỗi kết quả, bao gồm cả thời gian trước kết quả đầu và sau kết quả cuối, một dạng cận tổng thời gian là:

\[
T(n,K,L)=O(P(n)+(K+1)d(n)+L),
\]

nếu việc ghi \(L\) đơn vị đầu ra chưa được tính đầy đủ trong \(d(n)\). Nếu delay đã bao gồm toàn bộ định dạng và xuất của từng kết quả, không cộng lại \(L\) lần nữa.

Biểu thức này cho thấy ba nguồn chi phí: tiền xử lý, khoảng thời gian để tìm từng kết quả và tổng lượng dữ liệu phải ghi. Cần định nghĩa delay thật rõ để tránh đếm hai lần hoặc bỏ sót phần xuất.

Nếu \(K=0\), thuật toán vẫn có thể cần thời gian tiền xử lý và thời gian xác nhận không có nghiệm. Nếu \(K\) lớn, tổng thời gian tăng theo số kết quả và kích thước biểu diễn. Nếu các nghiệm dài khác nhau, \(L\) là tham số phản ánh chính xác hơn \(K\).

## 14. Những lỗi thường gặp

- **Chỉ phân tích theo kích thước đầu vào.** Với bài toán liệt kê, tổng đầu ra có thể lớn hơn đầu vào theo hàm mũ hoặc giai thừa.
- **Đồng nhất số lượng kết quả với kích thước đầu ra.** Một kết quả có thể là một bit hoặc một đường đi dài hàng nghìn đỉnh.
- **Bỏ qua cận dưới xuất.** Nếu phải ghi tường minh \(L\) đơn vị dữ liệu, thuật toán không thể hoàn thành phần xuất trong thời gian \(o(L)\) theo mô hình tuần tự.
- **Gọi mọi thuật toán output-polynomial là polynomial-time theo đầu vào.** Đầu ra có thể lớn theo hàm mũ của kích thước đầu vào.
- **Dùng \(K\) thay cho \(L\) khi độ dài bản ghi biến đổi.** Cần tính tổng độ dài thực tế hoặc một cận đủ chặt.
- **Nhầm tổng thời gian với delay.** Tổng thời gian tốt không bảo đảm kết quả đầu tiên xuất hiện sớm hoặc khoảng cách giữa các kết quả ngắn.
- **Cho rằng streaming làm giảm tổng lượng xuất.** Streaming giảm bộ nhớ lưu kết quả và có thể cải thiện thời gian nhận kết quả đầu tiên; nó không xóa cận dưới \(\Omega(L)\).
- **Không tính dấu phân cách và mã hóa.** Dữ liệu định dạng thực tế có thể lớn hơn số giá trị logic.
- **Không tính chi phí sắp xếp hoặc loại trùng.** Yêu cầu thứ tự và duy nhất có thể tạo thêm thời gian, bộ nhớ.
- **Dùng mô tả nén cho nhiệm vụ yêu cầu danh sách tường minh.** Phải tuân thủ hợp đồng đầu ra và tính cả chi phí giải nén nếu người nhận cần mọi phần tử.
- **Nhầm bài toán đếm với liệt kê.** Trả về số nghiệm thường có đầu ra ngắn hơn rất nhiều so với xuất từng nghiệm, nhưng chi phí tính số nghiệm vẫn cần phân tích riêng.

## 15. Bài tập tự kiểm tra

### Bài 1: Liệt kê tập con

Một tập có \(n\) phần tử. Thuật toán phải xuất mọi tập con dưới dạng chuỗi bit độ dài \(n\). Hãy tính số kết quả và kích thước đầu ra.

**Lời giải.** Có \(K=2^n\) tập con. Mỗi tập con cần \(n\) bit, nên tổng đầu ra là \(L=n2^n\) bit, chưa tính dấu phân cách. Do đó, thời gian xuất tường minh có cận dưới \(\Omega(n2^n)\).

### Bài 2: Số lượng kết quả không đủ để ước lượng đầu ra

Hai thuật toán đều xuất \(K\) đường đi. Thuật toán A có đường đi dài trung bình 3 đỉnh, thuật toán B có đường đi dài trung bình \(n/2\) đỉnh. Đại lượng nào cần dùng để so sánh chi phí xuất?

**Lời giải.** Cần dùng tổng độ dài các đường đi \(L=\sum_i |P_i|\), cùng phần định dạng. Với giả định trung bình đã nêu, A có tổng số đỉnh đầu ra xấp xỉ \(3K\), còn B xấp xỉ \(Kn/2\). Chỉ biết \(K\) không đủ.

### Bài 3: Đầu vào nhị phân

Đầu vào là số nguyên \(N\) được mã hóa nhị phân, thuật toán phải in tất cả số từ 1 đến \(N\). Vì sao thời gian tuyến tính theo \(N\) có thể là thời gian mũ theo kích thước đầu vào?

**Lời giải.** Độ dài mã hóa đầu vào là \(m=\Theta(\log N)\), nên \(N\) có thể tăng như \(2^m\). Chỉ riêng việc in \(N\) số đã cần ít nhất \(\Omega(N)\) bản ghi và thường \(\Theta(N\log N)\) ký tự hoặc bit theo cách biểu diễn. Do đó, thời gian tuyến tính theo giá trị \(N\) là mũ theo \(m\).

### Bài 4: Delay và tổng thời gian

Một thuật toán hoàn thành toàn bộ danh sách trong thời gian đa thức theo \(n+L\), nhưng chỉ xuất kết quả đầu tiên sau thời gian \(2^n\). Có thể kết luận thuật toán có polynomial delay không?

**Lời giải.** Không. Polynomial delay yêu cầu cả thời gian trước kết quả đầu tiên, giữa các kết quả và sau kết quả cuối đều được chặn bởi một đa thức theo kích thước đầu vào \(n\). Khoảng chờ \(2^n\) trước kết quả đầu tiên vi phạm điều kiện này, dù tổng thời gian có thể đa thức theo kích thước đầu ra \(L\).

### Bài 5: Streaming và bộ nhớ

Một thuật toán có thể tìm từng nghiệm và ghi ngay ra tệp. Vì sao bộ nhớ của nó có thể nhỏ hơn phiên bản lưu toàn bộ kết quả?

**Lời giải.** Phiên bản lưu toàn bộ phải giữ khoảng \(L\) đơn vị dữ liệu đầu ra cùng lúc. Phiên bản streaming chỉ cần trạng thái tìm kiếm, bộ đệm ghi và bộ nhớ cho bản ghi đang tạo, có thể là \(O(S+\ell_{\max})\) với \(S\) là bộ nhớ làm việc và \(\ell_{\max}\) là kích thước bản ghi lớn nhất. Tổng thời gian và tổng lượng dữ liệu ghi vẫn phải tính đủ.

## 16. Kết luận

Với bài toán yêu cầu liệt kê nhiều kết quả, kích thước đầu ra là một phần thiết yếu của phân tích độ phức tạp. Số lượng kết quả \(K\) và tổng độ dài biểu diễn \(L\) là hai đại lượng khác nhau; nếu kết quả có độ dài biến đổi, cần theo dõi cả hai hoặc dùng trực tiếp \(L\).

Khi phải xuất tường minh \(L\) đơn vị dữ liệu, phần xuất có cận dưới \(\Omega(L)\). Vì vậy, nên mô tả thời gian theo cả kích thước đầu vào và đầu ra, đồng thời xét delay, bộ nhớ làm việc, định dạng, thứ tự, trùng lặp và khả năng streaming. Nếu dùng biểu diễn nén hoặc ngầm, phải nói rõ hợp đồng đầu ra đã thay đổi như thế nào. Một phân tích tốt cho biết phần chi phí nào do thuật toán tạo ra và phần nào là giới hạn không thể tránh khỏi của lượng kết quả mà bài toán yêu cầu.
