# Idempotency, yêu cầu trùng và thao tác được gửi lại

Trong một API, client có thể gửi cùng một yêu cầu nhiều lần vì người dùng bấm nút lặp, ứng dụng tự retry, proxy gửi lại request hoặc kết nối bị ngắt trước khi client nhận được phản hồi. Nếu mỗi lần nhận yêu cầu đều tạo một tác động mới, hệ thống có thể tạo đơn hàng trùng, trừ tiền nhiều lần, giữ chỗ vượt sức chứa hoặc phát sinh các side effect không mong muốn.

**Idempotency** là thuộc tính giúp một thao tác có thể được thực hiện lặp lại mà hiệu ứng nghiệp vụ cuối cùng tương đương với việc thực hiện một lần, trong phạm vi và điều kiện đã xác định. Với API, hợp đồng idempotency cho biết server nhận diện yêu cầu lặp ra sao, xử lý cùng một yêu cầu thế nào, phản hồi gì cho lần gửi lại và lưu dấu vết trong bao lâu.

Thiết kế test cho idempotency phải kiểm tra nhiều hơn mã HTTP. Cần quan sát số bản ghi được tạo, số lần ghi nhận thanh toán, trạng thái đơn hàng, event được phát, số lượng tồn kho, phản hồi của các request và hành vi khi hai request đến đồng thời. Mỗi test cần gắn với contract hoặc business rule để phân biệt gửi lại an toàn với một yêu cầu nghiệp vụ mới.

## 1. Idempotency là gì?

Một thao tác có tính idempotent khi thực hiện một lần hay lặp lại nhiều lần với cùng ý định đều tạo ra cùng hiệu ứng nghiệp vụ được xác định.

Ví dụ đặt trạng thái hồ sơ thành Active:

~~~http
PUT /customers/123/status
Content-Type: application/json

{"status":"ACTIVE"}
~~~

Nếu request được gửi lại, trạng thái vẫn là Active. Server có thể ghi nhận thêm log truy cập hoặc cập nhật metadata kỹ thuật, nhưng hiệu ứng nghiệp vụ chính là trạng thái của hồ sơ không bị nhân đôi.

Ngược lại, thao tác tăng số lượng lên một đơn vị:

~~~http
POST /counters/123/increment
Content-Type: application/json

{"amount":1}
~~~

Nếu request được thực hiện hai lần, bộ đếm tăng hai đơn vị. Đây không phải thao tác idempotent theo ý nghĩa trên, trừ khi API bổ sung cơ chế nhận diện lần gửi lại của cùng một thao tác.

### 1.1. Idempotency nói về hiệu ứng, không nhất thiết là phản hồi giống hệt

Một hiểu nhầm phổ biến là mọi lần gửi cùng request phải trả về response giống hệt. Điều cần bảo đảm trước hết là hiệu ứng nghiệp vụ theo contract.

Ví dụ xóa tài nguyên:

- Lần đầu server xóa tài nguyên và trả 204 No Content.
- Lần thứ hai tài nguyên đã không còn; server có thể trả 204, hoặc 404 nếu contract quy định phản hồi theo trạng thái hiện tại.

Hai response có thể khác nhau nhưng trạng thái cuối vẫn là tài nguyên không tồn tại. Nếu contract yêu cầu replay response ban đầu, server có thể trả lại response đã lưu; đó là một chính sách API cụ thể.

Hãy xác định rõ test đang kiểm tra:

- Hiệu ứng nghiệp vụ có bị lặp không?
- Trạng thái cuối có đúng không?
- Response có phải được replay nguyên vẹn không?
- Audit log hoặc telemetry có được phép ghi nhận từng lần request không?

Không nên yêu cầu mọi trường response giống hệt nếu hợp đồng không cam kết điều đó.

## 2. Idempotency trong ngữ nghĩa HTTP

HTTP định nghĩa một số method có ngữ nghĩa idempotent. Theo ngữ nghĩa giao thức, nhiều lần thực hiện cùng request có cùng hiệu ứng dự kiến lên server như một lần thực hiện.

| HTTP method | Ngữ nghĩa thường gặp | Điểm cần kiểm thử |
|---|---|---|
| GET | Safe và idempotent | Đọc lặp không tạo thay đổi nghiệp vụ ngoài contract |
| HEAD | Safe và idempotent | Metadata đọc lặp ổn định theo tài nguyên |
| OPTIONS | Safe và idempotent | Truy vấn capability không tạo tác động nghiệp vụ |
| PUT | Idempotent | Đặt tài nguyên về representation hoặc trạng thái mong muốn |
| DELETE | Idempotent | Lặp xóa không làm phát sinh thêm hiệu ứng xóa |
| POST | Không mặc định idempotent | Có thể tạo tài nguyên hoặc thực hiện tác động mới mỗi lần |
| PATCH | Không mặc định idempotent | Phụ thuộc phép biến đổi được định nghĩa trong patch document |

Method chỉ cung cấp ngữ nghĩa ở mức giao thức. Hệ thống vẫn phải triển khai đúng contract. Ví dụ một endpoint dùng PUT nhưng mỗi lần gọi lại tạo một giao dịch mới thì hành vi thực tế không đáp ứng kỳ vọng idempotent của method.

### 2.1. PUT: đặt trạng thái mong muốn

PUT thường được dùng để tạo hoặc thay thế representation của tài nguyên tại URI đích. Nếu client gửi cùng representation nhiều lần, trạng thái tài nguyên sau cùng phải tương đương.

Ví dụ:

~~~http
PUT /profiles/42
Content-Type: application/json

{"displayName":"Lan","language":"vi"}
~~~

Test nên xác minh:

- Tài nguyên có đúng giá trị mong muốn.
- Gửi lại cùng body không tạo thêm profile.
- Quan hệ và side effect nghiệp vụ không bị nhân đôi.
- Các trường không nằm trong representation được xử lý đúng theo contract.

Nếu server tạo audit record cho mỗi request, đó có thể là hành vi được phép; cần tách audit kỹ thuật khỏi hiệu ứng nghiệp vụ của thao tác.

### 2.2. DELETE: trạng thái vắng mặt

DELETE thường được xem là idempotent vì hiệu ứng mong muốn là tài nguyên không còn tồn tại. Request lặp lại không được tạo thêm tác động nghiệp vụ.

Các response có thể khác nhau tùy contract:

- 204 khi tài nguyên đã bị xóa hoặc hiện không còn.
- 200 với body mô tả kết quả.
- 404 khi tài nguyên không tồn tại tại thời điểm xử lý.

Test cần căn cứ vào contract của API. Điều quan trọng là trạng thái cuối và các side effect như giải phóng tài nguyên, hủy liên kết hoặc phát event phải tuân thủ quy tắc.

### 2.3. PATCH: idempotency phụ thuộc phép biến đổi

PATCH mô tả thay đổi một phần tài nguyên. Một patch đặt giá trị trường có thể idempotent:

~~~json
{"op":"replace","path":"/status","value":"ACTIVE"}
~~~

Gửi lại vẫn đặt status thành ACTIVE.

Một patch tăng giá trị không idempotent:

~~~json
{"op":"increment","path":"/quantity","value":1}
~~~

Gửi lại có thể tăng quantity thêm lần nữa. Vì vậy không thể kết luận PATCH luôn idempotent hoặc luôn không idempotent; phải xem semantics của patch document và contract.

### 2.4. POST và idempotency ở tầng ứng dụng

POST thường dùng để tạo tài nguyên hoặc kích hoạt hành động. Nếu client gửi lại POST sau timeout, server có thể tạo tài nguyên thứ hai nếu không có cơ chế nhận diện.

Một API có thể định nghĩa idempotency key để nhận diện nhiều lần gửi cùng một thao tác logic. Đây là hợp đồng ở tầng ứng dụng; không nên mặc định mọi API POST đều hỗ trợ cùng một header hoặc chính sách.

## 3. Vì sao yêu cầu được gửi lại?

Một request lặp có thể xuất phát từ nhiều nguồn:

- Người dùng nhấn nút Submit nhiều lần.
- Client timeout trước khi nhận response và tự retry.
- Thiết bị di động đổi mạng hoặc kết nối chập chờn.
- Gateway hoặc proxy retry theo cấu hình.
- Message broker giao lại message khi consumer chưa xác nhận.
- Worker khởi động lại sau sự cố và xử lý lại công việc chưa được đánh dấu hoàn tất.
- Một tác vụ định kỳ quét lại bản ghi đang chờ.
- Người dùng mở lại trang và gửi lại form.
- Hai tab hoặc hai thiết bị gửi cùng một thao tác.

Điểm khó là client có thể không biết server đã xử lý request hay chưa. Ví dụ server đã ghi nhận thanh toán nhưng response bị mất trên đường truyền. Client nhìn thấy timeout và có thể gửi lại. Nếu lần gửi lại tạo thêm khoản thu, khách hàng bị tính tiền hai lần.

### 3.1. Timeout không có nghĩa là server chưa xử lý

Sau timeout, có ít nhất ba khả năng:

1. Request chưa đến server.
2. Request đã đến nhưng chưa hoàn tất.
3. Server đã hoàn tất và commit, nhưng response bị mất hoặc client không nhận được.

Client không thể suy ra kết quả nghiệp vụ chỉ từ việc không nhận response. API cần có cách retry an toàn, tra cứu trạng thái hoặc trả lại kết quả của thao tác trước.

### 3.2. Retry khác với thao tác nghiệp vụ mới

Retry là gửi lại cùng ý định vì kết quả lần trước chưa rõ. Thao tác mới là một ý định mới của người dùng hoặc hệ thống, dù payload có thể giống lần trước.

Ví dụ:

- Người dùng bấm thanh toán một đơn, mất kết nối và ứng dụng retry: cùng một ý định, cần dùng cùng idempotency key.
- Người dùng chủ động mua thêm một sản phẩm giống đơn trước: đây là ý định mới, cần một key mới nếu API sử dụng key để nhận diện thao tác.

Nếu client tạo key mới cho mỗi lần retry, server không thể nhận ra các request thuộc cùng thao tác. Nếu client tái sử dụng key cũ cho một ý định mới, server có thể trả kết quả cũ và không thực hiện hành động mới.

## 4. Idempotency key là gì?

Idempotency key là một định danh do client tạo hoặc nhận từ hệ thống để gắn với một thao tác logic. Khi retry, client gửi lại cùng key để server nhận ra đây là yêu cầu đã được gửi trước đó.

Ví dụ contract quy định header Idempotency-Key:

~~~http
POST /payments
Idempotency-Key: pay-order-8472-attempt-1
Content-Type: application/json

{"orderId":"8472","amount":250000,"currency":"VND"}
~~~

Nếu client không nhận được response, nó gửi lại cùng request với cùng key. Server tìm thấy key đã được xử lý và áp dụng chính sách replay hoặc trả trạng thái đang xử lý theo contract.

Tên header và cách sử dụng trong ví dụ chỉ minh họa. API phải công bố chính xác tên header, định dạng key, phạm vi duy nhất, thời hạn lưu và phản hồi khi key bị tái sử dụng.

### 4.1. Key phải đại diện cho một ý định logic

Một key nên được tạo một lần cho một thao tác nghiệp vụ và được giữ nguyên trong mọi lần retry của thao tác đó.

Ví dụ:

| Tình huống | Key |
|---|---|
| Request thanh toán lần đầu | K-1001 |
| Retry do timeout | K-1001 |
| Retry sau khi client khởi động lại nhưng vẫn cùng thao tác | K-1001 |
| Người dùng tạo một khoản thanh toán mới | K-1002 |

Không nên tạo key ngẫu nhiên mới ở mỗi lần retry. Cũng không nên dùng một key cố định cho mọi request của một tài khoản.

### 4.2. Key cần có độ duy nhất phù hợp

Key có thể được tạo bằng UUID hoặc một định danh ngẫu nhiên đủ mạnh theo thiết kế. Contract cần xác định phạm vi duy nhất, chẳng hạn:

- Trong một tài khoản merchant.
- Trong một tenant.
- Trong một endpoint hoặc loại thao tác.
- Trong một khoảng thời gian lưu trữ.

Không nhất thiết key phải duy nhất toàn hệ thống nếu server kết hợp key với scope. Tuy nhiên, scope phải nhất quán và được kiểm thử để tránh xung đột giữa hai người dùng hoặc hai nghiệp vụ khác nhau.

### 4.3. Không dùng dữ liệu nhạy cảm làm key

Key nên là một token opaque, không chứa mật khẩu, số thẻ, access token hoặc dữ liệu cá nhân. Server không nên phụ thuộc vào việc key có thể đoán được hay không để thay thế kiểm tra xác thực và phân quyền.

## 5. Phạm vi của idempotency key

Một key chỉ có ý nghĩa trong một phạm vi xác định. Nếu scope thiết kế không rõ, hai request khác nhau có thể vô tình dùng chung kết quả hoặc một retry hợp lệ không được nhận diện.

Các chiều scope thường gặp:

- Tenant hoặc merchant.
- Chủ thể gọi API.
- Endpoint hoặc loại operation.
- Tài nguyên đích.
- Môi trường hoặc tài khoản.
- Khoảng thời gian lưu key.

Ví dụ key K-1001 trong tenant A không nên làm request của tenant B nhận kết quả thanh toán của tenant A. Cũng cần quyết định key có dùng chung giữa các endpoint hay không.

### 5.1. Scope và kiểm tra phân quyền

Idempotency không thay thế authorization. Khi nhận request lặp, server vẫn cần bảo đảm caller hiện tại được phép xem kết quả hoặc truy cập tài nguyên tương ứng.

Test cần xác minh:

- Caller cùng scope được nhận kết quả theo contract.
- Caller khác tenant không đọc được response của key thuộc tenant khác.
- Người dùng bị thu hồi quyền không thể lấy dữ liệu nhạy cảm qua key cũ nếu chính sách không cho phép.
- Key không trở thành cách bỏ qua kiểm tra quyền ở endpoint.

## 6. Cùng key nhưng payload khác nhau

Một vấn đề quan trọng là client gửi cùng key nhưng body khác. Đây có thể là lỗi lập trình client, key bị tái sử dụng hoặc một request mới bị gắn nhầm key.

Ví dụ:

Request đầu:

~~~http
POST /payments
Idempotency-Key: K-2001
Content-Type: application/json

{"orderId":"A-10","amount":100000,"currency":"VND"}
~~~

Request sau dùng cùng key nhưng amount thay đổi:

~~~http
POST /payments
Idempotency-Key: K-2001
Content-Type: application/json

{"orderId":"A-10","amount":200000,"currency":"VND"}
~~~

Server không nên âm thầm coi request thứ hai là một retry giống hệt nếu contract yêu cầu key gắn với payload ban đầu. Một chính sách thường gặp là trả conflict hoặc lỗi key reuse, giữ nguyên kết quả và side effect của request đầu.

### 6.1. Request fingerprint

Server có thể lưu fingerprint của request cùng key để phát hiện payload thay đổi. Fingerprint có thể được tính từ các trường có ý nghĩa nghiệp vụ hoặc representation đã chuẩn hóa.

Không nên mặc định hash toàn bộ byte của body luôn là cách so sánh phù hợp. Hai JSON có thể khác thứ tự key nhưng cùng ý nghĩa; một header tracing có thể thay đổi giữa các lần retry nhưng không làm thay đổi ý định nghiệp vụ.

Contract cần xác định:

- Trường nào tham gia fingerprint.
- Trường nào được bỏ qua như trace ID hoặc timestamp kỹ thuật.
- Quy tắc chuẩn hóa số, chuỗi, null và trường mặc định.
- Cách xử lý trường tùy chọn bị thiếu so với có giá trị mặc định.
- Hành vi khi fingerprint khác.

### 6.2. Cùng payload nhưng key khác

Cùng một body với hai key khác nhau thường được xem là hai thao tác logic độc lập. Với endpoint tạo đơn hoặc thanh toán, server có thể tạo hai tài nguyên nếu contract cho phép.

Điều này khác với deduplication theo payload. Không nên tự động gộp mọi request có body giống nhau vì người dùng có thể thực sự muốn tạo hai đơn giống hệt.

## 7. Lưu kết quả idempotency và replay response

Để nhận ra request lặp, server thường lưu key cùng thông tin xử lý. Một bản ghi idempotency có thể chứa:

- Scope và key.
- Request fingerprint.
- Trạng thái xử lý.
- ID tài nguyên hoặc transaction được tạo.
- HTTP status và response body cần replay nếu contract quy định.
- Thời điểm bắt đầu và hoàn tất.
- Thời điểm hết hạn.
- Thông tin lỗi hoặc kết quả cuối.

Thiết kế lưu trữ phải bảo đảm các request cạnh tranh không cùng tạo side effect cho một key.

### 7.1. Trạng thái xử lý

Một mô hình đơn giản:

| Trạng thái | Ý nghĩa | Hành vi với request cùng key |
|---|---|---|
| ABSENT | Chưa có key | Có thể bắt đầu xử lý |
| IN_PROGRESS | Một request đang xử lý | Chờ, trả trạng thái đang xử lý hoặc conflict theo contract |
| COMPLETED | Đã có kết quả cuối | Replay hoặc trả kết quả đã lưu |
| FAILED_FINAL | Thất bại cuối cùng đã được ghi nhận | Replay lỗi hoặc cho phép xử lý lại theo chính sách |
| EXPIRED | Bản ghi đã hết thời hạn lưu | Xử lý theo quy tắc key hết hạn |

Không phải hệ thống nào cũng cần tất cả trạng thái. Nhưng contract phải giải thích cách server xử lý key đang chạy, đã hoàn tất, thất bại hoặc hết hạn.

### 7.2. Replay response

Một API có thể lưu và trả lại response ban đầu cho các lần retry:

- Status code.
- Body.
- Một số header có ý nghĩa.
- ID tài nguyên hoặc transaction.

Không phải mọi header đều nên replay. Header như Date, trace ID hoặc thông tin truyền tải có thể thay đổi theo request mới. Hãy xác định phần response nào thuộc kết quả nghiệp vụ được lưu.

### 7.3. Response không giống nhau nhưng hiệu ứng không đổi

Một contract khác có thể trả response hiện tại thay vì response ban đầu. Ví dụ request thứ hai trả resource representation mới nhất. Test cần xác minh điều API cam kết, không áp đặt replay nguyên byte nếu không có yêu cầu.

## 8. Idempotency và xử lý đồng thời

Hai request cùng key có thể đến gần như đồng thời. Nếu server chỉ kiểm tra key rồi mới ghi bản ghi mà không có cơ chế đồng bộ, cả hai request có thể cùng thấy key chưa tồn tại và cùng thực hiện side effect.

Ví dụ:

1. Request A kiểm tra key K-3001: chưa có.
2. Request B kiểm tra key K-3001: cũng chưa có.
3. A tạo payment.
4. B cũng tạo payment.
5. Cả hai ghi kết quả.

Kết quả là một key tạo hai khoản thanh toán. Đây là lỗi idempotency dù test tuần tự có thể pass.

### 8.1. Cơ chế bảo vệ

Các cơ chế thường dùng:

- Unique constraint trên scope và key.
- Transaction hoặc compare-and-set.
- Lock có thời hạn và cơ chế phục hồi.
- Bản ghi IN_PROGRESS được tạo nguyên tử.
- Queue hoặc worker có deduplication.
- Ràng buộc duy nhất ở tài nguyên nghiệp vụ.

Chi tiết phụ thuộc database và kiến trúc. Test cần kiểm tra hiệu ứng cuối và khả năng phục hồi, không chỉ xác nhận server có dùng lock.

### 8.2. Kết quả hợp lệ của các request đồng thời

Contract có thể quy định:

- Một request xử lý, request còn lại chờ và nhận response đã lưu.
- Request đầu trả kết quả, request sau nhận 409 hoặc trạng thái IN_PROGRESS rồi retry.
- Request sau nhận 202 cùng thông tin tra cứu.

Các response có thể khác nhau. Invariant quan trọng là chỉ có một hiệu ứng nghiệp vụ cho cùng một key và cùng một ý định.

### 8.3. Kiểm thử concurrency có kiểm soát

Không nên dùng sleep cố định để hy vọng hai request trùng thời điểm. Cách đó phụ thuộc máy và tải, khó tái hiện.

Có thể dùng:

- Barrier để cho nhiều client bắt đầu cùng lúc.
- Hook hoặc test seam tại thời điểm sau khi kiểm tra key.
- Số lượng worker và request được xác định.
- Log timestamp và correlation ID.
- Lặp lại chiến dịch với seed hoặc lịch thực thi có lưu vết.

Test nên kiểm tra database và side effect sau khi mọi request hoàn tất.

## 9. Ranh giới giao dịch và tính nguyên tử

Một thách thức lớn là lưu bản ghi idempotency và thực hiện hiệu ứng nghiệp vụ. Nếu hai việc không được phối hợp đúng, hệ thống có thể rơi vào trạng thái không nhất quán.

Ví dụ:

1. Server gọi cổng thanh toán thành công.
2. Server bị crash trước khi lưu kết quả vào bảng idempotency.
3. Client retry cùng key.
4. Server không tìm thấy kết quả và gọi cổng thanh toán lần nữa.

Kết quả có thể là thanh toán trùng.

### 9.1. Cùng transaction khi có thể

Nếu hiệu ứng nghiệp vụ và bản ghi idempotency nằm trong cùng database, có thể dùng transaction để commit cả hai như một đơn vị. Test cần xác minh:

- Cả hiệu ứng và bản ghi được commit.
- Nếu transaction rollback, không còn trạng thái nửa chừng.
- Retry sau rollback có thể xử lý theo contract.
- Unique constraint ngăn hai transaction tạo hiệu ứng trùng.

### 9.2. Khi side effect nằm ngoài database

Với cổng thanh toán, email, message broker hoặc dịch vụ khác, không thể luôn dùng một transaction database duy nhất để bao phủ mọi hệ thống.

Các mẫu thiết kế có thể gồm:

- Truyền idempotency key tới provider nếu provider hỗ trợ.
- Transactional outbox để ghi sự kiện cần phát cùng transaction dữ liệu.
- Inbox hoặc deduplication ở consumer.
- Saga và cơ chế bù trừ cho workflow nhiều bước.
- Tra cứu trạng thái provider trước khi quyết định retry.

Test cần tập trung vào contract giữa các thành phần: cùng operation ID phải không tạo hiệu ứng trùng, trạng thái trung gian phải có thể phục hồi và các bước bù trừ phải có expected result rõ.

### 9.3. Không đồng nhất idempotency với exactly-once

Trong hệ thống phân tán, request hoặc message có thể được gửi lại, phản hồi có thể mất và các thành phần có thể lỗi độc lập. Idempotency giúp nhiều lần giao cùng một ý định tạo một hiệu ứng nghiệp vụ được kiểm soát, nhưng không tự chứng minh mọi thành phần chỉ thực thi đúng một lần.

Một consumer có thể nhận cùng message nhiều lần nhưng chỉ áp dụng một lần nhờ inbox deduplication. Một provider khác vẫn có thể tạo side effect nếu không hỗ trợ key hoặc không có cơ chế đối soát.

Vì vậy, hãy mô tả bảo đảm theo từng ranh giới:

- Client retry cùng key.
- API deduplicate trong scope và retention đã định.
- Worker nhận message lặp.
- Provider ngoài nhận request lặp.
- Đối soát khi kết quả chưa rõ.

Tránh tuyên bố exactly-once end-to-end nếu kiến trúc chỉ bảo đảm xử lý lặp an toàn ở một số thành phần.

## 10. Xử lý lỗi và retry

Không phải mọi lỗi đều nên retry theo cùng cách. Contract cần phân biệt lỗi trước khi bắt đầu side effect, lỗi tạm thời, lỗi cuối cùng và trạng thái chưa rõ.

| Tình huống | Rủi ro | Hành vi cần xác định |
|---|---|---|
| Validation thất bại | Request không hợp lệ | Có lưu key và kết quả lỗi không? |
| Authorization thất bại | Caller không có quyền | Có được phép replay kết quả cũ không? |
| Server lỗi trước side effect | Chưa có tác động | Retry cùng key có thể bắt đầu lại không? |
| Provider timeout sau khi nhận request | Kết quả có thể chưa rõ | Tra cứu hoặc retry cùng key với provider |
| Database rollback | Kết quả chưa commit | Trạng thái key có được phục hồi không? |
| Server crash sau commit trước response | Side effect đã có nhưng client không biết | Retry phải tìm được kết quả đã commit |
| Lỗi tạm thời sau một phần workflow | Có thể có tác động dở dang | Dùng trạng thái trung gian, retry hoặc bù trừ |
| Lỗi cuối cùng | Không nên tự động thực hiện lại | Replay lỗi hoặc yêu cầu thao tác mới theo contract |

### 10.1. Retry cùng key

Khi client không biết kết quả, retry cùng key giúp server nhận ra thao tác trước. Client cần giữ key và request identity qua các lần retry.

Nếu thay đổi payload sau khi đã gửi lần đầu, client cần xử lý như một thao tác mới hoặc theo quy tắc key mismatch; không tự ý sửa body nhưng giữ nguyên key.

### 10.2. Backoff và giới hạn retry

Client thường dùng exponential backoff và jitter để giảm tải khi dịch vụ gặp sự cố. Contract cần công bố hoặc thống nhất:

- Lỗi nào có thể retry.
- Thời gian chờ hoặc Retry-After nếu có.
- Số lần retry tối đa.
- Thời hạn tổng của thao tác.
- Cách giữ key trong toàn bộ vòng retry.

Test idempotency nên tách kiểm tra logic server khỏi chính sách backoff của client. Có thể có test client riêng để xác minh key không đổi qua các lần retry.

### 10.3. Trạng thái IN_PROGRESS

Nếu request đầu vẫn đang chạy, request thứ hai cùng key có thể:

- Chờ request đầu hoàn tất.
- Nhận response báo đang xử lý.
- Nhận conflict và hướng dẫn retry sau.

Test cần xác minh mã lỗi, body, Retry-After hoặc trạng thái tra cứu theo contract. Đồng thời xác minh request thứ hai không bắt đầu side effect thứ hai.

## 11. Thời hạn lưu idempotency key

Server thường không lưu key vô hạn. Contract cần xác định retention period hoặc quy tắc hết hạn.

Ví dụ:

- Key được lưu trong 24 giờ sau khi hoàn tất.
- Key đang IN_PROGRESS không hết hạn trước khi có cơ chế phục hồi.
- Sau khi hết hạn, server có thể coi key là mới.
- Client phải tra cứu trạng thái trước khi retry sau thời gian retention.

Đây chỉ là ví dụ chính sách; giá trị thực tế phụ thuộc nghiệp vụ, provider và yêu cầu đối soát.

### 11.1. Test tại biên thời gian

Kiểm tra:

- Retry ngay sau khi hoàn tất.
- Retry gần thời điểm hết hạn.
- Retry đúng tại thời điểm hết hạn theo quy ước timestamp.
- Retry sau khi hết hạn.
- Key đang xử lý lâu hơn thông thường.
- Bản ghi hết hạn được dọn trong khi request cùng key đến.

Đồng hồ test nên được kiểm soát hoặc giả lập để tránh phụ thuộc thời gian thực. Nếu hệ thống dùng TTL của cache hoặc database, cần xác minh hành vi khi việc dọn dữ liệu bị trễ.

### 11.2. Hết hạn không đồng nghĩa thao tác cũ chưa từng xảy ra

Sau khi key hết hạn, server có thể không còn đủ thông tin để nhận ra request lặp. Nếu client gửi lại key cũ, thao tác có thể được xử lý như mới tùy contract.

Với nghiệp vụ tài chính hoặc tạo tài nguyên quan trọng, retention cần phù hợp với thời gian retry thực tế và chính sách đối soát. Client không nên retry mù sau khi key hết hạn nếu không biết thao tác trước đã hoàn tất hay chưa.

## 12. Thiết kế test case cho idempotency

Một test idempotency tốt phải xác định:

- Một thao tác logic là gì.
- Key và scope nào nhận diện thao tác.
- Payload nào được coi là cùng request.
- Hệ thống phải trả response gì cho lần đầu và lần lặp.
- Side effect nào chỉ được xảy ra một lần.
- Trạng thái nào phải tồn tại sau lỗi hoặc retry.
- Key được giữ trong bao lâu.

### 12.1. Các lớp tình huống cơ bản

| Nhóm | Tình huống | Mục tiêu |
|---|---|---|
| First request | Key mới, payload hợp lệ | Xử lý và lưu kết quả |
| Exact retry | Cùng key, cùng payload | Không lặp side effect |
| Same key, changed payload | Cùng key, body khác | Từ chối hoặc xử lý theo mismatch contract |
| Same payload, new key | Body giống, key mới | Xác định đây là ý định mới |
| Concurrent duplicate | Hai request cùng key cùng lúc | Chỉ một hiệu ứng |
| In progress retry | Request thứ hai đến khi request đầu đang chạy | Không xử lý song song trùng |
| Retry after commit | Server commit nhưng response mất | Trả lại kết quả hoặc trạng thái đã lưu |
| Retry after rollback | Transaction thất bại trước commit | Phục hồi theo contract |
| Expired key | Gửi lại sau retention | Tuân thủ quy tắc hết hạn |
| Scope collision | Cùng key ở tenant khác | Cách ly kết quả |
| Authorization change | Caller mất quyền trước retry | Không lộ response trái phép |
| Provider retry | Gọi lại provider hoặc consumer | Không tạo hiệu ứng trùng xuyên ranh giới |

### 12.2. Test case mẫu: retry cùng key

| Trường | Nội dung |
|---|---|
| Test ID | TC-IDEM-001 |
| Requirement | REQ-API-IDEM-01 |
| Mục tiêu | Retry cùng một thao tác không tạo payment thứ hai |
| Tiền điều kiện | Tài khoản hợp lệ; đơn chưa thanh toán; key chưa tồn tại |
| Đầu vào | POST payment với key K-001 và payload đơn A-10 |
| Hành động | Gửi request lần đầu, sau đó gửi lại cùng key và body |
| Expected response | Theo contract: replay kết quả đầu hoặc trả trạng thái đã hoàn tất |
| Expected state | Chỉ một payment được ghi nhận; đơn chỉ có một payment reference |
| Oracle | Payment ledger, transaction ID và response |
| Truy vết | Requirement, API contract và test run |

### 12.3. Test case mẫu: cùng key nhưng payload khác

| Trường | Nội dung |
|---|---|
| Test ID | TC-IDEM-002 |
| Requirement | REQ-API-IDEM-02 |
| Mục tiêu | Không cho dùng lại key với ý định có payload khác |
| Tiền điều kiện | Request đầu với key K-002 đã hoàn tất |
| Đầu vào | Request thứ hai dùng K-002 nhưng amount thay đổi |
| Hành động | Gửi request thứ hai |
| Expected response | Conflict hoặc lỗi key mismatch theo contract |
| Expected state | Không tạo payment mới; kết quả đầu vẫn nguyên vẹn |
| Oracle | Payment ledger, fingerprint và response |
| Truy vết | Requirement, API contract và test run |

### 12.4. Test case mẫu: hai request đồng thời

| Trường | Nội dung |
|---|---|
| Test ID | TC-IDEM-003 |
| Requirement | REQ-API-IDEM-03 |
| Mục tiêu | Request đồng thời cùng key chỉ tạo một hiệu ứng |
| Tiền điều kiện | Key K-003 chưa tồn tại; fixture payment sẵn sàng |
| Đầu vào | Hai request giống nhau, cùng key và body |
| Hành động | Đồng bộ thời điểm gửi bằng barrier |
| Expected response | Một kết quả xử lý; request còn lại nhận replay, in-progress hoặc conflict theo contract |
| Expected state | Một payment và một tác động nghiệp vụ |
| Oracle | Ledger, record idempotency, response và audit |
| Truy vết | Requirement, concurrency risk và test run |

## 13. Test side effect, không chỉ response

Một endpoint có thể trả cùng response cho request lặp nhưng vẫn tạo side effect hai lần. Do đó test phải quan sát nguồn dữ liệu có thẩm quyền.

Các side effect cần xem xét:

- Tạo bản ghi order hoặc payment.
- Trừ tiền hoặc ghi nhận giao dịch.
- Giảm tồn kho hoặc giữ chỗ.
- Phát message hoặc event.
- Gửi email hoặc SMS.
- Cấp quyền hoặc tạo credential.
- Gọi dịch vụ ngoài.
- Ghi nhận điểm thưởng hoặc số dư.

### 13.1. Phân biệt side effect nghiệp vụ và log kỹ thuật

Một request lặp có thể tạo thêm access log, trace span hoặc metric. Điều đó không nhất thiết vi phạm idempotency.

Hãy phân loại:

- Side effect nghiệp vụ: không được nhân đôi nếu contract yêu cầu idempotent.
- Side effect kỹ thuật: có thể ghi nhận mỗi lần nhận request.
- Side effect thông báo: có thể cần dedup riêng để không gửi email hoặc SMS lặp.

Nếu email xác nhận được phát hai lần dù payment chỉ tạo một lần, hệ thống vẫn có lỗi ở ranh giới notification. Test cần kiểm tra từng tác động theo yêu cầu.

### 13.2. Kiểm tra số lượng và tính duy nhất

Ví dụ sau khi retry thanh toán:

- Số payment có cùng logical operation ID bằng 1.
- Số debit trong ledger bằng 1.
- Order chỉ có một payment reference đang hiệu lực.
- Tổng số tiền bị ghi nợ không vượt amount của thao tác.
- Event thanh toán thành công không bị phát lặp ngoài contract.

Không chỉ kiểm tra số bản ghi trong một bảng nếu side effect có thể nằm ở ledger hoặc provider khác.

## 14. Idempotency ở message consumer và worker

Idempotency không chỉ dành cho HTTP API. Message broker thường giao message theo cơ chế at-least-once, nghĩa là consumer có thể nhận cùng message nhiều lần.

Ví dụ message:

~~~json
{
  "eventId": "evt-9001",
  "type": "PaymentCaptured",
  "paymentId": "pay-1001",
  "amount": 250000
}
~~~

Consumer có thể lưu eventId đã xử lý để bỏ qua message lặp.

### 14.1. Inbox deduplication

Một bảng inbox có thể lưu:

- Consumer hoặc handler scope.
- Event ID.
- Trạng thái xử lý.
- Thời điểm nhận và hoàn tất.
- Kết quả hoặc lỗi.

Khi nhận event đã hoàn tất, consumer không áp dụng lại hiệu ứng. Nếu event đang xử lý, hành vi cần được xác định theo cơ chế concurrency.

### 14.2. Kiểm tra message trùng

Test nên bao gồm:

- Cùng event ID, cùng payload.
- Cùng event ID, payload khác.
- Cùng payload nhưng event ID khác.
- Message đến đồng thời ở hai consumer.
- Consumer crash trước commit.
- Consumer commit rồi crash trước ACK.
- Message được giao lại sau khi ACK timeout.
- Event đến sai thứ tự nếu nghiệp vụ có sequence.

Oracle cần kiểm tra trạng thái nghiệp vụ, số lần áp dụng event, inbox record và ACK behavior.

### 14.3. Inbox và business effect cần nhất quán

Nếu consumer đánh dấu event đã xử lý trước khi commit business effect, crash có thể làm mất tác động. Nếu commit effect trước khi ghi inbox, crash có thể khiến message lặp tạo tác động thứ hai.

Khi hai thao tác nằm trong cùng database, có thể commit inbox marker và business update trong cùng transaction. Nếu có hệ thống ngoài, cần cơ chế phối hợp và đối soát phù hợp.

Test nên mô phỏng lỗi tại các ranh giới commit và ACK, không chỉ gửi cùng message hai lần tuần tự.

## 15. Idempotency và các kiểu deduplication khác

Idempotency thường được triển khai cùng deduplication, nhưng hai khái niệm không đồng nhất.

| Khái niệm | Ý nghĩa |
|---|---|
| Idempotency | Lặp cùng một thao tác logic không làm tăng hiệu ứng nghiệp vụ ngoài ý muốn |
| Deduplication | Nhận diện và loại bỏ bản sao theo một định danh hoặc quy tắc |
| Retry | Gửi lại thao tác vì kết quả chưa rõ hoặc lỗi tạm thời |
| Exactly-once processing | Tuyên bố xử lý đúng một lần trong một phạm vi; cần nêu rõ ranh giới và giả định |
| At-least-once delivery | Message có thể được giao một hoặc nhiều lần |
| Replay | Trả lại kết quả đã lưu cho một thao tác đã xử lý |

Deduplication theo event ID có thể giúp consumer đạt hiệu ứng idempotent. Nhưng deduplication theo payload có thể gộp nhầm hai thao tác hợp lệ giống nhau.

### 15.1. Idempotency key và business uniqueness

Idempotency key bảo vệ một lần gửi lại của cùng ý định. Business uniqueness bảo vệ quy tắc không được tạo hai thực thể có cùng thuộc tính nghiệp vụ.

Ví dụ một đơn hàng có thể chỉ có một mã tham chiếu bên ngoài. Ngay cả khi client gửi hai key khác nhau do lỗi, unique constraint trên external reference vẫn có thể ngăn tạo hai đơn.

Hai lớp bảo vệ có mục đích khác nhau:

- Idempotency key xử lý retry của một operation.
- Business constraint bảo vệ invariant dữ liệu.

Test cần xác minh cả hai khi nghiệp vụ yêu cầu.

## 16. Các lỗi thiết kế idempotency thường gặp

- **Tạo key mới cho mỗi retry:** server xem mỗi request là thao tác mới.
- **Tái sử dụng một key cho thao tác mới:** server trả lại kết quả cũ.
- **Không kiểm tra payload mismatch:** cùng key có thể thay đổi amount hoặc tài nguyên đích.
- **Không giới hạn scope:** key của tenant này ảnh hưởng tenant khác.
- **Không xử lý concurrency:** hai request cùng key cùng thực hiện side effect.
- **Ghi key sau side effect mà không có phục hồi:** crash giữa hai bước có thể tạo tác động trùng.
- **Đánh dấu hoàn tất trước khi commit nghiệp vụ:** retry có thể bị bỏ qua dù tác động chưa tồn tại.
- **Replay response trước authorization:** lộ dữ liệu cho caller không có quyền.
- **TTL quá ngắn:** retry hợp lệ sau một khoảng thời gian có thể bị coi là mới.
- **TTL không được quản lý:** dữ liệu key tăng không giới hạn.
- **Không phân biệt lỗi tạm thời và lỗi cuối:** retry có thể lặp tác động hoặc bị chặn sai.
- **Chỉ test response:** bỏ sót side effect trùng trong database hoặc provider.
- **Dùng payload làm định danh duy nhất:** gộp nhầm hai ý định nghiệp vụ giống nhau.
- **Tin rằng idempotency bảo đảm exactly-once:** bỏ qua ranh giới hệ thống và khả năng lỗi độc lập.

## 17. Ma trận kiểm thử idempotency

Ma trận dưới đây là điểm bắt đầu để thiết kế test cho một API tạo payment hoặc order. Điều chỉnh theo contract cụ thể.

| ID | Key | Payload | Thời điểm | Expected chính |
|---|---|---|---|---|
| IDEM-01 | Mới | Hợp lệ | Lần đầu | Tạo một hiệu ứng |
| IDEM-02 | Cùng key | Giống hệt | Sau khi hoàn tất | Không tạo hiệu ứng thứ hai |
| IDEM-03 | Cùng key | Khác amount | Sau khi hoàn tất | Key mismatch theo contract |
| IDEM-04 | Cùng key | Khác resource ID | Sau khi hoàn tất | Không dùng lại kết quả sai |
| IDEM-05 | Key mới | Payload giống | Sau khi hoàn tất request trước | Xử lý như operation mới nếu contract quy định |
| IDEM-06 | Cùng key | Giống hệt | Đồng thời | Một hiệu ứng duy nhất |
| IDEM-07 | Cùng key | Giống hệt | Trong trạng thái IN_PROGRESS | Không khởi chạy side effect thứ hai |
| IDEM-08 | Cùng key | Giống hệt | Sau commit, trước response | Retry lấy kết quả đã commit |
| IDEM-09 | Cùng key | Giống hệt | Sau rollback | Phục hồi theo contract |
| IDEM-10 | Cùng key | Giống hệt | Gần thời điểm TTL | Theo quy tắc retention |
| IDEM-11 | Cùng key | Giống hệt | Sau TTL | Theo chính sách key hết hạn |
| IDEM-12 | Cùng key, scope khác | Giống hệt | Hai tenant | Không rò rỉ hoặc gộp kết quả |
| IDEM-13 | Cùng key | Giống hệt | Caller mất quyền | Không bỏ qua authorization |
| IDEM-14 | Cùng event ID | Giống payload | Consumer nhận lặp | Chỉ áp dụng event một lần |
| IDEM-15 | Cùng event ID | Payload khác | Consumer nhận lặp | Phát hiện xung đột hoặc từ chối |
| IDEM-16 | Cùng key | Giống hệt | Provider timeout | Đối soát hoặc retry an toàn |

## 18. Kiểm thử failure injection

Các lỗi quan trọng của idempotency thường nằm giữa hai bước, chẳng hạn side effect đã xảy ra nhưng kết quả chưa được lưu. Failure injection giúp kiểm tra những điểm này.

Có thể mô phỏng:

- Client mất kết nối trước khi gửi hết request.
- Server nhận request nhưng process dừng trước khi bắt đầu xử lý.
- Server hoàn tất side effect rồi dừng trước khi ghi response.
- Database commit thành công nhưng response bị mất.
- Provider hoàn tất nhưng API gateway timeout.
- Worker xử lý xong nhưng ACK bị mất.
- Lock hết hạn khi worker cũ vẫn còn chạy.
- Cache mất dữ liệu trong khi database vẫn giữ transaction.

### 18.1. Xác định điểm chèn lỗi

Mỗi điểm lỗi cần có:

- Vị trí trong workflow.
- Trạng thái dữ liệu trước lỗi.
- Side effect đã xảy ra hay chưa.
- Kết quả server đã commit hay chưa.
- Hành động retry dự kiến.
- Oracle để xác minh phục hồi.

Không chèn lỗi tùy tiện khiến test không biết đang mô phỏng trường hợp nào. Dùng hook kiểm thử hoặc fake dependency để tạo điểm dừng có kiểm soát.

### 18.2. Ví dụ test crash sau commit

| Trường | Nội dung |
|---|---|
| Test ID | TC-IDEM-FAIL-004 |
| Requirement | REQ-PAYMENT-RECOVERY-01 |
| Tiền điều kiện | Key K-004 chưa tồn tại; payment fixture hợp lệ |
| Hành động | Cho server commit payment và idempotency result, sau đó làm mất response trước khi client nhận |
| Retry | Client gửi lại cùng key và payload |
| Expected | Server trả kết quả đã lưu hoặc response replay theo contract |
| Invariant | Chỉ một payment/debit tồn tại |
| Oracle | Payment ledger, idempotency record, response và provider transaction |

### 18.3. Ví dụ test crash trước commit

| Trường | Nội dung |
|---|---|
| Test ID | TC-IDEM-FAIL-005 |
| Requirement | REQ-PAYMENT-RECOVERY-02 |
| Tiền điều kiện | Key K-005 chưa tồn tại |
| Hành động | Làm transaction rollback trước khi business effect và idempotency result được commit |
| Retry | Gửi lại cùng key và payload |
| Expected | Request có thể được xử lý lại theo contract |
| Invariant | Không có bản ghi dở dang hoặc side effect trùng |
| Oracle | Database snapshot, ledger và trạng thái key |

## 19. Quan sát và khả năng truy vết

Khi điều tra lỗi request trùng, cần nối được các lần gửi với cùng logical operation.

Các trường quan sát hữu ích:

- Idempotency key hoặc hash đã che dữ liệu nhạy cảm.
- Operation ID.
- Request ID riêng cho từng lần truyền.
- Tenant hoặc merchant scope.
- Request fingerprint.
- Trạng thái xử lý.
- Resource ID hoặc transaction ID.
- Thời điểm nhận, bắt đầu, commit và hoàn tất.
- Retry count hoặc nguồn retry.
- Correlation ID và trace ID.

Không dùng idempotency key làm thông tin xác thực. Khi log, cần tránh ghi body chứa dữ liệu nhạy cảm hoặc lưu key nguyên dạng nếu chính sách bảo mật yêu cầu che.

### 19.1. Phân biệt Operation ID và Request ID

Một operation logic có thể có nhiều lần truyền request:

| Lần gửi | Operation ID | Request ID | Idempotency key |
|---|---|---|---|
| Lần đầu | OP-100 | REQ-1 | K-100 |
| Retry 1 | OP-100 | REQ-2 | K-100 |
| Retry 2 | OP-100 | REQ-3 | K-100 |

Operation ID và key giữ nguyên để nhận diện ý định; Request ID có thể khác cho từng lần truyền. Sự phân biệt này giúp quan sát retry mà không gộp mất từng request.

### 19.2. Truy vết từ requirement đến test

Một cấu trúc truy vết có thể là:

~~~text
REQ-PAYMENT-IDEM-01
  -> API contract: POST /payments
  -> Rule: same key + same payload => one payment effect
  -> Risk: duplicate debit
  -> Test: TC-IDEM-001, TC-IDEM-003, TC-IDEM-FAIL-004
  -> Evidence: ledger, idempotency record, provider transaction
~~~

Khi contract thay đổi, nhóm có thể xác định test nào cần cập nhật và rủi ro nào bị ảnh hưởng.

## 20. Ví dụ thực hành: API thanh toán

Giả sử API thanh toán có contract:

- Client gửi POST /payments với idempotency key.
- Key được scope theo merchant và endpoint.
- Cùng key, cùng payload trong thời hạn lưu trả lại kết quả đã lưu.
- Cùng key, payload khác trả lỗi conflict.
- Request đang xử lý trả trạng thái IN_PROGRESS.
- Một logical operation chỉ tạo một payment và một debit.
- Key được lưu trong 24 giờ sau khi hoàn tất.

Đây là bộ quy tắc giả định để minh họa; dự án thực tế cần dùng chính sách đã được API owner phê duyệt.

### 20.1. Test lần đầu

Đầu vào:

~~~http
POST /payments
Idempotency-Key: K-PAY-001
Content-Type: application/json

{"orderId":"ORD-10","amount":250000,"currency":"VND"}
~~~

Expected:

- Response thành công theo contract.
- Có một payment ID.
- Ledger có một debit với amount 250.000 VND.
- Bản ghi idempotency ở trạng thái COMPLETED.

### 20.2. Test retry cùng request

Gửi lại đúng key và payload.

Expected:

- Không tạo payment ID mới.
- Không tạo debit thứ hai.
- Kết quả được replay hoặc trả theo chính sách đã công bố.
- Operation ID vẫn là thao tác ban đầu.

### 20.3. Test key reuse với amount khác

Giữ key K-PAY-001 nhưng đổi amount thành 300.000 VND.

Expected:

- Server phát hiện fingerprint mismatch.
- Trả lỗi theo contract.
- Không ghi thêm debit.
- Kết quả ban đầu không bị thay thế.

### 20.4. Test hai request đồng thời

Gửi hai request cùng key và body qua hai client đồng bộ bằng barrier.

Expected:

- Chỉ một payment được tạo.
- Một request có thể nhận kết quả hoàn tất; request kia nhận replay hoặc trạng thái đang xử lý.
- Không có hai debit.
- Record idempotency cuối cùng ở trạng thái COMPLETED.

### 20.5. Test sau khi response bị mất

Cho server commit payment nhưng chặn response trước khi client nhận.

Expected:

- Client không tạo key mới khi retry.
- Request retry cùng key nhận lại kết quả đã commit.
- Ledger vẫn chỉ có một debit.

### 20.6. Test hết hạn key

Dùng clock giả lập để chạy qua thời hạn 24 giờ.

Expected:

- Trước thời điểm hết hạn, key vẫn nhận diện request cũ.
- Sau thời điểm hết hạn, server xử lý theo contract retention.
- Client có quy trình tra cứu trạng thái trước khi gửi lại một thao tác có thể đã hoàn tất.

## 21. Phân biệt lỗi sản phẩm, lỗi client và lỗi contract

Khi phát hiện duplicate effect, không phải lúc nào nguyên nhân cũng nằm ở server.

| Dấu hiệu | Khả năng cần điều tra |
|---|---|
| Retry tạo key mới | Client không giữ operation identity |
| Cùng key, body thay đổi | Client sửa payload trong khi retry hoặc tái sử dụng key |
| Cùng key, cùng body tạo hai effect | Server concurrency, transaction hoặc dedup lỗi |
| Server replay đúng nhưng email gửi hai lần | Notification consumer thiếu dedup |
| Key hết hạn trước khi client retry | Retention không phù hợp hoặc client retry quá muộn |
| Request mới bị trả kết quả cũ | Client tái sử dụng key hoặc scope key quá rộng |
| Request của tenant khác nhận response | Scope hoặc authorization lỗi |
| Consumer nhận message lặp và áp dụng hai lần | Inbox/deduplication hoặc transaction boundary lỗi |

Triage cần thu thập request ID, operation ID, key scope, fingerprint, timeline và các side effect có thẩm quyền trước khi kết luận.

## 22. Checklist thiết kế API idempotency

| Nhóm | Câu hỏi rà soát |
|---|---|
| Ý định | Một logical operation được định danh như thế nào? |
| Method | HTTP method có semantics phù hợp với hành vi endpoint không? |
| Key | Header hoặc field nào mang idempotency key? |
| Uniqueness | Key duy nhất trong scope nào? |
| Client | Client có giữ nguyên key qua mọi retry của cùng thao tác không? |
| Fingerprint | Trường nào xác định payload giống nhau? |
| Mismatch | Cùng key nhưng payload khác được xử lý thế nào? |
| Replay | Response nào được lưu và trả lại? |
| In progress | Request lặp khi request đầu đang chạy nhận gì? |
| Concurrency | Cơ chế nào ngăn hai request cùng tạo side effect? |
| Atomicity | Business effect và idempotency result có nhất quán không? |
| Failure | Crash trước/sau commit được phục hồi thế nào? |
| Provider | Side effect ngoài hệ thống có hỗ trợ key hoặc đối soát không? |
| Retention | Key được lưu bao lâu và hết hạn ra sao? |
| Security | Scope và authorization có ngăn rò rỉ kết quả không? |
| Side effects | Payment, event, email, inventory có được kiểm tra riêng không? |
| Observability | Có liên kết operation ID, request ID và key không? |
| Regression | Finding đã xác nhận có test cố định không? |

## 23. Checklist kiểm thử idempotency

| Nhóm test | Câu hỏi |
|---|---|
| First request | Request đầu có tạo đúng một kết quả và trạng thái không? |
| Exact retry | Cùng key và body có tránh side effect thứ hai không? |
| Payload mismatch | Cùng key với body khác có được phát hiện không? |
| New operation | Key mới có được coi là ý định mới theo contract không? |
| Concurrency | Nhiều request cùng key có chỉ tạo một hiệu ứng không? |
| In progress | Retry khi request đầu đang xử lý có an toàn không? |
| Commit boundary | Crash sau commit nhưng trước response có được xử lý đúng không? |
| Rollback | Crash trước commit có để lại trạng thái dở dang không? |
| Provider | Retry tới hệ thống ngoài có tránh giao dịch trùng không? |
| Retention | Key hoạt động đúng trước, tại và sau thời điểm hết hạn không? |
| Scope | Tenant hoặc merchant khác có bị ảnh hưởng không? |
| Authorization | Replay có thực hiện kiểm tra quyền phù hợp không? |
| Consumer | Message giao lại có bị áp dụng hai lần không? |
| Side effects | Ledger, event, notification và inventory có đúng số lần không? |
| Traceability | Test có gắn requirement, risk, operation và evidence không? |

## 24. Quy trình thực hành

Khi thiết kế test cho API có yêu cầu trùng và thao tác được gửi lại:

1. Đọc API contract và xác định thao tác nào cần idempotent.
2. Phân biệt retry của cùng ý định với thao tác nghiệp vụ mới.
3. Xác định key, scope, uniqueness và retention.
4. Định nghĩa fingerprint và chính sách khi payload thay đổi.
5. Xác định response cho request đầu, retry hoàn tất và retry đang xử lý.
6. Mô hình hóa trạng thái key và ranh giới commit.
7. Xác định side effect cần kiểm tra ở database và dịch vụ ngoài.
8. Viết test tuần tự cho first request, exact retry và payload mismatch.
9. Viết test concurrency bằng barrier hoặc hook đồng bộ.
10. Chèn lỗi tại các điểm trước commit, sau commit và trước response.
11. Kiểm tra key hết hạn, scope khác và authorization thay đổi.
12. Kiểm tra message redelivery và consumer deduplication nếu có.
13. Thu thập operation ID, request ID, key, fingerprint, ledger và event.
14. Liên kết test với requirement, risk và API contract.
15. Chuyển mọi finding thành regression test có thể tái hiện.

Idempotency giúp hệ thống xử lý an toàn hơn khi request hoặc message được gửi lại, nhưng chỉ có hiệu lực trong scope, thời hạn và ranh giới đã thiết kế. Một bộ test có ý nghĩa phải xác minh cả response lẫn trạng thái và side effect, bao gồm các trường hợp đồng thời, timeout, crash và retry sau commit. Khi contract mô tả rõ key, payload identity, replay, retention và phục hồi, test case sẽ có expected result cụ thể và truy vết được tới quy tắc nghiệp vụ.
