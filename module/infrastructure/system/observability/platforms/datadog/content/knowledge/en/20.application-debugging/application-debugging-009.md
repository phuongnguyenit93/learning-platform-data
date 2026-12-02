# Gỡ probe sau điều tra và kiểm chứng mức dùng tài nguyên

## 1. Mục tiêu học tập

Một probe tạm thời có thể trả lời câu hỏi rất nhanh, nhưng công việc điều tra chưa kết thúc ngay khi đã có dữ liệu. Bạn còn phải dừng phần thu không cần thiết, xác nhận thay đổi đã tới đúng process và đánh giá tài nguyên sau đó.

Nếu chỉ xóa một dòng cấu hình trên giao diện, bạn có thể bỏ sót instance chưa nhận thay đổi, probe khác cùng mục tiêu hoặc dữ liệu đang chờ gửi. Nếu chỉ nhìn CPU giảm, bạn có thể nhầm tác động của việc gỡ probe với traffic đang giảm.

Sau bài này, bạn có thể:

- Phân biệt vô hiệu hóa probe, xóa cấu hình, tắt capability và gỡ thành phần instrumentation.
- Xác nhận việc dừng thu trên nhiều process và trong môi trường có rollout hoặc autoscaling.
- Phân biệt dữ liệu được capture trước khi gỡ với dữ liệu mới phát sinh sau đó.
- So sánh CPU, bộ nhớ, GC, latency, throughput và lượng telemetry theo workload phù hợp.
- Điều tra trường hợp tài nguyên chưa về baseline mà không vội quy tất cả cho probe.
- Lưu lại kết luận, giới hạn và instrumentation chính thức cần bổ sung sau điều tra.

Cơ chế gỡ, trạng thái báo cáo và thời điểm có hiệu lực phụ thuộc loại probe, runtime, tracer cùng cấu hình Dynamic Instrumentation đang dùng trong Datadog. Bài mô tả các bước cần kiểm chứng, không khẳng định mọi runtime có cùng cách hoàn nguyên.

## 2. Gỡ probe là một phần của vòng đời điều tra

Một vòng đời quan sát động có thể là:

```mermaid
flowchart LR
    A[Câu hỏi và giả thuyết] --> B[Probe có phạm vi và giới hạn]
    B --> C[Thu dữ liệu]
    C --> D[Đủ bằng chứng hoặc cần dừng]
    D --> E[Vô hiệu hóa hoặc xóa theo cơ chế hỗ trợ]
    E --> F[Kiểm tra process và dữ liệu mới]
    F --> G[Đánh giá tài nguyên]
    G --> H[Ghi kết luận và thay đổi lâu dài]
```

Có nhiều lý do để kết thúc probe:

- Đã đủ dữ liệu xác nhận hoặc bác bỏ giả thuyết.
- Vị trí hoặc nội dung thu không hữu ích.
- Probe có dấu hiệu ảnh hưởng latency, bộ nhớ hoặc lượng dữ liệu.
- Phạm vi điều tra thay đổi, version cũ không còn phù hợp.
- Hết cửa sổ quan sát đã thống nhất.

Không cần giữ probe đến hết một thời hạn dài nếu câu hỏi đã được trả lời. Ngược lại, đừng xóa ngay mọi dữ liệu và ghi nhận điều tra trước khi lưu kết luận cần thiết; dữ liệu lịch sử và cấu hình probe có vòng đời khác nhau.

## 3. Bốn thao tác dễ bị gọi chung là “gỡ”

| Thao tác | Ý nghĩa cần xác nhận | Không tự đồng nghĩa với |
|---|---|---|
| Vô hiệu hóa probe | Yêu cầu probe không tiếp tục thu theo cơ chế hỗ trợ | Mọi process đã áp dụng ngay |
| Xóa cấu hình probe | Bỏ đối tượng cấu hình ở nguồn quản lý | Xóa toàn bộ dữ liệu lịch sử |
| Tắt capability Dynamic Instrumentation | Thay đổi khả năng nhận hoặc áp dụng quan sát động của process | Gỡ tracer hay tắt APM nói chung |
| Gỡ/nâng thành phần instrumentation | Thay đổi thư viện hoặc cách khởi động ứng dụng | Bước mặc định cần làm sau mọi cuộc điều tra |

Sau một điều tra thông thường, mục tiêu có thể chỉ là không còn probe tạm thời hoạt động. Không cần suy ra phải tháo Java tracer hoặc tắt mọi telemetry.

Việc tắt capability có thể cần restart hoặc thay đổi triển khai theo runtime. Chỉ thực hiện khi có mục tiêu rõ và hiểu tác động tới các probe khác. Không dùng nó như cách bỏ qua việc xác định probe nào còn tồn tại.

## 4. Kiểm kê trước khi dừng

Trước khi thay đổi, ghi lại phạm vi thực tế:

```text
Probe hoặc nhóm probe nào phục vụ cuộc điều tra?
Service / env / version nào được nhắm tới?
Method, line hoặc vị trí nào đang được quan sát?
Loại probe, điều kiện, rate và dữ liệu capture là gì?
Có bao nhiêu process hoặc nhóm workload liên quan?
Ai sở hữu probe và câu hỏi nào còn chưa trả lời?
Có probe khác tại cùng vị trí không?
```

Một phiên điều tra có thể tạo vài probe thử nghiệm rồi chỉ dùng một probe cuối. Nếu chỉ nhớ probe cuối, các probe thử có thể bị bỏ lại. Cùng một method còn có thể được người khác quan sát cho một mục tiêu khác.

Gỡ đúng phạm vi của mình hoặc phạm vi đã được giao. Không tắt toàn bộ tính năng của service khi chỉ cần dừng một điểm quan sát. Kiểm kê giúp tránh cả bỏ sót lẫn ảnh hưởng một cuộc điều tra còn hiệu lực.

Trong môi trường có cấu hình được quản lý từ nguồn khác, xác nhận nguồn trạng thái mong muốn. Một thay đổi thủ công có thể bị cơ chế đồng bộ đưa trở lại nếu nguồn quản lý vẫn khai báo probe đó.

## 5. Giữ kết luận trước khi bỏ cấu hình

Ghi lại những gì đã học được:

- Câu hỏi ban đầu và phiên bản ứng dụng được quan sát.
- Vị trí probe cùng điều kiện đã dùng.
- Dữ liệu nào xác nhận hoặc bác bỏ giả thuyết.
- Liên hệ với traces, logs và metrics phù hợp.
- Điều còn chưa chứng minh.
- Sửa lỗi hoặc thay đổi instrumentation lâu dài cần làm.

Không cần giữ bản sao payload nhạy cảm để chứng minh kết luận. Dùng tham chiếu được phép, mô tả trạng thái và dữ liệu tối thiểu phù hợp với chính sách truy cập/lưu giữ.

Nếu một thông tin thu từ probe đã trở thành điều kiện vận hành thường xuyên, hãy cân nhắc bổ sung log, metric hoặc span chính thức có thiết kế rõ. Không để quy trình phụ thuộc âm thầm vào một probe được tạo tạm trong sự cố.

## 6. Từ yêu cầu gỡ tới trạng thái ở process

Một mô hình kiểm chứng là:

```text
Yêu cầu vô hiệu hóa/xóa đã được chấp nhận
    → cấu hình mới được phân phối
    → các process liên quan nhận thay đổi
    → instrumentation được xử lý theo cơ chế runtime
    → không còn capture mới từ probe đó
```

Đây là mô hình khái niệm, không phải tên trạng thái chính xác trong mọi giao diện Datadog. Cần đọc trạng thái và dữ liệu chẩn đoán được hỗ trợ của đúng triển khai.

Độ trễ phân phối có thể khác giữa process. Một process mất kết nối hoặc version tracer khác có thể chưa phản ánh cùng trạng thái. Một cấu hình đã biến mất ở phía quản lý chưa đủ chứng minh toàn fleet đã dừng.

Cũng không nên tự sửa bytecode hoặc cấu trúc runtime để ép hoàn nguyên. Dùng cơ chế được hỗ trợ. Nếu cần thêm bước như thay cấu hình capability hoặc restart, xác định lý do và tác động theo môi trường, thay vì coi đó là bước bắt buộc cho mọi probe.

## 7. Xác nhận không còn capture mới

Có thể kết hợp ba lớp bằng chứng:

| Lớp | Ví dụ bằng chứng cần tìm |
|---|---|
| Trạng thái điều khiển | Probe đã vô hiệu hóa hoặc bị xóa theo nguồn quản lý |
| Trạng thái process | Process liên quan đã nhận và áp dụng thay đổi theo khả năng báo cáo |
| Hành vi sau thay đổi | Khi code đi qua, không còn dữ liệu capture mới của probe trong điều kiện kiểm chứng |

Không có dữ liệu mới khi không có traffic là bằng chứng yếu. Nếu phù hợp, dùng một số lần gọi lab có kiểm soát qua đúng code path; hoặc quan sát workload thật đủ để biết vị trí đó vẫn được thực thi.

Đối với điều kiện rất hiếm, việc không thấy capture không chứng minh probe đã dừng. Trạng thái process và cấu hình có vai trò quan trọng hơn trong trường hợp này.

Không mặc định có một bộ đếm tên cố định cho mọi runtime. Tìm bằng chứng từ khả năng chẩn đoán, trạng thái probe hoặc dữ liệu được hỗ trợ. Ghi rõ mức độ xác nhận nếu một phần fleet chưa quan sát được.

## 8. Dữ liệu gửi muộn khác capture mới

Sau khi gỡ, vẫn có thể thấy bản ghi xuất hiện. Cần tách thời gian code được quan sát với thời gian dữ liệu tới backend hoặc được truy vấn.

Timeline minh họa:

```text
10:00:00  capture A xảy ra
10:00:02  yêu cầu tắt probe
10:00:05  process áp dụng thay đổi
10:00:08  capture A xuất hiện ở nơi xem do gửi chậm
```

Trong ví dụ, bản ghi xuất hiện lúc 10:00:08 không chứng minh probe còn capture lúc đó. Cần xem timestamp sự kiện, process và thông tin liên quan.

Một bản ghi có thời gian capture sau khi process đã xác nhận áp dụng lại cần được kiểm tra thêm: có đúng probe không, clock/cửa sổ có rõ không, có process khác chưa gỡ không hoặc có cấu hình được đưa trở lại không?

Không dùng duy nhất thời gian ingestion để kết luận. Đồng thời, không quy mọi dữ liệu muộn cho buffer nếu chưa đối chiếu nguồn và thời gian thực tế.

## 9. Xóa probe không xóa dữ liệu đã lưu

Cấu hình thu thập và dữ liệu lịch sử là hai đối tượng khác nhau. Vô hiệu hóa hoặc xóa probe thường nhằm dừng quan sát tiếp theo theo cơ chế hỗ trợ; dữ liệu đã gửi vẫn theo chính sách lưu giữ và truy cập áp dụng.

Nếu cần quản lý dữ liệu đã thu, dùng cơ chế dữ liệu phù hợp với sản phẩm và chính sách tổ chức. Không tự xóa file buffer hoặc dữ liệu cục bộ của Agent như một bước dọn thông thường; cách đó có thể làm mất telemetry khác hoặc gây trạng thái khó chẩn đoán.

Gỡ probe cũng không tự hoàn tác mọi dữ liệu đã được log hoặc liên kết tới công cụ khác. Vì vậy việc chọn dữ liệu tối thiểu từ đầu vẫn quan trọng.

Trong báo cáo kết thúc, ghi rõ “đã dừng capture mới” và “dữ liệu lịch sử còn theo retention” khi phù hợp. Đừng dùng từ “đã dọn sạch” nếu phạm vi thực tế chỉ là xóa cấu hình.

## 10. Kiểm tra fleet có rollout và autoscaling

Một fleet có thể có process cũ, process mới, nhiều version và cấu hình không đồng nhất. Kiểm tra theo nhóm:

```text
Service/env:
Version ứng dụng:
Version tracer hoặc thành phần liên quan:
Nhóm instance/process:
Trạng thái nhận cấu hình:
Bằng chứng đã ngừng capture:
```

Sau thao tác gỡ, process mới được tạo phải nhận trạng thái mong muốn hiện tại theo cơ chế triển khai. Kiểm tra nguồn cấu hình không còn tái tạo probe và không có automation còn giữ nó.

Nếu process cũ đã chết, trạng thái cũ trong giao diện có thể chỉ là lịch sử; xác nhận vòng đời instance để tránh chờ một tiến trình không còn tồn tại. Ngược lại, một process còn phục vụ request nhưng chưa có trạng thái mới không nên bị bỏ qua chỉ vì phần lớn fleet đã gỡ.

Không suy ra toàn bộ fleet hoàn tất từ một pod đại diện nếu fleet có nhiều tổ hợp cấu hình. Chọn nhóm đại diện phù hợp hoặc ghi phạm vi chưa kiểm chứng.

## 11. Xây dựng ba giai đoạn so sánh tài nguyên

Nếu có dữ liệu, chia thành:

- **Trước probe:** baseline của workload và phiên bản phù hợp.
- **Trong khi probe hoạt động:** khoảng đã có bằng chứng probe thực sự áp dụng và có hit/capture.
- **Sau khi gỡ có hiệu lực:** khoảng các process đã áp dụng thay đổi, đủ ổn định để đánh giá.

Không chỉ dùng thời điểm bấm bật/tắt làm ranh giới thực thi. Phân phối cấu hình và dữ liệu trễ có thể làm mép cửa sổ lẫn nhau.

Giữ càng nhiều điều kiện tương đương càng tốt:

| Điều kiện | Vì sao quan trọng |
|---|---|
| Version/artifact | Code mới có thể tự thay đổi CPU hoặc allocation |
| Request mix | Endpoint và payload khác nhau dùng tài nguyên khác nhau |
| Throughput/concurrency | Tải khác làm tổng CPU và queue khác |
| Cache/warm-up | Process mới có hành vi khác process ổn định |
| Quota và số instance | Thay đổi năng lực làm tỷ lệ tài nguyên đổi |
| Dependency | Downstream chậm có thể giữ worker lâu hơn |
| Probe khác | Probe còn lại có thể tiếp tục tạo chi phí |

Nếu không có baseline trước probe, đừng tự tạo kết luận “đã về mức cũ”. Có thể xác nhận dừng thu, xem xu hướng sau gỡ và so với nhóm tương đương, đồng thời ghi rõ giới hạn.

## 12. Những tài nguyên cần theo dõi

Các tên dưới đây là nhóm khái niệm, không phải cam kết metric mặc định có cùng tên ở mọi integration.

| Nhóm | Câu hỏi kiểm chứng |
|---|---|
| Latency và tail latency | Đường xử lý bị quan sát có cải thiện hoặc còn bất thường không? |
| Lỗi và timeout | Có ảnh hưởng đến kết quả người dùng không? |
| Throughput | Số công việc hoàn tất có tương đương để so sánh không? |
| CPU process/container | Công việc kiểm tra, capture và serialize còn đáng kể không? |
| Heap và allocation | Lượng đối tượng tạm có giảm, bộ nhớ sống có ổn định không? |
| Non-heap/native/RSS | Bộ nhớ process rộng hơn heap thay đổi thế nào? |
| GC | Tần suất, thời gian hoặc pause có còn tăng không? |
| Queue/pool | Có backlog hoặc worker bị giữ do tác động trước đó không? |
| Network và telemetry | Dữ liệu capture mới và lượng gửi có giảm theo kỳ vọng không? |
| Buffer/storage nếu có | Có dữ liệu đang thoát dần hoặc lỗi gửi kéo dài không? |

Đọc nhiều góc nhìn cùng nhau. CPU ổn nhưng P99 tăng hoặc GC xấu hơn vẫn cần xem xét. Lượng telemetry giảm không đủ chứng minh ứng dụng hết overhead.

## 13. Chuẩn hóa tài nguyên theo workload

Giả sử ba khoảng có cùng phạm vi đo và workload tương đương:

| Giai đoạn | Throughput hoàn tất | CPU trung bình | Tỷ lệ CPU/throughput đơn giản |
|---|---:|---:|---:|
| Trước probe | 100 request/giây | 1 CPU-second/giây | 10 ms CPU/request |
| Trong probe | 100 request/giây | 1,25 CPU-seconds/giây | 12,5 ms CPU/request |
| Sau gỡ | 100 request/giây | 1,02 CPU-seconds/giây | 10,2 ms CPU/request |

Dữ liệu minh họa phù hợp với giả thuyết chi phí thêm đã giảm sau gỡ. Nó chưa phải chứng minh tuyệt đối nếu còn khác biệt workload, GC hoặc công việc nền.

Tỷ lệ trên là phép chuẩn hóa tổng hợp: CPU có thể gồm nhiều hoạt động ngoài request, và số request hoàn tất trong cửa sổ không phải luôn cùng tập công việc tiêu thụ CPU. Dùng cửa sổ ổn định và cùng phạm vi.

Nếu sau gỡ throughput giảm một nửa còn CPU giảm 20%, chỉ nhìn CPU tổng có thể gây hiểu nhầm. Phải xem request mix, tài nguyên trên đơn vị công việc và latency/lỗi cùng lúc.

Không có ngưỡng chênh lệch duy nhất phù hợp mọi dịch vụ. Đánh giá theo biến thiên baseline, yêu cầu vận hành và mức độ tin cậy của phép so sánh.

## 14. Vì sao bộ nhớ chưa giảm ngay?

Một probe có thể tạo đối tượng tạm, buffer hoặc dữ liệu phục vụ instrumentation. Khi dừng capture, không phải mọi loại số đo bộ nhớ đều giảm ngay lập tức.

Cần phân biệt:

- Bytes được cấp phát trong một khoảng.
- Bộ nhớ heap đang sử dụng.
- Bộ nhớ còn sống sau các chu kỳ thu gom phù hợp.
- Dung lượng heap/runtime đang giữ.
- RSS hoặc bộ nhớ process nhìn từ hệ điều hành.

Allocator hoặc runtime có thể giữ vùng nhớ để dùng lại. Vì vậy RSS chưa về ngay baseline không đủ kết luận còn probe hoạt động hoặc có leak. Ngược lại, cũng không được bỏ qua xu hướng live memory tăng kéo dài chỉ vì “runtime thường giữ bộ nhớ”.

Xem allocation, GC, heap và RSS theo thời gian, cùng workload. Không ép GC hoặc restart chỉ để làm biểu đồ giảm trước khi hiểu nguyên nhân; những thao tác đó có thể làm thay đổi trạng thái ứng dụng và che mất bằng chứng.

Nếu dữ liệu cho thấy retention bất thường, tiếp tục bằng công cụ bộ nhớ phù hợp và giới hạn đã xác định. Allocation profile chỉ cho nơi tạo đối tượng theo phạm vi thu, chưa tự chứng minh đối tượng nào đang bị giữ.

## 15. Backlog và dữ liệu đang thoát dần

Sau khi gỡ probe, một số ảnh hưởng có thể cần thời gian để hệ thống ổn định:

```text
Buffer telemetry còn dữ liệu cũ cần gửi.
Queue ứng dụng còn tác vụ đã bị chậm trước đó.
Các request timeout vẫn để lại công việc downstream.
GC hoặc cache đang ở trạng thái khác baseline.
```

Những yếu tố này là giả thuyết cần kiểm tra, không phải lý do mặc định để chờ vô hạn. Theo dõi xu hướng, trạng thái buffer/queue và lỗi gửi trong phạm vi dữ liệu hỗ trợ.

Nếu capture mới đã dừng nhưng network vẫn cao, xác định nguồn lưu lượng: dữ liệu cũ, probe khác, logs hoặc một workload khác. Không tự quy mọi byte còn lại cho Dynamic Instrumentation.

Nếu queue không giảm dù throughput mới bình thường, kiểm tra năng lực xử lý và công việc quá hạn. Gỡ probe không tự hủy mọi tác vụ đã được tạo hoặc giải quyết một bottleneck vốn đã tồn tại.

## 16. Dùng traces và profiles để hỗ trợ kiểm chứng

APM giúp xem đường xử lý từng bị probe tác động còn có duration bất thường không. Continuous Profiler có thể giúp tìm phần CPU hoặc allocation liên quan nếu có đủ dữ liệu và loại profile phù hợp.

Tuy nhiên:

- Không thấy frame instrumentation trong profile không chứng minh chi phí bằng không.
- Stack có thể được gộp, thiếu symbol hoặc quá ngắn để được lấy mẫu.
- Profile process có cả workload khác.
- Một trace sau gỡ nhanh hơn có thể do request đơn giản hơn hoặc dependency đã hồi phục.

Dùng profiles như bằng chứng bổ sung cùng metrics và trạng thái process. Chọn service/env/version, thời gian và workload nhất quán. Đừng chỉ so chiều rộng tương đối của một frame mà bỏ qua tổng tài nguyên.

Nếu một nhánh giảm từ 20% xuống 5%, cần biết tổng CPU hoặc trọng số đã đổi thế nào. Phần trăm nhỏ hơn không tự có nghĩa chi phí tuyệt đối nhỏ hơn.

## 17. Tình huống: gỡ một probe nhưng CPU vẫn cao

Một service có ba probe phục vụ cùng cuộc điều tra. Người vận hành xóa probe mới nhất rồi thấy CPU chưa giảm.

Kiểm kê cho thấy:

1. Một probe cũ vẫn capture ở method rất nóng.
2. Một nhóm instance chưa nhận trạng thái mới.
3. Traffic trong khoảng sau gỡ tăng.
4. Một background job cũng bắt đầu cùng thời điểm.

Có nhiều yếu tố cần tách. Không thể từ CPU chưa giảm kết luận thao tác xóa không hoạt động. Cũng không thể từ một probe đã xóa kết luận toàn bộ quan sát tạm đã dừng.

Hướng xử lý là kiểm kê đúng phạm vi, xác nhận từng nhóm process, so sánh theo workload và xem công việc nền. Nếu còn probe thuộc mục tiêu khác, ghi nó là điều kiện so sánh thay vì tự gỡ.

## 18. Tình huống: UI không còn probe nhưng vẫn có bản ghi

Một probe bị xóa khỏi nguồn quản lý. Vài phút sau vẫn thấy dữ liệu liên quan. Có ba giả thuyết chính cần phân biệt:

- Bản ghi đã capture trước đó, nay mới được gửi hoặc truy vấn thấy.
- Một process chưa nhận thay đổi vẫn capture mới.
- Cấu hình khác hoặc probe khác tạo dữ liệu tương tự.

Bắt đầu bằng định danh probe nếu có, service/env/version, process và timestamp. Đối chiếu thời điểm process nhận thay đổi, không chỉ thời điểm xóa ở giao diện.

Nếu dữ liệu thuộc trước khi gỡ, ghi rõ đó là dữ liệu lịch sử đến muộn. Nếu có capture mới sau hiệu lực đã xác nhận, thu thập thông tin chẩn đoán phù hợp và kiểm tra cấu hình/tracer theo cơ chế hỗ trợ.

Không xử lý bằng cách xóa hàng loạt logs, buffer hoặc tắt APM. Những thao tác đó không trả lời nguyên nhân và có thể làm mất bằng chứng khác.

## 19. Tình huống: CPU giảm nhưng chưa thể kết luận thành công

Sau khi gỡ probe, CPU giảm từ 70% xuống 40%. Người vận hành muốn kết luận overhead đã hết. Tuy nhiên cùng thời điểm, hệ thống scale out và traffic trên mỗi instance giảm mạnh.

Dữ liệu cần xem thêm:

```text
Tổng số instance và CPU toàn service.
Quota và cách chuẩn hóa phần trăm.
Throughput trên instance và toàn service.
Request mix cùng kích thước dữ liệu.
Latency, lỗi và kết quả nghiệp vụ.
Trạng thái capture mới của probe.
```

Có thể việc gỡ đã giúp, nhưng CPU per-instance giảm còn do chia tải. Kết luận hợp lý phải nói mức bằng chứng: đã xác nhận dừng capture, tài nguyên đang ổn định, nhưng tác động CPU riêng của probe chưa được tách hoàn toàn.

Báo cáo giới hạn rõ tốt hơn một con số chính xác nhưng quy sai nguyên nhân.

## 20. Khi tài nguyên còn bất thường

Nếu đã xác nhận probe dừng nhưng tài nguyên vẫn khác baseline, tiếp tục điều tra theo bằng chứng:

1. Kiểm tra probe khác và phạm vi process chưa đồng nhất.
2. Xem traffic, version, quota và dependency có đổi không.
3. Kiểm tra backlog hoặc dữ liệu cũ đang thoát.
4. Đối chiếu allocation, GC, heap/RSS và profile phù hợp.
5. Xem runtime/tracer có thông tin chẩn đoán hoặc giới hạn hoàn nguyên liên quan không.
6. Chọn bước xử lý được hỗ trợ, ghi rõ tác động và cách kiểm chứng.

Một số tình huống có thể cần thay cấu hình hoặc restart theo quy trình vận hành, nhưng đó là quyết định có căn cứ, không phải bước dọn mặc định. Nếu restart được dùng, phân biệt tác động của restart, warm-up và việc gỡ probe khi đánh giá sau đó.

Đừng kết luận “không có overhead” chỉ vì không còn cách quan sát chi tiết. Có thể kết luận hẹp hơn: không còn capture mới theo bằng chứng hiện có, các chỉ số người dùng trong giới hạn, và phần chênh lệch tài nguyên vẫn cần điều tra.

## 21. Bài thực hành đóng một phiên quan sát

Dùng lab với dữ liệu giả, một probe nhỏ và tải giới hạn. Giữ cùng version cùng request mix để dễ đối chiếu.

Thực hiện:

1. Ghi baseline CPU, bộ nhớ/GC, latency, lỗi và throughput trong khoảng ổn định.
2. Bật probe theo điều kiện và giới hạn nhỏ, xác nhận thực sự có capture.
3. Ghi thời điểm có hiệu lực và dữ liệu đại diện.
4. Khi đủ bằng chứng, vô hiệu hóa hoặc xóa theo cơ chế hỗ trợ.
5. Xác nhận process nhận thay đổi; gửi một số case qua đúng code path nếu phù hợp.
6. Kiểm tra không còn capture mới, đồng thời phân biệt dữ liệu đến trễ.
7. Quan sát một khoảng sau gỡ với workload tương đương.
8. So sánh tài nguyên và ghi khác biệt còn lại.
9. Kiểm tra không còn probe thử nghiệm khác của phiên lab.

Không cần tạo overhead lớn để bài thực hành có ý nghĩa. Nếu chênh lệch tài nguyên nhỏ hơn độ biến thiên, ghi “chưa tách được ảnh hưởng trong phép đo này”. Việc xác nhận vòng đời probe vẫn có thể hoàn thành.

## 22. Mẫu báo cáo kết thúc điều tra

```text
Câu hỏi và kết luận:
Service / env / version:
Probe hoặc nhóm probe thuộc phiên điều tra:
Phạm vi process/instance:

Dừng thu:
Thao tác và thời điểm yêu cầu:
Nguồn cấu hình mong muốn:
Bằng chứng process đã áp dụng:
Bằng chứng không còn capture mới:
Process chưa xác nhận nếu có:
Dữ liệu đến trễ/historic được phân biệt thế nào:

Tài nguyên:
Baseline / during / after và ranh giới có hiệu lực:
Throughput, request mix, quota và số instance:
CPU và cách chuẩn hóa:
Heap / allocation / GC / RSS:
Latency / lỗi / kết quả nghiệp vụ:
Queue, network hoặc buffer liên quan:
Probe/workload khác còn tác động:

Kết thúc:
Dữ liệu lịch sử theo chính sách nào:
Instrumentation chính thức cần bổ sung:
Việc còn tồn tại và người phụ trách:
Giới hạn của phép so sánh:
```

Mẫu này tách trạng thái cấu hình, hành vi capture và tác động tài nguyên. Một phần hoàn tất không nên che phần còn chưa có đủ bằng chứng.

## 23. Câu hỏi tự kiểm tra

1. Xóa probe ở giao diện có đủ chứng minh mọi process đã dừng capture không?
2. Vô hiệu hóa probe khác tắt capability và gỡ tracer như thế nào?
3. Vì sao cần kiểm kê cả các probe thử nghiệm cũ của một phiên điều tra?
4. Dữ liệu xuất hiện sau thao tác gỡ có những cách giải thích nào?
5. Cần xem timestamp nào để phân biệt capture mới với gửi muộn?
6. Không có dữ liệu mới trong lúc không có traffic là bằng chứng mạnh hay yếu?
7. Vì sao phải tách thời điểm yêu cầu gỡ với thời điểm process áp dụng?
8. CPU per-instance giảm sau scale out có đủ chứng minh overhead probe đã hết không?
9. Vì sao RSS chưa giảm ngay không tự chứng minh leak hoặc probe còn active?
10. Có thể dùng việc không thấy frame instrumentation trong CPU profile để kết luận chi phí bằng không không?
11. Nếu không có baseline, bạn nên giới hạn kết luận tài nguyên thế nào?
12. Khi nào thông tin thu từ probe nên được chuyển thành instrumentation chính thức?

Kết thúc một phiên quan sát cần ba bằng chứng riêng: cấu hình tạm đã được xử lý đúng phạm vi, capture mới đã dừng theo cơ chế được hỗ trợ và tài nguyên được đánh giá trong bối cảnh workload. Giữ rõ các bằng chứng cùng giới hạn giúp việc gỡ probe trở thành một bước vận hành có thể kiểm chứng.
