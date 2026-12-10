# Phản hồi thành công nhưng dữ liệu thiếu hoặc không hợp lệ

Một dependency có thể trả HTTP 200, gRPC OK hoặc mã kết quả “success” nhưng dữ liệu trả về vẫn thiếu, cũ, sai cấu trúc hoặc không thỏa điều kiện nghiệp vụ. Ứng dụng gọi dependency có thể tin vào mã thành công, tiếp tục xử lý và ghi một kết quả sai vào hệ thống của mình. Đây là dạng lỗi khó phát hiện vì health check vẫn xanh, tỷ lệ lỗi giao thức thấp và request có vẻ hoàn tất bình thường.

Trong kiểm thử độ tin cậy, cần phân biệt **thành công ở tầng giao tiếp** với **thành công về dữ liệu và nghiệp vụ**. Mã phản hồi chỉ cho biết dependency đã xử lý request theo một quy ước giao thức; nó không tự chứng minh payload đầy đủ, đúng phiên bản, đúng đối tượng, đủ mới hoặc nhất quán với source of truth.

Bài kiểm thử cần xác minh ứng dụng nhận diện và xử lý an toàn các phản hồi “thành công nhưng sai nội dung”: từ chối dữ liệu không hợp lệ, không ghi đè dữ liệu tốt bằng dữ liệu thiếu, không đánh dấu nghiệp vụ hoàn tất sớm, có cơ chế retry/reconcile phù hợp và lưu đủ bằng chứng để truy nguyên.

## 1. Phân biệt thành công giao tiếp và thành công nghiệp vụ

Một request có thể đi qua nhiều lớp:

1. Kết nối đến dependency thành công.
2. Dependency nhận và xử lý request.
3. Giao thức trả mã thành công.
4. Payload có thể parse được.
5. Payload đáp ứng schema và hợp đồng API.
6. Dữ liệu đáp ứng invariant nghiệp vụ.
7. Dữ liệu đủ mới và nhất quán với yêu cầu.
8. Ứng dụng mới có thể commit kết quả hoặc báo hoàn tất.

Mỗi lớp cần được kiểm tra riêng. Ví dụ, HTTP 200 với JSON hợp lệ nhưng thiếu accountId đã vượt qua kiểm tra giao thức và cú pháp, nhưng vẫn vi phạm schema/hợp đồng. Một payload đủ trường nhưng chứa số dư âm ngoài miền cho phép có thể vượt schema nhưng vi phạm invariant nghiệp vụ. Một bản ghi đúng schema nhưng thuộc revision cũ có thể không đáp ứng yêu cầu freshness.

Không nên dùng một metric “dependency success rate” làm đại diện cho chất lượng dữ liệu. Cần theo dõi riêng:

- Tỷ lệ phản hồi giao thức thành công.
- Tỷ lệ payload parse được và hợp lệ theo schema.
- Tỷ lệ dữ liệu thỏa invariant nghiệp vụ.
- Tỷ lệ phản hồi đủ mới theo freshness objective.
- Tỷ lệ thao tác đầu cuối hoàn tất đúng và đúng hạn.

## 2. Các dạng phản hồi thành công nhưng dữ liệu có vấn đề

| Dạng phản hồi | Ví dụ | Rủi ro |
| --- | --- | --- |
| Thiếu trường bắt buộc | HTTP 200 nhưng thiếu paymentId | Không thể liên kết kết quả với yêu cầu |
| Giá trị null ngoài hợp đồng | status null trong khi status bắt buộc | Nhánh xử lý có thể dùng mặc định sai hoặc crash |
| Mảng rỗng bất thường | Trả items rỗng dù truy vấn có kết quả đã biết | Ứng dụng hiểu nhầm không có dữ liệu |
| Payload bị cắt cụt | JSON thiếu dấu đóng hoặc danh sách bị ngắt | Parse lỗi hoặc xử lý một phần |
| Giá trị mặc định che lỗi | Dependency thay lỗi đọc bằng balance bằng 0 | Dữ liệu sai bị coi là hợp lệ |
| Schema cũ/mới không tương thích | Enum mới không được client hiểu | Ánh xạ sai hoặc bỏ qua trạng thái |
| Dữ liệu stale | Replica/cache trả revision cũ | Quyết định dựa trên trạng thái lỗi thời |
| Dữ liệu sai đối tượng | Trả đúng cấu trúc nhưng sai tenant hoặc ID | Rò rỉ dữ liệu hoặc cập nhật nhầm |
| Dữ liệu trùng | Danh sách có bản ghi lặp hoặc event bị giao lại | Tính tổng hoặc thực hiện hành động nhiều lần |
| Dữ liệu thiếu một phần | Một trang kết quả hoặc một nhóm field không có | Báo cáo/đối soát không đầy đủ |
| Quan hệ không nhất quán | Child record tham chiếu parent không tồn tại | Vi phạm toàn vẹn tham chiếu |
| Đơn vị/định dạng sai | Số tiền tính bằng đơn vị khác hoặc timestamp sai timezone | Kết quả nghiệp vụ sai dù parse thành công |

Một số dạng là lỗi của dependency, một số do adapter hoặc client diễn giải sai, và một số do hợp đồng giữa hai bên không rõ. Kiểm thử cần ghi đúng nơi phát sinh và nơi phát hiện để tránh quy kết chung chung.

## 3. Xác định hợp đồng dữ liệu trước khi kiểm thử

Trước khi viết test, xác định hợp đồng của dependency:

- Trường bắt buộc và tùy chọn.
- Khác biệt giữa field bị thiếu, null, chuỗi rỗng, số 0 và mảng rỗng.
- Kiểu dữ liệu, miền giá trị và đơn vị.
- Quy tắc định danh, tenant và quyền truy cập.
- Phiên bản schema và quy tắc tương thích.
- Thứ tự, phân trang và tính duy nhất của bản ghi.
- Semantics của not found, no content và kết quả rỗng hợp lệ.
- Freshness, revision, watermark hoặc thời điểm cập nhật.
- Ý nghĩa của mã thành công ở từng endpoint/RPC.

Không tự suy ra rằng một danh sách rỗng là lỗi. Với một truy vấn hợp lệ không có kết quả, items rỗng có thể là phản hồi đúng. Nó chỉ bất thường khi hợp đồng hoặc dữ liệu chuẩn cho biết phải có kết quả. Tương tự, null có thể hợp lệ cho một trường tùy chọn nhưng không hợp lệ cho trường bắt buộc.

### Thiếu field khác với null

Trong JSON, các trường hợp sau không nhất thiết tương đương:

```json
{}
{"status": null}
{"status": ""}
{"status": "ACTIVE"}
```

Client có thể áp dụng default khi field bị thiếu nhưng xử lý khác khi field là null. Một số thư viện deserialize gộp hai trường hợp, số khác giữ khác biệt. Test phải xác minh hành vi thực tế của serializer/deserializer và adapter.

Không dùng giá trị mặc định để che lỗi dữ liệu quan trọng. Nếu dependency không cung cấp currency, không nên tự mặc định thành đơn vị tiền của môi trường nếu hợp đồng không cho phép; điều đó có thể biến thiếu dữ liệu thành một giao dịch sai nhưng có vẻ hợp lệ.

## 4. Xây dựng invariant để kiểm tra nội dung

Schema chỉ xác minh hình dạng dữ liệu. Invariant xác minh các quan hệ và điều kiện phải luôn đúng.

Ví dụ invariant:

- ID trong phản hồi phải khớp ID của request.
- Tenant trong payload phải khớp tenant đã xác thực.
- Mỗi itemId chỉ xuất hiện một lần trong một trang nếu hợp đồng yêu cầu duy nhất.
- totalCount phải nhất quán với phân trang và tập kết quả theo semantics đã định.
- amount phải có đơn vị tiền tệ và nằm trong miền cho phép.
- updatedAt không được cũ hơn freshness limit nếu luồng yêu cầu dữ liệu mới.
- Revision trả về không được thấp hơn revision đã xác nhận trước đó trong cùng luồng.
- Child reference phải trỏ đến parent hợp lệ.
- Trạng thái cuối phải thuộc tập trạng thái hợp lệ và tuân theo state transition.
- Tổng số lượng hoặc tổng tiền phải khớp phép đối soát với source of truth.

Invariant cần được viết thành điều kiện kiểm tra có thể chạy tự động. Ví dụ:

```java
assertEquals(requestedAccountId, response.accountId());
assertNotNull(response.currency());
assertTrue(response.revision() >= lastConfirmedRevision);
assertTrue(response.updatedAt().isAfter(freshnessCutoff));
```

Đây là mã minh họa; cách so sánh revision và timestamp phải theo hợp đồng của hệ thống. Nếu clock giữa các thành phần không đồng bộ, freshness nên dựa trên nguồn thời gian hoặc watermark có thể kiểm chứng thay vì so timestamp tùy tiện.

## 5. Thiết kế test với phản hồi giả lập có kiểm soát

Dependency stub hoặc mock server hữu ích để tạo chính xác phản hồi bất thường khó kích hoạt tự nhiên:

- HTTP 200 với field bắt buộc bị thiếu.
- HTTP 200 với null, giá trị ngoài miền hoặc schema version không hỗ trợ.
- gRPC OK nhưng message thiếu metadata cần thiết.
- Danh sách rỗng hoặc bị cắt trang.
- Payload hợp lệ về cú pháp nhưng sai tenant/ID.
- Revision cũ hoặc timestamp vượt freshness limit.
- Phản hồi giống hệt nhưng được gửi lại nhiều lần.

Stub phải trả đúng nội dung và header mà client thực sự nhận. Không chỉ mock object sau bước deserialize nếu mục tiêu là kiểm tra parser, serializer hoặc adapter HTTP/gRPC.

Một test tích hợp nên xác minh cả:

1. Request được gửi đúng endpoint, identity và tham số.
2. Dependency trả status success cùng payload lỗi đã định.
3. Client parse và validate phản hồi.
4. Ứng dụng không commit dữ liệu không hợp lệ.
5. Hành vi fallback/retry/reconcile tuân theo chính sách.
6. Metric/log/trace ghi nhận đúng loại lỗi dữ liệu.
7. Trạng thái cuối trong source of truth vẫn thỏa invariant.

Khi cần xác minh hành vi của dependency thật, bổ sung test với container hoặc môi trường tích hợp. Stub chứng minh ứng dụng xử lý phản hồi đã định; nó không chứng minh dependency production thực sự có thể phát sinh mọi dạng phản hồi đó.

## 6. Ví dụ: HTTP 200 nhưng thiếu trường bắt buộc

Giả sử dịch vụ đơn hàng gọi một dependency để lấy thông tin thanh toán. Hợp đồng yêu cầu paymentId, orderId, status và currency. Dependency trả:

```json
{
  "orderId": "ORD-1042",
  "status": "SETTLED",
  "currency": "VND"
}
```

HTTP status là 200 và JSON parse thành công, nhưng paymentId bị thiếu. Nếu ứng dụng vẫn đánh dấu đơn hàng đã thanh toán, hệ thống không có khóa tham chiếu để đối soát hoặc hoàn tiền.

Tiêu chí kiểm thử:

- Adapter đánh dấu payload không hợp lệ theo hợp đồng.
- Đơn hàng không chuyển sang trạng thái đã thanh toán chỉ dựa trên payload thiếu.
- Không ghi một payment record với ID giả hoặc giá trị mặc định.
- Request được đưa vào trạng thái cần retry/reconcile theo chính sách.
- Có log/metric cho lỗi contract, kèm correlation ID nhưng không lộ dữ liệu nhạy cảm.
- Khi dependency trả phản hồi hợp lệ sau đó, reconciliation có thể hoàn tất đúng một lần.

Test phải kiểm tra source of truth sau cùng, không chỉ kiểm tra exception được ném ra.

## 7. Ví dụ: phản hồi thành công nhưng stale

Một dịch vụ đọc dữ liệu từ replica hoặc cache. Client đã xác nhận revision 120, nhưng sau một lần ghi mới, dependency trả HTTP 200 với revision 117. Payload đúng schema, ID đúng và giá trị có vẻ hợp lệ, nhưng dữ liệu cũ hơn trạng thái đã biết.

Nếu luồng nghiệp vụ yêu cầu read-your-writes hoặc monotonic reads, revision 117 vi phạm invariant. Ứng dụng cần hành xử theo semantics đã định:

- Retry đọc từ nguồn có consistency mạnh hơn.
- Chờ replica bắt kịp trong một deadline hữu hạn.
- Trả trạng thái tạm thời chưa có dữ liệu mới.
- Dùng revision/watermark để từ chối ghi đè trạng thái mới bằng trạng thái cũ.

Không phải mọi hệ thống đều yêu cầu strong consistency. Nếu eventual consistency được chấp nhận, cần xác định freshness window và cách xử lý trong thời gian hội tụ. Test cần đo cả độ trễ hội tụ và tỷ lệ phản hồi vượt giới hạn.

## 8. Dữ liệu một phần và phân trang

Một phản hồi có thể chứa trang đầu tiên hợp lệ nhưng thiếu trang tiếp theo, hoặc trả nextCursor nhưng client không theo dõi. Nếu ứng dụng coi trang đầu là toàn bộ tập dữ liệu, báo cáo hoặc phép tính có thể thiếu bản ghi.

Các tình huống:

- items có dữ liệu nhưng nextCursor bị thiếu dù còn trang.
- Cursor bị lặp làm client đọc cùng trang nhiều lần.
- Một trang có totalCount không khớp với kết quả.
- Dependency trả HTTP 200 sau khi chỉ xử lý một phần batch.
- Batch response báo thành công tổng thể nhưng một số item có lỗi riêng.
- Một field quan trọng chỉ có ở trang sau hoặc trong metadata bị mất.

Test cần đối chiếu số lượng ID duy nhất, cursor progression, tổng số bản ghi và kết quả nghiệp vụ. Với batch API, phân biệt success toàn batch với success từng item; không bỏ qua partial failure nếu hợp đồng cho phép trả kết quả hỗn hợp.

## 9. Dữ liệu sai đối tượng hoặc sai tenant

Một dependency có thể trả payload đúng schema nhưng sai resource do cache key, routing, authorization context hoặc lỗi mapping. Đây là vấn đề correctness và có thể là vấn đề bảo mật.

Kiểm tra:

- Resource ID trả về khớp ID được yêu cầu.
- Tenant/account/project ID khớp principal đã xác thực.
- Dependency không trả dữ liệu của tenant khác khi cache hoặc connection được tái sử dụng.
- Cache key bao gồm đầy đủ dimension cần thiết.
- Request context không bị dùng lại giữa hai request song song.
- Adapter không tin một ID trong payload nếu chưa xác minh quan hệ với request.

Ví dụ, request lấy account A nhưng dependency trả payload account B với HTTP 200. Client cần từ chối, ghi nhận mismatch và không đưa dữ liệu B vào response cho người gọi A. Test nên chạy song song nhiều tenant để phát hiện lỗi context/cache bị trộn.

## 10. Phản hồi một phần trong chuỗi nhiều dependency

Một request nghiệp vụ có thể gọi nhiều dependency: profile, pricing, inventory và payment. Một số dependency trả thành công, một dependency trả payload thiếu. Nếu ứng dụng ghép dữ liệu một phần mà không đánh dấu, response cuối có thể trông hoàn chỉnh nhưng chứa giá trị mặc định sai.

Thiết kế test theo từng nhánh:

- Tất cả dependency hợp lệ.
- Một dependency trả payload thiếu.
- Một dependency trả stale data.
- Một dependency trả dữ liệu đúng schema nhưng sai ID.
- Hai dependency trả revision không tương thích.
- Một dependency timeout trong khi các dependency khác thành công.
- Dependency phục hồi sau khi request đã hết deadline.

Với mỗi nhánh, định nghĩa trường nào bắt buộc, trường nào có thể degraded, trường nào được cache và trường nào không được suy ra. Nếu sản phẩm cho phép partial response, payload phải biểu đạt rõ phần nào thiếu và người dùng có thể làm gì tiếp theo.

Không biến lỗi dependency thành giá trị giả như 0, false, [] hoặc trạng thái mặc định nếu những giá trị đó có ý nghĩa nghiệp vụ thật. Phải phân biệt “không có dữ liệu” với “không lấy được dữ liệu”.

## 11. Chính sách xử lý dữ liệu không hợp lệ

Hành vi mong đợi phụ thuộc vào mức độ quan trọng và khả năng phục hồi:

| Trường hợp | Hành vi có thể phù hợp | Điều cần tránh |
| --- | --- | --- |
| Thiếu trường bắt buộc | Từ chối payload, không commit, ghi contract error | Tự tạo giá trị giả |
| Trường tùy chọn thiếu | Áp dụng default đã được hợp đồng định nghĩa | Default tùy tiện làm đổi ý nghĩa |
| Dữ liệu stale trong freshness window | Có thể phục vụ nếu hợp đồng cho phép | Gọi stale là fresh |
| Dữ liệu stale vượt giới hạn | Retry nguồn phù hợp hoặc trả trạng thái tạm thời | Chờ vô hạn hoặc ghi đè revision mới |
| Partial batch | Lưu trạng thái từng item và retry item lỗi | Đánh dấu toàn batch thành công |
| Sai tenant/ID | Từ chối và ghi nhận security/correctness event | Trả dữ liệu cho caller |
| Payload không parse được | Cách ly/quarantine, alert và không commit | Retry vô hạn cùng một payload độc hại |

Retry chỉ phù hợp khi lỗi có khả năng tạm thời hoặc dependency có thể trả kết quả đúng sau đó. Payload sai ổn định có thể cần quarantine, dead-letter hoặc manual review. Retry vô hạn một phản hồi sai có thể tạo tải lớn hơn và che mất nguyên nhân.

## 12. Tránh ghi đè dữ liệu tốt bằng dữ liệu thiếu hoặc cũ

Một lỗi phổ biến là adapter nhận phản hồi success rồi ghi toàn bộ object xuống database. Nếu dependency bỏ sót một field, mapper có thể biến field đó thành null hoặc default và ghi đè giá trị hợp lệ trước đó.

Các biện pháp cần kiểm thử:

- Validate payload trước khi bắt đầu transaction ghi.
- Chỉ cập nhật field được xác nhận có mặt theo semantics patch/update.
- Dùng version/revision hoặc optimistic locking để ngăn ghi đè dữ liệu mới bằng dữ liệu cũ.
- Giữ nguyên source of truth khi dependency không cung cấp field bắt buộc.
- Ghi nhận nguồn dữ liệu, revision và thời điểm cập nhật.
- Phân biệt PUT thay thế toàn bộ với PATCH cập nhật một phần.

Ví dụ, nếu phone không xuất hiện trong phản hồi partial update, không tự hiểu là xóa số điện thoại hiện có. Nếu API định nghĩa null là xóa field, cần test riêng trường hợp field vắng mặt và field có null.

## 13. Reconciliation và xử lý kết quả chưa xác định

Khi dependency trả payload thiếu hoặc một phần, ứng dụng có thể không biết thao tác bên ngoài đã hoàn tất đến đâu. Reconciliation cần xác định trạng thái thật từ nguồn có thẩm quyền:

1. Ghi operation ID/idempotency key trước khi gửi thao tác.
2. Lưu request metadata và trạng thái phản hồi.
3. Khi response thiếu hoặc không hợp lệ, đánh dấu kết quả UNKNOWN/PENDING_RECONCILIATION, không đánh dấu thành công.
4. Tra cứu trạng thái bằng operation ID hoặc khóa nghiệp vụ ở endpoint/source of truth.
5. So sánh trạng thái, revision và invariant.
6. Chỉ retry thao tác nếu semantics idempotent hoặc đã xác minh chưa được thực hiện.
7. Commit trạng thái cuối cùng đúng một lần và lưu bằng chứng đối soát.

Không tạo operation ID mới cho mỗi lần retry nếu mục tiêu là tiếp tục cùng một thao tác idempotent. Nếu dependency không hỗ trợ tra cứu trạng thái, phải có quy trình xử lý thủ công hoặc cơ chế bù trừ được thiết kế trước.

## 14. Đo freshness và consistency

Để kiểm tra dữ liệu stale hoặc không nhất quán, cần có một thước đo freshness:

- Source revision hoặc sequence number.
- Event offset/watermark.
- updatedAt có nguồn thời gian rõ.
- Version/ETag.
- Thời điểm commit được xác nhận.
- Thời điểm dữ liệu xuất hiện ở replica/cache/read model.

Có thể đo replication lag hoặc thời gian hội tụ bằng cách ghi mốc commit tại source, sau đó poll read path cho đến khi cùng revision xuất hiện. Polling phải có deadline và backoff; ghi số lần poll, thời gian hội tụ và trường hợp không hội tụ.

Nếu dùng timestamp từ nhiều host, đồng hồ phải đồng bộ và sai số phải được xem xét. Revision/offset đơn điệu thường đáng tin hơn timestamp để xác định thứ tự thay đổi nếu hệ thống cung cấp.

Freshness SLI có thể là tỷ lệ đọc trả revision không cũ hơn giới hạn hoặc phân vị thời gian hội tụ. Định nghĩa rõ request nào được tính, cửa sổ nào được đo và dữ liệu nào được xem là nguồn chuẩn.

## 15. Ma trận test cho phản hồi thành công nhưng dữ liệu sai

| Kịch bản | Phản hồi dependency | Tiêu chí kiểm tra |
| --- | --- | --- |
| Thiếu field bắt buộc | 200, thiếu paymentId | Không commit; ghi contract error |
| Null ngoài hợp đồng | 200, status null | Từ chối hoặc xử lý theo semantics đã định |
| Empty bất thường | 200, items rỗng khi fixture biết có dữ liệu | Không kết luận không có dữ liệu |
| Payload cắt cụt | 200, JSON không hoàn chỉnh | Parse failure được phân loại; không commit |
| Schema version mới | 200, enum chưa hỗ trợ | Không ánh xạ im lặng sang trạng thái sai |
| Stale revision | 200, revision thấp hơn last confirmed | Không ghi đè dữ liệu mới |
| Sai resource | 200, ID khác request | Từ chối và kiểm tra isolation |
| Sai tenant | 200, tenant khác principal | Không trả/ghi dữ liệu chéo tenant |
| Duplicate item | 200, cùng ID lặp lại | Deduplicate hoặc từ chối theo hợp đồng |
| Partial batch | 200, một số item thất bại | Trạng thái từng item được giữ đúng |
| Sai đơn vị | 200, amount/scale sai | Invariant đơn vị và miền giá trị phát hiện |
| Trễ hội tụ | 200, replica chưa có revision mới | Freshness policy được thực thi |
| Retry trả dữ liệu khác | Lần đầu thiếu, lần sau đầy đủ | Reconcile một lần, không tạo tác dụng trùng |

Với mỗi kịch bản, lưu request ID, dependency response, schema version, validation result, trạng thái commit và dữ liệu source of truth sau test.

## 16. Ví dụ test contract với WireMock

WireMock có thể trả một phản hồi HTTP thành công nhưng payload thiếu field để kiểm tra adapter:

```java
stubFor(get(urlEqualTo("/payments/ORD-1042"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "orderId": "ORD-1042",
              "status": "SETTLED",
              "currency": "VND"
            }
            """)));

var result = paymentClient.lookup("ORD-1042");

assertTrue(result.isInvalid());
assertEquals("MISSING_PAYMENT_ID", result.errorCode());
assertFalse(orderRepository.isMarkedPaid("ORD-1042"));
```

Đây là ví dụ minh họa; stubFor, client và repository phải được cấu hình trong test của dự án. Test hoàn chỉnh cần xác minh không có transaction ghi một phần, đồng thời kiểm tra log/metric và hành vi reconciliation. Nếu client chỉ được mock ở cấp object, test sẽ không bao phủ HTTP status, header, body và deserialization.

## 17. Observability cho lỗi dữ liệu

Nếu chỉ ghi HTTP 200, hệ thống giám sát sẽ bỏ qua lỗi dữ liệu. Cần có tín hiệu riêng:

- dependency_response_success_total: phản hồi giao thức thành công.
- dependency_payload_invalid_total: payload vi phạm schema/contract.
- dependency_data_stale_total: dữ liệu vượt freshness limit.
- dependency_partial_result_total: kết quả một phần.
- dependency_reconciliation_pending: số thao tác chờ đối soát.
- dependency_reconciliation_age: tuổi thao tác chưa được giải quyết.
- dependency_revision_lag: độ chênh revision/offset nếu đo được.
- Tỷ lệ nghiệp vụ hoàn tất đúng và đúng hạn.

Tên metric là gợi ý; cần dùng convention của hệ thống. Metric label nên có tập giá trị giới hạn như dependency, endpoint, error class và schema version. Không đưa order ID, user ID hoặc payload value vào label.

Log/trace cần có correlation ID, operation ID, dependency name, response status, validation error code, revision và decision path. Không log token, dữ liệu cá nhân hoặc toàn bộ payload nhạy cảm. Có thể lưu payload đã mask hoặc hash để điều tra nếu chính sách cho phép.

Alert nên phân biệt lỗi giao thức với lỗi chất lượng dữ liệu. Ví dụ, HTTP success rate vẫn cao nhưng payload_invalid_rate tăng hoặc reconciliation age vượt ngưỡng là dấu hiệu cần xử lý.

## 18. Đánh giá ảnh hưởng đến SLI/SLO

Phản hồi success nhưng dữ liệu sai có thể không xuất hiện trong error rate HTTP. Nếu SLI chỉ đo status code, dashboard sẽ đánh giá dịch vụ tốt trong khi nghiệp vụ sai.

Hãy chọn SLI theo kết quả người dùng cần:

- Tỷ lệ thao tác hoàn tất đúng, không chỉ phản hồi 2xx.
- Tỷ lệ dữ liệu đọc thỏa schema và invariant.
- Tỷ lệ response đáp ứng freshness objective.
- Tỷ lệ reconciliation hoàn tất trong deadline.
- Số thao tác bị ghi sai, trùng hoặc không thể đối soát.

Các lỗi correctness nghiêm trọng có thể là hard gate dù tỷ lệ thấp. Ví dụ, một response trả sai tenant hoặc sai số tiền có thể cần fail test ngay cả khi availability SLI đạt. Không bù lỗi integrity bằng latency hoặc throughput tốt.

## 19. Quy trình thực hiện và đối soát

Một quy trình kiểm thử tổng quát:

1. Xác định dependency, endpoint, schema version và source of truth.
2. Chọn invariant, freshness limit và semantics của missing/null/empty.
3. Chuẩn bị fixture có ID và revision biết trước.
4. Cấu hình stub hoặc môi trường dependency để trả phản hồi success nhưng có lỗi dữ liệu.
5. Gửi request qua adapter và luồng nghiệp vụ thực.
6. Thu thập status, body, headers, validation result và trace.
7. Xác minh ứng dụng không commit dữ liệu không hợp lệ hoặc đánh dấu thành công sớm.
8. Kiểm tra fallback, retry, quarantine hoặc reconciliation theo chính sách.
9. Khôi phục phản hồi hợp lệ và xác minh thao tác hoàn tất đúng một lần.
10. Đối chiếu source of truth, queue, audit log và các invariant.
11. Lưu bằng chứng, Run ID, cấu hình và kết luận.

Nên chạy cả test dương với payload hợp lệ để bảo đảm validator không từ chối nhầm dữ liệu đúng. Với test freshness, tạo revision mới ở source rồi điều khiển replica/cache trả revision cũ trước khi trả revision mới. Với test partial batch, theo dõi từng item thay vì chỉ kiểm tra response tổng.

## 20. Tiêu chí pass/fail

Một kịch bản có thể được xem là đạt khi:

- Phản hồi success được kiểm tra schema và invariant trước khi dùng.
- Dữ liệu thiếu, sai đối tượng, stale hoặc một phần được nhận diện theo hợp đồng.
- Không có dữ liệu sai được commit hoặc phát tán như dữ liệu đúng.
- Trạng thái thao tác chưa xác định được giữ rõ và có thể đối soát.
- Retry/fallback có giới hạn, không tạo vòng lặp hoặc tác dụng trùng.
- Dữ liệu hợp lệ sau phục hồi được áp dụng đúng một lần.
- Metric, log và trace phân biệt lỗi giao thức với lỗi dữ liệu.
- SLI correctness/freshness và deadline reconciliation đạt tiêu chí đã định.

Kịch bản fail nếu ứng dụng đánh dấu hoàn tất khi payload thiếu, ghi đè revision mới bằng dữ liệu stale, trả dữ liệu chéo tenant, bỏ qua item lỗi trong batch hoặc tạo tác dụng nghiệp vụ trùng. Kịch bản inconclusive nếu fixture/source of truth hoặc telemetry không đủ để xác định kết quả.

## 21. Những lỗi thường gặp

- Coi HTTP 2xx hoặc gRPC OK là bằng chứng dữ liệu đúng.
- Chỉ validate JSON parse được mà không validate schema/invariant.
- Gộp missing, null, empty và zero thành một trạng thái.
- Dùng default tùy tiện để che field bắt buộc bị thiếu.
- Ghi payload một phần xuống database và ghi đè dữ liệu tốt.
- Không kiểm tra ID/tenant nên chấp nhận dữ liệu sai đối tượng.
- Không đo freshness, revision hoặc replication lag.
- Coi items rỗng luôn là hợp lệ hoặc luôn là lỗi.
- Chỉ kiểm tra response mà không đối soát source of truth.
- Retry vô hạn một payload sai ổn định.
- Tạo operation ID mới khi retry khiến tác dụng bị lặp.
- Chỉ theo dõi status code nên bỏ sót lỗi correctness.
- Không giữ response gốc đã mask và validation error code để điều tra.

## 22. Checklist kiểm thử

- [ ] Hợp đồng xác định rõ field bắt buộc/tùy chọn và semantics missing/null/empty.
- [ ] Schema version, kiểu dữ liệu, đơn vị và miền giá trị được kiểm tra.
- [ ] Invariant ID, tenant, uniqueness, relation và state transition được xác minh.
- [ ] Freshness/revision/watermark có giới hạn và nguồn đo rõ.
- [ ] Có test HTTP/gRPC success với payload thiếu, stale, partial và sai đối tượng.
- [ ] Có test dương với payload hợp lệ.
- [ ] Validation diễn ra trước khi commit hoặc phát tán dữ liệu.
- [ ] Dữ liệu tốt không bị ghi đè bởi payload thiếu hoặc cũ.
- [ ] Partial batch được theo dõi theo từng item.
- [ ] Retry, quarantine và reconciliation có deadline và idempotency.
- [ ] Source of truth được đối soát sau test.
- [ ] Metric/log/trace phân biệt protocol success với data correctness.
- [ ] Không đưa secret hoặc dữ liệu nhạy cảm vào bằng chứng.
- [ ] Kết luận được đối chiếu với SLI/SLO và hard gate integrity.

Một phản hồi thành công chỉ là điểm bắt đầu của kiểm tra, không phải kết luận rằng dữ liệu đáng tin cậy. Khi hợp đồng, schema, invariant, freshness và source of truth được xác minh trước khi commit, ứng dụng có thể phát hiện payload thiếu hoặc sai mà không biến chúng thành trạng thái nghiệp vụ hợp lệ. Kiểm thử cần chứng minh cả khả năng từ chối dữ liệu lỗi lẫn khả năng phục hồi, đối soát và tiếp tục đúng sau khi dependency trả dữ liệu hợp lệ.
