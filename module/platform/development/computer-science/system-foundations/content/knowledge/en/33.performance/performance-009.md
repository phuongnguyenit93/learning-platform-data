# Benchmark vi mô, benchmark toàn hệ thống và tính đại diện của tải

Đánh giá hiệu năng cần trả lời một câu hỏi cụ thể: hệ thống thực hiện công việc nào, trong điều kiện nào, và kết quả đo có đủ tin cậy để hỗ trợ quyết định hay không? Một phép đo thời gian chạy đơn lẻ thường chưa đủ. Kết quả còn phụ thuộc vào dữ liệu đầu vào, cách tạo tải, trạng thái bộ nhớ đệm, phần cứng, hệ điều hành, cấu hình phần mềm và phương pháp thu thập số liệu.

Hai cấp độ benchmark thường được dùng là **benchmark vi mô** (microbenchmark), tập trung vào một thao tác nhỏ, và **benchmark toàn hệ thống** (system benchmark), đo hành vi của một hệ thống qua nhiều thành phần. Cả hai chỉ có ý nghĩa khi tải thử nghiệm đại diện cho loại công việc cần đánh giá. Trong module Computer Science System Foundations, chủ đề này kết nối kiến thức về CPU, phân cấp bộ nhớ, hệ điều hành, lưu trữ, mạng, ảo hóa, container và hệ phân tán để giải thích vì sao một thay đổi có thể nhanh hơn ở cấp thành phần nhưng không cải thiện đáng kể trải nghiệm đầu cuối.

Sau bài học, người học có thể:

- Phân biệt mục tiêu, phạm vi và giới hạn của benchmark vi mô với benchmark toàn hệ thống.
- Chọn chỉ số phù hợp như độ trễ, thông lượng, tỷ lệ lỗi và mức sử dụng tài nguyên.
- Nhận diện các yếu tố gây sai lệch khi đo hiệu năng.
- Mô tả tải bằng các đặc trưng có ảnh hưởng đến kết quả và đánh giá mức độ đại diện của tải.
- Thiết kế một thử nghiệm có thể lặp lại, so sánh được và giải thích được.

## 1. Benchmark là gì?

Benchmark là một phép thử có kiểm soát, trong đó một hệ thống được thực hiện một tập công việc xác định và kết quả được đo theo các chỉ số đã chọn. Benchmark không chỉ là đoạn chương trình bấm giờ. Một benchmark có thể xem như sự kết hợp của bốn yếu tố:

1. **Câu hỏi cần trả lời:** chẳng hạn, phiên bản mới có giảm độ trễ truy vấn hay không, hoặc máy chủ có chịu được số yêu cầu tăng gấp đôi hay không.
2. **Hệ thống được kiểm tra (system under test):** thành phần hoặc toàn bộ đường đi xử lý nằm trong phạm vi phép đo.
3. **Tải công việc (workload):** các thao tác, dữ liệu, tốc độ đến, mức đồng thời và trình tự thực hiện.
4. **Phương pháp đo:** đồng hồ, bộ tạo tải, bộ thu thập số liệu, thời gian chạy và cách tổng hợp kết quả.

Điều kiện thử nghiệm cũng phải được ghi nhận: CPU và số lõi, dung lượng RAM, thiết bị lưu trữ, card mạng, hệ điều hành, phiên bản runtime, trình biên dịch, cấu hình dịch vụ, trạng thái cache và các tiến trình khác đang chạy. Nếu các điều kiện này thay đổi giữa hai lần đo, ta có thể đang so sánh hai môi trường khác nhau thay vì so sánh hai phiên bản phần mềm.

Phạm vi đo quyết định ý nghĩa của kết quả. Nếu chỉ đo thời gian một hàm nén dữ liệu, kết quả mô tả hàm nén trong điều kiện đã chọn. Nó không tự động cho biết ứng dụng hoàn chỉnh sẽ phản hồi nhanh hơn bao nhiêu, vì ứng dụng còn phải đọc dữ liệu, cấp phát bộ nhớ, giao tiếp mạng và chờ các dịch vụ khác.

## 2. Benchmark vi mô

Benchmark vi mô đo một thao tác nhỏ hoặc một đường thực thi hẹp, ví dụ:

- Thời gian thực hiện một phép toán số học hoặc một hàm băm.
- Chi phí gọi hàm, chuyển ngữ cảnh hoặc gọi system call.
- Tốc độ đọc tuần tự và đọc ngẫu nhiên trong bộ nhớ.
- Thời gian cấp phát đối tượng, tuần tự hóa một cấu trúc nhỏ hoặc mã hóa một khối dữ liệu.
- Chi phí truy cập cache, khóa đồng bộ hoặc một cấu trúc dữ liệu.

Loại benchmark này hữu ích khi cần so sánh hai thuật toán, hai cách triển khai hoặc hai cấu hình của cùng một thành phần. Vì phạm vi nhỏ, người thực hiện có thể kiểm soát dữ liệu và điều kiện đo tốt hơn, đồng thời dễ lặp lại nhiều lần.

### 2.1. Ví dụ: truy cập bộ nhớ tuần tự và ngẫu nhiên

Giả sử cần cộng các phần tử trong một mảng. Với cách truy cập tuần tự, CPU đọc các phần tử ở những địa chỉ liên tiếp. Với cách truy cập ngẫu nhiên, chương trình nhảy đến các vị trí phân tán. Hai phép thử có thể đọc cùng số byte, nhưng thời gian khác nhau vì hành vi của cache và bộ dự đoán truy cập bộ nhớ khác nhau.

Khi dữ liệu tuần tự nằm gần nhau, một lần nạp cache line có thể đưa vào cache nhiều phần tử mà chương trình sắp sử dụng. Truy cập ngẫu nhiên có thể làm giảm khả năng tận dụng cache và tăng số lần phải chờ bộ nhớ chính. Do đó, kết quả benchmark không chỉ phản ánh tốc độ của RAM; nó còn phản ánh mẫu truy cập, kích thước working set và cách CPU khai thác tính cục bộ.

Ví dụ này cho thấy một kết quả như “đọc được X GB mỗi giây” chưa đủ để mô tả mọi ứng dụng. Ứng dụng xử lý mảng tuần tự, cơ sở dữ liệu tra cứu chỉ mục và chương trình duyệt đồ thị có thể tạo ra các mẫu truy cập rất khác nhau.

### 2.2. Các nguồn sai lệch thường gặp

| Yếu tố | Vì sao làm sai lệch kết quả | Cách kiểm soát |
|---|---|---|
| Trình biên dịch loại bỏ công việc | Nếu kết quả tính toán không được sử dụng, trình biên dịch có thể bỏ hoặc biến đổi đoạn mã cần đo | Đảm bảo kết quả có tác dụng quan sát được; kiểm tra mã được biên dịch khi cần |
| Chi phí đo quá lớn | Với thao tác rất ngắn, thời gian gọi đồng hồ hoặc bộ đo có thể gần bằng thời gian thao tác | Đo theo lô nhiều lần, đo chi phí nền và chọn cách lấy mẫu phù hợp |
| Khởi động runtime hoặc JIT | Lần chạy đầu có thể bao gồm nạp lớp, biên dịch động hoặc khởi tạo thư viện | Tách giai đoạn warm-up khỏi giai đoạn lấy số liệu |
| Cache và dữ liệu đầu vào | Dữ liệu đã nằm trong cache tạo kết quả khác với lần truy cập lạnh; dữ liệu quá nhỏ có thể không đại diện | Xác định rõ trạng thái cache và dùng kích thước dữ liệu phù hợp với câu hỏi |
| Tần số CPU và nhiệt độ | CPU có thể tăng hoặc giảm tần số theo tải, nhiệt độ và giới hạn điện năng | Ghi nhận điều kiện máy, tránh chạy kéo dài đến mức throttling ngoài dự kiến |
| Tiến trình cạnh tranh | Tác vụ nền tranh CPU, cache, bộ nhớ hoặc I/O | Giảm nhiễu, cô lập máy thử nghiệm khi có thể và ghi lại tải nền |
| Phân bố dữ liệu không thực tế | Một đầu vào thuận lợi có thể làm thuật toán trông nhanh hơn trong thực tế | Thử nhiều kích thước và phân bố dữ liệu đại diện |

Benchmark vi mô đặc biệt nhạy với nhiễu. Khi một thao tác chỉ mất vài nano giây hoặc micro giây, một lần đo đơn lẻ không đủ cơ sở để kết luận. Nên chạy warm-up nếu môi trường có khởi tạo động, thực hiện nhiều lần đo độc lập, dùng đồng hồ đơn điệu (monotonic clock) để đo khoảng thời gian và báo cáo phân bố kết quả. Không nên chỉ chọn lần chạy nhanh nhất vì cách đó thường loại bỏ cả những biến động có ý nghĩa.

### 2.3. Quy trình thiết kế benchmark vi mô

1. Xác định chính xác thao tác cần đo và đơn vị công việc, ví dụ một lần băm một khối 4 KiB.
2. Chọn dữ liệu đầu vào và mô tả kích thước, phân bố, tính lặp lại cũng như trạng thái cache.
3. Chuẩn bị môi trường, ghi lại phiên bản phần mềm và cấu hình phần cứng.
4. Kiểm tra để chắc chắn trình biên dịch hoặc runtime không loại bỏ thao tác cần đo.
5. Chạy thử để ước lượng thời gian, thực hiện warm-up nếu cần và chọn số lần lặp đủ lớn.
6. Lặp lại phép đo qua nhiều lượt, tổng hợp trung vị, các phân vị và độ biến động.
7. Diễn giải kết quả trong đúng phạm vi của thao tác đã đo.

## 3. Benchmark toàn hệ thống

Benchmark toàn hệ thống đo kết quả của một đường xử lý rộng hơn, có thể bao gồm ứng dụng, hệ điều hành, bộ nhớ, lưu trữ, mạng và các dịch vụ phụ thuộc. Ví dụ, benchmark một API có thể gửi yêu cầu qua mạng, đi qua bộ cân bằng tải, chạy mã ứng dụng, truy vấn cơ sở dữ liệu, đọc cache rồi trả phản hồi cho máy khách.

Ở cấp độ này, mục tiêu thường là trả lời các câu hỏi như:

- Hệ thống xử lý được bao nhiêu yêu cầu mỗi giây khi độ trễ vẫn nằm trong giới hạn?
- Độ trễ tăng thế nào khi số người dùng đồng thời hoặc tốc độ yêu cầu tăng?
- Thành phần nào trở thành nút thắt cổ chai khi hệ thống gần bão hòa?
- Hệ thống duy trì hiệu năng ra sao trong thời gian dài?
- Khi một dịch vụ phụ thuộc chậm hoặc lỗi, thông lượng và độ trễ của toàn hệ thống thay đổi thế nào?

Benchmark toàn hệ thống có tính thực tế cao hơn đối với câu hỏi đầu cuối, nhưng khó kiểm soát hơn. Một kết quả chậm có thể bắt nguồn từ CPU, tranh chấp khóa, cache miss, thu gom rác, truy vấn cơ sở dữ liệu, lưu trữ, mạng hoặc cấu hình bộ lập lịch. Vì vậy, ngoài chỉ số kết quả, cần thu thập số liệu tài nguyên và quan sát các thành phần liên quan.

### 3.1. Các chỉ số cần theo dõi

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Độ trễ (latency) | Thời gian từ mốc bắt đầu đến khi một thao tác hoặc yêu cầu hoàn tất theo định nghĩa đo | Dùng để đánh giá tốc độ phản hồi; cần nêu rõ điểm bắt đầu và kết thúc |
| Thông lượng (throughput) | Số đơn vị công việc hoàn tất trong một đơn vị thời gian | Dùng để đánh giá năng lực xử lý; ví dụ yêu cầu/giây hoặc MB/giây |
| Tỷ lệ lỗi | Tỷ lệ thao tác thất bại trên tổng số thao tác được gửi hoặc xử lý | Giúp tránh kết luận hệ thống nhanh chỉ vì từ chối hoặc bỏ qua yêu cầu |
| Mức sử dụng tài nguyên | Mức dùng CPU, RAM, I/O, mạng và các tài nguyên khác | Giúp tìm nút thắt cổ chai và phát hiện giới hạn tài nguyên |
| Độ trễ đuôi (tail latency) | Độ trễ ở phần chậm của phân bố, thường xem p95 hoặc p99 | Phản ánh trải nghiệm của các yêu cầu chậm và hiện tượng hàng đợi |
| Chi phí trên mỗi đơn vị công việc | Tài nguyên, năng lượng hoặc chi phí vận hành quy đổi cho mỗi yêu cầu hay tác vụ | Hữu ích khi so sánh hiệu năng cùng chi phí |

Thông lượng thường được tính bằng:

\[
\text{Throughput} = \frac{\text{số thao tác hoàn tất}}{\text{thời gian đo}}
\]

Độ trễ nên được xem như một phân bố thay vì chỉ một giá trị trung bình. **p50** là mức mà 50% mẫu có độ trễ không lớn hơn giá trị đó; **p95** và **p99** mô tả các phần đuôi chậm hơn. Ví dụ, p99 bằng 800 ms có nghĩa khoảng 99% mẫu không vượt quá 800 ms và khoảng 1% mẫu còn lại chậm hơn, theo tập mẫu và quy tắc tính phân vị đang dùng.

Trung bình có thể che khuất một nhóm nhỏ yêu cầu rất chậm. Ngược lại, chỉ nhìn p99 cũng có thể thiếu bối cảnh nếu số mẫu quá ít hoặc tải chưa ổn định. Vì vậy, cần báo cáo nhiều phân vị, số lượng mẫu, thời gian thử nghiệm và tỷ lệ lỗi.

### 3.2. Tải mở và tải đóng

Hai cách tạo tải phổ biến có hành vi khác nhau:

- **Tải đóng (closed-loop):** một số lượng máy khách cố định gửi yêu cầu mới sau khi nhận phản hồi của yêu cầu trước. Khi hệ thống chậm đi, tốc độ gửi yêu cầu tự giảm. Cách này phù hợp với mô hình người dùng chờ phản hồi rồi mới thao tác tiếp, nhưng có thể che khuất mức độ quá tải nếu chỉ nhìn số yêu cầu hoàn tất.
- **Tải mở (open-loop):** bộ tạo tải phát yêu cầu theo lịch hoặc tốc độ đã định trước, độc lập với thời gian phản hồi. Cách này phù hợp khi cần kiểm tra hệ thống trước một tốc độ đến xác định, nhưng bộ tạo tải phải đủ năng lực để không trở thành nút thắt.

Trong tải đóng, nếu hệ thống chậm, máy khách cũng gửi ít yêu cầu hơn. Một số phép đo vì vậy có thể không ghi nhận đầy đủ thời gian chờ mà một dòng yêu cầu liên tục sẽ gặp. Hiện tượng bỏ sót độ trễ do cách tạo tải này thường được gọi là *coordinated omission*. Khi mục tiêu là kiểm tra một tốc độ đến cố định hoặc độ trễ đuôi dưới tải cao, cần chọn mô hình tải và cách ghi nhận thời gian chờ phù hợp.

### 3.3. Các kiểu thử nghiệm hệ thống

- **Thử tải (load test):** đo hành vi ở mức tải dự kiến, bao gồm cả mức bình thường và các đỉnh tải hợp lý.
- **Thử sức chịu đựng (stress test):** tăng tải vượt mức dự kiến để tìm giới hạn, cách suy giảm và hành vi khi quá tải.
- **Thử thời gian dài (soak hoặc endurance test):** duy trì tải trong thời gian dài để phát hiện rò rỉ bộ nhớ, tăng trưởng hàng đợi, suy giảm do nhiệt hoặc tích lũy tài nguyên.
- **Thử năng lực (capacity test):** xác định mức tải hệ thống có thể phục vụ trong các ngưỡng độ trễ, tỷ lệ lỗi và tài nguyên đã đặt.
- **Thử hồi quy hiệu năng (performance regression test):** so sánh phiên bản mới với đường cơ sở để phát hiện thay đổi làm chậm hệ thống.

Các kiểu thử nghiệm này có thể kết hợp. Chẳng hạn, một bài capacity test có thể tăng tải theo từng bậc, giữ mỗi bậc đủ lâu để quan sát độ trễ, thông lượng, lỗi và tài nguyên.

## 4. Tính đại diện của tải công việc

Một benchmark chỉ giúp dự đoán hành vi của hệ thống đối với những đặc trưng tải mà nó mô phỏng được. **Tính đại diện của tải** (workload representativeness) là mức độ mà tải thử nghiệm phản ánh các đặc trưng quan trọng của công việc thực tế đối với câu hỏi đang nghiên cứu.

Tính đại diện không có nghĩa là phải sao chép toàn bộ môi trường sản xuất. Trước tiên cần xác định quyết định cần hỗ trợ. Nếu đang so sánh hai thuật toán nén, kích thước và phân bố dữ liệu có thể là yếu tố chính. Nếu đang đánh giá một dịch vụ trực tuyến, tốc độ yêu cầu đến, mức đồng thời, tỷ lệ đọc/ghi, phân bố kích thước yêu cầu và độ trễ dịch vụ phụ thuộc có thể quan trọng hơn.

### 4.1. Những đặc trưng cần mô tả

| Đặc trưng của tải | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Cơ cấu thao tác | Có những loại thao tác nào và tỷ trọng từng loại ra sao? | Đọc, ghi, tìm kiếm, đăng nhập, tải tệp |
| Kích thước dữ liệu | Đầu vào nhỏ, lớn hay có phân bố nhiều kích thước? | Bản ghi vài trăm byte và tệp nhiều MB |
| Phân bố dữ liệu | Dữ liệu đồng đều hay có một số khóa được truy cập thường xuyên? | Một nhóm tài khoản nhận phần lớn lượt đọc |
| Tính cục bộ | Dữ liệu có được truy cập lặp lại hoặc gần nhau không? | Working set nằm trong RAM hay lớn hơn cache |
| Tốc độ đến và tính bùng nổ | Yêu cầu đến đều đặn hay tập trung thành đợt? | Lưu lượng tăng mạnh khi bắt đầu một sự kiện |
| Mức đồng thời | Có bao nhiêu yêu cầu hoặc tác vụ cùng hoạt động? | Nhiều kết nối đồng thời truy vấn cùng cơ sở dữ liệu |
| Thời gian chờ của người dùng | Máy khách có chờ phản hồi rồi mới gửi tiếp không? | Tương tác tuần tự so với luồng sự kiện liên tục |
| Phụ thuộc bên ngoài | Hệ thống phải chờ thành phần nào và độ trễ của chúng ra sao? | DNS, dịch vụ xác thực, cơ sở dữ liệu, API bên thứ ba |
| Trạng thái hệ thống | Dữ liệu và cache ở trạng thái nóng hay lạnh? | Khởi động mới so với hệ thống đã chạy ổn định |
| Thời lượng và chu kỳ | Tải kéo dài bao lâu, có chu kỳ ngày/đêm hoặc đợt cao điểm không? | Tải liên tục nhiều giờ và các đợt tăng đột biến |

Không phải bài benchmark nào cũng cần mô hình hóa mọi đặc trưng. Cần ưu tiên những đặc trưng có khả năng làm thay đổi kết luận. Ví dụ, khi kiểm tra thuật toán tìm kiếm trên bộ nhớ, phân bố khóa và kích thước working set có thể rất quan trọng. Khi kiểm tra năng lực mạng, kích thước gói, số kết nối, độ trễ đường truyền và tỷ lệ mất gói có thể quan trọng hơn tỷ lệ đọc/ghi của ứng dụng.

### 4.2. Cách xây dựng tải đại diện

Có ba nguồn chính để xây dựng tải:

1. **Tải tổng hợp (synthetic workload):** tạo dữ liệu và thao tác theo một mô hình định trước. Cách này dễ kiểm soát, lặp lại và tăng giảm tải, nhưng mô hình quá đơn giản có thể bỏ qua đặc trưng thực tế.
2. **Dấu vết vận hành (production trace):** lấy mẫu hoặc ghi nhận yêu cầu từ hệ thống đang hoạt động rồi phát lại trong môi trường thử nghiệm. Cách này giữ được nhiều đặc trưng thực tế, nhưng cần xử lý dữ liệu nhạy cảm, loại bỏ thông tin định danh và cân nhắc các phụ thuộc không thể phát lại nguyên trạng.
3. **Bộ benchmark chuẩn (standard benchmark suite):** dùng bộ dữ liệu và quy tắc được cộng đồng hoặc tổ chức chuẩn hóa. Cách này hỗ trợ so sánh giữa các hệ thống, nhưng vẫn cần kiểm tra xem bộ chuẩn có phù hợp với ứng dụng và môi trường mục tiêu hay không.

Một cách thực tế là kết hợp các nguồn. Có thể dùng dấu vết vận hành để ước lượng cơ cấu yêu cầu, sau đó tạo dữ liệu tổng hợp đã khử thông tin nhạy cảm để tái hiện phân bố kích thước, mức truy cập và tính bùng nổ. Bộ benchmark chuẩn có thể dùng làm đường cơ sở, còn tải ứng dụng riêng dùng để kiểm tra mức phù hợp với nhu cầu thực tế.

Khi phát lại trace, cần quyết định có giữ khoảng cách thời gian giữa các yêu cầu hay không. Phát lại nhanh hơn hoặc đều hóa các đợt bùng nổ có thể làm thay đổi hàng đợi và mức đồng thời. Tương tự, nếu mọi yêu cầu đều truy cập các khóa khác nhau trong khi hệ thống thực tế thường tập trung vào một nhóm khóa nóng, tải thử nghiệm sẽ đánh giá sai hành vi cache và tranh chấp.

### 4.3. Tránh một con số benchmark duy nhất

Một điểm số tổng hợp có thể thuận tiện cho việc xếp hạng, nhưng thường che giấu khác biệt giữa các loại công việc. Hai hệ thống có thể có cùng thông lượng tổng thể nhưng một hệ thống xử lý đọc nhanh hơn, hệ thống kia xử lý ghi tốt hơn. Một hệ thống có độ trễ trung bình thấp cũng có thể có p99 cao do một số yêu cầu phải chờ I/O hoặc khóa.

Nên xây dựng một **hồ sơ tải** gồm các tình huống quan trọng, chẳng hạn tải thông thường, tải cao điểm, tải đọc nhiều, tải ghi nhiều và tải có dữ liệu lớn. Với mỗi tình huống, cần nêu rõ mục đích, đặc trưng tải, chỉ số thành công và giới hạn chấp nhận. Kết quả được trình bày theo từng tình huống để người đọc thấy hệ thống mạnh hoặc yếu ở đâu.

## 5. Chọn cấp độ benchmark phù hợp

| Tiêu chí | Benchmark vi mô | Benchmark toàn hệ thống |
|---|---|---|
| Phạm vi | Hàm, thao tác hoặc thành phần nhỏ | Đường xử lý đầu cuối hoặc nhiều thành phần phối hợp |
| Câu hỏi phù hợp | Thành phần nào nhanh hơn? Chi phí của thao tác là bao nhiêu? | Người dùng hoặc hệ thống nhận được hiệu năng nào dưới tải? |
| Mức kiểm soát | Thường cao hơn | Thấp hơn vì có nhiều thành phần và phụ thuộc |
| Khả năng tìm nguyên nhân | Dễ khoanh vùng trong phạm vi nhỏ | Cần thêm số liệu quan sát để tìm nút thắt |
| Rủi ro chính | Kết quả không chuyển thành cải thiện đầu cuối | Tải thử nghiệm không đại diện hoặc môi trường gây nhiễu |
| Ví dụ | Đo thời gian mã hóa một khối dữ liệu | Đo độ trễ API có xác thực, cache và cơ sở dữ liệu |

Hai cấp độ bổ trợ cho nhau. Benchmark toàn hệ thống cho biết vấn đề có tồn tại trong hành vi đầu cuối hay không. Benchmark vi mô giúp kiểm tra giả thuyết về một thành phần cụ thể. Sau khi tối ưu thành phần, cần chạy lại benchmark hệ thống để xác nhận thay đổi có tạo ra lợi ích thực tế hay không.

## 6. Quy trình thực hiện một thử nghiệm có thể tin cậy

### Bước 1: Viết câu hỏi và giả thuyết

Đặt câu hỏi có thể kiểm chứng. Ví dụ: “Thay đổi cấu trúc chỉ mục có giảm p95 của truy vấn đọc trong tải hỗn hợp mà không làm tăng đáng kể độ trễ ghi hay không?” Câu hỏi này nêu rõ thao tác, chỉ số, loại tải và điều kiện đánh đổi.

### Bước 2: Chọn phạm vi và chỉ số

Quyết định đo một thành phần hay toàn bộ đường xử lý. Chọn chỉ số gắn với mục tiêu: độ trễ cho trải nghiệm phản hồi, thông lượng cho năng lực xử lý, tỷ lệ lỗi cho độ tin cậy và tài nguyên cho khả năng mở rộng hoặc chi phí.

### Bước 3: Mô tả tải

Ghi lại cơ cấu thao tác, kích thước và phân bố dữ liệu, tốc độ đến, mức đồng thời, trạng thái cache, thời lượng và các phụ thuộc. Nếu dùng tải tổng hợp, nêu rõ quy tắc sinh dữ liệu. Nếu dùng trace, mô tả cách lấy mẫu, khử dữ liệu nhạy cảm và phát lại.

### Bước 4: Cố định và ghi nhận môi trường

Ghi phiên bản ứng dụng, trình biên dịch hoặc runtime, hệ điều hành, cấu hình CPU/RAM/lưu trữ/mạng, cấu hình dịch vụ và các giới hạn tài nguyên. Giữ môi trường giữa các phiên bản so sánh càng nhất quán càng tốt. Nếu chạy trên máy ảo hoặc container, cần ghi cấu hình CPU, bộ nhớ, giới hạn I/O và cách cấp phát tài nguyên.

### Bước 5: Chạy thử, warm-up và lấy số liệu

Kiểm tra bộ tạo tải không bị nghẽn trước hệ thống cần đo. Chạy thử để phát hiện lỗi cấu hình, sau đó warm-up nếu runtime, cache hoặc dữ liệu cần thời gian ổn định. Tách giai đoạn khởi động khỏi khoảng thời gian lấy số liệu và bảo đảm thời gian thử đủ dài cho câu hỏi đang nghiên cứu.

### Bước 6: Lặp lại và phân tích

Thực hiện nhiều lượt đo độc lập. Khi có thể, thay đổi thứ tự chạy các phiên bản để giảm ảnh hưởng của nhiệt độ, tải nền hoặc trạng thái máy. Báo cáo trung vị, các phân vị, độ biến động, thông lượng, tỷ lệ lỗi và tài nguyên. So sánh cả mức tải đã gửi lẫn số công việc hoàn tất để phát hiện trường hợp hệ thống từ chối hoặc bỏ qua yêu cầu.

### Bước 7: Kết luận trong giới hạn bằng chứng

Nêu điều kiện mà kết quả có hiệu lực, các yếu tố chưa mô phỏng và câu hỏi còn bỏ ngỏ. Nếu benchmark chỉ đo một thao tác nhỏ, không suy rộng trực tiếp thành tuyên bố về toàn hệ thống. Nếu kết quả chỉ đúng ở một mức tải, không khẳng định hệ thống sẽ giữ nguyên thứ hạng ở mọi mức tải.

## 7. Ví dụ tổng hợp: tối ưu một API

Một nhóm phát triển muốn giảm thời gian phản hồi của API trả về hồ sơ người dùng. Đường xử lý gồm nhận yêu cầu qua mạng, xác thực, đọc cache, truy vấn cơ sở dữ liệu khi cache miss, chuyển dữ liệu thành JSON và gửi phản hồi.

Nhóm nghi ngờ bước tuần tự hóa JSON đang tốn CPU. Có thể thực hiện theo hai cấp độ:

**Ở cấp vi mô**, đo thời gian tuần tự hóa các hồ sơ có kích thước và cấu trúc khác nhau. Cần kiểm tra cả hồ sơ nhỏ, hồ sơ lớn và các trường tùy chọn; chạy warm-up nếu runtime có JIT; bảo đảm đầu ra được sử dụng để tránh tối ưu hóa loại bỏ công việc. Kết quả giúp biết thư viện hoặc cách biểu diễn nào có chi phí tuần tự hóa thấp hơn.

**Ở cấp hệ thống**, tạo tải API có tỷ lệ cache hit và cache miss, kích thước hồ sơ, tốc độ đến và mức đồng thời gần với tình huống mục tiêu. Đo thông lượng, p50, p95, p99, tỷ lệ lỗi, CPU, bộ nhớ, thời gian truy vấn cơ sở dữ liệu và thời gian chờ mạng. Nếu chỉ chạy các yêu cầu cache hit với hồ sơ nhỏ, thử nghiệm có thể bỏ qua đường xử lý chậm nhất.

Giả sử bước tuần tự hóa chỉ chiếm 5% thời gian xử lý và một thay đổi làm bước đó nhanh gấp đôi. Theo định luật Amdahl, mức tăng tốc toàn chương trình tối đa trong mô hình này là:

\[
S = \frac{1}{(1-p) + \frac{p}{s}}
\]

Trong đó \(p=0{,}05\) là phần thời gian được cải thiện và \(s=2\) là mức tăng tốc của phần đó. Khi thay số:

\[
S = \frac{1}{0{,}95 + \frac{0{,}05}{2}} \approx 1{,}026
\]

Toàn bộ đường xử lý chỉ nhanh hơn khoảng 2,6% theo các giả định trên, dù riêng bước tuần tự hóa nhanh gấp đôi. Nếu benchmark hệ thống không cho thấy cải thiện, điều đó không nhất thiết có nghĩa benchmark vi mô sai; có thể phần được tối ưu chiếm tỷ trọng nhỏ, hoặc nút thắt đã chuyển sang cơ sở dữ liệu, mạng hay hàng đợi.

Nhóm cần đọc kết quả cùng số liệu tài nguyên. Nếu CPU giảm nhưng p99 không đổi, có thể độ trễ đang bị chi phối bởi một thành phần khác. Nếu thông lượng tăng nhưng tỷ lệ lỗi cũng tăng, thay đổi chưa chắc đáp ứng mục tiêu. Nếu chỉ tải nhỏ cải thiện, cần kiểm tra thêm ở mức đồng thời cao và tải có dữ liệu lớn.

## 8. Cách trình bày kết quả benchmark

Một báo cáo đủ để người khác đánh giá hoặc lặp lại thử nghiệm nên có:

- **Mục tiêu:** câu hỏi, giả thuyết và quyết định mà kết quả hỗ trợ.
- **Phạm vi:** thành phần hoặc đường xử lý được đo, mốc bắt đầu và kết thúc phép đo.
- **Môi trường:** phần cứng, hệ điều hành, phiên bản phần mềm, cấu hình và giới hạn tài nguyên.
- **Tải:** loại thao tác, cơ cấu yêu cầu, kích thước và phân bố dữ liệu, tốc độ đến, mức đồng thời, thời lượng và trạng thái cache.
- **Phương pháp:** công cụ tạo tải, cách đo thời gian, warm-up, số lượt lặp và cách tính phân vị.
- **Kết quả:** thông lượng, độ trễ theo phân vị, tỷ lệ lỗi, tài nguyên, số mẫu và độ biến động.
- **Diễn giải:** khác biệt so với đường cơ sở, nút thắt quan sát được, giới hạn và điều kiện chưa được kiểm tra.

Khi so sánh hai phiên bản, cần dùng cùng định nghĩa chỉ số và cùng quy tắc tạo tải. Nếu có thay đổi môi trường, phải nêu rõ để người đọc đánh giá mức độ công bằng. Không nên chỉ công bố một điểm số cao nhất, bỏ qua các lần chạy thất bại hoặc chỉ chọn khoảng thời gian có kết quả thuận lợi.

## 9. Những lỗi diễn giải cần tránh

- **Đồng nhất benchmark vi mô với hiệu năng đầu cuối:** một hàm nhanh hơn không bảo đảm ứng dụng nhanh hơn nếu hàm đó không chiếm phần đáng kể thời gian xử lý.
- **Chỉ dùng dữ liệu thuận lợi:** dữ liệu nhỏ, tuần tự hoặc có tính lặp lại cao có thể làm cache hoạt động tốt hơn nhiều so với tải thực tế.
- **Chỉ báo cáo trung bình:** trung bình có thể che khuất độ trễ đuôi và một nhóm yêu cầu rất chậm.
- **Bỏ qua tỷ lệ lỗi:** hệ thống có thể tăng thông lượng đo được bằng cách từ chối yêu cầu hoặc trả kết quả không hợp lệ.
- **Không kiểm tra bộ tạo tải:** nếu máy phát tải hết CPU hoặc băng thông mạng, kết quả không phản ánh giới hạn của hệ thống đích.
- **So sánh môi trường khác nhau:** thay đổi CPU, cấu hình bộ nhớ, phiên bản runtime hoặc giới hạn container có thể làm kết quả mất tính so sánh.
- **Khái quát hóa từ một kịch bản:** không có một tải duy nhất đại diện cho mọi kiểu sử dụng; kết luận phải gắn với hồ sơ tải đã thử.

## 10. Tự kiểm tra trước khi chấp nhận kết quả

- [ ] Câu hỏi và phạm vi benchmark đã được nêu rõ.
- [ ] Tải thử nghiệm có mô tả thao tác, dữ liệu, tốc độ đến và mức đồng thời.
- [ ] Các đặc trưng tải quan trọng đối với quyết định đã được kiểm tra về tính đại diện.
- [ ] Môi trường, phiên bản và cấu hình được ghi lại.
- [ ] Bộ tạo tải đủ năng lực và không phải nút thắt ngoài dự kiến.
- [ ] Có warm-up khi cần và nhiều lượt đo độc lập.
- [ ] Báo cáo cả độ trễ theo phân vị, thông lượng, tỷ lệ lỗi và tài nguyên phù hợp.
- [ ] Kết luận không vượt quá phạm vi và điều kiện của phép thử.

## Kết luận

Benchmark vi mô giúp hiểu chi phí của một thao tác hoặc thành phần; benchmark toàn hệ thống cho biết hiệu năng của đường xử lý khi các thành phần phối hợp dưới tải. Tải thử nghiệm quyết định kết quả có liên quan đến công việc thực tế hay không. Một đánh giá đáng tin cậy bắt đầu từ câu hỏi rõ ràng, mô tả tải có căn cứ, kiểm soát môi trường, đo nhiều chỉ số và trình bày giới hạn của kết quả. Khi kết hợp hai cấp độ benchmark, người phát triển có thể vừa tìm đúng nơi cần tối ưu vừa xác nhận thay đổi có cải thiện hiệu năng mà người dùng và hệ thống thực sự nhận được hay không.
