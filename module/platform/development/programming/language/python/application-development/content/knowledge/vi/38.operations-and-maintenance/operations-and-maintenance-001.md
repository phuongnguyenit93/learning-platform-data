# Giám sát tiến trình web, worker, hàng đợi và dịch vụ phụ trợ

> **Trọng tâm bài học:** đối chiếu sự hiện diện của tiến trình với tiến độ công việc và kết quả người dùng qua bản chụp web, worker, queue và phụ thuộc. **Nguyên tắc cốt lõi:** chỉ tính toán khi nguồn, thế hệ, đơn vị và cửa sổ tương thích; luôn tách bằng chứng, giả thuyết và khoảng trống dữ liệu trước khi lập nhận định.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt sự sống của tiến trình với khả năng phục vụ và tiến độ nghiệp vụ.
- Chọn cách đọc counter, gauge, phân bố độ trễ và dữ liệu bị thiếu.
- Liên kết biểu hiện ở web với worker, hàng đợi và dịch vụ phụ trợ mà không vội kết luận nguyên nhân.
- Nhận diện sai lệch do restart, nhiều tiến trình, retry, prefetch và khác biệt cửa sổ đo.
- Viết nhận định vận hành có số liệu, giới hạn và phần việc cần được người có trách nhiệm xem xét.

Một ứng dụng Python có thể có đủ tiến trình đang chạy nhưng vẫn trả lỗi, xử lý công việc chậm hoặc để tác vụ chờ quá hạn. Giám sát hữu ích phải trả lời được ba câu hỏi khác nhau: **thành phần còn hiện diện không, công việc có tiến triển không, và kết quả người dùng nhận được có đạt yêu cầu không?**

Bài này thuộc phần **Vận hành và bảo trì** của học phần xây dựng và phát hành ứng dụng Python. Phạm vi gồm web WSGI/ASGI, tác vụ nền, broker, cơ sở dữ liệu và cache; đồng thời liên hệ số liệu với phiên bản ứng dụng, thư viện và cấu hình đã phát hành. Mục tiêu là đọc đúng bằng chứng, không phải chọn một bộ công cụ giám sát duy nhất.

> **Phạm vi thực hành:** tất cả tên dịch vụ, mốc giờ, log và số liệu dưới đây đều được tạo giả cho một hệ thống thuộc quyền sở hữu của nhóm học tập. Chỉ phân tích bản chụp ngoại tuyến đã cung cấp. Không cài đặt hay khởi chạy dịch vụ, không gọi endpoint, không gửi lệnh kiểm tra worker, không phát sinh request hoặc task, không dùng dữ liệu hay thông tin đăng nhập thật. Không thay đổi tài nguyên hoặc tự động xử lý sự cố từ kết quả bài tập.

## 1. Bản đồ hệ thống và ranh giới quan sát

Một luồng xử lý báo cáo có thể được mô tả như sau. Đây là sơ đồ quan hệ, không phải hướng dẫn triển khai:

```text
Người dùng -> Web Python WSGI/ASGI -> Cơ sở dữ liệu
                    |                    ^
                    | tạo công việc      | đọc/ghi kết quả
                    v                    |
                  Broker -> Worker nền --+
                    ^          |
                    | retry    +----> Cache / dịch vụ phụ trợ
                    +----------+

Telemetry đã lưu: trạng thái tiến trình + metrics + logs + traces + mốc phát hành
```

Biểu diễn Mermaid tương ứng giữ riêng luồng nghiệp vụ và quan hệ với dữ liệu quan sát đã lưu:

```mermaid
flowchart LR
    U["Người dùng"] --> W["Web Python WSGI/ASGI"]
    W --> D["Cơ sở dữ liệu"]
    W -->|"Tạo công việc"| B["Broker"]
    B --> K["Worker nền"]
    K -->|"Đọc và ghi kết quả"| D
    K -->|"Thử lại theo hợp đồng"| B
    K --> C["Cache và phụ thuộc khác"]
    W -.-> T["Telemetry đã lưu và mốc phát hành"]
    K -.-> T
    B -.-> T
    D -.-> T
    C -.-> T
```

Mũi tên nét đứt biểu diễn bằng chứng có trong bộ dữ liệu, không yêu cầu thu thập mới hay truy cập thành phần thật.

Mỗi đường nối là một nơi có thể chờ, thất bại hoặc thiếu thông tin quan sát. Web chấp nhận tạo báo cáo không đồng nghĩa báo cáo đã hoàn tất. Worker hoàn thành một lần chạy cũng chưa chắc kết quả nghiệp vụ đã được xác nhận ở nơi người dùng đọc nó.

Trước khi nhìn biểu đồ, cần biết hợp đồng của luồng:

| Câu hỏi | Nội dung cần xác định trong tài liệu hệ thống |
|---|---|
| Thành công là gì? | Request trả kết quả hợp lệ, hay chỉ ghi nhận công việc đã được chấp nhận? |
| Một công việc đi qua đâu? | Queue nào, nhóm worker nào, cơ sở dữ liệu và cache nào? |
| Ai đếm gì? | Web đếm request; broker đếm message; worker đếm lần chạy; nghiệp vụ đếm công việc duy nhất. |
| Có chạy lại không? | Retry tạo thêm lần thử; một công việc có thể xuất hiện nhiều lần trong telemetry. |
| Ranh giới thời gian? | Độ trễ web, thời gian chờ queue, thời gian chạy và thời gian đầu-cuối là các đại lượng riêng. |
| Ai chịu trách nhiệm? | Nhóm sở hữu web, worker, dữ liệu và đường thu thập telemetry. |

Không cộng số request với số task rồi gọi là “tổng giao dịch”. Cũng không dùng HTTP `202` làm bằng chứng tác vụ nền đã thành công. Cần một chỉ dấu hoàn thành nghiệp vụ riêng nếu ứng dụng có xử lý bất đồng bộ.

## 2. Đọc dữ liệu tin cậy trước khi đọc sức khỏe hệ thống

### 2.1. Bốn lớp bằng chứng

| Lớp | Ví dụ trong bản chụp | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|---|
| Hiện diện | Số tiến trình, mã thế hệ khởi chạy, lần restart | Tiến trình đã được quan sát tại thời điểm lấy mẫu | Nó đang phục vụ đúng hoặc hoàn thành task |
| Khả năng tham gia | Trạng thái phục vụ đã lưu, consumer đăng ký, heartbeat | Thành phần đã báo một trạng thái theo hợp đồng giám sát | Mọi đường nghiệp vụ đều hoạt động |
| Tiến triển | Request hoàn tất, task thành công, tuổi công việc chờ | Có công việc hoàn tất hoặc đang chờ lâu hơn | Nguyên nhân gây chậm |
| Kết quả | Tỷ lệ lỗi, tỷ lệ đúng hạn, kết quả báo cáo hợp lệ | Mức ảnh hưởng theo định nghĩa của ứng dụng | Mọi người dùng đều bị ảnh hưởng giống nhau |

Một heartbeat mới chỉ chứng minh tín hiệu đó được nhận gần đây. Nó không chứng minh từng tác vụ đang chạy đều tiến triển. Ngược lại, heartbeat cũ có thể do đường thu thập gián đoạn; không đủ bằng chứng để khẳng định worker đã chết.

Phân biệt trạng thái **khởi tạo**, **đang phục vụ**, **đang dừng nhận việc**, **đã kết thúc** nếu bản chụp có các trường này. Một tiến trình đang dừng có chủ đích khi phát hành khác với một tiến trình biến mất ngoài dự kiến. Đối chiếu lịch phát hành đã lưu trước khi gọi một lần restart là sự cố.

### 2.2. Tối thiểu phải biết về mỗi chuỗi số liệu

Mỗi nhóm dữ liệu cần có tên nguồn, thời điểm đo, thời điểm nhận, đơn vị, chu kỳ dự kiến, phạm vi tổng hợp và phiên bản định nghĩa. Để so sánh các tiến trình, thêm vai trò, định danh instance và thế hệ khởi chạy. PID riêng lẻ không phải định danh bền vững vì có thể được tái sử dụng.

Ví dụ hợp đồng ngoại tuyến:

```text
service_group = demo-reporting
role = web | worker
instance_key = định danh giả trong bộ dữ liệu
process_generation = thay đổi khi tiến trình khởi động lại
observed_at = thời điểm số liệu phản ánh
received_at = thời điểm hệ thống thu thập nhận số liệu
unit = seconds | bytes | requests | messages | attempts
window = khoảng thời gian của thống kê, nếu có
sample_complete = bản chụp có đủ các nguồn được kỳ vọng hay không
```

Các lỗi dữ liệu thường gặp:

- **Không có mẫu khác với giá trị 0.** Không có mẫu hoàn thành task không cho biết có đúng là không task nào hoàn thành hay không.
- **Mẫu cũ khác với hiện tại.** Một hàng số liệu xanh nhưng đã cũ không phải bằng chứng hệ thống đang ổn.
- **Khác cửa sổ không so trực tiếp.** p95 trong 30 giây không tương đương p95 trong 15 phút.
- **Đồng hồ lệch làm sai tuổi công việc.** Tuổi âm phải được gắn cờ chất lượng dữ liệu, không sửa âm thành 0 cho đẹp báo cáo.
- **Trung bình toàn nhóm che khuất một instance.** Giữ khả năng xem theo vai trò và instance trong dữ liệu đã lưu.
- **Đổi phiên bản có thể đổi định nghĩa metric.** Ghi phiên bản artifact, môi trường phụ thuộc và cấu hình hiệu lực để biết hai cửa sổ còn so sánh được không. Không đưa toàn bộ biến môi trường vào telemetry.

Một nhận định nên có hai trục độc lập: `chất lượng dữ liệu = đủ/thiếu/cũ` và `biểu hiện dịch vụ = đạt/không đạt/chưa rõ`. Dịch vụ có thể đang lỗi đúng lúc một phần telemetry cũng bị thiếu.

## 3. Kiểu số liệu quyết định cách tính

### 3.1. Counter, gauge và phân bố

Counter là tổng tích lũy tăng dần, có thể trở về đầu khi tiến trình khởi động lại; gauge biểu diễn một giá trị có thể tăng hoặc giảm. Do đó, số task đã hoàn tất phù hợp với counter, còn số task đang chạy phù hợp với gauge. Xem [định nghĩa metric của Prometheus](https://prometheus.io/docs/concepts/metric_types/).

| Đại lượng minh họa do bài học đặt tên | Loại | Đơn vị | Cách đọc |
|---|---|---|---|
| `web_completed_total` | Counter | request | Hiệu số trong cửa sổ hợp lệ |
| `web_5xx_total` | Counter | request | Hiệu số chia cho tổng request hoàn tất cùng phạm vi |
| `worker_success_total` | Counter | lần chạy thành công | Không mặc nhiên bằng số công việc nghiệp vụ duy nhất |
| `worker_active` | Gauge | lần chạy | Số đang chạy tại thời điểm quan sát |
| `queue_ready` | Gauge | message | Số đang sẵn sàng được giao theo hợp đồng broker |
| `oldest_ready_age_seconds` | Gauge | giây | Tuổi của công việc sẵn sàng lâu nhất theo định nghĩa bộ dữ liệu |
| `db_pool_in_use` | Gauge | kết nối | Kết nối đang được mượn từ pool được nêu rõ |
| Phân bố độ trễ | Histogram hoặc dữ liệu phân bố tương đương | giây | Tỷ lệ dưới ngưỡng, các phân vị nếu đủ dữ liệu |

Các tên trên không phải lời hứa mọi thư viện sẽ xuất sẵn các trường đó. Phải ánh xạ sang tên và ngữ nghĩa thực tế trước khi dùng một bản chụp khác.

Với hai mẫu của **cùng chuỗi, cùng thế hệ tiến trình, không reset**, cách tính đơn giản là:

```text
delta_completed = completed(t1) - completed(t0)
rate_completed = delta_completed / (t1 - t0)
error_ratio = delta_5xx / delta_completed
```

Nếu mẫu sau nhỏ hơn mẫu trước, không dùng hiệu âm làm tốc độ. Cần nhận diện reset hoặc thay đổi nguồn. Nếu nhiều lần reset xảy ra giữa hai mẫu, chỉ hai điểm đầu-cuối không đủ phục hồi tổng thật. Với một nhóm instance thay đổi thành viên, cũng không trừ hai tổng toàn nhóm rồi giả định tất cả instance tồn tại suốt cửa sổ.

Khi `delta_completed = 0`, tỷ lệ lỗi trong cửa sổ không được xác định từ công thức trên. Ghi “không có request hoàn tất” thay vì tự báo 0% lỗi. Request vẫn có thể đang chờ.

### 3.2. Độ trễ và phân vị

Cần ghi rõ bắt đầu và kết thúc phép đo: ở phía nhận request, bên trong ứng dụng, hay tại thao tác phụ thuộc. Request chưa kết thúc thường chưa góp vào phân bố thời gian hoàn tất; vì thế độ trễ của request đã xong có thể trông ổn trong khi số request đang chờ tăng.

p95 là mức phân vị 95%, không phải thời gian của mọi request. Không lấy trung bình các p95 để tính p95 chung. Khi cần tổng hợp, sử dụng dữ liệu phân bố tương thích hoặc dữ liệu gốc phù hợp. Histogram cổ điển của Prometheus dùng các bucket đếm tích lũy; không cộng chồng chúng như các nhóm rời nhau. Xem [histogram và summary](https://prometheus.io/docs/practices/histograms/).

Ví dụ cửa sổ có 1.000 request, trong đó 920 request không quá 0,5 giây. Tỷ lệ đạt ngưỡng này là 92%; 80 request vượt ngưỡng. Nếu chỉ có ranh giới bucket 0,5 và 1 giây, không được tự công bố p95 chính xác là 0,73 giây. Một giá trị nội suy phải được ghi rõ là ước lượng từ phương pháp phù hợp.

### 3.3. Nhãn và dữ liệu nhạy cảm

Giữ các chiều phân tích có tập giá trị hữu hạn: vai trò, nhóm queue, tên thao tác đã chuẩn hóa, nhóm mã phản hồi, phiên bản phát hành. Không dùng email, token, ID người dùng, task ID hoặc URL chứa ID làm nhãn metric.

Ví dụ route mẫu là `/reports/{report_id}`, không phải từng đường dẫn báo cáo cụ thể. OpenTelemetry quy định `http.route` phải có cardinality thấp; đường dẫn URI thô không được dùng thay thế khi framework không cung cấp route mẫu. Xem [quy ước thuộc tính HTTP](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/).

Correlation ID giả hoặc mã liên kết đã được cho phép có thể nằm trong log/trace để nối bằng chứng, nhưng không trở thành một chiều metric vô hạn. Ví dụ log trong bài chỉ có trường được chọn trước, không có request body, cookie, thông tin kết nối hay dữ liệu báo cáo.

## 4. Giám sát web WSGI/ASGI: từ tiến trình đến kết quả

Một báo cáo web cần ghép các nhóm tín hiệu sau:

| Nhóm | Trường cần đọc trong dữ liệu đã lưu | Câu hỏi chẩn đoán |
|---|---|---|
| Vòng đời | Số tiến trình kỳ vọng/quan sát, thế hệ, trạng thái phục vụ, restart | Có thiếu instance hoặc thay đổi vòng đời không? |
| Kết quả HTTP | Request hoàn tất, nhóm mã phản hồi, lỗi theo route mẫu | Ảnh hưởng nằm ở đường nghiệp vụ nào? |
| Thời gian | Phân bố độ trễ, request đang xử lý, thời gian chờ đã có | Request chậm ở đoạn nào, hay chưa kết thúc? |
| Tài nguyên | CPU, bộ nhớ so với giới hạn đã khai báo, file descriptor | Tài nguyên nào có dấu hiệu bất thường trong cùng cửa sổ? |
| Phụ thuộc | Chờ pool, thao tác DB/cache, lỗi phụ thuộc được phân loại | Web tự xử lý chậm hay chờ tài nguyên khác? |
| Bản phát hành | Phiên bản ứng dụng, thay đổi phụ thuộc/cấu hình đã ghi nhận | Biểu hiện có trùng mốc thay đổi không? |

Với mô hình WSGI đồng bộ nhiều tiến trình, một tiến trình bận không đồng nghĩa tiến trình đã chết. Với mô hình ASGI, một tiến trình có thể quản lý nhiều tác vụ đồng thời; số tiến trình không biểu diễn trực tiếp số request đang chạy. Nếu có độ trễ event loop trong dữ liệu, đọc cùng với request và thao tác phụ thuộc. Event loop trễ gợi ý việc xử lý vòng lặp không kịp, nhưng riêng tín hiệu đó không chỉ ra hàm Python nào gây ra vấn đề.

CPU thấp không loại trừ sự cố. Request có thể đang chờ kết nối DB, chờ I/O hoặc chờ tài nguyên nội bộ. CPU cao cũng không tự chứng minh nguyên nhân lỗi, vì đó có thể là hoạt động bình thường của một khoảng xử lý khác.

Đặc biệt với Python nhiều tiến trình, phải biết metric là của từng process hay đã được hợp nhất. Không giả định một registry trong bộ nhớ tự chứa số liệu của mọi worker. Tài liệu [multiprocess mode của Prometheus Python client](https://prometheus.github.io/client_python/multiprocess/) mô tả cơ chế riêng và các giới hạn; ở đây chỉ cần kiểm tra bản chụp có khai báo phương thức tổng hợp hay không, không cấu hình hay khởi chạy collector.

## 5. Worker và hàng đợi: nhìn cả công việc đang chờ lẫn đang thực hiện

### 5.1. Không gộp các trạng thái khác ngữ nghĩa

Một mô hình khái niệm cho một lần thử:

```text
Được phát hành -> Chờ sẵn sàng -> Được worker giữ -> Đang chạy -> Thành công
                                            |            |
                                            |            +-> Thất bại / cần thử lại
                                            +-> Chờ thời điểm hẹn, nếu có
```

Sơ đồ này không quy định chính xác thời điểm broker nhận acknowledgement. Việc xác nhận có thể xảy ra trước hoặc sau khi thực thi, tùy thư viện và cấu hình. Do đó, **message không còn ở queue không đồng nghĩa nghiệp vụ đã thành công**.

| Thuật ngữ | Cách hiểu khi đọc snapshot | Không được suy ra |
|---|---|---|
| Ready | Broker có thể giao message cho consumer | Đây là toàn bộ công việc chưa hoàn tất |
| Unacknowledged | Đã giao nhưng broker chưa nhận xác nhận tương ứng | Tất cả đều đang chạy CPU hoặc đều đã treo |
| Reserved/prefetched | Worker đã giữ trước, chưa bắt đầu thực thi | Có thêm một bản độc lập để cộng vào tổng broker |
| Active | Lần chạy đang thực thi theo nguồn báo cáo worker | Luôn bằng số message unacknowledged |
| Scheduled/delayed | Có thời điểm chạy trong tương lai theo hợp đồng | Mọi công việc đó đều trễ hạn |
| Retry | Một công việc cần thêm lần thử | Có thêm một công việc nghiệp vụ mới |
| Hoàn tất nghiệp vụ | Kết quả cuối được xác nhận theo hợp đồng ứng dụng | Mọi bộ đếm “processed” đều mang nghĩa này |

RabbitMQ 4.1 phân biệt trạng thái message sẵn sàng giao và chưa được xác nhận trong số liệu queue. Cách diễn giải đó không tự áp dụng cho mọi broker hoặc mọi cấu trúc dữ liệu. Xem [Queue Metrics của RabbitMQ 4.1](https://www.rabbitmq.com/docs/4.1/queues#metrics).

Với Celery **5.5.3**, tài liệu phân biệt task active, reserved và scheduled. Khi dùng snapshot đã xuất sẵn, giữ nguyên khác biệt này; không cộng các danh sách worker với độ sâu broker nếu chưa chứng minh các tập không trùng nhau. Xem [Monitoring and Management Guide](https://docs.celeryq.dev/en/v5.5.3/userguide/monitoring.html).

Một bẫy khác ở Celery 5.5.3: trạng thái `PENDING` có thể có nghĩa đang chờ **hoặc chưa được biết đến**; `STARTED` không được báo mặc định. Do đó, không thấy `STARTED` trong bản lưu result backend không chứng minh tác vụ chưa từng chạy. Xem [Task states](https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html#states). Đây là ví dụ theo phiên bản cụ thể, không phải yêu cầu phải dùng phiên bản đó.

### 5.2. Bộ tín hiệu tối thiểu cho worker

Đọc cùng nhau: số worker kỳ vọng/quan sát, độ mới heartbeat, số lần chạy active, số lần thử hoàn tất theo kết quả, phân bố thời gian thực thi, số retry, lỗi theo loại thao tác phụ thuộc và tuổi công việc đang chờ.

Phải phân biệt:

- **Độ trễ chờ:** từ lúc công việc đủ điều kiện chạy đến lúc bắt đầu.
- **Thời gian thực thi:** từ lúc một lần thử bắt đầu đến khi nó kết thúc.
- **Thời gian đầu-cuối:** từ lúc ứng dụng chấp nhận công việc đến kết quả cuối cùng. Đại lượng này có thể gồm nhiều lần chờ và thử lại.

Khi có lịch hẹn, không tính một công việc chưa đến hạn là chờ quá hạn. Đồng thời đừng chỉ đọc “tuổi message ở đầu queue” nếu queue có ưu tiên hoặc thứ tự xử lý khác. Trường `oldest_ready_age_seconds` trong bài là tuổi lớn nhất của các công việc đã đủ điều kiện chạy, không phải lời khẳng định broker nào cũng xuất sẵn metric này.

### 5.3. Độ sâu, tuổi và tốc độ phải đi cùng nhau

- Queue có 0 message ready nhưng còn nhiều lần chạy active không phải “không còn công việc”.
- Queue có số lượng nhỏ nhưng công việc cũ nhất đã quá hạn vẫn cần được xem xét.
- Queue tăng nhưng tuổi còn trong hạn có thể chỉ là một biến động ngắn; cần nhiều cửa sổ và hợp đồng đúng hạn.
- Số lần thử thành công tăng nhưng retry cũng tăng có thể che việc một nhóm công việc phải chạy nhiều lần. Cần đối chiếu kết quả duy nhất ở mức nghiệp vụ.

Với một bộ dữ liệu đã loại trừ retry, requeue, hết hạn, loại bỏ và chuyển queue, có thể kiểm tra sổ cái đơn giản:

```text
Tồn cuối = Tồn đầu + Message được nhận vào - Message rời tập đang theo dõi
```

Nếu “tồn” bao gồm ready và unacknowledged thì cả hai đầu phải cùng bao gồm chúng. Không thay “message rời broker” bằng “nghiệp vụ thành công” trừ khi hợp đồng bộ dữ liệu chứng minh hai sự kiện tương ứng. Sổ cái lệch là dấu hiệu cần xem lại phạm vi hoặc dữ liệu, không phải lý do sửa số cho khớp.

## 6. Dịch vụ phụ trợ: phân biệt đích chậm và chờ ở phía ứng dụng

### Cơ sở dữ liệu

Tách thời gian **xin một kết nối từ pool** với thời gian **thực thi thao tác sau khi có kết nối**. Pool nằm trong ứng dụng có thể gây chờ dù các truy vấn đã được thực thi vẫn nhanh.

Đọc bản chụp theo nhóm process: dung lượng pool, số đang mượn, số đang chờ, phân bố thời gian xin kết nối, timeout và thời gian giao dịch nếu đã có. Các process thường có pool riêng; tổng dung lượng nhiều pool không phải cấu hình của một pool chung. Cũng không đồng nhất tổng pool của ứng dụng với giới hạn kết nối toàn máy chủ DB.

Nếu chờ pool tăng, thời gian truy vấn ổn định và CPU web thấp, giả thuyết hợp lý là độ trễ tập trung trước giai đoạn truy vấn. Chưa thể kết luận rò rỉ kết nối: giao dịch giữ kết nối lâu, thay đổi phạm vi công việc hoặc khác biệt nguồn đo cũng có thể phù hợp. Chỉ ghi những khả năng có liên hệ với dữ liệu đã có.

### Cache

Đọc tỷ lệ hit với mẫu số rõ ràng, độ trễ thao tác, lỗi và sự kiện loại bỏ nếu có. Miss không mặc nhiên là lỗi: cache mới, thay đổi tập dữ liệu hoặc chính sách hợp lệ đều có thể làm tỷ lệ hit thay đổi. Cần xem ứng dụng có vẫn trả kết quả đúng và phần việc chuyển sang DB có tăng trong cùng phạm vi hay không. Không biến một tỷ lệ hit đơn lẻ thành kết luận “cache hỏng”.

### Broker và các phụ thuộc khác

Số consumer đăng ký không chứng minh có kết quả hoàn tất; số kết nối không chứng minh trao đổi thành công. Với broker, đọc thêm ready, unacknowledged, tốc độ và lỗi đã được xuất sẵn. Với lưu trữ hoặc dịch vụ phụ trợ, dùng thời gian thao tác và nhóm lỗi ở phía ứng dụng đã lưu; không cần thông tin truy cập thật để lập nhận định từ các bằng chứng này.

### Đường thu thập telemetry

Độ trễ nhận mẫu, khoảng trống dữ liệu và tính đầy đủ cũng cần được đưa vào báo cáo. Một nguồn phụ thuộc mất số liệu đúng lúc web chậm là **điểm mù cần nêu rõ**, không phải bằng chứng phụ thuộc đó hoạt động tốt hay đã ngừng hoạt động.

## 7. Sản phẩm mẫu: tiến trình đủ nhưng kết quả xấu đi

### 7.1. Đề bài và hợp đồng dữ liệu

Bộ dữ liệu giả `demo-reporting` được quan sát ở ba thời điểm UTC của cùng một ngày giả định. Không có thay đổi phát hành hoặc restart; các counter giữ nguyên nguồn và định nghĩa. Mỗi snapshot có tuổi nhận mẫu 2 giây và đủ các nguồn được kỳ vọng. Thời lượng giữa hai mốc liên tiếp là 300 giây.

Các giả định riêng của tình huống:

1. Web đếm request nghiệp vụ đã hoàn tất; `5xx` là tập con của tổng này. Không có thay đổi tập route được đếm.
2. `web_le_0_5s_total` là bucket tích lũy đếm request hoàn tất trong không quá 0,5 giây, cùng tập với tổng request.
3. Queue `reports` không có retry, requeue, message hết hạn, bị loại bỏ hoặc chuyển queue trong hai cửa sổ. Các message đều đã đủ điều kiện chạy.
4. `broker_departed_total` chỉ đếm message rời tập ready + unacknowledged sau xác nhận hoàn tất. Trong ca giả này, mỗi lần thành công tương ứng đúng một message đó và một báo cáo hoàn tất.
5. Hai nhóm web và worker có pool riêng. Các số dung lượng dưới đây là tổng các pool thuộc đúng nhóm, không phải một pool dùng chung giữa các process.
6. Các p95 là phân vị của cửa sổ 5 phút kết thúc tại mốc ghi trong bảng, đã được tính từ dữ liệu phân bố cùng phạm vi. Chúng không phải trung bình p95 từng process.

| Trường | 09:00 | 09:05 | 09:10 |
|---|---:|---:|---:|
| Web đang phục vụ / kỳ vọng | 4 / 4 | 4 / 4 | 4 / 4 |
| Worker quan sát / kỳ vọng | 2 / 2 | 2 / 2 | 2 / 2 |
| Lần chạy worker active / số chỗ thực thi được khai báo | 4 / 4 | 4 / 4 | 4 / 4 |
| Tuổi heartbeat worker lớn nhất, giây | 8 | 9 | 8 |
| `web_completed_total` | 10.000 | 13.000 | 16.000 |
| `web_5xx_total` | 100 | 145 | 235 |
| `web_le_0_5s_total` | 9.500 | 12.320 | 14.960 |
| CPU web trung bình, % theo quy ước của bộ dữ liệu | 22 | 24 | 23 |
| Độ trễ event loop web p95, giây | 0,012 | 0,014 | 0,015 |
| `broker_received_total` | 5.000 | 6.200 | 7.400 |
| `broker_departed_total` | 4.800 | 5.700 | 6.600 |
| `worker_success_total` | 4.000 | 4.900 | 5.800 |
| Queue ready, message | 120 | 420 | 720 |
| Queue unacknowledged, message | 8 | 8 | 8 |
| Tuổi công việc ready lâu nhất, giây | 20 | 180 | 420 |
| Thời gian thực thi worker p95, giây | 1,0 | 2,6 | 5,2 |
| Pool nhóm web đang mượn / dung lượng | 8 / 8 | 8 / 8 | 8 / 8 |
| Chờ pool web p95, giây | 0,010 | 0,240 | 0,650 |
| Pool nhóm worker đang mượn / dung lượng | 4 / 4 | 4 / 4 | 4 / 4 |
| Chờ pool worker p95, giây | 0,020 | 0,500 | 1,100 |
| Thời gian thao tác DB sau khi có kết nối p95, giây | 0,020 | 0,025 | 0,026 |

Mục tiêu học tập được đặt riêng cho ca này, **không phải ngưỡng mặc định cho production**:

- Không quá 1% request nghiệp vụ hoàn tất mang mã `5xx` trong mỗi cửa sổ 5 phút.
- Ít nhất 95% request hoàn tất không quá 0,5 giây trong cùng cửa sổ.
- Công việc ready lâu nhất không chờ quá 120 giây.

Hai dòng log giả đã có sẵn trong gói dữ liệu:

```json
{"timestamp":"09:09:40Z","role":"web","event":"request_finished","route_template":"/reports/{report_id}","status":503,"duration_s":0.810,"db_pool_wait_s":0.650,"error_type":"DbAcquireTimeout","correlation_id":"demo-corr-17","release":"demo-r7"}
{"timestamp":"09:09:45Z","role":"worker","event":"task_attempt_finished","task_name":"build_report","outcome":"success","duration_s":5.200,"db_pool_wait_s":1.100,"correlation_id":"demo-corr-18","release":"demo-r7"}
```

Đây là thời điểm rút gọn để ghép với bảng, không phải timestamp ISO 8601 đầy đủ. Hai correlation ID khác nhau nên hai log không được coi là cùng một giao dịch. Một dòng log cũng không đại diện cho toàn bộ phân bố.

**Yêu cầu:** tính kết quả từng cửa sổ; xác định ảnh hưởng đã có bằng chứng; đề xuất giả thuyết ưu tiên và ghi rõ điều chưa biết. Không đề xuất hay thực hiện thay đổi dịch vụ từ dữ liệu bài tập.

### 7.2. Tự đối chiếu phép tính

| Chỉ số suy ra | 09:00–09:05 | 09:05–09:10 |
|---|---:|---:|
| Request hoàn tất | 3.000 | 3.000 |
| Tốc độ hoàn tất | 10 request/giây | 10 request/giây |
| Request `5xx` | 45 | 90 |
| Tỷ lệ `5xx` | 1,5% | 3,0% |
| Request không quá 0,5 giây | 2.820 | 2.640 |
| Tỷ lệ đạt 0,5 giây | 94% | 88% |
| Message nhận vào | 1.200 | 1.200 |
| Message rời tập theo dõi | 900 | 900 |
| Tồn ready + unacknowledged tăng | 300 | 300 |

Ví dụ sổ cái cửa sổ đầu: tồn đầu `120 + 8 = 128`, tồn cuối `420 + 8 = 428`; chênh lệch `300 = 1.200 - 900`. Cửa sổ sau tăng từ 428 lên 728, cũng là 300. Tốc độ nhận vào là 4 message/giây, rời tập theo dõi là 3 message/giây. Chỉ trong các giả định đã nêu, tốc độ hoàn tất báo cáo tương ứng là 3 báo cáo/giây.

### 7.3. Tách sự thật, giả thuyết và khoảng trống

**Đã có bằng chứng:** số tiến trình đạt kỳ vọng nhưng cả hai mục tiêu web đều không đạt ở hai cửa sổ; queue ready tăng, công việc cũ nhất vượt 120 giây ở 09:05 và 09:10. Không thể kết luận “hệ thống khỏe” từ số process hoặc heartbeat. Ở 09:10, tuổi công việc ready lớn nhất là 420 giây, tức 7 phút.

**Giả thuyết ưu tiên:** chờ lấy kết nối ở phía ứng dụng là một điểm cần được nhóm sở hữu xem xét. Cả web và worker đều có p95 chờ pool tăng; log web nêu `DbAcquireTimeout`, trong khi thời gian thao tác DB sau khi có kết nối thay đổi ít. Đây là suy luận từ các tín hiệu cùng xuất hiện, chưa phải bằng chứng nhân quả hay kết luận DB ngừng hoạt động.

**Chưa biết:** các kết nối được giữ bao lâu, thời gian giao dịch, phân bố theo từng process, lịch sử trước 09:00 và mức bao phủ của các log ngoài hai dòng mẫu. Chưa đủ để xác nhận rò rỉ kết nối, truy vấn cụ thể có lỗi hoặc một bản phát hành gây ra sự cố. Không có căn cứ để suy ra tăng số worker sẽ giải quyết được vấn đề; thêm người cùng chờ một tài nguyên chưa được hiểu rõ có thể không giúp ích.

### 7.4. Phân tích thiết kế và nhánh ngoại lệ

Sản phẩm đầu-cuối của ca này gồm bảng phép tính ở mục 7.2, nhận định có giới hạn ở mục 7.3, hàm tính toán thuần ở mục 8 và phiếu kết luận hoàn chỉnh ở mục 10. Người học đi từ dữ kiện giả đã cho đến bản nhận định có thể tự đối chiếu, không cần một dịch vụ đang chạy.

Ba lựa chọn thiết kế cần giữ khi lập sản phẩm:

1. **Kiểm tra hợp đồng trước phép tính:** chỉ hiệu các counter cùng nguồn, thế hệ và định nghĩa; việc này ngăn một lần reset bị diễn giải thành tốc độ âm hoặc một tỷ lệ có vẻ hợp lệ nhưng sai phạm vi.
2. **Tách các tập được đếm:** web đếm request hoàn tất, broker đếm message, worker đếm lần chạy. Chỉ ca này mới cho phép ánh xạ một lần thành công sang một báo cáo, nên kết luận không được áp dụng nguyên xi cho dữ liệu có retry.
3. **Tách kết quả khỏi nguyên nhân:** tỷ lệ lỗi và đúng hạn chứng minh ảnh hưởng; chờ pool tăng chỉ hỗ trợ giả thuyết. Phiếu kết luận giữ cả phần chưa biết để tránh biến tương quan thành yêu cầu thay đổi dịch vụ.

**Nhánh ngoại lệ độc lập:** giả sử thay bản lưu worker cuối bằng mẫu có tuổi 90 giây, trong khi hợp đồng của nhánh chỉ chấp nhận tối đa 30 giây. Khi đó phiếu phải ghi “Worker: mẫu cũ 90 giây; trạng thái hiện tại chưa rõ”, không tiếp tục khẳng định số worker hiện tại đạt kỳ vọng. Nếu dữ liệu web vẫn đầy đủ và mới, giữ phép tính web trong phạm vi riêng; không thay số worker thiếu bằng 0 và không kết luận worker đã chết. Các con số 90/30 giây chỉ dùng cho nhánh giả này, không sửa dữ kiện của ca chính.

## 8. Ví dụ Python chỉ tính toán trên hai snapshot có sẵn

Đoạn mã sau là hàm thuần cho bài đọc ngoại tuyến: không có mạng, đọc file, khởi chạy process hay tạo task. Nó chỉ tính phần số học web; không phải chương trình giám sát hoặc cơ chế quyết định thay đổi dịch vụ. Để ngắn gọn, hợp đồng đầu vào yêu cầu hai mẫu cùng nguồn, cùng phiên bản định nghĩa, cùng thế hệ và đã được xác nhận không reset giữa hai mốc.

```python
def summarize_window(previous, current):
    identity_fields = ("series_key", "generation", "definition_version")
    for field in identity_fields:
        if not previous.get(field) or previous.get(field) != current.get(field):
            return {"quality": "unknown", "reason": "identity_changed_or_missing"}

    for snapshot in (previous, current):
        if snapshot.get("complete") is not True:
            return {"quality": "unknown", "reason": "incomplete_snapshot"}
        age = snapshot.get("age_s")
        if type(age) not in (int, float) or not (0 <= age <= 30):
            return {"quality": "unknown", "reason": "stale_or_invalid_age"}
        at = snapshot.get("at_s")
        if type(at) not in (int, float) or not (0 <= at < float("inf")):
            return {"quality": "unknown", "reason": "invalid_time"}

    elapsed = current["at_s"] - previous["at_s"]
    if elapsed <= 0:
        return {"quality": "unknown", "reason": "invalid_window"}

    deltas = {}
    for field in ("completed_total", "errors_total", "le_0_5s_total"):
        old = previous.get(field)
        new = current.get(field)
        if type(old) is not int or type(new) is not int or old < 0 or new < old:
            return {"quality": "unknown", "reason": "invalid_counter_or_reset"}
        deltas[field] = new - old

    total = deltas["completed_total"]
    if deltas["errors_total"] > total or deltas["le_0_5s_total"] > total:
        return {"quality": "unknown", "reason": "inconsistent_subsets"}
    if total == 0:
        return {"quality": "valid", "completed": 0, "ratios": None}

    return {
        "quality": "valid",
        "completed": total,
        "completed_per_s": total / elapsed,
        "error_ratio": deltas["errors_total"] / total,
        "within_0_5s_ratio": deltas["le_0_5s_total"] / total,
    }


previous = {
    "series_key": "demo-web-all", "generation": "demo-g1",
    "definition_version": "demo-v1", "complete": True,
    "at_s": 300, "age_s": 2,
    "completed_total": 13000, "errors_total": 145, "le_0_5s_total": 12320,
}
current = {
    "series_key": "demo-web-all", "generation": "demo-g1",
    "definition_version": "demo-v1", "complete": True,
    "at_s": 600, "age_s": 2,
    "completed_total": 16000, "errors_total": 235, "le_0_5s_total": 14960,
}
```

Kết quả kỳ vọng khi đối chiếu bằng số học cho cặp này: `completed = 3000`, `completed_per_s = 10.0`, `error_ratio = 0.03`, `within_0_5s_ratio = 0.88`. Mốc `at_s` là giây tương đối của bài tập, không phải thời gian Unix. Ngưỡng tuổi mẫu 30 giây chỉ thuộc ví dụ. Hàm không phát hiện được reset ẩn giữa hai mẫu, sai lệch đồng hồ bên ngoài hoặc một định nghĩa nguồn bị khai báo sai; các điều kiện đó phải được xác nhận trong hợp đồng dữ liệu.

## 9. Từ dashboard sang nhận định và cảnh báo có trách nhiệm

### 9.1. Cách sắp xếp thông tin

Một trang tổng quan ngoại tuyến dễ đọc nên bắt đầu bằng kết quả người dùng, tiếp theo là web và tác vụ nền, sau đó mới là chi tiết tài nguyên:

1. Tỷ lệ lỗi, tỷ lệ đúng hạn, công việc hoàn tất theo định nghĩa nghiệp vụ.
2. Request đang xử lý; worker active; queue ready, unacknowledged và tuổi công việc.
3. Pool, thời gian phụ thuộc, tài nguyên và vòng đời từng instance.
4. Độ mới mẫu, nguồn bị thiếu, mốc phát hành và thay đổi định nghĩa.

Mọi biểu đồ cần có đơn vị, phạm vi và cửa sổ. Mốc thay đổi phát hành là ngữ cảnh, không phải bằng chứng tự động về nguyên nhân. Không phối màu trạng thái “đạt” cho dữ liệu không tồn tại.

### 9.2. Quy tắc giả định để thảo luận trên dữ liệu đã lưu

| Điều kiện trong ca học tập | Cách diễn giải | Phần cần kèm theo trong báo cáo |
|---|---|---|
| Lỗi hoặc tỷ lệ đúng hạn không đạt ở hai cửa sổ liên tiếp | Có ảnh hưởng kéo dài theo mục tiêu giả định | Mẫu số, hai cửa sổ, route/nhóm công việc nếu có |
| Tuổi ready vượt 120 giây | Công việc đủ điều kiện đang chờ quá mục tiêu | Tuổi, số lượng, nhóm queue và độ mới mẫu |
| Mẫu quá cũ hoặc thiếu nguồn | Khả năng quan sát không đủ | Nguồn thiếu, thời điểm cuối cùng đáng tin, kết luận bị giới hạn |
| Một instance khác hẳn phần còn lại | Có sự khác biệt cần giải thích | Thế hệ, vai trò, phiên bản và số liệu của instance |
| Pool chờ tăng nhưng chưa có vi phạm kết quả | Dấu hiệu cần theo dõi trong hồ sơ phân tích | Xu hướng và giới hạn, không nâng thành kết luận nguyên nhân |

Các điều kiện trên là quy tắc đánh giá ca giả, không phải cấu hình cảnh báo đã triển khai. Hệ thống thật phải có mục tiêu được thống nhất, nhóm chịu trách nhiệm và chính sách phản hồi riêng. Không có một ngưỡng CPU, số task hoặc độ sâu queue phù hợp với mọi ứng dụng.

Gom các dấu hiệu liên quan trong cùng một hồ sơ giúp người đọc thấy web và worker cùng chờ DB. Việc gom không được làm mất bằng chứng riêng, lấp khoảng trống mẫu hoặc đổi giá trị lỗi thành thành công. Nếu vừa có vi phạm kết quả vừa có nguồn telemetry thiếu, báo cả hai.

## 10. Quy trình phân tích và bàn giao không can thiệp dịch vụ

Trong phạm vi bài này, một runbook là trình tự đọc tài liệu và dữ liệu đã có:

1. **Xác nhận phạm vi:** đúng ứng dụng, vai trò, queue, môi trường giả và thời gian cần xem xét.
2. **Kiểm tra độ tin cậy:** nguồn đủ không, mẫu cũ không, đơn vị/cửa sổ có tương thích, có restart hoặc thay đổi thành viên không.
3. **Định lượng ảnh hưởng:** tính tỷ lệ bằng mẫu số đúng, tách web hoàn tất với công việc nền hoàn tất.
4. **Đọc chuỗi phụ thuộc:** web → broker → worker → DB/cache; đối chiếu mốc thời gian, không mặc định quan hệ nhân quả.
5. **Ghép bằng chứng:** dùng log/trace đã được phép lưu; chỉ nối giao dịch khi định danh thực sự tương ứng.
6. **Ghi giả thuyết có giới hạn:** nêu điều gì ủng hộ, điều gì còn thiếu và điều gì có thể bác bỏ nhận định đó trong dữ liệu bổ sung được phép xem xét.
7. **Bàn giao:** gửi nhận định cho người có trách nhiệm theo quy trình được ủy quyền. Việc gửi cảnh báo hoặc thay đổi dịch vụ nằm ngoài bài tập này.

Mẫu kết luận cho ca ở mục 7:

```text
Phạm vi: demo-reporting, 09:00–09:10 UTC, dữ liệu giả ngoại tuyến.
Chất lượng: đủ nguồn theo hợp đồng, tuổi mẫu 2 giây, không restart.
Ảnh hưởng: hai cửa sổ có 5xx lần lượt 1,5% và 3,0%;
           tỷ lệ <=0,5 giây là 94% và 88%, đều không đạt mục tiêu ca học tập.
Tác vụ nền: tồn ready + unacknowledged tăng 300 mỗi 5 phút;
           tuổi ready lớn nhất đạt 420 giây lúc 09:10.
Bằng chứng liên quan: chờ pool tăng ở web và worker;
                     có log web DbAcquireTimeout; thời gian DB sau cấp kết nối ít đổi.
Giả thuyết ưu tiên: thời gian chờ tài nguyên kết nối phía ứng dụng cần được xem xét.
Chưa xác nhận: nguyên nhân giữ kết nối lâu, phạm vi theo instance,
               quan hệ nhân quả hoặc nhu cầu thay đổi cấu hình.
Hành động đã thực hiện: chỉ phân tích dữ liệu đã cung cấp; không can thiệp dịch vụ.
```

Một kết luận tốt không nhất thiết phải nêu được nguyên nhân cuối cùng. Nó phải giúp người tiếp nhận biết điều gì chắc chắn, điều gì còn là giả thuyết và vì sao chưa nên thay đổi hệ thống dựa trên một dấu hiệu đơn lẻ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Báo hệ thống khỏe vì có đủ process và heartbeat mới | Nhầm sự hiện diện với kết quả; request có thể lỗi trong khi worker vẫn báo sống | Ghi riêng số process và kết quả; trong ca mẫu phải báo lỗi 1,5% rồi 3,0% dù đủ process |
| Trừ counter giảm rồi báo tốc độ âm | Reset hoặc thay nguồn khiến hai đầu không còn so sánh được | Đánh dấu cặp không hợp lệ, ghi thế hệ/nguồn cần đối chiếu; không tự kẹp hiệu âm về 0 |
| Cộng ready, unacknowledged và active thành tổng công việc | Các tập broker và worker có thể trùng; active không cùng ngữ nghĩa với message | Lập sổ cái trên đúng tập ready + unacknowledged; trình bày active ở cột riêng |
| Lấy trung bình p95 của các process | Phân vị không cộng tuyến tính; phân bố và trọng số bị mất | Dùng phân bố tương thích nếu có; nếu chỉ có hai p95, giữ hai giá trị và ghi chưa tính được p95 chung |
| Gán mẫu thiếu/cũ thành 0 rồi tô trạng thái đạt | Che điểm mù và tạo kết luận khỏe giả | Hiển thị “thiếu/cũ, chưa rõ”, tuổi mẫu và mốc cuối đáng tin; giữ kết luận của nguồn còn hợp lệ |
| Kết luận DB truy vấn chậm từ thời gian chờ pool | Gộp hai giai đoạn chờ và thực thi, dễ quy sai nguyên nhân | Tách p95 xin kết nối với p95 thao tác sau cấp kết nối; ca mẫu chỉ hỗ trợ giả thuyết chờ tài nguyên phía ứng dụng |
| Đưa email, token hoặc ID báo cáo vào nhãn metric | Lộ dữ liệu và tạo tập nhãn tăng không giới hạn | Dùng route mẫu và nhóm thao tác hữu hạn; chỉ giữ mã liên kết giả được phép trong log, không đưa bí mật vào bản nhận định |

## Bài thực hành

Bốn bài dưới đây độc lập, dùng dữ liệu tổng hợp thuộc nhóm học tập. Chỉ tính và viết câu trả lời trên dữ liệu tĩnh; không chạy mã, gọi API, gửi request/task hoặc thay đổi dịch vụ.

### Bài 1. Tính kết quả một cửa sổ web

Hai mẫu cách nhau 240 giây, cùng nguồn, thế hệ, định nghĩa và không reset; mẫu mới đầy đủ, tuổi 2 giây. Counter request hoàn tất tăng từ 4.000 lên 5.200; counter `5xx` từ 60 lên 78; bucket request hoàn tất không quá 0,5 giây từ 3.800 lên 4.940. Mục tiêu riêng của bài: lỗi không quá 1%, ít nhất 95% hoàn tất không quá 0,5 giây.

**Đầu ra:** bảng gồm delta request, tốc độ request/giây, delta lỗi, tỷ lệ lỗi, tỷ lệ đạt 0,5 giây và kết luận cho từng mục tiêu, kèm mẫu số.

### Bài 2. Phân loại dữ liệu biên của hàm thuần

Đọc hàm `summarize_window` ở mục 8, không thực thi. Mỗi hàng dưới là một cặp độc lập có cùng `series_key`, `generation`, `definition_version` hợp lệ; hai mẫu đều `complete = True`, thời gian tương đối lần lượt 0 và 60 giây. Tuổi mẫu đầu là 2 giây. Bộ ba counter lần lượt là `(completed_total, errors_total, le_0_5s_total)`.

| Cặp | Bộ ba đầu | Bộ ba cuối | Tuổi mẫu cuối, giây |
|---|---|---|---:|
| A | (100, 4, 90) | (100, 4, 90) | 2 |
| B | (100, 4, 90) | (80, 5, 75) | 2 |
| C | (100, 4, 90) | (160, 5, 145) | 45 |
| D | (100, 4, 90) | (160, 65, 145) | 2 |

**Đầu ra:** với từng cặp, ghi `quality` và `reason` hoặc kết quả trả về tương ứng; giải thích vì sao không thể đồng loạt ghi 0% lỗi. Với A không có reset; B cố ý có counter giảm để kiểm tra nhánh từ chối; C và D không có reset.

### Bài 3. Đối chiếu sổ cái queue có lần thử lại

Hai bản chụp cách nhau 300 giây có cùng phạm vi broker, đầy đủ và mới, không reset. Tồn đầu là 40 ready + 10 unacknowledged; tồn cuối là 95 ready + 15 unacknowledged. Counter message nhận vào tăng từ 500 lên 800; counter rời tập theo dõi tăng từ 450 lên 690. Định nghĩa nhận/rời đã bao gồm đầy đủ các sự kiện làm đổi tập, không có luồng ẩn khác. Worker success tăng từ 1.000 lên 1.280 và là số lần chạy, có thể gồm nhiều lần chạy của cùng công việc. Tuổi ready lâu nhất cuối cửa sổ là 70 giây; mục tiêu riêng là không quá 60 giây.

**Đầu ra:** tính tồn đầu/cuối, chênh lệch, tốc độ nhận/rời; xác nhận sổ cái có khớp không. Nêu kết luận đúng hạn và vì sao không được báo 280 công việc nghiệp vụ duy nhất hoàn tất.

### Bài 4. Viết nhận định khi một nguồn bị cũ

Hai cửa sổ web liên tiếp, mỗi cửa sổ 120 giây, có dữ liệu đầy đủ, cùng phạm vi và thế hệ. Bảng là số lượng của từng cửa sổ, không phải counter tích lũy:

| Trường | Cửa sổ trước | Cửa sổ sau |
|---|---:|---:|
| Request hoàn tất | 600 | 600 |
| Request `5xx` | 3 | 12 |
| Request không quá 0,5 giây | 588 | 540 |
| Chờ pool web p95, giây | 0,030 | 0,350 |
| Thao tác DB sau cấp kết nối p95, giây | 0,020 | 0,020 |

Mẫu web cuối có tuổi 2 giây. Mẫu worker/queue cuối có tuổi 120 giây; hợp đồng nhánh này chỉ chấp nhận 30 giây. Mẫu cũ từng ghi 2/2 worker, ready = 5, unacknowledged = 1 và tuổi ready lớn nhất = 10 giây. Không có dữ liệu worker/queue mới hơn. Mục tiêu web riêng: lỗi không quá 1%, ít nhất 95% hoàn tất không quá 0,5 giây.

**Đầu ra:** phiếu 6 ý gồm chất lượng dữ liệu; tỷ lệ web và đạt/không đạt theo từng cửa sổ; giới hạn kết luận worker/queue; bằng chứng phụ thuộc; giả thuyết kèm điều chưa biết; phạm vi hành động đã thực hiện. Không biến phiếu thành lệnh can thiệp dịch vụ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** delta request = 1.200, tốc độ = 1.200/240 = 5 request/giây; delta lỗi = 18 nên tỷ lệ lỗi = 18/1.200 = 1,5%, không đạt 1%. Delta bucket = 1.140 nên tỷ lệ đúng hạn = 1.140/1.200 = 95%, đạt mục tiêu vì điều kiện là “ít nhất”. Hai tỷ lệ cùng dùng request hoàn tất trong cửa sổ làm mẫu số.
2. **Bài 2:** A trả `quality = valid`, `completed = 0`, `ratios = None`: không có request hoàn tất nên mẫu số bằng 0, không phải 0% lỗi. B trả `quality = unknown`, `reason = invalid_counter_or_reset` vì counter giảm. C trả `quality = unknown`, `reason = stale_or_invalid_age` vì 45 > 30 giây theo hàm. D trả `quality = unknown`, `reason = inconsistent_subsets`: delta lỗi 61 lớn hơn delta request 60, không thể là tập con cùng phạm vi. Ba nhánh bị từ chối không tạo ra một tỷ lệ đáng tin.
3. **Bài 3:** tồn đầu 50, cuối 110, tăng 60 message. Nhận 300, rời 240 nên 50 + 300 - 240 = 110, sổ cái khớp. Tốc độ lần lượt 1 và 0,8 message/giây. Tuổi 70 > 60 giây cho thấy mục tiêu riêng không đạt. Delta success = 280 chỉ là số lần chạy thành công; chưa có ánh xạ sang công việc duy nhất và không được thay cho 240 message rời tập broker.
4. **Bài 4:** (1) web mới và đủ; worker/queue cũ 120 > 30 giây. (2) Lỗi lần lượt 3/600 = 0,5% đạt và 12/600 = 2% không đạt; đúng hạn 588/600 = 98% đạt và 540/600 = 90% không đạt. Chỉ cửa sổ sau vi phạm, chưa có hai cửa sổ vi phạm liên tiếp. (3) Không xác nhận hiện tại có 2/2 worker hoặc queue còn trong hạn; các số cũ chỉ là lịch sử. (4) Chờ pool web tăng, thời gian thao tác DB được cung cấp không đổi. (5) Giả thuyết là thời gian chờ trước khi có kết nối góp phần vào độ trễ; chưa biết thời gian giữ kết nối và phân bố theo instance, chưa chứng minh nguyên nhân. (6) Chỉ đối chiếu dữ liệu giả đã lưu, không gửi cảnh báo hay đổi dịch vụ. Cách viết này giữ kết luận web hợp lệ mà không lấp điểm mù worker.

</details>

## Câu hỏi tự kiểm tra

### Đề tự làm

1. Trong cùng thế hệ, hai snapshot có counter thành công lần lượt là 8.000 và 120. Có được báo tốc độ âm không? Cần đánh dấu điều gì?
2. Queue có `ready = 0`, `unacknowledged = 6`, worker báo 3 lần chạy active. Có kết luận không còn công việc hoặc có đúng 3 công việc lỗi không?
3. Hai nhóm xử lý có p95 lần lượt 0,2 và 2 giây. Vì sao 1,1 giây chưa phải p95 toàn hệ thống?
4. Snapshot web đầy đủ nhưng snapshot worker cuối cùng đã cũ hơn hợp đồng cho phép. Trên báo cáo nên biểu diễn phần worker thế nào?
5. Dùng bảng mục 7 để tính số request vượt 0,5 giây trong cửa sổ 09:05–09:10. Vì sao không thể suy ra thời gian chậm nhất?
6. Một ID không được biết trong bản lưu result backend của Celery 5.5.3 mang trạng thái `PENDING`. Có đủ để kết luận ID đó chắc chắn đang nằm ở broker không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

### Gợi ý đối chiếu

1. Không. Hai mẫu không đủ điều kiện tính delta thông thường. Có thể có reset, thay đổi nguồn hoặc sai khai báo thế hệ; ghi “chưa xác định” cho tốc độ cần suy ra từ cặp đó.
2. Không cho cả hai kết luận. Ready chỉ là một tập trạng thái; unacknowledged không tương đương active, cũng không phải bộ đếm lỗi.
3. Phân vị không cộng tuyến tính. Cần dữ liệu phân bố tương thích và trọng số theo số quan sát; trung bình hai phân vị bỏ mất cấu trúc phân bố.
4. Ghi dữ liệu worker cũ hoặc chưa rõ, kèm thời điểm mẫu cuối đáng tin. Giữ kết luận web trong phạm vi được chứng minh, không tô xanh worker và cũng không tự xác nhận worker đã chết.
5. Có `3.000 - 2.640 = 360` request vượt ngưỡng. Bucket chỉ cho số lượng dưới một ranh giới, không cho giá trị cực đại.
6. Không. `PENDING` còn có nghĩa chưa được biết đến; cần hợp đồng và bằng chứng khác trong bộ dữ liệu để nói về vị trí công việc.

</details>

## Checklist trước khi xuất bản

- [ ] Phiếu nhận định ghi đúng ứng dụng giả, vai trò, queue và cửa sổ; không trộn dữ kiện của các bài độc lập.
- [ ] Mỗi phép so sánh đã kiểm tra nguồn, thế hệ, định nghĩa, đơn vị, cửa sổ và thay đổi thành viên.
- [ ] Chất lượng dữ liệu và biểu hiện dịch vụ có hai kết luận riêng; mẫu thiếu/cũ được ghi rõ tuổi và mốc cuối đáng tin.
- [ ] Tỷ lệ lỗi và đúng hạn dùng delta cùng tập request hoàn tất; trường hợp mẫu số 0 không bị ghi thành 0%.
- [ ] Counter giảm hoặc không nhất quán được đánh dấu chưa xác định, không bị sửa âm về 0 hay suy diễn số bị mất.
- [ ] Sổ cái queue dùng cùng tập ở hai đầu; active, unacknowledged, lần thử và công việc duy nhất không bị cộng trùng.
- [ ] Phân vị có phạm vi/cửa sổ rõ ràng; không có p95 toàn nhóm được tạo bằng trung bình p95 thành phần.
- [ ] Chờ pool và thời gian thao tác sau cấp kết nối được tách; giả thuyết không được trình bày thành nguyên nhân đã xác nhận.
- [ ] Bản nhận định không chứa bí mật, dữ liệu thật hoặc nhãn vô hạn; các ID minh họa đều giả và dùng đúng chỗ.
- [ ] Mỗi kết luận có số liệu hoặc giới hạn kèm theo; không có đề xuất tự tăng tài nguyên, che tín hiệu hay can thiệp từ bài tập.
- [ ] Sản phẩm chỉ là tài liệu và phép tính trên dữ liệu tĩnh; không cài/chạy dịch vụ, thăm dò endpoint hoặc tạo request/task.

## Tài liệu tham khảo

Các liên kết sau là tài liệu của dự án, dùng để đối chiếu thuật ngữ, không phải chỉ dẫn chạy công cụ trong bài tập:

- [Prometheus: Metric types](https://prometheus.io/docs/concepts/metric_types/) và [Histograms and summaries](https://prometheus.io/docs/practices/histograms/): kiểu số liệu và cách đọc phân bố.
- [Prometheus Python client: Multiprocess Mode](https://prometheus.github.io/client_python/multiprocess/): ranh giới hợp nhất số liệu giữa các tiến trình Python.
- [Celery 5.5.3: Monitoring](https://docs.celeryq.dev/en/v5.5.3/userguide/monitoring.html) và [Tasks](https://docs.celeryq.dev/en/v5.5.3/userguide/tasks.html): trạng thái worker/task và ý nghĩa của các trạng thái kết quả.
- [RabbitMQ 4.1: Queues](https://www.rabbitmq.com/docs/4.1/queues): mô hình message và số liệu queue theo phiên bản được nêu.
- [OpenTelemetry: HTTP attributes](https://opentelemetry.io/docs/specs/semconv/registry/attributes/http/): route mẫu và giới hạn cardinality.

Các metric minh họa, ngưỡng, dữ liệu và hàm Python là thiết kế riêng của bài học. Khi đánh giá tài liệu cho một ứng dụng khác, cần kiểm tra lại phiên bản thư viện, loại worker, broker, cơ chế acknowledgement và định nghĩa nguồn đo. Không suy rộng các giá trị mặc định giữa phiên bản hoặc biến kết quả phân tích ngoại tuyến thành một hành động vận hành tự động.
