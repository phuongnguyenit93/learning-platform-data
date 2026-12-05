# Chi phí theo đầu vào nén và theo dữ liệu sau giải nén

Một tệp nén có thể nhỏ hơn rất nhiều so với dữ liệu mà nó biểu diễn. Vì vậy, khi phân tích thuật toán xử lý dữ liệu nén, chỉ đếm số byte của tệp đầu vào là chưa đủ. Ta cần phân biệt **kích thước biểu diễn nén** với **kích thước dữ liệu sau giải nén**, rồi xác định chương trình thực hiện công việc trên dạng nào.

Sự phân biệt này ảnh hưởng trực tiếp đến thời gian, bộ nhớ và khả năng mở rộng. Một chương trình có thể đọc một đầu vào rất nhỏ nhưng phải tạo ra hàng gigabyte dữ liệu; ngược lại, nếu chỉ cần tính một thống kê có thể suy ra trực tiếp từ cấu trúc nén, chương trình có thể tránh giải nén toàn bộ.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Chủ đề này kết nối mô hình chi phí, kích thước và mã hóa: ta cần mô tả riêng chi phí đọc biểu diễn, giải nén, xử lý dữ liệu và tạo đầu ra.

## 1. Hai kích thước của cùng một dữ liệu

Gọi:

- **m** là độ dài của biểu diễn nén, tính bằng byte hoặc bit.
- **n** là độ dài dữ liệu sau giải nén, tính bằng cùng đơn vị.
- **C** là biểu diễn nén.
- **D** là dữ liệu được giải nén từ **C**.

Kích thước **m** mô tả lượng dữ liệu chương trình nhận ở dạng mã hóa. Kích thước **n** mô tả lượng dữ liệu mà chương trình nhìn thấy sau khi giải nén. Hai đại lượng này có quan hệ phụ thuộc vào định dạng và nội dung, nhưng không thể mặc định chúng bằng nhau hoặc có tỷ lệ cố định.

Ví dụ, một chuỗi gồm một triệu ký tự **A** có thể được biểu diễn bằng một bản ghi nén mô tả ký tự **A** và số lần lặp. Biểu diễn đó có thể chỉ chiếm vài byte hoặc vài chục byte tùy cách mã hóa số đếm, trong khi dữ liệu sau giải nén chứa một triệu ký tự.

Ngược lại, dữ liệu khó nén có thể có biểu diễn nén gần bằng hoặc thậm chí lớn hơn dữ liệu ban đầu do phần tiêu đề, bảng mã và thông tin kiểm tra. Do đó, **m** không nhất thiết luôn nhỏ hơn **n**.

### 1.1. Tỷ lệ mở rộng

Có thể mô tả mức mở rộng bằng tỷ lệ:

\[
\rho=\frac{n}{m},\qquad m>0.
\]

- Nếu \(\rho\) lớn hơn 1 nhiều lần, dữ liệu sau giải nén lớn hơn biểu diễn nén.
- Nếu \(\rho\) gần 1, kích thước hai dạng tương đương về bậc.
- Nếu \(\rho\) nhỏ hơn 1, biểu diễn nén có thể lớn hơn dữ liệu gốc do chi phí định dạng hoặc dữ liệu khó nén.

Tỷ lệ \(\rho\) chỉ mô tả một đầu vào cụ thể hoặc một lớp đầu vào đã xác định. Không nên coi tỷ lệ nén trung bình của một tập dữ liệu là giới hạn bảo đảm cho mọi tệp.

### 1.2. Kích thước theo byte và theo bit

Nếu tệp nén dài **m** byte thì biểu diễn có \(8m\) bit. Nếu dữ liệu giải nén dài **n** byte thì dữ liệu có \(8n\) bit. Khi chỉ xét bậc tiệm cận, đổi giữa byte và bit chỉ nhân kích thước với hằng số 8.

Tuy vậy, cần giữ đơn vị nhất quán khi tính dung lượng, băng thông và bộ nhớ. Chẳng hạn, tỷ lệ \(n/m\) không có ý nghĩa nếu tử số được tính bằng bit còn mẫu số tính bằng byte mà chưa đổi đơn vị.

## 2. Đo độ phức tạp theo dạng biểu diễn nào?

Khi đầu vào được nén, có ít nhất hai cách đặt câu hỏi:

1. **Chi phí theo biểu diễn nén:** chương trình tốn bao nhiêu tài nguyên khi độ dài đầu vào mã hóa là **m**?
2. **Chi phí theo dữ liệu sau giải nén:** chương trình tốn bao nhiêu tài nguyên khi phải xử lý **n** byte hoặc phần tử thực?

Cả hai đều hữu ích, nhưng trả lời hai câu hỏi khác nhau. Trong phân tích độ phức tạp, kích thước đầu vào thường là độ dài mã hóa mà thuật toán nhận. Với thuật toán làm việc trực tiếp trên dạng nén, có thể biểu diễn thời gian bằng hàm của **m** và đặc trưng cấu trúc của mã nén. Với chương trình giải nén rồi xử lý toàn bộ dữ liệu, **n** thường là tham số chi phối phần lớn công việc.

Một mô hình tổng quát là:

\[
T(m,n)=T_{\text{đọc}}(m)+T_{\text{giải nén}}(m,n)
+T_{\text{xử lý}}(n)+T_{\text{ghi}}(r),
\]

trong đó **r** là kích thước đầu ra. Các thành phần có thể chồng lấp trong một pipeline; công thức cộng biểu diễn trường hợp các giai đoạn thực hiện tuần tự. Nếu các giai đoạn chạy đồng thời, thời gian thực tế còn phụ thuộc khả năng song song, tốc độ của từng giai đoạn và thời gian chờ giữa chúng.

Cần nói rõ đang đo riêng thuật toán xử lý dữ liệu đã giải nén hay đo toàn bộ chương trình từ lúc đọc tệp nén đến khi ghi kết quả. Nếu chỉ đo phần xử lý sau giải nén, không được dùng kết quả đó để đại diện cho tổng thời gian của ứng dụng.

## 3. Chi phí giải nén

Giải nén biến biểu diễn **C** thành dữ liệu **D**. Chi phí phụ thuộc định dạng, thuật toán giải mã, kích thước từ điển, cấu trúc khối và cách cài đặt.

Với một bộ giải nén phải xuất toàn bộ **n** byte, riêng thao tác tạo hoặc ghi từng byte đầu ra đã cần ít nhất:

\[
T_{\text{giải nén}}(m,n)=\Omega(n).
\]

Đây là cận dưới theo kích thước đầu ra: không thể tạo đầy đủ một chuỗi dài **n** byte mà không tạo ra hoặc ghi nhận lượng thông tin tương ứng. Nhiều bộ giải nén tuần tự thực tế có thời gian gần tuyến tính theo tổng kích thước đầu vào và đầu ra, thường được mô tả dạng \(O(m+n)\) với giả định cụ thể về codec và cách cài đặt. Đây không phải cận trên phổ quát cho mọi định dạng hoặc mọi bộ giải mã.

Ví dụ, một bộ giải mã có thể phải đọc mã điều khiển trong tệp nén, tra bảng hoặc từ điển, rồi sao chép các đoạn dữ liệu đã giải mã vào bộ đệm đầu ra. Nếu một mã nén đại diện cho một đoạn lặp dài, bộ giải mã vẫn phải tạo đủ các byte khi yêu cầu đầu ra đầy đủ.

### 3.1. Chi phí đọc và kiểm tra định dạng

Ngoài việc giải mã nội dung, chương trình có thể phải:

- Đọc tiêu đề, phiên bản và thông tin cấu hình.
- Khởi tạo bảng mã hoặc từ điển.
- Đọc từng khối và xử lý ranh giới khối.
- Kiểm tra checksum hoặc mã xác thực toàn vẹn nếu định dạng hỗ trợ.
- Xử lý dữ liệu kết thúc, phần đệm và thông tin độ dài.

Các chi phí này có thể đáng kể với nhiều tệp nhỏ hoặc nhiều khối nhỏ, dù tổng số byte không lớn. Khi phân tích hệ thống thực tế, nên tách chi phí cố định cho mỗi tệp hoặc khối khỏi chi phí tỷ lệ với số byte.

### 3.2. Không phải lúc nào cũng cần giải nén toàn bộ

Nếu nhiệm vụ chỉ cần một phần dữ liệu hoặc một thống kê có thể tính trực tiếp từ biểu diễn nén, có thể không cần tạo toàn bộ **D**.

Ví dụ, nếu định dạng mã hóa một đoạn lặp bằng cặp **(ký_tự, số_lần)**, số lượng ký tự có thể được tính bằng cách cộng các số lần lặp. Chương trình có thể tính số ký tự mà không tạo ra chuỗi dài tương ứng.

Tuy nhiên, cách làm này phụ thuộc cấu trúc và ngữ nghĩa của định dạng. Với một codec tổng quát, muốn truy cập một vị trí cụ thể có thể phải giải mã từ đầu hoặc từ một điểm khôi phục gần nhất, trừ khi định dạng có chỉ mục hoặc hỗ trợ truy cập ngẫu nhiên.

## 4. Chi phí xử lý sau giải nén

Giả sử dữ liệu sau giải nén chứa **n** phần tử. Nếu thuật toán phải duyệt tất cả các phần tử và mỗi phần tử cần chi phí hằng số, phần xử lý có thời gian \(\Theta(n)\).

Nếu thuật toán sắp xếp **n** bản ghi bằng một thuật toán so sánh thông thường, phần xử lý thường có cận \(O(n\log n)\) phép so sánh. Nếu các khóa có độ dài thay đổi, chi phí so sánh từng khóa cũng phải được tính; không phải mọi phép so sánh đều có chi phí hằng số.

Khi giải nén xong rồi mới xử lý, tổng thời gian có thể có dạng:

\[
T(m,n)=O(m+n)+O(n\log n)
=O(m+n\log n),
\]

nếu bộ giải nén được chọn có thời gian \(O(m+n)\), thuật toán sắp xếp có chi phí \(O(n\log n)\), và chi phí vào ra khác không chi phối. Biểu thức này nêu rõ giả định của từng giai đoạn.

Nếu **n** lớn hơn **m** theo một tỷ lệ rất cao, chi phí xử lý trên dữ liệu sau giải nén có thể áp đảo chi phí đọc biểu diễn nén. Một đầu vào nhỏ không đồng nghĩa với một bài toán nhỏ sau khi giải mã.

## 5. Ví dụ: dữ liệu lặp được mã hóa bằng độ dài chuỗi

Xét một định dạng minh họa kiểu run-length encoding (RLE), trong đó mỗi đoạn liên tiếp gồm cùng một ký tự được lưu bằng cặp **(ký_tự, số_lần_lặp)**.

Ví dụ, chuỗi:

~~~text
AAAAAABBBCC
~~~

có thể được mã hóa thành:

~~~text
(A, 6), (B, 3), (C, 2)
~~~

Gọi **k** là số đoạn mã hóa và **n** là tổng số ký tự sau giải nén. Khi đó:

\[
n=\sum_{j=1}^{k}c_j,
\]

với \(c_j\) là số lần lặp trong đoạn thứ **j**.

### 5.1. Giải nén đầy đủ

Nếu chương trình phải tạo chuỗi ban đầu, nó cần ghi **n** ký tự. Với cách triển khai trực tiếp, thời gian giải nén là \(\Theta(k+n)\): đọc **k** bản ghi và xuất **n** ký tự. Bộ nhớ đầu ra là \(\Theta(n)\) nếu lưu cả chuỗi.

### 5.2. Tính độ dài mà không giải nén

Nếu chỉ cần tính tổng số ký tự, chương trình có thể đọc từng bản ghi và cộng số lần lặp:

~~~text
total = 0
for each (symbol, count) in encoded_runs:
    total = total + count
return total
~~~

Trong mô hình đơn vị, nếu mỗi số đếm vừa một từ máy, thời gian là \(O(k)\) phép cộng và bộ nhớ phụ \(O(1)\). Chương trình không cần tạo **n** ký tự.

Nếu các số đếm có độ dài tùy ý, phép cộng phải được phân tích theo số bit của từng số và tổng trung gian. Khi đó, mô hình chi phí bit được áp dụng cho chính thao tác cộng các bộ đếm.

### 5.3. Tìm số lần xuất hiện của một ký tự

Muốn đếm số lần xuất hiện của ký tự **A**, chương trình chỉ cần cộng số đếm của những bản ghi có ký tự **A**. Trong định dạng RLE này, việc tính có thể thực hiện trong \(O(k)\) lượt kiểm tra bản ghi mà không giải nén toàn bộ.

Điều này không có nghĩa mọi tác vụ trên dữ liệu nén đều có thể làm trong \(O(k)\). Nếu cần xuất từng ký tự, kiểm tra mọi cửa sổ con hoặc thực hiện một phép biến đổi phụ thuộc vào từng vị trí sau giải nén, chi phí có thể phụ thuộc trực tiếp vào **n**.

Ví dụ RLE minh họa một nguyên tắc quan trọng: **có thể khai thác cấu trúc nén để trả lời một câu hỏi mà không cần tái tạo dữ liệu đầy đủ**, nhưng chỉ khi phép tính được xác định trên thông tin mà biểu diễn nén giữ lại.

## 6. Ví dụ: xử lý tệp nhật ký nén

Giả sử một hệ thống lưu nhật ký dưới dạng tệp nén. Một tệp có kích thước **m = 20 MB** nhưng sau giải nén có **n = 2 GB** dữ liệu văn bản. Chương trình cần đếm số dòng có mức độ **ERROR**.

Có hai cách tổ chức:

**Cách 1 — Giải nén toàn bộ rồi đếm**

1. Đọc tệp nén.
2. Giải nén toàn bộ 2 GB ra bộ nhớ hoặc tệp tạm.
3. Duyệt các dòng và đếm dòng phù hợp.

Nếu lưu toàn bộ văn bản trong RAM, riêng dữ liệu giải nén cần khoảng 2 GB, chưa tính bộ đệm, cấu trúc chuỗi và bộ nhớ của chương trình. Thời gian phải bao gồm giải nén và duyệt dữ liệu.

**Cách 2 — Giải nén theo luồng và đếm ngay**

1. Đọc một khối dữ liệu nén.
2. Giải mã thành một khối văn bản.
3. Duyệt các dòng hoàn chỉnh trong khối và cập nhật bộ đếm.
4. Giữ lại phần cuối chưa đủ một dòng để ghép với khối tiếp theo.
5. Lặp lại cho đến hết tệp.

Nếu bộ giải nén hỗ trợ streaming và trạng thái đếm chỉ cần bộ nhớ hằng số ngoài bộ đệm, chương trình có thể tránh giữ toàn bộ 2 GB trong RAM. Thời gian vẫn phải xử lý gần như toàn bộ dữ liệu giải nén, nhưng bộ nhớ đỉnh có thể chỉ phụ thuộc vào kích thước khối và trạng thái của bộ giải nén.

Hai cách có thể cho cùng kết quả, nhưng khác nhau về bộ nhớ. Streaming không làm biến mất chi phí đọc và giải nén **n** byte; nó thay đổi cách lưu trữ và thời điểm xử lý dữ liệu.

## 7. Bộ nhớ: giải nén toàn bộ hay xử lý theo luồng?

Độ phức tạp không gian cần tính dữ liệu nén, dữ liệu giải nén, bộ đệm và cấu trúc mà thuật toán xử lý yêu cầu.

### 7.1. Giải nén toàn bộ vào bộ nhớ

Nếu chương trình giữ cả biểu diễn nén và dữ liệu giải nén cùng lúc, bộ nhớ có thể có dạng:

\[
S=O(m+n+S_{\text{thuật toán}}(n)).
\]

Nếu có thể giải nén ra tệp tạm rồi giải phóng bộ đệm nén trước khi xử lý, bộ nhớ RAM đỉnh có thể thấp hơn; đổi lại, hệ thống phải trả thêm chi phí lưu trữ và I/O trên thiết bị.

Nếu thuật toán sau giải nén cần lưu toàn bộ dữ liệu, chẳng hạn sắp xếp tại chỗ một mảng lớn hoặc xây dựng chỉ mục toàn cục, streaming bộ giải nén không tự động làm bộ nhớ thuật toán giảm xuống hằng số.

### 7.2. Xử lý theo luồng

Với xử lý streaming, dữ liệu được giải nén thành từng khối có kích thước **B**. Chương trình xử lý khối hiện tại rồi chuyển sang khối tiếp theo. Bộ nhớ có thể được mô tả bằng:

\[
S=O(B+W+S_{\text{trạng thái}}),
\]

trong đó **W** là bộ nhớ cửa sổ hoặc từ điển mà codec cần, còn \(S_{\text{trạng thái}}\) là bộ nhớ mà phép xử lý duy trì giữa các khối.

Ví dụ, đếm số dòng lỗi chỉ cần một bộ đếm và phần văn bản cuối khối chưa hoàn chỉnh. Nhưng tính trung vị chính xác của mọi giá trị có thể cần lưu nhiều dữ liệu hoặc dùng một cấu trúc dữ liệu có bộ nhớ tăng theo số phần tử.

### 7.3. Bộ nhớ đỉnh và vòng đời dữ liệu

Không nên cộng tất cả vùng nhớ một cách máy móc nếu chúng không tồn tại đồng thời. Bộ nhớ đỉnh là lượng bộ nhớ lớn nhất được dùng tại cùng một thời điểm.

Một pipeline có thể tái sử dụng bộ đệm sau khi xử lý xong khối trước. Ngược lại, nếu chương trình tạo nhiều bản sao chuỗi, giữ cả bản nén lẫn bản giải nén và xây dựng cấu trúc dữ liệu bổ sung, bộ nhớ đỉnh có thể lớn hơn nhiều so với kích thước dữ liệu gốc.

## 8. Thuật toán làm việc trực tiếp trên biểu diễn nén

Có những thuật toán có thể xử lý trực tiếp cấu trúc nén mà không tạo ra toàn bộ dữ liệu. Cách tiếp cận này thường được gọi là xử lý trên miền nén (compressed-domain processing).

Một số ví dụ:

- Đếm tổng độ dài các đoạn trong dữ liệu RLE bằng cách cộng số đếm.
- Tính tổng trọng số nếu biểu diễn nén lưu từng giá trị và số lần lặp.
- Bỏ qua một khối dữ liệu nếu metadata hoặc chỉ mục chứng minh khối đó không thể chứa kết quả cần tìm.
- Tính một số thống kê trên cấu trúc cây hoặc từ điển nén khi phép toán có thể được thực hiện trực tiếp trên cấu trúc đó.

Tuy nhiên, xử lý trực tiếp trên miền nén không phải lúc nào cũng đơn giản. Một biểu diễn nén có thể chứa tham chiếu lồng nhau, từ điển, bảng mã hoặc các khối phụ thuộc lẫn nhau. Muốn tìm một phần dữ liệu, thuật toán có thể phải giải mã một tiền tố dài hoặc nhiều khối liên quan.

Cần kiểm tra ba điều trước khi tuyên bố có thể tránh giải nén:

1. **Thông tin cần thiết có hiện diện trong biểu diễn nén không?** Nếu dữ liệu nén đã loại bỏ thông tin, không thuật toán nào khôi phục chính xác phần thông tin đó.
2. **Phép toán có thể được chuyển lên cấu trúc nén không?** Có thể tính trực tiếp trên đoạn, số lần lặp hoặc chỉ mục hay không?
3. **Chi phí của việc truy cập cấu trúc nén là bao nhiêu?** Một biểu diễn nhỏ có thể cần giải mã nhiều phần hoặc theo dõi tham chiếu phức tạp.

Nếu không thể chứng minh một phép tính tương đương trên dạng nén, phương án an toàn là mô hình hóa chi phí giải nén và xử lý dữ liệu đầu ra.

## 9. Đầu ra và cận dưới theo kích thước dữ liệu

Kích thước đầu ra có thể quyết định thời gian tối thiểu của chương trình. Nếu chương trình phải ghi **r** byte ra tệp hoặc mạng, nó cần ít nhất \(\Omega(r)\) thao tác ghi byte trong mô hình đầu ra tuần tự.

Điều này đặc biệt quan trọng với dữ liệu nén có khả năng mở rộng lớn. Một biểu diễn ngắn có thể mô tả một đầu ra rất dài. Nếu yêu cầu là tạo toàn bộ đầu ra, chi phí không thể chỉ phụ thuộc vào số byte nén **m**.

Ví dụ, một mã RLE lưu ký tự **A** và số lần lặp **N** bằng biểu diễn nhị phân của **N** có thể có độ dài \(O(\log N)\) bit, nhưng chuỗi giải nén có độ dài **N** ký tự. Việc xuất chuỗi đầy đủ cần \(\Omega(N)\) thời gian và \(\Omega(N)\) dung lượng đầu ra. Nếu yêu cầu chỉ là trả về độ dài **N**, kết quả có kích thước nhỏ và có thể tính từ trường số đếm mà không xuất chuỗi.

Do đó, khi phân tích một thuật toán trên đầu vào nén, phải ghi rõ nó cần trả về:

- Toàn bộ dữ liệu đã giải nén.
- Một phần dữ liệu.
- Một giá trị tổng hợp như số lượng, tổng hoặc cực trị.
- Một biểu diễn nén mới.
- Một chỉ mục hoặc cấu trúc hỗ trợ truy vấn.

Các yêu cầu đầu ra khác nhau có thể dẫn đến cận dưới và thuật toán phù hợp khác nhau.

## 10. Tỷ lệ mở rộng, trường hợp xấu và giới hạn tài nguyên

Một tệp nén cụ thể có thể có tỷ lệ mở rộng nhỏ, nhưng không thể suy rộng thành giới hạn cho mọi đầu vào nếu chưa xét codec và định dạng.

Khi xử lý dữ liệu không tin cậy hoặc dữ liệu đến từ nhiều nguồn, cần kiểm soát tài nguyên theo kích thước sau giải nén, vì tệp nhỏ có thể tạo ra lượng dữ liệu rất lớn. Các biện pháp thực tế có thể gồm:

- Giới hạn tổng số byte giải nén được chấp nhận.
- Giới hạn tỷ lệ mở rộng hoặc số lượng bản ghi theo chính sách của ứng dụng.
- Giới hạn bộ nhớ, thời gian và độ sâu của cấu trúc lồng nhau.
- Kiểm tra kích thước khối, số lượng mục từ điển và metadata trước khi cấp phát lớn.
- Kiểm tra checksum hoặc tính toàn vẹn nếu định dạng cung cấp.
- Dừng xử lý khi vượt ngân sách tài nguyên đã đặt.

Các giới hạn này là một phần của đặc tả chương trình. Khi có giới hạn tối đa **N_max** byte giải nén, phân tích thời gian và bộ nhớ cần nêu rõ thuật toán chỉ được bảo đảm trong miền đầu vào đáp ứng giới hạn đó. Không nên chỉ tin vào kích thước khai báo trong tiêu đề tệp; chương trình cần theo dõi lượng dữ liệu thực sự đã giải mã.

## 11. Công thức phân tích tổng hợp

Một cách trình bày rõ ràng là tách chi phí theo giai đoạn.

### 11.1. Chương trình giải nén rồi xử lý

Giả sử:

- Đọc **m** byte có chi phí \(O(m)\).
- Bộ giải nén có chi phí \(O(m+n)\).
- Thuật toán xử lý dữ liệu sau giải nén có thời gian \(T_A(n)\).
- Ghi **r** byte đầu ra có chi phí \(O(r)\).

Khi các giai đoạn chạy tuần tự:

\[
T(m,n,r)=O(m+n)+T_A(n)+O(r).
\]

Nếu \(T_A(n)=O(n\log n)\) và \(r=O(n)\), ta có:

\[
T(m,n,r)=O(m+n\log n).
\]

Nếu chỉ duyệt dữ liệu một lần, \(T_A(n)=O(n)\), tổng thời gian là \(O(m+n+r)\). Nếu đầu ra nhỏ và bộ giải nén tuyến tính, thường có thể viết \(O(m+n)\) cho trường hợp \(r=O(n)\).

### 11.2. Chương trình xử lý trực tiếp dạng nén

Nếu thuật toán có thể xử lý cấu trúc nén với tham số mô tả số khối hoặc số đoạn **k**, thời gian có thể được viết:

\[
T_{\text{nén}}=T_C(m,k,\text{cấu trúc}).
\]

Không thể tự động thay **n** bằng **m** trong công thức của thuật toán gốc. Cần có một thuật toán mới hoặc một chứng minh cho thấy thao tác trên dạng nén thực hiện cùng kết quả mà không cần duyệt toàn bộ dữ liệu mở rộng.

### 11.3. Khi cần biểu diễn theo một tham số duy nhất

Nếu codec bảo đảm \(n\le f(m)\) với một hàm **f** đã biết, có thể thay cận theo **n** bằng cận theo **m** thông qua **f**. Chẳng hạn, nếu định dạng và giới hạn ứng dụng bảo đảm \(n=O(m)\), một thuật toán \(O(n)\) sau giải nén cũng có cận \(O(m)\).

Nếu chỉ biết **n** có thể lớn theo hàm mũ của **m**, một thuật toán \(O(n)\) có thể là thời gian mũ theo kích thước biểu diễn. Cần dùng giới hạn thực sự của codec hoặc lớp đầu vào; không tự giả định một tỷ lệ nén cố định.

## 12. Những lỗi thường gặp

- **Chỉ dùng kích thước tệp nén để ước lượng bộ nhớ.** Chương trình có thể phải lưu dữ liệu sau giải nén lớn hơn rất nhiều.
- **Coi giải nén là thao tác miễn phí.** Giải nén phải đọc mã và thường phải tạo các byte đầu ra.
- **Đồng nhất số lần đọc byte nén với số byte xử lý.** Một mã nén có thể đại diện cho nhiều byte dữ liệu.
- **Bỏ qua kích thước đầu ra.** Nếu cần ghi toàn bộ dữ liệu giải nén, chi phí tối thiểu phụ thuộc vào kích thước đầu ra.
- **Cho rằng streaming luôn giảm độ phức tạp thời gian.** Streaming chủ yếu giảm nhu cầu lưu toàn bộ dữ liệu; chương trình vẫn có thể phải xử lý mọi byte.
- **Cho rằng mọi phép toán đều có thể thực hiện trực tiếp trên dạng nén.** Điều này chỉ đúng khi cấu trúc nén giữ đủ thông tin và phép toán có thể khai thác cấu trúc đó.
- **Dùng tỷ lệ nén trung bình làm giới hạn xấu nhất.** Tỷ lệ phụ thuộc nội dung và định dạng.
- **Không tính bộ nhớ cửa sổ và trạng thái bộ giải nén.** Streaming vẫn cần bộ đệm, từ điển hoặc cửa sổ theo yêu cầu của codec.
- **Không phân biệt thời gian xử lý và thời gian toàn pipeline.** Kết quả đo sau giải nén không bao gồm thời gian đọc và giải mã.

## 13. Quy trình đánh giá một chương trình xử lý dữ liệu nén

Khi phân tích hoặc thiết kế chương trình, hãy trả lời lần lượt:

1. **Định dạng nào được sử dụng?** Xác định codec, cấu trúc khối, từ điển và yêu cầu truy cập.
2. **Đầu vào nén dài bao nhiêu?** Đặt tham số **m**, nêu đơn vị và có tính metadata hay không.
3. **Dữ liệu sau giải nén dài bao nhiêu?** Đặt tham số **n**; nếu chưa biết trước, xác định giới hạn hoặc cách đo trong lúc chạy.
4. **Chương trình có cần giải nén toàn bộ không?** Xem xét truy vấn hoặc thống kê có thể tính trực tiếp trên dạng nén.
5. **Các giai đoạn tốn bao nhiêu?** Phân tích đọc, giải nén, xử lý, ghi và các chi phí cố định theo tệp hoặc khối.
6. **Bộ nhớ đỉnh là bao nhiêu?** Xét dữ liệu nén, bộ đệm, cửa sổ giải nén, dữ liệu đã giải mã và cấu trúc xử lý tồn tại đồng thời.
7. **Đầu ra có kích thước nào?** Cận dưới xuất dữ liệu có thể chi phối thời gian.
8. **Có giới hạn tài nguyên không?** Xác định ngưỡng dữ liệu giải nén, thời gian, bộ nhớ và hành vi khi vượt giới hạn.
9. **Đo lường có phản ánh toàn bộ công việc không?** Ghi rõ phép đo bắt đầu và kết thúc ở giai đoạn nào.

## 14. Bài tập tự kiểm tra

1. Phân biệt **m** và **n** trong phân tích một tệp nén.
2. Vì sao giải nén đầy đủ một dữ liệu dài **n** byte có cận dưới \(\Omega(n)\)?
3. Một bản ghi RLE chứa ký tự **A** và số lần lặp **N**. Hãy giải thích vì sao có thể tính tổng số ký tự mà không tạo chuỗi dài **N**.
4. Một chương trình giải nén toàn bộ tệp rồi sắp xếp **n** bản ghi. Nếu giải nén có chi phí \(O(m+n)\) và sắp xếp có chi phí \(O(n\log n)\), tổng thời gian có cận nào?
5. Vì sao giải nén theo luồng có thể giảm bộ nhớ đỉnh nhưng không loại bỏ chi phí xử lý **n** byte?
6. Nếu biểu diễn nén dài \(O(\log N)\) bit nhưng dữ liệu đầy đủ có **N** ký tự, việc xuất toàn bộ dữ liệu có cận dưới nào?
7. Khi nào có thể phân tích thuật toán chỉ theo **m** mà không cần tham số **n** riêng?

**Đáp án gợi ý**

1. **m** là độ dài biểu diễn nén; **n** là độ dài dữ liệu sau giải nén. Chúng phụ thuộc nội dung và codec, không nhất thiết bằng nhau.
2. Vì chương trình phải tạo hoặc ghi từng byte đầu ra nếu yêu cầu dữ liệu đầy đủ; có **n** byte thì cần ít nhất \(\Omega(n)\) công việc.
3. Chỉ cần đọc số lần lặp của từng bản ghi và cộng chúng. Chi phí phụ thuộc số bản ghi và độ dài bit của bộ đếm, không phụ thuộc số ký tự được mở rộng nếu không xuất chúng.
4. \(O(m+n)+O(n\log n)=O(m+n\log n)\).
5. Streaming xử lý từng khối và tái sử dụng bộ đệm, nên không phải giữ toàn bộ dữ liệu trong RAM; nhưng vẫn phải giải mã và xử lý các byte cần thiết.
6. \(\Omega(N)\) thao tác hoặc byte đầu ra.
7. Khi có quan hệ đã biết như \(n\le f(m)\) do định dạng hoặc giới hạn đầu vào bảo đảm, hoặc khi thuật toán làm việc trực tiếp trên dạng nén và có phân tích theo cấu trúc nén.

## 15. Ghi nhớ

Phân tích dữ liệu nén phải phân biệt kích thước biểu diễn **m**, kích thước sau giải nén **n** và kích thước đầu ra **r**. Nếu chương trình giải nén toàn bộ rồi xử lý, tổng chi phí gồm đọc biểu diễn, giải nén, xử lý và ghi kết quả. Nếu có thể khai thác cấu trúc nén để tính trực tiếp, chi phí có thể phụ thuộc vào kích thước và cấu trúc của mã nén thay vì toàn bộ dữ liệu mở rộng.

Giải nén theo luồng thường giúp giảm bộ nhớ đỉnh bằng cách xử lý từng khối, nhưng không loại bỏ cận dưới theo lượng dữ liệu phải thực sự đọc, giải mã hoặc xuất. Khi đánh giá một giải pháp, hãy nêu rõ tham số kích thước, codec, yêu cầu đầu ra, cách tổ chức bộ nhớ và giới hạn tài nguyên; nhờ đó kết luận về thời gian và bộ nhớ phản ánh đúng công việc chương trình phải thực hiện.
