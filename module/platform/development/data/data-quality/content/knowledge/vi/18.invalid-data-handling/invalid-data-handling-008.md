# Xử lý lại dữ liệu sau khi sửa quy tắc hoặc dữ liệu tham chiếu

Một bản ghi đơn hàng bị đưa vào **quarantine** vì giá trị `amount_vnd=0` bị quy tắc cũ xem là không hợp lệ. Sau khi nghiệp vụ xác nhận **đơn hàng tặng mẫu miễn phí** được phép có giá trị 0, quy tắc được sửa. Một bản ghi khác bị cách ly vì mã giao hàng `PICK_UP` không tồn tại trong danh mục tham chiếu; sau khi chủ dữ liệu phê duyệt ánh xạ `PICK_UP → PICKUP`, bản ghi đó cũng có thể hợp lệ.

Có nên chạy lại toàn bộ pipeline và ghi đè kết quả hiện tại? **Không mặc định.** Nếu không kiểm soát phiên bản quy tắc, phiên bản bảng tham chiếu, tập bản ghi chịu ảnh hưởng và tính idempotent, một đợt chạy lại có thể **nhân đôi đơn hàng, thay đổi kết quả lịch sử không có dấu vết, xử lý sai những bản ghi vốn đã đúng, hoặc làm mất bằng chứng của lỗi ban đầu**.

Bài học **“Xử lý lại dữ liệu sau khi sửa quy tắc hoặc dữ liệu tham chiếu”** thuộc chương **Xử lý dữ liệu lỗi**, mô-đun **DATA_QUALITY**. Mô-đun đánh giá chất lượng qua **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, không chỉ kiểm tra định dạng; người học thực hành profiling, quy tắc/chỉ số, phát hiện bất thường, quản lý bản ghi lỗi, theo dõi pipeline và kiểm soát chất lượng bằng **SQL/Java**. Trọng tâm ở đây là biến việc sửa lỗi thành một **quy trình replay có phạm vi, có phiên bản, có đối soát và có thể kiểm toán**.

> **Nguyên tắc:** **Sửa quy tắc không tự làm dữ liệu cũ trở nên đúng; sửa dữ liệu tham chiếu không tự cho phép viết lại lịch sử.** Chỉ xử lý lại những bản ghi đủ điều kiện theo thay đổi đã phê duyệt; lưu nguyên gốc và kết quả đánh giá cũ, kiểm chứng kết quả mới trước khi công bố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **retry**, **reprocess/revalidate**, **replay**, **backfill** và **restatement**, lựa chọn đúng thao tác cho mỗi sự cố.
2. Xác định bản ghi bị ảnh hưởng bởi **thay đổi quy tắc kiểm tra**, **mapping tham chiếu**, **sửa dữ liệu nguồn** hoặc **sửa logic pipeline**.
3. Thiết kế **raw bất biến, quarantine có lý do, version quy tắc/tham chiếu, lịch sử attempt và quyết định hiện hành**.
4. Áp dụng **event-time effective dating**, tránh dùng nhầm bảng tham chiếu mới cho dữ liệu lịch sử không thuộc phạm vi hiệu lực.
5. Xây **replay plan** có owner, approval, danh sách khóa chính xác, dry-run, giới hạn blast radius, batch và rollback.
6. Thực hành SQL PostgreSQL tạo bảng trạng thái và audit, xác định phạm vi, kiểm tra mapping mơ hồ, đánh giá lại và upsert an toàn.
7. Thực hành Java 17+ minh họa kiểm tra theo phiên bản và cập nhật kết quả với **generation** đơn điệu để chống retry cũ ghi đè mới.
8. Đối soát **raw → accepted/quarantine → published**, kiểm tra business key và số tiền để phát hiện mất hoặc nhân đôi dữ liệu.
9. Thiết kế **quality gate, cảnh báo, runbook và regression tests** sau một đợt sửa quy tắc hoặc tham chiếu.
10. Giải các bài tập định lượng và tình huống khi bản ghi vẫn phải cách ly dù quy tắc đã thay đổi.

## 2. Năm thao tác dễ bị gọi chung là “chạy lại”

| Thao tác | Điều kiện điển hình | Bản chất | Rủi ro nếu làm sai |
|---|---|---|---|
| **Retry** | Kết nối DB/API timeout; nghiệp vụ và input không đổi | Thực hiện lại **cùng công việc** với idempotency key | Tạo giao dịch/dòng trùng nếu ghi không idempotent |
| **Revalidate / reprocess** | Rule hoặc reference version mới đã phê duyệt | Đánh giá lại **cùng raw input** theo version được chọn | Ghi đè dấu vết cũ, đổi kết luận ngoài phạm vi |
| **Replay** | Cần tái chạy sự kiện hoặc dãy bước từ nguồn/log bất biến | Tính lại kết quả từ các sự kiện đã lưu | Đảo thứ tự CDC, tác dụng phụ trùng |
| **Backfill** | Bổ sung dữ liệu bị thiếu hoặc tái tính kỳ lịch sử | Nạp/tính lại khoảng thời gian có kiểm soát | Lẫn batch mới với lịch sử, làm lệch báo cáo |
| **Restatement** | Kết quả đã công bố cần điều chỉnh sau xác minh | Công bố **phiên bản sửa** và đối soát consumer | Sửa đè báo cáo cũ, mất khả năng giải trình |

Trong vận hành, **reprocess** có thể gọi là **replay** nếu nó dùng lại raw event. Tuy nhiên, khi viết hợp đồng và log phải chỉ rõ **đầu vào, version và tác dụng phụ**; không dựa vào tên job để chứng minh tính an toàn.

### 2.1. Phải phân biệt xử lý lại với khắc phục tại nguồn

Nếu `source_customer_id` bị rỗng, sửa validation rule để cho phép rỗng **không nhất thiết là đúng**. Có thể bản ghi cần **nguồn cấp lại ID**, được đưa vào quarantine và sau đó replay từ raw version mới có dấu vết. Ngược lại, nếu rule `amount>0` đã **sai với đơn tặng mẫu**, sửa rule có thể hợp lý mà **không cần sửa raw**.

Một số trường hợp:

- **Rule sai:** sửa logic/rule version, revalidate những bản ghi liên quan.
- **Reference thiếu/sai:** sửa danh mục, xác minh hiệu lực, reprocess những bản ghi dùng mã đó.
- **Raw sai:** nhận sửa đổi có thẩm quyền (event correction, CDC hoặc version mới), không âm thầm UPDATE bản gốc.
- **Transform sai:** phải replay/rebuild output có thể ảnh hưởng cả **các dòng trước đây được ACCEPTED**, không chỉ quarantine.
- **Business policy thay đổi:** cần xác định có **hiệu lực hồi tố** hay chỉ áp cho sự kiện mới; không tự áp rule mới cho quá khứ.

## 3. Ví dụ xuyên suốt: hai loại lỗi được khắc phục khác nhau

Giả sử một nguồn `WEB` gửi **5 sự kiện đơn hàng** của tenant `T1` vào ngày D; mỗi sự kiện có `event_id` duy nhất, tương ứng một đơn trong ví dụ. Tất cả số tiền là **VND nguyên**, không phải số thực dấu phẩy động.

| Event | Order | `amount_vnd` | `promo_type` | `delivery_method_raw` | Vấn đề ban đầu |
|---|---|---:|---|---|---|
| E101 | O101 | 120.000 | `NONE` | `STANDARD` | Không lỗi |
| E102 | O102 | 0 | `FREE_SAMPLE` | `STANDARD` | Rule v1 cấm số tiền bằng 0 |
| E103 | O103 | 250.000 | `NONE` | `PICK_UP` | Mapping v1 chưa biết mã |
| E104 | O104 | −5.000 | `NONE` | `STANDARD` | Giá trị âm không hợp lệ theo hợp đồng |
| E105 | O105 | 50.000 | `NONE` | `EXPRESS` | Không lỗi |

**Tại lần xử lý ban đầu:**

- `rule-v1` yêu cầu `amount_vnd > 0`.
- `map-v1` có `STANDARD` và `EXPRESS`, chưa có `PICK_UP`.
- Kết quả: **2 ACCEPTED** (`E101,E105`), **3 QUARANTINED** (`E102,E103,E104`).

Sau khi chủ nghiệp vụ phê duyệt:

- `rule-v2` chấp nhận `amount_vnd=0` **chỉ khi** `promo_type=FREE_SAMPLE` đã được xác minh hợp lệ.
- `map-v2` có ánh xạ `PICK_UP → PICKUP` với khoảng hiệu lực bao trùm `event_at` của E103.
- `E104` **vẫn lỗi**: tiền âm không được miễn trừ.

**Kết quả dự kiến sau replay đúng phạm vi:**

| Metric | Trước | Sau | Ghi chú |
|---|---:|---:|---|
| Tổng raw events | 5 | 5 | Raw giữ nguyên, không xóa |
| Accepted | 2 | 4 | E102, E103 chuyển sang accepted |
| Quarantine | 3 | 1 | E104 vẫn ở quarantine |
| Tổng `accepted + quarantine` | 5 | 5 | Bảo toàn số sự kiện |
| Tổng tiền accepted | 170.000 VND | 420.000 VND | 120.000 + 0 + 250.000 + 50.000 |
| Số event mới do replay | 0 | 0 | Không tạo event nguồn mới |
| Số lần E104 bị “làm sạch” giả | 0 | 0 | Không nới quy tắc để che lỗi |

**Không so `sum(raw.amount_vnd) = 415.000` với `sum(accepted.amount_vnd) = 420.000` rồi coi là transform sai:** raw chứa `E104 = −5.000` đang bị cách ly có lý do. Cần đối soát **cùng tập khóa accepted** ở hai tầng và theo dõi riêng amount/quarantine; không dùng phép cộng gộp thiếu ngữ cảnh.

## 4. Một quyết định cũ phải được giữ lại để giải thích

Với cùng event `E102`:

```text
Raw E102: amount=0, promo_type=FREE_SAMPLE  (không đổi)

Attempt run-001:
  rule_version=rule-v1
  reference_version=map-v1
  decision=QUARANTINED
  reason=NON_POSITIVE_AMOUNT

Attempt run-002:
  rule_version=rule-v2
  reference_version=map-v2
  decision=ACCEPTED
  reason=OK
  supersedes previous decision (ở trạng thái hiện hành)
```

Hai attempt khác nhau **không phải hai raw records**. Kết quả cũ vẫn đúng theo **hợp đồng đánh giá cũ**, trong khi kết quả hiện hành thể hiện **quyết định mới có hiệu lực đã được phê duyệt**. Nếu xóa log của run-001, sau này không thể biết tại sao E102 từng thiếu khỏi báo cáo hoặc một consumer đã nhìn thấy bản dữ liệu nào.

### 4.1. Không được gọi mọi trạng thái cũ là “sai”

Một giao dịch có thể đã bị từ chối chính xác theo **quy tắc pháp lý có hiệu lực tại thời điểm đó**. Quy tắc mới cho phép trường hợp này từ tuần sau **không đồng nghĩa** được phép hồi tố. Cần phân biệt:

- **Sửa lỗi kỹ thuật:** rule thực chất đã sai với chính sách hiện hữu → có thể replay lịch sử được chỉ định.
- **Đổi chính sách nghiệp vụ:** điều kiện hợp lệ thay đổi từ ngày có hiệu lực → thường áp dụng tương lai.
- **Sửa bảng tham chiếu:** một giá trị đã tồn tại hợp lệ nhưng chưa được mapping, hoặc một mã mới chỉ hợp lệ từ ngày launch.
- **Sửa lỗi nguồn:** bản ghi mới có chứng cứ sửa, giữ raw version cũ để truy vết.

**Retroactive approval** nên có trường `effective_from`, `approved_by`, `approval_ref` và lý do tác động lịch sử, không phải một cờ “apply latest to all”.

## 5. Định nghĩa phạm vi: đúng nguyên nhân, đúng khóa, đúng kỳ

Một replay plan tối thiểu phải bao gồm:

```text
plan_id
tenant_id, source_system, affected_dataset
reason_code / change_ticket
old_rule_version, new_rule_version
old_reference_version, new_reference_version
source_snapshot_id / raw input hash
business_window_start/end, as_of
explicit event keys hoặc truy vấn snapshot hóa có thể tái lập
planned_generation / run_id (unique)
expected_target_count
approved_by, approved_at, execution_deadline
dry_run_report_ref, blast_radius
publication_mode, recovery_plan, consumer_impact
```

**Không dùng `WHERE status='QUARANTINED'` không điều kiện để replay tất cả bản ghi.** Quarantine có thể chứa lỗi khác nhau: thiếu khóa, amount âm, tham chiếu chưa có, lỗi schema, không đủ chứng cứ. Việc đẩy toàn bộ qua rule mới dễ tạo noise, đè trạng thái không liên quan và mở rộng phạm vi sự cố.

### 5.1. Tạo tập affected có thể tái lập

Với ví dụ, phạm vi replay gồm:

```text
(T1,WEB,E102) ← rule NON_POSITIVE_AMOUNT được sửa có điều kiện
(T1,WEB,E103) ← reference UNKNOWN_DELIVERY_METHOD được bổ sung
```

`E104` không nằm trong plan và không được “sửa” bằng rule mới. Khi nguyên nhân ảnh hưởng tới **bản ghi đã accepted**, chẳng hạn một mapping cũ sai cho cả 1 triệu đơn, phạm vi phải bao gồm cả accepted lẫn quarantined bị ảnh hưởng; không giả định chỉ dữ liệu lỗi mới cần chạy lại.

**Khóa event** cần có namespace, ví dụ `(tenant_id,source_system,event_id)`. Nếu dùng `order_id` trong CDC, một đơn có thể có nhiều event/version hợp lệ; replay theo `order_id` có thể không còn là một sự kiện đơn lẻ. Phải tuân thủ **grain nguồn**.

### 5.2. Những cổng preflight trước khi chạy

1. **Ownership:** không có job đang sửa cùng tập khóa hoặc cùng snapshot hiện hành.
2. **Approval:** rule/reference version, effective dates và phạm vi hồi tố đã được duyệt.
3. **Raw availability:** tất cả khóa trong plan tồn tại, đúng source snapshot và raw payload/hash kỳ vọng.
4. **Reference quality:** mỗi raw code và thời điểm hiệu lực có **0 hoặc 1 mapping hợp lệ**, không có khoảng hiệu lực chồng lấn; 0 là lỗi tham chiếu, trên 1 là **mơ hồ**.
5. **Key consistency:** không có raw retry trùng khóa bị giữ thành nhiều event; source event sequence nếu có được bảo toàn.
6. **Dry run:** so old/new status, reason và giá trị chuẩn hóa; có ngưỡng giới hạn số dòng đổi và số tiền ảnh hưởng.
7. **Impact:** xác định consumer/report/fact partitions có thể cần cập nhật và quyền truy cập.
8. **Rollback:** có bản current/version trước, phương án phục hồi và kế hoạch restatement.
9. **Observability:** run ID, owner, tiến độ, lỗi và khả năng retry idempotent.

Nếu một bước **không đo được**, kết quả preflight là `UNKNOWN/BLOCK_REPLAY`, không coi là “không có lỗi”.

## 6. Dữ liệu tham chiếu phải được so theo thời gian hiệu lực

Giả sử mã `PICK_UP` được bổ sung:

| `mapping_version` | `source` | `raw_code` | `canonical` | `valid_from` | `valid_to` |
|---|---|---|---|---|---|
| map-v1 | WEB | STANDARD | STANDARD | 2026-01-01 | ∞ |
| map-v1 | WEB | EXPRESS | EXPRESS | 2026-01-01 | ∞ |
| map-v2 | WEB | STANDARD | STANDARD | 2026-01-01 | ∞ |
| map-v2 | WEB | EXPRESS | EXPRESS | 2026-01-01 | ∞ |
| map-v2 | WEB | PICK_UP | PICKUP | 2026-12-01 | ∞ |

Nếu E103 có `event_at=2026-12-09`, mapping v2 **có hiệu lực**. Nhưng một event `PICK_UP` vào tháng 11 không được tự ánh xạ bằng dòng có hiệu lực **từ ngày 01/12** nếu chưa có quyết định hồi tố.

### 6.1. Event time khác processing time

- `event_at`: thời điểm nghiệp vụ của event, dùng chọn reference có hiệu lực.
- `ingested_at`: thời điểm hệ thống nhận; dùng theo dõi latency.
- `evaluated_at`: thời điểm chạy rule.
- `approved_at`: thời điểm người có thẩm quyền duyệt thay đổi.
- `as_of`: mốc dữ liệu/tham chiếu được cố định cho run.

**Không dùng `NOW()` thay `event_at` khi JOIN SCD**, nếu ý nghĩa nghiệp vụ yêu cầu kiểm tra hợp lệ **tại thời điểm sự kiện**. Nếu rule yêu cầu “tình trạng tài khoản tại thời điểm quyết toán” thay vì event time, phải nêu rõ trong contract, không áp một chuẩn chung cho mọi trường hợp.

### 6.2. Reference có nhiều hàng khớp là lỗi, không phải tiện ích

Nếu cùng `raw_code` và mapping version có **hai khoảng hiệu lực giao nhau**, một JOIN thông thường có thể **nhân đôi raw event**, khiến fact nhân bản. Đừng chọn `LIMIT 1` hoặc `MAX(valid_from)` rồi che lỗi. Cần chặn `AMBIGUOUS_REFERENCE` hoặc trả `REVIEW`, sửa SCD/constraint rồi mới chạy lại.

**Reference chính xác về kiểu dữ liệu chưa chắc chính xác về nghĩa.** Chủ danh mục cần xác minh `PICK_UP` thật sự có nghĩa là `PICKUP`, không chỉ chuỗi gần giống.

## 7. Mô hình xử lý: raw, attempt history và current decision

Nên giữ ba lớp:

```text
RAW EVENTS (immutable)
    │
    ├── attempt run-001 → old rule/ref → QUARANTINED/ACCEPTED
    │
    ├── attempt run-002 → new rule/ref → QUARANTINED/ACCEPTED
    │
    ▼
CURRENT DECISION (1 dòng / raw event theo namespace)
    │
    ├── ACCEPTED view / curated output → publication
    └── QUARANTINE view / queue → owner, repair, future replay
```

### 7.1. Raw là bằng chứng, không phải output tùy ý sửa

Giữ nguyên `payload` ban đầu, source identity, event time và fingerprint/hash. Nếu nguồn sửa, tạo **bản sửa có version** hoặc event correction có nguồn, không phá lịch sử bản gốc. Hash giúp phát hiện raw input bị thay đổi, nhưng hash chỉ có ý nghĩa nếu cách canonicalization và phạm vi trường được version hóa.

### 7.2. Attempt history là append-only

Mỗi `(run_id,source event key)` có đúng **một kết quả**. Retrying cùng run có thể trả lại cùng kết quả mà **không thêm một attempt khác**; chạy chính sách mới tạo run mới với rule/reference version khác.

### 7.3. Current decision không được bị retry cũ ghi đè

Một current record chỉ có **một trạng thái hiện hành**; có thể dùng `generation` tăng đơn điệu cho mỗi lần công bố để đảm bảo:

```text
run-001 → generation=1 → QUARANTINED
run-002 → generation=2 → ACCEPTED
retry run-001 → generation=1 → KHÔNG được đổi ACCEPTED về QUARANTINED
```

Generation chỉ là **cơ chế chống ghi đè cũ**, không thay thế approval/scope. Trong hệ thống phân tán, phải có điều phối generation, transaction và kiểm soát concurrency ở database; **không tin thứ tự hoàn thành job** là thứ tự quyết định.

## 8. PostgreSQL: dữ liệu nguồn bất biến và bảng tham chiếu có phiên bản

Ví dụ sử dụng **PostgreSQL 15+**; DDL minh họa các hợp đồng cần có. Trong production phải bổ sung quyền append-only, khóa/partition, checksum, effective-date constraint, retention và role-based access.

### 8.1. Raw event ở mức hạt nguồn

```sql
CREATE TABLE dq_raw_order_event (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    amount_vnd NUMERIC(20,0),
    promo_type TEXT,
    delivery_method_raw TEXT,
    raw_payload_hash TEXT NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (BTRIM(tenant_id) <> ''),
    CHECK (BTRIM(source_system) <> ''),
    CHECK (BTRIM(event_id) <> ''),
    CHECK (BTRIM(order_id) <> '')
);

-- Mapping dùng khoảng hiệu lực [valid_from,valid_to).
CREATE TABLE dq_delivery_method_reference (
    mapping_version TEXT NOT NULL,
    source_system TEXT NOT NULL,
    raw_method TEXT NOT NULL,
    canonical_method TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    PRIMARY KEY (
        mapping_version, source_system, raw_method, valid_from
    ),
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
```

**Chú ý:** PK trên reference **không ngăn hai khoảng hiệu lực chồng lấn** với cùng mã nguồn. Trong production cần **exclusion constraint** phù hợp, trigger hoặc preflight kiểm tra các khoảng. Ví dụ đánh giá ở mục 10 sẽ **đếm số mapping khớp** và không tự chọn một trong nhiều mapping.

Raw table ở đây chứa **một event per order** trong bộ ví dụ. Nếu hệ thống thực tế có các event `ORDER_CREATED/UPDATED/CANCELLED`, một `order_id` có thể xuất hiện nhiều lần hợp lệ và curated order state phải replay **đúng thứ tự version/event time**, không dùng view event accepted như current order fact.

### 8.2. Replay plan và danh sách khóa có version

```sql
CREATE TABLE dq_replay_plan (
    plan_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    generation BIGINT NOT NULL CHECK (generation > 0),
    approved BOOLEAN NOT NULL,
    approval_ref TEXT,
    source_snapshot_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    CHECK (NOT approved OR approval_ref IS NOT NULL)
);

CREATE TABLE dq_replay_scope (
    plan_id TEXT NOT NULL REFERENCES dq_replay_plan(plan_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    affected_reason TEXT NOT NULL,
    PRIMARY KEY (plan_id, tenant_id, source_system, event_id),
    FOREIGN KEY (tenant_id, source_system, event_id)
      REFERENCES dq_raw_order_event(
          tenant_id, source_system, event_id
      )
);
```

Một plan phải có `source_snapshot_id` và hash đầu vào đủ để chốt dữ liệu; bảng ví dụ chỉ giữ ID snapshot, production cần lưu/kiểm chứng hash theo plan và từng raw event. Với đa nguồn, dùng một plan riêng hoặc bổ sung bảng phạm vi có cấp quyền; đừng bỏ kiểm tra `tenant/source` vì có khóa bị trùng tên giữa hệ thống.

### 8.3. Lịch sử kết quả và trạng thái hiện hành

```sql
CREATE TABLE dq_validation_attempt (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    generation BIGINT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    canonical_method TEXT,
    amount_vnd NUMERIC(20,0),
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, tenant_id, source_system, event_id),
    CHECK (decision_status IN ('ACCEPTED', 'QUARANTINED'))
);

CREATE TABLE dq_order_decision_current (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    order_id TEXT NOT NULL,
    generation BIGINT NOT NULL,
    last_run_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    mapping_version TEXT NOT NULL,
    raw_payload_hash TEXT NOT NULL,
    decision_status TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    canonical_method TEXT,
    amount_vnd NUMERIC(20,0),
    PRIMARY KEY (tenant_id, source_system, event_id),
    CHECK (decision_status IN ('ACCEPTED', 'QUARANTINED'))
);
```

`dq_validation_attempt` là **lịch sử append-only theo run**; `dq_order_decision_current` là **projection hiện hành**, có thể rebuild từ lịch sử quyết định đã duyệt. Trong production, cấm sửa/xóa attempt, kiểm soát truy cập và lưu `supersedes/actor/approval`. **Đừng xóa attempt cũ khi current chuyển ACCEPTED**.

### 8.4. Accepted và quarantine là hai cách nhìn current

```sql
CREATE VIEW dq_order_accepted_event AS
SELECT *
FROM dq_order_decision_current
WHERE decision_status = 'ACCEPTED';

CREATE VIEW dq_order_quarantine_event AS
SELECT *
FROM dq_order_decision_current
WHERE decision_status = 'QUARANTINED';
```

Với cách này, **một event không thể đồng thời nằm ở current accepted và current quarantine**. Nhưng `dq_order_accepted_event` mới là **tập sự kiện được chấp nhận**; một **bảng fact có grain khác** cần pipeline riêng, phép biến đổi đúng business version và đối soát khóa để tránh nhân đơn khi chuyển event→order.

## 9. SQL: preflight scope trước khi replay

Giả sử plan `plan-v2-D` đã được phê duyệt, chỉ gồm E102/E103. Phải xác định đúng **2 raw keys**, policy version và snapshot trước khi đánh giá. Truy vấn kiểm tra:

```sql
SELECT
    p.plan_id,
    p.run_id,
    p.generation,
    p.rule_version,
    p.mapping_version,
    p.source_snapshot_id,
    p.approved,
    p.approval_ref,
    COUNT(s.event_id) AS planned_events,
    COUNT(r.event_id) AS raw_events_found,
    COUNT(s.event_id) FILTER (
        WHERE r.event_id IS NULL
    ) AS missing_raw_events,
    COUNT(s.event_id) FILTER (
        WHERE s.tenant_id <> p.tenant_id
           OR s.source_system <> p.source_system
    ) AS out_of_scope_events
FROM dq_replay_plan AS p
LEFT JOIN dq_replay_scope AS s
  ON s.plan_id = p.plan_id
LEFT JOIN dq_raw_order_event AS r
  ON r.tenant_id = s.tenant_id
 AND r.source_system = s.source_system
 AND r.event_id = s.event_id
WHERE p.plan_id = 'plan-v2-D'
GROUP BY
    p.plan_id, p.run_id, p.generation,
    p.rule_version, p.mapping_version,
    p.source_snapshot_id, p.approved, p.approval_ref;
```

**PASS minh họa:** `approved=TRUE`, `planned_events=2`, `raw_events_found=2`, `missing_raw_events=0`, `out_of_scope_events=0`; các version đã phê duyệt và raw hashes/snapshot được xác minh. **Không chạy** khi plan không tồn tại, scope rỗng, source key sai hoặc approval chưa có.

**Tính giới hạn blast radius:** nếu một thay đổi mapping dự kiến tác động 2.000 keys nhưng dry-run trả 2 triệu, phải dừng và điều tra filter/JOIN; không “chạy thử cho biết” trực tiếp vào bảng fact.

### 9.1. Phát hiện reference mapping mơ hồ trước khi đánh giá

```sql
SELECT
    r.tenant_id,
    r.source_system,
    r.event_id,
    r.delivery_method_raw,
    COUNT(m.raw_method) AS effective_mapping_hits
FROM dq_replay_plan AS p
JOIN dq_replay_scope AS s
  ON s.plan_id = p.plan_id
JOIN dq_raw_order_event AS r
  ON r.tenant_id = s.tenant_id
 AND r.source_system = s.source_system
 AND r.event_id = s.event_id
LEFT JOIN dq_delivery_method_reference AS m
  ON m.mapping_version = p.mapping_version
 AND m.source_system = r.source_system
 AND m.raw_method = r.delivery_method_raw
 AND m.valid_from <= r.event_at
 AND (m.valid_to IS NULL OR r.event_at < m.valid_to)
WHERE p.plan_id = 'plan-v2-D'
GROUP BY
    r.tenant_id, r.source_system,
    r.event_id, r.delivery_method_raw
ORDER BY r.event_id;
```

- `hits=1`: đúng một ánh xạ tại event time, có thể tiếp tục.
- `hits=0`: chưa có ánh xạ hợp lệ → bản ghi vẫn `QUARANTINED/UNKNOWN_METHOD`, không gán giá trị đoán.
- `hits>1`: **AMBIGUOUS_REFERENCE**, cần chặn quyết định hoặc quarantine có reason, không tự chọn một dòng.

Nếu điều kiện mapping bị **JOIN** trực tiếp và SELECT các cột raw, hits>1 có thể **nhân dòng output**. Đếm trước và xử lý trạng thái lỗi là bắt buộc.

## 10. SQL: đánh giá lại có kiểm soát theo phiên bản rule/reference

Đoạn query sử dụng `rule-v1`/`rule-v2` để minh họa thay đổi. **Không triển khai hàng chục rule bằng CASE cố định như vậy trong production**; cần rule registry, effective date, test và bản build có version.

```sql
WITH scoped AS (
    SELECT
        p.plan_id, p.run_id, p.generation,
        p.rule_version, p.mapping_version,
        r.tenant_id, r.source_system, r.event_id,
        r.order_id, r.event_at,
        r.amount_vnd, r.promo_type,
        r.delivery_method_raw, r.raw_payload_hash
    FROM dq_replay_plan AS p
    JOIN dq_replay_scope AS s
      ON s.plan_id = p.plan_id
    JOIN dq_raw_order_event AS r
      ON r.tenant_id = s.tenant_id
     AND r.source_system = s.source_system
     AND r.event_id = s.event_id
    WHERE p.plan_id = 'plan-v2-D'
      AND p.approved IS TRUE
),
with_ref AS (
    SELECT
        x.*,
        ref.mapping_hits,
        ref.canonical_method
    FROM scoped AS x
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS mapping_hits,
            MIN(m.canonical_method) AS canonical_method
        FROM dq_delivery_method_reference AS m
        WHERE m.mapping_version = x.mapping_version
          AND m.source_system = x.source_system
          AND m.raw_method = x.delivery_method_raw
          AND m.valid_from <= x.event_at
          AND (
              m.valid_to IS NULL OR x.event_at < m.valid_to
          )
    ) AS ref ON TRUE
),
evaluated AS (
    SELECT
        *,
        CASE
            WHEN rule_version NOT IN ('rule-v1', 'rule-v2')
                THEN 'UNKNOWN_RULE_VERSION'
            WHEN amount_vnd IS NULL
                THEN 'MISSING_AMOUNT'
            WHEN amount_vnd < 0
                THEN 'NEGATIVE_AMOUNT'
            WHEN amount_vnd = 0
             AND NOT (
                rule_version = 'rule-v2'
                AND promo_type = 'FREE_SAMPLE'
             )
                THEN 'NON_POSITIVE_AMOUNT'
            WHEN delivery_method_raw IS NULL
              OR BTRIM(delivery_method_raw) = ''
                THEN 'MISSING_DELIVERY_METHOD'
            WHEN mapping_hits = 0
                THEN 'UNKNOWN_DELIVERY_METHOD'
            WHEN mapping_hits > 1
                THEN 'AMBIGUOUS_REFERENCE'
            ELSE 'OK'
        END AS reason_code
    FROM with_ref
)
SELECT
    tenant_id, source_system, event_id, order_id,
    rule_version, mapping_version, generation,
    CASE WHEN reason_code = 'OK'
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED'
    END AS decision_status,
    reason_code,
    CASE WHEN reason_code = 'OK'
         THEN canonical_method
         ELSE NULL
    END AS accepted_delivery_method,
    amount_vnd
FROM evaluated
ORDER BY event_id;
```

**Kết quả kỳ vọng với plan gồm E102 và E103:**

| Event | Rule mới | Reference mới | Decision | Reason |
|---|---|---|---|---|
| E102 | Zero + `FREE_SAMPLE` được chấp nhận | `STANDARD` hợp lệ | ACCEPTED | `OK` |
| E103 | Amount dương | `PICK_UP` có đúng một mapping | ACCEPTED | `OK` |

**Không có E104 trong kết quả** vì nó nằm ngoài scope; current E104 vẫn `QUARANTINED`. Nếu đưa E104 vào một dry-run đối chứng, nó vẫn phải cho `NEGATIVE_AMOUNT`.

### 10.1. Tại sao có `MIN(canonical_method)` mà không che ambiguous mapping?

Trong LATERAL subquery, `MIN` chỉ tạo **giá trị để chọn khi `mapping_hits=1`**. Trạng thái `mapping_hits>1` bị đánh dấu `AMBIGUOUS_REFERENCE` và **không được accepted**. Nếu bỏ check `mapping_hits>1`, cách dùng `MIN` sẽ biến mapping mơ hồ thành một mã tùy ý—đó là lỗi.

### 10.2. Hard errors và lỗi cấu hình phải tách

`UNKNOWN_RULE_VERSION` là **lỗi cấu hình của run**, không nên phát hành kết quả như một batch quarantine hợp lệ. Production phải **chặn cả run ở preflight**, không tạo hàng nghìn bản ghi quarantine với một version rule không tồn tại. Ví dụ CASE có trạng thái này để dễ nhận biết bug; **execution gate chỉ commit khi rule registry chứng thực version hợp lệ**.

Tương tự, `raw_payload_hash` phải được so với fingerprint đã chốt của plan. Nếu raw thay đổi do source correction trong khi plan vẫn trỏ snapshot cũ, **dừng** và lập plan mới, không tái sử dụng chính `run_id` cũ.

## 11. Dry-run: so quyết định mới với hiện trạng trước khi ghi

Một dry-run nên trả:

| Old → New | Ý nghĩa | Cách xử lý |
|---|---|---|
| `QUARANTINED→ACCEPTED` | Lỗi cũ đã được giải quyết | Có thể khôi phục khi evidence/gates đạt |
| `QUARANTINED→QUARANTINED` | Vẫn còn lỗi hoặc đổi reason | Giữ cách ly, tạo ticket phù hợp |
| `ACCEPTED→ACCEPTED` | Có thể thay đổi giá trị canonical | Đo tác động downstream dù status không đổi |
| `ACCEPTED→QUARANTINED` | Rule/reference mới phát hiện dữ liệu trước đó sai | **Rủi ro cao**: cần owner xác minh, thu hồi/restatement |
| `Missing current→Any` | Raw chưa từng xử lý hoặc current state bị mất | Kiểm tra ingestion/lineage trước ghi |
| `Any→UNKNOWN CONFIG` | Rule/reference/snapshot không thể tin | **BLOCK** replay, không gọi là hoàn thành |

Dùng truy vấn mục 10 làm `new_decisions` hoặc materialize kết quả dry-run vào **staging tạm**. So với current theo source key:

```sql
-- new_decisions là CTE hoặc bảng staging đã tạo từ
-- query ở mục 10, giữ nguyên tenant/source/event_id.
SELECT
    COALESCE(c.decision_status, 'MISSING_CURRENT')
        AS previous_status,
    n.decision_status AS proposed_status,
    COUNT(*) AS affected_events,
    COALESCE(SUM(
        CASE WHEN n.decision_status = 'ACCEPTED'
             THEN n.amount_vnd ELSE 0 END
    ), 0) AS proposed_accepted_amount_vnd
FROM dq_replay_proposed_decision AS n
LEFT JOIN dq_order_decision_current AS c
  ON c.tenant_id = n.tenant_id
 AND c.source_system = n.source_system
 AND c.event_id = n.event_id
WHERE n.run_id = 'run-002'
GROUP BY
    COALESCE(c.decision_status, 'MISSING_CURRENT'),
    n.decision_status
ORDER BY previous_status, proposed_status;
```

`dq_replay_proposed_decision` là **bảng staging do dry-run tạo**, không được tạo trong DDL mục 8; tên này nhằm minh họa phép đối chiếu, không phải bảng mặc định đã tồn tại. Trong production, dry-run phải có **source snapshot ID, rule/reference versions, old vs new canonical values, amount impact, distinct business keys, scope fingerprint**.

**Không chỉ đếm cặp chuyển trạng thái.** Một mapping sai có thể sửa `canonical_method` của 10.000 event **đang ACCEPTED** nhưng status vẫn ACCEPTED; chỉ đếm chuyển trạng thái sẽ bỏ sót toàn bộ thay đổi downstream.

## 12. Ghi kết quả bằng transaction, lịch sử bất biến và generation

### 12.1. Nguyên tắc ghi

- Dùng **một run ID** cố định cho một lần replay đã phê duyệt; retry job không tạo run mới chỉ vì timeout.
- Khóa nguyên tắc **một quyết định cho mỗi event trong mỗi run**.
- Lưu **attempt history** trước hoặc cùng transaction với cập nhật current.
- Chỉ cho một **generation mới hơn** thay thế current; retry generation cũ không ghi đè.
- Publish fact từ accepted projection với **upsert/partition-swap/outbox** phù hợp, không dùng `INSERT SELECT` mù vào bảng fact.
- Giữ một cửa sổ kiểm soát đồng thời hoặc lock theo scope; kiểm tra **đầu vào vẫn cùng snapshot** ngay trước commit.
- Nếu kiểm tra post-commit thất bại, có phương án **compensating version/rollback**, không xóa audit.

### 12.2. Tạo staging quyết định trong cùng giao dịch

Mã dưới đây minh họa cấu trúc transaction. `dq_replay_eval` là **temporary table của session** chứa đúng các cột theo `dq_validation_attempt`, được tính bằng truy vấn đánh giá ở mục 10 trên **plan đã khóa và duyệt**.

```sql
BEGIN;

-- Minh họa: điều phối một scope. Trong production cần
-- lease/lock đúng phạm vi, kiểm soát generation toàn cục
-- và chặn writer không tuân thủ cùng giao thức.
SELECT pg_advisory_xact_lock(
    hashtextextended('dq-replay:T1:WEB:2026-12-09', 0)
);

-- Bước trước đó đã làm preflight/dry-run, pin input và
-- xác nhận plan, scope, raw hash, reference/rule versions.
-- Trong transaction này phải kiểm tra lại các điều kiện
-- cạnh tranh có thể thay đổi. Để ngắn, phần tạo staging
-- dùng kết quả SELECT từ mục 10 đã được mở rộng thêm
-- run_id/generation/raw_payload_hash, evaluated_at:
--
-- CREATE TEMP TABLE dq_replay_eval ON COMMIT DROP AS
-- <SELECT đã xác minh và đóng băng từ mục 10>;
--
-- Các lệnh INSERT dưới đây chỉ chạy SAU KHI staging có
-- đúng số khóa dự kiến và mọi gate đã PASS.

INSERT INTO dq_validation_attempt (
    run_id, tenant_id, source_system, event_id,
    order_id, generation, rule_version,
    mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd, evaluated_at
)
SELECT
    run_id, tenant_id, source_system, event_id,
    order_id, generation, rule_version,
    mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd, evaluated_at
FROM dq_replay_eval
ON CONFLICT (
    run_id, tenant_id, source_system, event_id
) DO NOTHING;

INSERT INTO dq_order_decision_current (
    tenant_id, source_system, event_id,
    order_id, generation, last_run_id,
    rule_version, mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd
)
SELECT
    tenant_id, source_system, event_id,
    order_id, generation, run_id,
    rule_version, mapping_version, raw_payload_hash,
    decision_status, reason_code,
    canonical_method, amount_vnd
FROM dq_replay_eval
ON CONFLICT (tenant_id, source_system, event_id)
DO UPDATE SET
    order_id = EXCLUDED.order_id,
    generation = EXCLUDED.generation,
    last_run_id = EXCLUDED.last_run_id,
    rule_version = EXCLUDED.rule_version,
    mapping_version = EXCLUDED.mapping_version,
    raw_payload_hash = EXCLUDED.raw_payload_hash,
    decision_status = EXCLUDED.decision_status,
    reason_code = EXCLUDED.reason_code,
    canonical_method = EXCLUDED.canonical_method,
    amount_vnd = EXCLUDED.amount_vnd
WHERE dq_order_decision_current.generation
      < EXCLUDED.generation;

-- Ghi các kiểm tra đối soát trong cùng transaction
-- hoặc làm validation trên staging trước COMMIT.
-- Nếu không đạt: ROLLBACK thay vì COMMIT.

COMMIT;
```

**Quan trọng:** mã mục 12.2 là **mẫu integration**, không phải script chạy độc lập. Cần tạo `dq_replay_eval` đúng schema bằng query `SELECT` ở mục 10 (có thêm các trường bắt buộc) và kiểm tra preflight **trong cùng giao dịch**, đồng thời quản lý plan/run/generation và lock. Không được chạy đoạn INSERT khi staging chưa tồn tại hoặc chưa xác minh.

### 12.3. Cần kiểm tra xung đột same-run chứ không chỉ `DO NOTHING`

`ON CONFLICT DO NOTHING` chống nhân attempt khi **cùng run được retry y hệt**. Nhưng nếu job thay đổi rule, raw hash hoặc output rồi **tái dùng cùng `run_id`**, lệnh đó có thể giấu khác biệt. Chính sách production cần:

1. Plan/run metadata **bất biến sau phê duyệt**.
2. So **fingerprint** của staging với attempt đã tồn tại khi retry.
3. Nếu khác, **BLOCK: REPLAY_RUN_CONFLICT**; không dùng `DO NOTHING` để che drift.
4. Khi thật sự sửa policy/scope, cấp **run_id mới** và `generation` mới.

Không được cấp `generation=999999` theo cách thủ công để vượt kiểm soát; generation phải do coordinator cấp và được gắn với approval/expected snapshot.

### 12.4. Sau COMMIT: accepted không tự động là fact đã publish

`dq_order_accepted_event` chỉ là **projection của current decision**. Nếu consumer dùng bảng vật lý `order_fact`, phải:

- Upsert theo khóa fact đúng grain và **source event lineage**.
- Thực hiện một lần hoặc **effectively-once** dưới retry (unique key + transaction/outbox).
- Không cộng tiền hai lần cho cùng event khi xử lý lại.
- Nếu một event chuyển `ACCEPTED→QUARANTINED`, phải có **thu hồi fact/compensating update**, không chỉ bỏ qua event trong lần nạp mới.
- Nếu mapping thay đổi khi event vẫn accepted, cập nhật dimension/reference linkage đúng version và restate consumer bị ảnh hưởng.
- Theo dõi `publication_version` và xác nhận consumer đã nhận.

**Exactly-once** theo nghĩa hiệu ứng đầu ra thường phải đạt bằng **idempotency key, unique constraints, atomic commit, outbox hoặc checkpoint**, không chỉ tin message broker sẽ giao event một lần.

## 13. Đối soát kết quả và kiểm soát tác động sau replay

Sau khi replay ví dụ hoàn tất:

```sql
-- Giả sử raw hiện chỉ chứa 5 event của demo và
-- current decision đã có đủ 5 event (gen1 trước đó).
SELECT
    COUNT(*) AS current_events,
    COUNT(*) FILTER (
        WHERE decision_status = 'ACCEPTED'
    ) AS accepted_events,
    COUNT(*) FILTER (
        WHERE decision_status = 'QUARANTINED'
    ) AS quarantined_events,
    COALESCE(
        SUM(amount_vnd) FILTER (
            WHERE decision_status = 'ACCEPTED'
        ), 0
    ) AS accepted_amount_vnd
FROM dq_order_decision_current
WHERE tenant_id = 'T1'
  AND source_system = 'WEB';
```

Kết quả mục tiêu: `current_events=5`, `accepted_events=4`, `quarantined_events=1`, `accepted_amount_vnd=420000`. **Không lấy số mẫu minh họa này áp vào production; phải so đúng window/source snapshot và expected manifest.**

### 13.1. Bốn phép đối soát nên tách riêng

1. **Input coverage:** các raw events kỳ vọng đã tồn tại chưa? `expected_source_keys - raw_keys` phải được đo.
2. **Decision coverage:** mỗi raw event trong scope có **đúng một current decision**; `raw → accepted ∪ quarantine` không thiếu/thừa key.
3. **Publication reconciliation:** mọi accepted event cần publish có đúng bản fact tương ứng; không có fact của event đang quarantine, không nhân source event.
4. **Value reconciliation:** amount/currency/ID/semantic fields đúng giữa **cùng tập keys** accepted và fact; tránh hai sai lệch triệt tiêu nhau trong tổng.

### 13.2. SQL kiểm tra coverage current theo raw

```sql
WITH raw_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_raw_order_event
    WHERE tenant_id = 'T1' AND source_system = 'WEB'
),
current_keys AS (
    SELECT tenant_id, source_system, event_id
    FROM dq_order_decision_current
    WHERE tenant_id = 'T1' AND source_system = 'WEB'
)
SELECT
    (SELECT COUNT(*) FROM raw_keys)
        AS raw_events,
    (SELECT COUNT(*) FROM current_keys)
        AS current_events,
    (
        SELECT COUNT(*)
        FROM raw_keys AS r
        LEFT JOIN current_keys AS c
          ON c.tenant_id = r.tenant_id
         AND c.source_system = r.source_system
         AND c.event_id = r.event_id
        WHERE c.event_id IS NULL
    ) AS raw_without_decision,
    (
        SELECT COUNT(*)
        FROM current_keys AS c
        LEFT JOIN raw_keys AS r
          ON r.tenant_id = c.tenant_id
         AND r.source_system = c.source_system
         AND r.event_id = c.event_id
        WHERE r.event_id IS NULL
    ) AS decision_without_raw;
```

Với demo: `raw_events=current_events=5`, `raw_without_decision=0`, `decision_without_raw=0`. **Count bằng nhau chưa đủ**: hai khóa sai có thể làm mất và thừa bù nhau. Truy vấn kiểm tra **tập khóa cả hai chiều** giúp phát hiện tình huống đó.

### 13.3. Chỉ số khôi phục quarantine

Ban đầu có **3 event quarantine**, sau reprocess có **2 chuyển accepted**, **1 vẫn quarantine**:

\[
\text{quarantine recovery rate}
=\frac{\text{previously quarantined → accepted}}
       {\text{eligible previously quarantined}}
=\frac{2}{3}\approx 66.67\%
\]

Ở đây mẫu số **3** là toàn bộ quarantine của ví dụ; nhưng plan replay thực tế **chỉ nhắm E102/E103**, nên trên **targeted quarantined** recovery rate là `2/2=100%`. **Hai metric có mẫu số khác nhau**: không báo `100%` mà không ghi “trong scope được chọn”.

Tỷ lệ accepted trên cả 5 event tăng **2/5=40% → 4/5=80%**. Đây là tỷ lệ được accepted theo **policy mới**, không tự chứng minh “dữ liệu nguồn chính xác hơn 40 điểm phần trăm”. Rule đã đổi; khi so trend phải gắn rule/reference version.

## 14. Java 17+: đánh giá thuần và replay idempotent theo generation

Đoạn Java sau tách rõ:

- **Raw event bất biến** và key theo tenant/source/event.
- **Reference mapping theo event time**.
- **Rule v1/v2** và reason.
- **Decision history** với run ID.
- **Current decision** chỉ cập nhật khi generation mới hơn; cùng run lặp lại không đổi state.

Đây là **mô phỏng trong bộ nhớ chạy một luồng**. Khi triển khai thật phải đưa phần apply vào **transaction và unique constraints ở database**, không dùng `HashMap` để đảm bảo đồng thời giữa nhiều worker.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class RevalidateAfterRuleOrReferenceFix {
    record EventKey(String tenant, String source, String eventId) {}

    record RawEvent(
        EventKey key, String orderId, Instant eventAt,
        BigDecimal amountVnd, String promoType,
        String rawMethod, String rawHash
    ) {}

    record MethodMapping(
        String version, String source, String rawMethod,
        String canonicalMethod, Instant validFrom, Instant validTo
    ) {
        boolean applies(String selectedVersion, RawEvent event) {
            return version.equals(selectedVersion)
                && source.equals(event.key().source())
                && rawMethod.equals(event.rawMethod())
                && !event.eventAt().isBefore(validFrom)
                && (validTo == null
                    || event.eventAt().isBefore(validTo));
        }
    }

    record Decision(
        EventKey key, String orderId, long generation,
        String ruleVersion, String mapVersion, String rawHash,
        String status, String reason, String canonicalMethod,
        BigDecimal amountVnd
    ) {}

    record AttemptKey(String runId, EventKey key) {}

    static Decision evaluate(
            RawEvent event,
            String ruleVersion,
            String mapVersion,
            long generation,
            List<MethodMapping> reference) {

        if (!ruleVersion.equals("rule-v1")
                && !ruleVersion.equals("rule-v2")) {
            throw new IllegalArgumentException(
                "Unapproved/unknown rule version"
            );
        }
        if (generation <= 0)
            throw new IllegalArgumentException("Invalid generation");
        if (event.key() == null || event.eventAt() == null
                || event.rawHash() == null || reference == null)
            throw new IllegalArgumentException("Missing raw evidence");

        List<MethodMapping> matches = new ArrayList<>();
        for (MethodMapping m : reference) {
            if (m.applies(mapVersion, event)) matches.add(m);
        }

        String reason;
        if (event.amountVnd() == null) {
            reason = "MISSING_AMOUNT";
        } else if (event.amountVnd().signum() < 0) {
            reason = "NEGATIVE_AMOUNT";
        } else if (event.amountVnd().signum() == 0
                   && !(ruleVersion.equals("rule-v2")
                        && "FREE_SAMPLE".equals(event.promoType()))) {
            reason = "NON_POSITIVE_AMOUNT";
        } else if (event.rawMethod() == null
                   || event.rawMethod().isBlank()) {
            reason = "MISSING_DELIVERY_METHOD";
        } else if (matches.isEmpty()) {
            reason = "UNKNOWN_DELIVERY_METHOD";
        } else if (matches.size() > 1) {
            reason = "AMBIGUOUS_REFERENCE";
        } else {
            reason = "OK";
        }

        boolean accepted = "OK".equals(reason);
        String canonical = accepted
            ? matches.get(0).canonicalMethod()
            : null;

        return new Decision(
            event.key(), event.orderId(), generation,
            ruleVersion, mapVersion, event.rawHash(),
            accepted ? "ACCEPTED" : "QUARANTINED",
            reason, canonical, event.amountVnd()
        );
    }

    static final class DecisionStore {
        final Map<AttemptKey, Decision> attempts = new HashMap<>();
        final Map<EventKey, Decision> current = new HashMap<>();

        // Chạy trong một luồng; database mới chịu trách nhiệm
        // đồng thời, khóa scope, constraint và atomic commit.
        boolean apply(String runId, Decision candidate) {
            AttemptKey attemptKey =
                new AttemptKey(runId, candidate.key());

            Decision existingAttempt = attempts.putIfAbsent(
                attemptKey, candidate
            );
            if (existingAttempt != null
                    && !existingAttempt.equals(candidate)) {
                throw new IllegalStateException(
                    "Same run/key produced a different result"
                );
            }

            Decision old = current.get(candidate.key());
            if (old == null
                    || candidate.generation() > old.generation()) {
                current.put(candidate.key(), candidate);
                return true;
            }

            if (candidate.generation() == old.generation()
                    && !old.equals(candidate)) {
                throw new IllegalStateException(
                    "Conflicting decision generation"
                );
            }
            // Generation cũ hoặc retry cùng quyết định: no-op.
            return false;
        }

        long count(String status) {
            return current.values().stream()
                .filter(x -> status.equals(x.status())).count();
        }

        BigDecimal acceptedAmount() {
            return current.values().stream()
                .filter(x -> "ACCEPTED".equals(x.status()))
                .map(Decision::amountVnd)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }
    }

    static RawEvent event(
            String id, String order, String amount,
            String promo, String method) {
        return new RawEvent(
            new EventKey("T1", "WEB", id),
            order, Instant.parse("2026-12-09T10:00:00Z"),
            new BigDecimal(amount),
            promo, method, "hash-" + id
        );
    }

    public static void main(String[] args) {
        Instant from = Instant.parse("2026-01-01T00:00:00Z");
        Instant pickUpFrom =
            Instant.parse("2026-12-01T00:00:00Z");

        List<MethodMapping> refs = List.of(
            new MethodMapping(
                "map-v1", "WEB", "STANDARD",
                "STANDARD", from, null
            ),
            new MethodMapping(
                "map-v1", "WEB", "EXPRESS",
                "EXPRESS", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "STANDARD",
                "STANDARD", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "EXPRESS",
                "EXPRESS", from, null
            ),
            new MethodMapping(
                "map-v2", "WEB", "PICK_UP",
                "PICKUP", pickUpFrom, null
            )
        );

        List<RawEvent> raw = List.of(
            event("E101","O101","120000","NONE","STANDARD"),
            event("E102","O102","0","FREE_SAMPLE","STANDARD"),
            event("E103","O103","250000","NONE","PICK_UP"),
            event("E104","O104","-5000","NONE","STANDARD"),
            event("E105","O105","50000","NONE","EXPRESS")
        );

        DecisionStore store = new DecisionStore();
        for (RawEvent r : raw) {
            store.apply(
                "run-001",
                evaluate(r, "rule-v1", "map-v1", 1, refs)
            );
        }
        System.out.println(
            store.count("ACCEPTED") + "/"
            + store.count("QUARANTINED")
        ); // 2/3

        // Plan được duyệt chỉ cho E102, E103.
        for (RawEvent r : raw) {
            if (r.key().eventId().equals("E102")
                    || r.key().eventId().equals("E103")) {
                Decision changed = evaluate(
                    r, "rule-v2", "map-v2", 2, refs
                );
                store.apply("run-002", changed);
                // Retry y nguyên run-002: không tạo hiệu ứng mới.
                store.apply("run-002", changed);
            }
        }

        System.out.println(
            store.count("ACCEPTED") + "/"
            + store.count("QUARANTINED")
        ); // 4/1

        System.out.println(store.acceptedAmount());
        // 420000

        System.out.println(
            store.current.get(
                new EventKey("T1","WEB","E104")
            ).reason()
        ); // NEGATIVE_AMOUNT
    }
}
```

### 14.1. Giới hạn và yêu cầu bổ sung khi chạy thật

1. Dòng `event("E102",...)` dùng `rawHash="hash-E102"` **chỉ minh họa**, không phải SHA-256 thật. Production phải lưu fingerprint đáng tin, canonical hóa đúng version và kiểm tra raw identity.
2. Rule `FREE_SAMPLE` cần được chứng minh từ **promotion catalog/contract có thẩm quyền**; code tin input đã xác minh, không tự xác thực promo.
3. `MethodMapping.applies` so `event_at` với khoảng hiệu lực. Mapping v2 không tự hợp lệ cho event tháng 11 nếu `valid_from` tháng 12.
4. `DecisionStore` một luồng không thay thế DB concurrency, transaction, outbox hoặc distributed lock.
5. `run_id` và `generation` phải cấp bởi coordinator; code không được tự tạo generation từ thời gian hiện tại.
6. `current` trong demo là quyết định của từng **raw event**, không phải **tình trạng order hiện hành** nếu một đơn có nhiều CDC events.
7. `acceptedAmount` là tổng amount của accepted events trong demo, không tự chứng minh doanh thu hoặc settlement ledger đúng khi có refund/cancel/adjustment.
8. Không có logic publish vật lý; việc ghi sang fact phải bảo đảm idempotency và đối soát giữa raw/current/fact.

## 15. Quality gate sau replay: khi nào được coi là hoàn tất?

Một kế hoạch replay chỉ được gắn `COMPLETED` sau khi đạt các nhóm kiểm tra.

### 15.1. Gate dữ liệu và phạm vi

| Kiểm tra | Tiêu chí |
|---|---|
| `replay_scope_exact` | Mọi key trong plan được xử lý; không xuất hiện event ngoài scope |
| `source_snapshot_match` | Hash/version raw đúng bản đã duyệt |
| `rule_reference_approved` | Rule và reference có owner/approval, hiệu lực đúng kỳ |
| `mapping_unambiguous` | Mỗi event hợp lệ có đúng một reference tại event time |
| `decision_history_complete` | Có một attempt mỗi key/run, không sửa log cũ |
| `current_generation_monotonic` | Retry cũ không ghi đè kết quả mới |
| `raw_to_current_key_reconciliation` | Không mất/thừa source key sau chạy |
| `accepted_quarantine_partition` | Mỗi event thuộc đúng một trạng thái hiện hành |
| `accepted_to_fact_reconciliation` | Tất cả accepted cần publish được lên fact đúng grain, không lặp |
| `value_reconciliation` | Amount/currency/đơn vị và các field business khớp theo key |
| `consumer_impact_approved` | Các báo cáo/permissions bị ảnh hưởng được kiểm tra và có chủ sở hữu |
| `rollback_ready` | Có thể phục hồi theo version/compensation khi cần |

Nếu trong kỳ có source events chưa tới, `raw_to_current` có thể vẫn đạt nhưng **source manifest→raw** chưa đạt. Không lấy một gate nội bộ thay bằng chứng nguồn đầy đủ.

### 15.2. PASS, WARN, BLOCK và UNKNOWN

| Tình huống | Quyết định gợi ý |
|---|---|
| E102/E103 chuyển accepted, E104 vẫn quarantine, mọi đối soát đạt | `PASS_REPLAY` |
| E103 đã accepted nhưng canonical đổi, cần restate dashboard | `WARN/REVIEW_PUBLICATION` cho tới khi consumer ready |
| Rule version chưa được phê duyệt | `BLOCK_REPLAY` |
| Reference có 2 mapping khớp một event | `BLOCK/AMBIGUOUS_REFERENCE` |
| Scope vượt kế hoạch hoặc raw hash đổi | `BLOCK_SCOPE_CONFLICT` |
| Nguồn chưa có manifest để biết tất cả raw đã tới | `UNKNOWN_COVERAGE` |
| Retry run cũ muốn ghi current generation thấp hơn | `NO_OP_OLD_RETRY`; ghi metric, không xem là fail nếu đúng thiết kế |
| Một accepted event bị nhân đôi khi publish | `BLOCK_PUBLICATION`, sửa idempotency và đối soát |

Không đưa `UNKNOWN` thành `PASS` để giữ deadline. Trong trường hợp consumer được phép dùng dữ liệu sơ bộ, cần **readiness policy riêng**, disclosure, owner, expiry và dữ liệu đủ điều kiện tối thiểu; không đơn giản gắn `COMPLETED` cho job chưa biết kết quả.

## 16. Phạm vi ảnh hưởng và tái công bố lịch sử

### 16.1. Khi nào cần restatement?

Nếu consumer đã dùng bản `run-001` trước khi E102/E103 được khôi phục, sau replay số đơn accepted đổi từ **2 lên 4**; bảng phân tích/doanh thu có thể đổi. Quy trình cần:

1. Xác định `publication_version` và consumer đang tham chiếu.
2. Xác định kỳ, tenant, order IDs, bảng fact và báo cáo bị ảnh hưởng.
3. So sánh tổng/chi tiết **theo cùng tập business keys** giữa trước và sau.
4. Quyết định **restate/backfill** hoặc chỉ áp dụng version mới từ mốc hiệu lực theo nghiệp vụ.
5. Ghi `supersedes_publication_id`, reason và approval.
6. Thông báo consumer khi số liệu đã công bố thay đổi; bảo toàn bản cũ để audit.
7. Theo dõi các hệ thống downstream xác nhận đã sử dụng version đúng.

### 16.2. Không dùng replay để sửa quyết định nghiệp vụ trái thẩm quyền

Một bản ghi từng bị cách ly vì mã quốc gia chưa có trong whitelist không được hồi tố hợp lệ chỉ vì hôm nay whitelist được mở rộng, trừ khi chủ nghiệp vụ chứng minh **quy định mới có hiệu lực cho khoảng thời gian đó**. Một quyết định xử lý tiền/định danh có thể có nghĩa vụ pháp lý riêng.

Dữ liệu đã công bố **không được sửa đè âm thầm**. Nếu phải thu hồi giao dịch, có thể cần **compensating entry** thay vì xóa hẳn bản lịch sử; lựa chọn phụ thuộc domain contract và kiểm toán.

### 16.3. Khi rule thay đổi làm accepted chuyển thành quarantine

Đừng chỉ viết thêm một hàng quarantine: event **vẫn đang nằm trong fact** nếu chưa thu hồi materialized output. Phải:

- Đóng băng publication bị ảnh hưởng.
- Xác minh rule không gây false rejection do hiệu lực thời gian sai.
- Thu hồi/điều chỉnh fact theo key/version, kiểm tra quan hệ tham chiếu.
- Recompute downstream aggregates, alerts, ML features nếu có.
- Thông báo consumer và giữ audit.
- Chặn release khi kết quả current và published không thống nhất.

**Không coi “accepted current giảm” là tự động xóa đúng dữ liệu khỏi mọi consumer**.

## 17. Giám sát, metric và vận hành replay

Một dashboard nên phân biệt **run progress**, **data quality outcome** và **consumer outcome**:

| Metric | Định nghĩa | Diễn giải |
|---|---|---|
| `planned_events` | Số khóa nằm trong replay plan | Mẫu số phạm vi |
| `evaluated_events` | Khóa được đánh giá theo pinned input | Tiến độ replay |
| `scope_missing_raw` | Khóa trong plan không có raw | Block preflight |
| `scope_extra_changed` | Khóa ngoài plan bị update | Vi phạm phạm vi |
| `rule_reference_version_mismatch` | Run dùng sai approved versions | Block |
| `quarantine_to_accepted` | Số event trước quarantine, sau accepted | Tỷ lệ phục hồi trong scope |
| `accepted_to_quarantine` | Event trước accepted, sau quarantine | Cần xét tác động downstream |
| `same_status_value_changed` | Status giữ nguyên nhưng canonical/amount đổi | Không bỏ sót restatement |
| `remaining_quarantine` | Số event còn cách ly theo reason | Tồn đọng lỗi chưa khắc phục |
| `duplicate_attempts_prevented` | Retry cùng run không tạo attempt mới | Hiệu quả idempotency |
| `old_generation_noops` | Retry cũ bị chặn ghi current | Chống đảo trạng thái |
| `raw_current_key_diff` | Keys raw/current lệch | Bảo toàn input |
| `accepted_fact_key_diff` | Keys accepted/fact lệch | Bảo toàn output |
| `accepted_fact_amount_diff` | Sai giá trị cho cùng key/currency | Tránh lỗi tiền |
| `replay_latency_p95` | Thời gian từ approval tới trạng thái đã công bố | Khả năng đáp ứng SLA |
| `consumer_restatement_pending` | Consumer chưa xác nhận phiên bản mới | Phát hiện kết quả chưa tới đích |
| `replay_rollback_count` | Lần phải phục hồi/thu hồi | Dấu hiệu rủi ro quy trình |

**Đừng lấy số event “được xử lý lại” làm KPI thành công.** Replay 10 triệu dòng không có ý nghĩa nếu chỉ 1.000 dòng cần sửa, còn lại bị đụng không cần thiết. Metric quan trọng là **khắc phục đúng, không gây lỗi mới và không tạo chênh lệch downstream**.

### 17.1. Tách các trạng thái để không giấu lỗi

```text
PLANNED
  → APPROVED
  → PREFLIGHT_PASS
  → DRY_RUN_REVIEWED
  → EVALUATED
  → STATE_COMMITTED
  → PUBLISHED
  → CONSUMER_RECONCILED
  → COMPLETED

Nếu sai: BLOCKED / FAILED / COMPENSATING / ROLLED_BACK
```

Một job xử lý event **thành công kỹ thuật** tại `STATE_COMMITTED` chưa có nghĩa **consumer đã dùng dữ liệu đúng**. Cần theo dõi qua publication/outbox/acknowledgment tùy hợp đồng.

## 18. Runbook khi sửa quy tắc hoặc dữ liệu tham chiếu

1. **Tiếp nhận sự cố:** ghi incident/ticket, dataset, bản ghi/nguồn, lý do quarantine và consumer ảnh hưởng.
2. **Xác minh nguyên nhân:** sai rule, thiếu reference, raw lỗi hay transform lỗi? Phân biệt sửa lỗi với đổi chính sách.
3. **Phê duyệt thay đổi:** rule/ref version mới, effective date, phạm vi hồi tố, chủ dữ liệu/consumer owner.
4. **Tạo test cases:** ca hợp lệ, ca chưa hợp lệ, trường hợp ranh giới (0, âm, NULL, mã lạ, mapping trùng, event trước hiệu lực).
5. **Chốt raw/snapshot:** source manifest, business keys, hashes, thời điểm event, target scope.
6. **Dry run:** chấm với version cũ/mới, xem transitions, reason, số tiền, mapping and blast radius.
7. **Phê duyệt kế hoạch replay:** cụ thể key/batch, generation, run ID, lịch, lock và rollback.
8. **Chạy theo batch có kiểm soát:** commit attempt+current atomically, bảo đảm idempotent và không write ngoài scope.
9. **Đối soát:** raw→decision, accepted/quarantine, accepted→fact, key/amount/currency, snapshot coverage.
10. **Công bố/restatement:** chỉ theo readiness của consumer, lưu version và thông báo tác động.
11. **Theo dõi hồi phục:** retry failures, quarantine backlog, drift, stale consumer, SLA.
12. **Đóng incident:** bằng chứng regression pass, owner xác nhận và tài liệu phòng ngừa tái diễn.

### 18.1. Khi nào phải dừng ngay?

- Rule/reference version không có approval hoặc effective-date không tương thích.
- Khóa scope không đủ/raw hash thay đổi.
- Mapping nhiều đáp án, chưa có quy tắc phân xử.
- Số event thay đổi lớn hơn dự kiến, tiền bị lệch, tỷ lệ accepted→quarantine tăng bất thường.
- Có worker khác thay current cùng scope mà không dùng cơ chế khóa/version.
- Một consumer nhạy cảm nhận dữ liệu trước khi đối soát.
- Không thể rollback hoặc không xác định được publication đã sử dụng.

**Dừng có kiểm soát tốt hơn “chạy cho xong” để đạt SLA**, vì một replay lỗi có thể làm sai dữ liệu từ nhiều nguồn/kỳ.

## 19. Bài thực hành có đáp án

### 19.1. Bài tập A — Nhận diện loại sửa và phạm vi replay

Tập 5 sự kiện E101–E105 ở mục 3 có trạng thái ban đầu `2 ACCEPTED,3 QUARANTINED`. Sau approval, `rule-v2` cho phép zero amount khi `FREE_SAMPLE` hợp lệ; `map-v2` thêm `PICK_UP` có hiệu lực trước ngày E103.

**Yêu cầu:**

1. Event nào cần replay? Nêu nguyên nhân.
2. Event nào vẫn bị quarantine? Tại sao?
3. Sau replay có bao nhiêu accepted/quarantined?
4. Tổng amount accepted thay đổi thế nào?
5. Có được xóa các attempt cũ hoặc source raw đã sửa không?

**Đáp án A:**

1. **E102** (rule v1 từ chối 0 dù đúng `FREE_SAMPLE`) và **E103** (reference v1 thiếu mapping).
2. **E104** còn `NEGATIVE_AMOUNT`; rule v2 không cho phép amount âm.
3. **4 accepted, 1 quarantined**; raw vẫn 5.
4. Từ `120000+50000=170000` lên `120000+0+250000+50000=420000` VND, tăng **250.000 VND** do khôi phục E103; E102 có giá trị 0 nhưng tăng số đơn accepted.
5. **Không.** Giữ raw, attempt run-001 và run-002; current chỉ trỏ quyết định mới có version/lineage.

### 19.2. Bài tập B — Tham chiếu có thời điểm hiệu lực

Mapping `map-v2` cho `PICK_UP→PICKUP` có `valid_from=2026-12-01T00:00:00Z`. Hai event:

```text
E200.event_at = 2026-11-25T09:00:00Z
E201.event_at = 2026-12-09T09:00:00Z

Cả hai có raw_method=PICK_UP và amount hợp lệ.
```

**Câu hỏi:**

1. Event nào được mapping theo v2?
2. Nếu SELECT JOIN dùng `NOW()` thay vì `event_at`, có nguy cơ gì?
3. Nếu chủ nghiệp vụ chấp nhận mapping hồi tố từ 01/11, phải làm gì?
4. Nếu có hai row SCD khớp E201, có được chọn một dòng bất kỳ?

**Đáp án B:**

1. **E201** khớp; E200 nằm trước hiệu lực nên chưa được mapping trong contract hiện tại.
2. Cả hai có thể bị coi cùng hợp lệ ở ngày chạy, **viết lại nghĩa lịch sử không đúng thời điểm**.
3. Phê duyệt mapping/effective-date version mới, ghi audit lý do hồi tố, dry-run các event thuộc phạm vi và replay với run/version mới.
4. **Không.** Trả `AMBIGUOUS_REFERENCE`, sửa dữ liệu SCD/rule, tránh JOIN nhân bản fact.

### 19.3. Bài tập C — Idempotency và generation

Hệ thống có current E103 ở `generation=2, status=ACCEPTED`. Một retry muộn của `run-001` mang `generation=1, status=QUARANTINED`.

**Yêu cầu:**

1. Có được cập nhật current theo retry cũ không?
2. Nếu lệnh upsert không có điều kiện generation thì xảy ra lỗi gì?
3. Nếu cùng `run-002` chạy lại nhưng output khác do sửa tham chiếu âm thầm, nên làm gì?
4. Vì sao unique run+key chưa đủ để bảo đảm exactly-once hiệu ứng fact?

**Đáp án C:**

1. **Không.** Generation cũ phải là `NO_OP_OLD_RETRY`; current giữ quyết định gen2.
2. Retry cũ có thể đảo ACCEPTED về QUARANTINED, gây mất fact hoặc ghi kết quả không đúng policy.
3. **BLOCK REPLAY_RUN_CONFLICT**, so input hash/rule/reference version và lập run mới nếu thay đổi thật được duyệt.
4. Attempt history có thể không trùng, nhưng publisher vẫn có thể `INSERT` hai lần vào fact nếu thiếu unique key/idempotency/atomic commit. Cần kiểm tra **hiệu ứng đầu ra** riêng.

### 19.4. Bài tập D — Đối soát trước và sau replay

Giả sử replay scope là E102/E103, toàn bộ raw 5 event. Sau replay DB trả:

```text
raw_count          = 5
current_count      = 5
accepted_count     = 4
quarantine_count   = 1
published_fact     = 5
accepted_amount    = 420000
fact_amount        = 670000
```

**Câu hỏi:**

1. Raw→current count có đủ chứng minh đúng không?
2. Có được đánh dấu replay `COMPLETED`?
3. Có thể nghi ngờ lỗi gì nếu số tiền chênh `250.000`?
4. Những phép đối soát bổ sung nào cần làm?

**Đáp án D:**

1. **Không.** Count bằng vẫn có thể tráo/mất/thừa keys; phải so tập khóa hai chiều.
2. **Không.** Fact 5 khác accepted 4 và fact amount chênh, **BLOCK_PUBLICATION**.
3. E103 250.000 có thể bị publish **hai lần** do retry hoặc fact cũ chưa được thay thế đúng; cần xác minh theo khóa chứ không khẳng định nguyên nhân khi chỉ thấy tổng.
4. Kiểm tra `accepted EXCEPT fact` và ngược lại, unique business key, amount theo từng order/event/currency, version, outbox/checkpoint, quarantine không bị publish.

### 19.5. Bài tập E — Chọn mẫu số tỷ lệ khôi phục

Một nguồn có 100 raw events; 30 bị quarantine trước khi sửa. Replay plan chỉ bao gồm 10 trong số 30 event; sau replay 8 chuyển accepted, 2 vẫn quarantine.

**Yêu cầu:** Tính hai chỉ số và giải thích tại sao không thay thế cho nhau.

**Đáp án E:**

```text
Recovery trong targeted quarantine
= 8 / 10 = 80%

Recovery trên toàn bộ quarantine ban đầu
= 8 / 30 ≈ 26,67%

Remaining quarantine
= 30 - 8 = 22  (nếu không có thay đổi khác)
```

**80%** đo hiệu quả với scope đã chọn; **26,67%** phản ánh bao nhiêu backlog cũ được xử lý. Nếu chỉ báo 80% mà không nói có **20 event ngoài scope**, đội vận hành có thể hiểu lầm backlog gần như đã hết.

### 19.6. Bài tập F — Rule mới hợp lệ hôm nay nhưng không hồi tố

Một policy mới từ ngày 15/12 cho phép `amount_vnd=0` với campaign `FREE_SAMPLE`. Một event ngày 05/12 từng bị từ chối theo rule cũ hợp lệ vào thời điểm đó.

**Câu hỏi:** Có nên tự động replay và accepted event ngày 05/12 bằng rule mới không? Nếu muốn hồi tố, cần kiểm tra gì?

**Đáp án F:** **Không mặc định.** Rule mới có hiệu lực từ 15/12 nên không tự thay đổi kết luận 05/12. Nếu chủ nghiệp vụ phê duyệt hồi tố, phải xác định **khoảng hiệu lực**, chứng cứ promo của event, quyền quyết định, phiên bản rule, phạm vi affected, dry-run, tác động tới giao dịch đã công bố và cơ chế restatement. Nếu không có approval, giữ trạng thái cũ theo policy có hiệu lực.

### 19.7. Bài tập G — Đề xuất một runbook sản xuất

Một deployment `map-v4` sửa mã của 50.000 sự kiện đã ACCEPTED trong tháng trước. Status vẫn ACCEPTED nhưng `canonical_delivery_method` đổi cho 8.000 sự kiện; dashboard đã dùng phương thức giao hàng này.

**Yêu cầu:** Đề xuất ít nhất tám bước đảm bảo sửa đúng và audit được.

**Đáp án G:**

1. Xác nhận mapping cũ sai về nghĩa, không phải một thay đổi nghiệp vụ chỉ hiệu lực từ hôm nay.
2. Phê duyệt `map-v4` và phạm vi hồi tố với data owner/consumer.
3. Đóng băng input/snapshot và danh sách 50.000 event keys; lưu fingerprint.
4. Dry-run, so **canonical fields**, không chỉ status; xác định **8.000 keys đổi nhãn**.
5. Kiểm tra SCD overlap và mapping chỉ có một đáp án tại event time.
6. Kiểm tra nguồn/amount/tenant/access, phân tích tác động dashboard và các chiều phân bố.
7. Chạy có khóa/generation, attempt audit và upsert idempotent.
8. Đối soát accepted→published keys và canonical values, tổng count/money không đổi ngoài dự kiến.
9. Restate dashboard hoặc phát hành bản version mới, thông báo consumer và không sửa đè lịch sử.
10. Theo dõi consumer xác nhận, regression test, rollback plan và closed incident.

### 19.8. Bài tập H — Thiếu snapshot source trong plan

Plan có 1.000 event keys nhưng raw storage chỉ tìm thấy 997. Một worker đề xuất “bỏ qua ba key không có raw, vẫn báo success vì 99,7% đã chạy”.

**Yêu cầu:** Có được chấp nhận không? Cần đo gì và trạng thái run nào phù hợp?

**Đáp án H:** **Không**, khi hợp đồng plan yêu cầu xử lý **đủ 1.000 keys**. Preflight phát hiện `scope_missing_raw=3`, trả **BLOCK/UNKNOWN_INPUT_COVERAGE** và kiểm tra source manifest, retention, khóa namespace, partition hoặc snapshot/time travel. Không tự biến `997/1000` thành PASS nếu policy không cho phép; mọi ngoại lệ phải có scope/approval và kế hoạch xử lý cụ thể.

## 20. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách phòng ngừa |
|---|---|---|
| Sửa rule trong code nhưng giữ nguyên version | Không thể tái lập quyết định | Rule registry, build hash, version bất biến |
| Sửa mapping trực tiếp và dùng latest cho mọi event | Thay đổi lịch sử ngoài hiệu lực | Mapping version + event-time SCD |
| Replay mọi quarantine không lọc reason | Đụng các lỗi khác, mở rộng blast radius | Impact analysis, exact scope keys |
| Chỉ replay quarantine, bỏ accepted dùng mapping sai | Không sửa đủ affected data | Xác định phạm vi theo nguyên nhân, không chỉ status |
| Coi `JOIN reference` luôn là 1:1 | Mapping trùng làm nhân fact | Đếm hits, ràng buộc effective range |
| Xóa attempt cũ sau khi accepted | Mất lý do trước đây bị cách ly | Append-only audit + current projection |
| Dùng `INSERT SELECT` không khóa trên fact | Replay nhân bản đơn và tiền | Unique source key + upsert/outbox |
| Retry run cũ ghi đè current mới | Đảo trạng thái, mất kết quả mới | Monotonic generation/CAS |
| Same run ID nhưng input/version đổi | Log replay xung đột, không tái lập | Immutable run fingerprint, block conflict |
| So count bằng nhau và kết luận đầy đủ | Mất/thừa khóa có thể triệt tiêu | Reconcile key sets cả hai chiều |
| So tổng tiền giữa raw và accepted không cùng tập | Báo sai khi raw chứa quarantine | So theo accepted keys/currency/semantic unit |
| Gọi state commit là completed | Consumer chưa nhận dữ liệu đúng | Publication/restate/consumer ACK |
| Thấy accepted rate tăng là sửa đúng | Nới rule quá mức, sai nghiệp vụ | Golden tests, owner approval, hard gates |
| Thiếu preflight nhưng chạy cho kịp SLA | Quarantine/fact sai hàng loạt | BLOCK/UNKNOWN, sửa evidence |
| Sửa đè report lịch sử sau backfill | Mất giải trình và kiểm toán | Publication version, supersede, restate |

## 21. Ghi nhớ

**Xử lý lại dữ liệu sau khi sửa quy tắc hoặc dữ liệu tham chiếu** không phải việc “chạy lại job cho đến khi hết lỗi”. Đúng quy trình là **xác minh nguyên nhân → phê duyệt rule/reference và hiệu lực → chốt raw/snapshot và phạm vi khóa → dry-run đối chiếu quyết định cũ/mới → replay theo generation/idempotency → lưu attempt bất biến và current decision → đối soát raw/accepted/quarantine/fact → công bố/restate có version và bằng chứng**. Một bản ghi được khôi phục từ quarantine chỉ thực sự an toàn khi quy tắc mới **đúng về nghiệp vụ**, mapping **hợp lệ tại event time**, output **không bị nhân đôi** và consumer nhận **phiên bản kết quả đúng**. Giữ lại **raw, rule/ref versions, old/new decisions, reasons, owner, approval, replay run và reconciliation evidence** để mọi sửa đổi có thể giải thích và phục hồi.
