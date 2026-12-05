# Xác định kích thước đầu vào từ cách biểu diễn

Khi phân tích một thuật toán, ta thường viết thời gian chạy là \(O(n)\), \(O(n\log n)\) hoặc \(O(n^2)\). Những ký hiệu đó chỉ có ý nghĩa khi ta nói rõ \(n\) đo đại lượng nào. Với một mảng, \(n\) có thể là số phần tử. Với một đồ thị, ta thường cần cả số đỉnh \(V\) và số cạnh \(E\). Với một số nguyên rất lớn, số chữ số hoặc số bit dùng để biểu diễn nó mới là đại lượng phản ánh trực tiếp lượng dữ liệu mà thuật toán nhận được.

Vì vậy, kích thước đầu vào phải được xác định từ **cách đầu vào được mã hóa và cung cấp cho thuật toán**. Một đối tượng có giá trị rất lớn vẫn có thể có biểu diễn ngắn; ngược lại, một đối tượng có cấu trúc đơn giản có thể cần nhiều dữ liệu để mô tả. Chọn đúng kích thước đầu vào giúp ta đánh giá chính xác thời gian, bộ nhớ, cận dưới và khả năng mở rộng của thuật toán.

## 1. Kích thước đầu vào là độ dài của biểu diễn

Gọi \(x\) là đối tượng đầu vào và \(\operatorname{enc}(x)\) là chuỗi ký hiệu dùng để biểu diễn đối tượng đó. Trong mô hình tính toán trên bit, kích thước đầu vào là:

\[
m(x)=|\operatorname{enc}(x)| \quad \text{(tính theo bit).}
\]

Nếu dữ liệu được đo theo byte, ta có thể dùng số byte \(b\). Vì một byte có 8 bit nên \(m=8b\). Hệ số 8 không làm thay đổi bậc tiệm cận, nhưng đơn vị đo vẫn cần được ghi rõ khi so sánh số liệu thực nghiệm hoặc chi phí I/O.

Với bảng chữ cái có số ký hiệu cố định, mỗi ký hiệu cần một số bit hằng số để mã hóa. Do đó, độ dài chuỗi theo số ký hiệu và theo số bit chỉ khác nhau một hệ số hằng. Với định dạng thực tế như UTF-8, một ký tự Unicode có thể chiếm nhiều byte; khi thuật toán đọc tệp, số byte thường là đại lượng phù hợp để mô tả lượng dữ liệu truyền vào.

Ta cần phân biệt các đại lượng sau:

- **Giá trị của dữ liệu**: chẳng hạn số nguyên \(x=10^9\).
- **Số lượng đối tượng**: chẳng hạn một mảng có \(n\) phần tử.
- **Độ dài biểu diễn**: số bit, byte hoặc ký hiệu thực sự cần để mã hóa dữ liệu.

Ba đại lượng này có thể liên hệ với nhau, nhưng không thể mặc nhiên xem chúng là một. Trong một bài toán, \(n\) có thể chỉ số phần tử, còn \(m\) chỉ tổng số bit đầu vào. Hãy định nghĩa từng ký hiệu trước khi viết hàm độ phức tạp.

## 2. Cùng một giá trị, cách mã hóa khác nhau tạo ra kích thước khác nhau

Xét số nguyên không âm \(x\).

- Trong hệ nhị phân, số bit cần để biểu diễn \(x>0\) là \(\lfloor\log_2 x\rfloor+1\). Số 0 cần ít nhất một bit theo quy ước thông thường. Vì vậy, độ dài biểu diễn nhị phân là \(\Theta(\log(x+1))\), với cách xử lý riêng cho \(x=0\).
- Trong hệ thập phân, số chữ số của \(x>0\) là \(\lfloor\log_{10}x\rfloor+1\), cũng thuộc \(\Theta(\log(x+1))\).
- Trong hệ unary (mã hóa đơn), ta dùng một ký hiệu lặp lại \(x\) lần, có thể kèm ký hiệu kết thúc. Độ dài là \(\Theta(x)\).

Ví dụ, số \(1\,000\,000\,000\) cần khoảng 30 bit ở hệ nhị phân, nhưng cần một tỷ ký hiệu nếu mã hóa unary. Hai biểu diễn mô tả cùng một giá trị số học nhưng có độ dài chênh lệch rất lớn.

Giả sử thuật toán thực hiện một vòng lặp \(x\) lần. Thời gian chạy của nó là \(O(x)\) phép lặp. Nếu đầu vào mã hóa \(x\) bằng nhị phân và \(m=\Theta(\log x)\), thì \(x\) có thể lớn đến mức \(2^{\Theta(m)}\). Khi đó, \(O(x)\) là thời gian mũ theo độ dài đầu vào \(m\). Nếu đầu vào mã hóa unary, ta có \(m=\Theta(x)\), nên cùng thuật toán có thời gian \(O(m)\).

Đây là lý do không thể kết luận một thuật toán là đa thức chỉ bằng cách nhìn vào công thức theo giá trị số học. Ta phải đổi công thức về độ dài mã hóa của đầu vào.

### Liên hệ với thuật toán giả đa thức

Một thuật toán quy hoạch động cho bài toán tổng tập con có thể chạy trong \(O(nS)\), trong đó \(n\) là số số nguyên và \(S\) là giá trị mục tiêu. Nếu \(S\) được nhập dưới dạng nhị phân, riêng phần biểu diễn \(S\) chỉ cần \(\Theta(\log S)\) bit. Vì thế, thời gian \(O(nS)\) có thể tăng theo hàm mũ của số bit dùng để ghi \(S\), dù công thức trông có vẻ đa thức theo \(n\) và \(S\).

Ta gọi đây là thời gian **giả đa thức**: đa thức theo giá trị số học của một hay nhiều tham số, nhưng chưa chắc là đa thức theo tổng độ dài mã hóa. Thuật toán đó có thể rất hữu ích khi các giá trị số nhỏ, nhưng khi đánh giá độ phức tạp lý thuyết phải tính đến cách chúng được biểu diễn.

## 3. Cách xác định kích thước cho một định dạng đầu vào

Khi gặp một bài toán mới, hãy thực hiện lần lượt các bước sau:

1. **Xác định đối tượng được mô tả.** Đầu vào là chuỗi, mảng, tập số, đồ thị, ma trận, số hữu tỉ hay một cấu trúc khác?
2. **Đọc quy tắc mã hóa.** Các trường được ghi bằng nhị phân, thập phân, ký tự, số có độ dài cố định, hay mã hóa biến độ dài? Có nén dữ liệu không?
3. **Đặt tên cho các tham số cấu trúc.** Ví dụ: số phần tử \(n\), số đỉnh \(V\), số cạnh \(E\), số chiều \(r,c\), số hệ số khác 0 \(k\).
4. **Đếm phần dữ liệu và phần mô tả.** Tính độ dài giá trị, chỉ số, số lượng phần tử, dấu phân cách, tiêu đề và thông tin độ dài khi chúng có ảnh hưởng.
5. **Viết kích thước bằng các tham số.** Nếu có nhiều đại lượng độc lập, giữ chúng riêng trong biểu thức thay vì gộp tùy tiện thành một biến.
6. **Nêu mô hình tính toán.** Phân tích theo bit, theo từ máy, theo phép so sánh hay theo số lần truyền khối dữ liệu có thể cho các kết quả khác nhau.

Trong phân tích tiệm cận, một số phần định dạng có kích thước hằng số có thể được bỏ qua. Tuy nhiên, số lượng dấu phân cách tăng theo \(n\), hoặc độ dài chỉ số tăng theo \(\log n\), có thể tạo thành một thành phần đáng kể và cần được tính.

## 4. Các kiểu dữ liệu thường gặp

### 4.1. Chuỗi và mảng

Một chuỗi gồm \(n\) ký hiệu từ bảng chữ cái cố định có độ dài \(\Theta(n)\) ký hiệu. Nếu mỗi ký hiệu dùng số bit cố định, kích thước theo bit cũng là \(\Theta(n)\).

Với mảng gồm \(n\) số có độ rộng cố định \(w\) bit, phần dữ liệu chiếm:

\[
m=\Theta(nw)\text{ bit}.
\]

Nếu \(w\) là hằng số của định dạng, ta thường rút gọn thành \(\Theta(n)\). Chẳng hạn, mảng 1.000 số nguyên 32 bit có 32.000 bit dữ liệu, tương đương 4.000 byte, chưa tính tiêu đề tệp và phần định dạng.

Nếu các số có độ dài biến đổi, gọi \(b_i\) là số bit biểu diễn phần tử thứ \(i\). Khi đó:

\[
m=\Theta\left(\sum_{i=1}^{n} b_i + h + d\right),
\]

trong đó \(h\) là số bit dùng cho tiêu đề hoặc thông tin đếm phần tử, còn \(d\) là chi phí phân tách và nhận diện ranh giới giữa các phần tử. Nếu mỗi phần tử có tối đa \(L\) bit và chi phí phân tách là hằng số cho mỗi phần tử, ta có cận trên \(O(nL+n+\log n)\).

Với chuỗi Unicode, cần phân biệt số điểm mã (code point), số ký tự người dùng nhìn thấy và số byte trong tệp. Một ký tự có dấu hoặc một biểu tượng có thể được tạo từ nhiều điểm mã; UTF-8 cũng dùng số byte biến đổi. Nếu thuật toán đọc tệp theo byte, hãy dùng số byte. Nếu thuật toán xử lý điểm mã sau khi giải mã, hãy nêu rõ số điểm mã và chi phí giải mã.

### 4.2. Số nguyên lớn và số có dấu

Với số nguyên \(x\), độ dài biểu diễn nhị phân tăng theo \(\log(|x|+1)\), không tăng tuyến tính theo giá trị \(|x|\). Với số có dấu, dấu hoặc bit dấu chỉ thêm một lượng thông tin hằng số; do đó bậc tiệm cận vẫn là \(\Theta(\log(|x|+1))\).

Nếu đầu vào gồm \(n\) số nguyên \(a_1,\ldots,a_n\), đặt \(b_i\) là số bit cần cho \(a_i\). Kích thước phần số liệu xấp xỉ:

\[
m=\Theta\left(\sum_{i=1}^{n} b_i\right),
\]

chưa kể tiêu đề và dấu phân cách. Nếu mọi số có nhiều nhất \(L\) bit, có thể dùng \(O(nL+n)\) làm cận trên đơn giản.

Điều này cũng ảnh hưởng đến phép toán. Cộng hai số nguyên \(L\) bit cần thời gian tỷ lệ với \(L\) trong mô hình bit cơ bản. So sánh hai số nguyên lớn cũng có thể phải xem đến \(L\) bit. Nếu phân tích một thuật toán sắp xếp \(n\) số, phép sắp xếp trộn thực hiện \(O(n\log n)\) phép so sánh; khi mỗi phép so sánh có chi phí tối đa \(O(L)\) bit, ta có cận trên \(O(nL\log n)\) phép toán bit. Nếu mỗi số vừa trong một từ máy và mô hình cho phép so sánh một từ trong thời gian hằng số, chi phí thường được ghi là \(O(n\log n)\) phép toán từ máy.

### 4.3. Đồ thị

Một đồ thị có \(V\) đỉnh và \(E\) cạnh có thể được lưu bằng nhiều cấu trúc khác nhau.

| Cách biểu diễn | Dữ liệu chính | Kích thước điển hình |
|---|---|---|
| Ma trận kề | Một ô cho mỗi cặp đỉnh | \(\Theta(V^2)\) bit với đồ thị không trọng số |
| Danh sách kề | Danh sách các đỉnh kề của từng đỉnh | \(\Theta(V+E\log V)\) bit với mã hóa chỉ số nhị phân và dấu phân cách đơn giản |
| Danh sách cạnh | Hai chỉ số đỉnh cho mỗi cạnh | \(\Theta(E\log V)\) bit, cộng phần tiêu đề và thông tin cần để mô tả các đỉnh cô lập |

Trong danh sách kề, mỗi đỉnh cần một ranh giới danh sách và mỗi đầu mút cạnh cần một chỉ số có \(\Theta(\log V)\) bit. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện hai lần trong danh sách kề; hệ số 2 không đổi bậc tiệm cận. Công thức cụ thể còn phụ thuộc định dạng có ghi tường minh các đỉnh cô lập, trọng số và nhãn hay không.

Ma trận kề dùng \(\Theta(V^2)\) ô, kể cả khi đồ thị rất thưa. Danh sách kề dùng lượng dữ liệu tỷ lệ với số đỉnh và số cạnh, nên thường tiết kiệm hơn cho đồ thị thưa.

Khi phân tích BFS hoặc DFS trên danh sách kề, ta thường ghi \(O(V+E)\) phép toán trên các từ máy: mỗi đỉnh và mỗi danh sách cạnh được duyệt một số lần hằng. Nếu đo theo bit, chỉ số đỉnh có \(\Theta(\log V)\) bit và việc đọc dữ liệu có thể mang thêm hệ số liên quan đến độ dài chỉ số. Hai cách viết không mâu thuẫn; chúng đang dùng đơn vị chi phí khác nhau.

### 4.4. Ma trận số và dữ liệu thưa

Ma trận có \(r\) hàng, \(c\) cột, mỗi phần tử dùng \(w\) bit có kích thước dữ liệu \(\Theta(rcw)\) bit. Nếu \(w\) cố định, kích thước là \(\Theta(rc)\).

Nếu ma trận thưa chỉ có \(k\) phần tử khác 0, ta có thể lưu các bộ ba gồm chỉ số hàng, chỉ số cột và giá trị. Với chỉ số nhị phân, phần chỉ số cần khoảng \(\Theta(\log r+\log c)\) bit cho mỗi phần tử khác 0. Nếu giá trị cần \(w\) bit, kích thước biểu diễn thưa có dạng:

\[
\Theta\big(k(\log r+\log c+w)\big)
\]

cộng chi phí tiêu đề. Khi \(k\) nhỏ hơn nhiều so với \(rc\), biểu diễn thưa có thể tiết kiệm đáng kể bộ nhớ và I/O. Nếu thuật toán chuyển dữ liệu thưa thành ma trận đầy đủ trước khi xử lý, chi phí bộ nhớ sau chuyển đổi lại phụ thuộc vào \(rc\).

### 4.5. Số hữu tỉ và đa thức

Một số hữu tỉ được biểu diễn bằng tử số \(p\) và mẫu số \(q\) (với \(q\ne0\)). Độ dài mã hóa phụ thuộc vào số bit của cả hai số:

\[
m=\Theta\big(\log(|p|+1)+\log(|q|+1)\big),
\]

với quy ước xử lý số 0 và dấu như trên. Hai phân số có cùng giá trị toán học có thể có độ dài biểu diễn khác nhau; ví dụ, \(1/2\) và \(1000/2000\) biểu diễn cùng giá trị nhưng dùng lượng bit khác nhau. Nếu chuẩn hóa phân số bằng cách rút gọn, độ dài có thể giảm, nhưng chi phí tìm ước chung lớn nhất cũng phải được tính trong phân tích thuật toán.

Với đa thức bậc \(d\), biểu diễn **dày** ghi tất cả hệ số từ bậc 0 đến bậc \(d\), kể cả hệ số 0. Nếu mỗi hệ số dùng tối đa \(L\) bit, kích thước phần hệ số là \(O((d+1)L)\). Biểu diễn **thưa** chỉ ghi \(k\) cặp số mũ và hệ số khác 0. Khi đó, ngoài độ dài hệ số, mỗi số mũ cần khoảng \(\Theta(\log(d+1))\) bit. Vì vậy, kích thước của đa thức phụ thuộc vào cách lưu và số hệ số khác 0, không chỉ phụ thuộc vào bậc.

## 5. Ví dụ tính kích thước cụ thể

### Ví dụ 1: Một mảng số nguyên có độ dài biến đổi

Giả sử đầu vào gồm bốn số nguyên không âm: \(3,7,1024,5\), được ghi ở dạng nhị phân, có dấu phân cách giữa các số.

- \(3\) cần 2 bit.
- \(7\) cần 3 bit.
- \(1024\) cần 11 bit.
- \(5\) cần 3 bit.

Phần dữ liệu số có tổng cộng \(2+3+11+3=19\) bit. Tệp thực tế còn có thể chứa dấu phân cách, số lượng phần tử hoặc tiêu đề. Nếu định dạng dùng một dấu phân cách với chi phí hằng số cho mỗi phần tử, phần phụ này là \(O(n)\), ở ví dụ này với \(n=4\).

Nếu ta chỉ nói “mảng có 4 phần tử”, ta đã mô tả đúng số phần tử nhưng chưa mô tả hết kích thước bit của dữ liệu.

### Ví dụ 2: Đồ thị thưa và đồ thị dày

Xét hai đồ thị cùng có \(V=10\,000\) đỉnh:

- Đồ thị thứ nhất có \(E=12\,000\) cạnh. Danh sách kề cần khoảng \(V\) ranh giới danh sách và \(2E\) chỉ số đỉnh. Mỗi chỉ số cần khoảng \(\lceil\log_2 V\rceil\) bit, nên phần dữ liệu chính có bậc \(\Theta(V+E\log V)\).
- Đồ thị thứ hai có số cạnh gần \(V(V-1)/2\). Ma trận kề vẫn cần \(\Theta(V^2)\) bit; danh sách kề cũng có lượng mục kề tỷ lệ với \(E\), nên lợi thế về kích thước của danh sách kề giảm đi.

Khi chọn thuật toán, ta cần biết cả \(V,E\) và cấu trúc lưu trữ. Một thuật toán \(O(V+E)\) trên danh sách kề có thể phù hợp với đồ thị thưa; thuật toán quét toàn bộ ma trận có chi phí \(O(V^2)\), phù hợp hơn khi dữ liệu vốn đã được lưu dưới dạng ma trận hoặc đồ thị dày.

### Ví dụ 3: Dữ liệu nén

Giả sử một tệp mô tả chuỗi gồm \(N\) ký tự giống nhau bằng một cặp “ký tự, số lần lặp”. Nếu \(N\) được ghi ở dạng nhị phân, phần biểu diễn số lần lặp chỉ cần \(\Theta(\log N)\) bit. Chuỗi sau giải nén lại có độ dài \(\Theta(N)\).

Nếu thuật toán xử lý trực tiếp biểu diễn nén, kích thước đầu vào là độ dài tệp nén. Nếu thuật toán giải nén trước rồi mới xử lý, cần tính cả chi phí giải nén và bộ nhớ cho dữ liệu mở rộng. Một thuật toán phải xuất toàn bộ \(N\) ký tự cũng cần ít nhất \(\Omega(N)\) thời gian trong mô hình mỗi ký tự đầu ra tốn thời gian hằng số, dù tệp đầu vào chỉ có \(O(\log N)\) bit.

Vì thế, với dữ liệu nén, hãy phân biệt **kích thước biểu diễn**, **kích thước sau giải nén** và **kích thước đầu ra**. Không được dùng lẫn ba đại lượng này.

## 6. Chọn mô hình tính toán phù hợp

Kích thước đầu vào cho biết lượng thông tin cần xử lý, còn mô hình tính toán cho biết ta tính chi phí của thao tác ở mức nào.

### Mô hình bit

Trong mô hình bit, thao tác được tính theo số phép toán trên bit. Đây là mô hình phù hợp khi xử lý số nguyên lớn, số hữu tỉ, chuỗi dài hoặc khi chi phí đọc và ghi dữ liệu quan trọng. Một phép cộng hai số \(L\) bit không được mặc định là thời gian hằng số; thuật toán phải xử lý các bit của chúng.

### Mô hình từ máy (word-RAM)

Trong mô hình word-RAM, bộ nhớ được chia thành các từ có \(w\) bit và một số thao tác trên một từ được tính là thời gian hằng số. Mô hình này thuận tiện cho mảng, bảng băm và đồ thị khi chỉ số hoặc giá trị cần xử lý vừa trong một từ.

Khi dùng mô hình này, cần nêu giả định về \(w\). Thông thường, \(w\) phải đủ lớn để chứa địa chỉ và các giá trị mà thuật toán thao tác; trong nhiều phân tích, ta giả định các giá trị nằm trong miền có thể biểu diễn bằng một từ với \(w=\Theta(\log m)\) hoặc một quan hệ tương ứng theo miền giá trị. Nếu một số nguyên dài nhiều từ, phép toán trên nó không còn tự động có chi phí hằng số.

### Mô hình I/O

Khi dữ liệu nằm trên đĩa hoặc thiết bị lưu trữ, chi phí đọc và ghi theo khối có thể quan trọng hơn số phép toán CPU. Nếu mỗi khối chứa \(B\) byte và đầu vào có \(b\) byte, chỉ riêng việc đọc tuần tự toàn bộ đầu vào cần khoảng \(\lceil b/B\rceil\) lần truyền khối, chưa kể các lần đọc ghi trung gian. Do đó, cùng một thuật toán có thể có thời gian CPU thấp nhưng I/O lớn nếu truy cập dữ liệu rời rạc.

### Thuật toán song song và lượng dữ liệu

Trong phân tích song song, ta thường quan tâm đến tổng công việc (work), độ sâu hoặc đường găng (span), số bộ xử lý và băng thông bộ nhớ. Cách mã hóa vẫn quyết định lượng dữ liệu phải phân phối cho các bộ xử lý. Chẳng hạn, một ma trận dày có thể cần truyền \(\Theta(V^2)\) phần tử, trong khi danh sách cạnh của đồ thị thưa chỉ cần truyền dữ liệu tỷ lệ với \(V+E\) mục. Phân tích thời gian song song cần tính cả giới hạn do đọc, ghi và truyền dữ liệu, không chỉ số phép tính độc lập.

## 7. Kích thước đầu vào và cận dưới

Trong mô hình xử lý tuần tự, nếu thuật toán cần phân biệt các đầu vào có thể khác nhau ở một bit bất kỳ, trường hợp xấu nhất có thể buộc nó phải đọc \(\Omega(m)\) bit. Tương tự, nếu yêu cầu xuất một kết quả gồm \(L\) bit và mỗi bit đầu ra cần ít nhất một thao tác ghi, thời gian xuất kết quả có cận dưới \(\Omega(L)\).

Đây là các lập luận cận dưới theo lượng thông tin phải đọc hoặc ghi. Không phải thuật toán nào cũng phải đọc mọi bit của đầu vào trong mọi trường hợp: một thuật toán có thể dừng sớm khi đã tìm thấy câu trả lời, hoặc chỉ truy cập một phần cấu trúc. Vì vậy, khi dùng cận dưới đọc dữ liệu, cần nêu rõ bài toán và lý do tại sao thông tin chưa đọc vẫn có thể làm thay đổi kết quả.

Kích thước biểu diễn cũng giúp giải thích vì sao một thuật toán không thể nhanh hơn kích thước đầu ra trong một số bài toán. Nếu đầu ra có kích thước lớn hơn nhiều đầu vào, thời gian tạo đầu ra có thể chi phối toàn bộ thời gian chạy.

## 8. Những lỗi thường gặp

- **Dùng giá trị số học thay cho độ dài mã hóa.** Một vòng lặp \(O(x)\) không tự động là tuyến tính theo đầu vào nếu \(x\) được nhập bằng nhị phân.
- **Chỉ đếm số phần tử.** Với số nguyên độ dài biến đổi, cần tính số bit của từng phần tử hoặc dùng cận trên theo độ dài lớn nhất.
- **Quên cấu trúc biểu diễn.** Ma trận kề và danh sách kề của cùng một đồ thị có kích thước khác nhau.
- **Bỏ qua chỉ số và tiêu đề.** Trong dữ liệu lớn, các trường đếm, chỉ số và dấu phân cách có thể tạo ra chi phí tăng theo số phần tử.
- **Đồng nhất ký tự với byte.** Định dạng mã hóa biến độ dài có thể dùng nhiều byte cho một ký tự.
- **Nhầm kích thước nén với kích thước mở rộng.** Một biểu diễn ngắn có thể mô tả một đối tượng rất lớn.
- **Không nêu mô hình tính toán.** \(O(n)\) phép toán từ máy và \(O(n)\) phép toán bit không nhất thiết có cùng chi phí thực tế.
- **Gộp các tham số độc lập quá sớm.** Với đồ thị, ma trận hoặc dữ liệu thưa, giữ riêng \(V,E\), \(r,c\) hoặc \(k\) thường cho phân tích chính xác hơn.

## 9. Quy trình trình bày trong một bài phân tích thuật toán

Một phần phân tích rõ ràng nên nêu:

1. Định dạng và cách mã hóa đầu vào.
2. Các tham số cấu trúc, chẳng hạn \(n\), \(V,E\), \(r,c\) hoặc \(k\).
3. Độ dài biểu diễn theo bit hoặc byte, cùng các giả định đã dùng để rút gọn.
4. Mô hình chi phí: bit, từ máy, phép so sánh hay I/O.
5. Hàm thời gian và bộ nhớ theo các tham số đó.
6. Nếu cần, mối quan hệ giữa các tham số cấu trúc và tổng độ dài mã hóa.

Ví dụ, thay vì viết “BFS chạy tuyến tính”, hãy viết: “Với đồ thị được lưu bằng danh sách kề, BFS thực hiện \(O(V+E)\) phép toán từ máy. Mỗi chỉ số đỉnh cần \(O(\log V)\) bit; kích thước biểu diễn theo bit phụ thuộc vào cách mã hóa danh sách và các trường tiêu đề.” Cách viết này cho biết rõ đại lượng nào đang được đếm và giả định nào làm cho phép phân tích đúng.

## 10. Tự kiểm tra

**Câu 1.** Một số nguyên dương \(x\) được nhập ở dạng nhị phân. Độ dài biểu diễn của nó tăng theo đại lượng nào?

**Đáp án:** \(\Theta(\log x)\) bit. Vì vậy, một thuật toán chạy \(O(x)\) có thể là thời gian mũ theo độ dài biểu diễn.

**Câu 2.** Một mảng có \(n\) số nguyên, mỗi số dùng đúng 64 bit. Kích thước phần dữ liệu là bao nhiêu?

**Đáp án:** \(64n\) bit, tương đương \(8n\) byte, chưa tính tiêu đề và định dạng.

**Câu 3.** Vì sao không thể chỉ dùng \(V\) để mô tả đầy đủ kích thước của một đồ thị?

**Đáp án:** Số cạnh \(E\) và cách biểu diễn ảnh hưởng đáng kể đến lượng dữ liệu. Ma trận kề cần \(\Theta(V^2)\) ô, còn danh sách kề phụ thuộc vào \(V\) và \(E\).

**Câu 4.** Một chuỗi nén có độ dài 100 byte nhưng giải nén thành một tỷ ký tự. Khi phân tích thuật toán, cần ghi nhận những kích thước nào?

**Đáp án:** Cần phân biệt 100 byte của biểu diễn nén, một tỷ ký tự của dữ liệu sau giải nén và kích thước đầu ra nếu thuật toán tạo ra chuỗi đó. Chi phí giải nén, lưu trữ và xuất dữ liệu phụ thuộc vào từng kích thước.

**Câu 5.** Khi nào có thể coi phép so sánh hai số nguyên là thời gian hằng số?

**Đáp án:** Khi đã chọn mô hình như word-RAM và giả định mỗi số vừa trong một từ máy, đồng thời phép so sánh một từ được tính là hằng số. Trong mô hình bit hoặc với số nguyên nhiều từ, chi phí có thể tăng theo độ dài biểu diễn.

---

Kích thước đầu vào là nền tảng của mọi phân tích độ phức tạp. Luôn bắt đầu từ biểu diễn thực tế, đếm lượng thông tin cần lưu hoặc truyền, rồi mới chọn tham số và mô hình chi phí. Khi làm được điều đó, các kết luận về thời gian, bộ nhớ, cận dưới và khả năng mở rộng sẽ có cơ sở rõ ràng.
