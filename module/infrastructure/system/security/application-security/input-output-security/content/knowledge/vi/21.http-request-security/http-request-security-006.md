# Timeout header, body và idle connection

Máy chủ HTTP không nên chờ vô hạn để một client gửi request. Một client có thể mở kết nối rồi gửi header rất chậm, gửi body từng phần với tốc độ thấp hoặc giữ một kết nối keep-alive không hoạt động trong thời gian dài. Những kết nối như vậy chiếm socket, bộ nhớ, file descriptor, worker, connection pool và các tài nguyên trung gian. Khi số lượng tăng lên, request hợp lệ khác có thể bị chậm hoặc không được phục vụ.

Ba timeout cần được thiết kế riêng là **header-read timeout**, **body-read timeout** và **idle connection timeout**. Header-read timeout giới hạn thời gian nhận đầy đủ request headers. Body-read timeout giới hạn thời gian nhận request body. Idle connection timeout giới hạn thời gian một kết nối được giữ mở khi không có request hoặc hoạt động cần thiết. Chúng có điểm bắt đầu, điều kiện kết thúc và tác động khác nhau; một giá trị timeout duy nhất thường không bảo vệ được cả ba trường hợp.

Bài học này giải thích cách phân biệt ba loại timeout, chọn deadline và inactivity limit, phối hợp cấu hình giữa client, reverse proxy và application server, phòng chống slow-client denial of service, xử lý request bị timeout và kiểm thử hành vi trong môi trường có kiểm soát.

## 1. Ba loại timeout giải quyết ba giai đoạn khác nhau

Một request HTTP thường trải qua các giai đoạn:

~~~text
Client mở kết nối
       |
       v
TLS handshake (nếu có)
       |
       v
Đọc request line và headers
       |
       v
Đọc request body (nếu có)
       |
       v
Xử lý request và gọi upstream
       |
       v
Gửi response
       |
       v
Giữ keep-alive hoặc đóng kết nối
~~~

Ba timeout trong bài học tập trung vào lúc server nhận request và lúc kết nối chờ:

| Timeout | Khoảng thời gian được giới hạn | Tình huống cần ngăn chặn |
|---|---|---|
| Header-read timeout | Từ khi bắt đầu nhận request đến khi đọc xong headers | Client giữ kết nối và gửi header từng byte rất chậm |
| Body-read timeout | Trong lúc nhận request body | Client gửi upload hoặc body với tốc độ quá thấp hoặc không hoàn tất |
| Idle connection timeout | Khoảng thời gian kết nối keep-alive không có request/hoạt động | Client giữ nhiều kết nối nhàn rỗi chiếm socket và bộ nhớ |

Các timeout khác cũng có thể cần trong hệ thống, ví dụ TLS handshake timeout, upstream response timeout, application processing deadline và response write timeout. Chúng bảo vệ các giai đoạn khác nhau. Không nên dùng tên chung như request timeout nếu cấu hình thực tế chỉ giới hạn một giai đoạn.

## 2. Header-read timeout

Header-read timeout giới hạn thời gian server chờ nhận đầy đủ request line và headers. Nó bắt đầu khi server bắt đầu xử lý request trên kết nối và kết thúc khi header section hoàn chỉnh, thường được nhận biết khi có dòng trống kết thúc headers.

Nếu không có giới hạn này, client có thể mở nhiều kết nối và gửi header rất chậm. Mỗi kết nối có thể chiếm socket, cấu trúc parser, bộ nhớ và đôi khi một worker hoặc slot xử lý. Kiểu hành vi này thường được gọi là slow headers hoặc Slowloris-style resource exhaustion.

Header-read timeout nên được thiết kế theo kích thước header hợp lệ, độ trễ mạng, TLS/proxy topology và năng lực server. Nó cần đủ thời gian cho client bình thường qua mạng chậm, nhưng không cho phép một kết nối chiếm tài nguyên vô thời hạn.

Các kiểm soát bổ sung:

- Giới hạn tổng kích thước request headers.
- Giới hạn số lượng header fields.
- Giới hạn kích thước từng field nếu nền tảng hỗ trợ.
- Từ chối header framing mơ hồ hoặc không hợp lệ.
- Giới hạn số kết nối đồng thời từ một nguồn theo chính sách phù hợp.
- Dùng rate limit hoặc connection admission control tại edge.
- Theo dõi số kết nối đang ở trạng thái đọc headers.

Timeout không thay thế giới hạn kích thước. Một client có thể gửi header rất lớn thật nhanh; khi đó size limit mới là kiểm soát trực tiếp. Ngược lại, header nhỏ nhưng gửi cực chậm cần timeout.

### Deadline tuyệt đối và inactivity timeout

Có hai cách triển khai thường gặp:

- **Absolute header deadline:** tính tổng thời gian từ khi bắt đầu đọc headers đến khi hoàn tất. Mỗi byte mới không làm gia hạn deadline.
- **Header inactivity timeout:** giới hạn khoảng thời gian không nhận được byte mới. Một byte đến trước khi hết thời gian có thể reset bộ đếm.

Inactivity timeout đơn lẻ có thể bị lạm dụng nếu client gửi từng byte ngay trước khi hết hạn. Một deadline tổng thể hoặc minimum data rate có thể giảm rủi ro đó. Cần đọc tài liệu server/proxy để biết timeout là deadline tổng hay timeout không hoạt động; tên cấu hình ở các nền tảng không nhất thiết giống nhau.

## 3. Body-read timeout

Sau khi headers hoàn tất, server có thể phải nhận body của POST, PUT, PATCH hoặc request khác có nội dung. Body-read timeout giới hạn thời gian nhận dữ liệu này.

Body có thể là:

- JSON hoặc form data.
- Multipart upload.
- Nội dung tệp.
- Dữ liệu streaming.
- Một body lớn hợp lệ của API hoặc dịch vụ tích hợp.

Một client có thể khai báo body rồi gửi từng phần rất chậm, hoặc dừng giữa chừng. Nếu server giữ request context, buffer, file tạm, worker hoặc stream state trong khi chờ, nhiều request như vậy có thể làm cạn tài nguyên.

Body-read timeout cần phối hợp với:

- Giới hạn tổng kích thước body.
- Giới hạn kích thước file và từng multipart part.
- Giới hạn số part và độ sâu cấu trúc nếu parser hỗ trợ.
- Minimum upload rate trong một cửa sổ đo phù hợp.
- Tổng thời gian nhận body.
- Giới hạn dung lượng lưu trữ tạm và quota theo người dùng/tenant.
- Cơ chế hủy stream và xóa file tạm khi request bị hủy.

### Deadline tổng và tốc độ tối thiểu

Một inactivity timeout chỉ yêu cầu có byte mới trong mỗi khoảng thời gian. Client vẫn có thể kéo dài upload bằng cách gửi dữ liệu nhỏ định kỳ. Một absolute deadline giới hạn tổng thời gian body được phép nhận. Minimum data rate yêu cầu tốc độ trung bình hoặc tốc độ trong một cửa sổ đo không thấp hơn ngưỡng.

Ví dụ chính sách minh họa:

~~~text
Body size limit:       theo loại endpoint
Absolute body deadline: theo size budget và loại kết nối
Inactivity limit:      giới hạn khoảng im lặng giữa các chunk
Minimum upload rate:   áp dụng cho endpoint upload phù hợp
Temporary storage:     quota và cleanup bắt buộc
~~~

Không có một giá trị body timeout phù hợp cho mọi endpoint. Endpoint nhận JSON vài KB có thể cần thời gian ngắn hơn nhiều so với endpoint upload tệp lớn qua mạng di động. Nên phân nhóm endpoint theo hợp đồng dữ liệu và kích thước tối đa.

### Tính timeout từ giới hạn dữ liệu

Có thể ước tính deadline tối thiểu dựa trên kích thước tối đa và tốc độ thấp nhất mà sản phẩm chấp nhận:

\[
T_{\text{body}} \geq \frac{S_{\text{max}}}{R_{\text{min}}} + T_{\text{overhead}}
\]

Trong đó:

- Smax là kích thước body tối đa được phép.
- Rmin là tốc độ nhận thấp nhất được chấp nhận.
- Toverhead là phần dự phòng cho độ trễ, TLS/proxy buffering và biến động mạng.

Đây chỉ là mô hình khởi đầu. Cần kiểm tra bằng dữ liệu vận hành và tránh để timeout dài đến mức một client có thể giữ tài nguyên quá lâu. Với streaming, có thể dùng deadline theo từng chunk hoặc inactivity window kết hợp tổng thời gian tối đa.

## 4. Idle connection timeout

HTTP/1.1 thường cho phép tái sử dụng kết nối qua persistent connection/keep-alive. Sau khi response hoàn tất, server có thể giữ socket mở để client gửi request tiếp theo. Trong khoảng không có request đang xử lý, kết nối ở trạng thái idle.

Idle connection timeout giới hạn thời gian server giữ một kết nối như vậy. Khi hết thời gian, server đóng kết nối hoặc bắt đầu quá trình đóng phù hợp với giao thức. Mục tiêu là thu hồi socket, file descriptor và trạng thái kết nối không còn cần thiết.

Idle timeout không giống header-read timeout. Khi client bắt đầu gửi request mới trên một kết nối keep-alive, server chuyển sang giai đoạn đọc request; lúc đó header-read timeout mới có vai trò.

### Khác biệt theo HTTP version

Trong HTTP/1.1, nhiều request tuần tự có thể dùng lại cùng một connection; idle keep-alive thường được hiểu là thời gian chờ request kế tiếp sau khi response trước đã hoàn tất. Với HTTP/2, một connection có thể multiplex nhiều stream. Cần phân biệt connection không có stream hoạt động với một stream đang chờ thêm dữ liệu: timeout của một stream không nên vô tình đóng toàn bộ connection đang phục vụ stream khác. HTTP/3 chạy trên QUIC và có transport idle timeout riêng; cấu hình HTTP server, proxy và QUIC transport có thể là các lớp khác nhau.

Vì vậy, xác định timeout áp dụng cho connection hay stream, và kiểm tra hành vi khi một stream bị chậm trong khi stream khác vẫn hoạt động. Keep-alive probe hoặc PING dùng để kiểm tra peer còn phản hồi không; chúng không thay thế header/body read timeout hoặc deadline nghiệp vụ.

Các yếu tố cần cân nhắc:

- Tần suất request tiếp theo từ client.
- Chi phí tạo kết nối mới và TLS handshake.
- Số kết nối nhàn rỗi trung bình và tối đa.
- Giới hạn connection pool ở client, proxy và server.
- Timeout của load balancer, firewall, NAT và reverse proxy.
- Khả năng client xử lý kết nối bị server đóng khi đang định tái sử dụng.

Nếu idle timeout quá ngắn, client có thể thường xuyên gặp connection reset hoặc phải tạo kết nối mới, làm tăng latency và chi phí handshake. Nếu quá dài, nhiều kết nối nhàn rỗi có thể chiếm tài nguyên. Chọn giá trị theo lưu lượng thực tế và giới hạn hạ tầng.

### Keep-alive timeout và connection pool

Client thường duy trì pool kết nối để tái sử dụng. Nếu client cho rằng kết nối vẫn còn sống sau khi proxy đã đóng, request kế tiếp có thể gặp lỗi khi ghi hoặc đọc. Vì vậy, các tầng cần phối hợp:

- Client idle pool timeout nên phù hợp với server/proxy idle timeout.
- Proxy không nên giữ kết nối tới upstream lâu hơn khả năng server hỗ trợ.
- Server cần đóng kết nối idle một cách có trật tự và báo hiệu theo giao thức.
- Client cần có retry policy an toàn cho request có thể retry; không retry mù các thao tác không idempotent.

Một quy tắc vận hành thường dùng là client ngừng giữ kết nối idle trước hoặc không muộn hơn tầng trung gian có timeout ngắn nhất, với khoảng đệm phù hợp. Cần xác nhận bằng cấu hình và telemetry thay vì giả định.

## 5. Phân biệt timeout, size limit và rate limit

Các kiểm soát này bổ sung cho nhau:

| Kiểm soát | Giới hạn | Ví dụ lỗi được ngăn |
|---|---|---|
| Header-read timeout | Thời gian nhận headers | Header gửi nhỏ giọt quá lâu |
| Header size/count limit | Dung lượng và số lượng headers | Header quá lớn hoặc quá nhiều field |
| Body-read timeout | Thời gian nhận body | Upload kéo dài hoặc bị dừng |
| Body size limit | Tổng dung lượng body | Upload quá lớn |
| Minimum data rate | Tốc độ truyền trong khoảng đo | Client gửi dữ liệu quá chậm |
| Idle connection timeout | Thời gian kết nối nhàn rỗi | Socket keep-alive bị giữ quá lâu |
| Connection limit | Số kết nối đồng thời | Một nguồn chiếm nhiều slot |
| Request rate limit | Số request trong khoảng thời gian | Lưu lượng request quá dày |

Không thay body size limit bằng body timeout. Một body lớn có thể được gửi nhanh nhưng vẫn vượt chính sách. Không thay timeout bằng rate limit; client gửi một request mỗi giờ vẫn có thể giữ một socket mở liên tục. Cần phối hợp các lớp bảo vệ.

## 6. Đặt timeout ở edge, reverse proxy và application server

Trong triển khai thực tế, request thường đi qua nhiều tầng:

~~~text
Client
  |
  v
CDN / WAF / Load balancer
  |
  v
Reverse proxy / API gateway
  |
  v
Application server
  |
  v
Service / database / object storage
~~~

Mỗi tầng có thể có timeout và buffering riêng. Nếu chỉ cấu hình application server, một client chậm có thể giữ kết nối ở reverse proxy trước khi request tới ứng dụng. Nếu proxy buffer toàn bộ body, ứng dụng có thể không nhìn thấy tốc độ upload thực tế; proxy phải tự áp dụng timeout và size limit phù hợp.

Lập bảng cấu hình cho từng hop:

| Tầng | Header read | Body read | Idle connection | Kiểm soát bổ sung |
|---|---|---|---|---|
| Edge/WAF | Giới hạn thời gian nhận headers | Giới hạn thời gian upload | Timeout client connection | Header/body size, connection/rate limits |
| Reverse proxy | Timeout client header | Timeout client body | Client keep-alive và upstream idle | Buffering, temp storage, max body |
| Application server | Timeout parser/request headers | Request body deadline | Server keep-alive | Worker/connection caps, cancellation |
| Upstream service | Thường không đọc client headers trực tiếp | Theo giao thức nội bộ | Pool idle timeout | Processing deadline, queue limits |

Cần xác định timeout nào áp dụng cho kết nối client-facing và timeout nào áp dụng cho upstream connection. Tên như read_timeout, request_timeout hoặc keepalive_timeout có thể mang ý nghĩa khác nhau ở mỗi sản phẩm.

### Tránh timeout không nhất quán

Nếu edge đóng kết nối sau 20 giây nhưng ứng dụng tiếp tục giữ request trong 90 giây, ứng dụng có thể tiếp tục tiêu tốn tài nguyên cho client đã rời đi. Ngược lại, nếu application server đóng trước proxy quá nhiều, proxy có thể báo lỗi upstream và retry không cần thiết.

Thiết kế theo ngân sách thời gian:

1. Xác định thời gian tối đa client được phép dùng cho từng giai đoạn.
2. Đặt giới hạn ở edge để loại kết nối chậm trước khi chiếm tài nguyên sâu hơn.
3. Đặt giới hạn tương ứng ở proxy và application server.
4. Propagate cancellation/deadline tới handler và downstream operation.
5. Giữ khoảng đệm hợp lý để tầng ngoài có thể trả lỗi có kiểm soát.
6. Đo thời gian thực tế ở từng hop để phát hiện mismatch.

Không sao chép một con số timeout cho mọi tầng mà không xét buffering, network hop và cách mỗi tầng đo thời gian.

## 7. Slow-client denial of service và quản lý tài nguyên

Slow-client attack khai thác việc server phải duy trì trạng thái trong khi chờ dữ liệu. Một số kiểu thường gặp:

- Gửi request headers từng phần với khoảng nghỉ dài.
- Khai báo body lớn rồi gửi chậm.
- Gửi body multipart có nhiều part hoặc cấu trúc phức tạp.
- Mở nhiều keep-alive connection rồi để idle.
- Tạo nhiều request đang đọc body để giữ buffer hoặc file tạm.
- Gửi request tới endpoint có xử lý streaming nhưng không hoàn tất.

Timeout giúp giới hạn thời gian, nhưng hiệu quả phụ thuộc cách server cấp phát tài nguyên. Nếu server cấp worker thread riêng ngay khi kết nối mở, nhiều kết nối chậm vẫn có thể làm cạn thread trước khi timeout. Kiến trúc non-blocking giảm một số chi phí nhưng vẫn tiêu thụ socket, memory, buffers và connection slots.

Các biện pháp bổ sung:

- Dùng event-driven/non-blocking I/O khi phù hợp.
- Giới hạn số kết nối và request đang đọc đồng thời.
- Giới hạn bộ nhớ buffer và chuyển upload lớn sang streaming.
- Dùng backpressure để downstream chậm không làm buffer tăng vô hạn.
- Giới hạn dung lượng và thời gian lưu file tạm.
- Hủy request context và giải phóng tài nguyên khi client disconnect.
- Áp dụng rate/connection limit theo IP, account hoặc tenant với cách xử lý NAT/shared network phù hợp.
- Theo dõi phân bố thời gian đọc header/body và số kết nối idle.

Timeout không phải lý do để từ chối mọi client mạng chậm. Cần cân bằng bảo vệ tài nguyên với accessibility và đặc điểm mạng của người dùng. Đo phân bố thực tế trước khi chọn ngưỡng và cung cấp chính sách khác nhau cho endpoint upload nếu cần.

## 8. Xử lý request bị timeout

Khi timeout xảy ra, server cần kết thúc request theo cách nhất quán:

1. Ngừng đọc thêm dữ liệu từ request.
2. Đánh dấu request context là canceled hoặc timed out.
3. Hủy công việc downstream nếu nó không còn cần thiết.
4. Đóng hoặc drain connection theo quy tắc giao thức và server.
5. Giải phóng buffer, stream, file tạm và semaphore/worker slot.
6. Ghi telemetry với loại timeout và giai đoạn.
7. Tránh tiếp tục xử lý một body không hoàn chỉnh như thể nó hợp lệ.

Nếu headers chưa hoàn tất, server thường chưa thể tin cậy request để xử lý như một HTTP message đầy đủ. Server có thể đóng kết nối hoặc gửi phản hồi lỗi nếu giao thức và trạng thái cho phép.

Nếu body bị timeout sau khi headers đã nhận, server có thể trả 408 Request Timeout nếu còn có thể ghi response. Một số proxy hoặc server sẽ đóng kết nối mà không gửi response, tùy thời điểm và giao thức. Không giả định client luôn nhận được một status code cụ thể khi kết nối bị timeout.

### Phân biệt status code

| Status | Ý nghĩa thường gặp | Khi nào phù hợp |
|---|---|---|
| 408 Request Timeout | Server không nhận được request đầy đủ trong thời gian chờ | Request headers/body không hoàn tất kịp thời, nếu còn có thể trả response |
| 413 Content Too Large | Nội dung request vượt giới hạn | Body hoặc phần dữ liệu vượt size limit |
| 429 Too Many Requests | Client gửi quá nhiều request theo rate policy | Rate limit hoặc quota bị vượt |
| 400 Bad Request | Request không hợp lệ | Cú pháp hoặc framing sai, không phải timeout thuần túy |
| 504 Gateway Timeout | Gateway không nhận được phản hồi upstream kịp thời | Upstream xử lý quá lâu, khác với client gửi request chậm |

408 và 504 không thể dùng thay nhau. 408 liên quan việc server chờ client gửi request hoàn chỉnh; 504 liên quan gateway chờ upstream. 413 là giới hạn kích thước, không phải thời gian.

## 9. Cancellation và timeout propagation

Khi request bị timeout hoặc client disconnect, công việc ứng dụng có thể vẫn đang chạy. Nếu handler tiếp tục gọi database, object storage hoặc service khác, tài nguyên vẫn bị tiêu thụ dù response không còn người nhận.

Ứng dụng nên truyền request cancellation token hoặc deadline qua các lớp:

~~~text
Client read timeout / disconnect
          |
          v
Proxy detects closed request
          |
          v
Application request context canceled
          |
          +----> Cancel database query
          |
          +----> Abort object storage upload
          |
          +----> Stop background stream
          |
          v
Release buffers, temp files and permits
~~~

Pseudocode:

~~~javascript
async function handleUpload(request, response) {
  const controller = new AbortController();

  request.on("aborted", () => controller.abort());
  response.on("close", () => {
    if (!response.writableEnded) controller.abort();
  });

  try {
    await storeUpload(request, {
      signal: controller.signal
    });

    response.status(201).json({ accepted: true });
  } catch (error) {
    if (controller.signal.aborted) {
      cleanupTemporaryUpload();
      return;
    }
    throw error;
  }
}
~~~

Ví dụ chỉ minh họa mô hình cancellation; sự kiện và API chính xác phụ thuộc framework. Cần bảo đảm cleanup idempotent vì nhiều đường lỗi có thể cùng yêu cầu cleanup.

Không chuyển mọi request timeout thành background job tiếp tục chạy vô hạn. Nếu nghiệp vụ cần xử lý bất đồng bộ, hãy xác nhận request, lưu job có kiểm soát và trả job identifier theo hợp đồng riêng. Đừng giữ connection HTTP mở chỉ để chờ một tác vụ dài không cần streaming.

## 10. Deadline theo ngân sách và phân tầng timeout

Một request có thể tiêu tốn thời gian ở nhiều giai đoạn: nhận headers, nhận body, chờ queue, chạy nghiệp vụ, gọi upstream và gửi response. Nếu mỗi tầng có timeout dài độc lập, tổng thời gian có thể vượt xa ngân sách mà client hoặc hệ thống mong đợi.

Phân biệt:

- **Connection/read timeout:** giới hạn chờ dữ liệu ở socket.
- **Request deadline:** thời điểm cuối cùng request phải hoàn tất.
- **Application processing timeout:** giới hạn phần xử lý nghiệp vụ.
- **Upstream timeout:** giới hạn chờ service phụ thuộc.
- **Response write timeout:** giới hạn thời gian ghi response cho client chậm.

Có thể đặt một deadline request tổng thể rồi chia ngân sách cho các giai đoạn. Ví dụ minh họa, không phải giá trị mặc định:

~~~text
Request budget: 30 s
  Header receive:      3 s maximum
  Body receive:       10 s maximum (endpoint JSON nhỏ)
  Queue + application:12 s remaining budget
  Response reserve:    5 s
~~~

Trong thực tế, body timeout có thể phụ thuộc kích thước upload; các phần trên không nhất thiết cộng cứng nếu một số giai đoạn chạy song song hoặc proxy buffering làm thay đổi cách đo. Quan trọng là downstream không được nhận deadline mới dài hơn deadline còn lại của request.

Khi gọi service khác, truyền thời gian còn lại thay vì reset timeout về một giá trị đầy đủ. Điều này tránh chuỗi service kéo dài vô hạn khi mỗi hop tự bắt đầu một timeout mới.

## 11. Cấu hình timeout theo loại endpoint

Các endpoint có đặc tính khác nhau. Nên nhóm theo hợp đồng thay vì áp một cấu hình chung:

| Loại endpoint | Đặc điểm | Chính sách nên cân nhắc |
|---|---|---|
| JSON API nhỏ | Body nhỏ, request ngắn | Header/body deadline tương đối ngắn, body size nhỏ |
| Form submit | Body nhỏ hoặc vừa | Giới hạn kích thước và timeout nhận body |
| File upload | Body lớn, có thể qua mạng di động | Size quota, minimum rate theo cửa sổ, deadline theo dung lượng, streaming |
| Streaming request | Kết nối có hoạt động kéo dài | Idle timeout theo heartbeat/chunk và deadline nghiệp vụ riêng |
| WebSocket upgrade | Kết nối sống lâu sau handshake | Chính sách idle/heartbeat riêng cho giao thức nâng cấp |
| Internal service | Mạng nội bộ và payload có kiểm soát | Deadline ngắn, giới hạn connection pool và retry |
| Webhook | Request từ hệ thống bên ngoài | Header/body limit, timeout hữu hạn và xác thực trước xử lý |

WebSocket hoặc streaming sau khi upgrade không nên bị đánh đồng với một HTTP request body thông thường. Sau upgrade, giao thức và lifecycle có thể khác; cần timeout và heartbeat phù hợp với kết nối dài hạn.

Với upload lớn, cân nhắc upload trực tiếp tới object storage bằng URL có thời hạn hoặc giao thức multipart/resumable. Application server khi đó có thể tránh giữ toàn bộ body hoặc worker trong suốt quá trình truyền, nhưng vẫn phải giới hạn thời gian, kích thước, quyền truy cập và tính toàn vẹn của upload.

## 12. Kiểm thử timeout

Kiểm thử phải xác minh server thực sự đóng hoặc kết thúc request đúng cách, đồng thời giải phóng tài nguyên. Không chỉ đo client nhận lỗi sau một khoảng thời gian.

### Header-read test

Dùng client test có thể gửi request headers theo từng phần với khoảng nghỉ có kiểm soát:

- Gửi request line và một phần header.
- Tạm dừng lâu hơn header deadline.
- Xác nhận server/proxy đóng hoặc trả lỗi theo chính sách.
- Kiểm tra kết nối không tiếp tục chiếm slot sau timeout.
- Lặp lại với header hợp lệ được gửi trong deadline để xác nhận không chặn nhầm client bình thường.

### Body-read test

- Gửi headers hợp lệ với Content-Length hoặc framing hợp lệ.
- Gửi body từng chunk với tốc độ nằm dưới ngưỡng được chấp nhận.
- Kiểm tra inactivity timeout, absolute deadline hoặc minimum rate hoạt động đúng.
- Thử body hoàn tất ngay trước deadline.
- Thử body vượt size limit nhưng gửi nhanh để xác nhận size limit độc lập với timeout.
- Kiểm tra file tạm, buffer và request context được cleanup.

### Idle connection test

- Hoàn tất một request trên keep-alive connection.
- Để kết nối không hoạt động lâu hơn idle timeout.
- Xác nhận server đóng kết nối theo hành vi dự kiến.
- Tạo request mới sau khi kết nối đã đóng và xác nhận client tạo kết nối mới.
- Kiểm tra connection pool không tái sử dụng socket đã hết hạn.
- Thử tải nhiều kết nối idle để đo số socket và file descriptor được thu hồi.

### Test phối hợp nhiều tầng

Chạy test qua đúng đường đi client → edge → proxy → application. Kiểm tra:

- Tầng nào timeout trước.
- Status/connection behavior mà client quan sát được.
- Request có tiếp tục chạy ở upstream sau khi client disconnect không.
- Proxy có giữ body trong temporary storage sau timeout không.
- Telemetry phân loại đúng header, body, idle hay upstream timeout.
- Retry có tạo duplicate side effect hay không.

Dùng môi trường staging hoặc test harness riêng, payload nhỏ và số kết nối giới hạn. Không thực hiện slow-client load test trên production hoặc hệ thống không được phép kiểm thử.

## 13. Đo lường và vận hành

Timeout chỉ hữu ích khi có thể quan sát. Nên thu thập metric theo từng giai đoạn:

| Metric | Ý nghĩa |
|---|---|
| Header read duration | Thời gian nhận đầy đủ headers |
| Body read duration | Thời gian nhận body |
| Body bytes received | Dung lượng đã nhận trước khi kết thúc |
| Header/body timeout count | Số request bị timeout theo giai đoạn |
| Idle connection count | Số kết nối đang chờ request tiếp theo |
| Connection close reason | Lý do đóng kết nối |
| Active request read slots | Số request đang đọc headers/body |
| Temporary upload bytes | Dung lượng file tạm đang chiếm |
| Client disconnect cancellation count | Số công việc downstream được hủy |
| Timeout by route/tenant | Endpoint hoặc tenant có timeout bất thường |

Log nên có request ID, route template, loại timeout, elapsed time, bytes received và hop phát sinh lỗi. Tránh log toàn bộ header hoặc body vì có thể chứa token, cookie, dữ liệu cá nhân và nội dung nhạy cảm. Không dùng IP hoặc user ID làm metric label không giới hạn cardinality.

Theo dõi phân vị p50/p95/p99, tỷ lệ timeout và số kết nối đang giữ. Nếu tăng timeout để giảm lỗi mạng chậm, phải xem đồng thời số socket, worker, buffer và file tạm để tránh đổi lỗi timeout thành cạn tài nguyên.

## 14. Lỗi cấu hình thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ đặt một request timeout chung | Có thể bỏ sót giai đoạn đọc headers hoặc idle keep-alive | Cấu hình riêng từng giai đoạn |
| Dùng inactivity timeout mà không có tổng deadline/rate policy | Client nhỏ giọt vẫn giữ kết nối lâu | Kết hợp deadline tổng hoặc minimum data rate |
| Chỉ đặt timeout, không đặt body size limit | Body quá lớn nhưng gửi nhanh vẫn chiếm storage | Giới hạn kích thước và số part |
| Timeout proxy dài hơn application quá nhiều | Proxy chờ upstream đã đóng và trả lỗi khó hiểu | Đồng bộ timeout và ngân sách giữa các tầng |
| Application tiếp tục xử lý sau client disconnect | Tốn DB, CPU, storage và worker vô ích | Propagate cancellation và cleanup |
| Idle timeout quá ngắn | Tăng handshake, retry và latency | Đo connection reuse và phối hợp pool timeout |
| Idle timeout quá dài | Socket và file descriptor bị giữ lâu | Đặt giới hạn theo capacity và traffic |
| Retry mọi request sau timeout | Có thể thực hiện side effect trùng lặp | Chỉ retry khi an toàn/idempotent hoặc có idempotency key |
| Trả 504 cho mọi timeout | Client hiểu sai lỗi ở giai đoạn nhận request | Phân biệt 408, 413, 429, 504 và đóng kết nối |
| Không kiểm thử qua reverse proxy | Hành vi production khác test application server | Test end-to-end qua đầy đủ các hop |

## 15. Checklist triển khai

- [ ] Có header-read timeout riêng và hiểu rõ đó là deadline tổng hay inactivity timeout.
- [ ] Có body-read timeout riêng cho request body.
- [ ] Có idle keep-alive timeout riêng cho kết nối không hoạt động.
- [ ] Có giới hạn kích thước tổng headers, số lượng fields và body.
- [ ] Upload lớn có quota, streaming/backpressure và cleanup file tạm.
- [ ] Cân nhắc minimum data rate hoặc tổng deadline để chống gửi nhỏ giọt.
- [ ] Timeout được cấu hình ở edge, reverse proxy và application server.
- [ ] Timeout client, proxy, upstream và connection pool được phối hợp.
- [ ] Request deadline được truyền xuống service phụ thuộc theo thời gian còn lại.
- [ ] Client disconnect/timeout kích hoạt cancellation và giải phóng tài nguyên.
- [ ] 408, 413, 429 và 504 được dùng đúng ngữ cảnh; không giả định luôn gửi được response khi socket đã đóng.
- [ ] Retry chỉ áp dụng cho thao tác an toàn hoặc có idempotency control.
- [ ] Có test header chậm, body chậm, body quá lớn và idle keep-alive.
- [ ] Có test end-to-end qua proxy/load balancer trong môi trường cô lập.
- [ ] Metric và log phân biệt timeout theo giai đoạn mà không ghi dữ liệu nhạy cảm.

Header-read timeout bảo vệ giai đoạn nhận request headers; body-read timeout bảo vệ giai đoạn nhận nội dung; idle connection timeout thu hồi kết nối keep-alive không hoạt động. Cần kết hợp chúng với size limit, connection/rate limit, deadline tổng và cancellation. Cấu hình nhất quán qua edge, proxy và application server, rồi kiểm thử bằng client chậm có kiểm soát để xác nhận hệ thống vừa bảo vệ tài nguyên vừa tiếp tục phục vụ người dùng có mạng chậm hợp lệ.
