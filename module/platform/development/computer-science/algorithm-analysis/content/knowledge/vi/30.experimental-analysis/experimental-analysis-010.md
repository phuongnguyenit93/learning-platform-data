# Đồ thị thời gian theo n và các phép chuẩn hóa n, n log n, n²

Đo thời gian chạy ở nhiều kích thước đầu vào giúp kiểm tra xem dữ liệu thực nghiệm có phù hợp với một mô hình tăng trưởng hay không. Chỉ nhìn đường thời gian `T(n)` thường khó phân biệt `n`, `n log n` và `n²`, nhất là khi kích thước còn nhỏ hoặc hằng số ẩn lớn. Chuẩn hóa thời gian bằng một hàm ứng viên giúp làm rõ xu hướng: nếu `T(n)` thật sự tỷ lệ với `f(n)`, tỷ số `T(n)/f(n)` thường tiến gần một hằng số khi `n` đủ lớn.

Ba phép chuẩn hóa thường dùng là `T(n)/n`, `T(n)/(n log n)` và `T(n)/n²`. Mỗi phép thử một giả thuyết tăng trưởng khác nhau. Một tỷ số gần như nằm ngang trên miền kích thước đủ lớn là dấu hiệu phù hợp với hàm chuẩn hóa tương ứng, nhưng vẫn cần kiểm tra nhiễu đo, kích thước đầu vào, hằng số và các hiệu ứng phần cứng.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích thực nghiệm bổ sung bằng chứng cho mô hình tiệm cận và giúp phát hiện khác biệt giữa các cài đặt. Bài này trình bày cách thu thập `T(n)`, vẽ đồ thị gốc và đồ thị chuẩn hóa, diễn giải các tỷ số `n`, `n log n`, `n²`, dùng hệ số tăng gấp đôi và đồ thị log-log, rồi kiểm tra mô hình bằng hồi quy và thiết kế thí nghiệm có kiểm soát.

## 1. Đo thời gian T(n) có kiểm soát

Gọi `T(n)` là thời gian chạy của thuật toán trên đầu vào có kích thước `n`. Trước khi vẽ đồ thị, cần xác định rõ:

- `n` đo đại lượng nào: số phần tử, số đỉnh, số cạnh, số bit hay kích thước tệp.
- Đầu vào có phân phối hoặc cấu trúc nào: ngẫu nhiên, đã sắp xếp, đảo ngược, thưa hay dày.
- Thời gian được đo là CPU time hay wall-clock time.
- Phần nào được tính: đọc dữ liệu, cấp phát bộ nhớ, tiền xử lý, chạy thuật toán và ghi kết quả.
- Môi trường chạy: CPU, RAM, hệ điều hành, trình biên dịch, cờ tối ưu và phiên bản thư viện.

Mỗi kích thước nên được chạy nhiều lần. Có thể dùng median để giảm ảnh hưởng của các lần chạy bị gián đoạn bởi tác vụ nền; nếu cần mô tả độ biến động, báo thêm phân vị hoặc khoảng tin cậy.

Với chương trình có JIT, cache hoặc khởi tạo một lần, nên tách warm-up khỏi các lần đo chính. Không trộn kết quả chạy nóng cache với chạy lạnh cache nếu mục tiêu là so sánh cùng một mô hình.

## 2. Đồ thị thời gian gốc T(n)

Đồ thị đầu tiên đặt kích thước `n` trên trục ngang và thời gian `T(n)` trên trục dọc. Đồ thị này cho biết chi phí thực tế trong miền kích thước đã đo, nhưng thường khó nhận ra dạng tiệm cận vì:

- Hằng số nhân có thể làm một thuật toán trông chậm hơn dù bậc tăng trưởng thấp hơn.
- Thành phần bậc thấp có thể chi phối ở kích thước nhỏ.
- Nhiễu đo và hiệu ứng cache làm đường cong không trơn.
- Các thuật toán có thể có điểm giao: một thuật toán tốt hơn ở `n` nhỏ nhưng kém hơn khi `n` lớn.

Vì vậy, đồ thị gốc nên được xem cùng các đồ thị chuẩn hóa và các tỉ số tăng trưởng.

## 3. Chuẩn hóa theo n

Nếu giả thuyết là `T(n) ≈ c n`, chia thời gian cho `n`:

`R_n(n) = T(n)/n`.

Nếu mô hình tuyến tính phù hợp và các thành phần thấp hơn không còn đáng kể, `T(n)/n` sẽ tiến gần hằng số `c`.

Diễn giải:

- `T(n)/n` gần ổn định: dữ liệu phù hợp với tăng trưởng tuyến tính.
- `T(n)/n` tăng đều: thuật toán có thể tăng nhanh hơn tuyến tính.
- `T(n)/n` giảm: có thể có chi phí khởi tạo cố định, hiệu ứng cache hoặc miền dữ liệu chưa đạt vùng tiệm cận.

Ví dụ, quét mảng một lần có `T(n)=a n+b`. Khi `n` lớn, `T(n)/n = a+b/n` tiến đến `a`.

## 4. Chuẩn hóa theo n log n

Nếu giả thuyết là `T(n) ≈ c n log n`, chia thời gian cho `n log n`:

`R_nlogn(n) = T(n)/(n log n)`.

Nếu thuật toán có tăng trưởng `n log n`, tỷ số này thường tiến gần hằng số. Cơ số của logarit không ảnh hưởng bậc tiệm cận vì đổi cơ số chỉ nhân với một hằng số.

Diễn giải:

- `T(n)/(n log n)` gần ổn định: phù hợp với mô hình `n log n`.
- `T(n)/(n log n)` tăng: tăng trưởng có thể nhanh hơn `n log n`, chẳng hạn gần `n²`.
- `T(n)/(n log n)` giảm: tăng trưởng có thể chậm hơn `n log n`, hoặc dữ liệu chưa vào vùng tiệm cận.

Đây là phép chuẩn hóa thường dùng khi đánh giá merge sort, heap sort hoặc các thuật toán sắp xếp dựa trên so sánh.

## 5. Chuẩn hóa theo n²

Nếu giả thuyết là `T(n) ≈ c n²`, chia thời gian cho `n²`:

`R_n2(n) = T(n)/n²`.

Nếu thuật toán có tăng trưởng bậc hai, tỷ số này sẽ tiến gần hằng số. Diễn giải:

- `T(n)/n²` gần ổn định: phù hợp với mô hình bậc hai.
- `T(n)/n²` giảm đều: có thể thuật toán tăng chậm hơn bậc hai.
- `T(n)/n²` tăng: có thể thuật toán tăng nhanh hơn bậc hai hoặc có một chi phí khác bắt đầu chi phối.

Ví dụ, hai vòng lặp lồng nhau duyệt toàn bộ cặp phần tử thường có `T(n)=a n²+b n+c`; khi `n` lớn, `T(n)/n²` tiến gần `a`.


## 6. Bảng so sánh ba phép chuẩn hóa

| Mô hình giả thuyết | Tỷ số cần vẽ | Nếu mô hình phù hợp khi n lớn |
|---|---|---|
| `T(n)=Θ(n)` | `T(n)/n` | Tiến gần hằng số |
| `T(n)=Θ(n log n)` | `T(n)/(n log n)` | Tiến gần hằng số |
| `T(n)=Θ(n²)` | `T(n)/n²` | Tiến gần hằng số |

Không nên chọn mô hình chỉ vì một tỷ số trông phẳng ở vài điểm. Cần xem nhiều kích thước, độ biến động giữa các lần chạy và cả hai tỷ số còn lại. Nếu cả ba tỷ số đều chưa ổn định, dữ liệu có thể chưa đủ lớn hoặc thuật toán không tuân theo một trong ba mô hình đơn giản trên.

## 7. Tỉ số khi tăng gấp đôi kích thước

Một cách khác là so sánh thời gian tại `n` và `2n`:

`Q(n) = T(2n)/T(n)`.

Nếu bỏ qua thành phần bậc thấp và giả sử `T(n) ≈ c f(n)`, ta có:

| Mô hình | Tỉ số tăng gấp đôi khi n đủ lớn |
|---|---:|
| `T(n) ≈ c n` | `Q(n) ≈ 2` |
| `T(n) ≈ c n log n` | `Q(n) ≈ 2 · log(2n)/log(n)` |
| `T(n) ≈ c n²` | `Q(n) ≈ 4` |

Với `n log n`, tỉ số tăng gấp đôi lớn hơn 2 một chút và tiến dần về 2 khi `n` tăng. Vì vậy, một vài phép đo có `Q(n)` gần 2 chưa đủ phân biệt tuyến tính với `n log n`; cần xem xu hướng qua nhiều mức `n`.

## 8. Đồ thị log-log và độ dốc

Nếu vẽ `log T(n)` theo `log n`, một mô hình lũy thừa `T(n) ≈ c n^α` có dạng gần đường thẳng với độ dốc `α`:

- Độ dốc gần 1 gợi ý tăng trưởng tuyến tính.
- Độ dốc gần 2 gợi ý tăng trưởng bậc hai.

Với `T(n) ≈ c n log n`, độ dốc hiệu dụng xấp xỉ `1 + 1/log n` nếu dùng log tự nhiên; nó tiến dần về 1. Do đó, `n log n` và `n` có thể khó phân biệt ở miền `n` nhỏ hoặc hẹp.

Đồ thị log-log hữu ích để nhìn xu hướng trên nhiều bậc kích thước, nhưng không thay thế phép chuẩn hóa. Các hằng số, thành phần cộng và giới hạn phần cứng có thể làm độ dốc quan sát bị lệch.

## 9. Hồi quy và kiểm tra phần dư

Ngoài việc nhìn đồ thị, có thể khớp dữ liệu với các mô hình ứng viên:

- Tuyến tính: `T(n) = a n + b`.
- `n log n`: `T(n) = a n log n + b n + c`.
- Bậc hai: `T(n) = a n² + b n + c`.

Sau khi ước lượng tham số, kiểm tra phần dư (residual) giữa thời gian đo và giá trị mô hình dự đoán. Một mô hình phù hợp thường có phần dư không còn xu hướng tăng hoặc giảm có hệ thống theo `n`.

Không nên chỉ chọn mô hình có sai số nhỏ nhất trên cùng dữ liệu nếu mô hình có quá nhiều tham số. Có thể dùng một phần kích thước để khớp và giữ các kích thước khác để kiểm tra khả năng dự đoán. Cũng cần xem độ biến động giữa các lần chạy thay vì chỉ nhìn một đường trung bình.

## 10. Ví dụ diễn giải một bảng đo

Giả sử đo được thời gian trung vị cho ba kích thước đầu vào:

| n | T(n) (ms) | T(n)/n | T(n)/(n log2 n) | T(n)/n² |
|---:|---:|---:|---:|---:|
| 1.000 | 10 | 0,0100 | 0,00100 | 0,0000100 |
| 2.000 | 22 | 0,0110 | 0,00100 | 0,0000055 |
| 4.000 | 48 | 0,0120 | 0,00100 | 0,0000030 |

Trong ví dụ minh họa này, `T(n)/(n log2 n)` gần như ổn định, còn `T(n)/n` tăng chậm và `T(n)/n²` giảm. Xu hướng phù hợp hơn với mô hình `n log n` trong miền đo. Đây chỉ là cách đọc dữ liệu mẫu; một kết luận thực nghiệm cần nhiều kích thước và nhiều lần chạy hơn.

## 11. Thiết kế thí nghiệm để tránh kết luận sai

Để đồ thị có ý nghĩa, cần kiểm soát:

1. **Kích thước đầu vào:** dùng nhiều giá trị `n`, thường tăng theo cấp số nhân như `n, 2n, 4n, 8n` để quan sát nhiều bậc kích thước.
2. **Phân phối dữ liệu:** thử dữ liệu ngẫu nhiên, đã sắp xếp, đảo ngược, trùng lặp hoặc thưa/dày nếu cấu trúc đầu vào ảnh hưởng thuật toán.
3. **Số lần lặp:** chạy nhiều lần ở mỗi `n`, báo median và độ phân tán.
4. **Warm-up và cache:** tách thời gian khởi động, biên dịch JIT hoặc nạp dữ liệu khỏi phần đo chính nếu không thuộc mục tiêu.
5. **Môi trường:** giữ nguyên phần cứng, phiên bản chương trình, cờ biên dịch và điều kiện tải hệ thống.
6. **Phạm vi đo:** quyết định rõ có tính đọc tệp, cấp phát, tiền xử lý và ghi kết quả hay không.
7. **Đơn vị và độ chính xác:** dùng đồng nhất đơn vị thời gian và tránh đo các tác vụ quá ngắn so với độ phân giải đồng hồ.

Không nên so sánh thuật toán bằng cách lấy một lần chạy duy nhất hoặc dùng các bộ dữ liệu khác nhau mà không nêu rõ. Với thuật toán ngẫu nhiên, cần lưu seed hoặc ghi rõ cách tạo dữ liệu để có thể tái lập.

## 12. Những giới hạn của chuẩn hóa

Chuẩn hóa là công cụ kiểm tra giả thuyết, không phải chứng minh tiệm cận. Một số nguyên nhân khiến tỷ số chưa tiến đến hằng số:

- `n` chưa đủ lớn để thành phần bậc cao chi phối.
- Hằng số ẩn và chi phí khởi tạo lớn.
- Cache, phân trang, garbage collection hoặc bộ nhớ bắt đầu bão hòa.
- Thuật toán thay đổi nhánh hoặc chuyển sang một chiến lược khác ở ngưỡng nhất định.
- Đầu vào có cấu trúc khiến thời gian phụ thuộc nhiều hơn một tham số.

Ví dụ, thuật toán đồ thị thường phụ thuộc cả số đỉnh `V` và số cạnh `E`; chỉ chuẩn hóa theo `n=V` có thể che khuất tác động của mật độ đồ thị. Khi đó cần đo và báo cáo theo cả `V` và `E`, hoặc chọn đại lượng đầu vào phản ánh số công việc thực tế.

## 13. Quy trình phân tích đồ thị thời gian

Khi kiểm tra một mô hình tăng trưởng thực nghiệm, hãy thực hiện:

1. **Định nghĩa T(n):** xác định chính xác phần chương trình được đo và ý nghĩa của `n`.
2. **Thu thập dữ liệu:** đo nhiều kích thước, nhiều lần lặp và lưu cả trung vị lẫn độ phân tán.
3. **Vẽ đồ thị gốc:** quan sát chi phí thực tế và điểm giao giữa các thuật toán.
4. **Vẽ ba tỷ số:** `T(n)/n`, `T(n)/(n log n)` và `T(n)/n²`.
5. **Tính tỉ số tăng gấp đôi:** xem `T(2n)/T(n)` có tiến gần 2 hay 4.
6. **Xem đồ thị log-log:** ước lượng độ dốc nhưng chú ý `n log n` có độ dốc hiệu dụng thay đổi chậm.
7. **Khớp mô hình:** thử hồi quy với các thành phần bậc thấp và kiểm tra residual.
8. **Kiểm tra miền dữ liệu:** bảo đảm kết luận không chỉ dựa trên một vùng kích thước hẹp.
9. **Công bố giới hạn:** nêu phần cứng, phân phối dữ liệu, số lần chạy và các hiệu ứng có thể ảnh hưởng.

Đồ thị thời gian gốc cho biết chi phí thực tế; các phép chuẩn hóa cho biết một hàm ứng viên có giải thích được xu hướng tăng trưởng hay không. Nếu `T(n)/n`, `T(n)/(n log n)` hoặc `T(n)/n²` tiến gần hằng số trên miền kích thước đủ lớn, đó là bằng chứng phù hợp với mô hình tương ứng. Kết luận đáng tin cậy cần kết hợp nhiều kích thước, phép đo lặp, tỉ số tăng gấp đôi, hồi quy và kiểm tra các yếu tố của môi trường chạy.

