# Liệt kê điểm có thể thất bại trong một luồng xử lý

Một luồng xử lý hiếm khi chỉ gồm một thao tác đơn giản. Một request có thể đi qua bước tiếp nhận, xác thực, kiểm tra quy tắc nghiệp vụ, đọc dữ liệu, gọi dịch vụ khác, ghi database, phát message và trả kết quả. Mỗi bước có thể thất bại theo cách khác nhau; một bước có thể thành công trong khi bước kế tiếp thất bại, khiến hệ thống ở trạng thái một phần hoặc không rõ kết quả.

Thiết kế test tốt bắt đầu bằng việc **liệt kê các điểm có thể thất bại (failure points)** trong luồng. Failure point là một bước, ranh giới hoặc điều kiện mà tại đó thao tác có thể không tiếp tục theo đường thành công dự kiến. Khi nhận diện được các điểm này, nhóm có thể xác định dữ liệu cần chuẩn bị, lỗi cần mô phỏng, trạng thái cần kiểm tra và cách hệ thống phải phản hồi hoặc phục hồi.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn cách phân rã luồng, nhận diện failure point theo từng giai đoạn, phân loại nguyên nhân và hậu quả, ưu tiên theo rủi ro, rồi chuyển danh mục thành test case có thể tái lập.

## 1. Failure point là gì?

Failure point là vị trí trong luồng mà một thao tác có thể không hoàn thành, hoàn thành sai hoặc để lại trạng thái không phù hợp với hợp đồng. Nó có thể là:

- Một bước xử lý nội bộ, như kiểm tra điều kiện hoặc tính toán.
- Một ranh giới giữa hai thành phần, như gọi HTTP service hoặc publish message.
- Một thao tác lưu trữ, như commit transaction hoặc ghi file.
- Một điểm chuyển trạng thái, như từ PENDING sang CONFIRMED.
- Một điều kiện vận hành, như timeout, hết tài nguyên hoặc worker bị dừng.
- Một khoảng thời gian giữa hai side effect, nơi một phần đã commit nhưng phần còn lại chưa thực hiện.

Failure point không đồng nghĩa với exception. Một quy tắc nghiệp vụ bị từ chối có thể là kết quả hợp lệ, dù luồng không đi tiếp. Ngược lại, một thao tác có thể không ném exception nhưng vẫn thất bại về nghiệp vụ, ví dụ API trả thành công nhưng ghi sai dữ liệu.

### 1.1. Phân biệt failure, error và exception

Các thuật ngữ có thể được dùng khác nhau giữa dự án. Nên thống nhất cách gọi trong test plan:

| Thuật ngữ | Ý nghĩa trong bài này | Ví dụ |
|---|---|---|
| Failure point | Bước hoặc ranh giới có thể không đạt kết quả dự kiến | Commit database, gọi payment provider |
| Error condition | Điều kiện khiến thao tác không thể hoặc không được tiếp tục | Thiếu quyền, vượt hạn mức |
| Exception | Cơ chế kỹ thuật biểu diễn một tình huống bất thường trong runtime | ConnectionException, ParseException |
| Business rejection | Hệ thống từ chối theo quy tắc nghiệp vụ | Không đủ tồn kho, coupon hết hạn |
| Partial failure | Một phần thao tác đã thành công, phần khác thất bại | Đã lưu đơn nhưng chưa phát event |
| Unknown outcome | Không biết dependency đã thực hiện thao tác hay chưa | Request thanh toán timeout sau khi gửi |

Không phải mọi business rejection đều là lỗi hệ thống. Ví dụ khách hàng không đủ điều kiện nhận ưu đãi là kết quả nghiệp vụ có thể dự đoán. Test vẫn cần xác minh đúng status, error code và không tạo side effect.

## 2. Bắt đầu từ luồng xử lý thực tế

Trước khi liệt kê failure point, cần xác định luồng đang được kiểm thử bắt đầu và kết thúc ở đâu. Một luồng có thể được mô tả bằng use case, API sequence, activity diagram, state machine hoặc danh sách bước.

Ghi lại:

- Trigger khởi động luồng: request, event, lịch chạy hoặc thao tác người dùng.
- Actor và quyền của actor.
- Đầu vào, dữ liệu tham chiếu và trạng thái ban đầu.
- Các bước xử lý theo thứ tự.
- Các quyết định và nhánh điều kiện.
- Thành phần hoặc dependency được gọi.
- Dữ liệu được tạo, đọc, cập nhật hoặc xóa.
- Side effect như thu tiền, gửi email, phát event hoặc tạo file.
- Kết quả thành công và trạng thái cuối.
- Điều kiện kết thúc, timeout hoặc hủy.

Không chỉ mô tả đường happy path. Cần ghi cả nhánh từ chối, nhánh retry, nhánh phục hồi và điểm mà hệ thống có thể dừng giữa chừng.

### 2.1. Ví dụ luồng tạo đơn hàng

Một luồng đơn hàng có thể gồm:

1. Client gửi yêu cầu tạo đơn.
2. API xác thực danh tính và quyền.
3. Hệ thống kiểm tra schema và dữ liệu đầu vào.
4. Pricing service tính giá và ưu đãi.
5. Inventory service kiểm tra hoặc giữ tồn kho.
6. Payment provider xử lý thanh toán.
7. Order service ghi đơn và trạng thái thanh toán.
8. Hệ thống phát OrderCreated hoặc OrderPaid.
9. Notification service gửi thông báo.
10. API trả kết quả hoặc job ID cho client.

Mỗi bước có nhiều failure point. Ví dụ, request có thể bị từ chối ở bước 2; dữ liệu không hợp lệ ở bước 3; inventory timeout ở bước 5; payment provider có thể timeout với outcome chưa rõ ở bước 6; database commit có thể thất bại ở bước 7; message publish có thể lỗi ở bước 8; notification có thể lỗi ở bước 9.

### 2.2. Sơ đồ luồng và ranh giới

~~~mermaid
flowchart TD
    A[Nhận request] --> B[Xác thực và phân quyền]
    B --> C[Validate đầu vào]
    C --> D[Kiểm tra quy tắc nghiệp vụ]
    D --> E[Gọi dependency]
    E --> F[Ghi dữ liệu / commit]
    F --> G[Phát event / side effect]
    G --> H[Trả response]
    B --> X[Từ chối]
    C --> X
    D --> X
    E --> R[Retry / fallback / fail]
    F --> R
    G --> R
    R --> Z[Kết quả lỗi hoặc phục hồi]
~~~

Mỗi mũi tên cũng có thể là failure point: dữ liệu không được chuyển tiếp, response bị mất, event bị gửi trùng hoặc trạng thái chưa được cập nhật.

## 3. Phân rã luồng thành các failure point

Một cách thực tế là xem mỗi bước theo ba góc độ:

1. **Bản thân thao tác:** logic, dữ liệu và điều kiện có thể sai hoặc bị từ chối.
2. **Ranh giới:** dữ liệu hoặc quyền điều khiển đi qua component, process, network hay storage.
3. **Sau thao tác:** trạng thái được commit chưa, side effect đã xảy ra chưa, kết quả có được quan sát không.

Với mỗi bước, đặt câu hỏi:

- Đầu vào có thể thiếu, sai kiểu, vượt giới hạn hoặc không nhất quán không?
- Actor có thể không đủ quyền hoặc trạng thái không cho phép không?
- Dữ liệu tham chiếu có thể không tồn tại, đã thay đổi hoặc bị xóa không?
- Dependency có thể chậm, không khả dụng, trả lỗi hoặc trả dữ liệu sai không?
- Thao tác có thể bị gọi nhiều lần hoặc chạy đồng thời không?
- Có thể thất bại sau khi một phần dữ liệu đã được ghi không?
- Kết quả có thể thành công ở dependency nhưng response bị mất không?
- Có thể xảy ra timeout, cancellation, process restart hoặc resource exhaustion không?
- Hệ thống phát hiện và ghi nhận lỗi bằng cách nào?
- Sau lỗi, trạng thái nào phải được giữ hoặc khôi phục?

Không cần giả định mọi câu hỏi đều có câu trả lời “có”. Mục tiêu là đánh giá từng điểm dựa trên kiến trúc, hợp đồng và yêu cầu.

## 4. Danh mục failure point theo giai đoạn

### 4.1. Tiếp nhận request hoặc event

Các failure point thường gặp:

- Request không tới server do lỗi DNS, TLS, kết nối hoặc gateway.
- Payload bị cắt, sai encoding hoặc sai content type.
- Header bắt buộc bị thiếu.
- Request vượt giới hạn kích thước.
- Request bị gửi lặp do client retry.
- Queue không nhận được message hoặc producer không nhận được acknowledgement.
- Hệ thống nhận request nhưng không lưu được thông tin tiếp nhận.
- Client timeout nhưng server đã tiếp nhận request.

Test cần phân biệt “chưa tiếp nhận” với “đã tiếp nhận nhưng response bị mất”. Nếu không phân biệt, retry có thể tạo thao tác trùng.

### 4.2. Xác thực và phân quyền

Các failure point:

- Token thiếu, sai chữ ký, hết hạn hoặc không đúng audience.
- Credential của service-to-service không hợp lệ.
- Actor đã xác thực nhưng thiếu quyền trên resource cụ thể.
- Quyền bị thu hồi trong lúc luồng đang chạy.
- Tenant hoặc owner trong request không khớp danh tính.
- Policy service không khả dụng.
- Cache quyền chứa dữ liệu cũ.

Expected result cần xác minh không chỉ status 401/403 mà còn việc luồng dừng đúng lúc, không đọc hoặc thay đổi dữ liệu ngoài quyền, không phát side effect.

### 4.3. Validation và quy tắc nghiệp vụ

Các failure point:

- Thiếu trường bắt buộc hoặc sai kiểu dữ liệu.
- Giá trị nằm ngoài miền hợp lệ.
- Quan hệ giữa các trường không hợp lệ.
- Trạng thái hiện tại không cho phép thao tác.
- Không đủ số dư, tồn kho, hạn mức hoặc quota.
- Dữ liệu tham chiếu đã hết hạn hoặc không còn hiệu lực.
- Quy tắc phụ thuộc thời gian bị vi phạm.
- Hai điều kiện riêng lẻ hợp lệ nhưng tổ hợp không hợp lệ.

Nên phân biệt validation lỗi ở cấu trúc/schema với business rejection. Chúng có thể dùng status hoặc error code khác nhau và có cách hiển thị khác nhau cho client.

### 4.4. Đọc dữ liệu và truy vấn

Các failure point:

- Bản ghi không tồn tại.
- Bản ghi bị xóa giữa bước kiểm tra và bước sử dụng.
- Database hoặc read replica không khả dụng.
- Query timeout hoặc deadlock.
- Dữ liệu trả về cũ do replica lag.
- Schema hoặc index không tương thích với phiên bản ứng dụng.
- Query trả dữ liệu thiếu, trùng hoặc không theo thứ tự mong đợi.
- Kết quả vượt kích thước hoặc giới hạn bộ nhớ.

Test cần xác định nguồn dữ liệu chuẩn, consistency guarantee và cách phân biệt not found với dependency unavailable.

### 4.5. Tính toán và xử lý nội bộ

Các failure point:

- Tràn số, chia cho 0 hoặc sai độ chính xác.
- Làm tròn tiền tệ không đúng.
- Null hoặc giá trị không mong đợi đi vào phép tính.
- Dữ liệu có đơn vị hoặc timezone khác nhau.
- Bộ nhớ, CPU hoặc stack không đủ.
- Lỗi parse, serialize hoặc deserialize.
- Thuật toán không kết thúc trong giới hạn thời gian.
- Một nhánh xử lý không có kết quả mặc định hợp lệ.

Những lỗi này có thể xảy ra mà không cần dependency ngoài. Unit test với dữ liệu biên, property-based test và assertion về invariant thường phù hợp.

### 4.6. Gọi dependency hoặc dịch vụ ngoài

Các failure point:

- DNS, TLS, kết nối hoặc handshake thất bại.
- Dependency trả 4xx/5xx hoặc payload không đúng contract.
- Timeout trước khi dependency thực hiện.
- Timeout sau khi dependency đã thực hiện nhưng response bị mất.
- Rate limit hoặc quota bị vượt.
- Credential hết hạn hoặc thiếu scope.
- Phiên bản API thay đổi.
- Circuit breaker đang mở.
- Dependency trả kết quả không nhất quán hoặc chậm hơn SLA.

Một timeout không luôn có nghĩa thao tác chưa xảy ra. Với payment, booking hoặc provisioning, cần phân biệt lỗi trước khi thực hiện với unknown outcome sau khi gửi request.

### 4.7. Ghi dữ liệu và commit

Các failure point:

- Constraint violation.
- Transaction deadlock hoặc serialization failure.
- Disk/storage unavailable.
- Connection bị mất trước hoặc trong commit.
- Commit thành công nhưng response xác nhận commit bị mất.
- Một phần dữ liệu được ghi ngoài transaction.
- Migration/schema không tương thích.
- Ghi đè dữ liệu do version cũ hoặc lost update.
- Unique key conflict khi request trùng.

Test cần kiểm tra trạng thái cuối, tính atomicity, version, ledger và side effect; không chỉ kiểm tra exception được ném ra.

### 4.8. Phát message hoặc thực hiện side effect

Các failure point:

- Publish thất bại sau khi database đã commit.
- Message được publish nhưng producer không nhận acknowledgement.
- Consumer nhận message nhưng crash trước khi ack.
- Message được giao lại hoặc giao sai thứ tự.
- Notification/email gửi thất bại.
- File được tạo nhưng metadata chưa được lưu.
- Side effect được thực hiện hai lần khi retry.
- External provider thành công nhưng cập nhật trạng thái nội bộ thất bại.

Các tình huống này thường tạo partial failure. Test phải xác minh outbox, retry, deduplication hoặc compensation theo thiết kế thực tế.

### 4.9. Trả response và kết thúc luồng

Các failure point:

- Response serialization thất bại.
- Connection đóng sau khi server đã commit.
- Gateway timeout dù backend đã hoàn tất.
- Response chứa trạng thái hoặc ID không đúng.
- Job đã hoàn tất nhưng status endpoint vẫn hiển thị RUNNING quá thời hạn.
- Kết quả đã tạo nhưng client không có quyền tải.
- Client nhận response lỗi trong khi side effect đã thành công.

Đây là lý do cần kiểm tra cả response lẫn trạng thái bền vững. Response lỗi không tự chứng minh thao tác đã rollback.

## 5. Phân loại failure theo nguyên nhân

Phân loại giúp chọn cách tạo lỗi và expected result. Một failure point có thể thuộc nhiều nhóm, ví dụ timeout do network xảy ra sau khi payment provider đã commit.

| Nhóm failure | Ví dụ | Câu hỏi kiểm thử |
|---|---|---|
| Input / data | Thiếu trường, sai kiểu, dữ liệu hỏng | Có từ chối đúng và không tạo side effect không? |
| Business rule | Không đủ tồn kho, trạng thái không hợp lệ | Có trả đúng business error và giữ invariant không? |
| Authentication / authorization | Token hết hạn, thiếu quyền | Có chặn đúng boundary và không rò rỉ dữ liệu không? |
| Dependency / network | Timeout, connection reset, 5xx | Có phân loại retryable và unknown outcome không? |
| Persistence | Constraint, deadlock, commit failure | Có rollback hoặc phục hồi nhất quán không? |
| Concurrency | Race, lost update, version conflict | Invariant có được giữ dưới interleaving không? |
| Resource | Hết memory, disk, quota, thread | Có giới hạn, từ chối hoặc phục hồi có kiểm soát không? |
| Time / async | Deadline, lease expiry, worker restart | Trạng thái có tiến triển hoặc kết thúc rõ ràng không? |
| Serialization / protocol | Payload sai, schema mismatch | Có phát hiện contract mismatch và không xử lý dữ liệu sai không? |
| Partial side effect | DB commit nhưng publish lỗi | Có cơ chế retry, dedup hoặc compensation không? |
| Configuration / deployment | Secret sai, endpoint sai, migration thiếu | Có phát hiện sớm và báo lỗi có thể chẩn đoán không? |
| Observability | Log/trace thiếu hoặc sai correlation | Có thể xác định bước thất bại và tác động không? |

### 5.1. Transient và permanent failure

- **Transient failure:** có thể biến mất khi thử lại, ví dụ network tạm gián đoạn hoặc dependency quá tải ngắn hạn.
- **Permanent failure:** không tự hết khi retry cùng đầu vào, ví dụ dữ liệu sai, thiếu quyền hoặc resource không tồn tại.
- **Conditional failure:** chỉ xảy ra trong một trạng thái hoặc điều kiện, ví dụ version conflict hoặc hết hạn.
- **Unknown outcome:** không biết thao tác đã commit ở phía dependency hay chưa.

Không retry mọi lỗi. Retry permanent failure làm tăng tải và có thể lặp side effect. Với unknown outcome, cần truy vấn trạng thái hoặc dùng idempotency key trước khi thực hiện lại.

## 6. Failure point ở ranh giới giữa các thành phần

Ranh giới là nơi thường có nhiều giả định không được kiểm soát: định dạng dữ liệu, timeout, authentication, transaction và acknowledgement.

### 6.1. Database boundary

Kiểm tra:
- Connection pool hết kết nối.
- Query timeout.
- Constraint violation.
- Deadlock.
- Commit outcome không rõ.
- Replica lag.
- Migration không tương thích.
- Transaction rollback sau lỗi ở bước cuối.

### 6.2. HTTP/API boundary

Kiểm tra:
- Request/response schema mismatch.
- Authentication hoặc signature failure.
- Rate limit.
- Timeout và retry.
- 4xx/5xx mapping.
- Response body bị thiếu hoặc không parse được.
- API version thay đổi.

### 6.3. Message broker boundary

Kiểm tra:
- Publish không được xác nhận.
- Consumer crash trước ack.
- Duplicate delivery.
- Poison message.
- Ordering không như kỳ vọng.
- Retry queue hoặc dead-letter queue không hoạt động.
- Schema event không tương thích.

### 6.4. File/object storage boundary

Kiểm tra:
- Upload bị ngắt.
- Ghi file thành công nhưng metadata thất bại.
- Metadata được lưu nhưng file không tồn tại.
- File bị ghi đè do tên trùng.
- Quyền truy cập sai.
- Object hết hạn hoặc bị xóa trong lúc xử lý.
- Checksum không khớp.

Với mỗi boundary, xác định request đã được dependency tiếp nhận chưa và có thể truy vấn trạng thái hay không. Điều đó quyết định cách retry an toàn.

## 7. Partial failure và trạng thái một phần

Partial failure xảy ra khi một số bước đã thành công, một số bước khác thất bại. Đây là nhóm tình huống cần được liệt kê riêng, vì test happy path hoặc lỗi toàn phần không đủ để bao quát.

Ví dụ một luồng tạo đơn:

| Bước | Kết quả |
|---|---|
| Tạo order record | Thành công |
| Giữ tồn kho | Thành công |
| Gọi payment provider | Thành công |
| Cập nhật order thành PAID | Thất bại |
| Phát OrderPaid | Chưa thực hiện |

Sau lỗi, hệ thống có thể đang giữ tồn kho và đã thu tiền nhưng đơn chưa ghi nhận PAID. Test cần xác định cách reconciliation hoặc compensation được yêu cầu.

Các câu hỏi cần trả lời:
- Những bước nào đã commit?
- Có side effect nào không thể rollback?
- Có thể truy vấn trạng thái dependency không?
- Có transaction/outbox/saga nào điều phối không?
- Hành động bù trừ nào cần chạy?
- Retry có thể tiếp tục từ checkpoint nào?
- Trạng thái cuối nào phải hiển thị cho client?
- Có thể phát sinh duplicate khi phục hồi không?

Không giả định rollback database sẽ hoàn tác một email đã gửi hoặc khoản tiền đã được provider xử lý. Side effect ngoài transaction cần cơ chế riêng.

## 8. Mẫu danh mục failure point

Mỗi failure point nên có một bản ghi đủ thông tin để chuyển thành test. Có thể dùng bảng:

| Trường | Nội dung |
|---|---|
| Failure ID | Định danh duy nhất |
| Workflow / step | Luồng và bước xảy ra |
| Boundary | Component hoặc dependency liên quan |
| Trigger | Điều kiện làm failure xuất hiện |
| Failure class | Business, transient, permanent, resource, concurrency... |
| Preconditions | Trạng thái và dữ liệu trước khi lỗi xảy ra |
| Expected behavior | Hệ thống cần phản hồi hoặc chuyển trạng thái thế nào |
| Data integrity | Dữ liệu nào phải giữ, rollback hoặc bù trừ |
| Side effects | Tác động nào đã xảy ra hoặc không được xảy ra |
| Detection | Status, error code, log, metric, trace hoặc event |
| Recovery policy | Retry, reject, fallback, compensate hoặc manual action |
| Requirement ID | Yêu cầu hoặc quy tắc liên quan |
| Test ID | Test case xác minh failure point |
| Risk | Mức ưu tiên và lý do |

Ví dụ rút gọn:

| Failure ID | Step | Trigger | Expected behavior | Test ID |
|---|---|---|---|---|
| ORD-FP-01 | Validate input | Thiếu customerId | Trả lỗi validation; không tạo order | ORD-NEG-01 |
| ORD-FP-02 | Inventory call | Dependency timeout trước khi có kết quả | Đánh dấu chưa xác định/ retry theo policy; không xác nhận vượt tồn | ORD-DEP-02 |
| ORD-FP-03 | Payment | Response timeout sau khi provider có thể đã xử lý | Tra cứu hoặc retry cùng idempotency key; không thu tiền lần hai | ORD-PAY-03 |
| ORD-FP-04 | Persist order | Transaction commit thất bại | Không để lại order/payment state một phần ngoài contract | ORD-DB-04 |
| ORD-FP-05 | Publish event | DB đã commit nhưng publish thất bại | Outbox giữ event để phát lại; không mất sự kiện | ORD-MQ-05 |

## 9. Ví dụ phân tích hoàn chỉnh: checkout

Giả sử checkout gồm kiểm tra giỏ hàng, giữ tồn kho, thanh toán và xác nhận đơn. Mục tiêu nghiệp vụ:
- Không xác nhận đơn nếu thanh toán chưa được xác minh thành công.
- Không trừ tồn kho hai lần cho cùng một đơn.
- Một ý định thanh toán chỉ tạo một giao dịch.
- Đơn đã commit cần có event để các hệ thống downstream xử lý.
- Nếu payment outcome chưa rõ, không được tự kết luận thất bại hoặc gửi thanh toán mới không có idempotency.

### 9.1. Danh mục failure point

| ID | Bước | Failure point | Tác động tiềm ẩn | Hướng kiểm tra |
|---|---|---|---|---|
| CHK-01 | Nhận request | Payload lỗi hoặc thiếu field | Không xác định được đơn | Validation và không tạo dữ liệu |
| CHK-02 | Authorization | User không sở hữu cart | Truy cập hoặc mua bằng giỏ người khác | Từ chối trước side effect |
| CHK-03 | Pricing | Coupon hết hạn hoặc rule không hợp lệ | Tính sai tổng tiền | Business rejection và expected amount |
| CHK-04 | Inventory | Tồn kho thay đổi đồng thời | Oversell | Concurrency và invariant tồn kho |
| CHK-05 | Payment | Provider từ chối | Đơn không được đánh dấu paid | Mapping lỗi và giữ trạng thái |
| CHK-06 | Payment | Timeout với outcome chưa rõ | Có thể thu tiền nhưng client nghĩ thất bại | Query/replay theo idempotency |
| CHK-07 | Database | Commit thất bại | Trạng thái order/payment không nhất quán | Atomicity và reconciliation |
| CHK-08 | Event publish | Publish lỗi sau commit | Downstream không nhận OrderPaid | Outbox/retry |
| CHK-09 | Notification | Email provider lỗi | Đơn thành công nhưng không gửi thông báo | Retry độc lập, không rollback đơn |
| CHK-10 | Response | Connection mất sau commit | Client retry và tạo đơn trùng | Replay cùng idempotency key |

### 9.2. Thứ tự test có kiểm soát

Với CHK-06, có thể tạo kịch bản:
1. Gửi yêu cầu thanh toán với key P-100.
2. Provider nhận và xử lý thanh toán.
3. Làm mất response trước khi ứng dụng nhận được.
4. Client retry cùng key.
5. Xác minh provider chỉ có một payment intent hoặc một giao dịch theo guarantee.
6. Xác minh order có trạng thái phù hợp với kết quả tra cứu.
7. Xác minh không phát hai event thanh toán thành công.

Với CHK-08:
1. Cho database commit thành công.
2. Làm broker không khả dụng tại thời điểm publish.
3. Xác minh outbox record còn tồn tại.
4. Khôi phục broker và chạy publisher.
5. Xác minh event được phát và consumer xử lý.
6. Chạy publisher lại để kiểm tra duplicate handling.

### 9.3. Test case không chỉ ghi “mong đợi lỗi”

Một test case tốt cần nói rõ trạng thái cuối. Ví dụ, “payment timeout thì trả lỗi” chưa đủ vì provider có thể đã thu tiền. Expected result cần chỉ rõ:
- Response cho client là pending/unknown hoặc trạng thái theo contract.
- Payment intent được tra cứu bằng cùng key.
- Order không được đánh dấu FAILED một cách sai lệch nếu payment đã thành công.
- Không tạo giao dịch thứ hai.
- Có cơ chế reconciliation nếu kết quả vẫn chưa xác định.

## 10. Ưu tiên failure point theo rủi ro

Không phải mọi failure point đều có cùng mức độ quan trọng. Có thể đánh giá theo:
- **Impact:** hậu quả nếu xảy ra, như mất tiền, mất dữ liệu, lộ dữ liệu hoặc gián đoạn dịch vụ.
- **Likelihood:** tần suất hoặc khả năng kích hoạt.
- **Exposure:** số người dùng, giao dịch hoặc thành phần bị ảnh hưởng.
- **Detectability:** khả năng phát hiện trước khi hậu quả lan rộng.
- **Recovery cost:** chi phí và độ khó phục hồi.
- **Uncertainty:** mức độ chưa rõ về trạng thái sau lỗi.

Một thang điểm đơn giản có thể dùng 1–5 cho impact, likelihood và detectability. Điểm ưu tiên tham khảo:

~~~text
Risk score = Impact x Likelihood x Detectability
~~~

Ở đây điểm detectability càng cao nghĩa là lỗi càng khó phát hiện. Điểm số chỉ hỗ trợ sắp xếp, không thay thế review. Một failure có xác suất thấp nhưng gây mất tiền hoặc dữ liệu không thể phục hồi vẫn có thể được ưu tiên cao.

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| Cao | Payment outcome không rõ, oversell, mất dữ liệu sau commit | Test có kiểm soát ở integration boundary, kiểm tra invariant và recovery |
| Trung bình | Notification lỗi, replica lag vượt ngưỡng, retry queue chậm | Test lỗi đại diện và giới hạn thời gian phục hồi |
| Thấp | Lỗi hiển thị không ảnh hưởng dữ liệu hoặc side effect | Test mapping và observability phù hợp |

## 11. Chuyển failure point thành test case

Mỗi failure point có thể được chuyển thành test case theo cấu trúc:

- **Test ID:** định danh.
- **Requirement:** yêu cầu hoặc invariant liên quan.
- **Precondition:** trạng thái ban đầu.
- **Input:** request, event hoặc dữ liệu.
- **Fault injection:** cách tạo lỗi hoặc điều kiện thất bại.
- **Execution steps:** thứ tự thao tác.
- **Expected response:** status, error code và body.
- **Expected state:** dữ liệu phải giữ, rollback hoặc chuyển trạng thái.
- **Expected side effects:** điều được phép hoặc bị cấm.
- **Observability:** log, metric, trace hoặc event cần xuất hiện.
- **Cleanup:** cách đưa môi trường về trạng thái sạch.

Ví dụ:

| Trường | Giá trị minh họa |
|---|---|
| Test ID | PAY-UNKNOWN-01 |
| Requirement | Một ý định thanh toán chỉ được xử lý một lần |
| Precondition | Order ở trạng thái PENDING; chưa có payment reference |
| Input | Payment request với idempotency key K-900 |
| Fault injection | Provider xử lý thành công nhưng response bị timeout |
| Steps | Gửi request; làm mất response; retry cùng key; truy vấn payment |
| Expected response | Trạng thái theo contract, có thể là PENDING/PROCESSING cho tới khi xác minh |
| Expected state | Một payment reference; order không bị đánh dấu sai |
| Side effects | Không thu tiền lần hai, không phát duplicate success event |
| Observability | Request ID, provider reference, idempotency key và trace ID |
| Cleanup | Dọn fixture và sandbox payment theo quy trình |

### 11.1. Phân biệt fault injection và expected failure

Fault injection là cách chủ động tạo điều kiện lỗi trong môi trường test, chẳng hạn ngắt kết nối, trả 503, làm chậm dependency hoặc gây constraint violation. Expected failure là hành vi hệ thống cần thể hiện khi điều kiện đó xảy ra.

Không nên coi việc fault injection thành công là test pass. Test chỉ pass khi hệ thống phản ứng đúng và giữ được các invariant đã xác định.

## 12. Cách tạo failure có kiểm soát

Tùy loại failure point, có thể dùng:
- Stub/mock để trả response lỗi, timeout hoặc payload sai.
- Fake clock để tạo deadline, hết hạn và retry schedule.
- Proxy hoặc network fault tool để gây latency, connection reset hoặc packet loss.
- Database fixture và transaction hook để gây constraint, deadlock hoặc commit failure.
- Broker test environment để mô phỏng redelivery, consumer crash và publish failure.
- Test hook/barrier để điều khiển interleaving.
- Giới hạn tài nguyên trong môi trường cô lập để kiểm tra quota, disk hoặc memory handling.
- Provider sandbox để kiểm tra contract và trạng thái giao dịch.

Chọn công cụ phù hợp với bằng chứng cần có. Mock có thể xác minh mapping lỗi trong code nhưng không chứng minh database engine hoặc broker thật xử lý đúng. Những failure point phụ thuộc semantics của dependency cần integration test tương ứng.

### 12.1. Tránh fault injection nguy hiểm

- Chỉ tạo lỗi trong môi trường test hoặc sandbox được phép.
- Không làm gián đoạn production để kiểm tra một giả thuyết chưa được phê duyệt.
- Dùng dữ liệu tổng hợp và credential giới hạn quyền.
- Đặt timeout, giới hạn số lần thử và cleanup rõ ràng.
- Đảm bảo fault injection được tắt sau test.
- Ghi lại trạng thái môi trường trước và sau.

## 13. Kiểm tra khả năng phát hiện và chẩn đoán lỗi

Một failure point được xử lý đúng không chỉ cần trả lỗi; hệ thống cần cung cấp đủ thông tin để vận hành và test có thể xác định lỗi xảy ra ở đâu.

Kiểm tra:
- Error code ổn định và phù hợp contract.
- Correlation ID hoặc trace ID xuyên suốt các thành phần.
- Log có nêu bước, dependency và nguyên nhân ở mức an toàn.
- Metric phản ánh timeout, retry, failure rate hoặc queue backlog.
- Alert hoặc event vận hành được phát theo mức độ cần thiết.
- Thông tin nhạy cảm, token, dữ liệu cá nhân và stack trace nội bộ không bị trả cho client.
- Failure được phân loại transient, permanent hoặc unknown outcome.

Không nên phụ thuộc vào toàn bộ chuỗi thông báo exception trong test nếu nội dung đó có thể thay đổi giữa phiên bản. Ưu tiên error code, trạng thái và trường contract ổn định.

## 14. Những lỗi thường gặp khi lập danh sách failure point

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ liệt kê exception trong code | Bỏ sót business rejection và lỗi trạng thái | Bắt đầu từ workflow và hợp đồng |
| Chỉ phân tích happy path | Không thấy lỗi ở boundary và partial failure | Đi qua từng bước, nhánh và điểm commit |
| Coi timeout là thao tác chưa xảy ra | Retry có thể lặp side effect | Xác định unknown outcome và idempotency |
| Gộp mọi lỗi thành 500 | Client không biết retry hay sửa input | Phân loại business, validation, transient và permanent |
| Chỉ kiểm tra error response | Bỏ sót dữ liệu đã ghi hoặc side effect | Kiểm tra persisted state và external effects |
| Bỏ qua lỗi sau commit | Event hoặc notification có thể bị mất | Phân tích outbox, retry và compensation |
| Không kiểm tra lỗi đồng thời | Có thể oversell hoặc lost update | Tạo interleaving và kiểm tra invariant |
| Retry mọi lỗi | Tăng tải và làm lỗi lặp lại | Retry có chọn lọc, backoff và giới hạn |
| Không lưu correlation ID | Khó dựng lại luồng lỗi | Truy vết request qua các thành phần |
| Viết test “mong đợi thất bại” chung chung | Không biết trạng thái nào là đúng | Ghi expected response, state và side effect cụ thể |

## 15. Quy trình lập danh sách failure point

1. **Chốt phạm vi luồng:** xác định trigger, actor, input, output và điểm kết thúc.
2. **Vẽ happy path:** liệt kê từng bước và dependency.
3. **Đánh dấu boundary:** network, database, broker, file storage, provider và process.
4. **Tìm điểm quyết định:** validation, authorization, business rule, state transition và concurrency check.
5. **Xem từng bước có thể thất bại thế nào:** input, logic, dependency, persistence, resource, time và side effect.
6. **Xem trạng thái một phần:** điều gì đã commit trước khi lỗi xuất hiện?
7. **Phân loại failure:** business rejection, transient, permanent, unknown outcome, partial failure.
8. **Xác định hành vi mong đợi:** reject, retry, fallback, compensate, reconcile hoặc manual intervention.
9. **Ưu tiên theo rủi ro:** impact, likelihood, detectability, exposure và recovery cost.
10. **Chuyển thành test:** fault injection, execution steps, response, final state, side effects và evidence.
11. **Review tính đầy đủ:** kiểm tra mọi nhánh và ranh giới quan trọng đã có test hoặc quyết định chấp nhận rủi ro.

### 15.1. Checklist review

- Luồng có trigger, actor, input và kết quả cuối rõ chưa?
- Đã liệt kê từng bước và boundary chưa?
- Đã kiểm tra validation, authorization và business rejection chưa?
- Có điểm nào phụ thuộc database, network, broker, file hoặc provider không?
- Đã xem timeout trước và sau khi dependency thực hiện thao tác chưa?
- Có read-modify-write, concurrency hoặc duplicate request không?
- Có bước nào có thể commit một phần không?
- Side effect nào không thể rollback?
- Đã phân biệt transient, permanent và unknown outcome chưa?
- Recovery, retry, fallback hoặc compensation có policy rõ không?
- Expected state và invariant sau lỗi đã được xác định chưa?
- Có đủ error code, correlation ID, log và metric để chẩn đoán không?
- Test có thể tạo failure một cách an toàn và tái lập không?
- Mỗi failure point có Requirement ID và Test ID không?

## 16. Kết luận

Liệt kê failure point là cách chuyển một luồng xử lý từ mô tả đường thành công thành bản đồ các điều kiện có thể làm luồng dừng, sai kết quả hoặc để lại trạng thái một phần. Hãy phân rã từng bước, đánh dấu ranh giới, xem xét đầu vào, quyền, quy tắc nghiệp vụ, dữ liệu, concurrency, dependency, persistence, side effect và response.

Một danh mục hữu ích cần nói rõ trigger, trạng thái ban đầu, tác động, cách phát hiện, hành vi mong đợi và test liên quan. Đặc biệt chú ý timeout với unknown outcome và partial failure sau commit. Khi các failure point được ưu tiên theo rủi ro và chuyển thành test có fault injection an toàn, expected response, final state và side effect cụ thể, nhóm có thể đánh giá luồng xử lý toàn diện và truy vết được lỗi tới yêu cầu.
