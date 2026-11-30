# Thao tác lũy đẳng, khóa chống trùng và xử lý kết quả chưa biết

Trong một hệ thống phân tán, client gửi yêu cầu tạo đơn hàng hoặc thanh toán. Server xử lý xong và ghi dữ liệu thành công, nhưng phản hồi bị mất trên đường truyền. Client chỉ nhìn thấy timeout nên không biết giao dịch đã hoàn tất hay chưa. Nếu gửi lại như một yêu cầu hoàn toàn mới, hệ thống có thể tạo hai đơn hàng hoặc trừ tiền hai lần. Nếu không gửi lại, client có thể bỏ lỡ một giao dịch thực sự đã thành công.

Đây là **kết quả chưa biết** (*unknown outcome*): bên gọi không nhận được bằng chứng đủ để kết luận thao tác đã thành công hay thất bại. Timeout không chứng minh server chưa thực hiện thao tác. Một hệ thống chịu lỗi cần thiết kế để yêu cầu có thể được gửi lại an toàn, các bản sao đồng thời không tạo tác dụng phụ lặp, và trạng thái cuối cùng có thể được tra cứu hoặc đối soát.

Ba kỹ thuật liên kết chặt chẽ với nhau:

- **Thao tác lũy đẳng (idempotent operation):** thực hiện lại cùng một ý định không làm thay đổi thêm kết quả nghiệp vụ sau lần đầu.
- **Khóa chống trùng (deduplication/idempotency key):** nhận diện các lần gửi lại thuộc cùng một ý định để hệ thống chỉ tạo tác dụng phụ một lần và có thể trả lại kết quả đã lưu.
- **Xử lý kết quả chưa biết:** tra cứu, retry với cùng định danh hoặc đối soát để xác định thao tác đã được áp dụng hay chưa.

Bài học thuộc phạm vi chịu lỗi của hệ thống máy tính: mạng có thể mất gói, tiến trình có thể dừng giữa chừng, thông điệp có thể được giao nhiều lần, và các thành phần có thể không đồng thuận về việc một thao tác đã hoàn tất. Thiết kế tốt phải coi retry và thông điệp trùng là tình huống bình thường.

## 1. Vì sao một yêu cầu có thể được thực hiện nhiều lần?

### Timeout chỉ cho biết bên gọi chưa nhận được phản hồi

Giả sử client gửi yêu cầu `POST /payments`:

~~~text
Client                 Payment service
  |                           |
  |---- create payment ------>|
  |                           | kiểm tra yêu cầu
  |                           | ghi giao dịch vào DB
  |                           | commit thành công
  |<--- response 201 ----------X  phản hồi bị mất
  |
  | timeout
~~~

Client không thể phân biệt ít nhất ba tình huống:

1. Yêu cầu chưa đến server.
2. Server đã nhận nhưng chưa thực hiện hoặc đã thất bại trước commit.
3. Server đã commit thành công, nhưng phản hồi bị mất hoặc client bị ngắt kết nối.

Nếu client gửi lại, server có thể nhận một bản sao của yêu cầu. Tình huống này không nhất thiết do client lỗi; retry có thể đến từ thư viện HTTP, proxy, load balancer, message broker, worker hoặc người dùng bấm nút nhiều lần.

### Các nguồn tạo yêu cầu trùng

- Client retry sau timeout hoặc mất kết nối.
- Người dùng nhấn nút gửi nhiều lần.
- Ứng dụng di động gửi lại khi chuyển mạng Wi-Fi/di động.
- Proxy hoặc thư viện tự retry khi gặp lỗi tạm thời.
- Message broker giao lại thông điệp khi consumer chưa xác nhận.
- Worker bị khởi động lại sau khi xử lý xong nhưng trước khi ghi nhận ACK.
- Hai worker cùng nhận một công việc do lease hết hạn hoặc cơ chế phân phối.
- Một tác vụ được khôi phục từ hàng đợi sau khi tiến trình chết.

Vì vậy, giả định “mỗi yêu cầu chỉ đến đúng một lần” thường không phù hợp với hệ thống chịu lỗi. Cần xây dựng xử lý an toàn khi cùng một ý định xuất hiện nhiều lần.

## 2. Thao tác lũy đẳng là gì?

Trong toán học, hàm \(f\) là lũy đẳng nếu:

\[
f(f(x)) = f(x)
\]

Trong phần mềm, một thao tác được xem là lũy đẳng khi thực hiện nhiều lần cùng một ý định có tác dụng nghiệp vụ tương đương với thực hiện một lần. Lần gọi sau không tạo thêm thay đổi ngoài trạng thái mà lần gọi đầu đã thiết lập.

### Ví dụ lũy đẳng

| Thao tác | Lũy đẳng? | Giải thích |
|---|---|---|
| Đặt trạng thái đơn hàng thành `CANCELLED` | Có, nếu chỉ là phép đặt trạng thái hợp lệ | Gửi lại vẫn giữ đơn ở trạng thái đã hủy. |
| Gán địa chỉ giao hàng thành một giá trị xác định | Có | Gửi lại cùng giá trị không tạo thêm địa chỉ mới. |
| Đọc thông tin tài khoản | Có về mặt tác dụng ghi | Đọc nhiều lần không thay đổi dữ liệu nghiệp vụ. |
| Tăng số dư thêm 100 đơn vị | Không | Mỗi lần thực hiện làm số dư tăng thêm. |
| Tạo một đơn hàng mới | Thường không | Mỗi lần gọi có thể tạo một đơn hàng khác. |
| Gửi email thông báo | Thường không | Mỗi lần gửi tạo thêm một email. |
| Đặt trạng thái cờ `enabled = true` | Có | Gán true nhiều lần vẫn cùng trạng thái. |

Điểm quan trọng là **lũy đẳng không có nghĩa mọi lần gọi phải trả về byte giống hệt nhau**. Một API đặt trạng thái có thể trả `200 OK` ở lần đầu và `already enabled` ở lần sau, nhưng tác dụng nghiệp vụ cuối cùng vẫn giống nhau. Hợp đồng API cần nói rõ ý nghĩa của thao tác và phản hồi.

### Phân biệt lũy đẳng với không có tác dụng phụ

Một thao tác lũy đẳng vẫn có thể có tác dụng phụ phụ trợ như ghi log, tăng metric hoặc cập nhật thời điểm truy cập. Câu hỏi cần đặt ra là tác dụng nghiệp vụ nào phải không bị nhân đôi. Ví dụ, đặt đơn hàng thành `CANCELLED` nhiều lần có thể không thay đổi trạng thái đơn, nhưng nếu mỗi lần đều hoàn tiền thì hệ thống vẫn sai.

Do đó, cần xác định rõ phạm vi lũy đẳng:

- Trạng thái tài nguyên có giữ nguyên không?
- Số tiền, số lượng hoặc số lần cấp phát có bị thay đổi thêm không?
- Thông báo, email, webhook hoặc tác vụ phụ có bị phát lại không?
- Các hệ thống bên ngoài có nhận cùng một hành động nhiều lần không?

### Lũy đẳng trong HTTP

Theo ngữ nghĩa HTTP, `GET`, `HEAD`, `PUT` và `DELETE` được định nghĩa là các phương thức lũy đẳng về tác dụng dự kiến trên tài nguyên; `POST` thường không được bảo đảm lũy đẳng. Tuy nhiên, điều đó không có nghĩa mọi triển khai đều không có tác dụng phụ phụ trợ, hoặc client có thể tùy tiện retry mọi request.

- `PUT /users/42` với nội dung đặt tên và địa chỉ thành giá trị xác định có thể lũy đẳng.
- `DELETE /users/42` có thể lũy đẳng nếu trạng thái cuối cùng là tài nguyên không còn tồn tại.
- `POST /orders` thường tạo tài nguyên mới nên retry có thể tạo bản ghi thứ hai.
- `POST /payments` có thể được thiết kế lũy đẳng ở cấp nghiệp vụ bằng idempotency key.

Không nên chỉ dựa vào tên phương thức HTTP. Hãy kiểm tra hợp đồng của endpoint và các tác dụng phụ mà nó tạo ra.

## 3. Idempotency key: định danh một ý định nghiệp vụ

**Idempotency key** là một định danh do client tạo hoặc nhận từ hệ thống, được gửi kèm mọi lần thử thực hiện cùng một ý định. Server dùng key này để nhận biết yêu cầu mới hay yêu cầu đã từng được xử lý.

Ví dụ:

~~~http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: 8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1

{
  "order_id": "ORD-2048",
  "amount": 125000,
  "currency": "VND"
}
~~~

Nếu client timeout rồi gửi lại cùng yêu cầu cho cùng giao dịch, nó phải dùng lại đúng key đó. Server tra cứu key và trả kết quả đã ghi nhận, thay vì tạo khoản thanh toán mới.

### Một key đại diện cho một ý định, không phải một lần gửi

Giả sử người dùng bấm nút “Thanh toán” một lần nhưng mạng lỗi và ứng dụng thử lại ba lần. Cả ba request phải dùng cùng key. Nếu người dùng chủ động tạo một giao dịch thanh toán mới, đó là ý định mới và cần key khác.

Key có thể là UUID ngẫu nhiên đủ khó đoán, hoặc định danh được tạo từ hệ thống nghiệp vụ. Không nên dùng một giá trị cố định cho mọi request của người dùng.

### Phạm vi duy nhất của key

Một chuỗi key có thể trùng giữa các người dùng hoặc endpoint khác nhau. Vì vậy, server thường xác định khóa duy nhất bằng tổ hợp:

`(tenant/account, operation/endpoint, idempotency_key)`

Ví dụ, key `abc-123` của tài khoản A khi tạo thanh toán không được nhầm với key giống vậy của tài khoản B hoặc thao tác hoàn tiền. Phạm vi key cần được thiết kế nhất quán giữa các instance dịch vụ.

### Gắn key với dấu vân tay yêu cầu

Server nên lưu thêm **request fingerprint** (dấu vân tay yêu cầu), được tính từ các trường có ý nghĩa nghiệp vụ như tài khoản, loại thao tác, tài nguyên, số tiền và đơn vị tiền tệ.

Khi cùng key xuất hiện:

- Nếu fingerprint giống nhau, đó có thể là retry của cùng ý định.
- Nếu fingerprint khác nhau, client đã tái sử dụng key cho một yêu cầu khác; server nên từ chối thay vì trả kết quả của giao dịch cũ hoặc thực hiện giao dịch mới.

Ví dụ: key `K1` lần đầu dùng để thanh toán 125.000 VND cho đơn A. Nếu lần sau key `K1` được gửi với số tiền 250.000 VND hoặc đơn B, server nên trả lỗi xung đột như `409 Conflict` theo hợp đồng API.

Không nhất thiết băm toàn bộ JSON nguyên văn: thứ tự thuộc tính, khoảng trắng hoặc trường không có ý nghĩa có thể khác nhau. Hãy chuẩn hóa các trường nghiệp vụ trước khi tạo fingerprint, và dùng hàm băm phù hợp nếu không muốn lưu payload nhạy cảm nguyên văn.

## 4. Bản ghi chống trùng cần lưu những gì?

Một kho idempotency thường lưu một bản ghi cho mỗi key trong phạm vi đã chọn.

| Trường | Mục đích |
|---|---|
| `scope` | Phân vùng theo tenant, tài khoản hoặc loại thao tác. |
| `idempotency_key` | Định danh ý định nghiệp vụ. |
| `request_hash` | Phát hiện key bị dùng lại với nội dung khác. |
| `state` | Trạng thái như `IN_PROGRESS`, `COMPLETED` hoặc `FAILED`. |
| `owner_token` | Nhận diện worker đang xử lý khi có lease. |
| `fence` | Số thế hệ tăng dần để ngăn worker cũ ghi đè kết quả mới. |
| `response_status` | Mã trạng thái có thể trả lại cho client. |
| `response_body` hoặc `result_ref` | Nội dung kết quả hoặc tham chiếu đến tài nguyên đã tạo. |
| `created_at`, `updated_at` | Theo dõi thời gian xử lý. |
| `expires_at` | Thời điểm bản ghi có thể được dọn theo chính sách lưu giữ. |

Không phải hệ thống nào cũng cần mọi trường. Với một thao tác cập nhật trong cùng cơ sở dữ liệu, có thể chỉ cần unique key, fingerprint và tham chiếu kết quả. Với công việc dài hoặc có nhiều worker, cần trạng thái xử lý, lease và fencing token.

Không nên lưu thông tin bí mật hoặc dữ liệu thẻ thanh toán không cần thiết trong bản ghi chống trùng. Nếu lưu response để phát lại, hãy giới hạn trường, phân quyền đọc và thời gian lưu.

## 5. Chống trùng phải có tính nguyên tử

Một lỗi phổ biến là kiểm tra key rồi mới thực hiện thao tác bằng hai bước không nguyên tử:

~~~text
if key chưa tồn tại:
    thực hiện thanh toán
    ghi key vào kho
~~~

Hai worker có thể cùng kiểm tra trước khi bất kỳ worker nào ghi key:

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Idempotency store
    participant B as Worker B
    A->>DB: Kiểm tra key K: chưa có
    B->>DB: Kiểm tra key K: chưa có
    A->>DB: Tạo thanh toán
    B->>DB: Tạo thanh toán
    A->>DB: Ghi key K
    B->>DB: Ghi key K
~~~

Kết quả là hai tác dụng phụ có thể đã xảy ra trước khi bản ghi chống trùng được ghi. Chỉ thêm một câu lệnh `SELECT` trước `INSERT` không giải quyết race condition.

### Dùng unique constraint để phân xử

Kho dữ liệu phải có ràng buộc duy nhất trên phạm vi key. Ví dụ SQL khái niệm:

~~~sql
CREATE TABLE idempotency_records (
    scope            TEXT NOT NULL,
    idempotency_key  TEXT NOT NULL,
    request_hash     TEXT NOT NULL,
    state            TEXT NOT NULL,
    response_status  INTEGER,
    response_body    TEXT,
    created_at       TIMESTAMP NOT NULL,
    updated_at       TIMESTAMP NOT NULL,
    expires_at       TIMESTAMP,
    PRIMARY KEY (scope, idempotency_key)
);
~~~

Hai worker cùng cố chèn một key sẽ được cơ sở dữ liệu phân xử bằng khóa chính/unique constraint. Chỉ một thao tác chèn có thể thắng. Worker còn lại đọc bản ghi đã tồn tại và xử lý theo trạng thái của nó.

Ràng buộc duy nhất phải được đặt ở nơi dùng chung cho tất cả instance. Một map trong bộ nhớ của từng server không thể chống trùng toàn cụm vì hai server không chia sẻ cùng map và dữ liệu sẽ mất khi tiến trình khởi động lại.

### Khi tác dụng phụ và bản ghi nằm trong cùng cơ sở dữ liệu

Nếu thay đổi nghiệp vụ và bản ghi idempotency có thể nằm trong cùng một transaction, đây là thiết kế đơn giản và mạnh:

1. Bắt đầu transaction.
2. Tạo bản ghi idempotency với unique key.
3. Nếu key đã tồn tại, đọc trạng thái và kết quả đã lưu.
4. Nếu key mới, kiểm tra điều kiện nghiệp vụ.
5. Tạo hoặc cập nhật tài nguyên.
6. Lưu kết quả trả về và đánh dấu `COMPLETED`.
7. Commit transaction.

Ví dụ giả mã:

~~~text
BEGIN TRANSACTION

INSERT idempotency_record(scope, key, request_hash, state)
VALUES(account, key, hash, 'IN_PROGRESS')
ON CONFLICT DO NOTHING

if insert không tạo bản ghi:
    record = SELECT bản ghi theo scope và key
    if record.request_hash != hash:
        ROLLBACK
        trả 409 Conflict
    if record.state == 'COMPLETED':
        COMMIT
        trả kết quả đã lưu
    xử lý trạng thái đang chạy theo chính sách

result = tạo hoặc cập nhật dữ liệu nghiệp vụ
UPDATE idempotency_record
SET state = 'COMPLETED', response = result
COMMIT
trả result
~~~

Đây là mô tả luồng logic, không phải đoạn SQL có thể chạy nguyên trạng. Cú pháp `ON CONFLICT`, cách lấy row count, mức cô lập và hành vi khi xung đột phụ thuộc cơ sở dữ liệu.

Nếu transaction rollback, cả thay đổi nghiệp vụ và bản ghi mới đều rollback; retry có thể thử lại. Nếu commit thành công nhưng response mất, retry tìm thấy bản ghi `COMPLETED` và trả kết quả cũ. Hai phần được commit cùng nhau nên không xuất hiện trạng thái “đã tạo tài nguyên nhưng chưa lưu key” trong cùng transaction.

Trong mô hình transaction ngắn này, bản ghi `IN_PROGRESS` chưa được commit riêng nên request khác thường không đọc thấy nó. Nếu request thứ hai chèn cùng key, unique constraint sẽ buộc thao tác chèn phải chờ transaction đầu phân xử: nếu transaction đầu commit, request thứ hai đọc được kết quả `COMPLETED`; nếu transaction đầu rollback, request thứ hai có thể trở thành bên tạo bản ghi. Đây là cách serialize hai request mà không cần giữ một distributed lock riêng.

Không nên commit riêng bản ghi `IN_PROGRESS` rồi mới cập nhật nghiệp vụ nếu toàn bộ thao tác có thể thực hiện trong một transaction ngắn. Tách transaction có thể tạo cửa sổ crash để lại bản ghi đang xử lý mà không có kết quả; khi cần xử lý dài, hãy dùng mô hình lease và phục hồi rõ ràng.

Với công việc dài hoặc phải gọi dịch vụ bên ngoài, thường cần commit claim `IN_PROGRESS` trong một transaction ngắn để request khác có thể nhìn thấy trạng thái đang chạy. Worker thực hiện công việc sau đó, dùng lease để phục hồi khi worker chết và cập nhật kết quả bằng owner/token có điều kiện. Không giữ transaction cơ sở dữ liệu mở trong lúc chờ mạng.

## 6. Xử lý hai request cùng key đến đồng thời

Khi hai request cùng key đến gần như đồng thời, server cần một hợp đồng rõ ràng cho request đến sau.

Các lựa chọn thường gặp:

- **Chờ kết quả đầu tiên:** request thứ hai chờ bản ghi đầu tiên hoàn tất rồi nhận lại kết quả.
- **Trả trạng thái đang xử lý:** trả `202 Accepted` hoặc `409 Conflict` kèm mã trạng thái và hướng dẫn retry/tra cứu theo hợp đồng API.
- **Trả kết quả đã hoàn tất:** nếu bản ghi đã `COMPLETED`, phát lại status/body đã lưu.

Không nên để request thứ hai chạy tác dụng phụ song song. Trạng thái `IN_PROGRESS` cần được tạo hoặc claim bằng thao tác nguyên tử, chẳng hạn insert có unique constraint hoặc cập nhật có điều kiện.

### Máy trạng thái đơn giản

~~~mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: claim key thành công
    IN_PROGRESS --> COMPLETED: commit kết quả
    IN_PROGRESS --> FAILED: lỗi cuối cùng đã xác định
    IN_PROGRESS --> IN_PROGRESS: lease gia hạn
    FAILED --> IN_PROGRESS: retry được phép / claim lại
    COMPLETED --> [*]: phát lại kết quả
~~~

Ý nghĩa trạng thái phải được quy định:

- `IN_PROGRESS`: một worker đang sở hữu hoặc đang thực hiện ý định.
- `COMPLETED`: tác dụng nghiệp vụ đã commit và kết quả có thể phát lại.
- `FAILED`: đã xác định thao tác thất bại; cần phân biệt lỗi cuối cùng với lỗi có thể retry.
- `UNKNOWN` hoặc trạng thái tương đương: chưa thể xác minh tác dụng phụ đã xảy ra hay chưa; không được coi là thất bại để tạo giao dịch mới ngay.

Một số hệ thống không cần trạng thái `FAILED` riêng nếu lỗi được rollback hoàn toàn. Nhưng với tích hợp bên ngoài, trạng thái chưa xác định thường cần được lưu để điều phối đối soát.

## 7. Khóa chống trùng, lease và fencing token

Idempotency key và distributed lock có liên quan nhưng không phải một khái niệm.

- **Idempotency key** nhận diện cùng một ý định và cho phép phát lại kết quả.
- **Distributed lock** tạm thời cấp quyền cho một worker xử lý tài nguyên hoặc công việc.
- **Unique constraint** là ràng buộc bền vững ở kho dữ liệu, ngăn hai bản ghi cùng định danh.

Một khóa Redis có TTL có thể giúp giảm xử lý đồng thời, nhưng bản thân nó không đủ làm bằng chứng rằng tác dụng phụ chỉ xảy ra một lần.

### Vấn đề lease hết hạn

Giả sử worker A lấy khóa có thời hạn 30 giây nhưng bị dừng lâu hơn do pause hoặc mạng. Khóa hết hạn và worker B lấy khóa mới. Sau đó A hoạt động lại. Nếu A vẫn được phép ghi kết quả, cả A và B có thể cùng tác động lên tài nguyên.

### Fencing token

Một cơ chế fencing cấp số thế hệ tăng dần mỗi khi quyền sở hữu được cấp lại:

1. Worker A nhận token 41.
2. Lease A hết hạn; worker B nhận token 42.
3. Hệ thống lưu trữ chỉ chấp nhận ghi có token mới hơn thế hệ hiện tại theo quy tắc đã chọn.
4. Khi A quay lại với token 41, thao tác ghi bị từ chối vì token đã cũ.

Fencing chỉ có tác dụng nếu tài nguyên đích kiểm tra token. Nếu worker gọi một API bên ngoài không hiểu fencing token, cần idempotency key hoặc cơ chế bảo vệ ở chính dịch vụ đích.

### Không giữ lock trong khi chờ mạng nếu có thể tránh

Một worker có thể giữ khóa rồi gọi dịch vụ bên ngoài trong vài giây. Điều này kéo dài thời gian chiếm khóa và làm các request khác chờ. Với tác vụ dài, thường nên:

- Claim một bản ghi công việc bằng transaction ngắn.
- Ghi owner, lease deadline và fencing generation.
- Thực hiện công việc bên ngoài với idempotency key ổn định.
- Gia hạn lease nếu vẫn còn quyền sở hữu.
- Ghi kết quả bằng cập nhật có điều kiện theo owner/token.
- Để worker phục hồi tiếp quản công việc khi lease hết hạn.

Lease giúp phát hiện worker có thể đã chết; fencing và idempotency ở đích giúp ngăn worker cũ gây tác dụng phụ sau khi quyền đã chuyển.

## 8. Kết quả chưa biết: timeout không phải thất bại

Khi client gửi request và không nhận được phản hồi, client không biết server đã commit hay chưa. Trạng thái này khác với lỗi được xác nhận trước khi thực hiện.

### Phân loại kết quả

| Kết quả quan sát | Điều có thể kết luận | Hành động phù hợp |
|---|---|---|
| Client nhận phản hồi thành công có định danh giao dịch | Server xác nhận đã hoàn tất theo hợp đồng API. | Lưu kết quả và không tạo ý định mới. |
| Server trả lỗi xác định trước khi có tác dụng phụ | Thao tác chưa được áp dụng theo hợp đồng. | Có thể sửa dữ liệu hoặc thử lại theo chính sách. |
| Client timeout sau khi gửi request | Không biết server đã thực hiện hay chưa. | Tra cứu trạng thái hoặc retry cùng key. |
| Kết nối đứt trước khi request được gửi | Có thể chưa có thao tác ở server, nhưng cần biết chính xác điểm đứt. | Retry cùng key vẫn là lựa chọn an toàn. |
| Server báo `IN_PROGRESS` | Ý định đang được xử lý hoặc chưa được phục hồi. | Chờ, poll trạng thái hoặc retry cùng key. |
| Server báo `COMPLETED` | Kết quả đã được ghi nhận. | Dùng lại kết quả cũ. |
| Hệ thống bên ngoài timeout sau khi nhận yêu cầu | Bên ngoài có thể đã commit. | Tra cứu theo external reference hoặc gửi lại cùng idempotency key nếu được hỗ trợ. |

### Quy trình xử lý timeout

~~~mermaid
flowchart TD
    A["Gửi yêu cầu với key K"] --> B{"Nhận được kết quả xác định?"}
    B -->|Có| C["Lưu kết quả theo hợp đồng"]
    B -->|Không / timeout| D["Giữ nguyên key K"]
    D --> E["Tra cứu trạng thái theo K"]
    E --> F{"Trạng thái"}
    F -->|COMPLETED| G["Dùng kết quả đã lưu"]
    F -->|IN_PROGRESS| H["Chờ hoặc poll lại"]
    F -->|FAILED xác định| I["Xử lý lỗi / retry theo chính sách"]
    F -->|Không tìm thấy / UNKNOWN| J["Retry cùng K hoặc đối soát"]
    H --> E
~~~

Client không nên sinh key mới chỉ vì request cũ timeout. Key mới có thể khiến server coi retry là một ý định hoàn toàn khác và thực hiện tác dụng phụ lần nữa.

### Tra cứu trạng thái

API có thể cung cấp endpoint như:

~~~http
GET /operations/by-idempotency-key/8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1
~~~

Phản hồi có thể chứa:

~~~json
{
  "key": "8f0d1c4e-6a1b-4d18-ae92-72c4a9d7b2e1",
  "state": "COMPLETED",
  "resource_id": "PAY-9831",
  "result": {
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Endpoint tra cứu phải xác thực cùng chủ thể hoặc tenant sở hữu key. Không được để một người biết key là có thể đọc kết quả thanh toán của người khác.

Trạng thái nên được đọc từ kho dữ liệu có thẩm quyền hoặc một nguồn có độ nhất quán đủ mạnh. Nếu tra cứu từ replica bị trễ, kết quả `NOT_FOUND` có thể chỉ phản ánh độ trễ sao chép; client không nên hiểu nhầm nó là bằng chứng chắc chắn rằng thao tác chưa bắt đầu.

## 9. Retry an toàn và backoff

Retry là cần thiết để vượt qua lỗi tạm thời, nhưng retry không có giới hạn có thể khuếch đại sự cố. Một dịch vụ đang quá tải có thể càng quá tải khi mọi client cùng retry ngay lập tức.

### Nguyên tắc retry

- Dùng cùng idempotency key cho cùng một ý định.
- Chỉ retry lỗi có khả năng tạm thời hoặc trạng thái chưa xác định theo hợp đồng.
- Không retry vô hạn.
- Dùng timeout tổng thể và deadline để giới hạn thời gian.
- Dùng exponential backoff: tăng dần khoảng chờ giữa các lần thử.
- Thêm jitter ngẫu nhiên để các client không retry đồng loạt.
- Tôn trọng `Retry-After` nếu API trả về.
- Giới hạn số lần retry và theo dõi tỷ lệ retry.

Ví dụ thời gian chờ có thể tăng theo cấp số nhân:

\[
t_n = \min(t_{\max}, t_0 \times 2^n) + jitter
\]

Trong đó \(t_0\) là khoảng chờ ban đầu, \(t_{\max}\) là giới hạn và `jitter` là độ lệch ngẫu nhiên. Giá trị cụ thể phải dựa trên latency và SLA của dịch vụ.

### Không retry mọi mã lỗi như nhau

| Loại lỗi | Hướng xử lý thường gặp |
|---|---|
| Lỗi xác thực/ủy quyền | Không retry tự động nếu thông tin xác thực không thay đổi. |
| Dữ liệu không hợp lệ | Sửa dữ liệu; cùng payload sai sẽ tiếp tục thất bại. |
| Rate limit / quá tải | Chờ theo `Retry-After` hoặc backoff. |
| Lỗi mạng/timeout | Kết quả có thể chưa biết; giữ key và tra cứu/retry an toàn. |
| Lỗi tạm thời được xác nhận trước commit | Có thể retry cùng key. |
| Lỗi nghiệp vụ cuối cùng | Lưu hoặc trả trạng thái thất bại theo hợp đồng; không tự tạo ý định mới. |

Retry policy cần phối hợp giữa client, gateway, service và message broker. Nếu mỗi tầng đều tự retry nhiều lần, tổng số lần gọi có thể nhân lên rất lớn.

## 10. Giao dịch với hệ thống bên ngoài

Idempotency khó hơn khi thao tác bao gồm hai hệ thống không dùng chung transaction. Ví dụ, dịch vụ đặt hàng ghi đơn trong cơ sở dữ liệu của mình rồi gọi cổng thanh toán bên ngoài.

~~~text
Order service                Payment provider
     |                              |
     |---- charge order ------------>|
     |                              | ghi nhận giao dịch
     |<--- response -----------------X mất kết nối
     |
     | không biết charge đã thành công?
~~~

Transaction cơ sở dữ liệu của order service không thể rollback một khoản tiền đã được payment provider ghi nhận. Gửi lại với key mới có thể tạo lần charge thứ hai.

### Dùng key xuyên suốt đến nhà cung cấp

Nếu provider hỗ trợ idempotency key, order service nên tạo một key ổn định cho ý định charge và dùng lại key đó qua mọi lần retry. Key có thể được lưu cùng order/payment intent để worker khác tiếp tục sau khi tiến trình cũ chết.

Nếu provider không hỗ trợ idempotency, cần dùng mã tham chiếu duy nhất do phía mình tạo, tra cứu giao dịch ở provider, hoặc quy trình đối soát. Không thể đảm bảo không trùng chỉ bằng một lock cục bộ khi phản hồi từ provider bị mất.

### Transactional outbox

Một mẫu thiết kế phổ biến là ghi trạng thái nghiệp vụ và thông điệp cần gửi vào cùng một transaction trong cơ sở dữ liệu:

1. Transaction tạo order hoặc payment intent.
2. Cùng transaction, ghi một outbox event với event ID duy nhất.
3. Commit.
4. Dispatcher đọc outbox và gửi đến provider hoặc broker.
5. Nếu dispatcher chết sau khi gửi nhưng trước khi đánh dấu đã gửi, nó có thể gửi lại.
6. Consumer/provider dùng event ID hoặc idempotency key để chống tác dụng phụ lặp.

~~~mermaid
flowchart TD
    A["API nhận yêu cầu với idempotency key"] --> B["DB transaction"]
    B --> C["Lưu payment intent"]
    B --> D["Lưu outbox event có event_id"]
    C --> E["Commit cùng transaction"]
    D --> E
    E --> F["Outbox dispatcher"]
    F --> G["Gửi event / gọi provider với key ổn định"]
    G --> H["Nhận kết quả hoặc trạng thái chưa biết"]
    H --> I["Lưu kết quả / retry / đối soát"]
~~~

Outbox bảo đảm trạng thái nghiệp vụ và ý định phát thông điệp được ghi cùng nhau. Nó không tự bảo đảm thông điệp chỉ được giao một lần; dispatcher có thể gửi lặp. Consumer vẫn cần xử lý lũy đẳng hoặc deduplicate.

### Saga và bù trừ

Trong quy trình nhiều dịch vụ, không phải lúc nào cũng có một transaction nguyên tử xuyên suốt. **Saga** chia quy trình thành các bước cục bộ, mỗi bước có hành động bù trừ khi quy trình thất bại về sau.

Ví dụ: giữ chỗ hàng, thu tiền, tạo vận đơn. Nếu thu tiền thành công nhưng tạo vận đơn thất bại, hệ thống có thể thực hiện hoàn tiền hoặc hủy giữ chỗ. Hành động bù trừ cũng phải có định danh và tính lũy đẳng; retry một lệnh hoàn tiền không được hoàn hai lần.

Bù trừ không phải rollback vật lý: một email đã gửi không thể “thu hồi” như chưa từng gửi. Nó là hành động nghiệp vụ mới nhằm đưa hệ thống về trạng thái chấp nhận được.

## 11. Chống trùng ở consumer của message broker

Nhiều broker bảo đảm giao ít nhất một lần (*at-least-once delivery*): nếu consumer không ACK đúng hạn, thông điệp có thể được giao lại. Consumer vì thế phải giả định một event có thể xuất hiện nhiều lần.

### Inbox/deduplication table

Consumer có thể lưu ID thông điệp đã xử lý trong một bảng inbox:

~~~sql
CREATE TABLE processed_messages (
    consumer_name TEXT NOT NULL,
    message_id    TEXT NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
~~~

Khi nhận event:

1. Bắt đầu transaction.
2. Chèn `(consumer_name, message_id)` với unique constraint.
3. Nếu key đã tồn tại, coi đây là bản giao lại và không lặp tác dụng phụ.
4. Nếu chèn thành công, áp dụng thay đổi nghiệp vụ.
5. Commit thay đổi nghiệp vụ và bản ghi inbox cùng nhau.
6. Sau commit mới ACK thông điệp.

Nếu consumer chết trước commit, transaction rollback và broker có thể giao lại; lần sau consumer xử lý. Nếu commit thành công nhưng ACK bị mất, broker giao lại; unique constraint khiến consumer bỏ qua tác dụng phụ lần hai.

### ID thông điệp phải ổn định

Deduplication chỉ hoạt động khi mọi lần giao lại giữ cùng một message ID. Nếu producer tạo ID mới mỗi lần retry, consumer không nhận ra đó là cùng ý định. ID nên được tạo ở nguồn sự kiện và đi xuyên suốt các lần phát lại.

Nếu consumer gọi một hệ thống bên ngoài trong transaction DB, inbox không thể nguyên tử với tác dụng phụ bên ngoài. Khi đó cần outbox, idempotency key ở dịch vụ đích hoặc quy trình đối soát.

## 12. Vì sao “exactly once” cần được diễn đạt cẩn thận?

Trong môi trường phân tán, thông điệp có thể được gửi lại và phản hồi có thể bị mất. Một hệ thống có thể giao thông điệp ít nhất một lần, nhiều nhất một lần hoặc dùng transaction/định danh để đạt ngữ nghĩa gần với đúng một tác dụng phụ trong phạm vi nhất định.

Không nên đồng nhất:

- **Exactly-once delivery:** thông điệp chỉ được chuyển đến consumer đúng một lần.
- **Exactly-once processing:** mã consumer chỉ chạy đúng một lần.
- **Exactly-once effect:** thay đổi nghiệp vụ quan sát được chỉ xảy ra một lần.

Hai khái niệm đầu rất khó bảo đảm tổng quát khi có lỗi và retry. Trong thực tế, hệ thống thường kết hợp giao ít nhất một lần với xử lý lũy đẳng, deduplication bền vững và transaction cục bộ để đạt **tác dụng nghiệp vụ một lần trong một phạm vi xác định**.

Ví dụ, consumer có thể chạy lại nhiều lần nhưng unique constraint bảo đảm chỉ một bản ghi thanh toán được tạo. Điều quan trọng là tác dụng phụ phải nằm trong cùng transaction với dấu chống trùng hoặc được bảo vệ bằng key ở hệ thống đích.

Không có một idempotency table đơn lẻ nào biến mọi side effect ngoài hệ thống thành exactly-once. Email, SMS, cổng thanh toán và dịch vụ bên ngoài cần hợp đồng idempotency hoặc cơ chế đối soát riêng.

## 13. Thời gian lưu giữ key và cửa sổ retry

Nếu xóa bản ghi idempotency quá sớm, một request cũ được retry sau đó có thể bị xem là ý định mới và thực hiện tác dụng phụ lần nữa.

Thời gian lưu giữ cần xét:

- Client có thể retry trong bao lâu?
- Broker có thể redeliver hoặc replay event trong bao lâu?
- Job có thể được khôi phục sau bao lâu?
- Người dùng có thể gửi lại yêu cầu từ lịch sử trong bao lâu?
- Đối soát và xử lý sự cố cần tra cứu dữ liệu trong bao lâu?
- Quy định lưu trữ dữ liệu và quyền riêng tư yêu cầu gì?

### TTL không phải câu trả lời cho mọi loại key

Với thao tác tạm thời, TTL có thể đủ nếu dài hơn toàn bộ cửa sổ retry và replay được hỗ trợ. Với giao dịch tài chính hoặc thao tác có tính duy nhất lâu dài, nên giữ một định danh nghiệp vụ hoặc tombstone lâu hơn thay vì xóa hoàn toàn dấu chống trùng.

Nếu cần dọn bản ghi, có thể chuyển sang lưu trữ lạnh hoặc giữ một dấu tối thiểu gồm scope, key, fingerprint, trạng thái cuối và tham chiếu giao dịch. Cần bảo đảm việc dọn dẹp không xóa bản ghi đang `IN_PROGRESS` hoặc đang cần đối soát.

### Không tái sử dụng key

Key đã dùng cho một ý định không nên được tái sử dụng cho ý định khác, kể cả sau khi bản ghi cũ hết hạn ở một thành phần. Nếu nhiều tầng có thời gian lưu khác nhau, key cũ có thể vẫn tồn tại ở provider trong khi đã bị xóa ở service gọi. Điều này có thể dẫn đến kết quả không nhất quán.

## 14. Thiết kế API idempotent rõ ràng

Một API hỗ trợ idempotency nên quy định:

- Header hoặc trường nào chứa key.
- Key có phạm vi theo user, tenant, endpoint hay loại thao tác.
- Cách chuẩn hóa request và xử lý key dùng lại với payload khác.
- Hành vi khi request đầu vẫn đang xử lý.
- Phản hồi khi key đã hoàn tất.
- Những lỗi nào được lưu làm kết quả cuối.
- Thời gian lưu giữ key và giới hạn kích thước.
- Cách tra cứu trạng thái khi client không nhận được phản hồi.

### Ví dụ hợp đồng phản hồi

Lần đầu:

~~~http
HTTP/1.1 201 Created
Idempotency-Key: K-2026-00091
Location: /payments/PAY-9831

{
  "payment_id": "PAY-9831",
  "state": "SUCCEEDED"
}
~~~

Retry cùng key và cùng payload sau khi đã hoàn tất:

~~~http
HTTP/1.1 201 Created
Idempotency-Replayed: true
Location: /payments/PAY-9831

{
  "payment_id": "PAY-9831",
  "state": "SUCCEEDED"
}
~~~

Retry cùng key nhưng payload khác:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "error": "idempotency_key_reused",
  "message": "Key đã được dùng cho một yêu cầu có nội dung khác."
}
~~~

Request trùng khi thao tác đầu còn chạy có thể trả `202 Accepted` với URL trạng thái hoặc `409 Conflict` theo thiết kế API. Điều quan trọng là client hiểu được cần chờ, poll hay retry cùng key.

### Phản hồi nào cần phát lại?

Nếu server chọn lưu response, nên lưu những thành phần ổn định có ý nghĩa với client: status code, body, resource ID và một số header như `Location`. Không nên phát lại mù quáng các header động như `Date`, trace ID hoặc header liên quan đến kết nối. Cần xác định rõ response replay là kết quả nghiệp vụ cũ hay một phản hồi mới về trạng thái hiện tại.

## 15. Bảo mật và quyền riêng tư

Idempotency key là định danh, không nên dùng như bí mật duy nhất để cấp quyền truy cập giao dịch. Người gọi vẫn phải được xác thực và kiểm tra quyền trên tài nguyên. Key dễ đoán hoặc bị lộ có thể làm lộ thông tin nếu endpoint tra cứu không kiểm tra chủ thể.

Các nguyên tắc quan trọng:

- Tạo key có entropy đủ lớn hoặc dùng định danh không thể đoán.
- Ràng buộc key với tenant/account và loại thao tác.
- Xác thực, ủy quyền mỗi lần tra cứu hoặc retry.
- Kiểm tra fingerprint để tránh key bị dùng lại với payload khác.
- Không ghi toàn bộ dữ liệu nhạy cảm vào log hoặc bản ghi dedup nếu không cần.
- Giới hạn kích thước key, payload và số key mới để tránh lạm dụng dung lượng.
- Đặt TTL và chính sách xóa phù hợp với yêu cầu nghiệp vụ, kiểm toán và quyền riêng tư.
- Không cho phép một request dùng key của người khác để lấy response đã lưu.

## 16. Quan sát và vận hành

Một thiết kế idempotency cần được giám sát như một thành phần vận hành, không chỉ là đoạn code xử lý request.

Các metric hữu ích:

- Số key mới được tạo.
- Số request được nhận diện là duplicate/replay.
- Số key có fingerprint không khớp.
- Số bản ghi `IN_PROGRESS` và tuổi của bản ghi lâu nhất.
- Số lease hết hạn và số lần worker tiếp quản.
- Số thao tác ở trạng thái `UNKNOWN`.
- Số lần retry theo endpoint và loại lỗi.
- Thời gian từ lúc bắt đầu đến khi hoàn tất hoặc đối soát.
- Số bản ghi outbox/inbox tồn đọng và tuổi của bản ghi cũ nhất.
- Số tác dụng phụ bị provider từ chối do key đã dùng.

Log và trace nên gắn correlation ID, idempotency key đã che một phần hoặc hash an toàn, operation ID và external reference. Tránh log key đầy đủ nếu key có thể bị dùng để tra cứu dữ liệu hoặc mang tính nhạy cảm.

### Cảnh báo có ý nghĩa

- Bản ghi `IN_PROGRESS` tồn tại lâu hơn SLA xử lý.
- Số lượng `UNKNOWN` tăng đột biến.
- Tỷ lệ duplicate tăng bất thường.
- Retry rate tăng đồng thời với latency hoặc error rate.
- Outbox backlog tăng liên tục.
- Có nhiều key bị dùng lại với request hash khác.
- Worker thường xuyên tiếp quản lease hoặc fencing token cũ bị từ chối.

Duplicate không nhất thiết là lỗi: nó có thể chứng minh cơ chế retry đang hoạt động. Cần cảnh báo khi duplicate tăng bất thường, kết quả không được phát lại đúng hoặc tác dụng phụ bị lặp.

## 17. Ví dụ tổng hợp: thanh toán có timeout

Một ứng dụng mua hàng gửi yêu cầu thanh toán 125.000 VND cho đơn `ORD-2048`.

1. Client tạo key `K-PAY-2048` cho ý định thanh toán này.
2. Payment service xác thực người dùng, chuẩn hóa payload và tính request hash.
3. Service claim key bằng unique constraint trong kho idempotency.
4. Trong transaction, service tạo payment intent và ghi outbox event với ID ổn định.
5. Transaction commit; client nhận timeout trước khi nhận response.
6. Dispatcher gửi yêu cầu charge đến provider với key ổn định được gắn với payment intent.
7. Provider thực hiện charge nhưng phản hồi bị mất.
8. Dispatcher đánh dấu kết quả là chưa biết và giữ công việc để tra cứu; không tạo payment intent mới.
9. Worker tra cứu provider theo external reference hoặc gửi lại cùng key nếu provider hỗ trợ idempotency.
10. Provider trả trạng thái đã charge thành công.
11. Service cập nhật payment thành `SUCCEEDED`, ghi kết quả và đánh dấu operation hoàn tất.
12. Client retry với key `K-PAY-2048`; service tìm thấy bản ghi `COMPLETED` và trả lại payment ID cũ.

Kết quả là client có thể thử lại, worker có thể khởi động lại, và thông điệp có thể được giao lại mà không tạo thêm một khoản thanh toán. Điều này phụ thuộc vào việc provider hỗ trợ idempotency hoặc tra cứu đáng tin cậy; nếu provider không có cả hai, hệ thống phải có quy trình đối soát thủ công/tự động và không thể suy ra kết quả chỉ từ timeout.

## 18. Những nhầm lẫn thường gặp

- **Cho rằng timeout nghĩa là server chưa xử lý:** server có thể đã commit và chỉ mất phản hồi.
- **Tạo key mới ở mỗi lần retry:** server sẽ coi mỗi lần gửi là một ý định khác.
- **Cho rằng kiểm tra rồi ghi key là đủ:** hai worker có thể cùng vượt qua bước kiểm tra; cần unique constraint hoặc claim nguyên tử.
- **Cho rằng lock Redis bảo đảm side effect chỉ một lần:** lease có thể hết hạn khi worker cũ vẫn chạy; cần fencing và idempotency tại đích.
- **Cho rằng lũy đẳng có nghĩa response phải giống hệt:** điều cần giữ là tác dụng nghiệp vụ; response có thể có metadata khác.
- **Cho rằng chỉ cần dedup ở client:** proxy, broker, worker hoặc tiến trình khác cũng có thể gửi lại.
- **Cho rằng outbox bảo đảm giao đúng một lần:** dispatcher có thể gửi lại sau khi mất ACK; consumer vẫn cần dedup.
- **Cho rằng exactly-once delivery đồng nghĩa exactly-once effect:** thông điệp giao một lần không tự bảo đảm side effect bên ngoài chỉ xảy ra một lần.
- **Xóa key quá sớm:** retry muộn có thể tạo tác dụng phụ lặp.
- **Lưu response mà không kiểm tra quyền:** key bị lộ có thể trở thành đường truy cập dữ liệu của người khác.
- **Coi `FAILED` và `UNKNOWN` là một:** thất bại đã xác định khác với thao tác có thể đã thành công nhưng chưa nhận được bằng chứng.
- **Retry mọi lỗi ngay lập tức:** retry đồng loạt có thể khuếch đại quá tải.

## 19. Tự kiểm tra mức độ hiểu

Hãy thử phân tích các tình huống sau:

1. Vì sao timeout sau khi gửi thanh toán không chứng minh giao dịch thất bại?
2. Một thao tác tăng bộ đếm có thể được thiết kế lũy đẳng bằng cách nào?
3. Vì sao cùng một ý định phải dùng lại idempotency key qua mọi lần retry?
4. Nếu cùng key được gửi với số tiền khác, server nên xử lý ra sao?
5. Vì sao `SELECT` rồi `INSERT` không đủ chống hai worker tạo giao dịch đồng thời?
6. Unique constraint giúp giải quyết race condition như thế nào?
7. Khi tác dụng phụ và idempotency record nằm trong cùng DB, vì sao nên commit trong một transaction?
8. Lease và fencing token giải quyết hai vấn đề nào khác nhau?
9. Vì sao worker cũ có thể tiếp tục chạy sau khi lease hết hạn?
10. Khi provider bên ngoài timeout, vì sao cần tra cứu hoặc retry cùng key?
11. Transactional outbox giải quyết cửa sổ lỗi nào? Vì sao consumer vẫn cần dedup?
12. Phân biệt trạng thái operation `UNKNOWN` với lỗi `FAILED` đã xác định.
13. TTL của key nên dựa trên những cửa sổ retry/replay nào?
14. Vì sao idempotency key không thay thế xác thực và ủy quyền?
15. “Exactly-once effect” khác “exactly-once delivery” ra sao?

Nếu có thể thiết kế key ổn định, ràng buộc duy nhất, transaction nguyên tử, quy trình retry và đối soát cho một giao dịch có timeout, bạn đã nắm được nền tảng để xây dựng dịch vụ chịu được thông điệp trùng và kết quả chưa biết.

## Kết luận

Hệ thống phân tán không thể giả định mỗi yêu cầu chỉ được gửi và xử lý đúng một lần. Timeout chỉ cho biết bên gọi chưa nhận được kết quả; thao tác có thể đã commit. Thao tác lũy đẳng giúp lặp lại cùng ý định mà không nhân đôi tác dụng nghiệp vụ. Idempotency key nhận diện ý định đó qua các lần retry, còn unique constraint và transaction nguyên tử ngăn các worker đồng thời tạo tác dụng phụ trùng.

Với công việc dài hoặc nhiều thành phần, cần quản lý trạng thái `IN_PROGRESS`, lease, fencing token và phục hồi worker. Khi gọi hệ thống bên ngoài, hãy dùng key xuyên suốt, transactional outbox, inbox dedup hoặc đối soát. Client phải giữ nguyên key khi retry, tra cứu trạng thái khi kết quả chưa biết và dùng backoff để tránh khuếch đại sự cố. “Exactly once” chỉ có ý nghĩa trong một phạm vi và hợp đồng cụ thể; điều cần bảo vệ cuối cùng là tác dụng nghiệp vụ không bị lặp.
