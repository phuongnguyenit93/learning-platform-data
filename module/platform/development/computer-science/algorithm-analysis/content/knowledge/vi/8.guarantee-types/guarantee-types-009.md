# Phân tích nhạy theo đầu ra, đặc điểm dữ liệu và tham số

Hai đầu vào có cùng kích thước `n` không nhất thiết đòi hỏi cùng lượng công việc. Một truy vấn có thể trả về không có kết quả hoặc hàng triệu kết quả; một mảng có thể đã gần được sắp xếp hoặc đảo ngược hoàn toàn; một đồ thị có thể rất thưa hoặc gần đầy đủ. Ngoài kích thước tổng thể, thời gian chạy còn phụ thuộc vào lượng đầu ra, cấu trúc của dữ liệu và một số tham số riêng của bài toán.

**Phân tích nhạy** (sensitive analysis) mô tả chi phí bằng những đại lượng phản ánh các khác biệt đó. Thay vì chỉ viết `T(n)`, ta có thể viết `T(n,z)`, `T(n,I)`, `T(n,r)` hoặc `T(n,m,k)`, trong đó mỗi tham số đo một đặc điểm có ý nghĩa. Cách phân tích này cho biết khi nào thuật toán thực sự nhanh, vì sao hai đầu vào cùng kích thước có thời gian khác nhau, và giới hạn nào chi phối hiệu năng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các loại bảo đảm giúp đánh giá thuật toán theo quy mô đầu vào và điều kiện của bài toán. Bài này phân biệt ba hướng phân tích: nhạy theo kích thước đầu ra, nhạy theo đặc điểm dữ liệu và nhạy theo tham số; đồng thời giải thích cách đọc các cận, chọn tham số phù hợp và tránh nhầm lẫn với phân tích trung bình hoặc kỳ vọng.

## 1. Từ một kích thước `n` đến nhiều đại lượng

Phân tích cơ bản thường biểu diễn thời gian bằng `T(n)`, với `n` là kích thước đầu vào. Cách viết này hữu ích khi các đầu vào cùng kích thước có hành vi tương tự, nhưng có thể bỏ qua thông tin quan trọng.

Với một đầu vào `x`, mô hình có thể biểu diễn chi phí theo các đại lượng được trích từ đầu vào:

\[
T(x)=\mathcal{T}\big(n(x),z(x),\sigma(x),k(x)\big),
\]

trong đó:

- `n`: kích thước đầu vào theo cách đo đã chọn.
- `z`: kích thước đầu ra, chẳng hạn số kết quả được liệt kê.
- `σ`: đặc điểm cấu trúc của dữ liệu, chẳng hạn số nghịch thế hoặc số đoạn đã có thứ tự.
- `k`: tham số của bài toán, chẳng hạn kích thước lời giải cần tìm hoặc số lượng thành phần đặc biệt.

Không phải bài toán nào cũng cần tất cả các tham số. Ta chỉ đưa vào mô hình những đại lượng có ảnh hưởng trực tiếp đến công việc hoặc giúp mô tả sự khác biệt giữa các trường hợp đầu vào.

Một bảo đảm nhạy thường có dạng:

\[
T(x)=O\big(F(n,z,\sigma,k)\big),
\]

và phải nêu rõ miền đầu vào cùng giả định để cận đó đúng. Khi so sánh hai thuật toán, cần so sánh trên cùng một bộ tham số và cùng một mô hình đầu ra.

## 2. Phân tích nhạy theo kích thước đầu ra

Một thuật toán **nhạy theo đầu ra** (output-sensitive) có thời gian phụ thuộc rõ ràng vào số lượng kết quả mà nó phải tạo hoặc báo cáo. Ký hiệu `z` là số phần tử đầu ra. Một dạng bảo đảm thường gặp là:

\[
T(n,z)=O\big(P(n)+z\big),
\]

trong đó `P(n)` là chi phí chuẩn bị hoặc tìm kiếm, còn `z` là chi phí tạo ra `z` kết quả.

Nếu thuật toán phải xuất tường minh `z` phần tử, chỉ riêng việc ghi các phần tử đó đã cần `Ω(z)` thời gian trong mô hình mỗi phần tử đầu ra tốn thời gian hằng số. Vì vậy, một cận có thêm `z` thường phản ánh chi phí không thể tránh khỏi của thao tác báo cáo kết quả.

### Ví dụ 1: báo cáo các phần tử nằm trong một khoảng

Cho mảng đã sắp xếp gồm `n` số và truy vấn khoảng giá trị `[L,R]`. Cần trả về tất cả `z` phần tử nằm trong khoảng đó.

1. Dùng tìm kiếm nhị phân để tìm vị trí đầu tiên có giá trị không nhỏ hơn `L`: `O(log n)`.
2. Duyệt từ vị trí đó cho đến khi giá trị vượt `R`, đồng thời xuất từng phần tử: `O(z)`.

Tổng thời gian:

\[
T(n,z)=O(\log n+z).
\]

Nếu không có phần tử phù hợp, `z=0` và truy vấn vẫn chỉ cần `O(log n)`. Nếu gần như mọi phần tử đều phù hợp, phần xuất kết quả chiếm `Θ(n)` thời gian. Một cận chỉ viết `O(n)` không thể hiện được sự khác biệt này.

### Ví dụ 2: tìm tất cả lần xuất hiện của một mẫu

Cho văn bản dài `n`, mẫu dài `m`, và `z` là số lần mẫu xuất hiện. Thuật toán KMP tiền xử lý mẫu rồi quét văn bản, có thể báo cáo mọi vị trí khớp trong:

\[
T(n,m,z)=O(n+m+z).
\]

Phần `n+m` xử lý văn bản và mẫu; phần `z` ghi ra các vị trí tìm được. Nếu chỉ cần đếm số lần xuất hiện thay vì liệt kê vị trí, chi phí xuất kết quả có thể là `O(1)` và không cần thành phần `z` riêng cho đầu ra.

### Ví dụ 3: bao lồi trong hình học tính toán

Cho `n` điểm trên mặt phẳng và gọi `h` là số đỉnh của bao lồi. Thuật toán Chan là một ví dụ về thuật toán bao lồi nhạy theo đầu ra, đạt cận `O(n log h)` trong mô hình tính toán hình học chuẩn. Khi `h` nhỏ, cận này có thể tốt hơn `O(n log n)`; khi tất cả hoặc gần tất cả điểm đều nằm trên bao lồi, `h` có thể tỷ lệ với `n`.

Điểm cần lưu ý là `h` được xác định bởi chính dữ liệu đầu vào và kích thước kết quả hình học. Đây là bảo đảm nhạy theo đầu ra, không phải bảo đảm trung bình: cận được phát biểu theo `n` và `h` cho từng đầu vào.

## 3. Phân tích nhạy theo đặc điểm dữ liệu

Hai đầu vào cùng có `n` phần tử có thể khác nhau về thứ tự, số giá trị phân biệt, mật độ hoặc cấu trúc. Một thuật toán **thích nghi theo dữ liệu** (data-sensitive hoặc adaptive) có thời gian phụ thuộc vào những đặc điểm đó.

Các đại lượng thường dùng:

| Đặc điểm | Ký hiệu ví dụ | Ý nghĩa |
|---|---:|---|
| Số nghịch thế | `I` | Số cặp `i<j` nhưng `A[i]>A[j]` |
| Số đoạn tăng tự nhiên | `r` | Số run tăng liên tiếp trong dãy |
| Số giá trị phân biệt | `d` | Mức độ lặp lại của dữ liệu |
| Số cạnh đồ thị | `m` | Mật độ kết nối so với số đỉnh `n` |
| Số phần tử khác 0 | `s` | Độ thưa của ma trận hoặc vector |
| Entropy phân bố tần suất | `H` | Mức độ tập trung của tần suất giá trị trong các mô hình có dùng entropy |

Đại lượng được chọn phải có định nghĩa chính xác. Ví dụ, số nghịch thế của dãy là:

\[
I(A)=\left|\{(i,j):i<j,\ A[i]>A[j]\}\right|.
\]

Dãy đã tăng không giảm có `I=0`; dãy đảo ngược gồm các phần tử phân biệt có `I=n(n-1)/2`.

### Ví dụ 1: insertion sort và số nghịch thế

Insertion sort lấy từng phần tử và dịch các phần tử lớn hơn sang phải để chèn nó vào vị trí thích hợp. Mỗi lần dịch một phần tử qua một phần tử nhỏ hơn tương ứng với một nghịch thế bị loại bỏ. Tổng số lần dịch là `I`; mỗi phần tử còn có chi phí kiểm tra và xử lý cơ bản.

Vì vậy, với cách cài đặt chuẩn:

\[
T(n,I)=\Theta(n+I).
\]

- Nếu dãy đã có thứ tự, `I=0`, thời gian là `Θ(n)`.
- Nếu dãy gần có thứ tự và `I=O(n)`, thời gian là `O(n)`.
- Nếu dãy đảo ngược với các phần tử phân biệt, `I=Θ(n²)`, thời gian là `Θ(n²)`.

Phân tích chỉ theo `n` sẽ cho cận xấu nhất `O(n²)`. Cận `Θ(n+I)` giải thích chính xác hơn vì sao insertion sort hoạt động tốt trên dữ liệu gần có thứ tự.

### Ví dụ 2: sắp xếp theo số đoạn tăng

Một **run** là một đoạn liên tiếp đã có thứ tự tăng. Gọi `r` là số run tự nhiên của dãy. Nếu nhận diện các run trong `O(n)` rồi gộp chúng theo một lịch cân bằng, mỗi tầng gộp xử lý tổng cộng `O(n)` phần tử và có `O(log r)` tầng. Khi đó:

\[
T(n,r)=O(n\log r).
\]

Nếu `r=1`, dãy đã tăng và việc nhận diện run chỉ cần `O(n)`. Nếu mỗi phần tử gần như tạo thành một run riêng, `r=Θ(n)` và cận trở thành `O(n log n)`. Đây là ví dụ về thuật toán khai thác cấu trúc sẵn có của dữ liệu.

### Ví dụ 3: đồ thị thưa và đồ thị dày

Với đồ thị có `n` đỉnh và `m` cạnh, duyệt BFS hoặc DFS bằng danh sách kề có thời gian `O(n+m)`. Nếu đồ thị thưa, `m=O(n)`, thời gian là `O(n)`. Nếu đồ thị dày, `m=Θ(n²)`, thời gian có thể là `O(n²)`.

Ở đây `m` là tham số cấu trúc của đầu vào. Chỉ viết `O(n²)` sẽ đúng trong trường hợp tổng quát nhưng che mất lợi ích của biểu diễn và thuật toán trên đồ thị thưa.

## 4. Phân tích nhạy theo tham số của bài toán

Một bài toán có thể có một tham số nhỏ `k` dù kích thước đầu vào tổng thể `n` rất lớn. Phân tích tham số (parameterized analysis) biểu diễn thời gian theo cả `n` và `k`:

\[
T(n,k).
\]

Trong thuật toán tham số hóa, mục tiêu quan trọng là tìm thuật toán có thời gian:

\[
T(n,k)=O(f(k)n^c),
\]

trong đó `f(k)` là hàm chỉ phụ thuộc `k`, còn số mũ `c` là hằng số không phụ thuộc `k`. Thuật toán có dạng này được gọi là **fixed-parameter tractable (FPT)** theo tham số `k`.

Một dạng yếu hơn là:

\[
T(n,k)=O(n^{f(k)}),
\]

được gọi là thuộc lớp **XP** theo `k`. Với mỗi giá trị `k` cố định, thời gian là đa thức theo `n`, nhưng bậc đa thức có thể tăng theo `k`. FPT kiểm soát số mũ của `n` độc lập với tham số; XP thì không.

### Ví dụ: Vertex Cover theo kích thước lời giải `k`

Trong bài toán Vertex Cover, đầu vào là đồ thị `G=(V,E)` và số nguyên `k`. Ta hỏi có thể chọn tối đa `k` đỉnh sao cho mỗi cạnh có ít nhất một đầu mút được chọn hay không.

Chọn một cạnh `(u,v)`. Mọi vertex cover phải chọn `u` hoặc `v` (hoặc cả hai). Ta có thể phân nhánh:

1. Chọn `u`, xóa `u` cùng các cạnh kề và giảm ngân sách còn `k-1`.
2. Chọn `v`, xóa `v` cùng các cạnh kề và giảm ngân sách còn `k-1`.

Cây tìm kiếm có độ sâu tối đa `k` và nhiều nhất `2^k` lá (tổng số nút cũng là `O(2^k)`). Nếu mỗi nút xử lý đồ thị trong `O(n+m)`, thuật toán có cận:

\[
T(n,m,k)=O(2^k(n+m)).
\]

Đây là FPT theo `k`: số mũ của kích thước đồ thị không phụ thuộc `k`, còn ảnh hưởng của tham số nằm trong hệ số `2^k`. Khi `k` nhỏ, thuật toán có thể xử lý đồ thị lớn; khi `k` tăng, thành phần `2^k` tăng nhanh và có thể trở thành yếu tố chi phối.

## 5. Ba loại nhạy khác nhau

Các khái niệm output-sensitive, data-sensitive và parameter-sensitive có thể cùng xuất hiện trong một bài toán, nhưng chúng đo những điều khác nhau.

| Loại phân tích | Tham số điển hình | Câu hỏi được trả lời |
|---|---|---|
| Nhạy theo đầu ra | `z`, `h` | Phải tạo hoặc báo cáo bao nhiêu kết quả? |
| Nhạy theo dữ liệu | `I`, `r`, `m`, `d`, `s` | Đầu vào có cấu trúc gì giúp hoặc cản trở thuật toán? |
| Nhạy theo tham số | `k`, số chiều, số lỗi cho phép | Một phần nhỏ nào của bài toán quyết định độ khó? |

Ví dụ, trong bài toán báo cáo các cạnh vi phạm một điều kiện, `z` có thể là số cạnh được xuất; `m` là tổng số cạnh đầu vào; `k` có thể là số đỉnh cần xóa để làm đồ thị thỏa tính chất. Một cận tổng quát có thể chứa nhiều tham số, nhưng cần tránh đưa vào các đại lượng không có vai trò thực sự trong thuật toán.

Đặc biệt, ký hiệu `k` có thể được dùng cho kích thước đầu ra trong tài liệu này nhưng lại là tham số của bài toán ở tài liệu khác. Luôn định nghĩa ký hiệu ngay khi xuất hiện; đừng suy ra ý nghĩa chỉ từ chữ cái.

## 6. Phân biệt bảo đảm nhạy với trung bình, kỳ vọng và khấu hao

Một cận nhạy theo dữ liệu không tự động là cận trung bình. Nếu thuật toán có thời gian `O(n+I)` với `I` là số nghịch thế của chính đầu vào, đó là bảo đảm theo đặc điểm từng đầu vào. Không cần giả định dữ liệu được lấy ngẫu nhiên.

Ngược lại:

- **Phân tích trung bình (average-case):** lấy trung bình thời gian trên một tập đầu vào theo một phân phối hoặc mô hình đã nêu.
- **Phân tích kỳ vọng (expected):** tính kỳ vọng của thời gian hoặc số thao tác do ngẫu nhiên trong thuật toán hoặc dữ liệu.
- **Phân tích khấu hao (amortized):** chặn tổng chi phí của một chuỗi thao tác, rồi suy ra chi phí trung bình trên mỗi thao tác trong mọi chuỗi hợp lệ theo mô hình.
- **Phân tích nhạy (sensitive):** biểu diễn chi phí theo một hoặc nhiều thuộc tính của đầu vào, đầu ra hay tham số bài toán.

Các phương pháp này có thể kết hợp. Ví dụ, một thuật toán ngẫu nhiên có thể có thời gian kỳ vọng phụ thuộc vào kích thước đầu ra; một cấu trúc dữ liệu thích nghi có thể có cận khấu hao phụ thuộc số lần thay đổi trạng thái.

## 7. Cách xây dựng một bảo đảm nhạy

Để đưa ra một cận có ý nghĩa, trước tiên cần xác định đại lượng nhạy phản ánh công việc thật sự:

1. **Chọn kích thước nền:** xác định `n` là số phần tử, số bit, số đỉnh, số cạnh hay độ dài văn bản.
2. **Xác định đầu ra:** nếu phải liệt kê kết quả, gọi `z` là số phần tử được xuất; nếu chỉ trả một giá trị tổng hợp, không nhất thiết phải có thành phần `z`.
3. **Tìm cấu trúc dữ liệu quan trọng:** ví dụ số nghịch thế `I`, số run `r`, số cạnh `m`, số giá trị phân biệt `d` hoặc số phần tử khác 0 `s`.
4. **Xác định tham số bài toán:** chọn `k` nếu có một đại lượng nhỏ chi phối cấu trúc tìm kiếm hoặc lời giải.
5. **Đếm công việc theo từng phần:** tiền xử lý, duyệt, chuyển trạng thái, tìm kiếm, và xuất kết quả.
6. **Viết cận theo các tham số:** chẳng hạn `O(log n+z)`, `Θ(n+I)` hoặc `O(f(k)n^c)`.
7. **Nêu giả định:** cấu trúc đầu vào, cách biểu diễn, mô hình thao tác, điều kiện về phân phối nếu có, và đầu ra được liệt kê hay nén.
8. **Kiểm tra trường hợp biên:** `z=0`, dữ liệu đã có thứ tự, đồ thị rỗng/thưa, hoặc `k=0` có thể làm thay đổi chi phí nền.

Một cận tốt phải vừa đúng vừa giải thích được nguồn gốc của từng thành phần. Nếu `z` xuất hiện vì phải xuất kết quả, hãy chỉ rõ chi phí đó. Nếu `I` xuất hiện vì mỗi nghịch thế gây ra một lần dịch, hãy chứng minh mối liên hệ. Nếu `k` xuất hiện trong số mũ của một hàm, hãy phân biệt FPT với XP.

## 8. So sánh hai thuật toán bằng nhiều tham số

Giả sử hai thuật toán giải cùng một bài toán:

\[
T_A(n,z)=O(n+z),\qquad
T_B(n,z)=O(n\log n).
\]

Không thể kết luận thuật toán nào luôn nhanh hơn chỉ từ hai biểu thức mà không xét miền giá trị của `z` và chi phí ẩn. Nếu `z` nhỏ, cận của `T_A` gần tuyến tính; nếu `z=Θ(n)`, cận trên được nêu cho `T_A` là `O(n)`, còn cận trên được nêu cho `T_B` là `O(n log n)`. Đây là bảo đảm tiệm cận khác nhau, nhưng các cận trên riêng lẻ không xác định chính xác thời gian thực tế; hằng số và cách triển khai vẫn quan trọng. Khi `z` lớn hơn `n` trong một bài toán cho phép nhiều kết quả trên mỗi phần tử, thành phần đầu ra càng quan trọng.

Tương tự, thuật toán `O(2^k n)` có thể phù hợp khi `k` rất nhỏ, trong khi thuật toán `O(n^3)` ổn định hơn khi `k` lớn. So sánh thực tế cần xem `n`, `k`, phân phối đầu vào, hằng số ẩn và giới hạn bộ nhớ.

Không nên bỏ các tham số để ép kết quả thành một hàm duy nhất nếu quan hệ giữa chúng chưa được chứng minh. Chẳng hạn, chỉ khi biết `z≤n` mới có thể đơn giản hóa `O(n+z)` thành `O(n)`; điều đó vẫn đúng về mặt cận nhưng làm mất thông tin nhạy theo đầu ra.

## 9. Những nhầm lẫn thường gặp

**Gọi mọi cận có nhiều tham số là output-sensitive.** Chỉ những tham số biểu diễn kích thước hoặc lượng đầu ra mới thuộc phân tích nhạy theo đầu ra. `I` là đặc điểm dữ liệu; `k` có thể là tham số cấu trúc.

**Nhầm `z` với kích thước đầu vào.** Một thuật toán có thể nhận `n` phần tử nhưng chỉ xuất `z` kết quả. Hai đại lượng này phải được giữ riêng nếu chúng không luôn cùng bậc.

**Bỏ chi phí xuất kết quả.** Nếu phải ghi tường minh `z` phần tử, cận thời gian không thể nhỏ hơn `Ω(z)` trong mô hình xuất từng phần tử.

**Cho rằng dữ liệu gần có thứ tự đồng nghĩa với đầu vào ngẫu nhiên.** Số nghịch thế nhỏ là thuộc tính của một đầu vào cụ thể; nó không phải giả định phân phối xác suất.

**Nhầm FPT với XP.** `f(k)n^c` có số mũ `c` độc lập với `k`; `n^{f(k)}` có số mũ phụ thuộc `k`.

**Bỏ qua cách mã hóa tham số.** Một thuật toán đa thức theo giá trị số `W` có thể không đa thức theo số bit dùng để biểu diễn `W`. Cần nói rõ kích thước đầu vào đo theo giá trị hay độ dài mã hóa.

**Đưa tham số vào công thức nhưng không giải thích.** Mỗi đại lượng như `I`, `r`, `m`, `z` hoặc `k` cần có định nghĩa và mối liên hệ với số thao tác.

## 10. Quy trình đọc một bảo đảm nhạy

Khi gặp một cận thời gian phụ thuộc nhiều đại lượng, hãy hỏi:

1. `n` đo kích thước nào và có bao gồm toàn bộ dữ liệu đầu vào không?
2. `z` là số kết quả được báo cáo hay chỉ là một tham số nội bộ?
3. Các đại lượng như `I`, `r`, `m`, `d` được tính từ đặc điểm nào của dữ liệu?
4. `k` là tham số lời giải, số chiều hay một đại lượng khác?
5. Cận là worst-case theo các tham số, trung bình theo phân phối, kỳ vọng do ngẫu nhiên hay khấu hao trên một chuỗi thao tác?
6. Thuật toán có phải xuất tường minh đầu ra hay có thể trả về dạng nén?
7. Có quan hệ nào giữa các tham số cho phép rút gọn biểu thức không?
8. Kết luận có tính đến chi phí tiền xử lý, bộ nhớ và biểu diễn dữ liệu không?

Phân tích nhạy giúp thay một nhãn độ phức tạp chung bằng mô hình phản ánh sát hơn lượng công việc thực tế. Kích thước đầu ra cho biết chi phí báo cáo; đặc điểm dữ liệu cho biết thuật toán khai thác được cấu trúc nào; tham số bài toán cho biết phần nào của đầu vào chi phối độ khó. Khi định nghĩa rõ từng đại lượng và nêu đúng giả định, ta có thể đánh giá thuật toán chính xác hơn và chọn giải pháp phù hợp với miền dữ liệu cần xử lý.
