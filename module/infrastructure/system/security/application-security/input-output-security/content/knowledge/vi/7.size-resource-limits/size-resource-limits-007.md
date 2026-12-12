# Đo tác động khi reject input quá lớn

Từ chối input vượt giới hạn là một kiểm soát quan trọng để bảo vệ CPU, bộ nhớ, băng thông, hàng đợi xử lý, hệ thống tệp và dịch vụ phía sau. Tuy nhiên, việc trả về lỗi 413 không tự chứng minh ứng dụng đã được bảo vệ hiệu quả. Server có thể đã đọc và lưu toàn bộ body vào RAM, giải nén dữ liệu, ghi tệp tạm hoặc giữ worker trong thời gian dài trước khi phát hiện request quá lớn.

Để đánh giá kiểm soát này, cần đo cả **kết quả từ chối** và **chi phí đã phát sinh trước khi từ chối**. Bài học trình bày cách đặt điểm đo, chọn chỉ số, phân tích tác động đến tài nguyên và người dùng, kiểm thử ngưỡng, cũng như dùng dữ liệu đo để cải thiện vị trí và cách thực hiện việc reject.

## 1. Mục tiêu của phép đo

Một chính sách giới hạn kích thước cần trả lời được bốn câu hỏi:

1. Request nào bị từ chối, vì giới hạn nào và ở lớp nào?
2. Hệ thống đã tiêu thụ bao nhiêu tài nguyên trước khi đưa ra quyết định?
3. Việc reject có bảo vệ được dịch vụ trong điều kiện tải bình thường và tải tấn công hay không?
4. Có bao nhiêu request hợp lệ bị ảnh hưởng bởi ngưỡng hoặc cách triển khai?

Chỉ đếm số phản hồi 413 là chưa đủ. Hai request đều bị từ chối có thể tạo ra chi phí rất khác nhau:

- Request A khai báo Content-Length vượt ngưỡng và bị proxy từ chối ngay khi đọc header. Ứng dụng không cần cấp phát bộ nhớ cho body.
- Request B gửi body theo streaming hoặc khai báo kích thước nhỏ hơn thực tế. Ứng dụng đã đọc nhiều megabyte, giữ một worker và có thể ghi dữ liệu tạm trước khi bộ đếm phát hiện vượt giới hạn.

Cả hai đều là rejection, nhưng mức tiêu thụ băng thông, CPU, bộ nhớ và thời gian xử lý khác nhau. Phép đo phải thể hiện được sự khác biệt đó.

## 2. Xác định giới hạn và điểm từ chối

Trước khi đo, cần lập danh sách các loại input và giới hạn áp dụng. Không phải mọi giới hạn đều là giới hạn body tổng.

| Đầu vào | Giới hạn có thể cần | Ví dụ tác động nếu thiếu giới hạn |
|---|---|---|
| HTTP headers | Tổng kích thước header, kích thước từng header, số lượng header | Tốn bộ nhớ parser, tăng thời gian xử lý hoặc làm cạn kết nối |
| Query và path | Độ dài URL, số lượng query parameter, độ dài từng giá trị | Parser tốn CPU, log phình to, cache key bất thường |
| JSON/XML body | Kích thước body, độ sâu lồng nhau, số phần tử, độ dài chuỗi | Cấp phát bộ nhớ lớn, parse tốn CPU, cấu trúc lồng sâu gây quá tải |
| Multipart/form | Tổng body, số phần, kích thước từng field và file | Nhiều field nhỏ, file lớn hoặc metadata gây tốn tài nguyên |
| File upload | Kích thước file, tổng kích thước một lần upload, số file, loại nội dung | Tốn disk, bộ nhớ, CPU quét và thời gian xử lý |
| Nội dung nén | Kích thước sau giải nén, tỷ lệ nén, thời gian giải nén | Một body nhỏ có thể mở rộng thành dữ liệu rất lớn |
| Batch/API collection | Số bản ghi, tổng kích thước, số thao tác trong một request | Tạo tải lớn cho database hoặc dịch vụ downstream |

Ngưỡng cần dựa trên hợp đồng sản phẩm và ngân sách tài nguyên của dịch vụ. Ví dụ, API tìm kiếm có thể chỉ cần body nhỏ, trong khi endpoint upload tài liệu có thể cho phép file lớn hơn nhưng phải có giới hạn riêng cho số file, tổng kích thước, thời gian nhận và nội dung sau giải nén.

Cũng cần xác định nơi nào thực hiện kiểm tra:

- CDN hoặc gateway có thể chặn request trước khi vào mạng ứng dụng.
- Reverse proxy có thể giới hạn header, body và thời gian nhận.
- HTTP server hoặc framework có thể giới hạn body khi đọc stream.
- Parser JSON, multipart hoặc file processor có thể áp dụng giới hạn riêng cho cấu trúc đã parse.
- Dịch vụ lưu trữ hoặc worker xử lý nền cần có giới hạn khi nhận dữ liệu tiếp theo.

Nếu cùng một request đi qua nhiều lớp, cần biết lớp nào đã reject. Nếu proxy từ chối trước, ứng dụng có thể không ghi nhận request đó. Vì vậy, dashboard chỉ dựa vào log ứng dụng sẽ đánh giá thấp tổng số request bị chặn ở biên.

## 3. Đo kích thước khai báo và kích thước thực tế

### Content-Length chỉ là thông tin ban đầu

Với request có Content-Length hợp lệ, proxy hoặc server có thể so sánh giá trị này với giới hạn ngay khi nhận header. Đây là cách từ chối sớm, tránh đọc và buffer body lớn.

Tuy nhiên, không thể dựa riêng vào Content-Length:

- Request có thể dùng streaming hoặc transfer framing mà không có Content-Length.
- Giá trị header có thể không hợp lệ hoặc mâu thuẫn.
- Proxy và ứng dụng có thể diễn giải framing khác nhau nếu cấu hình không nhất quán.
- Với nội dung nén, Content-Length thường phản ánh kích thước dữ liệu truyền đi, không phải kích thước sau giải nén.

Vì vậy, cần đo riêng kích thước khai báo, số byte thực tế đã nhận và số byte sau giải nén nếu endpoint chấp nhận nội dung nén.

### Đếm byte khi streaming

Đối với body streaming, server nên đếm byte khi đọc và dừng ngay khi vượt ngưỡng. Không đợi đọc xong toàn bộ body rồi mới so sánh.

Ví dụ minh họa bằng JavaScript:

~~~javascript
async function readLimitedBody(stream, maxBytes) {
  const reader = stream.getReader();
  const chunks = [];
  let bytesRead = 0;

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      bytesRead += value.byteLength;

      if (bytesRead > maxBytes) {
        await reader.cancel("Request body too large");
        throw new PayloadTooLargeError();
      }

      chunks.push(value);
    }

    return {
      body: concatenateChunks(chunks),
      bytesRead
    };
  } finally {
    reader.releaseLock();
  }
}
~~~

Ví dụ này minh họa vị trí đếm và dừng stream. Trong triển khai thực tế, cần dùng API của HTTP server/framework để hủy hoặc reset request body đúng theo giao thức, xử lý lỗi khi client ngắt kết nối và tránh ghép toàn bộ chunks vào RAM nếu nội dung lớn. Với upload, nên stream vào vùng lưu trữ tạm có quota và xóa dữ liệu dở dang khi reject.

Các số đo nên phân biệt:

- **declared_bytes:** kích thước client khai báo, nếu có.
- **received_bytes:** tổng số byte body server hoặc proxy thực sự đã đọc.
- **bytes_at_reject:** số byte đã nhận tại thời điểm quyết định reject.
- **decoded_bytes:** số byte sau giải nén hoặc decode khi có xử lý đó.
- **stored_bytes:** số byte đã ghi vào bộ nhớ đệm, file tạm hoặc object storage trước khi reject.

Không gán received_bytes bằng Content-Length nếu server chưa thực sự đọc toàn bộ body. Sự phân biệt này giúp tránh đánh giá sai chi phí và dung lượng đã tiêu thụ.

## 4. Đo tài nguyên tiêu thụ trước khi reject

Một bộ chỉ số hữu ích cần phản ánh các tài nguyên có thể bị request lớn làm cạn.

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Lưu lượng | Request bytes received, response bytes sent | Băng thông đã tiêu thụ ở hai chiều |
| Bộ nhớ | Heap/RSS, peak memory, buffer bytes, số buffer đang sống | Chi phí buffer body và parse |
| CPU | CPU time theo request hoặc endpoint class, thời gian parse/giải nén | Chi phí xử lý dữ liệu trước khi reject |
| Thời gian | Time to reject, thời gian giữ kết nối, thời gian đọc body | Request chiếm tài nguyên bao lâu |
| Đồng thời | Active body streams, worker đang bận, số request chờ | Mức độ ảnh hưởng tới năng lực phục vụ |
| Lưu trữ | File tạm tạo, byte ghi, dung lượng còn lại, số file dở dang | Chi phí upload và cleanup |
| Downstream | Số lần gọi DB/API, số job tạo, số thao tác đã ghi | Request có kích hoạt xử lý phía sau trước khi bị reject không |
| Chất lượng dịch vụ | p95/p99 latency của request hợp lệ, error rate, timeout | Tác động tới người dùng khác |

Không phải hệ thống nào cũng có thể đo chính xác CPU hoặc RAM cho từng request. Có thể dùng tracing hoặc sampling ở môi trường kiểm thử, kết hợp với metric tổng theo endpoint class trong production. Cần ghi rõ chỉ số nào là đo trực tiếp và chỉ số nào là ước lượng phân bổ.

Một phép đo quan trọng là **chi phí reject**: tài nguyên đã tiêu thụ từ lúc nhận request đến lúc quyết định từ chối. Có thể phân tích theo từng nhóm endpoint và kích thước request để phát hiện trường hợp body lớn bị đọc gần hết trước khi reject.

Ví dụ, nếu một request vượt giới hạn 10 MB nhưng server đã đọc 9.8 MB, việc trả 413 vẫn đúng về giao thức nhưng kiểm soát chưa tiết kiệm được nhiều băng thông và thời gian nhận. Nếu proxy chặn request dựa trên Content-Length trước khi body được đọc, chi phí ở ứng dụng gần như bằng không; vẫn cần đo chi phí xử lý ở lớp proxy.

## 5. Chọn metrics và cách đặt nhãn

Có thể bắt đầu với các counter và histogram sau:

| Metric gợi ý | Loại | Nhãn phù hợp |
|---|---|---|
| http_requests_total | Counter | route template, method, status class |
| http_rejections_total | Counter | reject reason, enforcement layer, route class |
| request_declared_bytes | Histogram | route class, content type class |
| request_bytes_received | Histogram | route class, enforcement layer |
| request_bytes_at_reject | Histogram | reject reason, enforcement layer |
| request_reject_duration_seconds | Histogram | route class, reject reason |
| request_body_buffer_bytes | Gauge/Histogram | service, parser class |
| request_active_body_streams | Gauge | service, ingress layer |
| request_temp_storage_bytes | Gauge | service, upload class |
| request_parse_duration_seconds | Histogram | parser class, route class |
| request_decompression_ratio | Histogram | content encoding class |
| valid_request_latency_seconds | Histogram | route class, status class |

Tên metric là ví dụ; cần điều chỉnh theo hệ thống quan sát đang sử dụng. Nên dùng route template hoặc nhóm endpoint thay vì URL đầy đủ. Không đưa raw URL, tên file, user ID, IP, giá trị query hay nội dung do người dùng gửi vào nhãn metric vì chúng tạo cardinality cao và có thể làm lộ dữ liệu.

Một số nhãn có thể dùng:

- **reject_reason:** body_limit, header_limit, field_limit, file_limit, decoded_limit, depth_limit.
- **enforcement_layer:** edge, proxy, http_server, application, file_processor.
- **route_class:** search, json_api, upload, batch.
- **content_type_class:** json, multipart, form, other.

Tránh tạo nhãn từ giá trị đầu vào. Nếu cần điều tra một request cụ thể, dùng correlation ID trong trace hoặc log có kiểm soát, không dùng ID đó làm nhãn metric.

## 6. Phân biệt các loại reject và lỗi khác

Không phải mọi request kết thúc trước khi xử lý xong đều là request bị reject do kích thước.

Cần phân loại riêng:

- **413 Content Too Large:** nội dung request vượt giới hạn được áp dụng.
- **400 Bad Request:** framing hoặc cú pháp request không hợp lệ, chẳng hạn header kích thước sai.
- **408 Request Timeout:** client gửi dữ liệu quá chậm hoặc request timeout theo chính sách.
- **429 Too Many Requests:** vượt giới hạn tần suất hoặc quota request.
- **Client abort:** client chủ động đóng kết nối hoặc hủy request.
- **Upstream failure:** proxy, ứng dụng hoặc dịch vụ downstream gặp lỗi.
- **Internal processing limit:** parser hoặc processor từ chối do độ sâu, số phần tử hoặc giới hạn nội bộ.

Phân loại chính xác giúp tránh kết luận sai rằng mọi request bị ngắt đều là do body quá lớn. Với HTTP, 413 là status phù hợp khi nội dung request vượt giới hạn; nội dung phản hồi nên giải thích giới hạn ở mức đủ hữu ích mà không tiết lộ cấu hình nội bộ nhạy cảm.

Nếu một request bị proxy từ chối, ứng dụng có thể không thấy request. Cần đối chiếu metric của edge/proxy với metric của ứng dụng bằng request ID hoặc trace context nếu có thể. Không cộng trùng cùng một request khi tổng hợp số rejection trên nhiều lớp.

## 7. Đo hiệu quả của việc reject sớm

Điểm kiểm tra càng gần nơi nhận dữ liệu, càng có cơ hội ngăn chi phí phát sinh ở các lớp phía sau. Tuy vậy, mỗi lớp chỉ thấy một phần dữ liệu và có giới hạn riêng.

Ví dụ luồng:

~~~text
Client
  |
  v
CDN / Gateway
  |  giới hạn header và body nếu có thông tin
  v
Reverse Proxy
  |  giới hạn request body và thời gian nhận
  v
HTTP Server
  |  đếm byte thực tế khi streaming
  v
Application Parser
  |  giới hạn độ sâu, số field, số phần tử
  v
File / Database / Downstream
     chỉ nhận dữ liệu đã qua các giới hạn phù hợp
~~~

Để đo lợi ích của reject sớm, so sánh cùng một loại request trong môi trường kiểm thử hoặc trước/sau thay đổi:

- Byte đã nhận trước khi reject.
- Thời gian từ lúc bắt đầu nhận đến lúc reject.
- CPU time và peak memory.
- Số worker hoặc stream bị giữ.
- Số file tạm và byte đã ghi.
- Số lời gọi downstream đã phát sinh.
- p95/p99 latency của request hợp lệ trong cùng khoảng tải.

Ví dụ, nếu sau khi chuyển giới hạn body xuống reverse proxy, số byte ứng dụng đọc trước reject giảm rõ rệt và p99 của API hợp lệ ổn định hơn trong bài kiểm thử tải, đó là bằng chứng kiểm soát đã giảm chi phí ở tầng ứng dụng. Vẫn phải kiểm tra proxy có trở thành điểm nghẽn mới hay không.

### Reject sớm không có nghĩa là bỏ qua giao thức

Khi phát hiện body quá lớn, server cần kết thúc việc nhận dữ liệu đúng theo giao thức và framework. Với HTTP/1.1, quyết định drain phần body còn lại hay đóng kết nối ảnh hưởng đến băng thông và khả năng tái sử dụng kết nối. Đọc bỏ body không giới hạn có thể khiến server vẫn phải tiêu thụ tài nguyên để phục vụ một request đã bị từ chối. Với HTTP/2, việc reset stream thường cần được xử lý ở cấp stream theo hỗ trợ của server, tránh ảnh hưởng các stream khác trên cùng connection.

Hãy dùng cơ chế được framework hoặc proxy hỗ trợ, kiểm tra hành vi keep-alive, timeout và cancellation. Không tự viết logic đọc bỏ dữ liệu vô hạn chỉ để giữ kết nối mở.

## 8. Body nén và kích thước sau giải nén

Một body nhỏ trên đường truyền có thể mở rộng rất lớn sau giải nén. Nếu endpoint chấp nhận Content-Encoding, cần giới hạn cả:

- Kích thước dữ liệu nén nhận được.
- Kích thước dữ liệu sau giải nén.
- Tỷ lệ giữa kích thước sau và trước giải nén.
- Thời gian CPU giải nén.
- Số lớp hoặc cấu trúc nén lồng nhau nếu định dạng hỗ trợ.

Không chỉ kiểm tra kích thước compressed body. Một request có thể nằm dưới giới hạn mạng nhưng tạo ra lượng dữ liệu giải nén vượt ngân sách bộ nhớ hoặc CPU.

Đối với multipart và file upload, cần đo kích thước từng phần và tổng cộng. Một request có thể chứa rất nhiều field nhỏ, nhiều file vừa phải hoặc metadata lớn; chỉ giới hạn kích thước file đơn lẻ sẽ bỏ sót tổng chi phí. Cũng cần giới hạn số phần, số field, độ sâu cấu trúc và kích thước tên/metadata.

Với file được giải nén hoặc xử lý sau upload, áp dụng giới hạn riêng cho số entry, tổng kích thước giải nén, kích thước mỗi entry, đường dẫn entry và thời gian xử lý. Không để worker giải nén toàn bộ archive vào ổ đĩa trước khi kiểm tra quota và chính sách đường dẫn.

## 9. Đo tác động đến người dùng hợp lệ

Ngưỡng quá thấp có thể chặn các request hợp lệ như báo cáo lớn, tệp tài liệu, ảnh độ phân giải cao hoặc batch API. Ngưỡng quá cao có thể cho phép request làm cạn tài nguyên. Cần đánh giá cả hai phía.

Các chỉ số chất lượng nên theo dõi:

- Tỷ lệ request hợp lệ bị reject theo endpoint và loại nội dung.
- Số lượng lỗi 413 của client đã xác thực hoặc nhóm ứng dụng chính thức, nếu có cách phân nhóm an toàn.
- Tỷ lệ upload hoàn tất so với upload bị từ chối hoặc bị client hủy.
- p95/p99 latency và error rate của các endpoint khác khi có tải request lớn.
- Số lần client retry sau khi nhận 413.
- Số ticket hỗ trợ hoặc lỗi tích hợp liên quan tới giới hạn kích thước.

Không đưa dữ liệu cá nhân hoặc ID khách hàng vào metric label. Nếu cần phân tích nhóm khách hàng hoặc tích hợp, dùng phân loại nội bộ có kiểm soát, quyền truy cập phù hợp và thời hạn lưu ngắn.

Khi thay đổi ngưỡng, nên thử nghiệm trên môi trường staging với dữ liệu đại diện và tải đồng thời. Nếu rollout theo phần trăm traffic, theo dõi nhóm trước/sau với cùng loại endpoint, kích thước và trạng thái tải. Không hạ ngưỡng trên toàn hệ thống chỉ dựa vào một request bất thường.

## 10. Xây dựng dashboard và cảnh báo

Dashboard nên cho thấy cả lưu lượng, kết quả reject, chi phí và chất lượng dịch vụ. Có thể tổ chức thành bốn vùng:

| Vùng dashboard | Nội dung |
|---|---|
| Lưu lượng đầu vào | Request count, bytes received, kích thước theo percentile, loại content |
| Rejection | Tổng số và tỷ lệ 413 theo layer/reason/route class; số byte tại thời điểm reject |
| Chi phí tài nguyên | CPU, memory, active streams, buffer, temp storage, parse/decompression time |
| Tác động dịch vụ | p95/p99 latency của request hợp lệ, timeout, error rate, queue depth, upload success |

Các cảnh báo có thể dựa trên:

- Tỷ lệ 413 tăng đột biến so với baseline của endpoint.
- Số byte đã đọc trước reject tăng cao.
- Active body streams hoặc worker bị giữ vượt ngưỡng vận hành.
- Memory, CPU, disk tạm hoặc queue depth tăng bất thường trong khi rejection tăng.
- p95/p99 của request hợp lệ xấu đi cùng thời điểm có nhiều request lớn.
- Tỷ lệ reject hợp lệ theo một tích hợp tăng sau khi thay đổi cấu hình.

Không cảnh báo chỉ dựa trên một request 413 đơn lẻ. Nên dùng cửa sổ thời gian, ngưỡng theo baseline và phân loại endpoint. Cần có dashboard để phân biệt một đợt upload hợp lệ với hành vi gửi body quá lớn hàng loạt.

## 11. Thiết kế bài kiểm thử tải và kiểm thử biên

Bộ kiểm thử nên có các trường hợp dưới ngưỡng, đúng ngưỡng và vượt ngưỡng:

| Ca kiểm thử | Ví dụ | Kết quả cần quan sát |
|---|---|---|
| Dưới ngưỡng | Body nhỏ hơn giới hạn | Request xử lý bình thường; metrics ghi đúng byte |
| Đúng ngưỡng | Body bằng giới hạn | Quy tắc biên được áp dụng nhất quán |
| Vượt một byte | Body lớn hơn giới hạn một byte | Reject đúng; bytes-at-reject và thời gian được đo |
| Content-Length lớn | Header khai báo vượt ngưỡng | Bị từ chối sớm ở lớp có thể kiểm tra header |
| Streaming không có Content-Length | Gửi từng chunk đến khi vượt giới hạn | Bộ đếm thực tế dừng stream đúng ngưỡng |
| Khai báo không khớp body | Framing hoặc length không nhất quán | Server/proxy xử lý theo giao thức, không có parser disagreement |
| Multipart nhiều phần | Nhiều field nhỏ và nhiều file | Áp dụng giới hạn tổng, từng phần và số phần |
| Nén có tỷ lệ cao | Body nén nhỏ, dữ liệu giải nén lớn | Giới hạn decoded bytes và CPU giải nén |
| Client gửi chậm | Body vừa lớn vừa có tốc độ thấp | Timeout và active stream không bị giữ vô hạn |
| Nhiều request đồng thời | Nhiều body vượt ngưỡng cùng lúc | CPU, memory, queue và latency request hợp lệ vẫn trong ngân sách |
| Client hủy giữa chừng | Ngắt upload trước khi hoàn tất | Phân biệt client abort với server rejection; cleanup file tạm |
| Retry sau 413 | Client gửi lại request đã giảm kích thước | Retry không tạo vòng lặp hoặc nhân đôi thao tác |

Khi chạy tải, cần tăng dần concurrency và giữ tải đủ lâu để quan sát memory, garbage collection, connection pool và disk tạm. Chạy cả tải hỗn hợp gồm request hợp lệ và request vượt ngưỡng để đo ảnh hưởng tới người dùng khác. Chỉ thực hiện stress test trong môi trường được phép, với giới hạn tải và dữ liệu thử được kiểm soát.

### Đo trước và sau

Lập baseline cho cùng một cấu hình:

- Tải hợp lệ không có request lớn.
- Tải hỗn hợp với một tỷ lệ request vượt ngưỡng.
- Tải request lớn tăng dần theo kích thước và concurrency.

Sau thay đổi, so sánh:

- Request hợp lệ có giữ được throughput và latency mục tiêu không?
- Số byte ứng dụng nhận trước reject có giảm không?
- Peak memory, CPU và số worker bị giữ có giảm không?
- Có phát sinh nhiều connection reset, client retry hoặc file tạm sót lại không?
- Proxy hoặc gateway có tăng CPU, memory hoặc queue không?

Một thay đổi chỉ được xem là hiệu quả khi giảm được chi phí tổng thể hoặc chuyển chi phí đến lớp có khả năng xử lý tốt hơn mà không tạo điểm nghẽn mới.

## 12. Diễn giải số liệu và tránh kết luận sai

Một số lỗi phân tích phổ biến:

| Cách diễn giải sai | Vì sao sai | Cách đánh giá tốt hơn |
|---|---|---|
| Tỷ lệ 413 cao nghĩa là kiểm soát tốt | Có thể đang reject nhầm request hợp lệ hoặc phát hiện quá muộn | Kết hợp rejection với bytes-at-reject, latency và false-positive rate |
| Không thấy 413 trong app nghĩa là không có request lớn | Proxy có thể đã chặn trước app | Đọc metric của edge và proxy |
| Content-Length là số byte đã nhận | Đây chỉ là kích thước khai báo | Đo byte thực tế server đã đọc |
| Body nhỏ nên chi phí thấp | Nén hoặc cấu trúc phức tạp có thể gây chi phí lớn sau decode/parse | Đo decoded bytes, CPU và độ sâu cấu trúc |
| Reject nhanh nghĩa là không tốn tài nguyên | Có thể đã buffer hoặc ghi file trước khi bắt đầu timer | Đo từ ingress đến reject, gồm cả buffer và I/O |
| Memory trung bình ổn định nghĩa là an toàn | Spike ngắn có thể gây OOM hoặc làm chậm garbage collection | Quan sát peak, percentile, thời gian giữ buffer và concurrency |
| Chỉ cần đo tổng số request bị reject | Không cho biết endpoint hoặc lớp nào đang chịu chi phí | Phân loại theo route class và enforcement layer |

Cần xác định rõ khoảng thời gian đo. Ví dụ, thời gian xử lý ở application có thể không bao gồm thời gian request nằm ở proxy hoặc thời gian client truyền body. Nếu so sánh trước/sau, các mốc thời gian phải được định nghĩa nhất quán.

Cũng cần phân biệt số liệu quan sát được và số liệu ước tính. CPU time toàn process không thể tự động chia chính xác cho từng request đồng thời. Có thể dùng tracing ở staging, sampling hoặc benchmark cô lập để ước lượng chi phí theo request, rồi dùng metrics tổng hợp để theo dõi xu hướng production.

## 13. Quy trình vận hành và checklist

Một quy trình đo tác động có thể thực hiện như sau:

1. Liệt kê endpoint, loại input và giới hạn áp dụng cho header, URL, body, field, file, batch và dữ liệu sau giải nén.
2. Xác định từng enforcement layer và cách ghi nhận request bị chặn tại lớp đó.
3. Instrument kích thước khai báo, byte thực nhận, byte tại thời điểm reject và kích thước sau giải nén nếu có.
4. Đo thời gian reject, CPU, memory/buffer, active streams, disk tạm và downstream calls.
5. Gắn nhãn metric có cardinality thấp, không chứa raw input hoặc dữ liệu nhạy cảm.
6. Tạo baseline tải hợp lệ và tải hỗn hợp; kiểm thử dưới ngưỡng, đúng ngưỡng và vượt ngưỡng.
7. So sánh chi phí trước/sau khi thay đổi vị trí reject hoặc ngưỡng.
8. Kiểm tra false positives, client abort, retry, cleanup và tác động tới endpoint khác.
9. Thiết lập dashboard, alert và runbook cho đợt tăng rejection hoặc tăng chi phí trước reject.
10. Rà soát lại ngưỡng khi hợp đồng API, loại tệp hoặc nhu cầu sản phẩm thay đổi.

Checklist triển khai:

- [ ] Mỗi endpoint có giới hạn rõ ràng cho đúng loại input mà nó nhận.
- [ ] Có kiểm tra Content-Length sớm khi có thể, nhưng vẫn đếm byte thực tế khi streaming.
- [ ] Body được dừng ngay khi vượt ngưỡng; không buffer toàn bộ rồi mới reject.
- [ ] Có giới hạn sau giải nén, số phần multipart, số field và độ sâu cấu trúc khi cần.
- [ ] Metric phân biệt byte khai báo, byte đã nhận, byte tại reject và byte đã ghi.
- [ ] Đo được thời gian reject, CPU, memory/buffer, concurrency và disk tạm.
- [ ] Có số liệu rejection ở edge/proxy và application để không bỏ sót request bị chặn sớm.
- [ ] Phân biệt 413 với lỗi parse, timeout, rate limit và client abort.
- [ ] Log không chứa raw body, token hoặc dữ liệu nhạy cảm; metric không có nhãn cardinality cao.
- [ ] Có baseline và load test với request hợp lệ lẫn request quá lớn đồng thời.
- [ ] Theo dõi false positives, retry, upload success và latency của request hợp lệ.
- [ ] Hành vi hủy stream, connection reuse và cleanup file tạm được kiểm thử.
- [ ] Dashboard và cảnh báo phản ánh cả tỷ lệ reject lẫn chi phí trước reject.

Đo tác động khi reject input quá lớn cần cho thấy request đã bị chặn ở đâu, hệ thống đã tiêu thụ bao nhiêu tài nguyên trước thời điểm đó và người dùng hợp lệ có bị ảnh hưởng hay không. Kết hợp giới hạn sớm, đếm byte thực tế, đo tài nguyên theo từng lớp và kiểm thử tải hỗn hợp giúp xác nhận việc reject đang bảo vệ năng lực phục vụ của ứng dụng.
