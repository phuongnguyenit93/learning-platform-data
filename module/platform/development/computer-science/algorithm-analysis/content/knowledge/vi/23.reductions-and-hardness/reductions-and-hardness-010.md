# Phân biệt chưa biết thuật toán nhanh với đã chứng minh không tồn tại

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Quy dẫn và độ khó**. Khi một bài toán chưa có thuật toán nhanh được biết đến, ta dễ nói rằng bài toán “không thể giải nhanh”. Nhưng hai phát biểu này khác nhau về mặt logic:

- **Chưa biết thuật toán nhanh:** trạng thái tri thức hiện tại chưa cung cấp một thuật toán đáp ứng giới hạn thời gian mong muốn.
- **Đã chứng minh không tồn tại thuật toán nhanh:** có một định lý cận dưới chứng minh rằng mọi thuật toán đúng trong một mô hình xác định đều phải vượt quá giới hạn đó trên một số đầu vào.

Thiếu một thuật toán tốt không phải là bằng chứng rằng thuật toán ấy không thể tồn tại. Để kết luận bất khả thi, cần chứng minh với lượng từ bao quát mọi thuật toán trong phạm vi đã nêu, đồng thời xác định mô hình tính toán và đại lượng chi phí.

Sự phân biệt này xuất hiện thường xuyên trong khoa học máy tính lý thuyết. Ta biết một số bài toán có cận dưới mạnh trong mô hình cụ thể; có những bài toán được chứng minh là không quyết định được; nhưng nhiều câu hỏi nổi tiếng như P so với NP vẫn chưa có lời giải. Việc hiện chưa tìm ra thuật toán đa thức cho một bài toán NP-đầy đủ không chứng minh rằng thuật toán đa thức không tồn tại.

## 1. Hai phát biểu có ý nghĩa khác nhau

Giả sử P là một bài toán và f(n) là ngưỡng thời gian mà ta mong muốn.

### 1.1. Chưa biết thuật toán nhanh

Phát biểu “chưa biết thuật toán chạy trong O(f(n))” mô tả tình trạng hiểu biết ở thời điểm hiện tại. Nó có thể có nghĩa:

- Chưa có ai tìm được thuật toán như vậy.
- Các thuật toán đã biết đều chậm hơn.
- Một số cách tiếp cận đã thử chưa thành công.
- Cận dưới đã biết còn yếu nên chưa loại trừ thuật toán nhanh hơn.
- Thuật toán có thể tồn tại nhưng chưa được phát hiện hoặc chứng minh.

Đây không phải một định lý bất khả thi. Một thuật toán mới có thể xuất hiện vào ngày mai và thay đổi tình trạng tri thức.

### 1.2. Đã chứng minh không tồn tại thuật toán nhanh trong mô hình M

Một phát biểu cận dưới có dạng:

“Với mọi thuật toán đúng A trong mô hình M, có một đầu vào kích thước n khiến A cần ít nhất c f(n) thao tác, khi n đủ lớn.”

Dạng lượng từ có thể viết:

\[
\forall A\in\mathcal A(P,M),\quad
T_A(n)=\Omega(f(n))
\]

trong đó \(\mathcal A(P,M)\) là tập mọi thuật toán đúng giải P trong mô hình M, và \(T_A(n)\) là chi phí worst-case của A.

Nếu chứng minh được điều này, ta đã loại trừ mọi thuật toán có worst-case tăng chậm hơn cận đó trong mô hình M. Kết luận có sức mạnh vì nó không phụ thuộc vào cách cài đặt cụ thể.

Tuy nhiên, phát biểu vẫn có phạm vi: nếu thay mô hình M, thay đại lượng chi phí, cho phép tiền xử lý hoặc thay đổi giả định đầu vào, cận dưới có thể không còn áp dụng.

### 1.3. Bảng phân biệt

| Phát biểu | Bản chất | Có thể bị thay đổi bởi thuật toán mới? |
|---|---|---|
| Chưa biết thuật toán O(f(n)) | Tình trạng tri thức | Có |
| Các thuật toán hiện biết đều chậm hơn f(n) | Quan sát về tập thuật toán đã biết | Có |
| Mọi thuật toán trong M cần Ω(f(n)) | Định lý cận dưới | Không, nếu giả định và mô hình giữ nguyên |
| Bài toán không quyết định được | Định lý bất khả quyết định trong mô hình hình thức | Không, trong phạm vi phát biểu |

Một thuật toán mới có thể giải quyết khoảng trống tri thức, nhưng không thể bác bỏ một định lý đúng trong cùng mô hình và giả định. Nếu có vẻ mâu thuẫn, thường là thuật toán mới dùng mô hình khác, giải một phiên bản bài toán khác hoặc cận dưới trước đó có giả định chưa được thỏa mãn.

## 2. Phải định nghĩa “nhanh” trước khi nói không thể nhanh

“Thuật toán nhanh” không phải một khái niệm tuyệt đối. Cần chọn ngưỡng và cách đo.

### 2.1. Nhanh theo bậc tiệm cận

Ta có thể hỏi liệu bài toán có thuật toán:

- Thời gian O(n).
- Thời gian O(n log n).
- Thời gian đa thức O(n^k), với k là hằng số.
- Thời gian dưới hàm mũ, chẳng hạn \(2^{o(n)}\).
- Thời gian gần tuyến tính hoặc gần tuyến tính theo kích thước mã hóa.

Một cận dưới Ω(n log n) loại trừ thuật toán O(n) trong mô hình đang xét, nhưng không loại trừ thuật toán O(n log n) hoặc O(n²).

Một cận dưới \(2^{\Omega(n)}\) mạnh hơn nhiều: nó loại trừ mọi thuật toán có thời gian dưới hàm mũ theo nghĩa tương ứng, trong mô hình và giả định đã nêu.

### 2.2. Nhanh theo thời gian thực tế

Một thuật toán O(n^3) có thể nhanh hơn thuật toán O(n^4) trên mọi kích thước đủ lớn về mặt tiệm cận, nhưng một triển khai O(n^3) có hằng số rất lớn vẫn có thể chậm trong miền dữ liệu thực tế.

Ngược lại, thuật toán O(n^2) có thể chạy rất nhanh với n nhỏ và dữ liệu phù hợp. Do đó, “không có thuật toán nhanh trong thực tế” thường là một nhận định phụ thuộc phần cứng, thời hạn, bộ nhớ và workload, không phải cận dưới lý thuyết nếu chưa định nghĩa mô hình.

### 2.3. Nhanh theo một đại lượng cụ thể

Một thuật toán có thể tối ưu về số phép so sánh nhưng tốn nhiều bộ nhớ; hoặc dùng ít phép toán CPU nhưng đọc nhiều block dữ liệu. Khi nói không tồn tại thuật toán nhanh, cần xác định đang chặn:

- Thời gian tuần tự.
- Work hoặc span trong tính toán song song.
- Số phép so sánh.
- Số truy cập bộ nhớ.
- Số block I/O.
- Bộ nhớ phụ.
- Số truy vấn hoặc vòng giao tiếp.

Cận dưới về một đại lượng không tự động là cận dưới cho mọi đại lượng khác.

## 3. Mô hình tính toán quyết định phạm vi của kết luận

Một định lý “không tồn tại thuật toán nhanh” luôn dựa trên một mô hình tính toán hoặc một lớp thuật toán.

### 3.1. Mô hình so sánh

Trong comparison model, thuật toán chỉ khám phá thứ tự giữa các khóa thông qua phép so sánh. Cận dưới Ω(n log n) cho sắp xếp bằng so sánh chứng minh rằng mọi thuật toán trong mô hình này cần ít nhất cỡ n log n phép so sánh ở worst-case.

Điều đó không chứng minh rằng mọi cách sắp xếp trên mọi kiểu dữ liệu đều cần n log n thời gian.

### 3.2. Word-RAM và miền số nguyên

Word-RAM cho phép các phép toán trên từ máy có w bit với chi phí được mô hình hóa là O(1). Thuật toán có thể khai thác phép toán số nguyên, dịch bit hoặc truy cập bảng theo khóa.

Counting Sort chạy O(n+k) khi khóa nằm trong miền số nguyên kích thước k. Nếu k = O(n), thời gian là O(n). Kết quả này không mâu thuẫn với cận dưới comparison sorting vì hai thuật toán thuộc hai mô hình khác nhau.

### 3.3. Mô hình bit

Mô hình bit tính chi phí theo độ dài mã hóa của dữ liệu. Một số nguyên có thể chiếm B bit; việc đọc hoặc thao tác trên số đó có thể phụ thuộc B.

Nếu chỉ đo theo số lượng phần tử n mà bỏ qua B, ta có thể gọi một thuật toán là O(n) trong khi chi phí xử lý các số rất lớn không phải tuyến tính theo kích thước bit của toàn bộ đầu vào.

### 3.4. Mô hình I/O và song song

Trong mô hình I/O, ta đếm số block chuyển giữa bộ nhớ ngoài và RAM. Trong mô hình song song, ta có thể đo work, span, số bộ xử lý và chi phí đồng bộ.

Một cận dưới tuần tự không tự động chứng minh cận dưới cho thời gian song song. Tương tự, một thuật toán tối ưu về work chưa chắc tối ưu về span hoặc số lần truy cập đĩa.

## 4. Ví dụ: cận dưới đã được chứng minh

Có những trường hợp ta thực sự biết rằng không thể có thuật toán tốt hơn một giới hạn trong mô hình cụ thể.

### 4.1. Sắp xếp bằng so sánh

Với n khóa phân biệt, có n! hoán vị cần phân biệt. Cây quyết định của comparison sort là cây nhị phân; để có ít nhất n! lá, chiều cao h phải thỏa:

\[
2^h\geq n!
\]

Do đó:

\[
h\geq\log_2(n!)=\Omega(n\log n)
\]

Đây là cận dưới worst-case cho mọi thuật toán sắp xếp bằng so sánh. Merge Sort và Heap Sort có cận trên O(n log n), nên chúng đạt tối ưu tiệm cận trong mô hình này.

Ở đây, câu “không có comparison sort nào chạy O(n) trong worst-case trên đầu vào tổng quát” là kết luận đã được chứng minh. Câu “không có thuật toán sắp xếp nào chạy O(n)” thì quá rộng và sai trong những mô hình cho phép khai thác miền số nguyên hạn chế.

### 4.2. Tìm cực đại bằng so sánh

Muốn tìm phần tử lớn nhất trong n phần tử, mỗi phép so sánh chỉ có thể loại tối đa một ứng viên khỏi khả năng là cực đại: phần tử thua cuộc.

Cần loại n−1 ứng viên, nên mọi thuật toán đúng cần ít nhất n−1 phép so sánh. Thuật toán quét tuyến tính thực hiện đúng n−1 phép so sánh.

Đây là cận dưới chính xác trong mô hình so sánh, không chỉ là nhận xét rằng chưa tìm được thuật toán dùng ít phép so sánh hơn.

### 4.3. Đọc dữ liệu tường minh

Nếu đầu vào gồm n mục tường minh và thuật toán phải kiểm tra tất cả để đưa ra kết luận chính xác, việc đọc dữ liệu tạo cận dưới Ω(n) lần truy cập trong mô hình mỗi lần đọc một mục có chi phí hằng số.

Cận này không áp dụng nếu đầu vào đã có một chỉ mục tóm tắt được tính trước và chi phí xây dựng chỉ mục được loại khỏi truy vấn. Phạm vi đo phải được nêu rõ.

## 5. Ví dụ: chưa biết thuật toán nhanh không có nghĩa là đã chứng minh bất khả thi

### 5.1. P và NP

P là lớp các bài toán quyết định có thể giải trong thời gian đa thức bởi máy Turing xác định.

NP là lớp các bài toán quyết định mà một lời giải “có” có thể được kiểm chứng trong thời gian đa thức, tương đương với khả năng giải trong thời gian đa thức bởi máy Turing không xác định.

Ta biết:

\[
P\subseteq NP
\]

Nhưng câu hỏi liệu:

\[
P=NP?
\]

hay:

\[
P\neq NP?
\]

vẫn là một bài toán mở.

### 5.2. Bài toán NP-đầy đủ

Một bài toán NP-đầy đủ thuộc NP và mọi bài toán trong NP có thể quy dẫn đa thức về nó. SAT là ví dụ kinh điển.

Nếu một bài toán NP-đầy đủ có thuật toán đa thức, thì mọi bài toán trong NP đều có thuật toán đa thức, suy ra P = NP.

Ngược lại, nếu chứng minh P khác NP, thì không bài toán NP-đầy đủ nào có thuật toán đa thức tổng quát.

Nhưng hiện chưa có chứng minh P = NP hoặc P khác NP. Vì vậy, việc chưa biết thuật toán đa thức cho SAT không phải là chứng minh rằng thuật toán đa thức không tồn tại.

### 5.3. Điều có thể nói chính xác

Có thể nói:

- Chưa biết thuật toán đa thức tổng quát cho SAT.
- SAT là NP-đầy đủ.
- Nếu SAT có thuật toán đa thức thì P = NP.
- Nếu P khác NP thì SAT không có thuật toán đa thức.
- Chưa biết giả thuyết P = NP hay P khác NP là đúng.

Không nên thay các phát biểu có điều kiện này bằng câu khẳng định rằng “SAT chắc chắn không thể giải trong thời gian đa thức”.

### 5.4. Thời gian mũ trong thực tế và tính đa thức

Một thuật toán O(2^n) có thể giải các đầu vào nhỏ hoặc có cấu trúc tốt, nhưng không phải thuật toán đa thức theo n. Một thuật toán O(n^100) là đa thức về mặt lý thuyết nhưng có thể hoàn toàn không thực dụng.

Độ phức tạp lớp P không đồng nghĩa “nhanh trong mọi ứng dụng”; NP-đầy đủ cũng không đồng nghĩa “không thể giải các thể hiện thực tế”. Cần phân biệt phân loại tiệm cận với hiệu năng thực tế.

## 6. Bất khả quyết định khác với chưa biết thuật toán

Một bài toán có thể khó vì mọi thuật toán đã biết đều chậm; cũng có thể bất khả quyết định, nghĩa là không tồn tại thuật toán luôn dừng và trả lời đúng cho mọi đầu vào.

### 6.1. Bài toán dừng

Bài toán dừng hỏi: cho một chương trình M và đầu vào x, liệu M có dừng khi chạy trên x hay không?

Không tồn tại thuật toán tổng quát luôn dừng và quyết định đúng câu trả lời cho mọi cặp (M,x). Đây là kết quả bất khả quyết định.

Kết luận mạnh hơn một cận thời gian: không chỉ chưa biết thuật toán nhanh, mà không có thuật toán quyết định tổng quát nào thỏa yêu cầu đúng đắn và luôn dừng.

### 6.2. Ý tưởng chứng minh bằng đường chéo

Giả sử tồn tại bộ quyết định H(M,x) luôn trả lời đúng liệu M có dừng trên x. Ta xây dựng chương trình D nhận mã chương trình M:

- D gọi H(M,M).
- Nếu H nói M dừng trên chính mã của nó, D chạy vô hạn.
- Nếu H nói M không dừng, D dừng ngay.

Xét D chạy trên chính mã D:

- Nếu H(D,D) nói D dừng, theo định nghĩa D lại chạy vô hạn.
- Nếu H(D,D) nói D không dừng, theo định nghĩa D lại dừng.

Cả hai khả năng đều mâu thuẫn với giả định H luôn trả lời đúng. Do đó H không tồn tại.

Đây là chứng minh không tồn tại thuật toán tổng quát, chứ không phải chỉ là chưa tìm ra chương trình đủ nhanh.

### 6.3. Phân biệt ba mức độ

| Mức độ | Điều đã biết | Ví dụ |
|---|---|---|
| Chưa biết thuật toán nhanh | Chưa có thuật toán đạt ngưỡng mong muốn | Thuật toán đa thức cho SAT chưa được biết |
| Có cận dưới trong mô hình | Mọi thuật toán trong mô hình cần ít nhất một chi phí | Comparison sorting cần Ω(n log n) so sánh |
| Bất khả quyết định | Không tồn tại thuật toán tổng quát luôn dừng và trả lời đúng | Bài toán dừng |

Không nên gọi một bài toán NP-đầy đủ là bất khả quyết định. NP-đầy đủ là một phân loại về độ khó trong thời gian đa thức; các bài toán NP-đầy đủ vẫn có thuật toán vét cạn hữu hạn cho mỗi đầu vào.

## 7. Quy dẫn giúp chuyển một kết quả khó như thế nào?

Quy dẫn là cách biến một thể hiện của bài toán A thành một thể hiện của bài toán B sao cho lời giải B có thể được dùng để giải A.

Ký hiệu \(A\leq_p B\) thường chỉ một phép quy dẫn many-one tính được trong thời gian đa thức.

Nếu \(A\leq_p B\) và B có thuật toán đa thức, thì A cũng có thuật toán đa thức: biến đổi đầu vào rồi chạy bộ giải B.

Do đó:

\[
A\leq_p B,\quad B\in P
\Rightarrow A\in P
\]

Chiều suy luận này rất quan trọng khi dùng quy dẫn để chứng minh độ khó.

### 7.1. Hướng quy dẫn khi chứng minh B khó

Muốn chứng minh B khó ít nhất bằng A, ta quy A về B:

\[
A\leq_p B
\]

Nếu A đã biết là khó, một thuật toán nhanh cho B sẽ kéo theo thuật toán nhanh cho A. Vì thế B không thể dễ hơn A theo phép quy dẫn đang xét.

### 7.2. Hướng quy dẫn ngược không chứng minh B khó

Nếu chỉ có:

\[
B\leq_p A
\]

thì kết quả này nói rằng B có thể được giải bằng cách dùng bộ giải A. Nó không chứng minh A khó bằng B.

Đảo hướng quy dẫn là lỗi thường gặp và có thể làm hỏng toàn bộ chứng minh NP-hardness.

### 7.3. Quy dẫn và phát biểu “không có thuật toán nhanh”

Nếu A là NP-đầy đủ và A quy dẫn đa thức về B, thì B là NP-hard theo phép quy dẫn tương ứng. Nếu B thuộc NP, B là NP-complete.

Tuy nhiên, từ NP-hard không thể kết luận vô điều kiện rằng B không có thuật toán đa thức, trừ khi ta thêm giả thuyết P khác NP. Nếu P = NP, các bài toán NP-đầy đủ cũng có thuật toán đa thức.

Quy dẫn chuyển độ khó giữa các bài toán; nó không tự giải quyết một giả thuyết chưa được chứng minh như P so với NP.

## 8. Cận dưới có điều kiện và các giả thuyết độ phức tạp

Một số kết quả cận dưới được chứng minh dưới giả thuyết rằng một bài toán nền tảng không có thuật toán nhanh hơn một ngưỡng nhất định.

### 8.1. Cận dưới vô điều kiện và có điều kiện

- **Cận dưới vô điều kiện trong mô hình M:** được chứng minh chỉ từ định nghĩa bài toán và mô hình, không dựa vào giả thuyết độ phức tạp chưa được giải.
- **Cận dưới có điều kiện:** nếu giả thuyết H đúng, thì không tồn tại thuật toán đạt thời gian tốt hơn một ngưỡng cho bài toán đang xét.

Một cận dưới có điều kiện vẫn là một kết quả toán học có giá trị, nhưng phạm vi kết luận phụ thuộc giả thuyết H.

### 8.2. ETH và SETH

Exponential Time Hypothesis (ETH) giả thuyết rằng 3-SAT với n biến không có thuật toán \(2^{o(n)}\) tổng quát.

Strong Exponential Time Hypothesis (SETH) là một giả thuyết mạnh hơn về giới hạn thời gian cho k-SAT khi k tăng.

Các giả thuyết này được dùng để chứng minh cận dưới có điều kiện cho nhiều bài toán khác thông qua quy dẫn. Ví dụ, một kết quả có thể nói rằng nếu ETH đúng thì một bài toán đồ thị không có thuật toán \(2^{o(n)}\) trong mô hình và tham số đã nêu.

Không được bỏ phần “nếu ETH đúng” khi trình bày kết luận. Nếu giả thuyết nền tảng thay đổi, cận dưới có điều kiện cũng cần được đánh giá lại.

### 8.3. Vì sao cần cận dưới có điều kiện?

Nhiều bài toán thực tế chưa có cận dưới vô điều kiện đủ mạnh để loại trừ thuật toán nhanh. Quy dẫn từ một giả thuyết khó đã được nghiên cứu rộng giúp giải thích vì sao cộng đồng tin rằng cải thiện đáng kể là khó.

Một cận dưới có điều kiện cũng giúp đánh giá thuật toán gần tối ưu: nếu thuật toán hiện tại chạy O(2^n) và ETH loại trừ \(2^{o(n)}\), ta có thể biết không có cải thiện dưới hàm mũ theo n trong phạm vi giả thuyết, dù vẫn có thể cải thiện hằng số hoặc cơ số mũ.

## 9. Khi nào có thể kết luận “không tồn tại thuật toán nhanh”?

Trước khi viết kết luận mạnh, hãy kiểm tra các điều kiện sau.

### 9.1. Phát biểu lượng từ

Có phải cận dưới áp dụng cho mọi thuật toán đúng trong lớp đang xét, hay chỉ cho một số thuật toán đã biết?

Nếu chứng minh chỉ áp dụng cho một thuật toán A, kết luận phải nói về A. Không được mở rộng sang mọi thuật toán.

### 9.2. Mô hình và thao tác

Mô hình có cho phép truy cập bảng, phép toán số nguyên, tiền xử lý, ngẫu nhiên hoặc song song không? Một thuật toán nhanh có thể nằm ngoài mô hình được dùng trong chứng minh cận dưới.

### 9.3. Định nghĩa kích thước đầu vào

n có phải số phần tử, số đỉnh, số biến, số bit hay tổng độ dài mã hóa? Một cận \(2^{\Omega(n)}\) có ý nghĩa khác nếu n là số biến so với khi n là tổng số bit của đầu vào.

### 9.4. Kiểu chi phí

Cận đang nói về worst-case, expected, average-case hay high-probability? Có tính chi phí tiền xử lý, bộ nhớ, I/O và giao tiếp không?

### 9.5. Giả thuyết phụ

Kết quả là vô điều kiện hay dựa trên P khác NP, ETH, SETH hoặc một giả thuyết khác? Nếu có, phải ghi rõ.

### 9.6. Phạm vi bài toán

Cận có áp dụng cho mọi đầu vào hợp lệ hay chỉ một họ đầu vào, một miền giá trị, một cấu trúc đồ thị hoặc một phân bố xác suất?

Một kết luận đúng cần giữ nguyên tất cả các điều kiện này.

## 10. Từ “chưa biết” đến “đã chứng minh”: một ví dụ quy trình nghiên cứu

Giả sử ta nghiên cứu bài toán P và muốn biết có thuật toán O(n²) hay không.

1. Tìm các thuật toán đã biết và chứng minh cận trên của chúng.
2. Kiểm tra liệu cận dưới hiện có có loại trừ O(n²) hay không.
3. Xác định mô hình tính toán và kiểu phân tích của các cận.
4. Tìm phép quy dẫn từ bài toán đã biết khó.
5. Nếu phép quy dẫn chỉ cho cận có điều kiện, ghi rõ giả thuyết nền tảng.
6. Nếu cận dưới còn yếu hơn O(n²), kết luận đúng là “chưa biết thuật toán tốt hơn” hoặc “chưa loại trừ O(n²)”, không phải “đã chứng minh không thể”.
7. Nếu cận dưới Ω(n²) đã được chứng minh trong cùng mô hình và cùng kiểu phân tích, khi đó có thể loại trừ thuật toán O(n^{2-\epsilon}) với epsilon phù hợp.

### 10.1. Khoảng cách cận trên và cận dưới

Giả sử hiện biết:

\[
\Omega(n)\leq T^*(n)\leq O(n^3)
\]

Khoảng cách lớn giữa hai phía không cho biết tối ưu thật sự là tuyến tính, bậc hai hay bậc ba. Nó cho thấy hiểu biết hiện tại chưa khép được độ phức tạp.

Có thể tiến bộ bằng cách:
- Thiết kế thuật toán tốt hơn để giảm cận trên.
- Chứng minh cận dưới mạnh hơn.
- Tìm một mô hình hoặc tham số hóa làm bài toán dễ phân tích hơn.
- Chứng minh cận dưới có điều kiện từ một giả thuyết đã nêu.

### 10.2. Không có thuật toán đã biết không phải một chứng minh

Một danh sách dài các thuật toán thất bại không tạo thành chứng minh rằng mọi thuật toán đều thất bại. Cận dưới cần một lập luận bao quát cả những thuật toán chưa được phát minh.

Đây là khác biệt giữa bằng chứng thực nghiệm, kinh nghiệm thiết kế thuật toán và chứng minh toán học.

## 11. Những lỗi thường gặp

**Đồng nhất “chưa biết” với “không tồn tại”.** Thiếu thuật toán là khoảng trống tri thức; bất khả thi cần định lý cận dưới hoặc bất khả quyết định.

**Nói “không thể nhanh hơn” mà không nêu mô hình.** Cận dưới comparison-based không tự động áp dụng cho Word-RAM hoặc mô hình I/O.

**Dùng cận dưới của một thuật toán cho toàn bộ bài toán.** Một cách cài đặt chậm không chứng minh mọi cách giải đều chậm.

**Quên lượng từ “mọi thuật toán”.** Cận dưới bài toán cần bao quát mọi thuật toán đúng trong phạm vi đã chọn.

**Đảo hướng quy dẫn.** Muốn chứng minh B khó bằng A, cần quy A về B; chiều ngược lại không đủ.

**Từ NP-hard suy ra vô điều kiện không có thuật toán đa thức.** Kết luận này cần giả thuyết P khác NP.

**Gọi NP-đầy đủ là bất khả quyết định.** Bài toán NP-đầy đủ vẫn có thuật toán vét cạn luôn dừng; câu hỏi là liệu có thuật toán đa thức hay không.

**Bỏ điều kiện ETH hoặc SETH.** Cận dưới có điều kiện phải giữ nguyên giả thuyết nền tảng.

**Nhầm worst-case với expected-case.** Cận dưới cho chi phí worst-case không tự động chặn kỳ vọng theo một phân bố khác.

**Bỏ qua tiền xử lý và cấu trúc đầu vào.** Một truy vấn có thể nhanh nhờ chỉ mục đã xây dựng; cần tính hoặc công bố chi phí tiền xử lý.

**Dùng benchmark để chứng minh bất khả thi.** Đo nhiều triển khai không thể loại trừ mọi thuật toán có thể tồn tại.

**Nói thuật toán đa thức luôn thực dụng.** Số mũ và hằng số có thể khiến thuật toán đa thức không dùng được ở quy mô thực tế.

## 12. Quy trình đánh giá một tuyên bố về độ khó

Khi đọc hoặc viết câu “không tồn tại thuật toán nhanh cho bài toán P”, hãy làm theo:

1. **Xác định bài toán:** đầu vào, đầu ra, điều kiện đúng đắn và các phiên bản đặc biệt.
2. **Định nghĩa nhanh:** O(n), O(n log n), thời gian đa thức, dưới hàm mũ hay một ngưỡng cụ thể.
3. **Định nghĩa kích thước:** số phần tử, số đỉnh, số biến hay độ dài bit.
4. **Xác định mô hình:** comparison, word-RAM, bit, I/O, song song hoặc máy Turing.
5. **Xác định metric:** thời gian, phép so sánh, bộ nhớ, work, span hay số lần I/O.
6. **Xác định kiểu phân tích:** worst-case, expected, average-case hoặc high-probability.
7. **Tìm cận dưới:** kiểm tra cận áp dụng cho một thuật toán hay mọi thuật toán.
8. **Kiểm tra phép quy dẫn:** hướng quy dẫn, chi phí biến đổi và điều kiện bảo toàn độ khó.
9. **Kiểm tra giả thuyết:** phân biệt kết quả vô điều kiện với kết quả dựa trên ETH, SETH hoặc P khác NP.
10. **So sánh cận trên:** xác định khoảng cách giữa thuật toán tốt nhất đã biết và cận dưới.
11. **Phát biểu đúng mức:** “chưa biết”, “chưa loại trừ”, “có cận dưới trong M”, “không quyết định được” hoặc “không có thuật toán đa thức nếu H đúng”.
12. **Nêu giới hạn:** không mở rộng kết luận sang mô hình hoặc phiên bản bài toán khác.

### 12.1. Bảng chọn cách diễn đạt

| Bằng chứng hiện có | Cách diễn đạt phù hợp |
|---|---|
| Chỉ có thuật toán hiện biết là chậm | “Các thuật toán đã biết có cận trên ...” |
| Chưa tìm được thuật toán đạt ngưỡng | “Hiện chưa biết thuật toán ...” |
| Có cận dưới cho một mô hình | “Mọi thuật toán trong mô hình M cần ít nhất ...” |
| Có cận dưới dựa trên giả thuyết H | “Nếu H đúng, không có thuật toán ... trong phạm vi ...” |
| Có chứng minh bất khả quyết định | “Không tồn tại thuật toán tổng quát luôn dừng và quyết định đúng ...” |
| Cận trên và dưới khớp | “Độ phức tạp tối ưu tiệm cận trong mô hình M là ...” |

## 13. Bài tập tự kiểm tra

**Bài 1.** Phân biệt phát biểu “chưa biết thuật toán O(f(n))” với “đã chứng minh mọi thuật toán cần Ω(f(n))”.

**Bài 2.** Vì sao cận dưới comparison sorting Ω(n log n) không loại trừ Counting Sort O(n+k)?

**Bài 3.** Phát biểu chính xác điều đã biết và chưa biết về P so với NP.

**Bài 4.** Nếu SAT có thuật toán đa thức thì hệ quả nào xảy ra đối với P và NP?

**Bài 5.** Bài toán dừng khác bài toán NP-đầy đủ ở điểm nào?

**Bài 6.** Muốn chứng minh B khó ít nhất bằng A bằng quy dẫn đa thức, cần hướng quy dẫn nào?

**Bài 7.** Từ A ≤p B và B thuộc P, ta suy ra điều gì?

**Bài 8.** Vì sao phải giữ giả thuyết ETH khi phát biểu một cận dưới có điều kiện?

**Bài 9.** Một thuật toán có cận dưới Ω(n²) trong comparison model. Có thể kết luận nó cần Ω(n²) trên Word-RAM không? Giải thích.

**Bài 10.** Vì sao benchmark nhiều thuật toán chậm không chứng minh không tồn tại thuật toán nhanh?

**Bài 11.** Nếu biết cận dưới Ω(n) và thuật toán tốt nhất đã biết O(n³), có thể kết luận độ phức tạp tối ưu là gì?

**Bài 12.** Hãy nêu ít nhất bốn thành phần cần xác định trước khi tuyên bố không có thuật toán nhanh.

### Gợi ý đáp án

1. Phát biểu thứ nhất mô tả trạng thái tri thức; phát biểu thứ hai là định lý lượng hóa mọi thuật toán trong một phạm vi đã xác định.
2. Cận dưới comparison sorting chỉ áp dụng cho thuật toán chỉ dùng so sánh. Counting Sort khai thác miền số nguyên và bảng đếm, nên thuộc mô hình khác.
3. Ta biết P ⊆ NP; chưa biết P = NP hay P ≠ NP.
4. Vì SAT là NP-đầy đủ, SAT có thuật toán đa thức sẽ kéo theo mọi bài toán trong NP có thuật toán đa thức, nên P = NP.
5. Bài toán dừng bất khả quyết định: không có thuật toán tổng quát luôn dừng và trả lời đúng. NP-đầy đủ là khó theo quy dẫn đa thức nhưng vẫn có thuật toán vét cạn luôn dừng.
6. Quy A về B: \(A\leq_p B\).
7. A cũng thuộc P vì có thể biến đổi đầu vào A sang B rồi dùng bộ giải đa thức của B.
8. Vì kết luận chỉ được chứng minh khi giả thuyết nền tảng đúng; bỏ điều kiện sẽ biến kết quả có điều kiện thành khẳng định vô điều kiện không được hỗ trợ.
9. Không. Cận dưới chỉ áp dụng trong comparison model; Word-RAM cho phép các thao tác khác có thể khai thác cấu trúc số nguyên.
10. Benchmark chỉ thử một tập hữu hạn triển khai và dữ liệu; nó không bao quát mọi thuật toán có thể được phát minh.
11. Chưa thể kết luận tối ưu. Khoảng cách giữa Ω(n) và O(n³) còn lớn.
12. Bài toán và phiên bản đầu vào; định nghĩa nhanh; kích thước đầu vào; mô hình tính toán; metric; worst/expected/high-probability; giả thuyết phụ; phạm vi tiền xử lý.

## Kết luận

“Chưa biết thuật toán nhanh” là mô tả tình trạng tri thức; “đã chứng minh không tồn tại thuật toán nhanh” là một định lý cận dưới hoặc bất khả quyết định với phạm vi và giả định rõ ràng. Không thể suy từ việc nhiều thuật toán hiện biết đều chậm sang kết luận mọi thuật toán đều phải chậm.

Một tuyên bố độ khó đáng tin cậy phải xác định bài toán, ngưỡng nhanh, mô hình tính toán, đại lượng chi phí, kiểu phân tích và các giả thuyết phụ. Quy dẫn giúp chuyển độ khó giữa các bài toán, nhưng hướng quy dẫn phải đúng; NP-hard không tự động chứng minh không có thuật toán đa thức nếu chưa giả định P khác NP. Hãy phân biệt kết quả vô điều kiện, cận dưới có điều kiện, bài toán mở và bất khả quyết định để diễn đạt chính xác giới hạn mà toán học thực sự đã chứng minh.
