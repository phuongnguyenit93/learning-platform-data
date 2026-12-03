# Đối chiếu dự đoán lý thuyết với kết quả đo có thể tái hiện

Phân tích tiệm cận dự đoán cách chi phí thuật toán tăng khi kích thước đầu vào lớn dần. Benchmark cho biết một chương trình cụ thể chạy như thế nào trên một máy, một cấu hình và một tập dữ liệu cụ thể. Hai loại kết quả bổ sung cho nhau nhưng không thể thay thế nhau: một vài phép đo không chứng minh được \(O(n\log n)\), còn một cận lý thuyết không tự cho biết thời gian chạy thực tế tính bằng mili giây.

Muốn đối chiếu hai phía, cần chuyển dự đoán lý thuyết thành giả thuyết có thể kiểm tra, thiết kế phép đo tái lập, phân tích xu hướng theo kích thước đầu vào và giải thích sai khác do hằng số, runtime, cache hoặc phân bố dữ liệu.

## 1. Từ mô hình lý thuyết đến giả thuyết thực nghiệm

Giả sử phân tích thuật toán dự đoán số phép toán:

\[
C(n)\in\Theta(f(n)).
\]

Ví dụ:

- \(f(n)=n\): tăng tuyến tính.
- \(f(n)=n\log n\): tăng gần tuyến tính nhưng có thêm thừa số logarit.
- \(f(n)=n^2\): tăng bậc hai.
- \(f(n)=2^n\): tăng theo hàm mũ.

Kết quả tiệm cận không xác định chính xác thời gian chạy. Một mô hình gần đúng cho thời gian thực tế có thể là:

\[
\boxed{T(n)\approx\alpha f(n)+\beta,}
\]

trong đó:

- \(\alpha\) phản ánh hằng số chi phí của các thao tác và môi trường thực thi.
- \(\beta\) phản ánh chi phí cố định như gọi hàm, khởi tạo, cấp phát ban đầu hoặc đo thời gian.

Đây là mô hình thực nghiệm đơn giản, không phải định nghĩa của Big-O. Khi \(n\) nhỏ, \(\beta\) có thể chi phối; khi \(n\) lớn, thành phần tăng theo \(f(n)\) thường chi phối hơn.

### Ví dụ giả thuyết

Nếu thuật toán sắp xếp được phân tích có \(O(n\log n)\) phép so sánh, có thể đặt giả thuyết:

> Khi tăng gấp đôi kích thước đầu vào, thời gian chạy sẽ tăng xấp xỉ theo tỉ số của \(n\log n\), sau khi chi phí cố định và hiệu ứng kích thước nhỏ không còn chi phối.

Giả thuyết này cụ thể hơn câu “thuật toán chạy nhanh”, vì nó chỉ ra đại lượng sẽ quan sát và xu hướng mong đợi.

## 2. Tỉ số khi tăng gấp đôi kích thước đầu vào

Một cách đơn giản để kiểm tra xu hướng là đo thời gian tại \(n\) và \(2n\), rồi tính:

\[
\boxed{R(n)=\frac{T(2n)}{T(n)}.}
\]

Nếu bỏ qua hằng số cố định và các hiệu ứng nhỏ, các mô hình tăng trưởng có tỉ số dự kiến:

| Mô hình | Tỉ số \(f(2n)/f(n)\) |
|---|---:|
| \(n\) | \(2\) |
| \(n\log_2 n\) | \(2\frac{\log_2 n+1}{\log_2 n}\) |
| \(n^2\) | \(4\) |
| \(n^k\) | \(2^k\) |
| \(2^n\) | \(2^n\) |

Với \(n\log n\):

\[
\frac{f(2n)}{f(n)}
=\frac{2n\log_2(2n)}{n\log_2 n}
=2\left(1+\frac1{\log_2 n}\right).
\]

Tỉ số này lớn hơn 2 nhưng tiến dần về 2 khi \(n\) tăng. Vì vậy, nếu đo ở kích thước nhỏ, \(n\log n\) có thể trông giống một hàm tăng mạnh hơn tuyến tính.

### Ví dụ giá trị dự đoán

Bảng dưới đây là giá trị của hàm \(f(n)=n\log_2 n\), không phải số đo thời gian của một chương trình:

| \(n\) | \(n\log_2 n\) | Tỉ số so với hàng trước |
|---:|---:|---:|
| 1.000 | khoảng 9.966 | — |
| 2.000 | khoảng 21.932 | 2,20 |
| 4.000 | khoảng 47.863 | 2,18 |
| 8.000 | khoảng 103.726 | 2,17 |

Tỉ số giảm dần về 2, phù hợp với xu hướng của \(n\log n\). Khi đo thời gian thật, tỉ số có thể lệch vì \(\beta\), cache, phân bổ CPU, bộ nhớ và sai số đo.

## 3. Ước lượng số mũ tăng trưởng cục bộ

Với các mô hình dạng lũy thừa \(T(n)\approx cn^k\), có thể ước lượng số mũ từ hai kích thước:

\[
\boxed{
p(n)=\log_2\left(\frac{T(2n)}{T(n)}\right).
}
\]

Nếu \(T(n)\) gần \(cn^k\), ta có:

\[
p(n)\approx k.
\]

Ví dụ:

- Tỉ số gần 2 cho \(p(n)\) gần 1.
- Tỉ số gần 4 cho \(p(n)\) gần 2.
- Tỉ số gần 8 cho \(p(n)\) gần 3.

Với \(T(n)\approx cn\log n\), số mũ cục bộ:

\[
p(n)=1+\log_2\left(1+\frac1{\log_2 n}\right),
\]

tiến dần về 1 từ phía trên. Đây là lý do không nên kết luận thuật toán có bậc \(n^k\) chỉ từ một vài kích thước đầu vào.

### Đồ thị log-log

Với mô hình lũy thừa:

\[
T(n)=cn^k,
\]

lấy log hai vế:

\[
\log T(n)=\log c+k\log n.
\]

Trên đồ thị \(\log T(n)\) theo \(\log n\), độ dốc gần bằng \(k\). Đây là một công cụ mô tả xu hướng, không phải chứng minh tiệm cận. Các mô hình như \(n\log n\), \(n\log^2n\) hoặc mô hình có nhiều thành phần có thể cho độ dốc thay đổi theo miền dữ liệu.

## 4. Thiết kế benchmark để kết quả có thể tái hiện

Một benchmark có thể tái lập (*reproducible benchmark*) phải mô tả đủ điều kiện để người khác chạy lại và hiểu phép đo.

### Xác định câu hỏi và ranh giới đo

Trước khi viết benchmark, xác định:

- Đo thời gian của riêng thuật toán hay toàn bộ quy trình đầu-cuối?
- Có tính khởi tạo, đọc tệp, sinh dữ liệu và sao chép đầu vào không?
- Đo cold start hay steady state?
- Đo số phép toán, thời gian CPU hay thời gian thực (*wall-clock time*)?
- Đầu ra có cần được kiểm tra tính đúng đắn trong vùng đo không?

Ví dụ, nếu so sánh hai thuật toán sắp xếp:

- Nếu chỉ so sánh lõi sắp xếp, có thể tạo bản sao đầu vào trước khi bắt đầu đồng hồ.
- Nếu ứng dụng thực tế phải sao chép dữ liệu trước khi sắp xếp, cần đo cả bước sao chép.

Hai lựa chọn trả lời hai câu hỏi khác nhau. Điều quan trọng là dùng cùng một ranh giới cho mọi thuật toán được so sánh.

### Chọn kích thước và phân bố đầu vào

Nên chọn một dãy kích thước tăng theo cấp số nhân hoặc nhân một hệ số cố định, chẳng hạn:

\[
n,\ 2n,\ 4n,\ 8n,\ 16n.
\]

Đồng thời, mô tả dạng dữ liệu:

- Ngẫu nhiên đều.
- Đã sắp xếp.
- Đảo ngược.
- Nhiều khóa trùng.
- Phân bố lệch hoặc có cấu trúc đặc biệt.

Một thuật toán có thể nhạy với thứ tự hoặc phân bố khóa. Nếu chỉ đo một loại dữ liệu, kết quả không đại diện cho mọi đầu vào.

### Cố định ngẫu nhiên

Nếu benchmark dùng dữ liệu ngẫu nhiên hoặc thuật toán ngẫu nhiên:

- Ghi rõ bộ sinh số ngẫu nhiên và seed.
- Giữ cùng dữ liệu giữa các thuật toán khi cần so sánh công bằng.
- Dùng nhiều seed nếu mục tiêu là đo biến động theo ngẫu nhiên.
- Nêu rõ kỳ vọng được lấy theo lựa chọn của thuật toán, phân bố đầu vào hay cả hai.

Seed cố định giúp tái lập một lần chạy, nhưng một seed duy nhất không đại diện cho toàn bộ phân bố ngẫu nhiên.

## 5. Quy trình đo thời gian

Một quy trình cơ bản:

1. Biên dịch hoặc khởi động chương trình theo chế độ cần khảo sát.
2. Kiểm tra đầu vào và đầu ra của thuật toán.
3. Chạy warm-up nếu mục tiêu là steady state.
4. Bắt đầu đồng hồ đơn điệu (*monotonic clock*) ngay trước ranh giới đo.
5. Thực thi thuật toán và dừng đồng hồ ngay sau ranh giới đã định.
6. Lặp lại nhiều lần với cùng điều kiện.
7. Báo cáo phân bố kết quả, không chỉ một con số duy nhất.

Mã giả:

~~~text
for each input_size n:
    dataset = generate_input(n, distribution, seed)
    verify_input(dataset)

    warm_up_if_required(dataset)

    times = []
    repeat r times:
        input_copy = prepare_input(dataset)
        start = monotonic_clock()
        result = algorithm(input_copy)
        stop = monotonic_clock()
        verify_result(result)
        times.append(stop - start)

    report(n, median(times), quantiles(times), environment)
~~~

Nếu bước chuẩn bị đầu vào hoặc kiểm tra kết quả nằm ngoài vùng đo, cần nói rõ. Nếu ứng dụng thực tế phải trả chi phí đó, hãy đo thêm một thí nghiệm end-to-end.

### Vì sao cần nhiều lần lặp?

Thời gian chạy có thể biến động do:

- Lịch CPU và tiến trình nền.
- Cache hit/miss.
- Garbage collection.
- JIT compilation.
- Page fault và truy cập thiết bị lưu trữ.
- Tần số CPU và trạng thái nhiệt.

Một lần đo không cho biết mức biến động. Nên báo cáo trung vị, phân vị hoặc độ phân tán như khoảng tứ phân vị (*IQR*). Nếu dùng trung bình, cần kèm thông tin về độ phân tán và cách xử lý ngoại lệ.

## 6. Phân biệt số phép toán và thời gian thực

Mô hình độ phức tạp thường đếm một loại thao tác trừu tượng:

- So sánh.
- Phép gán.
- Phép cộng.
- Lần truy cập bộ nhớ.
- Lần đọc/ghi trang.

Thời gian thực lại phụ thuộc chi phí của từng thao tác trên máy cụ thể. Hai thuật toán có cùng số phép toán tiệm cận nhưng có thể khác thời gian vì:

- Truy cập bộ nhớ tuần tự hay ngẫu nhiên.
- Cache locality.
- Số lần cấp phát.
- Nhánh khó dự đoán.
- Mức song song hóa.
- Chi phí gọi hàm hoặc thư viện.

Nếu có thể, nên đo cả số thao tác quan trọng và thời gian. Số thao tác giúp kiểm tra mô hình thuật toán; thời gian cho biết hiệu năng triển khai trên môi trường đã nêu.

## 7. Giải thích sai khác giữa dự đoán và đo lường

Giả sử lý thuyết dự đoán \(T(n)\in\Theta(n\log n)\), nhưng tỉ số đo \(T(2n)/T(n)\) lớn hơn dự kiến. Không nên kết luận ngay phân tích lý thuyết sai. Hãy kiểm tra:

### Hằng số và chi phí cố định

Với mô hình:

\[
T(n)=\alpha n\log n+\beta,
\]

khi \(n\) nhỏ, \(\beta\) có thể chi phối; tỉ số đo có thể khác đáng kể so với tỉ số của \(n\log n\). Cần đo đủ nhiều kích thước để quan sát vùng mà thành phần tăng trưởng chi phối.

### Cache và phân cấp bộ nhớ

Khi kích thước dữ liệu vượt cache L1, L2 hoặc L3, thời gian có thể tăng mạnh do nhiều lần truy cập RAM hơn. Đây là thay đổi hằng số hiệu dụng và hành vi bộ nhớ, không nhất thiết làm đổi số phép toán tiệm cận.

### Runtime và biên dịch

JIT, warm-up, garbage collection hoặc tối ưu hóa của compiler có thể làm các lần chạy đầu khác với steady state. Cần ghi phiên bản runtime, compiler, cờ tối ưu và chế độ đo.

### Phân bố đầu vào

Nếu thuật toán nhạy với thứ tự hoặc khóa trùng, dữ liệu đo có thể không đại diện cho giả thiết của phân tích. Phải so sánh đúng mô hình đầu vào: worst-case với worst-case, average-case với đúng phân bố đã nêu.

### Nhiễu đo và tải nền

Tiến trình khác, thay đổi tần số CPU hoặc hoạt động I/O có thể tạo ra ngoại lệ. Lặp lại, kiểm soát môi trường và báo cáo độ phân tán giúp nhận biết hiện tượng này.

## 8. Ví dụ: kiểm tra hai dự đoán tăng trưởng

Giả sử có hai giả thuyết cho một đoạn xử lý:

- \(H_1\): chi phí tỷ lệ với \(n\log n\).
- \(H_2\): chi phí tỷ lệ với \(n^2\).

Với mỗi kích thước \(n\), đo \(T(n)\) và \(T(2n)\). Nếu tỉ số ổn định gần 2, dữ liệu có thể phù hợp hơn với \(H_1\) ở miền đo. Nếu tỉ số tiến gần 4, dữ liệu có thể phù hợp hơn với \(H_2\).

Nhưng cần thận trọng:

- \(n\log n\) có tỉ số lớn hơn 2 ở kích thước hữu hạn.
- Chi phí cố định có thể làm tỉ số nhỏ hơn dự đoán.
- Một miền kích thước hẹp có thể khiến hai mô hình trông gần nhau.
- Nhiễu và cache có thể làm tỉ số dao động.

Vì vậy, cần dùng nhiều kích thước, nhiều lần lặp, đồ thị và phân tích thao tác. Kết quả thực nghiệm chỉ hỗ trợ hoặc đặt nghi vấn cho giả thuyết; nó không thay thế chứng minh toán học.

## 9. So sánh công bằng hai thuật toán

Khi so sánh thuật toán \(A\) và \(B\):

1. Dùng cùng tập đầu vào hoặc các tập tương đương theo cùng phân bố.
2. Dùng cùng cấu hình phần cứng và runtime.
3. Dùng cùng ranh giới đo.
4. Giữ nhất quán việc tính khởi tạo, sao chép, cấp phát và kiểm tra kết quả.
5. Hoán đổi thứ tự chạy hoặc dùng thiết kế đo theo cặp để giảm ảnh hưởng của tải nền theo thời gian.
6. Kiểm tra kết quả trả về để chắc chắn hai thuật toán thực hiện cùng bài toán.
7. Báo cáo riêng từng kích thước và phân bố dữ liệu.

Không nên tối ưu tham số cho một thuật toán nhưng dùng cấu hình mặc định cho thuật toán còn lại, trừ khi mục tiêu nghiên cứu chính là so sánh cấu hình mặc định.

## 10. Ghi lại môi trường để tái lập

Một báo cáo cần lưu tối thiểu:

| Nhóm | Thông tin |
|---|---|
| Mã nguồn | Phiên bản, commit hoặc bản phát hành |
| Trình biên dịch/runtime | Tên, phiên bản, cờ tối ưu, JIT |
| Phần cứng | CPU, số lõi, RAM, thiết bị lưu trữ |
| Hệ điều hành | Tên, phiên bản, kiến trúc |
| Đầu vào | Kích thước, phân bố, seed hoặc mã sinh dữ liệu |
| Benchmark | Số lần lặp, warm-up, đồng hồ, ranh giới đo |
| Môi trường | Tải nền, chế độ nguồn, giới hạn CPU/RAM nếu có |
| Kết quả | Trung vị, phân vị, độ phân tán, số phép toán nếu có |

Nếu dữ liệu đầu vào lớn, có thể lưu tệp dữ liệu hoặc lưu script sinh dữ liệu cùng seed và cấu hình. Không nên chỉ ghi “dữ liệu ngẫu nhiên” mà không có cách tái tạo.

## 11. Từ kết quả đo đến kết luận có giới hạn

Một kết luận tốt phân biệt ba lớp:

**Điều lý thuyết chứng minh**

Ví dụ: số phép so sánh của thuật toán thuộc \(\Theta(n\log n)\) theo mô hình đã nêu.

**Điều benchmark quan sát**

Ví dụ: trên CPU, runtime, cấu hình và dãy kích thước đã ghi, trung vị thời gian tăng theo xu hướng phù hợp với \(n\log n\).

**Điều chưa thể kết luận**

Ví dụ: benchmark không chứng minh cận đúng cho mọi đầu vào, mọi máy hoặc mọi kích thước; cũng không chứng minh thuật toán không có trường hợp xấu hơn.

Nên tránh các câu như “đã đo và chứng minh Big-O”. Big-O là phát biểu toán học về tăng trưởng khi kích thước tăng; đo lường chỉ quan sát hữu hạn điểm trong một môi trường cụ thể.

## 12. Bảng kiểm cho một báo cáo có thể tái hiện

Trước khi công bố kết quả, kiểm tra:

1. Giả thuyết lý thuyết và mô hình chi phí có được nêu rõ không?
2. Đã xác định đúng worst-case, average-case hay expected-time chưa?
3. Đầu vào có thể được tái tạo từ tệp hoặc seed không?
4. Các kích thước đầu vào có đủ rộng để quan sát xu hướng không?
5. Ranh giới đo có giống nhau giữa các thuật toán không?
6. Warm-up và trạng thái cache có được mô tả không?
7. Có đủ số lần lặp và chỉ số độ phân tán không?
8. Có ghi phần cứng, hệ điều hành, compiler/runtime và cấu hình không?
9. Đầu ra có được kiểm tra tính đúng đắn không?
10. Kết luận có tách điều đã chứng minh khỏi điều chỉ quan sát không?

## 13. Những lỗi thường gặp

- **Xem một vài lần đo là bằng chứng Big-O:** dữ liệu hữu hạn không chứng minh giới hạn tiệm cận.
- **Không nêu phân bố đầu vào:** thời gian đo có thể không tương ứng với mô hình lý thuyết.
- **So sánh các ranh giới đo khác nhau:** một thuật toán có thể bị tính cả sao chép hoặc khởi tạo trong khi thuật toán kia thì không.
- **Không warm-up khi runtime cần warm-up:** kết quả có thể chủ yếu phản ánh JIT hoặc khởi tạo.
- **Warm-up nhưng không báo cáo:** người khác không thể tái lập trạng thái đo.
- **Chỉ đo một kích thước:** không thể kiểm tra xu hướng tăng trưởng.
- **Chỉ báo cáo trung bình:** các ngoại lệ hoặc độ lệch có thể bị che khuất.
- **Bỏ qua hằng số và chi phí cố định:** thuật toán có số mũ tốt hơn chưa chắc nhanh hơn ở kích thước nhỏ.
- **Không kiểm tra đầu ra:** chương trình nhanh nhưng trả kết quả sai không phải một cải tiến hợp lệ.
- **Nhầm số phép toán với wall-clock time:** hai đại lượng có mô hình chi phí khác nhau.
- **Không lưu seed, mã nguồn và cấu hình:** kết quả không thể tái hiện.
- **Khái quát quá mức từ một máy:** benchmark chỉ mô tả môi trường đã đo.

Đối chiếu lý thuyết với thực nghiệm cần bắt đầu từ một giả thuyết định lượng, chẳng hạn tỉ số tăng trưởng khi gấp đôi \(n\), rồi đo trên nhiều kích thước và nhiều lần lặp trong điều kiện được ghi lại. Phân tích tiệm cận giải thích xu hướng khi \(n\) lớn; benchmark cho biết hằng số, runtime, cache và phần cứng ảnh hưởng ra sao trong môi trường cụ thể. Kết quả đáng tin cậy phải tái hiện được và phân biệt rõ điều toán học đã chứng minh với điều thực nghiệm chỉ quan sát.
