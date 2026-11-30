# Trường hợp tốt nhất, xấu nhất và trung bình

Hai lần chạy cùng một thuật toán trên hai đầu vào có **cùng kích thước** chưa chắc tốn cùng thời gian. Tìm một phần tử ở đầu danh sách có thể chỉ cần một lần so sánh; tìm một phần tử không tồn tại có thể phải xem hết danh sách. Trong sắp xếp, một dãy đã có thứ tự thường dễ xử lý hơn một dãy đảo ngược. Để hiểu và dự đoán chi phí, khoa học máy tính phân biệt **trường hợp tốt nhất**, **trường hợp xấu nhất** và **trường hợp trung bình**.

Ba khái niệm này là một phần của **phân tích chi phí thuật toán**. Chúng cho phép trả lời ba câu hỏi khác nhau: “Thuật toán có thể nhanh đến mức nào?”, “Nó có thể tốn tối đa bao nhiêu trong điều kiện đã nêu?” và “Nếu đầu vào xuất hiện theo một phân phối cụ thể, chi phí kỳ vọng là bao nhiêu?”. Câu trả lời không chỉ phụ thuộc mã nguồn: nó còn phụ thuộc **kích thước đầu vào, cấu trúc dữ liệu, mô hình chi phí và giả định xác suất**.

Trong mô-đun nền tảng khoa học máy tính, bài học nối toán học rời rạc và xác suất với thuật toán, cấu trúc dữ liệu, độ phức tạp, tính đúng chương trình và các quyết định thực tế trên hệ điều hành, mạng, cơ sở dữ liệu. Người học sẽ tính được các đại lượng này, chứng minh các kết quả cơ bản và tránh dùng sai thuật ngữ “trung bình” khi chưa có mô hình phân phối.

## 1. Mục tiêu học tập và câu hỏi cần phân biệt

Sau bài học, người học có thể:

1. Xác định **độ lớn đầu vào** \(n\) và phép toán cơ sở để đo chi phí.
2. Phát biểu chính xác \(T_{\mathrm{best}}(n)\), \(T_{\mathrm{worst}}(n)\), \(T_{\mathrm{avg}}(n)\).
3. Tính số so sánh của tìm kiếm tuyến tính ở ba trường hợp, kể cả khi có tìm thấy và không tìm thấy.
4. Giải thích vì sao **trường hợp trung bình bắt buộc gắn với phân phối đầu vào**.
5. So sánh tìm kiếm nhị phân, sắp xếp chèn, quicksort và bảng băm dưới những điều kiện phù hợp.
6. Phân biệt phân tích **trường hợp trung bình**, **chi phí kỳ vọng của thuật toán ngẫu nhiên** và **chi phí khấu hao**.
7. Dùng kết quả phân tích để chọn thuật toán hoặc cấu trúc dữ liệu cho hệ thống thực, đồng thời hiểu giới hạn khi chuyển Big-O thành độ trễ đo được.

Ba trường hợp không phải ba “chế độ chạy” do người dùng lựa chọn. Chúng là ba phép **tổng hợp chi phí trên những đầu vào hoặc lần thực thi** mà mô hình cho phép.

## 2. Cần định nghĩa chi phí trước khi so sánh

### 2.1. Kích thước đầu vào \(n\)

Trong nhiều bài toán, \(n\) là số phần tử của mảng hoặc danh sách. Nhưng không phải mọi bài toán đều có một biến kích thước duy nhất:

- Với đồ thị: có thể cần cả \(V\) là số đỉnh và \(E\) là số cạnh.
- Với chuỗi: có thể dùng độ dài ký tự, số byte hoặc số mã Unicode, tùy thao tác.
- Với phép tính trên số nguyên rất lớn: độ dài **bit** có thể quan trọng hơn giá trị số.
- Với truy vấn cơ sở dữ liệu: số hàng, độ chọn lọc, số trang đĩa và chỉ mục đều có thể ảnh hưởng.
- Với mạng: số thông điệp, dung lượng dữ liệu, số lượt trao đổi và độ trễ mỗi lượt có thể là các tham số độc lập.

Không thể kết luận “thuật toán này \(O(n)\)” một cách có ý nghĩa nếu chưa biết **n đại diện cho cái gì**.

### 2.2. Chọn mô hình chi phí

Để phân tích thuật toán, thường gán chi phí hằng số cho một phép toán sơ cấp: so sánh hai số nhỏ, gán biến, truy cập một ô mảng hoặc tăng chỉ số. Từ đó, chi phí \(T(x)\) là tổng chi phí các bước khi chạy trên đầu vào cụ thể \(x\).

Ví dụ với tìm kiếm trong một mảng, có thể dùng **số lần so sánh khóa** làm thước đo, vì mỗi lần lặp thực hiện một phép so sánh quan trọng. Đây là mô hình trừu tượng, không phải đơn vị mili giây.

Nếu so sánh chuỗi dài, thao tác so sánh có thể tốn thời gian tỷ lệ với độ dài tiền tố chung. Nếu dữ liệu nằm trên ổ đĩa hoặc được tải qua mạng, việc đọc một phần tử không nhất thiết là \(O(1)\) theo thời gian thực. Khi ấy phải sửa mô hình hoặc bổ sung chi phí I/O.

### 2.3. Phân biệt chi phí thực thi và độ phức tạp tiệm cận

Với một đầu vào \(x\) có kích thước \(n\), ký hiệu \(T_A(x)\) là số phép toán hoặc chi phí theo mô hình của thuật toán A. Các hàm như \(T_{\mathrm{worst}}(n)\) gộp chi phí theo **tất cả đầu vào cùng kích thước**, còn ký hiệu \(O\), \(\Omega\) và \(\Theta\) mô tả **tốc độ tăng của một hàm theo n**.

Ví dụ:
- \(T_{\mathrm{worst}}(n)=3n+5\) là công thức chi phí trong một mô hình cụ thể.
- \(T_{\mathrm{worst}}(n)\in O(n)\) là một **cận trên tiệm cận**.
- \(T_{\mathrm{worst}}(n)\in\Theta(n)\) là một **cận chặt tiệm cận**, tức có cả cận trên và dưới bậc tuyến tính.

Không được dùng “worst case” như từ đồng nghĩa với “Big-O”, hoặc “best case” như từ đồng nghĩa với \(\Omega\). **Trường hợp** xác định cách chọn đầu vào; **ký hiệu tiệm cận** xác định cách chặn hàm chi phí đã chọn.

## 3. Định nghĩa toán học của ba trường hợp

Cho \(X_n\) là tập các đầu vào hợp lệ có kích thước \(n\), giả sử tập này không rỗng và chi phí \(T_A(x)\) đã được định nghĩa. Trước tiên xét thuật toán **tất định**.

### 3.1. Trường hợp tốt nhất (best case)

\[
T_{\mathrm{best}}(n)=\min_{x\in X_n}T_A(x).
\]

Đây là chi phí **nhỏ nhất có thể đạt được** trong những đầu vào hợp lệ kích thước n. Ví dụ, tìm kiếm tuyến tính thấy mục tiêu ngay phần tử đầu tiên.

Trường hợp tốt nhất cho biết **giới hạn thuận lợi**, không bảo đảm rằng đầu vào thực tế thường thuận lợi. Một kết quả best-case \(O(1)\) không đủ để cam kết hệ thống luôn phản hồi nhanh.

### 3.2. Trường hợp xấu nhất (worst case)

\[
T_{\mathrm{worst}}(n)=\max_{x\in X_n}T_A(x).
\]

Đây là chi phí **lớn nhất trong mô hình và miền đầu vào đã nêu**. Ví dụ, khi tìm kiếm tuyến tính không thấy mục tiêu, chương trình có thể phải so sánh với toàn bộ n phần tử.

Trường hợp xấu nhất quan trọng khi cần bảo đảm chi phí cho từng lần gọi, phân bổ tài nguyên, xử lý thời gian thực hoặc giảm nguy cơ đầu vào bất lợi. Tuy nhiên, “xấu nhất” không có nghĩa “lúc nào cũng xảy ra”, cũng không bảo đảm độ trễ mili giây nếu mô hình bỏ qua lịch trình CPU, I/O, bộ nhớ đệm hoặc lỗi môi trường.

### 3.3. Trường hợp trung bình (average case)

Để lấy trung bình có ý nghĩa, cần xác định xác suất \(p_n(x)\) cho từng đầu vào \(x\in X_n\), với:

\[
p_n(x)\geq0,\qquad \sum_{x\in X_n}p_n(x)=1.
\]

Khi đó:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{x\sim p_n}[T_A(x)]
=\sum_{x\in X_n}p_n(x)T_A(x).
\]

Với đầu vào liên tục, công thức tổng được thay bằng tích phân theo phân phối thích hợp. Điều cốt lõi là **phân phối phải được nêu rõ**.

Một giả định thường dùng là mọi đầu vào kích thước n đều có xác suất bằng nhau. Nhưng giả định **đồng đều** không tự nhiên đúng trong mọi ứng dụng. Dữ liệu tìm kiếm thực tế có thể tập trung vào vài khóa phổ biến, gần như đã sắp xếp hoặc chịu tác động cố ý của người dùng.

### 3.4. Quan hệ giữa ba đại lượng

Với thuật toán tất định, mọi chi phí được xác định, phân phối chỉ đặt trọng số trên các đầu vào hợp lệ, ta luôn có:

\[
T_{\mathrm{best}}(n)
\leq T_{\mathrm{avg}}(n)
\leq T_{\mathrm{worst}}(n).
\]

Lý do: mỗi giá trị \(T_A(x)\) nằm giữa min và max, và kỳ vọng là **trung bình có trọng số không âm, tổng trọng số bằng 1**. Hệ quả này không có nghĩa:

\[
T_{\mathrm{avg}}(n)
=\frac{T_{\mathrm{best}}(n)+T_{\mathrm{worst}}(n)}2.
\]

Biểu thức “lấy trung điểm của hai đầu” nhìn đơn giản nhưng thường **sai**. Kỳ vọng phụ thuộc xác suất của từng trường hợp và chi phí của **mọi** đầu vào, không chỉ hai giá trị cực trị.

### 3.5. Một ví dụ nhỏ về trung bình có trọng số

Giả sử một chương trình có ba kiểu đầu vào cùng kích thước, với các chi phí lần lượt 1, 2, 10 phép toán. Nếu ba kiểu có xác suất 0,7; 0,2; 0,1, thì:

\[
T_{\mathrm{avg}}=0{,}7\cdot1+0{,}2\cdot2+0{,}1\cdot10=2{,}1.
\]

Best = 1, worst = 10, nhưng trung bình **không phải** \((1+10)/2=5{,}5\). Thay đổi phân phối đầu vào sẽ thay đổi trung bình, dù best và worst giữ nguyên.

Nếu chi phí có thể rất lớn ở một số trường hợp hiếm, giá trị trung bình cũng không nói hết **độ biến thiên, phân vị 95/99 hoặc nguy cơ độ trễ đột biến**.

## 4. Ví dụ nền tảng: tìm kiếm tuyến tính

Cho mảng \(A\) gồm n phần tử và khóa cần tìm \(x\). **Tìm kiếm tuyến tính (linear search)** duyệt từ trái sang phải cho tới khi thấy x hoặc duyệt hết mảng.

~~~python
def linear_search(a: list[int], target: int) -> int:
    for i, value in enumerate(a):
        if value == target:
            return i
    return -1


assert linear_search([5, 9, 2], 5) == 0
assert linear_search([5, 9, 2], 2) == 2
assert linear_search([5, 9, 2], 7) == -1
~~~

Đặc tả là trả **vị trí xuất hiện đầu tiên** hoặc -1 nếu không tồn tại. Không cần mảng đã sắp xếp. Ta đo chi phí bằng **số phép so sánh value == target**; tạm bỏ qua chi phí khởi tạo vòng lặp và trả kết quả.

### 4.1. Trường hợp tốt nhất

Với \(n\geq1\), nếu phần tử đầu tiên bằng x, thuật toán thực hiện đúng 1 phép so sánh:

\[
C_{\mathrm{best}}(n)=1\in\Theta(1).
\]

Với n=0, vòng lặp không chạy và có 0 so sánh. Khi phân tích tiệm cận, các kết luận thường xét n đủ lớn, nên trường hợp rỗng cần được nhắc riêng nhưng không thay đổi bậc \(\Theta(1)\) của best case cho n≥1.

### 4.2. Trường hợp xấu nhất

Nếu x không có trong mảng hoặc lần xuất hiện đầu tiên nằm ở vị trí cuối, ta thực hiện n phép so sánh:

\[
C_{\mathrm{worst}}(n)=n\in\Theta(n).
\]

Cần phân biệt “không thấy” với “thấy cuối”: cả hai có cùng số so sánh n, nhưng đầu ra lần lượt là -1 và n-1.

### 4.3. Trường hợp trung bình khi chắc chắn tìm thấy

Giả sử \(n\geq1\), x **chắc chắn có trong mảng**, lần xuất hiện đầu tiên ở mỗi vị trí \(0,1,\ldots,n-1\) đều có xác suất \(1/n\). Nếu vị trí đầu tiên là i (đánh số từ 0), chương trình so sánh \(i+1\) lần. Vì vậy:

\[
\begin{aligned}
\mathbb E[C\mid\text{có kết quả}]
 &=\frac1n\sum_{i=0}^{n-1}(i+1)\\
 &=\frac{1+2+\cdots+n}{n}\\
 &=\frac{n+1}{2}
 \in\Theta(n).
\end{aligned}
\]

Giả định **vị trí tìm thấy đầu tiên phân bố đều** là một mô hình cụ thể. Nếu mảng có giá trị trùng nhau hoặc người dùng tìm một số khóa thường xuyên hơn, vị trí đầu tiên có thể không đồng đều. Khi đó không thể dùng công thức này mà không kiểm tra giả định.

### 4.4. Trộn tìm thấy và không tìm thấy

Giả sử xác suất truy vấn tìm thấy là \(q\), với \(0\leq q\leq1\). Khi tìm thấy, vị trí đầu tiên phân bố đều như trên; khi không tìm thấy, thuật toán luôn duyệt n phần tử. Theo **công thức kỳ vọng toàn phần**:

\[
\begin{aligned}
\mathbb E[C]
 &=q\cdot\mathbb E[C\mid\text{tìm thấy}]
 +(1-q)\cdot\mathbb E[C\mid\text{không tìm thấy}]\\
 &=q\frac{n+1}{2}+(1-q)n.
\end{aligned}
\]

Ví dụ n=5, q=0,6: khi tìm thấy, số so sánh trung bình là 3; khi không tìm thấy là 5. Suy ra:

\[
\mathbb E[C]=0{,}6\cdot3+0{,}4\cdot5=3{,}8.
\]

| Điều kiện | Số so sánh |
| --- | ---: |
| Tìm thấy ở chỉ số 0 | 1 |
| Tìm thấy ở chỉ số 1 | 2 |
| Tìm thấy ở chỉ số 2 | 3 |
| Tìm thấy ở chỉ số 3 | 4 |
| Tìm thấy ở chỉ số 4 | 5 |
| Không tìm thấy | 5 |
| Trung bình khi tìm thấy ở vị trí đều | 3 |
| Trung bình với q=0,6 | 3,8 |

Nếu q là hằng số bất kỳ từ 0 đến 1 và vị trí tìm thấy phân bố đều khi thành công, kỳ vọng vẫn thuộc \(\Theta(n)\): nó nằm giữa \((n+1)/2\) và n. Nhưng nếu xác suất tìm thấy đầu mảng gần như bằng 1, phân phối khác có thể dẫn tới chi phí trung bình nhỏ hơn nhiều.

### 4.5. Thực hiện đếm số so sánh trong mã

~~~python
def linear_search_with_count(a: list[int], target: int) -> tuple[int, int]:
    comparisons = 0
    for i, value in enumerate(a):
        comparisons += 1
        if value == target:
            return i, comparisons
    return -1, comparisons


assert linear_search_with_count([8, 3, 9], 8) == (0, 1)
assert linear_search_with_count([8, 3, 9], 9) == (2, 3)
assert linear_search_with_count([8, 3, 9], 7) == (-1, 3)
assert linear_search_with_count([], 7) == (-1, 0)
~~~

Hàm này **không đo thời gian đồng hồ**, mà đo số phép so sánh theo mô hình đã chọn. Đối chiếu kết quả với công thức cho phép kiểm tra một phần lập luận, nhưng chạy vài ví dụ chưa chứng minh công thức với mọi n.

**Bài học quan trọng:** Khi nói “tìm kiếm tuyến tính trung bình mất \(n/2\) phép so sánh”, ta cần diễn đạt chính xác hơn: với **truy vấn chắc chắn thành công và vị trí xuất hiện đầu tiên phân bố đều**, kỳ vọng là \((n+1)/2\). Nếu có truy vấn thất bại hoặc phân phối vị trí khác, kết quả thay đổi.

## 5. Phân phối đầu vào quyết định trường hợp trung bình

Kết quả trung bình không phải một tính chất cố định của thuật toán tách khỏi môi trường sử dụng. Cần trả lời **những đầu vào nào có thể xuất hiện** và **chúng xuất hiện với xác suất bao nhiêu**.

### 5.1. Trường hợp trung bình có thể thay đổi bậc tăng

Xét tìm kiếm tuyến tính trên n phần tử, giả sử truy vấn luôn thành công. Nếu vị trí xuất hiện đầu tiên \(J\) được đánh số từ 1, số so sánh là C=J.

- **Phân phối đều:** \(P(J=j)=1/n\), khi đó \(\mathbb E[C]=(n+1)/2=\Theta(n)\).
- **90% tìm thấy ngay đầu, 10% ở cuối:** \(\mathbb E[C]=0{,}9\cdot1+0{,}1\cdot n=\Theta(n)\) khi n tăng, dù với n vừa phải hệ thống có thể rất nhanh.
- **Với n≥2, xác suất \(1-1/n\) ở đầu, \(1/n\) ở cuối:** \(\mathbb E[C]=(1-1/n)\cdot1+(1/n)\cdot n=2-1/n=\Theta(1)\).

Ba mô hình này dùng **cùng thuật toán** và cùng n nhưng có bậc kỳ vọng khác nhau. Không có mâu thuẫn: các **phân phối giả định khác nhau và có thể phụ thuộc n**.

Lưu ý mô hình cuối là một ví dụ toán học nhằm minh họa sự phụ thuộc vào phân phối; nó không phải mặc định hợp lý cho ứng dụng thật. Nếu doanh nghiệp nói “90% tra cứu trúng phần tử đầu”, vẫn còn 10% có thể phải duyệt n phần tử; theo n tăng, kỳ vọng vẫn bậc tuyến tính.

### 5.2. Các xác suất có điều kiện phải tách riêng

Giả sử hệ thống tra cứu ID:

- \(q=P(\text{ID tồn tại})\).
- \(P(J=j\mid\text{ID tồn tại})=p_j\), với \(j=1,\ldots,n\).
- Nếu không tồn tại, tra cứu tuyến tính mất n so sánh.

Khi đó công thức đúng hơn là:

\[
\mathbb E[C]
=q\sum_{j=1}^n j\,p_j+(1-q)n.
\]

Chỉ khi \(p_j=1/n\) mới thu được biểu thức \(\frac{q(n+1)}2+(1-q)n\).

Nếu một ID có thể xuất hiện nhiều lần, \(J\) phải là vị trí **lần xuất hiện đầu tiên** vì code dừng tại đó. Việc lấy “vị trí của một lần xuất hiện ngẫu nhiên” thay cho “lần xuất hiện đầu tiên” có thể làm sai kỳ vọng.

### 5.3. Một trung bình không nói hết rủi ro

Hai thuật toán có thể có cùng kỳ vọng nhưng phân bố độ trễ khác nhau. Ví dụ:

- A luôn tốn 20 đơn vị.
- B tốn 1 đơn vị với xác suất 0,9 và 191 đơn vị với xác suất 0,1.

Cả hai đều có kỳ vọng 20, vì \(0{,}9\cdot1+0{,}1\cdot191=20\). Nhưng B có thể gây trễ nghiêm trọng trong một số lượt. Với ứng dụng tương tác, giao dịch quan trọng hoặc tác vụ thời gian thực, cần nhìn thêm **xác suất vượt ngưỡng**, phân vị (p95/p99), giới hạn tối đa, mức tải và khả năng phục hồi.

Giá trị **trung vị** là mức mà ít nhất một nửa xác suất ở mỗi phía theo quy ước; nó không nhất thiết bằng kỳ vọng. Trong ví dụ B, trung vị là 1 còn kỳ vọng là 20.

### 5.4. Số liệu sản xuất khác giả định trên giấy

Từ dữ liệu log, ta có thể ước lượng xác suất truy vấn thành công, phân phối vị trí tìm thấy và độ trễ thực tế. Nhưng log không tự bảo đảm dữ liệu đại diện cho ngày mai: hành vi người dùng thay đổi, cache làm tập truy vấn nóng khác tập truy vấn lạnh, dữ liệu tăng trưởng và kẻ tấn công có thể cố ý tạo đầu vào bất lợi.

Cần phân biệt:

1. **Trung bình lý thuyết:** kỳ vọng dưới mô hình xác suất được phát biểu.
2. **Trung bình thực nghiệm:** tổng chi phí quan sát chia số lượt được quan sát.
3. **Cam kết cho mọi đầu vào:** cận worst-case dưới các giả định mô hình.

Ba số liệu có thể hỗ trợ nhau, nhưng không thay thế lẫn nhau.

## 6. Tìm kiếm nhị phân: ba trường hợp trong một thuật toán khác

Trên **mảng được sắp xếp tăng dần** và hỗ trợ truy cập ngẫu nhiên, tìm kiếm nhị phân có thể loại một nửa khoảng ứng viên sau mỗi bước. Với phiên bản **tìm một vị trí bất kỳ bằng khóa** (không nhất thiết là vị trí đầu tiên khi trùng lặp):

~~~python
def binary_search(a: list[int], target: int) -> int:
    lo = 0
    hi = len(a) - 1

    while lo <= hi:
        mid = lo + (hi - lo) // 2

        if a[mid] == target:
            return mid
        if a[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1

    return -1


assert binary_search([1, 3, 5, 7, 9, 11, 13], 7) == 3
assert binary_search([1, 3, 5, 7, 9, 11, 13], 4) == -1
~~~

Ta đếm **số vị trí mid được kiểm tra**, không phải số biểu thức so sánh Python: một vòng lặp có thể thực hiện cả phép so sánh bằng và phép so sánh nhỏ hơn.

### 6.1. Trường hợp tốt nhất: kiểm tra lần đầu là trúng

Với \(n\geq1\), nếu target bằng phần tử tại mid đầu tiên, thuật toán trả sau **một lượt kiểm tra**:

\[
C_{\mathrm{best}}(n)=1\in\Theta(1).
\]

Với dãy có 7 số trên, target=7 là best case. Điều này chỉ áp dụng cho phiên bản **được phép trả ngay khi bằng**. Một thuật toán tìm **vị trí đầu tiên có phần tử không nhỏ hơn x (lower bound)** thường tiếp tục thu hẹp khoảng kể cả khi tìm thấy giá trị bằng x; không được sao chép công thức best-case của phiên bản này sang thuật toán khác.

### 6.2. Trường hợp xấu nhất: số lượt kiểm tra tăng theo logarit

Mỗi lần không trúng, khoảng cần tìm giảm gần một nửa. Sau k lần chia, kích thước còn cỡ \(n/2^k\); để còn nhiều nhất một ứng viên, cần k ở bậc \(\log_2 n\).

Với n≥1, số lượt trong trường hợp xấu nhất của phiên bản trên có thể chặn bằng một số bậc \(\lfloor\log_2 n\rfloor+1\). Do đó:

\[
C_{\mathrm{worst}}(n)\in\Theta(\log(n+1)).
\]

Ta dùng \(\log(n+1)\) để diễn đạt gọn cả biên n=0 trong các công thức tiệm cận; với dãy rỗng code không thực hiện lượt kiểm tra nào. Những công thức chính xác phụ thuộc quy ước đếm thao tác và cách lấy mid, nhưng bậc logarit là điểm quan trọng.

### 6.3. Trường hợp trung bình dưới mô hình vị trí đều

Xét mảng n=7 gồm bảy khóa phân biệt đã sắp xếp; giả sử mọi khóa được chọn làm target với xác suất \(1/7\). Cây quyết định của phiên bản trên có dạng:

~~~text
                  vị trí 3       (kiểm tra thứ 1)
                 /         \
         vị trí 1            vị trí 5    (thứ 2)
          /     \             /    \
       vị trí 0 vị trí 2   vị trí 4 vị trí 6 (thứ 3)
~~~

Có một khóa tìm thấy sau 1 lượt, hai khóa sau 2 lượt và bốn khóa sau 3 lượt:

\[
\mathbb E[C\mid n=7,\text{thành công, đồng đều}]
=\frac{1\cdot1+2\cdot2+4\cdot3}{7}
=\frac{17}{7}\approx2{,}43.
\]

Với các kích thước lớn và phân phối **đều trên vị trí khóa thành công**, độ sâu trung bình của cây tìm kiếm nhị phân cũng thuộc \(\Theta(\log n)\). Nhưng nếu người dùng phần lớn tìm đúng khóa giữa đầu tiên, kỳ vọng có thể thấp hơn nhiều. Nếu truy vấn thất bại, cần mô hình hóa các **khoảng giữa các khóa** và xác suất rơi vào từng khoảng.

**Điểm then chốt:** Tìm kiếm nhị phân thường có cả worst-case và average-case logarit theo mô hình quen thuộc, nhưng điều này cần **mảng đã sắp xếp và chi phí truy cập ngẫu nhiên phù hợp**. Trên danh sách liên kết, đi tới “phần tử giữa” có thể đòi hỏi nhiều bước di chuyển; thời gian thực tế không còn tương đương với tìm kiếm trên mảng.

## 7. Sắp xếp chèn: đầu vào đã sắp xếp và số nghịch thế

**Sắp xếp chèn (insertion sort)** duy trì đoạn đầu của mảng đã có thứ tự. Mỗi lần lấy một phần tử mới, thuật toán dịch những phần tử lớn hơn nó sang phải để tạo vị trí chèn.

~~~python
def insertion_sort(a: list[int]) -> list[int]:
    result = a.copy()

    for i in range(1, len(result)):
        key = result[i]
        j = i - 1

        while j >= 0 and result[j] > key:
            result[j + 1] = result[j]
            j -= 1

        result[j + 1] = key

    return result


assert insertion_sort([5, 2, 4, 1]) == [1, 2, 4, 5]
assert insertion_sort([1, 2, 3]) == [1, 2, 3]
~~~

Bản trên tạo một **bản sao** của mảng đầu vào để không sửa mảng của bên gọi. Nếu sắp xếp **ngay trên mảng đầu vào**, phần bộ nhớ phụ phục vụ thuật toán chèn có thể là \(O(1)\). Vì có thao tác copy, **hàm Python này** dùng \(O(n)\) bộ nhớ bổ sung cho bản sao, dù phần lõi sắp xếp là chèn tại chỗ. Phân biệt thuật toán lõi với lựa chọn giao diện hàm giúp tránh kết luận sai về bộ nhớ.

### 7.1. Trường hợp tốt nhất: mảng đã tăng dần

Nếu mỗi phần tử mới đều không nhỏ hơn phần tử trước, điều kiện bên trong **result[j] > key** sai ngay lần đầu kiểm tra. Mỗi lượt ngoài chỉ cần một so sánh khóa và không có phép dịch phần tử:

\[
C_{\mathrm{best}}(n)=n-1\in\Theta(n)\quad (n\geq1).
\]

Vòng lặp ngoài vẫn duyệt gần n lần, nên best-case không phải \(\Theta(1)\). Với n=0 hoặc n=1, không có lần so sánh khóa nào.

### 7.2. Trường hợp xấu nhất: mảng giảm dần

Nếu mảng gồm các khóa phân biệt và sắp xếp giảm nghiêm ngặt, ở lượt ngoài thứ i (i từ 1 đến n-1), phần tử mới nhỏ hơn cả i phần tử trước. Nó bị dịch qua toàn bộ i phần tử:

\[
\begin{aligned}
\text{số lần dịch}
 &=1+2+\cdots+(n-1)\\
 &=\frac{n(n-1)}2
 \in\Theta(n^2).
\end{aligned}
\]

Số so sánh khóa cũng là \(\frac{n(n-1)}2\) trong bản vòng lặp đã nêu, nếu chỉ đếm các lần đánh giá điều kiện **result[j] > key** và không tính phép kiểm tra j≥0.

### 7.3. Trường hợp trung bình từ nghịch thế

Với mảng gồm n khóa **phân biệt** và phân phối đều trên tất cả \(n!\) hoán vị, xét **nghịch thế (inversion)** là một cặp chỉ số \(i<j\) nhưng \(a_i>a_j\).

Với mỗi cặp hai giá trị phân biệt, trong hoán vị ngẫu nhiên đều, xác suất chúng xuất hiện theo thứ tự đảo là \(1/2\). Có \(\binom n2=n(n-1)/2\) cặp, nên bằng **tính tuyến tính của kỳ vọng**:

\[
\mathbb E[\text{inversions}]
=\binom n2\cdot\frac12
=\frac{n(n-1)}4.
\]

Mỗi lần dịch phần tử lớn hơn key trong insertion sort loại bỏ đúng một nghịch thế của các phần tử đã xét. Vì thế **số lần dịch** bằng số nghịch thế ban đầu, và:

\[
\mathbb E[\text{số lần dịch}]
=\frac{n(n-1)}4\in\Theta(n^2).
\]

Trong bản vòng lặp, số so sánh khóa khác số dịch nhiều nhất n-1, vì mỗi lần chèn có thể có thêm một phép so sánh cuối cùng không dẫn tới dịch. Do đó số so sánh trung bình cũng thuộc \(\Theta(n^2)\).

| Đầu vào / giả định | Số so sánh/dịch chủ đạo | Bậc thời gian |
| --- | --- | --- |
| Đã sắp xếp tăng dần | Không dịch; khoảng n so sánh | \(\Theta(n)\) |
| Giảm dần, khóa phân biệt | \(n(n-1)/2\) dịch | \(\Theta(n^2)\) |
| Hoán vị đều, khóa phân biệt | Kỳ vọng \(n(n-1)/4\) dịch | \(\Theta(n^2)\) |

Nếu dữ liệu **gần như sắp xếp**, số nghịch thế nhỏ thì insertion sort có thể rất hiệu quả dù worst-case là bậc hai. Nhưng nếu phân phối đầu vào không phải hoán vị đều, ta không được khẳng định công thức trung bình \(\frac{n(n-1)}4\) vẫn đúng.

### 7.4. Đo số so sánh và phép dịch

~~~python
def insertion_sort_with_counts(a: list[int]) -> tuple[list[int], int, int]:
    b = a.copy()
    comparisons = 0
    shifts = 0

    for i in range(1, len(b)):
        key = b[i]
        j = i - 1

        while j >= 0:
            comparisons += 1  # So sánh b[j] với key.
            if b[j] <= key:
                break
            b[j + 1] = b[j]
            shifts += 1
            j -= 1

        b[j + 1] = key

    return b, comparisons, shifts


assert insertion_sort_with_counts([1, 2, 3])[1:] == (2, 0)
assert insertion_sort_with_counts([3, 2, 1])[1:] == (3, 3)
~~~

Đoạn mã đếm một phép so sánh **khóa–khóa** cho mỗi lần thực sự kiểm tra b[j] với key, không tính điều kiện j≥0. Điều này làm các công thức của phần phân tích và phép đo trong chương trình có cùng ý nghĩa.

## 8. Quicksort: xấu nhất bậc hai, kỳ vọng thường bậc n log n

**Quicksort** chọn một phần tử làm **pivot**, phân hoạch mảng thành các phần tử nhỏ hơn/lớn hơn theo quy tắc đã chọn, rồi sắp xếp đệ quy các phần. Với các khóa phân biệt và phép phân hoạch tuyến tính, một lần phân hoạch n phần tử thường cần \(\Theta(n)\) phép toán.

Giả sử pivot có hạng k trong n khóa (có k khóa nhỏ hơn pivot). Khi đó hai bài toán con có kích thước k và n-k-1. Công thức truy hồi theo số so sánh chủ đạo:

\[
C(n)=C(k)+C(n-k-1)+(n-1).
\]

Giá trị k quyết định trường hợp tốt, xấu và trung bình.

### 8.1. Phân hoạch lệch hoàn toàn: trường hợp xấu nhất

Nếu pivot luôn là phần tử nhỏ nhất hoặc lớn nhất, các phần con có kích thước 0 và n-1:

\[
C_{\mathrm{worst}}(n)
=C_{\mathrm{worst}}(n-1)+(n-1).
\]

Suy ra:

\[
C_{\mathrm{worst}}(n)
=\sum_{i=1}^{n-1}i
=\frac{n(n-1)}2
\in\Theta(n^2).
\]

Ví dụ, một quicksort luôn chọn phần tử **cuối cùng** làm pivot có thể bị phân hoạch lệch khi đầu vào đã tăng dần hoặc giảm dần, tùy cách phân hoạch. Đây là lý do chọn pivot không nên là một chi tiết bị bỏ qua trong phân tích.

### 8.2. Phân hoạch cân bằng: trường hợp rất thuận lợi

Nếu ở mỗi mức hai phần con có kích thước gần bằng nhau:

\[
C(n)\approx2C(n/2)+\Theta(n).
\]

Có khoảng \(\log_2 n\) mức, mỗi mức xử lý tổng số phần tử bậc n, nên chi phí \(\Theta(n\log n)\). Với quicksort so sánh thông thường trên các khóa phân biệt và cách phân hoạch tuyến tính, đây cũng là **bậc tốt nhất điển hình cho quy trình quicksort kiểu này**; không phải \(\Theta(n)\) chỉ vì pivot được chọn tốt.

### 8.3. Kỳ vọng dưới giả định pivot ngẫu nhiên

Nếu ở mỗi lời gọi đệ quy, pivot được chọn **đều trên các phần tử hiện có**, độc lập theo cách tương thích với phân tích, thì với n khóa phân biệt, số so sánh kỳ vọng của quicksort cổ điển là:

\[
\mathbb E[C(n)]
=2(n+1)H_n-4n
\in\Theta(n\log n),
\]

với \(H_n=\sum_{i=1}^n\frac1i\) là số điều hòa và \(H_n\in\Theta(\log n)\).

Điểm tinh tế: công thức kỳ vọng này có thể được chứng minh **với bất kỳ tập n khóa phân biệt cố định**, khi tính trung bình trên **các lựa chọn pivot ngẫu nhiên**, chứ không bắt buộc các đầu vào của người dùng phân bố đều.

Tuy vậy, trong một chuỗi lựa chọn pivot cực kỳ bất lợi, thuật toán ngẫu nhiên vẫn có thể thực hiện \(\Theta(n^2)\) phép so sánh. **Kỳ vọng tốt không đồng nghĩa có cận worst-case tốt cho mọi lần chạy.**

### 8.4. Cần nói rõ biến thể của quicksort

Khi có nhiều khóa trùng nhau, lựa chọn phân hoạch hai nhánh hoặc ba nhánh có thể ảnh hưởng mạnh đến số bước. Bộ nhớ stack cũng phụ thuộc độ cân bằng: một bản đệ quy ngây thơ có thể dùng \(O(n)\) độ sâu stack khi phân hoạch lệch, trong khi phân hoạch cân bằng dùng \(O(\log n)\) mức. Một số bản triển khai dùng xử lý nhánh nhỏ trước hoặc lược bỏ đệ quy đuôi để giảm stack trong trường hợp xấu.

Không nên áp các phân tích chính xác của quicksort **khóa phân biệt, pivot đều** lên một bản code xử lý khóa trùng khác biệt mà chưa kiểm tra.

## 9. Bảng băm: kỳ vọng gần hằng số không phải bảo đảm tuyệt đối

**Bảng băm (hash table)** dùng hàm băm để ánh xạ khóa tới vị trí lưu trữ, nhờ đó thao tác tìm kiếm, chèn và xóa thường rất nhanh. Một lời giới thiệu phổ biến là “tra cứu trong bảng băm có thời gian \(O(1)\)”. Phát biểu này thiếu điều kiện nếu không nói rõ **trường hợp nào** và **giả định nào về hàm băm, tải của bảng và cách giải quyết va chạm**.

### 9.1. Mô hình dùng danh sách liên kết tại mỗi bucket

Giả sử bảng có m bucket, chứa n khóa; các khóa cùng bucket được lưu trong một chuỗi. Đặt:

\[
\alpha=\frac{n}{m}
\]

là **hệ số tải (load factor)**. Nếu hàm băm phân bố khóa gần đều và truy vấn tuân theo mô hình xác suất thích hợp, độ dài bucket trung bình khoảng \(\alpha\). Khi \(\alpha=O(1)\), chi phí kỳ vọng để kiểm tra khóa thường là \(O(1)\), chưa kể chi phí tính hash và so sánh khóa.

Một số giả định quan trọng:

- Hàm băm phải phân phối khóa đủ đồng đều đối với tập khóa đang sử dụng.
- Bảng phải được mở rộng hoặc quản lý tải để \(\alpha\) không tăng không kiểm soát.
- Chi phí tính hash và so sánh khóa cần được tính; với chuỗi dài, chúng có thể không là hằng số theo độ dài khóa.
- Loại thao tác (tìm thành công, tìm thất bại, chèn, xóa) và chính sách xử lý va chạm ảnh hưởng công thức kỳ vọng.

### 9.2. Trường hợp xấu nhất do va chạm

Nếu tất cả n khóa vào cùng một bucket và bucket là danh sách tuyến tính, tìm kiếm một khóa nằm cuối hoặc không có trong bucket có thể cần n so sánh:

\[
T_{\mathrm{worst}}(n)\in\Theta(n)
\]

cho cách xử lý va chạm đã nêu. Với một số triển khai dùng cấu trúc khác tại bucket hoặc có cách bảo vệ trước tấn công va chạm, cận worst-case có thể khác; không được gán một kết luận cho mọi hash table.

Bảng băm là ví dụ điển hình của khoảng cách giữa **kỳ vọng thực tế tốt** và **chi phí xấu nhất trong điều kiện bất lợi**. Khi nhận khóa từ nguồn không đáng tin, kẻ tấn công có thể tìm cách gây va chạm để làm tăng thời gian xử lý. Chọn cơ chế hash, seed, giới hạn yêu cầu và thiết kế chống suy giảm hiệu năng phù hợp có thể cần thiết.

### 9.3. “Best”, “worst” và “average” của tra cứu

| Trường hợp | Điều kiện minh họa | Chi phí trong mô hình bucket dạng danh sách |
| --- | --- | --- |
| Tốt nhất | Bucket rỗng hoặc khóa ở đầu bucket | \(\Theta(1)\) |
| Xấu nhất | Bucket chứa n khóa, cần xem toàn bộ | \(\Theta(n)\) |
| Trung bình/kỳ vọng | Phân phối hash phù hợp, tải \(\alpha=O(1)\) | \(O(1)\) kỳ vọng, với giả định chi phí khóa hằng số |

Khi thiết kế hệ thống, còn phải xét tài nguyên phụ: để giữ \(\alpha\) nhỏ, bảng cần **bộ nhớ dành cho các bucket**. Đánh đổi giữa RAM và thời gian tra cứu là một phần quan trọng của phân tích chi phí.

## 10. Trung bình trên đầu vào và kỳ vọng do ngẫu nhiên nội bộ

Một thuật toán **tất định** có kết quả và vết thực thi cố định khi đầu vào và môi trường được cố định. Khi tính trung bình, biến ngẫu nhiên đến từ **đầu vào** theo phân phối \(D_n\):

\[
T_{\mathrm{avg}}(n)=\mathbb E_{x\sim D_n}[T_A(x)].
\]

Nhưng thuật toán **ngẫu nhiên (randomized algorithm)** sử dụng các lựa chọn ngẫu nhiên ngay trong quá trình chạy, ví dụ chọn pivot ngẫu nhiên. Khi đó, dù đầu vào x được giữ cố định, số bước vẫn là một biến ngẫu nhiên phụ thuộc lựa chọn \(R\):

\[
\mathbb E_R[T_A(x,R)].
\]

Đây là **thời gian chạy kỳ vọng trên ngẫu nhiên nội bộ**. Nó khác với việc nói người dùng đưa vào các mảng theo phân phối đều.

### 10.1. Hai mức lấy kỳ vọng

Có thể cùng lúc xét đầu vào ngẫu nhiên và lựa chọn nội bộ ngẫu nhiên:

\[
\mathbb E_{x\sim D_n,R}[T_A(x,R)].
\]

Một bảo đảm mạnh và hữu ích hơn cho thuật toán ngẫu nhiên là:

\[
\max_{x\in X_n}\mathbb E_R[T_A(x,R)]
\in O(n\log n).
\]

Phát biểu này có nghĩa: **với mọi đầu vào hợp lệ kích thước n**, số bước kỳ vọng trên lựa chọn ngẫu nhiên của thuật toán bị chặn bởi bậc \(n\log n\). Nó không có nghĩa rằng mọi lần chạy cụ thể đều đạt cận ấy.

Ngược lại, cận worst-case trên cả đầu vào và chuỗi lựa chọn:

\[
\max_{x\in X_n,\ r\in\mathcal R}T_A(x,r)
\]

có thể cao hơn nhiều. Ví dụ randomized quicksort có kỳ vọng \(O(n\log n)\) với mọi bộ n khóa phân biệt cố định nhưng vẫn có một số chuỗi pivot khiến số so sánh đạt \(\Theta(n^2)\).

### 10.2. Thuật toán ngẫu nhiên không nhất thiết trả kết quả ngẫu nhiên

Một thuật toán có thể dùng ngẫu nhiên để quyết định **cách tìm**, nhưng vẫn luôn trả **kết quả đúng** nếu kết thúc; chi phí mới là ngẫu nhiên. Đây là tinh thần của các thuật toán **Las Vegas**. Randomized quicksort là một ví dụ về kết quả sắp xếp luôn đúng theo mô hình các phép toán được định nghĩa, còn số so sánh thay đổi theo lựa chọn pivot.

Một kiểu khác, thường được gọi là **Monte Carlo**, có thời gian chạy được giới hạn theo thiết kế nhưng có thể chấp nhận một xác suất sai theo một cơ chế kiểm chứng cụ thể. Việc thuật toán thuộc kiểu nào tùy bài toán và bản triển khai; không được kết luận “có random nghĩa là kết quả thiếu chính xác”.

### 10.3. Kỳ vọng nhỏ có đảm bảo không gặp ca rất chậm?

Không. **Kỳ vọng** là giá trị trung bình của phân phối chi phí, không phải cận trên cho mọi mẫu. Một bất đẳng thức tổng quát cho biến chi phí không âm X là **Markov**:

\[
P(X\geq a)\leq\frac{\mathbb E[X]}{a},\qquad a>0.
\]

Nó cho một cận xác suất đơn giản nhưng có thể khá lỏng. Nếu cần đảm bảo “không quá 100 ms trong 99,9% yêu cầu”, phải xem xét phân phối, phân vị, số đo thực nghiệm và, khi cần, các cận xác suất đuôi riêng cho thuật toán và môi trường.

Trong môi trường có đối thủ, nguồn ngẫu nhiên yếu hoặc dễ đoán có thể làm suy yếu lợi ích chống đầu vào bất lợi của một số thiết kế. Cần đánh giá thuật toán cùng mô hình đe dọa, không chỉ kỳ vọng trong điều kiện lý tưởng.

## 11. Chi phí khấu hao không phải trường hợp trung bình

**Phân tích khấu hao (amortized analysis)** phân tích **một dãy thao tác**, rồi phân bổ các thao tác đắt tiền hiếm gặp lên nhiều thao tác rẻ. Nó **không yêu cầu** giả định rằng đầu vào hoặc thao tác được lấy ngẫu nhiên theo một phân phối.

Ba cách phân tích cần tách biệt:

| Cách phân tích | Tính trung bình trên cái gì? | Có cần giả định xác suất? |
| --- | --- | --- |
| Best/worst-case của một thao tác | Min/max trên đầu vào hợp lệ | Không |
| Average-case | Các đầu vào theo phân phối đã chọn | Có |
| Amortized | Chi phí của **cả dãy** thao tác, chia hoặc tính cho mỗi thao tác | Không nhất thiết |

### 11.1. Ví dụ: mảng động tự mở rộng

Giả sử một mảng động bắt đầu với sức chứa (capacity) bằng 1. Mỗi lần thêm phần tử:

- Nếu còn chỗ: ghi một phần tử mới, chi phí 1.
- Nếu hết chỗ: cấp vùng mới có sức chứa **gấp đôi**, sao chép các phần tử cũ, rồi ghi phần tử mới.

Một lần thêm đúng lúc đầy có thể phải sao chép \(k\) phần tử, nên **worst-case của một thao tác append** là \(\Theta(k)\), với k là số phần tử hiện có. Nhưng khi thực hiện n lần thêm từ mảng rỗng, số lần sao chép tổng cộng bị chặn bởi tổng cấp số nhân:

\[
1+2+4+\cdots+2^j<2n
\]

với các lần mở rộng đã xảy ra trong n thao tác, theo mô hình nhân đôi sức chứa. Chi phí ghi n phần tử mới là n. Vì vậy tổng chi phí cho n lần append:

\[
T_{\mathrm{sequence}}(n)<3n+O(1)\in O(n).
\]

Chi phí **khấu hao mỗi append** là \(O(1)\), dù một lần append riêng lẻ có thể tốn \(\Theta(n)\).

Kết luận không dựa vào giả định “mỗi lần append có xác suất như nhau” hoặc “input ngẫu nhiên”. Nó dựa vào một tính chất **deterministic** của lịch mở rộng sức chứa.

### 11.2. Ba phương pháp quen thuộc

1. **Aggregate method (phân tích tổng):** Chặn trực tiếp tổng chi phí của n thao tác rồi chia n.
2. **Accounting method (phương pháp kế toán):** Tính thêm “tín dụng” ở thao tác rẻ để trả cho thao tác đắt trong tương lai.
3. **Potential method (phương pháp thế năng):** Gắn với trạng thái cấu trúc dữ liệu một hàm thế năng không âm và phân tích chênh lệch thế năng qua mỗi thao tác.

Trong phương pháp thế năng, chi phí khấu hao của thao tác i có thể được định nghĩa:

\[
\widehat c_i
=c_i+\Phi(D_i)-\Phi(D_{i-1}),
\]

với \(c_i\) là chi phí thực, \(D_i\) là trạng thái cấu trúc sau thao tác, \(\Phi\) là hàm thế năng. Khi cộng qua n thao tác, các hạng thế năng triệt tiêu theo kiểu lồng nhau:

\[
\sum_{i=1}^{n}\widehat c_i
=\sum_{i=1}^{n}c_i+\Phi(D_n)-\Phi(D_0).
\]

Nếu \(\Phi(D_0)=0\) và \(\Phi(D_n)\geq0\), tổng chi phí thực không vượt tổng chi phí khấu hao. Phương pháp này tạo bảo đảm cho **cả dãy thao tác**, không phải xác suất của một thao tác ngẫu nhiên.

### 11.3. Ý nghĩa trong triển khai

Một append có chi phí khấu hao \(O(1)\) vẫn có thể gây **độ trễ đột biến** lúc mở rộng. Nếu hệ thống cần thời hạn chặt cho **từng thao tác**, cận khấu hao không đủ; có thể phải dùng cấp phát trước, tăng dần theo từng bước, giới hạn kích thước hoặc cấu trúc có cận worst-case phù hợp.

Đây là một khác biệt rất thực tế: hệ thống xử lý dữ liệu thông thường có thể ưu tiên thông lượng trung bình, còn hệ thống điều khiển thời gian thực quan tâm nhiều đến mỗi lần chậm bất thường.

## 12. Chi phí bộ nhớ cũng có best, worst và average case

Phân tích trường hợp không chỉ áp dụng cho thời gian. Ta có thể định nghĩa \(S_A(x)\) là số byte hoặc ô nhớ phụ tối đa mà thuật toán sử dụng khi chạy trên đầu vào x, rồi lấy min/max hoặc kỳ vọng theo phân phối:

\[
S_{\mathrm{best}}(n)=\min_{x\in X_n}S_A(x),\quad
S_{\mathrm{worst}}(n)=\max_{x\in X_n}S_A(x).
\]

Khi có phân phối \(p_n\):

\[
S_{\mathrm{avg}}(n)=\mathbb E_{x\sim p_n}[S_A(x)].
\]

Ở đây \(S_A(x)\) là **đỉnh bộ nhớ phụ của một lần chạy**, nên \(\mathbb E[\max_t S_t]\) không giống \(\max_t\mathbb E[S_t]\) nói chung. Phải xác định đang phân tích bộ nhớ **đỉnh**, bộ nhớ **tại một thời điểm** hay **tổng số cấp phát**.

### 12.1. Ví dụ đệ quy quicksort

Nếu quicksort đệ quy trên cả hai nhánh một cách ngây thơ:

- Khi phân hoạch cân bằng, độ sâu call stack là \(O(\log n)\).
- Khi phân hoạch rất lệch, độ sâu có thể đạt \(O(n)\).
- Với pivot ngẫu nhiên trong mô hình thích hợp, độ sâu stack kỳ vọng thường có bậc logarit, nhưng vẫn có thể gặp những lần rất sâu.

Nếu bản quicksort tạo **mảng con mới ở mỗi bước**, lượng bộ nhớ thực có thể lớn hơn chỉ tính stack. Cần đọc đúng bản hiện thực thay vì lấy cận bộ nhớ của quicksort **in-place** áp lên code tạo nhiều bản sao.

### 12.2. Tách input, output và auxiliary memory

Trong một hàm sắp xếp:

- Mảng đầu vào n phần tử chiếm \(\Theta(n)\) ô nhớ.
- Nếu hàm tạo một mảng kết quả mới, kết quả đó cũng chiếm \(\Theta(n)\).
- Bộ nhớ phụ cho biến đếm, bộ đệm hoặc stack có thể được tính riêng theo quy ước.

Một chương trình có **auxiliary space \(O(1)\)** không có nghĩa tổng bộ nhớ tiến trình là hằng số. Khi so sánh hai thuật toán, phải dùng **cùng quy ước tính bộ nhớ**.

### 12.3. Đổi tài nguyên lấy hiệu năng

Bảng băm thường dùng thêm bộ nhớ để hỗ trợ tra cứu nhanh; thuật toán đệ quy có thể dễ đọc nhưng sử dụng stack; lưu kết quả trung gian (memoization) dùng bộ nhớ để tránh tính lại. Độ phức tạp thời gian và bộ nhớ là hai chiều độc lập, không được mặc định tối ưu một chiều sẽ tối ưu chiều còn lại.

Trong hệ thống thực, cache, phân trang, garbage collection, cấp phát và thu hồi bộ nhớ có thể khiến thời gian chạy biến thiên mạnh. Vì vậy mô hình chi phí số phép toán cần được bổ sung bằng phép đo khi đưa ra quyết định vận hành.

## 13. Bảng tổng hợp các ví dụ, với đúng giả định

| Thuật toán / thao tác | Best-case | Worst-case | Average-case / kỳ vọng có điều kiện |
| --- | --- | --- | --- |
| Tìm kiếm tuyến tính trong mảng n≥1 | \(\Theta(1)\) | \(\Theta(n)\) | \(\Theta(n)\) nếu vị trí thành công phân bố đều; công thức đổi theo q |
| Tìm kiếm nhị phân, trả bất kỳ khóa khớp | \(\Theta(1)\) | \(\Theta(\log n)\) | \(\Theta(\log n)\) khi chọn đều một khóa trong n khóa phân biệt |
| Sắp xếp chèn | \(\Theta(n)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) nếu các hoán vị khóa phân biệt đồng đều |
| Quicksort cổ điển, phân hoạch tuyến tính | \(\Theta(n\log n)\) với phân hoạch cân bằng | \(\Theta(n^2)\) | \(\Theta(n\log n)\) với pivot đều hoặc giả định thích hợp về hoán vị |
| Hash table bucket tuyến tính | \(\Theta(1)\) | \(\Theta(n)\) | \(O(1)\) kỳ vọng nếu hash phân bố tốt, tải được giới hạn, chi phí khóa hằng số |
| Append vào mảng động nhân đôi | \(O(1)\) cho lượt không mở rộng | \(\Theta(n)\) cho lượt phải sao chép n phần tử | **Khấu hao** \(O(1)\) mỗi append trên dãy thao tác, không phải average-case |

Bảng là công cụ định hướng, không thay thế hợp đồng kỹ thuật. Với n=0 hoặc n=1, một số thao tác có chi phí 0; các ký hiệu tiệm cận được hiểu khi n lớn. Một biến thể thuật toán khác có thể có best-case hoặc chi phí bộ nhớ khác.

**Quan trọng:** Không được suy rằng “best-case \(O(1)\)” cho tìm kiếm tuyến tính có nghĩa mảng lớn không cần chỉ mục; cũng không được suy rằng “hash trung bình \(O(1)\)” bảo đảm truy vấn sẽ luôn nhanh, hoặc “quicksort trung bình \(O(n\log n)\)” bảo đảm mọi lựa chọn pivot đều cân bằng.

## 14. Đưa ba trường hợp vào quyết định thiết kế hệ thống

### 14.1. Tra cứu danh sách người dùng

Giả sử một dịch vụ cần tìm mã người dùng trong danh sách có n bản ghi:

- Nếu dữ liệu không được sắp xếp và mỗi lần chỉ có vài chục bản ghi, **quét tuyến tính** có thể đơn giản, dễ bảo trì và đủ nhanh.
- Nếu dữ liệu đã sắp xếp trên một **mảng**, tìm kiếm nhị phân có worst-case \(O(\log n)\) lần truy cập/so sánh trong mô hình RAM.
- Nếu cần tra cứu theo khóa thường xuyên, **bảng băm** có thể cho kỳ vọng gần \(O(1)\) với tải và hàm băm thích hợp, nhưng cần thêm bộ nhớ và xử lý va chạm.
- Nếu còn phải truy vấn theo **khoảng khóa hoặc thứ tự**, chỉ một hash table không cung cấp trực tiếp các thao tác có thứ tự; cây tìm kiếm, B-tree hoặc chỉ mục DB có thể phù hợp hơn.

Quyết định không chỉ dựa trên độ phức tạp của **một lần tìm**. Nếu ban đầu phải sắp xếp n bản ghi với chi phí \(O(n\log n)\), sau đó chỉ tìm đúng một lần, tổng chi phí có thể cao hơn quét tuyến tính. Nếu có hàng triệu lần tìm trên dữ liệu ít thay đổi, chi phí xây dựng chỉ mục có thể được “bù” qua nhiều truy vấn.

### 14.2. Cơ sở dữ liệu: trường hợp trung bình của truy vấn

Một câu truy vấn có thể sử dụng chỉ mục hoặc quét nhiều hàng. Hai truy vấn trên cùng một bảng n hàng có thể có chi phí khác nhau vì:

- **Độ chọn lọc:** Bao nhiêu hàng thỏa điều kiện?
- **Phân phối khóa:** Giá trị đều hay tập trung vào vài nhóm?
- **Cấu trúc chỉ mục:** B-tree, hash index, chỉ mục ghép, vùng phủ dữ liệu.
- **Cache:** Dữ liệu đã ở RAM hay phải đọc từ lưu trữ?
- **Tính cạnh tranh:** Có khóa, chờ I/O, truy vấn khác đang tiêu thụ tài nguyên?
- **Kế hoạch thực thi:** Bộ tối ưu có thể chọn chiến lược khác theo thống kê.

Vì thế, “truy vấn DB có Big-O là \(O(\log n)\)” thường quá đơn giản. Phải nói rõ **kiểu truy vấn, chỉ mục, số hàng kết quả, kích thước dữ liệu và mô hình chi phí I/O**. Đo thời gian thực tế và xem kế hoạch thực thi là bổ sung cần thiết cho phân tích thuật toán.

### 14.3. Hệ thống có deadline: nhìn worst-case và tail latency

Một tác vụ xử lý tín hiệu phải hoàn thành trước thời hạn có thể không chấp nhận một thuật toán thỉnh thoảng chạy lâu gấp 100 lần dù kỳ vọng nhỏ. Trong môi trường thời gian thực, cần một cận trên cho **thời gian thực thi trường hợp xấu nhất** trên phần cứng và môi trường đã xác định (WCET), có xét lập lịch, I/O, ngắt, bộ nhớ đệm và tài nguyên.

Big-O worst-case của **số phép toán** là bước đầu, không phải bản thân WCET. Một thuật toán có \(O(n)\) bước vẫn có thể trễ nếu mỗi bước chờ đĩa hoặc mạng với thời gian không bị chặn. Ngược lại, một thuật toán \(\Theta(n\log n)\) có thể thực thi ổn định hơn một thuật toán phụ thuộc nặng vào dữ liệu và cấp phát không đoán trước được.

### 14.4. Mạng và cơ chế thử lại: kỳ vọng hữu hạn, xấu nhất vô hạn

Một dịch vụ thử gửi yêu cầu cho tới khi thành công. Giả sử **mỗi lần thử độc lập**, xác suất thành công cố định là \(p\in(0,1]\), và mỗi lần thử có chi phí bằng nhau theo mô hình. Số lần thử \(N\) có phân phối hình học:

\[
P(N=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
\]

và:

\[
\mathbb E[N]=\frac1p.
\]

Nếu \(p=0{,}5\), số lượt thử trung bình là 2. **Tốt nhất** là 1 lượt; nhưng nếu cho phép thử lại không giới hạn, **không có cận hữu hạn cho số lần thử của mọi lần chạy**, vì vẫn có khả năng thất bại liên tiếp lâu tùy ý.

Điều này minh họa rõ sự khác biệt giữa **kỳ vọng hữu hạn** và **bảo đảm worst-case hữu hạn**. Trong hệ thống thật, các lần thử có thể **không độc lập** và xác suất thành công không cố định (máy chủ có thể đang ngừng hoạt động), nên kết quả \(1/p\) không được áp dụng máy móc. Cần cân nhắc giới hạn số lần thử, thời gian chờ, backoff, mã idempotency và chính sách xử lý kết quả chưa rõ.

### 14.5. Phân tích thời gian và bộ nhớ là hai tiêu chí riêng

Nếu một giải pháp nhanh nhưng tốn nhiều RAM, nó có thể làm máy bị phân trang và trở nên chậm hơn khi triển khai. Nếu một giải pháp ít bộ nhớ nhưng quét lại dữ liệu nhiều lần, CPU và I/O có thể tăng. Chi phí phụ thuộc môi trường:

~~~text
Đặc tả + miền đầu vào
          |
          v
Chọn thuật toán + cấu trúc dữ liệu
          |
          v
Best / worst / average theo mô hình chi phí
          |
          v
Kiểm tra RAM, I/O, mạng, đồng thời, giới hạn số
          |
          v
Đo thời gian thực, độ trễ đuôi, thông lượng
          |
          v
Quyết định trong điều kiện hệ thống cần đáp ứng
~~~

Không nên chọn thuật toán chỉ vì một ô trong bảng Big-O có vẻ nhỏ nhất. **Giá trị kỹ thuật** là hiểu ô ấy được suy ra từ những giả định nào và áp dụng được đến đâu.

## 15. Quy trình phân tích một thuật toán bất kỳ

Khi gặp một bài toán mới, có thể dùng quy trình sau:

**Bước 1 — Viết rõ đặc tả.** Đầu vào hợp lệ gồm những gì? Các phần tử có được trùng nhau, mảng có cần sắp xếp, kết quả khi không tìm thấy là gì?

**Bước 2 — Xác định kích thước.** Dùng n phần tử, \(|V|+|E|\) của đồ thị, độ dài bit hay kích thước dữ liệu đo bằng byte? Nếu có nhiều tham số quan trọng, đừng ép tất cả vào một chữ n.

**Bước 3 — Chọn một phép đo thống nhất.** Có thể đếm so sánh khóa, lượt lặp, phép ghi, số bước I/O hoặc bộ nhớ đỉnh. Không so sánh số lần so sánh của A với độ trễ I/O của B rồi kết luận trực tiếp.

**Bước 4 — Tìm đầu vào thuận lợi nhất.** Với n cố định, xây dựng trường hợp chi phí nhỏ, chứng minh không thể nhỏ hơn theo mô hình. Đừng chỉ nêu một ví dụ thuận lợi nếu không biết có thể còn trường hợp tốt hơn.

**Bước 5 — Tìm đầu vào bất lợi nhất.** Xây dựng trường hợp xấu và chứng minh cận trên. Để kết luận \(\Theta(f(n))\), cần cả ví dụ đạt bậc \(\Omega(f(n))\) và cận trên \(O(f(n))\).

**Bước 6 — Chọn phân phối cho average case.** Xác định xác suất của các đầu vào hoặc biến quan tâm. Nêu rõ các điều kiện như “khóa chắc chắn có trong mảng”, “hoán vị đồng đều”, “pivot đều” hoặc “hash phân phối tốt”.

**Bước 7 — Tính kỳ vọng.** Dùng \(\sum p_i c_i\), kỳ vọng có điều kiện, biến chỉ báo hoặc công thức truy hồi thích hợp. Kiểm tra kỳ vọng nằm giữa best và worst khi đang dùng cùng thước đo trên thuật toán tất định.

**Bước 8 — Phân tích tiệm cận.** Sau khi có công thức, mới dùng \(O,\Omega,\Theta\) để diễn đạt tốc độ tăng. Nếu công thức theo nhiều tham số, giữ những tham số ấy khi cần.

**Bước 9 — Phân tích thêm tài nguyên.** Bộ nhớ phụ, độ sâu stack, cấp phát, số lần I/O, thông điệp mạng và chi phí chuẩn bị dữ liệu có thể làm thay đổi lựa chọn thuật toán.

**Bước 10 — Kiểm chứng và trình bày giả định.** Dùng các ca kiểm thử biên, đo chi phí, so sánh với phân tích và báo cáo phạm vi áp dụng. Nếu đo đạc khác lý thuyết, kiểm tra mô hình chi phí, dữ liệu đầu vào và lỗi hiện thực trước khi cho rằng toán học sai.

### 15.1. Mẫu điền phân tích ngắn

~~~text
Thuật toán:
Bài toán:
Tiền điều kiện:
Kích thước đầu vào n:
Mô hình chi phí:
Hàm chi phí cho đầu vào cụ thể T(x):

Best-case:
  Đầu vào đạt best:
  Công thức:
  Độ phức tạp:

Worst-case:
  Đầu vào đạt worst:
  Công thức:
  Độ phức tạp:

Average-case / expected:
  Nguồn ngẫu nhiên (đầu vào hay thuật toán):
  Phân phối hoặc xác suất:
  Công thức kỳ vọng:
  Độ phức tạp:

Bộ nhớ phụ:
Giả định về môi trường:
Giới hạn và trường hợp biên:
Bằng chứng / kiểm thử hỗ trợ:
~~~

Mẫu này tránh bỏ sót phân phối và không trộn lẫn số phép toán, độ phức tạp và thời gian thực tế.

## 16. Những ngộ nhận phổ biến

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Best, worst, average lần lượt là \(\Omega,O,\Theta\)” | Các ký hiệu tiệm cận không ấn định loại trường hợp | Có thể dùng cả \(O,\Omega,\Theta\) cho **bất kỳ** hàm best/worst/average |
| “Average = (best + worst) / 2” | Bỏ qua xác suất và các chi phí ở giữa | Tính kỳ vọng theo phân phối |
| “Trung bình luôn là phân phối đều” | Dữ liệu thực tế thường lệch | Nêu giả định hoặc ước lượng từ dữ liệu |
| “Worst-case là đầu vào có n lớn nhất” | Best/worst phải so trên **cùng n** trước | Cố định n, rồi tìm min/max trên tập đầu vào kích thước n |
| “Quicksort trung bình \(O(n\log n)\) nên không bao giờ \(n^2\)” | Kỳ vọng không phải cận từng lần chạy | Vẫn có lựa chọn pivot rất xấu |
| “Hash lookup \(O(1)\) mọi trường hợp” | Va chạm và tải có thể làm tăng chi phí | Phát biểu kỳ vọng và các giả định hash |
| “Amortized \(O(1)\) tức lần nào cũng \(O(1)\)” | Một lần mở rộng mảng có thể sao chép nhiều phần tử | Cận khấu hao áp dụng cho dãy thao tác |
| “Average-case thấp nghĩa là p99 thấp” | Trung bình không mô tả đầy đủ đuôi phân phối | Phân tích cả phân vị và xác suất vượt ngưỡng |
| “Đếm vòng lặp là đo đúng mili giây” | Một lượt có thể tốn I/O, so sánh dài hoặc chờ | Nêu mô hình chi phí và đo thực tế |
| “Bản đệ quy và vòng lặp dùng RAM như nhau” | Stack đệ quy có thể tăng theo số lời gọi | Tính cả bộ nhớ phụ và stack |
| “Có một đầu vào xấu là đủ để kết luận worst-case \(\Theta(n^2)\)” | Ví dụ chỉ chứng minh cận dưới | Cần thêm cận trên |
| “Một vài bài test chứng minh average-case” | Mẫu kiểm thử có thể không đại diện phân phối | Xác định phân phối, phương pháp lấy mẫu, độ bất định |

## 17. Bài tập tự luyện và hướng giải

### Bài tập 1 — Trung bình tìm kiếm tuyến tính thành công

Cho n=8, tìm kiếm tuyến tính và giả sử khóa chắc chắn tồn tại, vị trí xuất hiện đầu tiên phân bố đều. Hãy tìm số phép so sánh tốt nhất, xấu nhất và trung bình.

**Đáp án:** Best = 1, worst = 8, average = \((8+1)/2=4{,}5\) phép so sánh. Trung bình không phải \((1+8)/2\) vì “tình cờ”; ở bài này hai kết quả trùng nhau do các chi phí 1,2,...,8 phân bố đều. Đổi phân phối sẽ làm công thức thay đổi.

### Bài tập 2 — Có cả truy vấn không tìm thấy

Vẫn n=8, xác suất tìm thấy là \(q=0{,}25\). Khi tìm thấy, vị trí phân bố đều; khi thất bại mất 8 so sánh. Tính kỳ vọng.

**Đáp án:**

\[
\mathbb E[C]
=0{,}25\cdot4{,}5+0{,}75\cdot8
=1{,}125+6
=7{,}125.
\]

Dù dữ liệu có cùng n, trung bình lớn hơn trường hợp luôn thành công vì xác suất thất bại cao.

### Bài tập 3 — Phân phối lệch có làm thay đổi Big-O không?

Trong dãy n≥2 phần tử, khóa luôn tồn tại. 90% truy vấn có lần xuất hiện đầu tiên ở chỉ số 0; 10% ở chỉ số n-1. Tính kỳ vọng và bậc tăng khi n lớn.

**Đáp án:** \(\mathbb E[C]=0{,}9+0{,}1n\in\Theta(n)\). Số truy vấn nhanh chiếm phần lớn nhưng xác suất cố định 10% duyệt cả dãy làm kỳ vọng vẫn tăng tuyến tính theo n.

### Bài tập 4 — Số nghịch thế

Mảng gồm n=6 khóa phân biệt, thứ tự đầu vào là một hoán vị được chọn đồng đều. Tính số nghịch thế kỳ vọng và số dịch worst-case của insertion sort.

**Đáp án:** Kỳ vọng \(6\cdot5/4=7{,}5\) nghịch thế/dịch. Worst-case \(6\cdot5/2=15\) dịch khi thứ tự đảo ngược. Số nghịch thế kỳ vọng có thể là số không nguyên vì đó là **trung bình qua nhiều hoán vị**, dù từng mảng riêng lẻ có số nghịch thế nguyên.

### Bài tập 5 — Quicksort ngẫu nhiên

Một quicksort chọn pivot đều tại mỗi lần phân hoạch. Có thể khẳng định mọi lần chạy đều dùng \(O(n\log n)\) phép so sánh không?

**Đáp án:** Không. Với khóa phân biệt, có bảo đảm kỳ vọng \(O(n\log n)\) trên lựa chọn ngẫu nhiên phù hợp, nhưng vẫn có chuỗi pivot lệch liên tiếp tạo chi phí \(\Theta(n^2)\). Nếu cần cận worst-case cho từng lần chạy, phải dùng hoặc bổ sung chiến lược có bảo đảm tương ứng.

### Bài tập 6 — Mảng động nhân đôi

Mảng động bắt đầu sức chứa 1, rỗng và được thêm 8 phần tử, mỗi lần ghi phần tử mới tính chi phí 1, mỗi lần sao chép phần tử cũ cũng tính chi phí 1; bỏ qua chi phí cấp phát. Số phần tử được sao chép khi mở rộng là bao nhiêu? Tổng chi phí bao nhiêu?

**Đáp án:** Mở rộng khi có 1, 2 và 4 phần tử; số phần tử sao chép lần lượt 1, 2, 4, tổng là 7. Có 8 lần ghi phần tử mới, nên tổng chi phí là 15 đơn vị. Dù một lượt mở rộng tốn nhiều, tổng cho 8 lượt vẫn là bậc tuyến tính. Nếu tiếp tục thêm phần tử, tổng chi phí khấu hao mỗi lần thêm vẫn là \(O(1)\).

### Bài tập 7 — Phân biệt cận trên và cận chặt

Một người chứng minh được \(T_{\mathrm{worst}}(n)\leq 4n^2+5\) cho n≥1. Người ấy kết luận \(T_{\mathrm{worst}}(n)\in\Theta(n^2)\). Kết luận đã đủ căn cứ chưa?

**Đáp án:** Chưa. Bất đẳng thức chỉ cho cận trên \(O(n^2)\). Cần chứng minh thêm rằng với n đủ lớn, chi phí worst-case đạt ít nhất \(c n^2\) cho hằng số \(c>0\). Nếu thật ra worst-case chỉ tăng như n, cận trên \(O(n^2)\) vẫn đúng nhưng không chặt.

### Bài tập 8 — Hệ thống thử lại yêu cầu

Mỗi lần gửi yêu cầu độc lập có xác suất thành công \(p=0{,}2\), thử tới khi thành công và không giới hạn số lượt. Tính kỳ vọng số lượt, best-case và worst-case.

**Đáp án:** \(\mathbb E[N]=1/p=5\), best = 1. Không có cận worst-case hữu hạn cho mọi chuỗi kết quả thử: có thể thất bại liên tiếp nhiều lần tùy ý. Trong thực tế cần giới hạn retry và timeout để có ràng buộc tài nguyên/delay, đồng thời làm rõ giao dịch phía xa có thể đã thành công dù phía gọi không nhận được phản hồi.

### Bài tập 9 — Tự chọn cấu trúc dữ liệu

Một ứng dụng lưu 2 triệu mã sản phẩm, thực hiện nhiều truy vấn **theo mã chính xác**, ít khi thêm/xóa. Hãy so sánh quét tuyến tính, tìm kiếm nhị phân trên mảng đã sắp xếp và hash table. Nêu điều gì còn thiếu để khẳng định “hash là tốt nhất”.

**Gợi ý:** Quét tuyến tính worst-case \(O(n)\); tìm kiếm nhị phân worst-case \(O(\log n)\) với mảng sắp xếp và truy cập ngẫu nhiên; hash table có kỳ vọng tra cứu gần \(O(1)\) với giả định tốt, worst-case có thể tăng do va chạm. Cần biết RAM, loại khóa và chi phí hash, tần suất truy vấn, độ tin cậy của nguồn khóa, cache, nhu cầu truy vấn khoảng, chi phí tạo chỉ mục, cách triển khai và mức độ quan trọng của tail latency. Không đủ dữ kiện để tuyên bố một cấu trúc luôn tối ưu.

## 18. Tổng kết

Đối với một kích thước đầu vào n, **trường hợp tốt nhất** là chi phí nhỏ nhất trong các đầu vào hợp lệ; **trường hợp xấu nhất** là chi phí lớn nhất; **trường hợp trung bình** là kỳ vọng dưới một **phân phối được phát biểu rõ ràng**. Ba đại lượng trả lời ba câu hỏi khác nhau và phải dùng cùng cách đếm chi phí khi so sánh.

Tìm kiếm tuyến tính cho thấy best-case có thể là \(\Theta(1)\), worst-case \(\Theta(n)\) và average-case phụ thuộc phân phối. Tìm kiếm nhị phân khai thác thứ tự để giảm chi phí xấu nhất xuống bậc logarit. Sắp xếp chèn có best-case tuyến tính nhưng trung bình và xấu nhất thường bậc hai trong những mô hình quen thuộc. Quicksort cho thấy **kỳ vọng tốt không đồng nghĩa mọi lần chạy đều tốt**; bảng băm cho thấy điều kiện phân phối và va chạm quan trọng; mảng động cho thấy **khấu hao là một hình thức phân tích khác với trung bình xác suất**.

Khi áp dụng vào chương trình và hệ thống thực, hãy giữ ba tầng suy luận tách biệt: **công thức chi phí trong mô hình**, **độ phức tạp tiệm cận** và **độ trễ/tài nguyên được đo dưới môi trường vận hành**. Một kết luận có giá trị không chỉ nói “\(O(n)\)” hay “trung bình \(O(1)\)”, mà giải thích **trên miền đầu vào nào, theo phân phối nào, dùng phép toán nào và có những giới hạn nào**. Đó là nền tảng để lựa chọn thuật toán đúng với nhu cầu hiệu năng, độ tin cậy và tài nguyên của hệ thống.