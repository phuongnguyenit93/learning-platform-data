# Phân tích tác động khi yêu cầu, API hoặc mô hình dữ liệu đổi

## Mục tiêu

Một thay đổi nhỏ ở requirement, API hoặc mô hình dữ liệu có thể ảnh hưởng đến nhiều thành phần hơn dự kiến. Việc đổi một field từ tùy chọn thành bắt buộc có thể tác động tới client cũ, mobile app chưa cập nhật, batch job, dữ liệu lịch sử, message consumer và test fixture. Việc đổi ý nghĩa một trạng thái có thể làm sai báo cáo, quyền truy cập, quy trình thanh toán và các integration phụ thuộc vào trạng thái đó.

Phân tích tác động (change impact analysis) giúp xác định những phần có thể bị ảnh hưởng trước khi sửa code hoặc chọn phạm vi kiểm thử. Mục tiêu là lần theo thay đổi từ nguồn đến các dependency, contract, dữ liệu, hành vi và rủi ro; sau đó chọn test case cần chạy, sửa hoặc bổ sung.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này trình bày cách phân tích thay đổi requirement, API và data model; dựng dependency map; kiểm tra tương thích ngược và xuôi; đánh giá tác động tới consumer, event và database; lập kế hoạch migration; chọn regression scope theo rủi ro; duy trì traceability; và ghi nhận bằng chứng để reviewer hiểu vì sao một test cần được giữ, cập nhật hoặc thêm mới.

## 1. Change impact analysis là gì?

Change impact analysis là hoạt động xác định thành phần, hành vi, dữ liệu, người dùng và test có thể bị ảnh hưởng bởi một thay đổi dự kiến hoặc đã thực hiện.

Phân tích tác động không chỉ là tìm nơi có cùng tên field hoặc endpoint. Cần hiểu semantics: ai tạo dữ liệu, ai đọc, ai diễn giải, điều kiện nào phụ thuộc vào nó và side effect nào được kích hoạt.

### 1.1. Các câu hỏi cốt lõi

- Thay đổi bắt đầu từ requirement, API, schema, event hay implementation?
- Hành vi nào được thêm, bỏ hoặc thay đổi?
- Thành phần nào tạo, đọc, lưu, truyền hoặc diễn giải dữ liệu liên quan?
- Contract nào có thể bị phá vỡ?
- Dữ liệu cũ có còn hợp lệ theo rule mới không?
- Consumer cũ và mới có thể cùng tồn tại trong giai đoạn triển khai không?
- Test hiện tại nào trở nên sai, thiếu hoặc dư?
- Rủi ro nào cần regression sâu hơn?

### 1.2. Phạm vi tác động

Một thay đổi có thể ảnh hưởng đến:

- Requirement và acceptance criteria.
- Business rule và state transition.
- API request/response, validation và error contract.
- Database schema, index, constraint và dữ liệu lịch sử.
- Event/message schema và consumer.
- UI, mobile client, SDK và partner integration.
- Batch job, report, analytics và data warehouse.
- Authorization, audit và observability.
- Test data, fixture, mock, contract test và regression suite.
- Deployment, rollback và vận hành.

### 1.3. Phân biệt direct impact và indirect impact

**Direct impact** là thành phần thay đổi trực tiếp hoặc gọi trực tiếp contract đã đổi. Ví dụ endpoint đổi field trong response sẽ tác động tới client parse response đó.

**Indirect impact** xuất hiện qua chuỗi phụ thuộc. Ví dụ field trạng thái được dùng trong report, rule phân quyền và event routing; thay đổi ý nghĩa trạng thái có thể ảnh hưởng cả ba dù các thành phần này không gọi endpoint vừa sửa.

Review chỉ tìm direct reference thường bỏ sót indirect impact.

### 1.4. Phân tích trước và sau thay đổi

Trước thay đổi, xác định baseline: contract, dữ liệu, hành vi và test hiện hành. Sau thay đổi, đối chiếu từng mục để nhận ra:

- Hành vi giữ nguyên.
- Hành vi thay đổi có chủ đích.
- Hành vi bị mất.
- Hành vi mới.
- Hành vi chưa xác định vì requirement còn mơ hồ.

Không coi việc test cũ fail là bằng chứng tự động rằng implementation sai. Cần xác định test đang bảo vệ contract cũ hay đang phát hiện regression ngoài dự kiến.

## 2. Xác định chính xác thay đổi

Phân tích sẽ thiếu hoặc sai nếu mô tả thay đổi chỉ ở mức câu ngắn như “thêm trạng thái mới” hoặc “cập nhật API”.

### 2.1. Viết change statement

Một change statement tốt nêu:

- Đối tượng bị thay đổi.
- Trạng thái hiện tại.
- Trạng thái mới.
- Lý do nghiệp vụ.
- Thời điểm có hiệu lực.
- Actor hoặc consumer liên quan.
- Điều kiện tương thích và migration.
- Hành vi được kỳ vọng giữ nguyên.

Ví dụ:

~~~text
Hiện tại: Order có các trạng thái Pending, Confirmed, Cancelled.
Thay đổi: thêm trạng thái PartiallyRefunded.
Lý do: hỗ trợ hoàn tiền một phần.
Hiệu lực: từ phiên bản API v2.
Tương thích: client v1 tiếp tục nhận nhóm trạng thái cũ theo mapping đã định.
Giữ nguyên: quyền xem đơn và quy tắc capture payment.
~~~

### 2.2. Phân loại loại thay đổi

| Loại | Ví dụ | Câu hỏi tác động |
|---|---|---|
| Additive | Thêm field tùy chọn | Consumer cũ có bỏ qua field lạ không? |
| Breaking | Xóa field hoặc đổi kiểu | Client nào sẽ không parse được? |
| Semantic | Giữ tên nhưng đổi ý nghĩa | Consumer nào diễn giải theo nghĩa cũ? |
| Constraint | Từ tùy chọn thành bắt buộc | Dữ liệu cũ và caller cũ xử lý ra sao? |
| State model | Thêm/bỏ transition | Workflow và report có hiểu state mới không? |
| Persistence | Đổi schema hoặc key | Migration, index và query nào bị ảnh hưởng? |
| Performance | Thêm join hoặc validation | Latency và capacity thay đổi thế nào? |
| Security | Thay policy hoặc scope | Actor nào được phép sau thay đổi? |
| Lifecycle | Đổi expiry hoặc retention | Job, cleanup và dữ liệu lịch sử ra sao? |

Một thay đổi có thể thuộc nhiều loại cùng lúc. Ví dụ đổi field status thành enum mới vừa là semantic change vừa là API/data model change.

### 2.3. Chia thay đổi thành atomic change

Nếu một ticket gồm nhiều thay đổi độc lập, tách chúng thành các change item để dễ lần theo tác động. Ví dụ:

1. Thêm enum PartiallyRefunded.
2. Thêm endpoint refund một phần.
3. Thêm bảng refund transaction.
4. Thay đổi response order.
5. Thêm event RefundRecorded.

Sau đó xác định quan hệ phụ thuộc giữa các item. Không giả định một change item chỉ tác động một file hoặc một service.

### 2.4. Xác định phần không thay đổi

Ghi rõ các contract và invariant phải được giữ nguyên. Đây là cơ sở cho regression test. Ví dụ, thay đổi refund không được làm thay đổi tổng tiền capture, quyền truy cập đơn hoặc hành vi cancel.

## 3. Dựng dependency map

Dependency map thể hiện đường đi của dữ liệu và hành vi giữa các thành phần. Nó giúp tìm impact trực tiếp và gián tiếp.

### 3.1. Các loại quan hệ

- **Calls:** component gọi API hoặc method của component khác.
- **Reads:** component đọc field hoặc record.
- **Writes:** component tạo hoặc cập nhật dữ liệu.
- **Publishes:** component phát event/message.
- **Consumes:** component nhận event/message.
- **Derives:** component tính toán giá trị từ dữ liệu nguồn.
- **Authorizes:** component dùng dữ liệu để quyết định quyền.
- **Displays:** UI hoặc report hiển thị dữ liệu.
- **Schedules:** job hoặc workflow được kích hoạt bởi state/time.

Một dependency map chỉ liệt kê call graph là chưa đủ. Field có thể được dùng qua SQL, mapping, event, query, report hoặc cấu hình mà không có lời gọi trực tiếp.

### 3.2. Bắt đầu từ changed element

Với mỗi changed element, tìm:

1. Nơi khai báo contract hoặc schema.
2. Nơi tạo giá trị.
3. Nơi đọc hoặc parse giá trị.
4. Nơi biến đổi hoặc map giá trị.
5. Nơi lưu trữ.
6. Nơi phát hoặc tiêu thụ event.
7. Nơi hiển thị hoặc tổng hợp.
8. Test và fixture sử dụng element đó.

### 3.3. Đồ thị phụ thuộc

Ví dụ thay đổi order status:

~~~text
Order API
   |
   v
Order Application Service
   |
   +----> Order Database
   |
   +----> OrderChanged Event
              |
              +----> Notification Consumer
              |
              +----> Analytics Consumer
              |
              +----> Search Indexer
   |
   +----> Order Read API
              |
              +----> Web UI
              +----> Mobile App
              +----> Partner Client
~~~

Nếu thêm status mới, tất cả node có thể cần được đánh giá. Không phải node nào cũng cần sửa, nhưng cần có lý do để loại khỏi scope.

### 3.4. Ghi độ tin cậy của dependency

Phân biệt:

- **Confirmed:** có bằng chứng code, contract hoặc data flow xác nhận.
- **Likely:** có dấu hiệu sử dụng nhưng chưa kiểm chứng.
- **Unknown:** chưa tìm đủ thông tin.
- **Not affected:** đã kiểm tra và có lý do loại trừ.

Không đánh dấu Not affected chỉ vì chưa tìm thấy reference.

### 3.5. Phân biệt dependency compile-time và runtime

Compile-time reference có thể tìm bằng IDE hoặc code search. Runtime dependency có thể được tạo qua config, service discovery, message broker, SQL view, plugin hoặc data pipeline. Phân tích phải xét cả hai.

### 3.6. Xác nhận với owner

Với consumer hoặc partner ngoài quyền kiểm soát, dependency map cần ghi owner, phiên bản, cách liên hệ và trạng thái xác nhận. Không giả định mọi consumer đều nâng cấp cùng thời điểm.

## 4. Phân tích tác động khi requirement đổi

Requirement change có thể làm thay đổi expected behavior dù API và schema không đổi.

### 4.1. So sánh rule cũ và mới

Viết rule cũ và rule mới thành điều kiện rõ ràng. Xác định:

- Điều kiện mới được thêm.
- Điều kiện bị bỏ.
- Toán tử đổi từ lớn hơn sang lớn hơn hoặc bằng.
- Thứ tự ưu tiên đổi.
- Default behavior đổi.
- Exception hoặc override mới.
- Actor và state được phép thay đổi.

### 4.2. Phân tích hành vi theo scenario

Liệt kê scenario hiện tại và scenario mới. Với từng scenario, ghi expected result trước và sau thay đổi. Điều này phát hiện trường hợp hành vi thay đổi ngoài dự kiến.

### 4.3. Rà lại equivalence partition

Requirement mới có thể làm một lớp cũ cần tách hoặc gộp:

- Một lớp hợp lệ cũ trở thành hai lớp có policy khác nhau.
- Một lớp invalid mới xuất hiện.
- Một giá trị đặc biệt được hỗ trợ.
- Một default cũ bị loại bỏ.

Sau khi partition thay đổi, rà lại test representative và boundary.

### 4.4. Rà decision table

Thêm điều kiện mới có thể nhân số rule. Cập nhật decision table, loại combination impossible có căn cứ, rồi xác định rule nào mới hoặc đổi expected action.

### 4.5. Rà state transition

Nếu requirement đổi vòng đời entity, kiểm tra:

- State mới.
- Transition mới hoặc bị cấm.
- Actor được phép transition.
- Điều kiện trước/sau transition.
- Side effect và event.
- Idempotency, retry và concurrent command.
- State cũ được diễn giải ra sao.

### 4.6. Kiểm tra acceptance criteria cũ

Không bỏ acceptance criteria cũ chỉ vì story mới thay thế một phần. Xác định tiêu chí nào vẫn có hiệu lực, tiêu chí nào bị thay thế và tiêu chí nào cần sửa.

## 5. Phân tích tác động khi API đổi

API là contract giữa provider và consumer. Tác động phải được đánh giá từ cả hai phía.

### 5.1. Các phần của API contract

- Method và path.
- Request field, type, format và required/optional.
- Response field, type, nullability và default.
- Status code và error schema.
- Header, authentication và authorization.
- Pagination, sorting và filtering.
- Idempotency và retry semantics.
- Ordering, consistency và timeout.
- Rate limit và quota.
- Versioning và deprecation policy.

### 5.2. Additive change không luôn an toàn

Thêm field response thường tương thích với consumer bỏ qua field lạ. Nhưng một số client dùng strict schema validation hoặc deserialize enum theo danh sách cố định có thể fail khi gặp giá trị mới.

Thêm enum value có thể là breaking change với client generated code hoặc switch statement không có default.

Thêm field request bắt buộc là breaking change với caller cũ chưa gửi field đó.

### 5.3. Breaking change phổ biến

- Xóa hoặc đổi tên field.
- Đổi type, format hoặc precision.
- Đổi nullable thành non-nullable.
- Đổi optional thành required.
- Đổi semantics nhưng giữ tên.
- Đổi status code hoặc error code.
- Đổi pagination hoặc ordering.
- Đổi authentication scope.
- Đổi default hoặc validation constraint.

### 5.4. Kiểm tra consumer/provider

Với mỗi consumer, xác định:

- Phiên bản đang dùng.
- Field hoặc operation được tiêu thụ.
- Cách parse unknown field/enum.
- Hành vi khi field thiếu hoặc null.
- Retry và timeout policy.
- Khả năng triển khai đồng thời nhiều phiên bản.

Provider test có thể pass nhưng consumer vẫn fail nếu client deserialize không tương thích.

### 5.5. Contract test

Dùng provider contract test để xác minh response và semantics do provider công bố. Dùng consumer-driven contract test khi consumer có kỳ vọng cụ thể cần bảo vệ.

Contract test cần kiểm tra đúng phần consumer sử dụng, không khóa toàn bộ response vào các metadata không ổn định. Đồng thời phải có integration test cho hành vi không thể chứng minh chỉ bằng schema.

### 5.6. Versioning và deprecation

Nếu breaking change không thể tránh:

- Tạo version mới hoặc cơ chế compatibility được thống nhất.
- Công bố thời điểm deprecation.
- Xác định thời gian hỗ trợ song song.
- Theo dõi consumer còn dùng version cũ.
- Có kế hoạch ngừng hỗ trợ và rollback.

Không xóa version cũ chỉ vì provider đã deploy version mới.

### 5.7. API compatibility test matrix

| Provider | Consumer | Mục tiêu |
|---|---|---|
| Cũ | Cũ | Baseline |
| Mới | Cũ | Kiểm tra backward compatibility |
| Cũ | Mới | Kiểm tra forward compatibility nếu cần |
| Mới | Mới | Kiểm tra contract mới |

Không phải hệ thống nào cũng cần mọi ô. Chọn theo deployment order và khả năng hai phiên bản cùng tồn tại.

## 6. Phân tích tác động khi mô hình dữ liệu đổi

Data model change có thể tác động đến dữ liệu hiện tại, query, index, report, event và consumer.

### 6.1. Các dạng thay đổi schema

- Thêm hoặc xóa table/collection.
- Thêm, xóa hoặc đổi tên column/field.
- Đổi data type hoặc precision.
- Đổi nullability/default.
- Thêm unique, foreign key hoặc check constraint.
- Đổi primary key hoặc relationship.
- Tách/ghép entity.
- Chuẩn hóa hoặc phi chuẩn hóa dữ liệu.
- Đổi enum hoặc state representation.

### 6.2. Tác động tới dữ liệu hiện có

Với mỗi thay đổi, hỏi:

- Record cũ có giá trị cho field mới không?
- Default có đúng về mặt nghiệp vụ không?
- Có cần backfill không?
- Dữ liệu nào vi phạm constraint mới?
- Có duplicate key hoặc orphan record không?
- Dữ liệu lịch sử có cần giữ semantics cũ?
- Migration có thể chạy nhiều lần an toàn không?

### 6.3. Null, missing và default

Ba trạng thái này không luôn tương đương:

- Null: field tồn tại nhưng không có giá trị.
- Missing: field không được lưu hoặc không có trong payload.
- Default: hệ thống gán giá trị theo rule.

Khi thêm field, cần xác định record cũ được đọc như thế nào và writer mới có ghi giá trị không. Nếu null mang nghĩa “chưa biết” còn default mang nghĩa “đã xác nhận”, không được gộp chúng.

### 6.4. Type và precision

Đổi integer sang decimal có thể ảnh hưởng rounding, sorting, index và client parser. Đổi timestamp sang date có thể mất timezone hoặc độ chính xác. Đổi string enum thành numeric code có thể ảnh hưởng event, report và export.

Test cần kiểm tra dữ liệu ở biên, dữ liệu lớn, dữ liệu null và mapping giữa representation cũ/mới.

### 6.5. Constraint và index

Thêm unique constraint có thể làm migration fail nếu dữ liệu hiện tại có duplicate. Thêm index có thể cải thiện query nhưng làm tăng write cost và storage. Đổi foreign key có thể ảnh hưởng thứ tự migration và cleanup.

Không chỉ test migration chạy thành công; cần xác minh invariant dữ liệu sau migration và hiệu năng của query quan trọng.

### 6.6. Query và derived data

Rà các nơi dùng:

- Join và filter.
- View và stored procedure.
- ORM mapping.
- Search index.
- Cache key/value.
- Materialized view.
- Report và analytics pipeline.
- Export/import và data warehouse.

Đổi schema nhưng quên query hoặc mapping có thể làm response thiếu dữ liệu dù migration thành công.

## 7. Migration và triển khai tương thích

Trong hệ thống đang chạy, application version và schema version có thể không thay đổi cùng lúc. Thiết kế migration cần tính đến giai đoạn chuyển tiếp.

### 7.1. Expand-and-contract

Một chiến lược phổ biến:

1. **Expand:** thêm field/table mới theo cách tương thích với code cũ.
2. **Dual-read hoặc dual-write có kiểm soát:** chuyển dần logic sang representation mới.
3. **Backfill:** chuyển dữ liệu lịch sử.
4. **Verify:** so sánh dữ liệu cũ/mới và kiểm tra invariant.
5. **Switch:** chuyển consumer sang representation mới.
6. **Contract:** chỉ xóa field cũ khi không còn consumer và rollback path phù hợp.

Không phải migration nào cũng cần dual-write. Nếu dùng, phải xử lý consistency, retry và idempotency.

### 7.2. Backfill

Backfill cần xác định:

- Tập record mục tiêu.
- Cách chia batch.
- Thứ tự và checkpoint.
- Retry và resume.
- Xử lý record thay đổi đồng thời.
- Cách tránh ghi đè update mới.
- Cách đo tiến độ và phát hiện lỗi.

Test backfill trên snapshot dữ liệu đại diện và cả trường hợp dữ liệu bất thường.

### 7.3. Idempotency của migration

Nếu migration được retry, nó không nên tạo duplicate hoặc làm hỏng dữ liệu. Test chạy lại migration theo contract, kiểm tra checkpoint và xử lý partial failure.

### 7.4. Rollback

Không phải mọi migration đều có thể đảo ngược. Nếu rollback schema không an toàn, cần forward-fix hoặc backup/restore plan. Test phải xác định:

- Có thể rollback app version không?
- Schema mới có còn tương thích app cũ không?
- Dữ liệu đã backfill có thể chuyển ngược không?
- Có mất thông tin khi chuyển ngược không?
- Ai quyết định dừng hoặc tiếp tục migration?

### 7.5. Migration test matrix

| Schema | Application | Kịch bản |
|---|---|---|
| Cũ | Cũ | Baseline trước triển khai |
| Mở rộng | Cũ | Code cũ chạy với schema mới |
| Mở rộng | Mới | Code mới đọc/ghi schema mới |
| Đã backfill | Mới | Dữ liệu cũ đã chuyển |
| Contracted | Mới | Chỉ sau khi consumer cũ được loại bỏ |

Chỉ chạy combination phù hợp với chiến lược deploy. Ghi rõ combination nào không được hỗ trợ.

## 8. Phân tích tác động tới event và message

Event là contract bất đồng bộ giữa producer và consumer. Một thay đổi schema hoặc semantics có thể làm consumer cũ bỏ qua, parse sai hoặc xử lý sai dữ liệu.

### 8.1. Các phần của event contract

- Event type và version.
- Event ID và aggregate/entity ID.
- Timestamp và ordering semantics.
- Required/optional field.
- Type, format, nullability và default.
- Ý nghĩa nghiệp vụ của từng field.
- Partition key và routing key.
- Delivery semantics: at-most-once, at-least-once hoặc cơ chế tương đương.
- Retry, dead-letter và idempotency.

### 8.2. Thêm field hoặc enum mới

Thêm field optional có thể an toàn với consumer bỏ qua field không biết. Nhưng consumer dùng schema strict hoặc generated class có thể từ chối payload mới.

Thêm enum value thường rủi ro hơn một field bổ sung. Consumer có switch exhaustive, parser strict hoặc mapping database cố định có thể fail khi gặp value mới.

### 8.3. Đổi semantics

Giữ nguyên tên event hoặc field nhưng đổi ý nghĩa có thể nguy hiểm hơn đổi tên. Ví dụ trường amount trước đây là tổng trước thuế, sau thay đổi lại là tổng sau thuế. Schema validation vẫn pass nhưng consumer tính toán sai.

Mọi semantic change cần được mô tả trong contract, versioning và consumer impact review.

### 8.4. Ordering và duplicate

Nếu thay đổi làm phát nhiều event hơn, đổi partition key hoặc thêm consumer, kiểm tra:

- Consumer có giả định thứ tự toàn cục hay theo aggregate?
- Có thể nhận duplicate không?
- Có event đến muộn sau event mới hơn không?
- Consumer có xử lý event replay không?
- State update có idempotent không?

Không assert ordering nếu broker/contract không cam kết. Khi ordering là yêu cầu, xác định scope ordering và key cụ thể.

### 8.5. Event compatibility test

Test nên bao gồm:

- Producer phát payload theo schema mới.
- Consumer cũ xử lý payload mới theo compatibility policy.
- Consumer mới xử lý event lịch sử.
- Unknown field/enum được xử lý theo contract.
- Duplicate/replay không tạo side effect trùng.
- Event thiếu field bắt buộc bị từ chối hoặc đưa vào dead-letter theo policy.

### 8.6. Replay và dữ liệu lịch sử

Consumer mới có thể phải đọc event được phát từ nhiều tháng trước. Test fixture nên bao gồm event version cũ, field thiếu, enum cũ và timestamp theo format cũ. Đừng chỉ kiểm tra event mới được tạo sau deploy.

## 9. Phân tích tác động tới consumer và tích hợp ngoài

Không phải consumer nào cũng nằm trong cùng repository hoặc được deploy cùng lúc.

### 9.1. Lập consumer inventory

Với mỗi consumer, ghi:

- Tên hệ thống hoặc ứng dụng.
- Owner và kênh xác nhận.
- Contract/version đang dùng.
- Field, endpoint, event hoặc table được tiêu thụ.
- Tần suất sử dụng và mức độ quan trọng.
- Release cadence.
- Cách phát hiện lỗi tương thích.
- Kế hoạch nâng cấp.

### 9.2. Consumer nội bộ

Có thể tìm reference trong source, config, schema registry và pipeline. Nhưng vẫn cần xác nhận runtime path, feature flag và phiên bản đang deploy.

### 9.3. Consumer bên ngoài

Partner, mobile client và integration khách hàng có thể cập nhật chậm. Cần compatibility window, deprecation notice, version support và telemetry usage.

Không giả định client cập nhật ngay sau khi server deploy.

### 9.4. Consumer ẩn

Các consumer dễ bị bỏ sót:

- Data warehouse ingestion.
- Scheduled report.
- BI dashboard.
- Export job.
- Webhook subscriber.
- Search indexer.
- Notification service.
- Support/admin tooling.
- Script vận hành và data repair.

Tìm cả config, topic subscription, SQL view và tài liệu vận hành.

### 9.5. Kiểm tra consumer contract thực tế

Nếu consumer chỉ dùng một subset của response, ghi subset đó. Nếu consumer dùng field qua mapping hoặc transform, lần theo đến nơi sử dụng cuối. Một field có thể không được hiển thị nhưng vẫn điều khiển filter, permission hoặc billing.

## 10. Tác động tới test suite

Sau khi xác định dependency, cần biến impact map thành kế hoạch test cụ thể.

### 10.1. Phân loại test theo trạng thái thay đổi

Với mỗi test hiện có, chọn một trạng thái:

- **Keep:** requirement và behavior được bảo toàn; test vẫn hợp lệ.
- **Update:** expected result, fixture hoặc contract đã đổi có chủ đích.
- **Add:** cần test cho behavior mới hoặc risk mới.
- **Retire:** test bảo vệ behavior đã bị loại bỏ và không còn requirement thay thế.
- **Investigate:** chưa đủ bằng chứng để quyết định.

Không xóa test cũ chỉ vì nó fail sau thay đổi. Trước hết xác định nó là regression hay assertion đang mô tả contract cũ.

### 10.2. Phân loại theo test level

| Test level | Tác động cần xem xét |
|---|---|
| Unit | Rule, branch, default, type conversion và boundary |
| Component | Contract nội bộ, mapping và side effect |
| API | Request/response, validation, status, auth và compatibility |
| Contract | Consumer/provider expectations và schema version |
| Integration | Database, broker, cache, external provider |
| Migration | Schema, backfill, idempotency và rollback |
| End-to-end | Hành trình người dùng và trạng thái hiển thị |
| Performance | Query, payload, serialization, latency và capacity |
| Security | Permission, data exposure, tenant boundary và audit |

### 10.3. Cập nhật test data và fixture

Data model đổi thường làm fixture cũ thiếu field hoặc tạo state không còn hợp lệ. Kiểm tra:

- Factory và builder.
- Seed data.
- Snapshot và golden file.
- Mock response.
- Contract fixture.
- Historical event fixture.
- Test database migration.

Không chỉ sửa fixture để test pass; xác minh default mới đúng semantics và không che mất trường hợp field thiếu.

### 10.4. Kiểm tra assertion bị lỗi thời

Assertion có thể cần cập nhật nếu:

- Response field đổi.
- Error code được phân loại lại.
- State transition mới thay đổi expected sequence.
- Event được version hóa.
- Giá trị được làm tròn hoặc normalize khác.
- Side effect được tách thành async job.

Giữ assertion cho invariant không đổi ngay cả khi expected detail khác.

### 10.5. Kiểm tra test double

Mock hoặc fake có thể tiếp tục trả schema cũ, khiến unit test pass trong khi integration fail. Rà:

- Mock response có cập nhật contract không?
- Fake repository có mô phỏng null/default mới không?
- Stub event có đúng version không?
- Contract test có kiểm tra provider thật không?
- Mock có che mất logic mới không?

### 10.6. Kiểm tra test đang chạy

Xác minh test được discover và thực thi trong pipeline phù hợp. Test bị skip, quarantine hoặc chỉ chạy thủ công cần được ghi riêng trong coverage. Test tồn tại trong source nhưng không chạy không phải bằng chứng regression.

## 11. Chọn regression scope theo impact và risk

Không phải mọi thay đổi đều cần chạy toàn bộ test suite, nhưng phạm vi hẹp phải có lý do và bằng chứng.

### 11.1. Ba vòng regression

**Focused regression**

- Test trực tiếp cho changed element.
- Test boundary và partition liên quan.
- Contract test của provider/consumer gần nhất.
- Test lỗi đã từng xảy ra ở cùng khu vực.

**Dependency regression**

- Test các component đọc/ghi changed element.
- Test event consumer, query, report và workflow liên quan.
- Test migration và dữ liệu lịch sử.
- Test permission hoặc side effect phụ thuộc.

**Broad regression**

- Hành trình end-to-end quan trọng.
- Các module dùng chung contract hoặc data model.
- Test tích hợp có rủi ro lan rộng.
- Performance, security hoặc resilience nếu thay đổi có thể tác động.

### 11.2. Khi nào cần broad regression?

- Shared schema hoặc common API được nhiều consumer dùng.
- Thay đổi semantics của enum/state.
- Migration lớn hoặc data backfill.
- Thay đổi authentication/authorization.
- Thay đổi transaction, idempotency hoặc event ordering.
- Dependency graph có nhiều unknown.
- Defect history cho thấy tác động thường lan rộng.

### 11.3. Khi nào focused regression có thể đủ?

- Thay đổi được cô lập ở một component.
- Contract không đổi và dependency map đã được xác nhận.
- Test liên quan có độ tin cậy cao.
- Không có data migration hoặc consumer ngoài.
- Rủi ro gián tiếp thấp và có monitoring/rollback phù hợp.

### 11.4. Risk score

Có thể dùng thang điểm nội bộ cho:

- Impact nếu lỗi xảy ra.
- Likelihood của lỗi.
- Khó khăn phát hiện trước production.
- Mức độ lan truyền qua dependency.
- Khó khăn rollback hoặc phục hồi.

Ví dụ thang 1-5, điểm tổng có thể là tích impact, likelihood và propagation. Công thức chỉ là cách ưu tiên, không thay thế đánh giá chuyên môn. Ghi rõ tiêu chí và ngưỡng phân loại.

### 11.5. Không dùng change size làm đại diện cho risk

Một thay đổi một dòng trong shared enum có thể ảnh hưởng hàng chục consumer. Một thay đổi lớn trong component cô lập có thể có blast radius thấp. Ưu tiên theo semantics và dependency, không chỉ số file hoặc số dòng.

## 12. Traceability từ change tới test

Traceability giúp reviewer biết vì sao test nằm trong regression scope và điều gì sẽ mất nếu test bị bỏ.

### 12.1. Chuỗi truy vết

Một chuỗi đầy đủ có thể là:

~~~text
Change ID
   |
   v
Requirement / API / Schema element
   |
   v
Affected component and consumer
   |
   v
Risk / invariant / contract
   |
   v
Test case and assertion
   |
   v
Execution evidence
~~~

### 12.2. Change-to-test matrix

| Change item | Affected element | Dependency | Risk | Test ID | Action |
|---|---|---|---|---|---|
| CHG-01 | Order.status | Order API | Enum compatibility | API-COMP-04 | Add |
| CHG-01 | OrderChanged event | Analytics consumer | Unknown status | EVT-OLD-02 | Add |
| CHG-02 | orders.refund_total | Refund repository | Backfill accuracy | MIG-REF-03 | Add |
| CHG-02 | Order detail UI | Web client | Display wrong amount | UI-ORD-11 | Update |

ID và dữ liệu trong bảng là minh họa. Dự án thực tế cần dùng ID và owner thật.

### 12.3. Truy vết hai chiều

- Từ change, tìm mọi risk và test liên quan.
- Từ test, xác định change hoặc requirement mà nó bảo vệ.
- Từ consumer, xác định contract và version.
- Từ data field, xác định writer, reader và derived output.

Nếu một test không có liên kết, xác định nó là test nền tảng dùng chung hay test đã lỗi thời.

### 12.4. Lưu bằng chứng

Bằng chứng có thể gồm:

- Link requirement/change request.
- API schema diff.
- Migration plan và validation result.
- Consumer inventory.
- Test run và artifact.
- Query kiểm tra dữ liệu.
- Approval hoặc compatibility confirmation.

Không chỉ ghi “đã review”. Ghi ai/điều gì đã được kiểm tra và kết quả.

## 13. Ví dụ xuyên suốt: thêm trạng thái hoàn tiền một phần

Giả sử Order hiện có Pending, Confirmed, Cancelled và Refunded. Yêu cầu mới cho phép hoàn tiền một phần nhiều lần, vì vậy thêm PartiallyRefunded.

### 13.1. Xác định thay đổi

- Thêm state PartiallyRefunded.
- Thêm refund amount và remaining refundable amount.
- Thêm endpoint tạo refund.
- Phát event RefundRecorded.
- Cập nhật UI và report.

Invariant cần giữ:

- Tổng refund không vượt tổng amount đã capture.
- Không refund một đơn đã bị void.
- Mỗi refund transaction chỉ được ghi nhận một lần.
- Remaining refundable amount không âm.
- Quyền refund phụ thuộc actor và trạng thái đơn.

### 13.2. Dependency map

| Thành phần | Tác động cần xem xét |
|---|---|
| Refund API | Validation amount, auth, idempotency |
| Order service | State transition và remaining amount |
| Payment provider adapter | Refund request và provider result |
| Database | Refund ledger, amount và constraint |
| Event publisher | RefundRecorded schema |
| Analytics | Tổng hợp gross/net/refund |
| Notification | Nội dung thông báo refund |
| Web/mobile | Hiển thị state và số tiền còn lại |
| Support tooling | Tra cứu refund transaction |

### 13.3. Partition và boundary

Các lớp amount:

- Null hoặc thiếu.
- Zero.
- Âm.
- Nhỏ hơn remaining amount.
- Bằng remaining amount.
- Lớn hơn remaining amount.
- Precision vượt đơn vị tiền hỗ trợ.

Biên:

- Remaining amount - 0,01.
- Remaining amount.
- Remaining amount + 0,01.

Các giá trị phải phù hợp currency precision và rounding contract.

### 13.4. State transition

| State hiện tại | Action | Expected state |
|---|---|---|
| Confirmed | Refund nhỏ hơn captured amount | PartiallyRefunded |
| PartiallyRefunded | Refund phần còn lại | Refunded |
| Refunded | Refund thêm | Rejected |
| Cancelled | Refund | Theo policy, thường rejected |
| Pending | Refund | Rejected nếu chưa capture |

Test cả transition hợp lệ và không hợp lệ, đồng thời xác minh event và ledger.

### 13.5. API compatibility

Client cũ có thể chỉ hiểu enum Refunded. Cần xác định:

- API v1 map PartiallyRefunded thành state nào?
- Client v1 có thể bỏ qua unknown enum không?
- API v2 trả state mới như thế nào?
- Report và partner integration có dùng exhaustive enum không?
- Có cần versioned endpoint hoặc field mới không?

Không tự map PartiallyRefunded thành Refunded nếu điều đó làm client nghĩ tiền đã hoàn đủ.

### 13.6. Migration

Nếu thêm refund ledger:

- Tạo table và index.
- Giữ dữ liệu order cũ.
- Backfill refund_total cho đơn đã hoàn tiền trước đây nếu nguồn dữ liệu đủ tin cậy.
- So sánh tổng refund giữa ledger và dữ liệu lịch sử.
- Kiểm tra duplicate transaction.
- Xác minh app cũ vẫn hoạt động trong giai đoạn expand.

Nếu không thể backfill chính xác, cần định nghĩa trạng thái legacy hoặc quy trình reconciliation.

### 13.7. Regression scope

Focused:

- Refund amount partitions và boundaries.
- State transition và idempotency.
- Provider adapter contract.
- Refund event schema.

Dependency:

- Order detail API/UI.
- Analytics và report.
- Notification.
- Authorization và support tooling.
- Migration/backfill.

Broad:

- Checkout và payment capture.
- Cancel và void.
- Order history.
- Reconciliation và financial reporting.

### 13.8. Expected evidence

- Refund ledger nhất quán với provider result.
- Không vượt captured amount.
- Duplicate request không tạo refund thứ hai.
- Consumer cũ không crash khi gặp event mới theo compatibility policy.
- UI hiển thị đúng partial/full refund.
- Report không cộng trùng refund.

## 14. Ví dụ: đổi API field từ optional thành required

Giả sử API tạo customer có field countryCode tùy chọn. Requirement mới yêu cầu countryCode cho mọi customer mới.

### 14.1. Phân tích caller

Tìm:

- Web form.
- Mobile app phiên bản cũ.
- Partner API client.
- Import CSV job.
- Admin console.
- Test factory và seed data.

### 14.2. Phân tích semantics

Xác định:

- Field thiếu có khác null không?
- Có default theo địa chỉ IP hoặc locale không?
- Country code có chuẩn ISO nào?
- Customer cũ có cần backfill không?
- Update customer có bắt buộc gửi lại field không?
- Có cho phép xóa countryCode không?

### 14.3. Test cần xem xét

- Field hợp lệ.
- Field thiếu.
- Null.
- Empty string.
- Sai format.
- Country code không được hỗ trợ.
- Caller cũ không gửi field.
- Import có dòng thiếu field.
- Customer lịch sử chưa có giá trị.
- Update partial không gửi field.

### 14.4. Tương thích

Nếu API v1 vẫn được hỗ trợ, có thể cần giữ behavior cũ hoặc áp dụng validation theo version. Không đổi required trong schema mà không đánh giá client cũ.

## 15. Phân tích thay đổi theo thời gian triển khai

Impact không chỉ phụ thuộc trạng thái cuối mà còn phụ thuộc thứ tự deploy.

### 15.1. Deployment sequence

Với mỗi phiên bản, xác định:

- Schema đã mở rộng chưa?
- Provider mới đã deploy chưa?
- Consumer mới đã deploy chưa?
- Event version mới đã phát chưa?
- Backfill đang chạy hay đã hoàn tất?
- Feature flag đã bật chưa?

### 15.2. Mixed-version behavior

Trong rolling deployment, instance cũ và mới có thể cùng chạy. Test cần xác minh:

- Instance cũ đọc dữ liệu mới.
- Instance mới đọc dữ liệu cũ.
- Hai phiên bản cùng ghi có conflict không?
- Event được phát bởi phiên bản nào?
- Cache có giữ schema cũ không?

### 15.3. Feature flag

Nếu behavior mới được bật bằng feature flag:

- Flag off giữ behavior cũ.
- Flag on kích hoạt behavior mới.
- Toggle trong lúc request đang chạy có semantics gì?
- Data đã tạo dưới flag on được đọc khi flag off ra sao?
- Có thể rollback flag mà không làm mất dữ liệu không?

### 15.4. Rollout và canary

Canary giúp phát hiện lỗi với một phần traffic. Chọn metric và stop condition phù hợp: error rate, latency, consumer lag, migration error hoặc business invariant. Không chỉ dựa vào health check process.

### 15.5. Rollback và forward recovery

Kiểm tra rollback path trước khi release:

- Code cũ có đọc schema mới không?
- Dữ liệu mới có thể được code cũ diễn giải an toàn không?
- Có cần tắt writer mới trước khi rollback không?
- Migration nào không thể đảo ngược?
- Có reconciliation hoặc restore plan không?

## 16. Thay đổi phi chức năng và tác động hiệu năng

Một thay đổi contract hoặc data model có thể không đổi kết quả chức năng nhưng làm tăng chi phí xử lý.

### 16.1. Query và index

Thêm field filter hoặc join có thể làm query plan thay đổi. Kiểm tra:

- Query quan trọng và tần suất.
- Index hiện có.
- Cardinality và selectivity.
- N+1 query.
- Lock và transaction duration.
- Read/write amplification.

### 16.2. Payload và serialization

Thêm field lồng nhau hoặc mở rộng response có thể tăng payload, serialization cost và network transfer. Kiểm tra kích thước response ở dữ liệu nhỏ/lớn.

### 16.3. Event volume

Phát thêm event hoặc tăng số lần update có thể làm consumer lag, queue depth và storage tăng. Kiểm tra throughput và backlog.

### 16.4. Migration performance

Backfill lớn có thể cạnh tranh I/O với workload production. Kiểm tra batch size, throttling, lock duration, replication lag và thời gian hoàn thành.

### 16.5. Khi nào thêm performance regression?

Thêm performance test khi thay đổi:

- Query path hoặc index.
- Payload lớn.
- Serialization hoặc parsing.
- Số lượng event.
- Transaction boundary.
- Locking hoặc concurrency.
- Data volume hoặc cardinality.

Không cần chạy load test toàn diện cho mọi thay đổi nhỏ nếu dependency và risk không biện minh.

## 17. Tác động tới security, privacy và audit

Thay đổi requirement, API hoặc data model có thể làm thay đổi quyền truy cập và vòng đời dữ liệu.

### 17.1. Authorization

Nếu thêm field, action hoặc state mới, xác định:

- Actor nào được đọc field?
- Actor nào được cập nhật state?
- Quyền có phụ thuộc tenant, owner hoặc resource scope không?
- Admin override có được áp dụng không?
- API, UI và background worker có dùng cùng policy không?

Test ở đúng enforcement boundary. UI ẩn button không chứng minh backend từ chối request trái quyền.

### 17.2. Data exposure

Field mới có thể chứa thông tin nhạy cảm. Kiểm tra:

- Response API theo role.
- Event payload gửi tới consumer.
- Log, trace và metric label.
- Export, report và search index.
- Cache key và cache invalidation.
- Data warehouse và retention.

Không coi việc field không xuất hiện trên UI là đủ để chứng minh dữ liệu không bị lộ.

### 17.3. Privacy và retention

Nếu data model thêm hoặc đổi dữ liệu cá nhân, rà:

- Mục đích thu thập.
- Consent và legal basis theo policy áp dụng.
- Retention và deletion.
- Data export.
- Masking và anonymization.
- Backup và replica.
- Event replay và downstream copy.

Xóa dữ liệu khỏi bảng chính chưa chắc xóa hết bản sao ở cache, search index, event store hoặc warehouse.

### 17.4. Audit trail

Thay đổi trạng thái, quyền hoặc giao dịch có thể cần audit event. Test kiểm tra actor, action, target, timestamp, correlation và reason theo contract. Không chỉ kiểm tra log có xuất hiện một câu chữ.

### 17.5. Security regression

Ưu tiên test cho:

- Cross-tenant access.
- Mass assignment khi thêm field.
- Over-posting hoặc property-level authorization.
- Privilege escalation qua state mới.
- Data leakage qua event hoặc export.
- Bypass validation qua background job hoặc import.

## 18. Tác động tới dữ liệu lịch sử và chất lượng dữ liệu

Schema mới thường được áp dụng lên dữ liệu đã tồn tại. Dữ liệu lịch sử có thể chứa giá trị thiếu, sai format hoặc semantics cũ.

### 18.1. Profile dữ liệu trước migration

Thống kê:

- Tổng số record.
- Số record null/missing.
- Duplicate và orphan.
- Giá trị ngoài miền mới.
- Phân bố theo trạng thái và thời gian.
- Record cũ nhất/mới nhất.
- Tỷ lệ dữ liệu không thể chuyển đổi.

Không chỉ chạy migration trên vài record sạch.

### 18.2. Mapping dữ liệu cũ sang mới

Lập mapping rõ:

| Representation cũ | Representation mới | Quy tắc |
|---|---|---|
| status = paid | Captured | Nếu payment capture thành công |
| status = refunded | Refunded | Nếu tổng refund bằng captured amount |
| status = refunded | PartiallyRefunded | Chỉ khi có ledger chứng minh refund chưa đủ |
| status = unknown | NeedsReview | Không suy đoán trạng thái |

Ví dụ chỉ mang tính minh họa. Mapping phải được owner nghiệp vụ xác nhận và cần giữ các trường hợp không đủ bằng chứng ở trạng thái xử lý riêng.

### 18.3. Reconciliation

Sau migration, đối chiếu:

- Số record trước/sau.
- Tổng amount hoặc quantity.
- Count theo từng state.
- Referential integrity.
- Aggregate và ledger totals.
- Sample record theo các lớp dữ liệu.

Nếu dữ liệu có thể thay đổi trong lúc backfill, reconciliation cần xác định snapshot, watermark hoặc cơ chế đồng bộ delta.

### 18.4. Dữ liệu không thể chuyển đổi

Không gán default tùy tiện để migration chạy qua. Đưa record không thể chuyển đổi vào exception report, quarantine hoặc quy trình manual review theo policy. Test cần xác minh record đó không bị mất hoặc diễn giải sai.

### 18.5. Historical behavior

Một thay đổi rule mới có thể chỉ áp dụng cho giao dịch mới. Xác định dữ liệu lịch sử được giữ semantics cũ hay được tính lại. Nếu report trộn hai giai đoạn, cần phân biệt version/rule effective date.

## 19. Quy trình change impact analysis

Quy trình dưới đây tạo kết quả có thể review trước khi chốt implementation và regression.

### 19.1. Bước 1: ghi nhận change request

Ghi Change ID, owner, lý do, thời điểm hiệu lực, acceptance criteria và phạm vi dự kiến.

### 19.2. Bước 2: xác định changed element

Liệt kê requirement, field, endpoint, schema, event, state, rule hoặc configuration bị đổi. Ghi semantics trước/sau.

### 19.3. Bước 3: tìm producer và consumer

Tìm nơi tạo, đọc, map, lưu, phát, nhận, hiển thị và tổng hợp changed element. Dùng source search, schema registry, config, query inventory và consumer inventory.

### 19.4. Bước 4: dựng dependency graph

Lần theo direct và indirect dependency. Gắn trạng thái Confirmed, Likely, Unknown hoặc Not affected cùng bằng chứng.

### 19.5. Bước 5: đánh giá compatibility

Kiểm tra API version, event version, schema migration, mixed-version deployment, old client và rollback path.

### 19.6. Bước 6: rà dữ liệu và migration

Profile dữ liệu hiện tại, xác định backfill/default/constraint, mapping, idempotency, reconciliation và exception handling.

### 19.7. Bước 7: lập risk register

Đánh giá impact, likelihood, propagation, detectability và recovery. Ghi rủi ro mới cùng mitigation.

### 19.8. Bước 8: map test hiện có

Liên kết changed element và affected behavior với test ID, assertion, test level và trạng thái thực thi.

### 19.9. Bước 9: quyết định test action

Với từng test chọn Keep, Update, Add, Retire hoặc Investigate. Mỗi quyết định cần lý do.

### 19.10. Bước 10: chọn regression scope

Chọn focused, dependency hoặc broad regression theo risk và blast radius. Ghi rõ test nào không chạy và vì sao.

### 19.11. Bước 11: xác nhận với owner

Xác nhận consumer ngoài, migration, compatibility window, policy và các assumption chưa được chứng minh.

### 19.12. Bước 12: lưu bằng chứng và cập nhật traceability

Lưu diff, dependency map, test matrix, kết quả chạy và limitation. Cập nhật liên kết từ change tới requirement, risk và test.

## 20. Mẫu change impact report

~~~text
Change ID:
Title:
Owner:
Reason / business objective:
Effective date:

Changed elements:
  - Requirement / rule:
  - API contract:
  - Data model / schema:
  - Event / message:
  - State / workflow:

Current behavior:
New behavior:
Behavior that must remain unchanged:

Direct dependencies:
Indirect dependencies:
External consumers:
Unknown dependencies:

Compatibility:
  - Old provider / new consumer:
  - New provider / old consumer:
  - Mixed-version deployment:
  - Deprecation window:

Data migration:
  - Backfill:
  - Default / null handling:
  - Constraints:
  - Reconciliation:
  - Rollback / recovery:

Risks and mitigations:
Affected requirements / invariants:
Affected tests:
  - Keep:
  - Update:
  - Add:
  - Retire:
  - Investigate:

Regression scope:
Execution evidence:
Open questions / assumptions:
Approvals / owner confirmations:
Limitations:
~~~

## 21. Mẫu test impact matrix

| Change ID | Changed element | Affected behavior | Risk | Test level | Test ID | Action | Evidence |
|---|---|---|---|---|---|---|---|
| CHG-01 | Order status enum | Parse state mới | Consumer crash | Contract | API-COMP-04 | Add | Pending |
| CHG-01 | Refund transition | Partial refund | Sai ledger | Integration | REF-INT-12 | Add | Pending |
| CHG-01 | Order detail | Display state/amount | UI sai | UI | UI-ORD-11 | Update | Pending |
| CHG-01 | Historical orders | Backfill status | Data corruption | Migration | MIG-REF-03 | Add | Pending |

Các ID là ví dụ. Trong dự án thật, mỗi dòng cần gắn requirement/risk ID và test result cụ thể.

### 21.1. Trạng thái action

- **Keep:** test vẫn bảo vệ đúng behavior.
- **Update:** test hoặc fixture cần đổi theo contract mới.
- **Add:** cần test mới cho behavior hoặc risk chưa có.
- **Retire:** test không còn bảo vệ requirement có hiệu lực.
- **Investigate:** dependency hoặc expected behavior chưa rõ.

### 21.2. Trạng thái evidence

- Not run.
- Passed.
- Failed.
- Blocked.
- Invalid run.
- Waived with owner and reason.

Không đánh dấu Passed khi test chưa chạy hoặc chỉ có review code.

## 22. Anti-pattern trong phân tích tác động

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Chỉ tìm nơi dùng trực tiếp | Bỏ sót consumer gián tiếp | Lần theo data flow, event, report và runtime config |
| Xem thêm field luôn backward compatible | Client strict parser có thể fail | Kiểm tra consumer thực tế |
| Đổi semantics nhưng giữ tên | Consumer hiểu sai mà schema vẫn pass | Version hóa hoặc mapping rõ |
| Chỉ test provider | Consumer có thể không parse được | Contract test hai phía |
| Chỉ kiểm tra migration chạy xong | Dữ liệu có thể sai hoặc thiếu | Reconciliation và invariant checks |
| Backfill không idempotent | Retry tạo duplicate hoặc ghi đè | Test retry, checkpoint và partial failure |
| Xóa field cũ ngay sau deploy | Instance cũ hoặc consumer chậm bị lỗi | Expand-and-contract |
| Chỉ sửa fixture để pass | Default mới che dữ liệu thiếu | Test null/missing/legacy riêng |
| Chạy toàn bộ suite mà không map risk | Tốn thời gian nhưng vẫn có thể bỏ sót | Chọn regression theo dependency và impact |
| Chỉ chạy focused test cho shared contract | Bỏ sót blast radius | Dependency/broad regression |
| Retire test vì nó fail | Có thể xóa regression signal | Xác định contract cũ hay bug mới |
| Không ghi unknown dependency | Giả định sai về phạm vi | Giữ Unknown và giao owner xác minh |
| Dùng change size để xếp risk | Đánh giá thấp thay đổi nhỏ nhưng lan rộng | Xếp theo semantics và propagation |
| Rollback không được kiểm tra | Không thể phục hồi an toàn | Test mixed-version và recovery path |

## 23. Checklist trước khi duyệt thay đổi

- [ ] Change statement mô tả rõ behavior trước và sau.
- [ ] Changed element có ID và owner.
- [ ] Requirement, API, schema, event và state liên quan đã được liệt kê.
- [ ] Direct và indirect dependency đã được tìm.
- [ ] Producer, reader, writer và consumer đã được xác định.
- [ ] Runtime/configuration dependency được xem xét.
- [ ] Consumer ngoài và phiên bản đang dùng có inventory.
- [ ] API backward/forward compatibility được đánh giá.
- [ ] Enum, nullability, default và error contract được kiểm tra.
- [ ] Event version, ordering, duplicate và replay được đánh giá.
- [ ] Data model migration có mapping và backfill plan.
- [ ] Null, missing, default và historical data có semantics rõ.
- [ ] Constraint, index, query và derived data được rà.
- [ ] Migration có idempotency, checkpoint và reconciliation.
- [ ] Mixed-version deployment và rollback được đánh giá.
- [ ] Security, privacy, authorization và audit được rà.
- [ ] Performance impact được cân nhắc khi query/payload/event thay đổi.
- [ ] Test hiện có được phân loại Keep, Update, Add, Retire hoặc Investigate.
- [ ] Regression scope dựa trên risk và blast radius.
- [ ] Test data, fixture, mock và contract fixture được cập nhật có chủ đích.
- [ ] Mọi test quan trọng có assertion và execution evidence.
- [ ] Change-to-test traceability đầy đủ hai chiều.
- [ ] Unknown dependency và assumption có owner xử lý.
- [ ] Open question, limitation và approval được ghi lại.

## 24. Nguyên tắc kết luận impact

Một change impact report tốt không cần khẳng định mọi thành phần đều bị ảnh hưởng. Nó cần chỉ rõ thành phần nào bị ảnh hưởng, bằng chứng nào hỗ trợ kết luận, test nào xác minh và phần nào vẫn chưa chắc chắn.

Khi requirement đổi, so sánh rule và scenario. Khi API đổi, kiểm tra provider cùng mọi consumer và version. Khi data model đổi, kiểm tra dữ liệu lịch sử, migration, query và derived data. Sau đó chọn regression scope theo blast radius và rủi ro, duy trì traceability từ change tới test và execution evidence.

Không có dependency map đầy đủ thì không thể tuyên bố impact đã được đóng. Giữ trạng thái Unknown cho điều chưa xác minh, yêu cầu owner xác nhận và giới hạn kết luận theo bằng chứng hiện có. Cách làm này giúp nhóm phát hiện regression sớm, triển khai tương thích theo từng giai đoạn và giữ bộ test tập trung vào những hành vi thực sự có thể bị thay đổi.
