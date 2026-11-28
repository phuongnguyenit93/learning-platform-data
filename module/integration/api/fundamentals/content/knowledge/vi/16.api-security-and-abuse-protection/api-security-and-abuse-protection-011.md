# Chống phát lại ở những thao tác nhạy cảm có yêu cầu kiểm chứng nguồn gửi

Một yêu cầu API có thể **đúng chữ ký, đúng danh tính và đúng dữ liệu**, nhưng vẫn không được phép thực hiện **thêm lần nữa**. Chẳng hạn, hệ thống thanh toán nhận lệnh hoàn tiền 500.000 VND đã được ký bởi một đối tác hợp lệ. Nếu một bên khác lấy được bản sao của yêu cầu và gửi lại, việc xác minh chữ ký có thể tiếp tục thành công: **chữ ký xác nhận thông điệp chưa bị sửa và được ký bởi bên giữ khóa, chứ không tự chứng minh đây là lần gửi đầu tiên**.

Đây là vấn đề **replay attack** (*tấn công phát lại*). Trong chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** thuộc module **INTEGRATION_API_FUNDAMENTALS**, API được xem như hợp đồng giao tiếp giữa các hệ thống. Vì vậy, khi thao tác nhạy cảm cần **kiểm chứng nguồn gửi**, hợp đồng còn phải quy định **thời gian hiệu lực, bằng chứng về tính mới, cách ghi nhận yêu cầu đã xử lý và điều kiện được phép thử lại**.

## 1. Replay là gì và vì sao chữ ký hợp lệ chưa đủ?

Giả sử API nhận yêu cầu của đối tác:

~~~http
POST /v1/refunds HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Key-Id: partner_a_key_2
X-Request-Timestamp: 1795766400
X-Request-Nonce: request-b7e2
X-Request-Signature: <signature-placeholder>

{
  "payment_id": "pay_901",
  "amount": 500000,
  "currency": "VND"
}
~~~

Các giá trị ID, thời gian và chữ ký chỉ là ví dụ; **signature-placeholder không phải chữ ký thực**. API có thể dùng HMAC hoặc chữ ký khóa bất đối xứng để chứng minh request đến từ chủ thể giữ khóa được cấp. Nhưng nếu server **chỉ kiểm tra chữ ký**, một bản sao hoàn toàn giống request vẫn có chữ ký đúng. Với thao tác hoàn tiền, gửi lại có thể dẫn đến **tác dụng phụ lặp**, trừ khi nghiệp vụ có cơ chế chống trùng riêng.

~~~mermaid
sequenceDiagram
    participant C as Client được ủy quyền
    participant A as Bên có bản sao request
    participant S as API nhạy cảm
    C->>S: Request có chữ ký hợp lệ, nonce N
    S->>S: Xác minh nguồn, kiểm tra N chưa dùng
    S-->>C: Chấp nhận lần đầu theo hợp đồng
    A->>S: Phát lại đúng request, nonce N
    S->>S: Chữ ký vẫn đúng, nhưng N đã được ghi nhận
    S-->>A: Từ chối phát lại hoặc trả kết quả trùng theo chính sách
~~~

Điểm phân biệt là **xác thực nguồn gửi** và **chống phát lại** trả lời hai câu hỏi khác nhau:

| Câu hỏi | Bằng chứng cần có | Không được tự suy ra |
| --- | --- | --- |
| **Ai được phép gửi?** | Credential, khóa ký, chứng chỉ hoặc danh tính đã xác thực | Danh tính đúng có nghĩa mọi thao tác đều được phép |
| **Thông điệp có bị sửa không?** | MAC/chữ ký bao phủ đúng nội dung và ngữ cảnh request | Chữ ký đúng có nghĩa request mới |
| **Thông điệp còn trong thời gian chấp nhận không?** | Timestamp, thời hạn và chính sách đồng hồ | Timestamp còn hạn có nghĩa chưa dùng lần nào |
| **Thông điệp đã được dùng chưa?** | Nonce, ID sự kiện/yêu cầu hoặc replay store với kiểm tra nguyên tử | Không trùng ID ở một node có nghĩa không trùng toàn hệ thống |
| **Nghiệp vụ có được thực hiện thêm lần nữa không?** | Khóa idempotency, ràng buộc nghiệp vụ và trạng thái giao dịch | Replay check đơn thuần bảo đảm exactly-once toàn hệ thống |

### 1.1. Phân biệt replay với retry và yêu cầu hợp lệ lặp lại

**Replay** là việc gửi lại một thông điệp hoặc bằng chứng xác thực đã được dùng, có thể do bên tấn công hoặc một thành phần không được phép. **Retry** có thể do client hợp pháp thực hiện sau timeout. **Yêu cầu nghiệp vụ mới** có thể có nội dung giống yêu cầu cũ nhưng đại diện cho một hành động khác.

Ví dụ với API thanh toán:

- Client gửi lại **chính request** sau timeout vì không biết giao dịch đã thành công: đây là **retry hợp lệ về ý định**, nhưng server vẫn phải ngăn tạo hai lần tác dụng phụ.
- Một bên có bản sao request ký của client và gửi lại: đây là **replay không được phép**.
- Người dùng hợp pháp tạo giao dịch chuyển tiền thứ hai cùng số tiền và cùng người nhận: đây có thể là **lệnh mới hợp lệ**, không được từ chối chỉ vì body giống lệnh trước.

Vì vậy **so sánh body trùng nhau** không đủ để xác định replay. Cần một **định danh request hoặc thao tác cụ thể**, chính sách hiệu lực và cơ chế phân biệt ý định mới với gửi lại.

### 1.2. Thao tác nào cần xem xét chống phát lại?

| Loại thao tác | Hậu quả có thể xảy ra khi phát lại |
| --- | --- |
| **Hoàn tiền, chuyển tiền, ghi nợ** | Tạo giao dịch tài chính trùng hoặc sai trạng thái đối soát |
| **Phê duyệt, ký duyệt, mở quyền** | Thực hiện lại quyết định nhạy cảm ngoài thời điểm mong muốn |
| **Tạo đơn, phát hành voucher, cấp quyền truy cập** | Tạo nhiều tài nguyên hoặc quyền ngoài ý muốn |
| **Webhook cập nhật trạng thái** | Xử lý một sự kiện nhiều lần, gửi email hoặc phát sự kiện trùng |
| **API quản trị cấu hình** | Áp dụng lại thay đổi đã lỗi thời hoặc chuyển trạng thái không hợp lệ |
| **Yêu cầu điều khiển thiết bị** | Lặp thao tác vật lý có thể gây hậu quả |

Một thao tác chỉ đọc ít nhạy cảm hơn về tác dụng phụ, nhưng replay vẫn có thể gây **lạm dụng lưu lượng, truy cập dữ liệu không mong muốn hoặc áp lực hệ thống**. Cần đánh giá theo tính chất API chứ không chỉ dựa trên HTTP method.

## 2. Bức tranh phòng vệ nhiều lớp

Không có một trường **nonce** hay một chữ ký tự thân giải quyết toàn bộ bài toán. Một thiết kế phù hợp thường gồm các lớp:

~~~mermaid
flowchart TD
    A[Request từ bên ngoài] --> B[TLS và kiểm tra định dạng, kích thước]
    B --> C[Xác minh credential, chữ ký hoặc proof]
    C --> D[Xác định danh tính, quyền và tài nguyên]
    D --> E[Kiểm tra timestamp và phạm vi hiệu lực]
    E --> F[Kiểm tra, ghi nhận nonce hoặc ID nguyên tử]
    F --> G[Kiểm tra idempotency và trạng thái nghiệp vụ]
    G --> H[Ghi thay đổi nhất quán và phát sự kiện đúng cách]
    H --> I[Trả response theo hợp đồng]
~~~

Các lớp có trách nhiệm khác nhau:

1. **TLS** bảo vệ đường truyền trước nghe lén và sửa đổi khi được cấu hình đúng. TLS không tự ngăn một bên đã lấy được request hợp lệ từ log hay thành phần bị xâm nhập gửi lại nó.
2. **Chữ ký hoặc proof** liên kết request với khóa/credential được cấp, và có thể chứng minh tính toàn vẹn của những trường được ký.
3. **Timestamp** giới hạn khoảng thời gian mà một request có thể được chấp nhận.
4. **Nonce hoặc message ID** phân biệt một lần sử dụng với lần sử dụng lặp trong phạm vi được định nghĩa.
5. **Bộ ghi nhận chống phát lại** (replay store) quyết định duy nhất request nào được chấp nhận trong hệ thống nhiều node.
6. **Idempotency và trạng thái nghiệp vụ** ngăn việc lặp tác dụng phụ khi client hợp pháp retry, có timeout hoặc hệ thống xử lý bất đồng bộ.

**Chữ ký đúng, nonce chưa dùng, và request còn hạn vẫn chưa đủ để thực hiện nghiệp vụ** nếu người gửi thiếu quyền, tài nguyên thuộc tenant khác, lệnh vượt hạn mức hoặc trạng thái không cho phép.

## 3. Ký request để xác minh nguồn và nội dung

Với tích hợp service-to-service hoặc webhook dùng **khóa bí mật chia sẻ**, một lựa chọn là **HMAC-SHA-256**. Đối tác và API cùng giữ khóa; đối tác tạo MAC cho thông điệp đã chuẩn hóa, API tính lại để xác minh. Một lựa chọn khác là **chữ ký số bất đối xứng**: đối tác giữ private key, API xác minh bằng public key đáng tin. Hai cách có mô hình phân phối và quản lý khóa khác nhau.

### 3.1. Cần ký những trường nào?

Ví dụ một **hợp đồng chữ ký tự định nghĩa**, mang tính minh họa:

| Trường | Mục đích |
| --- | --- |
| **HTTP method** | Ngăn bản ký cho GET bị dùng như POST |
| **Đường dẫn và query đã chuẩn hóa** | Ràng buộc thao tác/tài nguyên đích và tham số truy vấn |
| **Hash của raw request body** | Ngăn thay đổi body sau khi ký |
| **Timestamp** | Giới hạn thời điểm được phép chấp nhận |
| **Nonce** | Phát hiện cùng request được trình lại |
| **Định danh khóa/đối tác** | Chọn khóa xác minh đúng và ràng buộc danh tính gửi |
| **Phiên bản thuật toán/hợp đồng** | Tránh nhập nhằng khi thay đổi quy tắc ký |

Một cách xây dựng dữ liệu ký:

~~~text
API-HMAC-V1
POST
/v1/refunds
1795766400
request-b7e2
partner_a_key_2
<lowercase-hex-sha256-of-raw-body>
~~~

Đây là các dòng nối bằng ký tự LF và có thứ tự cố định. **Không có chuẩn chung bắt mọi API phải ký đúng chuỗi này**; hai bên phải thống nhất byte encoding, dấu xuống dòng, cách chuẩn hóa URI/query và các field được ký trước khi triển khai. Thực tế nên tận dụng profile/protocol đã chuẩn hóa của hệ thống hoặc nhà cung cấp khi có thể, thay vì tự tạo cơ chế ký tùy tiện.

Khóa HMAC **không được đặt trong request**. Header **X-Client-Key-Id** chỉ chọn khóa đã được server lưu trong cấu hình an toàn; nó không tự chứng minh chủ thể được quyền sử dụng khóa đó. Server phải kiểm tra khóa đang hoạt động, thuộc client/tenant nào, được phép dùng cho endpoint và phiên bản chữ ký đó hay không.

### 3.2. Body phải được kiểm tra đúng byte

Hai JSON sau có thể mang cùng dữ liệu nhưng **khác byte**:

~~~json
{"amount":500000,"currency":"VND"}
~~~

~~~json
{
  "currency": "VND",
  "amount": 500000
}
~~~

Nếu client ký **raw body** của phiên bản thứ nhất, server không nên parse rồi tự serialize thành phiên bản thứ hai để tính chữ ký. Serialization có thể đổi thứ tự field, khoảng trắng, cách escape Unicode hoặc biểu diễn số. Với hợp đồng ký raw body, server cần tính hash trên **đúng các byte thuộc phạm vi chữ ký** mà nó nhận sau các biến đổi truyền tải được xác định trong hợp đồng.

Cần thiết kế rõ nếu có proxy sửa URI, chuyển đổi encoding, nén nội dung, hoặc framework parse body trước khi webhook verifier nhận dữ liệu. **Đừng xác minh trên một biến thể rồi xử lý một biến thể khác** mà không có quy tắc tương đương và bảo đảm toàn vẹn.

### 3.3. Tránh lỗ hổng canonicalization

Nếu ký query string, hai bên cần thống nhất:

- Cách mã hóa phần trăm và chữ hoa/chữ thường của mã percent-encoding.
- Thứ tự các tham số; cách xử lý nhiều tham số trùng tên.
- Sự khác nhau giữa **/orders/1**, **/orders/1/** và đường dẫn chứa segment đặc biệt.
- Header nào được ký; cách gộp header trùng và khoảng trắng.
- Việc ký path trước hay sau khi reverse proxy rewrite route.
- Encoding và giới hạn độ dài đối với timestamp, nonce, key ID.

Nếu API xác minh một đường dẫn nhưng router/ORM xử lý một đường dẫn khác, chữ ký có thể hợp lệ cho nội dung mà server thực thi khác đi. **Một mô tả canonical request chính xác và các test vector liên ngôn ngữ** rất quan trọng đối với tích hợp Java, JavaScript, Go hoặc các client khác.

### 3.4. Xác minh MAC không được làm lộ khóa

Với HMAC, API nên dùng thư viện mật mã uy tín, kiểm tra kiểu và độ dài chữ ký, chọn khóa đáng tin rồi so sánh MAC theo cơ chế **constant-time comparison** phù hợp, tránh so sánh chuỗi có khả năng rò rỉ thông tin thời gian. Không log secret, chữ ký thô hoặc toàn bộ Authorization header.

Một API cũng có thể dùng chữ ký bất đối xứng. Khi đó chỉ **private key** cần được giữ bí mật ở phía gửi; public key cần được phân phối và ràng buộc đúng danh tính, phiên bản và thời hạn. Việc dùng chữ ký bất đối xứng **không tự giải quyết replay**: thông điệp cũ vẫn có chữ ký kiểm chứng được.

## 4. Timestamp giới hạn cửa sổ sử dụng, nhưng không đủ một mình

Một request được ký có thể chứa timestamp là Unix time tính theo giây:

~~~http
X-Request-Timestamp: 1795766400
~~~

Ví dụ, server cho phép timestamp lệch tối đa **300 giây** so với đồng hồ server. Trong giới hạn minh họa này, điều kiện sơ bộ có thể là:

\[
|t_{\text{server}} - t_{\text{request}}| \le 300\ \text{giây}
\]

Nếu timestamp nằm ngoài khoảng được phép, server từ chối **trước khi thực hiện tác dụng phụ**. Timestamp phải nằm trong dữ liệu được ký; nếu không, bên có bản sao request có thể sửa timestamp để kéo dài hiệu lực mà không làm hỏng chữ ký.

Tuy nhiên, **trong 300 giây được chấp nhận, cùng request có thể bị phát lại nhiều lần**. Chính sách cửa sổ thời gian chỉ giới hạn *thời gian* tấn công, chưa giới hạn *số lần sử dụng*.

### 4.1. Xử lý lệch đồng hồ

Client và server có thể không đồng bộ tuyệt đối. API nên:

- Sử dụng nguồn đồng hồ được đồng bộ ở cả hai phía, theo chính sách vận hành.
- Công bố kiểu timestamp, đơn vị **giây hay mili giây**, múi giờ nếu dùng dạng chuỗi, và mức sai lệch chấp nhận.
- Có giới hạn cho **timestamp ở tương lai**, không chỉ timestamp cũ.
- Đảm bảo chính sách giống nhau tại các node xử lý, gateway và vùng địa lý liên quan.
- Không tự tăng cửa sổ chấp nhận lên rất lớn chỉ để che giấu lỗi đồng bộ giờ.

Một chính sách cho phép timestamp lệch 5 phút chỉ là **ví dụ**, không phải ngưỡng bắt buộc hay bảo đảm an toàn chung. Cửa sổ càng dài thì một request hợp lệ bị lộ càng có nhiều thời gian bị thử lại.

## 5. Nonce và bộ ghi nhận chống phát lại

**Nonce** (*number used once*) là một định danh mà client tạo mới cho mỗi lần gửi request được ký. Nonce thường nên được tạo bởi **bộ sinh ngẫu nhiên mật mã** với đủ entropy hoặc một cơ chế ID có khả năng duy nhất cao trong phạm vi yêu cầu.

~~~http
X-Request-Nonce: 3d90906a-2b44-40ca-8a24-f2a59f8c4bd1
~~~

Nonce phải được **bao phủ bởi chữ ký** và được kiểm tra theo **danh tính khóa/client đã xác minh**. Nếu chỉ kiểm tra chuỗi nonce mà không có ranh giới danh tính, hai đối tác hợp lệ vô tình dùng cùng nonce có thể cản trở nhau. Nếu chỉ lưu nonce ở bộ nhớ tiến trình, request có thể được gửi tới node khác để vượt kiểm tra.

### 5.1. Kiểm tra nguyên tử trên hệ thống nhiều node

Giả sử API chạy trên ba instance. Hai bản sao của request có cùng nonce có thể đến cùng lúc:

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant R2 as Request phát lại
    participant A as API Node A
    participant B as API Node B
    participant S as Replay Store chung
    R1->>A: Nonce N, chữ ký đúng
    R2->>B: Nonce N, chữ ký đúng
    A->>S: Ghi nhận N nếu chưa tồn tại
    B->>S: Ghi nhận N nếu chưa tồn tại
    S-->>A: Thành công cho đúng một yêu cầu
    S-->>B: N đã tồn tại
    A->>A: Tiếp tục xét nghiệp vụ
    B-->>R2: Từ chối hoặc xử lý trùng theo hợp đồng
~~~

**Thao tác “kiểm tra rồi ghi” không được tách rời** như:

~~~text
if nonce not in cache:
    cache[nonce] = true
    execute_sensitive_action()
~~~

Hai node có thể cùng thấy nonce chưa tồn tại trước khi cả hai ghi. Cần một **primitive nguyên tử** như khóa duy nhất trong database/transaction, thao tác set-if-absent có TTL trong kho khóa dùng chung, hoặc công cụ phù hợp đảm bảo chỉ một request giành được quyền xử lý trong phạm vi hệ thống cần bảo vệ.

Ví dụ ý tưởng trên một kho khóa hỗ trợ điều kiện ghi nguyên tử:

~~~text
replay_key = (verified_client_id, signature_version, nonce)
accepted = atomic_set_if_absent(replay_key, "seen", ttl)
if not accepted:
    reject_as_replay()
~~~

**Đây là pseudocode**, không phải API của một thư viện cụ thể. Cần xem xét những tính chất sẵn sàng, nhất quán, failover và khả năng mất dữ liệu của kho lưu trữ. Một cache có thể mất key khi restart/failover không tạo ra bảo đảm chống replay tuyệt đối; với giao dịch tài chính, một bảng idempotency hoặc định danh nghiệp vụ bền vững được ghi theo transaction thường cần thiết.

### 5.2. Thời hạn lưu nonce phải phủ đủ cửa sổ chấp nhận

Một lỗi tinh vi là cho phép timestamp lệch **±5 phút**, nhưng chỉ giữ nonce **5 phút tính từ lần đầu thấy**.

Ví dụ request mang timestamp **12:05**, được gửi sớm và chấp nhận lúc **12:00**. Nếu nonce bị xóa lúc **12:05** trong khi request còn được chấp nhận đến **12:10**, cùng request có thể xuất hiện như mới ở cuối cửa sổ.

Do đó, khi dùng timestamp với ngưỡng tương lai và quá khứ, cần giữ nonce **ít nhất đến sau thời điểm request không còn được phép chấp nhận**, cộng biên an toàn cho lệch đồng hồ và độ trễ cần tính. Một công thức chính sách minh họa:

~~~text
nonce_expires_at >= request_timestamp + allowed_past_age + safety_margin
~~~

Với request ở thời điểm tương lai trong cửa sổ cho phép, TTL tính từ lúc nhận có thể cần lớn hơn cửa sổ quá khứ đơn thuần. Nếu cho phép phát lại sau khi record hết hạn trong khi request vẫn còn hợp lệ, lớp chống replay sẽ mất tác dụng.

### 5.3. Xử lý trạng thái “đã ghi nonce nhưng nghiệp vụ chưa xong”

Một thiết kế chỉ ghi **nonce = seen** rồi gọi thanh toán có thể gặp sự cố:

1. Node ghi nonce thành công.
2. Node crash trước khi thực hiện hoàn tiền.
3. Client hợp pháp retry và bị báo replay.
4. Nghiệp vụ chưa hoàn thành, nhưng client không thể tiếp tục theo cách đã công bố.

Để xử lý đáng tin cậy, cần tách **“đã tiếp nhận request”** khỏi **“nghiệp vụ hoàn tất”**, với trạng thái như **processing / succeeded / failed** và cách tra cứu hoặc tiếp tục. Đối với thao tác bên ngoài database, có thể phải dùng idempotency record bền vững, transaction/outbox và quy trình đối soát; **không tự hứa exactly-once end-to-end** chỉ bằng việc ghi nonce.

Việc thực thi chống replay cũng cần quy định nếu bộ lưu trữ gặp lỗi: với thao tác tài chính nhạy cảm, **không nên bỏ qua replay check để request tiếp tục** chỉ nhằm duy trì availability. API có thể trả lỗi tạm thời và không thực hiện tác dụng phụ, theo chính sách fail-closed phù hợp.

## 6. Anti-replay và idempotency: hai yêu cầu liên quan nhưng không giống nhau

**Anti-replay** thường nhằm từ chối **việc tái sử dụng bằng chứng yêu cầu cũ** không đúng chính sách. **Idempotency** nhằm giúp client gửi lại thao tác **cùng ý định nghiệp vụ** mà không lặp tác dụng phụ.

| Nội dung | Anti-replay | Idempotency |
| --- | --- | --- |
| Tập trung vào | Tính mới của thông điệp, proof hoặc credential | Không thực hiện trùng một nghiệp vụ |
| Định danh phổ biến | Nonce, jti, signed event ID | Idempotency-Key, operation ID, transaction ID |
| Phạm vi | Theo danh tính gửi và cửa sổ hiệu lực | Theo chủ thể/tenant, endpoint, nội dung và thời hạn hợp đồng |
| Gặp request trùng | Có thể từ chối hoặc đánh dấu đã dùng | Có thể trả lại kết quả đã lưu hoặc trạng thái đang xử lý |
| Giới hạn | Không tự bảo đảm thao tác ở service ngoài chỉ xảy ra một lần | Không tự xác minh nguồn gửi hoặc ngăn bên không được phép lấy khóa rồi thử request |

Ví dụ client gửi **POST /v1/refunds**:

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: refund-pay_901-attempt_1
X-Request-Timestamp: 1795766400
X-Request-Nonce: first-request-uuid
X-Request-Signature: <signature-placeholder>
Content-Type: application/json

{"payment_id":"pay_901","amount":500000,"currency":"VND"}
~~~

Khi kết nối timeout, client hợp pháp có thể tạo **request mới với nonce và chữ ký mới**, nhưng **giữ cùng Idempotency-Key** và cùng thông số nghiệp vụ theo hợp đồng. Anti-replay chấp nhận đây là thông điệp mới đã được xác minh, còn idempotency layer nhận diện **cùng một ý định hoàn tiền** và **không thực hiện lại giao dịch**.

Nếu bên tấn công có bản sao của request ban đầu và gửi lại với **nonce cũ**, lớp chống replay từ chối. Nếu kẻ tấn công có **khóa ký hoặc toàn quyền điều khiển client hợp lệ**, họ có thể tạo nonce/chữ ký mới; khi đó anti-replay một mình không bảo vệ được, cần phân quyền, hạn mức, ràng buộc giao dịch, giám sát và biện pháp xử lý xâm nhập.

### 6.1. Chính sách Idempotency-Key

Nếu API hỗ trợ idempotency, cần công bố:

- Khóa được client tạo mới **cho một ý định nghiệp vụ**, không tái dùng cho giao dịch khác.
- Phạm vi khóa gắn với **client/tenant và operation**; tránh hai client vô tình đè khóa của nhau.
- So sánh những tham số nghiệp vụ nào để xác định **cùng payload**; dùng cùng key nhưng nội dung khác phải nhận lỗi theo hợp đồng.
- Thời hạn lưu kết quả và hành vi khi khóa hết hạn.
- Cách trả kết quả khi request đầu **đang xử lý**, **đã hoàn tất** hoặc **thất bại**.
- Xử lý timeout, retry, tác vụ bất đồng bộ và khả năng tra cứu trạng thái qua operation ID.

**Idempotency-Key không phải mật khẩu, nonce của chữ ký hay bằng chứng danh tính.** Server vẫn phải xác thực, phân quyền và kiểm tra thông điệp được ký nếu hợp đồng yêu cầu.

### 6.2. Idempotent về mặt trạng thái khác “không có bất kỳ tác dụng phụ nào”

Ví dụ một endpoint đặt trạng thái **confirmed** có thể không đổi thêm trạng thái khi lặp, nhưng vẫn có nguy cơ **gửi hai email, tạo hai hóa đơn hoặc phát hai event** nếu các tác dụng phụ không được kiểm soát. Muốn có hành vi lặp an toàn, phải ràng buộc cả **event, outbox, thanh toán và kết quả trả về** vào cùng danh tính thao tác hoặc cơ chế xử lý trùng phù hợp.

## 7. Xác minh webhook được ký và ngăn xử lý trùng sự kiện

Webhook là ví dụ đặc biệt: một nhà cung cấp có thể ký HTTP request rồi gửi đến endpoint nhận thông báo. **Nhà cung cấp thường chủ động retry khi không nhận được phản hồi thành công**. Vì vậy, việc webhook đến nhiều lần không nhất thiết là tấn công.

Ví dụ message minh họa:

~~~http
POST /v1/webhooks/payments HTTP/1.1
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_440",
  "type": "payment.succeeded",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901"
  }
}
~~~

**Đây không phải định dạng webhook chuẩn bắt buộc của mọi nhà cung cấp**. Tên header, chuỗi ký, thuật toán và cấu trúc event thực tế phải theo tài liệu của bên phát hành. Không tự dùng công thức chữ ký của một nhà cung cấp cho nhà cung cấp khác.

### 7.1. Quy trình nhận webhook

1. **Giới hạn kích thước request**, kiểm tra Content-Type và dùng HTTPS.
2. **Lấy raw body** đúng như profile chữ ký yêu cầu; không sửa/serialize lại trước khi xác minh.
3. **Chọn khóa xác minh đáng tin** theo nhà cung cấp, endpoint hoặc key ID nếu profile hỗ trợ.
4. **Kiểm tra MAC/chữ ký và timestamp**; từ chối request không xác minh được trước khi xử lý sự kiện.
5. **Đọc event ID và loại sự kiện** sau khi xác minh, rồi kiểm tra đã nhận hoặc xử lý event đó chưa trong một kho trạng thái phù hợp.
6. **Ghi nhận/đưa event vào hàng đợi bền vững** theo cơ chế nguyên tử và chỉ kích hoạt tác dụng phụ khi giành được quyền xử lý sự kiện.
7. **Trả response theo hợp đồng webhook**. Với event hợp lệ đã xử lý, nhiều hệ thống trả lại **2xx** để nhà cung cấp ngừng retry, nhưng chính sách cụ thể phụ thuộc nhà cung cấp.

Event ID được gửi trong body **chỉ nên dùng cho dedup sau khi xác minh tính xác thực và tính toàn vẹn của event**. Nếu một bên ngoài có thể tự khai event ID rồi khiến server đánh dấu đã xử lý, họ có thể làm mất một sự kiện thật.

Ví dụ một record chống xử lý trùng có thể dùng khóa tổng hợp:

~~~text
(verified_provider_id, event_id)
~~~

Nhà cung cấp có thể gửi cùng event ID nhiều lần với chữ ký và timestamp mới cho từng lần retry. Khi đó **nonce của request** và **event ID nghiệp vụ** không giống nhau. Anti-replay của transport ngăn dùng lại proof cũ, còn event ID dedup ngăn áp dụng cùng một sự kiện nhiều lần.

### 7.2. Event trùng và event đến sai thứ tự là hai vấn đề

Một webhook **payment.succeeded** và **payment.failed** có thể đến sai thứ tự do hàng đợi hoặc retry. Chống trùng ID chỉ xử lý cùng event, không giải quyết **tính thứ tự** của các event khác nhau.

Consumer cần kiểm tra trạng thái nghiệp vụ, version/event sequence nếu được cung cấp đáng tin, hoặc tra cứu trạng thái nguồn theo hợp đồng trước khi chuyển trạng thái tài nguyên. Không nên cho sự kiện cũ ghi đè trạng thái mới chỉ vì đó là lần đầu consumer thấy event ID đó.

### 7.3. HTTP 2xx cho event trùng có mâu thuẫn với anti-replay?

Không nhất thiết. Cần phân biệt **request được chấp nhận để thực hiện hiệu ứng mới** với **request được xác nhận là event đã xử lý**:

- Một request **sai chữ ký** bị từ chối, bất kể event ID có tồn tại.
- Một request **có proof cũ bị cấm replay** có thể bị từ chối theo chính sách xác thực.
- Một request **hợp lệ, được nhà cung cấp retry với proof mới**, nhưng có cùng event ID, có thể được xác nhận 2xx **mà không tái thực thi hiệu ứng**.

Hợp đồng webhook phải giải thích các tình huống này để tránh tình trạng server từ chối mọi event trùng, khiến nhà cung cấp retry vô hạn.

## 8. Sender-constrained token: giảm rủi ro khi chỉ bị lộ bearer token

Với **Bearer access token thông thường**, bên sở hữu token có thể trình nó để sử dụng quyền trong phạm vi còn hiệu lực. TLS giúp bảo vệ trên đường truyền nhưng không ngăn token đã lộ từ log hoặc một máy bị xâm nhập được phát lại.

Một số tích hợp cần **sender-constrained token**, tức token gắn với bằng chứng mật mã từ bên gửi:

| Cơ chế | Bằng chứng nguồn và hạn chế phát lại | Điều cần lưu ý |
| --- | --- | --- |
| **mTLS-bound access token** | Token ràng buộc với chứng chỉ/khóa TLS client; resource server xác minh liên kết | Cần hỗ trợ mTLS và xác thực binding; một client bị chiếm quyền vẫn có thể sử dụng khóa |
| **DPoP** | Client gửi proof JWT ký bằng khóa riêng, bao gồm method, URI, thời gian, jti và các thuộc tính cần thiết | Resource server phải kiểm tra token binding, proof, thời gian, jti/nonce và ngữ cảnh |
| **Request HMAC/signature riêng** | MAC/chữ ký của những trường request và nonce/timestamp theo hợp đồng | Cần quản lý khóa, canonicalization, replay store và chính sách lỗi đúng |

**DPoP** (Demonstrating Proof of Possession, RFC 9449) không chỉ là gắn một chữ ký tùy ý vào header. Proof phải được kiểm tra theo profile, gồm **htm** (HTTP method), **htu** (URI mục tiêu theo quy tắc DPoP), **iat** (thời gian phát hành), **jti** (ID proof), liên kết với access token qua **ath** khi dùng cho protected resource, cùng **nonce do server yêu cầu nếu áp dụng**. Resource server phải ngăn phát lại proof theo phạm vi và cửa sổ hợp lệ.

DPoP không bảo đảm chống mọi hành vi của **client đã bị xâm nhập**: nếu mã độc có thể dùng khóa riêng hoặc môi trường tạo proof hợp lệ, nó vẫn có thể gửi yêu cầu mới. mTLS cũng không giải quyết tình huống client hợp lệ bị điều khiển. Hai cơ chế giúp ngăn trường hợp **chỉ sao chép chuỗi bearer token** nhưng không thay thế phân quyền nghiệp vụ và idempotency.

### 8.1. Vì sao signed JWT access token chưa có nghĩa là request chống replay?

Chữ ký của một JWT access token chứng minh token được phát hành bởi bên giữ khóa ký và payload không bị sửa, **không ràng buộc mỗi HTTP request với một lần sử dụng duy nhất**. Nếu API chấp nhận token dưới cơ chế bearer, một bản sao JWT hợp lệ còn thời hạn vẫn có thể được trình ở request khác. Cần cơ chế ràng buộc bên gửi hoặc bằng chứng chống replay được thiết kế đúng nếu rủi ro yêu cầu.

## 9. Thứ tự kiểm tra tại resource server

Một API nhạy cảm có thể công bố quy trình xử lý theo thứ tự logic sau:

~~~text
1. Nhận request qua kênh được bảo vệ; giới hạn kích thước và định dạng.
2. Xác định profile ký/proof được hỗ trợ và client identity.
3. Xác minh chữ ký hoặc proof trên đúng các byte/trường quy định.
4. Kiểm tra token/credential, quyền, audience, tenant và tài nguyên.
5. Kiểm tra timestamp, hạn dùng và nonce/message ID.
6. Ghi nhận replay marker nguyên tử; nếu đã dùng thì xử lý theo hợp đồng.
7. Kiểm tra idempotency key và trạng thái nghiệp vụ.
8. Ghi giao dịch và sự kiện nhất quán, lưu kết quả/operation ID.
9. Trả kết quả hoặc thông tin tra cứu theo trạng thái thực tế.
~~~

Đây là **trình tự khái niệm**, không phải yêu cầu cố định cho mọi công nghệ. Ví dụ một API có thể xác thực credential trước khi thử xác minh chữ ký; và quyền trên tài nguyên có thể cần truy vấn dữ liệu. Mục đích là bảo đảm **không có tác dụng phụ trước khi xác thực, kiểm tra quyền và chống replay phù hợp**.

### 9.1. Ví dụ pseudocode xử lý request được ký

~~~text
function handle_sensitive_request(req):
    validate_transport_and_size(req)
    fields = parse_strict_signature_headers(req)
    client = lookup_active_client_and_key(fields.key_id)
    if client is absent:
        reject_authentication()

    canonical = canonicalize_exact_request(req, fields)
    if not verify_signature(client.key, canonical, fields.signature):
        reject_authentication()

    if not timestamp_within_allowed_window(fields.timestamp):
        reject_as_expired_or_invalid()
    authorize(client.identity, req.operation, req.tenant, req.resource)

    # Quan trọng: cùng một kho kiểm tra và ghi nhận dùng chung giữa các node.
    result = claim_request_atomically(
        client.identity,
        fields.nonce,
        fields.timestamp
    )
    if result == DUPLICATE:
        return handle_replay_or_lookup_existing_result()
    if result == STORAGE_UNAVAILABLE:
        return reject_without_executing_sensitive_action()

    operation = validate_or_lookup_idempotent_operation(req)
    execute_once_with_transactional_guards(operation)
    return recorded_result_or_status(operation)
~~~

Pseudocode chỉ minh họa các bước kiểm soát; nó **chưa diễn tả đầy đủ ràng buộc transaction giữa replay marker, idempotency record và hệ thống đích**. Nếu claim thành công nhưng bước sau lỗi, phải có mô hình phục hồi hoặc trạng thái xử lý; không được chỉ ném exception khiến mọi retry hợp lệ bị khóa mãi.

### 9.2. Giới hạn lưu lượng và độ phức tạp kiểm chứng

Chữ ký số, database lookup và replay store đều có chi phí. Một bên gửi nhiều request giả mạo có thể gây tải lớn ngay cả khi chữ ký sai. Nên kết hợp:

- Giới hạn kích thước body/header và số lượng request.
- Áp dụng rate limit theo IP, client identity hoặc ranh giới phù hợp, nhưng không tin một header tự khai là identity.
- Giới hạn số key ID có thể tra cứu và định dạng nonce/timestamp.
- Tối ưu quy trình xác thực mà không bỏ qua kiểm tra an ninh.
- Theo dõi độ trễ của kho replay để tránh tạo điểm nghẽn.

Không để một giá trị nonce tùy ý dài hàng megabyte trở thành khóa cache hoặc log; cần ràng buộc độ dài và cú pháp.

## 10. Lỗi HTTP và phản hồi theo hợp đồng

Không có **một HTTP status chuẩn duy nhất** dành riêng cho mọi trường hợp replay. API phải công bố cách dùng mã và hành vi retry cho từng loại lỗi.

| Tình huống | Mã HTTP thường cân nhắc | Client nên xử lý |
| --- | --- | --- |
| Thiếu hoặc sai thông tin xác thực/chữ ký | **401 Unauthorized** khi dùng cơ chế challenge xác thực phù hợp | Kiểm tra credential hoặc ký lại đúng hợp đồng |
| Đã xác thực nhưng thiếu quyền thực hiện thao tác | **403 Forbidden** | Không retry y nguyên với quyền cũ |
| Timestamp hoặc nonce sai định dạng | **400 Bad Request** | Sửa request, thời gian hoặc quy tắc serialization |
| Proof bị dùng lại, yêu cầu bị từ chối | **409 Conflict** hoặc lỗi ứng dụng khác được định nghĩa | Tra cứu kết quả trước đó; không phát lại mù quáng |
| Thao tác đang xử lý với cùng idempotency key | **409**, **202** hoặc phản hồi riêng theo hợp đồng | Theo dõi operation ID hoặc retry đúng chính sách |
| Cùng idempotency key nhưng nội dung nghiệp vụ khác | **409 Conflict** hoặc lỗi tương đương được công bố | Không tái sử dụng key cho ý định khác |
| Hạ tầng kiểm tra replay không sẵn sàng | **503 Service Unavailable** | Không coi tác vụ đã thành công; kiểm tra/ retry an toàn |
| Vượt giới hạn tần suất | **429 Too Many Requests** | Giảm tốc; xử lý Retry-After nếu được cung cấp |

Với HTTP authentication, **401** cần phản hồi theo quy tắc challenge **WWW-Authenticate** thích hợp; không nên mặc định một cơ chế chữ ký tự định nghĩa bất kỳ cũng có cú pháp challenge giống Bearer. Đối với các mã lỗi ứng dụng mới, client cần dùng HTTP status và hướng phục hồi đã công bố.

Một lỗi replay minh họa bằng Problem Details:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/request-replayed",
  "title": "Request has already been received",
  "status": 409,
  "code": "REQUEST_REPLAY_DETECTED",
  "detail": "Yêu cầu đã được ghi nhận và không được thực thi lần nữa.",
  "request_id": "req_901"
}
~~~

Cấu trúc **application/problem+json** dựa trên Problem Details (RFC 9457). Các trường **code** và **request_id** là phần mở rộng theo hợp đồng. Không trả lại chữ ký, key secret, nội dung token hoặc thông tin xử lý của **client khác** chỉ để giải thích lỗi trùng.

**Không tự động trả 409 cho mọi request trùng.** Với webhook đã xử lý và được xác minh hợp lệ, trả 2xx mà không lặp tác dụng phụ có thể là lựa chọn đúng để nhà cung cấp ngừng retry. Với API thanh toán dùng idempotency, client có thể nhận lại kết quả đã ghi khi cùng key và cùng payload. Quy tắc phải được công bố rõ.

## 11. Các tình huống biên dễ làm hỏng cơ chế anti-replay

| Tình huống | Rủi ro | Giải pháp cần kiểm tra |
| --- | --- | --- |
| Timestamp còn hạn nhưng request đã dùng | Phát lại trong cửa sổ hợp lệ | Nonce/jti/event ID và replay store nguyên tử |
| Nonce chỉ lưu trong RAM một instance | Gửi lại qua instance khác thành công | Kho trạng thái chia sẻ hoặc thiết kế session phù hợp |
| TTL nonce ngắn hơn hạn còn chấp nhận request | Replay lại sau khi key bị xóa | Tính expiry từ timestamp và cửa sổ chấp nhận đầy đủ |
| Hai request cùng nonce tới đồng thời | Cả hai cùng vượt kiểm tra nếu check-then-set | Unique constraint hoặc atomic claim |
| Replay store mất dữ liệu sau failover | Request cũ lại được coi là mới | Đánh giá tính bền vững, fail-closed và kiểm soát nghiệp vụ |
| Nonce đã ghi nhưng tiến trình crash trước giao dịch | Retry hợp lệ bị khóa dù chưa có kết quả | Record processing/result, khôi phục và idempotency |
| Chỉ ký body mà không ký method/path | Đổi endpoint hoặc tham số ngoài body mà MAC vẫn đúng | Ký đúng ngữ cảnh thao tác và định dạng canonical |
| Body được parse/serialize trước khi kiểm chứng | Không khớp chữ ký hoặc diễn giải khác byte đã ký | Xác minh raw byte theo profile và kiểm tra parser đồng nhất |
| Khóa ký bị đánh cắp | Kẻ tấn công tạo request mới với nonce mới | Thu hồi/rotation khóa, phân quyền, hạn mức, phát hiện lạm dụng |
| Token bearer đã lộ nhưng JWT còn hạn | Token được dùng lại dù chữ ký token đúng | Bảo vệ token, lifetime hợp lý, sender constraint nếu cần |
| Webhook được gửi lại do timeout | Consumer tạo hiệu ứng trùng hoặc liên tục trả lỗi | Dedup theo event ID, phản hồi theo hợp đồng provider |
| Event đến sai thứ tự | Bỏ qua chống trùng nhưng chuyển trạng thái sai | Kiểm tra sequence/version và bất biến nghiệp vụ |
| Clock skew giữa các vùng | Từ chối nhầm hoặc chấp nhận quá lâu | Đồng bộ đồng hồ và window được công bố |
| Đổi khóa lúc request đang truyền | Request hợp lệ bị từ chối hoặc nhận sai quyền | Key rotation có thời gian chuyển tiếp và key ID rõ |
| Nonce giống nhau giữa hai tenant | Tenant này khóa yêu cầu của tenant khác | Scope replay key theo identity/tenant/profile phù hợp |

### 11.1. Không dùng nonce do bên chưa xác thực tạo để chặn yêu cầu thật

Một lỗi thiết kế là lưu nonce vào replay store **trước khi xác minh chữ ký**, rồi mới kiểm tra tính hợp lệ của request. Bên tấn công có thể gửi nonce đoán được của một request khác để **chiếm trước** key và chặn request thật.

Vì vậy, việc xác minh proof và liên kết nó với **danh tính đáng tin** phải diễn ra trước khi đánh dấu nonce đã dùng, trừ khi hệ thống có một cơ chế khác ngăn được chiếm trước và tấn công từ chối dịch vụ. Đồng thời, nonce không nên được dùng làm tên khóa công khai dễ đoán trong mọi ngữ cảnh.

### 11.2. Replay qua endpoint hoặc phiên bản hợp đồng khác

Nếu cùng khóa ký được dùng ở nhiều API hoặc nhiều phiên bản ký, một request ký cho thao tác A có thể bị thử với thao tác B nếu canonical request thiếu method, path, audience hoặc profile. Dùng khóa tách theo hệ thống và **domain separation**, chẳng hạn prefix phiên bản **API-HMAC-V1**, giúp giảm nhập nhằng; nhưng vẫn phải ký đúng thông tin thao tác.

Với một số giao thức, token có audience để giới hạn resource server; **audience của token** và **ràng buộc chữ ký theo request** giải quyết những vấn đề liên quan nhưng không thay thế nhau.

### 11.3. Log và dữ liệu chẩn đoán cũng có thể trở thành nguồn replay

Không log toàn bộ raw webhook, MAC/signature header, authorization credential hoặc token bí mật trong hệ thống nhiều người truy cập. Nếu cần truy vết:

~~~json
{
  "request_id": "req_901",
  "client_id": "partner_a",
  "operation": "refund.create",
  "verification": "signature_valid",
  "anti_replay": "duplicate",
  "http_status": 409,
  "logged_at": "2026-11-27T08:00:03Z"
}
~~~

Đây là log minh họa **không chứa secret**. Có thể dùng định danh nội bộ của nonce hoặc bản băm có khóa phục vụ điều tra theo chính sách, nhưng cần tránh lưu dữ liệu khiến kẻ có quyền đọc log tái tạo request. Giới hạn quyền đọc log, thời hạn giữ và cardinality của metric; không đưa nonce ngẫu nhiên thành nhãn metric.

## 12. Kiểm thử chống phát lại theo toàn bộ vòng đời request

Chỉ thử một chữ ký đúng và một chữ ký sai là chưa đủ. Kiểm thử cần bao gồm cả **song song, timeout, crash, nhiều node và thay đổi trạng thái nghiệp vụ**.

| Ca kiểm thử | Kỳ vọng |
| --- | --- |
| Request hợp lệ, chữ ký đúng, nonce mới | Qua bước anti-replay và chỉ tiếp tục khi có đủ quyền/nghiệp vụ hợp lệ |
| Request cũ gửi lại nguyên byte, cùng nonce | Không thực thi tác dụng phụ lần hai |
| Cùng request gửi đồng thời đến hai node | Chỉ một claim thành công trong phạm vi đã cam kết |
| Sửa body nhưng giữ signature | Bị từ chối ở bước kiểm chứng toàn vẹn |
| Đổi HTTP method hoặc path đã ký | Chữ ký/proof không còn hợp lệ |
| Sửa timestamp mà giữ chữ ký | Không vượt qua kiểm chứng |
| Timestamp quá cũ hoặc quá xa tương lai | Từ chối theo cửa sổ được công bố |
| Hai client hợp lệ dùng nonce giống nhau | Không gây trùng sai nếu scope replay key tách đúng |
| Nonce quá dài hoặc không đúng định dạng | Từ chối trước khi tạo tải bất thường cho kho |
| Request chưa xác thực cố chiếm nonce | Không ảnh hưởng đến request đã ký hợp lệ |
| Chạy trên nhiều replica có cache riêng | Không có đường bypass kiểm tra replay qua replica |
| Node crash sau khi claim nonce | Có cách phục hồi/tra cứu; không tạo hoàn tiền trùng hoặc mất request im lặng |
| Replay store không sẵn sàng | Không thực hiện thao tác nhạy cảm nếu chính sách fail-closed |
| Retry hợp lệ với nonce mới và cùng Idempotency-Key | Không lặp nghiệp vụ; trả kết quả/trạng thái theo hợp đồng |
| Retry với cùng Idempotency-Key nhưng payload khác | Từ chối theo chính sách không tái sử dụng key |
| Webhook event trùng với proof mới | Không tái thực thi hiệu ứng; phản hồi theo hợp đồng provider |
| Webhook sự kiện đến sai thứ tự | Không làm mất bất biến trạng thái nghiệp vụ |
| Token hợp lệ nhưng thiếu quyền/khác tenant | Không thực hiện nghiệp vụ dù chữ ký/nonce đúng |
| Key ID không còn hoạt động | Từ chối đúng chính sách rotation/thu hồi |
| Proxy thay đổi đường dẫn hoặc encoding | Canonicalization nhất quán, không tạo cách đi vòng kiểm chứng |

Ngoài HTTP status, mỗi test cần quan sát **số lần giao dịch thực hiện, phiên bản trạng thái, sự kiện outbox, email/webhook phát đi và record idempotency**. Một test chỉ thấy 409 khi gửi lặp chưa chứng minh khoản hoàn tiền không bị trừ hai lần.

### 12.1. Kiểm thử tương thích giữa ngôn ngữ và phiên bản

Nếu client Java ký request còn server Node.js xác minh, hãy chuẩn bị **test vector cố định** gồm raw body UTF-8, method, URI/query, timestamp, nonce, expected canonical bytes và expected signature. Test cả Unicode, khóa JSON ở thứ tự khác nhau, khoảng trắng, dấu phần trăm, tham số query trùng và path normalization.

Khi đổi phiên bản chữ ký, nên chạy song song profile cũ/mới trong giai đoạn di chuyển có giới hạn, gắn key ID và signature version rõ ràng; không chấp nhận thuật toán yếu chỉ vì client tự ghi tên thuật toán đó trong header.

## 13. Quy trình thiết kế cho một endpoint nhạy cảm

Giả sử cần bổ sung **POST /v1/refunds** cho nhiều đối tác. Có thể rà soát theo các bước:

1. **Định nghĩa tác dụng phụ và phạm vi quyền:** ai được hoàn tiền, số tiền nào, payment/tenant nào, có hạn mức không?
2. **Chọn cơ chế xác thực nguồn gửi:** OAuth/mTLS/DPoP, HMAC hoặc chữ ký bất đối xứng phù hợp với mô hình tin cậy.
3. **Công bố những byte/trường được ký**, thuật toán, phiên bản, key ID, lưu trữ khóa và rotation.
4. **Công bố freshness:** định dạng timestamp, giới hạn đồng hồ, nonce hoặc request ID, phạm vi duy nhất và thời gian giữ.
5. **Triển khai replay claim nguyên tử** với tính bền vững phù hợp trong môi trường nhiều node và nhiều vùng.
6. **Thiết kế idempotency nghiệp vụ:** khóa/operation ID, trạng thái processing/succeeded/failed, cách retry và tra cứu sau timeout.
7. **Ràng buộc giao dịch và sự kiện:** không tạo hoàn tiền hoặc thông báo trùng; có quy trình phục hồi nếu worker crash.
8. **Công bố HTTP status, Problem Details và retry policy** cho chữ ký sai, request hết hạn, replay, request đang xử lý và lỗi hạ tầng.
9. **Kiểm thử tấn công và lỗi vận hành:** phát lại nguyên byte, chạy đồng thời, đổi path, clock skew, failover, job trùng, webhook đến muộn.
10. **Theo dõi vận hành và ứng phó sự cố:** nhận diện dấu hiệu replay mà không log secret; có cơ chế thu hồi khóa hoặc token bị lộ.

### Tình huống vận dụng

Đối tác **partner_a** gửi một yêu cầu hoàn tiền hợp lệ cho **pay_901**, số tiền **500.000 VND**. Request được ký bằng HMAC, mang timestamp **12:05**, nonce **N1** và Idempotency-Key **K1**. Server chấp nhận timestamp trong khoảng **±5 phút**. Hai instance API xử lý đồng thời; sau khi một instance ghi nhận N1, tiến trình crash trước khi trả response. Đối tác retry cùng giao dịch bằng nonce **N2**, chữ ký mới và cùng K1. Một bên khác lại phát bản sao nguyên byte của request N1 vào lúc **12:07**.

Hãy giải thích:

1. Vì sao cả request N1 ban đầu và bản sao lúc 12:07 có thể **đúng chữ ký**, nhưng chỉ một bản được phép tiếp tục xử lý?
2. Replay store cần key theo những thành phần nào và cần giữ N1 đến lúc nào?
3. Vì sao thao tác kiểm tra rồi ghi nonce phải nguyên tử giữa hai instance?
4. Với N2/K1 của đối tác hợp pháp, server cần tra cứu trạng thái gì trước khi quyết định có thực hiện hoàn tiền?
5. Cần thiết kế record và ranh giới giao dịch như thế nào để tránh **đã khóa nonce nhưng chưa hoàn tiền** và tránh **hoàn tiền trùng**?
6. Nếu webhook xác nhận hoàn tiền bị gửi lặp với chữ ký mới nhưng cùng event ID, consumer nên hành xử ra sao?
7. Khi khóa HMAC bị lộ, vì sao nonce và timestamp **không đủ** chống lại bên có thể ký request mới?

**Hướng giải:** N1 chỉ được đánh dấu một lần qua một thao tác nguyên tử theo danh tính đối tác; bản sao N1 bị phát hiện trùng dù chữ ký vẫn hợp lệ và thời gian còn hạn. Record chống replay phải tồn tại ít nhất hết cửa sổ mà timestamp vẫn được phép sử dụng. N2 là request mới ở tầng chữ ký nhưng có **cùng ý định nghiệp vụ K1**; server tra cứu kết quả hoặc trạng thái xử lý để không hoàn tiền hai lần. Khi crash, hệ thống cần record/transaction và cơ chế phục hồi đáng tin; webhook được dedup theo event ID sau khi xác minh. Nếu khóa ký lộ, cần thu hồi/rotation và hạn chế quyền, không chỉ trông chờ vào nonce mới.

**Điểm cần ghi nhớ:** **Xác minh nguồn gửi không đồng nghĩa chống phát lại**. Chữ ký hoặc proof giúp kiểm chứng nguồn và tính toàn vẹn; **timestamp** giới hạn cửa sổ; **nonce/jti/event ID cùng replay store nguyên tử** giúp phát hiện việc sử dụng lại; **idempotency và bất biến nghiệp vụ** ngăn tác dụng phụ trùng trong retry hợp lệ. Với API nhạy cảm, các lớp này phải được thiết kế thành một **hợp đồng nhất quán, có thể kiểm thử và phục hồi khi sự cố xảy ra**.
