# So sánh hằng số, logarit, tuyến tính và tuyến tính nhân logarit

Khi đánh giá một thuật toán, câu hỏi quan trọng không chỉ là chương trình chạy nhanh đến đâu với một bộ dữ liệu cụ thể, mà còn là thời gian và bộ nhớ thay đổi thế nào khi kích thước đầu vào tăng lên. Một thuật toán xử lý vài trăm phần tử rất nhanh có thể trở nên không phù hợp khi phải xử lý hàng triệu phần tử. Phân tích tốc độ tăng trưởng giúp dự đoán sự thay đổi đó và so sánh các cách giải quyết cùng một bài toán.

Bài học này thuộc chương **Tốc độ tăng trưởng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn cần xét cận dưới, độ khó của bài toán, thuật toán song song, chi phí vào/ra và phép đo thực nghiệm. Bốn tốc độ tăng trưởng được so sánh ở đây là nền tảng để thực hiện những đánh giá đó.

## 1. Kích thước đầu vào và tốc độ tăng trưởng

Gọi \(n\) là kích thước đầu vào. Tùy bài toán, \(n\) có thể là số phần tử trong mảng, số ký tự trong chuỗi, số bản ghi cần xử lý hoặc số đỉnh của đồ thị. Với đồ thị, chỉ một biến \(n\) đôi khi chưa đủ: số cạnh \(m\) cũng có thể ảnh hưởng đáng kể đến chi phí.

Ta thường mô tả thời gian chạy bằng \(T(n)\), tức số phép toán cơ bản mà thuật toán thực hiện trên đầu vào có kích thước \(n\). Bộ nhớ phụ được mô tả tương tự bằng \(S(n)\). Phép toán cơ bản có thể là phép so sánh, phép gán, phép truy cập phần tử hoặc một thao tác khác phù hợp với thuật toán đang phân tích.

Trong mô hình RAM đơn giản, ta giả định các phép toán trên một từ nhớ có chi phí hằng số. Đây là mô hình hữu ích để so sánh cấu trúc thuật toán, nhưng không mô tả đầy đủ mọi chi phí của máy tính thật. Truy cập đĩa, truyền dữ liệu qua mạng, cấp phát bộ nhớ và độ trễ bộ nhớ đệm có thể làm thay đổi thời gian thực tế.

Phân tích tiệm cận tập trung vào xu hướng khi \(n\) đủ lớn. Ta quan tâm hàm tăng nhanh hay chậm, thay vì cố dự đoán chính xác số mili giây trên một máy cụ thể. Bốn nhóm thường gặp có thứ tự tăng trưởng:

\[
1 \prec \log n \prec n \prec n\log n.
\]

Ký hiệu \(\prec\) ở đây có nghĩa là hàm bên trái tăng chậm hơn hàm bên phải khi \(n\) tiến đến vô hạn.

## 2. Tăng trưởng hằng số: \(\Theta(1)\)

Một thuật toán có thời gian tăng trưởng hằng số nếu số phép toán không phụ thuộc vào kích thước đầu vào. Ta viết \(T(n)=\Theta(1)\).

Ví dụ, nếu mảng hỗ trợ truy cập theo chỉ số trong mô hình RAM, lấy phần tử ở vị trí đã biết chỉ cần một số thao tác cố định:

~~~text
gia_tri = mang[vi_tri]
~~~

Việc đọc một trường có độ dài cố định từ một bản ghi cũng thường được xem là thời gian hằng số. Tương tự, kiểm tra một điều kiện đơn giản hoặc đổi chỗ hai biến cần số thao tác cố định.

“Hằng số” không có nghĩa là thao tác tức thì. Một thao tác có thể mất một phần triệu giây hoặc lâu hơn, nhưng nếu chi phí đó không tăng theo \(n\), mô hình tiệm cận vẫn xếp nó vào \(\Theta(1)\).

Cần chú ý đến giả định về kích thước dữ liệu. Nếu lấy một chuỗi rồi sao chép toàn bộ chuỗi, chi phí phụ thuộc vào độ dài chuỗi và không còn là hằng số. Nếu tính độ dài mảng bằng cách duyệt từng phần tử, thao tác đó là tuyến tính; nếu cấu trúc dữ liệu lưu sẵn độ dài, việc đọc trường độ dài có thể là hằng số.

Một lần thêm phần tử vào mảng động thường có chi phí hằng số, nhưng khi vùng chứa hết chỗ, hệ thống phải cấp vùng nhớ lớn hơn và sao chép các phần tử cũ. Vì thế, một lần thêm riêng lẻ có thể tốn \(\Theta(n)\), trong khi chi phí trung bình khấu hao trên một chuỗi nhiều lần thêm là \(\Theta(1)\). Đây là ví dụ cho thấy cần phân biệt thời gian của một thao tác với chi phí khấu hao của cả chuỗi thao tác.

## 3. Tăng trưởng logarit: \(\Theta(\log n)\)

Thời gian logarit thường xuất hiện khi mỗi bước làm giảm kích thước phần bài toán còn phải xử lý theo một tỉ lệ cố định, chẳng hạn chia đôi.

### 3.1. Tìm kiếm nhị phân

Tìm kiếm nhị phân áp dụng cho dãy đã được sắp xếp. Mỗi lần so sánh phần tử ở giữa với giá trị cần tìm, thuật toán loại bỏ được khoảng một nửa phạm vi còn lại.

~~~text
trai = 0
phai = n - 1

while trai <= phai:
    giua = floor((trai + phai) / 2)
    if mang[giua] == x:
        return giua
    if mang[giua] < x:
        trai = giua + 1
    else:
        phai = giua - 1

return KHONG_TIM_THAY
~~~

Sau \(k\) lần chia đôi, số phần tử còn lại không vượt quá khoảng \(n/2^k\). Quá trình kết thúc khi phạm vi còn tối đa một phần tử:

\[
\frac{n}{2^k}\leq 1
\quad\Longrightarrow\quad
k\geq \log_2 n.
\]

Do đó số vòng lặp là \(\Theta(\log n)\). Nếu tìm thấy ngay ở lần so sánh đầu tiên, trường hợp tốt nhất có thể là \(\Theta(1)\); cận thời gian xấu nhất vẫn là \(\Theta(\log n)\).

### 3.2. Vòng lặp nhân hoặc chia biến đếm

Một vòng lặp có biến tăng gấp đôi sau mỗi lần lặp cũng chạy theo số lần nhân đôi cần thiết để đạt \(n\):

~~~text
k = 1
while k < n:
    xu_ly_mot_buoc()
    k = 2 * k
~~~

Sau \(i\) vòng, \(k=2^i\). Điều kiện dừng xảy ra khi \(2^i\geq n\), nên số vòng là \(\lceil\log_2 n\rceil\), tức \(\Theta(\log n)\).

Ngược lại, nếu biến bị chia đôi cho đến khi bằng không hoặc nhỏ hơn một, số vòng cũng có cấp tăng trưởng logarit. Khi phân tích vòng lặp, hãy theo dõi số lần biến đổi theo cấp số nhân thay vì chỉ đếm số dòng lệnh.

### 3.3. Cơ số của logarit

Trong phân tích thuật toán, \(\log n\) thường được viết mà không ghi cơ số. Với mọi cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hai biểu thức chỉ khác nhau bởi một hệ số hằng số, vì vậy chúng thuộc cùng lớp \(\Theta(\log n)\). Cơ số 2 tự nhiên xuất hiện trong các thuật toán chia đôi, nhưng đổi sang cơ số 10 hoặc cơ số \(e\) không làm thay đổi lớp tăng trưởng tiệm cận.

## 4. Tăng trưởng tuyến tính: \(\Theta(n)\)

Thời gian tuyến tính tăng tỉ lệ với số phần tử đầu vào. Nếu số phép toán cần thực hiện gần bằng một số hằng lần \(n\), ta có \(T(n)=\Theta(n)\).

Ví dụ, tính tổng các phần tử của một mảng cần xem xét từng phần tử:

~~~text
tong = 0
for moi_phan_tu trong mang:
    tong = tong + moi_phan_tu
return tong
~~~

Vòng lặp chạy đúng \(n\) lần. Mỗi lần thực hiện một số phép toán hằng số, nên:

\[
T(n)=c_1n+c_2=\Theta(n).
\]

Tìm giá trị lớn nhất trong một mảng chưa sắp xếp cũng cần thời gian tuyến tính: trong trường hợp tổng quát, thuật toán phải kiểm tra mọi phần tử để chắc chắn không bỏ sót giá trị lớn nhất. Duyệt một danh sách để lọc các phần tử thỏa điều kiện cũng thường là \(\Theta(n)\).

Một vòng lặp chạy từ 1 đến \(n\) thường tạo ra chi phí tuyến tính nếu thân vòng lặp có chi phí hằng số. Tuy nhiên, nếu thân vòng lặp lại gọi một thủ tục tốn \(\Theta(\log n)\), tổng chi phí trở thành \(\Theta(n\log n)\). Vì vậy, không thể chỉ nhìn số vòng lặp ngoài cùng; phải phân tích cả chi phí bên trong.

## 5. Tăng trưởng tuyến tính nhân logarit: \(\Theta(n\log n)\)

Nhóm \(n\log n\), còn gọi là tuyến tính nhân logarit hoặc linearithmic, thường xuất hiện trong thuật toán chia để trị có \(\Theta(n)\) công việc ở mỗi cấp và \(\Theta(\log n)\) cấp.

### 5.1. Sắp xếp trộn

Sắp xếp trộn chia dãy thành hai nửa, sắp xếp từng nửa rồi trộn hai dãy con đã có thứ tự. Ở một cấp đệ quy, tổng số phần tử được xử lý khi trộn là \(n\), nên công việc của cấp đó là \(\Theta(n)\). Việc chia đôi tạo ra khoảng \(\log_2 n\) cấp trước khi các dãy con chỉ còn một phần tử.

Hệ thức truy hồi có dạng:

\[
T(n)=2T(n/2)+cn,\qquad T(1)=d,
\]

trong đó \(c,d\) là các hằng số dương. Có thể hình dung cây đệ quy như sau:

~~~text
Cap 0:                 n
                     /   \
Cap 1:             n/2     n/2
                   / \     / \
Cap 2:           ...       ...
                  ...
Cap cuoi:       cac day con kich thuoc 1
~~~

Ở mỗi cấp, tổng kích thước các dãy cần trộn vẫn là \(n\). Có \(\Theta(\log n)\) cấp, do đó:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
     =\Theta(n\log n).
\]

Sắp xếp trộn có thời gian \(\Theta(n\log n)\) trong các trường hợp tốt, trung bình và xấu theo cách cài đặt chuẩn. Nó thường cần thêm \(\Theta(n)\) bộ nhớ phụ để trộn các dãy.

### 5.2. Vòng lặp lồng nhau với vòng trong logarit

Xét cấu trúc:

~~~text
for i = 1 to n:
    k = 1
    while k < n:
        xu_ly_mot_buoc()
        k = 2 * k
~~~

Vòng ngoài chạy \(n\) lần. Với mỗi lần của vòng ngoài, vòng trong chạy \(\Theta(\log n)\) lần. Tổng số lần thực hiện thân trong là:

\[
n\cdot\Theta(\log n)=\Theta(n\log n).
\]

Đây là phép nhân số lần lặp của hai vòng lặp lồng nhau. Nó khác với hai vòng lặp đều chạy \(n\) lần, vốn thường tạo ra \(\Theta(n^2)\) phép toán.

## 6. So sánh định lượng và thứ tự tăng trưởng

Bảng sau dùng logarit cơ số 2 để minh họa. Các giá trị là số phép toán tương đối của từng hàm, không phải thời gian chạy thực tế.

| Kích thước \(n\) | \(\log_2 n\) | \(n\) | \(n\log_2 n\) |
|---:|---:|---:|---:|
| 16 | 4 | 16 | 64 |
| 1.024 | 10 | 1.024 | 10.240 |
| 1.000.000 | khoảng 19,93 | 1.000.000 | khoảng 19.931.569 |

Khi \(n\) tăng từ 1.024 lên 1.000.000, hàm logarit chỉ tăng từ 10 lên khoảng 19,93. Hàm tuyến tính tăng theo tỉ lệ của \(n\), còn \(n\log n\) tăng nhanh hơn tuyến tính vì nó còn có thêm thừa số logarit.

Thứ tự có thể chứng minh bằng cách xét tỉ số:

\[
\lim_{n\to\infty}\frac{\log n}{1}=\infty,
\qquad
\lim_{n\to\infty}\frac{n}{\log n}=\infty,
\qquad
\lim_{n\to\infty}\frac{n\log n}{n}=\infty.
\]

Vì vậy, với \(n\) đủ lớn:

\[
\Theta(1)\;<\;\Theta(\log n)\;<\;\Theta(n)\;<\;\Theta(n\log n)
\]

theo tốc độ tăng trưởng. Dấu nhỏ hơn trong biểu thức này biểu thị tốc độ tăng, không phải khẳng định mọi chương trình thuộc lớp bên trái luôn chạy nhanh hơn mọi chương trình thuộc lớp bên phải trên mọi đầu vào.

## 7. Ký pháp \(O\), \(\Omega\) và \(\Theta\)

Các lớp tăng trưởng thường được mô tả bằng ba ký pháp tiệm cận:

- \(O(g(n))\) là cận trên tiệm cận: từ một kích thước đủ lớn trở đi, hàm chi phí không tăng nhanh hơn một hằng số nhân với \(g(n)\).
- \(\Omega(g(n))\) là cận dưới tiệm cận: từ một kích thước đủ lớn trở đi, hàm chi phí ít nhất bằng một hằng số dương nhân với \(g(n)\).
- \(\Theta(g(n))\) là cận chặt: hàm vừa có cận trên \(O(g(n))\), vừa có cận dưới \(\Omega(g(n))\).

Ví dụ:

\[
7n+20=\Theta(n),\qquad
3n\log n+5n=\Theta(n\log n).
\]

Hệ số hằng và các số hạng bậc thấp hơn không làm thay đổi lớp \(\Theta\) khi \(n\) đủ lớn. Trong ví dụ thứ hai, \(n\log n\) tăng nhanh hơn \(n\), nên số hạng \(5n\) không quyết định tốc độ tăng trưởng cuối cùng.

Cần dùng ký pháp đúng với điều muốn khẳng định. Nói một thuật toán có thời gian \(O(n)\) chỉ khẳng định một cận trên tuyến tính; thuật toán đó có thể thực tế chạy trong \(\Theta(1)\), \(\Theta(\log n)\) hoặc \(\Theta(n)\). Nếu đã chứng minh cả cận trên và cận dưới tuyến tính, cách diễn đạt chính xác hơn là \(\Theta(n)\).

Logarit thường chỉ được xét với \(n\) đủ lớn và dương. Trong mã thực tế, biểu thức như \(\log(n+1)\) có thể tiện hơn để tránh trường hợp \(n=0\), nhưng với \(n\) lớn, \(\log(n+1)\) và \(\log n\) có cùng tốc độ tăng trưởng.

## 8. Hệ số hằng, điểm giao và hiệu năng thực tế

Phân tích tiệm cận loại bỏ hệ số hằng, nhưng máy tính thực tế vẫn phải trả chi phí cho chúng. Giả sử hai thuật toán có số thao tác ước lượng:

\[
T_A(n)=8n,\qquad T_B(n)=n\log_2 n.
\]

Với \(n=128\), ta có \(T_A=1.024\) và \(T_B=896\), nên biểu thức của thuật toán B nhỏ hơn. Với \(n=1.024\), ta có \(T_A=8.192\) và \(T_B=10.240\), nên thuật toán A nhỏ hơn. Hai biểu thức đổi thứ tự quanh điểm \(\log_2 n=8\), tức \(n=256\).

Ví dụ này cho thấy một thuật toán \(n\log n\) có thể cạnh tranh tốt ở một khoảng kích thước nhất định, còn thuật toán tuyến tính có thể chiếm ưu thế khi đầu vào lớn hơn. Trên máy thật, điểm giao còn phụ thuộc vào chi phí của từng phép toán, cách truy cập bộ nhớ, khả năng tận dụng bộ nhớ đệm, cấp phát dữ liệu, trình biên dịch và phần cứng.

Do đó, phân tích tiệm cận và đo thực nghiệm trả lời hai câu hỏi bổ sung cho nhau. Phân tích tiệm cận cho biết xu hướng khi quy mô tăng; đo thực nghiệm cho biết chi phí trên môi trường triển khai cụ thể. Không nên suy ra thời gian chạy chính xác chỉ từ ký pháp \(O\), cũng không nên kết luận thuật toán mở rộng tốt chỉ từ một lần đo trên đầu vào nhỏ.

## 9. Thời gian tốt nhất, trung bình và xấu nhất

Một thuật toán có thể thực hiện số phép toán khác nhau trên các đầu vào cùng kích thước. Vì vậy, khi nêu độ phức tạp, cần nói rõ đang xét trường hợp nào:

- **Tốt nhất**: đầu vào thuận lợi nhất trong phạm vi đang xét.
- **Trung bình hoặc kỳ vọng**: chi phí trung bình theo một phân phối đầu vào hoặc theo ngẫu nhiên nội tại của thuật toán; cần nêu rõ đang lấy trung bình theo yếu tố nào.
- **Xấu nhất**: chi phí lớn nhất trong các đầu vào có kích thước đó.

Tìm kiếm nhị phân có thể kết thúc sau một lần so sánh nếu phần tử nằm ngay giữa, nhưng trường hợp xấu nhất vẫn là \(\Theta(\log n)\). Duyệt tìm trong mảng chưa sắp xếp có thể tìm thấy phần tử ngay đầu mảng trong trường hợp tốt nhất, nhưng trường hợp xấu nhất là \(\Theta(n)\).

Một thuật toán sắp xếp ngẫu nhiên có thể có thời gian kỳ vọng \(\Theta(n\log n)\) nhưng thời gian xấu nhất \(\Theta(n^2)\), tùy thuật toán và cách chọn phần tử chốt. Không được đồng nhất kỳ vọng theo ngẫu nhiên với chi phí khấu hao: kỳ vọng dựa trên một mô hình xác suất, còn phân tích khấu hao đánh giá tổng chi phí của một chuỗi thao tác ngay cả khi không có xác suất.

## 10. Cận dưới và giới hạn của bài toán

Tốc độ tăng trưởng của thuật toán cần được đặt cạnh cận dưới của chính bài toán. Cận dưới cho biết lượng công việc mà bất kỳ thuật toán nào trong một mô hình tính toán nhất định cũng phải thực hiện.

Ví dụ, nếu đầu vào là một mảng chưa sắp xếp và ta cần xác định phần tử lớn nhất, trong trường hợp xấu nhất phải kiểm tra mọi phần tử. Nếu bỏ qua một phần tử chưa đọc, phần tử đó có thể lớn hơn tất cả phần tử đã thấy. Vì thế bài toán có cận dưới \(\Omega(n)\) phép kiểm tra; thuật toán duyệt mảng \(\Theta(n)\) đạt cận này và là tối ưu về bậc tăng trưởng trong mô hình đó.

Với sắp xếp bằng phép so sánh, có cận dưới \(\Omega(n\log n)\) phép so sánh trong trường hợp xấu nhất. Sắp xếp trộn đạt \(\Theta(n\log n)\), do đó tối ưu về bậc tiệm cận trong mô hình sắp xếp dựa trên so sánh. Kết luận này có giả định cụ thể: nếu khóa là số nguyên trong miền giá trị bị giới hạn, một số thuật toán không dựa hoàn toàn vào so sánh có thể có chi phí khác, chẳng hạn phụ thuộc vào \(n\) và kích thước miền khóa.

Cận dưới giúp phân biệt một thuật toán chưa tốt với một bài toán vốn đòi hỏi nhiều công việc. Nếu thuật toán đã đạt cận dưới phù hợp, cải thiện đáng kể có thể cần thay đổi mô hình, tận dụng cấu trúc đặc biệt của dữ liệu hoặc thay đổi yêu cầu đầu ra.

## 11. Bộ nhớ, chi phí vào/ra và xử lý song song

### 11.1. Thời gian và bộ nhớ là hai đại lượng riêng

Hai thuật toán cùng có thời gian \(\Theta(n\log n)\) vẫn có thể dùng lượng bộ nhớ rất khác nhau. Sắp xếp trộn chuẩn cần \(\Theta(n)\) bộ nhớ phụ để trộn; một cách sắp xếp tại chỗ có thể chỉ cần \(\Theta(1)\) hoặc \(\Theta(\log n)\) bộ nhớ phụ, tùy thuật toán và cách tính ngăn xếp đệ quy.

Tìm kiếm nhị phân lặp có bộ nhớ phụ \(\Theta(1)\), trong khi phiên bản đệ quy thường dùng \(\Theta(\log n)\) ngăn xếp lời gọi. Khi đánh giá giải pháp, cần báo cáo riêng thời gian và bộ nhớ, đồng thời xác định có tính dữ liệu đầu vào, bộ đệm và ngăn xếp vào bộ nhớ phụ hay không.

### 11.2. Chi phí vào/ra

Mô hình RAM coi một lần truy cập phần tử có chi phí hằng số. Khi dữ liệu nằm trên đĩa hoặc thiết bị lưu trữ theo khối, chi phí chuyển dữ liệu có thể quan trọng hơn số phép toán CPU.

Gọi \(B\) là số phần tử có thể chuyển trong một khối. Quét tuần tự \(n\) phần tử cần khoảng \(\Theta(n/B)\) lần chuyển khối. Tìm kiếm nhị phân trên một mảng nằm trên đĩa có thể cần \(\Theta(\log n)\) lần truy cập khối ngẫu nhiên; cấu trúc cây B được thiết kế để có hệ số phân nhánh lớn và giảm số mức truy cập. Với dữ liệu lớn hơn bộ nhớ chính, sắp xếp ngoài thường tổ chức việc đọc và ghi theo các lượt tuần tự. Vì thế hai thuật toán có cùng số phép toán CPU vẫn có thể có thời gian thực tế khác nhau đáng kể do mẫu truy cập vào/ra.

### 11.3. Thuật toán song song

Khi có \(p\) bộ xử lý, thời gian chạy còn phụ thuộc vào lượng công việc tổng cộng và độ dài chuỗi phụ thuộc tuần tự. Gọi \(W(n)\) là tổng công việc và \(D(n)\) là độ dài đường găng, tức số bước tuần tự tối thiểu trên đường phụ thuộc dài nhất. Một cận dưới thường dùng là:

\[
T_p(n)\geq \max\left(\frac{W(n)}{p},D(n)\right).
\]

Nếu công việc là tuyến tính, chia đều cho nhiều bộ xử lý có thể giảm phần công việc trên mỗi bộ xử lý, nhưng vẫn còn chi phí phối hợp và đường găng. Phép giảm tổng song song có thể có tổng công việc \(\Theta(n)\) và độ sâu \(\Theta(\log n)\) khi tổ chức theo cây. Tăng số bộ xử lý mãi không làm thời gian giảm mãi, vì cuối cùng đường găng, chi phí giao tiếp hoặc chi phí đồng bộ sẽ chi phối.

Vì vậy, không thể chỉ lấy độ phức tạp tuần tự chia cho số bộ xử lý rồi xem đó là thời gian thực tế. Cần xét khả năng chia nhỏ công việc, phụ thuộc dữ liệu, chi phí truyền dữ liệu và số bộ xử lý hữu ích.

## 12. Đo thực nghiệm để kiểm tra dự đoán

Phép đo giúp kiểm tra cách cài đặt cụ thể có thể hiện xu hướng mà phân tích dự đoán hay không. Một quy trình đo có ích gồm các bước:

1. Xác định rõ \(n\) và cách tạo đầu vào. Nếu dữ liệu có nhiều dạng, chuẩn bị các bộ dữ liệu đại diện cho từng dạng.
2. Tăng kích thước theo cấp số nhân, chẳng hạn nhân đôi \(n\) sau mỗi lần đo. Cách chọn này giúp quan sát tốc độ tăng qua nhiều quy mô.
3. Đo nhiều lần trong điều kiện tương tự, loại bỏ hoặc ghi nhận ảnh hưởng của bước khởi động, biên dịch, bộ nhớ đệm và tác vụ nền. Dùng trung vị hoặc phân vị để giảm ảnh hưởng của lần đo bất thường.
4. Ghi cả thời gian, bộ nhớ đỉnh và các yếu tố môi trường như bộ xử lý, dung lượng RAM, phiên bản chương trình và cấu hình chạy.
5. So sánh tỉ lệ tăng giữa các kích thước, thay vì chỉ nhìn một con số thời gian.

Nếu tăng gấp đôi \(n\), các hàm lý tưởng có xu hướng thay đổi như sau:

| Hàm chi phí | Tỉ lệ gần đúng khi thay \(n\) bằng \(2n\) |
|---|---:|
| \(1\) | \(1\) |
| \(\log_2 n\) | \((\log_2 n+1)/\log_2 n\) |
| \(n\) | \(2\) |
| \(n\log_2 n\) | \(2(\log_2 n+1)/\log_2 n\) |

Với \(n\) lớn, tỉ lệ của hàm logarit tiến gần 1, tỉ lệ tuyến tính bằng 2, còn tỉ lệ \(n\log n\) lớn hơn 2 một chút và cũng tiến dần về 2. Đây là dấu hiệu để đối chiếu với dữ liệu đo. Nhiễu hệ thống, giới hạn bộ nhớ, tối ưu hóa của trình biên dịch và thay đổi hành vi bộ nhớ đệm có thể làm số đo lệch khỏi mô hình đơn giản.

Phép đo không thay thế chứng minh tính đúng đắn hoặc phân tích tiệm cận. Một tập dữ liệu hữu hạn không thể chứng minh một thuật toán có độ phức tạp \(\Theta(n)\) cho mọi đầu vào. Ngược lại, phân tích tiệm cận cũng không thể cho biết chính xác độ trễ của một dịch vụ trên phần cứng cụ thể. Cần dùng cả phân tích và thực nghiệm để đưa ra quyết định có cơ sở.

## 13. Quy trình phân tích một thuật toán

Khi gặp một thuật toán mới, có thể tiến hành theo trình tự sau:

1. **Xác định đầu vào**: nêu rõ \(n\) biểu thị điều gì; nếu có nhiều tham số như số đỉnh và số cạnh, hãy giữ chúng riêng.
2. **Chọn phép toán cần đếm**: xác định phép so sánh, truy cập, phép tính hoặc lần chuyển dữ liệu đại diện cho chi phí.
3. **Đếm vòng lặp**: xác định số lần lặp của từng vòng. Vòng tăng từng đơn vị thường gợi ý tuyến tính; vòng nhân hoặc chia theo tỉ lệ cố định thường gợi ý logarit.
4. **Phân tích phần lồng nhau**: nhân số lần lặp khi các vòng thực sự lồng nhau; dùng tổng khi số lần lặp của vòng trong thay đổi theo vòng ngoài.
5. **Phân tích đệ quy**: lập hệ thức truy hồi, xác định số nhánh, kích thước bài toán con và công việc ở mỗi cấp.
6. **Xác định trường hợp**: ghi rõ tốt nhất, trung bình/kỳ vọng hay xấu nhất và giả định về phân phối đầu vào nếu có.
7. **Phân tích bộ nhớ**: tính dữ liệu phụ, bộ đệm và ngăn xếp đệ quy.
8. **So sánh với cận dưới và môi trường chạy**: xem thuật toán có đạt cận dưới phù hợp không, dữ liệu có vượt RAM không và có thể song song hóa phần nào.
9. **Đo kiểm**: chạy trên các kích thước tăng dần và đối chiếu xu hướng với mô hình đã phân tích.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng mọi vòng lặp đều tuyến tính**: vòng lặp nhân đôi biến đếm thường là logarit; một vòng tuyến tính chứa vòng logarit thường là \(n\log n\).
- **Nhầm hai vòng lặp lồng nhau với \(n\log n\)**: nếu cả hai cùng chạy \(n\) lần, tổng số lượt thường là \(n^2\).
- **Bỏ qua chi phí trong thân vòng lặp**: một vòng chạy \(n\) lần không bảo đảm thời gian \(\Theta(n)\) nếu mỗi lần gọi một thao tác có chi phí phụ thuộc \(n\).
- **Coi \(O(n)\) luôn là \(\Theta(n)\)**: \(O(n)\) chỉ là cận trên; muốn kết luận cận chặt cần thêm cận dưới.
- **Cho rằng hệ số hằng không quan trọng trong thực tế**: hệ số không đổi lớp tiệm cận nhưng có thể quyết định thuật toán nào nhanh hơn ở quy mô đang triển khai.
- **Đồng nhất thời gian với bộ nhớ**: hai đại lượng cần được phân tích độc lập.
- **Đồng nhất kỳ vọng với khấu hao**: một đại lượng dựa trên phân phối xác suất; đại lượng kia phân bổ tổng chi phí của một chuỗi thao tác.
- **Chỉ đo một kích thước đầu vào**: một điểm đo không cho thấy xu hướng mở rộng.

## 15. Tự kiểm tra

**Câu 1.** Một thuật toán truy cập đúng một phần tử mảng bằng chỉ số đã biết. Trong mô hình RAM, thời gian của thao tác này thuộc lớp nào?

**Đáp án:** \(\Theta(1)\), vì số thao tác không phụ thuộc vào số phần tử của mảng theo giả định truy cập mảng của mô hình.

**Câu 2.** Một vòng lặp bắt đầu với \(k=1\), mỗi lần nhân \(k\) với 2 và dừng khi \(k\geq n\). Số vòng lặp thuộc lớp nào?

**Đáp án:** \(\Theta(\log n)\), vì sau \(i\) lần lặp, \(k=2^i\), nên cần khoảng \(\log_2 n\) lần nhân đôi.

**Câu 3.** Một thuật toán duyệt toàn bộ \(n\) phần tử và thực hiện một số phép toán cố định cho mỗi phần tử. Thời gian thuộc lớp nào?

**Đáp án:** \(\Theta(n)\), vì có \(n\) lần xử lý với chi phí mỗi lần là hằng số.

**Câu 4.** Một vòng ngoài chạy \(n\) lần; trong mỗi lần, vòng trong nhân đôi biến đếm cho đến khi đạt \(n\). Thời gian thuộc lớp nào nếu thân trong có chi phí hằng số?

**Đáp án:** \(\Theta(n\log n)\), vì có \(n\) lượt vòng ngoài và \(\Theta(\log n)\) lượt vòng trong cho mỗi lượt ngoài.

**Câu 5.** Vì sao sắp xếp trộn chuẩn có thời gian \(\Theta(n\log n)\)?

**Đáp án:** Mỗi cấp của cây đệ quy xử lý tổng cộng \(\Theta(n)\) phần tử khi trộn, và việc chia đôi tạo ra \(\Theta(\log n)\) cấp. Nhân hai đại lượng cho kết quả \(\Theta(n\log n)\).

**Câu 6.** Nếu một thuật toán có thời gian \(O(n)\), ta có thể kết luận thời gian của nó là \(\Theta(n)\) không?

**Đáp án:** Không. \(O(n)\) chỉ cho biết cận trên tuyến tính. Cần chứng minh thêm cận dưới \(\Omega(n)\) mới kết luận được \(\Theta(n)\).

**Câu 7.** Vì sao một thuật toán tuyến tính có thể chạy chậm hơn thuật toán \(n\log n\) trên đầu vào nhỏ?

**Đáp án:** Hệ số hằng, chi phí khởi tạo và chi phí của các phép toán có thể lớn hơn ở thuật toán tuyến tính. Ký pháp tiệm cận mô tả xu hướng khi \(n\) đủ lớn, không quyết định thứ tự thời gian ở mọi kích thước.

**Câu 8.** Khi dữ liệu nằm trên đĩa, vì sao số phép toán CPU chưa đủ để so sánh hai thuật toán?

**Đáp án:** Số lần đọc/ghi khối và mẫu truy cập tuần tự hay ngẫu nhiên có thể chi phối thời gian. Cần xét chi phí vào/ra cùng với thời gian CPU.

## Kết luận

Bốn lớp tăng trưởng mô tả bốn kiểu mở rộng phổ biến: hằng số không phụ thuộc \(n\), logarit tăng chậm khi bài toán liên tục thu nhỏ theo tỉ lệ, tuyến tính xử lý lượng công việc tỉ lệ với đầu vào, còn \(n\log n\) thường kết hợp công việc tuyến tính ở mỗi cấp với số cấp logarit. Thứ tự tăng trưởng giúp dự đoán khả năng mở rộng, nhưng một đánh giá đầy đủ còn phải xét hệ số hằng, trường hợp đầu vào, bộ nhớ, cận dưới, chi phí vào/ra, khả năng song song và kết quả đo trên môi trường thực tế.
