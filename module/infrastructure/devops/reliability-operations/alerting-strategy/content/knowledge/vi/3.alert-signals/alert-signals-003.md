# Áp dụng RED cho dịch vụ và USE cho tài nguyên

Khi một dịch vụ chậm hoặc trả lỗi, đội vận hành cần biết người dùng đang chịu ảnh hưởng ra sao và thành phần nào đang giới hạn khả năng xử lý. RED và USE là hai bộ tín hiệu bổ sung cho nhau để trả lời hai góc nhìn đó. RED tập trung vào lưu lượng yêu cầu và kết quả mà dịch vụ cung cấp. USE tập trung vào mức sử dụng, tình trạng chờ và lỗi của tài nguyên bên dưới.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, việc áp dụng đúng hai bộ tín hiệu giúp phát hiện suy giảm sức khỏe dịch vụ, xác định phạm vi ảnh hưởng, tìm nguyên nhân trong hạ tầng và thiết kế cảnh báo có thể hành động. Không phải mọi metric đều cần phát page. Tín hiệu chỉ trở thành cảnh báo khẩn cấp khi nó chỉ ra tác động hiện tại hoặc nguy cơ rõ ràng đối với người dùng và mục tiêu độ tin cậy.

Sau bài học này, bạn có thể:

- Giải thích Rate, Errors, Duration trong RED và Utilization, Saturation, Errors trong USE.
- Chọn metric RED phù hợp với API, dịch vụ xử lý nền và các hành trình người dùng.
- Chọn metric USE cho CPU, bộ nhớ, đĩa và mạng.
- Viết truy vấn Prometheus cơ bản để quan sát lưu lượng, tỷ lệ lỗi, độ trễ và áp lực tài nguyên.
- Kết hợp RED và USE để phân biệt triệu chứng với nguyên nhân có khả năng gây ra triệu chứng.
- Xây dựng ngưỡng cảnh báo theo mức độ ảnh hưởng, thời gian duy trì và khả năng hành động.

## 1. Hai góc nhìn cho một dịch vụ

Một API có thể trả về tỷ lệ lỗi cao trong khi CPU vẫn thấp, chẳng hạn khi cơ sở dữ liệu phụ thuộc bị lỗi. Ngược lại, CPU có thể đạt 95% trong một đợt tải ngắn nhưng API vẫn đáp ứng tốt vì còn đủ năng lực xử lý. Chỉ nhìn một nhóm metric sẽ dễ dẫn đến kết luận sai.

RED quan sát dịch vụ từ phía yêu cầu hoặc công việc mà nó xử lý:

- **Rate:** tốc độ yêu cầu hoặc công việc đi qua dịch vụ.
- **Errors:** số lượng hoặc tỷ lệ yêu cầu/công việc thất bại.
- **Duration:** thời gian xử lý, thường xem phân phối và các phân vị độ trễ.

USE quan sát từng tài nguyên mà dịch vụ sử dụng:

- **Utilization:** mức tài nguyên đang bận hoặc đã được sử dụng so với năng lực có sẵn.
- **Saturation:** lượng công việc phải chờ vì tài nguyên không đáp ứng kịp.
- **Errors:** lỗi phát sinh khi tài nguyên hoặc thiết bị thực hiện công việc.

Có thể hình dung luồng quan sát như sau:

    Người dùng hoặc luồng công việc
                 |
                 v
              Dịch vụ
                 |
          +------+------+
          |             |
          v             v
       RED signals   Tài nguyên
     Rate/Errors/    CPU, memory,
      Duration       disk, network
                         |
                         v
                    USE signals
              Utilization/Saturation/
                       Errors
          |             |
          +------+------+
                 |
                 v
       Đánh giá ảnh hưởng và cảnh báo
                 |
                 v
       Định tuyến, điều tra, hành động

RED cho biết dịch vụ đang cư xử thế nào. USE giúp xác định tài nguyên nào đang bận, có hàng đợi hoặc phát sinh lỗi. Khi đặt hai nhóm cạnh nhau trên cùng trục thời gian, đội trực có thể đối chiếu thời điểm lỗi bắt đầu với sự thay đổi tải, độ trễ và áp lực tài nguyên.

## 2. RED: quan sát dịch vụ qua yêu cầu

### Rate — tốc độ yêu cầu

Rate là số yêu cầu hoặc công việc được xử lý trong một đơn vị thời gian, thường là requests per second (RPS), messages per second hoặc jobs per minute. Rate giúp trả lời:

- Lưu lượng hiện tại tăng hay giảm so với bình thường?
- Có đợt tăng tải đột biến hoặc một luồng công việc bị dừng không?
- Một endpoint hoặc tenant cụ thể có chiếm phần lớn lưu lượng không?
- Số yêu cầu đầu vào có khớp với số yêu cầu hoàn tất không?

Với API HTTP, metric bộ đếm tổng số yêu cầu thường được truy vấn bằng hàm rate():

    sum by (service, route) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

Kết quả là tốc độ yêu cầu trung bình trong cửa sổ 5 phút, được nhóm theo dịch vụ và route. Nên dùng route đã chuẩn hóa như /orders/{id} thay cho đường dẫn chứa ID thực tế; nhãn có cardinality cao làm tăng chi phí lưu trữ và khiến dashboard khó đọc.

Rate tăng không tự động là sự cố. Một chiến dịch bán hàng có thể làm lưu lượng tăng đúng dự kiến. Điều cần theo dõi là quan hệ giữa tải, năng lực xử lý, lỗi và độ trễ. Rate giảm về gần 0 cũng có thể là tín hiệu quan trọng nếu dịch vụ phải luôn nhận yêu cầu: nguyên nhân có thể là lỗi định tuyến, mất kết nối, consumer dừng hoặc nguồn dữ liệu không còn phát sinh công việc.

Đối với worker hoặc hệ thống hàng đợi, nên tách số lượng thông điệp được nhận, xử lý thành công, xử lý thất bại và backlog còn tồn. Chỉ đo số thông điệp đã xử lý sẽ không phát hiện được tình trạng đầu vào tăng nhanh hơn năng lực tiêu thụ.

### Errors — lỗi của yêu cầu

Errors là số yêu cầu thất bại hoặc tỷ lệ yêu cầu thất bại trên tổng số yêu cầu hợp lệ. Số lỗi tuyệt đối cho biết khối lượng lỗi; tỷ lệ lỗi giúp so sánh khi lưu lượng thay đổi.

Với API có nhãn mã trạng thái HTTP, tỷ lệ phản hồi 5xx có thể được tính như sau:

    sum by (service, route) (
      rate(http_server_requests_total{service="checkout", status=~"5.."}[5m])
    )
    /
    sum by (service, route) (
      rate(http_server_requests_total{service="checkout"}[5m])
    )

Kết quả là tỷ lệ lỗi trong cửa sổ 5 phút. Truy vấn giả định bộ đếm có nhãn status; hệ thống khác có thể dùng code, outcome hoặc nhãn riêng. Hãy thay bằng metric và nhãn thực tế của ứng dụng.

Không phải mọi phản hồi 4xx đều là lỗi dịch vụ. Một yêu cầu không hợp lệ do người dùng gửi có thể được xử lý đúng khi API trả 400. Tuy nhiên, một số hành trình nghiệp vụ có thể cần theo dõi riêng tỷ lệ từ chối, thanh toán không thành công hoặc xác thực thất bại. Định nghĩa “lỗi” phải gắn với hợp đồng dịch vụ và trải nghiệm người dùng.

Khi lưu lượng bằng 0, phép chia tỷ lệ lỗi có thể không có mẫu số hoặc trả về giá trị không xác định. Không diễn giải tình trạng thiếu dữ liệu là 0% lỗi. Nếu dịch vụ cần nhận lưu lượng liên tục, hãy có tín hiệu riêng cho việc không có request, scrape thất bại hoặc pipeline metric bị gián đoạn.

### Duration — thời gian xử lý

Duration đo thời gian từ khi dịch vụ nhận công việc đến khi hoàn tất theo ranh giới đã chọn. Với HTTP, thường quan sát p50, p90, p95 và p99 thay vì chỉ nhìn trung bình. Trung bình có thể che khuất một nhóm nhỏ yêu cầu rất chậm; phân vị cao cho biết trải nghiệm của phần yêu cầu chậm hơn.

Nếu ứng dụng xuất histogram Prometheus, p95 có thể được tính như sau:

    histogram_quantile(
      0.95,
      sum by (le, service, route) (
        rate(http_server_request_duration_seconds_bucket{service="checkout"}[5m])
      )
    )

Đơn vị của metric ví dụ là giây. Histogram phải có các bucket đủ phù hợp với dải độ trễ cần quan sát. Nếu bucket quá thưa hoặc không bao phủ vùng độ trễ quan trọng, phân vị ước lượng có thể không đủ chính xác. Khi tổng hợp histogram từ nhiều instance, phải giữ nhãn le trong phép sum trước khi gọi histogram_quantile().

Hãy đo duration ở ranh giới có ý nghĩa. Thời gian xử lý phía server không nhất thiết bao gồm DNS, kết nối, truyền dữ liệu hoặc thời gian chờ ở phía trình duyệt. Với luồng bất đồng bộ, cần phân biệt thời gian xử lý một message với tổng thời gian từ lúc người dùng gửi yêu cầu đến khi công việc hoàn tất.

### Đọc ba tín hiệu RED cùng nhau

| Quan sát | Cách diễn giải ban đầu | Điều cần kiểm tra tiếp |
|---|---|---|
| Rate tăng, Errors tăng, Duration tăng | Dịch vụ có thể đã vượt năng lực hoặc phụ thuộc đang quá tải | CPU, hàng đợi, connection pool, database, giới hạn downstream |
| Rate ổn định, Errors tăng, Duration ổn định | Một nhánh nghiệp vụ hoặc phụ thuộc có thể thất bại nhanh | Mã trạng thái, lỗi nghiệp vụ, timeout và log theo trace |
| Rate ổn định, Duration tăng, Errors chưa tăng | Hệ thống đang chậm nhưng chưa vượt ngưỡng timeout | Saturation, lock, truy vấn chậm, retry và hàng đợi |
| Rate giảm bất thường, Errors không tăng | Nguồn lưu lượng hoặc đường định tuyến có thể bị gián đoạn | Gateway, load balancer, consumer, scrape target và nguồn phát sinh công việc |
| Rate tăng, Duration và Errors ổn định | Tải tăng nhưng dịch vụ hiện vẫn xử lý được | Xu hướng tài nguyên và dư địa năng lực |

Bảng trên là hướng điều tra, không phải kết luận nguyên nhân. Cần đối chiếu dashboard, trace, log, thay đổi triển khai và tín hiệu của các phụ thuộc trước khi hành động.

## 3. USE: quan sát sức khỏe tài nguyên

USE áp dụng cho từng tài nguyên riêng biệt. Với máy chủ, container hoặc node, hãy xem CPU, bộ nhớ, đĩa và mạng. Với hệ thống phân tán, có thể mở rộng cách nhìn này cho connection pool, thread pool, worker slot, quota hoặc thiết bị chuyên dụng.

### Utilization — mức sử dụng

Utilization cho biết tài nguyên đang được dùng bao nhiêu so với năng lực sẵn có. Ví dụ: tỷ lệ CPU bận, phần trăm bộ nhớ đang sử dụng, băng thông mạng so với tốc độ liên kết, hoặc tỷ lệ thời gian thiết bị lưu trữ đang thực hiện I/O.

CPU utilization có thể được ước lượng từ thời gian CPU không idle:

    1 - avg by (instance) (
      rate(node_cpu_seconds_total{mode="idle"}[5m])
    )

Kết quả nằm trong khoảng 0 đến 1 nếu exporter cung cấp đầy đủ các CPU logic. Nhân 100 để hiển thị phần trăm. Cần xác định rõ đang đo toàn node, một CPU logic hay quota của container. CPU utilization cao trong thời gian ngắn có thể là bình thường nếu latency vẫn ổn định và hàng đợi không tăng.

Tỷ lệ bộ nhớ đã dùng theo dữ liệu node exporter có thể ước lượng bằng:

    1 - (
      node_memory_MemAvailable_bytes
      / node_memory_MemTotal_bytes
    )

MemAvailable thường hữu ích hơn việc chỉ lấy tổng RAM trừ MemFree, vì hệ điều hành có thể dùng bộ nhớ cho cache có thể thu hồi. Với container, cần xem giới hạn memory của cgroup và working set tương ứng; số liệu toàn node không cho biết container đã gần chạm giới hạn riêng hay chưa.

Đối với đĩa, rate(node_disk_io_time_seconds_total[5m]) là một tín hiệu về phần thời gian thiết bị bận trong cửa sổ. Với mạng, có thể so sánh tốc độ byte truyền với dung lượng liên kết nếu biết chính xác capacity của interface. Những phép đo này phụ thuộc exporter, thiết bị, loại lưu trữ và cách tính năng lực; không nên áp một ngưỡng phần trăm chung cho mọi môi trường.

### Saturation — tình trạng chờ và áp lực

Saturation thể hiện công việc không được xử lý ngay vì tài nguyên đã bận hoặc năng lực phục vụ không đủ. Đây thường là tín hiệu sớm và có giá trị hơn một con số utilization đứng riêng.

Ví dụ:

- **CPU:** số tiến trình runnable, run queue kéo dài, CPU throttling hoặc thời gian chờ CPU tăng.
- **Bộ nhớ:** memory pressure, reclaim liên tục, swap-in/swap-out, allocation chờ hoặc container tiến gần giới hạn và bị OOM kill.
- **Đĩa:** độ sâu hàng đợi I/O, thời gian chờ I/O và độ trễ đọc/ghi tăng.
- **Mạng:** hàng đợi transmit/receive, packet drop, retransmission hoặc nghẽn ở interface và thiết bị trung gian.
- **Pool kết nối:** số waiter, thời gian chờ lấy connection và số connection đang sử dụng so với giới hạn.

Một tài nguyên có thể có utilization trung bình chưa quá cao nhưng vẫn saturation ở một phần nhỏ của hệ thống. Ví dụ một ổ đĩa cụ thể, một CPU core, một shard hoặc một pool kết nối có thể bị nghẽn trong khi số trung bình toàn cụm trông bình thường. Vì vậy, giữ chiều phân loại theo instance, device, pool hoặc shard khi điều tra.

### Errors — lỗi của tài nguyên

Errors trong USE là lỗi phát sinh từ tài nguyên hoặc thao tác truy cập tài nguyên. Ví dụ: lỗi đọc/ghi thiết bị lưu trữ, packet receive/transmit error, lỗi phần cứng, OOM kill, lỗi cấp phát hoặc thao tác bị từ chối do quota.

Với node exporter, có thể quan sát lỗi nhận gói trên interface bằng:

    sum by (instance, device) (
      rate(node_network_receive_errs_total[5m])
    )

Tên metric cụ thể phụ thuộc phiên bản exporter và hệ điều hành. Các lỗi lưu trữ, lỗi phần cứng, OOM và quota có thể đến từ exporter hoặc hệ thống giám sát chuyên biệt khác. Hãy xác nhận metric tồn tại, ý nghĩa bộ đếm, đơn vị và nhãn trước khi đưa vào cảnh báo.

Không đồng nhất mọi lỗi ứng dụng với USE Errors. HTTP 500 là lỗi ở góc nhìn dịch vụ RED; nguyên nhân có thể là code, dữ liệu đầu vào hoặc phụ thuộc. USE Errors tập trung vào lỗi thao tác của tài nguyên như thiết bị, network interface hoặc giới hạn cấp phát. Một lỗi ở tầng tài nguyên có thể dẫn đến lỗi RED, nhưng hai tín hiệu mô tả hai lớp khác nhau.

### Ví dụ USE theo từng tài nguyên

| Tài nguyên | Utilization | Saturation | Errors |
|---|---|---|---|
| CPU | CPU bận, quota đã dùng | Run queue, throttling, thời gian chờ | Lỗi phần cứng hoặc sự kiện liên quan đến CPU nếu nền tảng xuất metric |
| Bộ nhớ | Working set, memory đã dùng so với giới hạn | PSI, reclaim, swap, OOM pressure | OOM kill, allocation failure, lỗi phần cứng bộ nhớ |
| Đĩa | Thời gian bận, throughput, IOPS | Queue depth, I/O wait, latency | I/O error, filesystem error, thiết bị mất kết nối |
| Mạng | Throughput so với capacity | Queue, packet drop, retransmission | RX/TX error, interface fault |
| Connection pool | Số connection đang dùng | Waiter và thời gian chờ lấy connection | Connection reset, acquire timeout, lỗi kết nối |

## 4. Kết hợp RED và USE để điều tra

RED cho biết triệu chứng tại dịch vụ; USE giúp tìm tài nguyên có dấu hiệu giới hạn. Hãy dùng thời điểm bắt đầu, phạm vi và tương quan giữa các tín hiệu để hình thành giả thuyết, sau đó xác minh bằng trace, log và thay đổi gần nhất.

Ví dụ một API tìm kiếm có p95 tăng từ 120 ms lên 1,8 giây. Rate gần như không đổi và tỷ lệ lỗi bắt đầu tăng nhẹ. Dashboard USE cho thấy CPU của một nhóm node vẫn thấp, nhưng thời gian chờ I/O và độ sâu hàng đợi trên volume chứa chỉ mục tăng mạnh. Điều này gợi ý vấn đề ở tầng lưu trữ hoặc cách truy cập chỉ mục. Đội trực cần kiểm tra latency theo volume, truy vấn, cache và tình trạng thiết bị trước khi kết luận.

Một trường hợp khác: API có p95 tăng và 5xx tăng, trong khi CPU của node ứng dụng ở mức 95%, run queue tăng và container bị throttling. Đây là bằng chứng mạnh hơn cho giả thuyết dịch vụ đang thiếu năng lực CPU. Hành động có thể gồm kiểm tra tải bất thường, profiling, giới hạn concurrency hoặc mở rộng năng lực theo chính sách của hệ thống.

Quy trình điều tra gợi ý:

1. Xác nhận RED: endpoint hoặc luồng nào bị ảnh hưởng, rate ra sao, lỗi nào tăng và duration ở phân vị nào thay đổi.
2. Xác định phạm vi: toàn dịch vụ, một zone, một instance, một tenant hay một route.
3. Đối chiếu USE theo cùng thời điểm và phạm vi: CPU, memory, disk, network, pool hoặc quota nào có dấu hiệu bận, chờ hoặc lỗi.
4. Kiểm tra phụ thuộc và thay đổi: database, cache, queue, triển khai, cấu hình, traffic shift hoặc giới hạn mới.
5. Chọn hành động có thể giảm ảnh hưởng và kiểm tra lại RED sau khi thực hiện.
6. Ghi nhận bằng chứng, nguyên nhân đã xác minh và metric cần bổ sung nếu chưa đủ dữ liệu.

Không nên kết luận “CPU cao gây ra latency” chỉ vì hai đường biểu đồ cùng tăng. Có thể một đợt tải hoặc một truy vấn bất thường đồng thời làm cả CPU và latency tăng. Hãy tìm bằng chứng về thời gian chờ, throttling, profile hoặc trace để xác định quan hệ nhân quả.

## 5. Thiết kế ngưỡng cảnh báo từ RED và USE

Ngưỡng cảnh báo cần phản ánh hành động mà người nhận phải thực hiện. Với RED, ưu tiên cảnh báo khi lỗi hoặc độ trễ cho thấy trải nghiệm người dùng suy giảm. Rate thường là ngữ cảnh để đánh giá quy mô và tránh cảnh báo tỷ lệ từ vài yêu cầu đơn lẻ. Với USE, utilization cao thường là tín hiệu theo dõi; saturation hoặc lỗi tài nguyên kéo dài, có nguy cơ làm suy giảm SLI, có thể cần cảnh báo khẩn cấp.

Một số nguyên tắc thực tế:

- **Dựa trên SLO và hành trình người dùng.** Nếu p95 hoặc tỷ lệ lỗi vượt mục tiêu đã thống nhất, cảnh báo cần thể hiện rõ mức độ và thời gian vi phạm.
- **Dùng cả tỷ lệ và số lượng.** Tỷ lệ lỗi 100% từ một request không giống 10.000 request lỗi mỗi phút. Có thể yêu cầu rate tối thiểu khi phát cảnh báo tỷ lệ.
- **Duy trì đủ lâu để lọc dao động.** Dùng cửa sổ truy vấn và thời gian for phù hợp với độ phân giải metric, tốc độ phát hiện và thời gian phản ứng cần thiết.
- **Kết hợp tín hiệu có quan hệ.** CPU cao cùng run queue tăng đáng quan tâm hơn CPU cao đơn độc; p95 tăng cùng lỗi tăng đáng quan tâm hơn một metric hạ tầng tăng nhưng dịch vụ vẫn khỏe.
- **Phân biệt page và ticket.** Page khi cần con người hành động ngay để giảm ảnh hưởng; ticket hoặc cảnh báo không đánh thức khi cần điều tra theo kế hoạch.
- **Xử lý no data riêng.** Không có metric, scrape lỗi hoặc lưu lượng bằng không phải là trạng thái được mô hình hóa, không được âm thầm xem là khỏe mạnh.
- **Đặt ngưỡng theo baseline và năng lực.** Thiết bị, workload và môi trường khác nhau có đặc tính khác nhau. Ngưỡng phần trăm cần được kiểm chứng bằng tải thực tế.

Ví dụ rule Prometheus sau minh họa cảnh báo tỷ lệ 5xx cao trong 10 phút, đồng thời yêu cầu lưu lượng tối thiểu 1 request mỗi giây:

    groups:
      - name: checkout-red
        rules:
          - alert: CheckoutHighServerErrorRatio
            expr: |
              (
                sum by (service) (
                  rate(http_server_requests_total{service="checkout", status=~"5.."}[5m])
                )
                /
                sum by (service) (
                  rate(http_server_requests_total{service="checkout"}[5m])
                )
              ) > 0.05
              and on (service)
              sum by (service) (
                rate(http_server_requests_total{service="checkout"}[5m])
              ) > 1
            for: 10m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout server error ratio is elevated
              description: Verify affected routes, request volume and dependencies.
              runbook: checkout-high-server-error-ratio

Ví dụ giả định metric có nhãn service và status, và tỷ lệ 5xx trên 5% là mức cần đội trực xử lý cho dịch vụ này. Giá trị 5%, cửa sổ 5 phút, rate tối thiểu và thời gian for chỉ là giá trị minh họa; cần chọn theo SLO, lưu lượng và đặc điểm dịch vụ. Nếu mẫu số bằng 0, biểu thức tỷ lệ không tạo ra một tín hiệu khỏe mạnh; hãy thêm cảnh báo no traffic hoặc scrape failure khi phù hợp.

Với USE, không nên page chỉ vì CPU vượt 85% trong một phút. Có thể tạo cảnh báo ticket khi utilization cao kéo dài, sau đó nâng severity khi có saturation và tác động RED. Ví dụ logic cần theo dõi gồm CPU busy cao cùng run queue tăng, hoặc memory available thấp cùng PSI/OOM event. Metric PSI và các metric cgroup cần được kiểm tra theo kernel, runtime và exporter đang triển khai.

Một cảnh báo nên cung cấp service, instance hoặc resource, metric và giá trị hiện tại, cửa sổ quan sát, ngưỡng, thời điểm bắt đầu, dashboard và runbook. Nếu tín hiệu chỉ mang tính chẩn đoán, hãy gửi nó vào dashboard hoặc thông báo hỗ trợ điều tra để tránh đánh thức đội trực không cần thiết.

## 6. Tổ chức dashboard và nhãn metric

Dashboard RED nên có tổng quan theo dịch vụ, sau đó cho phép phân rã theo route, method, region hoặc dependency. Các panel thường hữu ích gồm:

- Rate đầu vào và rate hoàn tất, có thể tách theo route hoặc loại công việc.
- Error rate và số lỗi tuyệt đối, có phân loại mã hoặc outcome.
- Duration p50, p95 và p99, kèm mục tiêu hoặc ngưỡng tham chiếu.
- Số lượng request đang xử lý, queue depth hoặc tuổi message lâu nhất nếu dịch vụ bất đồng bộ.

Dashboard USE nên chia theo loại tài nguyên và giữ chiều instance/device để thấy điểm nghẽn cục bộ:

- CPU utilization, run queue, throttling và CPU theo container hoặc workload.
- Memory working set, available, pressure, swap và OOM event.
- Disk throughput, IOPS, busy time, queue depth và I/O latency.
- Network throughput, drops, errors, retransmission và interface state.
- Pool hoặc quota: mức sử dụng, giới hạn, số waiter, timeout và lỗi cấp phát.

Nhãn cần nhất quán để liên kết dashboard, alert và trace. Các nhãn thường hữu ích gồm service, environment, cluster, region, instance, route và team. Tránh dùng user_id, request_id, session ID hoặc URL chứa định danh động làm nhãn metric vì số lượng chuỗi thời gian có thể tăng không kiểm soát. Dùng trace hoặc log để truy vấn các định danh chi tiết.

Đảm bảo metric có đơn vị và ngữ nghĩa rõ ràng: giây hay mili giây, byte hay bit, bộ đếm tích lũy hay gauge, giá trị theo node hay container. Với counter, dùng rate() hoặc increase() để phân tích tốc độ hoặc tổng tăng trong cửa sổ; không lấy giá trị counter hiện tại làm số lỗi tức thời. Với gauge, không áp dụng rate() trừ khi metric có ngữ nghĩa bộ đếm phù hợp.

## 7. Kiểm thử tín hiệu trước khi đưa vào trực ca

Metric có thể tồn tại nhưng vẫn sai do instrumentation đặt sai ranh giới, nhãn không nhất quán, bucket histogram không phù hợp hoặc exporter ngừng thu thập. Trước khi bật page, hãy kiểm tra:

| Kiểm tra | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| RED Rate | Tạo lưu lượng thử có kiểm soát và so sánh số request với log hoặc gateway | Tốc độ và tổng số request khớp trong sai số dự kiến |
| RED Errors | Tạo một số lỗi có chủ đích trong môi trường thử | Bộ đếm lỗi và error ratio tăng đúng loại lỗi |
| RED Duration | Tạo request nhanh và chậm có kiểm soát | Histogram ghi nhận đúng đơn vị và phân vị phản ánh thay đổi |
| USE Utilization | Tạo tải CPU, memory, disk hoặc network có giới hạn | Metric thay đổi theo đúng tài nguyên và phạm vi |
| USE Saturation | Tạo tình huống chờ có kiểm soát, ví dụ giới hạn concurrency hoặc I/O | Queue, waiter, PSI hoặc latency tài nguyên phản ánh áp lực |
| USE Errors | Kiểm thử bằng cơ chế an toàn phù hợp với môi trường thử | Metric lỗi tăng đúng khi thao tác tài nguyên thất bại |
| Alert rule | Dùng dữ liệu thử hoặc rule test để kích hoạt điều kiện | Đúng nhãn, threshold, thời gian duy trì và severity |
| No data | Tạm ngắt scrape target trong môi trường thử | Hệ thống phân biệt mất dữ liệu với dịch vụ khỏe |
| Routing và runbook | Xác minh receiver, đội trực, dashboard và hướng dẫn | Người nhận biết dịch vụ nào bị ảnh hưởng và bước đầu tiên cần làm |

Không tạo lỗi phần cứng hoặc gây cạn tài nguyên trên môi trường production chỉ để kiểm thử. Dùng môi trường thử, tải mô phỏng hoặc công cụ kiểm thử có giới hạn và kế hoạch khôi phục.

## 8. Tình huống áp dụng: dịch vụ xử lý đơn hàng

Một dịch vụ xử lý đơn hàng nhận message từ queue và gọi API kho hàng. Đội vận hành quan sát RED cho dịch vụ worker: message rate đầu vào, tỷ lệ xử lý thất bại và thời gian từ lúc worker nhận đến khi hoàn tất. Đồng thời, dashboard USE theo dõi CPU, memory, disk và connection pool của worker.

Trong một đợt tăng tải, rate đầu vào tăng gấp ba. Rate xử lý thành công không tăng tương ứng, tuổi message lâu nhất tăng và p95 duration tăng. Error ratio ban đầu vẫn thấp. USE cho thấy CPU không quá cao nhưng số waiter của connection pool tăng, thời gian lấy connection kéo dài. Điều này gợi ý worker đang chờ kết nối tới database hoặc dịch vụ phụ thuộc.

Đội trực kiểm tra connection pool, số connection đang mở, thời gian query và giới hạn phía database. Sau khi xác minh pool bị cấu hình quá nhỏ so với concurrency hợp lệ, đội điều chỉnh theo giới hạn an toàn và theo dõi lại RED: backlog giảm, duration trở về mức bình thường và tỷ lệ xử lý thành công tăng. USE cũng xác nhận waiter và thời gian chờ connection giảm.

Nếu chỉ nhìn CPU, đội có thể mở rộng worker và làm tăng số kết nối tranh chấp database. Nếu chỉ nhìn RED, đội biết worker chậm nhưng khó xác định nơi chờ. Hai bộ tín hiệu kết hợp giúp chọn hành động sát với nguyên nhân hơn.

## 9. Sai lầm thường gặp

- **Dùng Rate như mục tiêu sức khỏe độc lập.** Rate cao có thể là tải bình thường; rate thấp có thể là lỗi nguồn lưu lượng. Cần so sánh với kỳ vọng và các tín hiệu khác.
- **Chỉ đếm số lỗi mà không tính tỷ lệ.** Số lỗi tuyệt đối tăng khi lưu lượng tăng; tỷ lệ lỗi giúp so sánh chất lượng nhưng cần đi cùng lưu lượng tối thiểu.
- **Chỉ xem latency trung bình.** Phân vị cao và histogram thường bộc lộ nhóm request chậm bị trung bình che khuất.
- **Coi CPU utilization là saturation.** CPU bận chưa chắc có hàng đợi; cần xem run queue, throttling và độ trễ dịch vụ.
- **Coi memory used cao luôn là thiếu bộ nhớ.** Cache có thể thu hồi; hãy xem available, pressure, swap và OOM.
- **Dùng một ngưỡng utilization cho mọi đĩa và mạng.** Năng lực thiết bị khác nhau; saturation và latency có thể quan trọng hơn phần trăm bận.
- **Lấy trung bình toàn cụm che điểm nghẽn.** Một instance, volume hoặc shard có thể quá tải trong khi toàn cụm vẫn bình thường.
- **Đưa nhãn có cardinality cao vào metric.** Định danh request và người dùng nên nằm trong trace hoặc log.
- **Page cho metric chẩn đoán mà không có hành động.** Chỉ page khi người trực cần hành động ngay để giảm tác động hoặc ngăn sự cố sắp xảy ra.
- **Bỏ qua lỗi thu thập dữ liệu.** Không có metric không đồng nghĩa không có lỗi; cần theo dõi scrape, exporter và pipeline telemetry.

## 10. Tự kiểm tra

1. RED gồm những tín hiệu nào và mỗi tín hiệu trả lời câu hỏi gì về dịch vụ?
2. Vì sao tỷ lệ lỗi cần được xem cùng request rate?
3. Phân biệt CPU utilization với CPU saturation bằng những ví dụ nào?
4. Vì sao memory available và memory pressure thường có ý nghĩa hơn một con số memory used đứng riêng?
5. Một API có p95 tăng, error rate tăng, CPU thấp nhưng disk queue tăng. Bạn sẽ kiểm tra những bằng chứng nào tiếp theo?
6. Những nhãn nào nên tránh đưa vào metric vì cardinality cao?

**Gợi ý trả lời:** RED gồm Rate, Errors và Duration; rate cho biết quy mô lưu lượng, errors cho biết mức thất bại, duration cho biết thời gian xử lý. Tỷ lệ lỗi từ lưu lượng rất thấp có thể dao động mạnh nên cần xem cùng số request. CPU utilization là phần CPU bận, còn saturation thể hiện công việc phải chờ như run queue hoặc throttling. Memory available phản ánh phần có thể cấp phát, còn pressure và OOM cho biết hệ thống đang chịu sức ép thực tế. Với p95 và lỗi tăng cùng disk queue, cần kiểm tra latency theo volume, I/O wait, truy vấn, cache, trace và thời điểm thay đổi. Tránh user ID, request ID, session ID và đường dẫn động.

RED và USE tạo thành hai lớp quan sát có thể ghép nối: một lớp đo chất lượng dịch vụ mà người dùng nhận được, lớp còn lại cho biết tài nguyên có đủ năng lực phục vụ hay đang phát sinh áp lực và lỗi. Khi định nghĩa metric rõ ràng, đặt ngưỡng theo tác động, kiểm thử dữ liệu và cung cấp runbook, các tín hiệu này giúp đội trực phát hiện vấn đề sớm và hành động có căn cứ.
