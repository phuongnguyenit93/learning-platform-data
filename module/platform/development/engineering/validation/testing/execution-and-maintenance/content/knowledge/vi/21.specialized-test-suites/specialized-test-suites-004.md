# Tổ chức ma trận phiên bản trong kiểm thử tương thích và hợp đồng

Một dịch vụ có thể hoạt động đúng với phiên bản hiện tại của chính nó nhưng vẫn làm hỏng tích hợp khi kết nối với client, consumer, SDK hoặc schema ở phiên bản khác. Lỗi thường xuất hiện trong giai đoạn nâng cấp lệch nhịp: provider đã triển khai bản mới trong khi một số consumer chưa nâng cấp; event schema đã thêm field nhưng consumer cũ không xử lý được; hoặc API vẫn giữ endpoint nhưng thay đổi semantics của response.

Kiểm thử tương thích và kiểm thử hợp đồng giúp phát hiện những vấn đề này trước khi phát hành. Ma trận phiên bản xác định **những cặp hoặc tổ hợp phiên bản cần kiểm tra**, còn contract xác định **các hành vi và cấu trúc mà hai phía đã cam kết với nhau**. Một ma trận tốt phải phản ánh chính sách hỗ trợ thực tế, bao gồm chiều tương thích, cấu hình triển khai, schema, runtime và các phiên bản còn được sử dụng.

Bài viết trình bày cách xác định phạm vi phiên bản, xây dựng ma trận provider/consumer, kiểm tra backward và forward compatibility, tổ chức consumer-driven contract và provider verification, chọn tổ hợp có kiểm soát để tránh bùng nổ số lượng test, tích hợp vào CI/CD và lưu bằng chứng theo từng cặp phiên bản.

## 1. Phân biệt kiểm thử tương thích và kiểm thử hợp đồng

Hai loại kiểm thử liên quan chặt chẽ nhưng trả lời các câu hỏi khác nhau.

| Loại kiểm thử | Câu hỏi chính | Phạm vi |
|---|---|---|
| Compatibility testing | Hai phiên bản hoặc cấu hình có thể cùng hoạt động theo chính sách hỗ trợ không? | Cặp phiên bản, runtime, protocol, database, client và môi trường. |
| Contract testing | Một phía có tuân thủ giao diện và hành vi mà phía kia phụ thuộc không? | Request, response, event, schema, status, headers và semantics. |
| Integration testing | Các thành phần thật có phối hợp đúng trong một luồng không? | Nhiều service/dependency và side effect. |
| End-to-end testing | Người dùng hoặc hệ thống tích hợp có hoàn thành workflow không? | Toàn bộ hành trình qua các lớp. |

Contract test có thể chạy nhanh và cô lập hơn integration test. Nó kiểm tra ranh giới giữa hai thành phần theo những tương tác đã khai báo. Compatibility test dùng kết quả contract cùng môi trường phiên bản thật để xác nhận những tổ hợp nằm trong support policy.

### 1.1. Ví dụ về khác biệt

Một consumer gọi endpoint GET /orders và chỉ dùng các field id, status. Provider thêm field createdBy. Contract test có thể xác nhận response mới vẫn đáp ứng consumer cũ.

Tuy nhiên, nếu provider đổi cách phân trang, thay meaning của status hoặc yêu cầu một header mới, schema có thể vẫn hợp lệ nhưng consumer vẫn hỏng. Compatibility test cần kiểm tra cả cấu trúc lẫn semantics mà consumer dựa vào.

### 1.2. Không phải mọi cặp phiên bản đều cần được hỗ trợ

Chính sách sản phẩm có thể chỉ hỗ trợ consumer hiện tại và một số phiên bản trước đó. Ma trận phải phản ánh cam kết này. Không nên mở rộng phạm vi kiểm thử thành mọi phiên bản từng tồn tại nếu chúng đã hết hỗ trợ, trừ khi có yêu cầu migration hoặc backward compatibility đặc biệt.

## 2. Xác định chính sách phiên bản được hỗ trợ

Ma trận chỉ có ý nghĩa khi biết phiên bản nào phải tương thích và trong thời gian nào.

### 2.1. Xác định support window

Một support policy thường cần nêu:

- Phiên bản provider hiện tại.
- Phiên bản consumer/client tối thiểu còn được hỗ trợ.
- Phiên bản cũ nhất còn nhận security hoặc compatibility fixes.
- Phiên bản LTS hoặc release được hỗ trợ dài hạn.
- Phiên bản sắp hết hỗ trợ và ngày sunset.
- Protocol/API version được duy trì độc lập với application release.
- Quy tắc hỗ trợ SDK, browser, runtime hoặc database.

Ví dụ minh họa: API provider hỗ trợ client hiện tại và hai minor release trước; SDK LTS được duy trì lâu hơn; API major cũ sẽ ngừng nhận request sau một ngày sunset đã công bố. Đây là policy của sản phẩm, không phải quy tắc tự động suy ra từ số phiên bản.

### 2.2. SemVer là tín hiệu, không phải bằng chứng tương thích

Semantic Versioning quy ước major, minor và patch để truyền đạt mức độ thay đổi. Nhưng một hệ thống vẫn có thể vô tình tạo breaking change trong minor release, hoặc có thể duy trì tương thích trong một major release thông qua adapter.

Ma trận nên dựa vào contract và support policy đã công bố, không chỉ dựa vào việc số major/minor có thay đổi hay không.

### 2.3. Tách application version và contract version

Một ứng dụng có thể phát hành nhiều lần nhưng vẫn dùng cùng API version. Ngược lại, một application release có thể hỗ trợ nhiều API version.

Theo dõi riêng:

- Application/build version.
- API version hoặc protocol version.
- Schema/event version.
- Consumer/client version.
- SDK version.
- Database schema version.

Không gộp các version này thành một nhãn duy nhất vì chúng có vòng đời và quy tắc tương thích khác nhau.

### 2.4. Định nghĩa trạng thái support

Có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa | Kỳ vọng kiểm thử |
|---|---|---|
| Supported | Đang nằm trong phạm vi hỗ trợ chính thức. | Có test bắt buộc và release gate. |
| Maintenance | Chỉ nhận sửa lỗi hoặc security theo policy. | Giữ bộ compatibility tối thiểu. |
| Deprecated | Vẫn hoạt động nhưng đã có thông báo ngừng hỗ trợ. | Kiểm tra warning, migration path và sunset behavior. |
| End-of-life | Không còn cam kết hỗ trợ. | Không bắt buộc trong gate thông thường; có thể giữ test migration riêng. |
| Experimental | Có thể thay đổi, chưa cam kết ổn định. | Test riêng, không trộn với support matrix chính thức. |

Trạng thái cần có owner và ngày hiệu lực để tránh mỗi nhóm tự diễn giải khác nhau.

## 3. Xác định các chiều của ma trận

Một ma trận phiên bản có thể có nhiều trục. Chọn trục theo ranh giới có khả năng tạo lỗi tương thích.

### 3.1. Các trục phổ biến

- Provider/service version.
- Consumer/application version.
- API hoặc protocol version.
- Event/message schema version.
- SDK/client library version.
- Database engine và schema version.
- Runtime như JDK hoặc .NET.
- Browser và operating system.
- Feature profile hoặc configuration profile.
- Authentication mode hoặc tenant policy nếu ảnh hưởng contract.

Không đưa mọi biến môi trường vào ma trận chỉ vì chúng tồn tại. Mỗi chiều cần có lý do kỹ thuật hoặc sản phẩm để kiểm tra.

### 3.2. Producer và consumer là hai vai trò

Trong một tích hợp, producer phát dữ liệu hoặc cung cấp API; consumer nhận và diễn giải dữ liệu đó. Một service có thể là consumer của API khác và đồng thời là producer của event downstream.

Ma trận cần ghi rõ vai trò cho từng cặp. Nhãn “version 2 tương thích version 3” không đủ nếu không biết version nào là provider, version nào là consumer và chiều triển khai nào đang được kiểm tra.

### 3.3. Ví dụ ma trận provider/consumer

Giả sử provider có các bản P3 và P4, consumer có C2, C3 và C4. Ma trận cần thể hiện cặp nào thuộc support policy:

| Provider | Consumer C2 | Consumer C3 | Consumer C4 |
|---|---:|---:|---:|
| P3 | Supported | Supported | Unsupported |
| P4 | Supported | Supported | Supported |

Các ô Supported phải có test evidence. Ô Unsupported cần ghi rõ lý do và không nên bị hiểu nhầm là test đã Pass. Có thể dùng trạng thái Not applicable hoặc Out of support cùng reason code.

### 3.4. Tổ hợp cấu hình cũng là execution target

Nếu provider/consumer pair phải chạy trên nhiều runtime hoặc database, mỗi tổ hợp cần được thể hiện rõ. Ví dụ P4/C3 trên JDK 17/PostgreSQL 15 là một target khác P4/C3 trên JDK 21/PostgreSQL 16.

Chỉ nhân các chiều thực sự được yêu cầu. Nếu một runtime chỉ được hỗ trợ với một số database version, ghi constraint đó thay vì tạo mọi tổ hợp Cartesian không hợp lệ.

## 4. Backward compatibility và forward compatibility

Các thuật ngữ backward và forward có thể được dùng theo góc nhìn khác nhau. Luôn định nghĩa rõ phía nào được nâng cấp và phía nào phải tiếp tục hoạt động.

### 4.1. Tương thích theo chiều provider mới, consumer cũ

Đây là trường hợp provider được nâng cấp trước trong khi consumer cũ vẫn đang chạy. Provider mới cần tiếp tục phục vụ các request và response mà consumer cũ hiểu được.

Ví dụ: provider P4 được triển khai trong khi consumer C2 chưa nâng cấp. Cặp P4/C2 cần được kiểm tra nếu support policy cho phép.

### 4.2. Tương thích theo chiều consumer mới, provider cũ

Đây là trường hợp consumer được nâng cấp trước hoặc cần hỗ trợ provider cũ trong quá trình rollout. Consumer mới cần xử lý response/event từ provider cũ theo contract.

Ví dụ: consumer C4 được triển khai trước khi tất cả provider instance chuyển từ P3 sang P4. Cặp P3/C4 cần được kiểm tra nếu rollout strategy yêu cầu.

### 4.3. Ma trận hai chiều

| Chiều | Thành phần được nâng cấp | Thành phần còn cũ | Rủi ro chính |
|---|---|---|---|
| Provider-first | Provider | Consumer | Provider mới phá request/response cũ. |
| Consumer-first | Consumer | Provider | Consumer mới yêu cầu field hoặc behavior chưa có ở provider cũ. |
| Mixed rollout | Một phần instance của cả hai | Các instance chạy lệch version | Request/event đi tới nhiều version trong cùng thời gian. |

Không suy ra một chiều tương thích từ chiều còn lại. Nếu sản phẩm cho phép rollout theo cả hai hướng, cần kiểm tra cả hai.

### 4.4. Tương thích schema có semantics riêng

Với schema serialization, backward compatibility thường mô tả reader mới có thể đọc data được ghi bởi writer cũ; forward compatibility mô tả reader cũ có thể đọc data do writer mới tạo. Full compatibility thường yêu cầu cả hai chiều.

Đối với API, cách dùng thuật ngữ có thể dựa trên provider/consumer rollout. Trong tài liệu và report, nên ghi rõ định nghĩa thay vì chỉ ghi “backward pass”.

## 5. Xây dựng ma trận theo cặp thay vì chỉ theo version đơn lẻ

Một danh sách các phiên bản được hỗ trợ không chứng minh các cặp hoạt động cùng nhau. Compatibility là thuộc tính của quan hệ giữa các thành phần.

### 5.1. Mô hình cặp provider-consumer

Mỗi row của execution matrix có thể gồm:

- Provider artifact/version.
- Consumer artifact/version.
- Contract artifact/version.
- Protocol/API version.
- Schema version.
- Environment/runtime.
- Direction of compatibility.
- Support status.
- Test suite/profile.
- Expected result.

Một cặp cần có identity ổn định để report và rerun có thể đối chiếu.

### 5.2. Thêm contract artifact vào identity

Nếu consumer C3 phát hành hai contract khác nhau ở hai commit, kết quả provider verification cần gắn với đúng contract revision. Không chỉ gắn với tên consumer version.

Contract artifact nên được lưu bất biến, có checksum hoặc version và tham chiếu đến source commit đã tạo ra nó.

### 5.3. Tách kết quả contract và kết quả integration

Provider có thể Pass contract verification nhưng integration test vẫn Fail do authentication, network, routing, database hoặc configuration. Report cần phân biệt các lớp này để biết compatibility contract đã sai hay môi trường tích hợp đang lỗi.

## 6. Consumer-driven contract testing

Consumer-driven contract testing (CDCT) ghi lại các tương tác mà consumer thực sự phụ thuộc, sau đó yêu cầu provider xác minh rằng nó vẫn đáp ứng các kỳ vọng đó.

### 6.1. Consumer tạo contract từ hành vi cần dùng

Consumer test chạy với mock provider hoặc mock server. Test mô tả request và phần response mà consumer cần:

- HTTP method và path.
- Headers hoặc authentication context liên quan.
- Request body hoặc query parameters.
- Response status.
- Response headers quan trọng.
- Các field và semantics mà consumer đọc.
- Provider state cần có trước tương tác.

Contract nên phản ánh dependency thực tế của consumer. Nếu consumer không dùng một field, không nên tạo expectation không cần thiết khiến provider bị khóa vào chi tiết implementation.

### 6.2. Contract được version hóa và publish

Sau khi consumer test Pass, contract artifact được publish cùng metadata:

- Consumer name và version.
- Provider name.
- Contract revision/checksum.
- Source commit.
- Build ID.
- Thời điểm tạo.
- Target environment hoặc profile nếu contract phụ thuộc cấu hình.

Không ghi đè contract artifact cũ. Provider cần biết chính xác contract nào đang được verify.

### 6.3. Provider verification

Provider verification tải contract đã publish, thiết lập provider state cần thiết rồi gửi request thực tới provider build đang kiểm tra. Provider response được so với expectation trong contract.

Ví dụ provider state có thể tạo một order đã xác nhận, chuẩn bị một account còn số dư hoặc cấu hình quyền truy cập. State setup phải deterministic và không phụ thuộc dữ liệu từ test khác.

### 6.4. Contract test không thay thế mọi integration test

Contract test kiểm tra tương tác được mô tả. Nó không chứng minh mọi workflow, tải, bảo mật, persistence hoặc failure mode đều đúng. Những hành vi đó cần component/integration/resilience test tương ứng.

### 6.5. Không tạo contract chỉ để phản chiếu mock

Nếu mock được viết riêng theo implementation của consumer mà không xuất phát từ hành vi thực sự cần dùng, contract có thể khóa provider vào chi tiết không cần thiết. Mỗi expectation nên có lý do nghiệp vụ hoặc kỹ thuật rõ ràng.

## 7. Provider verification và quản lý provider state

Provider verification cần kiểm tra contract trên provider artifact cụ thể và dữ liệu trạng thái được kiểm soát.

### 7.1. Provider state phải độc lập

Mỗi interaction nên khai báo state trước khi gửi request. Ví dụ:

- Order ID cụ thể tồn tại với trạng thái CONFIRMED.
- User có role READ_REPORT.
- Product không có inventory.
- Token hợp lệ với scope cần thiết.

State setup cần có namespace riêng, reset hoặc transaction strategy phù hợp. Không để interaction phụ thuộc thứ tự chạy.

### 7.2. Kiểm tra response semantics

Ngoài status code, xác minh:

- Content type.
- Field bắt buộc và optional.
- Nullability.
- Enum values.
- Error format.
- Pagination/cursor behavior.
- Idempotency behavior.
- Headers như ETag, Location hoặc Retry-After khi contract có yêu cầu.

Một response có JSON parse được chưa chắc tương thích.

### 7.3. Provider state không được làm yếu assertion

Tránh tạo fixture quá rộng khiến mọi request luôn trả response mong đợi. State phải mô phỏng điều kiện mà consumer thực sự gặp, bao gồm cả trường hợp không tồn tại, không đủ quyền hoặc trạng thái conflict nếu consumer phụ thuộc vào chúng.

### 7.4. Verify nhiều contract consumer

Một provider thường có nhiều consumer. Provider verification phải chạy trên toàn bộ contract còn hiệu lực trong support policy. Khi một contract fail, report phải chỉ ra consumer/version/interaction nào không còn được đáp ứng.

## 8. Kiểm thử schema và API evolution

Schema evolution là nguồn breaking change phổ biến. Việc thêm một field thường an toàn trong một số contract, nhưng không phải lúc nào cũng vậy.

### 8.1. JSON và REST API

Khi thêm field response, consumer cũ thường có thể bỏ qua nếu parser cho phép unknown fields. Nhưng một số client dùng strict deserialization sẽ reject field lạ.

Khi thêm field request bắt buộc, consumer cũ không gửi field đó có thể bị lỗi. Thường an toàn hơn khi thêm optional field trước, triển khai provider chấp nhận cả dạng cũ và mới, rồi mới nâng consumer.

Kiểm tra:

- Required/optional field.
- Nullability và default.
- Type và range.
- Enum expansion.
- Unknown field handling.
- Error response structure.
- Content negotiation và media type.
- Path/query/header compatibility.

### 8.2. Protobuf

Với Protocol Buffers, field number là một phần quan trọng của wire format. Không tái sử dụng field number đã xóa; reserve number và tên khi cần. Thay đổi type hoặc semantics có thể phá tương thích dù code vẫn compile.

Test schema cần dùng message được serialize từ phiên bản cũ và parse bằng phiên bản mới, đồng thời kiểm tra chiều ngược lại nếu support policy yêu cầu.

### 8.3. Avro

Avro schema resolution phụ thuộc writer schema, reader schema và default value. Khi thêm field, reader schema cần default phù hợp để đọc data cũ theo policy. Kiểm tra compatibility mode của registry và thực hiện test read/write giữa các schema version cụ thể.

### 8.4. JSON Schema

JSON Schema có thể ràng buộc required, type, enum, pattern, additionalProperties và nested object. Thay đổi một constraint có thể biến payload trước đây hợp lệ thành invalid.

Không chỉ validate sample mới. Dùng corpus payload từ phiên bản đang hỗ trợ để xác minh schema mới vẫn chấp nhận dữ liệu hợp lệ cũ theo contract.

### 8.5. Enum và unknown value

Consumer có thể gặp enum value mới khi provider được nâng cấp trước. Nếu consumer dùng exhaustive switch hoặc strict parser, response có thể fail. Test cần xác minh policy cho unknown enum: fallback, preserve raw value, log warning hoặc reject rõ ràng.

Không âm thầm map mọi giá trị lạ thành một trạng thái nghiệp vụ khác nếu có nguy cơ làm sai dữ liệu.

## 9. Kiểm thử event và message contract

Với hệ thống event-driven, producer và consumer có thể triển khai lệch thời điểm. Event schema cần tương thích trong toàn bộ thời gian message cũ còn nằm trong queue, replay log hoặc data lake.

### 9.1. Các thành phần của event contract

Một event contract nên xác định:

- Event name/type.
- Schema version.
- Event ID và aggregate/resource ID.
- Occurred-at timestamp và semantics.
- Required/optional fields.
- Key/partitioning rule.
- Ordering scope.
- Delivery and duplicate expectations.
- Error/retry/dead-letter behavior.
- Versioning và deprecation policy.

### 9.2. Producer mới, consumer cũ

Test producer mới phát event với field được thêm hoặc enum value mới; consumer cũ phải xử lý theo support policy. Nếu consumer không thể bỏ qua field mới, rollout cần có bước triển khai consumer trước hoặc dùng versioned event.

### 9.3. Consumer mới, event cũ

Test consumer mới đọc payload được tạo bởi producer cũ, bao gồm field vắng mặt, default và schema version cũ. Nếu consumer cần migrate dữ liệu hoặc replay event history, phải kiểm tra cả payload cũ đang lưu trữ.

### 9.4. Duplicate và ordering

Contract có thể quy định at-least-once delivery và consumer idempotency. Test cần gửi cùng event ID nhiều lần và xác minh side effect chỉ xảy ra theo invariant. Nếu ordering được bảo đảm trong partition hoặc aggregate key, test phải kiểm tra đúng phạm vi đó, không giả định thứ tự toàn cục.

### 9.5. Replay compatibility

Consumer mới có thể phải đọc event đã lưu từ nhiều tháng trước. Tạo fixture đại diện cho các schema version còn nằm trong retention window và replay chúng qua consumer build mới.

## 10. Database schema và migration compatibility

Database deployment thường có thời gian chạy song song giữa application version cũ và mới. Migration cần hỗ trợ giai đoạn đó.

### 10.1. Expand-and-contract

Một quy trình thường dùng:

1. Expand: thêm cột/table/index mới theo cách không phá ứng dụng cũ.
2. Deploy code có thể đọc/ghi theo cách tương thích cả schema cũ và mới.
3. Backfill dữ liệu.
4. Chuyển traffic sang code mới.
5. Xác minh không còn consumer phụ thuộc schema cũ.
6. Contract: xóa cột hoặc constraint cũ trong release sau.

Không xóa hoặc rename cột ngay khi ứng dụng mới được deploy nếu instance cũ vẫn đang chạy.

### 10.2. Ma trận application/schema

| Application | Schema cũ | Schema mở rộng | Schema sau contract |
|---|---:|---:|---:|
| App cũ | Supported | Cần xác minh | Thường unsupported |
| App bridge | Cần xác minh | Supported | Cần xác minh |
| App mới | Có thể hỗ trợ trong giai đoạn chuyển đổi | Supported | Supported |

Các ô phụ thuộc migration strategy thực tế. Không coi một migration đã Pass trên database trống là đủ chứng minh tương thích với dữ liệu production cũ.

### 10.3. Kiểm tra dữ liệu cũ và rollback

Dùng snapshot hoặc fixture từ schema version trước. Kiểm tra migration giữ dữ liệu, index, constraint và semantics. Nếu rollback được hỗ trợ, kiểm tra cả khả năng ứng dụng cũ chạy lại sau rollback; nếu migration destructive không thể rollback, cần quy trình forward-fix rõ ràng.

## 11. Giảm bùng nổ tổ hợp của ma trận

Nếu có nhiều trục version, Cartesian product có thể tạo hàng trăm hoặc hàng nghìn tổ hợp. Không phải tổ hợp nào cũng có giá trị kiểm thử như nhau.

### 11.1. Full matrix

Chạy mọi tổ hợp hợp lệ khi:

- Số version ít.
- Rủi ro cao.
- Các chiều có tương tác mạnh.
- Đang thay đổi protocol/schema nền tảng.
- Cần chứng minh support cho từng cặp được công bố.

Không tạo test cho combination bị policy loại hoặc không thể tồn tại trong triển khai thực tế.

### 11.2. Pairwise testing

Pairwise chọn tập tổ hợp sao cho mọi cặp giá trị giữa các chiều xuất hiện ít nhất một lần. Nó giảm số lượng test so với Cartesian product nhưng không bảo đảm phát hiện lỗi chỉ xuất hiện khi ba hoặc nhiều chiều tương tác.

Dùng pairwise cho chiều cấu hình tương đối độc lập, sau khi đã giữ lại các cặp provider/consumer bắt buộc. Không để pairwise loại bỏ một compatibility direction quan trọng.

### 11.3. Risk-based selection

Ưu tiên tổ hợp có rủi ro cao:

- Provider mới với consumer cũ nhất còn được hỗ trợ.
- Consumer mới với provider cũ trong rollout window.
- Phiên bản LTS.
- Schema version có thay đổi breaking-sensitive.
- Runtime/database version mới được nâng cấp.
- Consumer có traffic hoặc mức độ quan trọng cao.
- Cặp từng có defect production.
- Tổ hợp được dùng bởi nhiều tenant hoặc integration lớn.

### 11.4. Boundary version

Các phiên bản ở biên support window thường quan trọng hơn một phiên bản ở giữa. Kiểm tra phiên bản tối thiểu còn hỗ trợ, phiên bản hiện tại, phiên bản LTS và phiên bản ngay trước/sau thay đổi lớn.

### 11.5. Không dùng pairwise để thay thế contract verification

Contract của từng consumer còn hiệu lực cần được verify với provider tương ứng. Pairwise phù hợp để giảm các chiều môi trường phụ trợ; nó không nên loại bỏ một consumer contract bắt buộc.

## 12. Xây dựng version matrix có thể tái lập

Ma trận cần được sinh từ metadata có version và được lưu cùng build.

### 12.1. Khai báo policy bằng dữ liệu

Ví dụ manifest minh họa:

~~~yaml
provider: orders-api
providerVersion: 4.2.0
consumers:
  - name: checkout
    version: 3.8.0
    contract: checkout-orders-3.8.0.json
    support: supported
    directions:
      - provider-first
  - name: mobile
    version: 2.6.0
    contract: mobile-orders-2.6.0.json
    support: supported
    directions:
      - provider-first
      - consumer-first
environment:
  runtime: jdk21
  database: postgres16
matrixRevision: 7
~~~

Manifest thực tế cần chứa checksum của contract artifact, source commit, schema version và các constraint của môi trường.

### 12.2. Pin artifact, không dùng latest

Không dùng tag latest hoặc version range không được khóa trong test tương thích. Nếu artifact thay đổi giữa lúc manifest được tạo và lúc worker chạy, kết quả không còn tái lập.

Lưu artifact digest hoặc immutable build identifier để xác nhận đúng binary đã được test.

### 12.3. Snapshot support policy

Lưu phiên bản support policy dùng để tạo matrix. Khi policy thay đổi, tạo matrix revision mới. Một run cũ phải có thể được hiểu theo policy tại thời điểm nó được lập kế hoạch.

### 12.4. Validate matrix trước khi dispatch

Kiểm tra:

- Mỗi cặp provider/consumer có support status rõ.
- Mọi cặp Supported đều được chọn hoặc có exemption được duyệt.
- Contract artifact tồn tại và checksum đúng.
- Compatibility direction được khai báo.
- Không có version range mơ hồ.
- Các environment combination hợp lệ.
- Số lượng execution khớp manifest.

Nếu thiếu contract hoặc policy, đánh dấu planning error thay vì bỏ qua cặp đó.

## 13. Tổ chức các tầng kiểm thử trong suite chuyên biệt

Một suite compatibility/contract hiệu quả thường có nhiều tầng, từ kiểm tra rẻ đến kiểm tra tích hợp thực tế.

| Tầng | Nội dung | Thời điểm phù hợp |
|---|---|---|
| Static contract/schema validation | Lint OpenAPI, JSON Schema, Protobuf/Avro và compatibility rule. | Mỗi pull request. |
| Consumer contract test | Consumer tạo expectation và contract artifact. | Khi consumer thay đổi. |
| Provider verification | Provider build verify các contract consumer đang hỗ trợ. | Khi provider thay đổi. |
| Pairwise compatibility test | Các cặp phiên bản và cấu hình đại diện. | PR quan trọng, nightly hoặc release. |
| Full support matrix | Tất cả cặp bắt buộc trong support policy. | Nightly, pre-release hoặc release gate. |
| Integration/E2E | Workflow xuyên nhiều thành phần thật. | Release, staging và thay đổi rủi ro cao. |

### 13.1. Chạy nhanh trên pull request

PR có thể chạy schema lint, consumer contract test và provider verification cho contract bị ảnh hưởng. Với thay đổi protocol hoặc schema nền tảng, mở rộng sang các cặp phiên bản có liên quan.

### 13.2. Nightly và release matrix

Nightly có thể chạy pairwise hoặc risk-based trên các runtime/database được hỗ trợ. Trước release, chạy full matrix của các cặp Supported hoặc một tập được release policy phê duyệt.

### 13.3. Không dùng kết quả cũ cho artifact mới

Provider verification Pass trên build cũ không chứng minh build mới vẫn tương thích. Cache kết quả chỉ khi key bao gồm provider digest, consumer contract digest, environment và test suite revision.

## 14. Quy tắc rollout và deprecation

Ma trận không chỉ dùng trước release; nó còn hỗ trợ quá trình chuyển đổi phiên bản.

### 14.1. Triển khai theo thứ tự tương thích

Với một thay đổi cần consumer mới, thường triển khai provider có khả năng hỗ trợ cả contract cũ và mới trước; sau đó nâng consumer; cuối cùng mới loại bỏ behavior cũ khi hết support window.

Nếu rollout yêu cầu consumer-first, provider cũ phải hỗ trợ request mới hoặc có adapter phù hợp. Ma trận cần kiểm tra đúng trình tự này.

### 14.2. Deprecation có thời hạn

Khi deprecate API hoặc event field, ghi:

- Phiên bản bắt đầu deprecate.
- Thông báo hoặc warning.
- Phiên bản/ngày dự kiến sunset.
- Consumer còn sử dụng.
- Owner chịu trách nhiệm migration.
- Điều kiện cho phép xóa behavior cũ.

Test có thể xác minh warning header, metric usage hoặc log deprecation, nhưng không nên coi warning là bằng chứng consumer đã migrate.

### 14.3. Chỉ xóa contract cũ khi support policy cho phép

Trước khi bỏ một contract, xác minh không còn consumer được hỗ trợ phụ thuộc vào nó. Dùng contract registry, usage telemetry và danh sách consumer đã đăng ký. Consumer không hoạt động trong một khoảng thời gian ngắn chưa chắc đã ngừng tồn tại.

### 14.4. Sunset test

Khi phiên bản hết hỗ trợ, kiểm tra behavior theo policy: thông báo rõ, response status phù hợp hoặc migration guidance. Không để version cũ âm thầm trả dữ liệu sai hoặc tiếp tục được tính như một target Supported.

## 15. Quản lý dữ liệu và provider state cho ma trận lớn

Ma trận có thể tạo ra nhiều test execution chạy song song. Fixture cần nhất quán nhưng được cô lập theo cặp và attempt.

### 15.1. Fixture theo contract revision

Mỗi contract interaction nên có state setup độc lập. Lưu fixture version hoặc data revision để provider verification trên các build khác nhau dùng cùng điều kiện.

### 15.2. Namespace theo pair

Tạo namespace chứa run ID, provider version, consumer version và interaction ID. Không dùng cùng một order ID hoặc account ID cho nhiều cặp đang chạy song song.

### 15.3. Dữ liệu đại diện cho phiên bản cũ

Giữ payload mẫu từ schema version cũ còn được hỗ trợ. Bao gồm field bị thiếu, default, enum cũ, nullability và dữ liệu biên. Không chỉ generate payload theo schema mới nhất.

### 15.4. Cleanup và retention

Dọn dữ liệu sau test theo namespace. Giữ contract artifact, failing payload đã redaction, provider response và metadata đủ để điều tra. Không lưu token, thông tin cá nhân hoặc payload nhạy cảm ngoài retention policy.

## 16. Báo cáo kết quả theo từng cặp phiên bản

Một report chỉ ghi “compatibility suite Pass” là chưa đủ. Cần xác định cặp nào đã chạy và cặp nào chưa được kiểm tra.

### 16.1. Các trường cần có

- Run ID và commit/build ID.
- Provider name, version và artifact digest.
- Consumer name, version và artifact digest.
- Contract/schema version và checksum.
- Compatibility direction.
- Environment/runtime/database.
- Test suite revision.
- Start/end time.
- Outcome và failure category.
- Exemption hoặc reason nếu không chạy.
- Trace/log/artifact references.

### 16.2. Trạng thái kết quả

Có thể dùng:

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Cặp phiên bản đã chạy và đáp ứng contract/compatibility assertion. |
| FAIL | Đã chạy và phát hiện vi phạm. |
| NOT_RUN | Cặp thuộc phạm vi nhưng chưa được thực thi. |
| EXEMPTED | Không chạy theo exemption đã được duyệt và có lý do. |
| UNSUPPORTED | Cặp ngoài support policy. |
| BLOCKED | Không thể kiểm tra do setup hoặc artifact thiếu. |
| FLAKY | Có attempt không ổn định; cần giữ lịch sử từng attempt. |

Không gộp NOT_RUN, EXEMPTED và UNSUPPORTED thành Pass. Chúng có ý nghĩa khác nhau khi đánh giá coverage.

### 16.3. Reconciliation

Đối chiếu tập cặp Supported trong policy với các cặp PASS, FAIL, NOT_RUN và BLOCKED. Một release gate chỉ đạt khi mọi cặp bắt buộc có kết quả được chấp nhận hoặc exemption hợp lệ.

Nếu contract artifact thiếu, không được tính provider verification là Pass chỉ vì test runner không tìm thấy interaction.

## 17. Ví dụ tổ chức ma trận cho API provider và nhiều consumer

Giả sử provider Orders API có P3 và P4. Ba consumer là Checkout C2, Mobile C3 và Reporting C1. Support policy yêu cầu P4 tiếp tục phục vụ cả ba consumer; rollout còn cho phép consumer mới chạy với P3 trong giai đoạn chuyển đổi.

Ma trận cặp có thể là:

| Provider | Consumer | Direction | Support | Suite bắt buộc |
|---|---|---|---|---|
| P3 | C2 | Consumer cũ với provider cũ | Supported trong migration window | Contract + integration smoke |
| P4 | C2 | Provider-first | Supported | Provider verification |
| P3 | C3 | Consumer-first | Supported trong migration window | Compatibility + contract |
| P4 | C3 | Current pair | Supported | Contract + integration |
| P4 | C1 | Provider-first | Supported | Provider verification |
| P3 | C1 | Ngoài support | Unsupported | Không nằm trong release gate |

Quy trình:

1. Consumer teams publish contract artifact gắn với version và commit.
2. Planner đọc support policy và tạo danh sách cặp Supported.
3. Contract verification chạy trên provider build P4 với mọi contract consumer đang hỗ trợ.
4. Compatibility suite chạy P3/C3 nếu rollout policy yêu cầu.
5. Schema test đọc payload cũ và mới theo từng schema version.
6. Integration smoke xác minh các luồng quan trọng trên những cặp rủi ro cao.
7. Report ghi PASS/FAIL/NOT_RUN cho từng cặp.
8. Release gate kiểm tra không còn cặp bắt buộc ở trạng thái NOT_RUN hoặc BLOCKED.

Nếu C3 contract Pass với P4 nhưng integration smoke Fail do authentication config, report phải giữ hai kết quả riêng. Điều này giúp nhóm xác định contract còn đúng nhưng cấu hình tích hợp cần sửa.

## 18. Checklist vận hành

### Trước khi lập ma trận

- [ ] Support window và ngày sunset được xác định.
- [ ] Provider, consumer, API và schema version được phân biệt.
- [ ] Các compatibility direction cần hỗ trợ được ghi rõ.
- [ ] Mỗi cặp có support status và owner.
- [ ] Runtime/database/configuration dimension có lý do đưa vào matrix.
- [ ] Contract artifact có version, commit và checksum.
- [ ] Version range và environment constraint không mơ hồ.

### Trước khi chạy suite

- [ ] Consumer contracts đã được publish.
- [ ] Provider state setup deterministic và độc lập.
- [ ] Schema compatibility rule được chọn đúng.
- [ ] Payload cũ và mới có fixture đại diện.
- [ ] Matrix snapshot và expected pair count đã được validate.
- [ ] Pairwise/risk selection không loại bỏ cặp bắt buộc.
- [ ] Artifact version/digest được pin.
- [ ] Namespace và cleanup tách biệt theo pair/attempt.

### Sau khi chạy

- [ ] Report có kết quả cho từng provider/consumer pair.
- [ ] Contract verification và integration result được tách riêng.
- [ ] NOT_RUN, BLOCKED và EXEMPTED có reason.
- [ ] Failure có contract revision, interaction và provider state.
- [ ] Compatibility direction được ghi trong report.
- [ ] Release gate đối chiếu với support policy snapshot.
- [ ] Deprecation và sunset có bằng chứng consumer migration.
- [ ] Contract artifact và test evidence được lưu theo retention policy.

## Kết luận

Ma trận phiên bản có giá trị khi nó mô tả đúng các cặp provider/consumer và chiều tương thích mà sản phẩm cam kết hỗ trợ. Cần tách application release, API/protocol version và schema version; xác định support window; lưu contract artifact bất biến; và kiểm tra riêng provider-first, consumer-first cùng các giai đoạn rollout lệch phiên bản.

Consumer-driven contract, provider verification, schema evolution test và integration test bổ sung cho nhau. Full matrix phù hợp với phạm vi nhỏ hoặc rủi ro cao; pairwise và risk-based selection giúp kiểm soát quy mô nhưng không được loại bỏ các cặp Supported bắt buộc. Khi mỗi kết quả gắn với đúng provider digest, consumer version, contract revision, direction và environment, nhóm có thể phát hiện breaking change trước rollout và chứng minh rõ phiên bản nào đã được kiểm tra trong CI/CD.
