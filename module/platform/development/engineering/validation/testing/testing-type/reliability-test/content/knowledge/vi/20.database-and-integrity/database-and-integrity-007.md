# Phát hiện bản ghi dở dang, trùng hoặc quan hệ bị phá vỡ

## Mục tiêu

Một hệ thống có thể vẫn trả HTTP 200 và database vẫn ở trạng thái healthy nhưng dữ liệu nghiệp vụ đã sai. Một order có thể tồn tại mà không có dòng order item; một payment có thể được ghi hai lần sau retry; một child record có thể tham chiếu tới parent đã bị xóa; hoặc một workflow chỉ hoàn tất một nửa sau khi process crash. Những lỗi này thường khó phát hiện hơn lỗi availability vì chúng có thể tồn tại âm thầm, lan sang báo cáo, đối soát và các service downstream.

Kiểm thử độ tin cậy cần xác minh rằng các thao tác tạo, cập nhật, xóa, retry, failover và phục hồi luôn giữ các invariant dữ liệu đã định nghĩa. Phát hiện bản ghi dở dang, trùng hoặc quan hệ bị phá vỡ không chỉ là chạy một câu truy vấn tìm row bất thường. Nhóm phải biết trạng thái nào là hợp lệ theo vòng đời nghiệp vụ, thời gian nào được phép ở trạng thái pending, nguồn dữ liệu nào có thẩm quyền, và khi nào một sai lệch trở thành vi phạm cần xử lý.

Bài học này thuộc chương **Database và toàn vẹn** của mô-đun **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Nội dung hướng dẫn cách định nghĩa invariant, phát hiện orphan/duplicate/partial record, phân biệt trạng thái tạm thời với lỗi bền vững, kiểm tra khóa và quan hệ, đối soát dữ liệu xuyên service, thiết kế fault injection quanh transaction và event processing, và thu thập bằng chứng sau crash/failover/restore. Mục tiêu là chứng minh hệ thống không mất, nhân đôi hoặc làm sai lệch dữ liệu nghiệp vụ trong các failure mode thuộc phạm vi kiểm thử.

## 1. Ba nhóm lỗi toàn vẹn cần phát hiện

### Bản ghi dở dang

Bản ghi dở dang xuất hiện khi một phần của workflow đã được lưu nhưng các bước bắt buộc khác chưa hoàn tất, không có trạng thái pending hợp lệ hoặc không có tiến trình tiếp tục/compensation.

Ví dụ:
- Order đã được tạo nhưng không có order item.
- Payment intent ở trạng thái processing quá thời hạn mà không có provider reference hoặc kết quả tra cứu.
- Reservation đã được ghi nhưng order tương ứng không tồn tại.
- Header được lưu nhưng các child rows chưa được ghi do transaction boundary sai.
- Workflow đã ghi trạng thái completed nhưng outbox event bắt buộc chưa được tạo.

### Bản ghi trùng

Bản ghi trùng xuất hiện khi cùng một logical operation tạo nhiều entity hoặc side effect ngoài contract.

Ví dụ:
- Một idempotency key tạo hai order.
- Một payment request bị retry và tạo hai provider charge.
- Consumer xử lý lại event và tạo hai shipment.
- Hai worker cùng tạo reservation cho cùng một order.
- Import job chạy lại và thêm lại cùng external reference.

### Quan hệ bị phá vỡ

Quan hệ bị phá vỡ xảy ra khi reference hoặc invariant giữa các entity không còn đúng.

Ví dụ:
- Order item tham chiếu order không tồn tại.
- Payment trỏ tới order sai tenant.
- Ledger debit không có credit tương ứng theo invariant.
- Foreign key hợp lệ về mặt kỹ thuật nhưng business relation sai.
- Parent đã soft-delete nhưng child vẫn được coi là active.
- Event sequence bị thiếu hoặc đảo thứ tự làm projection sai.

Ba nhóm có thể cùng xuất hiện. Một retry tạo duplicate payment có thể đồng thời làm ledger mất cân bằng và order ở trạng thái không nhất quán.

## 2. Định nghĩa invariant trước khi tìm lỗi

Invariant là điều kiện phải luôn đúng đối với trạng thái dữ liệu hợp lệ. Nếu chưa định nghĩa invariant, một truy vấn tìm duplicate hoặc orphan có thể báo nhầm trạng thái hợp lệ.

Một invariant tốt cần:
- Có phạm vi entity và tenant rõ.
- Mô tả điều kiện nghiệp vụ, không chỉ cấu trúc cột.
- Xác định thời điểm kiểm tra.
- Nêu trạng thái ngoại lệ hợp lệ.
- Có nguồn dữ liệu và cách tính.
- Có owner chịu trách nhiệm.
- Có hành động khi vi phạm.

### Ví dụ invariant

| Domain | Invariant | Dấu hiệu vi phạm |
|---|---|---|
| Order | Order đã confirmed phải có ít nhất một item hợp lệ | Header không có item sau settling window |
| Payment | Một logical payment chỉ có một successful provider effect | Nhiều charge cho cùng operation ID |
| Inventory | Available + reserved + consumed phù hợp tổng stock theo model | Tổng lượng vượt hoặc âm ngoài policy |
| Ledger | Tổng debit/credit cân bằng theo currency và scope | Chênh lệch không được giải thích |
| Event | Event đã ACK phải có business outcome theo delivery contract | Offset tiến nhưng effect không tồn tại |
| Ownership | Child record thuộc đúng parent và tenant | Reference chéo tenant |
| Workflow | Trạng thái cuối phải là completed, failed hoặc compensated | Processing quá hạn không có lease/owner |

Không phải mọi entity đều phải có child ngay khi tạo. Ví dụ order draft có thể chưa có item trong một khoảng thời gian hợp lệ. Invariant phải gắn với state và thời hạn, tránh coi mọi trạng thái trung gian là lỗi.

## 3. Phân biệt cấu trúc dữ liệu và tính đúng đắn nghiệp vụ

Database constraint có thể ngăn nhiều lỗi nhưng không thể diễn tả mọi invariant.

### Structural integrity

- Primary key không trùng.
- Foreign key tham chiếu row tồn tại.
- Unique constraint được giữ.
- NOT NULL và CHECK constraint hợp lệ.
- Kiểu dữ liệu và format đúng.
- Referential action khi delete/update phù hợp.

### Business integrity

- Payment amount khớp order total theo quy tắc pricing.
- Một order không có nhiều successful payment vượt policy.
- Reservation không vượt stock có thể phân bổ.
- Ledger entry có đối ứng đúng loại và currency.
- Workflow state transition hợp lệ.
- Entity thuộc đúng tenant và account.
- Một event chỉ tạo một logical business effect.

Structural integrity là nền tảng; business integrity cần kiểm tra thêm ở application, transaction, reconciliation hoặc invariant checker.

## 4. Bản ghi dở dang: hợp lệ hay bất thường?

Không phải mọi record chưa hoàn tất đều là lỗi. Hệ thống phân tán thường có trạng thái trung gian như CREATED, PENDING, PROCESSING, AWAITING_CONFIRMATION hoặc COMPENSATING.

Một trạng thái trung gian chỉ hợp lệ khi có:
- State transition được định nghĩa.
- Owner hoặc cơ chế tiếp tục xử lý.
- Deadline hoặc maximum age.
- Retry/compensation policy.
- Audit trail.
- Cách xác định kết quả cuối.
- Alert khi vượt thời hạn.

### Phân loại theo tuổi trạng thái

| Trạng thái | Tuổi | Cách diễn giải |
|---|---|---|
| Pending trong SLA | Chưa vượt deadline | Có thể hợp lệ |
| Processing có heartbeat/lease | Trong thời hạn | Đang được xử lý |
| Pending vượt deadline | Không còn tiến triển | Cần điều tra/reconcile |
| Partial commit theo saga | Có bước bù trừ và owner | Có thể là trạng thái workflow hợp lệ |
| Không có owner/checkpoint | Không thể tiếp tục tự động | Có nguy cơ orphan workflow |
| Completed nhưng thiếu artifact bắt buộc | Bất kỳ | Vi phạm invariant |

Cần xác định settling window trước khi đánh giá. Nếu kiểm tra ngay sau khi tạo order trong một workflow bất đồng bộ, hệ thống có thể bị báo lỗi giả trước khi consumer hoàn tất.

## 5. Mô hình quan hệ và các dạng orphan

Trong mô hình relational, orphan thường là child row không có parent hợp lệ. Nhưng quan hệ nghiệp vụ có thể phức tạp hơn foreign key.

### Quan hệ một-nhiều

Ví dụ một order có nhiều order item:
- Order là parent.
- Order item là child.
- Mỗi item phải tham chiếu một order tồn tại.
- Một order ở trạng thái confirmed cần đáp ứng điều kiện item tối thiểu.

### Quan hệ nhiều-nhiều

Ví dụ user và role:
- Bảng liên kết phải tham chiếu cả hai phía.
- Duplicate pair có thể gây quyền lặp hoặc sai thống kê.
- Quan hệ cross-tenant có thể hợp lệ về FK nhưng sai business scope.

### Quan hệ qua service

Một service có thể lưu order, service khác lưu payment hoặc shipment. Không có foreign key xuyên database. Cần kiểm tra bằng stable business ID, event ID, correlation ID hoặc reconciliation contract.

### Các dạng orphan

- Dangling reference: reference không tìm thấy target.
- Orphan child: child tồn tại nhưng parent không còn.
- Orphan external effect: provider đã thực hiện nhưng hệ thống nội bộ không có record.
- Orphan workflow: state pending không có worker/lease/checkpoint.
- Orphan event: event không thể liên kết tới aggregate hoặc operation hợp lệ.
- Orphan file/object: metadata không có object hoặc object không có metadata theo contract.

## 6. Truy vấn phát hiện orphan record

Với quan hệ parent-child trong cùng database, có thể dùng LEFT JOIN hoặc NOT EXISTS.

Ví dụ phát hiện order item không có order:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL;
~~~

Hoặc dùng NOT EXISTS:

~~~sql
SELECT oi.id, oi.order_id
FROM order_items oi
WHERE NOT EXISTS (
  SELECT 1
  FROM orders o
  WHERE o.id = oi.order_id
);
~~~

Cần bổ sung tenant scope, soft-delete semantics và partition/shard boundary nếu có. Nếu parent bị soft-delete hợp lệ, truy vấn đơn giản có thể phân loại sai. Nếu dữ liệu được chia shard, phải chắc chắn truy vấn đã kiểm tra đúng phạm vi.

### Kiểm tra child không phù hợp trạng thái parent

~~~sql
SELECT o.id, o.status, COUNT(oi.id) AS item_count
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.id
WHERE o.status IN ('CONFIRMED', 'FULFILLED')
GROUP BY o.id, o.status
HAVING COUNT(oi.id) = 0;
~~~

Truy vấn chỉ đúng nếu contract yêu cầu các trạng thái đó luôn có item. Cần xét order type, cancellation, migration và dữ liệu lịch sử.

### Truy vấn chỉ là detector

Kết quả truy vấn cần được:
- Giới hạn theo thời gian và tenant.
- Đối chiếu với state machine.
- Loại trừ trạng thái pending còn trong deadline.
- Lưu sample ID và snapshot/time window.
- Phân loại false positive.
- Không tự động xóa hoặc sửa record chỉ dựa trên detector.

## 7. Phát hiện duplicate record

Duplicate có thể được xác định theo primary key, business key, idempotency key hoặc một tổ hợp thuộc tính.

### Duplicate theo business key

Ví dụ một external transaction reference chỉ được gắn với một payment:

~~~sql
SELECT provider_name, provider_reference, COUNT(*) AS row_count
FROM payments
GROUP BY provider_name, provider_reference
HAVING COUNT(*) > 1;
~~~

### Duplicate theo logical operation

~~~sql
SELECT tenant_id, idempotency_key, COUNT(*) AS row_count
FROM operation_ledger
GROUP BY tenant_id, idempotency_key
HAVING COUNT(*) > 1;
~~~

Nếu schema đã có unique constraint thì truy vấn có thể không trả kết quả trong database hiện tại, nhưng vẫn hữu ích khi kiểm tra dữ liệu import, replica, historical snapshot hoặc hệ thống cũ.

### Duplicate không phải lúc nào cũng giống hệt nhau

Hai record có cùng customer, amount và timestamp gần nhau có thể là hai giao dịch hợp lệ. Dùng business identity:
- Logical operation ID.
- Provider reference.
- Order key.
- Event ID.
- Tenant scope.
- Sequence/version.
- Idempotency key.

Không xóa duplicate tự động trước khi xác định record canonical, side effect bên ngoài và quan hệ downstream.

## 8. Phát hiện partial record và workflow không hoàn tất

Partial record thường xuất hiện khi các bước ghi nằm ở nhiều transaction hoặc nhiều service.

Ví dụ:
1. Order header được commit.
2. Application crash trước khi ghi order items.
3. Workflow không có checkpoint để tiếp tục.
4. Order tồn tại ở trạng thái không hợp lệ.

Một trường hợp khác:
1. Order và items được commit.
2. Outbox event không được ghi do nằm ngoài transaction.
3. Consumer không bao giờ nhận được event.
4. Downstream shipment không được tạo.

### Detector theo state machine

Không chỉ kiểm tra cột NULL. Cần đối chiếu:
- State hiện tại.
- State transition hợp lệ trước đó.
- Required child/artifact.
- Last progress timestamp.
- Owner/lease.
- Checkpoint.
- Retry count.
- Compensation status.
- Deadline.

### Partial record report

Một finding nên ghi:
- Entity ID và tenant.
- State hiện tại.
- Điều kiện invariant bị vi phạm.
- Age và last progress.
- Các artifact/child còn thiếu.
- Event/transaction reference liên quan.
- Nguồn dữ liệu đã kiểm tra.
- Có thể tự phục hồi hay cần manual action.
- Mức độ ảnh hưởng và confidence.

## 9. Unique constraint và race condition

Application-level check trước khi insert không đủ bảo vệ uniqueness khi nhiều request chạy đồng thời.

Ví dụ:
1. Worker A kiểm tra idempotency key K chưa tồn tại.
2. Worker B cũng kiểm tra K chưa tồn tại.
3. A insert operation.
4. B insert operation.
5. Nếu không có unique constraint hoặc atomic claim, cả hai có thể thành công.

### Cách bảo vệ

- Unique constraint trên business key trong database.
- Atomic insert-if-absent/upsert theo semantics database.
- Transaction với isolation phù hợp.
- Compare-and-swap hoặc version check.
- Idempotency ledger bền vững.
- Xử lý unique conflict bằng cách đọc record đã tồn tại và trả cùng kết quả.

Không dùng SELECT rồi INSERT như cơ chế duy nhất khi concurrency có thể xảy ra.

### Phân biệt conflict hợp lệ và duplicate

Nếu hai request cùng idempotency key nhưng payload khác, không trả kết quả cũ một cách mù quáng. So sánh request fingerprint và báo conflict. Cùng key chỉ đại diện cùng logical operation khi payload và scope khớp contract.

## 10. Transaction boundary và partial commit

Transaction bảo vệ atomicity trong phạm vi resource tham gia transaction. Nếu một workflow ghi nhiều bảng trong cùng database, nên đưa các thay đổi bắt buộc vào một transaction khi semantics cho phép.

Ví dụ order header và items:

~~~sql
BEGIN;

INSERT INTO orders(id, tenant_id, status)
VALUES (:order_id, :tenant_id, 'DRAFT');

INSERT INTO order_items(order_id, product_id, quantity)
VALUES
  (:order_id, :product_a, :quantity_a),
  (:order_id, :product_b, :quantity_b);

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = :order_id;

COMMIT;
~~~

Nếu transaction rollback, các thay đổi trong transaction không được commit một phần. Tuy nhiên:
- Trigger có thể có side effect ngoài transaction tùy hệ thống.
- External API call không tự rollback.
- Message publish có thể nằm ngoài transaction.
- Database durability qua failover phụ thuộc replication/commit policy.

Không mở transaction quá dài để chờ external service. Với workflow nhiều service, dùng saga/outbox/inbox và trạng thái trung gian được định nghĩa.

## 11. Foreign key, unique và check constraint

Database constraint là lớp bảo vệ mạnh vì được áp dụng gần dữ liệu và có thể xử lý concurrency tốt hơn application check.

### Foreign key

Bảo đảm child reference tới parent hợp lệ trong phạm vi schema và constraint được enforce. Cần kiểm tra:
- Constraint có được bật/enforced không.
- Deferred constraint có được validate trước commit không.
- Delete/update action có phù hợp không.
- Import hoặc bulk load có bypass constraint không.
- Partitioning/sharding có giới hạn enforcement không.

### Unique constraint

Bảo vệ business key khỏi duplicate. Cần chọn đúng scope, ví dụ tenant + idempotency key, thay vì chỉ idempotency key toàn cục nếu contract cho phép reuse theo tenant.

### Check constraint

Bảo vệ local invariant như quantity dương hoặc state field thuộc miền cho phép. Check constraint thường không thay thế được invariant cần đọc nhiều row hoặc nhiều table.

### Khi constraint không đủ

- Một payment duy nhất cho mỗi order có thể cần điều kiện theo trạng thái.
- Ledger cân bằng cần aggregate check.
- Cross-service reference cần reconciliation.
- Workflow deadline cần monitor và state machine.
- Event ordering cần sequence/version.
- External provider effect cần provider lookup.

## 12. Soft delete và quan hệ lịch sử

Soft delete đánh dấu record đã xóa logic nhưng vẫn giữ row. Điều này ảnh hưởng detector orphan và duplicate.

Cần xác định:
- Parent soft-deleted có còn hợp lệ cho child lịch sử không.
- Child active có được tham chiếu parent inactive không.
- Unique key có tính cả row đã soft-delete không.
- Restore parent có khôi phục child không.
- Hard delete có cascade hoặc archive không.
- Audit history có giữ reference tới entity đã archive không.

Một truy vấn orphan phải phân biệt parent không tồn tại, parent bị soft-delete và parent đã archive sang storage khác. Không coi mọi reference tới inactive parent là lỗi nếu lịch sử cần giữ quan hệ.

## 13. Quan hệ bị phá vỡ dù foreign key vẫn hợp lệ

Foreign key chỉ xác nhận row được tham chiếu tồn tại, không chứng minh quan hệ nghiệp vụ đúng.

Ví dụ:
- Payment thuộc order của tenant A nhưng payment tenant_id là B.
- Shipment tham chiếu order đúng ID nhưng địa chỉ giao hàng thuộc customer khác.
- Ledger entry tham chiếu account tồn tại nhưng sai currency.
- Event dùng aggregate ID hợp lệ nhưng version cũ.
- Child row trỏ tới parent đã bị thay thế bởi entity canonical khác.

### Business relation checks

- Tenant/account ownership.
- Currency và amount compatibility.
- Parent-child state compatibility.
- Aggregate version monotonicity.
- Event sequence continuity.
- Temporal validity.
- Authorization scope.
- Source-of-truth consistency.

Cần viết invariant ở cấp domain và kiểm tra bằng query, application validation hoặc reconciliation job.

## 14. Đối soát dữ liệu xuyên service

Khi mỗi service sở hữu database riêng, không thể dựa vào foreign key xuyên database. Cần stable IDs và reconciliation.

Ví dụ order, payment và shipment:
- Order service có order ID và total.
- Payment service có payment reference, amount và outcome.
- Inventory service có reservation.
- Shipping service có shipment reference.

### Reconciliation rules

- Order confirmed cần payment success hoặc trạng thái thanh toán được chấp nhận.
- Payment success phải liên kết với đúng order và amount.
- Reservation phải gắn với order còn hiệu lực.
- Shipment không được tạo cho order chưa đủ điều kiện.
- Cancelled order cần release reservation hoặc có trạng thái exception.
- Một provider transaction không được gắn với nhiều logical payment ngoài contract.

### Quy trình

1. Chọn một snapshot/time window nhất quán.
2. Lấy danh sách logical operation từ nguồn có thẩm quyền.
3. Thu thập record tương ứng ở từng service.
4. Join theo stable ID/reference.
5. Kiểm tra amount, currency, tenant, state và sequence.
6. Phân loại missing, duplicate, mismatch, pending và unknown.
7. Chờ settling window nếu workflow bất đồng bộ còn hợp lệ.
8. Tạo finding cho mismatch vượt deadline.
9. Giao owner xử lý và lưu evidence.
10. Chạy lại reconciliation sau correction/compensation.

Không tự sửa nhiều database bằng một script không có audit, idempotency và rollback plan.

## 15. Event processing, outbox và inbox

Partial record và duplicate thường xuất hiện ở ranh giới database với message broker.

### Transactional outbox

Ghi business update và outbox event trong cùng transaction:
- Business state được cập nhật.
- Outbox record được tạo.
- Transaction commit.

Publisher đọc outbox và gửi message. Nếu publisher crash sau khi gửi nhưng trước khi đánh dấu published, message có thể được gửi lại. Consumer cần idempotency.

### Inbox/deduplication

Consumer lưu event ID đã xử lý cùng business effect trong một transaction hoặc cơ chế atomic tương đương. Khi redelivery:
- Nếu event đã được xử lý, không tạo effect lần nữa.
- Nếu event chưa được xử lý, thực hiện business update và ghi inbox marker.
- Nếu transaction rollback, cả marker và effect rollback cùng nhau.

### Các failure window

| Failure point | Rủi ro | Cách phát hiện/bảo vệ |
|---|---|---|
| Business commit trước outbox | Downstream không biết update | Ghi outbox cùng transaction |
| Publish trước mark-sent | Message gửi lặp | Consumer dedup theo event ID |
| Consumer effect trước ACK | Redelivery | Inbox/idempotency |
| ACK trước effect commit | Message mất khỏi xử lý | ACK sau khi effect bền vững |
| Schema mismatch | Consumer bỏ hoặc xử lý sai event | Contract validation và DLQ |
| Replay nhiều lần | Duplicate side effect | Stable event ID và replay policy |

Không giả định broker exactly-once tự bao phủ database hoặc external API.

## 16. Phát hiện ledger và dữ liệu số liệu không cân bằng

Một số domain có invariant tổng hợp, không chỉ quan hệ row.

Ví dụ ledger:
- Mỗi journal entry phải có tổng debit bằng tổng credit trong cùng currency và scope.
- Entry đã posted không được sửa/xóa tùy tiện.
- Reversal phải tham chiếu entry gốc.
- Một logical payment chỉ tạo một posting theo policy.

Ví dụ inventory:
- On-hand, reserved, allocated và consumed phải tuân mô hình tồn kho.
- Reservation không vượt available quantity.
- Release reservation phải idempotent.
- Một order cancellation không được release cùng reservation hai lần.

### Kiểm tra aggregate invariant

~~~sql
SELECT journal_id, currency,
       SUM(CASE WHEN entry_type = 'DEBIT' THEN amount ELSE 0 END) AS debits,
       SUM(CASE WHEN entry_type = 'CREDIT' THEN amount ELSE 0 END) AS credits
FROM ledger_entries
GROUP BY journal_id, currency
HAVING SUM(CASE WHEN entry_type = 'DEBIT' THEN amount ELSE 0 END)
    <> SUM(CASE WHEN entry_type = 'CREDIT' THEN amount ELSE 0 END);
~~~

Query phải xét rounding, currency precision, reversal, pending entries và scope nghiệp vụ. Với số thực, không dùng equality tuyệt đối nếu model cần decimal/fixed precision.

## 17. Kiểm tra sau crash, restart và failover

Crash có thể xảy ra giữa hai thao tác ghi, trong lúc commit hoặc sau commit trước acknowledgement. Failover có thể làm primary/replica có trạng thái khác nhau nếu replication bất đồng bộ.

Cần kiểm tra:
- Transaction chưa commit có được rollback/cleanup không.
- Transaction đã commit có còn sau recovery theo durability contract không.
- Operation ledger và business data có cùng trạng thái không.
- Outbox event có tồn tại cho business update đã commit không.
- Offset/consumer state có gây redelivery không.
- Duplicate effect có được deduplicate không.
- Replica promotion có làm mất acknowledged write ngoài RPO không.
- Recovery có tạo orphan hoặc partial record mới không.
- Reconciliation hoàn tất trong deadline không.

### Transaction manifest

Trước fault, lưu danh sách logical operation:
- Operation ID.
- Idempotency key reference.
- Entity/business ID.
- Expected state.
- Expected child/relationship.
- Sequence/version.
- Caller acknowledgement.
- Commit evidence nếu có.
- Timestamp và source.

Sau recovery, đối chiếu từng operation với nguồn dữ liệu có thẩm quyền. Không chỉ so row count vì duplicate và missing có thể triệt tiêu nhau về tổng số.

## 18. Phát hiện duplicate và orphan trong dữ liệu lớn

Một full table scan có thể gây tải đáng kể lên production database. Detector cần được thiết kế để không tự gây incident.

### Kỹ thuật an toàn

- Chạy trên read replica nếu consistency đủ và workload cho phép.
- Chia batch theo primary key hoặc time range.
- Dùng index phù hợp cho business key/reference.
- Giới hạn concurrency và query timeout.
- Chụp snapshot hoặc dùng consistent read khi cần.
- Lưu watermark để tiếp tục scan.
- Không giữ transaction snapshot quá lâu.
- Chỉ lấy ID/metadata cần thiết cho finding.
- Recheck trước khi sửa hoặc đóng finding.
- Theo dõi query cost, replica lag và storage pressure.

### Incremental detection

Có thể kiểm tra thay đổi mới theo updated_at, event sequence hoặc CDC watermark. Tuy nhiên, incremental detector cần có periodic full reconciliation để phát hiện:
- Record cũ bị sửa sai.
- Event đến trễ.
- Hard delete.
- Timestamp không đáng tin.
- Missed change do checkpoint lỗi.

Không coi một lần scan incremental thành bằng chứng toàn bộ dữ liệu sạch.

## 19. Sửa chữa dữ liệu và quy trình remediation

Phát hiện mismatch không có nghĩa nên xóa row trùng hoặc tạo row thiếu tự động. Trước khi sửa cần xác định canonical state và side effect đã xảy ra.

### Các bước remediation

1. Bảo toàn snapshot/evidence trước khi sửa.
2. Xác định source of truth cho từng field/entity.
3. Phân loại lỗi: missing, duplicate, orphan, partial, mismatch.
4. Xác định downstream dependency và side effect.
5. Chọn correction, compensation, replay hoặc manual review.
6. Thiết kế operation idempotent và có audit.
7. Thực hiện theo batch có giới hạn.
8. Verify invariant sau mỗi batch.
9. Chạy reconciliation lại.
10. Lưu người thực hiện, thời điểm và artifact.

### Không sửa bằng cách xóa tùy tiện

Duplicate payment có thể đã tạo charge thật ở provider. Xóa một row nội bộ không hoàn tiền. Orphan shipment có thể đã được giao. Tạo lại order item có thể làm tổng tiền thay đổi. Cần xác định trạng thái bên ngoài và dùng compensation đúng nghiệp vụ.

## 20. Fault injection matrix cho bản ghi dở dang, trùng và quan hệ sai

| Scenario | Fault point | Invariant cần xác minh |
|---|---|---|
| Crash sau parent insert | Trước child insert | Không có parent ở trạng thái sai; workflow có rollback/resume |
| Crash giữa batch child | Trong transaction hoặc nhiều batch | Không có partial state ngoài contract |
| Duplicate request đồng thời | Trước unique insert | Một logical operation, một business effect |
| Timeout sau commit | Sau DB commit, trước response | Retry cùng key trả kết quả cũ |
| Consumer crash trước ACK | Sau business commit | Redelivery không tạo duplicate |
| ACK trước business commit | Cố ý tạo lỗi thứ tự | Detector phát hiện nguy cơ lost effect |
| Outbox publish rồi crash | Trước mark published | Redelivery được dedup |
| Dependency timeout | Sau external side effect | Status lookup/reconciliation xác định outcome |
| Failover primary | Trong write/commit | Acknowledged record và relation theo RPO |
| Restore snapshot | Sau backup point | Orphan/duplicate/missing được phát hiện |
| Concurrent update | Hai writer cùng aggregate | Version/invariant không bị phá |
| Soft-delete parent | Sau child tồn tại | Historical relation theo policy |
| Import replay | Chạy lại cùng file/batch | Unique business key ngăn duplicate |
| Event reorder | Consumer nhận version cũ sau mới | Stale event không ghi đè state mới |

Mỗi test cần có expected result trước khi inject fault, không viết acceptance criteria sau khi xem dữ liệu.

## 21. Test case mẫu: phát hiện partial order sau crash

**ID:** DB-INTEGRITY-PARTIAL-ORDER-01

**Mục tiêu:** chứng minh crash giữa các bước tạo order không để lại order confirmed thiếu item hoặc workflow pending không có owner.

**Tiền điều kiện:**
- Order header và order items có invariant được ghi.
- Có state machine cho draft/confirmed/failed.
- Có transaction hoặc workflow recovery policy.
- Mỗi logical create request có operation ID.
- Có thể dừng process tại fault point.
- Có query/reconciliation để kiểm tra record.

**Thực hiện:**
1. Ghi baseline số order, item và trạng thái.
2. Gửi create order với operation ID O.
3. Cho service ghi header và kích hoạt fault trước khi ghi đủ item/commit.
4. Restart service hoặc để transaction recovery hoàn tất.
5. Query order theo O và kiểm tra trạng thái.
6. Chạy reconciliation cho header, items và event/outbox.
7. Nếu workflow được thiết kế async, chờ hết settling window đã định.
8. Xác minh operation có owner/checkpoint hoặc trạng thái failed/compensated.
9. Retry cùng operation ID nếu contract cho phép.
10. Đối soát số order, item, tổng tiền và side effect.
11. Chạy detector lần nữa để xác nhận finding đã biến mất.

**Tiêu chí đạt:**
- Không có order confirmed thiếu item bắt buộc.
- Không có duplicate order cho cùng operation ID.
- Partial state chỉ tồn tại nếu có trạng thái trung gian hợp lệ, owner và deadline.
- Outbox/business event nhất quán với order state.
- Retry không tạo duplicate side effect.
- Reconciliation phát hiện được mọi mismatch được cố ý tạo.
- Evidence liên kết operation ID, transaction, entity và run.

## 22. Tiêu chí đạt/rớt

| Nhóm | Điều kiện đạt | Điều kiện không đạt |
|---|---|---|
| Partial record | Trạng thái trung gian có contract, owner và deadline | Record dở dang tồn tại vô hạn |
| Duplicate | Unique business identity và idempotency được giữ | Một logical operation tạo nhiều effect |
| Referential integrity | Parent/child và tenant relation hợp lệ | Orphan hoặc cross-scope reference |
| Business invariant | State, amount, version và aggregate đúng | Structural FK hợp lệ nhưng business relation sai |
| Transaction | Atomicity trong boundary đã định | Partial commit ngoài contract |
| Event processing | Outbox/inbox và ACK semantics đúng | Mất event hoặc duplicate effect ngoài contract |
| Recovery | Reconcile được sau crash/failover/restore | Mismatch không được phát hiện hoặc sửa |
| Detection | Detector có precision và scope rõ | False positive lớn hoặc bỏ sót known fault |
| Remediation | Có source of truth, audit và verify | Xóa/sửa row làm mất evidence hoặc tạo sai lệch mới |
| Observability | Finding truy nguyên tới operation và run | Không xác định được nguồn mismatch |

Một duplicate delivery có thể hợp lệ với at-least-once semantics nếu business effect được deduplicate. Một pending record có thể hợp lệ trong settling window. Verdict phải dựa trên contract và invariant, không chỉ số row hoặc trạng thái message.

## 23. Bằng chứng và báo cáo finding

Mỗi finding nên lưu:
- Finding ID.
- Experiment/Run/Fault ID.
- Entity type, entity ID và tenant.
- Logical operation ID/event ID.
- Parent/child/reference liên quan.
- State trước/sau.
- Invariant bị vi phạm.
- Detection query/version.
- Snapshot/time window.
- Source of truth.
- Confidence và limitation.
- Tác động nghiệp vụ.
- Owner/remediation.
- Reconciliation result sau sửa.

### Evidence index mẫu

~~~yaml
finding_id: DB-INTEGRITY-014
run_id: REL-DB-RECOVERY-02
category: partial_record
entity:
  type: order
  id: order-123
operation_id: op-789
invariant: confirmed_order_requires_items
observed:
  order_status: CONFIRMED
  item_count: 0
age_minutes: 42
source:
  - orders_snapshot
  - order_items_snapshot
  - outbox_events
verdict: FAIL
owner: order-service
~~~

Các giá trị minh họa. Báo cáo thực tế cần redact dữ liệu nhạy cảm và chỉ lưu định danh phù hợp.

## 24. Những sai lầm thường gặp

**Coi mọi pending record là lỗi.** Workflow bất đồng bộ có trạng thái trung gian hợp lệ. Dùng state machine và deadline.

**Chỉ kiểm tra foreign key.** Quan hệ nghiệp vụ có thể sai dù FK tồn tại. Kiểm tra tenant, amount, state và ownership.

**Dùng row count để tìm duplicate.** Duplicate và missing có thể bù nhau. Đối soát theo logical ID và business key.

**SELECT rồi INSERT để chống duplicate.** Hai request đồng thời có thể cùng thấy key chưa tồn tại. Dùng unique constraint/atomic claim.

**Retry với operation ID mới.** Cùng một ý định tạo nhiều entity. Giữ idempotency key ổn định.

**Commit offset trước business effect.** Message có thể bị bỏ qua sau crash. Chốt ACK boundary đúng.

**Ghi business data và outbox riêng transaction.** Có thể có record mà không có event. Dùng transactional outbox.

**Xóa orphan tự động.** Record có thể là evidence của external effect. Xác định source of truth và compensation trước.

**Chạy full scan không giới hạn.** Detector tự gây load và ảnh hưởng database. Dùng batch, index và query budget.

**Bỏ qua soft delete.** Historical child có thể hợp lệ. Định nghĩa semantics của archived parent.

**Không có settling window.** Báo mismatch khi consumer chưa kịp xử lý. Chờ đúng deadline rồi reconcile.

**Sửa dữ liệu nhưng không chạy lại detector.** Không chứng minh invariant đã được khôi phục. Reconcile sau remediation.

**Chỉ kiểm tra happy path.** Partial state thường xuất hiện giữa hai bước. Inject crash ở từng failure window.

## 25. Checklist phát hiện bản ghi dở dang, trùng hoặc quan hệ bị phá vỡ

### Invariant và mô hình

- [ ] Invariant được định nghĩa theo domain, state và tenant.
- [ ] Trạng thái pending/intermediate có deadline và owner.
- [ ] Structural và business integrity được tách.
- [ ] Parent-child, many-to-many và cross-service relation được mô tả.
- [ ] Soft-delete/archive semantics được xác định.
- [ ] Source of truth cho từng entity/field được ghi.

### Detector và đối soát

- [ ] Orphan query có tenant/state/time scope.
- [ ] Duplicate detection dùng business key/logical operation ID.
- [ ] Partial workflow detector kiểm tra age, owner và checkpoint.
- [ ] Aggregate invariant như ledger/inventory được kiểm tra.
- [ ] Reconciliation xuyên service dùng stable IDs.
- [ ] Settling window và missing-data policy được định nghĩa.
- [ ] Full scan và incremental scan có query budget/watermark.
- [ ] False positive và false negative được đánh giá.

### Fault injection và recovery

- [ ] Crash trước/sau transaction commit.
- [ ] Concurrent duplicate request.
- [ ] Consumer redelivery và offset/ACK failure window.
- [ ] Outbox/inbox publish/consume interruption.
- [ ] External side effect timeout.
- [ ] Failover và restore snapshot.
- [ ] Stale update và event reorder.
- [ ] Remediation có audit, idempotency và rollback/compensation.
- [ ] Detector chạy lại sau sửa.
- [ ] Finding có owner, evidence và residual risk.

Phát hiện bản ghi dở dang, trùng hoặc quan hệ bị phá vỡ đòi hỏi nhóm phải hiểu trạng thái nghiệp vụ và invariant trước khi viết detector. Khi partial state được phân biệt với pending hợp lệ, duplicate được xác định theo logical identity, quan hệ được kiểm tra cả ở cấp cấu trúc lẫn business, và reconciliation được chạy sau crash/retry/failover, hệ thống có thể chứng minh dữ liệu vẫn đúng hoặc xác định chính xác phần cần phục hồi. Bằng chứng theo operation ID, entity, event và transaction giúp việc sửa chữa có thể kiểm tra lại mà không làm mất dấu vết của sự cố.
