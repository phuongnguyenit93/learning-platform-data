# Nhận diện request bị mất khỏi phép đo do timeout hoặc lỗi phía client

Một request có thể biến mất khỏi dashboard phía máy chủ dù người dùng đã gửi thao tác và nhận thấy lỗi. Nguyên nhân có thể là request chưa đến được gateway, client hết thời gian chờ trước khi nhận phản hồi, kết nối bị đóng giữa chừng, tiến trình phía server tiếp tục xử lý sau khi client bỏ cuộc hoặc dữ liệu quan sát bị thiếu. Nếu chỉ đếm request mà ứng dụng ghi nhận hoặc chỉ đếm phản hồi HTTP thành công, nhóm kiểm thử có thể đánh giá thấp số lần người dùng thực sự gặp lỗi.

Trong kiểm thử độ tin cậy, cần đối chiếu tín hiệu ở client, gateway và ứng dụng để xác định request đã đi đến đâu, kết thúc như thế nào và có được ghi nhận đầy đủ hay không. Mục tiêu là phân biệt lỗi truyền tải, lỗi xử lý, lỗi đo lường và thao tác bị hủy có chủ đích; từ đó xây dựng SLI/SLO phản ánh đúng trải nghiệm của người dùng.

## 1. Vì sao request có thể không xuất hiện trong phép đo?

Một thao tác của người dùng thường đi qua nhiều ranh giới: ứng dụng client, DNS, mạng, bộ cân bằng tải, API gateway hoặc reverse proxy, middleware của ứng dụng, dịch vụ phụ thuộc và cuối cùng là nơi tạo phản hồi. Mỗi thành phần có thể ghi nhận một phần vòng đời. Vì vậy, số request ở các lớp không nhất thiết bằng nhau.

Các tình huống thường gặp:

- **Lỗi trước khi gửi request:** DNS không phân giải được, không thiết lập được TCP, TLS thất bại hoặc client không lấy được kết nối từ connection pool. Gateway có thể không thấy request nào.
- **Request bị mất trên đường truyền:** kết nối bị reset, mạng mất gói hoặc client đóng socket khi request đang được gửi. Tùy thời điểm, gateway có thể nhận toàn bộ, nhận một phần hoặc không nhận request.
- **Gateway từ chối hoặc hết thời gian chờ:** request đã đến gateway nhưng bị chặn bởi rate limit, giới hạn kích thước, xác thực, timeout hoặc lỗi định tuyến trước khi ứng dụng bắt đầu xử lý.
- **Client hết thời gian chờ khi server vẫn xử lý:** client ngừng chờ sau deadline, nhưng ứng dụng có thể tiếp tục truy vấn cơ sở dữ liệu hoặc ghi dữ liệu. Phản hồi hoàn tất sau đó có thể không còn nơi nhận.
- **Phản hồi bị mất:** ứng dụng xử lý và gửi phản hồi, nhưng kết nối đứt trước khi client nhận được. Client chỉ thấy timeout hoặc lỗi kết nối dù thao tác phía server có thể đã thành công.
- **Client chủ động hủy:** người dùng rời màn hình, đóng ứng dụng hoặc hủy thao tác. Việc hủy có thể xảy ra trước khi gửi, trong khi gửi hoặc sau khi server đã nhận request.
- **Thiếu sự kiện quan sát:** request đã đi qua hệ thống nhưng log bị mất, telemetry bị lấy mẫu, bộ thu thập bị quá tải hoặc nhánh xử lý lỗi không phát ra sự kiện kết thúc.

Điểm quan trọng là “không có log ở ứng dụng” không đồng nghĩa “client không gửi request”. Muốn kết luận request chưa tới server, cần đối chiếu dấu vết ở nhiều ranh giới và xem xét cả khả năng telemetry tại chính ranh giới đó bị thiếu.

## 2. Phân biệt thao tác nghiệp vụ, request và lần thử

Ba khái niệm này cần được tách biệt để tránh đếm sai:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thao tác logic (logical operation) | Một hành động mà người dùng hoặc hệ thống muốn hoàn thành | Tạo một đơn hàng |
| Request | Một thông điệp gửi qua mạng để thực hiện hoặc tiếp tục thao tác | Gọi API tạo đơn |
| Lần thử (attempt) | Một lần gửi request cụ thể; retry tạo ra attempt mới | Gửi lại API sau timeout |

Một thao tác logic có thể tạo nhiều attempt do retry. Nếu cộng tất cả attempt làm mẫu số SLI, một thao tác bị retry nhiều lần có thể làm tỷ lệ lỗi tăng hoặc giảm sai lệch tùy cách tính. Ngược lại, nếu chỉ đếm thao tác logic mà không lưu attempt, nhóm vận hành khó phát hiện retry storm, request trùng hoặc lỗi ở một chặng mạng.

Nên định danh riêng:

- **operation_id:** ổn định trong suốt một thao tác logic, kể cả khi có retry.
- **attempt_id:** duy nhất cho từng lần gửi, giúp ghép sự kiện ở client, gateway và ứng dụng.
- **trace_id/span_id:** liên kết các bước xử lý phân tán; có thể tổ chức một trace cho thao tác và các span riêng cho từng attempt, miễn là quy ước nhất quán.
- **idempotency key:** giữ ổn định cho các lần gửi lại cùng một thao tác ghi, nếu API hỗ trợ, để tránh tạo hiệu ứng nghiệp vụ trùng.

Không dùng ID người dùng, ID đơn hàng, URL đầy đủ hoặc ID request làm nhãn metric có độ đa dạng cao. Các ID này phù hợp hơn trong log có kiểm soát hoặc trace. Metric nên dùng nhãn có tập giá trị giới hạn như dịch vụ, phương thức, nhóm endpoint, loại kết quả và vùng.

## 3. Timeout không cho biết chắc request đã được thực thi hay chưa

Timeout là giới hạn thời gian chờ của một thành phần. Nó cho biết thành phần đó chưa nhận được kết quả trong thời hạn đặt ra; bản thân timeout không chứng minh request chưa tới server hoặc thao tác chưa được thực hiện.

Hãy phân biệt các mốc:

1. **Client deadline:** thời điểm client không còn chờ kết quả. Sau mốc này, người dùng có thể thấy lỗi dù server vẫn tiếp tục xử lý.
2. **Gateway timeout:** gateway ngừng chờ upstream hoặc không thể hoàn tất trao đổi trong thời hạn của nó.
3. **Application timeout:** ứng dụng hoặc một thư viện phụ thuộc tự dừng thao tác do quá thời gian.
4. **Dependency timeout:** truy vấn cơ sở dữ liệu, RPC hoặc lời gọi dịch vụ ngoài không hoàn tất đúng hạn.

Các timeout nên nằm trong một ngân sách thời gian có chủ đích. Deadline ở lớp trong cần phù hợp với deadline của lớp ngoài để ứng dụng còn thời gian trả lỗi có kiểm soát. Nếu gateway chờ lâu hơn client, client có thể bỏ cuộc trước trong khi gateway và server vẫn tiêu thụ tài nguyên. Nếu mỗi lớp tự retry mà không có giới hạn chung, tải có thể tăng mạnh đúng lúc phụ thuộc đang suy yếu.

Ví dụ về mã trạng thái cần được diễn giải theo ngữ cảnh:

- **408 Request Timeout** thường biểu thị máy chủ hoặc thành phần HTTP không nhận được request đầy đủ trong thời hạn của nó.
- **504 Gateway Timeout** thường biểu thị gateway không nhận được phản hồi kịp thời từ upstream.
- **499 Client Closed Request** là mã thường gặp trong một số cấu hình Nginx để ghi nhận client đóng kết nối trước khi phản hồi hoàn tất; đây không phải mã trạng thái chuẩn được mọi máy chủ sử dụng.
- **502 Bad Gateway** có thể xuất hiện khi gateway nhận phản hồi upstream không hợp lệ hoặc gặp lỗi kết nối upstream.

Không thể suy ra chính xác vị trí lỗi chỉ từ một mã trạng thái. Cần xem thành phần nào phát mã đó, request đã được chuyển tiếp hay chưa, thời gian xử lý upstream và sự kiện ở client.

Nếu client timeout sau khi server đã ghi dữ liệu nhưng trước khi nhận phản hồi, kết quả nghiệp vụ ở phía client là chưa xác định. Client retry có thể tạo giao dịch thứ hai nếu thao tác ghi không idempotent. Với thao tác quan trọng, cần hỗ trợ truy vấn trạng thái theo operation_id hoặc idempotency key, đồng thời kiểm tra trạng thái giao dịch trước khi thử lại.

## 4. Đặt điểm đo ở từng ranh giới

Để nhận diện request bị mất, mỗi lớp cần phát ra các sự kiện có thể đối chiếu. Không nhất thiết mọi hệ thống phải có đủ mọi loại metric, nhưng các điểm đo phải trả lời được request đã đến đâu và vì sao không có kết quả cuối.

| Lớp đo | Sự kiện nên ghi nhận | Câu hỏi có thể trả lời |
| --- | --- | --- |
| Client hoặc SDK | Bắt đầu thao tác, bắt đầu attempt, nhận phản hồi, timeout, lỗi DNS/kết nối/TLS, hủy và retry | Người dùng đã thử thao tác nào và client quan sát kết quả gì? |
| Gateway hoặc load balancer | Request nhận vào, từ chối, chuyển tiếp, upstream timeout, client disconnect, mã phản hồi và thời gian upstream | Request có đến biên hệ thống không và gateway đã xử lý nó thế nào? |
| Middleware ứng dụng | Request bắt đầu, xác thực, định tuyến, kết thúc, exception và cancellation | Request có đi vào ứng dụng và kết thúc qua nhánh nào? |
| Dịch vụ nghiệp vụ | Kết quả nghiệp vụ, commit/rollback, trạng thái idempotency và mã giao dịch | Thao tác có tạo ra thay đổi dữ liệu hay không? |
| Hệ thống phụ thuộc | Thời gian truy vấn, timeout, lỗi kết nối, retry và kết quả commit | Sự cố có phát sinh ở cơ sở dữ liệu, hàng đợi hoặc dịch vụ ngoài không? |

Ở client, cần ghi cả trường hợp không nhận được HTTP response. Một bộ đếm chỉ tăng khi nhận response sẽ bỏ sót lỗi DNS, connect timeout, TLS và một số lỗi trước khi có mã trạng thái. Có thể phân loại kết quả attempt thành các nhóm loại trừ lẫn nhau tại thời điểm kết thúc:

- **success:** nhận kết quả đáp ứng tiêu chí thành công.
- **http_error:** nhận phản hồi HTTP nhưng kết quả không đạt tiêu chí nghiệp vụ hoặc dịch vụ.
- **dns_error, connect_error, tls_error:** lỗi thiết lập kết nối.
- **timeout:** deadline của client hết trước khi nhận kết quả.
- **cancelled:** thao tác bị hủy; cần lưu nguyên nhân nếu biết.
- **unknown:** client mất khả năng xác định kết quả, ví dụ tiến trình bị dừng đột ngột.

Ở gateway và ứng dụng, cần phát sự kiện cho cả nhánh thành công lẫn nhánh lỗi. Nếu chỉ ghi log ở cuối luồng thành công, exception, cancellation và timeout có thể làm request biến mất khỏi phép đo. Middleware nên ghi nhận request bắt đầu và kết quả cuối trong cơ chế bảo đảm chạy ở các nhánh thoát thông thường; các sự cố làm tiến trình bị kill vẫn cần được nhận diện bằng số request đang xử lý và đối soát theo attempt_id.

Đối với tác vụ bất đồng bộ, cần tách thời điểm API nhận yêu cầu khỏi thời điểm worker hoàn tất tác vụ. Ghi nhận việc enqueue, dequeue, xử lý, retry, dead-letter và hoàn tất. Phản hồi HTTP 202 chỉ xác nhận đã tiếp nhận theo hợp đồng API; nó không tự chứng minh tác vụ nền đã thành công.

## 5. Ghép sự kiện và đối soát số lượng request

Việc đối soát phải dùng cùng một định nghĩa request và một khoảng thời gian có xét đến request đến muộn. Trước khi so sánh, hãy thống nhất cách xử lý retry, request trùng, request đang chạy, thời gian trễ của log và các vùng triển khai.

Với mỗi attempt_id, có thể theo dõi các chặng:

1. Client bắt đầu attempt.
2. Gateway nhận attempt.
3. Gateway chuyển tiếp attempt.
4. Ứng dụng bắt đầu xử lý.
5. Ứng dụng hoặc dịch vụ nghiệp vụ ghi nhận kết quả.
6. Client nhận phản hồi hoặc kết thúc với timeout, lỗi kết nối, hủy hay trạng thái chưa xác định.

Sau khi chờ hết khoảng trễ cho phép của telemetry, đối chiếu các tập ID ở từng chặng:

- **Client có, gateway không có:** có thể lỗi trước gateway, request chưa tới biên hoặc log gateway bị thiếu.
- **Gateway có, ứng dụng không có:** có thể gateway từ chối, lỗi định tuyến, kết nối upstream thất bại hoặc instrumentation ở ứng dụng bị thiếu.
- **Ứng dụng có bắt đầu, không có kết quả cuối:** có thể xử lý còn chạy, tiến trình bị dừng, request bị hủy hoặc nhánh kết thúc không phát telemetry.
- **Ứng dụng hoàn tất, client không có phản hồi:** có thể phản hồi bị mất, client timeout trước khi nhận hoặc telemetry client bị thiếu.
- **Nhiều attempt cùng operation_id:** cần xác định retry hợp lệ, request trùng hay thao tác ghi bị lặp.

Một số phép tính cơ bản:

**Khoảng thiếu ở gateway** = số attempt_id duy nhất phía client đã bắt đầu nhưng không tìm thấy ở gateway sau thời gian chờ đối soát.

**Khoảng thiếu ở ứng dụng** = số attempt gateway đã chuyển tiếp nhưng không tìm thấy sự kiện ứng dụng bắt đầu, sau khi loại trừ các trường hợp gateway từ chối hoặc upstream không kết nối được.

**Request chưa có kết quả cuối** = số attempt đã bắt đầu xử lý nhưng không có sự kiện kết thúc sau thời hạn đối soát.

Các khoảng thiếu là tín hiệu điều tra, không phải kết luận tự động về lỗi mạng. Ví dụ, client có attempt nhưng gateway không có bản ghi có thể do request chưa đến gateway hoặc do chính pipeline log gateway làm mất sự kiện. Cần so sánh thêm metric đếm tại load balancer, log mạng, health của bộ thu thập và kết quả kiểm tra tổng thể trước khi phân loại.

Không cộng trực tiếp tổng request ở các lớp nếu chúng có cách đếm khác nhau. Gateway có thể đếm retry riêng, ứng dụng có thể ghi một lần cho mỗi request được chuyển tiếp, còn SLI người dùng có thể đếm một thao tác logic. Hãy ghép theo ID và báo cáo rõ đơn vị đếm.

## 6. Thiết kế SLI để không bỏ sót lỗi phía client

SLI cần phản ánh mục tiêu dịch vụ. Nếu mục tiêu là trải nghiệm người dùng, nguồn đo phía client thường cần được xem xét vì client là nơi biết người dùng có nhận được kết quả trong thời hạn hay không. Nếu chỉ đo tỷ lệ phản hồi 2xx ở server, lỗi trước gateway và timeout trên đường phản hồi có thể bị bỏ qua.

Một cách định nghĩa SLI theo thao tác logic:

**Tỷ lệ thao tác thành công đúng hạn** = số thao tác logic hợp lệ nhận kết quả thành công trước deadline / tổng số thao tác logic hợp lệ được bắt đầu.

Theo định nghĩa này, timeout phía client là kết quả không thành công đúng hạn, ngay cả khi server hoàn tất muộn. Lỗi DNS, kết nối hoặc TLS cũng là kết quả không thành công nếu chúng ngăn người dùng hoàn tất thao tác. Lỗi nghiệp vụ được trả bằng HTTP 4xx có thể là kết quả đúng của hợp đồng API hoặc là lỗi dịch vụ; phải phân loại theo mục tiêu cụ thể thay vì mặc định mọi 4xx đều là lỗi client.

Một số nguyên tắc khi chọn mẫu số:

- Đếm thao tác logic khi đánh giá kết quả người dùng; đếm attempt riêng khi đánh giá tải mạng, retry và khả năng chịu lỗi.
- Xác định rõ thao tác hợp lệ, thao tác bị người dùng chủ động hủy và các trường hợp ngoài phạm vi SLO.
- Không loại timeout hoặc lỗi kết nối khỏi mẫu số chỉ vì server không ghi nhận request.
- Không tính thao tác chưa đến deadline là thất bại ngay; theo dõi riêng trạng thái đang chờ và chốt kết quả sau cửa sổ phù hợp.
- Định nghĩa cách xử lý kết quả chưa xác định, request đến muộn và retry để tránh một thao tác bị tính nhiều lần.

Nên duy trì các SLI bổ sung: tỷ lệ attempt đến gateway, tỷ lệ gateway chuyển tiếp thành công, tỷ lệ ứng dụng có kết quả cuối, tỷ lệ timeout theo từng chặng và độ trễ p50/p95/p99. Những chỉ số này giúp tìm nguyên nhân, còn SLI thao tác logic giúp đánh giá trải nghiệm đầu cuối.

## 7. Phân biệt thiếu request thật với thiếu telemetry

Một trace không xuất hiện trong giao diện quan sát chưa chắc request bị mất. Hệ thống tracing thường lấy mẫu để giới hạn chi phí. Trace có thể bị bỏ qua theo xác suất, theo quy tắc hoặc do bộ thu thập không nhận được span. Vì vậy:

- Không dùng số trace hiển thị làm mẫu số chính cho SLI.
- Dùng metric counter được cập nhật ở điểm đo phù hợp để đếm request và kết quả; hiểu rõ cơ chế lấy mẫu hoặc mất dữ liệu của pipeline metric.
- Dùng trace để điều tra đường đi của một request đã được chọn ghi nhận, không xem trace là sổ cái đầy đủ của mọi request.
- Theo dõi số span bị loại, hàng đợi telemetry, lỗi gửi dữ liệu, tỷ lệ drop và tình trạng của collector.
- Có thể dùng trace exemplar hoặc ID liên kết từ metric để mở một số trace đại diện mà không cần lưu toàn bộ trace.

Log cũng có thể mất khi buffer đầy, tiến trình bị kill, mạng đến log collector gián đoạn hoặc chính sách sampling loại bỏ sự kiện. Với sự kiện quan trọng cho đối soát, cần cân nhắc cơ chế ghi nhận có độ tin cậy phù hợp, giới hạn buffer, cảnh báo khi drop và metric độc lập theo dõi pipeline quan sát.

Thời gian giữa các hệ thống có thể lệch nhau. Dùng timestamp UTC để so sánh trên nhiều máy và đồng hồ monotonic để đo duration trong cùng tiến trình. Khi đối soát theo thời gian, cần tính đến clock skew, độ trễ truyền log và cửa sổ chờ dữ liệu đến muộn; không kết luận mất request chỉ vì sự kiện chưa xuất hiện ngay.

## 8. Kịch bản kiểm thử để tái hiện request biến mất

Hãy thực hiện trong môi trường kiểm thử có kiểm soát, dùng dữ liệu thử và giới hạn phạm vi ảnh hưởng. Mỗi kịch bản cần ghi giả thuyết, điểm tạo lỗi, ID mẫu, kết quả mong đợi ở từng lớp và điều kiện dừng.

| Kịch bản | Cách tạo tình huống | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| DNS hoặc kết nối thất bại | Làm DNS không phân giải được hoặc từ chối kết nối đến gateway | Client ghi lỗi DNS/kết nối; gateway không có attempt tương ứng; metric lỗi client tăng |
| Mất gói hoặc độ trễ mạng | Thêm latency, packet loss hoặc reset kết nối trong môi trường thử | Client timeout; gateway có thể không nhận, nhận một phần hoặc nhận đủ; đối chiếu attempt_id và thời gian |
| Client timeout ngắn hơn thời gian xử lý | Đặt deadline client ngắn, cho backend xử lý lâu hơn | Client ghi timeout; server có thể hoàn tất muộn; kiểm tra dữ liệu, operation_id và hành vi retry |
| Mất phản hồi sau khi xử lý | Cho ứng dụng hoàn tất nhưng ngắt kết nối ở chiều phản hồi | Ứng dụng có kết quả cuối; client không có response; retry không tạo tác dụng nghiệp vụ trùng |
| Client đóng kết nối giữa chừng | Hủy request khi đang tải lên hoặc chờ phản hồi | Client ghi cancellation; gateway ghi disconnect nếu có; ứng dụng ghi nhận việc hủy hoặc tiếp tục xử lý theo thiết kế |
| Gateway timeout hoặc upstream lỗi | Làm upstream chậm hoặc không thể kết nối trong môi trường thử | Gateway ghi mã và upstream duration; kiểm tra request có vào ứng dụng hay không |
| Retry sau timeout | Cho client retry cùng thao tác logic sau khi attempt đầu chưa rõ kết quả | Các attempt có ID riêng, operation_id ổn định; kiểm tra idempotency và số giao dịch thực tế |
| Mất telemetry | Làm gián đoạn collector hoặc tạo tải vượt khả năng tiếp nhận telemetry | Request vẫn xử lý; metric/log về drop và queue của collector chỉ ra khoảng thiếu quan sát |

Một phép thử chỉ đạt khi hệ thống phân loại được kết quả ở từng ranh giới, SLI phản ánh lỗi người dùng đúng theo định nghĩa và không có thao tác ghi trùng ngoài hợp đồng. Nếu kịch bản cố ý làm mất telemetry, cần xác minh hệ thống phát hiện được độ phủ quan sát suy giảm; không được diễn giải số liệu thiếu thành tỷ lệ lỗi bằng không.

## 9. Ví dụ đối soát một đợt kiểm thử

Giả sử client thực hiện 1.000 attempt. SDK ghi nhận:

| Kết quả phía client | Số attempt |
| --- | ---: |
| Nhận phản hồi thành công | 960 |
| Nhận phản hồi lỗi ứng dụng | 15 |
| Hết deadline và timeout | 10 |
| DNS/kết nối/TLS lỗi trước khi đến gateway | 8 |
| Người dùng chủ động hủy trước khi gửi | 7 |
| **Tổng** | **1.000** |

Gateway ghi nhận 985 attempt: 960 phản hồi thành công, 15 phản hồi lỗi và 10 attempt kết thúc với timeout hoặc client disconnect. Trong 10 attempt timeout, đối soát ứng dụng cho thấy 6 request vẫn hoàn tất sau deadline; 4 request không có sự kiện ứng dụng bắt đầu. Như vậy:

- 15 attempt không có bản ghi gateway khớp với client: 8 lỗi thiết lập kết nối và 7 thao tác bị hủy trước khi gửi.
- Có 4 attempt gateway đã nhận nhưng không có sự kiện ứng dụng bắt đầu; cần điều tra định tuyến, kết nối upstream hoặc độ đầy đủ của telemetry.
- Có 6 thao tác backend hoàn tất muộn sau khi client timeout. Chúng là thành công ở một chỉ số backend phù hợp, nhưng vẫn là thất bại đúng hạn theo góc nhìn người dùng.

Nếu định nghĩa SLI loại trừ 7 thao tác người dùng chủ động hủy trước khi gửi, mẫu số còn 993 thao tác. Chỉ 960 thao tác thành công đúng hạn, nên tỷ lệ thành công là khoảng 96,68%. Nếu hợp đồng SLO coi cả các thao tác hủy đó là kết quả cần tính, mẫu số là 1.000 và tỷ lệ là 96%. Cả hai cách tính có thể hợp lệ khi được định nghĩa trước; điều không hợp lệ là âm thầm bỏ 10 timeout hoặc 8 lỗi kết nối vì chúng không xuất hiện như request ứng dụng.

Ví dụ này cũng cho thấy không nên xem sáu thao tác backend hoàn tất muộn là sáu thao tác người dùng thành công. Cần kiểm tra dữ liệu đã ghi, cung cấp cách tra cứu trạng thái và bảo đảm retry cùng operation_id không tạo giao dịch trùng.

## 10. Những lỗi thiết kế phép đo thường gặp

- Chỉ đếm HTTP 2xx ở ứng dụng nên bỏ sót lỗi trước gateway và lỗi mất phản hồi.
- Chỉ đếm request đã hoàn tất, khiến request đang treo hoặc bị mất sự kiện kết thúc không xuất hiện trong mẫu số.
- Gộp timeout client, timeout gateway và timeout phụ thuộc thành một nhãn, làm mất thông tin về ranh giới xảy ra lỗi.
- Coi mọi HTTP 4xx là lỗi phía client dù một số mã có thể là kết quả nghiệp vụ hợp lệ hoặc lỗi do dịch vụ tạo ra.
- Coi mọi timeout là server không thực thi, dẫn đến retry gây ghi trùng hoặc sai trạng thái.
- Đếm retry như thao tác logic mới, khiến tỷ lệ và lưu lượng bị diễn giải sai.
- Dùng trace đã lấy mẫu làm nguồn đếm request đầy đủ.
- Không theo dõi request đang xử lý, sự kiện đến muộn, clock skew và lỗi của chính pipeline telemetry.
- Dùng nhãn metric có độ đa dạng cao như request_id, user_id hoặc URL đầy đủ, làm tăng chi phí và có thể khiến hệ thống metric quá tải.

Khi thấy chênh lệch giữa client và server, hãy kiểm tra định nghĩa và điểm đo trước, sau đó ghép ID và phân tích các trường hợp thiếu. Chỉ kết luận nguyên nhân sau khi có bằng chứng từ các lớp liên quan.

## 11. Checklist xác minh độ đầy đủ của phép đo

- [ ] Đã phân biệt thao tác logic, request và attempt; retry có định danh riêng.
- [ ] Client ghi nhận cả HTTP response lẫn lỗi DNS, kết nối, TLS, timeout và cancellation.
- [ ] Gateway ghi nhận request nhận vào, từ chối, chuyển tiếp, upstream timeout và client disconnect.
- [ ] Ứng dụng có sự kiện bắt đầu và kết thúc cho cả nhánh thành công, lỗi và hủy.
- [ ] operation_id, attempt_id và trace context được truyền qua các lớp theo quy ước nhất quán.
- [ ] Timeout được đo theo từng ranh giới; kết quả backend hoàn tất muộn được phân biệt với kết quả người dùng đúng hạn.
- [ ] Các tập ID được đối soát sau khoảng chờ telemetry; request chưa có kết quả cuối được theo dõi riêng.
- [ ] SLI nêu rõ mẫu số, thao tác hợp lệ, cách xử lý hủy, timeout, retry và kết quả chưa xác định.
- [ ] Trace sampling và log/metric drop được theo dõi riêng; trace không được dùng làm bộ đếm đầy đủ.
- [ ] Kịch bản lỗi xác nhận được cả khả năng phát hiện thiếu request và tính đúng đắn của dữ liệu nghiệp vụ sau retry.

Phép đo độ tin cậy chỉ đáng tin khi bao quát cả những thao tác không tạo ra phản hồi ở phía server. Kết hợp sự kiện từ client, gateway và ứng dụng, định danh từng attempt, đối soát các khoảng thiếu và định nghĩa SLI theo kết quả người dùng giúp phát hiện timeout hoặc lỗi client bị bỏ sót, đồng thời cung cấp bằng chứng đủ rõ để điều tra và cải thiện khả năng phục hồi.
