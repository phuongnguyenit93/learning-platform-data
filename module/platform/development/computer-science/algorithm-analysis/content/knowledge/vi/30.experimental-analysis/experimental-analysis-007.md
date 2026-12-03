# Lặp thí nghiệm, kiểm soát hạt giống và tái hiện kết quả

Phân tích độ phức tạp bằng lý thuyết cho ta cận tăng trưởng, nhưng một triển khai thực tế còn chịu ảnh hưởng của dữ liệu, bộ sinh ngẫu nhiên, cache, hệ điều hành, trình biên dịch và tải hệ thống. Muốn so sánh thuật toán đáng tin cậy, cần thiết kế thí nghiệm có thể lặp lại, ghi rõ nguồn ngẫu nhiên và đo nhiều lần theo một quy trình nhất quán.

Với thuật toán ngẫu nhiên, một lần chạy không đại diện đầy đủ cho hiệu năng. Các seed khác nhau có thể tạo ra đường chạy khác nhau trên cùng đầu vào. Với thuật toán xác định, việc lặp lại cùng đầu vào chủ yếu giúp quan sát nhiễu của môi trường. Hai trường hợp này cần được thiết kế và diễn giải riêng.

## 1. Vì sao phải lặp lại thí nghiệm?

Thời gian chạy đo được không chỉ phụ thuộc thuật toán. Nó còn có thể thay đổi do:

- Bộ lập lịch hệ điều hành và các tiến trình khác.
- CPU thay đổi tần số theo tải và nhiệt độ.
- Cache và TLB ở trạng thái khác nhau.
- Trình biên dịch JIT tối ưu dần sau các lần chạy đầu.
- Bộ thu gom rác, cấp phát bộ nhớ hoặc page fault.
- Đầu vào khác nhau hoặc các lựa chọn ngẫu nhiên khác nhau.

Một phép đo đơn lẻ có thể tình cờ nhanh hoặc chậm. Lặp lại thí nghiệm giúp ước lượng mức trung tâm, độ phân tán và độ bất định của kết quả.

Số lần lặp cần đủ để kết luận phù hợp với mục tiêu. Không có một con số cố định đúng cho mọi thuật toán; nên chạy thử, ước lượng độ biến thiên rồi tăng số lần đo cho đến khi khoảng bất định đủ hẹp.

## 2. Xác định chính xác đại lượng cần đo

Trước khi chạy benchmark, cần xác định đại lượng mục tiêu:

- Thời gian CPU hay thời gian thực (wall-clock time)?
- Chỉ đo phần lõi thuật toán hay toàn bộ thời gian từ lúc đọc dữ liệu đến lúc xuất kết quả?
- Đếm số phép so sánh, số phép toán, số cache miss, số byte I/O hay mức dùng bộ nhớ?
- Đo thời gian trung bình, trung vị, phân vị 95% hay thời gian tối đa quan sát được?

Ví dụ, nếu mục tiêu là so sánh thuật toán sắp xếp, có thể chỉ đo thời gian sắp xếp một mảng đã nằm trong RAM. Nếu mục tiêu là đánh giá ứng dụng thực tế, thời gian đọc tệp, tạo dữ liệu và ghi kết quả có thể phải được tính vào.

Không nên thay đổi phạm vi đo giữa các thuật toán. Nếu một thuật toán được tính cả chi phí khởi tạo còn thuật toán kia thì không, phép so sánh sẽ không công bằng.

## 3. Thiết kế bộ dữ liệu thử nghiệm

Một bộ benchmark cần đại diện cho các trường hợp mà thuật toán sẽ gặp. Có thể phân nhóm theo:

- Kích thước đầu vào: nhỏ, vừa, lớn và gần giới hạn tài nguyên.
- Cấu trúc dữ liệu: đã sắp xếp, đảo ngược, nhiều phần tử trùng hoặc phân bố đều.
- Trường hợp biên: rỗng, một phần tử, giá trị cực đại, đồ thị thưa hoặc dày.
- Phân phối đầu vào: đều, lệch, có cụm hoặc theo dữ liệu thực.
- Mức khó: trường hợp thuận lợi, thông thường và đối kháng.

Nếu dùng dữ liệu ngẫu nhiên, cần lưu seed và quy tắc sinh dữ liệu để có thể tạo lại chính xác cùng thể hiện. Nếu so sánh hai thuật toán, nên chạy chúng trên cùng các thể hiện đầu vào tương ứng để giảm ảnh hưởng của khác biệt dữ liệu.

Bộ dữ liệu không nên chỉ chứa những trường hợp mà thuật toán đang thử nghiệm xử lý tốt. Cần công bố cách chọn dữ liệu và lý do nó đại diện cho bài toán.

## 4. Seed và bộ sinh giả ngẫu nhiên

Một bộ sinh giả ngẫu nhiên (PRNG) tạo ra dãy giá trị từ trạng thái ban đầu. Seed xác định trạng thái ban đầu đó. Với cùng thuật toán PRNG, cùng phiên bản triển khai và cùng seed, chương trình thường tái tạo được cùng dãy số.

Seed có hai vai trò khác nhau:

- **Tái lập một lần chạy:** giữ nguyên seed để tái tạo đúng chuỗi lựa chọn ngẫu nhiên.
- **Ước lượng biến thiên:** dùng nhiều seed độc lập hoặc các luồng ngẫu nhiên độc lập để quan sát nhiều đường chạy.

Một seed cố định rất hữu ích khi gỡ lỗi, nhưng chỉ đo một seed không đủ để ước lượng hiệu năng trung bình của thuật toán ngẫu nhiên. Ngược lại, thay seed mà không ghi lại sẽ khiến kết quả khó tái hiện.

Khi ghi kết quả, cần lưu cả tên PRNG, phiên bản thư viện và seed. Chỉ ghi seed có thể chưa đủ nếu phiên bản bộ sinh thay đổi thuật toán tạo dãy.

## 5. Tách seed của dữ liệu và seed của thuật toán

Một thí nghiệm có thể có hai nguồn ngẫu nhiên độc lập:

1. Bộ sinh tạo đầu vào X.
2. Thuật toán dùng lựa chọn ngẫu nhiên R trong lúc chạy.

Cần ghi riêng seed của hai nguồn. Nếu chỉ thay seed thuật toán mà giữ đầu vào cố định, ta đo biến thiên do thuật toán ngẫu nhiên trên cùng một thể hiện. Nếu thay cả hai, ta đo biến thiên kết hợp giữa dữ liệu và thuật toán.

Với đầu vào cố định x, đại lượng quan tâm có thể là:

\[
\mathbb{E}_{R}[T(x,R)]
\]

Đây là thời gian kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán.

Nếu đầu vào cũng được lấy theo phân phối X, ta có thể quan tâm:

\[
\mathbb{E}_{X,R}[T(X,R)]
\]

Đây là kỳ vọng đồng thời theo dữ liệu và lựa chọn ngẫu nhiên. Hai đại lượng trả lời những câu hỏi khác nhau và không nên gộp mà không nêu rõ.

## 6. Tạo nhiều luồng ngẫu nhiên trong thí nghiệm song song

Khi chạy nhiều worker hoặc nhiều luồng, không nên khởi tạo tất cả PRNG bằng cùng một seed nếu mục tiêu là tạo các dãy độc lập. Việc dùng cùng seed có thể làm các worker lặp lại cùng chuỗi lựa chọn, khiến số mẫu thực sự ít hơn số lần chạy được ghi nhận.

Có thể sử dụng:

- Seed riêng cho từng trial và lưu ánh xạ trial → seed.
- Cơ chế tách luồng (stream splitting) của bộ sinh hỗ trợ.
- Bộ sinh dựa trên bộ đếm (counter-based PRNG) để tạo các luồng có thể tái lập.
- Bộ sinh có chức năng jump-ahead để tạo các đoạn dãy không chồng lấn theo thiết kế.

Không nên chỉ cộng một hằng số vào seed rồi mặc định các luồng độc lập về mặt toán học. Cần dùng cơ chế được bộ sinh hỗ trợ và ghi rõ cách tạo luồng.

## 7. Quy trình lặp lại một benchmark

Một quy trình cơ bản có thể gồm:

1. Xác định đầu vào và tạo dữ liệu từ seed đã lưu.
2. Khởi tạo cấu trúc dữ liệu và trạng thái cần thiết.
3. Chạy giai đoạn làm nóng nếu môi trường có JIT, cache hoặc tối ưu hóa theo thời gian.
4. Đặt lại trạng thái để mỗi trial bắt đầu từ điều kiện đã quy định.
5. Đo phần công việc nằm trong phạm vi benchmark.
6. Ghi thời gian, seed, cấu hình và các chỉ số bổ sung.
7. Lặp lại với seed hoặc thể hiện đầu vào tiếp theo.
8. Tổng hợp kết quả và kiểm tra độ biến thiên.

Nếu đo hiệu năng khởi động lạnh, không làm nóng trước. Nếu đo hiệu năng ổn định sau khi hệ thống đã hoạt động, cần mô tả rõ số vòng làm nóng và trạng thái cache. Điều quan trọng là quy trình phải phù hợp với câu hỏi nghiên cứu.

## 8. Làm nóng và kiểm soát trạng thái hệ thống

Trong môi trường có JIT, lần chạy đầu có thể bao gồm biên dịch mã hoặc tối ưu hóa động. Trong hệ thống dùng cache, lần đầu có thể nạp dữ liệu vào bộ nhớ nhanh, còn các lần sau chạy trên dữ liệu đã được cache.

Một thí nghiệm có thể cần hai chế độ:

- **Cold run:** đo khi dữ liệu hoặc chương trình chưa được làm nóng.
- **Warm run:** đo sau một số lượt chạy để hệ thống đạt trạng thái ổn định.

Không nên trộn hai chế độ trong cùng một mẫu thống kê. Cũng cần kiểm soát hoặc ghi lại các yếu tố như số lõi CPU, tần số, RAM, phiên bản hệ điều hành, trình biên dịch, cờ tối ưu hóa và tải nền.

Nếu có thể, chạy các benchmark trong môi trường ít tiến trình cạnh tranh. Nếu không thể, hãy ghi nhận điều kiện và dùng đủ lần lặp để quan sát mức nhiễu.

## 9. Chọn công cụ đo thời gian

Nên dùng đồng hồ đơn điệu có độ phân giải cao cho thời gian thực. Đồng hồ đơn điệu không bị lùi hoặc nhảy do điều chỉnh giờ hệ thống.

Ví dụ trong Python:

~~~python
from time import perf_counter_ns

start = perf_counter_ns()
result = algorithm(data)
elapsed_ns = perf_counter_ns() - start

print(elapsed_ns)
~~~

Cần đặt vùng đo đúng mục tiêu. Nếu chỉ đo thuật toán, tạo dữ liệu trước khi bắt đầu đồng hồ. Nếu đo toàn bộ quy trình, đặt đồng hồ bao quanh cả bước đọc, xử lý và ghi kết quả.

Với tác vụ quá ngắn, độ phân giải đồng hồ và overhead gọi hàm có thể chiếm tỷ lệ đáng kể. Có thể lặp thao tác trong một batch để tăng thời gian đo, nhưng phải bảo đảm mỗi lần lặp vẫn có trạng thái và đầu vào phù hợp.

## 10. Thống kê thời gian chạy

Với r lần đo \(t_1,t_2,\ldots,t_r\), trung bình mẫu là:

\[
\bar t=\frac1r\sum_{i=1}^{r}t_i
\]

Trung vị là giá trị ở giữa sau khi sắp xếp các lần đo. Phương sai mẫu và độ lệch chuẩn mẫu có thể được tính bằng:

\[
s^2=\frac{1}{r-1}\sum_{i=1}^{r}(t_i-\bar t)^2
\]

Các thống kê có vai trò khác nhau:

- **Trung bình:** hữu ích khi quan tâm tổng thời gian kỳ vọng và các quan sát có phân phối phù hợp.
- **Trung vị:** ít bị kéo lệch bởi một số lần chạy rất chậm.
- **Độ lệch chuẩn:** mô tả mức phân tán quanh trung bình.
- **IQR:** khoảng giữa phân vị 25% và 75%, hữu ích khi dữ liệu lệch.
- **Phân vị 95% hoặc 99%:** mô tả phần đuôi độ trễ, quan trọng với hệ thống cần đáp ứng SLA.

Nên chọn thống kê phù hợp với câu hỏi thay vì chỉ báo cáo con số nhỏ nhất hoặc lần chạy nhanh nhất.

## 11. Khoảng tin cậy và số lần lặp

Một ước lượng trung bình từ r lần chạy có độ bất định. Khi các quan sát độc lập và giả định phân phối phù hợp, một khoảng tin cậy cho trung bình có dạng:

\[
\bar t\pm t_{r-1,1-\alpha/2}\frac{s}{\sqrt r}
\]

Trong đó \(t_{r-1,1-\alpha/2}\) là phân vị của phân phối Student với r - 1 bậc tự do.

Nếu thời gian chạy lệch mạnh hoặc có đuôi dài, có thể dùng bootstrap hoặc báo cáo trung vị cùng IQR và các phân vị. Cần nêu phương pháp thống kê và mức tin cậy đã chọn.

Số lần lặp nên được xác định theo độ biến thiên và độ chính xác mong muốn. Có thể chạy pilot, ước lượng s, rồi tăng r cho đến khi khoảng tin cậy hoặc sai số ước lượng đủ nhỏ. Không nên coi một số lần chạy cố định là đủ cho mọi kích thước và mọi thuật toán.

## 12. So sánh công bằng giữa hai thuật toán

Khi so sánh A và B, nên sử dụng cùng thể hiện đầu vào nếu có thể. Mỗi cặp chạy trên cùng dữ liệu tạo ra một chênh lệch:

\[
d_i=t_{A,i}-t_{B,i}
\]

Hoặc một tỷ lệ:

\[
\rho_i=\frac{t_{A,i}}{t_{B,i}}
\]

Phân tích cặp giúp loại bớt biến thiên do độ khó khác nhau của các thể hiện. Nếu hai thuật toán được chạy ở các thời điểm khác nhau, nên xáo trộn thứ tự chạy hoặc luân phiên A/B để tránh một thuật toán luôn được đo trong điều kiện máy nóng hoặc tải nền cao hơn.

Không nên cho A dùng dữ liệu đã được cache còn B phải đọc từ đĩa, trừ khi đó chính là khác biệt muốn đo. Cần giữ cùng điều kiện khởi tạo, số luồng, giới hạn bộ nhớ và phạm vi thời gian.

## 13. Đo thuật toán ngẫu nhiên và thuật toán xác định

Với thuật toán xác định, cùng đầu vào và cùng cấu hình thường tạo cùng đường tính toán. Lặp lại nhiều lần chủ yếu đo nhiễu hệ thống, trừ khi môi trường hoặc dữ liệu thay đổi.

Với thuật toán ngẫu nhiên, cùng đầu vào nhưng seed khác nhau có thể tạo số phép toán khác nhau. Để ước lượng thời gian kỳ vọng theo thuật toán, nên giữ đầu vào cố định và thay seed thuật toán qua các trial độc lập.

Nếu muốn đo hiệu năng trung bình theo phân phối đầu vào, cần lấy nhiều thể hiện đầu vào từ phân phối đã nêu. Khi đó phải ghi riêng seed tạo dữ liệu và seed điều khiển thuật toán.

Nếu chạy lặp lại cùng đầu vào và cùng seed PRNG, đường lựa chọn ngẫu nhiên có thể giống hệt nhau. Những lần chạy đó hữu ích để tái lập lỗi hoặc đo nhiễu môi trường, nhưng không phải các mẫu độc lập của tính ngẫu nhiên nội tại.

## 14. Đo tốc độ tăng trưởng thực nghiệm

Có thể dùng nhiều kích thước đầu vào để quan sát xu hướng tăng trưởng. Nếu giả thuyết:

\[
T(n)\approx c n^p
\]

thì khi tăng gấp đôi n:

\[
\frac{T(2n)}{T(n)}\approx2^p
\]

Do đó, tỷ lệ thời gian ở các kích thước khác nhau có thể giúp ước lượng số mũ p. Cũng có thể vẽ log T theo log n và quan sát độ dốc.

Tuy nhiên, dữ liệu thực nghiệm hữu hạn không chứng minh được độ phức tạp tiệm cận. Cache, bộ nhớ, JIT, cấp phát và hằng số ẩn có thể làm đường cong thay đổi ở các miền kích thước khác nhau.

Cần kết hợp đo đạc với phân tích lý thuyết. Nếu số liệu lệch khỏi dự đoán, hãy kiểm tra mô hình chi phí, phạm vi đầu vào, giới hạn bộ nhớ và các thao tác chưa được tính.

## 15. Ngoại lệ, outlier và tính toàn vẹn dữ liệu

Một lần đo rất chậm có thể do tiến trình nền, page fault, garbage collection hoặc một trường hợp đầu vào khó. Không nên tự động xóa outlier chỉ vì nó làm kết quả kém đẹp.

Quy trình xử lý nên:

- Ghi lại mọi lần đo thô.
- Xác định tiêu chí loại dữ liệu trước khi xem kết quả.
- Chỉ loại lần đo khi có nguyên nhân kỹ thuật được ghi nhận, chẳng hạn chương trình lỗi hoặc hệ thống bị gián đoạn.
- Báo cáo số mẫu ban đầu, số mẫu bị loại và lý do.
- Dùng median, IQR hoặc phân vị nếu phân phối lệch.

Việc chọn riêng seed cho kết quả nhanh nhất hoặc chỉ công bố lần chạy thuận lợi làm sai lệch kết luận. Seed và quy tắc loại mẫu phải được xác định trước hoặc công bố đầy đủ.

## 16. Tái hiện và tái lập kết quả

Một báo cáo có thể được tái hiện tốt nếu người khác có đủ thông tin để chạy lại cùng thí nghiệm. Nên lưu:

- Mã nguồn và mã phiên bản (commit hoặc bản phát hành).
- Trình biên dịch, cờ tối ưu hóa và phiên bản thư viện.
- CPU, RAM, số lõi, hệ điều hành và môi trường chạy.
- Bộ dữ liệu hoặc quy tắc tạo dữ liệu.
- Seed của dữ liệu và seed của thuật toán.
- Tên PRNG và phiên bản.
- Lệnh chạy, cấu hình, số lần lặp và vùng đo.
- Kết quả thô, tập log và checksum của dữ liệu.

Thuật ngữ repeatability, reproducibility và replicability có thể được dùng khác nhau giữa các lĩnh vực. Báo cáo nên định nghĩa cách dùng của mình, ví dụ: lặp lại trên cùng máy và cấu hình, tái hiện trên môi trường khác nhưng cùng quy trình, hoặc kiểm chứng bằng một triển khai độc lập.

Một seed cố định giúp tái tạo chuỗi ngẫu nhiên, nhưng không bảo đảm thời gian chạy giống hệt giữa hai máy. Môi trường phần cứng và hệ thống vẫn có thể làm kết quả khác nhau.

## 17. Quy trình thực nghiệm có thể tái hiện

Một báo cáo benchmark nên thực hiện theo trình tự:

1. **Nêu câu hỏi:** cần đo thời gian, số phép toán, I/O hay xác suất lỗi?
2. **Xác định đầu vào:** kích thước, phân phối, trường hợp biên và nguồn dữ liệu.
3. **Cố định môi trường:** phần cứng, phần mềm, phiên bản và cờ biên dịch.
4. **Chọn seed:** tách seed dữ liệu và seed thuật toán; lưu lại mọi giá trị.
5. **Định nghĩa vùng đo:** nêu rõ phần khởi tạo, đọc/ghi và xử lý được tính vào.
6. **Làm nóng nếu cần:** tách rõ cold run và warm run.
7. **Lặp đủ số lần:** dùng pilot và độ bất định để quyết định số trial.
8. **Xáo trộn thứ tự:** tránh thiên lệch do tải nền hoặc nhiệt độ.
9. **Lưu dữ liệu thô:** không chỉ lưu trung bình cuối cùng.
10. **Phân tích thống kê:** chọn mean, median, độ lệch chuẩn, khoảng tin cậy hoặc phân vị phù hợp.
11. **Công bố cấu hình:** mã, PRNG, seed, dữ liệu và lệnh chạy.
12. **Đối chiếu lý thuyết:** giải thích khác biệt giữa cận phân tích và số đo thực tế.

## 18. Những lỗi thường gặp

- **Chỉ chạy một lần:** không thể ước lượng độ biến thiên hoặc hiệu năng kỳ vọng.
- **Dùng một seed cho mọi trial:** không tạo ra các mẫu độc lập của thuật toán ngẫu nhiên.
- **Không lưu seed:** không thể tái tạo đúng chuỗi lựa chọn hoặc đầu vào.
- **Dùng cùng seed cho mọi worker:** các luồng có thể lặp lại cùng dãy ngẫu nhiên.
- **Không làm nóng JIT:** lần chạy đầu có thể đo cả chi phí biên dịch.
- **Trộn cold run và warm run:** hai chế độ có trạng thái cache và chi phí khác nhau.
- **Chỉ báo cáo lần nhanh nhất:** kết quả dễ bị thiên lệch và không phản ánh phân phối.
- **Loại outlier tùy ý:** việc loại mẫu phải có tiêu chí và lý do được ghi nhận.
- **Thay đổi phạm vi đo:** một thuật toán bị tính cả khởi tạo trong khi thuật toán khác không bị tính.
- **Coi seed bảo đảm tái lập toàn bộ môi trường:** seed chỉ kiểm soát nguồn ngẫu nhiên, không cố định tải hệ thống hoặc trạng thái phần cứng.

## 19. Ghi nhớ

Thí nghiệm đáng tin cậy cần lặp lại theo một quy trình xác định, kiểm soát seed và ghi lại môi trường. Với thuật toán ngẫu nhiên, phải tách ngẫu nhiên của đầu vào khỏi ngẫu nhiên nội tại của thuật toán; cùng seed giúp tái tạo một lần chạy, còn nhiều seed độc lập giúp ước lượng biến thiên.

Hãy báo cáo cả thống kê phù hợp, độ bất định và dữ liệu thô. Không chọn riêng lần chạy nhanh nhất, không loại outlier tùy ý và không coi số đo hữu hạn là chứng minh độ phức tạp tiệm cận. Một kết quả có thể tái hiện cần có mã, cấu hình, dữ liệu, PRNG, seed và lệnh chạy rõ ràng.
