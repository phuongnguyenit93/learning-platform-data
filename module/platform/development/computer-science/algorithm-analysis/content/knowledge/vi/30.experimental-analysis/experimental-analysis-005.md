# Khởi động, biên dịch động và trạng thái bộ nhớ đệm

Thời gian đo được của một chương trình không chỉ phụ thuộc thuật toán và kích thước đầu vào. Lần chạy đầu tiên có thể phải khởi tạo tiến trình, nạp lớp hoặc mô-đun, biên dịch mã, cấp phát bộ nhớ và đọc dữ liệu từ thiết bị lưu trữ. Những lần chạy sau có thể nhanh hơn vì mã đã được biên dịch, dữ liệu đã nằm trong cache và bộ cấp phát đã có vùng nhớ sẵn.

Khi phân tích thực nghiệm, cần xác định đang đo **khởi động lạnh**, **trạng thái ổn định sau warm-up** hay **hiệu năng với dữ liệu lạnh nhưng mã đã nóng**. Nếu trộn các trạng thái này, một con số thời gian có thể không đại diện cho bất kỳ tình huống sử dụng thực tế nào.

## 1. Các trạng thái chạy khác nhau

Một chương trình có thể trải qua nhiều giai đoạn:

1. Khởi chạy tiến trình và nạp runtime.
2. Nạp mô-đun, lớp, thư viện và thực hiện khởi tạo.
3. Chạy mã ban đầu bằng interpreter hoặc mã máy cơ sở.
4. Thu thập thông tin thực thi và biên dịch các đoạn mã nóng.
5. Tái sử dụng mã đã biên dịch, dữ liệu và tài nguyên đã được cache.

Do đó, thời gian của lần gọi đầu tiên thường khác thời gian của một lần gọi trong trạng thái ổn định.

| Trạng thái đo | Nội dung thường được tính | Câu hỏi được trả lời |
|---|---|---|
| Cold start | Khởi tạo tiến trình, runtime, nạp mã, biên dịch lần đầu và xử lý yêu cầu đầu tiên | Một tiến trình mới phản hồi nhanh đến đâu? |
| Warm-up | Các lần chạy dùng để nạp mã, tạo trạng thái và đưa runtime đến chế độ ổn định | Cần chuẩn bị bao lâu trước khi đo steady state? |
| Steady state | Thực thi sau khi mã nóng đã được tối ưu và trạng thái thường dùng đã ổn định | Dịch vụ chạy lâu dài có thông lượng hoặc độ trễ ra sao? |
| Warm code, cold data | Mã đã qua warm-up nhưng dữ liệu đo chưa nằm trong cache gần | Thuật toán xử lý dữ liệu lớn hoặc ít tái sử dụng ra sao? |

Các trạng thái này không thay thế nhau. Một ứng dụng dòng lệnh chạy một lần cần quan tâm cold start; một dịch vụ hoạt động liên tục cần quan tâm steady state và độ trễ ở các phân vị cao.

## 2. Chi phí khởi động

Thời gian khởi động (*startup time*) có thể gồm:

- Tạo tiến trình và khởi tạo runtime.
- Đọc cấu hình, nạp thư viện và mô-đun.
- Nạp lớp hoặc biên dịch bytecode.
- Tạo cấu trúc dữ liệu, kết nối và thread pool.
- Đọc dữ liệu ban đầu hoặc khôi phục trạng thái.
- Thực hiện yêu cầu đầu tiên.

Nếu mục tiêu là đo thời gian phản hồi đầu tiên của một công cụ dòng lệnh, toàn bộ các bước này có thể thuộc phạm vi đo. Nếu mục tiêu là so sánh hai thuật toán sắp xếp trong một tiến trình đã chạy, việc tính cả thời gian khởi động runtime sẽ làm nhiễu phép so sánh.

Một phép đo cần xác định ranh giới:

\[
T_{\mathrm{end-to-end}}
=T_{\mathrm{startup}}+T_{\mathrm{request}}.
\]

Trong một chương trình phục vụ nhiều yêu cầu, chi phí khởi động có thể được phân bổ trên nhiều yêu cầu:

\[
\overline T
=\frac{T_{\mathrm{startup}}+\sum_{i=1}^{m}T_i}{m}.
\]

Khi \(m\) nhỏ, startup có thể chiếm phần lớn thời gian trung bình. Khi \(m\) lớn, chi phí này có thể ít ảnh hưởng đến thông lượng dài hạn, nhưng vẫn ảnh hưởng thời gian phản hồi đầu tiên và thời gian khôi phục sau khi tiến trình khởi động lại.

## 3. Biên dịch động và mã nóng

Một số runtime sử dụng biên dịch động (*Just-in-Time compilation*, JIT). Thay vì biên dịch toàn bộ chương trình thành mã máy tối ưu trước khi chạy, runtime có thể:

1. Bắt đầu thực thi bằng interpreter hoặc mã máy cơ sở.
2. Theo dõi số lần gọi hàm, vòng lặp và kiểu dữ liệu thực tế.
3. Xác định các đoạn mã được thực thi thường xuyên.
4. Biên dịch các đoạn mã nóng thành mã máy nhanh hơn.
5. Thay thế đường thực thi cũ bằng mã đã tối ưu.

Một runtime có thể dùng nhiều tầng (*tiered compilation*): tầng đầu biên dịch nhanh với ít tối ưu, tầng sau dành nhiều thời gian hơn để tạo mã máy tối ưu hơn.

### Vì sao lần chạy đầu tiên có thể chậm?

Lần chạy đầu có thể bao gồm cả công việc biên dịch và thu thập thông tin:

\[
T_{\mathrm{first}}
=T_{\mathrm{execute}}+T_{\mathrm{compile}}+T_{\mathrm{initialize}}.
\]

Sau khi mã đã được biên dịch và runtime đã ổn định, các lần chạy sau có thể gần với:

\[
T_{\mathrm{steady}}\approx T_{\mathrm{optimized\ execute}}.
\]

Đây chỉ là mô hình khái niệm. Một số runtime biên dịch bất đồng bộ, nên chi phí biên dịch có thể xuất hiện trong luồng nền hoặc gây cạnh tranh CPU và bộ nhớ trong lúc đo.

### Warm-up phải đại diện cho workload

Warm-up là các lần chạy trước giai đoạn đo. Mục tiêu là đưa runtime đến trạng thái tương tự khi chương trình hoạt động bình thường:

- Các hàm nóng đã được biên dịch.
- Đường thực thi thường gặp đã được profile.
- Các lớp và mô-đun cần thiết đã được nạp.
- Cấu trúc dữ liệu và bộ cấp phát đã đạt trạng thái ổn định phù hợp.

Warm-up không nên dùng dữ liệu quá khác với workload thật. Nếu chỉ warm-up bằng đầu vào nhỏ hoặc một kiểu dữ liệu duy nhất, runtime có thể tối ưu theo giả định không đại diện cho đầu vào đo.

Một số JIT dùng tối ưu hóa suy đoán (*speculative optimization*) dựa trên kiểu dữ liệu hoặc nhánh thường gặp. Nếu giả định đó không còn đúng, runtime có thể hủy tối ưu (*deoptimization*) và quay lại đường thực thi tổng quát. Vì vậy, warm-up không đại diện có thể làm kết quả đo sai lệch.

## 4. Warm-up không đồng nghĩa với cache đã nóng

Từ “warm” thường được dùng cho nhiều trạng thái khác nhau. Cần phân biệt:

- **Mã đã nóng:** runtime đã biên dịch hoặc tối ưu đoạn mã thường dùng.
- **Dữ liệu đã nóng:** dữ liệu được truy cập gần đây đang nằm trong các tầng cache.
- **Trang đã có trong RAM:** dữ liệu đã được đọc từ thiết bị lưu trữ vào bộ nhớ chính.
- **Cache ứng dụng đã có kết quả:** kết quả truy vấn hoặc đối tượng đã được lưu trong cache do chương trình quản lý.

Một benchmark có thể có mã đã nóng nhưng dữ liệu vẫn lạnh. Ví dụ, vòng lặp đã được JIT biên dịch nhưng mỗi lần đo xử lý một tập dữ liệu mới lớn hơn cache CPU.

Ngược lại, dữ liệu có thể đã nằm trong page cache của hệ điều hành trong khi đoạn mã xử lý chưa được JIT tối ưu.

## 5. Các tầng bộ nhớ đệm ảnh hưởng đến thời gian đo

Với dữ liệu đang được CPU xử lý, đường truy cập bộ nhớ thường đi qua:

1. Thanh ghi CPU.
2. Cache L1.
3. Cache L2.
4. Cache L3 hoặc cache dùng chung.
5. RAM.

Tầng gần CPU thường có độ trễ thấp và dung lượng nhỏ. Dữ liệu được tái sử dụng thường có khả năng nằm trong cache gần hơn. Khi dữ liệu không nằm trong cache, CPU có thể phải chờ lấy dữ liệu từ tầng xa hơn.

Đối với dữ liệu tệp, hệ điều hành còn có **page cache**, một vùng cache nằm trong RAM để giữ các trang tệp đã đọc. Nếu trang cần thiết không có trong page cache, hệ điều hành có thể phải đọc từ SSD hoặc thiết bị lưu trữ khác. Page cache là cơ chế quản lý dữ liệu trong RAM, không phải một tầng phần cứng nằm sau RAM.

Ngoài cache dữ liệu, một số trạng thái khác cũng ảnh hưởng:

- **Instruction cache:** lưu các lệnh máy vừa được thực thi.
- **TLB:** cache ánh xạ địa chỉ ảo sang địa chỉ vật lý.
- **Branch predictor:** dự đoán hướng nhánh dựa trên lịch sử.
- **Application cache:** giữ dữ liệu hoặc kết quả ở cấp chương trình.

Vì vậy, lần chạy thứ hai nhanh hơn lần đầu không nhất thiết do thuật toán thay đổi. Nó có thể chỉ tận dụng dữ liệu và lệnh đã được cache.

## 6. Thiết kế phép đo cold và warm

Không có một trạng thái “lạnh tuyệt đối” đơn giản cho mọi tầng cache. Việc tạo tiến trình mới không đảm bảo cache CPU, TLB hoặc page cache đều rỗng. Vì vậy, cần mô tả chính xác cách tạo trạng thái đo.

### Đo cold start

Nếu mục tiêu là thời gian khởi động:

1. Khởi chạy một tiến trình mới cho mỗi lần đo hoặc mỗi nhóm đo.
2. Bắt đầu đồng hồ tại ranh giới đã xác định, chẳng hạn trước khi tạo tiến trình.
3. Gửi đúng yêu cầu đầu tiên đại diện cho workload.
4. Dừng đồng hồ khi kết quả sẵn sàng ở phía người dùng.
5. Lặp lại nhiều lần và báo cáo phân bố thời gian.

Không nên loại bỏ thời gian JIT hoặc nạp mô-đun nếu người dùng thực tế phải chờ các bước đó.

### Đo steady state

Nếu mục tiêu là hiệu năng sau khi hệ thống đã ổn định:

1. Khởi động tiến trình và nạp dữ liệu đại diện.
2. Chạy một giai đoạn warm-up riêng.
3. Chờ runtime đạt trạng thái thực thi ổn định theo tiêu chí đã chọn.
4. Thực hiện nhiều lần đo trên workload đại diện.
5. Ghi nhận latency, throughput và trạng thái bộ nhớ.

Các vòng warm-up không được tính vào kết quả steady-state, nhưng phải báo cáo số vòng hoặc thời lượng warm-up để người khác có thể tái lập.

### Đo mã nóng với dữ liệu lạnh

Muốn cô lập ảnh hưởng của cache dữ liệu:

1. Warm-up mã bằng workload đại diện.
2. Giữ runtime và mã đã tối ưu.
3. Thay tập dữ liệu đo bằng dữ liệu chưa được truy cập gần đây hoặc có kích thước lớn hơn cache cần khảo sát.
4. Đo riêng thời gian xử lý dữ liệu đó.

Không nên tuyên bố dữ liệu “cold” chỉ vì tạo mảng mới. Bộ cấp phát có thể tái sử dụng vùng nhớ và hệ điều hành có thể giữ trang dữ liệu trong RAM. Hãy mô tả cách tạo dữ liệu và kích thước của nó so với cache hoặc RAM.

## 7. Ví dụ: benchmark một hàm xử lý mảng

Giả sử cần đo hàm tính tổng các phần tử của mảng:

~~~text
def total(values):
    result = 0
    for value in values:
        result += value
    return result
~~~

Đây là mã giả cho một runtime có thể dùng JIT; nếu chạy bằng CPython mặc định, không nên giả định có bước JIT biên dịch hàm này. Nếu đo cùng một mảng nhỏ lặp lại:

- Mã có thể được JIT tối ưu sau các lần chạy đầu.
- Dữ liệu có thể nằm trong cache CPU.
- Trang nhớ có thể đã được ánh xạ và truy cập.
- Bộ cấp phát không cần tạo vùng nhớ mới trong vùng đo.

Kết quả có thể đại diện cho workload lặp lại trên tập dữ liệu nhỏ, nhưng không nhất thiết đại diện cho việc quét một mảng lớn mới ở mỗi yêu cầu.

Có thể thiết kế ba thí nghiệm:

| Thí nghiệm | Mã | Dữ liệu | Mục tiêu |
|---|---|---|---|
| A: lần chạy đầu | Chưa warm-up | Tập dữ liệu đầu tiên | Đo chi phí khởi động và yêu cầu đầu |
| B: steady state | Đã warm-up | Tập dữ liệu được tái sử dụng | Đo thông lượng khi mã và dữ liệu thường nóng |
| C: warm code, cold data | Đã warm-up | Tập dữ liệu mới hoặc lớn hơn cache | Đo chi phí xử lý khi mã nóng nhưng dữ liệu ít được tái sử dụng |

Ba kết quả có thể khác nhau đáng kể mà không có kết quả nào sai. Chúng trả lời ba câu hỏi hiệu năng khác nhau.

## 8. Chọn chỉ số đo phù hợp

Thời gian trung bình không mô tả đầy đủ trạng thái của hệ thống.

### Độ trễ

Độ trễ (*latency*) là thời gian hoàn thành một yêu cầu. Nên báo cáo nhiều phân vị:

- p50: độ trễ trung vị.
- p95: 95% yêu cầu hoàn thành không chậm hơn giá trị này.
- p99 hoặc p99.9: phản ánh phần đuôi chậm của phân bố.

JIT compilation, garbage collection, page fault hoặc cache miss có thể tạo ra một số yêu cầu chậm dù trung vị thấp.

### Thông lượng

Thông lượng (*throughput*) là số yêu cầu hoặc đơn vị công việc hoàn thành trong một đơn vị thời gian. Khi benchmark dịch vụ dài hạn, cần đo thông lượng ở tải ổn định và quan sát độ trễ khi tải tăng.

### Bộ nhớ và hoạt động nền

Nên ghi nhận thêm:

- Bộ nhớ thường trú và đỉnh bộ nhớ.
- Số lần garbage collection và thời gian dừng.
- CPU time của luồng ứng dụng và luồng biên dịch.
- Số page fault hoặc lần đọc thiết bị nếu có thể đo.
- Kích thước heap, code cache và cấu hình runtime.

Những chỉ số này giúp giải thích vì sao thời gian thay đổi giữa các lần chạy.

## 9. Quy trình benchmark có thể tái lập

Một quy trình thực nghiệm nên xác định trước:

1. **Mục tiêu:** cold start, steady state hay warm code/cold data.
2. **Ranh giới thời gian:** có tính khởi động, nạp dữ liệu và cấp phát không?
3. **Dữ liệu:** kích thước, phân bố, khả năng tái sử dụng và mức độ phù hợp với cache.
4. **Runtime:** phiên bản, chế độ JIT, cờ biên dịch, heap và garbage collector.
5. **Warm-up:** số vòng, thời lượng và điều kiện kết thúc.
6. **Đo:** số lần lặp, thứ tự thí nghiệm, đồng hồ và chỉ số báo cáo.
7. **Môi trường:** CPU, RAM, thiết bị lưu trữ, hệ điều hành, nguồn điện và tải nền.
8. **Phân tích:** trung vị, phân vị, độ phân tán và các lần đo bất thường.

Nếu so sánh hai thuật toán, nên dùng cùng dữ liệu, cùng trạng thái warm-up và cùng ranh giới đo. Nếu mỗi thuật toán được đo ở một trạng thái cache khác nhau, kết quả không còn là so sánh công bằng.

## 10. Những nguồn gây sai lệch thường gặp

- **Tính warm-up vào một thuật toán nhưng bỏ khỏi thuật toán kia:** ranh giới đo không nhất quán.
- **Bỏ warm-up dù runtime dùng JIT:** kết quả có thể chủ yếu phản ánh interpreter hoặc mã cơ sở.
- **Warm-up bằng dữ liệu không đại diện:** runtime tối ưu theo kiểu hoặc nhánh không xuất hiện trong workload thật.
- **Cho rằng tiến trình mới đồng nghĩa cache rỗng:** CPU cache, page cache và các tầng lưu trữ có thể vẫn giữ dữ liệu.
- **Dùng cùng dữ liệu nhỏ cho mọi lần đo:** kết quả có thể chỉ phản ánh cache hit và locality tốt.
- **Không tính garbage collection:** một lần dừng GC có thể làm tăng độ trễ đuôi.
- **Đo quá ít lần:** một lần JIT, page fault hoặc tác vụ nền có thể chi phối kết quả.
- **Trộn startup và steady state:** hai đại lượng phục vụ hai mục tiêu triển khai khác nhau.
- **Không ghi cấu hình runtime:** thay đổi JIT, heap hoặc GC có thể làm kết quả không thể so sánh.
- **Để compiler loại bỏ công việc không dùng kết quả:** benchmark có thể đo mã đã bị tối ưu bỏ.
- **Đo cấp phát trong một thí nghiệm nhưng tái sử dụng bộ nhớ ở thí nghiệm khác:** hai phép đo không còn cùng mô hình chi phí.

## 11. Cách báo cáo kết quả

Một báo cáo thực nghiệm có thể trình bày:

| Thuộc tính | Giá trị cần ghi |
|---|---|
| Chế độ đo | Cold start / steady state / warm code, cold data |
| Ranh giới thời gian | Từ thời điểm nào đến thời điểm nào |
| Warm-up | Số vòng hoặc thời lượng |
| Dữ liệu | Kích thước, phân bố và khả năng tái sử dụng |
| Runtime | Phiên bản, JIT, GC, heap |
| Phần cứng | CPU, RAM, thiết bị lưu trữ |
| Chỉ số | p50, p95, p99, throughput, memory |
| Lặp lại | Số lần chạy và cách tổng hợp |

Kết luận nên nói rõ kết quả áp dụng cho trạng thái nào. Ví dụ: “Thuật toán A nhanh hơn B ở steady state với tập dữ liệu nằm trong cache L3” không đồng nghĩa A nhanh hơn B trong cold start hoặc khi xử lý dữ liệu lớn hơn RAM.

## 12. Những lỗi thường gặp

- **Gọi mọi lần chạy sau lần đầu là steady state:** JIT có thể tiếp tục tối ưu hoặc deoptimize sau nhiều lần chạy.
- **Coi warm-up là một con số cố định cho mọi workload:** trạng thái ổn định phụ thuộc dữ liệu và đường thực thi.
- **Nhầm cache CPU với page cache:** chúng ở các tầng khác nhau và có chi phí khác nhau.
- **Dùng thời gian trung bình để mô tả độ trễ đuôi:** p95, p99 và p99.9 có thể phản ánh GC hoặc biên dịch nền.
- **Cố tạo cold cache nhưng không kiểm tra:** tạo mảng mới không bảo đảm dữ liệu chưa nằm trong RAM hoặc cache.
- **Không tách chi phí compile khỏi execute:** benchmark có thể đo cả hai mà không nhận ra.
- **Warm-up quá ít hoặc quá nhiều:** quá ít chưa ổn định; quá nhiều có thể làm heap và cache khác workload thực.
- **Bỏ qua khởi động khi ứng dụng chạy ngắn:** với tác vụ một lần, startup có thể là phần chi phí quan trọng nhất.
- **So sánh benchmark có ranh giới khác nhau:** mọi thuật toán phải được đo trong cùng điều kiện.

Khởi động, JIT và cache là một phần của hành vi thực thi, không phải nhiễu có thể luôn loại bỏ. Khi đo cold start, phải giữ lại chi phí mà người dùng đầu tiên thực sự chịu. Khi đo steady state, cần warm-up bằng workload đại diện và tách rõ thời gian chuẩn bị khỏi thời gian đo. Khi đo dữ liệu lạnh, phải kiểm soát trạng thái dữ liệu riêng với trạng thái mã. Ghi rõ các trạng thái này giúp kết quả thực nghiệm có thể giải thích, so sánh và tái lập.
