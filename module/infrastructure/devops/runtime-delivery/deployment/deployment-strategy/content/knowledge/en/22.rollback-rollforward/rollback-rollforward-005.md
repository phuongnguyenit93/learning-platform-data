# Kiểm tra ảnh hưởng của dữ liệu do phiên bản mới đã ghi

> **Chương: Rollback và Roll-forward.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này hướng dẫn đánh giá dữ liệu mà phiên bản mới đã tạo hoặc thay đổi trước khi quyết định rollback code, phục hồi dữ liệu hay roll-forward bằng một bản sửa lỗi.

## 1. Vì sao phải kiểm tra dữ liệu trước khi rollback?

Rollback ứng dụng thường được hiểu là đưa binary hoặc image về phiên bản trước. Nhưng trong lúc phiên bản mới chạy, nó có thể đã ghi dữ liệu vào database, cache, queue, object storage hoặc hệ thống bên ngoài. Những thay đổi đó không tự biến mất khi đổi image.

Ví dụ:

- Phiên bản mới ghi một giá trị trạng thái mà phiên bản cũ không hiểu.
- Một migration đã đổi kiểu dữ liệu hoặc xóa cột mà code cũ cần.
- Worker mới đã xử lý message và tạo side effect ở hệ thống thanh toán.
- Một request đã ghi đơn hàng nhưng response bị timeout; client retry làm phát sinh thao tác lặp.
- Một job mới đã cập nhật hàng nghìn bản ghi theo quy tắc sai.
- Một event mới đã được phát sang nhiều consumer hoặc đối tác.

Nếu chỉ rollback code, phiên bản cũ có thể đọc sai dữ liệu mới, ghi đè thông tin hoặc làm hỏng thêm trạng thái. Ngược lại, nếu phục hồi toàn bộ database về snapshot trước release, những giao dịch hợp lệ phát sinh sau snapshot cũng có thể bị mất.

Vì vậy, trước khi chọn hành động phục hồi, cần trả lời:

1. Phiên bản mới đã ghi gì, ở đâu và trong khoảng thời gian nào?
2. Những bản ghi hoặc side effect nào thực sự bị ảnh hưởng?
3. Phiên bản cũ có đọc và tiếp tục xử lý dữ liệu mới an toàn không?
4. Có thể đảo ngược thay đổi mà không làm mất giao dịch hợp lệ không?
5. Có hệ thống downstream nào đã nhận dữ liệu hoặc event đó chưa?
6. Nên rollback code, sửa dữ liệu, tắt chức năng hay roll-forward?

**Nguyên tắc:** rollback code và rollback dữ liệu là hai quyết định khác nhau. Không thực hiện thao tác phục hồi dữ liệu chỉ vì đã quyết định quay lại image cũ.

## 2. Phân biệt rollback, data restore và roll-forward

| Hành động | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| Code rollback | Đưa ứng dụng về artifact/config trước | Phiên bản cũ vẫn tương thích với schema và dữ liệu hiện tại |
| Traffic rollback | Chuyển request khỏi phiên bản lỗi về Stable | Phiên bản Stable vẫn chạy được với state đã ghi |
| Feature disable | Tắt chức năng mới bằng flag hoặc policy | Lỗi nằm ở feature và đường tắt an toàn |
| Data repair/compensation | Sửa các bản ghi hoặc tạo giao dịch bù có kiểm soát | Chỉ một tập dữ liệu bị sai, có thể xác định và đối soát |
| Data restore | Khôi phục dữ liệu từ backup/PITR/snapshot | Dữ liệu bị hỏng diện rộng và có kế hoạch giữ/replay phần ghi hợp lệ |
| Roll-forward | Triển khai bản sửa mới để xử lý state hiện tại | Dữ liệu đã thay đổi hoặc không thể quay lại an toàn |

Các hành động có thể phối hợp. Ví dụ dừng promotion, tắt feature flag, giữ nguyên database, triển khai một bản tương thích để sửa dữ liệu theo batch rồi mới quyết định có rollback phần code khác hay không.

### 2.1. Rollback code không tự rollback database

Khi đổi image trong Kubernetes Deployment, Kubernetes thay Pod theo cấu hình mới. Nó không tự khôi phục database schema, record, message, object hay giao dịch ở payment provider.

Lệnh rollout undo chỉ đưa Pod template về revision trước nếu revision đó còn trong lịch sử. Nó không tự:

- Hoàn tác migration SQL.
- Xóa record mới.
- Thu hồi email hoặc webhook đã gửi.
- Hoàn tiền giao dịch đã capture.
- Xóa message đã phát tới broker.
- Khôi phục object đã overwrite.

Phải xem rollback code là một thay đổi runtime độc lập và đánh giá state hiện tại trước khi thực hiện.

## 3. Lập bản đồ mọi nơi phiên bản mới có thể ghi dữ liệu

Không chỉ database chính mới chứa state. Hãy lập inventory theo từng writer và nơi nhận:

| Nơi ghi | Ví dụ thay đổi | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Relational database | Insert/update/delete, schema migration | Record nào được tạo/sửa/xóa? Transaction đã commit chưa? |
| Redis/cache | Session, key mới, cache value, counter | Có phải source of truth không? TTL/eviction ra sao? |
| Message broker | Event, command, retry, DLQ | Message đã được consume bởi ai? Có thể replay không? |
| Object storage | File, export, manifest, artifact | Object cũ bị overwrite hay versioning còn giữ? |
| Search index | Document mới, mapping, ranking field | Có thể rebuild từ source of truth không? |
| Data warehouse | Event/row phục vụ báo cáo | Có job downstream đã tổng hợp hoặc công bố chưa? |
| External API | Payment, email, SMS, shipping, identity | Side effect có thể hủy, bù hoặc đối soát không? |
| Coordination store | Lease, lock, checkpoint, offset | Owner/lease cũ còn hiệu lực không? |

Với mỗi nơi ghi, xác định:

- Service/process/version đã ghi.
- Tenant, user, region, shard hoặc partition liên quan.
- Thời điểm bắt đầu và kết thúc ghi.
- Record key, transaction ID, event ID hoặc correlation ID.
- Schema/version/format đã ghi.
- Có bản sao, replication, backup hoặc audit log nào.
- Consumer/downstream nào đã nhận dữ liệu.
- Khả năng đọc lại bằng phiên bản cũ.

Nếu không biết đầy đủ write path, chưa đủ cơ sở để kết luận rollback dữ liệu an toàn.

## 4. Xác định khoảng thời gian và phạm vi ảnh hưởng

Điểm bắt đầu không nhất thiết là lúc pipeline báo deploy thành công. Phiên bản mới có thể được chạy trước đó trong staging, migration job hoặc một region pilot. Hãy xác định thời điểm thực tế:

1. Artifact mới được khởi chạy lần đầu.
2. Writer mới bắt đầu nhận request/message.
3. Migration hoặc backfill bắt đầu.
4. Feature flag được bật cho cohort đầu tiên.
5. Lần ghi mới đầu tiên được xác nhận.
6. Lần ghi cuối cùng trước khi dừng exposure.

Phạm vi cần xem xét có thể lớn hơn cohort Canary. Một API mới chỉ nhận 5% request nhưng worker dùng chung queue có thể xử lý message của tất cả tenant. Một migration database global có thể ảnh hưởng cả region chưa rollout.

### 4.1. Xác định writer và version theo thời gian

Tạo timeline kết hợp:

- Release ID, image digest và config revision.
- Pod/worker start time và shutdown time.
- Feature flag assignment/exposure.
- API request và trace có version.
- Database audit/change log hoặc transaction metadata.
- Event/message producer version và consumer group.
- Migration job ID, checkpoint và batch range.
- Thời điểm routing weight thay đổi.

Không dựa vào một timestamp duy nhất nếu clock giữa service, database và broker có thể lệch. Dùng correlation ID, transaction ID và thời gian đã đồng bộ; ghi nhận sai số clock khi điều tra.

### 4.2. Phân loại phạm vi ảnh hưởng

| Mức | Phạm vi | Cách tiếp cận |
| --- | --- | --- |
| Không có write mới | Release chưa nhận traffic hoặc chưa commit state | Có thể rollback code sau khi xác minh |
| Một cohort/tenant | Một nhóm record xác định bị ảnh hưởng | Khoanh vùng, repair và đối soát theo cohort |
| Một region/shard | Dữ liệu ở một failure domain | Cô lập region/shard và kiểm tra replication |
| Shared database/service | Nhiều phiên bản hoặc tenant cùng bị ảnh hưởng | Đánh giá toàn bộ writer và consumer |
| Global/downstream | Event hoặc side effect đã lan ra hệ thống khác | Cần reconciliation/compensation xuyên hệ thống |

## 5. Phân loại thay đổi dữ liệu theo khả năng đảo ngược

Không phải mọi write đều có thể undo theo cùng một cách.

| Loại thay đổi | Ví dụ | Khả năng phục hồi |
| --- | --- | --- |
| Additive | Thêm cột nullable, thêm field optional | Thường giữ lại được; cần kiểm tra consumer cũ |
| Reversible update | Đổi một field có lưu giá trị cũ/audit | Có thể khôi phục nếu mapping đầy đủ và không có ghi đè tiếp theo |
| Derived/rebuildable | Search index, cache, materialized view | Có thể rebuild từ source of truth nếu dữ liệu nguồn đúng |
| Destructive | Xóa cột/record, overwrite file không version | Khó phục hồi nếu không có backup/audit |
| Non-idempotent side effect | Capture payment, gửi SMS, tạo vận đơn | Thường cần compensation hoặc đối soát |
| External irreversible | Email đã gửi, webhook đối tác đã xử lý | Không thể thu hồi; chỉ có thể thông báo hoặc tạo hành động bù |

### 5.1. Reversible không có nghĩa là đảo ngược tự động

Một field có thể khôi phục nếu lưu giá trị cũ, nhưng việc ghi lại giá trị đó có thể ghi đè thay đổi hợp lệ phát sinh sau đó. Cần biết:

- Có lưu before-image/audit history không?
- Có version hoặc updated_at để phát hiện ghi đồng thời không?
- Record đã được người dùng hoặc hệ thống khác cập nhật tiếp chưa?
- Có downstream đã hành động dựa trên giá trị mới không?
- Việc đảo ngược có vi phạm invariant hiện tại không?

Chỉ thực hiện reverse update khi có điều kiện xác định chính xác record và trạng thái hiện tại được phép đảo.

### 5.2. Compensation khác undo

Undo cố đưa state về trước như thể hành động chưa xảy ra. Compensation tạo một hành động nghiệp vụ mới để bù cho hành động trước:

- Đã capture payment: tạo refund/void phù hợp, không xóa lịch sử capture.
- Đã gửi email xác nhận sai: gửi thông báo đính chính, không thể thu hồi email.
- Đã tạo vận đơn: hủy shipment theo API đối tác nếu còn cho phép.
- Đã ghi điểm thưởng: tạo ledger adjustment có tham chiếu giao dịch gốc.

Với hệ thống tài chính, audit trail phải giữ giao dịch gốc và giao dịch bù. Không sửa lịch sử để làm như chưa từng có giao dịch.

## 6. Kiểm tra tương thích dữ liệu với phiên bản cũ

Trước khi rollback code, cần xác định phiên bản cũ có thể đọc, ghi và xử lý state hiện tại không.

### 6.1. Kiểm tra schema

- Cột cũ còn tồn tại không?
- Kiểu dữ liệu, nullability, default và constraint có thay đổi không?
- Enum/JSON field mới có giá trị mà code cũ không nhận biết không?
- Index/trigger/function đã thay đổi semantics không?
- Migration có chạy trên database global hoặc từng shard?

### 6.2. Kiểm tra semantics

Schema có thể tương thích về cấu trúc nhưng không tương thích về ý nghĩa. Ví dụ, phiên bản mới dùng trạng thái PAID để chỉ payment đã được authorize, còn phiên bản cũ hiểu PAID là đã capture. Code cũ có thể kích hoạt giao hàng quá sớm dù không có lỗi parse.

Phải so sánh:

- Ý nghĩa từng field và enum.
- Quy tắc tính tiền, thuế, quyền, trạng thái và thời hạn.
- Invariant giữa các bảng/record.
- Thứ tự event và state transition.
- Quy tắc retry, idempotency và deduplication.

### 6.3. Kiểm tra dữ liệu do phiên bản mới ghi

Chọn một tập record đại diện và một tập record rủi ro cao:

- Record có field mới hoặc enum mới.
- Record được cập nhật nhiều lần.
- Record đang ở trạng thái trung gian.
- Record có side effect bên ngoài.
- Record thuộc tenant/region đặc thù.
- Record phát sinh từ retry hoặc job backfill.

Thử đọc bằng binary cũ trong môi trường cô lập với bản sao dữ liệu đã được bảo vệ. Không thử bằng cách đưa code cũ vào production và hy vọng lỗi sẽ tự lộ ra.

## 7. Database migration và chiến lược expand-contract

Trong deployment có mixed-version, schema cần giữ tương thích trong khoảng thời gian phiên bản cũ và mới cùng hoạt động.

### 7.1. Expand

- Thêm cột/bảng/index mới theo hướng additive.
- Giữ cột và semantics cũ.
- Không xóa/rename field ngay trong cùng release đầu.
- Kiểm tra lock, replication lag, dung lượng và thời gian migration.

### 7.2. Migrate

- Deploy code mới có thể đọc dữ liệu cũ và mới.
- Backfill theo batch nhỏ, có checkpoint.
- Bảo đảm job idempotent để chạy lại không nhân đôi thay đổi.
- Đối chiếu count, checksum và business invariant.
- Theo dõi lỗi, lock, write amplification và replica lag.

### 7.3. Contract

Chỉ xóa field/schema cũ khi:

- Không còn instance, worker hoặc consumer cần field cũ.
- Các region và client được hỗ trợ đã chuyển.
- Backfill hoàn tất và dữ liệu được đối chiếu.
- Rollback window đã đóng hoặc có phương án tương thích khác.
- Release owner phê duyệt việc bỏ khả năng chạy code cũ.

Ví dụ migration:

~~~sql
-- Expand: thêm field mới, giữ field cũ để phiên bản trước tiếp tục chạy.
ALTER TABLE orders
ADD COLUMN currency_code CHAR(3) NULL;

-- Migrate: chỉ backfill khi đã xác minh nguồn currency của từng record.
UPDATE orders
SET currency_code = 'VND'
WHERE currency_code IS NULL;

-- Contract: chỉ thực hiện trong một release sau khi không còn consumer cũ.
-- ALTER TABLE orders DROP COLUMN legacy_currency;
~~~

Đoạn SQL chỉ minh họa. Không dùng một giá trị mặc định cho toàn bộ record nếu dữ liệu có nhiều loại tiền tệ hoặc nguồn dữ liệu không đáng tin. Backfill lớn nên chia batch và có checkpoint thay vì một transaction dài.

## 8. Đánh giá side effect và hệ thống downstream

Một record trong database có thể kích hoạt nhiều hành động tiếp theo:

\`\`\`text
New application version
       |
       v
Database transaction
       |
       +----> Outbox / Event
       |          |
       |          +----> Notification service
       |          +----> Search index
       |          +----> Analytics / warehouse
       |          +----> Partner webhook
       |
       +----> Payment / shipping API
~~~

Khi điều tra, cần lần theo toàn bộ chuỗi. Xóa record gốc không tự thu hồi email, webhook, payment hoặc index đã cập nhật.

### 8.1. Event đã phát

Kiểm tra:

- Event ID, schema version và producer version.
- Partition/queue/topic và thời điểm publish.
- Consumer group nào đã nhận/commit.
- Retry, redelivery và DLQ.
- Consumer có tạo side effect hay chỉ cập nhật projection?
- Có thể replay hoặc transform event không?

Nếu consumer mới đã cập nhật database downstream, cần đối soát cả nguồn và projection. Không xóa message khỏi broker chỉ để ngăn nó được xử lý lại nếu chưa hiểu offset/ack và trạng thái side effect.

### 8.2. External API

Với payment, email, shipping hoặc đối tác:

- Lấy transaction/reference ID từ hệ thống ngoài.
- Xác định trạng thái thật ở đối tác, không chỉ trạng thái local.
- Kiểm tra thao tác có idempotency key không.
- Xác định API void/cancel/refund/compensate có còn hiệu lực không.
- Đối chiếu các thao tác đang pending hoặc timeout không rõ kết quả.

Timeout không đồng nghĩa đối tác chưa thực hiện. Trước khi retry payment hoặc shipment, phải query/reconcile trạng thái để tránh tạo side effect trùng.

## 9. Kiểm tra cache, session, search index và object storage

### Cache và Redis

- Cache có phải bản sao tái tạo được hay đang chứa state duy nhất?
- Key/schema mới có khiến code cũ deserialize lỗi không?
- Có counter, lease hoặc rate limit state nào không thể xóa tùy tiện?
- TTL có làm dữ liệu cũ còn tồn tại sau khi rollback?
- Có thể invalidate theo namespace/version thay vì flush toàn bộ không?

Không flush Redis toàn cục nếu chưa xác định cache nào có thể rebuild và key nào chứa session, lock hoặc state nghiệp vụ.

### Session

- Phiên bản mới có ghi session schema mà phiên bản cũ không hiểu không?
- Session ID có được rotate hoặc revoke không?
- User đang có request đồng thời cập nhật session không?
- Có thể giữ adapter đọc schema cũ/mới trong rollback window không?

### Search index

- Mapping/index version có thay đổi không?
- Có thể rebuild từ database source of truth không?
- Reindex có chạy đồng thời với write mới không?
- Alias có thể chuyển lại index cũ không?

### Object storage

- Object có bị overwrite hay có versioning?
- Có metadata/manifest mới mà code cũ không hiểu?
- Lifecycle policy có xóa bản cũ chưa?
- Có thể restore object version cụ thể và xác minh checksum không?

## 10. Thu thập bằng chứng trước khi thay đổi dữ liệu

Trước data repair hoặc restore, lưu lại bằng chứng đủ để tái dựng:

- Release ID, image digest, config/flag revision.
- Danh sách writer/consumer và khoảng thời gian hoạt động.
- Query hoặc tập record bị ảnh hưởng cùng tiêu chí chọn.
- Snapshot/backup/PITR bookmark và retention liên quan.
- Database audit log, CDC/change stream và transaction ID.
- Event ID, message offset, queue state và DLQ.
- External transaction/reference ID.
- Before-image và after-image nếu có.
- Checksum/count trước và sau xử lý.
- Người phê duyệt, thời gian và script/tool version.

Lưu bằng chứng ở nơi có quyền truy cập và retention phù hợp. Không đưa token, credential, raw payment data hoặc PII không cần thiết vào incident record.

### 10.1. Tạo danh sách record bị ảnh hưởng

Ưu tiên xác định bằng điều kiện có thể tái lập:

- Release marker/version.
- updated_at trong write window.
- Schema version hoặc field mới.
- Audit actor/service account.
- Event/correlation ID.
- Tenant/shard/partition.

Thời gian updated_at đơn lẻ không đủ nếu có writer khác cập nhật cùng record. Kết hợp audit, version, source và business invariant để tránh sửa nhầm dữ liệu hợp lệ.

### 10.2. Chia mức độ chắc chắn

| Mức bằng chứng | Ví dụ | Hành động |
| --- | --- | --- |
| Đã xác nhận | Có transaction/event ID và invariant sai | Đưa vào danh sách repair/compensation |
| Có khả năng | Record được ghi trong write window bởi version mới nhưng chưa chứng minh sai | Cô lập để kiểm tra, chưa tự động sửa |
| Chưa rõ | Không có writer/version/audit đáng tin | Dừng thao tác phá hủy, bổ sung quan sát và điều tra |

Không biến “được ghi bởi phiên bản mới” thành “chắc chắn sai”. Nhiều write của phiên bản mới có thể hoàn toàn hợp lệ.

## 11. Quyết định: rollback code hay roll-forward?

Dùng các câu hỏi sau theo thứ tự:

1. Phiên bản mới còn nhận traffic hoặc message không? Nếu có, dừng promotion và kiểm soát intake trước.
2. Có data integrity/security violation cần containment ngay không?
3. Phiên bản cũ có đọc và ghi an toàn với schema/state hiện tại không?
4. Side effect đã ra ngoài hệ thống chưa?
5. Có thể sửa dữ liệu một cách chính xác, idempotent và có audit không?
6. Rollback binary có khôi phục chức năng mà không làm hỏng thêm state không?
7. Nếu không, bản roll-forward tối thiểu nào có thể xử lý state hiện tại?

| Tình huống | Hướng quyết định thường phù hợp |
| --- | --- |
| Không có write mới và schema chưa đổi | Code rollback thường đơn giản |
| Có write additive, code cũ đọc được | Có thể rollback code, vẫn phải theo dõi state |
| Có enum/format mới code cũ không hiểu | Adapter hoặc roll-forward; chỉ rollback sau khi transform an toàn |
| Migration phá hủy đã chạy | Ưu tiên forward-fix/restore có kiểm soát; không giả định binary rollback đủ |
| Side effect bên ngoài đã xảy ra | Reconcile/compensate; rollback code không đảo side effect |
| Chỉ một tập record bị sai và xác định được | Data repair theo batch, sau đó đánh giá code rollback |
| Dữ liệu diện rộng hỏng, có PITR/backup | Lập kế hoạch restore và replay ghi hợp lệ |
| Nguyên nhân chưa rõ, telemetry thiếu | Dừng mở rộng, bảo toàn bằng chứng, không chạy repair diện rộng |

### 11.1. Khi nào nên rollback code?

Rollback code phù hợp khi:

- Artifact trước vẫn có thể chạy với schema/state hiện tại.
- Dữ liệu mới ghi không làm thay đổi semantics mà code cũ cần.
- Không có side effect chưa được đối soát.
- Có thể chuyển traffic/worker an toàn.
- Đã kiểm tra capacity và compatibility trong lúc chuyển.

### 11.2. Khi nào nên roll-forward?

Roll-forward thường an toàn hơn khi:

- Schema hoặc state mới không tương thích với binary cũ.
- Một migration phá hủy đã loại bỏ thông tin cần cho code cũ.
- Side effect đã được thực hiện và không thể undo.
- Bản sửa nhỏ có thể đọc cả state cũ và mới rồi chuẩn hóa.
- Rollback sẽ tạo thêm lỗi hoặc làm mất dữ liệu đã hợp lệ.

Roll-forward không có nghĩa tiếp tục phát hành bất chấp sự cố. Trước tiên vẫn dừng promotion, cô lập lỗi và xác định phạm vi. Sau đó triển khai bản sửa có kiểm thử và kế hoạch data repair.

## 12. Quy trình data repair an toàn

Khi đã xác định tập dữ liệu cần sửa:

1. **Contain:** dừng writer gây lỗi hoặc tắt feature/route liên quan.
2. **Identify:** tạo danh sách record bằng query có thể tái lập.
3. **Snapshot:** lưu before-image, count và checksum.
4. **Dry-run:** chạy script ở chế độ chỉ đọc, xuất số record dự kiến thay đổi.
5. **Review:** người sở hữu dữ liệu xác nhận mapping và invariant.
6. **Batch:** sửa theo batch nhỏ, có checkpoint và giới hạn concurrency.
7. **Idempotency:** chạy lại không nhân đôi hoặc làm biến dạng kết quả.
8. **Verify:** đọc lại, đối chiếu count/checksum và business invariant.
9. **Reconcile:** kiểm tra event/downstream/external side effect.
10. **Audit:** ghi actor, script version, batch, thời gian và kết quả.

### 12.1. Ví dụ update có điều kiện

~~~sql
-- Dry-run: xem trước tập record có khả năng cần sửa.
SELECT id, status, version, updated_at
FROM orders
WHERE status = 'READY_FOR_PICKUP'
  AND writer_release = 'orders-api-5.4.0';

-- Repair minh họa: chỉ đổi trạng thái nếu record vẫn ở đúng version
-- và đã được xác minh chưa phát sinh bước nghiệp vụ tiếp theo.
UPDATE orders
SET status = 'PAID',
    version = version + 1
WHERE id = 'order-1001'
  AND status = 'READY_FOR_PICKUP'
  AND version = 7;
~~~

Đây chỉ là minh họa về điều kiện optimistic concurrency. Không thể kết luận READY_FOR_PICKUP phải đổi thành PAID trong hệ thống thật; mapping phải dựa trên state machine nghiệp vụ. Kiểm tra số dòng được cập nhật và xử lý riêng trường hợp version không còn khớp.

### 12.2. Không chạy script sửa dữ liệu diện rộng ngay lần đầu

Hãy thử trên một nhóm nhỏ đại diện, đo thời gian/lock/replication lag và xác minh kết quả. Nếu logic sai, batch nhỏ giới hạn thiệt hại. Mỗi batch nên có checkpoint và báo cáo số record thành công, bỏ qua, conflict và lỗi.

## 13. Restore từ backup hoặc point-in-time recovery

Restore phù hợp khi dữ liệu bị hỏng rộng và có mốc phục hồi rõ. Nhưng restore database về thời điểm trước release có thể xóa các giao dịch hợp lệ phát sinh sau thời điểm đó.

Trước khi restore, xác định:

- RPO cho phép mất bao nhiêu dữ liệu?
- RTO yêu cầu phục hồi trong bao lâu?
- Backup/PITR có bao phủ database, object và metadata cần thiết không?
- Có thể restore sang môi trường/instance mới để kiểm chứng trước không?
- Ghi hợp lệ sau mốc restore sẽ được replay bằng cách nào?
- Có giao dịch external đã xảy ra mà database restore sẽ không xóa được không?
- Có cần chuyển traffic read-only hoặc maintenance trong lúc phục hồi không?

### 13.1. Restore không đảo side effect ngoài database

Ví dụ database được restore về trước thời điểm payment capture, nhưng payment provider vẫn giữ giao dịch đã capture. Khi ứng dụng hoạt động lại, nó có thể tạo thêm một capture mới nếu không đối soát. Phải query trạng thái đối tác, import/reconcile transaction và áp dụng idempotency trước khi cho phép retry.

### 13.2. PITR và replay

Một quy trình thường dùng:

1. Chụp trạng thái hiện tại và lưu bằng chứng.
2. Restore backup/PITR sang một instance riêng ở mốc được chọn.
3. Đối chiếu record bị ảnh hưởng và dữ liệu hợp lệ sau mốc đó.
4. Tạo danh sách transaction cần replay từ audit/CDC/event log.
5. Replay theo thứ tự và idempotency key.
6. Đối chiếu với hệ thống downstream và external provider.
7. Chuyển traffic sang instance phục hồi sau khi xác minh.

Không replay mù toàn bộ event log nếu consumer đã thực hiện side effect. Phải xác định event nào chỉ cập nhật projection và event nào đã tạo hành động không thể lặp.

## 14. Queue, event và tác vụ nền trong quá trình phục hồi

Consumer có thể tiếp tục xử lý message sau khi API đã rollback. Điều này khiến state sai tiếp tục lan rộng. Khi phát hiện lỗi:

- Pause consumer hoặc routing message mới nếu cần.
- Xác định offset/ack đã commit.
- Ghi nhận in-flight message.
- Kiểm tra retry và DLQ.
- Xác định message đã tạo side effect hay chỉ cập nhật projection.
- Giữ nguyên message cần điều tra; không purge queue để làm sạch backlog.
- Chỉ replay sau khi có deduplication/idempotency và kế hoạch thứ tự.

Với Kafka, offset commit không tự rollback khi đổi consumer image. Với RabbitMQ, message đã ack không tự quay lại queue. Với SQS, message đã delete không tự xuất hiện lại. Phải dùng audit/outbox/source of truth để tái tạo công việc nếu cần.

## 15. Ví dụ tình huống: phiên bản mới ghi trạng thái đơn hàng không tương thích

### Bối cảnh

Hệ thống có orders-api v5.3 và v5.4. Phiên bản v5.4 thêm trạng thái READY_FOR_PICKUP. Worker giao hàng v5.3 chỉ hiểu PAID, PACKING và SHIPPED. Trong Canary 10%, API v5.4 đã ghi 240 đơn ở trạng thái mới; một số event đã được phát tới notification service. Sau 20 phút, phát hiện rule chuyển trạng thái mới được áp dụng trước khi kho xác nhận hàng sẵn sàng.

### Nhiệm vụ

1. Xác định những nơi đã nhận state mới.
2. Kiểm tra worker v5.3 có đọc được record READY_FOR_PICKUP không.
3. Xác định notification đã gửi có thể thu hồi không.
4. Chọn rollback code, data repair hay roll-forward.
5. Lập quy trình sửa 240 record mà không đổi đơn đã được xử lý tiếp.
6. Xác định điều kiện mở lại rollout.

### Gợi ý phân tích

Trước tiên dừng promotion và tắt nhánh chuyển trạng thái mới. Kiểm tra database audit để xác nhận 240 record, thời điểm, tenant và version writer; truy vấn event log để xác định notification service đã nhận event nào; kiểm tra worker, queue và downstream shipment.

Không đổi tất cả 240 record một cách mù quáng. Một số đơn có thể đã được kho xác nhận hoặc worker đã thực hiện bước tiếp theo. Phân nhóm theo trạng thái hiện tại, event/side effect và version để xác định record cần repair. Notification đã gửi không thể thu hồi; nếu nội dung sai, cần quy trình thông báo đính chính. Nếu worker cũ không hiểu trạng thái mới, không đưa worker cũ trở lại cho đến khi state được chuyển đổi hoặc adapter bảo đảm tương thích.

Có thể roll-forward một bản sửa để ngăn ghi trạng thái sai, bổ sung mapping/compatibility và repair có kiểm soát. Chỉ rollback API binary nếu đã xác minh code v5.3 đọc/ghi được dữ liệu sau repair và không còn event mới không tương thích. Trước khi mở rollout lại, chạy contract test với worker cũ/mới, đối soát 240 đơn và xác nhận notification/shipment state.

## 16. Ví dụ tình huống: payment timeout và nguy cơ capture trùng

Một release mới gọi payment provider. Request timeout sau khi provider có thể đã capture, nhưng ứng dụng chưa ghi kết quả vào database. Client retry và worker xử lý lại cùng command.

Không thể kết luận payment chưa xảy ra chỉ vì database không có trạng thái CAPTURED. Cần:

1. Dừng retry tự động nếu chưa có idempotency bảo đảm.
2. Lấy payment reference/idempotency key và query provider.
3. Đối chiếu transaction ở provider với order nội bộ.
4. Xác định capture nào thành công, pending hoặc thất bại.
5. Ghi nhận giao dịch hợp lệ và tạo refund/void nếu có capture trùng.
6. Bảo đảm retry sau phục hồi dùng cùng idempotency key theo hợp đồng provider.
7. Chỉ bật lại worker sau khi reconciliation và guardrail được xác nhận.

Đây là trường hợp roll-forward/reconciliation thường phù hợp hơn việc restore database về snapshot cũ, vì snapshot không thể đảo giao dịch ở payment provider.

## 17. Release gate trước và sau khi rollback

### Trước rollback

- [ ] Đã dừng promotion và kiểm soát writer mới.
- [ ] Đã xác định release ID, image/config và write window.
- [ ] Đã lập danh sách nơi ghi: DB, cache, queue, object, search và external API.
- [ ] Đã xác định dữ liệu hợp lệ, dữ liệu sai và dữ liệu chưa rõ.
- [ ] Đã kiểm tra schema/semantics với phiên bản cũ.
- [ ] Đã kiểm tra side effect và downstream consumer.
- [ ] Đã lưu backup/audit/before-image cần thiết.
- [ ] Đã chọn code rollback, data repair, restore hay roll-forward và ghi lý do.

### Trong quá trình phục hồi

- [ ] Có owner và runbook rõ.
- [ ] Repair có dry-run, batch, checkpoint và idempotency.
- [ ] Không xóa event/message chưa đối soát.
- [ ] External side effect được reconcile/compensate.
- [ ] Có kiểm soát concurrency và tránh ghi đè thay đổi hợp lệ.
- [ ] Metric và log gắn release/recovery ID.

### Sau rollback hoặc roll-forward

- [ ] Phiên bản đang chạy đọc/ghi được schema và state hiện tại.
- [ ] Business invariant và số lượng record được đối chiếu.
- [ ] Queue, DLQ, cache, search index và downstream được xác minh.
- [ ] Payment/shipping/notification đã reconcile nếu liên quan.
- [ ] Error rate, latency, business success và data integrity ổn định.
- [ ] Không còn writer lỗi hoặc job cũ tiếp tục chạy.
- [ ] Lưu audit record và bằng chứng phục hồi.

## 18. Những lỗi thường gặp khi đánh giá tác động dữ liệu

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ đổi image sẽ hoàn tác database | Code cũ gặp schema/state mới | Tách code rollback và data recovery |
| Restore toàn DB về trước release | Mất giao dịch hợp lệ sau snapshot | PITR có kế hoạch replay và đối soát |
| Xóa record sai mà không xem downstream | Event/payment/shipment vẫn tồn tại | Reconcile và compensation |
| Chỉ lọc theo updated_at | Sửa nhầm record do writer khác cập nhật | Kết hợp release marker, audit, version và correlation ID |
| Backfill một giá trị mặc định cho mọi record | Làm sai dữ liệu đa tenant/region/currency | Xác minh mapping và chia batch |
| Rollback consumer mà bỏ qua message mới | Consumer cũ không hiểu payload/state | Compatibility test hoặc roll-forward |
| Replay queue toàn bộ | Side effect bị lặp | Idempotency, offset/ack audit và replay có chọn lọc |
| Flush Redis toàn cục | Mất session/lock/counter | Phân loại key, namespace và source of truth |
| Tự động reverse mọi write mới | Đảo cả giao dịch hợp lệ | Xác định record thực sự sai và trạng thái hiện tại |
| Không lưu before-image | Không thể phục hồi hoặc chứng minh thay đổi | Snapshot/audit trước khi repair |

## Ghi nhớ

Phiên bản mới có thể đã ghi dữ liệu và tạo side effect ở nhiều hệ thống trước khi phát hiện lỗi. Đổi binary không đảo database, queue, cache, object hoặc giao dịch bên ngoài. Trước khi rollback, hãy xác định writer, write window, record bị ảnh hưởng, schema/semantics và downstream đã nhận dữ liệu.

Chỉ rollback code khi phiên bản cũ tương thích với state hiện tại. Nếu dữ liệu đã thay đổi không thể đảo an toàn, ưu tiên tắt chức năng, roll-forward, repair hoặc compensation có kiểm soát. Restore từ backup/PITR phải tính đến giao dịch hợp lệ sau mốc phục hồi và side effect ngoài database. Mọi thao tác repair cần dry-run, batch, idempotency, kiểm chứng invariant và audit. Quyết định phục hồi chỉ hoàn tất khi ứng dụng, dữ liệu và nghiệp vụ đều được xác minh.
