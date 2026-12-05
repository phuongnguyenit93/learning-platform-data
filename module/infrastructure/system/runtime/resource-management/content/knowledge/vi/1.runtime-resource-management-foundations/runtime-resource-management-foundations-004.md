# Thông lượng, độ trễ, mức sử dụng và mức bão hòa tài nguyên

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học tìm hiểu cách quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để phát hiện nghẽn hoặc rò rỉ. Bốn khái niệm **thông lượng (throughput), độ trễ (latency), mức sử dụng (utilization) và mức bão hòa (saturation)** là nền tảng để đọc các chỉ số đó và quyết định hệ thống cần tối ưu ở đâu.

Bốn khái niệm có liên hệ chặt chẽ nhưng mô tả những khía cạnh khác nhau. Thông lượng cho biết hệ thống hoàn thành được bao nhiêu công việc. Độ trễ cho biết mỗi công việc phải chờ bao lâu. Mức sử dụng cho biết tài nguyên đang được dùng đến đâu so với năng lực sẵn có. Mức bão hòa cho biết tài nguyên có đang trở thành giới hạn khiến công việc phải xếp hàng, bị từ chối hoặc thất bại hay không. Không thể đánh giá sức khỏe runtime chỉ bằng một chỉ số riêng lẻ.

## 1. Thông lượng: hệ thống hoàn thành được bao nhiêu công việc?

**Thông lượng** là lượng công việc hệ thống hoàn thành trong một đơn vị thời gian. Với dịch vụ HTTP, đơn vị thường là request/giây (requests per second, RPS). Với hệ thống xử lý sự kiện, đơn vị có thể là message/giây; với tác vụ nền, có thể là job/phút hoặc bản ghi/giây.

Nếu trong 10 giây một dịch vụ hoàn tất 8.000 request thì thông lượng trung bình trong khoảng đo là:

\[
X = \frac{8.000\ \text{request}}{10\ \text{giây}} = 800\ \text{request/giây}
\]

Ký hiệu \(X\) thường được dùng cho thông lượng hoàn thành. Cần phân biệt nó với **tốc độ request đi vào** (arrival rate, ký hiệu \(\lambda\)). Khi hệ thống ổn định, không mất hoặc loại bỏ công việc và đo trên khoảng đủ dài, thông lượng hoàn thành thường xấp xỉ tốc độ đi vào. Khi hệ thống quá tải, hai giá trị có thể khác nhau đáng kể: request đến nhanh hơn khả năng xử lý, hàng đợi tăng lên, request bị timeout hoặc bị từ chối, trong khi thông lượng hoàn thành không tăng thêm.

Thông lượng cũng cần gắn với chất lượng đầu ra. Nếu hệ thống trả về lỗi nhanh, số response/giây có thể cao nhưng số công việc thành công lại thấp. Vì vậy, khi cần đánh giá năng lực phục vụ, hãy theo dõi **goodput** – thông lượng công việc hoàn thành hợp lệ – cùng với tổng thông lượng và tỷ lệ lỗi.

Một con số thông lượng chỉ có ý nghĩa khi biết:

- Đơn vị công việc được đếm là gì: request, message, transaction hay bản ghi.
- Đang đếm công việc nhận vào, bắt đầu xử lý hay hoàn tất thành công.
- Khoảng thời gian lấy mẫu và cách tổng hợp: trung bình 1 phút, cửa sổ 5 phút hay tốc độ tức thời.
- Phạm vi đo: một instance, toàn bộ cụm, một endpoint hay toàn bộ dịch vụ.
- Khối lượng công việc có đồng nhất không. Một request chỉ đọc cache có chi phí rất khác một request thực hiện nhiều truy vấn cơ sở dữ liệu.

Khi so sánh hai phiên bản hoặc hai cấu hình, cần giữ workload tương đương. Tăng RPS bằng cách thay đổi tỷ lệ request nhẹ/nặng không chứng minh rằng năng lực xử lý cùng một loại công việc đã tốt hơn.

## 2. Độ trễ: một công việc mất bao lâu?

**Độ trễ** là thời gian từ một mốc bắt đầu được xác định đến khi công việc hoàn tất. Với request HTTP, phép đo phổ biến là từ lúc server nhận request đến lúc gửi xong response. Ở góc nhìn người dùng, thời gian có thể bắt đầu từ lúc client gửi request và kết thúc khi client nhận đủ response. Hai ranh giới đo khác nhau sẽ cho kết quả khác nhau.

Độ trễ end-to-end thường bao gồm nhiều phần:

1. Thời gian chờ trong hàng đợi trước khi có worker hoặc tài nguyên phục vụ.
2. Thời gian thực thi CPU và thời gian chạy logic ứng dụng.
3. Thời gian chờ tài nguyên dùng chung như connection pool, lock, thread pool hoặc bộ đệm.
4. Thời gian chờ dịch vụ phụ thuộc như cơ sở dữ liệu, cache, hệ thống file hoặc dịch vụ bên ngoài.
5. Thời gian truyền dữ liệu, serialize/deserialize và hoàn tất response.

Không phải request nào cũng trải qua các bước này theo cùng thứ tự; một số công đoạn có thể chạy song song. Tuy vậy, cách phân rã giúp xác định độ trễ phát sinh ở đâu thay vì chỉ nhìn thời gian tổng.

### Đừng chỉ nhìn giá trị trung bình

Độ trễ thường có phân phối lệch: phần lớn request hoàn thành nhanh nhưng một nhóm nhỏ phải chờ rất lâu. Giá trị trung bình có thể che khuất nhóm request chậm đó. Hãy theo dõi các phân vị:

| Chỉ số | Ý nghĩa |
|---|---|
| p50 | 50% request hoàn thành trong thời gian bằng hoặc thấp hơn giá trị này; đại diện cho request ở giữa phân phối. |
| p90 | 90% request hoàn thành trong thời gian bằng hoặc thấp hơn giá trị này. |
| p95 | 95% request hoàn thành trong thời gian bằng hoặc thấp hơn giá trị này; hữu ích để theo dõi nhóm chậm. |
| p99 | 99% request hoàn thành trong thời gian bằng hoặc thấp hơn giá trị này; nhạy với các đuôi độ trễ dài. |
| max | Request chậm nhất trong cửa sổ đo; dễ bị ảnh hưởng bởi một trường hợp bất thường. |

Ví dụ, p50 = 35 ms và p99 = 1.200 ms nghĩa là phần lớn request phản hồi nhanh, nhưng khoảng 1% request có độ trễ từ xấp xỉ 1,2 giây trở lên. Nếu chỉ báo cáo trung bình 60 ms, nhóm request chậm có thể bị bỏ qua.

Phân vị phải được tính từ histogram hoặc dữ liệu phân phối phù hợp. Không nên lấy trung bình p99 của từng instance để suy ra p99 toàn cụm; cách gộp đúng phụ thuộc loại dữ liệu metric. Với Prometheus histogram, có thể tính phân vị từ các bucket đã tổng hợp:

```promql
histogram_quantile(
  0.99,
  sum by (le) (rate(http_server_request_duration_seconds_bucket[5m]))
)
```

Tên metric trong ví dụ chỉ mang tính minh họa; ứng dụng cần dùng đúng tên và nhãn mà thư viện instrumentation đang xuất ra.

## 3. Mức sử dụng: tài nguyên đang được dùng đến đâu?

**Mức sử dụng** là tỷ lệ giữa lượng tài nguyên đang được tiêu thụ và năng lực tài nguyên được cấp hoặc cho phép sử dụng trong một khoảng thời gian. Cách tính phụ thuộc vào loại tài nguyên; không có một công thức duy nhất áp dụng cho mọi metric.

Với CPU, có thể biểu diễn gần đúng mức sử dụng trong cửa sổ đo bằng tỷ lệ thời gian CPU thực sự bận so với tổng năng lực CPU được cấp. Trong container, cần đối chiếu mức CPU dùng với quota hoặc limit của container, không chỉ với tổng số lõi của máy chủ vật lý.

Với các tài nguyên khác, nên theo dõi cả số lượng đang dùng và giới hạn:

| Tài nguyên | Chỉ số mức sử dụng thường gặp | Điểm cần quan sát thêm |
|---|---|---|
| Heap JVM | Heap đang dùng so với heap tối đa; mức dùng sau GC | Tốc độ cấp phát, tần suất và thời gian GC, xu hướng old generation sau nhiều chu kỳ GC |
| Off-heap/direct memory | Dung lượng direct/native memory đang dùng so với giới hạn cấu hình hoặc giới hạn container | Native allocation, bộ nhớ ngoài heap, nguy cơ chạm giới hạn bộ nhớ container |
| Thread và thread pool | Số thread đang hoạt động so với số worker tối đa | Thread đang chạy, đang chờ, bị block; hàng đợi tác vụ và thời gian chờ worker |
| Connection pool | Số connection đang mượn so với tổng connection tối đa | Connection nhàn rỗi, số yêu cầu chờ, thời gian mượn connection và thời gian giữ connection |
| File descriptor | Số descriptor đang mở so với giới hạn tiến trình | Tốc độ mở/đóng, descriptor không được giải phóng, lỗi không mở được file/socket |
| Socket và kết nối mạng | Số kết nối theo trạng thái, số kết nối đang hoạt động | Kết nối tồn đọng, thời gian đóng, timeout và giới hạn hệ điều hành |
| Bộ đệm/hàng đợi | Số phần tử hoặc dung lượng đang chiếm so với sức chứa | Tuổi phần tử lâu nhất, tốc độ tăng hàng đợi và số phần tử bị loại bỏ |

Mức sử dụng cao không tự động đồng nghĩa với sự cố. CPU ở mức cao trong lúc xử lý hiệu quả có thể là dấu hiệu hệ thống đang tận dụng tốt năng lực. Heap có mức dùng cao trước GC nhưng giảm ổn định sau GC có ý nghĩa khác heap liên tục tăng sau mỗi chu kỳ GC. Một pool có 90% connection đang được mượn nhưng không có request chờ cũng khác một pool luôn kín và hàng đợi chờ tăng.

Ngược lại, mức sử dụng thấp cũng không bảo đảm dịch vụ khỏe. Request có thể đang chờ một dịch vụ bên ngoài, chờ lock, chờ connection pool nhỏ hoặc bị giới hạn bởi một tài nguyên khác. Vì thế, mức sử dụng cần được đọc cùng độ trễ, thông lượng và dấu hiệu bão hòa.

## 4. Mức bão hòa: tài nguyên có đang giới hạn công việc?

**Mức bão hòa** mô tả mức độ một tài nguyên không còn đủ năng lực phục vụ nhu cầu hiện tại, khiến công việc phải chờ, bị trì hoãn, bị từ chối hoặc thất bại. Mức bão hòa thường thể hiện qua hàng đợi, thời gian chờ và việc chạm giới hạn; nó không nhất thiết được biểu diễn bằng một phần trăm duy nhất.

Các dấu hiệu điển hình gồm:

- CPU: run queue tăng, thread runnable phải chờ CPU, container bị CPU throttling hoặc độ trễ tăng khi CPU liên tục gần hết quota.
- Heap/GC: chu kỳ GC dày hơn, thời gian dừng tăng, allocation bị chậm, ứng dụng gặp lỗi hết bộ nhớ hoặc container bị hệ điều hành kết thúc do vượt giới hạn bộ nhớ.
- Thread pool: toàn bộ worker bận, tác vụ chờ lâu trong queue, queue đầy hoặc tác vụ mới bị từ chối.
- Connection pool: tất cả connection đều đang được mượn, số yêu cầu chờ tăng, thời gian lấy connection vượt ngưỡng hoặc phát sinh timeout.
- File/socket: tiến trình tiến gần giới hạn descriptor, không tạo được file/socket mới, số kết nối tồn đọng tăng hoặc thao tác kết nối thường xuyên timeout.
- Buffer/queue: queue tăng liên tục, tuổi message lớn dần, consumer xử lý chậm hơn producer hoặc hệ thống phải drop dữ liệu.

Phân biệt **mức sử dụng** với **mức bão hòa** rất quan trọng. Mức sử dụng trả lời “đang dùng bao nhiêu năng lực?”, còn mức bão hòa trả lời “nhu cầu có vượt quá năng lực phục vụ hữu hiệu và làm công việc phải chờ hoặc bị từ chối không?”. Hai chỉ số có thể cùng tăng, nhưng một dấu hiệu bão hòa trực tiếp như queue wait hoặc pending requests thường giúp chẩn đoán rõ hơn phần trăm sử dụng đơn lẻ.

## 5. Quan hệ giữa thông lượng, độ trễ và mức sử dụng

Khi tải tăng, thông lượng thường tăng theo cho đến khi một tài nguyên đạt giới hạn. Trước điểm đó, hệ thống có thể hoàn thành nhiều công việc hơn mà độ trễ chỉ tăng nhẹ. Khi tiến gần năng lực tối đa, thời gian chờ trong hàng đợi có thể tăng rất nhanh. Nếu tải tiếp tục tăng, thông lượng hoàn thành có thể đi ngang hoặc giảm, trong khi độ trễ, timeout và lỗi tăng.

### Hệ số sử dụng và hàng đợi

Trong một mô hình đơn giản có một bộ phục vụ, gọi:

- \(\lambda\): tốc độ công việc đến, tính bằng công việc/giây.
- \(\mu\): năng lực phục vụ trung bình, tính bằng công việc/giây.
- \(\rho = \lambda / \mu\): hệ số sử dụng của bộ phục vụ trong mô hình này.

Khi \(\rho\) tiến gần 1, bộ phục vụ gần như luôn bận. Chỉ một biến động nhỏ về thời gian xử lý hoặc tốc độ đến cũng có thể tạo hàng đợi dài. Nếu \(\lambda \geq \mu\) trong thời gian đủ dài, hàng đợi không có giới hạn sẽ tiếp tục tăng; hệ thống cần giảm tải, tăng năng lực hoặc từ chối một phần công việc.

Với mô hình hàng đợi M/M/1 lý tưởng, thời gian trung bình trong hệ thống là:

\[
W = \frac{1}{\mu - \lambda}, \quad \lambda < \mu
\]

Giả sử năng lực phục vụ là 500 công việc/giây. Mô hình minh họa cho kết quả:

| Tốc độ đến \(\lambda\) | Hệ số sử dụng \(\rho\) | Thời gian trung bình trong hệ thống theo mô hình |
|---:|---:|---:|
| 450 công việc/giây | 90% | 20 ms |
| 490 công việc/giây | 98% | 100 ms |
| 495 công việc/giây | 99% | 200 ms |

Đây là mô hình lý thuyết với một bộ phục vụ và giả định thời gian đến/xử lý có phân phối cụ thể; hệ thống thực tế có nhiều worker, nhiều loại request và nhiều tài nguyên nối tiếp hoặc song song. Không dùng bảng này để dự đoán trực tiếp độ trễ production. Ý nghĩa cần ghi nhớ là độ trễ hàng đợi có thể tăng phi tuyến khi tải tiến sát năng lực phục vụ.

### Định luật Little: liên hệ số công việc đang xử lý và độ trễ

Trong một hệ thống ổn định, định luật Little mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình đang ở trong hệ thống, \(\lambda\) là thông lượng đi qua hệ thống trong trạng thái ổn định, và \(W\) là thời gian trung bình một công việc ở trong hệ thống. Nếu dịch vụ hoàn thành 600 request/giây và độ trễ trung bình là 50 ms (0,05 giây), số request đang ở trong hệ thống trung bình xấp xỉ:

\[
L = 600 \times 0,05 = 30\ \text{request}
\]

Kết quả này hữu ích khi chọn giới hạn concurrency hoặc ước lượng số tác vụ đang chiếm worker/connection. Nó không có nghĩa phải đặt mọi pool ở đúng 30; các request có thể đi qua nhiều giai đoạn, có độ trễ khác nhau và chỉ một phần thời gian giữ từng loại tài nguyên.

## 6. Đọc các chỉ số cùng nhau để tìm điểm nghẽn

Một cách thực tế là xem thông lượng, độ trễ, mức sử dụng và tín hiệu bão hòa trên cùng một khoảng thời gian, sau đó tìm tài nguyên có biểu hiện phù hợp với sự thay đổi của tải.

| Quan sát | Diễn giải có thể có | Bước kiểm tra tiếp theo |
|---|---|---|
| Thông lượng tăng, độ trễ ổn định, không có hàng đợi tăng | Hệ thống đang hấp thụ thêm tải trong giới hạn hiện tại | Tiếp tục theo dõi khi tăng tải; xác nhận tỷ lệ lỗi và chất lượng kết quả |
| Thông lượng đi ngang, độ trễ tăng, CPU gần hết quota và có throttling | CPU có thể là nút thắt | Kiểm tra CPU theo container/thread, profiling phần CPU nóng và chi phí xử lý mỗi request |
| Thông lượng đi ngang, CPU thấp, connection pool kín và pending tăng | Có thể đang nghẽn ở connection pool hoặc dịch vụ phía sau | Đo thời gian chờ lấy connection, thời gian giữ connection và độ trễ truy vấn phụ thuộc |
| Độ trễ tăng cùng GC pause hoặc heap sau GC tăng dần | Có thể có áp lực bộ nhớ hoặc giữ tham chiếu lâu | Kiểm tra allocation rate, heap theo thế hệ, GC log và đường đi giữ object |
| Số thread tăng, nhiều thread chờ lock hoặc I/O, thông lượng không tăng | Tăng thread không giúp nếu các thread cùng chờ một tài nguyên | Xem thread dump, trạng thái thread, lock contention và timeout của I/O |
| Queue tăng liên tục dù mức sử dụng CPU thấp | Consumer có thể bị giới hạn bởi I/O, pool, lock hoặc tốc độ downstream | Theo dõi queue age, consumer throughput và thời gian chờ từng phụ thuộc |
| Tỷ lệ lỗi/timeout tăng trong khi thông lượng thành công giảm | Hệ thống có thể đã vượt quá năng lực hữu hiệu | Kiểm tra giới hạn queue, timeout, retry và cơ chế từ chối tải |

Các hàng trong bảng là giả thuyết chẩn đoán, không phải kết luận tự động. Ví dụ, CPU cao có thể là nguyên nhân hoặc hệ quả của retry và xử lý lặp; pool kín có thể do pool quá nhỏ hoặc do connection bị giữ quá lâu. Hãy đối chiếu thời điểm bắt đầu, log, trace và metric của từng giai đoạn trước khi thay đổi cấu hình.

## 7. Đo lường đúng trong JVM và container

Để bốn khái niệm có thể dùng được trong vận hành, ứng dụng cần đo ở các ranh giới rõ ràng và gắn metric với đúng tài nguyên.

### Nhóm metric nên có

- **Request/workload:** tốc độ nhận, tốc độ hoàn tất thành công, số lỗi theo loại, số request đang xử lý và tỷ lệ timeout.
- **Latency:** histogram thời gian xử lý tổng, thời gian chờ queue, thời gian lấy connection và thời gian gọi từng dependency; theo dõi ít nhất p50, p95 và p99.
- **CPU/container:** CPU usage, CPU quota/limit, throttled time, số core được cấp và tải theo instance.
- **Memory/JVM:** heap used/committed/max, heap sau GC, direct memory, container working set, allocation rate, GC count và GC pause.
- **Thread/executor:** active threads, pool size, queue size, rejected tasks, thời gian chờ tác vụ và trạng thái thread.
- **Pool và I/O:** active/idle/max connection, pending borrowers, connection acquisition time, open file descriptors, số socket theo trạng thái và lỗi tạo kết nối.
- **Queue/buffer:** số phần tử, dung lượng, tốc độ enqueue/dequeue, tuổi phần tử lâu nhất và số phần tử bị drop.

Metric cần có nhãn đủ để khoanh vùng như service, instance, endpoint hoặc pool name, nhưng tránh nhãn có cardinality cao như request ID, user ID hay URL chứa tham số tùy ý. Các giá trị định danh từng request nên được xem trong trace hoặc log có kiểm soát.

### Chọn cửa sổ đo và đường cơ sở

Tốc độ và mức sử dụng thường được tính từ cửa sổ thời gian; cửa sổ quá ngắn dễ nhiễu, cửa sổ quá dài có thể che mất burst. Nên quan sát nhiều độ phân giải: cửa sổ ngắn để tìm đỉnh tải và cửa sổ dài để nhận biết xu hướng. So sánh cùng khung giờ, cùng loại traffic và cùng cấu hình khi đánh giá trước/sau thay đổi.

Với hệ thống nhiều instance, xem cả tổng và phân bố giữa các instance. Tổng CPU có thể bình thường trong khi một instance bị dồn traffic; p99 toàn cụm có thể che giấu một nhóm instance có độ trễ rất cao. Theo dõi thêm mức chênh lệch, số instance lỗi và phân bố request theo instance.

### Đặt ngưỡng theo SLO và hành vi thực tế

Không có một ngưỡng utilization chung phù hợp cho mọi hệ thống. CPU 80%, heap 80% hay pool 80% có thể an toàn trong một workload nhưng đã là rủi ro trong workload khác. Đặt cảnh báo dựa trên kết hợp:

- SLO độ trễ và tỷ lệ lỗi của dịch vụ.
- Mức sử dụng kéo dài và xu hướng tiến gần giới hạn.
- Dấu hiệu bão hòa như queue wait, pending, throttling, rejection hoặc timeout.
- Thời gian cần để mở rộng năng lực hoặc phục hồi sau burst.

Một cảnh báo tốt cho biết dịch vụ đang ảnh hưởng đến người dùng hoặc đang tiến gần một giới hạn có thể gây ảnh hưởng, đồng thời chỉ ra tài nguyên liên quan.

## 8. Kiểm chứng năng lực bằng kiểm thử tải

Kiểm thử tải giúp xác định quan hệ giữa tốc độ đến, thông lượng, độ trễ và mức sử dụng trong điều kiện có thể lặp lại. Một quy trình cơ bản gồm:

1. **Xác định workload:** mô tả tỷ lệ request đọc/ghi, kích thước payload, độ phân bố dữ liệu, số dependency và tỷ lệ cache hit. Dùng dữ liệu đại diện cho production nhưng loại bỏ bí mật và dữ liệu cá nhân.
2. **Đo baseline:** chạy ở tải thấp để xác định độ trễ nền, chi phí mỗi request và mức sử dụng khi chưa có tranh chấp đáng kể.
3. **Tăng tải theo nấc:** tăng tốc độ request hoặc concurrency từng bước; giữ mỗi nấc đủ lâu để hàng đợi và GC phản ánh trạng thái ổn định.
4. **Theo dõi điểm bão hòa:** ghi lại thời điểm độ trễ tăng nhanh, thông lượng không tăng tương ứng, queue bắt đầu tích lũy, pool chạm trần hoặc lỗi xuất hiện.
5. **Kiểm thử burst và soak:** burst kiểm tra khả năng hấp thụ đỉnh ngắn; soak kiểm tra rò rỉ, tích lũy queue và suy giảm hiệu năng theo thời gian.
6. **Kiểm tra phục hồi:** giảm tải và quan sát hệ thống có xả được queue, giải phóng tài nguyên và trở lại baseline hay không.

Kết quả nên thể hiện đường cong tải so với thông lượng và p95/p99, đồng thời ghi nhận CPU, heap, GC, thread, pool, queue và lỗi. Đừng chỉ công bố “tối đa bao nhiêu RPS”; cần nói rõ tại mức tải đó độ trễ và tỷ lệ lỗi có còn đáp ứng SLO hay không.

## 9. Dùng các chỉ số để kiểm soát tài nguyên

Sau khi xác định tài nguyên giới hạn, có thể chọn biện pháp phù hợp với nguyên nhân:

- **Giảm chi phí mỗi công việc:** tối ưu thuật toán, truy vấn, serialize, truy cập bộ nhớ hoặc số lần gọi dependency để tăng năng lực phục vụ hữu hiệu.
- **Đặt timeout và deadline:** giới hạn thời gian chờ ở từng tầng; truyền deadline phù hợp để công việc đã hết hạn không tiếp tục chiếm thread, connection và buffer.
- **Giới hạn concurrency:** chỉ cho phép số lượng công việc đồng thời phù hợp với năng lực CPU, pool và dịch vụ phụ thuộc. Giới hạn này giúp ngăn một tầng quá tải kéo theo toàn hệ thống.
- **Dùng queue có giới hạn:** đặt sức chứa và chính sách khi đầy như từ chối, drop có chủ đích hoặc chuyển sang xử lý chậm. Queue vô hạn chỉ trì hoãn biểu hiện quá tải và có thể làm tăng bộ nhớ, độ trễ và thời gian phục hồi.
- **Áp dụng backpressure/admission control:** điều tiết tốc độ nhận công việc theo năng lực xử lý; trả tín hiệu để producer giảm tốc hoặc từ chối sớm khi không thể phục vụ trong deadline.
- **Cấu hình pool có căn cứ:** điều chỉnh số worker hoặc connection dựa trên thời gian giữ tài nguyên, năng lực downstream và số công việc đồng thời. Tăng pool quá mức có thể làm tăng tranh chấp CPU, bộ nhớ và tải lên cơ sở dữ liệu.
- **Giải phóng tài nguyên đúng vòng đời:** đóng file/socket, trả connection về pool, giải phóng buffer và loại bỏ tham chiếu không còn cần thiết. Đặt timeout cho tài nguyên có thể bị giữ vô thời hạn.
- **Cách ly tải (bulkhead):** tách pool hoặc giới hạn concurrency giữa các nhóm tác vụ để một dependency chậm không chiếm hết năng lực phục vụ của các luồng quan trọng khác.
- **Mở rộng năng lực:** tăng replica hoặc tài nguyên được cấp khi workload có thể phân tán và dependency phía sau còn đủ khả năng. Autoscaling cần dựa trên tín hiệu phù hợp và tính đến thời gian khởi động, warm-up cũng như giới hạn downstream.

Mỗi thay đổi cần được kiểm chứng bằng cùng workload và cùng cách đo. Nếu tăng số thread làm throughput tăng nhưng p99, queue wait hoặc lỗi ở database xấu đi, thay đổi đó có thể chỉ chuyển điểm nghẽn sang tầng khác.

## 10. Ví dụ thực tế: API chậm dù CPU còn thấp

Một API nhận 800 request/giây. Thông lượng thành công chỉ đạt khoảng 620 request/giây; p95 tăng từ 120 ms lên 1,4 giây. CPU container quanh 45%, heap sau GC ổn định và không có CPU throttling. Trong cùng khoảng thời gian, connection pool có 40/40 connection đang được mượn và số request chờ lấy connection tăng liên tục.

Các dấu hiệu cho thấy connection pool hoặc dịch vụ cơ sở dữ liệu phía sau có thể đang giới hạn thông lượng. CPU thấp không loại trừ bão hòa vì request có thể đang chờ I/O hoặc chờ connection. Cần kiểm tra thêm:

1. Thời gian chờ lấy connection chiếm bao nhiêu trong tổng độ trễ.
2. Thời gian giữ connection của mỗi request và phân bố thời gian truy vấn.
3. Truy vấn chậm, lock hoặc transaction kéo dài ở database.
4. Số request đồng thời, số lần retry và timeout ở tầng ứng dụng.
5. Năng lực và giới hạn kết nối của database khi có nhiều instance ứng dụng.

Giả sử một connection bị giữ trung bình 80 ms. Với 40 connection, năng lực lý thuyết theo thời gian giữ connection là khoảng:

\[
\frac{40\ \text{connection}}{0,08\ \text{giây/connection}} = 500\ \text{lượt mượn/giây}
\]

Đây chỉ là ước lượng đơn giản; một request có thể mượn nhiều connection hoặc không giữ connection trong toàn bộ thời gian xử lý. Tuy nhiên, nó cho thấy vì sao pool có thể trở thành giới hạn trước khi CPU bận. Hướng xử lý nên bắt đầu bằng đo và giảm thời gian giữ connection, tối ưu truy vấn và loại bỏ retry không cần thiết; đồng thời đặt timeout và giới hạn concurrency để queue không tăng vô hạn. Chỉ tăng pool khi đã xác nhận database còn đủ năng lực và giới hạn kết nối tổng thể cho phép.

Sau thay đổi, chạy lại cùng workload. Một kết quả tốt cần đồng thời cho thấy thông lượng thành công tăng, p95/p99 giảm hoặc nằm trong SLO, số request chờ giảm, tỷ lệ lỗi không tăng và database vẫn có đủ headroom.

## 11. Quy trình đọc dashboard khi có sự cố

Khi độ trễ hoặc lỗi tăng, có thể đi theo trình tự sau:

1. Xác nhận thay đổi bắt đầu khi nào và ảnh hưởng endpoint, instance hoặc nhóm người dùng nào.
2. Đối chiếu tốc độ request đến với thông lượng thành công để biết công việc đang được xử lý, tích lũy hay bị từ chối.
3. Xem p50, p95, p99 và tỷ lệ timeout; xác định toàn bộ traffic chậm hay chỉ một phần đuôi phân phối.
4. Tìm tài nguyên có mức sử dụng cao hoặc chạm giới hạn, rồi kiểm tra dấu hiệu bão hòa trực tiếp như queue wait, pending, throttling và rejection.
5. Dùng trace, log, thread dump hoặc profiling để xác định request đang tiêu tốn thời gian ở CPU, lock, pool hay dependency nào.
6. Thực hiện một thay đổi có giả thuyết rõ ràng, rồi quan sát cả thông lượng, độ trễ, lỗi và tài nguyên để xác nhận nguyên nhân.

Không nên chỉ tăng timeout để làm lỗi biến mất trên dashboard: timeout dài hơn có thể khiến thread, connection và request tồn tại lâu hơn, làm mức bão hòa nghiêm trọng hơn. Cũng không nên chỉ tăng kích thước queue hoặc pool khi chưa biết tầng nào có thể xử lý phần tải bổ sung.

## 12. Những điểm cần ghi nhớ

- **Thông lượng** đo lượng công việc hoàn thành trong một đơn vị thời gian; cần phân biệt công việc nhận vào, hoàn tất và hoàn tất thành công.
- **Độ trễ** đo thời gian hoàn thành; phân vị p95/p99 giúp nhìn thấy nhóm request chậm mà giá trị trung bình có thể che khuất.
- **Mức sử dụng** đo mức tiêu thụ so với năng lực được cấp; cách tính và ý nghĩa thay đổi theo CPU, bộ nhớ, thread, pool, file/socket và buffer.
- **Mức bão hòa** thể hiện khi tài nguyên trở thành giới hạn, thường qua queue, thời gian chờ, throttling, rejection hoặc timeout.
- Khi tải tiến sát năng lực phục vụ, độ trễ có thể tăng nhanh trước khi thông lượng đạt hoặc vượt giới hạn.
- Cần đọc cả bốn nhóm chỉ số trong cùng khoảng thời gian và đối chiếu với trace/log để tìm đúng điểm nghẽn.
- Timeout, giới hạn concurrency, queue hữu hạn, backpressure, vòng đời tài nguyên đúng và pool được cấu hình có căn cứ giúp runtime duy trì hành vi ổn định khi tải biến động.

Mục tiêu của việc theo dõi bốn khái niệm này là nhận ra tài nguyên nào đang giới hạn hệ thống, hiểu giới hạn đó tác động đến người dùng ra sao và chọn biện pháp kiểm soát phù hợp trước khi nghẽn hoặc rò rỉ lan sang các thành phần khác.
