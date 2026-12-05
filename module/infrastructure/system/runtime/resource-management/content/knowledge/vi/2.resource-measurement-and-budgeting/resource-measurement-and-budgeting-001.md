# Xác định đơn vị công việc và mô hình tải của dịch vụ

Khi quản lý tài nguyên runtime, câu hỏi đầu tiên không phải là dịch vụ đang dùng bao nhiêu CPU hay heap, mà là **dịch vụ đang thực hiện loại công việc nào, với tốc độ và mức độ đồng thời ra sao**. Nếu chưa xác định được công việc, số liệu tài nguyên rất khó giải thích: CPU tăng có thể do lượng yêu cầu tăng, do một loại yêu cầu mới xuất hiện, do payload lớn hơn hoặc do mỗi yêu cầu cần nhiều phép tính hơn.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, đơn vị công việc là cơ sở để liên hệ tải ứng dụng với CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Một mô hình tải tốt giúp nhóm vận hành dự báo nhu cầu, đặt giới hạn, chọn kịch bản kiểm thử và nhận biết khi dịch vụ tiến gần điểm nghẽn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Chọn đơn vị công việc có ý nghĩa với hành vi và mục tiêu dịch vụ.
- Phân nhóm công việc có mức tiêu thụ tài nguyên khác nhau.
- Mô tả tải bằng tốc độ đến, thông lượng hoàn tất, độ đồng thời, kích thước dữ liệu và thời gian chiếm dụng tài nguyên.
- Phân biệt mô hình tải mở, tải đóng và các dạng tải theo lô hoặc luồng.
- Ước tính nhu cầu tài nguyên từ mức tiêu thụ trên mỗi đơn vị công việc.
- Chuyển mô hình tải thành kịch bản đo, kiểm thử và lập ngân sách tài nguyên.

## 1. Bắt đầu từ đơn vị công việc

**Đơn vị công việc** là một phần việc có thể nhận diện, đếm và gắn với chi phí xử lý. Đơn vị này phải đủ rõ để trả lời ba câu hỏi:

1. Dịch vụ đã nhận hoặc hoàn tất bao nhiêu công việc?
2. Mỗi công việc tiêu tốn những tài nguyên nào và trong bao lâu?
3. Kết quả xử lý có đáp ứng mục tiêu về độ trễ, lỗi và chất lượng dịch vụ không?

Với một API, đơn vị có thể là một yêu cầu nghiệp vụ như tra cứu đơn hàng hoặc tạo đơn hàng. Với hệ thống xử lý sự kiện, đơn vị có thể là một thông điệp được xác nhận. Với tác vụ nền, đơn vị có thể là một bản ghi được xử lý hoặc một tệp được chuyển đổi. Với tác vụ chạy dài, cần xác định rõ một phiên xử lý, một luồng dữ liệu hoặc một lô dữ liệu là đơn vị đo phù hợp.

Không nên mặc định mọi HTTP request đều là cùng một đơn vị công việc. Một yêu cầu đọc dữ liệu đã có trong cache có thể rất nhẹ, trong khi yêu cầu xuất báo cáo có thể đọc hàng triệu bản ghi, giữ nhiều bộ đệm và chạy trong vài phút. Nếu gộp chúng thành một nhóm duy nhất, mức tiêu thụ trung bình sẽ che khuất nhóm nặng và làm sai dự báo.

### 1.1. Tiêu chí chọn đơn vị

Một đơn vị công việc hữu ích thường đáp ứng các tiêu chí sau:

| Tiêu chí | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Có ý nghĩa nghiệp vụ | Người dùng hoặc hệ thống đang yêu cầu hoàn thành việc gì? | Tạo đơn hàng, tra cứu hồ sơ, xử lý một sự kiện |
| Đếm được | Có thể xác định lúc bắt đầu, kết thúc và trạng thái của một đơn vị không? | Một message được xác nhận thành công |
| Gắn được với tài nguyên | Có thể đo CPU, bộ nhớ, I/O hoặc thời gian giữ kết nối theo nhóm công việc không? | CPU milliseconds trên mỗi yêu cầu |
| Ổn định | Định nghĩa có giữ nguyên qua các phiên bản và môi trường không? | Một lần xuất báo cáo, không phụ thuộc số thread |
| Hữu ích cho SLO | Có thể liên hệ đơn vị với độ trễ, tỷ lệ lỗi hoặc thời hạn hoàn thành không? | 99% yêu cầu tra cứu hoàn tất dưới 300 ms |

Đơn vị nên phản ánh công việc mà dịch vụ thực sự chịu trách nhiệm. Không chọn số thread, số lần gọi hàm hoặc số lần truy vấn SQL làm đơn vị nghiệp vụ mặc định: đó thường là chi tiết triển khai và có thể thay đổi khi tối ưu code.

### 1.2. Xác định ranh giới và trạng thái

Để số liệu có thể so sánh, cần thống nhất:

- **Điểm bắt đầu:** khi dịch vụ nhận yêu cầu, khi đưa message vào hàng đợi hay khi worker bắt đầu xử lý.
- **Điểm kết thúc:** khi trả response, khi xác nhận message hay khi tác vụ nền ghi kết quả bền vững.
- **Trạng thái:** thành công, lỗi, timeout, bị hủy, bị từ chối do quá tải hoặc được thử lại.
- **Đơn vị đếm khi retry:** tính mỗi lần thử hay chỉ tính một công việc logic. Nên theo dõi cả hai nếu retry làm tăng đáng kể chi phí.
- **Phạm vi đo:** một instance, toàn bộ service, một partition hay cả chuỗi xử lý qua nhiều service.

Ví dụ, một message được thử lại ba lần có thể là một công việc nghiệp vụ nhưng tạo ra ba lượt xử lý runtime. Nếu chỉ đếm công việc logic, nhóm vận hành có thể bỏ sót phần tải phát sinh do retry. Nếu chỉ đếm lượt thử, số lượng lại không phản ánh đúng số việc người dùng đã yêu cầu. Vì vậy, hãy giữ hai chỉ số riêng: số công việc logic và số lượt thực thi.

## 2. Phân nhóm công việc theo đặc tính tài nguyên

Sau khi xác định đơn vị, hãy phân nhóm các đơn vị có hành vi xử lý tương tự. Có thể bắt đầu từ tuyến API, loại message hoặc loại tác vụ, sau đó tách tiếp theo kích thước dữ liệu, nhánh xử lý hoặc mức độ phụ thuộc bên ngoài.

Các nhóm thường gặp:

| Nhóm công việc | Đặc tính tải | Tài nguyên cần chú ý |
|---|---|---|
| Đọc dữ liệu nhỏ | Nhiều yêu cầu, xử lý ngắn, thường có cache | CPU, heap tạm, socket, cache |
| Ghi dữ liệu | Có kiểm tra và giao dịch, có thể chờ cơ sở dữ liệu | CPU, connection pool, thời gian giữ kết nối |
| Tìm kiếm hoặc tổng hợp | Chi phí phụ thuộc bộ lọc và kích thước kết quả | CPU, heap, I/O, bộ đệm |
| Tải lên hoặc tải xuống | Dữ liệu lớn, thời gian truyền dài | Network, socket, direct buffer, file descriptor |
| Tác vụ nền | Có thể chạy theo lịch hoặc theo hàng đợi | Thread, queue, heap, I/O |
| Batch | Xử lý nhiều bản ghi trong một lượt | CPU, heap, I/O, số worker đồng thời |
| Stream hoặc message | Dòng sự kiện liên tục, có độ trễ và backlog | Socket, buffer, thread, consumer lag |
| Tác vụ chạy dài | Giữ tài nguyên trong thời gian dài | Thread, connection, file, bộ nhớ theo phiên |

Không cần tạo một nhóm riêng cho mọi biến thể nhỏ. Hãy tách nhóm khi khác biệt về chi phí hoặc SLO đủ lớn để ảnh hưởng đến quyết định vận hành. Chẳng hạn, có thể chia yêu cầu tìm kiếm thành nhóm kết quả nhỏ và nhóm kết quả lớn nếu nhóm lớn có mức cấp phát heap hoặc thời gian truy vấn cao hơn rõ rệt.

Với mỗi nhóm, nên ghi lại:

- Tên và định nghĩa đơn vị công việc.
- Tỷ trọng trong tổng tải.
- Kích thước đầu vào và đầu ra điển hình, cùng các phân vị hoặc bucket kích thước.
- Phụ thuộc bên ngoài được gọi trong quá trình xử lý.
- Mức sử dụng tài nguyên trên mỗi đơn vị.
- SLO, timeout, giới hạn đồng thời và chính sách retry.

## 3. Mô tả tải bằng các đại lượng có thể đo

Một mô hình tải không chỉ có một con số request/giây. Tối thiểu cần mô tả tốc độ công việc đến, tốc độ hoàn tất, độ đồng thời, thời gian xử lý, kích thước dữ liệu và cơ cấu loại công việc.

### 3.1. Tốc độ đến và thông lượng hoàn tất

**Tốc độ đến** (arrival rate, ký hiệu thường dùng là λ) là số đơn vị công việc đến hệ thống trong một đơn vị thời gian, ví dụ 150 yêu cầu/giây hoặc 600 message/phút.

**Thông lượng hoàn tất** (throughput) là số đơn vị được xử lý xong trong một đơn vị thời gian. Trong trạng thái ổn định, nếu không có từ chối, mất dữ liệu hoặc backlog tăng, tốc độ đến và thông lượng hoàn tất có thể gần nhau. Khi dịch vụ quá tải, hai con số có thể khác xa: yêu cầu vẫn đến nhanh nhưng hàng đợi tăng và tốc độ hoàn tất không tăng tương ứng.

Nên theo dõi riêng:

- Số công việc được nhận.
- Số công việc được chấp nhận để xử lý.
- Số công việc hoàn tất thành công.
- Số công việc lỗi, timeout, bị hủy hoặc bị từ chối.
- Số lượt thử lại và số công việc còn tồn trong hàng đợi.

Định nghĩa rõ mẫu số khi tính tỷ lệ. Ví dụ, tỷ lệ lỗi trên tổng yêu cầu đến khác với tỷ lệ lỗi trên các yêu cầu đã được nhận xử lý.

### 3.2. Độ đồng thời và thời gian xử lý

**Độ đồng thời** là số công việc đang được xử lý hoặc đang chiếm tài nguyên tại cùng một thời điểm. Hai dịch vụ có cùng 100 yêu cầu/giây nhưng thời gian xử lý khác nhau có thể cần số slot xử lý, thread hoặc kết nối rất khác nhau.

Trong điều kiện ổn định, định luật Little cho biết:

**L = λ × W**

Trong đó:

- L là số công việc trung bình đang nằm trong phạm vi hệ thống được đo.
- λ là tốc độ trung bình của công việc đi qua ranh giới đó.
- W là thời gian trung bình một công việc ở trong phạm vi đó.

Ví dụ: một API hoàn tất trung bình 120 yêu cầu/giây và mỗi yêu cầu ở trong hệ thống trung bình 0,25 giây. Số yêu cầu đang tồn tại trong phạm vi đo vào một thời điểm trung bình là:

120 × 0,25 = **30 yêu cầu đồng thời**.

Phép tính này hữu ích để ước tính mức đồng thời trung bình. Nó không cho biết trực tiếp số worker tối đa cần cấu hình, cũng không thay thế việc đo phân vị độ trễ, thời gian chờ hàng đợi hoặc các đợt tăng tải ngắn. Phải dùng cùng một ranh giới đo cho λ và W; không ghép tốc độ của toàn service với độ trễ chỉ của một endpoint.

### 3.3. Độ trễ và phân vị

Độ trễ trung bình giúp tính toán tổng thể, nhưng có thể che khuất một nhóm yêu cầu chậm. Khi đánh giá trải nghiệm và SLO, hãy theo dõi ít nhất p50, p95 và p99 nếu lưu lượng đủ lớn để các phân vị có ý nghĩa.

- p50 mô tả yêu cầu ở giữa phân bố.
- p95 cho biết 5% yêu cầu chậm hơn ngưỡng này.
- p99 giúp quan sát phần đuôi chậm, thường chịu ảnh hưởng từ hàng đợi, GC, khóa, I/O hoặc phụ thuộc bên ngoài.

Không thay thời gian trung bình trong định luật Little bằng p95 hoặc p99. Hãy dùng trung bình cho quan hệ lưu lượng và số lượng trung bình; dùng phân vị để đánh giá đuôi độ trễ và mục tiêu dịch vụ.

### 3.4. Kích thước và cơ cấu dữ liệu

Kích thước payload, số bản ghi, số trường cần giải mã và kích thước kết quả có thể làm thay đổi chi phí của một đơn vị công việc. Cần đo theo bucket hoặc phân vị thay vì chỉ ghi một giá trị trung bình.

Ví dụ, yêu cầu tải tệp 1 KB và 20 MB không nên được xem là tương đương chỉ vì đều là một request. Khi tải lớn tăng tỷ trọng, network, socket, direct buffer và thời gian giữ kết nối có thể tăng mạnh dù request/giây không đổi.

### 3.5. Cơ cấu tải

Gọi pᵢ là tỷ trọng của nhóm công việc i trong tổng số đơn vị; tổng các tỷ trọng bằng 1. Nếu tổng tốc độ đến là λ, tốc độ của nhóm i xấp xỉ:

**λᵢ = λ × pᵢ**

Ví dụ, tổng tải là 200 yêu cầu/giây, trong đó 70% là đọc, 25% là ghi và 5% là xuất dữ liệu. Tốc độ tương ứng là 140, 50 và 10 yêu cầu/giây. Nếu tỷ trọng xuất dữ liệu tăng lên, mức tiêu thụ tài nguyên có thể tăng mạnh dù tổng số yêu cầu vẫn là 200/giây.

Vì vậy, mô hình tải cần lưu cả tổng tốc độ lẫn tỷ trọng từng nhóm. Một con số trung bình duy nhất không đủ để dự báo khi cơ cấu công việc thay đổi.

## 4. Chọn mô hình tải phù hợp

Mô hình tải mô tả cách công việc xuất hiện và được đưa vào hệ thống theo thời gian. Mô hình phù hợp phụ thuộc vào cách dịch vụ nhận việc trong thực tế.

### 4.1. Tải mở

Trong **mô hình tải mở** (open workload), công việc đến theo lịch hoặc tốc độ được đặt trước, độc lập với việc công việc trước đã hoàn tất hay chưa. Ví dụ: hệ thống nhận 300 yêu cầu/giây từ người dùng bên ngoài, kể cả khi độ trễ đang tăng.

Mô hình này phù hợp với API công khai, webhook, hệ thống nhận sự kiện và các luồng có tốc độ đến do nguồn bên ngoài quyết định. Nó giúp kiểm tra liệu dịch vụ có duy trì được tốc độ đến dự kiến hay hàng đợi bắt đầu tăng khi năng lực xử lý bị giới hạn.

Khi kiểm thử tải mở, cần xác định hành vi khi quá tải: từ chối sớm, trả lỗi, đưa vào hàng đợi hay áp dụng backpressure. Nếu công cụ tạo tải tự giảm tốc khi dịch vụ chậm, bài kiểm thử có thể vô tình che giấu điểm nghẽn.

### 4.2. Tải đóng

Trong **mô hình tải đóng** (closed workload), một số lượng người dùng hoặc worker cố định lặp lại chu trình: gửi công việc, chờ hoàn tất rồi mới gửi công việc tiếp theo. Tốc độ phát sinh vì vậy phụ thuộc vào độ trễ phản hồi.

Mô hình này phù hợp với nhóm worker cố định, tác vụ nội bộ hoặc ứng dụng có số phiên hoạt động giới hạn. Nó hữu ích để quan sát hành vi của một tập client đồng thời cố định.

Tải đóng có thể che giấu tình trạng quá tải của dịch vụ: khi phản hồi chậm, client tự gửi ít yêu cầu hơn, khiến tốc độ đến giảm theo. Vì thế, không nên chỉ dùng tải đóng để kết luận dịch vụ chịu được một tốc độ yêu cầu/giây cố định.

### 4.3. Tải theo lô và tải theo luồng

**Tải theo lô (batch)** thường có số bản ghi hoặc tệp xác định, thời điểm bắt đầu và hạn hoàn thành. Mô hình cần nêu kích thước lô, số worker, kích thước mỗi phần, số lần thử lại và mức tài nguyên được phép dùng song song.

**Tải theo luồng (stream)** liên tục nhận sự kiện. Mô hình cần nêu số sự kiện/giây, kích thước message, số partition, số consumer, độ trễ xử lý và giới hạn backlog. Đối với stream, tốc độ xử lý thấp hơn tốc độ đến trong thời gian dài sẽ làm backlog tăng; chỉ đo CPU tại một thời điểm có thể không phát hiện sớm vấn đề này.

Một dịch vụ có thể cần kết hợp nhiều mô hình: API mở nhận yêu cầu, hàng đợi chuyển công việc sang worker đóng, còn tác vụ xuất dữ liệu chạy theo batch. Hãy mô hình hóa từng ranh giới và mối liên hệ giữa chúng.

## 5. Mô tả nhu cầu tài nguyên trên mỗi đơn vị công việc

Sau khi phân nhóm tải, hãy đo lượng tài nguyên mà một đơn vị của từng nhóm tiêu thụ. Có thể biểu diễn bằng một vector nhu cầu:

| Tài nguyên | Đại lượng nên đo | Câu hỏi vận hành |
|---|---|---|
| CPU | CPU time trên mỗi đơn vị, theo milliseconds hoặc CPU-seconds | Một công việc cần bao nhiêu thời gian CPU thực sự? |
| Heap | Số byte cấp phát, bộ nhớ sống và thời gian tồn tại của đối tượng | Công việc tạo bao nhiêu rác và giữ lại bao nhiêu dữ liệu? |
| Off-heap/native | Direct memory, native allocation, buffer đang sử dụng | Có bộ nhớ ngoài heap nào tăng theo số phiên hoặc payload không? |
| Thread | Thời gian chiếm thread, số thread hoạt động và thời gian chờ | Công việc có giữ thread trong lúc chờ I/O không? |
| File và socket | Số descriptor hoặc kết nối đồng thời, thời gian mở | Mỗi công việc mở bao nhiêu tài nguyên và giữ trong bao lâu? |
| Connection pool | Thời gian mượn kết nối, số lease đồng thời, thời gian chờ pool | Pool có đủ năng lực và có bị giữ kết nối quá lâu không? |
| I/O và network | Byte, số thao tác, thời gian chờ đọc/ghi trên mỗi đơn vị | Công việc bị giới hạn bởi băng thông hay độ trễ I/O? |
| Buffer và queue | Byte đang giữ, số phần tử, tuổi phần tử và thời gian tồn tại | Backlog có tăng và giữ dữ liệu quá lâu không? |

Phân biệt **lượng cấp phát** với **lượng bộ nhớ đang giữ**. Ví dụ, cấp phát 30 KB cho mỗi yêu cầu ở tốc độ 200 yêu cầu/giây tương đương khoảng 6 MB dữ liệu được cấp phát mỗi giây. Con số 6 MB/s không có nghĩa heap cần thêm 6 MB cố định mỗi giây: đối tượng có thể được thu hồi nhanh, hoặc một phần có thể sống lâu và tích lũy. Muốn lập ngân sách heap, phải quan sát cả tốc độ cấp phát, heap sau GC, tập đối tượng sống và thời gian giữ tham chiếu.

Tương tự, số thread không bằng số request đồng thời. Một request chờ cơ sở dữ liệu có thể giữ một thread trong mô hình blocking, nhưng ở kiến trúc non-blocking, nhiều request có thể chờ trên một số ít event-loop thread. Đo thời gian chiếm thread và độ sâu hàng đợi sẽ có ích hơn việc chỉ đếm thread.

### 5.1. Ước tính tải CPU

Gọi DCPU là CPU-seconds cần cho một đơn vị công việc. Với tốc độ λ đơn vị/giây, số lõi CPU trung bình cần cho phần công việc đó có thể ước tính:

**CPU cores trung bình ≈ λ × DCPU**

Ví dụ, một nhóm yêu cầu đến với tốc độ 200 yêu cầu/giây và mỗi yêu cầu tiêu thụ trung bình 8 ms CPU:

200 × 0,008 = **1,6 CPU core** ở mức tải đó.

Đây là nhu cầu CPU trung bình của phần công việc được đo, không phải cấu hình máy cuối cùng. Khi lập ngân sách cần tính thêm runtime, GC, tác vụ nền, sidecar, phần việc ngoài phạm vi đo và mức dự phòng. Nếu đặt mục tiêu sử dụng CPU tối đa 65%, nhu cầu 1,6 core tương ứng khoảng 1,6 / 0,65 = 2,46 core công suất khả dụng trước khi cộng các phần chi phí khác.

Không dùng thời gian phản hồi thay cho CPU time. Một yêu cầu mất 300 ms nhưng chờ cơ sở dữ liệu 250 ms có thể chỉ dùng vài milliseconds CPU. CPU time cần được đo bằng profiler hoặc số liệu runtime phù hợp.

### 5.2. Ước tính tài nguyên đồng thời

Với tài nguyên được giữ trong một khoảng thời gian, định luật Little có thể giúp ước tính số lượng trung bình đang được sử dụng. Ví dụ, nếu dịch vụ mượn kết nối cơ sở dữ liệu 50 lần/giây và mỗi lần giữ kết nối trung bình 40 ms, số kết nối đang được mượn trung bình là:

50 × 0,040 = **2 kết nối**.

Đây không phải khuyến nghị cấu hình pool chỉ có hai kết nối. Pool còn chịu ảnh hưởng của burst, độ lệch giữa các giao dịch, các luồng công việc khác, thời gian chờ, timeout và yêu cầu độ trễ. Cần đo phân vị thời gian mượn kết nối, số lease đồng thời và thời gian chờ pool trong tải đỉnh.

Đối với socket, file descriptor, buffer hoặc thread bị chiếm dụng, có thể áp dụng cách nghĩ tương tự: tốc độ bắt đầu sử dụng nhân với thời gian giữ trung bình cho biết mức sử dụng trung bình. Sau đó cần kiểm tra phân bố, đỉnh đồng thời và giới hạn an toàn.

### 5.3. Tính nhu cầu theo cơ cấu tải

Giả sử nhóm i chiếm tỷ trọng pᵢ và tiêu thụ trung bình dᵢ đơn vị tài nguyên cho mỗi công việc. Nhu cầu trung bình trên một công việc của toàn dịch vụ là:

**D̄ = Σ(pᵢ × dᵢ)**

Với tổng tốc độ λ, tải tài nguyên tương ứng xấp xỉ:

**Tải tài nguyên = λ × D̄**

Phép tính này chỉ hữu ích khi các nhóm được đo trên cùng một ranh giới, cùng đơn vị và trong điều kiện tương đương. Nếu một nhóm dùng CPU milliseconds còn nhóm khác dùng wall-clock milliseconds, không được cộng trực tiếp hai đại lượng đó.

## 6. Ví dụ: xây dựng mô hình tải cho một dịch vụ API

Giả sử một dịch vụ có ba nhóm công việc:

| Nhóm | Đơn vị công việc | Tốc độ quan sát | CPU trung bình mỗi đơn vị | Đặc điểm khác |
|---|---|---:|---:|---|
| Tra cứu danh mục | Một yêu cầu tra cứu | 120 yêu cầu/giây | 4 ms | Chủ yếu đọc cache, payload nhỏ |
| Tạo đơn hàng | Một yêu cầu tạo đơn | 20 yêu cầu/giây | 18 ms | Mượn kết nối DB trung bình 60 ms |
| Xuất báo cáo | Một yêu cầu xuất báo cáo | 1 báo cáo/giây | 0,7 giây | Tạo bộ dữ liệu tạm lớn, giới hạn đồng thời |

Các con số trên là dữ liệu giả định để minh họa cách lập mô hình, không phải định mức mặc định cho mọi hệ thống.

**Bước 1 — Tính cơ cấu tải.** Tổng tốc độ của hai nhóm API ngắn là 140 yêu cầu/giây; báo cáo được theo dõi riêng vì một báo cáo không tương đương một yêu cầu đọc nhỏ. Trong phần API ngắn, tra cứu chiếm 120/140, xấp xỉ 85,7%; tạo đơn chiếm 14,3%.

**Bước 2 — Ước tính CPU trung bình.**

- Tra cứu: 120 × 0,004 = 0,48 core.
- Tạo đơn: 20 × 0,018 = 0,36 core.
- Xuất báo cáo: 1 × 0,7 = 0,70 core.
- Tổng phần công việc được đo: 0,48 + 0,36 + 0,70 = **1,54 core**.

Nếu tốc độ tra cứu và tạo đơn tăng gấp đôi, còn báo cáo giữ nguyên một báo cáo/giây, nhu cầu CPU ước tính là 0,96 + 0,72 + 0,70 = **2,38 core**. Khi chuyển thành cấu hình, cần cộng thêm chi phí runtime, GC, tác vụ nền và headroom theo mục tiêu vận hành.

**Bước 3 — Ước tính số kết nối DB trung bình cho tạo đơn.**

20 lần tạo đơn/giây × 0,060 giây giữ kết nối = **1,2 kết nối đang được mượn trung bình**. Khi tải tạo đơn tăng gấp đôi, giá trị trung bình ước tính thành 2,4. Kết quả này giúp kiểm tra tính hợp lý của số liệu pool; nó chưa đủ để quyết định pool size vì cần xem burst, thời gian giữ kết nối ở p95/p99 và các nhóm dùng chung pool.

**Bước 4 — Đặt giới hạn riêng cho báo cáo.** Báo cáo có CPU time và bộ nhớ tạm lớn hơn nhiều so với tra cứu. Nếu cho phép quá nhiều báo cáo chạy cùng lúc, heap, direct buffer hoặc I/O có thể cạn trước khi CPU tổng thể đạt ngưỡng. Nên đặt giới hạn đồng thời, giới hạn kích thước đầu vào, timeout và chính sách xếp hàng riêng cho nhóm này.

**Bước 5 — Kiểm chứng bằng tải hỗn hợp.** Bài kiểm thử nên phát sinh đồng thời ba nhóm theo tỷ trọng dự kiến, sau đó thay đổi riêng tốc độ báo cáo, kích thước dữ liệu và tốc độ API để quan sát tác động. Cần ghi nhận throughput, độ trễ theo nhóm, CPU time, heap sau GC, allocation rate, số kết nối đang mượn, thời gian chờ pool và độ sâu hàng đợi.

## 7. Chuyển mô hình thành kịch bản đo và kiểm thử

Một mô hình tải dùng được phải mô tả cả tình huống thường ngày lẫn các tình huống có thể làm thay đổi quyết định tài nguyên.

| Kịch bản | Cách tạo tải | Mục đích |
|---|---|---|
| Tải nền | Tốc độ và cơ cấu thường gặp | Xác định mức tiêu thụ bình thường |
| Tải đỉnh | Tốc độ cao nhất dự kiến trong khoảng đủ dài | Kiểm tra năng lực xử lý liên tục |
| Burst | Tăng tốc độ nhanh trong thời gian ngắn | Kiểm tra queue, pool, buffer và khả năng phục hồi |
| Tăng trưởng | Tăng tải theo các nấc có kiểm soát | Xác định điểm bắt đầu suy giảm |
| Thay đổi cơ cấu | Giữ tổng tốc độ nhưng tăng tỷ trọng nhóm nặng | Kiểm tra tác động của workload mix |
| Payload lớn | Tăng kích thước đầu vào hoặc đầu ra | Đánh giá heap, off-heap, network và I/O |
| Tải kéo dài | Duy trì tải trong thời gian đủ dài | Phát hiện rò rỉ, tích lũy backlog và suy giảm theo thời gian |
| Phục hồi | Giảm tải sau burst hoặc sau khi phụ thuộc ngoài hoạt động lại | Kiểm tra khả năng xả queue và thu hồi tài nguyên |

Đối với từng kịch bản, hãy ghi rõ:

1. Tốc độ đến theo thời gian và tỷ trọng từng nhóm.
2. Số client, worker hoặc partition tham gia.
3. Kích thước dữ liệu và phân bố kích thước.
4. Timeout, retry, giới hạn đồng thời và hành vi khi quá tải.
5. Thời gian chạy, giai đoạn làm nóng và điều kiện kết thúc.
6. Chỉ số tài nguyên, throughput, độ trễ và lỗi cần thu thập.

Trong bài kiểm thử tải mở, xác nhận công cụ tạo tải thực sự duy trì được tốc độ phát sinh đã cấu hình. Trong bài kiểm thử tải đóng, ghi nhận số client đồng thời và thời gian chờ của client. Không so sánh kết quả của hai loại bài kiểm thử như thể chúng có cùng điều kiện phát sinh tải.

## 8. Quy trình thực tế để lập mô hình tải

Có thể áp dụng quy trình sau cho từng dịch vụ:

**1. Vẽ ranh giới xử lý.** Xác định nơi công việc đi vào, các bước chính, phụ thuộc ngoài và điều kiện được xem là hoàn tất. Với luồng bất đồng bộ, đánh dấu cả thời điểm nhận message và thời điểm xác nhận kết quả.

**2. Liệt kê đơn vị và nhóm công việc.** Bắt đầu từ các luồng nghiệp vụ chính. Tách nhóm khi có khác biệt đáng kể về chi phí, kích thước dữ liệu, thời gian giữ tài nguyên hoặc SLO.

**3. Định nghĩa chỉ số đếm.** Thống nhất cách đếm công việc logic, lượt thử, thành công, lỗi, từ chối và backlog. Đặt cùng một ranh giới đo cho các chỉ số sẽ dùng chung trong phép tính.

**4. Đo tải thực tế.** Thu thập tốc độ đến, throughput, độ đồng thời, latency trung bình và phân vị, payload, queue depth, retry cùng tỷ trọng các nhóm. Quan sát theo thời gian để nhận diện giờ cao điểm, burst và thay đổi cơ cấu.

**5. Đo chi phí trên mỗi đơn vị.** Kết hợp metrics, tracing và profiling để đo CPU time, allocation, bộ nhớ sống, thời gian giữ thread, kết nối, socket và buffer. Gắn dữ liệu với nhóm công việc nhưng tránh đưa ID người dùng, request ID hoặc giá trị có độ phân biệt cao vào nhãn metric.

**6. Tạo mô hình định lượng.** Tính tốc độ theo nhóm, độ đồng thời trung bình, nhu cầu CPU và các tài nguyên bị giữ theo thời gian. Ghi rõ giả định, đơn vị, cửa sổ đo và phần chi phí chưa được phân bổ.

**7. Kiểm thử và hiệu chỉnh.** Chạy các kịch bản nền, đỉnh, burst, thay đổi cơ cấu và tải kéo dài. So sánh dự báo với số đo. Nếu sai lệch lớn, kiểm tra lại ranh giới công việc, phân nhóm, dữ liệu đầu vào, retry và chi phí nền.

**8. Chuyển thành ngân sách và giới hạn.** Dùng kết quả đã kiểm chứng để đặt headroom, giới hạn worker, pool, queue, payload và timeout. Nêu rõ ngưỡng nào kích hoạt từ chối sớm, backpressure, giảm tải hoặc cảnh báo.

## 9. Những sai lầm thường gặp

- **Chỉ đếm request/giây:** bỏ qua payload, cơ cấu công việc, thời gian xử lý và độ đồng thời.
- **Gộp công việc nhẹ và nặng:** giá trị trung bình che khuất nhóm gây áp lực lên heap, CPU hoặc connection pool.
- **Nhầm latency với CPU time:** thời gian chờ I/O không đồng nghĩa CPU đang bận.
- **Dùng p95 thay cho trung bình trong định luật Little:** làm sai phép ước tính số lượng trung bình trong hệ thống.
- **Bỏ qua retry và từ chối:** không nhìn thấy tải thực tế mà runtime phải xử lý.
- **Chỉ kiểm thử tải đóng cho API bên ngoài:** client tự giảm tốc khi phản hồi chậm, khiến bài kiểm thử đánh giá thấp áp lực tải đến.
- **Chỉ đo trung bình:** bỏ qua burst, phân vị đuôi, backlog và thời gian giữ tài nguyên dài.
- **Coi allocation rate là dung lượng heap cần thiết:** không phân biệt đối tượng tạm với bộ nhớ sống.
- **Coi giá trị trung bình là cấu hình giới hạn:** pool, thread và socket còn cần xét burst, phân bố và mức dự phòng.

## 10. Checklist trước khi lập ngân sách tài nguyên

- [ ] Mỗi luồng nghiệp vụ quan trọng có một đơn vị công việc được định nghĩa.
- [ ] Ranh giới bắt đầu, kết thúc và trạng thái công việc đã thống nhất.
- [ ] Công việc nhẹ, nặng, batch, stream và tác vụ dài được phân nhóm phù hợp.
- [ ] Có số liệu tốc độ đến, throughput, độ đồng thời, latency và kích thước dữ liệu.
- [ ] Có tỷ trọng của từng nhóm và các kịch bản thay đổi cơ cấu tải.
- [ ] Đã chọn mô hình tải mở, tải đóng, batch hoặc stream đúng với nguồn tải thực tế.
- [ ] Đã đo chi phí CPU, heap, off-heap, thread, socket, file, connection pool và buffer liên quan.
- [ ] Đã phân biệt tài nguyên cấp phát với tài nguyên đang giữ.
- [ ] Các phép tính dùng cùng ranh giới và đơn vị; giả định được ghi rõ.
- [ ] Mô hình đã được đối chiếu với tải nền, tải đỉnh, burst và tải kéo dài.
- [ ] Có giới hạn, timeout, backpressure hoặc hành vi từ chối phù hợp với từng nhóm công việc.

Khi đơn vị công việc và mô hình tải được xác định rõ, số liệu runtime có thể được diễn giải theo nguyên nhân: tải tăng ở nhóm nào, mỗi đơn vị tiêu tốn thêm tài nguyên nào, tài nguyên nào bị giữ lâu và giới hạn nào sẽ bị chạm trước. Đây là nền tảng để đo lường và lập ngân sách tài nguyên có căn cứ cho CPU, bộ nhớ, thread, kết nối và các tài nguyên runtime khác.
