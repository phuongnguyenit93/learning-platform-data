# Thiết kế phát hành từng phần, shadow run và so sánh kết quả

Trong chương **CI và triển khai** của module **DATA_ENGINEERING**, mục tiêu của phát hành không chỉ là đưa phiên bản mã mới lên production. Với kho dữ liệu, lakehouse và pipeline batch/streaming, một job có thể chạy thành công về mặt kỹ thuật nhưng vẫn làm sai số liệu, mất bản ghi, tạo trùng dữ liệu hoặc gây chậm trễ báo cáo. Vì vậy, phiên bản mới cần được **thử trên cùng điều kiện dữ liệu**, so sánh với phiên bản đáng tin cậy và **tăng phạm vi ảnh hưởng có kiểm soát** trước khi thay thế hoàn toàn.

Bài này tập trung vào ba kỹ thuật liên kết chặt chẽ:

1. **Phát hành từng phần (*progressive delivery*):** triển khai theo các giai đoạn, chỉ mở rộng khi đạt ngưỡng chất lượng và vận hành.
2. **Shadow run:** cho phiên bản mới chạy song song trên dữ liệu tương đương nhưng cô lập đầu ra/hiệu ứng phụ, chưa phục vụ consumer production.
3. **So sánh kết quả (*output reconciliation*):** đối chiếu bản ghi, số tổng hợp, schema, độ trễ và trạng thái hệ thống giữa baseline và candidate để quyết định go/no-go.

Nội dung áp dụng cho Spark, dbt, Airflow hoặc nền tảng điều phối tương đương trong kiến trúc batch, lakehouse và streaming. Các ngưỡng và thời điểm trong bài là **giả định minh họa**; trước khi áp dụng cần xác nhận với chủ sở hữu dữ liệu, SLA, hợp đồng dữ liệu và kiến trúc đang chạy.

**Kết quả học tập:** người học có thể thiết kế luồng shadow không tác động production; chọn tập dữ liệu và thời điểm so sánh đúng; cài đặt các phép đối soát và ngưỡng chặn; thiết kế canary/rollback cho pipeline có trạng thái; giải thích vì sao chỉ so sánh row count hoặc chỉ nhìn job “SUCCESS” là chưa đủ.

## 1. Phân biệt các chiến lược phát hành

| Cách phát hành | Cách hoạt động | Lợi ích | Rủi ro/điểm cần lưu ý |
| --- | --- | --- | --- |
| **Big-bang** | Chuyển tất cả traffic/job sang bản mới một lần | Đơn giản về định tuyến | Blast radius lớn; phát hiện sai dữ liệu thường muộn |
| **Blue/green** | Có môi trường A/B, kiểm thử B rồi chuyển traffic/consumer | Chuyển tương đối nhanh, có đường lui nếu tương thích | Dữ liệu và trạng thái B có thể chưa đồng bộ; chi phí cao |
| **Shadow run** | Bản mới đọc bản sao hoặc cùng nguồn; ghi **đích tách biệt** | Kiểm chứng bằng dữ liệu gần production mà chưa ảnh hưởng đầu ra chính | Phải xử lý dữ liệu giống nhau, quyền riêng tư và hiệu ứng phụ |
| **Canary** | Một tỷ lệ cố định được **phục vụ thực tế** bởi bản mới | Đo hành vi production theo từng nhóm nhỏ | Một số dữ liệu thật bị ảnh hưởng; cần guardrail và rollback |
| **Phát hành theo partition/batch** | Chuyển theo ngày/partition/dataset hoặc DAG cụ thể | Phù hợp batch và lakehouse, dễ đối soát phạm vi | Không được gây lệch dữ liệu chéo giữa partition |
| **Feature flag** | Cho phép bật/tắt logic theo dataset/tenant/cohort | Tách deploy khỏi enable; hỗ trợ tắt nhanh | Flag không đảo ngược dữ liệu đã ghi sai |

**Điểm phân biệt chính:** shadow nhận dữ liệu thực hoặc tương đương để tính kết quả **nhưng không công bố đầu ra mới cho production**; canary cho một phần consumer/đơn vị dữ liệu dùng kết quả **thực** của bản mới. Không gọi một pipeline đang ghi đè bảng production là “shadow” chỉ vì dashboard chưa trỏ vào nó.

Một trình tự tương đối an toàn:

```mermaid
flowchart LR
    C["PR + kiểm thử CI"] --> B["Build artifact bất biến"]
    B --> S["Staging: fixture + contract tests"]
    S --> H["Shadow: chạy song song, cô lập"]
    H --> G{"Đối soát / Go-No Go"}
    G -- "Chưa đạt" --> R["Sửa lỗi / chạy shadow lại"]
    R --> H
    G -- "Đạt" --> K["Canary phạm vi nhỏ"]
    K --> M{"Guardrails / SLA"}
    M -- "Đạt" --> E["Mở rộng 5% → 25% → 100%"]
    M -- "Lỗi" --> X["Dừng mở rộng / rollback"]
    E --> O["Ổn định / decommission bản cũ"]
```

Không phải hệ thống nào cũng phù hợp với mọi chiến lược. Batch có thể canary theo partition hoặc một nhóm dataset; streaming có thể canary theo tenant/khóa nghiệp vụ ổn định hoặc consumer riêng. Việc định tuyến phải giữ nguyên các bất biến nghiệp vụ (ví dụ toàn bộ sự kiện một đơn hàng đi cùng một phiên bản xử lý).

## 2. Định nghĩa phạm vi so sánh trước khi chạy shadow

Một phép so sánh chỉ có giá trị khi biết **đang so sánh cùng những gì**. Trước khi chạy hai phiên bản, ghi một *comparison contract* cho thí nghiệm:

| Trường cần chốt | Ví dụ minh họa |
| --- | --- |
| Baseline/candidate | `orders-transform:v1` so với `orders-transform:v2` |
| Commit và artifact | Commit SHA, Docker/OCI image digest, version dbt/Spark |
| Tập input | Snapshot/batch ID; Kafka topic/partition-offset hoặc danh sách file và checksum |
| Phạm vi nghiệp vụ | Đơn hàng trạng thái hoàn tất, đơn vị VND, múi giờ UTC |
| Ranh giới thời gian | `event_time` trong cửa sổ đã định; watermark/cutoff giống nhau |
| Khóa đối chiếu | `order_id` duy nhất; với event dùng `event_id` hoặc composite key |
| Schema cần so | ID, trạng thái, tiền, thời gian hiệu lực; có mapping nếu đổi schema |
| Quy tắc tương đương | So sánh chính xác, sai số cho phép, trường không quyết định |
| Đích ghi | `prod.silver_orders` (v1), `shadow.silver_orders_v2` (v2) |
| Tiêu chí đạt/dừng | Không mất khóa, số tiền đúng, độ trễ/chi phí trong ngưỡng |
| Owner và thời hạn | Người duyệt, thời điểm đánh giá, cách giải thích sai khác |

**Input parity:** cả hai phiên bản phải đọc cùng snapshot hoặc cùng tập event. Nếu v1 đọc 10.000 event còn v2 đọc 10.200 event đến muộn thì row count khác không chứng minh v2 sai. Đối với Spark Structured Streaming, phải xác định rõ thời điểm chụp offset cho từng partition, checkpoint, watermark và cách loại dữ liệu chưa hoàn tất cửa sổ.

**State parity:** với job dùng state, bản mới cần trạng thái khởi đầu tương thích hoặc quá trình khôi phục/rebuild theo cùng dữ liệu lịch sử. Hai cửa sổ input giống nhau vẫn có thể cho kết quả khác vì một bên giữ state từ hôm trước và bên kia chạy từ đầu.

**Environment parity:** cùng logic cấu hình nghiệp vụ, timezone, phiên bản thư viện/connector phù hợp, quyền đọc và schema đầu vào. Không nhất thiết cùng mức tài nguyên vật lý, nhưng phải ghi rõ khác biệt để diễn giải performance.

**Determinism:** nếu xử lý dùng `current_timestamp()`, `random()`, sinh UUID không ổn định hoặc đọc bảng tham chiếu đang thay đổi, cần cố định clock/seed/snapshot tham chiếu khi có thể hoặc tách trường không quyết định khỏi so sánh. Không loại trường quan trọng chỉ để “làm đẹp” kết quả.

### 2.1. So sánh thế nào nếu có thay đổi nghiệp vụ có chủ đích?

Không phải mọi sai khác đều là lỗi. Ví dụ phiên bản v2 sửa quy tắc làm tròn và dự kiến có 12 đơn hàng chênh đúng 1 VND. Khi đó:

- Ghi **đề xuất thay đổi ngữ nghĩa** và ví dụ đầu vào/đầu ra được duyệt trước khi chạy.
- Chỉ cho phép chênh lệch thuộc danh sách quy tắc và phạm vi đã phê duyệt.
- So sánh thêm các bất biến không đổi: số lượng đơn, tính duy nhất khóa, quan hệ tham chiếu, tổng doanh thu theo chính sách mới.
- Đánh giá tác động downstream qua lineage; các consumer cần đồng ý hợp đồng dữ liệu mới nếu ngữ nghĩa thay đổi.
- Ghi lý do và bằng chứng chấp nhận cho từng nhóm khác biệt. Không tự động đặt tolerance quá rộng để xóa mọi cảnh báo.

## 3. Kiến trúc shadow run không gây hiệu ứng phụ

```mermaid
flowchart LR
    IN["Nguồn: snapshot / Kafka / CDC"] --> SPLIT["Input manifest + watermark/offset"]
    SPLIT --> OLD["Pipeline v1 (baseline)"]
    SPLIT --> NEW["Pipeline v2 (shadow)"]
    OLD --> P["Production trusted<br/>silver/gold"]
    NEW --> Q["Shadow namespace<br/>cô lập, TTL, không serving"]
    P --> COMP["Bộ đối soát"]
    Q --> COMP
    COMP --> REPORT["Báo cáo diff + metrics + owner"]
    REPORT --> DEC{"Promotion gate"}
    DEC -->|PASS| CAN["Canary release"]
    DEC -->|FAIL| FIX["Dừng, điều tra, chạy lại"]
```

### 3.1. Những thứ phải cô lập

1. **Namespace và bảng:** dùng schema/catalog/bucket riêng; cấm quyền `DROP/OVERWRITE` lên bảng production từ danh tính shadow.
2. **Hiệu ứng phụ:** không gửi email, thanh toán, webhook, cập nhật CRM, phát lại message vào topic production hoặc ghi feature phục vụ real-time. Dùng mock/no-op sink hoặc đích shadow kiểm soát.
3. **State/checkpoint:** streaming v2 phải có checkpoint và consumer group riêng; không tái sử dụng checkpoint production nếu không có kế hoạch migration được kiểm chứng.
4. **Secret và danh tính:** cấp quyền chỉ đọc nguồn và chỉ ghi không gian shadow, áp dụng encryption, audit, hạn lưu. Shadow vẫn xử lý dữ liệu có thể nhạy cảm.
5. **Resource quota:** shadow tiêu tốn CPU, RAM, shuffle, băng thông và số truy vấn; phải đặt hạn mức để không làm suy giảm production.
6. **Data lifecycle:** bảng/tệp shadow có TTL và bước dọn sau thử nghiệm, kể cả snapshot, artifact, dead-letter queue và log.
7. **Tín hiệu vận hành:** gắn nhãn `environment=shadow` để metric của thử nghiệm không trộn với SLA production; cảnh báo riêng khi shadow lỗi.

Có thể cho bản mới đọc dữ liệu production theo quyền chỉ đọc. Nhưng với sự kiện đến từ API hoặc CDC, **đọc hai lần** có thể không tương đương với replay cùng dữ liệu; cần thiết kế cơ chế nhân bản an toàn, snapshot hoặc stream fan-out duy trì metadata nguồn.

### 3.2. Shadow đối với batch

Mẫu thực hiện:

1. Chốt `batch_id` và danh sách file + checksum hoặc ID snapshot bảng nguồn.
2. Chạy pipeline v1 và v2 trên cùng input, cùng bộ bảng tham chiếu hoặc snapshot đã khóa.
3. Ghi kết quả v1 vào baseline snapshot đã xác nhận; v2 vào schema shadow độc lập.
4. Đối soát row-level, aggregate, schema và chất lượng, sau đó đo runtime/cost.
5. Lưu `comparison_run_id`, manifest, kết quả và quyết định.
6. Chỉ sau khi đạt mới bật phát hành theo partition/nhóm workload.

Với dbt, có thể dùng target schema khác trong `profiles.yml` và các macro naming được kiểm soát để tạo bảng thử. **Kiểm tra kỹ mọi source, hook, pre-hook/post-hook, macro, grant và thao tác side effect**: chỉ đổi target chưa chắc khiến toàn bộ SQL không đụng vào production.

### 3.3. Shadow đối với streaming

Luồng streaming mới có thể subscribe cùng topic qua **consumer group độc lập** hoặc đọc replay từ log đã lưu. Cần:

- Chốt start offset hoặc input snapshot; ghi partition offsets và event-time cutoff.
- Tách checkpoint, state store, transaction ID/producer ID và sink của bản shadow.
- Chờ các cửa sổ event-time **đóng theo watermark** trước khi kết luận; nếu không, kết quả có thể còn biến động.
- Kiểm tra dữ liệu đến muộn, sự kiện cập nhật/xóa qua CDC, duplicates, out-of-order và restart.
- Với job aggregate trạng thái, dựng state đủ lịch sử hoặc thực hiện warm-up; không so kết quả của v2 mới khởi động với v1 đã có state nhiều ngày.
- Khi shadow chạy trên Kafka, xác minh retention topic đủ dài để thử replay; nếu không phải tạo dataset lưu trữ có quyền phù hợp.

**Chưa xác minh được parity đầu vào hoặc trạng thái thì kết quả khác biệt được đánh dấu `INCONCLUSIVE`, không tự kết luận v2 hỏng hay tốt.**

## 4. Các lớp kiểm thử trong CI/CD trước khi shadow

Shadow run là một gate quan trọng, **không thay thế CI**. Một pipeline phát hành nên tách các kiểm tra chi phí thấp/chạy nhanh và kiểm tra với dữ liệu có đại diện:

| Gate | Nội dung | Điều kiện chặn |
| --- | --- | --- |
| Lint/schema | SQL/Python style, parse, schema config và secrets scanning | Build lỗi, secret lộ, cấu hình nguy hiểm |
| Unit tests | Hàm transform, timezone, rounding, null, duplicate | Logic không đạt expected values |
| Dependency/build | Lockfile, adapter/connector runtime, image digest | Artifact khác phiên bản được phê duyệt |
| Contract tests | Cột/kiểu/nullability, unique key, compatibility | Breaking change chưa có migration |
| Integration | Đọc nguồn/ghi sink giả lập, quyền, Spark/dbt connection | Không kết nối hoặc ghi ngoài phạm vi |
| Data quality | Row count, uniqueness, accepted/rejected, referential, freshness | Vi phạm tiêu chí nghiệp vụ |
| Shadow reconciliation | Chạy hai phiên bản cùng input, kiểm tra sai khác | Mất bản ghi, lệch metric ngoài ngưỡng |
| Canary health | SLA, latency, backlog, error rate trên phần traffic thực | Tăng lỗi hoặc sai dữ liệu sau chuyển |

Một cấu trúc job CI/CD mang tính **khái niệm**:

```yaml
# Pseudocode YAML, không phụ thuộc cú pháp một CI provider cụ thể.
stages:
  - validate_source_and_config
  - unit_and_contract_tests
  - build_immutable_artifact
  - integration_test
  - shadow_run
  - compare_outputs
  - approve_promotion
  - deploy_canary
  - monitor_and_expand

promotion_policy:
  require_all_checks: true
  require_data_owner_approval_for_semantic_change: true
  stop_on_unexplained_diff: true
```

**Artifact promotion:** build image/wheel/JAR một lần, lưu commit + digest, dùng **cùng artifact** cho staging, shadow và canary (khác cấu hình an toàn theo môi trường). Nếu build lại từ tag trôi ở production, một kết quả shadow “PASS” không còn chứng minh chính bản được phát hành có cùng mã/dependency.

**Migration:** nếu v2 đổi schema/partition/table format, áp dụng tư duy `expand → migrate → contract`: mở rộng tương thích, chuyển consumer, đối soát, sau đó mới thu hồi cột/phiên bản cũ. Không dùng canary để thử một migration phá vỡ schema trên bảng đang phục vụ tất cả user.

## 5. So sánh dữ liệu: nhiều mức bằng chứng

### 5.1. Bộ kiểm tra tối thiểu

| Cấp | Kiểm tra | Ví dụ rủi ro được phát hiện |
| --- | --- | --- |
| Cấu trúc | Cột, type, nullability, primary/business key, partition | Thiếu trường, đổi đơn vị |
| Input parity | Tập file, row count nguồn, offset, event-time window | Hai bản chạy trên dữ liệu khác nhau |
| Row-level | Missing/extra keys, giá trị khác nhau, duplicate keys | Mất đơn, ghi trùng, sai tiền |
| Aggregate | Tổng tiền, số đơn, min/max, theo ngày/loại khách | Lệch metric trong một phân khúc |
| Invariant | Uniqueness, null rate, relation, giá trị miền cho phép | Dữ liệu “đủ dòng” nhưng sai logic |
| Freshness và latency | Độ trễ end-to-end, event lag, p95/p99 runtime | Đúng nhưng đến quá muộn |
| Khả năng khôi phục | Replay, backfill, restart, idempotency | Không tương thích checkpoint, ghi trùng sau retry |
| Chi phí/vận hành | CPU, shuffle, bytes scanned, storage cost | Bản mới quá tốn chi phí hoặc gây nghẽn |

Không kiểm tra trùng khóa trước khi chạy `FULL OUTER JOIN` vì nếu cả hai bảng chứa nhiều dòng trên một khóa, kết quả join có thể nhân bản và tạo sai lệch giả. Thực hiện uniqueness/not-null trước, rồi mới so từng dòng.

### 5.2. Ví dụ SQL: phát hiện bản ghi thiếu/thừa và sai giá trị

Giả sử `baseline.orders_v1` và `shadow.orders_v2` lưu **cùng một batch đã hoàn tất**; mỗi bảng có đúng một hàng theo `order_id` khác null, số tiền `amount_vnd` nguyên và `status`. Để dễ hiểu, ví dụ dùng cú pháp SQL phổ biến; dấu trích dẫn bảng/cú pháp cụ thể có thể khác engine.

```sql
-- Bước 1: hai kiểm tra tiền đề phải cho 0 lỗi.
SELECT order_id, COUNT(*) AS n
FROM baseline.orders_v1
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) <> 1;

SELECT order_id, COUNT(*) AS n
FROM shadow.orders_v2
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) <> 1;

-- Bước 2: chỉ so sánh khi đã xác nhận khóa duy nhất, không null.
WITH diff AS (
  SELECT
    COALESCE(o.order_id, n.order_id) AS order_id,
    CASE
      WHEN o.order_id IS NULL THEN 'NEW_ONLY'
      WHEN n.order_id IS NULL THEN 'OLD_ONLY'
      WHEN (
        o.amount_vnd = n.amount_vnd
        AND o.status = n.status
      ) THEN 'MATCH'
      ELSE 'VALUE_DIFFERENT'
    END AS diff_type
  FROM baseline.orders_v1 AS o
  FULL OUTER JOIN shadow.orders_v2 AS n
    ON o.order_id = n.order_id
)
SELECT diff_type, COUNT(*) AS rows_count
FROM diff
GROUP BY diff_type
ORDER BY diff_type;
```

Các giả định trên yêu cầu `amount_vnd` và `status` **không null** (đã được contract kiểm chứng). Nếu trường so sánh có thể null, cần logic so sánh *null-safe* (ví dụ `IS NOT DISTINCT FROM` khi engine hỗ trợ) để `NULL` ở hai phía được xem là bằng nhau; không dùng so sánh `=` đơn thuần rồi mặc định ba-valued SQL logic là đúng. Mặt khác, phải chuẩn hóa kiểu, múi giờ, đơn vị tiền và format trước khi so sánh.

Cũng cần đối chiếu những bản ghi chỉ có trong một bên theo business key phù hợp. Nếu v2 cố ý tách một hàng thành nhiều hàng, phải chuẩn hóa về cùng **grain** nghiệp vụ trước khi đối chiếu; đừng ép so hàng-hàng với hai mô hình khác hạt dữ liệu.

### 5.3. Ví dụ SQL: tổng hợp theo cùng cửa sổ

```sql
-- Hai truy vấn này chạy trên cùng input batch/cutoff và cùng grain.
SELECT
  DATE(order_completed_at) AS business_date,
  COUNT(*) AS order_count,
  SUM(amount_vnd) AS revenue_vnd
FROM baseline.orders_v1
GROUP BY DATE(order_completed_at);

SELECT
  DATE(order_completed_at) AS business_date,
  COUNT(*) AS order_count,
  SUM(amount_vnd) AS revenue_vnd
FROM shadow.orders_v2
GROUP BY DATE(order_completed_at);
```

Ở đây `DATE(timestamp)` và timezone cần được làm rõ; trong production phải chuyển `order_completed_at` sang timezone nghiệp vụ thống nhất trước khi nhóm ngày. Đối chiếu theo nhiều chiều khi cần: ngày, loại giao dịch, vùng, nguồn hoặc trạng thái. **Tổng toàn hệ thống bằng nhau không bảo đảm từng ngày hoặc từng khách hàng bằng nhau**: một thay đổi có thể làm tiền chuyển từ ngày A sang ngày B mà tổng vẫn không đổi.

### 5.4. Tolerance: chỉ dùng khi có lý do

Với số tiền VND được lưu dạng số nguyên, hợp đồng có thể yêu cầu khớp chính xác. Với dữ liệu đo cảm biến dạng số thực, có thể có ngưỡng được duyệt:

```text
absolute_diff = abs(candidate - baseline)
relative_diff = absolute_diff / max(abs(baseline), scale_floor)

pass = absolute_diff <= abs_tolerance
       OR relative_diff <= rel_tolerance
```

`scale_floor` cần được định nghĩa (ví dụ 1 đơn vị đo) để không chia cho 0; cần xét cả `NULL`, `NaN`, vô cực, dấu âm và rounding theo yêu cầu nghiệp vụ. Không dùng ngưỡng phần trăm tùy ý cho từng bản ghi tài chính. Khi baseline bằng 0, relative error có thể không có ý nghĩa và cần rule riêng.

**Báo cáo reconciliation** nên ghi các thông tin: `comparison_run_id`, commit/digest v1/v2, manifest input, window/cutoff, schema version, số bản ghi hai phía, missing/extra/different/match, sai khác theo metric/segment, latency, mức tin cậy của phép so, lý do chấp nhận và quyết định được ký duyệt. Không copy payload có PII vào báo cáo diff gửi rộng rãi; sử dụng khóa giả danh, sample đã che dữ liệu và quyền truy cập tối thiểu.

## 6. Đặt tiêu chí go/no-go theo mức độ rủi ro

Ví dụ, nhóm định nghĩa các điều kiện sau cho pipeline tạo đơn hoàn tất. **Đây là ngưỡng học tập**, không phải tiêu chuẩn áp dụng chung:

| Guardrail | Mức chấp nhận minh họa | Hành động khi vi phạm |
| --- | --- | --- |
| Input snapshot/offset parity | 100% tương đương trước khi so | `INCONCLUSIVE`; chạy lại đúng input |
| `order_id` null/trùng | 0 | NO-GO |
| Missing/extra orders | 0 | NO-GO, điều tra mất/nhân bản |
| Chênh `amount_vnd` không được duyệt | 0 | NO-GO |
| Contract/schema breaking change | 0 khi chưa có kế hoạch migration | NO-GO |
| Lệch tổng doanh thu VND | 0 trong phạm vi ví dụ | NO-GO |
| p95 end-to-end latency | Không quá 5 phút | Dừng mở rộng/cân nhắc rollback |
| Stream lag tăng liên tục | Không vượt ngưỡng theo SLO đã duyệt | Dừng, điều tra tài nguyên/checkpoint |
| Tỷ lệ lỗi job | Không vượt baseline + ngưỡng cho phép | Dừng mở rộng |
| Chi phí compute tăng | Trong ngân sách phát hành | Review trước khi mở rộng |

Cần đo trong **đủ chu kỳ nghiệp vụ**: chẳng hạn bản shadow chạy ít phút có thể không bắt được pipeline cuối ngày, nạp dữ liệu trễ hay đơn hoàn tiền. Nếu mẫu dữ liệu/luồng chưa có đại diện, ghi `INCONCLUSIVE` và mở rộng thử nghiệm thay vì tự báo `PASS`.

### 6.1. Ma trận ra quyết định

- **PASS:** input/state có thể so sánh; các kiểm thử chất lượng, ngữ nghĩa và performance đạt; owner chấp thuận. Được vào canary.
- **INCONCLUSIVE:** input khác, window chưa đóng, thiếu dataset tham chiếu hoặc lỗi ở hệ đo; chưa đưa ra kết luận release.
- **FAIL:** có diff không được phê duyệt, mất/trùng dữ liệu, vi phạm contract hoặc SLA; giữ phiên bản cũ và điều tra.
- **APPROVED_CHANGE:** khác biệt đã được duyệt bằng yêu cầu nghiệp vụ, có test kỳ vọng mới, consumer impact và lộ trình migration. Không đánh tráo trạng thái này thành “khớp baseline”.

Một chỉ số đẹp đơn lẻ không đủ để override guardrail bắt buộc. Ví dụ row count giống nhau nhưng 5 đơn cũ mất, 5 đơn mới thừa vẫn phải NO-GO.

## 7. Thiết kế canary cho dữ liệu sau shadow

Sau khi shadow đạt, canary mới được phép tạo **kết quả được phục vụ thực** trên một phạm vi hạn chế. Với pipeline dữ liệu, chọn đơn vị canary dựa vào grain và quan hệ phụ thuộc:

- **Theo tenant/customer:** toàn bộ sự kiện của cùng một khách hàng qua cùng phiên bản để giữ trạng thái.
- **Theo partition hoặc ngày:** phù hợp batch nếu không có truy vấn/transform chung gây lệch logic; phải kiểm tra consumer nhìn thấy phạm vi nào.
- **Theo job/dataset:** chuyển một bảng ít rủi ro, sau đó mở rộng sang các bảng phụ thuộc; cần lineage và contract.
- **Theo topic/stream partition:** chỉ khi phân vùng và business key phù hợp; không chuyển một phần dòng cùng khóa qua hai state store khác nhau mà không có thiết kế nhất quán.

**Cách chia cohort phải ổn định.** Chọn ngẫu nhiên mỗi lần chạy sẽ làm một khách hàng nhảy giữa v1/v2, gây kết quả không nhất quán. Ví dụ hàm Python giả định `customer_id` không rỗng; dùng SHA-256 để phân nhóm ổn định (salt là chuỗi phân nhóm không phải khóa mật mã):

```python
import hashlib

def in_canary(customer_id: str, percent: int, cohort_salt: str) -> bool:
    """Gán ổn định một customer vào cohort; percent nguyên 0..100."""
    if not customer_id:
        raise ValueError("customer_id is required")
    if not 0 <= percent <= 100:
        raise ValueError("percent must be in [0, 100]")

    key = f"{cohort_salt}:{customer_id}".encode("utf-8")
    bucket = int.from_bytes(
        hashlib.sha256(key).digest()[:8], byteorder="big"
    ) % 10_000
    return bucket < percent * 100

assert in_canary("CUS-042", 0, "orders-v2") is False
assert in_canary("CUS-042", 100, "orders-v2") is True
```

`percent=5` có nghĩa xác suất/ước lượng khoảng 5% các khóa được chọn khi phân bố hợp lý, **không bảo đảm chính xác 5% số bản ghi hoặc doanh thu**. Một khách hàng lớn có thể chiếm phần lớn tải. Cần theo dõi cân bằng của cohort, dữ liệu nhạy cảm và nhóm có rủi ro cao; hash không làm `customer_id` trở thành ẩn danh khi có thể liên kết lại. Với trường hợp yêu cầu xác định chính xác phạm vi, sử dụng danh sách ID đã phê duyệt thay vì tỷ lệ xấp xỉ.

Lộ trình minh họa:

| Giai đoạn | Phạm vi | Điều kiện mở rộng |
| --- | --- | --- |
| Shadow | 0% kết quả mới phục vụ production | Đối soát và kiểm thử đạt |
| Canary 1 | 1% cohort ổn định | Không có diff trọng yếu, error/lag trong SLA qua cửa sổ đã định |
| Canary 2 | 5% cohort | Có đối soát từng cohort, health ổn định |
| Canary 3 | 25% cohort | Qua đủ chu kỳ dữ liệu và consumer phụ thuộc |
| Full rollout | 100% | Có phê duyệt, rollback/forward fix sẵn sàng |
| Kết thúc | Thu hồi đường cũ sau kỳ ổn định | Chứng minh downstream đã chuyển, audit và dọn nguồn tạm |

Cần ghi rõ phiên bản feature flag và phần trăm tại mỗi thời điểm; khả năng phát hiện lỗi phải nhanh hơn nhịp mở rộng. Nếu dữ liệu có hiệu ứng tích lũy (ví dụ mô hình incremental), chỉ chuyển cohort có thể không đơn giản vì tất cả cohort cùng ghi một bảng. Khi đó dùng **hai bảng/phạm vi riêng rồi chuyển consumer có kiểm soát**, hoặc định tuyến theo partition bảo đảm atomicity và consistency.

## 8. Xử lý thay đổi có trạng thái và rollback

Một kế hoạch phát hành thiếu rollback chỉ là kế hoạch hy vọng. Data pipeline thường có trạng thái lâu dài hơn vòng đời process: watermark, offset, checkpoint, CDC position, schema, materialized table, job metadata và bảng phục vụ.

### 8.1. Phân biệt rollback code và rollback dữ liệu

| Tình huống | Có thể chỉ chuyển artifact cũ? | Việc phải kiểm tra |
| --- | --- | --- |
| Bản v2 shadow sai, chưa ghi production | Thường có thể dừng shadow | Dọn shadow, không ảnh hưởng sản phẩm chính |
| Canary đọc dữ liệu, không ghi trạng thái lâu dài | Có thể chuyển routing nếu logic tương thích | Cache/session/state và consumer hiện tại |
| Canary đã ghi bảng production | **Không đủ** | Dữ liệu sai đã ghi, cần sửa/đối soát/rebuild theo key |
| V2 nâng schema/format/table protocol | Có thể không | V1 có đọc format mới được không? Có migration đảo ngược hợp lệ không? |
| V2 đổi checkpoint/state serializer | Có thể không | Checkpoint v2 có mở được bằng v1 không? Cần rebuild state thế nào? |
| Backfill sau khi v2 chạy | Không đủ | Idempotency, offset/batch ID, tránh nhân đôi hiệu ứng |

### 8.2. Runbook rollback/cutover

1. **Phát hiện:** dashboard/alert hoặc reconciliation cho thấy guardrail vi phạm.
2. **Dừng mở rộng:** đóng feature flag/canary routing; không để batch mới vào v2.
3. **Khoanh vùng:** lưu commit, artifact digest, thời gian bắt đầu, cohort/partition, offset và danh sách bảng đã viết.
4. **Giữ tính toàn vẹn:** ngăn write tiếp vào vùng bị nghi sai; bảo toàn bằng chứng có kiểm soát, tránh lộ dữ liệu nhạy cảm.
5. **Chuyển traffic:** đưa workload về bản cũ **nếu** schema/checkpoint/state còn tương thích; nếu không, dùng kế hoạch rebuild hoặc forward fix đã thử.
6. **Sửa dữ liệu:** đối soát và bù/xóa/merge bản ghi sai theo khóa idempotent; không dùng `INSERT` lại không kiểm soát.
7. **Kiểm thử khôi phục:** kiểm tra metrics, dữ liệu downstream, lag, trùng lặp và khả năng replay; rồi mới mở lại.
8. **Hậu kiểm:** ghi nguyên nhân, thiếu sót trong CI/shadow, thay đổi guardrail và tiêu chí kết thúc sự cố.

Đặc biệt với Kafka/Spark Structured Streaming, consumer group và checkpoint của hai phiên bản có thể không hoán đổi trực tiếp. Nếu phải dựng lại state bằng replay, offset nguồn cần còn trong retention hoặc phải có snapshot bền vững; đích ghi phải hỗ trợ idempotency/merge. **Chuyển image về v1 không đảm bảo không mất/trùng event** nếu xử lý offset và sink chưa đúng.

## 9. Điều phối, quan sát và chứng cứ phát hành

Một DAG/flow phát hành có thể gồm các bước: `prepare_input_manifest → deploy_shadow → run_v1_v2 → wait_for_closed_windows → compute_diffs → evaluate_guardrails → approve → enable_canary → observe → expand_or_rollback`.

Mỗi bước nên lưu `release_id`, `comparison_run_id`, `baseline_version`, `candidate_version` và fingerprint của input. Các thao tác phải có trạng thái riêng, timeout, retry có giới hạn, quyền tối thiểu và khả năng chạy lại an toàn. Một job chạy lại không được vô tình ghi trùng dữ liệu production.

| Tín hiệu cần theo dõi | Ví dụ áp dụng |
| --- | --- |
| Pipeline health | Success/failure, retry count, DAG SLA, task duration |
| Data freshness | `now - latest_event_time` hoặc SLA theo mốc nghiệp vụ |
| Data quality | Unique key, null rate, checksum/metric comparison, rejected rows |
| Streaming | Consumer lag, watermark delay, checkpoint age, restart failures |
| Storage | Bảng/partition drift, snapshot, failed writes, small files |
| Rollout | Cohort size, artifact digest, percentage active, time since switch |
| Cost | CPU, memory, shuffle, scan bytes, task duration và ngân sách shadow |
| Security | Quyền truy cập nguồn, secret exposure, shadow dataset TTL và audit |

Đánh giá trên **mẫu đủ lớn và đúng thời gian**: nếu yêu cầu phân phối sự kiện trong 5 phút, chỉ đo task runtime không đủ; phải tính end-to-end latency từ khi event phát sinh tới khi có kết quả được phép truy vấn. Với dữ liệu đến muộn, cần tránh tính “sai” trong khi cửa sổ chưa hoàn tất.

**Release evidence** nên là artifact dễ kiểm tra và không chứa dữ liệu nhạy cảm: commit/digest, lock version, input snapshot/offset, số lỗi theo mức độ, diff theo khóa được bảo vệ, tổng hợp theo dimension, log quyết định, người duyệt và thời điểm. Chỉ báo `SUCCESS` khi các gate bắt buộc hoàn tất, không khi một task đã xong nhưng bước đối soát bị bỏ qua.

## 10. Bài tập thực hành: từ shadow sang canary cho đơn hàng

Một nhóm thay logic Spark xử lý sự kiện `order.completed`, ghi bảng silver và cung cấp cho dbt mart. Phiên bản v2 sửa cách gộp đơn và bổ sung kiểm tra timestamp. Trong bài tập, hai phiên bản đã được chạy trên **cùng một input snapshot, đã đóng cửa sổ sự kiện và cùng trạng thái tham chiếu**, nên có thể đối chiếu trực tiếp.

Báo cáo shadow ghi:

| Chỉ số | Baseline v1 | Candidate v2 |
| --- | ---: | ---: |
| Số dòng đầu ra | 20.000 | 20.000 |
| Số khóa `order_id` chỉ có ở v1 | — | 8 |
| Số khóa `order_id` chỉ có ở v2 | — | 8 |
| Bản ghi trùng `order_id` | 0 | 0 |
| Tổng doanh thu VND | 1.250.000.000 | 1.251.500.000 |
| p95 end-to-end latency | 3 phút | 6 phút |
| Task failure | 0 | 0 |

Điều kiện triển khai được duyệt: **không thiếu/thừa khóa**, doanh thu phải khớp tuyệt đối vì dùng số nguyên VND và không có thay đổi ngữ nghĩa được phê duyệt; p95 latency **không quá 5 phút**.

**Yêu cầu người học:**

1. Phân tích vì sao hai pipeline đều có 20.000 dòng và 0 task failure **không** đủ để cho phép phát hành.
2. Tính chênh lệch doanh thu tuyệt đối và tương đối so với v1. Kết quả có đạt guardrail không?
3. Chọn trạng thái `PASS`, `FAIL` hay `INCONCLUSIVE` cho shadow và giải thích. Nếu input parity chưa được chứng minh, trạng thái phải là gì?
4. Sau khi sửa v2, thiết kế lộ trình shadow → canary 1% → 5% → 25% → 100%, nêu điều kiện mở rộng ở mỗi bước.
5. Nếu v2 ghi sai vào một partition production trong canary rồi bị phát hiện, chỉ đổi feature flag về v1 có đủ không? Hãy mô tả ít nhất bốn bước khôi phục.
6. Nêu một rủi ro riêng của Spark streaming (checkpoint/offset/state) và một rủi ro riêng của dbt incremental materialization trong kế hoạch này.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Row count bằng nhau nhưng **8 order cũ mất và 8 order mới thừa**; bản ghi có thể sai giá trị dù khóa trùng. Job không lỗi không chứng minh đúng nghiệp vụ.
- `absolute_diff = 1.251.500.000 - 1.250.000.000 = 1.500.000 VND`. `relative_diff = 1.500.000 / 1.250.000.000 = 0,0012 = 0,12%`. Cả chênh lệch doanh thu và p95 6 phút đều không đạt ngưỡng.
- Với input parity đã được xác nhận và guardrails vi phạm, chọn `FAIL`, **chưa canary**. Nếu input không tương đương, cần `INCONCLUSIVE` và chạy lại đúng input trước khi kết luận.
- Sau sửa lỗi, so cùng snapshot và qua đủ chu kỳ, đối soát key/metric, quality và performance rồi mới mở cohort ổn định. Mỗi bước kiểm tra error, lag, p95, số liệu, phạm vi dữ liệu, consumer downstream và quyền rollback.
- Chuyển flag chỉ dừng ghi mới. Cần khoanh vùng partition/cohort, giữ offset/artifact, dừng write lỗi, rebuild hoặc merge/xóa có kiểm soát theo key, đối soát mart và kiểm tra replay/idempotency.
- Spark streaming có thể không đọc được checkpoint cũ khi state schema/serializer đổi, hoặc mất/trùng event khi replay nếu sink không idempotent. dbt incremental có thể **giữ lại hàng cũ** đã biến mất ở source hoặc merge sai unique key; cần kiểm tra chiến lược cập nhật và data tests.

</details>

## 11. Checklist trước khi cho phép progressive deployment

- [ ] Có baseline được tin cậy, version artifact bất biến và danh sách consumer/lineage chịu ảnh hưởng.
- [ ] Có comparison contract về input snapshot/offset, state, window, timezone, grain và các trường so sánh.
- [ ] Shadow dùng đích, credential, checkpoint, consumer group và tài nguyên được cô lập, không gây side effect.
- [ ] CI có unit, schema/data contract, integration, data quality và bảo mật phù hợp runtime dbt/Spark.
- [ ] Đã kiểm tra uniqueness/null key và parity trước khi đối chiếu bản ghi; có so aggregate theo dimension.
- [ ] Tolerance/khác biệt kỳ vọng được phê duyệt; không bỏ qua sai khác không giải thích được.
- [ ] Thử cả dữ liệu đến muộn, duplicate, CDC delete, restart, replay và input/state không quyết định.
- [ ] Có ngưỡng `PASS / FAIL / INCONCLUSIVE`, người duyệt, báo cáo bằng chứng và tiêu chí NO-GO rõ ràng.
- [ ] Canary sử dụng cohort/partition ổn định, có giám sát chất lượng và SLA trên đầu ra thật.
- [ ] Dừng mở rộng/rollback được thao tác nhanh; có kế hoạch sửa dữ liệu đã ghi và tương thích schema/checkpoint.
- [ ] Xác minh sau rollback và trước khi thu hồi phiên bản cũ, kể cả downstream và khả năng backfill.
- [ ] Bảng shadow và snapshot thử nghiệm có lifecycle/TTL, phân quyền và cơ chế dọn an toàn.
- [ ] Có runbook và hồ sơ phát hành truy vết commit → artifact → input → comparison → approval → rollout.

**Nguyên tắc cốt lõi:** phát hành pipeline dữ liệu là **quá trình chứng minh tính đúng đắn và vận hành an toàn của đầu ra**, không chỉ là triển khai mã mới. Shadow giảm rủi ro trước khi ảnh hưởng production; so sánh kết quả tạo bằng chứng; canary giới hạn phạm vi ảnh hưởng; còn khả năng khôi phục dữ liệu quyết định hệ thống có thể trở lại trạng thái đáng tin cậy khi gặp sự cố hay không.
