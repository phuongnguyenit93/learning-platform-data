# Timeout, retry và nguy cơ nhân đôi yêu cầu khi chuyển phiên bản

Trong một lần triển khai rolling hoặc canary, phiên bản cũ và phiên bản mới thường cùng phục vụ lưu lượng trong một khoảng thời gian. Client, API gateway, load balancer và service có thể áp dụng timeout hoặc retry độc lập. Nếu backend đã thực hiện xong thao tác nhưng phản hồi bị mất trên đường về, tầng phía trước có thể gửi lại yêu cầu đến một instance khác. Khi instance mới xử lý lần gửi lại như một thao tác mới, hệ thống có thể tạo đơn hàng trùng, thu tiền hai lần hoặc phát cùng một sự kiện nhiều lần.

Vấn đề cốt lõi là **timeout chỉ cho biết bên gọi chưa nhận được kết quả đúng hạn; nó không chứng minh thao tác ở phía nhận chưa xảy ra**. Trong lúc chuyển phiên bản, rủi ro tăng lên vì các instance khác version cùng nhận retry, có thể dùng cấu hình, schema hoặc cơ chế xử lý khác nhau.

Một quy trình triển khai an toàn cần xác định rõ timeout ở từng tầng, chính sách retry, hợp đồng idempotency và khả năng tương thích giữa các phiên bản. Đội ngũ cũng cần kiểm thử tình huống phản hồi bị mất sau khi side effect đã được commit, rồi đối soát dữ liệu sau rollout.

## 1. Timeout ở tầng mạng không xác định kết quả nghiệp vụ

Một request đi qua nhiều thành phần trước khi đến ứng dụng:

```text
Client
  -> DNS / TCP / TLS
  -> CDN hoặc API Gateway
  -> Load Balancer / Ingress
  -> Service instance
  -> Database / Broker / External API
```

Mỗi thành phần có thể đặt timeout riêng. Client có thể ngừng chờ trước khi gateway hết thời gian; gateway có thể đóng kết nối trong khi backend vẫn chạy; backend có thể chờ database lâu hơn thời gian còn lại của request.

Cần phân biệt các loại timeout:

- **Connection timeout:** không thiết lập được kết nối đến đích trong thời hạn. Nếu chưa gửi request body hoặc chưa chuyển request đến ứng dụng, khả năng thao tác đã được thực hiện thường thấp hơn, nhưng cần xem chính xác thời điểm lỗi.
- **TLS handshake timeout:** không hoàn tất thương lượng TLS. Thông thường request ứng dụng chưa được xử lý, nhưng cần phân biệt lỗi handshake với lỗi sau khi kết nối đã được thiết lập.
- **Request/write timeout:** không gửi được request hoặc request body đầy đủ đến upstream. Một phần dữ liệu có thể đã được truyền; không nên mặc định mọi trường hợp đều an toàn để gửi lại.
- **Response/read timeout:** request có thể đã đến backend và được xử lý, nhưng bên gọi không nhận được response trong thời hạn.
- **Idle timeout:** kết nối không có dữ liệu trong một khoảng thời gian. Với stream hoặc kết nối dài hạn, timeout có thể xảy ra dù ứng dụng vẫn đang xử lý.
- **Overall deadline:** giới hạn tổng thời gian cho toàn bộ hành trình, kể cả các lần gọi dependency và retry.

Timeout ở tầng mạng và trạng thái nghiệp vụ là hai thông tin khác nhau. Ví dụ, gateway trả 504 Gateway Timeout vì backend không phản hồi đúng hạn. Backend có thể đã commit transaction trước khi gateway đóng kết nối. Nếu client gửi lại một POST tạo thanh toán, thao tác có thể được thực hiện lần thứ hai.

Vì vậy, khi nhận timeout, hệ thống nên biểu diễn kết quả là **chưa xác định** nếu không có bằng chứng rằng thao tác đã thất bại hoặc chưa bắt đầu. Client cần một cách tra cứu kết quả hoặc gửi lại cùng một ý định với định danh idempotency ổn định.

## 2. Retry có thể được kích hoạt ở nhiều tầng

Retry thường được triển khai tại client SDK, ứng dụng, API gateway, service mesh, load balancer hoặc message consumer. Mỗi tầng có thể có lý do riêng để thử lại, nhưng khi không phối hợp, số lần thực thi thực tế có thể tăng nhanh.

Ví dụ, client thử 3 lần, gateway thử 2 lần cho mỗi request và service thử dependency 3 lần. Trong trường hợp xấu, một yêu cầu ban đầu có thể tạo ra nhiều lần gọi downstream. Nếu các tầng không chia sẻ deadline và retry budget, hệ thống có thể tạo tải lớn đúng lúc dependency đang suy giảm.

Các cơ chế retry phổ biến:

- **Client retry:** ứng dụng phía người dùng hoặc SDK gửi lại request khi gặp lỗi được xem là tạm thời.
- **Gateway/proxy retry:** gateway hoặc service mesh chuyển request sang upstream khác khi kết nối lỗi hoặc nhận một số mã phản hồi.
- **Application retry:** service gọi lại database, broker hoặc API bên ngoài.
- **Queue redelivery:** broker giao lại message khi consumer không xác nhận đúng hạn hoặc mất kết nối.

Retry ở tầng mạng có thể xảy ra mà ứng dụng không biết. Một POST có thể đến backend lần đầu, được xử lý và commit, nhưng proxy không nhận được response. Proxy gửi lại POST đến instance khác. Nếu hai instance không dùng chung cơ chế deduplication, chúng có thể cùng thực hiện side effect.

Cần lập bản đồ retry theo từng hop:

| Tầng | Điều kiện retry | Rủi ro cần kiểm soát |
|---|---|---|
| Client/SDK | Timeout, connection reset hoặc lỗi tạm thời | Người dùng gửi lại thao tác đã hoàn tất |
| API Gateway | Upstream timeout, 502/503 hoặc connection failure | Backend có thể đã thực hiện request trước |
| Service mesh | Kết nối upstream lỗi hoặc retry policy khớp | Nhiều lần gọi làm tăng tải và side effect |
| Application | Dependency timeout hoặc lỗi tạm thời | Retry lồng nhau và kéo dài deadline |
| Message broker | Consumer không ack hoặc lease hết hạn | Message được giao lại sau khi side effect đã commit |

Không bật retry cho mọi request theo một chính sách chung. Cần biết phương thức, semantics của thao tác, khả năng deduplicate và điều kiện lỗi cụ thể.

## 3. Phân loại lỗi trước khi retry

Không phải mọi lỗi đều có thể giải quyết bằng cách gửi lại. Chính sách retry nên dựa trên loại lỗi và mức độ chắc chắn về việc request đã được thực thi.

| Tình huống | Hành động thường phù hợp | Lưu ý |
|---|---|---|
| DNS lookup thất bại tạm thời | Retry có giới hạn | Kiểm tra resolver và deadline |
| Không thiết lập được TCP connection | Có thể retry sang endpoint phù hợp | Xác minh request chưa được gửi |
| Connection reset sau khi gửi request | Kết quả có thể chưa xác định | Chỉ retry an toàn khi thao tác idempotent |
| HTTP 429 Too Many Requests | Tôn trọng Retry-After và backoff | Không vượt giới hạn rate |
| HTTP 502 Bad Gateway | Có thể retry theo policy | Upstream có thể đã nhận request |
| HTTP 503 Service Unavailable | Có thể retry có giới hạn | Tránh retry storm khi toàn bộ backend đang quá tải |
| HTTP 504 Gateway Timeout | Kết quả upstream chưa xác định | Backend có thể đã commit |
| HTTP 400/401/403 | Thường không retry tự động | Cần sửa request hoặc quyền |
| HTTP 409 Conflict | Xử lý theo semantics nghiệp vụ | Có thể cần đọc trạng thái hiện tại |
| HTTP 500 Internal Server Error | Không tự động coi là an toàn | Lỗi có thể xảy ra sau khi side effect đã commit |

Mã HTTP chỉ cung cấp thông tin về phản hồi mà một tầng trả về. Nó không nhất thiết cho biết các tầng phía sau đã làm gì. Ví dụ, 502 có thể do proxy không nhận được response hợp lệ từ upstream sau khi upstream đã ghi dữ liệu.

Với request không idempotent, cần một trong các điều kiện sau trước khi retry: có thể chứng minh request chưa đến nơi thực thi; server hỗ trợ idempotency key; hoặc có API tra cứu trạng thái để xác định kết quả trước khi gửi lại.

## 4. Phương thức HTTP và semantics của thao tác

HTTP định nghĩa một số phương thức có semantics idempotent, nhưng điều đó không có nghĩa mọi API dùng phương thức đó đều được triển khai đúng semantics.

- **GET, HEAD:** được thiết kế để đọc, không tạo thay đổi nghiệp vụ. Nếu hệ thống gắn side effect vào GET, retry có thể gây hành vi ngoài dự kiến.
- **PUT:** thường thay thế hoặc đặt trạng thái của một tài nguyên theo cách idempotent. Gửi cùng một PUT nhiều lần nên tạo cùng trạng thái cuối.
- **DELETE:** thường idempotent về trạng thái tài nguyên, dù response giữa lần đầu và lần sau có thể khác nhau.
- **POST:** thường dùng để tạo tài nguyên hoặc thực hiện hành động; không tự idempotent.
- **PATCH:** semantics phụ thuộc phép cập nhật. Đặt một trường thành giá trị cố định có thể idempotent; tăng số lượng thêm một đơn vị thì không.

Ví dụ, `PUT /accounts/42/status` với payload đặt trạng thái thành `suspended` có thể được gửi lại mà không tạo thêm lần thay đổi. Nhưng `POST /payments` có thể tạo giao dịch mới ở mỗi lần gọi.

Không nên chỉ dựa vào HTTP method để quyết định retry. Cần xem hợp đồng API và side effect thực tế. Một API dùng POST có thể hỗ trợ idempotency key; một API dùng PUT vẫn có thể phát sự kiện lặp nếu phần xử lý phía sau không được thiết kế đúng.

## 5. Idempotency key ngăn tạo trùng cùng một ý định

Idempotency key là định danh do client tạo cho một ý định nghiệp vụ cụ thể. Mọi lần gửi lại cùng ý định phải dùng lại cùng key.

Ví dụ:

~~~http
POST /payments
Idempotency-Key: pay-intent-7f92d1
Content-Type: application/json

{
  "orderId": "order-1042",
  "amount": 125000,
  "currency": "VND"
}
~~~

Server lưu key cùng dấu vân tay request và trạng thái xử lý. Khi nhận request có key đã tồn tại:

- Nếu payload khớp và thao tác đã hoàn tất, trả lại kết quả đã lưu.
- Nếu thao tác đang xử lý, trả trạng thái đang xử lý hoặc hướng dẫn client tra cứu lại.
- Nếu key được dùng với payload khác, từ chối theo hợp đồng API.
- Nếu thao tác thất bại trước khi tạo side effect, xử lý lại theo chính sách đã định.

Idempotency key cần đáp ứng một số yêu cầu:

1. **Ổn định qua retry:** client không tạo key mới mỗi lần timeout.
2. **Phạm vi rõ ràng:** key được phân vùng theo tenant, tài khoản hoặc loại thao tác nếu cần tránh va chạm giữa các client.
3. **Lưu trữ bền vững:** record key và kết quả không chỉ nằm trong bộ nhớ của một instance.
4. **Ghi nhận nguyên tử:** việc nhận key và bắt đầu thao tác cần được phối hợp để hai instance không đồng thời xử lý như hai yêu cầu mới.
5. **Kiểm tra payload:** cùng key nhưng payload khác phải được phát hiện.
6. **Thời hạn lưu phù hợp:** record không bị xóa trước khi client hoặc hệ thống có thể retry hợp lệ.
7. **Bảo vệ thông tin:** không lưu hoặc log payload nhạy cảm vượt nhu cầu.

Một ví dụ bảng lưu trữ:

~~~sql
CREATE TABLE idempotency_records (
    tenant_id       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash    VARCHAR(128) NOT NULL,
    status          VARCHAR(30) NOT NULL,
    response_code   INTEGER,
    response_body   TEXT,
    created_at      TIMESTAMP NOT NULL,
    expires_at      TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
~~~

Đây là cấu trúc minh họa. Cách lưu response, trạng thái và thời hạn cần phù hợp với chính sách dữ liệu của ứng dụng. Unique constraint trên phạm vi key giúp ngăn hai instance cùng tạo record mới cho một key; logic xử lý vẫn phải quản lý transaction và trạng thái đang thực thi đúng cách.

## 6. Điều gì thay đổi khi phiên bản cũ và mới cùng nhận traffic?

Trong rolling deployment hoặc canary, hai phiên bản có thể cùng phục vụ một API. Một retry có thể đến instance cũ ở lần đầu và instance mới ở lần sau.

Nếu hai phiên bản có logic idempotency khác nhau, nguy cơ nhân đôi tăng lên. Ví dụ:

- Phiên bản cũ lưu idempotency key trong bộ nhớ local.
- Phiên bản mới lưu key trong database dùng chung.
- Lần đầu request đến phiên bản cũ và hoàn tất side effect.
- Response bị mất; retry được định tuyến đến phiên bản mới.
- Phiên bản mới không thấy key local của phiên bản cũ và thực hiện side effect lần nữa.

Ngay cả khi cả hai phiên bản đều dùng database, schema hoặc cách chuẩn hóa request khác nhau cũng có thể khiến cùng key được xem là hai yêu cầu khác nhau.

Trong giai đoạn version overlap, cần bảo đảm:

- Các phiên bản dùng cùng một namespace hoặc quy tắc xác định idempotency key.
- Record key được lưu ở nơi các instance cần thiết cùng truy cập.
- Unique constraint hoặc cơ chế atomic claim được áp dụng nhất quán.
- Cách tạo request fingerprint không thay đổi ngoài kế hoạch.
- Trạng thái và kết quả được lưu đủ để phiên bản còn lại trả lời retry.
- TTL của record đủ dài qua cửa sổ rollout và retry của client.
- Phiên bản cũ không bị loại bỏ trước khi các request và retry hợp lệ của nó đã hết hạn hoặc được xử lý.

Không nên phụ thuộc vào sticky session để bảo đảm idempotency. Sticky session có thể thay đổi khi instance bị thay thế, client reconnect hoặc load balancer phân phối lại traffic. Idempotency cần hoạt động xuyên instance và xuyên phiên bản.

## 7. Giữ tương thích API và dữ liệu trong thời gian chuyển phiên bản

Hai phiên bản cùng phục vụ yêu cầu cần hiểu được hợp đồng API và trạng thái idempotency chung.

Một thay đổi không tương thích có thể xảy ra khi phiên bản mới:

- Đổi tên trường hoặc kiểu dữ liệu trong request.
- Thay cách chuẩn hóa số tiền, timestamp hoặc identifier.
- Thay thuật toán tạo request hash.
- Thay trạng thái xử lý hoặc cấu trúc response được lưu.
- Thay cách lưu idempotency key hoặc phạm vi uniqueness.
- Xóa cột hoặc bảng mà phiên bản cũ vẫn đọc/ghi.
- Thay đổi semantics retry hoặc điều kiện xem một key là đã hoàn tất.

Nên dùng chiến lược expand-and-contract cho schema dùng chung:

1. **Expand:** thêm trường hoặc bảng mới theo hướng phiên bản cũ vẫn tương thích.
2. **Dual-read/dual-write có kiểm soát:** nếu cần chuyển định dạng, xác định rõ nguồn chuẩn và cách đồng bộ trong giai đoạn chuyển tiếp.
3. **Deploy phiên bản tương thích:** phiên bản mới hiểu dữ liệu cũ và mới trong cửa sổ rollout.
4. **Verify:** xác nhận mọi instance đã dùng logic mới và record cũ vẫn có thể được đọc.
5. **Contract:** chỉ loại bỏ cấu trúc cũ khi không còn instance hoặc retry nào cần nó.

Không đổi thuật toán request fingerprint giữa các phiên bản nếu record cũ vẫn còn hiệu lực, trừ khi có cơ chế tương thích và migration rõ ràng. Một lựa chọn là lưu phiên bản thuật toán hash cùng record để phiên bản mới có thể so sánh theo quy tắc đã tạo record.

## 8. Retry budget, backoff và tránh khuếch đại lưu lượng

Khi backend chậm, retry làm tăng số request trong khi năng lực xử lý đang giảm. Đây là cách retry storm hình thành.

Một chính sách retry cần xác định:

- Số lần thử tối đa.
- Tổng thời gian retry không vượt deadline của request.
- Các loại lỗi được phép retry.
- Backoff tăng dần giữa các lần thử.
- Jitter để các client không retry đồng loạt.
- Retry budget theo service hoặc dependency.
- Giới hạn concurrency và circuit breaker khi dependency suy giảm.
- Tôn trọng Retry-After khi server trả 429 hoặc 503 với chỉ dẫn phù hợp.

Ví dụ backoff có jitter:

~~~text
delay = random(0, min(max_delay, base_delay * 2^attempt))
~~~

Công thức trên chỉ minh họa full jitter. Tham số cần được chọn theo độ trễ và mức chịu tải của hệ thống. Retry phải dừng khi deadline còn lại không đủ cho một lần thực thi có ý nghĩa.

Tránh cấu hình retry độc lập ở mọi tầng. Nếu client, gateway và service đều retry, cần tính tổng số lần gọi có thể phát sinh. Thông thường nên chọn một tầng chịu trách nhiệm retry cho mỗi loại thao tác, còn các tầng khác truyền lỗi và deadline rõ ràng.

## 9. Kết hợp timeout với routing và connection draining

Khi một phiên bản bị thay thế, load balancer cần ngừng gửi request mới đến instance cũ, nhưng các kết nối hiện có có thể tiếp tục hoạt động. HTTP keep-alive, HTTP/2 multiplexing, WebSocket và streaming khiến việc rút traffic phức tạp hơn.

Một trình tự an toàn:

1. Instance cũ chuyển readiness sang false.
2. Orchestrator hoặc load balancer cập nhật backend pool.
3. Các proxy ngừng gửi request mới đến instance cũ sau khi cập nhật có hiệu lực.
4. Instance cũ hoàn tất request đang xử lý trong giới hạn.
5. Request vượt timeout được client xử lý theo hợp đồng retry/idempotency.
6. Instance cũ đóng listener và kết thúc.

Trong thời gian propagation, một số proxy có thể vẫn gửi request đến instance cũ. Ứng dụng cần chấp nhận khoảng chuyển tiếp này. Nếu instance cũ đã ngừng nhận request nhưng client gửi lại qua kết nối khác, retry có thể đến phiên bản mới; vì vậy, idempotency store phải dùng chung.

Các timeout cần phối hợp:

- Client deadline.
- Gateway upstream timeout.
- Load balancer idle/response timeout.
- Application request timeout.
- Dependency timeout.
- Graceful shutdown/drain timeout.
- Retry budget và thời gian lưu idempotency record.

Không đặt gateway timeout thấp hơn mọi downstream timeout một cách tùy tiện. Nếu gateway hết thời gian trước khi backend hoàn tất, caller có thể retry trong khi backend vẫn chạy. Cần có deadline propagation hoặc cơ chế cancellation phù hợp và vẫn phải xử lý trường hợp side effect đã commit.

## 10. Quy trình kiểm thử timeout và retry trong rollout

Kiểm thử cần tái hiện trường hợp khó nhất: backend hoàn tất side effect nhưng response bị mất, sau đó retry được gửi đến một phiên bản khác.

Một kịch bản kiểm thử:

1. Tạo một ý định nghiệp vụ thử nghiệm với idempotency key cố định.
2. Gửi request đến phiên bản cũ trong môi trường staging.
3. Cho backend hoàn tất transaction và ghi kết quả.
4. Cố ý làm mất response hoặc đóng kết nối trước khi client nhận được xác nhận.
5. Gửi lại cùng request và cùng key qua gateway.
6. Định tuyến retry đến phiên bản mới.
7. Xác minh phiên bản mới đọc được record idempotency và trả kết quả cũ.
8. Đối soát database, payment sandbox hoặc event store để xác nhận chỉ có một side effect.
9. Lặp lại với thứ tự ngược: request đầu đến phiên bản mới, retry đến phiên bản cũ.
10. Thử hai request đồng thời cùng key để kiểm tra atomic claim và unique constraint.

Ma trận test nên bao gồm:

| Tình huống | Phiên bản lần đầu | Phiên bản retry | Kết quả mong đợi |
|---|---|---|---|
| Response mất sau commit | Cũ | Mới | Trả lại cùng kết quả, một side effect |
| Response mất sau commit | Mới | Cũ | Trả lại cùng kết quả, một side effect |
| Hai request đồng thời cùng key | Cũ và mới | Cùng lúc | Chỉ một thao tác được claim và thực thi |
| Retry trước khi request đầu hoàn tất | Cũ | Mới | Trả trạng thái processing hoặc chờ theo policy |
| Cùng key, payload khác | Cũ | Mới | Từ chối xung đột, không tạo side effect mới |
| Retry sau khi record gần hết TTL | Cũ | Mới | Hành vi đúng theo chính sách lưu key |
| Instance cũ bị loại khỏi backend pool | Cũ | Mới | Retry hoạt động dù route và connection thay đổi |
| Gateway retry sau 504 | Cũ | Mới hoặc instance khác | Không nhân đôi thao tác |

Cần kiểm tra cả số lần thực thi ở database và hệ thống ngoài. Chỉ nhìn số response thành công không chứng minh side effect chỉ xảy ra một lần.

## 11. Quan sát retry và phát hiện nhân đôi trong production

Trong rollout, cần quan sát các chỉ số theo version, instance và route. Một số metric hữu ích:

- Request count và retry count theo client, gateway và upstream.
- Tỷ lệ timeout, connection reset, 502, 503 và 504.
- Số lần xử lý cùng idempotency key.
- Số key bị xung đột payload.
- Số thao tác bị trả trạng thái processing.
- Số duplicate event hoặc message được phát hiện.
- Tỷ lệ transaction tạo trùng theo business identifier.
- Latency của lần xử lý đầu và các lần retry.
- Tỷ lệ request cũ/mới trong cửa sổ rollout.

Log và trace nên có correlation ID, idempotency key đã được bảo vệ hoặc token định danh không nhạy cảm, application version, upstream attempt và kết quả transaction. Không ghi access token, payment credential hoặc payload nhạy cảm.

Một dashboard theo thời gian có thể giúp nhận ra retry tăng ngay sau khi canary bắt đầu, hoặc lỗi chỉ xuất hiện khi request chuyển từ version cũ sang version mới. Phân tích tổng hợp toàn dịch vụ có thể che giấu việc một phiên bản riêng lẻ đang tạo nhiều duplicate.

## 12. Xử lý sự cố khi phát hiện retry tạo side effect trùng

Khi phát hiện dấu hiệu nhân đôi, cần giảm tác động trước rồi điều tra nguyên nhân.

1. Tạm dừng mở rộng rollout hoặc giảm tỷ lệ traffic đến candidate mới.
2. Nếu có feature flag hoặc route control phù hợp, tắt đường xử lý đang gây lỗi.
3. Giữ nguyên log, trace, deployment record và dữ liệu đối soát.
4. Xác định idempotency key, request ID, version và thứ tự các lần thực thi.
5. Kiểm tra transaction, event, message và trạng thái tại nhà cung cấp ngoài.
6. Phân loại side effect trùng: dữ liệu nội bộ, thanh toán, email, webhook hay message.
7. Thực hiện deduplication, refund hoặc compensating action theo quy trình nghiệp vụ được kiểm soát.
8. Chỉ tiếp tục rollout sau khi đã chứng minh nguyên nhân được khắc phục và test chéo phiên bản đạt.

Không xóa bản ghi trùng trực tiếp khi chưa hiểu quan hệ giữa transaction, ledger, event và hệ thống ngoài. Với thanh toán, cần đối soát mã giao dịch của nhà cung cấp trước khi hoàn tiền. Với message, cần xem consumer downstream đã tạo side effect chưa. Với email hoặc webhook, có thể không thu hồi được; cần ghi nhận và xử lý theo quy trình thông báo.

Rollback binary không tự sửa được side effect đã xảy ra. Nếu lỗi nằm trong idempotency store hoặc schema, đưa code cũ trở lại có thể làm tình hình tệ hơn. Cần giữ cấu trúc dữ liệu tương thích và chọn biện pháp phục hồi theo trạng thái thực tế.

## 13. Checklist timeout và retry khi chuyển phiên bản

Trước và trong rollout, hãy xác nhận:

- [ ] Đã lập bản đồ timeout và retry ở client, gateway, load balancer, service và broker.
- [ ] Timeout được hiểu là kết quả có thể chưa xác định khi request đã đến backend.
- [ ] Request có side effect hỗ trợ idempotency key hoặc cơ chế truy vấn trạng thái tương đương.
- [ ] Key ổn định qua retry và được chia sẻ giữa các instance, version và vùng xử lý liên quan.
- [ ] Ghi nhận key, request fingerprint và trạng thái có tính nguyên tử.
- [ ] Phiên bản cũ và mới tương thích với schema và thuật toán idempotency trong thời gian overlap.
- [ ] TTL của record idempotency bao phủ cửa sổ retry và rollout.
- [ ] Retry chỉ áp dụng cho lỗi phù hợp, có backoff, jitter, budget và deadline.
- [ ] Không có retry lồng nhau gây khuếch đại số lần gọi vượt dự kiến.
- [ ] Load balancer, connection draining và application timeout được phối hợp.
- [ ] Đã test mất response sau commit, retry chéo version và request đồng thời cùng key.
- [ ] Đã đối soát số side effect ở database và hệ thống ngoài.
- [ ] Dashboard phân tách timeout, retry, duplicate và version.
- [ ] Có điều kiện dừng rollout và quy trình xử lý duplicate đã được xác định.

Timeout, retry và chuyển phiên bản cùng tác động đến cách một yêu cầu được thực thi. Khi response bị mất, request có thể đã tạo side effect dù client hoặc gateway chỉ thấy timeout. Trong giai đoạn phiên bản cũ và mới cùng phục vụ, idempotency phải được chia sẻ và tương thích xuyên phiên bản; retry cần giới hạn theo deadline và ngân sách; kết quả phải được xác minh bằng đối soát dữ liệu. Những điều kiện này giúp duy trì tính đúng đắn của giao dịch trong khi lưu lượng được chuyển dần sang phiên bản mới.

