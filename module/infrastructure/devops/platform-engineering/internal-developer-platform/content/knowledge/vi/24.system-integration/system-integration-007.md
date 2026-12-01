# Đồng bộ thông tin khi webhook bị mất, trễ hoặc đến sai thứ tự

Internal Developer Platform (IDP) thường tích hợp với nhiều hệ thống bên ngoài và nội bộ: hệ thống danh tính, service catalog, Git provider, CI/CD, cloud API, hệ thống ticket, secret manager và nền tảng quan sát. Webhook giúp một hệ thống thông báo cho IDP khi có sự kiện như repository được tạo, thành viên đổi nhóm, pipeline hoàn tất hoặc tài nguyên thay đổi. Nhờ đó, IDP có thể cập nhật thông tin gần thời gian thực mà không phải liên tục truy vấn mọi hệ thống.

Webhook đi qua mạng nên có thể bị mất, gửi lặp, đến trễ hoặc đến sai thứ tự. Endpoint có thể tạm thời không truy cập được; sender có thể retry sau timeout dù receiver đã xử lý; proxy hoặc queue có thể làm thay đổi thứ tự; một event cũ có thể đến sau event mới. Nếu IDP giả định mỗi webhook chỉ đến một lần và theo đúng thứ tự, dữ liệu trong catalog, quyền truy cập hoặc trạng thái triển khai có thể lệch khỏi hệ thống nguồn.

Để đồng bộ đáng tin cậy, cần kết hợp xử lý webhook có tính lặp an toàn với cơ chế phát hiện khoảng trống, đối chiếu trạng thái và khôi phục. Webhook là tín hiệu thông báo thay đổi; trạng thái hiện tại của hệ thống có thẩm quyền vẫn là căn cứ để xác nhận dữ liệu cuối cùng.

## 1. Hiểu các kiểu lỗi của webhook

Một webhook thường gồm yêu cầu HTTP, metadata về event và payload mô tả thay đổi. Sender có thể lưu event vào hàng đợi rồi gửi đến endpoint receiver. Giữa hai phía có nhiều điểm lỗi: tạo event, publish, truyền mạng, xác thực, tiếp nhận, lưu trữ và xử lý nghiệp vụ.

| Tình huống | Nguyên nhân thường gặp | Hậu quả nếu không xử lý |
|---|---|---|
| Event bị mất | Sender không lưu bền vững, retry hết hạn, endpoint không được gọi lại | IDP không biết một thay đổi đã xảy ra |
| Event đến trễ | Queue backlog, retry, mạng chậm hoặc sender xử lý theo batch | Catalog hiển thị trạng thái cũ trong một khoảng thời gian |
| Event đến sai thứ tự | Nhiều worker gửi song song, retry event cũ hoặc partition khác nhau | Trạng thái mới bị ghi đè bởi dữ liệu cũ |
| Event gửi lặp | Receiver timeout sau khi xử lý, sender không nhận được ACK | Một hành động bị thực hiện nhiều lần |
| Event xử lý một phần | Receiver cập nhật DB nhưng lỗi trước khi hoàn tất side effect | Dữ liệu và hệ thống phụ trợ không nhất quán |
| Payload không hợp lệ | Schema thay đổi, dữ liệu thiếu hoặc event bị lỗi | Event bị từ chối hoặc gây lỗi lặp lại |
| Event không còn phù hợp | Tài nguyên đã bị xóa hoặc có thay đổi mới hơn | Receiver tạo lại hoặc phục hồi trạng thái không còn tồn tại |

Các tình huống có thể xảy ra đồng thời. Ví dụ, receiver xử lý event, cập nhật database nhưng trả HTTP 500 do lỗi ghi log; sender retry và gửi lại event. Receiver cần nhận ra đây là cùng một event để không lặp side effect.

## 2. Chọn delivery semantics phù hợp

Có ba cách mô tả phổ biến về bảo đảm giao nhận:

| Semantics | Ý nghĩa | Đánh đổi |
|---|---|---|
| At-most-once | Event được gửi tối đa một lần; có thể mất nếu lỗi xảy ra | Tránh xử lý lặp nhưng không bảo đảm mọi thay đổi được nhận |
| At-least-once | Sender retry cho đến khi nhận ACK hoặc hết chính sách retry; có thể gửi lặp | Giảm khả năng mất event nhưng receiver phải idempotent |
| Exactly-once | Mỗi event tạo đúng một hiệu ứng nghiệp vụ | Khó bảo đảm xuyên suốt qua HTTP, queue, database và hệ thống ngoài |

Trong tích hợp webhook thực tế, nên thiết kế theo hướng at-least-once delivery kết hợp idempotent processing. Không nên tuyên bố “exactly once” chỉ vì sender có event ID hoặc receiver có deduplication. Một giao dịch có thể thành công ở hệ thống đích nhưng ACK bị mất; retry vẫn xảy ra. Muốn đạt hiệu ứng đúng một lần trong phạm vi một database, có thể dùng unique constraint và transaction; khi gọi hệ thống ngoài, cần idempotency key hoặc quy trình đối soát riêng.

Hợp đồng tích hợp phải nêu rõ sender retry trong bao lâu, có retry khi timeout/5xx không, có hỗ trợ redelivery thủ công không, và receiver cần phản hồi trong thời gian nào. Nếu không biết semantics của provider, hãy coi webhook có thể bị gửi lặp, trễ và mất.

## 3. Thiết kế event envelope có định danh và phiên bản

Một event cần có metadata đủ để nhận diện, sắp xếp và truy vết. Không nên dựa vào payload nghiệp vụ để suy ra duy nhất event nào đã được gửi.

Một envelope tham khảo:

```json
{
  "id": "evt_01J9X8Q4M6P2",
  "source": "identity-directory",
  "type": "group.membership.updated",
  "subject": "group/team-commerce",
  "aggregate": {
    "type": "group",
    "id": "grp_2048",
    "version": 18
  },
  "occurredAt": "2026-12-01T09:30:00Z",
  "publishedAt": "2026-12-01T09:30:02Z",
  "schemaVersion": "2.1",
  "data": {
    "memberId": "usr_583",
    "operation": "added"
  }
}
```

Các trường quan trọng:

- `id`: định danh duy nhất của event trong phạm vi source đã xác định.
- `source`: hệ thống phát event, giúp phân biệt namespace event ID.
- `type`: loại thay đổi theo hợp đồng.
- `subject` hoặc `aggregate.id`: đối tượng mà event tác động.
- `aggregate.version`: số phiên bản tăng dần của đối tượng nếu source hỗ trợ.
- `occurredAt`: thời điểm thay đổi xảy ra ở nguồn.
- `publishedAt`: thời điểm sender phát event.
- `schemaVersion`: phiên bản cấu trúc payload.
- `data`: nội dung nghiệp vụ tối thiểu cần thiết.

`occurredAt` hữu ích để quan sát độ trễ nhưng không phải cơ chế sắp xếp đáng tin cậy duy nhất vì clock có thể lệch. Nếu có thể, dùng sequence hoặc version tăng đơn điệu theo từng aggregate. Event ID nên duy nhất và ổn định qua các lần retry.

## 4. Tiếp nhận webhook nhanh và lưu bền vững trước khi ACK

Endpoint webhook nên làm ít việc đồng bộ nhất có thể. Nhiệm vụ đầu tiên là xác thực request, kiểm tra envelope cơ bản và ghi event vào inbox hoặc durable queue. Chỉ trả ACK thành công sau khi event đã được lưu bền vững.

Một luồng tiếp nhận:

```mermaid
flowchart TD
    A[Webhook request] --> B[Kiểm tra TLS, signature và timestamp]
    B -->|Không hợp lệ| X[Trả 4xx và ghi security event]
    B --> C[Validate envelope và schema]
    C -->|Payload sai| Y[Quarantine hoặc trả 4xx theo hợp đồng]
    C --> D[Persist vào inbox / durable queue]
    D -->|Lưu thất bại| Z[Trả 5xx để sender retry]
    D --> E[Trả 2xx ACK]
    E --> F[Worker xử lý bất đồng bộ]
    F --> G[Deduplicate, kiểm tra version và cập nhật state]
```

Không nên thực hiện hàng loạt API call, đồng bộ directory hoặc triển khai tài nguyên ngay trong request handler. Nếu xử lý lâu hơn timeout của sender, sender có thể retry dù công việc vẫn đang chạy. Worker bất đồng bộ giúp tách thời gian tiếp nhận khỏi thời gian xử lý.

Nếu inbox và business state nằm trong cùng database, có thể ghi event vào inbox trong transaction. Nếu dùng broker, cần bảo đảm việc publish vào broker hoàn tất trước khi ACK. Một queue chỉ nằm trong memory của process không đủ bền vững để xác nhận đã nhận event.

## 5. Dùng inbox và unique key để chống xử lý trùng

Inbox pattern lưu event đã nhận trước khi xử lý. Một unique key như `(source, event_id)` giúp database từ chối bản ghi trùng. Worker có thể lấy các event ở trạng thái pending và xử lý theo cơ chế retry nội bộ.

Ví dụ bảng inbox khái niệm:

| Trường | Vai trò |
|---|---|
| `source` | Namespace của sender |
| `event_id` | ID ổn định của event |
| `aggregate_id` | Đối tượng chịu tác động |
| `aggregate_version` | Version hoặc sequence của đối tượng |
| `event_type` | Loại event |
| `payload` | Payload đã xác thực và chuẩn hóa |
| `received_at` | Thời điểm receiver nhận |
| `status` | Pending, processing, processed, retrying hoặc quarantined |
| `attempt_count` | Số lần xử lý |
| `last_error` | Mã lỗi an toàn để điều tra |

Khi event trùng đã được xử lý, receiver có thể trả lại kết quả đã ghi nhận hoặc đánh dấu duplicate mà không chạy lại side effect. Unique constraint phải được áp dụng ở storage bền vững; chỉ kiểm tra một cache trong memory sẽ không chống được duplicate sau khi process restart hoặc nhiều replica cùng xử lý.

Thời gian giữ deduplication record phải dài hơn khoảng thời gian sender có thể redeliver và phù hợp yêu cầu replay. Nếu xóa record quá sớm, một event cũ được gửi lại có thể bị xử lý như mới. Với event quan trọng, có thể giữ ID và kết quả xử lý lâu dài trong event ledger.

## 6. Làm cho xử lý nghiệp vụ idempotent

Idempotent processing nghĩa là cùng một event được xử lý nhiều lần vẫn dẫn đến cùng trạng thái cuối, không tạo thêm hiệu ứng ngoài ý muốn.

Các cách thực hiện:

- Dùng event ID làm khóa deduplication.
- Dùng unique constraint cho thao tác tạo tài nguyên hoặc quan hệ.
- Dùng upsert theo resource ID thay vì luôn insert bản ghi mới.
- Ghi trạng thái xử lý và cập nhật business state trong cùng transaction khi có thể.
- Với API ngoài, truyền idempotency key nếu provider hỗ trợ.
- Trước khi thực hiện side effect, kiểm tra trạng thái hiện tại hoặc version đã áp dụng.
- Tránh thao tác kiểu “tăng thêm một” nếu event thực chất biểu diễn trạng thái tuyệt đối.

Ví dụ, event `service.created` nên tạo hoặc cập nhật catalog entry theo `serviceId`; nếu event đến lần hai, không tạo thêm một service mới. Event `replica_count.changed` nên mang giá trị đích như `replicas=4`, thay vì chỉ nói “tăng một replica”, vì thao tác tương đối khó chống lặp.

Idempotency ở database không tự bảo đảm side effect ngoài database cũng chỉ xảy ra một lần. Nếu worker cập nhật catalog rồi gọi hệ thống ticket, process có thể crash giữa hai bước. Cần lưu trạng thái side effect, dùng outbox hoặc gọi API đích với idempotency key để retry an toàn.

## 7. Xử lý event đến sai thứ tự bằng version hoặc sequence

Thứ tự HTTP request đến receiver không nhất thiết là thứ tự thay đổi ở nguồn. Ví dụ, một event đổi owner từ `team-a` sang `team-b` có version 12; event tiếp theo đổi sang `team-c` có version 13. Nếu event version 13 đến trước và version 12 đến sau, receiver không được để dữ liệu quay lại `team-b`.

Nếu source cung cấp version tăng dần theo đối tượng, có thể áp dụng quy tắc:

| Điều kiện | Cách xử lý |
|---|---|
| `event.version` lớn hơn version đã áp dụng và liền kề | Áp dụng event, cập nhật version |
| `event.version` bằng version đã áp dụng và cùng event ID | Xem là duplicate |
| `event.version` nhỏ hơn version đã áp dụng | Bỏ qua như event cũ, lưu audit |
| `event.version` lớn hơn nhưng có khoảng trống | Đánh dấu gap, truy vấn nguồn hoặc buffer chờ event thiếu |
| Không có version đáng tin cậy | Dùng event như tín hiệu để đọc trạng thái hiện tại từ API nguồn |

Không nên sắp xếp toàn bộ event theo timestamp toàn hệ thống. Cần thứ tự theo aggregate hoặc partition key, ví dụ một `serviceId`, `userId` hoặc `repositoryId`. Hai event thuộc hai service độc lập không cần có thứ tự toàn cục.

Nếu source không cung cấp sequence, có thể dùng `updatedAt` hoặc revision của resource như một chỉ báo, nhưng phải hiểu giới hạn về clock skew và độ phân giải timestamp. Khi không thể xác định thứ tự chắc chắn, cách an toàn hơn là fetch trạng thái hiện tại từ nguồn có thẩm quyền.

## 8. Phát hiện khoảng trống và buffer event

Giả sử receiver đã áp dụng version 20 và nhận version 22. Điều này có thể cho thấy version 21 bị mất hoặc chưa đến. Nếu event 22 là delta phụ thuộc vào thay đổi trước, áp dụng ngay có thể tạo trạng thái sai.

Có hai cách xử lý chính:

- **Buffer:** giữ event 22 ở trạng thái chờ trong một khoảng thời gian, chờ version 21 đến. Nếu khoảng chờ hết hạn, chuyển sang reconciliation.
- **Fetch current state:** truy vấn API nguồn để lấy snapshot/version mới nhất, cập nhật local state rồi đánh dấu các event cũ hơn là đã được supersede.

Buffer phù hợp khi event là delta và source có thể redeliver event bị thiếu. Fetch current state phù hợp khi API nguồn trả trạng thái hiện tại đáng tin cậy. Cần đặt giới hạn số event chờ và thời gian chờ để tránh queue bị chặn bởi một gap không bao giờ được lấp đầy.

Khi phát hiện gap, ghi lại aggregate ID, expected version, received version và thời điểm. Điều này giúp vận hành biết một nguồn đang mất event có hệ thống hay chỉ có độ trễ tạm thời.

## 9. Phân biệt event dạng delta và event dạng state snapshot

Event dạng delta chỉ mô tả thay đổi, ví dụ `member_added` hoặc `quota_increased_by_2`. Event dạng snapshot mô tả trạng thái mới, ví dụ `members=[...]` hoặc `replica_count=4`.

| Loại event | Ưu điểm | Rủi ro khi đến trễ/sai thứ tự |
|---|---|---|
| Delta | Payload nhỏ, mô tả rõ thay đổi | Thường phụ thuộc thứ tự; mất một event có thể làm sai trạng thái tích lũy |
| Snapshot | Có thể thay thế state cũ trực tiếp | Payload lớn hơn; snapshot cũ đến sau có thể ghi đè snapshot mới nếu không kiểm tra version |

Nếu dùng delta, cần sequence, gap detection và replay. Nếu dùng snapshot, vẫn cần version hoặc revision để từ chối snapshot cũ. Một chiến lược phổ biến là webhook chỉ báo “resource đã thay đổi”; receiver sau đó gọi API nguồn lấy snapshot mới nhất. Cách này giảm phụ thuộc vào thứ tự payload nhưng cần xử lý rate limit và API availability.

## 10. Thiết kế retry ở sender và receiver

Retry giúp vượt qua lỗi tạm thời nhưng có thể khuếch đại tải nếu không có giới hạn. Sender nên dùng exponential backoff và jitter; receiver worker cũng cần retry có giới hạn theo loại lỗi.

Ví dụ lịch retry khái niệm:

| Lần thử | Thời gian chờ minh họa |
|---:|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |

Thực tế cần thêm jitter ngẫu nhiên, giới hạn thời gian tổng và tôn trọng `Retry-After` nếu sender/provider hỗ trợ. Không nên để mọi event retry đồng thời theo cùng một lịch cố định vì có thể tạo thundering herd sau khi endpoint phục hồi.

Phân loại lỗi:

- **Lỗi tạm thời:** timeout, connection reset, HTTP 429, một số lỗi 5xx hoặc dependency unavailable. Có thể retry.
- **Lỗi vĩnh viễn của request:** signature sai, schema không hỗ trợ, event thiếu trường bắt buộc hoặc resource không hợp lệ. Thường cần 4xx và xử lý/quarantine theo hợp đồng.
- **Lỗi nghiệp vụ có thể khắc phục:** dependency nội bộ tạm thời lỗi, version gap hoặc resource chưa được provision. Có thể retry nội bộ với backoff.
- **Poison event:** cùng một payload luôn gây lỗi do dữ liệu hoặc code path. Sau số lần thử giới hạn, chuyển quarantine/DLQ để không chặn queue.

Không trả 2xx trước khi event được lưu bền vững. Ngược lại, không trả 5xx cho một duplicate đã được xử lý thành công chỉ vì receiver không muốn xử lý lại; sender sẽ retry vô ích. Cần quy định rõ mã phản hồi cho duplicate và lỗi validation.

## 11. Dùng Dead Letter Queue và quarantine có kiểm soát

Dead Letter Queue (DLQ) lưu các event không thể xử lý sau số lần retry hoặc thời hạn quy định. DLQ ngăn một poison event chặn các event khác và cung cấp điểm điều tra.

Một bản ghi DLQ nên chứa:

- Event ID, source, type, aggregate ID/version.
- Payload đã được bảo vệ hoặc reference đến payload lưu an toàn.
- Số lần thử, thời điểm thử cuối và reason code.
- Lỗi đã được phân loại, không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- Consumer/version code đã xử lý.
- Trạng thái xử lý thủ công, replay hoặc bỏ qua.

Replay DLQ không nên là thao tác “gửi lại tất cả” không kiểm soát. Người vận hành cần xác định nguyên nhân đã được khắc phục, schema/consumer tương thích, event có còn phù hợp và replay có thể tạo side effect hay không. Có thể replay vào hàng đợi riêng, theo batch nhỏ và quan sát kết quả.

Nếu event cũ đã bị thay thế bởi snapshot mới hơn, không nên replay delta cũ chỉ để làm đầy sequence; có thể đánh dấu superseded sau khi reconciliation xác nhận state. Mọi thao tác replay, skip hoặc redrive cần audit.

## 12. Dùng reconciliation để khôi phục event bị mất

Retry chỉ xử lý event mà sender còn giữ và có thể gửi lại. Nếu event bị mất trước khi publish, hết thời hạn retry hoặc bị xóa khỏi queue, receiver không thể biết có khoảng trống nếu không đối chiếu trạng thái nguồn.

Reconciliation là quy trình so sánh dữ liệu IDP đang lưu với trạng thái hiện tại của hệ thống có thẩm quyền, sau đó phát hiện và sửa khác biệt.

Một chu kỳ reconciliation có thể gồm:

1. Chọn tập resource cần đối chiếu theo source, tenant hoặc loại dữ liệu.
2. Lấy snapshot hoặc danh sách có pagination từ API nguồn.
3. Dùng cursor, updated timestamp hoặc version để xác định phạm vi thay đổi.
4. So sánh source state với local state theo resource ID.
5. Tạo danh sách missing, stale, extra hoặc conflicting records.
6. Áp dụng cập nhật idempotent và ghi version/source timestamp.
7. Xử lý resource đã bị xóa bằng tombstone hoặc trạng thái deactivated.
8. Ghi kết quả, số lượng chênh lệch và cursor đã hoàn tất.

Reconciliation nên chạy định kỳ và cũng có thể được kích hoạt khi phát hiện gap, DLQ tăng hoặc webhook delivery bị gián đoạn. Webhook cung cấp độ trễ thấp; reconciliation cung cấp khả năng hội tụ cuối cùng.

## 13. Dùng cursor và watermark khi đọc lại dữ liệu nguồn

Khi API nguồn hỗ trợ pagination hoặc change feed, cần lưu cursor để tiếp tục từ vị trí đã xử lý. Cursor có thể là opaque token, sequence hoặc timestamp tùy nhà cung cấp.

Một quy trình an toàn cần:

- Lưu cursor sau khi toàn bộ page/batch đã được xử lý thành công.
- Không tăng cursor trước khi cập nhật local state đã commit.
- Dùng overlap window nếu nguồn chỉ cung cấp `updatedAt` và có thể xuất hiện dữ liệu đến trễ.
- Deduplicate theo resource ID/version trong vùng overlap.
- Xử lý pagination snapshot nhất quán nếu API có hỗ trợ.
- Có cơ chế full resync khi cursor hết hạn hoặc không còn hợp lệ.

Watermark biểu thị mốc thời gian hoặc sequence mà hệ thống tin rằng đã xử lý đầy đủ. Nếu source có eventual consistency, watermark cần chậm hơn thời điểm hiện tại một khoảng an toàn để các cập nhật trễ có cơ hội xuất hiện. Không nên dùng `now()` làm watermark nếu API nguồn không bảo đảm dữ liệu đã đầy đủ đến thời điểm đó.

## 14. Xử lý event xóa và tombstone

Event xóa có thể đến trễ hơn event tạo hoặc cập nhật. Nếu receiver xóa cứng record ngay, một event cập nhật cũ đến sau có thể tạo lại resource đã bị xóa.

Tombstone là dấu ghi nhận rằng resource đã bị xóa hoặc vô hiệu hóa tại một version/revision cụ thể. Ví dụ:

```json
{
  "id": "evt_01J9X9DELETE",
  "type": "service.deleted",
  "aggregate": {
    "type": "service",
    "id": "svc-orders-api",
    "version": 24
  },
  "data": {
    "deleted": true,
    "reason": "owner-requested"
  }
}
```

Local state có thể chuyển sang `deprovisioned` hoặc `deleted` kèm version 24. Nếu event update version 23 đến sau, receiver bỏ qua vì cũ hơn tombstone. Tombstone cần được giữ đủ lâu để chống event trễ và phục vụ audit; thời gian giữ phụ thuộc retention của nguồn và yêu cầu nghiệp vụ.

Xóa khỏi catalog không nhất thiết đồng nghĩa xóa ngay tài nguyên cloud hoặc dữ liệu audit. IDP cần phân biệt trạng thái catalog, trạng thái deprovision và chính sách retention.

## 15. Dùng Transactional Outbox ở hệ thống phát event

Nếu có quyền thiết kế hệ thống phát event, Transactional Outbox giúp tránh trường hợp business database đã commit nhưng webhook không được publish. Trong cùng một transaction, ứng dụng cập nhật dữ liệu nghiệp vụ và ghi một outbox record. Một publisher riêng đọc outbox, gửi event đến broker hoặc webhook endpoint, sau đó đánh dấu đã publish.

```mermaid
flowchart TD
    A[Business command] --> B[Database transaction]
    B --> C[Update business state]
    B --> D[Insert outbox event]
    C --> E[Commit cùng transaction]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Message broker / webhook sender]
    G --> H[IDP receiver inbox]
```

Outbox bảo đảm thay đổi nghiệp vụ và bản ghi event được commit cùng nhau trong database. Publisher vẫn có thể gửi lặp nếu crash sau khi gửi nhưng trước khi đánh dấu published; vì vậy receiver vẫn cần deduplication. Outbox không tự tạo exactly-once delivery xuyên hệ thống, nhưng loại bỏ một cửa sổ mất event quan trọng.

## 16. Dùng Inbox pattern ở receiver

Inbox là phía nhận tương ứng với outbox. Receiver lưu event và trạng thái xử lý bền vững. Nếu cập nhật local business state và đánh dấu inbox processed trong cùng transaction, hệ thống tránh trường hợp đánh dấu đã xử lý nhưng dữ liệu chưa cập nhật hoặc ngược lại.

Nếu xử lý yêu cầu gọi API ngoài, không thể bao một transaction database và HTTP call trong cùng một giao dịch ACID thông thường. Có thể:

- Ghi yêu cầu side effect vào outbox nội bộ trong transaction.
- Worker gọi API ngoài bằng idempotency key.
- Lưu response và trạng thái hoàn tất.
- Retry khi lỗi tạm thời và quarantine khi lỗi vĩnh viễn.

Kết hợp outbox ở sender và inbox ở receiver giúp xây dựng luồng giao nhận có thể phục hồi, nhưng vẫn cần xử lý duplicate, ordering và reconciliation.

## 17. Chọn chiến lược đồng bộ theo loại dữ liệu

Không phải dữ liệu nào cũng cần xử lý event theo cùng cách. Ví dụ, trạng thái pipeline có thể được cập nhật bằng event và truy vấn lại run detail; group membership cần đảm bảo quyền thu hồi kịp thời; service catalog có thể chấp nhận eventual consistency trong vài phút.

| Dữ liệu | Cách xử lý phù hợp | Lý do |
|---|---|---|
| Pipeline/job status | Webhook + fetch run detail khi event đến | Event có thể đến lặp; API run detail là nguồn xác nhận trạng thái |
| User/group membership | Webhook nhanh + reconciliation định kỳ, ưu tiên thu hồi quyền | Event mất có thể để lại quyền dư thừa |
| Service catalog metadata | Event + upsert theo resource version + full/partial sync | Có thể hội tụ theo trạng thái nguồn |
| Cloud resource inventory | Event từ cloud + periodic inventory scan | Có thể có event bị bỏ lỡ hoặc thay đổi ngoài IDP |
| Deployment status | Controller watch/event + query observed state | Cần phân biệt desired revision và runtime observation |
| Secret/certificate lifecycle | Event + kiểm tra expiry/version trực tiếp từ nguồn | Không được bỏ sót revoke hoặc expiry quan trọng |

Độ trễ đồng bộ chấp nhận được cần dựa trên tác động. Một cập nhật tên hiển thị có thể chậm vài phút; thu hồi quyền production hoặc certificate bị xâm phạm cần đường xử lý ưu tiên và cảnh báo ngay.

## 18. Giải quyết xung đột giữa webhook và thao tác người dùng

IDP có thể nhận webhook đồng thời người dùng chỉnh sửa thông tin trong portal. Cần xác định trường nào do hệ thống nguồn sở hữu và trường nào là metadata nội bộ.

Ví dụ, organizational directory là nguồn có thẩm quyền cho email và group membership; IDP là nguồn có thẩm quyền cho nhãn hiển thị nội bộ hoặc liên kết dashboard. Một webhook không nên ghi đè trường do IDP sở hữu.

Các chiến lược:

- **Field ownership:** quy định nguồn nào được phép cập nhật từng trường.
- **Source version:** dùng version/revision để từ chối cập nhật cũ.
- **Compare-and-set:** chỉ cập nhật nếu local version vẫn bằng version đã đọc.
- **Merge rule:** hợp nhất các trường độc lập theo quy tắc rõ ràng.
- **Manual resolution:** đưa xung đột nhạy cảm vào hàng chờ xử lý, không tự chọn ngẫu nhiên.

Không nên dùng “last write wins” dựa trên thời điểm receiver nhận request. Event đến sau chưa chắc phản ánh thay đổi mới hơn. Nếu không có version đáng tin cậy, đọc lại resource từ nguồn có thẩm quyền trước khi cập nhật.

## 19. Quản lý schema evolution và event không tương thích

Event schema có thể thay đổi khi hệ thống nguồn bổ sung trường, đổi kiểu dữ liệu hoặc đổi semantics. Receiver cần kiểm tra `schemaVersion` và có chiến lược tương thích.

Các nguyên tắc:

- Ưu tiên thay đổi tương thích ngược như thêm trường optional.
- Không đổi ý nghĩa trường hiện tại mà không tăng version hoặc công bố migration.
- Receiver bỏ qua trường không biết nếu schema cho phép, nhưng không bỏ qua trường bắt buộc mà không báo lỗi.
- Version hóa event type hoặc schema theo hợp đồng được công bố.
- Có consumer contract test giữa sender và receiver.
- Theo dõi event bị quarantine do schema không hỗ trợ.
- Có thời hạn hỗ trợ phiên bản cũ và kế hoạch nâng cấp consumer.

Không nên parse payload bằng cách giả định field luôn tồn tại hoặc kiểu dữ liệu không thay đổi. Event sai schema cần được giữ an toàn để điều tra hoặc replay sau khi cập nhật consumer.

## 20. Bảo vệ webhook khỏi giả mạo và replay

Webhook endpoint thường có thể truy cập từ mạng ngoài hoặc mạng tích hợp. Người tấn công có thể giả mạo event, phát lại request cũ hoặc khai thác payload để truy cập hệ thống nội bộ.

Các biện pháp bảo vệ:

- Dùng HTTPS/TLS; cân nhắc mTLS cho kết nối giữa hệ thống được quản lý.
- Xác minh chữ ký HMAC hoặc chữ ký bất đối xứng theo giao thức của provider.
- Tính chữ ký trên raw request body đúng định dạng; so sánh constant-time.
- Kiểm tra timestamp và giới hạn tuổi request để giảm replay.
- Dùng event ID để deduplicate; timestamp một mình không ngăn replay.
- Xoay vòng webhook secret với giai đoạn overlap và audit.
- Giới hạn kích thước payload, content type, request rate và timeout.
- Không tin URL hoặc địa chỉ do payload cung cấp để server tự gọi; tránh SSRF.
- Kiểm tra tenant/source binding để event của tổ chức này không cập nhật dữ liệu tổ chức khác.

Chỉ allowlist IP không đủ nếu provider dùng dải IP thay đổi hoặc có nhiều vùng. Có thể kết hợp signature, network control và xác minh danh tính sender. Không ghi secret ký hoặc payload nhạy cảm vào log.

## 21. Thiết kế xử lý theo tenant và rate limit

Một IDP có thể nhận webhook từ nhiều tenant hoặc nhiều hệ thống nguồn. Một sender bị lỗi có thể tạo lượng retry lớn và làm chậm toàn bộ queue.

Nên:

- Xác định tenant/source từ cấu hình endpoint hoặc credential đã xác minh, không chỉ từ payload.
- Tách queue hoặc partition theo source/tenant khi cần cô lập tải.
- Áp dụng rate limit và quota tiếp nhận theo sender.
- Dùng fair scheduling để một tenant không chiếm hết worker.
- Giới hạn concurrency và retry budget theo dependency.
- Có circuit breaker khi API nguồn liên tục lỗi.
- Ưu tiên event liên quan đến thu hồi quyền hoặc rủi ro bảo mật theo policy.
- Theo dõi backlog và độ trễ theo tenant để phát hiện ảnh hưởng cục bộ.

Nếu dùng một queue chung, cần đảm bảo poison event hoặc retry storm không chặn các event khác. Có thể dùng dead-letter queue riêng theo loại event và giới hạn số lần retry.

## 22. Đo lường chất lượng webhook và độ hội tụ dữ liệu

Một hệ thống có webhook endpoint trả 2xx nhanh chưa chắc đồng bộ chính xác. Cần đo cả giao nhận, xử lý và mức độ khớp với nguồn.

Các chỉ số hữu ích:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Delivery | Số event nhận, tỷ lệ ACK, retry count, delivery failure | Sender có gửi được đến receiver không |
| Processing | Queue age, processing latency, success/failure rate | Receiver có xử lý kịp và đúng không |
| Deduplication | Duplicate rate, duplicate side effect count | Sender retry có được xử lý an toàn không |
| Ordering | Version gap, stale event count, out-of-order count | Có mất hoặc đảo thứ tự theo aggregate không |
| Recovery | DLQ size/age, replay success, reconciliation duration | Hệ thống có phục hồi được event lỗi/mất không |
| Convergence | Số resource khác biệt, sync lag so với source | Local state có hội tụ với source không |
| Security | Invalid signature, replay rejection, rate-limit event | Endpoint có đang bị lạm dụng không |

Nên theo dõi p50/p95/p99 của thời gian từ `occurredAt` đến `processedAt`, nhưng cần lưu ý clock skew. Nếu source cung cấp sequence, đo lag theo sequence hoặc revision thường đáng tin cậy hơn timestamp. Dashboard cần phân nhóm theo source, tenant, event type và consumer version với cardinality được kiểm soát.

## 23. Xây dựng runbook khi phát hiện mất hoặc trễ event

Khi dữ liệu trong IDP khác nguồn, người vận hành cần xác định sự cố nằm ở sender, delivery, receiver hay business processing.

Một quy trình điều tra:

1. Xác định source, tenant, resource ID và event type bị ảnh hưởng.
2. Kiểm tra event ID, occurred time, published time, received time và processed time.
3. Tìm event trong sender delivery log, inbox, queue và DLQ.
4. Kiểm tra retry attempts, HTTP response, signature validation và endpoint availability.
5. So sánh aggregate version/source revision với local version.
6. Nếu thiếu event, gọi reconciliation hoặc fetch snapshot từ nguồn.
7. Nếu event bị quarantine, sửa nguyên nhân rồi replay theo batch có kiểm soát hoặc đánh dấu superseded.
8. Xác minh local state đã hội tụ; kiểm tra side effect như quyền truy cập hoặc tài nguyên đã được cập nhật.
9. Ghi incident, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

Không nên replay toàn bộ queue ngay khi endpoint phục hồi. Trước tiên cần xác định backlog, event nào còn hợp lệ, có thể gây side effect lặp hay không và consumer có đủ capacity để xử lý.

## 24. Ví dụ: đồng bộ group membership khi webhook đến sai thứ tự

Organizational directory là nguồn có thẩm quyền cho group membership. Group `team-commerce` có version 40 với thành viên `user-a` và `user-b`. Người quản trị thêm `user-c`, tạo version 41; sau đó xóa `user-b`, tạo version 42.

Do retry và worker song song, IDP nhận event version 42 trước. Receiver xác thực signature, lưu event vào inbox và worker cập nhật membership theo version 42. Sau đó event version 41 đến. Vì local state đã ở version 42, worker nhận diện version 41 là cũ và không thêm lại `user-b`.

Nếu IDP nhận version 44 trong khi local đang ở version 42, hệ thống phát hiện gap version 43. Nó có thể buffer trong thời gian ngắn để chờ event hoặc gọi API directory lấy snapshot mới nhất. Sau khi nhận snapshot version 44, IDP cập nhật membership, ghi version và đánh dấu các event delta cũ hơn là superseded.

Nếu webhook version 43 bị mất hoàn toàn, periodic reconciliation vẫn phát hiện khác biệt giữa directory và IDP. Vì group membership ảnh hưởng authorization, hệ thống nên đặt mục tiêu hội tụ ngắn, ưu tiên xử lý việc thu hồi quyền và cảnh báo khi dữ liệu provisioning quá cũ.

## 25. Kiểm thử độ bền của luồng webhook

Không nên chỉ kiểm thử trường hợp event đến đúng một lần và receiver luôn hoạt động. Cần mô phỏng lỗi thực tế:

- Gửi cùng event nhiều lần và xác nhận không tạo side effect trùng.
- Gửi event theo thứ tự ngược và xác nhận state không bị lùi version.
- Bỏ một version ở giữa và xác nhận gap detection/reconciliation hoạt động.
- Cho receiver timeout sau khi commit nhưng trước khi trả ACK; xác nhận retry an toàn.
- Dừng worker giữa transaction hoặc side effect và kiểm tra khả năng tiếp tục.
- Làm API nguồn trả 429/5xx và xác nhận backoff, Retry-After, retry budget.
- Gửi payload schema cũ/mới và xác nhận compatibility hoặc quarantine.
- Làm cursor hết hạn và kiểm tra full resync.
- Gửi event delete rồi event update cũ và xác nhận tombstone ngăn tái tạo.
- Gửi signature sai, timestamp cũ và event ID đã dùng để kiểm tra bảo vệ replay.
- Tạo backlog lớn hoặc poison event và xác nhận tenant khác vẫn được phục vụ.

Các bài kiểm thử này có thể chạy trong môi trường staging với dữ liệu giả lập. Với luồng quyền truy cập hoặc deprovisioning, cần xác minh cả trạng thái dữ liệu lẫn hiệu lực quyền thực tế.

## 26. Mẫu rà soát thiết kế đồng bộ webhook

Trước khi tích hợp một nguồn event vào IDP, nhóm nền tảng và nhóm sở hữu hệ thống có thể dùng checklist sau:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Source of truth | Hệ thống nào có thẩm quyền cho từng trường dữ liệu? |
| Delivery semantics | At-least-once, retry window và ACK contract là gì? |
| Event identity | Event ID có ổn định và duy nhất theo source không? |
| Version/order | Có aggregate version, sequence hoặc revision không? |
| Envelope/schema | Event type, schema version, occurred/published time được định nghĩa ra sao? |
| Receiver | Event được lưu bền vững trước ACK ở đâu? |
| Idempotency | Duplicate được phát hiện và side effect được bảo vệ thế nào? |
| Ordering/gap | Event cũ, event đến ngược và version gap được xử lý ra sao? |
| Retry | Backoff, jitter, timeout, Retry-After và retry budget là gì? |
| DLQ | Poison event được quarantine, điều tra và replay thế nào? |
| Reconciliation | Snapshot, cursor, watermark và full resync được thực hiện ra sao? |
| Delete/conflict | Tombstone và field ownership được quản lý thế nào? |
| Security | Signature, replay protection, tenant binding và rate limit ra sao? |
| Observability | Delivery lag, processing lag, gap, DLQ và convergence được đo thế nào? |
| Recovery | Có runbook và kiểm thử mất event, duplicate, reorder, outage không? |

Đồng bộ thông tin khi webhook bị mất, trễ hoặc đến sai thứ tự cần dựa trên khả năng xử lý lặp an toàn và cơ chế hội tụ với nguồn có thẩm quyền. Khi event có định danh/version rõ ràng, receiver lưu bền vững trước ACK, worker deduplicate và kiểm tra thứ tự, còn reconciliation phát hiện khoảng trống, IDP có thể duy trì dữ liệu nhất quán ngay cả khi delivery không hoàn hảo.
