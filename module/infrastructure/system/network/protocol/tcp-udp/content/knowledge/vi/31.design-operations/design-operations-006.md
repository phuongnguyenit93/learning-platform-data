# Thiết lập chỉ số, log và cảnh báo có thể hành động

## Mục tiêu

Khi vận hành dịch vụ dùng TCP hoặc UDP, nhóm kỹ thuật cần trả lời nhanh ba câu hỏi: hệ thống có đang gặp vấn đề không, người dùng hoặc luồng dữ liệu nào bị ảnh hưởng, và bước kiểm tra tiếp theo là gì? Chỉ số (metrics), log và cảnh báo (alerts) bổ sung cho nhau để trả lời các câu hỏi đó. Chỉ số cho biết xu hướng và mức độ; log ghi lại sự kiện cùng ngữ cảnh; cảnh báo đưa một tín hiệu đã được chọn đến đúng người có thể xử lý.

Bài học này thuộc chương **Thiết kế và vận hành** của module NETWORK_PROTOCOL_TCP_UDP. Module giúp phân biệt TCP truyền luồng byte có kết nối với UDP chuyển datagram gọn nhẹ, hiểu các đánh đổi về thứ tự, độ tin cậy và độ trễ, đồng thời sử dụng handshake, ACK, retransmission, flow/congestion control, socket và công cụ phân tích gói tin để chẩn đoán mạng. Vì vậy, bộ quan sát cần phản ánh cả sức khỏe ứng dụng lẫn hành vi của hai giao thức.

Sau bài học, bạn có thể:

- Chọn chỉ số phù hợp để theo dõi độ tin cậy, độ trễ, tải và lỗi của kết nối TCP cũng như luồng UDP.
- Thiết kế log có cấu trúc, đủ ngữ cảnh để nối một sự cố với request, socket hoặc endpoint liên quan.
- Tạo cảnh báo dựa trên tác động và có hành động xử lý rõ ràng.
- Kết hợp dashboard, log, socket statistics và packet capture để khoanh vùng nguyên nhân.

## 1. Bắt đầu từ câu hỏi vận hành

Không nên bắt đầu bằng việc bật mọi metric mà hệ điều hành hoặc thư viện cung cấp. Hãy bắt đầu từ những điều đội vận hành cần biết:

1. **Tính sẵn sàng:** dịch vụ có nhận và xử lý được kết nối hoặc datagram không?
2. **Độ trễ:** thời gian thiết lập kết nối, xử lý request và truyền dữ liệu có tăng không?
3. **Độ tin cậy:** có timeout, reset, retransmission, mất datagram hoặc lỗi gửi/nhận không?
4. **Năng lực:** số kết nối, socket, hàng đợi, thông lượng và mức sử dụng tài nguyên có tiến gần giới hạn không?
5. **Phạm vi ảnh hưởng:** lỗi xảy ra trên toàn dịch vụ, một instance, một vùng mạng hay một nhóm client?

Mỗi câu hỏi nên gắn với một tín hiệu có thể đo, một ngưỡng hoặc mục tiêu phù hợp, và một hướng điều tra. Ví dụ, nếu người dùng báo request chậm, dashboard cần cho biết độ trễ tăng ở tầng ứng dụng hay thời gian chờ mạng; log cần chứa mã request và endpoint; cảnh báo cần chỉ ra dịch vụ và nhóm instance bị ảnh hưởng.

## 2. Chọn chỉ số: ứng dụng trước, giao thức sau

Metrics là dữ liệu số được thu thập theo thời gian. Ba loại thường dùng là:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Counter | Chỉ tăng, thường dùng để đếm sự kiện tích lũy | Số kết nối lỗi, số datagram bị loại bỏ |
| Gauge | Giá trị có thể tăng hoặc giảm | Số socket đang mở, độ dài hàng đợi |
| Histogram | Phân bố một đại lượng, thường dùng cho độ trễ hoặc kích thước | Thời gian xử lý request, kích thước datagram |

Với counter, hãy quan sát tốc độ tăng trong một khoảng thời gian thay vì chỉ nhìn tổng từ lúc tiến trình khởi động. Với histogram, hãy xem các phân vị như p50, p95 và p99 cùng số lượng mẫu; trung bình có thể che khuất một nhóm request rất chậm. Với gauge, cần biết giá trị bình thường và giới hạn thực tế của tài nguyên.

### 2.1. Chỉ số ở tầng ứng dụng

Đây thường là lớp phản ánh trải nghiệm người dùng rõ nhất. Tối thiểu nên theo dõi:

- Số request hoặc message nhận được, hoàn tất và thất bại.
- Tỷ lệ lỗi theo loại: timeout, từ chối, lỗi xác thực, lỗi xử lý, lỗi phụ thuộc.
- Độ trễ xử lý ở các phân vị, tách theo thao tác quan trọng.
- Số request đang xử lý, độ sâu hàng đợi và thời gian chờ trong hàng đợi.
- Số byte hoặc message gửi/nhận, nếu thông lượng có ý nghĩa với dịch vụ.

Với TCP, hãy phân biệt thời gian thiết lập kết nối với thời gian xử lý sau khi kết nối đã được thiết lập. Một kết nối có thể bắt tay thành công nhưng request vẫn chậm do ứng dụng, máy chủ đích hoặc cơ sở dữ liệu. Với UDP, ứng dụng thường phải định nghĩa thế nào là một message hợp lệ và được xử lý thành công; việc socket gửi thành công không chứng minh datagram đã đến đích hay đã được xử lý.

### 2.2. Chỉ số TCP

TCP cung cấp luồng byte có kết nối, đảm bảo thứ tự và truyền lại dữ liệu khi phát hiện mất mát. Những tín hiệu sau giúp quan sát các cơ chế này:

| Tín hiệu | Điều cần tìm hiểu | Diễn giải thận trọng |
|---|---|---|
| Kết nối mới và kết nối đang mở | Tốc độ tạo kết nối, số kết nối đồng thời | Tăng đột biến có thể do tải thật, retry hoặc client không tái sử dụng kết nối |
| Thời gian connect và tỷ lệ connect timeout | Khả năng hoàn tất bắt tay TCP | Tăng có thể liên quan đến đường mạng, firewall, backlog, máy chủ hoặc DNS ở bước trước đó |
| Connection reset và đóng bất thường | Kết nối bị đóng ngoài dự kiến | Cần đối chiếu phía chủ động đóng, timeout ứng dụng và log hai đầu |
| Retransmission và duplicate ACK | Dấu hiệu TCP phải truyền lại hoặc nhận dữ liệu trùng lặp | Tăng kéo dài có thể gợi ý mất gói hoặc tắc nghẽn; một giá trị đơn lẻ không đủ kết luận |
| RTT và thời gian chờ ACK | Độ trễ khứ hồi và phản hồi của peer | So sánh theo vùng, endpoint và thời gian; RTT cao không tự chứng minh mất gói |
| Socket theo trạng thái | ESTABLISHED, SYN-SENT, TIME-WAIT và các trạng thái khác | Nhiều socket ở một trạng thái có thể chỉ ra vòng đời kết nối bất thường hoặc tải cao |
| Listen backlog và lỗi tràn hàng đợi | Khả năng nhận kết nối mới | Cần kiểm tra tốc độ accept, tải CPU và cấu hình giới hạn socket |

Tên metric phụ thuộc hệ điều hành, kernel, exporter và phiên bản công cụ. Một số hệ thống Linux cung cấp bộ đếm TCP qua SNMP hoặc công cụ như nstat; không giả định mọi máy đều xuất cùng tên metric. Hãy ghi rõ nguồn, đơn vị, cách tính và phiên bản trong tài liệu vận hành.

### 2.3. Chỉ số UDP

UDP gửi từng datagram độc lập, không có handshake, ACK hay retransmission ở tầng giao vận. Vì vậy, các bộ đếm socket và kernel cần được bổ sung bằng số liệu do ứng dụng tạo ra:

- Datagrams và bytes nhận/gửi mỗi giây.
- Số datagram không hợp lệ, bị loại bỏ, không có socket đích hoặc không thể đưa vào hàng đợi nhận.
- Số lỗi gửi/nhận từ socket và số lần ứng dụng gặp buffer đầy.
- Kích thước datagram, tỷ lệ datagram bị phân mảnh nếu có thể quan sát, và lỗi liên quan đến kích thước.
- Nếu giao thức ứng dụng có sequence number hoặc request ID: số message thiếu, trùng, đến sai thứ tự, đến muộn và số lần ứng dụng tự retry.
- Tỷ lệ phản hồi hoặc xác nhận ở tầng ứng dụng, nếu mô hình giao thức có phản hồi.

Không được diễn giải số datagram gửi thành công từ lời gọi socket như số datagram đã đến máy nhận. UDP không tự xác nhận việc giao nhận. Nếu ứng dụng cần biết message có đến hay không, nó phải có cơ chế phản hồi, sequence number, timeout hoặc xác nhận riêng; khi đó hãy đo các cơ chế này ở tầng ứng dụng.

### 2.4. Đặt metric trong ngữ cảnh

Metric hữu ích cần có nhãn vừa đủ để khoanh vùng. Các chiều thường có giá trị gồm service, môi trường, region, instance, protocol, operation và kết quả. Tránh dùng địa chỉ IP tùy ý, port ngẫu nhiên, request ID, user ID hoặc chuỗi lỗi tự do làm nhãn metric: mỗi giá trị mới có thể tạo một chuỗi thời gian mới, khiến cardinality và chi phí lưu trữ tăng mạnh.

Nếu cần phân tích theo client hoặc request cụ thể, hãy đặt định danh đó trong log hoặc trace có kiểm soát quyền truy cập. Metric nên trả lời xu hướng tổng quát; log và trace phục vụ điều tra từng trường hợp.

## 3. Thiết kế log có cấu trúc

Log là bản ghi sự kiện đã xảy ra. Log tốt giúp trả lời: sự kiện gì xảy ra, ở đâu, khi nào, với request hoặc kết nối nào, kết quả ra sao và có thể kiểm tra tiếp điều gì.

### 3.1. Trường nên có

Một bản ghi thường cần timestamp có múi giờ hoặc UTC, mức độ nghiêm trọng, tên service, môi trường, instance, tên sự kiện, kết quả, thời lượng và mã tương quan. Với hoạt động mạng, có thể thêm protocol, operation, địa chỉ/port peer đã được chính sách cho phép ghi, socket hoặc connection ID, số byte, số message, timeout và mã lỗi.

Ví dụ bản ghi JSON minh họa cho một lần TCP connect timeout:

~~~json
{
  "timestamp": "2026-12-11T10:15:32.481Z",
  "level": "WARN",
  "service": "gateway",
  "instance": "gateway-03",
  "event": "tcp_connect_failed",
  "protocol": "tcp",
  "peer": "api.internal:443",
  "operation": "create_session",
  "duration_ms": 3000,
  "timeout_ms": 3000,
  "error_code": "connect_timeout",
  "request_id": "req-example-42"
}
~~~

Đây là ví dụ về cấu trúc, không phải bản ghi từ một hệ thống thật. Mã request giúp tìm các log liên quan; tên sự kiện và mã lỗi ổn định giúp truy vấn mà không phải phân tích câu văn tự do. Không ghi payload, token, cookie, khóa bí mật hoặc dữ liệu cá nhân nhạy cảm vào log. Địa chỉ peer và request ID cũng cần tuân theo chính sách bảo mật, thời hạn lưu trữ và quyền truy cập của tổ chức.

### 3.2. Ghi sự kiện đúng mức

Nên ghi các mốc có ý nghĩa như bắt đầu/kết thúc kết nối, timeout, reset, lỗi parse, message bị loại bỏ, hàng đợi đầy và thay đổi trạng thái quan trọng. Tránh ghi một dòng cho mỗi packet trong đường xử lý bình thường: lưu lượng cao sẽ tạo khối lượng log lớn, làm tăng chi phí và có thể khiến log quan trọng bị chìm. Packet capture phù hợp hơn khi cần xem header, cờ TCP, sequence number, retransmission hoặc datagram cụ thể; chỉ bật trong phạm vi và thời gian cần thiết.

Chọn level nhất quán:

- DEBUG: chi tiết phục vụ điều tra có chủ đích, thường tắt hoặc lấy mẫu trong vận hành thường ngày.
- INFO: mốc vòng đời và sự kiện bình thường có giá trị vận hành.
- WARN: bất thường có thể tự phục hồi hoặc chưa gây ảnh hưởng rõ rệt.
- ERROR: một thao tác quan trọng thất bại hoặc dữ liệu không thể xử lý.
- FATAL/CRITICAL: tiến trình hoặc thành phần không thể tiếp tục phục vụ.

Không dùng ERROR cho mọi lần client đóng kết nối bình thường, cũng không hạ một lỗi làm mất dữ liệu xuống DEBUG. Cần phân biệt đóng kết nối có chủ đích, client cancel, timeout do chính sách và lỗi ngoài dự kiến.

### 3.3. Kết nối log với metric và trace

Metric cho thấy thời điểm tỷ lệ timeout tăng. Từ dashboard, người trực chọn service và instance bị ảnh hưởng, sau đó truy vấn log theo cùng khoảng thời gian, operation và error code. Nếu hệ thống có tracing, trace ID hoặc request ID cho phép lần theo các bước xử lý giữa dịch vụ. Đồng bộ đồng hồ giữa máy chủ là điều kiện quan trọng: timestamp lệch có thể khiến chuỗi sự kiện trông sai thứ tự.

## 4. Tạo cảnh báo có thể hành động

Một cảnh báo tốt có đủ bốn thành phần:

1. **Triệu chứng:** điều gì đang bất thường, đo bằng metric nào?
2. **Tác động:** người dùng, request hoặc luồng dữ liệu nào có thể bị ảnh hưởng?
3. **Ngưỡng và thời gian:** mức độ nào, kéo dài bao lâu mới cần can thiệp?
4. **Hành động:** người nhận nên kiểm tra dashboard, log, socket hay packet capture nào trước?

Ưu tiên cảnh báo theo tác động dịch vụ hoặc SLO. Ví dụ, tỷ lệ request lỗi và p99 latency tăng trên một dịch vụ quan trọng thường đáng chú ý hơn một counter TCP tăng nhẹ nhưng chưa gây ảnh hưởng. Cảnh báo trên một chỉ số giao thức nên được đối chiếu với triệu chứng ở tầng ứng dụng để tránh báo động giả.

### 4.1. Chọn ngưỡng và cửa sổ thời gian

Ngưỡng cần dựa trên baseline, SLO, năng lực hệ thống và mức biến động bình thường. Với counter, thường dùng tốc độ tăng trong cửa sổ thời gian. Với tỷ lệ lỗi, cần xem cả tử số lẫn mẫu số: 100% lỗi từ một request có thể không có ý nghĩa như 5% lỗi trên hàng nghìn request. Với histogram, hãy theo dõi phân vị và lượng mẫu. Dùng khoảng thời gian duy trì (for) để lọc spike ngắn, nhưng đừng đặt quá dài khiến sự cố nghiêm trọng được phát hiện muộn.

Ví dụ biểu thức minh họa theo cú pháp Prometheus, giả sử ứng dụng đã xuất hai counter tương ứng:

~~~promql
sum(rate(app_requests_total{result="error"}[5m]))
/
clamp_min(sum(rate(app_requests_total[5m])), 1)
~~~

Biểu thức trên ước tính tỷ lệ request lỗi trong 5 phút. Tên metric và label là ví dụ; cần thay bằng metric thật của dịch vụ. Một rule thực tế cần thêm ngưỡng theo SLO, điều kiện đủ lưu lượng và thời gian duy trì phù hợp. Không sao chép một ngưỡng chung cho mọi service.

### 4.2. Gợi ý nhóm cảnh báo TCP và UDP

| Nhóm | Tín hiệu kết hợp | Hướng xử lý đầu tiên |
|---|---|---|
| TCP không thiết lập được kết nối | Connect timeout tăng, tỷ lệ kết nối thành công giảm | Kiểm tra DNS nếu có, đường đi, firewall, listener, SYN backlog và log ở hai đầu |
| TCP suy giảm chất lượng | Retransmission hoặc RTT tăng đồng thời p95/p99 latency tăng | So sánh theo instance/region, kiểm tra packet loss, congestion, NIC và tuyến mạng |
| TCP cạn tài nguyên | Số socket, file descriptor hoặc hàng đợi tiến sát giới hạn; lỗi accept tăng | Kiểm tra socket state, tốc độ accept/close, giới hạn hệ điều hành và rò rỉ kết nối |
| UDP mất hoặc loại bỏ datagram | Bộ đếm receive error/drop tăng, message đến ứng dụng giảm | Kiểm tra receive buffer, tốc độ đọc socket, MTU, packet capture và tải máy nhận |
| UDP không có phản hồi ứng dụng | Tỷ lệ response hoặc ACK ở tầng ứng dụng giảm, timeout phía gửi tăng | Đối chiếu sender/receiver, sequence number, endpoint, hàng đợi và logic retry |

Một cảnh báo UDP về datagram mất chỉ có thể được tạo nếu có cách đo việc mất, chẳng hạn sequence number ở tầng ứng dụng hoặc bộ đếm drop phù hợp. Không thể suy ra chắc chắn số datagram mất chỉ từ số byte gửi đi.

### 4.3. Phân cấp và nội dung thông báo

- **Page/on-call:** lỗi đang gây hoặc có nguy cơ cao gây gián đoạn, cần người trực phản ứng ngay.
- **Ticket/warning:** xu hướng cần điều tra trong giờ làm việc nhưng chưa cần đánh thức người trực.
- **Dashboard only:** tín hiệu phục vụ phân tích và lập kế hoạch, chưa có hành động tức thời.

Nội dung cảnh báo nên nêu service, môi trường, region/instance, triệu chứng, giá trị hiện tại, ngưỡng, cửa sổ thời gian, liên kết dashboard và runbook. Runbook phải nêu các bước xác minh, lệnh hoặc công cụ phù hợp, cách xác định phạm vi ảnh hưởng, điều kiện escalation và tiêu chí đóng cảnh báo. Tránh thông báo mơ hồ như “TCP có vấn đề”.

Gộp các cảnh báo cùng một nguyên nhân gốc để tránh gửi hàng trăm thông báo khi một vùng mạng gặp sự cố. Dùng inhibit hoặc dependency rule nếu nền tảng cảnh báo hỗ trợ, đồng thời giữ lại tín hiệu đủ để nhận biết phạm vi ảnh hưởng.

## 5. Dashboard phục vụ điều tra

Một dashboard vận hành mạng nên có các hàng thông tin từ tổng quan đến chi tiết:

1. **Sức khỏe dịch vụ:** request rate, error rate, p95/p99 latency, availability hoặc SLO.
2. **Kết nối:** số kết nối mới, kết nối đang mở, connect latency, timeout và reset.
3. **Chất lượng TCP:** RTT, retransmission, trạng thái socket và hàng đợi listener.
4. **Lưu lượng UDP:** datagram/byte gửi nhận, receive error/drop, kích thước message và phản hồi tầng ứng dụng.
5. **Tài nguyên máy:** CPU, memory, file descriptor, network interface drops/errors và queue depth.
6. **Phân vùng:** theo region, instance, protocol, operation và endpoint đã được chuẩn hóa.

Các biểu đồ phải dùng đơn vị rõ ràng, hiển thị khoảng thời gian và cho phép lọc cùng một chiều giữa các panel. Đặt metric ứng dụng cạnh metric giao thức để người trực thấy liệu retransmission tăng có trùng với latency tăng hay không. Đặt log/trace link cạnh panel nếu nền tảng hỗ trợ.

## 6. Quy trình điều tra khi có cảnh báo

Hãy đi từ tác động đến nguyên nhân, tăng dần độ chi tiết:

~~~mermaid
flowchart TD
    A[Nhận cảnh báo] --> B{Có ảnh hưởng người dùng?}
    B -->|Có| C[Xác định service, region, instance và thời điểm]
    B -->|Chưa rõ| D[Đối chiếu SLO, request rate và error rate]
    D --> C
    C --> E[So sánh metric ứng dụng với metric TCP/UDP]
    E --> F{Tín hiệu nghiêng về lớp nào?}
    F -->|Ứng dụng| G[Tra log và trace theo request/operation]
    F -->|TCP| H[Kiểm tra socket, RTT, retransmission, backlog]
    F -->|UDP| I[Kiểm tra drop, buffer, sequence và phản hồi ứng dụng]
    G --> J[Thu hẹp nguyên nhân và khắc phục]
    H --> K[Packet capture có mục tiêu nếu cần]
    I --> K
    K --> J
    J --> L[Xác nhận metric phục hồi và ghi nhận sự cố]
~~~

Ví dụ: cảnh báo p99 latency tăng cùng retransmission tăng trên một region. Trước hết xác định request nào bị ảnh hưởng và từ thời điểm nào. Nếu chỉ một instance có vấn đề, so sánh NIC, CPU, socket và tuyến mạng của instance đó với các instance khỏe. Dùng log theo request ID để xác định thao tác chậm. Nếu cần packet capture, lọc theo host/port và khoảng thời gian ngắn để kiểm tra retransmission, duplicate ACK hoặc thời gian phản hồi. Sau khi khắc phục, xác nhận cả metric mạng lẫn trải nghiệm request trở lại baseline.

Với UDP, giả sử bộ đếm receive drop tăng nhưng sender vẫn ghi nhận gửi thành công. Kiểm tra tốc độ đọc socket, kích thước receive buffer, tải CPU và queue ở receiver. Nếu ứng dụng có sequence number, thống kê khoảng trống và message trùng để xác định mức mất quan sát được ở tầng ứng dụng. Capture tại sender và receiver trong một khoảng ngắn có thể giúp phân biệt datagram rời sender nhưng không đến receiver với datagram đã đến máy nhưng bị ứng dụng bỏ lỡ.

## 7. Công cụ hỗ trợ và giới hạn của từng nguồn

- **Metrics backend và dashboard:** theo dõi xu hướng, tỷ lệ và phân vị trong thời gian dài.
- **Log search:** truy vấn sự kiện, lỗi và ngữ cảnh theo request hoặc instance.
- **ss:** xem socket, trạng thái kết nối và một số thông tin TCP trên Linux.
- **nstat hoặc netstat:** đọc các bộ đếm mạng do hệ điều hành cung cấp; tên và mức hỗ trợ tùy nền tảng.
- **ethtool:** kiểm tra thông tin và bộ đếm của network interface khi driver hỗ trợ.
- **tcpdump hoặc Wireshark:** quan sát packet để kiểm tra handshake, cờ TCP, retransmission, kích thước và datagram.

Mỗi nguồn có giới hạn. Bộ đếm kernel thường là tổng ở phạm vi máy hoặc network namespace, không tự gắn với một request cụ thể. Log chỉ phản ánh điều ứng dụng đã ghi lại. Packet capture chỉ thấy lưu lượng tại điểm đặt capture và có thể bỏ lỡ packet nếu máy quá tải hoặc capture không đúng interface. Hãy kết hợp nhiều nguồn, ghi rõ điểm quan sát và tránh kết luận vượt quá dữ liệu.

Khi chạy packet capture, chọn interface, host/port và thời lượng đủ hẹp; bảo vệ file capture vì header hoặc payload có thể chứa thông tin nhạy cảm. Ưu tiên giới hạn capture vào header nếu mục tiêu chỉ là chẩn đoán TCP/UDP, kiểm soát quyền truy cập và xóa theo chính sách lưu trữ.

## 8. Ví dụ cấu hình và vận hành tối thiểu

Một dịch vụ TCP có thể bắt đầu với các metric sau:

~~~text
app_requests_total{service, operation, result}
app_request_duration_seconds{service, operation}
tcp_connections_open{service, instance}
tcp_connect_failures_total{service, instance, reason}
tcp_retransmissions_total{instance}
tcp_rtt_seconds{service, instance}
~~~

Một dịch vụ UDP có thể bắt đầu với:

~~~text
udp_datagrams_received_total{service, instance}
udp_datagrams_sent_total{service, instance}
udp_receive_errors_total{service, instance, reason}
udp_receive_queue_drops_total{instance}
app_messages_processed_total{service, operation, result}
app_message_sequence_gaps_total{service, stream}
app_response_timeout_total{service, operation}
~~~

Đây là tên metric gợi ý, không phải chuẩn bắt buộc. Chọn tên theo quy ước của hệ thống, định nghĩa rõ counter/gauge/histogram, đơn vị, label và nơi thu thập. Không thêm label có giá trị không giới hạn như request ID vào các metric trên.

Trước khi đưa cảnh báo vào trực ca, hãy thử nghiệm với dữ liệu thật hoặc mô phỏng có kiểm soát: tạo một tình huống timeout, tăng tải, làm đầy hàng đợi thử nghiệm hoặc tạo lỗi có thể quan sát; xác nhận metric thay đổi, log có đủ trường, cảnh báo kích hoạt đúng và runbook dẫn đến bước kiểm tra có ích. Sau đó theo dõi false positive, cảnh báo bị bỏ qua và thời gian phát hiện để điều chỉnh ngưỡng.

## 9. Những lỗi thiết kế thường gặp

- **Chỉ theo dõi CPU và memory:** có thể bỏ qua connect timeout, socket cạn, hàng đợi đầy hoặc UDP drop.
- **Chỉ nhìn counter tích lũy:** tổng retransmission lớn sau nhiều ngày không cho biết hiện tại có sự cố; hãy xem tốc độ tăng và tỷ lệ.
- **Cảnh báo từ một metric đơn lẻ:** retransmission tăng nhẹ hoặc một socket ở TIME-WAIT không tự chứng minh dịch vụ đang lỗi.
- **Không đo ở tầng ứng dụng:** UDP send thành công không chứng minh datagram được xử lý; TCP connect thành công không chứng minh request thành công.
- **Ghi log thiếu correlation ID:** khó nối sự kiện giữa nhiều thành phần và khó tìm một request cụ thể.
- **Đưa dữ liệu có cardinality cao vào label:** gây bùng nổ số chuỗi thời gian và tăng chi phí.
- **Cảnh báo không có runbook hoặc chủ sở hữu:** người nhận biết có lỗi nhưng không biết bắt đầu từ đâu.
- **Lưu packet capture quá rộng hoặc quá lâu:** tăng chi phí và rủi ro lộ dữ liệu.

## 10. Danh sách kiểm tra trước khi vận hành

- [ ] Có metric request/message rate, error rate và latency ở tầng ứng dụng.
- [ ] Có metric phù hợp với giao thức: connect/reset/retransmission/socket cho TCP; datagram/drop/buffer và tín hiệu tầng ứng dụng cho UDP.
- [ ] Counter được phân tích bằng rate; latency được quan sát bằng histogram và phân vị.
- [ ] Label có cardinality kiểm soát được; metric có đơn vị và định nghĩa rõ ràng.
- [ ] Log có timestamp, service, instance, event, result, duration và correlation ID khi phù hợp.
- [ ] Log không chứa payload hoặc bí mật ngoài chính sách cho phép.
- [ ] Mỗi cảnh báo quan trọng có tác động, ngưỡng, thời gian duy trì, chủ sở hữu, dashboard và runbook.
- [ ] Cảnh báo được thử nghiệm và có cơ chế giảm trùng lặp, false positive.
- [ ] Có quy trình điều tra kết hợp dashboard, log, socket statistics và packet capture có mục tiêu.
- [ ] Có quy định về quyền truy cập và thời hạn lưu trữ log, trace và packet capture.

## Kết luận

Thiết lập quan sát hiệu quả bắt đầu từ câu hỏi vận hành và trải nghiệm người dùng. Metrics cho thấy xu hướng và mức độ, log cung cấp sự kiện cùng ngữ cảnh, còn cảnh báo đưa tín hiệu quan trọng đến người có trách nhiệm với một bước xử lý rõ ràng. Với TCP, cần theo dõi kết nối, RTT, retransmission, socket và hàng đợi; với UDP, cần theo dõi datagram, drop, buffer và bổ sung xác nhận ở tầng ứng dụng khi nghiệp vụ yêu cầu. Kết hợp các lớp tín hiệu này giúp đội vận hành phát hiện sự cố sớm, khoanh vùng có căn cứ và xác nhận việc khắc phục.
