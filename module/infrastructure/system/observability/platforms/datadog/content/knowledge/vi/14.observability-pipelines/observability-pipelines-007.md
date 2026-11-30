# Buffer bộ nhớ, buffer đĩa và áp lực ngược

Trong Observability Pipelines, log có thể đến nhanh hơn tốc độ xử lý hoặc tốc độ gửi tới destination. Khi đó, dữ liệu cần chờ ở một vùng đệm gọi là **buffer**. Nếu phần chờ không còn chỗ và hệ thống hạn chế nhận thêm từ phía trước, hiện tượng đó là **áp lực ngược**, thường gọi là backpressure.

Bài này giúp bạn chọn giữa buffer bộ nhớ và buffer đĩa, tính khoảng thời gian dự phòng, hiểu hành vi khi buffer đầy và kiểm chứng luồng phục hồi. Tình huống xuyên suốt là một Worker nhận log ứng dụng rồi gửi tới một destination có lúc chậm hoặc gián đoạn.

Các dung lượng, tốc độ và ngưỡng trong bài là số minh họa. Chúng không phải cấu hình mặc định, dự báo hiệu năng hay lời hứa về thời gian chịu lỗi của Datadog.

## 1. Theo dõi luồng dữ liệu khi đầu ra chậm lại

Mô hình đơn giản:

```mermaid
flowchart LR
    A["Nguồn phát sinh"] --> B["Source"]
    B --> C["Processors"]
    C --> D["Buffer destination"]
    D --> E["Destination"]
    E --> F["Hệ thống đích"]
```

Khi đích hoạt động bình thường, các sự kiện đi qua luồng với thời gian chờ thấp. Khi đích gửi chậm hơn đầu vào, lượng tồn đọng tăng. Buffer hấp thụ chênh lệch này trong phạm vi dung lượng của nó.

Đối với Observability Pipelines, các thành phần có buffer nội bộ; buffer của destination là phần có thể cấu hình để hỗ trợ hấp thụ gián đoạn ở đầu ra. Backpressure có thể lan về source khi các vùng đệm không tiếp nhận thêm được. [Tài liệu Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/)

Ba câu hỏi vận hành cần tách riêng:

| Câu hỏi | Đại lượng cần xem |
|---|---|
| Đang tồn bao nhiêu dữ liệu? | Bytes hoặc số event trong buffer |
| Còn bao lâu trước khi đầy? | Dung lượng trống chia tốc độ tăng backlog |
| Sau khi đích phục hồi, bao lâu mới bắt kịp? | Backlog chia năng lực xả dư so với đầu vào |

Một buffer lớn có thể kéo dài thời gian trước khi đầy nhưng không làm destination nhanh hơn.

### Backlog khác mất dữ liệu

Khi log chưa xuất hiện ở đích, có thể nó đang chờ trong buffer. Khi một số log bị loại, buffer có thể không còn giữ chúng để gửi sau.

Vì vậy, cần phân biệt:

```text
Đã phát sinh
Đã vào source
Đang chờ xử lý hoặc gửi
Đã gửi tới destination
Đã được đích tiếp nhận
Đã bị loại hoặc không còn khả năng gửi lại
```

Chỉ nhìn một đồ thị Count ở đích không xác định được toàn bộ các trạng thái này.

## 2. Hiểu buffer ở từng vị trí

Không phải mọi vùng đệm trong pipeline đều là cùng một cấu hình.

| Vị trí | Vai trò chính | Cách tiếp cận |
|---|---|---|
| Source | Hấp thụ trao đổi dữ liệu ở đầu vào | Theo dõi mức sử dụng và hành vi của nguồn |
| Processor | Hỗ trợ chuyển giao giữa các bước xử lý | Xem thứ tự, tải xử lý và điểm nghẽn |
| Destination | Chờ trước khi gửi ra đích | Cấu hình loại, dung lượng và hành vi khi đầy |
| Hệ thống gửi phía trước | Có thể giữ dữ liệu khi Worker chưa nhận | Kiểm tra riêng theo Agent, queue hoặc ứng dụng |

Không cộng dung lượng ở mọi nơi rồi mặc nhiên gọi đó là một kho chung có thể dùng linh hoạt. Một vùng trống ở Worker khác không tự nhận được backlog đã ghi trên ổ đĩa của Worker đang lỗi.

Khi lập kế hoạch, xác định đơn vị chịu trách nhiệm:

```text
Pipeline nào?
Worker nào?
Destination component nào?
Loại buffer nào?
Dữ liệu vật lý nằm trên thiết bị hoặc volume nào?
Nguồn gửi phía trước có giữ lại được dữ liệu không?
```

Nếu chỉ biết “pipeline có 100 GB buffer” nhưng không biết số Worker và nơi lưu, rất khó dự đoán hậu quả khi một replica bị thay thế.

## 3. Buffer bộ nhớ phù hợp với mục tiêu nào?

Buffer bộ nhớ giữ dữ liệu trong tài nguyên RAM của tiến trình. Điểm đánh đổi cơ bản là hiệu năng và độ bền qua vòng đời Worker: dữ liệu trong memory buffer không được giữ qua restart như một buffer lưu bền trên đĩa. [Tài liệu Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#choosing-buffer-types)

Một quyết định dùng memory buffer có thể hợp lý khi:

- Chủ yếu cần làm mượt biến động ngắn.
- Luồng có thể chấp nhận mất phần đang chờ nếu Worker khởi động lại.
- Có một nguồn lưu bền phía trước và đã kiểm chứng cách gửi lại.
- Đội vận hành ưu tiên giới hạn độ trễ và tài nguyên theo một chính sách rõ.

Đây là các tiêu chí thiết kế, không phải mặc định mọi nguồn đều có cơ chế replay.

### Không cấp hết RAM cho buffer

Giả sử container Worker có memory limit 4 GiB. Đặt riêng memory buffer là 4 GiB không có nghĩa tiến trình vừa đủ.

Worker còn cần bộ nhớ cho:

```text
Cấu trúc event và metadata
Processor và các trạng thái xử lý
Batch đang được gửi
Kết nối mạng
Thư viện và tiến trình
Các buffer hoặc destination khác
```

Ví dụ kế hoạch lab có thể dành 1 GiB cho một destination buffer rồi quan sát mức dùng thực tế. Con số 1 GiB chỉ là lựa chọn thử, không phải tỷ lệ khuyến nghị chung cho mọi Worker.

Giới hạn buffer không thay thế việc theo dõi RSS, memory limit, restart và OOM. Khi tiến trình bị dừng do thiếu RAM, bản thân cơ chế buffer chưa chắc là thành phần duy nhất tạo áp lực bộ nhớ.

### Thêm destination có thể tăng nhu cầu tài nguyên

Một event được gửi tới nhiều đích có thể tạo nhiều phần dữ liệu đang chờ theo từng nhánh. Cần đánh giá bộ nhớ ở toàn Worker thay vì chỉ nhìn một buffer.

Hướng dẫn scaling của Datadog lưu ý nhu cầu bộ nhớ có thể tăng theo số destination và hoạt động batching. [Tài liệu Best Practices for Scaling](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/best_practices_for_scaling_observability_pipelines/)

## 4. Buffer đĩa tăng độ bền nhưng cần hạ tầng phù hợp

Disk buffer ghi dữ liệu vào trạng thái lưu trên đĩa, giúp giữ backlog qua những vòng đời Worker được hỗ trợ. Độ bền còn phụ thuộc volume và cách triển khai, không chỉ một lựa chọn trên giao diện.

Destination như Datadog Logs có tùy chọn chọn Memory hoặc Disk, đặt kích thước và hành vi khi đầy. Giới hạn dung lượng có thể khác theo phiên bản Worker, nên kiểm tra tài liệu và phiên bản đang chạy trước khi cấu hình. [Tài liệu Datadog Logs Destination](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/#buffering)

Các câu hỏi cần trả lời:

| Khía cạnh | Cần xác nhận |
|---|---|
| Vị trí | Dữ liệu buffer nằm ở thư mục hoặc volume nào? |
| Dung lượng | Không gian trống thực tế có đủ cho cấu hình không? |
| Hiệu năng | Ổ đĩa đáp ứng được ghi lúc lỗi và đọc lúc phục hồi không? |
| Vòng đời | Restart, thay container hoặc thay node có giữ storage không? |
| Quyền | Worker có thể đọc và ghi đường dẫn cần dùng không? |
| Khôi phục | Worker mới có gắn lại đúng dữ liệu buffer cũ không? |
| Dọn dẹp | Quy trình scale down hoặc xóa tài nguyên có xóa backlog không? |

Worker có data directory dùng cho trạng thái cục bộ, cấu hình bằng `DD_OP_DATA_DIR` theo hướng dẫn. Xác nhận mount và đường dẫn thực tế thay vì chỉ đặt tên một volume. [Tài liệu Advanced Worker Configurations](https://docs.datadoghq.com/observability_pipelines/configuration/install_the_worker/advanced_worker_configurations/#bootstrap-options)

### Disk buffer không phải một archive

Buffer phục vụ chuyển tiếp dữ liệu đang chờ. Archive phục vụ lưu và truy cập dữ liệu theo chính sách riêng.

Không nên:

- Dùng thư mục buffer như một nơi lưu lịch sử để người dùng truy vấn.
- Sao chép tùy ý các file buffer đang hoạt động rồi coi là một bản archive hợp lệ.
- Xóa file buffer để lấy chỗ mà không đánh giá dữ liệu đang chờ.
- Coi “đã ghi vào buffer” là “đã có ở destination”.

Nếu cần giữ dữ liệu lâu dài hoặc có khả năng phát lại độc lập, thiết kế nguồn lưu phù hợp riêng với mục tiêu đó.

### Độ bền có ranh giới

Disk buffer giảm rủi ro mất phần chờ khi tiến trình restart, nhưng không làm ổ đĩa miễn nhiễm với lỗi hoặc xóa nhầm.

Trong kế hoạch vận hành, phân biệt:

```text
Tiến trình restart, storage còn nguyên
Container thay thế, volume được gắn lại
Pod chuyển node, volume có thể gắn lại
Node mất cùng ổ local
Volume hoặc claim bị xóa
Thiết bị hỏng
```

Không gọi mọi tình huống trên là “restart” rồi áp dụng một kết quả thử duy nhất cho tất cả.

## 5. Khi đầy: block hay drop newest?

Hai chính sách giải quyết hai mục tiêu khác nhau:

| Chính sách | Khi buffer không nhận thêm được | Mục tiêu ưu tiên |
|---|---|---|
| Block | Hạn chế nhận thêm từ phía trước | Giữ phần chờ và truyền áp lực về upstream |
| Drop newest | Loại event mới tới buffer đầy | Cho các phần phía trước tiếp tục hoạt động theo thiết kế |

Chọn hành vi khi đầy trong cấu hình destination. Drop newest là chấp nhận bỏ dữ liệu mới của nhánh đầy; nó không phải lấy mẫu đều của toàn bộ sự kiện. [Tài liệu Datadog Logs Destination](https://docs.datadoghq.com/observability_pipelines/destinations/datadog_logs/#buffering)

### Ví dụ về ý nghĩa thời gian của drop newest

Giả sử buffer đã chứa các sự kiện từ 10:00 đến 10:05. Destination ngừng nhận, buffer đầy tại 10:05.

Nếu dùng drop newest, một phần sự kiện phát sinh sau 10:05 có thể bị loại trong khi dữ liệu cũ vẫn chờ gửi.

Hệ quả điều tra:

- Có thể còn nhiều log cũ của giai đoạn trước sự cố.
- Có thể thiếu log mới đúng lúc sự cố tiếp tục.
- Sau khi thông đường, destination có thể nhận lại dữ liệu cũ trước.
- Số event đang tới đích không đồng nghĩa log vừa mới phát sinh.

Không diễn giải tập còn lại như một mẫu ngẫu nhiên đầy đủ của cả thời kỳ.

### Block không đồng nghĩa không thể mất log

Nếu Worker tạm ngừng nhận, upstream phải có hành vi rõ ràng:

- Có thể chờ bao lâu?
- Có timeout không?
- Có retry không?
- Có buffer hoặc queue riêng không?
- Khi queue upstream đầy thì sao?
- Ứng dụng có bị chậm theo việc ghi log không?

Một nguồn UDP không có cùng khả năng chờ và xác nhận như nguồn có cơ chế nhận biết áp lực. Cần kiểm tra giao thức và connector thực tế trước khi đưa ra cam kết.

Block bảo vệ một phần đường dữ liệu theo chính sách, nhưng toàn hệ thống vẫn có thể mất dữ liệu ở một điểm khác nếu không đủ dung lượng hoặc vượt thời gian chịu lỗi.

## 6. Áp lực ngược lan truyền như thế nào?

Một chuỗi minh họa:

```text
Destination gửi chậm
    → destination buffer tăng
    → phần phía trước không đẩy thêm được
    → processor chờ
    → source nhận chậm lại
    → nguồn gửi phải chờ hoặc xử lý lỗi
```

Các dấu hiệu có thể xuất hiện theo thứ tự khác nhau vì batching, nguồn gửi và topology khác nhau. Điều quan trọng là lần theo chênh lệch giữa nơi nhận và nơi gửi.

Không chỉ nhìn CPU:

| Dấu hiệu | Hướng nghi vấn |
|---|---|
| Buffer tăng, CPU Worker thấp, destination báo lỗi | Đích hoặc đường mạng có thể là nút thắt |
| Buffer tăng, CPU cao kéo dài | Cần xem năng lực xử lý và processor |
| Buffer đĩa tăng, I/O latency tăng | Cần xem storage hoặc tải đọc/ghi |
| Source chậm, upstream queue tăng | Áp lực đã tới phía trước |
| Buffer ổn định nhưng drop tăng | Có thể chính sách đang loại dữ liệu để giữ mức tồn |

Một biểu đồ buffer không tăng chưa tự chứng minh hệ thống khỏe. Có thể do không có đầu vào, drop, source không nhận hoặc pipeline đã dừng.

### Buffer chỉ mua thời gian

Nếu đầu vào luôn lớn hơn đầu ra, mọi buffer hữu hạn cuối cùng đều đầy.

Cần xử lý một hoặc nhiều nguyên nhân:

```text
Tăng khả năng xử lý hoặc gửi
Giảm dữ liệu theo chính sách có chủ đích
Sửa lỗi destination hoặc xác thực
Giải quyết giới hạn phía đích
Phân phối tải phù hợp
Điều chỉnh nguồn thu thập
```

Đổi từ memory sang disk có thể tăng thời gian chịu đựng và độ bền, nhưng không tự giải quyết mất cân bằng dài hạn.

## 7. Tính thời gian trước khi đầy

Dùng cùng đơn vị cho các đại lượng:

```text
B: dung lượng buffer có thể dùng
Q: lượng đang chờ
R_in: tốc độ dữ liệu đi vào buffer
R_out: tốc độ dữ liệu rời buffer

Nếu R_in > R_out:
T_đầy ≈ (B - Q) / (R_in - R_out)
```

Đây là mô hình gần đúng khi tốc độ ổn định và phép đo cùng cơ sở bytes.

### Ví dụ destination ngừng hoàn toàn

Giả sử:

```text
Dung lượng: 20 GiB
Đang dùng: 2 GiB
Đầu vào: 8 MiB/s
Đầu ra: 0
```

Phần trống:

```text
18 GiB = 18 × 1024 MiB = 18.432 MiB
```

Thời gian dự kiến:

```text
18.432 / 8 = 2.304 giây
             = 38,4 phút
```

Nếu đích lỗi một giờ, buffer này chưa đủ theo các giả định của bài.

### Ví dụ destination chỉ chậm

Giữ cấu hình trên nhưng đầu ra còn 3 MiB/s:

```text
Tốc độ tăng backlog = 8 - 3 = 5 MiB/s
T_đầy ≈ 18.432 / 5 = 3.686,4 giây
                      ≈ 61,44 phút
```

Khác biệt lớn giữa mất đích hoàn toàn và đích bị giảm công suất cho thấy cần dùng số đo thực tế.

### Không nhầm bytes trên mạng với bytes trong buffer

Một log có thể được parse, thêm trường, đổi encoding hoặc nén khi gửi. Tốc độ mạng nén không nhất thiết bằng tốc độ tăng dung lượng buffer.

Để lập kế hoạch, đo ở gần vị trí buffer và xác nhận đơn vị. Nếu chỉ có số event/giây, cần ước lượng kích thước tại vị trí đó:

```text
R_bytes ≈ R_events × kích_thước_trung_bình_mỗi_event
```

Kích thước trung bình không bao phủ mọi đợt log lớn như stack trace. Nên kiểm tra cả biến động thực tế và chừa khoảng dự phòng.

## 8. Tính kích thước cho khoảng gián đoạn mục tiêu

Giả sử muốn hấp thụ 30 phút mất đích với đầu vào 12 MiB/s:

```text
Dung lượng chờ tối thiểu theo mô hình:
12 × 30 × 60 = 21.600 MiB
             ≈ 21,09 GiB
```

Nếu áp dụng hệ số dự phòng minh họa 1,5:

```text
21,09 × 1,5 ≈ 31,64 GiB
```

Không dùng kết quả 31,64 GiB như một cấu hình hoàn chỉnh. Cần cộng khả năng có backlog sẵn, xét dung lượng filesystem, metadata và giới hạn triển khai.

Một bảng kế hoạch:

| Thành phần ước lượng | Ví dụ cần tính |
|---|---|
| Backlog đã có | 2 GiB |
| Dữ liệu tới trong gián đoạn | Khoảng 21,09 GiB |
| Dự phòng biến động | Theo số đo và mục tiêu đội vận hành |
| Dung lượng cho hệ thống khác | File hệ thống, trạng thái Worker, ứng dụng khác |
| Khoảng trống vận hành | Tránh filesystem chạm hết dung lượng |

Dung lượng cấu hình buffer và dung lượng volume cần cấp không nên bị coi là cùng một giá trị.

### Phân bố theo Worker

Nếu có bốn Worker nhưng một Worker nhận lượng log gấp ba các Worker khác, chia tổng buffer cho bốn có thể che khuất điểm đầy đầu tiên.

Tính trên từng Worker và từng destination, rồi xem tổng thể. Đặc biệt kiểm tra kết nối dài hoặc nguồn lớn làm phân phối tải không đều.

Các Worker hoạt động độc lập theo kiến trúc scaling của sản phẩm; tăng replica không tự chuyển backlog cục bộ từ replica cũ sang replica mới. [Tài liệu Best Practices for Scaling](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/best_practices_for_scaling_observability_pipelines/)

## 9. Destination phục hồi chưa có nghĩa backlog đã hết

Giả sử sau gián đoạn, buffer có 12 GiB. Đầu vào mới vẫn là 8 MiB/s.

Nếu tổng khả năng gửi sau phục hồi là 14 MiB/s:

```text
Năng lực giảm backlog = 14 - 8 = 6 MiB/s

T_xả ≈ 12 × 1024 / 6
      = 2.048 giây
      ≈ 34,13 phút
```

Nếu destination chỉ nhận được 8 MiB/s, backlog gần như không giảm theo mô hình. Nếu chỉ nhận 6 MiB/s, backlog còn tăng dù destination đã hoạt động lại.

Các trạng thái cần phân biệt:

| Trạng thái | Diễn giải |
|---|---|
| Đích kết nối lại | Có thể gửi, chưa biết tốc độ |
| Đích gửi ổn định | Có lưu lượng ra, chưa chắc bắt kịp |
| Backlog đang giảm | Có năng lực xả dư |
| Backlog về mức nền | Phần chờ đã giảm theo mục tiêu |
| Không có drop mới | Chưa chứng minh dữ liệu trước đó đầy đủ |

### Theo dõi độ trễ của log

Trong giai đoạn xả backlog, log tới destination có thể có timestamp cũ. Người điều tra chọn “Past 15 minutes” theo thời gian sự kiện có thể bỏ sót phần dữ liệu đang được gửi lại.

Khi kiểm chứng, dùng ID thử và khoảng thời gian sự kiện đã biết. Đồng thời quan sát thời điểm nhận hoặc dấu hiệu trễ phù hợp với nguồn đích.

Không gán hiện tượng “không thấy log ở cửa sổ hiện tại” ngay cho việc chưa gửi xong nếu chưa kiểm tra time range.

## 10. Nhiều destination có thể chia sẻ rủi ro backpressure

Trong topology fan-out được tài liệu mô tả, backpressure từ một destination có thể chặn việc gửi thêm qua fan-out tới các destination khác. Chọn drop newest cho một nhánh đầy có thể tránh nhánh đó truyền block ngược về fan-out. [Tài liệu Buffering and Backpressure](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#using-buffers-with-multiple-destinations)

Ví dụ:

```mermaid
flowchart LR
    S["Nguồn và processor"] --> X["Fan-out"]
    X --> A["Đích A: quan trọng"]
    X --> B["Đích B: bản sao thử nghiệm"]
```

Nếu B lỗi kéo dài, quyết định chính sách B cần tính cả A.

Một cách đặt câu hỏi:

| Mục tiêu | Điều cần thiết kế |
|---|---|
| Cả A và B đều phải giữ dữ liệu | Dung lượng và hành vi upstream đủ cho gián đoạn |
| A ưu tiên, B được phép thiếu trong lỗi | Đánh giá chính sách drop của B |
| Hai đường phải có mức cô lập cao | Đánh giá lại topology và nguồn lưu phía trước |
| Không được chậm ứng dụng | Xác định điểm chấp nhận drop hoặc lưu bền ngoài ứng dụng |

Đây là lựa chọn nghiệp vụ và kiến trúc. Không mặc định một nhánh “phụ” được phép làm mất dữ liệu mà chưa có quyết định tương ứng.

Sau khi chọn, kiểm thử đúng topology. Một thử nghiệm chỉ có một destination không đủ chứng minh tác động giữa hai destination khi một nhánh đầy.

## 11. Disk buffer trong Kubernetes cần kiểm tra vòng đời volume

Với Kubernetes, chọn Disk trong pipeline chưa đủ. Cần bật persistence và dùng volume phù hợp cho Worker theo hướng dẫn triển khai. Dữ liệu chỉ giữ qua thay thế tiến trình hoặc pod khi storage tương ứng vẫn còn và được gắn lại đúng. [Tài liệu Kubernetes persistent volumes của Worker](https://docs.datadoghq.com/observability_pipelines/scaling_and_performance/buffering_and_backpressure/#kubernetes-persistent-volumes)

Ví dụ ý định trong Helm values:

```yaml
persistence:
  enabled: true
```

Đây là trích đoạn minh họa một lựa chọn. Nó chưa chỉ định đầy đủ StorageClass, kích thước, mount và chính sách vòng đời.

Trước khi vận hành, xác nhận:

- PVC đã Bound, không chỉ được khai báo.
- Pod đang mount đúng volume tại đường dẫn Worker dùng.
- Dung lượng thực tế đủ cho buffer cấu hình.
- StorageClass đáp ứng mô hình gắn lại và hiệu năng.
- Chính sách scale down hoặc xóa có giữ backlog không.
- Quy trình nâng cấp không xóa volume ngoài dự kiến.

PersistentVolume có thể dùng storage mạng hoặc local; tính bền khi node biến mất khác nhau theo loại storage. [Tài liệu Kubernetes Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)

### Scale down cần coi backlog là trạng thái cần xử lý

Một replica sắp dừng có thể còn dữ liệu trên volume riêng. Trước khi giảm replica, cần biết:

```text
Replica đó còn backlog không?
Nó có cơ hội xả hết không?
Volume có được giữ không?
Ai hoặc tiến trình nào sẽ tiếp tục đọc backlog?
Khi nào được phép dọn tài nguyên?
```

Không gọi scale down thành công chỉ vì số pod đã giảm đúng mong muốn. Đối với luồng dữ liệu, cần kiểm tra cả các event đang chờ.

## 12. Quan sát bằng metric, lỗi và event thử

Các metric hữu ích của destination buffer gồm:

| Metric | Ý nghĩa quan sát |
|---|---|
| `pipelines.buffer_size_bytes` | Bytes đang chờ |
| `pipelines.buffer_size_events` | Số event đang chờ |
| `pipelines.buffer_max_size_bytes` | Giới hạn bytes được báo |
| `pipelines.buffer_discarded_events_total` | Event bị buffer loại |
| `pipelines.component_received_events_total` | Event vào component |
| `pipelines.component_sent_events_total` | Event component gửi ra |

Đối chiếu metadata và tag như pipeline, Worker và component trong tài khoản. Metric `_total` của sản phẩm báo số đếm theo khoảng, không nên tự đọc giá trị thô như counter luôn tăng. [Tài liệu Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/)

Một tỷ lệ sử dụng minh họa:

```text
Utilization_percent =
100 × buffer_size_bytes / buffer_max_size_bytes
```

Chỉ tính khi hai metric thuộc cùng buffer, có cùng cơ sở đo và mẫu số hợp lệ. Không cộng dung lượng các Worker trước rồi để một Worker đầy bị che bởi Worker khác trống.

### Cảnh báo theo thời gian còn lại

Mức dùng 70% không có ý nghĩa giống nhau ở mọi tốc độ tăng.

Ví dụ:

```text
Buffer A còn 10 GiB, tăng 1 MiB/s:
Còn khoảng 170,67 phút

Buffer B còn 10 GiB, tăng 20 MiB/s:
Còn khoảng 8,53 phút
```

Một cảnh báo hữu ích nên kết hợp mức sử dụng, xu hướng backlog, lỗi destination và độ trễ. Chọn ngưỡng theo thời gian đội vận hành cần để phản ứng, không chỉ vì 80% là một con số quen thuộc.

### Phân biệt drop có chủ đích và lỗi

Metric buffer discard có thể có tag cho biết bỏ theo cấu hình hoặc do lỗi. Cả hai đều cần được hiểu, dù drop newest đã được chọn chủ động. [Tài liệu Pipelines Usage Metrics](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/pipeline_usage_metrics/#buffer)

Khi thấy lỗi gửi source bị ngắt giữa batch, tài liệu troubleshooting nêu có thể có phần event còn lại bị bỏ. Đối chiếu thời điểm với restart, shutdown và backpressure. Không coi có disk buffer ở destination là bảo đảm mọi sự kiện từng được gửi tới source đã lưu bền. [Tài liệu Troubleshooting](https://docs.datadoghq.com/observability_pipelines/monitoring_and_troubleshooting/troubleshooting/#source-send-interrupted-mid-flight)

## 13. Thử nghiệm gián đoạn trong lab

Dùng pipeline và destination thử nghiệm mà bạn kiểm soát. Không cần làm gián đoạn đích production để học hành vi buffer.

### Thiết lập baseline

Ghi:

```text
Worker và phiên bản cấu hình
Loại buffer
Dung lượng
Block hoặc drop newest
Storage và vòng đời
Tốc độ event/giây và bytes/giây
Marker nhận diện của phiên thử
Khoảng thời gian thử
```

Ví dụ log thử:

```text
OPWBUFFERLAB42 seq=0001
OPWBUFFERLAB42 seq=0002
OPWBUFFERLAB42 seq=0003
```

Dùng số thứ tự và nguồn phát sinh đã kiểm đếm để đối chiếu. Message giống nhau không đủ phát hiện các event bị trùng hoặc thiếu.

### Kịch bản A — đầu ra tạm chậm

1. Gửi một luồng lab ổn định.
2. Làm destination thử nhận chậm theo cơ chế thử đã chọn.
3. Theo dõi backlog và tốc độ tăng.
4. So sánh với công thức chênh lệch đầu vào, đầu ra.
5. Khôi phục công suất.
6. Đo tốc độ giảm backlog và thời gian bắt kịp.

Kết quả cần ghi là số đo, không chỉ “không thấy lỗi”.

### Kịch bản B — buffer đầy

Thử riêng block và drop newest với dung lượng cùng trong phạm vi hỗ trợ, tải phù hợp lab.

| Chính sách | Điều cần quan sát |
|---|---|
| Block | Khi nào source hoặc upstream bắt đầu chờ, timeout hay queue tăng |
| Drop newest | Những seq nào bị thiếu, discard metric tăng ở đâu |
| Cả hai | CPU, RAM, disk, độ trễ và ảnh hưởng tới destination khác |

Đừng dùng một thử nghiệm quá ngắn chưa từng chạm đầy rồi kết luận chính sách khi đầy đã được kiểm chứng.

### Kịch bản C — restart với backlog

Trong lab dùng disk buffer có storage được giữ:

1. Tạo backlog có thể nhận diện.
2. Ghi số liệu và ID trước restart.
3. Áp dụng restart có kiểm soát.
4. Xác nhận volume và cấu hình vẫn phù hợp.
5. Khôi phục destination.
6. Đối chiếu những seq được gửi sau đó.

Kết quả chỉ xác nhận loại vòng đời đã thử. Nó chưa chứng minh dữ liệu chịu được mất node, xóa PVC hoặc lỗi thiết bị.

## 14. Chọn cấu hình và phản ứng khi backlog tăng

Một ma trận quyết định mẫu:

| Nhu cầu | Hướng đánh giá |
|---|---|
| Tăng tải vài giây, cho phép mất phần chờ lúc restart | Memory có thể phù hợp |
| Cần giữ backlog qua Worker restart | Disk với storage được giữ và đã kiểm chứng |
| Không muốn nhánh phụ chặn nhánh ưu tiên | Đánh giá drop newest và topology |
| Không chấp nhận drop ở nhánh chính | Block cùng nguồn lưu upstream và dung lượng được thiết kế |
| Đích không theo kịp lâu dài | Sửa công suất hoặc chính sách dữ liệu, không chỉ tăng buffer |
| Không rõ nguồn có retry không | Kiểm tra trước khi tuyên bố không mất dữ liệu |

Khi backlog tăng, ưu tiên trả lời:

1. Đích lỗi hay chỉ chậm?
2. Đầu vào có tăng bất thường không?
3. Processor có điểm nghẽn không?
4. Còn bao lâu trước khi đầy?
5. Upstream chịu ảnh hưởng chưa?
6. Có drop hoặc lỗi mới không?
7. Sau khi khắc phục, công suất dư có đủ xả không?

Khởi động lại Worker không phải cách xả backlog. Với memory, có thể làm mất dữ liệu đang chờ; với disk, backlog có thể còn nguyên và trở lại sau restart. Cần xử lý nguyên nhân gửi chậm hoặc đầu vào vượt công suất.

### Hồ sơ cấu hình cần bàn giao

```text
Mục tiêu chịu gián đoạn:
Ví dụ 30 phút theo tải đo được

Phạm vi:
Pipeline, Worker và destination

Buffer:
Loại, dung lượng, hành vi khi đầy

Storage:
Đường dẫn/volume, dung lượng, vòng đời

Upstream:
Khả năng chờ, retry, lưu bền và điểm drop

Phục hồi:
Công suất gửi mục tiêu và thời gian xả ước lượng

Quan sát:
Metric, ngưỡng, marker thử và người sở hữu

Kết quả:
Kịch bản đã thử, số liệu, giới hạn chưa kiểm chứng
```

## 15. Bài tập và tự kiểm tra

### Bài tập A — thời gian trước khi đầy

Buffer còn trống 6 GiB. Đầu vào 10 MiB/s, đầu ra 4 MiB/s.

```text
Tăng backlog = 6 MiB/s
T_đầy ≈ 6 × 1024 / 6 = 1024 giây
                         ≈ 17,07 phút
```

Kết quả này chỉ có giá trị khi tốc độ và đơn vị phù hợp giả định.

### Bài tập B — thời gian phục hồi

Backlog 9 GiB. Đầu vào 6 MiB/s, tổng khả năng gửi là 9 MiB/s.

```text
Giảm backlog = 3 MiB/s
T_xả ≈ 9 × 1024 / 3 = 3072 giây
                        = 51,2 phút
```

Destination đã hồi phục kết nối nhưng vẫn cần gần một giờ theo mô hình để bắt kịp.

### Bài tập C — chọn disk nhưng volume tạm

Worker dùng disk buffer trong filesystem bị xóa khi container thay thế. Có thể tuyên bố backlog được giữ qua thay container không?

Không. Cần kiểm tra storage thực tế và vòng đời. Tên Disk không thay thế persistence của triển khai.

### Bài tập D — hai đích

Đích A quan trọng, đích B thử nghiệm. B dùng block và bị lỗi đủ lâu để đầy buffer. Vì sao A có thể bị ảnh hưởng?

Backpressure có thể lan tới fan-out chung theo topology. Cần kiểm thử các chính sách từng nhánh và chọn mức cô lập phù hợp yêu cầu.

### Câu hỏi tự kiểm tra

1. Buffer mua thời gian theo chênh lệch tốc độ nào?
2. Memory và disk khác nhau ở độ bền và tài nguyên thế nào?
3. Vì sao dung lượng disk buffer không nên bằng toàn bộ dung lượng volume?
4. Block truyền trách nhiệm giữ dữ liệu về upstream ra sao?
5. Drop newest tạo sai lệch thời gian trong tập log còn lại như thế nào?
6. Khi nào tăng buffer chỉ trì hoãn việc đầy?
7. Destination nhận lại được dữ liệu nhưng backlog không giảm có thể do đâu?
8. Cần kiểm tra những gì để disk buffer sống qua thay pod hoặc node?
9. Vì sao một Worker đầy có thể bị che khi chỉ xem trung bình toàn pipeline?
10. Thử restart có kiểm soát chứng minh được gì và chưa chứng minh điều gì?

Bạn đã nắm được chủ đề khi có thể tính khoảng dự phòng, giải thích lựa chọn khi buffer đầy và kiểm chứng dữ liệu từ lúc chờ tới lúc được gửi ra sau phục hồi.