# Request đang xử lý trong lúc chuyển đổi

Khi một dịch vụ chuyển từ instance, node hoặc vùng đang hoạt động sang thành phần dự phòng, một số request có thể đã được nhận nhưng chưa hoàn tất. Request đang xử lý có thể nằm trong hàng đợi của server, đang chờ database, đã gửi lệnh đến dependency, đã commit dữ liệu nhưng chưa trả response, hoặc đang truyền dữ liệu qua một kết nối dài. Việc chuyển traffic mới sang đích dự phòng không tự động giải quyết những request cũ đang nằm trên đường xử lý.

Đây là một trong những tình huống dễ gây lỗi nhất khi failover. Client có thể thấy timeout dù thao tác đã commit; request có thể bị gửi lại và tạo side effect trùng; kết nối cũ có thể tiếp tục đến instance đã mất quyền phục vụ; hoặc request bị hủy giữa một workflow nhiều bước khiến trạng thái nghiệp vụ không rõ. Ngược lại, nếu hệ thống chờ mọi request hoàn tất trước khi chuyển đổi, thời gian gián đoạn có thể vượt RTO và một request bị treo có thể giữ cả quá trình chuyển đổi.

Kiểm thử độ tin cậy cần xác định rõ request đang xử lý được hoàn tất, hủy, tiếp tục hay retry như thế nào trong từng loại chuyển đổi. Bài học này trình bày vòng đời request, hành vi của client và load balancer, ranh giới commit, idempotency, connection draining, streaming, consistency, kịch bản kiểm thử và bằng chứng phục hồi. Mục tiêu là giữ kết quả nghiệp vụ đúng trong khi chuyển đổi và đưa dịch vụ trở lại SLI/SLO trong giới hạn đã đặt.

## 1. Request đang xử lý là gì?

Request đang xử lý (in-flight request) là request đã được một thành phần nhận hoặc bắt đầu xử lý nhưng chưa đạt trạng thái kết thúc theo hợp đồng. Request có thể đang ở bất kỳ giai đoạn nào:

1. Client đã gửi request nhưng chưa biết server có nhận hay không.
2. Load balancer đã chọn backend nhưng request chưa đến ứng dụng.
3. Ứng dụng đã nhận request và đang chờ slot trong thread pool hoặc connection pool.
4. Ứng dụng đang thực hiện logic, đọc/ghi database hoặc gọi dependency.
5. Side effect đã commit nhưng response chưa được gửi hoặc chưa đến client.
6. Server đã gửi response nhưng client chưa nhận đủ dữ liệu.
7. Request streaming vẫn giữ kết nối và truyền dữ liệu trong thời gian dài.

Không nên chỉ đếm request đang chạy trong process. Tại thời điểm failover, request có thể tồn tại trong client, proxy, load balancer, service mesh, application server, database hoặc dependency bên ngoài. Mỗi lớp có thể quan sát một trạng thái khác nhau.

### 1.1. Các trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Rủi ro khi chuyển đổi |
|---|---|---|
| Chưa gửi | Client chưa phát request | Không có side effect từ request này |
| Đang truyền | Request đang đi qua mạng | Có thể mất kết nối hoặc đến backend cũ |
| Đã nhận, chưa xử lý | Server đã nhận nhưng chưa bắt đầu logic | Có thể bị hủy hoặc đưa lại vào hàng đợi |
| Đang xử lý | Logic hoặc dependency đang chạy | Có thể bị ngắt giữa các bước |
| Đang commit | Transaction hoặc side effect đang được xác nhận | Kết quả có thể chưa rõ với client |
| Đã commit, chưa phản hồi | Side effect hoàn tất nhưng response chưa đến client | Retry có thể tạo duplicate nếu thiếu idempotency |
| Đang trả response | Server đã gửi một phần hoặc toàn bộ response | Client có thể chỉ nhận một phần |
| Hoàn tất | Client và server đã xác nhận kết quả theo hợp đồng | Không cần xử lý lại, trừ khi client gửi thao tác mới |

Đối với request ghi dữ liệu, ranh giới quan trọng nhất thường là commit của side effect. Đối với request đọc, rủi ro chủ yếu là mất response, đọc từ nguồn chưa đồng bộ hoặc trả dữ liệu từ một phiên bản khác. Với streaming, ranh giới hoàn tất có thể là toàn bộ luồng hoặc từng message/chunk theo giao thức.

## 2. Điều gì xảy ra khi failover giữa request?

Giả sử client gửi request đến instance A. Trong lúc A đang xử lý, hệ thống phát hiện A hoặc vùng chứa A gặp sự cố và chuyển traffic mới sang B. Request đã được A nhận không tự động chuyển sang B. Tùy thời điểm và kiến trúc, request có thể:

- Hoàn tất trên A nếu A vẫn hoạt động và được phép tiếp tục.
- Bị hủy khi A dừng hoặc mất kết nối.
- Bị timeout ở proxy hoặc client.
- Được retry đến B.
- Được xử lý lại bởi worker hoặc queue nếu công việc đã được chuyển sang dạng bất đồng bộ.
- Có side effect đã commit ở A nhưng trạng thái chưa được sao chép sang B.

Một request chỉ có thể được tiếp tục trên B nếu ứng dụng có cơ chế lưu trạng thái tiến trình và resume được thiết kế rõ ràng. Trong phần lớn API request-response, failover không phải là di chuyển stack thực thi từ process cũ sang process mới. Client thường phải nhận kết quả, retry an toàn hoặc truy vấn trạng thái bằng transaction ID.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant LB as Load balancer
    participant A as Instance A
    participant DB as Database
    participant B as Instance B
    C->>LB: Request R
    LB->>A: Forward R
    A->>DB: Thực hiện transaction
    Note over A,DB: Failover xảy ra trong lúc R đang xử lý
    LB->>B: Request mới được định tuyến sang B
    DB-->>A: Commit hoặc kết quả chưa rõ
    A--xC: Response có thể bị mất
    C->>LB: Retry R với cùng idempotency key
    LB->>B: Forward retry
    B->>DB: Tra cứu kết quả hoặc thực hiện an toàn
    DB-->>B: Kết quả nhất quán
    B-->>C: Trả kết quả của R
~~~

Sơ đồ minh họa một tình huống có thể xảy ra. Thực tế, A có thể bị fence trước khi commit, hoặc request có thể hoàn tất trước khi failover bắt đầu. Bài kiểm thử phải tạo được các điểm chuyển đổi khác nhau để kiểm tra từng kết quả.

## 3. Phân biệt chuyển traffic và xử lý request cũ

Chuyển traffic quyết định nơi nhận request mới. Xử lý request cũ quyết định số phận các request đã được nhận trước thời điểm chuyển đổi. Hai việc này cần có chính sách riêng.

| Hoạt động | Mục tiêu | Câu hỏi kiểm thử |
|---|---|---|
| Stop accepting new traffic | Ngừng đưa request mới vào instance sắp dừng | Router có ngừng chọn instance đúng thời điểm không? |
| Connection draining | Cho request trên kết nối hiện tại hoàn tất trong giới hạn | Request dài có được drain hay bị cắt? |
| In-flight handling | Hoàn tất, hủy hoặc lưu trạng thái request đã nhận | Có request bị treo hoặc mất kết quả không? |
| Traffic cutover | Đưa request mới đến đích failover | Client và proxy hội tụ trong bao lâu? |
| Retry/reconciliation | Xử lý request không rõ kết quả | Retry có tạo side effect trùng không? |
| Recovery verification | Xác nhận nghiệp vụ và dữ liệu ổn định | SLI và dữ liệu có trở lại mục tiêu không? |

Nếu chỉ kiểm tra load balancer đã chuyển sang B, bài test chưa chứng minh request đang chạy ở A được xử lý đúng. Ngược lại, drain request ở A thành công nhưng router vẫn gửi request mới đến A sau khi A mất quyền ghi cũng chưa an toàn.

## 4. Graceful draining khi chuyển đổi có kế hoạch

Trong rolling restart hoặc chuyển đổi có kế hoạch, instance thường có thể thực hiện graceful drain:

1. Đánh dấu instance không ready để router ngừng gửi request mới.
2. Chờ thay đổi readiness và routing có hiệu lực.
3. Ngừng nhận request mới trên listener hoặc connection mới.
4. Cho request đang xử lý hoàn tất trong shutdown deadline.
5. Hủy hoặc chuyển tiếp request vượt deadline theo hợp đồng.
6. Đóng connection và tài nguyên.
7. Dừng process.

Không phải mọi kiến trúc đều cho phép chờ tất cả request. Request streaming, long polling hoặc export lớn có thể kéo dài hơn thời gian shutdown được cấp. Cần đặt deadline rõ và thiết kế resume hoặc retry cho các thao tác dài.

### 4.1. Readiness trước khi drain

Readiness cần chuyển sang false trước khi instance dừng nhận traffic mới. Tuy nhiên, trạng thái readiness có thể cần thời gian để truyền qua service discovery, load balancer hoặc control plane. Trong khoảng hội tụ, request vẫn có thể đến instance cũ.

Đo thời gian từ khi readiness đổi đến request cuối cùng được định tuyến đến instance. Nếu hệ thống dùng nhiều lớp proxy, quan sát cả router bên ngoài và sidecar/service mesh. Không giả định một probe đổi trạng thái đồng nghĩa mọi client đã cập nhật.

### 4.2. Connection draining

Một connection keep-alive có thể mang nhiều request. HTTP/2 có thể có nhiều stream đồng thời trên cùng connection. Việc ngừng tạo connection mới không đồng nghĩa mọi stream đang mở đã hoàn tất.

Kiểm thử cần xem:

- Server có ngừng nhận stream mới trên connection cũ không?
- Proxy có gửi GOAWAY hoặc tín hiệu tương đương khi cần không?
- Request đang chạy có được tiếp tục trong drain window không?
- Connection bị đóng có tạo retry ở client hoặc proxy không?
- Request đã gửi một phần body có thể được tiếp tục hay phải gửi lại toàn bộ?

### 4.3. Shutdown deadline

Tổng thời gian drain phải nằm trong giới hạn shutdown của môi trường. Nếu deadline hết, process có thể bị buộc dừng. Cần đo thời gian request p95/p99, request dài nhất và số request bị hủy khi deadline kết thúc.

Một request bị hủy cần có kết quả rõ cho client. Với thao tác ghi, server có thể không biết client đã nhận response hay chưa; cần idempotency hoặc endpoint truy vấn trạng thái để xử lý trường hợp này.

## 5. Failover đột ngột và kết nối bị mất

Khi instance hoặc vùng bị lỗi đột ngột, graceful drain có thể không chạy. Request đang xử lý có thể mất kết nối ở bất kỳ điểm nào. Các lớp mạng có thể biểu hiện lỗi khác nhau:

- Connection reset hoặc connection refused.
- TCP timeout hoặc retransmission.
- HTTP 502/503/504 do proxy.
- gRPC UNAVAILABLE hoặc DEADLINE_EXCEEDED.
- Client timeout mà không nhận được HTTP response.
- Response body bị cắt giữa chừng.

Không nên coi mọi lỗi mạng là bằng chứng request chưa được xử lý. Server có thể đã nhận và commit trước khi đường trả response bị mất. Đây là trạng thái kết quả chưa xác định (ambiguous outcome).

### 5.1. Request chưa đến server

Nếu kết nối bị lỗi trước khi server nhận request, retry có thể an toàn hơn đối với thao tác chưa tạo side effect. Tuy nhiên, client thường không biết chắc request đã đến server hay chưa chỉ từ lỗi kết nối.

### 5.2. Request đã đến nhưng chưa commit

Nếu server dừng trước khi transaction commit, database có thể rollback transaction chưa hoàn tất. Retry có thể thực hiện lại thao tác, nhưng vẫn cần kiểm tra các side effect ngoài transaction local.

### 5.3. Commit thành công nhưng response bị mất

Đây là trường hợp nguy hiểm nhất với thao tác ghi. Client thấy timeout và retry, trong khi dữ liệu đã được commit. Nếu không có idempotency key hoặc cơ chế deduplication, retry có thể tạo đơn hàng, khoản thu hoặc lệnh hoàn tiền thứ hai.

### 5.4. Response một phần

Với response streaming hoặc file download, client có thể nhận một phần dữ liệu trước khi connection bị ngắt. Không nên tự động nối tiếp từ byte bất kỳ nếu nội dung có thể thay đổi hoặc server không hỗ trợ range/resume. Cần checksum, version hoặc cursor để xác minh phần đã nhận và phần còn lại.

## 6. Retry an toàn và idempotency

Retry là một phần của khả năng chịu lỗi, nhưng retry không tự làm thao tác trở nên an toàn. Cần phân biệt retry cùng một thao tác logic với gửi một thao tác mới.

### 6.1. Idempotency key

Client tạo một idempotency key ổn định cho thao tác logic và dùng lại key đó khi retry. Server lưu key cùng kết quả hoặc trạng thái xử lý để nhận diện request lặp.

Quy tắc thường cần xác định:

- Cùng key, cùng payload: trả lại kết quả hoặc trạng thái của thao tác ban đầu.
- Cùng key, payload khác: từ chối theo hợp đồng, thường là lỗi xung đột.
- Key mới: đại diện cho một thao tác logic mới.
- Key đang xử lý: trả trạng thái pending hoặc cho phép truy vấn, không chạy side effect song song.
- Key hết hạn: chính sách hết hạn phải dài hơn cửa sổ retry và đối soát cần thiết.

Ví dụ pseudocode:

~~~text
handle(request):
    key = request.idempotency_key

    existing = idempotency_store.find(key)
    if existing.completed:
        return existing.result
    if existing.in_progress:
        return pending_status(existing.operation_id)

    claim = idempotency_store.claim(key, request.payload_hash)
    if claim.conflict:
        return conflict

    result = execute_business_operation(request)
    persist_result_and_mark_completed(key, result)
    return result
~~~

Đây là luồng khái niệm. Trong triển khai thật, claim, side effect và lưu kết quả cần có ranh giới nhất quán phù hợp. Nếu idempotency record và side effect nằm ở hai hệ thống khác nhau, cần outbox, transaction, saga hoặc cơ chế đối soát để xử lý khoảng lỗi giữa hai lần ghi.

### 6.2. Phân loại thao tác trước khi retry

| Loại thao tác | Retry tự động | Điều kiện |
|---|---|---|
| GET đọc dữ liệu | Thường có thể | Kết quả có thể thay đổi theo replica/version; deadline và consistency vẫn cần rõ |
| PUT đặt trạng thái theo giá trị | Có thể | Thao tác thật sự idempotent theo hợp đồng |
| POST tạo giao dịch | Không nên retry mù | Cần idempotency key hoặc tra cứu trạng thái |
| Gửi thanh toán/hoàn tiền | Không retry mù | Provider hỗ trợ idempotency hoặc có transaction lookup |
| Upload body lớn | Có điều kiện | Hỗ trợ resumable upload, checksum và upload ID |
| Streaming command | Thường cần logic riêng | Có sequence/cursor và deduplication |

### 6.3. Backoff, jitter và retry budget

Khi nhiều client retry cùng lúc sau failover, tải có thể dồn vào đích mới và tạo retry storm. Dùng exponential backoff có giới hạn, jitter và retry budget để phân tán request và giới hạn tổng số attempt.

Retry policy cần xác định:

- Lỗi nào có thể retry và lỗi nào không.
- Số attempt tối đa.
- Backoff tối thiểu/tối đa.
- Deadline tổng thể của request.
- Jitter để tránh đồng bộ nhiều client.
- Retry budget theo client, service hoặc dependency.
- Cách truyền idempotency key và correlation ID qua mọi attempt.

Không để mỗi lớp proxy, client, service và SDK retry độc lập mà không có ngân sách chung. Nhiều lớp retry có thể nhân số attempt lên rất nhanh.

## 7. Deadline, timeout và kết quả chưa xác định

Request cần deadline tổng thể để giới hạn thời gian sử dụng tài nguyên. Timeout ở từng dependency phải nằm trong deadline đó và để lại thời gian cho xử lý lỗi hoặc trả response.

Ví dụ, một API có deadline 3 giây có thể phân bổ 500 ms cho đọc dữ liệu, 1,5 giây cho dependency thanh toán và phần còn lại cho xử lý cùng response. Đây chỉ là ví dụ; timeout cần dựa trên SLO và phân phối latency thực tế.

Khi failover xảy ra, request có thể hết deadline trước khi client nhận được kết quả. Server nên phân biệt:

- Thao tác chắc chắn chưa bắt đầu.
- Thao tác chắc chắn đã thất bại và rollback.
- Thao tác đã hoàn tất.
- Thao tác chưa xác định được kết quả và cần tra cứu.

Không biến mọi timeout thành trạng thái thất bại cuối cùng. Với giao dịch tài chính hoặc đơn hàng, trạng thái unknown/pending có thể cần đối soát với provider hoặc nguồn dữ liệu chuẩn.

## 8. Transaction và tính nhất quán trong lúc chuyển đổi

Failover có thể xảy ra khi request đang giữ transaction hoặc khi các bước của workflow nằm trên nhiều hệ thống. Cần phân biệt transaction local với distributed workflow.

### 8.1. Transaction database

Nếu connection bị đóng trước commit, database thường rollback transaction chưa commit. Nếu commit đã thành công nhưng response commit bị mất, client không biết kết quả. Dùng transaction ID hoặc idempotency key để tra cứu trạng thái.

### 8.2. Outbox và message

Nếu request ghi business data rồi phát message, outbox pattern giúp lưu thay đổi nghiệp vụ và event trong cùng transaction local. Dispatcher có thể gửi event sau khi process mới khởi động. Consumer cần idempotency vì message có thể được giao lại.

### 8.3. Saga và side effect bên ngoài

Nếu request gọi nhiều hệ thống, không thể giả định rollback một database sẽ đảo ngược side effect ở provider. Cần saga, trạng thái pending, thao tác bù trừ hoặc reconciliation. Kiểm thử failover phải dừng ở nhiều bước để xác minh workflow không bị bỏ dở.

### 8.4. Đọc từ replica sau failover

Request đọc ngay sau chuyển đổi có thể đến replica chưa catch-up hoặc cache còn giữ version cũ. Nếu API yêu cầu read-your-writes, cần định tuyến đọc đến nguồn đáp ứng consistency hoặc truyền version/commit token để chờ dữ liệu hội tụ.

Không chỉ kiểm tra HTTP 200. Đối chiếu version, sequence hoặc transaction ID để xác nhận response không lùi về trạng thái cũ.

## 9. Routing, DNS và kết nối client

Sau khi failover, các client không nhất thiết chuyển sang đích mới cùng lúc. Có thể tồn tại:

- DNS cache với TTL chưa hết.
- Connection pool giữ kết nối đến backend cũ.
- HTTP keep-alive hoặc HTTP/2 connection còn mở.
- Service mesh sidecar có trạng thái endpoint cũ.
- Client-side discovery chưa cập nhật.
- Session affinity giữ client ở instance cũ.
- Proxy retry request đến backend khác mà không biết side effect đã xảy ra.

Đo thời gian hội tụ từ lúc đích mới ready đến khi request mới thực sự được xử lý ở đích mới. Theo dõi cả request đến backend cũ sau cutover và thời gian kết nối cũ được đóng.

### 9.1. DNS TTL

DNS TTL chỉ là một yếu tố trong thời gian chuyển đổi. Resolver, runtime và connection pool có thể cache lâu hơn hoặc áp dụng quy tắc riêng. Không kết luận failover nhanh chỉ từ việc cập nhật DNS record thành công.

### 9.2. Session affinity

Sticky session có thể giữ người dùng ở instance cũ. Nếu session state chỉ nằm trong memory process, restart có thể làm mất session. Cần kiểm thử session externalized, cookie/token stateless hoặc cơ chế chuyển session phù hợp.

### 9.3. Proxy retry

Proxy có thể tự retry khi backend reset connection. Với request ghi, proxy không phải lúc nào cũng biết backend đã commit hay chưa. Chỉ bật retry tự động cho phương thức và trường hợp có thể retry an toàn; truyền idempotency key qua proxy và xác minh không có side effect trùng.

## 10. Các loại request có hành vi đặc biệt

### 10.1. Request đọc

Request đọc thường dễ retry hơn request ghi, nhưng kết quả có thể khác nếu đích failover đọc từ replica chưa đồng bộ. Cần xác định consistency requirement: eventual, read-your-writes, monotonic reads hay strong consistency.

### 10.2. Request ghi

Request ghi cần ranh giới commit, idempotency và tra cứu trạng thái. Kiểm thử cả trường hợp commit trước failover, commit trong lúc failover và rollback sau khi failover bắt đầu.

### 10.3. Upload và download

Upload có thể gửi body một phần khi connection bị ngắt. Cần upload ID, chunk index, checksum và khả năng resume. Download cần range request hoặc cursor nếu hỗ trợ; nếu không, client phải bắt đầu lại và xác minh version nội dung.

### 10.4. Streaming và WebSocket

Streaming response, server-sent events và WebSocket giữ kết nối lâu. Failover có thể làm kết nối mất dù dịch vụ mới đã sẵn sàng. Cần quy định client reconnect, cursor/sequence để resume, deduplication và cách phát hiện gap.

### 10.5. gRPC

gRPC dùng HTTP/2 và có deadline, status code cùng retry policy riêng. Một stream bị ngắt không đồng nghĩa server chưa xử lý message cuối. Với streaming RPC, cần sequence number, ack ở tầng ứng dụng hoặc cơ chế resume để tránh mất/lặp message.

### 10.6. Long polling

Long polling có thể giữ request đến khi có dữ liệu hoặc hết timeout. Khi drain, server có thể đóng request để client tạo poll mới. Cần giới hạn reconnect và tránh tất cả client đồng bộ poll lại cùng lúc.

## 11. Thiết kế kịch bản kiểm thử request đang xử lý

Một bài test tốt cần tạo được request có thể nhận diện và chủ động đặt failover ở các điểm xử lý khác nhau.

| Kịch bản | Thời điểm failover | Điều cần xác minh |
|---|---|---|
| Request chưa đến backend | Sau khi client gửi nhưng trước khi backend nhận | Retry không tạo trạng thái sai |
| Request đã nhận, chưa xử lý | Trong hàng đợi server | Request bị hủy hoặc tiếp tục theo hợp đồng |
| Request đang đọc | Trong lúc query chạy | Timeout, retry và consistency của kết quả |
| Request đang ghi trước commit | Trước transaction commit | Rollback hoặc hoàn tất nhất quán |
| Request ghi sau commit | Sau commit, trước response | Retry trả lại kết quả cũ, không duplicate |
| Request gọi provider | Sau khi provider nhận lệnh nhưng response chậm | Tra cứu trạng thái và idempotency |
| Request streaming | Khi đang gửi/nhận nhiều chunk | Reconnect/resume, sequence và checksum |
| Request dài | Giữa các bước workflow | Job/checkpoint tiếp tục an toàn |
| Nhiều request đồng thời | Trong rolling hoặc regional failover | Capacity, queue, retry storm và SLI |

### 11.1. Chuẩn bị workload

Tạo một tập request có:

- Request ID và correlation ID duy nhất.
- Idempotency key cho thao tác có side effect.
- Loại operation và payload class.
- Timestamp client gửi, server nhận và dependency bắt đầu.
- Trạng thái kỳ vọng và thời hạn hoàn tất.
- Dữ liệu có thể đối soát sau khi chuyển đổi.

Giữ một phần request ngắn, một phần request dài và một phần request ghi để kiểm tra các ranh giới khác nhau. Tải phải đủ đại diện nhưng nằm trong giới hạn an toàn của môi trường thử.

### 11.2. Chọn điểm kích hoạt failover

Không dùng sleep ngẫu nhiên làm cách duy nhất để canh thời điểm. Có thể dùng test hook, barrier hoặc stub dependency để giữ request tại một bước xác định. Sau khi xác nhận request đang ở đúng trạng thái, kích hoạt failover và ghi timestamp.

### 11.3. Chạy lặp lại

Lặp lại mỗi điểm dừng nhiều lần để phát hiện race condition. Giữ profile, seed và cấu hình tương đương; lưu lần chạy thất bại cùng lần chạy thành công. Nếu thời gian xử lý hoặc replication lag thay đổi, ghi lại điều kiện thực tế.

## 12. Tiêu chí đạt cho request đang xử lý

Tiêu chí cần được đặt trước khi chạy và phù hợp với loại request.

| Thuộc tính | Tiêu chí ví dụ |
|---|---|
| Kết quả nghiệp vụ | Mỗi request logic có đúng một kết quả cuối hợp lệ |
| Side effect | Không tạo giao dịch, khoản thu hoặc event trùng ngoài hợp đồng |
| Retry | Cùng idempotency key không tạo thao tác mới |
| Request chưa rõ | Có trạng thái pending/unknown và cách tra cứu |
| Connection | Request mới hội tụ sang đích mới trong thời hạn |
| In-flight | Request được drain, hủy hoặc retry theo chính sách đã định |
| Consistency | Read-after-write không lùi version ngoài giới hạn |
| Latency | p95/p99 và timeout rate trở lại mục tiêu |
| Capacity | Đích mới xử lý được request hiện tại cộng tải retry hợp lý |
| Recovery | Backlog và giao dịch pending được xử lý trong thời hạn |

Không yêu cầu mọi request cũ phải hoàn tất nếu hợp đồng cho phép hủy và retry an toàn. Điều bắt buộc là không có kết quả mơ hồ bị xem như thành công hoặc thất bại một cách tùy tiện.

## 13. Đo thời gian và ảnh hưởng đến RTO/SLO

Ghi riêng các mốc:

| Mốc | Ý nghĩa |
|---|---|
| T_send | Client bắt đầu gửi request |
| T_receive | Backend nhận request |
| T_start | Logic xử lý bắt đầu |
| T_commit | Side effect hoặc transaction được commit |
| T_response | Server gửi response |
| T_client | Client nhận đủ response |
| T_fault | Fault hoặc failover bắt đầu |
| T_cutover | Router bắt đầu chuyển request mới sang đích mới |
| T_new_ready | Đích mới sẵn sàng nhận traffic |
| T_first_success | Request đầu tiên thành công ở đích mới |
| T_stable | SLI ổn định trong cửa sổ đã định nghĩa |
| T_reconcile | Request có kết quả chưa rõ được đối soát xong |

Đối với một request đơn lẻ:

\[
\text{Client observed latency} = T_{client} - T_{send}
\]

Đối với phục hồi dịch vụ:

\[
\text{Service recovery time} = T_{stable} - T_{impact}
\]

Không dùng T_cutover hoặc T_new_ready làm thời điểm phục hồi nếu request đầu cuối vẫn thất bại. Với request ghi có trạng thái unknown, cần báo cáo thời gian đến T_reconcile riêng.

Theo dõi:

- Số request in-flight tại thời điểm fault.
- Số request hoàn tất, timeout, reset và retry.
- Số thao tác logic có nhiều attempt.
- Số request có kết quả unknown.
- p50/p95/p99 trong và sau chuyển đổi.
- Error budget/burn rate của SLI liên quan.
- Thời gian hội tụ routing và connection.
- Số side effect duplicate hoặc dữ liệu cần đối soát.

## 14. Quan sát và liên kết bằng chứng

Metrics cho biết phạm vi ảnh hưởng; logs và traces giúp xác định request đã đi qua những bước nào. Cần dùng correlation ID và idempotency key nhất quán qua client, proxy, application và dependency.

Các metric hữu ích:

- In-flight request theo service/route.
- Request success/error/timeout và connection reset.
- Retry attempt count và retry budget consumed.
- Request duration histogram.
- Connection pool active, idle và wait time.
- Load balancer backend selection và connection drain.
- Database transaction commit/rollback.
- Dependency call latency và outcome.
- Idempotency record state.
- Queue delivery, ack, redelivery và lag.
- Readiness transition, restart và instance lifecycle.

### 14.1. Log cần ghi gì?

Log nên có request ID, correlation ID, attempt number, idempotency key đã được bảo vệ phù hợp, instance ID, trạng thái xử lý và mốc commit. Không ghi secret, token hoặc payload nhạy cảm đầy đủ chỉ để phục vụ kiểm thử.

Một sự kiện ghi nhận request timeout không đủ cho biết side effect đã commit chưa. Cần đối chiếu với database, provider sandbox hoặc event log.

### 14.2. Trace xuyên qua failover

Trace có thể bị đứt khi process cũ dừng. Client retry nên tạo span mới nhưng giữ liên kết với trace hoặc operation ID ban đầu nếu nền tảng hỗ trợ. Nhờ đó có thể hiểu nhiều attempt là một thao tác logic.

Đừng giả định trace bị mất nghĩa là request không xảy ra. Bằng chứng ở database, broker hoặc provider có thể vẫn xác nhận side effect.

## 15. Ví dụ hoàn chỉnh: checkout đang chờ cổng thanh toán

Giả sử client gửi yêu cầu checkout. API tạo transaction, gọi payment provider và cập nhật trạng thái đơn hàng. Trong lúc provider đã nhận yêu cầu nhưng response chậm, vùng API đang hoạt động gặp lỗi và traffic chuyển sang vùng dự phòng.

### 15.1. Thiết kế trước thử nghiệm

- Mỗi checkout có order ID, transaction ID và idempotency key.
- Payment stub hỗ trợ nhận lệnh rồi trì hoãn response.
- Database ghi trạng thái payment pending và có thể tra cứu.
- API ở vùng dự phòng dùng cùng cơ chế idempotency.
- Workload có cả request đọc và ghi.
- Log, trace, provider event và database record có thể nối bằng ID.

### 15.2. Tạo tình huống

1. Client gửi checkout với idempotency key K.
2. API vùng A nhận request và gọi payment stub.
3. Stub ghi nhận giao dịch nhưng chưa trả response.
4. Xác nhận request đang in-flight và provider đã nhận lệnh.
5. Kích hoạt failover, fence hoặc ngắt vùng A theo kịch bản.
6. Client nhận timeout/reset và retry cùng key K đến vùng B.
7. Vùng B tra cứu trạng thái K thay vì tạo thanh toán mới.
8. Provider trả trạng thái giao dịch đã nhận trước đó.
9. API cập nhật order state và trả kết quả nhất quán.

### 15.3. Đối soát

Kiểm tra:

- Chỉ có một payment transaction cho key K.
- Order ID liên kết đúng transaction ID.
- Outbox/event được phát đúng số lần theo hợp đồng.
- Client cuối cùng nhận trạng thái đã xác minh.
- Không có đơn hàng bị đánh dấu paid khi provider chưa xác nhận.
- Không có giao dịch pending bị bỏ quên.

### 15.4. Tiêu chí đạt minh họa

- Request có thể timeout nhưng không tạo khoản thanh toán trùng.
- Retry cùng key trả lại kết quả hoặc trạng thái của thao tác ban đầu.
- Request mới được định tuyến sang vùng B trong thời hạn.
- SLI checkout phục hồi trong RTO đã đặt.
- Giao dịch unknown được đối soát trong thời hạn nghiệp vụ.
- Log, trace và transaction evidence cho phép tái hiện timeline.

## 16. Ví dụ: request đọc trong lúc database failover

Một client đọc trạng thái đơn hàng từ API. API truy vấn replica tại vùng A. Trong lúc query đang chạy, database chuyển primary sang vùng B.

Có thể xảy ra:

- Query bị connection reset trước khi trả kết quả.
- Query đọc từ replica cũ trả trạng thái trước giao dịch mới nhất.
- Client retry đến vùng B và nhận dữ liệu mới hơn.
- Request đầu tiên hoàn tất nhưng response đến sau request retry, làm client áp dụng kết quả cũ sau kết quả mới.

Để kiểm thử, dùng version hoặc sequence của trạng thái đơn. Client hoặc API cần bảo đảm kết quả cũ không ghi đè trạng thái mới hơn nếu response đến sai thứ tự. Nếu hợp đồng yêu cầu read-your-writes, định tuyến đến nguồn nhất quán hoặc truyền version token.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Nghĩ request tự chuyển từ process cũ sang mới | Request cũ bị mất hoặc trạng thái không rõ | Định nghĩa hoàn tất, hủy, retry hoặc resume |
| Retry mọi timeout | Side effect có thể bị thực hiện nhiều lần | Dùng idempotency và tra cứu trạng thái |
| Chỉ kiểm tra routing request mới | Bỏ sót request in-flight | Tạo request giữ ở nhiều điểm xử lý |
| Ngừng nhận connection nhưng bỏ qua stream đang mở | Request HTTP/2 hoặc streaming bị cắt | Drain stream và kiểm tra giao thức |
| Chỉ đo HTTP status | Không biết transaction đã commit chưa | Đối soát transaction và side effect |
| Retry ở nhiều lớp không có budget | Retry storm và quá tải đích mới | Có một chính sách retry thống nhất |
| Chuyển sang replica chưa catch-up | Request đọc trả dữ liệu cũ | Kiểm tra version, lag và consistency |
| Không ghi correlation ID qua retry | Không nối được các attempt | Giữ operation ID và liên kết trace |
| Coi response một phần là hoàn tất | Client dùng dữ liệu thiếu | Checksum, cursor hoặc resume protocol |
| Kết thúc test khi request mới thành công | Giao dịch unknown còn tồn đọng | Đối soát đến khi recovery complete |

## 18. Checklist trước khi kết luận

- [ ] Đã định nghĩa request in-flight theo từng giai đoạn.
- [ ] Workload có request ngắn, dài, đọc, ghi và dependency call phù hợp.
- [ ] Readiness và routing được kiểm tra trước khi drain.
- [ ] Connection keep-alive, HTTP/2 stream và session affinity được xem xét.
- [ ] Graceful drain có deadline và chính sách cho request còn lại.
- [ ] Forced failover được thử ở các điểm trước/sau commit.
- [ ] Timeout được phân biệt với kết quả nghiệp vụ thất bại.
- [ ] Thao tác có side effect dùng idempotency key hoặc cơ chế tương đương.
- [ ] Retry có backoff, jitter, giới hạn attempt và retry budget.
- [ ] Request pending/unknown có cơ chế tra cứu và reconciliation.
- [ ] Queue, transaction, outbox và side effect được đối soát.
- [ ] Request đọc đáp ứng consistency requirement sau chuyển đổi.
- [ ] Streaming/upload/download có quy tắc resume hoặc restart rõ.
- [ ] Đã đo in-flight, timeout, retry, latency, routing convergence và RTO.
- [ ] SLI/SLO ổn định và không còn giao dịch chưa được xử lý.
- [ ] Bằng chứng metrics, logs, traces và dữ liệu được lưu theo experiment ID.

Request đang xử lý trong lúc chuyển đổi cần được quản lý như một phần của quy trình failover. Chuyển traffic mới chỉ giải quyết đường đi tiếp theo; các request cũ vẫn cần được hoàn tất, hủy hoặc retry theo hợp đồng. Với thao tác ghi, idempotency và đối soát xử lý trạng thái commit chưa rõ; với thao tác đọc, consistency và thứ tự response cần được kiểm tra; với kết nối dài, drain hoặc resume phải có quy tắc cụ thể. Chỉ khi request có kết quả nghiệp vụ đúng, không phát sinh side effect trùng và SLI/SLO phục hồi trong thời hạn, bài kiểm thử mới chứng minh được chuyển đổi an toàn.
