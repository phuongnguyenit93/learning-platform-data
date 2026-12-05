# Điểm giao chi phí và vai trò của hằng số ở quy mô thực tế

Ký pháp tiệm cận giúp so sánh tốc độ tăng của thuật toán khi kích thước đầu vào đủ lớn. Tuy nhiên, ký pháp như \(O(n)\), \(O(n\log n)\) hay \(O(n^2)\) không cho biết trực tiếp thuật toán nào chạy nhanh hơn trên một đầu vào cụ thể. Hệ số hằng, số hạng bậc thấp, chi phí khởi tạo, cách truy cập bộ nhớ và đặc điểm phần cứng có thể làm thay đổi thứ tự hiệu năng ở các kích thước thực tế.

**Điểm giao chi phí** (crossover point) là vùng kích thước đầu vào mà tại đó chi phí của hai phương án bằng nhau hoặc đổi thứ tự. Phân tích điểm giao giúp giải thích vì sao một thuật toán có bậc tiệm cận tốt hơn chưa chắc là lựa chọn nhanh nhất cho dữ liệu nhỏ, và vì sao một thuật toán đơn giản có thể rất hiệu quả trong một miền kích thước nhất định.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này tập trung nối kết phân tích tiệm cận với quyết định chọn thuật toán ở quy mô thực tế.

## 1. Vì sao bậc tiệm cận chưa đủ để chọn thuật toán?

Khi biết các cận chặt:

\[
T_A(n)=\Theta(n),\qquad T_B(n)=\Theta(n^2),
\]

ta biết rằng thuật toán A có tốc độ tăng tốt hơn về lâu dài trong các điều kiện thông thường. Nhưng hai ký hiệu này không cho biết:

- Hệ số hằng trước mỗi số hạng là bao nhiêu.
- Thuật toán nào có chi phí khởi tạo lớn hơn.
- Kích thước đầu vào nào làm hai phương án đổi thứ tự.
- Dữ liệu có nằm vừa bộ nhớ đệm hay phải truy cập bộ nhớ ngoài.
- Phép toán được đếm có chi phí tương đương trên máy thực tế hay không.

Để so sánh ở kích thước hữu hạn, cần một mô hình chi tiết hơn, chẳng hạn:

\[
T_A(n)=a n+b,
\]

\[
T_B(n)=c n^2+d n+e.
\]

Các hệ số \(a,b,c,d,e\) biểu diễn chi phí của những thành phần khác nhau trong mô hình. Chúng có thể là số phép toán, số chu kỳ, thời gian hoặc một đơn vị chi phí đã được xác định. Chỉ được so sánh trực tiếp khi hai hàm sử dụng cùng đơn vị và cùng điều kiện đo.

Ký pháp \(O\) thường bỏ qua hệ số hằng và số hạng bậc thấp vì mục tiêu của nó là mô tả xu hướng khi \(n\) tăng. Khi chọn thuật toán cho dữ liệu thực tế, chính những phần bị lược bỏ này có thể quyết định kết quả.

## 2. Hằng số ẩn trong ký pháp tiệm cận

### 2.1. Ý nghĩa của hệ số hằng

Nếu:

\[
T(n)=O(n),
\]

thì tồn tại một hằng số \(c>0\) và một ngưỡng \(n_0\) sao cho:

\[
T(n)\le c n,\qquad n\ge n_0.
\]

Ký hiệu không nói \(c\) bằng 1. Hai thuật toán cùng có thời gian tuyến tính có thể có hệ số rất khác nhau:

\[
T_A(n)=2n,\qquad T_B(n)=80n.
\]

Cả hai đều thuộc \(O(n)\), nhưng trong mô hình phép toán này, B thực hiện công việc nhiều hơn A khoảng 40 lần với mọi \(n>0\).

Ngay cả khi hai thuật toán có cùng bậc, hệ số hằng vẫn có thể tạo khác biệt lớn. Mặt khác, hệ số đo trên một máy có thể thay đổi theo trình biên dịch, thư viện, kiểu dữ liệu và kiến trúc phần cứng.

### 2.2. Số hạng bậc thấp

Xét:

\[
T(n)=5n^2+30n+100.
\]

Khi \(n\) rất lớn, số hạng \(5n^2\) chi phối và \(T(n)=\Theta(n^2)\). Nhưng với \(n\) nhỏ, \(30n+100\) có thể đóng góp đáng kể.

Ví dụ, tại \(n=2\):

\[
5n^2=20,\qquad 30n+100=160.
\]

Số hạng bậc thấp lớn gấp tám lần số hạng bậc cao. Tại \(n=100\):

\[
5n^2=50\,000,\qquad 30n+100=3\,100.
\]

Lúc này số hạng bậc hai chiếm ưu thế. Điều này giải thích tại sao việc chỉ giữ số hạng tăng nhanh nhất có ích cho phân tích tiệm cận nhưng không mô tả đầy đủ hiệu năng ở mọi kích thước.

### 2.3. Hệ số và số hạng bậc thấp không phải chi phí cố định phổ quát

Các hệ số trong mô hình thường phụ thuộc cách cài đặt và dữ liệu. Ví dụ, thời gian đọc một phần tử có thể khác nhau nếu phần tử nằm liên tiếp trong bộ nhớ hay được truy cập qua con trỏ. Vì vậy, không nên xem hệ số ẩn là một hằng số tự nhiên giống nhau cho mọi máy và mọi đầu vào.

## 3. Điểm giao chi phí của hai thuật toán

Giả sử hai phương án có hàm chi phí:

\[
T_A(n)=a n+b,
\]

\[
T_B(n)=c n^2+d n+e,
\]

với các hệ số dương. Điểm giao lý thuyết được tìm bằng cách giải:

\[
T_A(n)=T_B(n).
\]

Sau khi giải, cần xác định miền mà mỗi hàm nhỏ hơn. Nếu các hàm liên tục theo \(n\), nghiệm có thể không phải số nguyên; kích thước đầu vào thực tế là số nguyên nên ta xét các giá trị lân cận.

### 3.1. Ví dụ: thuật toán tuyến tính có chi phí khởi tạo lớn

Xét hai mô hình đơn giản:

\[
T_A(n)=80n+500,
\]

\[
T_B(n)=n^2.
\]

Cho hai chi phí bằng nhau:

\[
n^2=80n+500.
\]

Chuyển vế:

\[
n^2-80n-500=0.
\]

Nghiệm dương là:

\[
n=\frac{80+\sqrt{8400}}{2}\approx85.8.
\]

Do đó, trong mô hình minh họa này:

- Với kích thước nhỏ hơn khoảng 86, \(T_B(n)\) nhỏ hơn \(T_A(n)\).
- Với kích thước lớn hơn khoảng 86, \(T_A(n)\) nhỏ hơn \(T_B(n)\).

Thuật toán A có thành phần tuyến tính nhưng phải trả chi phí khởi tạo 500 đơn vị. Thuật toán B có thành phần bậc hai nhưng khởi đầu rẻ. Ở đầu vào nhỏ, B có thể nhanh hơn; khi đầu vào đủ lớn, tốc độ tăng tuyến tính giúp A vượt lên.

Đây là một ví dụ toán học về điểm giao, không phải dự đoán thời gian của một chương trình cụ thể. Muốn áp dụng vào hệ thống thật, các hệ số phải được đo hoặc ước lượng từ đúng môi trường chạy.

### 3.2. Ví dụ: hệ số lớn có thể trì hoãn điểm giao rất xa

So sánh:

\[
T_A(n)=1000n,\qquad
T_B(n)=n\log_2 n.
\]

Với \(n>0\), điểm giao khác 0 thỏa:

\[
1000n=n\log_2 n.
\]

Chia hai vế cho \(n\):

\[
\log_2 n=1000
\quad\Longrightarrow\quad
n=2^{1000}.
\]

Thuật toán A có bậc tuyến tính, còn B có bậc \(n\log n\), nên A có tốc độ tăng tốt hơn về lâu dài. Nhưng trong mô hình này, hệ số 1000 làm A đắt hơn B cho đến một kích thước cực lớn.

Ví dụ này cho thấy hai điều có thể cùng đúng:

- Thuật toán tuyến tính tốt hơn về mặt tiệm cận.
- Thuật toán \(n\log n\) vẫn có thể nhanh hơn trong toàn bộ miền kích thước mà ứng dụng thực sự sử dụng.

Không nên diễn giải kết quả này thành khuyến nghị dùng thuật toán \(n\log n\) trong mọi trường hợp. Hệ số và chi phí thực tế có thể khác rất nhiều so với mô hình giả định.

### 3.3. Không phải lúc nào cũng chỉ có một điểm giao

Hai hàm có thể giao nhau nhiều lần nếu có các số hạng và hệ số khác nhau. Ví dụ, chi phí có thể có thành phần khởi tạo, thành phần tuyến tính, thành phần dao động do bộ nhớ đệm hoặc các nhánh xử lý theo kích thước.

Vì vậy, sau khi tìm nghiệm của phương trình, hãy kiểm tra dấu của:

\[
\Delta(n)=T_A(n)-T_B(n)
\]

trên từng khoảng. Điểm giao chỉ đánh dấu nơi hai mô hình bằng nhau; nó không tự cho biết thứ tự trước và sau nếu chưa xét dấu.

## 4. Đọc điểm giao bằng bảng và đồ thị

Khi không dễ giải phương trình chính xác, có thể tính hai hàm tại một số kích thước đại diện. Bảng dưới đây dùng mô hình ở mục 3.1:

\[
T_A(n)=80n+500,\qquad T_B(n)=n^2.
\]

| \(n\) | \(T_A(n)\) | \(T_B(n)\) | Chi phí nhỏ hơn |
|---:|---:|---:|---|
| 10 | 1.300 | 100 | B |
| 25 | 2.500 | 625 | B |
| 50 | 4.500 | 2.500 | B |
| 80 | 6.900 | 6.400 | B |
| 86 | 7.380 | 7.396 | A |
| 100 | 8.500 | 10.000 | A |
| 200 | 16.500 | 40.000 | A |

Các giá trị cho thấy điểm đổi thứ tự nằm giữa 80 và 86, phù hợp nghiệm xấp xỉ 85,8. Với bài toán thực tế, một bảng như vậy giúp kiểm tra phép giải và chỉ ra miền kích thước quan trọng.

Một đồ thị chi phí thường có hai trục:

- Trục ngang: kích thước đầu vào \(n\).
- Trục dọc: thời gian, số phép toán hoặc một đơn vị tài nguyên đã chọn.

Nếu giá trị tăng rất nhanh, có thể dùng thang logarit cho trục dọc. Khi dùng thang log, cần nhớ khoảng cách bằng nhau trên trục biểu thị tỷ lệ, không biểu thị hiệu số tuyệt đối.

## 5. Vì sao chi phí thực tế khác mô hình phép toán?

Một mô hình đếm phép toán là bước đầu hữu ích, nhưng máy tính thực thi lệnh trên nhiều tầng tài nguyên. Hai đoạn mã có cùng số phép toán tiệm cận vẫn có thể có thời gian khác nhau do:

- Truy cập bộ nhớ liên tiếp hoặc rải rác.
- Dữ liệu có nằm trong cache hay phải lấy từ RAM.
- Dự đoán nhánh thành công hay thất bại.
- Cấp phát và giải phóng bộ nhớ.
- Chi phí gọi hàm, tạo đối tượng hoặc chuyển đổi kiểu.
- Khả năng vector hóa và xử lý nhiều phần tử trong một lệnh.
- Đồng bộ hóa giữa các luồng.
- Đọc ghi tệp, mạng hoặc thiết bị lưu trữ.

### 5.1. Tính cục bộ của bộ nhớ

Một vòng lặp duyệt mảng liên tiếp thường tận dụng cache và prefetch của bộ xử lý. Một thuật toán duyệt danh sách liên kết có thể phải theo con trỏ đến những vị trí rải rác. Dù cả hai có thể thực hiện \(O(n)\) lần truy cập phần tử, thời gian thực tế có thể khác đáng kể.

Do đó, khi ước lượng hằng số, cần xem xét cách dữ liệu được bố trí và mẫu truy cập. Không nên gán một chi phí bằng nhau cho mọi thao tác đọc dữ liệu chỉ vì chúng đều được đếm là một phép truy cập.

### 5.2. Chi phí cấp phát

Một thuật toán tạo một đối tượng mới cho mỗi phần tử có thể phát sinh nhiều chi phí cấp phát và thu gom bộ nhớ. Thuật toán khác tái sử dụng một vùng đệm có thể giảm chi phí này. Hai phương án có cùng độ phức tạp thời gian vẫn có thể khác nhau đáng kể ở kích thước vừa và nhỏ.

### 5.3. Chi phí I/O

Nếu dữ liệu lớn hơn RAM, thời gian đọc ghi có thể chi phối tổng thời gian. Một thuật toán có ít phép tính nhưng truy cập đĩa ngẫu nhiên nhiều lần có thể chậm hơn thuật toán thực hiện thêm phép tính trong bộ nhớ.

Trong trường hợp này, cần dùng mô hình I/O hoặc mô hình ngoại bộ phù hợp, chẳng hạn đếm số khối đọc ghi thay vì chỉ đếm phép toán CPU. Điểm giao giữa hai thuật toán có thể thay đổi khi kích thước dữ liệu vượt ngưỡng bộ nhớ.

## 6. Điểm giao trong các ví dụ thuật toán quen thuộc

### 6.1. Insertion Sort và Merge Sort

Insertion Sort có thời gian xấu nhất \(O(n^2)\), nhưng cài đặt đơn giản, ít cấp phát và có thể hoạt động tốt trên mảng nhỏ hoặc gần như đã sắp xếp.

Merge Sort có thời gian \(O(n\log n)\) trong trường hợp xấu nhất, nhưng cần chi phí chia bài toán, trộn và thường cần bộ nhớ phụ. Với mảng nhỏ, chi phí cố định và bộ nhớ phụ có thể khiến Merge Sort không có lợi thế.

Một cách triển khai thực tế là dùng Merge Sort cho các đoạn lớn, nhưng khi một đoạn con nhỏ hơn ngưỡng \(k\), chuyển sang Insertion Sort. Ngưỡng \(k\) được chọn bằng cách đo trên dữ liệu và môi trường mục tiêu.

Mã giả minh họa:

~~~text
HYBRID-SORT(A, left, right):
    if right - left + 1 <= k:
        INSERTION-SORT(A[left..right])
        return

    mid = floor((left + right) / 2)
    HYBRID-SORT(A, left, mid)
    HYBRID-SORT(A, mid + 1, right)
    MERGE(A, left, mid, right)
~~~

Tính đúng đắn cần chứng minh rằng cả hai nhánh đều trả về đoạn đã sắp xếp và giữ nguyên phần tử. Phân tích thời gian phải xét cả ngưỡng \(k\), chi phí các đoạn nhỏ và chi phí trộn. Việc chọn \(k\) là vấn đề hiệu năng thực nghiệm sau khi đã bảo đảm thuật toán đúng.

### 6.2. Tìm kiếm tuyến tính và tìm kiếm nhị phân

Tìm kiếm tuyến tính có thời gian \(O(n)\) và có thể áp dụng cho dữ liệu chưa sắp xếp. Tìm kiếm nhị phân có thời gian \(O(\log n)\), nhưng yêu cầu dữ liệu đã được sắp xếp hoặc có cấu trúc hỗ trợ tìm kiếm có thứ tự.

Nếu chỉ thực hiện một truy vấn, chi phí sắp xếp dữ liệu trước khi tìm kiếm có thể lớn hơn lợi ích của tìm kiếm nhị phân. Nếu thực hiện nhiều truy vấn trên cùng dữ liệu, chi phí tiền xử lý được chia sẻ và tìm kiếm nhị phân có thể trở nên có lợi.

Gọi:

- \(S(n)\) là chi phí sắp xếp.
- \(L(n)\) là chi phí một lần tìm kiếm tuyến tính.
- \(B(n)\) là chi phí một lần tìm kiếm nhị phân.
- \(q\) là số truy vấn.

Hai phương án có tổng chi phí:

\[
T_{\text{linear}}(n,q)=qL(n),
\]

\[
T_{\text{sorted}}(n,q)=S(n)+qB(n).
\]

Phương án sắp xếp trước có lợi khi:

\[
S(n)+qB(n)<qL(n).
\]

Nếu \(L(n)>B(n)\), ta có ngưỡng truy vấn:

\[
q>\frac{S(n)}{L(n)-B(n)}.
\]

Đây là ví dụ về điểm giao phụ thuộc đồng thời vào kích thước dữ liệu và số truy vấn, không chỉ vào \(n\).

### 6.3. Mảng và bảng băm

Tìm kiếm tuần tự trong mảng không sắp xếp có thời gian \(O(n)\). Bảng băm thường có thời gian kỳ vọng \(O(1)\) cho một thao tác tra cứu dưới các giả định về hàm băm và hệ số tải, nhưng cần chi phí xây dựng bảng, bộ nhớ bổ sung và xử lý va chạm.

Nếu chỉ tra cứu một lần, xây dựng bảng có thể không đáng. Nếu có rất nhiều truy vấn, chi phí tiền xử lý được khấu hao qua các lần sử dụng. Điểm giao phụ thuộc số truy vấn, kích thước dữ liệu, phân bố khóa và chi phí bộ nhớ.

## 7. Chi phí tiền xử lý và số lần sử dụng

Nhiều thuật toán có hai phần:

1. Chi phí chuẩn bị dữ liệu một lần.
2. Chi phí cho mỗi truy vấn hoặc mỗi lần sử dụng.

Gọi \(P(n)\) là chi phí tiền xử lý, \(Q_A(n)\) và \(Q_B(n)\) là chi phí một truy vấn của hai phương án. Với \(q\) truy vấn:

\[
T_A(n,q)=P_A(n)+qQ_A(n),
\]

\[
T_B(n,q)=P_B(n)+qQ_B(n).
\]

Điểm giao theo số truy vấn được xác định bằng:

\[
P_A(n)+qQ_A(n)
=P_B(n)+qQ_B(n).
\]

Nếu \(Q_A(n)\ne Q_B(n)\), giải phương trình theo \(q\) rồi xét miền số truy vấn nguyên không âm.

Ví dụ, một chỉ mục có thể mất thời gian và bộ nhớ để xây dựng nhưng giúp truy vấn nhanh hơn. Khi số truy vấn thấp, tìm trực tiếp có thể rẻ hơn. Khi số truy vấn cao, chi phí xây chỉ mục được phân bổ cho nhiều truy vấn và phương án có chỉ mục có thể thắng.

Đây cũng là cách nhìn cơ bản của phân tích khấu hao: chi phí chuẩn bị hoặc tái cấu trúc được phân bổ qua một chuỗi thao tác. Tuy nhiên, điểm giao tổng chi phí và phân tích khấu hao là hai công cụ khác nhau; cần nêu rõ đang đo một thao tác, một chuỗi thao tác hay tổng vòng đời sử dụng.

## 8. Điểm giao khi có nhiều tài nguyên

Không phải lúc nào cũng có một con số “nhanh hơn” duy nhất. Hai thuật toán có thể đánh đổi thời gian, bộ nhớ và I/O.

| Tiêu chí | Phương án A | Phương án B |
|---|---|---|
| Thời gian chạy | Thấp hơn | Cao hơn |
| Bộ nhớ phụ | Cao hơn | Thấp hơn |
| Số lần đọc ghi | Nhiều hơn | Ít hơn |
| Tiền xử lý | Có | Ít hoặc không có |

Một phương án có thể nhanh hơn nhưng vượt giới hạn RAM. Khi đó, nó không phải lựa chọn khả thi dù thời gian đo thấp hơn. Ngược lại, một thuật toán tiết kiệm bộ nhớ có thể cần nhiều lượt quét dữ liệu hơn.

Cần phân tích từng tài nguyên riêng:

\[
T_A(n),\quad S_A(n),\quad I_A(n)
\]

cho thời gian, bộ nhớ và chi phí I/O. Một lựa chọn chỉ hợp lệ khi thỏa các ràng buộc tài nguyên của hệ thống. Có thể lập đường biên Pareto để nhận diện các phương án mà không phương án nào tốt hơn trên mọi tiêu chí.

### 8.1. Thuật toán song song

Với \(p\) bộ xử lý, thời gian thực thi có cận dưới bởi công việc chia cho số bộ xử lý và độ dài đường găng. Một mô hình ước lượng đơn giản có thể viết:

\[
T_p(n)\approx \frac{W(n)}{p}+S(n)+T_{\text{overhead}}(n,p),
\]

trong đó:

- \(W(n)\) là tổng công việc.
- \(S(n)\) là độ dài đường găng hoặc phần tuần tự.
- \(T_{\text{overhead}}\) là chi phí phân chia công việc, giao tiếp và đồng bộ.

Vì vậy, bỏ qua chi phí phụ, ta luôn có cận dưới \(T_p(n)\ge\max\{W(n)/p,S(n)\}\). Công thức cộng ở trên là mô hình gần đúng; bộ lập lịch, mất cân bằng tải, băng thông bộ nhớ và đồng bộ có thể làm thời gian thực tế khác đi. Tăng số bộ xử lý không đảm bảo thời gian giảm tỷ lệ thuận. Khi \(p\) tăng, chi phí giao tiếp hoặc phần tuần tự có thể chi phối. Điểm giao giữa bản tuần tự và bản song song phụ thuộc kích thước đầu vào, số bộ xử lý và phần chi phí phụ.

Do đó, khi so sánh thuật toán song song với thuật toán tuần tự, hãy tính cả thời gian khởi động và đồng bộ, không chỉ chia tổng số phép toán cho \(p\).

## 9. Cách ước lượng điểm giao bằng thực nghiệm

Nếu mô hình chi phí đủ đơn giản, có thể giải phương trình. Với chương trình thực tế, thường cần đo thời gian trên các kích thước đại diện.

Một quy trình thực nghiệm có kiểm soát:

1. **Xác định đầu vào đại diện.** Bao gồm kích thước nhỏ, gần điểm giao dự đoán, kích thước lớn và các kiểu phân bố dữ liệu quan trọng.
2. **Giữ điều kiện so sánh nhất quán.** Cùng máy, phiên bản chương trình, trình biên dịch, cấu hình và dữ liệu.
3. **Đo riêng các giai đoạn cần thiết.** Ví dụ tiền xử lý, truy vấn, đọc ghi và toàn bộ thời gian từ đầu đến cuối.
4. **Làm nóng môi trường nếu cần.** Với môi trường có JIT hoặc cache, lượt chạy đầu có thể không đại diện cho trạng thái ổn định.
5. **Chạy lặp nhiều lần.** Ghi trung vị hoặc phân vị phù hợp, đồng thời quan sát độ phân tán.
6. **Tăng độ phân giải quanh vùng giao.** Nếu hai phương án đổi thứ tự giữa hai kích thước, đo thêm các kích thước nằm giữa.
7. **Kiểm tra kết quả đúng.** Hai phương án phải thực hiện cùng đặc tả và trả kết quả tương đương.
8. **Báo cáo giới hạn phép đo.** Ghi rõ dữ liệu, phần cứng, đơn vị, số lần lặp và cách tính thống kê.

Không nên chọn điểm giao chỉ từ một lần chạy. Nhiễu do hệ điều hành, tiến trình nền, nhiệt độ CPU, cache và trạng thái lưu trữ có thể làm thứ tự thay đổi. Nếu chênh lệch nhỏ hơn mức dao động đo được, chưa có bằng chứng đủ mạnh để kết luận một phương án nhanh hơn.

### 9.1. Dùng mô hình hồi quy để ước lượng

Có thể khớp dữ liệu đo với một mô hình đơn giản, chẳng hạn:

\[
T(n)\approx an+b
\]

hoặc:

\[
T(n)\approx an\log n+bn+c.
\]

Các hệ số được ước lượng từ dữ liệu thực nghiệm. Sau đó, dùng hai mô hình để dự đoán vùng giao và kiểm tra lại bằng phép đo trực tiếp.

Mô hình hồi quy chỉ là công cụ xấp xỉ trong miền dữ liệu đã đo. Không nên ngoại suy xa nếu hành vi hệ thống thay đổi do cache, phân trang, giới hạn bộ nhớ hoặc chuyển sang I/O đĩa.

### 9.2. Không dùng phép đo thay cho chứng minh

Benchmark cho biết chương trình chạy thế nào trên một tập đầu vào và môi trường cụ thể. Nó không chứng minh tính đúng đắn, không chứng minh cận xấu nhất và không đảm bảo kết quả trên mọi máy.

Phân tích tiệm cận, chứng minh tính đúng đắn và đo thực nghiệm bổ sung cho nhau:

- Chứng minh cho biết thuật toán trả kết quả đúng theo đặc tả.
- Phân tích độ phức tạp cho biết xu hướng tăng theo kích thước và các giả định.
- Thực nghiệm cho biết hằng số và hành vi của một cài đặt cụ thể trong môi trường đã đo.

## 10. Trường hợp tốt, trung bình và xấu ảnh hưởng điểm giao

Một hàm chi phí có thể phụ thuộc vào nội dung đầu vào chứ không chỉ kích thước.

Ví dụ, Insertion Sort có thể chạy gần tuyến tính trên mảng đã sắp xếp, nhưng chạy bậc hai trên mảng đảo ngược. Nếu chỉ đo dữ liệu đã sắp xếp, điểm giao với một thuật toán khác sẽ không đại diện cho trường hợp tổng quát.

Khi so sánh, cần xác định:

- Trường hợp xấu nhất: đầu vào cùng kích thước có chi phí lớn nhất.
- Trường hợp tốt nhất: đầu vào có chi phí nhỏ nhất.
- Trường hợp trung bình: chi phí kỳ vọng theo một phân phối đầu vào được xác định.
- Trường hợp kỳ vọng của thuật toán ngẫu nhiên: lấy trung bình theo các lựa chọn ngẫu nhiên của thuật toán, có thể đồng thời phụ thuộc đầu vào.

Hai thuật toán có thể đổi thứ tự tùy phân bố dữ liệu. Nếu đầu vào gần như đã sắp xếp, một thuật toán thích ứng có thể có lợi thế; nếu dữ liệu ngẫu nhiên hoặc có cấu trúc xấu, thứ tự có thể khác.

Không nên nói “thuật toán A nhanh hơn B” nếu chưa nêu kích thước, phân phối dữ liệu và thước đo thời gian.

## 11. Hằng số trong phân tích không gian

Vai trò của hằng số không chỉ xuất hiện trong thời gian. Giả sử hai cấu trúc dữ liệu có bộ nhớ:

\[
S_A(n)=24n+O(1),
\]

\[
S_B(n)=8n+O(1)
\]

byte. Cả hai đều có bộ nhớ \(O(n)\), nhưng với giới hạn RAM cố định, B có thể lưu được nhiều phần tử hơn.

Tuy nhiên, số byte trên mỗi phần tử còn phụ thuộc căn chỉnh, con trỏ, metadata, dung lượng dự phòng và bộ cấp phát. Cần đo bộ nhớ đỉnh hoặc tính kích thước biểu diễn thực tế khi quyết định.

Một thuật toán dùng ít bộ nhớ hơn có thể cần thêm thời gian để tính lại dữ liệu hoặc đọc lại từ đĩa. Vì vậy, cần xem xét điểm giao giữa thời gian và bộ nhớ trong ràng buộc ứng dụng.

## 12. Những sai lầm thường gặp

- **Chọn thuật toán chỉ dựa vào bậc tiệm cận.** Bậc tốt hơn không đảm bảo nhanh hơn ở mọi kích thước hữu hạn.
- **Coi mọi hệ số ẩn đều bằng 1.** Ký pháp Big-O không cung cấp giá trị của hệ số.
- **Bỏ qua chi phí khởi tạo và tiền xử lý.** Các chi phí này có thể chi phối khi số truy vấn ít hoặc dữ liệu nhỏ.
- **Tìm nghiệm nhưng không kiểm tra miền.** Cần xét nghiệm dương, kích thước nguyên và dấu của hiệu hai hàm ở hai phía.
- **So sánh hai đơn vị khác nhau.** Không thể so số phép toán của một mô hình với mili giây đo thực tế mà chưa có phép quy đổi phù hợp.
- **Dùng một đầu vào duy nhất để benchmark.** Kết quả có thể không đại diện cho các kích thước hoặc phân bố khác.
- **Ngoại suy mô hình quá xa.** Cache, RAM, bộ nhớ ảo và I/O có thể tạo ra các ngưỡng thay đổi hành vi.
- **Bỏ qua ràng buộc bộ nhớ.** Phương án nhanh hơn nhưng vượt RAM không phải phương án khả thi.
- **Nhầm điểm giao thực nghiệm với bảo đảm tiệm cận.** Điểm giao đo trên một máy và một tập dữ liệu có thể thay đổi ở môi trường khác.
- **Đồng nhất chi phí trung bình với chi phí xấu nhất.** Phân bố đầu vào phải được nêu rõ.

## 13. Quy trình chọn thuật toán theo quy mô thực tế

Khi có nhiều phương án, hãy thực hiện theo trình tự:

1. **Xác nhận cùng đặc tả.** Bảo đảm các thuật toán trả kết quả đúng và đáp ứng cùng yêu cầu đầu ra.
2. **Xác định tham số kích thước.** Có thể cần nhiều tham số như số phần tử, số truy vấn, số bit, số khối I/O hoặc số luồng.
3. **Phân tích tiệm cận.** Tìm bậc thời gian, bộ nhớ và I/O để hiểu xu hướng khi kích thước tăng.
4. **Lập mô hình chi phí chi tiết.** Giữ lại hệ số, số hạng khởi tạo và các chi phí có ý nghĩa trong miền sử dụng.
5. **Tính hoặc ước lượng điểm giao.** Giải phương trình nếu mô hình đủ rõ; nếu không, dùng bảng và đo thực nghiệm.
6. **Kiểm tra các miền đầu vào.** Xét dữ liệu nhỏ, gần điểm giao, lớn và các phân bố quan trọng.
7. **Đưa ràng buộc tài nguyên vào quyết định.** Kiểm tra RAM, I/O, thời gian đáp ứng và chi phí tiền xử lý.
8. **Chọn ngưỡng chuyển đổi nếu cần.** Một thuật toán lai có thể dùng phương án đơn giản cho đầu vào nhỏ và phương án có bậc tốt hơn cho đầu vào lớn.
9. **Ghi lại giả định và bằng chứng.** Lưu môi trường đo, dữ liệu, số lần chạy, mô hình và giới hạn áp dụng.

Một quyết định kỹ thuật tốt thường có phạm vi rõ ràng: thuật toán nào được dùng cho kích thước nào, dựa trên mô hình hoặc phép đo nào, và khi nào cần đánh giá lại.

## 14. Bài tập tự kiểm tra

1. Vì sao \(O(n)\) không đủ để kết luận một thuật toán luôn nhanh hơn thuật toán \(O(n^2)\) trên mọi đầu vào?
2. Tìm điểm giao dương của hai mô hình \(T_A(n)=80n+500\) và \(T_B(n)=n^2\).
3. Với \(T_A(n)=1000n\) và \(T_B(n)=n\log_2 n\), điểm giao khác 0 nằm ở đâu?
4. Hai thuật toán có cùng độ phức tạp \(O(n\log n)\). Những yếu tố nào có thể khiến thời gian thực tế khác nhau?
5. Vì sao cần tính chi phí tiền xử lý khi so sánh tìm kiếm tuyến tính với tìm kiếm nhị phân trên dữ liệu chưa sắp xếp?
6. Khi nào streaming có thể giảm bộ nhớ nhưng không làm giảm bậc thời gian?
7. Vì sao benchmark một lần trên một đầu vào không đủ để xác định điểm giao đáng tin cậy?
8. Một phương án nhanh hơn nhưng vượt giới hạn RAM có nên được chọn không? Giải thích.
9. Nếu hai phương án có cùng bậc tiệm cận, thông tin nào cần được giữ lại để so sánh ở kích thước thực tế?

**Đáp án gợi ý**

1. Vì Big-O bỏ qua hệ số hằng và số hạng bậc thấp; ở kích thước nhỏ, các phần này có thể chi phối.
2. Giải \(n^2=80n+500\), nghiệm dương là \((80+\sqrt{8400})/2\approx85{,}8\). Thứ tự đổi quanh \(n=86\).
3. Chia hai vế cho \(n>0\), được \(\log_2 n=1000\), nên \(n=2^{1000}\).
4. Hệ số hằng, số hạng bậc thấp, truy cập cache, cấp phát, nhánh, I/O, trình biên dịch và phần cứng.
5. Vì tổng chi phí của phương án sắp xếp trước gồm cả sắp xếp và các truy vấn; chỉ khi có đủ truy vấn thì chi phí chuẩn bị mới được bù lại.
6. Khi thuật toán có thể xử lý từng khối và tái sử dụng bộ đệm, nhưng vẫn phải đọc và xử lý mọi phần tử của dữ liệu.
7. Vì phép đo có nhiễu và không đại diện cho mọi kích thước hoặc phân bố dữ liệu; cần lặp, kiểm soát môi trường và đo quanh vùng đổi thứ tự.
8. Không, nếu giới hạn RAM là ràng buộc bắt buộc của hệ thống. Phương án phải thỏa mọi ràng buộc tài nguyên.
9. Hệ số hằng, số hạng bậc thấp, chi phí khởi tạo, kích thước thực tế, phân bố dữ liệu, bộ nhớ và chi phí I/O.

## 15. Ghi nhớ

Ký pháp tiệm cận mô tả xu hướng tăng trưởng khi đầu vào lớn, còn điểm giao chi phí giải thích thuật toán nào có lợi thế trong một miền kích thước cụ thể. Hệ số hằng, số hạng bậc thấp, chi phí khởi tạo và đặc điểm phần cứng có thể khiến thuật toán có bậc tốt hơn chỉ vượt lên sau một ngưỡng rất lớn.

Khi chọn thuật toán, hãy kết hợp chứng minh tính đúng đắn, phân tích thời gian và bộ nhớ, mô hình chi phí chi tiết cùng phép đo thực nghiệm có kiểm soát. Ghi rõ kích thước và phân bố đầu vào, đơn vị đo, ngưỡng chuyển đổi và ràng buộc tài nguyên. Nhờ vậy, quyết định không chỉ phù hợp về mặt tiệm cận mà còn đáp ứng quy mô vận hành thực tế.
