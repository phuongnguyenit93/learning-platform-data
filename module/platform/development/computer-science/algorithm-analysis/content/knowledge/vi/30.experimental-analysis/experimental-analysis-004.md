# Đo thời gian chạy thay vì trộn với tạo dữ liệu hoặc xuất kết quả

Một phép đo thời gian chỉ có ý nghĩa khi ta biết đồng hồ bắt đầu và kết thúc ở đâu. Nếu mục tiêu là đo thời gian thực thi lõi thuật toán, việc tạo dữ liệu, đọc tệp, cấp phát cấu trúc ban đầu, in kết quả hoặc ghi báo cáo vào cùng khoảng đo có thể che khuất chi phí thật của thuật toán. Một thuật toán nhanh có thể trông chậm chỉ vì phần xuất kết quả tốn nhiều thời gian; một thuật toán xử lý chậm có thể trông nhanh giả tạo nếu dữ liệu đầu vào đã được chuẩn bị sẵn trong cache trong khi đối thủ phải đọc từ đĩa.

Vì vậy, trước khi viết benchmark, cần xác định câu hỏi thực nghiệm. Ta muốn đo một thao tác lõi trên dữ liệu đã có sẵn, một giai đoạn tiền xử lý, hay toàn bộ hành trình từ lúc nhận yêu cầu đến lúc trả kết quả? Ba câu hỏi này đều hợp lệ, nhưng chúng đo các phạm vi công việc khác nhau và không được gộp nhãn với nhau.

Bài học này tập trung vào ranh giới đo: tách tạo dữ liệu và xuất kết quả khỏi khoảng đo khi chúng không thuộc phần đang nghiên cứu; đồng thời giữ lại các bước đó khi câu hỏi là hiệu năng đầu cuối của hệ thống. Ta sẽ xây dựng quy trình đo có thể lặp lại, chọn đồng hồ phù hợp, xử lý warm-up, đồng bộ tác vụ bất đồng bộ, lặp nhiều lần và báo cáo thống kê.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Phân tích thực nghiệm** và tập trung vào việc đo thời gian chạy thay vì trộn với tạo dữ liệu hoặc xuất kết quả.

Sau bài học, bạn có thể:

- Xác định rõ phần công việc nằm trong và ngoài khoảng đo.
- Phân biệt thời gian lõi thuật toán với thời gian đầu cuối.
- Chuẩn bị dữ liệu trước khi bấm giờ mà vẫn giữ điều kiện đầu vào công bằng.
- Nhận biết khi nào cấp phát, sao chép, tiền xử lý hoặc đọc dữ liệu phải được tính vào kết quả.
- Chọn đồng hồ đơn điệu có độ phân giải phù hợp.
- Xử lý warm-up, cache, JIT, garbage collection và đồng bộ bất đồng bộ.
- Thiết kế benchmark với nhiều lần lặp và thống kê phù hợp.
- Ngăn trình biên dịch loại bỏ công việc hoặc trì hoãn phần tính toán ra ngoài vùng đo.
- Kiểm tra tính đúng đắn bên ngoài khoảng đo.
- Báo cáo rõ dữ liệu, môi trường, phạm vi và giới hạn của phép đo.

## 1. Trước hết, xác định câu hỏi cần đo

Không có một con số thời gian duy nhất đại diện cho mọi khía cạnh của thuật toán. Một chương trình thường có nhiều giai đoạn, và mỗi giai đoạn trả lời một câu hỏi hiệu năng khác nhau.

### 1.1. Thời gian lõi thuật toán

Thời gian lõi (kernel time) là khoảng thời gian dành cho thao tác chính đang được nghiên cứu trên dữ liệu đã sẵn sàng.

Ví dụ:
- Sắp xếp một mảng đã nằm trong bộ nhớ.
- Tìm kiếm một khóa trong cấu trúc dữ liệu đã xây dựng.
- Chạy một vòng lặp tính toán trên ma trận đã cấp phát.
- Thực hiện một bước cập nhật trên trạng thái đã khởi tạo.

Nếu muốn so sánh hai cách sắp xếp, thường cần đo riêng thời gian sắp xếp, không cộng thời gian sinh mảng ngẫu nhiên hoặc in mảng đã sắp xếp.

### 1.2. Thời gian tiền xử lý

Tiền xử lý là công việc chuẩn bị cấu trúc phục vụ thuật toán chính, chẳng hạn:
- Xây dựng chỉ mục.
- Sắp xếp trước dữ liệu.
- Tạo bảng băm.
- Tính prefix sum.
- Chuyển đồ thị sang dạng CSR.
- Nạp mô hình hoặc biên dịch kernel.

Tiền xử lý có thể nằm ngoài khoảng đo lõi nếu câu hỏi chỉ là chi phí truy vấn sau khi cấu trúc đã tồn tại. Nhưng nếu mục tiêu là đánh giá tổng chi phí xây dựng và sử dụng cấu trúc, phải đo riêng tiền xử lý và cộng nó vào tổng.

### 1.3. Thời gian đầu cuối

Thời gian đầu cuối (end-to-end latency) đo từ một điểm bắt đầu có ý nghĩa với người dùng hoặc hệ thống đến khi kết quả sẵn sàng.

Một yêu cầu thực tế có thể bao gồm:
- Nhận và giải mã đầu vào.
- Kiểm tra dữ liệu.
- Tạo hoặc cấp phát trạng thái.
- Tiền xử lý.
- Chạy thuật toán.
- Chuyển đổi kết quả.
- Tuần tự hóa và gửi kết quả.

Nếu người dùng quan tâm thời gian chờ tổng thể, chỉ đo kernel time là chưa đủ. Ngược lại, nếu nghiên cứu độ phức tạp của lõi thuật toán, đưa cả mạng hoặc giao diện vào phép đo sẽ làm sai câu hỏi.

### 1.4. Các phạm vi đo phổ biến

| Phạm vi | Bắt đầu | Kết thúc | Câu hỏi trả lời |
|---|---|---|---|
| Kernel | Dữ liệu đã sẵn sàng | Kết quả lõi đã được tính | Bản thân thuật toán mất bao lâu? |
| Tiền xử lý | Dữ liệu thô đã có | Cấu trúc sẵn sàng | Chi phí chuẩn bị cấu trúc là bao nhiêu? |
| Truy vấn | Cấu trúc đã xây dựng | Kết quả truy vấn | Một thao tác trên cấu trúc mất bao lâu? |
| I/O | Bắt đầu yêu cầu đọc/ghi | Dữ liệu hoàn tất truyền | Chi phí lưu trữ hoặc truyền dữ liệu là bao nhiêu? |
| End-to-end | Nhận yêu cầu | Kết quả được trả sẵn sàng | Người dùng phải chờ bao lâu? |
| Throughput | Bắt đầu xử lý một lô | Lô hoàn tất | Hệ thống xử lý được bao nhiêu đơn vị mỗi giây? |

Không nên so sánh hai con số nếu chúng được đo ở hai phạm vi khác nhau.

## 2. Phân rã tổng thời gian thành các giai đoạn

Một chương trình thử nghiệm có thể được mô tả bằng tổng thời gian:

\[
T_{\text{total}} =
T_{\text{generate}}+
T_{\text{setup}}+
T_{\text{preprocess}}+
T_{\text{core}}+
T_{\text{verify}}+
T_{\text{output}}
\]

Đây là mô hình phân rã khái niệm. Trong hệ thống thực, các giai đoạn có thể chồng lấp hoặc dùng chung cache, I/O và tài nguyên; khi đó không thể luôn cộng các số đo độc lập để tái tạo chính xác thời gian đầu cuối.

### 2.1. Tạo dữ liệu

Tạo dữ liệu có thể bao gồm:
- Sinh số ngẫu nhiên.
- Đọc dữ liệu từ tệp.
- Tạo đồ thị hoặc ma trận.
- Sinh chuỗi yêu cầu.
- Sao chép dữ liệu từ nguồn khác.

Nếu mục tiêu là đo thuật toán trên một đầu vào có sẵn, hãy chuẩn bị dữ liệu trước khoảng đo.

### 2.2. Thiết lập trạng thái

Thiết lập có thể gồm cấp phát mảng, khởi tạo bộ đệm, tạo cấu trúc phụ hoặc đặt lại trạng thái.

Quyết định đưa setup vào hay ra phụ thuộc câu hỏi:
- Nếu ứng dụng thực phải cấp phát cho mỗi yêu cầu, end-to-end nên tính nó.
- Nếu đang so sánh thao tác trên cấu trúc đã tồn tại, có thể đo riêng setup.
- Nếu một thuật toán cần cấu trúc phụ còn thuật toán khác không cần, cần báo cáo cả chi phí xây dựng và chi phí sử dụng để phép so sánh không thiên lệch.

### 2.3. Phần lõi

Đây là vùng cần đo khi câu hỏi tập trung vào thuật toán chính. Ranh giới nên bao gồm toàn bộ thao tác cần thiết để tạo ra kết quả lõi đúng nghĩa.

Ví dụ, khi đo tìm kiếm trong bảng băm đã xây dựng, thao tác hash, dò bucket và xác nhận khóa thuộc phần lõi. Tạo bảng băm từ đầu là tiền xử lý.

### 2.4. Kiểm tra kết quả

Kiểm tra có thể gồm so sánh với lời giải tham chiếu, xác minh thứ tự, kiểm tra checksum hoặc xác nhận ràng buộc.

Nếu chỉ đo thời gian thuật toán, thường đặt kiểm tra ngoài vùng bấm giờ. Tuy nhiên, không được bỏ kiểm tra khỏi quy trình: một thuật toán nhanh nhưng trả kết quả sai không phải là cải thiện hiệu năng.

### 2.5. Xuất kết quả

Xuất kết quả có thể là:
- In ra terminal.
- Ghi tệp.
- Mã hóa JSON.
- Gửi qua mạng.
- Vẽ biểu đồ.
- Ghi log chi tiết.

Những thao tác này thường có chi phí lớn và biến động. Nếu không thuộc câu hỏi đo lõi, hãy thực hiện sau khi dừng đồng hồ.

### 2.6. Không trừ hai phép đo để đoán kernel time nếu có thể đo trực tiếp

Một cách làm kém tin cậy là đo toàn bộ chương trình, đo riêng tạo dữ liệu, rồi lấy hiệu để ước lượng thời gian thuật toán. Sai số đo, cache, cấp phát, hệ điều hành và thứ tự chạy có thể khiến phép trừ không chính xác.

Tốt hơn là đặt đồng hồ trực tiếp quanh vùng cần đo. Nếu phải đo các giai đoạn riêng, hãy chạy trong cùng điều kiện và ghi rõ các giai đoạn có tương tác.

## 3. Xác định ranh giới đo trước khi viết mã

Một benchmark tốt có ranh giới được định nghĩa bằng lời và thể hiện rõ trong mã.

### 3.1. Viết câu mô tả phạm vi

Ví dụ:

> Đo thời gian gọi hàm sắp xếp trên một bản sao mảng đã được tạo sẵn; không tính sinh dữ liệu, sao chép mảng, kiểm tra thứ tự và in kết quả.

Câu này cho biết:
- Dữ liệu đã được chuẩn bị.
- Bản sao đầu vào có được tạo ngoài khoảng đo.
- Hàm nào nằm trong khoảng đo.
- Những thao tác nào nằm ngoài.

Nếu thuật toán sửa đổi đầu vào, cần làm rõ mỗi lần chạy nhận một mảng mới hay tiếp tục dùng mảng đã bị biến đổi.

### 3.2. Đặt đồng hồ sát thao tác cần đo

Mẫu tổng quát:

    input = generate_input(seed)
    state = prepare_state(input)

    start = monotonic_clock()
    result = algorithm(state)
    stop = monotonic_clock()

    verify(result)
    report(stop - start)

Hai lời gọi đồng hồ bao quanh phần lõi. Việc tạo dữ liệu, chuẩn bị và xác minh nằm ngoài.

### 3.3. Không đưa công việc ngoài ý muốn vào giữa hai mốc

Trong vùng đo, tránh:
- In log.
- Cập nhật giao diện.
- Ghi tệp báo cáo.
- Tạo dữ liệu ngẫu nhiên.
- Đọc cấu hình.
- Chờ nhập liệu.
- Cấp phát không cần thiết do harness tạo ra.

Nếu các thao tác đó là một phần thật sự của thuật toán hoặc của dịch vụ đang được đo, phải giữ chúng và ghi rõ phạm vi.

### 3.4. Ranh giới phải nhất quán giữa các phương án

Khi so sánh A và B, hai benchmark cần đo cùng loại công việc. Không nên đo A chỉ ở kernel nhưng đo B từ lúc đọc tệp đến lúc ghi kết quả.

Nếu hai thuật toán có cấu trúc chuẩn bị khác nhau, hãy báo cáo ít nhất:
- Chi phí chuẩn bị.
- Chi phí mỗi lần sử dụng.
- Tổng chi phí theo số lần sử dụng dự kiến.

## 4. Tạo dữ liệu ngoài vùng đo

Đây là một trong những quy tắc quan trọng nhất khi đo lõi thuật toán.

### 4.1. Chuẩn bị trước

Ví dụ, muốn đo tìm kiếm trên mảng:
1. Sinh mảng.
2. Sắp xếp mảng nếu bài toán yêu cầu.
3. Sinh danh sách khóa truy vấn.
4. Bắt đầu đồng hồ.
5. Chạy các truy vấn.
6. Dừng đồng hồ.
7. Kiểm tra kết quả.

Nếu việc sắp xếp là tiền điều kiện của truy vấn, nó không cần nằm trong thời gian truy vấn. Nhưng nếu câu hỏi là “xây dựng và truy vấn một chỉ mục mới tốn bao lâu”, phải đo cả hai giai đoạn.

### 4.2. Dùng seed cố định khi cần tái lập

Một seed cố định giúp tạo lại cùng dữ liệu và so sánh các thuật toán trên cùng input. Ghi seed trong báo cáo.

Tuy nhiên, chỉ dùng một seed có thể tạo ra mẫu dữ liệu quá đặc biệt. Nên thử nhiều seed hoặc nhiều bộ dữ liệu đại diện nếu kết luận cần khái quát.

### 4.3. Không tạo lại dữ liệu trong từng lần đo nếu không thuộc phạm vi

Nếu benchmark tạo mảng ngẫu nhiên bên trong vòng lặp thời gian, chi phí sinh số ngẫu nhiên có thể lớn hơn phần sắp xếp đang đo. Khi đó kết quả chủ yếu phản ánh bộ sinh dữ liệu.

Thay vào đó, tạo trước các input và chọn input tương ứng cho từng lần chạy.

### 4.4. Cẩn thận với thuật toán sửa đổi đầu vào

Sắp xếp, partition, nén tại chỗ hoặc thuật toán xóa phần tử có thể thay đổi dữ liệu. Nếu chạy lặp lại trên cùng một đối tượng:
- Lần đầu nhận dữ liệu chưa xử lý.
- Lần sau nhận dữ liệu đã được sắp xếp hoặc biến đổi.

Kết quả không còn so sánh cùng workload.

Có thể tạo một bản sao mới ngoài vùng đo cho mỗi lần chạy. Nếu sao chép là một phần của ứng dụng thực, hãy đo thêm kịch bản end-to-end có bao gồm sao chép.

### 4.5. Giữ dữ liệu đủ lớn và đủ đa dạng

Dữ liệu quá nhỏ có thể nằm hoàn toàn trong cache và thời gian bị chi phối bởi overhead của đồng hồ hoặc lời gọi hàm. Dữ liệu quá đơn điệu có thể kích hoạt trường hợp tốt bất thường.

Nên có:
- Kích thước nhỏ, vừa và lớn.
- Dữ liệu ngẫu nhiên.
- Dữ liệu đã có cấu trúc như tăng dần hoặc giảm dần.
- Trường hợp trùng lặp nhiều.
- Trường hợp biên phù hợp với bài toán.

## 5. Tách xuất kết quả khỏi thời gian lõi

Xuất kết quả thường có chi phí không ổn định do bộ đệm, terminal, hệ thống tệp, mạng và định dạng.

### 5.1. In trong vòng lặp đo làm sai kết quả

Ví dụ không nên dùng khi đo thuật toán sắp xếp:

    start = clock()
    sort(A)
    print(A)
    stop = clock()

Thời gian đo bao gồm cả định dạng và in mọi phần tử. Với mảng lớn, xuất kết quả có thể chiếm phần lớn tổng thời gian.

### 5.2. Dừng đồng hồ trước khi xuất

Mẫu phù hợp:

    start = monotonic_clock()
    sort(A)
    stop = monotonic_clock()

    verify_sorted(A)
    print_summary(stop - start)

Chỉ in một dòng tóm tắt sau khi đo, không in toàn bộ dữ liệu.

### 5.3. Không loại bỏ công việc bằng cách bỏ qua kết quả

Một số trình biên dịch có thể loại bỏ tính toán nếu kết quả không được sử dụng và không có tác dụng quan sát được. Khi đó benchmark có thể đo một chương trình đã bị tối ưu bỏ phần lõi.

Hãy dùng kết quả sau vùng đo:
- Tính checksum.
- Kiểm tra một phần tử hoặc một thuộc tính có ý nghĩa.
- Ghi kết quả vào một biến quan sát được.
- Dùng cơ chế benchmark của ngôn ngữ có chống dead-code elimination.

Việc tiêu thụ kết quả nên nằm ngoài vùng đo nếu nó không thuộc thao tác lõi, nhưng phải đủ để bảo đảm kết quả tính toán thực sự cần thiết.

### 5.4. Không đưa checksum lớn vào vùng đo nếu không cần

Tính checksum trên toàn bộ đầu ra có thể là O(N) và làm thay đổi phép đo. Nếu mục tiêu là kernel time, tính checksum sau khi dừng đồng hồ. Nếu checksum là một phần của công việc ứng dụng thực tế, đo nó như một giai đoạn riêng hoặc trong phép đo end-to-end.

## 6. Chọn đồng hồ phù hợp

### 6.1. Đồng hồ đơn điệu

Dùng đồng hồ đơn điệu (monotonic clock) để đo khoảng thời gian. Đồng hồ này không lùi lại do đồng bộ thời gian hệ thống hoặc thay đổi giờ dân dụng.

Không nên dùng đồng hồ lịch (wall-clock time dạng ngày giờ) để đo duration nếu API có thể bị điều chỉnh.

### 6.2. Độ phân giải

Đồng hồ cần độ phân giải đủ nhỏ so với thao tác đang đo. Nếu một thao tác chỉ mất vài microsecond mà đồng hồ chỉ phân biệt được mili giây, phép đo đơn lẻ không đáng tin.

Giải pháp:
- Đo một lô nhiều thao tác liên tiếp.
- Tăng số lần lặp trong một khoảng đo.
- Chia tổng thời gian cho số thao tác.
- Dùng API đồng hồ độ phân giải cao và đơn điệu.

### 6.3. Chi phí gọi đồng hồ

Lời gọi đồng hồ cũng tốn thời gian. Với thao tác rất nhỏ, chi phí hai lần đọc đồng hồ có thể chiếm tỷ lệ đáng kể.

Đo lô giúp giảm ảnh hưởng tương đối:

\[
t_{\text{per-op}}=
\frac{t_{\text{batch}}}{k}
\]

với k là số thao tác trong lô. Cần chọn k đủ lớn nhưng không làm thay đổi workload hoặc tạo hiệu ứng cache không giống mục tiêu thực tế.

### 6.4. Wall time và CPU time

- **Wall-clock time:** thời gian thực trôi qua từ bắt đầu đến kết thúc.
- **CPU time:** tổng thời gian CPU thực sự chạy cho tiến trình hoặc luồng.

Một tác vụ chờ I/O có thể có wall time lớn nhưng CPU time nhỏ. Một chương trình song song có tổng CPU time lớn hơn wall time vì nhiều lõi làm việc đồng thời.

Nếu câu hỏi là thời gian người dùng chờ, đo wall time. Nếu câu hỏi là lượng CPU tiêu thụ, đo CPU time. Không thay thế hai đại lượng cho nhau.

### 6.5. Đo tác vụ bất đồng bộ

Nếu hàm chỉ khởi chạy tác vụ lên GPU, thread pool hoặc hệ thống I/O rồi trả về ngay, đo thời gian từ lúc gọi đến lúc trả về chỉ phản ánh thời gian gửi yêu cầu.

Để đo hoàn thành:
1. Bắt đầu đồng hồ.
2. Gửi tác vụ.
3. Chờ completion event hoặc đồng bộ đúng API.
4. Dừng đồng hồ.

Nếu muốn đo latency của bước enqueue riêng, hãy đo nó như một đại lượng khác. Với GPU, cần dùng event hoặc cơ chế đồng bộ phù hợp với runtime; đồng bộ toàn thiết bị có thể làm thay đổi hành vi nếu không giống workload thật.

## 7. Warm-up và trạng thái hệ thống

Lần chạy đầu tiên thường khác các lần sau. Sự khác biệt có thể đến từ JIT, cache, cấp phát trang, nạp thư viện, bộ dự đoán nhánh và tần số CPU.

### 7.1. Warm-up

Warm-up là chạy thử trước khi ghi số đo chính thức để hệ thống đạt trạng thái ổn định hơn.

Warm-up có thể làm:
- JIT biên dịch mã nóng.
- Nạp thư viện và trang mã.
- Khởi tạo runtime.
- Làm nóng cache.
- Khởi tạo pool luồng.
- Kích hoạt đường thực thi thường dùng.

Không tính các lượt warm-up vào kết quả chính nếu mục tiêu là steady-state performance.

### 7.2. Cold-start và steady-state là hai câu hỏi khác nhau

- **Cold-start:** đo chi phí lần đầu, bao gồm khởi tạo runtime hoặc nạp dữ liệu nếu đó là điều người dùng gặp.
- **Steady-state:** đo hoạt động sau khi hệ thống đã khởi tạo và ổn định.

Một dịch vụ serverless có thể rất nhạy với cold-start; một vòng lặp xử lý liên tục có thể quan tâm steady-state. Hãy đo đúng kịch bản cần đánh giá.

### 7.3. Cache nóng và cache lạnh

Dữ liệu được truy cập nhiều lần có thể nằm trong CPU cache hoặc page cache của hệ điều hành. Lần chạy sau vì vậy nhanh hơn.

Nếu muốn đo warm-cache, tái sử dụng dữ liệu theo cách có chủ đích. Nếu muốn đo cold-cache, cần có quy trình làm lạnh cache được kiểm soát và được phép trên môi trường đo. Không nên tuyên bố cold-cache chỉ vì đây là lần đầu benchmark gọi hàm; hệ điều hành vẫn có thể đã cache dữ liệu.

### 7.4. Garbage collection

Trong runtime có garbage collector, thời điểm thu gom rác có thể tạo độ trễ đột biến. Cần:
- Ghi nhận thời điểm GC.
- Tránh tạo rác không cần thiết trong kernel nếu đó không phải đối tượng nghiên cứu.
- Nếu cấp phát là một phần của workload thật, giữ nó trong benchmark end-to-end.
- Chạy đủ lần để quan sát ảnh hưởng, không âm thầm loại bỏ các lần chậm.

### 7.5. Tần số CPU và nhiệt độ

CPU có thể thay đổi tần số theo tải, giới hạn năng lượng và nhiệt độ. Máy vừa chạy tác vụ nặng có thể giảm xung vì nhiệt.

Ghi cấu hình nguồn, CPU, nhiệt độ hoặc trạng thái throttling nếu có thể. Tránh so sánh hai thuật toán trong những điều kiện phần cứng khác biệt đáng kể.

## 8. Mẫu benchmark tách biệt các giai đoạn

Một harness nên thể hiện rõ thứ tự tạo dữ liệu, chuẩn bị, đo, kiểm tra và xuất.

### 8.1. Pseudocode cơ bản

    inputs = make_test_inputs(seed, sizes)
    warm_up(inputs)

    measurements = []

    for input in inputs:
        state = prepare_for_one_run(input)

        start = monotonic_clock()
        result = algorithm(state)
        stop = monotonic_clock()

        measurements.append(stop - start)
        verify(result, input)

    print_summary(measurements)

Trong mẫu này:
- make_test_inputs nằm ngoài vùng đo.
- warm_up không được ghi vào mẫu chính thức.
- prepare_for_one_run nằm ngoài vùng đo.
- algorithm nằm trong vùng đo.
- verify và print_summary nằm ngoài vùng đo.

Nếu prepare_for_one_run là một phần bắt buộc của mỗi yêu cầu thực tế, cần đo thêm một kịch bản bao gồm nó.

### 8.2. C++ với steady_clock

Ví dụ minh họa dùng đồng hồ đơn điệu của thư viện chuẩn:

    #include <chrono>
    #include <iostream>
    #include <vector>

    using Clock = std::chrono::steady_clock;

    auto input = make_input(seed);
    auto state = prepare(input);

    auto begin = Clock::now();
    auto result = algorithm(state);
    auto end = Clock::now();

    auto elapsed =
        std::chrono::duration<double, std::milli>(end - begin).count();

    verify(result, input);
    std::cout << "kernel_ms=" << elapsed << '\n';

Đoạn mã chỉ minh họa ranh giới. Trong benchmark nghiêm túc, cần lặp nhiều lần, chuẩn bị trạng thái mới nếu thuật toán sửa đổi input, và tiêu thụ kết quả để trình biên dịch không loại bỏ tính toán.

### 8.3. Đo nhiều lần

    for repetition in 1..R:
        state = prepare_fresh_state(input)

        start = monotonic_clock()
        result = algorithm(state)
        stop = monotonic_clock()

        samples.append(stop - start)
        verify(result, input)

    summarize(samples)

Nếu mỗi lần chạy sửa đổi state, phải tạo lại state bên ngoài vùng đo. Nếu thuật toán chỉ đọc state, có thể tái sử dụng, nhưng cần xác định rõ mục tiêu cache nóng hay lạnh.

### 8.4. Đo theo lô cho thao tác nhỏ

    state = prepare_state(input)
    start = monotonic_clock()

    for i in 1..K:
        consume(algorithm(state, query[i]))

    stop = monotonic_clock()

    average = (stop - start) / K

consume ở đây là cơ chế bảo đảm kết quả được sử dụng. Nếu việc tiêu thụ kết quả có chi phí đáng kể, cần đặt nó ngoài vùng đo hoặc dùng một sink rất nhỏ và ghi rõ. Không nên để trình biên dịch xóa toàn bộ lời gọi.

## 9. Lặp lại và thống kê

Một lần đo không đủ để mô tả hiệu năng. Hệ điều hành, scheduler, cache, GC và các tiến trình khác làm thời gian dao động.

### 9.1. Số lần lặp

Chạy nhiều lần trên cùng cấu hình và cùng loại dữ liệu. Số lần lặp phụ thuộc độ biến động và chi phí mỗi lần chạy; quan trọng là phải đủ để quan sát phân bố, không chọn một con số chỉ vì tiện.

Có thể dùng một số lượt warm-up rồi thu thập R mẫu chính thức. Ghi R trong báo cáo.

### 9.2. Trung vị

Trung vị là giá trị ở giữa khi sắp xếp các mẫu. Nó ít nhạy với một vài lần chạy chậm bất thường hơn trung bình số học.

Với benchmark có nhiễu do hệ điều hành, trung vị thường là thống kê hữu ích để báo cáo thời gian điển hình.

### 9.3. Trung bình và độ lệch chuẩn

Trung bình:

\[
\bar t=\frac{1}{R}\sum_{i=1}^{R}t_i
\]

Độ lệch chuẩn mô tả mức phân tán quanh trung bình. Hai thuật toán có trung bình tương tự nhưng độ biến động khác nhau có thể tạo trải nghiệm vận hành khác nhau.

Nếu phân bố có đuôi dài, trung bình có thể bị kéo lên bởi vài lần rất chậm. Khi đó hãy báo cáo thêm trung vị và phân vị.

### 9.4. Phân vị

P90 là giá trị mà khoảng 90% mẫu không vượt quá; P99 tương tự ở mức 99%.

Phân vị hữu ích khi quan tâm latency tail của dịch vụ. Với benchmark ngắn có ít mẫu, P99 không ổn định; cần đủ số quan sát và nêu số mẫu.

### 9.5. Khoảng tin cậy

Nếu cần ước lượng độ bất định của trung bình hoặc trung vị, có thể dùng khoảng tin cậy phù hợp với phân bố và thiết kế lấy mẫu. Không nên mặc định công thức chuẩn khi dữ liệu lệch mạnh hoặc mẫu quá ít.

Báo cáo khoảng tin cậy giúp phân biệt khác biệt có khả năng là thật với dao động do phép đo.

### 9.6. Không xóa outlier tùy tiện

Một mẫu chậm có thể do tiến trình khác, GC, page fault hoặc throttling. Trước khi loại, hãy tìm nguyên nhân và định nghĩa quy tắc loại mẫu trước khi xem kết quả.

Nếu mục tiêu là latency thực tế, các lần chậm có thể là một phần quan trọng của phân bố và không nên loại bỏ.

## 10. Thứ tự chạy và tính công bằng

Đo A nhiều lần rồi mới đo B có thể tạo thiên lệch do nhiệt độ, cache hoặc tải hệ thống thay đổi theo thời gian.

### 10.1. Xen kẽ thứ tự

Có thể chạy theo thứ tự A, B, B, A hoặc xáo trộn có seed để giảm ảnh hưởng của xu hướng thời gian. Cả A và B cần nhận cùng input hoặc các bản sao tương đương.

### 10.2. Cùng dữ liệu, cùng điều kiện

Đảm bảo:
- Cùng kích thước và phân bố đầu vào.
- Cùng seed hoặc cùng bộ dữ liệu.
- Cùng trạng thái cache theo kịch bản.
- Cùng số luồng và affinity.
- Cùng compiler, runtime và mức tối ưu.
- Cùng quy tắc tính thời gian.

Nếu thuật toán cần input đã sắp xếp còn thuật toán khác nhận input bất kỳ, phải mô tả sự khác nhau và đo cả chi phí chuyển đổi khi phù hợp.

### 10.3. Tránh can thiệp lẫn nhau

Hai benchmark chạy song song trên cùng CPU hoặc thiết bị có thể tranh tài nguyên và làm sai số. Chạy tuần tự trong môi trường ổn định hoặc cô lập tài nguyên khi có thể.

### 10.4. Ghi lại cấu hình

Tối thiểu ghi:
- CPU và số lõi/luồng.
- RAM và hệ điều hành.
- Ngôn ngữ, compiler/runtime và phiên bản.
- Cờ tối ưu.
- Số worker.
- Kích thước input.
- Seed và cách sinh dữ liệu.
- Trạng thái warm-up/cache.
- Phạm vi thời gian được đo.

## 11. Kích thước đầu vào và phân bố dữ liệu

Phân tích thực nghiệm cần kiểm tra xu hướng theo n, không chỉ một kích thước.

### 11.1. Dùng nhiều kích thước

Chọn các kích thước tăng theo cấp số nhân hoặc theo một dãy phù hợp để quan sát tốc độ tăng trưởng. Ví dụ:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,8\cdot10^3,\ldots\}
\]

Không phải mọi thuật toán đều chịu được dãy kích thước lớn; chọn miền phù hợp với tài nguyên.

### 11.2. Đo nhiều cấu trúc đầu vào

Với thuật toán sắp xếp, có thể thử:
- Mảng ngẫu nhiên.
- Mảng tăng dần.
- Mảng giảm dần.
- Nhiều giá trị trùng.
- Dữ liệu gần có thứ tự.

Với thuật toán đồ thị:
- Đồ thị thưa.
- Đồ thị dày.
- Phân bố bậc đều.
- Một số đỉnh có bậc rất lớn.
- Các thành phần liên thông khác nhau.

Một kết luận chỉ đúng trên một phân bố cần được ghi rõ như vậy.

### 11.3. Best, average và worst case

Benchmark ngẫu nhiên thường phản ánh một phân phối dữ liệu cụ thể, không tự động là average-case theo phân tích toán học.

Cần phân biệt:
- Best-case: cấu trúc đầu vào thuận lợi nhất.
- Worst-case: đầu vào bất lợi nhất trong miền.
- Average-case: kỳ vọng theo một phân phối được định nghĩa.
- Typical workload: tập dữ liệu thực tế quan sát được.

Nếu không nêu phân phối, từ “trung bình” dễ gây hiểu lầm.

### 11.4. Tỷ lệ tăng thời gian

Có thể so sánh thời gian khi kích thước tăng gấp đôi:

\[
R(n)=\frac{T(2n)}{T(n)}
\]

Một số xu hướng lý tưởng:
- Tuyến tính: gần 2.
- \(n\log n\): hơi lớn hơn 2.
- Bậc hai: gần 4.
- Bậc ba: gần 8.

Đây chỉ là dấu hiệu thực nghiệm. Kích thước cache, overhead cố định, phân bổ bộ nhớ và giới hạn phần cứng có thể làm tỷ lệ khác xa ở miền n nhỏ.

## 12. Đo thao tác có trạng thái và dữ liệu bị biến đổi

Nhiều thuật toán không thể chạy lặp lại trên cùng một trạng thái mà vẫn nhận cùng workload.

### 12.1. Sắp xếp tại chỗ

Mỗi lần chạy cần một bản sao mảng chưa sắp xếp. Tạo bản sao ngoài vùng đo nếu mục tiêu là kernel sort time.

Nếu muốn đo chi phí thực tế của một yêu cầu phải nhận dữ liệu và sao chép trước khi sắp xếp, hãy đo riêng end-to-end bao gồm sao chép.

### 12.2. Cấu trúc bị cập nhật

Một phép chèn vào cây, xóa khỏi bảng băm hoặc cập nhật đồ thị làm thay đổi trạng thái. Cần tạo trạng thái ban đầu giống nhau cho mỗi mẫu, hoặc xây dựng một chuỗi thao tác cố định được phát lại trên bản sao.

### 12.3. Thuật toán có cache nội bộ

Nếu thuật toán tự xây cache hoặc chỉ mục trong lần đầu, lần sau có thể đo đường nhanh đã được khởi tạo. Đây có thể là hành vi đúng với steady-state, nhưng không đại diện cold-start.

Ghi rõ cache nội bộ có được giữ giữa các lần chạy hay không.

### 12.4. Đặt lại trạng thái ngoài vùng đo

Nếu mục tiêu là đo cập nhật lõi, hãy tạo lại trạng thái trước khi bắt đầu đồng hồ. Nhưng nếu việc reset là một phần của giao dịch thực tế, hãy đo nó trong một phép đo riêng hoặc end-to-end.

## 13. Đo thuật toán song song

Với chương trình song song, ranh giới đo cần bao gồm thời gian chờ hoàn tất công việc, không chỉ thời gian khởi chạy worker.

### 13.1. Wall time của toàn bộ vùng song song

Bắt đầu đồng hồ trước khi phát công việc và dừng sau khi mọi worker hoàn tất. Nếu chỉ đo thời gian thread chính gửi task, ta chưa đo thời gian thuật toán hoàn thành.

### 13.2. Đồng bộ

Dùng barrier, join, future completion hoặc cơ chế tương ứng để chắc chắn kết quả đã sẵn sàng trước khi dừng đồng hồ.

Không chờ nếu API đã đồng bộ và bảo đảm kết quả hoàn tất khi trả về; nhưng phải hiểu rõ hợp đồng của API.

### 13.3. Warm-up thread pool

Lần đầu tạo worker có thể tốn chi phí đáng kể. Nếu đo steady-state, khởi tạo pool trước và warm-up. Nếu ứng dụng thực tạo pool cho mỗi yêu cầu, chi phí đó thuộc end-to-end.

### 13.4. Throughput và latency

- Latency: thời gian một tác vụ hoặc một yêu cầu hoàn tất.
- Throughput: số tác vụ hoàn tất trên một đơn vị thời gian.

Một hệ thống có thể tăng throughput bằng xử lý theo lô nhưng làm latency của từng yêu cầu tăng. Phải chọn đại lượng phù hợp với mục tiêu.

### 13.5. Speedup

Với cùng workload và cùng ranh giới đo:

\[
Speedup(P)=\frac{T_1}{T_P}
\]

Nếu T1 đo kernel còn TP bao gồm khởi tạo pool, speedup không có ý nghĩa. Phạm vi đo phải giống nhau.

## 14. Đọc tệp, I/O và phép đo lõi

Tạo dữ liệu và đọc dữ liệu từ tệp là hai hoạt động khác nhau. Nếu thuật toán được nghiên cứu trên dữ liệu đã nằm trong RAM, đọc tệp không thuộc kernel time. Nếu thuật toán là xử lý dữ liệu ngoài bộ nhớ, các lần đọc/ghi là một phần cốt lõi và phải được đo.

### 14.1. Tách thời gian đọc

Có thể đo:
- Mở tệp.
- Đọc bytes.
- Giải mã bản ghi.
- Chuyển dữ liệu vào cấu trúc.
- Xử lý thuật toán.
- Ghi kết quả.

Nếu câu hỏi là tốc độ thuật toán trên dữ liệu trong RAM, chuẩn bị dữ liệu trước. Nếu câu hỏi là hiệu năng pipeline dữ liệu, đo từng giai đoạn và tổng end-to-end.

### 14.2. Cache của hệ điều hành

Lần đọc đầu có thể truy cập thiết bị; lần sau có thể được phục vụ từ page cache. Vì vậy cùng một lệnh đọc có thể có thời gian rất khác.

Ghi rõ benchmark đang đo:
- Cold storage path.
- Warm page cache.
- Một trạng thái vận hành hỗn hợp.

### 14.3. Buffering

Nếu runtime hoặc thư viện dùng buffer, một lần gọi write không nhất thiết đồng nghĩa dữ liệu đã được ghi xuống thiết bị. Khi đo ghi bền vững, có thể cần flush hoặc đồng bộ theo yêu cầu lưu trữ. Khi đo thời gian tạo chuỗi trong RAM, không cần tính flush đĩa.

### 14.4. Không dùng phép đo kernel để tuyên bố tốc độ I/O

Nếu dữ liệu được nạp trước vào RAM, kết quả không mô tả tốc độ đọc từ SSD. Cần đặt tên đúng cho benchmark và không khái quát vượt phạm vi đã đo.

## 15. Độ chính xác và độ tin cậy của phép đo

Một đồng hồ tốt không đủ nếu thiết kế thử nghiệm tạo ra sai lệch.

### 15.1. Overhead cố định

Với thao tác rất nhanh, chi phí gọi hàm, tạo đối tượng đo, đồng hồ và vòng lặp harness có thể đáng kể. Có thể đo lô nhiều thao tác, nhưng cần bảo đảm mỗi thao tác vẫn tương đương với workload thật.

### 15.2. Đo harness riêng

Có thể chạy một benchmark rỗng để ước lượng overhead của vòng lặp và đồng hồ. Tuy nhiên, không nên trừ overhead một cách máy móc nếu hai trường hợp có hành vi cache hoặc tối ưu khác nhau.

Tốt hơn là giảm overhead tương đối bằng lô đủ lớn và báo cáo giới hạn độ phân giải.

### 15.3. Sai số và độ biến động

Một kết quả nên đi kèm số lần lặp và thống kê. Nếu hai thuật toán có trung vị khác nhau 1% nhưng độ dao động là 8%, dữ liệu chưa đủ để kết luận có khác biệt ổn định.

### 15.4. Đơn vị

Ghi đơn vị rõ ràng:
- ns: nanosecond.
- µs: microsecond.
- ms: millisecond.
- s: second.

Không trộn số đo microsecond và millisecond trong cùng bảng mà không quy đổi.

### 15.5. Làm tròn

Giữ độ chính xác nội bộ đủ lớn; chỉ làm tròn khi trình bày. Không nên báo cáo nhiều chữ số hơn độ tin cậy của thiết bị và quy trình đo.

## 16. Ví dụ tổng hợp: so sánh hai thuật toán sắp xếp

Giả sử cần so sánh hai thuật toán A và B trên cùng mảng kích thước n.

### 16.1. Thiết kế sai

    start = clock()
    A = generate_random_array(n)
    sort_A(A)
    print(A)
    time_A = clock() - start

    start = clock()
    B = generate_random_array(n)
    sort_B(B)
    print(B)
    time_B = clock() - start

Thiết kế này có nhiều vấn đề:
- Hai thuật toán nhận hai mảng khác nhau.
- Thời gian sinh dữ liệu được tính vào.
- Thời gian in toàn bộ mảng được tính vào.
- Thứ tự chạy có thể tạo thiên lệch.
- Không có warm-up hoặc lặp đủ lần.

### 16.2. Thiết kế phù hợp cho kernel time

    base = generate_random_array(n, seed)
    inputs_A = make_fresh_copies(base, repetitions)
    inputs_B = make_fresh_copies(base, repetitions)

    warm_up(A, base)
    warm_up(B, base)

    for repetition in randomized_order:
        input = fresh_input_for_this_algorithm(repetition)

        start = monotonic_clock()
        result = selected_sort(input)
        stop = monotonic_clock()

        sample[selected_algorithm].append(stop - start)
        verify_sorted(result)

Sau đó tính trung vị, phân vị và độ phân tán. Việc tạo bản sao và kiểm tra nằm ngoài vùng đo.

### 16.3. Đo end-to-end bổ sung

Nếu ứng dụng thực nhận một mảng mới rồi sắp xếp và ghi kết quả, chạy một benchmark khác bao gồm:
- Nhận hoặc tạo input theo cách thực tế.
- Cấp phát/copy nếu hệ thống thực cần.
- Sắp xếp.
- Mã hóa hoặc ghi kết quả.

Báo cáo riêng hai nhóm:
- Kernel time.
- End-to-end time.

Không chọn một nhóm rồi gắn nhãn cho nhóm còn lại.

### 16.4. Bảng kết quả mẫu

| n | Thuật toán | Số mẫu | Trung vị kernel | P90 | End-to-end |
|---:|---|---:|---:|---:|---:|
| 10.000 | A | R | đo | đo | đo riêng |
| 10.000 | B | R | đo | đo | đo riêng |
| 100.000 | A | R | đo | đo | đo riêng |
| 100.000 | B | R | đo | đo | đo riêng |

Không điền số giả định vào bảng. Các ô “đo” phải được thay bằng kết quả thực nghiệm và đơn vị tương ứng.

## 17. Những lỗi thường gặp

### 17.1. Sinh dữ liệu trong vùng đo

Khi bộ sinh dữ liệu tốn thời gian, benchmark phản ánh cả bộ sinh thay vì thuật toán. Hãy chuẩn bị input trước nếu câu hỏi chỉ là kernel time.

### 17.2. In kết quả trước khi dừng đồng hồ

Terminal và định dạng văn bản có thể chậm hơn nhiều so với tính toán. Dừng đồng hồ trước khi in tóm tắt.

### 17.3. Đo một lần duy nhất

Một lần chạy có thể gặp scheduler, page fault, GC hoặc tác vụ nền. Lặp nhiều lần và báo cáo phân bố.

### 17.4. Dùng đồng hồ lịch

Thay đổi giờ hệ thống có thể làm khoảng thời gian sai. Dùng đồng hồ đơn điệu để đo duration.

### 17.5. Không warm-up nhưng gọi kết quả là steady-state

Lần đầu có thể gồm JIT, nạp thư viện hoặc tạo worker. Hãy warm-up hoặc gọi rõ đó là cold-start.

### 17.6. Tái sử dụng input đã bị biến đổi

Lần chạy sau có thể nhận dữ liệu đã sắp xếp, đã nén hoặc đã cập nhật. Chuẩn bị trạng thái mới cho mỗi mẫu nếu cần.

### 17.7. Đo enqueue thay vì completion

Tác vụ bất đồng bộ có thể chưa chạy xong khi hàm khởi chạy trả về. Phải chờ completion nếu đo thời gian hoàn thành.

### 17.8. Trình biên dịch loại bỏ phép tính

Nếu kết quả không được sử dụng, benchmark có thể không còn đo công việc dự định. Hãy tiêu thụ kết quả sau vùng đo hoặc dùng công cụ benchmark phù hợp.

### 17.9. So sánh phạm vi không giống nhau

A chỉ đo thuật toán, B đo cả tạo dữ liệu và xuất kết quả. Tỉ lệ thời gian thu được không phải so sánh công bằng.

### 17.10. Loại bỏ mẫu chậm mà không giải thích

Mẫu chậm có thể là biểu hiện thật của tail latency. Chỉ loại khi có quy tắc định trước và nguyên nhân được xác định; luôn ghi số mẫu bị loại.

### 17.11. Chỉ đo một kích thước

Một điểm dữ liệu không cho biết xu hướng tăng trưởng. Đo nhiều n và nhiều dạng đầu vào.

### 17.12. Gọi benchmark warm-cache là đo thiết bị

Dữ liệu có thể đã ở page cache. Nếu mục tiêu là đo storage, phải thiết kế kịch bản I/O riêng và ghi trạng thái cache.

## 18. Quy trình thực hành

Trước khi chạy benchmark, hãy hoàn thành các bước sau:

1. **Viết câu hỏi đo.** Kernel, tiền xử lý, truy vấn, I/O hay end-to-end?
2. **Xác định điểm bắt đầu và kết thúc.** Nêu thao tác đầu tiên và cuối cùng nằm trong khoảng đo.
3. **Phân rã các giai đoạn.** Tạo dữ liệu, setup, preprocessing, core, verify và output.
4. **Quyết định giai đoạn nào thuộc mục tiêu.** Nếu loại một giai đoạn, ghi rõ lý do.
5. **Chuẩn bị input.** Dùng cùng dữ liệu, seed và phân bố khi so sánh.
6. **Đặt lại trạng thái.** Tạo bản sao hoặc trạng thái mới ngoài vùng đo nếu thuật toán sửa đổi dữ liệu.
7. **Chọn đồng hồ.** Ưu tiên clock đơn điệu và độ phân giải đủ cao.
8. **Warm-up có chủ đích.** Phân biệt cold-start và steady-state.
9. **Đồng bộ.** Chờ task, GPU hoặc I/O hoàn tất khi mục tiêu là completion time.
10. **Chạy nhiều mẫu.** Ghi số lần lặp và thứ tự chạy.
11. **Kiểm tra kết quả ngoài vùng đo.** Xác nhận tính đúng đắn sau mỗi mẫu hoặc theo quy tắc đã nêu.
12. **Tổng hợp thống kê.** Trung vị, trung bình, phân vị, độ phân tán và khoảng tin cậy phù hợp.
13. **Đo end-to-end riêng nếu cần.** Không dùng kernel time thay cho trải nghiệm người dùng.
14. **Ghi môi trường.** Phần cứng, phần mềm, compiler, runtime, số luồng, seed và trạng thái cache.
15. **Công bố giới hạn.** Nêu điều gì chưa được đo và kết luận chỉ áp dụng trong phạm vi nào.

## 19. Mẫu báo cáo benchmark

Một báo cáo có thể dùng cấu trúc sau.

### 19.1. Mục tiêu

Nêu rõ câu hỏi: so sánh thời gian lõi của hai thuật toán trên dữ liệu đã nằm trong RAM, hay đo thời gian toàn bộ pipeline.

### 19.2. Phạm vi thời gian

Ghi:
- Bắt đầu ngay trước thao tác nào.
- Kết thúc sau thao tác nào.
- Các bước bị loại khỏi khoảng đo.
- Các bước được đo riêng.
- Có chờ hoàn thành bất đồng bộ hay không.

### 19.3. Dữ liệu

Ghi:
- Kích thước n.
- Kiểu dữ liệu và cấu trúc.
- Cách sinh hoặc nguồn dữ liệu.
- Seed.
- Phân bố và các trường hợp đặc biệt.
- Cách làm mới trạng thái giữa các lần chạy.

### 19.4. Môi trường

Ghi:
- CPU, RAM và hệ điều hành.
- Compiler hoặc runtime.
- Phiên bản và cờ tối ưu.
- Số worker và chính sách affinity.
- Trạng thái cache và warm-up.
- Các tiến trình cạnh tranh tài nguyên nếu biết.

### 19.5. Phương pháp

Ghi:
- Loại đồng hồ.
- Số lượt warm-up.
- Số mẫu chính thức.
- Cách xáo trộn thứ tự.
- Thống kê được báo cáo.
- Quy tắc xử lý mẫu bất thường.

### 19.6. Kết quả và diễn giải

Báo cáo đơn vị, trung vị hoặc thống kê đã chọn, phân vị và độ biến động. Nêu rõ khác biệt quan sát được có lớn hơn nhiễu đo hay không.

Không kết luận một thuật toán có độ phức tạp tiệm cận tốt hơn chỉ từ một benchmark nhỏ. Kết hợp đo thực nghiệm với phân tích thuật toán và giải thích phạm vi của kết quả.

## 20. Bài tập tự kiểm tra

### Bài 1: Ranh giới đo

Muốn đo thời gian sắp xếp một mảng đã có sẵn trong RAM. Sinh mảng nên nằm ở đâu?

**Đáp án tham khảo:** Ngoài vùng đo. Chuẩn bị mảng trước khi bắt đầu đồng hồ, trừ khi mục tiêu là đo cả sinh dữ liệu và sắp xếp.

### Bài 2: Xuất kết quả

Vì sao không nên in toàn bộ mảng trước khi dừng đồng hồ khi đo kernel sort time?

**Đáp án tham khảo:** In và định dạng dữ liệu có chi phí lớn, không thuộc thao tác sắp xếp và có thể chi phối kết quả.

### Bài 3: End-to-end

Một dịch vụ phải đọc tệp, phân tích dữ liệu và ghi kết quả. Nếu mục tiêu là thời gian người dùng chờ, cần đo phạm vi nào?

**Đáp án tham khảo:** End-to-end, từ lúc yêu cầu bắt đầu đến khi kết quả sẵn sàng; có thể đo riêng từng giai đoạn để giải thích nút thắt.

### Bài 4: Input bị biến đổi

Một thuật toán sắp xếp tại chỗ được chạy 10 lần trên cùng mảng. Vì sao thiết kế này có thể sai?

**Đáp án tham khảo:** Sau lần đầu mảng đã có thứ tự; các lần sau nhận input khác workload ban đầu. Cần tạo bản sao mới ngoài vùng đo cho mỗi lần chạy.

### Bài 5: Đồng hồ

Vì sao nên dùng đồng hồ đơn điệu thay cho đồng hồ lịch để đo khoảng thời gian?

**Đáp án tham khảo:** Đồng hồ đơn điệu không bị lùi hoặc nhảy do đồng bộ giờ hệ thống, nên phù hợp đo duration.

### Bài 6: Thao tác quá nhanh

Một hàm chạy trong vài chục nanosecond, trong khi overhead đồng hồ đáng kể. Có thể cải thiện thiết kế thế nào?

**Đáp án tham khảo:** Đo một lô nhiều thao tác tương đương rồi chia tổng thời gian cho số thao tác, đồng thời bảo đảm kết quả không bị trình biên dịch loại bỏ.

### Bài 7: Warm-up

Một benchmark Java chạy lần đầu chậm hơn nhiều lần sau. Một nguyên nhân có thể là gì?

**Đáp án tham khảo:** JIT biên dịch mã nóng, khởi tạo runtime, nạp lớp hoặc làm nóng cache. Cần phân biệt cold-start và steady-state.

### Bài 8: Bất đồng bộ

Một API GPU trả về ngay sau khi gửi kernel. Muốn đo thời gian kernel hoàn tất, cần làm gì?

**Đáp án tham khảo:** Dùng event hoặc cơ chế đồng bộ phù hợp và dừng đồng hồ sau khi công việc hoàn tất; nếu chỉ đo enqueue thì phải đặt nhãn riêng.

### Bài 9: CPU time và wall time

Một chương trình chờ đọc tệp trong nhiều giây. Đại lượng nào phản ánh thời gian người dùng chờ?

**Đáp án tham khảo:** Wall-clock time. CPU time chỉ tính thời gian CPU thực sự chạy.

### Bài 10: Trung vị

Vì sao trung vị thường hữu ích khi một số mẫu bị chậm bất thường?

**Đáp án tham khảo:** Trung vị ít bị kéo bởi một số giá trị cực lớn so với trung bình số học, nên có thể đại diện tốt hơn cho thời gian điển hình.

### Bài 11: So sánh công bằng

Thuật toán A được đo trên warm cache, B trên cold cache. Có thể so trực tiếp không?

**Đáp án tham khảo:** Không. Cần cùng trạng thái cache hoặc báo cáo hai kịch bản riêng.

### Bài 12: Tối ưu trình biên dịch

Nếu kết quả hàm không được dùng, trình biên dịch có thể làm gì?

**Đáp án tham khảo:** Có thể loại bỏ phép tính không có tác dụng quan sát được. Cần tiêu thụ kết quả hoặc dùng cơ chế benchmark chống dead-code elimination.

### Bài 13: Nhiều kích thước

Vì sao cần đo nhiều kích thước n thay vì chỉ một n?

**Đáp án tham khảo:** Một kích thước không cho thấy xu hướng tăng trưởng; nhiều n giúp quan sát ảnh hưởng của thuật toán, cache, cấp phát và các ngưỡng hệ thống.

### Bài 14: Tiền xử lý

Một chỉ mục được xây dựng một lần và dùng cho một triệu truy vấn. Nên báo cáo chi phí nào?

**Đáp án tham khảo:** Báo cáo riêng thời gian xây dựng và thời gian truy vấn; sau đó tính tổng theo số truy vấn dự kiến để đánh giá vòng đời sử dụng.

### Bài 15: Outlier

Một mẫu chậm gấp mười lần các mẫu khác. Có nên xóa ngay không?

**Đáp án tham khảo:** Không. Cần điều tra GC, page fault, tiến trình nền, throttling hoặc lỗi harness; xác định quy tắc xử lý trước khi loại và báo cáo minh bạch.

## 21. Ghi nhớ

Đo thời gian thực nghiệm bắt đầu bằng việc xác định câu hỏi và ranh giới. Kernel time đo thao tác lõi trên dữ liệu đã sẵn sàng; end-to-end time đo toàn bộ hành trình từ yêu cầu đến kết quả. Tạo dữ liệu, setup, tiền xử lý, kiểm tra và xuất kết quả là những giai đoạn riêng; chỉ đưa chúng vào khoảng đo khi chúng thuộc mục tiêu đã nêu.

Hãy chuẩn bị input ngoài vùng đo khi nghiên cứu lõi thuật toán, dùng cùng dữ liệu và làm mới trạng thái nếu thuật toán sửa đổi đầu vào. Đặt đồng hồ đơn điệu sát thao tác cần đo, chờ completion đối với tác vụ bất đồng bộ, warm-up theo kịch bản, và tránh để trình biên dịch loại bỏ công việc.

Một lần chạy không đủ. Hãy thu thập nhiều mẫu, báo cáo trung vị hoặc thống kê phù hợp, xem xét phân vị và độ biến động, kiểm tra kết quả ngoài vùng đo, và giữ điều kiện so sánh công bằng. Ghi kích thước, phân bố dữ liệu, seed, phần cứng, runtime, trạng thái cache và số lần lặp.

Cuối cùng, đừng dùng kernel time để tuyên bố hiệu năng đầu cuối hoặc dùng một tập benchmark hữu hạn để chứng minh cận worst-case. Phép đo chỉ trả lời đúng câu hỏi khi phạm vi, dữ liệu, môi trường và cách tổng hợp được mô tả rõ ràng.
