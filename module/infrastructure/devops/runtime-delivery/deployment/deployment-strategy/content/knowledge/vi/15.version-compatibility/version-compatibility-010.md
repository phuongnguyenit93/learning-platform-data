# Nhận diện thay đổi không thể quay lui chỉ bằng đổi artifact

Rollback ứng dụng thường được hiểu là đưa image, package hoặc binary về phiên bản trước. Cách này chỉ khôi phục được phần mã chạy. Nếu release mới đã thay đổi schema, chuyển đổi dữ liệu theo cách mất thông tin, phát message, thu tiền, gửi thông báo hoặc xóa tài nguyên dùng chung, việc đổi artifact về bản cũ không tự hoàn tác những tác động đó.

Bài học này thuộc chương **Tương thích phiên bản** của `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, module so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro. Nội dung giúp người học nhận diện thay đổi không thể đảo ngược bằng thao tác đổi phiên bản ứng dụng, đánh giá khả năng tương thích của trạng thái sau release, chọn giữa rollback mã, roll-forward, migration bù trừ hoặc phục hồi dữ liệu, và chuẩn bị runbook trước khi phát hành trên Kubernetes hoặc cloud.

## 1. Artifact rollback và state rollback là hai việc khác nhau

**Artifact** là đơn vị phần mềm được triển khai, ví dụ container image, package hoặc binary. **State** là trạng thái mà hệ thống đã tạo hoặc thay đổi trong quá trình chạy: dữ liệu database, file/object, message, cache, session, khóa, cấu hình hạ tầng và trạng thái ở hệ thống bên ngoài.

Khi rollback artifact, orchestrator có thể chạy lại image cũ. Nhưng state có thể đã tiến về phía trước và không còn phù hợp với mã cũ.

```text
Trước release
  Artifact v1  +  Schema/Data S1
       |
       v
Triển khai v2 và chạy migration / giao dịch mới
       |
       v
  Artifact v2  +  Schema/Data S2 + Side effects
       |
       v
Rollback image về v1
       |
       v
  Artifact v1  +  Schema/Data S2 + Side effects đã phát sinh
       |
       v
  v1 có thể không đọc được S2 hoặc không thể đảo ngược side effects
```

Ví dụ, `checkout-api:v2` đổi cột `amount` từ đơn vị đồng sang đơn vị xu và ghi dữ liệu theo format mới. Nếu chỉ rollback về `v1`, mã cũ có thể đọc sai số tiền dù image đã quay về đúng digest. Tương tự, nếu `v2` đã gửi yêu cầu charge tiền tới payment provider, chạy lại `v1` không tự hủy giao dịch đó.

Vì vậy, mỗi release cần đánh giá ít nhất hai câu hỏi riêng:

1. Có thể đưa mã chạy về artifact trước không?
2. Sau khi mã cũ chạy lại, dữ liệu và các hệ thống liên quan có còn ở trạng thái mà mã cũ hiểu và xử lý an toàn không?

Nếu câu trả lời thứ hai là không, rollback artifact đơn thuần chưa phải là phương án phục hồi hoàn chỉnh.

## 2. Các nhóm thay đổi có thể không đảo ngược bằng artifact rollback

| Nhóm thay đổi | Ví dụ | Vì sao đổi image không đủ? | Hướng xử lý cần xem xét |
| --- | --- | --- | --- |
| Schema database phá hủy | Drop/rename cột, thu hẹp kiểu, xóa bảng | Mã cũ tham chiếu cấu trúc không còn tồn tại | Expand–migrate–contract, giữ cấu trúc cũ, restore hoặc roll-forward |
| Chuyển đổi dữ liệu mất thông tin | Làm tròn số, gộp bản ghi, chuẩn hóa mất giá trị gốc | Thông tin ban đầu không thể suy ra từ dữ liệu mới | Lưu dữ liệu gốc, mapping/reversal log, backup hoặc migration bù |
| Side effect bên ngoài | Charge tiền, gửi email, tạo vận đơn, webhook | Hệ thống ngoài đã thực hiện hành động | Idempotency, tra soát và compensating action |
| Message/event đã phát | Event mới được consumer xử lý, job đã chạy | Queue và consumer state đã tiến lên; tác động có thể đã xảy ra | Version hóa event, replay có kiểm soát, compensation hoặc roll-forward |
| Thay đổi key/credential | Thu hồi key cũ, đổi format token, rotate certificate | Artifact cũ có thể không xác thực/giải mã được dữ liệu hiện tại | Giai đoạn overlap, giữ key cũ để đọc, quy trình re-encrypt/rotation |
| File/object/storage | Xóa object, đổi format file, thay encryption metadata | Artifact cũ không thể khôi phục nội dung đã xóa hoặc đọc format mới | Versioning, snapshot, immutable backup và migration có thể đảo |
| Hạ tầng dùng chung | Xóa volume, thay DNS, firewall hoặc IAM policy | Trạng thái cloud/cluster đã đổi ngoài image | IaC rollback, snapshot/restore và kế hoạch hội tụ |
| Trạng thái nghiệp vụ dài hạn | Đơn đã xác nhận, refund, workflow đã chuyển bước | Quy trình nghiệp vụ đã tiến tới trạng thái mới | Saga/compensation, xử lý thủ công hoặc roll-forward |

Một thay đổi có thể thuộc nhiều nhóm. Ví dụ migration đổi schema rồi phát event thông báo cho hệ thống kế toán; phục hồi database không tự rút lại event đã được consumer xử lý.

## 3. Thay đổi schema database phá hủy

Schema migration là nguyên nhân phổ biến khiến rollback mã trở nên nguy hiểm. Một số thao tác DDL có thể xóa cấu trúc hoặc làm mất khả năng đọc dữ liệu theo format cũ.

Các ví dụ rủi ro cao:

- `DROP COLUMN` hoặc `DROP TABLE` khi ứng dụng cũ còn sử dụng.
- Đổi tên cột trực tiếp thay vì thêm cột mới và chuyển dần consumer.
- Thu hẹp kiểu dữ liệu hoặc precision khiến giá trị hiện tại không còn biểu diễn được.
- Đổi nullable thành `NOT NULL` khi dữ liệu cũ còn null hoặc ứng dụng cũ chưa gửi field.
- Đổi enum/check constraint làm từ chối giá trị mà phiên bản cũ vẫn ghi.
- Xóa index, partition hoặc constraint mà query/transaction hiện tại phụ thuộc.
- Thay đổi khóa chính hoặc quan hệ khiến mapping cũ không còn.

Ví dụ migration phá hủy:

```sql
-- Rủi ro: phiên bản ứng dụng cũ còn đọc shipping_address
ALTER TABLE orders
  DROP COLUMN shipping_address;

-- Rủi ro: dữ liệu có thể vượt precision mới hoặc bị làm tròn
ALTER TABLE orders
  ALTER COLUMN total_amount TYPE INTEGER;
```

Các lệnh chỉ mang tính minh họa; hành vi cụ thể phụ thuộc database engine và kiểu dữ liệu. Một số DDL có thể khóa bảng hoặc rewrite dữ liệu; cần kiểm tra tài liệu của hệ quản trị, kích thước bảng, transaction semantics và khả năng online migration.

### Dùng expand–migrate–contract

Thay vì đổi cấu trúc một lần, chia thành ba giai đoạn để các phiên bản cũ và mới cùng hoạt động trong cửa sổ chuyển tiếp.

**Expand:** thêm cấu trúc mới theo cách tương thích. Ví dụ thêm `delivery_address` nhưng giữ `shipping_address`; deploy ứng dụng có thể đọc cả hai hoặc ghi theo quy tắc được xác định.

```sql
ALTER TABLE orders
  ADD COLUMN delivery_address TEXT;
```

**Migrate:** backfill dữ liệu, chuyển ứng dụng và consumer sang cấu trúc mới. Có thể ghi song song tạm thời, nhưng cần một nguồn dữ liệu chuẩn, quy tắc xử lý khi hai giá trị lệch nhau và cơ chế đo tiến độ. Kiểm tra dữ liệu theo batch và tránh khóa bảng kéo dài.

**Contract:** chỉ xóa cấu trúc cũ sau khi mọi phiên bản ứng dụng, worker, báo cáo, job, integration và quy trình hỗ trợ đã ngừng sử dụng. Contract nên là một thay đổi release riêng sau cửa sổ rollback phù hợp.

```text
Release A: EXPAND
  thêm cột mới, giữ cột cũ
       |
       v
Release B: MIGRATE
  backfill + đọc/ghi tương thích + chuyển consumer
       |
       v
Quan sát và xác nhận không còn dùng cấu trúc cũ
       |
       v
Release C: CONTRACT
  xóa cột cũ sau khi hết rollback window
```

Điểm cốt lõi: trong thời gian có thể cần rollback mã, schema phải còn đủ để phiên bản cũ hoạt động hoặc phải có phương án phục hồi state đã được diễn tập. Không chạy contract migration cùng thời điểm với lần promote đầu tiên nếu chưa chứng minh mọi consumer đã chuyển.

## 4. Chuyển đổi dữ liệu mất thông tin

Một migration có thể giữ nguyên số lượng bản ghi nhưng vẫn làm mất thông tin. Các ví dụ gồm:

- Làm tròn số tiền từ độ chính xác cao xuống thấp.
- Gộp nhiều bản ghi thành một và xóa quan hệ nguồn.
- Chuẩn hóa địa chỉ hoặc tên theo quy tắc làm mất chuỗi gốc.
- Chuyển timezone mà không lưu offset hoặc timezone nguồn.
- Mã hóa lại dữ liệu rồi hủy key cũ trước khi xác minh.
- Chuyển trạng thái nghiệp vụ theo mapping không một-một.
- Ghi đè dữ liệu cũ bằng kết quả tính toán mới mà không lưu giá trị trước.

Ví dụ, nhiều giá trị `12.345`, `12.346` và `12.349` có thể cùng trở thành `12.35` sau khi làm tròn hai chữ số. Từ `12.35` không thể biết giá trị ban đầu là trường hợp nào. Nếu rollback cần khôi phục chính xác, phải giữ dữ liệu gốc hoặc lịch sử thay đổi trước khi chuyển đổi.

Trước migration dữ liệu, xác định:

1. Trường nào sẽ bị thay đổi hoặc loại bỏ?
2. Phép chuyển đổi có một-một hay nhiều giá trị nguồn có thể thành cùng một giá trị đích?
3. Có lưu raw value, source snapshot hoặc mapping ngược không?
4. Có thể chạy lại migration an toàn và idempotent không?
5. Nếu migration dừng giữa chừng, có thể tiếp tục từ checkpoint không?
6. Làm sao đối soát số lượng, tổng giá trị và các invariant nghiệp vụ?

Một migration “có script down” không đồng nghĩa đảo ngược được. Script down chỉ an toàn nếu thông tin cần khôi phục vẫn còn và không có ghi mới làm thay đổi quan hệ giữa dữ liệu nguồn/đích.

## 5. Side effect bên ngoài không tự biến mất khi rollback

Ứng dụng có thể gọi hệ thống bên ngoài để thực hiện hành động mà không thể hoàn tác bằng cách chạy image cũ:

- Payment provider đã charge hoặc hoàn tiền.
- Email/SMS/push notification đã gửi.
- Đơn vị vận chuyển đã tạo shipment hoặc in nhãn.
- Webhook đã gửi tới đối tác và đối tác đã xử lý.
- Hệ thống kế toán đã ghi nhận giao dịch.
- User đã nhận quyền, coupon hoặc ưu đãi.
- Dịch vụ bên ngoài đã tạo tài nguyên hoặc thực hiện workflow.

Các hành động này cần được xử lý như giao dịch phân tán. Một số có thể được bù bằng hành động ngược, ví dụ refund cho một charge; nhưng compensation không xóa được thực tế rằng charge đã xảy ra, có thể phát sinh phí hoặc thông báo. Email đã gửi không thể “thu hồi” khỏi hộp thư người nhận.

### Thiết kế để giảm rủi ro

- **Idempotency key:** cùng một thao tác retry không tạo giao dịch trùng. Khóa phải ổn định theo nghiệp vụ và được provider hỗ trợ.
- **Transactional outbox:** ghi trạng thái nghiệp vụ và event cần phát trong cùng transaction; publisher gửi event theo cơ chế retry có kiểm soát.
- **Inbox/deduplication:** consumer lưu dấu event đã xử lý để tránh áp dụng side effect nhiều lần.
- **Saga/compensation:** định nghĩa hành động bù cho từng bước và các trường hợp không thể bù hoàn toàn.
- **Feature flag/kill switch:** ngừng tạo side effect mới khi phát hiện lỗi; không coi đây là cách xóa side effect đã xảy ra.
- **Reconciliation:** đối chiếu hệ thống nội bộ với payment, shipping, accounting hoặc đối tác sau sự cố.

Không tự động gửi refund hoặc hủy đơn chỉ vì release rollback. Compensation phải dựa trên trạng thái thực tế, quy tắc nghiệp vụ và xác nhận cần thiết; thực hiện sai có thể tạo thêm một side effect nghiêm trọng.

## 6. Message, event và tác vụ nền đã được xử lý

Rollback service producer không thu hồi message đã publish. Rollback consumer cũng không hoàn tác công việc mà consumer phiên bản mới đã thực hiện.

Ví dụ:

1. `orders-service:v2` phát event `OrderConfirmedV2`.
2. Consumer mới nhận event, cập nhật kho và gửi thông báo.
3. Release bị rollback về `orders-service:v1`.
4. Event đã xử lý và các tác động kho/thông báo vẫn tồn tại.

Các điểm cần thiết kế:

- Version hóa event schema và giữ consumer tương thích với event cũ/mới.
- Dùng schema registry hoặc contract validation khi phù hợp.
- Dùng idempotency/deduplication cho consumer.
- Xác định retry, dead-letter queue, replay và thứ tự event.
- Có thể pause consumer hoặc route event vào quarantine khi phát hiện payload lỗi.
- Lưu correlation ID, event ID, producer release và consumer release để điều tra.
- Với job dài, hỗ trợ checkpoint, retry an toàn hoặc compensation.

Không xóa message khỏi queue như một cách rollback nếu chưa đánh giá mất dữ liệu nghiệp vụ. Replay event có thể lặp side effect; phải xác định consumer có idempotent không và có thể replay vào môi trường cô lập để kiểm tra không.

## 7. Thay đổi khóa, chứng thư và định dạng mã hóa

Key rotation và credential change có thể làm artifact cũ không thể đọc dữ liệu hoặc xác thực với dependency.

Ví dụ rủi ro:

- Mã hóa dữ liệu bằng key mới rồi xóa key cũ trước khi toàn bộ dữ liệu được re-encrypt.
- Thu hồi signing key khiến token còn hạn do phiên bản cũ phát hành không còn xác minh được.
- Thay certificate hoặc CA bundle nhưng một số client cũ chưa trust chain mới.
- Đổi password/credential của database và restart chỉ một phần replica, tạo trạng thái kết nối không đồng nhất.
- Thay format token/session mà phiên bản cũ không parse được.

Quy trình an toàn thường dùng giai đoạn overlap:

1. Phát hành consumer có thể đọc/xác minh cả key hoặc format cũ và mới.
2. Bổ sung key mới vào key ring/trust store trong khi vẫn giữ key cũ.
3. Chuyển dần writer/signing sang key mới.
4. Re-encrypt hoặc chờ token cũ hết hạn theo kế hoạch.
5. Đo xem còn dữ liệu/token nào cần key cũ không.
6. Chỉ thu hồi key cũ khi đã xác minh không còn consumer phụ thuộc và có phương án khôi phục.

Không ghi secret hoặc private key vào manifest, log hay release report. Giữ backup key theo quy trình quản lý khóa chuyên biệt; backup ứng dụng/database không thay thế khả năng khôi phục key mã hóa.

## 8. File, object storage và hạ tầng stateful

Thay đổi ngoài container image cũng có thể không đảo ngược được:

- Xóa object hoặc bucket mà không bật versioning/retention.
- Ghi đè file bằng format mới mà không giữ bản gốc.
- Xóa PersistentVolumeClaim hoặc volume chứa dữ liệu.
- Thay encryption metadata hoặc lifecycle policy làm object không còn truy cập được.
- Đổi DNS, firewall, IAM hoặc routing khiến client cũ không còn kết nối.
- Xóa resource cloud được service khác dùng chung.

Trước khi apply IaC hoặc cleanup tài nguyên, xác định owner, dependency, data retention và thao tác destroy. Với storage, kiểm tra snapshot, object versioning, backup consistency và khả năng restore vào vị trí độc lập. Với Kubernetes, cần hiểu reclaim policy của StorageClass/PV; xóa PVC có thể dẫn tới xóa volume thật tùy cấu hình.

Không coi `kubectl rollout undo` là phương án phục hồi cho PVC, database, ConfigMap dùng chung, secret rotation hay cloud resource đã bị xóa. Những thành phần đó có vòng đời và quy trình phục hồi riêng.

## 9. Phân loại khả năng đảo ngược trước khi phát hành

Trước release, lập danh sách thay đổi và xếp chúng theo mức độ có thể phục hồi.

| Phân loại | Đặc điểm | Ví dụ | Kế hoạch cần có |
| --- | --- | --- | --- |
| **Reversible** | Có thể quay lại trạng thái trước bằng thao tác xác định, không mất thông tin | Đổi route về backend cũ khi dữ liệu vẫn tương thích | Lệnh rollback, kiểm tra hội tụ và metric xác nhận |
| **Conditionally reversible** | Có thể đảo nếu điều kiện/backup/mapping còn nguyên | Đổi schema nhưng vẫn giữ cột cũ; chuyển đổi có bảng mapping | Điều kiện đảo, thời hạn, người phê duyệt và kiểm thử |
| **Compensatable** | Không thể xóa sự kiện đã xảy ra nhưng có thể tạo hành động bù | Refund, hủy shipment, phát event điều chỉnh | Quy tắc compensation, idempotency và đối soát |
| **Irreversible** | Không thể khôi phục chính xác thông tin hoặc tác động ban đầu | Gửi email, mất key duy nhất, xóa dữ liệu không backup | Chấp nhận rủi ro, giảm phạm vi, trì hoãn hoặc thiết kế lại |

Không nên gắn nhãn “reversible” chỉ vì đã viết một migration down hoặc có backup. Cần kiểm tra backup có đầy đủ, nhất quán, truy cập được và restore trong RTO; migration down có khôi phục được dữ liệu đã phát sinh sau đó không; compensation có được đối tác hỗ trợ không.

### Câu hỏi quyết định

Trước khi cho phép release, trả lời:

1. Phiên bản cũ có thể chạy với schema và data sau migration không?
2. Dữ liệu nào bị xóa, gộp, làm tròn hoặc mã hóa lại?
3. Có side effect nào đã gửi ra ngoài hoặc message nào đã được xử lý không?
4. Nếu cần quay lại, phải đảo route, schema, dữ liệu, key hay cả hệ thống ngoài?
5. Có thể compensation hay chỉ roll-forward?
6. Backup/restore có đạt RPO và RTO, và lần restore gần nhất đã được kiểm thử chưa?
7. Ai có quyền quyết định rollback, restore hoặc compensation?

Nếu không có câu trả lời và bằng chứng cho các mục liên quan, release chưa có phương án phục hồi đủ rõ.

## 10. Chọn rollback, roll-forward, compensation hay restore

Không phải mọi sự cố đều nên rollback dữ liệu. Chọn phương án dựa trên loại thay đổi, dữ liệu đã phát sinh và khả năng tương thích.

| Phương án | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| **Artifact rollback** | Mã mới lỗi và state vẫn tương thích với bản cũ | Không đảo migration, message hoặc side effect |
| **Route rollback** | Candidate lỗi nhưng backend cũ còn chạy và state tương thích | Kết nối cũ có thể còn mở; dữ liệu đã ghi vẫn còn |
| **Roll-forward fix** | State đã tiến lên và bản cũ không thể đọc an toàn | Cần phát hành bản sửa tương thích; không thể luôn khôi phục ngay |
| **Reverse migration** | Chuyển đổi có thể đảo chính xác, không mất dữ liệu nguồn | Có thể khóa bảng hoặc không an toàn khi đã có ghi mới |
| **Compensating transaction** | Side effect có hành động nghiệp vụ bù được | Không xóa sự kiện lịch sử; có thể cần phí hoặc phê duyệt |
| **Point-in-time restore** | Dữ liệu bị hỏng và cần khôi phục về mốc trước | Có thể mất các ghi hợp lệ sau mốc; cần reconcile và chuyển traffic có kiểm soát |
| **Backup restore** | Hỏng dữ liệu diện rộng hoặc cần khôi phục tài nguyên | RTO có thể dài; backup có thể không bao gồm mọi dependency/secret |

### Ví dụ chọn phương án

- Release chỉ thay đổi thuật toán hiển thị, không ghi dữ liệu mới: artifact rollback thường đủ.
- Release thêm cột mới nhưng vẫn giữ cột cũ và cả hai phiên bản tương thích: rollback mã có thể an toàn.
- Release đã xóa cột cũ và ghi dữ liệu mới vào cột mới: có thể cần roll-forward hoặc restore/migrate dữ liệu; đổi image là chưa đủ.
- Release gửi email trùng: không thể thu hồi email; cần ngăn gửi tiếp và xử lý nghiệp vụ phát sinh nếu cần.
- Release charge tiền sai: dừng side effect mới, tra soát provider, thực hiện refund/adjustment theo quy trình nghiệp vụ; không chỉ rollback image.

## 11. Backup, point-in-time recovery và kiểm chứng restore

Backup chỉ là một phương án phục hồi khi có thể khôi phục đúng dữ liệu và phụ thuộc trong thời gian chấp nhận được. Một backup chưa từng restore thử không chứng minh hệ thống có thể phục hồi.

Trước release có migration rủi ro, xác định:

- Backup/snapshot có bao phủ database, object, cấu hình và metadata cần thiết không?
- Backup có nhất quán với transaction và các hệ thống liên quan không?
- Có point-in-time recovery (PITR) tới mốc trước migration không?
- Thời gian restore và kiểm tra có đáp ứng RTO không?
- Mức dữ liệu mất có đáp ứng RPO không?
- Key, certificate, secret và quyền truy cập để giải mã/khôi phục có sẵn không?
- Có môi trường cô lập để restore và đối soát trước khi chuyển traffic không?
- Ai quyết định mốc khôi phục và xử lý các giao dịch hợp lệ phát sinh sau mốc đó?

### PITR không phải nút undo không mất dữ liệu

Nếu restore database về 10:00 để loại bỏ migration lỗi xảy ra lúc 10:15, các giao dịch hợp lệ từ 10:00 tới 10:15 có thể không còn trong bản restore. Cần trích xuất/replay hoặc đối soát các giao dịch đó từ log/event/nguồn khác trước khi đưa database phục hồi vào phục vụ.

Restore thường nên diễn ra trong môi trường riêng: khôi phục tới mốc chọn, kiểm tra consistency, đối chiếu giao dịch, xác nhận ứng dụng tương thích rồi mới chuyển traffic. Tránh restore đè production theo phản xạ khi chưa biết dữ liệu hợp lệ nào sẽ bị mất.

## 12. Kubernetes rollback không hoàn tác database hoặc hệ thống ngoài

Kubernetes Deployment lưu revision của Pod template. Lệnh `kubectl rollout undo` có thể đưa Pod template về revision trước nếu lịch sử rollout còn được giữ. Nó không tự hoàn tác migration, message, payment, file hoặc cloud resource do ứng dụng đã tạo.

Ví dụ:

```bash
# Xem lịch sử rollout của Deployment
kubectl rollout history deployment/checkout-api -n checkout

# Đưa Pod template về revision trước
kubectl rollout undo deployment/checkout-api -n checkout

# Theo dõi quá trình rollout
kubectl rollout status deployment/checkout-api -n checkout
```

Các lệnh trên chỉ minh họa rollback workload. Trước khi chạy trong production, xác nhận revision đích, image digest, cấu hình, readiness và khả năng tương thích với state hiện tại. Nếu dùng GitOps, thay đổi trực tiếp có thể bị reconciler ghi đè; cần cập nhật nguồn desired state theo quy trình.

Một rollback đầy đủ có thể cần nhiều thao tác được điều phối:

1. Dừng mở rộng traffic và ngăn tạo thêm side effect.
2. Đổi route về backend ổn định nếu backend đó tương thích.
3. Rollback image/config nếu dữ liệu cho phép.
4. Dừng hoặc quarantine worker/consumer đang xử lý message lỗi.
5. Đối soát dữ liệu và hệ thống ngoài.
6. Chạy migration bù hoặc roll-forward nếu state không tương thích với bản cũ.
7. Chỉ restore database khi có quyết định về RPO/RTO và kế hoạch reconcile giao dịch.
8. Xác minh SLO, dữ liệu và workflow sau phục hồi.

## 13. Thiết kế migration để dễ phục hồi

Migration tốt cần có thể chạy an toàn trong cửa sổ rollout và không phụ thuộc vào việc tất cả service cùng nâng cấp trong một thời điểm.

Các thực hành hữu ích:

- Tách migration schema khỏi migration dữ liệu lớn.
- Ưu tiên DDL additive và online migration khi hệ quản trị hỗ trợ.
- Backfill theo batch, có checkpoint, giới hạn tải và có thể resume.
- Làm migration idempotent hoặc ghi rõ cách xác định batch đã hoàn tất.
- Giữ dữ liệu nguồn khi phép chuyển đổi có thể mất thông tin.
- Ghi mapping/version cho dữ liệu đã chuyển.
- Đo tiến độ và sai lệch; không chỉ kiểm tra exit code của script.
- Chỉ chạy contract migration sau khi không còn consumer cũ và hết cửa sổ rollback.
- Kiểm thử trên bản sao dữ liệu gần production về kích thước và phân bố.

### Dual write cần thận trọng

Ghi đồng thời vào cột/bảng cũ và mới có thể hỗ trợ chuyển đổi, nhưng tạo nguy cơ hai giá trị lệch nhau nếu một lần ghi thất bại giữa chừng. Nếu dùng dual write:

- Xác định nguồn dữ liệu chuẩn.
- Ghi trong cùng transaction nếu cùng database và có thể đảm bảo atomicity.
- Nếu qua hai hệ thống, dùng outbox/saga hoặc reconciliation thay vì giả định hai ghi luôn thành công cùng lúc.
- Có metric phát hiện mismatch và quy trình sửa.
- Xác định thời điểm ngừng ghi cũ và điều kiện xóa cấu trúc cũ.

## 14. Chuẩn bị rollback plan trước khi deploy

Rollback plan phải được viết trước khi release bắt đầu, đặc biệt nếu release có migration, side effect hoặc thay đổi hạ tầng. Một kế hoạch tối thiểu nên ghi:

| Nội dung | Cần ghi rõ |
| --- | --- |
| Release identity | Image digest, commit, chart/manifest và config version |
| Thay đổi state | Schema, data, event, file, key, cloud resource và side effect |
| Tương thích | Artifact cũ có đọc/ghi state mới không; consumer nào còn cũ? |
| Trigger | Metric hoặc điều kiện nghiệp vụ khiến phải dừng/rollback |
| Phương án | Artifact rollback, route rollback, roll-forward, compensation hay restore |
| Thứ tự thao tác | Ai dừng traffic, ai dừng worker, ai xử lý DB và dependency |
| Backup/recovery | Mốc backup, PITR, key, RPO/RTO và lần restore thử gần nhất |
| Verification | Smoke test, data reconciliation, SLO và traffic confirmation |
| Ownership | Incident commander, database owner, service owner và người phê duyệt |
| Giới hạn | Dữ liệu/side effect không thể đảo và quyết định nghiệp vụ cần thiết |

Đừng ghi “rollback: deploy image cũ” nếu release có thay đổi database hoặc side effect. Hãy ghi cụ thể trạng thái nào sẽ còn lại sau thao tác đó và ai chịu trách nhiệm xử lý.

## 15. Quy trình quyết định khi phát hiện release lỗi

Một trình tự xử lý có thể áp dụng:

1. **Contain:** dừng promote, giảm/đưa traffic khỏi candidate và ngăn side effect mới.
2. **Classify:** xác định lỗi chỉ ở artifact hay đã ảnh hưởng schema, dữ liệu, event, key hoặc hệ thống ngoài.
3. **Preserve evidence:** lưu release ID, log, trace, event ID, thời gian và trạng thái trước khi cleanup.
4. **Check compatibility:** xác nhận artifact cũ có thể chạy với state hiện tại không.
5. **Choose recovery:** rollback mã, roll-forward, compensation hoặc restore theo runbook.
6. **Execute in order:** điều phối route, workload, worker, data và dependency theo thứ tự đã định.
7. **Reconcile:** kiểm tra giao dịch, event, file và side effect bên ngoài.
8. **Verify:** chạy smoke test và xác nhận SLO/data correctness trước khi mở traffic lại.
9. **Record:** ghi lại tác động không thể đảo, dữ liệu đã phục hồi và công việc theo dõi còn lại.

Với sự cố gây thiệt hại nghiệp vụ hoặc mất dữ liệu, ưu tiên ngăn tác động tiếp diễn và bảo toàn bằng chứng. Không chạy migration down hoặc restore tùy tiện khi chưa xác định dữ liệu hợp lệ nào sẽ bị ảnh hưởng.

## 16. Thực hành: phát hành thay đổi tính phí đơn hàng có rủi ro dữ liệu

**Bối cảnh:** `checkout-api:v1` lưu `total_amount` theo đơn vị đồng và `shipping_address` dạng text. `v2` muốn chuyển sang mô hình `amount_minor_units`, bổ sung `delivery_address` có cấu trúc và phát event `OrderPricedV2`. Hệ thống có mobile client cũ, worker xử lý đơn, database dùng chung và payment provider bên ngoài.

### Phần A — Phân loại thay đổi

1. Liệt kê schema, dữ liệu, event, payment call, notification, cache và client bị ảnh hưởng.
2. Đánh dấu thay đổi nào reversible, conditionally reversible, compensatable hoặc irreversible.
3. Xác định `v1` có thể đọc dữ liệu do `v2` ghi hay không.
4. Xác định event consumer cũ có hiểu `OrderPricedV2` không.
5. Xác định side effect nào cần idempotency hoặc compensation.

### Phần B — Thiết kế migration tương thích

1. Expand schema bằng cách thêm `amount_minor_units` và `delivery_address`, giữ field cũ.
2. Phát hành code có thể đọc cả format cũ/mới, giữ flag OFF cho hành vi mới.
3. Backfill theo batch và lưu mapping/giá trị nguồn cần thiết.
4. Kiểm tra dual write, mismatch, precision và tổng giá trị theo currency.
5. Nâng consumer để hiểu event mới trước khi producer phát rộng.

### Phần C — Chuẩn bị recovery

1. Xác định trigger dừng: sai tổng tiền, lỗi payment, event mismatch hoặc SLO vi phạm.
2. Ghi rõ cách dừng tạo payment/event mới.
3. Kiểm tra idempotency key và quy trình tra soát/refund.
4. Xác minh backup/PITR, key và khả năng restore vào môi trường riêng.
5. Diễn tập artifact rollback khi schema còn tương thích và diễn tập roll-forward khi không còn tương thích.

### Phần D — Mô phỏng sự cố

Trong môi trường thực hành, tạo lỗi có kiểm soát: `v2` tính sai đơn vị tiền và đã ghi một số đơn thử nghiệm, đồng thời phát event vào queue thử nghiệm. Dừng traffic tới nhánh lỗi, xác định dữ liệu nào đã ghi, event nào đã xử lý và payment nào đã gọi sandbox. Quyết định có thể rollback artifact hay cần migration bù/roll-forward. Đối soát đơn, tổng tiền và event sau khi phục hồi.

### Phiếu ghi kết quả

| Hạng mục | Bằng chứng cần lưu |
| --- | --- |
| Artifact | Image digest trước/sau và revision được rollback |
| Schema | DDL, thứ tự expand/migrate/contract và consumer phụ thuộc |
| Data migration | Batch/checkpoint, raw value/mapping và kết quả đối soát |
| Side effects | Payment/event/email/webhook/job đã phát sinh và trạng thái thực tế |
| Compatibility | Khả năng `v1` đọc state mới; điều kiện không thể rollback |
| Recovery choice | Artifact rollback, roll-forward, compensation hoặc restore; lý do |
| Backup | Mốc backup/PITR, RPO/RTO và kết quả restore test |
| Verification | Smoke test, tổng giao dịch, queue lag, lỗi và SLO |
| Remaining risk | Dữ liệu/tác động không thể đảo, người chịu trách nhiệm và follow-up |

## 17. Tiêu chí hoàn thành bài thực hành

Người học hoàn thành bài khi có thể:

1. Phân biệt artifact rollback với state rollback.
2. Nhận diện schema/data migration, side effect, event, key và hạ tầng có thể không đảo ngược.
3. Phân loại thay đổi reversible, conditionally reversible, compensatable và irreversible.
4. Áp dụng expand–migrate–contract và xác định thời điểm an toàn để contract.
5. Giải thích vì sao migration down hoặc `kubectl rollout undo` không bảo đảm phục hồi dữ liệu.
6. Chọn giữa rollback, roll-forward, compensation và PITR/backup restore.
7. Thiết kế idempotency, outbox, deduplication và reconciliation cho side effect/event.
8. Chuẩn bị rollback plan với trigger, thứ tự thao tác, RPO/RTO và người chịu trách nhiệm.
9. Diễn tập sự cố, đối soát dữ liệu và xác minh hệ thống sau phục hồi.

Một release chỉ có phương án rollback đáng tin cậy khi nhóm biết chính xác mã, dữ liệu và tác động bên ngoài nào đã thay đổi. Đổi artifact là một thao tác trong quy trình phục hồi; lựa chọn đúng còn phụ thuộc vào khả năng tương thích của state, dữ liệu có thể khôi phục hay không và các hành động nghiệp vụ nào cần được bù trừ hoặc tiếp tục tiến lên.
