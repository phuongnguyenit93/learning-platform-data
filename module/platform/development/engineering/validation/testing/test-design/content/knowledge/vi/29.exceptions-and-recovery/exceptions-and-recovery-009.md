# Chọn điểm gây lỗi có kiểm soát để kiểm chứng từng giả thuyết

Fault injection là cách chủ động tạo một điều kiện lỗi tại một vị trí xác định để quan sát hệ thống phản ứng như thế nào. Thay vì chờ lỗi ngẫu nhiên xuất hiện, người kiểm thử chọn một failure point, xác định điều kiện gây lỗi, dự đoán hành vi cần có rồi tạo lỗi trong môi trường có thể kiểm soát. Cách làm này giúp kiểm chứng những giả thuyết cụ thể về retry, timeout, rollback, fallback, phục hồi và tính toàn vẹn dữ liệu.

Một thử nghiệm tốt không chỉ làm cho một thành phần thất bại. Nó phải trả lời được câu hỏi: khi lỗi xảy ra tại đúng điểm này, với thời điểm và phạm vi này, hệ thống có giữ được hợp đồng và invariant hay không? Nếu chỉ làm dependency ngừng hoạt động rồi quan sát ứng dụng báo lỗi, ta mới chứng minh được khả năng tạo lỗi, chưa chứng minh được khả năng xử lý lỗi.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn cách chọn điểm chèn lỗi để kiểm chứng từng giả thuyết, thiết kế thí nghiệm có đối chứng, xác định oracle và tiêu chí dừng, cũng như lưu bằng chứng để có thể tái lập kết quả.

## 1. Fault injection và giả thuyết kiểm thử

Fault injection là hành động đưa một lỗi hoặc điều kiện bất thường vào luồng xử lý theo cách chủ động. Ví dụ:

- Làm dependency trả về timeout.
- Ngắt kết nối sau khi request đã được gửi.
- Làm database từ chối commit.
- Dừng worker sau khi xử lý message nhưng trước khi acknowledgement.
- Làm chậm một dịch vụ để kiểm tra deadline.
- Trả payload sai schema từ một dependency giả lập.
- Làm hết quota hoặc giới hạn tài nguyên trong môi trường test.

Một fault injection cần gắn với giả thuyết có thể kiểm chứng. Giả thuyết nên nói rõ điều kiện, tác động mong đợi và bằng chứng.

Mẫu diễn đạt:

~~~text
Với [trạng thái ban đầu và điều kiện],
khi [lỗi được chèn tại điểm xác định],
thì [hành vi hệ thống phải xảy ra],
và [invariant / side effect] phải được bảo toàn,
trong [giới hạn thời gian hoặc phạm vi] đã xác định.
~~~

Ví dụ:

> Khi payment provider xử lý giao dịch thành công nhưng response bị mất trước khi ứng dụng nhận được, lần retry với cùng idempotency key phải truy vấn hoặc replay kết quả cũ; hệ thống không được tạo khoản thu thứ hai.

Giả thuyết này có thể kiểm tra bằng cách quan sát provider reference, trạng thái đơn, số giao dịch và response của lần retry. Nó cụ thể hơn câu “hệ thống phải xử lý timeout đúng”.

### 1.1. Giả thuyết cần có khả năng bị bác bỏ

Một giả thuyết hữu ích phải có kết quả quan sát được để kết luận pass hoặc fail. Tránh các câu không thể đo như:

- Hệ thống ổn định khi dependency lỗi.
- Ứng dụng phục hồi tốt.
- Không có vấn đề nghiêm trọng.
- Retry hoạt động chính xác.

Thay bằng điều kiện cụ thể:

- Số lần gọi provider không vượt quá một ý định thanh toán.
- Job đã được tiếp nhận vẫn tồn tại sau khi worker restart.
- Transaction rollback không để lại bản ghi con.
- Message được phát lại sau khi broker phục hồi trong deadline đã định.
- Circuit breaker chuyển trạng thái theo ngưỡng cấu hình.
- Request bị từ chối không tạo side effect.

### 1.2. Phân biệt fault, error và failure

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Fault | Điều kiện hoặc khiếm khuyết được đưa vào hoặc tồn tại trong hệ thống | Kết nối bị ngắt, disk không ghi được |
| Error | Trạng thái xử lý sai hoặc bất thường do fault gây ra | Worker nhận exception, transaction bị abort |
| Failure | Hành vi bên ngoài không đáp ứng yêu cầu | Đơn bị tạo hai lần, dữ liệu bị mất |
| Fault injection | Hành động chủ động tạo fault | Proxy cắt kết nối sau khi forward request |
| Expected recovery | Hành vi hệ thống cần thể hiện sau fault | Retry an toàn, rollback hoặc chuyển trạng thái rõ ràng |

Không phải mọi fault đều phải tạo failure. Mục tiêu của thử nghiệm thường là chứng minh fault được phát hiện và xử lý trước khi gây ra vi phạm nghiệp vụ.

## 2. Bắt đầu từ failure point và ranh giới cần kiểm chứng

Trước khi chọn cách gây lỗi, hãy xác định luồng và vị trí cần quan sát. Một request có thể đi qua API gateway, application service, database, broker và provider. Mỗi boundary có thể có một trạng thái tiếp nhận khác nhau.

Với mỗi bước, ghi lại:

- Thành phần chịu trách nhiệm.
- Đầu vào và đầu ra.
- Dữ liệu đã được đọc hoặc ghi.
- Side effect có thể đã xảy ra.
- Điểm commit hoặc acknowledgement.
- Timeout và retry hiện có.
- Cách xác định kết quả cuối.
- Invariant cần được bảo toàn.

Ví dụ, khi gọi payment provider, có ít nhất ba thời điểm khác nhau:

1. Request chưa rời khỏi ứng dụng.
2. Provider đã nhận và có thể đã xử lý, nhưng ứng dụng chưa nhận response.
3. Ứng dụng đã nhận response và cập nhật trạng thái nội bộ.

Ngắt kết nối ở ba thời điểm này tạo ra ba giả thuyết khác nhau. Nếu không xác định vị trí chèn lỗi, kết quả test có thể không phân biệt được “provider chưa xử lý” với “provider đã xử lý nhưng response bị mất”.

### 2.1. Chọn điểm chèn lỗi theo câu hỏi cần trả lời

| Câu hỏi | Điểm chèn lỗi phù hợp |
|---|---|
| Ứng dụng có xử lý được dependency không khả dụng trước khi gửi request không? | Trước khi kết nối được thiết lập |
| Ứng dụng có xử lý timeout khi không biết provider đã nhận request chưa không? | Sau khi request được forward, trước khi response về |
| Retry có tạo side effect trùng không? | Sau commit ở dependency, trước acknowledgement về caller |
| Transaction có rollback toàn bộ không? | Sau một thao tác ghi, trước commit |
| Outbox có giữ event khi broker lỗi không? | Sau database commit, tại bước publish |
| Worker có phục hồi khi process dừng giữa chừng không? | Sau khi nhận job/message, tại một checkpoint xác định |
| Circuit breaker có mở khi lỗi vượt ngưỡng không? | Tại boundary dependency với chuỗi lỗi có kiểm soát |

Chọn vị trí gần nhất với giả thuyết. Không chèn lỗi ở nhiều boundary cùng lúc nếu chưa có lý do, vì khi kết quả sai sẽ khó xác định nguyên nhân.

## 3. Chọn một biến lỗi tại một thời điểm

Một thí nghiệm dễ phân tích thường thay đổi một điều kiện chính, giữ các điều kiện khác ổn định. Nếu đồng thời làm chậm database, ngắt broker và dừng worker, kết quả có thể phản ánh tương tác giữa ba lỗi thay vì giả thuyết ban đầu.

Các biến cần kiểm soát:

- **Loại fault:** timeout, connection reset, HTTP 503, malformed response, disk failure...
- **Vị trí:** trước request, sau request, trước commit, sau commit, trước acknowledgement...
- **Thời điểm:** ngay khi bắt đầu, giữa thao tác, sau side effect hoặc tại retry.
- **Thời lượng:** một lần, trong một khoảng thời gian hoặc liên tục.
- **Cường độ:** độ trễ, tỷ lệ lỗi, số request hoặc số worker bị ảnh hưởng.
- **Phạm vi:** một request, một job, một instance, một partition hay toàn bộ môi trường test.
- **Cách phục hồi:** tự động retry, mở circuit, restart, rollback hoặc manual action.

Ghi các giá trị này vào test case. “Làm dependency chậm” chưa đủ rõ; cần xác định chậm bao lâu, ở endpoint nào, với tỷ lệ request nào và trong bao lâu.

### 3.1. Thí nghiệm đối chứng

Nên có ít nhất hai lần chạy:

- **Baseline:** không chèn fault; xác nhận luồng thành công và môi trường hoạt động bình thường.
- **Injection run:** giữ cùng dữ liệu và cấu hình, chỉ thêm fault được chọn.

Nếu cần, thêm **recovery run** để xác minh hệ thống hoạt động lại sau khi bỏ fault. So sánh response, trạng thái cuối, side effect và thời gian phục hồi giữa các lần chạy.

## 4. Chọn loại fault phù hợp với giả thuyết

Không có một kỹ thuật fault injection phù hợp cho mọi failure point. Chọn loại fault dựa trên nguyên nhân muốn kiểm tra và mức độ chân thực cần có.

### 4.1. Fault ở tầng ứng dụng

Có thể dùng test hook, dependency injection hoặc fake implementation để:

- Ném exception tại một lời gọi cụ thể.
- Trả kết quả null hoặc dữ liệu không hợp lệ.
- Làm một bước xử lý thất bại có chủ đích.
- Trả về trạng thái nghiệp vụ hiếm.
- Dừng xử lý trước hoặc sau một checkpoint.

Ưu điểm là tái lập tốt và có thể kiểm tra logic phục hồi chi tiết. Giới hạn là không chứng minh được network stack, database engine hoặc broker thật xử lý đúng.

### 4.2. Fault ở tầng HTTP và network

Có thể dùng stub server, proxy hoặc network fault tool trong môi trường kiểm thử để tạo:

- Connection refused.
- Connection reset.
- DNS resolution failure.
- TLS handshake failure.
- Latency hoặc jitter.
- Request timeout.
- Response timeout.
- Response bị cắt.
- HTTP 429, 500, 502, 503 hoặc 504.
- Payload sai schema hoặc header thiếu.

Cần phân biệt lỗi trước khi request được gửi với lỗi sau khi request đã được provider nhận. Với thao tác có side effect, vị trí này quyết định retry có an toàn không.

### 4.3. Fault ở database

Các trường hợp có thể kiểm chứng:

- Query timeout.
- Connection pool cạn.
- Unique/check/foreign key constraint violation.
- Deadlock.
- Serialization failure.
- Transaction rollback.
- Mất kết nối quanh thời điểm commit.
- Read replica chậm hoặc không khả dụng.
- Schema migration chưa tương thích.

Để chứng minh transaction hoặc lock semantics, cần dùng loại database và cấu hình phù hợp với môi trường triển khai. Mock repository chỉ kiểm tra logic xử lý kết quả giả lập.

### 4.4. Fault ở message broker

Có thể kiểm tra:

- Publish không được acknowledgement.
- Consumer dừng sau xử lý nhưng trước ack.
- Message bị redelivery.
- Message đến trễ hoặc sai thứ tự.
- Poison message không parse được.
- Retry queue hoặc dead-letter queue không khả dụng.
- Broker restart hoặc mất kết nối.

Expected result cần nêu rõ message có được giữ, retry, dead-letter hay bị từ chối; consumer có tạo side effect trùng không.

### 4.5. Fault ở file và object storage

Ví dụ:

- Upload bị ngắt giữa chừng.
- Ghi object thành công nhưng lưu metadata thất bại.
- Metadata commit nhưng object không tồn tại.
- Object bị từ chối do permission.
- Checksum không khớp.
- Storage trả quota exceeded.
- File tạm không được cleanup sau lỗi.

Kiểm tra cả object, metadata, quyền truy cập và trạng thái tác vụ. Không chỉ xác minh API trả lỗi.

### 4.6. Fault về process và tài nguyên

Trong môi trường test cô lập, có thể mô phỏng:

- Worker bị dừng tại checkpoint.
- Process restart trong khi job đang chạy.
- Thread pool hoặc connection pool hết chỗ.
- Queue backlog vượt ngưỡng.
- Disk gần đầy hoặc write failure.
- CPU/memory pressure trong giới hạn đã đặt.
- Lease hoặc visibility timeout hết hạn.

Các thử nghiệm này cần giới hạn phạm vi và có cách phục hồi rõ. Tránh dùng thao tác gây ảnh hưởng không kiểm soát tới máy hoặc môi trường dùng chung.

## 5. Chọn thời điểm chèn fault

Thời điểm thường quan trọng hơn bản thân loại lỗi. Cùng một connection reset nhưng trước commit và sau commit có thể đòi hỏi expected result hoàn toàn khác nhau.

| Điểm thời gian | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| Trước khi nhận request | Gateway không chuyển request | Hệ thống có tạo resource hoặc side effect không? |
| Sau validation | Dependency lỗi trước khi xử lý | Request có được lưu trạng thái pending hay bị từ chối? |
| Sau khi đọc dữ liệu | Trạng thái bị thay đổi bởi tác nhân khác | Có version check hoặc concurrency control không? |
| Sau thao tác ghi nhưng trước commit | Transaction bị abort | Có rollback toàn bộ không? |
| Sau commit nhưng trước response | Client không biết thao tác đã thành công | Retry có tạo duplicate không? |
| Sau publish nhưng trước ack | Producer không biết broker đã nhận | Event có bị phát trùng và consumer có idempotent không? |
| Sau xử lý message nhưng trước ack | Consumer crash | Redelivery có lặp side effect không? |
| Trong retry wait | Worker restart hoặc deadline đến | Attempt count và lịch retry có đúng không? |
| Khi phục hồi | Bỏ fault và khôi phục dependency | Backlog có được xử lý và trạng thái có hội tụ không? |

### 5.1. Fault trước và sau commit

Đây là phân biệt quan trọng trong nhiều hệ thống:

- **Trước commit:** nếu transaction chưa commit, dữ liệu trong transaction thường phải rollback theo guarantee.
- **Sau commit:** dữ liệu đã bền vững; response bị mất không có nghĩa thao tác thất bại.
- **Sau commit nhưng trước side effect:** cần outbox hoặc cơ chế phục hồi để side effect không bị mất.
- **Sau side effect nhưng trước khi ghi nhận:** cần idempotency hoặc reconciliation để tránh thực hiện lại.

Test phải biết điểm commit chính xác và có cách quan sát nó. Nếu không, có thể kết luận sai về rollback hoặc retry.

## 6. Xác định cường độ và thời lượng

Một fault có thể được đưa vào một lần hoặc kéo dài. Cường độ ảnh hưởng tới loại hành vi được kiểm tra.

Ví dụ với latency:
- 100 ms: có thể nằm trong SLA.
- 1 giây: gần ngưỡng timeout.
- Vượt timeout: buộc client hoặc server xử lý timeout.
- Latency biến thiên: kiểm tra deadline và retry trong điều kiện jitter.

Ví dụ với tỷ lệ lỗi:
- Một request lỗi trong một nhóm nhỏ.
- Một tỷ lệ cố định request bị lỗi.
- Tất cả request tới một dependency bị lỗi.
- Fault chỉ áp dụng cho một tenant hoặc một job.

Nên bắt đầu bằng phạm vi nhỏ và mức độ đủ để kiểm chứng giả thuyết. Tăng cường độ chỉ khi cần kiểm tra ngưỡng hoặc hành vi dưới tải. Ghi rõ cường độ, thời lượng và phạm vi thực tế; không chỉ ghi tên công cụ.

## 7. Xác định oracle trước khi chèn lỗi

Oracle là tiêu chí quyết định hệ thống phản ứng đúng hay sai. Hãy viết oracle trước khi chạy injection để tránh diễn giải kết quả theo cảm tính sau khi thấy log.

Một oracle nên kiểm tra nhiều lớp:

1. **Response:** status, error code, body và header.
2. **State:** trạng thái resource, job, transaction hoặc bản ghi.
3. **Integrity:** invariant, uniqueness, atomicity và version.
4. **Side effect:** payment, message, email, file hoặc external operation.
5. **Recovery:** retry, fallback, compensation hoặc trạng thái terminal.
6. **Observability:** log, metric, trace và correlation ID.
7. **Time bound:** thời gian phát hiện, phục hồi và hội tụ.

Ví dụ giả thuyết “broker lỗi sau database commit” có oracle:
- Order đã commit đúng một lần.
- Outbox event còn ở trạng thái pending.
- Không báo downstream đã xử lý khi chưa có acknowledgement.
- Khi broker phục hồi, event được phát lại.
- Consumer xử lý idempotent.
- Eventual state hội tụ trong deadline quy định.

### 7.1. Oracle không chỉ là “có exception”

Một test có thể quan sát exception nhưng vẫn phải kiểm tra:
- Exception có được ánh xạ thành response đúng không?
- Transaction có rollback không?
- Resource có bị khóa hoặc giữ dở dang không?
- Retry có được lên lịch đúng không?
- Side effect có bị lặp không?
- Có log đủ để xác định failure point không?

Nếu ứng dụng ném exception nhưng để lại dữ liệu sai, test phải fail.

## 8. Thiết kế thử nghiệm có đối chứng và có thể tái lập

Một thí nghiệm nên có các thành phần:

| Thành phần | Nội dung |
|---|---|
| Hypothesis | Hành vi cần chứng minh hoặc bác bỏ |
| Target | Component, endpoint, job hoặc dependency |
| Injection point | Vị trí chính xác đặt fault |
| Fault type | Loại lỗi |
| Trigger | Điều kiện kích hoạt |
| Timing | Thời điểm trong luồng |
| Duration / intensity | Thời lượng và cường độ |
| Scope | Request, job, instance, partition hoặc môi trường |
| Preconditions | Dữ liệu và trạng thái ban đầu |
| Control run | Kết quả baseline không có fault |
| Oracle | Expected response, state, invariant và side effect |
| Recovery | Cách bỏ fault và khôi phục |
| Evidence | Log, trace, metric, state snapshot và ID |
| Cleanup | Đưa môi trường về trạng thái sạch |

### 8.1. Giữ biến khác ổn định

Để biết fault nào gây ra kết quả:
- Dùng cùng fixture và dữ liệu baseline.
- Giữ cùng phiên bản ứng dụng, dependency và cấu hình.
- Không thay đổi đồng thời nhiều tham số không liên quan.
- Dùng clock cố định nếu thời gian ảnh hưởng kết quả.
- Điều khiển concurrency bằng barrier hoặc hook nếu cần.
- Ghi lại mọi thay đổi ngoài dự kiến.

Nếu test cần kiểm tra tương tác giữa hai fault, hãy tạo thí nghiệm riêng với giả thuyết nói rõ sự kết hợp đó. Không gộp chúng vào một ca kiểm tra đơn lẻ mà không có mục tiêu.

### 8.2. Lặp lại và xác nhận tính ổn định

Chạy lại cùng thí nghiệm để xác định kết quả có tái lập không. Nếu kết quả thay đổi:
- Kiểm tra race condition và thứ tự thực thi.
- Kiểm tra dữ liệu hoặc môi trường còn sót.
- Kiểm tra retry/backoff và clock.
- Kiểm tra fault injector có tác động đúng thời điểm không.
- Kiểm tra test oracle có phụ thuộc vào chi tiết không ổn định không.

Một lần chạy pass không chứng minh một failure hiếm đã được kiểm soát đầy đủ. Cần ghi số lần chạy và điều kiện lặp.

## 9. Ví dụ 1: Kiểm chứng timeout sau khi provider đã xử lý

**Giả thuyết:** nếu provider đã xử lý payment nhưng response bị mất, retry cùng idempotency key không được thu tiền lần hai.

**Trạng thái ban đầu:**
- Order ở PENDING.
- Chưa có payment reference nội bộ.
- Provider sandbox sẵn sàng.
- Idempotency key chưa được sử dụng.

**Injection point:** sau khi provider đã nhận và xử lý request, trước khi response về application.

**Các bước:**
1. Gửi payment request với key K-500.
2. Cho provider xử lý thành công.
3. Proxy bỏ response hoặc đóng kết nối về application.
4. Xác minh application chưa có kết quả chắc chắn.
5. Client retry cùng key và cùng payload.
6. Application truy vấn hoặc replay kết quả provider.
7. Đọc trạng thái order và payment record.

**Oracle:**
- Chỉ có một provider transaction.
- Chỉ có một payment reference nghiệp vụ.
- Order chuyển sang trạng thái phù hợp với kết quả provider.
- Không phát hai PaymentSucceeded event.
- Retry trả kết quả theo idempotency contract.
- Log liên kết được request đầu và retry.

| Test ID | Biến được kiểm soát | Kết quả kỳ vọng |
|---|---|---|
| PAY-FI-01 | Response bị mất sau provider commit | Không tạo giao dịch thứ hai |
| PAY-FI-02 | Connection lỗi trước khi provider nhận request | Retry được phép theo policy, không có payment cũ |
| PAY-FI-03 | Provider trả response bình thường | Baseline chỉ tạo một giao dịch |

Ba ca giúp phân biệt timeout trước khi provider thực hiện với timeout sau khi provider đã commit.

## 10. Ví dụ 2: Kiểm chứng rollback khi database commit thất bại

**Giả thuyết:** nếu một bước ghi trong transaction thất bại trước commit, toàn bộ thay đổi thuộc transaction phải được rollback.

**Trạng thái ban đầu:**
- Order ở DRAFT.
- Chưa có order detail.
- Chưa có reservation được xác nhận.
- Database test có schema và constraint tương ứng.

**Injection point:** sau khi ghi order header và detail, trước commit transaction.

**Các bước:**
1. Gửi yêu cầu tạo đơn hợp lệ.
2. Cho service thực hiện các câu lệnh ghi đầu tiên.
3. Kích hoạt lỗi ở thao tác cuối hoặc ép transaction abort.
4. Chờ request kết thúc.
5. Đọc lại order, detail và reservation từ database.
6. Kiểm tra log và error response.

**Oracle:**
- Không có order một phần nếu hợp đồng yêu cầu atomicity.
- Không có detail mồ côi.
- Không có reservation được xác nhận nếu transaction chưa commit.
- Response phản ánh lỗi persistence theo contract.
- Kết nối và transaction được giải phóng.

Nếu một side effect đã xảy ra ngoài transaction, chẳng hạn provider đã giữ tiền, rollback database không tự hoàn tác side effect đó. Khi ấy cần test compensation hoặc reconciliation riêng.

## 11. Ví dụ 3: Kiểm chứng outbox khi broker không khả dụng

**Giả thuyết:** nếu database commit thành công nhưng broker không nhận event, outbox vẫn giữ event để publisher gửi lại sau khi broker phục hồi.

**Injection point:** sau commit nghiệp vụ và outbox record, tại bước publish.

**Các bước:**
1. Gửi request tạo đơn.
2. Cho database commit order và outbox record.
3. Làm broker trả lỗi hoặc không thể kết nối.
4. Xác minh order đã commit và outbox còn pending.
5. Khôi phục broker.
6. Chạy publisher theo cơ chế thực tế.
7. Xác minh event được nhận và outbox được đánh dấu theo policy.
8. Chạy lại publisher để kiểm tra xử lý duplicate.

**Oracle:**
- Order không bị rollback chỉ vì broker tạm thời lỗi nếu thiết kế dùng outbox.
- Event không bị mất.
- Event không tạo side effect nghiệp vụ trùng ở consumer.
- Outbox được xử lý cuối cùng trong deadline.
- Có log/metric về retry và backlog.

## 12. Ví dụ 4: Kiểm chứng worker restart giữa một job

**Giả thuyết:** job đã được tiếp nhận và lưu bền vững vẫn có thể được tiếp tục hoặc phục hồi sau khi worker dừng tại checkpoint.

**Injection point:** sau khi worker nhận job và lưu tiến độ, trước khi ghi trạng thái hoàn tất.

**Các bước:**
1. Tạo job có nhiều bước hoặc batch.
2. Chờ worker tới checkpoint đã xác định.
3. Dừng worker trong môi trường test.
4. Khởi động lại worker hoặc scheduler.
5. Quan sát job được tiếp tục, retry hoặc kết thúc theo policy.
6. Kiểm tra số lần thực hiện side effect và dữ liệu kết quả.

**Oracle:**
- Job không bị mất.
- Trạng thái không bị treo vô hạn ở RUNNING.
- Các bước đã commit không bị lặp tác động ngoài ý muốn.
- Các bước chưa commit được thực hiện lại an toàn.
- Job cuối cùng ở trạng thái terminal theo deadline.
- Attempt count và transition history chính xác.

## 13. Ma trận chọn điểm injection theo giả thuyết

| Giả thuyết | Injection point | Fault | Oracle trọng tâm |
|---|---|---|---|
| Request bị từ chối không tạo side effect | Trước validation hoặc authorization | Input sai / policy unavailable | Không có dữ liệu hoặc side effect trái phép |
| Retry không tạo giao dịch trùng | Sau provider commit, trước response | Response loss | Một transaction và một kết quả nghiệp vụ |
| Transaction giữ atomicity | Sau một phần write, trước commit | Constraint/commit failure | Không có trạng thái ghi một phần |
| Outbox không mất event | Sau DB commit, trước publish | Broker unavailable | Event còn pending và được phát lại |
| Consumer xử lý duplicate an toàn | Sau xử lý, trước ack | Consumer crash | Một side effect nghiệp vụ |
| Job phục hồi sau restart | Tại checkpoint giữa job | Process termination | Job tiếp tục hoặc kết thúc theo policy |
| Circuit breaker bảo vệ dependency | Khi lỗi vượt ngưỡng | Chuỗi 5xx/timeout | Breaker mở, request được chặn/fallback |
| Retry dừng đúng giới hạn | Trong retry loop | Lỗi transient liên tục | Attempt count và deadline không vượt policy |
| Cache không phục vụ dữ liệu stale quá hạn | Sau khi cập nhật nguồn chuẩn | Cache invalidation failure | Hành vi phù hợp consistency contract |
| Storage không để lại object mồ côi | Giữa upload và metadata commit | Storage/DB failure | Cleanup hoặc trạng thái pending có thể phục hồi |

## 14. Deterministic fault test và chaos experiment

Hai cách tiếp cận có liên quan nhưng mục tiêu khác nhau.

**Deterministic fault test** tạo một lỗi tại vị trí, thời điểm và phạm vi đã biết. Nó phù hợp để kiểm chứng một giả thuyết cụ thể, ví dụ rollback trước commit hoặc retry sau response loss. Kết quả cần tái lập và dễ gắn với test ID.

**Chaos experiment** đưa một biến cố vào môi trường đang vận hành hoặc môi trường đại diện để quan sát hành vi của hệ thống trong điều kiện phức tạp hơn, thường có nhiều request và nhiều thành phần. Mục tiêu có thể là kiểm tra khả năng chịu lỗi ở cấp hệ thống, khả năng phát hiện và phục hồi.

| Tiêu chí | Deterministic fault test | Chaos experiment |
|---|---|---|
| Phạm vi | Một test hoặc một luồng cụ thể | Một service, cụm hoặc hệ thống |
| Điểm lỗi | Xác định chính xác | Có thể giới hạn theo selector nhưng ảnh hưởng rộng hơn |
| Thời điểm | Được đồng bộ bằng hook/barrier | Theo lịch hoặc điều kiện thí nghiệm |
| Tái lập | Cao nếu môi trường được kiểm soát | Có thể biến thiên theo tải và trạng thái |
| Oracle | Expected result chi tiết | SLO, invariant, blast radius và recovery |
| Mục tiêu | Xác minh một cơ chế hoặc giả thuyết | Kiểm tra khả năng phục hồi tổng thể |

Không cần dùng chaos experiment để chứng minh một nhánh retry đơn giản nếu một fault test deterministic đã đủ. Ngược lại, một unit test với mock không chứng minh hệ thống phân tán vẫn đáp ứng SLO khi một node hoặc zone mất kết nối.

## 15. Phạm vi an toàn và điều kiện dừng

Fault injection có thể tạo dữ liệu sai, mất kết nối hoặc side effect. Vì vậy, thử nghiệm phải có phạm vi, giới hạn và điều kiện dừng trước khi chạy.

### 15.1. Preflight an toàn

- Dùng môi trường test, staging hoặc sandbox được phép.
- Xác định rõ target và resource bị ảnh hưởng.
- Dùng dữ liệu tổng hợp và credential có quyền tối thiểu.
- Xác nhận có thể reset hoặc phục hồi trạng thái.
- Đặt thời lượng và cường độ tối đa.
- Ghi baseline và trạng thái môi trường trước thử nghiệm.
- Xác định người chịu trách nhiệm dừng thử nghiệm nếu có tác động ngoài dự kiến.
- Đảm bảo fault injector có nút tắt hoặc cơ chế tự hết hạn.

### 15.2. Abort conditions

Dừng thử nghiệm nếu xảy ra một trong các điều kiện đã định trước, ví dụ:

- Ảnh hưởng lan ra ngoài target hoặc tenant thử nghiệm.
- Tỷ lệ lỗi vượt ngưỡng an toàn.
- Dữ liệu quan trọng bị thay đổi ngoài fixture.
- Side effect có nguy cơ chạm tài khoản hoặc giao dịch thật.
- Hệ thống không phục hồi sau deadline.
- Fault injector không thể được tắt.
- Quan sát cho thấy blast radius vượt phạm vi cho phép.

Không tiếp tục tăng cường độ chỉ để tạo ra một kết quả rõ ràng khi điều kiện an toàn đã bị vi phạm.

### 15.3. Cleanup và phục hồi

Sau thử nghiệm:
- Tắt hoặc gỡ fault injector.
- Khôi phục dependency và cấu hình.
- Dọn dữ liệu, queue, file và resource tạm.
- Kiểm tra job hoặc transaction còn dang dở.
- Xác minh metric và error rate trở về baseline.
- Lưu artifact và nhật ký trước khi reset môi trường.
- Ghi nhận các thao tác cleanup không thành công.

## 16. Đánh giá kết quả và tránh kết luận sai

Một thí nghiệm có thể cho kết quả không rõ vì fault không được kích hoạt đúng vị trí, oracle không đủ mạnh hoặc baseline đã lỗi.

Các trường hợp cần phân biệt:

- **Hypothesis supported:** kết quả quan sát phù hợp với expected behavior trong điều kiện đã thử.
- **Hypothesis falsified:** quan sát vi phạm expected behavior hoặc invariant.
- **Inconclusive:** fault không được kích hoạt đúng, thiếu bằng chứng hoặc môi trường không ổn định.
- **Invalid experiment:** baseline không hợp lệ, phạm vi sai hoặc biến kiểm soát bị thay đổi ngoài kế hoạch.

Không coi “không thấy lỗi” là bằng chứng hệ thống an toàn nếu fault chưa thực sự được kích hoạt. Hãy kiểm tra injector log, trace hoặc tín hiệu ở đúng boundary.

### 16.1. Phân biệt fault injection không thành công

Ví dụ, test dự định làm broker không khả dụng nhưng publisher vẫn gửi qua một broker endpoint khác. Test pass không chứng minh outbox recovery; fault chưa được tạo đúng.

Cần có bằng chứng:
- Injector đã áp dụng đúng target.
- Request hoặc message đã đi tới điểm cần kiểm tra.
- Fault xảy ra trong cửa sổ thời gian đã định.
- Hệ thống quan sát fault hoặc chịu tác động tương ứng.
- Oracle đã kiểm tra trạng thái cuối.

### 16.2. Không nhầm retry thành phục hồi

Một request có thể được retry thành công nhưng vẫn tạo duplicate side effect. Phục hồi phải được đánh giá bằng invariant, không chỉ bằng việc cuối cùng nhận response 200.

Tương tự, một worker có thể restart thành công nhưng job vẫn mất hoặc bị chạy lại từ đầu không an toàn. Kiểm tra trạng thái và side effect sau phục hồi.

## 17. Mẫu test case cho fault injection

Mẫu sau giúp mỗi thử nghiệm có thể được review và tái lập:

| Trường | Nội dung |
|---|---|
| Test ID | Định danh test |
| Requirement / invariant | Yêu cầu hoặc điều kiện phải bảo toàn |
| Hypothesis | Dự đoán có thể kiểm chứng |
| Target | Component, endpoint, job hoặc dependency |
| Injection point | Boundary và bước chính xác |
| Fault type | Timeout, reset, 503, commit failure... |
| Trigger / timing | Điều kiện và thời điểm |
| Duration / intensity | Thời lượng, độ trễ, tỷ lệ hoặc số lần |
| Scope | Request, job, tenant, instance hoặc môi trường |
| Preconditions | Dữ liệu và trạng thái ban đầu |
| Baseline | Kết quả không có fault |
| Execution steps | Thứ tự thao tác |
| Oracle | Response, state, invariant, side effect và deadline |
| Recovery | Cách bỏ fault và xác minh phục hồi |
| Evidence | Trace, log, metric, state snapshot và injector record |
| Abort condition | Điều kiện dừng an toàn |
| Cleanup | Reset dữ liệu và cấu hình |
| Result | Supported, falsified, inconclusive hoặc invalid |

### 17.1. Ví dụ test case hoàn chỉnh

| Trường | Giá trị minh họa |
|---|---|
| Test ID | OUTBOX-FI-01 |
| Requirement | Event đã được ghi nhận trong outbox không bị mất khi broker tạm thời unavailable |
| Hypothesis | Sau DB commit, nếu broker lỗi thì event vẫn pending và được phát lại khi broker phục hồi |
| Target | Order service và outbox publisher |
| Injection point | Lời gọi publish sau khi transaction đã commit |
| Fault type | Broker connection unavailable |
| Trigger / timing | Ngay sau commit order và outbox record |
| Duration / intensity | 10 giây, chỉ trên broker test |
| Scope | Một test tenant và một order fixture |
| Preconditions | Broker hoạt động, outbox rỗng, order fixture hợp lệ |
| Baseline | Order commit và event được publish bình thường |
| Execution steps | Tạo order; bật fault; xác minh outbox pending; bỏ fault; chờ publisher |
| Oracle | Một order; event không mất; consumer không tạo duplicate side effect |
| Recovery | Publisher tiếp tục sau khi broker hoạt động |
| Evidence | Order ID, outbox ID, event ID, trace ID và publish attempts |
| Abort condition | Fault tác động tới broker ngoài test namespace |
| Cleanup | Dọn order, outbox fixture và message test |
| Result | Ghi supported/falsified/inconclusive sau khi chạy |

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chèn lỗi mà không có giả thuyết | Không biết kết quả cần chứng minh | Viết hypothesis và oracle trước |
| Chèn nhiều fault cùng lúc | Khó quy nguyên nhân | Thay đổi một biến chính mỗi thí nghiệm |
| Không xác định trước/sau commit | Kết luận sai về retry hoặc rollback | Ghi rõ điểm commit và acknowledgement |
| Chỉ kiểm tra exception | Bỏ sót dữ liệu và side effect sai | Kiểm tra response, state và invariant |
| Dùng mock để kết luận về dependency thật | Bằng chứng không đủ cho engine/protocol semantics | Bổ sung integration test phù hợp |
| Không kiểm tra fault đã kích hoạt | Test có thể pass dù injector không tác động | Lưu injector log và quan sát boundary |
| Dùng sleep cố định | Kết quả không ổn định | Dùng barrier, hook hoặc condition polling |
| Không có baseline | Không biết lỗi có sẵn trước injection không | Chạy control run trước |
| Không có abort condition | Phạm vi tác động có thể vượt kiểm soát | Định nghĩa blast radius và điều kiện dừng |
| Không kiểm tra phục hồi | Chỉ biết hệ thống thất bại, không biết có hồi phục không | Chạy recovery phase |
| Retry được coi là pass | Có thể che giấu duplicate side effect | Kiểm tra invariant và external reference |
| Không lưu cấu hình và timing | Không tái lập được | Ghi fault profile và trace |

## 19. Quy trình chọn điểm gây lỗi để kiểm chứng giả thuyết

1. **Chốt luồng và failure point:** xác định bước, boundary, dữ liệu và side effect liên quan.
2. **Viết giả thuyết:** nêu điều kiện, hành vi mong đợi, invariant và deadline.
3. **Chọn injection point:** xác định fault trước/sau read, write, commit, publish hoặc acknowledgement.
4. **Chọn fault type:** dùng lỗi gần với tình huống muốn mô phỏng.
5. **Đặt profile:** timing, duration, intensity, scope và trigger.
6. **Thiết lập baseline:** chạy cùng luồng không có fault.
7. **Chuẩn bị oracle:** response, final state, side effect, observability và recovery.
8. **Đặt giới hạn an toàn:** preflight, blast radius, abort condition và cleanup.
9. **Thực thi injection:** xác nhận fault đã kích hoạt đúng boundary.
10. **Quan sát và đánh giá:** kết luận supported, falsified, inconclusive hoặc invalid.
11. **Chạy recovery:** bỏ fault, xác minh hệ thống trở lại trạng thái hoạt động và không còn dữ liệu dở dang.
12. **Lưu và truy vết:** lưu test ID, requirement, cấu hình, log, trace, metric và kết quả.

### 19.1. Checklist review trước khi chạy

- Giả thuyết có cụ thể và có thể bác bỏ không?
- Failure point và boundary đã được xác định chính xác chưa?
- Đã biết thao tác có thể đã commit ở dependency chưa?
- Chỉ một biến chính được thay đổi trong thí nghiệm chưa?
- Timing, duration, intensity và scope có giá trị rõ không?
- Baseline có pass không?
- Oracle có kiểm tra response, state, invariant và side effect không?
- Có bằng chứng injector thực sự kích hoạt fault không?
- Có deadline, abort condition và cách tắt injector không?
- Môi trường và dữ liệu có được cô lập không?
- Recovery và cleanup có thể thực hiện không?
- Có đủ log, trace, metric và ID để tái lập không?

## 20. Kết luận

Chọn điểm gây lỗi có kiểm soát là cách biến một giả thuyết về khả năng phục hồi thành thí nghiệm có bằng chứng. Hãy xác định chính xác failure point, thời điểm trước hoặc sau commit, loại fault, cường độ, thời lượng và phạm vi. Giữ các biến khác ổn định, chạy baseline, viết oracle trước và xác nhận fault thực sự đã được kích hoạt.

Một thử nghiệm chỉ có giá trị khi kiểm tra cả phản ứng tức thời lẫn trạng thái cuối, invariant, side effect và khả năng phục hồi. Deterministic fault test phù hợp để kiểm chứng một cơ chế cụ thể; chaos experiment dùng để đánh giá khả năng chịu lỗi ở phạm vi rộng hơn với giới hạn an toàn. Khi giả thuyết, injection profile, oracle, điều kiện dừng và bằng chứng được ghi rõ, kết quả có thể tái lập, review và truy vết tới yêu cầu nghiệp vụ.
