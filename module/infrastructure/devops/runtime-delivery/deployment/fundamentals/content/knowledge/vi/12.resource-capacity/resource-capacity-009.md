# Ngưỡng tải và cơ chế giảm tải khi sức chứa chưa đủ

Một dịch vụ có thể hoạt động ổn định khi lưu lượng ở mức bình thường nhưng nhanh chóng suy giảm khi số request tăng vượt khả năng xử lý. Hàng đợi kéo dài, connection pool cạn, độ trễ tăng, request timeout và retry dồn dập có thể khiến một thành phần quá tải kéo theo nhiều thành phần khác. Khi đó, tiếp tục nhận mọi yêu cầu thường làm tình hình xấu hơn.

**Ngưỡng tải** là các mức đo hoặc điều kiện vận hành dùng để nhận biết khi hệ thống tiến gần giới hạn an toàn. **Giảm tải (load shedding)** là chủ động trì hoãn, từ chối hoặc loại bỏ một phần công việc để bảo vệ những luồng quan trọng và giữ hệ thống trong trạng thái có thể phục hồi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nhóm cần xác định ngưỡng dựa trên năng lực đo được và mục tiêu dịch vụ, sau đó thiết kế cơ chế kiểm soát lượng công việc đi vào hệ thống. Mục tiêu không phải giữ mọi request bằng mọi giá; mục tiêu là duy trì các chức năng quan trọng, phản hồi rõ ràng khi chưa thể phục vụ và tránh để quá tải lan thành sự cố diện rộng.

## 1. Sức chứa và quá tải là gì?

Sức chứa (capacity) là mức công việc mà một thành phần hoặc toàn hệ thống có thể xử lý trong những điều kiện đã xác định, đồng thời vẫn đáp ứng các yêu cầu về độ trễ, tỷ lệ lỗi và tính đúng đắn.

Sức chứa không chỉ là số CPU hoặc dung lượng bộ nhớ. Nó còn phụ thuộc vào:

- Số request đồng thời mà ứng dụng có thể xử lý.
- Số kết nối database hoặc dịch vụ ngoài có thể sử dụng.
- Tốc độ đọc/ghi của storage và database.
- Số worker, thread hoặc consumer hoạt động.
- Tốc độ xử lý thông điệp của broker và consumer.
- Giới hạn từ nhà cung cấp bên ngoài.
- Độ trễ mục tiêu và thời gian chờ mà người dùng chấp nhận.
- Mức tải nền như cron job, batch, backup hoặc tác vụ đồng bộ.

Một dịch vụ được xem là quá tải khi lượng công việc đến vượt khả năng hoàn thành trong thời gian cần thiết, khiến hàng đợi hoặc thời gian chờ tăng, tài nguyên bão hòa hay chất lượng dịch vụ giảm dưới ngưỡng chấp nhận.

Quá tải có thể xảy ra dù CPU chưa đạt 100%. Ví dụ, database connection pool có thể cạn trong khi CPU ứng dụng thấp; một API bên ngoài có thể giới hạn 100 request mỗi giây dù ứng dụng còn nhiều CPU; một hàng đợi có thể tăng liên tục vì consumer xử lý chậm hơn producer.

### Sức chứa phải gắn với một luồng công việc

Một con số throughput tổng thể có thể che giấu giới hạn của một route hoặc dependency. Ví dụ, dịch vụ có thể xử lý 2.000 request đọc mỗi giây nhưng chỉ xử lý được 150 giao dịch ghi mỗi giây vì database là nút thắt.

Do đó, cần xác định sức chứa theo:

- Thành phần: API, database, cache, broker, worker hoặc nhà cung cấp.
- Loại công việc: đọc, ghi, tạo giao dịch, báo cáo hoặc gửi thông báo.
- Đặc điểm request: payload, thời gian xử lý và mức tiêu thụ tài nguyên.
- Điều kiện vận hành: số replica, cấu hình pool, vùng triển khai và tải nền.

## 2. Vì sao không nên vận hành sát giới hạn tối đa?

Khi một thành phần tiến gần mức sử dụng tối đa, thời gian chờ thường tăng nhanh hơn tỷ lệ tăng của lưu lượng. Một request chậm giữ tài nguyên lâu hơn, khiến nhiều request khác phải chờ; hàng đợi dài lên lại làm tăng thời gian hoàn thành và số request đồng thời.

Một hệ thống được đo thấy có thể xử lý 1.000 request mỗi giây trong một bài test không nhất thiết nên nhận 1.000 request mỗi giây liên tục trong production. Kết quả đo có thể chỉ đúng với loại request, dữ liệu, thời gian chạy và môi trường thử nghiệm cụ thể.

Nhóm cần duy trì **capacity headroom** (phần sức chứa dự phòng) để hấp thụ:

- Đỉnh lưu lượng ngắn hạn.
- Tăng trưởng lưu lượng theo ngày hoặc mùa.
- Tác vụ nền chạy trùng giờ cao điểm.
- Một phần replica hoặc node bị lỗi.
- Độ trễ tạm thời từ dependency.
- Thời gian cần thiết để autoscaler tạo thêm tài nguyên.

Nếu toàn bộ capacity đã được sử dụng trong điều kiện bình thường, một sự cố nhỏ hoặc một đợt tăng traffic cũng có thể khiến hệ thống mất khả năng phục vụ.

### Headroom không có một tỷ lệ cố định

Mức dự phòng phù hợp phụ thuộc vào biến động lưu lượng, thời gian scale, mức độ quan trọng của dịch vụ và hậu quả khi từ chối request. Nhóm nên xác định headroom bằng dữ liệu tải thực tế và kiểm thử tình huống suy giảm, thay vì áp dụng một tỷ lệ phần trăm giống nhau cho mọi hệ thống.

Cũng cần tính tới năng lực khi mất một phần hạ tầng. Nếu dịch vụ chỉ đáp ứng tải hiện tại khi tất cả node hoạt động, nó có thể quá tải ngay khi một node hoặc một vùng gặp sự cố.

## 3. Các tín hiệu cho biết hệ thống đang gần ngưỡng

Không có một metric đơn lẻ đủ để nhận biết mọi dạng quá tải. Nên kết hợp tín hiệu về lượng công việc, thời gian chờ, tài nguyên và kết quả nghiệp vụ.

### Lưu lượng và tỷ lệ hoàn thành

- Request rate hoặc số giao dịch đến mỗi giây.
- Tốc độ xử lý thành công.
- Số request bị từ chối, timeout hoặc hủy.
- Tỷ lệ request được retry.
- Tốc độ producer và consumer của hàng đợi.

Nếu request đến nhanh hơn tốc độ xử lý trong thời gian kéo dài, backlog sẽ tăng. Cần quan sát cả tốc độ vào và tốc độ hoàn thành, không chỉ số request đã nhận.

### Độ trễ và thời gian chờ

- p50, p95 và p99 latency.
- Thời gian chờ lấy connection.
- Thời gian nằm trong hàng đợi.
- Thời gian chờ lock hoặc semaphore.
- Thời gian chờ dependency.
- Tuổi của thông điệp cũ nhất trong queue.

Độ trễ p99 có thể xấu đi trước khi độ trễ trung bình thay đổi rõ rệt. Một nhóm nhỏ request bị chờ rất lâu có thể là dấu hiệu hệ thống đang chạm giới hạn.

### Mức sử dụng và bão hòa tài nguyên

- CPU, memory và network throughput.
- Disk I/O, IOPS và dung lượng storage.
- Số file descriptor hoặc socket.
- Connection pool usage và số connection chờ.
- Worker/thread pool usage.
- Queue depth và consumer lag.
- Cache hit rate và áp lực eviction.

Mức sử dụng cao không phải lúc nào cũng đồng nghĩa quá tải. CPU có thể chạy ở mức cao nhưng latency vẫn đạt mục tiêu. Ngược lại, tài nguyên có thể bị bão hòa cục bộ dù mức sử dụng trung bình toàn hệ thống thấp. Cần kết hợp utilization với saturation, latency và error rate.

### Chỉ số nghiệp vụ

Một hệ thống có thể vẫn trả HTTP 200 nhưng kết quả nghiệp vụ đã suy giảm. Ví dụ:

- Tỷ lệ thanh toán hoàn tất giảm.
- Số đơn hàng bị treo tăng.
- Tỷ lệ xác nhận tồn kho thất bại tăng.
- Thông báo bị gửi trễ.
- Tác vụ đồng bộ dữ liệu không theo kịp.

Ngưỡng tải nên gắn với kết quả mà người dùng và nghiệp vụ quan tâm, không chỉ với tài nguyên máy chủ.

## 4. Xác định ngưỡng dựa trên SLO và kiểm thử tải

Ngưỡng an toàn cần được xác định từ mục tiêu dịch vụ (SLO), baseline và năng lực đo được. Không nên chọn một con số tùy ý như CPU 80% rồi áp dụng cho tất cả thành phần.

Một cách tiếp cận:

1. Xác định SLO về availability, latency hoặc tỷ lệ giao dịch thành công.
2. Đo baseline trong điều kiện tải bình thường và tải cao điểm.
3. Tăng tải có kiểm soát để tìm điểm mà latency, error rate hoặc saturation bắt đầu suy giảm nhanh.
4. Xác định mức tải vận hành an toàn thấp hơn điểm suy giảm đó.
5. Kiểm tra khả năng duy trì dịch vụ khi mất một phần replica hoặc dependency.
6. Đặt ngưỡng cảnh báo sớm, ngưỡng giảm tải và ngưỡng khẩn cấp.
7. Định kỳ đo lại khi artifact, cấu hình, dữ liệu hoặc hạ tầng thay đổi.

### Ví dụ về các mức ngưỡng

| Mức | Ý nghĩa | Phản ứng tham khảo |
|---|---|---|
| Bình thường | Latency, lỗi và backlog trong baseline | Tiếp tục phục vụ và quan sát |
| Cảnh báo sớm | Một số tài nguyên hoặc độ trễ tiến gần vùng cảnh báo | Kiểm tra xu hướng, chuẩn bị scale và giảm tải tùy chọn |
| Giảm tải | Nguy cơ vi phạm SLO hoặc backlog tăng kéo dài | Giới hạn concurrency, rate limit hoặc từ chối công việc ít ưu tiên |
| Khẩn cấp | Tài nguyên cạn, lỗi lan rộng hoặc chức năng trọng yếu bị đe dọa | Ngừng nhận loại công việc không thiết yếu, bảo vệ dependency và kích hoạt runbook |

Bảng này mô tả cách phân tầng phản ứng, không quy định giá trị CPU, latency hay queue depth dùng chung. Mỗi dịch vụ phải định nghĩa giá trị cụ thể bằng dữ liệu và thử nghiệm.

### Dùng cửa sổ thời gian và hysteresis

Nếu ngưỡng kích hoạt chỉ dựa trên một mẫu metric, một spike ngắn có thể làm hệ thống liên tục bật/tắt cơ chế giảm tải. Có thể dùng cửa sổ thời gian, số mẫu liên tiếp hoặc kết hợp nhiều tín hiệu.

Hysteresis dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau. Ví dụ, hệ thống bắt đầu giảm tải khi backlog vượt mức A trong một khoảng thời gian, nhưng chỉ gỡ giảm tải sau khi backlog xuống dưới mức B thấp hơn và duy trì ổn định. Cách này tránh dao động liên tục giữa hai trạng thái.

Với lỗi nghiêm trọng như ghi sai dữ liệu hoặc mất kiểm soát quyền truy cập, không nên chờ đủ cửa sổ thống kê mới hành động. Một số điều kiện cần dừng ngay theo chính sách.

## 5. Hiểu quan hệ giữa arrival rate, service rate và queue

Một hệ thống nhận công việc với tốc độ đến (arrival rate) là lambda, và hoàn thành công việc với tốc độ phục vụ (service rate) là mu.

Nếu lambda nhỏ hơn mu trong thời gian đủ dài, hệ thống có thể xử lý backlog. Nếu lambda lớn hơn mu liên tục, hàng đợi sẽ tăng cho tới khi có giới hạn hoặc tài nguyên cạn.

Với một mô hình đơn giản, mức sử dụng có thể biểu diễn gần đúng là:

\[
\rho = \frac{\lambda}{\mu}
\]

Khi rho tiến gần 1, hệ thống ít còn khả năng hấp thụ biến động. Mô hình thực tế có thể có nhiều worker, nhiều loại request và nhiều dependency, nhưng nguyên tắc vẫn hữu ích: lượng công việc đến gần bằng năng lực phục vụ sẽ khiến thời gian chờ trở nên nhạy với các đợt tăng tải.

### Little's Law

Với một hệ thống ổn định, định luật Little mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó:

- L là số công việc trung bình đang ở trong hệ thống.
- lambda là tốc độ công việc hoàn thành/đến trong trạng thái ổn định.
- W là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống xử lý trung bình 100 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,2 giây, số request trung bình đang tồn tại trong hệ thống xấp xỉ 20. Nếu thời gian xử lý tăng lên 1 giây mà throughput không đổi, số request đồng thời trung bình có thể tăng lên khoảng 100.

Công thức giúp nhóm hiểu tại sao latency tăng có thể kéo theo số request đồng thời và nhu cầu bộ nhớ tăng. Nó không nên được dùng để dự đoán chính xác một hệ thống không ổn định hoặc có workload biến động mạnh.

## 6. Admission control: quyết định có nhận công việc mới hay không

Admission control là cơ chế quyết định một request hoặc tác vụ có được phép đi vào phần xử lý tốn tài nguyên hay không. Kiểm soát ngay từ đầu giúp tránh tạo thêm công việc khi hệ thống đã không thể hoàn thành lượng việc đang có.

Một admission controller có thể xét:

- Sức chứa hiện tại của worker hoặc connection pool.
- Queue depth và tuổi công việc cũ nhất.
- Mức ưu tiên của request.
- Quota của tenant hoặc client.
- Deadline còn lại của request.
- Trạng thái dependency bắt buộc.
- Ngưỡng SLO và chế độ overload hiện tại.

Nếu không đủ sức chứa, hệ thống có thể từ chối sớm, trả trạng thái có thể thử lại hoặc đưa công việc vào hàng đợi có giới hạn nếu loại công việc đó phù hợp.

Admission control khác với kiểm tra xác thực và phân quyền. Request không được phép phải bị từ chối vì lý do bảo mật; request hợp lệ nhưng hệ thống tạm thời không đủ capacity có thể bị từ chối vì quá tải. Hai trường hợp cần mã lỗi và log khác nhau.

## 7. Rate limiting và quota

Rate limiting giới hạn tốc độ request được chấp nhận trong một khoảng thời gian. Nó có thể áp dụng theo IP, API key, người dùng, tenant, route hoặc toàn dịch vụ.

Các thuật toán phổ biến:

### Fixed window

Đếm số request trong một cửa sổ cố định, ví dụ mỗi phút. Cách này đơn giản nhưng có thể cho phép burst lớn ở ranh giới giữa hai cửa sổ liên tiếp.

### Sliding window

Tính lượng request trong một khoảng thời gian trượt để giới hạn chính xác hơn. Có thể dùng log sự kiện hoặc bộ đếm theo bucket thời gian.

### Token bucket

Token được bổ sung theo tốc độ xác định tới một mức tối đa. Mỗi request tiêu thụ token; khi hết token, request bị trì hoãn hoặc từ chối. Cơ chế này cho phép burst có giới hạn nhưng vẫn kiểm soát tốc độ trung bình.

### Leaky bucket

Request được đưa vào một hàng đợi và xử lý với tốc độ ổn định. Nếu hàng đợi đầy, request mới bị từ chối. Cách này làm phẳng burst nhưng cần giới hạn queue và thời gian chờ.

Rate limit có thể được triển khai tại API gateway, ingress, service mesh hoặc trong ứng dụng. Nếu nhiều replica cùng áp dụng quota toàn cục, cần cơ chế chia sẻ bộ đếm hoặc phân bổ quota để tránh mỗi replica tự cho phép vượt tổng giới hạn.

### Phản hồi khi vượt quota

Với API, HTTP 429 Too Many Requests thường phù hợp khi client vượt giới hạn request được cấp. Có thể trả thông tin giới hạn và header Retry-After nếu biết thời điểm có thể thử lại. Với quá tải tạm thời ở server, HTTP 503 Service Unavailable có thể phù hợp hơn.

Client cần tôn trọng phản hồi, dùng exponential backoff và jitter, đồng thời không retry thao tác có side effect nếu thiếu idempotency key. Nếu mọi client retry cùng một thời điểm, hệ thống có thể gặp retry storm ngay khi vừa phục hồi.

## 8. Concurrency limit và bounded queue

Rate limiting kiểm soát tốc độ đến; concurrency limit kiểm soát số công việc đang được xử lý cùng lúc. Hai cơ chế bổ trợ nhau.

Ví dụ, một dịch vụ có thể giới hạn tối đa 200 request đồng thời vì mỗi request giữ một phần connection pool và bộ nhớ. Khi đạt giới hạn, request mới được xếp vào queue ngắn hoặc bị từ chối.

### Bounded queue

Hàng đợi phải có giới hạn về số lượng, kích thước dữ liệu hoặc thời gian chờ. Queue không giới hạn chỉ chuyển quá tải từ request đang chạy sang bộ nhớ và làm sự cố kéo dài hơn.

Khi queue đầy, hệ thống cần có hành vi rõ ràng:

- Từ chối request mới.
- Hủy công việc đã hết deadline.
- Ưu tiên công việc quan trọng hơn.
- Đưa công việc có thể trì hoãn vào một kho bền vững riêng.
- Trả trạng thái để client thử lại theo chính sách.

### Deadline và queue age

Không phải request nào cũng còn giá trị sau khi chờ lâu. Một yêu cầu tìm kiếm có thể hết hữu ích sau vài giây; một tác vụ gửi báo cáo có thể chấp nhận chờ vài phút.

Nên gắn deadline hoặc thời gian sống cho công việc. Nếu deadline đã hết, không tiếp tục tiêu thụ CPU, kết nối hoặc tài nguyên downstream để hoàn thành một kết quả mà client không còn chờ. Cần phân biệt timeout của client với timeout nội bộ và truyền deadline qua các lời gọi dịch vụ khi phù hợp.

## 9. Backpressure: truyền tín hiệu quá tải ngược về nơi tạo công việc

Backpressure là cơ chế khiến producer giảm tốc độ khi consumer hoặc thành phần phía sau không theo kịp. Thay vì tiếp tục đẩy công việc vào một queue ngày càng lớn, hệ thống truyền tín hiệu để điều chỉnh lượng công việc mới.

Ví dụ:

- Consumer thông báo broker rằng nó chỉ có thể nhận một lượng message nhất định.
- Worker pool giới hạn số task đang hoạt động.
- API gateway từ chối request khi dịch vụ phía sau quá tải.
- Producer giảm tốc độ gửi hoặc tạm dừng khi queue vượt ngưỡng.
- Stream processor điều chỉnh tốc độ đọc theo khả năng xử lý.

Backpressure đặc biệt quan trọng trong pipeline bất đồng bộ. Nếu producer luôn phát message ở tốc độ 10.000 message/giây nhưng consumer chỉ xử lý được 6.000, backlog sẽ tăng 4.000 message mỗi giây. Nếu không giới hạn, queue có thể tiêu thụ hết dung lượng lưu trữ hoặc khiến dữ liệu quá cũ trước khi xử lý.

Backpressure cần được truyền xuyên suốt chuỗi phụ thuộc. Nếu API từ chối request nhưng worker vẫn tiếp tục tạo task nội bộ không giới hạn, quá tải chỉ chuyển sang một lớp khác.

## 10. Load shedding: chủ động loại bỏ công việc khi quá tải

Load shedding là hành động từ chối hoặc loại bỏ một phần công việc để bảo vệ phần còn lại của hệ thống. Nó thường được kích hoạt khi admission control, rate limit hoặc concurrency limit cho thấy sức chứa đã không đủ.

Có thể giảm tải theo nhiều cách:

### Từ chối sớm request mới

Trả 429 hoặc 503 trước khi request chiếm tài nguyên đắt tiền. Đây thường là cách dễ dự đoán hơn việc nhận request rồi để nó timeout sau thời gian dài.

### Loại bỏ công việc đã hết hạn

Nếu request đã vượt deadline hoặc message không còn giá trị, có thể bỏ qua theo chính sách thay vì xử lý một kết quả không còn hữu ích. Cần ghi nhận số lượng và lý do loại bỏ.

### Giảm hoặc tạm ngừng chức năng tùy chọn

Có thể tắt đề xuất, thống kê phụ, ảnh preview, báo cáo tức thời hoặc gửi thông báo đồng bộ để dành capacity cho luồng cốt lõi.

### Hạn chế tác vụ nền

Có thể giảm tốc độ batch, đồng bộ, reindex hoặc tác vụ bảo trì khi traffic tương tác tăng. Tác vụ nền nên có priority và quota riêng để không cạnh tranh toàn bộ tài nguyên với request người dùng.

### Giảm chất lượng có kiểm soát

Một số hệ thống có thể trả kết quả rút gọn, dùng dữ liệu cache gần nhất hoặc bỏ qua phép tính không thiết yếu. Phải bảo đảm degraded response vẫn đúng về nghiệp vụ và được nhận diện rõ; không được trả dữ liệu sai như thể là kết quả đầy đủ.

Load shedding không có nghĩa xóa dữ liệu hoặc âm thầm bỏ giao dịch đã được chấp nhận. Với công việc đã cam kết xử lý, cần bảo đảm trạng thái bền vững, thông báo rõ và cơ chế đối soát.

## 11. Ưu tiên công việc theo giá trị nghiệp vụ

Khi sức chứa không đủ cho mọi loại request, hệ thống cần xác định công việc nào phải được bảo vệ trước.

Ví dụ với nền tảng thương mại điện tử:

- Luồng thanh toán và xác nhận đơn hàng có mức ưu tiên cao.
- Tra cứu trạng thái đơn hàng có thể giữ ưu tiên trung bình.
- Gợi ý sản phẩm và thống kê có thể giảm chất lượng hoặc trì hoãn.
- Tác vụ tạo báo cáo nội bộ có thể chạy sau giờ cao điểm.

Một mô hình ưu tiên cần xác định:

- Nhóm công việc và giá trị nghiệp vụ.
- Mức tài nguyên tối đa được phép sử dụng.
- Hành vi khi queue đầy hoặc quá deadline.
- Quyền ưu tiên giữa tenant hoặc nhóm khách hàng.
- Cách tránh một tenant chiếm toàn bộ capacity.
- Quy trình xử lý công việc bị từ chối hoặc trì hoãn.

Không nên chỉ ưu tiên theo danh tính khách hàng mà bỏ qua tính đúng đắn và công bằng. Quota theo tenant, weighted fair queuing hoặc giới hạn riêng cho từng nhóm có thể ngăn một client tạo tải lớn làm ảnh hưởng các client khác.

### Bulkhead

Bulkhead chia tài nguyên thành các vùng độc lập. Ví dụ, pool xử lý email không dùng chung toàn bộ worker với pool xử lý thanh toán. Khi email provider chậm, pool email có thể đầy nhưng luồng thanh toán vẫn còn capacity.

Bulkhead giúp giới hạn phạm vi ảnh hưởng, nhưng cần tránh phân chia quá cứng khiến tài nguyên của pool nhàn rỗi không thể được tận dụng. Có thể dùng giới hạn tối thiểu và tối đa hoặc chia sẻ capacity có kiểm soát.

## 12. Graceful degradation và circuit breaker

### Graceful degradation

Graceful degradation là khả năng duy trì phần chức năng quan trọng khi một phần hệ thống hoặc dependency bị suy giảm.

Ví dụ:

- Trả trang sản phẩm từ cache khi dịch vụ gợi ý không phản hồi.
- Ghi nhận yêu cầu gửi email vào queue để gửi sau.
- Tạm ẩn thống kê thời gian thực khi kho dữ liệu phân tích quá tải.
- Trả trạng thái “đang xử lý” cho tác vụ bất đồng bộ thay vì giữ request mở quá lâu.

Fallback phải có giới hạn và được quan sát. Nếu cache đã quá cũ hoặc dữ liệu không còn phù hợp cho quyết định nghiệp vụ, không nên dùng nó để tạo cảm giác hệ thống vẫn hoạt động bình thường.

### Circuit breaker

Circuit breaker theo dõi lỗi của một dependency và tạm ngừng gọi dependency khi vượt ngưỡng. Nó bảo vệ caller khỏi việc liên tục chờ một dịch vụ đang lỗi. Sau một khoảng chờ, circuit có thể chuyển sang half-open để thử một số request trước khi đóng lại.

Circuit breaker và load shedding có liên quan nhưng khác vai trò:

- Circuit breaker hạn chế lời gọi tới dependency đang lỗi hoặc quá chậm.
- Load shedding giảm tổng lượng công việc được nhận khi capacity không đủ.
- Rate limiting giới hạn tốc độ request.
- Backpressure điều chỉnh tốc độ producer theo khả năng consumer.

Có thể cần kết hợp các cơ chế này trong cùng một luồng.

## 13. Autoscaling không thay thế giảm tải

Autoscaling bổ sung replica hoặc tài nguyên khi tải tăng. Tuy nhiên, nó không phải lúc nào cũng phản ứng đủ nhanh:

- Tạo node hoặc Pod mới cần thời gian.
- Image có thể cần tải về.
- Ứng dụng cần thời gian startup và warm-up.
- Database hoặc dependency có thể không scale cùng tốc độ.
- Có thể chạm quota hoặc giới hạn hạ tầng.
- Tăng replica có thể làm tăng số kết nối tới database và khiến nút thắt nặng hơn.

Do đó, hệ thống cần cơ chế bảo vệ trong khoảng thời gian chờ scale. Admission control, bounded queue, rate limit và load shedding giúp giữ hệ thống ổn định trong lúc capacity được bổ sung.

Autoscaling cũng cần được đặt ngưỡng theo dependency. Tăng API replica từ 10 lên 50 có thể làm số database connection tăng gấp năm lần. Nếu database không đủ capacity, scale ứng dụng sẽ chuyển quá tải xuống database.

## 14. Triển khai ngưỡng và cơ chế giảm tải trong pipeline

Thay đổi ngưỡng tải hoặc chính sách giảm tải có thể làm thay đổi hành vi production. Vì vậy, cần đưa chúng vào quy trình triển khai có kiểm soát.

Trước khi phát hành, nhóm nên:

1. Xác định metric và ngưỡng mới, kèm đơn vị và cửa sổ đánh giá.
2. Kiểm tra ngưỡng với baseline và kết quả load test.
3. Xác minh phản hồi khi vượt ngưỡng, gồm status code, header và hành vi client.
4. Kiểm tra priority và quota không làm bỏ đói nhóm công việc quan trọng.
5. Kiểm tra bounded queue và deadline để tránh tích lũy công việc vô hạn.
6. Thử nghiệm dependency chậm, mất kết nối và traffic spike.
7. Xác định cách tắt hoặc điều chỉnh policy nếu false positive xảy ra.
8. Rollout chính sách theo canary hoặc từng nhóm workload.
9. Theo dõi tỷ lệ từ chối, latency, backlog và kết quả nghiệp vụ.

Ngưỡng giảm tải quá thấp có thể từ chối request khi hệ thống vẫn còn khả năng phục vụ. Ngưỡng quá cao có thể khiến cơ chế chỉ kích hoạt sau khi tài nguyên đã cạn. Cần kiểm thử cả hai chiều: phản ứng đủ sớm và phục hồi đủ ổn định.

## 15. Ví dụ: dịch vụ đơn hàng bị quá tải

Giả sử orders-api nhận lượng request tăng gấp ba trong một chiến dịch. Database connection pool gần cạn, p99 latency tăng và hàng đợi xử lý đơn bắt đầu dài lên.

Nếu tiếp tục nhận mọi request, các request mới sẽ chờ lâu, timeout rồi retry. Retry làm lượng công việc tăng thêm, khiến database càng khó phục hồi.

Nhóm có thể áp dụng các bước:

1. Giữ capacity cho thao tác tạo và xác nhận đơn hàng.
2. Giới hạn concurrency của API theo khả năng database.
3. Rate limit các request tra cứu lặp hoặc client gửi quá nhanh.
4. Tạm giảm tác vụ gợi ý và báo cáo thời gian thực.
5. Đưa thông báo email vào queue có giới hạn và xử lý sau.
6. Từ chối sớm request không thiết yếu khi hệ thống đạt ngưỡng giảm tải.
7. Trả 429 hoặc 503 cùng hướng dẫn retry phù hợp.
8. Theo dõi connection pool, queue age, tỷ lệ giao dịch thành công và số request bị từ chối.
9. Khi tải giảm, gỡ giảm tải theo từng bước sau khi các chỉ số ổn định.

~~~mermaid
flowchart TD
    A["Traffic tăng đột biến"] --> B["Đo latency, error, pool và queue"]
    B --> C{"Còn capacity an toàn?"}
    C -->|Có| D["Tiếp tục nhận request và theo dõi"]
    C -->|Không| E["Admission control và concurrency limit"]
    E --> F["Ưu tiên luồng đơn hàng cốt lõi"]
    F --> G["Giảm/tạm dừng tác vụ tùy chọn"]
    G --> H["Từ chối sớm công việc vượt quota hoặc hết deadline"]
    H --> I["Theo dõi backlog và kết quả nghiệp vụ"]
    I --> J{"Tải đã ổn định?"}
    J -->|Không| K["Duy trì giảm tải, scale nếu dependency cho phép"]
    K --> I
    J -->|Có| L["Gỡ giảm tải từng bước"]
    L --> M["Xác minh SLO và đóng sự kiện"]
~~~

Trong ví dụ này, hệ thống vẫn có thể từ chối một phần request tra cứu hoặc trì hoãn email để bảo vệ giao dịch đơn hàng. Việc từ chối cần minh bạch để client có thể thử lại đúng cách; không được báo thành công nếu đơn hàng chưa được ghi nhận bền vững.

## 16. Các lỗi thường gặp khi giảm tải

| Dấu hiệu | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Hệ thống từ chối quá nhiều request dù tải bình thường | Ngưỡng đặt quá thấp hoặc metric không phản ánh capacity thật | Đo lại baseline, kiểm tra cửa sổ và điều kiện kích hoạt |
| Request vẫn timeout dù đã bật rate limit | Rate limit chỉ áp dụng ở một lớp; concurrency hoặc dependency vẫn bão hòa | Bổ sung concurrency limit, timeout và admission control gần nút thắt |
| Queue tăng vô hạn | Không có giới hạn queue hoặc producer không nhận backpressure | Đặt bounded queue, deadline và chính sách khi đầy |
| Sau khi từ chối request, client retry dồn dập | Thiếu Retry-After, backoff hoặc jitter | Chuẩn hóa phản hồi và hướng dẫn retry; dùng idempotency |
| Luồng quan trọng vẫn lỗi khi chức năng phụ chậm | Dùng chung pool hoặc tài nguyên | Tách bulkhead và quota theo loại công việc |
| Autoscaling làm database quá tải hơn | Replica mới mở thêm connection hoặc tăng truy vấn | Đặt connection budget, giới hạn scale và kiểm tra capacity dependency |
| Hệ thống liên tục bật/tắt chế độ giảm tải | Ngưỡng dao động hoặc thiếu hysteresis | Dùng ngưỡng kích hoạt/phục hồi riêng và cửa sổ đánh giá |
| Request bị từ chối nhưng không truy vết được | Thiếu metric/log theo lý do và route | Ghi nhận lý do từ chối, policy revision và workload |

Cần phân biệt request bị từ chối chủ động với request lỗi ngoài dự kiến. Tỷ lệ load shedding tăng có thể là dấu hiệu cơ chế bảo vệ đang hoạt động đúng, nhưng nếu kéo dài cũng cho thấy capacity hoặc traffic cần được xử lý.

## 17. Theo dõi hiệu quả của chính sách giảm tải

Một chính sách giảm tải không nên chỉ đo số request bị từ chối. Cần đánh giá liệu nó có bảo vệ được chức năng quan trọng và giúp hệ thống phục hồi hay không.

Các metric hữu ích:

- Số request bị từ chối theo lý do, route và tenant.
- Tỷ lệ request được admission control chấp nhận.
- Queue depth, queue age và số công việc hết deadline.
- Concurrency đang dùng và concurrency bị từ chối.
- Tỷ lệ retry và số request retry sau 429/503.
- Latency và error rate của luồng quan trọng.
- Tỷ lệ giao dịch thành công.
- Thời gian hệ thống ở trạng thái overload.
- Thời gian cần để backlog trở về mức bình thường.
- Tài nguyên được giải phóng sau khi giảm tải.

Cần theo dõi cả false positive (từ chối khi vẫn còn capacity) và false negative (tiếp tục nhận khi hệ thống đã quá tải). Hai loại sai lệch đều có chi phí: false positive làm mất cơ hội phục vụ, false negative có thể gây sự cố dây chuyền.

Metric từ chối nên có nhãn lý do hữu hạn, ví dụ rate_limit, queue_full, deadline_expired, dependency_unavailable hoặc concurrency_limit. Tránh dùng user ID hoặc request ID làm nhãn metric vì cardinality cao.

## 18. Runbook khi hệ thống chạm ngưỡng tải

Khi cảnh báo quá tải xuất hiện, người trực có thể theo trình tự:

1. Xác nhận metric, phạm vi dịch vụ và thời điểm bắt đầu.
2. Xác định nút thắt: CPU, memory, database, broker, worker pool hay dependency ngoài.
3. So sánh arrival rate với throughput và xem backlog có tăng liên tục không.
4. Kiểm tra thay đổi gần đây về artifact, cấu hình, traffic routing hoặc tác vụ nền.
5. Bật hoặc tăng mức bảo vệ theo policy đã phê duyệt: rate limit, concurrency limit hoặc load shedding.
6. Ưu tiên luồng nghiệp vụ cốt lõi và giảm công việc tùy chọn.
7. Dừng retry không kiểm soát hoặc giảm tốc độ producer.
8. Scale chỉ khi dependency và hạ tầng phía sau còn đủ capacity.
9. Theo dõi chỉ số nghiệp vụ, lỗi, latency và thời gian queue.
10. Khi ổn định, gỡ giảm tải theo từng bước và ghi nhận nguyên nhân.

Không nên tăng giới hạn một cách vội vàng chỉ để giảm số request bị từ chối. Nếu nút thắt là database hoặc nhà cung cấp ngoài, tăng concurrency có thể làm quá tải nặng hơn.

Sau sự cố, cần xem lại capacity model, ngưỡng, quota và chính sách retry. Nếu load shedding thường xuyên xảy ra trong điều kiện bình thường, cần xử lý nguyên nhân nền như thiếu capacity, query kém hiệu quả hoặc thiết kế phụ thuộc.

## 19. Những nhầm lẫn thường gặp

**“CPU chưa 100% thì hệ thống chưa quá tải.”** Một pool, queue, database hoặc dependency có thể đã bão hòa dù CPU tổng thể còn thấp.

**“Autoscaling sẽ giải quyết mọi đợt tăng tải.”** Scale có độ trễ và có thể làm tăng tải lên dependency dùng chung. Cần cơ chế bảo vệ trong thời gian scale.

**“Queue càng lớn càng an toàn.”** Queue không giới hạn có thể tích lũy công việc quá hạn, tiêu thụ bộ nhớ hoặc storage và làm thời gian phục hồi kéo dài.

**“Rate limit và load shedding là một.”** Rate limit giới hạn tốc độ theo quota; load shedding chủ động loại bỏ công việc khi capacity không đủ. Chúng có thể được phối hợp nhưng có mục tiêu khác nhau.

**“Từ chối request là thất bại của hệ thống.”** Từ chối sớm, có chủ đích có thể bảo vệ giao dịch quan trọng và tránh timeout dây chuyền. Điều quan trọng là phản hồi đúng và có thể thử lại khi phù hợp.

**“Có thể retry mọi request khi nhận 503.”** Retry không kiểm soát tạo retry storm và có thể lặp side effect. Client cần backoff, jitter, tôn trọng Retry-After và dùng idempotency cho thao tác ghi.

**“Giảm tải có thể âm thầm bỏ công việc đã nhận.”** Công việc đã được chấp nhận cần trạng thái bền vững, đối soát và thông báo phù hợp. Load shedding phải xác định rõ thời điểm từ chối và thời điểm hệ thống đã cam kết xử lý.

## 20. Checklist thiết kế ngưỡng tải và load shedding

Trước khi đưa chính sách vào production, nhóm nên xác nhận:

- Đã đo throughput và capacity theo từng loại công việc chưa?
- SLO, baseline và mức headroom đã được xác định chưa?
- Metric có phản ánh saturation ở pool, queue và dependency không?
- Có ngưỡng cảnh báo, ngưỡng giảm tải và ngưỡng khẩn cấp không?
- Có cửa sổ thời gian, hysteresis và điều kiện phục hồi không?
- Admission control có từ chối trước khi request tiêu thụ tài nguyên đắt tiền không?
- Rate limit và quota có áp dụng đúng route, client hoặc tenant không?
- Concurrency limit và bounded queue có giới hạn rõ không?
- Công việc có deadline và cách xử lý khi queue đầy không?
- Backpressure có truyền ngược tới producer không?
- Luồng nghiệp vụ cốt lõi có được ưu tiên và bảo vệ không?
- Tác vụ tùy chọn có thể trì hoãn hoặc giảm chất lượng an toàn không?
- Phản hồi 429/503 có hướng dẫn retry phù hợp không?
- Client có backoff, jitter và idempotency khi cần không?
- Autoscaling có tính tới capacity của database và dependency không?
- Dashboard có đo cả số request bị từ chối và kết quả nghiệp vụ không?
- Runbook có người chịu trách nhiệm, điều kiện bật/tắt và bước xác minh không?

Sau khi triển khai, cần xác minh chính sách hoạt động trong các bài test tải và tình huống dependency suy giảm. Một chính sách chỉ được coi là sẵn sàng khi nó bảo vệ được luồng quan trọng, không tạo hàng đợi vô hạn và cho phép hệ thống phục hồi có kiểm soát.

## 21. Kết nối ngưỡng tải với quyết định triển khai

Ngưỡng tải và cơ chế giảm tải là một phần của cấu hình vận hành, có thể thay đổi trực tiếp cách hệ thống phản hồi với người dùng. Khi triển khai phiên bản mới hoặc thay đổi traffic routing, nhóm cần xác minh capacity của từng dependency, đo baseline, kiểm thử quá tải và chuẩn bị chính sách từ chối hoặc trì hoãn công việc.

Một quy trình tốt xác định trước công việc nào cần bảo vệ, công việc nào có thể giảm chất lượng, khi nào từ chối request và điều kiện nào cho phép gỡ giảm tải. Trong lúc rollout, metric theo phiên bản và theo loại công việc giúp phát hiện nút thắt sớm. Nếu tải vượt ngưỡng, nhóm có thể bảo vệ luồng cốt lõi, giới hạn retry, áp dụng backpressure và chỉ scale khi các dependency còn khả năng đáp ứng.

Nhờ vậy, hệ thống có thể phản ứng có kiểm soát khi sức chứa chưa đủ: từ chối sớm thay vì timeout kéo dài, giữ tài nguyên cho nghiệp vụ quan trọng và phục hồi theo từng bước khi áp lực giảm.

