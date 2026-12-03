# Chuyển câu hỏi phân tích thành giả thuyết có thể kiểm tra

Phân tích thực nghiệm bắt đầu từ một câu hỏi cụ thể về hành vi của thuật toán, sau đó chuyển câu hỏi thành giả thuyết có thể kiểm tra bằng dữ liệu đo. Thay vì nói chung chung rằng một thuật toán “nhanh hơn” hoặc “mở rộng tốt hơn”, cần xác định workload nào được xét, kích thước đầu vào ra sao, đại lượng nào được đo và mức cải thiện nào được xem là có ý nghĩa.

Ví dụ, câu hỏi “Merge sort có tốt hơn insertion sort không?” chưa đủ để thiết kế thí nghiệm. Một giả thuyết có thể kiểm tra rõ hơn là: “Trên các mảng ngẫu nhiên có ít nhất 100.000 phần tử, merge sort có thời gian trung vị thấp hơn insertion sort; trên mảng gần sắp xếp với tối đa \(2n\) nghịch thế, insertion sort có thể nhanh hơn.” Giả thuyết này nêu được thuật toán, loại dữ liệu, miền kích thước và đại lượng quan sát.

Bài học này trình bày cách xác định câu hỏi, xây dựng giả thuyết, chọn biến và workload, thiết kế benchmark công bằng, thu thập và phân tích số đo, kiểm tra xu hướng độ phức tạp, và báo cáo kết quả có thể tái lập.

## 1. Phân tích thực nghiệm bổ sung cho phân tích lý thuyết

Phân tích lý thuyết xây dựng mô hình và suy ra giới hạn hoặc xu hướng tăng trưởng. Ví dụ, merge sort có thời gian \(O(n\log n)\), còn insertion sort có worst-case \(O(n^2)\). Những cận này giúp hiểu thuật toán khi kích thước tăng lớn.

Phân tích thực nghiệm đo cách triển khai cụ thể chạy trên một hệ thống cụ thể, với dữ liệu và cấu hình xác định. Nó giúp trả lời các câu hỏi mà ký hiệu tiệm cận không tự trả lời:

- Với kích thước dữ liệu thường gặp, thuật toán nào chạy nhanh hơn?
- Hằng số ẩn và chi phí cấp phát ảnh hưởng ra sao?
- Thuật toán có dùng nhiều bộ nhớ hoặc I/O hơn không?
- Cache, compiler, runtime và cấu trúc dữ liệu có làm thay đổi kết quả không?
- Điểm giao nhau giữa hai phương án nằm ở kích thước nào?

Hai cách tiếp cận hỗ trợ lẫn nhau. Lý thuyết gợi ý xu hướng cần kiểm tra; thực nghiệm cho thấy hành vi của một cài đặt trong môi trường quan sát. Một benchmark không chứng minh được cận tiệm cận cho mọi đầu vào, còn một cận tiệm cận không dự đoán chính xác thời gian trên mọi máy.

## 2. Chuyển câu hỏi rộng thành giả thuyết kiểm tra được

Một giả thuyết thực nghiệm cần mô tả điều có thể quan sát và có thể bị dữ liệu bác bỏ. Nên tránh các từ mơ hồ như “tốt hơn”, “nhanh”, “ổn định” nếu chưa định nghĩa cách đo.

Một giả thuyết tốt thường nêu:

1. **Đối tượng so sánh:** thuật toán, cấu trúc dữ liệu hoặc phiên bản nào?
2. **Workload:** loại dữ liệu, phân bố và thao tác nào?
3. **Miền kích thước:** thử ở những giá trị \(n\), \(V\), \(E\) hoặc tham số nào?
4. **Đại lượng đo:** thời gian, throughput, độ trễ, bộ nhớ, số I/O hay một chỉ số khác?
5. **Mức khác biệt kỳ vọng:** nhanh hơn bao nhiêu, hoặc xu hướng nào được dự đoán?
6. **Điều kiện môi trường:** phần cứng, runtime, giới hạn bộ nhớ và cấu hình nào?

Ví dụ:

- Câu hỏi rộng: “Hash set có tốt hơn cây tìm kiếm không?”
- Giả thuyết kiểm tra được: “Với một triệu khóa nguyên phân biệt và một workload gồm 80% truy vấn tìm kiếm, 10% thêm và 10% xóa, hash set có throughput tìm kiếm cao hơn cây tìm kiếm cân bằng trên cùng máy; bộ nhớ đỉnh của hash set có thể lớn hơn.”

Giả thuyết không nhất thiết phải đúng. Mục tiêu là nêu rõ dự đoán trước khi xem kết quả để tránh điều chỉnh câu chuyện theo dữ liệu đã đo.

## 3. Đặt giả thuyết không và giả thuyết đối

Khi dùng kiểm định thống kê, thường xây dựng hai giả thuyết:

- \(H_0\) (giả thuyết không): không có khác biệt hoặc không có hiệu ứng theo đại lượng đang xét.
- \(H_1\) (giả thuyết đối): có khác biệt hoặc có hiệu ứng theo hướng được quan tâm.

Ví dụ, gọi \(T_A\) và \(T_B\) là thời gian chạy của hai thuật toán trên cùng workload. Nếu muốn kiểm tra A nhanh hơn B, có thể đặt:

\[
H_0:\ \operatorname{median}(T_A)\geq
\operatorname{median}(T_B)
\]

\[
H_1:\ \operatorname{median}(T_A)<
\operatorname{median}(T_B)
\]

Trong một số thiết kế, có thể so sánh trung bình, trung vị hoặc phân bố của hiệu số từng cặp. Phải chọn đại lượng phù hợp với câu hỏi và phân bố dữ liệu.

Không nên chọn kiểm định trước rồi mới tìm một câu hỏi phù hợp. Câu hỏi, đơn vị quan sát, thiết kế ghép cặp và phân bố số đo quyết định phương pháp phân tích thống kê thích hợp.

## 4. Xác định biến độc lập, biến phụ thuộc và biến kiểm soát

Một thí nghiệm rõ ràng phân biệt ba nhóm biến.

**Biến độc lập** là yếu tố được thay đổi có chủ đích, ví dụ:

- Thuật toán A hay B.
- Kích thước đầu vào \(n\).
- Mật độ đồ thị hoặc số cạnh \(E\).
- Kích thước block, buffer hoặc tile.
- Tỷ lệ truy vấn đọc/ghi.
- Phân bố dữ liệu.

**Biến phụ thuộc** là đại lượng được đo, chẳng hạn thời gian chạy, throughput, p95 latency, peak memory hoặc số lần đọc block.

**Biến kiểm soát** là yếu tố cần giữ giống nhau giữa các phương án: phần cứng, phiên bản compiler, mức tối ưu, dữ liệu đầu vào, giới hạn bộ nhớ, cách khởi tạo và cách đo.

Nếu thay đổi nhiều yếu tố cùng lúc, khó xác định yếu tố nào gây ra khác biệt. Khi cần khảo sát nhiều yếu tố, có thể thiết kế thí nghiệm nhân tố (factorial design) để thay đổi chúng có hệ thống và phân tích cả hiệu ứng riêng lẫn tương tác.

## 5. Định nghĩa workload và kích thước đầu vào

Một con số \(n\) không mô tả đầy đủ mọi đầu vào. Cần chọn tham số phản ánh lượng công việc thực tế.

| Miền bài toán | Tham số kích thước và cấu trúc nên ghi |
|---|---|
| Mảng | \(n\), số giá trị phân biệt, số nghịch thế, tỷ lệ phần tử trùng |
| Đồ thị | \(V\), \(E\), mật độ, bậc lớn nhất, số thành phần |
| Chuỗi | Độ dài, bảng chữ cái, tỷ lệ lặp, phân bố mẫu |
| Cơ sở dữ liệu | Số bản ghi, kích thước bản ghi, số truy vấn, selectivity |
| Thuật toán số | Số phần tử, số bit mỗi giá trị, độ chính xác yêu cầu |
| I/O | Tổng byte, kích thước block, working set, tỷ lệ đọc/ghi |

Nếu thuật toán phụ thuộc cả số đỉnh lẫn số cạnh, chỉ báo cáo \(V\) có thể làm kết quả khó diễn giải. Với đồ thị, hai đầu vào có cùng \(V\) nhưng \(E\) khác nhau có thể tạo lượng công việc rất khác.

Nên mô tả cả kích thước và hình dạng dữ liệu. Với mảng, có thể tạo các workload đã sắp xếp, gần sắp xếp, đảo ngược, ngẫu nhiên và có nhiều giá trị trùng. Với đồ thị, có thể dùng đồ thị thưa, dày, phân cụm hoặc có bậc phân bố lệch.

## 6. Chọn dữ liệu thử nghiệm đại diện

Một benchmark đáng tin cậy thường kết hợp nhiều nguồn dữ liệu:

- **Dữ liệu tổng hợp:** dễ kiểm soát kích thước và thuộc tính, phù hợp kiểm tra giả thuyết cụ thể.
- **Dữ liệu thực:** phản ánh cấu trúc và phân bố trong ứng dụng, giúp đánh giá tính đại diện.
- **Dữ liệu biên hoặc bất lợi:** kiểm tra trường hợp cực đoan, lỗi và suy giảm hiệu năng.
- **Dữ liệu đối kháng:** kiểm tra hành vi khi đầu vào được thiết kế để gây khó cho thuật toán.

Không nên chỉ dùng một bộ dữ liệu ngẫu nhiên rồi kết luận cho mọi workload. Dữ liệu ngẫu nhiên đều có thể không đại diện cho dữ liệu có cụm, lệch, trùng lặp hoặc có thứ tự.

Khi sinh dữ liệu ngẫu nhiên, cần lưu seed và cách sinh. Cùng seed giúp tái tạo một bộ dữ liệu cụ thể, nhưng để đánh giá độ nhạy với dữ liệu, nên dùng nhiều seed độc lập thay vì chỉ một bộ.

## 7. Chọn baseline công bằng

Baseline là phương án tham chiếu để đánh giá một thay đổi. Baseline nên là một cách triển khai hợp lý, có chất lượng và phù hợp cùng yêu cầu.

Khi so sánh hai thuật toán:

- Dùng cùng dữ liệu và cùng thứ tự dữ liệu.
- Bảo đảm cả hai trả cùng kết quả hoặc cùng mức chất lượng.
- Dùng cùng môi trường compiler/runtime và mức tối ưu nếu có thể.
- Tính cùng phạm vi công việc, bao gồm khởi tạo và tiền xử lý khi ứng dụng thực sự phải trả chi phí đó.
- Không để một phương án được dùng cache nóng trong khi phương án kia bị đo cache lạnh.
- Không so sánh một bản debug với một bản release.
- Ghi rõ thư viện và cấu hình riêng của từng phương án.

Có trường hợp cần báo cáo hai loại thời gian: thời gian kernel (chỉ phần lõi thuật toán) và thời gian end-to-end (gồm đọc dữ liệu, chuyển đổi, cấp phát, tiền xử lý và ghi kết quả). Hai con số trả lời hai câu hỏi khác nhau.

## 8. Thiết kế vòng đo benchmark

Một lần chạy đơn lẻ hiếm khi đủ để kết luận. Thời gian đo có thể thay đổi do hệ điều hành, lập lịch CPU, cache, bộ gom rác, JIT, nhiệt độ hoặc tiến trình nền.

Một vòng benchmark có thể gồm:

1. Tạo hoặc nạp dữ liệu ngoài vùng đo nếu không muốn tính chi phí sinh dữ liệu.
2. Khởi tạo trạng thái thuật toán.
3. Thực hiện warm-up nếu runtime có JIT hoặc cache cần ổn định.
4. Bắt đầu đồng hồ ngay trước vùng công việc cần đo.
5. Chạy thuật toán và buộc kết quả được sử dụng để tránh compiler loại bỏ công việc.
6. Dừng đồng hồ sau khi hoàn thành đúng phạm vi đã định.
7. Kiểm tra kết quả đúng.
8. Ghi lại số đo và metadata của lần chạy.

Pseudocode:

    for each workload:
        input = prepareInput(workload)

        for each algorithm:
            for repetition = 1 to R:
                state = makeFreshState(input)
                warmUpIfNeeded(algorithm, state)

                start = clock()
                result = algorithm(state)
                elapsed = clock() - start

                verify(result)
                record(algorithm, workload, repetition, elapsed)

Nếu thời gian chạy rất ngắn, đồng hồ có độ phân giải thấp và overhead của harness có thể chi phối. Khi đó có thể lặp kernel nhiều lần trong một lần đo, nhưng phải tránh việc trạng thái dữ liệu thay đổi làm các lần lặp sau không còn cùng workload.

## 9. Warm-up, thứ tự chạy và cache

Warm-up giúp runtime JIT biên dịch mã nóng, cấp phát vùng nhớ hoặc nạp dữ liệu cần thiết trước khi đo. Tuy nhiên, warm-up cũng làm cache nóng. Vì vậy phải quyết định rõ muốn đo:

- **Cold-start:** chi phí lần đầu, gồm khởi tạo, nạp thư viện, JIT hoặc đọc dữ liệu lần đầu.
- **Steady-state:** hiệu năng sau khi chương trình đã ổn định.
- **Cache-hot:** dữ liệu được giữ trong cache hoặc buffer pool.
- **Cache-cold:** working set chưa có trong tầng cache mục tiêu.

Không nên trộn các loại số đo này trong một tập kết quả.

Thứ tự chạy cũng có thể gây thiên lệch. Nếu luôn chạy A trước B, B có thể hưởng lợi từ cache nóng hoặc bị bất lợi vì máy nóng lên. Có thể ngẫu nhiên hóa thứ tự A/B theo từng cặp hoặc luân phiên có kiểm soát.

Khi đo cache-cold, phải định nghĩa cách tạo trạng thái lạnh và ghi rõ phương pháp. Việc xóa cache toàn hệ thống có thể không khả thi hoặc tạo điều kiện khác workload thật.

## 10. Số lần lặp và đơn vị quan sát

Cần lặp đủ để ước lượng độ biến thiên, nhưng không có một con số cố định phù hợp mọi benchmark.

- Thời gian chạy dài và ổn định có thể cần ít lần lặp hơn.
- Kernel rất ngắn hoặc môi trường nhiễu cần nhiều lần lặp hơn.
- Dữ liệu có biến thiên lớn cần nhiều mẫu hoặc nhiều seed hơn.
- So sánh ghép cặp nên chạy cả hai phương án trên cùng workload và cùng điều kiện gần nhau.

Phải phân biệt **một lần chạy**, **một batch gồm nhiều thao tác** và **một quan sát thống kê**. Nếu một batch có 10.000 truy vấn, throughput của batch không phải 10.000 quan sát độc lập.

Lặp cùng một đầu vào đo độ nhiễu của runtime trên đầu vào đó; lặp nhiều seed đo thêm độ biến thiên do dữ liệu. Hai nguồn biến thiên cần được phân tích riêng khi chúng quan trọng.

## 11. Chọn chỉ số đo phù hợp

Không có một chỉ số duy nhất mô tả mọi khía cạnh hiệu năng.

| Chỉ số | Ý nghĩa | Khi hữu ích |
|---|---|---|
| Wall-clock time | Thời gian thực từ bắt đầu đến kết thúc | So sánh thời gian người dùng chờ |
| CPU time | Thời gian CPU thực sự được dùng | Phân biệt tính toán với chờ I/O |
| Throughput | Số đơn vị công việc mỗi giây | Hệ thống xử lý batch hoặc nhiều yêu cầu |
| Latency | Thời gian một yêu cầu hoàn thành | Dịch vụ tương tác |
| p50 / p95 / p99 | Phân vị độ trễ | Hiểu tail latency |
| Peak memory / RSS | Bộ nhớ đỉnh hoặc bộ nhớ thường trú | Đánh giá giới hạn RAM |
| Allocations | Số hoặc tổng byte cấp phát | Phát hiện chi phí cấp phát |
| I/O bytes và I/O operations | Dữ liệu và số thao tác đọc/ghi | Thuật toán ngoài bộ nhớ |
| Cache misses | Lần truy cập không tìm thấy dữ liệu trong cache | Phân tích locality |
| Energy | Năng lượng tiêu thụ | Thiết bị hạn chế năng lượng |

Throughput cao không đồng nghĩa latency thấp. Một hệ thống batch có thể đạt throughput cao khi gom nhiều yêu cầu nhưng vẫn có độ trễ lớn cho từng yêu cầu. Tương tự, wall-clock thấp có thể đổi bằng mức sử dụng CPU hoặc bộ nhớ cao hơn.

Chọn chỉ số chính trước khi chạy thí nghiệm; các chỉ số phụ giúp giải thích nguyên nhân và đánh giá trade-off.

## 12. Phân tích số đo: trung vị, độ phân tán và khoảng tin cậy

Thời gian chạy thường có phân bố lệch và có outlier do tiến trình nền hoặc sự kiện hệ thống. Vì vậy nên báo cáo nhiều hơn một số trung bình.

Các thống kê thường dùng:

- **Mean:** trung bình cộng, hữu ích khi tổng chi phí hoặc kỳ vọng là đại lượng quan tâm, nhưng nhạy với outlier.
- **Median:** trung vị, mô tả lần chạy điển hình và bền vững hơn với một số outlier.
- **Standard deviation:** độ lệch chuẩn, mô tả độ phân tán quanh trung bình.
- **IQR:** khoảng tứ phân vị \(Q_3-Q_1\), bền vững hơn với outlier.
- **Confidence interval:** khoảng tin cậy cho một tham số như trung bình, trung vị hoặc chênh lệch.

Không nên loại bỏ số đo chậm chỉ vì chúng làm kết quả kém đẹp. Nếu loại một mẫu do lỗi đo, phải có tiêu chí định trước và ghi lại lý do. Nếu độ trễ đuôi là một phần workload, p95/p99 có thể quan trọng hơn trung vị.

Khoảng tin cậy giúp thể hiện độ bất định. Một khoảng tin cậy 95% không có nghĩa 95% số đo nằm trong khoảng; nó mô tả tính chất của phương pháp tạo khoảng qua các mẫu lặp lại. Cần nêu rõ đang tính khoảng cho đại lượng nào và bằng phương pháp nào.

## 13. So sánh ghép cặp và hiệu ứng thực tế

Nếu A và B được chạy trên cùng một bộ dữ liệu, có thể ghép cặp số đo theo workload hoặc seed. Với cặp thứ \(i\), tính:

\[
d_i=T_{A,i}-T_{B,i}
\]

hoặc tỷ số:

\[
r_i=\frac{T_{A,i}}{T_{B,i}}
\]

Phân tích chênh lệch hoặc tỷ số ghép cặp thường loại bớt biến thiên giữa các bộ dữ liệu. Tuy nhiên, cần chọn phép biến đổi phù hợp; thời gian thường có phân bố lệch nên log-ratio có thể hữu ích.

Bên cạnh ý nghĩa thống kê, cần đánh giá ý nghĩa thực tế. Một cải thiện 0,5% có thể không đáng kể nếu sai số đo và chi phí vận hành lớn hơn; một cải thiện 20% có thể rất quan trọng dù số mẫu ít hơn.

Không nên chỉ báo cáo p-value. Cần báo cáo độ lớn hiệu ứng, khoảng tin cậy, số mẫu, phương pháp kiểm định và điều kiện thí nghiệm.

## 14. Kiểm tra xu hướng tăng trưởng theo kích thước

Để kiểm tra một giả thuyết về độ phức tạp, đo nhiều kích thước đầu vào theo thang tăng đủ rộng. Ví dụ:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,8\cdot10^3,\ldots\}
\]

Quan sát thời gian \(T(n)\) khi tăng \(n\):

- Nếu \(T(2n)/T(n)\) gần 2 trong một vùng kích thước, hành vi có thể gần tuyến tính.
- Nếu tỷ số gần 4, hành vi có thể gần bậc hai.
- Nếu tỷ số gần \(2\log(2n)/\log n\), xu hướng có thể gần \(n\log n\).

Đây là dấu hiệu thực nghiệm, không phải chứng minh. Hằng số ẩn, cache, cấp phát, compiler và kích thước dữ liệu có thể làm tỷ số thay đổi theo vùng.

Có thể vẽ biểu đồ log-log. Nếu \(T(n)\approx c n^a\), đồ thị \(\log T\) theo \(\log n\) có độ dốc gần \(a\) trong vùng mà mô hình lũy thừa phù hợp. Nhưng không nên ép mọi thuật toán vào một hàm \(n^a\): \(n\log n\), nhiều pha cache và các thuật toán có ngưỡng chuyển đổi có thể không tạo đường thẳng ổn định.

## 15. Ví dụ thiết kế thí nghiệm: insertion sort và merge sort

Giả sử muốn kiểm tra giả thuyết insertion sort phù hợp với mảng gần sắp xếp, còn merge sort phù hợp với mảng ngẫu nhiên lớn.

**Câu hỏi:** Với cùng số phần tử \(n\), thời gian của hai thuật toán thay đổi thế nào theo số nghịch thế \(I\)?

**Giả thuyết:**

- Trên mảng đã sắp xếp hoặc có \(I=O(n)\), insertion sort có thời gian gần tuyến tính và có thể nhanh hơn merge sort ở kích thước vừa.
- Trên mảng ngẫu nhiên với \(I=\Theta(n^2)\), insertion sort tăng gần bậc hai, còn merge sort tăng gần \(n\log n\).
- Khi \(n\) đủ lớn, merge sort sẽ vượt insertion sort trên workload ngẫu nhiên.

**Thiết kế:**

1. Chọn nhiều kích thước \(n\), từ nhỏ đến lớn.
2. Với mỗi \(n\), tạo các bộ dữ liệu đã sắp xếp, gần sắp xếp, ngẫu nhiên và đảo ngược.
3. Đo hoặc tính số nghịch thế \(I\) để xác nhận đặc trưng dữ liệu.
4. Dùng cùng bản sao đầu vào cho cả hai thuật toán.
5. Chạy warm-up và nhiều lần lặp, ngẫu nhiên hóa thứ tự A/B.
6. Ghi wall-clock time, số phép so sánh, số lần dịch chuyển và bộ nhớ phụ.
7. Kiểm tra kết quả sau mỗi lần chạy.

**Diễn giải:** Nếu insertion sort nhanh trên dữ liệu gần sắp xếp, kết quả phù hợp với cận theo tham số \(O(n+I)\). Nếu nó chậm trên dữ liệu ngẫu nhiên lớn, điều đó phù hợp với \(I=\Theta(n^2)\). Không thể từ một bộ dữ liệu gần sắp xếp kết luận insertion sort có worst-case tuyến tính.

## 16. Đo riêng kernel và toàn bộ pipeline

Một benchmark có thể đo hai phạm vi:

- **Kernel benchmark:** chỉ đo phần lõi thuật toán, với dữ liệu đã sẵn trong bộ nhớ.
- **End-to-end benchmark:** đo toàn bộ quy trình mà người dùng thực sự trải qua, gồm đọc dữ liệu, parse, cấp phát, tiền xử lý, tính toán, chuyển đổi và ghi kết quả.

Ví dụ, một thuật toán tìm kiếm có kernel rất nhanh nhưng cần xây chỉ mục tốn nhiều thời gian. Nếu chỉ có một truy vấn, phương án không dùng chỉ mục có thể nhanh hơn. Nếu có hàng triệu truy vấn, chi phí xây chỉ mục có thể được phân bổ và trở nên hợp lý.

Cần ghi rõ phạm vi đồng hồ. Nếu thời gian tạo dữ liệu không thuộc ứng dụng thật, có thể loại khỏi kernel benchmark; nếu ứng dụng phải đọc và parse tệp mỗi lần, end-to-end benchmark phải tính phần đó.

## 17. Kiểm tra tính đúng đắn và tránh benchmark sai

Một chương trình nhanh nhưng trả kết quả sai không phải phương án tối ưu. Mỗi lần đo hoặc mỗi batch cần có cách xác minh:

- So sánh kết quả với implementation tham chiếu trên dữ liệu nhỏ.
- Kiểm tra invariant hoặc điều kiện đầu ra.
- Kiểm tra checksum hoặc tổng kiểm tra khi dữ liệu lớn.
- Xác nhận số phần tử, số bản ghi hoặc số cạnh đầu ra đúng.
- Kiểm tra trường hợp biên và đầu vào bất thường.

Cần tránh các lỗi đo phổ biến:

- Compiler loại bỏ phép tính vì kết quả không được sử dụng.
- Dữ liệu được tái sử dụng khiến lần sau giải quyết bài toán khác.
- Một thuật toán được đo với đầu vào đã biến đổi, thuật toán kia với đầu vào gốc.
- Đồng hồ bao gồm thời gian in log hoặc tạo dữ liệu ngoài ý muốn.
- Chỉ đo một lần và kết luận từ một số duy nhất.
- So sánh hai phiên bản dùng cấu hình khác nhau mà không nêu rõ.

## 18. Nhiễu, yếu tố gây nhiễu và tính hợp lệ

Kết quả thực nghiệm có thể bị ảnh hưởng bởi:

- CPU frequency scaling, turbo và nhiệt độ.
- Tiến trình nền, lịch CPU và tranh chấp tài nguyên.
- JIT, garbage collection và cấp phát bộ nhớ.
- Cache CPU, page cache và buffer pool.
- Trạng thái thiết bị lưu trữ, hàng đợi I/O và mạng.
- Phiên bản compiler, thư viện và cờ tối ưu.
- Cấu hình thread, NUMA và pinning CPU.

Không phải lúc nào cũng kiểm soát được mọi yếu tố. Cần đo hoặc ghi lại các yếu tố có khả năng ảnh hưởng, giữ điều kiện nhất quán và mô tả giới hạn.

Có ba nhóm tính hợp lệ nên xem xét:

- **Internal validity:** khác biệt đo được có thực sự do thay đổi thuật toán hay do yếu tố gây nhiễu?
- **External validity:** kết quả có áp dụng cho workload, dữ liệu và phần cứng khác không?
- **Construct validity:** chỉ số đo có phản ánh đúng khái niệm cần nghiên cứu không? Ví dụ, throughput có phản ánh trải nghiệm độ trễ của người dùng không?

Một benchmark nhỏ có thể có internal validity tốt nhưng external validity hạn chế nếu dữ liệu không đại diện cho môi trường thật.

## 19. Báo cáo kết quả để người khác tái lập

Một báo cáo thực nghiệm nên ghi:

1. Câu hỏi và giả thuyết được đặt trước.
2. Thuật toán và phiên bản mã nguồn được so sánh.
3. Cấu hình phần cứng, hệ điều hành, compiler/runtime và thư viện.
4. Cách sinh dữ liệu, seed và các thuộc tính workload.
5. Kích thước mẫu, số lần lặp và cách warm-up.
6. Phạm vi đo: kernel hay end-to-end; cache nóng hay lạnh.
7. Chỉ số chính và chỉ số phụ.
8. Thống kê mô tả, khoảng tin cậy và độ lớn hiệu ứng.
9. Các quan sát bất thường và cách xử lý.
10. Mã benchmark hoặc hướng dẫn chạy lại nếu có thể chia sẻ.

Nên lưu dữ liệu thô, không chỉ lưu bảng trung bình. Dữ liệu thô giúp kiểm tra outlier, tính lại khoảng tin cậy và phát hiện thay đổi trong cách phân tích.

## 20. Những lỗi thường gặp khi chuyển câu hỏi thành giả thuyết

**Giả thuyết mơ hồ.** “A nhanh hơn B” không nói rõ dữ liệu, kích thước, chỉ số và mức cải thiện.

**Chỉ dùng một kích thước.** Một điểm đo không cho biết xu hướng khi \(n\) tăng hoặc điểm giao nhau.

**Chỉ dùng dữ liệu ngẫu nhiên.** Có thể bỏ sót dữ liệu có thứ tự, lệch, lặp hoặc đối kháng.

**Thay đổi nhiều biến cùng lúc.** Khó xác định nguyên nhân của khác biệt.

**Bỏ qua tiền xử lý.** Kernel nhanh có thể bị chi phí xây cấu trúc lấn át.

**Không có baseline hợp lý.** So sánh với một implementation yếu có thể tạo kết luận sai lệch.

**Không lặp phép đo.** Một lần chạy bị nhiễu có thể đảo thứ tự hai phương án.

**Chỉ báo cáo trung bình.** Trung bình có thể bị outlier chi phối; latency đuôi có thể bị che khuất.

**Nhầm ý nghĩa thống kê với ý nghĩa thực tế.** Khác biệt nhỏ có thể có ý nghĩa thống kê nhưng không đáng kể trong ứng dụng.

**Suy ra độ phức tạp từ vài điểm đo.** Benchmark hỗ trợ hoặc bác bỏ giả thuyết trong miền đã thử, không thay thế chứng minh tiệm cận.

**Không kiểm tra kết quả.** Benchmark có thể đo một chương trình sai hoặc compiler đã loại bỏ công việc.

## 21. Quy trình thực hiện một thí nghiệm

1. **Nêu câu hỏi.** Viết điều cần biết dưới dạng so sánh hoặc quan hệ có thể quan sát.
2. **Đặt giả thuyết.** Nêu dự đoán, miền workload, đại lượng đo và mức khác biệt mong đợi.
3. **Chọn baseline.** Dùng implementation hợp lý và cùng đặc tả đầu ra.
4. **Xác định biến.** Phân biệt biến độc lập, phụ thuộc và biến kiểm soát.
5. **Thiết kế workload.** Chọn dữ liệu tổng hợp, thực tế, biên và nhiều kích thước.
6. **Chốt quy trình đo.** Định nghĩa warm-up, cache state, phạm vi đồng hồ và số lần lặp.
7. **Xác minh tính đúng.** Kiểm tra kết quả trước khi ghi nhận số đo.
8. **Thu thập số liệu.** Ghi dữ liệu thô, seed, môi trường và chỉ số phụ.
9. **Phân tích thống kê.** Báo cáo trung vị/mean phù hợp, độ phân tán, khoảng tin cậy và effect size.
10. **Kiểm tra xu hướng.** So sánh tốc độ tăng trưởng theo nhiều kích thước và tham số dữ liệu.
11. **Đánh giá tính hợp lệ.** Xem xét nhiễu, giả định và khả năng khái quát.
12. **Báo cáo có thể tái lập.** Ghi rõ cả kết quả không ủng hộ giả thuyết.

## 22. Bài tập tự luyện

1. Chuyển câu hỏi “B-tree nhanh hơn tìm kiếm nhị phân không?” thành một giả thuyết có thể kiểm tra. Nêu workload, kích thước và chỉ số đo.
2. Trong benchmark hai thuật toán sắp xếp, hãy xác định biến độc lập, biến phụ thuộc và ít nhất ba biến kiểm soát.
3. Vì sao phải thử dữ liệu đã sắp xếp, gần sắp xếp, ngẫu nhiên và đảo ngược khi đánh giá insertion sort?
4. Phân biệt kernel benchmark và end-to-end benchmark bằng một ví dụ có tiền xử lý.
5. Một thuật toán có throughput cao hơn nhưng p99 latency cũng cao hơn. Hãy giải thích vì sao hai kết quả không mâu thuẫn.
6. Vì sao nên ngẫu nhiên hóa thứ tự chạy A/B hoặc dùng thiết kế ghép cặp?
7. Khi nào trung vị hữu ích hơn trung bình? Khi nào vẫn cần báo cáo trung bình?
8. Nếu thời gian chạy tăng gần gấp bốn khi \(n\) tăng gấp đôi, có thể kết luận thuật toán là \(O(n^2)\) không? Nêu giới hạn của suy luận.
9. Một cải tiến giảm thời gian kernel 30% nhưng làm tiền xử lý tăng gấp đôi. Hãy xác định số truy vấn cần thiết để đánh giá trade-off.
10. Lập một kế hoạch benchmark có thể tái lập cho BFS trên đồ thị thưa và đồ thị dày, gồm dữ liệu, tham số, chỉ số, số lần lặp và cách kiểm tra kết quả.

Một giả thuyết thực nghiệm tốt phải nêu rõ thuật toán, workload, miền kích thước, đại lượng đo và mức khác biệt được dự đoán. Thiết kế benchmark cần kiểm soát các yếu tố gây nhiễu, dùng dữ liệu đại diện, lặp phép đo và xác minh kết quả. Phân tích thống kê cho biết độ bất định của số đo; phân tích theo nhiều kích thước giúp kiểm tra xu hướng tăng trưởng. Kết luận cuối cùng phải giới hạn trong mô hình, dữ liệu và môi trường đã thử, đồng thời ghi đủ thông tin để người khác tái lập.
