# Quản lý test khi đổi API, schema hoặc hợp đồng sự kiện

Một thay đổi API, schema hoặc event contract có thể làm hỏng tích hợp dù service vừa sửa vẫn build thành công và unit test nội bộ đều Pass. Provider có thể đổi response trong khi consumer cũ vẫn đang chạy; schema mới có thể không đọc được payload đã lưu từ trước; event producer có thể phát giá trị enum mà consumer chưa biết; hoặc rollout diễn ra lệch phiên bản khiến hai phía tạm thời không tương thích.

Vì vậy, khi hợp đồng giữa các thành phần thay đổi, nhóm cần quản lý đồng thời **contract revision, consumer inventory, chiều tương thích, test data cũ/mới và trình tự rollout**. Test phải kiểm tra cả cấu trúc lẫn semantics, trên đúng tổ hợp provider/consumer/schema được hỗ trợ. Không nên kết luận thay đổi an toàn chỉ vì schema validator chấp nhận file mới hoặc provider unit test chạy thành công.

Bài viết trình bày cách phân loại thay đổi API/schema/event, xác định consumer bị ảnh hưởng, cập nhật contract và test, kiểm tra backward/forward compatibility, xử lý event replay và dữ liệu lịch sử, xây dựng version matrix, triển khai theo giai đoạn và tích hợp các điều kiện này vào CI/CD.

## 1. Vai trò của API, schema và event contract

Contract là cam kết tại ranh giới giữa các thành phần. Nó mô tả cách một phía gửi hoặc cung cấp dữ liệu và cách phía kia có thể hiểu, xử lý dữ liệu đó.

Ba loại contract thường gặp:

| Loại | Producer/provider | Consumer | Ví dụ |
|---|---|---|---|
| API contract | API service | Web, mobile, service client | HTTP method, path, request/response, status, headers. |
| Data schema | Writer/serializer | Reader/deserializer | JSON Schema, Protobuf, Avro, database record. |
| Event contract | Event producer | Queue/topic consumer | Event type, payload, key, ordering, delivery semantics. |

Một service có thể vừa là consumer của API upstream, vừa là producer của event downstream. Do đó, một thay đổi trong service có thể tác động tới nhiều contract ở các hướng khác nhau.

### 1.1. Contract bao gồm cấu trúc và semantics

Cấu trúc xác định field, type, required/optional, enum và format. Semantics xác định ý nghĩa của field, state transition, thời điểm phát event, idempotency, ordering và error behavior.

Ví dụ, field status vẫn là string nhưng đổi ý nghĩa từ “đã nhận yêu cầu” sang “đã hoàn tất xử lý” là thay đổi semantics. Schema validator không thể tự phát hiện sự thay đổi này nếu type vẫn hợp lệ.

### 1.2. Contract test và compatibility test

Contract test kiểm tra provider hoặc consumer tuân thủ những tương tác đã cam kết. Compatibility test kiểm tra một cặp phiên bản hoặc schema có thể cùng hoạt động theo support policy hay không.

Integration test bổ sung việc các thành phần thật phối hợp trong workflow. Không loại bỏ integration test chỉ vì contract test Pass.

### 1.3. Version application khác version contract

Một ứng dụng có thể phát hành nhiều lần nhưng giữ nguyên API version. Một release cũng có thể hỗ trợ nhiều API/schema version. Theo dõi riêng application build, API version, schema version, event version và SDK version để không gộp những vòng đời khác nhau.

## 2. Phân loại thay đổi hợp đồng

Trước khi sửa test, xác định thay đổi ảnh hưởng tới cấu trúc, semantics hay cả hai.

| Loại thay đổi | Ví dụ | Rủi ro cần kiểm tra |
|---|---|---|
| Additive | Thêm field optional vào response | Consumer strict parser có reject field lạ không? |
| Requiredness | Đổi field optional thành required | Client cũ có gửi field không? |
| Type change | String thành number | Serializer/parser và stored data có tương thích không? |
| Rename/remove | Đổi tên hoặc xóa field | Consumer hiện tại còn dùng field cũ không? |
| Enum expansion | Thêm enum value | Consumer cũ xử lý unknown value thế nào? |
| Semantic change | Đổi ý nghĩa status hoặc timestamp | Consumer có diễn giải sai dù schema hợp lệ không? |
| Constraint change | Đổi range, format hoặc pattern | Payload cũ có còn hợp lệ không? |
| Error change | Đổi status/error code | Retry và error handling của client có bị ảnh hưởng không? |
| Event behavior | Đổi key, ordering hoặc publish timing | Consumer có phụ thuộc ordering/partition không? |
| Serialization change | Đổi default, encoding hoặc field number | Reader cũ/mới có giải mã được payload không? |

### 2.1. Additive không luôn luôn non-breaking

Thêm field response thường tương thích với consumer bỏ qua unknown fields. Nhưng strict deserializer có thể reject. Thêm enum value có thể phá consumer dùng exhaustive switch. Vì vậy, không gắn nhãn non-breaking chỉ dựa trên việc “chỉ thêm field”.

### 2.2. Thay đổi semantics có thể breaking mà không đổi schema

Nếu field amount trước đây là gross amount nhưng giờ là net amount, type và tên field không đổi nhưng consumer có thể tính toán sai. Contract cần mô tả đơn vị, currency, rounding, inclusivity và business meaning.

### 2.3. Thay đổi consumer expectation cũng có rủi ro

Consumer mới có thể bắt đầu yêu cầu field mà provider cũ không trả. Dù provider không thay đổi, việc nâng consumer vẫn cần test compatibility với provider versions còn hỗ trợ.

## 3. Lập inventory producer và consumer

Không thể kiểm tra compatibility nếu không biết ai đang sử dụng contract.

### 3.1. Consumer inventory

Mỗi contract nên có danh sách consumer với:

- Consumer/service/client name.
- Owner hoặc team liên hệ.
- Application và SDK version.
- API/protocol/schema version.
- Môi trường hoặc tenant sử dụng.
- Contract artifact revision.
- Trạng thái support/deprecation.
- Mức độ criticality.
- Last observed usage nếu có telemetry.

Không dựa vào traffic gần đây làm nguồn duy nhất. Consumer ít hoạt động hoặc batch job theo tháng vẫn có thể còn được hỗ trợ.

### 3.2. Tìm consumer tĩnh và động

Nguồn inventory có thể gồm source dependency, API gateway logs, service registry, event subscription, schema registry, SDK usage và deployment manifest. Kết hợp nhiều nguồn để phát hiện consumer không khai báo hoặc consumer cũ vẫn đang chạy.

### 3.3. Consumer chưa rõ owner

Nếu phát hiện consumer không rõ owner hoặc version, đánh dấu inventory gap. Với API/schema dùng chung, không nên xóa field hoặc event cũ khi chưa đánh giá các consumer chưa xác định.

### 3.4. Producer-consumer graph

Mô hình hóa quan hệ provider → consumer, topic → subscriber, schema → writer/reader. Một event có thể có nhiều consumer và mỗi consumer có tốc độ nâng cấp khác nhau.

### 3.5. Version support window

Xác định version hiện tại, các version cũ còn được hỗ trợ, LTS, deprecation date và sunset date. Ma trận test phải phản ánh cam kết thực tế, không phải mọi version từng phát hành.

## 4. Định nghĩa backward và forward compatibility

Các thuật ngữ này dễ gây nhầm lẫn nếu không nói rõ phía nào được nâng cấp.

### 4.1. Provider mới với consumer cũ

Trong rollout provider-first, provider mới phải tiếp tục phục vụ consumer cũ còn nằm trong support window. Ví dụ API P4 cần hoạt động với mobile client C2 chưa được nâng cấp.

Kiểm tra request cũ, response fields, enum, error behavior và semantics mà consumer cũ đang sử dụng.

### 4.2. Consumer mới với provider cũ

Trong rollout consumer-first hoặc mixed rollout, consumer mới có thể kết nối tới provider cũ. Ví dụ service C4 cần xử lý response từ provider P3 trong thời gian một phần instance chưa nâng cấp.

Kiểm tra field vắng mặt, default, capability detection và fallback behavior.

### 4.3. Schema reader/writer compatibility

Với serialization schema, cần xác định writer schema và reader schema:

- Backward compatibility thường có nghĩa reader mới đọc được data do writer cũ tạo.
- Forward compatibility thường có nghĩa reader cũ đọc được data do writer mới tạo.
- Full compatibility yêu cầu cả hai chiều theo quy tắc của format/registry.

Định nghĩa có thể khác giữa API rollout và schema registry. Report phải ghi rõ chiều thay vì chỉ ghi “backward pass”.

### 4.4. Mixed-version deployment

Trong rolling deployment, request có thể đi tới nhiều provider instance khác version; event có thể được phát bởi producer mới và đọc bởi consumer cũ. Kiểm tra từng cặp cần thiết và cả giai đoạn chuyển tiếp, không chỉ trạng thái cuối sau khi mọi instance đã nâng cấp.

## 5. Quản lý API contract và OpenAPI

API contract cần bao phủ request, response và semantics quan trọng đối với client.

### 5.1. Request contract

Kiểm tra:

- HTTP method và path.
- Path/query parameters.
- Required/optional headers.
- Authentication và authorization requirements.
- Request body fields, type, format và constraints.
- Default và nullability.
- Content type và version negotiation.

Nếu thêm request field bắt buộc, consumer cũ có thể không gửi field đó. Cần có chiến lược default, staged rollout hoặc API version mới.

### 5.2. Response contract

Kiểm tra:

- Status code.
- Required/optional fields.
- Type, nullability và enum.
- Error response format.
- Pagination/cursor.
- Headers như ETag, Location, Retry-After.
- Ordering guarantees nếu có.
- Semantics của timestamp, amount, status và identifier.

### 5.3. OpenAPI diff và lint

Dùng OpenAPI diff/linter để phát hiện thay đổi như xóa path, đổi required field, thay type hoặc response code. Tool giúp phát hiện structural changes nhưng không thể tự xác định mọi semantic breaking change.

### 5.4. Consumer-driven contract

Consumer test mô tả tương tác thực sự mà consumer phụ thuộc. Contract artifact được publish theo consumer version và source revision. Provider build tải contract đó và verify request/response thực tế.

Contract nên phản ánh dependency thật, tránh khóa provider vào những field hoặc implementation detail mà consumer không sử dụng.

### 5.5. Provider verification không thay thế integration

Provider verification chứng minh provider đáp ứng contract cụ thể. Integration test vẫn cần kiểm tra authentication, routing, database, network và workflow xuyên service.

## 6. Quản lý JSON và JSON Schema evolution

JSON linh hoạt nhưng parser và consumer có thể có các chính sách xử lý field khác nhau.

### 6.1. Thêm field

Khi thêm field response, kiểm tra consumer cũ có bỏ qua unknown field hay reject. Khi thêm field request, cân nhắc optional/default trước khi yêu cầu mọi client gửi field.

### 6.2. Required, optional và null

Ba trạng thái “field không xuất hiện”, “field có giá trị null” và “field có giá trị mặc định” có thể mang ý nghĩa khác nhau. Test riêng từng trường hợp nếu contract phân biệt.

### 6.3. Type và format

Đổi integer thành string, timestamp thành epoch hoặc decimal thành floating point có thể gây mất precision hoặc parse error. Kiểm tra serializer, parser và client language/runtime.

### 6.4. Enum expansion

Thêm enum value cần test consumer cũ với unknown value. Consumer nên có policy rõ: fallback, preserve raw value, log warning hoặc reject có kiểm soát. Không âm thầm map giá trị lạ sang trạng thái nghiệp vụ sai.

### 6.5. additionalProperties

Nếu schema cấm additional properties, thêm field có thể làm validation thất bại. Nếu cho phép, consumer vẫn có thể dùng strict parser. Kiểm tra cả schema và hành vi thực tế của client.

### 6.6. Schema validation và semantic assertions

Schema validation kiểm tra cấu trúc. Test nghiệp vụ cần kiểm tra range, unit, relationship và state transition. Payload đúng JSON Schema vẫn có thể chứa dữ liệu sai về nghiệp vụ.

## 7. Quản lý Protobuf, Avro và schema registry

Các định dạng serialization có quy tắc evolution riêng. Không áp dụng quy tắc của JSON một cách máy móc.

### 7.1. Protobuf

Field number là một phần của wire format. Khi xóa field, reserve field number và tên nếu phù hợp; không tái sử dụng field number cho ý nghĩa khác. Thay đổi type hoặc semantics cần được đánh giá riêng.

Test nên serialize payload bằng schema cũ rồi parse bằng schema mới, và làm chiều ngược lại nếu support policy yêu cầu. Kiểm tra unknown field behavior và generated client compatibility.

### 7.2. Avro

Avro resolution phụ thuộc writer schema, reader schema và default value. Thêm field thường cần default để reader mới đọc data cũ. Kiểm tra writer/reader pairs cụ thể và compatibility mode của registry.

### 7.3. Schema registry

Registry có thể enforce backward, forward, full hoặc transitive compatibility. Xác minh policy áp dụng cho subject/topic, version và lịch sử schema thực tế. Một schema pass so với version ngay trước có thể vẫn không tương thích với version cũ hơn nếu policy không transitive.

### 7.4. Test compatibility matrix

Với mỗi schema revision, xác định:

- Old writer → new reader.
- New writer → old reader.
- Old stored payload → current application.
- Current producer → all supported consumers.
- Replay payload từ retention window.

Không chỉ kiểm tra schema mới tự validate được chính nó.

## 8. Quản lý event và message contract

Event-driven systems có độ trễ và vòng đời dữ liệu khác API request/response. Consumer có thể xử lý event sau khi producer đã nâng cấp nhiều ngày.

### 8.1. Event envelope

Một event contract thường gồm:

- Event ID.
- Event type/name.
- Schema version.
- Aggregate/resource ID.
- Occurred-at timestamp.
- Producer identity.
- Correlation/causation ID.
- Payload.
- Partition/routing key.
- Metadata về trace và delivery nếu có.

Phân biệt envelope metadata với business payload để thay đổi một lớp không làm hỏng lớp còn lại.

### 8.2. Producer contract

Producer cần phát đúng event type, schema, required fields, key và semantics. Kiểm tra event được phát khi nào: trước hay sau transaction commit, một lần hay có thể lặp, và điều kiện không phát event.

### 8.3. Consumer contract

Consumer cần xử lý event hợp lệ, unknown field, unknown enum, duplicate delivery, out-of-order event nếu có thể xảy ra, poison message và retry/dead-letter policy.

### 8.4. Ordering và partitioning

Nếu ordering chỉ được bảo đảm trong một partition hoặc aggregate key, test phải kiểm tra trong phạm vi đó. Không giả định thứ tự toàn cục giữa các partition.

Thay routing key có thể làm các event cùng aggregate đi vào partition khác nhau và thay đổi ordering behavior.

### 8.5. At-least-once và idempotency

Nếu broker có thể giao lặp, consumer cần bảo vệ side effect bằng event ID hoặc idempotency key theo contract. Test gửi cùng event nhiều lần và xác minh invariant chỉ được áp dụng đúng một lần.

### 8.6. Event timing và consistency window

Nếu event publish/consume là bất đồng bộ, test dùng polling theo condition và deadline theo SLA. Ghi thời điểm publish, consume, acknowledge và projection update để phân biệt event bị mất với event bị trễ.

## 9. Event replay và dữ liệu lịch sử

Thay đổi event schema không chỉ ảnh hưởng event mới. Queue, log, archive hoặc data lake có thể còn lưu payload của schema cũ.

### 9.1. Xác định retention window

Liệt kê các schema version có thể còn tồn tại trong broker retention, replay log, backup hoặc data lake. Consumer mới cần đọc được mọi version nằm trong phạm vi replay được cam kết.

### 9.2. Golden payload corpus

Giữ payload đại diện cho từng schema version được hỗ trợ. Corpus nên gồm:

- Field optional bị thiếu.
- Null và default.
- Enum cũ và giá trị unknown.
- Boundary values.
- Payload nested.
- Historical timestamp.
- Payload đã qua migration nếu có.

Gắn schema revision, source và checksum cho mỗi fixture.

### 9.3. Replay test

Chạy consumer build mới trên payload lịch sử hoặc broker snapshot được cô lập. Xác minh parse, state transition, side effect và idempotency. Không replay trực tiếp vào production side effect trong môi trường test.

### 9.4. Migration/transform event

Nếu cần transform event cũ sang schema mới, test mapping, data loss, default và xử lý record không hợp lệ. Giữ source payload và transformed output để điều tra.

### 9.5. Poison message

Payload cũ hoặc không hợp lệ có thể làm consumer retry vô hạn. Test retry limit, dead-letter routing, alert và khả năng tiếp tục xử lý message tiếp theo.

## 10. Versioning và chiến lược deprecation

Versioning giúp phân biệt các contract có behavior khác nhau, nhưng cần nhất quán với support policy.

### 10.1. Khi nào cần version mới?

Cân nhắc version mới khi thay đổi phá vỡ contract hiện hành hoặc khi consumer cần opt-in vào semantics mới. Thay đổi additive có thể giữ version nếu mọi consumer và schema policy chứng minh tương thích.

### 10.2. Versioning theo URL, header hoặc media type

API có thể version qua path, header hoặc media type. Cách chọn phụ thuộc architecture; điều quan trọng là client và provider xác định được contract version một cách rõ ràng và có thể quan sát trong log/metric.

### 10.3. Deprecation lifecycle

Mỗi deprecation cần ghi:

- Contract/version/field bị deprecate.
- Version bắt đầu deprecate.
- Ngày sunset dự kiến.
- Consumer còn sử dụng.
- Migration guide.
- Owner và trạng thái chuyển đổi.
- Điều kiện cho phép xóa.

### 10.4. Usage telemetry

Theo dõi version header, client identity, topic subscriber và schema version được đọc. Telemetry hỗ trợ xác định consumer còn dùng contract cũ, nhưng không thay thế support inventory và thông báo chính thức.

### 10.5. Sunset behavior

Sau sunset, behavior cần theo policy: response rõ ràng, migration guidance hoặc từ chối có kiểm soát. Không để version cũ âm thầm trả dữ liệu khác semantics.

## 11. Xây dựng version matrix cho provider và consumer

Một danh sách version đơn lẻ không chứng minh các cặp có thể tương tác. Cần ghi rõ provider, consumer, schema và chiều rollout.

### 11.1. Ma trận cặp phiên bản

Ví dụ provider có P3/P4, consumer có C2/C3/C4:

| Provider | C2 | C3 | C4 |
|---|---|---|---|
| P3 | Supported | Supported | Migration window |
| P4 | Supported | Supported | Supported |

Mỗi ô cần trạng thái support và test evidence. Ô không được hỗ trợ phải có lý do, không được tính là Pass.

### 11.2. Thêm schema version vào matrix

Nếu event producer P4 phát schema S3 và consumer C2 chỉ hiểu S1/S2, cần test rõ cặp P4/S3/C2. Không chỉ test application version.

### 11.3. Ma trận rollout hai chiều

Kiểm tra provider-first và consumer-first nếu cả hai trình tự được phép. Mixed rollout cần test một phần instance cũ/mới hoạt động đồng thời.

### 11.4. Giảm số tổ hợp có kiểm soát

Dùng full matrix cho các cặp bắt buộc. Pairwise có thể giảm tổ hợp runtime/database phụ trợ, nhưng không được loại bỏ provider/consumer pair nằm trong support policy hoặc compatibility direction quan trọng.

### 11.5. Manifest bất biến

Mỗi run lưu provider digest, consumer version, contract/schema checksum, direction, environment, test suite revision và support policy revision. Không dùng latest làm artifact identity.

## 12. Thiết kế contract test cho consumer và provider

Contract test cần kiểm tra dependency thật và có thể chạy lặp lại.

### 12.1. Consumer-driven contract

Consumer test mô tả request và response fields/semantics mà consumer dùng. Contract artifact được publish cùng consumer version, source commit và checksum.

### 12.2. Provider verification

Provider tải các contract còn hiệu lực, chuẩn bị provider state độc lập và xác minh response. Report phải chỉ ra consumer/version/interaction nào fail.

### 12.3. Provider state

State setup nên deterministic, cô lập và không phụ thuộc thứ tự interaction. Ví dụ account có role cụ thể, order ở trạng thái CONFIRMED hoặc resource không tồn tại.

### 12.4. Contract theo behavior thực tế

Không thêm expectation mà consumer không phụ thuộc chỉ để khóa implementation. Ngược lại, không bỏ field hoặc error behavior mà consumer thật sự dùng.

### 12.5. Kết hợp schema validation

Chạy schema compatibility/lint cùng contract verification. Schema pass nhưng behavior fail vẫn phải được báo riêng.

### 12.6. Contract registry

Lưu contract theo immutable revision. Khi provider build mới verify, dùng đúng contract revision của consumer đang được hỗ trợ. Không ghi đè contract cũ bằng file mới cùng tên.

## 13. Cập nhật test suite khi contract thay đổi

Khi thay đổi được duyệt, xác định test nào update, add, keep hoặc retire.

### 13.1. Update

Sửa request/response fixture, schema expectation, event payload, provider state và expected semantics theo revision mới.

### 13.2. Add

Thêm test cho new field, enum expansion, unknown value, old payload, replay, duplicate delivery và compatibility direction chưa được bảo vệ.

### 13.3. Keep

Giữ test cho behavior cũ vẫn được support. Ví dụ thêm field optional không có nghĩa xóa test client cũ gửi request thiếu field đó.

### 13.4. Retire

Chỉ retire test của contract cũ khi support window và sunset policy cho phép. Giữ migration/replay tests nếu dữ liệu lịch sử còn tồn tại.

### 13.5. Cập nhật mock và fixture

Tìm mock server, WireMock mapping, recorded interaction, generated client và fixture JSON/Protobuf/Avro. Đồng bộ chúng với contract revision và giữ test cho error path.

### 13.6. Không sửa expected để hợp thức hóa provider

Expected mới phải có nguồn từ contract đã phê duyệt. Nếu provider và contract mâu thuẫn, ghi defect hoặc yêu cầu quyết định thay đổi contract; không tự chọn implementation làm chuẩn.

## 14. Test rollout và migration theo giai đoạn

Nhiều hệ thống không thể nâng cấp producer và consumer cùng lúc. Test cần xác minh từng giai đoạn chuyển đổi.

### 14.1. Expand-and-contract

Một chiến lược phổ biến:

1. Mở rộng provider để chấp nhận format cũ và mới.
2. Deploy consumer có thể đọc cả payload cũ và mới.
3. Chuyển producer sang phát format mới.
4. Theo dõi consumer và replay backlog.
5. Xác minh không còn consumer phụ thuộc format cũ.
6. Loại bỏ format cũ sau sunset và approval.

Thứ tự cụ thể phụ thuộc chiều tương thích. Không áp dụng cùng một thứ tự cho mọi API/event.

### 14.2. Dual-read và dual-write

Nếu cần hỗ trợ hai schema, test cách đọc cả hai và kiểm tra tính nhất quán khi ghi. Dual-write có thể tạo divergence nếu một phía fail; cần kiểm tra reconciliation và rollback.

### 14.3. Feature flag và capability negotiation

Nếu version mới được bật theo flag, test flag off/on, rollout cohort và provider capability. Consumer không nên giả định capability mới tồn tại chỉ vì application version mới hơn nếu config chưa bật.

### 14.4. Rollback

Xác định rollback có tương thích với schema/event đã phát hay không. Nếu producer mới đã ghi payload mới vào queue hoặc database, consumer cũ có thể không đọc được sau rollback. Test rollback hoặc forward-fix plan phù hợp.

### 14.5. Backfill và historical data

Nếu migration cần backfill, kiểm tra batch size, idempotency, partial failure, checkpoint và dữ liệu chưa được chuyển đổi. Test consumer đọc cả record đã backfill và record còn ở schema cũ trong migration window.

## 15. Kiểm tra error handling và failure semantics

Contract không chỉ định nghĩa happy path. Thay đổi lỗi có thể ảnh hưởng retry, circuit breaker và user behavior.

### 15.1. HTTP error contract

Kiểm tra status code, error code, body schema, headers và retryability. Ví dụ 409 conflict không nên bị client xử lý giống 500 nếu semantics khác nhau.

### 15.2. Retry semantics

Nếu error mới được đánh dấu retryable, test backoff, maximum attempts, idempotency và duplicate side effect. Không retry lỗi validation hoặc authorization trừ khi policy có quy định khác.

### 15.3. Event failure

Kiểm tra nack/requeue, retry topic, dead-letter queue, poison message và alert. Thay đổi schema parser không được làm consumer mắc kẹt vô hạn trên một message.

### 15.4. Partial failure

Nếu một workflow cập nhật database rồi publish event, kiểm tra transaction/outbox semantics và recovery. Contract cần nói rõ event có thể được phát lại hay không.

### 15.5. Observability

Ghi correlation ID, schema version, producer/consumer version và failure reason. Không ghi raw token hoặc payload nhạy cảm vào log.

## 16. Tích hợp kiểm tra contract vào CI/CD

CI nên kiểm tra thay đổi contract ở nhiều thời điểm.

| Checkpoint | Kiểm tra |
|---|---|
| Pull request | Schema lint/diff, breaking-change detection, consumer contract tests. |
| Provider build | Verify toàn bộ contract consumer còn hiệu lực. |
| Consumer build | Verify consumer với provider versions được hỗ trợ. |
| Nightly | Version matrix, old/new payload compatibility, replay corpus. |
| Pre-release | Full required compatibility matrix, migration và integration. |
| Post-deploy | Smoke, telemetry và version adoption. |

### 16.1. PR contract diff

So sánh contract mới với baseline đã phát hành. Kết quả cần chỉ ra breaking change, affected consumers và lý do. Nếu có breaking change, yêu cầu versioning hoặc approval rõ.

### 16.2. Consumer contract publication

Consumer CI publish immutable contract artifact khi test Pass. Artifact cần gắn commit, consumer version và contract revision.

### 16.3. Provider verification gate

Provider build cần verify các contract supported. Contract fail phải chỉ rõ interaction và provider state để triage.

### 16.4. Compatibility gate

Chạy các cặp version và schema direction được yêu cầu. Không dùng một lần Pass của latest provider/latest consumer thay cho ma trận support.

### 16.5. Release report

Report cần ghi contract/schema revisions, provider/consumer digests, direction, environment, result và test evidence. NOT_RUN hoặc BLOCKED không được tính như Pass.

## 17. Báo cáo, defect và evidence cho contract change

Một kết quả compatibility cần chỉ ra chính xác cặp nào được kiểm tra.

### 17.1. Metadata cần lưu

- Run ID, build và commit.
- Provider/service version và digest.
- Consumer/client version và digest.
- API/schema/event contract revision.
- Compatibility direction.
- Runtime, database và environment.
- Test suite revision.
- Test ID/interaction/event ID.
- Outcome và attempt history.
- Evidence URI/checksum.
- Support policy revision.

### 17.2. Failure classification

Phân biệt:

- Provider behavior vi phạm contract.
- Consumer không xử lý payload hợp lệ.
- Schema incompatibility.
- Event delivery/order/duplicate issue.
- Test fixture hoặc mock lỗi thời.
- Environment/registry/broker failure.
- Consumer inventory hoặc policy gap.

### 17.3. Expected và actual

Ví dụ: “Reader schema S4 phải đọc payload được ghi bởi S2” là expected. “Parse thất bại tại field customerRef do type mismatch” là actual. Không chỉ ghi “schema test failed”.

### 17.4. Giữ payload có kiểm soát

Lưu payload đã redaction, schema ID, checksum và source revision. Với event replay, ghi message ID/offset và trạng thái trước/sau. Không đưa PII hoặc credential vào artifact công khai.

### 17.5. Reconciliation

Đối chiếu các cặp Supported trong policy với PASS, FAIL, NOT_RUN và BLOCKED. Release gate chỉ đạt khi mọi cặp bắt buộc có kết quả được chấp nhận hoặc exemption có phê duyệt.

## 18. Ví dụ xuyên suốt: thêm trạng thái mới vào event Order

Giả sử producer Order phát event có field status với các giá trị CREATED, CONFIRMED và CANCELLED. Requirement mới bổ sung trạng thái ON_HOLD. Một số consumer cũ dùng switch exhaustive và không có nhánh fallback.

### 18.1. Phân tích tác động

- Producer cần phát ON_HOLD khi order bị giữ.
- Billing consumer cần bỏ qua hoặc xử lý event theo rule mới.
- Reporting consumer cần hiển thị trạng thái mới.
- Notification consumer không được gửi thông báo xác nhận nhầm.
- Historical event vẫn có schema version cũ.
- Consumer cũ có thể vẫn chạy trong rollout window.

### 18.2. Cập nhật contract và test

- Tăng contract/schema revision theo policy.
- Thêm payload ON_HOLD vào producer tests.
- Thêm consumer test cho unknown enum ở consumer cũ.
- Cập nhật consumer mới để xử lý ON_HOLD theo business rule.
- Giữ fixture CREATED/CONFIRMED/CANCELLED.
- Thêm replay test cho event cũ.
- Kiểm tra duplicate và ordering theo aggregate key.

### 18.3. Rollout

Có thể triển khai consumer mới có khả năng hiểu ON_HOLD trước, sau đó mới bật producer phát giá trị mới. Nếu provider-first là bắt buộc, cần chứng minh consumer cũ có thể xử lý unknown enum an toàn hoặc dùng versioned event/topic.

### 18.4. Release evidence

Lưu producer digest, consumer versions, schema revision, compatibility direction, payload fixture IDs, replay results và consumer lag. Không kết luận tương thích chỉ từ việc schema registry chấp nhận revision mới.

## 19. Checklist quản lý test khi contract thay đổi

### 19.1. Trước khi thay đổi

- [ ] Contract/schema revision hiện tại được xác định.
- [ ] Change request và ngày hiệu lực được phê duyệt.
- [ ] Producer và consumer inventory được cập nhật.
- [ ] Support window và sunset policy được xác định.
- [ ] Breaking/non-breaking và semantic impact được đánh giá.
- [ ] Provider-first, consumer-first và mixed rollout được xem xét.
- [ ] Historical payload và replay window được xác định.

### 19.2. Khi cập nhật test

- [ ] API request/response và error contract được cập nhật.
- [ ] Schema reader/writer compatibility được kiểm tra.
- [ ] Enum, null, default, required và unknown field được kiểm tra.
- [ ] Event ordering, duplicate, retry và replay được xem xét.
- [ ] Consumer contracts và provider verification được cập nhật.
- [ ] Mock, stub, fixture và generated client được đồng bộ.
- [ ] Test ID, contract revision và source commit được liên kết.
- [ ] Behavior cũ còn được hỗ trợ vẫn có regression coverage.

### 19.3. Trước release và sau deploy

- [ ] Version matrix có đủ cặp Supported.
- [ ] Compatibility directions bắt buộc đã Pass.
- [ ] Migration/rollback được kiểm tra.
- [ ] Event backlog và historical payload có thể được đọc.
- [ ] NOT_RUN/BLOCKED không bị tính là Pass.
- [ ] Release evidence chứa provider/consumer/schema digest.
- [ ] Telemetry theo dõi consumer adoption và version cũ.
- [ ] Deprecation/sunset chỉ thực hiện sau khi xác minh consumer migration.

## Kết luận

Khi API, schema hoặc event contract thay đổi, test cần bảo vệ cả producer, consumer và giai đoạn rollout lệch phiên bản. Nhóm phải biết consumer nào còn được hỗ trợ, xác định chiều backward/forward compatibility, kiểm tra cấu trúc lẫn semantics và giữ payload lịch sử để thử reader mới hoặc replay.

Contract test, schema compatibility test, event replay và integration test bổ sung cho nhau. Version matrix phải gắn với support policy và artifact digest; CI cần phát hiện breaking change, verify contract consumer và báo cáo từng cặp phiên bản. Chỉ khi mọi consumer bắt buộc được xác minh, migration/rollback có bằng chứng và consumer cũ đã rời support window theo policy, nhóm mới nên loại bỏ contract cũ.
