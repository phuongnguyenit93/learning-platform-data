# Vì sao khớp một đường cong hữu hạn không chứng minh được cận tiệm cận

Khi đo thời gian chạy của một chương trình ở nhiều kích thước đầu vào, ta thường vẽ các điểm dữ liệu rồi thử khớp chúng với những hàm như `n`, `n log n`, `n²` hoặc `2ⁿ`. Nếu một đường cong bám sát các điểm đo, ta có thể nói mô hình đó mô tả dữ liệu thực nghiệm trong phạm vi đã đo. Nhưng điều đó chưa chứng minh thuật toán có cận tiệm cận tương ứng.

Ký pháp `O`, `Ω` và `Θ` mô tả hành vi khi kích thước đầu vào đủ lớn, sau một ngưỡng `n₀`. Một thí nghiệm chỉ quan sát được hữu hạn kích thước, thường bị giới hạn bởi thời gian, bộ nhớ và phần cứng. Có vô số hàm khác nhau có thể khớp chính xác cùng tập điểm hữu hạn nhưng tăng trưởng rất khác nhau sau điểm lớn nhất đã đo. Vì vậy, ngoại suy từ đường cong hữu hạn luôn dựa trên giả định về mô hình và cần được xem là bằng chứng thực nghiệm, không phải chứng minh tiệm cận.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, phân tích thực nghiệm bổ sung cho phân tích lý thuyết: benchmark cho biết chương trình thực thi ra sao trên máy và dữ liệu cụ thể; chứng minh toán học cho biết cận tăng trưởng được bảo đảm trong phạm vi mô hình đã nêu. Bài học này giải thích sự khác biệt giữa hai loại kết luận, chỉ ra vì sao dữ liệu hữu hạn không xác định được hành vi vô hạn, và hướng dẫn dùng curve fitting một cách thận trọng.

## 1. Cận tiệm cận nói về mọi kích thước đủ lớn

Với hai hàm không âm `T(n)` và `f(n)`, phát biểu:

\[
T(n)=O(f(n))
\]

có nghĩa là tồn tại các hằng số `c>0` và `n₀` sao cho:

\[
0\leq T(n)\leq c f(n)\qquad\forall n\geq n_0
\]

Tương tự, `T(n)=Ω(f(n))` yêu cầu tồn tại `c>0`, `n₀` sao cho `T(n)≥c f(n)` với mọi `n≥n₀`. `T(n)=Θ(f(n))` cần đồng thời có cận trên và cận dưới như vậy.

Điểm quan trọng nằm ở cụm **với mọi `n` đủ lớn**. Một đường cong được khớp trên các kích thước `n=100, 200, 400, 800` chỉ mô tả bốn vùng quan sát. Nó không cung cấp trực tiếp một ngưỡng `n₀` từ đó bất đẳng thức luôn đúng cho tất cả kích thước lớn hơn.

Ngoài ra, các cận tiệm cận thường bỏ qua hằng số nhân và các số hạng bậc thấp. Hai hàm có thể có cùng bậc tăng trưởng nhưng khác nhau nhiều ở kích thước đang đo; ngược lại, hai hàm khác bậc có thể trông rất giống nhau trên một khoảng hữu hạn.

## 2. Một tập điểm hữu hạn không xác định duy nhất hàm

Giả sử ta đo một thuật toán tại các kích thước phân biệt `n₁,n₂,...,n_m` và thu được các giá trị `t₁,t₂,...,t_m`. Dữ liệu chỉ ràng buộc hàm tại đúng `m` điểm đó. Nó không xác định hàm ở mọi kích thước chưa đo.

Một minh họa toán học đơn giản: giả sử dữ liệu tình cờ khớp chính xác `f(n)=n²` tại mọi điểm đo. Đặt:

\[
g(n)=n^2+\prod_{i=1}^{m}(n-n_i)^2
\]

Tại mỗi kích thước đo `n=n_j`, tích có một thừa số bằng `0`, nên:

\[
g(n_j)=n_j^2=f(n_j)
\]

Hai hàm cho cùng giá trị tại tất cả điểm đã đo. Nhưng khi `n` lớn, tích có bậc `2m`; nếu `m\geq2`, ta có:

\[
f(n)=\Theta(n^2),\qquad g(n)=\Theta(n^{2m})
\]

Như vậy, ngay cả khớp chính xác mọi điểm thực nghiệm cũng không xác định được bậc tiệm cận. Hàm `g` ở đây chỉ là phản ví dụ toán học, không nhất thiết mô tả một chương trình thực tế; nó đủ để chứng minh rằng dữ liệu hữu hạn không thể tự quyết định hành vi ở vô hạn kích thước.

Một ví dụ gần với triển khai hơn là hai chương trình có cùng thời gian đo ở mọi kích thước đến `N`, nhưng một chương trình chuyển sang thuật toán chậm hơn khi dữ liệu vượt ngưỡng bộ nhớ hoặc khi cấu trúc dữ liệu đổi chiến lược. Trước ngưỡng đó, benchmark không thể quan sát sự thay đổi.

## 3. Đường cong khác bậc có thể giống nhau trên miền nhỏ

Trong một khoảng kích thước hẹp, nhiều hàm có thể tăng gần giống nhau:

- `n log n` và `n^{1.2}` có thể có tỷ lệ tăng tương tự trên một khoảng không quá rộng.
- `n²` với hằng số nhỏ có thể nhanh hơn `n log n` với hằng số lớn ở kích thước nhỏ.
- `n log n + 10^6 n` có thể trông gần tuyến tính trong miền đo mà số hạng `n log n` chưa chi phối rõ.
- Một hàm mũ với hệ số hoặc cơ số gần `1` có thể trông như đa thức trên miền hữu hạn.

Ví dụ, so sánh:

\[
T_1(n)=100n\log_2n,\qquad T_2(n)=n^2
\]

Với `n` nhỏ, `T₁` có thể lớn hơn `T₂` do hằng số `100`. Khi `n` tăng đủ lớn, số hạng bậc hai cuối cùng sẽ tăng nhanh hơn `n log n`. Điểm giao có thể nằm ngoài giới hạn benchmark thực tế.

Do đó, thứ tự chạy nhanh ở các kích thước đang đo không nhất thiết giữ nguyên ở kích thước lớn hơn. Tương tự, đường cong có sai số khớp nhỏ nhất trong một tập mô hình ứng viên chưa chắc là mô hình đúng về mặt thuật toán.

## 4. Hằng số và số hạng bậc thấp che khuất xu hướng

Thời gian thực tế thường có dạng:

\[
T(n)=a f(n)+b g(n)+c
\]

trong đó `f(n)` là số hạng tăng trưởng chính khi `n` đủ lớn, còn `b g(n)` và `c` có thể chi phối ở kích thước nhỏ hoặc trung bình.

Ví dụ:

\[
T(n)=0.001n^2+500n+10^6
\]

Về tiệm cận, hàm này là `Θ(n²)`. Nhưng trong miền kích thước mà `0.001n²` còn nhỏ so với `500n+10⁶`, đồ thị đo có thể trông gần tuyến tính hoặc gần hằng số. Ngược lại, một thuật toán có `Θ(n log n)` nhưng overhead khởi tạo lớn có thể chậm hơn thuật toán bậc hai ở kích thước nhỏ.

Một đường cong khớp tốt cần được diễn giải cùng hằng số, điểm giao và miền kích thước đã quan sát. Không thể chỉ nhìn độ dốc trong một đồ thị rồi gán ngay ký hiệu `O` hoặc `Θ`.

## 5. Hồi quy log-log không phải chứng minh bậc tiệm cận

Một cách phổ biến để ước lượng bậc tăng trưởng là vẽ `log T(n)` theo `log n`. Nếu:

\[
T(n)\approx c n^p
\]

thì:

\[
\log T(n)\approx\log c+p\log n
\]

Độ dốc của đường hồi quy tuyến tính trên đồ thị log-log được dùng để ước lượng `p`. Cách này hữu ích để so sánh xu hướng trong miền đo, nhưng cần lưu ý:

- Nếu thuật toán có số hạng `n log n`, độ dốc cục bộ không cố định bằng `1`; nó thay đổi theo `n`.
- Hằng số lớn và số hạng bậc thấp có thể làm độ dốc ước lượng lệch.
- Nhiễu đo ở kích thước nhỏ có thể chi phối hồi quy.
- Một số hàm không phải lũy thừa có thể gần tuyến tính trên miền log-log hữu hạn.
- Việc chọn điểm đầu/cuối của miền đo có thể làm thay đổi đáng kể độ dốc.

Với `T(n)=n\log n`, độ dốc log-log liên tục theo `n` là:

\[
\frac{d\log T(n)}{d\log n}
 =1+\frac{1}{\ln n}
\]

Nó tiến dần về `1` khi `n` tăng, nhưng ở miền hữu hạn có thể lớn hơn đáng kể. Vì thế, ước lượng một số mũ từ log-log không đủ để chứng minh `Θ(n)` hay bác bỏ `Θ(n log n)`.

## 6. Benchmark đo chương trình, không trực tiếp đo hàm tiệm cận lý tưởng

Thời gian chạy đo được có thể bao gồm nhiều thành phần:

\[
T_{observed}=T_{algorithm}+T_{setup}+T_{runtime}+T_{I/O}+T_{noise}
\]

Trong đó có thời gian chuẩn bị dữ liệu, cấp phát bộ nhớ, runtime hoặc garbage collection, đọc/ghi, đồng bộ và nhiễu từ hệ điều hành hay phần cứng. Một số thành phần là hằng số theo mô hình thuật toán, nhưng có thể lớn trong benchmark thực tế.

Các yếu tố làm kết quả thay đổi:

- CPU frequency scaling, turbo boost, nhiệt độ và giới hạn công suất.
- Cache hit/miss, TLB, băng thông bộ nhớ và kích thước working set.
- JIT warm-up, biên dịch, garbage collection và bộ cấp phát.
- Nhiệm vụ nền, lịch lập CPU và tiến trình khác.
- Dữ liệu đầu vào có phân bố khác nhau hoặc cách sinh dữ liệu khác nhau.
- Đo thời gian quá ngắn so với độ phân giải của đồng hồ.

Vì vậy, đường cong benchmark phản ánh toàn bộ hệ thống thực thi trong điều kiện đo, không chỉ số phép toán trừu tượng. Đây là thông tin có giá trị, nhưng cần được tách khỏi kết luận lý thuyết về thuật toán.

## 7. Cần kiểm soát dữ liệu đầu vào

Hai bộ dữ liệu có cùng `n` có thể tạo ra thời gian khác nhau nếu thuật toán nhạy theo cấu trúc đầu vào. Khi benchmark sorting, nên phân biệt:

- Dữ liệu ngẫu nhiên.
- Dữ liệu đã tăng dần.
- Dữ liệu giảm dần.
- Dữ liệu có nhiều khóa trùng.
- Dữ liệu gần có thứ tự với số nghịch thế được kiểm soát.

Với đồ thị, cần kiểm soát `V`, `E`, mật độ, bậc đỉnh và số thành phần. Với thuật toán tìm kiếm, cần kiểm soát vị trí phần tử cần tìm và tỷ lệ truy vấn thành công. Nếu chỉ thay đổi `n` nhưng đồng thời thay đổi cấu trúc đầu vào, ta không thể quy toàn bộ khác biệt thời gian cho kích thước.

Một benchmark tốt nên mô tả cách sinh dữ liệu, seed, phân phối và các tham số cấu trúc. Khi thuật toán có hành vi best-case, average-case hoặc worst-case khác nhau, cần đo các lớp đầu vào riêng.

## 8. Thiết kế thí nghiệm để mô tả xu hướng đáng tin cậy hơn

Benchmark không chứng minh được cận tiệm cận, nhưng có thể cung cấp bằng chứng thực nghiệm mạnh hơn nếu được thiết kế cẩn thận.

### Chọn nhiều kích thước đầu vào

Đo trên một dải `n` đủ rộng, không chỉ vài kích thước gần nhau. Có thể tăng theo cấp số nhân, chẳng hạn `n`, `2n`, `4n`, `8n`, để quan sát tỷ lệ tăng khi kích thước thay đổi đáng kể.

### Lặp lại mỗi phép đo

Chạy nhiều lần ở cùng cấu hình và báo cáo trung vị, phân vị hoặc khoảng biến thiên. Trung vị thường ít bị một lần chạy bất thường chi phối hơn trung bình, nhưng vẫn cần xem phân phối thời gian nếu có đuôi dài.

### Warm-up và tách phần chuẩn bị

Với runtime có JIT, cần warm-up trước khi ghi số đo. Tách thời gian tạo dữ liệu, biên dịch, khởi tạo và phần thuật toán nếu mục tiêu là đo riêng thuật toán. Nếu mục tiêu là đo end-to-end, hãy ghi rõ các phần được tính vào.

### Cố định môi trường

Ghi nhận CPU, RAM, hệ điều hành, compiler/interpreter, phiên bản thư viện, cờ tối ưu hóa và cấu hình runtime. Hạn chế tác vụ nền và giữ điều kiện đo nhất quán.

### Kiểm tra tính đúng đắn

Mỗi lần chạy cần xác minh đầu ra đúng. Một chương trình chạy nhanh vì bỏ qua công việc hoặc trả kết quả sai không phải là thuật toán tốt hơn.

## 9. Dùng tỷ lệ tăng trưởng thay vì chỉ nhìn thời gian tuyệt đối

Với hai kích thước `n` và `2n`, có thể tính tỷ lệ:

\[
R(n)=\frac{T(2n)}{T(n)}
\]

Nếu `T(n)=Θ(n)`, tỷ lệ lý tưởng tiến gần `2`; nếu `T(n)=Θ(n²)`, tiến gần `4`; nếu `T(n)=Θ(n log n)`, tỷ lệ xấp xỉ:

\[
R(n)\approx\frac{2n\log(2n)}{n\log n}
 =2\left(1+\frac{\ln2}{\ln n}\right)
\]

Nó tiến về `2` khi `n` tăng. Nhưng trên dữ liệu hữu hạn, hằng số, số hạng bậc thấp, cache và overhead có thể làm tỷ lệ lệch đáng kể. Tỷ lệ tăng trưởng là một công cụ chẩn đoán, không phải chứng minh.

Có thể tính độ co giãn thực nghiệm giữa hai điểm:

\[
\hat p=\frac{\ln T(n_2)-\ln T(n_1)}
              {\ln n_2-\ln n_1}
\]

`\hat p` ước lượng số mũ trung bình trên khoảng `[n₁,n₂]`. Nó không bảo đảm số mũ giữ nguyên khi mở rộng ra ngoài khoảng đo.

## 10. So sánh mô hình bằng curve fitting

Giả sử có các cặp dữ liệu `(n_i,t_i)`. Ta có thể thử một số mô hình ứng viên:

\[
M_1(n)=a n+b,\qquad
M_2(n)=a n\log n+b,\qquad
M_3(n)=a n^2+b n+c
\]

Sau khi ước lượng tham số, so sánh residual (sai số giữa số đo và giá trị mô hình), sai số tương đối, hoặc tiêu chí phù hợp có phạt độ phức tạp mô hình. Nhưng mô hình có residual nhỏ nhất trên tập huấn luyện chưa chắc dự báo tốt ở kích thước lớn.

Một số thực hành hữu ích:

- Chỉ so sánh các mô hình có lý do thuật toán hoặc hệ thống hỗ trợ.
- Dành một phần kích thước làm tập kiểm tra thay vì dùng mọi điểm để khớp.
- Xem residual theo `n`; sai số có cấu trúc cho thấy mô hình bỏ sót một thành phần.
- Báo cáo khoảng tin cậy hoặc độ không chắc chắn của tham số nếu có đủ lần lặp.
- Tránh chọn mô hình chỉ vì nó khớp đẹp trên biểu đồ.

Curve fitting giúp hình thành giả thuyết về hành vi trong miền đo. Để kết luận tiệm cận, vẫn cần phân tích thuật toán, truy hồi, cận trên/cận dưới hoặc chứng minh thích hợp.

## 11. Ngoại suy vượt khỏi miền đo có rủi ro gì?

Giả sử benchmark chỉ đo đến `n=N`. Ngoại suy đến `n=100N` có thể sai vì:

- Dữ liệu không còn vừa cache hoặc RAM.
- Thuật toán chuyển sang nhánh khác, cấu trúc dữ liệu đổi kích thước hoặc bộ cấp phát thay đổi hành vi.
- Bộ nhớ ảo bắt đầu paging hoặc hệ thống chạm giới hạn tài nguyên.
- Số nguyên tăng độ dài bit và phép toán không còn chi phí hằng số.
- Phân phối đầu vào ở quy mô lớn khác với dữ liệu thử nghiệm.
- Hằng số và số hạng bậc thấp vẫn còn ảnh hưởng đáng kể.

Ví dụ, một thuật toán có `O(n)` bộ nhớ có thể chạy tốt khi dữ liệu vừa RAM. Khi `n` tăng đến mức dữ liệu vượt RAM, thời gian I/O có thể tăng đột biến. Mô hình RAM thuần túy không mô tả đầy đủ thay đổi này; cần mô hình I/O hoặc đo trên cấu hình lưu trữ tương ứng.

Ngoại suy càng xa miền đo thì càng cần nêu rõ giả định. Không nên trình bày một đường cong dự báo như thể đó là bảo đảm toán học.

## 12. Thực nghiệm có thể hỗ trợ hoặc bác bỏ điều gì?

Benchmark có thể:

- Cho thấy triển khai hiện tại chậm hơn mục tiêu ở các kích thước đã đo.
- Phát hiện xu hướng tăng nhanh, ngưỡng bộ nhớ hoặc điểm chuyển chế độ.
- So sánh hai triển khai trên cùng máy, cùng dữ liệu và cùng cấu hình.
- Kiểm tra xem mô hình lý thuyết có phù hợp với miền kích thước thực tế hay không.
- Phát hiện lỗi cài đặt, overhead hoặc nút thắt không được mô hình hóa.

Benchmark không thể từ một số hữu hạn điểm đo chứng minh bất đẳng thức tiệm cận cho mọi `n≥n₀`. Nó cũng không thể chứng minh thuật toán là tối ưu tiệm cận nếu chưa có cận dưới cho bài toán.

Trong một số trường hợp, dữ liệu thực nghiệm có thể bác bỏ một tuyên bố cụ thể có hằng số và ngưỡng đã biết. Chẳng hạn, nếu ai đó tuyên bố `T(n)≤10n` cho mọi `n≥100`, một phép đo đáng tin cậy ở `n=1000` vượt `10,000` đơn vị trong cùng mô hình có thể mâu thuẫn với tuyên bố đó. Nhưng ký hiệu `O(n)` thông thường không cho sẵn hằng số `10` hay ngưỡng `100`; không thể bác bỏ mọi cận `O(n)` chỉ bằng việc một số điểm đo có vẻ tăng nhanh.

## 13. Kết hợp phân tích lý thuyết và thực nghiệm

Hai cách tiếp cận nên được dùng cùng nhau:

| Phân tích lý thuyết | Phân tích thực nghiệm |
|---|---|
| Đếm thao tác hoặc giải truy hồi | Đo thời gian trên máy thật |
| Chứng minh cận cho mọi kích thước trong mô hình | Quan sát một tập kích thước hữu hạn |
| Tách worst-case, average-case và amortized | Đo theo các bộ dữ liệu và phân phối cụ thể |
| Giải thích nguồn tăng trưởng | Phát hiện hằng số, cache, I/O và overhead |
| Có thể chứng minh `O`, `Ω`, `Θ` | Có thể kiểm tra mức phù hợp trong miền đo |

Một quy trình tốt là:

1. Phân tích thuật toán để dự đoán số phép toán và bộ nhớ.
2. Xác định mô hình chi phí phù hợp, chẳng hạn RAM, bit hoặc I/O.
3. Thiết kế benchmark với nhiều kích thước và lớp dữ liệu.
4. Đo lặp lại, kiểm soát môi trường và xác minh đầu ra.
5. So sánh xu hướng đo với mô hình lý thuyết.
6. Điều tra khác biệt giữa dự báo và số đo.
7. Báo cáo rõ phần nào là chứng minh, phần nào là quan sát và phần nào là ngoại suy.

## 14. Những lỗi thường gặp

- **Xem đường cong khớp tốt là chứng minh `O` hoặc `Θ`:** dữ liệu chỉ hữu hạn, còn cận tiệm cận áp dụng cho mọi kích thước đủ lớn.
- **Chọn mô hình chỉ theo R² hoặc residual:** độ khớp trên dữ liệu cũ không bảo đảm mô hình đúng ngoài miền đo.
- **Ngoại suy quá xa:** cache, RAM, I/O và nhánh triển khai có thể đổi hành vi.
- **Nhầm độ dốc log-log với số mũ tiệm cận:** độ dốc thực nghiệm thay đổi theo miền và số hạng phụ.
- **Bỏ qua hằng số và số hạng bậc thấp:** chúng có thể chi phối toàn bộ kích thước đo được.
- **Không kiểm soát dữ liệu:** cấu trúc đầu vào thay đổi có thể làm sai kết luận về ảnh hưởng của `n`.
- **Đo một lần:** nhiễu hệ thống có thể tạo ra kết quả bất thường.
- **Gộp setup vào thuật toán mà không ghi rõ:** benchmark end-to-end và benchmark kernel trả lời hai câu hỏi khác nhau.
- **So sánh trên môi trường khác nhau:** compiler, runtime, CPU và cấu hình bộ nhớ làm kết quả khó đối chiếu.
- **Cho rằng benchmark chứng minh tối ưu:** muốn chứng minh tối ưu tiệm cận còn cần cận dưới của bài toán trong cùng mô hình.
- **Dùng ký hiệu `O` để mô tả một số đo cụ thể:** `O` là quan hệ tăng trưởng, không phải thời gian chạy quan sát tại một kích thước.

Một đường cong hữu hạn có thể hỗ trợ giả thuyết về hành vi của thuật toán trong miền đã đo, nhưng không xác định duy nhất hàm chi phí ở các kích thước chưa quan sát. Cận tiệm cận đòi hỏi một lập luận cho mọi `n` đủ lớn trong mô hình tính toán đã nêu. Hãy dùng benchmark để đo hằng số, overhead, cấu trúc dữ liệu và giới hạn phần cứng; dùng phân tích lý thuyết để chứng minh cận. Khi báo cáo, cần tách rõ kết quả đo, mô hình khớp và kết luận toán học để tránh biến ngoại suy thực nghiệm thành một bảo đảm không có chứng minh.
