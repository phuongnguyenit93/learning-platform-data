# Phối hợp thứ tự nâng cấp producer, consumer và dịch vụ phụ thuộc

> **Phạm vi bài học:** Tương thích phiên bản trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn lập thứ tự nâng cấp cho các thành phần trao đổi dữ liệu hoặc gọi lẫn nhau, để producer, consumer và dịch vụ phụ thuộc có thể cùng hoạt động trong giai đoạn rollout nhiều phiên bản. Trọng tâm là xác định đúng hướng phụ thuộc, duy trì contract tương thích, kiểm thử các tổ hợp phiên bản và lập kế hoạch rollback.

## 1. Vì sao thứ tự nâng cấp quan trọng?

Trong một hệ thống phân tán, một release hiếm khi chỉ thay đổi một service độc lập. Một API có thể gọi nhiều service khác; một producer có thể phát event cho nhiều consumer; một consumer có thể đọc message được tạo từ nhiều phiên bản producer. Khi rollout diễn ra lần lượt, các thành phần cũ và mới cùng tồn tại trong một khoảng thời gian.

Ví dụ hệ thống đặt hàng gồm Checkout, Order, Inventory và Notification:

~~~text
Client
  |
  v
Checkout API v2  ------HTTP------> Inventory API v1
  |
  +------event OrderCreated v2------> Order Consumer v1
  |
  +------event OrderCreated v2------> Notification Consumer v2

Database / Message Broker / Cache là dependency dùng chung
~~~

Nếu Checkout v2 bắt đầu gửi request hoặc event theo contract mới trước khi các dịch vụ nhận đã sẵn sàng, hệ thống có thể gặp lỗi dù từng Pod đều Running và readiness probe đều xanh.

Các vấn đề thường gặp:

- Producer phát field hoặc enum mới mà consumer cũ không hiểu.
- Consumer mới yêu cầu field mà provider cũ chưa trả.
- Service gọi downstream mới nhưng downstream vẫn ở phiên bản cũ.
- Database đã đổi schema trong khi một worker cũ vẫn đọc schema trước.
- Message cũ còn nằm trong queue sau khi producer đã nâng cấp.
- Retry hoặc replay khiến consumer xử lý lại event bằng logic mới.
- Rollback một service làm tổ hợp phiên bản quay về trạng thái chưa từng được kiểm thử.

Do đó, cần xác định **ai tạo contract, ai tiêu thụ contract, ai phụ thuộc vào ai và tổ hợp phiên bản nào phải cùng hoạt động** trước khi chọn thứ tự deploy.

## 2. Phân biệt producer, consumer và dịch vụ phụ thuộc

Producer và consumer là vai trò theo một luồng dữ liệu cụ thể. Một service có thể là producer trong luồng này và consumer trong luồng khác.

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Producer** | Tạo request, response, event hoặc record theo một contract | Checkout phát OrderCreated |
| **Consumer** | Đọc, parse, xác thực và xử lý dữ liệu theo contract | Order worker nhận OrderCreated |
| **API provider** | Cung cấp endpoint/response cho client gọi | Inventory API |
| **API client** | Gửi request và phụ thuộc vào contract của provider | Checkout API |
| **Dependency** | Thành phần mà service cần để hoạt động | Database, cache, identity, queue |
| **Shared platform** | Hạ tầng hoặc contract được nhiều service sử dụng | Schema Registry, service mesh, config service |

Một số tình huống cần phân biệt:

- Trong event-driven flow, Checkout là producer và Order Worker là consumer.
- Trong HTTP flow, Inventory là API provider và Checkout là client. Inventory tạo response; Checkout tạo request.
- Với database, ứng dụng vừa ghi (producer của state) vừa đọc (consumer của schema/data).
- Với cache, service ghi một serialization format và service khác đọc format đó.
- Với authentication, identity provider phát token và nhiều service tiêu thụ token claims.

Khi lập thứ tự nâng cấp, đừng chỉ gắn nhãn producer/consumer cho toàn service. Hãy vẽ từng luồng và đánh dấu chiều contract cụ thể.

## 3. Tương thích phiên bản nghĩa là gì?

Hai phiên bản tương thích khi chúng có thể giao tiếp và xử lý dữ liệu của nhau theo đúng contract trong phạm vi đã cam kết.

Có ba lớp cần đánh giá:

1. **Structural compatibility:** cấu trúc, field, type, encoding và protocol có thể parse.
2. **Semantic compatibility:** các giá trị vẫn giữ ý nghĩa nghiệp vụ; đơn vị, trạng thái và quy tắc không bị diễn giải khác.
3. **Operational compatibility:** timeout, retry, ordering, idempotency, auth và tải vẫn hoạt động đúng.

Ví dụ, v2 thêm field optional vào response có thể giữ structural compatibility với client v1 nếu client bỏ qua field lạ. Nhưng nếu v2 đổi totalAmount từ đồng sang xu mà vẫn dùng kiểu number, dữ liệu vẫn parse được nhưng semantic compatibility đã bị phá vỡ.

### 3.1. Ma trận phiên bản phải nêu rõ chiều giao tiếp

Không nên chỉ ghi “v1 tương thích v2”. Cần ghi rõ producer version và consumer version:

| Producer | Consumer | Câu hỏi cần trả lời |
| --- | --- | --- |
| P1 | C1 | Baseline hiện tại có hoạt động không? |
| P1 | C2 | Consumer mới có đọc được dữ liệu cũ không? |
| P2 | C1 | Consumer cũ có đọc được dữ liệu mới không? |
| P2 | C2 | Hai phiên bản mới có hoạt động đúng không? |

Trong nhiều rollout, tổ hợp quan trọng nhất là P2 → C1 vì producer mới có thể phát dữ liệu đến consumer cũ đang chạy. Nhưng cũng cần kiểm tra P1 → C2 khi consumer mới được deploy trước và vẫn phải xử lý message cũ còn trong queue.

### 3.2. Từ “backward” và “forward” cần có ngữ cảnh

Các tài liệu có thể dùng thuật ngữ backward/forward compatibility theo góc nhìn khác nhau. Để tránh hiểu nhầm, hãy viết trực tiếp:

- Consumer mới đọc được dữ liệu do producer cũ tạo.
- Consumer cũ đọc được dữ liệu do producer mới tạo.
- Provider mới vẫn phục vụ client cũ.
- Client mới vẫn hoạt động với provider cũ.

Ma trận trên rõ ràng hơn một nhãn “backward compatible” đứng riêng.

## 4. Quy tắc thứ tự cho event-driven system

Với message/event, một nguyên tắc thường an toàn là **nâng cấp consumer để hiểu schema cũ và mới trước, sau đó mới cho producer phát schema mới**.

Ví dụ OrderCreated v1:

~~~json
{
  "eventId": "evt-100",
  "orderId": "ord-100",
  "status": "CREATED"
}
~~~

OrderCreated v2 thêm trường currency:

~~~json
{
  "eventId": "evt-101",
  "orderId": "ord-101",
  "status": "CREATED",
  "currency": "VND"
}
~~~

Nếu consumer v1 parse strict và yêu cầu schema chính xác, event v2 có thể bị reject. Thứ tự an toàn:

1. Nâng consumer để chấp nhận event v1 và v2; field currency được xử lý khi có và có default rõ khi không có.
2. Xác minh mọi consumer cần thiết đã chạy phiên bản tương thích, kể cả consumer ở region dự phòng, DLQ processor, replay worker và batch importer.
3. Nâng producer nhưng giữ việc phát field mới sau feature flag hoặc capability gate.
4. Bật producer phát event v2 ở phạm vi nhỏ.
5. Theo dõi parse error, retry, DLQ, lag và business outcome.
6. Sau thời hạn tương thích, ngừng phát event v1 nếu không còn consumer phụ thuộc.
7. Chỉ xóa decoder v1 sau khi queue, archive và replay retention không còn event cũ cần đọc.

### 4.1. Vì sao phải kiểm tra cả queue cũ?

Consumer v2 có thể được deploy hôm nay nhưng ngày mai vẫn đọc message được tạo từ tuần trước. Vì vậy, tương thích không chỉ là producer và consumer đang chạy đồng thời; còn là consumer mới đọc được dữ liệu lịch sử trong retention window.

### 4.2. Enum và unknown field

Thêm enum value thường nguy hiểm hơn thêm field optional. Một consumer cũ có thể bỏ qua field lạ, nhưng nếu switch statement giả định enum chỉ có ba giá trị, giá trị thứ tư có thể làm crash hoặc rơi vào nhánh sai.

Consumer nên xử lý unknown enum theo quy tắc an toàn: ghi nhận, chuyển trạng thái unknown/unsupported hoặc quarantine message. Không tự map giá trị chưa biết sang một trạng thái nghiệp vụ mặc định như CONFIRMED hay FAILED.

### 4.3. Ordering và idempotency

Khi nâng consumer, kiểm tra:

- Event có sequence/version theo aggregate không?
- Consumer có xử lý duplicate an toàn không?
- Retry có giữ idempotency key không?
- Replay có tạo side effect lần hai không?
- Có partition key giữ thứ tự theo entity không?
- Dead-letter message có được đọc bởi consumer mới không?

Consumer v2 phải hiểu không chỉ schema mới mà cả semantics của retry, ordering và replay.

## 5. Quy tắc thứ tự cho HTTP API và RPC

Với request-response, thứ tự thường khác event-driven system. Nếu service B là API provider và service A là client, thường nên **mở rộng provider trước để phục vụ cả client cũ và mới, sau đó mới deploy client bắt đầu sử dụng contract mới**.

~~~text
Giai đoạn hiện tại:
Checkout v1 ──request cũ──> Inventory v1

Provider expand:
Checkout v1 ──request cũ──> Inventory v2
                             | hỗ trợ contract cũ + mới

Client upgrade:
Checkout v2 ──request mới──> Inventory v2

Contract:
Checkout v2 ──request mới──> Inventory v2
Inventory v2 ngừng contract cũ sau khi hết thời hạn hỗ trợ
~~~

Ví dụ Inventory v2 thêm endpoint kiểm tra reservation mới nhưng vẫn giữ endpoint cũ. Checkout chỉ bắt đầu gọi endpoint mới sau khi mọi Inventory provider nhận traffic đã hỗ trợ nó.

### 5.1. Các bước provider-first

1. Thêm endpoint hoặc field response mới theo hướng additive.
2. Giữ endpoint/field cũ và hành vi cũ.
3. Deploy provider v2 đến các instance/region.
4. Xác minh provider v1 client vẫn gọi thành công.
5. Deploy client v2 có khả năng gọi contract mới, nhưng giữ feature flag OFF nếu cần.
6. Bật sử dụng contract mới sau khi toàn bộ provider đích đã sẵn sàng.
7. Theo dõi lỗi, latency, timeout và tỷ lệ fallback.
8. Chỉ loại bỏ endpoint cũ khi không còn client sử dụng và hết deprecation window.

### 5.2. Khi client mới cần chạy với provider cũ

Nếu client v2 có thể được route đến provider v1 trong rollout hoặc failover, client phải có fallback hoặc capability negotiation. Nếu không thể hỗ trợ provider cũ, phải đảm bảo routing không đưa client v2 đến provider v1 trước khi contract mới được triển khai đầy đủ.

### 5.3. gRPC/Protocol Buffers

Với protobuf:

- Không tái sử dụng field number đã xóa.
- Khi bỏ field, dùng reserved field number/name nếu phù hợp.
- Thêm field optional theo cách consumer cũ có thể bỏ qua.
- Xử lý enum value chưa biết an toàn.
- Kiểm tra default value và presence semantics.
- Kiểm tra generated client/server của các ngôn ngữ khác nhau.

Không coi protobuf parse thành công là đủ; cần kiểm tra ý nghĩa default và hành vi của client cũ.

## 6. Nâng cấp dịch vụ phụ thuộc theo đồ thị

Trong hệ thống nhiều service, thứ tự cần dựa trên đồ thị phụ thuộc chứ không dựa trên tên module hoặc đội sở hữu.

### 6.1. Vẽ directed dependency graph

Một cạnh A → B có thể biểu diễn A gọi B hoặc A phụ thuộc contract do B cung cấp. Với event, chiều producer → consumer. Cần ghi loại cạnh để xác định thứ tự:

~~~text
Checkout ──HTTP client──> Inventory API
Checkout ──event producer──> Order Consumer
Order Consumer ──DB client──> Order Database
Notification Worker ──event consumer──> OrderCreated
Checkout ──auth client──> Identity Provider
~~~

Trong đồ thị này:

- Inventory là provider của Checkout; mở rộng Inventory trước khi Checkout dùng contract mới.
- Order Consumer cần hiểu event mới trước khi Checkout phát event mới.
- Database schema phải được mở rộng trước khi Order Consumer v2 phụ thuộc cột mới.
- Identity provider cần phân phối key/claim tương thích trước khi các service đổi cách xác thực.

### 6.2. Topological order phụ thuộc loại contract

Không có một thứ tự “deploy dependency trước” áp dụng cho mọi loại giao tiếp:

| Quan hệ | Thứ tự thường an toàn |
| --- | --- |
| API client gọi API provider với contract mới | Provider mở rộng trước, client dùng sau |
| Event producer phát schema mới cho consumer | Consumer tolerant trước, producer phát sau |
| App đọc cột database mới | Expand schema trước, app dùng sau |
| App phát token claim/key mới | Validator/consumer chấp nhận trước, issuer phát sau |
| Cache writer đổi serialization | Reader tương thích được triển khai trước, writer đổi sau |
| Service thay đổi shared config | Consumer hỗ trợ cả config cũ/mới trước khi config mới được bật |

Đây là lý do phải phân loại cạnh trong dependency graph. Nếu chỉ sắp xếp theo topological order mà không xét hướng contract, nhóm có thể nâng sai phía trước.

### 6.3. Phụ thuộc vòng (cyclic dependency)

Một số service phụ thuộc lẫn nhau. Ví dụ Checkout gọi Pricing, còn Pricing gọi Checkout để lấy customer context. Không thể có topological order đơn giản nếu đồ thị có chu trình.

Các cách xử lý:

- Tách contract dùng chung thành schema/API ổn định.
- Deploy bridge version có thể hỗ trợ cả hai contract.
- Dùng adapter hoặc anti-corruption layer.
- Tạm thời giữ endpoint cũ và mới song song.
- Dùng feature flag để chuyển từng call path sau khi hai phía đã sẵn sàng.
- Chia release thành nhiều bước expand và contract.

Không giải quyết cycle bằng cách deploy đồng thời tất cả service nếu không có khả năng rollback và kiểm thử tổ hợp. Một bridge release thường giảm rủi ro hơn vì nó tạo trạng thái trung gian tương thích.

## 7. Database và schema dependency

Database thường được dùng bởi nhiều phiên bản app cùng lúc, nên schema migration phải theo thứ tự tương thích.

### 7.1. Expand – Migrate – Contract

Giả sử bảng orders đổi trường customer_name sang display_name:

**Expand:** thêm cột mới mà vẫn giữ cột cũ.

~~~sql
ALTER TABLE orders ADD COLUMN display_name VARCHAR(200);
~~~

**Deploy compatible application:** v2 đọc display_name nếu có, fallback sang customer_name. Khi ghi, duy trì dữ liệu theo quy tắc dual-write đã kiểm thử hoặc dùng một nguồn dữ liệu chuẩn có backfill.

**Migrate:** backfill dữ liệu cũ theo batch, có checkpoint, idempotency và đối soát.

**Observe:** xác nhận tất cả service, worker, report và job đã đọc cột mới; không còn query phụ thuộc cột cũ.

**Contract:** chỉ drop customer_name khi mọi phiên bản cũ đã hết, rollback window đã kết thúc và owner dữ liệu phê duyệt.

### 7.2. Không dual-write tùy tiện

Nếu ghi cột cũ và mới trong hai thao tác riêng, một thao tác có thể thành công còn thao tác kia thất bại. Cần transaction, outbox/CDC hoặc quy trình reconciliation phù hợp. Đo tỷ lệ record lệch và có cách sửa trước khi contract.

### 7.3. Database là dependency dùng chung

Nếu nhiều service và nhiều region dùng cùng schema, một migration có thể ảnh hưởng tất cả dù chỉ một service được deploy. Migration cần có owner, thứ tự thực thi, lock strategy, timeout và kế hoạch khôi phục. Không chạy migration phá hủy chỉ vì service chính đã lên v2; các consumer phụ như report, analytics, ETL và batch có thể vẫn ở v1.

## 8. Cache, session, identity và configuration

Các dependency không phải HTTP API hoặc database cũng cần có thứ tự nâng cấp.

### 8.1. Cache

Khi đổi serialization:

1. Deploy reader có thể đọc cả format cũ và mới.
2. Dùng versioned cache key nếu format không tương thích.
3. Chỉ chuyển writer sang format mới sau khi reader sẵn sàng.
4. Theo dõi deserialize error và cache miss.
5. Giữ decoder cũ trong TTL/retention window.

Không ghi format mới vào key cũ khi consumer cũ vẫn đọc key đó.

### 8.2. Session và token

Với token, validator nên tin cậy signing key mới trước khi issuer bắt đầu ký bằng key đó. Nếu thêm claim mới, consumer cũ phải bỏ qua hoặc xử lý an toàn. Giữ key cũ trong thời hạn token cũ còn hiệu lực và có quy trình rotate/rollback.

### 8.3. Configuration và feature flags

Deploy code có khả năng hiểu config mới trước khi bật config đó. Đồng bộ config revision, default và fallback giữa instance/region. Nếu một service v2 cần flag ON nhưng dependency vẫn v1, không bật hành vi cho đến khi toàn bộ dependency đích đáp ứng contract.

### 8.4. DNS, TLS và protocol

Khi đổi hostname, certificate, TLS policy hoặc protocol, cần giai đoạn chồng lấp:

- Phân phối trust/key/certificate mới trước.
- Đảm bảo client cũ vẫn kết nối trong thời hạn hỗ trợ.
- Chuyển endpoint theo từng nhóm.
- Theo dõi handshake error và connection reuse.
- Chỉ thu hồi certificate/hostname cũ khi không còn client phụ thuộc.

## 9. Lập kế hoạch rollout theo các wave

Một release lớn nên chia thành các wave có điều kiện vào/ra. Ví dụ:

~~~text
Wave 0: Contract & inventory
  - Liệt kê producer, consumer và dependency
  - Tạo compatibility matrix và test plan

Wave 1: Expand dependencies
  - Mở rộng schema/API/config
  - Deploy provider/consumer tolerant
  - Chưa phát dữ liệu mới

Wave 2: Deploy application
  - Nâng cấp producer/client theo nhóm
  - Giữ feature flag hoặc output mới OFF
  - Kiểm tra mixed-version

Wave 3: Enable new contract
  - Cho producer phát event/request mới
  - Bật cohort nhỏ
  - Theo dõi consumer và business metric

Wave 4: Complete rollout
  - Nâng tất cả region/worker/client cần thiết
  - Xác minh queue cũ và replay window

Wave 5: Contract & cleanup
  - Dừng contract cũ
  - Xóa field/endpoint/decoder cũ
  - Kết thúc rollback window
~~~

### 9.1. Gate cho mỗi wave

| Gate | Bằng chứng |
| --- | --- |
| Entry | Dependency inventory, owner và compatibility matrix được duyệt |
| Deploy | Image/config đúng, health và capacity đạt |
| Contract | Tổ hợp producer/consumer cũ-mới pass test |
| Data | Schema/event/cache/token tương thích |
| Traffic | Request/event đi đến đúng phiên bản |
| Business | Luồng nghiệp vụ và side effect chính xác |
| Exit | Không có lỗi vượt ngưỡng, đủ mẫu quan sát |
| Contract cleanup | Không còn consumer cũ, hết retention, có approval |

Không đi tiếp chỉ vì pipeline trả exit code 0. Pipeline cần kiểm tra trạng thái runtime và các gate contract.

### 9.2. Đặt thời hạn cho trạng thái mixed-version

Giai đoạn tương thích không nên kéo dài vô hạn. Ghi rõ:

- Ngày bắt đầu rollout.
- Deadline nâng consumer/provider cũ.
- Thời gian giữ event/schema cũ.
- Ngày hết deprecation window.
- Người sở hữu ngoại lệ nếu một consumer chưa nâng cấp.
- Điều kiện được phép kéo dài và rủi ro chấp nhận.

Nếu consumer cũ không thể nâng cấp, phải có kế hoạch adapter hoặc phiên bản contract được hỗ trợ lâu dài; không âm thầm giữ code tương thích tạm thời mãi mãi.

## 10. Kiểm thử tổ hợp phiên bản trước khi deploy

### 10.1. Contract test

Tối thiểu cần test:

- Provider v2 phục vụ client v1.
- Client v2 gọi provider v1 nếu tổ hợp có thể xuất hiện.
- Producer v2 phát event cho consumer v1 nếu được phép.
- Consumer v2 đọc event v1 còn trong queue.
- App v1 và v2 cùng chạy trên schema expanded.
- Cache/session tạo bởi v2 được v1 đọc nếu rollback/failover yêu cầu.
- Token mới được validator cũ chấp nhận trong giai đoạn chuyển tiếp.

### 10.2. Consumer-driven contract

Consumer định nghĩa các request/response hoặc event fields mà nó thực sự cần. Provider chạy kiểm tra contract của các consumer đang được hỗ trợ trước khi release. Contract cần version hóa và có owner; không nên biến test thành bản sao implementation nội bộ vì điều đó làm provider khó thay đổi.

### 10.3. Schema compatibility check

Với event/schema registry, cấu hình compatibility policy theo nhu cầu thực tế. Kiểm tra schema mới trước khi đăng ký hoặc cho producer sử dụng. Chính sách BACKWARD/FORWARD/FULL phụ thuộc registry và serializer; phải xác định rõ hướng reader/writer, không chỉ dựa vào tên policy.

### 10.4. Integration và failure tests

- Delay hoặc mất kết nối giữa producer và consumer.
- Duplicate message, retry và replay.
- Consumer restart giữa batch.
- Provider trả field optional thiếu.
- Unknown enum.
- Mixed config revision.
- Database migration một phần.
- Rollback một service trong khi dependency đã nâng cấp.
- Failover sang instance/region chạy phiên bản cũ.

Test không chỉ xác minh happy path mà phải chứng minh hệ thống xử lý được trạng thái chuyển tiếp.

## 11. Quan sát version skew trong production

Cần gắn metadata version vào log, metric và trace:

- service name và service version/image digest;
- producer version và consumer version;
- event schema ID/version;
- API contract version;
- database migration version;
- config/feature flag revision;
- region/cluster;
- request ID, correlation ID và event ID.

### 11.1. Metric cần theo dõi

| Metric | Dấu hiệu cần phát hiện |
| --- | --- |
| API 4xx/5xx theo provider/client version | Contract mismatch hoặc request không hợp lệ |
| Unknown field/enum handling | Consumer chưa hiểu dữ liệu mới |
| Event parse error và DLQ rate | Schema incompatibility |
| Consumer lag và retry count | Consumer không xử lý kịp hoặc lỗi lặp |
| Database query/constraint error | Schema hoặc dữ liệu không tương thích |
| Cache deserialize error | Serialization version skew |
| Token validation failure | Claim/key rollout chưa đồng bộ |
| Fallback/legacy path rate | Service vẫn phụ thuộc contract cũ |
| Mixed-version request error | Một tổ hợp cụ thể có lỗi |
| Data reconciliation mismatch | Semantic mismatch hoặc dual-write lệch |

### 11.2. Dashboard theo cặp phiên bản

Dashboard nên cho phép lọc theo producer version và consumer version, thay vì chỉ theo service. Một tỷ lệ lỗi tổng có thể che giấu rằng chỉ P2 → C1 bị lỗi trong khi P2 → C2 vẫn tốt.

### 11.3. Alert và stop condition

Dừng wave hoặc tắt feature khi:

- Contract error tăng vượt ngưỡng.
- DLQ/parse error xuất hiện với schema mới.
- Consumer lag vượt giới hạn.
- Database constraint hoặc serialization lỗi.
- Business outcome sai.
- Không xác định được producer/consumer version của request lỗi.

Alert phải chỉ ra tổ hợp version, event/schema hoặc API route để người vận hành khoanh vùng.

## 12. Rollback khi dependency đã nâng cấp trước

Rollback một service không có nghĩa rollback mọi dependency theo cùng thứ tự ngược lại. Dependency có thể đã xử lý dữ liệu mới hoặc phục vụ nhiều service khác.

### 12.1. Kiểm tra trước rollback

- Consumer cũ có đọc được event mới đã phát không?
- Client cũ có gọi được provider mới không?
- Code cũ có chạy trên schema hiện tại không?
- Cache/session/token mới có tương thích code cũ không?
- Có message đang nằm trong queue hoặc DLQ cần xử lý không?
- Có side effect hoặc giao dịch đã commit không?
- Feature flag có thể tắt hành vi mới để dừng phát sinh thêm không?

### 12.2. Thứ tự phục hồi

Một ví dụ:

1. Dừng producer phát contract mới bằng flag hoặc route control.
2. Giữ consumer mới ở chế độ tương thích để tiếp tục đọc message cũ/mới.
3. Rollback client/service gây lỗi nếu artifact cũ tương thích provider hiện tại.
4. Không rollback schema dependency nếu việc đó phá các service khác.
5. Sửa hoặc forward fix dữ liệu đã ghi.
6. Đối soát queue, event và side effect.
7. Chỉ sau khi hệ thống ổn định mới quyết định có cần hạ dependency hay không.

### 12.3. Không đảo thứ tự máy móc

Nếu đã nâng consumer v2 để hiểu event v1/v2 rồi producer v2 gặp lỗi, có thể rollback producer về v1 và giữ consumer v2. Hạ consumer về v1 ngay có thể làm mất khả năng đọc event v2 đã nằm trong queue.

Tương tự, nếu API provider v2 vẫn hỗ trợ client v1, rollback client về v1 không nhất thiết cần hạ provider. Giữ dependency mới thường an toàn hơn nếu nó còn tương thích và không có lý do vận hành để rollback.

### 12.4. Data repair là bước riêng

Rollback image không đảo event đã publish, record đã commit, email đã gửi hoặc giao dịch ngoài hệ thống. Nếu dữ liệu sai, cần data repair/compensation/restore theo quy trình có audit và idempotency.

## 13. Ví dụ thực hành: Checkout và Inventory nâng cấp lệch phiên bản

Giả sử Checkout v1 gọi Inventory v1. Release mới cần endpoint reservation v2 và event OrderReserved v2.

### Trạng thái ban đầu

~~~text
Checkout v1 ──HTTP──> Inventory v1
     |
     +──OrderCreated v1──> Order Consumer v1
~~~

### Giai đoạn A — Mở rộng provider

- Deploy Inventory v2 nhưng vẫn hỗ trợ endpoint cũ.
- Thêm endpoint reservation mới.
- Kiểm tra Checkout v1 vẫn hoạt động.
- Chưa yêu cầu Checkout gọi endpoint mới.

### Giai đoạn B — Nâng consumer

- Deploy Order Consumer v2 đọc được OrderCreated v1 và v2.
- Xác nhận consumer ở mọi cluster/region và replay worker đã tương thích.
- Theo dõi parse error và DLQ.

### Giai đoạn C — Nâng producer/client

- Deploy Checkout v2 với feature flag reservationV2 OFF.
- Xác minh Checkout v2 gọi được Inventory v2 và vẫn fallback an toàn nếu cần.
- Chỉ bật flag khi endpoint mới đã sẵn sàng ở mọi provider đích.

### Giai đoạn D — Enable contract mới

- Bật flag cho cohort nhỏ.
- Checkout phát OrderReserved v2.
- Order Consumer v2 xử lý message.
- Theo dõi latency, reservation conflict, event lag và business outcome.

### Giai đoạn E — Contract

- Xác nhận không còn Checkout v1, consumer v1 hoặc replay worker cũ.
- Hết event retention và rollback window.
- Gỡ endpoint/event v1 theo deprecation plan.
- Dọn fallback code sau approval.

### Ma trận release

| Thành phần | Trước | Expand | Enable | Contract |
| --- | --- | --- | --- | --- |
| Inventory API | v1 | v2 hỗ trợ API cũ/mới | v2 | v2, bỏ API cũ sau hạn |
| Order Consumer | v1 | v2 đọc event cũ/mới | v2 | v2, bỏ decoder cũ sau hạn |
| Checkout | v1 | v2, flag OFF | v2, flag ON theo cohort | v2 |
| Event schema | v1 | v1 | v1/v2 có kiểm soát | v2 sau khi hết replay window |
| Database | S1 | S2 expanded | S2 | S3 sau approval |

### 13.1. Thứ tự thao tác trên Kubernetes

Trong lab, giả sử các manifest đã được review và mỗi Deployment có readiness probe cùng image digest bất biến. Thứ tự apply thể hiện hai dependency cần chuẩn bị trước Checkout: Inventory là API provider và Order Consumer là event consumer.

~~~bash
# 1. Mở rộng API provider trước; Checkout v1 vẫn phải gọi được
kubectl -n production apply -f inventory-v2-compatible.yaml
kubectl -n production rollout status deployment/inventory --timeout=300s

# 2. Nâng consumer để đọc event cũ và event mới
kubectl -n production apply -f order-consumer-v2.yaml
kubectl -n production rollout status deployment/order-consumer --timeout=300s

# 3. Chỉ sau khi hai dependency đạt gate mới nâng producer/client
kubectl -n production apply -f checkout-v2-flag-off.yaml
kubectl -n production rollout status deployment/checkout --timeout=300s

# 4. Kiểm tra version, Pod và event trước khi bật contract mới
kubectl -n production get pods -l app=inventory -L version
kubectl -n production get pods -l app=order-consumer -L version
kubectl -n production get pods -l app=checkout -L version
kubectl -n production get events --sort-by=.lastTimestamp
~~~

Các tên file và Deployment là ví dụ cho lab. Trong pipeline thật, mỗi bước cần contract test, synthetic transaction, kiểm tra consumer lag/DLQ và metric theo version. Nếu một dependency chưa đạt, dừng wave và giữ producer ở chế độ chưa phát contract mới; không tiếp tục chỉ vì lệnh apply thành công.

## 14. Runbook phối hợp thứ tự nâng cấp

### Trước release

- Liệt kê producer, consumer, API provider/client và shared dependency.
- Vẽ dependency graph có hướng và loại contract.
- Tạo ma trận phiên bản được phép.
- Chạy contract/schema tests cho các tổ hợp mixed-version.
- Xác định thứ tự provider-expand, consumer-tolerant, producer-enable.
- Kiểm tra database migration, queue retention, cache/token và config.
- Xác định owner, wave, deadline, rollback trigger và RTO.

### Trong release

1. Triển khai thay đổi additive cho dependency/provider.
2. Nâng consumer để hiểu cả dữ liệu cũ và mới.
3. Xác minh consumer, replay worker và region dự phòng đã sẵn sàng.
4. Nâng producer/client nhưng giữ contract mới chưa bật.
5. Chạy synthetic/contract test xuyên service.
6. Bật phát dữ liệu mới theo cohort hoặc traffic nhỏ.
7. Theo dõi lỗi theo cặp producer-consumer version.
8. Mở rộng wave khi guardrail đạt.

### Khi phát hiện lỗi

- Dừng wave và ngăn producer phát thêm contract mới.
- Giữ consumer tolerant để xử lý message đã tồn tại.
- Xác định tổ hợp version lỗi.
- Tắt flag hoặc route mới nếu có thể.
- Rollback service gây lỗi sau khi kiểm tra compatibility.
- Không rollback shared schema/identity/cache một cách máy móc.
- Đối soát dữ liệu, queue, retry và side effect.

### Sau release

- Xác nhận mọi service và worker ở version mục tiêu.
- Theo dõi queue cũ, replay window và fallback path.
- Xác nhận không còn client/consumer phụ thuộc contract cũ.
- Lưu compatibility matrix, test result, migration record và quyết định.
- Chỉ contract/remove legacy interface sau deadline và approval.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Luôn nâng producer trước consumer | Consumer cũ có thể reject dữ liệu mới | Consumer tolerant trước khi producer phát format mới |
| Luôn nâng dependency trước mà không phân loại luồng | Có thể nâng sai phía trong event/API flow | Xác định provider/client và producer/consumer riêng |
| Chỉ test v2 với v2 | Bỏ sót lỗi trong giai đoạn mixed-version | Test ma trận P1/C1, P1/C2, P2/C1, P2/C2 |
| Xóa field cũ ngay khi producer v2 chạy | Consumer/queue cũ còn cần field đó | Deprecation window và telemetry usage |
| Không kiểm tra DLQ và replay worker | Message lịch sử không xử lý được | Kiểm tra mọi consumer, kể cả công cụ vận hành |
| Đổi enum mà không có unknown handling | Consumer cũ crash hoặc gán trạng thái sai | Default/quarantine an toàn và contract test |
| Dual-write không có reconciliation | Cột cũ/mới lệch dữ liệu | Transaction/outbox và metric đối soát |
| Deploy đồng thời cả dependency graph | Blast radius lớn, rollback khó | Chia wave và gate từng nhóm |
| Rollback tất cả service theo thứ tự ngược | Consumer mới có thể không đọc message đã phát | Phân tích state và compatibility trước từng rollback |
| Coi readiness là contract compatibility | Pod khỏe nhưng giao tiếp sai | Contract, integration và business tests |
| Không đặt hạn cho mixed-version | Legacy path tồn tại vô thời hạn | Owner, sunset date và exception process |

## 16. Bài thực hành: nâng cấp producer, consumer và dependency theo thứ tự

### Mục tiêu

- Lập dependency graph cho một luồng event và một luồng API.
- Tạo compatibility matrix cho v1/v2.
- Nâng consumer trước producer trong event flow.
- Nâng provider trước client trong API flow.
- Kiểm tra database expand migration.
- Mô phỏng rollback producer mà giữ consumer mới.
- Xác minh message cũ, message mới và dữ liệu vẫn xử lý đúng.

### Điều kiện lab

- Kubernetes cluster thử nghiệm hoặc namespace riêng.
- Các service Checkout, Inventory và Order Consumer phiên bản v1/v2.
- Message broker hoặc event fixture.
- Database sandbox có schema S1/S2.
- Contract test hoặc integration test có thể chạy tự động.
- Dashboard/log phân biệt service version và schema version.
- Không chạy migration phá hủy hoặc phát event thử vào production.

### Thực hành A — Event consumer-first

1. Deploy Order Consumer v1 và producer Checkout v1.
2. Tạo message v1 và xác nhận consumer xử lý thành công.
3. Deploy Consumer v2 có thể đọc message v1/v2.
4. Replay message v1 cũ và xác nhận kết quả đúng.
5. Chạy contract test với message v2 nhưng chưa bật producer.
6. Deploy producer v2 ở chế độ chưa phát field mới.
7. Bật phát event v2 trong lab.
8. Kiểm tra consumer parse, lag, retry và DLQ.

### Thực hành B — API provider-first

1. Deploy Inventory provider v1 và Checkout client v1.
2. Deploy Inventory v2 hỗ trợ endpoint cũ và endpoint mới.
3. Xác nhận Checkout v1 vẫn gọi thành công.
4. Deploy Checkout v2 nhưng giữ feature flag endpoint mới OFF.
5. Bật flag sau khi kiểm tra mọi provider đích.
6. Kiểm tra request/response và fallback path.
7. Tắt flag và xác minh client quay về contract cũ mà không cần rollback image.

### Thực hành C — Database expand-contract

1. Tạo schema S1.
2. Thêm cột mới theo migration expand để tạo S2.
3. Xác nhận app v1 vẫn chạy trên S2.
4. Deploy app v2 có dual-read/fallback.
5. Backfill dữ liệu và đối soát.
6. Mô phỏng rollback app về v1.
7. Xác nhận schema S2 vẫn giữ cấu trúc v1 cần.
8. Không drop cột cũ trong lab cho đến khi tất cả consumer cũ đã được loại bỏ.

### Thực hành D — Rollback một phía

1. Để consumer v2 xử lý được event v1/v2.
2. Bật producer v2 và phát một số event v2.
3. Mô phỏng producer v2 lỗi.
4. Tắt producer feature flag hoặc route mới.
5. Rollback producer về v1.
6. Giữ consumer v2 và xác nhận nó vẫn xử lý event cũ còn trong queue.
7. Đối soát event và business state.

### Nhật ký lab

| Mốc | API provider | API client | Event producer | Event consumer | Schema | Gate |
| --- | --- | --- | --- | --- | --- | --- |
| Baseline | v1 | v1 | v1 | v1 | S1 | PASS |
| Expand | v2 compatible | v1 | v1 | v1 | S2 | Provider/schema pass |
| Consumer ready | v2 | v1 | v1 | v2 tolerant | S2 | Replay v1 pass |
| Client/producer | v2 | v2, flag OFF | v2, old format | v2 | S2 | Mixed-version pass |
| Enable | v2 | v2, flag ON | v2 format | v2 | S2 | Business guardrail |
| Rollback drill | v2 | v1 or flag OFF | v1 | v2 | S2 | Old/new queue safe |
| Contract | v2 | v2 | v2 | v2 | S3 | Approval and retention passed |

## 17. Tự kiểm tra kiến thức

1. Vì sao producer và consumer là vai trò theo từng luồng chứ không phải nhãn cố định cho một service?
2. Trong event-driven system, vì sao thường nâng consumer tolerant trước producer?
3. Trong HTTP flow, nếu Checkout là client và Inventory là provider, bên nào nên mở rộng contract trước?
4. Vì sao cần kiểm tra P2 → C1 và P1 → C2?
5. Vì sao consumer mới phải đọc được message cũ còn trong queue?
6. Nếu v2 thêm enum value, consumer v1 có thể gặp lỗi gì dù payload vẫn parse được?
7. Khi nào database contract/drop cột cũ được phép thực hiện?
8. Nếu dependency graph có chu trình, làm sao tạo trạng thái trung gian tương thích?
9. Khi producer v2 lỗi sau khi đã phát event mới, có nên rollback consumer về v1 ngay không?
10. Những metric nào giúp phát hiện version skew trong production?

**Gợi ý đối chiếu:** (1) một service có thể vừa phát event vừa gọi API; (2) để consumer hiểu schema mới trước khi producer phát; (3) Inventory provider mở rộng trước, Checkout client dùng sau; (4) hai tổ hợp có thể xuất hiện khi rollout và rollback; (5) queue/replay giữ dữ liệu được tạo từ phiên bản trước; (6) crash, reject hoặc gán trạng thái sai nếu unknown enum không được xử lý; (7) khi không còn service/worker/client dùng field cũ, hết rollback window và owner phê duyệt; (8) bridge/adapter, contract ổn định, expand-contract và feature flag; (9) không mặc định, consumer v2 có thể cần đọc event v2 đã tồn tại; (10) API error theo cặp version, parse error, DLQ, lag, schema mismatch, DB/cache/token error và fallback rate.

---

**Nguyên tắc vận hành:** thứ tự nâng cấp phải theo chiều contract của từng luồng: consumer hiểu dữ liệu mới trước khi producer phát; API provider mở rộng trước khi client dùng contract mới; schema được expand trước khi code phụ thuộc; và legacy contract chỉ bị loại bỏ sau khi mọi consumer, queue replay và rollback window đã qua gate.
