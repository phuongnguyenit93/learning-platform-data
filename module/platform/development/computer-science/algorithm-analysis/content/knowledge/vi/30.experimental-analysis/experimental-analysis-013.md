# So sánh công bằng giữa các cách cài đặt và cùng tiêu chí kết quả

Một benchmark chỉ có ý nghĩa khi các phương án được so sánh đang giải cùng một bài toán, trên những đầu vào tương đương và theo cùng tiêu chí kết quả. Nếu một cách cài đặt trả về kết quả chính xác còn cách khác được phép xấp xỉ, nếu một phương án được tính cả thời gian tiền xử lý còn phương án kia thì không, hoặc nếu hai phương án chạy trong môi trường phần cứng khác nhau, kết luận “nhanh hơn” có thể gây hiểu nhầm.

Phân tích thực nghiệm không chỉ là chạy đồng hồ rồi sắp xếp các con số. Cần xác định câu hỏi, kiểm tra tính đúng đắn, thiết kế workload, kiểm soát môi trường, đo lặp lại và báo cáo cả độ biến động. Một so sánh công bằng phải làm rõ những gì giống nhau, những gì khác nhau có chủ đích và những chi phí nào được tính vào kết quả.

## 1. Xác định chính xác câu hỏi so sánh

Trước khi viết benchmark, hãy nêu rõ mục tiêu:

- So sánh hai thuật toán giải cùng bài toán?
- So sánh hai cách cài đặt của cùng một thuật toán?
- So sánh hai cấu trúc dữ liệu dưới cùng chuỗi thao tác?
- So sánh tổng thời gian vòng đời hay độ trễ của từng truy vấn?
- So sánh tốc độ, bộ nhớ, I/O, năng lượng hay chất lượng lời giải?

Một câu hỏi tốt có thể viết:

“Trên cùng tập dữ liệu có \(n\) phần tử và cùng yêu cầu sắp xếp tăng dần ổn định, cách cài đặt A và B khác nhau thế nào về thời gian tổng, bộ nhớ phụ và số lần cấp phát?”

Phát biểu này xác định bài toán, kích thước đầu vào, tính chất đầu ra và các đại lượng đo. Nếu câu hỏi chỉ là “A nhanh hơn B không?”, ta chưa biết cần dùng workload nào hoặc chi phí nào để trả lời.

## 2. So sánh cùng ngữ nghĩa và cùng hợp đồng đầu ra

Hai cách cài đặt chỉ có thể so sánh trực tiếp nếu chúng thực hiện cùng hợp đồng chức năng. Hợp đồng cần xác định:

- Đầu vào hợp lệ và cách xử lý đầu vào không hợp lệ.
- Kết quả cần trả về và các bất biến phải thỏa.
- Quy tắc xử lý trường hợp biên.
- Thứ tự đầu ra có quan trọng không?
- Có yêu cầu ổn định, tái lập hoặc tính chính xác tuyệt đối không?
- Có được phép xấp xỉ hoặc dùng ngẫu nhiên không?

Ví dụ, hai thuật toán sắp xếp cùng trả về dãy tăng dần nhưng chỉ một thuật toán bảo đảm ổn định. Nếu ứng dụng yêu cầu ổn định, chúng không tương đương về chức năng. Nếu ứng dụng không yêu cầu ổn định, có thể so sánh theo hợp đồng nới lỏng đó, nhưng phải ghi rõ.

Tương tự, một thuật toán tìm kiếm trả về bất kỳ vị trí chứa khóa và thuật toán khác trả về vị trí xuất hiện đầu tiên không thực hiện cùng hợp đồng. Dữ liệu có phần tử trùng sẽ làm khác biệt này lộ rõ.

### Xác minh trước khi đo hiệu năng

Trước khi ghi thời gian, hãy kiểm tra:

1. Hai phương án đều trả kết quả đúng theo cùng đặc tả.
2. Cả hai xử lý cùng trường hợp rỗng, một phần tử, dữ liệu trùng và biên giá trị.
3. Không có phương án nào bỏ qua công việc cần thiết.
4. Kết quả được kiểm tra bên ngoài vùng đo thời gian hoặc theo cách không làm thay đổi đáng kể chi phí đo.
5. Các tối ưu của trình biên dịch không loại bỏ phép tính vì kết quả không được sử dụng.

Không nên coi một chương trình chạy nhanh hơn là tốt hơn nếu nó bỏ qua một phần yêu cầu hoặc trả kết quả sai.

## 3. Khi chất lượng kết quả khác nhau, cần tiêu chí chung

Có những so sánh mà hai phương án không trả về kết quả giống hệt:

- Thuật toán chính xác so với thuật toán xấp xỉ.
- Phương pháp số với độ chính xác khác nhau.
- Bộ giải tối ưu với heuristic.
- Cấu trúc nén có mức mất mát khác nhau.

Trong trường hợp đó, phải đo cả chi phí và chất lượng theo cùng tiêu chí:

| Đại lượng | Câu hỏi |
|---|---|
| Tính khả thi | Kết quả có thỏa mọi ràng buộc không? |
| Sai số tuyệt đối | Chênh lệch với giá trị chuẩn là bao nhiêu? |
| Sai số tương đối | Chênh lệch theo tỷ lệ là bao nhiêu? |
| Tỷ lệ xấp xỉ | Giá trị mục tiêu gần OPT đến mức nào? |
| Độ chính xác | Bao nhiêu dự đoán hoặc quyết định đúng? |
| Chi phí | Mất bao nhiêu thời gian, bộ nhớ và I/O? |

Không nên chọn một phương án chỉ vì nhanh hơn nếu chất lượng đầu ra thấp hơn mức ứng dụng chấp nhận. Có thể trình bày đường cong Pareto giữa thời gian và chất lượng thay vì ép mọi phương án vào một bảng xếp hạng duy nhất.

## 4. Dùng cùng workload và cùng dữ liệu đầu vào

Workload là tập đầu vào và chuỗi thao tác đại diện cho cách thuật toán được sử dụng. Một benchmark chỉ với dữ liệu ngẫu nhiên đồng đều có thể bỏ qua các trường hợp mà ứng dụng gặp thường xuyên.

Nên xây dựng các nhóm đầu vào:

- **Trường hợp phổ biến:** phản ánh dữ liệu thực tế hoặc tải thường gặp.
- **Trường hợp thuận lợi:** đầu vào giúp một số thuật toán phát huy ưu thế.
- **Trường hợp bất lợi:** dữ liệu có cấu trúc gây nhiều thao tác hoặc nhánh khó.
- **Trường hợp biên:** rỗng, rất nhỏ, rất lớn, toàn giá trị trùng hoặc giá trị cực đại.
- **Trường hợp phân phối lệch:** một số khóa hoặc giá trị xuất hiện rất thường xuyên.

Nếu so sánh hai phương án trên cùng một workload, cần dùng cùng các bộ dữ liệu hoặc cùng chuỗi yêu cầu khi điều đó phù hợp. Cách này giảm biến động do khác đầu vào.

Nếu thuật toán làm thay đổi dữ liệu tại chỗ, hãy tạo bản sao đầu vào tương đương cho từng lần chạy. Không để phương án thứ hai vô tình nhận dữ liệu đã được phương án thứ nhất sắp xếp hoặc biến đổi.

## 5. Kích thước và phân phối đầu vào

Một benchmark nên thay đổi kích thước \(n\) trên nhiều mức, không chỉ một điểm. Ví dụ:

\[
n\in\{10^2,10^3,10^4,10^5,10^6\}
\]

Các mức nên phù hợp với khả năng chạy và mục tiêu nghiên cứu. Với mỗi \(n\), cần xác định phân phối dữ liệu:

- Đồng đều.
- Đã sắp xếp.
- Sắp xếp ngược.
- Gần sắp xếp.
- Nhiều phần tử trùng.
- Zipf hoặc phân phối lệch nếu phù hợp.
- Dữ liệu thực đã loại bỏ thông tin nhạy cảm.

Đối với thuật toán có hành vi phụ thuộc cấu trúc đầu vào, trung bình trên một phân phối duy nhất có thể che khuất trường hợp xấu. Nên báo cáo kết quả theo từng nhóm workload và không gộp chúng nếu chúng đại diện cho những chế độ sử dụng khác nhau.

## 6. Cùng điều kiện xây dựng và tiền xử lý

Một nguồn sai lệch phổ biến là tính chi phí tiền xử lý cho một phương án nhưng bỏ qua ở phương án khác.

Giả sử phương án A cần xây chỉ mục trước khi truy vấn, còn B quét dữ liệu trực tiếp. Cần báo cáo ít nhất:

\[
T_A^{\mathrm{total}}=T_A^{\mathrm{build}}+qT_A^{\mathrm{query}}
\]

\[
T_B^{\mathrm{total}}=qT_B^{\mathrm{query}}
\]

Nếu chỉ mục được tái sử dụng qua nhiều phiên, phải xác định số truy vấn \(q\) thực sự chia sẻ cùng phiên bản chỉ mục. Không được phân bổ chi phí xây dựng cho các truy vấn không dùng nó.

Có thể báo cáo riêng:

- Thời gian khởi tạo.
- Thời gian tiền xử lý.
- Thời gian truy vấn ổn định.
- Thời gian cập nhật.
- Tổng thời gian vòng đời.

Hai cách báo cáo không mâu thuẫn; chúng trả lời các câu hỏi khác nhau.

## 7. Cùng môi trường phần cứng và phần mềm

Để so sánh công bằng, nên giữ cố định hoặc ghi lại:

- CPU, số lõi, bộ nhớ RAM và thiết bị lưu trữ.
- Hệ điều hành và phiên bản kernel.
- Trình biên dịch hoặc runtime.
- Cờ tối ưu hóa, thư viện và phiên bản phụ thuộc.
- Chế độ đa luồng và số worker.
- Cấu hình cache, affinity và giới hạn tài nguyên nếu có.
- Nhiệt độ, tần số CPU và trạng thái tiết kiệm năng lượng khi chúng ảnh hưởng phép đo.

Nếu A được biên dịch ở chế độ release còn B chạy debug, kết quả không còn là so sánh cách cài đặt thuần túy. Nếu A dùng thư viện tối ưu SIMD còn B dùng mã vô hướng, điều đó có thể là khác biệt hợp lệ của phương án, nhưng phải được mô tả.

Khi so sánh trên hai máy khác nhau, không nên diễn giải trực tiếp chênh lệch thời gian thành chênh lệch thuật toán. Có thể cần chuẩn hóa theo workload, kiểm soát phần cứng hoặc đo trên cùng máy nếu mục tiêu là cô lập tác động của cách cài đặt.

## 8. Kiểm soát tải nền và thứ tự chạy

Tải nền có thể làm thời gian đo thay đổi:

- Tiến trình khác dùng CPU.
- Bộ nhớ bị tranh chấp hoặc hệ thống phải swap.
- Thiết bị lưu trữ có tác vụ nền.
- Cache và TLB bị ảnh hưởng bởi chương trình trước.
- CPU thay đổi tần số do nhiệt độ hoặc chính sách năng lượng.

Một cách giảm bias là chạy các phương án xen kẽ hoặc ngẫu nhiên thứ tự:

    for each input_size:
        order = randomized_order([A, B, C])

        for implementation in order:
            run_one_trial(implementation, input_size)

Nếu luôn chạy A trước rồi B sau, B có thể được hưởng cache nóng hoặc chịu nhiệt độ CPU cao hơn. Ngẫu nhiên hóa thứ tự giúp phân tán một số ảnh hưởng theo thời gian.

Với các phương án chạy trên cùng dữ liệu và trong cùng giai đoạn, có thể dùng thiết kế ghép cặp (paired runs): đo A và B trên cùng một instance, rồi phân tích chênh lệch từng cặp. Điều này thường giảm nhiễu do độ khó khác nhau giữa các instance.

## 9. Warm-up và trạng thái ổn định

Một số môi trường cần warm-up:

- Runtime có JIT biên dịch.
- Máy ảo hoặc trình thông dịch có cache mã.
- Thư viện khởi tạo bảng hoặc bộ nhớ đệm ở lần đầu.
- CPU và cache chưa ở trạng thái tương tự các lần chạy sau.

Nếu mục tiêu là đo trạng thái ổn định, hãy chạy warm-up trước khi ghi số liệu. Nếu mục tiêu là đo trải nghiệm lần chạy đầu tiên, không được bỏ qua khởi tạo; cần đo riêng cold-start.

Không có một số lần warm-up đúng cho mọi hệ thống. Nên kiểm tra thời gian qua các lần lặp để xem đã ổn định chưa và ghi rõ quy tắc dừng warm-up.

## 10. Đo đúng vùng công việc

Đo thời gian cần xác định rõ ranh giới:

- Chỉ tính lõi thuật toán?
- Có tính cấp phát bộ nhớ?
- Có tính đọc tệp và phân tích cú pháp?
- Có tính sao chép đầu vào?
- Có tính kiểm tra đầu ra?
- Có tính truyền dữ liệu qua mạng hoặc GPU?

Nếu mục tiêu là so sánh lõi thuật toán, có thể đặt đầu vào sẵn trong bộ nhớ và chỉ đo phần xử lý. Nếu mục tiêu là đánh giá ứng dụng, phải tính các chi phí mà người dùng thực sự trải nghiệm.

Không nên đặt việc xác minh kết quả nặng vào vùng đo nếu mục tiêu là đo lõi thuật toán. Tuy nhiên, vẫn phải xác minh kết quả ở một bước riêng để chắc chắn phương án không bỏ qua công việc.

### Ví dụ khung benchmark

    input = make_input(seed, size)

    for implementation in implementations:
        verify_correctness(implementation, copy(input))

    for trial in 1..repetitions:
        order = randomized_order(implementations)

        for implementation in order:
            data = copy(input)
            start = monotonic_clock()
            result = implementation(data)
            elapsed = monotonic_clock() - start
            record(implementation, trial, elapsed)

            verify_result_outside_timed_region(result)

Mã giả minh họa cách tách kiểm tra khỏi vùng đo. Trong một benchmark thật, chi phí sao chép đầu vào phải được tính hoặc loại ra nhất quán theo mục tiêu đã nêu.

## 11. Chọn đồng hồ và đơn vị đo

Nên dùng đồng hồ đơn điệu (monotonic clock) cho thời gian trôi qua vì đồng hồ hệ thống có thể được điều chỉnh. Độ phân giải của đồng hồ phải đủ nhỏ so với vùng công việc được đo.

Nếu thao tác quá ngắn:

- Lặp nhiều lần trong một batch.
- Đo tổng thời gian rồi chia cho số lần lặp, nếu mỗi lần thực sự tương đương.
- Tránh đo từng thao tác với overhead timer lớn hơn thao tác.

Nếu đo GPU hoặc tác vụ bất đồng bộ, cần đồng bộ đúng thời điểm để đảm bảo công việc đã hoàn thành trước khi dừng đồng hồ. Nếu không, benchmark có thể chỉ đo thời gian gửi lệnh.

Ghi đơn vị nhất quán, ví dụ ns, µs, ms hoặc s. Không làm tròn quá sớm vì các khác biệt nhỏ có thể bị che khuất.

## 12. Số lần lặp và thống kê mô tả

Một lần chạy không đủ để mô tả hiệu năng ổn định. Với \(r\) lần đo:

\[
t_1,t_2,\ldots,t_r
\]

có thể báo cáo:

- Trung vị (median): ít nhạy với một số ngoại lệ lớn.
- Trung bình (mean): hữu ích khi tổng chi phí hoặc kỳ vọng là mục tiêu.
- Độ lệch chuẩn: mô tả độ phân tán quanh trung bình.
- Phân vị p90, p95, p99: mô tả phần đuôi khi có đủ mẫu.
- Min/max: cho thấy phạm vi quan sát nhưng rất nhạy với ngoại lệ.
- Khoảng tin cậy: thể hiện bất định của ước lượng.

Không nên chọn thống kê chỉ vì nó làm phương án mình ưa thích trông tốt hơn. Chọn trước chỉ tiêu chính dựa trên câu hỏi nghiên cứu và báo cáo đủ thông tin để người đọc diễn giải.

### Trung bình và trung vị trả lời câu hỏi khác nhau

Nếu thời gian chạy có một số ngoại lệ rất lớn, trung bình có thể tăng mạnh. Trung vị mô tả lần chạy ở giữa và thường phù hợp để tóm tắt độ trễ điển hình. Với hệ thống cần biết tổng công việc CPU hoặc thời gian kỳ vọng, trung bình vẫn quan trọng.

Vì vậy, có thể báo cáo cả hai thay vì xem một chỉ số là luôn đúng.

## 13. Khoảng tin cậy và khác biệt có ý nghĩa

Một chênh lệch nhỏ trong số đo không nhất thiết là khác biệt ổn định. Cần xét:

- Mức biến động giữa các lần chạy.
- Số lượng mẫu.
- Cách lấy mẫu và tính độc lập.
- Khoảng tin cậy của chênh lệch hoặc tỷ số.
- Kích thước hiệu ứng thực tế.

Nếu đo ghép cặp, có thể phân tích các chênh lệch:

\[
d_i=t_{A,i}-t_{B,i}
\]

hoặc tỷ số:

\[
r_i=\frac{t_{A,i}}{t_{B,i}}
\]

Chọn phép phân tích phù hợp với phân phối dữ liệu và câu hỏi. Nếu thời gian lệch phải mạnh, log-ratio hoặc thống kê robust có thể dễ diễn giải hơn.

Không nên kết luận “A nhanh hơn” chỉ vì trung bình A nhỏ hơn B trong một số ít lần chạy. Hãy nêu mức độ bất định và xem chênh lệch có đủ lớn để quan trọng trong ứng dụng hay không.

## 14. Đo nhiều tiêu chí thay vì chỉ thời gian

Một cài đặt nhanh hơn có thể dùng nhiều bộ nhớ hơn hoặc tạo nhiều I/O hơn. Tùy bài toán, nên đo:

| Tiêu chí | Đơn vị hoặc cách đo |
|---|---|
| Thời gian tường | ns, µs, ms, s |
| CPU time | thời gian CPU tiêu thụ |
| Peak memory | byte hoặc MiB |
| Allocation | số lần cấp phát và tổng byte |
| I/O | số byte hoặc số khối đọc/ghi |
| Throughput | yêu cầu/giây hoặc phần tử/giây |
| Latency | phân phối thời gian mỗi yêu cầu |
| Năng lượng | joule hoặc năng lượng trên mỗi tác vụ |
| Chất lượng kết quả | sai số, tỷ lệ xấp xỉ hoặc độ chính xác |

Nếu nhiều tiêu chí xung đột, hãy trình bày biên Pareto hoặc xác định tiêu chí ưu tiên từ yêu cầu hệ thống. Không nên cộng thời gian, byte và năng lượng thành một điểm số nếu chưa có mô hình trọng số rõ ràng.

## 15. Thuật toán ngẫu nhiên và seed

Với thuật toán ngẫu nhiên, kết quả phụ thuộc cả đầu vào và lựa chọn ngẫu nhiên. Một lần chạy có thể không đại diện.

Nên:

1. Ghi seed hoặc cơ chế sinh ngẫu nhiên để tái lập.
2. Chạy nhiều seed độc lập.
3. Dùng cùng tập instance cho các phương án khi có thể.
4. Phân biệt ngẫu nhiên trong dữ liệu với ngẫu nhiên trong thuật toán.
5. Báo cáo phân phối thời gian và chất lượng, không chỉ một lần chạy tốt nhất.

Seed cố định giúp tái lập một lần đo nhưng không chứng minh hiệu năng trung bình. Nếu chỉ chọn seed thuận lợi, kết quả có thể bị thiên lệch. Có thể công bố một tập seed đã định trước và giữ nguyên cho toàn bộ phương án.

## 16. So sánh thuật toán xấp xỉ và heuristic

Khi một phương án trả lời nhanh nhưng không đảm bảo tối ưu, còn phương án khác chậm hơn nhưng chính xác, so sánh chỉ bằng thời gian là không công bằng.

Nên báo cáo ít nhất:

- Thời gian chạy.
- Giá trị mục tiêu hoặc chất lượng đầu ra.
- Tính khả thi và tỷ lệ vi phạm ràng buộc.
- Sai số hoặc approximation ratio nếu biết.
- Độ biến động qua các lần chạy.

Nếu có OPT cho instance nhỏ, có thể dùng nó làm chuẩn chất lượng. Với instance lớn không tính được OPT, có thể dùng cận dưới, lời giải tốt nhất đã biết hoặc một chuẩn độc lập; phải ghi rõ đó là chuẩn nào và không gọi heuristic là nghiệm tối ưu.

Một đồ thị thời gian–chất lượng thường hữu ích hơn một bảng xếp hạng theo thời gian đơn lẻ.

## 17. Benchmark vi mô và benchmark ứng dụng

**Microbenchmark** đo một thao tác nhỏ hoặc một đoạn mã cô lập. Nó giúp tìm chi phí của phép toán, cấu trúc dữ liệu hoặc nhánh cụ thể.

**Benchmark ứng dụng** đo toàn bộ đường đi xử lý trong bối cảnh sử dụng thực tế, gồm parsing, cấp phát, I/O, đồng bộ và các thành phần liên quan.

Microbenchmark dễ kiểm soát nhưng có nguy cơ không đại diện cho ứng dụng. Một hàm nhanh hơn 20% trong vòng lặp cô lập có thể không làm ứng dụng nhanh hơn nếu phần đó chỉ chiếm 1% tổng thời gian.

Theo định luật Amdahl, nếu phần được tăng tốc chiếm tỷ lệ \(f\) thời gian và nhanh hơn \(s\) lần, speedup tổng thể bị chặn:

\[
\operatorname{Speedup}
=\frac{1}{(1-f)+f/s}
\]

Ví dụ, nếu chỉ 10% thời gian ứng dụng nằm trong hàm được tối ưu và hàm đó nhanh hơn 2 lần:

\[
\operatorname{Speedup}
=\frac1{0{,}9+0{,}1/2}
\approx1{,}053
\]

Toàn ứng dụng chỉ nhanh hơn khoảng 5,3%, dù microbenchmark của hàm cho thấy cải thiện 100%.

## 18. Tránh các nguồn thiên lệch phổ biến

**Khác dữ liệu đầu vào.** Tạo cùng instance hoặc cùng workload cho mọi phương án.

**Khác cờ biên dịch.** Dùng cấu hình tương đương và ghi rõ các tối ưu có chủ đích.

**Chỉ chạy một lần.** Lặp lại đủ để ước lượng biến động.

**Chạy luôn một thứ tự cố định.** Xen kẽ hoặc ngẫu nhiên thứ tự để giảm ảnh hưởng thời gian.

**Không warm-up trong runtime cần warm-up.** Tách cold-start và steady-state.

**Đo cả chi phí kiểm tra ở một phương án.** Tách xác minh khỏi vùng đo hoặc áp dụng cùng quy tắc.

**Không dùng kết quả đầu ra.** Trình biên dịch có thể loại bỏ phép tính không tạo tác dụng quan sát được; tiêu thụ kết quả theo cách phù hợp.

**Không đồng bộ tác vụ bất đồng bộ.** Đảm bảo công việc hoàn thành trước khi dừng đồng hồ.

**Chỉ báo cáo best run.** Best run thường phản ánh điều kiện thuận lợi, không đại diện độ trễ điển hình.

**Chọn workload sau khi xem kết quả.** Xác định trước các nhóm workload và chỉ tiêu chính để tránh cherry-picking.

**So sánh kết quả không cùng chất lượng.** Kiểm tra tính đúng đắn và đo chất lượng đầu ra cùng thời gian.

**Ngoại suy quá xa.** Mô hình đo ở kích thước nhỏ có thể không dự đoán đúng khi dữ liệu vượt cache hoặc RAM.

## 19. Ví dụ thiết kế benchmark cho hai thuật toán sắp xếp

Giả sử cần so sánh Merge Sort và Quick Sort:

### Hợp đồng

- Cả hai sắp xếp cùng kiểu số nguyên theo thứ tự tăng dần.
- Đầu ra phải chứa đúng các phần tử đầu vào.
- Nếu ứng dụng cần ổn định, Quick Sort phải được thay bằng biến thể ổn định hoặc không được coi là tương đương.

### Workload

- Mảng ngẫu nhiên đồng đều.
- Mảng đã tăng dần.
- Mảng giảm dần.
- Mảng có nhiều phần tử trùng.
- Kích thước từ \(10^3\) đến \(10^7\), tùy bộ nhớ.

### Điều kiện đo

- Cùng máy, cùng compiler và cùng cờ tối ưu hóa phù hợp.
- Mỗi lần chạy nhận bản sao mới của cùng dữ liệu.
- Warm-up nếu runtime cần.
- Thứ tự chạy A/B được xen kẽ hoặc ngẫu nhiên.
- Thực hiện nhiều lần và ghi median, mean, p95 nếu số mẫu đủ.

### Tiêu chí

- Thời gian sắp xếp.
- Bộ nhớ phụ đỉnh.
- Số lần cấp phát.
- Kiểm tra thứ tự và tính bảo toàn phần tử.
- Độ ổn định nếu hợp đồng yêu cầu.

### Báo cáo

Trình bày kết quả theo từng kích thước và loại dữ liệu. Không gộp tất cả workload thành một trung bình duy nhất nếu phân phối sử dụng thực tế chưa được xác định.

## 20. Mẫu bảng báo cáo kết quả

Một báo cáo benchmark có thể dùng bảng:

| Workload | \(n\) | Phương án | Median | p95 | Peak memory | Kiểm tra đúng |
|---|---:|---|---:|---:|---:|---|
| Ngẫu nhiên | 100.000 | A | ... | ... | ... | PASS |
| Ngẫu nhiên | 100.000 | B | ... | ... | ... | PASS |
| Đã sắp xếp | 100.000 | A | ... | ... | ... | PASS |
| Đã sắp xếp | 100.000 | B | ... | ... | ... | PASS |

Kèm theo bảng, báo cáo cần nêu:

- Máy và phần mềm.
- Cách sinh dữ liệu và seed.
- Số lần lặp.
- Warm-up và cách đo.
- Định nghĩa từng chỉ số.
- Cách xử lý ngoại lệ hoặc timeout.
- Mã nguồn benchmark hoặc cách tái lập nếu có thể chia sẻ.

Không điền số liệu giả định vào bảng kết quả thực nghiệm. Nếu chưa đo, giữ ô trống hoặc ghi rõ chưa có dữ liệu.

## 21. Quy trình so sánh công bằng

1. **Đặt câu hỏi:** xác định điều cần so sánh và mục tiêu sử dụng.
2. **Chốt hợp đồng:** bảo đảm các phương án giải cùng bài toán và cùng yêu cầu đầu ra.
3. **Chọn tiêu chí:** thời gian, bộ nhớ, I/O, chất lượng, throughput hoặc latency.
4. **Xây workload:** gồm dữ liệu phổ biến, bất lợi, biên và phân phối thực tế.
5. **Giữ cùng đầu vào:** dùng cùng instance hoặc cặp dữ liệu tương đương; khôi phục dữ liệu trước mỗi lần chạy.
6. **Kiểm soát môi trường:** máy, runtime, compiler, cờ tối ưu hóa, số worker và tải nền.
7. **Tách tiền xử lý:** quyết định rõ khoản nào nằm trong tổng chi phí và báo cáo riêng khi cần.
8. **Xác minh đúng đắn:** kiểm tra kết quả trước khi diễn giải hiệu năng.
9. **Thiết kế phép đo:** chọn đồng hồ, vùng đo, warm-up, đồng bộ và số lần lặp.
10. **Giảm bias:** ghép cặp hoặc ngẫu nhiên thứ tự chạy; ghi seed cho thuật toán ngẫu nhiên.
11. **Phân tích thống kê:** báo cáo mean/median/percentile và khoảng bất định phù hợp.
12. **Đánh giá đa tiêu chí:** xem tradeoff giữa tốc độ, bộ nhớ, chất lượng và I/O.
13. **Tái lập:** ghi môi trường, mã benchmark, dữ liệu và quy tắc tính chỉ số.
14. **Kết luận trong phạm vi:** chỉ suy rộng đến workload và điều kiện đã đo hoặc đã chứng minh.

## 22. Bài tập tự kiểm tra

**Bài 1.** Hai cách cài đặt sắp xếp cùng trả về dãy tăng dần, nhưng chỉ một cách bảo đảm ổn định. Có thể kết luận chúng tương đương không?

Đáp án: Chỉ khi hợp đồng không yêu cầu ổn định. Nếu thứ tự tương đối của phần tử có khóa bằng nhau có ý nghĩa, hai phương án không tương đương chức năng.

**Bài 2.** Một phương án tốn 2 giây tiền xử lý và 1 ms mỗi truy vấn; phương án khác không tiền xử lý và tốn 5 ms mỗi truy vấn. Với 100 truy vấn, tổng thời gian mỗi phương án là bao nhiêu?

Đáp án:

\[
T_A=2+100\cdot0{,}001=2{,}1\text{ s}
\]

\[
T_B=100\cdot0{,}005=0{,}5\text{ s}
\]

Trong giai đoạn này, phương án B nhanh hơn về tổng thời gian dù truy vấn riêng lẻ chậm hơn.

**Bài 3.** Vì sao cần chạy warm-up cho một runtime có JIT?

Đáp án: Những lần chạy đầu có thể bao gồm biên dịch mã, khởi tạo và tối ưu hóa runtime; warm-up giúp đo trạng thái ổn định nếu đó là mục tiêu benchmark. Cold-start vẫn cần đo riêng nếu nó quan trọng với ứng dụng.

**Bài 4.** Một hàm chiếm 20% thời gian ứng dụng và được tăng tốc 4 lần. Speedup tổng thể theo Amdahl xấp xỉ bao nhiêu?

Đáp án:

\[
\operatorname{Speedup}
=\frac1{0{,}8+0{,}2/4}
=\frac1{0{,}85}
\approx1{,}176
\]

Toàn ứng dụng nhanh hơn khoảng 17,6%.

**Bài 5.** Nếu một thuật toán xấp xỉ nhanh hơn nhưng trả lời kém chính xác hơn, cần báo cáo gì?

Đáp án: Thời gian và chất lượng đầu ra theo cùng bộ instance, gồm sai số hoặc tỷ lệ xấp xỉ, tính khả thi và độ biến động qua các lần chạy.

**Bài 6.** Tại sao chỉ báo cáo lần chạy nhanh nhất dễ gây hiểu nhầm?

Đáp án: Best run thường xảy ra trong điều kiện thuận lợi và không phản ánh phân phối thời gian hay biến động mà người dùng gặp.

**Bài 7.** Khi đo hai phương án trên cùng instance, vì sao thiết kế ghép cặp có ích?

Đáp án: Chênh lệch từng cặp chịu ảnh hưởng ít hơn từ việc instance này khó hơn instance khác, giúp so sánh trực tiếp trên cùng điều kiện đầu vào.

## 23. Kết luận

So sánh thực nghiệm công bằng bắt đầu từ cùng bài toán và cùng hợp đồng kết quả. Khi hai phương án khác chất lượng, cần đo cả thời gian lẫn sai số hoặc tỷ lệ xấp xỉ. Khi có tiền xử lý, cập nhật hoặc chi phí xây chỉ mục, cần xác định rõ phạm vi chia sẻ và báo cáo cả tổng chi phí lẫn chi phí từng giai đoạn.

Workload, phần cứng, phần mềm, cờ biên dịch, warm-up, thứ tự chạy và số lần lặp đều có thể làm thay đổi kết quả. Một báo cáo đáng tin cậy phải mô tả các điều kiện đó, dùng thống kê phù hợp và tránh chọn riêng những lần chạy thuận lợi. Kết luận chỉ nên áp dụng cho workload và môi trường đã đo; muốn suy rộng cần thêm dữ liệu hoặc mô hình có bảo đảm.
