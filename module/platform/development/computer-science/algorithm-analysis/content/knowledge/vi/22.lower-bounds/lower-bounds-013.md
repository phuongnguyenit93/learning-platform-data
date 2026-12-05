# Vì sao đổi mô hình có thể vượt qua một cận dưới cũ

Một cận dưới độ phức tạp không phải là giới hạn tuyệt đối cho mọi chương trình có thể giải một bài toán. Nó là kết luận có điều kiện: trong **một mô hình tính toán cụ thể**, với **một tập đầu vào cụ thể**, **định nghĩa đầu ra cụ thể** và **một thước đo chi phí cụ thể**, mọi thuật toán đều cần ít nhất một lượng tài nguyên nhất định.

Vì vậy, nếu một thuật toán mới có vẻ chạy nhanh hơn cận dưới đã biết, chưa thể kết luận rằng chứng minh cũ sai. Trước hết phải kiểm tra hai thuật toán có đang giải cùng một bài toán, trên cùng miền đầu vào, dưới cùng giả định và cùng cách tính chi phí hay không. Một thay đổi về mô hình có thể cho phép thao tác mà mô hình cũ cấm, cung cấp thêm thông tin, thay đổi tài nguyên được đo hoặc thu hẹp lớp đầu vào. Khi đó, cận dưới cũ có thể không còn áp dụng.

Ví dụ kinh điển là sắp xếp. Trong mô hình chỉ được so sánh hai khóa, sắp xếp chính xác n khóa phân biệt cần \(\Omega(n\log n)\) phép so sánh. Nhưng nếu khóa là số nguyên trong một miền đủ nhỏ, thuật toán Counting Sort có thể chạy trong \(O(n+U)\), với U là kích thước miền khóa. Khi \(U=O(n)\), thời gian là \(O(n)\). Thuật toán này không bác bỏ cận dưới so sánh: nó sử dụng giá trị khóa để truy cập trực tiếp vào mảng đếm, một thao tác không được phép trong mô hình chỉ so sánh.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Cận dưới** và tập trung vào việc nhận diện các giả định của một cận dưới, hiểu điều gì thay đổi khi đổi mô hình, rồi đánh giá công bằng thuật toán mới.

Sau bài học, bạn có thể:

- Phát biểu một cận dưới cùng mô hình, lớp đầu vào và thước đo chi phí của nó.
- Giải thích vì sao cận dưới so sánh cho sắp xếp không áp dụng trực tiếp cho Counting Sort.
- Phân biệt thay đổi mô hình tính toán với thay đổi bài toán hoặc giả định đầu vào.
- Đánh giá tác động của word-RAM, truy cập trực tiếp, tiền xử lý, song song và I/O.
- Phân biệt tổng công việc, thời gian tường, bộ nhớ và số lần truyền khối.
- Nhận biết khi nào một cận dưới cũ vẫn còn hiệu lực trong mô hình mới.
- Trình bày các điều kiện để so sánh hai thuật toán một cách công bằng.
- Xây dựng một checklist kiểm tra tuyên bố “vượt cận dưới”.

## 1. Cận dưới luôn có phạm vi áp dụng

Một phát biểu cận dưới thường có cấu trúc:

> Với mọi thuật toán thuộc lớp mô hình M, giải bài toán P trên mọi đầu vào thuộc tập I_n, theo thước đo chi phí C, cần ít nhất L(n) tài nguyên.

Có thể viết khái quát:

\[
\forall A\in\mathcal{A}(M),\quad
C_M(A,n)\geq L(n)
\]

Trong đó:

- \(M\) là mô hình tính toán: ví dụ mô hình chỉ so sánh, word-RAM, PRAM hoặc mô hình I/O.
- \(\mathcal{A}(M)\) là lớp thuật toán được phép trong mô hình đó.
- \(P\) là bài toán với yêu cầu đầu ra xác định.
- \(I_n\) là tập các đầu vào kích thước n mà thuật toán phải xử lý.
- \(C_M\) là thước đo chi phí: số phép so sánh, số phép toán máy, số bước song song, bộ nhớ hoặc số lần truyền dữ liệu.
- \(L(n)\) là cận dưới được chứng minh.

Khi đổi một thành phần trong các giả định này, kết luận có thể thay đổi. Một cận dưới không tự động mở rộng sang mô hình mà nó chưa phân tích.

### 1.1. Bốn câu hỏi trước khi dùng một cận dưới

Khi đọc một kết quả như \(\Omega(n\log n)\), hãy hỏi:

1. **Mô hình nào?** Thuật toán chỉ được so sánh hay được dùng phép toán trên biểu diễn số nguyên?
2. **Đầu vào nào?** Mọi hoán vị của các khóa phân biệt hay chỉ dữ liệu có cấu trúc?
3. **Đầu ra nào?** Sắp xếp chính xác toàn bộ phần tử hay chỉ tìm phần tử nhỏ nhất, top-k hoặc một thứ tự gần đúng?
4. **Chi phí nào?** Số phép so sánh, tổng thao tác, thời gian tường, bộ nhớ hay I/O?

Nếu chưa trả lời được bốn câu hỏi này, chưa nên áp dụng cận dưới vào một thuật toán cụ thể.

### 1.2. Cận dưới không phải là thời gian chạy của một cài đặt

Một cận dưới nói về mọi thuật toán trong một lớp mô hình. Nó không khẳng định rằng mọi cài đặt đều cần đúng lượng tài nguyên đó.

Ví dụ, cận \(\Omega(n\log n)\) cho biết không thể có thuật toán so sánh chính xác giải mọi trường hợp sắp xếp n khóa phân biệt với ít hơn bậc đó phép so sánh trong trường hợp xấu nhất. Một chương trình cụ thể có thể dùng nhiều phép so sánh hơn, cấp phát bộ nhớ kém hiệu quả hơn hoặc chịu chi phí hệ thống lớn hơn.

Cũng cần phân biệt:

- \(\Omega(f(n))\): cận dưới tiệm cận.
- \(O(f(n))\): cận trên tiệm cận.
- \(\Theta(f(n))\): cận chặt khi cả cận trên và cận dưới cùng bậc.

Một thuật toán đạt \(O(n\log n)\) trong mô hình so sánh và có cận dưới \(\Omega(n\log n)\) cho bài toán đó thì có độ phức tạp \(\Theta(n\log n)\) theo thước đo đang xét.

## 2. Mô hình tính toán quyết định thao tác nào được phép

Mô hình tính toán là một tập quy tắc xác định:

- Dữ liệu được biểu diễn như thế nào.
- Thuật toán có thể quan sát thông tin gì.
- Những phép toán nào được phép.
- Một phép toán có chi phí bao nhiêu.
- Bộ nhớ, bộ xử lý và truyền dữ liệu được tính ra sao.

Hai thuật toán có thể có cùng mã giả ở mức cao nhưng khác mô hình vì một thuật toán dùng phép truy cập mảng theo giá trị khóa, còn thuật toán kia chỉ được hỏi kết quả so sánh.

### 2.1. Mô hình so sánh

Trong mô hình so sánh, thuật toán không được đọc hoặc thao tác trực tiếp trên giá trị khóa. Nó chỉ được hỏi các câu hỏi như:

\[
x_i<x_j,\qquad x_i=x_j,\qquad x_i>x_j
\]

Kết quả so sánh cung cấp thông tin về thứ tự tương đối giữa các phần tử. Thuật toán phải suy ra thứ tự sắp xếp từ các kết quả đó.

Mô hình này phù hợp khi khóa là đối tượng tổng quát, chẳng hạn chuỗi, bản ghi hoặc đối tượng có hàm so sánh nhưng không có phép toán số học hữu ích.

### 2.2. Mô hình word-RAM

Trong mô hình word-RAM, máy xử lý các từ máy có độ rộng w bit. Các thao tác trên một từ, như cộng, trừ, dịch bit, AND/OR bit hoặc truy cập mảng bằng chỉ số một từ, thường được tính là O(1) nếu mô hình quy định chúng là thao tác cơ bản.

Mô hình này có thể khai thác cấu trúc biểu diễn số nguyên. Chẳng hạn, thuật toán có thể lấy một nhóm bit làm chữ số, dùng chữ số đó làm chỉ số vào mảng đếm hoặc thực hiện phép toán bit.

Điều kiện quan trọng là kích thước từ và miền giá trị phải được nêu. Không thể coi một số nguyên có hàng triệu bit là một từ máy O(1) nếu mô hình chỉ cho phép từ w bit.

### 2.3. Mô hình PRAM và tính toán song song

Trong mô hình PRAM, nhiều bộ xử lý thực hiện thao tác đồng thời và có quy tắc truy cập bộ nhớ chung. Ta thường đo:

- **Work:** tổng số thao tác của tất cả bộ xử lý.
- **Span hoặc depth:** độ dài đường phụ thuộc dài nhất, tức số bước tuần tự tối thiểu trong lịch thực thi song song.
- **Time:** số bước song song theo số bộ xử lý được cấp.

Một cận dưới về work không tự động là cận dưới cùng bậc cho thời gian tường khi có nhiều bộ xử lý. Ngược lại, giảm thời gian tường không có nghĩa đã giảm tổng công việc.

### 2.4. Mô hình I/O hoặc external memory

Khi dữ liệu lớn hơn bộ nhớ trong, thời gian đọc và ghi khối dữ liệu có thể chi phối. Mô hình I/O thường dùng:

- N: số phần tử dữ liệu.
- M: số phần tử có thể chứa trong bộ nhớ trong.
- B: số phần tử trong một khối truyền.

Thước đo là số lần truyền khối giữa bộ nhớ ngoài và bộ nhớ trong. Một thuật toán có ít phép toán CPU vẫn có thể rất chậm nếu truy cập dữ liệu rời rạc và gây nhiều lần đọc/ghi.

### 2.5. Bảng so sánh mô hình

| Mô hình | Thao tác hoặc tài nguyên chính | Câu hỏi cận dưới thường trả lời |
|---|---|---|
| Comparison | So sánh khóa | Cần ít nhất bao nhiêu phép so sánh? |
| Word-RAM | Thao tác trên từ máy | Có thể tận dụng phép toán số nguyên và bit đến đâu? |
| PRAM | Work, span, số bộ xử lý | Tổng công việc và độ sâu song song tối thiểu là bao nhiêu? |
| I/O | Số lần truyền khối | Cần bao nhiêu lượt đọc/ghi giữa các tầng bộ nhớ? |
| Streaming | Số lượt quét và bộ nhớ trạng thái | Có thể giải bài toán với ít lượt và ít bộ nhớ đến đâu? |

Một kết quả chỉ có ý nghĩa khi mô hình được nêu đủ rõ để người đọc biết những thao tác nào đã được tính và thao tác nào không tồn tại trong mô hình.

## 3. Ví dụ trung tâm: cận dưới sắp xếp bằng phép so sánh

Xét bài toán sắp xếp n khóa phân biệt theo thứ tự tăng dần. Có \(n!\) hoán vị đầu vào có thể xảy ra.

Trong mô hình so sánh, mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả khả dĩ: khóa thứ nhất nhỏ hơn hoặc lớn hơn khóa thứ hai. Có thể biểu diễn thuật toán bằng một cây quyết định nhị phân:

- Mỗi nút trong là một phép so sánh.
- Mỗi nhánh là một kết quả so sánh.
- Mỗi lá tương ứng với một kết luận về thứ tự đầu vào.

### 3.1. Cần ít nhất n! lá

Để sắp xếp chính xác mọi hoán vị của n khóa phân biệt, thuật toán phải phân biệt được tất cả n! thứ tự đầu vào.

Nếu hai hoán vị khác nhau đi đến cùng một lá, thuật toán sẽ đưa ra cùng kết luận thứ tự cho cả hai, nên ít nhất một trường hợp phải sai.

Vì vậy, cây quyết định cần ít nhất:

\[
L\geq n!
\]

lá.

### 3.2. Chiều cao cây quyết định

Một cây nhị phân có chiều cao h có nhiều nhất \(2^h\) lá. Do đó:

\[
2^h\geq n!
\]

Lấy logarit cơ số 2:

\[
h\geq\log_2(n!)
\]

Theo công thức Stirling:

\[
\log_2(n!)=
n\log_2 n-(\log_2 e)n+O(\log n)
\]

Suy ra:

\[
\boxed{h=\Omega(n\log n)}
\]

Vì chiều cao là số phép so sánh tối đa trên một đường đi, mọi thuật toán sắp xếp so sánh chính xác đều cần:

\[
\boxed{\Omega(n\log n)\text{ phép so sánh trong trường hợp xấu nhất}}
\]

Đây là cận dưới trong mô hình cây quyết định so sánh, với đầu vào là mọi hoán vị của n khóa phân biệt và yêu cầu sắp xếp chính xác.

### 3.3. Cận dưới đang giới hạn điều gì?

Chứng minh đếm số lá giới hạn số lượng thông tin mà các kết quả so sánh cung cấp. Nó không nói rằng:

- Mọi thao tác trên máy tính đều phải tốn \(\Omega(n\log n)\).
- Không thể khai thác giá trị số nguyên của khóa.
- Không thể dùng bảng đếm hoặc truy cập trực tiếp.
- Không thể giảm thời gian tường bằng xử lý song song.
- Không thể thay đổi bài toán thành tìm top-k hoặc sắp xếp gần đúng.

Nó chỉ nói rằng nếu thuật toán bị giới hạn ở các phép so sánh và phải sắp xếp chính xác mọi hoán vị khóa phân biệt, thì số phép so sánh trường hợp xấu nhất có cận dưới như trên.

## 4. Counting Sort vượt cận so sánh bằng cách dùng mô hình khác

Giả sử đầu vào gồm n số nguyên và mọi khóa thuộc miền:

\[
\{0,1,\ldots,U-1\}
\]

Counting Sort tạo một mảng đếm C có U phần tử. Với mỗi khóa x, tăng C[x]. Sau đó duyệt mảng đếm theo thứ tự chỉ số để xuất các khóa theo thứ tự tăng dần.

Mã giả đơn giản:

    count = array of U zeros

    for x in input:
        count[x] += 1

    for key from 0 to U - 1:
        repeat count[key] times:
            output key

### 4.1. Phân tích thời gian

- Khởi tạo mảng đếm: \(O(U)\).
- Đếm n khóa: \(O(n)\).
- Duyệt miền giá trị và xuất phần tử: \(O(U+n)\).

Tổng thời gian:

\[
\boxed{T(n,U)=O(n+U)}
\]

Bộ nhớ phụ cho mảng đếm là \(O(U)\). Nếu cần tạo mảng đầu ra riêng, bộ nhớ đầu ra là \(O(n)\).

Khi \(U=O(n)\):

\[
T(n,U)=O(n)
\]

Đây là tuyến tính theo n.

### 4.2. Vì sao không mâu thuẫn với \(\Omega(n\log n)\)?

Counting Sort sử dụng phép:

\[
C[x]\leftarrow C[x]+1
\]

trong đó x được dùng trực tiếp làm chỉ số mảng. Mô hình so sánh không cho phép thuật toán lấy giá trị khóa rồi truy cập vào ô tương ứng như vậy.

Counting Sort còn dựa vào giả định khóa là số nguyên trong miền hữu hạn đã biết. Nó không giải bài toán tổng quát trên mọi đối tượng khóa có thể so sánh.

Vì vậy, Counting Sort không phải một thuật toán so sánh chạy nhanh hơn cận dưới. Nó giải một lớp đầu vào có cấu trúc hơn trong một mô hình cho phép nhiều thao tác hơn.

### 4.3. Khi U lớn

Nếu U lớn hơn nhiều so với n, chi phí \(O(n+U)\) có thể không cạnh tranh. Ví dụ U có thể là \(n^3\), khi đó phần khởi tạo và duyệt miền giá trị có thể chi phối.

Cận so sánh vẫn hữu ích nếu không có giả định miền khóa nhỏ. Không có thuật toán nào tốt nhất cho mọi miền đầu vào và mọi thước đo.

### 4.4. Counting Sort ổn định

Một phiên bản ổn định tính tổng tích lũy trong mảng đếm, rồi duyệt đầu vào theo thứ tự ngược để đặt từng phần tử vào vị trí đầu ra. Phiên bản này thường có thời gian \(O(n+U)\), bộ nhớ \(O(n+U)\), và giữ nguyên thứ tự tương đối của các phần tử có cùng khóa.

Tính ổn định là một yêu cầu đầu ra bổ sung. Nếu cần bảo đảm này, thuật toán và phân tích phải tính cả bước tạo mảng đầu ra.

## 5. Radix Sort và biểu diễn chữ số

Radix Sort tiếp tục khai thác miền số nguyên, nhưng thay vì cần mảng đếm cho toàn bộ miền giá trị, nó sắp xếp theo từng chữ số hoặc từng nhóm bit.

Giả sử mỗi khóa có d chữ số trong cơ số b. Mỗi lượt dùng một thuật toán ổn định để sắp xếp theo một chữ số. Nếu dùng Counting Sort cho mỗi lượt, chi phí mỗi lượt là \(O(n+b)\).

Tổng thời gian:

\[
\boxed{T(n)=O(d(n+b))}
\]

Trong đó:

- n là số khóa.
- b là số giá trị có thể có của một chữ số.
- d là số chữ số cần xử lý.

Nếu chọn \(b=\Theta(n)\) và miền khóa có kích thước đa thức theo n, số chữ số có thể là hằng số. Khi đó thời gian có thể là O(n), với giả định phép lấy chữ số và truy cập mảng là O(1) trong word-RAM.

### 5.1. Đổi cơ số để giảm số lượt

Nếu khóa có w bit và mỗi lượt xử lý r bit, cơ số là \(b=2^r\), số lượt là:

\[
d=\left\lceil\frac{w}{r}\right\rceil
\]

Thời gian Counting Sort theo từng chữ số là:

\[
O\left(
\left\lceil\frac{w}{r}\right\rceil
(n+2^r)
\right)
\]

Chọn r lớn làm số lượt giảm nhưng mảng đếm lớn hơn. Chọn r nhỏ làm mảng đếm nhỏ nhưng cần nhiều lượt hơn.

Đây là ví dụ điển hình về cách mô hình và biểu diễn dữ liệu quyết định lựa chọn thuật toán.

### 5.2. Điều kiện word-RAM

Nếu mỗi khóa vừa trong một từ máy w bit, phép dịch bit và che mặt nạ có thể lấy chữ số trong thời gian O(1) theo mô hình word-RAM.

Nếu khóa dài tùy ý, số từ cần đọc để xử lý một khóa có thể tăng. Khi đó, không thể giữ nguyên phân tích như thể mọi khóa là một từ.

Cần ghi rõ:

- Độ rộng từ w.
- Số bit của mỗi khóa.
- Cách lấy chữ số.
- Kích thước cơ số b.
- Chi phí khởi tạo và truy cập mảng đếm.

## 6. Truy cập trực tiếp thay cho tìm kiếm bằng so sánh

Một ví dụ khác cho thấy thay đổi mô hình có thể vượt qua cận dưới tìm kiếm.

Giả sử cần kiểm tra một khóa nguyên x có thuộc tập S hay không. Tập có n phần tử phân biệt và miền khóa là \(\{0,\ldots,U-1\}\).

Nếu dữ liệu được lưu trong một mảng đã sắp xếp, tìm kiếm nhị phân cần \(O(\log n)\) phép so sánh trong trường hợp xấu nhất. Một cận dưới quyết định cho tìm kiếm so sánh cũng là \(\Omega(\log n)\) để phân biệt các khả năng chèn hoặc không có mặt trong miền khóa tổng quát.

Nếu ta dùng một mảng đánh dấu D có U vị trí:

- Duyệt S để đặt D[x] = true.
- Truy vấn thành viên kiểm tra D[x].

Sau khi tiền xử lý, một truy vấn thành viên cần O(1) phép truy cập mảng.

### 6.1. So sánh đúng chi phí

| Cách làm | Tiền xử lý | Mỗi truy vấn | Bộ nhớ |
|---|---:|---:|---:|
| Mảng đã sắp xếp + binary search | Có thể O(n log n) nếu cần sắp xếp | \(O(\log n)\) | \(O(n)\) |
| Bảng đánh dấu trực tiếp | \(O(U+n)\) | \(O(1)\) | \(O(U)\) |

Không thể chỉ so sánh \(O(1)\) với \(O(\log n)\) rồi kết luận bảng đánh dấu luôn tốt hơn. Cần tính cả chi phí khởi tạo, bộ nhớ U và số truy vấn.

Nếu chỉ có một truy vấn, tiền xử lý O(U) có thể không đáng. Nếu có rất nhiều truy vấn và U vừa phải, chi phí tiền xử lý có thể được phân bổ trên nhiều truy vấn.

### 6.2. Cận dưới cho một truy vấn và cận dưới cho toàn bộ hệ thống

Một cận dưới về số phép so sánh cho một truy vấn trong mô hình so sánh không tự động bao gồm chi phí xây dựng cấu trúc dữ liệu.

Ngược lại, một thuật toán có truy vấn O(1) có thể phải trả chi phí tiền xử lý và bộ nhớ lớn. Khi so sánh, hãy ghi riêng:

\[
T_{\text{total}}=
T_{\text{preprocess}}+
qT_{\text{query}}
\]

với q là số truy vấn.

Cần xác định cận dưới đang nói về một truy vấn sau tiền xử lý hay tổng chi phí từ lúc nhận dữ liệu ban đầu.

## 7. Phân biệt đổi mô hình với đổi lớp đầu vào

Một cận dưới thường giả định thuật toán phải xử lý mọi đầu vào thuộc một lớp nhất định. Nếu lớp đầu vào bị thu hẹp, cận dưới có thể không còn đúng.

### 7.1. Sắp xếp mọi hoán vị và sắp xếp dãy đã có thứ tự

Cận dưới so sánh \(\Omega(n\log n)\) xét mọi hoán vị của n khóa phân biệt.

Nếu đầu vào được bảo đảm đã sắp xếp, thuật toán không cần sắp xếp lại. Nếu yêu cầu chỉ là trả về dãy theo thứ tự và đầu vào đã thỏa điều kiện, có thể trả về ngay hoặc không thực hiện phép so sánh nào, tùy mô hình đầu ra.

Đây không phải là thuật toán giải bài toán tổng quát nhanh hơn cận dưới. Đó là bài toán trên một lớp đầu vào có lời giải được bảo đảm từ trước.

### 7.2. Đầu vào gần có thứ tự

Nếu đầu vào chỉ có một số lượng nhỏ nghịch thế hoặc có cấu trúc gần sắp xếp, thuật toán thích nghi với dữ liệu có thể nhanh hơn trên những đầu vào đó.

Tuy nhiên, nếu cận dưới được phát biểu cho mọi hoán vị, một thuật toán nhanh trên đầu vào gần sắp xếp không bác bỏ cận dưới trường hợp xấu nhất.

Cần phân biệt:

- Cận trường hợp xấu nhất trên mọi đầu vào.
- Cận trung bình theo phân phối đầu vào.
- Cận trên một lớp đầu vào được hứa trước.
- Cận theo một tham số cấu trúc như số nghịch thế.

### 7.3. Promise problem

Một bài toán có lời hứa (*promise problem*) chỉ yêu cầu thuật toán đúng trên các đầu vào thỏa một điều kiện đã công bố. Ví dụ:

- Đồ thị đầu vào luôn là cây.
- Ma trận luôn có hạng thấp.
- Khóa luôn thuộc một miền số nguyên nhỏ.
- Dữ liệu đã được sắp xếp một phần.
- Đầu vào thỏa một điều kiện hình học hoặc thống kê.

Lời hứa có thể giúp thuật toán chạy nhanh hơn vì nó loại bỏ các trường hợp khó. Nhưng lời hứa phải được bảo đảm từ nguồn dữ liệu hoặc được kiểm tra với chi phí thích hợp.

Nếu thuật toán phải tự kiểm tra lời hứa, chi phí kiểm tra cũng thuộc tổng chi phí.

## 8. Đổi yêu cầu đầu ra cũng có thể làm cận dưới cũ mất hiệu lực

Một cận dưới cho bài toán chính xác không nhất thiết áp dụng cho phiên bản xấp xỉ hoặc phiên bản chỉ yêu cầu một phần kết quả.

### 8.1. Sắp xếp chính xác và sắp xếp gần đúng

Sắp xếp chính xác yêu cầu mọi cặp phần tử xuất hiện theo đúng thứ tự khóa.

Một bài toán sắp xếp gần đúng có thể cho phép sai số thứ hạng, nhóm các khóa gần nhau hoặc chỉ yêu cầu phân vị. Cây quyết định cần phân biệt ít trạng thái đầu ra hơn, nên lập luận đếm lá của bài toán chính xác không tự động áp dụng.

Muốn có cận dưới cho bài toán gần đúng, phải đếm số kết quả vẫn được xem là hợp lệ và chứng minh lại.

### 8.2. Sắp xếp toàn bộ và top-k

Nếu chỉ cần k phần tử nhỏ nhất, không cần xác định thứ tự của toàn bộ n phần tử. Khi k nhỏ, bài toán có thể có thuật toán và cận dưới khác.

Cận dưới của sắp xếp toàn bộ không thể dùng trực tiếp cho top-k vì yêu cầu đầu ra ít hơn.

### 8.3. Ước lượng và quyết định

Bài toán ước lượng một đại lượng với sai số cho phép \(\varepsilon\) khác với bài toán tính chính xác đại lượng đó. Một cận dưới cho tính chính xác có thể không giới hạn cùng bậc số mẫu của bài toán xấp xỉ.

Ngược lại, nếu yêu cầu sai số rất nhỏ hoặc xác suất lỗi cực thấp, tài nguyên có thể tăng theo các tham số chính xác và độ tin cậy.

## 9. Cận dưới khi chuyển sang tính toán song song

Một thuật toán tuần tự thực hiện W thao tác. Nếu có P bộ xử lý, ta quan tâm đến số bước song song T_P.

Hai cận cơ bản thường được dùng:

\[
T_P\geq\frac{W}{P}
\]

vì P bộ xử lý không thể thực hiện hơn P thao tác trong một bước, và:

\[
T_P\geq D
\]

vì D là độ dài đường phụ thuộc dài nhất.

Do đó:

\[
\boxed{
T_P\geq\max\left(\frac{W}{P},D\right)
}
\]

Cận work và cận span giới hạn hai khía cạnh khác nhau.

### 9.1. Vì sao thời gian có thể giảm mà không vi phạm cận work?

Giả sử một thuật toán có work:

\[
W(n)=\Theta(n\log n)
\]

Nếu dùng P bộ xử lý và có đủ song song, thời gian tường có thể nhỏ hơn đáng kể so với W. Nhưng tổng số thao tác vẫn là W.

Vì vậy, một tuyên bố “chạy nhanh hơn \(\Omega(n\log n)\)” cần làm rõ đang nói về:

- Tổng số phép so sánh.
- Tổng work.
- Số bước song song.
- Thời gian tường trên P bộ xử lý.

Không thể dùng cận dưới số phép so sánh tuần tự để kết luận trực tiếp thời gian tường trên máy song song phải cùng bậc.

### 9.2. Cận work vẫn có thể áp dụng

Nếu cận dưới \(\Omega(n\log n)\) áp dụng cho số phép so sánh của mọi thuật toán so sánh chính xác, việc phân chia phép so sánh lên nhiều bộ xử lý không làm giảm số phép so sánh cần thiết.

Một thuật toán song song có thể hoàn thành nhanh hơn theo thời gian tường, nhưng vẫn cần ít nhất lượng work hoặc số so sánh đã được chứng minh.

### 9.3. Số bộ xử lý là một phần giả định

Một kết quả thời gian O(log n) với P rất lớn không thể so trực tiếp với thuật toán tuần tự O(n log n) nếu không nêu P và chi phí tạo/điều phối bộ xử lý.

Cần báo cáo ít nhất:

- Work W(n).
- Span D(n).
- Số bộ xử lý P.
- Thời gian T_P(n).
- Bộ nhớ tổng.
- Chi phí đồng bộ và truyền dữ liệu.

## 10. Cận dưới trong mô hình I/O

Với dữ liệu lớn, số lần truyền khối giữa đĩa và bộ nhớ có thể quan trọng hơn số phép toán CPU.

Trong mô hình external memory, giả sử:

- N phần tử cần được sắp xếp.
- Bộ nhớ trong chứa được M phần tử.
- Mỗi lần truyền đọc hoặc ghi B phần tử.

Đối với sắp xếp so sánh trong mô hình I/O chuẩn, một cận dưới kinh điển cho số lần truyền khối có dạng:

\[
\boxed{
\Omega\left(
\frac{N}{B}
\log_{M/B}\frac{N}{B}
\right)
}
\]

trong miền tham số thích hợp, khi dữ liệu lớn hơn bộ nhớ trong và mô hình giả định việc chuyển dữ liệu theo khối.

Cận này trả lời số lượt I/O tối thiểu, không phải số phép so sánh CPU tối thiểu.

### 10.1. Vì sao mô hình I/O khác RAM?

Trong RAM, truy cập một phần tử được tính theo thao tác từ máy. Trong mô hình I/O, việc lấy một khối từ bộ nhớ ngoài có chi phí lớn; thuật toán nên tận dụng mỗi lần đọc để xử lý nhiều phần tử trong khối.

Một thuật toán có thể thực hiện ít phép toán hơn nhưng truy cập dữ liệu rời rạc, gây nhiều lần truyền khối. Thuật toán khác có thể thực hiện thêm phép toán CPU nhưng đọc/ghi tuần tự theo khối và có ít I/O hơn.

### 10.2. Đọc cận I/O đúng cách

Khi dùng công thức cận dưới I/O, phải nêu:

- Kích thước dữ liệu N.
- Dung lượng bộ nhớ M.
- Kích thước khối B.
- Mô hình truy cập và số lượt đọc/ghi.
- Bài toán có phải sắp xếp so sánh chính xác không.
- Các điều kiện tham số để biểu thức có ý nghĩa.

Không nên so số lần I/O với số phép toán RAM như thể đó là cùng một đơn vị chi phí.

## 11. Randomization không tự động xóa cận dưới

Đổi từ thuật toán xác định sang thuật toán ngẫu nhiên là một thay đổi mô hình. Tuy nhiên, không phải cứ thêm random bits là có thể vượt mọi cận dưới.

Một chứng minh cận dưới trong mô hình ngẫu nhiên có thể cần xét kỳ vọng theo random bits, trường hợp xấu nhất theo đầu vào hoặc xác suất lỗi cho phép.

Ví dụ, một thuật toán sắp xếp ngẫu nhiên vẫn phải tạo ra thứ tự chính xác. Nếu nó chỉ được phép so sánh khóa, thông tin về thứ tự vẫn phải được thu thập qua các kết quả so sánh. Cận dưới cho thuật toán ngẫu nhiên cần được phát biểu và chứng minh theo mô hình xác suất tương ứng; không thể lấy nguyên một chứng minh cây quyết định tất định rồi tự động áp dụng mà không kiểm tra tiêu chuẩn chi phí.

### 11.1. Ba cách phát biểu khác nhau

Với thuật toán ngẫu nhiên A và đầu vào x, thời gian là biến ngẫu nhiên \(T_A(x,R)\). Có thể xét:

- Trường hợp xấu nhất của mọi chuỗi random bits.
- Kỳ vọng theo random bits trên từng đầu vào cố định.
- Xác suất thuật toán vượt một ngưỡng thời gian hoặc trả lời sai.

Các phát biểu này không tương đương. Cận dưới phải khớp với đúng đại lượng mà nó giới hạn.

### 11.2. Yao và phân phối đầu vào

Một kỹ thuật quan trọng trong lý thuyết cận dưới ngẫu nhiên là nguyên lý Yao. Ở dạng trực giác, để chứng minh mọi thuật toán ngẫu nhiên có một chi phí kỳ vọng xấu nhất đủ lớn, có thể tìm một phân phối đầu vào sao cho mọi thuật toán xác định đều có chi phí trung bình lớn dưới phân phối đó, rồi suy ra cận cho thuật toán ngẫu nhiên trong điều kiện phù hợp.

Điều này nhấn mạnh rằng cận dưới ngẫu nhiên vẫn cần lập luận về mô hình, phân phối và thước đo. Randomization thay đổi cách chứng minh, chứ không làm biến mất yêu cầu chứng minh.

## 12. Thay đổi thông tin có sẵn: tiền xử lý, chỉ mục và lời khuyên

Một cận dưới có thể giả định thuật toán bắt đầu mà không có thông tin phụ. Nếu một hệ thống được cung cấp chỉ mục, bảng tra cứu, dữ liệu đã tiền xử lý hoặc một chuỗi lời khuyên, lớp thuật toán có thể mạnh hơn.

### 12.1. Tiền xử lý

Nếu được phép tiền xử lý dữ liệu trước khi nhận truy vấn, thời gian truy vấn có thể giảm. Nhưng tổng chi phí cần tính:

\[
T_{\text{total}}=
T_{\text{preprocess}}+
qT_{\text{query}}
\]

và bộ nhớ của cấu trúc dữ liệu:

\[
S=S(n)
\]

Một truy vấn O(1) có thể cần cấu trúc O(n) hoặc O(U) được xây dựng trước.

### 12.2. Bảng tra cứu

Nếu miền đầu vào nhỏ, có thể tính trước đáp án cho mọi trường hợp và lưu trong bảng. Truy vấn sau đó chỉ cần truy cập bảng.

Cách làm này đổi mô hình thông tin: công việc đã được thực hiện trước thời điểm đo truy vấn. Cận dưới cho thuật toán không có bảng tra cứu không tự động áp dụng cho giai đoạn truy vấn của hệ thống có bảng.

Tuy nhiên, cần tính:
- Chi phí xây dựng bảng.
- Dung lượng lưu trữ.
- Chi phí cập nhật khi dữ liệu thay đổi.
- Chi phí xác định chỉ số và truy cập.
- Số truy vấn đủ lớn để tiền xử lý có lợi.

### 12.3. Advice hoặc thông tin phụ

Một số mô hình lý thuyết cho phép thuật toán nhận thêm chuỗi advice phụ thuộc vào đầu vào nhưng có giới hạn độ dài. Thông tin này có thể làm giảm số truy vấn hoặc số phép toán.

Một cận dưới trong mô hình không có advice không tự động áp dụng khi thuật toán được cấp thêm thông tin. Nhưng nếu advice quá lớn, chi phí tạo và truyền advice phải được xem xét ở cấp hệ thống.

## 13. Khi nào cận dưới cũ vẫn còn hiệu lực?

Không phải mọi thay đổi đều làm cận dưới mất hiệu lực. Nếu mô hình mới chỉ hạn chế thêm thuật toán, cận dưới cũ thường vẫn áp dụng, miễn là bài toán và thước đo không thay đổi.

Giả sử:

\[
\mathcal{A}(M')\subseteq\mathcal{A}(M)
\]

Nghĩa là mọi thuật toán được phép trong mô hình mới M' cũng là thuật toán được phép trong mô hình M, nhưng M' có ít lựa chọn hơn.

Nếu mọi thuật toán trong M cần ít nhất L(n) chi phí theo cùng thước đo, thì mọi thuật toán trong M' cũng cần ít nhất L(n).

Ngược lại, nếu:

\[
\mathcal{A}(M)\subsetneq\mathcal{A}(M')
\]

thì M' cho phép nhiều thuật toán hơn. Cận dưới đã chứng minh trên M không tự động áp dụng cho lớp lớn hơn M'.

### 13.1. Bảng quan hệ

| Thay đổi | Cận dưới cũ có tự động áp dụng? | Điều cần kiểm tra |
|---|---|---|
| Hạn chế thêm thao tác | Thường có, nếu cùng bài toán và chi phí | Lớp thuật toán mới có là tập con không? |
| Cho phép thêm phép toán | Không | Cận có phụ thuộc thao tác bị thêm không? |
| Thu hẹp đầu vào bằng lời hứa | Không | Chứng minh cũ có xét toàn bộ lớp mới không? |
| Nới lỏng đầu ra | Không | Số kết quả hợp lệ có thay đổi không? |
| Đổi từ tuần tự sang song song | Không cho thước đo thời gian | Cận cũ nói về work hay time? |
| Đổi từ RAM sang I/O | Không cho đơn vị chi phí khác | Cần cận theo số lần truyền khối |
| Thêm tiền xử lý hoặc advice | Không cho giai đoạn truy vấn | Cận có tính thông tin và chi phí chuẩn bị không? |

### 13.2. Mô phỏng mô hình mới bằng mô hình cũ

Một cách kiểm tra khác là hỏi: thuật toán trong mô hình mới có thể được mô phỏng trong mô hình cũ với chi phí bao nhiêu?

Nếu mọi thao tác của mô hình mới có thể mô phỏng bằng tối đa c(n) thao tác của mô hình cũ, thì cận dưới của mô hình cũ có thể chuyển thành cận dưới cho mô hình mới sau khi tính hệ số mô phỏng.

Ví dụ, nếu một thuật toán trong M' có chi phí T'(n), mô phỏng nó trong M cần không quá \(c(n)T'(n)\) thao tác, và M có cận L(n), thì:

\[
c(n)T'(n)\geq L(n)
\]

suy ra:

\[
T'(n)\geq\frac{L(n)}{c(n)}
\]

Phải chứng minh chi phí mô phỏng; không thể giả định mọi thao tác mới đều có giá O(1) trong mô hình cũ.

## 14. Một ví dụ tổng hợp: cùng tên bài toán, khác mô hình

Xét yêu cầu “sắp xếp n khóa”.

| Phiên bản | Mô hình và giả định | Chi phí có thể đạt | Cận cần đối chiếu |
|---|---|---:|---|
| Sắp xếp khóa tổng quát | Chỉ so sánh, mọi hoán vị khóa phân biệt | \(O(n\log n)\) | \(\Omega(n\log n)\) phép so sánh |
| Khóa nguyên miền nhỏ | Word-RAM, khóa trong [0,U), U=O(n) | Counting Sort \(O(n)\) | Cận so sánh không áp dụng trực tiếp |
| Khóa nguyên nhiều bit | Word-RAM, xử lý theo chữ số | Radix Sort \(O(d(n+b))\) | Phụ thuộc w, b và d |
| Đầu vào đã sắp xếp theo lời hứa | Lớp đầu vào thu hẹp | Có thể trả về ngay | Cận cho mọi hoán vị không áp dụng |
| Chỉ cần top-k | Yêu cầu đầu ra yếu hơn | Có thể ít hơn sắp xếp toàn bộ | Cần cận cho top-k |
| Sắp xếp trên máy nhiều bộ xử lý | PRAM, đo thời gian tường | Có thể giảm thời gian song song | Phải xét work, span và P |
| Dữ liệu lớn ngoài RAM | External memory, đo I/O | Tối ưu truyền khối | Dùng cận I/O |

Bảng này cho thấy một tên gọi nghiệp vụ như “sắp xếp” chưa đủ để xác định độ phức tạp. Mỗi dòng có thể là một bài toán hoặc một mô hình khác nhau.

## 15. Cách đánh giá tuyên bố “vượt cận dưới”

Khi một bài báo, thư viện hoặc nhóm phát triển tuyên bố thuật toán mới vượt qua một cận dưới đã biết, hãy kiểm tra theo trình tự sau.

### 15.1. Xác định chính xác định lý cũ

Ghi lại:

- Bài toán mà định lý cũ xét.
- Mô hình tính toán.
- Tập đầu vào.
- Yêu cầu đầu ra.
- Thước đo chi phí.
- Trường hợp xấu nhất, trung bình hay kỳ vọng.
- Các giả định về xác suất, bộ nhớ và tiền xử lý.

Không dùng một câu tóm tắt như “sorting có cận dưới n log n” làm thay thế cho phát biểu định lý đầy đủ.

### 15.2. Xác định điều thuật toán mới sử dụng

Kiểm tra thuật toán mới có:

- Đọc giá trị số nguyên hoặc bit của khóa.
- Dùng phép truy cập trực tiếp hoặc bảng tra cứu.
- Có thêm bộ nhớ hoặc tiền xử lý.
- Sử dụng nhiều bộ xử lý.
- Dựa trên lời hứa về đầu vào.
- Trả về kết quả xấp xỉ hoặc chỉ một phần kết quả.
- Cho phép xác suất lỗi khác 0.
- Tính chi phí theo đơn vị khác.

### 15.3. Viết hai mô hình cạnh nhau

Không chỉ mô tả bằng lời. Hãy tạo bảng:

| Thành phần | Cận dưới cũ | Thuật toán mới |
|---|---|---|
| Đầu vào |  |  |
| Đầu ra |  |  |
| Phép toán được phép |  |  |
| Thông tin phụ |  |  |
| Bộ nhớ |  |  |
| Tài nguyên được đo |  |  |
| Xác suất lỗi |  |  |
| Tiền xử lý |  |  |

Các ô khác nhau cho biết nơi cần chứng minh lại hoặc điều chỉnh cách so sánh.

### 15.4. Kiểm tra tính công bằng

Một so sánh công bằng nên tính cả tài nguyên mà thuật toán mới sử dụng để đạt kết quả:

- Thời gian chuẩn bị dữ liệu.
- Bộ nhớ phụ.
- Số bộ xử lý.
- Dung lượng bảng tra cứu.
- Chi phí truyền dữ liệu.
- Số lần thử và xác suất lỗi.
- Chi phí kiểm tra hoặc xác minh đầu ra.

Nếu thuật toán mới nhanh hơn vì được cấp thêm bộ nhớ hoặc thông tin chuẩn bị sẵn, hãy ghi rõ lợi thế đó thay vì coi hai điều kiện là giống nhau.

### 15.5. Kết luận có điều kiện

Một kết luận tốt có dạng:

> Thuật toán mới đạt O(n) trong mô hình word-RAM khi khóa là số nguyên w-bit, miền giá trị có kích thước O(n), và các thao tác truy cập mảng theo chỉ số được tính O(1). Kết quả này không mâu thuẫn với cận \(\Omega(n\log n)\) của sắp xếp so sánh, vì mô hình mới cho phép khai thác giá trị khóa ngoài phép so sánh.

Cách viết này nêu được điều kiện và giải thích chính xác vì sao cận cũ không bị bác bỏ.

## 16. Những lỗi lập luận thường gặp

### 16.1. Xem cận dưới như giới hạn của mọi mô hình

Một cận dưới trong mô hình so sánh không phải cận dưới cho mọi máy tính, mọi phép toán và mọi biểu diễn dữ liệu.

### 16.2. Chỉ so sánh thời gian mà bỏ qua mô hình

O(n) trong word-RAM với miền khóa bị chặn không thể được so sánh trực tiếp với \(\Omega(n\log n)\) phép so sánh trên khóa tổng quát mà không nêu khác biệt.

### 16.3. Bỏ qua miền giá trị

Counting Sort có thời gian O(n+U), không phải O(n) cho mọi U. Nếu U lớn, kết luận tuyến tính không còn đúng.

### 16.4. Bỏ qua tiền xử lý

Một truy vấn O(1) có thể dựa trên cấu trúc dữ liệu đã xây dựng với chi phí lớn. Cần tính tổng chi phí và số truy vấn để đánh giá.

### 16.5. Nhầm work với thời gian song song

P bộ xử lý có thể giảm thời gian tường, nhưng không tự động giảm tổng work. Cần báo cáo cả hai.

### 16.6. Nhầm số phép toán RAM với số lần I/O

Một thuật toán có nhiều phép toán CPU nhưng ít lần truyền khối có thể tốt hơn khi dữ liệu nằm ngoài bộ nhớ. Cần so sánh cùng đơn vị chi phí.

### 16.7. Dùng thuật toán xấp xỉ để bác bỏ cận cho bài toán chính xác

Nếu đầu ra được phép sai lệch hoặc thiếu một phần, lớp kết quả hợp lệ đã thay đổi. Cần cận dưới tương ứng cho bài toán xấp xỉ.

### 16.8. Giả định random bits luôn vượt được cận

Ngẫu nhiên hóa có thể cải thiện kỳ vọng hoặc xác suất thành công, nhưng vẫn bị ràng buộc bởi thông tin mà mô hình cung cấp. Cần một cận dưới dành riêng cho thuật toán ngẫu nhiên và thước đo xác suất tương ứng.

## 17. Quy trình thực hành khi đổi mô hình

Khi một thuật toán mới có vẻ vượt qua cận dưới cũ, hãy làm theo các bước:

1. **Viết lại bài toán.** Xác định chính xác đầu vào hợp lệ và đầu ra cần tạo.
2. **Ghi phát biểu cận dưới.** Nêu mô hình, giả định và đơn vị chi phí.
3. **Xác định mô hình mới.** Liệt kê phép toán, bộ nhớ, bộ xử lý và thông tin bổ sung.
4. **So sánh lớp đầu vào.** Kiểm tra thuật toán mới có dựa vào lời hứa hoặc miền dữ liệu hẹp hơn không.
5. **So sánh yêu cầu đầu ra.** Xác định kết quả mới có chính xác và đầy đủ như yêu cầu cũ không.
6. **Tách các thước đo.** Phân tích work, span, thời gian tường, bộ nhớ và I/O riêng.
7. **Tính chi phí phụ.** Đưa tiền xử lý, khởi tạo, xây dựng chỉ mục và xác minh kết quả vào tổng chi phí.
8. **Kiểm tra khả năng mô phỏng.** Xem thao tác mới có thể mô phỏng trong mô hình cũ với chi phí nào.
9. **Chọn cận dưới phù hợp.** Nếu mô hình hoặc bài toán đã thay đổi, tìm hoặc chứng minh cận dưới cho mô hình mới.
10. **Phát biểu kết luận có điều kiện.** Nêu rõ thuật toán vượt cận nào, trong giả định nào và theo thước đo nào.

## 18. Bài tập tự kiểm tra

### Bài 1: Phạm vi của cận dưới

Một định lý chứng minh sắp xếp cần \(\Omega(n\log n)\) phép so sánh. Định lý này có khẳng định mọi thuật toán trên máy tính cần \(\Omega(n\log n)\) thao tác không?

**Đáp án tham khảo:** Không. Cận chỉ áp dụng cho mô hình so sánh, bài toán sắp xếp chính xác và lớp đầu vào được định lý xét. Mô hình khác có thể cho phép thao tác trên biểu diễn khóa.

### Bài 2: Counting Sort

Counting Sort chạy trong O(n+U). Khi nào có thể kết luận thời gian là O(n)?

**Đáp án tham khảo:** Khi miền khóa có kích thước \(U=O(n)\), đồng thời các thao tác truy cập và tăng bộ đếm là O(1) theo mô hình đã chọn.

### Bài 3: Miền khóa lớn

Nếu U = n³, thời gian O(n+U) của Counting Sort có bậc nào?

**Đáp án tham khảo:** O(n³), nên không còn là tuyến tính theo n. Phần khởi tạo và duyệt miền khóa chi phối.

### Bài 4: Word-RAM

Vì sao cần nêu độ rộng từ w khi phân tích Radix Sort?

**Đáp án tham khảo:** Vì số chữ số cần xử lý phụ thuộc số bit của khóa và số bit mỗi chữ số. Nếu khóa không vừa trong một từ, việc lấy chữ số có thể cần nhiều thao tác.

### Bài 5: Lớp đầu vào có lời hứa

Nếu đầu vào được bảo đảm đã sắp xếp, thuật toán trả về ngay có bác bỏ cận sắp xếp so sánh không?

**Đáp án tham khảo:** Không. Cận cũ xét mọi hoán vị; lớp đầu vào mới chỉ gồm dãy đã có thứ tự, nên bài toán đã được thu hẹp bằng một lời hứa.

### Bài 6: Work và span

Một thuật toán song song có work \(W(n)=n\log n\) và chạy trên P bộ xử lý. Cận work cho biết điều gì?

**Đáp án tham khảo:** Tổng số thao tác vẫn là \(n\log n\). Thời gian song song còn phụ thuộc P và span; cận work cho \(T_P\geq W/P\).

### Bài 7: Tiền xử lý

Một cấu trúc dữ liệu có thời gian truy vấn O(1) nhưng cần O(n²) thời gian xây dựng. Cần báo cáo đại lượng nào khi có q truy vấn?

**Đáp án tham khảo:**

\[
T_{\text{total}}=O(n^2+q)
\]

cùng bộ nhớ của cấu trúc. Cần so với phương án không tiền xử lý trên cùng số truy vấn.

### Bài 8: I/O

Vì sao số phép toán RAM không đủ để đánh giá thuật toán trên dữ liệu lớn hơn bộ nhớ trong?

**Đáp án tham khảo:** Vì chi phí truyền khối giữa bộ nhớ ngoài và bộ nhớ trong có thể chi phối. Cần đo số lần I/O và xét kích thước khối, dung lượng bộ nhớ.

### Bài 9: Đổi yêu cầu đầu ra

Một thuật toán chỉ tìm k phần tử nhỏ nhất nhưng chạy nhanh hơn cận sắp xếp toàn bộ. Có mâu thuẫn không?

**Đáp án tham khảo:** Không. Top-k không yêu cầu sắp xếp toàn bộ n phần tử, nên cần cận dưới riêng cho bài toán top-k.

### Bài 10: Mô hình con

Nếu mô hình M' chỉ cho phép một tập thao tác nhỏ hơn mô hình M, cận dưới đã chứng minh cho M có còn áp dụng cho M' không?

**Đáp án tham khảo:** Có, nếu cùng bài toán, lớp đầu vào và thước đo chi phí. Lớp thuật toán của M' là tập con của lớp M nên không thể có thuật toán rẻ hơn cận đã chứng minh cho toàn bộ M.

### Bài 11: Mô hình mạnh hơn

Nếu mô hình M' cho phép truy cập trực tiếp theo giá trị khóa mà M cấm, có thể dùng cận dưới so sánh của M cho M' không?

**Đáp án tham khảo:** Không tự động. Cần chứng minh cận mới hoặc mô phỏng các thao tác của M' trong M và tính chi phí mô phỏng.

### Bài 12: Viết kết luận

Hãy viết một câu kết luận chính xác cho Counting Sort với khóa nguyên thuộc miền có U = O(n).

**Đáp án tham khảo:** Counting Sort chạy O(n) thời gian và dùng O(n) bộ nhớ đếm trong mô hình cho phép truy cập mảng theo chỉ số O(1), với đầu vào là các số nguyên thuộc miền có kích thước U = O(n); kết quả này không mâu thuẫn với cận \(\Omega(n\log n)\) của mô hình sắp xếp chỉ bằng phép so sánh.

## 19. Ghi nhớ

Cận dưới luôn gắn với mô hình tính toán, tập đầu vào, yêu cầu đầu ra và thước đo chi phí. Cận \(\Omega(n\log n)\) cho sắp xếp so sánh xuất phát từ việc cây quyết định phải phân biệt n! hoán vị, nên cần chiều cao ít nhất \(\log_2(n!)=\Omega(n\log n)\).

Counting Sort có thể chạy \(O(n+U)\), và là O(n) khi \(U=O(n)\), vì nó dùng giá trị số nguyên làm chỉ số mảng. Radix Sort khai thác biểu diễn chữ số trong word-RAM. Hai thuật toán này thay đổi mô hình thao tác và giả định về miền khóa, nên không bác bỏ cận dưới so sánh.

Tương tự, tiền xử lý có thể giảm thời gian truy vấn nhưng phải tính chi phí xây dựng và bộ nhớ; song song có thể giảm thời gian tường nhưng không tự động giảm work; mô hình I/O đo số lần truyền khối thay vì chỉ đếm thao tác CPU; bài toán xấp xỉ hoặc top-k có yêu cầu đầu ra khác bài toán chính xác.

Khi gặp tuyên bố vượt cận dưới, hãy đặt hai mô hình cạnh nhau, so sánh đầu vào, đầu ra, thao tác được phép, thông tin phụ và thước đo chi phí. Chỉ khi mọi giả định tương thích mới có thể dùng trực tiếp cận dưới cũ. Nếu mô hình đã thay đổi, cần phát biểu kết luận mới với các điều kiện rõ ràng và chứng minh cận dưới phù hợp cho mô hình đó.
