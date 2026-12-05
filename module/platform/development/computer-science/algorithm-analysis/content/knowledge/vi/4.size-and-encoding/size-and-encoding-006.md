# Miền giá trị, bảng chữ cái và miền khóa của bài toán

Khi phân tích một thuật toán, ta không chỉ cần biết có bao nhiêu phần tử đầu vào. Ta còn cần biết các phần tử có thể nhận những giá trị nào, chuỗi được tạo từ những ký hiệu nào và thuật toán đang dùng thuộc tính nào của dữ liệu để so sánh, tìm kiếm hoặc lập chỉ mục. Những thông tin đó quyết định kích thước biểu diễn, lựa chọn cấu trúc dữ liệu và cả độ phức tạp của lời giải.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá tính đúng đắn, thời gian, bộ nhớ, truyền dữ liệu và số phép toán cần gắn với mô hình biểu diễn cụ thể. Bài học này phân biệt miền giá trị, bảng chữ cái và miền khóa; giải thích quan hệ giữa số lượng giá trị có thể có với độ dài mã hóa; rồi chỉ ra cách các miền đó ảnh hưởng đến sắp xếp, tìm kiếm, băm, trie và thuật toán trên dữ liệu số.

## 1. Ba khái niệm nền tảng

### 1.1. Miền giá trị

**Miền giá trị** là tập hợp những giá trị mà một biến, trường dữ liệu hoặc đối tượng trong bài toán được phép nhận. Ta thường ký hiệu miền này là \(\mathcal{V}\).

Ví dụ:

- Điểm thi nguyên từ 0 đến 100 có miền \(\mathcal{V}=\{0,1,\ldots,100\}\).
- Số nguyên không âm có miền \(\mathbb{N}\).
- Một giá trị Boolean có miền \(\{\text{false},\text{true}\}\).
- Tọa độ địa lý có thể được mô hình hóa bằng một miền số thực với các ràng buộc về khoảng giá trị và độ chính xác.

Miền giá trị mô tả những gì hợp lệ theo đặc tả. Nó không nhất thiết bằng tập giá trị thực sự xuất hiện trong một lần chạy. Nếu một mảng có 1.000 điểm thi, miền hợp lệ vẫn có 101 giá trị, trong khi tập các điểm thực tế có thể chỉ gồm 12 giá trị khác nhau.

Ta cần phân biệt:

- **Miền hợp lệ**: toàn bộ giá trị được bài toán cho phép.
- **Tập giá trị xuất hiện**: những giá trị thực sự có trong một đầu vào cụ thể.
- **Số giá trị phân biệt**: số phần tử của tập giá trị xuất hiện.

Gọi \(n\) là số phần tử đầu vào, \(U=|\mathcal{V}|\) là số giá trị trong miền hữu hạn và \(d\) là số giá trị phân biệt xuất hiện trong một trường hợp. Ta có \(d\le\min(n,U)\), nhưng không thể mặc định \(d=U\).

### 1.2. Bảng chữ cái

**Bảng chữ cái** là tập ký hiệu được phép dùng để tạo chuỗi. Ta thường ký hiệu bảng chữ cái là \(\Sigma\), còn \(\sigma=|\Sigma|\) là số ký hiệu trong bảng chữ cái.

Ví dụ:

- Chuỗi nhị phân dùng \(\Sigma=\{0,1\}\), nên \(\sigma=2\).
- Chuỗi chữ số thập phân dùng \(\Sigma=\{0,1,\ldots,9\}\), nên \(\sigma=10\).
- Một hệ thống mã định danh có thể dùng chữ cái Latin viết hoa, chữ số và dấu gạch nối.
- Văn bản Unicode có tập ký tự rất lớn; trong một tệp UTF-8, các ký tự được mã hóa thành các chuỗi byte có độ dài thay đổi.

Một chuỗi độ dài \(L\) trên bảng chữ cái \(\Sigma\) có \(\sigma^L\) khả năng nếu mọi ký hiệu đều có thể xuất hiện ở mọi vị trí. Nếu cho phép độ dài từ 0 đến \(L\), số chuỗi có thể có là:

\[
1+\sigma+\sigma^2+\cdots+\sigma^L
=\frac{\sigma^{L+1}-1}{\sigma-1},\qquad \sigma>1.
\]

Đây là số lượng chuỗi có thể có, không phải độ dài của một chuỗi cụ thể. Một chuỗi dài \(L\) có đúng \(L\) ký hiệu; còn số chuỗi khác nhau mà ta có thể tạo ra tăng theo hàm mũ của \(L\) khi bảng chữ cái có ít nhất hai ký hiệu.

### 1.3. Miền khóa

Trong nhiều bài toán, mỗi đối tượng có nhiều thuộc tính nhưng thuật toán chỉ dùng một thuộc tính để so sánh, tìm kiếm, phân nhóm hoặc lập chỉ mục. Thuộc tính đó được gọi là **khóa**.

Gọi \(R\) là tập bản ghi và \(\kappa:R\rightarrow K\) là hàm trích khóa. Tập \(K\) là **miền khóa** của bài toán. Ví dụ, một bản ghi sinh viên có thể gồm mã sinh viên, họ tên, lớp và điểm; nếu sắp xếp theo điểm thì điểm là khóa, còn nếu tra cứu hồ sơ thì mã sinh viên có thể là khóa.

Miền khóa không nhất thiết trùng với miền toàn bộ bản ghi:

- Một bản ghi có thể chứa nhiều trường dữ liệu, nhưng khóa chỉ là một trường hoặc một bộ trường.
- Nhiều bản ghi có thể có cùng khóa, chẳng hạn nhiều sinh viên cùng điểm.
- Khóa có thể là số nguyên, chuỗi, ngày tháng, cặp tọa độ hoặc một cấu trúc ghép.

Miền khóa xác định những phép toán có ý nghĩa. Sắp xếp cần một quan hệ thứ tự trên khóa; bảng băm cần hàm băm và phép kiểm tra bằng nhau; cây tìm kiếm cần quy tắc định vị khóa nhỏ hơn hoặc lớn hơn khóa hiện tại.

## 2. Miền giá trị và độ dài biểu diễn

Số lượng giá trị có thể có thường liên hệ trực tiếp với số bit cần thiết để mã hóa chúng. Nếu một miền hữu hạn có \(U\) giá trị và mọi giá trị đều cần được phân biệt, một mã nhị phân cố định phải dùng ít nhất:

\[
w=\lceil\log_2 U\rceil
\]

bit cho mỗi giá trị. Nếu \(U=1\), về mặt thông tin không cần bit để phân biệt, nhưng định dạng lưu trữ thực tế vẫn có thể dùng ít nhất một bit hoặc một trường có độ rộng cố định.

Ví dụ, miền điểm thi từ 0 đến 100 có \(U=101\) giá trị. Ta cần ít nhất \(\lceil\log_2 101\rceil=7\) bit để mã hóa một điểm nếu dùng mã nhị phân cố định. Một trường 8 bit cũng đủ, dù có một số mã 8 bit không đại diện cho điểm hợp lệ.

Với miền gồm các số nguyên từ 0 đến \(U-1\), số bit cho một giá trị thường là \(\lceil\log_2 U\rceil\). Nếu giá trị là số nguyên không bị chặn, độ dài biểu diễn phụ thuộc vào chính giá trị đó. Một số nguyên không âm \(x>0\) cần \(\lfloor\log_2 x\rfloor+1\) bit trong biểu diễn nhị phân thông thường.

### 2.1. Miền hữu hạn và miền vô hạn

Miền hữu hạn có số phần tử xác định. Ví dụ, byte có 256 giá trị, Boolean có 2 giá trị, điểm thi nguyên 0–100 có 101 giá trị. Với miền này, ta có thể dùng bảng trực tiếp nếu số giá trị đủ nhỏ.

Miền vô hạn như \(\mathbb{N}\), \(\mathbb{Z}\), chuỗi hữu hạn trên một bảng chữ cái hoặc tập số hữu tỉ không thể được lưu bằng một bảng có một ô cho mọi giá trị. Ta cần biểu diễn từng giá trị bằng mã hóa hữu hạn và chọn cấu trúc dữ liệu phù hợp.

Trong máy tính, một kiểu số nguyên có độ rộng cố định thực tế có miền hữu hạn. Chẳng hạn, số nguyên không dấu \(w\) bit có \(2^w\) mẫu bit. Tuy nhiên, một bài toán toán học có thể mô tả số nguyên không giới hạn độ lớn; khi phân tích theo bit, độ dài của số là một phần kích thước đầu vào.

### 2.2. Miền hợp lệ có thể thưa

Một miền có khoảng giá trị lớn không có nghĩa mọi giá trị đều xuất hiện. Ví dụ, mã định danh có thể nằm trong khoảng từ 0 đến một tỷ, nhưng một tệp chỉ chứa vài nghìn mã. Cấp phát một mảng một tỷ ô chỉ để lưu vài nghìn bản ghi có thể lãng phí bộ nhớ.

Trong trường hợp này, ta thường dùng bảng băm, cây tìm kiếm, sắp xếp các khóa đã xuất hiện hoặc nén tọa độ. Nén tọa độ ánh xạ các giá trị phân biệt xuất hiện thành các chỉ số liên tiếp \(0,1,\ldots,d-1\), trong đó \(d\) là số khóa phân biệt. Phép ánh xạ giữ thứ tự nếu ta sắp xếp các giá trị trước khi gán chỉ số.

Ví dụ, tập khóa \(\{100, 9000, 10^9\}\) có thể được ánh xạ thành \(\{0,1,2\}\). Sau khi nén, thuật toán có thể dùng mảng kích thước 3 để lưu thông tin theo thứ tự khóa. Việc tạo ánh xạ cũng có chi phí: sắp xếp các khóa phân biệt hoặc dùng cấu trúc dữ liệu để xác định hạng của từng khóa.

## 3. Bảng chữ cái quyết định số lượng chuỗi và chi phí xử lý

Giả sử mỗi ký hiệu được chọn từ bảng chữ cái có \(\sigma\) phần tử. Một chuỗi gồm \(L\) ký hiệu có số khả năng là \(\sigma^L\). Nếu mã hóa mỗi ký hiệu bằng một mã cố định, số bit cho mỗi ký hiệu cần ít nhất \(\lceil\log_2\sigma\rceil\), nên chuỗi có độ dài biểu diễn xấp xỉ:

\[
m=\Theta(L\log\sigma)
\]

bit khi \(\sigma\) cố định hoặc mã hóa cố định cho từng ký hiệu.

Nếu bảng chữ cái thay đổi theo đầu vào, cần tính cả chi phí mô tả bảng chữ cái hoặc quy tắc mã hóa. Với mã hóa biến độ dài như UTF-8, số byte không nhất thiết bằng số ký hiệu nhân với một hằng số duy nhất cho từng chuỗi cụ thể; cần đo theo số byte thực tế hoặc nêu cận phù hợp.

### 3.1. Chuỗi có độ dài cố định và biến đổi

Với \(n\) chuỗi, mỗi chuỗi dài đúng \(L\) ký hiệu, tổng số ký hiệu là \(nL\). Nếu bảng chữ cái cố định và mỗi ký hiệu dùng số bit cố định, tổng kích thước là \(\Theta(nL)\).

Nếu độ dài chuỗi thứ \(i\) là \(L_i\), tổng số ký hiệu là:

\[
M=\sum_{i=1}^{n}L_i.
\]

Khi xử lý tuần tự toàn bộ các ký hiệu, chi phí thường được biểu diễn theo \(M\), có thể cộng thêm chi phí khởi tạo theo số chuỗi \(n\).

### 3.2. Thứ tự từ điển

Với chuỗi, thứ tự từ điển (lexicographic order) so sánh ký hiệu từ trái sang phải. Tại vị trí đầu tiên khác nhau, chuỗi có ký hiệu nhỏ hơn được xếp trước. Nếu một chuỗi là tiền tố của chuỗi kia, chuỗi ngắn hơn đứng trước theo quy ước từ điển thông dụng.

Ví dụ với bảng chữ cái \(a<b<c\):

\[
\text{an}<\text{ana}<\text{ba}<\text{cab}.
\]

Để so sánh hai chuỗi, trong trường hợp xấu nhất có thể phải kiểm tra đến hết phần tiền tố chung. Nếu hai chuỗi có độ dài tối đa \(L\), một phép so sánh có thể tốn \(O(L)\) thời gian. Do đó, sắp xếp \(n\) chuỗi bằng thuật toán so sánh có \(O(n\log n)\) lần so sánh có thể tốn đến \(O(nL\log n)\) thời gian khi mọi so sánh đều phải xem \(O(L)\) ký hiệu.

Với chuỗi độ dài biến đổi, dùng tổng độ dài \(M\) có thể mô tả chi phí đọc và duyệt ký hiệu chính xác hơn so với chỉ dùng số chuỗi \(n\).

### 3.3. Ký tự, byte và ký tự hiển thị

Trong dữ liệu văn bản, các khái niệm sau khác nhau:

- Byte là đơn vị lưu trữ 8 bit.
- Điểm mã Unicode (code point) là một giá trị trong không gian mã Unicode.
- Cụm tự vị (grapheme cluster) gần với một ký tự mà người dùng cảm nhận khi đọc.

Một ký tự hiển thị có thể gồm nhiều điểm mã, và một điểm mã có thể được mã hóa bằng nhiều byte trong UTF-8. Vì vậy, thuật toán xử lý tệp theo byte nên dùng số byte làm kích thước; thuật toán xử lý điểm mã hoặc cụm tự vị cần nêu rõ bước giải mã và cách xác định ranh giới.

So sánh chuỗi cũng cần xác định quy tắc chuẩn hóa và thứ tự. Hai chuỗi có thể hiển thị giống nhau nhưng có biểu diễn Unicode khác nhau. Nếu bài toán xem chúng là tương đương, cần chuẩn hóa hoặc định nghĩa phép so sánh tương đương trước khi băm, tìm kiếm hay sắp xếp.

## 4. Miền khóa và quan hệ so sánh

Một khóa chỉ hữu ích cho thuật toán khi ta biết cách so sánh hoặc nhận diện nó. Với bài toán sắp xếp, ta cần một quy tắc thứ tự nhất quán. Với bài toán tra cứu, ta cần xác định khi nào hai khóa được xem là bằng nhau.

### 4.1. Khóa đơn và khóa ghép

Khóa đơn là một giá trị như mã số, tuổi hoặc điểm. Khóa ghép gồm nhiều trường, ví dụ:

\[
\kappa(r)=(\text{điểm},\text{họ tên},\text{mã sinh viên}).
\]

Ta có thể so sánh khóa ghép theo thứ tự từ điển: so sánh điểm trước; nếu bằng nhau thì so sánh họ tên; nếu vẫn bằng nhau thì so sánh mã sinh viên. Quy tắc này tạo ra một thứ tự xác định giữa các bản ghi nếu thành phần cuối cùng là duy nhất.

Kích thước biểu diễn của khóa ghép phụ thuộc vào tất cả thành phần. Nếu thành phần thứ \(j\) cần \(b_j\) bit, độ dài mã hóa khóa xấp xỉ tổng các độ dài thành phần cộng chi phí phân tách hoặc tiêu đề:

\[
|\operatorname{enc}(\kappa)|=
\Theta\left(\sum_j b_j+\text{chi phí định dạng}\right).
\]

### 4.2. Khóa có thể trùng nhau

Miền khóa thường có nhiều giá trị, nhưng một đầu vào có thể chứa nhiều bản ghi cùng khóa. Ví dụ, nhiều giao dịch có cùng ngày hoặc nhiều học sinh có cùng điểm.

Nếu thuật toán cần giữ thứ tự tương đối ban đầu giữa các bản ghi có khóa bằng nhau, ta cần thuật toán sắp xếp ổn định hoặc bổ sung chỉ số thứ tự ban đầu vào khóa ghép. Nếu chỉ cần nhóm các bản ghi theo khóa, có thể dùng bảng băm hoặc sắp xếp rồi quét các nhóm bằng nhau.

Phép so sánh khóa cần phân biệt ba kết quả: nhỏ hơn, bằng nhau và lớn hơn. Với dữ liệu có quy tắc chuẩn hóa, hai biểu diễn khác nhau có thể được xem là cùng khóa. Ví dụ, mã định danh không phân biệt chữ hoa và chữ thường có thể cần chuẩn hóa trước khi so sánh và băm.

### 4.3. Thứ tự toàn phần và thứ tự một phần

Một số miền khóa có thứ tự toàn phần: với hai khóa bất kỳ \(a,b\), ta có thể xác định \(a<b\), \(a=b\) hoặc \(a>b\). Số nguyên và chuỗi với một quy tắc từ điển xác định là các ví dụ.

Một số quan hệ chỉ là thứ tự một phần. Chẳng hạn, tập hợp có quan hệ bao hàm: hai tập \(A,B\) có thể không chứa nhau, nên không thể nói tập nào nhỏ hơn tập nào theo quan hệ này. Thuật toán sắp xếp thông thường cần một quy tắc thứ tự toàn phần hoặc một quy tắc so sánh tương thích với yêu cầu đầu ra. Không thể áp dụng trực tiếp thuật toán sắp xếp dựa trên so sánh nếu quan hệ được cung cấp không đáp ứng các tính chất cần thiết.

## 5. Miền khóa ảnh hưởng đến lựa chọn thuật toán

Biết số lượng và cấu trúc của miền khóa có thể cho phép dùng thuật toán chuyên biệt nhanh hơn thuật toán tổng quát.

### 5.1. Bảng trực tiếp và sắp xếp đếm

Nếu khóa là số nguyên trong miền nhỏ \(\{0,1,\ldots,U-1\}\), ta có thể dùng mảng đếm \(count[0\ldots U-1]\). Mỗi phần tử đầu vào tăng bộ đếm tại khóa tương ứng. Sau đó, duyệt các khóa theo thứ tự để tạo kết quả.

~~~text
countingSort(A, U):
    count = array of U zeros
    for value in A:
        count[value] += 1

    output = empty list
    for key = 0 to U - 1:
        repeat count[key] times:
            append key to output
    return output
~~~

Nếu có \(n\) phần tử, việc khởi tạo và duyệt mảng đếm tốn \(O(U)\), còn việc đếm và xuất phần tử tốn \(O(n+U)\). Tổng thời gian là:

\[
T(n,U)=O(n+U).
\]

Bộ nhớ cho mảng đếm là \(O(U)\); nếu tạo danh sách kết quả riêng, cần thêm \(O(n)\). Khi \(U\) nhỏ so với \(n\), cách này có thể nhanh hơn sắp xếp dựa trên so sánh \(O(n\log n)\). Khi \(U\) rất lớn so với \(n\), việc khởi tạo mảng đếm có thể lãng phí thời gian và bộ nhớ.

Ví dụ, sắp xếp điểm thi nguyên từ 0 đến 100 có \(U=101\). Với hàng triệu bản ghi, mảng đếm 101 ô là nhỏ. Nhưng nếu khóa là mã số trong miền 0 đến \(10^9\), còn đầu vào chỉ có vài nghìn mã, bảng trực tiếp có thể quá lớn; nén tọa độ hoặc bảng băm thường phù hợp hơn.

### 5.2. Sắp xếp theo cơ số (radix sort)

Nếu khóa là số nguyên có độ rộng \(w\) bit, ta có thể chia khóa thành các chữ số theo cơ số \(b\). Số chữ số cần xử lý xấp xỉ:

\[
d=\left\lceil\log_b(2^w)\right\rceil.
\]

Nếu mỗi lượt dùng một thuật toán ổn định có chi phí \(O(n+b)\), chẳng hạn sắp xếp đếm theo chữ số, tổng thời gian là:

\[
T(n,w,b)=O\big(d(n+b)\big).
\]

Một cách cài đặt dùng thêm bộ đệm đầu ra cho mỗi lượt thường cần \(O(n+b)\) bộ nhớ phụ; con số cụ thể phụ thuộc cách tổ chức bộ đếm và vùng đệm.

Với \(b\) cố định, \(d\) tỷ lệ với \(w\). Nếu khóa có độ rộng cố định theo định dạng máy, số lượt có thể được xem là hằng số trong một phân tích word-RAM; nếu độ rộng tăng theo đầu vào, phải giữ tham số \(w\) hoặc \(d\) trong công thức.

Radix sort khai thác cấu trúc biểu diễn của khóa, nên không bị ràng buộc bởi cận dưới của mô hình chỉ so sánh như các thuật toán sắp xếp tổng quát. Đổi lại, thuật toán cần một cách tách chữ số và một phép sắp xếp ổn định cho mỗi lượt.

### 5.3. Cận dưới cho sắp xếp dựa trên so sánh

Nếu có \(n\) khóa phân biệt và thuật toán chỉ được phép học quan hệ giữa các khóa thông qua phép so sánh, mỗi kết quả sắp xếp tương ứng với một thứ tự có thể có của \(n\) khóa. Có \(n!\) thứ tự, nên cây quyết định so sánh phải có ít nhất \(n!\) lá. Một cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá, do đó:

\[
2^h\ge n!
\quad\Rightarrow\quad
h\ge\log_2(n!)=\Omega(n\log n).
\]

Vì vậy, trong mô hình so sánh, sắp xếp \(n\) khóa phân biệt có cận dưới \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất.

Kết luận này dựa trên giả định mô hình: thuật toán chỉ sử dụng kết quả so sánh. Nếu khóa là số nguyên thuộc miền nhỏ đã biết, thuật toán có thể truy cập trực tiếp theo giá trị hoặc xử lý từng chữ số, nên cận dưới so sánh không áp dụng. Đây là lý do miền khóa có thể thay đổi lựa chọn thuật toán.

## 6. Miền khóa ảnh hưởng đến tìm kiếm và băm

### 6.1. Tìm kiếm theo thứ tự

Tìm kiếm nhị phân cần miền khóa có quy tắc thứ tự nhất quán và dữ liệu đã được sắp xếp theo quy tắc đó. Mỗi lần so sánh loại bỏ một phần vùng tìm kiếm, nên số lần so sánh là \(O(\log n)\). Tuy nhiên, nếu so sánh hai khóa có chi phí \(C_{\text{cmp}}\), thời gian thực hiện là \(O(C_{\text{cmp}}\log n)\), chưa tính chi phí truy cập dữ liệu.

Với chuỗi dài tối đa \(L\), so sánh có thể tốn \(O(L)\), nên tìm kiếm nhị phân có thể tốn \(O(L\log n)\) thời gian trong trường hợp xấu nhất. Nếu các khóa có cấu trúc cho phép so sánh nhanh hơn, chi phí có thể thấp hơn.

### 6.2. Bảng băm

Bảng băm ánh xạ miền khóa \(K\) vào một tập chỉ số hữu hạn:

\[
h:K\rightarrow\{0,1,\ldots,m-1\},
\]

trong đó \(m\) là số ô của bảng. Nếu miền khóa lớn hơn số ô, nhiều khóa có thể ánh xạ vào cùng một chỉ số. Hiện tượng đó gọi là va chạm.

Hàm băm không cần là ánh xạ một-một. Bảng băm phải có cơ chế xử lý va chạm, chẳng hạn chaining hoặc open addressing, và vẫn cần phép kiểm tra bằng nhau để xác nhận khóa cần tìm. Thời gian tra cứu kỳ vọng thường được mô tả là \(O(1)\) khi các giả định về hàm băm, phân phối khóa và hệ số tải được đáp ứng; trường hợp xấu nhất có thể là \(O(n)\).

Nếu khóa là chuỗi, chi phí tính hàm băm thường phụ thuộc vào độ dài chuỗi. Một lần tra cứu được gọi là \(O(1)\) theo số thao tác trên bảng khi coi tính hash và so sánh khóa là hằng số; trong mô hình tính theo ký tự hoặc byte, chi phí đọc khóa có thể là \(O(L)\).

### 6.3. Nén tọa độ và ánh xạ khóa thưa

Khi khóa là số nguyên lớn nhưng chỉ có ít giá trị phân biệt, nén tọa độ biến các khóa xuất hiện thành các hạng liên tiếp. Quy trình thường gồm:

1. Sao chép hoặc thu thập các khóa cần nén.
2. Sắp xếp và loại bỏ khóa trùng.
3. Gán hạng 0 đến \(d-1\) cho các khóa phân biệt theo thứ tự tăng.
4. Thay mỗi khóa bằng hạng tương ứng.

Nếu có \(n\) khóa, bước sắp xếp tốn \(O(n\log n)\) trong mô hình so sánh; bước gán hạng và ánh xạ có thể được thực hiện bằng tìm kiếm nhị phân \(O(\log d)\) mỗi khóa hoặc bảng ánh xạ thích hợp. Sau khi nén, các cấu trúc dựa trên mảng có thể dùng không gian \(O(d)\) thay vì phụ thuộc vào giá trị lớn nhất của khóa.

Nén tọa độ giữ thứ tự giữa các khóa, nhưng không giữ khoảng cách số học. Ví dụ, các khóa 10, 1000 và 1.000.000 có thể được ánh xạ thành 0, 1 và 2. So sánh thứ tự vẫn đúng, nhưng phép tính hiệu hoặc khoảng cách trên các hạng không còn biểu diễn hiệu số ban đầu.

## 7. Bảng chữ cái ảnh hưởng đến trie và xử lý chuỗi

Trie lưu trữ chuỗi theo từng ký hiệu. Mỗi nút tương ứng với một tiền tố; cạnh đi ra từ nút được gắn với ký hiệu tiếp theo. Với bảng chữ cái có \(\sigma\) ký hiệu, một cách cài đặt có thể dùng mảng \(\sigma\) con trỏ ở mỗi nút, hoặc dùng bảng băm/danh sách cạnh để chỉ lưu các ký hiệu thực sự xuất hiện.

Nếu có \(n\) chuỗi với tổng độ dài \(M\), số nút trie không vượt quá \(1+M\). Việc chèn hoặc tìm một chuỗi dài \(L\) cần \(O(L)\) bước duyệt ký hiệu, giả sử truy cập cạnh theo ký hiệu có chi phí hằng số. Nhưng bộ nhớ mỗi nút phụ thuộc cách biểu diễn cạnh:

- Mảng con trỏ có thể cần \(O(\sigma)\) ô cho mỗi nút, nhanh khi \(\sigma\) nhỏ nhưng tốn bộ nhớ khi bảng chữ cái lớn.
- Danh sách cạnh chỉ lưu nhánh có xuất hiện, tiết kiệm hơn khi trie thưa nhưng tìm cạnh có thể chậm nếu danh sách dài.
- Bảng băm cạnh có thể cho truy cập kỳ vọng nhanh, nhưng cần thêm bộ nhớ và xử lý va chạm.

Do đó, không chỉ độ dài chuỗi \(M\), mà cả kích thước bảng chữ cái \(\sigma\) và mật độ nhánh đều ảnh hưởng đến lựa chọn cấu trúc.

## 8. Chọn tham số đúng trong phân tích độ phức tạp

Một công thức độ phức tạp chỉ có ý nghĩa khi các tham số được định nghĩa rõ. Với bài toán có khóa hoặc chuỗi, các tham số thường gặp gồm:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(n\) | Số bản ghi hoặc số khóa đầu vào |
| \(U\) | Số giá trị trong miền hữu hạn |
| \(d\) | Số khóa phân biệt thực sự xuất hiện |
| \(\sigma\) | Số ký hiệu trong bảng chữ cái |
| \(L\) | Độ dài tối đa của một khóa hoặc chuỗi |
| \(M\) | Tổng độ dài các chuỗi hoặc khóa biến độ dài |
| \(w\) | Số bit biểu diễn khóa cố định |

Ví dụ:

- Sắp xếp đếm có thời gian \(O(n+U)\) và bộ nhớ \(O(U)\) cho mảng đếm, có thể thêm \(O(n)\) cho đầu ra.
- Sắp xếp so sánh có \(O(n\log n)\) phép so sánh, nhưng nếu một phép so sánh khóa tốn \(O(L)\), thời gian có thể là \(O(nL\log n)\).
- Trie trên tập chuỗi có tổng độ dài \(M\) có số nút \(O(M)\); chi phí bộ nhớ còn phụ thuộc số nhánh có thể có trên mỗi nút và cách lưu cạnh.
- Radix sort khóa \(w\) bit theo cơ số \(b\) có số lượt \(d=\lceil w/\log_2 b\rceil\), với thời gian \(O(d(n+b))\) khi mỗi lượt dùng sắp xếp đếm ổn định.

Không nên thay tất cả các tham số bằng một biến \(n\) nếu điều đó che khuất sự khác biệt giữa số phần tử và miền khóa. Chẳng hạn, hai đầu vào cùng có một triệu phần tử nhưng một đầu vào chỉ có 101 khóa có thể phù hợp với thuật toán rất khác đầu vào có khóa là số nguyên 64 bit phân bố thưa.

## 9. Quy trình phân tích miền giá trị và miền khóa

Khi đọc đề bài, hãy thực hiện các bước sau:

1. **Xác định đối tượng và bản ghi.** Mỗi phần tử chứa những trường nào?
2. **Xác định miền hợp lệ.** Mỗi trường có kiểu, giới hạn, quy tắc chuẩn hóa và giá trị đặc biệt nào?
3. **Xác định khóa.** Thuộc tính nào được dùng để sắp xếp, tìm kiếm, nhóm hoặc lập chỉ mục?
4. **Xác định số lượng miền.** Miền khóa có \(U\) giá trị hữu hạn, là miền vô hạn được mã hóa, hay là tập giá trị thưa?
5. **Xác định bảng chữ cái và độ dài.** Với khóa chuỗi, cần biết \(\sigma\), độ dài tối đa \(L\), tổng độ dài \(M\) và quy tắc so sánh.
6. **Chọn cách biểu diễn.** Bảng trực tiếp, mảng nén, trie, bảng băm, cây tìm kiếm hay cấu trúc khác?
7. **Đếm tài nguyên theo đúng tham số.** Tách chi phí theo \(n,U,d,\sigma,L,M,w\) khi chúng có vai trò độc lập.
8. **Kiểm tra giả định của thuật toán.** Cận dưới so sánh, thời gian kỳ vọng của băm hoặc chi phí truy cập mảng đều phụ thuộc mô hình và điều kiện cụ thể.

## 10. Những lỗi thường gặp

- **Đồng nhất miền hợp lệ với giá trị xuất hiện.** Miền có thể rất lớn dù một đầu vào chỉ dùng vài khóa.
- **Đồng nhất số phần tử với số khóa phân biệt.** Nhiều bản ghi có thể trùng khóa; số phần tử \(n\) và số khóa phân biệt \(d\) là hai tham số khác nhau.
- **Chọn bảng trực tiếp cho miền quá lớn.** Mảng kích thước \(U\) có thể lãng phí khi \(U\gg n\).
- **Áp dụng cận dưới so sánh ngoài mô hình so sánh.** Thuật toán đếm hoặc radix khai thác cấu trúc miền khóa nên không bị ràng buộc bởi lập luận cây quyết định so sánh.
- **Bỏ qua chi phí so sánh chuỗi.** Một lần so sánh không nhất thiết có thời gian hằng số nếu phải đọc nhiều ký hiệu.
- **Nhầm byte với ký tự.** UTF-8 và các dạng mã hóa biến độ dài làm số byte khác số điểm mã.
- **Dùng khóa ghép mà không định nghĩa thứ tự.** Cần nêu thứ tự ưu tiên các trường và cách xử lý trường hợp bằng nhau.
- **Giả định hàm băm không va chạm.** Miền khóa lớn được ánh xạ vào bảng hữu hạn nên va chạm có thể xảy ra và phải được xử lý.
- **Nén tọa độ rồi dùng hạng như giá trị gốc.** Nén giữ thứ tự nhưng không giữ khoảng cách số học.

## 11. Ví dụ tổng hợp: chọn thuật toán cho ba miền khóa

Giả sử cần sắp xếp \(n\) bản ghi theo khóa tăng dần. Xét ba tình huống:

| Tình huống | Miền khóa | Hướng tiếp cận | Điều cần cân nhắc |
|---|---|---|---|
| Điểm thi | Số nguyên 0–100, \(U=101\) | Sắp xếp đếm | Bộ nhớ \(O(U)\) nhỏ; có thể cần giữ bản ghi và bảo đảm ổn định |
| Mã định danh 64 bit | Miền rất lớn, giá trị xuất hiện thưa | Radix sort hoặc sắp xếp so sánh | Radix khai thác độ rộng bit; so sánh có thể đơn giản hơn khi khóa đã có kiểu máy |
| Tên người dùng | Chuỗi, bảng chữ cái và độ dài biến đổi | Sắp xếp theo thứ tự từ điển, trie hoặc cấu trúc chỉ mục chuỗi | Chi phí so sánh phụ thuộc tiền tố chung và tổng độ dài |

Không có thuật toán nào luôn tốt nhất cho cả ba tình huống. Với điểm thi, bảng đếm nhỏ và đơn giản. Với mã định danh, bảng trực tiếp có thể quá lớn. Với tên người dùng, cần xác định quy tắc chuẩn hóa, phân biệt chữ hoa/thường và thứ tự chuỗi trước khi chọn cấu trúc.

## 12. Tự kiểm tra

**Câu 1.** Một trường điểm nhận số nguyên từ 0 đến 100. Miền giá trị có bao nhiêu phần tử và cần ít nhất bao nhiêu bit cho mã nhị phân cố định?

**Đáp án:** Có \(U=101\) giá trị. Cần \(\lceil\log_2 101\rceil=7\) bit cho mỗi giá trị.

**Câu 2.** Có \(n\) bản ghi nhưng chỉ có \(d\) khóa phân biệt. Quan hệ nào luôn đúng giữa \(d,n\)?

**Đáp án:** \(d\le n\). Nếu miền khóa hữu hạn có \(U\) giá trị thì còn có \(d\le U\).

**Câu 3.** Vì sao sắp xếp đếm phù hợp với điểm thi 0–100 nhưng có thể không phù hợp với mã định danh từ 0 đến một tỷ?

**Đáp án:** Sắp xếp đếm cần thời gian và bộ nhớ phụ thuộc vào \(U\). Với \(U=101\), mảng đếm nhỏ; với \(U\) rất lớn và \(n\) nhỏ, khởi tạo bảng trực tiếp gây lãng phí.

**Câu 4.** Một phép so sánh hai chuỗi có độ dài tối đa \(L\) có thể tốn bao nhiêu thời gian trong trường hợp xấu nhất?

**Đáp án:** \(O(L)\), vì cần xem đến vị trí khác nhau đầu tiên hoặc hết chuỗi.

**Câu 5.** Vì sao hàm băm từ miền khóa lớn vào một bảng hữu hạn phải xử lý va chạm?

**Đáp án:** Có thể có nhiều khóa khác nhau được ánh xạ vào cùng một ô. Ánh xạ từ miền lớn vào tập chỉ số hữu hạn không được bảo đảm là một-một.

**Câu 6.** Nén tọa độ có giữ khoảng cách số học giữa các khóa không?

**Đáp án:** Không. Nén tọa độ giữ thứ tự giữa các giá trị phân biệt nhưng thay khoảng cách bằng chênh lệch hạng.

---

Miền giá trị cho biết những giá trị nào hợp lệ; bảng chữ cái cho biết chuỗi được tạo từ những ký hiệu nào; miền khóa cho biết thuật toán thao tác trên thuộc tính nào của bản ghi. Hãy xác định cả ba trước khi chọn cấu trúc dữ liệu và viết hàm độ phức tạp. Khi giữ riêng số phần tử, kích thước miền, số khóa phân biệt và độ dài mã hóa, ta có thể giải thích chính xác vì sao một thuật toán phù hợp với dạng dữ liệu này nhưng không phù hợp với dạng dữ liệu khác.
