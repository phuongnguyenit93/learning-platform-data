# Đo thời gian chạy thay vì trộn với tạo dữ liệu hoặc xuất kết quả

Một phép đo thời gian chỉ có ý nghĩa khi ta biết chính xác phần công việc nào nằm trong vùng được bấm giờ. Nếu mục tiêu là so sánh hai thuật toán, việc tạo dữ liệu, sao chép đầu vào, biên dịch, khởi động chương trình hoặc in kết quả có thể che khuất chi phí của thuật toán cần đo. Ngược lại, nếu mục tiêu là đánh giá toàn bộ ứng dụng, loại bỏ các bước đó khỏi phép đo sẽ không phản ánh trải nghiệm thực tế.

Vì vậy, benchmark cần xác định rõ **ranh giới đo**. Với phép đo kernel thuật toán, thường tạo và kiểm tra đầu vào trước, chỉ bấm giờ phần thuật toán, rồi kiểm tra hoặc xuất kết quả sau. Với phép đo end-to-end, ta đo toàn bộ pipeline và báo rõ các thành phần. Không có một ranh giới đúng cho mọi câu hỏi; điều quan trọng là phép đo phải phù hợp với câu hỏi và được áp dụng nhất quán.

Bài học này xây dựng một quy trình benchmark có thể lặp lại: tách setup, tạo dữ liệu, chạy thuật toán và xử lý kết quả; dùng đồng hồ đơn điệu độ phân giải cao; warm-up và lặp nhiều lần; kiểm soát nhiễu hệ thống; tóm tắt phân phối thời gian; đồng thời ghi lại môi trường và workload để người khác có thể tái lập phép đo.

## 1. Đo đúng câu hỏi cần trả lời

Trước khi viết benchmark, hãy xác định mục tiêu:

- **Kernel benchmark:** thuật toán mất bao lâu khi đầu vào đã sẵn sàng trong bộ nhớ.
- **End-to-end benchmark:** toàn bộ quy trình từ nhận dữ liệu đến tạo kết quả mất bao lâu.
- **Throughput benchmark:** hệ thống xử lý được bao nhiêu phần tử hoặc yêu cầu trong một đơn vị thời gian.
- **Latency benchmark:** một thao tác hoặc yêu cầu riêng lẻ mất bao lâu, kể cả các đuôi phân phối.

Ví dụ, nếu muốn so sánh hai thuật toán sắp xếp trong RAM, ta thường đo riêng thời gian sắp xếp trên một bản sao đầu vào đã chuẩn bị sẵn. Nếu muốn đo một dịch vụ nhận tệp, sắp xếp rồi ghi ra đĩa, phải đo cả đọc tệp, sắp xếp và ghi kết quả, hoặc báo từng thành phần riêng.

Một báo cáo tốt nêu rõ vùng được bấm giờ, những bước bị loại ra và lý do loại chúng.

## 2. Các giai đoạn của một lần chạy

Một chương trình benchmark thường có các giai đoạn:

1. **Setup:** cấp phát cấu trúc, đọc cấu hình, khởi tạo thư viện hoặc tạo trạng thái ban đầu.
2. **Tạo dữ liệu:** sinh đầu vào, chọn phân phối, tạo seed hoặc tải dữ liệu từ tệp.
3. **Chuẩn bị lần chạy:** sao chép hoặc khôi phục đầu vào để mỗi lần đo bắt đầu từ trạng thái tương đương.
4. **Warm-up:** chạy thử để làm nóng JIT, cache, allocator hoặc các đường thực thi.
5. **Timed region:** bắt đầu đồng hồ, thực hiện đúng phần công việc cần đo, dừng đồng hồ.
6. **Kiểm tra kết quả:** xác nhận tính đúng đắn, tính checksum hoặc so sánh với kết quả tham chiếu.
7. **Xuất và lưu kết quả:** in log, ghi CSV hoặc hiển thị thống kê.

Với kernel benchmark, giai đoạn 2, 3, 6 và 7 thường nằm ngoài vùng được bấm giờ. Setup có thể nằm ngoài hoặc trong tùy câu hỏi. Với end-to-end benchmark, một số hoặc tất cả các giai đoạn đó phải được tính vào thời gian.

## 3. Tách tạo dữ liệu khỏi thời gian thuật toán

Giả sử cần so sánh hai thuật toán sắp xếp `A` và `B` trên cùng một dãy. Nếu tạo dãy ngẫu nhiên bên trong vùng bấm giờ, thời gian đo được là:

\[
T_{measured}=T_{generate}+T_{sort}+T_{overhead}.
\]

Nếu mục tiêu là đo riêng `T_sort`, phần tạo dữ liệu có thể chiếm phần lớn thời gian và làm sai lệch so sánh. Ta nên tạo dữ liệu trước:

```text
input = generate_dataset(seed, n)
input_A = copy(input)
input_B = copy(input)

start = monotonic_clock()
sort_A(input_A)
elapsed_A = monotonic_clock() - start

start = monotonic_clock()
sort_B(input_B)
elapsed_B = monotonic_clock() - start

verify_sorted(input_A)
verify_sorted(input_B)
```

Việc sao chép cũng nằm ngoài vùng đo nếu ta chỉ muốn so sánh kernel. Nếu ứng dụng thật phải sao chép dữ liệu trước khi sắp xếp, hãy đo thêm một benchmark end-to-end có tính cả bước đó.

### 3.1. Mỗi lần chạy phải có trạng thái đầu vào tương đương

Không nên chạy thuật toán sắp xếp nhiều lần liên tiếp trên cùng một mảng đã được sắp xếp bởi lần chạy đầu, rồi coi các lần sau là cùng workload. Insertion Sort sẽ thấy `I=0`; Quicksort hoặc Merge Sort cũng có thể có hành vi khác với dữ liệu ban đầu.

Hãy tạo một bản sao từ dữ liệu gốc trước mỗi lần chạy, hoặc tạo sẵn một tập bản sao độc lập. Việc tạo bản sao phải nằm ngoài timed region nếu mục tiêu là đo riêng thuật toán.

## 4. Tách xuất kết quả và logging

In kết quả ra terminal, ghi JSON hoặc ghi tệp có thể tốn nhiều thời gian hơn bản thân thuật toán. Nếu mục tiêu là đo kernel, không đưa các thao tác này vào vùng bấm giờ.

Ví dụ:

```text
start = monotonic_clock()
result = algorithm(input)
elapsed = monotonic_clock() - start

check_result(result)
print(elapsed)
write_report(result, elapsed)
```

Không nên đặt `print`, format chuỗi, serialize hoặc ghi tệp trong vùng timed trừ khi các thao tác đó thuộc phạm vi đang đánh giá.

Tuy nhiên, không được loại bỏ mọi hoạt động tiêu thụ kết quả nếu trình biên dịch hoặc runtime có thể tối ưu bỏ phép tính không được sử dụng. Có thể tính checksum hoặc xác minh kết quả sau khi dừng đồng hồ; cách này vừa giữ kết quả có thể quan sát được vừa không trộn chi phí kiểm tra vào thời gian kernel.

## 5. Biên dịch, khởi động và warm-up

### 5.1. Biên dịch

Nếu chương trình được biên dịch trước khi chạy, thời gian biên dịch không nên nằm trong phép đo runtime của thuật toán. Nếu câu hỏi là thời gian build toàn bộ dự án, hãy đo riêng build time.

Với ngôn ngữ có JIT hoặc runtime tối ưu động, những lần chạy đầu có thể bao gồm:

- Nạp lớp hoặc module.
- Biên dịch mã sang dạng máy.
- Khởi tạo thư viện.
- Tạo cache hoặc cấu trúc nội bộ.
- Cấp phát vùng nhớ ban đầu.

### 5.2. Warm-up

Warm-up chạy workload đại diện trước khi đo chính thức. Nó giúp hệ thống đi vào trạng thái ổn định hơn, đặc biệt với JIT, cache và allocator.

Ví dụ:

```text
for i = 1 to warmup_count:
    scratch = fresh_copy(input)
    algorithm(scratch)

times = []
for i = 1 to repetitions:
    data = fresh_copy(input)
    start = monotonic_clock()
    algorithm(data)
    times.append(monotonic_clock() - start)
```

Warm-up cũng có thể làm nóng cache dữ liệu. Nếu mục tiêu là đo cold-cache performance, không được vô tình warm-up chính dữ liệu sẽ dùng trong phép đo; phải thiết kế và mô tả trạng thái cache rõ ràng.

## 6. Dùng đồng hồ phù hợp

Nên dùng đồng hồ đơn điệu (*monotonic clock*) có độ phân giải cao cho phép đo khoảng thời gian. Đồng hồ đơn điệu không bị lùi hoặc nhảy do đồng bộ giờ hệ thống.

Không nên dùng thời gian lịch (*wall-clock time*) nếu API có thể thay đổi khi hệ điều hành cập nhật đồng hồ. Chọn API đo thời gian phù hợp với ngôn ngữ/runtime, chẳng hạn bộ đếm hiệu năng hoặc đồng hồ đơn điệu độ phân giải cao.

### 6.1. Độ phân giải và thời gian quá ngắn

Nếu một lần chạy chỉ mất vài micro giây hoặc ngắn hơn độ phân giải hiệu dụng của đồng hồ, kết quả đơn lẻ có thể không đáng tin cậy. Có thể:

- Chạy nhiều lần trong một batch rồi chia cho số lần thực hiện.
- Tăng kích thước đầu vào để vùng timed đủ dài.
- Đo overhead của harness và báo rõ nếu nó đáng kể.

Không nên lấy một con số rất nhỏ từ một lần đo rồi diễn giải như thời gian chính xác.

## 7. Lặp lại phép đo và tóm tắt phân phối

Thời gian chạy thay đổi do lập lịch CPU, cache, bộ nhớ, nhiệt độ, tần số CPU, tiến trình nền và các yếu tố khác. Một phép đo đơn lẻ không mô tả được biến động.

Hãy lặp lại benchmark nhiều lần và lưu từng quan sát:

\[
t_1,t_2,\ldots,t_k.
\]

Các thống kê thường dùng:

- **Median:** ít bị ảnh hưởng bởi một vài lần chạy bất thường.
- **Mean:** hữu ích khi cần ước lượng thời gian trung bình, nhưng nhạy với outlier.
- **Standard deviation:** mô tả độ phân tán quanh trung bình.
- **IQR:** khoảng giữa phân vị 25% và 75%, bền vững hơn với outlier.
- **P95/P99:** hữu ích khi quan tâm độ trễ đuôi của dịch vụ.

Không có một thống kê duy nhất phù hợp cho mọi câu hỏi. Khi so sánh hiệu năng điển hình của kernel, median và IQR thường dễ diễn giải; khi quan tâm thời gian trung bình của workload, cần báo mean và mức phân tán; với dịch vụ tương tác, p95 hoặc p99 có thể quan trọng hơn.

### 7.1. Không xóa outlier một cách tùy tiện

Một lần chạy chậm có thể do tiến trình nền, nhưng cũng có thể phản ánh hành vi thực tế như page fault, cache miss hoặc garbage collection. Chỉ loại bỏ quan sát khi có quy tắc loại trừ được xác định trước và có bằng chứng về nguyên nhân không thuộc workload. Tốt hơn là lưu dữ liệu thô và báo cả cách xử lý outlier.

## 8. Kiểm soát thứ tự chạy và nhiễu hệ thống

Nếu đo thuật toán `A` nhiều lần trước rồi mới đo `B`, trạng thái máy có thể thay đổi giữa hai nhóm: nhiệt độ, tần số CPU, cache hoặc tải nền. Một cách giảm thiên lệch là xen kẽ hoặc ngẫu nhiên hóa thứ tự:

```text
for round in 1..k:
    order = random_permutation([A, B])
    for algorithm in order:
        run_one_measurement(algorithm, dataset)
```

Khi có thể, nên:

- Đóng hoặc hạn chế các tiến trình nền không liên quan.
- Dùng cùng một máy, cùng cấu hình nguồn và cùng phiên bản phần mềm.
- Ghi nhận nhiệt độ, tần số CPU hoặc tải hệ thống nếu chúng ảnh hưởng đáng kể.
- Tránh chạy nhiều benchmark cạnh tranh CPU hoặc I/O trên cùng máy.
- Giữ thứ tự đo có thể tái lập bằng seed.

Không nhất thiết phải tắt mọi cơ chế của hệ điều hành; điều quan trọng là ghi rõ môi trường và giảm các yếu tố không kiểm soát được.

## 9. Thiết kế workload đại diện

Một thuật toán không có một thời gian duy nhất cho mọi đầu vào cùng kích thước. Cần chọn workload phản ánh cấu trúc dữ liệu và mục tiêu sử dụng.

Với thuật toán sắp xếp, có thể thử:

- Dãy đã tăng dần.
- Dãy giảm dần.
- Hoán vị ngẫu nhiên.
- Dãy có ít nghịch thế.
- Dãy có ít run dài.
- Dãy nhiều khóa trùng nhau.
- Dữ liệu có phân phối lệch hoặc một vài giá trị ngoại lệ.

Với mỗi workload, ghi:

- Kích thước `n`.
- Cách sinh dữ liệu và seed.
- Phân phối khóa hoặc mức presortedness.
- Kiểu dữ liệu và kích thước bản ghi.
- Số lần lặp và cách khôi phục đầu vào.

Không nên chỉ dùng một đầu vào thuận lợi cho thuật toán đang được đánh giá. Workload phải đại diện cho phạm vi sử dụng hoặc được chọn có chủ đích để kiểm tra các trường hợp biên.

## 10. Đo theo nhiều kích thước và kiểm tra xu hướng tiệm cận

Để hiểu xu hướng tăng trưởng, cần đo nhiều kích thước `n`, chẳng hạn tăng theo hệ số hai:

\[
n,2n,4n,8n,\ldots
\]

Với mỗi kích thước, đo cùng loại workload và cùng ranh giới timed. Có thể quan sát tỷ số:

\[
\frac{T(2n)}{T(n)}.
\]

Trực giác:

| Mô hình tăng trưởng | Tỷ số khi tăng `n` lên `2n` |
|---|---:|
| `Θ(1)` | Khoảng `1` |
| `Θ(log n)` | Tiến gần `1` khi `n` lớn |
| `Θ(n)` | Khoảng `2` |
| `Θ(n log n)` | Lớn hơn `2` một chút |
| `Θ(n²)` | Khoảng `4` |

Đây chỉ là dấu hiệu thực nghiệm, không phải chứng minh độ phức tạp. Hằng số, cache, cấp phát, JIT, bộ nhớ và giới hạn phần cứng có thể làm tỷ số lệch khỏi dự đoán ở kích thước vừa và nhỏ.

### 10.1. Chuẩn hóa theo hàm dự đoán

Nếu giả thuyết thời gian là `T(n)=Θ(f(n))`, có thể xem xét:

\[
\frac{T(n)}{f(n)}.
\]

Nếu tỷ số ổn định trong miền kích thước đủ lớn, dữ liệu tương thích với giả thuyết đó. Tuy nhiên, không nên khớp một đường cong duy nhất trên ít điểm đo rồi tuyên bố đã chứng minh `O`, `Ω` hoặc `Θ`.

## 11. Đo riêng setup, kernel và end-to-end

Một báo cáo có thể trình bày nhiều con số để tránh nhầm lẫn:

| Chỉ số | Bao gồm | Không bao gồm |
|---|---|---|
| Setup time | Cấp phát, khởi tạo cấu trúc | Kernel chính nếu được đo riêng |
| Data generation time | Sinh hoặc tải đầu vào | Thuật toán chính |
| Kernel time | Phần thuật toán được chọn | Tạo dữ liệu, kiểm tra và xuất kết quả |
| Validation time | Kiểm tra tính đúng của kết quả | Kernel nếu được đo riêng |
| Output time | Format và ghi kết quả | Kernel nếu được đo riêng |
| End-to-end time | Toàn bộ pipeline theo đặc tả | Chỉ loại các bước không thuộc ứng dụng |

Nếu benchmark chỉ báo một con số, người đọc khó biết con số đó đại diện cho công việc nào. Khi cần so sánh thuật toán, kernel time hữu ích; khi cần lập kế hoạch hệ thống, end-to-end time thường quan trọng hơn.

## 12. Một harness benchmark mẫu

Mã giả sau thể hiện ranh giới đo cho kernel:

```text
benchmark(algorithm, base_dataset, warmups, repetitions):
    for i = 1 to warmups:
        data = copy(base_dataset)
        result = algorithm(data)
        verify(result)

    times = []

    for i = 1 to repetitions:
        data = copy(base_dataset)       # outside timed region

        start = monotonic_clock()
        result = algorithm(data)
        stop = monotonic_clock()

        times.append(stop - start)
        verify(result)                  # outside timed region

    return summarize(times)
```

Nếu thuật toán sửa đổi đầu vào tại chỗ, `copy` bảo đảm mỗi lần chạy bắt đầu từ cùng dữ liệu. Nếu chi phí sao chép là một phần của ứng dụng thật, hãy đo thêm end-to-end time có tính bước đó.

## 13. Đảm bảo tính đúng đắn khi đo hiệu năng

Một benchmark nhanh nhưng trả kết quả sai không phải là một cải tiến. Cần kiểm tra kết quả ngoài timed region:

- So sánh với lời giải tham chiếu trên đầu vào nhỏ.
- Kiểm tra invariant hoặc điều kiện đầu ra.
- Kiểm tra checksum hoặc tổng kiểm tra khi kết quả lớn.
- Dùng cùng tiêu chí đúng đắn cho tất cả thuật toán được so sánh.

Với thuật toán ngẫu nhiên, ghi seed hoặc ghi rõ cách tạo random stream. Với thuật toán gần đúng, xác minh kết quả thỏa dung sai đã nêu. Với thuật toán song song, kiểm tra cả tính đúng đắn và điều kiện đồng bộ.

## 14. Thông tin môi trường cần ghi lại

Để người khác có thể tái lập benchmark, báo cáo nên lưu:

- CPU, số lõi, kiến trúc và dung lượng RAM.
- Hệ điều hành và phiên bản kernel.
- Trình biên dịch/runtime, phiên bản và cờ tối ưu.
- Phiên bản mã nguồn hoặc commit.
- Cấu hình bộ nhớ, allocator và thư viện phụ thuộc.
- Kích thước dữ liệu, phân phối, seed và số lần lặp.
- Ranh giới timed và số warm-up.
- Thống kê được báo cáo và quy tắc xử lý outlier.

Nếu đo I/O, ghi thêm loại thiết bị, hệ thống tệp, kích thước khối, cache policy và việc dữ liệu có nằm sẵn trong page cache hay không.

## 15. Các yếu tố gây nhiễu thường gặp

- **Tạo dữ liệu trong timed region:** làm lẫn chi phí sinh dữ liệu với thuật toán.
- **In hoặc ghi kết quả trong timed region:** I/O văn bản có thể chi phối thời gian.
- **Không khôi phục đầu vào:** lần chạy sau có thể nhận dữ liệu đã bị biến đổi.
- **Đo trước khi JIT ổn định:** các lần đầu có thể bao gồm biên dịch động.
- **Không warm-up hoặc warm-up sai mục tiêu:** trạng thái cache không tương ứng với câu hỏi.
- **Dùng đồng hồ không đơn điệu:** thay đổi đồng hồ hệ thống có thể làm sai thời gian đo.
- **Chạy quá ít lần:** không thấy được biến động và outlier.
- **Chỉ báo cáo lần nhanh nhất:** có thể che khuất latency thường gặp.
- **Đo hai thuật toán theo hai điều kiện khác nhau:** kết quả không còn so sánh công bằng.
- **Đầu vào không đại diện:** kết luận chỉ đúng với workload đã thử.
- **Không xác minh kết quả:** có thể benchmark một chương trình sai hoặc bị tối ưu bỏ phép tính.
- **Không lưu môi trường và seed:** không thể tái lập kết quả.

## 16. Quy trình benchmark có thể tái lập

Khi cần đo thời gian chạy một thuật toán, hãy thực hiện:

1. Viết rõ câu hỏi benchmark: kernel, end-to-end, throughput hay latency.
2. Xác định chính xác phần nào nằm trong timed region.
3. Tạo workload đại diện và lưu seed/cấu hình.
4. Chuẩn bị bản sao hoặc trạng thái đầu vào mới cho từng lần chạy.
5. Biên dịch và warm-up theo đúng runtime.
6. Dùng đồng hồ đơn điệu độ phân giải cao.
7. Lặp lại đủ số lần và lưu từng quan sát thô.
8. Báo median/mean cùng độ phân tán hoặc percentile phù hợp.
9. Kiểm tra tính đúng đắn ngoài timed region.
10. Ghi môi trường, phiên bản mã, kích thước dữ liệu và các bước đã loại khỏi phép đo.
11. Đo nhiều kích thước để xem xu hướng, không suy ra độ phức tạp chỉ từ một điểm.
12. Nếu cần đánh giá toàn hệ thống, đo thêm end-to-end time thay vì cộng các con số kernel một cách tùy tiện.

## 17. Kết luận

Benchmark chỉ trả lời đúng câu hỏi khi vùng được bấm giờ được xác định rõ. Nếu muốn đo riêng thuật toán, hãy chuẩn bị dữ liệu và trạng thái đầu vào trước, đặt timed region quanh kernel, rồi kiểm tra và xuất kết quả sau khi dừng đồng hồ. Nếu muốn đo toàn bộ ứng dụng, hãy đưa các bước cần thiết vào end-to-end measurement và báo rõ phạm vi.

Để kết quả đáng tin cậy, cần dùng đồng hồ đơn điệu, warm-up phù hợp, lặp nhiều lần, kiểm soát thứ tự chạy, chọn workload đại diện và lưu môi trường thực nghiệm. Thống kê như median, mean, IQR hoặc p95 cần được chọn theo mục tiêu đo. Cuối cùng, so sánh thực nghiệm phải đi cùng kiểm tra đúng đắn và phân tích độ phức tạp; số đo không thay thế chứng minh, nhưng giúp hiểu hằng số, locality và hành vi của triển khai trên phần cứng thật.
