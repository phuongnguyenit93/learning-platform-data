# Tính lũy đẳng (idempotency) khi áp dụng cùng một đặc tả nhiều lần

Trong hệ thống khai báo trạng thái mong muốn (desired state), người vận hành mô tả trạng thái mà hệ thống cần đạt, chẳng hạn một dịch vụ có ba bản sao, một tài khoản đang ở trạng thái hoạt động hoặc một gói phần mềm phải được cài đặt. Controller đọc đặc tả, quan sát trạng thái hiện tại, xác định chênh lệch rồi thực hiện thay đổi để đưa hệ thống về trạng thái mong muốn.

Controller thường chạy lặp: nó có thể được đánh thức bởi sự kiện, chạy theo chu kỳ, khởi động lại sau sự cố hoặc thử lại khi một thao tác bị timeout. Vì vậy, cùng một đặc tả có thể được áp dụng nhiều lần. **Tính lũy đẳng (idempotency)** giúp những lần áp dụng lặp lại không tạo ra các thay đổi nghiệp vụ ngoài ý muốn.

Một thao tác lũy đẳng có thể được thực hiện nhiều lần mà trạng thái quan sát được sau cùng vẫn giống như khi thực hiện một lần. Tuy nhiên, cần xác định rõ trạng thái nào được xét, những tác dụng phụ nào nằm ngoài trạng thái đó và hệ thống có bảo đảm thao tác đã hoàn tất hay chưa. Một lần gọi API timeout không cho biết thao tác phía máy chủ đã thất bại; nó có thể đã thành công nhưng phản hồi bị mất.

Bài này giải thích ý nghĩa của idempotency trong desired state, cách thiết kế vòng reconcile có thể chạy lại an toàn, cách xử lý API và thông điệp gửi trùng, các giới hạn khi có tác dụng phụ và đồng thời, cùng quy trình kiểm thử và vận hành.

## 1. Idempotency là gì?

Trong toán học, một phép biến đổi f là lũy đẳng nếu áp dụng nó hai lần cho cùng trạng thái không tạo ra kết quả khác với áp dụng một lần:

\[
f(f(x)) = f(x)
\]

Ở đây, x là trạng thái ban đầu và f là thao tác. Nếu đặt một tài nguyên về trạng thái ACTIVE, thao tác đó có thể lũy đẳng: sau lần đầu tài nguyên đã ACTIVE, lần tiếp theo vẫn giữ nguyên trạng thái ACTIVE.

Ví dụ:

~~~text
set_status(resource, ACTIVE)
set_status(resource, ACTIVE)
~~~

Kết quả trạng thái cuối vẫn là ACTIVE.

Ngược lại, thao tác tăng bộ đếm không lũy đẳng:

~~~text
increment_counter(resource, 1)
increment_counter(resource, 1)
~~~

Nếu bộ đếm ban đầu bằng 5, sau hai lần nó bằng 7; sau một lần nó bằng 6. Lặp thao tác làm thay đổi kết quả.

### 1.1. Idempotency phụ thuộc vào trạng thái được quan sát

Một thao tác có thể lũy đẳng đối với một phần trạng thái nhưng vẫn tạo tác dụng phụ ở nơi khác.

Ví dụ, cập nhật một tài nguyên về cùng cấu hình có thể giữ nguyên cấu hình đã lưu, nhưng hệ thống vẫn ghi một audit event mỗi lần nhận request. Nếu đo cả số sự kiện, hai lần gọi không còn giống một lần gọi.

Vì vậy, khi nói một thao tác lũy đẳng, cần nêu rõ:

- Phần trạng thái nào phải không đổi sau lần áp dụng lặp lại?
- Các sự kiện audit, log hoặc metric có được tính là tác dụng phụ ngoài phạm vi không?
- Có gọi lại dịch vụ bên ngoài không?
- Kết quả được xét ngay sau một lần gọi hay sau khi controller hội tụ?

Trong desired state, mục tiêu thường là trạng thái của tài nguyên do controller quản lý cuối cùng giống với trạng thái đích. Log về lần reconcile, số lần retry hoặc metric hoạt động vẫn có thể tăng.

### 1.2. Idempotency không có nghĩa là không có thay đổi

Lần áp dụng đầu tiên có thể tạo ra thay đổi thật. Nếu desired state yêu cầu ba bản sao nhưng hiện tại chỉ có một, controller cần tạo thêm hai bản sao. Lần áp dụng tiếp theo khi hệ thống đã có đủ ba bản sao nên không cần tạo thêm.

Idempotency nói về hành vi khi lặp lại thao tác trong cùng điều kiện, không nói rằng lần đầu phải là no-op.

## 2. Idempotency trong desired state và vòng reconcile

Đặc tả desired state mô tả trạng thái đích. Controller chịu trách nhiệm so sánh trạng thái đó với trạng thái quan sát được và thực hiện thay đổi cần thiết.

Một vòng reconcile thường có dạng:

~~~text
Đọc desired state
       |
       v
Quan sát actual state
       |
       v
Tính phần chênh lệch
       |
       v
Lập kế hoạch thay đổi
       |
       v
Áp dụng thay đổi
       |
       v
Quan sát lại trạng thái
       |
       v
Đã hội tụ chưa?
   /          \
 Chưa          Rồi
  |             |
  v             v
Reconcile      Chờ sự kiện
lại            tiếp theo
~~~

Ví dụ, một đặc tả yêu cầu dịch vụ có ba bản sao:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
~~~

Controller quan sát chỉ có hai bản sao đang tồn tại. Nó tạo thêm một bản sao. Nếu lần reconcile sau chạy lại khi đã có ba bản sao, controller không nên tạo bản sao thứ tư. Nó chỉ xác nhận trạng thái đã đạt mục tiêu.

Điểm quan trọng là controller phải diễn giải đặc tả như một trạng thái đích: số bản sao phải bằng 3. Nếu triển khai logic như một lệnh tăng số bản sao thêm 3 mỗi lần chạy, cùng một đặc tả sẽ tạo ra 2, rồi 5, rồi 8 bản sao. Đó là cách triển khai không lũy đẳng.

### 2.1. Mô hình desired, observed và actual state

Có thể phân biệt ba khái niệm:

- **Desired state:** trạng thái mà người dùng hoặc hệ thống khai báo cần đạt.
- **Observed state:** trạng thái controller đọc được từ các hệ thống quản lý tài nguyên.
- **Actual state:** trạng thái thực tế của tài nguyên tại thời điểm quan sát; trong hệ thống phân tán, thông tin quan sát có thể trễ hoặc chưa đầy đủ.

Controller không nên giả định một lần ghi cấu hình đồng nghĩa tài nguyên đã sẵn sàng. Ví dụ, API đã nhận yêu cầu tạo Pod nhưng Pod vẫn đang chờ image hoặc chưa vượt qua health check.

Vòng reconcile cần quan sát lại trạng thái sau khi yêu cầu thay đổi được chấp nhận. Nó có thể tiếp tục chạy cho đến khi tài nguyên đạt điều kiện sẵn sàng hoặc báo trạng thái lỗi cần can thiệp.

### 2.2. Reconcile là phép đưa trạng thái về điểm cố định

Với một desired state d cố định, có thể hình dung reconcile là phép biến đổi \(R_d\) trên trạng thái hiện tại:

\[
R_d(R_d(s)) = R_d(s)
\]

Đây là mục tiêu thiết kế lý tưởng khi một lần reconcile hoàn tất đầy đủ và các thao tác phụ thuộc đã thành công. Trong thực tế, reconcile có thể chỉ thực hiện một phần do timeout, lỗi mạng hoặc trạng thái chưa hội tụ. Khi đó, nhiều lần chạy cùng d được kỳ vọng đưa hệ thống dần đến điểm cố định phù hợp với d.

Do đó, cần phân biệt:

- **Idempotent operation:** một thao tác lặp lại không làm trạng thái được xét thay đổi thêm.
- **Convergent reconciliation:** các lần reconcile tiếp tục thu hẹp chênh lệch và tiến về trạng thái đích.
- **Retryable workflow:** quy trình có thể tiếp tục sau lỗi hoặc gián đoạn mà không tạo hiệu ứng nghiệp vụ trùng.

Ba thuộc tính liên quan nhưng không đồng nghĩa. Một controller có thể hội tụ về trạng thái cuối nhưng vẫn gửi email nhiều lần trên đường đi nếu email không được bảo vệ bằng cơ chế chống trùng.

## 3. Lệnh đặt trạng thái và lệnh thay đổi tương đối

Một cách quan trọng để thiết kế thao tác lũy đẳng là ưu tiên mô tả trạng thái đích thay vì yêu cầu thay đổi tương đối so với trạng thái hiện tại.

### 3.1. Lệnh đặt giá trị tuyệt đối

~~~text
set replicas = 3
set status = ACTIVE
ensure package version = 2.4.1
ensure user exists = true
~~~

Các lệnh này nói hệ thống cần đạt giá trị nào. Khi chạy lại, nếu trạng thái đã đúng thì không cần thay đổi thêm.

### 3.2. Lệnh tăng, giảm hoặc thêm phần tử

~~~text
increase replicas by 1
toggle status
append item to list
charge account by 100
create another copy
~~~

Các lệnh này mô tả một chuyển đổi tương đối. Lặp lại sẽ tiếp tục thay đổi trạng thái.

Không phải mọi thao tác tương đối đều sai. Chúng có thể cần thiết trong một giao dịch hoặc một lệnh nghiệp vụ cụ thể. Nhưng nếu hệ thống có thể retry sau timeout, lệnh tương đối cần một định danh thao tác hoặc cơ chế kiểm tra để không thực hiện hai lần.

### 3.3. So sánh ví dụ

| Yêu cầu | Thiết kế có thể lũy đẳng | Thiết kế dễ bị lặp ngoài ý muốn |
|---|---|---|
| Số bản sao | Đặt số bản sao bằng 3 | Tăng thêm 1 |
| Trạng thái tài khoản | Đặt trạng thái ACTIVE | Đảo trạng thái |
| Thành viên nhóm | Đảm bảo user U có trong nhóm G | Thêm một bản ghi thành viên mới mỗi lần |
| Gói phần mềm | Đảm bảo phiên bản 2.4.1 được cài | Chạy lệnh cài đặt không kiểm tra trạng thái |
| Quyền truy cập | Đảm bảo role R có quyền P | Thêm grant trùng hoặc tạo bản ghi cấp quyền mới |
| Hạn mức | Đặt hạn mức thành 100 | Cộng thêm 100 |

Nếu nghiệp vụ thực sự yêu cầu tăng hoặc cộng, hãy coi đó là một command có danh tính và trạng thái xử lý riêng. Không nên giả định một thao tác tương đối tự trở nên lũy đẳng chỉ vì nó được gọi từ một controller khai báo.

## 4. Phân biệt idempotency với các thuộc tính khác

Một số khái niệm thường bị dùng lẫn với idempotency.

| Khái niệm | Ý nghĩa | Quan hệ với idempotency |
|---|---|---|
| Idempotency | Lặp thao tác không làm thay đổi thêm trạng thái được xét | Thuộc tính trực tiếp cần thiết kế |
| Determinism | Cùng đầu vào và ngữ cảnh cho cùng kết quả | Hỗ trợ dự đoán nhưng không đủ để bảo đảm lũy đẳng |
| Commutativity | Đổi thứ tự các thao tác không làm thay đổi kết quả | Khác với lặp lại cùng thao tác |
| Atomicity | Thao tác hoặc giao dịch được xem như hoàn tất toàn bộ hoặc không hoàn tất | Hạn chế trạng thái dở dang, nhưng không tự chống request trùng |
| Exactly-once processing | Mỗi thông điệp hoặc yêu cầu có hiệu ứng đúng một lần theo một phạm vi bảo đảm | Khó đạt xuyên hệ thống; idempotency thường là cách xử lý duplicate thực tế |
| Eventual consistency | Các bản sao hoặc hệ thống cuối cùng hội tụ khi ngừng thay đổi và việc truyền dữ liệu tiếp tục | Có thể kết hợp với reconcile lặp |
| No-op | Lần gọi không cần thay đổi trạng thái | Là trường hợp của thao tác đã ở trạng thái đích, không phải định nghĩa đầy đủ của idempotency |

### 4.1. Deterministic không đồng nghĩa với idempotent

Một hàm tăng bộ đếm có thể deterministic: với trạng thái 5 và lệnh tăng 1, kết quả luôn là 6. Nhưng áp dụng hai lần tạo 7, nên không lũy đẳng.

Ngược lại, một thao tác đặt trạng thái thành ACTIVE có thể trả về thời gian xử lý khác nhau hoặc tạo log khác nhau, nhưng vẫn lũy đẳng đối với trường trạng thái.

### 4.2. Idempotent không đồng nghĩa với commutative

Đặt trạng thái ACTIVE hai lần là lũy đẳng. Nhưng đặt ACTIVE rồi đặt DISABLED cho kết quả khác với đặt DISABLED rồi đặt ACTIVE. Hai lệnh không giao hoán.

Trong controller có nhiều nguồn cập nhật, cần xác định thứ tự ưu tiên, phiên bản đặc tả hoặc chính sách xung đột. Idempotency của từng thao tác không giải quyết xung đột giữa các đặc tả khác nhau.

### 4.3. Atomicity không tự bảo vệ khỏi retry

Một transaction tăng số dư thêm 100 có thể atomic: hoặc số dư được tăng một lần, hoặc không thay đổi. Nhưng nếu client không nhận được phản hồi và gửi lại transaction, số dư có thể tăng thêm lần nữa.

Cần idempotency key hoặc một quy tắc nghiệp vụ có khóa duy nhất để nhận ra lần gửi lại cùng một yêu cầu.

### 4.4. Exactly-once thường cần được hiểu theo phạm vi

Trong hệ thống phân tán, timeout có thể khiến bên gửi không biết bên nhận đã xử lý hay chưa. Một message broker có thể giao lại thông điệp, một worker có thể khởi động lại hoặc một request có thể được gửi lại.

Thay vì dựa vào lời hứa “chỉ chạy đúng một lần” xuyên mọi thành phần, thường thiết kế consumer có thể nhận nhiều lần nhưng chỉ tạo một hiệu ứng nghiệp vụ cho cùng một message ID. Bảo đảm này vẫn cần xác định phạm vi lưu khóa, transaction và hệ thống đích.

## 5. Idempotency trong HTTP API

HTTP định nghĩa một số method có ngữ nghĩa idempotent. Điều này giúp client và trung gian hiểu request nào có thể được gửi lại theo ngữ nghĩa giao thức, nhưng vẫn cần xem cách ứng dụng triển khai.

### 5.1. PUT thường đặt trạng thái tài nguyên

Ví dụ:

~~~http
PUT /users/42/preferences
Content-Type: application/json

{
  "language": "vi",
  "notifications": true
}
~~~

Request mô tả biểu diễn tài nguyên cần có. Gửi cùng request nhiều lần nên để tài nguyên ở cùng trạng thái cuối.

Server vẫn có thể ghi access log hoặc metric cho mỗi request. Các tác dụng phụ ngoài trạng thái tài nguyên không làm thay đổi ngữ nghĩa idempotent của method theo HTTP, nhưng cần được tính đến nếu ứng dụng có email, tính phí hoặc phát event ở mỗi lần gọi.

### 5.2. DELETE có thể lũy đẳng dù phản hồi khác nhau

~~~http
DELETE /users/42/sessions/old
~~~

Lần đầu có thể xóa session và trả 204. Lần tiếp theo tài nguyên đã không còn và có thể trả 404. Phản hồi không cần giống nhau; điều quan trọng là hiệu ứng yêu cầu xóa trên trạng thái đích không tăng thêm sau lần đầu.

Idempotency nói về hiệu ứng của thao tác, không đòi mọi response byte-for-byte giống nhau.

### 5.3. POST thường tạo tài nguyên hoặc thực hiện command

~~~http
POST /payments
Content-Type: application/json

{
  "account": "A17",
  "amount": 100
}
~~~

Nếu mỗi lần POST tạo một giao dịch mới, gửi lại có thể tạo hai khoản thanh toán. Với hành động tài chính hoặc command có tác dụng phụ, API thường cần idempotency key.

~~~http
POST /payments
Idempotency-Key: payment-order-2026-0042
Content-Type: application/json

{
  "account": "A17",
  "amount": 100
}
~~~

Server lưu khóa cùng kết quả xử lý. Nếu nhận lại cùng khóa và cùng payload, server có thể trả kết quả đã lưu thay vì thực hiện giao dịch lần nữa.

Cần xác định hành vi khi cùng khóa nhưng payload khác nhau. Thông thường, server nên từ chối vì một khóa đã định danh một yêu cầu cụ thể; âm thầm dùng lại khóa cho payload mới có thể gây nhầm lẫn nghiêm trọng.

### 5.4. PATCH phụ thuộc vào loại phép cập nhật

Một PATCH thay giá trị trường thành một giá trị cố định có thể lũy đẳng:

~~~json
{
  "status": "ACTIVE"
}
~~~

Nhưng một PATCH dạng append hoặc increment có thể không lũy đẳng:

~~~json
{
  "operation": "increment",
  "field": "retryCount",
  "by": 1
}
~~~

Tên method không tự bảo đảm mọi payload đều lũy đẳng. Cần xét ngữ nghĩa phép cập nhật và hợp đồng API.

## 6. Idempotency key cho request có tác dụng phụ

Idempotency key là một định danh do client tạo hoặc nhận từ hệ thống điều phối để nhận diện một yêu cầu nghiệp vụ. Server dùng khóa đó để phát hiện request lặp.

Một thiết kế thường có các bước:

1. Client tạo key ổn định cho một thao tác nghiệp vụ.
2. Server kiểm tra key trong phạm vi tài khoản hoặc endpoint.
3. Nếu chưa có, server ghi nhận yêu cầu đang xử lý và thực hiện thao tác.
4. Server lưu kết quả thành công hoặc trạng thái cần tiếp tục.
5. Nếu request cùng key được gửi lại, server trả kết quả đã lưu hoặc trạng thái đang xử lý.
6. Nếu payload khác với request gắn cùng key, server từ chối hoặc xử lý theo chính sách được công bố.

### 6.1. Bảng lưu khóa

Ví dụ cấu trúc khái niệm:

~~~sql
CREATE TABLE idempotency_records (
    scope_id       VARCHAR(100) NOT NULL,
    idempotency_key VARCHAR(200) NOT NULL,
    request_hash   VARCHAR(128) NOT NULL,
    status         VARCHAR(30) NOT NULL,
    response_body  TEXT,
    created_at     TIMESTAMP NOT NULL,
    updated_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (scope_id, idempotency_key)
);
~~~

Khóa chính ghép ngăn hai request cùng scope và cùng key tạo hai bản ghi xử lý độc lập. request_hash giúp phát hiện trường hợp cùng key nhưng payload khác.

Đây là ví dụ cấu trúc, không phải schema dùng chung cho mọi hệ thống. Cần quyết định lưu response đến đâu, có chứa dữ liệu nhạy cảm không, thời hạn giữ khóa, cách phân vùng và chính sách xử lý yêu cầu đang chạy.

### 6.2. Ghi nhận key và thay đổi nghiệp vụ cần nhất quán

Nếu server ghi bản ghi idempotency rồi dừng trước khi thực hiện hành động, request gửi lại cần biết có thể tiếp tục hay cần đối soát. Nếu hành động nghiệp vụ đã commit nhưng bản ghi idempotency chưa được lưu, lần retry có thể thực hiện lại.

Khi cả dữ liệu nghiệp vụ và idempotency record nằm trong cùng một database, có thể ghi chúng trong một transaction. Nếu hành động liên quan đến dịch vụ ngoài, không thể mặc định transaction database bao trùm dịch vụ đó. Cần giao thức riêng như outbox, inbox, idempotency key phía dịch vụ nhận và quy trình đối soát.

### 6.3. Phạm vi và thời hạn của key

Key cần đủ duy nhất trong phạm vi mà server dùng để phát hiện duplicate. Cần xác định:

- Key duy nhất toàn hệ thống, theo tenant, theo tài khoản hay theo endpoint?
- Bao lâu server giữ key?
- Sau khi key hết hạn, request cũ gửi lại có thể tạo tác dụng phụ mới không?
- Có thể tra cứu kết quả cũ bằng key không?
- Hai request đồng thời cùng key được phối hợp ra sao?

Nếu thời hạn giữ key ngắn hơn khoảng thời gian client có thể retry, duplicate có thể xuất hiện sau khi bản ghi bị xóa. Với thao tác quan trọng, có thể cần lưu dấu xử lý lâu dài theo ID nghiệp vụ thay vì chỉ dựa vào TTL ngắn.

## 7. Consumer và message delivery có thể nhận thông điệp trùng

Hệ thống message queue thường ưu tiên giao thông điệp ít nhất một lần (at-least-once) trong nhiều cấu hình. Khi consumer xử lý xong nhưng chưa xác nhận, broker có thể giao lại thông điệp. Consumer cần có khả năng xử lý duplicate.

Ví dụ message:

~~~json
{
  "eventId": "evt-9821",
  "type": "AccountActivated",
  "accountId": "A17",
  "version": 8
}
~~~

Consumer có thể dùng eventId để ghi nhận thông điệp đã xử lý.

### 7.1. Inbox hoặc bảng deduplication

Một bảng inbox có thể lưu ID thông điệp:

~~~sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer thực hiện trong một transaction:

~~~text
BEGIN

INSERT event_id into processed_messages
    if duplicate:
        do not apply business update
    else:
        apply business update

COMMIT
ACK message
~~~

Điểm quan trọng là ghi dấu đã xử lý và cập nhật nghiệp vụ cần có tính nguyên tử trong cùng transaction nếu cùng database. Nếu ghi dấu trước rồi crash trước khi cập nhật nghiệp vụ, lần giao lại có thể bị bỏ qua dù tác dụng chính chưa xảy ra. Nếu cập nhật nghiệp vụ trước rồi crash trước khi ghi dấu, lần giao lại có thể cập nhật lần nữa.

Nếu consumer cần gọi dịch vụ ngoài, transaction local không bao phủ được tác dụng phụ đó. Cần dùng idempotency key ở dịch vụ nhận hoặc một workflow có trạng thái và đối soát.

### 7.2. Event ID khác với aggregate version

eventId nhận diện một thông điệp cụ thể. Aggregate version nhận diện phiên bản trạng thái của một đối tượng.

Ví dụ, tài khoản A17 có version 8 và sau đó version 9. Consumer có thể dùng version để phát hiện sự kiện cũ hoặc sai thứ tự. Nhưng hai message khác eventId cùng mô tả version 8 vẫn cần chính sách deduplication hoặc kiểm tra version.

Không nên dùng timestamp làm khóa duy nhất nếu đồng hồ có thể lệch hoặc nhiều sự kiện cùng thời điểm.

## 8. Idempotency trong controller và hệ thống desired state

Controller thường nhận nhiều sự kiện cho cùng một tài nguyên: tạo mới, cập nhật, xóa, retry hoặc sự kiện từ các dependency. Nó cần reconcile dựa trên trạng thái mới nhất thay vì coi mỗi event là một lệnh phải thực hiện đúng một lần.

### 8.1. Ensure-present và ensure-absent

Ví dụ quản lý tài khoản:

~~~text
desired:
    user "service-reader" must exist
    role "reader" must be assigned
~~~

Controller có thể:

- Tìm user theo định danh ổn định.
- Nếu chưa tồn tại, tạo user.
- Nếu đã tồn tại, cập nhật thuộc tính được quản lý.
- Nếu role đã được gán, không tạo bản ghi grant trùng.
- Nếu role bị thiếu, bổ sung grant.

Khi chạy lại, controller nhìn thấy user và grant đã có, nên không tạo bản ghi mới. Với ensure-absent, controller xác nhận tài nguyên không còn tồn tại và không lặp hành động xóa không cần thiết.

### 8.2. Định danh ổn định cho tài nguyên

Để nhận biết cùng một tài nguyên qua nhiều lần áp dụng, controller cần khóa danh tính ổn định, chẳng hạn:

- Namespace và tên tài nguyên.
- Tenant và external ID.
- Resource ID được lưu trong state.
- Khóa nghiệp vụ được bảo vệ bằng UNIQUE.

Nếu mỗi lần apply tạo một ID ngẫu nhiên mới và không có cách liên kết với tài nguyên cũ, controller có thể tạo tài nguyên trùng thay vì nhận ra tài nguyên đã tồn tại.

Định danh phải phản ánh đúng phạm vi. Tên database chỉ duy nhất trong tenant có thể cần khóa ghép tenant/name.

### 8.3. Quản lý trường sở hữu và tránh ghi đè thay đổi ngoài ý muốn

Trong hệ thống có nhiều controller hoặc người vận hành, nhiều bên có thể cùng cập nhật một tài nguyên. Một controller nên xác định rõ trường nào mình sở hữu và trường nào thuộc bên khác.

Nếu mỗi lần apply ghi đè toàn bộ tài nguyên bằng một snapshot cũ, controller có thể xóa thay đổi hợp lệ do hệ thống khác tạo. Cần dùng patch theo trường sở hữu, server-side apply, merge strategy hoặc cơ chế tương tự phù hợp với nền tảng.

Idempotency của một controller không giải quyết xung đột quyền sở hữu. Nó chỉ bảo đảm việc lặp cùng một ý định trong phạm vi được xác định không tạo thêm thay đổi ngoài mong muốn.

## 9. Tác dụng phụ ngoài tài nguyên được quản lý

Một controller có thể đặt trạng thái tài nguyên đúng nhưng vẫn tạo tác dụng phụ trùng lặp.

Ví dụ, mỗi lần phát hiện deployment đã sẵn sàng, controller gửi email “Triển khai thành công”. Nếu reconcile chạy lại, email có thể được gửi lần nữa dù deployment không thay đổi.

Cần phân biệt:

- **Desired resource state:** trạng thái tài nguyên cần đạt.
- **Transition event:** sự kiện mô tả một thay đổi vừa xảy ra.
- **Notification:** thông điệp gửi cho người hoặc hệ thống khác.
- **Audit record:** dấu vết ghi nhận một lần đánh giá hoặc hành động.

Nếu notification chỉ nên gửi khi trạng thái chuyển từ chưa sẵn sàng sang sẵn sàng, controller cần phát hiện transition và lưu dấu đã thông báo cho phiên bản hoặc generation đó. Không nên gửi thông báo chỉ vì trạng thái hiện tại đang là READY.

### 9.1. Chỉ tạo side effect khi có transition hợp lệ

Có thể so sánh trạng thái trước và sau:

~~~text
if previous.status != READY and current.status == READY:
    create notification command
~~~

Nhưng nếu controller crash sau khi gửi email trước khi lưu dấu đã gửi, lần chạy sau vẫn có thể gửi lại. Cần dùng command ID ổn định hoặc một outbox để ghi nhận ý định thông báo và trạng thái gửi.

### 9.2. Transactional outbox

Nếu trạng thái tài nguyên và sự kiện cần phát nằm trong cùng database, có thể ghi cả hai trong một transaction:

~~~text
BEGIN

update resource state
insert outbox event with stable event_id

COMMIT
~~~

Một publisher riêng đọc outbox và gửi sự kiện. Nếu publisher crash sau khi gửi nhưng trước khi đánh dấu đã gửi, nó có thể gửi lại. Consumer cần deduplicate bằng event_id hoặc thao tác nhận phải lũy đẳng.

Outbox giúp không mất sự kiện giữa commit database và publish, nhưng tự nó không tạo exactly-once delivery.

### 9.3. Tác dụng phụ không thể đảo ngược

Một số thao tác như gửi email, gửi SMS, thanh toán hoặc kích hoạt quy trình bên ngoài không thể hoàn tác đơn giản. Trước khi gọi chúng, cần kiểm tra:

- Sự kiện có thực sự mới không?
- Có command ID ổn định không?
- Dịch vụ nhận có hỗ trợ idempotency không?
- Nếu timeout, có thể truy vấn trạng thái theo ID không?
- Có quy trình đối soát hoặc xử lý thủ công không?

Không nên đặt tác dụng phụ không thể lặp an toàn trực tiếp trong vòng tính toán trạng thái nếu vòng đó có thể chạy nhiều lần.

## 10. Lỗi từng phần, retry và phục hồi

Trong thực tế, một lần apply có thể dừng ở giữa:

- Đã tạo tài nguyên nhưng chưa cập nhật status.
- Đã cập nhật database nhưng chưa phát event.
- Đã gửi request đến dịch vụ ngoài nhưng mất response.
- Đã áp dụng một số phần tử trong danh sách nhưng các phần tử khác thất bại.
- Controller khởi động lại khi một thao tác đang chờ.

Idempotency giúp retry an toàn hơn, nhưng cần xác định trạng thái dở dang và cách tiếp tục.

### 10.1. Timeout là kết quả không xác định

Giả sử controller gửi yêu cầu tạo resource R. Server tạo thành công nhưng response bị mất. Controller thấy timeout và không biết resource đã được tạo hay chưa.

Nếu controller gửi lệnh create mới với ID ngẫu nhiên, có thể tạo R2 trùng với R. Nếu dùng tên hoặc ID ổn định và thao tác ensure-present, controller có thể truy vấn lại tài nguyên và tiếp tục từ trạng thái hiện tại.

Một chiến lược tốt là sau timeout:

1. Không giả định request chắc chắn thất bại.
2. Đọc lại trạng thái tài nguyên theo ID ổn định.
3. Nếu đã đạt trạng thái mong muốn, ghi nhận thành công.
4. Nếu chưa đạt, tiếp tục thao tác có thể retry an toàn.
5. Nếu trạng thái không rõ hoặc xung đột, chuyển sang đối soát.

### 10.2. Backoff và giới hạn retry

Retry liên tục có thể làm quá tải dịch vụ đang lỗi. Controller thường dùng exponential backoff và jitter để tăng khoảng cách giữa các lần thử, cùng giới hạn số lần hoặc thời gian.

Tuy nhiên, hết số lần retry không đồng nghĩa desired state đã đạt hoặc tài nguyên không thể đạt. Hệ thống cần báo trạng thái degraded, retry pending hoặc needs intervention, tiếp tục theo dõi và không đánh dấu thành công giả.

### 10.3. Phân biệt lỗi tạm thời và lỗi cấu hình

Ví dụ:

- Timeout hoặc lỗi mạng có thể tạm thời.
- Thiếu quyền có thể cần sửa cấu hình hoặc cấp quyền.
- Schema không hợp lệ thường không thể giải quyết bằng retry giống hệt.
- Desired state mâu thuẫn với policy có thể cần người vận hành điều chỉnh.
- Tài nguyên không còn tồn tại có thể cần tạo lại hoặc cập nhật tham chiếu.

Retry nên dựa trên loại lỗi và trạng thái hiện tại. Một vòng lặp thử lại vô hạn với cùng một lỗi cấu hình chỉ làm tăng tải và che khuất vấn đề.

## 11. Đồng thời và xung đột giữa nhiều lần apply

Hai controller hoặc hai request có thể cùng đọc trạng thái cũ rồi cùng cố gắng cập nhật tài nguyên.

Ví dụ:

1. Controller A đọc replicas = 2, desired = 3.
2. Controller B cũng đọc replicas = 2, desired = 4.
3. A ghi replicas = 3.
4. B ghi replicas = 4.

Mỗi controller có thể lũy đẳng đối với desired state riêng, nhưng hai đặc tả khác nhau đang cạnh tranh. Trạng thái cuối phụ thuộc chính sách xung đột và thứ tự ghi.

### 11.1. Optimistic concurrency và version

Một tài nguyên có thể có version hoặc resourceVersion. Controller đọc version V7 rồi gửi update chỉ khi version vẫn là V7. Nếu một bên khác đã cập nhật thành V8, request cũ bị từ chối và controller phải đọc lại, tính toán lại.

Cách này tránh ghi đè mù quáng từ snapshot cũ. Nó không tự quyết định desired state nào có quyền ưu tiên; chính sách ownership, generation hoặc source-of-truth vẫn cần được xác định.

### 11.2. Generation và observed generation

Một đặc tả có thể có generation tăng mỗi khi người dùng thay đổi desired state. Controller ghi nhận observedGeneration sau khi đã xử lý generation đó.

Nếu observedGeneration nhỏ hơn generation hiện tại, controller biết còn cấu hình mới chưa được xử lý. Điều này giúp phân biệt trạng thái đã reconcile theo đặc tả nào.

Không nên chỉ nhìn status READY mà bỏ qua generation. Tài nguyên có thể đang READY theo một cấu hình cũ trong khi cấu hình mới đã được gửi đến.

### 11.3. Lease và leader election

Một số controller dùng lease hoặc leader election để giới hạn chỉ một instance chủ động xử lý một phạm vi tài nguyên tại một thời điểm. Đây là cơ chế giảm cạnh tranh, nhưng không thay thế kiểm tra version hoặc idempotency. Lease có thể hết hạn, process cũ có thể vẫn chạy trong một khoảng thời gian hoặc request đã gửi vẫn đang được xử lý.

Các thao tác ghi vẫn cần bảo vệ bằng khóa, version hoặc tính lũy đẳng.

## 12. Idempotency trong các công cụ và mô hình khai báo

Các công cụ desired state thường cung cấp thao tác mô tả trạng thái cuối thay vì script từng bước. Nhưng mức lũy đẳng thực tế còn phụ thuộc provider, module, script và dịch vụ ngoài.

### 12.1. Công cụ quản lý cấu hình

Một task kiểu ensure package version đã cài đặt có thể kiểm tra trạng thái trước khi cài. Khi chạy lại, nếu package đúng phiên bản, task không cần thay đổi gì.

Ngược lại, một task chỉ chạy lệnh shell cài đặt mỗi lần mà không kiểm tra trạng thái có thể tải, ghi file hoặc khởi động lại dịch vụ lặp lại. Nếu dùng shell command, cần khai báo điều kiện kiểm tra, marker hoặc cơ chế idempotency phù hợp.

### 12.2. Hạ tầng dưới dạng mã

Một công cụ quản lý hạ tầng có thể so sánh cấu hình khai báo với state đã lưu và tài nguyên thật. Khi không có chênh lệch, plan có thể cho biết không cần thay đổi.

Tuy nhiên, provider có thể có tác dụng phụ, tài nguyên ngoài hệ thống có thể bị drift, state có thể cũ hoặc thao tác create có thể timeout sau khi cloud đã tạo tài nguyên. Cần dùng identity ổn định, refresh state, import hoặc đối soát theo công cụ cụ thể.

Không nên hiểu “apply cùng file cấu hình nhiều lần” là bảo đảm tuyệt đối rằng mọi provider và API đều không thể tạo tài nguyên trùng.

### 12.3. Kubernetes và controller

Kubernetes dùng object spec mô tả trạng thái mong muốn, còn controller quan sát cluster và reconcile. Cùng một manifest được apply nhiều lần thường nhằm duy trì cùng một cấu hình object. Tuy nhiên, các trường được quản lý bởi nhiều bên, admission webhook, defaulting và controller khác có thể làm trạng thái quan sát khác với văn bản gốc.

Cần phân biệt việc object spec được cập nhật với việc workload đã sẵn sàng. Lần apply thứ hai không nhất thiết làm toàn bộ cluster bất biến về mọi trường; status, resourceVersion, event và thời điểm cập nhật có thể thay đổi.

## 13. Kiểm thử idempotency

Kiểm thử cần xác nhận hiệu ứng nghiệp vụ không tăng thêm khi cùng yêu cầu được thực hiện lại. Chỉ kiểm tra response thành công là chưa đủ.

### 13.1. Kiểm thử trạng thái sau nhiều lần apply

Với cùng desired state d và trạng thái ban đầu s:

1. Áp dụng d một lần, ghi nhận trạng thái được quản lý s1.
2. Áp dụng lại d, ghi nhận trạng thái s2.
3. So sánh các trường được quản lý: s2 phải tương đương s1.
4. Kiểm tra số tài nguyên, grant, reservation hoặc payment không tăng ngoài dự kiến.
5. Kiểm tra các tác dụng phụ như notification có bị gửi trùng không.

Cần xác định phép so sánh bỏ qua những trường có thể thay đổi hợp lệ như lastObservedAt, resourceVersion hoặc audit timestamp. Không nên so sánh toàn bộ object byte-for-byte nếu hệ thống có metadata động.

### 13.2. Kiểm thử fault injection

Mô phỏng các điểm crash:

| Điểm lỗi | Điều cần xác minh |
|---|---|
| Trước khi gửi request | Retry thực hiện thao tác một lần |
| Sau khi server thực hiện nhưng trước response | Retry không tạo tài nguyên hoặc giao dịch trùng |
| Sau khi ghi DB nhưng trước publish | Outbox vẫn phát được sự kiện |
| Sau khi publish nhưng trước khi đánh dấu | Consumer deduplicate message |
| Giữa danh sách nhiều tài nguyên | Lần chạy sau tiếp tục từ trạng thái đã đạt |
| Hai request cùng idempotency key | Chỉ một hiệu ứng nghiệp vụ được tạo |
| Cùng key nhưng payload khác | Request bị phát hiện xung đột |
| Hai desired state cạnh tranh | Version/ownership policy xử lý đúng |

### 13.3. Property-based testing

Có thể kiểm tra tính chất tổng quát thay vì chỉ một ví dụ:

~~~text
apply(desired, apply(desired, state))
    == apply(desired, state)
~~~

So sánh chỉ trên phần trạng thái mà thao tác cam kết quản lý. Có thể sinh nhiều trạng thái ban đầu, desired state, trường hợp thiếu tài nguyên và lỗi một phần để tìm phản ví dụ.

Đối với controller bất đồng bộ, kiểm tra thêm tính hội tụ: khi desired state giữ nguyên, hệ thống có đủ cơ hội retry và các dependency cuối cùng hoạt động, trạng thái được quản lý phải tiến về trạng thái đích.

### 13.4. Kiểm thử duplicate và thứ tự

Ngoài gửi lại cùng request, cần thử:

- Cùng message được giao nhiều lần.
- Hai message khác nhau nhưng cùng command ID.
- Sự kiện cũ đến sau sự kiện mới.
- Hai đặc tả khác nhau cùng quản lý một tài nguyên.
- Consumer xử lý song song cùng một khóa.
- Một lần apply bị hủy trong khi request phía server vẫn đang chạy.

Những trường hợp này kiểm tra cả idempotency lẫn chính sách xung đột và thứ tự.

## 14. Quan sát và vận hành

Để biết controller có lũy đẳng và hội tụ tốt hay không, cần quan sát cả trạng thái tài nguyên lẫn hành vi reconcile.

Một số chỉ số hữu ích:

- Số lần reconcile theo tài nguyên và generation.
- Tỷ lệ lần reconcile không tạo thay đổi.
- Số lần retry và nguyên nhân.
- Số lỗi conflict do version thay đổi.
- Thời gian từ lúc desired state thay đổi đến lúc hội tụ.
- Số tài nguyên trùng hoặc request bị deduplicate.
- Số outbox event đang chờ và tuổi của event cũ nhất.
- Số consumer message duplicate.
- Số quyết định ở trạng thái partially applied hoặc needs reconciliation.

Log nên có resource ID, generation, operation ID, idempotency key hoặc event ID để liên kết các lần thử lại. Không ghi dữ liệu nhạy cảm vào log chỉ để thuận tiện điều tra.

Một controller liên tục reconcile mà không có thay đổi có thể là hành vi bình thường khi nó kiểm tra định kỳ. Nhưng nếu số lần gọi API hoặc số side effect tăng mạnh trong khi desired state không đổi, có thể đang có lỗi so sánh trạng thái, timestamp luôn thay đổi, patch không ổn định hoặc thao tác không lũy đẳng.

## 15. Những lỗi thiết kế thường gặp

- **Dùng lệnh tăng/giảm cho trạng thái mong muốn:** mỗi lần reconcile lại tạo thêm thay đổi.
- **Tạo ID ngẫu nhiên mỗi lần apply:** controller không nhận ra tài nguyên đã tồn tại.
- **Coi timeout là thất bại chắc chắn:** request có thể đã được xử lý phía server.
- **Ghi dấu processed trước khi cập nhật nghiệp vụ:** crash có thể làm mất tác dụng chính nhưng duplicate bị bỏ qua.
- **Cập nhật nghiệp vụ trước khi ghi dấu processed:** crash có thể khiến lần giao lại áp dụng lần nữa.
- **Dùng idempotency key không đúng phạm vi:** hai thao tác khác nhau vô tình dùng chung key hoặc một thao tác lặp không được nhận ra.
- **Cho phép cùng key với payload khác:** kết quả cũ có thể bị trả cho một yêu cầu mang ý nghĩa khác.
- **Xóa key quá sớm:** request cũ gửi lại sau TTL có thể tạo tác dụng phụ lần nữa.
- **Gửi email mỗi lần trạng thái vẫn READY:** nhầm trạng thái hiện tại với transition mới.
- **Cho rằng outbox tạo exactly-once:** publisher có thể gửi lại và consumer vẫn cần deduplication.
- **Bỏ qua concurrency:** hai controller cùng ghi từ snapshot cũ có thể ghi đè lẫn nhau.
- **Ghi đè toàn bộ object:** thay đổi của controller hoặc người vận hành khác có thể bị mất.
- **Kiểm tra byte-for-byte toàn bộ object:** metadata động làm test thất bại dù trạng thái được quản lý không đổi.
- **Đánh dấu hội tụ quá sớm:** API đã nhận request nhưng tài nguyên chưa đạt điều kiện sẵn sàng.

## 16. Quy trình thiết kế thao tác apply có thể chạy lại

1. **Xác định trạng thái được quản lý.** Nêu rõ trường và tài nguyên nào thuộc trách nhiệm controller.
2. **Chọn danh tính ổn định.** Dùng resource ID, namespace/name hoặc khóa nghiệp vụ có phạm vi rõ ràng.
3. **Mô tả giá trị đích.** Ưu tiên ensure-present, ensure-absent và set-value khi phù hợp.
4. **Tính chênh lệch trước khi ghi.** Nếu trạng thái đã đúng, không tạo thay đổi nghiệp vụ không cần thiết.
5. **Bảo vệ request có tác dụng phụ.** Dùng idempotency key, unique constraint hoặc command ID ổn định.
6. **Xử lý transaction và message.** Ghi dấu xử lý cùng thay đổi nghiệp vụ khi có thể; dùng outbox/inbox khi qua ranh giới hệ thống.
7. **Kiểm soát đồng thời.** Dùng version, generation, ownership hoặc lease phù hợp.
8. **Quan sát lại sau khi apply.** Xác nhận trạng thái thực tế đã đạt điều kiện, không chỉ dựa vào response nhận request.
9. **Retry theo loại lỗi.** Dùng backoff, giới hạn và trạng thái đối soát cho kết quả không xác định.
10. **Kiểm thử lặp và lỗi từng phần.** Áp dụng nhiều lần, mô phỏng timeout, crash, duplicate và concurrent update.
11. **Theo dõi hội tụ.** Đo thời gian đạt trạng thái đích và cảnh báo khi controller lặp mà không tiến triển.

## 17. Nguyên tắc ghi nhớ

Idempotency giúp cùng một ý định có thể được áp dụng lại mà không tạo thêm hiệu ứng nghiệp vụ ngoài dự kiến. Trong desired state, controller nên đặt tài nguyên về giá trị đích, dùng danh tính ổn định, quan sát trạng thái hiện tại và chỉ thực hiện phần chênh lệch cần thiết.

Tính lũy đẳng của trạng thái tài nguyên không tự bảo vệ email, thanh toán, message hoặc những tác dụng phụ bên ngoài. Những thao tác đó cần command ID hoặc idempotency key, transaction, outbox/inbox, deduplication và quy trình đối soát phù hợp. Đồng thời, idempotency không giải quyết xung đột giữa hai đặc tả khác nhau; cần version, generation và chính sách ownership.

**Đặc tả có thể được áp dụng nhiều lần; mỗi lần reconcile phải đưa hệ thống gần trạng thái đích hơn mà không nhân đôi hiệu ứng nghiệp vụ.** Muốn đạt điều đó, hãy thiết kế rõ trạng thái được quản lý, danh tính thao tác, ranh giới tác dụng phụ và cách phục hồi sau lỗi.
