# Mạng và lưu lượng

## Phân phối không đều, bám phiên và ảnh hưởng đến quan sát kết quả

Load balancer có thể phân phối request đến nhiều replica nhưng điều đó không bảo đảm mỗi replica nhận cùng số request hoặc cùng lượng công việc. Một số kết nối tồn tại lâu, một số phiên người dùng phát sinh nhiều request hơn, request có chi phí xử lý khác nhau và một số replica có năng lực khác nhau. Khi bật session affinity (bám phiên), cùng một người dùng hoặc khóa định tuyến thường quay lại một replica đã chọn, khiến phân phối tải có thể lệch thêm.

Phân phối không đều không nhất thiết là lỗi của load balancer. Nó có thể là hệ quả của thuật toán định tuyến, đặc điểm kết nối, hành vi người dùng, dữ liệu nóng hoặc cấu hình affinity. Vấn đề xuất hiện khi nhóm chỉ nhìn tổng request của toàn service mà không quan sát theo replica, phiên bản, zone hoặc nhóm người dùng. Một canary có thể trông ổn định ở mức tổng thể trong khi một replica chịu tải quá cao hoặc một nhóm người dùng gặp lỗi nhiều hơn.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cần hiểu cách lưu lượng thực tế được phân phối để thiết kế rollout, chọn session affinity và đánh giá kết quả phát hành bằng dữ liệu đại diện.

### 1. Phân phối request không đồng nghĩa với phân phối tải

Có ít nhất ba đại lượng khác nhau cần quan sát:

- **Số request:** số lần một replica nhận và xử lý request trong một khoảng thời gian.
- **Số kết nối:** số kết nối TCP hoặc connection đang mở tại replica.
- **Khối lượng công việc:** tài nguyên cần để xử lý request, có thể biểu hiện qua CPU, memory, thời gian xử lý, I/O, số truy vấn hoặc độ dài hàng đợi.

Ba đại lượng này không nhất thiết tỷ lệ thuận. Một replica có thể nhận ít request nhưng mỗi request chạy truy vấn lớn hoặc xử lý file nặng. Một replica khác có nhiều request đọc cache nhanh nhưng dùng ít CPU. Vì vậy, chia đều số request chưa chắc chia đều tải.

Ví dụ:

| Replica | Request/phút | Thời gian CPU trung bình/request | CPU ước tính tiêu thụ |
|---|---:|---:|---:|
| A | 600 | 20 ms | 12 giây/phút |
| B | 600 | 80 ms | 48 giây/phút |
| C | 600 | 25 ms | 15 giây/phút |

Ba replica nhận cùng số request nhưng replica B tiêu thụ CPU cao gấp nhiều lần. Nếu chỉ xem request count, nhóm có thể kết luận tải đã cân bằng trong khi B đang gần bão hòa.

Ngược lại, nếu các replica có năng lực khác nhau, số request bằng nhau cũng không phải mục tiêu đúng. Replica có CPU lớn hơn, cache tốt hơn hoặc ít giới hạn kết nối hơn có thể nhận tỷ lệ request cao hơn. Mục tiêu là phân phối công việc phù hợp với năng lực và duy trì chất lượng dịch vụ, không phải luôn tạo ra các con số giống hệt nhau.

### 2. Các nguyên nhân làm lưu lượng phân phối lệch

Một số nguyên nhân thường gặp:

**Kết nối tồn tại lâu.** Load balancer ở tầng L4 thường chọn backend khi thiết lập kết nối TCP. Nếu một client giữ kết nối lâu, các request tiếp theo trên kết nối đó tiếp tục đi đến cùng backend. Một replica có nhiều kết nối lâu có thể giữ tải cao dù thuật toán chọn kết nối ban đầu là round-robin.

**Keep-alive và multiplexing.** HTTP keep-alive cho phép tái sử dụng kết nối; HTTP/2 và gRPC có thể multiplex nhiều request hoặc stream trên cùng một connection. Nếu cân bằng ở cấp connection, nhiều request có thể tập trung vào một replica trong thời gian dài.

**Hành vi người dùng khác nhau.** Một số phiên người dùng gửi nhiều request hơn, tải nhiều dữ liệu hoặc thực hiện thao tác tốn tài nguyên. Nếu phiên được ghim vào một replica, khác biệt hành vi biến thành chênh lệch tải giữa các replica.

**Request có chi phí khác nhau.** Request đọc cache, truy vấn báo cáo, upload file và xử lý thanh toán có mức tiêu thụ CPU, memory, I/O và thời gian khác nhau. Chỉ đếm request sẽ che khuất sự khác biệt này.

**Dữ liệu nóng hoặc khóa nóng.** Một tenant, tài khoản, sản phẩm hoặc partition có lưu lượng vượt trội. Nếu consistent hashing hoặc affinity ánh xạ khóa đó vào một replica hay shard cụ thể, điểm nóng có thể xuất hiện.

**Năng lực replica không đồng nhất.** Instance khác loại máy, giới hạn CPU, memory, số worker hoặc trạng thái cache có thể xử lý tốc độ khác nhau.

**Health filtering và slow start.** Replica mới hoặc vừa phục hồi có thể được đưa vào routing quá nhanh, trong khi cache chưa ấm hoặc pool chưa ổn định. Replica khác bị loại do health check khiến phần tải còn lại dồn sang số endpoint ít hơn.

**Retry và failover.** Một backend chậm có thể khiến client retry, tạo thêm request. Nếu retry tiếp tục chọn cùng endpoint hoặc một nhóm nhỏ endpoint, tải bị khuếch đại.

**Phạm vi định tuyến và locality.** Client trong một zone có thể ưu tiên replica cùng zone. Nếu lượng client giữa các zone khác nhau hoặc một zone thiếu replica, phân phối toàn cụm có thể lệch dù từng zone có vẻ cân bằng.

### 3. Thuật toán cân bằng tải và giới hạn của chúng

Thuật toán load balancing quyết định cách chọn backend từ tập endpoint hợp lệ. Không có thuật toán nào tự động giải quyết mọi dạng lệch tải.

| Thuật toán | Cách chọn | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Round-robin | Lần lượt chọn endpoint theo vòng | Đơn giản, dễ dự đoán khi request tương đối đồng đều | Không xét thời gian xử lý, tải hiện tại hoặc số kết nối |
| Weighted round-robin | Chọn theo trọng số cấu hình | Phù hợp khi replica có năng lực khác nhau | Trọng số tĩnh có thể không phản ánh tải tức thời |
| Least connections | Ưu tiên backend có ít kết nối đang mở | Hữu ích khi thời gian sống connection khác nhau | Một kết nối có thể chứa nhiều request hoặc workload rất khác nhau |
| Least requests | Ưu tiên backend có ít request đang hoạt động | Có thể phản ánh mức bận tốt hơn connection count | Không trực tiếp đo chi phí xử lý mỗi request |
| Random / power of two choices | Chọn ngẫu nhiên hoặc chọn tốt hơn trong một vài ứng viên | Tránh một số điểm yếu của lựa chọn tuần tự, chi phí thấp | Kết quả vẫn phụ thuộc chất lượng tín hiệu tải |
| Latency/EWMA-based | Ưu tiên endpoint có độ trễ quan sát thấp hơn | Có thể tránh backend đang chậm | Độ trễ chịu ảnh hưởng request mix và có thể tạo vòng phản hồi |
| Consistent hashing | Ánh xạ key vào endpoint tương đối ổn định | Giữ affinity theo key và giảm di chuyển khi membership đổi | Key nóng có thể tạo hotspot; thêm/xóa endpoint làm một phần key chuyển nơi |

Round-robin chỉ phân phối đều số lần chọn nếu tập endpoint và cách chọn không thay đổi đáng kể. Nó không bảo đảm request hoàn tất, CPU hoặc latency được chia đều. Least connections cũng có thể sai lệch khi một connection HTTP/2 mang hàng trăm stream còn connection khác gần như rảnh.

Một số load balancer cân bằng ở tầng L4 theo connection; một số proxy tầng L7 có thể chọn backend cho từng request hoặc stream. Cần xác định rõ đơn vị được cân bằng: packet, connection, request, stream, session hay key. Đơn vị đó quyết định cách hiểu số liệu phân phối.

### 4. Kết nối dài hạn và multiplexing ảnh hưởng ra sao?

Ở tầng TCP, backend thường được chọn khi kết nối được thiết lập. Nếu client mở một connection rồi gửi nhiều request qua keep-alive, các request đó thường tiếp tục đi đến backend đã nhận connection. Khi một client có nhiều connection hoặc connection tồn tại rất lâu, số request giữa các backend có thể lệch khỏi vòng chọn ban đầu.

HTTP/2 và gRPC làm hiện tượng này rõ hơn. Nhiều stream đồng thời có thể chạy trên cùng một connection. Nếu load balancer chỉ cân bằng connection, một connection có nhiều stream hoạt động có thể tạo tải lớn trên một replica. Least connections đếm một connection như một đơn vị, trong khi workload thực tế có thể lớn hơn nhiều.

HTTP/3 dùng QUIC trên UDP và có cơ chế connection migration riêng; việc định tuyến phụ thuộc vào khả năng hỗ trợ của load balancer, proxy và hạ tầng mạng. Không nên mặc định mọi giao thức đều có cùng hành vi với TCP.

Khi điều tra lệch tải, hãy so sánh:

- Số connection đang mở và tuổi của connection.
- Số request/stream đang hoạt động trên mỗi connection.
- Request rate theo backend.
- Thời gian xử lý và CPU theo backend.
- Số client hoặc session được ghim vào từng backend.
- Cách proxy tái sử dụng upstream connection.

Nếu connection-level balancing gây lệch, có thể cân nhắc request-aware balancing ở tầng proxy, giới hạn thời gian sống connection, điều chỉnh pool hoặc dùng thuật toán theo request đang hoạt động. Mọi thay đổi cần được kiểm thử với giao thức và đặc điểm tải thực tế; đóng connection quá thường xuyên có thể tăng chi phí handshake, TLS và CPU.

### 5. Session affinity là gì?

**Session affinity** (còn gọi là sticky session hoặc session persistence) là cơ chế cố gắng đưa các request thuộc cùng một phiên người dùng hoặc cùng một khóa định tuyến đến cùng backend trong một khoảng thời gian.

Affinity có thể dựa trên:

- Cookie do load balancer hoặc ứng dụng phát hành.
- Session identifier trong cookie hoặc header.
- Hash của một thuộc tính như user ID hoặc tenant ID.
- Địa chỉ IP nguồn, trong một số hệ thống cũ hoặc mạng có đặc điểm phù hợp.
- Một khóa được xác định bởi gateway hoặc service mesh.

Ví dụ, load balancer gắn cookie định tuyến cho trình duyệt sau request đầu tiên. Những request tiếp theo gửi cookie đó sẽ được chuyển đến cùng replica nếu replica còn tồn tại và chính sách cho phép.

Affinity có thể hữu ích khi ứng dụng lưu session hoặc cache cục bộ trong bộ nhớ instance. Nó cũng có thể giảm chi phí tải lại dữ liệu và giữ một số trạng thái tạm trong cùng tiến trình. Tuy nhiên, affinity không tự bảo đảm tính nhất quán dữ liệu và không thay thế kho session dùng chung khi cần khả năng phục hồi.

### 6. Lợi ích và chi phí của sticky session

| Khía cạnh | Lợi ích có thể có | Chi phí hoặc rủi ro |
|---|---|---|
| Session cục bộ | Request quay lại instance đang giữ session | Instance hỏng có thể làm mất session nếu không có bản sao |
| Cache cục bộ | Tận dụng dữ liệu đã nạp, giảm cache miss | Một replica có thể thành hotspot; cache các replica khác không được dùng đều |
| Hiệu năng | Giảm một số lần tra cứu hoặc khởi tạo trạng thái | Người dùng có phiên nặng có thể làm một replica quá tải |
| Mở rộng | Có thể giữ người dùng ở backend cũ trong giai đoạn chuyển tiếp | Replica mới không nhận phần tải tương ứng; scale-in cần xử lý phiên đang ghim |
| Canary | Giữ một người dùng trong cùng nhóm phiên bản | Tỷ lệ request thực tế theo nhóm có thể lệch nhiều so với tỷ lệ người dùng |
| Khả năng phục hồi | Tránh chuyển backend liên tục khi endpoint ổn định | Khi backend lỗi, chuyển phiên có thể làm mất state hoặc gây đăng nhập lại |

Sticky session thường biến phân phối theo request thành phân phối theo phiên hoặc theo khóa. Nếu các phiên có kích thước khác nhau, tỷ lệ request trên mỗi replica sẽ không đồng đều. Một nhóm nhỏ người dùng có hoạt động rất cao có thể tạo ra phần lớn traffic của replica được ghim vào họ.

Vì vậy, cần xác định rõ lợi ích của affinity có lớn hơn chi phí vận hành hay không. Với ứng dụng stateless và session được lưu trong database, distributed cache hoặc token phía client, thường có thể giảm hoặc bỏ affinity để load balancer phân phối linh hoạt hơn.

### 7. Các cách triển khai session affinity

**Cookie-based affinity.** Load balancer phát cookie hoặc đọc cookie do ứng dụng tạo. Cookie có thể chứa định danh backend được mã hóa hoặc một token ánh xạ đến backend trong bảng trạng thái. Cách này phù hợp với HTTP browser session, nhưng cần cấu hình domain, path, expiration và thuộc tính bảo mật.

**Application session identifier.** Ứng dụng tạo session ID và gateway hash hoặc ánh xạ ID đó đến backend. Cần bảo vệ session ID như một credential có khả năng đại diện người dùng; tránh đưa dữ liệu nhạy cảm trực tiếp vào cookie không được ký/mã hóa.

**Source IP affinity.** Load balancer hash địa chỉ IP nguồn để chọn backend. Cách này đơn giản nhưng có thể làm nhiều người dùng phía sau cùng NAT/proxy bị dồn vào một replica. Người dùng di chuyển mạng hoặc đổi IP có thể chuyển backend và mất session cục bộ. Vì vậy, source IP thường không phải lựa chọn tốt cho ứng dụng Internet có người dùng phân tán.

**Consistent hashing theo user/tenant/key.** Một thuộc tính được hash vào một tập backend. Cách này hữu ích khi cần locality theo tenant hoặc key, nhưng key có độ nóng khác nhau có thể gây hotspot. Khi tập endpoint thay đổi, một phần key sẽ được ánh xạ lại; cần hiểu hành vi và tác động lên cache/session.

**Session store dùng chung.** Session được lưu ở database hoặc distributed cache và bất kỳ replica nào cũng có thể đọc. Khi đó, affinity có thể không cần thiết. Cần thiết kế TTL, tính nhất quán, mã hóa, quyền truy cập và khả năng chịu lỗi của session store.

Nếu dùng cookie affinity, cần cân nhắc Secure, HttpOnly và SameSite phù hợp với luồng xác thực. Cookie không nên để lộ hostname nội bộ hoặc thông tin hạ tầng có thể bị khai thác. Token định tuyến nên được ký hoặc mã hóa để client không thể tự sửa backend đích.

### 8. Vì sao phân phối theo người dùng và theo request cho kết quả khác nhau?

Giả sử có 100 phiên người dùng và load balancer chia đều 10 phiên cho mỗi replica trong 10 replica. Trên bề mặt, phân phối người dùng là 10% mỗi replica. Nhưng mỗi phiên có số request khác nhau:

| Replica | Số phiên | Request từ các phiên | Tỷ lệ request |
|---|---:|---:|---:|
| A | 10 | 1.000 | 5% |
| B | 10 | 3.000 | 15% |
| C | 10 | 4.000 | 20% |
| D | 10 | 1.500 | 7,5% |
| E | 10 | 2.500 | 12,5% |
| F | 10 | 1.000 | 5% |
| G | 10 | 2.000 | 10% |
| H | 10 | 1.500 | 7,5% |
| I | 10 | 2.000 | 10% |
| J | 10 | 1.500 | 7,5% |

Các con số minh họa cho thấy số phiên bằng nhau không có nghĩa số request bằng nhau. Nếu phiên của replica C và B có request nặng hơn, chênh lệch tài nguyên có thể còn lớn hơn tỷ lệ request.

Khi phân tích traffic, cần tách ít nhất:

- **User/session share:** tỷ lệ người dùng hoặc phiên được gán vào nhóm.
- **Request share:** tỷ lệ request thực tế đi đến nhóm.
- **Work share:** tỷ lệ CPU time, byte, query hoặc đơn vị xử lý tiêu thụ.
- **Outcome share:** tỷ lệ thành công, lỗi và latency theo nhóm.

Không nên dùng một tỷ lệ duy nhất để kết luận canary đã nhận đúng phần traffic hoặc hệ thống đang cân bằng.

### 9. Session affinity ảnh hưởng đến rollout và canary

Trong canary rollout, nhóm có thể muốn một tỷ lệ nhỏ người dùng được gán ổn định vào phiên bản mới để quan sát hành vi qua nhiều lần truy cập. Affinity hỗ trợ mục tiêu này: cùng một user hoặc session tiếp tục vào cùng nhóm phiên bản trong thời gian thử nghiệm.

Nhưng tỷ lệ canary cần được diễn giải đúng. Nếu 5% session được gán vào canary nhưng nhóm đó tạo 25% request, canary đang nhận tải lớn hơn nhiều so với tỷ lệ người dùng. Ngược lại, nếu nhóm canary gồm các phiên ít hoạt động, 5% request có thể không đủ để kiểm tra tải hoặc các luồng nghiệp vụ hiếm.

Khi dùng affinity cho canary:

1. Xác định đơn vị phân nhóm là user, session, tenant hay request.
2. Dùng khóa ổn định và có kiểm soát để gán nhóm.
3. Ghi lại cohort/release group trong telemetry mà không tiết lộ danh tính cá nhân.
4. Đo cả tỷ lệ user/session và request/workload theo nhóm.
5. So sánh latency, error rate, saturation và chỉ số nghiệp vụ giữa canary và stable.
6. Theo dõi phân bố theo tenant, vùng, thiết bị hoặc loại request để phát hiện bias.
7. Có cơ chế loại một phiên khỏi canary hoặc chuyển về stable khi cần, đồng thời xử lý session state tương ứng.

Một canary không đại diện có thể tạo kết luận sai. Ví dụ, nếu hash theo user ID và một nhóm tenant lớn vô tình được gán vào canary, kết quả phản ánh đặc điểm nhóm đó nhiều hơn thay đổi phần mềm. Cần kiểm tra cohort balance và request mix trước khi quyết định mở rộng rollout.

### 10. Tác động đến metrics và cách quan sát

Metric tổng hợp của service có thể che khuất hotspot. Giả sử chín replica có latency thấp và một replica có latency rất cao; trung bình toàn service có thể vẫn nằm trong ngưỡng, trong khi người dùng được ghim vào replica đó liên tục gặp chậm.

Nên phân rã telemetry theo các chiều cần thiết:

- Service và endpoint/route.
- Replica hoặc backend ID.
- Phiên bản ứng dụng, release và nhóm canary.
- Zone/region.
- Loại request hoặc operation.
- Tenant/cohort đã được chuẩn hóa hoặc pseudonymized.
- Kết quả, status code và loại lỗi.

Các metric cần theo dõi gồm:

| Nhóm metric | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| Phân phối | Request rate, active connections, stream count theo replica | Traffic có tập trung vào một số backend không? |
| Tài nguyên | CPU, memory, network bytes, I/O, file descriptors | Backend nào đang bão hòa và vì sao? |
| Độ trễ | p50, p95, p99 theo replica và route | Một nhóm người dùng hoặc backend có chậm bất thường không? |
| Chất lượng | Error rate, timeout, retry, reset, rejected request | Lỗi có tập trung ở replica hoặc phiên bản nào không? |
| Hàng đợi | Queue depth, worker utilization, in-flight requests | Backend có tích tụ công việc không hoàn tất không? |
| Phiên | Active sessions, sessions per replica, session age, affinity hit rate | Session đang phân bố ra sao và có bị ghim quá lâu không? |
| Canary | User share, request share, work share, outcome share | Tỷ lệ cohort có đại diện cho traffic và workload không? |

Đối với latency, nên dùng histogram và tính percentile theo từng chiều cần thiết. Không nên lấy trung bình các p95 của từng replica để suy ra p95 toàn service; percentile không có tính cộng tuyến tính. Cần tổng hợp histogram hoặc raw observations theo phương pháp phù hợp.

### 11. Đo mức độ mất cân bằng

Có thể bắt đầu bằng cách so sánh request rate và workload của từng replica với giá trị kỳ vọng.

Nếu thuật toán chọn backend theo từng request và các replica có trọng số bằng nhau, tỷ lệ request kỳ vọng là:

\[
share_i^{expected} = \frac{1}{N}
\]

Nếu mỗi replica có trọng số định tuyến (w_i), tỷ lệ lựa chọn kỳ vọng theo trọng số là:

\[
share_i^{expected} = \frac{w_i}{\sum_j w_j}
\]

Sai lệch giữa tỷ lệ thực tế và kỳ vọng có thể được biểu diễn bằng:

\[
deviation_i = share_i^{actual} - share_i^{expected}
\]

Đây là chỉ báo để tìm replica nhận nhiều hoặc ít traffic hơn cấu hình. Nó không chứng minh replica đó đang quá tải; cần kết hợp với CPU, latency, queue và request mix.

Một chỉ số tổng quát khác là coefficient of variation (CV):

\[
CV = \frac{\sigma(x)}{\mu(x)}
\]

Trong đó `x` có thể là request rate, active request, CPU utilization hoặc workload proxy của từng replica. CV cao cho biết độ phân tán lớn so với trung bình. Cần tính riêng cho từng loại metric và so sánh theo thời gian; CV của request count có thể cao trong khi CPU vẫn cân bằng nếu request có chi phí khác nhau.

Các tỷ lệ kỳ vọng ở trên mô tả đơn vị mà thuật toán chọn backend. Nếu load balancer chọn theo connection, chúng phản ánh tỷ lệ connection được phân bổ; request share và work share vẫn có thể khác đáng kể.

Với replica có năng lực không đồng nhất, không nên so sánh CPU utilization hoặc request count một cách máy móc. Hãy chuẩn hóa theo capacity, weight hoặc baseline đã đo. Một replica được cấu hình trọng số gấp đôi có thể hợp lý khi nhận gấp đôi request nếu latency và saturation vẫn tương đương.

### 12. Những sai lệch trong quan sát kết quả phát hành

Một số cách tổng hợp có thể dẫn đến kết luận sai:

**Chỉ xem metric cấp service.** Một replica lỗi có thể bị che bởi các replica khỏe. Luôn có drill-down theo backend và phiên bản.

**So sánh tỷ lệ request thay vì số người dùng.** Canary có thể nhận số request lớn từ ít người dùng có hoạt động cao. Cần đo cả cohort size và request volume.

**Dùng trung bình latency.** Một nhóm nhỏ request rất chậm có thể không làm average tăng nhiều nhưng ảnh hưởng lớn đến trải nghiệm. Theo dõi p95/p99 và phân phối latency.

**Không kiểm soát request mix.** Stable có thể nhận nhiều request cache hit, còn canary nhận request cache miss hoặc operation nặng. So sánh thô có thể quy nhầm khác biệt workload thành khác biệt phiên bản.

**Không tính retry.** Một request lỗi có thể được thử lại nhiều lần và làm request count tăng. Cần phân biệt original request, retry attempt và kết quả cuối cùng.

**Không theo dõi session affinity.** Một nhóm session bị ghim vào replica có lỗi có thể gặp lỗi lặp lại; metric tổng hợp theo request không thể hiện số người dùng bị ảnh hưởng.

**Gộp nhiều zone hoặc tenant.** Một zone có mạng chậm hoặc một tenant có dữ liệu nóng có thể làm kết quả tổng hợp lệch. Phân rã theo locality và nhóm tải khi có ý nghĩa.

**Thay đổi tập backend giữa cửa sổ so sánh.** Autoscaling hoặc rollout thay số replica và capacity. Cần ghi nhận topology, replica count, weight và release state cùng metric.

### 13. Giảm mất cân bằng mà không phá vỡ phiên

Khi thấy tải lệch, không nên lập tức tắt affinity hoặc thay thuật toán. Trước tiên cần xác định nguyên nhân và xem ứng dụng có phụ thuộc vào state cục bộ hay không.

Các hướng xử lý:

- **Chuyển session ra kho dùng chung:** lưu session ở Redis/database có khả năng chịu lỗi để mọi replica có thể xử lý request.
- **Giảm thời gian affinity:** đặt TTL phù hợp, cho phép phiên được phân phối lại khi backend lỗi hoặc khi rollout cần drain.
- **Dùng affinity theo khóa phù hợp:** tránh source IP khi nhiều người dùng dùng chung NAT; chọn user/tenant key nếu có lý do nghiệp vụ.
- **Cân bằng theo request hoặc mức bận:** dùng request-aware balancing, least requests hoặc thuật toán thích ứng khi nền tảng hỗ trợ.
- **Điều chỉnh trọng số:** phản ánh năng lực replica thực tế, nhưng phải theo dõi để tránh cấu hình tĩnh che giấu hotspot.
- **Tách workload:** route loại request nặng sang worker pool hoặc service chuyên biệt để không làm nghẽn API chung.
- **Giảm hot key:** phân mảnh dữ liệu, cache theo chiến lược phù hợp hoặc giới hạn tải trên tenant/key quá nóng.
- **Thêm replica hoặc tăng capacity:** chỉ sau khi xác định bottleneck có thể mở rộng theo chiều ngang và dependency phía sau còn đủ năng lực.
- **Slow start:** đưa replica mới vào nhận traffic theo tỷ lệ tăng dần để cache, connection pool và runtime ổn định.

Nếu session state vẫn nằm trong memory cục bộ, bỏ affinity có thể làm người dùng mất phiên hoặc gặp lỗi ngẫu nhiên. Cần di chuyển hoặc sao chép state trước khi thay đổi chính sách định tuyến. Nếu dùng session store dùng chung, cần kiểm tra độ trễ, tính sẵn sàng và khả năng chịu tải của store đó.

### 14. Xử lý scale-in, drain và phiên đang bám

Khi scale-in hoặc thay replica trong rollout, một số session có thể vẫn đang được ghim vào instance sắp dừng. Nếu backend bị xóa ngay, người dùng có thể mất session hoặc bị chuyển sang replica không có state.

Quy trình drain nên xem xét:

1. Đánh dấu replica không nhận session hoặc request mới.
2. Ngừng cấp cookie/affinity mới cho backend sắp dừng.
3. Chờ các request đang xử lý hoàn tất.
4. Cho session hiện tại hết hạn, chuyển sang session store chung hoặc cho phép rebind theo chính sách.
5. Thông báo client nếu cần tái xác thực hoặc khởi tạo lại session.
6. Xóa backend khỏi registry/load balancer sau khi propagation đủ thời gian.
7. Kết thúc instance và xác minh không còn traffic đến endpoint cũ.

Không phải hệ thống nào cũng cần chờ mọi session hết hạn; điều đó có thể giữ replica cũ quá lâu. Có thể dùng session store chung hoặc cơ chế rebind an toàn để drain nhanh hơn. Quyết định cần dựa trên mức độ chấp nhận mất phiên, thời gian sống session và yêu cầu trải nghiệm người dùng.

### 15. Ví dụ: canary 10% nhưng nhận 35% request

Giả sử một release dùng cookie affinity để gán 10% người dùng vào canary. Sau 20 phút, metric cho thấy canary nhận 35% request và CPU cao hơn stable. Không nên kết luận ngay load balancer phân phối sai.

Nhóm điều tra theo các bước:

1. Kiểm tra số user/session được gán: canary thực sự có khoảng 10% cohort hay không?
2. So sánh request/session: nhóm canary có một số phiên hoạt động cao hơn không?
3. So sánh request mix: canary có nhận nhiều thao tác ghi, báo cáo hoặc cache miss hơn không?
4. Kiểm tra connection reuse, HTTP/2 stream và affinity cookie để xác định request được ghim như thế nào.
5. So sánh latency, error rate, CPU time và queue depth theo replica.
6. Kiểm tra có retry hoặc request lặp do lỗi ở phiên bản mới không.
7. Đánh giá liệu canary cohort có đại diện cho tenant, region và loại người dùng của production hay không.

Nếu cohort size đúng nhưng workload khác, có thể cần cân bằng lại assignment theo tenant/segment hoặc chạy thử lâu hơn để thu thập mẫu đại diện. Nếu request count tăng do retry từ lỗi mới, cần dừng hoặc giảm canary và điều tra lỗi. Nếu chỉ một replica canary bị hotspot do session affinity, có thể điều chỉnh affinity hoặc thêm capacity sau khi bảo đảm state được chia sẻ an toàn.

Ví dụ này cho thấy tỷ lệ canary theo người dùng, tỷ lệ request và tỷ lệ tài nguyên là ba số đo khác nhau. Quyết định tăng traffic phải dựa trên cả chất lượng phiên bản và mức tải thực tế.

### 16. Bảo mật và quyền riêng tư khi đo theo session

Telemetry cần đủ chi tiết để phát hiện phân phối lệch nhưng không nên thu thập định danh cá nhân hoặc dữ liệu session nhạy cảm không cần thiết.

- Không ghi raw session ID, access token hoặc cookie xác thực vào log.
- Nếu cần nối các request cùng phiên, dùng định danh giả danh (pseudonymous) được tạo bằng hash có khóa hoặc cơ chế tương đương; giới hạn quyền truy cập và thời gian lưu.
- Không dùng email, số điện thoại hoặc user ID trực tiếp làm label metric có cardinality cao.
- Chỉ đưa tenant/cohort label vào metric khi số lượng giá trị được kiểm soát.
- Tách dữ liệu định tuyến khỏi credential xác thực; cookie affinity không nên chứa secret có thể dùng để đăng nhập.
- Dùng thuộc tính Secure, HttpOnly và SameSite phù hợp cho cookie trình duyệt.
- Hạn chế quyền xem telemetry chi tiết và tuân thủ chính sách lưu giữ dữ liệu.

Việc dùng label theo từng session có thể tạo cardinality rất lớn trong hệ thống metrics, làm tăng chi phí lưu trữ và ảnh hưởng hiệu năng truy vấn. Nên dùng metric tổng hợp theo replica, phiên bản, route hoặc cohort; dùng trace/log có sampling để điều tra từng phiên khi cần.

### 17. Quy trình điều tra một replica bị quá tải

Khi một backend có CPU hoặc latency cao hơn rõ rệt, hãy tiến hành theo thứ tự:

1. **Xác nhận chênh lệch:** so sánh request rate, active requests, CPU, memory, queue và latency giữa các replica cùng thời điểm.
2. **Kiểm tra topology:** xác nhận số replica, capacity, zone, weight và phiên bản có giống nhau không.
3. **Phân tích connection:** xem số connection, tuổi connection, HTTP/2 streams, keep-alive và pool upstream.
4. **Phân tích affinity:** xem số session được ghim, session age, user/tenant cohort và tỷ lệ affinity hit.
5. **So sánh request mix:** phân loại route, method, payload size, cache hit/miss và chi phí nghiệp vụ.
6. **Kiểm tra retry:** xác định request lặp, timeout và failover có khuếch đại tải không.
7. **Tìm hotspot dữ liệu:** kiểm tra key, tenant, partition, lock hoặc query tập trung.
8. **Chọn biện pháp:** thay thuật toán, điều chỉnh weight, giảm affinity, chia workload hoặc tăng capacity.
9. **Triển khai thay đổi có kiểm soát:** theo dõi metric theo replica và người dùng; chuẩn bị cách quay lại nếu chất lượng giảm.
10. **Xác minh sau thay đổi:** kiểm tra phân phối, latency, lỗi, tài nguyên và tính toàn vẹn session.

Không nên chỉ restart replica đang quá tải nếu nguyên nhân là session hotspot hoặc một tenant tạo tải lớn. Sau restart, affinity có thể đưa các session đó đến replica khác và chỉ chuyển hotspot sang nơi mới.

### 18. Những nhầm lẫn thường gặp

**Cho rằng round-robin bảo đảm tải bằng nhau.** Round-robin chủ yếu chia lượt chọn; kết nối dài, request nặng và affinity vẫn có thể làm workload lệch.

**Cho rằng ít connection nghĩa là ít tải.** Một connection multiplexed có thể chứa nhiều stream hoặc request đang hoạt động. Cần đo active request và tài nguyên.

**Cho rằng sticky session luôn cải thiện hiệu năng.** Affinity có thể tăng cache locality nhưng cũng gây hotspot, giảm khả năng phân phối lại và làm scale-in khó hơn.

**Cho rằng tỷ lệ canary theo session bằng tỷ lệ request.** Phiên có mức hoạt động khác nhau. Cần đo user/session share, request share và work share riêng.

**Cho rằng metric tổng service đại diện cho mọi người dùng.** Một replica hoặc cohort có thể gặp lỗi riêng trong khi số liệu tổng vẫn tốt. Cần phân rã theo backend, phiên bản và nhóm tải.

**Cho rằng tắt affinity là không có rủi ro.** Nếu session state nằm trong memory cục bộ, request chuyển replica có thể mất trạng thái. Cần chuyển state hoặc thiết kế rebind trước.

**Cho rằng tăng replica luôn xử lý được hotspot.** Nếu request nóng bị hash về cùng key hoặc session, thêm replica có thể không phân tán phần tải đó. Cần xử lý nguyên nhân định tuyến hoặc dữ liệu.

**Cho rằng latency trung bình đủ để đánh giá rollout.** Một nhóm request chậm hoặc lỗi có thể bị che khuất. Theo dõi percentile và phân phối theo route/backend/cohort.

### 19. Danh sách kiểm tra phân phối tải và session affinity

Trước và trong rollout, nhóm nên xác nhận:

- [ ] Đã xác định load balancer cân bằng theo connection, request, stream, session hay key.
- [ ] Có metric request, connection, active request, CPU, memory, queue và latency theo replica.
- [ ] Trọng số định tuyến phản ánh năng lực backend và được ghi nhận cùng topology.
- [ ] Đã đánh giá ảnh hưởng của keep-alive, HTTP/2/gRPC multiplexing và connection pool.
- [ ] Session affinity có lý do rõ ràng và khóa affinity ổn định, phù hợp.
- [ ] Session state có phương án phục hồi khi replica bị lỗi hoặc scale-in.
- [ ] Cookie affinity được bảo vệ và không làm lộ thông tin nội bộ.
- [ ] Source IP affinity không vô tình gom nhiều người dùng sau NAT vào một backend.
- [ ] Canary đo riêng user/session share, request share, work share và outcome share.
- [ ] Request mix, tenant/cohort và retry được kiểm tra khi so sánh stable với canary.
- [ ] Có quy trình drain phiên, request và connection trước khi xóa replica.
- [ ] Telemetry không ghi raw session ID, cookie xác thực hoặc dữ liệu cá nhân không cần thiết.
- [ ] Metric cardinality được kiểm soát; trace/log sampling hỗ trợ điều tra chi tiết.
- [ ] Thay đổi thuật toán, affinity hoặc weight được rollout có kiểm soát và có phương án quay lại.

### Kết luận

Phân phối request, kết nối và khối lượng công việc là ba khía cạnh khác nhau. Kết nối dài, multiplexing, request có chi phí khác nhau, session affinity và dữ liệu nóng đều có thể khiến tải tập trung vào một số replica. Sticky session có ích khi cần giữ trạng thái hoặc cache cục bộ, nhưng làm giảm tính linh hoạt của load balancing và có thể khiến tỷ lệ request khác xa tỷ lệ người dùng. Khi quan sát theo replica, phiên bản, route và cohort; đo riêng user share, request share, work share và outcome; đồng thời thiết kế drain và session recovery, nhóm có thể đánh giá rollout chính xác hơn và xử lý hotspot mà không làm mất trạng thái người dùng.
