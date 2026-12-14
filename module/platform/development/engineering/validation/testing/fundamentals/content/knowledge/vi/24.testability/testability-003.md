# Khả năng quan sát kết quả, tác dụng phụ và lỗi

## 1. Muốn kiểm thử được, phải nhìn thấy điều cần kiểm tra

Một người dùng gửi yêu cầu đặt phòng họp ROOM-A từ 09:00 đến 10:00. API trả về HTTP 202 Accepted. Giao diện hiển thị “Đang xử lý”. Một worker nhận event, ghi booking vào database, gọi Calendar Provider và tạo notification. Sau đó Calendar Provider timeout.

Nếu nhóm chỉ nhìn response ban đầu, test có thể kết luận request đã được chấp nhận nhưng không biết booking đã được lưu hay chưa, đồng bộ lịch có thất bại hay không, notification có được tạo hay không. Nếu nhóm chỉ đọc log tổng quát “processing failed”, họ cũng chưa biết lỗi thuộc booking, calendar hay notification, và có thể không liên kết được log với request ban đầu.

Một hệ thống có khả năng kiểm thử tốt cần cho phép nhóm **quan sát kết quả, tác dụng phụ và lỗi** tại những điểm có ý nghĩa. Người kiểm thử phải có cách xác định:

- Hành động đã tạo ra kết quả nào?
- Trạng thái nào đã thay đổi?
- Side effect nào đã xảy ra hoặc không xảy ra?
- Lỗi nào đã xuất hiện, ở bước nào và với ngữ cảnh nào?
- Một luồng bất đồng bộ đã hoàn tất đến đâu?
- Có đủ bằng chứng để kết luận hay cần điều tra thêm?

Khả năng quan sát không chỉ là có log. Nó là khả năng thu thập những tín hiệu phù hợp để kiểm chứng hành vi và chẩn đoán sai lệch. Log, metric, trace, response, database state và event là các nguồn bằng chứng khác nhau; mỗi nguồn trả lời một nhóm câu hỏi riêng.

Trong chương **Khả năng kiểm thử** của module **VALIDATION_TESTING_FUNDAMENTALS**, bài học này tập trung vào thiết kế hệ thống và test sao cho kết quả, side effect và lỗi có thể quan sát một cách đáng tin cậy, có kiểm soát và có thể truy vết.

Sau bài học, bạn có thể:

1. Giải thích observability và vai trò của nó đối với testability.
2. Phân biệt output, state change, side effect và error.
3. Chọn điểm quan sát phù hợp cho UI, API, database, queue và hệ thống bên ngoài.
4. Thiết kế log, metric, trace và correlation ID hỗ trợ kiểm thử.
5. Kiểm tra cả tác dụng phụ mong đợi lẫn tác dụng phụ không được phép.
6. Quan sát lỗi có cấu trúc và phân biệt lỗi nghiệp vụ, lỗi kỹ thuật, timeout và lỗi hạ tầng.
7. Kiểm thử luồng bất đồng bộ và eventual consistency bằng điều kiện chờ có giới hạn.
8. Thiết kế instrumentation và test seam mà không làm thay đổi hành vi sản phẩm.
9. Bảo vệ dữ liệu nhạy cảm trong log, trace, error message và evidence.
10. Đánh giá một hệ thống có cung cấp đủ bằng chứng để kiểm thử và chẩn đoán hay không.

**Tình huống xuyên suốt (giả định học tập):** ứng dụng đặt phòng có Web UI, Booking API, database, message broker, Calendar Provider và Notification Worker. Tên thành phần, ID và quy tắc trong bài là ví dụ; dự án thực tế phải dùng contract, test basis và chính sách dữ liệu đã được phê duyệt.

## 2. Testability và observability

### 2.1. Khả năng kiểm thử là gì?

**Testability (khả năng kiểm thử)** là mức độ dễ dàng mà một hệ thống hoặc thành phần có thể được thiết lập, kích hoạt, quan sát và đánh giá để xác định nó có đáp ứng yêu cầu hay không.

Một hệ thống dễ kiểm thử thường có:

- Đầu vào và điều kiện ban đầu xác định được.
- Cách kích hoạt hành vi có kiểm soát.
- Kết quả và trạng thái có thể quan sát.
- Lỗi có thể nhận diện và chẩn đoán.
- Dependency có thể thay thế hoặc cô lập khi phù hợp.
- Dữ liệu và môi trường có thể tái tạo.
- Bằng chứng có thể liên kết với test run.

### 2.2. Observability là gì?

**Observability (khả năng quan sát)** là khả năng suy luận về trạng thái và hành vi bên trong của hệ thống thông qua các tín hiệu mà hệ thống phát ra hoặc cung cấp.

Trong kiểm thử, observability giúp trả lời câu hỏi: sau khi kích hoạt một hành vi, ta có thể thu thập đủ dữ liệu để biết điều gì đã xảy ra và vì sao không?

Ví dụ, một API có thể cung cấp:

- HTTP status và response body.
- Error code ổn định.
- Resource ID.
- Correlation ID.
- Trạng thái xử lý hoặc operation ID.
- Trace và metric cho các bước tiếp theo.

Các tín hiệu này giúp test và người điều tra liên kết request với trạng thái và tác dụng phụ sau đó.

### 2.3. Observability khác monitoring

Monitoring thường theo dõi tình trạng hệ thống trong vận hành, như tỷ lệ lỗi, độ trễ và mức sử dụng tài nguyên. Observability là khả năng dùng tín hiệu để hiểu trạng thái và nguyên nhân. Testing sử dụng các khả năng đó để xác minh hành vi theo test basis.

Ba hoạt động có liên quan nhưng không đồng nhất:

| Hoạt động | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Testing | Hành vi có đáp ứng expected không? | Booking chuyển sang Confirmed đúng rule |
| Monitoring | Hệ thống hiện có khỏe không? | Error rate tăng vượt ngưỡng |
| Observability | Vì sao trạng thái đó xảy ra? | Trace cho thấy Calendar Provider timeout |

### 2.4. Observability không thay thế oracle

Một hệ thống có nhiều log và trace nhưng không có expected result rõ ràng vẫn chưa thể tự kết luận đúng/sai. Observability cung cấp actual và bằng chứng; oracle cung cấp căn cứ đánh giá.

Ví dụ: trace cho thấy worker xử lý event trong 800 ms. Muốn kết luận đạt yêu cầu, cần biết SLA hoặc threshold được phê duyệt là bao nhiêu và đo ở điểm nào.

## 3. Bốn loại điều cần quan sát

### 3.1. Output — đầu ra

Output là dữ liệu trực tiếp trả về từ một thao tác:

- API response.
- Nội dung UI.
- Giá trị hàm.
- File export.
- Message response.
- Kết quả truy vấn.

Ví dụ: API trả status 409 và error code ROOM_TIME_CONFLICT khi booking bị chồng lấn.

### 3.2. State change — thay đổi trạng thái

State change cho biết trạng thái của entity hoặc hệ thống trước và sau hành động:

- Booking chuyển từ Pending sang Confirmed.
- User bị khóa sau số lần đăng nhập thất bại theo policy.
- Inventory giảm sau đơn hàng được xác nhận.
- Sync status chuyển sang Failed.
- Permission bị thu hồi.

Không phải mọi state đều nằm trong response. Nếu claim bao gồm persistence hoặc state transition, cần quan sát ở nguồn trạng thái có thẩm quyền.

### 3.3. Side effect — tác dụng phụ

Side effect là tác động phát sinh ngoài giá trị trả về chính:

- Ghi database.
- Publish event.
- Gửi notification.
- Gọi external API.
- Tạo audit record.
- Cập nhật cache hoặc search index.
- Tạo file hoặc job.
- Trừ tiền hoặc thay đổi quota.

Side effect có thể là một phần yêu cầu hoặc một điều cần ngăn chặn. Ví dụ request bị từ chối không được tạo booking Confirmed hoặc gửi notification thành công.

### 3.4. Error — lỗi

Error là tín hiệu cho biết thao tác hoặc một phần xử lý không thể hoàn tất theo đường bình thường. Error có thể là:

- Lỗi validation nghiệp vụ.
- Lỗi authorization.
- Lỗi conflict.
- Timeout.
- Dependency unavailable.
- Database constraint violation.
- Lỗi serialization.
- Lỗi nội bộ không dự kiến.

Cần quan sát đủ loại, mã, bước phát sinh và ngữ cảnh để phân loại. Một thông báo “Something went wrong” không đủ để test contract hoặc chẩn đoán.

### 3.5. Ma trận quan sát

| Nhóm | Câu hỏi | Điểm quan sát có thể dùng |
| --- | --- | --- |
| Output | Hệ thống trả gì? | UI, API, function result |
| State | Dữ liệu cuối ra sao? | Database, read model, state API |
| Side effect | Tác động nào đã xảy ra? | Event, queue, provider, audit |
| Error | Vì sao thao tác không hoàn tất? | Error response, structured log, trace |

Một scenario có thể cần nhiều điểm quan sát. Không nên giả định một response duy nhất chứng minh tất cả.

## 4. Xác định điểm quan sát theo test objective

### 4.1. Bắt đầu từ claim

Trước khi chọn log hay query, hãy viết rõ điều test muốn chứng minh:

- Request tạo booking trả về ID hợp lệ.
- Booking được lưu ở trạng thái Confirmed.
- Notification được tạo đúng một lần.
- Calendar sync thất bại được ghi nhận và có thể retry.
- Viewer không thể đọc dữ liệu tenant khác.
- Request bị từ chối không làm thay đổi state.

Mỗi claim cần một nguồn observation phù hợp. Nếu test chỉ quan sát nơi không trực tiếp chứng minh claim, kết luận có thể quá rộng.

### 4.2. Chọn nguồn có thẩm quyền

Ví dụ:

- UI là nguồn phù hợp khi kiểm tra nội dung người dùng nhìn thấy.
- API response là nguồn phù hợp khi kiểm tra contract của endpoint.
- Database là nguồn phù hợp khi claim bao gồm persistence.
- Event broker là nguồn phù hợp khi claim là event được publish.
- Consumer state hoặc provider sandbox là nguồn phù hợp khi claim là xử lý downstream.
- Audit log là nguồn phù hợp khi kiểm tra truy vết theo policy.

Một nguồn có thể hữu ích cho debug nhưng không phải nguồn authoritative cho assertion.

### 4.3. Tránh quan sát gián tiếp không đủ mạnh

Ví dụ:

- Spinner biến mất không chứng minh job hoàn tất.
- HTTP 202 không chứng minh worker đã xử lý.
- Producer log “published” không chứng minh consumer đã nhận.
- UI hiển thị Confirmed không tự chứng minh database commit.
- Có audit log không chứng minh side effect nghiệp vụ đã thành công.

Hãy xác định đúng mốc mà contract cam kết.

### 4.4. Quan sát trước và sau

Để kiểm tra side effect, thường cần biết baseline:

1. Thu thập trạng thái ban đầu.
2. Thực hiện hành động.
3. Chờ điều kiện xử lý theo contract.
4. Thu thập trạng thái sau.
5. So sánh thay đổi với expected.

Ví dụ, nếu request bị từ chối, cần xác nhận số booking Confirmed trước và sau không đổi, hoặc truy vấn theo một khóa test riêng để xác minh không có record mới.

## 5. Quan sát giao diện người dùng

### 5.1. Nội dung và trạng thái hiển thị

UI test có thể quan sát:

- Text, label và thông báo.
- Trạng thái control: enabled, disabled, selected.
- Điều hướng và URL.
- Dialog, toast và validation message.
- Loading, empty và error state.
- Nội dung hiển thị theo role.
- Accessibility tree hoặc semantic attributes.

### 5.2. Kiểm tra điều người dùng thực sự thấy

Ví dụ:

~~~typescript
await expect(page.getByTestId("booking-status"))
  .toHaveText("Confirmed");

await expect(page.getByRole("alert"))
  .toBeHidden();
~~~

Các assertion này kiểm tra trạng thái UI. Chúng không tự xác minh persistence, notification hoặc Calendar sync.

### 5.3. Tránh phụ thuộc selector mong manh

Selector theo vị trí DOM, CSS class sinh tự động hoặc cấu trúc nội bộ dễ vỡ khi giao diện được refactor. Ưu tiên role, label hoặc test identifier ổn định có chủ đích.

Test identifier nên hỗ trợ automation mà không làm lộ thông tin nội bộ hoặc tạo một API test không được quản trị.

### 5.4. Visual observation

Screenshot và visual comparison hữu ích khi kiểm tra layout, clipping, alignment hoặc nội dung hiển thị. Cần xác định:

- Viewport và device profile.
- Font và browser version.
- Dữ liệu hiển thị.
- Dynamic region được phép thay đổi.
- Tolerance và rubric review.

Pixel difference không tự động là defect nếu thay đổi nằm trong vùng động hoặc dung sai đã thống nhất.

## 6. Quan sát API và contract

### 6.1. Response cần đủ ngữ nghĩa

Một API response tốt cho test nên cung cấp các trường phù hợp contract:

- HTTP status.
- Stable error code hoặc result code.
- Resource ID hoặc operation ID.
- Schema/version.
- Trạng thái nghiệp vụ nếu có thể xác định ngay.
- Correlation ID.
- Retry guidance hoặc status URL nếu contract hỗ trợ.

Không thêm trường chỉ để phục vụ một test nếu nó làm rò rỉ nội bộ hoặc phá contract.

### 6.2. Phân biệt request accepted và operation completed

HTTP 202 thường thể hiện request được chấp nhận xử lý bất đồng bộ. Nó không nhất thiết có nghĩa công việc đã hoàn thành.

Một contract có thể trả operation ID để client truy vấn trạng thái:

~~~text
POST /bookings
Response:
  status: 202
  operationId: OP-TEST-1001

GET /operations/OP-TEST-1001
Response:
  status: Completed
  resourceId: BK-TEST-1001
~~~

Đây là ví dụ khái niệm. Test cần xác định status transition và timeout theo contract thực tế.

### 6.3. Error contract ổn định

Một lỗi nên có:

- HTTP status phù hợp.
- Stable error code.
- Message có thể hiển thị hoặc message key.
- Correlation/request ID.
- Field-level validation detail nếu contract quy định.
- Retryability hoặc remediation hint nếu có.

Không nên để test phụ thuộc vào stack trace hoặc câu chữ nội bộ có thể thay đổi theo phiên bản.

### 6.4. Kiểm tra response và state riêng biệt

Nếu API trả 201, test có thể xác minh request được tạo thành công theo contract. Nếu claim là record đã commit, cần kiểm tra trạng thái authoritative. Nếu claim là event được phát, cần quan sát broker hoặc consumer theo đúng ranh giới.

## 7. Quan sát state và dữ liệu lưu trữ

### 7.1. State transition

Xác định state trước, hành động và state sau:

~~~text
Pending --confirm--> Confirmed
Confirmed --cancel--> Cancelled
Pending --expire--> Expired
~~~

Test cần biết transition nào hợp lệ, điều kiện nào chặn transition và side effect nào đi kèm.

### 7.2. Kiểm tra persistence

Nếu persistence thuộc claim:

- Record có tồn tại không?
- Field quan trọng có đúng không?
- Quan hệ có còn nguyên vẹn không?
- Có duplicate không?
- Transaction rollback có để lại dữ liệu dở dang không?
- Tenant boundary có được giữ không?

### 7.3. Chọn read model phù hợp

Một hệ thống có thể dùng cache hoặc read replica có độ trễ. Nếu test đọc ngay từ read model, có thể thấy dữ liệu cũ dù write đã commit. Hãy xác định contract consistency và nguồn authoritative cho assertion.

### 7.4. Tránh làm test phụ thuộc schema nội bộ

Truy vấn database trực tiếp hữu ích ở integration test, nhưng không nên khiến mọi acceptance test phụ thuộc tên bảng và cột. Chọn điểm quan sát phù hợp với test level và mục tiêu.

### 7.5. Kiểm tra cả điều không được thay đổi

Một hành động có thể phải giữ nguyên các record ngoài phạm vi. Ví dụ hủy một occurrence trong chuỗi định kỳ không được làm thay đổi các occurrence khác nếu contract quy định chỉnh sửa một occurrence.

## 8. Quan sát side effect

### 8.1. Lập danh sách side effect

Trước khi viết test, liệt kê tác động có thể phát sinh:

| Hành động | Side effect mong đợi | Side effect không được phép |
| --- | --- | --- |
| Tạo booking | Lưu booking, publish BookingCreated | Tạo duplicate |
| Hủy booking | Đổi state, ghi audit, giải phóng slot | Gửi notification Confirmed |
| Request bị từ chối | Ghi rejection theo policy | Tạo record nghiệp vụ |
| Retry event | Xử lý idempotent | Gửi notification lặp |
| User bị thu hồi quyền | Từ chối request tiếp theo | Tiếp tục trả dữ liệu tenant |

Ma trận này giúp test không chỉ kiểm tra response mà còn xem xét hậu quả.

### 8.2. Side effect đồng bộ và bất đồng bộ

Side effect đồng bộ có thể xảy ra trước khi response trả về, như transaction database. Side effect bất đồng bộ có thể diễn ra sau response, như publish event và gửi notification.

Test phải phân biệt các mốc:

- Command được nhận.
- Transaction commit.
- Event được publish.
- Consumer nhận event.
- Consumer xử lý xong.
- External provider xác nhận.

Không dùng một mốc thay thế cho mốc khác.

### 8.3. Kiểm tra số lần và tính idempotent

Với retry hoặc message redelivery, cần quan sát số lượng side effect:

- Một command tạo một booking.
- Retry cùng idempotency key không tạo thêm booking.
- Consumer xử lý lại event không gửi duplicate notification nếu contract yêu cầu idempotency.
- Audit ghi nhận số lần và actor theo policy.

### 8.4. Negative side effect

Đôi khi assertion quan trọng nhất là “không xảy ra”:

- Không tạo booking khi authorization thất bại.
- Không phát event Confirmed khi validation fail.
- Không trừ quota khi transaction rollback.
- Không gửi notification khi request bị từ chối.
- Không truy cập tenant khác.

Để chứng minh không xảy ra, cần baseline, thời điểm quan sát và nguồn có thể kiểm tra. Một truy vấn ngay lập tức có thể bỏ lỡ side effect đến trễ.

## 9. Quan sát lỗi và failure

### 9.1. Phân biệt loại lỗi

Một hệ thống có thể phát sinh:

- **Validation error:** input không thỏa quy tắc.
- **Authorization error:** danh tính không có quyền.
- **Conflict:** trạng thái hiện tại không cho phép hành động.
- **Dependency error:** service bên ngoài không khả dụng hoặc trả lỗi.
- **Timeout:** thao tác không hoàn tất trong thời hạn.
- **Infrastructure error:** runner, network hoặc môi trường gặp sự cố.
- **Unexpected error:** lỗi không dự kiến cần điều tra.

Phân loại giúp test chọn expected và người triage xác định owner.

### 9.2. Error code ổn định

Ưu tiên assertion trên error code hoặc loại lỗi thuộc contract thay vì so sánh toàn bộ message:

~~~typescript
expect(response.status).toBe(409);
expect(response.body.code).toBe("ROOM_TIME_CONFLICT");
~~~

Thông báo có thể được dịch, thay đổi cách diễn đạt hoặc bổ sung hướng dẫn. Stable code giúp test ít mong manh hơn.

### 9.3. Error cần có ngữ cảnh chẩn đoán

Một error event hữu ích có thể gồm:

- Error code/type.
- Operation hoặc request ID.
- Component phát sinh.
- Dependency liên quan.
- Thời điểm.
- Retry attempt.
- Result state.
- Correlation ID.
- Build/version.

Chỉ ghi những trường cần thiết. Không đưa token, password hoặc dữ liệu cá nhân vào thông tin chẩn đoán.

### 9.4. Phân biệt lỗi nghiệp vụ và lỗi kỹ thuật

Ví dụ:

- ROOM_TIME_CONFLICT là kết quả nghiệp vụ dự kiến trong scenario overlap.
- Database connection timeout là lỗi kỹ thuật.
- Runner mất kết nối trước khi request được gửi là lỗi hạ tầng test.
- Oracle chưa xác định mốc biên là tình trạng chưa đủ căn cứ.

Không gộp tất cả thành “test failed” mà không có phân loại.

### 9.5. Không nuốt lỗi

Code không nên catch exception rồi chỉ log “failed” và tiếp tục trả success. Nếu có fallback, contract cần mô tả state và kết quả thực tế. Test phải xác minh fallback không che giấu mất dữ liệu hoặc side effect một phần.

## 10. Log, metric và trace cung cấp bằng chứng khác nhau

### 10.1. Structured logs

Log ghi lại sự kiện hoặc thông tin tại một thời điểm. Log có cấu trúc giúp lọc và so sánh:

~~~json
{
  "event": "booking.create.rejected",
  "errorCode": "ROOM_TIME_CONFLICT",
  "bookingRequestId": "REQ-TEST-1001",
  "roomId": "ROOM-A",
  "correlationId": "CORR-TEST-1001",
  "component": "BookingService"
}
~~~

Ví dụ dùng dữ liệu tổng hợp. Log không nên chứa email, token hoặc payload nhạy cảm không cần thiết.

### 10.2. Metrics

Metric đo lường giá trị tổng hợp theo thời gian:

- Request count.
- Error count/rate.
- Latency histogram.
- Queue depth.
- Retry count.
- Worker processing duration.
- Provider success/failure ratio.

Metric hữu ích cho performance/reliability nhưng thường không đủ để điều tra một request riêng. Tránh gắn ID người dùng hoặc giá trị có cardinality cao vào metric label.

### 10.3. Distributed traces

Trace liên kết các bước trong một request hoặc workflow:

- API gateway.
- Booking Service.
- Database.
- Message broker.
- Notification Worker.
- Calendar Provider.

Trace có thể cho thấy bước nào chậm hoặc lỗi. Nhưng trace sampled có thể không tồn tại cho mọi request; test cần biết sampling policy và có thể dùng trace test riêng theo môi trường được kiểm soát.

### 10.4. Event và audit record

Event mô tả sự kiện nghiệp vụ hoặc integration message. Audit record ghi lại hành động cần truy vết theo policy.

Chúng không giống nhau:

- Event thường hỗ trợ giao tiếp giữa thành phần.
- Audit phục vụ trách nhiệm và lịch sử.
- Log phục vụ chẩn đoán.
- Trace liên kết luồng xử lý.
- Metric mô tả xu hướng hoặc số đo tổng hợp.

Một event publish thành công không thay thế audit nếu policy yêu cầu audit riêng.

### 10.5. Kết hợp nhiều tín hiệu

Ví dụ một booking không đồng bộ được:

- API trả 202 và operation ID.
- Trace cho thấy worker gọi Calendar Provider.
- Log ghi dependency timeout.
- Metric tăng số lần retry.
- Booking state chuyển SyncPending hoặc SyncFailed theo contract.
- Audit ghi hành động của actor nếu policy yêu cầu.

Kết hợp tín hiệu cho phép hiểu luồng hơn là chỉ nhìn một dòng log.

## 11. Correlation ID và khả năng truy vết xuyên hệ thống

### 11.1. Vì sao cần correlation ID?

Trong kiến trúc phân tán, một hành động có thể đi qua nhiều service và worker. Correlation ID giúp liên kết các observation thuộc cùng một workflow.

Ví dụ:

~~~text
Request: REQ-TEST-1001
Correlation: CORR-TEST-1001
Booking: BK-TEST-1001
Event: EVT-TEST-1001
Worker run: WRK-TEST-1001
Provider reference: CAL-TEST-1001
~~~

Các ID cần được sinh theo quy ước test và không chứa thông tin cá nhân hoặc secret.

### 11.2. Truyền context qua boundary

Correlation context cần được truyền qua:

- HTTP headers.
- Message metadata.
- Worker context.
- External request metadata nếu provider hỗ trợ.
- Structured log và trace attributes.

Nếu một bước không truyền context, việc nối evidence sẽ khó hơn. Hãy kiểm tra propagation tại các boundary quan trọng.

### 11.3. Không nhầm correlation ID với authorization

Correlation ID giúp truy vết, không phải credential. Không dùng nó để cấp quyền hoặc cho phép truy cập dữ liệu. Nó cũng không nên chứa tenant secret hoặc token.

### 11.4. Tránh ID có thể lộ dữ liệu

Không dùng email, phone hoặc tên người dùng làm correlation ID. Dùng ID ngẫu nhiên hoặc định danh test không thể suy ra thông tin nhạy cảm.

## 12. Quan sát luồng bất đồng bộ và eventual consistency

### 12.1. Xác định các mốc của workflow

Một workflow bất đồng bộ có thể gồm:

1. API nhận command.
2. Operation được tạo.
3. Event được publish.
4. Worker nhận event.
5. Dependency được gọi.
6. Kết quả được lưu.
7. Operation chuyển trạng thái cuối.

Test cần xác định mốc nào thuộc expected của scenario. Không mặc định response ban đầu chứng minh toàn bộ workflow đã xong.

### 12.2. Chờ điều kiện có giới hạn

~~~typescript
await waitUntil(
  async () => {
    const operation = await operations.findById(operationId);
    return operation?.status === "Completed";
  },
  { timeoutMs: 5000, intervalMs: 100 }
);

const finalOperation = await operations.findById(operationId);
expect(finalOperation?.status).toBe("Completed");
~~~

Pseudocode cần timeout dựa trên contract/SLA. Nếu hết thời hạn, test phải báo kết quả phù hợp, không chờ vô hạn hoặc tự động Pass.

### 12.3. Phân biệt trạng thái trung gian và cuối

Ví dụ:

- Pending: đã nhận, chưa xử lý.
- Processing: worker đang xử lý.
- RetryScheduled: sẽ thử lại.
- Completed: hoàn tất theo contract.
- Failed: xử lý không thành công.
- DeadLettered: không thể tiếp tục theo policy.

Tên và semantics phải theo state model thực tế. Test không nên tự tạo state mới bằng suy đoán.

### 12.4. Quan sát duplicate và thứ tự

Khi message có thể được gửi lại, kiểm tra:

- Số lần consumer xử lý.
- Kết quả cuối idempotent.
- Không tạo duplicate entity.
- Event ordering chỉ được kiểm tra nếu contract cam kết.
- Retry không làm mất correlation context.
- Dead-letter hoặc exhausted retry được ghi nhận.

### 12.5. Timeout cần có ý nghĩa

Timeout có thể là:

- Hệ thống vi phạm SLA.
- Dependency không phản hồi.
- Test environment không khả dụng.
- Test chờ sai tín hiệu.
- Trace bị thiếu.

Phân loại theo bằng chứng và contract. Không tăng timeout tùy tiện chỉ để làm test xanh.

## 13. Thiết kế error contract dễ kiểm thử

### 13.1. Error có cấu trúc

Một error response có thể bao gồm:

~~~json
{
  "code": "ROOM_TIME_CONFLICT",
  "message": "The selected room is unavailable for this time range.",
  "correlationId": "CORR-TEST-1001",
  "details": {
    "field": "timeRange"
  }
}
~~~

Đây là cấu trúc minh họa. Contract thực tế cần xác định trường nào được phép trả và thông tin nào không được tiết lộ.

### 13.2. Không lộ implementation detail

Không trả cho client:

- Stack trace.
- SQL query.
- Internal hostnames.
- Secret hoặc token.
- Đường dẫn file nội bộ.
- Thông tin định danh của người khác.
- Chi tiết dependency không cần thiết.

Thông tin kỹ thuật đầy đủ hơn có thể được lưu trong log có kiểm soát, nhưng phải áp dụng chính sách bảo vệ dữ liệu.

### 13.3. Retryable và non-retryable

Nếu contract phân loại lỗi retryable, cần thể hiện rõ:

- Validation error thường không retry nếu input không đổi.
- Authorization error cần sửa quyền hoặc identity.
- Conflict cần thay đổi state/input.
- Temporary dependency failure có thể retry theo policy.
- Timeout cần biết operation có thể đã hoàn tất hay chưa trước khi retry.

Test cần xác minh retry không tạo side effect duplicate.

### 13.4. Error mapping qua nhiều lớp

Một dependency có thể trả lỗi riêng; service cần map thành contract của chính nó. Test có thể xác minh:

- Error gốc được ghi nhận an toàn.
- Client nhận stable error code.
- Sensitive detail không bị trả ra ngoài.
- State cuối đúng.
- Retry hoặc compensation theo policy.

## 14. Instrumentation và thiết kế hỗ trợ kiểm thử

### 14.1. Instrumentation là gì?

Instrumentation là việc thêm khả năng thu thập tín hiệu vào hệ thống:

- Structured logging.
- Metrics.
- Tracing.
- Audit events.
- Diagnostic endpoint được bảo vệ.
- Test hooks hoặc fake clock trong môi trường test.
- Health/readiness signal.
- Operation status endpoint.

Instrumentation cần có mục đích rõ và không làm thay đổi semantics của sản phẩm.

### 14.2. Thiết kế boundary có thể quan sát

Các boundary rõ giúp kiểm tra:

- API request/response.
- Repository write/read.
- Event publish/consume.
- External provider call.
- Notification dispatch.
- Error translation.

Port/interface và dependency injection có thể cho phép test thay thế dependency hoặc thu thập interaction tại đúng boundary.

### 14.3. Test seam

**Test seam** là điểm trong thiết kế cho phép kiểm soát hoặc quan sát hành vi trong test mà không cần sửa logic sản phẩm một cách tùy tiện.

Ví dụ:

- Clock interface để test thời gian.
- Provider interface để dùng sandbox/fake.
- Event publisher interface để quan sát publish.
- Repository abstraction để cô lập unit test.
- Configuration injection để chọn endpoint test.

Test seam phải được quản trị; không tạo endpoint debug công khai hoặc cơ chế bỏ qua authorization.

### 14.4. Pure function và explicit result

Một pure function thường dễ test vì output chỉ phụ thuộc input và không có side effect ẩn. Với thao tác có thể thất bại, explicit result type có thể làm kết quả dễ quan sát:

~~~typescript
type Result<T> =
  | { ok: true; value: T }
  | { ok: false; code: "ROOM_TIME_CONFLICT" | "INVALID_RANGE" };

function validateRange(start: number, end: number): Result<number> {
  if (end <= start) {
    return { ok: false, code: "INVALID_RANGE" };
  }
  return { ok: true, value: end - start };
}
~~~

Đây là một lựa chọn thiết kế, không phải yêu cầu mọi ngôn ngữ phải dùng Result type. Điều quan trọng là outcome có contract rõ và không bị giấu trong side effect không quan sát được.

### 14.5. Không thêm instrumentation làm rò rỉ dữ liệu

Mọi trường log, trace và diagnostic cần được đánh giá theo:

- Mục đích sử dụng.
- Người có quyền đọc.
- Thời hạn lưu.
- Dữ liệu nhạy cảm.
- Chi phí và overhead.
- Khả năng tắt hoặc điều chỉnh theo môi trường.

## 15. Bảo vệ dữ liệu trong observation và evidence

### 15.1. Log không phải nơi lưu mọi thứ

Không ghi đầy đủ:

- Password.
- Access token hoặc refresh token.
- API key/private key.
- Session cookie.
- Nội dung cuộc họp riêng tư.
- Email/phone thật nếu không cần.
- Payload có dữ liệu cá nhân không liên quan.

Ưu tiên redaction, masking hoặc synthetic test data.

### 15.2. Tối thiểu hóa evidence

Lưu những trường đủ để tái hiện và truy vết:

- Test ID/run ID.
- Build/version.
- Environment.
- Correlation ID.
- Resource ID test.
- Expected và actual.
- Timestamp.
- Error code.
- Artifact đã được làm sạch.

Không đính kèm database dump hoặc toàn bộ request body nếu vài field đã đủ.

### 15.3. Phân quyền và retention

Log, trace, screenshot và artifact cũng là dữ liệu cần bảo vệ:

- Chỉ cấp quyền theo nhu cầu.
- Dùng storage được phê duyệt.
- Đặt retention.
- Kiểm soát export/download.
- Thu hồi quyền khi hết nhiệm vụ.
- Xóa theo policy.
- Audit truy cập khi cần.

### 15.4. Dữ liệu test vẫn cần được bảo vệ

Synthetic data giảm rủi ro nhưng không có nghĩa mọi artifact đều công khai. Credential test, topology, hostnames và dữ liệu nội bộ vẫn có thể nhạy cảm.

## 16. Đánh giá observability có đủ cho test không

### 16.1. Ma trận claim và evidence

| Claim | Observation cần có | Assertion hoặc cách đánh giá |
| --- | --- | --- |
| Booking được tạo | API response và state record | Status/ID/state đúng |
| Booking bị overlap từ chối | Error response và state trước/sau | Error code đúng, không tạo record |
| Event được publish | Broker hoặc outbox | Có đúng event theo contract |
| Worker xử lý event | Consumer state/trace | Processing hoàn tất trong SLA |
| Calendar sync thất bại | Provider result, sync state, error | Error được ghi, retry policy đúng |
| Viewer không đọc tenant khác | API response và access evidence | Từ chối, không trả dữ liệu |
| Notification không bị duplicate | Notification records/provider sandbox | Số lượng và idempotency đúng |

### 16.2. Câu hỏi review

- Claim có rõ không?
- Có nguồn observation trực tiếp không?
- Nguồn đó có authoritative cho claim không?
- Có thể liên kết các bước qua correlation ID không?
- Side effect dương và âm có được quan sát không?
- Error có stable code và ngữ cảnh không?
- Async flow có trạng thái trung gian và cuối không?
- Timeout có căn cứ không?
- Evidence có thể tái hiện không?
- Dữ liệu quan sát có được bảo vệ không?

### 16.3. Observability gap

Một observability gap xuất hiện khi test cần kết luận nhưng hệ thống không cung cấp tín hiệu phù hợp.

Ví dụ:

- API trả 202 nhưng không có operation ID hoặc status endpoint.
- Worker lỗi nhưng không có correlation context.
- Event publish không có cách xác nhận hoặc quan sát.
- Side effect không thể truy vấn trong môi trường test.
- Error chỉ trả “Internal Error” và không có ID để tra cứu.
- Không thể phân biệt retry thành công với duplicate processing.

Ghi nhận gap như một vấn đề testability hoặc design improvement. Không giả vờ kết luận dựa trên tín hiệu không đủ.

## 17. Anti-pattern làm giảm khả năng quan sát

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ có log text tự do | Khó lọc và liên kết | Structured log với field ổn định |
| Log không có correlation ID | Không nối được luồng phân tán | Propagate request/trace context |
| Chỉ kiểm tra spinner biến mất | Không chứng minh outcome nghiệp vụ | Quan sát state theo contract |
| Chỉ nhìn API 202 | Nhầm accepted với completed | Theo dõi operation lifecycle |
| Chỉ kiểm tra producer publish | Không biết consumer xử lý | Quan sát consumer hoặc downstream state |
| Error chỉ có message chung | Khó assertion và triage | Stable error code và diagnostic context |
| Nuốt exception rồi trả success | Che giấu lỗi và state không nhất quán | Error mapping minh bạch, assertion |
| Log toàn bộ payload | Rò rỉ dữ liệu nhạy cảm | Redaction và data minimization |
| Dùng metric để điều tra một request | Thiếu chi tiết theo từng operation | Dùng trace/log có kiểm soát |
| Thêm debug endpoint không bảo vệ | Tạo đường truy cập nguy hiểm | Test seam/diagnostic endpoint có authorization |
| Test dựa vào schema nội bộ mọi nơi | Khó refactor và bảo trì | Chọn điểm quan sát theo test level |
| Không có baseline trước hành động | Khó chứng minh side effect không xảy ra | Ghi state trước/sau bằng ID test |

## 18. Bài thực hành: quan sát luồng đặt phòng bị lỗi đồng bộ

### 18.1. Tình huống

Một Employee tạo booking hợp lệ. Booking API trả 202 và operation ID. Worker lưu booking, publish event và gọi Calendar Provider. Provider timeout. Sau đó worker retry; lần thứ hai provider trả thành công. Notification Worker cũng nhận event.

Nhóm cần xác minh:

- Booking được tạo đúng một lần.
- Sync state phản ánh đúng trạng thái cuối.
- Retry không tạo duplicate calendar event.
- Notification chỉ được tạo theo policy.
- Error ban đầu được lưu đủ để chẩn đoán.
- Toàn bộ evidence liên kết được với request ban đầu.

**Nhiệm vụ:**

1. Liệt kê output, state, side effect và error cần quan sát.
2. Chọn nguồn authoritative cho từng claim.
3. Thiết kế correlation ID propagation qua API, queue và worker.
4. Xác định observation nào đồng bộ, observation nào bất đồng bộ.
5. Viết assertion cho booking count và sync state.
6. Thiết kế cách xác minh idempotency sau retry.
7. Xác định timeout và điều kiện chờ theo contract.
8. Chỉ ra thông tin nào phải redacted trong log.
9. Phân loại kết quả nếu trace bị mất nhưng database state đã đúng.
10. Viết báo cáo có giới hạn và nêu observability gap còn lại.

### 18.2. Gợi ý ma trận

| Claim | Nguồn | Evidence |
| --- | --- | --- |
| Request được nhận | Booking API | Status, operation ID |
| Booking được lưu | Database/read model authoritative | Booking ID, state, count |
| Event được publish | Broker/outbox | Event ID, correlation ID |
| Calendar sync hoàn tất | Provider sandbox + sync state | External reference, status |
| Retry không duplicate | Provider record hoặc idempotency key | Count/reference |
| Notification đúng policy | Notification store/provider sandbox | Recipient test ID, event reference |
| Lỗi timeout được truy vết | Structured log/trace | Error code, attempt, correlation |

### 18.3. Tiêu chí tự đánh giá

Bài làm tốt khi:

- Phân biệt accepted, committed, published và processed.
- Mỗi claim có điểm quan sát phù hợp.
- Có baseline để kiểm tra side effect.
- Retry và duplicate được đánh giá theo contract.
- Error có mã và context có thể truy vết.
- Evidence không chứa secret hoặc dữ liệu thật không cần thiết.
- Kết luận nêu rõ giới hạn khi thiếu observation.

## 19. Mẫu hồ sơ sử dụng trong dự án

### 19.1. Observability requirement

~~~text
Feature / component:
Testability claim:
Behavior to observe:
Output source:
State source:
Side effects:
Error conditions:
Correlation context:
Expected / oracle:
Retention and access:
Known gaps:
Owner:
~~~

### 19.2. Side effect inventory

~~~text
Action / command:
Expected state changes:
Expected emitted events:
Expected external calls:
Expected audit records:
Forbidden side effects:
Baseline observation:
Final observation:
Consistency / timeout:
Test ID:
~~~

### 19.3. Error observation record

~~~text
Test ID / run ID:
Operation / correlation ID:
Error code / type:
Component:
Dependency:
Retry attempt:
Expected behavior:
Observed behavior:
Final state:
Sensitive fields redacted:
Evidence:
Classification:
~~~

### 19.4. Observability review checklist

- [ ] Output có thể thu thập tại điểm phù hợp.
- [ ] State authoritative có thể kiểm tra.
- [ ] Side effect dương và âm được xác định.
- [ ] Error có stable code hoặc loại rõ.
- [ ] Correlation ID được truyền qua boundary cần thiết.
- [ ] Async state và timeout có căn cứ.
- [ ] Log, metric, trace có mục đích riêng.
- [ ] Instrumentation không làm thay đổi semantics.
- [ ] Không lộ secret hoặc dữ liệu nhạy cảm.
- [ ] Evidence có run/build/time và có thể truy vết.
- [ ] Observability gap được ghi nhận.

## 20. Tổng kết: điều không nhìn thấy thì khó kiểm chứng đáng tin

Khả năng quan sát là một phần quan trọng của khả năng kiểm thử. Test cần nhìn thấy output, state change, side effect và error ở đúng điểm, đúng thời điểm và từ nguồn phù hợp. Log, metric, trace, response, database và event bổ sung cho nhau; không tín hiệu đơn lẻ nào chứng minh mọi phần của một workflow.

Hãy giữ sáu nguyên tắc:

1. **Bắt đầu từ claim:** xác định hành vi nào cần quan sát trước khi chọn công cụ.
2. **Chọn nguồn authoritative:** UI, API, database, broker hoặc provider tùy theo claim.
3. **Quan sát side effect:** kiểm tra cả điều phải xảy ra và điều không được xảy ra.
4. **Làm rõ lỗi:** stable error code, component, operation và correlation context hỗ trợ assertion và triage.
5. **Theo dõi toàn workflow:** phân biệt accepted, committed, published và processed trong hệ thống bất đồng bộ.
6. **Bảo vệ evidence:** tối thiểu hóa dữ liệu, redaction, phân quyền và retention phù hợp.

Một hệ thống dễ kiểm thử không cần phơi bày mọi chi tiết nội bộ. Nó cần cung cấp đúng tín hiệu để người kiểm thử xác minh hành vi, phân biệt lỗi và giải thích kết luận bằng bằng chứng có thể truy vết.
