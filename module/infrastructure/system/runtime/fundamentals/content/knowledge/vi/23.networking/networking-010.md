# Mất kết nối, gửi lại và giới hạn suy luận về việc đầu bên kia đã xử lý

Trong giao tiếp mạng, một chương trình gửi yêu cầu đến dịch vụ khác rồi chờ phản hồi. Nếu kết nối bị ngắt hoặc hết thời gian chờ, bên gửi có thể không nhận được câu trả lời. Nhưng việc không nhận được phản hồi không cho biết chắc chắn yêu cầu đã thất bại: đầu bên kia có thể chưa nhận được dữ liệu, đã nhận nhưng chưa xử lý, đã xử lý nhưng chưa lưu kết quả, hoặc đã hoàn tất rồi nhưng phản hồi bị mất trên đường về.

Đây là một trong những điểm khó nhất của hệ thống phân tán: **mất liên lạc không đồng nghĩa thao tác ở đầu bên kia chưa xảy ra**. Nếu gửi lại một yêu cầu có tác dụng phụ, hệ thống có thể thực hiện thao tác hai lần. Nếu không gửi lại, một thao tác chưa từng đến nơi có thể bị mất. Muốn xử lý đúng, chương trình cần hiểu mức xác nhận đang nhận được, xác định thao tác có thể lặp an toàn hay không, và thiết kế cơ chế nhận diện yêu cầu trùng.

Trong module **RUNTIME_FUNDAMENTALS**, bài này giải thích runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các nguyên tắc áp dụng cho client-server, dịch vụ nội bộ, worker, message broker, thiết bị và giao tiếp qua mạng; API và giao thức cụ thể có thể khác nhau.

## 1. Mất kết nối tạo ra trạng thái không chắc chắn

### 1.1. Một yêu cầu đi qua nhiều bước

Một thao tác mạng thường đi qua nhiều tầng:

~~~text
Client application
       │ tạo request
       ▼
Client runtime / socket buffer
       │ truyền dữ liệu
       ▼
Network / intermediary
       │ chuyển tiếp
       ▼
Server transport
       │ giao dữ liệu cho ứng dụng
       ▼
Server application
       │ thực hiện nghiệp vụ
       ▼
Database / external resource
       │
       ▼
Server tạo response
       │
       ▼
Response quay về client
~~~

Một lỗi có thể xảy ra ở bất kỳ bước nào. Client chỉ quan sát được một phần tiến trình, nên không phải lúc nào cũng biết request đã đi đến đâu.

### 1.2. Ví dụ phản hồi bị mất sau khi thao tác thành công

Giả sử client gửi yêu cầu tạo một bản ghi. Server nhận yêu cầu, ghi bản ghi vào cơ sở dữ liệu và tạo phản hồi thành công. Nhưng kết nối bị ngắt trước khi client nhận được phản hồi.

~~~text
Client                         Server
  │                              │
  ├──── create record ──────────►│
  │                              ├─ ghi DB thành công
  │                              ├─ tạo response
  │        X kết nối đứt          │
  │◄──── response không tới ─────X
  │
  └─ client chỉ thấy timeout
~~~

Client không thể kết luận bản ghi chưa được tạo. Nếu gửi lại yêu cầu như một thao tác mới, server có thể tạo bản ghi thứ hai.

### 1.3. Các trạng thái có thể xảy ra khi client timeout

Sau timeout, ít nhất có các khả năng:

1. Request chưa rời khỏi client.
2. Request đã được gửi một phần nhưng chưa đến server.
3. Server đã nhận request nhưng chưa bắt đầu xử lý.
4. Server đang xử lý và chưa hoàn tất.
5. Server đã thực hiện tác dụng phụ nhưng chưa gửi response.
6. Server đã gửi response nhưng response bị mất hoặc client không đọc được.
7. Server đã hoàn tất, nhưng client timeout trước khi xử lý response.

Các trạng thái này có thể dẫn đến cùng một biểu hiện ở client: không có phản hồi đúng hạn.

### 1.4. Unknown outcome

Khi client không thể xác định thao tác đã được thực hiện hay chưa, kết quả nên được xem là **unknown outcome** (kết quả chưa xác định), thay vì tự động coi là thất bại hoặc thành công.

Đây là trạng thái nghiệp vụ quan trọng. Nó cho biết cần tra cứu hoặc đối soát trước khi quyết định gửi lại một thao tác có tác dụng phụ.

## 2. Những gì có thể và không thể suy ra từ kết nối

### 2.1. Gửi thành công ở client chưa chứng minh server đã nhận

Một thao tác gửi dữ liệu thành công có thể chỉ có nghĩa runtime hoặc hệ điều hành đã chấp nhận byte vào buffer gửi cục bộ. Dữ liệu vẫn có thể chưa được truyền, bị mất khi kết nối hỏng hoặc không đến được ứng dụng server.

Vì vậy, kết quả thành công của lời gọi send/write ở client không phải xác nhận nghiệp vụ từ server.

### 2.2. TCP ACK xác nhận ở tầng vận chuyển

Với TCP, ACK xác nhận rằng đầu TCP bên kia đã nhận một phạm vi byte theo cơ chế giao thức. Nó không chứng minh:

- Ứng dụng server đã đọc các byte đó.
- Request đã được phân tích hợp lệ.
- Nghiệp vụ đã bắt đầu hoặc hoàn tất.
- Database đã commit.
- Tác dụng phụ bên ngoài đã được thực hiện.

TCP cung cấp luồng byte tin cậy theo kết nối, nhưng không định nghĩa ý nghĩa nghiệp vụ của request.

### 2.3. Đóng kết nối có trật tự cũng không xác nhận nghiệp vụ

Một kết nối được đóng theo thủ tục bình thường cho biết trạng thái kết nối ở tầng vận chuyển đã kết thúc theo giao thức. Nó không tự cho biết mọi request trước đó đã được xử lý và commit theo ý nghĩa ứng dụng.

Ngược lại, reset hoặc mất kết nối đột ngột cũng không chứng minh server chưa thực hiện thao tác. Server có thể đã hoàn tất trước khi phát hiện kết nối bị mất.

### 2.4. Mức xác nhận khác nhau

| Mức xác nhận | Có thể chứng minh điều gì? | Không tự chứng minh điều gì? |
|---|---|---|
| Client send/write thành công | Local API đã chấp nhận dữ liệu theo hợp đồng | Server đã nhận hoặc xử lý |
| TCP ACK | TCP peer đã nhận byte được xác nhận | Ứng dụng đã đọc, hiểu hoặc commit |
| Server nhận request | Request đã đến một thành phần server | Nghiệp vụ đã hoàn tất |
| Application ACK kiểu accepted | Server đã chấp nhận request theo hợp đồng | Tác vụ nền đã hoàn tất |
| Application ACK kiểu completed | Ứng dụng tuyên bố xử lý đã hoàn tất | Dữ liệu đã bền vững nếu hợp đồng không nói rõ |
| Commit confirmation | Hệ thống xác nhận giao dịch đã commit theo hợp đồng lưu trữ | Các hệ thống phụ thuộc bên ngoài cũng đã hoàn tất |

Khi thiết kế giao thức, cần đặt tên và định nghĩa rõ ACK đang xác nhận điều gì.

## 3. Phân loại lỗi trước khi quyết định gửi lại

### 3.1. Lỗi có thể xác định thao tác chưa được gửi

Một số lỗi xảy ra trước khi request được gửi đến dịch vụ, ví dụ dữ liệu đầu vào không hợp lệ hoặc không thể tạo kết nối trước khi gửi request. Trong trường hợp biết chắc thao tác chưa đến nơi, có thể sửa lỗi hoặc thử lại tùy nguyên nhân.

Tuy nhiên, chỉ dựa vào việc connect thất bại không đủ để kết luận một thao tác trước đó chưa được xử lý. Cần phân biệt lần thử hiện tại với các lần thử trước và các request đang bay.

### 3.2. Lỗi tạm thời có thể thử lại

Ví dụ:

- Kết nối tạm thời không thiết lập được.
- Một dịch vụ trả trạng thái quá tải hoặc yêu cầu thử lại sau.
- DNS hoặc một thành phần trung gian gặp lỗi tạm thời.
- Kết nối bị reset trong điều kiện mạng không ổn định.
- Server tạm thời không có đủ worker hoặc connection slot.

Lỗi có thể tạm thời không đồng nghĩa thao tác an toàn để gửi lại. Nếu request có thể đã được xử lý, vẫn cần idempotency hoặc cơ chế tra cứu kết quả.

### 3.3. Lỗi không nên tự động thử lại

Ví dụ:

- Request sai định dạng hoặc vi phạm validation.
- Không đủ quyền truy cập.
- Tài nguyên không tồn tại theo trạng thái nghiệp vụ hiện tại.
- Xung đột phiên bản hoặc vi phạm invariant.
- Thao tác bị từ chối vĩnh viễn theo chính sách.

Retry cùng một request không sửa được lỗi đầu vào hoặc quyền. Một số lỗi có thể trở nên hợp lệ sau khi trạng thái thay đổi, nhưng khi đó cần một quyết định nghiệp vụ mới chứ không phải retry mù quáng.

### 3.4. Lỗi có kết quả không xác định

Timeout, connection reset giữa lúc gửi/nhận hoặc response bị mất thường tạo kết quả không xác định. Trước khi retry, cần hỏi:

- Request có thể đã đến server chưa?
- Server có thể đã tạo tác dụng phụ chưa?
- Thao tác có idempotent không?
- Có idempotency key hoặc API tra cứu trạng thái không?
- Retry có thể tạo tác dụng phụ trùng không?

## 4. Retry là gì?

### 4.1. Retry gửi lại thao tác

**Retry** là thực hiện lại một thao tác sau khi lần trước thất bại hoặc không có kết quả trong thời hạn mong muốn.

~~~text
Gửi request
    │
    ▼
Nhận kết quả?
  /       \
Có         Không / lỗi tạm thời
│                 │
▼                 ▼
Kết thúc       Đánh giá có retry an toàn?
                    │
               ┌────┴────┐
               ▼         ▼
             An toàn   Không rõ/không an toàn
               │         │
               ▼         ▼
          Chờ backoff  Tra cứu/đối soát
               │
               ▼
           Gửi lại
~~~

Retry là chính sách ở tầng ứng dụng hoặc client library. TCP có cơ chế truyền lại segment riêng, nhưng TCP retransmission không giống việc ứng dụng gửi lại toàn bộ request nghiệp vụ.

### 4.2. Retry không tự làm thao tác an toàn

Nếu một request tạo đơn hàng, chuyển tiền, gửi email hoặc phát lệnh điều khiển thiết bị, gửi lại có thể lặp tác dụng phụ. Retry chỉ an toàn khi:

- Thao tác có tính idempotent.
- Server nhận diện và khử request trùng.
- Client tra cứu được trạng thái trước khi quyết định.
- Hoặc nghiệp vụ chấp nhận rõ ràng việc thực hiện nhiều lần.

### 4.3. Retry chỉ với lỗi phù hợp

Chính sách retry cần phân loại lỗi:

| Loại lỗi | Hành động thường phù hợp |
|---|---|
| Validation/permanent client error | Không retry tự động; sửa request |
| Authentication/authorization | Làm mới credential hoặc dừng theo chính sách; không lặp mù |
| Rate limit/overload có hướng dẫn | Tôn trọng thời điểm thử lại và giới hạn retry |
| Temporary network failure | Có thể retry nếu thao tác an toàn hoặc có dedup |
| Timeout/connection loss sau khi gửi | Xem là unknown outcome; tra cứu hoặc retry bằng cùng idempotency key |
| Conflict/version mismatch | Đọc trạng thái mới và tạo quyết định cập nhật mới |
| Server internal error | Chỉ retry khi hợp đồng xác định là tạm thời và tác dụng phụ được bảo vệ |

Mã trạng thái HTTP hoặc mã lỗi riêng lẻ chưa đủ để xác định an toàn; cần biết ngữ nghĩa nghiệp vụ của endpoint.

## 5. At-most-once, at-least-once và exactly-once

### 5.1. At-most-once

**At-most-once** nghĩa là hệ thống không thực hiện lại cùng một thao tác logic sau khi đã gửi một lần, hoặc không chấp nhận bản gửi trùng. Cách này tránh lặp thao tác nhưng có thể làm mất công việc nếu request chưa đến nơi hoặc chưa được xử lý.

Ví dụ, client gửi lệnh một lần rồi timeout và không thử lại. Lệnh có thể đã được thực hiện hoặc có thể chưa đến server; client chấp nhận trạng thái không chắc chắn để tránh tạo tác dụng phụ trùng.

### 5.2. At-least-once

**At-least-once** nghĩa là hệ thống tiếp tục gửi hoặc giao lại cho đến khi nhận xác nhận theo chính sách. Cách này tăng khả năng công việc cuối cùng được xử lý, nhưng cùng một thông điệp có thể đến nhiều lần.

Bên nhận cần idempotency hoặc deduplication để xử lý nhiều lần giao mà chỉ tạo một tác dụng phụ logic.

### 5.3. Exactly-once delivery và exactly-once effect

Trong môi trường có lỗi mạng, bên gửi có thể không biết thông điệp đã được xử lý hay chưa. Vì vậy, việc bảo đảm thông điệp chỉ được truyền đúng một lần qua mạng là một mục tiêu khác với việc bảo đảm **tác dụng nghiệp vụ chỉ xảy ra một lần**.

Một hệ thống có thể giao thông điệp nhiều lần nhưng tạo exactly-once effect trong một phạm vi giao dịch nhờ deduplication và commit nguyên tử. Bảo đảm đó có giới hạn: nó phụ thuộc vào nơi lưu dedup state, nơi thực hiện tác dụng phụ và ranh giới transaction.

### 5.4. Bảng so sánh

| Mô hình | Mục tiêu | Rủi ro |
|---|---|---|
| At-most-once | Không thực hiện lặp | Có thể mất thao tác |
| At-least-once | Tiếp tục giao đến khi có xác nhận | Có thể giao trùng |
| Exactly-once effect trong một transaction | Một tác dụng logic trong phạm vi được bảo vệ | Cần dedup state và side effect được phối hợp nguyên tử |

Không nên tuyên bố “exactly once” mà không chỉ rõ exactly once ở tầng nào, trong phạm vi dữ liệu nào và với điều kiện lỗi nào.

## 6. Idempotency

### 6.1. Idempotent operation là gì?

Một thao tác **idempotent** có tính chất: thực hiện một lần hay lặp lại cùng thao tác với cùng ý nghĩa đều dẫn đến cùng trạng thái cuối cùng.

Ví dụ khái niệm:

- Đặt trạng thái thiết bị thành OFF có thể idempotent nếu lệnh chỉ đặt trạng thái đích.
- Ghi giá trị cấu hình thành 10 có thể idempotent.
- Tạo một bản ghi mới với ID được xác định trước và quy tắc upsert phù hợp có thể idempotent.

Ngược lại:

- Tăng bộ đếm thêm 1.
- Tạo một bản ghi mới với ID tự sinh mỗi lần.
- Trừ tiền từ số dư.
- Gửi một thông báo mới.

Các thao tác này không tự idempotent vì mỗi lần thực hiện có thể tạo thêm tác dụng phụ.

### 6.2. Idempotency phụ thuộc định nghĩa thao tác

Một thao tác đặt trạng thái thành OFF có thể idempotent về trạng thái thiết bị, nhưng nếu mỗi lần gọi đều gửi email xác nhận hoặc tính phí dịch vụ thì toàn bộ hành vi chưa chắc idempotent.

Phải xác định phạm vi: trạng thái chính, bản ghi phụ, thông báo, audit event và các side effect khác.

### 6.3. Idempotency không phải chỉ so sánh payload

Hai request có payload giống nhau chưa chắc là cùng một thao tác logic. Người dùng có thể chủ ý tạo hai đơn hàng giống nhau. Ngược lại, cùng một thao tác được retry có thể mang metadata khác như timestamp hoặc trace ID.

Do đó, cần một định danh thao tác ổn định thay vì suy luận trùng lặp chỉ từ nội dung request.

## 7. Idempotency key và nhận diện request trùng

### 7.1. Idempotency key

**Idempotency key** là một định danh duy nhất do bên gọi tạo cho một thao tác logic. Khi retry, client gửi lại cùng key để server biết đây là lần thử khác của cùng một yêu cầu.

~~~text
Logical operation: tạo đơn hàng
Idempotency key: K-12345

Attempt 1 ── key K-12345 ──► Server
    timeout

Attempt 2 ── key K-12345 ──► Server

Server nhận ra cùng key và trả kết quả đã lưu
thay vì tạo thêm đơn hàng.
~~~

Key cần được tạo một lần cho một thao tác logic, lưu lại đủ lâu và dùng lại qua mọi lần retry. Tạo key mới cho mỗi lần retry sẽ làm mất khả năng nhận diện request trùng.

### 7.2. Phạm vi key

Server thường cần kết hợp key với phạm vi như:

- Tài khoản hoặc tenant.
- Loại endpoint/thao tác.
- Dịch vụ hoặc namespace.
- Khoảng thời gian lưu dedup record.

Không nên dùng một key toàn cục không có phạm vi nếu các khách hàng hoặc loại thao tác khác nhau có thể vô tình va chạm.

### 7.3. Ràng buộc payload với key

Server nên lưu fingerprint hoặc hash của nội dung nghiệp vụ gắn với key. Nếu cùng key được dùng lại với payload khác, server cần từ chối hoặc báo xung đột thay vì trả nhầm kết quả của request trước.

Metadata như trace ID hoặc thời gian gửi có thể thay đổi giữa các lần retry; fingerprint cần dựa trên phần dữ liệu định nghĩa cùng một thao tác logic.

### 7.4. Lưu kết quả để trả lại

Một bản ghi idempotency có thể lưu:

| Trường | Ý nghĩa |
|---|---|
| Scope | Phạm vi tenant/endpoint/thao tác |
| Key | Định danh thao tác logic |
| Request fingerprint | Kiểm tra key có bị dùng với payload khác |
| Status | In progress, completed hoặc failed theo chính sách |
| Result/reference | Kết quả hoặc ID tài nguyên đã tạo |
| Created/updated time | Phục vụ retention và điều tra |

Khi nhận request cùng key:

1. Nếu chưa có key, đăng ký thao tác và thực hiện theo giao thức.
2. Nếu key đang xử lý, chờ, trả trạng thái pending hoặc hướng dẫn tra cứu.
3. Nếu key đã hoàn tất, trả lại kết quả đã lưu.
4. Nếu key có fingerprint khác, từ chối vì xung đột.

### 7.5. Concurrent duplicate requests

Hai bản retry có thể đến gần như đồng thời. Nếu server chỉ kiểm tra key rồi mới insert mà không có unique constraint hoặc đồng bộ nguyên tử, cả hai request có thể cùng thấy “chưa tồn tại” và cùng thực hiện side effect.

Cần bảo vệ việc claim key bằng unique constraint, transaction, atomic insert-if-absent hoặc cơ chế đồng bộ tương đương. Sau đó chỉ một worker được quyền thực hiện thao tác logic.

### 7.6. Retention của dedup record

Nếu xóa idempotency record quá sớm, một retry đến muộn có thể bị xem như thao tác mới. Thời gian giữ record cần phù hợp với:

- Thời gian retry tối đa của client.
- Thời gian message có thể nằm trong queue.
- Khả năng replay sau outage.
- Thời gian đối soát nghiệp vụ.
- Yêu cầu lưu trữ và quyền riêng tư.

Không có retention vô hạn miễn phí; cần cân bằng dung lượng, nguy cơ trùng và quy tắc hết hạn key.

## 8. Retry policy: backoff, jitter và retry budget

### 8.1. Vì sao không retry liên tục?

Nếu dịch vụ đang quá tải, nhiều client retry ngay lập tức sẽ tạo thêm tải, khiến dịch vụ càng khó phục hồi. Đây là retry storm.

~~~text
Dịch vụ quá tải
      │
      ▼
Request timeout
      │
      ▼
Nhiều client retry ngay
      │
      ▼
Tải tăng thêm
      │
      ▼
Timeout nhiều hơn
      │
      └────► vòng lặp quá tải
~~~

### 8.2. Exponential backoff

Exponential backoff tăng khoảng chờ theo số lần thử:

\[
delay_n = \min(cap,\ base \times 2^n)
\]

Trong đó:

- base là thời gian chờ ban đầu.
- n là số thứ tự lần retry.
- cap là mức chờ tối đa.

Ví dụ minh họa với base 200 ms và cap 5 giây:

| Lần retry | Khoảng chờ trước khi áp dụng jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1.600 ms |
| 5 | 3.200 ms |
| 6 trở đi | Tối đa 5.000 ms |

### 8.3. Jitter

Nếu tất cả client dùng cùng lịch backoff, chúng có thể retry cùng lúc. **Jitter** thêm biến thiên ngẫu nhiên để phân tán thời điểm retry.

Một cách thường dùng là full jitter:

\[
actualDelay = random(0,\ cappedBackoff)
\]

Jitter giúp giảm hiện tượng nhiều client đồng bộ gửi lại cùng thời điểm.

### 8.4. Retry budget

**Retry budget** giới hạn tổng lượng retry trong một khoảng thời gian hoặc tỷ lệ so với request gốc. Nó giúp retry không chiếm hết năng lực của hệ thống khi lỗi kéo dài.

Ngân sách có thể giới hạn:

- Số lần retry cho một thao tác.
- Tổng thời gian retry theo deadline.
- Tỷ lệ retry trên tổng request.
- Số request retry đồng thời.
- Tổng số retry trong một client hoặc service instance.

### 8.5. Tránh retry ở nhiều tầng cùng lúc

Nếu HTTP client retry 3 lần, service wrapper retry 3 lần và gateway retry 3 lần, một request logic có thể tạo số lần thử lớn hơn nhiều so với dự kiến. Nên xác định tầng sở hữu retry policy, tổng deadline và cách các tầng phối hợp.

Không retry tự động ở mọi tầng mà không tính tổng số lần gọi và tác dụng phụ.

### 8.6. Tôn trọng hướng dẫn từ server

Một số giao thức hoặc API trả thời điểm thử lại, ví dụ Retry-After hoặc metadata tương đương. Client nên tuân theo giới hạn đó, đồng thời vẫn áp dụng deadline và retry budget của mình.

Không nên retry sớm hơn chỉ vì client muốn nhanh hơn khi server đang yêu cầu giảm tải.

## 9. Circuit breaker và bảo vệ dịch vụ

### 9.1. Circuit breaker

**Circuit breaker** là cơ chế tạm ngừng gửi request đến một dependency đang lỗi liên tục, nhằm tránh làm quá tải thêm và cho dependency thời gian phục hồi.

Các trạng thái khái niệm:

~~~text
             lỗi vượt ngưỡng
       CLOSED ─────────────► OPEN
          ▲                   │
          │                   │ hết thời gian chờ
          │                   ▼
          └──── thành công ─ HALF-OPEN
                    │
             lỗi lại thì OPEN
~~~

- **Closed:** request được gửi bình thường; hệ thống theo dõi lỗi.
- **Open:** từ chối hoặc fail nhanh request đến dependency.
- **Half-open:** cho một số request thử để kiểm tra dependency đã phục hồi chưa.

### 9.2. Circuit breaker không thay thế retry

Retry xử lý một lần lỗi có thể tạm thời. Circuit breaker xử lý tình trạng dependency lỗi kéo dài. Hai cơ chế có thể phối hợp:

- Retry ít lần trong một request với backoff.
- Nếu tỷ lệ lỗi tổng thể vượt ngưỡng, circuit breaker mở.
- Khi dependency phục hồi, half-open cho phép thử giới hạn.

### 9.3. Fallback cần đúng ngữ nghĩa

Khi circuit mở, hệ thống có thể dùng cache, dữ liệu mặc định hoặc trả lỗi có kiểm soát. Fallback chỉ hợp lệ nếu nghiệp vụ chấp nhận dữ liệu cũ hoặc kết quả thay thế. Không nên biến lỗi thành thành công giả.

## 10. Reconnect không tự khôi phục request đang bay

### 10.1. Kết nối mới là một phiên vận chuyển mới

Khi socket hoặc kết nối ứng dụng bị mất, việc tạo kết nối mới chỉ khôi phục khả năng trao đổi dữ liệu. Nó không tự khôi phục:

- Request đang bay ở kết nối cũ.
- Trạng thái transaction của server.
- Callback hoặc future phía client.
- Thứ tự xử lý nghiệp vụ.
- Dữ liệu đã gửi nhưng chưa nhận được xác nhận.

Ứng dụng cần biết thao tác nào có thể gửi lại, thao tác nào cần tra cứu và thao tác nào phải đánh dấu unknown outcome.

### 10.2. Reconnect state machine

~~~text
CONNECTED
    │ mất kết nối
    ▼
DISCONNECTED
    │ backoff / reconnect
    ▼
CONNECTING
   /       \
thành công  thất bại
  │           │
  ▼           └──► DISCONNECTED
CONNECTED
  │
  ├─ xác thực lại nếu cần
  ├─ khôi phục subscription/cursor
  ├─ tra cứu request chưa rõ trạng thái
  └─ tiếp tục nhận/gửi công việc
~~~

Đây là state machine khái niệm. Một giao thức có thể cần handshake, refresh credential, resubscribe, đồng bộ sequence number hoặc xác nhận trạng thái trước khi tiếp tục.

### 10.3. Khôi phục subscription và stream

Với subscription hoặc stream sự kiện, client có thể cần gửi lại cursor hoặc sequence number cuối đã xử lý. Server có thể replay sự kiện từ điểm đó; vì vậy client cần deduplicate sự kiện đã nhận trước khi mất kết nối.

Nếu cursor chỉ ghi sau khi side effect đã hoàn tất, cần phối hợp lưu cursor và side effect để tránh mất hoặc xử lý trùng khi crash.

### 10.4. Không replay mù quáng

Một số request là lệnh một lần, một số là truy vấn có thể lặp, một số là stream command có trạng thái. Reconnect không nên tự động replay mọi payload còn trong buffer nếu chưa biết hợp đồng của giao thức.

## 11. Thứ tự request và phản hồi

### 11.1. Thứ tự gửi không luôn là thứ tự hoàn tất

Ngay cả khi byte được gửi theo thứ tự trên một kết nối, server có thể xử lý các request đồng thời và hoàn tất không theo thứ tự. Nếu dùng nhiều kết nối hoặc nhiều worker, sự khác biệt càng rõ.

~~~text
Client gửi:     A ──► B ──► C
Server xử lý:   A ──┐
                   ├── B hoàn tất trước
                   └── C hoàn tất sau

Response có thể đến theo thứ tự khác
nếu giao thức cho phép xử lý song song.
~~~

### 11.2. Correlation ID

Khi nhiều request đang bay đồng thời, response cần được ghép với request đúng. **Correlation ID** hoặc request ID giúp xác định phản hồi thuộc thao tác nào.

Correlation ID thường phục vụ truy vết và ghép request-response; nó không tự là idempotency key. Một thao tác retry có thể có attempt ID mới nhưng vẫn dùng cùng idempotency key.

### 11.3. Sequence number và version

Nếu thứ tự nghiệp vụ quan trọng, có thể dùng:

- Sequence number theo client hoặc partition.
- Version của tài nguyên.
- Compare-and-set hoặc conditional update.
- Một hàng đợi tuần tự theo entity.
- Reorder buffer ở bên nhận.

Các cơ chế này giúp phát hiện request cũ, trùng hoặc đến sai thứ tự. Chỉ dùng timestamp không phải lúc nào cũng đủ vì đồng hồ giữa máy có thể lệch.

### 11.4. Retry có thể làm đảo thứ tự

Request A được gửi trước nhưng timeout; request B được gửi sau và hoàn tất trước; A được retry rồi mới đến server. Nếu cả A và B cập nhật cùng một tài nguyên, trạng thái cuối có thể khác ý định ban đầu.

Khi cần thứ tự, phải gắn version/sequence hoặc tuần tự hóa theo khóa nghiệp vụ. Không dựa vào thứ tự retry để bảo đảm thứ tự thực hiện.

## 12. Request/response một phần và framing

### 12.1. Một request có thể chỉ được gửi một phần

Với stream protocol, client có thể gửi một phần header hoặc body rồi mất kết nối. Server có thể chưa xử lý, đã nhận một phần và đóng request, hoặc đã nhận đủ dữ liệu nhưng client không biết điều đó.

Client cần phân biệt số byte đã được local API chấp nhận với số byte server xác nhận ở tầng ứng dụng.

### 12.2. Một response có thể chỉ nhận được một phần

Nếu client nhận được một phần response rồi kết nối bị ngắt, không được tự coi phần dữ liệu đó là một kết quả hoàn chỉnh. Cần framing, length, checksum hoặc trạng thái kết thúc theo giao thức để biết response đã đầy đủ chưa.

### 12.3. Phục hồi sau partial response

Tùy giao thức:

- Có thể tiếp tục đọc trên cùng kết nối nếu kết nối vẫn hợp lệ.
- Có thể tải lại từ offset hoặc cursor đã xác nhận.
- Có thể gửi lại request idempotent.
- Có thể tra cứu trạng thái bằng operation ID.
- Có thể phải bỏ phần response dở và bắt đầu một lần đọc mới.

Không nối mù phần response mới vào phần cũ nếu không có sequence/framing bảo đảm chúng thuộc cùng một thông điệp.

## 13. Giao dịch và tác dụng phụ không thể đảo ngược

### 13.1. Commit có thể thành công dù client không nhận ACK

Giả sử server commit transaction rồi mới gửi response. Nếu response mất, client không biết commit đã xảy ra. Retry có thể tạo giao dịch thứ hai nếu server không nhận diện thao tác trùng.

### 13.2. Query trạng thái bằng operation ID

Một cách giải quyết là server cấp hoặc nhận operation ID ổn định. Client có thể tra cứu:

- Chưa được nhận.
- Đang xử lý.
- Đã hoàn tất.
- Đã thất bại.
- Không tìm thấy trong phạm vi retention.

Trạng thái “không tìm thấy” chỉ có ý nghĩa nếu server bảo đảm việc đăng ký request và lưu trạng thái được thực hiện đúng. Nếu record đã hết hạn, “không tìm thấy” không chứng minh thao tác chưa từng xảy ra.

### 13.3. Không thể suy ra từ một timeout đơn lẻ

Một timeout không phải bằng chứng transaction rollback. Chỉ hệ thống sở hữu transaction hoặc một giao thức đối soát đáng tin cậy mới có thể xác nhận kết quả cuối.

Nếu nghiệp vụ không thể lặp an toàn và không có API tra cứu, cần giữ trạng thái unknown outcome và chuyển sang quy trình đối soát thay vì gửi lại tự động.

### 13.4. Tác dụng phụ ngoài transaction

Database transaction có thể commit một bản ghi nhưng việc gửi email, gọi dịch vụ khác hoặc điều khiển thiết bị nằm ngoài transaction đó. Commit DB không chứng minh mọi side effect đã hoàn tất.

Cần mô hình hóa từng side effect và trạng thái của nó, không gom tất cả vào một cờ “thành công” nếu chúng có ranh giới commit khác nhau.

## 14. Outbox và inbox để phối hợp giao dịch với message

### 14.1. Transactional outbox

Nếu một transaction vừa cập nhật database vừa cần phát message, việc commit DB và gửi message qua mạng là hai thao tác riêng. Crash giữa hai bước có thể làm dữ liệu đã commit nhưng message không được gửi, hoặc message đã gửi nhưng trạng thái gửi chưa được ghi nhận.

**Transactional outbox** giải quyết bằng cách ghi thay đổi nghiệp vụ và một bản ghi outbox trong cùng transaction DB:

~~~text
Database transaction:
  cập nhật trạng thái nghiệp vụ
  thêm outbox message
  COMMIT
        │
        ▼
Outbox dispatcher đọc message chưa gửi
        │
        ▼
Gửi đến broker/service
        │
        ▼
Đánh dấu đã gửi theo giao thức
~~~

Dispatcher có thể gửi trùng nếu crash sau khi gửi nhưng trước khi đánh dấu đã gửi. Vì vậy bên nhận vẫn cần deduplication hoặc xử lý idempotent.

### 14.2. Inbox/deduplication ở consumer

Consumer có thể ghi message ID vào inbox/dedup table cùng transaction với side effect nghiệp vụ:

~~~text
Consumer nhận message M
        │
        ▼
Transaction:
  kiểm tra M đã xử lý?
     ├─ có: không lặp side effect
     └─ chưa:
          áp dụng side effect
          ghi M vào inbox
  COMMIT
~~~

Nếu side effect và inbox record cùng nằm trong một transaction, consumer có thể chống xử lý trùng trong phạm vi đó. Nếu side effect nằm ở hệ thống bên ngoài, cần idempotency key hoặc giao thức phối hợp riêng.

### 14.3. Outbox/inbox không tạo exactly-once toàn cục

Các mẫu này giúp xây dựng giao nhận đáng tin cậy và exactly-once effect trong một ranh giới dữ liệu được kiểm soát. Chúng không tự làm mọi hệ thống bên ngoài trở thành một transaction duy nhất.

Cần nêu rõ:

- Transaction bao phủ những bảng hoặc tài nguyên nào?
- Message ID tồn tại bao lâu?
- Consumer có thể xử lý song song không?
- Side effect bên ngoài có idempotent không?
- Replay và retention được quản lý thế nào?

## 15. Heartbeat, health check và phát hiện kết nối chết

### 15.1. Kết nối im lặng không nhất thiết đã chết

Một kết nối không có dữ liệu trong một khoảng thời gian có thể là bình thường. Mạng có thể tạm ngừng truyền, peer có thể đang xử lý lâu hoặc ứng dụng không có dữ liệu cần gửi.

### 15.2. Heartbeat

**Heartbeat** là thông điệp định kỳ dùng để kiểm tra peer hoặc duy trì trạng thái kết nối. Nếu không nhận heartbeat response trong giới hạn, client có thể đánh dấu kết nối không khỏe và bắt đầu reconnect.

Heartbeat chỉ chứng minh peer hoặc thành phần trung gian phản hồi heartbeat theo hợp đồng. Nó không chứng minh một request nghiệp vụ cụ thể đã được xử lý.

### 15.3. Health check và application readiness

Health check có thể kiểm tra tiến trình còn sống, dịch vụ có nhận request hoặc dependency có hoạt động. Các mức này khác nhau:

- Liveness: tiến trình còn chạy.
- Readiness: dịch vụ sẵn sàng nhận công việc.
- Dependency health: thành phần phụ thuộc có phản hồi.
- Operation status: một thao tác cụ thể đã hoàn tất chưa.

Không dùng health check chung để thay thế tra cứu trạng thái của một request cụ thể.

## 16. Timeout, deadline và cancellation

### 16.1. Timeout của một lần thử

Timeout của một lần thử giới hạn thời gian client chờ một request cụ thể. Nếu timeout, kết quả có thể là unknown outcome nếu request đã được gửi.

### 16.2. Deadline tổng thể

Một thao tác logic có thể có deadline tổng thể bao gồm:

- Thời gian thiết lập kết nối.
- Thời gian gửi request.
- Thời gian server xử lý.
- Các lần retry và backoff.
- Thời gian nhận và xử lý response.

Không nên đặt timeout riêng cho mỗi lần thử mà không có deadline tổng thể; retry có thể kéo dài vô hạn hoặc vượt quá thời gian nghiệp vụ cho phép.

### 16.3. Cancellation phía client không tự hủy phía server

Client có thể ngừng chờ hoặc đóng socket, nhưng server có thể vẫn tiếp tục xử lý. Muốn hủy nghiệp vụ cần một giao thức cancellation riêng, thường dựa trên operation ID và trạng thái hủy được server xác nhận.

Ngay cả khi server nhận cancellation, thao tác có thể đã commit trước khi yêu cầu hủy đến. Vì vậy cần định nghĩa điểm hủy có hiệu lực và kết quả trả về khi hủy đến quá muộn.

## 17. Quan sát và chẩn đoán retry

### 17.1. Phân biệt operation ID và attempt ID

Một thao tác logic có thể có nhiều lần thử:

- **Operation ID:** định danh ổn định cho ý định nghiệp vụ.
- **Idempotency key:** định danh dùng để server khử trùng thao tác logic.
- **Attempt ID:** định danh riêng cho từng lần gửi.
- **Correlation/trace ID:** nối log và span qua các thành phần.

Các ID này có thể trùng vai trò trong một thiết kế đơn giản, nhưng không nên mặc định chúng là một.

### 17.2. Những chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Request timeout rate | Tỷ lệ request hết thời gian chờ |
| Connection failure/reset rate | Lỗi thiết lập hoặc duy trì kết nối |
| Retry attempts per operation | Số lần thử trung bình và phân vị cao |
| Retry success rate | Tỷ lệ retry cuối cùng thành công |
| Duplicate suppression count | Số request trùng được nhận diện |
| Unknown outcome count | Số thao tác cần tra cứu/đối soát |
| Idempotency conflict count | Key bị dùng với payload không khớp |
| Circuit breaker state/time | Thời gian dependency ở trạng thái open/half-open |
| Pending operation age | Tuổi của thao tác đang chờ |
| Late response count | Response đến sau timeout/cancel |

### 17.3. Log cần đủ ngữ cảnh

Log nên ghi operation ID, attempt ID, endpoint/service, thời gian chờ, loại lỗi, quyết định retry, backoff và trạng thái idempotency. Tránh ghi secret hoặc toàn bộ payload nhạy cảm.

Nếu chỉ ghi “request failed”, khó phân biệt request chưa được gửi, request timeout sau khi gửi hay server đã commit nhưng response bị mất.

## 18. Ví dụ tổng hợp: tạo một đơn hàng qua mạng

Giả sử client gửi yêu cầu tạo đơn hàng. Đây là thao tác có tác dụng phụ và không thể gửi lại như một request mới mỗi khi timeout.

### 18.1. Thiết kế request

Client tạo một operation ID/idempotency key cho ý định tạo đơn. Mọi lần retry của cùng ý định dùng lại key và payload nghiệp vụ tương ứng.

~~~text
CreateOrder:
  idempotency_key = K-789
  customer = C-42
  items = [...]
~~~

### 18.2. Xử lý ở server

Server thực hiện transaction:

1. Claim idempotency key bằng unique constraint.
2. Kiểm tra request fingerprint.
3. Nếu đã hoàn tất, trả lại kết quả cũ.
4. Nếu key mới, tạo đơn hàng và lưu kết quả theo cùng transaction nếu có thể.
5. Commit.
6. Trả response chứa order ID và trạng thái.

### 18.3. Nếu response bị mất?

Client không tạo key mới. Nó có thể gửi lại cùng request với key K-789 hoặc gọi endpoint tra cứu trạng thái. Server nhận ra key đã hoàn tất và trả lại cùng order ID thay vì tạo đơn thứ hai.

### 18.4. Nếu server đang xử lý khi retry đến?

Server cần xử lý trạng thái in-progress. Có thể chờ kết quả, trả trạng thái đang xử lý kèm operation ID hoặc yêu cầu client poll. Không được để hai worker cùng xử lý key mới chỉ vì cả hai kiểm tra trước khi insert.

### 18.5. Nếu gửi thông báo sau khi tạo đơn?

Tạo đơn và gửi thông báo là hai side effect khác nhau. Có thể ghi outbox event trong transaction tạo đơn, rồi dispatcher gửi thông báo. Consumer cần dedup nếu broker giao lại message.

Ví dụ này cho thấy retry an toàn là kết quả của giao thức ở cả client và server, không phải chỉ là một vòng lặp gửi lại.

## 19. Quy trình quyết định có retry hay không

Khi một request mất kết nối hoặc timeout, có thể làm theo thứ tự:

1. **Xác định thao tác logic.** Đây là query, cập nhật trạng thái, tạo mới hay side effect không thể đảo ngược?
2. **Xác định mức đã gửi.** Request chưa được gửi, gửi một phần, đã gửi đủ hay không thể biết?
3. **Phân loại kết quả.** Thành công rõ ràng, thất bại rõ ràng hay unknown outcome?
4. **Kiểm tra idempotency.** Cùng thao tác gửi lại có tạo thêm tác dụng phụ không?
5. **Kiểm tra khả năng dedup/tra cứu.** Có idempotency key, operation ID hoặc API status không?
6. **Phân loại lỗi.** Lỗi tạm thời, lỗi vĩnh viễn, rate limit hay conflict?
7. **Kiểm tra deadline và retry budget.** Còn thời gian và ngân sách không?
8. **Áp dụng backoff và jitter.** Tránh retry đồng bộ và retry storm.
9. **Giữ nguyên operation identity.** Dùng cùng idempotency key qua các lần thử.
10. **Ghi nhận kết quả cuối.** Thành công, thất bại, cancelled hay unknown outcome cần đối soát.

Nếu thao tác không idempotent, kết quả chưa rõ và không có cách tra cứu, không nên tự động gửi lại như thể chắc chắn lần trước chưa xảy ra.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Hướng xử lý |
|---|---|---|
| Coi timeout là thất bại chắc chắn | Gửi lại và tạo side effect trùng | Dùng unknown outcome và tra cứu |
| Coi send thành công là server đã xử lý | Báo thành công quá sớm | Phân biệt local send, transport ACK và application ACK |
| Retry tạo key mới mỗi lần | Server không nhận ra request trùng | Giữ cùng idempotency key cho cùng operation |
| Chỉ kiểm tra key rồi mới insert không nguyên tử | Hai request đồng thời cùng thực hiện | Unique constraint/transaction/atomic claim |
| Xóa dedup record quá sớm | Retry đến muộn tạo side effect lần nữa | Retention theo retry/replay horizon |
| Retry mọi lỗi | Tăng tải và lặp lỗi vĩnh viễn | Phân loại lỗi và retry có điều kiện |
| Retry không backoff/jitter | Retry storm và tải đồng bộ | Exponential backoff, jitter, budget |
| Nhiều tầng cùng retry độc lập | Số lần gọi bị nhân lên | Một tầng sở hữu policy và deadline tổng |
| Reconnect rồi replay mọi request | Lặp thao tác hoặc đảo thứ tự | Khôi phục theo operation ID và hợp đồng |
| Dùng heartbeat làm bằng chứng nghiệp vụ | Nhầm peer còn sống với request đã commit | Tra cứu trạng thái operation |
| Không có correlation ID | Khó ghép response và log | Dùng operation/attempt/correlation IDs |
| Bỏ qua partial response | Xử lý dữ liệu chưa hoàn chỉnh | Framing, length và checksum |
| Client cancel rồi cho rằng server đã dừng | Side effect vẫn có thể hoàn tất | Giao thức cancellation và status query |
| Tuyên bố exactly-once toàn hệ thống | Bảo đảm vượt ngoài transaction thực tế | Nêu rõ phạm vi exactly-once effect |

## 21. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao timeout không chứng minh server chưa xử lý request?

**Trả lời:** Server có thể đã nhận và hoàn tất tác dụng phụ, nhưng response bị mất hoặc đến sau thời hạn client chờ.

**Câu 2.** TCP ACK xác nhận điều gì?

**Trả lời:** Nó xác nhận byte ở tầng TCP đã được peer nhận theo giao thức; không chứng minh ứng dụng đã đọc, xử lý hoặc commit nghiệp vụ.

**Câu 3.** Retry và TCP retransmission khác nhau thế nào?

**Trả lời:** TCP retransmission gửi lại segment để duy trì luồng byte của kết nối; application retry gửi lại request logic, có thể tạo tác dụng phụ mới.

**Câu 4.** At-most-once và at-least-once khác nhau thế nào?

**Trả lời:** At-most-once tránh giao/thực hiện lặp nhưng có thể mất thao tác; at-least-once tiếp tục giao nhưng có thể tạo bản trùng.

**Câu 5.** Exactly-once effect thường cần những gì?

**Trả lời:** Định danh thao tác ổn định, deduplication state và phối hợp nguyên tử giữa việc ghi nhận request với side effect trong một ranh giới được xác định.

**Câu 6.** Idempotency key có được tạo mới cho mỗi lần retry không?

**Trả lời:** Không. Các lần thử của cùng một thao tác logic phải dùng lại cùng key để server nhận diện request trùng.

**Câu 7.** Vì sao server cần unique constraint hoặc atomic claim cho idempotency key?

**Trả lời:** Để hai request trùng đến đồng thời không cùng thấy key chưa tồn tại rồi cùng thực hiện side effect.

**Câu 8.** Exponential backoff và jitter giúp gì?

**Trả lời:** Backoff tăng khoảng chờ khi lỗi lặp; jitter phân tán thời điểm retry để tránh nhiều client gửi lại cùng lúc.

**Câu 9.** Reconnect có tự khôi phục request đang bay không?

**Trả lời:** Không. Kết nối mới chỉ khôi phục kênh vận chuyển; ứng dụng phải tra cứu, retry hoặc khôi phục trạng thái request theo giao thức.

**Câu 10.** Heartbeat thành công có chứng minh một thao tác nghiệp vụ đã commit không?

**Trả lời:** Không. Heartbeat chỉ xác nhận peer phản hồi heartbeat theo hợp đồng, không xác nhận trạng thái của request cụ thể.

**Câu 11.** Vì sao outbox dispatcher vẫn có thể gửi message trùng?

**Trả lời:** Dispatcher có thể gửi thành công rồi crash trước khi đánh dấu message đã gửi. Khi chạy lại, nó gửi lại; consumer cần dedup hoặc xử lý idempotent.

**Câu 12.** Khi nào nên giữ trạng thái unknown outcome thay vì retry tự động?

**Trả lời:** Khi request có thể đã tạo side effect, thao tác không idempotent và không có cơ chế dedup hoặc tra cứu đáng tin cậy.

## 22. Tóm lược tư duy

Mất kết nối chỉ cho biết hai đầu không còn trao đổi được như mong đợi. Nó không cho biết chắc chắn request đã đến đâu hoặc tác dụng phụ đã xảy ra chưa. Local send thành công, TCP ACK, application ACK và commit confirmation là những mức xác nhận khác nhau; mỗi mức chỉ chứng minh điều được hợp đồng của nó quy định.

Retry có thể tăng khả năng hoàn thành nhưng cũng tạo request trùng. Muốn retry an toàn, cần phân loại lỗi, nhận diện unknown outcome, giữ operation identity ổn định, dùng idempotency key và deduplication, áp dụng backoff/jitter/retry budget, đồng thời tránh retry storm. Reconnect không tự phục hồi request đang bay và heartbeat không thay thế việc tra cứu trạng thái nghiệp vụ.

Với các side effect cần độ tin cậy cao, hãy phối hợp transaction, outbox/inbox, operation status và cơ chế đối soát trong phạm vi bảo đảm được xác định. Khi không thể biết đầu bên kia đã xử lý hay chưa, biểu diễn đúng trạng thái không chắc chắn an toàn hơn việc tự suy đoán. Đây là nền tảng để xử lý mất kết nối, gửi lại và giới hạn suy luận trong runtime của chương trình và phần mềm nói chung.
