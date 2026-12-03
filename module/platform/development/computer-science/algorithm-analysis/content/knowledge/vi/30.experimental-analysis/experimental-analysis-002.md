# Chọn kích thước dữ liệu và phân bố đầu vào đại diện

Một benchmark chỉ có ý nghĩa khi dữ liệu thử phản ánh được những tình huống mà thuật toán sẽ gặp. Chạy thuật toán trên một kích thước duy nhất hoặc chỉ trên dữ liệu ngẫu nhiên đồng đều có thể dẫn đến kết luận sai: thuật toán nhanh trên bộ thử đó nhưng chậm trên dữ liệu thực tế, hoặc không bộc lộ điểm suy giảm khi kích thước vượt cache hay RAM.

Thiết kế benchmark cần chọn đồng thời **kích thước dữ liệu** và **phân bố/cấu trúc đầu vào**. Kích thước cho biết quy mô công việc; phân bố cho biết dữ liệu được tổ chức ra sao. Hai đầu vào cùng `n` phần tử có thể tạo ra số phép so sánh, va chạm, nhánh rẽ, I/O và mức sử dụng bộ nhớ rất khác nhau.

Bài học này trình bày cách xây dựng bộ dữ liệu đại diện, chọn các mức kích thước theo miền hoạt động, bao phủ trường hợp điển hình và bất lợi, kiểm soát nguồn ngẫu nhiên, và báo cáo kết quả đủ để người khác tái lập.

## 1. Benchmark phải trả lời câu hỏi nào?

Trước khi tạo dữ liệu, hãy xác định quyết định mà benchmark cần hỗ trợ. Ví dụ:

- So sánh hai thuật toán sắp xếp trên các kích thước và thứ tự đầu vào khác nhau.
- Tìm ngưỡng mà Dijkstra dùng heap vượt qua phiên bản quét mảng.
- Đo hiệu năng bảng băm khi khóa phân bố đều hoặc tập trung vào một số bucket.
- Đánh giá thuật toán xử lý chuỗi khi mẫu ngắn, dài, nhiều ký tự lặp hoặc bảng chữ cái lớn.
- Xác định thời điểm một tập dữ liệu không còn vừa cache hoặc RAM.

Mục tiêu cụ thể quyết định tham số nào cần biến thiên, loại dữ liệu nào cần có và chỉ số nào cần đo. Một bộ benchmark không cần bao phủ mọi đầu vào có thể tưởng tượng; nó cần bao phủ miền sử dụng và các trường hợp có thể làm thay đổi kết luận.

## 2. Tách kích thước khỏi phân bố đầu vào

Kích thước là số lượng hoặc quy mô của dữ liệu. Phân bố mô tả cách giá trị hoặc cấu trúc dữ liệu được phân bổ.

Ví dụ với mảng số:

- Kích thước: `n=10^3`, `10^4`, `10^5`, `10^6` phần tử.
- Phân bố: đồng đều, tăng dần, giảm dần, gần có thứ tự, nhiều phần tử trùng, lệch mạnh về một vùng giá trị.

Hai mảng cùng có `n=10^6` phần tử nhưng một mảng đã sắp xếp và một mảng giảm dần có thể làm insertion sort thực hiện số phép dịch chuyển khác nhau theo bậc.

Vì vậy, không nên coi “kích thước `n`” là mô tả đầy đủ của một bộ thử. Một bộ thử nên được mô tả bằng vector đặc trưng:

\[
\mathbf{x}=(n,\text{distribution},\text{structure},\text{seed},\ldots).
\]

## 3. Chọn kích thước theo nhiều mức

Một benchmark chỉ dùng một giá trị `n` không cho thấy xu hướng tăng trưởng. Nên chọn nhiều mức kích thước, từ nhỏ đến lớn, để quan sát:

- Chi phí khởi tạo khi dữ liệu nhỏ.
- Điểm giao giữa các thuật toán.
- Thời gian tăng theo kích thước.
- Ngưỡng cache, RAM hoặc bộ nhớ ngoài.
- Điểm mà thuật toán bắt đầu vượt giới hạn thời gian hoặc bộ nhớ.

Một dãy kích thước thường dùng là tăng theo cấp số nhân hoặc theo hệ số cố định, chẳng hạn:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,8\cdot10^3,\ldots\}.
\]

Hoặc dùng các mức thập phân để dễ diễn giải:

\[
n\in\{10^3,10^4,10^5,10^6,\ldots\}.
\]

Không có một dãy kích thước đúng cho mọi bài toán. Hãy chọn sao cho có đủ điểm đo ở vùng nhỏ, vùng chuyển tiếp và vùng lớn mà hệ thống thực sự quan tâm.

## 4. Đo quanh các ngưỡng chuyển tiếp

Các ngưỡng tài nguyên thường làm thay đổi hiệu năng đột ngột hoặc làm thay đổi thuật toán phù hợp:

- Dữ liệu bắt đầu vượt cache L1, L2 hoặc L3.
- Working set vượt RAM khả dụng.
- Số phần tử vượt dung lượng buffer hoặc bảng đếm.
- Đồ thị chuyển từ thưa sang dày.
- Kích thước đầu vào vượt giới hạn của một cấu trúc dữ liệu.

Nếu biết một ngưỡng xấp xỉ `C`, hãy đo các kích thước ở hai phía và gần ngưỡng, chẳng hạn:

\[
0.5C,\quad0.9C,\quad C,\quad1.1C,\quad2C.
\]

Các điểm này giúp phát hiện chi phí cấp phát, cache miss, paging hoặc I/O tăng mạnh. Chỉ đo `0.1C` và `10C` có thể bỏ qua vùng chuyển tiếp quan trọng.

## 5. Không gộp nhiều tham số thành một n

Với bài toán nhiều tham số, benchmark cần thay đổi các tham số độc lập hoặc các quan hệ quan trọng giữa chúng.

Ví dụ:

| Bài toán | Tham số cần kiểm soát |
| --- | --- |
| Đồ thị | `V`, `E`, mật độ `E/V²`, phân bố bậc đỉnh, liên thông |
| Sắp xếp số nguyên | `n`, miền khóa `U`, số giá trị phân biệt |
| So khớp chuỗi | Độ dài văn bản `n`, mẫu `m`, kích thước bảng chữ cái `σ` |
| Bài toán tham số hóa | Kích thước đầu vào `n`, tham số cấu trúc `k` |
| Xử lý dữ liệu ngoài | `N`, dung lượng RAM `M`, kích thước khối `B` |

Ví dụ với đồ thị, hai bộ thử có cùng `V=100000` nhưng một bộ có `E≈2V`, bộ còn lại có `E≈V²/100` là hai workload rất khác nhau. Nếu chỉ ghi `n=100000`, benchmark không cho biết mật độ cạnh.

## 6. Chọn phân bố đại diện cho dữ liệu thực tế

Phân bố đại diện nên xuất phát từ cách dữ liệu được tạo ra hoặc được sử dụng trong ứng dụng.

Nguồn có thể gồm:

- Thống kê tổng hợp từ dữ liệu vận hành.
- Mẫu đã ẩn danh hoặc dữ liệu giả lập giữ lại cấu trúc quan trọng.
- Quy tắc nghiệp vụ về miền giá trị và tần suất.
- Trace yêu cầu được ghi lại trong môi trường kiểm thử.
- Các mô hình sinh dữ liệu đã được mô tả rõ.

Không nhất thiết phải dùng nguyên dữ liệu sản xuất. Một generator có thể tạo dữ liệu tổng hợp nhưng cần giữ những đặc điểm ảnh hưởng đến thuật toán, chẳng hạn độ lệch phân bố, tỷ lệ trùng lặp, mật độ cạnh hoặc độ dài chuỗi.

Nếu workload thực tế có nhiều nhóm, hãy chia thành các lớp và ghi tỷ trọng tương ứng. Trung bình trên một bộ thử cân bằng không tự động đại diện cho workload có phân bố lệch.

## 7. Thêm trường hợp cấu trúc đặc biệt và bất lợi

Một bộ benchmark tốt thường có cả:

- **Trường hợp phổ biến:** phản ánh workload thường gặp.
- **Trường hợp biên:** kích thước nhỏ nhất/lớn nhất, miền giá trị cực nhỏ/lớn, rỗng hoặc gần rỗng nếu hợp lệ.
- **Trường hợp cấu trúc đặc biệt:** đã sắp xếp, gần có thứ tự, nhiều phần tử trùng, đồ thị phân cụm hoặc bậc lệch.
- **Trường hợp bất lợi:** dữ liệu làm lộ worst-case đã biết hoặc gây nhiều nhánh, va chạm, resize hay truy cập ngẫu nhiên.

Trường hợp bất lợi không nên bị nhầm với phân bố phổ biến. Nó dùng để kiểm tra độ bền và giới hạn, không nhất thiết phải được gán trọng số như workload thực tế.

## 8. Ví dụ phân bố cho bài toán sắp xếp

Với `n` phần tử, có thể tạo các nhóm sau:

| Nhóm | Cách tạo | Điều có thể bộc lộ |
| --- | --- | --- |
| Ngẫu nhiên đồng đều | Chọn độc lập trong miền rộng | Hành vi tổng quát trên dữ liệu không có thứ tự rõ |
| Tăng dần | `A[i]=i` | Thuật toán tận dụng thứ tự sẵn có |
| Giảm dần | `A[i]=n-i` | Trường hợp bất lợi cho một số thuật toán đơn giản |
| Gần có thứ tự | Hoán đổi một tỷ lệ nhỏ vị trí | Khả năng thích ứng với dữ liệu gần sorted |
| Nhiều phần tử trùng | Chọn từ miền `U` nhỏ | Xử lý duplicate và partition |
| Lệch mạnh | Một số giá trị xuất hiện rất thường xuyên | Ảnh hưởng của tần suất và nhánh so sánh |

Giữ nguyên `n` khi so sánh các phân bố để tách ảnh hưởng của cấu trúc khỏi ảnh hưởng của kích thước. Nếu muốn khảo sát cả hai, hãy thiết kế ma trận kích thước × phân bố.

## 9. Ví dụ phân bố cho đồ thị

Với đồ thị, chỉ chọn `V` là chưa đủ. Cần kiểm soát số cạnh, mật độ và cấu trúc liên kết.

Một số nhóm hữu ích:

- **Thưa:** `E=Θ(V)`.
- **Dày:** `E=Θ(V²)`.
- **Phân bố bậc đều:** phần lớn đỉnh có bậc gần nhau.
- **Power-law hoặc hub-heavy:** một số ít đỉnh có bậc rất lớn.
- **Nhiều thành phần liên thông:** đồ thị không liên thông hoặc có các cụm tách biệt.
- **Có trọng số:** trọng số đồng đều, nhiều trọng số bằng nhau hoặc phân bố lệch.

Ví dụ so sánh Dijkstra bằng mảng và heap cần có cả đồ thị thưa và dày. Nếu chỉ benchmark trên đồ thị thưa, ta có thể kết luận heap tốt hơn mà không thấy vùng mà quét mảng có lợi thế.

## 10. Ví dụ phân bố cho chuỗi và bảng băm

### Chuỗi

Với văn bản dài `n` và mẫu dài `m`, nên thay đổi:

- `m` ngắn, trung bình và gần `n`.
- Bảng chữ cái nhỏ và lớn.
- Ký tự đồng đều hoặc có một số ký tự lặp rất thường xuyên.
- Mẫu xuất hiện ở đầu, giữa, cuối hoặc không xuất hiện.
- Nhiều tiền tố chung hoặc mẫu có cấu trúc lặp.

Các đặc điểm này có thể làm số lần so sánh của thuật toán ngây thơ khác nhau đáng kể.

### Bảng băm

Với bảng băm, nên kiểm soát:

- Hệ số tải (load factor).
- Số khóa phân biệt.
- Phân bố khóa đều hay lệch.
- Tỷ lệ truy vấn thành công/thất bại.
- Độ dài khóa và chi phí tính hash.
- Số lần resize hoặc rehash.

Nếu chỉ dùng khóa ngẫu nhiên đồng đều, benchmark có thể bỏ qua tình huống nhiều khóa tập trung vào cùng vùng bucket hoặc có chi phí hash lớn.

## 11. Ma trận benchmark và nguy cơ bùng nổ số trường hợp

Nếu có `d` tham số và mỗi tham số có `kᵢ` mức, thử mọi tổ hợp cần:

\[
\prod_{i=1}^{d}k_i
\]

bộ thử. Số lượng có thể tăng rất nhanh.

Ví dụ, có `5` tham số và mỗi tham số có `4` mức thì cần `4^5=1024` tổ hợp, chưa kể số seed và số lần lặp.

Khi không thể chạy toàn bộ tổ hợp, có thể:

- Chọn các profile đại diện theo workload thực tế.
- Dùng thiết kế factorial rút gọn hoặc pairwise để bao phủ tương tác chính.
- Tập trung vào các cặp tham số có ảnh hưởng thuật toán, chẳng hạn `V` với `E`, hoặc `n` với `U`.
- Bổ sung các điểm biên và trường hợp bất lợi đã biết.

Không nên chỉ chọn các tổ hợp dễ chạy hoặc có kết quả đẹp. Cần ghi rõ cách chọn và những miền chưa được khảo sát.

## 12. Ví dụ một ma trận thử nghiệm cho sắp xếp

Một ma trận đơn giản có thể dùng:

| Kích thước `n` | Ngẫu nhiên đều | Tăng dần | Gần có thứ tự | Nhiều phần tử trùng |
| ---: | --- | --- | --- | --- |
| `10³` | Có | Có | Có | Có |
| `10⁴` | Có | Có | Có | Có |
| `10⁵` | Có | Có | Có | Có |
| `10⁶` | Có | Có | Có | Có |

Với mỗi ô, tạo nhiều seed độc lập nếu dữ liệu có ngẫu nhiên. Nếu một ô không phù hợp với workload hoặc không hợp lệ, cần ghi lý do thay vì âm thầm bỏ qua.

Sau khi chạy, có thể vẽ thời gian theo `n` cho từng phân bố. Nếu cần so sánh hai thuật toán, hãy dùng cùng một bộ dữ liệu hoặc cặp dữ liệu tương đương để tránh khác biệt do generator.

## 13. Phân biệt dữ liệu huấn luyện, điều chỉnh và đánh giá

Nếu benchmark được dùng để chọn ngưỡng hoặc điều chỉnh tham số thuật toán, không nên đánh giá cuối cùng trên đúng các bộ thử đã dùng để tinh chỉnh.

Có thể chia thành:

- **Tập phát triển:** dùng để kiểm tra mã và tìm lỗi.
- **Tập điều chỉnh:** dùng để chọn tham số, ngưỡng hoặc cấu hình.
- **Tập đánh giá:** dùng để báo cáo kết quả cuối, không dùng để tinh chỉnh liên tục.

Với workload có cấu trúc theo thời gian, nên tách theo khoảng thời gian hoặc nguồn phát sinh để tránh các bản ghi gần như trùng nhau xuất hiện ở cả tập điều chỉnh và đánh giá.

Mục tiêu là tránh kết luận quá lạc quan vì thuật toán đã được điều chỉnh quá sát một bộ dữ liệu nhỏ.

## 14. Generator phải được mô tả và kiểm tra

Một bộ sinh dữ liệu cần ghi rõ:

- Tham số đầu vào của generator.
- Phân phối xác suất hoặc quy tắc tạo cấu trúc.
- Seed ngẫu nhiên.
- Phiên bản mã sinh dữ liệu.
- Cách kiểm tra dữ liệu tạo ra có đúng đặc điểm dự kiến.

Ví dụ, nếu muốn tạo đồ thị thưa với `V` đỉnh và `E=3V` cạnh, generator phải bảo đảm không tạo cạnh trùng nếu mô hình yêu cầu đồ thị đơn, và cần nêu rõ đồ thị có hướng hay vô hướng.

Nếu muốn tạo dữ liệu lệch theo Zipf, cần ghi tham số độ lệch và cách lấy mẫu. Chỉ ghi “dữ liệu thực tế” là chưa đủ để tái lập.

Chi phí tạo dữ liệu thường không nằm trong thời gian chạy thuật toán. Tuy nhiên, nếu ứng dụng phải tạo hoặc chuyển đổi dữ liệu ở mỗi lần xử lý, chi phí đó cần được báo cáo riêng hoặc tính vào end-to-end latency.

## 15. Kiểm soát nguồn ngẫu nhiên

Benchmark ngẫu nhiên có ít nhất hai nguồn biến thiên:

1. Ngẫu nhiên trong dữ liệu đầu vào.
2. Ngẫu nhiên nội bộ của thuật toán, chẳng hạn pivot hoặc sampling.

Để so sánh công bằng:

- Lưu seed của generator dữ liệu.
- Nếu thuật toán ngẫu nhiên, lưu seed riêng cho thuật toán.
- Dùng cùng dữ liệu đầu vào khi so sánh các thuật toán xác định.
- Khi so sánh thuật toán ngẫu nhiên, chạy nhiều seed độc lập và báo cáo độ phân tán.
- Không chọn lại seed chỉ vì kết quả của nó thuận lợi.

Nếu hai thuật toán tiêu thụ số lượng ngẫu nhiên khác nhau, dùng cùng một seed không nhất thiết làm chúng nhận cùng chuỗi lựa chọn; điều quan trọng là quy trình phải được ghi lại và lặp lại được.

## 16. Số lần lặp và cách tổng hợp

Một lần đo có thể bị ảnh hưởng bởi tải hệ thống, cache, lịch CPU, garbage collection hoặc JIT warm-up. Nên lặp lại đủ số lần để quan sát độ biến thiên.

Các đại lượng thường báo cáo:

- Trung vị để giảm ảnh hưởng của một số lần chạy ngoại lệ.
- Trung bình khi cần ước lượng chi phí kỳ vọng và điều kiện lấy mẫu phù hợp.
- Độ lệch chuẩn hoặc khoảng tứ phân vị để mô tả độ phân tán.
- Phân vị p90/p95/p99 nếu độ trễ cao quan trọng.
- Khoảng tin cậy khi cần suy luận thống kê.

Không có một số lần lặp cố định đúng cho mọi benchmark. Có thể chạy thử để ước lượng độ nhiễu, sau đó tăng số lần lặp cho đến khi độ bất định đủ nhỏ đối với quyết định cần đưa ra.

## 17. Warm-up và thứ tự chạy

Trong môi trường có JIT, lần chạy đầu có thể bao gồm biên dịch hoặc khởi tạo. Cache cũng có thể nóng dần sau một số lượt.

Một quy trình có thể:

1. Chạy warm-up riêng, không đưa vào thống kê chính.
2. Chạy các lần đo chính sau warm-up.
3. Hoán đổi hoặc ngẫu nhiên hóa thứ tự chạy các thuật toán để giảm thiên lệch do tải hệ thống thay đổi theo thời gian.
4. Giữ môi trường và cấu hình phần cứng nhất quán.
5. Ghi lại các lần chạy bị gián đoạn hoặc có tải nền bất thường theo quy tắc đã định trước.

Không nên xóa một phép đo chỉ vì nó chậm. Chỉ loại bỏ khi có tiêu chí loại trừ được xác định trước và có bằng chứng lần đo không hợp lệ.

## 18. Chỉ số cần đo ngoài thời gian chạy

Tùy bài toán, một benchmark có thể cần đo:

- Thời gian CPU và thời gian tường (wall-clock time).
- Bộ nhớ đỉnh và bộ nhớ phụ trợ.
- Số lần cấp phát, số byte cấp phát hoặc số lần garbage collection.
- Số phép so sánh, số lần probe, số lần relaxation hoặc số lần resize.
- Số I/O, số cache miss hoặc số page fault.
- Chất lượng nghiệm và tỷ lệ tìm được nghiệm khả thi.

Một thuật toán có thể nhanh hơn nhưng dùng nhiều bộ nhớ hơn; một thuật toán khác có thể chậm hơn nhưng ổn định hơn hoặc cho chất lượng nghiệm tốt hơn. Cần đo các chỉ số liên quan đến mục tiêu hệ thống.

## 19. Trọng số workload khi tổng hợp kết quả

Nếu ứng dụng có nhiều loại đầu vào, điểm benchmark tổng hợp nên phản ánh tần suất hoặc mức quan trọng của từng loại.

Giả sử có `k` workload với trọng số `pᵢ`:

\[
\sum_{i=1}^{k}p_i=1,\qquad p_i\ge0.
\]

Nếu mục tiêu là thời gian trung bình theo workload, có thể tính:

\[
T_{weighted}=\sum_{i=1}^{k}p_iT_i.
\]

Nếu so sánh speedup theo tỷ lệ nhân trên nhiều workload, trung bình hình học có thể phù hợp hơn trung bình số học vì nó tổng hợp các tỷ số theo thang log. Dù chọn cách nào, cần ghi rõ công thức và nguồn của trọng số.

Một bộ thử cân bằng mỗi loại một lần không đại diện cho hệ thống mà `90%` yêu cầu thuộc một loại và `10%` thuộc loại khác, trừ khi đó là chủ đích đánh giá.

## 20. Ví dụ: chọn workload cho ba loại thuật toán

### Sắp xếp

Biến thiên `n`, số giá trị phân biệt, tỷ lệ phần tử trùng và mức độ có thứ tự.

### Dijkstra

Biến thiên `V`, `E`, mật độ, phân bố bậc, liên thông và miền trọng số. Cần có đồ thị thưa và dày để kiểm tra vùng ưu thế của heap và quét mảng.

### So khớp chuỗi

Biến thiên `n`, `m`, bảng chữ cái, tỷ lệ ký tự lặp, vị trí xuất hiện của mẫu và trường hợp không khớp.

Các ví dụ này cho thấy bộ thử phải phản ánh tham số mà phân tích lý thuyết xác định là có ảnh hưởng đến chi phí.

## 21. Tái lập và báo cáo benchmark

Một báo cáo benchmark có thể tái lập nên lưu:

- Mô tả phần cứng, hệ điều hành, runtime và cấu hình quan trọng.
- Phiên bản mã nguồn hoặc commit được đo.
- Mô tả kích thước, phân bố và generator của từng bộ dữ liệu.
- Seed dữ liệu và seed thuật toán.
- Số lần lặp, warm-up và thứ tự chạy.
- Chỉ số đo, cách tổng hợp và tiêu chí loại phép đo.
- Mọi giới hạn hoặc trường hợp chưa được kiểm tra.

Kết quả benchmark là bằng chứng thực nghiệm trong môi trường đã mô tả. Nó giúp so sánh triển khai và phát hiện điểm giao, nhưng không thay thế chứng minh độ phức tạp worst-case hoặc bảo đảm xác suất.

## 22. Quy trình thiết kế bộ benchmark

1. Xác định quyết định kỹ thuật cần hỗ trợ.
2. Liệt kê các tham số đầu vào ảnh hưởng đến chi phí.
3. Chọn dãy kích thước từ nhỏ đến lớn và quanh ngưỡng tài nguyên.
4. Chọn phân bố phổ biến theo workload thực tế.
5. Bổ sung trường hợp biên, cấu trúc đặc biệt và bất lợi.
6. Xác định quan hệ giữa các tham số và miền đầu vào hợp lệ.
7. Nếu số tổ hợp quá lớn, chọn profile đại diện hoặc thiết kế bao phủ tương tác chính.
8. Ghi generator, seed và kiểm tra đặc điểm dữ liệu.
9. Tách tập phát triển, điều chỉnh và đánh giá nếu benchmark được dùng để tinh chỉnh.
10. Chọn số lần lặp, warm-up, thứ tự chạy và chỉ số đo.
11. Tổng hợp kết quả theo trọng số workload đã xác định.
12. Báo cáo giới hạn suy luận và các miền chưa được khảo sát.

```mermaid
flowchart TD
    A[Xác định câu hỏi benchmark] --> B[Liệt kê tham số đầu vào]
    B --> C[Chọn kích thước và ngưỡng tài nguyên]
    C --> D[Chọn phân bố thực tế, biên và bất lợi]
    D --> E[Thiết kế ma trận hoặc profile đại diện]
    E --> F[Đóng băng generator và seed]
    F --> G[Warm-up và chạy lặp]
    G --> H[Đo thời gian, bộ nhớ, I/O và chất lượng]
    H --> I[Tổng hợp theo workload]
    I --> J[Báo cáo giới hạn và khả năng tái lập]
```

## 23. Những lỗi thường gặp

- **Chỉ đo một kích thước:** không thấy xu hướng tăng hoặc điểm giao.
- **Chỉ dùng dữ liệu ngẫu nhiên đồng đều:** bỏ qua dữ liệu đã có thứ tự, trùng lặp, lệch hoặc bất lợi.
- **Gộp tham số:** chỉ ghi `n` dù chi phí còn phụ thuộc `E`, `U`, `m`, `M` hoặc `B`.
- **Không đo quanh ngưỡng cache/RAM:** bỏ qua nơi hiệu năng có thể thay đổi mạnh.
- **Tạo dữ liệu không tái lập:** không lưu seed, generator hoặc phiên bản.
- **Đưa chi phí sinh dữ liệu vào một thuật toán nhưng không đưa vào thuật toán khác:** so sánh không cùng phạm vi.
- **Chỉ chạy một lần:** kết quả dễ bị chi phối bởi nhiễu hệ thống.
- **Loại bỏ lần chạy chậm tùy ý:** tạo thiên lệch có lợi cho thuật toán.
- **Tối ưu theo tập đánh giá:** kết quả có thể quá khớp với bộ thử.
- **Tổng hợp workload không có trọng số hợp lý:** trung bình không phản ánh tần suất sử dụng.
- **Dùng benchmark để tuyên bố worst-case:** thực nghiệm không chứng minh cận cho mọi đầu vào.
- **Không báo cáo giới hạn:** người đọc không biết kết quả áp dụng đến đâu.

## 24. Danh sách kiểm tra

Trước khi công bố benchmark, hãy tự hỏi:

- Câu hỏi kỹ thuật cần trả lời đã được nêu rõ chưa?
- Các tham số đầu vào quan trọng đã được giữ riêng chưa?
- Có nhiều kích thước và điểm đo quanh ngưỡng tài nguyên không?
- Phân bố dữ liệu có đại diện cho workload thật không?
- Có trường hợp biên và bất lợi không?
- Generator và seed có được lưu lại không?
- Chi phí sinh và tiền xử lý dữ liệu được tính nhất quán không?
- Có warm-up và đủ lần lặp không?
- Thứ tự chạy có tránh thiên lệch theo thời gian không?
- Chỉ số đo có bao gồm bộ nhớ, I/O hoặc chất lượng nghiệm khi cần không?
- Trọng số tổng hợp có phản ánh workload không?
- Báo cáo có nêu rõ môi trường và miền chưa được khảo sát không?

Benchmark đại diện không chỉ là một tập dữ liệu lớn. Nó là một thiết kế có chủ đích kết hợp kích thước, phân bố, cấu trúc và ngưỡng tài nguyên. Kích thước cho biết thuật toán phải xử lý bao nhiêu dữ liệu; phân bố cho biết dữ liệu có hình dạng nào; quy trình đo và trọng số workload quyết định kết quả có thể dùng để đưa ra quyết định hay không. Muốn kết luận đáng tin cậy, cần tái lập được generator, kiểm soát nguồn ngẫu nhiên, chạy lặp và nói rõ giới hạn mà thực nghiệm đã bao phủ.
