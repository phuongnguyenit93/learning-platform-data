# Trì hoãn xóa schema cũ cho tới khi hết khoảng quay lui

> **Chương:** Di chuyển cơ sở dữ liệu  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao không nên xóa cột, bảng, index, view hoặc format dữ liệu cũ ngay khi code mới đã được triển khai.
2. Xác định **rollback window** dựa trên thời gian còn có thể quay lại phiên bản ứng dụng cũ và các consumer liên quan.
3. Áp dụng quy trình **expand → migrate/backfill → switch → observe → contract** để thay đổi schema an toàn.
4. Phân tích ma trận tương thích giữa ứng dụng cũ/mới và schema cũ/mới.
5. Thiết kế migration có thể chạy lại, có checkpoint, giới hạn tải và kiểm soát dữ liệu ghi đồng thời.
6. Đặt điều kiện rõ ràng trước khi xóa schema cũ, kể cả khi đã chuyển 100% traffic sang code mới.
7. Lập kế hoạch rollback trước và sau bước contract, đồng thời nhận biết thời điểm cần forward fix hoặc phục hồi dữ liệu.
8. Phối hợp migration với Rolling Update, Blue-Green, Canary, worker, queue và pipeline release.

## 1. Vì sao phải trì hoãn xóa schema cũ?

Một lần phát hành thường có thời gian mà nhiều phiên bản ứng dụng cùng tồn tại. Trong Rolling Update, Pod cũ và mới cùng phục vụ traffic trong lúc rollout. Trong Canary, stable và candidate tiếp tục chạy song song. Với Blue-Green, hai môi trường có thể cùng tồn tại để phục vụ chuyển đổi hoặc rollback.

Database thường là tài nguyên dùng chung. Vì vậy, thay đổi schema có thể ảnh hưởng đồng thời đến:

- Phiên bản ứng dụng đang phục vụ production.
- Phiên bản cũ mà nhóm vận hành có thể cần triển khai lại.
- Worker xử lý message đã được phát từ trước.
- Job batch chạy lâu hoặc lịch chạy định kỳ.
- Consumer khác không nằm trong cùng pipeline phát hành.
- Script vận hành, báo cáo, BI, ETL hoặc integration bên ngoài.
- Read replica, CDC, logical replication và quy trình backup/restore.

Ví dụ, ứng dụng v1 đọc cột `full_name`. Ứng dụng v2 đã chuyển sang `display_name`. Nếu migration xóa `full_name` ngay sau khi phần lớn Pod chạy v2, một Pod v1 còn sót, một worker chưa được nâng cấp hoặc một đợt rollback có thể lỗi ngay khi truy vấn cột đã biến mất.

Một tình huống khác: v2 ghi dữ liệu vào cột mới nhưng v1 chỉ đọc cột cũ. Nếu rollback về v1 mà dữ liệu mới không được đồng bộ ngược, người dùng có thể thấy dữ liệu thiếu hoặc cũ dù database vẫn hoạt động.

**Nguyên tắc:** phát hành code mới và xóa schema cũ là hai thay đổi riêng biệt. Chuyển traffic thành công chưa đủ để chứng minh schema cũ không còn cần thiết. Chỉ contract schema khi mọi reader, writer, consumer và đường rollback cũ đã hết phụ thuộc, dữ liệu đã được đối soát và kế hoạch phục hồi đã được kiểm chứng.

## 2. Khái niệm rollback window

### 2.1. Rollback window là gì?

**Rollback window (khoảng quay lui)** là khoảng thời gian sau khi một release bắt đầu mà tổ chức vẫn cam kết có thể quay lại phiên bản ứng dụng hoặc tổ hợp release trước đó theo runbook đã định nghĩa.

Khoảng này cần bao gồm thời gian để:

- Phát hiện lỗi sau khi mở rộng traffic.
- Dừng promotion và quyết định rollback.
- Đưa traffic về stable hoặc triển khai lại artifact cũ.
- Khôi phục cấu hình, feature flag và worker tương thích.
- Xử lý request/job đang chạy và message còn tồn.
- Xác nhận dữ liệu mà code cũ cần vẫn còn và vẫn đọc được.

Rollback window không nhất thiết bằng thời gian quan sát Canary. Một Canary có thể ổn định trong 30 phút nhưng nhóm vận hành vẫn cần khả năng quay lui trong 24 giờ hoặc vài ngày nếu lỗi chỉ xuất hiện ở batch, đối soát hoặc chu kỳ nghiệp vụ muộn.

### 2.2. Những yếu tố quyết định độ dài

| Yếu tố | Câu hỏi cần trả lời | Ảnh hưởng đến rollback window |
|---|---|---|
| Thời gian phát hiện lỗi | Lỗi có thể xuất hiện sau bao lâu? | Lỗi trễ yêu cầu cửa sổ dài hơn |
| Thời gian rollout | Bao lâu để phát hành hết các instance/ring? | Trong lúc rollout vẫn có version cũ |
| Worker và batch | Job dài nhất chạy bao lâu? | Worker cũ có thể còn xử lý dữ liệu |
| Queue retention | Message cũ còn được replay trong bao lâu? | Consumer cũ có thể cần đọc payload/schema cũ |
| Client bên ngoài | Client cũ có thể gọi API trong bao lâu? | Contract cũ có thể còn được sử dụng |
| Replication lag | Replica/CDC có trễ bao lâu? | Không thể kết luận dữ liệu mới đã lan đầy đủ |
| Backup/restore | Cần bao lâu để phục hồi và xác minh? | Là yếu tố của kế hoạch khôi phục, không tự tạo khả năng rollback code |
| Approval/change window | Ai có thể quyết định và trong thời gian nào? | Cần giữ khả năng quay lui khi chưa có quyết định cuối |
| Chính sách artifact | Artifact cũ còn được phép triển khai lại bao lâu? | Không thể xóa schema cũ khi release cũ vẫn là phương án phục hồi |

Không cộng máy móc mọi khoảng thời gian. Hãy lập timeline thực tế, xác định các phụ thuộc có thể xảy ra nối tiếp và thêm biên an toàn phù hợp với mức độ quan trọng của dữ liệu.

### 2.3. Phân biệt rollback window và retention

- **Rollback window:** thời gian còn cam kết quay lại code/release cũ.
- **Data retention:** thời gian dữ liệu phải được lưu vì yêu cầu nghiệp vụ, kiểm toán hoặc pháp lý.
- **Cache TTL/queue retention:** thời gian entry/message có thể còn được đọc.
- **Compatibility window:** thời gian code hoặc consumer phải hỗ trợ schema cũ và mới.
- **Backup retention:** thời gian giữ bản sao lưu có thể phục hồi.

Các khoảng này liên quan nhưng không đồng nhất. Schema cũ có thể hết cần cho rollback ứng dụng nhưng dữ liệu cũ vẫn phải được giữ để kiểm toán. Ngược lại, backup còn tồn tại không có nghĩa code cũ có thể chạy an toàn trên schema hiện tại.

### 2.4. Xác định điểm bắt đầu và kết thúc

Ghi rõ trong release plan:

- Mốc bắt đầu: khi migration expand hoặc release đầu tiên được áp dụng.
- Mốc kết thúc dự kiến: khi đủ điều kiện đóng rollback window.
- Phiên bản stable cuối cùng còn được phép triển khai.
- Schema version hiện tại và schema version mà bản stable cần.
- Owner có quyền đóng cửa sổ rollback.
- Điều kiện gia hạn nếu có sự cố hoặc còn consumer cũ.

Không đóng rollback window chỉ vì dashboard không báo lỗi. Cần bằng chứng về version inventory, message backlog, batch, dữ liệu và khả năng khôi phục.

## 3. Expand-contract: mô hình thay đổi schema an toàn

### 3.1. Năm giai đoạn

Một thay đổi schema có thể chia thành năm giai đoạn:

1. **Expand:** thêm cấu trúc mới theo cách code cũ vẫn hoạt động.
2. **Migrate/backfill:** chuyển dữ liệu cũ sang cấu trúc mới, có checkpoint và đối soát.
3. **Switch:** chuyển reader/writer sang cấu trúc mới sau khi xác minh.
4. **Observe:** giữ schema cũ trong rollback window, theo dõi mọi phụ thuộc còn lại.
5. **Contract:** xóa cấu trúc cũ sau khi đã chứng minh không còn cần cho runtime hoặc rollback.

Sơ đồ:

```mermaid
flowchart TD
    A[Schema cũ + ứng dụng cũ] --> B[EXPAND: thêm cấu trúc mới]
    B --> C[Deploy code tương thích cả hai]
    C --> D[Backfill và đối soát]
    D --> E[SWITCH: chuyển đọc/ghi sang mới]
    E --> F[OBSERVE: giữ schema cũ trong rollback window]
    F --> G{Đủ điều kiện contract?}
    G -->|Chưa| H[Giữ schema cũ, tiếp tục quan sát]
    H --> F
    G -->|Đạt| I[CONTRACT: xóa schema cũ]
    I --> J[Theo dõi hậu migration]
```

Các bước này thường nằm trong nhiều release hoặc migration riêng. Không gộp expand và contract vào cùng một lần deploy nếu cần hỗ trợ coexistence hoặc rollback.

### 3.2. Vì sao cần code tương thích trung gian?

Code trung gian tạo cầu nối giữa schema cũ và mới. Nó có thể:

- Đọc được cả hai cột hoặc format.
- Ghi đồng thời hai nơi trong thời gian chuyển đổi, nếu có consistency rule.
- Đọc từ cột mới sau khi backfill hoàn tất.
- Giữ cột cũ được cập nhật cho phiên bản stable còn khả năng rollback.
- Tắt đường ghi cũ trước khi contract.

Code trung gian cần được kiểm thử với schema trước expand và schema sau expand. Nếu code chỉ chạy được khi cả hai cột đều có, nó không thể được triển khai trước migration expand.

### 3.3. Không xóa schema trong migration expand

Một migration expand nên chủ yếu thêm cấu trúc, không phá hợp đồng hiện tại:

- Thêm cột mới nullable hoặc có default phù hợp.
- Thêm bảng mới.
- Thêm index theo cách giảm lock nếu database hỗ trợ.
- Thêm constraint ở trạng thái chưa validate nếu phù hợp với engine.
- Thêm view/function mới trong khi giữ interface cũ.
- Thêm metadata/schema version cần cho code mới.

Tránh đổi tên hoặc drop cột cũ ngay khi thêm cột mới. Đổi tên trực tiếp thường phá code cũ đang chạy và làm rollback không còn đơn giản.

## 4. Ma trận tương thích ứng dụng và schema

Trước khi rollout, phải biết mỗi phiên bản ứng dụng có thể hoạt động trên mỗi trạng thái schema nào.

### 4.1. Ma trận cơ bản

| Ứng dụng | Schema cũ | Schema đã expand | Schema sau contract |
|---|---|---|---|
| App v1 | Hoạt động | Phải giữ tương thích | Có thể lỗi nếu cột/bảng cũ đã bị xóa |
| App bridge v1.5 | Hoạt động nếu code hỗ trợ | Đọc/ghi theo bridge logic | Phụ thuộc việc đã bỏ đường cũ |
| App v2 | Có thể không biết cấu trúc mới | Hoạt động sau migration/backfill | Hoạt động theo schema mới |
| Worker v1 | Có thể hoạt động | Phải kiểm tra message/schema và query | Có thể lỗi nếu còn dùng cấu trúc cũ |
| Worker v2 | Có thể cần schema expand | Hoạt động sau kiểm thử | Hoạt động theo contract mới |

Điền ma trận theo code thật. Không mặc định ứng dụng v1 có thể chạy trên schema đã expand nếu migration thêm constraint, đổi default hoặc trigger làm thay đổi hành vi.

### 4.2. Trạng thái tương thích phải được ghi rõ

Một release record nên trả lời:

- App v1 có chạy được sau migration expand không?
- App bridge có thể rollback về app v1 không?
- App v2 có thể chạy khi backfill chưa hoàn tất không?
- Worker cũ có đọc được dữ liệu do app mới ghi không?
- Sau khi contract, release nào còn có thể triển khai?
- Có cần rollback schema hay chỉ rollback code/config?

Nếu câu trả lời chưa rõ, chưa nên thực hiện bước contract.

### 4.3. Tách code rollback khỏi schema rollback

Rollback code thường là triển khai lại image/config cũ. Rollback schema có thể yêu cầu biến đổi dữ liệu ngược, khôi phục backup hoặc chạy migration bù.

Hai việc không tương đương:

- Rollback code không tự đưa database về schema cũ.
- Rollback schema không tự khôi phục các giá trị đã bị xóa hoặc ghi đè.
- Backup có thể phục hồi toàn bộ database về một thời điểm, nhưng có thể làm mất các giao dịch mới hơn nếu không có PITR/replay.
- Một migration drop column có thể không thể đảo ngược nếu dữ liệu trong cột không còn.

Vì vậy, thiết kế tốt ưu tiên schema expand có tính tương thích để rollback code không cần rollback database ngay lập tức.

## 5. Ví dụ: đổi cột full_name thành display_name

### 5.1. Trạng thái ban đầu

Bảng `customers` hiện có:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMP NOT NULL
);
```

Ứng dụng v1 đọc và ghi cột `full_name`. Mục tiêu là chuyển sang `display_name` để chuẩn hóa semantics và chuẩn bị hỗ trợ nhiều trường tên khác nhau.

Không nên thực hiện ngay:

```sql
ALTER TABLE customers RENAME COLUMN full_name TO display_name;
```

Đổi tên trực tiếp có thể làm mọi Pod v1 lỗi khi query `full_name`. Một rollback code v1 cũng sẽ thất bại vì cột cũ không còn.

### 5.2. Giai đoạn 1 — Expand

Thêm cột mới, giữ cột cũ:

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
```

Ở giai đoạn này:

- App v1 tiếp tục đọc/ghi `full_name`.
- App bridge được chuẩn bị để hiểu cả hai cột.
- Cột mới chưa được xem là đầy đủ dữ liệu.
- Chưa xóa hoặc đổi tên cột cũ.
- Kiểm tra lock, dung lượng và tác động của DDL trên database engine thực tế.

Nếu cần index hoặc constraint cho cột mới, tạo riêng theo cách phù hợp với engine và workload. Không áp constraint bắt buộc trước khi backfill dữ liệu hiện hữu.

### 5.3. Giai đoạn 2 — Deploy bridge code

Bridge code có thể đọc cột mới nếu có, nếu chưa thì fallback sang cột cũ. Khi ghi, trong giai đoạn chuyển đổi có thể duy trì cả hai cột:

```sql
UPDATE customers
SET full_name = :name,
    display_name = :name
WHERE id = :id;
```

Ví dụ trên chỉ minh họa một câu lệnh cùng transaction cho cùng database. Nếu dữ liệu được ghi qua nhiều hệ thống hoặc event, cần thiết kế outbox, retry, idempotency và reconciliation; hai thao tác ghi độc lập không tự động nguyên tử.

Bridge code phải được triển khai tới mọi instance có thể ghi dữ liệu trước khi bắt đầu backfill nếu cần bảo đảm các bản ghi mới không tạo ra khoảng trống.

### 5.4. Giai đoạn 3 — Backfill dữ liệu cũ

Chuyển dữ liệu từ `full_name` sang `display_name` theo batch:

```sql
UPDATE customers
SET display_name = full_name
WHERE display_name IS NULL;
```

Câu lệnh đơn giản này có thể cập nhật lượng dữ liệu lớn trong một transaction. Với bảng lớn, nên chia batch theo primary key hoặc range, commit từng phần và lưu checkpoint.

Ví dụ pseudocode:

```text
last_id = checkpoint.load("customers_display_name")

while true:
    rows = select_batch(
        where = "id > last_id",
        order_by = "id",
        limit = batch_size
    )

    if rows.empty:
        break

    for row in rows:
        if row.display_name is null:
            update_display_name_from_legacy(row.id, row.full_name)

    commit_batch()
    last_id = rows.last.id
    checkpoint.save(last_id)
    throttle_if_database_is_busy()
```

Cần xử lý ghi đồng thời. Nếu một customer được cập nhật tên trong lúc backfill, không để job ghi đè giá trị mới bằng giá trị cũ đã đọc trước đó. Có thể dùng conditional update, row version, timestamp hoặc transaction phù hợp.

### 5.5. Giai đoạn 4 — Đối soát

Sau backfill, xác nhận:

- Không còn bản ghi cần chuyển nhưng `display_name` vẫn null.
- Giá trị hai cột khớp theo quy tắc chuyển đổi.
- Các bản ghi mới được bridge code ghi đúng cả hai nơi.
- Không có lỗi/timeout hoặc lock contention tăng bất thường.
- Read replica và CDC đã bắt kịp.
- Query thực tế có thể đọc cột mới.
- Các consumer ngoài ứng dụng cũng đã được cập nhật.

Ví dụ truy vấn đếm dữ liệu còn thiếu:

```sql
SELECT COUNT(*) AS missing_display_name
FROM customers
WHERE display_name IS NULL;
```

Ví dụ so sánh dữ liệu, cần điều chỉnh biểu thức theo semantics thực tế:

```sql
SELECT COUNT(*) AS mismatch_count
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

Không dùng phép so sánh đơn giản nếu quá trình chuyển đổi có chuẩn hóa, trim, Unicode normalization hoặc quy tắc nghiệp vụ khác. Khi đó phải so sánh qua cùng một hàm chuyển đổi đã được kiểm thử.

### 5.6. Giai đoạn 5 — Switch reader và writer

Sau khi backfill và đối soát đạt:

1. Chuyển reader sang `display_name`.
2. Giữ fallback đọc `full_name` trong thời gian cần thiết nếu dữ liệu thiếu hoặc rollback vẫn yêu cầu.
3. Tiếp tục dual-write có kiểm soát để app v1 còn có thể đọc khi rollback.
4. Theo dõi query, error, null rate và business flow.
5. Chỉ dừng ghi `full_name` sau khi không còn app/worker cũ cần nó và rollback window đã được quyết định đóng.

### 5.7. Giai đoạn 6 — Contract

Sau khi đủ điều kiện, phát hành migration riêng để xóa cột cũ:

```sql
ALTER TABLE customers
DROP COLUMN full_name;
```

Đây là thao tác phá hủy dữ liệu trong cột cũ. Trước khi chạy phải có phê duyệt, backup/restore strategy, xác nhận không còn reader/writer cũ và đánh giá lock/replication impact.

Sau contract, app v1 không còn là phương án rollback hợp lệ nếu nó cần `full_name`. Muốn quay lại hành vi cũ có thể phải forward fix hoặc khôi phục dữ liệu/schema bằng một quy trình riêng.

## 6. Thiết kế backfill an toàn

### 6.1. Backfill phải idempotent

Job có thể bị dừng giữa chừng do deploy, node restart, timeout hoặc database failover. Khi chạy lại, nó không nên tạo dữ liệu sai hoặc ghi đè cập nhật mới.

Một job idempotent:

- Có thể chạy lại trên cùng batch mà không tạo duplicate.
- Chỉ cập nhật bản ghi còn thiếu hoặc chưa đạt version mục tiêu.
- Ghi checkpoint sau khi commit thành công.
- Có thể tiếp tục từ checkpoint gần nhất.
- Có thể xử lý một batch nhiều lần mà kết quả vẫn đúng.
- Có thể phát hiện và sửa các bản ghi đã xử lý nhưng sau đó thay đổi.

Không lưu checkpoint trước khi transaction batch commit. Nếu lưu checkpoint trước rồi process crash trước commit, lần chạy sau sẽ bỏ qua dữ liệu chưa cập nhật.

### 6.2. Không để backfill ghi đè cập nhật mới

Ví dụ:

1. Backfill đọc `full_name = "An"`.
2. Người dùng đổi tên thành "An Nguyen".
3. Ứng dụng bridge ghi cả `full_name` và `display_name` thành "An Nguyen".
4. Backfill cũ tiếp tục và ghi `display_name = "An"`.

Để tránh lost update, hãy thực hiện cập nhật có điều kiện:

```sql
UPDATE customers
SET display_name = full_name
WHERE id = :id
  AND display_name IS NULL;
```

Điều kiện cụ thể tùy mô hình. Có thể cần so sánh row version hoặc timestamp để chắc chắn nguồn chưa thay đổi kể từ lúc đọc.

### 6.3. Batch size và throttling

Không chọn batch size chỉ theo số hàng. Theo dõi:

- Lock duration và lock wait.
- Transaction log/WAL/binlog growth.
- Replication lag.
- Database CPU, IOPS và buffer/cache pressure.
- Query latency của ứng dụng.
- Deadlock và retry.
- Dung lượng disk tạm và backup.
- Tác động lên CDC/downstream consumer.

Có thể bắt đầu batch nhỏ, đo rồi tăng dần. Khi database có dấu hiệu quá tải, giảm tốc độ hoặc tạm dừng backfill.

### 6.4. Checkpoint và khả năng resume

Checkpoint nên ghi:

- Migration/job ID.
- Schema target version.
- Last processed key hoặc partition.
- Số bản ghi thành công/thất bại.
- Thời điểm commit cuối.
- Batch size và throttling state.
- Error sample có thể điều tra mà không lộ dữ liệu nhạy cảm.

Không dùng offset pagination trên bảng đang thay đổi nếu nó có thể bỏ sót hoặc xử lý lặp khó kiểm soát. Keyset pagination theo primary key ổn định thường dễ kiểm soát hơn.

### 6.5. Backfill và source of truth

Trước khi backfill, xác định cột/bảng nào là nguồn chân lý ở từng giai đoạn. Không backfill từ một replica có replication lag nếu có thể ghi dữ liệu cũ lên cấu trúc mới sau khi cập nhật mới hơn đã commit trên primary.

Nếu nguồn dữ liệu có thể thay đổi liên tục, cần kết hợp:

- Snapshot ban đầu.
- Change capture hoặc dual-write.
- Reconciliation cuối.
- Một điểm cutover rõ ràng để tránh khoảng trống giữa snapshot và thay đổi mới.

## 7. DDL, lock và đặc thù database engine

### 7.1. Migration nhỏ vẫn có thể gây lock lớn

Một câu lệnh ALTER có thể cần metadata lock hoặc table lock tùy database engine, phiên bản và loại thao tác. Thời gian lock có thể tăng nếu:

- Transaction dài đang giữ lock.
- Bảng lớn cần rewrite.
- Index build không online/concurrently.
- Có nhiều foreign key/constraint phụ thuộc.
- Replica hoặc CDC đang chậm.
- Workload production liên tục truy vấn bảng.

Không suy luận rằng câu lệnh ngắn sẽ chạy nhanh hoặc không gây gián đoạn. Hãy kiểm tra tài liệu engine/version và thử trên dữ liệu có quy mô tương tự.

### 7.2. Thêm constraint sau backfill

Một quy trình thường dùng là:

1. Thêm cột nullable.
2. Backfill dữ liệu.
3. Kiểm tra không còn null hoặc dữ liệu vi phạm.
4. Thêm constraint theo chế độ giảm tác động nếu engine hỗ trợ.
5. Validate constraint.
6. Chuyển code dựa trên constraint mới.
7. Chỉ sau đó mới xem xét bỏ cột cũ.

Cú pháp và mức lock khác nhau giữa PostgreSQL, MySQL, SQL Server và các dịch vụ managed. Ví dụ một số phiên bản PostgreSQL hỗ trợ thêm CHECK constraint ở trạng thái NOT VALID rồi VALIDATE riêng; điều này không đồng nghĩa mọi thao tác DDL đều không lock.

### 7.3. Index online/concurrently

Tạo index có thể tiêu tốn I/O, CPU và ảnh hưởng replication. Một số engine hỗ trợ tạo index online hoặc concurrently với giới hạn riêng. Chú ý:

- Không phải mọi migration framework cho phép chạy lệnh concurrently trong transaction.
- Index build có thể để lại index invalid khi thất bại.
- Tên index và migration state phải được kiểm tra trước khi retry.
- Query planner có thể chưa sử dụng index mới ngay như kỳ vọng.
- Drop index cũng có thể cần lock hoặc ảnh hưởng query plan.

### 7.4. Migration tool và transaction

Một số migration tool tự bọc mỗi migration trong transaction; một số DDL không được phép trong transaction hoặc có semantics khác. Tách migration theo mục đích:

- Expand DDL.
- Backfill job riêng.
- Constraint/index validation.
- Switch application behavior.
- Contract DDL.

Không để một migration khổng lồ vừa thêm cột, backfill hàng triệu dòng, đổi code path và drop cột cũ. Tách bước giúp checkpoint, quan sát và rollback rõ hơn.

## 8. Xác định khi nào rollback window thực sự kết thúc

### 8.1. Điều kiện về runtime

- Không còn Pod/instance chạy app version cũ.
- Không còn worker, cronjob, scheduled task hoặc batch cũ.
- Không còn consumer group đọc schema cũ.
- Không còn client nội bộ hoặc integration dùng query/contract cũ.
- Không còn artifact cũ được phép triển khai theo rollback policy.
- Release inventory và deployment controller xác nhận version set thực tế.

### 8.2. Điều kiện về dữ liệu

- Backfill hoàn tất và có checkpoint/report.
- Null/mismatch/duplicate được xử lý.
- Các writer mới cập nhật đúng cấu trúc mới.
- Không còn ghi vào cột/bảng cũ trong khoảng quan sát đã định nghĩa.
- Replication/CDC lag nằm trong ngưỡng.
- Backup/PITR đã được xác minh theo yêu cầu.
- Dữ liệu mới có thể được đọc bởi phiên bản stable cuối cùng.

### 8.3. Điều kiện về thời gian và nghiệp vụ

- Đã qua thời gian phát hiện lỗi trễ đã xác định.
- Các batch/job dài nhất đã hoàn thành ít nhất một chu kỳ phù hợp.
- Queue retention/replay không còn payload buộc phải dùng consumer cũ.
- Đối soát nghiệp vụ đạt.
- Chủ sở hữu dịch vụ và database phê duyệt đóng rollback window.
- Runbook sau contract và phương án forward recovery đã sẵn sàng.

### 8.4. Bằng chứng phải lưu

Một checklist không đủ nếu chỉ đánh dấu "done". Hãy lưu:

- Dashboard và truy vấn chứng minh không còn old read/write.
- Release inventory theo image digest.
- Worker/consumer inventory.
- Backfill report và reconciliation result.
- Migration ID, thời gian, người thực hiện và approval.
- Backup/PITR verification.
- DDL plan và kết quả thử trên môi trường tương đương.
- Quyết định đóng rollback window, owner và thời điểm.

Không dựa vào một metric duy nhất như "traffic v1 = 0". Một job cũ có thể không nhận traffic HTTP nhưng vẫn đọc database theo lịch.

## 9. Các loại thay đổi schema cần trì hoãn contract

| Thay đổi | Expand | Giai đoạn tương thích | Contract chỉ khi |
|---|---|---|---|
| Rename column | Thêm cột mới | Dual-read/write hoặc bridge | Không còn reader/writer cột cũ |
| Drop column | Đánh dấu deprecated, ngừng dùng | Giữ cột trong rollback window | Không còn query/consumer phụ thuộc |
| Split table | Tạo bảng mới và quan hệ mới | Backfill, dual-write/reconcile | Tất cả code dùng bảng mới |
| Merge table | Thêm cấu trúc đích | Copy và đối soát | Không còn reader cũ |
| Change enum | Thêm giá trị tương thích hoặc version hóa | Reader cũ/new được kiểm chứng | Không còn consumer không hiểu giá trị cũ/mới |
| Change data type | Thêm cột kiểu mới | Convert, validate và switch | Không còn code phụ thuộc kiểu cũ |
| Drop index | Xác định query không còn dùng | Quan sát query plan và tải | Không còn query cần index |
| Drop table | Chuyển read/write sang nơi mới | Giữ bảng cũ trong cửa sổ rollback | Không còn consumer, backup/retention đáp ứng |
| Remove stored procedure/view | Tạo interface mới | Duy trì interface cũ song song | Không còn caller cũ |

Với các thao tác xóa dữ liệu hoặc cấu trúc không thể tái tạo, yêu cầu bằng chứng và phê duyệt cao hơn thay đổi chỉ mang tính additive.

## 10. Rollback trước và sau contract

### 10.1. Trước contract

Trước khi schema cũ bị xóa, rollback thường có thể là:

1. Dừng promotion và traffic candidate.
2. Đưa traffic về stable.
3. Triển khai lại app image cũ.
4. Khôi phục feature flag/config revision.
5. Xác nhận app cũ đọc được schema hiện tại.
6. Kiểm tra dữ liệu được ghi trong thời gian candidate hoạt động.
7. Đối soát và phục hồi nếu có mismatch.

Nếu expand migration chỉ thêm cột/bảng và giữ schema cũ, thường không cần chạy migration ngược để rollback code. Đây là một lợi ích lớn của expand-contract.

### 10.2. Sau contract

Sau khi drop schema cũ, không giả định có thể triển khai lại app cũ.

Các lựa chọn:

- **Forward fix:** sửa code mới để hoạt động với schema hiện tại.
- **Compatibility adapter:** tạo view/column/table tương thích nếu có thể khôi phục semantics.
- **Restore/point-in-time recovery:** phục hồi dữ liệu hoặc schema từ backup/PITR, cân nhắc giao dịch phát sinh sau thời điểm backup.
- **Rebuild dữ liệu:** tái tạo từ source of truth hoặc event log nếu đầy đủ.
- **Compensation:** sửa trạng thái nghiệp vụ bằng giao dịch bù.
- **Controlled maintenance:** dừng ghi, phục hồi và đối soát theo quy trình.

Không dùng backup restore như một lệnh rollback nhanh nếu chưa biết sẽ mất giao dịch nào, ảnh hưởng replica/CDC ra sao và cần replay dữ liệu mới đến mức nào.

### 10.3. Quyết định theo khả năng đảo ngược

| Tình huống | Hành động ưu tiên |
|---|---|
| Code lỗi, schema cũ còn nguyên và tương thích | Rollback code |
| Code mới lỗi nhưng đã ghi dữ liệu mới, schema cũ vẫn còn | Dừng writer, đối soát, xác định rollback có đọc được dữ liệu không |
| Backfill chưa xong, dữ liệu cũ còn đầy đủ | Pause/resume hoặc rollback code bridge theo plan |
| Đã drop cột cũ nhưng có thể tái tạo chính xác | Forward compatibility migration hoặc rebuild có kiểm soát |
| Dữ liệu cũ đã mất và không tái tạo được | Incident/data recovery; không tuyên bố rollback schema đơn giản |
| Migration có tác dụng phụ không đảo ngược | Forward fix hoặc compensation |

## 11. Phối hợp với Rolling Update, Blue-Green và Canary

### 11.1. Rolling Update

Trong Rolling Update, old và new Pod cùng tồn tại. Trình tự an toàn thường là:

1. Expand schema để cả old/new code có thể chạy.
2. Deploy bridge version tương thích.
3. Backfill và xác minh.
4. Chuyển reader/writer theo giai đoạn.
5. Giữ schema cũ trong rollback window.
6. Contract bằng một release/migration riêng.

Nếu drop cột trước khi old Pod bị rút hoàn toàn, request có thể lỗi trong chính quá trình rollout.

### 11.2. Blue-Green

Blue và Green thường cùng kết nối tới database. Chuyển traffic sang Green không có nghĩa Blue không còn khả năng được dùng lại.

Cần:

- Schema expand trước khi Green phụ thuộc cấu trúc mới.
- Xác nhận Blue vẫn chạy được trong thời gian rollback.
- Kiểm tra dữ liệu do Green ghi có thể được Blue đọc không.
- Giữ schema cũ cho tới khi quyết định không quay lại Blue.
- Chỉ contract sau khi Blue bị loại khỏi phương án rollback và các consumer khác đã chuyển.

Blue-Green ở tầng ứng dụng không tự tạo database Blue-Green. Database dùng chung cần compatibility riêng.

### 11.3. Canary

Canary có thể ghi dữ liệu mới vào database dùng chung dù chỉ nhận một tỷ lệ nhỏ traffic. Nếu schema mới không tương thích với stable, 1% traffic vẫn có thể tạo dữ liệu khiến 99% stable lỗi.

Trước Canary:

- Expand schema.
- Đảm bảo stable có thể đọc dữ liệu candidate ghi hoặc candidate dùng namespace/cấu trúc riêng.
- Theo dõi write path và data correctness theo version.
- Có cách ngừng writer mới ngay khi pause/rollback.
- Không drop schema cũ khi Canary vừa đạt 100%; chờ rollback window và điều kiện contract.

### 11.4. Database migration không nên bị buộc vào một bước traffic switch

Traffic switch có thể đảo nhanh; dữ liệu thường không. Hãy tách migration có tính phá hủy khỏi thao tác chuyển traffic để có thể giữ code rollback mà không cần chạy DDL ngược trong lúc incident.

## 12. Ví dụ pipeline: giữ schema cũ qua rollback window

Pseudocode:

```text
release = load_release_manifest()

assert schema_expand_is_applied(release.schema_target)
assert old_app_compatible_with_expanded_schema()

deploy_bridge_version(release.bridge_image)
wait_until_all_required_instances_support_both_schemas()

run_backfill_with_checkpoints()
assert backfill_complete()
assert reconciliation_passed()

switch_reads_to_new_schema()
switch_writes_to_new_schema_with_compatibility()
observe_business_metrics()

if rollback_window_open:
    keep_old_schema()
    keep_old_reader_or_rollback_compatibility()

if no_old_readers_and_no_old_writers
   and all_consumers_support_new_schema
   and rollback_window_closed
   and data_checks_passed:
    approve_contract_migration()
    drop_old_schema()
else:
    block_contract()
```

Đây là pseudocode diễn giải policy. Pipeline thật cần có state persistence, retry an toàn, approval cho bước phá hủy và kiểm tra live inventory trước khi chạy contract.

### 12.1. Tách migration thành artifact riêng

Một release manifest có thể ghi:

```yaml
release:
  id: customer-display-name-r18
  application:
    bridge_image: registry.example.com/customer-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    target_image: registry.example.com/customer-api@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  database:
    current_schema: customer-v7
    expanded_schema: customer-v8
    contract_schema: customer-v9
  rollback:
    stable_image: registry.example.com/customer-api@sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc
    window: 72h
    requires_legacy_column: true
  gates:
    backfill_complete: true
    reconciliation_passed: true
    no_legacy_writes: false
    rollback_window_closed: false
```

Các digest và trạng thái chỉ là minh họa. Manifest cần được sinh từ artifact và trạng thái thực tế, không hard-code kết quả kiểm tra. Trường `no_legacy_writes` và `rollback_window_closed` phải được xác minh bằng telemetry/inventory và approval tương ứng.

## 13. Monitoring và cảnh báo trong rollback window

Theo dõi ở cả application và database:

| Tín hiệu | Vì sao cần |
|---|---|
| Query tới cột/bảng cũ | Phát hiện reader còn phụ thuộc |
| Write vào cột/bảng cũ | Phát hiện writer chưa được chuyển |
| Null rate ở cột mới | Phát hiện backfill hoặc dual-write thiếu |
| Mismatch giữa cũ và mới | Xác nhận correctness |
| Backfill progress/checkpoint | Biết job còn bao nhiêu dữ liệu |
| Lock wait/deadlock | Phát hiện migration ảnh hưởng workload |
| Replication/CDC lag | Biết dữ liệu đã lan tới consumer/replica chưa |
| Consumer lag/DLQ | Phát hiện worker chưa hiểu schema/message |
| App version inventory | Phát hiện instance cũ còn chạy |
| Migration duration/error | Theo dõi DDL/backfill |
| Restore/PITR readiness | Xác nhận có phương án phục hồi |
| Business reconciliation | Xác nhận nghiệp vụ cuối cùng đúng |

Một số database không cung cấp metric đơn giản để biết query nào đọc một cột cụ thể. Có thể cần query audit, application instrumentation, query logs, dependency scan hoặc thời gian quan sát sau khi đã deploy code không còn tham chiếu cột cũ.

Không xem "không thấy query trong 5 phút" là bằng chứng đủ nếu job chạy theo ngày hoặc tháng. Thời gian quan sát phải bao phủ chu kỳ sử dụng liên quan.

## 14. Runbook đóng rollback window và thực hiện contract

### Trước khi đóng rollback window

1. Xác nhận release stable cuối cùng và image digest.
2. Kiểm tra mọi Deployment, StatefulSet, worker, CronJob và external consumer.
3. Kiểm tra queue retention, replay policy và batch schedule.
4. Xác nhận app/worker cũ không còn đọc hoặc ghi schema cũ.
5. Xác nhận backfill hoàn tất và reconciliation đạt.
6. Kiểm tra replication/CDC lag và trạng thái replica.
7. Xác nhận dữ liệu mới có thể được stable version cuối cùng đọc.
8. Kiểm tra backup/PITR và thử restore theo mức yêu cầu.
9. Xác nhận không còn incident hoặc metric chưa giải thích.
10. Nhận approval từ owner dịch vụ, database và release.

### Khi chạy contract

1. Dùng migration riêng có ID và checksum.
2. Kiểm tra DDL plan, lock và timeout.
3. Chạy trong change window phù hợp nếu cần.
4. Theo dõi lock wait, query latency, replication và error.
5. Dừng nếu vượt ngưỡng hoặc phát hiện consumer cũ.
6. Ghi lại kết quả, thời gian, actor và schema version.
7. Xác minh ứng dụng mới hoạt động sau khi schema cũ bị xóa.

### Sau contract

- Cập nhật release inventory và schema version.
- Đánh dấu artifact cũ không còn là rollback target.
- Dọn code compatibility cũ trong release riêng nếu chưa được dọn.
- Theo dõi query/error và business metrics.
- Lưu bằng chứng migration, approval và backup.
- Cập nhật runbook phục hồi theo schema mới.

## 15. Những lỗi thường gặp

1. **Drop column ngay sau khi deploy code mới.** Old Pod/worker hoặc rollback vẫn có thể cần cột; trì hoãn contract.
2. **Coi 100% traffic mới là hết rollback window.** Batch, queue, external client và lỗi trễ có thể còn phụ thuộc.
3. **Rename column trực tiếp.** Code cũ lỗi ngay; dùng add-new/copy/switch/drop-later.
4. **Backfill một transaction khổng lồ.** Tăng lock, WAL/binlog và replication lag; chia batch, checkpoint, throttle.
5. **Backfill không idempotent.** Job retry tạo dữ liệu sai hoặc duplicate; thiết kế điều kiện cập nhật và resume.
6. **Backfill ghi đè update mới.** Dữ liệu vừa cập nhật bị thay bằng snapshot cũ; dùng conditional update/version check.
7. **Dual-write không có consistency strategy.** Một bên thành công, một bên thất bại; dùng transaction/outbox/reconciliation phù hợp.
8. **Chỉ kiểm tra null count.** Giá trị có thể không null nhưng sai semantics; kiểm tra mismatch và business invariants.
9. **Không tính worker/queue.** Message cũ có thể được replay sau khi contract; tính queue retention và consumer inventory.
10. **Rollback code nhưng quên dữ liệu đã ghi.** App cũ có thể đọc schema nhưng hiểu sai nội dung; xác minh data compatibility.
11. **Giả định backup đồng nghĩa rollback tức thời.** Restore có thể mất giao dịch mới và cần replay; diễn tập PITR.
12. **Gộp expand và contract vào một migration.** Không có thời gian coexistence; tách migration.
13. **Không đánh giá DDL lock.** ALTER/DROP có thể gây gián đoạn; kiểm tra engine/version và workload.
14. **Không có owner phê duyệt contract.** Bước phá hủy chạy tự động khi điều kiện chưa đạt; yêu cầu approval và evidence.
15. **Xóa code cũ trước khi đóng rollback window.** Có schema nhưng không còn code bridge để phục hồi; giữ artifact tương thích.
16. **Không cập nhật runbook sau contract.** Đội trực vẫn triển khai image cũ và gây incident; cập nhật rollback target.

## 16. Checklist quyết định có thể xóa schema cũ hay chưa

| Câu hỏi | Điều kiện đạt |
|---|---|
| Có còn instance chạy code cũ? | Không còn theo live inventory |
| Có còn worker/CronJob cũ? | Không còn job hoặc consumer dùng schema cũ |
| Có còn message cần consumer cũ? | Queue/replay window đã được xử lý |
| Backfill đã xong? | Checkpoint hoàn tất, không có batch lỗi chưa xử lý |
| Dữ liệu đã đối soát? | Null/mismatch/business invariants đạt |
| Có còn old writer? | Không có write vào cấu trúc cũ trong chu kỳ đủ dài |
| Có còn old reader? | Query/audit/instrumentation không còn phụ thuộc |
| Stable rollback target có cần schema cũ? | Rollback window đã chính thức đóng |
| Replica/CDC đã bắt kịp? | Lag nằm trong giới hạn và consumer tương thích |
| Backup/PITR đã kiểm chứng? | Restore path và replay được xác nhận |
| DDL đã đánh giá? | Lock, duration, replication và resource budget rõ |
| Có approval? | Owner service/database/release đồng ý |
| Có phương án sau contract? | Forward fix/restore/rebuild đã được xác định |

Nếu bất kỳ điều kiện quan trọng nào chưa đạt hoặc chưa có bằng chứng, giữ schema cũ và tiếp tục quan sát. Chi phí giữ một cột thêm trong thời gian ngắn thường thấp hơn rủi ro mất khả năng rollback hoặc làm hỏng dữ liệu production.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao không nên xóa cột cũ ngay sau khi 100% traffic đã chuyển sang code mới?

*Gợi ý trả lời:* Có thể còn worker, batch, client hoặc release cũ cần cột đó; lỗi trễ có thể xuất hiện sau traffic switch. Rollback window phải kết thúc và mọi dependency phải được xác minh trước contract.

**Câu 2.** Expand-contract gồm những bước chính nào?

*Gợi ý trả lời:* Expand cấu trúc mới; migrate/backfill; switch reader/writer; observe trong rollback window; contract xóa cấu trúc cũ khi đủ điều kiện.

**Câu 3.** Vì sao rollback code không đồng nghĩa rollback database?

*Gợi ý trả lời:* Code rollback chỉ đổi binary/config. Dữ liệu/schema có thể đã thay đổi hoặc mất; cần bảo đảm schema còn tương thích hoặc có kế hoạch phục hồi/forward fix.

**Câu 4.** App mới đã đọc cột mới, nhưng app cũ vẫn có thể được triển khai lại. Có thể dừng ghi cột cũ không?

*Gợi ý trả lời:* Chỉ khi đã quyết định không còn rollback về app cũ hoặc có cách tái tạo dữ liệu cũ chính xác. Nếu rollback target còn cần cột cũ, phải giữ dữ liệu tương thích.

**Câu 5.** Vì sao backfill cần checkpoint và idempotency?

*Gợi ý trả lời:* Job có thể dừng giữa chừng và cần chạy lại mà không bỏ sót, duplicate hoặc ghi đè dữ liệu mới. Checkpoint phải được lưu sau commit.

**Câu 6.** Có thể dùng thời gian không thấy old query trong vài phút làm điều kiện drop không?

*Gợi ý trả lời:* Không nếu còn batch/job định kỳ hoặc consumer ít hoạt động. Cửa sổ quan sát phải bao phủ chu kỳ sử dụng và có thêm inventory/telemetry.

**Câu 7.** Sau khi đã drop cột cũ, phát hiện code mới lỗi nghiêm trọng. Có nên triển khai ngay app cũ?

*Gợi ý trả lời:* Không nếu app cũ cần cột đã bị xóa. Cần forward fix, adapter, rebuild hoặc restore/PITR theo kế hoạch; đánh giá tác động giao dịch phát sinh sau backup.

**Câu 8.** Canary chỉ nhận 1% traffic nhưng vẫn có thể gây lỗi cho toàn hệ thống database như thế nào?

*Gợi ý trả lời:* Canary có thể ghi schema/data không tương thích vào bảng dùng chung hoặc tạo lock/DDL/backfill tải lớn. Tỷ lệ traffic không giới hạn tác động của migration dùng chung.

## Kết luận

Trì hoãn xóa schema cũ là một phần thiết yếu của triển khai an toàn khi ứng dụng, worker và consumer có thể chạy lệch phiên bản. Hãy dùng **expand-contract**, giữ code tương thích trong thời gian chuyển đổi, backfill theo batch có checkpoint, đối soát dữ liệu và theo dõi mọi reader/writer còn dùng cấu trúc cũ.

Chỉ thực hiện contract sau khi rollback window đã chính thức đóng, version inventory không còn phụ thuộc cũ, queue/batch đã qua chu kỳ cần thiết, dữ liệu mới đạt kiểm tra và phương án phục hồi đã được xác minh. Sau khi xóa schema cũ, hãy coi đó là một ranh giới thay đổi khả năng rollback: nếu code cũ không còn chạy được, phục hồi phải theo forward fix, adapter, rebuild hoặc restore có kiểm soát.

