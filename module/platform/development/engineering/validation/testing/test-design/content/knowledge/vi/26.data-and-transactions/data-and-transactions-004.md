# Đầu vào trùng, cập nhật mất dữ liệu và xung đột phiên bản

Các hệ thống xử lý dữ liệu thường nhận nhiều request cùng lúc, nhận lại request sau timeout hoặc cho phép nhiều người dùng chỉnh sửa cùng một bản ghi. Những tình huống này có thể tạo ra ba nhóm lỗi khó phát hiện bằng test tuần tự thông thường:

- **Đầu vào trùng:** cùng một thao tác được gửi hoặc xử lý nhiều lần, dẫn tới tạo bản ghi, thu tiền, trừ tồn kho hoặc phát sự kiện lặp.
- **Cập nhật mất dữ liệu (lost update):** hai tác nhân đọc cùng một trạng thái rồi ghi các thay đổi nối tiếp; lần ghi sau vô tình ghi đè thay đổi của lần ghi trước.
- **Xung đột phiên bản:** một tác nhân cập nhật dựa trên bản dữ liệu đã cũ, trong khi dữ liệu hiện tại đã được thay đổi bởi tác nhân khác.

Ba nhóm lỗi có liên quan nhưng không đồng nhất. Idempotency và deduplication giúp kiểm soát thao tác lặp; concurrency control bảo vệ cập nhật đồng thời; version check giúp phát hiện dữ liệu đã lỗi thời. Thiết kế test cần mô phỏng đúng thứ tự sự kiện, trạng thái ban đầu, thời điểm đọc/ghi và kết quả kỳ vọng.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn xây dựng test cho duplicate input, lost update và version conflict; phân biệt các cơ chế bảo vệ; và kiểm tra dữ liệu cuối cùng, response, side effect cùng khả năng phục hồi.

## 1. Mô hình lỗi khi nhiều request tác động cùng dữ liệu

Một thao tác nghiệp vụ thường có chuỗi bước: nhận request, kiểm tra điều kiện, đọc dữ liệu hiện tại, tính toán, ghi dữ liệu và phát side effect. Nếu các request chạy đồng thời hoặc được gửi lại, các bước này có thể xen kẽ theo thứ tự khác nhau.

Ví dụ, một tài khoản có số dư 1.000.000 đồng. Hai request cùng đọc số dư, mỗi request trừ 700.000 đồng. Nếu cả hai cùng thấy số dư đủ và cùng ghi số dư mới dựa trên giá trị cũ, hệ thống có thể chấp nhận tổng chi 1.400.000 đồng hoặc ghi đè một giao dịch. Một test chỉ gọi từng request tuần tự có thể không phát hiện lỗi này.

Một ví dụ khác: client gửi yêu cầu tạo đơn, server tạo đơn thành công nhưng response bị mất trên mạng. Client gửi lại request vì nghĩ lần đầu thất bại. Nếu server không nhận diện request trùng, hệ thống có thể tạo hai đơn.

Khi thiết kế test, cần phân biệt:

| Nhóm | Câu hỏi cần trả lời | Thuộc tính cần bảo vệ |
|---|---|---|
| Duplicate input | Cùng một ý định nghiệp vụ có bị xử lý nhiều lần không? | Idempotency, uniqueness, deduplication |
| Lost update | Thay đổi của tác nhân này có bị ghi đè bởi tác nhân khác không? | Atomic update, locking, transaction isolation |
| Version conflict | Client có đang ghi dựa trên phiên bản cũ không? | Version check, optimistic concurrency, conflict response |

## 2. Đầu vào trùng và xử lý idempotent

Đầu vào trùng có thể xuất hiện do client retry, người dùng bấm nút nhiều lần, message broker redelivery, webhook gửi lại hoặc hệ thống tích hợp gửi cùng một sự kiện nhiều lần.

Một thao tác được gọi là **idempotent** khi thực hiện lặp lại cùng một ý định trong điều kiện được định nghĩa không làm tăng thêm tác động nghiệp vụ sau lần đầu. Điều đó không nhất thiết có nghĩa response của mọi lần gọi phải giống từng byte. Response có thể chứa metadata khác như thời điểm xử lý hoặc cờ cho biết request đã được nhận trước đó, miễn là trạng thái và side effect tuân thủ hợp đồng.

### 2.1. Phân biệt idempotency với uniqueness

- **Uniqueness** bảo đảm một giá trị hoặc tổ hợp khóa không xuất hiện nhiều lần trong dữ liệu, thường bằng unique constraint.
- **Deduplication** nhận diện một thông điệp hoặc request đã được xử lý để tránh xử lý lại.
- **Idempotency** là thuộc tính của thao tác: lặp cùng ý định không tạo thêm tác động nghiệp vụ.

Một unique constraint có thể ngăn hai bản ghi cùng key nhưng chưa đủ để bảo đảm toàn bộ thao tác idempotent. Ví dụ, service có thể thu tiền ở nhà cung cấp trước rồi mới ghi idempotency key vào database. Nếu ghi database thất bại, lần retry có thể thu tiền lần nữa. Test cần kiểm tra toàn bộ side effect, không chỉ số bản ghi.

### 2.2. Idempotency key

API tạo thanh toán hoặc tạo đơn có thể yêu cầu client gửi một idempotency key. Server lưu key cùng kết quả xử lý để nhận diện lần gọi sau.

~~~http
POST /payments
Idempotency-Key: pay-intent-7f31
Content-Type: application/json

{
  "orderId": "ORD-204",
  "amount": 250000,
  "currency": "VND"
}
~~~

Hợp đồng cần xác định:

- Phạm vi duy nhất của key: toàn hệ thống, theo tài khoản, tenant hay endpoint.
- Thời hạn lưu key và kết quả.
- Cùng key nhưng payload khác được xử lý thế nào.
- Request đồng thời dùng cùng key được điều phối ra sao.
- Response retry trả kết quả cũ hay trạng thái đang xử lý.
- Khi thao tác đầu tiên thất bại một phần, lần retry tiếp theo được xử lý thế nào.
- Key hết hạn hoặc bị tái sử dụng có quy tắc gì.

Không tự giả định mọi API đều phải dùng cùng một chính sách. Expected result phải được lấy từ hợp đồng của endpoint.

### 2.3. Cùng key, cùng payload

Nếu hợp đồng quy định cùng key và cùng payload đại diện cho một ý định, lần gửi lại phải tham chiếu cùng kết quả nghiệp vụ.

Ví dụ test:

| Test ID | Thao tác | Kết quả kỳ vọng |
|---|---|---|
| DUP-KEY-01 | Gửi request hợp lệ lần đầu với key K1 | Tạo một giao dịch và lưu kết quả |
| DUP-KEY-02 | Gửi lại đúng request với K1 | Không tạo giao dịch mới; trả kết quả theo chính sách replay |
| DUP-KEY-03 | Gửi lại nhiều lần với K1 | Số giao dịch và side effect vẫn chỉ tương ứng một ý định |

Kiểm tra cả response, số bản ghi, transaction reference, số lần gọi nhà cung cấp và trạng thái đơn. Không chỉ xác minh HTTP status.

### 2.4. Cùng key, payload khác

Nếu cùng key được dùng cho hai payload khác nhau, server cần có chính sách rõ. Nhiều API từ chối vì key đã gắn với request đầu tiên; một số hệ thống có thể trả kết quả đã lưu mà không xử lý payload sau. Test cần xác minh không âm thầm thực hiện một ý định khác dưới cùng key.

| Test ID | Đầu vào | Kết quả kỳ vọng |
|---|---|---|
| DUP-KEY-04 | K1 + payload ban đầu | Tạo hoặc bắt đầu một thao tác |
| DUP-KEY-05 | K1 + amount khác | Từ chối conflict theo hợp đồng; không tạo giao dịch thứ hai |
| DUP-KEY-06 | K1 + orderId khác | Từ chối hoặc xử lý theo phạm vi key đã công bố; không gắn nhầm kết quả |

Nếu hệ thống so sánh payload bằng hash, cần kiểm tra canonicalization: thứ tự field trong JSON, khoảng trắng hoặc cách biểu diễn tương đương có được coi là cùng payload không. Hợp đồng phải định nghĩa cách chuẩn hóa trước khi hash.

### 2.5. Duplicate message và webhook

Message broker có thể giao lại message khi consumer đã xử lý nhưng chưa ack, hoặc khi kết nối bị ngắt. Nhà cung cấp bên ngoài cũng có thể gửi webhook nhiều lần.

Test nên xác minh:

- Cùng event ID được nhận nhiều lần chỉ tạo một tác động nghiệp vụ.
- Event được ghi nhận đã xử lý trong cùng một transaction phù hợp với cập nhật nghiệp vụ.
- Nếu xử lý thất bại trước khi commit, message có thể được retry an toàn.
- Nếu commit thành công nhưng ack thất bại, redelivery không tạo side effect thứ hai.
- Event đến sai thứ tự được xử lý theo state machine và version policy.

Không nên chỉ mock consumer gọi repository một lần. Cần test với persistence thật hoặc broker tích hợp khi thuộc tính cần chứng minh phụ thuộc vào transaction, uniqueness hay redelivery semantics.

## 3. Cập nhật mất dữ liệu (lost update)

Lost update xảy ra khi hai tác nhân cùng đọc một phiên bản dữ liệu, mỗi bên tính toán một thay đổi, rồi ghi kết quả dựa trên cùng trạng thái cũ. Lần ghi sau có thể ghi đè thay đổi của lần ghi trước.

### 3.1. Ví dụ cập nhật số lượng tồn kho

Tồn kho ban đầu là 10. Hai request cùng đọc giá trị 10:

1. Request A bán 3 sản phẩm, tính giá trị mới là 7.
2. Request B bán 4 sản phẩm, cũng đọc giá trị cũ 10 và tính giá trị mới là 6.
3. A ghi 7.
4. B ghi 6.

Giá trị cuối là 6, trong khi nếu cả hai giao dịch đều hợp lệ thì tồn kho phải là 3. Thay đổi của A đã bị mất.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Read stock = 10
    B->>DB: Read stock = 10
    A->>A: Compute 10 - 3 = 7
    B->>B: Compute 10 - 4 = 6
    A->>DB: Write stock = 7
    B->>DB: Write stock = 6
    Note over DB: Final = 6; update A bị ghi đè
~~~

Test tuần tự có thể chạy A rồi B; khi đó B đọc giá trị 7 và ghi 3, nên test pass. Muốn phát hiện lost update, cần điều khiển hai request đọc cùng trạng thái trước khi cho phép ghi.

### 3.2. Cách tạo interleaving có kiểm soát

Để tái lập lỗi:

1. Chuẩn bị một bản ghi với giá trị ban đầu đã biết.
2. Khởi chạy request A và request B.
3. Đồng bộ để cả hai hoàn tất bước đọc trước khi bước ghi được tiếp tục.
4. Cho phép cả hai cập nhật theo thứ tự đã định.
5. Đọc lại trạng thái cuối từ nguồn dữ liệu.
6. Đối chiếu với invariant nghiệp vụ.

Dùng barrier, latch, test hook hoặc transaction coordination trong môi trường test để tạo điểm đồng bộ. Không dựa vào sleep cố định vì thời gian thực thi có thể thay đổi giữa các lần chạy.

### 3.3. Invariant nghiệp vụ cần kiểm tra

Ví dụ:

- Tồn kho không âm và phản ánh tổng số lượng đã bán.
- Số dư không thấp hơn mức cho phép sau các giao dịch được chấp nhận.
- Tổng số lượt sử dụng coupon không vượt hạn mức.
- Bộ đếm số lần thử không mất cập nhật.
- Hai người cùng sửa hồ sơ không làm mất một trường đã được thay đổi hợp lệ.

Expected result phải được tính từ các thao tác được chấp nhận và chính sách đồng thời. Nếu một request phải bị từ chối vì không đủ tồn kho, test phải kiểm tra response từ chối và trạng thái cuối chỉ phản ánh giao dịch còn lại.

## 4. Xung đột phiên bản và optimistic concurrency

Xung đột phiên bản xảy ra khi client đọc bản ghi ở phiên bản V1, một tác nhân khác cập nhật lên V2, rồi client đầu tiên gửi thay đổi dựa trên V1. Nếu server chấp nhận ghi mù, dữ liệu mới có thể bị ghi đè.

**Optimistic concurrency control** thường gắn một version number, timestamp hoặc ETag với bản ghi. Khi cập nhật, client gửi phiên bản đã đọc. Server chỉ ghi nếu phiên bản hiện tại vẫn khớp.

~~~text
Client A reads record version 4
Client B reads record version 4
Client A updates with expected version 4 -> accepted, current version becomes 5
Client B updates with expected version 4 -> conflict, no overwrite
~~~

### 4.1. Version column

Một bản ghi có thể lưu:

~~~text
id = 42
name = "Project Alpha"
status = "DRAFT"
version = 4
~~~

Update có điều kiện:

~~~sql
UPDATE projects
SET name = :new_name,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
~~~

Nếu số dòng được cập nhật bằng 0, bản ghi không tồn tại hoặc version không còn khớp. Service cần phân biệt hai trường hợp nếu hợp đồng yêu cầu; không nên tự động coi mọi trường hợp là cùng một lỗi.

### 4.2. HTTP ETag và If-Match

API REST có thể trả ETag đại diện cho phiên bản resource:

~~~http
GET /projects/42
~~~

~~~http
ETag: "v4"
~~~

Client gửi update kèm điều kiện:

~~~http
PUT /projects/42
If-Match: "v4"
Content-Type: application/json

{
  "name": "Project Alpha - revised",
  "status": "DRAFT"
}
~~~

Nếu resource đã thay đổi và ETag hiện tại không còn là v4, server thường trả lỗi precondition failed theo hợp đồng HTTP/API (thường là 412). Một API có thể dùng status 409 cho xung đột nghiệp vụ; test cần bám theo hợp đồng cụ thể.

### 4.3. Không tự ghi đè khi version conflict

Khi phát hiện conflict, hệ thống có thể:

- Từ chối update và trả thông tin phiên bản mới.
- Trả representation hiện tại để client so sánh và hợp nhất.
- Yêu cầu client tải lại rồi gửi thao tác mới.
- Áp dụng merge tự động nếu quy tắc nghiệp vụ cho phép.

Không tự retry cùng payload với version cũ vô hạn. Nếu client tải lại bản mới rồi áp dụng lại ý định, đó là một thao tác mới cần được xác minh theo quy tắc merge và quyền cập nhật.

## 5. Pessimistic locking và optimistic locking

Hai cơ chế có mục tiêu giảm xung đột nhưng hành vi khác nhau.

| Cơ chế | Cách hoạt động | Test cần tập trung |
|---|---|---|
| Optimistic locking | Đọc version, chỉ ghi nếu version chưa đổi | Một update thành công, update dựa trên version cũ bị từ chối |
| Pessimistic locking | Khóa dữ liệu trong thời gian transaction | Request thứ hai chờ, timeout hoặc bị từ chối theo lock policy |
| Atomic conditional update | Cập nhật bằng một câu lệnh có điều kiện | Điều kiện được kiểm tra cùng thao tác ghi, không có khoảng hở read-then-write |
| Serializable transaction | Database bảo đảm kết quả tương đương một thứ tự tuần tự | Transaction conflict có thể bị abort và cần retry đúng cách |

Không có một cơ chế phù hợp cho mọi tình huống. Optimistic locking phù hợp khi xung đột hiếm và có thể yêu cầu client xử lý conflict. Pessimistic locking có thể phù hợp khi tranh chấp cao hoặc thao tác cần tuần tự hóa, nhưng cần kiểm tra deadlock và thời gian giữ khóa.

Test cần chạy trên engine database và isolation level được hỗ trợ. Fake repository thường không chứng minh được lock semantics hoặc transaction isolation thật.

## 6. Transaction và ranh giới side effect

Một thao tác có thể cập nhật database rồi phát message hoặc gọi dịch vụ thanh toán. Nếu các bước không được phối hợp đúng, hệ thống có thể lưu dữ liệu nhưng không phát sự kiện, hoặc phát sự kiện dù transaction đã rollback.

### 6.1. Cập nhật database và phát message

Ví dụ service xác nhận đơn:

1. Cập nhật trạng thái đơn thành CONFIRMED.
2. Phát event OrderConfirmed.

Nếu database commit nhưng publish thất bại, hệ thống có trạng thái đã xác nhận nhưng consumer không biết. Nếu publish trước rồi database rollback, consumer có thể xử lý một sự kiện không tương ứng với trạng thái đã commit.

Test có thể cần xác minh transactional outbox hoặc cơ chế tương đương:

- Cập nhật trạng thái và ghi outbox trong cùng transaction.
- Worker phát outbox event.
- Nếu publish lỗi, event vẫn còn để retry.
- Nếu publish thành công nhưng đánh dấu outbox thất bại, lần retry không tạo tác động nghiệp vụ trùng ở consumer.

### 6.2. Không giả định exactly-once end-to-end

Ở nhiều hệ thống phân tán, message có thể được giao ít nhất một lần và consumer cần idempotent. Một broker có thể cung cấp bảo đảm mạnh trong phạm vi nhất định, nhưng điều đó không tự động làm cho toàn bộ luồng database, broker và provider chỉ có một side effect.

Thiết kế test nên xác định:

- Phạm vi của guarantee: producer, broker, consumer hay toàn nghiệp vụ.
- Điểm commit của từng thành phần.
- Cửa sổ lỗi giữa commit và acknowledgement.
- Khóa deduplication và thời hạn lưu.
- Cách reconciliation khi trạng thái không đồng bộ.

## 7. Thiết kế test cho duplicate input

Một test duplicate cần mô tả ý định nghiệp vụ, định danh request, thứ tự gửi, trạng thái ban đầu và side effect cần kiểm tra.

### 7.1. Ma trận tình huống

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| DUP-01 | Gửi một request hợp lệ | Một thao tác nghiệp vụ được tạo |
| DUP-02 | Gửi lại cùng request và cùng key sau thành công | Không tạo thêm thao tác; trả kết quả theo replay policy |
| DUP-03 | Hai request cùng key chạy đồng thời | Chỉ một thao tác được commit |
| DUP-04 | Cùng key nhưng payload khác | Conflict hoặc response theo hợp đồng; không thực hiện payload thứ hai |
| DUP-05 | Request đầu timeout ở client nhưng server đã commit; client retry | Không tạo side effect lần hai |
| DUP-06 | Request đầu thất bại trước commit rồi retry | Có thể xử lý lại theo retry policy, không để trạng thái dở dang |
| DUP-07 | Webhook/event ID được giao lặp | Một lần tác động nghiệp vụ |
| DUP-08 | Key hết hạn rồi được dùng lại | Hành vi theo thời hạn và phạm vi key đã công bố |

### 7.2. Xác minh nhiều lớp

Với mỗi tình huống, kiểm tra:

- Response của lần đầu và lần gửi lại.
- Số bản ghi nghiệp vụ được tạo.
- Số transaction hoặc payment reference.
- Số lần gọi nhà cung cấp hoặc phát message.
- Trạng thái cuối của đối tượng.
- Bản ghi deduplication/idempotency.
- Log và correlation ID để nối các lần gọi.

Một response giống nhau không đủ chứng minh idempotency nếu side effect đã xảy ra hai lần.

## 8. Thiết kế test cho lost update

Test lost update cần tạo đồng thời có kiểm soát. Dữ liệu phải được chọn để hai thay đổi độc lập đều có ý nghĩa và kết quả cuối có thể tính được.

### 8.1. Ví dụ cập nhật hai trường khác nhau

Một hồ sơ có hai trường: địa chỉ và số điện thoại. Người dùng A cập nhật địa chỉ; người dùng B cập nhật số điện thoại. Nếu cả hai gửi toàn bộ object dựa trên cùng snapshot và server ghi đè toàn bộ bản ghi, cập nhật của người đến sau có thể xóa thay đổi của người trước.

Test:

1. Tạo hồ sơ version 1 với địa chỉ A0 và điện thoại P0.
2. A và B cùng đọc version 1.
3. A gửi địa chỉ A1.
4. B gửi điện thoại P1 dựa trên snapshot cũ.
5. Kiểm tra chính sách: server merge theo field, hoặc từ chối B do version conflict.

Không được mặc định server phải merge. Nếu API dùng optimistic locking, kết quả đúng có thể là A thành công, B nhận conflict và dữ liệu giữ địa chỉ A1, điện thoại P0. Client cần tải lại và áp dụng lại thay đổi P1 trong một request mới nếu muốn giữ cả hai.

### 8.2. Ví dụ bộ đếm hoặc số dư

Nếu yêu cầu là tăng bộ đếm thêm 1 cho mỗi event được chấp nhận, gửi N thao tác đồng thời phải làm giá trị tăng đúng N. Nếu một số thao tác bị từ chối theo hạn mức, expected value phải phản ánh chính xác số thao tác được commit.

Với tài khoản tiền, không chỉ kiểm tra số dư cuối. Cần đối chiếu sổ giao dịch, tổng debit/credit và invariant không cho phép chi vượt số dư. Một giá trị cuối có vẻ hợp lệ vẫn có thể che giấu một giao dịch bị mất trong ledger.

### 8.3. Ma trận test

| Test ID | Điều kiện đồng thời | Kết quả kỳ vọng |
|---|---|---|
| LOST-01 | Hai request tăng counter cùng lúc | Counter tăng đúng số thao tác được chấp nhận |
| LOST-02 | Hai request trừ tồn kho với tổng lượng vượt tồn | Chỉ lượng hợp lệ được chấp nhận; tồn kho không âm |
| LOST-03 | Hai người sửa hai trường khác nhau cùng snapshot | Merge hoặc conflict đúng theo update contract; không mất thay đổi âm thầm |
| LOST-04 | Hai request cập nhật cùng một trường | Chính sách last-write-wins, conflict hoặc serialize được thực thi rõ |
| LOST-05 | Một transaction rollback sau khi giữ lock | Không để lại cập nhật một phần hoặc lock bị giữ vô hạn |

## 9. Thiết kế test cho version conflict

Test version conflict cần kiểm tra cả phiên bản được đọc, phiên bản gửi khi update, response và dữ liệu sau conflict.

### 9.1. Trường hợp cơ bản

| Test ID | Thao tác | Kết quả kỳ vọng |
|---|---|---|
| VER-01 | GET bản ghi version 4; PUT với version 4 khi chưa có thay đổi | Update thành công; version tăng lên 5 |
| VER-02 | GET version 4; tác nhân khác cập nhật lên 5; PUT với version 4 | Từ chối conflict; không ghi đè dữ liệu version 5 |
| VER-03 | PUT không gửi version/If-Match khi hợp đồng yêu cầu | Từ chối precondition |
| VER-04 | PUT với version lớn hơn version hiện tại | Từ chối; không tự tạo phiên bản tương lai |
| VER-05 | PUT với ETag sai định dạng hoặc resource khác | Từ chối theo contract; không cập nhật nhầm |
| VER-06 | Client tải lại version 5 rồi gửi update mới | Thành công nếu điều kiện hiện tại còn hợp lệ |

### 9.2. Kiểm tra version tăng đúng

Version thường tăng khi một cập nhật nghiệp vụ thành công. Cần xác định:

- Có tăng khi update không thay đổi giá trị không?
- Có tăng khi chỉ cập nhật metadata không?
- Có tăng khi thao tác bị rollback không?
- Có tăng cho từng row hay từng aggregate?
- Delete và recreate có reset version hay dùng định danh mới?

Test phải theo hợp đồng persistence. Không mặc định mọi database row version đều tăng trong mọi loại thao tác.

### 9.3. ABA problem

Một số hệ thống chỉ so sánh giá trị dữ liệu hiện tại. Dữ liệu có thể đổi từ A sang B rồi trở lại A; client cũ nhìn thấy A và tưởng không có thay đổi. Version counter hoặc ETag đại diện cho phiên bản giúp phân biệt hai trạng thái có cùng giá trị nhưng khác lịch sử cập nhật.

Test có thể:

1. Client A đọc giá trị A ở version 1.
2. Client B đổi A thành B, version 2.
3. Client C đổi B trở lại A, version 3.
4. Client A gửi update với version 1.
5. Xác minh server phát hiện conflict dù giá trị hiện tại lại bằng A.

Chỉ cần test ABA nếu cơ chế versioning hoặc yêu cầu concurrency cần bảo vệ trường hợp này.

## 10. Kết hợp duplicate, lost update và version conflict

Ba nhóm lỗi có thể xuất hiện trong cùng một luồng. Ví dụ client gửi update, server commit nhưng response mất; client retry với version cũ. Nếu server chỉ kiểm tra version mà không nhận diện idempotency key, retry có thể bị trả conflict dù thao tác đầu đã thành công; nếu server bỏ qua version check để replay, nó có thể ghi đè một cập nhật mới hơn.

Hợp đồng cần xác định thứ tự ưu tiên:

- Nhận diện request đã xử lý bằng idempotency key.
- Xác minh payload retry có khớp request gốc.
- Trả kết quả đã lưu cho cùng ý định.
- Chỉ áp dụng version precondition cho thao tác mới.
- Không lặp side effect.

Ví dụ test:

| Test ID | Chuỗi thao tác | Kết quả kỳ vọng |
|---|---|---|
| MIX-01 | Update version 4 với key K; server commit version 5 nhưng response mất; retry cùng key K và payload | Replay kết quả đã commit; không tăng version hoặc side effect lần hai |
| MIX-02 | Update version 4 với key K; tác nhân khác cập nhật version 5; retry key K với payload khác | Từ chối key reuse/payload mismatch; không ghi đè version 5 |
| MIX-03 | Hai key khác nhau cùng update version 4 | Một update thành công; update còn lại conflict hoặc được serialize theo contract |

## 11. Transaction, isolation và test trên database thật

Test double thường không đủ để chứng minh lost update hoặc version check hoạt động trên engine database thực tế. Cần integration test với cùng loại database, schema, unique constraint và isolation level mà ứng dụng hỗ trợ.

Các mức isolation có thể tạo ra hành vi khác nhau. Ví dụ, ở một số cấu hình READ COMMITTED, hai transaction có thể cùng đọc một giá trị rồi ghi đè nếu ứng dụng thực hiện read-compute-write mà không khóa hoặc kiểm tra version. SERIALIZABLE có thể abort một transaction để bảo vệ tính tương đương tuần tự, nhưng ứng dụng phải xử lý serialization failure đúng cách.

Test cần ghi:

- Engine và version database.
- Isolation level.
- Index và constraint liên quan.
- Transaction boundary.
- Cách đồng bộ hai worker.
- Thứ tự commit/rollback.
- Retry policy khi deadlock hoặc serialization failure.

Không nên kết luận concurrency correctness chỉ từ một lần chạy thành công. Chạy lặp với barrier có kiểm soát, kiểm tra invariant sau mỗi lần và giữ log đủ để phân tích interleaving.

## 12. Dữ liệu và bằng chứng cần lưu

Với test đồng thời, request/response riêng lẻ thường chưa đủ. Cần lưu dấu vết để tái dựng thứ tự đọc/ghi.

| Bằng chứng | Mục đích |
|---|---|
| Initial state / fixture ID | Biết dữ liệu ban đầu |
| Request ID và idempotency key | Nhận diện request lặp |
| Actor / client ID | Biết tác nhân nào thực hiện thao tác |
| Version / ETag | Xác định phiên bản được đọc và ghi |
| Start/end timestamp | Hỗ trợ dựng timeline |
| Read/write event log | Xác định interleaving |
| Transaction ID | Liên kết các thao tác database |
| Message/event ID | Phát hiện duplicate hoặc redelivery |
| Final database state | Xác minh invariant sau cùng |
| External side effect reference | Xác minh không thu tiền/gửi thông báo lặp |

Đồng hồ timestamp có thể không đủ để xác định thứ tự chính xác khi các thao tác xảy ra rất gần nhau hoặc qua nhiều máy. Nếu cần, dùng sequence number, trace span hoặc test barrier để ghi nhận thứ tự nhân quả.

## 13. Quy trình thiết kế test

1. **Xác định invariant:** viết rõ điều gì không được xảy ra, ví dụ một ý định chỉ tạo một giao dịch.
2. **Xác định khóa định danh:** request ID, idempotency key, event ID hoặc version.
3. **Xác định trạng thái ban đầu:** bản ghi, version, số dư, tồn kho, lịch sử và side effect hiện có.
4. **Thiết kế thứ tự thao tác:** tuần tự, retry, đồng thời, xen kẽ đọc/ghi hoặc redelivery.
5. **Chọn cơ chế bảo vệ:** uniqueness, deduplication, atomic update, lock hoặc optimistic version check.
6. **Đặt điểm đồng bộ:** dùng barrier/latch hoặc hook để tái lập race condition.
7. **Xác định response:** success, replay, conflict, precondition failed, retryable error hoặc reject.
8. **Kiểm tra trạng thái cuối:** dữ liệu, version, ledger, message và side effect.
9. **Chạy lặp có kiểm soát:** xác minh test ổn định và không phụ thuộc timing ngẫu nhiên.
10. **Truy vết:** liên kết test với requirement, API contract, invariant và cơ chế concurrency.

### 13.1. Checklist review

- Cùng một ý định được nhận diện qua khóa nào?
- Cùng key nhưng payload khác được xử lý ra sao?
- Request đồng thời dùng cùng key có tạo đúng một thao tác không?
- Retry sau timeout có thể lặp side effect không?
- Hai tác nhân đọc cùng version rồi ghi có làm mất cập nhật không?
- Version có tăng đúng khi commit và giữ nguyên khi rollback không?
- Client dùng version cũ nhận conflict theo hợp đồng không?
- Conflict có để lại dữ liệu hoặc side effect một phần không?
- Transaction, lock và isolation đã được kiểm tra trên engine thật chưa?
- Test có điều khiển interleaving bằng barrier thay vì sleep không?
- Có xác minh invariant trên dữ liệu cuối và ledger/event không?
- Có lưu request ID, version, transaction ID và timeline để tái lập không?

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra response của request retry | Bỏ sót giao dịch hoặc side effect bị lặp | Kiểm tra dữ liệu và tác động bên ngoài |
| Chỉ dùng unique constraint để kết luận idempotent | Side effect ngoài database vẫn có thể lặp | Kiểm tra toàn bộ luồng và điểm commit |
| Chỉ test request đồng thời bằng cách chạy gần nhau | Không bảo đảm tạo đúng race condition | Dùng barrier hoặc test hook có kiểm soát |
| Chỉ kiểm tra trạng thái cuối mà không có ledger | Có thể bỏ sót giao dịch bị mất hoặc ghi trùng | Đối chiếu sổ giao dịch và event |
| Dùng last-write-wins mà không có yêu cầu | Mất thay đổi âm thầm | Chốt conflict/merge policy |
| Tự retry update với version cũ | Ghi đè dữ liệu mới hoặc lặp side effect | Tải lại, hợp nhất và gửi thao tác mới theo contract |
| Coi 409 và 412 luôn tương đương | Client xử lý sai loại conflict | Xác minh status và error schema của API |
| Dùng mock database để chứng minh locking | Bỏ sót semantics của engine thật | Chạy integration test trên database phù hợp |
| Dùng sleep cố định để tạo interleaving | Test flaky và khó tái lập | Dùng barrier/latch và event coordination |
| Không kiểm tra rollback | Dữ liệu dở dang sau lỗi | Xác minh atomicity và cleanup |

## 15. Kết luận

Đầu vào trùng, lost update và version conflict là các vấn đề khác nhau của xử lý đồng thời. Idempotency key và deduplication giúp một ý định được xử lý an toàn khi request hoặc message được gửi lại. Atomic update, transaction, locking và optimistic concurrency giúp bảo vệ thay đổi khi nhiều tác nhân cùng ghi. Version hoặc ETag cho phép phát hiện client đang cập nhật từ dữ liệu đã lỗi thời.

Thiết kế test cần mô tả chính xác trạng thái ban đầu, định danh request, phiên bản, thứ tự đọc/ghi và các side effect cần bảo vệ. Hãy tạo interleaving có kiểm soát, kiểm tra invariant trên dữ liệu cuối, xác minh conflict response và chạy các ca phụ thuộc transaction/locking trên database thật. Khi mỗi test có expected result, bằng chứng và liên kết tới yêu cầu, nhóm có thể phát hiện lỗi đồng thời và ngăn chúng tái xuất hiện một cách đáng tin cậy.
# Đầu vào trùng, cập nhật mất dữ liệu và xung đột phiên bản

Một hệ thống dữ liệu có thể nhận cùng một yêu cầu nhiều lần, hoặc nhiều người dùng cùng đọc rồi cập nhật một bản ghi. Nếu không có quy tắc nhận diện và kiểm soát tranh chấp, hệ thống có thể tạo bản ghi trùng, ghi đè thay đổi của người khác, giảm tồn kho sai hoặc lưu một trạng thái không còn thỏa quy tắc nghiệp vụ.

Ba tình huống thường gặp cần được phân biệt khi thiết kế test:

- **Đầu vào trùng:** cùng một dữ liệu hoặc cùng một ý định được gửi nhiều lần, dẫn đến nguy cơ tạo bản ghi hay side effect trùng.
- **Cập nhật mất dữ liệu (lost update):** hai giao dịch cùng đọc một giá trị cũ rồi ghi kết quả riêng; lần ghi sau có thể xóa tác động của lần ghi trước.
- **Xung đột phiên bản (version conflict):** một client gửi thay đổi dựa trên một phiên bản dữ liệu đã cũ; hệ thống cần phát hiện và yêu cầu xử lý lại theo quy tắc.

Các lỗi này có thể xuất hiện riêng lẻ hoặc kết hợp. Ví dụ một request tạo đơn được gửi đồng thời hai lần, trong khi hai worker cùng cập nhật số lượng tồn kho. Thiết kế test cần mô hình hóa dữ liệu ban đầu, lịch thực thi, điều kiện tranh chấp, kết quả kỳ vọng và bất biến phải giữ sau mọi giao dịch.

## 1. Vì sao đầu vào trùng và xung đột dữ liệu nguy hiểm?

Trong ứng dụng nhiều người dùng hoặc nhiều worker, việc một dữ liệu được gửi lại hay một bản ghi được cập nhật từ nhiều nơi là bình thường. Mạng có thể timeout, người dùng mở nhiều tab, message broker giao lại message và các tiến trình có thể chạy song song.

Nếu hệ thống giả định mọi request chỉ đến một lần và mọi cập nhật diễn ra tuần tự, những tình huống cạnh tranh sẽ tạo ra lỗi khó tái hiện.

Ví dụ:

- Người dùng bấm nút tạo đơn hai lần, tạo hai đơn giống nhau.
- Hai worker cùng xử lý một message nhập kho, cộng tồn kho hai lần.
- Hai nhân viên sửa cùng một hồ sơ; thay đổi của người lưu sau ghi đè thay đổi trước.
- Hai giao dịch cùng đặt chỗ cuối cùng và cả hai đều được xác nhận.
- Một client gửi bản cập nhật dựa trên version cũ, làm mất chỉnh sửa mới nhất.
- Một file import có hai dòng cùng mã tham chiếu, tạo hai bản ghi cho cùng một đối tượng nghiệp vụ.

Hậu quả không chỉ là dữ liệu trùng hoặc sai. Nó có thể kéo theo thanh toán trùng, thông báo trùng, sai báo cáo, vi phạm quyền truy cập hoặc không thể đối soát.

## 2. Phân loại đầu vào trùng

Không phải hai request có dữ liệu giống nhau đều là bản sao. Trước khi viết test, cần xác định hệ thống đang nhận diện trùng theo ý định, định danh hay quy tắc nghiệp vụ nào.

| Loại | Mô tả | Ví dụ | Câu hỏi thiết kế test |
|---|---|---|---|
| Retry cùng thao tác | Cùng một ý định được gửi lại | POST thanh toán sau timeout | Có tạo một hiệu ứng duy nhất không? |
| Trùng định danh nghiệp vụ | Hai request cùng external reference | Hai đơn cùng mã đơn từ hệ thống nguồn | Có ràng buộc duy nhất không? |
| Trùng dòng trong một lô | Một file có cùng key ở nhiều dòng | CSV lặp mã nhân viên | Từ chối, bỏ qua hay gộp theo quy tắc nào? |
| Trùng giữa các lô | Một bản ghi đã được import trước đó | Chạy lại file import | Có tạo bản ghi mới không? |
| Message giao lại | Cùng event được consumer nhận nhiều lần | Event OrderCreated được giao lại | Consumer có áp dụng hiệu ứng lần hai không? |
| Cùng payload, ý định mới | Hai thao tác độc lập có dữ liệu giống nhau | Hai đơn hàng cùng sản phẩm và số lượng | Có bị gộp nhầm không? |
| Trùng sau chuẩn hóa | Khác biểu diễn nhưng cùng khóa chuẩn hóa | Email khác chữ hoa/thường | Quy tắc chuẩn hóa có được áp dụng nhất quán không? |

### 2.1. Cùng payload không nhất thiết là cùng ý định

Hai người dùng có thể hợp lệ khi tạo hai đơn giống hệt nhau. Nếu hệ thống deduplicate chỉ dựa trên nội dung payload, nó có thể xóa nhầm một thao tác mới.

Ngược lại, cùng một ý định có thể được gửi với request ID khác nhau do client retry. Nếu server chỉ so sánh request ID, nó có thể không nhận ra bản gửi lại.

Vì vậy, cần xác định định danh của thao tác logic, chẳng hạn:

- Idempotency key.
- External reference do hệ thống nguồn cấp.
- Business key như mã đơn hoặc mã giao dịch.
- Event ID trong message.
- Khóa tự nhiên sau khi chuẩn hóa.

Mỗi loại định danh có scope và thời hạn khác nhau. Không nên thay thế chúng bằng một quy tắc so sánh payload chung chung.

### 2.2. Trùng do chuẩn hóa dữ liệu

Một số giá trị khác nhau về cách biểu diễn nhưng tương đương theo nghiệp vụ:

- Email có thể không phân biệt chữ hoa và chữ thường theo chính sách hệ thống.
- Mã khách hàng có thể bỏ khoảng trắng đầu/cuối.
- Số điện thoại có thể được chuẩn hóa về một định dạng quốc tế.
- Chuỗi Unicode có thể có nhiều dạng biểu diễn tương đương.
- Ngày giờ có thể biểu diễn cùng một thời điểm ở các múi giờ khác nhau.

Test cần xác minh quy tắc chuẩn hóa trước khi kiểm tra duy nhất. Không được tự giả định mọi trường đều nên chuyển chữ thường hoặc bỏ dấu; cách chuẩn hóa phải đến từ contract.

## 3. Cập nhật mất dữ liệu là gì?

Lost update xảy ra khi hai giao dịch đọc cùng một phiên bản dữ liệu, tính toán thay đổi riêng rồi ghi lại. Một giao dịch có thể ghi đè kết quả của giao dịch kia dù cả hai đều được thực hiện thành công.

Giả sử tồn kho ban đầu là 10:

1. Giao dịch A đọc tồn kho 10.
2. Giao dịch B cũng đọc tồn kho 10.
3. A bán 2 sản phẩm và ghi tồn kho 8.
4. B bán 3 sản phẩm dựa trên giá trị đã đọc là 10 và ghi tồn kho 7.

Kết quả cuối là 7, trong khi tồn kho đúng phải là 5. Phép cập nhật của A đã bị mất.

~~~text
Thời điểm    Giao dịch A             Giao dịch B             Tồn kho lưu
T0           -                       -                       10
T1           READ -> 10              -                       10
T2           -                       READ -> 10              10
T3           Tính 10 - 2 = 8         -                       10
T4           WRITE 8                 -                       8
T5           -                       Tính 10 - 3 = 7         8
T6           -                       WRITE 7                 7

Kết quả thực tế: 7
Kết quả đúng:    5
~~~

Lỗi không nhất thiết làm request thất bại. Cả hai response có thể trả thành công, nhưng trạng thái cuối sai. Vì vậy test chỉ kiểm tra HTTP 200 hoặc số lần gọi API là chưa đủ.

### 3.1. Lost update khác với duplicate request

Duplicate request là một thao tác bị thực hiện nhiều lần. Lost update là hai hoặc nhiều thao tác khác nhau cùng ghi dựa trên dữ liệu cũ.

Ví dụ:

- Hai lần gửi cùng yêu cầu tăng tồn kho 5 đơn vị có thể là duplicate.
- Một người nhập thêm 5 sản phẩm và người khác xuất 3 sản phẩm là hai thao tác hợp lệ; nếu kết quả ghi đè nhau thì là lost update.

Một hệ thống có thể xử lý duplicate bằng idempotency key nhưng vẫn có lost update nếu không kiểm soát version. Ngược lại, optimistic locking có thể phát hiện ghi trên version cũ nhưng không tự ngăn một thao tác logic bị gửi lại với key mới.

### 3.2. Lost update và write skew

Write skew là một dạng bất thường khác: hai giao dịch đọc cùng một tập dữ liệu rồi cập nhật các bản ghi khác nhau, nhưng kết quả kết hợp vi phạm một invariant.

Ví dụ quy tắc yêu cầu luôn có ít nhất một bác sĩ trực:

- A đọc thấy bác sĩ B đang trực, rồi cập nhật trạng thái của A thành nghỉ.
- B đọc thấy bác sĩ A đang trực, rồi cập nhật trạng thái của B thành nghỉ.
- Hai giao dịch ghi hai bản ghi khác nhau nên có thể không ghi đè cùng một row.
- Kết quả cuối không còn ai trực.

Đây không phải lost update trên cùng một trường. Test cần kiểm tra invariant ở cấp tập dữ liệu và chọn cơ chế bảo vệ phù hợp, chẳng hạn khóa một tài nguyên điều phối chung hoặc isolation mạnh hơn.

## 4. Xung đột phiên bản là gì?

Xung đột phiên bản xảy ra khi một client đọc dữ liệu ở version V, sau đó một client khác đã cập nhật lên version mới, nhưng client đầu vẫn gửi thay đổi dựa trên version cũ.

Ví dụ hồ sơ khách hàng:

1. Nhân viên A đọc hồ sơ version 12.
2. Nhân viên B cũng đọc version 12.
3. B đổi số điện thoại và lưu thành version 13.
4. A đổi địa chỉ nhưng gửi bản cập nhật với version 12.

Nếu server chấp nhận bản cập nhật của A mà không kiểm tra version, dữ liệu của B có thể bị ghi đè. Nếu server kiểm tra version, nó phát hiện dữ liệu đã thay đổi và trả conflict để A tải lại, so sánh hoặc hợp nhất.

### 4.1. Version có thể được biểu diễn thế nào?

Các cách thường gặp:

- Số nguyên tăng dần trong cột version.
- Timestamp hoặc revision number do server quản lý.
- ETag đại diện cho representation.
- Sequence number hoặc generation ID.
- Token phiên bản trong một API contract.

Version cần được thay đổi theo quy tắc nhất quán. Timestamp có thể không đủ nếu độ phân giải thấp hoặc hai cập nhật xảy ra gần nhau; một số nguyên tăng dần hoặc token revision thường dễ so sánh hơn.

### 4.2. Optimistic concurrency control

Optimistic concurrency control (OCC) giả định xung đột không xảy ra thường xuyên. Client đọc dữ liệu cùng version, sửa dữ liệu cục bộ rồi gửi cập nhật kèm version đã đọc. Server chỉ chấp nhận nếu version hiện tại vẫn khớp.

Ví dụ SQL:

~~~sql
UPDATE inventory
SET quantity = 8,
    version = version + 1
WHERE sku = 'SKU-01'
  AND version = 12;
~~~

Nếu một row được cập nhật, request đã ghi thành công trên version mong đợi. Nếu không có row nào được cập nhật, version có thể đã thay đổi hoặc bản ghi không còn tồn tại; API cần phân biệt các trường hợp theo contract.

OCC thường được dùng cho hồ sơ, tài liệu, cấu hình hoặc dữ liệu mà tranh chấp tương đối ít. Test cần xác minh cả trường hợp thành công và trường hợp version cũ.

### 4.3. Pessimistic locking

Pessimistic locking giả định tranh chấp có thể xảy ra và khóa tài nguyên để giao dịch khác phải chờ hoặc không thể cập nhật cùng lúc.

Ví dụ trong một transaction:

~~~sql
BEGIN;

SELECT quantity
FROM inventory
WHERE sku = 'SKU-01'
FOR UPDATE;

UPDATE inventory
SET quantity = quantity - 2
WHERE sku = 'SKU-01';

COMMIT;
~~~

Khóa hàng giúp tuần tự hóa cập nhật trên bản ghi theo semantics của database. Cách này có thể phù hợp với tồn kho hoặc số dư có tranh chấp cao, nhưng cần kiểm thử thời gian chờ, deadlock, timeout và khả năng phục hồi.

Không nên viết test khẳng định hệ thống phải dùng một loại lock cụ thể nếu contract chỉ yêu cầu invariant. Test ở mức tích hợp nên xác minh kết quả quan sát được; test cơ chế nội bộ chỉ cần khi kiến trúc hoặc yêu cầu vận hành đòi hỏi.

## 5. Cách phát hiện xung đột qua version

### 5.1. Version column

Client đọc:

~~~json
{
  "id": "profile-42",
  "displayName": "An",
  "version": 12
}
~~~

Client gửi cập nhật:

~~~http
PUT /profiles/profile-42
Content-Type: application/json

{
  "displayName": "An Nguyen",
  "version": 12
}
~~~

Nếu version hiện tại vẫn là 12, server cập nhật và tăng lên 13. Nếu version đã là 13, server từ chối ghi trên dữ liệu cũ.

### 5.2. ETag và If-Match

HTTP API có thể dùng ETag để biểu diễn version của resource:

~~~http
GET /profiles/profile-42
~~~

Response:

~~~http
HTTP/1.1 200 OK
ETag: "profile-v12"
Content-Type: application/json

{"id":"profile-42","displayName":"An"}
~~~

Khi cập nhật, client gửi điều kiện:

~~~http
PUT /profiles/profile-42
If-Match: "profile-v12"
Content-Type: application/json

{"id":"profile-42","displayName":"An Nguyen"}
~~~

Nếu representation đã đổi và ETag không còn khớp, server có thể trả 412 Precondition Failed. Đây là cách thể hiện điều kiện cập nhật không còn đúng.

Một API cũng có thể dùng 409 Conflict cho xung đột nghiệp vụ hoặc version theo contract riêng. Test phải căn cứ status code và error body được công bố, không tự giả định mọi conflict đều dùng cùng mã.

### 5.3. Phân biệt 409 và 412

| Mã | Ý nghĩa thường gặp | Ví dụ test |
|---|---|---|
| 409 Conflict | Request không thể hoàn tất do trạng thái hiện tại của tài nguyên hoặc xung đột nghiệp vụ | Tạo đối tượng có business key đã tồn tại |
| 412 Precondition Failed | Điều kiện trong request như If-Match không thỏa | Cập nhật resource bằng ETag cũ |

API có thể định nghĩa chi tiết khác nhau. Test cần xác minh cả status, error code, thông tin version hiện tại nếu được phép trả và việc không có thay đổi ngoài ý muốn.

## 6. Ràng buộc duy nhất để bảo vệ dữ liệu trùng

Kiểm tra duplicate chỉ ở tầng ứng dụng có thể không đủ. Hai request đồng thời có thể cùng kiểm tra “chưa tồn tại” trước khi một request ghi dữ liệu.

Ví dụ:

1. Request A kiểm tra external_order_id = EXT-100, chưa có.
2. Request B cũng kiểm tra EXT-100, chưa có.
3. A insert.
4. B insert.

Nếu không có unique constraint, cả hai có thể tạo bản ghi trùng.

### 6.1. Unique constraint là lớp bảo vệ cuối

Một constraint có thể được định nghĩa:

~~~sql
CREATE UNIQUE INDEX uq_orders_external_ref
ON orders (tenant_id, external_order_id);
~~~

Scope trong ví dụ là tenant cộng external reference. Cần chọn đúng khóa theo nghiệp vụ. Nếu external reference chỉ duy nhất trong từng merchant, không nên đặt constraint toàn hệ thống hoặc bỏ tenant khỏi khóa.

### 6.2. Test unique constraint dưới tải đồng thời

Test cần gửi hai request với cùng business key đồng thời, sau đó kiểm tra:

- Chỉ một bản ghi được tạo.
- Request còn lại nhận lỗi conflict hoặc kết quả đã có theo contract.
- Không có side effect phụ được thực hiện hai lần.
- Không có bản ghi dở dang.
- Một request khác tenant có cùng external reference vẫn được phép nếu scope quy định như vậy.

Không chỉ test tuần tự hai lần. Test tuần tự có thể pass dù race condition vẫn tồn tại.

### 6.3. Unique constraint và idempotency key giải quyết hai mục tiêu

Idempotency key nhận diện retry của cùng một thao tác logic. Business unique constraint bảo vệ tính duy nhất của dữ liệu theo quy tắc nghiệp vụ.

Ví dụ hai request có hai idempotency key khác nhau nhưng cùng external_order_id. Idempotency không gộp chúng vì key khác; unique constraint vẫn ngăn tạo hai đơn có cùng external reference.

Ngược lại, hai retry cùng idempotency key nhưng khác external reference cần được xử lý theo quy tắc key mismatch. Hai cơ chế nên được kiểm thử riêng và trong các tình huống kết hợp.

## 7. Transaction isolation và các bất thường cần biết

Transaction isolation quy định mức độ một giao dịch nhìn thấy thay đổi của giao dịch khác. Mức isolation và hành vi cụ thể phụ thuộc database engine, cấu hình và loại câu lệnh.

Các khái niệm thường gặp:

| Hiện tượng | Mô tả | Rủi ro |
|---|---|---|
| Dirty read | Đọc dữ liệu chưa commit của transaction khác | Dùng dữ liệu có thể bị rollback |
| Non-repeatable read | Đọc cùng row hai lần trong một transaction nhưng nhận giá trị khác | Quyết định dựa trên snapshot không ổn định |
| Phantom read | Truy vấn cùng điều kiện nhưng tập row thay đổi | Invariant theo tập dữ liệu có thể bị phá |
| Lost update | Ghi đè thay đổi của transaction khác | Mất cập nhật |
| Write skew | Giao dịch cập nhật các row khác nhau dựa trên cùng giả định cũ | Vi phạm invariant tổng thể |
| Serialization failure | Database phát hiện lịch thực thi không thể tuần tự hóa | Transaction phải retry hoặc báo lỗi |

### 7.1. Không suy ra isolation chỉ từ tên mức

READ COMMITTED, REPEATABLE READ và SERIALIZABLE có semantics khác nhau giữa các hệ quản trị. Một số database dùng snapshot isolation; một số khóa row hoặc predicate theo cách khác.

Khi thiết kế test:

- Xác định database engine và isolation được dùng trong môi trường mục tiêu.
- Đọc contract hoặc cấu hình transaction có liên quan.
- Tạo lịch thực thi rõ ràng để kích hoạt tình huống.
- Kiểm tra trạng thái cuối và invariant.
- Không giả định một mức isolation tự động ngăn mọi dạng write skew hoặc lost update.

### 7.2. Serialization failure không nhất thiết là lỗi sản phẩm

Ở isolation mạnh, database có thể chủ động hủy một transaction để ngăn lịch thực thi không an toàn. Nếu contract cho phép retry transaction, ứng dụng cần retry toàn bộ đơn vị công việc với dữ liệu mới.

Test cần phân biệt:

- Database từ chối transaction theo cơ chế bảo vệ.
- Ứng dụng xử lý retry đúng.
- Ứng dụng trả lỗi có thể hiểu được khi không thể retry.
- Không có side effect ngoài transaction bị nhân đôi khi retry.

### 7.3. Deadlock và lock timeout

Hai transaction có thể khóa tài nguyên theo thứ tự khác nhau và chờ lẫn nhau. Database thường chọn một transaction làm nạn nhân hoặc trả lỗi timeout.

Test nên:

- Tạo lịch khóa có kiểm soát.
- Xác định transaction nào có thể bị rollback.
- Xác minh transaction được retry hoặc báo lỗi theo contract.
- Kiểm tra dữ liệu sau rollback.
- Kiểm tra side effect ngoài database không bị lặp.
- Ghi log transaction ID và mã lỗi để điều tra.

Không dùng sleep cố định để cố tạo deadlock. Dùng barrier hoặc hook tại điểm lấy khóa để tạo lịch thực thi lặp lại được.

## 8. Thiết kế oracle cho dữ liệu và giao dịch

Oracle phải kiểm tra điều hệ thống cần bảo đảm, không chỉ response của từng request.

Các nhóm oracle:

- **Uniqueness:** số bản ghi theo business key không vượt quy tắc.
- **Conservation:** tổng số lượng hoặc số dư thay đổi đúng theo các giao dịch đã commit.
- **Version monotonicity:** version tăng theo quy tắc và không bị quay lùi.
- **No lost update:** mọi thao tác được chấp nhận đều có tác động trong trạng thái cuối hoặc được báo conflict rõ ràng.
- **Atomicity:** transaction thành công có đủ thay đổi; transaction rollback không để lại một phần thay đổi.
- **Isolation:** caller hoặc transaction không đọc/ghi dữ liệu ngoài scope.
- **Auditability:** lịch sử thể hiện được ai thay đổi, version nào và kết quả ra sao.

### 8.1. Kiểm tra trạng thái cuối bằng mô hình độc lập

Với tồn kho, có thể duy trì một ledger test:

~~~text
Tồn đầu kỳ:             20
Nhập kho đã commit:     +8
Xuất kho đã commit:      -5
Hủy giữ chỗ đã commit:   +2
Tồn kỳ vọng:             25
~~~

Sau khi chạy các giao dịch song song, đọc trạng thái từ nguồn dữ liệu có thẩm quyền và so sánh với ledger. Không tính các request bị từ chối hoặc rollback như giao dịch đã commit.

### 8.2. Kiểm tra mọi request

Với mỗi request, ghi nhận:

- Request ID và actor.
- Business key hoặc operation ID.
- Version đọc ban đầu.
- Version gửi khi cập nhật.
- Response và error code.
- Transaction commit hoặc rollback.
- Side effect đã phát.

Từ dữ liệu đó, có thể phân loại request thành thành công, conflict, duplicate, retry hoặc lỗi môi trường. Không kết luận một request bị mất chỉ từ trạng thái cuối nếu chưa biết contract có cho phép từ chối xung đột hay không.

## 9. Thiết kế test cho đầu vào trùng

Một ma trận cơ bản cần bao gồm:

| ID | Tình huống | Đầu vào | Expected |
|---|---|---|---|
| DUP-01 | Key mới | Business key chưa tồn tại | Tạo đúng một bản ghi |
| DUP-02 | Cùng key, cùng payload | Gửi lại request | Không tạo bản ghi hoặc side effect thứ hai |
| DUP-03 | Cùng key, payload khác | Thay đổi trường nghiệp vụ | Conflict hoặc lỗi mismatch theo contract |
| DUP-04 | Key mới, business key cũ | Dùng idempotency key khác nhưng external reference trùng | Constraint nghiệp vụ ngăn bản ghi trùng |
| DUP-05 | Cùng payload, key mới | Hai ý định độc lập | Xử lý theo contract, không gộp chỉ vì payload giống |
| DUP-06 | Hai request đồng thời | Cùng business key | Chỉ một bản ghi hoặc kết quả conflict rõ ràng |
| DUP-07 | Trùng trong một file | Hai dòng cùng khóa | Từ chối, bỏ qua hoặc xử lý theo quy tắc import |
| DUP-08 | Trùng giữa hai lần import | Chạy lại file | Không tạo trùng ngoài chính sách |
| DUP-09 | Chuẩn hóa | Khác cách viết nhưng cùng khóa chuẩn hóa | Xử lý theo quy tắc canonicalization |
| DUP-10 | Tenant khác | Cùng key trong scope khác | Cách ly theo tenant |

### 9.1. Ví dụ test import trùng

Giả sử mỗi nhân viên có employee_code duy nhất trong một công ty.

| Trường | Nội dung |
|---|---|
| Test ID | TC-DUP-IMPORT-001 |
| Requirement | REQ-IMPORT-UNIQUE-01 |
| Tiền điều kiện | Công ty C-01 có employee_code E-100 |
| Đầu vào | File có hai dòng E-200 và một dòng E-100 đã tồn tại |
| Hành động | Import file |
| Expected | Kết quả theo chính sách: từ chối toàn lô, bỏ qua dòng trùng hoặc báo lỗi theo dòng |
| Invariant | Mỗi employee_code chỉ có một nhân viên trong C-01 |
| Oracle | Bảng nhân viên, import report và audit |

Điểm quan trọng là chính sách import phải được xác nhận trước. Một hệ thống có thể xử lý theo kiểu atomic toàn lô hoặc partial success; expected result sẽ khác nhau.

## 10. Thiết kế test cho lost update

Để tái hiện lost update, cần tạo hai transaction cùng đọc một version trước khi transaction nào ghi. Nếu chỉ chạy hai request liên tiếp, transaction thứ hai có thể đọc giá trị mới và test không tạo được tranh chấp.

### 10.1. Lịch thực thi có kiểm soát

Ví dụ hai người dùng cùng sửa hồ sơ:

~~~text
Thiết lập: hồ sơ version=5, address="A", phone="111"

Client A                  Client B                  Server
GET profile               GET profile               trả version 5 cho cả hai
Sửa address="B"            Sửa phone="222"
PUT version=5             -                         A được chấp nhận, version=6
-                         PUT version=5             B bị conflict
GET latest                -                         trả version=6
Hợp nhất thay đổi          -                         nếu chính sách cho phép
PUT version=6             -                         version=7

Kết quả: address="B", phone="222"
~~~

Nếu hệ thống không có version check hoặc khóa phù hợp, request B có thể ghi một representation cũ và xóa thay đổi address của A.

### 10.2. Test case mẫu: optimistic locking

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-OPT-001 |
| Requirement | REQ-DATA-VERSION-01 |
| Tiền điều kiện | Hồ sơ tồn tại ở version 5 |
| Đầu vào | Hai client cùng đọc version 5; A đổi address, B đổi phone |
| Hành động | A cập nhật trước; B gửi update với version 5 sau đó |
| Expected A | Thành công; version tăng thành 6 |
| Expected B | Conflict theo contract; không ghi đè dữ liệu của A |
| Invariant | Thay đổi của A còn nguyên; B không bị báo thành công giả |
| Oracle | Resource representation, version, audit và response |

Test này cần xác định B bị từ chối toàn bộ update hay hệ thống có cơ chế merge field. Không được tự giả định merge nếu contract không quy định.

### 10.3. Test case mẫu: cập nhật số lượng đồng thời

Giả sử tồn kho ban đầu 10, hai yêu cầu xuất lần lượt 2 và 3 sản phẩm.

| Trường | Nội dung |
|---|---|
| Test ID | TC-CONC-LOST-002 |
| Requirement | REQ-INVENTORY-CONSISTENCY-02 |
| Tiền điều kiện | SKU-01 có quantity 10 |
| Đầu vào | Hai request xuất 2 và 3 sản phẩm |
| Hành động | Đồng bộ để cả hai đọc trạng thái ban đầu trước khi cập nhật |
| Expected | Cả hai được chấp nhận thì tồn kho là 5; nếu một request conflict thì tồn kho phản ánh đúng request đã commit |
| Invariant | Không mất giao dịch đã chấp nhận; quantity không âm |
| Oracle | Inventory ledger, quantity, version và response |

Nếu API dùng optimistic locking, một request có thể conflict. Nếu contract tự retry transaction sau khi đọc lại, cả hai có thể thành công và kết quả cuối phải là 5. Test phải theo chính sách được công bố.

## 11. Kiểm thử version conflict ở API

Một API có version check cần định nghĩa:

- Version nằm trong body, header hay ETag.
- Client phải gửi version nào.
- Mã lỗi khi version không còn hiện hành.
- Response có trả version mới hoặc resource hiện tại không.
- Client có được phép tự merge hay phải yêu cầu người dùng xử lý.
- Có giới hạn số lần retry khi liên tục conflict không.

### 11.1. Test version hiện hành

Gửi update với version mới nhất. Expected: cập nhật thành công, version thay đổi theo contract và audit phản ánh thay đổi.

### 11.2. Test version cũ

Gửi update với version cũ sau khi một client khác đã commit. Expected: conflict, không ghi đè thay đổi mới và không phát side effect không được phép.

### 11.3. Test version tương lai hoặc không hợp lệ

Gửi version lớn hơn hiện tại, thiếu version, null, sai kiểu hoặc token sai định dạng. Expected phải theo contract validation. Không được để dữ liệu bị cập nhật chỉ vì version check bị bỏ qua khi field thiếu.

### 11.4. Test resource đã bị xóa

Client đọc version 5, sau đó tài nguyên bị xóa. Client gửi update với version 5. Server cần trả kết quả phù hợp như 404 hoặc conflict theo contract; không được vô tình tạo lại tài nguyên nếu endpoint không hỗ trợ upsert.

## 12. Kiểm thử xung đột khi merge dữ liệu

Một số ứng dụng cho phép tự động hợp nhất thay đổi. Cần phân biệt field-level merge với thay thế toàn bộ resource.

Ví dụ:

- Client A sửa địa chỉ.
- Client B sửa số điện thoại.
- Hai thay đổi nằm ở hai field độc lập.

Hệ thống có thể hợp nhất cả hai nếu contract quy định. Nhưng nếu A và B cùng sửa địa chỉ, cần chính sách giải quyết như last-write-wins, ưu tiên theo version, yêu cầu người dùng chọn hoặc domain-specific merge.

### 12.1. Ma trận merge

| Client A | Client B | Kết quả cần xác định |
|---|---|---|
| Sửa field A | Sửa field B | Có thể merge nếu field độc lập |
| Sửa cùng field, cùng giá trị | Có thể coi là cùng kết quả, nhưng audit/version vẫn theo contract |
| Sửa cùng field, giá trị khác | Conflict hoặc chính sách ưu tiên đã công bố |
| Xóa resource | Sửa resource | Conflict hoặc hành vi theo quy tắc xóa |
| Sửa resource | Xóa resource | Conflict hoặc tombstone policy |
| Thay đổi field cha | Thay đổi field con | Cần quy tắc merge rõ ràng |

### 12.2. Không dùng timestamp tùy tiện làm người thắng

Last-write-wins dựa trên timestamp có thể sai khi đồng hồ client lệch, độ phân giải thời gian thấp hoặc hai thao tác có timestamp bằng nhau. Nếu dùng timestamp, cần xác định nguồn thời gian, tie-breaker và cách xử lý clock skew.

Test nên tạo hai cập nhật có timestamp bằng nhau, lệch múi giờ, đến sai thứ tự và từ client có clock lệch nếu hệ thống hỗ trợ các trường hợp đó.

## 13. Kiểm thử invariant ở cấp nhiều bản ghi

Không phải mọi xung đột đều xảy ra trên cùng một row. Một quy tắc có thể phụ thuộc nhiều bản ghi hoặc tổng hợp dữ liệu.

Ví dụ:

- Tổng số chỗ đã xác nhận không vượt sức chứa.
- Tổng phân bổ ngân sách không vượt ngân sách được duyệt.
- Một người chỉ có một phiên đăng nhập chính theo chính sách.
- Một ca trực luôn có ít nhất một nhân sự.
- Một đơn không có hai payment đang hiệu lực.

### 13.1. Write skew trong lịch trực

Giả sử có hai nhân viên A và B, invariant là luôn có ít nhất một người ở trạng thái ON_DUTY.

Hai transaction cùng đọc thấy cả A và B đang trực:

- Transaction A đổi A thành OFF_DUTY.
- Transaction B đổi B thành OFF_DUTY.

Nếu hai transaction chỉ cập nhật các row riêng biệt, một số isolation level có thể cho phép cả hai commit. Trạng thái cuối vi phạm invariant.

Test cần kiểm tra invariant trên toàn bộ tập nhân viên sau khi cả hai transaction kết thúc. Nếu contract yêu cầu luôn có người trực, việc cả hai request trả thành công là lỗi dù không có lost update trên cùng row.

### 13.2. Cách bảo vệ invariant tổng thể

Tùy kiến trúc có thể:

- Khóa một row đại diện cho tài nguyên chung.
- Dùng transaction isolation đủ mạnh.
- Dùng constraint hoặc trigger nếu có thể biểu diễn.
- Dùng một dịch vụ điều phối duy nhất.
- Thiết kế command để kiểm tra và cập nhật nguyên tử.

Test cần xác minh invariant và hành vi conflict; không yêu cầu một kỹ thuật nội bộ cụ thể nếu thiết kế cho phép nhiều cách triển khai.

## 14. Kiểm thử retry sau conflict

Khi server từ chối update vì version cũ, client có thể đọc dữ liệu mới, hợp nhất thay đổi rồi gửi lại. Retry cần dùng version mới và phải tránh lặp side effect.

Quy trình có thể là:

1. Client A đọc version 8.
2. Client B đọc version 8.
3. B cập nhật thành công lên version 9.
4. A gửi version 8 và nhận conflict.
5. A tải version 9.
6. A merge thay đổi theo quy tắc.
7. A gửi update với version 9.
8. Server chấp nhận và tăng lên version 10 nếu không có cập nhật mới chen vào.

### 14.1. Không retry mù cùng payload cũ

Nếu client chỉ gửi lại payload cũ mà không đọc version mới, request có thể conflict mãi hoặc ghi đè dữ liệu nếu server không kiểm tra version.

Test cần xác minh:

- Client nhận diện conflict.
- Client đọc trạng thái mới nhất.
- Merge giữ lại các thay đổi cần thiết.
- Retry dùng version hiện hành.
- Nếu có conflict mới, client xử lý theo giới hạn.
- Không tạo side effect lặp trong quá trình retry.

### 14.2. Retry transaction khác với retry request

Database serialization failure thường yêu cầu retry toàn bộ transaction với snapshot mới. Retry chỉ một câu UPDATE có thể không đủ nếu quyết định nghiệp vụ được tính từ nhiều câu đọc trước đó.

Test nên mô phỏng serialization failure và xác minh ứng dụng chạy lại toàn bộ đơn vị nghiệp vụ hoặc trả lỗi có thể xử lý. Nếu transaction có gọi email hoặc provider ngoài, không được thực hiện lại side effect đó một cách mù quáng.

## 15. Thiết kế concurrency test có thể tái hiện

Concurrency bug phụ thuộc lịch thực thi. Test cần điều khiển thứ tự đủ chính xác để tạo điều kiện tranh chấp.

### 15.1. Dùng barrier thay vì sleep

Barrier cho phép hai worker chờ tại một điểm rồi tiếp tục cùng lúc. Có thể đặt barrier sau khi cả hai đã đọc version hoặc sau khi cùng kiểm tra business key.

Sleep cố định không bảo đảm hai request đi qua cùng điểm. Thời gian phụ thuộc CPU, network, môi trường CI và tải nền; test có thể pass hoặc fail ngẫu nhiên.

### 15.2. Dùng hook tại điểm quan trọng

Trong môi trường test, có thể chèn hook:

- Sau SELECT nhưng trước UPDATE.
- Sau khi kiểm tra business key nhưng trước INSERT.
- Sau khi tạo idempotency record nhưng trước side effect.
- Trước commit.
- Sau commit nhưng trước response.

Hook chỉ nên tồn tại trong test seam hoặc cơ chế kiểm thử có kiểm soát. Không để endpoint production có cơ chế tùy ý làm dừng transaction.

### 15.3. Lưu lịch thực thi

Khi test fail, cần ghi:

- ID của từng worker.
- Request hoặc transaction ID.
- Thời điểm qua mỗi barrier.
- Version đọc và version ghi.
- SQL hoặc operation có liên quan nếu được phép thu thập.
- Response và lỗi database.
- Trạng thái cuối và audit.

Thông tin này giúp tái hiện đúng thứ tự thay vì dựa vào suy đoán.

### 15.4. Lặp lại và kiểm tra tính ổn định

Một concurrency test có thể chạy nhiều vòng với cùng lịch điều khiển và nhiều lịch khác nhau. Khi có ngẫu nhiên trong scheduling, lưu seed hoặc trace để chạy lại.

Không đánh giá một test chỉ dựa trên việc chạy 100 lần không thấy lỗi. Hãy bảo đảm lịch thực thi thật sự chạm đến điểm tranh chấp và oracle kiểm tra invariant.

## 16. Kiểm thử batch import và xử lý dữ liệu trùng

Import dữ liệu có thể có duplicate trong cùng file, giữa file mới với database hoặc giữa hai job import chạy đồng thời.

Các chính sách thường gặp:

- **Reject all:** nếu có dòng trùng, từ chối toàn bộ lô.
- **Partial success:** xử lý các dòng hợp lệ và báo lỗi từng dòng.
- **First wins:** giữ dòng đầu tiên theo thứ tự đã định.
- **Last wins:** dòng cuối cùng ghi đè theo chính sách.
- **Upsert:** tạo mới nếu chưa có, cập nhật nếu đã tồn tại.
- **Ignore duplicates:** bỏ qua bản ghi trùng và báo số lượng.

Không có chính sách mặc định đúng cho mọi nghiệp vụ. Test phải xác minh đúng quy tắc được công bố, bao gồm thứ tự, báo cáo lỗi và transaction boundary.

### 16.1. Các trường hợp import cần kiểm tra

- File có một dòng hợp lệ.
- File có hai dòng cùng business key.
- File có key trùng nhưng payload khác.
- File có key khác nhau nhưng cùng giá trị sau chuẩn hóa.
- Chạy lại đúng file đã import.
- Hai job import cùng file đồng thời.
- Một job import lỗi giữa chừng.
- Database từ chối một insert do unique constraint.
- Một số dòng hợp lệ, một số dòng không hợp lệ.

### 16.2. Kiểm tra tính atomic của import

Nếu contract yêu cầu atomic toàn lô, một dòng lỗi phải làm rollback tất cả thay đổi của lô. Nếu contract cho phép partial success, các dòng thành công phải được commit và báo cáo phải chỉ rõ dòng thất bại.

Test cần xác minh số bản ghi, trạng thái job, số dòng thành công/thất bại và khả năng chạy lại.

## 17. Các trường hợp biên của version và khóa dữ liệu

Version và business key cũng có các giá trị biên cần kiểm tra:

- Version bằng 0 hoặc version khởi tạo.
- Version lớn nhất theo kiểu lưu trữ.
- Version bị thiếu hoặc null.
- Version không phải số nguyên nếu contract yêu cầu số nguyên.
- Version âm hoặc lớn hơn version hiện tại.
- ETag yếu và ETag mạnh nếu API hỗ trợ.
- Resource bị xóa rồi tạo lại với cùng ID.
- Key được tái sử dụng sau retention.
- Business key có khoảng trắng, chữ hoa/thường hoặc Unicode.
- Tenant ID bị thiếu hoặc không khớp.

Nếu version dùng số nguyên hữu hạn, cần xác định hành vi khi gần overflow. Nếu dùng timestamp, cần xác định độ phân giải và trường hợp hai cập nhật có cùng timestamp.

## 18. Kiểm thử audit và khả năng truy vết

Khi có nhiều người cùng sửa dữ liệu, audit trail giúp xác định thay đổi nào được chấp nhận và thay đổi nào bị từ chối.

Thông tin hữu ích:

- Resource ID và business key.
- Actor hoặc service identity.
- Request ID và correlation ID.
- Version trước và sau.
- Giá trị thay đổi hoặc field được sửa.
- Thời điểm server nhận và commit.
- Transaction ID.
- Kết quả: success, conflict, rollback hoặc retry.
- Nguồn thay đổi: UI, API, import hay worker.

Không nhất thiết lưu mọi dữ liệu nhạy cảm trong audit. Cần theo chính sách bảo mật và retention.

### 18.1. Phân biệt request thành công với thay đổi đã commit

Một response thành công có thể được gửi trước khi side effect bất đồng bộ hoàn tất nếu contract cho phép 202 Accepted. Test cần phân biệt:

- Request đã được nhận.
- Transaction đã commit.
- Event đã được phát.
- Consumer đã xử lý.

Không coi 202 là bằng chứng dữ liệu cuối cùng đã cập nhật. Cần truy vấn trạng thái hoặc chờ điều kiện hoàn tất theo contract.

## 19. Ví dụ hoàn chỉnh: hai nhân viên cập nhật cùng hồ sơ

Giả sử hồ sơ nhân viên có các trường:

- employee_id
- display_name
- phone
- address
- version

Quy tắc:

- Mỗi update phải kèm version đã đọc.
- Chỉ update nếu version vẫn là version hiện tại.
- Khi update thành công, version tăng một.
- Nếu version cũ, API trả 412 và không thay đổi dữ liệu.
- Client có thể đọc lại và gửi một thay đổi mới với version mới.

### 19.1. Test cập nhật tuần tự

| Bước | Hành động | Expected |
|---|---|---|
| 1 | GET hồ sơ | Nhận version 4 |
| 2 | PUT version 4, đổi phone | Thành công, version 5 |
| 3 | GET hồ sơ | Phone mới, version 5 |
| 4 | PUT version 4, đổi address | 412, không thay đổi address |
| 5 | GET hồ sơ | Phone vẫn mới, address vẫn cũ, version 5 |

### 19.2. Test hai client cùng sửa field khác nhau

Client A và B cùng đọc version 5. A sửa address, B sửa phone.

Theo contract optimistic locking toàn resource:

- A update version 5 thành công và version thành 6.
- B update version 5 nhận 412.
- B đọc version 6 và merge thay đổi nếu nghiệp vụ cho phép.
- B gửi update version 6 thành công và version thành 7.
- Trạng thái cuối giữ cả address của A và phone của B.

Nếu contract dùng field-level version hoặc merge tự động, expected sẽ khác và cần được mô tả riêng.

### 19.3. Test hai client cùng sửa một field

Client A và B cùng đọc version 7. A đổi address thành X, B đổi address thành Y.

Theo contract optimistic locking toàn resource:

- Một update thành công.
- Update còn lại nhận conflict.
- Không có việc âm thầm ghi đè.
- Người dùng hoặc quy tắc nghiệp vụ quyết định giá trị cuối.

Không nên khẳng định ai thắng chỉ dựa trên thời điểm client bấm Save. Thứ tự commit ở server và contract mới quyết định kết quả.

## 20. Ví dụ hoàn chỉnh: tồn kho và hai giao dịch xuất hàng

Giả sử SKU-01 có quantity 10 và không cho phép tồn kho âm. Hai đơn hàng yêu cầu xuất 6 và 5 sản phẩm.

Các kết quả hợp lệ:

- Một đơn được chấp nhận, đơn còn lại bị từ chối vì không đủ tồn.
- Một đơn được xử lý trước; đơn sau đọc lại số lượng và bị từ chối.
- Nếu hệ thống có chính sách backorder, đơn sau có thể vào trạng thái chờ thay vì trừ kho.

Kết quả không hợp lệ:

- Cả hai đơn được xác nhận nhưng tồn kho là -1.
- Cả hai đơn được xác nhận nhưng tồn kho vẫn là 4 do lost update.
- Một đơn bị từ chối nhưng vẫn phát event xuất kho.
- Retry của một đơn làm trừ kho hai lần.

### 20.1. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-INVENTORY-CONC-001 |
| Requirement | REQ-INVENTORY-AVAILABLE-01 |
| Tiền điều kiện | SKU-01 quantity 10; không có reservation |
| Đầu vào | Order A cần 6; Order B cần 5 |
| Hành động | Gửi hai yêu cầu đồng thời tại điểm kiểm tra tồn kho |
| Expected | Không quá một đơn được xác nhận nếu không có backorder |
| Invariant | Quantity không âm; tổng quantity xuất đã commit không vượt 10 |
| Oracle | Inventory ledger, order status, reservation và event |

### 20.2. Kết hợp duplicate và concurrency

Thêm một tình huống: request Order A được gửi hai lần với cùng operation ID, trong khi Order B cũng gửi yêu cầu xuất hàng.

Test cần xác minh:

- Hai lần gửi Order A chỉ tạo một reservation.
- Order B cạnh tranh với reservation của A theo đúng thứ tự commit.
- Tổng lượng xuất không vượt tồn kho.
- Response của retry được phân biệt với một thao tác mới.
- Ledger và event không ghi nhận trùng.

## 21. Triage khi phát hiện dữ liệu sai

Khi test phát hiện duplicate, lost update hoặc version conflict, cần xác định đúng nguyên nhân trước khi kết luận.

| Dấu hiệu | Khả năng cần điều tra |
|---|---|
| Hai bản ghi cùng business key | Thiếu unique constraint, sai scope hoặc race khi kiểm tra |
| Cùng request tạo hai side effect | Retry không được nhận diện hoặc transaction boundary lỗi |
| Một thay đổi biến mất | Lost update hoặc overwrite representation cũ |
| API trả thành công với version cũ | Version check bị bỏ qua hoặc không nguyên tử |
| API trả conflict nhưng dữ liệu vẫn đổi | Side effect xảy ra trước khi kiểm tra hoặc rollback không đầy đủ |
| Hai row khác nhau làm invariant sai | Write skew hoặc thiếu khóa ở cấp tập dữ liệu |
| Test chỉ fail khi chạy song song | Race condition, lock hoặc fixture dùng chung |
| Conflict xảy ra liên tục | Client retry sai, version quá nhỏ hoặc tranh chấp cao |
| Một job import tạo dữ liệu dở dang | Transaction boundary hoặc partial success contract chưa đúng |

Thu thập lịch thực thi, version, transaction ID, actor, request ID, ledger và audit trước khi phân loại.

## 22. Checklist thiết kế test

| Nhóm | Câu hỏi rà soát |
|---|---|
| Business key | Khóa nghiệp vụ nào phải duy nhất và trong scope nào? |
| Duplicate intent | Cách nhận diện retry của cùng thao tác là gì? |
| Same payload | Hai payload giống nhau có thể là hai ý định độc lập không? |
| Normalization | Quy tắc chuẩn hóa khóa đã rõ và nhất quán chưa? |
| Unique constraint | Có lớp bảo vệ nguyên tử ở database khi cần không? |
| Lost update | Có thể tạo lịch hai giao dịch cùng đọc một version không? |
| Version | Version được truyền, kiểm tra và tăng theo quy tắc nào? |
| Conflict | API trả 409, 412 hay lỗi riêng theo contract? |
| Locking | Hành vi chờ, timeout và deadlock được xử lý ra sao? |
| Isolation | Database engine và isolation level thực tế là gì? |
| Write skew | Invariant nhiều row có thể bị phá bởi hai transaction không? |
| Retry | Client có đọc lại và dùng version mới sau conflict không? |
| Atomicity | Rollback có hoàn tác đầy đủ thay đổi liên quan không? |
| Side effects | Event, email, ledger và provider có bị lặp không? |
| Import | Chính sách reject, partial success, upsert hoặc ignore đã rõ chưa? |
| Oracle | Có kiểm tra trạng thái cuối và invariant độc lập không? |
| Concurrency | Barrier hoặc hook có tạo được lịch tranh chấp ổn định không? |
| Traceability | Requirement, risk, request, transaction và test có liên kết không? |

## 23. Những sai lầm thường gặp

- **Chỉ test request tuần tự:** bỏ sót race condition.
- **Dùng sleep để tạo đồng thời:** lịch thực thi không ổn định.
- **Chỉ kiểm tra response:** bỏ sót dữ liệu cuối bị sai.
- **Deduplicate theo payload:** gộp nhầm hai ý định hợp lệ.
- **Chỉ kiểm tra duplicate ở tầng ứng dụng:** hai request đồng thời có thể cùng vượt qua bước kiểm tra.
- **Không dùng unique constraint khi cần:** business key có thể bị tạo trùng.
- **Không kiểm tra version:** client ghi đè thay đổi mới.
- **Tự retry payload cũ:** có thể xóa dữ liệu của người khác hoặc conflict mãi.
- **Coi 409 và 412 là giống nhau:** bỏ qua ngữ nghĩa contract.
- **Giả định isolation level ngăn mọi anomaly:** bỏ sót write skew hoặc hành vi riêng của database.
- **Chỉ kiểm tra một row:** bỏ sót invariant trên nhiều row.
- **Retry một phần transaction:** quyết định nghiệp vụ có thể vẫn dựa trên snapshot cũ.
- **Không kiểm tra side effect ngoài database:** payment hoặc notification có thể bị lặp.
- **Không lưu trace:** khó tái hiện lịch gây lỗi.
- **Không phân biệt rollback và conflict:** đánh giá sai kết quả hợp lệ.

## 24. Quy trình thực hành

Khi thiết kế test cho đầu vào trùng, lost update và version conflict:

1. Xác định business key, logical operation ID và quy tắc duy nhất.
2. Phân biệt retry của cùng ý định với hai thao tác mới có payload giống nhau.
3. Xác định quy tắc chuẩn hóa dữ liệu và scope của khóa.
4. Đọc contract về version, ETag, If-Match và conflict response.
5. Mô hình hóa các giao dịch đọc, tính toán, ghi và commit.
6. Xác định invariant ở cấp row và toàn bộ tập dữ liệu.
7. Chọn lịch thực thi tạo duplicate, lost update, write skew hoặc deadlock.
8. Dùng barrier hoặc hook thay vì sleep để điều khiển concurrency.
9. Kiểm tra response của từng request và trạng thái cuối từ nguồn dữ liệu có thẩm quyền.
10. Kiểm tra transaction rollback, retry và side effect tại các ranh giới commit.
11. Kiểm tra import trùng, message giao lại và thao tác gửi đồng thời nếu có.
12. Ghi version, request ID, transaction ID, actor và audit để tái hiện.
13. Liên kết test với requirement, risk và business invariant.
14. Chuyển finding đã xác nhận thành regression test có lịch thực thi tái hiện được.

Đầu vào trùng, lost update và version conflict đều liên quan đến việc nhiều lần xử lý cùng dữ liệu, nhưng mỗi lỗi cần một mô hình và oracle riêng. Unique constraint và idempotency bảo vệ quy tắc nhận diện trùng; version check và locking phát hiện hoặc tuần tự hóa cập nhật cạnh tranh; transaction isolation và invariant bảo vệ tính nhất quán của dữ liệu. Một bộ test tốt phải tạo được lịch tranh chấp có kiểm soát, kiểm tra từng response cùng trạng thái cuối, và truy vết được mọi kết quả đến contract hoặc quy tắc nghiệp vụ.
