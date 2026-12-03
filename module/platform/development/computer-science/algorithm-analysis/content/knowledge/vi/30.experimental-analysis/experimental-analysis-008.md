# Trung vị, phân vị, độ phân tán và các lần chạy bất thường

Thời gian chạy đo được của một thuật toán thường thay đổi giữa các lần chạy, ngay cả khi mã nguồn và dữ liệu đầu vào không đổi. Cache, bộ lập lịch hệ điều hành, tiến trình nền, bộ thu gom rác, trạng thái JIT và dao động xung nhịp có thể làm một số lần chạy nhanh hoặc chậm bất thường. Vì vậy, một con số thời gian đơn lẻ không mô tả đầy đủ hiệu năng.

Khi phân tích thực nghiệm, cần xem cả **xu hướng trung tâm** lẫn **độ phân tán** của các phép đo. Trung vị và phân vị mô tả vị trí của dữ liệu; khoảng tứ phân vị, độ lệch tuyệt đối trung vị và độ lệch chuẩn mô tả mức dao động; các lần chạy bất thường cần được điều tra trước khi quyết định cách báo cáo. Bài học này trình bày cách tính và sử dụng các thống kê đó trong benchmark thuật toán.

## 1. Tập hợp phép đo lặp

Giả sử ta chạy cùng một thuật toán trên cùng một workload \(r\) lần và thu được các thời gian:

\[
t_1,t_2,\ldots,t_r.
\]

Đơn vị phải nhất quán, chẳng hạn mili giây hoặc giây. Trước khi tính thống kê, hãy xác định:

- Mỗi phép đo là thời gian tường (wall-clock time), thời gian CPU hay một chỉ số khác.
- Các lần chạy có bao gồm khởi động, biên dịch JIT, đọc dữ liệu từ đĩa hoặc cấp phát bộ nhớ không.
- Có bước warm-up trước khi đo hay không.
- Mỗi phép đo dùng cùng dữ liệu, cùng cấu hình và cùng điều kiện môi trường hay không.

Nếu các lần chạy đo những công việc khác nhau, gộp chúng thành một tập số duy nhất có thể che khuất khác biệt về workload. Hãy nhóm phép đo theo từng trường hợp đầu vào hoặc từng cấu hình trước khi tính thống kê.

## 2. Trung bình và trung vị

### 2.1. Trung bình cộng

Trung bình cộng của \(r\) phép đo là:

\[
\bar t=\frac{1}{r}\sum_{i=1}^{r}t_i.
\]

Trung bình sử dụng mọi giá trị và có ích khi muốn ước lượng tổng chi phí trung bình trên nhiều lần thực thi. Tuy nhiên, nó nhạy với các giá trị rất lớn hoặc rất nhỏ. Chỉ một lần chạy bị chậm nhiều lần cũng có thể kéo trung bình lên đáng kể.

### 2.2. Trung vị

Sắp xếp các phép đo theo thứ tự tăng dần:

\[
t_{(1)}\leq t_{(2)}\leq\cdots\leq t_{(r)}.
\]

Trung vị (median) là giá trị ở giữa:

- Nếu \(r\) lẻ, trung vị là \(t_{((r+1)/2)}\).
- Nếu \(r\) chẵn, trung vị thường là trung bình của hai giá trị giữa \(t_{(r/2)}\) và \(t_{(r/2+1)}\).

Trung vị chia tập phép đo thành hai nửa: ít nhất một nửa số quan sát không lớn hơn nó và ít nhất một nửa không nhỏ hơn nó. Nó ít bị ảnh hưởng bởi một vài lần chạy bất thường hơn trung bình cộng.

Với benchmark có phân phối lệch phải, trung vị thường phản ánh lần chạy điển hình tốt hơn trung bình. Nhưng trung vị không mô tả được độ trễ ở đuôi phân phối; hai hệ thống có cùng trung vị vẫn có thể có p95 hoặc p99 rất khác nhau.

## 3. Phân vị và độ trễ ở đuôi

Phân vị (quantile hoặc percentile) cho biết một tỷ lệ nhất định của các phép đo nằm ở hoặc dưới một ngưỡng. Phân vị \(p\) thường được ký hiệu \(Q_p\):

- \(Q_{0.50}\) là trung vị.
- \(Q_{0.90}\) là p90.
- \(Q_{0.95}\) là p95.
- \(Q_{0.99}\) là p99.

Nếu p95 của độ trễ là 80 ms, có thể diễn giải rằng khoảng 95% quan sát có độ trễ không vượt quá 80 ms theo quy ước ước lượng phân vị đã chọn. Khoảng 5% còn lại chậm hơn.

Phân vị hữu ích khi hiệu năng ở đuôi quan trọng, ví dụ:

- Dịch vụ tương tác cần kiểm soát p95 hoặc p99 để tránh người dùng phải chờ quá lâu.
- Thuật toán xử lý dữ liệu lớn có thể gặp một số đầu vào khó hơn nhiều so với phần còn lại.
- Hệ thống thời gian thực cần biết tỷ lệ lần chạy vượt ngưỡng thời gian.

Có nhiều quy ước nội suy phân vị khi số mẫu hữu hạn. Một báo cáo nên nêu phương pháp tính nếu so sánh cần độ chính xác cao. Với tập mẫu nhỏ, p95 và đặc biệt p99 có thể rất không ổn định; cần đủ nhiều quan sát và nên lặp lại benchmark qua nhiều phiên chạy độc lập.

## 4. Độ phân tán: khoảng tứ phân vị và MAD

Trung vị mô tả vị trí trung tâm, nhưng không cho biết các phép đo tập trung hay phân tán rộng. Hai thống kê bền vững thường dùng là khoảng tứ phân vị và độ lệch tuyệt đối trung vị.

### 4.1. Khoảng tứ phân vị (IQR)

Tứ phân vị thứ nhất \(Q_1=Q_{0.25}\) là phân vị 25%; tứ phân vị thứ ba \(Q_3=Q_{0.75}\) là phân vị 75%. Khoảng tứ phân vị là:

\[
IQR=Q_3-Q_1.
\]

IQR mô tả độ rộng của 50% quan sát ở giữa. Nó ít bị kéo giãn bởi một vài giá trị ở hai đầu hơn khoảng biến thiên:

\[
\operatorname{range}=\max(t_i)-\min(t_i).
\]

Một quy tắc khám phá dữ liệu thường dùng đánh dấu quan sát nằm ngoài:

\[
[Q_1-1.5\,IQR,\;Q_3+1.5\,IQR]
\]

là điểm có khả năng bất thường. Đây là quy tắc gợi ý để điều tra, không phải bằng chứng rằng quan sát đó sai hoặc phải bị loại bỏ.

### 4.2. Độ lệch tuyệt đối trung vị (MAD)

Độ lệch tuyệt đối trung vị được tính bằng:

\[
MAD=\operatorname{median}\left(|t_i-\operatorname{median}(t)|\right).
\]

MAD đo độ lệch điển hình của các quan sát quanh trung vị. Vì cả trung vị và trung vị của độ lệch đều bền vững với ngoại lệ, MAD phù hợp khi phân phối có đuôi dài hoặc có vài phép đo bất thường.

Trong một số lĩnh vực thống kê, MAD được nhân với một hằng số để ước lượng độ lệch chuẩn của phân phối chuẩn. Khi báo cáo benchmark, cần ghi rõ đang dùng MAD thô hay MAD đã chuẩn hóa.

## 5. Phương sai và độ lệch chuẩn

Nếu muốn đo độ phân tán bằng một đại lượng sử dụng bình phương độ lệch so với trung bình, ta dùng phương sai mẫu:

\[
s^2=\frac{1}{r-1}\sum_{i=1}^{r}(t_i-\bar t)^2.
\]

Độ lệch chuẩn mẫu là:

\[
s=\sqrt{s^2}.
\]

Độ lệch chuẩn có cùng đơn vị với thời gian đo, nên dễ so sánh với trung bình. Tuy nhiên, do bình phương độ lệch, nó nhạy với các lần chạy rất chậm.

Hệ số biến thiên (coefficient of variation) là:

\[
CV=\frac{s}{\bar t},
\]

thường được biểu diễn dưới dạng phần trăm. CV giúp so sánh độ phân tán tương đối giữa các phép đo có quy mô thời gian khác nhau. Không nên dùng CV khi trung bình bằng 0 hoặc quá gần 0; cũng cần thận trọng khi các giá trị có thể âm, dù thời gian chạy thông thường không âm.

## 6. Ví dụ: một lần chạy bất thường làm thay đổi trung bình

Giả sử đo thời gian chạy (ms) 11 lần và thu được các giá trị đã sắp xếp:

\[
9.8,\;10.0,\;10.1,\;10.2,\;10.3,\;10.4,\;10.5,\;10.6,\;10.8,\;11.0,\;40.0.
\]

Trung vị là giá trị thứ sáu:

\[
Q_{0.50}=10.4\text{ ms}.
\]

Trung bình cộng xấp xỉ:

\[
\bar t=\frac{143.7}{11}\approx13.06\text{ ms}.
\]

Nếu dùng cách tính tứ phân vị bằng trung vị của hai nửa dữ liệu (bỏ trung vị chung), ta có:

\[
Q_1=10.1,\qquad Q_3=10.8,\qquad IQR=0.7\text{ ms}.
\]

Ngưỡng trên theo quy tắc \(1.5\,IQR\) là:

\[
Q_3+1.5\,IQR=10.8+1.05=11.85\text{ ms}.
\]

Quan sát 40.0 ms nằm ngoài ngưỡng này và cần được điều tra. Trung vị 10.4 ms gần với phần lớn phép đo, trong khi trung bình 13.06 ms bị kéo lên bởi lần chạy 40 ms.

Không nên tự động xóa lần chạy 40 ms. Nếu nó xuất hiện do một tiến trình nền chiếm CPU ngoài điều kiện thử nghiệm, có thể ghi nhận là phép đo nhiễu và chạy lại theo quy trình đã định. Nếu nó phản ánh một nhánh xử lý hợp lệ, một lần cấp phát lớn hoặc một trường hợp cache miss thực tế, nó là một phần của hiệu năng và nên được giữ lại, đặc biệt khi quan tâm p95/p99.

## 7. Nhận diện và xử lý các lần chạy bất thường

Một giá trị xa phần còn lại có thể xuất phát từ nhiều nguyên nhân:

- Tiến trình nền, tác vụ hệ điều hành hoặc ngắt phần cứng làm gián đoạn benchmark.
- Cache lạnh, page fault hoặc dữ liệu chưa được nạp trước.
- JIT compilation, lazy initialization hoặc warm-up chưa hoàn tất.
- Garbage collection hoặc cấp phát bộ nhớ lớn.
- Thay đổi xung nhịp CPU, nhiệt độ hoặc giới hạn công suất.
- Đầu vào chứa trường hợp đặc biệt làm thuật toán thực hiện nhiều công việc hơn.
- Lỗi đo thời gian, đồng hồ không phù hợp hoặc benchmark quá ngắn.

Quy trình xử lý nên gồm:

1. Giữ lại dữ liệu gốc và đánh dấu lần chạy nghi vấn.
2. Kiểm tra log, trạng thái hệ thống, kích thước đầu vào và cấu hình ở lần chạy đó.
3. Xác định nguyên nhân thuộc môi trường đo hay thuộc hành vi thực của thuật toán.
4. Nếu loại bỏ do vi phạm điều kiện thử nghiệm, nêu tiêu chí loại bỏ và báo cáo số lần bị loại.
5. Nếu nguyên nhân là biến thiên hợp lệ, giữ dữ liệu và dùng phân vị hoặc thống kê phù hợp để mô tả đuôi phân phối.

Một báo cáo tốt không chỉ đưa ra con số cuối cùng mà còn cho biết dữ liệu nào được dùng để tính con số đó.

## 8. So sánh hai thuật toán bằng phép đo lặp

Khi so sánh hai phiên bản \(A\) và \(B\), không nên chạy toàn bộ phép đo của \(A\) rồi mới chạy toàn bộ phép đo của \(B\). Nhiệt độ, trạng thái cache và tải hệ thống có thể thay đổi theo thời gian, làm kết quả bị lệch.

Một cách tốt hơn là dùng phép đo ghép cặp (paired runs):

1. Chọn cùng một tập workload cho cả hai phiên bản.
2. Chạy \(A\) và \(B\) trên cùng một workload trong các điều kiện tương đương.
3. Đổi thứ tự chạy hoặc xen kẽ A/B để giảm ảnh hưởng của xu hướng thời gian.
4. Lưu kết quả theo từng cặp và tính tỷ lệ hoặc chênh lệch trên từng workload.
5. Tổng hợp phân phối của các tỷ lệ/chênh lệch, không chỉ so sánh hai trung bình rời rạc.

Nếu \(t_A\) và \(t_B\) là thời gian trên cùng một workload, tỷ lệ tăng tốc có thể viết:

\[
speedup=\frac{t_A}{t_B}.
\]

Giá trị lớn hơn 1 nghĩa là B nhanh hơn A trên workload đó. Khi có nhiều workload, nên báo cáo trung vị hoặc phân phối của speedup, đồng thời nêu rõ cách gộp các workload.

Nếu cần định lượng độ không chắc chắn, có thể dùng bootstrap để ước lượng khoảng tin cậy cho trung vị, phân vị hoặc tỷ lệ tăng tốc. Với dữ liệu ghép cặp, nên lấy mẫu lại theo từng cặp để giữ quan hệ giữa hai phép đo.

## 9. Chọn thống kê theo câu hỏi cần trả lời

| Câu hỏi | Thống kê phù hợp | Lưu ý |
|---|---|---|
| Một lần chạy điển hình mất bao lâu? | Trung vị | Bền vững với vài lần chạy bất thường |
| Phần lớn yêu cầu có đáp ứng dưới ngưỡng không? | p90, p95 | Mô tả phần đuôi của phân phối |
| Một số rất ít yêu cầu chậm đến mức nào? | p99 hoặc p99.9 | Cần nhiều quan sát để ước lượng ổn định |
| Các lần chạy dao động rộng hay hẹp? | IQR, MAD, độ lệch chuẩn | Chọn thống kê phù hợp với ngoại lệ |
| Có lần chạy bất thường không? | IQR rule, MAD và kiểm tra log | Quy tắc chỉ đánh dấu, không tự quyết định loại bỏ |
| Hai phiên bản khác nhau bao nhiêu trên cùng dữ liệu? | Tỷ lệ/chênh lệch ghép cặp | Giảm nhiễu do khác workload hoặc thời điểm |

Không có một thống kê duy nhất phù hợp với mọi mục tiêu. Chẳng hạn, trung vị hữu ích để mô tả lần chạy điển hình nhưng không thể thay thế p99 khi yêu cầu độ trễ đuôi thấp.

## 10. Quy trình báo cáo benchmark

Một báo cáo thực nghiệm có thể làm theo trình tự:

1. **Mô tả workload:** kích thước, phân phối đầu vào, trường hợp biên và số lần lặp.
2. **Mô tả môi trường:** CPU, bộ nhớ, hệ điều hành, compiler, cờ tối ưu và phiên bản phần mềm.
3. **Mô tả quy trình đo:** warm-up, cách lấy thời gian, thứ tự chạy và điều kiện loại bỏ phép đo.
4. **Lưu dữ liệu thô:** giữ từng thời gian, không chỉ giữ trung bình.
5. **Tính thống kê trung tâm:** trung vị và có thể cả trung bình nếu câu hỏi cần kỳ vọng.
6. **Tính độ phân tán:** IQR, MAD hoặc độ lệch chuẩn.
7. **Báo cáo phân vị:** p90/p95/p99 nếu hiệu năng đuôi quan trọng và số mẫu đủ lớn.
8. **Điều tra ngoại lệ:** giải thích lần chạy bất thường và cách xử lý.
9. **So sánh có ghép cặp:** dùng cùng workload và báo cáo phân phối speedup/chênh lệch.
10. **Công bố giới hạn:** nêu số lần chạy, độ không chắc chắn và yếu tố môi trường chưa kiểm soát được.

## 11. Những lỗi thường gặp

1. **Chỉ báo cáo trung bình.** Một vài lần chạy rất chậm có thể làm trung bình không đại diện cho phần lớn quan sát.
2. **Chỉ báo cáo trung vị.** Trung vị không cho biết độ trễ ở đuôi hoặc mức độ biến thiên.
3. **Xóa mọi ngoại lệ.** Một giá trị xa phần còn lại có thể là hành vi thực của thuật toán hoặc workload.
4. **So sánh hai nhóm chạy ở thời điểm khác nhau.** Thay đổi tải hệ thống có thể bị nhầm thành khác biệt thuật toán.
5. **Ước lượng p99 từ quá ít mẫu.** Một phân vị đuôi cần số quan sát đủ lớn để có ý nghĩa.
6. **Không nêu quy ước tính phân vị.** Các phương pháp nội suy có thể cho kết quả khác nhau với mẫu nhỏ.
7. **Không giữ dữ liệu gốc.** Khi không có từng phép đo, rất khó kiểm tra ngoại lệ hoặc tái tạo thống kê.

Trung vị và phân vị cho biết vị trí của các phép đo; IQR, MAD và độ lệch chuẩn cho biết mức độ phân tán; phân tích ngoại lệ giúp phân biệt nhiễu đo với hành vi thật. Kết hợp các thống kê này với phép đo ghép cặp và mô tả môi trường sẽ tạo ra một báo cáo benchmark đáng tin cậy hơn một con số thời gian đơn lẻ.
