# Chuẩn hóa cách ký hiệu trước khi so sánh hai thuật toán

Hai thuật toán chỉ có thể được so sánh công bằng khi các biểu thức chi phí của chúng cùng nói về một bài toán, một loại đầu vào, một thước đo kích thước và một mô hình tính toán. Nếu một phân tích dùng `n` để chỉ số phần tử, còn phân tích kia dùng `n` để chỉ giá trị số nguyên được mã hóa, các ký hiệu trông giống nhau nhưng mô tả hai đại lượng khác nhau. Tương tự, so sánh trường hợp xấu nhất với trường hợp trung bình hoặc so sánh số từ với số bit có thể dẫn đến kết luận sai.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc chuẩn hóa ký hiệu là bước cần thiết để những kết quả đó có thể đặt cạnh nhau. Bài học này trình bày cách thống nhất thước đo đầu vào, cách mã hóa, mô hình chi phí, phạm vi phân tích và ký pháp trước khi đưa ra kết luận về thuật toán.

## 1. Vì sao phải chuẩn hóa ký hiệu?

Một biểu thức như `O(n log n)` không tự mô tả đầy đủ một thuật toán. Muốn hiểu và so sánh, ta cần biết:

- `n` đo đại lượng nào: số phần tử, số ký tự, số đỉnh, số bit hay giá trị của một số nguyên?
- Đầu vào thuộc miền nào và có những ràng buộc gì?
- Đang xét thời gian, bộ nhớ, số phép so sánh, số lần truy cập hay số khối I/O?
- Kết quả là trường hợp tốt nhất, xấu nhất, trung bình hay khấu hao?
- Các phép toán được tính theo mô hình RAM, word-RAM, mô hình bit hay mô hình khác?
- Cả hai thuật toán có giải cùng một đặc tả và phải trả về cùng loại kết quả không?

Nếu những yếu tố này chưa thống nhất, việc so sánh bậc tăng trưởng có thể không có ý nghĩa. Ví dụ, `O(n)` theo số phần tử không thể so trực tiếp với `O(b)` theo số bit của một khóa nếu chưa chỉ ra quan hệ giữa `n` và `b`.

Chuẩn hóa không có nghĩa là ép mọi bài toán vào một biến duy nhất. Với đồ thị, cần giữ cả số đỉnh `V` và số cạnh `E` nếu không có giả định liên hệ giữa chúng. Với dữ liệu nhiều trường, có thể phải dùng vector kích thước hoặc một tổng kích thước. Điều quan trọng là định nghĩa rõ từng biến và dùng cùng quy ước trong mọi biểu thức.

## 2. Bước đầu tiên: xác định cùng bài toán và cùng miền đầu vào

Trước khi so sánh hiệu quả, hãy kiểm tra hai thuật toán có giải cùng một bài toán hay không. Đặc tả cần thống nhất:

1. Đầu vào gồm những thành phần nào và mỗi thành phần có ý nghĩa gì?
2. Điều kiện hợp lệ và giới hạn giá trị là gì?
3. Đầu ra phải thỏa mãn thuộc tính nào?
4. Có cho phép đầu vào rỗng, phần tử trùng lặp, dữ liệu âm hoặc trường hợp không có lời giải không?
5. Có yêu cầu tác động phụ nào, chẳng hạn giữ nguyên đầu vào hay sắp xếp tại chỗ không?

Một thuật toán sắp xếp tại chỗ và một thuật toán tạo ra mảng mới có thể cùng trả về dãy đã sắp xếp, nhưng yêu cầu bộ nhớ và tác động phụ khác nhau. Một thuật toán tìm kiếm trả về bất kỳ vị trí trùng khớp cũng không hoàn toàn tương đương với thuật toán phải trả về vị trí đầu tiên. Chỉ so sánh thời gian sau khi xác nhận cả hai đáp ứng cùng hợp đồng.

Miền đầu vào cũng ảnh hưởng đến độ phức tạp. Thuật toán A có thể yêu cầu mảng đã sắp xếp, trong khi thuật toán B xử lý mảng bất kỳ. Nếu phải sắp xếp trước khi chạy A, cần tính chi phí tiền xử lý khi so sánh toàn bộ quy trình. Nếu nhiều truy vấn cùng dùng một mảng, chi phí sắp xếp có thể được phân bổ qua các truy vấn; nếu chỉ có một truy vấn, chi phí này có thể chi phối.

## 3. Định nghĩa kích thước đầu vào bằng ký hiệu nhất quán

Kích thước đầu vào là đại lượng dùng làm biến độc lập trong hàm chi phí. Cần chọn thước đo phù hợp với cấu trúc dữ liệu và cách biểu diễn.

| Loại dữ liệu | Ký hiệu thường dùng | Ý nghĩa cần ghi rõ |
|---|---|---|
| Mảng hoặc danh sách | `n` | Số phần tử |
| Chuỗi | `n` hoặc `L` | Số ký tự, byte hoặc đơn vị mã hóa |
| Đồ thị | `V`, `E` | Số đỉnh và số cạnh |
| Ma trận | `r`, `c` | Số hàng và số cột; đôi khi dùng `n × n` |
| Số nguyên lớn | `b` hoặc `L` | Số bit trong biểu diễn đầu vào |
| Tập nhiều chuỗi | `N`, `L_total` | Số chuỗi và tổng số ký tự hoặc byte |
| Tệp dữ liệu | `B`, `M` | Số khối I/O và số phần tử mỗi khối, theo mô hình ngoài bộ nhớ |

Không nên dùng cùng một ký hiệu cho những đại lượng khác nhau trong cùng một lập luận nếu không định nghĩa lại rõ ràng. Một quy ước phổ biến là dùng `n` cho số phần tử hoặc kích thước tổng thể, `m` cho số cạnh hay số phần tử phụ, và `b` cho độ dài bit. Với đồ thị, dùng `V` và `E` giúp người đọc nhận ra ngay hai tham số độc lập.

### 3.1. Kích thước số học khác với giá trị số

Với số nguyên dương `N`, độ dài biểu diễn nhị phân là:

\[
b=\lfloor\log_2 N\rfloor+1.
\]

Do đó, `N` có thể lớn theo cấp số mũ so với `b`. Một thuật toán thực hiện `Θ(N)` vòng lặp có thời gian tuyến tính theo giá trị `N`, nhưng là thời gian mũ theo độ dài biểu diễn `b`, bởi `N` có thể gần `2^b`.

Ví dụ, nếu đầu vào là số nguyên `N` được ghi bằng nhị phân, độ dài đầu vào chỉ tăng thêm một bit khi giá trị lớn gần gấp đôi. Một vòng lặp chạy từ `1` đến `N` không phải là thuật toán tuyến tính theo kích thước đầu vào theo nghĩa bit.

Khi so sánh hai thuật toán trên số nguyên lớn, hãy thống nhất đang dùng:

- Giá trị số `N`, nếu bài toán hoặc mô hình quy định chi phí theo giá trị.
- Độ dài bit `b`, nếu kích thước đầu vào được đo theo số bit cần đọc và lưu.

Với các thuật toán số học chính xác, độ dài bit thường là thước đo quan trọng vì phép cộng, nhân và chia số lớn có chi phí phụ thuộc vào số bit của toán hạng.

### 3.2. Chuỗi và dữ liệu có mã hóa biến độ dài

Với chuỗi, `n` có thể là số ký tự Unicode, số byte UTF-8 hoặc số đơn vị mã hóa UTF-16. Ba đại lượng này không luôn bằng nhau. Một thuật toán duyệt từng byte có thể có số bước tỷ lệ với số byte; thuật toán xử lý từng điểm mã Unicode có thể cần giải mã và bước theo ranh giới ký tự.

Khi so sánh hai thuật toán xử lý văn bản, cần nói rõ dữ liệu đã giải mã thành chuỗi hay vẫn ở dạng byte. Nếu một thuật toán tính theo số byte và thuật toán kia tính theo số ký tự, phải chuyển chúng về một thước đo chung hoặc nêu quan hệ giữa hai kích thước trong tập dữ liệu đang xét.

## 4. Chuẩn hóa đầu vào nhiều tham số

Không phải bài toán nào cũng có một biến kích thước duy nhất. Với đồ thị, thời gian có thể phụ thuộc đồng thời vào số đỉnh `V` và số cạnh `E`. Với ma trận, thời gian có thể phụ thuộc vào số hàng `r` và số cột `c`.

Ví dụ, duyệt toàn bộ danh sách kề của đồ thị có thời gian:

\[
T(V,E)=\Theta(V+E).
\]

Nếu đồ thị có `V` đỉnh và `E` cạnh, không thể luôn thay `V+E` bằng `V` mà không nêu giả định về `E`. Với đồ thị đơn vô hướng, `E=O(V^2)`; với đồ thị liên thông thưa, thường có `E=O(V)`. Hai miền này cho các cách rút gọn khác nhau.

Một số quan hệ thường gặp:

| Cấu trúc | Quan hệ giữa tham số | Hệ quả khi rút gọn |
|---|---|---|
| Đồ thị đơn vô hướng | `E ≤ V(V-1)/2` | `E = O(V²)` |
| Đồ thị liên thông | `E ≥ V-1` | `V = O(E)` khi `V ≥ 2` |
| Ma trận vuông | `r = c = n` | Số phần tử là `n²` |
| Mảng gồm `n` số, mỗi số tối đa `b` bit | Tổng độ dài biểu diễn tối đa tỷ lệ `n b` | Có thể dùng `n` và `b`, hoặc tổng bit `L_total` |

Khi không có ràng buộc đủ mạnh, giữ biểu thức nhiều biến. Nếu muốn đưa về một biến, hãy định nghĩa biến tổng thể và chứng minh biểu thức mới tương đương trong miền đầu vào đã nêu.

### 4.1. Ví dụ đồ thị thưa và đồ thị dày

Xét thuật toán duyệt tất cả thành phần liên thông bằng danh sách kề. Thời gian là `Θ(V+E)`.

- Với đồ thị thưa có `E=Θ(V)`, thời gian rút gọn thành `Θ(V)`.
- Với đồ thị dày có `E=Θ(V²)`, thời gian rút gọn thành `Θ(V²)`.

Không có mâu thuẫn giữa hai kết quả. Chúng áp dụng cho hai họ đầu vào khác nhau. Nếu một báo cáo chỉ ghi `O(V²)` còn báo cáo khác ghi `O(V+E)`, có thể cả hai đều đúng nhưng mức độ chi tiết và giả định khác nhau. Muốn so sánh công bằng, hãy đưa cả hai về cùng dạng hoặc nêu rõ miền đồ thị.

## 5. Thống nhất mô hình chi phí và đơn vị đo

Sau khi xác định kích thước, cần thống nhất mô hình dùng để đếm chi phí. Một số lựa chọn phổ biến:

- **Mô hình RAM hoặc word-RAM:** Các phép toán cơ bản trên giá trị vừa trong một từ và truy cập một ô nhớ được tính theo quy tắc của mô hình.
- **Mô hình bit:** Chi phí được tính theo số bit phải xử lý; phù hợp với số nguyên lớn và dữ liệu có độ dài biến thiên.
- **Mô hình I/O:** Tính số khối dữ liệu đọc hoặc ghi giữa bộ nhớ trong và bộ nhớ ngoài.
- **Mô hình cache:** Xem xét số lần truyền khối giữa các tầng bộ nhớ.
- **Mô hình song song:** Có thể xét tổng công việc, độ sâu và số bộ xử lý.

Nếu thuật toán A được phân tích theo số phép toán từ máy, còn thuật toán B theo số phép toán bit, hai hàm chi phí chưa ở cùng đơn vị. Cần chuyển chúng về cùng mô hình hoặc mô tả rõ cách quy đổi.

Ví dụ, nếu một số nguyên có `b` bit và từ máy rộng `w` bit, nó cần khoảng `⌈b/w⌉` từ. Một phép so sánh hoặc cộng trên số nhiều từ không nhất thiết là `O(1)` theo số thao tác từ. Nếu phân tích B tính chi phí theo `b`, còn A giả định mọi khóa vừa trong một từ, cần kiểm tra giả định này trước khi so sánh.

## 6. Thống nhất loại phân tích: tốt nhất, xấu nhất, trung bình và khấu hao

Ngay cả khi hai hàm cùng dùng một biến `n`, chúng vẫn không thể so sánh trực tiếp nếu nói về những trường hợp khác nhau.

| Loại phân tích | Nội dung | Điều kiện cần nêu |
|---|---|---|
| Tốt nhất | Ít thao tác nhất trên đầu vào kích thước `n` | Tập đầu vào hợp lệ và trường hợp đạt cực tiểu |
| Xấu nhất | Nhiều thao tác nhất trên đầu vào kích thước `n` | Tập đầu vào hợp lệ và trường hợp đạt cực đại |
| Trung bình | Số thao tác kỳ vọng | Phân phối xác suất trên đầu vào |
| Khấu hao | Chi phí trung bình trên một chuỗi thao tác | Mọi chuỗi thao tác hợp lệ và cách tính chi phí khấu hao |

Không thể kết luận một thuật toán có chi phí trung bình thấp hơn thuật toán khác nếu hai kỳ vọng được tính trên hai phân phối đầu vào khác nhau. Tương tự, cận khấu hao không phải là thời gian chạy trung bình theo một phân phối ngẫu nhiên; nó là bảo đảm về chi phí trên chuỗi thao tác theo phương pháp phân tích.

Khi so sánh, hãy viết đầy đủ chẳng hạn “thời gian xấu nhất theo số phần tử `n`” hoặc “số phép so sánh kỳ vọng với khóa được tìm phân bố đều”. Cách ghi này ngăn việc vô tình so sánh những đại lượng khác bản chất.

## 7. Thống nhất ký pháp tiệm cận

Ký pháp tiệm cận mô tả tốc độ tăng trưởng khi kích thước đầu vào đủ lớn. Ba ký hiệu thường dùng là `O`, `Ω` và `Θ`.

Với các hàm không âm từ một ngưỡng nào đó:

- `f(n) = O(g(n))` nếu tồn tại hằng số `c > 0` và `n₀` sao cho `f(n) ≤ c g(n)` với mọi `n ≥ n₀`.
- `f(n) = Ω(g(n))` nếu tồn tại hằng số `c > 0` và `n₀` sao cho `f(n) ≥ c g(n)` với mọi `n ≥ n₀`.
- `f(n) = Θ(g(n))` nếu tồn tại hai hằng số `c₁, c₂ > 0` và `n₀` sao cho `c₁g(n) ≤ f(n) ≤ c₂g(n)` với mọi `n ≥ n₀`.

`O` là cận trên tiệm cận, `Ω` là cận dưới tiệm cận, còn `Θ` là cận chặt khi cả cận trên và cận dưới cùng bậc. Không nên dùng `O` như thể nó luôn là tốc độ tăng trưởng chính xác. Nếu đã chứng minh được cận chặt, `Θ` truyền đạt thông tin đầy đủ hơn.

### 7.1. Bỏ hằng số và số hạng bậc thấp theo cùng quy tắc

Với `f(n)=7n²+4n+20`, ta có:

\[
f(n)=\Theta(n^2).
\]

Khi chuẩn hóa hai biểu thức, hãy bỏ hằng số nhân và số hạng bậc thấp theo cùng quy tắc. Ví dụ `3n²+2n` và `100n²+9n+1` đều thuộc `Θ(n²)`. Điều này cho biết chúng có cùng bậc tăng trưởng, không có nghĩa thời gian chạy thực tế bằng nhau.

### 7.2. Cơ số của logarit

Với các cơ số cố định `a,b > 1`:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Hệ số `1/log_b a` là hằng số, nên `log_a n = Θ(log_b n)`. Do đó, trong ký pháp tiệm cận có thể viết `Θ(log n)` mà không ghi cơ số nếu quy ước đã rõ. Trong phép tính số cụ thể hoặc benchmark, cơ số và hằng số vẫn có thể quan trọng.

### 7.3. Chuẩn hóa biểu thức trước khi xếp hạng

Một thứ tự tăng trưởng thường gặp với `n` đủ lớn là:

\[
1 \prec \log n \prec n \prec n\log n \prec n^2 \prec n^3 \prec 2^n \prec n!.
\]

Ký hiệu `f \prec g` ở đây diễn đạt rằng `f(n)/g(n) → 0` khi `n → ∞`. Đây là cách so sánh tốc độ tăng trưởng, không phải thứ tự thời gian thực cho mọi kích thước nhỏ.

## 8. Chuẩn hóa bộ nhớ và phạm vi chi phí

So sánh thời gian mà bỏ qua bộ nhớ có thể không phản ánh yêu cầu thực tế. Cần thống nhất đang đo:

- **Bộ nhớ đầu vào:** Dung lượng dùng để lưu dữ liệu được cung cấp.
- **Bộ nhớ phụ:** Dung lượng thêm mà thuật toán cần trong quá trình chạy.
- **Tổng bộ nhớ:** Bộ nhớ đầu vào, đầu ra và bộ nhớ phụ theo phạm vi đã quy định.
- **Số từ hoặc số bit:** Đơn vị đo dung lượng.
- **Bộ nhớ cực đại đồng thời:** Dung lượng lớn nhất được sử dụng tại một thời điểm, nếu đây là chỉ tiêu cần đánh giá.

Ví dụ, một thuật toán sắp xếp tại chỗ có thể dùng `O(1)` từ phụ ngoài vùng dữ liệu, trong khi thuật toán khác dùng `O(n)` từ phụ. Nếu báo cáo một thuật toán tính cả mảng đầu vào còn thuật toán kia chỉ tính bộ nhớ phụ, hai con số không thể so sánh trực tiếp.

Với thuật toán đệ quy, cần nói rõ có tính ngăn xếp lời gọi hay không. Một thuật toán có `O(1)` biến phụ trong mỗi lời gọi nhưng độ sâu đệ quy `O(n)` vẫn có thể dùng `O(n)` từ cho ngăn xếp.

## 9. Quy trình chuẩn hóa để so sánh hai thuật toán

Có thể dùng quy trình sau mỗi khi đặt hai biểu thức chi phí cạnh nhau:

1. **Cùng đặc tả:** Xác nhận cả hai thuật toán trả lời cùng câu hỏi và đáp ứng cùng điều kiện đầu vào, đầu ra.
2. **Cùng miền đầu vào:** Ghi rõ giới hạn, cấu trúc, phân phối hoặc giả định như dữ liệu đã sắp xếp, đồ thị thưa hay dày.
3. **Cùng thước đo:** Định nghĩa `n`, `m`, `V`, `E`, `b` hoặc tổng kích thước; không dùng một ký hiệu mơ hồ.
4. **Cùng cách mã hóa:** Xác định số phần tử, số ký tự, số byte, số bit hoặc số từ đang được đo.
5. **Cùng mô hình:** Thống nhất phép toán đơn vị và chi phí truy cập bộ nhớ, số học, I/O hoặc giao tiếp.
6. **Cùng loại trường hợp:** So sánh xấu nhất với xấu nhất, trung bình với trung bình trên cùng phân phối, hoặc khấu hao với khấu hao.
7. **Cùng tài nguyên:** Đặt thời gian cạnh thời gian và bộ nhớ cạnh bộ nhớ; nêu rõ đơn vị.
8. **Rút gọn có điều kiện:** Dùng quan hệ giữa các tham số chỉ khi giả định đó đã được công bố.
9. **Diễn giải đúng ký pháp:** Phân biệt cận trên, cận dưới và cận chặt; bỏ hằng số theo cùng quy tắc.
10. **Bổ sung thực nghiệm khi cần:** Nếu mục tiêu là thời gian trên một hệ thống cụ thể, benchmark cả hai với cùng dữ liệu và điều kiện.

## 10. Ví dụ tổng hợp

### 10.1. So sánh hai thuật toán sắp xếp

Giả sử hai thuật toán cùng sắp xếp mảng `A` có `n` số nguyên, mỗi số vừa trong một từ máy. Cả hai đều phải trả về một hoán vị không giảm của đầu vào. Ta xét thời gian xấu nhất theo word-RAM và bộ nhớ phụ tính bằng số từ.

Giả sử phân tích cho kết quả:

\[
T_A(n)=\Theta(n^2),\qquad T_B(n)=\Theta(n\log n).
\]

Vì cả hai dùng cùng biến `n`, cùng miền đầu vào, cùng mô hình và cùng loại trường hợp, có thể kết luận B có tốc độ tăng trưởng thời gian tốt hơn khi `n` đủ lớn. Nếu A dùng `Θ(1)` từ phụ còn B dùng `Θ(n)` từ phụ, thì B có lợi thế về thời gian nhưng cần nhiều bộ nhớ hơn.

Kết luận tiệm cận chưa quyết định thuật toán nào nhanh hơn với mọi kích thước. Hằng số, chi phí khởi tạo, cache và cấu trúc dữ liệu có thể khiến A phù hợp hơn cho mảng nhỏ. Muốn chọn cách cài đặt cho một miền kích thước cụ thể, cần đo thực nghiệm trong điều kiện tương ứng.

### 10.2. So sánh thuật toán trên đồ thị

Giả sử hai thuật toán cùng xử lý toàn bộ đồ thị bằng danh sách kề:

\[
T_A(V,E)=\Theta(V+E),\qquad
T_B(V,E)=\Theta((V+E)\log V).
\]

Hai biểu thức đã cùng dùng `V` và `E`, cùng đơn vị thao tác và cùng phạm vi xử lý. Vì `log V` tăng chậm nhưng không bị chặn, cận của B có thêm hệ số tiệm cận `log V` so với A. Với đồ thị thưa liên thông `E=Θ(V)`, hai biểu thức lần lượt là `Θ(V)` và `Θ(V log V)`. Với đồ thị dày `E=Θ(V²)`, chúng lần lượt là `Θ(V²)` và `Θ(V² log V)`.

Không nên chỉ thay `E` bằng `V²` nếu mục tiêu là đánh giá đồ thị thưa. Hãy chọn miền đầu vào phù hợp với hệ thống cần phục vụ.

### 10.3. So sánh thuật toán xử lý số nguyên

Giả sử đầu vào là số nguyên dương `N` được mã hóa nhị phân, có độ dài `b=⌊log₂N⌋+1` bit. Thuật toán A lặp `N` lần; thuật toán B thực hiện một số thao tác đa thức theo `b`, chẳng hạn `O(b²)` thao tác bit.

Theo giá trị số, A có thời gian `Θ(N)`. Theo kích thước biểu diễn, vì `N` có thể gần `2^b`, trường hợp xấu nhất của A là `Θ(2^b)`. B có thời gian `O(b²)` theo mô hình bit. Nếu chỉ ghi A là `O(n)` và B là `O(n²)` mà không định nghĩa `n`, ta có thể vô tình xếp hạng ngược hai thuật toán.

## 11. Bảng kiểm trước khi công bố kết luận

| Câu hỏi | Đã chuẩn hóa? |
|---|---|
| Hai thuật toán giải cùng đặc tả? | Đầu vào, đầu ra và điều kiện hợp lệ giống nhau |
| Biến kích thước được định nghĩa? | Số phần tử, bit, byte, đỉnh, cạnh... |
| Cách mã hóa đã rõ? | Nhị phân, thập phân, UTF-8, số từ... |
| Có nhiều tham số? | Giữ các biến độc lập hoặc nêu quan hệ giữa chúng |
| Mô hình chi phí giống nhau? | RAM, word-RAM, bit, I/O, cache... |
| Loại phân tích giống nhau? | Tốt nhất, xấu nhất, trung bình hoặc khấu hao |
| Tài nguyên và đơn vị giống nhau? | Thời gian, bộ nhớ, phép so sánh, khối I/O... |
| Ký pháp được dùng đúng? | `O`, `Ω`, `Θ` theo ý nghĩa cận tương ứng |
| Hằng số và số hạng thấp được xử lý nhất quán? | Quy tắc rút gọn giống nhau |
| Có cần benchmark? | Dùng cùng dữ liệu và môi trường nếu cần kết luận thực tế |

Nếu một câu trả lời còn mơ hồ, hãy ghi rõ giả định trước khi so sánh. Một kết luận có điều kiện nhưng chính xác hữu ích hơn một thứ hạng không nêu rõ phạm vi áp dụng.

## 12. Kết luận

Muốn so sánh hai thuật toán, trước tiên phải chuẩn hóa bài toán, miền đầu vào, thước đo kích thước, cách mã hóa, mô hình chi phí, loại phân tích và đơn vị tài nguyên. Ký hiệu `n` chỉ có ý nghĩa khi được định nghĩa; với đầu vào nhiều tham số, cần giữ các biến như `V` và `E` cho đến khi có giả định cho phép rút gọn. Với số nguyên hoặc chuỗi, phải phân biệt giá trị, số ký tự, số byte và số bit.

Sau khi các giả định đã thống nhất, ta mới có thể so sánh `O`, `Ω` và `Θ` một cách có ý nghĩa. Phân tích tiệm cận cho biết xu hướng tăng trưởng; hằng số và benchmark giúp đánh giá hiệu năng trong miền kích thước và môi trường cụ thể. Việc ghi rõ quy ước làm cho kết luận có thể kiểm tra, tái sử dụng và so sánh được.
