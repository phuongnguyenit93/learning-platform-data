# Kiểm tra tương thích giữa phiên bản mới, phiên bản cũ và phụ thuộc

Một lần phát hành production hiếm khi chỉ có một phiên bản duy nhất hoạt động tại một thời điểm. Trong rolling deployment, một số instance đã chạy code mới trong khi instance khác vẫn chạy code cũ. Worker nền có thể được nâng cấp sau API. Mobile client có thể tiếp tục gửi request từ phiên bản phát hành nhiều tháng trước. Một dịch vụ phụ thuộc có thể đã đổi API hoặc schema trước khi consumer được cập nhật.

Nếu phiên bản mới chỉ tương thích với dependency mới, nhưng rollout vẫn còn instance cũ, một phần traffic có thể lỗi. Nếu producer bắt đầu phát event với giá trị mà consumer cũ không hiểu, message có thể bị đưa vào dead-letter queue. Nếu rollback binary nhưng schema hoặc cấu hình đã thay đổi theo hướng không tương thích, phiên bản cũ có thể không khởi động hoặc xử lý sai dữ liệu.

**Compatibility (tính tương thích)** là khả năng hai hay nhiều phiên bản thành phần tiếp tục trao đổi dữ liệu và thực hiện hợp đồng đã định trong một giai đoạn chuyển tiếp. Kiểm tra tương thích cần bao gồm ứng dụng, API, database schema, event/message, cấu hình, runtime, thư viện và dịch vụ phụ thuộc.

Trong Operational Readiness, nhóm cần chứng minh phiên bản cũ và mới có thể cùng tồn tại theo đúng thứ tự rollout, dependency đáp ứng yêu cầu của từng phiên bản, và có đường quay lui hoặc tiến lên an toàn khi phát hành không đạt mục tiêu.

## 1. Tương thích có nhiều chiều

Một phiên bản ứng dụng không chỉ tương tác với một database. Nó có thể gọi API nội bộ và bên ngoài, phát message, đọc cấu hình, dùng runtime, thư viện native, identity provider, cache, storage và agent giám sát.

Các chiều tương thích thường cần kiểm tra:

| Chiều | Điều cần xác minh | Ví dụ rủi ro |
|---|---|---|
| Application version | Code cũ và mới có thể cùng chạy trong rollout không? | Instance mới ghi định dạng mà instance cũ không đọc được |
| API contract | Provider và consumer hiểu request/response của nhau không? | Field bị đổi kiểu hoặc enum mới làm client cũ lỗi |
| Database schema | Code cũ/mới có thể hoạt động với schema đang tồn tại không? | Cột bị xóa khi worker cũ vẫn truy cập |
| Event/message schema | Producer và consumer có hiểu payload cũ/mới không? | Consumer không xử lý được event có field hoặc giá trị mới |
| Configuration | Key, kiểu, default và semantics có tương thích không? | Code mới yêu cầu key chưa được cấp trên mọi instance |
| Dependency version | Phiên bản thư viện, service và provider có đáp ứng hợp đồng không? | SDK mới bỏ API mà code cũ còn dùng |
| Runtime/platform | Binary có chạy trên runtime, OS, kernel hoặc kiến trúc đích không? | Image mới yêu cầu libc hoặc CPU instruction không có trên node |
| Security/identity | Token, certificate, cipher và quyền có tương thích không? | Certificate rotation khiến một số client không xác thực được |
| Operations | Agent, log format, metric và health check có hiểu phiên bản mới không? | Dashboard mất metric sau khi đổi tên label |

Không nên kết luận “tương thích” chỉ vì ứng dụng mới khởi động được. Cần kiểm tra các luồng giao tiếp thực tế và trạng thái chuyển tiếp khi nhiều phiên bản cùng tồn tại.

## 2. Backward compatibility và forward compatibility

Hai thuật ngữ này mô tả hướng tương thích giữa các phiên bản:

- **Backward compatibility (tương thích ngược):** phiên bản mới vẫn hiểu hoặc tiếp tục hỗ trợ dữ liệu, request hay hành vi từ phiên bản cũ.
- **Forward compatibility (tương thích xuôi):** phiên bản cũ có thể bỏ qua hoặc xử lý an toàn dữ liệu, field hay hành vi được tạo bởi phiên bản mới.

Ví dụ với JSON:

Phiên bản cũ gửi:

~~~json
{
  "orderId": "O-100",
  "status": "PAID"
}
~~~

Phiên bản mới thêm một field tùy chọn:

~~~json
{
  "orderId": "O-100",
  "status": "PAID",
  "source": "mobile"
}
~~~

Nếu consumer cũ bỏ qua field không biết, thay đổi có thể forward-compatible. Nếu consumer dùng strict schema và từ chối field lạ, thay đổi additive vẫn có thể phá vỡ consumer cũ.

Ngược lại, phiên bản consumer mới cần tiếp tục đọc payload cũ khi field source chưa tồn tại. Đây là backward compatibility. Nó có thể dùng default được định nghĩa rõ, nhưng không nên giả định rằng thiếu field đồng nghĩa với một giá trị cụ thể nếu semantics không cho phép.

Tương thích cần được đánh giá theo hợp đồng thực tế của producer và consumer, không chỉ theo việc một thay đổi trông có vẻ additive.

## 3. Lập compatibility matrix

Compatibility matrix ghi rõ tổ hợp phiên bản nào được phép cùng hoạt động. Đây là cơ sở để xác định thứ tự triển khai và giới hạn rollback.

Ví dụ cho một API Service và Payment Service:

| Consumer | Payment API v1 | Payment API v2 | Kết luận |
|---|---|---|---|
| Order API v1 | Đã kiểm thử, hỗ trợ | Chưa hỗ trợ field/contract mới | Chỉ dùng v1 |
| Order API v2 | Hỗ trợ trong chế độ tương thích | Đã kiểm thử | Có thể rollout theo từng bước |
| Worker v1 | Hỗ trợ | Không hiểu response mới | Phải nâng cấp worker trước khi chuyển provider |
| Worker v2 | Hỗ trợ | Hỗ trợ | Có thể dùng cả hai trong giai đoạn chuyển tiếp |

Matrix cần phản ánh ít nhất:

- Phiên bản ứng dụng và worker.
- Phiên bản schema database.
- Phiên bản API hoặc event schema của dependency.
- Cấu hình và feature flag bắt buộc.
- Runtime, base image và thư viện quan trọng.
- Kết quả kiểm thử cho từng tổ hợp được hỗ trợ.
- Tổ hợp bị cấm và lý do.

Không cần kiểm thử mọi tổ hợp có thể tưởng tượng nếu nhiều thành phần độc lập. Nhưng phải kiểm thử các tổ hợp thực sự có thể xuất hiện trong rollout, rollback, failover và vận hành hàng ngày.

### Ma trận rollout cơ bản

Với một thay đổi schema additive, ma trận tối thiểu có thể gồm:

| Application | Schema cũ | Schema đã expand | Schema sau contract |
|---|---|---|---|
| App cũ | Hoạt động hiện tại | Phải tiếp tục hoạt động | Không được phép nếu còn phụ thuộc schema cũ |
| App tương thích | Chỉ nếu được thiết kế hỗ trợ | Hoạt động | Không nhất thiết được hỗ trợ |
| App mới | Chỉ nếu có fallback tương thích | Hoạt động mục tiêu | Hoạt động nếu đã loại bỏ code cũ |

Matrix này cần được điều chỉnh theo migration thực tế. Sau contract, không nên giả định app cũ còn có thể rollback về schema đã bị loại bỏ.

## 4. Kiểm tra thứ tự rollout

Một trình tự an toàn thường mở rộng khả năng tương thích trước, sau đó chuyển consumer và producer theo từng bước:

~~~mermaid
flowchart TD
    A[Inventory versions and dependencies] --> B[Expand API/schema/config contract]
    B --> C[Deploy backward-compatible consumers]
    C --> D[Verify old and new consumers]
    D --> E[Deploy new producers or providers]
    E --> F[Shift traffic progressively]
    F --> G[Observe errors and compatibility signals]
    G --> H{All consumers migrated?}
    H -->|No| G
    H -->|Yes| I[Retire old contract after support window]
    I --> J[Verify and close release]
~~~

Thứ tự cụ thể phụ thuộc chiều thay đổi. Nếu provider mới vẫn hỗ trợ API cũ, có thể nâng provider trước. Nếu consumer mới cần API mới, phải bảo đảm provider đã triển khai và tương thích trước khi chuyển traffic sang consumer mới.

Với message-driven system, consumer thường cần được nâng cấp để hiểu payload mới trước khi producer phát payload đó. Nếu consumer cũ vẫn hoạt động, producer phải tiếp tục phát dạng mà consumer cũ hiểu hoặc triển khai cơ chế versioning/routing riêng.

Không nên dựa vào một thứ tự triển khai chung cho mọi thay đổi. Hãy viết trình tự cụ thể trong release plan và kiểm tra từng trạng thái trung gian.

## 5. API compatibility

API contract bao gồm method, path, header, authentication, request/response schema, status code, error format, pagination, ordering và semantics nghiệp vụ.

### Thay đổi thường có khả năng tương thích

Những thay đổi sau thường ít rủi ro hơn nếu consumer tuân thủ hợp đồng:

- Thêm endpoint mới mà không đổi endpoint cũ.
- Thêm response field tùy chọn mà consumer cũ bỏ qua field không biết.
- Thêm request field tùy chọn có default được định nghĩa rõ.
- Thêm metadata hoặc header không bắt buộc.
- Tăng giới hạn theo cách không làm thay đổi semantics hiện tại.

### Thay đổi có nguy cơ phá vỡ

- Xóa hoặc đổi tên field.
- Đổi kiểu dữ liệu hoặc format.
- Đổi đơn vị, timezone hoặc cách làm tròn.
- Thay đổi ý nghĩa của status code hoặc error code.
- Đổi trường bắt buộc thành tùy chọn hoặc ngược lại.
- Thêm enum value khi consumer dùng switch exhaustive.
- Đổi thứ tự mặc định hoặc semantics pagination.
- Thay đổi authentication scope, token audience hoặc certificate trust.
- Giảm rate limit hoặc timeout mà không thông báo.

Một thay đổi có thể giữ nguyên schema nhưng vẫn phá vỡ tương thích nếu thay đổi semantics. Ví dụ, field amount trước đây là đơn vị đồng nhưng phiên bản mới trả đơn vị nghìn đồng; kiểu number không đổi nhưng ý nghĩa đã khác.

## 6. Kiểm tra schema của API và message

Schema validation nên được tự động hóa trong CI và trong quy trình phát hành.

Với JSON hoặc REST:

- Kiểm tra required/optional fields.
- Kiểm tra type, format, range và nullability.
- Kiểm tra enum values và cách xử lý giá trị không biết.
- Kiểm tra unknown field policy.
- Kiểm tra response error và status code.
- Kiểm tra default và semantics khi field bị thiếu.

Với Protocol Buffers:

- Không tái sử dụng field number đã xóa.
- Đánh dấu field đã bỏ bằng reserved name/number theo quy tắc.
- Giữ wire type và semantics tương thích.
- Kiểm tra cách consumer cũ xử lý field mới và enum value mới.

Với Avro hoặc schema registry:

- Chọn backward, forward hoặc full compatibility theo hướng rollout.
- Kiểm tra default cho field mới theo quy tắc format.
- Kiểm tra schema producer và consumer đã đăng ký.
- Không coi đăng ký schema thành công là bằng chứng mọi consumer thực tế đều xử lý đúng.

Với event:

- Giữ event ID, aggregate ID và version.
- Không đổi nghĩa của event type đã phát.
- Duy trì khả năng đọc event lịch sử trong thời gian replay.
- Xác định consumer xử lý unknown event/field ra sao.
- Kiểm tra ordering và partition key.

## 7. Database schema compatibility

Code mới và cũ thường cùng truy cập database trong thời gian rollout. Vì vậy, schema phải tương thích với cả hai phiên bản trong cửa sổ chuyển tiếp.

Các thay đổi additive như thêm nullable column hoặc bảng mới thường dễ triển khai hơn, nhưng vẫn cần đánh giá lock, default, index và constraint theo database cụ thể.

Các thay đổi phá vỡ như rename/drop column, đổi kiểu dữ liệu, đổi semantics hoặc thêm constraint không tương thích cần được tách thành các bước:

1. Expand schema theo cách code cũ vẫn hoạt động.
2. Deploy code tương thích với cả cấu trúc cũ và mới.
3. Chuyển dữ liệu và kiểm tra invariant.
4. Chuyển read/write path.
5. Xác nhận không còn consumer cũ.
6. Contract cấu trúc cũ trong một release riêng.

Không nên gộp schema contract vào cùng lần deploy đầu tiên của code mới. Cần có khoảng thời gian quan sát và bằng chứng không còn dependency cũ.

### Tương thích giữa migration và rollback

Rollback binary chỉ an toàn nếu schema hiện tại vẫn hỗ trợ binary cũ. Một migration additive có thể cho phép rollback code; migration drop hoặc chuyển đổi mất thông tin có thể làm rollback không còn khả thi.

Release plan cần ghi:

- Schema version trước và sau.
- Binary nào tương thích với từng schema.
- Migration nào có thể đảo ngược.
- Migration nào chỉ có thể roll forward.
- Điểm cuối cùng có thể rollback binary an toàn.
- Cách phục hồi dữ liệu nếu migration gây sai lệch.

## 8. Compatibility của event và message queue

Message có thể nằm trong broker, retry queue hoặc dead-letter queue lâu hơn thời gian rollout. Consumer mới có thể nhận event được tạo bởi producer cũ từ nhiều giờ hoặc nhiều ngày trước.

Consumer cần có chiến lược đọc nhiều version:

- Đọc event schema hiện tại và các version còn trong retention.
- Upcast hoặc chuyển payload cũ sang model nội bộ mới nếu cần.
- Bỏ qua field không quan trọng mà nó chưa biết.
- Từ chối rõ ràng event không thể xử lý an toàn.
- Ghi nhận unsupported version và đưa vào dead-letter hoặc quarantine có kiểm soát.
- Không làm mất event chỉ vì một consumer mới chưa hiểu schema.

Producer cần giữ contract ổn định trong cửa sổ hỗ trợ. Nếu thay đổi event type hoặc semantics, nên tạo event version mới và quy định thời điểm ngừng phát version cũ.

Đối với message có side effect, compatibility cần đi cùng idempotency. Consumer mới đọc được event cũ nhưng vẫn có thể xử lý lặp nếu không có deduplication.

## 9. Dependency compatibility

Một dependency có thể là thư viện, runtime, database, API service, message broker, identity provider, cloud service, agent hoặc hệ điều hành. Cần kiểm tra cả dependency trực tiếp lẫn dependency gián tiếp.

Với mỗi dependency, ghi:

- Tên, owner, version và nguồn cung cấp.
- Version range được hỗ trợ.
- API hoặc protocol được sử dụng.
- Runtime, OS, architecture và native library yêu cầu.
- Authentication, TLS và certificate requirements.
- Quota, rate limit, timeout và retry behavior.
- Deprecation, end-of-support và lịch nâng cấp.
- Phương án thay thế hoặc degradation nếu dependency không sẵn sàng.

Không chỉ kiểm tra package trực tiếp. Một thư viện có thể kéo theo transitive dependency thay đổi major version hoặc yêu cầu runtime mới. Lockfile, dependency tree và SBOM giúp truy vết thành phần thực sự nằm trong artifact.

### Version pinning và version range

Pin chính xác version giúp build tái lập và giảm thay đổi ngoài ý muốn. Version range giúp nhận patch update trong giới hạn đã chọn nhưng có thể khiến hai lần build tạo artifact khác nhau nếu không khóa dependency resolution.

Một cách tiếp cận thực tế:

- Pin hoặc lock dependency trong artifact phát hành.
- Tự động cập nhật patch/minor trong branch kiểm thử.
- Kiểm tra major upgrade riêng với compatibility test.
- Theo dõi security advisory và end-of-support.
- Ghi lại version thực tế trong release manifest.

Semantic Versioning có thể giúp hiểu mức độ thay đổi nếu nhà cung cấp tuân thủ đúng contract. Không nên chỉ dựa vào số version để kết luận an toàn; cần kiểm tra changelog, API diff, deprecation và test.

## 10. Runtime và nền tảng thực thi

Binary có thể tương thích với API nhưng không tương thích với runtime hoặc môi trường triển khai.

Kiểm tra:

- Runtime version và language level.
- OS distribution, kernel và libc.
- CPU architecture và instruction set.
- Container base image và package native.
- TLS library, cipher suite và CA bundle.
- Kubernetes API version, admission policy và CRD.
- Database driver và protocol version.
- Agent logging, metrics và tracing.

Ví dụ, image mới được build trên nền tảng yêu cầu một phiên bản libc mới hơn node production đang cung cấp. Build và unit test có thể pass, nhưng container lỗi ngay khi chạy trên node cũ.

Với Kubernetes, một manifest có thể dùng API version đã bị loại bỏ trong cluster mới. Ngược lại, controller mới có thể tạo field mà một admission policy hoặc operator cũ không hiểu. Cần kiểm tra manifest trên đúng cluster version và các CRD/operator liên quan.

## 11. Configuration và feature flag compatibility

Code mới có thể yêu cầu cấu hình mới, đổi tên key hoặc thay semantics của một giá trị. Nếu key chưa được cấp trên toàn bộ môi trường, một phần instance có thể khởi động thất bại.

Các nguyên tắc:

- Thêm key mới với default an toàn hoặc trạng thái optional trước khi code phụ thuộc vào nó.
- Deploy cấu hình trước khi bật code path cần key mới.
- Giữ key cũ trong thời gian code cũ còn chạy.
- Kiểm tra kiểu, range và semantics của key.
- Ghi revision cấu hình đang được từng instance sử dụng.
- Không bật feature flag trước khi mọi dependency cần thiết sẵn sàng.
- Có cách tắt flag nếu hành vi mới gây lỗi.

Feature flag giúp tách deploy code khỏi việc bật chức năng, nhưng không tự giải quyết schema hoặc API incompatibility. Nếu code mới đã ghi dữ liệu theo định dạng mà code cũ không hiểu, tắt flag có thể không khôi phục được trạng thái trước đó.

## 12. Client compatibility và thời gian hỗ trợ

Server không kiểm soát hoàn toàn thời điểm client nâng cấp. Mobile application, desktop client, partner integration hoặc agent cài tại khách hàng có thể tồn tại nhiều version trong thời gian dài.

Service cần xác định:

- Các client version còn được hỗ trợ.
- Thời gian thông báo deprecation.
- Chính sách minimum supported version.
- Cách phát hiện client cũ qua version header hoặc capability.
- Hành vi khi client gửi field hoặc enum value không còn hỗ trợ.
- Quy trình thông báo và phối hợp với partner.
- Cách xử lý client không thể nâng cấp ngay.

Không nên dựa hoàn toàn vào User-Agent hoặc version string do client tự gửi để cấp quyền. Version metadata dùng để chọn contract hoặc quan sát, không thay thế authentication và authorization.

Nếu cần ngừng API cũ, nên có giai đoạn cảnh báo, dashboard số lượng consumer còn dùng, thông báo owner và kế hoạch ngừng phục vụ được phê duyệt.

## 13. Kiểm thử compatibility

Unit test cho từng phiên bản không đủ để chứng minh hai phiên bản tương tác được. Cần test ở ranh giới giữa producer, consumer và dependency.

Các loại kiểm thử:

| Kiểm thử | Mục đích | Bằng chứng |
|---|---|---|
| Schema compatibility check | Phát hiện thay đổi schema phá vỡ contract | API/event schema diff trong CI |
| Consumer-driven contract test | Xác nhận provider đáp ứng kỳ vọng của consumer | Contract verification result |
| Provider contract test | Xác minh response và error contract | Provider test report |
| Integration test | Kiểm tra nhiều thành phần với version cụ thể | Test matrix và environment manifest |
| Backward/forward compatibility test | Đọc dữ liệu hoặc message của version cũ/mới | Fixture cũ/mới và kết quả |
| Rolling deployment test | Xác minh old/new instance cùng hoạt động | Deployment simulation |
| Rollback test | Xác minh binary cũ chạy với schema/config hiện tại | Rollback rehearsal |
| Runtime compatibility test | Xác minh artifact chạy trên runtime/platform mục tiêu | Image/runtime test |
| Smoke test | Kiểm tra luồng chính sau rollout | Synthetic transaction và health result |

### Consumer-driven contract testing

Consumer-driven contract test ghi lại cách consumer thực sự sử dụng provider: endpoint, field, header, error và semantics cần thiết. Provider chạy xác minh các contract này trước khi phát hành.

Contract test giúp phát hiện provider vô tình đổi field hoặc status code. Tuy nhiên, nó không thay thế integration test với authentication, network, database và runtime thật. Contract cần được cập nhật khi nhu cầu consumer thay đổi và phải đại diện cho các consumer quan trọng.

### Kiểm thử với fixture lịch sử

Lưu payload, event hoặc record đại diện từ các version còn được hỗ trợ. Khi thay đổi parser hoặc schema, chạy test đọc fixture cũ để phát hiện regression.

Fixture cần được làm sạch dữ liệu nhạy cảm. Không đưa token, thông tin cá nhân hoặc dữ liệu production nguyên bản vào repository test.

## 14. Progressive delivery và kiểm tra khi rollout

Ngay cả khi test trước phát hành đã pass, production vẫn có thể khác môi trường kiểm thử. Progressive delivery giới hạn phạm vi thay đổi và tạo cơ hội dừng trước khi ảnh hưởng lan rộng.

Các chiến lược:

- **Rolling deployment:** thay instance theo từng đợt; cần tương thích giữa phiên bản cũ và mới.
- **Blue/green:** chạy hai môi trường, chuyển traffic có kiểm soát; cần xem xét database và side effect dùng chung.
- **Canary:** đưa một tỷ lệ traffic nhỏ tới version mới; so sánh SLI và error rate.
- **Ring deployment:** triển khai theo nhóm môi trường, vùng hoặc tenant.
- **Feature flag rollout:** triển khai code trước, bật chức năng theo tỷ lệ hoặc nhóm người dùng.

Mỗi bước rollout cần guardrail:

- Error rate và latency không vượt ngưỡng.
- Dependency error và timeout không tăng bất thường.
- Queue lag và dead-letter không tăng.
- Business metric như payment success hoặc order completion không suy giảm.
- Resource utilization và saturation còn trong giới hạn.
- Không phát hiện schema mismatch hoặc unsupported event version.

Nếu guardrail bị vi phạm, dừng rollout và đánh giá rollback hoặc roll forward. Không tự động tiếp tục chỉ vì health endpoint vẫn trả 200.

## 15. Đánh giá khả năng rollback theo compatibility

Rollback là đưa hệ thống về phiên bản trước, nhưng chỉ an toàn khi phiên bản đó vẫn tương thích với trạng thái hiện tại của database, config, event và dependency.

Trước khi phát hành, cần trả lời:

1. Binary cũ có chạy với schema hiện tại không?
2. Code mới đã ghi dữ liệu mà code cũ không hiểu chưa?
3. API dependency có còn hỗ trợ contract cũ không?
4. Event mới đã được phát ra queue mà consumer cũ sẽ nhận chưa?
5. Cấu hình hoặc secret đã đổi theo cách code cũ không đọc được chưa?
6. Feature flag có thể tắt mà không để lại dữ liệu không tương thích không?
7. Có side effect bên ngoài nào không thể hoàn tác không?
8. Cần giữ dual-write hoặc adapter trong bao lâu để hỗ trợ rollback?

Nếu binary cũ không còn tương thích, rollback có thể cần một adapter, migration ngược hoặc khôi phục dữ liệu. Những cách này có thể phức tạp và gây mất dữ liệu mới.

### Rollback và roll forward

- **Rollback:** quay lại artifact hoặc cấu hình trước khi thay đổi.
- **Roll forward:** phát hành bản sửa mới để đưa hệ thống từ trạng thái hiện tại tới trạng thái đúng.

Với thay đổi dữ liệu phá hủy, roll forward thường an toàn hơn nếu schema mới đã được áp dụng và dữ liệu không thể chuyển ngược. Quyết định cần dựa trên trạng thái thực tế, không chỉ trên mong muốn quay lại version cũ.

Release plan phải chỉ rõ điểm cuối cùng có thể rollback, điều kiện chuyển sang roll forward và người có quyền quyết định.

## 16. Kiểm soát dependency deprecation và nâng cấp

Dependency có thể ngừng hỗ trợ API, TLS version, runtime hoặc endpoint cũ. Nếu đợi tới khi provider loại bỏ hoàn toàn contract, dịch vụ có thể không còn thời gian nâng cấp an toàn.

Nên duy trì:

- Inventory dependency trực tiếp và gián tiếp.
- Version đang dùng và version mục tiêu.
- End-of-life, deprecation notice và security advisory.
- API/feature bị deprecated.
- Consumer và service owner bị ảnh hưởng.
- Kế hoạch nâng cấp, kiểm thử và deadline.
- Phương án thay thế khi provider ngừng hỗ trợ.

Khi nâng cấp major version:

1. Đọc release note, migration guide và breaking change.
2. Xác định API, config, data format và runtime thay đổi.
3. Chạy static analysis và dependency tree review.
4. Cập nhật ở môi trường thử nghiệm với dữ liệu đại diện.
5. Chạy contract, integration, load và recovery test phù hợp.
6. Triển khai canary hoặc ring nhỏ.
7. Theo dõi metric, log và hành vi nghiệp vụ.
8. Mở rộng rollout khi guardrail đạt.

Không nên nâng đồng thời nhiều dependency lớn nếu không thể tách nguyên nhân khi có regression. Với dependency bảo mật khẩn cấp, cần cân bằng rủi ro nâng cấp với rủi ro tiếp tục dùng version có lỗ hổng.

## 17. Ví dụ: Order API nâng cấp contract của Payment API

Order API v1 gọi Payment API v1 với field amount và currency. Payment API v2 đổi response để trả thêm paymentState và chuẩn hóa error code. Một số worker v1 vẫn chạy trong khi Order API v2 đang rollout.

Một trình tự phù hợp:

1. Payment API v2 được triển khai nhưng vẫn hỗ trợ endpoint và response v1.
2. Contract test xác nhận worker v1 và Order API v1 tiếp tục hoạt động.
3. Worker mới được triển khai với khả năng đọc response v1 và v2.
4. Order API v2 được triển khai theo canary và gọi contract mới khi provider sẵn sàng.
5. Theo dõi payment success, timeout, unknown status và lỗi parse.
6. Chuyển dần traffic sang contract v2.
7. Xác nhận không còn consumer v1 qua version telemetry và owner sign-off.
8. Chỉ sau thời gian hỗ trợ đã công bố mới ngừng endpoint v1.

Nếu Payment API v2 ngừng hỗ trợ v1 ngay khi deploy, worker cũ sẽ lỗi trong khoảng thời gian rollout. Nếu Order API v2 được triển khai trước khi provider hỗ trợ contract mới, canary sẽ thất bại. Compatibility matrix và thứ tự rollout giúp tránh cả hai tình huống.

## 18. Ví dụ: event version mới và consumer cũ

Order Service phát event OrderCreated v1 gồm orderId và customerId. Phiên bản mới thêm fulfillmentRegion và phát OrderCreated v2. Inventory Consumer cũ chỉ biết schema v1.

Các lựa chọn:

- Triển khai consumer có thể đọc cả v1 và v2 trước khi producer phát v2.
- Dùng event version riêng và route tới consumer phù hợp.
- Tiếp tục phát v1 trong thời gian consumer cũ còn hoạt động.
- Dùng schema upcaster ở consumer để chuyển v1 thành model nội bộ mới.

Không nên phát v2 rồi giả định consumer cũ sẽ tự bỏ qua field mới. Consumer có thể dùng strict validation hoặc enum exhaustive. Cần test bằng payload thực tế và kiểm tra queue/dead-letter sau rollout.

## 19. Release manifest và bằng chứng tương thích

Mỗi release nên có manifest để người vận hành biết chính xác artifact và dependency nào đã được kiểm tra.

Thông tin nên ghi:

- Application version, commit và image digest.
- Schema migration version.
- API và event schema version.
- Runtime, base image và dependency lockfile.
- SBOM hoặc danh sách dependency quan trọng.
- Config revision và feature flag defaults.
- Compatibility matrix đã xác minh.
- Test suite và kết quả.
- Rollout strategy, guardrails và rollback boundary.
- Owner, thời điểm phát hành và change record.

Manifest giúp truy vết khi có sự cố: instance nào đang chạy version nào, dùng schema nào và dependency nào đã thay đổi. Không lưu secret hoặc giá trị cấu hình nhạy cảm trong manifest; chỉ ghi reference/version an toàn.

## 20. Những lỗi thường gặp

- **Chỉ test version mới với dependency mới:** bỏ sót giai đoạn old/new cùng chạy.
- **Coi field mới luôn tương thích:** consumer strict schema có thể từ chối field không biết.
- **Đổi semantics mà không đổi schema:** cùng kiểu dữ liệu nhưng ý nghĩa khác khiến consumer xử lý sai.
- **Nâng producer trước consumer:** message hoặc response mới tới consumer cũ.
- **Bỏ qua worker và batch job:** API đã nâng cấp nhưng background process vẫn dùng contract cũ.
- **Không lưu fixture lịch sử:** parser mới không đọc được dữ liệu hoặc event đã lưu.
- **Tin vào SemVer mà không kiểm tra:** nhà cung cấp có thể không tuân thủ hoặc breaking change nằm trong transitive dependency.
- **Không khóa dependency:** build sau có thể kéo version khác dù source code không đổi.
- **Không kiểm tra runtime/platform:** artifact build được nhưng không chạy trên node production.
- **Rollback binary sau khi dữ liệu đã đổi semantics:** code cũ đọc hoặc ghi sai dữ liệu.
- **Tắt feature flag nhưng bỏ qua side effect đã xảy ra:** dữ liệu mới không tự quay lại trạng thái trước.
- **Không có thời hạn hỗ trợ contract cũ:** dependency cũ tồn tại vô thời hạn hoặc bị xóa đột ngột.
- **Chỉ nhìn health check:** API có thể healthy trong khi business flow hoặc consumer đã lỗi.

## 21. Đưa compatibility vào Operational Readiness Review

ORR cần xác nhận ma trận tương thích phản ánh các tổ hợp version có thể xuất hiện, có test cho các ranh giới quan trọng và có phương án xử lý khi rollout hoặc rollback không đạt.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Version inventory | Thành phần và phiên bản nào tham gia release? | Release manifest, dependency inventory và SBOM |
| Compatibility matrix | Những tổ hợp cũ/mới nào được hỗ trợ? | Matrix có owner và kết quả kiểm thử |
| API/schema | Provider và consumer hiểu contract của nhau không? | Schema diff, contract test và fixture |
| Database | Binary cũ có chạy với schema sau migration không? | Migration plan, compatibility test và rollback rehearsal |
| Events | Consumer đọc được event cũ/mới và xử lý unknown version không? | Consumer test, replay test và DLQ monitoring |
| Dependencies | Runtime, SDK, provider và transitive dependency còn được hỗ trợ không? | Lockfile, SBOM, release notes và EOL review |
| Configuration | Key mới, default và feature flag đã được cấp đúng thứ tự chưa? | Config validation, revision và rollout plan |
| Client support | Client/partner version cũ còn được hỗ trợ bao lâu? | Support policy, usage telemetry và deprecation notice |
| Rollout | Guardrail nào dừng canary hoặc progressive rollout? | Dashboard, alert, synthetic/business metric |
| Recovery | Binary cũ có tương thích với schema/config/dependency hiện tại không? | Rollback rehearsal, roll-forward plan và recovery boundary |
| Ownership | Ai phê duyệt compatibility exception và deprecation? | Service profile, owner sign-off và change record |

Trước buổi review, Technical Owner nên chuẩn bị compatibility matrix, release manifest, kết quả contract/integration test, danh sách dependency sắp hết hỗ trợ, rollout guardrails và rollback rehearsal. Với consumer bên ngoài, cần bằng chứng về thời gian hỗ trợ và kế hoạch deprecation.

Nếu một tổ hợp version chưa được kiểm thử nhưng có thể xuất hiện trong rollout, cần ghi rõ rủi ro, giới hạn rollout hoặc biện pháp tránh tổ hợp đó. Không nên kết luận sẵn sàng chỉ từ test happy path của phiên bản mới.

## 22. Checklist kiểm tra tương thích trước phát hành

1. Đã liệt kê application, worker, client, API, database, event, runtime và dependency liên quan.
2. Có compatibility matrix cho các tổ hợp version thực sự có thể cùng tồn tại.
3. Đã xác định backward/forward compatibility theo từng contract.
4. API schema, error semantics, enum, unit và default được kiểm tra.
5. Consumer cũ có thể xử lý payload mới hoặc producer chưa phát contract mới cho tới khi consumer sẵn sàng.
6. Database migration giữ tương thích trong cửa sổ rolling deployment và rollback.
7. Event consumer đọc được dữ liệu lịch sử, unknown field và version còn trong retention.
8. Dependency trực tiếp/gián tiếp, lockfile, runtime và platform được xác minh.
9. Config key và feature flag được triển khai theo đúng thứ tự.
10. Client cũ và partner có support window/deprecation policy rõ ràng.
11. Có contract test, integration test, fixture lịch sử và rolling deployment test.
12. Canary/progressive rollout có guardrail ở cả SLI và business metric.
13. Rollback boundary được xác định theo schema, config, event và side effect đã xảy ra.
14. Roll forward plan có owner nếu rollback không còn an toàn.
15. Release manifest, test evidence, owner và change record được lưu.

Kiểm tra tương thích giúp nhóm hiểu những phiên bản nào có thể cùng tồn tại và những thay đổi nào cần được triển khai theo thứ tự. Khi contract, dependency, runtime, cấu hình và dữ liệu đều được xác minh, nhóm có thể rollout từng bước, dừng đúng lúc và chọn rollback hoặc roll forward dựa trên trạng thái thực tế của production.
