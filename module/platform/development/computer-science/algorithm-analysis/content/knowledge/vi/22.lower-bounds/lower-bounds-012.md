# Khi thuật toán đạt cận dưới và ý nghĩa của tối ưu tiệm cận

Phân tích một thuật toán thường bắt đầu bằng cách tìm cận trên: thuật toán cần nhiều nhất bao nhiêu thời gian hoặc bộ nhớ khi kích thước đầu vào tăng? Nhưng chỉ biết một thuật toán chạy trong `O(f(n))` chưa cho biết liệu có thể giải bài toán nhanh hơn hay không. Để trả lời, ta cần cận dưới: mọi thuật toán hợp lệ trong một mô hình tính toán đã xác định phải thực hiện ít nhất bao nhiêu công việc.

Khi chứng minh được bài toán cần ít nhất `Ω(f(n))` công việc và có một thuật toán giải bài toán trong `O(f(n))`, hai cận khớp nhau về bậc tăng trưởng. Khi đó, thời gian tối ưu theo tiệm cận là `Θ(f(n))` trong mô hình đang xét. Thuật toán đạt cận dưới về mặt tiệm cận, nên không thể cải thiện bậc tăng trưởng nếu vẫn giữ các giả định của mô hình và yêu cầu bài toán.

Tối ưu tiệm cận không đồng nghĩa nhanh nhất trong mọi trường hợp thực tế. Hằng số, bộ nhớ, truy cập cache, chi phí I/O, cấu trúc dữ liệu và phân bố đầu vào vẫn có thể làm hai thuật toán cùng bậc khác nhau đáng kể. Vì vậy, cần nêu rõ cận dưới áp dụng cho bài toán nào, mô hình nào và loại bảo đảm nào trước khi gọi một thuật toán là tối ưu.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào, đồng thời dùng cận dưới để hiểu giới hạn của mọi lời giải. Bài học này phân biệt cận dưới của bài toán với cận của một thuật toán cụ thể, giải thích khi nào cận trên và cận dưới khớp thành `Θ`, và minh họa bằng sắp xếp so sánh, tìm kiếm nhị phân và bài toán tìm phần tử lớn nhất.

## 1. Cận dưới nói về điều gì?

Gọi `P` là một bài toán và `n` là kích thước đầu vào. Một cận dưới thời gian `Ω(g(n))` cho bài toán trong mô hình `M` có ý nghĩa rằng mọi thuật toán hợp lệ thuộc mô hình đó đều cần ít nhất một lượng công việc tỷ lệ với `g(n)` trong trường hợp được nêu.

Một phát biểu cận dưới nên xác định:

- **Bài toán:** nhiệm vụ chính xác cần giải và yêu cầu đầu ra.
- **Mô hình tính toán:** thuật toán được phép dùng phép toán nào và mỗi phép toán có chi phí ra sao.
- **Phạm vi đầu vào:** mọi đầu vào kích thước `n`, trường hợp xấu nhất, một lớp đầu vào hay một phân phối cụ thể.
- **Đại lượng đo:** số phép so sánh, thời gian, số lần truy cập bộ nhớ, số phép I/O hoặc lượng bộ nhớ.
- **Loại thuật toán:** tất định, ngẫu nhiên với kỳ vọng, hoặc một loại bảo đảm khác.

Ví dụ, phát biểu “sắp xếp cần `Ω(n log n)`” chưa đầy đủ nếu không nói rõ đây là cận dưới trong mô hình sắp xếp dựa trên so sánh, với `n` khóa phân biệt và xét trường hợp xấu nhất. Counting sort và radix sort không bị cận này chi phối vì chúng khai thác cấu trúc biểu diễn khóa ngoài phép so sánh tổng quát.

## 2. Phân biệt cận dưới của bài toán và cận dưới của một thuật toán

Hai câu hỏi khác nhau thường bị nhầm lẫn:

1. **Một thuật toán cụ thể cần ít nhất bao nhiêu công việc?** Đây là cận dưới cho thuật toán đó. Chẳng hạn, một đoạn mã có vòng lặp chạy `n` lần thực hiện ít nhất `n` phép cập nhật.
2. **Mọi thuật toán giải bài toán đều cần ít nhất bao nhiêu công việc?** Đây là cận dưới cho bài toán trong một mô hình tính toán. Cận này mạnh hơn vì nó áp dụng cho mọi lời giải hợp lệ thuộc mô hình.

Nếu một thuật toán cụ thể cần `Ω(n²)` thời gian, điều đó không chứng minh bài toán cần `Ω(n²)`: có thể tồn tại thuật toán khác chạy nhanh hơn. Ngược lại, nếu bài toán có cận dưới `Ω(n log n)` và một thuật toán đạt `O(n log n)`, ta đã chứng minh không thuật toán nào trong mô hình đó có thể cải thiện bậc tiệm cận của thời gian worst-case.

Để chứng minh cận dưới của bài toán, ta thường lập luận về lượng thông tin mà thuật toán phải phân biệt, số đầu vào có thể có, số phần tử bắt buộc phải đọc hoặc số thao tác tối thiểu cần thực hiện. Mục tiêu là chỉ ra rằng mọi thuật toán đều phải trả một chi phí ít nhất, chứ không chỉ phân tích lại cấu trúc của một cách cài đặt.

## 3. Từ cận dưới và cận trên đến Θ

Giả sử `OPT(n)` là thời gian nhỏ nhất có thể đạt được để giải bài toán trong mô hình đã xác định, xét trường hợp xấu nhất. Nếu ta chứng minh:

\[
OPT(n)=\Omega(f(n))
\]

và tìm được một thuật toán `A` có:

\[
T_A(n)=O(f(n))
\]

thì:

\[
f(n)\cdot c_1\leq OPT(n)\leq T_A(n)\leq c_2f(n)
\]

với các hằng số dương thích hợp và `n` đủ lớn. Do đó:

\[
\boxed{OPT(n)=\Theta(f(n))}
\]

Ta nói thuật toán `A` là **tối ưu tiệm cận** trong mô hình đó. Nó đạt đúng bậc tăng trưởng của cận dưới.

Điều này không yêu cầu hai biểu thức có cùng hằng số. `Θ` chỉ khẳng định chúng bị chặn trên và dưới bởi các bội hằng số của cùng một hàm khi `n` đủ lớn.

### Ba tình huống thường gặp

| Cận dưới của bài toán | Thuật toán tốt nhất đã biết | Kết luận |
|---|---|---|
| `Ω(f(n))` | `O(f(n))` | Đã khớp bậc; tối ưu tiệm cận được chứng minh trong mô hình |
| `Ω(f(n))` | `O(g(n))`, với `g(n)` lớn hơn `f(n)` | Chưa biết thuật toán có tối ưu hay không; còn khoảng cách giữa hai cận |
| Chưa có cận dưới hữu ích | `O(f(n))` | Chỉ biết thuật toán có cận trên; chưa thể kết luận tối ưu |

Nếu cận dưới là `Ω(n)` nhưng thuật toán chạy `O(n log n)`, ta chưa thể gọi `O(n log n)` là tối ưu. Có thể cận dưới hiện tại còn yếu, hoặc bài toán thật sự cần nhiều hơn tuyến tính.

## 4. Ví dụ: sắp xếp dựa trên so sánh cần Ω(n log n)

Xét bài toán sắp xếp `n` khóa phân biệt theo thứ tự tăng dần. Trong mô hình so sánh, thuật toán chỉ biết thứ tự giữa hai khóa qua kết quả của phép so sánh. Mỗi phép so sánh giữa hai khóa phân biệt có hai kết quả khả dĩ: khóa thứ nhất nhỏ hơn hoặc lớn hơn khóa thứ hai.

### Cây quyết định

Ta mô hình hóa thuật toán bằng một cây quyết định:

- Mỗi nút trong biểu diễn một phép so sánh.
- Mỗi nhánh biểu diễn kết quả của phép so sánh.
- Mỗi lá biểu diễn một thứ tự mà thuật toán kết luận cho đầu vào.

Với `n` khóa phân biệt, có `n!` hoán vị đầu vào. Một thuật toán sắp xếp đúng phải phân biệt được tất cả các hoán vị đó, nên cây quyết định cần ít nhất `n!` lá.

Một cây nhị phân có chiều cao `h` có nhiều nhất `2^h` lá. Vì vậy:

\[
2^h\geq n!
\]

Lấy logarit cơ số `2`:

\[
h\geq\log_2(n!)
\]

Theo công thức Stirling, `n!` tăng xấp xỉ `\sqrt{2\pi n}(n/e)^n`, nên:

\[
\log_2(n!)=\Theta(n\log n)
\]

Do đó, chiều cao cây quyết định và số phép so sánh trong trường hợp xấu nhất phải là:

\[
\boxed{\Omega(n\log n)}
\]

Đây là cận dưới cho mọi thuật toán sắp xếp dựa trên so sánh trong mô hình này, không phụ thuộc thuật toán cụ thể.

## 5. Merge sort đạt cận dưới của sắp xếp so sánh

Merge sort chia dãy thành hai nửa, sắp xếp đệ quy rồi trộn. Hệ thức truy hồi của nó là:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Giải bằng cây đệ quy hoặc định lý Master cho:

\[
T(n)=\Theta(n\log n)
\]

Từ phần trước, mọi thuật toán sắp xếp dựa trên so sánh đều cần `Ω(n log n)` phép so sánh trong trường hợp xấu nhất. Merge sort dùng `O(n log n)` phép so sánh và thời gian, nên:

\[
\Omega(n\log n)\leq OPT(n)\leq O(n\log n)
\]

Suy ra thời gian tối ưu của bài toán sắp xếp so sánh là:

\[
OPT(n)=\Theta(n\log n)
\]

Merge sort đạt cận dưới về mặt tiệm cận trong mô hình sắp xếp so sánh. Heapsort cũng đạt `O(n log n)` worst-case và do đó tối ưu tiệm cận theo thời gian trong cùng mô hình.

### Điều cận dưới không nói

Cận `Ω(n log n)` không khẳng định merge sort nhanh nhất trong mọi triển khai. Hai thuật toán cùng `Θ(n log n)` có thể khác về hằng số, số lần di chuyển phần tử, khả năng tận dụng cache, bộ nhớ phụ và tính ổn định. Nó cũng không cấm counting sort hoặc radix sort chạy nhanh hơn `n log n` khi khóa có miền hoặc biểu diễn đặc biệt, vì các thuật toán đó không thuộc mô hình so sánh tổng quát.

## 6. Ví dụ: tìm phần tử lớn nhất cần ít nhất n−1 phép so sánh

Cho một mảng có `n` phần tử phân biệt và cần tìm phần tử lớn nhất. Một thuật toán quét tuyến tính giữ ứng viên lớn nhất hiện tại và so sánh nó với từng phần tử tiếp theo, nên dùng đúng `n-1` phép so sánh.

Ta có thể chứng minh đây là cận dưới trong mô hình so sánh. Mỗi phần tử trừ phần tử lớn nhất phải thua ít nhất một phép so sánh; nếu một phần tử chưa từng thua, nó vẫn có thể là phần tử lớn nhất và thuật toán chưa có đủ thông tin để loại nó. Một phép so sánh giữa hai phần tử chỉ có thể làm một trong hai phần tử thua và bị loại khỏi tư cách ứng viên lớn nhất. Vì có `n-1` phần tử không phải lớn nhất, cần ít nhất `n-1` phép so sánh.

Vì thuật toán quét tuyến tính dùng đúng `n-1` phép so sánh, số phép so sánh tối ưu là:

\[
OPT(n)=n-1=\Theta(n)
\]

Đây là ví dụ một thuật toán đạt cận dưới chính xác, không chỉ đạt cùng bậc. Nó cũng cho thấy cận dưới có thể được chứng minh bằng cách đếm số ứng viên cần loại.

## 7. Ví dụ: tìm kiếm nhị phân đạt cận dưới trong mô hình so sánh

Giả sử một mảng đã được sắp xếp có `n` phần tử phân biệt. Ta cần xác định một khóa `x` có xuất hiện hay không, hoặc xác định vị trí chèn của `x`. Có `n+1` khoảng vị trí chèn có thể có: trước phần tử đầu, giữa hai phần tử liên tiếp hoặc sau phần tử cuối.

Trong mô hình so sánh, mỗi phép so sánh giữa khóa truy vấn và phần tử mảng có tối đa ba kết quả: nhỏ hơn, bằng hoặc lớn hơn. Cây quyết định vì thế có thể xem là cây có tối đa ba nhánh ở mỗi nút. Để phân biệt `n+1` vị trí chèn, cây cần ít nhất `n+1` lá. Một cây có chiều cao `h` và tối đa ba nhánh mỗi nút có nhiều nhất `3^h` lá, nên:

\[
h\geq\log_3(n+1)=\Omega(\log n)
\]

Tìm kiếm nhị phân chia khoảng tìm kiếm thành hai phần gần bằng nhau sau mỗi phép so sánh, nên dùng `O(log n)` phép so sánh. Hai cận khớp nhau:

\[
OPT(n)=\Theta(\log n)
\]

Kết luận này áp dụng khi mảng đã được sắp xếp và chi phí được đo cho một truy vấn. Nếu phải sắp xếp dữ liệu trước, cần cộng chi phí tiền xử lý; nếu có nhiều truy vấn, có thể phân bổ chi phí sắp xếp ban đầu qua các truy vấn.

## 8. Cận dưới do phải đọc hoặc xuất dữ liệu

Một số cận dưới xuất phát trực tiếp từ lượng thông tin mà thuật toán phải đọc hoặc tạo ra.

### Đọc toàn bộ đầu vào khi mọi phần tử đều có thể quyết định đáp án

Ví dụ tìm giá trị lớn nhất trong mảng chưa sắp xếp: trong trường hợp xấu nhất, thuật toán phải kiểm tra mọi phần tử. Nếu bỏ qua một vị trí, phần tử chưa đọc ở vị trí đó có thể lớn hơn tất cả phần tử đã thấy, khiến đáp án thay đổi. Vì vậy cần `Ω(n)` lần đọc hoặc kiểm tra dữ liệu. Thuật toán quét một lượt đạt `O(n)`, nên tối ưu `Θ(n)`.

### Xuất đầu ra có n phần tử

Nếu yêu cầu đầu ra liệt kê `n` phần tử và mỗi phần tử cần ít nhất một thao tác ghi trong mô hình đơn vị, chỉ riêng việc tạo đầu ra đã cần `Ω(n)` thời gian. Một thuật toán không thể hoàn tất việc xuất `n` phần tử trong `o(n)` thao tác ghi.

### Duyệt đồ thị được biểu diễn bằng danh sách kề

Nếu nhiệm vụ yêu cầu xác định thành phần liên thông hoặc duyệt toàn bộ đồ thị, đầu vào có thể chứa `V` đỉnh và `E` cạnh. Với biểu diễn danh sách kề, đọc hoặc xét toàn bộ cấu trúc có quy mô `Θ(V+E)`. BFS/DFS đạt `O(V+E)`, phù hợp với lượng dữ liệu phải xử lý trong trường hợp tổng quát. Cận dưới chính xác cần gắn với nhiệm vụ và mô hình đầu vào: một truy vấn chỉ hỏi về một vùng nhỏ không nhất thiết phải đọc mọi cạnh của đồ thị.

## 9. Vì sao phải nêu rõ mô hình tính toán?

Một cận dưới luôn được chứng minh trong một mô hình. Nếu thay đổi những phép toán được phép hoặc cách đo chi phí, cận có thể thay đổi.

Ví dụ sắp xếp:

- **Mô hình so sánh:** thuật toán chỉ được hỏi kết quả so sánh giữa các khóa. Cận dưới worst-case là `Ω(n log n)`.
- **Khóa số nguyên trong miền nhỏ:** counting sort dùng trực tiếp giá trị khóa để đếm, có thể chạy `O(n+k)` với miền khóa kích thước `k`.
- **Khóa biểu diễn bằng số chữ số cố định:** radix sort có thể xử lý theo từng chữ số với chi phí phụ thuộc số lượt và miền chữ số.

Counting sort và radix sort không bác bỏ cận dưới của sắp xếp so sánh. Chúng dùng thông tin bổ sung của biểu diễn khóa và thực hiện những thao tác mà mô hình so sánh tổng quát không cho phép.

Tương tự, cận dưới thời gian trong mô hình RAM có thể khác với mô hình bit hoặc mô hình I/O. Nếu phép cộng số nguyên lớn có chi phí phụ thuộc số bit, coi nó là `O(1)` có thể làm cận thời gian không phản ánh lượng công việc thực. Nếu dữ liệu nằm trên đĩa, số lần truyền khối có thể quan trọng hơn số phép toán CPU.

## 10. Tối ưu tiệm cận không có nghĩa tối ưu thực tế

Giả sử hai thuật toán đều có thời gian `Θ(n log n)`. Một thuật toán có thể có hằng số nhỏ hơn, ít cấp phát bộ nhớ hơn hoặc truy cập dữ liệu tuần tự hơn. Với kích thước đầu vào thực tế, những yếu tố đó có thể quyết định thuật toán nào chạy nhanh hơn.

Các yếu tố thường cần đánh giá thêm:

- **Hằng số ẩn:** `2n log n` và `100n log n` cùng bậc nhưng khác thời gian đáng kể.
- **Bộ nhớ phụ:** merge sort cần vùng đệm `Θ(n)` trong cài đặt chuẩn; heapsort dùng `Θ(1)` bộ nhớ phụ.
- **Cache locality:** truy cập liên tục có thể nhanh hơn truy cập ngẫu nhiên dù số phép toán cùng bậc.
- **Chi phí di chuyển dữ liệu:** bản ghi lớn hoặc đối tượng phức tạp có thể làm hoán đổi và sao chép tốn kém.
- **Chi phí I/O:** thuật toán ngoài bộ nhớ cần tối ưu số lần đọc/ghi khối.
- **Phân bố đầu vào:** một thuật toán có thể nhanh hơn trên dữ liệu gần có thứ tự dù cùng bậc worst-case.
- **Yêu cầu ổn định hoặc tại chỗ:** ràng buộc chức năng có thể loại bỏ một số lựa chọn.

Vì vậy, cận dưới giúp chứng minh không thể cải thiện bậc tiệm cận trong mô hình, còn benchmark và phân tích hệ thống giúp chọn cách cài đặt phù hợp trong thực tế.

## 11. Cận dưới worst-case, average-case và expected

Không phải mọi cận dưới đều nói về cùng một đại lượng.

- **Worst-case lower bound:** mọi thuật toán trong mô hình phải có một đầu vào kích thước `n` khiến chi phí ít nhất `Ω(f(n))`, theo lượng từ và phạm vi đã nêu.
- **Average-case lower bound:** cận dưới cho thời gian trung bình theo một phân phối đầu vào xác định.
- **Expected lower bound:** cận dưới cho kỳ vọng theo ngẫu nhiên nội tại của thuật toán trên một đầu vào cố định hoặc theo phạm vi đầu vào đã chỉ rõ.
- **Amortized lower/upper bound:** phân tích chi phí trên một chuỗi thao tác; cần nêu chuỗi hợp lệ và cách khởi tạo.

Với thuật toán ngẫu nhiên, một cận dưới cho thuật toán tất định không tự động chứng minh cận tương ứng cho mọi thuật toán ngẫu nhiên. Cần dùng mô hình và định lý phù hợp, đồng thời nói rõ cận đang áp dụng cho thời gian kỳ vọng, xác suất cao hay trường hợp xấu nhất trên mọi kết quả ngẫu nhiên.

Tương tự, một cận dưới worst-case không nói rằng mọi đầu vào đều cần nhiều công việc như vậy. Có thể tồn tại đầu vào dễ hơn; điều quan trọng là phạm vi lượng từ của cận dưới.

## 12. Khi cận trên và cận dưới chưa khớp

Giả sử ta biết:

\[
\Omega(n)\leq OPT(n)\leq O(n^2)
\]

Khoảng cách giữa hai cận còn lớn. Không thể kết luận bài toán có độ phức tạp `Θ(n)`, cũng không thể kết luận `Θ(n²)`. Có thể:

1. Thuật toán hiện tại chưa đủ tốt và còn có thể cải thiện.
2. Cận dưới đang dùng quá yếu; cần chứng minh cận mạnh hơn.
3. Bài toán có các lớp đầu vào hoặc mô hình tính toán khác nhau cần phân tích riêng.

Ví dụ, nếu thuật toán tốt nhất đã biết chạy `O(n log n)` nhưng cận dưới chỉ là `Ω(n)`, bài toán vẫn có thể có lời giải tuyến tính hoặc thật sự cần `n log n`. Khoảng cách chưa giải quyết là một vấn đề nghiên cứu, không phải lý do để tự chọn một trong hai cận làm kết luận.

## 13. Quy trình chứng minh một thuật toán tối ưu tiệm cận

Để kết luận một thuật toán đạt cận dưới, có thể thực hiện theo trình tự:

1. **Xác định bài toán và mô hình.** Nêu rõ đầu vào, đầu ra, phép toán được phép và đại lượng đo.
2. **Chứng minh cận dưới cho mọi thuật toán.** Dùng cây quyết định, đếm thông tin, đối thủ, lượng dữ liệu phải đọc/ghi hoặc một định lý cận dưới phù hợp.
3. **Kiểm tra phạm vi cận.** Xác định đó là worst-case, average-case, expected hay một lớp đầu vào cụ thể.
4. **Đưa ra thuật toán đạt cận.** Mô tả thuật toán và chứng minh tính đúng đắn.
5. **Phân tích cận trên.** Chứng minh thời gian hoặc số phép toán của thuật toán là `O(f(n))`.
6. **So sánh hai cận.** Nếu cận dưới là `Ω(f(n))` và cận trên là `O(f(n))`, kết luận `Θ(f(n))`.
7. **Nêu giới hạn của kết luận.** Ghi rõ mô hình, yêu cầu chức năng và những chi phí chưa nằm trong đại lượng đang đo.

Để tránh lập luận vòng tròn, cận dưới phải được chứng minh độc lập với thuật toán đang đánh giá. Nếu chỉ đếm số vòng lặp của thuật toán rồi gọi đó là cận dưới của bài toán, ta mới chứng minh chi phí của cách cài đặt đó, chưa chứng minh mọi lời giải đều cần cùng lượng công việc.

## 14. Những lỗi thường gặp

- **Nhầm cận dưới của thuật toán với cận dưới của bài toán:** phân tích một cách cài đặt không loại trừ lời giải khác nhanh hơn.
- **Không nêu mô hình:** `Ω(n log n)` cho sắp xếp chỉ đúng trong mô hình so sánh tổng quát đã xác định.
- **Từ `O(f(n))` suy ra tối ưu:** cần có cận dưới tương ứng `Ω(f(n))` cho bài toán.
- **Từ cận dưới yếu suy ra độ phức tạp chính xác:** `Ω(n)` và `O(n²)` chưa đủ để kết luận một bậc duy nhất.
- **Nhầm `O` với `Θ`:** cận trên `O(n²)` không khẳng định thuật toán luôn cần bậc hai.
- **Bỏ qua trường hợp và lượng từ:** cận worst-case, average-case và expected có ý nghĩa khác nhau.
- **Cho rằng cận dưới comparison sorting áp dụng cho counting/radix sort:** hai thuật toán này khai thác miền biểu diễn khóa ngoài mô hình so sánh.
- **Đồng nhất tối ưu tiệm cận với nhanh nhất trong thực tế:** hằng số, cache, I/O và bộ nhớ vẫn ảnh hưởng hiệu năng.
- **Bỏ qua chi phí đầu vào hoặc đầu ra:** lượng dữ liệu bắt buộc phải đọc hoặc ghi có thể tạo ra cận dưới tuyến tính.

Một thuật toán đạt cận dưới khi cận trên của nó khớp với cận dưới đã chứng minh cho bài toán trong cùng mô hình và cùng phạm vi bảo đảm. Khi đó, độ phức tạp tối ưu là `Θ(f(n))`. Cận dưới cho biết giới hạn mà mọi lời giải phải tôn trọng; thuật toán đạt cận cho thấy giới hạn ấy có thể đạt được. Kết luận tối ưu tiệm cận là một chứng minh về bậc tăng trưởng, còn lựa chọn triển khai thực tế vẫn cần xét hằng số, bộ nhớ, dữ liệu và chi phí hệ thống.
